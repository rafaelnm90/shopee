/**
 * O que só a API dos links sabe de um título em cada streaming, {hbomax: {ate, som}}: o `ate`, o último instante dele lá, em ms, quando ela
 * diz; e o `som`, um dos JEITOS_DE_OUVIR. Funções puras, do app e do servidor (servidor/saidas.js, servidor/index.js).
 */

import { eDela, ondeVer } from "./filtros.js";
import { NOS_LINKS } from "./servicos.js";

/** Do melhor para o pior: com o som em português, só com a legenda nele, e sem um nem outro. */
export const JEITOS_DE_OUVIR = ["dublado", "legendado", "nenhum"];

const UM_DIA = 24 * 60 * 60 * 1000;
/** A data de mais longe ainda costuma mudar, quando o streaming renova o título: ela não aparece. */
const PERTO_DE_SAIR = 60 * UM_DIA;
/** A partir daqui, o título ganha um lugar na tela inicial. */
const LOGO = 30 * UM_DIA;

/** O português do Brasil, ou o que não diz de onde é. */
const emPortugues = ({ language, region } = {}) => language === "por" && region !== "PRT";

/** Como se ouve o que a API descreve com os `audios` e as `subtitles` dela; null quando ela não diz. */
export function comoSeOuve({ audios, subtitles } = {}) {
  if (!Array.isArray(audios) || !audios.length) return null;
  return audios.some(emPortugues) ? "dublado" : (subtitles || []).some(({ locale }) => emPortugues(locale)) ? "legendado" : "nenhum";
}

/** O que dizem dele as `opcoes` da API, como o servidor as guarda: [{servico, tipo, ate, som}]. Null é não haver nada a dizer. */
export function porStreaming(opcoes) {
  const lugares = {};
  for (const { servico, tipo, ate, som } of opcoes) {
    const s = NOS_LINKS[servico];
    if (s && ["subscription", "free"].includes(tipo)) (lugares[s] ??= []).push({ ate, som });
  }
  const comAlgo = Object.entries(lugares).sort(([a], [b]) => (a < b ? -1 : 1)).map(([s, jeitos]) => {
    // O mesmo streaming com ele de dois jeitos: ele só sai quando sair dos dois, e vale o melhor som.
    const ate = jeitos.every((jeito) => jeito.ate) && Math.max(...jeitos.map((jeito) => jeito.ate));
    const som = JEITOS_DE_OUVIR.find((melhor) => jeitos.some((jeito) => jeito.som === melhor));
    return [s, { ...(ate && { ate }), ...(som && { som }) }];
  }).filter(([, dele]) => Object.keys(dele).length);
  return comAlgo.length ? Object.fromEntries(comAlgo) : null;
}

/** O que se sabe do título num lugar dele. O canal dentro de outro streaming não é o mesmo lugar, e dele a API diz à parte. */
const nesteLugar = (t, { s, canal }) => (!canal && t.porStreaming?.[s]) || {};

/** Até quando o título fica neste lugar, em ms; null quando ele fica, ou a data ainda está longe. A que passou é a de quem renovou. */
export function ateQuandoAqui(t, lugar, agora = Date.now()) {
  const { ate } = nesteLugar(t, lugar);
  return ate > agora && ate - agora < PERTO_DE_SAIR ? ate : null;
}

/** Até quando a pessoa pode ver o título no que ela assina: basta um dos lugares ficar para ele ficar. */
export function ateQuando(t, meus, agora = Date.now()) {
  const datas = ondeVer(t).filter((lugar) => eDela(lugar, meus)).map((lugar) => ateQuandoAqui(t, lugar, agora));
  return datas.length && datas.every(Boolean) ? Math.max(...datas) : null;
}

/** Os que vão sair logo do que ela assina, o primeiro a sair na frente. */
export function vaoSair(titulos, meus, agora = Date.now()) {
  return titulos.map((t) => [t, ateQuando(t, meus, agora)]).filter(([, ate]) => ate && ate - agora < LOGO).sort(([, a], [, b]) => a - b).map(([t]) => t);
}
