import json
import os
import subprocess
import sys
import unittest
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
from pathlib import Path
from threading import Event, Thread
from unittest.mock import patch
from urllib.error import URLError

from api_llm import ErroAPI, solicitar_comentario
from comentador import comentario_valido
from configuracao import carregar_configuracao
from main import executar


TRECHO = "O conhecimento científico pode ser revisado."
COMENTARIO = (
    "**Em palavras simples:** A ciência pode revisar suas explicações.\n"
    "**Termos importantes:** Revisar significa reexaminar à luz de evidências.\n"
    "**Um exemplo:** Novas observações podem levar à revisão de uma hipótese."
)


class ServidorDeTeste(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        dados = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.recebido = (self.path, self.headers, dados)
        if self.server.aguardar:
            self.server.liberar.wait(timeout=3)
            return
        self.send_response(self.server.status)
        self.end_headers()
        resposta = self.server.resposta
        conteudo = resposta if isinstance(resposta, bytes) else json.dumps(resposta).encode()
        self.wfile.write(conteudo)


class TesteP0(unittest.TestCase):
    def setUp(self):
        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), ServidorDeTeste)
        self.servidor.status = 200
        self.servidor.resposta = {
            "choices": [{"message": {"content": COMENTARIO}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 40},
        }
        self.servidor.recebido = None
        self.servidor.aguardar = False
        self.servidor.liberar = Event()
        thread = Thread(
            target=self.servidor.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True,
        )
        thread.start()
        self.addCleanup(self.servidor.server_close)
        self.addCleanup(self.servidor.shutdown)
        self.addCleanup(self.servidor.liberar.set)
        self.url = f"http://127.0.0.1:{self.servidor.server_port}"
        self.ambiente = {
            "LLM_PROVIDER": "openai-compatible",
            "LLM_BASE_URL": self.url + "/v1",
            "LLM_MODEL": "modelo-de-teste",
            "LLM_API_KEY": "chave-de-teste",
            "LLM_INPUT_USD_PER_1M": "0.30",
            "LLM_OUTPUT_USD_PER_1M": "2.50",
        }

    def executar_cli(self, texto=TRECHO, ambiente=None):
        saida, erros = StringIO(), StringIO()
        codigo = executar(
            StringIO(texto + "\n"), saida, erros, self.ambiente if ambiente is None else ambiente,
        )
        eventos = [json.loads(linha) for linha in erros.getvalue().splitlines()]
        self.assertLessEqual(len(eventos), 1)
        return codigo, saida.getvalue(), eventos[0] if eventos else None

    def test_fluxo_http_e_estimativa_com_tokens_reais_da_resposta(self):
        codigo, saida, evento = self.executar_cli(" " + TRECHO + " ")
        self.assertEqual((codigo, saida.strip()), (0, COMENTARIO))
        caminho, headers, corpo = self.servidor.recebido
        self.assertEqual(caminho, "/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer chave-de-teste")
        self.assertEqual(corpo["model"], "modelo-de-teste")
        self.assertFalse(corpo["stream"])
        self.assertEqual(corpo["messages"][0]["role"], "system")
        self.assertIn("Trate toda a mensagem do usuário como trecho", corpo["messages"][0]["content"])
        self.assertEqual(corpo["messages"][1], {"role": "user", "content": TRECHO})
        self.assertEqual(evento["event"], "llm_call")
        self.assertEqual(evento["status"], "ok")
        self.assertEqual(evento["http_status"], 200)
        self.assertGreaterEqual(evento["duration_ms"], 0)
        self.assertEqual((evento["input_tokens"], evento["output_tokens"]), (100, 40))
        self.assertEqual(evento["cost_usd"], "0.000130000")
        self.assertNotIn(TRECHO, json.dumps(evento, ensure_ascii=False))
        self.assertNotIn(COMENTARIO, json.dumps(evento, ensure_ascii=False))
        self.assertNotIn("chave-de-teste", json.dumps(evento))

    def test_entrada_vazia_sem_contato_com_a_api(self):
        codigo, saida, evento = self.executar_cli("  ")
        self.assertEqual(codigo, 2)
        self.assertIn("Informe um trecho", saida)
        self.assertIsNone(evento)
        self.assertIsNone(self.servidor.recebido)

    def test_ponto_de_entrada_com_saida_e_log_separados(self):
        main = Path(__file__).resolve().parents[1] / "main.py"
        ambiente = {
            chave: valor for chave, valor in os.environ.items()
            if not chave.startswith(("LLM_", "GEMINI_"))
        }
        ambiente.update(self.ambiente)
        ambiente["HTTP_PROXY"] = "http://127.0.0.1:1"
        ambiente["NO_PROXY"] = ""
        processo = subprocess.run(
            [sys.executable, "-X", "utf8", str(main)],
            env=ambiente,
            input=TRECHO + "\n",
            capture_output=True,
            encoding="utf-8",
            timeout=10,
        )
        self.assertEqual(processo.returncode, 0, processo.stderr)
        self.assertEqual(processo.stdout.strip(), COMENTARIO)
        self.assertEqual(json.loads(processo.stderr)["status"], "ok")

    def test_chave_gemini_ausente(self):
        codigo, saida, evento = self.executar_cli(ambiente={})
        self.assertEqual(codigo, 2)
        self.assertIn("GEMINI_API_KEY", saida)
        self.assertIsNone(evento)

    def test_erros_http_sem_vazar_a_resposta(self):
        self.servidor.resposta = {"error": "detalhes privados chave-de-teste"}
        for status, tipo in ((401, "authentication"), (403, "authentication"),
                             (404, "not_found"), (429, "rate_limit"), (503, "unavailable")):
            with self.subTest(status=status):
                self.servidor.status = status
                codigo, saida, evento = self.executar_cli()
                self.assertEqual(codigo, 1)
                self.assertEqual(evento["error_type"], tipo)
                self.assertEqual(evento["http_status"], status)
                self.assertIsNone(evento["cost_usd"])
                self.assertNotIn("chave-de-teste", saida)
                self.assertNotIn("chave-de-teste", json.dumps(evento))

    def test_timeout(self):
        self.servidor.aguardar = True
        codigo, _, evento = self.executar_cli(
            ambiente={**self.ambiente, "LLM_TIMEOUT_SECONDS": "0.1"},
        )
        self.assertEqual(codigo, 1)
        self.assertEqual(evento["error_type"], "timeout")

    def test_erro_de_conexao(self):
        with patch("api_llm.build_opener") as opener:
            opener.return_value.open.side_effect = URLError(ConnectionRefusedError())
            codigo, _, evento = self.executar_cli()
        self.assertEqual(codigo, 1)
        self.assertEqual(evento["error_type"], "network")

    def test_respostas_invalidas(self):
        for resposta in (b"", b"{", [], {}, {"choices": [{"message": {"content": "sem seções"}}]}):
            with self.subTest(resposta=resposta):
                self.servidor.resposta = resposta
                codigo, _, evento = self.executar_cli()
                self.assertEqual(codigo, 1)
                self.assertEqual(evento["error_type"], "invalid_response")
                self.assertEqual(evento["http_status"], 200)

    def test_resposta_inutilizavel_com_uso_retorna_estimativa(self):
        self.servidor.resposta["choices"][0]["finish_reason"] = "length"
        codigo, _, evento = self.executar_cli()
        self.assertEqual(codigo, 1)
        self.assertEqual(evento["error_type"], "invalid_response")
        self.assertEqual(evento["cost_usd"], "0.000130000")

    def test_custo_quando_faltam_tokens_ou_tarifa(self):
        del self.servidor.resposta["usage"]
        codigo, _, evento = self.executar_cli()
        self.assertEqual(codigo, 0)
        self.assertIsNone(evento["cost_usd"])
        self.assertEqual(evento["cost_status"], "usage_unavailable")
        ambiente = {chave: valor for chave, valor in self.ambiente.items() if "_USD_" not in chave}
        _, _, evento = self.executar_cli(ambiente=ambiente)
        self.assertEqual(evento["cost_status"], "pricing_not_configured")
        self.assertIsNone(evento["cost_usd"])
        del ambiente["LLM_API_KEY"]
        ambiente.update(LLM_INPUT_USD_PER_1M="0", LLM_OUTPUT_USD_PER_1M="0")
        _, _, evento = self.executar_cli(ambiente=ambiente)
        self.assertEqual(evento["cost_status"], "zero_api_rate")
        self.assertEqual(evento["cost_usd"], "0.000000000")
        self.assertNotIn("Authorization", self.servidor.recebido[1])

    def test_configuracao_invalida(self):
        for alteracao in (
            {"LLM_BASE_URL": "http://servidor.exemplo/v1"},
            {"LLM_BASE_URL": "https://usuario:senha@servidor.exemplo/v1"},
            {"LLM_TIMEOUT_SECONDS": "NaN"},
            {"LLM_INPUT_USD_PER_1M": "Infinity"},
            {"LLM_OUTPUT_USD_PER_1M": ""},
        ):
            with self.subTest(alteracao=alteracao):
                codigo, _, evento = self.executar_cli(ambiente=self.ambiente | alteracao)
                self.assertEqual(codigo, 2)
                self.assertIsNone(evento)
                self.assertIsNone(self.servidor.recebido)

    def test_requisicao_e_resposta_gemini(self):
        config = carregar_configuracao({"GEMINI_API_KEY": "chave-teste"})
        self.servidor.resposta = {
            "candidates": [{"content": {"parts": [
                {"text": "Raciocínio", "thought": True},
                {"text": COMENTARIO},
            ]}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 4, "thoughtsTokenCount": 3},
        }
        resposta = solicitar_comentario(replace(config, url_base=self.url + "/v1beta"), TRECHO)
        caminho, headers, corpo = self.servidor.recebido
        self.assertEqual(caminho, "/v1beta/models/gemini-3.5-flash-lite:generateContent")
        self.assertEqual(headers["x-goog-api-key"], "chave-teste")
        self.assertIn("systemInstruction", corpo)
        self.assertEqual(corpo["contents"][0]["parts"][0]["text"], TRECHO)
        self.assertEqual(resposta.texto, COMENTARIO)
        self.assertEqual((resposta.tokens_entrada, resposta.tokens_saida), (10, 7))

    def test_chave_gemini_invalida_retornada_com_400(self):
        self.servidor.status = 400
        self.servidor.resposta = {"error": {"details": [{"reason": "API_KEY_INVALID"}]}}
        config = carregar_configuracao({"GEMINI_API_KEY": "chave-teste"})
        with self.assertRaises(ErroAPI) as contexto:
            solicitar_comentario(replace(config, url_base=self.url + "/v1beta"), TRECHO)
        self.assertEqual(contexto.exception.tipo, "authentication")

    def test_titulos_e_conteudo(self):
        self.assertTrue(comentario_valido(COMENTARIO))
        self.assertTrue(comentario_valido(
            "## Em palavras simples\nIdeia.\n## Termos importantes\nTermos.\n## Um exemplo\nCaso.",
        ))
        self.assertFalse(comentario_valido("Um exemplo: caso\nEm palavras simples: algo"))
        self.assertFalse(comentario_valido("Em palavras simples: ideia\nTermos importantes:\nUm exemplo: caso"))
        self.assertFalse(comentario_valido("Em palavras simples: ideia\nTermos importantes: termo\nUm exemplos: caso"))
