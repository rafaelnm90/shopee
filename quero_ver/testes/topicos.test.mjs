/** Os tópicos: criar, trocar o nome, apagar, o que parece ser de cada um e o que fica guardado. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { filtrar } from "../publico/js/filtros.js";
import * as nucleo from "../publico/js/nucleo.js";
import { tituloConferido, topicosConferidos } from "../publico/js/titulo.js";
import { apagarTopico, conferiuTopico, criarTopico, doTopico, oQueDiz, osTopicos, paraOTopico, parecemDe, porNoTopico, renomearTopico } from "../publico/js/topicos.js";

const { estado } = nucleo;
const southPark = { id: "serie-2190", tmdb: 2190, tipo: "serie", titulo: "South Park", ano: 1997, generos: ["Comédia", "Animação", "Sitcom"] };
const friends = { id: "serie-1668", tmdb: 1668, tipo: "serie", titulo: "Friends", ano: 1994, generos: ["Comédia", "Sitcom"] };
const chihiro = { id: "filme-129", tmdb: 129, tipo: "filme", titulo: "A Viagem de Chihiro", original: "千と千尋の神隠し", ano: 2001, generos: ["Animação", "Família"] };
const potter = { id: "filme-671", tmdb: 671, tipo: "filme", titulo: "Harry Potter e a Pedra Filosofal", ano: 2001, generos: ["Aventura", "Fantasia"] };

let guardados;
beforeEach(() => {
  guardados = new Map();
  const noCelular = new Map();
  globalThis.localStorage = { getItem: (chave) => noCelular.get(chave) ?? null, setItem: (chave, valor) => noCelular.set(chave, valor) };
  estado.titulos = new Map();
  estado.fonte = estado.links = null;
  nucleo.ligarGuarda({
    abrir: ({ aoChegar }) => aoChegar({ titulos: [], ajustes: {}, confirmado: true }),
    salvar: (t) => guardados.set(t.id, t),
    apagar: (id) => guardados.delete(id),
    salvarAjustes: (a) => guardados.set("ajustes", a),
  });
  for (const t of [southPark, friends, chihiro, potter]) nucleo.adicionar(t);
});

const nomesDe = (titulos) => titulos.map((t) => t.titulo).sort();

test("o título entra em quantos tópicos a pessoa quiser, continua na lista, e o tópico vazio existe", () => {
  assert.deepEqual(osTopicos(), []);
  assert.equal(criarTopico("  Desenho\n "), "Desenho");
  assert.equal(criarTopico("desenho"), "Desenho", "o mesmo nome, escrito de outro jeito, é o que já existe");
  assert.deepEqual(guardados.get("ajustes").topicos, ["Desenho"]);
  assert.equal(criarTopico("   "), "");
  assert.equal(criarTopico("Para rir no fim de semana prolongado"), "Para rir no fim de seman", "o nome comprido é cortado");
  assert.deepEqual(osTopicos(), ["Desenho", "Para rir no fim de seman"]);
  porNoTopico(southPark.id, "Desenho");
  porNoTopico(southPark.id, "Para rir no fim de seman");
  porNoTopico(chihiro.id, "Desenho");
  assert.deepEqual(nomesDe(doTopico("Desenho")), ["A Viagem de Chihiro", "South Park"]);
  assert.deepEqual(guardados.get(southPark.id).topicos, ["Desenho", "Para rir no fim de seman"]);
  assert.equal(nucleo.lista().length, 4, "ninguém sai da lista geral");
  assert.deepEqual(nomesDe(filtrar(nucleo.lista(), { topico: "desenho", tipo: "serie" })), ["South Park"]);
  porNoTopico(southPark.id, "DESENHO", false);
  assert.deepEqual(guardados.get(southPark.id).topicos, ["Para rir no fim de seman"]);
  assert.deepEqual(osTopicos(), ["Desenho", "Para rir no fim de seman"]);
});

test("o tópico vazio volta da internet com os ajustes, conferido", () => {
  nucleo.ligarGuarda({ abrir: ({ aoChegar }) => aoChegar({ titulos: [], ajustes: { topicos: ["Desenho", 7, "desenho", "Sitcom"] }, confirmado: true }) });
  assert.deepEqual(osTopicos(), ["Desenho", "Sitcom"]);
});

test("o tópico que só um título conhece também vale: ele pode ter vindo de outro celular antes dos ajustes", () => {
  nucleo.editar(friends.id, { topicos: ["Sitcom"] });
  assert.deepEqual(osTopicos(), ["Sitcom"]);
  criarTopico("Desenho");
  assert.deepEqual(guardados.get("ajustes").topicos, ["Sitcom", "Desenho"]);
});

test("trocar o nome troca em cada título; com o nome de outro tópico, os dois viram um", () => {
  for (const nome of ["Desenho", "Sitcom", "Para rir"]) criarTopico(nome);
  porNoTopico(southPark.id, "Desenho");
  porNoTopico(southPark.id, "Sitcom");
  porNoTopico(friends.id, "Sitcom");
  assert.equal(renomearTopico("Desenho", "Desenhos"), "Desenhos");
  assert.deepEqual(osTopicos(), ["Desenhos", "Sitcom", "Para rir"]);
  assert.deepEqual(guardados.get(southPark.id).topicos, ["Desenhos", "Sitcom"]);
  assert.equal(renomearTopico("Desenhos", "sitcom"), "sitcom");
  assert.deepEqual(osTopicos(), ["sitcom", "Para rir"]);
  assert.deepEqual(guardados.get(southPark.id).topicos, ["sitcom"]);
  assert.deepEqual(nomesDe(doTopico("sitcom")), ["Friends", "South Park"]);
  assert.equal(renomearTopico("sitcom", " "), "", "sem nome, nada muda");
  assert.deepEqual(osTopicos(), ["sitcom", "Para rir"]);
});

test("apagar o tópico não tira nada da lista, e o Desfazer o traz de volta no mesmo lugar, com os títulos", () => {
  for (const nome of ["Desenho", "Sitcom"]) criarTopico(nome);
  porNoTopico(southPark.id, "Desenho");
  porNoTopico(southPark.id, "Sitcom");
  porNoTopico(chihiro.id, "Desenho");
  const desfazer = apagarTopico("Desenho");
  assert.deepEqual(osTopicos(), ["Sitcom"]);
  assert.deepEqual(guardados.get(southPark.id).topicos, ["Sitcom"]);
  assert.equal(nucleo.lista().length, 4);
  nucleo.remover(chihiro.id);
  desfazer();
  assert.deepEqual(osTopicos(), ["Desenho", "Sitcom"]);
  assert.deepEqual(guardados.get(southPark.id).topicos, ["Desenho", "Sitcom"]);
  assert.equal(nucleo.naLista(chihiro), null, "o que saiu da lista no meio não volta");
});

test("o que o nome do tópico diz: o gênero, também pelo apelido dele, e se é filme ou série", () => {
  for (const [nome, generos, tipo = ""] of [
    ["Desenho", ["Animação"]], ["Desenhos animados", ["Animação"]], ["Anime", ["Animação"]], ["Sitcoms", ["Sitcom"]], ["Séries de sitcom", ["Sitcom"], "serie"],
    ["Filmes de terror", ["Terror"], "filme"], ["Ação e aventura", ["Ação", "Aventura"]], ["Filmes e séries de comédia", ["Comédia"]], ["Em família", ["Família"]],
    ["Infantil", ["Família"]], ["Filmes", [], "filme"], ["Para dormir", []], ["Harry Potter", []], ["🎃", []],
  ]) assert.deepEqual(oQueDiz(nome), { generos, tipo }, nome);
});

test("o que parece ser do tópico: pelo gênero, pelo tipo ou pelo nome dele no título, e nada entra sozinho", () => {
  const daLista = nucleo.lista();
  assert.deepEqual(nomesDe(parecemDe("Desenho", daLista)), ["A Viagem de Chihiro", "South Park"]);
  assert.deepEqual(nomesDe(parecemDe("Séries de desenho", daLista)), ["South Park"]);
  assert.deepEqual(nomesDe(parecemDe("Sitcom", daLista)), ["Friends", "South Park"]);
  assert.deepEqual(nomesDe(parecemDe("Harry Potter", daLista)), ["Harry Potter e a Pedra Filosofal"]);
  assert.deepEqual(nomesDe(parecemDe("Filmes", daLista)), ["A Viagem de Chihiro", "Harry Potter e a Pedra Filosofal"]);
  for (const nome of ["Para dormir", "ar", "🎃"]) assert.deepEqual(parecemDe(nome, daLista), [], nome);
  criarTopico("Desenho");
  assert.deepEqual(doTopico("Desenho"), []);
});

test("o que entrou na lista depois é sugerido uma vez: quem olhou a lista toda e o deixou de fora não ouve de novo", () => {
  criarTopico("Desenho");
  porNoTopico(southPark.id, "Desenho");
  assert.deepEqual(nomesDe(paraOTopico("Desenho")), ["A Viagem de Chihiro"]);
  conferiuTopico("Desenho");
  assert.deepEqual(paraOTopico("Desenho"), []);
  nucleo.editar(friends.id, { generos: ["Animação"], adicionado: Date.now() + 1000 });
  assert.deepEqual(nomesDe(paraOTopico("desenho")), ["Friends"]);
  porNoTopico(friends.id, "Desenho");
  assert.deepEqual(paraOTopico("Desenho"), []);
});

test("guardado, o tópico vem conferido: texto de verdade, sem repetido, e com um limite", () => {
  assert.deepEqual(topicosConferidos(["Desenho", " desenho ", 7, null, "", "🎃", "🎄", "🎃"]), ["Desenho", "🎃", "🎄"]);
  assert.deepEqual(topicosConferidos("Desenho"), []);
  assert.equal(topicosConferidos(Array.from({ length: 90 }, (_, i) => `Tópico ${i}`)).length, 40);
  assert.deepEqual(tituloConferido({ ...southPark, topicos: ["Desenho", "Desenho"] }).topicos, ["Desenho"]);
  assert.equal("topicos" in tituloConferido({ ...southPark, topicos: [] }), false, "sem tópico, o campo nem existe");
});

test("a cópia de segurança leva os tópicos, e eles se juntam aos que já existem", () => {
  criarTopico("Desenho");
  criarTopico("Vazio");
  porNoTopico(southPark.id, "Desenho");
  const copia = nucleo.exportar();
  apagarTopico("Desenho");
  apagarTopico("Vazio");
  criarTopico("Outro");
  nucleo.remover(southPark.id);
  nucleo.importar(copia);
  assert.deepEqual(osTopicos(), ["Outro", "Desenho", "Vazio"]);
  assert.deepEqual(nomesDe(doTopico("Desenho")), ["South Park"]);
});

test("a ficha nova do TMDB, o Já vi, a volta para a lista e o título trazido do Claude guardam os tópicos", async () => {
  criarTopico("Desenho");
  porNoTopico(chihiro.id, "Desenho");
  nucleo.marcarVisto(chihiro);
  assert.deepEqual(guardados.get(chihiro.id).topicos, ["Desenho"]);
  nucleo.adicionar(chihiro);
  assert.deepEqual(guardados.get(chihiro.id).topicos, ["Desenho"]);
  const doClaude = { id: "claude-dan-da-dan-2024", tipo: "serie", titulo: "Dan Da Dan", ano: 2024 };
  nucleo.adicionar(doClaude);
  porNoTopico(doClaude.id, "Desenho");
  const noTmdb = { id: "serie-240411", tmdb: 240411, tipo: "serie", titulo: "Dan Da Dan", ano: 2024, generos: ["Animação"] };
  estado.fonte = { nome: "tmdb", automatica: true, buscar: async () => ({ itens: [noTmdb] }), detalhar: async () => ({ ...noTmdb, duracao: 24 }) };
  await nucleo.casarComTmdb();
  assert.deepEqual(guardados.get(noTmdb.id).topicos, ["Desenho"]);
  assert.equal(guardados.get(noTmdb.id).duracao, 24);
});
