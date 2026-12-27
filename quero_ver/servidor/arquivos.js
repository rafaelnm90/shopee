/**
 * Entrega os arquivos do app, os da pasta publico/. Eles vão dentro do próprio Worker, postos nele pelo
 * ferramentas/empacotar.mjs: o envio à parte que a Cloudflare tem para arquivos usa uma senha temporária no mesmo cabeçalho
 * em que o ambiente do Claude põe a chave da conta, e a troca de uma pela outra o faria recusar tudo.
 */

import { LINGUAS } from "../publico/js/wikipedia.js";

const TIPOS = {
  html: "text/html; charset=utf-8",
  js: "text/javascript; charset=utf-8",
  css: "text/css; charset=utf-8",
  txt: "text/plain; charset=utf-8",
  svg: "image/svg+xml",
  png: "image/png",
  woff2: "font/woff2",
  webmanifest: "application/manifest+json",
};

/** Tudo vem do próprio app, menos os cartazes, do TMDB, as páginas dos títulos nos streamings, do Wikidata, e os artigos das sinopses, da Wikipédia. */
const SO_DAQUI = [
  "default-src 'none'",
  "script-src 'self'",
  "style-src 'self'",
  "font-src 'self'",
  "img-src 'self' https://image.tmdb.org",
  `connect-src 'self' https://image.tmdb.org https://query.wikidata.org ${LINGUAS.map((lingua) => `https://${lingua}.wikipedia.org`).join(" ")}`,
  "manifest-src 'self'",
  "worker-src 'self'",
  "form-action 'self'",
  "base-uri 'none'",
  "frame-ancestors 'none'",
].join("; ");

const SEMPRE = { "content-security-policy": SO_DAQUI, "x-content-type-options": "nosniff", "referrer-policy": "no-referrer" };

/**
 * `arquivos` tem os bytes e a marca (hash) de cada endereço: { "/app.js": { corpo, marca } }, com a página em "/".
 * O celular pergunta sempre se o que ele tem ainda vale; pela marca, a resposta é um "vale", sem o arquivo de novo.
 */
export function entregar(arquivos, pedido) {
  const { pathname } = new URL(pedido.url);
  if (!Object.hasOwn(arquivos, pathname)) return new Response("Aqui não tem nada.", { status: 404, headers: { ...SEMPRE, "content-type": TIPOS.txt } });
  if (pedido.method !== "GET" && pedido.method !== "HEAD") return new Response(null, { status: 405, headers: { ...SEMPRE, allow: "GET, HEAD" } });
  const { corpo, marca } = arquivos[pathname];
  const cabecalhos = { ...SEMPRE, "cache-control": "public, max-age=0, must-revalidate", etag: `"${marca}"` };
  if ((pedido.headers.get("if-none-match") || "").includes(`"${marca}"`)) return new Response(null, { status: 304, headers: cabecalhos });
  return new Response(corpo, { headers: { ...cabecalhos, "content-type": TIPOS[pathname === "/" ? "html" : pathname.split(".").pop()] } });
}
