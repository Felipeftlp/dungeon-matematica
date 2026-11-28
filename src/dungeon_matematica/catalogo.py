from collections.abc import Mapping
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from types import MappingProxyType


@dataclass(frozen=True)
class Conceito:
    nome: str
    pre_requisitos: tuple[str, ...] = ()


@dataclass(frozen=True)
class Modulo:
    nome: str
    conceitos: tuple[str, ...]


CONCEITOS = MappingProxyType({
    "C1": Conceito("Números naturais e valor posicional"),
    "C2": Conceito("Adição", ("C1",)),
    "C3": Conceito("Subtração", ("C1",)),
    "C4": Conceito("Multiplicação", ("C2",)),
    "C5": Conceito("Divisão", ("C4",)),
    "C6": Conceito("Expressões numéricas", ("C3", "C5")),
    "C7": Conceito("Conceito e representação de frações", ("C1", "C5")),
    "C8": Conceito("Frações equivalentes e simplificação", ("C7",)),
    "C9": Conceito("Comparação e ordenação de frações", ("C8",)),
    "C10": Conceito("Fração de uma quantidade", ("C7",)),
    "C11": Conceito("Representação decimal de frações", ("C8",)),
    "C12": Conceito("Porcentagem como parte de 100", ("C11",)),
    "C13": Conceito("Conversão entre frações, decimais e porcentagens", ("C12",)),
    "C14": Conceito("Cálculo de porcentagem de quantidades", ("C10", "C13")),
    "C15": Conceito("Descontos e acréscimos simples", ("C14",)),
})

MODULOS = (
    Modulo("Operações fundamentais", ("C1", "C2", "C3", "C4", "C5", "C6")),
    Modulo("Frações", ("C7", "C8", "C9", "C10", "C11")),
    Modulo("Porcentagens", ("C12", "C13", "C14", "C15")),
)

CHEFOES = MappingProxyType({
    f"B{numero}": modulo for numero, modulo in enumerate(MODULOS, start=1)
})


def validar_grafo(conceitos: Mapping[str, Conceito] = CONCEITOS) -> None:
    grafo = {codigo: conceito.pre_requisitos for codigo, conceito in conceitos.items()}
    for codigo, pre_requisitos in grafo.items():
        if len(set(pre_requisitos)) != len(pre_requisitos):
            raise ValueError(f"Pré-requisito duplicado no conceito {codigo}.")
        desconhecidos = set(pre_requisitos).difference(grafo)
        if desconhecidos:
            codigos = ", ".join(sorted(desconhecidos))
            raise ValueError(f"Pré-requisito inexistente em {codigo}: {codigos}.")

    try:
        TopologicalSorter(grafo).prepare()
    except CycleError as erro:
        ciclo = " → ".join(erro.args[1])
        raise ValueError(f"Ciclo de pré-requisitos: {ciclo}.") from erro
