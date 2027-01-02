/**
 * O Top 10 que cada streaming publica no Brasil, o dos filmes e o das séries. A ordem vem da API dos links (servidor/index.js), que dá os
 * dois numa pergunta só; o nome em português e a capa, do TMDB. As perguntas do mês são poucas e servem também para o Abrir: só se pergunta
 * quando alguém olha, e a resposta vale para todos por quase um dia.
 */

import { fonteTmdb } from "../publico/js/tmdb.js";
import { sobramPoucas } from "./cota.js";

export const TABELAS_DO_TOP_10 = ["CREATE TABLE IF NOT EXISTS top10 (servico TEXT PRIMARY KEY, listas TEXT NOT NULL, em INTEGER NOT NULL)"];

/** Um pouco menos que um dia: quem olha sempre na mesma hora encontra a lista nova. */
const VALIDADE = 20 * 60 * 60 * 1000;
const QUANTOS = 10;
/** Como a API chama cada lado, e a lista em que ele fica. */
const LADOS = { movie: ["filme", "filmes"], tv: ["serie", "series"] };

/** Os ids daqui ("filme-603"), na ordem dela, que junta os filmes e as séries numa lista só. O número de cada um é o lugar entre os do tipo dele. */
function osDez(resposta) {
  const listas = { filmes: [], series: [] };
  for (const { tmdbId } of Array.isArray(resposta) ? resposta : []) {
    const [, lado, numero] = String(tmdbId).match(/^(movie|tv)\/(\d{1,9})$/) || [];
    if (!lado) continue;
    const [tipo, lista] = LADOS[lado];
    const id = `${tipo}-${numero}`;
    if (listas[lista].length < QUANTOS && !listas[lista].includes(id)) listas[lista].push(id);
  }
  return listas;
}

/**
 * {filmes, series, em}: cada lista com os títulos como nos catálogos do TMDB e o `lugar` de cada um; vazia é o streaming que não publica uma.
 * `aosLinks` faz a pergunta à API, e `perguntar`, ao TMDB. Sem resposta nova, ou com poucas perguntas sobrando, vale a de antes, com a data
 * dela.
 */
export async function top10(banco, servico, { aosLinks, perguntar, agora = Date.now() }) {
  const linha = await banco.prepare("SELECT listas, em FROM top10 WHERE servico = ?1").bind(servico).first();
  const deAntes = linha && { ...JSON.parse(linha.listas), em: linha.em };
  if (deAntes && (deAntes.em > agora - VALIDADE || (await sobramPoucas(banco, agora)))) return deAntes;
  try {
    const { filmes, series } = osDez(await aosLinks());
    const titulos = await fonteTmdb({ perguntar }).resumir([...filmes, ...series]);
    if (filmes.length + series.length && !titulos.length) throw new Error("o TMDB não respondeu");
    const comLugar = (ids) => ids.flatMap((id, i) => titulos.filter((t) => t.id === id).map((t) => ({ ...t, lugar: i + 1 })));
    const listas = { filmes: comLugar(filmes), series: comLugar(series) };
    await banco.prepare("INSERT INTO top10 (servico, listas, em) VALUES (?1, ?2, ?3) ON CONFLICT (servico) DO UPDATE SET listas = excluded.listas, em = excluded.em").bind(servico, JSON.stringify(listas), agora).run();
    return { ...listas, em: agora };
  } catch (erro) {
    if (deAntes) return deAntes;
    throw erro;
  }
}
