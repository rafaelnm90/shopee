/**
 * Um TMDB de mentira para os testes: responde nos mesmos caminhos e no mesmo formato, com uns poucos títulos inventados
 * a partir de títulos de verdade. Os números de provedor são os que o TMDB usa no Brasil para os serviços mais comuns.
 * Junto dele, o Wikidata e a API dos links diretos, com a página de alguns desses títulos nos streamings.
 */

/** O dia de `n` dias atrás no relógio do Brasil, como o TMDB o escreve; com `n` negativo, o que ainda vem. */
export const haDias = (n) => new Date(Date.now() - n * 86_400_000).toLocaleDateString("en-CA", { timeZone: "America/Sao_Paulo" });

const PROVEDORES = {
  8: "Netflix", 1796: "Netflix Standard with Ads", 119: "Amazon Prime Video", 1899: "HBO Max", 1825: "HBO Max Amazon Channel", 337: "Disney Plus",
  307: "Globoplay", 350: "Apple TV+", 531: "Paramount Plus", 283: "Crunchyroll", 227: "Telecine Amazon Channel", 484: "Claro tv+", 11: "MUBI",
  2: "Apple TV Store", 3: "Google Play Movies", 10: "Amazon Video", 47: "Looke", 300: "Pluto TV", 538: "Plex", 167: "Claro video", 1853: "Oldflix",
};

/**
 * [id, tipo, nome, original, estreia, gêneros, minutos ou temporadas, nota, assinatura, aluguel, classificação] e, no que pouca gente viu,
 * quantos votos tem. O teste que muda um filme pode pôr nele o `noBrasil`, os minutos que a tradução para o português diz, que no TMDB são
 * outro dado.
 */
const TITULOS = [
  [438631, "movie", "Duna", "Dune", "2021-09-16", [878, 12], 155, 7.8, [1899, 1825], [2, 3, 10], "14"],
  [693134, "movie", "Duna: Parte Dois", "Dune: Part Two", "2024-02-28", [878, 12], 166, 8.1, [1899, 8], [2, 3], "14"],
  [496243, "movie", "Parasita", "기생충", "2019-05-30", [35, 53, 18], 133, 8.5, [119], [2, 167], "16"],
  [598, "movie", "Cidade de Deus", "Cidade de Deus", "2002-08-31", [18, 80], 129, 8.4, [307, 8], [], "18"],
  [1000837, "movie", "Ainda Estou Aqui", "Ainda Estou Aqui", "2024-11-07", [18, 36], 137, 7.9, [307], [2, 3], "14"],
  [129, "movie", "A Viagem de Chihiro", "千と千尋の神隠し", "2001-07-20", [16, 10751, 14], 125, 8.5, [8], [], "L"],
  [27205, "movie", "A Origem", "Inception", "2010-07-15", [28, 878, 12], 148, 8.4, [1899], [2], "14"],
  [157336, "movie", "Interestelar", "Interstellar", "2014-11-05", [12, 18, 878], 169, 8.4, [531, 119], [2, 3], "10"],
  [346698, "movie", "Barbie", "Barbie", "2023-07-19", [35, 12], 114, 7.0, [1899], [2], "12"],
  [493922, "movie", "Hereditário", "Hereditary", "2018-06-07", [27, 9648], 127, 7.3, [], [2, 3], "16"],
  [1184918, "movie", "Robô Selvagem", "The Wild Robot", "2024-09-12", [16, 878, 10751], 102, 8.3, [8], [], "L"],
  [313369, "movie", "La La Land: Cantando Estações", "La La Land", "2016-11-29", [35, 18, 10749], 129, 7.9, [], [], "L"],
  [76331, "tv", "Succession", "Succession", "2018-06-03", [18, 35], 4, 8.3, [1899], [], "16"],
  [70523, "tv", "Dark", "Dark", "2017-12-01", [80, 18, 10765], 3, 8.4, [8, 1796], [], "16"],
  [95396, "tv", "Ruptura", "Severance", "2022-02-17", [18, 9648, 10765], 2, 8.4, [350], [], "16"],
  [136315, "tv", "O Urso", "The Bear", "2022-06-23", [35, 18], 4, 8.2, [337], [], "16"],
  [1396, "tv", "Breaking Bad: A Química do Mal", "Breaking Bad", "2008-01-20", [18, 80], 5, 8.9, [8], [], "18"],
  [100088, "tv", "The Last of Us", "The Last of Us", "2023-01-15", [18, 10765], 2, 8.5, [1899], [], "18"],
  [67070, "tv", "Fleabag", "Fleabag", "2016-07-21", [35, 18], 2, 8.2, [119], [], "16"],
  [111110, "tv", "One Piece: A Série", "ONE PIECE", "2023-08-31", [10759, 10765], 1, 8.1, [8], [], "14"],
  [240411, "tv", "Dan Da Dan", "ダンダダン", "2024-10-04", [16, 35, 10765], 2, 8.6, [8, 283], [], "16"],
];

