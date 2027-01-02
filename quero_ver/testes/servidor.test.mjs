/** O servidor: quem entra, a lista que volta inteira num celular novo e as perguntas ao TMDB e à API dos links. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { afterEach, beforeEach, test } from "node:test";
import { gunzipSync, gzipSync } from "node:zlib";
import { arquivosDoApp } from "../ferramentas/empacotar.mjs";
import { marcaDe } from "../ferramentas/versao.mjs";
import { montar } from "../servidor/index.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { CHAVE_DOS_LINKS, responderLinks, responderTmdb } from "./tmdb_de_mentira.mjs";

const CASA = "https://app.exemplo";
const CHAVE = "chave-de-mentira-para-o-teste";
const servidor = montar(arquivosDoApp());
let ambiente;
let perguntas;
/** O que a API dos links responde no lugar do de sempre: [status, dados] ou a resposta pronta, um por pergunta. */
let recusas;
const fetchDeVerdade = globalThis.fetch;

beforeEach(() => {
  ambiente = { BANCO: bancoDeMentira(), FOLGA: 0 };
  perguntas = [];
  recusas = [];
  globalThis.fetch = async (endereco, opcoes) => {
    const url = new URL(endereco);
    perguntas.push({ url, opcoes });
    if (url.hostname === "api.movieofthenight.com") {
      const resposta = recusas.shift() || responderLinks(url, opcoes.headers["x-api-key"]);
      return resposta instanceof Response ? resposta : new Response(JSON.stringify(resposta[1]), { status: resposta[0] });
    }
    const chave = url.searchParams.get("api_key") || opcoes.headers.authorization?.slice(7);
    if (chave !== CHAVE && !chave?.startsWith("eyJ")) return new Response("{}", { status: 401 });
    if (url.pathname.endsWith("/movie/404")) return new Response("{}", { status: 404 });
    return new Response(JSON.stringify({ caminho: url.pathname }), { status: 200 });
  };
});
afterEach(() => (globalThis.fetch = fetchDeVerdade));

/** Um aparelho com o próprio cookie, como o Chrome de um celular. O `noApp` é o de outra pessoa; sem ele, o de sempre. */
function aparelho(noApp, cookie = "") {
  return async (metodo, caminho, corpo) => {
    const resposta = await servidor.fetch(new Request(CASA + caminho, {
      method: metodo,
      headers: { ...(cookie && { cookie }), "content-type": "application/json" },
      body: corpo && JSON.stringify(corpo),
    }), noApp || ambiente);
    const novo = resposta.headers.get("set-cookie");
    if (novo) cookie = novo.split(";")[0];
    const texto = await resposta.text();
    return { status: resposta.status, dados: texto.startsWith("{") ? JSON.parse(texto) : texto, cookie: novo };
  };
}

const titulo = (id, nome, mudou) => ({ id: `titulos/${id}`, dados: { titulo: nome }, mudou });

test("celular resetado: entra com a senha e a lista volta inteira", async () => {
  const antigo = aparelho();
  assert.deepEqual((await antigo("GET", "/api/estado")).dados, { app: "quero-ver", temSenha: false, pedeConvite: false, temChave: false, links: null, emprestadas: false });
  assert.equal((await antigo("POST", "/api/comecar", { senha: "pipoca doce" })).status, 200);
  const ida = await antigo("POST", "/api/trocar", {
    desde: 0,
    mudancas: [titulo("filme-1", "Duna", 10), titulo("serie-2", "Dark", 11), { id: "ajustes/geral", dados: { meus: ["netflix"] }, mudou: 12 }],
  });
  assert.equal(ida.dados.ate, 3);

  const novo = aparelho();
  assert.equal((await novo("POST", "/api/trocar", { desde: 0, mudancas: [] })).status, 401);
  assert.equal((await novo("POST", "/api/entrar", { senha: "pipoca doce" })).status, 200);
  const volta = await novo("POST", "/api/trocar", { desde: 0, mudancas: [] });
  assert.deepEqual(volta.dados.itens.map((i) => i.id), ["titulos/filme-1", "titulos/serie-2", "ajustes/geral"]);
  assert.deepEqual(volta.dados.itens[2].dados, { meus: ["netflix"] });
  assert.equal(volta.dados.temMais, false);
});

test("com convite, só cria a senha quem tem o link; depois dela, o convite não abre mais nada", async () => {
  ambiente.CONVITE = "0123456789abcdef0123456789abcdef";
  const estranho = aparelho();
  assert.equal((await estranho("GET", "/api/estado")).dados.pedeConvite, true);
  for (const convite of [undefined, null, "", "0123456789abcdef0123456789abcdee", ambiente.CONVITE.toUpperCase(), [ambiente.CONVITE, "x"], { a: 1 }]) {
    const recusado = await estranho("POST", "/api/comecar", { senha: "tomei para mim", convite });
    assert.deepEqual([recusado.status, recusado.dados, recusado.cookie], [403, { erro: "convite" }, null]);
  }
  const dono = aparelho();
  assert.equal((await dono("POST", "/api/comecar", { senha: "curta", convite: ambiente.CONVITE })).status, 400);
  assert.equal((await dono("POST", "/api/comecar", { senha: "pipoca doce", convite: ambiente.CONVITE })).status, 200);
  assert.equal((await dono("GET", "/api/estado")).dados.pedeConvite, false);
  assert.equal((await estranho("POST", "/api/comecar", { senha: "tomei para mim", convite: ambiente.CONVITE })).status, 409);
  const novo = aparelho();
  assert.equal((await novo("POST", "/api/entrar", { senha: "pipoca doce" })).status, 200, "no celular novo, basta a senha");
});

