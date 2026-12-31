/**
 * Os episódios de uma série: quais a pessoa já viu e qual é o próximo. Funções puras, sem tocar na tela.
 *
 * O título guarda quantos episódios já saíram em cada temporada (`porTemporada`, [[1, 6], [2, 22]]) e os que a pessoa viu,
 * em faixas (`vistos`, {"1": "1-6", "2": "1-3,5"}). O episódio é a posição dele na temporada; o número que a série dá a ele,
 * que pode seguir contando de uma temporada para a outra, só aparece na sigla.
 *
 * O episódio aleatório, que ela pede no sorteio e na mistura, leva `solto`, {temporada, episodio, solto: true}, aonde for. Visto, ele
 * fica nos `vistos` e também nos `soltos` do título, em faixas do mesmo jeito: conta como visto, e a ordem dela na série não muda.
 */

/** De quanto do tempo dele em diante um filme, ou um episódio, conta como visto até o fim. */
export const PARTE_VISTA = 0.8;
/** Quantos episódios seguidos o app e o servidor contam de uma vez, no máximo. */
export const MAIS_SEGUIDOS = 30;
/** O tempo de um filme e de um episódio, em minutos, quando ninguém sabe dizer. */
export const TEMPO_COMUM = { filme: 100, serie: 40 };
/** Nos lugares de graça, os comerciais esticam o vídeo, uns 9 minutos a cada hora. */
export const COM_INTERVALOS = 1.15;

/** "1-3,5" vira o conjunto {1, 2, 3, 5}. */
function abrirFaixas(texto) {
  const posicoes = new Set();
  for (const faixa of texto.split(",")) {
    const [de, ate = de] = faixa.split("-").map(Number);
    for (let i = de; i <= ate; i++) posicoes.add(i);
  }
  return posicoes;
}

function emFaixas(posicoes) {
  const faixas = [];
  for (const n of [...posicoes].sort((a, b) => a - b)) {
    if (faixas.at(-1)?.[1] === n - 1) faixas.at(-1)[1] = n;
    else faixas.push([n, n]);
  }
  return faixas.map(([de, ate]) => (de === ate ? `${de}` : `${de}-${ate}`)).join(",");
}

const porTemporadaDas = (faixas) => new Map(Object.entries(faixas || {}).map(([n, dela]) => [Number(n), abrirFaixas(dela)]));
/** Diz se um episódio está nestas faixas. */
function quemEsta(faixas) {
  const temporadas = porTemporadaDas(faixas);
  return ({ temporada, episodio }) => Boolean(temporadas.get(temporada)?.has(episodio));
}

/** As faixas com mais estes episódios ou, com `entram` falso, sem eles; null quando não sobra nenhum. */
function mudarFaixas(faixas, quais, entram) {
  const temporadas = porTemporadaDas(faixas);
  const da = (n) => temporadas.get(n) || temporadas.set(n, new Set()).get(n);
  for (const { temporada, episodio } of quais) da(temporada)[entram ? "add" : "delete"](episodio);
  const comAlgum = [...temporadas].filter(([, posicoes]) => posicoes.size).sort(([a], [b]) => a - b);
  return comAlgum.length ? Object.fromEntries(comAlgum.map(([n, posicoes]) => [n, emFaixas(posicoes)])) : null;
}

/** Os episódios de uma temporada que já saíram, na ordem de ver: [{temporada, episodio}, ...]. */
export function daTemporada(t, temporada) {
  const [, quantos = 0] = (t.porTemporada || []).find(([n]) => n === temporada) || [];
  return Array.from({ length: quantos }, (_, i) => ({ temporada, episodio: i + 1 }));
}

export const mesmoEpisodio = (a, b) => a?.temporada === b?.temporada && a?.episodio === b?.episodio;
/** Só o que diz qual é o episódio, do que o traz com outras coisas. */
export const oEpisodio = ({ temporada, episodio, solto }) => ({ temporada, episodio, ...(solto === true && { solto }) });

/** Todos os que já saíram. */
export const episodiosDe = (t) => (t.porTemporada || []).flatMap(([temporada]) => daTemporada(t, temporada));

/** Diz se a pessoa viu um episódio. A série que está em Já vi sem os episódios anotados foi vista inteira. */
export const quemViu = (t) => (t.estado === "visto" && !t.vistos ? () => true : quemEsta(t.vistos));

/** Diz se a pessoa viu um episódio seguindo a série, e não solto. */
function quemViuNaOrdem(t) {
  const viu = quemViu(t);
  const solto = quemEsta(t.soltos);
  return (e) => viu(e) && !solto(e);
}

/** Os `vistos` com mais estes episódios ou, com `viu` falso, sem eles; null quando não sobra nenhum. */
export const anotar = (t, quais, viu = true) => mudarFaixas(t.estado === "visto" && !t.vistos ? mudarFaixas(null, episodiosDe(t), true) : t.vistos, quais, viu);

/** Os `soltos` depois de marcar ou desmarcar estes. O que ela vê na ordem deixa de ser solto, e o que já viu nela não vira solto. */
function anotarSoltos(t, quais, viu) {
  const naOrdem = quemViuNaOrdem(t);
  return mudarFaixas(mudarFaixas(t.soltos, quais, false), viu ? quais.filter((e) => e.solto && !naOrdem(e)) : [], true);
}

