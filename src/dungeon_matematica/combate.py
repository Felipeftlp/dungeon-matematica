from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from enum import StrEnum
import json

from dungeon_matematica.aluno import ModeloAluno, PoliticaRepeticao
from dungeon_matematica.avaliacao import Avaliacao
from dungeon_matematica.banco import BancoQuestoes, Questao
from dungeon_matematica.catalogo import CHEFOES
from dungeon_matematica.progressao import Desempenho, chefao_aprovado, fase_aprovada
from dungeon_matematica.tutor import orientar


class CriterioChefao(StrEnum):
    TENTATIVA = "tentativa"
    HISTORICO = "historico"


class Situacao(StrEnum):
    EM_ANDAMENTO = "em_andamento"
    VITORIA = "vitoria"
    REPROVADA = "reprovada"
    DERROTA = "derrota"


@dataclass(frozen=True)
class RegrasCombate:
    hp_fase: int = 3
    hp_chefao: int = 5
    dano_jogador: int = 1
    dano_monstro: int = 1

    def __post_init__(self) -> None:
        for valor in (self.hp_fase, self.hp_chefao, self.dano_jogador, self.dano_monstro):
            if type(valor) is not int or valor < 1:
                raise ValueError("HP e dano devem ser inteiros positivos.")


CAMPANHA = tuple(
    encontro
    for chefao, modulo in CHEFOES.items()
    for encontro in (*modulo.conceitos, chefao)
)


@dataclass
class Tentativa:
    id: str
    encontro_id: str
    questoes: tuple[Questao, ...]
    hp_jogador: int
    hp_monstro: int
    cursor: int = 0
    acertos: int = 0
    situacao: Situacao = Situacao.EM_ANDAMENTO
    por_conceito: dict[str, list[bool]] = field(default_factory=dict)
    evidencia_chefao: dict | None = None

    @property
    def atual(self) -> Questao | None:
        if self.situacao == Situacao.EM_ANDAMENTO:
            return self.questoes[self.cursor]
        return None

    def estado(self) -> dict:
        questao = self.atual
        return {
            "id": self.id,
            "encontro_id": self.encontro_id,
            "hp_jogador": self.hp_jogador,
            "hp_monstro": self.hp_monstro,
            "respondidas": self.cursor,
            "total": len(self.questoes),
            "acertos": self.acertos,
            "situacao": self.situacao.value,
            "evidencia_chefao": deepcopy(self.evidencia_chefao),
            "questao": None if questao is None else {
                "id": questao.id,
                "conceito_id": questao.conceito_id,
                "dificuldade": questao.dificuldade.value,
                "enunciado": questao.enunciado,
            },
        }


def _id(comando: Mapping, campo: str) -> str:
    valor = comando.get(campo)
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"Informe {campo} como texto não vazio.")
    return valor


