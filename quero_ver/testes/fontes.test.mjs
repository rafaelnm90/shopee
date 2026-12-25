/** De onde vêm os dados: o TMDB e o Claude. O formato de cada um vira o do app, e o que vem errado não entra. */

import assert from "node:assert/strict";
import { test } from "node:test";
import { ErroDaFonte } from "../publico/js/base.js";
import { fichasProntas, fonteClaude, tituloDoClaude } from "../publico/js/claude.js";
import { GENEROS, nomesDosGeneros, numerosDoGenero } from "../publico/js/generos.js";
import { buscaNoServico, dadosDoServico, semRepetir, servicoPeloNome } from "../publico/js/servicos.js";
import { fonteTmdb, ondeNoBrasil } from "../publico/js/tmdb.js";
import { responderTmdb } from "./tmdb_de_mentira.mjs";

/** A fonte do TMDB ligada no TMDB de mentira; `pedidos` guarda o que foi perguntado. */
function doTmdb({ antes = () => null } = {}) {
  const pedidos = [];
  const fonte = fonteTmdb({ pausa: async () => {}, perguntar: async (caminho, params) => {
    const url = new URL(`https://tmdb.exemplo/tmdb/${caminho}`);
    for (const [nome, valor] of Object.entries(params || {})) if (valor != null && valor !== "") url.searchParams.set(nome, valor);
    pedidos.push({ caminho, p: Object.fromEntries(url.searchParams) });
    antes(pedidos.length);
    url.searchParams.set("api_key", "chave-de-mentira-para-o-teste");
    const [status, dados] = responderTmdb(url);
    if (status !== 200) throw new ErroDaFonte("sumiu");
    return dados;
  } });
  return { fonte, pedidos };
}

test("os nomes que o TMDB dá ao mesmo streaming viram um só", () => {
  const nome = (n) => servicoPeloNome(n).s;
  assert.deepEqual(["Netflix", "Netflix Standard with Ads", "Netflix basic with Ads"].map(nome), ["netflix", "netflix", "netflix"]);
  assert.deepEqual(["HBO Max", "Max", "HBO Max Amazon Channel", "HBO Max  Amazon Channel"].map(nome), Array(4).fill("hbomax"));
  assert.deepEqual(["Amazon Prime Video", "Amazon Prime Video with Ads", "Prime Video"].map(nome), Array(3).fill("prime"));
  assert.deepEqual(["Disney Plus", "Disney+", "Paramount Plus", "Paramount+ Amazon Channel", "Apple TV+", "Apple TV", "Globoplay", "Claro tv+", "Claro video"].map(nome),
    ["disney", "disney", "paramount", "paramount", "apple", "apple", "globoplay", "claro", "claro"]);
  assert.deepEqual(servicoPeloNome("Reserva Imovision"), { s: "x-reserva-imovision", nome: "Reserva Imovision" });
  assert.deepEqual(servicoPeloNome("Telecine Amazon Channel"), { s: "telecine", nome: "Telecine", canal: "Prime Video" });
  assert.deepEqual(["MGM Plus Amazon Channel", "MGM+ Apple TV Channel", "MGM+"].map(nome), Array(3).fill("x-mgm"));
  assert.deepEqual(servicoPeloNome("Adrenalina Pura Apple TV channel"), { s: "x-adrenalina-pura", nome: "Adrenalina Pura", canal: "Apple TV" });
  assert.equal(servicoPeloNome("  "), null);
  assert.deepEqual(semRepetir([servicoPeloNome("HBO Max Amazon Channel"), servicoPeloNome("HBO Max")]), [{ s: "hbomax", nome: "HBO Max" }]);
  assert.equal(dadosDoServico("x-oldflix", "Oldflix").nome, "Oldflix");
  assert.equal(buscaNoServico("netflix", "Duna & Cia"), "https://www.netflix.com/search?q=Duna%20%26%20Cia");
  assert.equal(buscaNoServico("x-oldflix", "Duna"), null);
});

test("cada gênero do app tem número no TMDB, e cada número volta com o nome dele", () => {
  for (const g of GENEROS) for (const tipo of ["filme", "serie"]) for (const numero of numerosDoGenero(g.nome, tipo) || []) assert.ok(nomesDosGeneros([numero]).includes(g.nome), `${g.nome} ${numero}`);
  assert.equal(numerosDoGenero("Romance", "serie"), null);
});

test("a busca do TMDB traz filme e série, sem pessoas", async () => {
  const { fonte } = doTmdb();
  const achados = await fonte.buscar("du");
  assert.deepEqual(achados.map((t) => t.id), ["filme-438631", "filme-693134"]);
  assert.deepEqual([achados[0].titulo, achados[0].original, achados[0].ano, achados[0].poster], ["Duna", "Dune", 2021, "/poster438631.jpg"]);
});

