/**
 * A prateleira Na ordem, da ficha: os filmes, as séries e os desenhos da mesma história, do primeiro ao último, com o desta ficha à vista e
 * o que a pessoa já viu de cada um. Os números são só dos que fazem falta: os complementos e as outras versões aparecem no lugar deles, sem
 * número. Embaixo, o que falta ver antes deste e o botão que põe na lista, de uma vez, os que ainda não estão nela. A ordem vem do
 * `naOrdem` da fonte; enquanto ele não responde, e na fonte que não tem um, valem os de antes, que o título já sabe.
 */

import { avisar, h, icone, plural, trocarFilhos } from "./base.js";
import { mesmoEpisodio, sigla } from "./episodios.js";
import { semLugar, vistoNaOrdem } from "./filtros.js";
import { adicionarTodos, editar, estado, naLista, pularNaOrdem, pulou } from "./nucleo.js";
import { cartaoDoCatalogo, conhecidos, prateleira } from "./pecas.js";

/** Quanto a saga inteira pode demorar a chegar. */
const ESPERA = 60_000;
const O_PRIMEIRO = { temporada: 1, episodio: 1 };

/** `aoChegar(id)` avisa que chegou a ordem de um título. */
export function criarOrdemDaFicha({ aoChegar }) {
  /** O título da ficha de agora. */
  let t = null;
  /** A ordem de cada título pedida nesta abertura do app, null até chegar. A que falhou sai daqui, e a ficha seguinte pede de novo. */
  const ordens = new Map();
  /** O que a prateleira de agora diz de cada um, pelo id: {lugar, este, visto, pulado, opcional, outraVersao, comecado, ate, semOnde}. */
  let marcas = new Map();
  /** Os da prateleira de agora que ainda não estão na lista. */
  let foraDaLista = [];
  // Sem a conta de até onde a prateleira passou: "2 de 4" embaixo do "1º" diria outra coisa.
  const fila = prateleira((outro) => cartaoDoCatalogo(outro, fitaDe), { nome: "Na ordem", onde: "" });
  fila.el.classList.add("da-ficha", "da-ordem");
  fila.el.hidden = true;

  /** A fita colada na capa: o lugar na ordem e o que falta ver dele. A deste acende. */
  function fitaDe(outro) {
    const { lugar, este, visto, pulado, outraVersao, comecado, ate, semOnde } = marcas.get(outro.id);
    const oQue = este ? "este" : visto ? "visto" : pulado ? "pulado" : outro.ano > new Date().getFullYear() ? `em ${outro.ano}`
      : outraVersao ? "outra versão" : !lugar ? "opcional" : semOnde ? "sem streaming" : ate ? `até ${sigla(outro, ate)}` : comecado && "vendo";
    return { texto: [lugar && `${lugar}º`, oQue].filter(Boolean).join(" · "), apagada: !este };
  }

  async function pedir({ id, tmdb, tipo }) {
    if (!estado.fonte?.naOrdem || !tmdb || ordens.has(id)) return;
    ordens.set(id, null);
    try {
      ordens.set(id, await estado.fonte.naOrdem({ id, tmdb, tipo }, { sinal: AbortSignal.timeout(ESPERA) }));
      aoChegar(id);
    } catch {
      ordens.delete(id);
    }
  }

  const quaisFaltam = (antes) => antes.filter((f) => !f.opcional && !f.visto && !f.pulado && !f.semOnde);
  const comAno = (outro) => [h("a", { class: "elo", href: `#t-${outro.id}` }, outro.titulo), outro.ate ? `, até o ${sigla(outro, outro.ate)}` : outro.ano ? `, de ${outro.ano}` : ""];

  /**
   * O que dizer embaixo da prateleira: o que falta antes deste ou, de quem já o viu, o que vem depois. Quem conta a história de novo
   * (`deNovo`) e as sagas em que cada um é uma história inteira (`soltos`) não prendem a pessoa à ordem, e aqui se diz isso.
   */
  function recado(antes, depois, { deNovo, soltos }) {
    if (pulou(t)) return ["Você pulou este: os que vêm depois não esperam por ele."];
    if (t.foraDeOrdem) return ["Você quis ver este sem esperar os de antes."];
    if (t.estado === "visto") {
      const seguintes = depois.filter((f) => !f.visto && !f.pulado && !f.semOnde);
      const seguinte = seguintes.find((f) => !f.opcional) || seguintes[0];
      return seguinte ? ["O próximo é ", ...comAno(seguinte), "."] : [];
    }
    const precisa = antes.filter((f) => !f.opcional);
    if (!precisa.length) {
      if (deNovo) return ["Esta é outra versão da história: dá para ver sem os outros."];
      if (soltos) return ["Cada um é uma história inteira: dá para ver em qualquer ordem."];
      return [antes.every((f) => f.outraVersao) ? "É por este que a história começa." : "Dá para ver este sem os de antes."];
    }
    const faltam = quaisFaltam(precisa);
    const semEles = deNovo ? " Este conta a história de novo, desde o começo: dá para ver sem os outros." : "";
    if (faltam.length && t.vistos) return [`Você já começou este. ${plural(faltam.length, "outro vem", "outros vêm")} antes dele, e você ainda não viu.`];
    if (faltam.length === 1) return ["Falta um antes deste: ", ...comAno(faltam[0]), `.${semEles}`];
    if (faltam.length) return [`Faltam ${faltam.length} antes deste. Comece por `, ...comAno(faltam[0]), `.${semEles}`];
    if (precisa.some((f) => !f.visto && !f.pulado)) return ["O que falta ver antes deste não está em nenhum streaming do Brasil."];
    return [precisa.some((f) => f.pulado) ? "Você já viu ou pulou o que vem antes deste." : "Você já viu o que vem antes deste."];
  }

  /**
   * O que a pessoa pode mudar na ordem deste: voltar atrás no que disse no sorteio ou, do que conta a história de novo, não esperar os
   * outros.
   */
  function mudarAOrdem(antes, { deNovo }) {
    if (pulou(t)) return h("button", { type: "button", class: "botao", onclick: () => pularNaOrdem(t, false) }, "Não pular mais");
    if (t.foraDeOrdem) return h("button", { type: "button", class: "botao", onclick: () => editar(t.id, { foraDeOrdem: null }) }, "Voltar à ordem");
    return deNovo && t.estado === "quero" && !t.vistos && quaisFaltam(antes).length > 0
      && h("button", { type: "button", class: "botao", onclick: () => editar(t.id, { foraDeOrdem: true }) }, "Ver sem esperar os outros");
  }

  /** Põe na lista, num toque só, todos os que ainda não estão nela: uma saga pode ter dezenas. */
  function porTodos() {
    const entram = foraDaLista;
    avisar(`${entram.length} títulos entraram na lista.`, ["Desfazer", adicionarTodos(entram.map((f) => conhecidos.get(f.id) || f))]);
  }

  /** Um dos outros da saga, com o que a pessoa já fez dele. */
  function inteiro({ ate, semOnde, opcional, outraVersao, ...f }) {
    const titulo = { tipo: "filme", generos: t.generos, ...f };
    const daLista = naLista(titulo);
    const outro = { ...(daLista || titulo), ate };
    return { ...outro, opcional, outraVersao, visto: vistoNaOrdem(outro), pulado: pulou(outro), semOnde: daLista ? semLugar(daLista) : semOnde };
  }

  return {
    el: fila.el,
    /** `pronta` diz que a ficha já chegou inteira: só então a ordem é pedida. */
    mostrar(novo, pronta) {
      t = novo;
      if (t && pronta) pedir(t);
      const saga = (t && (ordens.get(t.id) || t.sequencia)) || {};
      const { antes = [], depois = [], soltos } = saga;
      fila.el.hidden = !antes.length && !depois.length;
      if (fila.el.hidden) return;
      const [osDeAntes, osDeDepois] = [antes.map(inteiro), depois.map(inteiro)];
      const todos = [...osDeAntes, { ...t, este: true }, ...osDeDepois];
      const conta = (f) => (soltos ? !f.outraVersao : !f.opcional);
      let lugar = 0;
      marcas = new Map(todos.map((f) => [f.id, { ...f, lugar: conta(f) ? ++lugar : null, comecado: Boolean(f.vistos), ate: mesmoEpisodio(f.ate, O_PRIMEIRO) ? null : f.ate }]));
      const cartoes = todos.map(({ este, visto, pulado, opcional, outraVersao, semOnde, ate, ...f }) => f);
      fila.mostrar(cartoes, { em: osDeAntes.length });
      const dito = recado(osDeAntes, osDeDepois, saga);
      // O que a pessoa pulou não volta para a lista.
      foraDaLista = cartoes.filter((f) => !naLista(f) && !pulou(f));
      trocarFilhos(fila.pe, [
        dito.length > 0 && h("p", { class: "apoio" }, dito),
        mudarAOrdem(osDeAntes, saga),
        foraDaLista.length > 1 && h("button", { type: "button", class: "botao", onclick: porTodos }, icone("mais"), `Pôr na lista os ${foraDaLista.length} que faltam`),
      ].filter(Boolean));
    },
  };
}
