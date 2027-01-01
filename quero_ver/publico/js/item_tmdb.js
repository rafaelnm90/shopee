/**
 * O que a ordem de assistir (saga.js e anime.js) lê de um item do TMDB: os nomes, os gêneros, o dia da estreia e as temporadas. Nela, cada
 * título é {id, tipo, item}, com o `item` do TMDB.
 */

import { MENOR_FILME, hoje } from "./base.js";

const ANIMACAO = 16;
/** Documentário, reality, jornal e entrevista falam da história, mas não são ela. */
const FALAM_DELA = [99, 10764, 10763, 10767];
/** As palavras-chave "edited from tv series" e "compilation" do TMDB. */
const RESUMOS = [194008, 12197];
const UM_DIA = 24 * 60 * 60 * 1000;
/** Por quantos dias um título ainda está na estreia. */
const NA_ESTREIA = 30;

/* Os títulos. */

export const comoTitulo = (tipo) => (item) => ({ id: `${tipo}-${item.id}`, tipo, item });
export const semRepetir = (titulos) => [...new Map(titulos.map((t) => [t.id, t])).values()];
export const generosDe = (item) => item.genre_ids || (item.genres || []).map((g) => g.id);
export const ehAnime = (item) => item.original_language === "ja" && generosDe(item).includes(ANIMACAO);
export const falaDaHistoria = (item) => generosDe(item).some((g) => FALAM_DELA.includes(g));
/** Se este só junta episódios que a pessoa já viu na série, ou se é o disco de alguns deles. */
export const soJunta = ({ item }) => (item.keywords?.keywords || item.keywords?.results || []).some((k) => RESUMOS.includes(k.id));
export const ehCurta = ({ tipo, item }) => tipo === "filme" && item.runtime > 0 && item.runtime < MENOR_FILME;
/** Quem fez e quem passa, pelos números deles no TMDB. */
export const casasDe = ({ item }) => ["production_companies", "networks"].flatMap((quem) => (item[quem] || []).map(({ id }) => `${quem}-${id}`));
/** O nome original e o do Brasil. */
export const nomesDoItem = (item) => [item.original_name || item.original_title || "", item.name || item.title || ""];

/* As datas. */

export const estreiaDe = (item) => item.first_air_date || item.release_date || "";
export const pelaEstreia = (a, b) => estreiaDe(a.item).localeCompare(estreiaDe(b.item));
export const emDias = (dia) => Date.parse(`${dia}T12:00`) / UM_DIA;
export const depoisDe = (dia, dias) => hoje(new Date((emDias(dia) + dias) * UM_DIA));
/** Se o título ainda está na estreia, que é quando ele muda de lugar depressa, ou se ela ainda vem. */
export const naEstreia = ({ estreia }, dia = hoje()) => estreia > depoisDe(dia, -NA_ESTREIA);

/**
 * As temporadas de uma série que já começaram, na ordem: [{temporada, episodios, dia}]. A que o TMDB não data fica entre as vizinhas, pela
 * conta dos episódios; a que ele só anunciou não entra.
 */
export function temporadasDe({ seasons, first_air_date: estreia, last_episode_to_air: ultimo }) {
  let antes = 0;
  const comecou = (s) => s.season_number > 0 && s.episode_count && !(s.season_number > ultimo?.season_number);
  const todas = (seasons || []).filter(comecou).sort((a, b) => a.season_number - b.season_number).map((s, i) => {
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
