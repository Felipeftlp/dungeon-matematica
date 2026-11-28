import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from math import gcd
from typing import Protocol


class EstadoAvaliacao(StrEnum):
    COMPLETO = "completo"
    PARCIAL = "parcial"
    INCORRETO = "incorreto"
    REENVIO = "reenvio"


@dataclass(frozen=True)
class Avaliacao:
    estado: EstadoAvaliacao
    resultado_correto: bool | None
    motivo: str
    passos: tuple[str, ...] = ()
    tipo_erro: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.estado, EstadoAvaliacao):
            raise ValueError("Estado de avaliação inválido.")
        if self.resultado_correto is not None and not isinstance(self.resultado_correto, bool):
            raise ValueError("A correção do resultado deve ser booleana ou nula.")
        if not isinstance(self.motivo, str) or not self.motivo.strip():
            raise ValueError("Informe o motivo da avaliação.")
        if not isinstance(self.passos, tuple) or not all(
            isinstance(passo, str) for passo in self.passos
        ):
            raise ValueError("Passos da avaliação inválidos.")
        if self.tipo_erro is not None and not isinstance(self.tipo_erro, str):
            raise ValueError("Tipo de erro inválido.")
        if self.estado is EstadoAvaliacao.COMPLETO and self.resultado_correto is not True:
            raise ValueError("Uma resolução completa exige resultado correto.")
        if self.estado is EstadoAvaliacao.REENVIO and (
            self.resultado_correto is not None or self.passos or self.tipo_erro is not None
        ):
            raise ValueError("Um pedido de reenvio não contém diagnóstico matemático.")

    @property
    def correta(self) -> bool | None:
        if self.estado is EstadoAvaliacao.REENVIO:
            return None
        return self.estado is EstadoAvaliacao.COMPLETO

    @property
    def pontos_diagnosticos(self) -> int | None:
        return {
            EstadoAvaliacao.COMPLETO: 2,
            EstadoAvaliacao.PARCIAL: 1,
            EstadoAvaliacao.INCORRETO: 0,
            EstadoAvaliacao.REENVIO: None,
        }[self.estado]

    @classmethod
    def de_dict(cls, dados: Mapping[str, object]) -> "Avaliacao":
        obrigatorios = {"estado", "resultado_correto", "motivo"}
        permitidos = obrigatorios | {"passos", "tipo_erro"}
        if not isinstance(dados, Mapping) or not obrigatorios <= dados.keys() <= permitidos:
            raise ValueError("Campos de avaliação inválidos.")
        passos = dados.get("passos", [])
        if not isinstance(passos, list):
            raise ValueError("Os passos devem ser uma lista.")
        return cls(
            estado=EstadoAvaliacao(dados["estado"]),
            resultado_correto=dados["resultado_correto"],
            motivo=dados["motivo"],
            passos=tuple(passos),
            tipo_erro=dados.get("tipo_erro"),
        )

    def para_dict(self) -> dict:
        return {
            "estado": self.estado.value,
            "resultado_correto": self.resultado_correto,
            "motivo": self.motivo,
            "passos": list(self.passos),
            "tipo_erro": self.tipo_erro,
        }


class EstadoLeitura(StrEnum):
    LEGIVEL = "legivel"
    ILEGIVEL = "ilegivel"
    CORTADA = "cortada"
    AMBIGUA = "ambigua"


class EvidenciaProcedimento(StrEnum):
    SUFICIENTE = "suficiente"
    RELEVANTE = "relevante"
    INSUFICIENTE = "insuficiente"


class FormaNumerica(StrEnum):
    VALOR = "valor"
    INTEIRO = "inteiro"
    DECIMAL = "decimal"
    FRACAO = "fracao"
    FRACAO_IRREDUTIVEL = "fracao_irredutivel"
    PORCENTAGEM = "porcentagem"


def _numero(texto: str) -> tuple[Fraction, FormaNumerica]:
    texto = texto.strip().replace("−", "-")
    if len(texto) <= 80:
        fracao = re.fullmatch(r"([+-]?[0-9]+)\s*/\s*([0-9]+)", texto)
        if fracao and int(fracao[2]) != 0:
            numerador, denominador = map(int, fracao.groups())
            forma = (
                FormaNumerica.FRACAO_IRREDUTIVEL
                if gcd(numerador, denominador) == 1
                else FormaNumerica.FRACAO
            )
            return Fraction(numerador, denominador), forma
        escalar = re.fullmatch(r"([+-]?[0-9]+(?:,[0-9]+)?)(?:\s*(%))?", texto)
        if escalar:
            valor = Fraction(escalar[1].replace(",", "."))
            if escalar[2]:
                return valor / 100, FormaNumerica.PORCENTAGEM
            forma = FormaNumerica.DECIMAL if "," in escalar[1] else FormaNumerica.INTEIRO
            return valor, forma
    raise ValueError("O registro exige revisão da escrita numérica.")


def _forma_aceita(esperada: FormaNumerica, encontrada: FormaNumerica) -> bool:
    return (
        esperada is FormaNumerica.VALOR
        or esperada is encontrada
        or esperada is FormaNumerica.FRACAO and encontrada is FormaNumerica.FRACAO_IRREDUTIVEL
    )


