/** A lista que o servidor confere todo dia, com o app fechado: quem é perguntado e quando, o que fica guardado e o aviso do que chegou. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { tituloConferido } from "../publico/js/titulo.js";
import { fonteTmdb } from "../publico/js/tmdb.js";
import { montar } from "../servidor/index.js";
import { aparelhoDeMentira } from "./avisos_de_mentira.mjs";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { haDias, responderTmdb } from "./tmdb_de_mentira.mjs";

const APP = "https://app.exemplo.invalid";
const HBO = { s: "hbomax", nome: "HBO Max" };
const NETFLIX = { s: "netflix", nome: "Netflix" };
const CLARO = { s: "claro", nome: "Claro tv+" };
const PAGINA_DA_HBO = "https://play.hbomax.com/movie/0b5f1c9a-11d2-4c6f-9d57-6a1c2b3d4e5f";
const PAGINA_DO_CLARO = "https://www.clarotvmais.com.br/filme/interestelar/3608000";
const [DUNA, BARBIE, INTERESTELAR, ORIGEM, CHIHIRO] = [438631, 346698, 157336, 27205, 129];
const [DARK, FLEABAG, SUCCESSION, RUPTURA, SEMANAL] = [70523, 67070, 76331, 95396, 900008];

const servidor = montar({});
let ambiente;
let dono;
let celular;
/** Os avisos que chegaram ao celular. */
let chegaram;
/** Os títulos de que o servidor pediu a ficha ao TMDB, na ordem. */
let perguntados;
/** O que o TMDB diz de cada título, no lugar do de sempre: {número: {8: [assinatura], 9: [aluguel], noAr}}. */
let mudar;
/** Os números que o TMDB e o serviço de avisos respondem no lugar da resposta certa, um por pedido, e o que acontece antes dela. */
let recusas;
let antesDeResponder;

beforeEach(async (t) => {
  ambiente = { BANCO: bancoDeMentira(), TMDB: "https://tmdb.exemplo.invalid/tmdb" };
  celular = aparelhoDeMentira("https://empurra.exemplo.invalid/um");
  [chegaram, perguntados, mudar, recusas, antesDeResponder] = [[], [], {}, { tmdb: [], avisos: [] }, () => {}];
  t.mock.method(console, "error", () => {});
  t.mock.method(globalThis, "fetch", async (endereco, { body } = {}) => {
    const url = new URL(endereco);
    const doTmdb = url.hostname === "tmdb.exemplo.invalid";
    if (doTmdb && url.searchParams.get("append_to_response")?.startsWith("watch/providers")) perguntados.push(Number(url.pathname.split("/").pop()));
    const recusa = recusas[doTmdb ? "tmdb" : "avisos"].shift();
    if (recusa) return new Response("{}", { status: recusa });
    await antesDeResponder();
    if (doTmdb) {
      const [status, dados] = responderTmdb(url, { mudar });
      return new Response(JSON.stringify(dados), { status });
    }
    chegaram.push(celular.abrir(Buffer.from(body)));
    return new Response(null, { status: 201 });
  });
  const pedir = async (metodo, caminho, corpo, cookie = "") => {
    const resposta = await servidor.fetch(new Request(`${APP}/api/${caminho}`, { method: metodo, headers: { "content-type": "application/json", cookie }, body: corpo && JSON.stringify(corpo) }), ambiente);
    return { cookie: resposta.headers.get("set-cookie")?.split(";")[0], dados: await resposta.json() };
  };
  const { cookie } = await pedir("POST", "comecar", { senha: "pipoca doce" });
  dono = async (metodo, caminho, corpo) => (await pedir(metodo, caminho, corpo, cookie)).dados;
  await dono("PUT", "chave", { chave: "chave-de-mentira-para-o-teste" });
  await dono("GET", "avisos");
  await dono("PUT", "avisos/celular", { inscricao: celular.inscricao, quer: true });
  await trocar(1, { id: "ajustes/geral", dados: { meus: ["hbomax", "netflix", "claro"] } });
});

