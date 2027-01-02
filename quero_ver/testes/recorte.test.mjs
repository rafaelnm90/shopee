/** A leitura do que se escreve na lupa quando não é um nome: a época, o gênero, o tipo e o streaming (recorte.js). */

import assert from "node:assert/strict";
import { test } from "node:test";

import { NOMES_DOS_GENEROS, pedidoDoGenero } from "../publico/js/generos.js";
import { dizerRecorte, epocaDita, lerRecorte } from "../publico/js/recorte.js";
import { SERVICOS } from "../publico/js/servicos.js";

const AGORA = 2027;
/** O que o app entende de um texto, na frase que ele mostra; null é que o texto é um nome. */
const entende = (texto) => {
  const recorte = lerRecorte(texto, AGORA);
  return recorte && dizerRecorte(recorte, recorte.tipo || recorte.tipos[0], AGORA);
};
const conferir = (esperadas) => {
  for (const [texto, frase] of Object.entries(esperadas)) assert.equal(entende(texto), frase, texto);
};

test("a década, dita de todo jeito", () => {
  const noventa = ["anos 90", " Anos 90 ", "filmes dos anos 90", "filme anos 90", "década de 90", "filmes da decada de 1990", "anos noventa", "90s", "90's", "filmes de 90", "anos 1990", "filmes lançados nos anos 90"];
  for (const texto of noventa) assert.equal(entende(texto), "Filmes dos anos 90", texto);
  conferir({
    "anos 2000": "Filmes dos anos 2000", "anos 00": "Filmes dos anos 2000", "anos 10": "Filmes dos anos 2010", "anos 20": "Filmes dos anos 2020", "anos 30": "Filmes dos anos 30",
    "anos 80 e 90": "Filmes dos anos 80 e 90", "séries de 80 e 90": "Séries dos anos 80 e 90", "anos 90 e 2000": "Filmes dos anos 90 e 2000", "anos 70, 80 e 90": "Filmes de 1970 a 1999",
    "dos anos 80 até os anos 2000": "Filmes de 1980 a 2009",
  });
  assert.deepEqual(["anos 90", "anos 80 e 90", "anos 20"].map((texto) => lerRecorte(texto, AGORA).anos), ["1990-1999", "1980-1999", "2020-2029"]);
  assert.deepEqual([2029, 2030].map((agora) => lerRecorte("anos 30", agora).anos), ["1930-1939", "2030-2039"], "a década que já começou é a mais nova");
});

test("um ano só, de um ano a outro, antes, depois e os novos", () => {
  conferir({
    1994: "Filmes de 1994", "filmes de 1994": "Filmes de 1994", "ano de 1999": "Filmes de 1999", "ano 2000": "Filmes de 2000", "dois mil": "Filmes de 2000",
    "1990 a 1995": "Filmes de 1990 a 1995", "1990-1995": "Filmes de 1990 a 1995", "entre 1990 e 1995": "Filmes de 1990 a 1995", "1995 a 1990": "Filmes de 1990 a 1995",
    "antes de 1980": "Filmes de antes de 1980", "antes dos anos 80": "Filmes de antes de 1980", "filmes antigos": "Filmes de antes de 1980", "até 1985": "Filmes até 1985",
    "depois de 2010": "Filmes de 2011 para cá", "depois dos anos 90": "Filmes de 2000 para cá", "desde 2015": "Filmes de 2015 para cá", "a partir dos anos 2000": "Filmes de 2000 para cá",
    "de 2015 pra cá": "Filmes de 2015 para cá", "anos 90 até hoje": "Filmes de 1990 para cá", "lançamentos de terror": "Filmes de terror de 2026 para cá", "séries novas": "Séries de 2026 para cá",
  });
  assert.equal(lerRecorte("antes de 1980", AGORA).anos, "1-1979");
  assert.equal(epocaDita("1-1985", AGORA), "até 1985");
  assert.deepEqual([2028, 2029].map((ano) => lerRecorte(`filmes de ${ano}`, AGORA)?.anos), ["2028-2028", undefined], "o que já tem data para o ano que vem conta");
  for (const texto of ["depois de 2027", "1994 para 1996"]) assert.equal(lerRecorte(texto, AGORA), null, texto);
});

