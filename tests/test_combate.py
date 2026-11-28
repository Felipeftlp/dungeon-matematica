import unittest

from dungeon_matematica.avaliacao import Avaliacao, EstadoAvaliacao
from dungeon_matematica.banco import BancoQuestoes
from dungeon_matematica.combate import CriterioChefao, RegrasCombate, SessaoDungeon


COMPLETO = Avaliacao(EstadoAvaliacao.COMPLETO, True, "Registro completo.")
INCORRETO = Avaliacao(EstadoAvaliacao.INCORRETO, False, "Erro no procedimento.")
PARCIAL = Avaliacao(EstadoAvaliacao.PARCIAL, True, "Faltou justificar.")
REENVIO = Avaliacao(EstadoAvaliacao.REENVIO, None, "Foto cortada.")


class CombateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.banco = BancoQuestoes.carregar()

    def setUp(self):
        self.sessao = SessaoDungeon(self.banco)
        self.sequencia = 0

    def iniciar(self, encontro_id):
        self.sequencia += 1
        return self.sessao.executar(
            {"tipo": "iniciar", "id": f"i{self.sequencia}", "encontro_id": encontro_id}
        )["tentativa"]

    def comando_responder(self, avaliacao):
        self.sequencia += 1
        tentativa = self.sessao.estado()["tentativa"]
        return {
            "tipo": "responder",
            "id": f"r{self.sequencia}",
            "tentativa_id": tentativa["id"],
            "questao_id": tentativa["questao"]["id"],
            "avaliacao": avaliacao.para_dict(),
        }

    def responder(self, avaliacao):
        return self.sessao.executar(self.comando_responder(avaliacao))

    def concluir_primeiro_modulo(self):
        for encontro_id in ("C1", "C2", "C3", "C4", "C5", "C6"):
            tentativa = self.iniciar(encontro_id)
            self.assertEqual(tentativa["total"], 5)
            for _ in range(5):
                resultado = self.responder(COMPLETO)
            self.assertEqual(resultado["tentativa"]["situacao"], "vitoria")

    def test_comeca_em_c1_sem_expor_resposta(self):
        estado = self.sessao.estado()
        self.assertEqual(estado["disponiveis"], ["C1"])
        self.assertEqual(set(estado["pontuacoes"].values()), {0})
        with self.assertRaises(ValueError):
            self.iniciar("C2")
        tentativa = self.iniciar("C1")
        self.assertNotIn("resposta", tentativa["questao"])
        self.assertEqual(tentativa["hp_jogador"], 3)

    def test_reenvio_preserva_questao_hp_cursor_e_pontuacao(self):
        tentativa = self.iniciar("C1")
        resultado = self.responder(REENVIO)
        self.assertEqual(tentativa, resultado["tentativa"])
        self.assertEqual(resultado["registro"]["pontos_antes"], 0)
        self.assertEqual(resultado["registro"]["pontos_depois"], 0)
        self.assertEqual(resultado["feedback"]["acao"], "reenviar")
        self.assertEqual(resultado["feedback"]["proxima_questao_id"], tentativa["questao"]["id"])
        self.assertEqual(len(self.sessao.estado()["historico"]), 1)

    def test_parcial_com_resultado_correto_conta_como_erro_e_muda_questao(self):
        tentativa = self.iniciar("C1")
        resultado = self.responder(PARCIAL)
        self.assertEqual(resultado["tentativa"]["hp_jogador"], tentativa["hp_jogador"] - 1)
        self.assertEqual(resultado["tentativa"]["acertos"], 0)
        self.assertTrue(resultado["registro"]["avaliacao"]["resultado_correto"])
        self.assertEqual(resultado["feedback"]["acao"], "explicar")
        self.assertEqual(
            resultado["feedback"]["explicacao"],
            self.banco.obter(tentativa["questao"]["id"]).resolucao_explicada,
        )
        self.assertNotEqual(resultado["feedback"]["proxima_questao_id"], tentativa["questao"]["id"])

    def test_rede_reenvia_recibo_sem_efeito_duplicado(self):
        self.iniciar("C1")
        comando = self.comando_responder(COMPLETO)
        recibo = self.sessao.executar(comando)
        self.assertEqual(self.sessao.executar(comando), recibo)
        self.assertEqual(len(self.sessao.estado()["historico"]), 1)
        self.assertEqual(recibo["tentativa"]["hp_monstro"], 3)
        comando["avaliacao"] = INCORRETO.para_dict()
        with self.assertRaises(ValueError):
            self.sessao.executar(comando)

    def test_derrota_prevalece_sobre_quatro_acertos_e_preserva_aprendizagem(self):
        self.sessao = SessaoDungeon(self.banco, regras=RegrasCombate(hp_fase=1))
        self.iniciar("C1")
        for _ in range(4):
            resultado = self.responder(COMPLETO)
        self.assertEqual(resultado["tentativa"]["situacao"], "em_andamento")
        self.assertEqual(resultado["tentativa"]["hp_monstro"], 0)
        resultado = self.responder(INCORRETO)
        estado = self.sessao.estado()
        self.assertEqual(resultado["tentativa"]["situacao"], "derrota")
        self.assertEqual(resultado["feedback"]["acao"], "reforcar")
        self.assertEqual(resultado["feedback"]["revisar"][0]["conceito_id"], "C1")
        self.assertEqual(len(estado["historico"]), 5)
        self.assertGreater(estado["pontuacoes"]["C1"], 0)
        self.assertEqual(estado["disponiveis"], ["C1"])

    def test_chefao_valida_60_por_conceito_na_tentativa_padrao(self):
        self.concluir_primeiro_modulo()
        self.iniciar("B1")
        for _ in range(10):
            atual = self.sessao.estado()["tentativa"]["questao"]
            resultado = self.responder(INCORRETO if atual["conceito_id"] == "C6" else COMPLETO)
        tentativa = resultado["tentativa"]
        self.assertGreaterEqual(tentativa["acertos"], 7)
        self.assertEqual(tentativa["evidencia_chefao"]["conceitos"]["C6"]["acertos"], 0)
        self.assertEqual(tentativa["situacao"], "reprovada")
        self.assertNotIn("C7", self.sessao.estado()["disponiveis"])

    def test_chefao_historico_usa_cinco_respostas_validas_por_conceito(self):
        self.sessao = SessaoDungeon(self.banco, criterio_chefao=CriterioChefao.HISTORICO)
        self.concluir_primeiro_modulo()
        self.iniciar("B1")
        for _ in range(10):
            resultado = self.responder(COMPLETO)
        tentativa = resultado["tentativa"]
        self.assertEqual(tentativa["evidencia_chefao"]["criterio"], "historico")
        self.assertTrue(
            all(v["total"] == 5 for v in tentativa["evidencia_chefao"]["conceitos"].values())
        )
        self.assertEqual(tentativa["situacao"], "vitoria")
        self.assertIn("C7", self.sessao.estado()["disponiveis"])
