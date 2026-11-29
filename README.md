# Dungeon Matemática

Dungeon Matemática é um Sistema Tutor Inteligente de Matemática Básica para estudantes do 6º e 7º anos. A campanha usa fases de RPG para ensinar operações fundamentais, frações e porcentagens. O progresso na campanha e o domínio matemático são medidos separadamente.

## Executar

Requer Python 3.11 ou superior. Crie um ambiente virtual e ative-o.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

No Linux ou macOS, use `source .venv/bin/activate` para ativar o ambiente. Instale o pacote e inicie a interface.

```sh
python -m pip install -e .
python -m dungeon_matematica web --aluno demo
```

Abra [http://127.0.0.1:8000](http://127.0.0.1:8000). O servidor usa o arquivo `dungeon-local.sqlite3` no diretório atual. Para retomar a partida, inicie com o mesmo pseudônimo e banco. Use `--porta` para mudar a porta, `--db` para escolher outro arquivo e Ctrl+C para sair.

## Jogar no navegador

1. No mapa, entre em uma sala disponível. O jogo começa em C1.
2. Resolva a questão no papel, fotografe a resolução inteira e selecione uma imagem JPG, PNG ou WebP de até 10 MB.
3. Selecione **Enviar para correção**. No mesmo navegador, o aplicador abre a correção, confere a foto e registra o resultado.
4. Leia o feedback do tutor. Se a foto precisar de reenvio, a mesma questão fica disponível. Quando o tutor sugerir reforço, escolha um conceito para praticar.

Os painéis mostram os pontos de vida, o progresso da tentativa, o domínio por conceito e os selos das salas concluídas. Os selos representam as conclusões registradas no SQLite. O jogo preserva o HP e a questão ativa ao reabrir a sessão. Se a página for recarregada antes da correção, selecione a foto novamente.

A foto fica na memória do navegador durante a correção. O servidor local recebe o resultado da avaliação, e o SQLite guarda o progresso e o histórico. A correção é humana. O ambiente foi feito para demonstração acompanhada no mesmo dispositivo, com acesso do aplicador à resposta e à rubrica.

## Conteúdo e modelo do aluno

- O [grafo curricular](docs/grafo-curriculo.md) tem 15 conceitos, 17 pré-requisitos diretos e referências à BNCC e ao currículo do Rio Grande do Norte.
- O [banco cadastrado](src/dungeon_matematica/dados/banco.json) inclui 390 questões com enunciado, solução e rubrica. São 300 questões de fase e 90 de chefão. A seleção prioriza questões inéditas e respeita as cotas de dificuldade das fases e a cobertura conceitual dos chefões.
- O aluno começa com zero em todos os conceitos. O domínio exige pelo menos 70 pontos e acertos nas dificuldades média e difícil. A política padrão soma pontos no primeiro acerto de cada questão. Repetições válidas continuam servindo de evidência para o diagnóstico.

## Catálogo, terminal e testes

O modo terminal pode retomar a mesma partida quando usa o mesmo arquivo e pseudônimo.

```sh
python -m dungeon_matematica
python -m dungeon_matematica jogar --db dungeon-local.sqlite3 --aluno demo
python -m unittest discover -s tests -v
```

## Regras da campanha

A fase tem cinco questões e exige quatro acertos. O chefão tem dez questões, exige sete acertos no total e, por padrão, 60% de acertos em cada conceito avaliado naquela tentativa. A API também oferece o critério `historico`, com pelo menos três acertos nas últimas cinco respostas válidas de cada conceito.

O protótipo começa com 3 pontos de vida nas fases e 5 nos chefões. Cada erro retira 1 ponto de vida do jogador e cada acerto retira 1 do monstro. A tentativa continua até registrar todas as respostas válidas ou até o jogador ficar sem vida. Nesse caso, o jogo recomenda conteúdos para revisão e preserva a aprendizagem registrada.

Consulte o [protocolo de avaliação](docs/avaliacao-manuscrita.md) para os critérios de correção e o [documento de arquitetura](docs/arquitetura.md) para a persistência e o tratamento de dados.
