"""Produz cenas, legendas e arquivos intermediários das lições narradas."""

import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import wave

from avi import gravar_avi
from cenas import Cena, animar, sonorizar


RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "src" / "dungeon_matematica"
DADOS = PACOTE / "dados"
DESTINO = PACOTE / "expedicao" / "midia"
FPS = 12
# Tomadas em que os indicadores gerados pelo Veo ficaram nas bordas.
TOMADAS_COM_INDICADORES = {"M2": (0, 1, 2), "C7": (0, 2), "C9": (0, 1, 2),
                          "M3": (1, 2), "C14": (0,)}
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


def tempo_vtt(quadros, fps=FPS):
    milissegundos = quadros * 1000 // fps
    segundos, milissegundos = divmod(milissegundos, 1000)
    minutos, segundos = divmod(segundos, 60)
    return f"00:{minutos:02d}:{segundos:02d}.{milissegundos:03d}"


def preparar_falas(pasta, video, fps=FPS):
    taxa = 16000
    audio = bytearray()
    cortes = []
    duracoes = []
    legendas = ["WEBVTT", ""]
    quadros = 0
    for indice, segmento in enumerate(video["segmentos"]):
        with wave.open(str(pasta / f"{indice}.wav"), "rb") as pcm:
            if (pcm.getnchannels(), pcm.getsampwidth(), pcm.getframerate()) != (1, 2, taxa):
                raise ValueError(f"A voz de {video['id']} deve ser PCM mono de 16 bits, 16 kHz.")
            amostras = pcm.readframes(pcm.getnframes())
        if not amostras:
            raise ValueError(f"Fala vazia em {video['id']}, cena {indice + 1}.")
        quantidade = math.ceil((len(amostras) / 2 / taxa + 0.36) * fps)
        inicio, fim = quadros * taxa // fps, (quadros + quantidade) * taxa // fps
        cortes.append(inicio)
        duracoes.append(quantidade)
        audio.extend(amostras.ljust((fim - inicio) * 2, b"\0"))
        legendas.extend([
            f"{tempo_vtt(quadros, fps)} --> {tempo_vtt(quadros + quantidade, fps)}",
            segmento["fala"],
            "",
        ])
        quadros += quantidade
    (pasta / "legendas.vtt").write_text("\n".join(legendas), encoding="utf-8", newline="\n")
    return duracoes, sonorizar(audio, taxa, cortes, video["modulo"]), taxa


def montar(trabalho):
    plano = json.loads((trabalho / "plano.json").read_text(encoding="utf-8"))
    for video in plano:
        pasta = trabalho / video["id"]
        duracoes, audio, taxa = preparar_falas(pasta, video)
        cenas = []
        for indice, (segmento, quantidade) in enumerate(zip(video["segmentos"], duracoes, strict=True)):
            cena = Cena(video["modulo"], video["titulo"], video["guia"], indice, segmento["destaque"])
            cenas.extend(animar(cena, quantidade, FPS))
        gravar_avi(pasta / "video.avi", cenas, audio, taxa, FPS)
        print(f"{video['id']} - {sum(duracoes) / FPS:.1f} s")