/** A emissora de cada série, que também é o streaming daqui, menos no Breaking Bad, no Fleabag e no anime. */
const EMISSORAS = { 76331: [49, "HBO"], 70523: [213, "Netflix"], 95396: [2552, "Apple TV"], 136315: [453, "Hulu"], 1396: [174, "AMC"], 100088: [49, "HBO"], 67070: [3, "BBC Three"], 111110: [213, "Netflix"], 240411: [94, "MBS"], 900008: [1024, "Prime Video"] };

/** As marcas que o TMDB dá à obra, por título: o terror e o suspense das séries só vêm por aqui. */
const PALAVRAS = { 70523: [{ id: 316362, name: "thriller" }, { id: 4379, name: "time travel" }], 95396: [{ id: 288394, name: "suspense" }], 136315: [{ id: 193171, name: "sitcom" }] };

/**
 * Os episódios das séries. As outras têm 9 por temporada, já saíram todos e a série acabou. Estas estão no ar:
 * [episódios de cada temporada, a temporada e o número do último que saiu, o dia do próximo]. A Dan Da Dan segue contando
 * de uma temporada para a outra, como os animes, e a 2ª dela tem dois episódios já marcados para sair. Na `atrasada`, só a
 * data de cada episódio diz que ele já saiu: na ficha, o TMDB ainda anuncia o primeiro como o próximo. O teste que muda os
 * episódios de uma delas os põe no `noAr` da obra.
 */
const NO_AR = {
  100088: { porTemporada: [9, 7], ultimo: [2, 7], proximo: null },
  111110: { porTemporada: [120], ultimo: [1, 120], proximo: null },
  240411: { porTemporada: [12, 12], ultimo: [2, 22], proximo: "2099-01-07" },
  900003: { porTemporada: [8], ultimo: [1, 2], proximo: haDias(-5) },
  900006: { porTemporada: [8], ultimo: [1, 2], proximo: haDias(-9), atrasada: true },
};
const NOMES_DOS_EPISODIOS = ["Piloto", "A Chegada", "O Segredo", "A Volta", "Do Outro Lado", "A Carta", "Sem Saída", "O Encontro", "O Fim da Linha"];

function episodiosDaSerie(obra) {
  const [id, , , , estreia, , temporadas] = obra;
  const noAr = obra.noAr || NO_AR[id % 10_000_000];
  const { porTemporada = Array(temporadas).fill(9), ultimo = [temporadas, 9], proximo = null, atrasada } = noAr || {};
  const segue = ultimo[1] > porTemporada.at(-1);
  const oEpisodio = (season_number, episode_number, air_date) => ({ season_number, episode_number, air_date, runtime: 74 });
  const naFicha = atrasada ? [null, oEpisodio(1, 1, estreia)] : [oEpisodio(...ultimo, estreia), proximo && oEpisodio(ultimo[0], ultimo[1] + 1, proximo)];
  return { porTemporada, ultimo, proximo, naFicha, estreia, terminou: !noAr, numero: (temporada, i) => (segue ? porTemporada.slice(0, temporada - 1).reduce((a, b) => a + b, 0) : 0) + i };
}