class SessaoDungeon:
    VERSAO_REGRAS = 1

    def __init__(
        self,
        banco: BancoQuestoes,
        *,
        criterio_chefao: CriterioChefao = CriterioChefao.TENTATIVA,
        politica: PoliticaRepeticao = PoliticaRepeticao.PRIMEIRO_ACERTO,
        regras: RegrasCombate = RegrasCombate(),
    ) -> None:
        self._banco = banco
        self._criterio_chefao = CriterioChefao(criterio_chefao)
        self._regras = regras
        self._aluno = ModeloAluno(politica=politica)
        self._tentativa: Tentativa | None = None
        self._concluidos: set[str] = set()
        self._apresentadas: set[str] = set()
        self._historico: list[dict] = []
        self._recibos: dict[str, tuple[str, dict]] = {}

    def estado(self) -> dict:
        pontuacoes = self._aluno.pontuacoes()
        return {
            "pontuacoes": pontuacoes,
            "dominados": [
                codigo for codigo in pontuacoes if self._aluno.dominio(codigo).dominado
            ],
            "concluidos": [codigo for codigo in CAMPANHA if codigo in self._concluidos],
            "disponiveis": list(self._disponiveis()),
            "tentativa": None if self._tentativa is None else self._tentativa.estado(),
            "historico": deepcopy(self._historico),
        }

    def executar(self, comando: Mapping) -> dict:
        if not isinstance(comando, Mapping):
            raise ValueError("O comando deve ser um objeto.")
        identificador = _id(comando, "id")
        tipo = _id(comando, "tipo")
        if tipo == "iniciar":
            esperados = {"tipo", "id", "encontro_id"}
        elif tipo == "responder":
            esperados = {"tipo", "id", "tentativa_id", "questao_id", "avaliacao"}
        else:
            raise ValueError("Comando desconhecido.")
        if comando.keys() != esperados:
            raise ValueError("Campos inválidos para esse comando.")

        assinatura = json.dumps(dict(comando), sort_keys=True, allow_nan=False, ensure_ascii=False)
        anterior = self._recibos.get(identificador)
        if anterior is not None:
            if anterior[0] != assinatura:
                raise ValueError("O identificador já foi usado com outro conteúdo.")
            return deepcopy(anterior[1])

        if tipo == "iniciar":
            recibo = self._iniciar(identificador, _id(comando, "encontro_id"))
        else:
            avaliacao = Avaliacao.de_dict(comando["avaliacao"])
            recibo = self._responder(
                identificador,
                _id(comando, "tentativa_id"),
                _id(comando, "questao_id"),
                avaliacao,
            )
        self._recibos[identificador] = (assinatura, recibo)
        return deepcopy(recibo)

    def _disponiveis(self) -> tuple[str, ...]:
        return CAMPANHA[: len(self._concluidos) + 1]

    def _iniciar(self, tentativa_id: str, encontro_id: str) -> dict:
        if self._tentativa is not None and self._tentativa.atual is not None:
            raise ValueError("Conclua a tentativa atual antes de iniciar outra.")
        if encontro_id not in self._disponiveis():
            raise ValueError("Esse encontro ainda não está disponível.")

        chefao = encontro_id in CHEFOES
        questoes = self._banco.selecionar(encontro_id, self._apresentadas)
        self._tentativa = Tentativa(
            tentativa_id,
            encontro_id,
            questoes,
            hp_jogador=self._regras.hp_chefao if chefao else self._regras.hp_fase,
            hp_monstro=(7 if chefao else 4) * self._regras.dano_monstro,
        )
        self._apresentadas.add(questoes[0].id)
        return {"tentativa": self._tentativa.estado()}

    def _responder(
        self, submissao_id: str, tentativa_id: str, questao_id: str, avaliacao: Avaliacao
    ) -> dict:
        tentativa = self._tentativa
        if tentativa is None or tentativa.id != tentativa_id or tentativa.atual is None:
            raise ValueError("A tentativa informada não está em andamento.")
        questao = tentativa.atual
        if questao.id != questao_id:
            raise ValueError("Responda a questão atual da tentativa.")

        antes = self._aluno.dominio(questao.conceito_id).pontos
        correta = avaliacao.correta
        efeito = "reenvio"
        if correta is not None:
            self._aluno.registrar_resposta(
                questao.conceito_id,
                questao.dificuldade,
                correta,
                questao_id=questao.id,
                objetivo_id=questao.objetivo_id,
            )
            efeito = self._aplicar_resposta(tentativa, questao, correta)
        depois = self._aluno.dominio(questao.conceito_id).pontos

        proxima = tentativa.atual
        if proxima is not None:
            self._apresentadas.add(proxima.id)
        registro = {
            "submissao_id": submissao_id,
            "tentativa_id": tentativa_id,
            "encontro_id": tentativa.encontro_id,
            "questao_id": questao_id,
            "conceito_id": questao.conceito_id,
            "objetivo_id": questao.objetivo_id,
            "dificuldade": questao.dificuldade.value,
            "avaliacao": avaliacao.para_dict(),
            "pontos_antes": antes,
            "pontos_depois": depois,
            "politica_repeticao": self._aluno.politica.value,
            "efeito": efeito,
        }
        self._historico.append(registro)
        return {
            "registro": registro,
            "tentativa": tentativa.estado(),
            "feedback": orientar(
                self._aluno, questao, avaliacao, proxima.id if proxima else None,
                derrota=tentativa.situacao == Situacao.DERROTA,
            ),
        }

    def _aplicar_resposta(self, tentativa: Tentativa, questao: Questao, correta: bool) -> str:
        tentativa.cursor += 1
        tentativa.por_conceito.setdefault(questao.conceito_id, []).append(correta)
        if correta:
            tentativa.acertos += 1
            tentativa.hp_monstro = max(0, tentativa.hp_monstro - self._regras.dano_monstro)
            efeito = "dano_monstro"
        else:
            tentativa.hp_jogador = max(0, tentativa.hp_jogador - self._regras.dano_jogador)
            efeito = "dano_jogador"

        if tentativa.hp_jogador == 0:
            tentativa.situacao = Situacao.DERROTA
        elif tentativa.cursor == len(tentativa.questoes):
            if self._aprovada(tentativa):
                tentativa.situacao = Situacao.VITORIA
                self._concluidos.add(tentativa.encontro_id)
            else:
                tentativa.situacao = Situacao.REPROVADA
        return efeito

    def _aprovada(self, tentativa: Tentativa) -> bool:
        geral = Desempenho(tentativa.acertos, tentativa.cursor)
        modulo = CHEFOES.get(tentativa.encontro_id)
        if modulo is None:
            return fase_aprovada(geral)

        if self._criterio_chefao == CriterioChefao.HISTORICO:
            recentes = {
                codigo: self._aluno.estatisticas(codigo).ultimas
                for codigo in modulo.conceitos
            }
        else:
            recentes = tentativa.por_conceito
        tentativa.evidencia_chefao = {
            "criterio": self._criterio_chefao.value,
            "conceitos": {
                codigo: {"acertos": sum(registros), "total": len(registros)}
                for codigo, registros in recentes.items()
            },
        }
        if self._criterio_chefao == CriterioChefao.HISTORICO:
            return geral.atinge(70) and all(
                len(registros) == 5 and sum(registros) >= 3
                for registros in recentes.values()
            )
        return chefao_aprovado(
            modulo,
            {
                codigo: Desempenho(sum(registros), len(registros))
                for codigo, registros in recentes.items()
            },
        )
