/**
 * Os streamings: o nome curto, a cor e, de cada um, a busca, a entrada e como é a página de um título.
 *
 * O TMDB traz o mesmo serviço com vários nomes ("Netflix", "Netflix Standard with Ads", "HBO Max Amazon Channel").
 * Aqui todos viram um só, para o filtro e a ficha falarem "Netflix" e "HBO Max", como a pessoa fala. O que não está na
 * lista também funciona: ganha o próprio nome e o logo do TMDB.
 */

import { normalizar } from "./base.js";

/**
 * A ordem é a dos botões quando ainda não se sabe o que a pessoa assina. `artigo` é o que vai antes do nome numa frase.
 * `busca` recebe o título já codificado; o serviço que não aceita o nome no endereço da busca abre no `inicio`.
 */
export const SERVICOS = [
  { id: "netflix", nome: "Netflix", artigo: "a", cor: "#c11119", tinta: "#ffffff", casa: /netflix/i, busca: (t) => `https://www.netflix.com/search?q=${t}` },
  { id: "prime", nome: "Prime Video", artigo: "o", cor: "#0b74c4", tinta: "#ffffff", casa: /^(amazon )?prime video|^amazon video/i, busca: (t) => `https://www.primevideo.com/search?phrase=${t}` },
  { id: "hbomax", nome: "HBO Max", artigo: "a", cor: "#08070d", tinta: "#ffffff", casa: /^hbo( max)?$|^max$/i, inicio: "https://play.hbomax.com/" },
  { id: "disney", nome: "Disney+", artigo: "o", cor: "#11276f", tinta: "#ffffff", casa: /^disney/i, inicio: "https://www.disneyplus.com/pt-br" },
  { id: "globoplay", nome: "Globoplay", artigo: "o", cor: "#ff5a2b", tinta: "#2a0900", casa: /globoplay/i, busca: (t) => `https://globoplay.globo.com/busca/?q=${t}` },
  { id: "apple", nome: "Apple TV", artigo: "a", cor: "#e9e9ee", tinta: "#111114", casa: /^apple tv/i, busca: (t) => `https://tv.apple.com/br/search?term=${t}` },
  { id: "paramount", nome: "Paramount+", artigo: "o", cor: "#0b57e0", tinta: "#ffffff", casa: /^paramount/i, inicio: "https://www.paramountplus.com/br/search/" },
  { id: "crunchyroll", nome: "Crunchyroll", artigo: "a", cor: "#f47521", tinta: "#1c0a00", casa: /crunchyroll/i, busca: (t) => `https://www.crunchyroll.com/pt-br/search?q=${t}` },
  { id: "telecine", nome: "Telecine", artigo: "o", cor: "#8c1230", tinta: "#ffffff", casa: /telecine/i, busca: (t) => `https://globoplay.globo.com/busca/?q=${t}` },
  { id: "claro", nome: "Claro tv+", artigo: "o", cor: "#c8201a", tinta: "#ffffff", casa: /^claro/i, inicio: "https://www.clarotvmais.com.br/" },
  { id: "mubi", nome: "MUBI", artigo: "a", cor: "#f2efe6", tinta: "#001489", casa: /^mubi/i, inicio: "https://mubi.com/pt/br" },
  { id: "looke", nome: "Looke", artigo: "o", cor: "#5b2a86", tinta: "#ffffff", casa: /^looke/i, inicio: "https://www.looke.com.br/" },
  { id: "mercadoplay", nome: "Mercado Play", artigo: "o", cor: "#ffe600", tinta: "#23285f", casa: /^mercado ?play/i, inicio: "https://play.mercadolivre.com.br/" },
  { id: "pluto", nome: "Pluto TV", artigo: "a", cor: "#fff200", tinta: "#111114", casa: /^pluto/i, inicio: "https://pluto.tv/br" },
  { id: "youtube", nome: "YouTube", artigo: "o", cor: "#d90429", tinta: "#ffffff", casa: /^youtube/i, busca: (t) => `https://www.youtube.com/results?search_query=${t}` },
  { id: "google", nome: "Google Play", artigo: "o", cor: "#2f6fed", tinta: "#ffffff", casa: /^google/i, busca: (t) => `https://play.google.com/store/search?c=movies&q=${t}` },
];