/** Uma hora de Brasília, num dia contado a partir da semana que vem: uma conta que o app mudou hoje já ficou para trás. */
const as = (hora, dia = 0) => Date.parse(`${haDias(-7 - dia)}T${hora}:00-03:00`);
const trocar = (mudou, ...itens) => dono("POST", "trocar", { desde: 0, mudancas: itens.map((i) => ({ ...i, mudou })) });
const guardar = (...titulos) => trocar(1, ...titulos.map((t) => ({ id: `titulos/${t.id}`, dados: tituloConferido(t) })));
const daLista = async (id) => (await trocar(1)).itens.find((i) => i.id === `titulos/${id}`);
/** O que não deu certo numa batida, como foi ao registro. */
const queixas = () => console.error.mock.calls.map(({ arguments: [queixa] }) => queixa).filter((queixa) => /não conferid/.test(queixa));
/** As batidas do relógio, uma por minuto, a partir de uma hora. */
async function bater(vezes, hora, dia) {
  for (let i = 0; i < vezes; i++) await servidor.scheduled({ scheduledTime: as(hora, dia) + i * 60_000 }, ambiente);
}

const filme = (tmdb, titulo, resto) => ({ id: `filme-${tmdb}`, tmdb, tipo: "filme", titulo, estado: "quero", adicionado: 1, completo: true, ondeEm: as("23:00", -1), onde: { assinatura: [HBO] }, ...resto });
const nenhum = { onde: { aluguel: [{ s: "apple", nome: "Apple TV" }] } };
/** Nos streamings da pessoa: o número de cada um no TMDB. */
const NA = { hbo: { 8: [1899] }, netflix: { 8: [8] }, claro: { 8: [484] }, prime: { 8: [119] } };

test("das três da manhã em diante, um título por batida, o que está há mais tempo sem conferência na frente, e cada um uma vez por dia", async () => {
  await guardar(
    filme(DUNA, "Duna", { ondeEm: as("20:00", -2) }),
    filme(BARBIE, "Barbie", { ondeEm: as("09:00", -3) }),
    filme(INTERESTELAR, "Interestelar", { estado: "visto" }),
    filme(ORIGEM, "A Origem", { ondeEm: as("01:10") }),
    filme(CHIHIRO, "A Viagem de Chihiro", { completo: undefined, ondeEm: undefined }),
    filme(undefined, "Do caderno", { id: "manual-do-caderno" }),
  );
  await bater(1, "00:00");
  await bater(1, "02:59");
  assert.deepEqual(perguntados, [], "de madrugada, ele espera as três");
  await bater(7, "03:00");
  assert.deepEqual(perguntados, [CHIHIRO, BARBIE, DUNA, INTERESTELAR], "fora o que o app já conferiu hoje e o cadastrado à mão");
  assert.equal((await daLista(`filme-${BARBIE}`)).dados.ondeEm, as("03:02"));
  await bater(3, "15:00");
  assert.equal(perguntados.length, 4);
  await bater(7, "03:00", 1);
  assert.deepEqual(perguntados.slice(4), [ORIGEM, CHIHIRO, BARBIE, DUNA, INTERESTELAR], "no dia seguinte, todos de novo");
  assert.deepEqual(queixas(), []);
});

test("a ficha de antes de o app mudar a conta de um dado dela é refeita, mesmo a de hoje", async () => {
  const mudou = fonteTmdb().fichasDesde;
  await guardar(filme(DUNA, "Duna", { ondeEm: mudou - 1 }), filme(BARBIE, "Barbie", { ondeEm: mudou }));
  for (const minuto of [1, 2, 3]) await servidor.scheduled({ scheduledTime: mudou + minuto * 60_000 }, ambiente);
  assert.deepEqual(perguntados, [DUNA]);
});

test("o título de ficha conhecida custa uma pergunta só ao TMDB; a duração que falta é mais uma", async () => {
  await guardar(filme(DUNA, "Duna", { duracao: 150, nota: 1 }), filme(ORIGEM, "A Origem", { ondeEm: as("23:30", -1) }));
  const quantas = [];
  // A primeira batida só monta a fila do dia.
  await bater(1, "03:00");
  for (const hora of ["03:01", "03:02"]) {
    fetch.mock.resetCalls();
    await bater(1, hora);
    quantas.push(fetch.mock.callCount());
  }
  const ficaram = await Promise.all([DUNA, ORIGEM].map((n) => daLista(`filme-${n}`)));
  assert.deepEqual([quantas, ficaram.map(({ dados }) => dados.duracao), ficaram[0].dados.nota > 1], [[1, 2], [150, 148], true]);
});

