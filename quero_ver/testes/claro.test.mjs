/**
 * A página dos títulos no Claro tv+: qual das versões de lá o servidor escolhe, o que ela pede à parte, por quanto tempo vale e quem cuida
 * das da lista.
 */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { tituloConferido } from "../publico/js/titulo.js";
import { montar } from "../servidor/index.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { DO_CLARO, responderClaro } from "./claro_de_mentira.mjs";

const APP = "https://app.exemplo.invalid";
const AS_OITO = Date.parse("2027-01-04T08:00:00-03:00");
const UM_MINUTO = 60_000;
const UM_DIA = 24 * 60 * UM_MINUTO;
const HBO = { name: "HBO", hasLive: true };
const DO_PACOTE = { name: "Warner Channel", hasLive: true };
const ABERTO = { name: "Claro Video", isFree: true };
const A_PARTE = { name: "Looke" };
const CLARO = { s: "claro", nome: "Claro tv+" };
const DUNA = { nome: "Duna", original: "Dune", ano: 2021 };

const servidor = montar({});
let ambiente;
let dono;
let agora;
/** O que o site de lá tem, os nomes procurados nele, as fichas que lhe pediram e o que acontece antes de cada resposta. */
let catalogo;
let procurados;
let fichas;
let antesDeResponder;

beforeEach(async (t) => {
  [agora, catalogo, procurados, fichas, antesDeResponder] = [AS_OITO, DO_CLARO, [], [], () => null];
  ambiente = { BANCO: bancoDeMentira(), CLARO: "https://claro.exemplo.invalid" };
  t.mock.method(Date, "now", () => agora);
  t.mock.method(console, "error", () => {});
  t.mock.method(globalThis, "fetch", async (endereco, { headers }) => {
    const url = new URL(endereco);
    assert.equal(url.hostname, "claro.exemplo.invalid");
    if (url.searchParams.has("query")) procurados.push(url.searchParams.get("query"));
    else fichas.push([url.searchParams.get("include"), ...url.searchParams.getAll("id").map(Number)]);
    const [status, dados] = (await antesDeResponder()) || responderClaro(url, Object.fromEntries(new Headers(headers)), catalogo);
    return new Response(JSON.stringify(dados), { status });
  });
  dono = await entrar(ambiente);
});

/** Alguém que criou a senha num app: o jeito de pedir ao servidor dele. */
async function entrar(app) {
  const pedir = async (metodo, caminho, corpo, cookie = "") => {
    const resposta = await servidor.fetch(new Request(`${APP}/api/${caminho}`, { method: metodo, headers: { "content-type": "application/json", cookie }, body: corpo && JSON.stringify(corpo) }), app);
    return { status: resposta.status, cookie: resposta.headers.get("set-cookie")?.split(";")[0], dados: await resposta.json() };
  };
  const { cookie } = await pedir("POST", "comecar", { senha: "pipoca doce" });
  return (metodo, caminho, corpo) => pedir(metodo, caminho, corpo, cookie);
}

const noClaro = (titulo, quem) => dono("GET", `claro/${titulo}?${new URLSearchParams(quem)}`);
const naPagina = (id, pasta = "filme/duna") => `https://www.clarotvmais.com.br/${pasta}/${id}`;
const daqui = (dias) => new Date(agora + dias * UM_DIA).toISOString();

