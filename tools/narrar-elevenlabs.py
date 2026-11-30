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
from urllib.parse import urlencode
from urllib.request import Request, urlopen


FORMATO = "pcm_16000"
MODELO_PADRAO = "eleven_multilingual_v2"
GUIAS = {"M1": "mira", "M2": "nilo", "M3": "lia"}
VOZES_PADRAO = {
    "M1": "OZ0L6eISlOejga3XjDFt",  # Talia
    "M2": "6WwXjDDEMyNmFG95zycZ",  # Eldrin
    "M3": "QtY3JBOUKEB5xzrRfOKc",  # Maisie
}
CODIGO_VIDEO = re.compile(r"(?:C(?:[1-9]|1[0-5])|M[1-3])")
ID_VOZ = re.compile(r"[a-zA-Z0-9_-]{1,128}")
RAIZ = Path(__file__).resolve().parents[1]
API = "https://api.elevenlabs.io"
MOTIVOS = {
    "paid_plan_required": "O plano da conta não inclui o recurso solicitado.",
    "insufficient_credits": "Confira o saldo de créditos da conta e o limite da chave.",
    "quota_exceeded": "Confira o saldo de créditos da conta e o limite da chave.",
    "missing_permissions": "A chave não tem a permissão necessária para esta operação.",
    "invalid_api_key": "Confira a chave da ElevenLabs no .env.",
    "voice_not_found": "Confira se a voz está disponível na conta ElevenLabs.",
    "invalid_voice_id": "Confira o ID da voz na conta ElevenLabs.",
}


class ErroElevenLabs(ValueError):
    def __init__(self, http, resposta):
        detalhes = resposta.get("detail", resposta.get("error", resposta)) if isinstance(resposta, dict) else {}
        detalhes = detalhes if isinstance(detalhes, dict) else {}
        motivo = next((detalhes[k] for k in ("status", "code") if isinstance(detalhes.get(k), str)
                       and detalhes[k] in MOTIVOS), None)
        self.http = http
        self.motivo = motivo
        self.voz_restrita = http == 402 and self.motivo == "paid_plan_required" and (
            detalhes.get("param") in ("voice", "voice_id")
            or "library voices" in str(detalhes.get("message", "")).lower()
        )
        codigo = f" ({self.motivo})" if self.motivo else ""
        explicacao = "Confira as permissões da chave e da conta."
        if self.voz_restrita:
            explicacao = "O plano da conta não permite esta voz pela API."
        elif self.motivo:
            explicacao = MOTIVOS[self.motivo]
        elif http == 402:
            explicacao = "Confira o saldo de créditos e se o plano permite a voz pela API."
        super().__init__(f"ElevenLabs retornou HTTP {http}{codigo}. {explicacao}")


def ler_chave(caminho=RAIZ / ".env"):
    chave = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if chave:
        return chave
    if caminho.is_file():
        for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
            nome, _, valor = linha.strip().partition("=")
            if nome.strip() == "ELEVENLABS_API_KEY":
                return valor.strip().strip("\"'")
    return ""


def requisitar(chave, requisicao):
    requisicao.add_unredirected_header("xi-api-key", chave)
    try:
        with urlopen(requisicao, timeout=60) as resposta:
            return resposta.headers.get_content_type(), resposta.read()
    except HTTPError as erro:
        with erro:
            try:
                resposta = json.loads(erro.read(8192))
            except (UnicodeError, ValueError):
                resposta = None
        raise ErroElevenLabs(erro.code, resposta) from None
    except (URLError, TimeoutError):
        raise ValueError("A conexão com a ElevenLabs falhou. Confira a rede e tente novamente.") from None


