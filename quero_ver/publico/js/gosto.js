/**
 * O que a pessoa achou do que viu, que fica no `gostou` de cada título, e o que isso muda nas sugestões: as parecidas com o que ela gostou
 * vêm na frente, e as parecidas com o que não gostou saem (README.md, Decisões do Rafael, 02/01/2027). Funções puras.
 */

/** O que ela disse. O Agora não também é uma resposta: a pergunta daquele título não volta. */
export const GOSTOU = "sim";
export const NAO_GOSTOU = "nao";
export const AGORA_NAO = "agora-nao";

/** Por quanto tempo depois do fim ainda vale perguntar. */
const LEMBRA = 3 * 86_400_000;
/** De quantos títulos saem as sugestões, e quantos desses podem ser dos que ela gostou: o que ela pôs na lista há pouco também diz algo. */
const PALPITEIROS = 6;
const DO_GOSTO = 4;
/** Dos parecidos com quantos dos que ela não gostou as sugestões fogem. */
const DO_DESGOSTO = 2;

const maisNovo = (campo) => (a, b) => (b[campo] || 0) - (a[campo] || 0);

/**
 * O título de que perguntar se ela gostou, ou null: o último que ela acabou de ver, nos últimos dias, se ainda não disse. Os de antes dele
 * nunca são perguntados: quem marca vários de uma vez não quer um questionário.
 */
export function paraPerguntar(titulos, agora = Date.now()) {
  const [ultimo] = titulos.filter((t) => t.estado === "visto" && t.vistoEm).sort(maisNovo("vistoEm"));
  return ultimo && !ultimo.gostou && agora - ultimo.vistoEm < LEMBRA ? ultimo : null;
}

/** Os de que ela disse isto, o que viu por último na frente. */
const osQue = (titulos, disse) => titulos.filter((t) => t.gostou === disse).sort((a, b) => maisNovo("vistoEm")(a, b) || maisNovo("adicionado")(a, b));

/** Os de que ela gostou e de que saem sugestões. */
export const queGostou = (titulos) => osQue(titulos, GOSTOU).slice(0, DO_GOSTO);

/** De que títulos saem as sugestões: os de que ela gostou, os que pôs na lista por último e, para fugir dos parecidos, os de que não gostou. */
export function palpiteiros(titulos) {
  const gostou = queGostou(titulos);
  const outros = titulos.filter((t) => t.gostou !== NAO_GOSTOU && !gostou.includes(t)).sort(maisNovo("adicionado"));
  return [...gostou, ...outros.slice(0, PALPITEIROS - gostou.length), ...osQue(titulos, NAO_GOSTOU).slice(0, DO_DESGOSTO)];
}

/** Quanto um título pesa na escolha do que sugerir: o que ela gostou puxa os parecidos em dobro, e um que não gostou vale contra dois desses. */
export const peso = ({ gostou }) => ({ [GOSTOU]: 2, [NAO_GOSTOU]: -4 })[gostou] || 1;
