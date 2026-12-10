"""Grafo do comentador e integração com o modelo."""

from dataclasses import dataclass
from typing import TypedDict
from urllib.parse import urlsplit

import httpx
from langchain_core.messages import AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from openai import APIConnectionError, APIError, APIStatusError, APITimeoutError

from comentador import INSTRUCAO


PROMPT = ChatPromptTemplate.from_messages([("system", INSTRUCAO), ("human", "{trecho}")])

MENSAGENS = {
    "authentication": "Confira a chave e a permissão para usar o modelo.",
    "not_found": "Modelo não encontrado. Confira o identificador em LLM_MODEL.",
    "quota_exhausted": "Confira o saldo de créditos e os limites de gastos no painel do provedor.",
    "rate_limit": "Limite temporário de requisições ou tokens atingido. Aguarde e tente novamente.",
    "timeout": "A API demorou demais para responder.",
    "network": "Não foi possível conectar à API. Confira a conexão.",
    "unavailable": "A API está indisponível. Tente novamente mais tarde.",
    "request_rejected": "A API recusou a solicitação. Confira o modelo e a configuração.",
    "invalid_response": "A API não retornou uma explicação utilizável com as três seções.",
}

CODIGOS_DE_COTA = (
    "insufficient_quota",
    "credit_balance_exhausted",
    "organization_spend_limit_exceeded",
    "project_spend_limit_exceeded",
    "api_key_spend_limit_exceeded",
    "organization_usage_limit_exceeded",
)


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
    status_http: int | None
    custo_reportado_ticks: int | None


class Estado(TypedDict, total=False):
    trecho: str
    resposta: AIMessage


def criar_fluxo(modelo):
    cadeia = PROMPT | modelo

    def explicar(estado: Estado):
        return {"resposta": cadeia.invoke({"trecho": estado["trecho"]})}

    grafo = StateGraph(Estado)
    grafo.add_node("explicar", explicar)
    grafo.add_edge(START, "explicar")
    grafo.add_edge("explicar", END)
    return grafo.compile()


def classificar_status(status, codigo=None, tipo=None):
    if status == 429 and (codigo in CODIGOS_DE_COTA or tipo == "insufficient_quota"):
        return "quota_exhausted"
    tipos = {
        401: "authentication", 403: "authentication", 404: "not_found",
        408: "timeout", 429: "rate_limit", 498: "unavailable", 504: "timeout",
    }
    return tipos.get(status, "unavailable" if status >= 500 else "request_rejected")


def solicitar_comentario(config, trecho):
    status_http = None

    def registrar_status(resposta):
        nonlocal status_http
        status_http = resposta.status_code

    local = urlsplit(config.url_base).hostname in {"localhost", "127.0.0.1", "::1"}
    with httpx.Client(
        follow_redirects=False,
        trust_env=not local,
        event_hooks={"response": [registrar_status]},
    ) as cliente:
        modelo = ChatOpenAI(
            model=config.modelo,
            api_key=config.chave,
            base_url=config.url_base,
            timeout=config.timeout,
            max_retries=0,
            use_responses_api=False,
            http_client=cliente,
        )
        try:
            with tracing_context(enabled=False):
                resposta = criar_fluxo(modelo).invoke({"trecho": trecho})["resposta"]
        except APITimeoutError:
            raise ErroAPI("timeout", status_http) from None
        except APIConnectionError:
            raise ErroAPI("network", status_http) from None
        except APIStatusError as erro:
            tipo = classificar_status(erro.status_code, erro.code, erro.type)
            raise ErroAPI(tipo, erro.status_code) from None
        except (APIError, ValueError, TypeError, AttributeError, IndexError):
            raise ErroAPI("invalid_response", status_http) from None

    terminou = resposta.response_metadata.get("finish_reason") in (None, "stop")
    texto = resposta.text.strip() if terminou else ""
    uso = resposta.response_metadata.get("token_usage") or {}
    entrada = contar(uso.get("prompt_tokens", uso.get("input_tokens")))
    saida = contar(uso.get("completion_tokens", uso.get("output_tokens")))
    custo_ticks = None
    if config.provedor == "grok":
        custo_ticks = contar(uso.get("cost_in_usd_ticks"))
        total = contar(uso.get("total_tokens"))
        if entrada is not None and saida is not None and total is not None:
            # Grok pode reportar tokens de raciocínio separadamente na resposta.
            saida = max(saida, total - entrada)
    return Resposta(
        texto,
        entrada,
        saida,
        status_http,
        custo_ticks,
    )


def contar(valor):
    return valor if type(valor) is int and valor >= 0 else None
