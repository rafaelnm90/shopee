/** A pergunta de quem volta do streaming, "Viu Duna até o fim?": fica embaixo, por cima de qualquer tela, até a resposta. */

import { avisar, h } from "./base.js";
import { numeroDo, sigla } from "./episodios.js";
import { marcarEpisodios, marcarVisto } from "./nucleo.js";
import { avisarEpisodios } from "./pecas.js";
import { aindaNao, esquecer, paraPerguntar } from "./vendo.js";

/** Com mais episódios do que isto, a pergunta mostra só os números. */
const POUCOS = 5;

/** Marca o que a pessoa disse que viu, na pergunta ou no aviso do celular. */
export function marcarOQueViu({ t, episodios }) {
  if (!episodios.length) return avisar(`${t.titulo} foi para Já vi.`, ["Desfazer", marcarVisto(t)]);
  const quais = sigla(t, episodios[0]) + (episodios.length > 1 ? ` a ${sigla(t, episodios.at(-1))}` : "");
  avisarEpisodios(t, marcarEpisodios(t, episodios), `${t.titulo}: ${quais} ${episodios.length > 1 ? "vistos" : "visto"}.`);
}

export function criarPergunta(el) {
  let feita = "";

  const botao = (rotulo, visto, nome) => h("button", { type: "button", class: visto ? "botao aceso" : "botao", "aria-label": nome, onclick: () => {
    if (visto) {
      esquecer();
      marcarOQueViu(visto);
    } else aindaNao();
    desenhar();
  } }, rotulo);

  /** Quem ficou bastante tempo pode ter visto mais de um: um toque diz até qual. */
  function ateQual(t, episodios) {
    const ate = (e) => ({ t, episodios: episodios.slice(0, episodios.indexOf(e) + 1) });
    if (episodios.length <= POUCOS) return episodios.map((e) => botao(sigla(t, e), ate(e)));
    return [...new Set(episodios.map((e) => e.temporada))].map((temporada) => h("div", { class: "ate-qual" },
      h("span", { "aria-hidden": "true" }, `T${temporada}`),
      h("div", null, episodios.filter((e) => e.temporada === temporada).map((e) => botao(String(numeroDo(t, e)), ate(e), sigla(t, e))))));
  }

  function desenhar() {
    const agora = paraPerguntar();
    const chave = agora ? [agora.t.id, ...agora.episodios.map((e) => sigla(agora.t, e))].join() : "";
    if (chave === feita) return;
    feita = chave;
    el.hidden = !agora;
    el.replaceChildren(...(agora ? oQueDizer(agora) : []));
    // O fim da tela, ou da ficha, rola até aparecer inteiro por cima dela.
    document.documentElement.style.setProperty("--da-pergunta", `${el.offsetHeight}px`);
  }

  function oQueDizer({ t, episodios }) {
    const varios = episodios.length > 1;
    return [
      h("p", null, varios ? [h("strong", null, t.titulo), ": até qual você viu?"] : ["Viu ", h("strong", null, t.titulo), episodios.length ? ` ${sigla(t, episodios[0])}` : "", " até o fim?"]),
      h("div", { class: "botoes" },
        varios ? ateQual(t, episodios) : botao("Vi", { t, episodios }),
        botao(varios ? "Nenhum" : "Ainda não")),
    ];
  }

  return { desenhar };
}
