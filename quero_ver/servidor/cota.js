/**
 * As perguntas feitas à API dos links, contadas por dia. Ela dá mil por mês para tudo: as páginas do Abrir, os episódios que a TV passa, o
 * Top 10, as datas de saída e o áudio de cada streaming. Quando sobram poucas, o que pode esperar para de perguntar, e elas ficam para o
 * Abrir e para a TV.
 */

import { emBrasilia } from "./brasilia.js";

export const TABELAS_DA_COTA = ["CREATE TABLE IF NOT EXISTS perguntas (dia TEXT PRIMARY KEY, quantas INTEGER NOT NULL)"];

const UM_MES = 30 * 24 * 60 * 60 * 1000;
/** A partir de quantas feitas no último mês sobram poucas. */
const MUITAS = 800;
/** Antes desta conta, o que se sabe delas são as respostas guardadas: cada uma custou ao menos uma pergunta. */
const CONTA_DESDE = Date.UTC(2027, 0, 2, 13);

const oDia = (ms) => emBrasilia(ms).toISOString().slice(0, 10);

export const contarPergunta = (banco, agora = Date.now()) =>
  banco.prepare("INSERT INTO perguntas (dia, quantas) VALUES (?1, 1) ON CONFLICT (dia) DO UPDATE SET quantas = quantas + 1").bind(oDia(agora)).run();

export async function sobramPoucas(banco, agora = Date.now()) {
  const { quantas } = await banco.prepare(`
    SELECT (SELECT COALESCE(SUM(quantas), 0) FROM perguntas WHERE dia > ?1) + (SELECT COUNT(*) FROM links WHERE em > ?2 AND em < ?3) AS quantas`)
    .bind(oDia(agora - UM_MES), agora - UM_MES, CONTA_DESDE).first();
  return quantas >= MUITAS;
}
