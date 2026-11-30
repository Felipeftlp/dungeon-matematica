"use strict";

const el = (id) => document.getElementById(id);
const texto = (id, valor) => { el(id).textContent = valor; };

let estado;
let sala;
let urlFoto;
let fotoEnviada = false;
let fotoVersao = 0;
let ocupado = false;
let analisandoFoto = false;
let submissao;
let inicio;

async function requisitar(url, dados) {
  const resposta = await fetch(url, dados ? {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(dados),
  } : {});
  const conteudo = await resposta.json();
  if (!resposta.ok) throw new Error(conteudo.erro || "Não foi possível continuar.");
  return conteudo;
}

function mostrarErro(id, mensagem = "") {
  texto(id, mensagem);
  el(id).hidden = !mensagem;
}

function redesenharFoto() {
  el("previa").hidden = !urlFoto;
  el("enviar").disabled = !urlFoto || fotoEnviada || analisandoFoto;
  el("corrigir").hidden = !fotoEnviada;
  el("corrigir").disabled = analisandoFoto;
  el("foto").disabled = analisandoFoto;
  el("corrigir-ia").hidden = !estado?.correcao_automatica;
  el("destino-foto-ia").hidden = el("corrigir-ia").hidden;
  el("corrigir-ia").disabled = !urlFoto || analisandoFoto;
  texto("corrigir-ia", analisandoFoto ? "Analisando foto…" : "Corrigir foto com IA");
  texto("rotulo-foto", urlFoto ? "Trocar foto" : "Escolher foto");
  texto("estado-foto", analisandoFoto ? "Analisando a resolução…" : fotoEnviada ? "Foto pronta para o aplicador corrigir." : "");
  el("estado-foto").hidden = !fotoEnviada && !analisandoFoto;
}

function limparFoto() {
  fotoVersao += 1;
  if (urlFoto) URL.revokeObjectURL(urlFoto);
  urlFoto = null;
  el("previa").removeAttribute("src");
  el("foto-correcao").removeAttribute("src");
  el("foto").value = "";
  fotoEnviada = false;
  redesenharFoto();
}

function barra(id, idTexto, valor, maximo) {
  el(id).max = maximo;
  el(id).value = valor;
  texto(idTexto, valor + " / " + maximo);
}

function criar(tag, conteudo, classe) {
  const elemento = document.createElement(tag);
  if (conteudo) elemento.textContent = conteudo;
  if (classe) elemento.className = classe;
  return elemento;
}

function pintarMapa(ocupada) {
  const abertas = new Set([...el("mapa").querySelectorAll("details[open]")]
    .map((d) => d.dataset.modulo));
  const modulos = estado.modulos.map((modulo, indice) => {
    const bloco = criar("details");
    bloco.dataset.modulo = String(indice);
    bloco.open = abertas.has(bloco.dataset.modulo)
      || (matchMedia("(min-width: 591px)").matches && modulo.encontros.some((x) => x.id === sala));
    bloco.append(criar("summary", modulo.nome));
    const lista = criar("ul");
    for (const encontro of modulo.encontros) {
      const concluido = estado.concluidos.includes(encontro.id);
      const liberado = estado.disponiveis.includes(encontro.id);
      const botao = criar("button", null, "sala");
      botao.type = "button";
      botao.disabled = !liberado || ocupada;
      botao.classList.toggle("chefe", encontro.id.startsWith("B"));
      botao.classList.toggle("concluida", concluido);
      if (encontro.id === sala) botao.setAttribute("aria-current", "step");
      const nome = criar("span", encontro.nome);
      nome.append(criar("small", concluido ? "Concluída" : liberado ? "Disponível" : "Bloqueada"));
      botao.append(criar("span", encontro.id, "sala-codigo"), nome);
      botao.addEventListener("click", () => {
        sala = encontro.id;
        if (encontro.id.startsWith("C")) el("conceito").value = encontro.id;
        pintar();
        el("titulo-desafio").focus();
      });
      const item = criar("li");
      item.append(botao);
      lista.append(item);
    }
    bloco.append(lista);
    return bloco;
  });
  el("mapa").replaceChildren(...modulos);
}

function pintarDominio() {
  const conceito = el("conceito").value;
  barra("dominio", "pontos", estado.pontuacoes[conceito] ?? 0, 100);
  texto("situacao-dominio", estado.dominados.includes(conceito) ? "Dominado" : "Em construção");
}

