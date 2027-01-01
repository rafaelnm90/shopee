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
const DA_CASA = { production_companies: [{ id: 7 }] };

/**
 * Um TMDB com estes títulos, {"f1": ["Nome", "2001-02-03", campos]}, e estas coleções, {número: ["f1", "f2"]}. A `ordem(qual)` diz o que
 * vem antes e depois de um deles, pelo nome: com ~ o opcional, com = a outra versão da história, e com "até" a série que não precisa ter
 * sido vista inteira. No fim vão, quando valem, o "de novo" e o "inteiras" da saga. A tabela das franquias conhece o que estreou até o
 * dia `tabelaAte`.
 */
function tmdbCom(titulos, colecoes = {}, tabelaAte = undefined) {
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
    if (lado === "collection") return { parts: (colecoes[numero] || []).map((qual) => itens.get(qual)) };
    if (lado === "search") {
      const letra = numero === "tv" ? "s" : "f";
      const ano = String(params.first_air_date_year || params.primary_release_year || "");
      if (ano) perguntas.push(`${caminho} de ${ano}`);
      const achados = [...itens].filter(([qual, item]) => qual[0] === letra && (item.release_date || item.first_air_date || "").startsWith(ano)
        && [item.title, item.name, item.original_title, item.original_name].some((nome) => nome?.includes(params.query)));
      return { total_pages: 1, results: achados.map(([, { seasons, credits, aggregate_credits, belongs_to_collection, ...item }]) => item) };
    }
    const item = itens.get(`${lado === "tv" ? "s" : "f"}${numero}`);
    if (!item) throw new ErroDaFonte("sumiu");
    return temporada ? { episodes: (item.episodios?.[temporada] || []).map((air_date) => ({ air_date })) } : item;
  };
  const sagaDe = criarSagas({ pedir, lingua: "pt-BR", resumir: ({ item, tipo }) => ({ nome: item.title || item.name, tipo }), tabelaAte });
  const emPalavras = ({ nome, opcional, outraVersao, ate }) => `${opcional ? "~" : ""}${outraVersao ? "=" : ""}${nome}${ate ? ` até T${ate.temporada} E${ate.episodio}` : ""}`;
  const ordem = async (qual, sinal) => {
    const { antes, depois, deNovo, inteiras } = await sagaDe(itens.get(qual), TIPO[qual[0]][0], sinal);
    return [antes.map(emPalavras), depois.map(emPalavras), ...(deNovo ? ["de novo"] : []), ...(inteiras ? ["inteiras"] : [])];
  };
  return { ordem, perguntas, itens };
}

/* A tabela das franquias. */

test("a tabela inteira é escrita como o começo dela explica, e cada título é de uma franquia só", () => {
  const [, tabela] = readFileSync(new URL("../publico/js/franquias.js", import.meta.url), "utf8").match(/const FRANQUIAS = `\n([\s\S]*?)`;/);
  const linhas = tabela.replaceAll("\n    ", " ").split("\n").filter(Boolean);
  assert.equal(franquias.length, linhas.length);
  linhas.forEach((linha, i) => {
    const [, nome, marca, texto] = linha.match(/^ {2}(\S[^:*=]*)([*=]?): (.+)$/) || assert.fail(linha);
    const partes = texto.split(" ");
    assert.deepEqual(partes.filter((parte) => !/^(~?!?=?\^?\()?~?!?=?\^?[cfs]\d+\)*$/.test(parte)), [], nome);
    assert.equal(texto.split("(").length, texto.split(")").length, `${nome}: os parênteses`);
    const { inteiras, versoes, citados } = franquias[i];
    assert.deepEqual([franquias[i].nome, inteiras, versoes, citados.length], [nome, marca === "*", marca === "=", partes.length]);
  });

  // Quem é das duas histórias está nas duas linhas, e a ordem dele é a da linha em que ele não está de visita.
  const deCasa = new Map();
  for (const linha of franquias) for (const { id, visita } of linha.citados) if (!visita) deCasa.set(id, new Set(deCasa.get(id)).add(linha));
  for (const [id, linhas] of deCasa) assert.deepEqual([...linhas], [franquiaDe(id)], id);
  const visitas = franquias.flatMap((linha) => linha.citados.filter((c) => c.visita).map((c) => [c.id, linha]));
  assert.ok(visitas.length > 5);
  // Que filme é de que coleção só o TMDB diz: o filme pode ser de casa em outra linha pela dele, e a coleção, pelos filmes dela.
  for (const [id, linha] of visitas) assert.ok(deCasa.has(id) ? !deCasa.get(id).has(linha) : !id.startsWith("serie-"), `${linha.nome} chama ${id}`);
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
  assert.deepEqual(await duna.ordem("s19566"), [["~=O Antigo"], ["Minissérie 2", "~=Um", "~=Dois", "~=A Série"], "de novo"]);
  assert.deepEqual(await duna.ordem("f841"), [[], ["~=Minissérie", "~=Minissérie 2", "~=Um", "~=Dois", "~=A Série"]], "a primeira de todas não conta nada de novo");
  assert.deepEqual(await duna.ordem("s9156"), [["~=O Antigo", "Minissérie"], ["~=Um", "~=Dois", "~=A Série"]], "a segunda continua a primeira, e não conta nada de novo");
});

