/**
 * Os streamings: o nome curto, a cor e a busca de cada um.
 *
 * O TMDB traz o mesmo serviço com vários nomes ("Netflix", "Netflix Standard with Ads", "HBO Max Amazon Channel").
 * Aqui todos viram um só, para o filtro e a ficha falarem "Netflix" e "HBO Max", como a pessoa fala. O que não está na
 * lista também funciona: ganha o próprio nome e o logo do TMDB.
 */

import { normalizar } from "./base.js";

/** A ordem é a dos botões quando ainda não se sabe o que a pessoa assina. `busca` recebe o título já codificado. */
export const SERVICOS = [
  { id: "netflix", nome: "Netflix", cor: "#c11119", tinta: "#ffffff", casa: /netflix/i, busca: (t) => `https://www.netflix.com/search?q=${t}` },
  { id: "prime", nome: "Prime Video", cor: "#0b74c4", tinta: "#ffffff", casa: /^(amazon )?prime video|^amazon video/i, busca: (t) => `https://www.primevideo.com/search?phrase=${t}` },
  { id: "hbomax", nome: "HBO Max", cor: "#08070d", tinta: "#ffffff", casa: /^hbo( max)?$|^max$/i },
  { id: "disney", nome: "Disney+", cor: "#11276f", tinta: "#ffffff", casa: /^disney/i },
  { id: "globoplay", nome: "Globoplay", cor: "#ff5a2b", tinta: "#2a0900", casa: /globoplay/i, busca: (t) => `https://globoplay.globo.com/busca/?q=${t}` },
  { id: "apple", nome: "Apple TV", cor: "#e9e9ee", tinta: "#111114", casa: /^apple tv/i, busca: (t) => `https://tv.apple.com/br/search?term=${t}` },
  { id: "paramount", nome: "Paramount+", cor: "#0b57e0", tinta: "#ffffff", casa: /^paramount/i },
  { id: "crunchyroll", nome: "Crunchyroll", cor: "#f47521", tinta: "#1c0a00", casa: /crunchyroll/i, busca: (t) => `https://www.crunchyroll.com/pt-br/search?q=${t}` },
  { id: "telecine", nome: "Telecine", cor: "#8c1230", tinta: "#ffffff", casa: /telecine/i },
  { id: "claro", nome: "Claro tv+", cor: "#c8201a", tinta: "#ffffff", casa: /^claro/i },
  { id: "mubi", nome: "MUBI", cor: "#f2efe6", tinta: "#001489", casa: /^mubi/i },
  { id: "looke", nome: "Looke", cor: "#5b2a86", tinta: "#ffffff", casa: /^looke/i },
  { id: "mercadoplay", nome: "Mercado Play", cor: "#ffe600", tinta: "#23285f", casa: /^mercado ?play/i },
  { id: "pluto", nome: "Pluto TV", cor: "#fff200", tinta: "#111114", casa: /^pluto/i },
  { id: "youtube", nome: "YouTube", cor: "#d90429", tinta: "#ffffff", casa: /^youtube/i, busca: (t) => `https://www.youtube.com/results?search_query=${t}` },
  { id: "google", nome: "Google Play", cor: "#2f6fed", tinta: "#ffffff", casa: /^google/i, busca: (t) => `https://play.google.com/store/search?c=movies&q=${t}` },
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
  return POR_ID.get(id) || { id, nome: nome || id.replace(/^x-/, "").replace(/-/g, " "), cor: "#4a2438", tinta: "#ffffff" };
}

/** Junta os nomes repetidos do mesmo serviço; o assinado direto vale mais que o canal dentro de outro. */
export function semRepetir(servicos) {
  const unicos = new Map();
  for (const servico of servicos) {
    const antes = unicos.get(servico.s);
    if (!antes || (antes.canal && !servico.canal)) unicos.set(servico.s, servico);
  }
  return [...unicos.values()];
}

/** O endereço que abre a busca do serviço já com o título, quando ele tem um. */
export function buscaNoServico(id, titulo) {
  return POR_ID.get(id)?.busca?.(encodeURIComponent(titulo)) || null;
}

/** A página do JustWatch com os links diretos do título em cada serviço, para quem não veio do TMDB. */
export const buscaNoJustWatch = (titulo) => `https://www.justwatch.com/br/busca?q=${encodeURIComponent(titulo)}`;
