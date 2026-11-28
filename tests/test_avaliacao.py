import unittest

from dungeon_matematica.avaliacao import (
    Avaliacao,
    AvaliadorLocal,
    EstadoAvaliacao,
    EstadoLeitura,
    EvidenciaProcedimento,
    FormaNumerica,
    ParecerProcedimento,
    ReferenciaAvaliacao,
    RegistroManuscrito,
    RevisaoNecessaria,
)


class ContratoAvaliacaoTeste(unittest.TestCase):
    def test_serializa_resultado_passos_e_tipo_de_erro(self):
        original = Avaliacao(
            EstadoAvaliacao.PARCIAL,
            True,
            "Inclua a justificativa.",
            ("Calculou o valor.",),
            "justificativa_ausente",
        )
        self.assertEqual(Avaliacao.de_dict(original.para_dict()), original)
        self.assertIs(original.correta, False)
        self.assertEqual(original.pontos_diagnosticos, 1)

    def test_rejeita_campos_de_combate_e_diagnostico_no_reenvio(self):
        base = {"estado": "reenvio", "resultado_correto": None, "motivo": "Foto cortada."}
        for extra in (
            {"dano": 20},
            {"conceito_id": "C2"},
            {"resultado_correto": False},
            {"tipo_erro": "conta"},
            {"passos": ["Some 2." ]},
        ):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                Avaliacao.de_dict(base | extra)
        reenvio = Avaliacao.de_dict(base)
        self.assertIsNone(reenvio.correta)
        self.assertIsNone(reenvio.pontos_diagnosticos)

    def test_rejeita_resultado_nao_booleano_e_estado_desconhecido(self):
        base = {"estado": "completo", "resultado_correto": True, "motivo": "Procedimento correto."}
        for extra in ({"resultado_correto": 1}, {"resultado_correto": False}, {"estado": "talvez"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                Avaliacao.de_dict(base | extra)


class AvaliadorLocalTeste(unittest.TestCase):
    def setUp(self):
        self.avaliador = AvaliadorLocal()
        self.direta = ReferenciaAvaliacao(
            "C8-REF", "1/2", "Compare os valores.", FormaNumerica.VALOR, True
        )
        self.justificada = ReferenciaAvaliacao(
            "C8-REF", "1/2", "Explique por que a simplificação preserva o valor.",
            FormaNumerica.FRACAO_IRREDUTIVEL,
        )

    def test_aceita_fracao_decimal_e_porcentagem_equivalentes(self):
        for forma in ("2/4", "0,50", "50 %"):
            with self.subTest(forma=forma):
                avaliacao = self.avaliador.avaliar(self.direta, RegistroManuscrito("C8-REF", forma))
                self.assertEqual(avaliacao.estado, EstadoAvaliacao.COMPLETO)
                self.assertIs(avaliacao.correta, True)
                self.assertEqual(avaliacao.pontos_diagnosticos, 2)

    def test_respeita_forma_irredutivel_e_distingue_resultado_do_procedimento(self):
        parecer = ParecerProcedimento(EvidenciaProcedimento.RELEVANTE)
        avaliacao = self.avaliador.avaliar(
            self.justificada, RegistroManuscrito("C8-REF", "2/4"), parecer
        )
        self.assertEqual(avaliacao.estado, EstadoAvaliacao.PARCIAL)
        self.assertIs(avaliacao.resultado_correto, True)
        self.assertIs(avaliacao.correta, False)

    def test_aceita_procedimentos_equivalentes_conferidos_pelo_revisor(self):
        for passo in ("Dividiu ambos os termos por 6.", "Simplificou por 2 e depois por 3."):
            with self.subTest(passo=passo):
                parecer = ParecerProcedimento(EvidenciaProcedimento.SUFICIENTE, passos=(passo,))
                avaliacao = self.avaliador.avaliar(
                    self.justificada, RegistroManuscrito("C8-REF", "1/2"), parecer
                )
                self.assertEqual(avaliacao.estado, EstadoAvaliacao.COMPLETO)
                self.assertEqual(avaliacao.passos, (passo,))

    def test_separa_estrategia_valida_com_erro_de_calculo_de_erro_conceitual(self):
        registro = RegistroManuscrito("C8-REF", "1/3")
        parcial = self.avaliador.avaliar(
            self.justificada,
            registro,
            ParecerProcedimento(EvidenciaProcedimento.RELEVANTE, tipo_erro="calculo"),
        )
        erro = self.avaliador.avaliar(
            self.justificada,
            registro,
            ParecerProcedimento(EvidenciaProcedimento.INSUFICIENTE, tipo_erro="conceitual"),
        )
        self.assertEqual(parcial.estado, EstadoAvaliacao.PARCIAL)
        self.assertIs(parcial.resultado_correto, False)
        self.assertEqual(erro.estado, EstadoAvaliacao.INCORRETO)
        self.assertEqual(erro.tipo_erro, "conceitual")
        self.assertEqual(erro.pontos_diagnosticos, 0)

    def test_questao_integradora_com_desenho_depende_de_parecer(self):
        integradora = ReferenciaAvaliacao(
            "B1-REF", "Dois desenhos e uma operação.", "Confira desenho, cálculo e justificativa."
        )
        registro = RegistroManuscrito("B1-REF")
        with self.assertRaises(RevisaoNecessaria):
            self.avaliador.avaliar(integradora, registro)
        avaliacao = self.avaliador.avaliar(
            integradora, registro, ParecerProcedimento(EvidenciaProcedimento.RELEVANTE, False)
        )
        self.assertEqual(avaliacao.estado, EstadoAvaliacao.PARCIAL)

    def test_transcricao_legivel_que_exige_interpretacao_precisa_de_revisao(self):
        for texto in ("1 / 0", "1.000", "2**3", "1/2 ou 3/4"):
            with self.subTest(texto=texto), self.assertRaises(RevisaoNecessaria):
                self.avaliador.avaliar(self.direta, RegistroManuscrito("C8-REF", texto))
        with self.assertRaises(RevisaoNecessaria):
            self.avaliador.avaliar(self.justificada, RegistroManuscrito("C8-REF", "1/2"))

    def test_reenvio_quando_foto_nao_sustenta_avaliacao(self):
        registros = (
            RegistroManuscrito("C8-REF", leitura=EstadoLeitura.CORTADA),
            RegistroManuscrito("C8-REF", leitura=EstadoLeitura.ILEGIVEL),
            RegistroManuscrito("C8-REF", leitura=EstadoLeitura.AMBIGUA),
            RegistroManuscrito("C8-REF", "1/2", confianca=0.79),
            RegistroManuscrito("C7-REF", "1/2"),
        )
        for registro in registros:
            with self.subTest(registro=registro):
                avaliacao = self.avaliador.avaliar(self.direta, registro)
                self.assertEqual(avaliacao.estado, EstadoAvaliacao.REENVIO)
                self.assertIsNone(avaliacao.resultado_correto)
                self.assertIsNone(avaliacao.pontos_diagnosticos)

    def test_foto_legivel_em_branco_registra_ausencia_de_tentativa(self):
        avaliacao = self.avaliador.avaliar(
            self.direta, RegistroManuscrito("C8-REF", em_branco=True)
        )
        self.assertEqual(avaliacao.estado, EstadoAvaliacao.INCORRETO)
        self.assertEqual(avaliacao.tipo_erro, "sem_tentativa")


if __name__ == "__main__":
    unittest.main()
