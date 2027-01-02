/**
 * O TMDB (themoviedb.org), a fonte dos dados do app instalado: busca, ficha, pôster, catálogo de cada streaming e onde
 * assistir no Brasil (que o TMDB recebe do JustWatch). Quem pergunta é o servidor do app, que guarda a chave. A página de
 * cada título dentro dos streamings vem do Wikidata, que é aberto e não pede chave, e, a que ele não tem, da API dos links,
 * também pelo servidor. O nome e a sinopse que ele só tem em outra língua vêm dos escritos para o app (em_portugues.js) e, a sinopse que
 * falta também lá, da Wikipédia (wikipedia.js).
 */

import { ErroDaFonte, esperar, hoje } from "./base.js";
import { achadosPeloNome, emPortugues, naoSeLe } from "./em_portugues.js";
import { anosDe, noTmdb, ondeVer, semLugar } from "./filtros.js";
import { generosPelasPalavras, nomesDosGeneros, pedidoDoGenero } from "./generos.js";
import { peso } from "./gosto.js";
import { ehCurta, naEstreia } from "./item_tmdb.js";
import { deQuemE, oMaisParecido, paraOferecer, pedacosDe, pessoasAchadas, podeEstarErrado, quemEla, temConhecido, trabalhosDe } from "./pessoas.js";
import { porStreaming } from "./por_streaming.js";
import { SAGAS_DESDE, criarSagas } from "./saga.js";
import { pedirAoServidor } from "./servidor.js";
import { NOS_LINKS, SERVICOS, dadosDoServico, paginaNoServico, quemAbre, semRepetir, servicoPeloNome } from "./servicos.js";
import { artigosDe } from "./wikipedia.js";

const LINGUA = "pt-BR";
const INGLES = "en-US";
const PAIS = "BR";
const CAMINHO = { filme: "movie", serie: "tv" };

/** Quantas sugestões vêm, com o streaming conferido. */
const PALPITES = 20;
const SEQUENCIAS_POR_VEZ = 20;

const POR_PAGINA = 20;
/** O TMDB não mostra mais que isto de um catálogo, em qualquer ordem. */
const ATE_ONDE_MOSTRA = 500 * POR_PAGINA;
/** Com menos votos que isto, a nota é a opinião de meia dúzia: não serve para quem pede uma nota mínima. */
const VOTOS_QUE_VALEM = 20;
/**
 * Os números do TMDB que são lojas: as da Apple TV, do Google, do Prime Video e do YouTube e, nos filmes, o Claro video. O catálogo dele
 * confere em separado o streaming e o jeito de ver: pedindo um destes, vem o filme que nele só se aluga e que outro streaming assina.
 */
const LOJAS = { filme: [2, 3, 10, 192, 167], serie: [2, 3, 10, 192] };

/**
 * Desde quando valem as fichas que este app monta: as da lista guardadas antes são pedidas de novo. Mudou a conta de um dado da ficha, muda
 * aqui.
 */
const FICHAS_DESDE = Date.UTC(2026, 11, 27, 22, 20);
/** O filme que dura isto, ou menos, quase sempre é de horas: em português, alguém escreveu 1 no de 1h14. */
const SO_AS_HORAS = 3;

/** Um episódio comum de uma série, na mesma pergunta da ficha. */
const UM_COMUM = "season/1/episode/2";

const WIKIDATA = "https://query.wikidata.org/sparql";
/** O número de um título em cada streaming: a propriedade do Wikidata que o guarda e a página que ele vira. */
const NO_WIKIDATA = {
  P1874: ["netflix", (n) => `https://www.netflix.com/title/${n}`],
  P8298: ["hbomax", (n) => `https://play.hbomax.com/${n}`],
  P7595: ["disney", (n) => `https://www.disneyplus.com/movies/-/${n}`],
  P7596: ["disney", (n) => `https://www.disneyplus.com/series/-/${n}`],
  P9586: ["apple", (n) => `https://tv.apple.com/br/movie/${n}`],
  P9751: ["apple", (n) => `https://tv.apple.com/br/show/${n}`],
};

/** Quantos títulos são perguntados ao mesmo tempo à API dos links. */
const LINKS_POR_VEZ = 4;

/** As emissoras do TMDB que são um streaming do Brasil: o número delas e o nome daqui. A série da HBO passa na HBO Max. */
const EMISSORAS = {
  49: "hbomax", 3186: "hbomax", 3618: "hbomax", 6783: "hbomax", 8304: "hbomax", 213: "netflix", 1024: "prime", 2739: "disney",
  2552: "apple", 4330: "paramount", 6631: "paramount", 3290: "globoplay", 1112: "crunchyroll",
};
/** As que não são, mas têm o delas: a série do Hulu que vem para o Brasil sai no Disney+, e a da TV Globo, no Globoplay. */
const COM_STREAMING = { 453: "disney", 60: "globoplay" };
const dasEmissoras = ({ networks }, tabela = EMISSORAS) => (networks || []).map((n) => tabela[n.id]).filter(Boolean);
/** Os streamings em que o episódio de uma série chega no dia em que sai: os das emissoras dela e, com os animes, a Crunchyroll. */
const noMesmoDia = (item) => [...dasEmissoras(item, { ...EMISSORAS, ...COM_STREAMING }), ...(item.original_language === "ja" ? ["crunchyroll"] : [])];
/** A hora em que a HBO solta aqui o episódio da semana. O dos outros streamings, de manhã, quase sempre já saiu. */
export const NOITE_DA_HBO = 22;
/** Os streamings que têm estreia própria: só o nome de um deles vale, anotado na data de lançamento de um filme. */
const DE_ESTREIA = new Set(["mubi", ...Object.values(EMISSORAS)]);
/** Os lançamentos do TMDB em que o filme chega à casa das pessoas: o digital e o da TV. */
const EM_CASA = [4, 6];
/** Por quantos dias a estreia ainda pode não ter chegado ao onde assistir, e com quantos países já respondidos ela chegou. */
const DIAS_DA_ESTREIA = 7;
/** Na série que solta um episódio por semana, por quantos dias a primeira temporada, enquanto não acaba, ainda conta como estreia. */
const DIAS_DA_TEMPORADA = 60;
const PAISES_QUE_BASTAM = 10;

