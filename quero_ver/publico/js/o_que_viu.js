/**
 * O que a pessoa diz que viu: marca na lista e, quando a TV só soube contar em que streaming estava, pergunta o quê, com o que
 * ela quer ver e está nele.
 */

import { ondeFicou, passaNo } from "./ajudante.js";
import { avisar, duracao, h, linhaCurta } from "./base.js";
import { MAIS_SEGUIDOS, TEMPO_COMUM, andamento, emFrase, episodiosDe, mesmoEpisodio, sigla } from "./episodios.js";
import { jaEstreou, ordenar } from "./filtros.js";
import { lista, marcarEpisodios, marcarVisto } from "./nucleo.js";
import { avisarEpisodios, seletor } from "./pecas.js";
import { abrirPorCima, botaoDoTitulo } from "./por_cima.js";
import { responderDaTv, temOQueVer } from "./vendo.js";

const UM_MINUTO = 60_000;
/** Sozinho, o celular só olha a TV de 15 em 15 minutos: ela entrou no streaming antes da primeira olhada e saiu depois da última. */
const ENTRE_OLHADAS = 15 * UM_MINUTO;
/** Quantos episódios a mais do que cabe no tempo a pessoa pode escolher. */
const DE_FOLGA = 2;

const marcarUm = ({ t, episodios }) => (episodios.length ? marcarEpisodios(t, episodios).desfazer : marcarVisto(t));

/** Marca o que a pessoa disse que viu: cada um é {t, episodios}, sem episódios no filme. O Desfazer é um só. */
export function marcarOQueViu(...vistos) {
  if (vistos.length > 1) {
    const desfazer = vistos.map(marcarUm);
    return avisar("Marquei o que você viu.", ["Desfazer", () => desfazer.forEach((volta) => volta())]);
  }
  const [{ t, episodios }] = vistos;
  if (!episodios.length) return avisar(`${t.titulo} foi para Já vi.`, ["Desfazer", marcarVisto(t)]);
  avisarEpisodios(t, marcarEpisodios(t, episodios), `${t.titulo}: ${emFrase(t, episodios)} ${episodios.length > 1 ? "vistos" : "visto"}.`);
}

/** O que ela quer ver e está no streaming `s`: as séries começadas, que são o mais provável, e depois o resto. */
function paraEscolher(s) {
  const daqui = ordenar(lista(), "recentes").filter((t) => jaEstreou(t) && temOQueVer(t) && passaNo(t, s));
  return [...daqui.filter((t) => t.vistos), ...daqui.filter((t) => !t.vistos)];
}

/** O último tempo de TV que a pessoa pode dizer o que viu; undefined é que não há, ou que nada da lista está naquele streaming. */
export const lugarParaPerguntar = () => ondeFicou().findLast(({ s }) => paraEscolher(s).length);

const tempoDe = (t) => (t.duracao || TEMPO_COMUM[t.tipo]) * UM_MINUTO;

/** Os episódios que a pessoa pode ter visto, a partir do próximo dela, e quantos cabem em `ms`. */
function seguidos(t, ms) {
  const cabem = Math.min(MAIS_SEGUIDOS, Math.max(1, Math.round(ms / tempoDe(t))));
  const todos = episodiosDe(t);
  const daqui = todos.findIndex((e) => mesmoEpisodio(e, andamento(t).proximo));
  const episodios = todos.slice(daqui, daqui + Math.min(MAIS_SEGUIDOS, cabem + DE_FOLGA));
  return { episodios, cabem: Math.min(cabem, episodios.length) };
}

/**
 * Pergunta o que ela viu no streaming `s` entre `de` e `ate`, por cima da tela. A resposta à pergunta `n` vai ao servidor; quem
 * fecha sem dizer nada é perguntado de novo depois.
 */
export function perguntarOQueViu({ n, s, de, ate, texto }) {
  /** O que está escolhido: do título ao que ele diz ter sido visto. */
  const escolhidos = new Map();
  const restam = () => [...escolhidos.values()].reduce((ms, { t, episodios }) => ms - tempoDe(t) * (episodios.length || 1), ate - de + ENTRE_OLHADAS);

  const responder = (resposta) => () => {
    const vistos = [...escolhidos.values()];
    el.close();
    if (resposta === "era") marcarOQueViu(...vistos);
    responderDaTv({ n, resposta, marcou: resposta === "era" ? "tudo" : undefined });
  };
  const pronto = h("button", { type: "button", class: "botao forte grande", disabled: true, onclick: responder("era") }, "Pronto");

  function linha(t) {
    const serie = t.tipo === "serie";
    const ateQual = h("div", { class: "ate-onde", hidden: true });
    const apoio = serie ? [`Próximo: ${sigla(t, andamento(t).proximo)}`, duracao(t.duracao)].filter(Boolean).join(" · ") : linhaCurta(t);
    const botao = botaoDoTitulo(t, { apoio, aoTocar(entra) {
      if (!entra) escolhidos.delete(t.id);
      else if (!serie) escolhidos.set(t.id, { t, episodios: [] });
      else {
        const { episodios, cabem } = seguidos(t, restam());
        const dizer = (i) => escolhidos.set(t.id, { t, episodios: episodios.slice(0, Number(i) + 1) });
        dizer(cabem - 1);
        ateQual.replaceChildren("Até qual?", seletor({ rotulo: `${t.titulo}: até qual`, opcoes: episodios.map((e, i) => [String(i), sigla(t, e)]), valor: String(cabem - 1), filtra: false, aoMudar: dizer }).el);
      }
      ateQual.hidden = !entra || !serie;
      pronto.disabled = !escolhidos.size;
    } });
    return h("li", null, botao, serie && ateQual);
  }

  const el = abrirPorCima({ classe: "dos-titulos", titulo: "O que você viu?" },
    h("p", null, texto),
    h("div", { class: "rolo" }, h("ul", null, paraEscolher(s).map(linha)),
      h("p", { class: "apoio" }, "Só aparece o que está na sua lista. O que não está, procure pela lupa e toque em Já vi.")),
    h("footer", null, pronto, h("button", { type: "button", class: "botao largo", onclick: responder("nao") }, "Nada disso")));
}