test("quem foi convidado tem a lista e a senha só dele, com as chaves, os links e as sinopses de quem convidou", async () => {
  const dono = aparelho();
  const passeDoDono = (await dono("POST", "/api/comecar", { senha: "pipoca doce" })).cookie.split(";")[0];
  await dono("PUT", "/api/chave", { chave: CHAVE });
  await dono("PUT", "/api/links/chave", { chave: CHAVE_DOS_LINKS });
  await dono("POST", "/api/trocar", { desde: 0, mudancas: [titulo("filme-1", "Duna", 10)] });
  await dono("GET", "/api/links/movie/900002");

  const dela = { BANCO: bancoDeMentira(), COMUM: ambiente.BANCO, CONVITE: "0123456789abcdef0123456789abcdef", FOLGA: 0 };
  const ela = aparelho(dela);
  const { links, ...estado } = (await ela("GET", "/api/estado")).dados;
  assert.deepEqual(estado, { app: "quero-ver", temSenha: false, pedeConvite: true, temChave: true, emprestadas: true });
  assert.equal(links.parados, null);
  assert.equal((await ela("POST", "/api/entrar", { senha: "pipoca doce" })).status, 409, "a senha de quem convidou não vale no app dela");
  const passeDela = (await ela("POST", "/api/comecar", { senha: "guaraná com pipoca", convite: dela.CONVITE })).cookie.split(";")[0];

  // Cada um na sua lista, e nenhum entra na do outro.
  assert.deepEqual((await ela("POST", "/api/trocar", { desde: 0, mudancas: [] })).dados.itens, []);
  await ela("POST", "/api/trocar", { desde: 0, mudancas: [titulo("serie-2", "Dark", 11)] });
  const nomes = async (quem) => (await quem("POST", "/api/trocar", { desde: 0, mudancas: [] })).dados.itens.map((i) => i.dados.titulo);
  assert.deepEqual([await nomes(dono), await nomes(ela)], [["Duna"], ["Dark"]]);
  for (const intruso of [aparelho(dela, passeDoDono), aparelho(ambiente, passeDela)]) assert.equal((await intruso("POST", "/api/trocar", { desde: 0, mudancas: [] })).status, 401);
  assert.equal((await aparelho()("POST", "/api/entrar", { senha: "guaraná com pipoca" })).status, 403);

  // O que não é de ninguém: a busca pela chave de quem convidou, e a página que ele já achou, sem gastar outra pergunta.
  perguntas = [];
  assert.equal((await ela("GET", "/api/tmdb/movie/438631")).status, 200);
  assert.equal(perguntas.pop().url.searchParams.get("api_key"), CHAVE);
  assert.deepEqual((await ela("GET", "/api/links/movie/900002")).dados.opcoes, FAROL);
  assert.deepEqual(perguntas, []);
  const texto = "Em Londres, uma mulher toca um café que ninguém visita e conta para a câmera o que esconde da família.";
  dela.IA = { run: async () => ({ choices: [{ message: { content: texto } }] }) };
  await ela("POST", "/api/sinopses/tv/67070", { artigos: [{ artigo: "https://en.wikipedia.org/wiki/Fleabag", texto: "A woman runs a small café in London that nobody visits." }] });
  assert.equal((await dono("GET", "/api/sinopses/tv/67070")).dados.sinopse.texto, texto);

  // As chaves só se trocam no app de quem as pôs, e a que parou de valer diz de quem ela é.
  for (const caminho of ["/api/chave", "/api/links/chave"]) {
    const { status, dados } = await ela("PUT", caminho, { chave: "outra-chave-de-mentira-qualquer" });
    assert.deepEqual([status, dados.erro], [403, "chave-emprestada"], caminho);
  }
  assert.equal((await dono("GET", "/api/tmdb/movie/438631")).status, 200);
  await ambiente.BANCO.prepare("UPDATE segredos SET valor = 'chave-que-o-tmdb-cancelou' WHERE nome = 'tmdb'").run();
  assert.deepEqual([(await ela("GET", "/api/tmdb/movie/438631")).dados.erro, (await dono("GET", "/api/tmdb/movie/438631")).dados.erro], ["chave-emprestada", "chave"]);
});

test("a mudança mais nova vale, e o que foi tirado chega como tirado", async () => {
  const um = aparelho();
  await um("POST", "/api/comecar", { senha: "pipoca doce" });
  await um("POST", "/api/trocar", { desde: 0, mudancas: [titulo("filme-1", "Duna", 100)] });
  const atrasada = await um("POST", "/api/trocar", { desde: 1, mudancas: [titulo("filme-1", "Nome velho", 50)] });
  assert.deepEqual(atrasada.dados, { itens: [], ate: 1, temMais: false });
  const tirada = await um("POST", "/api/trocar", { desde: 1, mudancas: [{ id: "titulos/filme-1", dados: null, mudou: 101 }] });
  assert.deepEqual(tirada.dados.itens, [{ id: "titulos/filme-1", dados: null, mudou: 101 }]);
});

test("uma lista grande chega em poucas partes, sem faltar nada e como foi", async () => {
  const um = aparelho();
  await um("POST", "/api/comecar", { senha: "pipoca doce" });
  const mandados = [];
  for (const comeco of [0, 100, 200]) {
    const leva = Array.from({ length: 100 }, (_, i) => titulo(`filme-${comeco + i}`, `"Título" ${comeco + i}\\ 🎬\nção`, i + 1));
    assert.equal((await um("POST", "/api/trocar", { desde: 0, mudancas: leva })).status, 200);
    mandados.push(...leva);
  }
  const partes = [];
  for (let volta = { ate: 0, temMais: true }; volta.temMais; partes.push(volta.itens)) {
    ({ dados: volta } = await um("POST", "/api/trocar", { desde: volta.ate, mudancas: [] }));
  }
  assert.deepEqual(partes.map((itens) => itens.length), [250, 50]);
  assert.deepEqual(partes.flat(), mandados);
  assert.equal((await um("POST", "/api/trocar", { desde: 0, mudancas: Array(101).fill(titulo("filme-1", "x", 1)) })).status, 400);
});

