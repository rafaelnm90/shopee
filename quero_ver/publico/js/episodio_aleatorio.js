/**
 * O episódio aleatório do sorteio (README.md, Decisões do Rafael): da série que saiu, um episódio ao acaso entre os que a pessoa ainda
 * não viu, e onde ele abre. Só vale com a chave ligada (tela_sorteio.js).
 */

import { esperar } from "./base.js";
import { paraSortear, sigla } from "./episodios.js";
import { sortear } from "./filtros.js";
import { nosDela } from "./mistura.js";
import { estado } from "./nucleo.js";
import { dadosDoServico, ehDoSite } from "./servicos.js";

/** Os endereços de uma série gastam uma consulta da cota dos links: só se pergunta pela que fica este tempo na tela. */
const NA_TELA = 2500;

/** `aoSaber()` é chamada quando chega o endereço do que saiu, ou quando se sabe que ele não vem. */
export function criarEpisodioAleatorio(aoSaber) {
  /** Os que já saíram, para não voltarem logo. */
  const sairam = new Set();
  /** Por série, o que diz onde cada episódio abre (o enderecosDosEpisodios da fonte). */
  const enderecos = new Map();
  /** O que saiu: {t, episodio, procura}, a `procura` do endereço dele em "andando" ou "acabou". */
  let saiu = null;

  const lugaresDo = (t, episodio) => nosDela(enderecos.get(t.id)?.(episodio) || []).filter((lugar) => ehDoSite(lugar, lugar.video || lugar.link));

  return {
    /** O episódio que saiu; null é que não saiu nenhum. */
    qual: () => saiu?.episodio || null,
    /** Se o endereço dele não veio, e o Abrir só chega à série. */
    semEndereco: () => saiu?.procura === "acabou",

    /** Tira um episódio de `t`. Quando já se sabe onde os dela abrem, sai entre esses. */
    tirar(t) {
      const todos = paraSortear(t).map((e) => ({ ...e, id: `${t.id} ${sigla(t, e)}` }));
      const abrem = todos.filter((e) => lugaresDo(t, e).length);
      const { id, ...episodio } = sortear(abrem.length ? abrem : todos, sairam) || {};
      saiu = id ? { t, episodio } : null;
    },

    esquecer: () => (saiu = null),

    /** Onde ele abre: no streaming `s`, em que ela já ia ver a série, ou noutro dela. Null é que não se sabe. */
    ondeAbre(s) {
      const lugares = lugaresDo(saiu.t, saiu.episodio);
      const lugar = lugares.find((outro) => outro.s === s) || lugares[0];
      return lugar ? { s: lugar.s, nome: dadosDoServico(lugar.s).nome, caminho: { href: lugar.video || lugar.link, como: "episodio" } } : null;
    },

    /** Procura o endereço dele, se ele ficar na tela. */
    async procurar() {
      const este = saiu;
      if (este.procura) return;
      este.procura = "andando";
      const { t } = este;
      if (!enderecos.has(t.id) && t.tmdb && estado.fonte?.enderecosDosEpisodios) {
        await esperar(NA_TELA);
        if (saiu !== este) return;
        const abre = await estado.fonte.enderecosDosEpisodios(t).catch(() => null);
        if (abre) enderecos.set(t.id, abre);
      }
      este.procura = "acabou";
      if (saiu === este) aoSaber();
    },
  };
}