/** Só aparecem na busca, para não mudar a ordem dos catálogos. */
const SO_NA_BUSCA = [
  [530915, "movie", "1917", "1917", "2019-12-25", [10752, 18, 28], 119, 8.0, [307], [2], "14"],
  [900021, "movie", "Guerra", "Guerra", "2015-03-01", [10752], 80, 5.0, [8], [], "14", 40],
  [603, "movie", "Matrix", "The Matrix", "1999-03-31", [28, 878], 136, 8.2, [1899], [2], "14"],
  [604, "movie", "Matrix Reloaded", "The Matrix Reloaded", "2003-05-15", [28, 878], 138, 7.1, [1899], [2], "14"],
  [605, "movie", "Matrix Revolutions", "The Matrix Revolutions", "2003-11-05", [28, 878], 129, 6.7, [], [2, 3], "14"],
  [624860, "movie", "Matrix Resurrections", "The Matrix Resurrections", "2021-12-16", [28, 878], 148, 5.7, [8], [2], "14"],
  // Continua a série, sem coleção nenhuma: quem os junta é a tabela das franquias.
  [559969, "movie", "El Camino: Um Filme de Breaking Bad", "El Camino: A Breaking Bad Movie", "2019-10-11", [80, 18], 122, 7.0, [8], [], "16"],
  // Os números são os da tabela das franquias, e os nomes, inventados: a série conta de novo a história dos dois filmes.
  [671, "movie", "Varinhas", "Varinhas", "2001-11-16", [12, 14], 120, 7.0, [1899], [], "L"],
  [672, "movie", "Varinhas 2", "Varinhas 2", "2002-11-13", [12, 14], 120, 7.0, [1899], [], "L"],
  [224377, "tv", "Varinhas: A Série", "Varinhas: A Série", "2024-12-25", [10759, 10765], 1, 7.0, [1899], [], "12"],
  // Quatro histórias inteiras da mesma franquia, com os números da tabela e nomes inventados.
  [101512, "tv", "Bigodes", "Bigodes", "1958-10-01", [16], 2, 7.0, [1899], [], "L"],
  [36523, "movie", "Bigodes: O Filme", "Bigodes: O Filme", "1988-02-26", [16], 82, 7.0, [8], [], "L"],
  [11187, "tv", "O Novo Bigodes", "O Novo Bigodes", "1995-09-16", [16], 2, 7.0, [1899], [], "L"],
  [105357, "movie", "O Natal do Bigodes", "Bigodes at Christmas", "2004-10-05", [16], 72, 7.0, [8], [], "L"],
  // A série e a outra versão dela.
  [60625, "tv", "Rick and Morty", "Rick and Morty", "2013-12-02", [16, 35], 2, 8.7, [1899], [], "16"],
  [202282, "tv", "Rick and Morty: O Anime", "Rick and Morty: Anime", "2024-08-15", [16, 35], 1, 7.0, [1899], [], "16"],
  // Três versões da mesma história, com os números da tabela e nomes inventados. A primeira não está em streaming nenhum.
  [14009, "tv", "Mansão", "Mansão", "1964-09-18", [35], 2, 7.0, [], [], "10"],
  [12925, "tv", "Mansão: O Desenho", "Mansão: O Desenho", "1992-09-12", [16, 35], 2, 7.0, [8], [], "L"],
  [119051, "tv", "Mansão Nova", "Mansão Nova", "2022-11-23", [35, 10765], 2, 7.0, [1899], [], "14"],
  // Uma saga de anime inventada, que só o começo do nome original junta. O filme é do meio da segunda temporada da série.
  [900101, "tv", "Esferas", "エスフェラス", "2001-04-01", [16, 10759], 3, 8.0, [1899], [], "12"],
  [900102, "movie", "Esferas: A Última Luz", "エスフェラス 最後の光", "2001-07-20", [16, 28], 80, 7.0, [8], [], "12"],
  [900103, "tv", "Esferas Z", "エスフェラスZ", "2004-04-04", [16, 10759], 2, 8.0, [8], [], "12"],
  // Inventados: nunca vão estar entre as páginas que o app sabe de cor.
  [900001, "movie", "O Farol Achado", "O Farol Achado", "2020-01-10", [18], 100, 7.0, [1899], [], "12"],
  [900002, "movie", "O Farol Sumido", "O Farol Sumido", "2020-02-10", [18], 100, 7.0, [1899], [], "12"],
  [900003, "tv", "Estreia da Semana", "Estreia da Semana", haDias(2), [18], 1, 7.0, [], [], "14"],
  [900004, "tv", "Estreia de Outro País", "Estreia de Outro País", haDias(2), [18], 1, 7.0, [], [], "14"],
  [900005, "movie", "Estreia do Mês que Vem", "Estreia do Mês que Vem", haDias(-30), [18], 100, 7.0, [], [], "14"],
  [900006, "tv", "Estreia de Hoje", "Estreia de Hoje", haDias(0), [18], 1, 7.0, [], [], "14"],
  [900007, "movie", "Filme de Hoje", "Filme de Hoje", haDias(0), [18], 100, 7.0, [], [], "14"],
  [900008, "tv", "Toda Sexta", "Toda Sexta", haDias(30), [18], 1, 7.0, [119], [], "14"],
  // Sem nome nem sinopse em português: os dois são os escritos para o app (em_portugues.js).
  Object.assign([419786, "movie", "Doctor Who: Time Crash", "Doctor Who: Time Crash", "2007-11-16", [878, 35], 8, 7.0, [8], [], "L"], { sinopse: "" }),
  [900009, "movie", "Extraordinários: A Reunião", "Extraordinários: A Reunião", "2024-03-01", [16], 74, 7.0, [1899], [], "L"],
  // A página dele, a API dos links só sabe em outros países.
  [900010, "movie", "O Farol Vizinho", "O Farol Vizinho", "2020-03-10", [18], 100, 7.0, [1899], [], "12"],
];

/** Os títulos que o TMDB ainda não acha no Brasil: a emissora de cada um, se é série, e de quantos outros países ele já sabe. */
const SEM_O_BRASIL = { 900003: [{ id: 49, name: "HBO" }, 2], 900004: [{ id: 1024, name: "Prime Video" }, 29], 900006: [{ id: 49, name: "HBO" }, 2], 900007: [null, 0] };
/** O que ele anota na data em que um filme sai em casa, em cada país. */
const ANOTADOS = { 900007: ["US", "PT"].map((pais) => ({ iso_3166_1: pais, release_dates: [{ type: 4, release_date: `${haDias(0)}T00:00:00.000Z`, note: "Netflix" }] })) };

