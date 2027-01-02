/**
 * A mistura, que para a pessoa é o Sorteio automático na TV: quais séries podem passar uma atrás da outra, por que as outras ficam de
 * fora, e o sorteio da fila. Quem a faz andar é o servidor (servidor/mistura.js; README.md, Decisões do Rafael).
 */

import { esperar } from "./base.js";
import { andamento, daTemporada, episodiosDe, mesmoEpisodio, paraSortear, quemViu, sigla } from "./episodios.js";
import { daParaVer, oQueFalta, ondeVer, sortear } from "./filtros.js";
import { assina, estado, naLista, pulou, temporadaDe } from "./nucleo.js";
import { dadosDoServico, noServico, quemAbre } from "./servicos.js";
import { soDoVideo, tempoDe } from "./vendo.js";

/** Os streamings que o ajudante reconhece na Google TV e na Fire TV (servidor/tv.js): em outro, ele não saberia que o episódio passa. */
export const ABREM_NA_TV = ["netflix", "prime", "hbomax", "disney", "globoplay", "apple", "paramount", "crunchyroll", "mubi", "pluto"];

/** A fila acaba no que vier primeiro: ninguém vê mais que isto de uma vez, e cada episódio vai nela com os endereços dele. */
const MAIS_NA_FILA = 40;
const MAIS_TEMPO = 12 * 60 * 60_000;
/** Quantas séries entram de cada vez: os endereços dos episódios de cada uma gastam uma consulta da cota do mês, e a lista tem dezenas. */
export const MAIS_SERIES = 15;
/** Quanto esperar pelos endereços dos episódios de uma série. */
const ESPERA_DOS_ENDERECOS = 25_000;
/** Com a pessoa já diante da TV: quanto esperar por quem falta responder, se estas tantas já podem passar, e pelo tempo dos episódios. */
const ESPERA_AS_OUTRAS = 6_000;
const JA_BASTAM = 3;
const ESPERA_OS_TEMPOS = 2_500;
const A_CADA = 100;

/** Dos lugares em que um episódio está, os da pessoa. Primeiro o que não tem intervalos e o que já abre tocando. */
export const nosDela = (lugares) => lugares.filter(({ s }) => assina(s)).sort((a, b) => a.deGraca - b.deGraca || !a.video - !b.video);
/** Destes, os que a TV abre. */
export const queATvAbre = (lugares) => nosDela(lugares).filter(({ s }) => ABREM_NA_TV.includes(s));

/** "na Netflix", "na HBO Max e no Disney+". */
const emQuais = (lugares) => lugares.map(({ s, nome }) => noServico(s, nome)).join(", ").replace(/, ([^,]*)$/, " e $1");

/** O que a pessoa tem para ver antes desta série, na ordem da franquia, se ela já pode ver: a lista e os streamings são os dela. */
const vemAntes = (t) => oQueFalta(t, { achar: naLista, pulou, serve: (f) => Boolean(naLista(f)) && daParaVer(f, estado.ajustes.meus) }).antes[0];

/**
 * Por que a série não entra, pelo que já se sabe dela sem perguntar a ninguém: {porque, nosAjustes}, este quando é lá que se resolve.
 * Null é que ainda pode entrar. Só ao acaso (`aoAcaso`) ela não espera quem vem antes dela na franquia.
 */
function porqueNao(t, aoAcaso) {
  const { total, proximo } = andamento(t);
  if (!total) return { porque: "Ainda não tem episódio para ver." };
  if (!proximo) return { porque: "Você já viu tudo o que saiu." };
  const lugares = ondeVer(t);
  if (!lugares.length) return { porque: "Não está em nenhum streaming do Brasil agora." };
  const dela = lugares.filter(({ s }) => assina(s));
  if (!dela.length) return { porque: `Está ${emQuais(lugares)}, que você não acendeu nos seus streamings.`, nosAjustes: true };
  if (!dela.some((s) => ABREM_NA_TV.includes(quemAbre(s)))) return { porque: `Só está ${emQuais(dela)}, que ainda não sei abrir na TV.` };
  if (!t.tmdb) return { porque: "Não sei o endereço dos episódios dela." };
  const antes = !aoAcaso && vemAntes(t);
  return antes ? { porque: `Antes dela vem ${antes.titulo}, que você ainda não viu.` } : null;
}

/** Se o título ainda pode entrar, pelo que se sabe dele sem perguntar a ninguém. O filme, que não tem episódio, nunca entra. */
export const podeEntrar = (t, aoAcaso) => !porqueNao(t, aoAcaso);

function embaralhar(lista, sorte = Math.random) {
  const outra = [...lista];
  for (let i = outra.length - 1; i > 0; i--) {
    const j = Math.floor(sorte() * (i + 1));
    [outra[i], outra[j]] = [outra[j], outra[i]];
  }
  return outra;
}

/**
 * De quais séries se sorteia: {series, de}. Quando mais que MAIS_SERIES podem entrar, vão só essas tantas, ao acaso, e o `de` diz entre
 * quantas elas saíram.
 */