test("a ficha nova troca o que o TMDB conta, e fica o que é da pessoa e o que só se soube por outro caminho", async () => {
  const noClaro = { ...CLARO, pede: "HBO", link: PAGINA_DO_CLARO };
  const naPluto = { s: "pluto", nome: "Pluto TV", link: "https://pluto.tv/br/on-demand/movies/64f0a1b2c3d4e5f6a7b8c9d0/details" };
  const sequencia = { antes: [{ id: `filme-${BARBIE}` }, { id: "filme-7", titulo: "De fora" }], em: 5 };
  await guardar(filme(DUNA, "O nome de antes", { onde: { assinatura: [{ ...HBO, link: PAGINA_DA_HBO }, NETFLIX, noClaro] }, deGraca: [naPluto], topicos: ["Ficção"], sequencia, foraDeOrdem: true }));
  mudar[DUNA] = { 8: [1899, 484], 9: [2] };
  await bater(2, "03:00");
  const { dados } = await daLista(`filme-${DUNA}`);
  assert.deepEqual([dados.titulo, dados.duracao, dados.estreia], ["Duna", 155, "2021-09-16"]);
  assert.deepEqual(dados.onde.assinatura.map(({ s, link, pede }) => [s, link, pede]), [["claro", PAGINA_DO_CLARO, "HBO"], ["hbomax", PAGINA_DA_HBO, undefined]], "o streaming de que ele saiu some");
  assert.deepEqual([dados.onde.aluguel.map((s) => s.s), dados.deGraca.map((s) => s.s)], [["apple"], ["pluto"]]);
  assert.deepEqual([dados.topicos, dados.sequencia, dados.foraDeOrdem, dados.adicionado], [["Ficção"], sequencia, true, 1]);
  assert.equal(dados.chegou, undefined, "já estava na HBO Max e no Claro");
});

test("os episódios da série ficam para a conferência das dez, que é quem avisa do que saiu", async () => {
  const serie = (tmdb, resto) => ({ ...filme(tmdb, "Série"), id: `serie-${tmdb}`, tipo: "serie", porTemporada: [[1, 2]], vistos: { 1: "1-2" }, ...resto });
  const comTres = { noAr: { porTemporada: [8], ultimo: [1, 3], proximo: null } };
  // O TMDB ainda anuncia como o próximo um episódio de dias atrás.
  const comDoisEUmPelaData = { noAr: { porTemporada: [8], ultimo: [1, 2], proximo: haDias(-3) } };
  await guardar(serie(SEMANAL), serie(DARK, { estado: "visto", terminou: true }), serie(FLEABAG, { terminou: true, vistos: undefined }), serie(RUPTURA), serie(SUCCESSION, { porTemporada: undefined, completo: undefined, ondeEm: undefined, vistos: undefined }));
  [mudar[SEMANAL], mudar[DARK], mudar[SUCCESSION]] = [comTres, comTres, comDoisEUmPelaData];
  await bater(7, "03:00");
  const comoFicou = async (tmdb) => {
    const { dados } = await daLista(`serie-${tmdb}`);
    return [dados.estado, dados.porTemporada, Boolean(dados.terminou)];
  };
  assert.deepEqual(await comoFicou(SEMANAL), ["quero", [[1, 2]], false], "a que está no ar");
  assert.deepEqual(await comoFicou(DARK), ["quero", [[1, 2]], false], "a que tinha acabado e voltou sai de Já vi");
  assert.deepEqual(await comoFicou(FLEABAG), ["quero", [[1, 9], [2, 9]], true], "a que acabou, e a das dez não olha");
  assert.deepEqual(await comoFicou(SUCCESSION), ["quero", [[1, 3]], false], "a que ainda não tinha ficha, pelo dia de hoje");
  assert.deepEqual(await comoFicou(RUPTURA), ["quero", [[1, 2]], false], "a que acabou com episódio que a pessoa ainda não sabe");
  await bater(5, "10:00");
  assert.deepEqual([await comoFicou(SEMANAL), await comoFicou(DARK)], [["quero", [[1, 3]], false], ["quero", [[1, 3]], false]]);
  assert.deepEqual(chegaram.map((a) => a.titulo).sort(), ["Saiu episódio novo de Dark", "Saiu episódio novo de Toda Sexta", "Saíram 16 episódios novos de Ruptura"]);
  assert.deepEqual(await comoFicou(RUPTURA), ["quero", [[1, 9], [2, 9]], true]);
});

