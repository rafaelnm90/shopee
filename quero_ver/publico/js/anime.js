/**
 * A saga de um anime: as séries e os filmes da mesma história, na ordem em que estrearam. O TMDB só junta filmes, em coleções; quem junta
 * as séries com eles é o nome, que no original começa sempre igual: ナルト, ナルト 疾風伝, 劇場版 NARUTO. A primeira série com esse começo
 * é a raiz da saga, e o app acha tudo sozinho. O que o nome não conta (a mesma história de novo, a continuação que muda de nome) está
 * nas tabelas, com os números do TMDB.
 */

import { comoTitulo, depoisDe, ehAnime, ehCurta, estreiaDe, nomesDoItem, pelaEstreia, semRepetir, soJunta } from "./item_tmdb.js";

const PARTE_DOS_VOTOS = 0.02;
const MENOS_VOTOS = 10;
/** O especial que quase ninguém viu não entra na ordem: ele precisa desta parte dos votos da raiz, e nunca de menos que o mínimo. */
export const bemVisto = (raiz) => ({ item }) => item.vote_count >= Math.max(MENOS_VOTOS, raiz.item.vote_count * PARTE_DOS_VOTOS);
/** Quantos começos do nome são perguntados e quantas páginas de cada pergunta são lidas. */
const COMECOS = 6;
const PAGINAS = 4;
/** Por quantos dias um filme é a pré-estreia da série, com os primeiros episódios dela. */
const PRE_ESTREIA = 60;

/* O que o nome não conta. */

const ids = (linhas) => new Set(linhas.match(/(serie|filme)-\d+/g));

/** Contam a história de novo, desde o começo: não pedem o que veio antes, e o que vem depois segue deles. */
const RECOMECAM = ids(`
  serie-31911 Fullmetal Alchemist: Brotherhood, serie-61339 Sailor Moon Crystal, serie-61752 Hellsing Ultimate, serie-902 Yu-Gi-Oh!,
  filme-436931 Pokémon: Eu Escolho Você!, serie-204266 Trigun Stampede, serie-61415 Fate/stay night: Unlimited Blade Works,
  filme-62181 Devilman de 1987, serie-75208 Devilman Crybaby, filme-467169 Eureka Seven Hi-Evolution, serie-295357 Hokuto no Ken de 2026,
  filme-271709 New Initial D, filme-118410 Yamato 2199, serie-74018 Legend of the Galactic Heroes: Die Neue These,
  serie-229676 Spice and Wolf de 2024, serie-74097 Kino's Journey de 2017, serie-78484 Super Onze: Ares, filme-15227 Galaxy Express 999`);

/** Têm o nome da saga, mas a história é outra: nem eles pedem os outros, nem os outros os pedem. */
export const A_PARTE = ids(`
  filme-287590 Cavaleiros do Zodíaco: A Lenda do Santuário, filme-571891 Pokémon: Mewtwo Contra-Ataca, Evolução, serie-61295 Pokémon Origins,
  serie-207567 Pokémon: As Crônicas de Arceus, serie-286791 Digimon Beatbreak, serie-12536 Yu-Gi-Oh! GX, serie-20695 Yu-Gi-Oh! 5D's,
  serie-45854 Yu-Gi-Oh! Zexal, serie-67460 Yu-Gi-Oh! Arc-V, serie-71360 Yu-Gi-Oh! VRAINS, serie-100368 Yu-Gi-Oh! Sevens, serie-196257 Yu-Gi-Oh! Go Rush!!,
  serie-20111 Gundam SEED, serie-21732 Gundam 00, serie-45835 Gundam AGE, serie-64375 Gundam: Iron-Blooded Orphans,
  serie-196400 Gundam: The Witch from Mercury, serie-46512 Gundam 0080, serie-72677 Gundam 0083, serie-43887 Gundam: The 08th MS Team,
  serie-64809 Gundam Thunderbolt, serie-229906 Gundam: Requiem for Vengeance, filme-16308 Gundam F91, filme-396263 GANTZ:O,
  filme-192577 Capitão Harlock, serie-45610 Devilman Lady, filme-387470 JoJo: Phantom Blood, filme-1021679 Rosa de Versalhes,
  serie-101873 Cells at Work! Code Black, serie-43270 Blood-C, serie-211057 Berserk: Memorial Edition, serie-21733 Macross Plus`);

