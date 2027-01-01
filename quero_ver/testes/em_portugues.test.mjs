/** O que foi escrito em português para o app: a tabela inteira, em que entram, e o que se diz de quem não tem sinopse nenhuma. */

import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { comEntradas } from "../ferramentas/em_portugues.mjs";
import { soOsFatos } from "../publico/js/coletanea.js";
import { achadosPeloNome, emPortugues, naoSeLe, nomeLaFora } from "../publico/js/em_portugues.js";
import { tituloConferido } from "../publico/js/titulo.js";

/** Um curta da tabela, como o TMDB o dá: sem nome nem sinopse no Brasil. */
const LA_FORA = "Doctor Who: Time Crash";
const DAQUI = "Doctor Who: Colisão no Tempo";
const CURTA = { id: "filme-419786", tipo: "filme", titulo: LA_FORA, original: LA_FORA, sinopse: "" };

test("cada entrada da tabela tem um número só dela, na ordem, e o que ela diz chega inteiro ao app", async () => {
  const codigo = await readFile(new URL("../publico/js/em_portugues.js", import.meta.url), "utf8");
  const [, tabela] = codigo.match(/^const TABELA = `\n([\s\S]+)\n`;\n$/m);
  const entradas = tabela.split(/\n(?! )/);
  assert.ok(entradas.length > 600);
  let ultimo = 0;
  for (const entrada of entradas) {
    const [comeco, sinopse = "", ...mais] = entrada.replace(/\n {2}/g, " ").split(" | ");
    const [, tipo, numero, nome = "", engano] = comeco.match(/^([fs])(\d+)(?: (.+?))?(?: = (.+))?$/) || assert.fail(entrada);
    assert.ok(Number(numero) >= ultimo && (nome || sinopse) && !mais.length, entrada);
    ultimo = Number(numero);
    assert.ok(!/ {2}|[<>`\\]/.test(entrada.replace(/\n {2}/g, " ")) && nome.length <= 200 && sinopse.length <= 400 && (!sinopse || /[.!?…”"]$/.test(sinopse)), entrada);
    const id = `${tipo === "f" ? "filme" : "serie"}-${numero}`;
    const pronto = emPortugues({ id, titulo: engano || "X", original: "X", sinopse: "" });
    assert.deepEqual([pronto.titulo, pronto.sinopse], [nome || engano || "X", sinopse], entrada);
    assert.equal(tituloConferido({ ...pronto, tipo: tipo === "f" ? "filme" : "serie" })?.sinopse ?? "", sinopse, "cabe na lista guardada");
  }
  assert.equal(new Set(entradas.map((e) => e.match(/^\S+/)[0])).size, entradas.length);
});

test("a entrada nova vai para o lugar do número dela, em linhas curtas, e a que já estava lá é trocada", () => {
  const modulo = "// Antes.\nconst TABELA = `\nf2 Dois | Velha,\n  em duas linhas.\ns10 Dez\n`;\n";
  const comprida = `s7 Sete | ${"palavra ".repeat(30).trim()}.`;
  const pronto = comEntradas(modulo, ["f2  Dois | Nova.", comprida]);
  const [antes, dois, ...resto] = pronto.split("\n").slice(1);
  assert.deepEqual([antes, dois, resto.slice(-3)], ["const TABELA = `", "f2 Dois | Nova.", ["s10 Dez", "`;", ""]]);
  const doSete = resto.slice(0, -3);
  assert.ok(doSete.length === 2 && doSete.every((linha) => linha.length <= 140) && doSete[1].startsWith("  palavra"));
  assert.equal(doSete.join("\n").replace(/\s+/g, " "), comprida);
  assert.equal(comEntradas(pronto, [comprida]), pronto);
  assert.throws(() => comEntradas(modulo, ["Sem número | Nada."]), /entrada sem número: Sem número/);
});

test("o nome e a sinopse daqui só entram onde o TMDB não tem os dele", () => {
  const { titulo, original, sinopse } = emPortugues(CURTA);
  assert.deepEqual([titulo, original, /^A TARDIS do Décimo Doutor/.test(sinopse)], [DAQUI, LA_FORA, true]);
  const doTmdb = { ...CURTA, titulo: "O Nome Dele", sinopse: "A sinopse dele." };
  assert.equal(emPortugues(doTmdb), doTmdb, "nem o objeto muda");
  assert.deepEqual([emPortugues({ ...CURTA, sinopse: "A dele." }).titulo, emPortugues({ ...CURTA, sinopse: "A dele." }).sinopse], [DAQUI, "A dele."]);
  assert.deepEqual([emPortugues({ ...CURTA, titulo: "O Dele" }).titulo, emPortugues({ ...CURTA, titulo: "O Dele" }).sinopse], ["O Dele", sinopse]);
  const deFora = { id: "filme-1", titulo: "Dune", original: "Dune", sinopse: "" };
  assert.equal(emPortugues(deFora), deFora);
  const daLista = emPortugues(CURTA);
  assert.equal(emPortugues(daLista), daLista);

  // O que a lista tinha guardado antes: o texto em inglês, o resumo da Wikipédia e a hora em que a procura não achou nada.
  const antes = { ...CURTA, sinopse: "In English.", sinopseEmIngles: true, sinopseEmPortugues: { texto: "Outro.", artigo: "https://pt.wikipedia.org/wiki/Outro" }, semSinopseEm: 5, estado: "quero" };
  assert.deepEqual(emPortugues(antes), { ...CURTA, titulo: DAQUI, sinopse, estado: "quero" });
});

test("o nome que o TMDB dá em português por engano também dá lugar ao daqui", () => {
  const curta = (titulo) => emPortugues({ id: "filme-1529804", titulo, original: "Balenciaga", sinopse: "" }).titulo;
  assert.deepEqual([curta("The Simpsons"), curta("Balenciaga"), curta("Outro Nome")], ["Os Simpsons na Balenciaga", "Os Simpsons na Balenciaga", "Outro Nome"]);
});

test("quem vem antes na ordem, guardado com o nome de fora, também aparece com o daqui", () => {
  const t = { id: "filme-1", titulo: "Um", original: "One", sinopse: "Sim.", sequencia: { antes: [{ id: CURTA.id, titulo: LA_FORA }, { id: "filme-2", titulo: "Dois" }], em: 7 } };
  assert.deepEqual(emPortugues(t).sequencia, { antes: [{ id: CURTA.id, titulo: DAQUI }, { id: "filme-2", titulo: "Dois" }], em: 7 });
  assert.equal(t.sequencia.antes[0].titulo, LA_FORA, "o de quem chamou não muda");
});

test("fora do app, o nome que vale é o original, menos o que ninguém aqui lê", () => {
  assert.equal(nomeLaFora(emPortugues(CURTA)), LA_FORA);
  assert.equal(nomeLaFora({ ...CURTA, titulo: "O Nome do TMDB" }), "O Nome do TMDB");
  assert.equal(nomeLaFora({ ...CURTA, titulo: DAQUI, original: "ドクター・フー" }), DAQUI);
  assert.equal(nomeLaFora({ id: "manual-duna", titulo: "Duna" }), "Duna");
  for (const nome of ["ドラえもん", "Мстители", "π", "Dan Da Dan ダンダダン", "NARUTO -ナルト- THE CROSS ROADS"]) assert.equal(naoSeLe(nome), true, nome);
  for (const nome of ["Duna", "007", "Мatrix", "Ação Æon Flüx", "Ｆ１", "WALL·E — “O Robô”", "Đorđe Ćirić"]) assert.equal(naoSeLe(nome), false, nome);
});

test("a busca acha pelo nome daqui quando quase todo ele foi digitado", () => {
  for (const digitado of ["doctor who colisão no tempo", "Colisão no tempo doctor who", "doctor who colisao tem"]) assert.equal(achadosPeloNome(digitado)[0], CURTA.id, digitado);
  for (const digitado of ["", "doctor who", "tempo", "scooby-doo", "duna"]) assert.deepEqual(achadosPeloNome(digitado), [], digitado);
});

test("sem sinopse nenhuma, uma frase com o que se sabe do título", () => {
  const curta = { tipo: "filme", duracao: 7, ano: 1997, generos: ["Comédia", "Animação"], direcao: ["Ana Prado"], elenco: ["Bia Lima", "Caio Reis", "Davi Sá", "Eva Paz"] };
  for (const [dele, frase] of [
    [curta, "Curta de animação de 1997, dirigido por Ana Prado, com Bia Lima, Caio Reis e Davi Sá."],
    [{ ...curta, duracao: 90, generos: ["Drama", "Crime"], direcao: ["Ana Prado", "Bia Lima"], elenco: [] }, "Filme policial de 1997, dirigido por Ana Prado e Bia Lima."],
    [{ tipo: "serie", ano: 2010, generos: ["Família"], direcao: ["Ana Prado"], elenco: ["Bia Lima"] }, "Série para a família de 2010, criada por Ana Prado, com Bia Lima."],
    [{ tipo: "serie", ano: 2010, generos: ["Drama", "Novela"], direcao: ["Ana Prado"] }, "Novela de 2010, criada por Ana Prado."],
    [{ tipo: "serie", generos: ["Documentário"], direcao: ["Ana Prado"] }, "Documentário, criado por Ana Prado."],
    [{ tipo: "filme", duracao: 90, ano: 2010, generos: ["Documentário"], direcao: ["Ana Prado"] }, "Documentário de 2010, dirigido por Ana Prado."],
    [{ tipo: "filme", ano: 2010 }, "Filme de 2010."],
    [{ tipo: "filme", duracao: 90, generos: ["Drama"] }, ""],
  ]) assert.equal(soOsFatos(dele), frase);
});