test("o que a pessoa fez enquanto o TMDB respondia vale mais", async () => {
  await guardar(filme(DUNA, "Duna"));
  antesDeResponder = () => trocar(as("03:01"), { id: `titulos/filme-${DUNA}`, dados: tituloConferido(filme(DUNA, "Duna", { estado: "visto" })) });
  await bater(2, "03:00");
  const { dados } = await daLista(`filme-${DUNA}`);
  assert.deepEqual([perguntados, dados.estado, dados.ondeEm], [[DUNA], "visto", as("23:00", -1)]);
});

test("o que ela tirou da lista depois das três não é mais conferido", async () => {
  await guardar(filme(DUNA, "Duna"));
  await bater(1, "03:00");
  await trocar(2, { id: `titulos/filme-${DUNA}`, dados: null });
  await bater(2, "03:01");
  assert.deepEqual([perguntados, (await daLista(`filme-${DUNA}`)).dados, queixas()], [[], null, []]);
});

test("o título que o TMDB não respondeu não segura os outros e é o primeiro do dia seguinte", async () => {
  await guardar(filme(DUNA, "Duna", { ondeEm: as("20:00", -2) }), filme(BARBIE, "Barbie"));
  recusas.tmdb = [500];
  await bater(4, "03:00");
  assert.deepEqual(perguntados, [DUNA, BARBIE]);
  await bater(4, "03:00", 1);
  assert.deepEqual(perguntados.slice(2), [DUNA, BARBIE]);
});

test("o que chegou vai num aviso só, às dez da manhã, e o toque abre a ficha", async () => {
  await guardar(filme(DUNA, "Duna", nenhum), filme(BARBIE, "Barbie", nenhum), filme(ORIGEM, "A Origem", { onde: { assinatura: [NETFLIX] } }));
  // O Prime não é dela, e o que ela já podia ver na Netflix não é notícia.
  [mudar[DUNA], mudar[BARBIE], mudar[ORIGEM]] = [NA.hbo, NA.prime, { 8: [8, 1899] }];
  await bater(6, "03:00");
  await bater(1, "09:59");
  assert.deepEqual(chegaram, [], "antes das dez, ninguém é acordado");
  // Sem o serviço de avisos, ele vai na batida seguinte.
  recusas.avisos = [503];
  await bater(4, "10:00");
  assert.deepEqual(chegaram, [{
    titulo: "Chegou na HBO Max: Duna",
    body: "Está na sua lista. Toque para abrir.",
    image: `https://image.tmdb.org/t/p/w780/fundo${DUNA}.jpg`,
    tag: `filme-${DUNA}`,
    renotify: true,
    data: { id: `filme-${DUNA}` },
  }]);
  assert.deepEqual((await daLista(`filme-${DUNA}`)).dados.chegou.s, "hbomax", "e a fita do app diz o mesmo");
  await bater(6, "03:00", 1);
  await bater(2, "10:00", 1);
  assert.equal(chegaram.length, 1, "no dia seguinte ele já estava lá");
});

