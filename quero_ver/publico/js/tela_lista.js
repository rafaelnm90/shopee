/** A tela inicial: a busca, que também cadastra, e a lista do que a pessoa quer ver. */

import { avisar, h, icone, plural } from "./base.js";
import { ORDENS_DA_LISTA, contar, filtrar, oQueTemNaLista, ordenar } from "./filtros.js";
import { adicionarAMao, estado, lista, naLista, novidadeDe } from "./nucleo.js";
import { cartaoDaLista, contagem, explicar, grade, letreiro, linhaDeResultado, quadrosVazios, recado, segmentos, seletor, semFonte } from "./pecas.js";
import { SERVICOS, dadosDoServico } from "./servicos.js";

const MENOR_BUSCA = 2;
const PAUSA_DE_QUEM_DIGITA = 350;
/** Quantos resultados mostram o streaming já na busca: um pedido a mais para cada um. */
const RESULTADOS_COM_ONDE = 8;
/** Com menos títulos que isso, a lista inteira cabe na tela e os filtros só tomariam o lugar dela. */
const COM_FILTRO = 7;

/** O cadastro à mão, para o que a busca não acha. */
function formularioAMao(nome, aoGuardar) {
  let tipo = "filme";
  const campoNome = h("input", { type: "text", required: true, maxlength: 120, value: nome, id: "mao-nome", autocomplete: "off" });
  const campoAno = h("input", { type: "number", min: 1890, max: 2100, inputmode: "numeric", id: "mao-ano" });
  const campoTempo = h("input", { type: "number", min: 1, max: 900, inputmode: "numeric", id: "mao-tempo" });
  const onde = h("select", { id: "mao-onde" }, h("option", { value: "" }, "Não sei"), SERVICOS.map((s) => h("option", { value: s.id }, s.nome)));
  return h("form", {
    class: "formulario",
    onsubmit: (evento) => {
      evento.preventDefault();
      const titulo = campoNome.value.trim();
      if (!titulo) return campoNome.focus();
      const servico = onde.value ? dadosDoServico(onde.value) : null;
      const desfazer = adicionarAMao({ titulo, tipo, ano: Number(campoAno.value) || null, duracao: Number(campoTempo.value) || null, servico });
      avisar(`${titulo} entrou na lista.`, ["Desfazer", desfazer]);
      aoGuardar();
    },
  },
    h("label", { for: "mao-nome" }, "Nome"), campoNome,
    segmentos({ rotulo: "Tipo", opcoes: [["filme", "Filme"], ["serie", "Série"]], valor: tipo, aoMudar: (t) => (tipo = t) }).el,
    h("div", { class: "lado-a-lado" },
      h("div", null, h("label", { for: "mao-ano" }, "Ano"), campoAno),
      h("div", null, h("label", { for: "mao-tempo" }, "Minutos"), campoTempo)),
    h("label", { for: "mao-onde" }, "Onde está"), onde,
    h("button", { type: "submit", class: "botao forte" }, "Pôr na lista"));
}

