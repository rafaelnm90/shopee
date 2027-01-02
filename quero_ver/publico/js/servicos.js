/**
 * Os streamings: o nome curto, a cor e, de cada um, a busca, a entrada e como é a página de um título.
 *
 * O TMDB traz o mesmo serviço com vários nomes ("Netflix", "Netflix Standard with Ads", "HBO Max Amazon Channel").
 * Aqui todos viram um só, para o filtro e a ficha falarem "Netflix" e "HBO Max", como a pessoa fala. O que não está na
 * lista também funciona: ganha o próprio nome e o logo do TMDB, e o endereço dele está em OUTROS.
 */

import { normalizar } from "./base.js";

/** Os dois grupos de streaming, onde eles aparecem juntos: os da pessoa na frente e em destaque (README.md, Decisões do Rafael). */
export const ASSINA = "Você assina";
export const NAO_ASSINA = "Você não assina";
/** O catálogo que o TMDB diz ser do Claro tem também o que não vem no plano, e só a ficha de cada um, que pergunta a ele, sabe qual é. */
export const DO_CLARO = "Boa parte daqui é de canais que a Claro vende à parte, como HBO e Telecine, ou só se aluga. A ficha de cada título diz.";

/**
 * A ordem é a dos botões quando ainda não se sabe o que a pessoa assina. `artigo` é o que vai antes do nome numa frase.
 * `busca` recebe o título já codificado; o serviço que não aceita o nome no endereço da busca abre no `inicio`. `colar` é o que aceita no
 * site, mas pode abrir no aplicativo sem ele: o nome também vai copiado.
 */
export const SERVICOS = [
  { id: "netflix", nome: "Netflix", artigo: "a", cor: "#c11119", tinta: "#ffffff", casa: /netflix/i, busca: (t) => `https://www.netflix.com/search?q=${t}` },
  { id: "prime", nome: "Prime Video", artigo: "o", cor: "#0b74c4", tinta: "#ffffff", casa: /^(amazon )?prime video|^amazon video/i, busca: (t) => `https://www.primevideo.com/search?phrase=${t}` },
  { id: "hbomax", nome: "HBO Max", artigo: "a", cor: "#08070d", tinta: "#ffffff", casa: /^hbo ?(max)?$|^max$/i, inicio: "https://play.hbomax.com/" },
  { id: "disney", nome: "Disney+", artigo: "o", cor: "#11276f", tinta: "#ffffff", casa: /^disney/i, inicio: "https://www.disneyplus.com/pt-br" },
  { id: "globoplay", nome: "Globoplay", artigo: "o", cor: "#ff5a2b", tinta: "#2a0900", casa: /globoplay/i, busca: (t) => `https://globoplay.globo.com/busca/?q=${t}` },
  { id: "apple", nome: "Apple TV", artigo: "a", cor: "#e9e9ee", tinta: "#111114", casa: /^apple tv/i, busca: (t) => `https://tv.apple.com/br/search?term=${t}` },
  { id: "paramount", nome: "Paramount+", artigo: "o", cor: "#0b57e0", tinta: "#ffffff", casa: /^paramount/i, inicio: "https://www.paramountplus.com/br/search/" },
  { id: "crunchyroll", nome: "Crunchyroll", artigo: "a", cor: "#f47521", tinta: "#1c0a00", casa: /crunchyroll/i, busca: (t) => `https://www.crunchyroll.com/pt-br/search?q=${t}` },
  { id: "telecine", nome: "Telecine", artigo: "o", cor: "#8c1230", tinta: "#ffffff", casa: /telecine/i, busca: (t) => `https://globoplay.globo.com/busca/?q=${t}` },
  { id: "claro", nome: "Claro tv+", artigo: "o", cor: "#c8201a", tinta: "#ffffff", casa: /^claro/i, busca: (t) => `https://www.clarotvmais.com.br/busca?q=${t}`, colar: true },
  { id: "mubi", nome: "MUBI", artigo: "a", cor: "#f2efe6", tinta: "#001489", casa: /^mubi/i, inicio: "https://mubi.com/pt/br" },
  { id: "looke", nome: "Looke", artigo: "o", cor: "#5b2a86", tinta: "#ffffff", casa: /^looke/i, inicio: "https://www.looke.com.br/" },
  { id: "mercadoplay", nome: "Mercado Play", artigo: "o", cor: "#ffe600", tinta: "#23285f", casa: /^mercado ?play/i, inicio: "https://play.mercadolivre.com.br/" },
  { id: "pluto", nome: "Pluto TV", artigo: "a", cor: "#fff200", tinta: "#111114", casa: /^pluto/i, inicio: "https://pluto.tv/br" },
  { id: "youtube", nome: "YouTube", artigo: "o", cor: "#d90429", tinta: "#ffffff", casa: /^youtube/i, busca: (t) => `https://www.youtube.com/results?search_query=${t}` },
  { id: "google", nome: "Google Play", artigo: "o", cor: "#2f6fed", tinta: "#ffffff", casa: /^google/i, busca: (t) => `https://play.google.com/store/search?c=movies&q=${t}` },
];

