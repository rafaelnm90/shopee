/**
 * Os gêneros em português. O TMDB numera os de filme e os de série de jeitos diferentes (em série, "Action & Adventure"
 * é um só, e não há romance nem terror), então cada gênero daqui diz os números de cada lado. As `palavras` são as marcas
 * que o TMDB põe na obra ("horror", "zombie"): é por elas que se acha a série dos gêneros que ele só tem em filme. O `dito` é
 * como as pessoas o escrevem na lupa, sem acento (recorte.js).
 */

export const GENEROS = [
  { nome: "Ação", filme: [28], serie: [10759], dito: "acao" },
  { nome: "Animação", filme: [16], serie: [16], dito: "animacao|animacoes|animad[oa]s?" },
  { nome: "Aventura", filme: [12], serie: [10759], dito: "aventuras?" },
  { nome: "Comédia", filme: [35], serie: [35], dito: "comedias?|comic[oa]s?" },
  { nome: "Crime", filme: [80], serie: [80], dito: "crimes?|policial|policiais" },
  { nome: "Documentário", filme: [99], serie: [99], dito: "documentarios?" },
  { nome: "Drama", filme: [18], serie: [18], dito: "dramas?|dramatic[oa]s?" },
  { nome: "Família", filme: [10751], serie: [10751, 10762], dito: "familia|infantil|infantis|criancas?" },
  { nome: "Fantasia", filme: [14], serie: [10765], dito: "fantasia" },
  { nome: "Faroeste", filme: [37], serie: [37], dito: "faroestes?|western|bang bang|velho oeste" },
  { nome: "Ficção científica", filme: [878], serie: [10765], dito: "ficcao cientifica|ficcao|sci ?fi" },
  { nome: "Guerra", filme: [10752], serie: [10768], dito: "guerras?" },
  { nome: "História", filme: [36], serie: [], palavras: [192772, 15060], dito: "historias?|historic[oa]s?" },
  { nome: "Mistério", filme: [9648], serie: [9648], dito: "misterios?" },
  { nome: "Música", filme: [10402], serie: [], palavras: [4344, 283297], dito: "musica|musical|musicais" },
  { nome: "Novela", filme: [], serie: [10766], dito: "novelas?" },
  { nome: "Reality", filme: [], serie: [10764], dito: "reality shows?|reality|realities" },
  { nome: "Romance", filme: [10749], serie: [], palavras: [9840], dito: "romances?|romantic[oa]s?" },
  { nome: "Sitcom", filme: [], serie: [], palavras: [193171], dito: "sitcoms?" },
  { nome: "Suspense", filme: [53], serie: [], palavras: [316362, 288394, 12565], dito: "suspense|thrillers?" },
  { nome: "Terror", filme: [27], serie: [], palavras: [315058, 256183, 12377, 250593], dito: "terror|horror" },
];

export const NOMES_DOS_GENEROS = GENEROS.map((g) => g.nome);

/** Os nomes dos números que o TMDB devolve, na ordem dele (o primeiro é o principal). */
const PELO_NUMERO = {
  28: ["Ação"], 12: ["Aventura"], 16: ["Animação"], 35: ["Comédia"], 80: ["Crime"], 99: ["Documentário"], 18: ["Drama"],
  10751: ["Família"], 14: ["Fantasia"], 36: ["História"], 27: ["Terror"], 10402: ["Música"], 9648: ["Mistério"],
  10749: ["Romance"], 878: ["Ficção científica"], 53: ["Suspense"], 10752: ["Guerra"], 37: ["Faroeste"],
  10759: ["Ação", "Aventura"], 10762: ["Família"], 10764: ["Reality"], 10765: ["Ficção científica", "Fantasia"],
  10766: ["Novela"], 10768: ["Guerra"],
};

export function nomesDosGeneros(numeros) {
  return [...new Set((numeros || []).flatMap((n) => PELO_NUMERO[n] || []))];
}

/** Os gêneros que a série tem pelas marcas dela, que o TMDB dá à parte: [{id}, ...]. */
export const generosPelasPalavras = (palavras) =>
  GENEROS.filter((g) => g.palavras && (palavras || []).some(({ id }) => g.palavras.includes(id))).map((g) => g.nome);

/**
 * Como pedir um gênero, ou vários que valem juntos, ao catálogo do TMDB; null quando aquele tipo não tem um deles (filme de reality, por
 * exemplo). Ele aceita "um destes" ou "todos estes", e não os dois na mesma pergunta: de cada um dos juntos vai o número principal.
 */
export function pedidoDoGenero(nomes, tipo) {
  const pedido = {};
  for (const nome of [nomes].flat()) {
    const { [tipo]: numeros = [], palavras } = GENEROS.find((g) => g.nome === nome) || {};
    if (numeros.length) (pedido.with_genres ??= []).push(numeros);
    else if (tipo === "serie" && palavras) (pedido.with_keywords ??= []).push(palavras);
    else return null;
  }
  return Object.fromEntries(Object.entries(pedido).map(([como, quais]) => [como, quais.length > 1 ? quais.map(([principal]) => principal).join(",") : quais[0].join("|")]));
}

/** Os gêneros que o catálogo tem de um tipo; sem dizer qual ("" ou "tudo"), todos. */
export const generosDe = (tipo) => NOMES_DOS_GENEROS.filter((nome) => !["filme", "serie"].includes(tipo) || pedidoDoGenero(nome, tipo));
