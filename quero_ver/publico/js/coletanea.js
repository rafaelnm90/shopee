/**
 * O DVD que só junta episódios de uma série. O TMDB o conta como um filme e quase nunca tem a sinopse dele em português; o app o
 * reconhece pelo nome e pelo que o TMDB escreve em inglês, e a ficha diz o que ele é.
 */

import { normalizar, plural } from "./base.js";

/** "What's New, Scooby-Doo? Vol. 3: Halloween Boos and Clues" */
const VOLUME = /^(.+?)[\s,:;–-]+vol(?:ume|\.)?\s*(\d{1,2})\b/i;
/** O que o nome ou o texto de uma coletânea diz dela; num filme de verdade, "episodes" pode ser outra coisa. */
const DE_VIDEO = /\b(dvd|vhs|blu-ray|volume|vol|collection|compilation)\b|\bepisodes from (the|various|several|different|season)\b/i;
/** O filme que conta de novo os episódios de uma série não é uma coletânea deles. */
const CONTA_DE_NOVO = /\b(remakes?|recaps?|retell\w*|reimagin\w*|adapt\w*|clips)\b/i;

const POR_EXTENSO = ["two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen"];
/** "4 TV episodes", "three zombie-themed episodes": o número e as palavras entre ele e os episódios. */
const CONTA = new RegExp(`\\b(\\d{1,3}|${POR_EXTENSO.join("|")})\\s+((?:(?!(?:is|are|was|of|the|a|an|from|in|with)\\b)[\\w'’&-]+\\s+){0,5})episodes?\\b`, "gi");

/** Quantos episódios o texto diz que ela tem. Com mais de uma conta, com a dos que vêm a mais ou com o número da temporada, ninguém sabe o total. */
function quantosEpisodios(texto) {
  const contas = [...texto.matchAll(CONTA)];
  if (contas.length !== 1) return 0;
  const [{ index, 1: numero, 2: quais }] = contas;
  if (/\b(more|other|new|extra|bonus|main|lost|additional)\b/i.test(quais) || /\b(seasons?|series|volume|vol\.?)\s*$/i.test(texto.slice(0, index))) return 0;
  return Number(numero) || POR_EXTENSO.indexOf(numero.toLowerCase()) + 2;
}

/** O que dizer do título que é uma coletânea de episódios, ou vazio, se ele não é uma. Nos `titulos` conhecidos, procura a série de que ela saiu. */
export function coletanea({ tipo, titulo, original, sinopse, sinopseEmIngles }, titulos) {
  if (tipo !== "filme") return "";
  const texto = sinopseEmIngles ? sinopse : "";
  const nome = original || titulo;
  const [, comeco, volume] = nome.match(VOLUME) || [];
  const daSerie = comeco && [...titulos].find((s) => s.tipo === "serie" && [s.original, s.titulo].some((outro) => outro && normalizar(outro) === normalizar(comeco)));
  if (!daSerie && (!/\bepisodes\b/i.test(texto) || !DE_VIDEO.test(`${nome} ${texto}`) || CONTA_DE_NOVO.test(texto))) return "";
  const quantos = quantosEpisodios(texto);
  const episodios = quantos > 1 ? `com ${plural(quantos, "episódio", "episódios")}` : "de episódios";
  return daSerie ? `Volume ${volume} de uma coletânea ${episodios} de “${daSerie.titulo}”.` : `Uma coletânea ${episodios}.`;
}
