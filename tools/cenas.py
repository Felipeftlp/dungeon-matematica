"""Anima a arte do reino e mistura a ambiência sob a voz de cada guia."""

import io
import math
import os
import random
import sys
from array import array
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


LARGURA, ALTURA = 640, 360
FONTES = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
CENARIOS = Path(__file__).resolve().parent / "cenarios"
CORES = {"M1": (250, 200, 114), "M2": (171, 236, 225), "M3": (255, 181, 158)}


def fonte(nome, tamanho):
    caminho = FONTES / nome
    if caminho.is_file():
        return ImageFont.truetype(str(caminho), tamanho)
    alternativa = "DejaVuSerif.ttf" if nome == "georgia.ttf" else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(alternativa, tamanho)
    except OSError:
        return ImageFont.load_default(size=tamanho)


def quebrar(draw, texto, face, largura):
    linha = ""
    for palavra in texto.split():
        candidata = f"{linha} {palavra}".strip()
        if linha and draw.textlength(candidata, font=face) > largura:
            yield linha
            linha = palavra
        else:
            linha = candidata
    if linha:
        yield linha


def gradiente():
    imagem = Image.new("RGBA", (LARGURA, ALTURA))
    draw = ImageDraw.Draw(imagem)
    for y in range(245, ALTURA):
        draw.line((0, y, LARGURA, y), fill=(12, 15, 19, int(205 * ((y - 245) / 115) ** 1.3)))
    return imagem


class Cena:
    def __init__(self, modulo, titulo, guia, indice, destaque):
        with Image.open(CENARIOS / modulo / f"{indice}.jpg") as origem:
            self.arte = ImageOps.fit(origem.convert("RGB"), (LARGURA, ALTURA), Image.Resampling.LANCZOS)
        self.cor = CORES[modulo]
        self.indice = indice
        self.titulo = titulo
        self.guia = guia.split(",")[0]
        self.destaque = destaque
        self.serifa = fonte("georgia.ttf", 28)
        self.sans = fonte("segoeuib.ttf", 14)
        self.pista = fonte("segoeuib.ttf", 22)
        self.gradiente = gradiente()
        sorteio = random.Random(indice)
        self.particulas = [
            (sorteio.randrange(640), sorteio.randrange(350), sorteio.uniform(5, 14), sorteio.random())
            for _ in range(26)
        ]

    def quadro(self, progresso, segundos, *, capa=False):
        # Alterna aproximação, deslizamento lateral e afastamento.
        modos = ((1.03, 1.12), (1.095, 1.095), (1.14, 1.025))
        inicio, fim = modos[self.indice]
        zoom = inicio + (fim - inicio) * progresso
        largura, altura = LARGURA / zoom, ALTURA / zoom
        x = (LARGURA - largura) * (0.42 + 0.27 * progresso)
        y = (ALTURA - altura) * (0.37 + 0.16 * progresso)
        imagem = self.arte.transform(
            (LARGURA, ALTURA), Image.Transform.EXTENT, (x, y, x + largura, y + altura), Image.Resampling.BILINEAR,
        ).convert("RGBA")
        imagem.alpha_composite(self.gradiente)
        detalhes = Image.new("RGBA", imagem.size)
        draw = ImageDraw.Draw(detalhes)
        for px, py, velocidade, fase in self.particulas:
            nx = (px + 3 * segundos) % 640
            ny = (py - velocidade * segundos) % 350
            opacidade = round(75 + 65 * math.sin(segundos * 1.8 + fase * math.tau))
            draw.ellipse((nx, ny, nx + 2, ny + 2), fill=(*self.cor, opacidade))

        if capa or (self.indice == 0 and segundos < 3.9):
            if not capa:
                opacidade = min(255, round((3.9 - segundos) * 520))
            else:
                opacidade = 255
            draw.text((28, 316 if capa else 271), self.titulo, font=self.serifa, fill=(255, 245, 224, opacidade),
                      stroke_width=1, stroke_fill=(14, 17, 22, opacidade))
        if not capa:
            largura_guia = draw.textlength(self.guia, font=self.sans) + 29
            draw.rounded_rectangle((24, 21, 24 + largura_guia, 49), radius=5, fill=(13, 20, 25, 218))
            draw.text((38, 27), self.guia, font=self.sans, fill=(*self.cor, 255))
            entrada = max(0, min(1, (progresso - 0.24) * 7))
            if entrada > 0 and (self.indice != 0 or segundos >= 3.6):
                linhas = list(quebrar(draw, self.destaque, self.pista, 360))
                y = 229 - (len(linhas) - 1) * 26 + int((1 - entrada) * 8)
                largura_pista = max(draw.textlength(linha, font=self.pista) for linha in linhas) + 37
                draw.rounded_rectangle((24, y, 24 + largura_pista, y + 42 + (len(linhas) - 1) * 26),
                                       radius=7, fill=(13, 20, 25, int(220 * entrada)),
                                       outline=(*self.cor, int(210 * entrada)))
                for indice, linha in enumerate(linhas):
                    draw.text((42, y + 8 + indice * 26), linha, font=self.pista,
                              fill=(255, 245, 224, int(255 * entrada)))
        imagem.alpha_composite(detalhes)
        return imagem.convert("RGB")


def animar(cena, quadros, fps):
    for indice in range(quadros):
        progresso = indice / max(1, quadros - 1)
        tela = cena.quadro(progresso, indice / fps)
        buffer = io.BytesIO()
        tela.save(buffer, format="JPEG", quality=78)
        yield buffer.getvalue(), 1


def sonorizar(voz, taxa, cortes, modulo):
    pcm = array("h")
    pcm.frombytes(voz)
    if sys.byteorder != "little":
        pcm.byteswap()
    grave, agudo = {"M1": (110, 165), "M2": (98, 147), "M3": (131, 196)}[modulo]
    angular = math.tau / taxa
    limite = len(pcm)
    cortes = [*cortes, limite]
    proximo = 1
    for i, fala in enumerate(pcm):
        if i >= cortes[proximo]:
            proximo += 1
        desde_corte = (i - cortes[proximo - 1]) / taxa
        ambiente = 155 * math.sin(angular * grave * i) + 125 * math.sin(angular * agudo * i)
        ambiente *= 0.68 + 0.32 * math.sin(angular * 0.7 * i)
        if desde_corte < 0.34:
            ambiente += 480 * (1 - desde_corte / 0.34) ** 2 * math.sin(angular * agudo * 4 * i)
        volume = min(1, i / (taxa * 0.18), (limite - i) / (taxa * 0.65))
        pcm[i] = max(-32768, min(32767, round(fala * 0.97 + ambiente * volume)))
    if sys.byteorder != "little":
        pcm.byteswap()
    return pcm.tobytes()
