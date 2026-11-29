# Produção dos vídeos das lições

Os três vídeos de abertura apresentam as missões dos módulos. Os 15 vídeos de fase ensinam os conceitos usados nas atividades. Cada clipe tem três cenas ilustradas e locução sintética em português brasileiro. As legendas WebVTT seguem o tempo das falas, que também aparecem na transcrição. [Roteiros dos vídeos](../src/dungeon_matematica/dados/videos-licoes.json).

O jogo usa os MP4, as capas JPEG e as legendas já versionados em `src/dungeon_matematica/expedicao/midia`. A geração a seguir serve para manter esses arquivos.

## Regenerar os clipes no Windows

A produção usa Python com Pillow, as fontes Segoe UI e Georgia, Windows SDK e as vozes em português brasileiro Microsoft Maria e Microsoft Daniel. Abra o PowerShell na raiz do projeto e crie uma pasta de trabalho.

```powershell
$trabalho = Join-Path $PWD 'build\videos-licoes'
python tools/renderizar-licoes.py preparar $trabalho
```

Para planejar somente as três introduções, execute `python tools/renderizar-licoes.py preparar $trabalho --somente-modulos`.

Compile `tools/CodificarVideos.cs` como um executável .NET Framework para Windows. Use as referências `Windows.Foundation.UniversalApiContract.winmd` e `Windows.Foundation.FoundationContract.winmd` do Windows SDK e `System.Web.Extensions.dll` e `System.Runtime.dll` do Framework. Salve o executável como `build\CodificarVideos.exe`.

```powershell
.\build\CodificarVideos.exe $trabalho audio
python tools/renderizar-licoes.py montar $trabalho
.\build\CodificarVideos.exe $trabalho video
python tools/renderizar-licoes.py publicar $trabalho
```

Confira as introduções, os vídeos de fase, as legendas e o início da avaliação. A reprodução usa MP4 com H.264 e AAC e controles nativos. O player aparece ao abrir o módulo ou a fase e tenta iniciar a reprodução com som. A transcrição fica abaixo do vídeo.
