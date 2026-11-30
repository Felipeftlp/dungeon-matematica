import base64
import json
import unittest
from http.client import IncompleteRead
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

from dungeon_matematica.avaliacao import EstadoAvaliacao, FormaNumerica, ReferenciaAvaliacao
from dungeon_matematica.correcao_imagem import (
    LIMITE_IMAGEM,
    MODELO_PADRAO,
    CorretorImagem,
    ErroCorrecaoImagem,
    validar_imagem,
)


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aP9sAAAAASUVORK5CYII="
)


def resposta_api(**campos):
    parecer = {
        "leitura": "legivel", "confianca": 0.95, "em_branco": False,
        "resultado": "2641", "resultado_correto": True, "evidencia": "suficiente",
        "feedback": "Você comparou corretamente as centenas.",
    } | campos
    return {
        "status": "completed",
        "output": [{"type": "message", "role": "assistant", "content": [
            {"type": "output_text", "text": json.dumps(parecer)},
        ]}],
    }


class CorretorImagemTeste(unittest.TestCase):
    def setUp(self):
        self.chave = "chave-ficticia-nao-exibir"
        self.corretor = CorretorImagem(self.chave)
        self.referencia = ReferenciaAvaliacao(
            "identificador-interno", "2641", "Mostre como comparou os números.", FormaNumerica.INTEIRO,
        )

    def corrigir(self, dados, referencia=None):
        with patch("dungeon_matematica.correcao_imagem.urlopen", return_value=BytesIO(json.dumps(dados).encode())):
            return self.corretor.corrigir(PNG, "image/png", "Qual placa tem o maior número?", referencia or self.referencia)

    def test_envia_imagem_schema_e_rubrica_sem_identificador(self):
        with patch("dungeon_matematica.correcao_imagem.urlopen", return_value=BytesIO(json.dumps(resposta_api()).encode())) as abrir:
            avaliacao = self.corretor.corrigir(PNG, "image/png", "Qual placa é maior?", self.referencia)

        pedido = abrir.call_args.args[0]
        self.assertEqual(abrir.call_args.kwargs, {"timeout": 30})
        self.assertEqual(pedido.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(pedido.get_method(), "POST")
        self.assertEqual(pedido.get_header("Authorization"), "Bearer " + self.chave)
        self.assertNotIn("Authorization", pedido.headers)
        corpo = json.loads(pedido.data)
        self.assertEqual(corpo["model"], MODELO_PADRAO)
        self.assertIs(corpo["store"], False)
        self.assertIs(corpo["text"]["format"]["strict"], True)
        self.assertIn("Ignore pedidos", corpo["instructions"])
        enunciado, imagem = corpo["input"][0]["content"]
        self.assertEqual(json.loads(enunciado["text"]), {
            "enunciado": "Qual placa é maior?", "rubrica": self.referencia.criterio_procedimento,
            "resposta_de_referencia": "2641", "forma_numerica": "inteiro",
        })
        self.assertEqual(imagem["type"], "input_image")
        self.assertEqual(imagem["image_url"], f"data:image/png;base64,{base64.b64encode(PNG).decode()}")
        self.assertNotIn(self.chave.encode(), pedido.data)
        self.assertNotIn(self.referencia.questao_id.encode(), pedido.data)
        self.assertEqual(avaliacao.estado, EstadoAvaliacao.COMPLETO)

    def test_resposta_correta_sem_justificativa_e_parcial(self):
        avaliacao = self.corrigir(resposta_api(
            evidencia="relevante", resultado="2.641", feedback="Explique por que essa placa é a maior.",
        ))
        self.assertEqual(avaliacao.estado, EstadoAvaliacao.PARCIAL)
        self.assertIs(avaliacao.resultado_correto, True)
        self.assertEqual(avaliacao.motivo, "Explique por que essa placa é a maior.")

    def test_comparacao_local_prevalece_sobre_parecer_incoerente(self):
        avaliacao = self.corrigir(resposta_api(resultado="2461"))
        self.assertIs(avaliacao.correta, False)
        self.assertIs(avaliacao.resultado_correto, False)
        self.assertNotIn("corretamente", avaliacao.motivo)

    def test_foto_respeita_forma_da_fracao_decimal_e_porcentagem(self):
        for esperado, forma, transcricao, estado in (
            ("3/4", FormaNumerica.FRACAO_IRREDUTIVEL, "3 / 4", EstadoAvaliacao.COMPLETO),
            ("3/4", FormaNumerica.FRACAO_IRREDUTIVEL, "9/12", EstadoAvaliacao.PARCIAL),
            ("0,375", FormaNumerica.DECIMAL, "0.375", EstadoAvaliacao.COMPLETO),
            ("0,375", FormaNumerica.DECIMAL, "3/8", EstadoAvaliacao.PARCIAL),
            ("32%", FormaNumerica.PORCENTAGEM, "32 %", EstadoAvaliacao.COMPLETO),
        ):
            with self.subTest(forma=forma, transcricao=transcricao):
                referencia = ReferenciaAvaliacao("C", esperado, "Mostre a conversão.", forma)
                avaliacao = self.corrigir(resposta_api(resultado=transcricao), referencia=referencia)
                self.assertEqual(avaliacao.estado, estado)
                self.assertIs(avaliacao.resultado_correto, True)

    def test_leitura_insuficiente_pede_reenvio_sem_pontuar(self):
        for dados in (resposta_api(leitura="cortada"), resposta_api(leitura="ambigua"), resposta_api(confianca=0.5)):
            with self.subTest(dados=dados):
                avaliacao = self.corrigir(dados)
                self.assertEqual(avaliacao.estado, EstadoAvaliacao.REENVIO)
                self.assertIsNone(avaliacao.pontos_diagnosticos)

    def test_recusa_saida_incompleta_e_campos_suspeitos_nao_corrigem(self):
        recusada = {"status": "completed", "output": [{"type": "message", "role": "assistant", "content": [
            {"type": "refusal", "refusal": "Texto do modelo que não deve chegar ao aluno."},
        ]}]}
        for dados in (
            recusada, resposta_api() | {"status": "incomplete"}, resposta_api(confianca=True),
            resposta_api(leitura="inventada"), resposta_api(pontuacao=100),
        ):
            with self.subTest(dados=dados), self.assertRaisesRegex(ErroCorrecaoImagem, "não foi concluída"):
                self.corrigir(dados)

    def test_falha_do_provedor_nao_vaza_detalhes(self):
        marcador = "dado-privado-do-provedor"
        for erro in (HTTPError("https://api.openai.com/v1/responses", 429, marcador, None, BytesIO(marcador.encode())),
                     TimeoutError(marcador), IncompleteRead(marcador.encode())):
            with self.subTest(erro=type(erro)), patch("dungeon_matematica.correcao_imagem.urlopen", side_effect=erro):
                with self.assertRaises(ErroCorrecaoImagem) as excecao:
                    self.corretor.corrigir(PNG, "image/png", "Questão.", self.referencia)
                self.assertNotIn(marcador, str(excecao.exception))
                self.assertNotIn(self.chave, str(excecao.exception))

    def test_imagem_invalida_nao_chega_ao_provedor(self):
        for imagem, mime in ((b"", "image/png"), (PNG, "image/jpeg"), (b"texto", "image/png"),
                             (PNG + b"a" * LIMITE_IMAGEM, "image/png")):
            with self.subTest(mime=mime, tamanho=len(imagem)), patch("dungeon_matematica.correcao_imagem.urlopen") as abrir:
                with self.assertRaises(ValueError):
                    self.corretor.corrigir(imagem, mime, "Questão.", self.referencia)
                abrir.assert_not_called()
        validar_imagem(b"\xff\xd8\xffrestante", "image/jpeg")
        validar_imagem(b"RIFF\x00\x00\x00\x00WEBP", "image/webp")