/**
 * As sequências, fora da ordem, como o TMDB às vezes manda, e com uma parte que ainda não estreou. A cópia da Duna: Parte
 * Dois do ACERVO também leva à Duna: são duas continuações do mesmo filme no mesmo catálogo.
 */
const COLECOES = { 726871: [693134, 438631], 726872: [10_693134, 438631], 2344: [605, 603, 624860, 604], 1241: [672, 671] };
const POR_VIR = { id: 9, title: "Uma parte que ainda não estreou", release_date: "2099-01-01", genre_ids: [] };

/** O item do Wikidata de cada título é o número do TMDB com um Q na frente. */
const NO_WIKIDATA = {
  Q27205: { P8298: "movie/11111111-2222-3333-4444-555555555555" },
  Q900001: { P8298: "movie/99999999-2222-3333-4444-555555555555" },
  Q70523: { P1874: "80100172" },
  Q95396: { P9751: "umc.cmc.mentira0serie0ruptura" },
  Q1396: { P1874: "isto não é um número" },
};

/** Os artigos que cada item do Wikidata tem, e o que a Wikipédia responde de cada um. O texto é inventado para os testes. */
const ARTIGOS = { Q67070: ["https://en.wikipedia.org/wiki/Fleabag"], Q1396: ["https://pt.wikipedia.org/wiki/S%C3%A9rie_da_Qu%C3%ADmica"] };
const TEXTOS = {
  "https://en.wikipedia.org Fleabag": "Fleabag is a television series of two seasons.\n\n\n== Plot ==\nA woman runs a small café in London that nobody visits. She lives alone, steals a statue from her stepmother and tells the camera everything that she hides from her family.\n\n\n== Reception ==\nIt won many prizes.",
};

/** GET /w/api.php?action=query&prop=extracts&titles=Fleabag */
export function responderWikipedia(url) {
  const extract = TEXTOS[`${url.origin} ${url.searchParams.get("titles")}`];
  return { batchcomplete: true, query: { pages: [extract ? { pageid: 1, ns: 0, title: url.searchParams.get("titles"), extract } : { ns: 0, title: url.searchParams.get("titles"), missing: true }] } };
}

export function responderWikidata(consulta) {
  if (consulta.includes("schema:about")) {
    const artigos = ARTIGOS[consulta.match(/wd:(Q\d+)/)?.[1]] || [];
    return { head: { vars: ["artigo"] }, results: { bindings: artigos.map((value) => ({ artigo: { type: "uri", value } })) } };
  }
  const pedidos = (letra) => [...consulta.matchAll(new RegExp(`${letra}:(\\w+)`, "g"))].map(([, nome]) => nome);
  const uri = (tipo, nome) => ({ type: "uri", value: `http://www.wikidata.org/${tipo}/${nome}` });
  const bindings = pedidos("wd").flatMap((q) => Object.entries(NO_WIKIDATA[q] || {})
    .filter(([p]) => pedidos("wdt").includes(p))
    .map(([p, numero]) => ({ item: uri("entity", q), qual: uri("prop/direct", p), numero: { type: "literal", value: numero } })));
  return { head: { vars: ["item", "qual", "numero"] }, results: { bindings } };
}

export const CHAVE_DOS_LINKS = "chave-de-mentira-dos-links-diretos";
/** As páginas que a API dos links conhece, por título: [serviço, jeito de ver, endereço, quando sai de lá]. */
const NOS_LINKS = {
  // De graça em lugares que o TMDB não diz: a Pluto TV, que ele conhece de outros títulos, e o Mercado Play, que nem isso.
  "movie/598": [["globoplay", "subscription", "https://globoplay.globo.com/cidade-de-deus/t/0MENTIRA00/"], ["prime", "rent", "https://www.primevideo.com/detail/0MENTIRAMENTIRAMENTIRA0002"], ["plutotv", "free", "https://pluto.tv/br/movies/0123456789abcdef01234567/", "2099-01-01"]],
  "movie/313369": [["mercadoplay", "free", "https://play.mercadolivre.com.br/assistir/la-la-land/0123456789abcdef0123456789abcdef"]],
  "movie/238": [["paramount", "subscription", "https://www.paramountplus.com/br/movies/video/mentira0chefao0mentira/"]],
  "movie/900002": [["hbo", "subscription", "https://play.hbomax.com/movie/88888888-2222-3333-4444-555555555555"], ["apple", "rent", "https://tv.apple.com/br/movie/o-farol-sumido/umc.cmc.mentira0filme0sumido?playableId=tvs.1"], ["apple", "buy", "https://tv.apple.com/br/movie/o-farol-sumido/umc.cmc.mentira0filme0sumido?playableId=tvs.1"]],
  "tv/76331": [["hbo", "subscription", "https://play.hbomax.com/show/77777777-2222-3333-4444-555555555555"]],
  "tv/900004": [["disney", "subscription", "https://www.disneyplus.com/browse/entity-99999999-2222-3333-4444-555555555555"]],
  "movie/496243": [["prime", "subscription", "https://app.primevideo.com/detail?gti=amzn1.dv.gti.66666666-2222-3333-4444-555555555555"]],
};