def duracao_tomada(ffmpeg, arquivo):
    info = subprocess.run([ffmpeg, "-hide_banner", "-i", str(arquivo)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stderr
    duracao = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    if not duracao or "Video:" not in info:
        raise ValueError(f"Tomada inválida: {arquivo}")
    h, m, s = map(float, duracao.groups())
    return h * 3600 + m * 60 + s


def montar_flow(trabalho, tomadas):
    from imageio_ffmpeg import get_ffmpeg_exe
    from quadros_flow import desenhar_quadro

    ffmpeg = get_ffmpeg_exe()
    fps = 24
    plano = json.loads((trabalho / "plano.json").read_text(encoding="utf-8"))
    faltantes = [tomadas / video["id"] / f"{indice + 1}.mp4"
                 for video in plano for indice in range(len(video["segmentos"]))
                 if not (tomadas / video["id"] / f"{indice + 1}.mp4").is_file()]
    if faltantes:
        raise ValueError("Tomadas ausentes:\n" + "\n".join(str(caminho) for caminho in faltantes))

    base = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
    for video in plano:
        codigo = video["id"]
        pasta = trabalho / codigo
        duracoes, audio, taxa = preparar_falas(pasta, video, fps)
        voz = pasta / "narracao.wav"
        with wave.open(str(voz), "wb") as pcm:
            pcm.setparams((1, 2, taxa, 0, "NONE", "not compressed"))
            pcm.writeframes(audio)

        fontes = [tomadas / codigo / f"{indice + 1}.mp4" for indice in range(len(duracoes))]
        comando = base.copy()
        filtros = []
        for indice, (arquivo, quadros) in enumerate(zip(fontes, duracoes, strict=True)):
            comando.extend(("-i", str(arquivo)))
            fator = (quadros / fps) / duracao_tomada(ffmpeg, arquivo)
            margem = "crop=iw*0.78:ih*0.78:iw*0.11:ih*0.105," if indice in TOMADAS_COM_INDICADORES.get(codigo, ()) else ""
            filtros.append(
                f"[{indice}:v]{margem}scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
                f"setsar=1,setpts={fator:.8f}*(PTS-STARTPTS),fps={fps},"
                f"tpad=stop_mode=clone:stop_duration=0.25,trim=end_frame={quadros}[v{indice}]"
            )
        if codigo != "C1":
            for indice in range(len(duracoes)):
                quadro = pasta / f"quadro-{indice + 1}.png"
                desenhar_quadro(video, indice).save(quadro)
                comando.extend(("-i", str(quadro)))
                filtros.append(f"[v{indice}][{len(duracoes) + indice}:v]overlay[vf{indice}]")
        principal = "v" if codigo == "C1" else "vf"
        entradas = "".join(f"[{principal}{indice}]" for indice in range(len(duracoes)))
        filtros.append(f"{entradas}concat=n={len(duracoes)}:v=1:a=0[saida]")
        destino = pasta / "video.mp4"
        temporario = pasta / "montagem.mp4"
        comando.extend(("-i", str(voz), "-filter_complex", ";".join(filtros), "-map", "[saida]",
                         "-map", f"{len(duracoes) * (1 if codigo == 'C1' else 2)}:a:0",
                         "-c:v", "libx264", "-crf", "25", "-preset", "fast", "-pix_fmt", "yuv420p",
                         "-c:a", "aac", "-b:a", "64k", "-metadata",
                         f"title={video['titulo']} · Narração: ElevenLabs.io", "-movflags", "+faststart", str(temporario)))
        subprocess.run(comando, check=True)
        temporario.replace(destino)
        subprocess.run([*base, "-ss", "0.8", "-i", str(destino), "-frames:v", "1", "-vf", "scale=640:360",
                        "-q:v", "3", str(pasta / "0.jpg")], check=True)
        print(f"{codigo} - {sum(duracoes) / fps:.1f} s")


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
    parser.add_argument("--tomadas-flow", type=Path, help="Pasta com as tomadas numeradas por vídeo")
    selecao = parser.add_mutually_exclusive_group()
    selecao.add_argument("--somente-modulos", action="store_true", help="Planejar somente os três vídeos de introdução")
    selecao.add_argument("--video", choices=[f"M{i}" for i in range(1, 4)] + [f"C{i}" for i in range(1, 16)],
                         help="Planejar somente o vídeo indicado")
    args = parser.parse_args()
    if args.tomadas_flow and args.etapa != "montar":
        parser.error("--tomadas-flow só pode ser usado na etapa montar")
    if args.etapa == "preparar":
        preparar(args.trabalho, so_modulos=args.somente_modulos, video=args.video)
    elif args.somente_modulos or args.video:
        parser.error("--somente-modulos e --video devem ser usados na etapa preparar")
    elif args.tomadas_flow:
        montar_flow(args.trabalho, args.tomadas_flow)
    else:
        {"montar": montar, "publicar": publicar}[args.etapa](args.trabalho)


if __name__ == "__main__":
    main()
