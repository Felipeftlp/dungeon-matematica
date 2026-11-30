"""Interface local para jogar e corrigir resoluções com um aplicador."""

import json
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

from dungeon_matematica.avaliacao import (
    AvaliadorLocal,
    EstadoLeitura,
    EvidenciaProcedimento,
    ParecerProcedimento,
    ReferenciaAvaliacao,
    RegistroManuscrito,
)
from dungeon_matematica.banco import BancoQuestoes
from dungeon_matematica.catalogo import CHEFOES, CONCEITOS, MODULOS
from dungeon_matematica.combate import RegrasCombate
from dungeon_matematica.persistencia import RepositorioSQLite

if TYPE_CHECKING:
    from dungeon_matematica.aventura import Expedicao


ARQUIVOS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/estilo.css": ("estilo.css", "text/css"),
}


def _texto(dados: dict, campo: str) -> str:
    valor = dados.get(campo)
    if not isinstance(valor, str) or not valor.strip() or len(valor) > 100:
        raise ValueError(f"Informe um valor válido para {campo}.")
    return valor


class InterfaceDungeon:
    def __init__(self, caminho: Path, aluno: str) -> None:
        self.aluno = _texto({"aluno": aluno}, "aluno")
        self.banco = BancoQuestoes.carregar()
        self.repo = RepositorioSQLite(caminho, self.banco)
        self.avaliador = AvaliadorLocal()
        self.regras = RegrasCombate()

    def estado(self) -> dict:
        estado = self.repo.estado(self.aluno, incluir_feedback=True)
        return {
            "aluno": self.aluno,
            "modulos": [
                {
                    "nome": modulo.nome,
                    "encontros": [
                        {"id": codigo, "nome": CONCEITOS[codigo].nome}
                        for codigo in modulo.conceitos
                    ] + [{"id": chefao, "nome": "Chefão do módulo"}],
                }
                for chefao, modulo in CHEFOES.items()
            ],
            "limites": {
                "fase": {"jogador": self.regras.hp_fase, "monstro": 4 * self.regras.dano_monstro},
                "chefao": {"jogador": self.regras.hp_chefao, "monstro": 7 * self.regras.dano_monstro},
            },
            **{
                chave: estado[chave]
                for chave in ("tentativa", "disponiveis", "concluidos", "dominados", "pontuacoes", "feedback")
            },
        }

    def iniciar(self, dados: dict) -> dict:
        self.repo.executar(
            self.aluno,
            {"tipo": "iniciar", "id": _texto(dados, "id"), "encontro_id": _texto(dados, "encontro")},
        )
        return self.estado()

    def correcao(self, dados: dict) -> dict:
        tentativa = self.repo.estado(self.aluno)["tentativa"]
        if (
            not tentativa or not tentativa["questao"]
            or tentativa["id"] != _texto(dados, "tentativa")
            or tentativa["questao"]["id"] != _texto(dados, "questao")
        ):
            raise ValueError("Esta questão mudou. Atualize a tela antes de corrigir.")
        questao = self.banco.obter(tentativa["questao"]["id"])
        return {
            "resposta": questao.resposta,
            "procedimento": questao.rubrica["criterio_procedimento"],
        }

    def reforco(self, dados: dict) -> dict:
        codigo = _texto(dados, "conceito")
        estado = self.repo.estado(self.aluno, incluir_feedback=True)
        feedback = estado["feedback"]
        if not feedback or not any(item["conceito_id"] == codigo for item in feedback["revisar"]):
            raise ValueError("Escolha um dos conteúdos sugeridos pelo tutor.")
        ultima_questao = estado["historico"][-1]["questao_id"]
        questao = next(q for q in self.banco.por_conceito(codigo) if q.id != ultima_questao)
        return {"enunciado": questao.enunciado, "resolucao": questao.resolucao_explicada}

    def responder(self, dados: dict) -> dict:
        questao_id = _texto(dados, "questao")
        try:
            questao = self.banco.obter(questao_id)
        except KeyError as erro:
            raise ValueError("Questão desconhecida.") from erro
        referencia = ReferenciaAvaliacao(
            questao.id, questao.resposta, questao.rubrica["criterio_procedimento"],
        )
        veredito = _texto(dados, "veredito")
        if veredito == "reenvio":
            avaliacao = self.avaliador.avaliar(
                referencia, RegistroManuscrito(questao.id, leitura=EstadoLeitura.ILEGIVEL),
            )
        else:
            evidencias = {
                "completo": EvidenciaProcedimento.SUFICIENTE,
                "parcial": EvidenciaProcedimento.RELEVANTE,
                "incorreto": EvidenciaProcedimento.INSUFICIENTE,
            }
            if veredito not in evidencias:
                raise ValueError("Selecione uma opção de correção.")
            correto = veredito == "completo"
            if veredito == "parcial":
                correto = dados.get("resultado_correto")
                if type(correto) is not bool:
                    raise ValueError("Indique se a resposta final está correta.")
            avaliacao = self.avaliador.avaliar(
                referencia,
                RegistroManuscrito(questao.id),
                ParecerProcedimento(evidencias[veredito], resultado_correto=correto),
            )
        self.repo.executar(
            self.aluno,
            {
                "tipo": "responder", "id": _texto(dados, "id"),
                "tentativa_id": _texto(dados, "tentativa"), "questao_id": questao.id,
                "avaliacao": avaliacao.para_dict(),
            },
        )
        return self.estado()