test("a ficha do TMDB: tempo, classificação do Brasil, trailer em português, streamings e parecidos", async () => {
  const { fonte } = doTmdb();
  const filme = await fonte.detalhar({ id: "filme-438631" });
  assert.deepEqual([filme.duracao, filme.classificacao, filme.trailer, filme.completo], [155, "14", "8g18jFHCLXk", true]);
  assert.deepEqual(filme.onde.assinatura.map((s) => s.s), ["hbomax"]);
  assert.equal(filme.onde.assinatura[0].canal, undefined, "o assinado direto vale mais que o canal dentro do Prime Video");
  assert.deepEqual(filme.onde.aluguel.map((s) => s.s), ["apple", "google", "prime"]);
  assert.ok(filme.parecidos.length > 3);
  const serie = await fonte.detalhar({ id: "serie-76331" });
  assert.deepEqual([serie.temporadas, serie.duracao, serie.terminou, serie.direcao], [4, 52, true, ["Denis Villeneuve"]]);
  await assert.rejects(fonte.detalhar({ id: "filme-1" }), { motivo: "sumiu" });
  await assert.rejects(fonte.detalhar({ id: "manual-x" }), { motivo: "sumiu" });
});

test("sem sinopse em português, vem a inglesa com o aviso", async () => {
  const { fonte } = doTmdb();
  const ficha = await fonte.detalhar({ id: "serie-67070" });
  assert.ok(ficha.sinopse);
  assert.equal(ficha.sinopseEmIngles, true);
});

test("sem nada no Brasil, o onde assistir volta vazio, e não desconhecido", () => {
  assert.deepEqual(ondeNoBrasil({ results: { US: { flatrate: [{ provider_name: "Hulu" }] } } }), { assinatura: [], gratis: [], aluguel: [], compra: [], link: null });
});

test("os streamings vêm na ordem do Brasil, com os que o app não conhece no fim", async () => {
  const { fonte } = doTmdb();
  const ids = (await fonte.servicos()).map((s) => s.s);
  assert.deepEqual(ids.slice(0, 5), ["netflix", "prime", "hbomax", "disney", "globoplay"]);
  assert.deepEqual(ids.slice(-2), ["x-oldflix", "x-plex"]);
});

test("o catálogo pede pelos números de todos os nomes do streaming e mistura filmes e séries", async () => {
  const { fonte, pedidos } = doTmdb();
  const { itens, temMais } = await fonte.catalogo({ ids: ["hbomax"], tipo: "tudo" });
  const filmes = pedidos.find((x) => x.caminho === "discover/movie").p;
  assert.deepEqual(filmes.with_watch_providers.split("|").sort(), ["1825", "1899"]);
  assert.equal(filmes.watch_region, "BR");
  assert.ok(itens.some((t) => t.tipo === "filme") && itens.some((t) => t.tipo === "serie"));
  assert.equal(temMais, true);
  assert.deepEqual((await fonte.catalogo({ ids: ["netflix"], tipo: "serie", genero: "Romance" })).itens, [], "série não tem romance no TMDB");
  assert.deepEqual((await fonte.catalogo({ ids: ["x-nao-existe"], tipo: "filme" })).itens, []);
});

test("o sorteio dos catálogos só traz os bem avaliados dos streamings pedidos", async () => {
  const { fonte, pedidos } = doTmdb();
  const itens = await fonte.aoAcaso({ ids: ["netflix"], tipo: "filme" }, { sorte: () => 0.99 });
  assert.ok(itens.length && itens.every((t) => t.nota >= 6.8));
  assert.ok(pedidos.some((x) => x.p["vote_average.gte"] === "6.8"));
  assert.deepEqual(await fonte.aoAcaso({ ids: ["netflix"], tipo: "serie", genero: "Música" }), []);
});

test("as sugestões do TMDB: as mais recomendadas, com as dos streamings da pessoa na frente e sem o que ela já tem", async () => {
  const { fonte, pedidos } = doTmdb();
  const lista = [["filme", 438631], ["filme", 27205], ["serie", 70523]].map(([tipo, tmdb]) => ({ id: `${tipo}-${tmdb}`, tipo, tmdb, titulo: "x" }));
  const tem = new Set(lista.map((t) => t.id));
  const itens = await fonte.sugerir({ titulos: [...lista, { id: "manual-x", tipo: "filme", titulo: "Fita" }], meus: ["netflix"], jaTem: (t) => tem.has(t.id) });
  assert.ok(itens.length > 6 && itens.every((t) => !tem.has(t.id) && t.poster));
  const nosMeus = itens.map((t) => Boolean(t.onde?.assinatura.some((s) => s.s === "netflix")));
  assert.ok(nosMeus[0] && !nosMeus.at(-1), "tem dos dois");
  assert.deepEqual(nosMeus, [...nosMeus].sort((a, b) => b - a));
  assert.equal(pedidos.filter((p) => /recommendations$/.test(p.caminho)).length, 3, "o cadastrado à mão não tem recomendação");
  await assert.rejects(doTmdb().fonte.sugerir({ titulos: [{ id: "filme-1", tipo: "filme", tmdb: 1 }], meus: [], jaTem: () => false }), { motivo: "sumiu" });
});

