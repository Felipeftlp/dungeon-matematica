"use strict";

const ui = {
  cena: document.querySelector("#cena"),
  aviso: document.querySelector("#aviso"),
  recarregar: document.querySelector("#recarregar"),
  progresso: document.querySelector("#progresso-geral"),
  progressoSelos: document.querySelector("#progresso-selos"),
  atividade: document.querySelector("#atividade"),
};

let estado;
let tela = "inicio";
let moduloAtivo;
let aguardando = false;
let selecao;
let mostrarDica = false;
const temaCapitulo = {
  M1: { classe: "pedralume", icone: "♜" },
  M2: { classe: "mares", icone: "⚓" },
  M3: { classe: "torres", icone: "✺" },
};

function criar(tag, classe, texto) {
  const elemento = document.createElement(tag);
  if (classe) elemento.className = classe;
  if (texto !== undefined && texto !== null) elemento.textContent = String(texto);
  return elemento;
}

function botao(texto, classe, executar) {
  const controle = criar("button", `botao ${classe}`, texto);
  controle.type = "button";
  controle.addEventListener("click", executar);
  return controle;
}

function exibirAviso(texto = "") {
  ui.aviso.textContent = texto;
  ui.aviso.hidden = !texto;
}

function focar(id) {
  const elemento = document.getElementById(id);
  if (elemento) elemento.focus();
}

function tituloTela(texto, nivel = "h1") {
  const titulo = criar(nivel, "titulo-cena", texto);
  titulo.id = "titulo-cena";
  titulo.tabIndex = -1;
  return titulo;
}

function irPara(destino) {
  if (aguardando) return;
  tela = destino;
  exibirAviso();
  renderizar();
  focar("titulo-cena");
}

function abrirModulo(modulo) {
  if (aguardando || !modulo.liberado) return;
  moduloAtivo = modulo.id;
  irPara("introducao");
}

function abrirFase(id) {
  if (id === estado.fase.id) irPara("video-fase");
  else enviar("escolher", { fase: id });
}

function renderizarInicio() {
  const abertura = criar("section", "abertura");
  const conteudo = criar("div", "abertura-conteudo");
  conteudo.append(
    tituloTela("Livro das Rotas"),
    criar("p", "abertura-ambientacao", "Explore o reino, recupere os três selos e reabra os caminhos entre a cidadela, o porto e a feira."),
    botao("Iniciar jogo", "botao-primario", () => irPara("mapa")),
  );
  abertura.append(conteudo);
  return abertura;
}

function renderizarMapa() {
  const trecho = document.createDocumentFragment();
  const cabecalho = criar("header", "cabecalho-mapa");
  cabecalho.append(tituloTela("Mapa do reino"), criar("p", "objetivo", "Escolha uma rota aberta para conhecer a missão."));
  const mapa = criar("nav", "mapa-reino");
  mapa.setAttribute("aria-label", "Destinos do reino");
  const imagem = criar("img", "mapa-ilustracao");
  imagem.src = "/midia/mapa-do-reino.jpg";
  imagem.alt = "";
  mapa.append(imagem);
  const locais = criar("ul", "mapa-locais");
  for (const modulo of estado.modulos) {
    const local = criar("li", "mapa-local");
    local.dataset.modulo = modulo.id;
    const completo = estado.selos.some((selo) => selo.modulo === modulo.id);
    const situacao = completo ? "Selo recuperado" : modulo.liberado ? "Rota aberta" : "Rota bloqueada";
    const acao = botao("", "destino", () => abrirModulo(modulo));
    acao.disabled = !modulo.liberado;
    const simbolo = criar("span", "destino-simbolo", temaCapitulo[modulo.id].icone);
    simbolo.setAttribute("aria-hidden", "true");
    const info = criar("span", "destino-info");
    info.append(criar("strong", "", modulo.nome), criar("span", "destino-situacao", situacao));
    acao.append(simbolo, info);
    local.append(acao);
    locais.append(local);
  }
  mapa.append(locais);
  trecho.append(cabecalho, mapa);
  return trecho;
}

function voltar(texto, destino) {
  return botao("← " + texto, "voltar", () => irPara(destino));
}

