/**
 * A ordem de assistir das sagas: a leitura da tabela das franquias, a busca pelo nome com o elenco de prova e o nome dos animes. O TMDB
 * daqui é inventado: os números são os da tabela, e os títulos, as datas e os elencos, de cada teste.
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { ErroDaFonte } from "../publico/js/base.js";
import { franquiaDe, franquias } from "../publico/js/franquias.js";
import { temporadasDe } from "../publico/js/item_tmdb.js";
import { criarSagas } from "../publico/js/saga.js";

const TIPO = { f: ["filme", "movie"], s: ["serie", "tv"] };
/** Um elenco: "Ana: Lia, Bia: Rita" é a Ana no papel da Lia e a Bia no da Rita. */
const elenco = (papeis) => ({ cast: papeis.split(", ").map((par) => par.split(": ")).map(([nome, character]) => ({ id: nome, character, roles: [{ character }] })) });
const ANIME = { original_language: "ja", genre_ids: [16] };

/**
 * Um TMDB com estes títulos, {"f1": ["Nome", "2001-02-03", campos]}, e estas coleções, {número: ["f1", "f2"]}. A `ordem(qual)` diz o que
 * vem antes e depois de um deles, pelo nome: com ~ o opcional, com = a outra versão da história, e com "até" a série que não precisa ter
 * sido vista inteira. No fim vão, quando valem, o "de novo" e o "soltos" da saga.
 */
function tmdbCom(titulos, colecoes = {}) {
  const perguntas = [];
  const itens = new Map(Object.entries(titulos).map(([qual, [nome, dia, campos]]) => {
    const filme = qual[0] === "f";
    const daColecao = Object.keys(colecoes).find((id) => colecoes[id].includes(qual));
    return [qual, {
      id: Number(qual.slice(1)), original_language: "en", genre_ids: [18], vote_count: 500,
      ...(filme ? { title: nome, original_title: nome, release_date: dia } : { name: nome, original_name: nome, first_air_date: dia }),
      ...(daColecao && { belongs_to_collection: { id: Number(daColecao) } }),
      ...campos,
    }];
  }));
  const pedir = async (caminho, params, sinal) => {
    perguntas.push(caminho);
    sinal?.throwIfAborted();
    const [lado, numero, , temporada] = caminho.split("/");
    if (lado === "collection") return { parts: colecoes[numero].map((qual) => itens.get(qual)) };
    if (lado === "search") {
      const letra = numero === "tv" ? "s" : "f";
      const achados = [...itens].filter(([qual, item]) => qual[0] === letra && [item.title, item.name, item.original_title, item.original_name].some((nome) => nome?.includes(params.query)));
      return { total_pages: 1, results: achados.map(([, { seasons, credits, aggregate_credits, belongs_to_collection, ...item }]) => item) };
    }
    const item = itens.get(`${lado === "tv" ? "s" : "f"}${numero}`);
    if (!item) throw new ErroDaFonte("sumiu");
    return temporada ? { episodes: (item.episodios?.[temporada] || []).map((air_date) => ({ air_date })) } : item;
  };
  const sagaDe = criarSagas({ pedir, lingua: "pt-BR", resumir: ({ item, tipo }) => ({ nome: item.title || item.name, tipo }) });
  const emPalavras = ({ nome, opcional, outraVersao, ate }) => `${opcional ? "~" : ""}${outraVersao ? "=" : ""}${nome}${ate ? ` até T${ate.temporada} E${ate.episodio}` : ""}`;
  const ordem = async (qual, sinal) => {
    const { antes, depois, deNovo, soltos } = await sagaDe(itens.get(qual), TIPO[qual[0]][0], sinal);
    return [antes.map(emPalavras), depois.map(emPalavras), ...(deNovo ? ["de novo"] : []), ...(soltos ? ["soltos"] : [])];
  };
  return { ordem, perguntas, itens };
}

/* A tabela das franquias. */