test("a senha só é criada uma vez, e a errada fecha a porta depois de dez vezes", async () => {
  const dono = aparelho();
  assert.equal((await dono("POST", "/api/comecar", { senha: "curta" })).dados.erro, "senha-curta");
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  assert.equal((await aparelho()("POST", "/api/comecar", { senha: "outra senha" })).dados.erro, "ja-tem");
  const estranho = aparelho();
  for (let i = 0; i < 10; i++) assert.equal((await estranho("POST", "/api/entrar", { senha: `chute ${i}` })).status, 403);
  assert.equal((await estranho("POST", "/api/entrar", { senha: "pipoca doce" })).dados.erro, "espera");
  assert.equal((await dono("POST", "/api/trocar", { desde: 0, mudancas: [] })).status, 200, "quem já entrou continua dentro");
});

test("trocar a senha fecha a porta dos outros aparelhos", async () => {
  const dono = aparelho();
  const perdido = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  await perdido("POST", "/api/entrar", { senha: "pipoca doce" });
  assert.equal((await dono("POST", "/api/senha", { atual: "errada errada", nova: "pipoca salgada" })).status, 403);
  assert.equal((await dono("POST", "/api/senha", { atual: "pipoca doce", nova: "pipoca salgada" })).status, 200);
  assert.equal((await perdido("POST", "/api/trocar", { desde: 0, mudancas: [] })).status, 401);
  assert.equal((await dono("POST", "/api/trocar", { desde: 0, mudancas: [] })).status, 200);
  assert.equal((await aparelho()("POST", "/api/entrar", { senha: "pipoca salgada" })).status, 200);
});

test("sair tira o passe só deste aparelho", async () => {
  const dono = aparelho();
  const outro = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  await outro("POST", "/api/entrar", { senha: "pipoca doce" });
  assert.equal((await outro("POST", "/api/sair")).status, 200);
  assert.equal((await outro("POST", "/api/trocar", { desde: 0, mudancas: [] })).status, 401);
  assert.equal((await dono("POST", "/api/trocar", { desde: 0, mudancas: [] })).status, 200);
});

test("o cookie do passe não é lido pela página nem mandado por outro site", async () => {
  const { cookie } = await aparelho()("POST", "/api/comecar", { senha: "pipoca doce" });
  assert.match(cookie, /^passe=[0-9a-f]{64}; .*HttpOnly; Secure; SameSite=Strict$/);
});

test("o TMDB só responde a quem entrou, com a chave guardada no servidor", async () => {
  const dono = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  assert.equal((await aparelho()("GET", "/api/tmdb/search/multi?query=duna")).status, 401);
  assert.equal((await dono("GET", "/api/tmdb/search/multi?query=duna")).dados.erro, "chave");
  assert.equal((await dono("PUT", "/api/chave", { chave: "chave-que-o-tmdb-recusa" })).dados.erro, "chave");
  assert.equal((await dono("PUT", "/api/chave", { chave: ` ${CHAVE} ` })).status, 200);
  assert.equal((await dono("GET", "/api/estado")).dados.temChave, true);

  const achado = await dono("GET", "/api/tmdb/search/multi?query=duna%20parte&language=pt-BR&api_key=intrusa");
  assert.deepEqual(achado.dados, { caminho: "/3/search/multi" });
  const { url } = perguntas.at(-1);
  assert.equal(url.searchParams.get("query"), "duna parte");
  assert.deepEqual(url.searchParams.getAll("api_key"), [CHAVE]);
  assert.equal((await dono("GET", "/api/tmdb/movie/404")).dados.erro, "sumiu");
  for (const caminho of ["tv/70523/recommendations?page=1", "collection/2344", "tv/70523/season/2?language=pt-BR", "search/tv?query=duna", "search/movie?query=duna",
    "search/person?query=jim%20c", "person/206?append_to_response=combined_credits"])
    assert.equal((await dono("GET", `/api/tmdb/${caminho}`)).status, 200, caminho);
  assert.equal((await dono("GET", "/api/tmdb/search/keyword?query=duna")).status, 404);
});

test("o Token de leitura do TMDB vai no cabeçalho, e não no endereço", async () => {
  const dono = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  assert.equal((await dono("PUT", "/api/chave", { chave: "eyJ-token-de-mentira-do-teste" })).status, 200);
  const { url, opcoes } = perguntas.at(-1);
  assert.equal(url.searchParams.has("api_key"), false);
  assert.equal(opcoes.headers.authorization, "Bearer eyJ-token-de-mentira-do-teste");
});

test("o servidor não vira ponte para outros caminhos do TMDB", async () => {
  const dono = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  await dono("PUT", "/api/chave", { chave: CHAVE });
  const antes = perguntas.length;
  for (const caminho of ["account", "movie/1/rating", "movie/../account", "authentication/token/new", "person/1/recommendations", "person/1/images", "person/popular", "movie/x/recommendations", "collection/2344/images", "tv/70523/season/2/images", "movie/1/season/2"])
    assert.equal((await dono("GET", `/api/tmdb/${caminho}`)).status, 404, caminho);
  assert.equal(perguntas.length, antes);
});

/** Um aparelho que já entrou, com a chave dos links guardada. */
async function comLinks() {
  const dono = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  assert.equal((await dono("PUT", "/api/links/chave", { chave: CHAVE_DOS_LINKS })).status, 200);
  perguntas = [];
  return dono;
}
const FAROL = [
  { servico: "hbo", link: "https://play.hbomax.com/movie/88888888-2222-3333-4444-555555555555", video: null, tipo: "subscription" },
  { servico: "apple", link: "https://tv.apple.com/br/movie/o-farol-sumido/umc.cmc.mentira0filme0sumido?playableId=tvs.1", video: null, tipo: "rent" },
];

