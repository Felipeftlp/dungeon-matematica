"""Produz os vídeos da Dungeon com a narração da ElevenLabs."""

import argparse
import json
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path


RAIZ = Path(__file__).resolve().parents[1]
TRABALHO = RAIZ / "build" / "videos-elevenlabs"


def executar(script, *args):
    subprocess.run([sys.executable, str(RAIZ / "tools" / script), *args], cwd=RAIZ, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", choices=[f"M{i}" for i in range(1, 4)] + [f"C{i}" for i in range(1, 16)])
    parser.add_argument("--usar-audios-existentes", action="store_true", help="Monta com os WAVs já gerados")
    parser.add_argument("--tomadas-flow", type=Path, help="Pasta com as três tomadas do Flow por vídeo")
    for guia in ("mira", "nilo", "lia"):
        parser.add_argument(f"--{guia}", help=f"Substitui a voz de {guia.capitalize()} na ElevenLabs")
    args = parser.parse_args()

    env = RAIZ / ".env"
    if not args.usar_audios_existentes and not env.is_file():
        with env.open("x", encoding="utf-8") as arquivo:
            arquivo.write((RAIZ / ".env.example").read_text(encoding="utf-8"))
        parser.exit(1, "Preencha ELEVENLABS_API_KEY no .env criado na raiz e rode novamente.\n")

    if not find_spec("imageio_ffmpeg") or not find_spec("PIL"):
        parser.exit(1, 'Instale as ferramentas de produção com python -m pip install -e ".[producao]".\n')
    from imageio_ffmpeg import get_ffmpeg_exe

    trabalho = str(TRABALHO)
    selecao = ["--video", args.video] if args.video else []
    vozes = []
    for guia in ("mira", "nilo", "lia"):
        voz = getattr(args, guia)
        if voz:
            vozes.extend((f"--{guia}", voz))
    if args.usar_audios_existentes and vozes:
        parser.error("--usar-audios-existentes não pode ser combinado com IDs de voz")
    try:
        executar("renderizar-licoes.py", "preparar", trabalho, *selecao)
        if not args.usar_audios_existentes:
            executar("narrar-elevenlabs.py", trabalho, *vozes)
        if args.tomadas_flow:
            executar("renderizar-licoes.py", "montar", trabalho, "--tomadas-flow", str(args.tomadas_flow.resolve()))
            executar("renderizar-licoes.py", "publicar", trabalho)
            return
        ffmpeg = get_ffmpeg_exe()
        executar("renderizar-licoes.py", "montar", trabalho)
        plano = json.loads((TRABALHO / "plano.json").read_text(encoding="utf-8"))
        for video in plano:
            pasta = TRABALHO / video["id"]
            subprocess.run([
                ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(pasta / "video.avi"),
                "-c:v", "libx264", "-crf", "23", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", str(pasta / "video.mp4"),
            ], check=True)
        executar("renderizar-licoes.py", "publicar", trabalho)
    except subprocess.CalledProcessError:
        parser.exit(1, "A produção parou na etapa indicada acima.\n")
    except (OSError, RuntimeError) as erro:
        parser.exit(1, f"A produção parou: {erro}\n")


if __name__ == "__main__":
    main()
