"use strict";

const ui = {
  abertura: document.querySelector("#abertura"),
  expedicao: document.querySelector("#expedicao"),
  cena: document.querySelector("#cena"),
  mapaPainel: document.querySelector("#mapa-painel"),
  mapa: document.querySelector("#mapa"),
  selos: document.querySelector("#selos"),
  aviso: document.querySelector("#aviso"),
  anuncio: document.querySelector("#anuncio"),
  recarregar: document.querySelector("#recarregar"),
  progresso: document.querySelector("#progresso-geral"),
  progressoSelos: document.querySelector("#progresso-selos"),
  capitulo: document.querySelector("#capitulo-ativo"),
  contexto: document.querySelector("#contexto-capitulo"),
  ambientacao: document.querySelector("#ambientacao-capitulo"),
  atividade: document.querySelector("#atividade"),
};

let estado;
let aguardando = false;
let selecao;
let mostrarDica = false;
const capitulosAbertos = new Set();
const temaCapitulo = {
  M1: { classe: "pedralume", nome: "Cidadela de Pedralume", icone: "♜" },
  M2: { classe: "mares", nome: "Porto das Marés", icone: "⚓" },
  M3: { classe: "torres", nome: "Feira das Três Torres", icone: "✺" },
};

const modoCompacto = window.matchMedia("(max-width: 48rem)");
ui.mapaPainel.open = !modoCompacto.matches;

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

function anunciar(texto) {
  ui.anuncio.textContent = texto;
}

function exibirAviso(texto = "") {
  ui.aviso.textContent = texto;
  ui.aviso.hidden = !texto;
}

function focar(id) {
  const elemento = document.getElementById(id);
  if (elemento) elemento.focus();
}

function seloDo(modulo) {
  const selo = estado.selos.find((item) => item.modulo === modulo.id);
  return selo ? selo.nome : null;
}

function renderizarCampanha() {
  const total = estado.modulos.reduce((soma, modulo) => soma + modulo.fases.length, 0);
  const concluidas = estado.concluidas.length;
  const selos = estado.selos.length;
  ui.progresso.textContent = `${concluidas}/${total} fases`;
  ui.progressoSelos.textContent = `${selos}/${estado.modulos.length} selos`;
  const modulo = estado.modulos.find((item) => item.id === estado.fase.modulo);
  const numero = estado.modulos.indexOf(modulo) + 1;
  const tema = temaCapitulo[modulo.id];
  document.body.dataset.tema = tema?.classe ?? "pedralume";
  ui.capitulo.textContent = estado.campanha_concluida
    ? "Aventura concluída"
    : `Capítulo ${numero} de ${estado.modulos.length}`;
  ui.contexto.textContent = tema?.nome ?? modulo.nome;
  ui.ambientacao.textContent = modulo.ambientacao;

  ui.mapa.replaceChildren();
  for (const capitulo of estado.modulos) {
    const atual = capitulo.id === modulo.id;
    const aberto = atual || capitulosAbertos.has(capitulo.id);
    const temaDoCapitulo = temaCapitulo[capitulo.id];
    const grupo = criar("details", "mapa-capitulo");
    grupo.dataset.modulo = capitulo.id;
    grupo.open = aberto;
    grupo.addEventListener("toggle", () => {
      if (grupo.open) capitulosAbertos.add(capitulo.id);
      else capitulosAbertos.delete(capitulo.id);
    });
    const titulo = criar("summary", "mapa-capitulo-titulo");
    const icone = criar("span", "icone-capitulo", temaDoCapitulo?.icone ?? "✦");
    icone.setAttribute("aria-hidden", "true");
    const textos = criar("span", "mapa-textos");
    textos.append(
      criar("span", "mapa-local", temaDoCapitulo?.nome ?? capitulo.nome),
      criar("span", "mapa-tema", capitulo.nome),
    );
    titulo.append(icone, textos);
    if (seloDo(capitulo)) {
      const selo = criar("span", "capitulo-completo", "✦");
      selo.setAttribute("aria-label", "Selo recuperado");
      titulo.append(selo);
    }
    const fases = criar("ol", "lista-fases");
    for (const fase of capitulo.fases) {
      const concluida = estado.concluidas.includes(fase.id);
      const ativa = fase.id === estado.fase.id;
      const disponivel = estado.disponiveis.includes(fase.id) || concluida || ativa;
      const linha = criar("li");
      const acao = botao("", "fase-link", () => {
        if (ativa) {
          focar("titulo-cena");
          return;
        }
        enviar("escolher", { fase: fase.id });
      });
      acao.disabled = !disponivel;
      if (ativa) acao.setAttribute("aria-current", "step");
      const marcador = criar("span", "fase-marcador", concluida ? "✓" : disponivel ? "●" : "○");
      marcador.setAttribute("aria-hidden", "true");
      acao.append(marcador, criar("span", "fase-nome", fase.titulo));
      if (!disponivel || concluida) {
        acao.append(criar("span", "somente-leitor", concluida ? " · Concluída" : " · Bloqueada"));
      }
      linha.append(acao);
      fases.append(linha);
    }
    grupo.append(titulo, fases);
    ui.mapa.append(grupo);
  }

  ui.selos.replaceChildren();
  for (const capitulo of estado.modulos) {
    const obtido = seloDo(capitulo);
    const item = criar("li", obtido ? "selo obtido" : "selo");
    const icone = criar("span", "selo-icone", obtido ? "✷" : "◇");
    icone.setAttribute("aria-hidden", "true");
    item.append(icone, criar("span", "selo-nome", obtido ?? capitulo.selo));
    item.append(criar("span", "somente-leitor", obtido ? " · Recuperado" : " · A recuperar"));
    ui.selos.append(item);
  }
}

