"""Validação, apresentação e correção das atividades do Livro das Rotas."""

import re
from unicodedata import category, normalize

from dungeon_matematica.avaliacao import FormaNumerica, _forma_aceita, _numero


PREENCHIMENTO = frozenset({"lacunas", "calculo", "resolucao"})
FORMATOS = frozenset({"texto", *(forma.value for forma in FormaNumerica)})
CAMPOS_PUBLICOS = ("tipo", "pergunta", "partes", "formatos", "fichas", "itens", "etapas")


def _textos(valor, minimo=1):
    return (
        isinstance(valor, list) and len(valor) >= minimo
        and all(isinstance(texto, str) and texto.strip() for texto in valor)
    )


def validar_pergunta(questao, *, pratica=False, quantidade_opcoes=None):
    campos = ("pergunta", "explicacao", "dica") if pratica else ("pergunta", "explicacao")
    if not all(isinstance(questao.get(campo), str) and questao[campo].strip() for campo in campos):
        raise ValueError("Enunciado ou explicação inválida na aventura.")

    tipo = questao.get("tipo", "alternativas")
    if tipo == "alternativas":
        opcoes, correta = questao.get("opcoes"), questao.get("correta")
        valida = (_textos(opcoes) and len(set(opcoes)) == len(opcoes) == quantidade_opcoes
                  and type(correta) is int and 0 <= correta < len(opcoes))
    elif tipo in PREENCHIMENTO:
        partes, formatos, respostas = (questao.get(chave) for chave in ("partes", "formatos", "respostas"))
        valida = (
            isinstance(partes, list) and all(isinstance(p, str) for p in partes)
            and _textos(formatos) and set(formatos) <= FORMATOS and len(partes) == len(formatos) + 1
            and isinstance(respostas, list) and len(respostas) == len(formatos)
            and all(_textos(var) for var in respostas)
        )
        if tipo == "calculo":
            valida = valida and _textos(questao.get("fichas"), 2)
            valida = valida and all(
                any(_equivale(ficha, valor, formato) for ficha in questao["fichas"] for valor in variantes)
                for variantes, formato in zip(respostas, formatos, strict=True)
            )
        if tipo == "resolucao":
            rubrica = questao.get("rubrica")
            valida = valida and not pratica and isinstance(rubrica, str) and bool(rubrica.strip())
        if valida:
            valida = all(_equivale(valor, valor, formato)
                         for variantes, formato in zip(respostas, formatos, strict=True) for valor in variantes)
    elif tipo in ("ordenacao", "erro"):
        valores = questao.get("itens" if tipo == "ordenacao" else "etapas")
        correta = questao.get("correta")
        valida = _textos(valores, 2) and len(valores) == len(set(valores))
        if valida and tipo == "ordenacao":
            indices = list(range(len(valores)))
            valida = _permutacao(correta, indices) and correta != indices
        elif valida:
            valida = type(correta) is int and 0 <= correta < len(valores)
    else:
        valida = False
    if not valida:
        raise ValueError(f"Atividade inválida: {questao['pergunta']}")


def apresentar_pergunta(questao, *, pratica=False):
    publica = {chave: questao[chave] for chave in CAMPOS_PUBLICOS if chave in questao}
    if "tipo" not in questao:
        publica["opcoes"] = questao["opcoes"]
    if pratica:
        publica["dica"] = questao["dica"]
    return publica


def _texto_normalizado(valor):
    simples = "".join(caractere for caractere in normalize("NFD", valor.casefold()) if category(caractere) != "Mn")
    return " ".join(simples.strip().rstrip(".!?").split())


def _escrita_numerica(valor):
    valor = valor.strip().replace("−", "-")
    if re.fullmatch(r"[+-]?[1-9][0-9]{0,2}(?:\.[0-9]{3})+(?:,[0-9]+)?", valor):
        return valor.replace(".", "")
    return valor.replace(".", ",")


def _equivale(resposta, esperada, formato):
    if formato == "texto":
        return _texto_normalizado(resposta) == _texto_normalizado(esperada)
    try:
        numero, forma = _numero(_escrita_numerica(resposta))
        referencia, _ = _numero(_escrita_numerica(esperada))
    except ValueError:
        return False
    return numero == referencia and _forma_aceita(FormaNumerica(formato), forma)


def _permutacao(resposta, indices):
    return (
        isinstance(resposta, list) and len(resposta) == len(indices)
        and all(type(posicao) is int for posicao in resposta) and sorted(resposta) == indices
    )


def corrigir_resposta(questao, dados):
    tipo = questao.get("tipo")
    resposta = dados.get("resposta")
    if tipo in PREENCHIMENTO:
        formatos = questao["formatos"]
        if (not isinstance(resposta, list) or len(resposta) != len(formatos)
                or not all(isinstance(valor, str) and 0 < len(valor.strip()) <= 80 for valor in resposta)):
            raise ValueError("Preencha todas as lacunas antes de conferir.")
        acertou = all(any(_equivale(valor, esperada, formato) for esperada in variantes)
                       for valor, variantes, formato in zip(resposta, questao["respostas"], formatos, strict=True))
        return acertou, {"resposta": [valor.strip() for valor in resposta]}
    if tipo == "ordenacao":
        if not _permutacao(resposta, list(range(len(questao["itens"])))):
            raise ValueError("Organize todos os itens sem repetições.")
        return resposta == questao["correta"], {"resposta": resposta}
    if tipo == "erro":
        if type(resposta) is not int or not 0 <= resposta < len(questao["etapas"]):
            raise ValueError("Marque a linha em que o cálculo está errado.")
        return resposta == questao["correta"], {"resposta": resposta}

    opcao = dados.get("opcao")
    if type(opcao) is not int or not 0 <= opcao < len(questao["opcoes"]):
        raise ValueError("Escolha uma das opções da pergunta.")
    return opcao == questao["correta"], {"opcao": opcao}
