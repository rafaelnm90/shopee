/**
 * A lupa: a busca pelo nome. A da tela inicial procura em todos os streamings; a dos catálogos mostra primeiro o que está
 * no streaming escolhido, e os outros embaixo. É por ela também que a pessoa cadastra à mão o que não existe na fonte. Quando o
 * texto não é o nome de um título, e sim um pedaço do catálogo ("anos 90") ou quem faz os filmes ("Jim Carrey"), quem responde é o
 * recorte_na_tela.js.
 *
 * Com o TMDB, procura enquanto a pessoa digita. Com o Claude, cada pesquisa demora e gasta do limite dela: o que ele já
 * achou antes aparece na hora, e a pesquisa nova só sai de um toque.
 */

import { avisar, h, icone, normalizar, plural, trocarFilhos } from "./base.js";
import { achadosDeAntes, filtrar, lugarDo, porNomeParecido } from "./filtros.js";
import { adicionarAMao, estado, lista, naLista, procurarNaLupa, saberOnde, vendoOnde } from "./nucleo.js";
import { explicar, grupoDeLinhas, linhaDeResultado, opcoesDeStreaming, perguntarOnde, rosto, segmentos, semFonte } from "./pecas.js";
import { oQueFaz, quemEla } from "./pessoas.js";
import { criarRecorteNaTela } from "./recorte_na_tela.js";
import { dadosDoServico } from "./servicos.js";
import { semRepetirObra } from "./titulo.js";

const MENOR_BUSCA = 2;
const PAUSA_DE_QUEM_DIGITA = 350;
/** Quantos da lista da pessoa, e quantos dos que o Claude já achou, aparecem para o que ela digitou. */
const DA_LISTA = 6;
const DE_ANTES = 12;
/** Quanto a busca dos catálogos espera saber onde está cada título, antes de separar os que já se sabe. */
const ESPERA_DO_ONDE = 4000;
/** Onde a guarda deixa o que a busca do Claude achou, ao lado dos catálogos dele, e quantos títulos cabem ali. */
const GAVETA = "busca";
const NA_GAVETA = 100;

/** O que a pesquisa do Claude achou vale para as próximas buscas, para os catálogos e para as sugestões. */
async function guardarAchados(novos) {
  const comOnde = novos.filter((t) => t.onde);
  const guardados = comOnde.length && (await estado.guarda.lerCatalogos().catch(() => null));
  if (!guardados) return;
  const antes = guardados.get(GAVETA)?.itens || [];
  estado.guarda.salvarCatalogo(GAVETA, { em: Date.now(), itens: [...comOnde, ...antes.filter((a) => !comOnde.some((t) => t.id === a.id))].slice(0, NA_GAVETA) });
}

/** O cadastro à mão, para o que a busca não acha. `noServico` é o streaming que já vem escolhido. */
function formularioAMao({ nome, noServico, daTela, aoGuardar }) {
  let tipo = "filme";
  const id = (campo) => `mao-${campo}-${daTela}`;
  const campoNome = h("input", { type: "text", required: true, maxlength: 120, value: nome, id: id("nome"), autocomplete: "off" });
  const campoAno = h("input", { type: "number", min: 1890, max: 2100, inputmode: "numeric", id: id("ano") });
  const campoTempo = h("input", { type: "number", min: 1, max: 900, inputmode: "numeric", id: id("tempo") });
  const onde = h("select", { id: id("onde") }, opcoesDeStreaming(noServico));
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
    h("label", { for: id("nome") }, "Nome"), campoNome,
    segmentos({ rotulo: "Tipo", opcoes: [["filme", "Filme"], ["serie", "Série"]], valor: tipo, aoMudar: (t) => (tipo = t) }).el,
    h("div", { class: "lado-a-lado" },
      h("div", null, h("label", { for: id("ano") }, "Ano"), campoAno),
      h("div", null, h("label", { for: id("tempo") }, "Minutos"), campoTempo)),
    h("label", { for: id("onde") }, "Onde está"), onde,
    h("button", { type: "submit", class: "botao forte" }, "Pôr na lista"));
}

/**
 * `nome` diz de que tela é a busca. `escopo()` devolve os streamings em que a pessoa procura: {ids, nomes, em}, com o `em`
 * dito numa frase ("na Netflix"); null é em todos. `aoAbrir` recebe true quando os resultados tomam a tela, e false quando
 * a tela volta.
 */
