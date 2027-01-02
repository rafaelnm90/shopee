/** O Top 10 que cada streaming publica: a ordem da API dos links, o nome e a capa do TMDB, e por quanto tempo a lista vale. */
import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";

import { TABELAS_DA_COTA } from "../servidor/cota.js";
import { TABELAS_DO_TOP_10, top10 } from "../servidor/top10.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";

const UMA_HORA = 60 * 60 * 1000;
const OITO = Date.UTC(2027, 0, 2, 11);
const NOMES = { "movie/603": "Matrix", "movie/438631": "Duna", "movie/693134": "Duna: Parte Dois", "tv/70523": "Dark", "tv/76331": "Succession", "tv/240411": "\u30c0\u30f3\u30c0\u30c0\u30f3" };

let banco;
let perguntas;
async function bancoNovo() {
  banco = bancoDeMentira();
  for (const tabela of [...TABELAS_DO_TOP_10, ...TABELAS_DA_COTA, "CREATE TABLE links (titulo TEXT, opcoes TEXT, em INTEGER)"]) await banco.prepare(tabela).run();
}
beforeEach(async () => {
  await bancoNovo();
  perguntas = [];
});

const perguntar = async (caminho, { language }) => {
  perguntas.push(caminho);
  if (!NOMES[caminho]) throw new Error("sumiu");
  const nome = language === "en-US" ? "Dan Da Dan" : NOMES[caminho];
  return { id: Number(caminho.split("/")[1]), title: nome, name: nome, poster_path: "/capa.jpg", release_date: "2021-09-16", first_air_date: "2021-09-16" };
};
const daApi = (...ids) => ids.map((tmdbId) => ({ tmdbId, showType: tmdbId.startsWith("tv") ? "series" : "movie" }));
/** A lista, com `aosLinks` no lugar da API: só os nomes e os lugares, e a hora dela. */
async function pedir(aosLinks, agora = OITO, mais = {}) {
  const { filmes, series, em } = await top10(banco, "hbomax", { aosLinks, perguntar, agora, ...mais });
  const dito = (lista) => lista.map(({ lugar, titulo }) => `${lugar} ${titulo}`);
  return { filmes: dito(filmes), series: dito(series), em };
}

test("os filmes e as séries, que vêm juntos, cada um no lugar que tem entre os do tipo dele", async () => {
  const lista = await pedir(async () => daApi("tv/76331", "movie/693134", "tv/70523", "movie/438631"));
  assert.deepEqual(lista, { filmes: ["1 Duna: Parte Dois", "2 Duna"], series: ["1 Succession", "2 Dark"], em: OITO });
  const [duna] = (await top10(banco, "hbomax", { agora: OITO })).filmes;
  assert.deepEqual([duna.id, duna.tipo, duna.ano, duna.poster], ["filme-693134", "filme", 2021, "/capa.jpg"], "a caixinha sai daqui, sem outra pergunta");
});

test("do que a API manda só entra título, uma vez cada, e no máximo dez; o que o TMDB não tem deixa o lugar dele vazio", async () => {
  const estranhos = [{}, { tmdbId: null }, { tmdbId: "person/7" }, { tmdbId: "movie/x" }, { tmdbId: "movie/1234567890" }];
  assert.deepEqual((await pedir(async () => [...estranhos, ...daApi("movie/438631", "movie/999", "movie/438631", "movie/603")])).filmes, ["1 Duna", "3 Matrix"]);
  const muitos = Array.from({ length: 15 }, (_, i) => `movie/${9000 + i}`);
  perguntas = [];
  await pedir(async () => daApi(...muitos, "tv/70523"), OITO + 21 * UMA_HORA);
  assert.deepEqual(perguntas, [...muitos.slice(0, 10), "tv/70523"]);
  for (const nada of [{}, null, "texto"]) {
    await bancoNovo();
    assert.deepEqual(await pedir(async () => nada), { filmes: [], series: [], em: OITO }, "quem não publica um Top 10");
  }
});

test("o nome que o TMDB só tem em outro alfabeto vem em inglês", async () => {
  assert.deepEqual((await pedir(async () => daApi("tv/240411"))).series, ["1 Dan Da Dan"]);
});

test("a lista vale por quase um dia, e a que não veio deixa a de antes, com a data dela", async () => {
  const primeira = await pedir(async () => daApi("movie/438631"));
  assert.deepEqual(await pedir(async () => daApi("movie/603"), OITO + 19 * UMA_HORA), primeira);
  const depois = OITO + 20 * UMA_HORA;
  const caiu = async () => { throw new Error("fora"); };
  assert.deepEqual(await pedir(caiu, depois), primeira);
  assert.deepEqual(await pedir(async () => daApi("movie/603"), depois, { perguntar: caiu }), primeira, "sem o TMDB, a ordem sozinha não serve");
  assert.deepEqual(await pedir(async () => daApi("movie/603"), depois), { filmes: ["1 Matrix"], series: [], em: depois });
  assert.deepEqual(await pedir(async () => daApi("movie/438631"), depois + UMA_HORA), { filmes: ["1 Matrix"], series: [], em: depois });
});

test("com poucas perguntas sobrando no mês, a lista de antes continua valendo, e só a que nunca veio é pedida", async () => {
  const primeira = await pedir(async () => daApi("movie/438631"));
  await banco.prepare("INSERT INTO perguntas (dia, quantas) VALUES ('2027-01-02', 800)").run();
  const amanha = OITO + 30 * UMA_HORA;
  assert.deepEqual(await pedir(async () => daApi("movie/603"), amanha), primeira);
  await banco.prepare("DELETE FROM top10").run();
  assert.deepEqual((await pedir(async () => daApi("movie/603"), amanha)).filmes, ["1 Matrix"]);
});

test("sem lista nenhuma guardada, a falha é contada a quem pediu", async () => {
  await assert.rejects(pedir(async () => { throw new Error("cota"); }), /cota/);
  await assert.rejects(pedir(async () => daApi("movie/999")), /TMDB/);
  assert.equal(await banco.prepare("SELECT * FROM top10").first(), null);
});
