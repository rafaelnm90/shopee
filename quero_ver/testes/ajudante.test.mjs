/** O ajudante que olha a TV, pelo lado do servidor: o que ele soma, o que marca sozinho e quando deixa a pergunta para o celular. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { andamento } from "../publico/js/episodios.js";
import { montar } from "../servidor/index.js";
import { aparelhoDeMentira } from "./avisos_de_mentira.mjs";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { SENHA } from "./celular.mjs";

const UM_MINUTO = 60_000;
const APP = "https://app.exemplo.invalid";
/** Oito da noite de Brasília. */
const OITO = Date.parse("2026-12-25T20:00:00-03:00");

const HBO = { s: "hbomax", nome: "HBO Max" };
const NETFLIX = { s: "netflix", nome: "Netflix" };
const DUNA = { id: "filme-438631", tmdb: 438631, tipo: "filme", titulo: "Duna", original: "Dune", ano: 2021, duracao: 155, estado: "quero", adicionado: 1, onde: { assinatura: [HBO] } };
const DARK = { id: "serie-70523", tmdb: 70523, tipo: "serie", titulo: "Dark", ano: 2017, duracao: 50, terminou: true, porTemporada: [[1, 2], [2, 1]], estado: "quero", adicionado: 1, onde: { assinatura: [NETFLIX] } };

/** O que a Google TV conta: o aplicativo aberto, pelo código. */
const NA_HBO = { ligada: true, app: "com.wbd.stream" };
const NA_NETFLIX = { ligada: true, app: "com.netflix.ninja" };
const NO_INICIO = { ligada: true, app: "com.google.android.apps.tv.launcherx" };

const servidor = montar({}, { corpo: Buffer.from("o aplicativo"), versao: 3 });
let ambiente;
let dono;
let passeDoDono;
let ajudante;
let relogio;
/** O que chegou ao serviço de avisos do celular. */
let perguntas;
const celular = aparelhoDeMentira("https://empurra.exemplo.invalid/um");

beforeEach(async (t) => {
  ambiente = { BANCO: bancoDeMentira() };
  perguntas = [];
  t.mock.timers.enable({ apis: ["Date"], now: OITO });
  relogio = (minutos) => t.mock.timers.setTime(OITO + minutos * UM_MINUTO);
  t.mock.method(globalThis, "fetch", async (_, { body }) => {
    perguntas.push(celular.abrir(Buffer.from(body)).titulo);
    return new Response(null, { status: 201 });
  });
  passeDoDono = (await pedir("POST", "comecar", { senha: SENHA })).resposta.headers.get("set-cookie").split(";")[0];
  dono = async (metodo, caminho, corpo) => (await pedir(metodo, caminho, corpo, { cookie: passeDoDono })).dados;
  ajudante = await ligado("Celular da Ana");
});

async function pedir(metodo, caminho, corpo, cabecalhos = {}) {
  const resposta = await servidor.fetch(new Request(`${APP}/api/${caminho}`, { method: metodo, headers: { "content-type": "application/json", ...cabecalhos }, body: corpo && JSON.stringify(corpo) }), ambiente);
  return { resposta, status: resposta.status, dados: await resposta.json() };
}

/** Um ajudante com o próprio passe, ligado pelo convite que o app dá. */
async function ligado(nome, minuto = 0) {
  relogio(minuto);
  const { convite, em } = await dono("POST", "ajudante/convite");
  assert.equal(em, OITO + minuto * UM_MINUTO, "a hora do convite é a do servidor");
  const { passe } = (await pedir("POST", "ajudante/ligar", { convite, nome })).dados;
  return async (caminho, corpo) => pedir("POST", `ajudante/${caminho}`, corpo, { authorization: `Bearer ${passe}` });
}

const porNaLista = (...titulos) => dono("POST", "trocar", { desde: 0, mudancas: titulos.map((t) => ({ id: `titulos/${t.id}`, dados: t, mudou: 1 })) });
async function daLista(t) {
  const { itens } = await dono("POST", "trocar", { desde: 0, mudancas: [] });
  return itens.find((i) => i.id === `titulos/${t.id}`)?.dados;
}

const foiVer = (t, { em = 0, servicos = t.onde.assinatura, partes = [{ ms: t.duracao * UM_MINUTO }] } = {}) => {
  relogio(em);
  return dono("PUT", "vendo", { em: OITO + em * UM_MINUTO, t, servicos, partes });
};
const episodios = (...lista) => lista.map(([temporada, episodio]) => ({ temporada, episodio, ms: 50 * UM_MINUTO }));

/** O ajudante olha a TV agora. Sem a `sessao`, ele acordou sozinho. Com uma lista, são as TVs da casa, cada uma com o nome dela em `tv`. */
async function olhar(minuto, tv, { sessao = null } = {}) {
  relogio(minuto);
  const olhadas = [tv].flat().map((uma) => ({ em: OITO + minuto * UM_MINUTO, ...uma }));
  // Até a versão 3, ele só conhecia uma TV, e o nome dela vinha fora da olhada.
  const { status, dados } = await ajudante("olhou", { versao: 3, sessao: sessao === null ? null : OITO + sessao * UM_MINUTO, ...(!Array.isArray(tv) && { tv: "TV da sala", tipo: "google" }), olhadas });
  assert.equal(status, 200);
  return dados;
}
const SALA = { tv: "TV da sala", tipo: "google" };
const QUARTO = { tv: "TV do quarto", tipo: "fire" };

/** Olha a TV de minuto em minuto. Devolve a última resposta e todos os avisos, cada um com o minuto em que veio. */
async function acompanhar(de, ate, tv, opcoes) {
  const avisos = [];
  let resposta;
  for (let minuto = de; minuto <= ate; minuto++) {
    resposta = await olhar(minuto, typeof tv === "function" ? tv(minuto) : tv, opcoes);
    avisos.push(...resposta.avisos.map((a) => [minuto, a.titulo]));
  }
  return { ...resposta, avisos };
}

/** O que a TV conta quando sabe o que está tocando, no ponto `minuto` de um vídeo de `total` minutos. */
const tocando = (tv, titulo, minuto, total, resto = {}) => ({ ...tv, tocando: true, titulo, posicao: minuto * UM_MINUTO, duracao: total * UM_MINUTO, ...resto });

