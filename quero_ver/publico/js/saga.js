/**
 * A ordem de assistir de um título: os filmes, as séries e os desenhos da mesma história, na ordem em que estrearam, a que os guias
 * recomendam. Quem são eles sai do primeiro destes que souber responder:
 *  - a tabela das franquias (franquias.js), a única que conhece os de outro nome e os que são só um complemento;
 *  - no anime, o nome, que no original começa sempre igual (anime.js);
 *  - no resto, a coleção de filmes do TMDB e a busca pelo nome, com o elenco de prova: três atores nos mesmos papéis.
 */

import { criarAnimes } from "./anime.js";
import { LUGAR_CERTO, franquiaDe, precisaDe } from "./franquias.js";
import { comoTitulo, depoisDe, ehAnime, emDias, estreiaDe, generosDe, nomesDoItem, semRepetir, temporadasDe } from "./item_tmdb.js";

/** Quando esta conta mudou pela última vez: o que os celulares guardaram antes disto é conferido de novo. Mexeu nas tabelas, muda aqui. */
export const SAGAS_DESDE = Date.UTC(2026, 11, 27, 0, 40);

const PERGUNTAS_POR_VEZ = 10;
/** Quanto a ordem inteira pode demorar a chegar. */
const ESPERA_DA_SAGA = 60_000;
/** A vaga de quem faz falta aos outros e precisa deles, como nas franquias em que tudo é uma história só (franquias.js). */
const NA_HISTORIA = { livre: false, sozinho: false, grupos: [] };
/** Com mais dias que isto entre dois episódios, a série parou e voltou: o que saiu antes é uma parte inteira dela. */
const PARADA = 28;
const SEM_DATA = "9999";

/* A busca pelo nome. */

/** Quantos nomes são procurados, e de quantos dos achados o elenco é conferido. */
const NOMES = 3;
const ACHADOS = 6;
const MENOS_VOTOS = 10;
/** Quantos atores precisam ter o mesmo papel nos dois, e quantos de cada elenco são comparados. */
const MESMOS_PAPEIS = 3;
const DO_ELENCO = 40;
/** Quantos dias separam a obra montada como filme da mesma montada como série. */
const MESMA_OBRA = 400;
/** Documentário, reality, jornal e entrevista falam da história, mas não são ela. */
const FALAM_DELA = [99, 10764, 10763, 10767];

/** Um nome em palavras e sinais: "Bosch: Legacy" são "bosch", ":" e "legacy". */
const emPartes = (nome) => nome.normalize("NFKC").toLowerCase().match(/[\p{L}\p{N}]+|[^\p{L}\p{N}\s]+/gu) || [];
const ehPalavra = (parte) => /[\p{L}\p{N}]/u.test(parte);
const soAsLetras = (nome) => emPartes(nome).filter(ehPalavra).join("");

/** O nome sem o que cada continuação acrescenta, o que vem depois do sinal e o número do fim: "Bosch: Legacy" é de "Bosch". */
function raizDoNome(nome) {
  const raiz = nome.split(/\s*[:.–—]\s+|\s+-\s+/)[0].replace(/\s+(\d+|[IVX]+)$/, "").trim();
  return soAsLetras(raiz).length > 3 ? raiz : nome.trim();
}

/** Se o nome começa por esta raiz. A de uma palavra só pede um sinal ou um número em seguida: "Dark Matter" não é de "Dark". */
function continua(nome, raiz) {
  const [partes, palavras] = [emPartes(nome), emPartes(raiz).filter(ehPalavra)];
  let i = 0;
  for (const palavra of palavras) {
    while (i < partes.length && !ehPalavra(partes[i])) i++;
    if (partes[i++] !== palavra) return false;
  }
  return palavras.length > 1 || !/^\p{L}/u.test(partes[i] || "");
}

/** Quem faz que papel, dos primeiros do elenco: um Map do número do ator para os nomes dos personagens. */
const papeisDe = ({ item }) => new Map(((item.aggregate_credits || item.credits)?.cast || []).slice(0, DO_ELENCO).map((ator) => [
  ator.id,
  (ator.roles || [ator]).flatMap(({ character }) => (character || "").replace(/\([^)]*\)/g, "").split("/")).map(soAsLetras).filter((papel) => papel.length > 2),
]));

/** Se dois itens são a mesma obra, montada como filme e como série: o mesmo nome, com pouco tempo entre um e outro. */
const mesmaObra = (a, b) => soAsLetras(nomesDoItem(a)[0]) === soAsLetras(nomesDoItem(b)[0]) && Math.abs(emDias(estreiaDe(a)) - emDias(estreiaDe(b))) < MESMA_OBRA;

