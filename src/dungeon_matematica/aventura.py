"""Campanha guiada com lições, prática e avaliação de cinco questões."""

import json
import sqlite3
from contextlib import closing
from importlib.resources import files
from pathlib import Path

from dungeon_matematica.catalogo import CONCEITOS, MODULOS
from dungeon_matematica.progressao import Desempenho, fase_aprovada


TOTAL_QUESTOES = 5


def _publicar_video(codigo: str, roteiro: list) -> dict:
    return {
        "url": f"/midia/{codigo}.mp4",
        "capa": f"/midia/{codigo}.jpg",
        "legendas": f"/midia/{codigo}.vtt",
        "transcricao": [fala for _, fala in roteiro],
    }


def _pergunta(registro: dict, quantidade_opcoes: int, *, pratica: bool = False) -> None:
    campos = ["pergunta", "explicacao"]
    if pratica:
        campos.append("dica")
    opcoes = registro["opcoes"]
    correta = registro["correta"]
    if (
        not all(isinstance(registro.get(chave), str) and registro[chave].strip() for chave in campos)
        or not isinstance(opcoes, list) or len(opcoes) != quantidade_opcoes
        or not all(isinstance(opcao, str) and opcao.strip() for opcao in opcoes)
        or len(set(opcoes)) != quantidade_opcoes
        or type(correta) is not int or not 0 <= correta < quantidade_opcoes
    ):
        raise ValueError("Pergunta ou opções inválidas na aventura.")


def carregar_modulos() -> tuple[dict, ...]:
    recursos = files("dungeon_matematica").joinpath("dados")
    ambientacoes = []
    for indice, modulo in enumerate(MODULOS, 1):
        dados = json.loads(recursos.joinpath(f"aventura-m{indice}.json").read_text(encoding="utf-8"))
        if dados["id"] != f"M{indice}" or tuple(f["id"] for f in dados["fases"]) != modulo.conceitos:
            raise ValueError(f"As fases da aventura devem seguir o catálogo do módulo {indice}.")
        for fase in dados["fases"]:
            if (
                len(fase["passos"]) not in (2, 3)
                or len(fase["questoes"]) != TOTAL_QUESTOES
                or len({q["pergunta"] for q in fase["questoes"]}) != TOTAL_QUESTOES
            ):
                raise ValueError(f"Lição ou avaliação incompleta em {fase['id']}.")
            _pergunta(fase["pratica"], 3, pratica=True)
            for questao in fase["questoes"]:
                _pergunta(questao, 4)
        ambientacoes.append(dados)
    return tuple(ambientacoes)


def _nova_tentativa(numero: int = 1) -> dict:
    return {
        "tentativa": numero, "etapa": "licao", "pratica_ok": False,
        "acertos": 0, "respondidas": 0, "feedback": None,
    }


def _selecao(dados: dict, pergunta: dict) -> int:
    opcao = dados.get("opcao")
    if type(opcao) is not int or not 0 <= opcao < len(pergunta["opcoes"]):
        raise ValueError("Escolha uma das opções da pergunta.")
    return opcao


def _mostrar_pergunta(pergunta: dict, *, pratica: bool = False) -> dict:
    publica = {"pergunta": pergunta["pergunta"], "opcoes": pergunta["opcoes"]}
    if pratica:
        publica["dica"] = pergunta["dica"]
    return publica


