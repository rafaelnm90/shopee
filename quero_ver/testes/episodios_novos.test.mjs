/** Os episódios novos que o servidor confere sozinho, com o app fechado: o que muda na lista, quem é avisado e quando. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { andamento, sigla } from "../publico/js/episodios.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { montar } from "../servidor/index.js";
import { aparelhoDeMentira } from "./avisos_de_mentira.mjs";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { haDias, responderTmdb } from "./tmdb_de_mentira.mjs";

const APP = "https://app.exemplo.invalid";
const SENHA = "pipoca doce";
const HBO = { s: "hbomax", nome: "HBO Max" };
const PRIME = { s: "prime", nome: "Prime Video" };

const servidor = montar({}, { corpo: Buffer.from("o aplicativo"), versao: 3 });
let ambiente;
let dono;
let celulares;
/** Os avisos que chegaram, cada um com o celular. */
let chegaram;
/** Os números das séries perguntadas ao TMDB, na ordem. */
let perguntadas;
/** O que o TMDB diz de cada série, no lugar do de sempre. */
let mudar;
/** Os números que o TMDB e o serviço de avisos respondem no lugar da resposta certa, um por pedido. */
let recusas;

beforeEach(async (t) => {
  ambiente = { BANCO: bancoDeMentira(), TMDB: "https://tmdb.exemplo.invalid/tmdb" };
  celulares = ["um", "dois"].map((nome) => aparelhoDeMentira(`https://empurra.exemplo.invalid/${nome}`));
  [chegaram, perguntadas, mudar, recusas] = [[], [], {}, { tmdb: [], avisos: [] }];
  t.mock.method(console, "error", () => {});
  t.mock.method(globalThis, "fetch", async (endereco, { body } = {}) => {
    const url = new URL(endereco);
    const doTmdb = url.hostname === "tmdb.exemplo.invalid";
    const recusa = recusas[doTmdb ? "tmdb" : "avisos"].shift();
    if (doTmdb) perguntadas.push(...(url.pathname.match(/^\/tmdb\/tv\/(\w+)$/)?.slice(1).map(Number) || []));
    if (recusa) return new Response("{}", { status: recusa });
    if (doTmdb) {
      const [status, dados] = responderTmdb(url, { mudar });
      return new Response(JSON.stringify(dados), { status });
    }
    const celular = celulares.find((c) => c.inscricao.endpoint === String(endereco));
    chegaram.push({ em: url.pathname.slice(1), ...celular.abrir(Buffer.from(body)) });
    return new Response(null, { status: 201 });
  });
  const cookie = (await pedir("POST", "comecar", { senha: SENHA })).cookie;
  dono = (metodo, caminho, corpo) => pedir(metodo, caminho, corpo, { cookie });
  await dono("PUT", "chave", { chave: "chave-de-mentira-para-o-teste" });
  // É na primeira inscrição que a chave dos avisos nasce.
  await dono("GET", "avisos");
  for (const celular of celulares) assert.equal((await lembrar(celular)).status, 200);
});

async function pedir(metodo, caminho, corpo, cabecalhos = {}) {
  const resposta = await servidor.fetch(new Request(`${APP}/api/${caminho}`, { method: metodo, headers: { "content-type": "application/json", ...cabecalhos }, body: corpo && JSON.stringify(corpo) }), ambiente);
  return { status: resposta.status, cookie: resposta.headers.get("set-cookie")?.split(";")[0], dados: await resposta.json() };
}

const lembrar = ({ inscricao }, quer = true) => dono("PUT", "avisos/celular", { inscricao, quer });
/** A hora de Brasília, daqui a tantos dias. */
const horas = (hora, dias = 0) => Date.parse(`${haDias(-dias)}T${hora}:00-03:00`);
const relogio = (hora, dias) => servidor.scheduled({ scheduledTime: horas(hora, dias) }, ambiente);
const osDe = (celular) => chegaram.filter((a) => a.em === celular).map(({ titulo, body }) => [titulo, body]);

/** A conferência da lista, que bate no mesmo relógio (conferencia.test.mjs), não tem o que fazer com o título conferido depois de hoje. */
const JA_CONFERIDO = { ondeEm: Date.parse("2100-01-01") };
/** Guarda títulos na lista como o app guarda. */
const guardar = (mudou, ...titulos) => dono("POST", "trocar", { desde: 0, mudancas: titulos.map((t) => ({ id: `titulos/${t.id}`, dados: tituloConferido({ ...t, ...JA_CONFERIDO }), mudou })) });
async function daLista(id) {
  const { itens } = (await dono("POST", "trocar", { desde: 0, mudancas: [] })).dados;
  return itens.find((i) => i.id === `titulos/${id}`);
}

