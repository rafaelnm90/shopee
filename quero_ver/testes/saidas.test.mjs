/** O que vai sair dos streamings: por quais títulos da lista o servidor pergunta e quando, o que fica guardado e o aviso no celular. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { tituloConferido } from "../publico/js/titulo.js";
import { montar } from "../servidor/index.js";
import { aparelhoDeMentira } from "./avisos_de_mentira.mjs";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { CHAVE_DOS_LINKS, haDias } from "./tmdb_de_mentira.mjs";

const APP = "https://app.exemplo.invalid";
const UM_DIA = 24 * 60 * 60 * 1000;
const [HBO, NETFLIX, PRIME, CLARO] = [{ s: "hbomax", nome: "HBO Max" }, { s: "netflix", nome: "Netflix" }, { s: "prime", nome: "Prime Video" }, { s: "claro", nome: "Claro tv+" }];

const servidor = montar({});
let ambiente;
let dono;
let celular;
/** Os avisos que chegaram ao celular, e os números que o serviço de avisos responde no lugar do certo, um por aviso. */
let chegaram;
let recusas;
/** Os títulos perguntados à API dos links, e o que ela diz de cada um: {"movie/1": [[serviço, quando sai, sons]]}, ou o número do erro. */
let perguntados;
let diz;

beforeEach(async (t) => {
  ambiente = { BANCO: bancoDeMentira(), LINKS: "https://links.exemplo.invalid", FOLGA: 0 };
  celular = aparelhoDeMentira("https://empurra.exemplo.invalid/um");
  [chegaram, recusas, perguntados, diz] = [[], [], [], {}];
  t.mock.method(console, "error", () => {});
  t.mock.method(globalThis, "fetch", async (endereco, { body } = {}) => {
    const url = new URL(endereco);
    if (url.hostname !== "links.exemplo.invalid") {
      const recusa = recusas.shift();
      if (!recusa) chegaram.push(celular.abrir(Buffer.from(body)));
      return new Response(null, { status: recusa || 201 });
    }
    const titulo = decodeURIComponent(url.pathname.split("/shows/")[1]);
    perguntados.push(titulo);
    if (typeof diz[titulo] === "number") return new Response("{}", { status: diz[titulo] });
    const br = (diz[titulo] || []).map(([id, sai, sons]) => ({ service: { id }, type: "subscription", link: "https://play.hbomax.com/movie/88888888-2222-3333-4444-555555555555", ...(sai && { expiresOn: sai / 1000 }), ...sons }));
    return new Response(JSON.stringify({ streamingOptions: { br } }), { status: 200 });
  });
  dono = await entrar(ambiente);
  await dono("PUT", "links/chave", { chave: CHAVE_DOS_LINKS });
  perguntados = [];
  await dono("GET", "avisos");
  await dono("PUT", "avisos/celular", { inscricao: celular.inscricao, quer: true });
  await assina("hbomax", "netflix", "claro");
});

/** Alguém que criou a senha num app: o jeito de pedir ao servidor dele. */
async function entrar(app) {
  const pedir = async (metodo, caminho, corpo, cookie = "") => {
    const resposta = await servidor.fetch(new Request(`${APP}/api/${caminho}`, { method: metodo, headers: { "content-type": "application/json", cookie }, body: corpo && JSON.stringify(corpo) }), app);
    return { cookie: resposta.headers.get("set-cookie")?.split(";")[0], dados: await resposta.json() };
  };
  const { cookie } = await pedir("POST", "comecar", { senha: "pipoca doce" });
  return async (metodo, caminho, corpo) => (await pedir(metodo, caminho, corpo, cookie)).dados;
}

/** Uma hora de Brasília, num dia contado a partir de dois meses daqui: um mês antes dele, o servidor já guardava o som. */
const DAQUI_A = 60;
const as = (hora, dia = 0) => Date.parse(`${haDias(-DAQUI_A - dia)}T${hora}:00-03:00`);
/** O último instante de um dia, que é como os streamings dizem até quando o título fica. */
const fimDo = (dia) => as("23:59", dia);
const noCalendario = (dia) => haDias(-DAQUI_A - dia).split("-").slice(1).reverse().join("/");

const trocar = (mudou, itens, quem = dono) => quem("POST", "trocar", { desde: 0, mudancas: itens.map((i) => ({ ...i, mudou })) });
const assina = (...meus) => trocar(1, [{ id: "ajustes/geral", dados: { meus } }]);
const guardar = (titulos, quem) => trocar(1, titulos.map((t) => ({ id: `titulos/${t.id}`, dados: tituloConferido(t) })), quem);
const daLista = async (id, quem) => (await trocar(1, [], quem)).itens.find((i) => i.id === `titulos/${id}`);
const oQueTem = async (tmdb, quem) => (await daLista(`filme-${tmdb}`, quem)).dados.porStreaming;