test("o gênero, o tipo e o streaming, sozinhos ou com a época", () => {
  conferir({
    "comédia": "Filmes de comédia", "comédias dos anos 80": "Filmes de comédia dos anos 80", "comédia romântica anos 90": "Filmes de comédia e romance dos anos 90",
    "séries de terror e suspense": "Séries de suspense e terror", "ficção científica": "Filmes de ficção científica", "sci-fi anos 80": "Filmes de ficção científica dos anos 80",
    "velho oeste": "Filmes de faroeste", "filme policial": "Filmes de crime", "filmes para crianças": "Filmes de família",
    "documentários da netflix": "Documentários na Netflix", "sitcoms anos 90": "Sitcoms dos anos 90", "novela": "Novelas", "reality shows": "Realities",
    "desenhos anos 90": "Séries de animação dos anos 90", "filmes de desenho": "Filmes de animação", "animes de ação": "Animes de ação", "filme de anime": "Filmes de anime", "filmes de anime de fantasia": "Filmes de anime e fantasia",
    "filmes na HBO": "Filmes na HBO Max", "séries do globoplay": "Séries no Globoplay", "anos 90 no claro tv+": "Filmes dos anos 90 no Claro tv+", "terror na hbo max": "Filmes de terror na HBO Max",
    "melhores filmes dos anos 90": "Os melhores filmes dos anos 90", "melhores séries": "As melhores séries", "melhores animes": "Os melhores animes", "melhores documentários": "Os melhores documentários",
  });
  for (const nome of NOMES_DOS_GENEROS) assert.deepEqual(lerRecorte(nome, AGORA)?.genero, [nome], "o nome que o app dá ao gênero também vale na lupa");
});

test("um nome continua sendo um nome", () => {
  const nomes = ["", " ", "a", "anos", "anos 9", "anos 94", "90", "300", "2050", "12 homens", "Anos Incríveis", "Os Anos Dourados", "Guerra Mundial Z", "Crime e Castigo", "Mad Max", "2001: Uma Odisseia no Espaço",
    "O Ano Passado em Marienbad", "netflix", "HBO Max", "filmes", "séries", "melhores", "the last of us"];
  for (const texto of nomes) assert.equal(lerRecorte(texto, AGORA), null, texto);
});

test("quem diz o tipo fica com ele; quem não diz escolhe na tela, entre os que têm o gênero", () => {
  const tipos = (texto) => [lerRecorte(texto, AGORA).tipo, lerRecorte(texto, AGORA).tipos];
  assert.deepEqual(tipos("anos 90"), ["", ["filme", "serie"]]);
  assert.deepEqual(tipos("séries anos 90"), ["serie", ["filme", "serie"]]);
  assert.deepEqual(tipos("desenho"), ["serie", ["filme", "serie"]], "desenho costuma ser série");
  assert.deepEqual(tipos("filme de novela"), ["", ["serie"]], "não há filme com esse gênero");
});

test("o que também dá nome a filme, e o que só pode ser um recorte", () => {
  const podeSerNome = (texto) => lerRecorte(texto, AGORA).podeSerNome;
  for (const texto of ["1917", "Fantasia", "a família", "crime em família"]) assert.equal(podeSerNome(texto), true, texto);
  for (const texto of ["anos 90", "filmes de 1917", "melhores comédias", "terror na netflix", "1990 a 1995"]) assert.equal(podeSerNome(texto), false, texto);
});

test("todo streaming do app é entendido pelo nome", () => {
  for (const { id, nome } of SERVICOS) assert.equal(lerRecorte(`filmes no ${nome}`, AGORA)?.servico, id, nome);
});

test("os gêneros juntos viram um pedido só, e não há pedido quando um deles não existe naquele tipo", () => {
  assert.deepEqual(pedidoDoGenero("Família", "serie"), { with_genres: "10751|10762" });
  assert.deepEqual(pedidoDoGenero(["Família", "Comédia"], "serie"), { with_genres: "10751,35" });
  assert.deepEqual(pedidoDoGenero(["Comédia", "Romance"], "filme"), { with_genres: "35,10749" });
  assert.deepEqual(pedidoDoGenero(["Comédia", "Terror"], "serie"), { with_genres: "35", with_keywords: "315058|256183|12377|250593" });
  assert.deepEqual(pedidoDoGenero(["Terror", "Romance"], "serie"), { with_keywords: "315058,9840" });
  assert.equal(pedidoDoGenero(["Comédia", "Novela"], "filme"), null);
  assert.deepEqual(pedidoDoGenero([], "filme"), {});
});
