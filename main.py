"""Interface de terminal do P0."""

import json
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from time import perf_counter

from api_llm import ErroAPI, solicitar_comentario
from comentador import comentario_valido, ler_trecho
from configuracao import ErroConfiguracao, carregar_configuracao


ARQUIVO_LOG = Path(__file__).with_name("p0-chamadas.log")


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


def registrar_chamada(erros, config, inicio, resposta, falha):
    if resposta is None:
        custo, origem_custo = None, "usage_unavailable"
    else:
        custo, origem_custo = estimar_custo(config.tarifas, resposta)

    evento = {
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
    print(json.dumps(evento), file=erros, flush=True)


def executar(entrada, saida, erros, ambiente):
    trecho = ler_trecho(entrada, saida)
    if not trecho:
        print("Informe um texto ou conceito para explicar.", file=saida)
        return 2
    try:
        config = carregar_configuracao(ambiente)
    except ErroConfiguracao as erro:
        print(erro, file=saida)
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
    registrar_chamada(erros, config, inicio, resposta, falha)

    if falha:
        print(falha, file=saida)
        return 1
    print(resposta.texto, file=saida)
    return 0


def executar_terminal(entrada, saida, erros, ambiente, caminho_log=ARQUIVO_LOG):
    try:
        log = caminho_log.open("a", encoding="utf-8")
    except OSError:
        print(f"Não foi possível abrir o log em {caminho_log}.", file=erros)
        return 2
    with log:
        return executar(entrada, saida, log, ambiente)


if __name__ == "__main__":
    raise SystemExit(executar_terminal(sys.stdin, sys.stdout, sys.stderr, os.environ))