/** As que ela só conhece em outros países, e que não vêm para quem pede um país só: [país, serviço, jeito de ver, endereço]. */
const DE_FORA = {
  "movie/900010": [["us", "netflix", "subscription", "https://www.netflix.com/title/90000010"],
    ...["mx", "pt"].map((pais) => [pais, "hbo", "subscription", "https://play.hbomax.com/movie/10101010-2222-3333-4444-555555555555"])],
};

/** Os episódios que ela conhece, por série: [serviço, jeito de ver, a página de cada um, o endereço que já abre tocando], com o número do episódio no lugar do #. */
const NOS_EPISODIOS = {
  "tv/76331": [["hbo", "subscription", "https://play.hbomax.com/show/77777777-2222-3333-4444-555555555555", "https://play.hbomax.com/video/watch/#"]],
  "tv/100088": [["hbo", "subscription", "https://play.hbomax.com/show/66666666-2222-3333-4444-555555555555", "https://play.hbomax.com/video/watch/#"]],
  "tv/70523": [["netflix", "subscription", "https://www.netflix.com/title/80100172", "https://www.netflix.com/watch/#"]],
  "tv/1396": [["netflix", "subscription", "https://www.netflix.com/title/70143836", "https://www.netflix.com/watch/#"]],
  "tv/136315": [["disney", "subscription", "https://www.disneyplus.com/browse/entity-55555555-2222-3333-4444-555555555555", "https://www.disneyplus.com/play/#"]],
  "tv/240411": [["prime", "buy", "https://www.primevideo.com/detail/0MENTIRAMENTIRAMENTIRA0003"], ["crunchyroll", "subscription", "https://www.crunchyroll.com/watch/#"]],
};

const nosStreamings = (lugares, pais = "br") => ({ [pais]: lugares.map(([id, type, link, videoLink, sai, sons]) => ({ ...sons, service: { id, name: id, homePage: "https://exemplo.invalid/" }, type, link, ...(videoLink && { videoLink }), expiresSoon: false, ...(sai && { expiresOn: Date.parse(sai) / 1000 }), availableSince: 1 })) });

/** O que a API responde a GET /shows/movie%2F900002, e, com series_granularity=episode, o de cada episódio. A resposta de verdade traz bem mais do que o app usa. */
/**
 * O Top 10 de um streaming, como a API o manda: numa lista só, as séries e, depois, os filmes, cada lado na ordem dele, que aqui é a do
 * catálogo de trás para a frente. Quem não publica um vem com a lista vazia.
 */
function oTop10(servico) {
  const numero = { hbo: 1899, netflix: 8, crunchyroll: 283 }[servico];
  const dez = (lado) => ACERVO.filter((t) => t[1] === lado && t[8].includes(numero)).slice(0, 10).reverse();
  return [...dez("tv"), ...dez("movie")].map(([id, lado, nome]) => ({ itemType: "show", showType: lado === "tv" ? "series" : "movie", tmdbId: `${lado}/${id}`, title: nome, streamingOptions: {} }));
}

export function responderLinks(url, chave) {
  if (chave !== CHAVE_DOS_LINKS) return [401, { message: "Invalid API key" }];
  const titulo = decodeURIComponent(url.pathname.split("/shows/")[1] || "");
  if (titulo === "top") return [200, url.searchParams.get("country") === "br" ? oTop10(url.searchParams.get("service")) : []];
  if (url.searchParams.get("series_granularity") !== "episode") {
    const deFora = url.searchParams.has("country") ? [] : DE_FORA[titulo] || [];
    if (!NOS_LINKS[titulo] && !deFora.length) return [404, { message: "Show not found" }];
    const daqui = nosStreamings((NOS_LINKS[titulo] || []).map(([id, type, link, sai]) => [id, type, link, null, sai]));
    return [200, { itemType: "show", tmdbId: titulo, streamingOptions: Object.assign(daqui, ...deFora.map(([pais, ...lugar]) => nosStreamings([lugar], pais))) }];
  }
  const lugares = NOS_EPISODIOS[titulo];
  if (!lugares) return [404, { message: "Show not found" }];
  const { porTemporada } = episodiosDaSerie(TITULOS.find(([id]) => titulo === `tv/${id}`));
  const doEpisodio = (temporada, i) => nosStreamings(lugares.map(([id, type, ...enderecos]) => [id, type, ...enderecos.map((endereco) => endereco.replace("#", `${titulo.slice(3)}${temporada}${String(i).padStart(2, "0")}`))]));
  return [200, { itemType: "show", tmdbId: titulo, streamingOptions: nosStreamings(lugares.map(([id, type, link]) => [id, type, link])), seasons: porTemporada.map((quantos, i) => ({
    itemType: "season", title: `Season ${i + 1}`, episodes: Array.from({ length: quantos }, (_, n) => ({ itemType: "episode", title: `Episode ${n + 1}`, streamingOptions: doEpisodio(i + 1, n + 1) })),
  })) }];
}