test("os links diretos: só com a chave certa, e cada título é perguntado uma vez só", async () => {
  const dono = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  assert.equal((await aparelho()("GET", "/api/links/movie/900002")).status, 401);
  assert.equal((await aparelho()("PUT", "/api/links/chave", { chave: CHAVE_DOS_LINKS })).status, 401);
  assert.deepEqual((await dono("GET", "/api/links/movie/900002")).dados, { erro: "chave" });
  const errada = await dono("PUT", "/api/links/chave", { chave: "uma-chave-que-ninguem-conhece" });
  assert.deepEqual([errada.status, errada.dados.erro], [422, "chave"]);
  assert.equal((await dono("GET", "/api/estado")).dados.links, null);
  const guardada = await dono("PUT", "/api/links/chave", { chave: ` ${CHAVE_DOS_LINKS}\n` });
  assert.ok(guardada.dados.desde > 0 && guardada.dados.parados === null);
  assert.deepEqual((await dono("GET", "/api/estado")).dados.links, { ...guardada.dados, poucas: false });

  perguntas = [];
  assert.deepEqual((await dono("GET", "/api/links/movie/900002")).dados.opcoes, FAROL, "o alugar e o comprar na mesma página viram um só");
  const [{ url, opcoes }] = perguntas;
  assert.equal(url.href, "https://api.movieofthenight.com/v4/shows/movie%2F900002?series_granularity=show");
  assert.equal(opcoes.headers["x-api-key"], CHAVE_DOS_LINKS);
  assert.ok(opcoes.headers["user-agent"], "sem se apresentar, o Worker pode ser recusado");
  assert.deepEqual((await dono("GET", "/api/links/movie/900002")).dados.opcoes, FAROL);
  assert.deepEqual((await dono("GET", "/api/links/tv/1")).dados.opcoes, [], "o que a API não conhece também fica guardado");
  assert.deepEqual((await dono("GET", "/api/links/tv/1")).dados.opcoes, []);
  assert.equal(perguntas.length, 2);
  const contadas = await ambiente.BANCO.prepare("SELECT SUM(quantas) AS quantas FROM perguntas").first();
  // A prova da chave certa, e as duas; a da chave recusada não gasta.
  assert.equal(contadas.quantas, 3, "a que a API não conhece também sai da cota");
  await ambiente.BANCO.prepare("UPDATE perguntas SET quantas = 800").run();
  assert.equal((await dono("GET", "/api/estado")).dados.links.poucas, true);
  for (const torto of ["person/1", "movie/x", "movie/1/images", "movie/", "movie/1234567890"]) assert.equal((await dono("GET", `/api/links/${torto}`)).status, 404, torto);
  assert.equal(perguntas.length, 2);
});

test("as páginas guardadas valem por um mês, e, sem a do streaming procurado, por uns dias", async (t) => {
  const dono = await comLinks();
  const comeco = Date.now();
  const dia = 24 * 60 * 60 * 1000;
  let agora = comeco;
  t.mock.method(Date, "now", () => agora);
  const pedir = async () => {
    const antes = perguntas.length;
    for (const titulo of ["movie/900002?falta=hbo,apple", "tv/76331?falta=hbo,prime", "tv/1"]) await dono("GET", `/api/links/${titulo}`);
    return perguntas.slice(antes).map((p) => decodeURIComponent(p.url.pathname.split("/").pop()));
  };
  assert.deepEqual(await pedir(), ["movie/900002", "tv/76331", "tv/1"]);
  agora = comeco + 6 * dia;
  assert.deepEqual(await pedir(), []);
  agora = comeco + 8 * dia;
  assert.deepEqual(await pedir(), ["tv/76331"], "o que falta pode ter chegado ao streaming depois da resposta guardada");
  agora = comeco + 31 * dia;
  assert.deepEqual(await pedir(), ["movie/900002", "tv/76331", "tv/1"]);
});

test("sem a página do Brasil, vale a de outro país, que leva o mesmo código: a que mais deles dão, e só a que abre aqui", async () => {
  const dono = await comLinks();
  const em = (id, link, type = "subscription") => ({ service: { id }, type, link });
  const hbo = (n) => `https://play.hbomax.com/movie/0000000${n}-2222-3333-4444-555555555555`;
  const [daqui, daPluto] = ["https://tv.apple.com/br/movie/umc.cmc.mentira0filme0vizinho", "https://pluto.tv/gsa/on-demand/movies/0123456789abcdef01234567/details"];
  const CODIGO = "0123456789abcdef0123456789abcdef";
  recusas = [[200, { streamingOptions: {
    us: [em("hbo", hbo(1)), em("plutotv", "https://pluto.tv/us/movies/0123456789abcdef01234567/", "free"), em("hulu", "https://www.hulu.com/movie/1")],
    mx: [em("hbo", hbo(2)), em("hbo", "isto não é um endereço"), em("apple", "https://tv.apple.com/mx/movie/umc.cmc.mentira0de0outro0pais", "rent")],
    br: [em("apple", daqui, "rent"), em("plutotv", daPluto, "free")],
    ar: [em("hbo", hbo(2)), em("mercadoplay", `https://play.mercadolibre.com.ar/ver/un-faro/${CODIGO}`, "free")],
  } }]];
  const { opcoes, ate } = (await dono("GET", "/api/links/movie/7?falta=hbo,mercadoplay")).dados;
  assert.deepEqual(opcoes.map(({ servico, link, tipo }) => [servico, tipo, link]), [
    ["plutotv", "free", daPluto], ["apple", "rent", daqui],
    ["hbo", "fora", hbo(2)], ["mercadoplay", "fora", `https://play.mercadolivre.com.br/assistir/un-faro/${CODIGO}`],
  ]);
  assert.equal(Math.round((ate - Date.now()) / (24 * 60 * 60 * 1000)), 30, "a página já se sabe: não há o que perguntar de novo");
});

test("a resposta de quando só se perguntava pelo Brasil é pedida de novo, e só se falta nela uma página", async (t) => {
  const dono = await comLinks();
  const deAntes = Date.UTC(2026, 11, 30);
  t.mock.method(Date, "now", () => Date.UTC(2027, 0, 2));
  const guardar = (titulo, opcoes) => ambiente.BANCO.prepare("INSERT INTO links (titulo, opcoes, em) VALUES (?1, ?2, ?3)").bind(titulo, JSON.stringify(opcoes), deAntes).run();
  await guardar("movie/900010", []);
  await guardar("movie/900002", FAROL);
  const pedir = async (titulo, falta) => (await dono("GET", `/api/links/${titulo}?falta=${falta}`)).dados.opcoes.map((o) => `${o.servico} ${o.tipo}`);
  assert.deepEqual([await pedir("movie/900002", "hbo"), await pedir("movie/900010", "onde"), perguntas.length], [["hbo subscription", "apple rent"], [], 0]);
  for (const vez of [1, 2]) assert.deepEqual([await pedir("movie/900010", "hbo"), perguntas.length], [["netflix fora", "hbo fora"], 1], `na ${vez}ª vez`);
});

