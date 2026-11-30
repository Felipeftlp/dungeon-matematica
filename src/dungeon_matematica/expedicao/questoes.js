"use strict";

let descartarFotoAtual;

function dadosDaQuestao() {
  const { id, tentativa, avaliacao } = estado.fase;
  return { fase: id, tentativa, indice: avaliacao.indice };
}

function criarAtividade(pergunta, origem, bloqueada) {
  const grupo = criar("fieldset", "pergunta pergunta-interativa");
  const enunciado = criar("legend", "pergunta-texto", pergunta.pergunta);
  enunciado.id = "pergunta-atual";
  enunciado.tabIndex = -1;
  const feedback = estado.fase.feedback;
  const resposta = feedback?.origem === origem ? feedback.resposta : undefined;
  grupo.append(enunciado);

  const formulario = criar("form", "questao-form");
  const orientacao = {
    lacunas: "Preencha as lacunas com o que aprendeu na lição.",
    calculo: "Digite os valores nas lacunas ou use as fichas. Você pode clicar ou arrastar.",
    ordenacao: "Use as setas para mover os cartões ou arraste-os até a posição desejada.",
    erro: "Selecione a linha que precisa de correção.",
    resolucao: "Digite sua resposta ou apresente uma foto do seu raciocínio.",
  }[pergunta.tipo];
  formulario.append(criar("p", "questao-orientacao", orientacao));
  let ler;
  if (pergunta.tipo === "ordenacao") ler = criarOrdenacao(formulario, pergunta.itens, resposta, bloqueada);
  else if (pergunta.tipo === "erro") ler = criarLinhas(formulario, pergunta.etapas, resposta, bloqueada);
  else ler = criarLacunas(formulario, pergunta, resposta, bloqueada);

  if (!bloqueada) {
    const confirmar = criar("button", "botao botao-primario", "Conferir resposta");
    confirmar.type = "submit";
    formulario.append(confirmar);
    formulario.addEventListener("submit", (evento) => {
      evento.preventDefault();
      if (origem === "pratica") enviar("praticar", { fase: estado.fase.id, resposta: ler() });
      else enviar("responder", { ...dadosDaQuestao(), resposta: ler() });
    });
  }
  grupo.append(formulario);
  if (pergunta.tipo === "resolucao" && !bloqueada) grupo.append(criarAnexo());
  return grupo;
}

function criarLacunas(formulario, pergunta, resposta, bloqueada) {
  const linha = criar("div", "lacunas");
  const campos = [];
  let ativo = 0;
  pergunta.partes.forEach((parte, indice) => {
    if (parte) linha.append(criar("span", "fragmento", parte.trim()));
    if (indice === pergunta.formatos.length) return;
    const formato = pergunta.formatos[indice];
    const campo = criar("input", formato === "texto" ? "lacuna lacuna-palavra" : "lacuna");
    campo.type = "text";
    campo.inputMode = formato === "inteiro" ? "numeric" : formato === "decimal" ? "decimal" : "text";
    campo.setAttribute("aria-label", pergunta.formatos.length === 1 && pergunta.tipo === "resolucao"
      ? "Resposta final" : `Lacuna ${indice + 1} de ${pergunta.formatos.length}`);
    campo.maxLength = 80;
    campo.autocomplete = "off";
    campo.required = true;
    campo.disabled = bloqueada;
    campo.value = Array.isArray(resposta) ? resposta[indice] ?? "" : "";
    campo.addEventListener("focus", () => { ativo = indice; });
    campos.push(campo);
    linha.append(campo);
  });
  formulario.append(linha);

  if (pergunta.fichas && !bloqueada) {
    const fichas = criar("div", "fichas");
    const preencher = (indice, valor) => {
      campos[indice].value = valor;
      const proximo = campos.findIndex((campo, posicao) => posicao > indice && !campo.value.trim());
      ativo = proximo === -1 ? indice : proximo;
      campos[ativo].focus();
    };
    fichas.setAttribute("role", "group");
    fichas.setAttribute("aria-label", "Fichas numéricas");
    pergunta.fichas.forEach((valor) => {
      const ficha = botao(valor, "ficha", () => preencher(ativo, valor));
      ficha.draggable = true;
      ficha.addEventListener("dragstart", (evento) => {
        evento.dataTransfer.setData("text/plain", valor);
        evento.dataTransfer.effectAllowed = "copy";
      });
      fichas.append(ficha);
    });
    formulario.append(fichas);
    campos.forEach((campo, indice) => {
      campo.addEventListener("dragover", (evento) => evento.preventDefault());
      campo.addEventListener("drop", (evento) => {
        evento.preventDefault();
        const valor = evento.dataTransfer.getData("text/plain");
        if (pergunta.fichas.includes(valor)) preencher(indice, valor);
      });
    });
  }
  return () => campos.map(campo => campo.value.trim());
}

