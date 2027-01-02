/** Do que a pessoa gostou: quando perguntar, e de que títulos saem as sugestões. */

import assert from "node:assert/strict";
import test from "node:test";

const { paraPerguntar, palpiteiros, peso, queGostou } = await import("../publico/js/gosto.js");
const { tituloConferido } = await import("../publico/js/titulo.js");

const AGORA = Date.UTC(2027, 0, 2, 23);
const HORA = 3_600_000;
const visto = (titulo, haHoras, gostou) => ({ titulo, estado: "visto", vistoEm: AGORA - haHoras * HORA, gostou });
const nomes = (titulos) => titulos.map((t) => t.titulo);

test("pergunta só do último que ela viu, por três dias, e uma vez", () => {
  const de = (...titulos) => paraPerguntar(titulos, AGORA)?.titulo ?? null;
  assert.equal(de(visto("Duna", 30), visto("Matrix", 2), { titulo: "Dark", estado: "quero" }), "Matrix");
  assert.equal(de(visto("Duna", 30), visto("Matrix", 2, "sim")), null, "quem marca vários de uma vez não responde por cada um");
  assert.equal(de(visto("Duna", 30, "nao"), visto("Matrix", 2, "agora-nao")), null, "o Agora não também é uma resposta");
  assert.deepEqual([de(visto("Duna", 71)), de(visto("Duna", 73))], ["Duna", null]);
  assert.equal(de({ titulo: "Duna", estado: "visto" }), null, "o que foi marcado sem data, não se sabe quando");
  assert.equal(de({ ...visto("Duna", 1), estado: "quero" }), null, "o que voltou para a lista, ela vai ver de novo");
  assert.equal(de(), null);
});

test("as sugestões saem do que ela gostou e do que pôs na lista por último, e fogem do que ela não gostou", () => {
  const naLista = (titulo, adicionado, resto) => ({ titulo, adicionado, estado: "quero", ...resto });
  const recentes = ["R1", "R2", "R3", "R4", "R5", "R6", "R7"].map((titulo, i) => naLista(titulo, 100 - i));
  assert.deepEqual(nomes(palpiteiros([...recentes].reverse())), ["R1", "R2", "R3", "R4", "R5", "R6"], "sem ela dizer nada, os seis mais novos da lista");
  const gostou = (titulo, haHoras) => ({ ...visto(titulo, haHoras, "sim"), adicionado: 1 });
  const naoGostou = (titulo, haHoras) => ({ ...visto(titulo, haHoras, "nao"), adicionado: 200 });
  const lista = [...recentes, gostou("G1", 50), gostou("G2", 5), naoGostou("N1", 9), naoGostou("N2", 8), naoGostou("N3", 99)];
  assert.deepEqual(nomes(palpiteiros(lista)), ["G2", "G1", "R1", "R2", "R3", "R4", "N2", "N1"]);
  const muitos = [...lista, gostou("G3", 3), gostou("G4", 2), gostou("G5", 1)];
  assert.deepEqual(nomes(palpiteiros(muitos)).slice(0, 6), ["G5", "G4", "G3", "G2", "R1", "R2"], "o que ela quer ver agora também diz algo");
  assert.deepEqual(nomes(queGostou(muitos)), ["G5", "G4", "G3", "G2"]);
  assert.deepEqual(nomes(palpiteiros([recentes[0], { ...recentes[1], gostou: "agora-nao" }])), ["R1", "R2"]);
  assert.deepEqual(nomes(queGostou([naLista("Meio", 9, { gostou: "sim" }), naLista("Outra", 10, { gostou: "sim" })])), ["Outra", "Meio"], "a série que ela ainda vê também conta");
});

test("o que ela gostou pesa em dobro, o que não gostou pesa contra, mais ainda, e o resto fica como estava", () => {
  assert.deepEqual(["sim", "nao", "agora-nao", undefined].map((gostou) => peso({ gostou })), [2, -4, 1, 1]);
});

test("a resposta dela fica no título, e só as que existem", () => {
  const de = (gostou) => tituloConferido({ id: "filme-1", tipo: "filme", titulo: "Duna", gostou }).gostou;
  assert.deepEqual(["sim", "nao", "agora-nao", "talvez", 1, null].map(de), ["sim", "nao", "agora-nao", undefined, undefined, undefined]);
});
