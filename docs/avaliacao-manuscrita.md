# Avaliação de resoluções manuscritas

Na correção manual, o aplicador inspeciona a foto e consulta a rubrica da questão no mesmo dispositivo. Com `OPENAI_API_KEY` configurada, a opção de IA usa a API da OpenAI para produzir a leitura e o parecer estruturados. Nos dois casos, as regras locais da questão definem como o parecer afeta o progresso.

## Resultado pedagógico e efeito no combate

| Estado | Evidência | Pontos diagnósticos | Acerto no combate |
| --- | --- | --- | --- |
| `completo` | O resultado e os componentes pedidos estão corretos, com evidência suficiente. | 2 | Sim |
| `parcial` | O registro tem evidência relevante, como uma estratégia válida com erro de cálculo ou um resultado correto com justificativa incompleta. | 1 | Não |
| `incorreto` | O erro compromete a ideia avaliada ou o registro legível está em branco. | 0 | Não |
| `reenvio` | A imagem está ilegível, cortada, ambígua, abaixo da confiança mínima ou pertence a outra questão. | — | Questão pendente |

Em `parcial`, `resultado_correto` pode ser verdadeiro quando o valor está correto e falta um elemento exigido. Os pontos diagnósticos servem à interpretação pedagógica. O jogo consulta `Avaliacao.correta` para contabilizar acertos inteiros. `None` indica **reenvio da mesma questão**.

## Como integrar

1. Monte `ReferenciaAvaliacao` com o ID, a resposta e o critério de procedimento do banco. Defina `forma_numerica` somente se a questão explicitar uma comparação de valores simples. Habilite `aceita_resposta_direta` quando o enunciado permitir uma resposta curta por si só.
2. Use `RegistroManuscrito` para registrar o que a leitura da foto sustentou. Marque `AMBIGUA` quando houver respostas finais conflitantes e o registro da correção estiver incerto. Marque `em_branco=True` somente se a imagem inteira estiver legível e não houver tentativa. A confiança mínima padrão para o protótipo é `0.8`, ajustável em `AvaliadorLocal`. Uma leitura manual confirmada pode usar `1.0`.
3. Questões com desenho, justificativa, unidade, várias partes ou mais de um conceito precisam de `ParecerProcedimento` fundamentado na rubrica. Ao receber `RevisaoNecessaria`, mantenha a questão pendente para o revisor. Conferir todos os componentes faz parte da correção. Use métodos matematicamente equivalentes e classifique erros de cálculo e conceituais quando o registro oferecer evidência.
4. O motor recebe uma `Avaliacao`. Ao receber dados externos, `Avaliacao.de_dict` valida o formato e rejeita campos estranhos, como dano, dificuldade e conceito. O motor obtém os metadados da questão a partir do banco. Registre nos passos apenas observações pedagógicas relevantes.

## Comparação das abordagens

| Caso de referência sintético | Comparação de valor transcrito | Revisão do procedimento |
| --- | --- | --- |
| `2/4`, `0,50` e `50 %` em questão que aceita um valor equivalente a `1/2` | Aprova as três formas por igualdade exata. | Confere uma justificativa se ela for pedida em outro item. |
| `2/4` quando a questão pede fração irredutível | Confirma a igualdade do valor e identifica a forma pendente. | Verifica a justificativa e retorna resultado parcial se houver evidência relevante. |
| Estratégia de simplificação válida com resultado `1/3` | Detecta a divergência do valor. | Distingue erro de cálculo de erro conceitual e atribui o estado adequado. |
| Desenho e operação em questão integradora | Encaminha para revisão. | Confere cada componente segundo a rubrica da questão. |
| Foto com parte da conta fora do quadro ou resposta final ambígua | Mantém o item pendente a partir do estado de leitura. | Solicita reenvio com orientação de enquadramento. |

O comparador usa frações exatas para inteiros, decimais com vírgula, frações simples e porcentagens. O fluxo automático pede outra foto quando a leitura não permite avaliar o procedimento. Os testes simulam a API com exemplos sintéticos. A confiabilidade do modelo para o uso em sala deve ser medida com uma amostra representativa de resoluções.
