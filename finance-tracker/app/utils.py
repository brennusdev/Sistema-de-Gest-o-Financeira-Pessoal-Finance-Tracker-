"""Utilidades compartilhadas de parsing e validação."""
from datetime import datetime
from decimal import Decimal, InvalidOperation

VALOR_MAXIMO = Decimal("99999999.99")  # cabe em Numeric(10, 2)
SENHA_MINIMA = 8


def parse_data(valor_str, padrao=None):
    """Converte 'YYYY-MM-DD' em date; devolve `padrao` se inválido."""
    try:
        return datetime.strptime(valor_str, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return padrao


def parse_valor(valor_str):
    """Interpreta um valor monetário aceitando '1234,56' e '1.234,56'.

    Devolve Decimal ou None quando o texto não é um número válido.
    """
    if valor_str is None:
        return None
    texto = str(valor_str).strip().replace("R$", "").replace(" ", "")
    if not texto:
        return None
    if "," in texto and "." in texto:
        # Formato pt-BR com separador de milhar: 1.234,56
        texto = texto.replace(".", "").replace(",", ".")
    elif "," in texto:
        texto = texto.replace(",", ".")
    try:
        return Decimal(texto)
    except (InvalidOperation, ValueError):
        return None


def valor_valido(valor, permitir_zero=False):
    """Valida magnitude de um Decimal já interpretado."""
    if valor is None:
        return False
    if valor < 0 or (valor == 0 and not permitir_zero):
        return False
    return valor <= VALOR_MAXIMO
