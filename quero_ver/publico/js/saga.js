/**
 * A ordem de assistir de um título: os filmes, as séries e os desenhos da mesma história, na ordem em que estrearam, a que os guias
 * recomendam. Quem são eles sai do primeiro destes que souber responder:
 *  - a tabela das franquias (franquias.js), a única que conhece os de outro nome e os que são só um complemento. O que cada uma ganhar
 *    depois de escrita, o app acha pelo nome e pela produtora;
 *  - no anime, o nome, que no original começa sempre igual (anime.js);
 *  - no resto, a coleção de filmes do TMDB e a busca pelo nome, com o elenco de prova: três atores nos mesmos papéis.
 * Com o mesmo nome e os mesmos personagens, mas outros atores, a história é contada de novo: é outra versão, que ninguém precisa ver.
 */

import { A_PARTE, DE_FORA, bemVisto, criarAnimes, daSagaDeAnime } from "./anime.js";
import { hoje } from "./base.js";
import { LUGAR_CERTO, franquiaDe, precisaDe, versoesDe } from "./franquias.js";
import { casasDe, comoTitulo, depoisDe, ehAnime, ehCurta, emDias, estreiaDe, falaDaHistoria, nomesDoItem, semRepetir, soJunta, temporadasDe } from "./item_tmdb.js";

/**
 * Quando esta conta mudou pela última vez: o que os celulares guardaram antes disto é conferido de novo. Mexeu nas tabelas, ou em como a
 * ordem fica guardada, muda aqui.
 */
export const SAGAS_DESDE = Date.UTC(2027, 0, 1, 19, 34);

/** A tabela das franquias conhece o que estreia até este dia. */
const TABELA_ATE = "2026-12-31";

const PERGUNTAS_POR_VEZ = 10;
/** Quanto a ordem inteira pode demorar a chegar. */
const ESPERA_DA_SAGA = 60_000;
/** A vaga de quem faz falta aos outros e precisa deles, como nas franquias em que tudo é uma história só (franquias.js). */
const NA_HISTORIA = { livre: false, sozinho: false, grupos: [] };
/** A de quem conta a história de novo, com outros atores: nem ele precisa dos outros, nem os outros dele. */
const EM_OUTRA_VERSAO = { livre: true, sozinho: true, grupos: [] };
/** Com mais dias que isto entre dois episódios, a série parou e voltou: o que saiu antes é uma parte inteira dela. */
const PARADA = 28;
const SEM_DATA = "9999";

/* A busca pelo nome. */

/** Quantos nomes são procurados, e de quantos dos achados o elenco é conferido. */
const NOMES = 3;
const ACHADOS = 8;
const MENOS_VOTOS = 10;
/** Quantos atores precisam ter o mesmo papel nos dois, e quantos de cada elenco são comparados. */
const MESMOS_PAPEIS = 3;
const DO_ELENCO = 40;
/** Quantos personagens precisam ter o mesmo nome nos dois, e quantos pontos eles precisam somar. */
const MESMOS_PERSONAGENS = 2;
const PONTOS = 4;
/** O que qualquer papel pode ter no nome: sem isto, "Detective Rico Tubbs" é "Rico Tubbs", e "Security Guard 2" não é ninguém. */
const DE_QUALQUER_PAPEL = new Set(`a an the of and with in on at from by to his her s old young little big senior junior jr sr mr mrs ms miss sir lady lord
  dr doctor doc prof professor det detective agent special officer security guard police cop inspector sergeant sgt captain capt commander cmdr lieutenant
  lt colonel col general gen major admiral ensign cadet private president king queen prince princess count countess baron duke mayor sheriff deputy judge
  lawyer reporter news anchor host narrator voice voices announcer self himself herself additional various uncredited nurse teacher student kid boy girl
  man woman men women guy baby child mother father mom dad brother sister son daughter wife husband uncle aunt grandma grandpa grandmother grandfather
  friend boss waiter waitress bartender driver pilot soldier priest maid butler clerk customer guest receptionist secretary computer drone alien robot
  henchman thug prisoner villager farmer people crowd party technician paramedic coroner`.split(/\s+/));