test("a linha das versões da mesma história: cada uma tem a ordem dela, e as outras aparecem no meio, sem ninguém precisar delas", async () => {
  const aranha = tmdbCom({
    s1482: ["Aranha", "1967-09-09"], f557: ["Aranha: O Filme", "2002-05-01"], f558: ["Aranha 2", "2004-06-25"], f1930: ["O Espetacular", "2012-06-23"],
    f1726: ["Homem de Lata", "2008-04-30"], f315635: ["Aranha: De Volta", "2017-07-05"],
  }, { 556: ["f557", "f558"], 125574: ["f1930"], 531241: ["f315635"] });
  const [desenho, primeiro, segundo, espetacular, deVolta] = ["Aranha", "Aranha: O Filme", "Aranha 2", "O Espetacular", "Aranha: De Volta"].map((nome) => `~=${nome}`);
  assert.deepEqual(await aranha.ordem("s1482"), [[], [primeiro, segundo, espetacular, deVolta]]);
  assert.deepEqual(await aranha.ordem("f557"), [[desenho], ["Aranha 2", espetacular, deVolta], "de novo"]);
  assert.deepEqual(await aranha.ordem("f558"), [[desenho, "Aranha: O Filme"], [espetacular, deVolta]], "quem continua uma versão precisa só dela");
  assert.deepEqual(await aranha.ordem("f315635"), [[desenho, primeiro, segundo, "Homem de Lata", espetacular], []], "quem está de visita segue a linha dele");
  assert.deepEqual(await aranha.ordem("f1726"), [[], ["Aranha: De Volta"]], "e os outros dela não têm nada com as versões dele");
});

test("a franquia em que cada um é uma história inteira segue a ordem como as outras, e só o complemento não segura ninguém", async () => {
  const cachorro = tmdbCom({
    s926: ["O Desenho", "1969-09-13"], s1069: ["Os Fantasmas", "1985-09-07", { status: "Ended", last_air_date: "1985-12-07" }], f9637: ["O Filme", "2002-06-14"], s652: ["O Novo Desenho", "2002-09-14"],
    f11024: ["O Filme 2", "2004-03-24"], f560066: ["O Último Fantasma", "2019-02-05"], s126725: ["A Amiga", "2023-01-12"],
  }, { 86860: ["f9637", "f11024"], 762458: [], 633815: [] });
  assert.deepEqual(await cachorro.ordem("s652"), [["O Desenho", "Os Fantasmas", "O Filme"], ["O Filme 2", "O Último Fantasma", "=A Amiga"], "inteiras"]);
  assert.deepEqual((await cachorro.ordem("f560066"))[0], ["O Desenho", "Os Fantasmas", "O Filme", "O Novo Desenho", "O Filme 2"], "o que continua um deles espera por todos");
  assert.deepEqual(await cachorro.ordem("s126725"), [["O Desenho", "Os Fantasmas", "O Filme", "O Novo Desenho", "O Filme 2", "O Último Fantasma"], [], "de novo", "inteiras"], "quem conta de novo é mais um da ordem");
  const trio = tmdbCom({ s607: ["Trio", "1998-11-18"], f59387: ["Trio: O Filme", "2002-07-03"], s12406: ["Trio Z", "2006-07-01"], s66149: ["Trio de Novo", "2016-04-04"] });
  assert.deepEqual(await trio.ordem("s12406"), [["Trio", "Trio: O Filme"], ["=Trio de Novo"], "de novo", "inteiras"]);
  assert.deepEqual(await trio.ordem("f59387"), [["Trio"], ["=Trio Z", "=Trio de Novo"], "inteiras"]);

  const desejos = tmdbCom({ s4630: ["Desejos", "2001-03-30"], f1: ["Desejos com Atores", "2011-07-09"], s247246: ["Desejos: Outra Vez", "2024-05-17"] }, { 765177: ["f1"] });
  assert.deepEqual(await desejos.ordem("s247246"), [["Desejos", "~Desejos com Atores"], [], "inteiras"]);
  assert.deepEqual(await desejos.ordem("f1"), [["Desejos"], ["Desejos: Outra Vez"], "inteiras"]);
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
    s1: ["Farol", "2010-03-01", { aggregate_credits: FAMILIA, status: "Ended", last_air_date: "2012-05-01", production_companies: [{ id: 1 }] }],
    f2: ["Farol: O Filme", "2014-06-01", { credits: elenco("Bia: Rita (voice), Caio: Souza, Davi: Tom / Narrador, Eva: Mar") }],
    s3: ["Farol 2", "2016-02-01", { aggregate_credits: elenco("Ana: Lia, Bia: Rita, Caio: Souza, Gil: Zeca, Hugo: Leo") }],
    f4: ["Farol Aceso", "2015-01-01", { credits: FAMILIA }],
    f5: ["Farol: Outra Gente", "2015-02-01", { credits: elenco("Ana: Lia, Bia: Rita, Eva: Mar"), production_companies: [{ id: 1 }] }],
    f6: ["Farol: O Dublado", "2015-03-01", { credits: elenco("Ana: Fada, Bia: Bruxa, Caio: Rei, Davi: Bobo") }],
    f7: ["Farol: Os Bastidores", "2015-04-01", { credits: FAMILIA, genre_ids: [99] }],
    f8: ["Farol: Em Outra Língua", "2015-05-01", { credits: FAMILIA, original_language: "de" }],
    f9: ["Farol: O Que Ninguém Viu", "2015-06-01", { credits: FAMILIA, vote_count: 3 }],
    f10: ["Farol", "2010-05-01", { credits: FAMILIA, vote_count: 400 }],
  });
  const dublado = "~=Farol: Em Outra Língua";
  assert.deepEqual(await farol.ordem("s1"), [[], ["Farol: O Filme", dublado, "Farol 2"]], "em outra língua, os mesmos atores são os dubladores de outra versão");
  assert.deepEqual(await farol.ordem("f2"), [["Farol"], [dublado, "Farol 2"]], "a segunda série não tem três papéis do filme, mas tem os da primeira, que o liga a ela");
  assert.deepEqual(await farol.ordem("s3"), [["Farol", "Farol: O Filme", dublado], []], "e a obra de mesmo nome, montada como filme, não conta duas vezes");
  const so = tmdbCom({ f1: ["Sozinho", "2010-01-01"] });
  assert.deepEqual(await so.ordem("f1"), [[], []]);
  assert.deepEqual(so.perguntas, ["search/tv", "search/movie"], "quem não tem coleção nem outro com o nome dele não gasta mais nada");
});

