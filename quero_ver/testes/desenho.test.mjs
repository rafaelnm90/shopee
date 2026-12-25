/** As letras das capas e do letreiro: o nome inteiro sempre cabe, do mais curto ao mais comprido. */

import assert from "node:assert/strict";
import { test } from "node:test";
import { DO_NEON, larguraDoTexto, linhasDaCapa, repartir } from "../publico/js/capa.js";
import { linhasDoLetreiro } from "../publico/js/pecas.js";

const NOMES = ["It", "1917", "Duna", "O Auto da Compadecida", "Interestelar", "Onde os Fracos Não Têm Vez", "A Viagem de Chihiro", "Pneumonoultramicroscopicossilicovulcanoconiótico",
  "Dr. Fantástico ou: Como Aprendi a Parar de Me Preocupar e Amar a Bomba", "千と千尋の神隠し", "???"];

test("na capa, o nome cabe na largura e na altura, com as palavras na ordem", () => {
  for (const nome of NOMES) {
    const linhas = linhasDaCapa(nome);
    assert.equal(linhas.map((l) => l.texto).join(" "), nome.toUpperCase().split(/\s+/).slice(0, 16).join(" "));
    for (const l of linhas) assert.ok(l.corpo * larguraDoTexto(l.texto) <= 86.6, `${nome}: ${l.texto}`);
    assert.ok(linhas.reduce((soma, l) => soma + l.corpo * l.altura, 0) <= 79, nome);
  }
  assert.deepEqual(linhasDaCapa(""), []);
});

test("no letreiro, o nome cabe na largura e na altura reservada", () => {
  for (const nome of NOMES) {
    const { corpo, linhas } = linhasDoLetreiro(nome, { maximo: 3, altura: 36 });
    assert.ok(linhas.length >= 1 && linhas.length <= 3, nome);
    for (const linha of linhas) assert.ok(corpo * larguraDoTexto(linha, DO_NEON) <= 82.1, `${nome}: ${linha}`);
    assert.ok(corpo * linhas.length * 1.1 <= 36.1, nome);
  }
  assert.equal(linhasDoLetreiro("Meus streamings", { maximo: 1 }).linhas.length, 1);
});

test("as palavras são repartidas para a linha mais larga ficar a menor possível", () => {
  assert.deepEqual(repartir(["ONDE", "OS", "FRACOS", "NÃO", "TÊM", "VEZ"], 3), ["ONDE OS", "FRACOS NÃO", "TÊM VEZ"]);
});