def solicitar_pcm(chave, voz, corpo):
    requisicao = Request(
        f"{API}/v1/text-to-speech/{voz}?output_format={FORMATO}",
        data=corpo,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    tipo, audio = requisitar(chave, requisicao)
    if tipo.startswith("text/") or tipo == "application/json":
        raise ValueError("A ElevenLabs retornou texto no lugar do áudio.")
    return audio


def listar_vozes_da_conta(chave):
    vozes = {}
    for categoria in ("non-community", "default"):
        consulta = urlencode({"voice_type": categoria, "page_size": 100, "include_total_count": "false"})
        _, resposta = requisitar(chave, Request(f"{API}/v2/voices?{consulta}"))
        try:
            registros = json.loads(resposta)["voices"]
        except (UnicodeError, ValueError, KeyError, TypeError):
            raise ValueError("A ElevenLabs retornou uma lista de vozes inválida.") from None
        if not isinstance(registros, list):
            raise ValueError("A ElevenLabs retornou uma lista de vozes inválida.")
        for voz in registros:
            id_voz = voz.get("voice_id") if isinstance(voz, dict) else None
            if isinstance(id_voz, str) and ID_VOZ.fullmatch(id_voz):
                perfil = voz.get("labels")
                vozes[id_voz] = perfil if isinstance(perfil, dict) else {}
    return vozes


def escolher_voz(vozes, modulo, atual, usadas):
    genero = "male" if modulo == "M2" else "female"
    candidatas = [(codigo, perfil) for codigo, perfil in vozes.items() if codigo != atual]
    if not candidatas:
        return None
    return max(candidatas, key=lambda voz: (
        voz[1].get("language") in ("pt", "pt-BR", "pt-br"),
        voz[1].get("gender") == genero,
        voz[0] not in usadas,
    ))[0]


def gravar(destino, dados):
    with tempfile.NamedTemporaryFile(dir=destino.parent, delete=False) as arquivo:
        temporario = Path(arquivo.name)
    try:
        temporario.write_bytes(dados)
        temporario.replace(destino)
    finally:
        temporario.unlink(missing_ok=True)


def narrar(trabalho, chave, vozes, modelo, substituiveis=()):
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
    vozes = vozes.copy()
    catalogo = None
    confirmadas = set()
    for video in plano:
        codigo = video["id"]
        modulo = video["modulo"]
        for indice, trecho in enumerate(video["segmentos"]):
            dados = {"text": trecho["fala"], "model_id": modelo}
            if modelo == MODELO_PADRAO:
                dados["voice_settings"] = {"stability": 0.4, "similarity_boost": 0.75, "style": 0.32}
            corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
            try:
                voz = vozes[modulo]
                try:
                    pcm, em_cache = obter_pcm(cache, chave, voz, corpo)
                except ErroElevenLabs as erro:
                    guia = GUIAS[modulo]
                    if not erro.voz_restrita or modulo not in substituiveis or modulo in confirmadas:
                        raise
                    instrucoes = f"Use uma voz própria de Minhas vozes com --{guia} ID_DA_VOZ."
                    if catalogo is None:
                        try:
                            catalogo = listar_vozes_da_conta(chave)
                        except ValueError:
                            raise ValueError(f"{erro} A lista de vozes da conta não pôde ser consultada. {instrucoes}") from None
                    alternativa = escolher_voz(catalogo, modulo, voz, vozes.values())
                    if alternativa is None:
                        raise ValueError(f"{erro} Nenhuma voz da própria conta está disponível. {instrucoes}") from None
                    try:
                        pcm, em_cache = obter_pcm(cache, chave, alternativa, corpo)
                    except ErroElevenLabs as erro_alternativa:
                        if erro_alternativa.voz_restrita:
                            raise ValueError(f"{erro_alternativa} {instrucoes}") from None
                        raise
                    vozes[modulo] = alternativa
                    print(f"{guia.capitalize()}: usando uma voz disponível na conta.")
            except ValueError as erro:
                raise ValueError(f"{codigo}, fala {indice + 1}: {erro}") from None
            confirmadas.add(modulo)

            dados_wav = BytesIO()
            with wave.open(dados_wav, "wb") as wav:
                wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                wav.writeframes(pcm)
            gravar(trabalho / codigo / f"{indice}.wav", dados_wav.getvalue())
            print(f"{codigo}, fala {indice + 1}: {'reutilizada' if em_cache else 'gerada'}")


def obter_pcm(cache, chave, voz, corpo):
    resumo = hashlib.sha256(f"{voz}/{FORMATO}/".encode() + corpo).hexdigest()
    arquivo_pcm = cache / (resumo + ".pcm")
    em_cache = arquivo_pcm.is_file()
    pcm = arquivo_pcm.read_bytes() if em_cache else solicitar_pcm(chave, voz, corpo)
    if not pcm or len(pcm) % 2 or pcm.startswith(b"RIFF"):
        raise ValueError("A resposta não é PCM bruto de 16 bits.")
    if not em_cache:
        gravar(arquivo_pcm, pcm)
    return pcm, em_cache


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trabalho", type=Path, help="Pasta criada pela etapa preparar")
    for guia in GUIAS.values():
        parser.add_argument(f"--{guia}", help=f"Substitui a voz de {guia.capitalize()} na ElevenLabs")
    parser.add_argument("--modelo", default=MODELO_PADRAO)
    args = parser.parse_args()
    chave = ler_chave()
    if not chave:
        parser.error("Preencha ELEVENLABS_API_KEY no .env da raiz.")
    vozes = {modulo: getattr(args, guia) or VOZES_PADRAO[modulo] for modulo, guia in GUIAS.items()}
    substituiveis = {modulo for modulo, guia in GUIAS.items() if not getattr(args, guia)}
    try:
        narrar(args.trabalho, chave, vozes, args.modelo, substituiveis)
    except (OSError, ValueError) as erro:
        parser.exit(1, f"{erro}\n")


if __name__ == "__main__":
    main()