/** A busca da tela inicial. Com o TMDB, procura enquanto a pessoa digita; com o Claude, só quando ela manda. */
function criarBusca({ aoAbrir }) {
  const campo = h("input", {
    type: "search", id: "campo-busca", placeholder: "Buscar filme ou série", "aria-label": "Buscar filme ou série",
    autocomplete: "off", autocapitalize: "sentences", enterkeyhint: "search", maxlength: 120,
  });
  const limpar = h("button", { type: "button", class: "botao-icone limpar", "aria-label": "Limpar a busca", hidden: true }, icone("fechar"));
  const formulario = h("form", { class: "busca", role: "search" }, icone("busca"), campo, limpar);

  const doDono = grade(linhaDeResultado, { classe: "linhas", rotulo: "Na sua lista" });
  const deFora = grade(linhaDeResultado, { classe: "linhas", rotulo: "Resultados da busca" });
  const tituloDoDono = h("h2", null, "Na sua lista");
  const tituloDeFora = h("h2", null, "Para adicionar");
  const situacao = h("div", { class: "situacao", role: "status" });
  const aMao = h("div", { class: "a-mao" });
  const el = h("div", { class: "achados", hidden: true }, tituloDoDono, doDono.el, tituloDeFora, situacao, deFora.el, aMao);

  let pedido = null;
  let relogio = null;
  let achados = [];
  let procurado = "";
  /** A fonte pode chegar com o nome já digitado: aí a busca convida de novo. */
  const comoEstaAFonte = () => estado.fonte || estado.procurandoFonte;
  let fonteDoConvite = null;

  const texto = () => campo.value.trim();

  function mostrarDoDono() {
    const meus = ordenar(filtrar(lista(), { texto: texto() }), "nome").slice(0, 6);
    doDono.mostrar(meus);
    tituloDoDono.hidden = !meus.length;
    return meus;
  }

  function mostrarAchados() {
    // O que já apareceu em cima, na lista da pessoa, não se repete embaixo.
    const emCima = new Set(doDono.cartoes().keys());
    const novos = achados.filter((t) => !emCima.has(naLista(t)?.id));
    deFora.mostrar(novos);
    tituloDeFora.hidden = !novos.length && !situacao.childNodes.length;
  }

  function dizer(...conteudo) {
    situacao.replaceChildren(...conteudo.filter(Boolean));
    mostrarAchados();
  }

  function oferecerAMao() {
    const nome = texto();
    aMao.replaceChildren(h("button", {
      type: "button", class: "botao", onclick: () => {
        aMao.replaceChildren(formularioAMao(nome, fechar));
        aMao.querySelector("input").focus();
      },
    }, icone("lapis"), "Cadastrar à mão"));
  }

  /** Os streamings de cada resultado chegam depois do nome, um pedido para cada. */
  async function mostrarOnde(titulos, sinal) {
    await Promise.all(titulos.slice(0, RESULTADOS_COM_ONDE).map(async (t) => {
      try {
        t.onde = await estado.fonte.ondeAssistir(t, { sinal });
        deFora.cartoes().get(t.id)?.mostrarOnde(t);
      } catch {
        // Sem essa resposta, a linha só fica sem as placas; a ficha pergunta de novo.
      }
    }));
  }

  async function procurar() {
    clearTimeout(relogio);
    const { fonte } = estado;
    const nome = texto();
    if (!fonte || nome.length < MENOR_BUSCA || nome === procurado) return;
    pedido?.abort();
    const meu = (pedido = new AbortController());
    procurado = nome;
    achados = [];
    const parar = h("button", { type: "button", class: "botao", onclick: () => meu.abort() }, "Parar");
    const andamento = (quantos) => (fonte.automatica
      ? [h("p", { class: "apoio" }, "Procurando…")]
      : [h("p", { class: "apoio pesquisando" }, quantos ? `O Claude está pesquisando. ${plural(quantos, "título achado", "títulos achados")}.` : "O Claude está pesquisando na internet. Pode levar um minuto."), parar]);
    dizer(...andamento(0));
    try {
      const chegaram = await fonte.buscar(nome, {
        sinal: meu.signal,
        aoChegar: (parciais) => {
          achados = parciais;
          dizer(...andamento(parciais.length));
        },
      });
      if (meu !== pedido) return;
      achados = chegaram.slice(0, 20);
      dizer(!achados.length && h("p", { class: "apoio" }, `Nada com o nome "${nome}".`));
      if (fonte.ondeAssistir) mostrarOnde(achados, meu.signal);
    } catch (erro) {
      if (meu !== pedido) return;
      procurado = "";
      const parou = erro.name === "AbortError" || erro.motivo === "parou";
      dizer(h("p", { class: "apoio" }, parou ? "Pesquisa parada." : explicar(erro)), h("button", { type: "button", class: "botao", onclick: procurar }, "Tentar de novo"));
    }
  }

  function convidar() {
    const { fonte } = estado;
    fonteDoConvite = comoEstaAFonte();
    if (!fonte) return dizer(semFonte("buscar títulos novos"));
    if (texto().length < MENOR_BUSCA || fonte.automatica) return dizer();
    dizer(h("button", { type: "button", class: "botao forte largo", onclick: procurar }, icone("busca"), `Procurar "${texto()}" com o Claude`));
  }

  function aoDigitar() {
    const aberta = campo.value.trim().length > 0;
    limpar.hidden = !campo.value;
    if (el.hidden === aberta) {
      el.hidden = !aberta;
      aoAbrir(aberta);
    }
    clearTimeout(relogio);
    if (!aberta || texto() !== procurado) {
      pedido?.abort();
      pedido = null;
      procurado = "";
      achados = [];
    }
    if (!aberta) return;
    mostrarDoDono();
    if (texto() === procurado) return;
    oferecerAMao();
    convidar();
    if (estado.fonte?.automatica) relogio = setTimeout(procurar, PAUSA_DE_QUEM_DIGITA);
  }

  function fechar() {
    campo.value = "";
    aoDigitar();
  }

  campo.addEventListener("input", aoDigitar);
  limpar.addEventListener("click", () => {
    fechar();
    campo.focus();
  });
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    campo.blur();
    procurar();
  });

  return {
    formulario,
    el,
    fechar,
    digitado: () => campo.value,
    aberta: () => !el.hidden,
    /** Abre já procurando um nome, como o que veio do Compartilhar de outro aplicativo. */
    procurarPor(nome) {
      campo.value = nome;
      aoDigitar();
      if (estado.fonte?.automatica) procurar();
    },
    aoMudar() {
      if (el.hidden) return;
      if (comoEstaAFonte() !== fonteDoConvite) {
        convidar();
        if (estado.fonte?.automatica) procurar();
      }
      // Enquanto a pessoa vê os resultados, as linhas ficam onde estão: só o botão de cada uma muda.
      doDono.atualizar();
      deFora.atualizar();
    },
  };
}

