/**
 * A mistura, que para a pessoa é o Sorteio automático na TV: quais séries podem passar uma atrás da outra, por que as outras ficam de
 * fora, e o sorteio da fila. Quem a faz andar é o servidor (servidor/mistura.js; README.md, Decisões do Rafael).
 */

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

function embaralhar(lista, sorte = Math.random) {
  const outra = [...lista];
  for (let i = outra.length - 1; i > 0; i--) {
    const j = Math.floor(sorte() * (i + 1));
    [outra[i], outra[j]] = [outra[j], outra[i]];
  }
  return outra;
}

/**
 * De quais séries se sorteia: {series, de}, a `primeira`, que a pessoa já sorteou, na frente. Quando mais que MAIS_SERIES podem entrar,
 * vão só essas tantas, ao acaso, e o `de` diz entre quantas elas saíram.
 */
export function escolherSeries(todas, { primeira, aoAcaso, sorte } = {}) {
  const naFrente = (series) => (primeira ? [primeira, ...series.filter(({ id }) => id !== primeira.id)] : series);
  const podem = todas.filter((t) => !porqueNao(t, aoAcaso));
  return podem.length > MAIS_SERIES ? { series: naFrente(embaralhar(podem, sorte)).slice(0, MAIS_SERIES), de: podem.length } : { series: naFrente(todas), de: 0 };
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

/** Do motivo de a API dos links não ter respondido ao que dizer. */
const SEM_RESPOSTA = {
  cota: { porque: "As consultas grátis do mês aos links acabaram. Elas voltam sozinhas." },
  chave: { porque: "Falta a chave dos links diretos, que é quem diz o endereço dos episódios.", nosAjustes: true },
};

/** Pergunta onde abrem os episódios da série, e devolve o que pode passar de cada jeito, {naOrdem, soltos}, ou {porque, nosAjustes}. */
export async function comoEntra(t) {
  try {
    const abre = await estado.fonte.enderecosDosEpisodios(t, { sinal: AbortSignal.timeout(ESPERA_DOS_ENDERECOS) });
    return { naOrdem: podemPassar(t, abre), soltos: podemSair(t, abre) };
  } catch (erro) {
    return SEM_RESPOSTA[erro.motivo] || { porque: "Não consegui perguntar onde estão os episódios. Volte e tente de novo." };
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

/** Pede já o tempo dos episódios que cabem na fila: no toque em Começar, não dá para esperar por ele. */
export function pedirOsTempos(series) {
  const deCada = Math.ceil(MAIS_NA_FILA / series.length);
  for (const { t, episodios } of series) for (const temporada of new Set(episodios.slice(0, deCada).map((e) => e.temporada))) temporadaDe(t, temporada);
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