test("liga pelo convite, que vale uma vez e por 15 minutos; só ele conta o que a TV mostra, e a senha nova o desliga", async () => {
  assert.deepEqual((await dono("GET", "ajudante")).ligados, [{ nome: "Celular da Ana", tv: "", versao: 0, desde: OITO, noticia: 0 }]);
  const { convite } = await dono("POST", "ajudante/convite");
  assert.equal((await pedir("POST", "ajudante/ligar", { convite: "outro", nome: "x" })).status, 403);
  assert.equal((await pedir("POST", "ajudante/ligar", { convite })).status, 200);
  assert.equal((await pedir("POST", "ajudante/ligar", { convite })).status, 403, "o convite já foi usado");
  const { convite: velho } = await dono("POST", "ajudante/convite");
  relogio(16);
  assert.equal((await pedir("POST", "ajudante/ligar", { convite: velho })).status, 403);
  for (const semPasse of [{}, { authorization: `Bearer ${"0".repeat(64)}` }]) assert.equal((await pedir("POST", "ajudante/olhou", { olhadas: [] }, semPasse)).status, 401);
  for (const caminho of ["ajudante", "ajudante/aplicativo"]) assert.equal((await pedir("GET", caminho)).status, 401);

  await olhar(20, NO_INICIO);
  assert.deepEqual((await dono("GET", "ajudante")).ligados[0], { nome: "Celular da Ana", tv: "TV da sala", versao: 3, desde: OITO, noticia: OITO + 20 * UM_MINUTO });
  for (const torto of [{}, { olhadas: [] }, { olhadas: [{ em: "agora" }] }, { sessao: "ontem", olhadas: [{ em: 1 }] }]) assert.equal((await ajudante("olhou", torto)).status, 400);
  assert.equal((await pedir("POST", "senha", { atual: SENHA, nova: "outra senha" }, { cookie: "" })).status, 401);
  await dono("POST", "senha", { atual: SENHA, nova: "outra senha" });
  assert.equal((await ajudante("olhou", { olhadas: [{ em: 1 }] })).status, 401);
});

test("desliga um pelo app ou no próprio aplicativo; quem se liga de novo não fica repetido", async () => {
  const outro = await ligado("Celular do Bruno", 1);
  assert.deepEqual((await dono("GET", "ajudante")).ligados.map((a) => a.nome), ["Celular da Ana", "Celular do Bruno"]);
  await dono("POST", "ajudante/desligar", { desde: OITO });
  assert.equal((await ajudante("olhou", { olhadas: [{ em: 1 }] })).status, 401);
  assert.equal((await outro("olhou", { olhadas: [{ em: 1 }] })).status, 200);

  relogio(2);
  const { convite } = await dono("POST", "ajudante/convite");
  assert.equal((await outro("ligar", { convite: "outro", nome: "Celular do Bruno" })).status, 403);
  assert.equal((await outro("olhou", { olhadas: [{ em: 1 }] })).status, 200, "o convite que não vale não desliga quem já estava ligado");
  const { passe } = (await outro("ligar", { convite, nome: "Celular do Bruno" })).dados;
  assert.deepEqual((await dono("GET", "ajudante")).ligados.map((a) => a.desde), [OITO + 2 * UM_MINUTO]);
  assert.equal((await pedir("POST", "ajudante/sair", {}, { authorization: `Bearer ${passe}` })).status, 200);
  assert.deepEqual((await dono("GET", "ajudante")).ligados, []);
});

test("o celular baixa o aplicativo daqui, e o app sabe qual é a versão dele", async () => {
  const baixar = async (deQuem) => deQuem.fetch(new Request(`${APP}/api/ajudante/aplicativo`, { headers: { cookie: passeDoDono } }), ambiente);
  const resposta = await baixar(servidor);
  assert.deepEqual([resposta.status, resposta.headers.get("content-type"), await resposta.text()], [200, "application/vnd.android.package-archive", "o aplicativo"]);
  assert.match(resposta.headers.get("content-disposition"), /^attachment; filename="[\w-]+\.apk"$/);
  assert.equal((await dono("GET", "ajudante")).versao, 3);
  assert.equal((await baixar(montar({}))).status, 404);
});

test("no filme, conta o tempo em que a TV fica no streaming certo e marca sozinho com 80%", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  const inicio = await olhar(0, NO_INICIO, { sessao: 0 });
  assert.deepEqual(inicio, {
    fixo: { titulo: "Duna na TV", texto: "Esperando a TV entrar na HBO Max.", botoes: [["Parar", "parar"]] },
    avisos: [], espera: 60, dormir: 900, abrirNaTv: null, naTv: "Ligada, fora dos streamings.", tvs: ["Ligada, fora dos streamings."],
  });
  await acompanhar(1, 4, NO_INICIO);
  assert.equal((await olhar(5, NA_HBO)).fixo.texto, "Começou agora. Marco sozinho daqui a 2h04.");
  assert.equal((await acompanhar(6, 50, NA_HBO)).fixo.texto, "45 min de 2h35. Marco sozinho daqui a 1h19.");
  assert.deepEqual((await dono("GET", "ajudante")).naTv, { id: DUNA.id, titulo: "Duna", episodio: "", texto: "45 min de 2h35. Marco sozinho daqui a 1h19." });
  assert.equal((await daLista(DUNA)).estado, "quero");

  const fim = await acompanhar(51, 129, NA_HBO);
  assert.deepEqual(fim.avisos, [[129, "Duna foi para Já vi"]]);
  assert.deepEqual([fim.fixo, fim.espera, fim.dormir], [null, null, 900]);
  const visto = await daLista(DUNA);
  assert.deepEqual([visto.estado, visto.vistoEm, visto.duracao], ["visto", OITO + 129 * UM_MINUTO, 155]);
  assert.equal((await dono("GET", `ajudante?em=${OITO}`)).situacao, "acabou");
  assert.deepEqual((await acompanhar(130, 160, NA_HBO)).avisos, [], "marcado, não conta outra vez");
});