export function criarTelaLista() {
  const topo = letreiro();
  const filtro = { estado: "quero", tipo: "", servico: "", genero: "", ordem: "recentes" };
  const grid = grade(cartaoDaLista, { rotulo: "Títulos da lista" });
  const recados = h("div");
  const novidades = h("p", { class: "novidades", hidden: true });

  const mudar = (campo) => (valor) => {
    filtro[campo] = valor;
    desenhar();
  };
  const abas = segmentos({ rotulo: "Mostrar", opcoes: [["quero", "Para ver"], ["visto", "Já vi"]], valor: "quero", aoMudar: mudar("estado") });
  const tipo = seletor({ rotulo: "Tipo", opcoes: [["", "Filme e série"], ["filme", "Filmes"], ["serie", "Séries"]], aoMudar: mudar("tipo") });
  const servico = seletor({ rotulo: "Streaming", opcoes: [["", "Qualquer streaming"]], aoMudar: mudar("servico") });
  const genero = seletor({ rotulo: "Gênero", opcoes: [["", "Qualquer gênero"]], aoMudar: mudar("genero") });
  const ordem = seletor({ rotulo: "Ordem", opcoes: Object.entries(ORDENS_DA_LISTA).map(([v, o]) => [v, o.nome]), aoMudar: mudar("ordem") });
  const seletores = h("div", { class: "trilho filtros" }, tipo.el, servico.el, genero.el, ordem.el);

  const minha = h("div", { class: "minha" }, novidades, abas.el, seletores, grid.el, recados);
  const busca = criarBusca({ aoAbrir: (aberta) => {
    // Com o teclado aberto sobra meia tela: o letreiro sai para os resultados caberem.
    topo.el.hidden = minha.hidden = aberta;
    if (!aberta) desenhar();
  } });
  const el = h("section", { class: "tela", "aria-label": "Minha lista" },
    topo.el,
    h("div", { class: "cabeceira" }, busca.formulario, h("a", { class: "botao-icone", href: "#ajustes", "aria-label": "Ajustes" }, icone("ajustes"))),
    busca.el,
    minha);

  function limparFiltros() {
    Object.assign(filtro, { tipo: "", servico: "", genero: "" });
    for (const s of [tipo, servico, genero]) s.escolher("");
    desenhar();
  }

  function recadoDaVez(todos) {
    if (!todos.length) {
      return recado("Sua lista está vazia", "Busque um nome aí em cima, ou escolha nos catálogos dos streamings e toque no + do cartaz.", ["Ver os catálogos", "#catalogos"]);
    }
    if (filtro.tipo || filtro.servico || filtro.genero) return recado("Nada com esses filtros", "", ["Limpar os filtros", limparFiltros]);
    if (filtro.estado === "visto") return recado("Você ainda não marcou nada como visto", "Abra um título e toque em Já vi. Ele sai do sorteio e vem para cá.");
    return recado("Você já viu tudo da lista", "Hora de pôr mais títulos.", ["Ver os catálogos", "#catalogos"]);
  }

  function mostrarNovidades(paraVer) {
    const chegaram = paraVer.map((t) => [t, novidadeDe(t)]).filter(([, n]) => n);
    novidades.hidden = !chegaram.length;
    novidades.replaceChildren(...chegaram.slice(0, 3).flatMap(([t, n], i) => [
      i ? ", " : "Chegou no que você assina: ",
      h("a", { href: `#t-${t.id}` }, t.titulo),
      ` (${dadosDoServico(n.s, t.onde?.assinatura?.find((s) => s.s === n.s)?.nome).nome})`,
    ]), chegaram.length > 3 ? ` e mais ${chegaram.length - 3}` : "");
  }

  function desenhar() {
    const todos = lista();
    const paraVer = todos.filter((t) => t.estado === "quero");
    topo.escrever({ nome: "Quero ver", baixo: contagem(contar(paraVer)) || (estado.pronto ? "Escolha o primeiro título" : "Abrindo a lista") });
    if (busca.aberta()) return busca.aoMudar();
    if (!estado.pronto) {
      abas.el.hidden = seletores.hidden = true;
      recados.replaceChildren(quadrosVazios(6));
      return;
    }
    abas.el.hidden = !todos.length;
    seletores.hidden = todos.length < COM_FILTRO && !filtro.tipo && !filtro.servico && !filtro.genero;
    abas.escrever("quero", `Para ver ${paraVer.length}`);
    abas.escrever("visto", `Já vi ${todos.length - paraVer.length}`);

    const tem = oQueTemNaLista(todos.filter((t) => t.estado === filtro.estado));
    const { meus } = estado.ajustes;
    filtro.servico = servico.oferecer([["", "Qualquer streaming"], ...(meus.length ? [["meus", "Só os meus"]] : []), ...tem.servicos.map((s) => [s.id, `${s.nome} (${s.quantos})`])], filtro.servico);
    filtro.genero = genero.oferecer([["", "Qualquer gênero"], ...tem.generos.map((g) => [g, g])], filtro.genero);

    const visiveis = ordenar(filtrar(todos, filtro, meus), filtro.ordem);
    grid.mostrar(visiveis);
    recados.replaceChildren(...(visiveis.length ? [] : [recadoDaVez(todos)]));
    if (filtro.estado === "quero") mostrarNovidades(paraVer);
    else novidades.hidden = true;
  }

  return { el, nome: "Minha lista", aoEntrar: desenhar, aoMudar: desenhar, procurarPor: busca.procurarPor, digitado: busca.digitado };
}

