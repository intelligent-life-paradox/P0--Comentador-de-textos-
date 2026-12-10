"""Interface de terminal do P0."""

import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from api_llm import ErroAPI, solicitar_comentario
from comentador import comentario_valido, ler_trecho
from configuracao import ErroConfiguracao, carregar_configuracao


PASTA_RESPOSTAS = Path(__file__).with_name("respostas")
PALAVRAS_DE_PEDIDO = frozenset(
    "a ao as com compare da das de do dos e em entre explique faca iniciante me "
    "na nas no nos o os para pede pedido por que se sobre um uma".split()
)


def estimar_custo(tarifas, resposta):
    if resposta.custo_reportado_ticks is not None:
        valor = Decimal(resposta.custo_reportado_ticks) / 10_000_000_000
        return format(valor, '.10f'), 'provider_reported'
    if tarifas is None:
        return None, "pricing_not_configured"
    entrada, saida = tarifas
    if not entrada and not saida:
        return "0.000000000", "zero_api_rate"
    if resposta.tokens_entrada is None or resposta.tokens_saida is None:
        return None, "usage_unavailable"
    valor = (resposta.tokens_entrada * entrada + resposta.tokens_saida * saida) / 1_000_000
    return format(valor, ".9f"), "estimated"


def montar_registro(config, inicio, resposta, falha):
    if resposta is None:
        custo, origem_custo = None, "usage_unavailable"
    else:
        custo, origem_custo = estimar_custo(config.tarifas, resposta)

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "event": "llm_call",
        "status": "error" if falha else "ok",
        "provider": config.provedor,
        "model": config.modelo,
        "http_status": falha.status_http if falha else resposta.status_http,
        "duration_ms": round((perf_counter() - inicio) * 1000),
        "input_tokens": resposta.tokens_entrada if resposta else None,
        "output_tokens": resposta.tokens_saida if resposta else None,
        "cost_usd": custo,
        "cost_status": origem_custo,
        "error_type": falha.tipo if falha else None,
    }


def nome_assunto(trecho):
    normalizado = unicodedata.normalize("NFKD", trecho.lower())
    sem_acentos = "".join(letra for letra in normalizado if not unicodedata.combining(letra))
    palavras = re.findall(r"[a-z0-9]+", sem_acentos)
    relevantes = [palavra for palavra in palavras if palavra not in PALAVRAS_DE_PEDIDO]
    return "-".join(relevantes[:5])[:48].rstrip("-") or "pergunta"


def salvar_resultado(pasta, evento, texto, assunto):
    horario = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H-%M-%SZ")
    identificador = uuid4().hex
    nome_base = f"{assunto}_{horario}_{identificador[:12]}"
    evento["request_id"] = identificador
    log = pasta / "logs" / f"{nome_base}.json"
    log.write_text(json.dumps(evento, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if texto is not None:
        resposta = pasta / "respostas_IA" / f"{nome_base}.md"
        resposta.write_text(texto + "\n", encoding="utf-8")


def executar(entrada, saida, erros, ambiente, pasta_respostas=None):
    trecho = ler_trecho(entrada, saida)
    if not trecho:
        print("Informe um texto ou conceito para explicar.", file=saida)
        return 2
    try:
        config = carregar_configuracao(ambiente)
    except ErroConfiguracao as erro:
        print(erro, file=saida)
        return 2

    if pasta_respostas is not None:
        try:
            (pasta_respostas / "logs").mkdir(parents=True, exist_ok=True)
            (pasta_respostas / "respostas_IA").mkdir(parents=True, exist_ok=True)
        except OSError:
            print(f"Não foi possível preparar a pasta {pasta_respostas}.", file=erros)
            return 2

    inicio = perf_counter()
    resposta = None
    falha = None
    try:
        resposta = solicitar_comentario(config, trecho)
        if not comentario_valido(resposta.texto):
            raise ErroAPI("invalid_response", resposta.status_http)
    except ErroAPI as erro:
        falha = erro
    evento = montar_registro(config, inicio, resposta, falha)
    if pasta_respostas is None:
        print(json.dumps(evento), file=erros, flush=True)
    else:
        try:
            assunto = nome_assunto(trecho.replace(config.chave, " "))
            texto = resposta.texto if falha is None else None
            salvar_resultado(pasta_respostas, evento, texto, assunto)
        except OSError:
            print(f"Não foi possível salvar todos os arquivos em {pasta_respostas}.", file=erros)
            return 2

    if falha:
        print(falha, file=saida)
        return 1
    print(resposta.texto, file=saida)
    return 0


if __name__ == "__main__":
    raise SystemExit(executar(sys.stdin, sys.stdout, sys.stderr, os.environ, PASTA_RESPOSTAS))