test("os lugares grátis: o servidor guarda o jeito de ver, e a resposta vale só até um deles sair", async (t) => {
  const dono = await comLinks();
  const comeco = Date.now();
  const dia = 24 * 60 * 60 * 1000;
  let agora = comeco;
  t.mock.method(Date, "now", () => agora);
  const deGraca = async (titulo) => {
    const { opcoes, ate } = (await dono("GET", `/api/links/${titulo}`)).dados;
    return [opcoes.filter((o) => o.tipo === "free").map((o) => o.servico), Math.round((ate - comeco) / dia)];
  };
  const saiEm = (dias) => [200, { streamingOptions: { br: [
    { service: { id: "prime" }, type: "rent", link: "https://www.primevideo.com/detail/A", expiresOn: Math.round((comeco + 2 * dia) / 1000) },
    { service: { id: "plutotv" }, type: "free", link: "https://pluto.tv/br/movies/B", expiresOn: Math.round((comeco + dias * dia) / 1000) },
  ] } }];
  assert.deepEqual(await deGraca("movie/598"), [["plutotv"], 30]);

  // A guardada antes de o servidor saber o que é grátis é perguntada de novo, sem esperar vencer.
  const linha = ambiente.BANCO.prepare("UPDATE links SET opcoes = ?1 WHERE titulo = 'movie/598'");
  await linha.bind('[{"servico":"plutotv","link":"https://pluto.tv/br/movies/0123456789abcdef01234567/"}]').run();
  assert.deepEqual(await deGraca("movie/598"), [["plutotv"], 30]);
  assert.equal(perguntas.length, 2);

  recusas = [saiEm(5)];
  assert.deepEqual(await deGraca("movie/7"), [["plutotv"], 5], "o que sai do aluguel não interessa");
  agora = comeco + 4 * dia;
  await deGraca("movie/7");
  assert.equal(perguntas.length, 3);
  agora = comeco + 6 * dia;
  recusas = [saiEm(5)];
  assert.deepEqual(await deGraca("movie/7"), [["plutotv"], 36], "a data que já passou quando a resposta veio não faz perguntar todo dia");
  await deGraca("movie/7");
  assert.equal(perguntas.length, 4);
});

test("com a página de cada lugar vem até quando o título fica lá e se há português, só o que a API diz", async () => {
  const dono = await comLinks();
  const lugar = (id, type, resto) => ({ service: { id }, type, link: "https://play.hbomax.com/movie/99999999-2222-3333-4444-555555555555", ...resto });
  recusas = [[200, { streamingOptions: { br: [
    lugar("hbo", "subscription", { expiresOn: 1772247540, audios: [{ language: "eng", region: "USA" }, { language: "por", region: "BRA" }], subtitles: [] }),
    lugar("netflix", "subscription", { audios: [{ language: "eng" }], subtitles: [{ closedCaptions: true, locale: { language: "por", region: "BRA" } }] }),
    lugar("prime", "subscription", { audios: [], subtitles: [] }),
  ] } }]];
  const { opcoes } = (await dono("GET", "/api/links/movie/8")).dados;
  assert.deepEqual(opcoes.map(({ servico, ate, som }) => [servico, ate, som]), [["hbo", 1772247540000, "dublado"], ["netflix", undefined, "legendado"], ["prime", undefined, undefined]]);
  assert.deepEqual((await dono("GET", "/api/links/movie/8")).dados.opcoes, opcoes, "e fica guardado assim");
  assert.equal(perguntas.length, 1);
});

test("o endereço que já abre tocando: a resposta guardada sem ele só é pedida de novo por quem vai abrir na TV, e uma vez", async () => {
  const dono = await comLinks();
  const pagina = "https://play.hbomax.com/movie/99999999-2222-3333-4444-555555555555";
  const linha = ambiente.BANCO.prepare("INSERT INTO links (titulo, opcoes, em) VALUES ('movie/9', ?1, ?2)");
  await linha.bind(JSON.stringify([{ servico: "hbo", link: pagina, tipo: "subscription" }]), Date.now()).run();
  const video = async (busca = "") => (await dono("GET", `/api/links/movie/9${busca}`)).dados.opcoes.map((o) => o.video);
  assert.deepEqual([await video(), perguntas.length], [[undefined], 0]);
  recusas = [[200, { streamingOptions: { br: [
    { service: { id: "hbo" }, type: "subscription", link: pagina, videoLink: "https://play.hbomax.com/video/watch/9" },
    { service: { id: "prime" }, type: "subscription", link: "https://www.primevideo.com/detail/9", videoLink: "javascript:alert(1)" },
  ] } }]];
  for (const vez of [1, 2]) assert.deepEqual([await video("?video=1"), perguntas.length], [["https://play.hbomax.com/video/watch/9", null], 1], `na ${vez}ª vez`);
});