test("a tabela inteira é escrita como o começo dela explica, e cada título é de uma franquia só", () => {
  const [, tabela] = readFileSync(new URL("../publico/js/franquias.js", import.meta.url), "utf8").match(/const FRANQUIAS = `\n([\s\S]*?)`;/);
  const linhas = tabela.replaceAll("\n    ", " ").split("\n").filter(Boolean);
  assert.equal(franquias.length, linhas.length);
  linhas.forEach((linha, i) => {
    const [, nome, estrela, texto] = linha.match(/^ {2}(\S[^:*]*)(\*?): (.+)$/) || assert.fail(linha);
    const partes = texto.split(" ");
    assert.deepEqual(partes.filter((parte) => !/^(~?!?=?\()?~?!?=?\^?[cfs]\d+\)*$/.test(parte)), [], nome);
    assert.equal(texto.split("(").length, texto.split(")").length, `${nome}: os parênteses`);
    assert.deepEqual([franquias[i].nome, franquias[i].soltos, franquias[i].citados.length], [nome, estrela === "*", partes.length]);
  });

  // Quem é das duas histórias está nas duas linhas, e a ordem dele é a da linha em que ele não está de visita.
  const deCasa = new Map();
  for (const { nome, citados } of franquias) for (const { id, visita } of citados) if (!visita) deCasa.set(id, new Set(deCasa.get(id)).add(nome));
  for (const [id, nomes] of deCasa) assert.deepEqual([...nomes], [franquiaDe(id).nome], id);
  const visitas = franquias.flatMap(({ nome, citados }) => citados.filter((c) => c.visita).map((c) => [c.id, nome]));
  assert.ok(visitas.length > 5);
  // O filme pode ser de casa em outra linha só pela coleção dele, que é o TMDB quem diz.
  for (const [id, nome] of visitas) assert.ok(deCasa.has(id) ? !deCasa.get(id).has(nome) : id.startsWith("filme-"), `${nome} chama ${id}`);
});

test("de que franquia é um título: pelo número dele ou pelo da coleção dele", () => {
  assert.equal(franquiaDe("serie-1396").nome, "Breaking Bad");
  assert.equal(franquiaDe("filme-438631", 726871).nome, "Duna");
  assert.equal(franquiaDe("filme-1", 726871).nome, "Duna", "o que a coleção ainda vai ganhar também");
  assert.equal(franquiaDe("filme-1", 2), null);
});

test("a franquia com filmes e série: na ordem da estreia, com a série até onde ela já tinha ido", async () => {
  const semanas = (dia, n) => Array.from({ length: n }, (_, i) => new Date(Date.parse(dia) + i * 7 * 86_400_000).toISOString().slice(0, 10));
  const duna = tmdbCom({
    f438631: ["Um", "2021-09-15"], f693134: ["Dois", "2024-02-27"], f1170608: ["Três", "2026-12-16"], f9: ["Sem data", ""],
    s90228: ["A Série", "2024-11-17", { status: "Returning Series", last_episode_to_air: { season_number: 1 }, episodios: { 1: semanas("2024-11-17", 6) },
      seasons: [{ season_number: 0, episode_count: 3 }, { season_number: 1, episode_count: 6, air_date: "2024-11-17" }, { season_number: 2, episode_count: 8, air_date: null }] }],
  }, { 726871: ["f693134", "f9", "f1170608", "f438631"] });
  assert.deepEqual(await duna.ordem("f1170608"), [["Um", "Dois", "A Série até T1 E6"], []], "a temporada só anunciada não segura ninguém");
  assert.deepEqual(await duna.ordem("s90228"), [["Um", "Dois"], ["Três"]]);
  assert.deepEqual(await duna.ordem("f438631"), [[], ["Dois", "A Série", "Três"]], "quem não tem data ainda não tem lugar");
  assert.deepEqual(await duna.ordem("f9"), [["Um", "Dois", "A Série até T1 E6", "Três"], []], "a não ser no fim, na própria ficha");
  assert.equal(duna.perguntas.filter((p) => p === "collection/726871").length, 1, "a franquia é montada uma vez só");
});

