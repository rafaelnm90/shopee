/** A conta das perguntas feitas à API dos links: por dia, no último mês, e o que para de perguntar quando sobram poucas. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { TABELAS_DA_COTA, contarPergunta, sobramPoucas } from "../servidor/cota.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";

const UM_DIA = 24 * 60 * 60 * 1000;
const AGORA = Date.parse("2027-03-10T12:00:00-03:00");
const ha = (dias) => AGORA - dias * UM_DIA;

let banco;
beforeEach(async () => {
  banco = bancoDeMentira();
  for (const tabela of [...TABELAS_DA_COTA, "CREATE TABLE links (titulo TEXT PRIMARY KEY, opcoes TEXT NOT NULL, em INTEGER NOT NULL)"]) await banco.prepare(tabela).run();
});
const feitas = (quantas, em) => banco.prepare("INSERT INTO perguntas (dia, quantas) VALUES (?1, ?2)").bind(new Date(em).toISOString().slice(0, 10), quantas).run();

test("cada pergunta entra na conta do dia dela, em Brasília", async () => {
  const noite = Date.parse("2027-03-09T22:00:00-03:00");
  for (const em of [noite, noite, noite + 3 * 60 * 60 * 1000]) await contarPergunta(banco, em);
  assert.deepEqual((await banco.prepare("SELECT dia, quantas FROM perguntas ORDER BY dia").all()).results.map(({ dia, quantas }) => [dia, quantas]), [["2027-03-09", 2], ["2027-03-10", 1]]);
});

test("sobram poucas a partir de oitocentas no último mês, e as mais velhas não contam", async () => {
  assert.equal(await sobramPoucas(banco, AGORA), false);
  await feitas(700, ha(31));
  await feitas(500, ha(29));
  await feitas(299, ha(3));
  assert.equal(await sobramPoucas(banco, AGORA), false);
  await contarPergunta(banco, AGORA);
  assert.equal(await sobramPoucas(banco, AGORA), true);
  assert.equal(await sobramPoucas(banco, AGORA + 2 * UM_DIA), false, "as de há um mês saíram da conta");
});

test("do tempo em que ninguém contava, cada resposta guardada vale por uma", async () => {
  const [antes, depois] = [Date.UTC(2027, 0, 1, 12), Date.UTC(2027, 0, 20, 12)];
  const guardar = (i, em) => banco.prepare("INSERT INTO links (titulo, opcoes, em) VALUES (?1, '[]', ?2)").bind(`movie/${i}`, em).run();
  for (let i = 0; i < 500; i++) await guardar(i, antes);
  for (let i = 500; i < 900; i++) await guardar(i, depois);
  await feitas(299, depois);
  assert.equal(await sobramPoucas(banco, depois), false, "as guardadas depois já estão na conta dos dias");
  await contarPergunta(banco, depois + UM_DIA);
  assert.equal(await sobramPoucas(banco, depois + UM_DIA), true);
  assert.equal(await sobramPoucas(banco, antes + 31 * UM_DIA), false);
});
