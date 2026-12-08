import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from dungeon_matematica.aventura import Expedicao, carregar_modulos
from dungeon_matematica.avaliacao import Avaliacao, EstadoAvaliacao
from dungeon_matematica.catalogo import MODULOS
from dungeon_matematica.correcao_imagem import ErroCorrecaoImagem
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

    @staticmethod
    def resposta(questao, acertar=True):
        if "respostas" in questao:
            return [variantes[0] if acertar else "99999" for variantes in questao["respostas"]]
        if questao["tipo"] == "ordenacao":
            return questao["correta"] if acertar else list(reversed(questao["correta"]))
        return questao["correta"] if acertar else (questao["correta"] + 1) % len(questao["etapas"])

    def iniciar(self, fase):
        _, conteudo = self.app.fases[fase]
        self.agir("escolher", fase)
        self.agir("praticar", fase, resposta=self.resposta(conteudo["pratica_interativa"]))
        return self.agir("iniciar", fase)["fase"]

    def avaliar(self, fase, quantidade_de_acertos):
        etapa = self.iniciar(fase)
        tentativa = etapa["tentativa"]
        _, conteudo = self.app.fases[fase]
        for indice, questao in enumerate(conteudo["questoes_interativas"]):
            self.assertEqual(etapa["avaliacao"]["indice"], indice)
            self.assertFalse({"correta", "respostas", "rubrica"} & etapa["avaliacao"]["questao"].keys())
            resposta = self.resposta(questao, acertar=indice < quantidade_de_acertos)
            estado = self.agir("responder", fase, tentativa=tentativa, indice=indice, resposta=resposta)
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
                questoes = fase["questoes_interativas"]
                self.assertEqual([q["tipo"] for q in questoes], ["lacunas", "ordenacao", "calculo", "erro", "resolucao"])
                self.assertNotIn(fase["pratica_interativa"]["pergunta"], [q["pergunta"] for q in questoes])

    def test_pratica_ensina_antes_da_avaliacao_e_permite_tentar_de_novo(self):
        inicio = self.app.estado()
        self.assertEqual(inicio["disponiveis"], ("C1",))
        self.assertEqual(inicio["fase"]["etapa"], "licao")
        self.assertNotIn("respostas", inicio["fase"]["pratica"])
        with self.assertRaisesRegex(ValueError, "pré-requisitos"):
            self.agir("escolher", "C2")
        with self.assertRaisesRegex(ValueError, "prática"):
            self.agir("iniciar")
        pratica = self.app.fases["C1"][1]["pratica_interativa"]
        erro = self.agir("praticar", resposta=["30"])
        self.assertFalse(erro["fase"]["pratica_ok"])
        self.assertEqual(erro["fase"]["feedback"]["explicacao"], pratica["dica"])
        etapa = self.iniciar("C1")
        self.assertTrue(etapa["pratica_ok"])
        self.assertEqual(etapa["avaliacao"]["indice"], 0)

    def test_cinco_perguntas_mesmo_errando_todas_e_nova_tentativa(self):
        estado = self.avaliar("C1", 0)
        self.assertFalse(estado["fase"]["resultado"]["aprovada"])
        self.assertEqual(estado["disponiveis"], ("C1",))
        etapa = self.agir("repetir")["fase"]
        self.assertEqual((etapa["etapa"], etapa["tentativa"]), ("licao", 2))
        self.assertFalse(etapa["pratica_ok"])

    def test_retomada_preserva_feedback_e_evita_resposta_duplicada(self):
        etapa = self.iniciar("C1")
        conteudo = self.app.fases["C1"][1]
        dados = {"tentativa": etapa["tentativa"], "indice": 0,
                 "resposta": self.resposta(conteudo["questoes_interativas"][0])}
        estado = self.agir("responder", **dados)
        with self.assertRaises(ValueError):
            self.agir("responder", **dados)
        self.app = Expedicao(self.db, "demo")
        self.assertEqual(self.app.estado(), estado)
        self.agir("continuar", tentativa=dados["tentativa"], indice=0)
        self.assertEqual(self.app.estado()["fase"]["avaliacao"]["indice"], 1)
        self.assertEqual(Expedicao(self.db, "outro").estado()["fase"]["etapa"], "licao")

    def test_ordenacao_rejeita_itens_repetidos_sem_consumir_resposta(self):
        self.iniciar("C1")
        self.agir("responder", tentativa=1, indice=0, resposta=["  CENTENAS ", "600"])
        estado = self.agir("continuar", tentativa=1, indice=0)
        with self.assertRaisesRegex(ValueError, "sem repetições"):
            self.agir("responder", tentativa=1, indice=1, resposta=[0, 0, 1, 2])
        self.assertEqual(self.app.estado(), estado)
        estado = self.agir("responder", tentativa=1, indice=1, resposta=[2, 3, 0, 1])
        self.assertTrue(estado["fase"]["feedback"]["correta"])
        self.agir("continuar", tentativa=1, indice=1)
        estado = self.agir("responder", tentativa=1, indice=2, resposta=["8.000", "30", "9"])
        self.assertTrue(estado["fase"]["feedback"]["correta"])

    def test_anexo_consulta_rubrica_e_pede_reenvio_sem_pontuar(self):
        self.iniciar("C1")
        consulta = {"fase": "C1", "tentativa": "1", "indice": "0"}
        with self.assertRaisesRegex(ValueError, "não recebe fotos"):
            self.app.referencia_anexo(consulta)
        conteudo = self.app.fases["C1"][1]["questoes_interativas"]
        for indice, questao in enumerate(conteudo[:4]):
            self.agir("responder", tentativa=1, indice=indice, resposta=self.resposta(questao))
            self.agir("continuar", tentativa=1, indice=indice)
        consulta["indice"] = "4"
        self.assertEqual(self.app.referencia_anexo(consulta)["resposta"], "2641")
        pendente = self.agir("corrigir_anexo", tentativa=1, indice=4, veredito="reenvio")["fase"]
        self.assertEqual(pendente["avaliacao"]["indice"], 4)
        self.assertIn("aviso_anexo", pendente["avaliacao"])
        self.assertIsNone(pendente["feedback"])
        self.app = Expedicao(self.db, "demo")
        final = self.agir("corrigir_anexo", tentativa=1, indice=4, veredito="completo")["fase"]
        self.assertEqual(final["resultado"]["acertos"], 5)
        self.assertTrue(final["feedback"]["anexo"])
        with self.assertRaisesRegex(ValueError, "mudou"):
            self.app.referencia_anexo(consulta)

    def test_foto_por_ia_preserva_tentativa_e_aplica_parecer_uma_vez(self):
        corretor = Mock()
        self.app = Expedicao(self.db, "demo", corretor)
        for requisito in ("C1", "C2", "C4", "C5", "C7", "C8", "C11"):
            self.avaliar(requisito, 4)
        self.iniciar("C12")
        questoes = self.app.fases["C12"][1]["questoes_interativas"]
        for indice, questao in enumerate(questoes[:4]):
            self.agir("responder", "C12", tentativa=1, indice=indice, resposta=self.resposta(questao))
            self.agir("continuar", "C12", tentativa=1, indice=indice)
        consulta = {"fase": "C12", "tentativa": "1", "indice": "4"}
        estado = self.app.estado()
        self.assertTrue(estado["correcao_automatica"])
        corretor.corrigir.side_effect = ErroCorrecaoImagem("Serviço indisponível.")
        with self.assertRaises(ErroCorrecaoImagem):
            self.app.corrigir_foto(consulta, b"imagem", "image/png")
        self.assertEqual(self.app.estado(), estado)

        corretor.corrigir.side_effect = None
        corretor.corrigir.return_value = Avaliacao(EstadoAvaliacao.REENVIO, None, "Envie uma nova foto.")
        pendente = self.app.corrigir_foto(consulta, b"imagem", "image/png")["fase"]
        self.assertEqual(pendente["avaliacao"]["indice"], 4)
        self.assertIn("aviso_anexo", pendente["avaliacao"])
        self.assertIsNone(pendente["feedback"])
        self.assertEqual(corretor.corrigir.call_args.args[-1].resposta, "32%")

        corretor.corrigir.return_value = Avaliacao(EstadoAvaliacao.COMPLETO, True, "O cálculo e a resposta estão corretos.")
        resultado = self.app.corrigir_foto(consulta, b"imagem", "image/png")["fase"]
        self.assertEqual(resultado["resultado"]["acertos"], 5)
        self.assertTrue(resultado["feedback"]["correcao_ia"])
        with self.assertRaisesRegex(ValueError, "mudou"):
            self.app.corrigir_foto(consulta, b"imagem", "image/png")
        self.assertEqual(corretor.corrigir.call_count, 3)

    def test_retomada_de_avaliacao_antiga_mantem_a_ordem_original(self):
        antiga = {"ativa": "C1", "concluidas": [], "progresso": {"C1": {
            "etapa": "avaliacao", "tentativa": 1, "pratica_ok": True, "acertos": 1, "respondidas": 1,
            "feedback": {"origem": "avaliacao", "indice": 0, "opcao": 2, "correta": True, "explicacao": "Certo."},
        }}}
        with closing(sqlite3.connect(self.db)) as conexao, conexao:
            conexao.execute("INSERT INTO expedicoes VALUES (?, ?)", ("demo", json.dumps(antiga)))
        questoes = self.app.fases["C1"][1]["questoes"]
        primeira = self.app.estado()["fase"]["avaliacao"]["questao"]
        self.assertEqual(primeira["opcoes"], questoes[0]["opcoes"])
        self.agir("continuar", tentativa=1, indice=0)
        for indice, questao in enumerate(questoes[1:], 1):
            self.agir("responder", tentativa=1, indice=indice, opcao=questao["correta"])
            if indice < 4:
                self.agir("continuar", tentativa=1, indice=indice)
        self.assertEqual(self.app.estado()["fase"]["resultado"]["acertos"], 5)
        self.agir("repetir")
        comeco = self.iniciar("C1")
        self.assertEqual(comeco["avaliacao"]["questao"]["tipo"], "lacunas")

    def test_campanha_inteira_concede_os_tres_selos(self):
        for modulo in MODULOS:
            for fase in modulo.conceitos:
                estado = self.avaliar(fase, 4)
                resultado = estado["fase"]["resultado"]
                self.assertTrue(resultado["aprovada"])
                if resultado["proxima"] is not None:
                    self.assertIn(resultado["proxima"], estado["disponiveis"])
                    self.assertNotIn(resultado["proxima"], estado["concluidas"])
                else:
                    self.assertTrue(resultado["conclusao"])
        self.assertTrue(estado["campanha_concluida"])
        self.assertEqual([s["modulo"] for s in estado["selos"]], ["M1", "M2", "M3"])
        self.agir("escolher", "C1")
        self.agir("repetir", "C1")
        self.assertTrue(self.app.estado()["campanha_concluida"])

    def test_grafo_libera_ramos_sem_exigir_o_fim_do_modulo_anterior(self):
        inicio = self.app.estado()
        self.assertEqual([m["liberado"] for m in inicio["modulos"]], [True, False, False])
        self.assertEqual(inicio["modulos"][1]["fases"][0]["pre_requisitos_pendentes"], ["C1", "C5"])
        for codigo in ("C7", "C12"):
            with self.subTest(fase=codigo), self.assertRaisesRegex(ValueError, "pré-requisitos"):
                self.agir("escolher", codigo)

        estado = self.avaliar("C1", 4)
        self.assertEqual(estado["disponiveis"], ("C1", "C2", "C3"))
        self.assertEqual(estado["fase"]["resultado"]["proxima"], "C2")
        self.avaliar("C2", 4)
        self.avaliar("C4", 4)
        estado = self.avaliar("C5", 4)
        self.assertEqual([m["liberado"] for m in estado["modulos"]], [True, True, False])
        self.assertEqual(estado["fase"]["resultado"]["proxima"], "C3")
        self.assertIn("C7", estado["disponiveis"])
        self.assertNotIn("C6", estado["disponiveis"])
        self.assertFalse(estado["selos"])

        self.avaliar("C7", 4)
        estado = self.avaliar("C8", 4)
        self.assertEqual(tuple(c for c in estado["disponiveis"] if c in ("C9", "C10", "C11")), ("C9", "C10", "C11"))
        estado = self.avaliar("C11", 4)
        self.assertEqual([m["liberado"] for m in estado["modulos"]], [True, True, True])
        self.assertFalse(estado["fase"]["resultado"]["conclusao"])
        self.assertEqual(estado["fase"]["resultado"]["proxima"], "C9")
        self.assertFalse(estado["selos"])

        self.avaliar("C12", 4)
        estado = self.avaliar("C13", 4)
        self.assertNotIn("C14", estado["disponiveis"])
        self.assertEqual(estado["modulos"][2]["fases"][2]["pre_requisitos_pendentes"], ["C10"])
        with self.assertRaisesRegex(ValueError, "pré-requisitos"):
            self.agir("escolher", "C14")
        self.avaliar("C10", 4)
        estado = self.avaliar("C9", 4)
        self.assertIn("C14", estado["disponiveis"])
        self.assertTrue(estado["fase"]["resultado"]["conclusao"])
        self.assertIsNone(estado["fase"]["resultado"]["proxima"])
        self.assertEqual([selo["modulo"] for selo in estado["selos"]], ["M2"])

    def test_retomada_antiga_preserva_fase_concluida_e_redireciona_fase_bloqueada(self):
        antiga = {"ativa": "C12", "concluidas": ["C7"], "progresso": {"C12": {
            "etapa": "licao", "tentativa": 2, "pratica_ok": True, "feedback": None,
        }}}
        with closing(sqlite3.connect(self.db)) as conexao, conexao:
            conexao.execute("INSERT INTO expedicoes VALUES (?, ?)", ("demo", json.dumps(antiga)))
        estado = self.app.estado()
        self.assertEqual(estado["fase"]["id"], "C1")
        self.assertIn("C7", estado["disponiveis"])
        self.assertEqual(estado["concluidas"], ["C7"])
        self.assertNotIn("C12", estado["disponiveis"])
        with self.assertRaisesRegex(ValueError, "pré-requisitos"):
            self.agir("praticar", "C12", resposta=["0"])

        self.avaliar("C8", 4)
        self.avaliar("C11", 4)
        estado = self.agir("escolher", "C12")
        self.assertEqual(estado["fase"]["tentativa"], 2)
        self.assertTrue(estado["fase"]["pratica_ok"])

    def test_preserva_progresso_ao_trocar_entre_rotas_liberadas(self):
        for codigo in ("C1", "C2", "C4", "C5"):
            self.avaliar(codigo, 4)
        self.iniciar("C7")
        self.app = Expedicao(self.db, "demo")
        self.assertEqual(self.app.estado()["fase"]["id"], "C7")
        estado = self.agir("escolher", "C5")
        self.assertTrue(estado["fase"]["resultado"]["aprovada"])
        estado = self.agir("escolher", "C7")
        self.assertEqual(estado["fase"]["avaliacao"]["indice"], 0)

    def test_interface_serve_a_aventura_e_carrega_estados(self):
        handler = manipulador_expedicao(self.app)
        servidor = SimpleNamespace(server_port=8000)
        for rota in ("/", "/app.js", "/questoes.js", "/estilo.css", "/api/estado"):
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
