"""Layout posicional de largura fixa trocado com o sistema legado simulado.

Cada registro tem exatamente 80 caracteres. Valores monetários viajam em
centavos, sem separador decimal, como é comum em layouts legados.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

TAMANHO_REGISTRO = 80


@dataclass(frozen=True)
class Ordem:
    id: int
    conta: str
    fundo: str
    tipo: str  # "A" aporte, "R" resgate
    valor: Decimal
    data: date


@dataclass(frozen=True)
class Retorno:
    id_ordem: int
    status: str  # "OK" ou "ER"
    codigo: str
    valor_confirmado: Decimal
    data: date
    mensagem: str


def _centavos(valor: Decimal) -> int:
    return int((valor * 100).to_integral_value())


def _linha(texto: str) -> str:
    if len(texto) > TAMANHO_REGISTRO:
        raise ValueError(f"registro excede {TAMANHO_REGISTRO} caracteres: {texto!r}")
    return texto.ljust(TAMANHO_REGISTRO)


def gerar_remessa(ordens: list[Ordem], data_geracao: date) -> str:
    """Gera o arquivo de remessa (header, detalhes, trailer)."""
    linhas = [_linha(f"H{data_geracao:%Y%m%d}REMESSA")]
    total = 0
    for ordem in ordens:
        if ordem.tipo not in ("A", "R"):
            raise ValueError(f"tipo de ordem inválido: {ordem.tipo!r}")
        if ordem.valor <= 0:
            raise ValueError("valor da ordem deve ser positivo")
        total += _centavos(ordem.valor)
        detalhe = (
            f"D{ordem.id:010d}"
            f"{ordem.conta:>8}"
            f"{ordem.fundo:<6}"
            f"{ordem.tipo}"
            f"{_centavos(ordem.valor):013d}"
            f"{ordem.data:%Y%m%d}"
        )
        linhas.append(_linha(detalhe))
    linhas.append(_linha(f"T{len(ordens):06d}{total:015d}"))
    return "\n".join(linhas) + "\n"


def ler_retorno(texto: str) -> list[Retorno]:
    """Lê o arquivo de retorno do legado e devolve os registros de detalhe."""
    retornos: list[Retorno] = []
    for numero, linha in enumerate(texto.splitlines(), start=1):
        if not linha.strip():
            continue
        if len(linha) != TAMANHO_REGISTRO:
            raise ValueError(
                f"linha {numero}: esperados {TAMANHO_REGISTRO} caracteres, "
                f"vieram {len(linha)}"
            )
        tipo = linha[0]
        if tipo in ("H", "T"):
            continue
        if tipo != "D":
            raise ValueError(f"linha {numero}: tipo de registro desconhecido {tipo!r}")
        retornos.append(
            Retorno(
                id_ordem=int(linha[1:11]),
                status=linha[11:13],
                codigo=linha[13:17],
                valor_confirmado=Decimal(int(linha[17:30])) / 100,
                data=date(
                    int(linha[30:34]), int(linha[34:36]), int(linha[36:38])
                ),
                mensagem=linha[38:68].strip(),
            )
        )
    return retornos


def gerar_retorno_exemplo(retornos: list[Retorno], data_geracao: date) -> str:
    """Monta um arquivo de retorno no layout do legado.

    Existe para os exemplos e testes: simula o que o sistema legado
    devolveria, sem precisar de um legado de verdade.
    """
    linhas = [_linha(f"H{data_geracao:%Y%m%d}RETORNO")]
    for retorno in retornos:
        detalhe = (
            f"D{retorno.id_ordem:010d}"
            f"{retorno.status:<2}"
            f"{retorno.codigo:<4}"
            f"{_centavos(retorno.valor_confirmado):013d}"
            f"{retorno.data:%Y%m%d}"
            f"{retorno.mensagem:<30}"
        )
        linhas.append(_linha(detalhe))
    linhas.append(_linha(f"T{len(retornos):06d}"))
    return "\n".join(linhas) + "\n"
