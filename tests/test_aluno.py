import unittest

from dungeon_matematica.aluno import Dificuldade, Estatisticas, ModeloAluno, PoliticaRepeticao
from dungeon_matematica.catalogo import CONCEITOS


class ProgressoAlunoTest(unittest.TestCase):
    def test_primeiro_acerto_pontua_e_repeticao_continua_como_evidencia(self):
        aluno = ModeloAluno()
        pontos = []
        for acertou in (False, True, True, False, True):
            dominio = aluno.registrar_resposta(
                "C4", Dificuldade.MEDIA, acertou, questao_id="C4-Q01", objetivo_id="C4-O1"
            )
            pontos.append(dominio.pontos)

        self.assertEqual(pontos, [0, 15, 15, 10, 10])
        self.assertEqual(
            aluno.estatisticas("C4", "C4-O1"), Estatisticas(5, 3, (False, True, True, False, True))
        )

    def test_politica_alternativa_pontua_todos_os_acertos(self):
        aluno = ModeloAluno(PoliticaRepeticao.TODOS_ACERTOS)
        for _ in range(2):
            aluno.registrar_resposta("C4", Dificuldade.DIFICIL, True, questao_id="C4-Q02")

        self.assertEqual(aluno.dominio("C4").pontos, 40)
        self.assertEqual(aluno.estatisticas("C4"), Estatisticas(2, 2, (True, True)))

    def test_evidencias_de_dominio_persistem_quando_pontuacao_diminui(self):
        aluno = ModeloAluno()
        dificuldades = (
            Dificuldade.MEDIA,
            Dificuldade.DIFICIL,
            Dificuldade.FACIL,
            Dificuldade.MUITO_DIFICIL,
        )
        for indice, dificuldade in enumerate(dificuldades, start=1):
            aluno.registrar_resposta("C4", dificuldade, True, questao_id=f"C4-Q{indice:02}")

        self.assertEqual(aluno.dominio("C4").pontos, 70)
        self.assertTrue(aluno.dominio("C4").dominado)
        dominio = aluno.registrar_resposta("C4", Dificuldade.FACIL, False, questao_id="C4-Q05")
        self.assertEqual(dominio.pontos, 67)
        self.assertFalse(dominio.dominado)
        self.assertEqual(dominio.acertos_por_dificuldade, frozenset(dificuldades))
        repetido = aluno.registrar_resposta("C4", Dificuldade.DIFICIL, True, questao_id="C4-Q02")
        self.assertEqual(repetido.pontos, 67)
        recuperado = aluno.registrar_resposta("C4", Dificuldade.FACIL, True, questao_id="C4-Q05")
        self.assertEqual(recuperado.pontos, 77)
        self.assertTrue(recuperado.dominado)

    def test_perfis_limites_e_janela_das_ultimas_cinco_respostas(self):
        aluno = ModeloAluno()
        perfis = (
            ("C1", (True,) * 8, 100, False),
            ("C2", (False,) * 8, 0, True),
            ("C3", (True, True, True, False, True, False, False, True), 60, True),
        )
        for codigo, respostas, pontos, revisar in perfis:
            with self.subTest(codigo=codigo):
                for numero, correta in enumerate(respostas, start=1):
                    aluno.registrar_resposta(
                        codigo, Dificuldade.MEDIA, correta, questao_id=f"{codigo}-Q{numero:02}"
                    )
                estatisticas = aluno.estatisticas(codigo)
                self.assertEqual(estatisticas.total, len(respostas))
                self.assertEqual(estatisticas.acertos, sum(respostas))
                self.assertEqual(estatisticas.ultimas, respostas[-5:])
                self.assertEqual(estatisticas.revisar, revisar)
                self.assertEqual(aluno.dominio(codigo).pontos, pontos)

    def test_revisao_exige_tres_e_taxa_estritamente_menor_que_sessenta_por_cento(self):
        aluno = ModeloAluno()
        for correta, revisar in ((False, False), (False, False), (True, True), (True, True), (True, False)):
            aluno.registrar_resposta("C4", Dificuldade.MEDIA, correta)
            self.assertEqual(aluno.estatisticas("C4").revisar, revisar)

    def test_diagnostico_distingue_objetivos_e_evidencias_dos_pre_requisitos_diretos(self):
        aluno = ModeloAluno()
        aluno.registrar_resposta("C6", Dificuldade.MEDIA, True, objetivo_id="C6-O1")
        aluno.registrar_resposta("C6", Dificuldade.MEDIA, False, objetivo_id="C6-O2")
        aluno.registrar_resposta("C3", Dificuldade.MEDIA, True, objetivo_id="C3-O1")

        diagnostico = aluno.diagnostico("C6", "C6-O1")
        self.assertEqual(diagnostico.estatisticas, Estatisticas(1, 1, (True,)))
        self.assertEqual(aluno.estatisticas("C6"), Estatisticas(2, 1, (True, False)))
        self.assertEqual(aluno.estatisticas("C6", "C6-O2"), Estatisticas(1, 0, (False,)))
        self.assertEqual(aluno.estatisticas("C6", "C6-O3"), Estatisticas())
        evidencias = diagnostico.pre_requisitos_diretos
        self.assertEqual(tuple(evidencia.codigo for evidencia in evidencias), ("C3", "C5"))
        self.assertEqual(evidencias[0].estatisticas.total, 1)
        self.assertEqual(evidencias[1].estatisticas.total, 0)

    def test_resposta_nao_avaliada_nao_altera_pontos_ou_estatisticas(self):
        aluno = ModeloAluno()
        with self.assertRaises(TypeError):
            aluno.registrar_resposta("C1", Dificuldade.MEDIA, None, questao_id="C1-Q01")

        self.assertEqual(aluno.pontuacoes(), dict.fromkeys(CONCEITOS, 0))
        self.assertEqual(aluno.estatisticas("C1"), Estatisticas())
