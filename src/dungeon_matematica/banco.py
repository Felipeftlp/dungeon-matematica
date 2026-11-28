from collections import Counter
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from hashlib import sha256
from importlib.resources import files
import json
from pathlib import Path
from types import MappingProxyType
from typing import Any

from dungeon_matematica.aluno import Dificuldade
from dungeon_matematica.catalogo import CHEFOES, CONCEITOS, MODULOS, validar_grafo


_COTAS_BANCO_FASE = {
    Dificuldade.FACIL: 5,
    Dificuldade.MEDIA: 10,
    Dificuldade.DIFICIL: 5,
}
_COTAS_BANCO_CHEFAO = {
    Dificuldade.MEDIA: 15,
    Dificuldade.DIFICIL: 10,
    Dificuldade.MUITO_DIFICIL: 5,
}
_COTAS_TENTATIVA_FASE = {
    Dificuldade.FACIL: 1,
    Dificuldade.MEDIA: 3,
    Dificuldade.DIFICIL: 1,
}
_CAMPOS_RUBRICA = (
    "criterio_resultado",
    "criterio_procedimento",
    "evidencia_de_referencia",
    "erro_tipico_a_observar",
)


@dataclass(frozen=True, slots=True)
class Questao:
    id: str
    encontro_id: str
    conceito_id: str
    objetivo_id: str
    dificuldade: Dificuldade
    enunciado: str
    resposta: str
    resolucao_explicada: str
    rubrica: Mapping[str, str]


def _texto(registro: Mapping[str, Any], campo: str) -> str:
    valor = registro[campo]
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"O campo {campo} deve ser um texto não vazio.")
    return valor


def _ler_objetivos(dados: dict[str, Any]) -> dict[str, str]:
    validar_grafo()
    modulos = [
        {"id": f"M{numero}", "nome": modulo.nome, "chefao": f"B{numero}",
         "conceitos": list(modulo.conceitos)}
        for numero, modulo in enumerate(MODULOS, start=1)
    ]
    if dados["modulos"] != modulos:
        raise ValueError("Os módulos do banco divergem do catálogo.")

    conceitos = {registro["id"]: registro for registro in dados["conceitos"]}
    if conceitos.keys() != CONCEITOS.keys() or len(conceitos) != len(dados["conceitos"]):
        raise ValueError("O banco deve declarar todos os conceitos uma única vez.")
    arestas = {(aresta["de"], aresta["para"]) for aresta in dados["arestas"]}
    arestas_catalogo = {
        (pre_requisito, codigo)
        for codigo, conceito in CONCEITOS.items()
        for pre_requisito in conceito.pre_requisitos
    }
    if arestas != arestas_catalogo or len(arestas) != len(dados["arestas"]):
        raise ValueError("As arestas do banco divergem do catálogo.")

    objetivos: dict[str, str] = {}
    for modulo in modulos:
        for codigo in modulo["conceitos"]:
            registro = conceitos[codigo]
            conceito = CONCEITOS[codigo]
            if (
                registro["nome"] != conceito.nome
                or registro["modulo_id"] != modulo["id"]
                or tuple(registro["pre_requisitos_diretos"]) != conceito.pre_requisitos
            ):
                raise ValueError(f"O conceito {codigo} diverge do catálogo.")
            if not registro["objetivos"]:
                raise ValueError(f"O conceito {codigo} precisa de objetivos.")
            for objetivo in registro["objetivos"]:
                objetivo_id = _texto(objetivo, "id")
                _texto(objetivo, "descricao")
                if not objetivo_id.startswith(f"{codigo}-") or objetivo_id in objetivos:
                    raise ValueError(f"Objetivo inválido ou duplicado: {objetivo_id}.")
                objetivos[objetivo_id] = codigo
    return objetivos


def _ler_questao(registro: Mapping[str, Any]) -> Questao:
    rubrica = registro["avaliacao_manuscrita"]
    return Questao(
        id=_texto(registro, "id"),
        encontro_id=_texto(registro, "encontro_id"),
        conceito_id=_texto(registro, "conceito_id"),
        objetivo_id=_texto(registro, "objetivo_id"),
        dificuldade=Dificuldade(_texto(registro, "dificuldade").casefold()),
        enunciado=_texto(registro, "enunciado"),
        resposta=_texto(registro, "resposta"),
        resolucao_explicada=_texto(registro, "resolucao_explicada"),
        rubrica=MappingProxyType({chave: _texto(rubrica, chave) for chave in _CAMPOS_RUBRICA}),
    )