/** Uma série da lista em que a pessoa viu os dois episódios que saíram. */
const serie = (tmdb, titulo, resto = {}) => ({ id: `serie-${tmdb}`, tmdb, tipo: "serie", titulo, porTemporada: [[1, 2]], vistos: { 1: "1-2" }, onde: { assinatura: [HBO] }, completo: true, estado: "quero", adicionado: 1, ...resto });
/** O que o TMDB diz de uma série de oito episódios: o número do último que saiu e o dia do próximo. */
const noAr = (ultimo, proximo) => ({ noAr: { porTemporada: [8], ultimo: [1, ultimo], proximo } });
const SEMANAL = serie(900008, "Toda Sexta", { fundo: "/fundo1.jpg", onde: { assinatura: [PRIME] }, proximoEm: haDias(0) });
/** A da HBO, que só solta à noite o episódio da semana. */
const DA_NOITE = serie(900003, "Harry Potter", { proximoEm: haDias(0) });

test("às dez da manhã do dia, o episódio novo entra na lista e cada celular recebe um aviso só", async () => {
  await guardar(1, SEMANAL);
  mudar[900008] = noAr(2, haDias(0));
  await relogio("00:01");
  await relogio("09:59");
  assert.deepEqual([perguntadas, chegaram], [[], []]);
  await relogio("10:00");
  assert.deepEqual(chegaram.map((a) => a.em).sort(), ["dois", "um"]);
  const { em, ...aviso } = chegaram[0];
  assert.deepEqual(aviso, {
    titulo: "Hoje tem episódio novo de Toda Sexta",
    body: "T1 E3, no Prime Video. Toque para abrir.",
    image: "https://image.tmdb.org/t/p/w780/fundo1.jpg",
    tag: "serie-900008",
    renotify: true,
    data: { id: "serie-900008" },
  });
  const { dados } = await daLista("serie-900008");
  assert.deepEqual([dados.estado, dados.porTemporada, dados.vistos, andamento(dados).proximo], ["quero", [[1, 3]], { 1: "1-2" }, { temporada: 1, episodio: 3 }]);
  for (const hora of ["10:01", "10:02", "23:59"]) await relogio(hora);
  assert.deepEqual(perguntadas, [900008], "uma vez por dia");
  await relogio("10:00", 1);
  assert.deepEqual([perguntadas.length, chegaram.length], [2, 2], "o episódio de ontem não é novidade hoje");
});

test("o da semana da HBO só conta às dez da noite, e o aviso vai nessa hora", async () => {
  await guardar(1, DA_NOITE, SEMANAL);
  mudar[900003] = noAr(2, haDias(0));
  mudar[900008] = noAr(2, null);
  for (const hora of ["10:00", "10:01", "10:02", "21:59"]) await relogio(hora);
  const { dados } = await daLista("serie-900003");
  assert.deepEqual([perguntadas, chegaram, dados.porTemporada, dados.proximoEm], [[900003, 900008], [], [[1, 2]], haDias(0)]);
  // Sem o serviço de avisos, ela tenta de novo por uma hora, como de manhã.
  recusas.avisos = [503, 503];
  for (const hora of ["22:00", "22:01", "22:02", "23:59"]) await relogio(hora);
  assert.deepEqual(osDe("um"), [["Hoje tem episódio novo de Harry Potter", "T1 E3, na HBO Max. Toque para abrir."]]);
  assert.deepEqual((await daLista("serie-900003")).dados.porTemporada, [[1, 3]]);
  assert.deepEqual(perguntadas, [900003, 900008, 900003, 900003]);
  // A que mudou de dia sai da fila da noite e espera o dia novo.
  mudar[900003] = noAr(3, haDias(-7));
  for (const hora of ["10:00", "10:01", "22:00", "22:01"]) await relogio(hora, 1);
  assert.deepEqual([perguntadas.length, chegaram.length], [6, 2]);
});