function renderizarModulo(modulo) {
  const trecho = document.createDocumentFragment();
  const cabecalho = criar("header", "cabecalho-rota");
  const acoes = criar("nav", "acoes-rota");
  acoes.setAttribute("aria-label", "Navegação da rota");
  acoes.append(voltar("Mapa do reino", "mapa"), botao("Rever introdução", "botao-secundario", () => irPara("introducao")));
  const concluidas = modulo.fases.filter((fase) => estado.concluidas.includes(fase.id)).length;
  cabecalho.append(tituloTela(modulo.nome), criar("p", "objetivo",
    concluidas + " de " + modulo.fases.length + " fases concluídas"));
  const fases = criar("ol", "rota-fases");
  for (const fase of modulo.fases) {
    const concluida = estado.concluidas.includes(fase.id);
    const disponivel = estado.disponiveis.includes(fase.id);
    const item = criar("li");
    const acao = botao("", "fase-link", () => abrirFase(fase.id));
    acao.disabled = !disponivel;
    const info = criar("span", "fase-info");
    info.append(criar("strong", "", fase.titulo), criar("span", "fase-conceito", fase.conceito));
    const situacao = concluida ? "Concluída" : disponivel ? "Disponível"
      : `Bloqueada: conclua ${fase.pre_requisitos_pendentes.join(", ")}`;
    acao.append(info, criar("span", "fase-situacao", situacao));
    item.append(acao);
    fases.append(item);
  }
  trecho.append(acoes, cabecalho, fases);
  return trecho;
}

function renderizarVideo(modulo, fase) {
  const trecho = document.createDocumentFragment();
  const introducao = !fase;
  const anterior = introducao ? "mapa" : "modulo";
  const proxima = introducao ? "modulo" : "fase";
  const conteudo = fase ?? { titulo: modulo.nome, video: modulo.video };
  const cabecalho = criar("header", "cabecalho-rota");
  cabecalho.append(tituloTela(conteudo.titulo), criar("p", "objetivo",
    introducao ? "Introdução à rota" : fase.conceito));
  const acoes = criar("div", "rodape-acao video-rodape");
  acoes.append(botao(introducao ? "Ver fases" : "Continuar para a atividade", "botao-primario", () => irPara(proxima)));
  trecho.append(
    voltar(introducao ? "Mapa do reino" : "Fases da rota", anterior),
    cabecalho,
    criarVideoLicao(conteudo, modulo.guia),
    acoes,
  );
  return trecho;
}

function renderizarCampanha() {
  const total = estado.modulos.reduce((soma, modulo) => soma + modulo.fases.length, 0);
  ui.progresso.textContent = estado.concluidas.length + "/" + total + " fases";
  ui.progressoSelos.textContent = estado.selos.length + "/" + estado.modulos.length + " selos";
  document.body.dataset.tema = temaCapitulo[moduloAtivo]?.classe ?? "pedralume";
}

function cabecalhoCena(fase) {
  const cabecalho = criar("div", "cabecalho-cena");
  const etiquetas = criar("div", "etiquetas");
  etiquetas.append(criar("span", "etiqueta", fase.conceito));
  const etapa = { licao: "Lição e prática", avaliacao: "Desafio da rota", resultado: "Resultado" }[fase.etapa];
  etiquetas.append(criar("span", "etiqueta etiqueta-etapa", etapa));
  const titulo = tituloTela(fase.titulo);
  cabecalho.append(etiquetas, titulo);
  return cabecalho;
}

function criarFeedback(feedback, id = "feedback") {
  const painel = criar("section", `feedback ${feedback.correta ? "feedback-certo" : "feedback-rever"}`);
  painel.id = id;
  painel.tabIndex = -1;
  const titulo = criar("h3", "feedback-titulo", feedback.correta ? "Acertou!" : "Vamos entender");
  painel.append(titulo, criar("p", "feedback-explicacao", feedback.explicacao));
  if (feedback.parecer) painel.append(criar("p", "feedback-explicacao", feedback.parecer));
  return painel;
}

