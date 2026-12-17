import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cloud_legado import (  # noqa: E402
    Ordem,
    ProcessadorRetornos,
    Retorno,
    com_retry,
    conciliar,
    gerar_remessa,
    gerar_retorno_exemplo,
    ler_retorno,
)

HOJE = date(2026, 12, 17)
ORDENS = [
    Ordem(1, "123456", "FUNDOA", "A", Decimal("1000.00"), HOJE),
    Ordem(2, "123456", "FUNDOA", "R", Decimal("250.50"), HOJE),
    Ordem(3, "789012", "FUNDOB", "A", Decimal("5000.00"), HOJE),
]


class TestLayout(unittest.TestCase):
    def test_remessa_tem_registros_de_80_caracteres(self):
        remessa = gerar_remessa(ORDENS, HOJE)
        linhas = remessa.splitlines()
        self.assertEqual(len(linhas), 5)  # header + 3 detalhes + trailer
        self.assertTrue(all(len(linha) == 80 for linha in linhas))
        self.assertTrue(linhas[1].startswith("D0000000001"))
        self.assertIn("0000000100000", linhas[1])  # R$ 1.000,00 em centavos

    def test_leitura_do_retorno(self):
        texto = gerar_retorno_exemplo(
            [Retorno(1, "OK", "0000", Decimal("1000.00"), HOJE, "CONFIRMADO")], HOJE
        )
        retornos = ler_retorno(texto)
        self.assertEqual(len(retornos), 1)
        self.assertEqual(retornos[0].id_ordem, 1)
        self.assertEqual(retornos[0].status, "OK")
        self.assertEqual(retornos[0].valor_confirmado, Decimal("1000.00"))

    def test_linha_com_tamanho_errado_falha(self):
        with self.assertRaises(ValueError):
            ler_retorno("D123\n")


class TestConciliacao(unittest.TestCase):
    def test_conciliacao_ok_divergencia_e_pendente(self):
        retornos = [
            Retorno(1, "OK", "0000", Decimal("1000.00"), HOJE, "CONFIRMADO"),
            Retorno(2, "OK", "0000", Decimal("200.00"), HOJE, "CONFIRMADO"),
            # ordem 3 sem retorno: pendente
        ]
        resultado = conciliar(ORDENS, retornos)
        self.assertEqual(resultado.conciliadas, [1])
        self.assertEqual(len(resultado.divergencias), 1)
        self.assertEqual(resultado.divergencias[0]["id_ordem"], 2)
        self.assertEqual(resultado.pendentes, [3])

    def test_retorno_de_erro_e_sem_ordem_viram_divergencia(self):
        retornos = [
            Retorno(3, "ER", "E102", Decimal("0"), HOJE, "CONTA BLOQUEADA"),
            Retorno(99, "OK", "0000", Decimal("10.00"), HOJE, "CONFIRMADO"),
        ]
        resultado = conciliar(ORDENS, retornos)
        self.assertEqual(resultado.conciliadas, [])
        self.assertEqual(len(resultado.divergencias), 2)


class TestProcessador(unittest.TestCase):
    def test_reprocessamento_idempotente_e_dlq(self):
        texto = gerar_retorno_exemplo(
            [
                Retorno(1, "OK", "0000", Decimal("1000.00"), HOJE, "CONFIRMADO"),
                Retorno(3, "ER", "E102", Decimal("0"), HOJE, "CONTA BLOQUEADA"),
            ],
            HOJE,
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            processador = ProcessadorRetornos(base / "estado", base / "dlq")

            resultado, repetidos = processador.processar(ORDENS, texto)
            self.assertEqual(resultado.conciliadas, [1])
            self.assertEqual(repetidos, 0)
            self.assertEqual(len(list((base / "dlq").glob("*.json"))), 1)

            # Mesmo arquivo de novo: nada duplica.
            resultado2, repetidos2 = processador.processar(ORDENS, texto)
            self.assertEqual(resultado2.conciliadas, [])
            self.assertEqual(resultado2.divergencias, [])
            self.assertEqual(repetidos2, 2)
            self.assertEqual(len(list((base / "dlq").glob("*.json"))), 1)

    def test_retry_com_backoff(self):
        chamadas = {"n": 0}
        esperas = []

        def operacao_instavel():
            chamadas["n"] += 1
            if chamadas["n"] < 3:
                raise ConnectionError("legado indisponível")
            return "ok"

        resultado = com_retry(
            operacao_instavel, tentativas=3, espera_inicial=0.5, dormir=esperas.append
        )
        self.assertEqual(resultado, "ok")
        self.assertEqual(esperas, [0.5, 1.0])


if __name__ == "__main__":
    unittest.main()
