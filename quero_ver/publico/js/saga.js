/**
 * A saga de um título: as séries e os filmes da mesma história, na ordem em que estrearam. O TMDB só junta filmes, em coleções;
 * quem junta as séries com eles é o nome. Nos animes, o original começa sempre igual: ナルト, ナルト 疾風伝, 劇場版 NARUTO.
 * A primeira série com esse começo é a raiz da saga, e o app acha tudo sozinho. O que o nome não conta (a mesma história de
 * novo, a continuação que muda de nome) está na tabela, com os números do TMDB.
 */

import { hoje } from "./base.js";

const ANIMACAO = 16;
/** Com menos minutos que isto, não é um filme: é o curta que passou junto de outro. */
const MENOR_FILME = 40;
/** O especial que quase ninguém viu não entra na ordem: ele precisa desta parte dos votos da raiz, e nunca de menos que o mínimo. */
const PARTE_DOS_VOTOS = 0.02;
const MENOS_VOTOS = 10;
/** Quantos começos do nome são perguntados e quantas páginas de cada pergunta são lidas. */
const COMECOS = 6;
const PAGINAS = 4;
const UM_DIA = 24 * 60 * 60 * 1000;
/** Com mais dias que isto entre dois episódios, a série parou e voltou: o que saiu antes é uma parte inteira dela. */
const PARADA = 28;
/** Por quantos dias um filme é a pré-estreia da série, com os primeiros episódios dela. */
const PRE_ESTREIA = 60;
/** O que só junta episódios que a pessoa já viu, pelas palavras-chave do TMDB: "edited from tv series" e "compilation". */
const RESUMOS = [194008, 12197];

/**
 * O que o nome não conta:
 * - `raiz`: é da saga desta série, com outro nome;
 * - `recomeca`: conta a história de novo, desde o começo: não pede os de antes, e os que vêm depois seguem dele;
 * - `lugarDe`: refaz outro e, na ordem, fica no lugar dele;
 * - `solto`: ninguém precisa dele para entender os outros. Com `sozinho`, nem ele precisa dos outros.
 */
const A_PARTE = {
  "serie-70881": { raiz: 46260 }, // Boruto, que segue o Naruto.
  "serie-80020": { raiz: 12609, solto: true }, // Super Dragon Ball Heroes, feito para um jogo.
  "serie-61709": { lugarDe: "serie-12971", solto: true }, // Dragon Ball Z Kai.
  "serie-312359": { lugarDe: "serie-62715", solto: true }, // Dragon Ball Super: Beerus.
  "serie-31911": { recomeca: true }, // Fullmetal Alchemist: Brotherhood.
  "serie-61339": { recomeca: true }, // Sailor Moon Crystal.
  "filme-436931": { recomeca: true }, // Pokémon: Eu Escolho Você!
  "filme-571891": { sozinho: true }, // Pokémon: Mewtwo Contra-Ataca, Evolução.
  "serie-61295": { sozinho: true }, // Pokémon Origins.
  "serie-286791": { recomeca: true }, // Digimon Beatbreak.
  "filme-872976": { lugarDe: "filme-571265" }, // Digimon Adventure 02: O Início, que segue o Kizuna, e não a série de 2020.
};

/** De que escrita é a letra: no japonês, sem espaços, é a troca de uma para outra que separa as palavras. */
function escrita(letra = "") {
  if (/\p{Script=Han}/u.test(letra)) return "kanji";
  if (/[\p{Script=Katakana}ー]/u.test(letra)) return "katakana";
  if (/\p{Script=Hiragana}/u.test(letra)) return "hiragana";
  return /[\p{L}\p{N}]/u.test(letra) ? "latina" : "";
}

/**
 * Um nome sem o que muda de um cartaz para outro: só as letras, sem espaços, sinais nem "o filme", e onde cada palavra acaba.
 * 遊☆戯☆王 e 遊戯王 são o mesmo nome.
 */
function limpo(nome) {
  const inteiro = (nome || "").normalize("NFKC").toLowerCase().replace(/劇場版|映画|the movie|o filme/g, " ");
  const fins = new Set();
  let letras = "";
  for (const letra of inteiro) {
    if (escrita(letra)) {
      if (letras && escrita(letra) !== escrita(letras.at(-1))) fins.add(letras.length);
      letras += letra;
    } else fins.add(letras.length);
  }
  return { letras, fins: fins.add(0).add(letras.length) };
}

