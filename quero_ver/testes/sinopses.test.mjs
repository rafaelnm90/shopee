/** A sinopse em português: o que o app lê na Wikipédia, e o que o servidor pede à IA, confere e guarda. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { artigosDe, trechoDo } from "../publico/js/wikipedia.js";
import { TABELAS_DAS_SINOPSES, escreverSinopse, sinopseGuardada } from "../servidor/sinopses.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";

const COMECO = "A Casa do Relógio é uma série de televisão.";
const HISTORIA = "Uma relojoeira herda uma casa em que nenhum relógio anda. Toda noite, um deles volta a bater, e alguém da vila some.";
const FINAL = "No último episódio, a relojoeira descobre que ela é o relógio.";
const parte = (nome, texto, sinais = "==") => `\n\n\n${sinais} ${nome} ${sinais}\n${texto}`;

test("do artigo vão o começo dele e o da história, com o nome que ela tiver, e nada das outras partes", () => {
  for (const nome of ["Enredo", "Sinopse", "Premissa", "História", "Enredo e personagens", "Formato", "Plot", "Plot summary", "Synopsis", "Premise", "Series overview", "Story", "Plot and setting", "Format"])
    assert.deepEqual(trechoDo(COMECO + parte("Elenco", "Fulano, Sicrano.") + parte(nome, HISTORIA) + parte("Recepção", "Ganhou prêmios.")), { texto: `${COMECO}\n\n${HISTORIA}`, temHistoria: true }, nome);
  assert.deepEqual(trechoDo(COMECO + parte("Enredo", "") + parte("Primeira temporada", HISTORIA, "===") + parte("Elenco", "Fulano.")).texto, `${COMECO}\n\n${HISTORIA}`, "a história pode estar repartida");
  for (const outra of ["Elenco", "Produção", "Historiografia", "Plotagem", "Home media format", "Awards and format wars", "Reception"])
    assert.deepEqual(trechoDo(COMECO.repeat(3) + parte(outra, HISTORIA)), { texto: COMECO.repeat(3), temHistoria: false }, outra);
  assert.equal(trechoDo(COMECO), null, "tão curto, não conta nada");
  assert.equal(trechoDo(""), null);
});

test("da história comprida vai só o começo, para o final não chegar nem à IA, e nenhuma frase vai cortada", () => {
  const curta = trechoDo(COMECO + parte("Enredo", `${HISTORIA} ${FINAL}`));
  assert.ok(curta.texto.endsWith(FINAL), "a história curta vai inteira");
  for (const vezes of [12, 30, 200]) {
    const { texto } = trechoDo(`${COMECO} `.repeat(40) + parte("Enredo", `${`${HISTORIA} `.repeat(vezes)}${FINAL}`));
    assert.doesNotMatch(texto, /último episódio/, `${vezes} vezes`);
    assert.ok(texto.length > 1000 && texto.length <= 600 + 2 + 2500, `${texto.length} letras`);
    assert.match(texto, /(anda|some)\.$/);
    for (const pedaco of texto.split("\n\n")) assert.match(pedaco, /\.$/);
  }
});

test("os artigos: o português primeiro, e o inglês só quando ele não conta a história", async () => {
  const [pt, en] = ["https://pt.wikipedia.org/wiki/A_Casa_do_Rel%C3%B3gio", "https://en.wikipedia.org/wiki/The_Clock_House"];
  const comHistoria = COMECO + parte("Enredo", HISTORIA);
  const semHistoria = COMECO.repeat(3);
  const procurar = async (textos, enderecos = Object.keys(textos)) => {
    const lidos = [];
    const artigos = await artigosDe({ tipo: "serie", tmdb: 7 }, {
      noWikidata: async (consulta) => (assert.match(consulta, /wdt:P4983 "7"/), { results: { bindings: enderecos.map((value) => ({ artigo: { value } })) } }),
      ler: async (endereco) => (lidos.push(endereco), textos[endereco]),
    });
    return [lidos, artigos.map((a) => a.artigo)];
  };
  assert.deepEqual(await procurar({ [en]: comHistoria, [pt]: comHistoria }), [[pt], [pt]]);
  assert.deepEqual(await procurar({ [en]: comHistoria, [pt]: semHistoria }), [[pt, en], [en, pt]], "o que conta a história vai na frente");
  assert.deepEqual(await procurar({ [en]: semHistoria, [pt]: semHistoria }), [[pt, en], [pt, en]]);
  assert.deepEqual(await procurar({ [en]: comHistoria }), [[en], [en]]);
  assert.deepEqual(await procurar({ [en]: "" }), [[en], []]);
  assert.deepEqual(await procurar({}, ["https://es.wikipedia.org/wiki/La_casa", "https://pt.wikipedia.org.golpe.exemplo/wiki/A"]), [[], []]);
});

const TRECHO = { artigo: "https://pt.wikipedia.org/wiki/A_Casa_do_Rel%C3%B3gio", texto: `${COMECO}\n\n${HISTORIA}` };
const EM_INGLES = { artigo: "https://en.wikipedia.org/wiki/The_Clock_House", texto: "The Clock House is a television series. A watchmaker inherits a house in which no clock works." };
const SINOPSE = "Numa vila, uma relojoeira herda uma casa em que nenhum relógio anda. Toda noite um deles volta a bater, e alguém some.";
const UM_DIA = 86_400_000;
let banco;
let respostas;
let perguntas;
const ia = { run: async (_modelo, { messages }) => (perguntas.push(messages[1].content), { choices: [{ message: { content: await respostas.shift() } }] }) };

beforeEach(async () => {
  banco = bancoDeMentira();
  for (const tabela of TABELAS_DAS_SINOPSES) await banco.prepare(tabela).run();
  respostas = [];
  perguntas = [];
});

test("cada sinopse é escrita uma vez só, com o texto do artigo, e fica guardada com o endereço dele", async () => {
  respostas = [`"${SINOPSE}"\n`];
  assert.equal(await sinopseGuardada(banco, "tv/7"), null);
  const pronta = { texto: SINOPSE, artigo: TRECHO.artigo };
  assert.deepEqual(await escreverSinopse(banco, ia, "tv/7", { artigos: [TRECHO, EM_INGLES] }), pronta);
  assert.deepEqual(perguntas, [TRECHO.texto]);
  assert.deepEqual(await sinopseGuardada(banco, "tv/7"), pronta);
  assert.deepEqual(await escreverSinopse(banco, ia, "tv/7", { artigos: [EM_INGLES] }), pronta);
  assert.equal(perguntas.length, 1);
  assert.equal(await sinopseGuardada(banco, "movie/7"), null, "o filme de mesmo número é outro título");
});

test("o artigo que não conta a história passa a vez ao outro, e, sem nenhum, ninguém pergunta de novo por um mês", async () => {
  respostas = ["SEM HISTORIA", SINOPSE];
  assert.deepEqual(await escreverSinopse(banco, ia, "tv/7", { artigos: [TRECHO, EM_INGLES] }), { texto: SINOPSE, artigo: EM_INGLES.artigo });
  assert.deepEqual(perguntas, [TRECHO.texto, EM_INGLES.texto]);

  respostas = ["Sem história.", "**SEM HISTORIA**", SINOPSE];
  const agora = Date.now();
  const vazia = { texto: "", artigo: TRECHO.artigo };
  assert.deepEqual(await escreverSinopse(banco, ia, "tv/8", { artigos: [TRECHO, EM_INGLES] }, agora), vazia);
  assert.deepEqual(await escreverSinopse(banco, ia, "tv/8", { artigos: [TRECHO] }, agora + 29 * UM_DIA), vazia);
  assert.equal(respostas.length, 1);
  assert.equal(await sinopseGuardada(banco, "tv/8", agora + 31 * UM_DIA), null);
  assert.equal((await escreverSinopse(banco, ia, "tv/8", { artigos: [TRECHO] }, agora + 31 * UM_DIA)).texto, SINOPSE);
  assert.equal((await sinopseGuardada(banco, "tv/8", agora + 400 * UM_DIA)).texto, SINOPSE, "a escrita não vence");
});

test("a resposta da IA que não serve não é guardada, nem a que não chega", async (t) => {
  for (const ruim of ["", null, "Uma casa.", SINOPSE.repeat(9), "A watchmaker inherits the house of her uncle and finds out that all of the clocks in it are for the dead of the village."]) {
    respostas = [ruim];
    await assert.rejects(escreverSinopse(banco, ia, "tv/7", { artigos: [TRECHO] }), /não serve/, String(ruim).slice(0, 40));
  }
  await assert.rejects(escreverSinopse(banco, undefined, "tv/7", { artigos: [TRECHO] }));
  await assert.rejects(escreverSinopse(banco, { run: async () => { throw new Error("4006: you have used up your daily free allocation"); } }, "tv/7", { artigos: [TRECHO] }), /4006/);
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const calada = escreverSinopse(banco, { run: () => new Promise(() => {}) }, "tv/7", { artigos: [TRECHO] });
  await new Promise(setImmediate);
  t.mock.timers.tick(30_000);
  await assert.rejects(calada, /demorou/);
  assert.equal(await sinopseGuardada(banco, "tv/7"), null);
});

test("o pedido torto não chega à IA", async () => {
  for (const artigos of [undefined, "nada", [], [TRECHO, TRECHO, TRECHO], [null], [{ ...TRECHO, texto: "" }], [{ ...TRECHO, texto: 7 }], [{ ...TRECHO, texto: "x".repeat(4001) }], [{ ...TRECHO, artigo: "https://golpe.exemplo/wiki/A" }], [TRECHO, { texto: "só o texto" }]])
    assert.equal(await escreverSinopse(banco, ia, "tv/7", { artigos }), null, JSON.stringify(artigos)?.slice(0, 60));
  assert.equal(perguntas.length, 0);
});