test("a resposta dos links vale um mês; volta antes a pergunta que só eles respondem: a página que falta, e se continua lá o que o TMDB não acha", async (t) => {
  const dono = await comLinks();
  const comeco = Date.now();
  const dia = 24 * 60 * 60 * 1000;
  let agora = comeco;
  t.mock.method(Date, "now", () => agora);
  const vale = async (busca, titulo = "movie/900002") => Math.round(((await dono("GET", `/api/links/${titulo}?falta=${busca}`)).dados.ate - comeco) / dia);
  assert.deepEqual([await vale("hbo"), await vale("onde"), await vale("hbo,netflix"), await vale("hbo,netflix&estreia=1"), await vale("hbo&estreia=1")], [30, 7, 7, 4, 30]);
  assert.equal(await vale("onde", "tv/1"), 30, "do que não está em lugar nenhum, quem avisa que chegou é o TMDB");
  assert.equal(perguntas.length, 2);
  agora = comeco + 8 * dia;
  assert.deepEqual([await vale("hbo"), await vale("onde", "tv/1"), perguntas.length], [30, 30, 2]);
  assert.deepEqual([await vale("onde"), perguntas.length], [15, 3], "ele pode ter saído de lá, e o TMDB não vai dizer");

  // O que só dá para alugar não some da lista de ninguém: não há por que perguntar logo.
  const guardar = (titulo, ...tipos) => ambiente.BANCO.prepare("INSERT INTO links (titulo, opcoes, em) VALUES (?1, ?2, ?3)")
    .bind(titulo, JSON.stringify(tipos.map((tipo) => ({ servico: "apple", link: "https://tv.apple.com/br/movie/1", video: null, tipo }))), comeco).run();
  await guardar("movie/8", "rent", "buy");
  await guardar("movie/9", "free");
  assert.deepEqual([await vale("onde", "movie/8"), await vale("onde", "movie/9")], [30, 38], "o que era de graça já saiu de lá");
});

test("com títulos demais para as mil perguntas do mês, cada resposta vale por mais tempo", async (t) => {
  const dono = await comLinks();
  const comeco = Date.now();
  t.mock.method(Date, "now", () => comeco);
  const vale = async (falta) => Math.round(((await dono("GET", `/api/links/movie/900002?falta=${falta}`)).dados.ate - comeco) / (24 * 60 * 60 * 1000));
  await vale("hbo");
  const encher = (quantos) => ambiente.BANCO.prepare("WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < ?1) INSERT INTO links (titulo, opcoes, em) SELECT 'tv/' || (?1 * 1000 + i), '[]', 0 FROM n").bind(quantos).run();
  await encher(499);
  assert.deepEqual([await vale("hbo"), await vale("onde")], [30, 7]);
  await encher(500);
  assert.deepEqual([await vale("hbo"), await vale("onde"), await vale("netflix&estreia=1")], [60, 14, 8]);
  assert.equal(perguntas.length, 1);
});

test("os endereços dos episódios de uma série passam direto da API para o celular, que os guarda por uma semana ou, da que acabou, por um mês", async () => {
  const dono = await comLinks();
  const passe = (await dono("POST", "/api/entrar", { senha: "pipoca doce" })).cookie.split(";")[0];
  const pedir = (titulo, busca = "", headers = { cookie: passe }) => servidor.fetch(new Request(`${CASA}/api/links/${titulo}/episodios${busca}`, { headers }), ambiente);
  assert.equal((await pedir("tv/76331", "", {})).status, 401);
  assert.equal(perguntas.length, 0);

  // A resposta vem comprimida, e abri-la no servidor gastaria o tempo de processador dele.
  const comprimida = gzipSync(JSON.stringify(responderLinks(new URL("https://exemplo.invalid/shows/tv%2F76331?series_granularity=episode"), CHAVE_DOS_LINKS)[1]));
  recusas = [new Response(comprimida, { headers: { "content-encoding": "gzip", "set-cookie": "de=fora" } })];
  const resposta = await pedir("tv/76331");
  assert.equal(perguntas[0].url.href, "https://api.movieofthenight.com/v4/shows/tv%2F76331?series_granularity=episode&country=br");
  assert.equal(perguntas[0].opcoes.headers["x-api-key"], CHAVE_DOS_LINKS);
  assert.deepEqual(["content-type", "content-encoding", "cache-control", "set-cookie"].map((nome) => resposta.headers.get(nome)), ["application/json; charset=utf-8", "gzip", "private, max-age=604800", null]);
  const corpo = Buffer.from(await resposta.arrayBuffer());
  assert.ok(corpo.equals(comprimida), "do jeito que veio");
  const { seasons } = JSON.parse(gunzipSync(corpo));
  assert.deepEqual([seasons.length, seasons[1].title, seasons[1].episodes[2].streamingOptions.br[0].videoLink], [4, "Season 2", "https://play.hbomax.com/video/watch/76331203"]);

  assert.equal((await pedir("tv/76331", "?em=hbomax&acabou=1")).headers.get("cache-control"), "private, max-age=2592000");
  assert.deepEqual((await dono("GET", "/api/links/tv/1/episodios")).dados, {}, "a série que ela não conhece");
  for (const torto of ["movie/900002", "tv/x", "tv/1234567890"]) assert.equal((await pedir(torto)).status, 404, torto);
  assert.equal(perguntas.length, 3);

  // As recusas são as mesmas dos outros links, com a mesma pausa.
  recusas = [[429, {}], [429, {}]];
  assert.deepEqual([await dono("GET", "/api/links/tv/76331/episodios")].map(({ status, dados }) => [status, dados.erro]), [[429, "cota"]]);
  assert.equal((await dono("GET", "/api/links/tv/70523/episodios")).status, 429);
  assert.equal((await dono("GET", "/api/links/tv/70523")).status, 429);
  assert.equal(perguntas.length, 5);
  assert.equal((await dono("GET", "/api/estado")).dados.links.parados, "cota");
});

test("sem a chave dos links, ninguém pergunta pelos episódios", async () => {
  const dono = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  assert.deepEqual([await dono("GET", "/api/links/tv/76331/episodios")].map(({ status, dados }) => [status, dados.erro]), [[424, "chave"]]);
  assert.equal(perguntas.length, 0);
});