/**
 * Em que pé a pessoa está na série: {total, vistos, proximo}. O próximo é o que vem depois do último que ela viu na ordem, para quem
 * pulou um episódio não voltar a ele; sem nenhum adiante, o primeiro que ficou para trás. Null é que ela viu todos.
 */
export function andamento(t) {
  const todos = episodiosDe(t);
  const viu = quemViu(t);
  const porVer = (e) => !viu(e);
  const adiante = todos.slice(todos.findLastIndex(quemViuNaOrdem(t)) + 1);
  return { total: todos.length, vistos: todos.filter(viu).length, proximo: adiante.find(porVer) || todos.find(porVer) || null };
}

/** Se a pessoa já começou a série: quem só viu episódios soltos ainda não. */
export const comecou = (t) => Boolean(t.vistos) && (!t.soltos || episodiosDe(t).some(quemViuNaOrdem(t)));

/** Os que ela ainda não viu, de qualquer temporada: é daqui que sai o episódio aleatório. São soltos, menos o próximo dela na ordem. */
export function paraSortear(t) {
  const viu = quemViu(t);
  const { proximo } = andamento(t);
  return episodiosDe(t).filter((e) => !viu(e)).map((e) => (mesmoEpisodio(e, proximo) ? e : { ...e, solto: true }));
}

/** Se o episódio `a` vem antes do `b` na ordem de ver. */
export const vemAntes = (a, b) => a.temporada < b.temporada || (a.temporada === b.temporada && a.episodio < b.episodio);

/** Os episódios de uma série que já saíram, até este, contando ele. */
export const ateEste = (t, episodio) => episodiosDe(t).filter((e) => !vemAntes(episodio, e));

/** Se a pessoa já chegou a este episódio, ou passou dele: quem pulou um no caminho não volta a ele. O solto não a leva até lá. */
export function chegouA(t, episodio) {
  const ateLa = ateEste(t, episodio);
  return ateLa.length > 0 && (ateLa.every(quemViu(t)) || episodiosDe(t).slice(ateLa.length - 1).some(quemViuNaOrdem(t)));
}

/** A pessoa começou a série e já viu tudo o que saiu: até sair outro episódio, não há o que ver. */
export function emDia(t) {
  if (t.tipo !== "serie" || !t.vistos) return false;
  const { total, proximo } = andamento(t);
  return total > 0 && !proximo;
}

/**
 * A série no lugar dela. Em Já vi fica só a que acabou e a pessoa viu inteira; a que ainda pode ter outro episódio fica na
 * lista, mesmo com todos vistos, para ele não sair sem ela saber.
 */
export function noLugar(t, agora = Date.now()) {
  const acabou = Boolean(t.terminou) && emDia(t);
  if (acabou === (t.estado === "visto")) return t;
  return { ...t, estado: acabou ? "visto" : "quero", vistoEm: acabou ? agora : null };
}

/** O título visto: o filme vai para Já vi; da série, contam como vistos os episódios que já saíram. */
export function comoVisto(t, agora = Date.now()) {
  const episodios = episodiosDe(t);
  const visto = { ...t, estado: "visto", vistos: anotar(t, episodios), soltos: null, adicionado: t.adicionado || agora, vistoEm: agora };
  return episodios.length ? noLugar(visto, agora) : visto;
}

/** A série com estes episódios vistos ou, com `viu` falso, por ver. */
export const comEpisodios = (t, quais, viu = true, agora = Date.now()) =>
  noLugar({ ...t, estado: t.estado || "quero", vistos: anotar(t, quais, viu), soltos: anotarSoltos(t, quais, viu), adicionado: t.adicionado || agora }, agora);

/**
 * Os que a pessoa deixou para trás sem marcar ao pular para este. Se ela viu o logo antes dele, não pulou nenhum agora; e quem vê um
 * episódio solto não deixou nada para trás.
 */
export function pulados(t, episodio) {
  const todos = episodiosDe(t);
  const viu = quemViu(t);
  const antes = todos.slice(0, todos.findIndex((e) => mesmoEpisodio(e, episodio)));
  return episodio.solto || !antes.length || quemViuNaOrdem(t)(antes.at(-1)) ? [] : antes.filter((e) => !viu(e));
}

/** O número que a série dá ao episódio: a 2ª temporada do One Piece, que segue contando, começa no 62. */
export function numeroDo(t, { temporada, episodio }) {
  if (!t.segueContando) return episodio;
  return (t.porTemporada || []).reduce((soma, [n, quantos]) => soma + (n < temporada ? quantos : 0), episodio);
}

/** "T2 E4". */
export const sigla = (t, episodio) => `T${episodio.temporada} E${numeroDo(t, episodio)}`;

/** Os episódios numa frase: "T1 E4", "T1 E4 e T1 E5", "T1 E4 a T1 E8" ou, quando não são seguidos, um por um. */
export function emFrase(t, episodios) {
  const todos = episodiosDe(t);
  const lugares = episodios.map((e) => todos.findIndex((outro) => mesmoEpisodio(outro, e)));
  const siglas = episodios.map((e) => sigla(t, e));
  if (siglas.length > 2 && lugares.every((lugar, i) => lugar === lugares[0] + i)) return `${siglas[0]} a ${siglas.at(-1)}`;
  return [siglas.slice(0, -1).join(", "), siglas.at(-1)].filter(Boolean).join(" e ");
}
