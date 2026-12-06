"""Integração HTTP com Gemini e servidores compatíveis com Chat Completions."""

import json
from dataclasses import dataclass
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from comentador import INSTRUCAO
from configuracao import HOSTS_LOCAIS


MENSAGENS = {
    "authentication": "Falha de autenticação ou permissão. Confira a chave e o acesso ao modelo.",
    "not_found": "Modelo ou endpoint não encontrado. Confira a URL base e o identificador do modelo.",
    "rate_limit": "O limite de uso foi atingido. Confira a cota e tente novamente mais tarde.",
    "timeout": "A API levou tempo demais para responder. Tente novamente ou ajuste o tempo limite.",
    "network": "Não foi possível conectar à API. Confira a conexão e o endereço do serviço.",
    "unavailable": "A API está indisponível. Tente novamente mais tarde.",
    "request_rejected": "A API recusou a solicitação. Confira a configuração do provedor e do modelo.",
    "invalid_response": "A API não retornou uma explicação utilizável com as três seções esperadas.",
}


class ErroAPI(Exception):
    def __init__(self, tipo, status_http=None):
        super().__init__(MENSAGENS[tipo])
        self.tipo = tipo
        self.status_http = status_http


@dataclass(frozen=True)
class Resposta:
    texto: str
    tokens_entrada: int | None
    tokens_saida: int | None
    status_http: int


class SemRedirecionamento(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def objeto(valor):
    return valor if isinstance(valor, dict) else {}


def lista(valor):
    return valor if isinstance(valor, list) else []


def primeiro_objeto(valor):
    itens = lista(valor)
    return objeto(itens[0]) if itens else {}


def tokens(valor):
    return valor if type(valor) is int and valor >= 0 else None


def montar_requisicao(config, trecho):
    cabecalhos = {"Content-Type": "application/json", "Accept": "application/json"}
    if config.provedor == "gemini":
        modelo = quote(config.modelo.removeprefix("models/"), safe="")
        url = f"{config.url_base}/models/{modelo}:generateContent"
        cabecalhos["x-goog-api-key"] = config.chave
        corpo = {
            "systemInstruction": {"parts": [{"text": INSTRUCAO}]},
            "contents": [{"role": "user", "parts": [{"text": trecho}]}],
            "generationConfig": {"temperature": 0.2},
        }
    else:
        url = f"{config.url_base}/chat/completions"
        if config.chave:
            cabecalhos["Authorization"] = f"Bearer {config.chave}"
        corpo = {
            "model": config.modelo,
            "messages": [
                {"role": "system", "content": INSTRUCAO},
                {"role": "user", "content": trecho},
            ],
            "stream": False,
        }
    dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
    return Request(url, data=dados, headers=cabecalhos, method="POST")


def extrair_resposta(dados, provedor, status):
    if provedor == "gemini":
        candidato = primeiro_objeto(dados.get("candidates"))
        partes = lista(objeto(candidato.get("content")).get("parts"))
        textos = [
            parte["text"]
            for parte in partes
            if isinstance(parte, dict)
            and isinstance(parte.get("text"), str)
            and not parte.get("thought")
        ]
        texto = "\n".join(textos) if candidato.get("finishReason") in (None, "STOP") else ""
        uso = objeto(dados.get("usageMetadata"))
        entrada = tokens(uso.get("promptTokenCount"))
        candidato_tokens = tokens(uso.get("candidatesTokenCount"))
        raciocinio = tokens(uso.get("thoughtsTokenCount", 0))
        saida = (
            candidato_tokens + raciocinio
            if candidato_tokens is not None and raciocinio is not None
            else None
        )
    else:
        escolha = primeiro_objeto(dados.get("choices"))
        conteudo = objeto(escolha.get("message")).get("content")
        texto = conteudo if escolha.get("finish_reason") in (None, "stop") else ""
        uso = objeto(dados.get("usage"))
        entrada = tokens(uso.get("prompt_tokens"))
        saida = tokens(uso.get("completion_tokens"))
    return Resposta(texto.strip() if isinstance(texto, str) else "", entrada, saida, status)


def erro_http(erro, provedor):
    status = erro.code
    if provedor == "gemini" and status == 400:
        try:
            dados = objeto(json.loads(erro.read(65536)))
            detalhes = lista(objeto(dados.get("error")).get("details"))
            if any(objeto(item).get("reason") == "API_KEY_INVALID" for item in detalhes):
                return ErroAPI("authentication", status)
        except (ValueError, OSError, HTTPException, RecursionError):
            pass
    tipos = {
        401: "authentication",
        403: "authentication",
        404: "not_found",
        408: "timeout",
        429: "rate_limit",
        504: "timeout",
    }
    return ErroAPI(tipos.get(status, "unavailable" if status >= 500 else "request_rejected"), status)


def solicitar_comentario(config, trecho):
    requisicao = montar_requisicao(config, trecho)
    handlers = [SemRedirecionamento()]
    if urlsplit(config.url_base).hostname in HOSTS_LOCAIS:
        handlers.append(ProxyHandler({}))
    cliente = build_opener(*handlers)
    status = None
    try:
        with cliente.open(requisicao, timeout=config.timeout) as resposta:
            status = resposta.status
            dados = json.load(resposta)
    except HTTPError as erro:
        with erro:
            raise erro_http(erro, config.provedor) from None
    except URLError as erro:
        tipo = "timeout" if isinstance(erro.reason, TimeoutError) else "network"
        raise ErroAPI(tipo) from None
    except TimeoutError:
        raise ErroAPI("timeout", status) from None
    except (OSError, HTTPException):
        raise ErroAPI("network", status) from None
    except (ValueError, RecursionError):
        raise ErroAPI("invalid_response", status) from None
    if not isinstance(dados, dict):
        raise ErroAPI("invalid_response", status)
    return extrair_resposta(dados, config.provedor, status)