const POR_ID = new Map(SERVICOS.map((s) => [s.id, s]));

/**
 * O endereço dos outros streamings do Brasil que o TMDB acompanha, os que abrem por si: quem só existe como canal do Prime
 * Video ou da Apple TV abre num dos dois. Conferidos em 25/12/2026; o que não está aqui fica sem o Abrir.
 */
const OUTROS = {
  // O próprio site escreve o nome assim no endereço da busca.
  "x-netmovies": { busca: (t) => `https://www.netmovies.com.br/search/${t.replaceAll("%20", "-").replaceAll("%2F", "_")}` },
  // Aqui o JustWatch é o próprio streaming, com os filmes grátis dele.
  "x-justwatch-tv-beta": { busca: (t) => `https://www.justwatch.com/br/busca?q=${t}` },
  "x-plex": { inicio: "https://watch.plex.tv/" },
  "x-oldflix": { inicio: "https://oldflix.com.br/" },
  "x-filmicca": { inicio: "https://www.filmicca.com.br/" },
  "x-belas-artes-a-la-carte": { inicio: "https://www.belasartesalacarte.com.br/" },
  "x-reserva-imovision": { inicio: "https://www.reservaimovision.com.br/" },
  "x-univer-video": { inicio: "https://www.univervideo.com/" },
  "x-gospel-play": { inicio: "https://www.gospelplay.com/" },
  "x-tv-brasil-play": { inicio: "https://play.ebc.com.br/" },
  "x-lente-curta": { inicio: "https://lentecurtaplus.com/" },
  "x-libreflix": { inicio: "https://libreflix.org/" },
  "x-runtime": { inicio: "https://www.runtime.tv/pt-br" },
  "x-filmzie": { inicio: "https://filmzie.com/" },
  "x-bloodstream": { inicio: "https://bloodstreamtv.com/" },
  "x-artiflix": { inicio: "https://artiflix.com/home" },
  "x-cultpix": { inicio: "https://www.cultpix.com/" },
  "x-found-tv": { inicio: "https://foundtv.com/" },
  "x-true-story": { inicio: "https://www.truestory.film/" },
  "x-docalliance-films": { inicio: "https://dafilms.com/" },
  "x-docsville": { inicio: "https://www.docsville.com/" },
  "x-magellan-tv": { inicio: "https://www.magellantv.com/" },
  "x-curiosity-stream": { inicio: "https://curiositystream.com/" },
  "x-eventive": { inicio: "https://watch.eventive.org/" },
  "x-pijama-films": { inicio: "https://pijamafilms.com/" },
  "x-jolt-film": { inicio: "https://www.jolt.film/" },
  "x-moviesaints": { inicio: "https://moviesaints.com/" },
  "x-caixaforum": { inicio: "https://caixaforumplus.org/" },
  "x-broadwayhd": { inicio: "https://www.broadwayhd.com/" },
  "x-dekkoo": { inicio: "https://watch.dekkoo.com/" },
  "x-revry": { inicio: "https://revry.tv/" },
  "x-wow-presents": { inicio: "https://www.wowpresentsplus.com/" },
  "x-kocowa": { inicio: "https://www.kocowa.com/" },
  "x-tencent-video": { inicio: "https://wetv.vip/" },
  "x-shahid-vip": { inicio: "https://shahid.mbc.net/en" },
  "x-sun-nxt": { inicio: "https://www.sunnxt.com/" },
  "x-hoichoi": { inicio: "https://www.hoichoi.tv/" },
  "x-kableone": { inicio: "https://www.kableone.com/" },
  "x-takflix": { inicio: "https://takflix.com/" },
  "x-artify": { inicio: "https://artify.tv/en/" },
};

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
    site: /(^|\.)primevideo\.com$/, titulo: new RegExp(`/(?:(?:detail|dp)/(?:[^/]+/)?|detail\\?gti=)(0[A-Z0-9]{24,27}|amzn1\\.dv\\.gti\\.${UUID})(?=/|$)`),
    endereco: ([, n]) => (n.startsWith("amzn1") ? `https://app.primevideo.com/detail?gti=${n}` : `https://www.primevideo.com/detail/${n}`), exemplo: "https://www.primevideo.com/detail/CÓDIGO",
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
    // Aqui o nome no endereço muda de um país para outro: sem o /br/, só serve o do filme que vai pelo código.
    site: /(^|\.)paramountplus\.com$/, titulo: /^\/(br\/(?:movies|shows)\/[\w-]+(?:\/[\w-]+)*|movies\/video\/[\w-]{20,40})\/?$/,
    endereco: ([, qual]) => `https://www.paramountplus.com/${qual}/`, exemplo: "https://www.paramountplus.com/br/shows/NOME/ (ou /movies/)",
  },
  crunchyroll: {
    site: /(^|\.)crunchyroll\.com$/, titulo: /\/series\/([A-Z0-9]{8,12})(?=\/|$)/,
    endereco: ([, n]) => `https://www.crunchyroll.com/pt-br/series/${n}`, exemplo: "https://www.crunchyroll.com/pt-br/series/CÓDIGO/NOME",
  },
  mubi: {
    site: /(^|\.)mubi\.com$/, titulo: /\/films\/([\w-]+)(?=\/|$)/,
    endereco: ([, qual]) => `https://mubi.com/pt/br/films/${qual}`, exemplo: "https://mubi.com/pt/br/films/NOME",
  },
  claro: {
    site: /(^|\.)clarotvmais\.com\.br$/, titulo: /^\/((?:filme|series-programa-de-tv)\/[\w~-]+\/\d+)(?=\/|$)/,
    endereco: ([, qual]) => `https://www.clarotvmais.com.br/${qual}`, exemplo: "https://www.clarotvmais.com.br/filme/NOME/NÚMERO (ou /series-programa-de-tv/)",
  },
  mercadoplay: {
    // Cada país tem o próprio site, e em espanhol o assistir é ver. O título é o código do fim: o nome pode vir em outra língua.
    site: /^play\.(mercadolivre\.com\.br|mercadolibre\.(cl|com\.(ar|co|ec|mx|pe|uy)))$/, titulo: /^\/(?:assistir|ver)\/((?:[\w-]+\/)?[0-9a-f]{32})(?=\/|$)/,
    endereco: ([, qual]) => `https://play.mercadolivre.com.br/assistir/${qual}`, exemplo: "https://play.mercadolivre.com.br/assistir/NOME/CÓDIGO",
  },
  pluto: {
    // Cada país tem o próprio catálogo: só serve o do Brasil.
    site: /(^|\.)pluto\.tv$/, titulo: /^\/br\/(movies\/[0-9a-f]{24}|shows\/[\w-]+|on-demand\/(?:movies|series)\/[\w-]+)(?=\/|$)/,
    endereco: ([, qual]) => `https://pluto.tv/br/${qual}/`, exemplo: "https://pluto.tv/br/movies/CÓDIGO/ (ou /shows/NOME/)",
  },
  "x-netmovies": {
    site: /(^|\.)netmovies\.com\.br$/, titulo: /^\/media\/(movies\/\d+\/[\w-]+)(?=\/|$)/,
    endereco: ([, qual]) => `https://www.netmovies.com.br/media/${qual}`, exemplo: "https://www.netmovies.com.br/media/movies/NÚMERO/NOME",
  },
  "x-plex": {
    site: /^watch\.plex\.tv$/, titulo: /\/((?:movie|show)\/[\w-]+)(?=\/|$)/,
    endereco: ([, qual]) => `https://watch.plex.tv/${qual}`, exemplo: "https://watch.plex.tv/movie/NOME (ou /show/)",
  },
};