function criarPergunta(pergunta, origem, bloqueada) {
  if (pergunta.tipo) return criarAtividade(pergunta, origem, bloqueada);
  const grupo = criar("fieldset", "pergunta");
  const legenda = criar("legend", "pergunta-texto", pergunta.pergunta);
  legenda.id = "pergunta-atual";
  legenda.tabIndex = -1;
  grupo.append(legenda);
  const opcoes = criar("div", "opcoes");
  const feedback = estado.fase.feedback;
  const opcaoAnotada = feedback?.origem === origem ? feedback.opcao : undefined;
  const escolha = opcaoAnotada ?? (selecao?.origem === origem ? selecao.index : undefined);
  pergunta.opcoes.forEach((texto, index) => {
    const controle = botao("", "opcao", () => {
      if (aguardando) return;
      selecao = { origem, index };
      const { id, tentativa, avaliacao } = estado.fase;
      if (origem === "pratica") enviar("praticar", { fase: id, opcao: index });
      else enviar("responder", { fase: id, tentativa, indice: avaliacao.indice, opcao: index });
    });
    const letra = criar("span", "letra", String.fromCharCode(65 + index));
    letra.setAttribute("aria-hidden", "true");
    controle.append(letra, criar("span", "opcao-texto", texto));
    controle.disabled = bloqueada;
    if (escolha === index) {
      controle.classList.add("selecionada");
      controle.append(criar("span", "somente-leitor", " · Sua resposta"));
    }
    opcoes.append(controle);
  });
  grupo.append(opcoes);
  return grupo;
}

function criarVideoLicao(fase, guia) {
  const painel = criar("section", "video-licao bloco");
  const titulo = criar("h3", "bloco-titulo", "Vídeo com " + guia);
  titulo.id = "titulo-video";
  painel.setAttribute("aria-labelledby", titulo.id);

  const video = criar("video", "player-licao");
  video.controls = true;
  video.playsInline = true;
  video.preload = "metadata";
  video.poster = fase.video.capa;
  video.setAttribute("aria-label", fase.titulo + ", explicação narrada");
  const fonte = document.createElement("source");
  fonte.src = fase.video.url;
  fonte.type = "video/mp4";
  const legendas = document.createElement("track");
  legendas.kind = "captions";
  legendas.src = fase.video.legendas;
  legendas.srclang = "pt-BR";
  legendas.label = "Português (Brasil)";
  legendas.default = true;
  video.append(fonte, legendas, criar("p", "", "Leia a transcrição logo abaixo."));

  const transcricao = criar("details", "transcricao-licao");
  transcricao.append(criar("summary", "", "Ler transcrição"));
  for (const fala of fase.video.transcricao) {
    transcricao.append(criar("p", "", fala));
  }
  painel.append(titulo, video, transcricao);
  return painel;
}

function renderizarLicao(fase) {
  const trecho = document.createDocumentFragment();
  const modulo = estado.modulos.find((item) => item.id === fase.modulo);
  const conversa = criar("div", "fala");
  const avatar = criar("span", "guia-avatar", modulo.guia.trim().slice(0, 1));
  avatar.setAttribute("aria-hidden", "true");
  const texto = criar("div", "fala-corpo");
  texto.append(criar("p", "fala-guia", modulo.guia), criar("p", "fala-texto", fase.cena));
  conversa.append(avatar, texto);
  trecho.append(conversa);

  const licao = criar("section", "licao bloco");
  licao.append(criar("h3", "bloco-titulo", "Como resolver"), criar("p", "objetivo", fase.objetivo));
  const passos = criar("ol", "passos");
  fase.passos.forEach((passo, index) => {
    const item = criar("li", "passo");
    const numero = criar("span", "passo-numero", index + 1);
    numero.setAttribute("aria-hidden", "true");
    const conteudo = criar("div");
    conteudo.append(criar("h4", "passo-titulo", passo.titulo), criar("p", "passo-texto", passo.texto));
    if (passo.destaque) conteudo.append(criar("p", "passo-destaque", passo.destaque));
    item.append(numero, conteudo);
    passos.append(item);
  });
  licao.append(passos);
  trecho.append(licao);

  const pratica = criar("section", "pratica bloco");
  const topo = criar("div", "topo-pratica");
  topo.id = "pratica-guiada";
  topo.append(criar("h3", "bloco-titulo", "Prática guiada"));
  const dica = botao(mostrarDica ? "Ocultar dica" : "Ver dica", "botao-secundario botao-dica", () => {
    mostrarDica = !mostrarDica;
    dica.setAttribute("aria-expanded", String(mostrarDica));
    dica.textContent = mostrarDica ? "Ocultar dica" : "Ver dica";
    textoDica.hidden = !mostrarDica;
  });
  dica.setAttribute("aria-expanded", String(mostrarDica));
  dica.setAttribute("aria-controls", "texto-dica");
  topo.append(dica);
  const textoDica = criar("p", "dica", fase.pratica.dica);
  textoDica.id = "texto-dica";
  textoDica.setAttribute("aria-live", "polite");
  textoDica.hidden = !mostrarDica;
  pratica.append(topo, textoDica, criarPergunta(fase.pratica, "pratica", fase.pratica_ok));
  if (fase.feedback?.origem === "pratica") pratica.append(criarFeedback(fase.feedback));
  const rodape = criar("div", "rodape-acao");
  if (fase.pratica_ok) {
    rodape.append(botao("Começar desafio →", "botao-primario", () => enviar("iniciar", { fase: fase.id })));
  } else {
    rodape.append(criar("p", "ajuda-acao", "Experimente uma resposta. Acertar a prática libera o desafio de cinco questões."));
  }
  pratica.append(rodape);
  trecho.append(pratica);
  return trecho;
}