test("os complementos da tabela: opcionais para todos, e quem tem uma história só dele não pede os outros", async () => {
  const bb = tmdbCom({ s1396: ["Química", "2008-01-20", { status: "Ended", last_air_date: "2013-09-29" }], s60059: ["Advogado", "2015-02-08", { status: "Ended", last_air_date: "2022-08-15" }], f559969: ["Estrada", "2019-10-11"] });
  assert.deepEqual(await bb.ordem("f559969"), [["Química", "~Advogado"], []]);
  assert.deepEqual(await bb.ordem("s60059"), [["Química"], ["Estrada"]], "o complemento precisa da história");
  assert.deepEqual(await bb.ordem("s1396"), [[], ["~Advogado", "Estrada"]]);

  // Uma história à parte, entre parênteses: dentro dela, um precisa do outro, e ninguém de fora precisa deles.
  const naGalaxia = tmdbCom({
    f1: ["Episódio 1", "1977-05-25"], f2: ["Episódio 2", "2019-12-18"], f330459: ["O Golpe", "2016-12-14"],
    s82856: ["O Caçador", "2019-11-12", { status: "Ended", last_air_date: "2019-12-27" }], s115036: ["O Vilão", "2021-12-29"], f1228710: ["O Caçador, o filme", "2026-05-20"],
  }, { 10: ["f1", "f2"] });
  assert.deepEqual(await naGalaxia.ordem("s115036"), [["Episódio 1", "~O Golpe", "O Caçador", "Episódio 2"], ["O Caçador, o filme"]]);
  assert.deepEqual(await naGalaxia.ordem("f2"), [["Episódio 1", "~O Golpe", "~O Caçador"], ["~O Vilão", "~O Caçador, o filme"]]);

  // O que não precisa de ninguém: todos os outros são opcionais para ele, os de antes e os de depois.
  const naUnidade = tmdbCom({ s549: ["A Primeira", "1990-09-13"], s2734: ["A Unidade", "1999-09-20"], s4601: ["A Outra", "2001-09-30"] });
  assert.deepEqual(await naUnidade.ordem("s4601"), [["~A Primeira", "~A Unidade"], []]);
  assert.deepEqual(await naUnidade.ordem("s549"), [[], ["~A Unidade", "~A Outra"]]);

  // E a história à parte que não precisa das de fora: dentro dela, a ordem continua valendo.
  const brinquedos = tmdbCom({ f1: ["Bonecos", "1995-10-30"], f2: ["Bonecos 2", "1999-10-30"], f16187: ["O Patrulheiro", "2000-08-08"], s3744: ["O Patrulheiro, a série", "2000-10-02"], f3: ["Bonecos 3", "2010-06-16"] }, { 10194: ["f1", "f2", "f3"] });
  assert.deepEqual(await brinquedos.ordem("s3744"), [["~Bonecos", "~Bonecos 2", "O Patrulheiro"], ["~Bonecos 3"]]);
  assert.deepEqual(await brinquedos.ordem("f3"), [["Bonecos", "Bonecos 2", "~O Patrulheiro", "~O Patrulheiro, a série"], []]);
});

