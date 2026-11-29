from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from dungeon_matematica.web import InterfaceDungeon, manipulador


class ConexaoEmMemoria:
    def __init__(self, mensagem: bytes):
        self.entrada = BytesIO(mensagem)
        self.saida = BytesIO()

    def makefile(self, modo, tamanho):
        return self.entrada

    def sendall(self, dados):
        self.saida.write(dados)


class InterfaceDungeonTest(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.db = Path(pasta.name) / "partida.sqlite3"
        self.app = InterfaceDungeon(self.db, "demo")

    def iniciar(self, encontro="C1", identificador="tentativa-1"):
        return self.app.iniciar({"id": identificador, "encontro": encontro})

    def responder(self, estado, numero, veredito, **campos):
        tentativa = estado["tentativa"]
        return self.app.responder({
            "id": f"avaliacao-{numero}",
            "tentativa": tentativa["id"],
            "questao": tentativa["questao"]["id"],
            "veredito": veredito,
            **campos,
        })

    def test_mapa_e_recompensa_seguem_a_progressao(self):
        partida = self.app.estado()
        self.assertEqual(partida["disponiveis"], ["C1"])
        self.assertEqual(len(partida["modulos"]), 3)
        with self.assertRaises(ValueError):
            self.iniciar("B1")
        partida = self.iniciar()
        self.assertNotIn("resposta", partida["tentativa"]["questao"])
        self.assertNotIn("historico", partida)
        for indice in range(5):
            partida = self.responder(partida, indice, "completo")
        self.assertEqual(partida["tentativa"]["situacao"], "vitoria")
        self.assertEqual(partida["concluidos"], ["C1"])
        self.assertIn("C2", partida["disponiveis"])

    def test_reenvio_e_feedback_persistem_ao_reabrir(self):
        partida = self.iniciar()
        tentativa = partida["tentativa"]
        consulta = {"tentativa": tentativa["id"], "questao": tentativa["questao"]["id"]}
        self.assertTrue(self.app.correcao(consulta)["procedimento"])
        reenvio = self.responder(partida, 1, "reenvio")
        self.assertEqual(reenvio["tentativa"], tentativa)
        self.assertEqual(reenvio["pontuacoes"], partida["pontuacoes"])
        self.assertEqual(reenvio["feedback"]["acao"], "reenviar")
        self.assertEqual(InterfaceDungeon(self.db, "demo").estado(), reenvio)

        avaliada = self.responder(reenvio, 2, "parcial", resultado_correto=True)
        self.assertEqual(avaliada["tentativa"]["respondidas"], 1)
        self.assertEqual(avaliada["tentativa"]["hp_jogador"], 2)
        self.assertEqual(avaliada["feedback"]["acao"], "explicar")
        self.assertTrue(avaliada["feedback"]["explicacao"])
        with self.assertRaises(ValueError):
            self.app.correcao(consulta)
        self.assertEqual(self.responder(reenvio, 2, "parcial", resultado_correto=True), avaliada)

    def test_reforco_mostra_pratica_sem_mudar_partida(self):
        partida = self.iniciar()
        with self.assertRaises(ValueError):
            self.app.reforco({"conceito": "C1"})
        for indice in range(3):
            partida = self.responder(partida, indice, "incorreto")
        self.assertEqual(partida["tentativa"]["situacao"], "derrota")
        self.assertEqual(partida["feedback"]["acao"], "reforcar")
        pratica = self.app.reforco({"conceito": "C1"})
        self.assertTrue(pratica["enunciado"])
        self.assertTrue(pratica["resolucao"])
        self.assertEqual(self.app.estado(), partida)

    def test_http_entrega_pagina_e_recusa_origem_externa(self):
        handler = manipulador(self.app)
        servidor = SimpleNamespace(server_port=8000)
        for rota, tipo in (("/", "text/html"), ("/estilo.css", "text/css"), ("/app.js", "text/javascript")):
            with self.subTest(rota=rota):
                conexao = ConexaoEmMemoria(f"GET {rota} HTTP/1.0\r\nHost: 127.0.0.1:8000\r\n\r\n".encode())
                handler(conexao, ("127.0.0.1", 12345), servidor)
                cabecalho, corpo = conexao.saida.getvalue().split(b"\r\n\r\n", 1)
                self.assertIn(b" 200 OK", cabecalho)
                self.assertIn(f"Content-Type: {tipo}; charset=utf-8".encode(), cabecalho)
                self.assertTrue(corpo)
        conexao = ConexaoEmMemoria(
            b"POST /api/iniciar HTTP/1.0\r\nHost: 127.0.0.1:8000\r\nOrigin: https://example.org\r\n\r\n"
        )
        handler(conexao, ("127.0.0.1", 12345), servidor)
        self.assertIn(b" 403 Forbidden", conexao.saida.getvalue())
        dados = b'{"id":"partida-local","encontro":"C1"}'
        cabecalhos = (
            "POST /api/iniciar HTTP/1.0\r\nHost: 127.0.0.1:8000\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(dados)}\r\n\r\n"
        )
        conexao = ConexaoEmMemoria(cabecalhos.encode() + dados)
        handler(conexao, ("127.0.0.1", 12345), servidor)
        cabecalho, corpo = conexao.saida.getvalue().split(b"\r\n\r\n", 1)
        self.assertIn(b" 200 OK", cabecalho)
        self.assertEqual(json.loads(corpo)["tentativa"]["encontro_id"], "C1")