/** Os streamings do Brasil que a API dos links cobre: o nome dela e o daqui. */
export const NOS_LINKS = {
  netflix: "netflix", prime: "prime", hbo: "hbomax", disney: "disney", apple: "apple", paramount: "paramount", globoplay: "globoplay",
  crunchyroll: "crunchyroll", mubi: "mubi", mercadoplay: "mercadoplay", plutotv: "pluto", plex: "x-plex",
};

/** Se ela cobre este streaming: dos outros, como o Claro tv+, ninguém diz se o título é dublado. */
export const estaNosLinks = (id) => Object.values(NOS_LINKS).includes(id);

/** Os que publicam no Brasil um Top 10 deles, pela lista da mesma API. */
export const COM_TOP_10 = ["netflix", "prime", "hbomax", "disney", "apple", "paramount", "globoplay", "crunchyroll"];

/** Quem abre o título: o canal assinado por dentro de outro streaming só abre no aplicativo desse outro. */
export const quemAbre = ({ s, canal }) => ({ "Prime Video": "prime", "Apple TV": "apple" })[canal] || s;

/** Como é a página de um título no streaming, para quem vai procurar por ela; null quando não se sabe. */
export const exemploDaPagina = (servico) => PAGINAS[quemAbre(servico)]?.exemplo || null;

