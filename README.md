# Dungeon Matemática

Dungeon Matemática é um Sistema Tutor Inteligente de Matemática Básica para estudantes do 6º e 7º anos. A campanha usa fases de RPG para ensinar operações fundamentais, frações e porcentagens. O progresso na campanha e o domínio matemático são medidos separadamente.

## Executar

Requer Python 3.11 ou superior. Crie um ambiente virtual e ative-o.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

No Linux ou macOS, use `source .venv/bin/activate` para ativar o ambiente. Instale o pacote e execute o catálogo e os testes.

```sh
python -m pip install -e .
python -m dungeon_matematica
python -m unittest discover -s tests -v
```

## Conteúdo e modelo do aluno

- O [grafo curricular](docs/grafo-curriculo.md) tem 15 conceitos, 17 pré-requisitos diretos e referências à BNCC e ao currículo do Rio Grande do Norte.
- O [banco cadastrado](src/dungeon_matematica/dados/banco.json) inclui 390 questões com enunciado, solução e rubrica. São 300 questões de fase e 90 de chefão. A seleção prioriza questões inéditas e respeita as cotas de dificuldade das fases e a cobertura conceitual dos chefões.
- O aluno começa com zero em todos os conceitos. O domínio exige pelo menos 70 pontos e acertos nas dificuldades média e difícil. A política padrão soma pontos no primeiro acerto de cada questão. Repetições válidas continuam servindo de evidência para o diagnóstico.

## Demonstração jogável

Use um pseudônimo local para iniciar ou retomar uma sessão.

```sh
python -m dungeon_matematica jogar --db dungeon-local.sqlite3 --aluno demo
```

O estudante resolve a questão à mão. O aplicador confere o registro com a rubrica em uma etapa separada da demonstração. Uma foto ilegível gera pedido de reenvio da mesma questão. Respostas incorretas ou parciais recebem explicação e dão lugar a uma nova questão. A leitura humana e a comparação numérica de transcrições estão descritas no [protocolo de avaliação](docs/avaliacao-manuscrita.md).

A fase tem cinco questões e exige quatro acertos. O chefão tem dez questões, exige sete acertos no total e, por padrão, 60% de acertos em cada conceito avaliado naquela tentativa. A API também oferece o critério `historico`, com pelo menos três acertos nas últimas cinco respostas válidas de cada conceito. O [documento de arquitetura](docs/arquitetura.md) descreve a persistência e o tratamento de dados.

O protótipo começa com 3 pontos de vida nas fases e 5 nos chefões. Cada erro retira 1 ponto de vida do jogador e cada acerto retira 1 do monstro. A tentativa continua até registrar todas as respostas válidas ou até o jogador ficar sem vida. Nesse caso, o jogo recomenda conteúdos para revisão e preserva a aprendizagem registrada.
