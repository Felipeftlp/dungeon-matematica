"""Gera as falas de um plano de vídeos com a API da ElevenLabs."""

import argparse
import hashlib
import json
import os
import re
import tempfile
import wave
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


FORMATO = "pcm_16000"
MODELO_PADRAO = "eleven_multilingual_v2"
GUIAS = {"M1": "mira", "M2": "nilo", "M3": "lia"}
CODIGO_VIDEO = re.compile(r"(?:C(?:[1-9]|1[0-5])|M[1-3])")
ID_VOZ = re.compile(r"[a-zA-Z0-9_-]{1,128}")


def solicitar_pcm(chave, voz, corpo):
    requisicao = Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voz}?output_format={FORMATO}",
        data=corpo,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    requisicao.add_unredirected_header("xi-api-key", chave)
    try:
        with urlopen(requisicao, timeout=60) as resposta:
            tipo = resposta.headers.get_content_type()
            if tipo.startswith("text/") or tipo == "application/json":
                raise ValueError("A ElevenLabs retornou texto no lugar do áudio.")
            return resposta.read()
    except HTTPError as erro:
        erro.close()
        raise ValueError(f"ElevenLabs retornou HTTP {erro.code}. Confira a chave, a voz e a cota.") from None
    except (URLError, TimeoutError):
        raise ValueError("A conexão com a ElevenLabs falhou. Confira a rede e tente novamente.") from None


def gravar(destino, dados):
    with tempfile.NamedTemporaryFile(dir=destino.parent, delete=False) as arquivo:
        temporario = Path(arquivo.name)
    try:
        temporario.write_bytes(dados)
        temporario.replace(destino)
    finally:
        temporario.unlink(missing_ok=True)


def narrar(trabalho, chave, vozes, modelo):
    plano = json.loads((trabalho / "plano.json").read_text(encoding="utf-8"))
    for video in plano:
        modulo = video.get("modulo")
        if modulo not in GUIAS:
            raise ValueError("Reexecute renderizar-licoes.py preparar para incluir o módulo no plano.")
        voz = vozes.get(modulo) or ""
        if not ID_VOZ.fullmatch(voz):
            raise ValueError(f"Informe um ID de voz válido em --{GUIAS[modulo]}.")
        if not CODIGO_VIDEO.fullmatch(video["id"]):
            raise ValueError("O plano contém um código de vídeo inválido.")

    cache = trabalho / "elevenlabs-cache"
    cache.mkdir(exist_ok=True)
    for video in plano:
        codigo = video["id"]
        voz = vozes[video["modulo"]]
        for indice, trecho in enumerate(video["segmentos"]):
            corpo = json.dumps({"text": trecho["fala"], "model_id": modelo}, ensure_ascii=False).encode("utf-8")
            resumo = hashlib.sha256(f"{voz}/{FORMATO}/".encode() + corpo).hexdigest()
            arquivo_pcm = cache / (resumo + ".pcm")
            em_cache = arquivo_pcm.exists()
            try:
                pcm = arquivo_pcm.read_bytes() if em_cache else solicitar_pcm(chave, voz, corpo)
                if not pcm or len(pcm) % 2 or pcm.startswith(b"RIFF"):
                    raise ValueError("A resposta não é PCM bruto de 16 bits.")
            except ValueError as erro:
                raise ValueError(f"{codigo}, fala {indice + 1}: {erro}") from None
            if not em_cache:
                gravar(arquivo_pcm, pcm)

            dados_wav = BytesIO()
            with wave.open(dados_wav, "wb") as wav:
                wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                wav.writeframes(pcm)
            gravar(trabalho / codigo / f"{indice}.wav", dados_wav.getvalue())
            print(f"{codigo}, fala {indice + 1}: {'reutilizada' if em_cache else 'gerada'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trabalho", type=Path, help="Pasta criada pela etapa preparar")
    for guia in GUIAS.values():
        parser.add_argument(f"--{guia}", help=f"ID da voz de {guia.capitalize()} na ElevenLabs")
    parser.add_argument("--modelo", default=MODELO_PADRAO)
    args = parser.parse_args()
    chave = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not chave:
        parser.error("Configure ELEVENLABS_API_KEY no ambiente local.")
    vozes = {modulo: getattr(args, guia) for modulo, guia in GUIAS.items()}
    try:
        narrar(args.trabalho, chave, vozes, args.modelo)
    except (OSError, ValueError) as erro:
        parser.exit(1, f"{erro}\n")


if __name__ == "__main__":
    main()
