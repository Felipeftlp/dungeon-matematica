import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from dungeon_matematica.aventura import Expedicao, carregar_modulos
from dungeon_matematica.catalogo import MODULOS
from dungeon_matematica.web import manipulador_expedicao
from test_web import ConexaoEmMemoria


class ExpedicaoTest(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.db = Path(pasta.name) / "aventura.sqlite3"
        self.app = Expedicao(self.db, "demo")

    def agir(self, acao, fase="C1", **dados):
        return self.app.agir({"acao": acao, "fase": fase, **dados})

    def iniciar(self, fase):
        _, conteudo = self.app.fases[fase]
        self.agir("escolher", fase)
        self.agir("praticar", fase, opcao=conteudo["pratica"]["correta"])
        return self.agir("iniciar", fase)["fase"]

    def avaliar(self, fase, quantidade_de_acertos):
        etapa = self.iniciar(fase)
        tentativa = etapa["tentativa"]
        _, conteudo = self.app.fases[fase]
        for indice, questao in enumerate(conteudo["questoes"]):
            self.assertEqual(etapa["avaliacao"]["indice"], indice)
            self.assertNotIn("correta", etapa["avaliacao"]["questao"])
            opcao = questao["correta"]
            if indice >= quantidade_de_acertos:
                opcao = (opcao + 1) % 4
            estado = self.agir("responder", fase, tentativa=tentativa, indice=indice, opcao=opcao)
            etapa = estado["fase"]
            self.assertEqual(etapa["feedback"]["indice"], indice)
            if indice < 4:
                etapa = self.agir("continuar", fase, tentativa=tentativa, indice=indice)["fase"]
        self.assertEqual(etapa["resultado"]["total"], 5)
        self.assertEqual(etapa["resultado"]["acertos"], quantidade_de_acertos)
        return estado

    def test_catalogo_tem_licoes_e_cinco_questoes_por_fase(self):
        campanha = carregar_modulos()
        self.assertEqual(len(campanha), 3)
        for capitulo, modulo in zip(campanha, MODULOS):
            self.assertEqual(tuple(f["id"] for f in capitulo["fases"]), modulo.conceitos)
            for fase in capitulo["fases"]:
                self.assertTrue(fase["objetivo"].strip())
                self.assertIn(len(fase["passos"]), (2, 3))
                self.assertEqual(len(fase["questoes"]), 5)
                self.assertNotIn(fase["pratica"]["pergunta"], [q["pergunta"] for q in fase["questoes"]])

    def test_pratica_ensina_antes_da_avaliacao_e_permite_tentar_de_novo(self):
        inicio = self.app.estado()
        self.assertEqual(inicio["disponiveis"], ("C1", "C7", "C12"))
        self.assertEqual(inicio["fase"]["etapa"], "licao")
        self.assertNotIn("correta", inicio["fase"]["pratica"])
        with self.assertRaisesRegex(ValueError, "fase anterior"):
            self.agir("escolher", "C2")
        with self.assertRaisesRegex(ValueError, "prática"):
            self.agir("iniciar")
        pratica = self.app.fases["C1"][1]["pratica"]
        erro = self.agir("praticar", opcao=(pratica["correta"] + 1) % 3)
        self.assertFalse(erro["fase"]["pratica_ok"])
        self.assertEqual(erro["fase"]["feedback"]["explicacao"], pratica["dica"])
        etapa = self.iniciar("C1")
        self.assertTrue(etapa["pratica_ok"])
        self.assertEqual(etapa["avaliacao"]["indice"], 0)

    def test_cinco_perguntas_mesmo_errando_todas_e_nova_tentativa(self):
        estado = self.avaliar("C1", 0)
        self.assertFalse(estado["fase"]["resultado"]["aprovada"])
        self.assertEqual(estado["disponiveis"], ("C1", "C7", "C12"))
        etapa = self.agir("repetir")["fase"]
        self.assertEqual((etapa["etapa"], etapa["tentativa"]), ("licao", 2))
        self.assertFalse(etapa["pratica_ok"])

    def test_retomada_preserva_feedback_e_evita_resposta_duplicada(self):
        etapa = self.iniciar("C1")
        conteudo = self.app.fases["C1"][1]
        dados = {"tentativa": etapa["tentativa"], "indice": 0, "opcao": conteudo["questoes"][0]["correta"]}
        estado = self.agir("responder", **dados)
        with self.assertRaises(ValueError):
            self.agir("responder", **dados)
        self.app = Expedicao(self.db, "demo")
        self.assertEqual(self.app.estado(), estado)
        self.agir("continuar", tentativa=dados["tentativa"], indice=0)
        self.assertEqual(self.app.estado()["fase"]["avaliacao"]["indice"], 1)
        self.assertEqual(Expedicao(self.db, "outro").estado()["fase"]["etapa"], "licao")

    def test_campanha_inteira_concede_os_tres_selos(self):
        for modulo in reversed(MODULOS):
            fases = modulo.conceitos
            for indice, fase in enumerate(fases):
                estado = self.avaliar(fase, 4)
                resultado = estado["fase"]["resultado"]
                self.assertTrue(resultado["aprovada"])
                proxima = fases[indice + 1] if indice + 1 < len(fases) else None
                self.assertEqual(resultado["proxima"], proxima)
                self.assertEqual(bool(resultado["conclusao"]), proxima is None)
        self.assertTrue(estado["campanha_concluida"])
        self.assertEqual([s["modulo"] for s in estado["selos"]], ["M1", "M2", "M3"])
        self.agir("escolher", "C1")
        self.agir("repetir", "C1")
        self.assertTrue(self.app.estado()["campanha_concluida"])

    def test_avanca_so_na_rota_escolhida_e_preserva_progresso_ao_trocar(self):
        with self.assertRaisesRegex(ValueError, "fase anterior"):
            self.agir("escolher", "C13")
        estado = self.avaliar("C12", 4)
        self.assertEqual(estado["disponiveis"], ("C1", "C7", "C12", "C13"))
        self.iniciar("C7")
        self.app = Expedicao(self.db, "demo")
        self.assertEqual(self.app.estado()["fase"]["id"], "C7")
        estado = self.agir("escolher", "C12")
        self.assertTrue(estado["fase"]["resultado"]["aprovada"])

    def test_interface_serve_a_aventura_e_carrega_estados(self):
        handler = manipulador_expedicao(self.app)
        servidor = SimpleNamespace(server_port=8000)
        for rota in ("/", "/app.js", "/estilo.css", "/api/estado"):
            with self.subTest(rota=rota):
                dados = f"GET {rota} HTTP/1.0\r\nHost: 127.0.0.1:8000\r\n\r\n"
                conexao = ConexaoEmMemoria(dados.encode())
                handler(conexao, ("127.0.0.1", 12500), servidor)
                cabecalho, corpo = conexao.saida.getvalue().split(b"\r\n\r\n", 1)
                self.assertIn(b" 200 OK", cabecalho)
                self.assertTrue(corpo)
        self.assertEqual(json.loads(corpo)["fase"]["etapa"], "licao")

    def test_fases_tem_video_narrado_legendas_e_transcricao(self):
        for fase in self.app.ordem:
            with self.subTest(fase=fase):
                jornada = {"ativa": fase, "concluidas": [], "progresso": {}}
                video = self.app._publicar(jornada)["fase"]["video"]
                self.assertEqual(video["url"], f"/midia/{fase}.mp4")
                self.assertEqual(video["legendas"], f"/midia/{fase}.vtt")
                self.assertEqual(video["capa"], f"/midia/{fase}.jpg")
                self.assertEqual(len(video["transcricao"]), 3)

    def test_mapa_oferece_introducoes_dos_tres_modulos(self):
        modulos = self.app.estado()["modulos"]
        self.assertEqual([modulo["id"] for modulo in modulos], ["M1", "M2", "M3"])
        for modulo in modulos:
            codigo = modulo["id"]
            with self.subTest(modulo=codigo):
                video = modulo["video"]
                self.assertEqual(video["url"], f"/midia/{codigo}.mp4")
                self.assertEqual(video["capa"], f"/midia/{codigo}.jpg")
                self.assertEqual(video["legendas"], f"/midia/{codigo}.vtt")
                self.assertEqual(len(video["transcricao"]), 3)

    def test_midia_entrega_video_e_permite_avancar_na_reproducao(self):
        handler = manipulador_expedicao(self.app)
        servidor = SimpleNamespace(server_port=8000)

        def pedir(rota, intervalo="", metodo="GET"):
            requisicao = f"{metodo} {rota} HTTP/1.0\r\nHost: 127.0.0.1:8000\r\n{intervalo}\r\n"
            conexao = ConexaoEmMemoria(requisicao.encode())
            handler(conexao, ("127.0.0.1", 12500), servidor)
            return conexao.saida.getvalue().split(b"\r\n\r\n", 1)

        cabecalhos, video = pedir("/midia/C1.mp4")
        self.assertIn(b"200 OK", cabecalhos)
        self.assertIn(b"Content-Type: video/mp4", cabecalhos)
        self.assertIn(b"Accept-Ranges: bytes", cabecalhos)
        self.assertIn(b"avc1", video)
        self.assertIn(b"mp4a", video)
        cabecalhos, trecho = pedir("/midia/C1.mp4", "Range: bytes=0-31\r\n")
        self.assertIn(b"206 Partial Content", cabecalhos)
        self.assertIn(f"Content-Range: bytes 0-31/{len(video)}".encode(), cabecalhos)
        self.assertEqual(trecho, video[:32])
        cabecalhos, trecho = pedir("/midia/C1.mp4", "Range: bytes=-16\r\n")
        self.assertEqual(trecho, video[-16:])
        cabecalhos, _ = pedir("/midia/C1.mp4", f"Range: bytes={len(video)}-\r\n")
        self.assertIn(b"416", cabecalhos)
        cabecalhos, trecho = pedir("/midia/C1.mp4", metodo="HEAD")
        self.assertIn(f"Content-Length: {len(video)}".encode(), cabecalhos)
        self.assertEqual(trecho, b"")
        self.assertIn(b"WEBVTT", pedir("/midia/C1.vtt")[1])
        self.assertTrue(pedir("/midia/C1.jpg")[1].startswith(b"\xff\xd8"))
        self.assertTrue(pedir("/midia/mapa-do-reino.jpg")[1].startswith(b"\xff\xd8"))
        for modulo in ("M1", "M2", "M3"):
            with self.subTest(modulo=modulo):
                cabecalhos, introducao = pedir(f"/midia/{modulo}.mp4")
                self.assertIn(b"200 OK", cabecalhos)
                self.assertIn(b"mp4a", introducao)
                self.assertIn(b"avc1", introducao)
                self.assertTrue(pedir(f"/midia/{modulo}.jpg")[1].startswith(b"\xff\xd8"))
                self.assertIn(b"WEBVTT", pedir(f"/midia/{modulo}.vtt")[1])
        self.assertIn(b"404", pedir("/midia/C999.mp4")[0])