test("vários que chegaram no mesmo dia vão juntos, por streaming", async () => {
  const nomes = { [DUNA]: "Duna", [BARBIE]: "Barbie", [ORIGEM]: "A Origem", 496243: "Parasita", 598: "Cidade de Deus" };
  await guardar(...Object.entries(nomes).map(([id, nome], i) => filme(Number(id), nome, { ...nenhum, ondeEm: as("20:00", -2) + i })), filme(DARK, "Dark", { ...nenhum, id: `serie-${DARK}`, tipo: "serie", terminou: true }));
  for (const id of Object.keys(nomes)) mudar[id] = NA.hbo;
  await bater(7, "03:00");
  await bater(1, "10:00");
  const [{ titulo, body, tag, data }] = chegaram;
  assert.deepEqual([titulo, tag, data], ["Chegaram 6 títulos da sua lista", "chegaram", {}]);
  const [naHbo, naNetflix] = body.split(/(?<=\.) /);
  assert.match(naHbo, /^Na HBO Max: (?:Duna|Barbie|A Origem|Parasita|Cidade de Deus), (?:[^,]+), (?:[^,]+) e mais 2\.$/);
  assert.equal(naNetflix, "Na Netflix: Dark.");
});

test("três cabem no aviso, sem mais nenhum", async () => {
  await guardar(filme(DUNA, "Duna", nenhum), filme(BARBIE, "Barbie", nenhum), filme(ORIGEM, "A Origem", nenhum));
  for (const id of [DUNA, BARBIE, ORIGEM]) mudar[id] = NA.hbo;
  await bater(4, "03:00");
  await bater(1, "10:00");
  assert.match(chegaram[0].body, /^Na HBO Max: [^,]+, [^,]+ e [^,]+\.$/);
  assert.doesNotMatch(chegaram[0].body, /mais/);
});

test("o que ela viu antes das dez não é mais notícia", async () => {
  await guardar(filme(DUNA, "Duna", nenhum));
  mudar[DUNA] = NA.hbo;
  await bater(2, "03:00");
  const { dados, mudou } = await daLista(`filme-${DUNA}`);
  await trocar(mudou + 1, { id: `titulos/filme-${DUNA}`, dados: { ...dados, estado: "visto" } });
  await bater(2, "10:00");
  assert.deepEqual(chegaram, []);
});

test("da série que ainda não tinha episódio nenhum, quem avisa é o primeiro deles", async () => {
  const serie = (tmdb, nome) => filme(tmdb, nome, { ...nenhum, id: `serie-${tmdb}`, tipo: "serie", porTemporada: [] });
  await guardar(serie(SEMANAL, "Toda Sexta"), serie(DARK, "Dark"));
  const estreia = (dia) => ({ ...NA.netflix, 4: haDias(dia), noAr: { porTemporada: [8], ultimo: [1, 1], proximo: null } });
  [mudar[SEMANAL], mudar[DARK]] = [estreia(-7), estreia(-6)];
  await bater(3, "03:00");
  await bater(5, "10:00");
  assert.deepEqual(chegaram.map((a) => a.titulo).sort(), ["Estreou Dark", "Hoje estreia Toda Sexta"]);
  assert.deepEqual(queixas(), []);
});

test("do Claro, o aviso só fala do que vem no plano, e do que a pessoa ainda quer ver", async () => {
  await guardar(filme(DUNA, "Duna", nenhum), filme(BARBIE, "Barbie", nenhum), filme(ORIGEM, "A Origem", nenhum), filme(INTERESTELAR, "Interestelar", nenhum));
  for (const id of [DUNA, BARBIE, ORIGEM]) mudar[id] = NA.claro;
  mudar[INTERESTELAR] = NA.hbo;
  await bater(5, "03:00");
  const daVez = async (id, mudanca) => {
    const { dados, mudou } = await daLista(`filme-${id}`);
    await trocar(mudou + 1, { id: `titulos/filme-${id}`, dados: { ...dados, ...mudanca } });
  };
  await daVez(DUNA, { onde: { assinatura: [{ ...CLARO, pede: "HBO", link: PAGINA_DO_CLARO }] } });
  await daVez(ORIGEM, { onde: { assinatura: [{ ...CLARO, link: PAGINA_DO_CLARO }] } });
  await daVez(INTERESTELAR, { estado: "visto" });
  await bater(2, "10:00");
  assert.deepEqual(chegaram.map((a) => a.titulo), ["Chegou no Claro tv+: A Origem"], "fora o de canal à parte, o que ninguém sabe se vem no plano e o já visto");
});
