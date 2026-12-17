"""Demonstração de ponta a ponta com dados fictícios.

Uso: PYTHONPATH=src python3 -m cloud_legado
"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from .layout import Ordem, Retorno, gerar_remessa, gerar_retorno_exemplo
from .processador import ProcessadorRetornos

RAIZ = Path(__file__).resolve().parents[2]


def main() -> None:
    hoje = date(2026, 12, 17)
    ordens = [
        Ordem(1, "123456", "FUNDOA", "A", Decimal("1000.00"), hoje),
        Ordem(2, "123456", "FUNDOA", "R", Decimal("250.50"), hoje),
        Ordem(3, "789012", "FUNDOB", "A", Decimal("5000.00"), hoje),
    ]

    remessa = gerar_remessa(ordens, hoje)
    print("=== Arquivo de remessa gerado ===")
    print(remessa)

    # O legado simulado confirma 1 e 2, e recusa a 3.
    retorno = gerar_retorno_exemplo(
        [
            Retorno(1, "OK", "0000", Decimal("1000.00"), hoje, "CONFIRMADO"),
            Retorno(2, "OK", "0000", Decimal("250.50"), hoje, "CONFIRMADO"),
            Retorno(3, "ER", "E102", Decimal("0"), hoje, "CONTA BLOQUEADA"),
        ],
        hoje,
    )
    print("=== Arquivo de retorno do legado ===")
    print(retorno)

    processador = ProcessadorRetornos(RAIZ / "out" / "estado", RAIZ / "out" / "dlq")
    resultado, repetidos = processador.processar(ordens, retorno)
    print("=== Conciliação ===")
    print(json.dumps(resultado.__dict__, ensure_ascii=False, indent=2, default=str))
    print(f"repetidos ignorados: {repetidos}")

    resultado2, repetidos2 = processador.processar(ordens, retorno)
    print("\n=== Reprocessando o mesmo arquivo (idempotência) ===")
    print(f"conciliadas de novo: {resultado2.conciliadas}")
    print(f"repetidos ignorados: {repetidos2}")


if __name__ == "__main__":
    main()