test("quem vê pela TV e não abre o app é avisado também na semana seguinte", async () => {
  await guardar(1, SEMANAL);
  mudar[900008] = noAr(2, haDias(0));
  await relogio("10:00");
  const { dados, mudou } = await daLista("serie-900008");
  await guardar(mudou + 1, { ...dados, vistos: { 1: "1-3" } });
  mudar[900008] = noAr(3, haDias(-7));
  for (let dias = 1; dias <= 7; dias++) await relogio("10:00", dias);
  assert.deepEqual(osDe("um").map(([, body]) => body), ["T1 E3, no Prime Video. Toque para abrir.", "T1 E4, no Prime Video. Toque para abrir."]);
  assert.equal((await daLista("serie-900008")).dados.proximoEm, undefined, "ainda sem data para o seguinte");
});

test("com o app fechado, o ajudante reconhece na TV o episódio que saiu hoje, também o da série que ela vê com atraso", async () => {
  await guardar(1, DA_NOITE, serie(111110, "Atrasada", { vistos: { 1: "1" } }));
  mudar[900003] = noAr(2, haDias(0));
  mudar[111110] = noAr(3, null);
  const { convite } = (await dono("POST", "ajudante/convite")).dados;
  const { passe } = (await pedir("POST", "ajudante/ligar", { convite, nome: "Celular" })).dados;
  const olhar = async (titulo) =>
    (await pedir("POST", "ajudante/olhou", { versao: 3, sessao: null, tv: "TV da sala", tipo: "google", olhadas: [{ em: Date.now(), ligada: true, app: "com.wbd.stream", tocando: true, titulo }] }, { authorization: `Bearer ${passe}` })).dados.fixo?.titulo;
  assert.equal(await olhar("Harry Potter"), undefined, "sem saber do episódio novo, não há o que contar");
  for (const hora of ["10:00", "10:01", "22:00"]) await relogio(hora);
  assert.equal(await olhar("Harry Potter"), "Harry Potter T1 E3 na TV");
  assert.deepEqual((await daLista("serie-111110")).dados.porTemporada, [[1, 3]]);
  assert.deepEqual(osDe("um").map(([titulo]) => titulo), ["Hoje tem episódio novo de Harry Potter"], "da que tem o que ver, ele não avisa");
});

test("o aviso diz a estreia, quantos saíram, se foi hoje e o streaming, que só promete quando o episódio chega nele no mesmo dia", async () => {
  const semNada = { porTemporada: undefined, vistos: undefined };
  const casos = [
    [serie(900006, "Nova", semNada), { noAr: { porTemporada: [8], ultimo: [1, 2], proximo: haDias(-7), atrasada: true } }, ["Hoje estreia Nova", "T1 E1 e T1 E2, na HBO Max. Toque para abrir."]],
    [serie(900004, "Nova do Mês", { ...semNada, onde: undefined }), noAr(8, null), ["Estreou Nova do Mês", "Do T1 E1 ao T1 E8. Toque para abrir."]],
    [serie(900008, "De Ontem", { onde: { assinatura: [HBO, PRIME] } }), noAr(3, haDias(-6)), ["Saiu episódio novo de De Ontem", "T1 E3, no Prime Video. Toque para abrir."]],
    // A pessoa assina o Prime Video, mas quem tem o episódio no dia é o streaming da emissora.
    [serie(100088, "Inteira", { onde: { assinatura: [PRIME, HBO] } }), { noAr: { porTemporada: [2, 6], ultimo: [2, 6], proximo: null } }, ["Saíram 6 episódios novos de Inteira", "Do T2 E1 ao T2 E6, na HBO Max. Toque para abrir."]],
    [serie(1396, "Da TV dos Estados Unidos", { onde: { assinatura: [HBO, PRIME] } }), noAr(3, haDias(-6)), ["Saiu episódio novo de Da TV dos Estados Unidos", "T1 E3, lá fora. No Prime Video pode demorar a chegar."]],
    [serie(136315, "Do Hulu", { onde: { assinatura: [HBO, { s: "disney", nome: "Disney+" }] } }), noAr(3, haDias(-6)), ["Saiu episódio novo de Do Hulu", "T1 E3, no Disney+. Toque para abrir."]],
    [serie(240411, "Anime", { onde: { assinatura: [HBO, { s: "crunchyroll", nome: "Crunchyroll" }] } }), noAr(3, haDias(-6)), ["Saiu episódio novo de Anime", "T1 E3, na Crunchyroll. Toque para abrir."]],
  ];
  await dono("POST", "trocar", { desde: 0, mudancas: [{ id: "ajustes/geral", dados: { meus: ["prime"] }, mudou: 1 }] });
  await guardar(1, ...casos.map(([t], i) => ({ ...t, proximoEm: haDias(9 - i) })));
  for (const [t, noTmdb] of casos) mudar[t.tmdb] = noTmdb;
  for (const [i, [, , aviso]] of casos.entries()) {
    await relogio(`10:0${i}`);
    assert.deepEqual(osDe("um")[i], aviso);
  }
});

