/**
 * O site do Claro tv+ de mentira, como o de verdade responde a um visitante. A busca devolve o que parece com o nome, cada versão de um
 * título à parte e sem dizer o ano, o canal nem o prazo. O resto está nas fichas, pedidas pelo número: o prazo de um filme só vem com os
 * detalhes, e o da série não vem nunca.
 */

/**
 * O catálogo: {id, title, type, ano, canais, desde, ate}. Na busca, a versão pode ter outro nome, o `naBusca`, e outro tipo, o
 * `tipoNaBusca`.
 */
export const DO_CLARO = [
  { id: 2001, title: "Duna", type: "movie", ano: 2021, canais: [] },
  { id: 2002, naBusca: "Dune", title: "Duna", type: "movie", ano: 2021, canais: [{ name: "HBO", hasLive: true }], ate: "2099-02-01T02:59:59.000Z" },
  { id: 2003, title: "Duna", type: "movie", ano: 1984, canais: [{ name: "Claro Video", isFree: true }] },
  { id: 1002004, title: "Dark", type: "tvshow", ano: 2017, canais: [{ name: "Claro Video", isFree: true }] },
];

const ERRADO = [400, { status: "INVALID_REQUEST", message: "A required parameter was not specified for this request.", response: null }];

/** O que o site responde a um pedido, [status, dados]. Os cabeçalhos vêm com os nomes em letras minúsculas. */
export function responderClaro(url, cabecalhos, catalogo = DO_CLARO) {
  const deFora = url.searchParams;
  // Os parâmetros vêm também num cabeçalho.
  if (deFora.get("channel") !== "PCTV" || cabecalhos["x-querystring"] !== String(deFora)) return ERRADO;
  const certo = (response) => [200, { status: "OK", message: "The request has succeeded.", response }];
  if (url.pathname.endsWith("/avsclient/contents")) {
    if (!deFora.has("id")) return ERRADO;
    const comDetalhes = deFora.get("include") === "details";
    const fichas = catalogo.filter(({ id }) => deFora.getAll("id").includes(String(id)));
    return certo(fichas.map(({ id, title, type, ano, canais = [], desde, ate }) => ({
      id, title, type, releaseYear: String(ano), tvChannels: canais.map((canal) => ({ isFree: false, hasLive: false, ...canal })),
      startDate: (comDetalhes && type === "movie" && desde) || null, expiresDate: (comDetalhes && type === "movie" && ate) || null,
    })));
  }
  const quantos = Number(new URLSearchParams(cabecalhos["x-carouselvod"]).get("pageSize"));
  if (!url.pathname.endsWith("/avsclient/1.3/contents/search") || !deFora.get("query") || !quantos) return ERRADO;
  const parecidos = catalogo.slice(0, quantos).map(({ id, title, naBusca = title, type, tipoNaBusca = type }) => ({ id: String(id), title: naBusca, type: tipoNaBusca }));
  return certo({ carousels: [{ title: "Catálogo", type: "vod", contentAmount: parecidos.length, contents: parecidos }] });
}
