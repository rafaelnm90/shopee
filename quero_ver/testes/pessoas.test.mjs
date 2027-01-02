/** De quem é o nome que a pessoa escreve na lupa, e quais são os trabalhos dele. */

import assert from "node:assert/strict";
import test from "node:test";

const P = await import("../publico/js/pessoas.js");

/** Uma pessoa da busca do TMDB; `votos` é do trabalho mais conhecido dela. */
const gente = (name, votos, outros = {}) => ({ media_type: "person", id: name.length, name, profile_path: "/rosto.jpg", known_for_department: "Acting", popularity: 5, known_for: [{ vote_count: votos }], ...outros });
const filme = (titulo, votos, original = titulo) => ({ titulo, original, votos });
/** O que a busca achou para um texto: as pessoas, na ordem em que vieram, e os títulos. */
const achado = (escrito, pessoas, itens = [], titulosNaFrente = 0) => ({ pessoas: P.pessoasAchadas([...Array(titulosNaFrente).fill({ media_type: "movie" }), ...pessoas], escrito), itens });
const nomeDe = (pessoa) => pessoa?.nome ?? null;
const nomes = (pessoas) => pessoas.map((p) => p.nome);

test("o nome inteiro é da pessoa, e o sobrenome, quando é ela que vem na frente", () => {
  const de = (escrito, ...resto) => nomeDe(P.deQuemE(escrito, achado(escrito, ...resto)));
  assert.equal(de("jim carrey", [gente("Jim Carrey", 20_000)], [filme("Jim Carrey: Unnatural Act", 20)]), "Jim Carrey");
  assert.equal(de("Fernanda Torres", [gente("Fernanda Torres", 1_200)], [filme("Ainda Estou Aqui", 1_200)], 1), "Fernanda Torres", "também atrás de um título");
  assert.equal(de("tarantino", [gente("Quentin Tarantino", 30_000)], [filme("QT8: Quentin Tarantino", 200)]), "Quentin Tarantino");
  assert.equal(de("tarantino", [gente("Quentin Tarantino", 30_000)], [filme("QT8: Quentin Tarantino", 200)], 1), null);
  assert.equal(de("jim car", [gente("Jim Carrey", 20_000)], [filme("Jim Carter", 2)]), null, "ela ainda está escrevendo");
  assert.equal(de("miyazaki", [gente("宮崎駿", 15_000)]), "Miyazaki", "o que só tem nome em outro alfabeto fica com o que ela escreveu");
});

test("o título de mesmo nome que é mais conhecido ganha da pessoa, e um nome qualquer não é de um figurante", () => {
  const de = (escrito, ...resto) => nomeDe(P.deQuemE(escrito, achado(escrito, ...resto)));
  assert.equal(de("malcolm x", [gente("Malcolm X", 500)], [filme("Malcolm X", 2_000)]), null);
  assert.equal(de("frances ha", [gente("Frances Ha", 15)], [filme("Frances Ha", 1_500)]), null);
  assert.equal(de("matrix", [gente("Matrix", 40)], [filme("Matrix", 29_000)], 1), null);
  assert.equal(de("ponte", [gente("Ponte", 40)], [], 1), null, "de uma palavra só, e atrás dos títulos, só quem é conhecido");
  assert.equal(de("cazuza", [gente("Cazuza", 252)], [filme("Cazuza: O Tempo Não Para", 90)]), "Cazuza");
  assert.equal(de("joana prado", [gente("Joana Prado", 3)]), null);
});

test("filmes do e séries com dizem o tipo, e o resto é o nome", () => {
  const ela = (texto) => Object.values(P.quemEla(texto));
  assert.deepEqual(ela("Filmes do Tarantino"), ["tarantino", "filme"]);
  assert.deepEqual(ela("séries com Wagner Moura"), ["wagner moura", "serie"]);
  assert.deepEqual(ela("todos os filmes da Fernanda Torres"), ["fernanda torres", "filme"]);
  assert.deepEqual(ela("filme dirigido pelo Nolan"), ["nolan", "filme"]);
  assert.deepEqual(ela("Jim Carrey"), ["Jim Carrey", ""]);
  assert.deepEqual(ela("O Filme da Minha Vida"), ["O Filme da Minha Vida", ""], "é o nome de um filme");
  assert.deepEqual(ela("Filme Demência"), ["Filme Demência", ""]);
});

test("para o que é mais nome de título, só se oferece quem interessa a quem escreveu aquilo", () => {
  const ofertas = (escrito, ...resto) => nomes(P.paraOferecer(escrito, achado(escrito, ...resto)));
  const elvis = gente("Elvis Presley", 900, { popularity: 3.7 });
  assert.deepEqual(ofertas("elvis", [elvis, gente("Elvis Figurante", 4_000, { popularity: 0.3 })], [filme("Elvis", 4_000)], 1), ["Elvis Presley"]);
  assert.deepEqual(ofertas("malcolm x", [gente("Malcolm X", 500)], [filme("Malcolm X", 2_000)], 1), [], "ele é o filme");
  const jims = [gente("Jim Carrey", 20_000), gente("Jim Carter", 9_000), gente("Jim Carapau", 20), gente("Jim Carro", 5_000, { profile_path: null })];
  assert.deepEqual(ofertas("jim car", jims, [filme("Jim Carter", 2)]), ["Jim Carrey", "Jim Carter"], "os conhecidos, e com o rosto");
  assert.deepEqual(ofertas("mazzaropi", [gente("Amácio Mazzaropi", 30), gente("Zé Mazzaropinho", 30)], [filme("Mazzaropi", 2)], 1), ["Amácio Mazzaropi"]);
  assert.deepEqual(ofertas("dercy gonçalves", [gente("Dercy Gonçalves", 4)], [filme("Dercy Gonçalves", 0)], 1), ["Dercy Gonçalves"]);
  assert.equal(ofertas("silva", Array.from({ length: 9 }, (_, i) => gente(`Silva ${i}`, 900))).length, 5);
});