/** Um item das listas do TMDB no formato do app. */
function resumoDoItem(item, tipo) {
  const filme = tipo === "filme";
  const estreia = (filme ? item.release_date : item.first_air_date) || "";
  return emPortugues({
    id: `${tipo}-${item.id}`,
    tmdb: item.id,
    tipo,
    titulo: (filme ? item.title : item.name) || "",
    original: (filme ? item.original_title : item.original_name) || "",
    idioma: item.original_language || null,
    ano: Number(estreia.slice(0, 4)) || null,
    estreia,
    sinopse: item.overview || "",
    nota: item.vote_count ? item.vote_average : null,
    votos: item.vote_count || 0,
    popularidade: item.popularity || 0,
    generos: nomesDosGeneros(item.genre_ids || item.genres?.map((g) => g.id)),
    poster: item.poster_path || null,
    fundo: item.backdrop_path || null,
  });
}

/** O "onde assistir" do Brasil: assinatura, grátis (com ou sem anúncio), aluguel e compra, um serviço por linha. */
export function ondeNoBrasil(resposta) {
  const br = resposta?.results?.[PAIS] || {};
  const lista = (...grupos) =>
    semRepetir(
      grupos
        .flatMap((g) => br[g] || [])
        .sort((a, b) => (a.display_priority ?? 999) - (b.display_priority ?? 999))
        .map((p) => ({ ...servicoPeloNome(p.provider_name), logo: p.logo_path || null })),
    );
  return { assinatura: lista("flatrate"), gratis: lista("free", "ads"), aluguel: lista("rent"), compra: lista("buy"), link: br.link || null };
}

/** Um recomendado do TMDB, que pode ser do outro tipo; quando ele não diz, é do mesmo de quem recomendou. */
const recomendado = (item, tipo) => resumoDoItem(item, { tv: "serie", movie: "filme" }[item.media_type] || tipo);

/** Quem fez o título, com o que o TMDB diz de cada pessoa. */
const quemFez = (item, tipo) => ({
  direcao: (tipo === "filme" ? item.credits?.crew?.filter((p) => p.job === "Director") : item.created_by) || [],
  elenco: item.credits?.cast || [],
});
/** Quantos nomes de cada lista vão para a ficha. */
const NOMES_NA_FICHA = { direcao: 3, elenco: 8 };

function classificacao(item, tipo) {
  const doBrasil = (lista) => lista?.results?.find((r) => r.iso_3166_1 === PAIS);
  const valor = tipo === "filme"
    ? doBrasil(item.release_dates)?.release_dates?.map((r) => r.certification).find(Boolean)
    : doBrasil(item.content_ratings)?.rating;
  return valor ? valor.replace(/^A(?=\d)/, "") : null;
}

/** O trailer em português, quando existe; senão, o original. */
function trailer(videos) {
  const doYoutube = (videos?.results || []).filter((v) => v.site === "YouTube" && /trailer|teaser/i.test(v.type));
  const peso = (v) => (v.iso_639_1 === "pt" ? 4 : 0) + (v.type === "Trailer" ? 2 : 0) + (v.official ? 1 : 0);
  return doYoutube.sort((a, b) => peso(b) - peso(a))[0]?.key || null;
}

/**
 * Quantos episódios já saíram em cada temporada, sem os especiais, que o TMDB põe na temporada 0. A última vai só até o que
 * já foi ao ar, e o número dele pode vir contado desde a primeira temporada: o do One Piece passa de mil.
 */
function osEpisodios({ seasons = [], last_episode_to_air: ultimo }) {
  if (!ultimo) return {};
  const quantos = new Map(seasons.filter((s) => s.season_number > 0 && s.season_number <= ultimo.season_number && s.episode_count).map((s) => [s.season_number, s.episode_count]));
  const anunciados = quantos.get(ultimo.season_number) || 0;
  const segueContando = ultimo.episode_number > anunciados;
  const deAntes = [...quantos].reduce((soma, [n, q]) => soma + (n < ultimo.season_number ? q : 0), 0);
  const sairam = ultimo.episode_number - (segueContando ? deAntes : 0);
  if (sairam > 0 && sairam < anunciados) quantos.set(ultimo.season_number, sairam);
  return quantos.size ? { porTemporada: [...quantos], segueContando } : {};
}

/** O que muda numa série de um dia para o outro: os episódios que já saíram, o dia do próximo e se ela acabou. */
const oQueMuda = (item) => ({
  ...osEpisodios(item),
  proximoEm: item.next_episode_to_air?.air_date || null,
  terminou: ["Ended", "Canceled"].includes(item.status),
});

/** O que só a série tem. */
function daSerie(item, generos) {
  return {
    // O último episódio costuma ser mais comprido: o segundo diz melhor quanto dura um comum.
    duracao: item.episode_run_time?.[0] || item[UM_COMUM]?.runtime || item.last_episode_to_air?.runtime || null,
    temporadas: item.number_of_seasons || null,
    episodios: item.number_of_episodes || null,
    ...oQueMuda(item),
    generos: [...new Set([...generos, ...generosPelasPalavras(item.keywords?.results)])],
  };
}

/** A ficha a partir da resposta com tudo junto (append_to_response), menos o que precisa de outra pergunta. */
function fichaDoItem(item, tipo) {
  const resumo = resumoDoItem(item, tipo);
  return {
    ...resumo,
    ...(tipo === "serie" ? daSerie(item, resumo.generos) : { duracao: item.runtime || null }),
    classificacao: classificacao(item, tipo),
    trailer: trailer(item.videos),
    ondeEm: Date.now(),
    wikidata: item.external_ids?.wikidata_id || null,
    // Dito também quando não é: a ficha nova vale por cima da que o app já conhecia.
    sinopseEmIngles: false,
    completo: true,
  };
}

const ORDENS = {
  alta: { filme: "popularity.desc", serie: "popularity.desc" },
  baixa: { filme: "popularity.asc", serie: "popularity.asc" },
  nota: { filme: "vote_average.desc", serie: "vote_average.desc" },
  novos: { filme: "primary_release_date.desc", serie: "first_air_date.desc" },
};

const perguntarAoServidor = (caminho, params, sinal) => pedirAoServidor("GET", `tmdb/${caminho}`, { params, sinal });
/**
 * O `video` é para vir também o endereço que já abre tocando, que nem toda resposta guardada tem. No que está na `estreia`, a página que
 * falta é perguntada de novo mais cedo.
 */
const pedirLinks = (titulo, falta, sinal, { video, estreia } = {}) => pedirAoServidor("GET", `links/${titulo}`, { params: { falta: falta.join(","), video: video ? 1 : null, estreia: estreia ? 1 : null }, sinal });
/**
 * O que a API dos links sabe de cada episódio da série de número `n`: {seasons: [{title, episodes: [{streamingOptions}]}]}. O navegador
 * guarda a resposta por uns dias ou, da série que `acabou`, por um mês, enquanto ela estiver nos mesmos streamings, `em`.
 */