/** Um filme que a conferência da lista já olhou: aqui, só interessa o que a API dos links diz dele. */
const filme = (tmdb, titulo, resto) => ({ id: `filme-${tmdb}`, tmdb, tipo: "filme", titulo, estado: "quero", adicionado: 1, completo: true, ondeEm: as("23:00", 400), onde: { assinatura: [HBO] }, ...resto });
const serie = (tmdb, titulo, resto) => filme(tmdb, titulo, { id: `serie-${tmdb}`, tipo: "serie", porTemporada: [3], ...resto });
/** O que já está guardado de um título, desde um dia. */
const deAntes = (titulo, dia, ...opcoes) => ambiente.BANCO.prepare("INSERT INTO links (titulo, opcoes, em) VALUES (?1, ?2, ?3)")
  .bind(titulo, JSON.stringify(opcoes.map(([servico, ate, som]) => ({ servico, link: "https://exemplo.invalid/", tipo: "subscription", ate, som }))), as("12:00", dia)).run();

async function bater(vezes, hora, dia = 0, app = ambiente) {
  for (let i = 0; i < vezes; i++) await servidor.scheduled({ scheduledTime: as(hora, dia) + i * 60_000 }, app);
}
const queixas = () => console.error.mock.calls.map(({ arguments: [queixa] }) => queixa).filter((queixa) => /saída/.test(queixa));

/* Decisão do Rafael: README.md, 02/01/2027, as 12 melhorias (a segunda). */
test("do meio-dia em diante, um por batida, só o que ela ainda quer ver e está no que ela assina, e cada um uma vez só", async () => {
  diz = { "movie/1": [["hbo", fimDo(50), { audios: [{ language: "eng" }, { language: "por", region: "BRA" }] }]], "tv/2": [["netflix", null, { audios: [{ language: "eng" }], subtitles: [{ locale: { language: "por" } }] }]] };
  await guardar([
    filme(1, "Duna"),
    serie(2, "Dark", { onde: { assinatura: [NETFLIX] } }),
    filme(3, "Matrix", { estado: "visto" }),
    filme(4, "1917", { onde: { assinatura: [PRIME] } }),
    filme(5, "Interestelar", { onde: { assinatura: [CLARO] } }),
    filme(6, "A Origem", { onde: { aluguel: [HBO] } }),
    filme(7, "Da Pluto", { onde: {}, deGraca: [HBO] }),
    filme(8, "Do canal", { onde: {}, naAssinatura: [NETFLIX] }),
    filme(undefined, "Do caderno", { id: "manual-do-caderno" }),
  ]);
  await bater(1, "03:00");
  await bater(2, "11:58");
  assert.deepEqual(perguntados, [], "de manhã, as batidas são da conferência da lista");
  await bater(1, "12:00");
  assert.equal(perguntados.length, 1);
  await bater(9, "12:01");
  assert.deepEqual(perguntados.toSorted(), ["movie/1", "movie/7", "movie/8", "tv/2"]);
  assert.deepEqual(await oQueTem(1), { hbomax: { ate: fimDo(50), som: "dublado" } });
  assert.deepEqual((await daLista("serie-2")).dados.porStreaming, { netflix: { som: "legendado" } });
  assert.equal(await oQueTem(7), undefined, "a API não conhece este");

  const { mudou } = await daLista("filme-1");
  await bater(3, "15:00", 1);
  await bater(3, "01:00", 2);
  assert.equal(perguntados.length, 4, "no dia seguinte, ninguém pergunta outra vez");
  assert.equal((await daLista("filme-1")).mudou, mudou, "nem a lista muda à toa");
  assert.deepEqual(queixas(), []);
});

test("o que já se guardou ao abrir o título no streaming vai para a lista sem outra pergunta, e a data que mudou também", async () => {
  await guardar([filme(1, "Duna"), filme(2, "Matrix", { porStreaming: { hbomax: { ate: fimDo(20), som: "dublado" } } })]);
  await deAntes("movie/1", -1, ["hbo", fimDo(40), "legendado"]);
  await deAntes("movie/2", -1, ["hbo", undefined, "dublado"]);
  await bater(3, "12:00");
  assert.deepEqual(perguntados, []);
  assert.deepEqual(await oQueTem(1), { hbomax: { ate: fimDo(40), som: "legendado" } });
  assert.deepEqual(await oQueTem(2), { hbomax: { som: "dublado" } }, "a HBO Max renovou, e a data sai");
});