test("outro streaming, a pausa e a TV desligada não contam; a que só não respondeu conta quando volta", async () => {
  await foiVer(DUNA);
  await acompanhar(0, 30, NA_HBO, { sessao: 0 });
  assert.equal((await acompanhar(31, 40, NA_NETFLIX)).fixo.texto, "Parado em 31 min. Volto a contar quando a TV estiver na HBO Max.");
  assert.equal((await acompanhar(41, 50, { ...NA_HBO, tocando: false })).fixo.texto, "Parado em 31 min. Volto a contar quando você der o play.");
  await acompanhar(51, 55, { ligada: false });
  await olhar(56, NA_HBO);
  assert.equal((await olhar(57, { erro: "sem resposta" })).fixo.texto, "31 min de 2h35. Marco sozinho daqui a 1h33.");
  await acompanhar(58, 59, { erro: "sem resposta" });
  assert.equal((await olhar(60, NA_HBO)).fixo.texto, "35 min de 2h35. Marco sozinho daqui a 1h29.");
  assert.equal((await acompanhar(61, 67, { erro: "sem resposta" })).fixo.texto, "Não achei a TV no Wi-Fi. Ela está ligada?");
  assert.equal((await olhar(68, NA_HBO)).fixo.texto, "35 min de 2h35. Marco sozinho daqui a 1h29.", "de tanto tempo sem ver a TV, não se sabe o que ela mostrou");
});

test("as olhadas que ficaram sem internet para mandar contam quando chegam", async () => {
  await foiVer(DUNA);
  await olhar(0, NA_HBO, { sessao: 0 });
  relogio(130);
  const olhadas = Array.from({ length: 125 }, (_, i) => ({ em: OITO + (i + 1) * UM_MINUTO, ...NA_HBO }));
  const { dados } = await ajudante("olhou", { sessao: OITO, tv: "TV da sala", olhadas });
  assert.deepEqual(dados.avisos.map((a) => a.titulo), ["Duna foi para Já vi"]);
});

test("quem para no meio é avisado e, quando volta a ver, segue de onde estava", async () => {
  await foiVer(DUNA);
  await acompanhar(0, 60, NA_HBO, { sessao: 0 });
  const parou = await acompanhar(61, 101, NO_INICIO);
  assert.deepEqual(parou.avisos, [[101, "Duna parou em 1h01"]]);
  assert.equal(parou.fixo, null);
  assert.equal((await dono("GET", `ajudante?em=${OITO}`)).situacao, "acabou");
  assert.equal(await daLista(DUNA), undefined, "o que ela não acabou de ver não entra na lista");

  const amanha = 24 * 60;
  await foiVer(DUNA, { em: amanha });
  assert.equal((await olhar(amanha, NA_HBO, { sessao: amanha })).fixo.texto, "1h01 de 2h35. Marco sozinho daqui a 1h03.");
  assert.deepEqual((await acompanhar(amanha + 1, amanha + 63, NA_HBO)).avisos, [[amanha + 63, "Duna foi para Já vi"]]);
  assert.equal((await daLista(DUNA)).estado, "visto", "o que não estava na lista entra em Já vi");
});

test("na série, marca cada episódio na hora dele, e a que acaba vai para Já vi", async () => {
  await porNaLista(DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2], [2, 1]) });
  const noite = await acompanhar(0, 140, NA_NETFLIX, { sessao: 0 });
  assert.deepEqual(noite.avisos, [[40, "Dark T1 E1 visto"], [90, "Dark T1 E2 visto"], [140, "Dark acabou e foi para Já vi"]]);
  assert.equal(noite.fixo, null);
  const { estado, vistos } = await daLista(DARK);
  assert.deepEqual([estado, vistos], ["visto", { 1: "1-2", 2: "1" }]);
});

test("a pessoa diz que o episódio é outro: o tempo que já passou é dele, e o imaginado, se já estava marcado, sai", async () => {
  const eOutro = (minuto, ...quais) => (relogio(minuto), dono("PUT", "vendo", { trocar: true, t: DARK, partes: episodios(...quais) }));
  await porNaLista(DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2]) });
  await acompanhar(0, 10, NA_NETFLIX, { sessao: 0 });
  await eOutro(10, [1, 2], [2, 1]);
  const { ligados, ...agora } = await dono("GET", `ajudante?em=${OITO}`);
  assert.deepEqual([agora.situacao, agora.naTv.episodio, agora.naTv.texto], ["vendo", "T1 E2", "10 min de 50 min. Marco sozinho daqui a 30 min."]);
  assert.deepEqual((await acompanhar(11, 41, NA_NETFLIX)).avisos, [[40, "Dark T1 E2 visto"]]);

  // O aviso do que ele marcou é que faz a pessoa ver que era outro.
  const desfazer = `desfazer-${OITO + 40 * UM_MINUTO}`;
  await eOutro(42, [2, 1]);
  assert.equal(andamento(await daLista(DARK)).vistos, 0);
  assert.deepEqual((await olhar(43, NA_NETFLIX)).avisos.map((a) => a.titulo), ["Dark T2 E1 visto"]);
  await ajudante("tocou", { acao: desfazer });
  assert.deepEqual((await daLista(DARK)).vistos, { 2: "1" }, "o Desfazer do que já saiu não mexe em mais nada");

  // Só troca o que está mesmo na TV.
  await eOutro(44, [1, 1]);
  assert.equal((await olhar(45, NA_NETFLIX)).fixo, null, "a série já tinha acabado de contar");

  // Vendo de novo o que o ajudante marcou da outra vez: aquele continua visto.
  await foiVer(DARK, { em: 100, partes: episodios([2, 1], [1, 1]) });
  assert.deepEqual((await acompanhar(100, 141, NA_NETFLIX, { sessao: 100 })).avisos, []);
  await eOutro(142, [1, 1], [1, 2]);
  assert.deepEqual((await olhar(143, NA_NETFLIX)).avisos.map((a) => a.titulo), ["Dark T1 E1 visto"]);
  assert.deepEqual((await daLista(DARK)).vistos, { 1: "1", 2: "1" });
  await foiVer(DUNA, { em: 200 });
  await eOutro(201, [1, 1]);
  assert.equal((await olhar(202, NA_HBO)).fixo.titulo, "Duna na TV");
});

