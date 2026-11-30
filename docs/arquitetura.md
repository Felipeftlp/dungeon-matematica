# Arquitetura e persistência da dungeon

A primeira integração usa uma interface de linha de comando em Python, o banco de questões cadastrado no pacote e um arquivo SQLite local. O motor recebe a avaliação estruturada da resposta, aplica as regras do jogo e devolve ao tutor o resultado e a próxima ação. O fluxo de correção está documentado em [Avaliação manuscrita](avaliacao-manuscrita.md).

## Componentes e responsabilidades

| Componente | Responsabilidade |
| --- | --- |
| Catálogo e banco de questões | Fornecem o grafo, os objetivos, os enunciados e as rubricas. |
| Avaliador local | Usa a transcrição e a revisão orientada pela rubrica para produzir uma avaliação estruturada. |
| Modelo do aluno | Mantém domínio e evidências por conceito e apresenta estatísticas por objetivo. |
| Motor e tutor | Mantêm a tentativa, o HP e o progresso, e orientam a próxima atividade. |
| Repositório SQLite | Guarda comandos e recibos por aluno e reconstrói a sessão após reabrir a aplicação. |

## Restauração e idempotência

O repositório grava cada comando válido com sua ordem, data em UTC e recibo. Ao reabrir, reaplica os comandos na ordem original. A seleção determinística permite recuperar a questão atual, as respostas, o HP, o domínio e as etapas concluídas. O aprendizado do aliado usa uma tabela independente por aluno e aliado. A tabela guarda somente a pontuação de aprendizado, e as regras de treinamento e recrutamento pertencem à entrega do aliado.

Um comando é identificado pelo par de aluno e ID. Uma repetição com o mesmo conteúdo devolve o recibo original. Uma tentativa de usar o mesmo identificador com outro conteúdo é rejeitada. A nova submissão da foto usa um ID novo. O reenvio por falha de comunicação usa o ID original e preserva o conteúdo.

O SQLite reserva a escrita durante a consulta de idempotência, a reconstrução e a gravação do evento. Um comando inválido é revertido integralmente. O número da versão do esquema e das regras e a assinatura SHA-256 do banco validam a compatibilidade antes de reaplicar o histórico. Uma versão incompatível é rejeitada e exige migração explícita para reaproveitar o arquivo.

A reconstrução percorre todo o histórico do aluno. Esse custo é adequado a sessões locais de pequeno porte. O próprio arquivo SQLite concentra o histórico e a tabela de aprendizado sem exigir a configuração de um servidor.

## Ciclo de vida dos dados

O `AvaliadorLocal` trabalha com a transcrição e o parecer do procedimento. Na revisão humana, a foto permanece no navegador. Na correção automática, o servidor lê a foto em memória e a envia à Responses API com o enunciado, a rubrica e a resposta de referência. O motor recebe o parecer estruturado, e a foto é descartada pelo jogo. Quando a foto está ilegível, cortada ou ambígua, o motor registra o pedido de reenvio e mantém a questão pendente.

Use um identificador local pseudônimo e registre no parecer apenas o conteúdo matemático necessário. O SQLite mantém o histórico de avaliações enquanto o arquivo existir. Em um piloto, o responsável pelos dados decide a retenção de fotos e do banco. A exclusão do histórico local implica descartar o arquivo e suas cópias conforme o prazo adotado.
