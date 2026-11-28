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
