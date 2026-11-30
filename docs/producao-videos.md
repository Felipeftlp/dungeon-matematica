# Produção dos vídeos das lições

Os três vídeos de abertura apresentam as missões e os 15 vídeos de fase mostram pistas para as atividades. Cada vídeo tem três cenas com ambiência e falas do guia. Os roteiros definem as pistas na tela e os diálogos em português brasileiro. [Roteiros dos vídeos](../src/dungeon_matematica/dados/videos-licoes.json).

## Montar as tomadas do Google Flow

Depois de instalar as dependências de produção e gerar as falas com a ElevenLabs, salve três MP4 em cada pasta de vídeo. Por exemplo, `build/tomadas-flow/C7/1.mp4`, `2.mp4` e `3.mp4`. Para o C1, use as tomadas já corrigidas com 247 e 274 nas placas.

```powershell
python tools/produzir-videos.py --usar-audios-existentes --tomadas-flow build/tomadas-flow
```

O comando usa os áudios `0.wav`, `1.wav` e `2.wav` de cada pasta em `build/videos-elevenlabs`, ajusta a duração de cada tomada à fala, acrescenta os exemplos matemáticos e publica o MP4, a capa e as legendas em `src/dungeon_matematica/expedicao/midia`. Use `--video C7` para montar apenas esse vídeo. A montagem com áudios existentes dispensa chamadas à ElevenLabs. Para jogar, siga o passo a passo do [README](../README.md).

## Gerar com a ElevenLabs

Na raiz do projeto, instale as ferramentas de produção no mesmo ambiente Python que usa para jogar.

```powershell
python -m pip install -e ".[producao]"
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

Crie o `.env` com o comando acima apenas na primeira configuração. Preencha `ELEVENLABS_API_KEY=` com sua chave de Text to Speech. A produção já define o modelo e as vozes de Mira, Nilo e Lia. O `.env` fica fora do Git. [Painel de chaves da ElevenLabs](https://elevenlabs.io/app/api/api-keys).

Gere primeiro um clipe para experimentar a voz da Mira.

```powershell
python tools/produzir-videos.py --video C1
```

Para as três introduções e todas as fases, execute o comando sem o filtro.

```powershell
python tools/produzir-videos.py
```

O comando prepara as capas, sintetiza as falas, monta as cenas com áudio, sincroniza as legendas e grava os MP4 no jogo. A produção salva cada fala em cache em `build/videos-elevenlabs`. Rodar novamente com o mesmo texto, voz e modelo reaproveita a fala. A API usa os créditos da sua conta durante a geração. O jogo reproduz os arquivos locais.

Os padrões usam vozes Infinity da Voice Library. A ElevenLabs pode bloquear essas vozes pela API no plano gratuito. Quando o serviço informa que a voz padrão foi bloqueada, o script tenta uma voz própria ou padrão disponível na conta. A consulta à lista de vozes exige permissão de leitura de vozes na chave. [Vozes da ElevenLabs](https://elevenlabs.io/docs/overview/capabilities/voices).

Para escolher uma voz própria, abra **Voices → My Voices → Add a new voice → Voice Design**. Salve a voz, copie o ID em **My Voices** e passe `--mira ID`, `--nilo ID` ou `--lia ID` no comando de produção. Por exemplo, `python tools/produzir-videos.py --video C1 --mira ID_DA_VOZ`. [Voice Design](https://elevenlabs.io/docs/eleven-creative/voices/voice-design).

Se aparecer `insufficient_credits` ou `quota_exceeded`, confira o saldo da conta e o limite da chave. A produção para nesse caso.

Antes de distribuir áudios gerados no plano gratuito, confira as condições de uso não comercial e atribuição no título. [Regras de publicação da ElevenLabs](https://elevenlabs.io/docs/pt/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform).

## Gerar com vozes locais no Windows

As prévias incluídas no repositório usam as vozes Microsoft Maria e Microsoft Daniel. A produção local usa Python com Pillow e o Windows SDK. Compile `tools/CodificarVideos.cs` como executável .NET Framework com `Windows.Foundation.UniversalApiContract.winmd`, `Windows.Foundation.FoundationContract.winmd`, `System.Web.Extensions.dll` e `System.Runtime.dll`. Salve como `build\CodificarVideos.exe`.

```powershell
$trabalho = Join-Path $PWD 'build/videos-locais'
python tools/renderizar-licoes.py preparar $trabalho
.\build\CodificarVideos.exe $trabalho audio
python tools/renderizar-licoes.py montar $trabalho
.\build\CodificarVideos.exe $trabalho video
python tools/renderizar-licoes.py publicar $trabalho
```

Use `--somente-modulos` ou `--video C1` na etapa `preparar` para selecionar parte da campanha. A duração de cada WAV determina a duração da cena e da legenda.