test("uma série por minuto, as de data mais próxima na frente, e só as que ainda podem ter episódio", async () => {
  const [semData, longe, perto] = [
    serie(100088, "Sem Data", { porTemporada: [[1, 9], [2, 7]], vistos: { 1: "1-9", 2: "1-7" } }),
    serie(240411, "Longe", { porTemporada: [[1, 12], [2, 10]], segueContando: true, vistos: { 1: "1-12", 2: "1-10" }, proximoEm: "2099-01-07" }),
    serie(900003, "Perto", { proximoEm: haDias(-5) }),
  ];
  await guardar(1, semData, longe, perto,
    serie(76331, "Que acabou", { terminou: true }),
    serie(67070, "Já vista", { estado: "visto", vistos: undefined }),
    serie(70523, "Ainda sem a ficha", { completo: undefined, porTemporada: undefined, vistos: undefined }),
    serie(undefined, "Fora do TMDB", { id: "serie-fora-do-tmdb" }),
    { id: "filme-438631", tmdb: 438631, tipo: "filme", titulo: "Duna", completo: true, estado: "quero" });
  for (const hora of ["10:00", "10:01", "10:02", "10:03", "10:04"]) await relogio(hora);
  assert.deepEqual([perguntadas, chegaram], [[900003, 240411, 100088], []]);
  for (const t of [semData, longe, perto]) assert.equal((await daLista(t.id)).mudou, 1, "sem novidade, nada a mandar aos celulares");
});

test("a série que acabou sem mais episódios vai para Já vi, sem aviso nenhum", async () => {
  await guardar(1, serie(67070, "Fleabag", { porTemporada: [[1, 9], [2, 9]], vistos: { 1: "1-9", 2: "1-9" } }));
  await relogio("10:00");
  const { dados } = await daLista("serie-67070");
  assert.deepEqual([dados.estado, dados.vistoEm, chegaram.length], ["visto", horas("10:00"), 0]);
});

test("o que a pessoa faz na lista vale mais do que o que o servidor soube", async () => {
  // Num celular sem internet, ela viu o terceiro antes das dez; a mudança só chega depois.
  await guardar(1, SEMANAL);
  mudar[900008] = noAr(2, haDias(0));
  await relogio("10:00");
  await guardar(horas("09:00"), { ...SEMANAL, porTemporada: [[1, 3]], vistos: { 1: "1-3" } });
  assert.deepEqual((await daLista("serie-900008")).dados.vistos, { 1: "1-3" });

  // A outra saiu da lista enquanto esperava a vez, e a terceira, no meio da pergunta ao TMDB.
  await guardar(1, serie(111110, "Outra", { proximoEm: haDias(-1) }), serie(900004, "Terceira"));
  await relogio("10:00", 1);
  await dono("POST", "trocar", { desde: 0, mudancas: [{ id: "titulos/serie-111110", dados: null, mudou: 3 }] });
  const { fetch } = globalThis;
  globalThis.fetch = async (...pedido) => {
    if (new URL(pedido[0]).pathname.endsWith("/tv/900004")) await dono("POST", "trocar", { desde: 0, mudancas: [{ id: "titulos/serie-900004", dados: null, mudou: 2 }] });
    return fetch(...pedido);
  };
  for (const hora of ["10:01", "10:02", "10:03"]) await relogio(hora, 1);
  globalThis.fetch = fetch;
  assert.deepEqual([(await daLista("serie-111110")).dados, (await daLista("serie-900004")).dados], [null, null]);
  assert.equal(console.error.mock.callCount(), 0);
});

test("a que o TMDB não responde vai para o fim da fila e volta; a que ele não tem mais, só no dia seguinte", async () => {
  await guardar(1, SEMANAL, serie(999, "Sumida", { proximoEm: haDias(-1) }), serie(100088, "Outra", { porTemporada: [[1, 9], [2, 7]], vistos: { 1: "1-9", 2: "1-7" } }));
  mudar[900008] = noAr(2, haDias(0));
  // A ficha vem, a temporada não.
  recusas.tmdb = [0, 500];
  for (const hora of ["10:00", "10:01", "10:02", "10:03", "10:04"]) await relogio(hora);
  assert.deepEqual(perguntadas, [900008, 999, 100088, 900008]);
  assert.deepEqual(osDe("um"), [["Hoje tem episódio novo de Toda Sexta", "T1 E3, no Prime Video. Toque para abrir."]]);
});

