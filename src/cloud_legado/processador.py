"""Processamento idempotente de retornos, com retry e DLQ em pasta.

Idempotência: cada retorno processado é registrado pela chave
(hash do arquivo, id da ordem). Reprocessar o mesmo arquivo não duplica
efeito: retornos já vistos são ignorados e contados como repetidos.

DLQ: divergências são gravadas como JSON numa pasta, para análise e
reprocessamento manual posterior, em vez de se perderem no log.
"""

import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from .conciliacao import ResultadoConciliacao, conciliar
from .layout import Ordem, ler_retorno

T = TypeVar("T")


def com_retry(
    operacao: Callable[[], T],
    tentativas: int = 3,
    espera_inicial: float = 0.5,
    dormir: Callable[[float], None] = time.sleep,
) -> T:
    """Executa a operação com retry e backoff exponencial simples."""
    espera = espera_inicial
    ultimo_erro: Exception | None = None
    for _ in range(tentativas):
        try:
            return operacao()
        except Exception as erro:  # transporte com o legado pode falhar
            ultimo_erro = erro
            dormir(espera)
            espera *= 2
    raise RuntimeError(f"operação falhou após {tentativas} tentativas") from ultimo_erro


class ProcessadorRetornos:
    def __init__(self, pasta_estado: Path, pasta_dlq: Path) -> None:
        self.pasta_estado = pasta_estado
        self.pasta_dlq = pasta_dlq
        self.pasta_estado.mkdir(parents=True, exist_ok=True)
        self.pasta_dlq.mkdir(parents=True, exist_ok=True)
        self._arquivo_estado = self.pasta_estado / "processados.json"
        self._processados: set[str] = set()
        if self._arquivo_estado.exists():
            self._processados = set(
                json.loads(self._arquivo_estado.read_text(encoding="utf-8"))
            )

    def _salvar_estado(self) -> None:
        self._arquivo_estado.write_text(
            json.dumps(sorted(self._processados), indent=2), encoding="utf-8"
        )

    def processar(
        self, ordens: list[Ordem], texto_retorno: str
    ) -> tuple[ResultadoConciliacao, int]:
        """Concilia um arquivo de retorno. Devolve (resultado, repetidos)."""
        hash_arquivo = hashlib.sha256(texto_retorno.encode("utf-8")).hexdigest()[:16]
        retornos = ler_retorno(texto_retorno)

        novos = []
        repetidos = 0
        for retorno in retornos:
            chave = f"{hash_arquivo}:{retorno.id_ordem}"
            if chave in self._processados:
                repetidos += 1
            else:
                novos.append(retorno)
                self._processados.add(chave)

        resultado = conciliar(ordens, novos)
        # Ordens já processadas em rodada anterior não são "pendentes".
        ids_novos = {r.id_ordem for r in novos}
        resultado.pendentes = [i for i in resultado.pendentes if i not in ids_novos]
        if repetidos:
            resultado.pendentes = [
                i
                for i in resultado.pendentes
                if f"{hash_arquivo}:{i}" not in self._processados
            ]

        for divergencia in resultado.divergencias:
            destino = (
                self.pasta_dlq
                / f"divergencia-{hash_arquivo}-{divergencia['id_ordem']}.json"
            )
            destino.write_text(
                json.dumps(divergencia, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

        self._salvar_estado()
        return resultado, repetidos