test("a outra versão da história: aparece na ordem de todos, e diz que conta tudo de novo", async () => {
  // A que o Rafael quer depois das outras: ela espera os filmes, e nenhum deles espera por ela.
  const magia = tmdbCom({ f671: ["A Pedra", "2001-11-16"], f672: ["A Câmara", "2002-11-13"], f259316: ["Os Animais", "2016-11-16"], s224377: ["A Série", "2026-12-25"] }, { 1241: ["f671", "f672"], 435259: ["f259316"] });
  assert.deepEqual(await magia.ordem("s224377"), [["A Pedra", "A Câmara", "~Os Animais"], [], "de novo"]);
  assert.deepEqual(await magia.ordem("f671"), [[], ["A Câmara", "~Os Animais", "=A Série"]]);

  // As que ninguém espera, e que não esperam ninguém: a de 1984 é uma, e as duas minisséries, que são uma história só, outra.
  const duna = tmdbCom({ f841: ["O Antigo", "1984-12-14"], s19566: ["Minissérie", "2000-12-03", { status: "Ended", last_air_date: "2000-12-05" }], s9156: ["Minissérie 2", "2003-03-16"], f438631: ["Um", "2021-09-15"], f693134: ["Dois", "2024-02-27"], s90228: ["A Série", "2024-11-17"] }, { 726871: ["f438631", "f693134"] });
  assert.deepEqual(await duna.ordem("f438631"), [["~=O Antigo", "~=Minissérie", "~=Minissérie 2"], ["Dois", "A Série"]]);
  assert.deepEqual(await duna.ordem("f841"), [[], ["~=Minissérie", "~=Minissérie 2", "~=Um", "~=Dois", "~=A Série"], "de novo"]);
  assert.deepEqual(await duna.ordem("s9156"), [["~=O Antigo", "Minissérie"], ["~=Um", "~=Dois", "~=A Série"]], "a segunda continua a primeira, e não conta nada de novo");
});

test("a franquia em que cada um é uma história inteira: ninguém espera ninguém, menos quem continua outro", async () => {
  const cachorro = tmdbCom({
    s926: ["O Desenho", "1969-09-13"], s1069: ["Os Fantasmas", "1985-09-07", { status: "Ended", last_air_date: "1985-12-07" }], f9637: ["O Filme", "2002-06-14"], s652: ["O Novo Desenho", "2002-09-14"],
    f11024: ["O Filme 2", "2004-03-24"], f560066: ["O Último Fantasma", "2019-02-05"], s126725: ["A Amiga", "2023-01-12"],
  }, { 86860: ["f9637", "f11024"], 762458: [], 633815: [] });
  assert.deepEqual(await cachorro.ordem("s652"), [["~O Desenho", "~Os Fantasmas", "~O Filme"], ["~O Filme 2", "~O Último Fantasma", "~=A Amiga"], "soltos"]);
  assert.deepEqual((await cachorro.ordem("f11024"))[0], ["~O Desenho", "~Os Fantasmas", "O Filme", "~O Novo Desenho"], "a continuação espera o filme que ela continua");
  assert.deepEqual((await cachorro.ordem("f560066"))[0], ["~O Desenho", "Os Fantasmas", "~O Filme", "~O Novo Desenho", "~O Filme 2"]);
  assert.deepEqual((await cachorro.ordem("s126725")).slice(1), [[], "de novo", "soltos"]);
});

test("a série que parou e voltou só segura o filme até onde ele a alcança", async () => {
  const dias = (...faixas) => faixas.flatMap(([dia, n]) => Array.from({ length: n }, (_, i) => new Date(Date.parse(dia) + i * 7 * 86_400_000).toISOString().slice(0, 10)));
  const com = (dia, campos) => tmdbCom({ s1396: ["Série", "2008-01-06", { status: "Returning Series", ...campos }], f559969: ["Filme", dia] });
  const seasons = [{ season_number: 1, episode_count: 10, air_date: "2008-01-06" }, { season_number: 2, episode_count: 10, air_date: "2009-01-04" }];
  const episodios = { 1: dias(["2008-01-06", 10]), 2: dias(["2009-01-04", 5], ["2009-06-07", 5]) };
  const antes = async (dia, campos = { seasons, episodios }) => (await com(dia, campos).ordem("f559969"))[0];
  assert.deepEqual(await antes("2008-02-01"), ["Série até T1 E1"], "no meio da primeira, basta ter começado");
  assert.deepEqual(await antes("2008-06-01"), ["Série até T1 E10"]);
  assert.deepEqual(await antes("2009-01-20"), ["Série até T1 E10"], "a segunda mal começou");
  assert.deepEqual(await antes("2009-04-01"), ["Série até T2 E5"], "a primeira parte dela já tinha acabado");
  assert.deepEqual(await antes("2009-12-01"), ["Série até T2 E10"]);
  assert.deepEqual(await antes("2009-12-01", { seasons, episodios, status: "Ended", last_air_date: "2009-07-05" }), ["Série"], "a que acabou, inteira");
  assert.deepEqual(await antes("2008-06-01", { seasons }), ["Série até T1 E10"], "sem as datas dos episódios, vale um por semana");
  assert.deepEqual(await antes("2008-06-01", {}), ["Série"], "sem as temporadas, não há como contar");
});