test("sem tabela, os mesmos personagens com outros atores contam a história de novo: é outra versão, que ninguém precisa ver", async () => {
  const farol = tmdbCom({
    f1: ["Farol", "1976-01-01", { credits: FAMILIA }],
    s2: ["Farol", "1990-01-01", { aggregate_credits: elenco("Igor: Lia Prado, Jane: Rita, Kim: Detective Souza") }],
    f3: ["Farol", "2013-01-01", { credits: elenco("Nina: Lia, Otto: Rita, Pedro: Inspector Souza, Quim: Tom") }],
    f4: ["O Fim do Farol", "2015-01-01"],
    f5: ["Farol: Outra Gente", "2016-01-01", { credits: elenco("Rui: Detective, Sol: Rita, Teo: Tom, Uma: Lia") }],
    f6: ["Farol: Só os Papéis de Sempre", "2017-01-01", { credits: elenco("Rui: Police Officer 1, Sol: Old Woman, Teo: Doctor, Uma: Narrator (voice)") }],
    f7: ["Farol: Vol. 2", "2018-01-01", { credits: FAMILIA }],
    f8: ["Farol: O Resumo", "2019-01-01", { credits: FAMILIA, keywords: { keywords: [{ id: 194008 }] } }],
  }, { 9: ["f3", "f4"] });
  const [antiga, nova] = ["~=Farol", "~=O Fim do Farol"];
  assert.deepEqual(await farol.ordem("f1"), [[], [antiga, antiga, nova]], "a outra versão traz a coleção dela; três nomes soltos, discos e resumos ficam de fora");
  assert.deepEqual(await farol.ordem("f3"), [[antiga, antiga], ["O Fim do Farol"]]);

  // O nome que está no título vale mais: com ele e mais dois, é a mesma história; com três quaisquer, pode não ser.
  const elencos = [{ credits: elenco("Ana: Zeca, Bia: Rita, Caio: Tom") }, { credits: elenco("Igor: Zeca, Jane: Rita, Kim: Tom") }];
  const comNome = (nome) => tmdbCom({ f1: [nome, "2001-01-01", elencos[0]], f2: [nome, "2011-01-01", elencos[1]] }).ordem("f2");
  assert.deepEqual(await comNome("Zeca"), [["~=Zeca"], []]);
  assert.deepEqual(await comNome("Farol"), [[], []]);
});