const POR_ID = new Map(SERVICOS.map((s) => [s.id, s]));

/** "HBO Max Amazon Channel" é o HBO Max assinado por dentro do Prime Video: o serviço é um, o caminho é outro. */
const CANAL = /\s+(Amazon|Apple TV)\s+Channel$/i;

/** O serviço de um nome do TMDB, ou do nome que o Claude ou a pessoa escreveu: {s, nome, canal?}. */
export function servicoPeloNome(nomeOriginal) {
  const texto = String(nomeOriginal ?? "").replace(/\s+/g, " ").trim();
  if (!texto) return null;
  const canal = texto.match(CANAL)?.[1];
  const nome = texto.replace(CANAL, "").trim();
  const conhecido = SERVICOS.find((s) => s.casa.test(nome));
  const servico = conhecido
    ? { s: conhecido.id, nome: conhecido.nome }
    // "MGM Plus" e "MGM+" são o mesmo: o sinal e a palavra do fim não contam.
    : { s: `x-${normalizar(nome.replace(/ plus$/i, "")).replace(/ /g, "-")}`, nome };
  if (canal) servico.canal = /apple/i.test(canal) ? "Apple TV" : "Prime Video";
  return servico;
}

/** O nome e as cores de um serviço pelo id, também do que não está na lista (o nome vem de quem chamou). */
export function dadosDoServico(id, nome) {
  return POR_ID.get(id) || { id, nome: nome || id.replace(/^x-/, "").replace(/-/g, " "), cor: "#3f3aa0", tinta: "#ffffff" };
}

/** O nome numa frase: "na Netflix", "do Globoplay". O que não está na lista fica com "em" e "de", que servem a qualquer um. */
const naFrase = (letra, semArtigo) => (id, nome) => {
  const dados = dadosDoServico(id, nome);
  return dados.artigo ? `${letra}${dados.artigo} ${dados.nome}` : `${semArtigo} ${dados.nome}`;
};
export const noServico = naFrase("n", "em");
export const doServico = naFrase("d", "de");

/** Junta os nomes repetidos do mesmo serviço; o assinado direto vale mais que o canal dentro de outro. */
export function semRepetir(servicos) {
  const unicos = new Map();
  for (const servico of servicos) {
    const antes = unicos.get(servico.s);
    if (!antes || (antes.canal && !servico.canal)) unicos.set(servico.s, servico);
  }
  return [...unicos.values()];
}

const UUID = "[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}";
/**
 * A página de um título em cada streaming: o site, o pedaço do endereço que diz qual é o título e o endereço que o celular
 * abre. O número do título é o mesmo em todos os países, e a página achada em outro vira a daqui. `exemplo` é para quem
 * procura saber como ela é.
 */