/* Decisão do Rafael: README.md, 01/01/2027, a página do Claro sem o botão de assistir. */
test("das versões do título, vale a do melhor canal que está lá hoje, e se sabe o que ela pede à parte", async () => {
  const duna = (id, mais) => ({ id, title: "Duna", type: "movie", ano: 2021, canais: [HBO], ...mais });
  let n = 0;
  for (const [porque, versoes, certa, pede = "HBO"] of [
    ["a de um canal, e não a da loja", [duna(1, { canais: [] }), duna(2)], 2],
    ["a da loja, quando só há ela", [duna(1, { canais: [] })], 1, "loja"],
    ["o canal vendido à parte antes da loja, mesmo que dure menos", [duna(1, { canais: [] }), duna(2, { canais: [A_PARTE], ate: daqui(9) })], 2, "Looke"],
    ["o que vem para todos antes de todos os outros", [duna(1, { canais: [A_PARTE] }), duna(2), duna(3, { canais: [ABERTO] })], 3, null],
    ["o do pacote da TV antes do HBO, que passa nela e é vendido à parte", [duna(1, { ate: daqui(900) }), duna(2, { canais: [DO_PACOTE], ate: daqui(9) })], 2, null],
    ["o Telecine e o Premiere também são vendidos à parte", [duna(1, { canais: [{ name: "Premiere FC", hasLive: true }, { name: "Telecine", hasLive: true }] })], 1, "Premiere FC"],
    ["dos vendidos à parte, primeiro o que passa na TV", [duna(1, { canais: [A_PARTE], ate: daqui(900) }), duna(2, { ate: daqui(9) })], 2],
    ["em mais de um canal, conta o melhor deles", [duna(1), duna(2, { canais: [A_PARTE, HBO, ABERTO] })], 2, null],
    ["entre iguais, a que dura mais", [duna(1, { ate: daqui(10) }), duna(2, { ate: daqui(90) }), duna(3, { ate: daqui(40) })], 2],
    ["a sem prazo dura mais que todas", [duna(1, { ate: daqui(900) }), duna(2)], 2],
    ["a que venceu, não, nem a que ainda vai chegar", [duna(1, { ate: daqui(-1) }), duna(2, { desde: daqui(1) }), duna(3, { canais: [] })], 3, "loja"],
    ["a de outro ano, não; com um de diferença, sim", [duna(1, { ano: 1984 }), duna(2, { ano: 2022, canais: [] })], 2, "loja"],
    ["a com o nome parecido, não", [duna(1, { title: "Planeta Duna" }), duna(2, { title: "Duna: Parte Dois" })], null, null],
    ["com o nome original, sim", [duna(1, { title: "DUNE" })], 1],
    ["o nome que vale é o da ficha, e a pontuação não conta", [duna(1, { naBusca: "Dune", title: "Duná!" })], 1],
    ["a série, não, nem a que a busca chama de filme", [duna(1, { type: "tvshow" }), duna(2, { type: "tvshow", tipoNaBusca: "movie" })], null, null],
    ["o filme que a busca chama de série, sim", [duna(1, { tipoNaBusca: "tvshow" })], 1],
    ["a que é para quem não vê ou não ouve só diz isso na busca", [duna(1, { naBusca: "Duna (Acessibilidade)", canais: [ABERTO] }), duna(2)], 2],
    ["nenhuma", [], null, null],
  ]) {
    catalogo = versoes;
    const { status, dados } = await noClaro(`movie/${++n}`, DUNA);
    assert.deepEqual([status, dados.link && Number(dados.link.split("/").pop()), dados.pede], [200, certa, pede], porque);
  }
});

test("o endereço é o da página de lá, do filme ou da série, e o nome vai inteiro à busca", async () => {
  assert.deepEqual((await noClaro("movie/438631", DUNA)).dados, { link: naPagina(2002), pede: "HBO" });
  assert.deepEqual((await noClaro("tv/70523", { nome: "Dark", original: "Dark", ano: 2017 })).dados, { link: naPagina(1002004, "series-programa-de-tv/dark"), pede: null });
  catalogo = [{ id: 7, title: "Harry Potter e a Câmara: 50% + 1 & só", type: "movie", ano: 2002 }];
  assert.deepEqual((await noClaro("movie/7", { nome: "Harry Potter e a Câmara: 50% + 1 & só", ano: 2002 })).dados, { link: naPagina(7, "filme/harry-potter-e-a-camara-50-1-so"), pede: "loja" });
  assert.deepEqual(procurados, ["Duna", "Dark", "Harry Potter e a Câmara: 50% + 1 & só"]);
  // Os detalhes, que pesam, só os das versões do filme, para saber até quando cada uma vale.
  assert.deepEqual(fichas, [[null, 2001, 2002, 2003, 1002004], ["details", 2001, 2002], [null, 2001, 2002, 2003, 1002004], [null, 7], ["details", 7]]);
});

test("o que a busca não acha, ou que lá tem o nome da temporada, é pedido pelo número", async () => {
  catalogo = [{ id: 1017748440, title: "O Nome da Temporada", type: "tvshow", ano: 2020, canais: [HBO] }, { id: 1710624, title: "Duna", type: "movie", ano: 2021, ate: daqui(3) }];
  assert.deepEqual((await noClaro("tv/224377", DUNA)).dados, { link: naPagina(1017748440, "series-programa-de-tv/o-nome-da-temporada"), pede: "HBO" });
  assert.deepEqual((await noClaro("movie/17578", DUNA)).dados, { link: naPagina(1710624), pede: "loja" });
  assert.deepEqual([procurados, fichas], [[], [[null, 1017748440], [null, 1710624], ["details", 1710624]]]);
  // Saiu de lá: o servidor fica sem página, em vez de guardar uma que não existe.
  [agora, catalogo] = [agora + 4 * UM_DIA, []];
  assert.deepEqual((await noClaro("movie/17578", DUNA)).dados, { link: null, pede: null });
});

