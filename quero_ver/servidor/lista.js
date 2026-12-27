/** A lista da pessoa, para as partes do servidor que mexem nela sem esperar o app: o ajudante e os episódios novos. */

import { tituloConferido } from "../publico/js/titulo.js";

/**
 * Quanto a mudança daqui passa à frente da que está guardada, quando o relógio do celular está adiantado: mais do que o app soma com tudo
 * o que soube sozinho depois dela (guarda.js).
 */
const A_FRENTE = 1000;

/** O título com este id na tabela ("titulos/filme-603"), ou null. */
export async function lerItem(banco, id) {
  return JSON.parse((await banco.prepare("SELECT dados FROM itens WHERE id = ?1").bind(id).first())?.dados ?? "null");
}

/** O bastante de cada título da lista para o reconhecer na TV: [{id, tipo, titulo, original, duracao}]. */
export async function nomesDaLista(banco) {
  const campos = ["id", "tipo", "titulo", "original", "duracao"].map((campo) => `dados ->> '${campo}' AS ${campo}`).join(", ");
  return (await banco.prepare(`SELECT ${campos} FROM itens WHERE id LIKE 'titulos/%' AND dados <> 'null'`).all()).results;
}

/** Guarda um título como se a mudança viesse de um aparelho da pessoa: os outros a recebem na próxima troca. */
export async function guardarItem(banco, id, t, agora) {
  await banco.prepare(`
    INSERT INTO itens (id, dados, mudou, ordem) VALUES (?1, ?2, ?3, (SELECT COALESCE(MAX(ordem), 0) + 1 FROM itens))
    ON CONFLICT (id) DO UPDATE SET dados = excluded.dados, mudou = MAX(excluded.mudou, itens.mudou + ${A_FRENTE}), ordem = excluded.ordem`)
    .bind(id, JSON.stringify(t && tituloConferido(t)), agora).run();
}

/**
 * Guarda o que se soube de um título da lista, `t`, que veio da pessoa como `antes`. Vale menos que qualquer mudança dela: a que
 * chegou nesse meio-tempo fica, e a que ainda está num celular sem internet, feita depois da que está aqui, ganha desta.
 */
export async function atualizarItem(banco, id, antes, t) {
  const dados = JSON.stringify(tituloConferido(t));
  if (dados === antes) return;
  await banco.prepare("UPDATE itens SET dados = ?3, mudou = mudou + 1, ordem = (SELECT MAX(ordem) + 1 FROM itens) WHERE id = ?1 AND dados = ?2").bind(id, antes, dados).run();
}
