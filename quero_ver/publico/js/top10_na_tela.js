/**
 * A prateleira do Top 10, na tela inicial: um streaming por vez, os filmes ou as séries dele, na ordem que ele mesmo publica. De quem não
 * publica, ou quando a lista dele não vem, são os mais em alta nele pelo TMDB, e a prateleira diz isso. Enquanto ela não aparece na tela,
 * nada é perguntado: a lista oficial gasta das perguntas do mês (servidor/top10.js).
 */

import { h, hoje, noDia, trocarFilhos } from "./base.js";
import { estado } from "./nucleo.js";
import { caixinhasVazias, cartaoDoCatalogo, explicar, prateleira, recado, segmentos } from "./pecas.js";
import { COM_TOP_10, DO_CLARO, dadosDoServico, doServico, noServico } from "./servicos.js";
import { criarPlacas } from "./trilho.js";

const QUANTOS = 10;
/** Por quanto tempo, com o app aberto, vale a lista que já veio. */
const VALE = 60 * 60 * 1000;
/** Os dois lados: o nome da lista na resposta do servidor e como se diz. */
const LADOS = { filme: ["filmes", "filmes", "Estes são os filmes"], serie: ["series", "séries", "Estas são as séries"] };

export function criarTop10() {
  const placas = criarPlacas({ rotulo: "Streaming do Top 10", aoTocar: escolher });
  const tipos = segmentos({ rotulo: "Filmes ou séries do Top 10", opcoes: [["filme", "Filmes"], ["serie", "Séries"]], valor: "filme", aoMudar(novo) {
    tipo = novo;
    procurar();
  } });
  /** O lugar de cada título da prateleira, por id. */
  let lugares = new Map();
  const numero = (t) => ({ texto: String(lugares.get(t.id)), cor: "no-top", dito: `${lugares.get(t.id)}º lugar` });
  const caixas = prateleira((t) => cartaoDoCatalogo(t, numero), { nome: "Top 10", onde: "no Top 10" });
  const { el } = caixas;
  el.classList.add("top-10");
  el.firstElementChild.after(placas.el, tipos.el);
  el.hidden = true;

  let tipo = "filme";
  /** O streaming que a pessoa tocou; enquanto não toca, vale o primeiro. */
  let tocado = "";
  /** Os streamings de que o TMDB tem o catálogo, [{s, nome}], quando ele já disse. */
  let acompanhados = [];
  let perguntou = false;
  let aVista = false;
  let naTela = "";
  let desde = 0;
  let vez = 0;
  let pedido = null;
  const oficiais = new Map();

  const nomeDo = (id) => acompanhados.find((s) => s.s === id)?.nome || dadosDoServico(id, estado.ajustes.nomes?.[id]).nome;
  /** Os que têm lista: os dela, com os que publicam a sua na frente, e, dos outros, só estes. */
  function quais() {
    const { meus } = estado.ajustes;
    const publica = (id) => COM_TOP_10.includes(id);
    return [
      [...meus.filter(publica), ...meus.filter((id) => !publica(id) && acompanhados.some((s) => s.s === id))],
      COM_TOP_10.filter((id) => !meus.includes(id)),
    ];
  }
  const qual = () => (quais().flat().includes(tocado) ? tocado : quais().flat()[0]);

  function escolher(id) {
    tocado = id;
    desenhar();
  }

  /** O Top 10 que o streaming publica; null quando a resposta não veio. */
  async function oficial(id) {
    const guardado = oficiais.get(id);
    if (guardado && Date.now() - guardado.veio < VALE) return guardado.listas;
    const listas = await estado.fonte.top10(id).catch(() => null);
    if (listas) oficiais.set(id, { listas, veio: Date.now() });
    return listas;
  }

  /** O que pôr na prateleira: os títulos, com o `lugar` de cada um, e de onde eles vêm. */
  async function buscar(id, sinal) {
    const [lista, nome, estes] = LADOS[tipo];
    const dele = doServico(id, nomeDo(id));
    const publica = COM_TOP_10.includes(id);
    const listas = publica ? await oficial(id) : null;
    const itens = listas?.[lista] || [];
    if (itens.length) {
      const vieram = itens.length < QUANTOS ? ` ${itens.length === 1 ? "Veio" : "Vieram"} ${itens.length} dos ${QUANTOS}.` : "";
      return { itens, dizer: `Top 10 oficial ${dele}, conferido ${noDia(hoje(new Date(listas.em)))}.${vieram}` };
    }
    const porque = !publica ? `Não achei um Top 10 oficial ${dele}.` : listas ? `O Top 10 ${dele} não traz ${nome} agora.` : `O Top 10 ${dele} não veio agora.`;
    const emAlta = await estado.fonte.catalogo({ ids: [id], tipo }, { sinal });
    return {
      itens: emAlta.itens.slice(0, QUANTOS).map((t, i) => ({ ...t, lugar: i + 1 })),
      dizer: `${porque} ${estes} mais em alta lá.`,
      deNovo: publica && !listas,
    };
  }

  function mostrar(itens, { dizer = "", vazia = null } = {}) {
    lugares = new Map(itens.map((t) => [t.id, t.lugar]));
    caixas.mostrar(itens, { vazia });
    trocarFilhos(caixas.pe, [dizer, dizer && qual() === "claro" && DO_CLARO].filter(Boolean).map((texto) => h("p", { class: "apoio" }, texto)));
  }

  async function procurar({ outraVez = false } = {}) {
    const id = qual();
    const agora = [estado.fonte.nome, id, tipo].join("|");
    const mesma = agora === naTela;
    if (mesma && !outraVez && Date.now() - desde < VALE) return caixas.atualizar();
    const minha = ++vez;
    pedido?.abort();
    pedido = new AbortController();
    [naTela, desde] = [agora, Date.now()];
    if (!mesma || outraVez) mostrar([], { vazia: caixinhasVazias(4, "vagas") });
    try {
      const { itens, dizer, deNovo } = await buscar(id, pedido.signal);
      if (minha !== vez) return;
      mostrar(itens, itens.length ? { dizer } : { vazia: recado("", `Não achei ${LADOS[tipo][1]} ${noServico(id, nomeDo(id))}.`) });
      // A lista que não veio é pedida de novo na próxima vez que a prateleira aparecer.
      if (deNovo) desde = 0;
    } catch (erro) {
      if (minha !== vez) return;
      desde = 0;
      mostrar([], { vazia: recado("", explicar(erro), ["Tentar de novo", () => procurar({ outraVez: true })]) });
    }
  }

  function desenhar() {
    // Antes de a pessoa dizer o que assina, a lista pedida seria a de um streaming que pode não ser dela.
    el.hidden = !estado.pronto || !estado.ajustes.comecou || !estado.fonte?.automatica;
    if (el.hidden) return;
    placas.mostrar(...quais().map((ids) => ids.map((id) => [id, nomeDo(id)])), qual());
    if (!aVista) return;
    if (!perguntou) {
      perguntou = true;
      estado.fonte.servicos().then((todos) => {
        acompanhados = todos;
        desenhar();
      }, () => (perguntou = false));
    }
    procurar();
  }

  new IntersectionObserver(([{ isIntersecting }]) => {
    aVista = isIntersecting;
    if (aVista) desenhar();
  }, { rootMargin: "300px" }).observe(el);

  return { el, desenhar };
}