export function escolherSeries(todas, { aoAcaso, sorte } = {}) {
  const podem = todas.filter((t) => !porqueNao(t, aoAcaso));
  return podem.length > MAIS_SERIES ? { series: embaralhar(podem, sorte).slice(0, MAIS_SERIES), de: podem.length } : { series: todas, de: 0 };
}

/**
 * Os episódios da série que podem passar, do próximo da pessoa em diante, cada um com o lugar em que abre: [{temporada, episodio,
 * lugar}]. O que o streaming não tem é pulado, mas na temporada que ele não tem inteira a série para: a história não pula. `abre`
 * é o que o enderecosDosEpisodios da fonte devolve.
 */
export function podemPassar(t, abre) {
  const todos = episodiosDe(t);
  const viu = quemViu(t);
  const lugarDe = (e) => queATvAbre(abre(e))[0];
  const passam = [];
  for (const e of todos.slice(todos.findIndex((outro) => mesmoEpisodio(outro, andamento(t).proximo)))) {
    const lugar = lugarDe(e);
    if (!lugar && !daTemporada(t, e.temporada).some(lugarDe)) break;
    if (lugar && !viu(e)) passam.push({ ...e, lugar });
  }
  return passam;
}

/** Os que ela ainda não viu e podem passar, de qualquer temporada e já embaralhados: os da mistura de episódios aleatórios. */
export const podemSair = (t, abre, sorte) =>
  embaralhar(paraSortear(t).map((e) => ({ ...e, lugar: queATvAbre(abre(e))[0] })).filter((e) => e.lugar), sorte);

/** O que da série pode passar, na ordem e ao acaso, sem o que a pessoa já viu dela até agora. O `abre` é como no podemPassar. */
const oQuePassa = (t, abre) => ({ t, abre, naOrdem: podemPassar(t, abre), soltos: podemSair(t, abre) });

/** Do motivo de a API dos links não ter respondido ao que dizer. */
const SEM_RESPOSTA = {
  cota: { porque: "As consultas grátis do mês aos links acabaram. Elas voltam sozinhas." },
  chave: { porque: "Falta a chave dos links diretos, que é quem diz o endereço dos episódios.", nosAjustes: true },
};

/**
 * Pergunta onde abrem os episódios da série, e devolve o que pode passar de cada jeito, {naOrdem, soltos}, ou {porque, nosAjustes,
 * falhou}, quando a resposta não veio: dali a pouco ela pode vir.
 */
export async function comoEntra(t) {
  try {
    return oQuePassa(t, await estado.fonte.enderecosDosEpisodios(t, { sinal: AbortSignal.timeout(ESPERA_DOS_ENDERECOS) }));
  } catch (erro) {
    return { falhou: true, ...(SEM_RESPOSTA[erro.motivo] || { porque: "Não consegui perguntar onde estão os episódios. Tente de novo." }) };
  }
}

/**
 * Como a série entra nesta mistura, na ordem ou `aoAcaso`: {t, episodios} ou {t, porque, nosAjustes}. Null é que falta a `resposta` do
 * comoEntra. Ao acaso, ela começa pelo `primeiro`, o episódio que a pessoa já sorteou, se ele pode passar.
 */
export function nestaMistura(t, { resposta, aoAcaso, primeiro } = {}) {
  const nao = porqueNao(t, aoAcaso) || (resposta?.porque && resposta);
  if (nao) return { t, ...nao };
  if (!resposta) return null;
  const episodios = aoAcaso ? resposta.soltos : resposta.naOrdem;
  if (!episodios.length) return { t, porque: `Não achei ${aoAcaso ? "nenhum episódio dela" : sigla(t, andamento(t).proximo)} nos seus streamings.` };
  const este = aoAcaso && primeiro && episodios.find((e) => mesmoEpisodio(e, primeiro));
  return { t, episodios: este ? [este, ...episodios.filter((e) => e !== este)] : episodios };
}

/** Pede o tempo dos episódios que cabem na fila, e diz se já se sabe o de todos. */
export function pedirOsTempos(series) {
  const deCada = Math.ceil(MAIS_NA_FILA / series.length);
  const quais = ({ episodios }) => [...new Set(episodios.slice(0, deCada).map((e) => e.temporada))];
  return series.flatMap((serie) => quais(serie).map((temporada) => temporadaDe(serie.t, temporada))).every(Boolean);
}

/**
 * Sorteia a fila: a cada vez uma das `series` ({t, episodios}), nunca a mesma de antes se há outra, e dela o episódio seguinte dos que
 * ela traz. A `primeira` é o id da que a pessoa já sorteou: estando entre elas, a fila começa por ela. Cada episódio sai do jeito que o
 * servidor o recebe.
 */