test("o Desfazer devolve o título como estava e o ajudante para de contar aquilo; o Parar também", async () => {
  await porNaLista(DUNA, DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2]) });
  await acompanhar(0, 39, NA_NETFLIX, { sessao: 0 });
  const [marcou] = (await olhar(40, NA_NETFLIX)).avisos;
  const desfazer = `desfazer-${OITO + 40 * UM_MINUTO}`;
  assert.deepEqual(marcou, { id: `marca-${OITO + 40 * UM_MINUTO}`, titulo: "Dark T1 E1 visto", texto: "Marquei sozinho, pelo que passou na TV.", botoes: [["Desfazer", desfazer]], abrir: "#t-serie-70523" });
  assert.equal((await olhar(41, NA_NETFLIX)).fixo.texto, "Já marquei. Se vier outro episódio, sigo contando.");
  await ajudante("tocou", { acao: desfazer });
  assert.equal(andamento(await daLista(DARK)).vistos, 0);
  assert.deepEqual((await acompanhar(42, 100, NA_NETFLIX)).avisos, []);

  // Quem não tinha o filme na lista também não fica com ele depois de desfazer.
  await porNaLista({ ...DUNA, id: "filme-1", titulo: "Outro" });
  await foiVer({ ...DUNA, id: "filme-2" }, { em: 200 });
  await acompanhar(200, 323, NA_HBO, { sessao: 200 });
  const [doFilme] = (await olhar(324, NA_HBO)).avisos;
  assert.equal((await daLista({ id: "filme-2" })).estado, "visto");
  await ajudante("tocou", { acao: desfazer });
  assert.equal((await daLista({ id: "filme-2" })).estado, "visto", "o botão de um aviso antigo não mexe em outro título");
  await ajudante("tocou", { acao: doFilme.botoes[0][1] });
  assert.equal(await daLista({ id: "filme-2" }), null);

  await foiVer(DUNA, { em: 400 });
  await acompanhar(400, 410, NA_HBO, { sessao: 400 });
  await ajudante("tocou", { acao: "parar" });
  assert.equal((await olhar(411, NA_HBO)).fixo, null);
  assert.equal((await dono("GET", `ajudante?em=${OITO + 400 * UM_MINUTO}`)).situacao, "acabou");
});

test("o ajudante que chega antes do app espera por ele; o Cancelar do app também o para", async () => {
  await foiVer(DARK, { partes: episodios([1, 1]) });
  await dono("PUT", "vendo", { t: null });
  const cedo = await olhar(10, NA_HBO, { sessao: 10 });
  assert.deepEqual([cedo.fixo.texto, cedo.espera], ["Começando…", 5]);
  await foiVer(DUNA, { em: 10 });
  assert.equal((await olhar(10, NA_HBO, { sessao: 10 })).fixo.titulo, "Duna na TV");
  await dono("PUT", "vendo", { t: null, id: DARK.id });
  assert.equal((await olhar(11, NA_HBO, { sessao: 10 })).fixo.titulo, "Duna na TV", "quem respondeu sobre um não para o outro");
  await dono("PUT", "vendo", { t: null, id: DUNA.id });
  assert.equal((await olhar(11, NA_HBO, { sessao: 10 })).fixo, null);
  assert.equal((await olhar(33, NA_HBO, { sessao: 30 })).fixo, null, "o app não contou nada em dois minutos");
  for (const torto of [{}, { em: OITO, t: DUNA, partes: [] }, { em: OITO, t: DUNA, partes: [{ ms: "muito" }] }, { t: DUNA, partes: [{ ms: 9_000_000 }] }])
    assert.deepEqual(await dono("PUT", "vendo", torto), { erro: "pedido" });
});

test("a TV que não chega ao streaming não marca nada, e a pergunta fica com o celular", async () => {
  await foiVer(DUNA);
  assert.equal((await dono("GET", "ajudante")).naTv.texto, "Chamando o ajudante. Se ele estiver em outro celular, leva até 15 minutos.");
  relogio(21);
  assert.deepEqual(await dono("GET", `ajudante?em=${OITO}`).then(({ situacao, naTv }) => [situacao, naTv]), ["perdeu", null], "ele não deu notícia");
  await acompanhar(0, 60, NO_INICIO, { sessao: 0 });
  assert.equal((await dono("GET", `ajudante?em=${OITO}`)).situacao, "vendo");
  const desistiu = await olhar(61, NO_INICIO);
  assert.deepEqual([desistiu.fixo, desistiu.avisos], [null, []]);
  assert.equal((await dono("GET", `ajudante?em=${OITO}`)).situacao, "perdeu");
});

test("o aviso do celular só pergunta o que o ajudante não viu", async () => {
  const noFim = (...minutos) => minutos.map((m, i) => ({ nome: `T1 E${i + 1}`, ate: OITO + m * UM_MINUTO }));
  const { inscricao } = celular;
  await dono("GET", "avisos");
  const marcar = (em, t, partes) => dono("PUT", "avisos", { inscricao, sessao: { em: OITO + em * UM_MINUTO, id: t.id, nome: t.titulo, partes } });
  const bater = async (de, ate) => {
    for (let minuto = de; minuto <= ate; minuto++) await servidor.scheduled({ scheduledTime: OITO + minuto * UM_MINUTO }, ambiente);
  };
  await porNaLista(DUNA, DARK);
  await marcar(0, DUNA, noFim(155));
  await foiVer(DUNA);
  // Ela começou meia hora depois do toque: na hora do fim, o ajudante ainda está contando.
  await acompanhar(0, 29, NO_INICIO, { sessao: 0 });
  await acompanhar(30, 153, NA_HBO);
  await bater(100, 156);
  await acompanhar(154, 160, NA_HBO);
  await bater(157, 200);
  assert.deepEqual(perguntas, [], "o filme já está marcado");
  assert.equal((await daLista(DUNA)).estado, "visto");

  // O ajudante ficou sem bateria no meio do segundo episódio: a pergunta é só do que ele não marcou.
  await marcar(300, DARK, noFim(350, 400));
  await foiVer(DARK, { em: 300, partes: episodios([1, 1], [1, 2]) });
  await acompanhar(300, 345, NA_NETFLIX, { sessao: 300 });
  await bater(350, 420);
  assert.deepEqual(perguntas, ["Viu Dark T1 E2 até o fim?"]);
});

