"""Configuração do fluxo via variáveis de ambiente."""

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from math import isfinite
from urllib.parse import urlsplit


MODELO_GEMINI = "gemini-3.5-flash-lite"
TARIFA_GEMINI = (Decimal("0.30"), Decimal("2.50"))
HOSTS_LOCAIS = {"localhost", "127.0.0.1", "::1"}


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


def ler_tarifas(ambiente, provedor, modelo):
    entrada = ambiente.get("LLM_INPUT_USD_PER_1M", "").strip()
    saida = ambiente.get("LLM_OUTPUT_USD_PER_1M", "").strip()
    if not entrada and not saida:
        if provedor == "gemini" and modelo == MODELO_GEMINI:
            return TARIFA_GEMINI
        return None
    try:
        tarifas = (Decimal(entrada), Decimal(saida))
    except InvalidOperation:
        raise ErroConfiguracao("Informe as duas tarifas em USD, usando ponto decimal.") from None
    if any(not valor.is_finite() or not 0 <= valor <= 1_000_000 for valor in tarifas):
        raise ErroConfiguracao("As duas tarifas devem estar entre 0 e 1000000 USD por milhão.")
    return tarifas


def validar_url(url, chave):
    try:
        partes = urlsplit(url)
        portas_validas = partes.port is None or partes.port > 0
    except ValueError:
        raise ErroConfiguracao("Informe uma LLM_BASE_URL HTTP ou HTTPS válida.") from None
    if (
        partes.scheme not in {"http", "https"}
        or not partes.hostname
        or not portas_validas
        or partes.username is not None
        or partes.query
        or partes.fragment
        or any(caractere.isspace() for caractere in url)
    ):
        raise ErroConfiguracao("Informe LLM_BASE_URL sem credenciais, consulta ou fragmento.")
    if chave and partes.scheme == "http" and partes.hostname not in HOSTS_LOCAIS:
        raise ErroConfiguracao("Use HTTPS para enviar a chave a um servidor remoto.")


def carregar_configuracao(ambiente):
    provedor = ambiente.get("LLM_PROVIDER", "gemini").strip().lower()
    if provedor == "gemini":
        modelo = ambiente.get("GEMINI_MODEL", "").strip() or MODELO_GEMINI
        url = "https://generativelanguage.googleapis.com/v1beta"
        chave = ambiente.get("GEMINI_API_KEY", "").strip()
        if not chave:
            raise ErroConfiguracao("Defina GEMINI_API_KEY para usar a API Gemini.")
    elif provedor == "openai-compatible":
        modelo = ambiente.get("LLM_MODEL", "").strip()
        url = ambiente.get("LLM_BASE_URL", "").strip().rstrip("/")
        chave = ambiente.get("LLM_API_KEY", "").strip()
        if not modelo or not url:
            raise ErroConfiguracao("Defina LLM_BASE_URL e LLM_MODEL para a API compatível.")
        validar_url(url, chave)
    else:
        raise ErroConfiguracao("Use gemini ou openai-compatible em LLM_PROVIDER.")

    if chave and (not chave.isascii() or not chave.isprintable()):
        raise ErroConfiguracao("Confira se a chave da API contém apenas caracteres válidos.")
    try:
        timeout = float(ambiente.get("LLM_TIMEOUT_SECONDS", "60"))
    except ValueError:
        timeout = 0
    if not isfinite(timeout) or not 0 < timeout <= 3600:
        raise ErroConfiguracao("LLM_TIMEOUT_SECONDS deve ser maior que zero e até 3600.")

    tarifas = ler_tarifas(ambiente, provedor, modelo)
    return Configuracao(provedor, modelo, url, chave, timeout, tarifas)