test("as temporadas de uma série: a sem data fica entre as vizinhas, e a só anunciada não conta", () => {
  const seasons = [{ season_number: 0, episode_count: 9 }, { season_number: 2, episode_count: 10 }, { season_number: 1, episode_count: 10, air_date: "2020-01-01" }, { season_number: 3, episode_count: 5, air_date: "2020-05-20" }, { season_number: 4, episode_count: 8 }, { season_number: 5, episode_count: 0 }];
  const item = { first_air_date: "2020-01-01", seasons, last_episode_to_air: { season_number: 3 } };
  assert.deepEqual(temporadasDe(item).map((t) => [t.temporada, t.dia]), [[1, "2020-01-01"], [2, "2020-03-11"], [3, "2020-05-20"]]);
  assert.deepEqual(temporadasDe({ first_air_date: "2020-01-01", seasons: [{ season_number: 1, episode_count: 4 }, { season_number: 2, episode_count: 4 }] }).map((t) => t.dia), ["2020-01-01", "2020-01-29"], "uma por semana, quando ninguém disse nada");
  assert.deepEqual(temporadasDe({}), []);
});

/* A busca pelo nome, para quem não está na tabela. */

const FAMILIA = elenco("Ana: Lia Prado, Bia: Rita, Caio: Inspetor Souza, Davi: Tom");

test("sem tabela, a mesma história é a que continua o nome e tem três atores nos mesmos papéis", async () => {
  const farol = tmdbCom({
    s1: ["Farol", "2010-03-01", { aggregate_credits: FAMILIA, status: "Ended", last_air_date: "2012-05-01" }],
    f2: ["Farol: O Filme", "2014-06-01", { credits: elenco("Bia: Rita (voice), Caio: Souza, Davi: Tom / Narrador, Eva: Mar") }],
    s3: ["Farol 2", "2016-02-01", { aggregate_credits: elenco("Ana: Lia, Bia: Rita, Caio: Souza, Gil: Zeca, Hugo: Leo") }],
    f4: ["Farol Aceso", "2015-01-01", { credits: FAMILIA }],
    f5: ["Farol: Outra Gente", "2015-02-01", { credits: elenco("Ana: Lia, Bia: Rita, Eva: Mar") }],
    f6: ["Farol: O Dublado", "2015-03-01", { credits: elenco("Ana: Fada, Bia: Bruxa, Caio: Rei, Davi: Bobo") }],
    f7: ["Farol: Os Bastidores", "2015-04-01", { credits: FAMILIA, genre_ids: [99] }],
    f8: ["Farol: Em Outra Língua", "2015-05-01", { credits: FAMILIA, original_language: "de" }],
    f9: ["Farol: O Que Ninguém Viu", "2015-06-01", { credits: FAMILIA, vote_count: 3 }],
    f10: ["Farol", "2010-05-01", { credits: FAMILIA, vote_count: 400 }],
  });
  assert.deepEqual(await farol.ordem("s1"), [[], ["Farol: O Filme", "Farol 2"]]);
  assert.deepEqual(await farol.ordem("f2"), [["Farol"], ["Farol 2"]], "a segunda série não tem três papéis do filme, mas tem os da primeira, que o liga a ela");
  assert.deepEqual(await farol.ordem("s3"), [["Farol", "Farol: O Filme"], []], "e a obra de mesmo nome, montada como filme, não conta duas vezes");
  const so = tmdbCom({ f1: ["Sozinho", "2010-01-01"] });
  assert.deepEqual(await so.ordem("f1"), [[], []]);
  assert.deepEqual(so.perguntas, ["search/tv"], "o filme sem coleção e sem série com o nome dele não gasta mais nada");
});

