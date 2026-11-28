from dataclasses import dataclass, replace
from enum import StrEnum

from dungeon_matematica.catalogo import CONCEITOS


class Dificuldade(StrEnum):
    FACIL = "fácil"
    MEDIA = "média"
    DIFICIL = "difícil"
    MUITO_DIFICIL = "muito difícil"


class PoliticaRepeticao(StrEnum):
    PRIMEIRO_ACERTO = "primeiro_acerto"
    TODOS_ACERTOS = "todos_acertos"


VARIACOES = {
    Dificuldade.FACIL: (10, -3),
    Dificuldade.MEDIA: (15, -5),
    Dificuldade.DIFICIL: (20, -7),
    Dificuldade.MUITO_DIFICIL: (25, -10),
}


@dataclass(frozen=True)
class Dominio:
    pontos: int = 0
    acertos_por_dificuldade: frozenset[Dificuldade] = frozenset()

    @property
    def dominado(self) -> bool:
        return self.pontos >= 70 and {
            Dificuldade.MEDIA,
            Dificuldade.DIFICIL,
        }.issubset(self.acertos_por_dificuldade)

    def avaliar_resposta(
        self, dificuldade: Dificuldade, correta: bool, *, pontuar_acerto: bool = True
    ) -> "Dominio":
        dificuldade = Dificuldade(dificuldade)
        ganho, perda = VARIACOES[dificuldade]
        variacao = ganho if correta else perda
        acertos = self.acertos_por_dificuldade
        if correta:
            acertos = acertos | {dificuldade}
            if not pontuar_acerto:
                variacao = 0
        pontos = min(100, max(0, self.pontos + variacao))
        return replace(self, pontos=pontos, acertos_por_dificuldade=acertos)


@dataclass(frozen=True)
class Estatisticas:
    total: int = 0
    acertos: int = 0
    ultimas: tuple[bool, ...] = ()

    @property
    def revisar(self) -> bool:
        quantidade_recente = len(self.ultimas)
        return quantidade_recente >= 3 and sum(self.ultimas) * 5 < quantidade_recente * 3

    def registrar(self, correta: bool) -> "Estatisticas":
        return Estatisticas(
            total=self.total + 1,
            acertos=self.acertos + int(correta),
            ultimas=(*self.ultimas, correta)[-5:],
        )


@dataclass(frozen=True)
class EvidenciaConceito:
    codigo: str
    dominio: Dominio
    estatisticas: Estatisticas


@dataclass(frozen=True)
class Diagnostico:
    codigo: str
    objetivo_id: str | None
    dominio: Dominio
    estatisticas: Estatisticas
    pre_requisitos_diretos: tuple[EvidenciaConceito, ...]


class ModeloAluno:
    def __init__(
        self, politica: PoliticaRepeticao = PoliticaRepeticao.PRIMEIRO_ACERTO
    ) -> None:
        self._politica = PoliticaRepeticao(politica)
        self._dominios = {codigo: Dominio() for codigo in CONCEITOS}
        self._estatisticas: dict[str, dict[str | None, Estatisticas]] = {
            codigo: {} for codigo in CONCEITOS
        }
        self._questoes_acertadas: set[str] = set()

    @property
    def politica(self) -> PoliticaRepeticao:
        return self._politica

    def dominio(self, codigo: str) -> Dominio:
        return self._dominios[codigo]

    def pontuacoes(self) -> dict[str, int]:
        return {codigo: dominio.pontos for codigo, dominio in self._dominios.items()}

    def estatisticas(self, codigo: str, objetivo_id: str | None = None) -> Estatisticas:
        return self._estatisticas[codigo].get(objetivo_id, Estatisticas())

    def diagnostico(self, codigo: str, objetivo_id: str | None = None) -> Diagnostico:
        return Diagnostico(
            codigo=codigo,
            objetivo_id=objetivo_id,
            dominio=self.dominio(codigo),
            estatisticas=self.estatisticas(codigo, objetivo_id),
            pre_requisitos_diretos=tuple(
                EvidenciaConceito(requisito, self.dominio(requisito), self.estatisticas(requisito))
                for requisito in CONCEITOS[codigo].pre_requisitos
            ),
        )

    def registrar_resposta(
        self,
        codigo: str,
        dificuldade: Dificuldade,
        correta: bool,
        *,
        questao_id: str | None = None,
        objetivo_id: str | None = None,
    ) -> Dominio:
        """Registra uma resposta avaliada. O ID permite aplicar a política de repetição."""
        if not isinstance(correta, bool):
            raise TypeError("Registre apenas respostas avaliadas como certas ou erradas.")

        acerto_anterior = questao_id in self._questoes_acertadas
        pontuar_acerto = self.politica is PoliticaRepeticao.TODOS_ACERTOS or not acerto_anterior
        dominio = self.dominio(codigo).avaliar_resposta(
            dificuldade, correta, pontuar_acerto=pontuar_acerto
        )
        objetivos = (None,) if objetivo_id is None else (None, objetivo_id)
        novas_estatisticas = {
            objetivo: self.estatisticas(codigo, objetivo).registrar(correta) for objetivo in objetivos
        }

        self._dominios[codigo] = dominio
        self._estatisticas[codigo].update(novas_estatisticas)
        if correta and questao_id is not None:
            self._questoes_acertadas.add(questao_id)
        return dominio
