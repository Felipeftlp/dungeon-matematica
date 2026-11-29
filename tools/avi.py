"""Intermediário AVI MJPEG/PCM para codificação MP4 pelo Windows."""

import struct


def _pacote(tipo, dados):
    return tipo + struct.pack("<I", len(dados)) + dados + (b"\0" if len(dados) % 2 else b"")


def _lista(tipo, dados):
    return _pacote(b"LIST", tipo + dados)


def _faixa(tipo, codec, escala, taxa, duracao, buffer, amostra, largura=0, altura=0):
    return _pacote(b"strh", struct.pack(
        "<4s4sIHH8I4h", tipo, codec, 0, 0, 0, 0, escala, taxa, 0, duracao,
        buffer, 0xFFFFFFFF, amostra, 0, 0, largura, altura,
    ))


def gravar_avi(destino, cenas, pcm, taxa_audio, fps, largura=640, altura=360):
    """Cada entrada de cenas é um par de imagem JPEG e quantidade de quadros."""
    quadros = sum(quantidade for _, quantidade in cenas)
    max_jpeg = max(len(jpeg) for jpeg, _ in cenas)
    taxa_bytes = taxa_audio * 2
    pcm = pcm.ljust((quadros * taxa_audio // fps) * 2, b"\0")
    dados = bytearray()
    indices = bytearray()

    def incluir(tipo, conteudo):
        indices.extend(struct.pack("<4sIII", tipo, 16, len(dados) + 4, len(conteudo)))
        dados.extend(_pacote(tipo, conteudo))

    quadro = 0
    for jpeg, quantidade in cenas:
        for _ in range(quantidade):
            incluir(b"00dc", jpeg)
            amostra = (quadro * taxa_audio // fps) * 2
            quadro += 1
            proxima = (quadro * taxa_audio // fps) * 2
            incluir(b"01wb", pcm[amostra:proxima])

    avi = _pacote(b"avih", struct.pack(
        "<14I", round(1_000_000 / fps), max_jpeg * fps + taxa_bytes, 0, 16,
        quadros, 0, 2, max_jpeg, largura, altura, 0, 0, 0, 0,
    ))
    video = _faixa(b"vids", b"MJPG", 1, fps, quadros, max_jpeg, 0, largura, altura)
    video += _pacote(b"strf", struct.pack(
        "<IiiHH4sIiiII", 40, largura, altura, 1, 24, b"MJPG", max_jpeg, 0, 0, 0, 0,
    ))
    audio = _faixa(b"auds", b"\0" * 4, 2, taxa_bytes, len(pcm) // 2, taxa_bytes // fps + 2, 2)
    audio += _pacote(b"strf", struct.pack("<HHIIHH", 1, 1, taxa_audio, taxa_bytes, 2, 16))
    cabecalho = _lista(b"hdrl", avi + _lista(b"strl", video) + _lista(b"strl", audio))
    destino.write_bytes(_pacote(b"RIFF", b"AVI " + cabecalho + _lista(b"movi", dados) + _pacote(b"idx1", indices)))
