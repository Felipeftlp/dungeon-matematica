using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using Windows.Foundation;
using Windows.Media.MediaProperties;
using Windows.Media.SpeechSynthesis;
using Windows.Media.Transcoding;
using Windows.Storage.Streams;

public class Segmento {
    public string fala { get; set; }
}

public class VideoLicao {
    public string id { get; set; }
    public string voz { get; set; }
    public double ritmo { get; set; }
    public Segmento[] segmentos { get; set; }
}

internal static class CodificarVideos {
    private static async Task<T> Aguardar<T>(IAsyncOperation<T> operacao) {
        while (operacao.Status == AsyncStatus.Started)
            await Task.Delay(20);
        return operacao.GetResults();
    }

    private static int Main(string[] args) {
        try {
            if (args.Length != 2 || (args[1] != "audio" && args[1] != "video"))
                throw new ArgumentException("Use CodificarVideos <pasta de producao> <audio|video>.");
            Executar(Path.GetFullPath(args[0]), args[1]).GetAwaiter().GetResult();
            return 0;
        } catch (Exception erro) {
            Console.Error.WriteLine(erro);
            return 1;
        }
    }

    private static async Task Executar(string pasta, string etapa) {
        var plano = new JavaScriptSerializer().Deserialize<VideoLicao[]>(File.ReadAllText(Path.Combine(pasta, "plano.json")));
        foreach (var video in plano) {
            if (!System.Text.RegularExpressions.Regex.IsMatch(video.id, @"^(?:C(?:[1-9]|1[0-5])|M[1-3])$"))
                throw new InvalidDataException("Modulo ou fase invalido.");
            var local = Path.Combine(pasta, video.id);
            if (etapa == "audio")
                await GravarAudio(local, video);
            else
                await Renderizar(local, video.id);
        }
    }

    private static async Task GravarAudio(string local, VideoLicao video) {
        using (var narrador = new SpeechSynthesizer()) {
            narrador.Voice = SpeechSynthesizer.AllVoices.First(v => v.Language == "pt-BR" && v.DisplayName == video.voz);
            narrador.Options.SpeakingRate = video.ritmo;
            for (int indice = 0; indice < video.segmentos.Length; indice++) {
                using (var voz = await Aguardar(narrador.SynthesizeTextToStreamAsync(video.segmentos[indice].fala)))
                using (var entrada = new DataReader(voz.GetInputStreamAt(0))) {
                    var dados = new byte[checked((int)voz.Size)];
                    await Aguardar(entrada.LoadAsync((uint)dados.Length));
                    entrada.ReadBytes(dados);
                    File.WriteAllBytes(Path.Combine(local, indice + ".wav"), dados);
                }
            }
        }
        Console.WriteLine(video.id + " voz");
    }

    private static async Task Renderizar(string local, string id) {
        var perfil = MediaEncodingProfile.CreateMp4(VideoEncodingQuality.Vga);
        perfil.Video.Width = 640;
        perfil.Video.Height = 360;
        perfil.Video.Bitrate = 36000;
        perfil.Video.FrameRate.Numerator = 12;
        perfil.Video.FrameRate.Denominator = 1;
        perfil.Audio.ChannelCount = 1;
        perfil.Audio.SampleRate = 44100;
        perfil.Audio.Bitrate = 32000;
        var transcodificador = new MediaTranscoder { HardwareAccelerationEnabled = false };
        var destino = Path.Combine(local, "video.mp4");
        using (var origem = new InMemoryRandomAccessStream())
        using (var saida = new InMemoryRandomAccessStream()) {
            using (var escritor = new DataWriter(origem)) {
                escritor.WriteBytes(File.ReadAllBytes(Path.Combine(local, "video.avi")));
                await Aguardar(escritor.StoreAsync());
                escritor.DetachStream();
            }
            origem.Seek(0);
            var preparado = await Aguardar(transcodificador.PrepareStreamTranscodeAsync(origem, saida, perfil));
            if (!preparado.CanTranscode)
                throw new InvalidDataException(id + ": " + preparado.FailureReason);
            var render = preparado.TranscodeAsync();
            while (render.Status == AsyncStatus.Started)
                await Task.Delay(50);
            render.GetResults();
            using (var leitor = new DataReader(saida.GetInputStreamAt(0))) {
                var dados = new byte[checked((int)saida.Size)];
                await Aguardar(leitor.LoadAsync((uint)dados.Length));
                leitor.ReadBytes(dados);
                File.WriteAllBytes(destino, dados);
            }
        }
        Console.WriteLine(id + " MP4: " + new FileInfo(destino).Length + " bytes");
    }
}
