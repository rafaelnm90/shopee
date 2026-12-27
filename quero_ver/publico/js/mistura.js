/**
 * A mistura, por este lado: quais séries de um tópico podem passar na TV um episódio atrás do outro, por que as outras ficam de
 * fora, e o sorteio da fila. Quem a faz andar é o servidor (servidor/mistura.js; README.md, Decisões do Rafael).
 */

import { andamento, daTemporada, episodiosDe, mesmoEpisodio, paraSortear, quemViu, sigla } from "./episodios.js";
import { ondeVer, sortear } from "./filtros.js";
import { assina, estado, temporadaDe } from "./nucleo.js";
import { dadosDoServico, noServico, quemAbre } from "./servicos.js";
import { tempoDe } from "./vendo.js";

/** Os streamings que o ajudante reconhece na Google TV (servidor/tv.js): em outro, ele não saberia que o episódio está passando. */
export const ABREM_NA_TV = ["netflix", "prime", "hbomax", "disney", "globoplay", "apple", "paramount", "crunchyroll", "mubi", "pluto"];

/** A fila acaba no que vier primeiro: ninguém vê mais que isto de uma vez, e cada episódio vai nela com os endereços dele. */
const MAIS_NA_FILA = 40;
const MAIS_TEMPO = 12 * 60 * 60_000;
/** Quanto esperar pelos endereços dos episódios de uma série. */
const ESPERA_DOS_ENDERECOS = 25_000;

/** Dos lugares em que um episódio está, os da pessoa. Primeiro o que não tem intervalos e o que já abre tocando. */
export const nosDela = (lugares) => lugares.filter(({ s }) => assina(s)).sort((a, b) => a.deGraca - b.deGraca || !a.video - !b.video);
/** Destes, os que a TV abre. */
const queServem = (lugares) => nosDela(lugares).filter(({ s }) => ABREM_NA_TV.includes(s));

/** "na Netflix", "na HBO Max e no Disney+". */
const emQuais = (lugares) => lugares.map(({ s, nome }) => noServico(s, nome)).join(", ").replace(/, ([^,]*)$/, " e $1");

/** Por que a série não entra, pelo que já se sabe dela sem perguntar a ninguém: {porque, nosAjustes}, este quando é lá que se resolve. Null é que ainda pode entrar. */
function porqueNao(t) {
  const { total, proximo } = andamento(t);
  if (!total) return { porque: "Ainda não tem episódio para ver." };
  if (!proximo) return { porque: "Você já viu tudo o que saiu." };
  const lugares = ondeVer(t);
  if (!lugares.length) return { porque: "Não está em nenhum streaming do Brasil agora." };
  const dela = lugares.filter(({ s }) => assina(s));
  if (!dela.length) return { porque: `Está ${emQuais(lugares)}, que você não acendeu nos seus streamings.`, nosAjustes: true };
  if (!dela.some((s) => ABREM_NA_TV.includes(quemAbre(s)))) return { porque: `Só está ${emQuais(dela)}, que ainda não sei abrir na TV.` };
  return t.tmdb ? null : { porque: "Não sei o endereço dos episódios dela." };
}

/**
 * Os episódios da série que podem passar, do próximo da pessoa em diante, cada um com o lugar em que abre: [{temporada, episodio,
 * lugar}]. O que o streaming não tem é pulado, mas na temporada que ele não tem inteira a série para: a história não pula. `abre`
 * é o que o enderecosDosEpisodios da fonte devolve.
 */
export function podemPassar(t, abre) {
  const todos = episodiosDe(t);
  const viu = quemViu(t);
  const lugarDe = (e) => queServem(abre(e))[0];
  const passam = [];
  for (const e of todos.slice(todos.findIndex((outro) => mesmoEpisodio(outro, andamento(t).proximo)))) {
    const lugar = lugarDe(e);
    if (!lugar && !daTemporada(t, e.temporada).some(lugarDe)) break;
    if (lugar && !viu(e)) passam.push({ ...e, lugar });
  }
  return passam;
}

/** Os que ela ainda não viu e podem passar, de qualquer temporada e já embaralhados: os da mistura de episódios aleatórios. */
export function podemSair(t, abre, sorte = Math.random) {
  const saem = paraSortear(t).map((e) => ({ ...e, lugar: queServem(abre(e))[0] })).filter((e) => e.lugar);
  for (let i = saem.length - 1; i > 0; i--) {
    const outro = Math.floor(sorte() * (i + 1));
    [saem[i], saem[outro]] = [saem[outro], saem[i]];
  }
  return saem;
}

/** Do motivo de a API dos links não ter respondido ao que dizer. */
const SEM_RESPOSTA = {
  cota: { porque: "As consultas grátis do mês aos links acabaram. Elas voltam sozinhas." },
  chave: { porque: "Falta a chave dos links diretos, que é quem diz o endereço dos episódios.", nosAjustes: true },
};

/** O que se sabe da série para a mistura: {t, naOrdem, soltos}, o que pode passar de cada jeito, ou {t, porque, nosAjustes}. */
export async function comoEntra(t) {
  const nao = porqueNao(t);
  if (nao) return { t, ...nao };
  try {
    const abre = await estado.fonte.enderecosDosEpisodios(t, { sinal: AbortSignal.timeout(ESPERA_DOS_ENDERECOS) });
    return { t, naOrdem: podemPassar(t, abre), soltos: podemSair(t, abre) };
  } catch (erro) {
    return { t, ...(SEM_RESPOSTA[erro.motivo] || { porque: "Não consegui perguntar onde estão os episódios. Volte e tente de novo." }) };
  }
}

/** Como a série de que já se sabe (comoEntra) entra nesta mistura, na ordem ou `aoAcaso`: {t, episodios} ou {t, porque, nosAjustes}. */
export function nestaMistura({ t, naOrdem, soltos, ...nao }, aoAcaso) {
  if (!naOrdem) return { t, ...nao };
  const episodios = aoAcaso ? soltos : naOrdem;
  if (episodios.length) return { t, episodios };
  return { t, porque: `Não achei ${aoAcaso ? "nenhum episódio dela" : sigla(t, andamento(t).proximo)} nos seus streamings.` };
}

/** Pede já o tempo dos episódios que cabem na fila: no toque em Começar, não dá para esperar por ele. */
export function pedirOsTempos(series) {
  const deCada = Math.ceil(MAIS_NA_FILA / series.length);
  for (const { t, episodios } of series) for (const temporada of new Set(episodios.slice(0, deCada).map((e) => e.temporada))) temporadaDe(t, temporada);
}

/**
 * Sorteia a fila: a cada vez uma das `series` ({t, episodios}), nunca a mesma de antes se há outra, e dela o episódio seguinte dos que
 * ela traz. Cada um sai do jeito que o servidor o recebe.
 */
export function sortearFila(series, { sorte } = {}) {
  const restam = new Map(series.map(({ t, episodios }) => [t, [...episodios]]));
  const sairam = new Set();
  const fila = [];
  for (let tempo = 0; fila.length < MAIS_NA_FILA && tempo < MAIS_TEMPO; tempo += fila.at(-1).ms) {
    const t = sortear([...restam.keys()].filter((outro) => restam.get(outro).length), sairam, { sorte });
    if (!t) break;
    const { lugar: { s, link, video, deGraca }, ...este } = restam.get(t).shift();
    fila.push({ id: t.id, ...este, ms: tempoDe(t, este, deGraca), nome: `${t.titulo} ${sigla(t, este)}`, servico: { s, nome: dadosDoServico(s).nome }, link, video });
  }
  return fila;
}