test("sem tabela, a coleção de um filme vem inteira, com a série que a continua e o filme que sai ano que vem", async () => {
  const serra = tmdbCom({
    f1: ["Serra Azul", "2001-01-01", { credits: FAMILIA }], f2: ["Serra Azul 2", "2003-01-01", { credits: FAMILIA }], f3: ["Serra Azul 3", "2099-01-01", { credits: FAMILIA }],
    f4: ["Serra Azul 4", "", { credits: FAMILIA }], s5: ["Serra Azul: A Série", "2002-01-01", { aggregate_credits: FAMILIA, status: "Ended", last_air_date: "2002-04-01" }],
  }, { 7: ["f2", "f4", "f1", "f3"] });
  assert.deepEqual(await serra.ordem("f2"), [["Serra Azul", "Serra Azul: A Série"], ["Serra Azul 3"]]);
  const quantas = serra.perguntas.length;
  assert.deepEqual(await serra.ordem("f1"), [[], ["Serra Azul: A Série", "Serra Azul 2", "Serra Azul 3"]]);
  assert.equal(serra.perguntas.length, quantas, "os da mesma coleção já estão montados");
});

test("a novidade que continua uma franquia da tabela segue a linha dela, e ninguém precisa da novidade", async () => {
  const bb = tmdbCom({
    s1396: ["Química", "2008-01-20", { aggregate_credits: FAMILIA, status: "Ended", last_air_date: "2013-09-29" }], s60059: ["Advogado", "2015-02-08", { status: "Ended", last_air_date: "2022-08-15" }],
    f559969: ["Estrada", "2019-10-11"], s77: ["Química: A Volta", "2027-01-01", { aggregate_credits: FAMILIA }],
  });
  assert.deepEqual(await bb.ordem("s77"), [["Química", "~Advogado", "Estrada"], []]);
});

test("a pergunta que falha não fica guardada, quem desiste não atrapalha os outros, e nunca vão mais de dez ao mesmo tempo", async () => {
  const pecas = Object.fromEntries(Array.from({ length: 40 }, (_, i) => [`f${i + 1}`, [`Peça ${i + 1}`, `${1980 + i}-01-01`]]));
  let [juntas, maximo, quebrada] = [0, 0, true];
  const { itens } = tmdbCom(pecas, { 5: Object.keys(pecas) });
  const pedir = async (caminho) => {
    maximo = Math.max(maximo, ++juntas);
    await new Promise((ok) => setTimeout(ok, 1));
    juntas--;
    const [lado, numero] = caminho.split("/");
    if (lado === "collection" && quebrada) throw new ErroDaFonte("fora");
    return lado === "collection" ? { parts: [...itens.values()] } : lado === "search" ? { results: [] } : itens.get(`f${numero}`);
  };
  const sagaDe = criarSagas({ pedir, lingua: "pt-BR", resumir: ({ item }) => item.title });
  await assert.rejects(sagaDe(itens.get("f3"), "filme"), { motivo: "fora" });
  quebrada = false;
  const quemDesiste = new AbortController();
  const desistiu = sagaDe(itens.get("f3"), "filme", quemDesiste.signal);
  const ficou = sagaDe(itens.get("f4"), "filme");
  quemDesiste.abort(new Error("fechou a ficha"));
  await assert.rejects(desistiu, { message: "fechou a ficha" });
  assert.deepEqual([(await ficou).antes.length, (await ficou).depois.length], [3, 36]);
  assert.equal(maximo, 10);
});

/* Os animes, pelo começo do nome original. */