/** São opcionais, porque ninguém precisa deles para entender os outros: recontam uma parte, ou são uma história ao lado. */
const SOLTOS = ids(`
  serie-61709 Dragon Ball Z Kai, filme-39148 Dragon Ball: Em Busca do Poder, serie-312359 Dragon Ball Super: Beerus,
  serie-80020 Super Dragon Ball Heroes, serie-61389 The Lost Canvas, serie-78122 Saintia Shô, serie-13230 Pokémon Crônicas,
  filme-25278 One Piece: Saga de Alabasta, filme-44731 One Piece: Flor do Inverno, filme-72013 Yu-Gi-Oh! Vínculos Além do Tempo,
  serie-78204 Gun Gale Online, serie-138183 Kakegurui Twin, serie-118541 The Slime Diaries, serie-110837 Bungo Stray Dogs WAN!,
  filme-152042 o 1º filme de Madoka, filme-54270 O Renascimento do Evangelho, filme-46304 o filme de Unlimited Blade Works,
  filme-145675 e filme-210227 Rurouni Kenshin: New Kyoto Arc, filme-1530941 Gintama: Yoshiwara, filme-19877 o filme de Hokuto no Ken,
  serie-23436 Hokuto no Ken: Raoh, serie-67524 Gundam Unicorn RE:0096`);

/** As sagas em que cada título é uma história inteira, em qualquer ordem. */
const SEM_ORDEM = ids(`
  serie-57912, serie-57911 e serie-65733 Doraemon, serie-30623 Crayon Shin-chan, serie-31572 Lupin III, serie-30983 Detetive Conan`);

/** São da saga da série desse número, com outro nome. */
const RAIZ_DE = {
  "serie-70881": 46260, // Boruto, do Naruto.
  "serie-80020": 12609, // Super Dragon Ball Heroes.
  "serie-80623": 56425, "serie-129600": 56425, "serie-300054": 56425, // Baki, Baki Hanma e Baki-Dou, do Grappler.
  "serie-66053": 35935, // Berserk de 2016, do de 1997.
  "serie-90293": 1095, // Ghost in the Shell: SAC_2045.
  "serie-13674": 21731, // Zeta Gundam.
};

/** Na ordem, ficam no lugar deste outro, ou logo depois dele: refazem o que ele conta ou continuam dali. */
const NO_LUGAR_DE = {
  "serie-61709": "serie-12971", // Dragon Ball Z Kai.
  "serie-312359": "serie-62715", // Dragon Ball Super: Beerus.
  "filme-39148": "serie-12609", // Dragon Ball: Em Busca do Poder.
  "filme-19877": "serie-56387", // O filme de Hokuto no Ken.
  "serie-67524": "serie-45500", // Gundam Unicorn RE:0096.
  "filme-872976": "filme-571265", // Digimon Adventure 02: O Início, depois do Kizuna.
  "filme-366170": "serie-902", // Yu-Gi-Oh! O Lado Negro das Dimensões.
};

/** As versões feitas fora do anime que nem o nome nem os personagens ligam a ele, pelo número da primeira série da saga. */
export const DE_FORA = {
  10826: ["filme-16577"], // Astro Boy de 2009.
  12609: ["filme-14164"], // Dragonball Evolution.
  13916: ["filme-351460"], // Death Note de 2017.
  56387: ["filme-26300"], // O Guerreiro da Estrela Polar, do Hokuto no Ken.
  60572: ["filme-447404"], // Pokémon: Detetive Pikachu.
};

/* Os nomes. */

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
  const inteiro = nome.normalize("NFKC").toLowerCase().replace(/劇場版|映画|the movie|o filme/g, " ");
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
function nomesDe(item) {
  const [original, daqui] = nomesDoItem(item).map(limpo);
  return { original, daqui };
}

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
  const inteiro = nome.normalize("NFKC").replace(/^(劇場版|映画)\s*/, "").trim();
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

/* A saga. */

