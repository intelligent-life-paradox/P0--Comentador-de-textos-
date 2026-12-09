"""Configuração do fluxo via variáveis de ambiente."""

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from math import isfinite


PROVEDORES = {
    "grok": ("https://api.x.ai/v1", "XAI_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
}


class ErroConfiguracao(ValueError):
    pass


@dataclass(frozen=True)
class Configuracao:
    provedor: str
    modelo: str
    url_base: str
    chave: str = field(repr=False)
    timeout: float
    tarifas: tuple[Decimal, Decimal] | None


def ler_tarifas(ambiente):
    entrada = ambiente.get("LLM_INPUT_USD_PER_1M", "").strip()
    saida = ambiente.get("LLM_OUTPUT_USD_PER_1M", "").strip()
    if not entrada and not saida:
        return None
    try:
        tarifas = (Decimal(entrada), Decimal(saida))
    except InvalidOperation:
        raise ErroConfiguracao("Informe as duas tarifas em USD, usando ponto decimal.") from None
    if any(not valor.is_finite() or not 0 <= valor <= 1_000_000 for valor in tarifas):
        raise ErroConfiguracao("As duas tarifas devem estar entre 0 e 1000000 USD por milhão.")
    return tarifas


def carregar_configuracao(ambiente):
    provedor = ambiente.get("LLM_PROVIDER", "grok").strip().lower()
    if provedor not in PROVEDORES:
        raise ErroConfiguracao("Use grok, groq ou openai em LLM_PROVIDER.")
    url, nome_chave = PROVEDORES[provedor]
    chave = ambiente.get(nome_chave, "").strip()
    modelo = ambiente.get("LLM_MODEL", "").strip()
    if not chave:
        raise ErroConfiguracao(f"Defina {nome_chave} para usar o provedor selecionado.")
    if not chave.isascii() or not chave.isprintable():
        raise ErroConfiguracao("Confira se a chave da API contém apenas caracteres válidos.")
    if not modelo:
        raise ErroConfiguracao("Defina LLM_MODEL com o identificador do modelo na sua conta.")

    try:
        timeout = float(ambiente.get("LLM_TIMEOUT_SECONDS", "60"))
    except ValueError:
        timeout = 0
    if not isfinite(timeout) or not 0 < timeout <= 3600:
        raise ErroConfiguracao("LLM_TIMEOUT_SECONDS deve ser maior que zero e até 3600.")

    return Configuracao(provedor, modelo, url, chave, timeout, ler_tarifas(ambiente))
