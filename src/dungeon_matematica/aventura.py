"""Campanha guiada com lições, prática e avaliação de cinco questões."""

import json
import sqlite3
from contextlib import closing
from importlib.resources import files
from pathlib import Path
from threading import Lock

from dungeon_matematica.avaliacao import (
    Avaliacao, AvaliadorLocal, EstadoLeitura, EvidenciaProcedimento, FormaNumerica, ParecerProcedimento,
    ReferenciaAvaliacao, RegistroManuscrito,
)
from dungeon_matematica.catalogo import CONCEITOS, MODULOS
from dungeon_matematica.correcao_imagem import CorretorImagem
from dungeon_matematica.progressao import Desempenho, fase_aprovada
from dungeon_matematica.questoes_expedicao import apresentar_pergunta, corrigir_resposta, validar_pergunta


TOTAL_QUESTOES = 5
VERSAO_QUESTOES = 2


def _publicar_video(codigo: str, roteiro: list) -> dict:
    return {
        "url": f"/midia/{codigo}.mp4",
        "capa": f"/midia/{codigo}.jpg",
        "legendas": f"/midia/{codigo}.vtt",
        "transcricao": [fala for _, fala in roteiro],
    }


def _validar_questoes(questoes, codigo, **parametros):
    if len(questoes) != TOTAL_QUESTOES or len({q["pergunta"] for q in questoes}) != TOTAL_QUESTOES:
        raise ValueError(f"Avaliação incompleta em {codigo}.")
    for questao in questoes:
        validar_pergunta(questao, **parametros)


def carregar_modulos() -> tuple[dict, ...]:
    recursos = files("dungeon_matematica").joinpath("dados")
    ambientacoes = []
    for indice, modulo in enumerate(MODULOS, 1):
        dados = json.loads(recursos.joinpath(f"aventura-m{indice}.json").read_text(encoding="utf-8"))
        interativas = json.loads(recursos.joinpath(f"questoes-m{indice}.json").read_text(encoding="utf-8"))
        if dados["id"] != f"M{indice}" or tuple(f["id"] for f in dados["fases"]) != modulo.conceitos:
            raise ValueError(f"As fases da aventura devem seguir o catálogo do módulo {indice}.")
        if set(interativas) != set(modulo.conceitos):
            raise ValueError(f"Faltam atividades interativas no módulo {indice}.")
        for fase in dados["fases"]:
            codigo = fase["id"]
            if len(fase["passos"]) not in (2, 3):
                raise ValueError(f"Lição incompleta em {codigo}.")
            fase["pratica_interativa"] = interativas[codigo]["pratica"]
            fase["questoes_interativas"] = interativas[codigo]["questoes"]
            validar_pergunta(fase["pratica"], pratica=True, quantidade_opcoes=3)
            _validar_questoes(fase["questoes"], codigo, quantidade_opcoes=4)
            validar_pergunta(fase["pratica_interativa"], pratica=True)
            _validar_questoes(fase["questoes_interativas"], codigo)
        ambientacoes.append(dados)
    return tuple(ambientacoes)


def _nova_tentativa(numero: int = 1) -> dict:
    return {
        "tentativa": numero, "etapa": "licao", "pratica_ok": False,
        "acertos": 0, "respondidas": 0, "feedback": None,
        "versao_questoes": VERSAO_QUESTOES,
    }


def _questoes(fase, progresso):
    return fase["questoes_interativas"] if progresso.get("versao_questoes") == VERSAO_QUESTOES else fase["questoes"]


def _referencia_anexo(codigo, indice, pergunta):
    resposta = pergunta["respostas"][0][0]
    formato = pergunta["formatos"][0]
    forma = None if formato == "texto" else FormaNumerica(formato)
    if pergunta["partes"][1] == "%":
        resposta += "%"
        forma = FormaNumerica.PORCENTAGEM
    return ReferenciaAvaliacao(f"{codigo}:{indice + 1}", resposta, pergunta["rubrica"], forma)


def _corrigir_anexo(referencia, veredito):
    if veredito == "reenvio":
        registro = RegistroManuscrito(referencia.questao_id, leitura=EstadoLeitura.ILEGIVEL)
        return AvaliadorLocal().avaliar(referencia, registro)
    if not isinstance(veredito, str):
        raise ValueError("Selecione um parecer para a foto.")
    evidencias = {"completo": EvidenciaProcedimento.SUFICIENTE, "parcial": EvidenciaProcedimento.RELEVANTE,
                  "incorreto": EvidenciaProcedimento.INSUFICIENTE}
    if veredito not in evidencias:
        raise ValueError("Selecione um parecer para a foto.")
    parecer = ParecerProcedimento(evidencias[veredito], resultado_correto=veredito == "completo")
    return AvaliadorLocal().avaliar(referencia, RegistroManuscrito(referencia.questao_id), parecer)


