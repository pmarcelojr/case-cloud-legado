"""Conciliação entre ordens enviadas e retornos do legado."""

from dataclasses import dataclass, field

from .layout import Ordem, Retorno


@dataclass
class ResultadoConciliacao:
    conciliadas: list[int] = field(default_factory=list)
    divergencias: list[dict] = field(default_factory=list)
    pendentes: list[int] = field(default_factory=list)


def conciliar(ordens: list[Ordem], retornos: list[Retorno]) -> ResultadoConciliacao:
    """Compara ordens x retornos e classifica cada ordem.

    - conciliada: retorno OK com o mesmo valor da ordem;
    - divergência: retorno de erro, valor diferente ou retorno sem ordem;
    - pendente: ordem sem retorno (legado ainda não respondeu).
    """
    resultado = ResultadoConciliacao()
    ordens_por_id = {ordem.id: ordem for ordem in ordens}
    ids_com_retorno: set[int] = set()

    for retorno in retornos:
        ordem = ordens_por_id.get(retorno.id_ordem)
        if ordem is None:
            resultado.divergencias.append(
                {"id_ordem": retorno.id_ordem, "motivo": "retorno sem ordem correspondente"}
            )
            continue
        ids_com_retorno.add(retorno.id_ordem)
        if retorno.status != "OK":
            resultado.divergencias.append(
                {
                    "id_ordem": retorno.id_ordem,
                    "motivo": f"legado recusou: {retorno.codigo} {retorno.mensagem}".strip(),
                }
            )
        elif retorno.valor_confirmado != ordem.valor:
            resultado.divergencias.append(
                {
                    "id_ordem": retorno.id_ordem,
                    "motivo": (
                        f"valor divergente: ordem {ordem.valor}, "
                        f"confirmado {retorno.valor_confirmado}"
                    ),
                }
            )
        else:
            resultado.conciliadas.append(retorno.id_ordem)

    resultado.pendentes = [o.id for o in ordens if o.id not in ids_com_retorno]
    return resultado
