# Produção dos vídeos das lições

Os três vídeos de abertura apresentam as missões dos módulos. Os 15 vídeos de fase ensinam os conceitos usados nas atividades. Cada clipe tem três cenas ilustradas e locução sintética em português brasileiro. As legendas WebVTT seguem o tempo das falas, que também aparecem na transcrição. [Roteiros dos vídeos](../src/dungeon_matematica/dados/videos-licoes.json).

O jogo usa os MP4, as capas JPEG e as legendas já versionados em `src/dungeon_matematica/expedicao/midia`. A geração a seguir serve para manter esses arquivos.

## Regenerar os clipes no Windows

A produção usa Python com Pillow, as fontes Segoe UI e Georgia e o Windows SDK. Abra o PowerShell na raiz do projeto e crie uma pasta de trabalho.

```powershell
$trabalho = Join-Path $PWD 'build\videos-licoes'
python tools/renderizar-licoes.py preparar $trabalho
```

Use `--somente-modulos` na etapa `preparar` para planejar apenas as três introduções, ou `--video C1` para trabalhar com um clipe.

Compile `tools/CodificarVideos.cs` como um executável .NET Framework para Windows. Use as referências `Windows.Foundation.UniversalApiContract.winmd` e `Windows.Foundation.FoundationContract.winmd` do Windows SDK e `System.Web.Extensions.dll` e `System.Runtime.dll` do Framework. Salve o executável como `build\CodificarVideos.exe`.

### Narração local no Windows

Esta etapa usa as vozes Microsoft Maria e Microsoft Daniel.

```powershell
.\build\CodificarVideos.exe $trabalho audio
```

### Narração com a ElevenLabs

Crie uma chave com acesso a Text to Speech e escolha uma voz para cada guia no painel da ElevenLabs. Copie os IDs das vozes. A chave fica na sessão do PowerShell e o script envia à API as falas do roteiro. [Chaves da ElevenLabs](https://elevenlabs.io/app/api/api-keys).

```powershell
$env:ELEVENLABS_API_KEY = [Net.NetworkCredential]::new(
    "", (Read-Host "Chave da ElevenLabs" -AsSecureString)
).Password
$mira = Read-Host "ID da voz da Mira"
$nilo = Read-Host "ID da voz do Nilo"
$lia = Read-Host "ID da voz da Lia"
python tools/narrar-elevenlabs.py $trabalho --mira $mira --nilo $nilo --lia $lia
```

Para uma primeira amostra, prepare `--video C1` em uma pasta de trabalho nova e rode apenas `python tools/narrar-elevenlabs.py $trabalho --mira $mira`. Você pode ouvir `C1\0.wav` nessa pasta. A geração usa créditos da ElevenLabs. Ao repetir o comando na mesma pasta, o script reutiliza as falas já geradas com o mesmo texto, voz e modelo.

Antes de distribuir áudios gerados no plano gratuito, confira as condições de uso não comercial e atribuição no título. [Regras de publicação da ElevenLabs](https://elevenlabs.io/docs/pt/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform).

### Montagem e publicação

Depois que a geração de todas as falas do plano terminar, monte os clipes. A duração dos WAVs determina os tempos das legendas.

```powershell
python tools/renderizar-licoes.py montar $trabalho
.\build\CodificarVideos.exe $trabalho video
python tools/renderizar-licoes.py publicar $trabalho
```

Confira as introduções, os vídeos de fase, as legendas e o início da avaliação. A reprodução usa MP4 com H.264 e AAC e controles nativos. O player aparece ao abrir o módulo ou a fase e tenta iniciar a reprodução com som. A transcrição fica abaixo do vídeo.