function criarOrdenacao(formulario, itens, resposta, bloqueada) {
  const ordem = Array.isArray(resposta) ? [...resposta] : itens.map((_, indice) => indice);
  const lista = criar("ol", "ordenacao");
  const retorno = criar("span", "somente-leitor");
  retorno.setAttribute("role", "status");
  function mover(de, para, direcao) {
    if (de === para || para < 0 || para >= ordem.length) return;
    const [item] = ordem.splice(de, 1);
    ordem.splice(para, 0, item);
    desenhar();
    retorno.textContent = `${itens[item]} agora está na posição ${para + 1}.`;
    if (direcao) {
      const controles = lista.children[para].querySelectorAll("button");
      const preferido = controles[direcao === "subir" ? 0 : 1];
      (preferido.disabled ? [...controles].find(controle => !controle.disabled) : preferido)?.focus();
    }
  }
  function desenhar() {
    lista.replaceChildren();
    ordem.forEach((item, posicao) => {
      const cartão = criar("li", "cartao-ordem");
      cartão.append(criar("span", "valor-ordem", itens[item]));
      if (!bloqueada) {
        const acoes = criar("div", "acoes-ordem");
        const subir = botao("↑", "botao-ordem", () => mover(posicao, posicao - 1, "subir"));
        const descer = botao("↓", "botao-ordem", () => mover(posicao, posicao + 1, "descer"));
        subir.setAttribute("aria-label", `Subir ${itens[item]}`);
        descer.setAttribute("aria-label", `Descer ${itens[item]}`);
        subir.disabled = posicao === 0;
        descer.disabled = posicao === ordem.length - 1;
        acoes.append(subir, descer);
        cartão.append(acoes);
        cartão.draggable = true;
        cartão.addEventListener("dragstart", (evento) => {
          evento.dataTransfer.setData("application/x-ordem-livro", String(posicao));
          evento.dataTransfer.effectAllowed = "move";
        });
        cartão.addEventListener("dragover", (evento) => evento.preventDefault());
        cartão.addEventListener("drop", (evento) => {
          evento.preventDefault();
          const origem = evento.dataTransfer.getData("application/x-ordem-livro");
          if (/^\d+$/.test(origem) && Number(origem) < ordem.length) mover(Number(origem), posicao);
        });
      }
      lista.append(cartão);
    });
  }
  desenhar();
  formulario.append(lista, retorno);
  return () => ordem;
}

function criarLinhas(formulario, etapas, resposta, bloqueada) {
  const linhas = criar("div", "linhas-calculo");
  const opcoes = etapas.map((texto, indice) => {
    const linha = criar("label", "linha-calculo");
    const escolha = criar("input");
    escolha.type = "radio";
    escolha.name = "linha-incorreta";
    escolha.required = true;
    escolha.checked = resposta === indice;
    escolha.disabled = bloqueada;
    linha.append(escolha, criar("span", "", texto));
    linhas.append(linha);
    return escolha;
  });
  formulario.append(linhas);
  return () => opcoes.findIndex(opcao => opcao.checked);
}

