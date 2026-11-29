# Produção dos vídeos das lições

Cada vídeo tem três cenas ilustradas, exemplos na tela e locução sintética em português brasileiro. A fonte das falas e dos exemplos é [videos-licoes.json](../src/dungeon_matematica/dados/videos-licoes.json). As legendas WebVTT seguem o tempo da locução. A transcrição que aparece no jogo vem das mesmas falas.

O jogo usa os MP4, as capas JPEG e as legendas já versionados em `src/dungeon_matematica/expedicao/midia`. A geração a seguir serve para manter esses arquivos.

## Regenerar os clipes no Windows

A produção usa Python com Pillow, as fontes Segoe UI e Georgia, Windows SDK e as vozes em português brasileiro Microsoft Maria e Microsoft Daniel. Abra o PowerShell na raiz do projeto e crie uma pasta de trabalho.

```powershell
$trabalho = Join-Path $PWD 'build\videos-licoes'
python tools/renderizar-licoes.py preparar $trabalho
```

Compile `tools/CodificarVideos.cs` como um executável .NET Framework para Windows. Use as referências `Windows.Foundation.UniversalApiContract.winmd` e `Windows.Foundation.FoundationContract.winmd` do Windows SDK e `System.Web.Extensions.dll` e `System.Runtime.dll` do Framework. Salve o executável como `build\CodificarVideos.exe`.

```powershell
.\build\CodificarVideos.exe $trabalho audio
python tools/renderizar-licoes.py montar $trabalho
.\build\CodificarVideos.exe $trabalho video
python tools/renderizar-licoes.py publicar $trabalho
```

Confira os clipes de cada fase, as legendas e o início da avaliação na interface. A reprodução usa MP4 com H.264 e AAC, controles nativos e `preload="none"`. A página disponibiliza a transcrição ao lado do player.
