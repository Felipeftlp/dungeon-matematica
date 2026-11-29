"""Persistência SQLite local do estado de cada estudante."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from dungeon_matematica.banco import BancoQuestoes
from dungeon_matematica.combate import SessaoDungeon

VERSAO_ESQUEMA = 1
VERSAO_REGRAS = SessaoDungeon.VERSAO_REGRAS


def _identificador(valor: object, campo: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"Informe um identificador válido em {campo}.")
    return valor


def _json_canonico(conteudo: dict) -> str:
    return json.dumps(conteudo, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


class RepositorioSQLite:
    def __init__(self, caminho: str | Path, banco: BancoQuestoes) -> None:
        if str(caminho) in ("", ":memory:"):
            raise ValueError("Informe um caminho para o arquivo SQLite.")
        self._caminho = Path(caminho).resolve()
        self._banco = banco
        with self._transacao(escrita=True) as conexao:
            self._preparar_esquema(conexao)

    @contextmanager
    def _transacao(self, *, escrita: bool = False) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self._caminho, timeout=10)) as conexao, conexao:
            conexao.execute("BEGIN IMMEDIATE" if escrita else "BEGIN")
            yield conexao

    def _preparar_esquema(self, conexao: sqlite3.Connection) -> None:
        versao = conexao.execute("PRAGMA user_version").fetchone()[0]
        if versao == 0:
            tabela = conexao.execute(
                "SELECT 1 FROM sqlite_schema WHERE type = 'table' LIMIT 1"
            ).fetchone()
            if tabela is not None:
                raise ValueError("O arquivo SQLite contém um esquema sem versão da dungeon.")
            conexao.execute(
                """CREATE TABLE configuracao (
                    versao_regras INTEGER NOT NULL,
                    assinatura_banco TEXT NOT NULL
                )"""
            )
            conexao.execute(
                """CREATE TABLE comandos (
                    ordem INTEGER PRIMARY KEY,
                    aluno_id TEXT NOT NULL,
                    comando_id TEXT NOT NULL,
                    comando_json TEXT NOT NULL,
                    recibo_json TEXT NOT NULL,
                    registrado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (aluno_id, comando_id)
                )"""
            )
            conexao.execute("CREATE INDEX comandos_por_aluno ON comandos (aluno_id, ordem)")
            conexao.execute(
                """CREATE TABLE aprendizado_aliado (
                    aluno_id TEXT NOT NULL,
                    aliado_id TEXT NOT NULL,
                    pontos INTEGER NOT NULL CHECK (pontos BETWEEN 0 AND 100),
                    PRIMARY KEY (aluno_id, aliado_id)
                )"""
            )
            conexao.execute(
                "INSERT INTO configuracao VALUES (?, ?)",
                (VERSAO_REGRAS, self._banco.assinatura),
            )
            conexao.execute(f"PRAGMA user_version = {VERSAO_ESQUEMA}")
        elif versao != VERSAO_ESQUEMA:
            raise ValueError(f"Versão incompatível do esquema SQLite: {versao}.")

        configuracao = conexao.execute(
            "SELECT versao_regras, assinatura_banco FROM configuracao"
        ).fetchone()
        if configuracao != (VERSAO_REGRAS, self._banco.assinatura):
            raise ValueError("O histórico foi gravado com outra versão das regras ou do banco de questões.")

    def _carregar_sessao(self, conexao: sqlite3.Connection, aluno_id: str) -> SessaoDungeon:
        sessao = SessaoDungeon(self._banco)
        comandos = conexao.execute(
            "SELECT comando_json FROM comandos WHERE aluno_id = ? ORDER BY ordem",
            (aluno_id,),
        )
        for (comando_json,) in comandos:
            sessao.executar(json.loads(comando_json))
        return sessao

    def executar(self, aluno_id: str, comando: dict) -> dict:
        aluno_id = _identificador(aluno_id, "aluno_id")
        if not isinstance(comando, dict):
            raise ValueError("O comando deve ser um objeto JSON.")
        comando_json = _json_canonico(comando)
        comando = json.loads(comando_json)
        comando_id = _identificador(comando.get("id"), "id do comando")

        with self._transacao(escrita=True) as conexao:
            anterior = conexao.execute(
                "SELECT comando_json, recibo_json FROM comandos WHERE aluno_id = ? AND comando_id = ?",
                (aluno_id, comando_id),
            ).fetchone()
            if anterior is not None:
                if anterior[0] != comando_json:
                    raise ValueError("O ID do comando já foi usado com outro conteúdo.")
                return json.loads(anterior[1])

            sessao = self._carregar_sessao(conexao, aluno_id)
            recibo_json = _json_canonico(sessao.executar(comando))
            conexao.execute(
                """INSERT INTO comandos (aluno_id, comando_id, comando_json, recibo_json)
                   VALUES (?, ?, ?, ?)""",
                (aluno_id, comando_id, comando_json, recibo_json),
            )
            return json.loads(recibo_json)

    def estado(self, aluno_id: str, *, incluir_feedback: bool = False) -> dict:
        aluno_id = _identificador(aluno_id, "aluno_id")
        with self._transacao() as conexao:
            sessao = self._carregar_sessao(conexao, aluno_id)
            aliados = dict(conexao.execute(
                "SELECT aliado_id, pontos FROM aprendizado_aliado WHERE aluno_id = ? ORDER BY aliado_id",
                (aluno_id,),
            ))
            estado = {**sessao.estado(), "aprendizado_aliado": aliados}
            if incluir_feedback:
                ultimo = conexao.execute(
                    "SELECT recibo_json FROM comandos WHERE aluno_id = ? ORDER BY ordem DESC LIMIT 1",
                    (aluno_id,),
                ).fetchone()
                estado["feedback"] = json.loads(ultimo[0]).get("feedback") if ultimo else None
            return estado

    def registrar_aprendizado_aliado(self, aluno_id: str, aliado_id: str, pontos: int) -> None:
        aluno_id = _identificador(aluno_id, "aluno_id")
        aliado_id = _identificador(aliado_id, "aliado_id")
        if type(pontos) is not int or not 0 <= pontos <= 100:
            raise ValueError("A pontuação de aprendizado do aliado deve ser um inteiro de 0 a 100.")
        with self._transacao(escrita=True) as conexao:
            conexao.execute(
                """INSERT INTO aprendizado_aliado VALUES (?, ?, ?)
                   ON CONFLICT (aluno_id, aliado_id) DO UPDATE SET pontos = excluded.pontos""",
                (aluno_id, aliado_id, pontos),
            )
