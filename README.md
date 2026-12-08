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

Abra [http://127.0.0.1:8000](http://127.0.0.1:8000) no Chrome ou Edge para jogar com som. Para retomar a viagem, use o mesmo pseudônimo e banco. O modo aventura salva em `dungeon-aventura.sqlite3` no diretório atual. Use `--porta` para mudar a porta, `--db` para escolher outro arquivo e Ctrl+C para sair.

## Ativar a correção de fotos por IA

Na raiz do projeto, crie o arquivo `.env` ou acrescente esta linha ao arquivo que você já usa para a ElevenLabs:

```dotenv
OPENAI_API_KEY=sua_chave_da_api_da_openai
```

Inicie ou reinicie o servidor com o comando da seção **Executar**. Ao selecionar uma foto da resolução, clique em **Corrigir foto com IA**. O jogo usa `gpt-4.1-mini` para ler a imagem e avaliar o raciocínio pela rubrica da questão. A correção por IA está disponível na aventura e no modo manuscrito. A API é cobrada na conta vinculada à chave.

Esse botão envia a foto à API da OpenAI. O jogo guarda o parecer e o progresso no SQLite. Se a foto estiver ilegível, o jogo pede outra sem descontar um acerto ou ponto de vida. Caso o serviço fique indisponível, a mesma questão fica aberta para tentar novamente ou recorrer ao aplicador.

## Campanha do Livro das Rotas

O reino perdeu os três selos do Livro das Rotas. O jogador começa na Cidadela de Pedralume e usa a matemática para reabrir caminhos e levar suprimentos à feira.

| Capítulo | O que o jogador aprende |
| --- | --- |
| Cidadela de Pedralume | Valor posicional, quatro operações e expressões numéricas (C1–C6) |
| Porto das Marés | Representação, equivalência, comparação e fração de uma quantidade, além da escrita decimal (C7–C11) |
| Feira das Três Torres | Porcentagens, conversões, descontos e acréscimos (C12–C15) |

1. Clique em **Iniciar jogo** para abrir o mapa ilustrado do reino.
2. Escolha a Cidadela de Pedralume para abrir o vídeo de apresentação. Use **Ver fases** para encontrar C1, a única fase disponível no início. Cada nova fase abre quando todos os seus pré-requisitos no [grafo curricular](docs/grafo-curriculo.md) são concluídos. O Porto das Marés abre após C1 e C5, e a Feira das Três Torres após C11. Você pode voltar ao mapa e trocar entre destinos liberados sem perder o progresso.
3. Escolha uma fase liberada para abrir o vídeo do conceito. Depois, avance para os exemplos resolvidos e a prática guiada.
4. Resolva as **cinco atividades** da avaliação e leia a explicação depois de cada resposta. Você vai completar frases, ordenar cartões, montar cálculos com fichas ou digitação e apontar a linha errada de uma resolução. Na última atividade, digite a resposta ou use **Responder com foto**. Quatro acertos concluem a fase. Ao concluir todas as fases de um capítulo, receba o selo da região.

Para responder com foto, resolva no papel e selecione uma imagem JPG, PNG ou WebP de até 10 MB. Com a IA habilitada, selecione **Corrigir foto com IA** ou **Apresentar ao aplicador**. No fluxo manual, o aplicador usa **Abrir correção** no mesmo dispositivo, e a imagem fica na memória do navegador enquanto a questão está aberta.

O player tenta iniciar os vídeos com som quando a tela abre. Se o navegador bloquear a reprodução automática, use o botão de reprodução. Os 18 vídeos têm legendas e transcrição em português brasileiro e acompanham o pacote Python. As cenas foram geradas no Google Flow e as vozes com [ElevenLabs](https://elevenlabs.io/). O formato de missões com guias e atividades tem como referência o [AI Quests do Google Research](https://research.google/ai-quests/intl/en_us).

## Modo manuscrito acompanhado

Para abrir a interface de batalha com questões resolvidas no papel, use:

```sh
python -m dungeon_matematica web --modo manuscrito --aluno demo
```

O modo manuscrito usa `dungeon-local.sqlite3`. Entre em uma sala, resolva no papel e escolha uma foto JPG, PNG ou WebP de até 10 MB. Use a correção por IA ou entregue a foto ao aplicador. O tutor também pode sugerir uma atividade de reforço.

Os painéis mostram os pontos de vida, o progresso da tentativa, o domínio por conceito e os selos das salas concluídas. Os selos representam as conclusões registradas no SQLite. O jogo preserva o HP e a questão ativa ao reabrir a sessão. Se a página for recarregada antes da correção, selecione a foto novamente.

Na correção manual, a foto fica no navegador, e o aplicador consulta a resposta e a rubrica no mesmo dispositivo. O SQLite guarda o parecer, o progresso e o histórico também quando o aluno escolhe a correção por IA.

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

## Regras de combate no modo manuscrito

A fase tem cinco questões e exige quatro acertos. O chefão tem dez questões, exige sete acertos no total e, por padrão, 60% de acertos em cada conceito avaliado naquela tentativa. A API também oferece o critério `historico`, com pelo menos três acertos nas últimas cinco respostas válidas de cada conceito.

O protótipo começa com 3 pontos de vida nas fases e 5 nos chefões. Cada erro retira 1 ponto de vida do jogador e cada acerto retira 1 do monstro. A tentativa continua até registrar todas as respostas válidas ou até o jogador ficar sem vida. Nesse caso, o jogo recomenda conteúdos para revisão e preserva a aprendizagem registrada.

Consulte o [protocolo de avaliação](docs/avaliacao-manuscrita.md) para os critérios de correção e o [documento de arquitetura](docs/arquitetura.md) para a persistência e o tratamento de dados.

Para atualizar a narração ou remontar os vídeos do Google Flow com os áudios existentes, consulte a [produção dos vídeos das lições](docs/producao-videos.md).
