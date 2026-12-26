/**
 * Os gêneros em português. O TMDB numera os de filme e os de série de jeitos diferentes (em série, "Action & Adventure"
 * é um só, e não há romance nem terror), então cada gênero daqui diz os números de cada lado. As `palavras` são as marcas
 * que o TMDB põe na obra ("horror", "zombie"): é por elas que se acha a série dos gêneros que ele só tem em filme.
 */

export const GENEROS = [
  { nome: "Ação", filme: [28], serie: [10759] },
  { nome: "Animação", filme: [16], serie: [16] },
  { nome: "Aventura", filme: [12], serie: [10759] },
  { nome: "Comédia", filme: [35], serie: [35] },
  { nome: "Crime", filme: [80], serie: [80] },
  { nome: "Documentário", filme: [99], serie: [99] },
  { nome: "Drama", filme: [18], serie: [18] },
  { nome: "Família", filme: [10751], serie: [10751, 10762] },
  { nome: "Fantasia", filme: [14], serie: [10765] },
  { nome: "Faroeste", filme: [37], serie: [37] },
  { nome: "Ficção científica", filme: [878], serie: [10765] },
  { nome: "Guerra", filme: [10752], serie: [10768] },
  { nome: "História", filme: [36], serie: [], palavras: [192772, 15060] },
  { nome: "Mistério", filme: [9648], serie: [9648] },
  { nome: "Música", filme: [10402], serie: [], palavras: [4344, 283297] },
  { nome: "Novela", filme: [], serie: [10766] },
  { nome: "Reality", filme: [], serie: [10764] },
  { nome: "Romance", filme: [10749], serie: [], palavras: [9840] },
  { nome: "Sitcom", filme: [], serie: [], palavras: [193171] },
  { nome: "Suspense", filme: [53], serie: [], palavras: [316362, 288394, 12565] },
  { nome: "Terror", filme: [27], serie: [], palavras: [315058, 256183, 12377, 250593] },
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

/** Como pedir um gênero ao catálogo do TMDB; null quando aquele tipo não tem o gênero (filme de reality, por exemplo). */
export function pedidoDoGenero(nome, tipo) {
  const { [tipo]: numeros = [], palavras } = GENEROS.find((g) => g.nome === nome) || {};
  if (numeros.length) return { with_genres: numeros.join("|") };
  return tipo === "serie" && palavras ? { with_keywords: palavras.join("|") } : null;
}

/** Os gêneros que o catálogo tem de um tipo; sem dizer qual ("" ou "tudo"), todos. */
export const generosDe = (tipo) => NOMES_DOS_GENEROS.filter((nome) => !["filme", "serie"].includes(tipo) || pedidoDoGenero(nome, tipo));
