/** A sinopse em português: o que o app lê na Wikipédia, o que o servidor pede à IA, confere e guarda, e a frase das coletâneas. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { coletanea } from "../publico/js/coletanea.js";
import { artigosDe, trechoDo } from "../publico/js/wikipedia.js";
import { TABELAS_DAS_SINOPSES, escreverSinopse, sinopseGuardada } from "../servidor/sinopses.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";

const COMECO = "A Casa do Relógio é uma série de televisão.";
const HISTORIA = "Uma relojoeira herda uma casa em que nenhum relógio anda. Toda noite, um deles volta a bater, e alguém da vila some.";
const FINAL = "No último episódio, a relojoeira descobre que ela é o relógio.";
const parte = (nome, texto, sinais = "==") => `\n\n\n${sinais} ${nome} ${sinais}\n${texto}`;

test("do artigo vão o começo dele e o da história, com o nome que ela tiver, e nada das outras partes", () => {
  for (const nome of ["Enredo", "Sinopse", "Premissa", "História", "Enredo e personagens", "Formato", "Plot", "Plot summary", "Synopsis", "Premise", "Series overview", "Story", "Plot and setting", "Format",
    "Résumé", "Synopsis et détails", "Histoire", "L'histoire", "L’intrigue", "Argumento", "Sinopsis", "Trama", "Handlung", "Handlung und Figuren", "Inhalt", "あらすじ", "ストーリー"])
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

const COM_HISTORIA = COMECO + parte("Enredo", HISTORIA);
const SEM_HISTORIA = COMECO.repeat(3);
const artigo = (lingua, nome = "A") => `https://${lingua}.wikipedia.org/wiki/${nome}`;

/**
 * Procura os artigos de um título com um Wikidata de mentira: `peloNumero` são os endereços que ele liga à obra e `peloNome`, as
 * obras que a busca dele acha. Devolve o que foi lido, o que vai ao servidor e as consultas.
 */
async function procurar(textos, { peloNumero = Object.keys(textos), peloNome = [], ...t } = {}) {
  const [lidos, consultas] = [[], []];
  const comValor = (obra) => Object.fromEntries(Object.entries(obra).map(([campo, value]) => [campo, { value }]));
  const artigos = await artigosDe({ tipo: "serie", tmdb: 7, titulo: "A Casa do Relógio", original: "The Clock House", ano: 1991, ...t }, {
    noWikidata: async (consulta) => (consultas.push(consulta), { results: { bindings: consulta.includes("EntitySearch") ? peloNome.map(comValor) : peloNumero.map((value) => comValor({ artigo: value })) } }),
    ler: async (endereco) => (lidos.push(endereco), textos[endereco]),
  });
  return { lidos, artigos: artigos.map((a) => a.artigo), consultas };
}

test("os artigos: o português primeiro, e os das outras línguas só enquanto nenhum conta a história", async () => {
  const [pt, en, fr, ja] = ["pt", "en", "fr", "ja"].map((lingua) => artigo(lingua));
  const lidosE = async (textos, opcoes) => procurar(textos, opcoes).then(({ lidos, artigos }) => [lidos, artigos]);
  assert.deepEqual(await lidosE({ [en]: COM_HISTORIA, [pt]: COM_HISTORIA }), [[pt], [pt]]);
  assert.deepEqual(await lidosE({ [en]: COM_HISTORIA, [pt]: SEM_HISTORIA }), [[pt, en], [en, pt]], "o que conta a história vai na frente");
  assert.deepEqual(await lidosE({ [en]: SEM_HISTORIA, [pt]: SEM_HISTORIA }), [[pt, en], [pt, en]]);
  assert.deepEqual(await lidosE({ [ja]: COM_HISTORIA, [fr]: SEM_HISTORIA }), [[fr, ja], [ja, fr]]);
  assert.deepEqual(await lidosE({ [en]: COM_HISTORIA }), [[en], [en]]);
  assert.deepEqual(await lidosE({ [en]: "" }), [[en], []]);
  assert.deepEqual(await lidosE({}, { peloNumero: ["https://ru.wikipedia.org/wiki/A", "https://pt.wikipedia.org.golpe.exemplo/wiki/A"] }), [[], []]);
  const emTodas = Object.fromEntries(["ja", "de", "it", "fr", "es", "en", "pt"].map((lingua) => [artigo(lingua), SEM_HISTORIA]));
  assert.deepEqual(await lidosE(emTodas), [["pt", "en", "es", "fr"].map((lingua) => artigo(lingua)), ["pt", "en", "es"].map((lingua) => artigo(lingua))], "o celular não lê a Wikipédia inteira");
});

