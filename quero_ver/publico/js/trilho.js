/**
 * O trilho de streamings, igual nos catálogos e no sorteio: os da pessoa (e "Os meus", que junta todos) e, separados deles e apagados, os
 * mais comuns que ela não assina, com os outros, que são dezenas, no seletor do fim. Enquanto ela não toca em nenhum, valem os dela.
 */

import { h } from "./base.js";
import { estado } from "./nucleo.js";
import { seletor } from "./pecas.js";
import { NAO_ASSINA, SERVICOS, dadosDoServico, doServico, noServico } from "./servicos.js";

const NO_TRILHO = 10;

/**
 * As placas dos streamings numa fileira, uma acesa por vez: as dos da pessoa, com a cor de cada um no pé, e, depois da divisa, as dos que
 * ela não assina. `fim` é o que mais vai na ponta.
 */
export function criarPlacas({ aoTocar, rotulo = "Streaming", fim = null }) {
  const el = h("div", { class: "trilho servicos", role: "group", "aria-label": rotulo });
  let desenhado = "";
  const placa = (classe) => ([id, nome]) => {
    const { cor, tinta } = id === "meus" ? { cor: "var(--anil)", tinta: "#fff" } : dadosDoServico(id);
    return h("button", { type: "button", class: `placa-botao${classe}`, dados: { servico: id }, onclick: () => aoTocar(id), estilo: { "--cor": cor, "--tinta": tinta } }, nome);
  };
  return {
    el,
    /** `dela` e `deFora` são listas de [id, nome], e `acesa`, o id da que vale. */
    mostrar(dela, deFora, acesa) {
      // Só refaz as placas quando elas mudam: quem toca numa continua com o foco nela.
      if (JSON.stringify([dela, deFora]) !== desenhado) {
        desenhado = JSON.stringify([dela, deFora]);
        const divisa = dela.length && deFora.length ? h("span", { class: "divisa-do-trilho" }, NAO_ASSINA.replace(" ", "\u00a0")) : null;
        el.replaceChildren(...[...dela.map(placa(" minha")), divisa, ...deFora.map(placa(dela.length ? " de-fora" : "")), fim].filter(Boolean));
      }
      for (const botao of el.querySelectorAll("button")) botao.setAttribute("aria-pressed", String(botao.dataset.servico === acesa));
    },
  };
}

/** `aoEscolher` roda quando a pessoa toca em outro streaming; `aoSaber`, quando a fonte diz quais existem. */
export function criarTrilho({ aoEscolher, aoSaber }) {
  const outros = seletor({ rotulo: "Outros streamings", opcoes: [["", "Outros"]], aoMudar: (id) => id && escolher(id) });
  const placas = criarPlacas({ aoTocar: escolher, fim: outros.el });
  /** Os streamings que a fonte conhece, na ordem dela; até ela responder, os da lista do app. */
  let servicos = SERVICOS.map((s) => ({ s: s.id, nome: s.nome }));
  let pediu = false;
  let escolhido = "";
  let tocou = false;

  const meus = () => estado.ajustes.meus;
  const nomeDo = (id) => servicos.find((s) => s.s === id)?.nome || dadosDoServico(id, estado.ajustes.nomes?.[id]).nome;
  const todosOsMeus = () => escolhido === "meus";

  function escolher(id) {
    tocou = true;
    if (escolhido === id) return;
    escolhido = id;
    desenhar();
    aoEscolher();
  }

  function desenhar() {
    const doDono = meus();
    if (!tocou || (todosOsMeus() && doDono.length < 2)) escolhido = doDono.length > 1 ? "meus" : doDono[0] || servicos[0].s;
    const resto = servicos.map((s) => s.s).filter((s) => !doDono.includes(s));
    const cabem = Math.max(3, NO_TRILHO - doDono.length);
    const comNome = (ids) => ids.map((id) => [id, nomeDo(id)]);
    placas.mostrar([...(doDono.length > 1 ? [["meus", "Os meus"]] : []), ...comNome(doDono)], comNome(resto.slice(0, cabem)), escolhido);
    const nosOutros = resto.slice(cabem).sort((a, b) => nomeDo(a).localeCompare(nomeDo(b), "pt-BR"));
    outros.oferecer([["", "Outros"], ...nosOutros.map((id) => [id, nomeDo(id)])], escolhido);
    outros.el.hidden = !nosOutros.length;
  }

  async function pedirServicos() {
    if (pediu || !estado.fonte?.servicos) return;
    pediu = true;
    try {
      servicos = await estado.fonte.servicos();
      desenhar();
      aoSaber();
    } catch {
      pediu = false;
    }
  }

  return {
    el: placas.el,
    entrar() {
      pedirServicos();
      desenhar();
    },
    todosOsMeus,
    qual: () => escolhido,
    /** Os ids que a escolha vale. */
    ids: () => (todosOsMeus() ? meus() : [escolhido]),
    nomeDo,
    nome: () => (todosOsMeus() ? "Meus streamings" : nomeDo(escolhido)),
    /** "na Netflix", "nos seus streamings". */
    em: () => (todosOsMeus() ? "nos seus streamings" : noServico(escolhido, nomeDo(escolhido))),
    /** "da Netflix", "dos seus streamings". */
    de: () => (todosOsMeus() ? "dos seus streamings" : doServico(escolhido, nomeDo(escolhido))),
    /** Os deles que o TMDB acompanha: dos outros não vem catálogo nenhum. */
    acompanhados() {
      return this.ids().filter((id) => servicos.some((s) => s.s === id));
    },
  };
}