test("a TV que conta o título: o ajudante descobre sozinho o que está na lista e marca pelo ponto em que ela está", async () => {
  await porNaLista(DUNA, { ...DUNA, id: "filme-693134", tmdb: 693134, titulo: "Duna: Parte 2", original: "Dune: Part Two", duracao: 167 });
  assert.deepEqual(await olhar(0, NA_HBO), { fixo: null, avisos: [], espera: null, dormir: 900, abrirNaTv: null, naTv: "Ligada, na HBO Max.", tvs: ["Ligada, na HBO Max."] }, "sem o título, só com o toque");
  const achou = await olhar(15, tocando(NA_HBO, "DUNA: PARTE 2", 40, 166));
  assert.deepEqual([achou.fixo.titulo, achou.fixo.texto, achou.espera], ["Duna: Parte 2 na TV", "40 min de 2h46. Marco sozinho daqui a 1h33.", 60]);
  assert.equal((await dono("GET", "ajudante")).naTv.id, "filme-693134");
  // Ela pulou para perto do fim.
  assert.deepEqual((await acompanhar(16, 30, (m) => tocando(NA_HBO, "Duna: Parte 2", 100 + m, 166))).avisos, []);
  assert.deepEqual((await acompanhar(31, 40, (m) => tocando(NA_HBO, "Duna: Parte 2", 100 + m, 166))).avisos, [[33, "Duna: Parte 2 foi para Já vi"]]);
  assert.deepEqual([(await daLista(DUNA)).estado, (await daLista({ id: "filme-693134" })).estado], ["quero", "visto"]);
});

test("sem o toque, não toma por filme da lista o trailer, o vídeo de mesmo nome nem o que já foi visto", async () => {
  await porNaLista(DUNA, { ...DARK, estado: "visto" });
  const noYoutube = { ligada: true, app: "com.google.android.youtube.tv" };
  for (const tv of [
    tocando(NA_HBO, "Duna", 1, 3),
    tocando(noYoutube, "Duna", 10, 130),
    { ...noYoutube, tocando: true, titulo: "Duna" },
    tocando(NA_HBO, "Duna: Parte 2", 10, 155),
    { ...tocando(NA_HBO, "Duna", 10, 155), tocando: false },
    tocando(NA_NETFLIX, "Dark", 10, 50),
  ]) assert.equal((await olhar(10, tv)).fixo, null, JSON.stringify(tv));
  assert.equal((await olhar(10, tocando(noYoutube, "Dune", 10, 155))).fixo.titulo, "Duna na TV", "o filme inteiro é ele em qualquer lugar");
});

test("na série, a TV diz o episódio: vale o dela, e o seguinte entra quando ela volta ao começo", async () => {
  const lost = { ...DARK, id: "serie-4607", tmdb: 4607, titulo: "Lost", duracao: 45, porTemporada: [[1, 10], [2, 10]], vistos: { 1: "1-3" }, terminou: true };
  await porNaLista(lost);
  const noEpisodio = (episodio, minuto, resto) => tocando(NA_NETFLIX, `Lost: T1:E${episodio}`, minuto, 42, resto);
  assert.equal((await olhar(0, noEpisodio(6, 5))).fixo.titulo, "Lost T1 E6 na TV");
  assert.deepEqual((await acompanhar(1, 37, (m) => noEpisodio(6, 5 + m))).avisos, [[29, "Lost T1 E6 visto"]]);
  assert.equal((await olhar(38, noEpisodio(7, 1))).fixo.titulo, "Lost T1 E7 na TV");
  // Do que só diz o nome da série, o episódio seguinte se sabe pelo ponto.
  const semNumero = (minuto) => tocando(NA_NETFLIX, "Lost", minuto, 42);
  const { avisos } = await acompanhar(39, 76, (m) => semNumero(m - 37));
  assert.deepEqual(avisos, [[71, "Lost T1 E7 visto"]]);
  assert.equal((await olhar(80, semNumero(1))).fixo.titulo, "Lost T1 E8 na TV");
  // Pulou para outra temporada.
  assert.equal((await olhar(81, tocando(NA_NETFLIX, "Um nome qualquer", 1, 42, { mais: "Lost · Temporada 2, episódio 4" }))).fixo.titulo, "Lost T2 E4 na TV");
  assert.deepEqual((await daLista(lost)).vistos, { 1: "1-3,6-7" });
});

test("quem emenda os episódios: a TV que diz o nome da série leva o ajudante até onde a pessoa for; a que não diz, só até os do toque", async () => {
  const curta = { ...DARK, id: "serie-9", tmdb: 9, titulo: "Curta", duracao: 10, porTemporada: [[1, 30]] };
  await porNaLista(curta);
  const naTv = (nome) => (m) => tocando(NA_NETFLIX, nome, (m % 10) + 1, 10);
  // Uma olhada sem resposta logo depois de marcar o último dos primeiros cinco não o faz contar o seguinte pelo fim deste.
  const { avisos } = await acompanhar(0, 119, (m) => (m === 48 ? { erro: "sem resposta" } : naTv("Curta")(m)));
  assert.deepEqual(avisos, Array.from({ length: 12 }, (_, i) => [i * 10 + 7, `Curta T1 E${i + 1} visto`]));
  assert.equal((await olhar(120, naTv("Outra Série")(0))).fixo.texto, "A TV está em outro título. Volto a contar quando este voltar.");
  assert.deepEqual((await acompanhar(121, 159, naTv("Outra Série"))).avisos, [], "outra série no mesmo streaming não é ela");

  await foiVer(curta, { em: 200, partes: [13, 14, 15].map((episodio) => ({ temporada: 1, episodio, ms: 10 * UM_MINUTO })) });
  const calada = await acompanhar(200, 300, NA_NETFLIX, { sessao: 200 });
  assert.deepEqual(calada.avisos.map(([, titulo]) => titulo), [13, 14, 15].map((n) => `Curta T1 E${n} visto`), "a pessoa podia ter dormido com a TV ligada");
});

