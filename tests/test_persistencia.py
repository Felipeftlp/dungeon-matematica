import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace

from dungeon_matematica.banco import BancoQuestoes
from dungeon_matematica.persistencia import RepositorioSQLite


class PersistenciaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.banco = BancoQuestoes.carregar()

    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.caminho = Path(pasta.name) / "dungeon.sqlite3"
        self.repositorio = RepositorioSQLite(self.caminho, self.banco)
        self.inicio = {"id": "t1", "tipo": "iniciar", "encontro_id": "C1"}
        self.resposta = {
            "id": "r1",
            "tipo": "responder",
            "tentativa_id": "t1",
            "questao_id": self.banco.selecionar("C1")[0].id,
            "avaliacao": {
                "estado": "completo",
                "resultado_correto": True,
                "motivo": "Resultado e evidência conferidos.",
            },
        }

    def contar_comandos(self):
        with closing(sqlite3.connect(self.caminho)) as conexao:
            return conexao.execute("SELECT COUNT(*) FROM comandos").fetchone()[0]

    def test_reabre_base_e_retorna_recibo_original(self):
        self.repositorio.executar("aluno", self.inicio)
        inicial = self.repositorio.estado("aluno")
        recibo = self.repositorio.executar("aluno", self.resposta)
        depois = self.repositorio.estado("aluno")
        self.assertNotEqual(inicial, depois)

        reaberto = RepositorioSQLite(self.caminho, self.banco)
        self.assertEqual(reaberto.estado("aluno"), depois)
        reordenada = dict(reversed(tuple(self.resposta.items())))
        reordenada["avaliacao"] = dict(reversed(tuple(self.resposta["avaliacao"].items())))
        self.assertEqual(reaberto.executar("aluno", reordenada), recibo)
        self.assertEqual(reaberto.estado("aluno"), depois)
        self.assertEqual(self.contar_comandos(), 2)

    def test_rejeita_conflito_e_comando_invalido_sem_gravar(self):
        self.repositorio.executar("aluno", self.inicio)
        antes = self.repositorio.estado("aluno")
        with self.assertRaisesRegex(ValueError, "outro conteúdo"):
            self.repositorio.executar("aluno", {**self.inicio, "encontro_id": "C2"})
        with self.assertRaises((ValueError, KeyError)):
            self.repositorio.executar("aluno", {**self.resposta, "tentativa_id": "inexistente"})
        self.assertEqual(self.repositorio.estado("aluno"), antes)
        self.assertEqual(self.contar_comandos(), 1)
        self.repositorio.executar("aluno", self.resposta)
        self.assertEqual(self.contar_comandos(), 2)

    def test_concorrencia_registra_a_mesma_submissao_uma_vez(self):
        self.repositorio.executar("aluno", self.inicio)
        outro = RepositorioSQLite(self.caminho, self.banco)
        barreira = Barrier(2, timeout=5)

        def enviar(repositorio):
            barreira.wait()
            return repositorio.executar("aluno", self.resposta)

        with ThreadPoolExecutor(max_workers=2) as executor:
            primeiro = executor.submit(enviar, self.repositorio)
            segundo = executor.submit(enviar, outro)
            self.assertEqual(primeiro.result(), segundo.result())
        self.assertEqual(self.contar_comandos(), 2)
        self.assertEqual(self.repositorio.estado("aluno"), outro.estado("aluno"))

    def test_aliados_sao_persistidos_independentemente_do_dominio(self):
        self.repositorio.executar("aluno", self.inicio)
        self.repositorio.executar("outro", self.inicio)
        self.repositorio.executar("aluno", self.resposta)
        estado = self.repositorio.estado("aluno")
        self.assertNotEqual(estado, self.repositorio.estado("outro"))

        self.repositorio.registrar_aprendizado_aliado("aluno", "aliado-01", 25)
        self.repositorio.registrar_aprendizado_aliado("aluno", "aliado-01", 30)
        with self.assertRaises(ValueError):
            self.repositorio.registrar_aprendizado_aliado("aluno", "aliado-01", 101)
        reaberto = RepositorioSQLite(self.caminho, self.banco)
        self.assertEqual(reaberto.estado("aluno"), {**estado, "aprendizado_aliado": {"aliado-01": 30}})
        self.assertEqual(reaberto.estado("outro")["aprendizado_aliado"], {})
        self.assertEqual(self.contar_comandos(), 3)

    def test_bloqueia_replay_com_banco_diferente(self):
        self.repositorio.executar("aluno", self.inicio)
        with self.assertRaisesRegex(ValueError, "outra versão"):
            RepositorioSQLite(self.caminho, SimpleNamespace(assinatura="0" * 64))
        self.assertEqual(self.contar_comandos(), 1)


if __name__ == "__main__":
    unittest.main()
