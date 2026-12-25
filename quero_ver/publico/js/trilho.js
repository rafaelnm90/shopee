/**
 * O trilho de streamings, igual nos catálogos e no sorteio: os da pessoa (e "Os meus", que junta todos), os mais comuns e,
 * no seletor do fim, os outros, que são dezenas. Enquanto ela não toca em nenhum, valem os que ela assina.
 */

import { h } from "./base.js";
import { estado } from "./nucleo.js";
import { seletor } from "./pecas.js";
import { SERVICOS, dadosDoServico, doServico, noServico } from "./servicos.js";

const NO_TRILHO = 10;

/** `aoEscolher` roda quando a pessoa toca em outro streaming; `aoSaber`, quando a fonte diz quais existem. */
export function criarTrilho({ aoEscolher, aoSaber }) {
  const el = h("div", { class: "trilho servicos", role: "group", "aria-label": "Streaming" });
  const outros = seletor({ rotulo: "Outros streamings", opcoes: [["", "Outros"]], aoMudar: (id) => id && escolher(id) });
  /** Os streamings que a fonte conhece, na ordem dela; até ela responder, os da lista do app. */
  let servicos = SERVICOS.map((s) => ({ s: s.id, nome: s.nome }));
  let pediu = false;
  let escolhido = "";
  let tocou = false;
  let desenhado = "";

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
    const placas = [...(doDono.length > 1 ? [["meus", "Os meus"]] : []), ...[...doDono, ...resto.slice(0, cabem)].map((id) => [id, nomeDo(id)])];
    // Só refaz as placas quando elas mudam: quem toca numa continua com o foco nela.
    if (JSON.stringify(placas) !== desenhado) {
      desenhado = JSON.stringify(placas);
      el.replaceChildren(...placas.map(([id, nome]) => {
        const { cor, tinta } = id === "meus" ? { cor: "var(--anil)", tinta: "#fff" } : dadosDoServico(id);
        return h("button", { type: "button", class: "placa-botao", dados: { servico: id }, onclick: () => escolher(id), estilo: { "--cor": cor, "--tinta": tinta } }, nome);
      }), outros.el);
    }
    for (const placa of el.querySelectorAll("button")) placa.setAttribute("aria-pressed", String(placa.dataset.servico === escolhido));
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
    el,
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
    /** Há streaming que o TMDB não acompanha: dele não vem catálogo nenhum. */
    acompanhado() {
      return this.ids().some((id) => servicos.some((s) => s.s === id));
    },
  };
}