test("os créditos de um episódio não contam como o seguinte inteiro", async () => {
  await porNaLista(DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2]) });
  await acompanhar(0, 49, (m) => tocando(NA_NETFLIX, "", m, 50), { sessao: 0 });
  const creditos = await acompanhar(50, 54, tocando(NA_NETFLIX, "", 50, 50));
  assert.deepEqual(creditos.avisos, []);
  assert.deepEqual((await acompanhar(55, 95, (m) => tocando(NA_NETFLIX, "", m - 54, 50))).avisos, [[94, "Dark T1 E2 visto"]]);
});

test("depois do Parar, o que continua na TV não recomeça sozinho; no dia seguinte, sim", async () => {
  await porNaLista(DUNA);
  const naTv = (m) => tocando(NA_HBO, "Duna", m, 155);
  await olhar(10, naTv(10));
  await ajudante("tocou", { acao: "parar" });
  for (const minuto of [25, 40, 55]) assert.equal((await olhar(minuto, naTv(minuto))).fixo, null);
  assert.equal((await olhar(24 * 60, naTv(60))).fixo.titulo, "Duna na TV");
});

test("o que tocou por último noutro aplicativo não é o que está na frente", async () => {
  await porNaLista(DUNA);
  // A HBO Max ficou em pausa atrás da Netflix: o Google Cast ainda fala dela.
  assert.equal((await olhar(0, { ...tocando(NA_NETFLIX, "Duna", 100, 155), nome: "HBO Max" })).fixo, null);
  await foiVer(DUNA, { em: 1, servicos: [NETFLIX] });
  const vendo = await acompanhar(1, 11, { ...tocando(NA_NETFLIX, "Outro filme", 140, 155), nome: "HBO Max", tocando: false }, { sessao: 1 });
  assert.equal(vendo.fixo.texto, "10 min de 2h35. Marco sozinho daqui a 1h54.", "vale o aplicativo da frente, pelo tempo");
});

test("outro filme no mesmo streaming não conta; o mesmo com o nome em inglês, ou num aplicativo que ninguém conhece, conta", async () => {
  await foiVer(DUNA);
  assert.equal((await acompanhar(0, 30, (m) => tocando(NA_HBO, "Um filme qualquer", m, 95), { sessao: 0 })).fixo.texto, "A TV está em outro título. Volto a contar quando este voltar.");
  assert.equal((await olhar(31, tocando(NA_HBO, "Dune: Part One", 40, 156))).fixo.texto, "40 min de 2h35. Marco sozinho daqui a 1h24.");
  await foiVer({ ...DUNA, id: "filme-3", titulo: "Joe Contra o Vulcão", original: "", duracao: 100 }, { em: 40, servicos: [{ s: "x-netmovies", nome: "NetMovies" }] });
  const naNetMovies = { ligada: true, app: "br.com.netmovies.tv", nome: "NetMovies TV" };
  assert.equal((await acompanhar(40, 60, naNetMovies, { sessao: 40 })).fixo.texto, "20 min de 1h40. Marco sozinho daqui a 1h.");
  // A TV que só diz o nome do episódio não está em outra série.
  await foiVer(DARK, { em: 70, partes: episodios([1, 1]) });
  assert.equal((await acompanhar(70, 80, (m) => tocando(NA_NETFLIX, "Segredos", m - 69, 50), { sessao: 70 })).fixo.texto, "11 min de 50 min. Marco sozinho daqui a 29 min.");
});

test("a LG e a Samsung dizem o nome do aplicativo: é por ele que o streaming conta, e as partes da própria TV não são um", async () => {
  await foiVer(DUNA);
  const parado = "Esperando a TV entrar na HBO Max.";
  for (const [minuto, tv] of [
    [0, { ligada: true, app: "com.webos.app.hdmi1", nome: "HDMI 1" }],
    [5, { ligada: true, app: "com.webos.app.browser", nome: "Navegador da web" }],
    [10, { ligada: true, app: "netflix", nome: "Netflix", tocando: true }],
    [15, { ligada: true, app: "", nome: "" }],
    [20, { ligada: false, app: "", nome: "" }],
  ]) assert.equal((await acompanhar(minuto, minuto + 4, tv, { sessao: 0 })).fixo.texto, parado, tv.nome);
  assert.equal((await acompanhar(25, 35, { ligada: true, app: "3202301029760", nome: "HBO Max" })).fixo.texto, "10 min de 2h35. Marco sozinho daqui a 1h54.");
});

test("a Fire TV diz o ponto sem dizer de quanto: vale o tempo do título, e o ponto sem pé nem cabeça não conta", async () => {
  const naFire = (minuto) => ({ ligada: true, app: "com.wbd.stream", tocando: true, posicao: minuto * UM_MINUTO });
  await foiVer(DUNA);
  assert.equal((await olhar(0, naFire(60), { sessao: 0 })).fixo.texto, "1h de 2h35. Marco sozinho daqui a 1h04.");
  // O canal ao vivo conta o ponto desde 1970.
  assert.equal((await olhar(1, naFire(29_000_000))).fixo.texto, "1h01 de 2h35. Marco sozinho daqui a 1h03.");
  assert.deepEqual((await olhar(2, naFire(125))).avisos.map((a) => a.titulo), ["Duna foi para Já vi"]);
});