/** O disco com alguns episódios de uma série não é mais um da história: "What's New, Scooby-Doo? Vol. 4". */
const DISCO = /\bvol(ume)?\b\.?\s*\d/i;
/**
 * Quantos nomes de uma franquia da tabela são procurados atrás do que ela ganhou, e por quantos dias depois da estreia o que ela ganhou
 * pode ter poucos votos. Passados eles, é um disco ou um trecho, que quase ninguém viu.
 */
const NOMES_DELA = 2;
const DIAS_SEM_VOTOS = 60;
/** Quantos dias separam a obra montada como filme da mesma montada como série. */
const MESMA_OBRA = 400;
/** Como o filme que é só um pedaço da série diz qual: "Season 3 Finale". */
const PEDACO = /\b(?:season|temporada) ?(\d+)\b|\b(?:season|series) (?:finale|premiere)\b/;
/** Quantos dias antes da TV o cinema passa uma temporada, no mais cedo e no mais tarde. O filme que só depois virou uma vem bem antes. */
const ANTES_DA_TV = [200, -7];
/** De quantos títulos da saga de um anime, além da primeira série, o elenco serve de prova para as versões com atores. */
const DA_SAGA = 3;

/** Um nome em palavras e sinais: "Bosch: Legacy" são "bosch", ":" e "legacy". */
const emPartes = (nome) => nome.normalize("NFKC").toLowerCase().match(/[\p{L}\p{N}]+|[^\p{L}\p{N}\s]+/gu) || [];
const ehPalavra = (parte) => /[\p{L}\p{N}]/u.test(parte);
const soAsLetras = (nome) => emPartes(nome).filter(ehPalavra).join("");