test("a página achada vale até vencer, no máximo por um mês, e a que falta, por uma semana", async () => {
  const depoisDe = async (dias, titulo = "movie/1") => {
    agora = AS_OITO + dias * UM_DIA;
    return [(await noClaro(titulo, DUNA)).dados.link, procurados.length];
  };
  const doCanal = { id: 1, title: "Duna", type: "movie", ano: 2021, canais: [HBO], ate: daqui(12) };
  const daLoja = { id: 2, title: "Duna", type: "movie", ano: 2021 };
  catalogo = [doCanal, daLoja];
  assert.deepEqual([await depoisDe(0), await depoisDe(11.9)], [[naPagina(1), 1], [naPagina(1), 1]]);
  assert.deepEqual([await depoisDe(12.1), await depoisDe(42)], [[naPagina(2), 2], [naPagina(2), 2]], "venceu a do canal, e sobrou a da loja");
  catalogo = [daLoja, { ...doCanal, id: 3, ate: daqui(900) }];
  assert.deepEqual(await depoisDe(42.2), [naPagina(3), 3], "de mês em mês, pode ter chegado uma melhor");

  [catalogo, procurados] = [[], []];
  assert.deepEqual([await depoisDe(50, "movie/2"), await depoisDe(56.9, "movie/2")], [[null, 1], [null, 1]]);
  catalogo = [daLoja];
  assert.deepEqual(await depoisDe(57.1, "movie/2"), [naPagina(2), 2]);
});

test("só quem entrou pede, com o nome e o ano, e o site que não responde não vira resposta guardada", async () => {
  const semEntrar = await servidor.fetch(new Request(`${APP}/api/claro/movie/1?nome=Duna&ano=2021`), ambiente);
  assert.equal(semEntrar.status, 401);
  assert.deepEqual([(await noClaro("movie/1", { nome: "Duna" })).status, (await noClaro("movie/1", { ano: 2021 })).status, (await noClaro("person/1", DUNA)).status], [400, 400, 404]);
  assert.deepEqual(procurados, []);
  antesDeResponder = () => [403, {}];
  assert.deepEqual([(await noClaro("movie/438631", DUNA)).status, (await noClaro("movie/438631", DUNA)).dados], [502, { erro: "fora" }]);
  antesDeResponder = () => null;
  for (const qual of ["a do site", "a guardada"]) assert.deepEqual((await noClaro("movie/438631", DUNA)).dados, { link: naPagina(2002), pede: "HBO" }, qual);
  assert.equal(procurados.length, 3);
});

/* Da lista, quem cuida é o relógio. */

const serie = (tmdb, titulo, ano) => filme(tmdb, titulo, { id: `serie-${tmdb}`, tipo: "serie", ano });
const filme = (tmdb, titulo, mais) => ({ id: `filme-${tmdb}`, tmdb, tipo: "filme", titulo, ano: 2021, estado: "quero", onde: { assinatura: [{ s: "netflix", nome: "Netflix" }, CLARO] }, ...mais });
const guardar = (...titulos) => dono("POST", "trocar", { desde: 0, mudancas: titulos.map((t) => ({ id: `titulos/${t.id}`, dados: tituloConferido(t), mudou: agora })) });
/** A batida do relógio, tantos minutos depois das oito. */
async function relogio(minuto, app = ambiente) {
  agora = AS_OITO + minuto * UM_MINUTO;
  await servidor.scheduled({ scheduledTime: agora }, app);
}
/** O que a lista sabe de cada título no Claro, {id: o campo}, como o app o recebe na troca: o endereço da página ou o que ela pede. */
async function daLista(quem = dono, campo = "link") {
  const { itens } = (await quem("POST", "trocar", { desde: 0, mudancas: [] })).dados;
  return Object.fromEntries(itens.filter(({ dados }) => dados).map(({ id, dados }) => [id.split("/")[1], dados.onde?.assinatura?.find(({ s }) => s === "claro")?.[campo]]));
}