@dataclass(frozen=True)
class ReferenciaAvaliacao:
    questao_id: str
    resposta: str
    criterio_procedimento: str
    forma_numerica: FormaNumerica | None = None
    aceita_resposta_direta: bool = False

    def __post_init__(self) -> None:
        if self.forma_numerica is not None:
            _, forma = _numero(self.resposta)
            if not _forma_aceita(self.forma_numerica, forma):
                raise ValueError("A resposta de referência deve cumprir a forma solicitada.")


@dataclass(frozen=True)
class RegistroManuscrito:
    questao_id: str
    resultado: str | None = None
    leitura: EstadoLeitura = EstadoLeitura.LEGIVEL
    confianca: float = 1.0
    em_branco: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.leitura, EstadoLeitura):
            raise ValueError("Estado de leitura inválido.")
        if not 0 <= self.confianca <= 1:
            raise ValueError("A confiança deve estar entre 0 e 1.")
        if self.em_branco and self.resultado and self.resultado.strip():
            raise ValueError("Um registro em branco não pode conter resultado.")


@dataclass(frozen=True)
class ParecerProcedimento:
    evidencia: EvidenciaProcedimento
    resultado_correto: bool | None = None
    feedback: str | None = None
    passos: tuple[str, ...] = ()
    tipo_erro: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.evidencia, EvidenciaProcedimento):
            raise ValueError("Evidência de procedimento inválida.")


class RevisaoNecessaria(ValueError):
    """A leitura é utilizável e a decisão depende de revisão da rubrica."""


class AvaliadorManuscrito(Protocol):
    def avaliar(
        self,
        referencia: ReferenciaAvaliacao,
        registro: RegistroManuscrito,
        parecer: ParecerProcedimento | None = None,
    ) -> Avaliacao: ...


class AvaliadorLocal:
    def __init__(self, confianca_minima: float = 0.8) -> None:
        if not 0 <= confianca_minima <= 1:
            raise ValueError("A confiança mínima deve estar entre 0 e 1.")
        self.confianca_minima = confianca_minima

    def avaliar(
        self,
        referencia: ReferenciaAvaliacao,
        registro: RegistroManuscrito,
        parecer: ParecerProcedimento | None = None,
    ) -> Avaliacao:
        if registro.questao_id != referencia.questao_id:
            return Avaliacao(
                EstadoAvaliacao.REENVIO, None, "Envie a resolução da questão que está na tela."
            )
        if (
            registro.leitura is not EstadoLeitura.LEGIVEL
            or registro.confianca < self.confianca_minima
        ):
            return Avaliacao(
                EstadoAvaliacao.REENVIO,
                None,
                "Envie uma nova foto, com toda a resolução enquadrada e uma resposta final bem visível.",
            )
        if registro.em_branco:
            return Avaliacao(
                EstadoAvaliacao.INCORRETO,
                None,
                "A foto está legível e não mostra uma tentativa. Registre o que conseguiu fazer.",
                tipo_erro="sem_tentativa",
            )

        resultado, forma_aceita = self._comparar_resultado(referencia, registro, parecer)
        if parecer is None:
            if not referencia.aceita_resposta_direta or resultado is None:
                raise RevisaoNecessaria("Confira o procedimento e a forma pedida usando a rubrica.")
            evidencia = (
                EvidenciaProcedimento.SUFICIENTE
                if resultado
                else EvidenciaProcedimento.INSUFICIENTE
            )
            parecer = ParecerProcedimento(evidencia)

        if resultado is None and parecer.evidencia is EvidenciaProcedimento.SUFICIENTE:
            raise RevisaoNecessaria("Confirme se o resultado satisfaz o que a questão pediu.")
        if resultado and forma_aceita and parecer.evidencia is EvidenciaProcedimento.SUFICIENTE:
            estado = EstadoAvaliacao.COMPLETO
            motivo = "A resolução cumpre o que a questão pediu."
        elif resultado or parecer.evidencia is not EvidenciaProcedimento.INSUFICIENTE:
            estado = EstadoAvaliacao.PARCIAL
            motivo = (
                "O valor está correto. Revise a forma pedida no enunciado."
                if resultado and not forma_aceita
                else "Há uma parte correta. Confira o procedimento pedido na questão."
            )
        else:
            estado = EstadoAvaliacao.INCORRETO
            motivo = "Revise o procedimento usando a explicação da questão."
        return Avaliacao(estado, resultado, parecer.feedback or motivo, parecer.passos, parecer.tipo_erro)

    @staticmethod
    def _comparar_resultado(
        referencia: ReferenciaAvaliacao,
        registro: RegistroManuscrito,
        parecer: ParecerProcedimento | None,
    ) -> tuple[bool | None, bool]:
        resultado_revisado = parecer.resultado_correto if parecer else None
        if referencia.forma_numerica is None or not registro.resultado:
            return resultado_revisado, True
        try:
            valor, forma = _numero(registro.resultado)
        except ValueError:
            return resultado_revisado, True
        esperado, _ = _numero(referencia.resposta)
        correto = valor == esperado if resultado_revisado is None else resultado_revisado
        return correto, _forma_aceita(referencia.forma_numerica, forma)