const PAGINAS = {
  netflix: {
    site: /(^|\.)netflix\.com$/, titulo: /\/title\/(\d{4,12})(?=\/|$)/,
    endereco: ([, n]) => `https://www.netflix.com/title/${n}`, exemplo: "https://www.netflix.com/title/NÚMERO",
  },
  prime: {
    site: /(^|\.)primevideo\.com$/, titulo: new RegExp(`/(?:detail|dp)/(?:[^/]+/)?(0[A-Z0-9]{24,27}|amzn1\\.dv\\.gti\\.${UUID})(?=/|$)`),
    endereco: ([, n]) => `https://www.primevideo.com/detail/${n}`, exemplo: "https://www.primevideo.com/detail/CÓDIGO",
  },
  hbomax: {
    site: /(^|\.)(hbo)?max\.com$/, titulo: new RegExp(`/(movie|show|mini-series|topical|standalone)s?/(?:[^/]+/){0,2}(${UUID})(?=/|$)`),
    endereco: ([, tipo, n]) => `https://play.hbomax.com/${tipo}/${n}`, exemplo: "https://www.hbomax.com/br/pt/movies/NOME/CÓDIGO (ou /shows/)",
  },
  disney: {
    site: /(^|\.)disneyplus\.com$/, titulo: new RegExp(`/(browse/entity-${UUID}|(?:movies|series)/[^/]+/[A-Za-z0-9]{10,14})(?=/|$)`),
    endereco: ([, qual]) => `https://www.disneyplus.com/pt-br/${qual}`, exemplo: "https://www.disneyplus.com/pt-br/browse/entity-CÓDIGO",
  },
  globoplay: {
    site: /^globoplay\.globo\.com$/, titulo: /^\/([\w-]+\/t\/[A-Za-z0-9]{8,14})(?=\/|$)/,
    endereco: ([, qual]) => `https://globoplay.globo.com/${qual}/`, exemplo: "https://globoplay.globo.com/NOME/t/CÓDIGO/",
  },
  apple: {
    site: /^tv\.apple\.com$/, titulo: /\/(movie|show)\/(?:[^/]+\/)?(umc\.cmc\.[a-z0-9]{10,40})(?=\/|$)/,
    endereco: ([, tipo, n]) => `https://tv.apple.com/br/${tipo}/${n}`, exemplo: "https://tv.apple.com/br/movie/NOME/umc.cmc.CÓDIGO (ou /show/)",
  },
  paramount: {
    // Aqui o endereço muda de um país para outro: só serve o do Brasil.
    site: /(^|\.)paramountplus\.com$/, titulo: /^\/br\/((?:movies|shows)\/[\w-]+(?:\/[\w-]+)*)\/?$/,
    endereco: ([, qual]) => `https://www.paramountplus.com/br/${qual}/`, exemplo: "https://www.paramountplus.com/br/shows/NOME/ (ou /movies/)",
  },
  crunchyroll: {
    site: /(^|\.)crunchyroll\.com$/, titulo: /\/series\/([A-Z0-9]{8,12})(?=\/|$)/,
    endereco: ([, n]) => `https://www.crunchyroll.com/pt-br/series/${n}`, exemplo: "https://www.crunchyroll.com/pt-br/series/CÓDIGO/NOME",
  },
  mubi: {
    site: /(^|\.)mubi\.com$/, titulo: /\/films\/([\w-]+)(?=\/|$)/,
    endereco: ([, qual]) => `https://mubi.com/pt/br/films/${qual}`, exemplo: "https://mubi.com/pt/br/films/NOME",
  },
};

/** Quem abre o título: o canal assinado por dentro de outro streaming só abre no aplicativo desse outro. */
export const quemAbre = ({ s, canal }) => ({ "Prime Video": "prime", "Apple TV": "apple" })[canal] || s;

/** Como é a página de um título no streaming, para quem vai procurar por ela; null quando não se sabe. */
export const exemploDaPagina = (servico) => PAGINAS[quemAbre(servico)]?.exemplo || null;

/** O endereço conferido da página de um título; null quando não é do site do streaming ou não é a página de um título. */
export function paginaNoServico(servico, endereco) {
  const pagina = PAGINAS[quemAbre(servico)];
  const [, site, caminho] = String(endereco ?? "").match(/^https:\/\/([a-z0-9.-]+)(\/[^?#\s]*)/) || [];
  const qual = pagina && site && pagina.site.test(site) && caminho.match(pagina.titulo);
  return qual ? pagina.endereco(qual) : null;
}

/** O JustWatch mostra onde está quase tudo: é para onde vai quem quer conferir, e o título de um streaming que o app não conhece. */
export const buscaNoJustWatch = (titulo) => `https://www.justwatch.com/br/busca?q=${encodeURIComponent(titulo)}`;

/**
 * Para onde o Abrir leva: a página do título no streaming, quando já se sabe qual é; senão, a busca de lá com o nome
 * escrito; senão, a entrada. `como` diz qual foi: "pagina", "busca", "inicio" ou "fora", quando o streaming não é
 * conhecido.
 */
export function caminhoNoServico(servico, titulo) {
  if (servico.link) return { href: servico.link, como: "pagina" };
  const { busca, inicio } = POR_ID.get(quemAbre(servico)) || {};
  if (busca) return { href: busca(encodeURIComponent(titulo)), como: "busca" };
  return inicio ? { href: inicio, como: "inicio" } : { href: buscaNoJustWatch(titulo), como: "fora" };
}