const pedirEpisodios = (n, sinal, { em, acabou }) => pedirAoServidor("GET", `links/tv/${n}/episodios`, { params: { em: em.join(","), acabou: acabou ? 1 : null }, sinal });
/** A página do título no Claro tv+ e o que ele pede lá, {link, pede}, que o servidor acha pela busca do site (servidor/claro.js). */
const pedirNoClaro = ({ tipo, tmdb, titulo, original, ano }, sinal) => pedirAoServidor("GET", `claro/${CAMINHO[tipo]}/${tmdb}`, { params: { nome: titulo, original, ano }, sinal });
const pedirTop10 = (servico, sinal) => pedirAoServidor("GET", `top10/${servico}`, { sinal });
/** A sinopse em português que o servidor já tem ou, com os `artigos`, a que ele escreve. */
const pedirSinopse = async (titulo, artigos, sinal) => (await pedirAoServidor(artigos ? "POST" : "GET", `sinopses/${titulo}`, { corpo: artigos && { artigos }, sinal })).sinopse;

/**
 * As temporadas da API dos links pelo número que o TMDB dá a elas: um Map para os episódios de cada uma. Ela não diz número nenhum:
 * o da temporada vem do nome ("Season 2") ou do lugar dela, e o do episódio é o lugar na lista. A temporada que lá tem outra
 * quantidade pode estar contada de outro jeito, e fica de fora, menos a última: o episódio novo não chega às duas no mesmo dia.
 */
function temporadasDosLinks(seasons, porTemporada) {
  const comuns = seasons.filter(({ title }) => !/^(specials?|season 0)$/i.test(title));
  const numeros = comuns.map(({ title }) => Number(String(title).match(/^season (\d+)$/i)?.[1]));
  const achadas = comuns.map(({ episodes = [] }, i) => [numeros.every(Boolean) ? numeros[i] : porTemporada[i]?.[0], episodes]);
  const ultima = porTemporada.at(-1)?.[0];
  return new Map(achadas.filter(([n, episodes]) => n === ultima || porTemporada.some(([outra, quantos]) => outra === n && quantos === episodes.length)));
}

/** A estreia foi nesta semana, ou há no máximo `limite` dias, contada no relógio da pessoa. */
function acabouDeEstrear(estreia, limite = DIAS_DA_ESTREIA) {
  const dias = (Date.parse(hoje()) - Date.parse(estreia)) / (24 * 60 * 60 * 1000);
  return dias >= 0 && dias <= limite;
}

/** A série está na semana da estreia ou ainda soltando a primeira temporada. */
const estaEstreando = ({ first_air_date: estreia, next_episode_to_air: proximo }) => acabouDeEstrear(estreia, proximo?.season_number === 1 ? DIAS_DA_TEMPORADA : DIAS_DA_ESTREIA);

/**
 * Os streamings anotados na data em que um filme saiu em casa. A do Brasil vale na semana dela ou enquanto o onde assistir
 * estiver `calado`, sem saber de quase país nenhum; as dos outros países, só na estreia do filme e quando todas dizem o mesmo.
 */
function anotadosNoLancamento({ release_date: estreia, release_dates: datas }, calado) {
  const deUm = ({ release_dates: saidas }) => saidas
    .map((d) => ({ tipo: d.type, dia: d.release_date?.slice(0, 10), s: servicoPeloNome(d.note)?.s }))
    .filter(({ tipo, dia, s }) => EM_CASA.includes(tipo) && dia <= hoje() && DE_ESTREIA.has(s));
  const paises = datas?.results || [];
  const daqui = paises.filter((p) => p.iso_3166_1 === PAIS).flatMap(deUm).filter(({ dia }) => calado || acabouDeEstrear(dia));
  if (daqui.length || !calado || !acabouDeEstrear(estreia)) return daqui.map(({ s }) => s);
  const deFora = paises.map(deUm).filter((saidas) => saidas.length);
  const quais = new Set(deFora.flat().map(({ s }) => s));
  return deFora.length > 1 && quais.size === 1 ? [...quais] : [];
}

/** Os trabalhos de quem escreveu a obra que o título adapta, como o TMDB os credita. */
const DA_OBRA_ADAPTADA = /^(novel|book|comic book|graphic novel|short story|theatre play|poem|opera|musical|author|original story)$/i;

/** O dia e a hora no relógio de quem usa o app. */
const noCelular = () => ({ dia: hoje(), hora: new Date().getHours() });

async function perguntarAoWikidata(consulta, sinal) {
  const resposta = await fetch(`${WIKIDATA}?${new URLSearchParams({ format: "json", query: consulta })}`, { signal: sinal });
  if (!resposta.ok) throw new ErroDaFonte("fora");
  return resposta.json();
}