test("pedidos demais de uma vez: espera e tenta de novo uma vez", async () => {
  const { fonte, pedidos } = doTmdb({ antes: (vez) => {
    if (vez === 1) throw new ErroDaFonte("devagar");
  } });
  assert.equal((await fonte.buscar("dark")).length, 1);
  assert.equal(pedidos.length, 2);
});

test("a ficha escrita pelo Claude entra conferida, campo por campo", () => {
  const t = tituloDoClaude({ titulo: " <cite>Duna</cite> ", ano: "2021", tipo: "Filme", nota: "8,0", duracao: 99999, generos: ["Drama", "Inventado"], classificacao: 14, assinatura: ["Max", "Netflix", "Netflix"], link: "javascript:alert(1)", direcao: "um só" }, { completo: true, em: 7 });
  assert.deepEqual([t.id, t.titulo, t.ano, t.tipo, t.nota, t.duracao, t.classificacao], ["claude-duna-2021", "Duna", 2021, "filme", 8, null, "14"]);
  assert.deepEqual(t.generos, ["Drama"]);
  assert.deepEqual(t.onde.assinatura.map((s) => s.s), ["hbomax", "netflix"]);
  assert.deepEqual([t.onde.link, t.direcao, t.ondeEm], [null, [], 7]);
  assert.equal(tituloDoClaude({ titulo: "Dark", tipo: "série", temporadas: 3 }).temporadas, 3);
  assert.equal(tituloDoClaude({ ano: 2020 }), null);
  assert.equal(tituloDoClaude(null), null);
});

test("as fichas inteiras de uma resposta ainda pela metade", () => {
  const inteiro = '{"titulos":[{"titulo":"A {\\"x\\"}","elenco":["b]"]},{"titulo":"B","onde":{"a":1}},{"titulo":"C';
  assert.deepEqual(fichasProntas(inteiro).map((f) => f.titulo), ['A {"x"}', "B"]);
  assert.deepEqual(fichasProntas('Pesquisando [1]... {"titu'), []);
  assert.deepEqual(fichasProntas(""), []);
});

test("a pesquisa do Claude: o que chegou antes da queda vale, e cada erro vira um motivo que a tela explica", async () => {
  const com = (json) => fonteClaude({ limits: async () => ({ webSearch: true }), json });
  const chamadas = [];
  const boa = await com(async (pedido, opcoes) => {
    chamadas.push({ pedido, opcoes });
    opcoes.onText({ text: '{"titulos":[{"titulo":"Duna"}' });
    return { titulos: [{ titulo: "Duna" }, { titulo: "Duna" }, { titulo: "Dark", tipo: "serie" }] };
  });
  const parciais = [];
  assert.deepEqual((await boa.buscar("duna", { aoChegar: (p) => parciais.push(p.length) })).map((t) => t.titulo), ["Duna", "Dark"]);
  assert.deepEqual(parciais, [1]);
  assert.deepEqual([chamadas[0].opcoes.webSearch, chamadas[0].opcoes.cache], [true, false]);
  assert.ok(chamadas[0].pedido.includes('"duna"'));

  await boa.catalogo({ servicos: ["Netflix", "MUBI"], tipo: "serie", genero: "Drama", menos: ["Dark"] });
  assert.match(chamadas[1].pedido, /no Brasil hoje: Netflix, MUBI\.\nA resposta tem 20 séries, todos do gênero Drama: /);
  assert.ok(chamadas[1].pedido.includes('Não repita estes, que já estão na tela: ["Dark"]'));
  await boa.sugerir({ titulos: [{ titulo: 'Ela disse "oi"' }, { titulo: "Dark" }], servicos: ["Netflix"] });
  assert.ok(chamadas[2].pedido.includes('["Ela disse \\"oi\\"","Dark"]') && chamadas[2].pedido.includes("no Brasil hoje: Netflix."));

  const caiu = await com(async () => {
    throw Object.assign(new Error(""), { code: "rate_limited", text: '{"titulos":[{"titulo":"Duna"},{"titulo":"Da' });
  });
  assert.equal((await caiu.buscar("d")).length, 1);
  for (const [code, motivo, reason] of [
    ["rate_limited", "devagar"], ["rate_limited", "limite", "usage_limit"], ["not_granted", "permissao"], ["sampling_disabled", "sem-claude"],
    ["cancelled", "parou"], ["invalid_json", "estranha"], ["upstream_error", "fora"], ["codigo_novo", "fora"],
  ]) {
    const fonte = await com(async () => {
      throw { code, reason };
    });
    await assert.rejects(fonte.buscar("d"), { motivo });
  }
  assert.deepEqual((await (await com(async () => [{ titulo: "Duna" }])).buscar("duna")).map((t) => t.titulo), ["Duna"], "a lista solta também serve");
  await assert.rejects((await com(async () => ({ outra: 1 }))).buscar("d"), { motivo: "estranha" });
  await assert.rejects((await com(async () => ({ titulos: [] }))).detalhar({ titulo: "X", tipo: "filme" }), { motivo: "sumiu" });
});
