/**
 * O que uma TV abre no Vamos assistir: em qual streaming da pessoa, e o endereço em que o episódio ou o filme já começa a tocar. Sem
 * ele, vai a página do título, onde só falta ela dar o play. Quem o leva à TV são o servidor e o ajudante (servidor/entrega.js).
 */

import { abreNaTv } from "./ajudante.js";
import { andamento } from "./episodios.js";
import { ondeVer } from "./filtros.js";
import { ABREM_NA_TV, queATvAbre } from "./mistura.js";
import { assina, comPaginas, estado } from "./nucleo.js";
import { quemAbre } from "./servicos.js";

/** Quanto esperar pelo endereço, com a pessoa na frente da TV. Depois, vai a página. */
const ESPERA = 15_000;

/** O streaming da pessoa que tem o título e que a TV abre, {s, link, pagina}, de preferência um de que já se sabe a página dele. */
function aPagina(t) {
  const lugares = ondeVer(comPaginas(t), estado.ajustes.meus).filter(({ s }) => assina(s)).map((lugar) => ({ s: quemAbre(lugar), link: lugar.link || null, pagina: true }));
  const servem = lugares.filter(({ s }) => ABREM_NA_TV.includes(s));
  return servem.find(({ link }) => link) || servem[0] || null;
}

/**
 * O melhor lugar em que ele abre, {s, link, pagina, aPagina}, ou null, com o endereço da página de reserva para a TV que não souber abrir
 * o do vídeo. Gasta uma consulta da cota dos links: só no toque.
 */
async function oEndereco(t, episodio) {
  const sinal = AbortSignal.timeout(ESPERA);
  const lugares = episodio ? (await estado.fonte.enderecosDosEpisodios(t, { sinal }))(episodio) : await estado.fonte.enderecosDoFilme(t, { sinal });
  const [melhor] = queATvAbre(lugares);
  if (!melhor) return null;
  return melhor.video ? { s: melhor.s, link: melhor.video, pagina: false, aPagina: melhor.link } : { s: melhor.s, link: melhor.link, pagina: true };
}

/**
 * O que uma TV deve abrir de `t`, no `episodio` ou no próximo da pessoa: {s, endereco}, o streaming em que ele deve estar e a promessa
 * do {s, link, pagina}, que pode vir null. Null é que o celular não tem como o abrir em TV nenhuma dela, e quem o põe lá é ela, com o
 * controle.
 */
export function paraATv(t, episodio = andamento(t).proximo) {
  const pagina = abreNaTv() && t.tmdb && estado.fonte?.automatica ? aPagina(t) : null;
  return pagina && { s: pagina.s, endereco: oEndereco(t, episodio).catch(() => null).then((achado) => achado || (pagina.link ? pagina : null)) };
}
