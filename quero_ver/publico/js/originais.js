/**
 * As capas originais que vão junto com o app na versão do Claude, onde a página não mostra imagem de outro site: a pasta
 * `capas/`, que fica só no artifact, com um `lista.json` que diz de que obra é cada arquivo. O título que não está nela
 * aparece com a capa desenhada. No app instalado nada disto é usado: os cartazes vêm do TMDB.
 */

import { normalizar } from "./base.js";

const PASTA = new URL("../capas/", import.meta.url);
/** A lista da pessoa não espera mais que isto pelas capas. */
const ESPERA = 3000;

/** "filme|duna" → as obras com esse nome: {tipo, nomes: [o do Brasil, o original], ano, arquivo}. */
const obras = new Map();

export function conhecerCapas(lista) {
  obras.clear();
  for (const obra of lista)
    for (const nome of new Set(obra.nomes.map(normalizar))) {
      const chave = `${obra.tipo}|${nome}`;
      obras.set(chave, [...(obras.get(chave) || []), obra]);
    }
}

export async function lerCapas() {
  try {
    const resposta = await fetch(new URL("lista.json", PASTA), { signal: AbortSignal.timeout(ESPERA) });
    if (resposta.ok) conhecerCapas(await resposta.json());
  } catch {
    // Sem internet, ou sem a pasta: ficam as capas desenhadas.
  }
}

export const temOriginais = () => obras.size > 0;

function acharObra(t) {
  for (const nome of [t.titulo, t.original]) {
    const obra = nome && obras.get(`${t.tipo}|${normalizar(nome)}`)?.find((o) => !t.ano || Math.abs(o.ano - t.ano) <= 1);
    if (obra) return obra;
  }
  return null;
}

/** O endereço da capa original deste título, ou null. */
export function capaOriginal(t) {
  const obra = acharObra(t);
  return obra && new URL(obra.arquivo, PASTA).href;
}

/** O nome com que a obra saiu no Brasil: as pesquisas do Claude às vezes trazem o de Portugal. */
export function nomeNoBrasil(t) {
  const nomes = acharObra(t)?.nomes;
  return !nomes || nomes.some((nome) => normalizar(nome) === normalizar(t.titulo)) ? t.titulo : nomes[0];
}