test("a obra é achada pelo número dela no Wikidata, no TMDB ou no IMDb, e só sem a história é procurada pelo nome", async () => {
  const consultas = async (textos, t) => (await procurar(textos, t)).consultas;
  const [umaSo, ...mais] = await consultas({ [artigo("en")]: COM_HISTORIA }, { wikidata: "Q77", imdb: "tt0000007" });
  for (const jeito of [/wd:Q77\b/, /wdt:P4983 "7"/, /wdt:P345 "tt0000007"/]) assert.match(umaSo, jeito);
  assert.equal(mais.length, 0);
  const [doFilme, peloNome] = await consultas({ [artigo("en")]: SEM_HISTORIA }, { tipo: "filme", original: 'L\'Île "Noire"\n', lingua: "fr" });
  assert.match(doFilme, /wdt:P4947 "7"/);
  assert.doesNotMatch(doFilme, /P345|wd:Q/, "o que não se sabe não entra na pergunta");
  assert.match(peloNome, /mwapi:search "L'Île \\"Noire\\" " ; mwapi:language "fr"/, "as aspas do nome não fecham as da pergunta");
});

test("achada pelo nome, a obra precisa de uma prova: o ano dela ou, na obra que ela adapta, quem a escreveu", async () => {
  const fr = artigo("fr");
  const acha = async (obra, t) => (await procurar({ [fr]: COM_HISTORIA }, { peloNumero: [], peloNome: [{ artigo: fr, deTela: "true", nomes: "La Maison|The clock house", autores: "", anos: "1991", ...obra }], ...t })).artigos.length === 1;
  assert.ok(await acha({}));
  assert.ok(await acha({ nomes: "A casa do relógio" }), "o nome em português também serve");
  assert.ok(await acha({ anos: "1985|1992" }), "um ano de folga, como em todo o app");
  assert.ok(await acha({ numero: "7" }));
  for (const outra of [{ anos: "1993" }, { anos: "" }, { numero: "8" }, { nomes: "The Clock House 2|The Clock" }, { nomes: "" }]) assert.ok(!(await acha(outra)), JSON.stringify(outra));

  const livro = { deTela: "false", anos: "1950", autores: "Ana Prado|Prado, Ana" };
  assert.ok(await acha(livro, { autores: ["Outra Pessoa", "Ana Prado"] }), "o livro pode ser de muitos anos antes");
  assert.ok(!(await acha(livro, { autores: ["Outra Pessoa"] })));
  assert.ok(!(await acha(livro, { ano: 1950 })), "sem saber de quem é, nem o mesmo ano prova");
  assert.ok(!(await acha({ ...livro, deTela: "true" }, { autores: ["Ana Prado"] })), "outra versão de tela não é a obra adaptada");
});

test("a história da própria obra vale mais que a do que ela adapta, que só é lida quando falta", async () => {
  const [dela, doLivro] = [artigo("en", "Serie"), artigo("en", "Livro")];
  const peloNome = [{ artigo: doLivro, deTela: "false", nomes: "The Clock House", autores: "Ana Prado", anos: "" }, { artigo: dela, deTela: "true", nomes: "The Clock House", autores: "", anos: "1991" }];
  const lidosE = async (daSerie, peloNumero) => procurar({ [dela]: daSerie, [doLivro]: COM_HISTORIA }, { peloNumero, peloNome, autores: ["Ana Prado"] }).then(({ lidos, artigos }) => [lidos, artigos]);
  assert.deepEqual(await lidosE(COM_HISTORIA, []), [[dela], [dela]]);
  assert.deepEqual(await lidosE(SEM_HISTORIA, []), [[dela, doLivro], [doLivro, dela]]);
  assert.deepEqual(await lidosE(SEM_HISTORIA, [dela]), [[dela, doLivro], [doLivro, dela]], "a que o número já achou não é lida duas vezes");
});