/** Se o endereço é do site do próprio streaming. */
export const ehDoSite = (servico, endereco) => Boolean(PAGINAS[quemAbre(servico)]?.site.test(String(endereco ?? "").match(/^https:\/\/([a-z0-9.-]+)(?=[/?]|$)/)?.[1] ?? ""));

/** O endereço conferido da página de um título; null quando não é do site do streaming ou não é a página de um título. */
export function paginaNoServico(servico, endereco) {
  const pagina = PAGINAS[quemAbre(servico)];
  // Do que vem depois do ?, só o gti do Prime Video diz qual é o título.
  const [, site, caminho] = String(endereco ?? "").match(/^https:\/\/([a-z0-9.-]+)(\/[^?#\s]*(?:\?gti=[\w.-]+)?)/) || [];
  const qual = pagina && site && pagina.site.test(site) && caminho.match(pagina.titulo);
  return qual ? pagina.endereco(qual) : null;
}

/** Quem quer conferir um título que o TMDB não acompanha encontra quase tudo no JustWatch. */
export const buscaNoJustWatch = (titulo) => `https://www.justwatch.com/br/busca?q=${encodeURIComponent(titulo)}`;

/**
 * Para onde o Abrir leva, sempre dentro do próprio streaming (README.md, Decisões do Rafael): a página do título, quando já se
 * sabe qual é; senão, a busca de lá com o nome escrito; senão, a entrada. `como` diz qual foi: "pagina", "busca" ou "inicio".
 * Do streaming de que o app não sabe o endereço vem null, e ele fica sem o Abrir.
 */
export function caminhoNoServico(servico, titulo) {
  if (servico.link) return { href: servico.link, como: "pagina" };
  const quem = quemAbre(servico);
  const { busca, inicio, colar } = POR_ID.get(quem) || OUTROS[quem] || {};
  if (busca) return { href: busca(encodeURIComponent(titulo)), como: "busca", ...(colar && { colar }) };
  return inicio ? { href: inicio, como: "inicio" } : null;
}