test("a batida cortada no meio não segura as outras séries", async () => {
  await guardar(1, SEMANAL, serie(100088, "Outra", { porTemporada: [[1, 9], [2, 7]], vistos: { 1: "1-9", 2: "1-7" } }));
  const { fetch } = globalThis;
  let cortada;
  globalThis.fetch = () => new Promise(() => cortada());
  await Promise.race([relogio("10:00"), new Promise((pronto) => (cortada = pronto))]);
  globalThis.fetch = fetch;
  await relogio("10:01");
  await relogio("10:02");
  assert.deepEqual(perguntadas, [100088, 900008]);
});

test("com o serviço de avisos fora do ar, tenta por uma hora; depois, a lista não espera mais por ele", async () => {
  await guardar(1, SEMANAL);
  mudar[900008] = noAr(2, haDias(0));
  recusas.avisos = [503, 429];
  await relogio("10:00");
  assert.deepEqual([chegaram.length, (await daLista("serie-900008")).dados.porTemporada], [0, [[1, 2]]]);
  await relogio("10:01");
  assert.deepEqual(chegaram.map((a) => a.em).sort(), ["dois", "um"]);

  await guardar(horas("12:00"), SEMANAL);
  recusas.avisos = [503, 503, 503, 503];
  await relogio("10:59", 1);
  assert.deepEqual((await daLista("serie-900008")).dados.porTemporada, [[1, 2]]);
  await relogio("11:00", 1);
  assert.deepEqual([chegaram.length, (await daLista("serie-900008")).dados.porTemporada], [2, [[1, 3]]]);
  // Com um dos dois celulares fora, o outro recebe, e não duas vezes.
  await guardar(horas("12:00", 1), SEMANAL);
  recusas.avisos = [503];
  await relogio("10:00", 2);
  await relogio("10:01", 2);
  assert.equal(chegaram.length, 3);
});

test("quem desliga os avisos não recebe mais; a inscrição desfeita sai na hora, e a senha nova tira todas", async () => {
  const [um, dois] = celulares;
  mudar[900008] = noAr(2, haDias(0));
  let dia = 0;
  /** Os celulares avisados num dia em que sai episódio. */
  const avisados = async () => {
    chegaram = [];
    await guardar(horas("12:00", dia), SEMANAL);
    await relogio("10:00", ++dia);
    return chegaram.map((a) => a.em).sort();
  };
  await lembrar(um, false);
  assert.deepEqual(await avisados(), ["dois"]);
  await lembrar(um);
  await lembrar(um);
  assert.deepEqual(await avisados(), ["dois", "um"]);
  recusas.avisos = [410, 410];
  assert.deepEqual(await avisados(), []);
  assert.deepEqual((await daLista("serie-900008")).dados.porTemporada, [[1, 3]], "sem celular nenhum, a lista segue certa");
  assert.deepEqual(await avisados(), []);
  await lembrar(dois);
  assert.deepEqual(await avisados(), ["dois"]);
  await dono("POST", "senha", { atual: SENHA, nova: "outra senha" });
  assert.equal((await lembrar(um)).status, 401);
  chegaram = [];
  await ambiente.BANCO.prepare("UPDATE itens SET dados = ?1 WHERE id = 'titulos/serie-900008'").bind(JSON.stringify(tituloConferido(SEMANAL))).run();
  await relogio("10:00", ++dia);
  assert.deepEqual(chegaram, []);
});

test("o pedido torto é recusado, e a sigla é a que a série usa", async () => {
  for (const torto of [{}, { quer: true }, { inscricao: { endpoint: "nada", keys: celulares[0].inscricao.keys }, quer: true }]) assert.equal((await dono("PUT", "avisos/celular", torto)).status, 400);
  // O anime segue contando de uma temporada para a outra: o 11º da segunda é o T2 E23.
  await guardar(1, serie(240411, "Dan Da Dan", { porTemporada: [[1, 12], [2, 10]], segueContando: true, vistos: { 1: "1-12", 2: "1-10" } }));
  mudar[240411] = { noAr: { porTemporada: [12, 12], ultimo: [2, 22], proximo: haDias(0) } };
  await relogio("10:00");
  assert.equal(chegaram[0].body, "T2 E23, lá fora. Na HBO Max pode demorar a chegar.");
  const { dados } = await daLista("serie-240411");
  assert.equal(sigla(dados, andamento(dados).proximo), "T2 E23");
});