class Expedicao:
    def __init__(self, caminho: Path, aluno: str) -> None:
        if not aluno.strip() or len(aluno) > 100:
            raise ValueError("Informe um pseudônimo de até 100 caracteres.")
        if str(caminho) == ":memory:":
            raise ValueError("Informe um arquivo SQLite para guardar a expedição.")
        self.aluno = aluno
        self.caminho = Path(caminho)
        self.modulos = carregar_modulos()
        caminho_roteiros = files("dungeon_matematica").joinpath("dados", "videos-licoes.json")
        self.roteiros = json.loads(caminho_roteiros.read_text(encoding="utf-8"))
        self.fases = {
            fase["id"]: (modulo, fase)
            for modulo in self.modulos
            for fase in modulo["fases"]
        }
        self.ordem = tuple(self.fases)
        if set(self.roteiros) != set(self.ordem).union(modulo["id"] for modulo in self.modulos):
            raise ValueError("O roteiro dos vídeos deve cobrir todos os módulos e fases da aventura.")
        with closing(sqlite3.connect(self.caminho)) as conexao, conexao:
            conexao.execute(
                """CREATE TABLE IF NOT EXISTS expedicoes (
                    aluno TEXT PRIMARY KEY, jornada TEXT NOT NULL
                )"""
            )

    def _ler(self, conexao: sqlite3.Connection) -> dict:
        registro = conexao.execute("SELECT jornada FROM expedicoes WHERE aluno = ?", (self.aluno,)).fetchone()
        if registro:
            return json.loads(registro[0])
        return {"ativa": self.ordem[0], "concluidas": [], "progresso": {}}

    def _liberadas(self, jornada: dict) -> tuple[str, ...]:
        concluidas = set(jornada["concluidas"])
        liberadas = []
        for modulo in self.modulos:
            anterior = None
            for fase in modulo["fases"]:
                codigo = fase["id"]
                if anterior is None or anterior in concluidas or codigo in concluidas:
                    liberadas.append(codigo)
                anterior = codigo
        return tuple(liberadas)

    def estado(self) -> dict:
        with closing(sqlite3.connect(self.caminho)) as conexao:
            return self._publicar(self._ler(conexao))

    def agir(self, dados: dict) -> dict:
        with closing(sqlite3.connect(self.caminho, timeout=10)) as conexao, conexao:
            conexao.execute("BEGIN IMMEDIATE")
            jornada = self._ler(conexao)
            self._aplicar(jornada, dados)
            conexao.execute(
                """INSERT INTO expedicoes (aluno, jornada) VALUES (?, ?)
                   ON CONFLICT(aluno) DO UPDATE SET jornada = excluded.jornada""",
                (self.aluno, json.dumps(jornada, ensure_ascii=False)),
            )
            return self._publicar(jornada)

    def _aplicar(self, jornada: dict, dados: dict) -> None:
        codigo = dados.get("fase")
        if codigo not in self._liberadas(jornada):
            raise ValueError("Conclua a fase anterior para liberar este caminho.")
        acao = dados.get("acao")
        if acao == "escolher":
            jornada["ativa"] = codigo
            return
        if codigo != jornada["ativa"]:
            raise ValueError("A fase atual mudou. Abra a fase novamente pelo mapa.")

        progresso = jornada["progresso"].setdefault(codigo, _nova_tentativa())
        etapa = progresso["etapa"]
        _, fase = self.fases[codigo]
        if acao == "repetir" and etapa == "resultado":
            jornada["progresso"][codigo] = _nova_tentativa(progresso["tentativa"] + 1)
        elif acao == "praticar" and etapa == "licao":
            pratica = fase["pratica"]
            opcao = _selecao(dados, pratica)
            acertou = opcao == pratica["correta"]
            progresso["pratica_ok"] |= acertou
            progresso["feedback"] = {
                "correta": acertou, "origem": "pratica", "opcao": opcao,
                "explicacao": pratica["explicacao"] if acertou else pratica["dica"],
            }
        elif acao == "iniciar" and etapa == "licao":
            if not progresso["pratica_ok"]:
                raise ValueError("Resolva a prática guiada antes das cinco perguntas.")
            progresso.update(etapa="avaliacao", feedback=None)
        elif acao in ("responder", "continuar") and etapa == "avaliacao":
            self._avaliar(jornada, progresso, fase, dados)
        else:
            raise ValueError("Escolha uma ação disponível nesta etapa.")

    def _avaliar(self, jornada: dict, progresso: dict, fase: dict, dados: dict) -> None:
        feedback = progresso["feedback"]
        indice = progresso["respondidas"] - int(feedback is not None)
        if (
            type(dados.get("tentativa")) is not int or dados["tentativa"] != progresso["tentativa"]
            or type(dados.get("indice")) is not int or dados["indice"] != indice
        ):
            raise ValueError("A pergunta mudou. Abra a fase novamente pelo mapa.")
        if dados["acao"] == "continuar" and feedback is not None:
            progresso["feedback"] = None
            return
        if dados["acao"] != "responder" or feedback is not None:
            raise ValueError("Leia o retorno e avance para a próxima pergunta.")
        pergunta = fase["questoes"][indice]
        opcao = _selecao(dados, pergunta)
        acertou = opcao == pergunta["correta"]
        progresso["acertos"] += acertou
        progresso["respondidas"] += 1
        progresso["feedback"] = {
            "correta": acertou, "explicacao": pergunta["explicacao"],
            "origem": "avaliacao", "indice": indice, "opcao": opcao,
        }
        if progresso["respondidas"] == TOTAL_QUESTOES:
            progresso["etapa"] = "resultado"
            if self._aprovada(progresso) and fase["id"] not in jornada["concluidas"]:
                jornada["concluidas"].append(fase["id"])

    @staticmethod
    def _aprovada(progresso: dict) -> bool:
        return fase_aprovada(Desempenho(progresso["acertos"], TOTAL_QUESTOES))

    def _publicar(self, jornada: dict) -> dict:
        codigo = jornada["ativa"]
        modulo, dados = self.fases[codigo]
        progresso = jornada["progresso"].get(codigo) or _nova_tentativa()
        etapa = progresso["etapa"]
        avaliacao = resultado = None
        concluidas = jornada["concluidas"]
        feedback = progresso["feedback"]
        if etapa == "avaliacao":
            indice = progresso["respondidas"] - int(feedback is not None)
            avaliacao = {
                "indice": indice, "total": TOTAL_QUESTOES,
                "questao": _mostrar_pergunta(dados["questoes"][indice]),
            }
        elif etapa == "resultado":
            aprovada = self._aprovada(progresso)
            fases_modulo = [fase["id"] for fase in modulo["fases"]]
            seguinte = fases_modulo.index(codigo) + 1
            resultado = {
                "acertos": progresso["acertos"], "total": TOTAL_QUESTOES, "aprovada": aprovada,
                "proxima": fases_modulo[seguinte] if aprovada and seguinte < len(fases_modulo) else None,
                "conclusao": modulo["conclusao"] if aprovada and seguinte == len(fases_modulo) else None,
            }
        return {
            "aluno": self.aluno,
            "modulos": [
                {
                    **{chave: item[chave] for chave in ("id", "nome", "guia", "ambientacao", "selo")},
                    "video": _publicar_video(item["id"], self.roteiros[item["id"]]),
                    "fases": [
                        {"id": f["id"], "titulo": f["titulo"], "conceito": CONCEITOS[f["id"]].nome}
                        for f in item["fases"]
                    ],
                }
                for item in self.modulos
            ],
            "disponiveis": self._liberadas(jornada),
            "concluidas": concluidas,
            "selos": [
                {"modulo": m["id"], "nome": m["selo"]}
                for m in self.modulos if all(f["id"] in concluidas for f in m["fases"])
            ],
            "campanha_concluida": len(concluidas) == len(self.ordem),
            "fase": {
                **{chave: dados[chave] for chave in ("id", "titulo", "cena", "objetivo", "passos")},
                "modulo": modulo["id"], "conceito": CONCEITOS[codigo].nome,
                "video": _publicar_video(codigo, self.roteiros[codigo]),
                "pratica": _mostrar_pergunta(dados["pratica"], pratica=True),
                "pratica_ok": progresso["pratica_ok"],
                "etapa": etapa, "tentativa": progresso["tentativa"],
                "avaliacao": avaliacao, "resultado": resultado, "feedback": feedback,
            },
        }
