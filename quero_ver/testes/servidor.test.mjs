/** O servidor: quem entra, a lista que volta inteira num celular novo e as perguntas ao TMDB. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { afterEach, beforeEach, test } from "node:test";
import { arquivosDoApp } from "../ferramentas/empacotar.mjs";
import { montar } from "../servidor/index.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";

const CASA = "https://app.exemplo";
const CHAVE = "chave-de-mentira-para-o-teste";
const servidor = montar(arquivosDoApp());
let ambiente;
let perguntas;
const fetchDeVerdade = globalThis.fetch;

beforeEach(() => {
  ambiente = { BANCO: bancoDeMentira() };
  perguntas = [];
  globalThis.fetch = async (endereco, opcoes) => {
    const url = new URL(endereco);
    perguntas.push({ url, opcoes });
    const chave = url.searchParams.get("api_key") || opcoes.headers.authorization?.slice(7);
    if (chave !== CHAVE && !chave?.startsWith("eyJ")) return new Response("{}", { status: 401 });
    if (url.pathname.endsWith("/movie/404")) return new Response("{}", { status: 404 });
    return new Response(JSON.stringify({ caminho: url.pathname }), { status: 200 });
  };
});
afterEach(() => (globalThis.fetch = fetchDeVerdade));

/** Um aparelho com o próprio cookie, como o Chrome de um celular. */
function aparelho() {
  let cookie = "";
  return async (metodo, caminho, corpo) => {
    const resposta = await servidor.fetch(new Request(CASA + caminho, {
      method: metodo,
      headers: { ...(cookie && { cookie }), "content-type": "application/json" },
      body: corpo && JSON.stringify(corpo),
    }), ambiente);
    const novo = resposta.headers.get("set-cookie");
    if (novo) cookie = novo.split(";")[0];
    const texto = await resposta.text();
    return { status: resposta.status, dados: texto.startsWith("{") ? JSON.parse(texto) : texto, cookie: novo };
  };
}

const titulo = (id, nome, mudou) => ({ id: `titulos/${id}`, dados: { titulo: nome }, mudou });

test("celular resetado: entra com a senha e a lista volta inteira", async () => {
  const antigo = aparelho();
  assert.deepEqual((await antigo("GET", "/api/estado")).dados, { app: "quero-ver", temSenha: false, temChave: false, pedeConvite: false });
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

test("a mudança mais nova vale, e o que foi tirado chega como tirado", async () => {
  const um = aparelho();
  await um("POST", "/api/comecar", { senha: "pipoca doce" });
  await um("POST", "/api/trocar", { desde: 0, mudancas: [titulo("filme-1", "Duna", 100)] });
  const atrasada = await um("POST", "/api/trocar", { desde: 1, mudancas: [titulo("filme-1", "Nome velho", 50)] });
  assert.deepEqual(atrasada.dados, { itens: [], ate: 1, temMais: false });
  const tirada = await um("POST", "/api/trocar", { desde: 1, mudancas: [{ id: "titulos/filme-1", dados: null, mudou: 101 }] });
  assert.deepEqual(tirada.dados.itens, [{ id: "titulos/filme-1", dados: null, mudou: 101 }]);
});

test("uma lista grande chega em partes, sem faltar nada", async () => {
  const um = aparelho();
  await um("POST", "/api/comecar", { senha: "pipoca doce" });
  for (const comeco of [0, 100, 200]) {
    const leva = Array.from({ length: 100 }, (_, i) => titulo(`filme-${comeco + i}`, "Título", 1));
    assert.equal((await um("POST", "/api/trocar", { desde: 0, mudancas: leva })).status, 200);
  }
  const vistos = new Set();
  let desde = 0;
  let voltas = 0;
  for (let temMais = true; temMais; voltas++) {
    const { dados } = await um("POST", "/api/trocar", { desde, mudancas: [] });
    dados.itens.forEach((i) => vistos.add(i.id));
    ({ ate: desde, temMais } = dados);
  }
  assert.equal(vistos.size, 300);
  assert.ok(voltas <= 4);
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
  assert.equal((await dono("GET", "/api/tmdb/tv/70523/recommendations?page=1")).status, 200);
  assert.equal((await dono("GET", "/api/tmdb/collection/2344")).status, 200);
  assert.equal((await dono("GET", "/api/tmdb/tv/70523/season/2?language=pt-BR")).status, 200);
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
  for (const caminho of ["account", "movie/1/rating", "movie/../account", "authentication/token/new", "person/1/recommendations", "movie/x/recommendations", "collection/2344/images", "tv/70523/season/2/images", "movie/1/season/2"])
    assert.equal((await dono("GET", `/api/tmdb/${caminho}`)).status, 404, caminho);
  assert.equal(perguntas.length, antes);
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
    assert.match(resposta.headers.get("content-security-policy"), /default-src 'none'; script-src 'self'/);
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

test("tudo o que o celular guarda para abrir sem internet existe no pacote", () => {
  const lista = readFileSync(new URL("../publico/sw.js", import.meta.url), "utf8").match(/^const ARQUIVOS = (\[[\s\S]*?\]);$/m)[1];
  const guardados = JSON.parse(lista.replace(/,\s*\]$/, "]"));
  assert.ok(guardados.length > 20);
  assert.deepEqual(guardados.filter((g) => !Object.hasOwn(arquivosDoApp(), g)), []);
});
