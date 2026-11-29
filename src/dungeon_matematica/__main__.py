from argparse import ArgumentParser
from pathlib import Path
from uuid import uuid4

from dungeon_matematica.avaliacao import (
    Avaliacao,
    AvaliadorLocal,
    EstadoLeitura,
    EvidenciaProcedimento,
    ParecerProcedimento,
    ReferenciaAvaliacao,
    RegistroManuscrito,
)
from dungeon_matematica.banco import BancoQuestoes, Questao
from dungeon_matematica.catalogo import CONCEITOS, MODULOS
from dungeon_matematica.persistencia import RepositorioSQLite


def mostrar_catalogo() -> None:
    print("Dungeon Matemática")
    print("Fase inicial: C1")
    for modulo in MODULOS:
        print(f"\n{modulo.nome}")
        for codigo in modulo.conceitos:
            print(f"  {codigo} — {CONCEITOS[codigo].nome}")


def _classificar(questao: Questao, avaliador: AvaliadorLocal) -> Avaliacao | None:
    print("\nCorreção local pelo aplicador")
    print(f"Referência: {questao.resposta}")
    print(f"Procedimento: {questao.rubrica['criterio_procedimento']}")
    referencia = ReferenciaAvaliacao(
        questao.id, questao.resposta, questao.rubrica["criterio_procedimento"],
    )
    opcoes = {
        "1": EvidenciaProcedimento.SUFICIENTE,
        "2": EvidenciaProcedimento.RELEVANTE,
        "3": EvidenciaProcedimento.INSUFICIENTE,
    }
    while True:
        escolha = input("1 Completo | 2 Parcial | 3 Incorreto | 4 Reenvio | S Sair: ").strip().lower()
        if escolha == "s":
            return None
        if escolha == "4":
            return avaliador.avaliar(
                referencia, RegistroManuscrito(questao.id, leitura=EstadoLeitura.ILEGIVEL),
            )
        if escolha in opcoes:
            correto = escolha == "1"
            if escolha == "2":
                correto = input("O resultado final está correto? [s/N] ").strip().lower() == "s"
            return avaliador.avaliar(
                referencia,
                RegistroManuscrito(questao.id),
                ParecerProcedimento(opcoes[escolha], resultado_correto=correto),
            )
        print("Escolha uma das opções.")


def jogar(caminho: Path, aluno: str) -> None:
    banco = BancoQuestoes.carregar()
    repo = RepositorioSQLite(caminho, banco)
    avaliador = AvaliadorLocal()
    print("Dungeon Matemática — demonstração com correção pelo aplicador")
    while True:
        estado = repo.estado(aluno)
        tentativa = estado["tentativa"]
        if tentativa is None or tentativa["questao"] is None:
            disponiveis = ", ".join(estado["disponiveis"])
            encontro = input(f"Encontros disponíveis ({disponiveis}). Digite o código ou S: ").strip().upper()
            if encontro == "S":
                return
            try:
                tentativa = repo.executar(
                    aluno, {"tipo": "iniciar", "id": uuid4().hex, "encontro_id": encontro},
                )["tentativa"]
            except ValueError as erro:
                print(erro)
                continue

        questao = tentativa["questao"]
        print(
            f"\n{tentativa['encontro_id']} — questão {tentativa['respondidas'] + 1}/{tentativa['total']}"
            f" | Vida {tentativa['hp_jogador']} | Monstro {tentativa['hp_monstro']}"
        )
        print(questao["enunciado"])
        print("Escreva sua resposta e o raciocínio usado. Fotografe o registro inteiro.")
        if input("Enter para abrir a correção, ou S para sair: ").strip().lower() == "s":
            return
        avaliacao = _classificar(banco.obter(questao["id"]), avaliador)
        if avaliacao is None:
            return

        resultado = repo.executar(
            aluno,
            {
                "tipo": "responder",
                "id": uuid4().hex,
                "tentativa_id": tentativa["id"],
                "questao_id": questao["id"],
                "avaliacao": avaliacao.para_dict(),
            },
        )
        feedback = resultado["feedback"]
        print(feedback["mensagem"])
        if feedback.get("explicacao"):
            print(feedback["explicacao"])
        if feedback["revisar"]:
            print("Conteúdos para rever:", ", ".join(item["nome"] for item in feedback["revisar"]))
        tentativa = resultado["tentativa"]
        if tentativa["questao"] is None:
            print(f"Tentativa encerrada ({tentativa['situacao']}).")


def main() -> None:
    parser = ArgumentParser(description="Sistema Tutor Inteligente Dungeon Matemática")
    subcomandos = parser.add_subparsers(dest="comando")
    demo = subcomandos.add_parser("jogar", help="Abrir uma sessão de demonstração local")
    demo.add_argument("--db", type=Path, default=Path("dungeon-local.sqlite3"))
    demo.add_argument("--aluno", default="local", help="Identificador local ou pseudônimo")
    web = subcomandos.add_parser("web", help="Abrir a interface local no navegador")
    web.add_argument("--db", type=Path, help="Arquivo SQLite (padrão conforme o modo)")
    web.add_argument("--aluno", default="local", help="Identificador local ou pseudônimo")
    web.add_argument("--porta", type=int, default=8000)
    web.add_argument("--modo", choices=("aventura", "manuscrito"), default="aventura")
    args = parser.parse_args()
    if args.comando == "jogar":
        try:
            jogar(args.db, args.aluno)
        except (EOFError, KeyboardInterrupt):
            print("\nSessão encerrada.")
    elif args.comando == "web":
        from dungeon_matematica.web import servir

        try:
            padrao = "dungeon-aventura.sqlite3" if args.modo == "aventura" else "dungeon-local.sqlite3"
            servir(args.db or Path(padrao), args.aluno, args.porta, modo=args.modo)
        except (OSError, OverflowError, ValueError) as erro:
            parser.error(str(erro))
    else:
        mostrar_catalogo()


if __name__ == "__main__":
    main()