function cabecalhoCena(fase) {
  const cabecalho = criar("div", "cabecalho-cena");
  const etiquetas = criar("div", "etiquetas");
  etiquetas.append(criar("span", "etiqueta", fase.conceito));
  const etapa = { licao: "Lição e prática", avaliacao: "Desafio da rota", resultado: "Resultado" }[fase.etapa];
  etiquetas.append(criar("span", "etiqueta etiqueta-etapa", etapa));
  const titulo = criar("h2", "titulo-cena", fase.titulo);
  titulo.id = "titulo-cena";
  titulo.tabIndex = -1;
  cabecalho.append(etiquetas, titulo);
  return cabecalho;
}

function criarFeedback(feedback, id = "feedback") {
  const painel = criar("section", `feedback ${feedback.correta ? "feedback-certo" : "feedback-rever"}`);
  painel.id = id;
  painel.tabIndex = -1;
  const titulo = criar("h3", "feedback-titulo", feedback.correta ? "Acertou!" : "Vamos entender");
  painel.append(titulo, criar("p", "feedback-explicacao", feedback.explicacao));
  return painel;
}

function criarPergunta(pergunta, origem, bloqueada) {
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
  video.preload = "none";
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
  trecho.append(criarVideoLicao(fase, modulo.guia));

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
    if (mostrarDica) anunciar(`Dica. ${fase.pratica.dica}`);
  });
  dica.setAttribute("aria-expanded", String(mostrarDica));
  dica.setAttribute("aria-controls", "texto-dica");
  topo.append(dica);
  const textoDica = criar("p", "dica", fase.pratica.dica);
  textoDica.id = "texto-dica";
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
    rodape.append(botao("Seguir pela rota →", "botao-primario", () => enviar("escolher", { fase: proxima })));
  }
  if (estado.campanha_concluida) {
    rodape.append(criar("p", "fecho-campanha", "O Livro das Rotas está completo. As fases continuam abertas para revisão."));
  }
  rodape.append(botao("Rever lição e praticar", proxima ? "botao-secundario" : "botao-primario", () => {
    enviar("repetir", { fase: fase.id });
  }));
  painel.append(rodape);
  return painel;
}

function renderizar() {
  renderizarCampanha();
  const fase = estado.fase;
  const renderizarEtapa = {
    licao: renderizarLicao,
    avaliacao: renderizarAvaliacao,
    resultado: renderizarResultado,
  }[fase.etapa];
  ui.cena.replaceChildren(cabecalhoCena(fase), renderizarEtapa(fase));
  ui.abertura.hidden = false;
  ui.expedicao.hidden = false;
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
  if (estado.fase.etapa === "resultado") return "titulo-resultado";
  if (acao === "praticar" || acao === "responder") return "feedback";
  if (acao === "continuar" || acao === "iniciar") return "pergunta-atual";
  return "titulo-cena";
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
    renderizar();
    if (acao === "escolher" && modoCompacto.matches) ui.mapaPainel.open = false;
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