function pintarFeedback() {
  const info = estado.feedback;
  const painel = el("feedback");
  painel.hidden = !info;
  if (!info) return;

  painel.dataset.acao = info.acao;
  const titulos = {
    continuar: "Resposta correta",
    explicar: "Veja como resolver",
    reenviar: "Envie outra foto",
    reforcar: "Hora de praticar",
  };
  texto("titulo-feedback", titulos[info.acao] || "Resposta do tutor");
  texto("mensagem", info.mensagem);
  texto("explicacao", info.explicacao ?? "");
  el("explicacao").hidden = !info.explicacao;
  const itens = info.revisar.map((conceito) => {
    const item = criar("li");
    const botao = criar("button", "Praticar " + conceito.nome, "secundario");
    botao.type = "button";
    botao.addEventListener("click", () => operar("erro", async () => {
      const consulta = new URLSearchParams({conceito: conceito.conceito_id});
      const atividade = await requisitar("/api/reforco?" + consulta);
      texto("atividade-enunciado", atividade.enunciado);
      texto("atividade-resolucao", atividade.resolucao);
      el("atividade-solucao").open = false;
      el("atividade").hidden = false;
      el("atividade-solucao").querySelector("summary").focus();
    }));
    item.append(botao);
    return item;
  });
  el("conceitos-revisao").replaceChildren(...itens);
  el("reforco").hidden = itens.length === 0;
  el("atividade").hidden = true;
}

function pintar() {
  const tentativa = estado.tentativa;
  const ativa = tentativa?.questao;
  pintarMapa(Boolean(ativa));
  texto("aluno", estado.aluno);
  const indice = estado.modulos.findIndex((m) => m.encontros.some((x) => x.id === sala));
  const modulo = estado.modulos[indice];
  const encontro = modulo.encontros.find((x) => x.id === sala);
  const concluidas = modulo.encontros.filter((x) => estado.concluidos.includes(x.id)).length;
  texto("regiao", "Região " + (indice + 1));
  texto("titulo-modulo", modulo.nome);
  texto("roteiro", concluidas + " de " + modulo.encontros.length + " salas concluídas");
  el("rota").replaceChildren(...modulo.encontros.map((x) => criar(
    "span", x.id,
    x.id === sala ? "atual" : estado.concluidos.includes(x.id) ? "concluida" : "",
  )));

  const salaEmJogo = tentativa?.encontro_id === sala ? tentativa : null;
  const chefao = sala.startsWith("B");
  const limite = estado.limites[chefao ? "chefao" : "fase"];
  const acertos = salaEmJogo?.acertos ?? 0;
  barra("vida-jogador", "vidas", salaEmJogo?.hp_jogador ?? limite.jogador, limite.jogador);
  barra("vida-monstro", "hp-monstro", salaEmJogo?.hp_monstro ?? limite.monstro, limite.monstro);
  barra("progresso", "contador", salaEmJogo?.respondidas ?? 0, salaEmJogo?.total ?? (chefao ? 10 : 5));
  texto("acertos", acertos + (acertos === 1 ? " acerto" : " acertos"));

  texto("etiqueta", sala + (salaEmJogo && ativa ? " · Questão " + (salaEmJogo.respondidas + 1) : ""));
  texto("dificuldade", ativa?.dificuldade ?? "");
  el("dificuldade").hidden = !ativa;
  texto("titulo-desafio", encontro.nome);
  el("area-foto").hidden = !ativa;
  el("iniciar").hidden = Boolean(ativa);
  el("iniciar").disabled = false;
  if (ativa) {
    texto("enunciado", ativa.enunciado);
  } else {
    const resultado = salaEmJogo?.situacao;
    const mensagens = {
      vitoria: "Sala concluída! Escolha a próxima no mapa ou tente esta novamente.",
      derrota: "Você pode praticar com a ajuda do tutor e tentar esta sala de novo.",
      reprovada: "Você pode revisar a explicação do tutor e tentar de novo.",
    };
    texto("enunciado", mensagens[resultado] || "Entre na sala para começar a resolver os desafios.");
    texto("iniciar", resultado ? "Tentar novamente →" : "Entrar na sala →");
  }
  redesenharFoto();
  pintarDominio();
  pintarFeedback();
  el("selos").replaceChildren(...estado.concluidos.map((id) => criar("span", "✦ " + id, "selo")));
  const total = estado.concluidos.length;
  texto("total-selos", total === 0 ? "Conclua uma sala para ganhar um selo."
    : total + (total === 1 ? " selo conquistado" : " selos conquistados"));
}

async function operar(idErro, acao) {
  if (ocupado) return;
  ocupado = true;
  mostrarErro(idErro);
  try {
    await acao();
  } catch (erro) {
    mostrarErro(idErro, erro.message || "Tente novamente.");
  } finally {
    ocupado = false;
  }
}

el("iniciar").addEventListener("click", () => operar("erro", async () => {
  if (inicio?.encontro !== sala) inicio = {encontro: sala, id: crypto.randomUUID()};
  estado = await requisitar("/api/iniciar", inicio);
  inicio = null;
  limparFoto();
  el("conceito").value = estado.tentativa.questao.conceito_id;
  pintar();
  el("titulo-desafio").focus();
}));

el("conceito").addEventListener("change", pintarDominio);