/** Os títulos na ordem, cada um com o `dia` do lugar dele: o da estreia ou o de quem ele refaz ou continua. */
function comLugar(titulos) {
  const dia = (t) => estreiaDe((titulos.find((outro) => outro.id === NO_LUGAR_DE[t.id]) || t).item);
  return titulos.map((t) => ({ ...t, dia: dia(t) })).sort((a, b) => a.dia.localeCompare(b.dia) || pelaEstreia(a, b));
}

/** Se este conta a história de novo: está na tabela, ou é uma série com o nome de outra mais antiga da saga. */
const recomeca = (este, saga) => RECOMECAM.has(este.id) || (este.tipo === "serie" && !RAIZ_DE[este.id] && saga.some((outro) => {
  if (outro.tipo !== "serie" || estreiaDe(outro.item) >= estreiaDe(este.item)) return false;
  const [a, b] = [nomesDe(este.item), nomesDe(outro.item)];
  return a.original.letras === b.original.letras || a.daqui.letras === b.daqui.letras;
}));

/**
 * Separa a saga em volta deste: o que vem antes e depois dele, até a história recomeçar, e o dia até o qual cada série precisa ter sido
 * vista. O que é de antes de ela recomeçar, ou de depois, vem como outra versão.
 */
function emVolta(saga, este) {
  const inicios = saga.filter((t) => recomeca(t, saga)).map((t) => t.dia).sort();
  const de = inicios.findLast((dia) => dia <= este.dia) || "";
  const ate = inicios.find((dia) => dia > este.dia) || "9999";
  const refaz = SOLTOS.has(este.id) ? NO_LUGAR_DE[este.id] : null;
  const continua = refaz ? null : NO_LUGAR_DE[este.id];
  const saiuAntes = (t) => estreiaDe(t.item) < estreiaDe(este.item);
  const outros = saga.filter((t) => t.id !== este.id).map((t) => {
    const outraVersao = t.dia < de || t.dia >= ate;
    return { ...t, outraVersao, opcional: outraVersao || SOLTOS.has(t.id) || soJunta(t) || t.id === refaz };
  });
  const vemAntes = (t) => t.dia < de || (saiuAntes(t) && (t.dia < este.dia || t.id === continua));
  return {
    antes: outros.filter(vemAntes),
    depois: outros.filter((t) => !vemAntes(t)),
    // Quem refaz outro pede só o que veio antes do outro; quem vem logo depois de um, tudo o que saiu até a estreia dele mesmo.
    ate: continua ? estreiaDe(este.item) : este.dia,
    deNovo: recomeca(este, saga),
  };
}