function criarAnexo() {
  const painel = criar("details", "anexo-questao");
  painel.open = Boolean(estado.fase.avaliacao?.aviso_anexo);
  const foto = criar("input", "entrada-foto");
  foto.id = "foto-resolucao";
  foto.type = "file";
  foto.accept = "image/jpeg,image/png,image/webp";
  const rotulo = criar("label", "", "Foto da resolução (JPG, PNG ou WebP de até 10 MB)");
  rotulo.htmlFor = foto.id;
  const previa = criar("img", "foto-resolucao");
  previa.alt = "Prévia da foto da sua resolução";
  previa.hidden = true;
  const status = criar("p", "questao-orientacao");
  status.setAttribute("role", "status");
  const revisao = criar("section", "correcao-anexo");
  revisao.hidden = true;
  const rubrica = criar("div", "rubrica-anexo");
  const acoes = criar("div", "vereditos-anexo");
  const iaDisponivel = Boolean(estado.correcao_automatica);
  let arquivoPronto;
  let enviando = false;
  let url;

  const consultar = botao("Abrir correção", "botao-secundario", async () => {
    if (aguardando || consultar.disabled) return;
    consultar.disabled = true;
    const fotoAtual = url;
    try {
      const dados = await requisitar("/api/correcao?" + new URLSearchParams(dadosDaQuestao()), { cache: "no-store" });
      if (url !== fotoAtual || !painel.isConnected || revisao.hidden) return;
      const pareceres = criar("div", "vereditos-anexo");
      for (const [veredito, texto] of [["completo", "Correta"], ["parcial", "Parcial"],
        ["incorreto", "Incorreta"], ["reenvio", "Pedir outra foto"]]) {
        pareceres.append(botao(texto, "botao-secundario", () => enviar("corrigir_anexo", { ...dadosDaQuestao(), veredito })));
      }
      rubrica.replaceChildren(criar("h4", "", "Referência do aplicador"),
        criar("p", "", `Resposta esperada: ${dados.resposta}`), criar("p", "", dados.rubrica), pareceres);
      pareceres.querySelector("button")?.focus();
    } catch (erro) {
      if (painel.isConnected && !revisao.hidden) status.textContent = erro.message;
    } finally {
      consultar.disabled = false;
    }
  });
  const entregar = botao(iaDisponivel ? "Apresentar ao aplicador" : "Entregar foto", "botao-secundario", () => {
    if (aguardando || enviando || !arquivoPronto) return;
    revisao.hidden = false;
    entregar.disabled = true;
    status.textContent = "Foto pronta. Passe o dispositivo ao aplicador para a correção.";
    consultar.focus();
  });
  entregar.disabled = true;
  revisao.append(consultar, rubrica);

  const corrigir = iaDisponivel ? botao("Corrigir foto com IA", "botao-primario", async () => {
    if (aguardando || enviando || !arquivoPronto) return;
    enviando = true;
    corrigir.disabled = true;
    entregar.disabled = true;
    foto.disabled = true;
    revisao.hidden = true;
    rubrica.replaceChildren();
    status.textContent = "Enviando a foto para correção…";
    try {
      await enviarFoto(arquivoPronto);
    } finally {
      enviando = false;
      if (painel.isConnected) {
        corrigir.disabled = false;
        entregar.disabled = false;
        foto.disabled = false;
        status.textContent = "";
      }
    }
  }) : null;
  if (corrigir) {
    corrigir.disabled = true;
    corrigir.setAttribute("aria-describedby", "destino-foto-resolucao");
    acoes.append(corrigir);
  }
  acoes.append(entregar);

  function descartar() {
    if (url) URL.revokeObjectURL(url);
    url = undefined;
    arquivoPronto = undefined;
  }
  descartarFotoAtual = descartar;
  foto.addEventListener("change", async () => {
    descartar();
    previa.hidden = true;
    previa.removeAttribute("src");
    entregar.disabled = true;
    if (corrigir) corrigir.disabled = true;
    revisao.hidden = true;
    rubrica.replaceChildren();
    status.textContent = "";
    const arquivo = foto.files[0];
    if (!arquivo) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(arquivo.type)
        || arquivo.size === 0 || arquivo.size > 10 * 1024 * 1024) {
      status.textContent = "Escolha uma foto JPG, PNG ou WebP de até 10 MB.";
      return;
    }
    const novaUrl = URL.createObjectURL(arquivo);
    url = novaUrl;
    previa.src = novaUrl;
    try {
      await previa.decode();
      if (url !== novaUrl) return;
      arquivoPronto = arquivo;
      previa.hidden = false;
      entregar.disabled = false;
      if (corrigir) corrigir.disabled = false;
    } catch {
      if (url === novaUrl) {
        descartar();
        status.textContent = "Não foi possível abrir a imagem. Escolha outra foto.";
      }
    }
  });
  painel.append(criar("summary", "", "Responder com foto"), rotulo, foto, previa);
  if (corrigir) {
    const destino = criar("p", "questao-orientacao", "A correção com IA envia a foto à OpenAI.");
    destino.id = "destino-foto-resolucao";
    painel.append(destino);
  }
  painel.append(acoes, status, revisao);
  return painel;
}
