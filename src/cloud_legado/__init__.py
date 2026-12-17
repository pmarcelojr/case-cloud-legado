"""Integração cloud ⇄ legado simulada (case de portfólio, dados fictícios)."""

from .conciliacao import ResultadoConciliacao, conciliar
from .layout import Ordem, Retorno, gerar_remessa, gerar_retorno_exemplo, ler_retorno
from .processador import ProcessadorRetornos, com_retry

__all__ = [
    "Ordem",
    "ProcessadorRetornos",
    "ResultadoConciliacao",
    "Retorno",
    "com_retry",
    "conciliar",
    "gerar_remessa",
    "gerar_retorno_exemplo",
    "ler_retorno",
]