const SINOPSE = "Uma família importante aceita cuidar do planeta mais perigoso do universo, o único que produz a substância mais valiosa que existe. Quando a traição chega, o herdeiro foge para o deserto e precisa ganhar a confiança do povo de lá.";
const SINOPSE_EM_INGLES = "An important family agrees to look after the most dangerous planet in the universe, the only one that makes the most valuable substance there is.";
/**
 * Quem a busca conhece: [id, nome, o que mais faz, quanto se procura por ele, o elenco e a equipe de que fez parte]. Cada crédito é
 * [lado, id, papel ou função, e, na série, quantos episódios]. O Zé Barbie é um figurante: ninguém procura por ele.
 */
const GENTE = [
  [101, "Timothée Chalamet", "Acting", 40, [["movie", 438631, "Paul Atreides"], ["movie", 693134, "Paul Atreides"], ["movie", 157336, "Tom"], ["tv", 76331, "Self", 1]], [["movie", 129, "Producer"]]],
  [102, "Denis Villeneuve", "Directing", 9, [["movie", 27205, "Self (archive footage)"]], [["movie", 438631, "Director"], ["movie", 693134, "Director"], ["movie", 693134, "Writer"]]],
  [103, "Barbie Nogueira", "Acting", 5, [["tv", 136315, "Marta", 30], ["tv", 100088, "Vizinha", 1], ["movie", 346698, "Fotógrafa"]], []],
  [104, "Zé Barbie", "Acting", 0.2, [["movie", 346698, "Dançarino"]], []],
];
const PESSOAS = ["Denis Villeneuve", "Timothée Chalamet", "Rebecca Ferguson", "Zendaya", "Oscar Isaac", "Jason Momoa", "Stellan Skarsgård", "Josh Brolin", "Javier Bardem"];

/** Os feitos em português: Cidade de Deus e Ainda Estou Aqui. */
const DAQUI = [598, 1000837];
const resumo = ([id, lado, nome, original, estreia, generos, , nota, , , , votos], i) => ({
  id, overview: nome === "Fleabag" ? "" : SINOPSE, vote_average: nota, vote_count: votos ?? 9000 - i, popularity: 900 - i * 7, genre_ids: generos,
  poster_path: `/poster${id}.jpg`, backdrop_path: `/fundo${id}.jpg`, original_language: DAQUI.includes(id % 10_000_000) ? "pt" : /[\u3040-\u30ff]/.test(original) ? "ja" : "en",
  ...(lado === "movie" ? { title: nome, original_title: original, release_date: estreia } : { name: nome, original_name: original, first_air_date: estreia }),
});
const provedor = (id) => ({ provider_id: id, provider_name: PROVEDORES[id], logo_path: `/logo${id}.jpg`, display_priority: id % 50, display_priorities: { BR: id % 50 } });
const onde = ([id, lado, , , , , , , assinatura, aluguel]) => ({
  results: SEM_O_BRASIL[id] && !assinatura.length ? Object.fromEntries(Array.from({ length: SEM_O_BRASIL[id][1] }, (_, i) => [`P${i}`, {}])) : { BR: { link: `https://www.themoviedb.org/${lado}/${id}/watch?locale=BR`, ...(assinatura.length && { flatrate: assinatura.map(provedor) }), ...(aluguel.length && { rent: aluguel.map(provedor), buy: aluguel.map(provedor) }) } },
});

const semAcento = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
/** Como o de verdade, acha pelo começo de cada palavra, e diz os trabalhos mais conhecidos de cada pessoa. */
const genteComONome = (nome) => GENTE.filter(([, dela]) => semAcento(nome).split(" ").every((palavra) => semAcento(dela).split(" ").some((d) => d.startsWith(palavra))))
  .map(([id, name, known_for_department, popularity, elenco, equipe]) => ({
    id, name, known_for_department, popularity, profile_path: `/rosto${id}.jpg`,
    known_for: [...elenco, ...equipe].slice(0, 3).map(([media_type, obra]) => ({ media_type, ...resumo(ACERVO.find((t) => t[1] === media_type && t[0] === obra), 0) })),
  }));

const parecidosCom = (t) => TITULOS.filter((x) => x[1] === t[1] && x[0] !== t[0]).slice(0, 8).map((x, i) => ({ ...resumo(x, i), media_type: x[1] }));

/** Enche o catálogo com títulos repetidos de números novos, para ter mais de uma página. */
const ACERVO = Array.from({ length: 7 }, (_, volta) => TITULOS.map((t) => (volta ? [t[0] + volta * 10_000_000, t[1], `${t[2]} ${volta + 1}`, `${t[3]} ${volta + 1}`, ...t.slice(4)] : t))).flat();
// Esta fez todos os filmes dele, 84: mais do que cabe numa pergunta só.
GENTE.push([105, "Zelda Incansável", "Acting", 3, ACERVO.filter((t) => t[1] === "movie").map(([id, lado]) => [lado, id, "Passante"]), []]);

