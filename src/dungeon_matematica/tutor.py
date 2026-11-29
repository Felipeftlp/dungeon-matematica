from typing import TYPE_CHECKING

from dungeon_matematica.avaliacao import Avaliacao
from dungeon_matematica.catalogo import CONCEITOS

if TYPE_CHECKING:
    from dungeon_matematica.aluno import ModeloAluno
    from dungeon_matematica.banco import Questao


def orientar(
    aluno: "ModeloAluno",
    questao: "Questao",
    avaliacao: Avaliacao,
    proxima_id: str | None,
    *,
    derrota: bool = False,
) -> dict:
    if avaliacao.correta is None:
        return {
            "acao": "reenviar",
            "mensagem": "Envie outra foto nítida da mesma questão, com todo o seu registro.",
            "proxima_questao_id": questao.id,
            "revisar": [],
        }

    diagnostico = aluno.diagnostico(questao.conceito_id, questao.objetivo_id)
    evidencia = diagnostico.estatisticas
    revisar = []
    if evidencia.revisar or derrota:
        revisar.append(questao.conceito_id)
        revisar.extend(
            requisito.codigo
            for requisito in diagnostico.pre_requisitos_diretos
            if not requisito.dominio.dominado
        )

    if derrota:
        acao = "reforcar"
        mensagem = "Sua vida chegou a zero. Antes da próxima tentativa, revise este conteúdo."
    elif avaliacao.correta:
        acao = "continuar"
        mensagem = "Resposta correta!"
    else:
        acao = "explicar"
        mensagem = f"Confira como resolver esta questão. {avaliacao.motivo}"

    return {
        "acao": acao,
        "mensagem": mensagem,
        "explicacao": None if avaliacao.correta else questao.resolucao_explicada,
        "proxima_questao_id": proxima_id,
        "revisar": [
            {"conceito_id": codigo, "nome": CONCEITOS[codigo].nome}
            for codigo in revisar
        ],
    }