export function fonteTmdb({ perguntar = perguntarAoServidor, noWikidata = perguntarAoWikidata, porLinks = pedirLinks, porClaro = pedirNoClaro, porEpisodios = pedirEpisodios, porSinopse = pedirSinopse, porTop10 = pedirTop10, lerArtigo, pausa = esperar, relogio = noCelular } = {}) {
  let provedores = null;

  async function pedir(caminho, params, sinal) {
    try {
      return await perguntar(caminho, params, sinal);
    } catch (erro) {
      // Pedidos demais de uma vez: um segundo de espera e uma nova tentativa bastam.
      if (erro.motivo !== "devagar") throw erro;
      await pausa(1200);
      return perguntar(caminho, params, sinal);
    }
  }

  const emIngles = new Map();
  /** O título com o nome em inglês, quando o TMDB não o tem em português e o original é de outro alfabeto: o "ドラえもん" é o Doraemon. */
  async function queSeLe(t, sinal) {
    if (!naoSeLe(t.titulo)) return t;
    if (!emIngles.has(t.id)) emIngles.set(t.id, pedir(`${CAMINHO[t.tipo]}/${t.tmdb}`, { language: INGLES }, sinal).then((item) => item.title || item.name));
    const nome = await emIngles.get(t.id).catch(() => (emIngles.delete(t.id), null));
    return nome ? { ...t, titulo: nome } : t;
  }
  const queSeLeem = (titulos, sinal) => Promise.all(titulos.map((t) => queSeLe(t, sinal)));

  /** Os títulos de uns ids ("filme-603"), como vêm nas listas do TMDB. O que ficou sem resposta não vem. */
  async function resumir(ids, { sinal } = {}) {
    const achados = await Promise.all(ids.map((id) => {
      const [tipo, numero] = id.split("-");
      return pedir(`${CAMINHO[tipo]}/${numero}`, { language: LINGUA }, sinal).then((item) => resumoDoItem(item, tipo), () => null);
    }));
    return queSeLeem(achados.filter(Boolean), sinal);
  }

  /**
   * Os nomes de quem fez o título, para a ficha: {direcao, elenco}. Em português, o TMDB deixa em japonês o dublador que ele só sabe em
   * inglês. O nome que nem assim se lê não diz nada a ninguém, e fica de fora. Com os de antes `sabidos`, não pergunta: vem sem nenhum.
   */
  async function osNomes(item, tipo, sinal, sabidos) {
    const listas = Object.entries(quemFez(item, tipo));
    const seLe = (nome) => nome && !naoSeLe(nome);
    const falta = listas.some(([lista, pessoas]) => pessoas.slice(0, NOMES_NA_FICHA[lista]).some((p) => !seLe(p.name)));
    if (falta && sabidos) return {};
    const la = falta && await pedir(`${CAMINHO[tipo]}/${item.id}`, { language: INGLES, append_to_response: "credits" }, sinal).catch(() => null);
    const emIngles = new Map(Object.values(quemFez(la || {}, tipo)).flat().map((p) => [p.id, p.name]));
    return Object.fromEntries(listas.map(([lista, pessoas]) => [
      lista, pessoas.map((p) => [p.name, emIngles.get(p.id)].find(seLe)).filter(Boolean).slice(0, NOMES_NA_FICHA[lista]),
    ]));
  }

  /**
   * Um dos outros da mesma história, com o que o sorteio e a prateleira da ficha usam: `em` são os streamings, `semOnde` é que nem para
   * alugar, e `sai` é o dia da estreia que ainda vem.
   */
  function naOrdemDeVer({ item, tipo }) {
    const { id, tmdb, titulo, ano, poster, estreia } = resumoDoItem(item, tipo);
    const onde = item["watch/providers"] && ondeNoBrasil(item["watch/providers"]);
    const em = onde ? ondeVer({ onde }).map((s) => s.s) : [];
    return {
      id, tmdb, tipo, titulo, ano, poster,
      ...(ehCurta({ tipo, item }) && { duracao: item.runtime }), ...(em.length && { em }), ...(onde && semLugar({ onde }) && { semOnde: true }),
      ...(estreia > hoje() && { sai: estreia }),
    };
  }

  /**
   * Quantos minutos tem um filme, pela ficha principal dele no TMDB. A tradução para o Brasil tem outra duração, a que alguém digitou, e
   * uma em cada quarenta está errada. Zero é que a principal não diz; null, que não houve resposta.
   */
  const duracaoCerta = (numero, sinal) => pedir(`movie/${numero}`, { language: INGLES }, sinal).then(({ runtime }) => runtime || 0, () => null);

  /** Pergunta de um dos outros da saga. São dezenas: só do que não pode durar tão pouco a duração é conferida. */
  async function pedirDaSaga(caminho, params, sinal) {
    const item = await pedir(caminho, params, sinal);
    const [, numero] = caminho.match(/^movie\/(\d+)$/) || [];
    return numero && item.runtime > 0 && item.runtime <= SO_AS_HORAS ? { ...item, runtime: (await duracaoCerta(numero, sinal)) || item.runtime } : item;
  }

  const montarSaga = criarSagas({ pedir: pedirDaSaga, resumir: naOrdemDeVer, lingua: LINGUA });
  /** A ordem inteira de um título, no formato do saga.js. O nome em inglês só entra aqui: a conta é com os do TMDB. */
  async function sagaDe({ tipo, tmdb }, sinal) {
    const { antes, depois, ...comoE } = await montarSaga(await pedirDaSaga(`${CAMINHO[tipo]}/${tmdb}`, { language: LINGUA }, sinal), tipo, sinal);
    return { antes: await queSeLeem(antes, sinal), depois: await queSeLeem(depois, sinal), ...comoE };
  }

  /** Os serviços que o TMDB conhece no Brasil: cada um com os números dele, para pedir o catálogo, e o logo. */
  async function servicos() {
    provedores ??= (async () => {
      const respostas = await Promise.all(["movie", "tv"].map((lado) => pedir(`watch/providers/${lado}`, { language: LINGUA, watch_region: PAIS })));
      const juntos = new Map();
      for (const p of respostas.flatMap((r) => r.results || [])) {
        const servico = servicoPeloNome(p.provider_name);
        if (!servico) continue;
        const posicao = p.display_priorities?.[PAIS] ?? p.display_priority ?? 999;
        const antes = juntos.get(servico.s);
        if (!antes) juntos.set(servico.s, { ...servico, numeros: new Set([p.provider_id]), logo: p.logo_path, posicao, canal: Boolean(servico.canal) });
        else {
          antes.numeros.add(p.provider_id);
          // O logo e a posição são os do serviço em si, e não os do canal dentro de outro.
          if ((antes.canal && !servico.canal) || (antes.canal === Boolean(servico.canal) && posicao < antes.posicao))
            Object.assign(antes, { logo: p.logo_path, posicao, canal: Boolean(servico.canal) });
        }
      }
      // Primeiro os que o app conhece, na ordem dele, que é a do Brasil; depois o resto, na do TMDB.
      const daCasa = SERVICOS.map((s) => s.id);
      const lugar = ({ s }) => (daCasa.includes(s) ? daCasa.indexOf(s) : daCasa.length);
      return [...juntos.values()].sort((a, b) => lugar(a) - lugar(b) || a.posicao - b.posicao).map((s) => ({ ...s, numeros: [...s.numeros] }));
    })().catch((erro) => {
      provedores = null;
      throw erro;
    });
    return provedores;
  }

  /**
   * Os lugares de um `tipo` ("free" ou "subscription") numa resposta da API dos links, com o nome e o logo do TMDB e a página do título
   * em cada um. Na Pluto TV, às vezes ela manda para o Brasil a página da Alemanha: o catálogo de lá é outro, e o lugar não conta.
   */
  async function lugaresDosLinks(opcoes, tipo, paginas) {
    const daqui = opcoes.filter((o) => o.tipo === tipo).map((o) => NOS_LINKS[o.servico]).filter((s) => s && (s !== "pluto" || paginas[s]));
    const quais = new Set(daqui);
    const conhecidos = quais.size ? await servicos() : [];
    return [...quais].map((s) => {
      const { nome, logo } = conhecidos.find((c) => c.s === s) || dadosDoServico(s);
      return { s, nome, logo, link: paginas[s] };
    });
  }

  /**
   * O onde assistir de um título, pela resposta inteira dele. Na estreia o TMDB pode ainda não saber de quase país nenhum: vale
   * então o streaming da emissora da série, ou o anotado no lançamento do filme. Com muitos países respondidos e o Brasil não,
   * o título não veio para cá.
   */
  async function ondeEsta(item, tipo) {
    const lugares = item["watch/providers"];
    const onde = ondeNoBrasil(lugares);
    if (ondeVer({ onde }).length) return onde;
    const calado = semLugar({ onde }) && Object.keys(lugares?.results || {}).length < PAISES_QUE_BASTAM;
    const daEstreia = tipo === "filme" ? anotadosNoLancamento(item, calado)
      : calado && estaEstreando(item) ? dasEmissoras(item) : [];
    if (!daEstreia.length) return onde;
    const assinatura = (await servicos().catch(() => [])).filter((s) => daEstreia.includes(s.s)).map(({ s, nome, logo }) => ({ s, nome, logo }));
    return assinatura.length ? { ...onde, assinatura, pelaEstreia: true } : onde;
  }

  /**
   * O último episódio que saiu e o próximo, no dia em que sai algum: o TMDB só passa um episódio de próximo a último no dia
   * seguinte, e a data de cada um, na temporada, já diz quais saíram. Vazio é que vale o que ele disse.
   */
  async function pelasDatas({ id, networks, first_air_date: estreia, seasons = [], last_episode_to_air: ultimo, next_episode_to_air: proximo }, sinal) {
    const { dia, hora } = relogio();
    // Só o episódio da semana espera a noite: a temporada que estreia pode vir a qualquer hora, como a do Harry Potter no Natal.
    const esperaANoite = hora < NOITE_DA_HBO && proximo?.episode_number > 1 && dasEmissoras({ networks }).includes("hbomax");
    const jaSaiu = (oQue) => Boolean(oQue?.air_date) && (oQue.air_date < dia || (oQue.air_date === dia && !esperaANoite));
    const atrasado = proximo ? jaSaiu(proximo) : !ultimo && jaSaiu({ air_date: estreia });
    const temporada = atrasado && (proximo || seasons.findLast((s) => s.season_number && jaSaiu(s)))?.season_number;
    if (!temporada) return {};
    const { episodes = [] } = await pedir(`tv/${id}/season/${temporada}`, { language: LINGUA }, sinal);
    const oUltimo = episodes.findLast(jaSaiu);
    return oUltimo ? { last_episode_to_air: { ...oUltimo, season_number: temporada }, next_episode_to_air: episodes.find((e) => e.air_date && !jaSaiu(e)) } : {};
  }

  /** Os números do TMDB destes streamings, menos os das lojas. */
  const numerosDe = async (ids, tipo) => (ids.length ? (await servicos()).filter((s) => ids.includes(s.s)).flatMap((s) => s.numeros).filter((numero) => !LOJAS[tipo].includes(numero)) : []);

  /**
   * Uma página do catálogo de um lado (filme ou série), com as escolhas do `filtrar` da lista e a `nota` mínima. Os `ids` são os streamings
   * do app, e vazio é qualquer um; o que está também num dos `sem` não vem.
   */
  async function paginaDoCatalogo(tipo, { ids = [], sem = [], genero = [], anime, anos, ate, nota, ordem = "alta", pagina = 1 }, sinal) {
    const generos = [genero || []].flat();
    const doGenero = pedidoDoGenero(generos, tipo);
    const [numeros, menos] = await Promise.all([numerosDe(ids, tipo), numerosDe(sem, tipo)]);
    if (!doGenero || (ids.length && !numeros.length)) return { itens: [], paginas: 0, total: 0 };
    const estreia = tipo === "filme" ? "primary_release_date" : "first_air_date";
    const [de, fim] = anosDe(anos);
    const resposta = await pedir(`discover/${CAMINHO[tipo]}`, {
      language: LINGUA,
      include_adult: false,
      watch_region: PAIS,
      with_watch_providers: numeros.join("|"),
      without_watch_providers: menos.join("|"),
      with_watch_monetization_types: "flatrate|free|ads",
      ...doGenero,
      // Sem gênero escolhido, os programas de entrevista e os jornais ficam de fora: tomavam a frente das séries.
      without_genres: tipo === "serie" && !generos.length ? "10763,10767" : null,
      with_original_language: anime ? "ja" : null,
      sort_by: ORDENS[ordem][tipo],
      "vote_count.gte": ordem === "nota" ? 300 : ordem === "novos" ? 5 : nota ? VOTOS_QUE_VALEM : null,
      "vote_average.gte": nota || null,
      ...(ordem === "novos" && { [`${estreia}.lte`]: hoje() }),
      ...(anos && { [`${estreia}.gte`]: `${String(de).padStart(4, "0")}-01-01`, [`${estreia}.lte`]: `${fim}-12-31` }),
      ...(ate && { "with_runtime.gte": 1, "with_runtime.lte": ate }),
      page: pagina,
    }, sinal);
    const itens = await queSeLeem((resposta.results || []).map((i) => resumoDoItem(i, tipo)), sinal);
    return { itens, paginas: Math.min(500, resposta.total_pages || 0), total: resposta.total_results || 0 };
  }

  /** Filmes e séries juntos numa lista só, na mesma ordem que cada lado pediu. */
  function intercalar(ordem, ...lados) {
    const criterio = { alta: (t) => t.popularidade, nota: (t) => t.nota || 0, novos: (t) => t.estreia };
    const valor = criterio[ordem];
    return lados.flat().sort((a, b) => (valor(b) > valor(a) ? 1 : valor(b) < valor(a) ? -1 : 0));
  }

  /** O que o TMDB acha com este nome, {itens, pessoas, temMais}: os títulos, de um `tipo` só quando vem um, e as pessoas à parte. */
  async function comEsteNome(texto, { sinal, pagina = 1, tipo = "" } = {}) {
    const pedido = { query: texto, language: LINGUA, include_adult: false, page: pagina };
    const [tudo, soDoTipo] = await Promise.all([pagina === 1 || !tipo ? pedir("search/multi", pedido, sinal) : {}, tipo && pedir(`search/${CAMINHO[tipo]}`, pedido, sinal)]);
    const { results: doTipo = [], total_pages: paginas = 0 } = soDoTipo || tudo;
    const itens = doTipo.map((i) => [i, { movie: "filme", tv: "serie" }[i.media_type] || tipo]).filter(([, qual]) => qual);
    return { itens: itens.map(([i, qual]) => resumoDoItem(i, qual)), pessoas: pessoasAchadas(tudo.results || [], texto), temMais: pagina < paginas };
  }

  return {
    nome: "tmdb",
    /** Responde na hora e sem custo: as telas podem perguntar sozinhas, sem esperar um toque. */
    automatica: true,
    fichasDesde: FICHAS_DESDE,
    servicos,
    resumir,

    /** O Top 10 que um streaming publica, {filmes, series, em}, com o `lugar` de cada título, que o servidor guarda (servidor/top10.js). */
    top10: (servico, { sinal } = {}) => porTop10(servico, sinal),

    /**
     * Uma página dos títulos com o nome digitado, {itens, pessoas, temMais}, com quem mais tem esse nome. "Filmes do Batman" também
     * procura só o "Batman", entre os filmes. O TMDB não procura dentro de um streaming: onde cada um está vem do ondeAssistir. Os que só o
     * app chama assim vêm na frente da primeira.
     */
    async buscar(texto, { sinal, pagina = 1 } = {}) {
      const { nome, tipo } = quemEla(texto);
      const [comTudo, soONome, soDaqui] = await Promise.all([
        comEsteNome(texto, { sinal, pagina }), tipo ? comEsteNome(nome, { sinal, pagina, tipo }) : null,
        resumir(pagina === 1 ? achadosPeloNome(texto) : [], { sinal }),
      ]);
      const semRepetir = (titulos, os) => titulos.filter((t) => !os.some(({ id }) => id === t.id));
      const itens = [...comTudo.itens.filter((t) => !tipo || t.tipo === tipo), ...semRepetir(soONome?.itens || [], comTudo.itens)];
      return {
        itens: [...semRepetir(soDaqui, itens), ...(await queSeLeem(itens, sinal))],
        pessoas: (soONome || comTudo).pessoas, temMais: comTudo.temMais || Boolean(soONome?.temMais),
      };
    },

    /**
     * De quem é o nome que ela escreveu, pelo que o `buscar` respondeu para ele: {pessoa, tipo, outras}. A `pessoa` vem quando o texto é
     * mais nome de gente do que de título, também com uma letra errada; o `tipo`, quando ela pede só os filmes ou só as séries; e as
     * `outras` são as que vale oferecer.
     */
    async deQuem(texto, resposta, { sinal } = {}) {
      const { nome, tipo } = quemEla(texto);
      const pessoa = deQuemE(nome, resposta);
      const outras = paraOferecer(nome, resposta);
      if (!podeEstarErrado(nome, resposta)) return { pessoa, tipo, outras };
      const respostas = await Promise.all(pedacosDe(nome).map((query) => pedir("search/person", { query, language: LINGUA, include_adult: false }, sinal)));
      const parecida = oMaisParecido(nome, respostas.flatMap((r) => pessoasAchadas(r.results || [], nome)));
      // Com um título conhecido na resposta, o TMDB também entendeu o nome errado, e quem escolhe é ela.
      if (parecida && temConhecido(resposta.itens)) return { pessoa: null, tipo, outras: [parecida] };
      return { pessoa: parecida || pessoa, tipo, outras };
    },

    /**
     * Os filmes e as séries que uma pessoa fez, do mais visto ao menos visto. O que quase ninguém viu e só tem nome em outro alfabeto fica
     * de fora: cada nome desses custaria uma pergunta.
     */
    async trabalhos({ id }, { sinal } = {}) {
      const creditos = trabalhosDe(await pedir(`person/${id}`, { language: LINGUA, append_to_response: "combined_credits" }, sinal));
      const titulos = creditos.map((c) => resumoDoItem(c, c.media_type === "movie" ? "filme" : "serie"));
      return queSeLeem(titulos.filter((t) => t.titulo && (t.votos >= VOTOS_QUE_VALEM || !naoSeLe(t.titulo))), sinal);
    },

    async ondeAssistir({ tipo, tmdb }, { sinal } = {}) {
      return ondeEsta(await pedir(`${CAMINHO[tipo]}/${tmdb}`, { append_to_response: `watch/providers${tipo === "filme" ? ",release_dates" : ""}` }, sinal), tipo);
    },

    /**
     * A ficha inteira de um título; com os parecidos, só para quem vai mostrá-los. Na conferência da lista (`soConfere`), o que ele já diz
     * e custaria outra pergunta não vem, e continua valendo o de antes (comAFichaNova, em ficha_nova.js). Na estreia, que é quando a ficha
     * mais muda, tudo é perguntado.
     */
    async detalhar({ id, titulo, duracao, sinopse, estreia, completo, ondeEm }, { sinal, comParecidos, soConfere } = {}) {
      const [tipo, numero] = id.split("-");
      if (!CAMINHO[tipo] || !/^\d+$/.test(numero || "")) throw new ErroDaFonte("sumiu");
      const filme = tipo === "filme";
      const jaTem = soConfere && completo && ondeEm >= FICHAS_DESDE && !naEstreia({ estreia });
      const [item, minutos] = await Promise.all([pedir(`${CAMINHO[tipo]}/${numero}`, {
        language: LINGUA,
        append_to_response: `watch/providers,videos,credits,${comParecidos ? "recommendations," : ""}external_ids,${filme ? "release_dates" : `content_ratings,keywords,${UM_COMUM}`}`,
        include_video_language: "pt,en",
      }, sinal), filme && !(jaTem && duracao) && duracaoCerta(numero, sinal)]);
      // A da tradução só vale quando a principal não diz nenhuma. Sem resposta, fica por saber: na lista, a errada passaria por conferida.
      if (filme && minutos !== 0) item.runtime = minutos;
      // Sem a resposta da temporada, a ficha vale com o que o TMDB disse.
      if (tipo === "serie") Object.assign(item, await pelasDatas(item, sinal).catch(() => ({})));
      const crua = fichaDoItem(item, tipo);
      const comNome = jaTem && naoSeLe(crua.titulo) && !naoSeLe(titulo) ? { ...crua, titulo } : queSeLe(crua, sinal);
      const [ficha, nomes] = await Promise.all([comNome, osNomes(item, tipo, sinal, jaTem)]);
      Object.assign(ficha, nomes);
      if (comParecidos) {
        ficha.parecidos = await queSeLeem((item.recommendations?.results || [])
          .filter((i) => i.poster_path)
          .slice(0, 12)
          .map((i) => recomendado(i, tipo)), sinal);
      }
      ficha.onde = await ondeEsta(item, tipo);
      if (!ficha.sinopse && !(jaTem && sinopse)) {
        // Sem a do Brasil, serve a de Portugal; sem ela, a inglesa é melhor que nenhuma.
        const original = await pedir(`${CAMINHO[tipo]}/${numero}`, { language: INGLES, append_to_response: "translations" }, sinal).catch(() => null);
        const dePortugal = original?.translations?.translations?.find((t) => t.iso_639_1 === "pt" && t.data?.overview)?.data.overview;
        Object.assign(ficha, dePortugal ? { sinopse: dePortugal } : original?.overview && { sinopse: original.overview, sinopseEmIngles: true });
      }
      return ficha;
    },

    /**
     * A sinopse em português do título que o TMDB só tem em inglês, {texto, artigo}, com o endereço do artigo da Wikipédia de onde ela
     * saiu; null quando não há artigo que conte a história. Cada uma é escrita uma vez só: depois, o servidor já a tem.
     */
    async sinopse(t, { sinal } = {}) {
      const titulo = `${CAMINHO[t.tipo]}/${t.tmdb}`;
      let achada = await porSinopse(titulo, null, sinal);
      if (!achada) {
        const item = await pedir(titulo, { language: LINGUA, append_to_response: "credits,external_ids" }, sinal);
        const autores = (item.credits?.crew || []).filter((p) => DA_OBRA_ADAPTADA.test(p.job)).map((p) => p.name);
        const artigos = await artigosDe({ ...t, imdb: item.external_ids?.imdb_id, lingua: item.original_language, autores }, { noWikidata, ler: lerArtigo, sinal });
        achada = artigos.length ? await porSinopse(titulo, artigos, sinal) : null;
      }
      return achada?.texto ? achada : null;
    },

    /** Da série, só o que muda de um dia para o outro, o dia em que saiu o último episódio (`saiuEm`) e onde ele chega nesse dia (`noMesmoDia`). */
    async oQueSaiu({ tmdb }) {
      const item = await pedir(`tv/${tmdb}`, { language: LINGUA });
      Object.assign(item, await pelasDatas(item));
      return { ...oQueMuda(item), saiuEm: item.last_episode_to_air?.air_date, noMesmoDia: noMesmoDia(item) };
    },

    /** Os episódios de uma temporada, na ordem, também os que ainda vão sair: [{nome, minutos, estreia}, ...]. */
    async temporada({ tmdb }, qual, { sinal } = {}) {
      const { episodes = [] } = await pedir(`tv/${tmdb}/season/${qual}`, { language: LINGUA }, sinal);
      return episodes.map((e) => ({ nome: e.name || "", minutos: e.runtime || null, estreia: e.air_date || null }));
    },

    /** Desde quando vale a ordem que este app monta: a que foi guardada antes é conferida de novo. */
    sequenciasDesde: SAGAS_DESDE,

    /**
     * De cada título, os que é preciso ver antes dele, sem os opcionais: um Map de id para {antes, deNovo, inteiras}, como no saga.js. O
     * que ficou sem resposta não vem.
     */
    async sequencias(titulos, { sinal } = {}) {
      const respostas = await Promise.allSettled(titulos.filter((t) => t.tmdb).slice(0, SEQUENCIAS_POR_VEZ).map(async (t) => {
        const { antes, depois, ...comoE } = await sagaDe(t, sinal);
        return [t.id, { antes: antes.filter((outro) => !outro.opcional), ...comoE }];
      }));
      return new Map(respostas.filter((r) => r.status === "fulfilled").map((r) => r.value));
    },

    /** Tudo o que há da mesma história antes e depois de um título, na ordem, para a prateleira da ficha. O formato está no saga.js. */
    naOrdem: (t, { sinal } = {}) => sagaDe(t, sinal),

    /**
     * A página de cada título dentro dos streamings: um Map de id para {links, faltou}, com os links por quem abre o título
     * ({streaming: endereço}). Com `links`, a que o Wikidata não tem é pedida ao servidor, que gasta uma pergunta da API por
     * título; a mesma resposta diz onde ele está de graça (`deGraca`), em que assinaturas (`naAssinatura`) e o que mais ela sabe
     * de cada lugar (`porStreaming`), vale até `deGracaAte`, e o título com `semGratis` é perguntado só por isso. O que ficou sem
     * resposta vem com `faltou`: vale procurar de novo.
     */
    async paginas(titulos, { links = false, sinal } = {}) {
      const achadas = new Map(titulos.map((t) => [t.id, { links: {}, faltou: false }]));
      const guardar = (t, s, endereco) => {
        const pagina = t && s && paginaNoServico({ s }, endereco);
        if (pagina) achadas.get(t.id).links[s] ??= pagina;
      };
      const doItem = new Map(titulos.filter((t) => t.wikidata).map((t) => [t.wikidata, t]));
      if (doItem.size) {
        const lista = (prefixo, nomes) => [...nomes].map((n) => `${prefixo}:${n}`).join(" ");
        const resposta = await noWikidata(`SELECT ?item ?qual ?numero WHERE { VALUES ?item { ${lista("wd", doItem.keys())} } VALUES ?qual { ${lista("wdt", Object.keys(NO_WIKIDATA))} } ?item ?qual ?numero }`, sinal).catch((erro) => {
          if (!links) throw erro;
        });
        for (const { item, qual, numero } of resposta?.results?.bindings || []) {
          const [s, pagina] = NO_WIKIDATA[qual.value.split("/").pop()] || [];
          if (s) guardar(doItem.get(item.value.split("/").pop()), s, pagina(numero.value));
        }
      }
      /** Os streamings do título que a API cobre, com o nome que ela dá, e de que ainda não há a página. */
      const semPagina = (t) => Object.keys(NOS_LINKS).filter((nome) => t.em.some((s) => quemAbre(s) === NOS_LINKS[nome]) && !achadas.get(t.id).links[NOS_LINKS[nome]]);
      const faltam = links ? titulos.filter((t) => t.tmdb && (t.semGratis || semPagina(t).length)) : [];
      for (let i = 0; i < faltam.length; i += LINKS_POR_VEZ) await Promise.all(faltam.slice(i, i + LINKS_POR_VEZ).map(async (t) => {
        const achado = achadas.get(t.id);
        try {
          const falta = semPagina(t);
          // Do título que o TMDB não acha no Brasil, só a API diz onde ele está.
          const { opcoes, ate } = await porLinks(`${CAMINHO[t.tipo]}/${t.tmdb}`, falta.length || noTmdb(t.onde) ? falta : ["onde"], sinal, { estreia: naEstreia(t) });
          for (const { servico, link } of opcoes) guardar(t, NOS_LINKS[servico], link);
          const [deGraca, naAssinatura] = await Promise.all(["free", "subscription"].map((tipo) => lugaresDosLinks(opcoes, tipo, achado.links)));
          Object.assign(achado, { deGraca, naAssinatura, deGracaAte: ate, porStreaming: porStreaming(opcoes) });
        } catch {
          achado.faltou = true;
        }
      }));
      return achadas;
    },

    /**
     * A página do título no Claro tv+, que a API dos links não cobre, e o que é pago à parte para o ver lá, {link, pede}. O link é null
     * quando ele não está lá, ou está com outro nome.
     */
    async noClaro(t, { sinal } = {}) {
      const { link, pede } = await porClaro(t, sinal);
      return { link: paginaNoServico({ s: "claro" }, link), pede };
    },

    /**
     * Onde cada episódio de uma série passa por assinatura ou de graça: uma função que recebe {temporada, episodio} e devolve [{s,
     * link, video, deGraca}], a página dele em cada streaming e, quando há, o endereço que já o abre tocando (`video`).
     */
    async enderecosDosEpisodios(t, { sinal } = {}) {
      const { seasons = [] } = await porEpisodios(t.tmdb, sinal, { em: ondeVer(t).map(({ s }) => s).sort(), acabou: t.terminou });
      const temporadas = temporadasDosLinks(seasons, t.porTemporada || []);
      return ({ temporada, episodio }) => (temporadas.get(temporada)?.[episodio - 1]?.streamingOptions?.br || [])
        .filter(({ service, type, link }) => NOS_LINKS[service?.id] && ["subscription", "free"].includes(type) && /^https:/.test(link))
        .map(({ service, type, link, videoLink }) => ({ s: NOS_LINKS[service.id], link, video: videoLink || null, deGraca: type === "free" }));
    },

    /** Onde um filme passa por assinatura ou de graça, cada lugar como os do episódio. */
    async enderecosDoFilme(t, { sinal } = {}) {
      const { opcoes } = await porLinks(`movie/${t.tmdb}`, [], sinal, { video: true });
      return opcoes.filter(({ servico, tipo }) => NOS_LINKS[servico] && ["subscription", "free"].includes(tipo))
        .map(({ servico, link, video, tipo }) => ({ s: NOS_LINKS[servico], link, video: video || null, deGraca: tipo === "free" }));
    },

    /** O catálogo com as `escolhas` do paginaDoCatalogo. `tipo`: "tudo", "filme" ou "serie"; `ordem`: "alta", "nota" ou "novos". */
    async catalogo({ tipo = "tudo", ordem = "alta", pagina = 1, ...escolhas }, { sinal } = {}) {
      const lados = await Promise.all(
        (tipo === "tudo" ? ["filme", "serie"] : [tipo]).map((lado) => paginaDoCatalogo(lado, { ...escolhas, ordem, pagina }, sinal)),
      );
      return {
        itens: intercalar(ordem, ...lados.map((l) => l.itens)),
        temMais: lados.some((l) => pagina < l.paginas),
        total: lados.reduce((soma, l) => soma + l.total, 0),
      };
    },

    /**
     * Títulos para o gosto da pessoa: os que o TMDB recomenda a quem viu estes `titulos` (os palpiteiros do gosto.js). O recomendado por
     * mais de um pesa mais, o parecido com o que ela não gostou sai, e os que estão num streaming dela vêm na frente.
     */
    async sugerir({ titulos, meus, jaTem }, { sinal } = {}) {
      const respostas = await Promise.allSettled(titulos.filter((t) => t.tmdb).map(async (t) => {
        const { results } = await pedir(`${CAMINHO[t.tipo]}/${t.tmdb}/recommendations`, { language: LINGUA, page: 1 }, sinal);
        return results.map((i, lugar) => [recomendado(i, t.tipo), peso(t) * (2 - lugar / results.length)]);
      }));
      const falhou = respostas.find((r) => r.status === "rejected");
      if (falhou && respostas.every((r) => r.status === "rejected")) throw falhou.reason;
      const pontos = new Map();
      for (const [t, ponto] of respostas.flatMap((r) => r.value || []))
        if (t.poster && !jaTem(t)) pontos.set(t.id, { t, ponto: (pontos.get(t.id)?.ponto || 0) + ponto });
      const quais = [...pontos.values()].filter(({ ponto }) => ponto > 0).sort((a, b) => b.ponto - a.ponto).slice(0, PALPITES);
      const palpites = await queSeLeem(quais.map(({ t }) => t), sinal);
      await Promise.all(palpites.map(async (t) => (t.onde = await this.ondeAssistir(t, { sinal }).catch(() => null))));
      const nosMeus = (t) => ondeVer(t).some((s) => meus.includes(s.s));
      return [...palpites.filter(nosMeus), ...palpites.filter((t) => !nosMeus(t))];
    },

    /**
     * O catálogo inteiro com as escolhas do sorteio: quantos títulos tem, os mais vistos deles e `aoAcaso()`, que tira uma
     * página. Todo título tem a mesma chance: a página sai pelo número de um deles, contados os filmes e as séries juntos.
     */
    async catalogoInteiro(escolha, { sinal } = {}) {
      const lados = await Promise.all((escolha.tipo ? [escolha.tipo] : ["filme", "serie"]).map(async (tipo) => ({ tipo, ...(await paginaDoCatalogo(tipo, escolha, sinal)) })));
      const total = lados.reduce((soma, lado) => soma + lado.total, 0);
      return {
        total,
        itens: intercalar("alta", ...lados.map((lado) => lado.itens)),
        async aoAcaso({ sinal: agora, sorte = Math.random } = {}) {
          let numero = Math.floor(sorte() * total);
          let lado = lados[0];
          if (numero >= lado.total && lados.length > 1) {
            numero -= lado.total;
            lado = lados[1];
          }
          // O fim de um catálogo grande demais para o TMDB mostrar inteiro vem pela ordem contrária.
          const doFim = numero >= ATE_ONDE_MOSTRA;
          const pagina = 1 + Math.floor((doFim ? lado.total - 1 - numero : numero) / POR_PAGINA);
          if (pagina === 1 && !doFim) return lado.itens;
          return (await paginaDoCatalogo(lado.tipo, { ...escolha, pagina, ordem: doFim ? "baixa" : "alta" }, agora)).itens;
        },
      };
    },
  };
}
