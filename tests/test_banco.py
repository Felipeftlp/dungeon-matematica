from collections import Counter
from importlib.resources import files
import json
import unittest

from dungeon_matematica.aluno import Dificuldade
from dungeon_matematica.banco import BancoQuestoes
from dungeon_matematica.catalogo import CHEFOES, CONCEITOS, Conceito, validar_grafo


class CatalogoRevisadoTest(unittest.TestCase):
    def test_grafo_revisado_e_independente_da_ordem_das_fases(self):
        validar_grafo()
        self.assertEqual(sum(len(c.pre_requisitos) for c in CONCEITOS.values()), 17)
        self.assertEqual(CONCEITOS["C7"].pre_requisitos, ("C1", "C5"))
        self.assertEqual(CONCEITOS["C10"].pre_requisitos, ("C7",))

    def test_rejeita_referencia_ausente_e_ciclo(self):
        with self.assertRaisesRegex(ValueError, "inexistente"):
            validar_grafo({"A": Conceito("A", ("B",))})
        with self.assertRaisesRegex(ValueError, "Ciclo"):
            validar_grafo({"A": Conceito("A", ("B",)), "B": Conceito("B", ("A",))})


class BancoQuestoesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.banco = BancoQuestoes.carregar()
        cls.dados = files("dungeon_matematica").joinpath("dados", "banco.json").read_text(
            encoding="utf-8"
        )

    def test_fase_obedece_cotas_e_prioriza_ineditas(self):
        primeira = self.banco.selecionar("C1")
        primeira_ids = {questao.id for questao in primeira}
        segunda = self.banco.selecionar("C1", primeira_ids)
        for selecao in (primeira, segunda):
            self.assertEqual(
                Counter(questao.dificuldade for questao in selecao),
                {Dificuldade.FACIL: 1, Dificuldade.MEDIA: 3, Dificuldade.DIFICIL: 1},
            )
        self.assertTrue(primeira_ids.isdisjoint(q.id for q in segunda))
        self.assertEqual([questao.id for questao in primeira], sorted(primeira_ids))
        self.assertEqual(len(self.banco.por_conceito("C1")), 20)

    def test_chefao_preserva_cobertura_mesmo_se_precisar_repetir(self):
        dados = json.loads(self.dados)
        for codigo, modulo in CHEFOES.items():
            with self.subTest(codigo=codigo):
                # Todas as questões do primeiro conceito já apareceram.
                conceito_esgotado = modulo.conceitos[0]
                questoes_esgotadas = {
                    registro["id"]
                    for registro in dados["questoes"]
                    if registro["encontro_id"] == codigo
                    and registro["conceito_id"] == conceito_esgotado
                }
                primeira = self.banco.selecionar(codigo)
                com_repeticao = self.banco.selecionar(codigo, questoes_esgotadas)
                for selecao in (primeira, com_repeticao):
                    self.assertEqual(len({q.id for q in selecao}), 10)
                    self.assertEqual({q.conceito_id for q in selecao}, set(modulo.conceitos))
                self.assertEqual(sum(q.id in questoes_esgotadas for q in com_repeticao), 1)

    def test_preserva_referencia_e_rubrica_por_questao(self):
        questao = self.banco.obter("C1-Q01")
        self.assertEqual(questao.resposta, "trezentos e dezessete")
        self.assertEqual(questao.objetivo_id, "C1-O1")
        self.assertEqual(questao.rubrica["evidencia_de_referencia"], questao.resolucao_explicada)
        self.assertIn("ordem", questao.rubrica["criterio_procedimento"])
        self.assertEqual(len(self.banco.assinatura), 64)
        self.assertEqual(self.banco.assinatura, BancoQuestoes.carregar().assinatura)

    def test_rejeita_id_duplicado_e_objetivo_de_outro_conceito(self):
        dados = json.loads(self.dados)
        dados["questoes"][1]["id"] = dados["questoes"][0]["id"]
        with self.assertRaisesRegex(ValueError, "Questão duplicada"):
            BancoQuestoes(dados)

        dados = json.loads(self.dados)
        dados["questoes"][0]["objetivo_id"] = "C2-O1"
        with self.assertRaisesRegex(ValueError, "Objetivo incompatível"):
            BancoQuestoes(dados)
