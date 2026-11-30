import importlib.util
import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch


RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("narracao", RAIZ / "tools" / "narrar-elevenlabs.py")
narracao = importlib.util.module_from_spec(spec)
spec.loader.exec_module(narracao)

PCM = b"\x54\x00\xa9\xff" * 160


class NarracaoElevenLabsTest(unittest.TestCase):
    def setUp(self):
        self.pasta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.pasta / "C1").mkdir()
        self.falas = ["Bem-vindo à cidadela.", "Agora vamos contar as caixas."]
        self.plano = [{
            "id": "C1",
            "modulo": "M1",
            "segmentos": [{"fala": fala} for fala in self.falas],
        }]
        (self.pasta / "plano.json").write_text(json.dumps(self.plano), encoding="utf-8")
        self.vozes = {"M1": "voz-mira"}

    def narrar(self):
        narracao.narrar(self.pasta, "chave-de-teste", self.vozes, narracao.MODELO_PADRAO)

    def test_retorna_wav_compativel_e_reaproveita_falas_apos_erro(self):
        with patch.object(narracao, "solicitar_pcm", side_effect=[PCM, ValueError("HTTP 429")]) as solicitar:
            with self.assertRaisesRegex(ValueError, "C1, fala 2"):
                self.narrar()
            self.assertEqual(solicitar.call_count, 2)

        with patch.object(narracao, "solicitar_pcm", return_value=PCM) as solicitar:
            self.narrar()
            solicitar.assert_called_once()
            chave, voz, corpo = solicitar.call_args.args
            self.assertEqual(chave, "chave-de-teste")
            self.assertEqual(voz, "voz-mira")
            self.assertEqual(json.loads(corpo)["text"], self.falas[1])

        for indice in range(len(self.falas)):
            with wave.open(str(self.pasta / "C1" / f"{indice}.wav"), "rb") as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 16000))
                self.assertEqual(wav.readframes(wav.getnframes()), PCM)

    def test_confere_vozes_antes_de_consumir_creditos(self):
        self.vozes.clear()
        with patch.object(narracao, "solicitar_pcm") as solicitar:
            with self.assertRaisesRegex(ValueError, "--mira"):
                self.narrar()
            solicitar.assert_not_called()

    def test_pcm_invalido_nao_e_salvo(self):
        with patch.object(narracao, "solicitar_pcm", return_value=b"x"):
            with self.assertRaisesRegex(ValueError, "PCM bruto"):
                self.narrar()
        self.assertEqual(list((self.pasta / "elevenlabs-cache").iterdir()), [])
        self.assertFalse((self.pasta / "C1" / "0.wav").exists())

    def test_le_so_a_chave_do_arquivo_local(self):
        env = self.pasta / ".env"
        env.write_text('# Configuração local\nELEVENLABS_API_KEY="chave-de-teste"\n', encoding="utf-8-sig")
        with patch.dict(narracao.os.environ, {"ELEVENLABS_API_KEY": ""}):
            self.assertEqual(narracao.ler_chave(env), "chave-de-teste")

    def test_comando_aceita_so_a_chave_com_vozes_pre_configuradas(self):
        with (
            patch("sys.argv", ["narrar-elevenlabs.py", str(self.pasta)]),
            patch.object(narracao, "ler_chave", return_value="chave-de-teste"),
            patch.object(narracao, "solicitar_pcm", return_value=PCM) as solicitar,
        ):
            narracao.main()
        self.assertEqual(solicitar.call_count, len(self.falas))
        self.assertEqual(solicitar.call_args.args[1], narracao.VOZES_PADRAO["M1"])