test("a resposta vale um mês; a do que sai logo, uma semana; e a de antes de se guardar o som, nada", async () => {
  await guardar([filme(1, "Duna"), filme(2, "Matrix"), filme(3, "1917"), filme(4, "Barbie"), filme(5, "Interestelar"), filme(6, "A Origem")]);
  await deAntes("movie/1", -31, ["hbo", fimDo(50), "dublado"]);
  await deAntes("movie/2", -29, ["hbo", fimDo(50), "dublado"]);
  await deAntes("movie/3", -8, ["hbo", fimDo(20), "dublado"]);
  await deAntes("movie/4", -6, ["hbo", fimDo(20), "dublado"]);
  await deAntes("movie/5", -8, ["netflix", fimDo(20), "dublado"], ["prime", fimDo(20), "dublado"]);
  await deAntes("movie/6", -400, ["hbo", undefined, "dublado"]);
  await assina("hbomax");
  // Seis batidas para o que já se sabe, e as outras para o que falta.
  await bater(12, "12:01");
  assert.deepEqual(perguntados.toSorted(), ["movie/1", "movie/3", "movie/6"], "a de seis dias ainda vale, e a Netflix e o Prime ela não assina");
});

test("com a cota do mês quase no fim, só o que vai sair logo é confirmado", async () => {
  await guardar([filme(1, "Duna"), filme(2, "Matrix", { porStreaming: { hbomax: { ate: fimDo(9) } } })]);
  await deAntes("movie/2", -8, ["hbo", fimDo(9)]);
  const feitas = (quantas, dia) => ambiente.BANCO.prepare("INSERT INTO perguntas (dia, quantas) VALUES (?1, ?2) ON CONFLICT (dia) DO UPDATE SET quantas = ?2")
    .bind(new Date(as("12:00", dia)).toISOString().slice(0, 10), quantas).run();
  await feitas(800, -3);
  await bater(3, "12:01");
  assert.deepEqual(perguntados, ["movie/2"]);
  await feitas(700, -3);
  await bater(3, "12:31");
  assert.deepEqual(perguntados, ["movie/2", "movie/1"]);
});

test("com a API parada, ele espera um quarto de hora, e o que ela não responde não segura os outros", async () => {
  await guardar([filme(1, "Duna"), filme(2, "Matrix")]);
  diz = { "movie/1": 500, "movie/2": [["hbo", fimDo(50)]] };
  for (let i = 0; i < 40 && !(await oQueTem(2)); i++) await bater(1, `${String(12 + Math.floor(i / 4)).padStart(2, "0")}:${String((i % 4) * 15).padStart(2, "0")}`);
  assert.deepEqual(await oQueTem(2), { hbomax: { ate: fimDo(50) } });
  const antes = perguntados.length;
  await bater(14, "23:30");
  assert.equal(perguntados.length - antes, 1, "em catorze minutos, ele só tenta uma vez");
  assert.deepEqual(queixas(), [], "e a API parada não é defeito daqui");
});

test("o aviso do que vai sair vem uma vez com dias de sobra e outra no último, depois das dez, e num só", async () => {
  const sai = (dia, resto) => ({ porStreaming: { hbomax: { ate: fimDo(dia) } }, ...resto });
  await guardar([
    filme(1, "Duna", sai(7, { fundo: "/duna.jpg" })),
    filme(2, "Matrix", sai(8)),
    filme(3, "1917", sai(8)),
    filme(4, "Visto", sai(7, { estado: "visto" })),
    filme(5, "Interestelar", { ...sai(7), onde: { assinatura: [HBO, NETFLIX] } }),
  ]);
  for (const n of [1, 2, 3, 4, 5]) await deAntes(n === 5 ? "movie/5" : `movie/${n}`, -1, ["hbo", fimDo({ 1: 7, 2: 8, 3: 8, 4: 7, 5: 7 }[n])]);
  await bater(1, "09:59");
  assert.deepEqual(chegaram, []);
  await bater(5, "10:00");
  assert.deepEqual(chegaram, [{
    titulo: "Sai da HBO Max em 7 dias: Duna",
    body: `Dá para ver lá até ${noCalendario(7)}. Toque para abrir.`,
    image: "https://image.tmdb.org/t/p/w780/duna.jpg",
    tag: "sai-filme-1",
    renotify: true,
    data: { id: "filme-1" },
  }], "o Interestelar continua na Netflix, e o de oito dias espera amanhã");

  await bater(3, "10:00", 1);
  assert.deepEqual(chegaram.slice(1), [{ titulo: "2 títulos da sua lista vão sair", body: `HBO Max, até ${noCalendario(8)}: Matrix e 1917.`, tag: "vao-sair", renotify: true, data: {} }]);
  for (const dia of [2, 3, 4, 5, 6]) await bater(1, "10:00", dia);
  assert.equal(chegaram.length, 2, "no meio do caminho, nada");
  await bater(2, "10:00", 7);
  assert.deepEqual([chegaram.length, chegaram[2].titulo, chegaram[2].body], [3, "Último dia na HBO Max: Duna", "Dá para ver lá até hoje, às 23h59. Toque para abrir."]);
  await bater(2, "10:00", 8);
  assert.deepEqual([chegaram.length, chegaram[3].titulo, chegaram[3].body], [4, "2 títulos da sua lista vão sair", "HBO Max, até hoje: Matrix e 1917."]);
});