test("a pessoa passou para outro título da lista: segue o que está na TV, sem perder o que ela acabou de tocar", async () => {
  const senhor = { ...DUNA, id: "filme-120", tmdb: 120, titulo: "O Senhor dos Anéis", original: "The Lord of the Rings", duracao: 158 };
  await porNaLista(DUNA, senhor);
  // Na hora do toque, a TV ainda estava no fim do de antes, que dura quase o mesmo.
  await foiVer(DUNA);
  const cedo = await acompanhar(0, 5, (m) => tocando(NA_HBO, "O Senhor dos Anéis", 140 + m, 158), { sessao: 0 });
  assert.deepEqual([cedo.fixo.titulo, cedo.fixo.texto, cedo.avisos], ["Duna na TV", "Esperando a TV entrar na HBO Max.", []]);
  assert.equal((await acompanhar(6, 40, (m) => tocando(NA_HBO, "Duna", m, 155))).fixo.titulo, "Duna na TV");
  assert.equal((await olhar(41, tocando(NA_HBO, "The Lord of the Rings", 1, 158))).fixo.titulo, "O Senhor dos Anéis na TV");
  // Tocou num e pôs outro.
  await foiVer(DUNA, { em: 60 });
  const outro = (m) => tocando(NA_HBO, "O Senhor dos Anéis", m - 40, 158);
  assert.equal((await acompanhar(60, 70, outro, { sessao: 60 })).fixo.titulo, "Duna na TV");
  assert.equal((await olhar(71, outro(71), { sessao: 60 })).fixo.titulo, "O Senhor dos Anéis na TV");
  const agora = await dono("GET", `ajudante?em=${OITO + 60 * UM_MINUTO}`);
  assert.deepEqual([agora.situacao, agora.naTv.titulo], ["acabou", "O Senhor dos Anéis"], "quem pôs outro não é perguntado sobre o do toque");
});

test("o endereço do título vai uma vez só para a TV abrir, e só enquanto a pessoa espera por ele", async () => {
  const abrir = "https://play.hbomax.com/movie/duna";
  const pedirPara = (em, link) => (relogio(em), dono("PUT", "vendo", { em: OITO + em * UM_MINUTO, t: DUNA, servicos: [HBO], partes: [{ ms: 9_300_000 }], abrir: link }));
  await pedirPara(0, abrir);
  assert.equal((await olhar(0, { ligada: false }, { sessao: 0 })).abrirNaTv, null, "desligada, ela não abre nada");
  assert.deepEqual((await olhar(1, [{ ...QUARTO, ligada: false }, { ...SALA, ...NO_INICIO }], { sessao: 0 })).abrirNaTv, { tv: 1, link: abrir }, "na que está ligada");
  assert.equal((await olhar(1, NO_INICIO, { sessao: 0 })).abrirNaTv, null);
  await pedirPara(10, abrir);
  assert.equal((await olhar(13, NO_INICIO, { sessao: 10 })).abrirNaTv, null, "tarde demais");
  await pedirPara(20, "javascript:alert(1)");
  assert.equal((await olhar(20, NO_INICIO, { sessao: 20 })).abrirNaTv, null);
});

test("diz como a TV está, para a tela do ajudante", async () => {
  const casos = [
    [NO_INICIO, "Ligada, fora dos streamings."],
    [{ ligada: false }, "Desligada."],
    [NA_HBO, "Ligada, na HBO Max."],
    [tocando({ ...NA_HBO, nome: "Max" }, "Duna", 1, 155), "Ligada, na HBO Max: Duna."],
    [{ ...tocando(NA_NETFLIX, "Dark", 1, 50), tocando: false }, "Ligada, na Netflix: Dark, em pausa."],
    [{ ligada: true, app: "br.com.netmovies.tv", nome: "NetMovies" }, "Ligada, em NetMovies."],
    [{ ligada: true, app: "com.exemplo.tv" }, "Ligada, num aplicativo que ainda não conheço."],
    [{ ligada: true, app: "com.webos.app.browser", nome: "Navegador da web" }, "Ligada, fora dos streamings."],
    [{ ligada: true, app: "3201907018807", nome: "Netflix" }, "Ligada, na Netflix."],
    [{ ligada: true, app: "", nome: "" }, "Ligada, sem nenhum streaming que eu conheça na tela."],
    [{ erro: "java.net.ConnectException" }, "Não achei a TV no Wi-Fi. Ela está ligada?"],
    [{ erro: "sem-wifi" }, "O celular está sem Wi-Fi, e é por ele que falo com a TV."],
    [{ erro: "nao-conhece" }, "A TV esqueceu este celular. Abra o ajudante, procure as TVs e escolha esta de novo."],
    [{ erro: "outro-wifi" }, "O celular está em outro Wi-Fi, longe desta TV."],
  ];
  for (const [tv, frase] of casos) assert.equal((await olhar(0, tv)).naTv, frase);
});