test("com o app fechado, o relógio põe a página nos títulos da lista, um por batida, e descansa quando não falta nenhum", async () => {
  await guardar(
    filme(438631, "Duna"),
    serie(70523, "Dark", 2017),
    filme(3, "Duna", { estado: "visto" }),
    filme(4, "Duna", { onde: { assinatura: [{ s: "netflix", nome: "Netflix" }], aluguel: [CLARO] } }),
    filme(5, "Duna", { id: "manual-duna", tmdb: undefined }),
    filme(6, "Duna", { onde: undefined }),
  );
  await relogio(0);
  assert.equal(procurados.length, 1);
  await relogio(1);
  const certas = { "filme-438631": naPagina(2002), "serie-70523": naPagina(1002004, "series-programa-de-tv/dark"), "filme-3": undefined, "filme-4": undefined, "manual-duna": undefined, "filme-6": undefined };
  assert.deepEqual(await daLista(), certas);
  assert.deepEqual(Object.entries(await daLista(dono, "pede")).filter(([, pede]) => pede), [["filme-438631", "HBO"]]);
  assert.deepEqual([...procurados].sort(), ["Dark", "Duna"]);

  // Quem entra na lista é visto na volta do descanso, de 15 minutos.
  await relogio(2);
  await guardar(filme(9, "Planeta de Areia", { original: "Duna" }));
  for (const minuto of [3, 10, 16]) await relogio(minuto);
  assert.equal((await daLista())["filme-9"], undefined);
  await relogio(17);
  assert.equal((await daLista())["filme-9"], naPagina(2002));
  assert.equal(procurados.length, 3);
});

test("a página que venceu é trocada pela que vale, e sai quando não há outra; o resto do título fica como estava", async () => {
  catalogo = [{ id: 1, title: "Duna", type: "movie", ano: 2021, canais: [HBO], ate: daqui(2) }];
  const t = filme(438631, "Duna", { topicos: ["Espaço"], onde: { assinatura: [{ s: "netflix", nome: "Netflix", link: "https://www.netflix.com/title/70136120" }, CLARO], aluguel: [{ s: "apple", nome: "Apple TV" }] } });
  await guardar(t);
  const comALink = (link, pede = "HBO") => tituloConferido({ ...t, onde: { ...t.onde, assinatura: [t.onde.assinatura[0], { ...CLARO, link, pede }] } });
  const agoraNaLista = async () => (await dono("POST", "trocar", { desde: 0, mudancas: [] })).dados.itens[0].dados;
  const doDia = async (dia) => (await relogio(dia * 24 * 60), agoraNaLista());
  assert.deepEqual([await doDia(0), await doDia(1)], [comALink(naPagina(1)), comALink(naPagina(1))]);
  catalogo = [{ ...catalogo[0], id: 2, ate: daqui(20) }];
  assert.deepEqual([await doDia(2.1), procurados.length], [comALink(naPagina(2)), 2]);
  catalogo = [];
  assert.deepEqual([await doDia(30), procurados.length], [comALink(null, null), 3]);
  await relogio(30 * 24 * 60 + 1);
  assert.equal(procurados.length, 3, "não achar também é resposta");
});

test("o título que já tem a página ganha o que ela pede, e o perde quando o canal passa a vir no plano", async () => {
  const comAPagina = { onde: { assinatura: [{ ...CLARO, link: naPagina(1) }] } };
  catalogo = [{ id: 1, title: "Duna", type: "movie", ano: 2021, canais: [HBO] }];
  await guardar(filme(438631, "Duna", comAPagina));
  const sabe = async () => [(await daLista())["filme-438631"], (await daLista(dono, "pede"))["filme-438631"]];
  await relogio(0);
  assert.deepEqual(await sabe(), [naPagina(1), "HBO"]);
  // Um celular com o app de antes guarda o título sem isso: volta do que já se sabe.
  agora += 10 * UM_MINUTO;
  await guardar(filme(438631, "Duna", comAPagina));
  assert.deepEqual(await sabe(), [naPagina(1), undefined]);
  await relogio(20);
  assert.deepEqual([...await sabe(), procurados.length], [naPagina(1), "HBO", 1]);
  catalogo = [{ ...catalogo[0], canais: [DO_PACOTE] }];
  await relogio(29 * 24 * 60);
  assert.deepEqual(await sabe(), [naPagina(1), "HBO"]);
  for (const minuto of [0, 1, 2]) {
    await relogio(31 * 24 * 60 + minuto);
    assert.deepEqual([...await sabe(), procurados.length], [naPagina(1), undefined, 2]);
  }
});