/** Se `nome` tem `outro` dentro, sem partir uma palavra no meio; com `noComeco`, só vale no começo. */
function tem(nome, outro, noComeco = false) {
  if (!outro.letras) return false;
  for (let i = nome.letras.indexOf(outro.letras); i >= 0; i = noComeco ? -1 : nome.letras.indexOf(outro.letras, i + 1))
    if ((!noComeco || i === 0) && nome.fins.has(i) && nome.fins.has(i + outro.letras.length)) return true;
  return false;
}

/** Os dois nomes de um item do TMDB, limpos: o original e o do Brasil. */
const nomesDe = (item) => ({ original: limpo(item.original_name || item.original_title), daqui: limpo(item.name || item.title) });
const estreiaDe = (item) => item.first_air_date || item.release_date || "";
const ehAnime = (item) => item.original_language === "ja" && (item.genre_ids || (item.genres || []).map((g) => g.id)).includes(ANIMACAO);
const depoisDe = (dia, dias) => hoje(new Date(Date.parse(`${dia}T12:00`) + dias * UM_DIA));
const soJunta = (item) => (item.keywords?.keywords || item.keywords?.results || []).some((k) => RESUMOS.includes(k.id));

/**
 * Se um título é da saga desta raiz. Vale o que começa igual nos dois nomes; num só, precisa de mais uma prova, porque "Monster" é
 * também o começo de Monster Musume, e 亜人, o de outra série.
 */
function daSagaDe(raiz, item) {
  const [r, t] = [nomesDe(raiz), nomesDe(item)];
  const [original, daqui] = [tem(t.original, r.original, true), tem(t.daqui, r.daqui, true)];
  if (original && daqui) return true;
  if (original) return r.original.letras.length >= (/^\p{Script=Han}+$/u.test(r.original.letras) ? 3 : 4) || tem(t.daqui, r.daqui);
  return daqui && (t.original.letras.includes(r.original.letras) || t.original.letras.includes(r.daqui.letras));
}

/** Os começos de um nome que podem ser o da raiz: primeiro os que acabam num espaço ou num sinal, do menor para o maior. */
function comecosDe(nome) {
  const inteiro = (nome || "").normalize("NFKC").replace(/^(劇場版|映画)\s*/, "").trim();
  const [fortes, fracos] = [[], []];
  for (let i = 1; i < inteiro.length; i++) {
    const [antes, depois] = [escrita(inteiro[i - 1]), escrita(inteiro[i])];
    if (antes && antes !== depois) (depois ? fracos : fortes).push(inteiro.slice(0, i));
  }
  const unicos = new Map();
  for (const comeco of [...fortes, inteiro, ...fracos]) {
    const { letras } = limpo(comeco);
    // Uma letra só, ou um "Os", não é o nome de nada.
    if (letras.length > (/^[a-z]+$/.test(letras) ? 2 : 1) && !unicos.has(letras)) unicos.set(letras, comeco);
  }
  return [...unicos.values()].slice(0, COMECOS);
}

const emDias = (dia) => Date.parse(`${dia}T12:00`) / UM_DIA;

/** As temporadas de uma série, na ordem: [{temporada, episodios, dia}]. A que o TMDB não data fica entre as vizinhas, pela conta dos episódios. */
function temporadasDe({ seasons, first_air_date: estreia }) {
  let antes = 0;
  const todas = (seasons || []).filter((s) => s.season_number > 0 && s.episode_count).sort((a, b) => a.season_number - b.season_number).map((s, i) => {
    const uma = { temporada: s.season_number, episodios: s.episode_count, antes, dia: s.air_date || (i ? null : estreia) };
    antes += s.episode_count;
    return uma;
  });
  todas.forEach((s, i) => {
    if (s.dia) return;
    const [de, ate] = [todas[i - 1], todas.slice(i).find((outra) => outra.dia)];
    const passo = ate ? (emDias(ate.dia) - emDias(de.dia)) / (ate.antes - de.antes) : 7;
    s.dia = depoisDe(de.dia, (s.antes - de.antes) * passo);
  });
  return todas;
}