test("o DVD que só junta episódios diz o que ele é, e um filme de verdade não vira coletânea", () => {
  const series = [{ tipo: "filme", titulo: "Bichos", original: "Critters" }, { tipo: "serie", titulo: "Bichos", original: "The Critters, Again?" }];
  const dvd = (original, sinopse = "", mais) => coletanea({ tipo: "filme", titulo: original, original, sinopse, sinopseEmIngles: Boolean(sinopse), ...mais }, series);
  assert.equal(dvd("The Critters Again? Vol. 3: Dark Night"), "Volume 3 de uma coletânea de episódios de “Bichos”.");
  assert.equal(dvd("The Critters, Again! Volume 12", "Four TV Episodes Spectacle!"), "Volume 12 de uma coletânea com 4 episódios de “Bichos”.");
  assert.equal(dvd("Critters and the Moon", "A DVD compilation of 3 moon-themed episodes from the show."), "Uma coletânea com 3 episódios.");
  assert.equal(dvd("The Critters: Halloween, Vol. 2", "5 episodes!"), "Uma coletânea com 5 episódios.", "sem a série na lista, o nome já diz que é um volume");
  assert.equal(dvd("Critters and the Moon", "Three moon-themed episodes from various Critters series."), "Uma coletânea com 3 episódios.");
  assert.equal(dvd("Critters and the Moon", "A six episode collection."), "", "sem falar em episódios, o texto pode ser de um filme");
  for (const texto of ["This DVD has the best of the season, plus 12 more episodes.", "This collection has the first of the episodes.", "This DVD has six episodes from season 1 and two episodes from season 2.", "The DVD has all of the season 4 episodes.", "A six episode compilation, with 2 themed episodes at the end."])
    assert.equal(dvd("Critters and the Moon", texto), "Uma coletânea de episódios.", texto);
  for (const [nome, texto, mais] of [
    ["Matrix Vol. 2", "A hacker learns the truth."],
    ["Critters Vol. 2", "The critters return.", { tipo: "filme" }],
    ["The Critters, Again?", "The critters return."],
    ["Three Nights", "A film told in three episodes, one for each night."],
    ["Critters and the Moon", "A DVD arrives in the mail, and nobody knows who sent it."],
    ["Critters and the Moon", "A remake of the first six episodes from the series, sold on DVD."],
    ["Critters and the Moon", "A film that adapts three episodes from the comic."],
    ["The Critters, Again? Vol. 3", "", { tipo: "serie" }],
    ["Critters and the Moon", "Este DVD junta 3 episodes.", { sinopseEmIngles: false }],
  ]) assert.equal(dvd(nome, texto, mais), "", nome);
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
  const agora = Date.UTC(2027, 0, 10);
  const vazia = { texto: "", artigo: TRECHO.artigo };
  assert.deepEqual(await escreverSinopse(banco, ia, "tv/8", { artigos: [TRECHO, EM_INGLES] }, agora), vazia);
  assert.deepEqual(await escreverSinopse(banco, ia, "tv/8", { artigos: [TRECHO] }, agora + 29 * UM_DIA), vazia);
  assert.equal(respostas.length, 1);
  assert.equal(await sinopseGuardada(banco, "tv/8", agora + 31 * UM_DIA), null);
  assert.equal((await escreverSinopse(banco, ia, "tv/8", { artigos: [TRECHO] }, agora + 31 * UM_DIA)).texto, SINOPSE);
  assert.equal((await sinopseGuardada(banco, "tv/8", agora + 400 * UM_DIA)).texto, SINOPSE, "a escrita não vence");
});

test("a resposta vazia de quando o app lia menos artigos não vale mais, e a sinopse escrita nessa época continua", async () => {
  const antes = Date.UTC(2026, 11, 26, 12);
  respostas = ["SEM HISTORIA", SINOPSE];
  await escreverSinopse(banco, ia, "tv/8", { artigos: [TRECHO] }, antes);
  await escreverSinopse(banco, ia, "tv/9", { artigos: [TRECHO] }, antes);
  assert.equal(await sinopseGuardada(banco, "tv/8", antes + 2 * UM_DIA), null);
  assert.equal((await sinopseGuardada(banco, "tv/9", antes + 2 * UM_DIA)).texto, SINOPSE);
});

test("a resposta da IA que não serve não é guardada, nem a que não chega", async (t) => {
  for (const ruim of ["", null, "Uma casa.", SINOPSE.repeat(9), "A watchmaker inherits the house of her uncle and finds out that all of the clocks in it are for the dead of the village.",
    "Una relojera hereda la casa de su tío y descubre que cada uno de los relojes suena por un vecino del pueblo que va a morir.",
    "Une horlogère hérite de la maison de son oncle et découvre que chacune des pendules sonne pour un habitant du village.",
    "Un'orologiaia eredita la casa dello zio e scopre che ogni orologio suona per un abitante del paese che sta per morire.",
    "Eine Uhrmacherin erbt das Haus ihres Onkels und findet heraus, dass jede Uhr für einen Toten aus dem Dorf schlägt."]) {
    respostas = [ruim];
    await assert.rejects(escreverSinopse(banco, ia, "tv/7", { artigos: [TRECHO] }), /não serve/, String(ruim).slice(0, 40));
  }
  const comNomesDeFora = "Em Los Ángeles, os irmãos de La Casa de los Santos vendem flores no El Mercado del Sol e escondem do pai uma dívida.";
  respostas = [comNomesDeFora];
  assert.equal((await escreverSinopse(banco, ia, "tv/6", { artigos: [TRECHO] })).texto, comNomesDeFora);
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
  for (const artigos of [undefined, "nada", [], [TRECHO, TRECHO, TRECHO, TRECHO], [null], [{ ...TRECHO, artigo: "https://ru.wikipedia.org/wiki/A" }], [{ ...TRECHO, texto: "" }], [{ ...TRECHO, texto: 7 }], [{ ...TRECHO, texto: "x".repeat(4001) }], [{ ...TRECHO, artigo: "https://golpe.exemplo/wiki/A" }], [TRECHO, { texto: "só o texto" }]])
    assert.equal(await escreverSinopse(banco, ia, "tv/7", { artigos }), null, JSON.stringify(artigos)?.slice(0, 60));
  assert.equal(perguntas.length, 0);
});