test("guarda o que a TV foi contando, uma linha a cada mudança, para descobrir como cada aplicativo fala", async () => {
  const cru = (tv) => ({ ...tv, cru: JSON.stringify(tv) });
  await acompanhar(0, 5, cru(NO_INICIO));
  await acompanhar(6, 9, cru({ ligada: true, app: "br.com.netmovies.tv" }));
  await acompanhar(10, 12, cru(tocando(NA_HBO, "Duna", 1, 155)));
  const ler = async (nome) => JSON.parse((await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = ?1").bind(nome).first()).valor);
  assert.deepEqual((await ler("tv-contou")).map((o) => [(o.em - OITO) / UM_MINUTO, o.app, o.titulo]), [[0, NO_INICIO.app, ""], [6, "br.com.netmovies.tv", ""], [10, NA_HBO.app, "Duna"]]);
  assert.deepEqual((await ler("tv-cru")).map(([, { cru: guardado }]) => JSON.parse(guardado).app), [NO_INICIO.app, "br.com.netmovies.tv", NA_HBO.app]);

  // Com duas TVs, cada uma muda na sua vez.
  await acompanhar(13, 15, [cru({ ...SALA, ...NA_NETFLIX }), cru({ ...QUARTO, ...NA_NETFLIX })]);
  await acompanhar(16, 18, [cru({ ...SALA, ...NA_NETFLIX }), cru({ ...QUARTO, ligada: false })]);
  assert.deepEqual((await ler("tv-contou")).slice(3).map((o) => [(o.em - OITO) / UM_MINUTO, o.tv, o.ligada]), [[13, "TV da sala", true], [13, "TV do quarto", true], [16, "TV do quarto", false]]);
  assert.deepEqual((await ler("tv-cru")).slice(3).map(([, { cru: guardado }]) => JSON.parse(guardado).tipo), ["google", "fire", "fire"], "o mesmo aplicativo fala de outro jeito noutra marca");
});

test("longe de casa, conta a TV que está perto do celular, e diz como está cada uma", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  const longe = { ...SALA, erro: "outro-wifi" };
  const inicio = await olhar(0, [longe, { ...QUARTO, ...NO_INICIO }], { sessao: 0 });
  assert.deepEqual([inicio.tvs, inicio.fixo.texto], [["O celular está em outro Wi-Fi, longe desta TV.", "Ligada, fora dos streamings."], "Esperando a TV entrar na HBO Max."]);
  assert.equal((await dono("GET", "ajudante")).ligados[0].tv, "TV da sala, TV do quarto");
  assert.deepEqual((await acompanhar(1, 130, [longe, { ...QUARTO, ...NA_HBO }])).avisos, [[125, "Duna foi para Já vi"]]);
});

test("com outra pessoa vendo a outra TV, segue a de quem tocou, também em pausa ou sem responder; quem muda de TV continua contando", async () => {
  const conta = async (...olhadas) => (await acompanhar(...olhadas)).fixo.texto;
  const noQuarto = { ...QUARTO, ...NA_NETFLIX };
  await foiVer(DUNA);
  assert.equal(await conta(0, 10, [noQuarto, { ...SALA, ...NA_HBO }], { sessao: 0 }), "10 min de 2h35. Marco sozinho daqui a 1h54.");
  assert.equal(await conta(11, 15, [noQuarto, { ...SALA, ...NA_HBO, tocando: false }]), "Parado em 11 min. Volto a contar quando você der o play.");
  assert.equal(await conta(16, 20, [noQuarto, { ...SALA, ...NA_HBO }]), "15 min de 2h35. Marco sozinho daqui a 1h49.");
  assert.equal(await conta(21, 22, [{ ...QUARTO, ligada: false }, { ...SALA, erro: "sem resposta" }]), "15 min de 2h35. Marco sozinho daqui a 1h49.");
  assert.equal(await conta(23, 23, [{ ...QUARTO, ligada: false }, { ...SALA, ...NA_HBO }]), "18 min de 2h35. Marco sozinho daqui a 1h46.");
  // O aplicativo que ninguém conhece só vale na TV em que ela estava.
  assert.equal(await conta(24, 30, [{ ...QUARTO, ligada: true, app: "com.exemplo.jogo" }, { ...SALA, ligada: false }]), "Parado em 19 min. Volto a contar quando a TV estiver na HBO Max.");
  assert.equal(await conta(31, 40, [{ ...QUARTO, ...NA_HBO }, { ...SALA, ligada: false }]), "28 min de 2h35. Marco sozinho daqui a 1h36.");
  // As duas no mesmo streaming: a que ela via antes, se não está em pausa.
  assert.equal(await conta(41, 41, [{ ...SALA, ...NA_HBO }, { ...QUARTO, ...NA_HBO, tocando: true, posicao: 90 * UM_MINUTO }]), "1h30 de 2h35. Marco sozinho daqui a 34 min.");
  assert.equal(await conta(42, 42, [{ ...SALA, ...NA_HBO, tocando: true, posicao: 100 * UM_MINUTO }, { ...QUARTO, ...NA_HBO, tocando: false, posicao: 90 * UM_MINUTO }]), "1h40 de 2h35. Marco sozinho daqui a 24 min.");
  assert.equal(await conta(43, 43, [{ ...SALA, erro: "sem resposta" }, { ...QUARTO, ...NA_HBO, tocando: true, posicao: 110 * UM_MINUTO }]), "1h50 de 2h35. Marco sozinho daqui a 14 min.");
});

test("no começo, a TV que está no streaming certo ou diz o nome do filme passa na frente das outras", async () => {
  await foiVer(DUNA);
  const jogo = { ...QUARTO, ligada: true, app: "com.exemplo.jogo" };
  const dizeres = async (minuto, ...tvs) => (await olhar(minuto, tvs)).fixo.texto;
  assert.equal(await dizeres(0, { ...SALA, erro: "outro-wifi" }, { ...QUARTO, erro: "sem resposta" }), "Não achei a TV no Wi-Fi. Ela está ligada?");
  assert.equal(await dizeres(1, { ...QUARTO, erro: "sem resposta" }, { ...SALA, ligada: false }), "Esperando a TV entrar na HBO Max.");
  assert.equal(await dizeres(2, jogo, { ...SALA, ...NA_HBO, tocando: true, posicao: 60 * UM_MINUTO }), "1h de 2h35. Marco sozinho daqui a 1h04.");
  assert.equal(await dizeres(3, jogo, { ...SALA, ...NA_HBO, tocando: false, posicao: 60 * UM_MINUTO }), "Parado em 1h01. Volto a contar quando você der o play.");

  await foiVer(DUNA, { em: 10 });
  assert.equal(await dizeres(10, { ...QUARTO, ...NA_HBO }, { ...SALA, ...tocando(NA_HBO, "Duna", 90, 155) }), "1h30 de 2h35. Marco sozinho daqui a 34 min.");
});

test("sem ninguém avisar, qualquer uma das TVs pode dizer o que está na lista; no meio de um título, a outra só depois de um tempo sem ele", async () => {
  await porNaLista(DUNA, { ...DUNA, id: "filme-120", tmdb: 120, titulo: "O Senhor dos Anéis", original: "The Lord of the Rings", duracao: 158, onde: { assinatura: [NETFLIX] } });
  const noQuarto = (m) => ({ ...QUARTO, ...tocando(NA_NETFLIX, "O Senhor dos Anéis", m, 158) });
  const naSala = (m) => ({ ...SALA, ...tocando(NA_HBO, "Duna", m, 155) });
  const titulo = async (...olhadas) => (await acompanhar(...olhadas)).fixo.titulo;
  assert.equal(await titulo(0, 5, (m) => [{ ...QUARTO, ...NA_NETFLIX }, naSala(m)]), "Duna na TV");
  assert.equal(await titulo(6, 20, (m) => [noQuarto(m), naSala(m)]), "Duna na TV");
  assert.equal(await titulo(21, 30, (m) => [{ ...SALA, ...NO_INICIO }, noQuarto(m)]), "Duna na TV", "quem saiu do filme por um minuto não trocou de filme");
  assert.equal(await titulo(31, 31, (m) => [{ ...SALA, ...NO_INICIO }, noQuarto(m)]), "O Senhor dos Anéis na TV");
});