test("sem tabela, a coleção também dá o nome da busca, e o curta da história é só um complemento", async () => {
  const serra = tmdbCom({
    f1: ["Os Caçadores", "1981-01-01", { credits: FAMILIA, belongs_to_collection: { id: 7, name: "Serra Azul: Coleção" } }], f2: ["A Última Cruzada", "1989-01-01", { credits: FAMILIA }],
    s3: ["Serra Azul: O Jovem", "1992-01-01", { aggregate_credits: FAMILIA, status: "Ended", last_air_date: "1993-01-01" }], f4: ["Serra Azul: O Curta", "1995-01-01", { credits: FAMILIA, runtime: 8 }],
  }, { 7: ["f1", "f2"] });
  assert.deepEqual(await serra.ordem("f1"), [[], ["A Última Cruzada", "Serra Azul: O Jovem", "~Serra Azul: O Curta"]]);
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

test("os episódios da série que passaram no cinema não entram na ordem, e o filme de verdade dela fica", async () => {
  const temporada = (season_number, name, air_date, episode_count = 8) => ({ season_number, name, air_date, episode_count });
  const filme = (nome, dia) => [`Farol do Norte: ${nome}`, dia, { credits: FAMILIA }];
  const farol = tmdbCom({
    s1: ["Farol do Norte", "2019-04-21", { aggregate_credits: FAMILIA, seasons: [
      temporada(0, "Especiais", "2019-01-01"), temporada(1, "Temporada 1", "2019-04-21"), temporada(3, "Temporada 3", "2022-12-11"), temporada(4, "Temporada 4", "2024-06-02"),
      temporada(5, "A Grande Onda", "2025-06-15"), temporada(6, "O Nevoeiro", "2026-06-15"), temporada(7, "Temporada 7", "2027-03-31", 0),
    ] }],
    f2: filme("Season 3 - Episodes 1 & 2", "2022-11-18"), f3: filme("Season 3 Finale", "2023-02-02"), f4: filme("Season 4", "2024-02-01"), f5: filme("Grande Onda", "2025-03-27"),
    f6: filme("Grande Onda Part 1", "2025-03-28"), f7: filme("The Series Finale", "2025-07-01"), f8: filme("Noite de Natal", "2023-12-12"), f9: filme("O Nevoeiro", "2025-07-15"),
    f10: filme("Season 7 Premiere", "2027-03-31"), f11: filme("A Última Luz", "2026-08-01"),
  }, { 9: ["f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11"] });
  const [natal, nevoeiro, luz, setima] = ["Noite de Natal", "O Nevoeiro", "A Última Luz", "Season 7 Premiere"].map((nome) => `Farol do Norte: ${nome}`);
  assert.deepEqual(await farol.ordem("s1"), [[], [natal, nevoeiro, luz, setima]], "o filme que só virou temporada um ano depois fica, e o da que a série ainda não tem também");
  assert.deepEqual((await farol.ordem("f4")).map((lado) => lado.map((nome) => nome.replace(/ até .*/, ""))), [["Farol do Norte", natal], [nevoeiro, luz, setima]], "a ficha de um deles continua com a ordem");

  // O filme com o nome da própria série, e a temporada que veio sem nome, não dizem que um é o outro.
  const ilha = tmdbCom({
    s1: ["Ilha do Sul", "2019-04-21", { aggregate_credits: FAMILIA, seasons: [temporada(1, "", "2019-04-21"), temporada(2, null, "2021-04-21")] }],
    f2: ["Ilha do Sul", "2021-03-01", { credits: FAMILIA }], f3: ["Ilha do Sul: O Resgate", "2021-03-02", { credits: FAMILIA }],
  }, { 9: ["f2", "f3"] });
  assert.deepEqual(await ilha.ordem("f3"), [["Ilha do Sul até T1 E8", "Ilha do Sul"], []]);

  // O que parece "Season 2" pode ser o nome da própria história, com o número da continuação.
  const caca = tmdbCom({
    s1: ["Open Season", "2001-01-01", { aggregate_credits: FAMILIA, status: "Ended", last_air_date: "2002-03-01", seasons: [temporada(1, "Temporada 1", "2001-01-01"), temporada(2, "Temporada 2", "2002-01-01")] }],
    f2: ["Open Season 2", "2003-01-01", { credits: FAMILIA }],
  });
  assert.deepEqual(await caca.ordem("s1"), [[], ["Open Season 2"]]);
});

test("a novidade que continua uma franquia da tabela segue a linha dela, e ninguém precisa da novidade", async () => {
  const bb = tmdbCom({
    s1396: ["Química", "2008-01-20", { aggregate_credits: FAMILIA, status: "Ended", last_air_date: "2013-09-29" }], s60059: ["Advogado", "2015-02-08", { status: "Ended", last_air_date: "2022-08-15" }],
    f559969: ["Estrada", "2019-10-11"], s77: ["Química: A Volta", "2027-01-01", { aggregate_credits: FAMILIA }],
  });
  assert.deepEqual(await bb.ordem("s77"), [["Química", "~Advogado", "Estrada"], []]);
});

test("o que uma franquia da tabela ganha depois de escrita entra nela sozinho: continua o nome de um deles e é da mesma casa", async () => {
  const [daqui, dali] = [{ production_companies: [{ id: 1 }] }, { networks: [{ id: 2 }] }];
  const novo = (campos) => ({ poster_path: "/cartaz.jpg", ...campos });
  const anoQueVem = `${new Date().getFullYear() + 1}-12-01`;
  const bb = tmdbCom({
    s1396: ["Química", "2008-01-20", { ...daqui, ...dali }], f559969: ["Estrada", "2010-10-11", daqui],
    s77: ["Química: A Volta", "2012-03-01", novo(dali)], f78: ["Química: O Filme", anoQueVem, novo({ ...daqui, vote_count: 0 })],
    s79: ["Química: Outra Casa", "2012-04-01", novo({ networks: [{ id: 9 }], production_companies: [{ id: 2 }] })], s80: ["Química", "2012-05-01", novo(dali)],
    f81: ["Química: Um Trecho", "2012-06-01", novo({ ...daqui, vote_count: 3 })], f82: ["Química: Sem Cartaz", "2012-07-01", daqui],
    f83: ["Química: Os Bastidores", "2012-08-01", novo({ ...daqui, genre_ids: [99] })], f84: ["Química: O Resumo", "2012-09-01", novo({ ...daqui, keywords: { keywords: [{ id: 194008 }] } })],
    f85: ["Química: Vol. 2", "2012-10-01", novo(daqui)], s86: ["Química Geral", "2012-11-01", novo(dali)], f87: ["LEGO Química: A Aula", "2012-12-01", novo(daqui)],
    f88: ["Química: De Antes", "2010-02-01", novo(daqui)], f89: ["Química: De Outra Franquia", "2013-01-01", novo(daqui)],
  }, { 2344: ["f89"] }, "2010-10-31");
  assert.deepEqual(await bb.ordem("s1396"), [[], ["Estrada", "~Química: A Volta", "~Química: O Filme"]], "o app não sabe se faz falta: é um complemento");
  assert.deepEqual(await bb.ordem("s77"), [["Química", "Estrada"], ["~Química: O Filme"]], "aberto primeiro, ele também acha a franquia");
  assert.deepEqual(await bb.ordem("s80"), [[], []], "o de nome igual não continua ninguém");
  assert.deepEqual(await bb.ordem("f88"), [[], []], "quem escreveu a tabela já conhecia este, e o deixou de fora");
  const [primeira, ultima] = [bb.perguntas.find((p) => p.startsWith("search/tv de")), bb.perguntas.findLast((p) => p.startsWith("search/tv de"))];
  assert.deepEqual([primeira, ultima], ["search/tv de 2010", `search/tv de ${anoQueVem.slice(0, 4)}`], "a busca é por ano: na de todos, a novidade ficaria atrás dos mais vistos");

  // Onde cada um é uma história inteira, ele é mais um da ordem, e o curta, um complemento.
  const desejos = tmdbCom({ s4630: ["Desejos", "2001-03-30", daqui], s247246: ["Desejos: Outra Vez", "2009-05-17", daqui], s77: ["Desejos: Mais Uma", "2012-01-01", novo(daqui)], f78: ["Desejos: O Curta", "2013-01-01", novo({ ...daqui, runtime: 8 })] }, {}, "2010-12-31");
  assert.deepEqual(await desejos.ordem("s4630"), [[], ["Desejos: Outra Vez", "Desejos: Mais Uma", "~Desejos: O Curta"], "inteiras"]);
});

test("o nome e a casa não juntam um título novo à história que tem outras versões, nem a quem a tabela deixa sozinho", async () => {
  const [casa, novo] = [{ production_companies: [{ id: 1 }] }, { production_companies: [{ id: 1 }], poster_path: "/cartaz.jpg" }];
  const cacadora = tmdbCom({ f10206: ["Caçadora", "1992-07-31", casa], s95: ["Caçadora", "1997-03-10", casa], s2426: ["Anjo", "1999-10-05", casa], s77: ["Caçadora: A Volta", "2012-01-01", novo] }, {}, "2010-12-31");
  assert.deepEqual(await cacadora.ordem("s95"), [["~=Caçadora"], ["~Anjo"]]);
  assert.deepEqual(await cacadora.ordem("s77"), [[], []]);
  const boneca = tmdbCom({ f346698: ["Boneca", "2009-07-19", casa], f77: ["Boneca: A Receita", "2012-01-01", novo] }, {}, "2010-12-31");
  assert.deepEqual(await boneca.ordem("f346698"), [[], []]);
  assert.deepEqual(await boneca.ordem("f77"), [[], []]);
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

test("o curta, o que quase ninguém viu e a pré-estreia de um anime são opcionais, e só entram quando são da casa ou da coleção da saga", async () => {
  const da = (casa) => ({ ...ANIME, production_companies: [{ id: casa }] });
  const esferas = tmdbCom({
    s1: ["Esferas", "1986-02-26", { ...da(7), networks: [{ id: 3 }], original_name: "エスフェラス", status: "Ended", last_air_date: "1989-04-19", vote_count: 4000 }],
    f2: ["Esferas: O Castelo", "1987-07-18", { ...ANIME, original_title: "エスフェラス 魔神城", vote_count: 300 }],
    f3: ["Esferas: Os Primeiros Episódios", "1986-01-20", { ...da(7), original_title: "エスフェラス 先行上映", vote_count: 300 }],
    f4: ["Esferas: Especial de TV", "1988-01-01", { ...da(7), original_title: "エスフェラス 特別編", vote_count: 20 }],
    s5: ["Esferas: Miniaturas", "1988-02-01", { ...da(8), networks: [{ id: 3 }], original_name: "エスフェラス ミニ", vote_count: 12 }],
    f6: ["Esferas: O Curta", "1988-03-01", { ...ANIME, original_title: "エスフェラス 短編", runtime: 12, vote_count: 300 }],
    f7: ["Esferas: De Outra Casa", "1988-04-01", { ...da(8), original_title: "エスフェラス 別物", vote_count: 20 }],
    f8: ["Esferas: De Ninguém", "1988-05-01", { ...ANIME, original_title: "エスフェラス 誰か", runtime: 12, vote_count: 300 }],
    f9: ["Esferas: Ninguém Viu", "1988-06-01", { ...da(7), original_title: "エスフェラス 秘密", vote_count: 9 }],
  }, { 5: ["f2", "f6"] });
  const especiais = ["~Esferas: Especial de TV", "~Esferas: Miniaturas", "~Esferas: O Curta"];
  assert.deepEqual(await esferas.ordem("s1"), [["~Esferas: Os Primeiros Episódios"], ["Esferas: O Castelo", ...especiais]]);
  assert.deepEqual(await esferas.ordem("f3"), [[], ["Esferas", "Esferas: O Castelo", ...especiais]], "a pré-estreia acha a série que vem logo depois dela");
  assert.deepEqual(await esferas.ordem("f6"), [["~Esferas: Os Primeiros Episódios", "Esferas", "Esferas: O Castelo", ...especiais.slice(0, 2)], []]);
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

test("a versão de um anime com atores, ou feita fora do Japão, fica na ordem dos dois como outra versão", async () => {
  const luz = tmdbCom({
    s1: ["Hikari", "1998-01-01", { ...ANIME, ...DA_CASA, original_name: "ひかり", vote_count: 4000, aggregate_credits: FAMILIA, status: "Ended", last_air_date: "1999-01-01" }],
    f2: ["Hikari: O Filme", "2000-01-01", { ...ANIME, original_title: "ひかり 終章", vote_count: 900 }],
    f3: ["Hikari: Gente de Verdade", "2010-01-01", { credits: elenco("Igor: Lia Prado, Jane: Rita, Kim: Tom") }],
    f4: ["Gente de Verdade 2", "2012-01-01"],
    f5: ["Hikari: A Lanterna", "2011-01-01", { credits: elenco("Igor: Lia, Jane: Bia") }],
    f6: ["Hikari: Quase Ninguém Viu", "2013-01-01", { ...ANIME, ...DA_CASA, original_title: "ひかり 特別編", vote_count: 20, credits: FAMILIA }],
  }, { 9: ["f3", "f4"] });
  const comAtores = ["~=Hikari: Gente de Verdade", "~=Gente de Verdade 2", "~Hikari: Quase Ninguém Viu"];
  assert.deepEqual(await luz.ordem("s1"), [[], ["Hikari: O Filme", ...comAtores]]);
  assert.deepEqual(await luz.ordem("f2"), [["Hikari"], comAtores], "as outras versões são da saga inteira, e não só da série");
  assert.equal(luz.perguntas.filter((p) => p === "movie/3").length, 1, "e são procuradas uma vez só");
  assert.deepEqual(await luz.ordem("f3"), [["~=Hikari", "~=Hikari: O Filme"], ["Gente de Verdade 2"]], "e a saga do anime vem inteira para elas, sem o que quase ninguém viu");
});

test("a saga de um anime que está na tabela das franquias vem dela, também para quem ela não conhece", async () => {
  const bolsos = tmdbCom({
    s60572: ["Bolsos", "1997-04-01", { ...ANIME, original_name: "ポケットのうた", vote_count: 4000 }],
    f33376: ["Bolsos: O Curta", "1998-07-18", { ...ANIME, original_title: "ポケットのうた 短編", runtime: 22, vote_count: 12 }],
    s61295: ["Bolsos: As Origens", "2013-10-02", { ...ANIME, original_name: "ポケット 起源", vote_count: 300 }],
    f382190: ["Bolsos: O Vulcão", "2016-07-16", { ...ANIME, original_title: "ポケット 火山", vote_count: 30 }],
    f999: ["Bolsos: O Especial", "2018-01-01", { ...ANIME, original_title: "ポケットのうた 特別編", vote_count: 3 }],
    s220150: ["Bolsos: Horizontes", "2023-04-14", { ...ANIME, original_name: "ポケット 地平線", vote_count: 90 }],
  });
  const [antes, depois] = [["Bolsos", "~Bolsos: O Curta", "Bolsos: As Origens", "Bolsos: O Vulcão"], ["Bolsos: Horizontes"]];
  assert.deepEqual(await bolsos.ordem("s220150"), [antes, [], "inteiras"], "o nome original de cada um é outro, e uns quase ninguém viu");
  assert.deepEqual(await bolsos.ordem("f999"), [antes, depois, "inteiras"], "e quem a tabela não conhece segue a ordem dela");
  assert.deepEqual(await bolsos.ordem("s60572"), [[], [...antes.slice(1), ...depois], "inteiras"], "sem entrar na dos outros");
});

test("a tabela dos animes vale mais que a conta: quem é da saga sem prova nenhuma, e quem tem o nome e a casa e não conta nada nela", async () => {
  const tudo = tmdbCom({
    s37854: ["Uma Peça", "1999-10-20", { ...ANIME, ...DA_CASA, original_name: "ひとつの宝", vote_count: 4000 }],
    f116315: ["Peguem o Pirata!", "1998-07-26", { ...ANIME, original_title: "海賊をたおせ", runtime: 28, vote_count: 75 }],
    f464154: ["O Carnaval", "2001-03-03", { ...ANIME, original_title: "カーニバル", vote_count: 3 }],
    f1051942: ["Só Anunciado", "", { ...ANIME, original_title: "いつか", vote_count: 0 }],
    s12609: ["Esferas", "1986-02-26", { ...ANIME, ...DA_CASA, original_name: "エスフェラス", vote_count: 4000 }],
    f575249: ["Esferas: No Parque", "2017-06-30", { ...ANIME, ...DA_CASA, original_title: "エスフェラス ザ・リアル", vote_count: 300 }],
  });
  assert.deepEqual(await tudo.ordem("s37854"), [["~Peguem o Pirata!"], ["O Carnaval"]], "o curta é sempre opcional; o pouco visto, não, se está na tabela");
  assert.deepEqual(await tudo.ordem("f464154"), [["~Peguem o Pirata!", "Uma Peça"], []]);
  assert.deepEqual(await tudo.ordem("s12609"), [[], []]);
});

test("a versão que nem o nome nem os personagens ligam ao anime vem da tabela dele", async () => {
  const bolas = tmdbCom({
    s12609: ["Esferas", "1986-02-26", { ...ANIME, original_name: "エスフェラス", vote_count: 4000, status: "Ended", last_air_date: "1989-04-19" }],
    f2: ["Esferas: O Castelo", "1987-07-18", { ...ANIME, original_title: "劇場版 エスフェラス 魔神城", vote_count: 300 }],
    f14164: ["Bolas na Vida Real", "2009-03-12"],
  });
  assert.deepEqual(await bolas.ordem("s12609"), [[], ["Esferas: O Castelo", "~=Bolas na Vida Real"]]);
  assert.deepEqual(await bolas.ordem("f14164"), [["~=Esferas", "~=Esferas: O Castelo"], []]);
});

test("o anime que conta a história de outro jeito não segue os da coleção em que o TMDB o põe", async () => {
  const zodiaco = tmdbCom({
    s1: ["Armaduras", "1986-10-11", { ...ANIME, original_name: "よろいのうた", vote_count: 2000, aggregate_credits: FAMILIA, status: "Ended", last_air_date: "1989-04-01" }],
    f2: ["Armaduras: O Santo", "1987-07-18", { ...ANIME, original_title: "よろいのうた 島", vote_count: 300, credits: FAMILIA }],
    f287590: ["Armaduras: O Santuário", "2014-06-21", { ...ANIME, original_title: "よろいのうた 聖域", vote_count: 300, credits: elenco("Igor: Lia Prado, Jane: Rita, Kim: Tom") }],
  }, { 8: ["f2", "f287590"] });
  assert.deepEqual(await zodiaco.ordem("f287590"), [["~=Armaduras", "~=Armaduras: O Santo"], []]);
  assert.deepEqual(await zodiaco.ordem("s1"), [[], ["Armaduras: O Santo", "~=Armaduras: O Santuário"]]);
});

test("o anime que só tem filmes segue a coleção deles", async () => {
  const cidade = tmdbCom({ f1: ["Cidade", "1995-11-18", { ...ANIME, original_title: "まち" }], f2: ["Inocência", "2004-03-06", { ...ANIME, original_title: "むじゃき" }] }, { 5: ["f1", "f2"] });
  assert.deepEqual(await cidade.ordem("f2"), [["Cidade"], []]);
});

test("a saga de anime em que cada um é uma história inteira segue a ordem da estreia, como as outras", async () => {
  const detetive = tmdbCom({
    s30983: ["Detetive", "1996-01-08", { ...ANIME, original_name: "たんてい", vote_count: 900 }],
    f2: ["Detetive: O Filme", "1997-04-19", { ...ANIME, original_title: "たんてい 時計", vote_count: 300 }],
    f3: ["Detetive: O Alvo", "1998-04-18", { ...ANIME, original_title: "たんてい 標的", vote_count: 300 }],
  });
  assert.deepEqual(await detetive.ordem("f3"), [["Detetive", "Detetive: O Filme"], [], "inteiras"]);
});

test("os da saga de um anime que têm outro nome vêm da tabela dele, também os filmes e o que não foi feito no Japão", async () => {
  const cartas = tmdbCom({
    s36406: ["Cartas", "1998-04-04", { ...ANIME, original_name: "カルタの王", vote_count: 200 }],
    s902: ["Cartas", "2000-04-18", { ...ANIME, original_name: "カルタの王", vote_count: 900 }],
    s12536: ["Cartas GX", "2004-10-06", { ...ANIME, original_name: "カルタの王GX", vote_count: 300 }],
    f11052: ["A Torre de Cartas", "2004-08-13"],
    f366170: ["Cartas: O Outro Lado", "2016-04-23", { ...ANIME, original_title: "カルタの王 闇", vote_count: 300 }],
  });
  assert.deepEqual(await cartas.ordem("f11052"), [["~=Cartas", "Cartas"], ["Cartas: O Outro Lado", "Cartas GX"]], "o que continua a primeira história vem logo depois dela");
  assert.deepEqual(await cartas.ordem("s12536"), [["~=Cartas", "Cartas", "A Torre de Cartas"], ["Cartas: O Outro Lado"], "inteiras"], "e, com a estreia só em 2016, não segura a de 2004");

  // O filme mais velho do que a primeira série da saga.
  const sangue = tmdbCom({ f919: ["Noite", "2000-11-18", { ...ANIME, original_title: "よる" }], s19849: ["Sangue", "2005-10-08", { ...ANIME, original_name: "ちのいろ", vote_count: 200 }] });
  assert.deepEqual([await sangue.ordem("f919"), await sangue.ordem("s19849")], [[[], ["Sangue"]], [["Noite"], []]]);
});

test("a série que conta a história de novo só nela não corta a ordem dos que vêm depois", async () => {
  const bichos = tmdbCom({
    s31654: ["Bichos", "1999-03-07", { ...ANIME, original_name: "ビチョス", vote_count: 900 }],
    s9302: ["Os Domadores", "2001-04-01", { ...ANIME, original_name: "ドマドレス", vote_count: 300 }],
    s98034: ["Bichos: 2020", "2020-04-05", { ...ANIME, original_name: "ビチョス：", vote_count: 600 }],
    s134843: ["Os Fantasmas", "2021-10-03", { ...ANIME, original_name: "ファンタスマス", vote_count: 100 }],
  });
  assert.deepEqual(await bichos.ordem("s134843"), [["Bichos", "Os Domadores", "~=Bichos: 2020"], [], "inteiras"]);
  assert.deepEqual(await bichos.ordem("s31654"), [[], ["Os Domadores", "~=Bichos: 2020", "Os Fantasmas"]]);
  assert.deepEqual(await bichos.ordem("s98034"), [["~=Bichos", "~=Os Domadores"], ["Os Fantasmas"], "de novo"]);
});