export function sortearFila(series, { primeira, sorte } = {}) {
  const restam = new Map(series.map(({ t, episodios }) => [t, [...episodios]]));
  const sairam = new Set();
  const fila = [];
  for (let tempo = 0; fila.length < MAIS_NA_FILA && tempo < MAIS_TEMPO; tempo += fila.at(-1).ms) {
    const comEpisodio = [...restam.keys()].filter((outro) => restam.get(outro).length);
    const comeca = fila.length ? [] : comEpisodio.filter(({ id }) => id === primeira);
    const t = sortear(comeca.length ? comeca : comEpisodio, sairam, { sorte });
    if (!t) break;
    const { lugar: { s, link, video, deGraca }, ...este } = restam.get(t).shift();
    const tempo = { ms: tempoDe(t, este, deGraca), ...soDoVideo(t, este, deGraca) };
    fila.push({ id: t.id, ...este, ...tempo, nome: `${t.titulo} ${sigla(t, este)}`, servico: { s, nome: dadosDoServico(s).nome }, link, video });
  }
  return fila;
}

/**
 * O sorteio automático que a pessoa está montando: destas `todas`, as séries que entram, o que os links responderam de cada uma e as
 * que ela apagou. Vale para o sorteio na ordem ou `aoAcaso`, e o `aoSaber`, de quem estiver olhando, é chamado a cada resposta.
 */
export function montarMistura(todas, { aoAcaso = false } = {}) {
  const { series: escolhidas, de } = escolherSeries(todas, { aoAcaso });
  const respostas = new Map();
  const perguntas = new Map();
  const apagadas = new Set();
  /** A que saiu no sorteio, {id, episodio}: a TV começa por ela. */
  let primeira = null;

  /** As que entram, ou não, como estão agora na lista, com a que saiu na frente. */
  function series() {
    const ids = new Set([...(primeira ? [primeira.id] : []), ...escolhidas.map(({ id }) => id)]);
    const daqui = [...ids].map((id) => estado.titulos.get(id)).filter(Boolean);
    return de ? daqui.slice(0, MAIS_SERIES) : daqui;
  }

  function comoFica(t) {
    const antes = respostas.get(t.id);
    // O que ela viu depois de a resposta chegar já não passa.
    if (antes?.abre && antes.t !== t) respostas.set(t.id, oQuePassa(t, antes.abre));
    return nestaMistura(t, { resposta: respostas.get(t.id), aoAcaso, primeiro: t.id === primeira?.id && primeira.episodio });
  }

  /** Pergunta pela série, se ela ainda pode entrar e ninguém sabe onde ela abre, e devolve como ela fica. */
  async function perguntar(t) {
    const antes = comoFica(t);
    if (!antes || antes.falhou) {
      if (!perguntas.has(t.id)) perguntas.set(t.id, comoEntra(t).then((resposta) => {
        respostas.set(t.id, resposta);
        perguntas.delete(t.id);
        mistura.aoSaber?.(t);
      }));
      await perguntas.get(t.id);
    }
    return comoFica(t);
  }
  const perguntarTodas = () => series().forEach(perguntar);
  /** Pergunta já pelas que faltam e pelo tempo dos episódios delas: no Vamos assistir, a pessoa pode apagar o celular logo depois. */
  async function adiantar() {
    const faltam = series().filter(({ id }) => !respostas.has(id));
    if (!faltam.length) return;
    await Promise.all(faltam.map(perguntar));
    pedirOsTempos(acesas());
  }

  const acesas = () => series().map(comoFica).filter((serie) => serie?.episodios && !apagadas.has(serie.t.id));

  /** A fila, com a TV já à espera: quem demora a responder fica de fora, se outras já bastam, e o episódio sem tempo leva o da série. */
  async function fila() {
    perguntarTodas();
    const asOutras = Date.now() + ESPERA_AS_OUTRAS;
    while (!series().every(comoFica) && (Date.now() < asOutras || acesas().length < JA_BASTAM)) await esperar(A_CADA);
    const entram = acesas();
    const osTempos = Date.now() + ESPERA_OS_TEMPOS;
    while (!pedirOsTempos(entram) && Date.now() < osTempos) await esperar(A_CADA);
    return sortearFila(entram, { primeira: primeira?.id });
  }

  /** Se ela pode sair no sorteio: nada do que já se sabe a deixa de fora, e a pessoa não a apagou. */
  function podeSair(t) {
    if (apagadas.has(t.id) || !podeEntrar(t, aoAcaso)) return false;
    const como = respostas.has(t.id) ? comoFica(t) : {};
    return !como.porque || como.falhou === true;
  }

  const mistura = {
    de, series, comoFica, perguntar, perguntarTodas, adiantar, podeSair, fila, aoSaber: null,
    primeira: () => primeira?.id,
    /** O `t` que saiu no sorteio, e o episódio dele quando é ao acaso. Null é que ainda não saiu nenhum. */
    comecarPor: (t, episodio) => (primeira = t && { id: t.id, episodio }),
    apagada: ({ id }) => apagadas.has(id),
    apagar: ({ id }, sim) => apagadas[sim ? "add" : "delete"](id),
  };
  return mistura;
}