test("a mudança que a pessoa faz enquanto o site responde não se perde", async () => {
  await guardar(filme(438631, "Duna"));
  antesDeResponder = async () => (await guardar(filme(438631, "Duna", { topicos: ["Espaço"] })), null);
  await relogio(0);
  const { dados } = (await dono("POST", "trocar", { desde: 0, mudancas: [] })).dados.itens[0];
  assert.deepEqual([dados.topicos, dados.onde.assinatura[1].link], [["Espaço"], naPagina(2002)]);

  // E o título tirado da lista nesse meio-tempo não volta.
  await guardar(filme(7, "Duna"));
  antesDeResponder = async () => (await dono("POST", "trocar", { desde: 0, mudancas: [{ id: "titulos/filme-7", dados: null, mudou: agora + 1 }] }), null);
  await relogio(30);
  assert.deepEqual(Object.keys(await daLista()), ["filme-438631"]);
  // Nem atrasa o seguinte.
  antesDeResponder = () => null;
  await guardar(serie(70523, "Dark", 2017));
  await relogio(31);
  assert.equal((await daLista())["serie-70523"], naPagina(1002004, "series-programa-de-tv/dark"));
});

test("quando o site recusa, o relógio espera cinco minutos, e a cada recusa seguida, cinco a mais", async () => {
  await guardar(filme(1, "Duna"), filme(2, "Matrix", { ano: 1999 }), serie(3, "Dark", 2017));
  /** Os minutos em que ele pergunta ao site. */
  const pergunta = async (de, ate) => {
    const quando = [];
    for (let minuto = de; minuto <= ate; minuto++) {
      const antes = procurados.length;
      await relogio(minuto);
      if (procurados.length > antes) quando.push(minuto);
    }
    return quando;
  };
  antesDeResponder = () => [403, {}];
  assert.deepEqual(await pergunta(0, 49), [0, 5, 15, 30]);
  const { valor } = await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = 'claro'").first();
  assert.deepEqual(JSON.parse(valor), { em: AS_OITO + 30 * UM_MINUTO, recusas: 4, porque: "o Claro respondeu 403" });
  antesDeResponder = () => (procurados.length > 5 ? [403, {}] : null);
  assert.deepEqual(await pergunta(50, 60), [50, 51, 56], "depois de uma resposta, a conta recomeça");
});

test("o título que nunca responde não segura os outros", async (t) => {
  await guardar(filme(1, "Duna"), serie(2, "Dark", 2017));
  antesDeResponder = () => (procurados.at(-1) === "Duna" ? [500, {}] : null);
  const sorte = t.mock.method(Math, "random", () => 0);
  await relogio(0);
  sorte.mock.mockImplementation(() => 0.99);
  await relogio(5);
  assert.deepEqual(await daLista(), { "filme-1": undefined, "serie-2": naPagina(1002004, "series-programa-de-tv/dark") });
});

test("no app de outra pessoa, a página já achada serve, e só a lista dela muda", async () => {
  await guardar(filme(438631, "Duna"));
  await relogio(0);
  const dela = { BANCO: bancoDeMentira(), COMUM: ambiente.BANCO, CLARO: ambiente.CLARO };
  const ela = await entrar(dela);
  await ela("POST", "trocar", { desde: 0, mudancas: [filme(438631, "Duna"), serie(70523, "Dark", 2017)].map((t) => ({ id: `titulos/${t.id}`, dados: tituloConferido(t), mudou: agora })) });
  await relogio(1, dela);
  await relogio(2, dela);
  assert.deepEqual(await daLista(ela), { "filme-438631": naPagina(2002), "serie-70523": naPagina(1002004, "series-programa-de-tv/dark") });
  assert.deepEqual([procurados, Object.keys(await daLista())], [["Duna", "Dark"], ["filme-438631"]]);
  const doDark = { link: naPagina(1002004, "series-programa-de-tv/dark"), pede: null };
  assert.deepEqual((await ela("GET", "claro/tv/70523?nome=Dark&ano=2017")).dados, doDark);
  assert.deepEqual((await noClaro("tv/70523", { nome: "Dark", ano: 2017 })).dados, doDark);
  assert.equal(procurados.length, 2);
});
