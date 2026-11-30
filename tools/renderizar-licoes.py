"""Produz cenas, legendas e arquivos intermediários das lições narradas."""

import argparse
import io
import json
import math
import os
from pathlib import Path
import wave

from PIL import Image, ImageDraw, ImageFont

from avi import gravar_avi


RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "src" / "dungeon_matematica"
DADOS = PACOTE / "dados"
DESTINO = PACOTE / "expedicao" / "midia"
FONTES = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
FPS = 12
TEMAS = (
    ("#1c2736", "#303e4c", "#f0c97c", "#756886", "#f0ad91", "Microsoft Maria", 0.96),
    ("#132f3a", "#244d58", "#9de5d5", "#427c86", "#bb8564", "Microsoft Daniel", 1.01),
    ("#342636", "#553951", "#f4bb92", "#9a5974", "#dfaa78", "Microsoft Maria", 1.02),
)


def fonte(nome, tamanho):
    return ImageFont.truetype(str(FONTES / nome), tamanho)


def linhas(draw, texto, face, largura):
    atual = ""
    for palavra in texto.split():
        tentativa = f"{atual} {palavra}".strip()
        if atual and draw.textlength(tentativa, font=face) > largura:
            yield atual
            atual = palavra
        else:
            atual = tentativa
    if atual:
        yield atual


def cenario(draw, modulo, painel, tema, brilho, roupa, pele):
    draw.rounded_rectangle((416, 25, 613, 333), 92, fill=painel, outline="#a88c6e", width=2)
    draw.ellipse((525, 49, 564, 88), fill=brilho)
    if modulo == 0:
        for x, y in ((442, 123), (525, 114), (566, 132)):
            draw.rectangle((x, y, x + 29, 227), fill=tema)
            for coluna in range(3):
                inicio = x + coluna * 11
                draw.rectangle((inicio, y - 8, inicio + 7, y + 2), fill=tema)
        draw.rectangle((456, 164, 581, 233), fill=tema)
    elif modulo == 1:
        for y in (182, 205, 225):
            draw.arc((435, y - 12, 598, y + 26), 8, 172, fill=brilho, width=2)
        draw.polygon(((530, 102), (530, 167), (580, 167)), fill=brilho)
        draw.polygon(((511, 169), (591, 169), (573, 185), (526, 185)), fill=tema)
    else:
        for x, y, cor in ((437, 156, roupa), (520, 136, brilho), (552, 169, tema)):
            draw.rectangle((x + 5, y + 28, x + 42, 231), fill="#312231")
            draw.polygon(((x - 4, y + 28), (x + 25, y), (x + 51, y + 28)), fill=cor)
            draw.line((x + 5, y + 29, x + 28, y + 4, x + 42, y + 29), fill="#e8bc9a", width=1)

    draw.ellipse((451, 270, 580, 309), fill="#171925")
    draw.polygon(((483, 217), (503, 204), (525, 204), (545, 219), (570, 283), (460, 283)), fill=roupa)
    draw.polygon(((480, 215), (501, 218), (490, 279), (463, 279)), fill=tema)
    draw.rounded_rectangle((497, 160, 532, 207), 14, fill=pele)
    draw.ellipse((491, 148, 538, 186), fill="#231d2a")
    draw.polygon(((491, 179), (507, 168), (535, 174), (535, 183), (491, 183)), fill="#231d2a")
    draw.line((500, 185, 506, 185), fill="#352327", width=2)
    draw.line((521, 185, 527, 185), fill="#352327", width=2)
    draw.arc((506, 190, 522, 200), 12, 157, fill="#6b423b", width=2)
    draw.rectangle((509, 219, 519, 228), fill=brilho)
    draw.line((510, 232, 510, 269), fill=brilho, width=1)


def quadro(modulo, nome_modulo, guia, titulo, codigo, trecho, indice):
    tema, painel, brilho, roupa, pele, _, _ = TEMAS[modulo]
    tela = Image.new("RGB", (640, 360), tema)
    draw = ImageDraw.Draw(tela)
    for x in range(14, 632, 20):
        for y in range(16, 349, 20):
            draw.ellipse((x, y, x + 1, y + 1), fill=painel)
    draw.rounded_rectangle((14, 14, 625, 345), 12, outline=painel, width=1)
    draw.text((32, 30), nome_modulo.upper(), font=fonte("segoeuib.ttf", 14), fill=brilho)
    face = fonte("georgia.ttf", 31)
    y = 67
    for linha in linhas(draw, titulo, face, 355):
        draw.text((32, y), linha, font=face, fill="#fff3dc")
        y += 37
    posicao = max(y + 20, 138)
    draw.rounded_rectangle((31, posicao, 389, 267), 12, fill=painel)
    destaque = fonte("segoeuib.ttf", 21)
    y = posicao + 16
    for linha in linhas(draw, trecho, destaque, 324):
        draw.text((48, y), linha, font=destaque, fill="#fff3dc")
        y += 27
    for passo in range(3):
        x = 32 + passo * 43
        draw.rounded_rectangle((x, 298, x + 35, 304), 3, fill=brilho if passo <= indice else painel)
    draw.text((33, 315), f"{codigo}  |  {guia}", font=fonte("segoeui.ttf", 14), fill=brilho)
    cenario(draw, modulo, painel, tema, brilho, roupa, pele)
    return tela


