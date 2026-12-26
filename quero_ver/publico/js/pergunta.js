/**
 * A pergunta do que a pessoa viu: a de quem volta do streaming, "Viu Duna até o fim?", e a do que passou na TV sem ela ter dito
 * que ia ver, "Era você vendo Duna?". Fica embaixo, por cima de qualquer tela, até a resposta.
 */

import { oQuePassou } from "./ajudante.js";
import { h } from "./base.js";
import { emFrase, numeroDo, sigla } from "./episodios.js";
import { marcarOQueViu, perguntarOQueViu } from "./o_que_viu.js";
import { aindaNao, esquecer, paraPerguntar, responderDaTv } from "./vendo.js";

/** Com mais episódios do que isto, a pergunta mostra só os números. */
const POUCOS = 5;
/** O espaço entre a pergunta e o que fica em cima dela, em px. */
const VAO = 10;

const nome = (t) => h("strong", null, t.titulo);
/** O episódio logo depois do nome do título, quando é um só. */
const qualDeles = (t, episodios) => (episodios.length === 1 ? ` ${sigla(t, episodios[0])}` : "");

export function criarPergunta(el) {
  let feita = "";
  /** A pergunta da TV, pelo número, a que ela respondeu que viu só uma parte dos episódios. */
  let soParte = null;

  const botao = (rotulo, aoTocar, { aceso = false, nome: dito } = {}) => h("button", { type: "button", class: aceso ? "botao aceso" : "botao", "aria-label": dito, onclick: () => {
    aoTocar();
    desenhar();
  } }, rotulo);

  /** O que a pergunta mostra: a frase, o que se sabe, em letra menor, e os botões das `respostas`, [rótulo, função], com o primeiro aceso. */
  const montar = (frase, apoio, respostas) => [h("p", null, frase), apoio && h("p", { class: "apoio" }, apoio), h("div", { class: "botoes" }, respostas)].filter(Boolean);
  const emBotoes = (respostas) => respostas.map(([rotulo, aoTocar], i) => botao(rotulo, aoTocar, { aceso: !i }));

  /** Um botão por episódio, que diz que ela viu até ele. A `saida` é [rótulo, função]. */
  function ateQual({ t, episodios, apoio, viu, saida }) {
    const ate = (e, rotulo) => botao(rotulo, () => viu(episodios.slice(0, episodios.indexOf(e) + 1)), { aceso: true, nome: sigla(t, e) });
    const porTemporada = () => [...new Set(episodios.map((e) => e.temporada))].map((temporada) => h("div", { class: "ate-qual" },
      h("span", { "aria-hidden": "true" }, `T${temporada}`),
      h("div", null, episodios.filter((e) => e.temporada === temporada).map((e) => ate(e, String(numeroDo(t, e)))))));
    return montar([nome(t), ": até qual você viu?"], apoio, [
      episodios.length > POUCOS ? porTemporada() : episodios.map((e) => ate(e, sigla(t, e))),
      botao(...saida),
    ]);
  }

  /** Quem volta do streaming. Quem ficou bastante tempo pode ter visto mais de um episódio, e aí a pergunta é até qual. */
  function daVolta({ t, episodios }) {
    const viu = (vistos) => {
      esquecer();
      marcarOQueViu({ t, episodios: vistos });
    };
    if (episodios.length > 1) return ateQual({ t, episodios, viu, saida: ["Nenhum", aindaNao] });
    return montar(["Viu ", nome(t), qualDeles(t, episodios), " até o fim?"], null, emBotoes([["Vi", () => viu(episodios)], ["Ainda não", aindaNao]]));
  }

  /** O que passou na TV. A frase e as respostas vêm do servidor (perguntas.js). */
  function daTv({ n, pergunta, texto, respostas, t, episodios, aberto }) {
    const viu = (vistos) => {
      marcarOQueViu({ t, episodios: vistos });
      responderDaTv({ n, resposta: "era", marcou: vistos.length === episodios.length ? "tudo" : "parte" });
    };
    const varios = episodios.length > 1;
    // O "T1" não fica no fim de uma linha com o "E4" no começo da outra.
    const apoio = varios ? `${texto.slice(0, -1)}: ${emFrase(t, episodios).replaceAll(" E", "\u00a0E")}.` : texto;
    if (soParte === n) return ateQual({ t, episodios, apoio, viu, saida: ["Voltar", () => (soParte = null)] });
    const fazer = {
      era: () => viu(episodios),
      outra: () => {
        responderDaTv({ n, resposta: "outra" });
        if (aberto) perguntarOQueViu({ n, ...aberto, texto });
      },
      nao: () => responderDaTv({ n, resposta: "nao" }),
    };
    const [sim, ...outras] = respostas.map(([rotulo, resposta]) => [rotulo, fazer[resposta]]);
    const onde = pergunta.lastIndexOf(t.titulo);
    return montar([pergunta.slice(0, onde), nome(t), qualDeles(t, episodios), pergunta.slice(onde + t.titulo.length)], apoio,
      emBotoes([sim, ...(varios ? [["Vi só uma parte", () => (soParte = n)]] : []), ...outras]));
  }

  function desenhar() {
    const volta = paraPerguntar();
    const [passou] = volta ? [] : oQuePassou();
    const chave = JSON.stringify([volta && [volta.t.id, volta.episodios], passou && [passou.n, passou.texto, passou.episodios, soParte]]);
    if (chave === feita) return;
    feita = chave;
    el.hidden = !volta && !passou;
    el.replaceChildren(...(volta ? daVolta(volta) : passou ? daTv(passou) : []));
    // O fim da tela, ou da ficha, rola até aparecer inteiro por cima dela, e o aviso do rodapé não cobre os botões.
    document.documentElement.style.setProperty("--da-pergunta", `${el.hidden ? 0 : el.offsetHeight + VAO}px`);
  }

  return { desenhar };
}