test("com as perguntas do mês acabadas, vale o que já foi achado, e o servidor não insiste", async (t) => {
  const dono = await comLinks();
  await dono("GET", "/api/links/movie/900002");
  const cheia = [429, { message: "Too many requests" }];
  recusas = [cheia];
  assert.deepEqual((await dono("GET", "/api/links/tv/76331")).dados.opcoes.map((o) => o.servico), ["hbo"], "a recusa pela pressa passa na segunda vez");
  assert.equal((await dono("GET", "/api/estado")).dados.links.parados, null);

  perguntas = [];
  recusas = [cheia, cheia];
  const recusada = await dono("GET", "/api/links/movie/496243");
  assert.deepEqual([recusada.status, recusada.dados.erro], [429, "cota"]);
  assert.equal((await dono("GET", "/api/estado")).dados.links.parados, "cota");
  assert.equal((await dono("GET", "/api/links/tv/1")).status, 429);
  assert.deepEqual((await dono("GET", "/api/links/movie/900002")).dados.opcoes, FAROL);
  assert.equal(perguntas.length, 2, "parado, só responde o que já sabe");

  // Vencida, a página guardada ainda vale enquanto não vem outra; passada a hora, o servidor pergunta de novo.
  const agora = Date.now();
  t.mock.method(Date, "now", () => agora + 40 * 24 * 60 * 60 * 1000);
  recusas = [[403, { message: "You have exceeded your monthly quota" }]];
  assert.deepEqual((await dono("GET", "/api/links/movie/900002")).dados.opcoes, FAROL);
  assert.equal((await dono("GET", "/api/estado")).dados.links.parados, "cota", "a recusa que fala de cota não é da chave");
  t.mock.method(Date, "now", () => agora + 41 * 24 * 60 * 60 * 1000);
  assert.equal((await dono("GET", "/api/estado")).dados.links.parados, null);
  assert.equal((await dono("GET", "/api/links/movie/496243")).status, 200);
});

test("a chave dos links recusada depois para tudo até a troca; a queda da API não para nada", async () => {
  const dono = await comLinks();
  recusas = [[500, {}]];
  assert.deepEqual((await dono("GET", "/api/links/movie/900002")).dados, { erro: "fora", veio: 500 });
  assert.equal((await dono("GET", "/api/estado")).dados.links.parados, null);
  recusas = [[400, { message: "Invalid API key" }]];
  assert.deepEqual((await dono("GET", "/api/links/movie/900002")).dados, { erro: "chave" }, "vale o motivo escrito");
  assert.equal((await dono("GET", "/api/estado")).dados.links.parados, "chave");
  assert.equal((await dono("GET", "/api/links/movie/900002")).status, 424);
  assert.equal((await dono("PUT", "/api/links/chave", { chave: CHAVE_DOS_LINKS })).dados.parados, null);
  assert.deepEqual((await dono("GET", "/api/links/movie/900002")).dados.opcoes, FAROL);
});

test("a chave certa com as perguntas do mês acabadas é guardada, e o app fica sabendo", async () => {
  const dono = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  recusas = [[429, {}], [429, {}]];
  assert.equal((await dono("PUT", "/api/links/chave", { chave: CHAVE_DOS_LINKS })).dados.parados, "cota");
  recusas = [[503, {}]];
  assert.deepEqual((await dono("PUT", "/api/links/chave", { chave: "outra-chave-com-a-api-fora-do-ar" })).dados, { erro: "fora", veio: 503 });
  recusas = [[404, { message: "Not found" }]];
  assert.deepEqual((await dono("PUT", "/api/links/chave", { chave: "outra-chave-com-o-endereco-mudado" })).dados, { erro: "fora", veio: 404 }, "nem o filme de prova ela conhece");
  assert.equal((await dono("GET", "/api/estado")).dados.links.parados, "cota", "sem conferir, a de antes continua");
});

test("o Top 10 de um streaming: uma pergunta para os dois lados, guardada para quem foi convidado também, e dentro das 50 consultas ao banco", async () => {
  const dono = await comLinks();
  await dono("PUT", "/api/chave", { chave: CHAVE });
  const aoTmdb = globalThis.fetch;
  globalThis.fetch = async (endereco, opcoes) => {
    const resposta = await aoTmdb(endereco, opcoes);
    return new URL(endereco).hostname === "api.themoviedb.org" ? new Response(JSON.stringify(responderTmdb(new URL(new URL(endereco).href.replace("/3/", "/tmdb/")))[1])) : resposta;
  };
  assert.equal((await aparelho()("GET", "/api/top10/hbomax")).status, 401);
  for (const torto of ["mubi", "claro", "hbo", "HBOMAX", "hbomax/filmes", ""]) assert.equal((await dono("GET", `/api/top10/${torto}`)).status, 404, torto);
  perguntas = [];
  let consultas = 0;
  const { prepare } = ambiente.BANCO;
  ambiente.BANCO.prepare = (sql) => (consultas++, prepare(sql));
  const { status, dados } = await dono("GET", "/api/top10/hbomax");
  ambiente.BANCO.prepare = prepare;
  assert.deepEqual([status, dados.filmes.length, dados.series.length], [200, 10, 10]);
  assert.deepEqual(perguntas.filter(({ url }) => url.hostname === "api.movieofthenight.com").map(({ url }) => url.pathname + url.search), ["/v4/shows/top?country=br&service=hbo"]);
  assert.ok(consultas < 10, `${consultas} consultas ao banco: com uma por título, um Top 10 cheio passaria das 50 do plano grátis da Cloudflare`);

  const dela = { BANCO: bancoDeMentira(), COMUM: ambiente.BANCO, FOLGA: 0 };
  const ela = aparelho(dela);
  await ela("POST", "/api/comecar", { senha: "guaraná com pipoca" });
  perguntas = [];
  assert.deepEqual((await ela("GET", "/api/top10/hbomax")).dados, dados);
  assert.deepEqual(perguntas, []);
});

test("sem a chave dos links, ou com a API fora do ar, o Top 10 não vem, e nada fica guardado", async () => {
  const dono = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  assert.deepEqual([await dono("GET", "/api/top10/netflix")].map(({ status, dados }) => [status, dados.erro]), [[424, "chave"]]);
  await dono("PUT", "/api/links/chave", { chave: CHAVE_DOS_LINKS });
  for (const [status, dados, erro] of [[500, {}, "fora"], [404, { message: "Not found" }, "fora"], [402, {}, "cota"]]) {
    recusas = [[status, dados]];
    assert.equal((await dono("GET", "/api/top10/netflix")).dados.erro, erro, status);
  }
  assert.equal(await ambiente.BANCO.prepare("SELECT * FROM top10").first(), null);
});