test("o nome com uma letra errada vira o do conhecido mais parecido", () => {
  const errado = (escrito, pessoas = [], itens = []) => P.podeEstarErrado(escrito, achado(escrito, pessoas, itens));
  assert.equal(errado("jim carey", [gente("Jim Carey", 20)], [filme("Jim Carey", 1)]), true);
  assert.equal(errado("jim carrey", [gente("Jim Carrey", 20_000)]), false);
  assert.equal(errado("vidas secas", [], [filme("Vidas Secas", 100)]), false, "é o nome de um título");
  assert.equal(errado("senhor dos", [], [filme("O Senhor dos Anéis", 29_000)]), false);
  assert.equal(errado("scorcese", [], [filme("Cassino", 7_000, "Casino")]), true, "o título que veio não tem isso no nome");
  assert.deepEqual([errado("vidas"), errado("spilberg")], [false, true], "a palavra curta é quase sempre o começo de um título");

  assert.deepEqual(P.pedacosDe("Jim Carey"), ["jim c", "carey"]);
  assert.deepEqual(P.pedacosDe("schwarzeneger"), ["schw"]);
  const parecido = (escrito, ...pessoas) => nomeDe(P.oMaisParecido(escrito, P.pessoasAchadas(pessoas, escrito)));
  assert.equal(parecido("jim carey", gente("Jim Carter", 9_000), gente("Jim Carrey", 20_000)), "Jim Carrey");
  assert.equal(parecido("quentin tarentino", gente("Quentin Tarantino", 30_000)), "Quentin Tarantino");
  assert.equal(parecido("schwarzeneger", gente("Arnold Schwarzenegger", 15_000)), "Arnold Schwarzenegger");
  assert.equal(parecido("hitchcok", gente("Paul Hitchcock", 20_000, { popularity: 0.4 }), gente("Alfred Hitchcock", 9_000)), "Alfred Hitchcock", "o que mais se procura");
  assert.equal(parecido("jim carey", gente("Jim Carley", 90)), null, "desconhecido por desconhecido, fica o que ela escreveu");
  assert.equal(parecido("joana prado", gente("Joana Braga", 9_000)), null);
  assert.deepEqual([P.temConhecido([filme("A", 299)]), P.temConhecido([filme("A", 299), filme("B", 300)])], [false, true]);
});

test("os trabalhos são os filmes e as séries que a pessoa fez, sem visita, entrevista nem repetição, do mais visto ao menos visto", () => {
  const credito = (media_type, id, vote_count, resto) => ({ media_type, id, vote_count, ...resto });
  const trabalhos = (known_for_department, cast, crew = []) => P.trabalhosDe({ known_for_department, combined_credits: { cast, crew } }).map((c) => c.id);
  const ator = [
    credito("movie", 1, 50, { character: "Tom", order: 3 }),
    credito("movie", 2, 900, { character: "Paul", order: 0 }),
    credito("tv", 3, 700, { character: "Jonas", episode_count: 3 }),
    credito("tv", 4, 800, { character: "Vizinho", episode_count: 2 }),
    credito("tv", 5, 800, { character: "Self - Guest", episode_count: 40 }),
    credito("movie", 6, 800, { character: "Himself", order: 4 }),
    credito("movie", 7, 20, { character: "Self", order: 0 }),
    credito("movie", 8, 800, { character: "Paul (archive footage)", order: 1 }),
    credito("movie", 9, 800, { character: "Vilão", adult: true, order: 1 }),
  ];
  const equipe = [credito("movie", 2, 900, { job: "Producer", department: "Production" }), credito("movie", 10, 400, { job: "Director", department: "Directing" }), credito("movie", 11, 400, { job: "Producer", department: "Production" })];
  assert.deepEqual(trabalhos("Acting", ator, equipe), [2, 3, 10, 1, 7], "o filme que dirigiu também, e o documentário sobre a própria pessoa");
  const escritas = [credito("movie", 20, 9, { job: "Novel", department: "Writing" }), credito("movie", 20, 9, { job: "Screenplay", department: "Writing" }), credito("tv", 21, 5, { job: "Creator", department: "Creator", episode_count: 1 })];
  assert.deepEqual(trabalhos("Writing", [], escritas), [20, 21]);
  assert.deepEqual(trabalhos("Acting", [credito("movie", 30, 5, { character: "Self", order: 2 }), credito("tv", 31, 9, { character: "Self", episode_count: 1 })]), [31, 30], "de quem só aparece como ele mesmo, tudo");
  assert.deepEqual(P.trabalhosDe({}), []);
});

test("a frase diz com ou de, e o que a pessoa faz vai sem gênero", () => {
  assert.equal(P.dizerTrabalhos({ nome: "Jim Carrey", faz: "Acting" }, "filme"), "Filmes com Jim Carrey");
  assert.equal(P.dizerTrabalhos({ nome: "Vince Gilligan", faz: "Writing" }, "serie"), "Séries de Vince Gilligan");
  assert.deepEqual(["Acting", "Directing", "Writing", "Sound", "Crew", ""].map((faz) => P.oQueFaz({ faz })), ["Elenco", "Direção", "Roteiro", "Música", "Cinema e TV", "Cinema e TV"]);
});