def preparar(trabalho, *, so_modulos=False, video=None):
    roteiros = json.loads((DADOS / "videos-licoes.json").read_text(encoding="utf-8"))
    plano = []
    for indice, tema in enumerate(TEMAS):
        modulo = json.loads((DADOS / f"aventura-m{indice + 1}.json").read_text(encoding="utf-8"))
        cenas = [(modulo["id"], "A missão da rota")]
        if not so_modulos:
            cenas.extend((fase["id"], fase["titulo"]) for fase in modulo["fases"])
        for codigo, titulo in cenas:
            if video is not None and codigo != video:
                continue
            pasta = trabalho / codigo
            pasta.mkdir(parents=True, exist_ok=True)
            segmentos = []
            for numero, (destaque, fala) in enumerate(roteiros[codigo]):
                imagem = quadro(indice, modulo["nome"], modulo["guia"], titulo, codigo, destaque, numero)
                imagem.save(pasta / f"{numero}.jpg", quality=84, optimize=True)
                segmentos.append({"fala": fala})
            plano.append({
                "id": codigo, "modulo": modulo["id"], "voz": tema[5],
                "ritmo": tema[6], "segmentos": segmentos,
            })
    (trabalho / "plano.json").write_text(json.dumps(plano, ensure_ascii=False), encoding="utf-8")


def tempo_vtt(quadros):
    milissegundos = quadros * 1000 // FPS
    segundos, milissegundos = divmod(milissegundos, 1000)
    minutos, segundos = divmod(segundos, 60)
    return f"00:{minutos:02d}:{segundos:02d}.{milissegundos:03d}"


def montar(trabalho):
    plano = json.loads((trabalho / "plano.json").read_text(encoding="utf-8"))
    for video in plano:
        pasta = trabalho / video["id"]
        audio = bytearray()
        cenas = []
        legendas = ["WEBVTT", ""]
        quadros = 0
        anterior = None
        for indice, segmento in enumerate(video["segmentos"]):
            imagem = (pasta / f"{indice}.jpg").read_bytes()
            with wave.open(str(pasta / f"{indice}.wav"), "rb") as pcm:
                taxa = pcm.getframerate()
                if (pcm.getnchannels(), pcm.getsampwidth(), taxa) != (1, 2, 16000):
                    raise ValueError("A voz deve ser PCM mono de 16 bits, 16 kHz.")
                amostras = pcm.readframes(pcm.getnframes())
            quantidade = math.ceil((len(amostras) / 2 / taxa + 0.23) * FPS)
            inicio, fim = quadros * taxa // FPS, (quadros + quantidade) * taxa // FPS
            audio.extend(amostras.ljust((fim - inicio) * 2, b"\0"))
            transicao = 0
            if anterior is not None:
                base = Image.open(io.BytesIO(anterior)).convert("RGB")
                proxima = Image.open(io.BytesIO(imagem)).convert("RGB")
                for passo in range(1, 5):
                    buffer = io.BytesIO()
                    Image.blend(base, proxima, passo / 5).save(buffer, format="JPEG", quality=82)
                    cenas.append((buffer.getvalue(), 1))
                transicao = 4
            cenas.append((imagem, quantidade - transicao))
            anterior = imagem
            legendas.extend([
                f"{tempo_vtt(quadros)} --> {tempo_vtt(quadros + quantidade)}",
                segmento["fala"],
                "",
            ])
            quadros += quantidade
        (pasta / "legendas.vtt").write_text("\n".join(legendas), encoding="utf-8", newline="\n")
        gravar_avi(pasta / "video.avi", cenas, audio, taxa, FPS)


def publicar(trabalho):
    # Os MP4 finais estão prontos para uso no navegador e não exigem ferramentas de geração.
    DESTINO.mkdir(parents=True, exist_ok=True)
    plano = json.loads((trabalho / "plano.json").read_text(encoding="utf-8"))
    for video in plano:
        codigo = video["id"]
        origem = trabalho / codigo
        mp4 = (origem / "video.mp4").read_bytes()
        if b"avc1" not in mp4 or b"mp4a" not in mp4:
            raise ValueError(f"Faixas de áudio e vídeo ausentes: {codigo}")
        (DESTINO / f"{codigo}.mp4").write_bytes(mp4)
        (DESTINO / f"{codigo}.vtt").write_bytes((origem / "legendas.vtt").read_bytes())
        (DESTINO / f"{codigo}.jpg").write_bytes((origem / "0.jpg").read_bytes())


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
