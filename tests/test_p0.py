import json
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import patch

from configuracao import PROVEDORES, carregar_configuracao
from main import executar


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
        if self.server.desconectar:
            self.close_connection = True
            return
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
        servidor.desconectar = False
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

    def test_terminal_salva_as_tres_respostas_markdown_e_logs_separados(self):
        tabela = (
            "| Critério | Flow Matching | Difusão |\n"
            "| --- | --- | --- |\n"
            "| Treino | Aprende um campo de velocidades | Aprende a reverter ruído |"
        )
        casos = (
            ("Explique o ser puro em Hegel.", "Hegel discute o ser sem determinações."),
            ("Compare Flow Matching e difusão em uma tabela Markdown.", tabela),
            ("Explique a hipótese de Riemann.", "A conjectura trata dos zeros não triviais."),
        )
        with TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            ambiente = self.ambiente | {
                "LLM_PROVIDER": "groq",
                "GROQ_API_KEY": "credencial-groq",
                "LLM_MODEL": "openai/gpt-oss-20b",
            }
            segunda = self.servidor.resposta["choices"][0]["message"]
            esperadas = set()
            with patch.dict(PROVEDORES, {"groq": (self.url, "GROQ_API_KEY")}):
                for pedido, explicacao in casos:
                    conteudo = (
                        f"## Em palavras simples\n\n{explicacao}\n\n"
                        "## Termos importantes\n\n**Conceito:** explicação.\n\n"
                        "## Um exemplo\n\nExemplo prático."
                    )
                    segunda["content"] = conteudo
                    saida, erros = StringIO(), StringIO()
                    codigo = executar(StringIO(pedido), saida, erros, ambiente, raiz)
                    self.assertEqual(codigo, 0)
                    self.assertEqual(saida.getvalue(), conteudo + "\n")
                    self.assertEqual(erros.getvalue(), "")
                    esperadas.add(conteudo + "\n")

            logs = {arq.stem: arq for arq in (raiz / "logs").glob("*.json")}
            respostas = {arq.stem: arq for arq in (raiz / "respostas_IA").glob("*.md")}
            self.assertEqual(len(logs), 3)
            self.assertEqual(logs.keys(), respostas.keys())
            self.assertEqual(
                {arq.read_text(encoding="utf-8") for arq in respostas.values()}, esperadas,
            )
            assuntos = {nome.split("_", 1)[0] for nome in logs}
            self.assertEqual(assuntos, {
                "ser-puro-hegel",
                "flow-matching-difusao-tabela-markdown",
                "hipotese-riemann",
            })
            for nome, arq in logs.items():
                registro = arq.read_text(encoding="utf-8")
                evento = json.loads(registro)
                self.assertTrue(nome.endswith("_" + evento["request_id"][:12]))
                self.assertEqual(evento["provider"], "groq")
                self.assertEqual(evento["model"], "openai/gpt-oss-20b")
                self.assertEqual(evento["http_status"], 200)
                self.assertEqual(evento["cost_usd"], "0.000130000")
                self.assertGreaterEqual(evento["duration_ms"], 0)
                for privado in ("credencial-groq", *[pedido for pedido, _ in casos]):
                    self.assertNotIn(privado, registro)

    def test_terminal_salva_apenas_o_log_quando_a_chamada_falha(self):
        self.servidor.status = 503
        with TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            with patch.dict(PROVEDORES, {"grok": (self.url, "XAI_API_KEY")}):
                codigo = executar(StringIO(PEDIDO), StringIO(), StringIO(), self.ambiente, raiz)
            self.assertEqual(codigo, 1)
            log, = (raiz / "logs").glob("*.json")
            self.assertEqual(json.loads(log.read_text(encoding="utf-8"))["http_status"], 503)
            self.assertEqual(list((raiz / "respostas_IA").glob("*.md")), [])

    def test_pergunta_repetida_nao_sobrescreve_nem_expoe_a_chave_no_nome(self):
        with TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            with patch.dict(PROVEDORES, {"grok": (self.url, "XAI_API_KEY")}):
                for _ in range(2):
                    codigo = executar(
                        StringIO("credencial-teste"), StringIO(), StringIO(), self.ambiente, raiz,
                    )
                    self.assertEqual(codigo, 0)
            arquivos = list((raiz / "respostas_IA").glob("pergunta_*.md"))
            self.assertEqual(len(arquivos), 2)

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
        for status, tipo in ((401, "authentication"), (403, "authentication"),
                             (404, "not_found"), (429, "rate_limit"),
                             (498, "unavailable"), (503, "unavailable")):
            with self.subTest(status=status):
                self.servidor.status = status
                antes = len(self.servidor.chamadas)
                codigo, saida, evento = self.executar_cli()
                self.assertEqual(codigo, 1)
                self.assertEqual(len(self.servidor.chamadas), antes + 1)
                self.assertEqual(evento["http_status"], status)
                self.assertEqual(evento["error_type"], tipo)
                self.assertNotIn("credencial-teste", saida)

    def test_429_com_creditos_esgotados_ou_limite_de_gastos(self):
        self.servidor.status = 429
        for erro in (
            {"code": "credit_balance_exhausted"},
            {"code": "project_spend_limit_exceeded"},
            {"type": "insufficient_quota"},
        ):
            with self.subTest(erro=erro):
                self.servidor.resposta = {
                    "error": {"message": "detalhe privado do provedor", **erro},
                }
                codigo, saida, evento = self.executar_cli()
                self.assertEqual(codigo, 1)
                self.assertEqual(evento["error_type"], "quota_exhausted")
                self.assertIsNone(evento["cost_usd"])
                self.assertIn("saldo", saida)
                self.assertNotIn("detalhe privado", saida)
                self.assertNotIn("detalhe privado", json.dumps(evento))

    def test_conexao_interrompida(self):
        self.servidor.desconectar = True
        codigo, _, evento = self.executar_cli()
        self.assertEqual(codigo, 1)
        self.assertEqual(evento["error_type"], "network")
        self.assertIsNone(evento["http_status"])
        self.assertEqual(len(self.servidor.chamadas), 1)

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

    def test_resposta_em_blocos_de_texto(self):
        self.servidor.resposta["choices"][0]["message"]["content"] = [
            {"type": "text", "text": EXPLICACAO},
        ]
        codigo, saida, evento = self.executar_cli()
        self.assertEqual((codigo, saida), (0, EXPLICACAO))
        self.assertEqual(evento["status"], "ok")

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