export function responderTmdb(url, { mudar = {} } = {}) {
  const caminho = url.pathname.replace(/^\/tmdb\//, "");
  const p = url.searchParams;
  if (p.get("api_key") !== "chave-de-mentira-para-o-teste") return [401, { status_code: 7 }];
  const comoEsta = (t) => (t && mudar[t[0]] ? Object.assign([...t], mudar[t[0]]) : t);
  const achar = (lado, id) => comoEsta([...ACERVO, ...SO_NA_BUSCA].find((x) => x[1] === lado && x[0] === Number(id)));
  const comONome = () => [...TITULOS, ...SO_NA_BUSCA].filter((t) => semAcento(`${t[2]} ${t[3]}`).includes(semAcento(p.get("query"))));
  let casa;
  if (caminho === "configuration") return [200, { images: {} }];
  if ((casa = caminho.match(/^search\/(movie|tv)$/))) return [200, { page: 1, total_pages: 1, results: comONome().filter((t) => t[1] === casa[1]).map(resumo) }];
  if (caminho === "search/person") return [200, { page: 1, total_pages: 1, results: genteComONome(p.get("query")) }];
  if (caminho === "search/multi") {
    const gente = genteComONome(p.get("query")).map((quem) => ({ ...quem, media_type: "person" }));
    const titulos = comONome().map((t, i) => ({ ...resumo(t, i), media_type: t[1] }));
    // Na frente de quem tem aquilo no nome, só o título que se chama mesmo assim.
    const iguais = gente.length ? titulos.filter((t) => semAcento(t.title || t.name) === semAcento(p.get("query"))) : [];
    const achados = [...iguais, ...(gente.length ? gente : [{ id: 1, media_type: "person", name: "Uma pessoa" }]), ...titulos.filter((t) => !iguais.includes(t))];
    const pagina = Number(p.get("page") || 1);
    // Páginas curtas, para haver uma segunda sem precisar de muitos títulos.
    return [200, { page: pagina, total_pages: Math.ceil(achados.length / 5), results: achados.slice((pagina - 1) * 5, pagina * 5) }];
  }
  if (/^watch\/providers\/(movie|tv)$/.test(caminho)) return [200, { results: Object.keys(PROVEDORES).map((id) => provedor(Number(id))) }];
  if ((casa = caminho.match(/^discover\/(movie|tv)$/))) {
    // A vírgula pede todos, e a barra, qualquer um deles.
    const serve = (pedido, tem) => pedido.split(",").every((um) => um.split("|").some((n) => tem.includes(Number(n))));
    const algum = (nome, tem) => !p.get(nome) || serve(p.get(nome), tem);
    const entre = (nome, valor) => valor >= (p.get(`${nome}.gte`) || valor) && valor <= (p.get(`${nome}.lte`) || valor);
    // Como o de verdade: o streaming, em que o título pode estar só para alugar, é um filtro, e ter assinatura em algum lugar, outro.
    const todos = ACERVO.map(comoEsta).filter((t) => t[1] === casa[1] && algum("with_watch_providers", [...t[8], ...t[9]]) && (!p.get("with_watch_monetization_types") || t[8].length) && algum("with_genres", t[5])
      && !(p.get("without_watch_providers") && serve(p.get("without_watch_providers"), [...t[8], ...t[9]])) && [null, resumo(t, 0).original_language].includes(p.get("with_original_language"))
      && algum("with_keywords", (PALAVRAS[t[0] % 10_000_000] || []).map((k) => k.id))
      && entre(casa[1] === "movie" ? "primary_release_date" : "first_air_date", t[4])
      && t[7] >= Number(p.get("vote_average.gte") || 0)
      && (!p.get("with_runtime.lte") || (casa[1] === "movie" ? t[6] : 50) <= Number(p.get("with_runtime.lte"))));
    if (p.get("sort_by") === "vote_average.desc") todos.sort((a, b) => b[7] - a[7]);
    if (p.get("sort_by") === "popularity.asc") todos.reverse();
    const pagina = Number(p.get("page") || 1);
    if (pagina > 500) return [400, { status_code: 22 }];
    return [200, { page: pagina, total_pages: Math.ceil(todos.length / 20), total_results: todos.length, results: todos.slice((pagina - 1) * 20, pagina * 20).map(resumo) }];
  }
  if ((casa = caminho.match(/^(movie|tv)\/(\d+)\/watch\/providers$/))) {
    const t = achar(casa[1], casa[2]);
    return t ? [200, onde(t)] : [404, {}];
  }
  if ((casa = caminho.match(/^(movie|tv)\/(\d+)\/recommendations$/))) {
    const t = achar(casa[1], casa[2]);
    return t ? [200, { results: parecidosCom(t) }] : [404, {}];
  }
  if ((casa = caminho.match(/^person\/(\d+)$/))) {
    const dela = GENTE.find(([id]) => id === Number(casa[1]));
    if (!dela) return [404, {}];
    const [id, name, known_for_department, popularity, elenco, equipe] = dela;
    const credito = ([media_type, obra, , episode_count]) => ({ ...resumo(comoEsta(ACERVO.find((t) => t[1] === media_type && t[0] === obra)), 0), media_type, ...(episode_count && { episode_count }) });
    return [200, { id, name, known_for_department, popularity, profile_path: `/rosto${id}.jpg`, combined_credits: {
      cast: elenco.map((c, order) => ({ ...credito(c), character: c[2], ...(c[0] === "movie" && { order }) })),
      crew: equipe.map((c) => ({ ...credito(c), job: c[2], department: { Director: "Directing", Writer: "Writing", Producer: "Production" }[c[2]] })),
    } }];
  }
  if ((casa = caminho.match(/^collection\/(\d+)$/))) {
    const partes = COLECOES[casa[1]];
    return partes ? [200, { parts: [POR_VIR, ...partes.map((id) => resumo(achar("movie", id), 0))] }] : [404, {}];
  }
  if ((casa = caminho.match(/^tv\/(\d+)\/season\/(\d+)$/))) {
    const t = achar("tv", casa[1]);
    const temporada = Number(casa[2]);
    const serie = t && episodiosDaSerie(t);
    if (!serie?.porTemporada[temporada - 1]) return [404, {}];
    return [200, { season_number: temporada, episodes: Array.from({ length: serie.porTemporada[temporada - 1] }, (_, i) => {
      const numero = serie.numero(temporada, i + 1);
      const porSair = temporada === serie.ultimo[0] && numero > serie.ultimo[1];
      return { season_number: temporada, episode_number: numero, name: NOMES_DOS_EPISODIOS[i] || `Episódio ${numero}`, runtime: t.minutos ?? 52, air_date: porSair ? (numero === serie.ultimo[1] + 1 ? serie.proximo : null) : serie.estreia };
    }) }];
  }
  if ((casa = caminho.match(/^(movie|tv)\/(\d+)$/))) {
    const t = achar(casa[1], casa[2]);
    if (!t) return [404, {}];
    const filme = casa[1] === "movie";
    const { genre_ids: generos, ...base } = resumo(t, 0);
    const colecao = Object.keys(COLECOES).find((id) => filme && COLECOES[id].includes(t[0]));
    const serie = !filme && episodiosDaSerie(t);
    return [200, {
      ...base,
      overview: p.get("language") !== "pt-BR" ? SINOPSE_EM_INGLES : t.sinopse ?? base.overview,
      ...(p.get("language") !== "pt-BR" && t.emIngles && { [filme ? "title" : "name"]: t.emIngles }),
      genres: generos.map((id) => ({ id })),
      ...(filme && { belongs_to_collection: colecao ? { id: Number(colecao) } : null }),
      ...(filme ? { runtime: p.get("language") === "pt-BR" ? t.noBrasil ?? t[6] : t[6], release_dates: { results: [{ iso_3166_1: "BR", release_dates: [{ certification: "" }, { certification: t[10] }] }, ...(ANOTADOS[t[0]] || [])] } }
        : { networks: SEM_O_BRASIL[t[0]]?.slice(0, 1) || [EMISSORAS[t[0] % 10_000_000]].filter(Boolean).map(([id, name]) => ({ id, name })), number_of_seasons: t[6], number_of_episodes: t[6] * 9, episode_run_time: [], "season/1/episode/2": { runtime: t.minutos ?? 52 }, keywords: { results: PALAVRAS[t[0]] || [] }, status: serie.terminou ? "Ended" : "Returning Series",
          last_episode_to_air: serie.naFicha[0], next_episode_to_air: serie.naFicha[1],
          seasons: [{ season_number: 0, episode_count: 5 }, ...serie.porTemporada.map((quantos, i) => ({ season_number: i + 1, episode_count: quantos }))], content_ratings: { results: [{ iso_3166_1: "BR", rating: t[10] }] }, created_by: [{ name: PESSOAS[0] }] }),
      credits: { crew: [{ job: "Director", name: PESSOAS[0] }], cast: PESSOAS.slice(1).map((name) => ({ name })) },
      videos: { results: t.semTrailer ? [] : [{ site: "YouTube", type: "Trailer", key: "n9xhJrPXop4", iso_639_1: "en", official: true }, { site: "YouTube", type: "Trailer", key: "8g18jFHCLXk", iso_639_1: "pt" }] },
      "watch/providers": onde(t),
      recommendations: { results: parecidosCom(t) },
      external_ids: { imdb_id: "tt0000001", wikidata_id: `Q${t[0]}` },
    }];
  }
  return [404, {}];
}