test("da série, o aviso vem um mês antes; a data nova de quem renovou por pouco é outra saída; e a véspera é amanhã", async () => {
  const dark = (dia) => serie(2, "Dark", { onde: { assinatura: [NETFLIX] }, porStreaming: { netflix: { ate: fimDo(dia) } } });
  await guardar([dark(30)]);
  await bater(1, "10:00", -1);
  assert.deepEqual(chegaram, []);
  await bater(1, "10:00", 0);
  assert.deepEqual(chegaram.map(({ titulo }) => titulo), ["Sai da Netflix em 30 dias: Dark"]);
  await trocar(as("20:00"), [{ id: "titulos/serie-2", dados: tituloConferido(dark(35)) }]);
  await bater(1, "10:00", 4);
  assert.equal(chegaram.length, 1);
  await bater(1, "10:00", 5);
  assert.deepEqual(chegaram.slice(1).map(({ titulo }) => titulo), ["Sai da Netflix em 30 dias: Dark"]);
  await trocar(as("20:00", 5), [{ id: "titulos/serie-2", dados: tituloConferido(dark(7)) }]);
  await bater(1, "10:00", 6);
  assert.deepEqual([chegaram[2].titulo, chegaram[2].body], ["Sai da Netflix amanhã: Dark", "Dá para ver lá até amanhã. Toque para abrir."]);
});

test("o aviso com muitos nomes diz três de cada streaming, o que sai primeiro na frente, e o que não chegou ao celular vai na próxima batida", async () => {
  const sai = (tmdb, titulo, dia, lugar = HBO) => filme(tmdb, titulo, { onde: { assinatura: [lugar] }, porStreaming: { [lugar.s]: { ate: fimDo(dia) } } });
  await guardar([sai(1, "Duna", 5), sai(2, "Matrix", 5), sai(3, "1917", 5), sai(4, "Barbie", 5), sai(5, "Interestelar", 5), sai(6, "A Origem", 1, NETFLIX)]);
  recusas = [500];
  await bater(1, "10:00");
  assert.deepEqual(chegaram, []);
  await bater(2, "10:01");
  assert.deepEqual(chegaram.map(({ titulo, body }) => [titulo, body]), [["6 títulos da sua lista vão sair", `Netflix, até amanhã: A Origem. HBO Max, até ${noCalendario(5)}: Duna, Matrix, 1917 e mais 2.`]]);
});

test("no app de quem foi convidado, a pergunta e a resposta são as de todos, e a data entra na lista dele", async () => {
  await guardar([filme(1, "Duna")]);
  diz = { "movie/1": [["hbo", fimDo(50)]], "movie/2": [["hbo", fimDo(40)]] };
  await bater(2, "12:00");
  const dela = { BANCO: bancoDeMentira(), COMUM: ambiente.BANCO, LINKS: ambiente.LINKS, FOLGA: 0 };
  const ela = await entrar(dela);
  await trocar(1, [{ id: "ajustes/geral", dados: { meus: ["hbomax"] } }], ela);
  await guardar([filme(1, "Duna"), filme(2, "Matrix")], ela);
  await bater(4, "13:00", 0, dela);
  assert.deepEqual(perguntados, ["movie/1", "movie/2"], "o primeiro já estava respondido");
  assert.deepEqual([await oQueTem(1, ela), await oQueTem(2, ela)], [{ hbomax: { ate: fimDo(50) } }, { hbomax: { ate: fimDo(40) } }]);
});