/** Quem acha a saga de um título. `pedir(caminho, params, sinal)` pergunta ao TMDB, e `resumir(item, tipo)` é o item no formato do app. */
export function criarSagas({ pedir, resumir, lingua }) {
  /** As sagas já montadas nesta abertura do app, pela raiz: na lista, os títulos da mesma saga perguntam todos por ela. */
  const montadas = new Map();
  const idDe = ({ item, tipo }) => `${tipo}-${item.id}`;
  const sobre = (outro) => A_PARTE[idDe(outro)] || {};
  const ficha = (lado, sinal) => (item) => pedir(`${lado}/${item.id}`, { language: lingua, append_to_response: "keywords" }, sinal).then((inteira) => ({ ...item, ...inteira }), () => item);
  const porId = (itens) => [...new Map(itens.map((i) => [i.id, i])).values()];

  async function procurar(lado, texto, sinal, paginas = 1) {
    const pagina = (page) => pedir(`search/${lado}`, { query: texto, language: lingua, include_adult: false, page }, sinal);
    const primeira = await pagina(1);
    const resto = Array.from({ length: Math.min(paginas, primeira.total_pages || 1) - 1 }, (_, i) => pagina(i + 2));
    return [primeira, ...(await Promise.all(resto))].flatMap((r) => r.results || []);
  }

  const colecao = (id, sinal) => pedir(`collection/${id}`, { language: lingua }, sinal).then((c) => (c.parts || []).filter(ehAnime), () => []);

  /** A primeira série da saga: a de nome mais curto entre as que começam o nome deste título. Null, ele não é de saga nenhuma. */
  async function raizPeloNome(item, tipo, sinal) {
    const comecos = new Set([item.original_name || item.original_title, item.name || item.title].flatMap(comecosDe));
    const achadas = porId((await Promise.all([...comecos].map((comeco) => procurar("tv", comeco, sinal)))).flat());
    const tamanho = (serie) => Math.min(...Object.values(nomesDe(serie)).map(({ letras }) => letras.length || Infinity));
    const servem = achadas.filter((serie) => ehAnime(serie) && serie.first_air_date
      && ((tipo === "serie" && serie.id === item.id) || (serie.vote_count >= MENOS_VOTOS && serie.first_air_date <= estreiaDe(item) && daSagaDe(serie, item))));
    return servem.sort((a, b) => tamanho(a) - tamanho(b) || a.first_air_date.localeCompare(b.first_air_date))[0] || null;
  }

  /** A raiz pelo nome ou, no filme que não tem o nome da saga, pelo de outro da mesma coleção. */
  async function acharRaiz(item, tipo, sinal) {
    const { raiz } = sobre({ item, tipo });
    if (raiz) return ficha("tv", sinal)({ id: raiz });
    const achada = await raizPeloNome(item, tipo, sinal);
    if (achada || tipo === "serie" || !item.belongs_to_collection) return achada;
    const partes = (await colecao(item.belongs_to_collection.id, sinal)).filter((p) => p.id !== item.id && estreiaDe(p)).sort((a, b) => estreiaDe(a).localeCompare(estreiaDe(b)));
    return partes.length ? raizPeloNome(partes[0], "filme", sinal) : null;
  }

  /** Todos os títulos da saga, do primeiro ao último, cada um com a ficha dele no TMDB: [{item, tipo}, ...]. */
  async function montar(raiz, sinal) {
    const minimo = Math.max(MENOS_VOTOS, raiz.vote_count * PARTE_DOS_VOTOS);
    const conta = (item) => ehAnime(item) && estreiaDe(item) && item.vote_count >= minimo;
    const ehFilme = (item) => conta(item) && !(estreiaDe(item) < raiz.first_air_date && depoisDe(estreiaDe(item), PRE_ESTREIA) >= raiz.first_air_date);
    const nomes = [...new Map([raiz.original_name, raiz.name].map((nome) => [limpo(nome).letras, nome])).values()];
    const dosNomes = async (lado) => porId((await Promise.all(nomes.map((nome) => procurar(lado, nome, sinal, PAGINAS)))).flat()).filter((item) => daSagaDe(raiz, item));
    const deOutroNome = Object.entries(A_PARTE).filter(([, { raiz: de }]) => de === raiz.id).map(([id]) => ({ id: Number(id.split("-")[1]) }));
    const [series, filmes] = await Promise.all([
      dosNomes("tv").then((achadas) => Promise.all([...achadas.filter((s) => conta(s) && s.id !== raiz.id), raiz, ...deOutroNome].map(ficha("tv", sinal)))),
      dosNomes("movie").then((achados) => Promise.all(achados.filter(ehFilme).map(ficha("movie", sinal)))),
    ]);
    // A coleção do TMDB traz o filme da saga que não tem o nome dela.
    const colecoes = [...new Set(filmes.map((f) => f.belongs_to_collection?.id).filter(Boolean))];
    const partes = porId((await Promise.all(colecoes.map((id) => colecao(id, sinal)))).flat()).filter((p) => ehFilme(p) && !filmes.some((f) => f.id === p.id));
    const inteiros = [...filmes, ...(await Promise.all(partes.map(ficha("movie", sinal))))].filter((f) => !(f.runtime < MENOR_FILME));
    return [...series.map((item) => ({ item, tipo: "serie" })), ...inteiros.map((item) => ({ item, tipo: "filme" }))]
      .filter(({ item }) => estreiaDe(item) && (!soJunta(item) || item.id === raiz.id))
      .sort((a, b) => estreiaDe(a.item).localeCompare(estreiaDe(b.item)));
  }

  /** Até que episódio de uma série é preciso ter visto antes de `dia`: null, a série inteira; o primeiro, só ter começado. */
  async function ateOnde(serie, dia, sinal) {
    if (["Ended", "Canceled"].includes(serie.status) && serie.last_air_date < dia) return null;
    const temporadas = temporadasDe(serie);
    if (!temporadas.length) return null;
    const i = Math.max(0, temporadas.findLastIndex((s) => s.dia < dia));
    const { temporada, episodios, dia: comeco } = temporadas[i];
    const antes = i ? { temporada: temporadas[i - 1].temporada, episodio: temporadas[i - 1].episodios } : { temporada, episodio: 1 };
    const { episodes = [] } = await pedir(`tv/${serie.id}/season/${temporada}`, { language: lingua }, sinal).catch(() => ({}));
    const dias = episodes.map((e) => e.air_date);
    // Sem as datas, a conta é a de um episódio por semana.
    if (!dias.length || dias.includes(null)) return depoisDe(comeco, episodios * 7) <= dia ? { temporada, episodio: episodios } : antes;
    for (let saiu = dias.filter((d) => d < dia).length; saiu > 0; saiu--)
      if (saiu === dias.length || emDias(dias[saiu]) - emDias(dias[saiu - 1]) > PARADA) return { temporada, episodio: saiu };
    return antes;
  }

  function daRaiz(raiz, sinal) {
    if (!montadas.has(raiz.id)) montadas.set(raiz.id, montar(raiz, sinal).catch((erro) => (montadas.delete(raiz.id), Promise.reject(erro))));
    return montadas.get(raiz.id);
  }

  /** Se este conta a história de novo: tem o nome de uma série mais antiga da saga, ou está na tabela. */
  const recomeca = (este, saga) => sobre(este).recomeca || (este.tipo === "serie" && saga.some((outro) => {
    if (outro.tipo !== "serie" || estreiaDe(outro.item) >= estreiaDe(este.item)) return false;
    const [a, b] = [nomesDe(este.item), nomesDe(outro.item)];
    return a.original.letras === b.original.letras || a.daqui.letras === b.daqui.letras;
  }));

  /**
   * O que ver antes e depois deste título (`item`, a resposta do TMDB): {antes, depois}, na ordem da estreia. A série que ainda
   * estava no ar quando ele estreou vem com `ate`, o episódio que basta ter visto. Null, ele não é de uma saga.
   */
  return async function sagaDe(item, tipo, sinal) {
    const este = { item, tipo };
    if (!ehAnime(item) || !estreiaDe(item)) return null;
    const raiz = await acharRaiz(item, tipo, sinal);
    if (!raiz) return null;
    const saga = await daRaiz(raiz, sinal);
    const outros = saga.filter((outro) => idDe(outro) !== idDe(este));
    const todos = [...outros, este];
    // O que refaz outro fica no lugar dele na ordem.
    const dia = estreiaDe((todos.find((outro) => idDe(outro) === sobre(este).lugarDe) || este).item);
    const inicios = todos.filter((outro) => recomeca(outro, todos)).map((outro) => estreiaDe(outro.item)).sort();
    const de = inicios.findLast((inicio) => inicio <= dia) || "";
    const ate = inicios.find((inicio) => inicio > dia) || "9999";
    const resumo = (outro, mais) => {
      const { id, tmdb, titulo, ano, poster } = resumir(outro.item, outro.tipo);
      return { id, tmdb, tipo: outro.tipo, titulo, ano, poster, ...mais };
    };
    const pedido = (outro) => !sobre(outro).solto && !sobre(outro).sozinho && !sobre(este).sozinho;
    const entre = (quais, a, b) => quais.filter((outro) => estreiaDe(outro.item) >= a && estreiaDe(outro.item) < b);
    return {
      antes: await Promise.all(entre(outros.filter(pedido), de, dia).filter((outro) => estreiaDe(outro.item) <= hoje())
        .map(async (outro) => resumo(outro, outro.tipo === "serie" ? { ate: await ateOnde(outro.item, dia, sinal) } : {}))),
      depois: sobre(este).sozinho ? [] : entre(outros, dia, ate).map((outro) => resumo(outro)),
    };
  };
}
