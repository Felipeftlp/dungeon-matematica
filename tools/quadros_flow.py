"""Desenha os exemplos matemáticos das tomadas narradas."""

from PIL import Image, ImageDraw

from cenas import fonte


TAMANHO = 1280, 720
CORES = {"M1": "#f4c782", "M2": "#9ee4d6", "M3": "#ffa98a"}
EXEMPLOS = {
    "C2": (("Entrega A: 248 peças", "Entrega B: 175 peças"),
           ("8 + 5 = 13 unidades", "13 = 1 dezena + 3 unidades"),
           ("248 + 175 = 423", "Total: 423 peças")),
    "C3": (("Estoque: 320 rebites", "Retirada: 186 rebites"),
           ("320 − 186 = 134", "134 + 186 = 320"), ()),
    "C4": (("6 dobradiças", "4 parafusos por dobradiça"), ("6 × 4 = 24 parafusos",), ()),
    "C5": (("48 chaves", "6 equipes"), ("48 ÷ 6 = 8 chaves por equipe",), ()),
    "C6": (("(2 + 3) × 4",), ("2 + 3 = 5", "5 × 4 = 20 giros"), ()),
    "C7": (("6 faixas iguais", "Metade da vela foi rasgada"), ("3 de 6 faixas = 3/6",), ()),
    "C8": (("1 de 2 partes", "2 de 4 partes"), ("1/2 = 2/4",), ()),
    "C9": (("Barco 1: 3/7 da carga", "Barco 2: 5/7 da carga"), ("3/7 < 5/7",), ()),
    "C10": (("30 caixas", "1/5 da carga vai para a feira"), ("30 ÷ 5 = 6 caixas", "2/5 de 30 = 12 caixas"), ()),
    "C11": (("7 décimos", "7 centésimos"), ("7/10 = 0,7", "7/100 = 0,07"), ()),
    "C12": (("100 espaços", "1 marca por caixa"), ("23 de 100 = 23%",), ()),
    "C13": (("3/5, 0,6 e 60%",), ("3/5 = 0,6 = 60%",), ()),
    "C14": (("50 mantas", "Encomenda: 20%"), ("20% de 50 = 10 mantas", "Cada pilha: 5 mantas"), ()),
    "C15": (("Preço: 80 moedas", "Desconto: 25%"), ("25% de 80 = 20 moedas", "80 − 20 = 60 moedas"), ()),
}


def barras(codigo):
    return {
        "C7": ((3, 6, "Faixas remendadas"),),
        "C8": ((1, 2, "Primeira marca"), (2, 4, "Segunda marca")),
        "C9": ((3, 7, "Barco 1"), (5, 7, "Barco 2")),
        "C10": ((1, 5, "Cinco pilhas de seis"),),
        "C13": ((3, 5, "Cinco partes de 20%"),),
        "C14": ((2, 10, "Dez pilhas de cinco"),),
        "C15": ((1, 4, "Desconto de 1/4"),),
    }.get(codigo, ())


def desenhar_grupos(draw, codigo, cor, rotulo):
    if codigo == "C12":
        for linha in range(10):
            for coluna in range(10):
                x, y = 833 + 22 * coluna, 274 + 22 * linha
                draw.rounded_rectangle((x, y, x + 17, y + 17), 3,
                                       fill=cor if linha * 10 + coluna < 23 else "#4a453e")
    elif codigo in ("C4", "C5"):
        quantidade = 4 if codigo == "C4" else 8
        for grupo in range(6):
            x, y = 758 + (grupo % 3) * 142, 277 + (grupo // 3) * 80
            draw.rounded_rectangle((x, y, x + 125, y + 65), 9, outline=cor, width=2)
            for item in range(quantidade):
                cx, cy = x + 21 + item % 4 * 27, y + 21 + item // 4 * 24
                draw.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=cor)
    elif codigo == "C2":
        for item in range(13):
            x = 765 + item % 7 * 30 + (8 if item >= 10 else 0)
            y = 285 + item // 7 * 31
            draw.ellipse((x, y, x + 17, y + 17), fill=cor if item < 10 else "#e8e2d7")
    else:
        for linha, (marcados, partes, legenda) in enumerate(barras(codigo)):
            top = 275 + linha * 94
            draw.text((760, top), legenda, font=rotulo, fill="#eee5d5")
            largura = 410 / partes
            for indice in range(partes):
                x = 760 + indice * largura
                draw.rounded_rectangle((x, top + 36, x + largura - 3, top + 67), 3,
                                       fill=cor if indice < marcados else "#4a453e")


def desenhar_quadro(video, indice):
    codigo = video["id"]
    quadro = Image.new("RGBA", TAMANHO)
    draw = ImageDraw.Draw(quadro)
    cor = CORES[video["modulo"]]
    destaque = video["segmentos"][indice]["destaque"]
    linhas = EXEMPLOS.get(codigo, ((), (), ()))[indice]
    diagrama = indice == 1 and (codigo in ("C2", "C4", "C5", "C12") or barras(codigo))
    if diagrama and codigo == "C12":
        baixo = 520
    elif diagrama:
        baixo = 295 + (185 if len(barras(codigo)) == 2 else 145)
    else:
        baixo = 177 + 52 * max(1, len(linhas))
    draw.rounded_rectangle((720, 108, 1225, baixo), 20, fill=(24, 21, 18, 241), outline=cor, width=2)
    rotulo = fonte("segoeuib.ttf", 24)
    texto = fonte("segoeuib.ttf", 30)
    desenhar = linhas or (destaque,)
    draw.text((753, 130), video["guia"].split(",", 1)[0], font=rotulo, fill=cor)
    for linha, frase in enumerate(desenhar):
        tamanho = 30
        face = texto
        while draw.textlength(frase, font=face) > 440:
            tamanho -= 1
            face = fonte("segoeuib.ttf", tamanho)
        draw.text((753, 174 + 48 * linha), frase, font=face, fill="#fff7e8")
    if diagrama:
        desenhar_grupos(draw, codigo, cor, rotulo)
    return quadro
