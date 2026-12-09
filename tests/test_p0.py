import json
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import patch

from configuracao import PROVEDORES, carregar_configuracao
from main import executar, executar_terminal


PEDIDO = "Explique em inglês para um iniciante.\nTexto: O custo de oportunidade existe."
EXPLICACAO = (
    "Em palavras simples: Choosing one option means giving up another.\n"
    "Termos importantes: Opportunity cost is the value of the best forgone option.\n"
    "Um exemplo: Spending an evening studying means giving up a shift at work."
)


class ServidorDeTeste(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        dados = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.chamadas.append((self.path, self.headers["Authorization"], dados))
        if self.server.esperar:
            self.server.liberar.wait(timeout=3)
            return
        self.send_response(self.server.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(self.server.resposta).encode("utf-8"))


class TesteP0(unittest.TestCase):
    def setUp(self):
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), ServidorDeTeste)
        servidor.status = 200
        servidor.chamadas = []
        servidor.esperar = False
        servidor.liberar = Event()
        servidor.resposta = {
            "id": "chatcmpl-teste",
            "object": "chat.completion",
            "created": 1,
            "model": "modelo-teste",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": EXPLICACAO},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 100, "completion_tokens": 40, "total_tokens": 140},
        }
        Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.addCleanup(servidor.server_close)
        self.addCleanup(servidor.shutdown)
        self.addCleanup(servidor.liberar.set)
        self.servidor = servidor
        self.url = f"http://127.0.0.1:{servidor.server_port}/v1"
        self.ambiente = {
            "LLM_PROVIDER": "grok",
            "XAI_API_KEY": "credencial-teste",
            "LLM_MODEL": "modelo-teste",
            "LLM_INPUT_USD_PER_1M": "0.30",
            "LLM_OUTPUT_USD_PER_1M": "2.50",
        }

    def executar_cli(self, pedido=PEDIDO, ambiente=None):
        ambiente = self.ambiente if ambiente is None else ambiente
        saida, erros = StringIO(), StringIO()
        provedores = {nome: (self.url, chave) for nome, (_, chave) in PROVEDORES.items()}
        with patch.dict(PROVEDORES, provedores):
            codigo = executar(StringIO(pedido), saida, erros, ambiente)
        linhas = erros.getvalue().splitlines()
        self.assertLessEqual(len(linhas), 1)
        return codigo, saida.getvalue().strip(), json.loads(linhas[0]) if linhas else None

    def test_fluxo_com_um_pedido_em_varias_linhas_e_custo(self):
        codigo, saida, evento = self.executar_cli("  " + PEDIDO + "\n")
        self.assertEqual((codigo, saida), (0, EXPLICACAO))
        self.assertEqual(len(self.servidor.chamadas), 1)
        caminho, chave, corpo = self.servidor.chamadas[0]
        self.assertEqual(caminho, "/v1/chat/completions")
        self.assertEqual(chave, "Bearer credencial-teste")
        self.assertEqual(corpo["model"], "modelo-teste")
        self.assertEqual(corpo["messages"][0]["role"], "system")
        self.assertIn("intenção de aprendizagem", corpo["messages"][0]["content"])
        self.assertEqual(corpo["messages"][1], {"role": "user", "content": PEDIDO})
        self.assertEqual(evento["status"], "ok")
        self.assertEqual(evento["http_status"], 200)
        self.assertEqual((evento["input_tokens"], evento["output_tokens"]), (100, 40))
        self.assertEqual(evento["cost_usd"], "0.000130000")
        for privado in ("credencial-teste", "custo de oportunidade", "Giving up"):
            self.assertNotIn(privado, json.dumps(evento, ensure_ascii=False))

    def test_openai_usa_sua_propria_chave(self):
        ambiente = self.ambiente | {"LLM_PROVIDER": "openai", "OPENAI_API_KEY": "chave-openai"}
        config = carregar_configuracao(ambiente)
        self.assertEqual(config.url_base, "https://api.openai.com/v1")
        self.assertEqual(carregar_configuracao(self.ambiente).url_base, "https://api.x.ai/v1")
        codigo, _, evento = self.executar_cli(ambiente=ambiente)
        self.assertEqual(codigo, 0)
        self.assertEqual(evento["provider"], "openai")
        self.assertEqual(self.servidor.chamadas[0][1], "Bearer chave-openai")

    def test_groq_usa_seu_endpoint_e_sua_propria_chave(self):
        ambiente = self.ambiente | {
            "LLM_PROVIDER": "groq",
            "GROQ_API_KEY": "chave-groq",
            "LLM_MODEL": "openai/gpt-oss-20b",
        }
        config = carregar_configuracao(ambiente)
        self.assertEqual(config.url_base, "https://api.groq.com/openai/v1")
        codigo, _, evento = self.executar_cli(ambiente=ambiente)
        self.assertEqual(codigo, 0)
        caminho, chave, corpo = self.servidor.chamadas[0]
        self.assertEqual(caminho, "/v1/chat/completions")
        self.assertEqual(chave, "Bearer chave-groq")
        self.assertEqual(corpo["model"], "openai/gpt-oss-20b")
        self.assertEqual(evento["provider"], "groq")
        self.assertEqual(evento["cost_status"], "estimated")

    def test_terminal_acumula_logs_de_sucesso_e_falha_no_mesmo_arquivo(self):
        with TemporaryDirectory() as pasta:
            log = Path(pasta, "p0-chamadas.log")
            with patch.dict(PROVEDORES, {"grok": (self.url, "XAI_API_KEY")}):
                for status, esperado in ((200, 0), (503, 1)):
                    self.servidor.status = status
                    codigo = executar_terminal(
                        StringIO(PEDIDO), StringIO(), StringIO(), self.ambiente, log,
                    )
                    self.assertEqual(codigo, esperado)
            eventos = [json.loads(linha) for linha in log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([evento["status"] for evento in eventos], ["ok", "error"])
            self.assertEqual([evento["http_status"] for evento in eventos], [200, 503])
            self.assertEqual(eventos[0]["cost_usd"], "0.000130000")

    def test_entrada_e_configuracao_invalidas_nao_chamam_a_api(self):
        for pedido, ambiente, mensagem in (
            ("  \n", self.ambiente, "Informe um"),
            (PEDIDO, {}, "XAI_API_KEY"),
            (PEDIDO, {"LLM_PROVIDER": "groq"}, "GROQ_API_KEY"),
            (PEDIDO, {"LLM_PROVIDER": "openai"}, "OPENAI_API_KEY"),
            (PEDIDO, self.ambiente | {"LLM_MODEL": ""}, "LLM_MODEL"),
            (PEDIDO, self.ambiente | {"LLM_OUTPUT_USD_PER_1M": ""}, "tarifas"),
            (PEDIDO, self.ambiente | {"LLM_TIMEOUT_SECONDS": "NaN"}, "LLM_TIMEOUT_SECONDS"),
        ):
            with self.subTest(mensagem=mensagem):
                codigo, saida, evento = self.executar_cli(pedido, ambiente)
                self.assertEqual(codigo, 2)
                self.assertIn(mensagem, saida)
                self.assertIsNone(evento)
                self.assertEqual(self.servidor.chamadas, [])

    def test_erros_http_sem_retentativas_nem_detalhes_do_provedor(self):
        self.servidor.resposta = {"error": {"message": "credencial-teste"}}
        for status, tipo in ((401, "authentication"), (404, "not_found"),
                             (429, "rate_limit"), (503, "unavailable")):
            with self.subTest(status=status):
                self.servidor.status = status
                antes = len(self.servidor.chamadas)
                codigo, saida, evento = self.executar_cli()
                self.assertEqual(codigo, 1)
                self.assertEqual(len(self.servidor.chamadas), antes + 1)
                self.assertEqual(evento["http_status"], status)
                self.assertEqual(evento["error_type"], tipo)
                self.assertNotIn("credencial-teste", saida)

    def test_timeout(self):
        self.servidor.esperar = True
        ambiente = self.ambiente | {"LLM_TIMEOUT_SECONDS": "0.2"}
        codigo, _, evento = self.executar_cli(ambiente=ambiente)
        self.assertEqual(codigo, 1)
        self.assertEqual(evento["error_type"], "timeout")

    def test_rejeita_marcadores_vazios_e_resposta_truncada(self):
        escolha = self.servidor.resposta["choices"][0]
        for conteudo, motivo in (
            ("Em palavras simples: *\nTermos importantes: *\nUm exemplo: *", "stop"),
            (EXPLICACAO, "length"),
        ):
            with self.subTest(motivo=motivo):
                escolha["message"]["content"] = conteudo
                escolha["finish_reason"] = motivo
                codigo, _, evento = self.executar_cli()
                self.assertEqual(codigo, 1)
                self.assertEqual(evento["error_type"], "invalid_response")
                self.assertEqual(evento["cost_usd"], "0.000130000")

    def test_resposta_malformada(self):
        self.servidor.resposta = {"choices": []}
        codigo, _, evento = self.executar_cli()
        self.assertEqual(codigo, 1)
        self.assertEqual(evento["error_type"], "invalid_response")
        self.assertEqual(evento["http_status"], 200)

    def test_grok_usa_custo_exato_e_contabiliza_raciocinio(self):
        self.servidor.resposta["usage"] = {
            "prompt_tokens": 32, "completion_tokens": 9, "total_tokens": 135,
            "completion_tokens_details": {"reasoning_tokens": 94},
            "cost_in_usd_ticks": 158500,
        }
        codigo, _, evento = self.executar_cli()
        self.assertEqual(codigo, 0)
        self.assertEqual(evento["output_tokens"], 103)
        self.assertEqual(evento["cost_usd"], "0.0000158500")
        self.assertEqual(evento["cost_status"], "provider_reported")


    def test_custo_indisponivel_quando_falta_uso_ou_preco(self):
        sem_tarifa = self.ambiente | {"LLM_INPUT_USD_PER_1M": "", "LLM_OUTPUT_USD_PER_1M": ""}
        _, _, evento = self.executar_cli(ambiente=sem_tarifa)
        self.assertEqual(evento["cost_status"], "pricing_not_configured")
        self.assertIsNone(evento["cost_usd"])
        del self.servidor.resposta["usage"]
        _, _, evento = self.executar_cli()
        self.assertEqual(evento["cost_status"], "usage_unavailable")
        self.assertIsNone(evento["cost_usd"])