test("um anime acha a saga pelo nome original, na ordem, com os filmes, e sem quem só tem o nome parecido", async () => {
  const esferas = tmdbCom({
    s1: ["Esferas", "1986-02-26", { ...ANIME, original_name: "エスフェラス", status: "Ended", last_air_date: "1989-04-19", vote_count: 4000 }],
    f2: ["Esferas: O Castelo", "1987-07-18", { ...ANIME, original_title: "劇場版 エスフェラス 魔神城", vote_count: 300 }],
    s3: ["Esferas Z", "1989-04-26", { ...ANIME, original_name: "エスフェラスZ", vote_count: 4000 }],
    f4: ["Esferas Z: O Retorno", "2015-04-18", { ...ANIME, original_title: "エスフェラスZ 復活", vote_count: 900 }],
    f5: ["Esferas: Especial de TV", "1988-01-01", { ...ANIME, original_title: "エスフェラス 特別編", vote_count: 20 }],
    f6: ["Esferas: O Curta", "1988-02-01", { ...ANIME, original_title: "エスフェラス 短編", runtime: 12, vote_count: 300 }],
    f7: ["Esferas: O Resumo", "1990-02-01", { ...ANIME, original_title: "エスフェラス 総集編", vote_count: 300, keywords: { keywords: [{ id: 12197 }] } }],
    s8: ["Esferas do Destino", "1995-01-01", { ...ANIME, original_name: "運命の輪", vote_count: 4000 }],
    f9: ["Esferas com Atores", "2009-03-12", { original_title: "Esferas com Atores" }],
  });
  assert.deepEqual(await esferas.ordem("f4"), [["Esferas", "Esferas: O Castelo", "Esferas Z", "~Esferas: O Resumo"], []]);
  assert.deepEqual(await esferas.ordem("s1"), [[], ["Esferas: O Castelo", "Esferas Z", "~Esferas: O Resumo", "Esferas Z: O Retorno"]]);
  assert.deepEqual(await esferas.ordem("s8"), [[], []], "o nome daqui igual não basta");
});

test("a série de mesmo nome que recomeça a história parte a ordem em duas, e cada parte é outra versão para a outra", async () => {
  const nova = { ...ANIME, original_name: "ひかり", vote_count: 4000 };
  const luz = tmdbCom({
    s1: ["Hikari", "1998-01-01", { ...nova, status: "Ended", last_air_date: "1999-01-01" }],
    f2: ["Hikari: O Filme", "2000-01-01", { ...ANIME, original_title: "ひかり 終章", vote_count: 900 }],
    s3: ["Hikari", "2018-01-01", nova],
    f4: ["Hikari: O Novo Filme", "2020-01-01", { ...ANIME, original_title: "ひかり 新章", vote_count: 900 }],
  });
  assert.deepEqual(await luz.ordem("f4"), [["~=Hikari", "~=Hikari: O Filme", "Hikari"], []]);
  assert.deepEqual(await luz.ordem("s3"), [["~=Hikari", "~=Hikari: O Filme"], ["Hikari: O Novo Filme"], "de novo"]);
  assert.deepEqual(await luz.ordem("f2"), [["Hikari"], ["~=Hikari", "~=Hikari: O Novo Filme"]]);
});

test("o filme que é a pré-estreia da série não vem antes dela, e o de outro nome vem pela coleção", async () => {
  const mar = tmdbCom({
    s1: ["Umi", "2005-04-01", { ...ANIME, original_name: "うみのうた", vote_count: 2000 }],
    f2: ["Umi: A Pré-estreia", "2005-03-10", { ...ANIME, original_title: "うみのうた 先行上映", vote_count: 300 }],
    f3: ["Umi: A Ilha", "2007-01-01", { ...ANIME, original_title: "うみのうた 島", vote_count: 300 }],
    f4: ["A Última Onda", "2009-01-01", { ...ANIME, original_title: "最後の波", vote_count: 300 }],
  }, { 8: ["f3", "f4"] });
  assert.deepEqual(await mar.ordem("f4"), [["Umi", "Umi: A Ilha"], []]);
  assert.deepEqual(await mar.ordem("s1"), [[], ["Umi: A Ilha", "A Última Onda"]]);
});
