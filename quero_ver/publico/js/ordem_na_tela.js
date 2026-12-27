/**
 * As duas prateleiras da história de um título, na ficha dele. Na ordem tem os filmes, as séries e os desenhos dela, do primeiro ao
 * último, com o desta ficha à vista e, em verde, o que a pessoa já viu. Os números são só dos que fazem falta: os complementos aparecem
 * no lugar deles, sem número. Outras versões, embaixo, tem os que contam a mesma história de outro jeito, e que ninguém precisa ver. O pé
 * de cada uma diz o que falta ver antes deste e põe na lista, de uma vez, os que ainda não estão nela. A ordem vem do `naOrdem` da fonte;
 * enquanto ele não responde, e na fonte que não tem um, valem os de antes, que o título já sabe.
 */

import { avisar, h, icone, plural, trocarFilhos } from "./base.js";
import { comecou, mesmoEpisodio, sigla } from "./episodios.js";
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
  /**
   * O que as prateleiras de agora dizem de cada um, pelo id: {este, lugar, versao, visto, pulado, comecado, ate, semOnde}. A `versao` é a
   * marca de quem está em Outras versões.
   */
  let marcas = new Map();
  // Sem a conta de até onde a prateleira passou: "2 de 4" embaixo do "1º" diria outra coisa.
  const [fila, versoes] = ["Na ordem", "Outras versões"].map((nome) => prateleira((outro) => cartaoDoCatalogo(outro, fitaDe), { nome, onde: "" }));
  for (const { el } of [fila, versoes]) {
    el.classList.add("da-ficha", "da-historia");
    el.hidden = true;
  }
  fila.el.classList.add("da-ordem");

  /** A fita colada na capa: o lugar na ordem e o que falta ver dele. A deste acende, e a do que a pessoa já viu é verde. */
  function fitaDe(outro) {
    const { lugar, este, visto, pulado, versao, comecado, ate, semOnde } = marcas.get(outro.id);
    const oQue = este ? "este" : visto ? "visto" : pulado ? "pulado" : outro.ano > new Date().getFullYear() ? `em ${outro.ano}`
      : !lugar && !versao ? "opcional" : semOnde ? "sem streaming" : ate ? `até ${sigla(outro, ate)}` : comecado && "vendo";
    const texto = [lugar && `${lugar}º`, oQue].filter(Boolean).join(" · ");
    return texto && { texto, cor: este ? "" : visto ? "visto" : "apagado" };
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
   * O que dizer embaixo da ordem: o que falta antes deste ou, de quem já o viu, o que vem depois. Quem conta a história de novo
   * (`deNovo`) e os de uma saga em que cada um costuma ser uma história inteira (`inteiras`) seguem a ordem como os outros, mas dá para
   * ver um deles sem ela, e aqui se diz isso.
   */
  function recado(antes, depois, { deNovo, inteiras }) {
    if (pulou(t)) return ["Você pulou este: os que vêm depois não esperam por ele."];
    if (t.foraDeOrdem) return ["Você quis ver este sem esperar os de antes."];
    if (t.estado === "visto") {
      const seguintes = depois.filter((f) => !f.visto && !f.pulado && !f.semOnde);
      const seguinte = seguintes.find((f) => !f.opcional) || seguintes[0];
      return seguinte ? ["O próximo é ", ...comAno(seguinte), "."] : [];
    }
    const precisa = antes.filter((f) => !f.opcional);
    if (!precisa.length) return [antes.length ? "Dá para ver este sem os de antes." : "É por este que a história começa."];
    const faltam = quaisFaltam(precisa);
    const semEles = deNovo ? " Este conta a história de novo, desde o começo: dá para ver sem os outros."
      : inteiras ? " Cada um costuma ser uma história inteira: dá para ver sem os outros." : "";
    if (faltam.length && comecou(t)) return [`Você já começou este. ${plural(faltam.length, "outro vem", "outros vêm")} antes dele, e você ainda não viu.`];
    if (faltam.length === 1) return ["Falta um antes deste: ", ...comAno(faltam[0]), `.${semEles}`];
    if (faltam.length) return [`Faltam ${faltam.length} antes deste. Comece por `, ...comAno(faltam[0]), `.${semEles}`];
    if (precisa.some((f) => !f.visto && !f.pulado)) return ["O que falta ver antes deste não está em nenhum streaming do Brasil."];
    return [precisa.some((f) => f.pulado) ? "Você já viu ou pulou o que vem antes deste." : "Você já viu o que vem antes deste."];
  }

  /**
   * O que a pessoa pode mudar na ordem deste: voltar atrás no que disse no sorteio ou, do que dá para ver sem os outros, não esperar por
   * eles.
   */
  function mudarAOrdem(antes, { deNovo, inteiras }) {
    if (pulou(t)) return h("button", { type: "button", class: "botao", onclick: () => pularNaOrdem(t, false) }, "Não pular mais");
    if (t.foraDeOrdem) return h("button", { type: "button", class: "botao", onclick: () => editar(t.id, { foraDeOrdem: null }) }, "Voltar à ordem");
    return (deNovo || inteiras) && t.estado === "quero" && !comecou(t) && quaisFaltam(antes).length > 0
      && h("button", { type: "button", class: "botao", onclick: () => editar(t.id, { foraDeOrdem: true }) }, "Ver sem esperar os outros");
  }

  /** O botão que põe na lista, num toque só, os destes que ainda não estão nela: uma saga pode ter dezenas. O pulado não volta. */
  function porTodos(titulos, escrever) {
    const entram = titulos.filter((f) => !naLista(f) && !pulou(f));
    const por = () => avisar(`${entram.length} títulos entraram na lista.`, ["Desfazer", adicionarTodos(entram.map((f) => conhecidos.get(f.id) || f))]);
    return entram.length > 1 && h("button", { type: "button", class: "botao", onclick: por }, icone("mais"), escrever(entram.length));
  }

  /** Um dos outros da saga, com o que a pessoa já fez dele. */
  function inteiro({ ate, semOnde, opcional, outraVersao, ...f }) {
    const titulo = { tipo: "filme", generos: t.generos, ...f };
    const daLista = naLista(titulo);
    const outro = { ...(daLista || titulo), ate };
    return { ...outro, opcional, visto: vistoNaOrdem(outro), pulado: pulou(outro), semOnde: daLista ? semLugar(daLista) : semOnde };
  }

  const ehVersao = (f) => f.outraVersao && f.opcional;
  const cartoesDe = (titulos) => titulos.map(({ este, opcional, visto, pulado, semOnde, ate, ...f }) => f);
  const dizer = (pe, dito, ...botoes) => trocarFilhos(pe, [dito.length > 0 && h("p", { class: "apoio" }, dito), ...botoes].filter(Boolean));

  return {
    els: [fila.el, versoes.el],
    /** `pronta` diz que a ficha já chegou inteira: só então a ordem é pedida. */
    mostrar(novo, pronta) {
      t = novo;
      if (t && pronta) pedir(t);
      const saga = (t && (ordens.get(t.id) || t.sequencia)) || {};
      const osOutros = [saga.antes || [], saga.depois || []];
      const [antes, depois] = osOutros.map((titulos) => titulos.filter((f) => !ehVersao(f)).map(inteiro));
      const naOrdem = [...antes, { ...t, este: true }, ...depois];
      // Entre elas não há ordem para seguir: as que estão em algum streaming vêm primeiro. Vale o que a saga diz, e não o que a lista sabe
      // depois do Quero ver: a caixinha não pode mudar de lugar embaixo do dedo.
      const asVersoes = osOutros.flat().filter(ehVersao).sort((a, b) => Boolean(a.semOnde) - Boolean(b.semOnde)).map(inteiro);
      // Com um só que faz falta, não há o que numerar.
      const contam = naOrdem.filter((f) => !f.opcional);
      const lugares = new Map(contam.length > 1 ? contam.map((f, i) => [f.id, i + 1]) : []);
      const daVersao = new Set(asVersoes);
      marcas = new Map([...naOrdem, ...asVersoes].map((f) => [f.id, { ...f, lugar: lugares.get(f.id), versao: daVersao.has(f), comecado: comecou(f), ate: mesmoEpisodio(f.ate, O_PRIMEIRO) ? null : f.ate }]));
      fila.el.hidden = naOrdem.length < 2;
      if (!fila.el.hidden) {
        const cartoes = cartoesDe(naOrdem);
        fila.mostrar(cartoes, { em: antes.length });
        dizer(fila.pe, recado(antes, depois, saga), mudarAOrdem(antes, saga), porTodos(cartoes, (n) => `Pôr na lista os ${n} que faltam`));
      }
      versoes.el.hidden = !asVersoes.length;
      if (!versoes.el.hidden) {
        const cartoes = cartoesDe(asVersoes);
        versoes.mostrar(cartoes);
        dizer(versoes.pe, ["A mesma história, contada de outros jeitos. Dá para ver este sem nenhuma delas."], porTodos(cartoes, (n) => `Pôr as ${n} na lista`));
      }
    },
  };
}