/** Quem acha a saga de um anime, com as perguntas ao TMDB do saga.js. */
export function criarAnimes({ procurar, colecao, ficha, umaVez }) {
  const serieDe = (numero, sinal) => ficha("keywords", sinal)(comoTitulo("serie")({ id: numero }));
  const animes = (titulos) => titulos.filter((t) => ehAnime(t.item) && estreiaDe(t.item));
  const buscar = (tipo, nome, sinal, paginas) => procurar(tipo, nome, sinal, paginas).then(animes);
  const daColecao = (id, sinal) => colecao(id, sinal).then(animes, () => []);

  /**
   * A primeira série da saga: das que começam o nome deste título, a de história à parte ou, sem ela, a de nome mais curto. Null,
   * ele não é de saga nenhuma.
   */
  async function raizPeloNome(t, sinal) {
    const comecos = new Set(nomesDoItem(t.item).flatMap(comecosDe));
    const achadas = semRepetir((await Promise.all([...comecos].map((comeco) => buscar("serie", comeco, sinal)))).flat());
    const tamanho = ({ item }) => Math.min(...Object.values(nomesDe(item)).map(({ letras }) => letras.length || Infinity));
    const servem = achadas
      .filter((s) => s.id === t.id || (s.item.vote_count >= MENOS_VOTOS && estreiaDe(s.item) <= estreiaDe(t.item) && daSagaDe(s.item, t.item)))
      .sort((a, b) => tamanho(a) - tamanho(b) || pelaEstreia(a, b));
    return servem.findLast((s) => A_PARTE.has(s.id)) || servem[0] || null;
  }

  /** A raiz pelo nome ou, no filme que não tem o nome da saga, pelo de outro da mesma coleção. */
  async function acharRaiz(t, sinal) {
    if (RAIZ_DE[t.id]) return serieDe(RAIZ_DE[t.id], sinal);
    if (t.tipo === "filme" && A_PARTE.has(t.id)) return null;
    let achada = await raizPeloNome(t, sinal);
    if (!achada && t.item.belongs_to_collection) {
      const outro = (await daColecao(t.item.belongs_to_collection.id, sinal)).filter(({ id }) => id !== t.id).sort(pelaEstreia)[0];
      achada = outro ? await raizPeloNome(outro, sinal) : null;
    }
    return RAIZ_DE[achada?.id] ? serieDe(RAIZ_DE[achada.id], sinal) : achada;
  }

  /** Todos os títulos da saga, do primeiro ao último, cada um com a ficha dele no TMDB e o `dia` do lugar dele na ordem. */
  async function montar(raiz, sinal) {
    const inteiro = ficha("keywords", sinal);
    const nomes = [...new Map(nomesDoItem(raiz.item).map((nome) => [limpo(nome).letras, nome])).values()];
    const [series, filmes] = await Promise.all(["serie", "filme"].map(async (tipo) =>
      semRepetir((await Promise.all(nomes.map((nome) => buscar(tipo, nome, sinal, PAGINAS)))).flat())));
    const deOutraHistoria = series.filter((s) => A_PARTE.has(s.id) && s.id !== raiz.id);
    const conta = (t) => t.id !== raiz.id && bemVisto(raiz)(t) && !A_PARTE.has(t.id) && !deOutraHistoria.some((s) => daSagaDe(s.item, t.item));
    const ehFilme = (f) => conta(f) && !(estreiaDe(f.item) < estreiaDe(raiz.item) && depoisDe(estreiaDe(f.item), PRE_ESTREIA) >= estreiaDe(raiz.item));
    const comOutroNome = Object.keys(RAIZ_DE).filter((id) => `serie-${RAIZ_DE[id]}` === raiz.id).map((id) => serieDe(Number(id.split("-")[1]), sinal));
    const daRaiz = ({ item }) => daSagaDe(raiz.item, item);
    const [asSeries, osFilmes] = await Promise.all([
      Promise.all([inteiro(raiz), ...comOutroNome, ...series.filter((s) => conta(s) && daRaiz(s)).map(inteiro)]),
      Promise.all(filmes.filter((f) => ehFilme(f) && daRaiz(f)).map(inteiro)),
    ]);
    // A coleção do TMDB traz o filme da saga que não tem o nome dela.
    const colecoes = [...new Set(osFilmes.map((f) => f.item.belongs_to_collection?.id).filter(Boolean))];
    const partes = semRepetir((await Promise.all(colecoes.map((id) => daColecao(id, sinal)))).flat()).filter((p) => ehFilme(p) && !osFilmes.some((f) => f.id === p.id));
    return comLugar([...asSeries, ...osFilmes, ...(await Promise.all(partes.map(inteiro)))]
      .filter((t) => t && (t.id === raiz.id || (estreiaDe(t.item) && !ehCurta(t)))));
  }

  /**
   * O que vem antes e depois de um anime, até que dia vale o que vem antes, se ele conta a história de novo e a primeira série dela:
   * {antes, depois, ate, deNovo, raiz}. Com `soltos`, cada um da saga é uma história inteira. Null, ele não é de uma.
   */
  return async function sagaDoAnime(pedido, sinal) {
    const raiz = await acharRaiz(pedido, sinal);
    if (!raiz) return null;
    const daSaga = await umaVez(raiz.id, (sinal) => montar(raiz, sinal), sinal);
    const saga = daSaga.some((t) => t.id === pedido.id) ? daSaga : comLugar([...daSaga, pedido]);
    const volta = { ...emVolta(saga, saga.find((t) => t.id === pedido.id)), raiz };
    if (!SEM_ORDEM.has(raiz.id)) return volta;
    const [antes, depois] = [volta.antes, volta.depois].map((titulos) => titulos.map((t) => ({ ...t, opcional: true, outraVersao: false })));
    return { ...volta, antes, depois, deNovo: false, soltos: true };
  };
}
