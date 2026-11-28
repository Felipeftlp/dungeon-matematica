import unittest

from dungeon_matematica.catalogo import CONCEITOS, Conceito, validar_grafo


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