function renderizarAvaliacao(fase) {
  const { indice, total, questao } = fase.avaliacao;
  const feedback = fase.feedback?.origem === "avaliacao" ? fase.feedback : null;
  const painel = criar("section", "painel-avaliacao bloco");
  const topo = criar("div", "avaliacao-topo");
  const info = criar("div", "avaliacao-info");
  info.append(criar("h3", "bloco-titulo", `Questão ${indice + 1} de ${total}`));
  if (fase.tentativa > 1) info.append(criar("span", "tentativa", `Tentativa ${fase.tentativa}`));
  const progresso = criar("progress", "progresso-questoes");
  progresso.max = total;
  progresso.value = indice + Number(Boolean(feedback));
  progresso.setAttribute("aria-label", "Questões respondidas nesta tentativa");
  topo.append(info, progresso);
  painel.append(topo, criarPergunta(questao, "avaliacao", Boolean(feedback)));
  if (fase.avaliacao.aviso_anexo) {
    const aviso = criar("p", "aviso-anexo", fase.avaliacao.aviso_anexo);
    aviso.id = "aviso-anexo";
    aviso.tabIndex = -1;
    aviso.setAttribute("role", "status");
    painel.append(aviso);
  }
  if (feedback) {
    painel.append(criarFeedback(feedback));
    const rodape = criar("div", "rodape-acao");
    rodape.append(botao("Próxima questão →", "botao-primario", () => enviar("continuar", {
      fase: fase.id,
      tentativa: fase.tentativa,
      indice: feedback.indice ?? indice,
    })));
    painel.append(rodape);
  }
  return painel;
}

function renderizarResultado(fase) {
  const { acertos, total, aprovada, conclusao, proxima } = fase.resultado;
  const painel = criar("section", "painel-resultado bloco");
  const placar = criar("div", "placar");
  const simbolo = criar("span", "placar-simbolo", aprovada ? "✷" : "✦");
  simbolo.setAttribute("aria-hidden", "true");
  const texto = criar("div", "placar-texto");
  const titulo = criar("h3", "bloco-titulo", aprovada ? "Trecho recuperado!" : "Ainda dá para avançar");
  titulo.id = "titulo-resultado";
  titulo.tabIndex = -1;
  texto.append(titulo, criar("p", "placar-pontos", `${acertos} de ${total} respostas corretas`));
  if (conclusao) texto.append(criar("p", "placar-conclusao", conclusao));
  if (!aprovada) texto.append(criar("p", "placar-conclusao", "Você pode rever a lição e tentar o desafio de novo."));
  placar.append(simbolo, texto);
  painel.append(placar);
  if (fase.feedback?.origem === "avaliacao") painel.append(criarFeedback(fase.feedback, "feedback-final"));

  const rodape = criar("div", "rodape-acao");
  if (proxima) {
    rodape.append(botao("Seguir pela rota →", "botao-primario", () => abrirFase(proxima)));
  } else if (conclusao) {
    rodape.append(botao("Voltar ao mapa do reino", "botao-primario", () => irPara("mapa")));
  }
  if (estado.campanha_concluida) {
    rodape.append(criar("p", "fecho-campanha", "O Livro das Rotas está completo. As fases continuam abertas para revisão."));
  }
  rodape.append(botao("Rever lição e praticar", proxima || conclusao ? "botao-secundario" : "botao-primario", () => {
    enviar("repetir", { fase: fase.id });
  }));
  painel.append(rodape);
  return painel;
}

