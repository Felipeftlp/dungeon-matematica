"""Produz cenas, legendas e arquivos intermediários das lições narradas."""

import argparse
import json
import math
from pathlib import Path
import wave

from avi import gravar_avi
from cenas import Cena, animar, sonorizar


RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "src" / "dungeon_matematica"
DADOS = PACOTE / "dados"
DESTINO = PACOTE / "expedicao" / "midia"
FPS = 12
VOZES_LOCAIS = (
    ("Microsoft Maria", 1.02),
    ("Microsoft Daniel", 1.06),
    ("Microsoft Maria", 1.08),
)


def preparar(trabalho, *, so_modulos=False, video=None):
    roteiros = json.loads((DADOS / "videos-licoes.json").read_text(encoding="utf-8"))
    plano = []
    for numero, (voz, ritmo) in enumerate(VOZES_LOCAIS, 1):
        modulo = json.loads((DADOS / f"aventura-m{numero}.json").read_text(encoding="utf-8"))
        cenas = [(modulo["id"], modulo["nome"])]
        if not so_modulos:
            cenas.extend((fase["id"], fase["titulo"]) for fase in modulo["fases"])
        for codigo, titulo in cenas:
            if video is not None and codigo != video:
                continue
            pasta = trabalho / codigo
            pasta.mkdir(parents=True, exist_ok=True)
            segmentos = [{"destaque": dica, "fala": fala} for dica, fala in roteiros[codigo]]
            capa = Cena(modulo["id"], titulo, modulo["guia"], 0, segmentos[0]["destaque"])
            capa.quadro(0, 0, capa=True).save(pasta / "0.jpg", quality=86, optimize=True)
            plano.append({
                "id": codigo, "modulo": modulo["id"], "titulo": titulo, "guia": modulo["guia"],
                "voz": voz, "ritmo": ritmo, "segmentos": segmentos,
            })
    (trabalho / "plano.json").write_text(json.dumps(plano, ensure_ascii=False), encoding="utf-8")


def tempo_vtt(quadros):
    milissegundos = quadros * 1000 // FPS
    segundos, milissegundos = divmod(milissegundos, 1000)
    minutos, segundos = divmod(segundos, 60)
    return f"00:{minutos:02d}:{segundos:02d}.{milissegundos:03d}"


def montar(trabalho):
    plano = json.loads((trabalho / "plano.json").read_text(encoding="utf-8"))
    taxa = 16000
    for video in plano:
        pasta = trabalho / video["id"]
        audio = bytearray()
        cenas = []
        cortes = []
        legendas = ["WEBVTT", ""]
        quadros = 0
        for indice, segmento in enumerate(video["segmentos"]):
            with wave.open(str(pasta / f"{indice}.wav"), "rb") as pcm:
                if (pcm.getnchannels(), pcm.getsampwidth(), pcm.getframerate()) != (1, 2, taxa):
                    raise ValueError("A voz deve ser PCM mono de 16 bits, 16 kHz.")
                amostras = pcm.readframes(pcm.getnframes())
            quantidade = math.ceil((len(amostras) / 2 / taxa + 0.36) * FPS)
            inicio, fim = quadros * taxa // FPS, (quadros + quantidade) * taxa // FPS
            cortes.append(inicio)
            audio.extend(amostras.ljust((fim - inicio) * 2, b"\0"))
            cena = Cena(video["modulo"], video["titulo"], video["guia"], indice, segmento["destaque"])
            cenas.extend(animar(cena, quantidade, FPS))
            legendas.extend([
                f"{tempo_vtt(quadros)} --> {tempo_vtt(quadros + quantidade)}",
                segmento["fala"],
                "",
            ])
            quadros += quantidade
        (pasta / "legendas.vtt").write_text("\n".join(legendas), encoding="utf-8", newline="\n")
        gravar_avi(pasta / "video.avi", cenas, sonorizar(audio, taxa, cortes, video["modulo"]), taxa, FPS)
        print(f"{video['id']} — {quadros / FPS:.1f} s")


def publicar(trabalho):
    # Os MP4 finais estão prontos para uso no navegador e não exigem ferramentas de geração.
    DESTINO.mkdir(parents=True, exist_ok=True)
    plano = json.loads((trabalho / "plano.json").read_text(encoding="utf-8"))
    arquivos = {}
    for video in plano:
        codigo = video["id"]
        origem = trabalho / codigo
        mp4 = (origem / "video.mp4").read_bytes()
        if b"avc1" not in mp4 or b"mp4a" not in mp4:
            raise ValueError(f"Faixas de áudio e vídeo ausentes: {codigo}")
        arquivos[codigo] = {
            "mp4": mp4, "vtt": (origem / "legendas.vtt").read_bytes(), "jpg": (origem / "0.jpg").read_bytes(),
        }
    for codigo, extensoes in arquivos.items():
        for extensao, dados in extensoes.items():
            (DESTINO / f"{codigo}.{extensao}").write_bytes(dados)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("etapa", choices=("preparar", "montar", "publicar"))
    parser.add_argument("trabalho", type=Path)
    selecao = parser.add_mutually_exclusive_group()
    selecao.add_argument("--somente-modulos", action="store_true", help="Planejar somente os três vídeos de introdução")
    selecao.add_argument("--video", choices=[f"M{i}" for i in range(1, 4)] + [f"C{i}" for i in range(1, 16)],
                         help="Planejar somente o vídeo indicado")
    args = parser.parse_args()
    if args.etapa == "preparar":
        preparar(args.trabalho, so_modulos=args.somente_modulos, video=args.video)
    elif args.somente_modulos or args.video:
        parser.error("--somente-modulos e --video devem ser usados na etapa preparar")
    else:
        {"montar": montar, "publicar": publicar}[args.etapa](args.trabalho)


if __name__ == "__main__":
    main()