test("a sinopse em português: só para quem entrou, escrita uma vez, e a IA fora do ar não guarda nada", async () => {
  const dono = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  const artigos = [{ artigo: "https://en.wikipedia.org/wiki/Fleabag", texto: "A woman runs a small café in London that nobody visits." }];
  const texto = "Em Londres, uma mulher toca um café que ninguém visita e conta para a câmera o que esconde da família.";
  for (const metodo of ["GET", "POST"]) assert.equal((await aparelho()(metodo, "/api/sinopses/tv/67070", metodo === "POST" ? { artigos } : undefined)).status, 401, metodo);
  assert.deepEqual((await dono("GET", "/api/sinopses/tv/67070")).dados, { sinopse: null });
  assert.deepEqual(await dono("POST", "/api/sinopses/tv/67070", { artigos }), { status: 502, dados: { erro: "fora" }, cookie: null }, "sem a IA ligada");

  const pedidos = [];
  ambiente.IA = { run: async (modelo, pedido) => (pedidos.push({ modelo, pedido }), { choices: [{ message: { content: texto } }] }) };
  const pronta = { sinopse: { texto, artigo: artigos[0].artigo } };
  assert.deepEqual((await dono("POST", "/api/sinopses/tv/67070", { artigos })).dados, pronta);
  assert.deepEqual((await dono("POST", "/api/sinopses/tv/67070", { artigos })).dados, pronta);
  assert.deepEqual((await dono("GET", "/api/sinopses/tv/67070")).dados, pronta);
  assert.equal(pedidos.length, 1);
  const [{ modelo, pedido: { messages: [regras, trecho], chat_template_kwargs: jeito } }] = pedidos;
  assert.match(modelo, /^@cf\//);
  assert.deepEqual([regras.role, trecho], ["system", { role: "user", content: artigos[0].texto }], "o artigo não vai junto com as regras: dentro dele, ninguém manda na IA");
  assert.equal(jeito.enable_thinking, false, "pensando, ela gasta a resposta toda antes de escrever");

  for (const torto of [undefined, {}, { artigos: [] }, { artigos: [{ ...artigos[0], artigo: "https://golpe.exemplo/" }] }]) assert.equal((await dono("POST", "/api/sinopses/tv/1", torto)).status, 400, JSON.stringify(torto));
  for (const [metodo, caminho] of [["GET", "person/1"], ["GET", "tv/x"], ["GET", "tv/1/2"], ["DELETE", "tv/67070"], ["PUT", "tv/67070"]]) assert.equal((await dono(metodo, `/api/sinopses/${caminho}`)).status, 404, `${metodo} ${caminho}`);
  assert.equal(pedidos.length, 1);
});

test("pedido torto é recusado", async () => {
  const dono = aparelho();
  await dono("POST", "/api/comecar", { senha: "pipoca doce" });
  for (const mudancas of [[{ id: "outra/coisa", dados: {}, mudou: 1 }], [{ id: "titulos/a b", dados: {}, mudou: 1 }], [{ id: "titulos/a", dados: [], mudou: 1 }], [{ id: "titulos/a", dados: {}, mudou: "1" }], "nada"])
    assert.equal((await dono("POST", "/api/trocar", { desde: 0, mudancas })).status, 400);
});

test("os arquivos do app saem daqui mesmo, cada um com o seu tipo e só com o que a página pode abrir", async () => {
  const pedir = (caminho, opcoes) => servidor.fetch(new Request(CASA + caminho, opcoes), ambiente);
  for (const [caminho, tipo] of [["/", "text/html"], ["/app.js", "text/javascript"], ["/estilo.css", "text/css"], ["/fontes/neon.woff2", "font/woff2"], ["/icones/icone-192.png", "image/png"], ["/manifest.webmanifest", "application/manifest+json"]]) {
    const resposta = await pedir(caminho);
    assert.equal(resposta.status, 200, caminho);
    assert.ok(resposta.headers.get("content-type").startsWith(tipo), caminho);
    assert.match(resposta.headers.get("content-security-policy"), /default-src 'none'; script-src 'self'.*; connect-src 'self' https:\/\/image\.tmdb\.org https:\/\/query\.wikidata\.org https:\/\/pt\.wikipedia\.org https:\/\/en\.wikipedia\.org( https:\/\/(es|fr|it|de|ja)\.wikipedia\.org){5};/);
    assert.equal(resposta.headers.get("x-content-type-options"), "nosniff");
    assert.deepEqual(Buffer.from(await resposta.arrayBuffer()), readFileSync(new URL(`../publico${caminho === "/" ? "/index.html" : caminho}`, import.meta.url)), caminho);
  }
  const marca = (await pedir("/app.js")).headers.get("etag");
  const denovo = await pedir("/app.js", { headers: { "if-none-match": `W/${marca}` } });
  assert.deepEqual([denovo.status, await denovo.text()], [304, ""]);
  assert.equal((await pedir("/app.js", { headers: { "if-none-match": '"outra"' } })).status, 200);
  for (const nada of ["/servidor/index.js", "/wrangler.jsonc", "/__proto__", "/constructor", "/js/", "/api"]) assert.equal((await pedir(nada)).status, 404, nada);
  assert.equal((await pedir("/", { method: "POST" })).status, 405);
});

test("tudo o que o celular guarda para abrir sem internet existe no pacote, com a marca que ele vai conferir", () => {
  const lista = readFileSync(new URL("../publico/sw.js", import.meta.url), "utf8").match(/^const ARQUIVOS = (\{[\s\S]*?\});$/m)[1];
  const guardados = Object.entries(JSON.parse(lista.replace(/,\s*\}$/, "}")));
  const pacote = arquivosDoApp();
  assert.ok(guardados.length > 20);
  assert.deepEqual(guardados.filter(([endereco, marca]) => marcaDe(pacote[endereco]?.corpo ?? "") !== marca), []);
});