def _manipulador_http(pasta: str, consultas: dict, comandos: dict) -> type[BaseHTTPRequestHandler]:
    assets = files("dungeon_matematica").joinpath(pasta)
    midia = {}
    arquivos = ARQUIVOS.copy()
    if pasta == "expedicao":
        arquivos["/questoes.js"] = ("questoes.js", "text/javascript")
        codigos = (*CONCEITOS, *(f"M{numero}" for numero in range(1, len(MODULOS) + 1)))
        midia = {
            f"/midia/{codigo}.{extensao}": (f"{codigo}.{extensao}", tipo)
            for codigo in codigos
            for extensao, tipo in (("mp4", "video/mp4"), ("jpg", "image/jpeg"), ("vtt", "text/vtt"))
        }
        midia["/midia/mapa-do-reino.jpg"] = ("mapa-do-reino.jpg", "image/jpeg")

    class Handler(BaseHTTPRequestHandler):
        def _enviar(self, status: HTTPStatus, corpo: bytes, tipo: str, **cabecalhos: str) -> None:
            self.send_response(status)
            textual = tipo.startswith("text/") or tipo == "application/json"
            self.send_header("Content-Type", f"{tipo}; charset=utf-8" if textual else tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "private, max-age=3600" if tipo in ("video/mp4", "image/jpeg", "text/vtt") else "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'",
            )
            self.send_header("X-Content-Type-Options", "nosniff")
            for nome, valor in cabecalhos.items():
                self.send_header(nome, valor)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(corpo)

        def _midia(self, rota: str) -> None:
            nome, tipo = midia[rota]
            dados = assets.joinpath("midia", nome).read_bytes()
            intervalo = self.headers.get("Range")
            if tipo != "video/mp4":
                self._enviar(HTTPStatus.OK, dados, tipo)
                return
            extras = {"Accept-Ranges": "bytes"}
            if not intervalo:
                self._enviar(HTTPStatus.OK, dados, tipo, **extras)
                return
            partes = re.fullmatch(r"bytes=(\d{0,10})-(\d{0,10})", intervalo)
            total = len(dados)
            if partes and any(partes.groups()):
                a, b = partes.groups()
                inicio = int(a) if a else max(0, total - int(b))
                fim = min(int(b), total - 1) if a and b else total - 1
                if 0 <= inicio <= fim < total:
                    extras["Content-Range"] = f"bytes {inicio}-{fim}/{total}"
                    self._enviar(HTTPStatus.PARTIAL_CONTENT, dados[inicio:fim + 1], tipo, **extras)
                    return
            extras["Content-Range"] = f"bytes */{total}"
            self._enviar(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, b"", tipo, **extras)

        def _json(self, dados: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
            self._enviar(status, json.dumps(dados, ensure_ascii=False).encode(), "application/json")

        def _local(self) -> bool:
            hosts = {f"{host}:{self.server.server_port}" for host in ("localhost", "127.0.0.1")}
            if self.server.server_port == 80:
                hosts.update(("localhost", "127.0.0.1"))
            host = self.headers.get("Host")
            if host not in hosts or self.headers.get("Origin") not in (None, f"http://{host}"):
                self._json({"erro": "Abra a interface pelo endereço local exibido no terminal."}, HTTPStatus.FORBIDDEN)
                return False
            return True

        def do_GET(self) -> None:
            if not self._local():
                return
            rota = urlsplit(self.path)
            if rota.path in midia:
                self._midia(rota.path)
                return
            if rota.path in arquivos:
                nome, tipo = arquivos[rota.path]
                self._enviar(HTTPStatus.OK, assets.joinpath(nome).read_bytes(), tipo)
                return
            try:
                acao = consultas.get(rota.path)
                if acao:
                    consulta = {chave: valores[0] for chave, valores in parse_qs(rota.query).items()}
                    self._json(acao(consulta))
                else:
                    self._json({"erro": "Página não encontrada."}, HTTPStatus.NOT_FOUND)
            except ValueError as erro:
                self._json({"erro": str(erro)}, HTTPStatus.BAD_REQUEST)

        do_HEAD = do_GET

        def do_POST(self) -> None:
            if not self._local():
                return
            acao = comandos.get(self.path)
            if acao is None:
                self._json({"erro": "Página não encontrada."}, HTTPStatus.NOT_FOUND)
                return
            try:
                tamanho = int(self.headers.get("Content-Length", "0"))
                if not 0 < tamanho <= 8192 or self.headers.get_content_type() != "application/json":
                    raise ValueError("Envie apenas os dados da avaliação.")
                dados = json.loads(self.rfile.read(tamanho))
                if not isinstance(dados, dict):
                    raise ValueError("Dados da sessão inválidos.")
                self._json(acao(dados))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._json({"erro": "Dados da sessão inválidos."}, HTTPStatus.BAD_REQUEST)
            except ValueError as erro:
                self._json({"erro": str(erro)}, HTTPStatus.BAD_REQUEST)

    return Handler


def manipulador(app: InterfaceDungeon) -> type[BaseHTTPRequestHandler]:
    return _manipulador_http(
        "interface",
        {"/api/estado": lambda _: app.estado(), "/api/correcao": app.correcao, "/api/reforco": app.reforco},
        {"/api/iniciar": app.iniciar, "/api/responder": app.responder},
    )


def manipulador_expedicao(app: "Expedicao") -> type[BaseHTTPRequestHandler]:
    return _manipulador_http(
        "expedicao", {"/api/estado": lambda _: app.estado(), "/api/correcao": app.referencia_anexo},
        {"/api/acao": app.agir},
    )


def criar_servidor(caminho: Path, aluno: str, porta: int) -> ThreadingHTTPServer:
    app = InterfaceDungeon(caminho, aluno)
    return ThreadingHTTPServer(("127.0.0.1", porta), manipulador(app))


def servir(caminho: Path, aluno: str, porta: int, *, modo: str = "manuscrito") -> None:
    if modo == "aventura":
        from dungeon_matematica.aventura import Expedicao

        handler = manipulador_expedicao(Expedicao(caminho, aluno))
        servidor = ThreadingHTTPServer(("127.0.0.1", porta), handler)
    else:
        servidor = criar_servidor(caminho, aluno, porta)
    with servidor:
        print(f"Abra http://127.0.0.1:{servidor.server_port} no navegador. Use Ctrl+C para sair.", flush=True)
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            pass
