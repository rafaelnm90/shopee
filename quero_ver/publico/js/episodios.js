/**
 * Os episódios de uma série: quais a pessoa já viu e qual é o próximo. Funções puras, sem tocar na tela.
 *
 * O título guarda quantos episódios já saíram em cada temporada (`porTemporada`, [[1, 6], [2, 22]]) e os que a pessoa viu,
 * em faixas (`vistos`, {"1": "1-6", "2": "1-3,5"}). O episódio é a posição dele na temporada; o número que a série dá a ele,
 * que pode seguir contando de uma temporada para a outra, só aparece na sigla.
 */

/** De quanto do tempo dele em diante um filme, ou um episódio, conta como visto até o fim. */
export const PARTE_VISTA = 0.8;
/** Quantos episódios seguidos o app e o servidor contam de uma vez, no máximo. */
export const MAIS_SEGUIDOS = 30;
/** O tempo de um filme e de um episódio, em minutos, quando ninguém sabe dizer. */
export const TEMPO_COMUM = { filme: 100, serie: 40 };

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

const vistosPorTemporada = (t) => new Map(Object.entries(t.vistos || {}).map(([n, faixas]) => [Number(n), abrirFaixas(faixas)]));

/** Os episódios de uma temporada que já saíram, na ordem de ver: [{temporada, episodio}, ...]. */
export function daTemporada(t, temporada) {
  const [, quantos = 0] = (t.porTemporada || []).find(([n]) => n === temporada) || [];
  return Array.from({ length: quantos }, (_, i) => ({ temporada, episodio: i + 1 }));
}

export const mesmoEpisodio = (a, b) => a?.temporada === b?.temporada && a?.episodio === b?.episodio;

/** Todos os que já saíram. */
export const episodiosDe = (t) => (t.porTemporada || []).flatMap(([temporada]) => daTemporada(t, temporada));

/** Diz se a pessoa viu um episódio. A série que está em Já vi sem os episódios anotados foi vista inteira. */
export function quemViu(t) {
  if (t.estado === "visto" && !t.vistos) return () => true;
  const temporadas = vistosPorTemporada(t);
  return ({ temporada, episodio }) => Boolean(temporadas.get(temporada)?.has(episodio));
}

/** Os `vistos` com mais estes episódios ou, com `viu` falso, sem eles; null quando não sobra nenhum. */
export function anotar(t, quais, viu = true) {
  const temporadas = vistosPorTemporada(t);
  const da = (n) => temporadas.get(n) || temporadas.set(n, new Set()).get(n);
  if (t.estado === "visto" && !t.vistos) for (const { temporada, episodio } of episodiosDe(t)) da(temporada).add(episodio);
  for (const { temporada, episodio } of quais) da(temporada)[viu ? "add" : "delete"](episodio);
  const comAlgum = [...temporadas].filter(([, posicoes]) => posicoes.size).sort(([a], [b]) => a - b);
  return comAlgum.length ? Object.fromEntries(comAlgum.map(([n, posicoes]) => [n, emFaixas(posicoes)])) : null;
}

/**
 * Em que pé a pessoa está na série: {total, vistos, proximo}. O próximo é o que vem depois do último que ela viu, para quem
 * pulou um episódio não voltar a ele; sem nenhum adiante, o primeiro que ficou para trás. Null é que ela viu todos.
 */
export function andamento(t) {
  const todos = episodiosDe(t);
  const viu = quemViu(t);
  const proximo = todos[todos.findLastIndex(viu) + 1] || todos.find((e) => !viu(e)) || null;
  return { total: todos.length, vistos: todos.filter(viu).length, proximo };
}

/** Se o episódio `a` vem antes do `b` na ordem de ver. */
export const vemAntes = (a, b) => a.temporada < b.temporada || (a.temporada === b.temporada && a.episodio < b.episodio);

/** Os episódios de uma série que já saíram, até este, contando ele. */
export const ateEste = (t, episodio) => episodiosDe(t).filter((e) => !vemAntes(episodio, e));

/** Se a pessoa já chegou a este episódio, ou passou dele: quem pulou um no caminho não volta a ele. */
export function chegouA(t, episodio) {
  const ateLa = ateEste(t, episodio).length;
  return ateLa > 0 && episodiosDe(t).slice(ateLa - 1).some(quemViu(t));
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
  const visto = { ...t, estado: "visto", vistos: anotar(t, episodios), adicionado: t.adicionado || agora, vistoEm: agora };
  return episodios.length ? noLugar(visto, agora) : visto;
}

/** A série com estes episódios vistos ou, com `viu` falso, por ver. */
export const comEpisodios = (t, quais, viu = true, agora = Date.now()) =>
  noLugar({ ...t, estado: t.estado || "quero", vistos: anotar(t, quais, viu), adicionado: t.adicionado || agora }, agora);

/** Os que a pessoa deixou para trás sem marcar ao pular para este. Se ela viu o logo antes dele, não pulou nenhum agora. */
export function pulados(t, episodio) {
  const todos = episodiosDe(t);
  const viu = quemViu(t);
  const antes = todos.slice(0, todos.findIndex((e) => mesmoEpisodio(e, episodio)));
  return !antes.length || viu(antes.at(-1)) ? [] : antes.filter((e) => !viu(e));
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