class Expedicao:
    def __init__(self, caminho: Path, aluno: str, corretor_imagem: CorretorImagem | None = None) -> None:
        if not aluno.strip() or len(aluno) > 100:
            raise ValueError("Informe um pseudônimo de até 100 caracteres.")
        if str(caminho) == ":memory:":
            raise ValueError("Informe um arquivo SQLite para guardar a expedição.")
        self.aluno = aluno
        self.caminho = Path(caminho)
        self.corretor_imagem = corretor_imagem
        self._analise_em_andamento = Lock()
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
            jornada = json.loads(registro[0])
            concluidas = set(jornada["concluidas"])
            liberadas = self._liberadas(concluidas)
            if jornada["ativa"] not in liberadas:
                jornada["ativa"] = next((codigo for codigo in liberadas if codigo not in concluidas), liberadas[0])
            return jornada
        return {"ativa": self.ordem[0], "concluidas": [], "progresso": {}}

    def _liberadas(self, concluidas: set[str]) -> tuple[str, ...]:
        return tuple(
            codigo for codigo in self.ordem
            if codigo in concluidas or concluidas.issuperset(CONCEITOS[codigo].pre_requisitos)
        )

    def estado(self) -> dict:
        with closing(sqlite3.connect(self.caminho)) as conexao:
            return self._publicar(self._ler(conexao))

    def referencia_anexo(self, consulta: dict) -> dict:
        _, _, questao = self._anexo_atual(consulta)
        return {"rubrica": questao["rubrica"], "resposta": questao["respostas"][0][0]}

    def _anexo_atual(self, consulta: dict):
        with closing(sqlite3.connect(self.caminho)) as conexao:
            jornada = self._ler(conexao)
        codigo = jornada["ativa"]
        progresso = jornada["progresso"].get(codigo)
        if (consulta.get("fase") != codigo or not progresso or progresso["etapa"] != "avaliacao"
                or progresso["feedback"] is not None or consulta.get("tentativa") != str(progresso["tentativa"])
                or consulta.get("indice") != str(progresso["respondidas"])):
            raise ValueError("A questão mudou. Abra a fase novamente pelo mapa.")
        questao = _questoes(self.fases[codigo][1], progresso)[progresso["respondidas"]]
        if questao.get("tipo") != "resolucao":
            raise ValueError("Esta questão não recebe fotos.")
        return codigo, progresso, questao

    def corrigir_foto(self, consulta: dict, imagem: bytes, mime: str) -> dict:
        if self.corretor_imagem is None:
            raise ValueError("Configure OPENAI_API_KEY no .env e reinicie o jogo para usar a correção por IA.")
        if not self._analise_em_andamento.acquire(blocking=False):
            raise ValueError("Já existe uma foto em análise. Aguarde o resultado.")
        try:
            codigo, progresso, questao = self._anexo_atual(consulta)
            indice = progresso["respondidas"]
            referencia = _referencia_anexo(codigo, indice, questao)
            parecer = self.corretor_imagem.corrigir(imagem, mime, questao["pergunta"], referencia)
            return self._agir({"acao": "corrigir_anexo", "fase": codigo,
                               "tentativa": progresso["tentativa"], "indice": indice}, parecer)
        finally:
            self._analise_em_andamento.release()

    def agir(self, dados: dict) -> dict:
        return self._agir(dados)

    def _agir(self, dados: dict, parecer_ia: Avaliacao | None = None) -> dict:
        with closing(sqlite3.connect(self.caminho, timeout=10)) as conexao, conexao:
            conexao.execute("BEGIN IMMEDIATE")
            jornada = self._ler(conexao)
            self._aplicar(jornada, dados, parecer_ia)
            conexao.execute(
                """INSERT INTO expedicoes (aluno, jornada) VALUES (?, ?)
                   ON CONFLICT(aluno) DO UPDATE SET jornada = excluded.jornada""",
                (self.aluno, json.dumps(jornada, ensure_ascii=False)),
            )
            return self._publicar(jornada)

    def _aplicar(self, jornada: dict, dados: dict, parecer_ia: Avaliacao | None) -> None:
        codigo = dados.get("fase")
        if codigo not in self._liberadas(set(jornada["concluidas"])):
            raise ValueError("Conclua os pré-requisitos para liberar esta fase.")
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
            pratica = fase["pratica_interativa"]
            acertou, anotacao = corrigir_resposta(pratica, dados)
            progresso["versao_questoes"] = VERSAO_QUESTOES
            progresso["pratica_ok"] |= acertou
            progresso["feedback"] = {
                "correta": acertou, "origem": "pratica", **anotacao,
                "explicacao": pratica["explicacao"] if acertou else pratica["dica"],
            }
        elif acao == "iniciar" and etapa == "licao":
            if not progresso["pratica_ok"]:
                raise ValueError("Resolva a prática guiada antes das cinco perguntas.")
            progresso.update(etapa="avaliacao", feedback=None, versao_questoes=VERSAO_QUESTOES)
        elif acao in ("responder", "corrigir_anexo", "continuar") and etapa == "avaliacao":
            self._avaliar(jornada, progresso, fase, dados, parecer_ia)
        else:
            raise ValueError("Escolha uma ação disponível nesta etapa.")

    def _avaliar(self, jornada: dict, progresso: dict, fase: dict, dados: dict,
                 parecer_ia: Avaliacao | None) -> None:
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
        if dados["acao"] == "continuar" or feedback is not None:
            raise ValueError("Leia o retorno e avance para a próxima pergunta.")
        pergunta = _questoes(fase, progresso)[indice]
        if dados["acao"] == "corrigir_anexo":
            if pergunta.get("tipo") != "resolucao":
                raise ValueError("Esta questão não recebe fotos.")
            parecer = parecer_ia or _corrigir_anexo(
                _referencia_anexo(fase["id"], indice, pergunta), dados.get("veredito"),
            )
            if parecer.correta is None:
                progresso["aviso_anexo"] = parecer.motivo
                return
            acertou, anotacao = parecer.correta, {"anexo": True, "parecer": parecer.motivo}
            if parecer_ia is not None:
                anotacao["correcao_ia"] = True
        else:
            acertou, anotacao = corrigir_resposta(pergunta, dados)

        progresso.pop("aviso_anexo", None)
        progresso["acertos"] += acertou
        progresso["respondidas"] += 1
        progresso["feedback"] = {
            "correta": acertou, "explicacao": pergunta["explicacao"],
            "origem": "avaliacao", "indice": indice, **anotacao,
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
        concluidas = set(jornada["concluidas"])
        liberadas = self._liberadas(concluidas)
        feedback = progresso["feedback"]
        if etapa == "avaliacao":
            indice = progresso["respondidas"] - int(feedback is not None)
            avaliacao = {
                "indice": indice, "total": TOTAL_QUESTOES,
                "questao": apresentar_pergunta(_questoes(dados, progresso)[indice]),
            }
            if "aviso_anexo" in progresso:
                avaliacao["aviso_anexo"] = progresso["aviso_anexo"]
        elif etapa == "resultado":
            aprovada = self._aprovada(progresso)
            fases_modulo = tuple(fase["id"] for fase in modulo["fases"])
            seguinte = next(
                (fase for fase in fases_modulo if fase in liberadas and fase not in concluidas), None
            )
            resultado = {
                "acertos": progresso["acertos"], "total": TOTAL_QUESTOES, "aprovada": aprovada,
                "proxima": seguinte if aprovada else None,
                "conclusao": modulo["conclusao"] if aprovada and concluidas.issuperset(fases_modulo) else None,
            }
        return {
            "aluno": self.aluno,
            "correcao_automatica": self.corretor_imagem is not None,
            "modulos": [
                {
                    **{chave: item[chave] for chave in ("id", "nome", "guia", "ambientacao", "selo")},
                    "video": _publicar_video(item["id"], self.roteiros[item["id"]]),
                    "liberado": any(f["id"] in liberadas for f in item["fases"]),
                    "fases": [
                        {
                            "id": f["id"], "titulo": f["titulo"], "conceito": CONCEITOS[f["id"]].nome,
                            "pre_requisitos_pendentes": [
                                requisito for requisito in CONCEITOS[f["id"]].pre_requisitos
                                if requisito not in concluidas
                            ],
                        }
                        for f in item["fases"]
                    ],
                }
                for item in self.modulos
            ],
            "disponiveis": liberadas,
            "concluidas": jornada["concluidas"],
            "selos": [
                {"modulo": m["id"], "nome": m["selo"]}
                for m in self.modulos if all(f["id"] in concluidas for f in m["fases"])
            ],
            "campanha_concluida": len(concluidas) == len(self.ordem),
            "fase": {
                **{chave: dados[chave] for chave in ("id", "titulo", "cena", "objetivo", "passos")},
                "modulo": modulo["id"], "conceito": CONCEITOS[codigo].nome,
                "video": _publicar_video(codigo, self.roteiros[codigo]),
                "pratica": apresentar_pergunta(
                    dados["pratica"] if progresso["pratica_ok"] and "versao_questoes" not in progresso
                    else dados["pratica_interativa"], pratica=True,
                ),
                "pratica_ok": progresso["pratica_ok"],
                "etapa": etapa, "tentativa": progresso["tentativa"],
                "avaliacao": avaliacao, "resultado": resultado, "feedback": feedback,
            },
        }