class BancoQuestoes:
    def __init__(self, dados: dict[str, Any]) -> None:
        if dados.get("versao_esquema") != "1.0.0":
            raise ValueError("Versão de esquema do banco de questões incompatível.")
        objetivos = _ler_objetivos(dados)
        conceitos_por_encontro = {codigo: (codigo,) for codigo in CONCEITOS}
        conceitos_por_encontro.update({
            codigo: modulo.conceitos for codigo, modulo in CHEFOES.items()
        })
        questoes: dict[str, Questao] = {}
        por_encontro: dict[str, list[Questao]] = {codigo: [] for codigo in conceitos_por_encontro}

        for registro in dados["questoes"]:
            questao = _ler_questao(registro)
            if questao.id in questoes:
                raise ValueError(f"Questão duplicada: {questao.id}.")
            if not questao.id.startswith(f"{questao.encontro_id}-"):
                raise ValueError(f"Identificador incompatível com encontro: {questao.id}.")
            conceitos = conceitos_por_encontro.get(questao.encontro_id, ())
            if questao.conceito_id not in conceitos:
                raise ValueError(f"Conceito fora do escopo do encontro: {questao.id}.")
            if objetivos.get(questao.objetivo_id) != questao.conceito_id:
                raise ValueError(f"Objetivo incompatível com a questão {questao.id}.")
            questoes[questao.id] = questao
            por_encontro[questao.encontro_id].append(questao)

        for codigo, itens in por_encontro.items():
            cotas = _COTAS_BANCO_CHEFAO if codigo in CHEFOES else _COTAS_BANCO_FASE
            if Counter(q.dificuldade for q in itens) != cotas:
                raise ValueError(f"A distribuição de dificuldades do encontro {codigo} é inválida.")
            if {q.conceito_id for q in itens} != set(conceitos_por_encontro[codigo]):
                raise ValueError(f"O encontro {codigo} precisa cobrir todos os seus conceitos.")

        if {questao.objetivo_id for questao in questoes.values()} != objetivos.keys():
            raise ValueError("Todos os objetivos precisam ter pelo menos uma questão no banco.")

        dados_canonicos = json.dumps(dados, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        self.assinatura = sha256(dados_canonicos.encode("utf-8")).hexdigest()
        self._questoes = questoes
        self._por_encontro = {
            codigo: tuple(sorted(itens, key=lambda questao: questao.id))
            for codigo, itens in por_encontro.items()
        }

    @classmethod
    def carregar(cls, caminho: str | Path | None = None) -> "BancoQuestoes":
        arquivo = (
            Path(caminho) if caminho is not None
            else files("dungeon_matematica").joinpath("dados", "banco.json")
        )
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        try:
            return cls(dados)
        except (AttributeError, KeyError, TypeError) as erro:
            raise ValueError("A estrutura do banco de questões é inválida.") from erro

    def obter(self, questao_id: str) -> Questao:
        return self._questoes[questao_id]

    def por_conceito(self, codigo: str) -> tuple[Questao, ...]:
        if codigo not in CONCEITOS:
            raise KeyError(codigo)
        return self._por_encontro[codigo]

    def selecionar(
        self, encontro_id: str, apresentadas: Collection[str] = ()
    ) -> tuple[Questao, ...]:
        vistas = set(apresentadas)
        candidatas = sorted(
            self._por_encontro[encontro_id],
            key=lambda questao: (questao.id in vistas, questao.id),
        )
        if encontro_id in CONCEITOS:
            selecionadas = set()
            for dificuldade, total in _COTAS_TENTATIVA_FASE.items():
                ids_do_nivel = [
                    questao.id for questao in candidatas if questao.dificuldade == dificuldade
                ]
                selecionadas.update(ids_do_nivel[:total])
        else:
            selecionadas = {
                next(q.id for q in candidatas if q.conceito_id == codigo)
                for codigo in CHEFOES[encontro_id].conceitos
            }
            vagas = 10 - len(selecionadas)
            restantes = [q.id for q in candidatas if q.id not in selecionadas]
            selecionadas.update(restantes[:vagas])
        return tuple(q for q in candidatas if q.id in selecionadas)