function renderizarFase(fase) {
  const trecho = document.createDocumentFragment();
  const renderizarEtapa = {
    licao: renderizarLicao,
    avaliacao: renderizarAvaliacao,
    resultado: renderizarResultado,
  }[fase.etapa];
  trecho.append(voltar("Fases da rota", "modulo"), cabecalhoCena(fase), renderizarEtapa(fase));
  return trecho;
}

function renderizar() {
  renderizarCampanha();
  const modulo = estado.modulos.find((item) => item.id === moduloAtivo);
  const renderizarTela = {
    inicio: renderizarInicio,
    mapa: renderizarMapa,
    introducao: () => renderizarVideo(modulo),
    modulo: () => renderizarModulo(modulo),
    "video-fase": () => renderizarVideo(modulo, estado.fase),
    fase: () => renderizarFase(estado.fase),
  }[tela];
  ui.atividade.dataset.tela = tela;
  ui.cena.querySelector("video")?.pause();
  descartarFotoAtual?.();
  descartarFotoAtual = undefined;
  ui.cena.replaceChildren(renderizarTela());
  const video = ui.cena.querySelector("video");
  if (video) video.play().catch(() => {});
}

async function requisitar(caminho, opcoes) {
  const resposta = await fetch(caminho, opcoes);
  const corpo = await resposta.json().catch(() => null);
  if (!resposta.ok || !corpo) {
    const mensagem = corpo?.erro ?? corpo?.mensagem ?? corpo?.detail;
    throw new Error(typeof mensagem === "string" ? mensagem : "Não foi possível continuar. Tente de novo.");
  }
  return corpo;
}

function focoApos(acao) {
  if (tela === "video-fase") return "titulo-cena";
  if (estado.fase.etapa === "resultado") return "titulo-resultado";
  if (acao === "corrigir_anexo" && estado.fase.avaliacao?.aviso_anexo) return "aviso-anexo";
  if (["praticar", "responder", "corrigir_anexo"].includes(acao)) return "feedback";
  if (acao === "continuar" || acao === "iniciar") return "pergunta-atual";
  return "titulo-cena";
}

async function enviarFoto(arquivo) {
  if (aguardando) return false;
  aguardando = true;
  exibirAviso();
  ui.atividade.setAttribute("aria-busy", "true");
  try {
    const consulta = new URLSearchParams(dadosDaQuestao());
    estado = await requisitar("/api/correcao-automatica?" + consulta, {
      method: "POST",
      headers: { "Content-Type": arquivo.type },
      body: arquivo,
    });
    renderizar();
    focar(focoApos("corrigir_anexo"));
    return true;
  } catch (erro) {
    exibirAviso(erro instanceof TypeError ? "Sem conexão com a aventura. Tente novamente." : erro.message);
    return false;
  } finally {
    aguardando = false;
    ui.atividade.removeAttribute("aria-busy");
  }
}

async function enviar(acao, dados) {
  if (aguardando) return;
  aguardando = true;
  exibirAviso();
  ui.atividade.setAttribute("aria-busy", "true");
  try {
    estado = await requisitar("/api/acao", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ acao, ...dados }),
    });
    if (acao !== "praticar" && acao !== "responder") selecao = undefined;
    if (acao === "escolher" || acao === "repetir" || acao === "iniciar") mostrarDica = false;
    if (acao === "escolher" || acao === "repetir") {
      moduloAtivo = estado.fase.modulo;
      tela = "video-fase";
    }
    renderizar();
  } catch (erro) {
    exibirAviso(erro instanceof TypeError ? "Sem conexão com a aventura. Tente de novo." : erro.message);
    return;
  } finally {
    aguardando = false;
    ui.atividade.removeAttribute("aria-busy");
  }
  focar(focoApos(acao));
}

async function carregar() {
  ui.recarregar.hidden = true;
  exibirAviso();
  try {
    estado = await requisitar("/api/estado", { cache: "no-store" });
    renderizar();
  } catch {
    exibirAviso("Não foi possível carregar a aventura. Confira a conexão e tente de novo.");
    ui.recarregar.hidden = false;
  }
}

ui.recarregar.addEventListener("click", carregar);
carregar();