/** Se são a mesma história pelo elenco. Só o ator não basta: os mesmos dubladores fazem desenhos que não têm nada a ver um com o outro. */
function mesmosPapeis(a, b) {
  const daqui = papeisDe(a);
  const iguais = [...papeisDe(b)].filter(([ator, papeis]) => (daqui.get(ator) || []).some((um) => papeis.some((outro) => um.includes(outro) || outro.includes(um))));
  return iguais.length >= MESMOS_PAPEIS;
}

/** Quem acha a ordem de um título. `pedir(caminho, params, sinal)` pergunta ao TMDB, e `resumir(t)` diz de um dos outros o que as telas usam. */
export function criarSagas({ pedir, resumir, lingua }) {
  /** O que já foi montado nesta abertura do app: os títulos de uma saga, na lista, perguntam todos por ela. */
  const montadas = new Map();
  const naFila = [];
  let perguntando = 0;

  /** Pergunta ao TMDB, com poucas perguntas de cada vez: uma saga comprida faz dezenas delas, e ele recusa quem pergunta demais. */
  async function perguntar(caminho, params, sinal) {
    if (perguntando >= PERGUNTAS_POR_VEZ) await new Promise((vez) => naFila.push(vez));
    else perguntando++;
    try {
      return await pedir(caminho, { language: lingua, ...params }, sinal);
    } finally {
      if (naFila.length) naFila.shift()();
      else perguntando--;
    }
  }

  /** O que `montar(sinal)` acha, guardado pela `chave`. Serve a todos os que perguntam: quem desiste no meio não o leva embora. */
  function umaVez(chave, montar, sinal) {
    if (!montadas.has(chave)) montadas.set(chave, montar(AbortSignal.timeout(ESPERA_DA_SAGA)).catch((erro) => (montadas.delete(chave), Promise.reject(erro))));
    return new Promise((chegou, parou) => {
      const desistir = () => parou(sinal.reason);
      if (sinal?.aborted) return desistir();
      sinal?.addEventListener("abort", desistir, { once: true });
      montadas.get(chave).then(chegou, parou).finally(() => sinal?.removeEventListener("abort", desistir));
    });
  }

  /**
   * O título com a ficha dele no TMDB, com o onde assistir e o `mais` que vier junto ("keywords", "credits"). Sem a resposta, vale o que a
   * busca ou a coleção já disse; quem só tem o número e saiu do TMDB vira null.
   */
  const ficha = (mais, sinal) => (t) => perguntar(`${t.tipo === "serie" ? "tv" : "movie"}/${t.item.id}`, { append_to_response: [mais, "watch/providers"].filter(Boolean).join() }, sinal)
    .then((inteira) => ({ ...t, item: { ...t.item, ...inteira } }), (erro) => {
      if (estreiaDe(t.item)) return t;
      if (erro.motivo === "sumiu") return null;
      throw erro;
    });

  /** Os títulos que o TMDB acha com esse nome, das primeiras `paginas`. */
  async function procurar(tipo, nome, sinal, paginas = 1) {
    const pagina = (page) => perguntar(`search/${tipo === "serie" ? "tv" : "movie"}`, { query: nome, include_adult: false, page }, sinal);
    const primeira = await pagina(1);
    const resto = Array.from({ length: Math.min(paginas, primeira.total_pages || 1) - 1 }, (_, i) => pagina(i + 2));
    return [primeira, ...(await Promise.all(resto))].flatMap((r) => r.results || []).map(comoTitulo(tipo));
  }

  /** Os filmes de uma coleção. A que saiu do TMDB fica vazia, e não leva junto o resto da saga. */
  const colecao = (numero, sinal) => perguntar(`collection/${numero}`, {}, sinal)
    .then(({ parts = [] }) => parts.map(comoTitulo("filme")), (erro) => (erro.motivo === "sumiu" ? [] : Promise.reject(erro)));
  const daColecaoDe = ({ item }) => item.belongs_to_collection?.id;

  /** Na ordem da estreia, cada um com o `dia` dele. Quem não tem data ainda não tem lugar, a não ser no fim, se é o que a pessoa abriu. */
  const naOrdem = (titulos, aberto) => titulos
    .map((t) => ({ ...t, dia: LUGAR_CERTO[t.id] || estreiaDe(t.item) || (t.id === aberto ? SEM_DATA : "") }))
    .filter((t) => t.dia)
    .sort((a, b) => a.dia.localeCompare(b.dia));

  /* As franquias da tabela. */

  /** Os títulos de uma linha da tabela, com as coleções abertas, cada um com a ficha, as `vagas` dele nela e de que `versao` ele é. */
  async function daTabela({ citados, soltos }, sinal) {
    const abertos = await Promise.all(citados.map(async ({ id, vaga, versao }) => {
      const [tipo, numero] = id.split("-");
      const quais = tipo === "colecao" ? await colecao(numero, sinal) : [comoTitulo(tipo)({ id: Number(numero) })];
      return quais.map((t) => ({ ...t, vagas: [vaga], versao, soltos }));
    }));
    const titulos = new Map();
    for (const t of abertos.flat()) {
      const antes = titulos.get(t.id);
      titulos.set(t.id, { ...t, vagas: [...(antes?.vagas || []), ...t.vagas], versao: antes?.versao || t.versao });
    }
    return (await Promise.all([...titulos.values()].map(ficha("", sinal)))).filter(Boolean);
  }

  /* As que ninguém escreveu numa tabela. */

  /** Junta aos títulos os outros filmes das coleções deles. */
  async function comAsColecoes(titulos, sinal) {
    const quais = [...new Set(titulos.map(daColecaoDe).filter(Boolean))];
    return semRepetir([...(await Promise.all(quais.map((id) => colecao(id, sinal)))).flat(), ...titulos]);
  }

  /** Os filmes e as séries que continuam o nome destes, os mais vistos primeiro. O filme só procura séries: os outros filmes vêm pela coleção. */
  async function comONomeDe(titulos, sinal) {
    const nomes = new Map();
    for (const nome of titulos.flatMap((t) => nomesDoItem(t.item)).map(raizDoNome).filter((nome) => soAsLetras(nome).length > 3)) {
      const chave = soAsLetras(nome);
      nomes.set(chave, { nome, vezes: (nomes.get(chave)?.vezes || 0) + 1 });
    }
    const raizes = [...nomes.values()].sort((a, b) => b.vezes - a.vezes).slice(0, NOMES).map(({ nome }) => nome);
    const tipos = titulos.some((t) => t.tipo === "serie") ? ["serie", "filme"] : ["serie"];
    const achados = semRepetir((await Promise.all(raizes.flatMap((nome) => tipos.map((tipo) => procurar(tipo, nome, sinal))))).flat());
    return achados
      .filter(({ id, item }) => !titulos.some((t) => t.id === id) && estreiaDe(item) && item.vote_count >= MENOS_VOTOS
        && item.original_language === titulos[0].item.original_language && !generosDe(item).some((g) => FALAM_DELA.includes(g))
        && raizes.some((raiz) => nomesDoItem(item).some((nome) => continua(nome, raiz))))
      .sort((a, b) => b.item.vote_count - a.item.vote_count)
      .filter(({ item }, i, todos) => ![...titulos, ...todos.slice(0, i)].some((t) => estreiaDe(t.item) && mesmaObra(t.item, item)))
      .slice(0, ACHADOS);
  }

  /** Os da mesma história pelo nome e pelo elenco, com as coleções de todos. Quando um deles é de uma franquia da tabela, vale a linha dela. */
  async function peloNome(pedido, sinal) {
    const comElenco = (t) => ficha(t.tipo === "serie" ? "aggregate_credits" : "credits", sinal)(t);
    const daqui = await comAsColecoes([pedido], sinal);
    const achados = await comONomeDe(daqui, sinal);
    if (daqui.length + achados.length < 2) return [];
    const [estes, outros] = await Promise.all([daqui, achados].map((titulos) => Promise.all(titulos.map(comElenco))));
    // A prova passa de um para outro: a segunda série pode só ter o elenco do filme que ligou as duas.
    const provados = [];
    for (let elo = estes; elo.length; provados.push(...elo)) elo = outros.filter((outro) => !provados.includes(outro) && elo.some((t) => mesmosPapeis(t, outro)));
    const linha = provados.map((t) => franquiaDe(t.id, daColecaoDe(t))).find(Boolean);
    if (linha) {
      // Quem a tabela não conhece precisa dos outros, e ninguém precisa dele.
      const grupo = { id: pedido.id, livre: true };
      return semRepetir([...estes.map((t) => ({ ...t, vagas: [{ ...NA_HISTORIA, grupos: [grupo] }] })), ...(await daTabela(linha, sinal))]);
    }
    const jaVieram = new Set([...estes, ...provados].map((t) => t.id));
    const resto = (await comAsColecoes(provados, sinal)).filter((t) => !jaVieram.has(t.id));
    return [...estes, ...provados, ...(await Promise.all(resto.map(comElenco)))].map((t) => ({ ...t, vagas: [NA_HISTORIA] }));
  }

  /* O que vem antes e depois. */

  /**
   * Separa os títulos em volta deste: {antes, depois, ate, deNovo, soltos}, com `opcional` em quem a história dele não precisa e
   * `outraVersao` em quem a conta de outro jeito.
   */
  function emVolta(titulos, pedido) {
    const fila = naOrdem(titulos.some((t) => t.id === pedido.id) ? titulos : [...titulos, pedido], pedido.id);
    const lugar = fila.findIndex((t) => t.id === pedido.id);
    const este = { vagas: [NA_HISTORIA], ...fila[lugar] };
    // Quem conta a história de novo pode vir depois dela, como mais um da ordem, ou não ter nada com ela.
    const segueAMaior = !este.versao || fila.some((t) => !t.versao && precisaDe(este, t));
    const paraEste = (t) => ({ ...t, opcional: !precisaDe(este, t), outraVersao: t.versao !== este.versao && Boolean(t.versao || !segueAMaior) });
    const antes = fila.slice(0, lugar).map(paraEste);
    // Quem precisa de outro da mesma versão continua dali, e não conta nada desde o começo.
    const deNovo = Boolean(este.versao) && !antes.some((t) => !t.opcional && t.versao === este.versao);
    return { antes, depois: fila.slice(lugar + 1).map(paraEste), ate: este.dia, deNovo, soltos: fila.some((t) => t.soltos) };
  }

  /** Os três jeitos, na ordem. A saga montada pelo nome é a mesma para todos os filmes da coleção. */
  async function achar(pedido, sinal) {
    const franquia = franquiaDe(pedido.id, daColecaoDe(pedido));
    if (franquia) return emVolta(await umaVez(franquia.chave, (sinal) => daTabela(franquia, sinal), sinal), pedido);
    if (ehAnime(pedido.item)) return estreiaDe(pedido.item) ? doAnime(pedido, sinal) : null;
    return emVolta(await umaVez(daColecaoDe(pedido) ? `colecao-${daColecaoDe(pedido)}` : pedido.id, (sinal) => peloNome(pedido, sinal), sinal), pedido);
  }

  const doAnime = criarAnimes({ procurar, colecao, ficha, umaVez });

  /** Até que episódio de uma série é preciso ter visto antes de `dia`: null, a série inteira; o primeiro, só ter começado. */
  async function ateOnde({ item }, dia, sinal) {
    if (["Ended", "Canceled"].includes(item.status) && item.last_air_date < dia) return null;
    const temporadas = temporadasDe(item);
    if (!temporadas.length) return null;
    const i = Math.max(0, temporadas.findLastIndex((s) => s.dia < dia));
    const { temporada, episodios, dia: comeco } = temporadas[i];
    const antes = i ? { temporada: temporadas[i - 1].temporada, episodio: temporadas[i - 1].episodios } : { temporada, episodio: 1 };
    const { episodes = [] } = await perguntar(`tv/${item.id}/season/${temporada}`, {}, sinal).catch(() => ({}));
    const dias = episodes.map((e) => e.air_date);
    // Sem as datas, a conta é a de um episódio por semana.
    if (!dias.length || dias.includes(null)) return depoisDe(comeco, episodios * 7) <= dia ? { temporada, episodio: episodios } : antes;
    for (let saiu = dias.filter((d) => d < dia).length; saiu > 0; saiu--)
      if (saiu === dias.length || emDias(dias[saiu]) - emDias(dias[saiu - 1]) > PARADA) return { temporada, episodio: saiu };
    return antes;
  }

  /**
   * O que ver antes e depois deste título (`item`, a resposta do TMDB): {antes, depois}, na ordem, vazios quando ele é uma história só.
   * O `opcional` pode ficar para outra hora, e a série que ainda passava quando este estreou vem com `ate`, o episódio que basta ter visto.
   * O `outraVersao` conta a mesma história de outro jeito. Com `deNovo`, quem a conta de novo é este, e com `soltos` cada um da saga é uma
   * história inteira.
   */
  return async function sagaDe(item, tipo, sinal) {
    const { antes, depois, ate: dia, deNovo, soltos } = (await achar(comoTitulo(tipo)(item), sinal)) || { antes: [], depois: [] };
    const outro = (t, ate) => ({ ...resumir(t), ...(t.opcional && { opcional: true }), ...(t.outraVersao && { outraVersao: true }), ...(ate && { ate }) });
    return {
      antes: await Promise.all(antes.map(async (t) => outro(t, !t.opcional && t.tipo === "serie" && (await ateOnde(t, dia, sinal))))),
      depois: depois.map((t) => outro(t)),
      ...(deNovo && { deNovo }),
      ...(soltos && { soltos }),
    };
  };
}