export function criarBusca({ nome: daTela, escopo = () => null, aoAbrir }) {
  const campo = h("input", { type: "search", id: `busca-${daTela}`, autocomplete: "off", autocapitalize: "sentences", enterkeyhint: "search", maxlength: 120 });
  const limpar = h("button", { type: "button", class: "botao-icone limpar", "aria-label": "Limpar a busca", hidden: true }, icone("fechar"));
  const lupa = h("button", { type: "submit", class: "lupa", "aria-label": "Buscar" }, icone("busca"));
  const formulario = h("form", { class: "busca", role: "search" }, campo, limpar, lupa);

  const situacao = h("div", { class: "situacao", role: "status" });
  const convite = h("div", { class: "situacao" });
  const linha = (t) => linhaDeResultado(t, {
    primeiros: () => escopo()?.ids || estado.ajustes.meus,
    // Nos catálogos, quem diz que ainda não se sabe é o nome do grupo.
    semOnde: (novo) => (escopo() ? "" : vendoOnde(novo) ? "Vendo onde está…" : "Ainda não sei onde está"),
  });
  const grupos = Array.from({ length: 4 }, () => grupoDeLinhas(linha));
  /** De quem também pode ser o nome: um toque mostra os trabalhos dessa pessoa. */
  const asPessoas = h("div", { class: "trilho pessoas", role: "group", "aria-label": "Pessoas", hidden: true });
  const mais = h("button", { type: "button", class: "botao", onclick: trazerMais }, "Mais resultados");
  const aMao = h("div");
  const peloNome = h("div", { class: "achados" }, convite, situacao, asPessoas, grupos.map((g) => g.el), h("div", { class: "pe-da-busca" }, mais, aMao));
  const doRecorte = criarRecorteNaTela({ escopo, linha, aoAndar: arrumarALupa, aoEscolher: procurar });
  const el = h("div", { hidden: true }, doRecorte.el, peloNome);

  let relogio = null;
  let pedido = null;
  /** Falta resposta: os nomes ainda chegam, ou já chegaram e falta o onde. */
  let andamento = false;
  /** Por que a busca não respondeu, nas palavras da tela. */
  let falha = "";
  /** O que a fonte respondeu para o texto `procurado`, no Claude com a pesquisa voltada para os streamings `procuradoEm`. */
  let itens = [];
  let procurado = "";
  let procuradoEm = [];
  let pagina = 0;
  let temMais = false;
  /** As pessoas que o texto também pode ser, e o texto de que ela só quer os títulos, como o que veio do Compartilhar. */
  let oferecidas = [];
  let soTitulos = "";
  /** O que o Claude já achou em outras pesquisas. */
  let guardados = [];
  /** Destes e da lista da pessoa, os que têm o texto no nome. */
  let deAntes = [];
  let daLista = [];
  /** Para que texto e com que fonte a tela foi montada: mudou, ela começa de novo. */
  let olhado = "";
  let vista = "";
  let comLista = false;
  let dito = "";
  let rolagem = 0;

  const texto = () => campo.value.trim();
  const queFonte = () => estado.fonte?.nome || String(estado.procurandoFonte);
  const emQuais = () => escopo()?.ids || [];
  /** A resposta do TMDB vale para todos os streamings; o Claude procura pensando em alguns. */
  const valeAqui = () => estado.fonte.automatica || emQuais().every((id) => procuradoEm.includes(id));

  /** Os grupos da tela: [nome, títulos]. Na inicial, o que já está na lista e o que não está; nos catálogos, por lugar. */
  function emGrupos() {
    const onde = escopo();
    if (!onde) {
      const emCima = new Set(daLista.map((t) => t.id));
      return [["Na sua lista", daLista], ["Para adicionar", semRepetirObra([...itens, ...deAntes]).filter((t) => !emCima.has(naLista(t)?.id))]];
    }
    const todos = semRepetirObra([...itens, ...daLista, ...deAntes]);
    const em = (lugar) => todos.filter((t) => lugarDo(t, onde.ids) === lugar);
    return [
      [onde.em[0].toUpperCase() + onde.em.slice(1), em("aqui")],
      ["Em outros streamings", em("outros")],
      ["Fora dos streamings", em("fora")],
      [andamento ? "Vendo onde estão" : "Falta ver onde estão", em("sem-saber")],
    ];
  }

  const frase = (dita, classe = "apoio") => h("p", { class: classe }, dita);

  /** Passando para outro streaming, o que já veio só muda de grupo. Outra pesquisa, agora pensando nele, fica para quem quiser. */
  const conferirAqui = () => (valeAqui() ? [] : [h("button", { type: "button", class: "botao", onclick: procurar }, icone("busca"), "Conferir com o Claude")]);

  function desenhar() {
    const { fonte } = estado;
    const nome = texto();
    const quais = emGrupos();
    const vazio = !quais.some(([, titulos]) => titulos.length);
    const parado = Boolean(fonte) && !andamento && !falha;
    const respondido = parado && procurado === nome;
    grupos.forEach((grupo, i) => {
      const [titulo, titulos] = quais[i] || ["", []];
      const nadaAqui = !i && escopo() && respondido && !vazio && !titulos.length;
      grupo.mostrar({ nome: titulo, titulos, dizer: nadaAqui ? [frase(`Nada com esse nome ${escopo().em}.`), ...conferirAqui()] : [] });
    });
    const convida = parado && !respondido && !fonte.automatica && nome.length >= MENOR_BUSCA;
    convite.replaceChildren(...(convida ? [h("button", { type: "button", class: "botao forte largo", onclick: procurar }, icone("busca"), `Procurar "${nome}" com o Claude`)] : []));
    dizer(oQueDizer({ vazio, respondido }));
    asPessoas.hidden = !oferecidas.length;
    trocarFilhos(asPessoas, oferecidas.map((p) => h("button", { type: "button", class: "pessoa", onclick: () => escolherPessoa(p) },
      rosto(p), h("span", null, h("strong", null, p.nome), h("span", { class: "apoio" }, oQueFaz(p))))));
    arrumarALupa();
    mais.hidden = !temMais || andamento;
  }

  /** A lupa pulsa enquanto falta resposta. */
  function arrumarALupa() {
    formulario.classList.toggle("procurando", doRecorte.valendo() ? doRecorte.andando() : andamento);
  }

  /** Só troca a situação quando ela muda: o leitor de tela lê de novo o que é trocado ali. */
  function dizer(partes) {
    const agora = partes.map((p) => p.textContent).join("|");
    if (agora === dito && partes.length === situacao.children.length) return;
    dito = agora;
    trocarFilhos(situacao, partes);
  }

  function oQueDizer({ vazio, respondido }) {
    const { fonte } = estado;
    if (!fonte) return [semFonte("buscar títulos novos")];
    if (falha) return [frase(falha), h("button", { type: "button", class: "botao", onclick: procurar }, "Tentar de novo")];
    if (andamento && !fonte.automatica) {
      const quantos = itens.length;
      const jaVeio = quantos ? `${plural(quantos, "título achado", "títulos achados")}. O Claude está vendo onde ${quantos === 1 ? "ele está" : "eles estão"}, e isso leva um ou dois minutos.`
        : "O Claude está procurando. Primeiro vêm os nomes; depois, onde cada um está.";
      return [frase(jaVeio, "apoio pesquisando"), h("button", { type: "button", class: "botao", onclick: () => pedido?.abort() }, "Parar")];
    }
    // Com resultado na tela, quem mostra que falta resposta é a lupa: uma frase que vai e vem empurraria as linhas.
    if (andamento) return vazio ? [frase("Procurando…")] : [];
    return respondido && vazio ? [frase(`Nada com o nome "${texto()}".`), ...conferirAqui()] : [];
  }

  /** Os da lista e os de antes que têm o texto no nome. As linhas ficam assim até o texto mudar, mesmo que a lista mude. */
  function olharOQueTem() {
    comLista = estado.pronto;
    const { nome, tipo } = quemEla(texto());
    daLista = porNomeParecido(lista(), nome).filter((t) => !tipo || t.tipo === tipo).slice(0, DA_LISTA);
    deAntes = porNomeParecido(guardados, texto()).slice(0, DE_ANTES);
  }

  async function lembrarDeAntes() {
    if (estado.fonte?.automatica || !estado.guarda) return;
    guardados = achadosDeAntes(await estado.guarda.lerCatalogos().catch(() => new Map()));
    if (el.hidden) return;
    olharOQueTem();
    desenhar();
  }

  /** Pergunta ao TMDB onde está cada um. */
  async function verOnde(titulos, meu) {
    // Nos catálogos a resposta muda a linha de grupo: elas mudam todas juntas, para a tela não ficar pulando.
    let juntas = Boolean(escopo());
    const cansou = setTimeout(() => {
      juntas = false;
      if (meu === pedido) desenhar();
    }, ESPERA_DO_ONDE);
    await Promise.all(titulos.map(async (t) => {
      const achado = await perguntarOnde(t, meu.signal);
      if (!achado || meu !== pedido) return;
      Object.assign(t, { onde: achado.onde, ondeEm: achado.ondeEm });
      if (!juntas) desenhar();
    }));
    clearTimeout(cansou);
  }

  /** O que chegou na busca `meu`. A que a pessoa largou ainda diz onde está o que ela já pôs na lista. */
  function receber(novos, meu) {
    novos.forEach(saberOnde);
    if (meu !== pedido) return;
    itens = novos;
    procurarNaLupa(meu, novos);
    desenhar();
  }

  /** A busca de antes não interessa mais: o texto mudou, ou vai começar outra. */
  function largar() {
    clearTimeout(relogio);
    if (pedido) {
      pedido.abort();
      procurarNaLupa(pedido, null);
    }
    pedido = null;
    procurado = falha = "";
    andamento = temMais = false;
  }

  async function procurar() {
    const { fonte } = estado;
    const nome = texto();
    peloNome.hidden = doRecorte.procurar();
    arrumarALupa();
    if (peloNome.hidden) return;
    if (!fonte || nome.length < MENOR_BUSCA || (procurado === nome && (andamento || valeAqui()))) return;
    largar();
    const meu = (pedido = new AbortController());
    procurado = nome;
    procuradoEm = emQuais();
    andamento = true;
    procurarNaLupa(meu, []);
    desenhar();
    try {
      const resposta = await fonte.buscar(nome, { sinal: meu.signal, servicos: escopo()?.nomes, aoChegar: (parciais) => receber(parciais, meu) });
      const quem = meu === pedido && !doRecorte.entendeu() && (await fonte.deQuem?.(nome, resposta, { sinal: meu.signal }).catch(() => null));
      if (quem?.pessoa && nome !== soTitulos && (await abrirPessoa(quem, meu))) return;
      // A que não abriu fica ali, para tentar de novo.
      if (quem && meu === pedido) oferecidas = [quem.pessoa, ...quem.outras.filter((p) => p.id !== quem.pessoa?.id)].filter(Boolean);
      receber(resposta.itens, meu);
      if (!fonte.automatica) {
        guardarAchados(resposta.itens);
        guardados = [...resposta.itens.filter((t) => t.onde), ...guardados];
      }
      if (meu !== pedido) return;
      pagina = 1;
      ({ temMais } = resposta);
      if (fonte.ondeAssistir) await verOnde(resposta.itens, meu);
      if (meu !== pedido) return;
      if (resposta.semOnde) falha = `${explicar(resposta.semOnde)} Faltou ver onde eles estão.`;
    } catch (erro) {
      if (meu !== pedido) return;
      falha = explicar(erro);
    } finally {
      procurarNaLupa(meu, null);
    }
    andamento = false;
    if (falha) procurado = "";
    desenhar();
  }

  /** Os trabalhos de alguém, no lugar dos títulos que têm esse nome. Devolve se abriu: sem nenhum ou sem a resposta, ficam os títulos. */
  async function abrirPessoa({ pessoa, tipo }, meu) {
    const trabalhos = await estado.fonte.trabalhos(pessoa, { sinal: meu.signal }).catch(() => []);
    if (meu !== pedido || !trabalhos.length) return false;
    largar();
    oferecidas = [];
    peloNome.hidden = true;
    doRecorte.mostrarPessoa(pessoa, trabalhos, tipo);
    return true;
  }

  /** O toque numa das pessoas oferecidas: o nome dela vai para o campo, e quem diz o que faltou, se faltar, é a busca por ele. */
  async function escolherPessoa(pessoa) {
    campo.value = pessoa.nome;
    aoDigitar();
    largar();
    const meu = (pedido = new AbortController());
    andamento = true;
    arrumarALupa();
    if (!(await abrirPessoa({ pessoa }, meu)) && meu === pedido) procurar();
  }

  /** A página seguinte do TMDB. */
  async function trazerMais() {
    const meu = pedido;
    mais.disabled = true;
    try {
      const resposta = await estado.fonte.buscar(procurado, { sinal: meu.signal, pagina: pagina + 1 });
      if (meu !== pedido) return;
      pagina++;
      ({ temMais } = resposta);
      andamento = true;
      receber([...itens, ...resposta.itens], meu);
      await verOnde(resposta.itens, meu);
      if (meu !== pedido) return;
      andamento = false;
      desenhar();
    } catch (erro) {
      if (meu === pedido) avisar(explicar(erro));
    } finally {
      procurarNaLupa(meu, null);
      mais.disabled = false;
    }
  }

  function oferecerAMao() {
    aMao.replaceChildren(h("button", {
      type: "button", class: "botao", onclick: () => {
        const ids = escopo()?.ids || [];
        aMao.replaceChildren(formularioAMao({ nome: texto(), noServico: ids.length === 1 ? ids[0] : "", daTela, aoGuardar: fechar }));
        aMao.querySelector("input").focus();
      },
    }, icone("lapis"), "Cadastrar à mão"));
  }

  function abrirOuFechar(aberta) {
    if (el.hidden !== aberta) return;
    if (aberta) {
      rolagem = scrollY;
      lembrarDeAntes();
    }
    el.hidden = !aberta;
    aoAbrir(aberta);
    scrollTo(0, aberta ? 0 : rolagem);
  }

  function aoDigitar() {
    const nome = texto();
    limpar.hidden = !campo.value;
    abrirOuFechar(nome.length > 0);
    if (nome === olhado && queFonte() === vista) return;
    olhado = nome;
    vista = queFonte();
    largar();
    // Até a resposta nova chegar, ficam os que ainda servem: a tela não pisca a cada letra.
    itens = nome ? filtrar(itens, { texto: nome }) : [];
    oferecidas = nome ? oferecidas.filter((p) => normalizar(p.nome).includes(normalizar(nome))) : [];
    if (!nome) return doRecorte.fechar();
    peloNome.hidden = doRecorte.ler(nome);
    olharOQueTem();
    oferecerAMao();
    desenhar();
    if (estado.fonte?.automatica) relogio = setTimeout(procurar, PAUSA_DE_QUEM_DIGITA);
  }

  function fechar() {
    campo.value = "";
    aoDigitar();
  }

  /** O campo diz em que streamings a lupa procura. */
  function dizerOnde() {
    const dica = `Buscar ${escopo()?.em || "em todos os streamings"}`;
    // O catálogo de outro streaming abre do começo.
    if (dica !== campo.placeholder) rolagem = 0;
    campo.placeholder = dica;
    campo.setAttribute("aria-label", dica);
    if (el.hidden) return;
    desenhar();
    doRecorte.aoMudar();
  }

  campo.addEventListener("input", aoDigitar);
  limpar.addEventListener("click", () => {
    fechar();
    campo.focus();
  });
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    if (!texto()) return campo.focus();
    campo.blur();
    procurar();
  });
  dizerOnde();

  return {
    formulario,
    el,
    digitado: () => campo.value,
    aberta: () => !el.hidden,
    /** A pessoa passou para outro streaming. */
    aoTrocarEscopo: dizerOnde,
    /** Abre já procurando um nome, como o que veio do Compartilhar de outro aplicativo. */
    procurarPor(nome) {
      campo.value = nome;
      aoDigitar();
      soTitulos = nome;
      doRecorte.peloNome();
      if (estado.fonte?.automatica) procurar();
    },
    aoMudar() {
      if (el.hidden) return;
      if (queFonte() !== vista) {
        lembrarDeAntes();
        return aoDigitar();
      }
      if (estado.pronto !== comLista) olharOQueTem();
      // O que está na lista pode ter ganhado o onde agora.
      daLista = daLista.map((t) => estado.titulos.get(t.id) || t);
      desenhar();
      doRecorte.aoMudar();
    },
  };
}