el("foto").addEventListener("change", async () => {
  const arquivo = el("foto").files[0];
  limparFoto();
  mostrarErro("erro");
  if (!arquivo) return;
  const tipos = ["image/jpeg", "image/png", "image/webp"];
  if (!tipos.includes(arquivo.type) || arquivo.size > 10 * 1024 * 1024) {
    mostrarErro("erro", "Escolha uma foto JPG, PNG ou WebP de até 10 MB.");
    return;
  }
  const versao = fotoVersao;
  const url = URL.createObjectURL(arquivo);
  const imagem = new Image();
  imagem.src = url;
  try {
    await imagem.decode();
    if (versao !== fotoVersao) {
      URL.revokeObjectURL(url);
      return;
    }
    urlFoto = url;
    el("previa").src = url;
    redesenharFoto();
  } catch {
    URL.revokeObjectURL(url);
    if (versao === fotoVersao) mostrarErro("erro", "Não foi possível abrir a imagem. Escolha outra foto.");
  }
});

el("enviar").addEventListener("click", () => {
  if (!urlFoto || ocupado) return;
  fotoEnviada = true;
  redesenharFoto();
  el("corrigir").focus();
});

el("corrigir-ia").addEventListener("click", () => operar("erro", async () => {
  const arquivo = el("foto").files[0];
  const tentativa = estado.tentativa;
  if (!urlFoto || !arquivo || !tentativa?.questao) return;
  const query = new URLSearchParams({ tentativa: tentativa.id, questao: tentativa.questao.id });
  analisandoFoto = true;
  redesenharFoto();
  try {
    const resposta = await fetch("/api/correcao-automatica?" + query, {
      method: "POST",
      headers: { "Content-Type": arquivo.type },
      body: arquivo,
    });
    const dados = await resposta.json().catch(() => null);
    if (!resposta.ok || !dados) throw new Error(dados?.erro || "A correção por IA está indisponível. Tente novamente.");
    estado = dados;
    limparFoto();
    const proxima = estado.tentativa.questao;
    if (proxima) el("conceito").value = proxima.conceito_id;
    pintar();
    el("titulo-feedback").focus();
  } finally {
    analisandoFoto = false;
    redesenharFoto();
  }
}));

el("corrigir").addEventListener("click", () => operar("erro", async () => {
  const tentativa = estado.tentativa;
  const foto = urlFoto;
  const query = new URLSearchParams({tentativa: tentativa.id, questao: tentativa.questao.id});
  const referencia = await requisitar("/api/correcao?" + query);
  if (!fotoEnviada || foto !== urlFoto) return;
  el("form-revisao").reset();
  el("resultado-parcial").hidden = true;
  mostrarErro("erro-revisao");
  el("foto-correcao").src = urlFoto;
  texto("resposta", referencia.resposta);
  texto("procedimento", referencia.procedimento);
  el("revisao").showModal();
  el("veredito").focus();
}));

el("fechar").addEventListener("click", () => {
  if (!ocupado) el("revisao").close();
});
el("revisao").addEventListener("cancel", (evento) => {
  if (ocupado) evento.preventDefault();
});
el("veredito").addEventListener("change", () => {
  el("resultado-parcial").hidden = el("veredito").value !== "parcial";
});

el("form-revisao").addEventListener("submit", (evento) => {
  evento.preventDefault();
  operar("erro-revisao", async () => {
    const tentativa = estado.tentativa;
    const dados = {
      tentativa: tentativa.id, questao: tentativa.questao.id, veredito: el("veredito").value,
    };
    if (dados.veredito === "parcial") {
      const resultado = new FormData(evento.currentTarget || el("form-revisao")).get("resultado");
      if (!resultado) throw new Error("Indique se a resposta final está correta.");
      dados.resultado_correto = resultado === "sim";
    }
    const chave = JSON.stringify(dados);
    if (submissao?.chave !== chave) submissao = {chave, id: crypto.randomUUID()};
    estado = await requisitar("/api/responder", {...dados, id: submissao.id});
    submissao = null;
    el("revisao").close();
    limparFoto();
    const proxima = estado.tentativa.questao;
    if (proxima) el("conceito").value = proxima.conceito_id;
    pintar();
    el("titulo-feedback").focus();
  });
});

async function carregar() {
  try {
    estado = await requisitar("/api/estado");
    sala = estado.tentativa?.encontro_id ?? estado.disponiveis.at(-1);
    const conceitos = estado.modulos.flatMap((m) => m.encontros.filter((x) => x.id.startsWith("C")));
    el("conceito").replaceChildren(...conceitos.map((x) => {
      const opcao = criar("option", x.nome);
      opcao.value = x.id;
      return opcao;
    }));
    el("conceito").value = estado.tentativa?.questao?.conceito_id ?? "C1";
    pintar();
  } catch {
    mostrarErro("erro", "Não foi possível carregar a partida. Confira se o servidor está em execução e recarregue.");
  }
}

carregar();