/** O nome sem a marca que o abre: "Marvel: Homem-Aranha" é "Homem-Aranha". */
const semMarca = (nome) => nome.replace(/^(marvel|dc|disney|lego)(['’]s)?\b[\s:.–—-]+/i, "");
const marcaDe = (nome) => nome.slice(0, nome.length - semMarca(nome).length).toLowerCase().match(/^\p{L}*/u)[0];

/** O nome sem o que cada continuação acrescenta, o que vem depois do sinal e o número do fim: "Bosch: Legacy" é de "Bosch". */
function raizDoNome(nome) {
  const raiz = semMarca(nome).split(/\s*[:.–—]\s+|\s+-\s+/)[0].replace(/\s+(\d+|[IVX]+)$/, "").trim();
  return soAsLetras(raiz).length > 3 ? raiz : nome.trim();
}

/** As raízes destes nomes, a que mais se repete primeiro. */
function raizesDe(nomes) {
  const raizes = new Map();
  for (const nome of nomes.map(raizDoNome).filter((nome) => soAsLetras(nome).length > 3)) {
    const chave = soAsLetras(nome);
    raizes.set(chave, { nome, vezes: (raizes.get(chave)?.vezes || 0) + 1 });
  }
  return [...raizes.values()].sort((a, b) => b.vezes - a.vezes).map(({ nome }) => nome);
}

/** O nome de uma coleção do TMDB sem o que diz que ela é uma: "Harry Potter: Coleção" é de "Harry Potter". */
const semColecao = (nome) => nome.replace(/\([^)]*\)/g, " ").replace(/[\s:-]*\b(collection|coleção|coletânea|saga|trilogia|franquia)\b/gi, " ").trim();

/**
 * O que este nome tem depois desta raiz, em partes. Null, ele não continua o nome dela. A raiz de uma palavra só pede um sinal ou um número
 * em seguida: "Dark Matter" não é de "Dark".
 */
function depoisDaRaiz(nome, raiz) {
  const [partes, palavras] = [emPartes(semMarca(nome)), emPartes(semMarca(raiz)).filter(ehPalavra)];
  let i = 0;
  for (const palavra of palavras) {
    while (i < partes.length && !ehPalavra(partes[i])) i++;
    if (partes[i++] !== palavra) return null;
  }
  return palavras.length > 1 || !/^\p{L}/u.test(partes[i] || "") ? partes.slice(i) : null;
}
const continua = (nome, raiz) => Boolean(depoisDaRaiz(nome, raiz));

const comprido = (nome) => nome.length > 2;

/**
 * Quem faz o quê, dos primeiros do elenco: de cada ator, os `papeis` como estão escritos, só com as letras, e os `personagens`, sem o que
 * qualquer papel tem no nome.
 */
const elencoDe = ({ item }) => ((item.aggregate_credits || item.credits)?.cast || []).slice(0, DO_ELENCO).map((ator) => {
  const nomes = (ator.roles || [ator]).flatMap(({ character }) => (character || "").replace(/\([^)]*\)/g, " ").split("/")).map((nome) => emPartes(nome).filter(ehPalavra));
  const soDele = (nome) => nome.filter((palavra) => !DE_QUALQUER_PAPEL.has(palavra) && !/^\d+$/.test(palavra));
  return { ator: ator.id, papeis: nomes.map((nome) => nome.join("")).filter(comprido), personagens: nomes.map((nome) => soDele(nome).join(" ")).filter(comprido) };
});

/** Quanto valem os personagens que os dois títulos têm: um ponto cada um, e dois o que tem sobrenome ou dá o nome aos dois. */
function pontosDe(personagens, a, b) {
  const titulos = [a, b].map(({ item }) => nomesDoItem(item).flatMap(emPartes));
  const forte = (nome) => nome.includes(" ") || titulos.every((partes) => partes.includes(nome));
  return personagens.length < MESMOS_PERSONAGENS ? 0 : personagens.length + personagens.filter(forte).length;
}

/** Se dois itens são a mesma obra, montada como filme e como série: o mesmo nome, com pouco tempo entre um e outro. */
const mesmaObra = (a, b) => soAsLetras(nomesDoItem(a)[0]) === soAsLetras(nomesDoItem(b)[0]) && Math.abs(emDias(estreiaDe(a)) - emDias(estreiaDe(b))) < MESMA_OBRA;

/** Se são a mesma história pelo elenco. Só o ator não basta: os mesmos dubladores fazem desenhos que não têm nada a ver um com o outro. */
function mesmosPapeis(a, b) {
  const daqui = new Map(elencoDe(a).map((um) => [um.ator, um]));
  const pares = elencoDe(b).filter(({ ator }) => daqui.has(ator)).map((um) => [daqui.get(um.ator), um]);
  const seParecem = ([um, outro]) => um.papeis.some((papel) => outro.papeis.some((dele) => papel.includes(dele) || dele.includes(papel)));
  const iguais = pares.flatMap(([um, outro]) => um.personagens.find((nome) => outro.personagens.includes(nome)) || []);
  return pares.filter(seParecem).length >= MESMOS_PAPEIS || pontosDe(iguais, a, b) >= PONTOS;
}

/**
 * Se os dois, que já têm o mesmo nome no cartaz, têm também os mesmos personagens, seja quem for que os faça: um conta a história do outro.
 * O que só se parece, como "Seiya" e "Pegasus Seiya", vale um ponto.
 */
function mesmosPersonagens(a, b) {
  const [daqui, dali] = [a, b].map((t) => [...new Set(elencoDe(t).flatMap(({ personagens }) => personagens))]);
  const iguais = daqui.filter((nome) => dali.includes(nome));
  const dentro = (um, outro) => um.split(" ").every((palavra) => outro.split(" ").includes(palavra));
  const sobram = dali.filter((nome) => !iguais.includes(nome));
  const parecidos = daqui.filter((nome) => {
    const i = iguais.includes(nome) ? -1 : sobram.findIndex((outro) => dentro(nome, outro) || dentro(outro, nome));
    return i >= 0 && sobram.splice(i, 1);
  });
  const pontos = pontosDe(iguais, a, b);
  return pontos > 0 && pontos + parecidos.length >= PONTOS;
}

/**
 * Se este filme é só a série no cinema: uns episódios ou uma temporada dela, que o TMDB guarda como filme porque os cinemas passaram antes
 * da TV. Ele diz isso depois do nome dela ("Farol do Norte: Season 4"), ou tem o nome da temporada que a TV passou em seguida.
 */
function soASerie({ item }, serie) {
  const emPalavras = (partes) => partes.filter(ehPalavra).join(" ").replace(/^(the|a|o) /, "");
  const temporadas = (serie.item.seasons || []).filter((s) => s.season_number > 0 && s.episode_count);
  const emSeguida = temporadas.filter(({ air_date: dia }) => {
    const [cedo, tarde] = ANTES_DA_TV.map((dias) => dia && depoisDe(dia, -dias));
    return dia && estreiaDe(item) >= cedo && estreiaDe(item) <= tarde;
  });
  const restos = nomesDoItem(item).flatMap((nome) => nomesDoItem(serie.item).map((dela) => emPalavras(depoisDaRaiz(nome, dela) || []))).filter(Boolean);
  return restos.some((resto) => {
    const [pedaco, qual] = resto.match(PEDACO) || [];
    return pedaco ? !qual || temporadas.some((s) => s.season_number === Number(qual)) : emSeguida.some((s) => emPalavras(emPartes(s.name || "")) === resto);
  });
}

/** Os filmes destes que são só uma série deles no cinema, com os que a passam em partes: "Farol do Norte: A Grande Onda Part 1". */
function daSerieNoCinema(titulos) {
  const [series, filmes] = ["serie", "filme"].map((tipo) => titulos.filter((t) => t.tipo === tipo));
  const nomes = filmes.filter((filme) => series.some((serie) => soASerie(filme, serie))).flatMap(({ item }) => nomesDoItem(item));
  return filmes.filter(({ item }) => nomesDoItem(item).some((nome) => nomes.some((inteiro) => continua(nome, inteiro))));
}

/** Se um dos nomes dos dois é o mesmo: aí não é uma continuação, e sim a história contada de novo, ou outra. */
const mesmoNome = (a, b) => {
  const [daqui, dali] = [a, b].map(({ item }) => nomesDoItem(item).map(soAsLetras));
  return daqui.some((nome) => dali.includes(nome));
};
/**
 * Se `novo` é da história de `antigo` pelo que o TMDB sabe antes da estreia, quando ainda falta o elenco: ele continua o nome do outro, com
 * a mesma marca na frente (o "LEGO Vingadores" não é dos filmes dos Vingadores), e os dois são da mesma produtora ou do mesmo canal.
 */
const continuaAHistoria = (antigo, novo) => casasDe(antigo).some((casa) => casasDe(novo).includes(casa)) && nomesDoItem(antigo.item)
  .some((nome) => nomesDoItem(novo.item).some((dele) => marcaDe(dele) === marcaDe(nome) && continua(dele, raizDoNome(nome))));

const recontaOutro = (a, b) => mesmosPersonagens(a, b) || mesmosPapeis(a, b);
const maisVotado = (a, b) => b.item.vote_count - a.item.vote_count;

/** Os de `outros` que a `prova` liga a um destes, e os que ela liga a eles: a segunda série pode só ter o elenco do filme do meio. */
function ligados(estes, outros, prova) {
  const achados = [];
  for (let elo = estes; elo.length; achados.push(...elo)) elo = outros.filter((outro) => !achados.includes(outro) && elo.some((t) => prova(t, outro)));
  return achados;
}

/** Quem acha a ordem de um título. `pedir(caminho, params, sinal)` pergunta ao TMDB, e `resumir(t)` diz de um dos outros o que as telas usam. */
export function criarSagas({ pedir, resumir, lingua, tabelaAte = TABELA_ATE }) {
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

  /** Os títulos que o TMDB acha com esse nome, das primeiras `paginas`; com o `ano`, só os que estreiam nele. */
  async function procurar(tipo, nome, sinal, { paginas = 1, ano } = {}) {
    const doAno = ano && { [tipo === "serie" ? "first_air_date_year" : "primary_release_year"]: ano };
    const pagina = (page) => perguntar(`search/${tipo === "serie" ? "tv" : "movie"}`, { query: nome, include_adult: false, page, ...doAno }, sinal);
    const primeira = await pagina(1);
    const resto = Array.from({ length: Math.min(paginas, primeira.total_pages || 1) - 1 }, (_, i) => pagina(i + 2));
    return [primeira, ...(await Promise.all(resto))].flatMap((r) => r.results || []).map(comoTitulo(tipo));
  }

  /** Os filmes de uma coleção. A que saiu do TMDB fica vazia, e não leva junto o resto da saga. */
  const colecao = (numero, sinal) => perguntar(`collection/${numero}`, {}, sinal)
    .then(({ parts = [] }) => parts.map(comoTitulo("filme")), (erro) => (erro.motivo === "sumiu" ? [] : Promise.reject(erro)));
  /** A coleção de um filme. O anime que conta a história de outro jeito pode estar na dos que a contam do primeiro, mas não é dela. */
  const daColecaoDe = ({ id, item }) => (A_PARTE.has(id) ? undefined : item.belongs_to_collection?.id);

  const peloDia = (a, b) => a.dia.localeCompare(b.dia);
  /** Na ordem da estreia, cada um com o `dia` dele. Quem não tem data ainda não tem lugar, a não ser no fim, se é o que a pessoa abriu. */
  const naOrdem = (titulos, aberto) => titulos
    .map((t) => ({ ...t, dia: LUGAR_CERTO[t.id] || estreiaDe(t.item) || (t.id === aberto ? SEM_DATA : "") }))
    .filter((t) => t.dia)
    .sort(peloDia);

  /* As franquias da tabela. */

  const chegouDepois = ({ item }) => estreiaDe(item) > tabelaAte;
  /**
   * Se o nome e a casa não bastam para juntar a este o que chegou depois da tabela: a história dele tem outras versões, e não se sabe de
   * qual delas é o novo, ou a tabela o deixa sozinho numa linha.
   */
  const soPeloElenco = (t) => Boolean(versoesDe(t.id, daColecaoDe(t)) || franquiaDe(t.id, daColecaoDe(t))?.versoes) || franquiaDe(t.id)?.citados.length === 1;

  /**
   * O que uma franquia ganhou depois de escrita na tabela: quem estreia depois dela, continua o nome de um dos `titulos` e é da mesma casa.
   * Só onde cada um é uma história inteira (`inteiras`) ele é mais um da ordem. Nas outras, o app não sabe se ele faz falta: é um
   * complemento.
   */
  async function oQueChegou(titulos, inteiras, sinal) {
    const [comeco, fim] = [Number(tabelaAte.slice(0, 4)), new Date().getFullYear() + 1];
    const anos = Array.from({ length: fim - comeco + 1 }, (_, i) => comeco + i).filter((ano) => `${ano}-12-31` > tabelaAte);
    const raizes = raizesDe(titulos.flatMap(({ item }) => nomesDoItem(item))).slice(0, NOMES_DELA);
    const buscas = raizes.flatMap((nome) => anos.flatMap((ano) => ["serie", "filme"].map((tipo) => procurar(tipo, nome, sinal, { ano }))));
    const foiVisto = ({ item }) => item.vote_count >= MENOS_VOTOS || depoisDe(estreiaDe(item), DIAS_SEM_VOTOS) > hoje();
    const novos = semRepetir((await Promise.all(buscas)).flat()).filter((t) => chegouDepois(t) && t.item.poster_path && foiVisto(t) && !falaDaHistoria(t.item)
      && !titulos.some((dela) => dela.id === t.id || mesmoNome(dela, t)) && !nomesDoItem(t.item).some((nome) => DISCO.test(nome)));
    return (await Promise.all(novos.map(ficha("keywords", sinal))))
      .filter((t) => t && !soJunta(t) && !franquiaDe(t.id, daColecaoDe(t)) && titulos.some((dela) => continuaAHistoria(dela, t)))
      .map((t) => ({ ...t, inteiras, vagas: [{ ...NA_HISTORIA, livre: !inteiras || ehCurta(t) }] }));
  }

  /** Os títulos de uma linha da tabela, com as coleções abertas, cada um com a ficha, as `vagas` dele nela e de que `versao` ele é. */
  async function daTabela({ citados, inteiras, versoes }, sinal) {
    const abertos = await Promise.all(citados.map(async ({ id, vaga, versao }) => {
      const [tipo, numero] = id.split("-");
      const quais = tipo === "colecao" ? await colecao(numero, sinal) : [comoTitulo(tipo)({ id: Number(numero) })];
      return quais.map((t) => ({ ...t, vagas: [vaga], versao, inteiras }));
    }));
    const titulos = new Map();
    for (const t of abertos.flat()) {
      const antes = titulos.get(t.id);
      titulos.set(t.id, { ...t, vagas: [...(antes?.vagas || []), ...t.vagas], versao: antes?.versao || t.versao });
    }
    const dela = (await Promise.all([...titulos.values()].map(ficha("", sinal)))).filter(Boolean);
    return versoes || dela.some(soPeloElenco) ? dela : [...dela, ...(await oQueChegou(dela, inteiras, sinal))];
  }

  /** Estes, que nenhuma linha conhece, na ordem de uma: precisam uns dos outros e dos dela, e ninguém dela precisa deles. */
  const convidados = (titulos, { id }) => titulos.map((t) => ({ ...t, vagas: [{ ...NA_HISTORIA, grupos: [{ id, livre: true }] }] }));
  /** Os mesmos, montados uma vez só. */
  const daLinha = (linha, sinal) => umaVez(linha.chave, (sinal) => daTabela(linha, sinal), sinal);

  /* As que ninguém escreveu numa tabela. */

  /** Junta aos títulos os outros filmes das coleções deles. */
  async function comAsColecoes(titulos, sinal) {
    const quais = [...new Set(titulos.map(daColecaoDe).filter(Boolean))];
    return semRepetir([...(await Promise.all(quais.map((id) => colecao(id, sinal)))).flat(), ...titulos]);
  }

  /** Os filmes e as séries que continuam o nome destes, ou o da coleção deles: os mais vistos de cada tipo, entre os que `serve` aceita. */
  async function comONomeDe(titulos, sinal, serve = () => true) {
    const colecao = semColecao(titulos.map(({ item }) => item.belongs_to_collection?.name).find(Boolean) || "");
    // O da coleção vale por todos os filmes dela, que podem não ter um começo igual.
    const raizes = raizesDe(titulos.flatMap(({ item }) => [colecao, ...nomesDoItem(item)])).slice(0, NOMES);
    const achados = semRepetir((await Promise.all(raizes.flatMap((nome) => ["serie", "filme"].map((tipo) => procurar(tipo, nome, sinal))))).flat());
    const servem = achados.filter(serve)
      .filter(({ id, item }) => !titulos.some((t) => t.id === id) && estreiaDe(item) && item.vote_count >= MENOS_VOTOS && !falaDaHistoria(item)
        && !nomesDoItem(item).some((nome) => DISCO.test(nome)) && raizes.some((raiz) => nomesDoItem(item).some((nome) => continua(nome, raiz))))
      .sort(maisVotado)
      .filter(({ item }, i, todos) => ![...titulos, ...todos.slice(0, i)].some((t) => estreiaDe(t.item) && mesmaObra(t.item, item)));
    return ["serie", "filme"].flatMap((tipo) => servem.filter((t) => t.tipo === tipo).slice(0, ACHADOS));
  }

  /** O título com a ficha, o elenco e as palavras-chave. */
  const comElenco = (sinal) => (t) => ficha(`${t.tipo === "serie" ? "aggregate_credits" : "credits"},keywords`, sinal)(t);
  /** O mesmo, pelos números ("serie-13916"). */
  const pelosNumeros = async (ids, sinal) => (await Promise.all(ids.map((id) => comElenco(sinal)(comoTitulo(id.split("-")[0])({ id: Number(id.split("-")[1]) }))))).filter(Boolean);

  /** Estes e os outros filmes das coleções deles, todos com a ficha. */
  async function comOResto(titulos, sinal) {
    const resto = (await comAsColecoes(titulos, sinal)).filter((t) => !titulos.some(({ id }) => id === t.id));
    return [...titulos, ...(await Promise.all(resto.map(ficha("", sinal))))];
  }

  /** Estes, com a vaga de quem conta a história de novo. O anime leva a saga dele inteira, sem os curtas nem o que quase ninguém viu. */
  async function comoOutraVersao(titulos, sinal) {
    const anime = titulos.find((t) => ehAnime(t.item));
    const raiz = anime && (await acharRaiz(anime, sinal));
    const saga = raiz && (await sagaDoAnime(anime, raiz, sinal));
    const daSaga = saga ? [...saga.antes, anime, ...saga.depois].filter((t) => !t.fraco) : [];
    const servem = titulos.filter((t) => !raiz || !ehAnime(t.item) || (bemVisto(raiz)(t) && !ehCurta(t)));
    return (await comOResto(semRepetir([...daSaga, ...servem]), sinal)).map((t) => ({ ...t, versao: "outra", vagas: [EM_OUTRA_VERSAO] }));
  }

  /**
   * Os da mesma história pelo nome e pelo elenco, com as coleções de todos, e as outras versões dela, pelo nome e pelos personagens. Quando
   * um dos primeiros é de uma franquia da tabela, vale a linha dela. Vale também a das histórias inteiras, em que os atores mudam sempre.
   */
  async function peloNome(pedido, sinal) {
    const daqui = await comAsColecoes([pedido], sinal);
    const [achados, doAnimeDele] = await Promise.all([
      comONomeDe(daqui, sinal), pelosNumeros(Object.keys(DE_FORA).filter((numero) => DE_FORA[numero].includes(pedido.id)).map((numero) => `serie-${numero}`), sinal),
    ]);
    if (daqui.length + achados.length + doAnimeDele.length < 2) return [];
    const [estes, comONome] = await Promise.all([daqui, achados].map((titulos) => Promise.all(titulos.map(comElenco(sinal)))));
    const outros = comONome.filter((t) => !soJunta(t));
    // Em outra língua, os mesmos atores nos mesmos papéis são os dubladores. E o anime que chega aqui não é da saga dos outros do nome.
    const podemContinuar = outros.filter(({ item }) => item.original_language === pedido.item.original_language && !ehAnime(pedido.item));
    const provados = ligados(estes, podemContinuar, mesmosPapeis);
    const recontam = ligados([...estes, ...provados, ...doAnimeDele], outros.filter((t) => !provados.includes(t)), recontaOutro);
    const outrasVersoes = await comoOutraVersao([...recontam, ...doAnimeDele], sinal);
    const ehNovo = chegouDepois(pedido) && !outros.some((t) => mesmoNome(t, pedido));
    const continuados = ehNovo ? outros.filter((t) => !soPeloElenco(t) && continuaAHistoria(t, pedido)) : [];
    const [linhaDosProvados, linhaDosOutros] = [[...provados, ...continuados], recontam].map((titulos) => titulos.map((t) => franquiaDe(t.id, daColecaoDe(t))).filter(Boolean));
    const linha = linhaDosProvados[0] || linhaDosOutros.find(({ inteiras }) => inteiras);
    if (linha) return semRepetir([...outrasVersoes, ...convidados(estes, pedido), ...(await daLinha(linha, sinal))]);
    const juntos = (await comOResto([...estes, ...provados], sinal)).map((t) => ({ ...t, vagas: [{ ...NA_HISTORIA, livre: ehCurta(t) }] }));
    return semRepetir([...outrasVersoes, ...juntos]);
  }

  /* O que vem antes e depois. */

  /**
   * Separa os títulos em volta deste: {antes, depois, ate, deNovo, inteiras}, com `opcional` em quem a história dele não precisa e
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
    // A primeira versão não conta nada de novo, nem quem continua outro da mesma versão que ele.
    const deNovo = Boolean(este.versao) && antes.some((t) => t.versao !== este.versao) && !antes.some((t) => !t.opcional && t.versao === este.versao);
    return { antes, depois: fila.slice(lugar + 1).map(paraEste), ate: este.dia, deNovo, inteiras: fila.some((t) => t.inteiras) };
  }

  const { acharRaiz, sagaDoAnime } = criarAnimes({ procurar, colecao, ficha, umaVez });

  /** As outras versões da saga de um anime, com atores ou feitas fora do Japão: as que têm o nome da primeira série e os personagens. */
  async function deForaDoAnime(raiz, { antes, depois }, pedido, sinal) {
    const daSaga = [...antes, pedido, ...depois];
    const achados = await comONomeDe([raiz], sinal, (t) => !daSaga.some(({ id }) => id === t.id) && (!ehAnime(t.item) || bemVisto(raiz)(t)));
    const provas = achados.length ? [raiz, ...daSaga.filter(({ id }) => id !== raiz.id).sort(maisVotado).slice(0, DA_SAGA)] : [];
    const [estes, outros] = await Promise.all([provas, achados].map((titulos) => Promise.all(titulos.map(comElenco(sinal)))));
    const recontam = ligados(estes, outros.filter((t) => !soJunta(t) && !ehCurta(t)), recontaOutro);
    return comoOutraVersao([...recontam, ...(await pelosNumeros(DE_FORA[raiz.item.id] || [], sinal))], sinal);
  }

  /** A saga de um anime, com as outras versões no meio dela. Null, ele não é de nenhuma. */
  async function acharAnime(pedido, sinal) {
    const raiz = await acharRaiz(pedido, sinal);
    if (!raiz) return null;
    const linha = franquiaDe(raiz.id);
    if (linha) return emVolta([...convidados([pedido], pedido), ...(await daLinha(linha, sinal))], pedido);
    const saga = await sagaDoAnime(pedido, raiz, sinal);
    const deFora = await umaVez(`de-fora-${raiz.id}`, (sinal) => deForaDoAnime(raiz, saga, pedido, sinal), sinal);
    const daSaga = new Set([...saga.antes, pedido, ...saga.depois].map(({ id }) => id));
    const outras = naOrdem(deFora.filter(({ id }) => !daSaga.has(id))).map((t) => ({ ...t, opcional: true, outraVersao: true }));
    const [antes, depois] = [outras.filter((t) => t.dia < saga.ate), outras.filter((t) => t.dia >= saga.ate)];
    return { ...saga, antes: [...saga.antes, ...antes].sort(peloDia), depois: [...saga.depois, ...depois].sort(peloDia) };
  }

  /** Os três jeitos, na ordem. A saga montada pelo nome é a mesma para todos os filmes da coleção. */
  async function achar(pedido, sinal) {
    const [franquia, versoes] = [franquiaDe, versoesDe].map((linhaDe) => linhaDe(pedido.id, daColecaoDe(pedido)));
    if (franquia) {
      const [dela, delas] = await Promise.all([franquia, versoes].map((linha) => (linha ? daLinha(linha, sinal) : [])));
      const outras = delas.filter(({ id }) => !dela.some((t) => t.id === id)).map((t) => ({ ...t, versao: "outra", vagas: [EM_OUTRA_VERSAO] }));
      return emVolta([...dela, ...outras], pedido);
    }
    const saga = daSagaDeAnime(pedido) && estreiaDe(pedido.item) ? await acharAnime(pedido, sinal) : null;
    return saga || emVolta(await umaVez(daColecaoDe(pedido) ? `colecao-${daColecaoDe(pedido)}` : pedido.id, (sinal) => peloNome(pedido, sinal), sinal), pedido);
  }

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
   * O `outraVersao` conta a mesma história de outro jeito. Com `deNovo`, quem a conta de novo é este, e com `inteiras` cada um da saga
   * costuma ser uma história inteira: a ordem é a mesma, e dá para ver um sem os outros.
   */
  return async function sagaDe(item, tipo, sinal) {
    const pedido = comoTitulo(tipo)(item);
    const { ate: dia, deNovo, inteiras, ...emVoltaDele } = (await achar(pedido, sinal)) || { antes: [], depois: [] };
    const repetem = new Set(daSerieNoCinema([...emVoltaDele.antes, pedido, ...emVoltaDele.depois]));
    const [antes, depois] = [emVoltaDele.antes, emVoltaDele.depois].map((titulos) => titulos.filter((t) => !repetem.has(t)));
    const outro = (t, ate) => ({ ...resumir(t), ...(t.opcional && { opcional: true }), ...(t.outraVersao && { outraVersao: true }), ...(ate && { ate }) });
    return {
      antes: await Promise.all(antes.map(async (t) => outro(t, !t.opcional && t.tipo === "serie" && (await ateOnde(t, dia, sinal))))),
      depois: depois.map((t) => outro(t)),
      ...(deNovo && { deNovo }),
      ...(inteiras && { inteiras }),
    };
  };
}
