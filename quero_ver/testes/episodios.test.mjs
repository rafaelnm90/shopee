/** As séries episódio por episódio, o próximo de cada uma, e a pergunta de quem volta do streaming. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { ErroDaFonte, diaMarcado, hoje, noMes } from "../publico/js/base.js";
import { criarEpisodioAleatorio } from "../publico/js/episodio_aleatorio.js";
import { andamento, anotar, ateEste, chegouA, comEpisodios, comecou, daTemporada, emDia, numeroDo, paraSortear, pulados, sigla } from "../publico/js/episodios.js";
import { oQueFalta } from "../publico/js/filtros.js";
import * as nucleo from "../publico/js/nucleo.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { esquecer, foiVer, paraPerguntar, vendoEste } from "../publico/js/vendo.js";

const { estado } = nucleo;
const UM_MINUTO = 60_000;
const UM_DIA = 1440 * UM_MINUTO;
const eps = (temporada, ...quais) => quais.map((episodio) => ({ temporada, episodio }));
/** Um episódio aleatório, visto fora da ordem da série. */
const solto = (temporada, episodio) => ({ temporada, episodio, solto: true });
const office = { id: "serie-2316", tmdb: 2316, tipo: "serie", titulo: "The Office", duracao: 22, porTemporada: [[1, 6], [2, 4]], terminou: true, completo: true };
const noAr = { ...office, id: "serie-9", tmdb: 9, titulo: "A do momento", terminou: false };
const duna = { id: "filme-438631", tmdb: 438631, tipo: "filme", titulo: "Duna", ano: 2021, duracao: 155, completo: true };
const proximo = (t) => {
  const { proximo: qual } = andamento(t);
  return qual && sigla(t, qual);
};
const naMemoria = (t) => estado.titulos.get(t.id);

let guardados;
beforeEach(() => {
  guardados = new Map();
  estado.titulos = new Map();
  estado.ajustes = { meus: [], nomes: {}, comecou: true };
  estado.fonte = null;
  estado.guarda = { salvar: (t) => guardados.set(t.id, t), apagar: (id) => guardados.delete(id), salvarAjustes() {} };
  esquecer();
});

test("os vistos ficam em faixas, e desmarcar um abre um buraco na faixa dele", () => {
  let vistos = anotar(office, eps(1, 3, 1, 2, 4));
  assert.deepEqual(vistos, { 1: "1-4" });
  vistos = anotar({ ...office, vistos }, [...eps(2, 1, 3), ...eps(1, 6)]);
  assert.deepEqual(vistos, { 1: "1-4,6", 2: "1,3" });
  vistos = anotar({ ...office, vistos }, [...eps(1, 2), ...eps(2, 1, 3)], false);
  assert.deepEqual(vistos, { 1: "1,3-4,6" });
  assert.equal(anotar({ ...office, vistos }, daTemporada(office, 1), false), null);
});

test("o próximo é o que vem depois do último visto; sem nenhum adiante, o primeiro que ficou para trás", () => {
  const com = (vistos) => proximo({ ...office, estado: "quero", vistos });
  assert.equal(com(undefined), "T1 E1");
  assert.equal(com({ 1: "1-3" }), "T1 E4");
  assert.equal(com({ 1: "1-6" }), "T2 E1", "a temporada acabou: vai para a seguinte");
  assert.equal(com({ 1: "1,5" }), "T1 E6", "quem pulou não volta aos que pulou");
  assert.equal(com({ 1: "2-6", 2: "1-4" }), "T1 E1");
  assert.equal(com({ 1: "1-6", 2: "1-4" }), null);
  assert.deepEqual(andamento({ ...office, vistos: { 1: "1-3" } }), { total: 10, vistos: 3, proximo: { temporada: 1, episodio: 4 } });
  assert.deepEqual(andamento({ ...office, estado: "visto" }), { total: 10, vistos: 10, proximo: null }, "em Já vi sem os episódios anotados, foi vista inteira");
  assert.deepEqual(andamento(duna), { total: 0, vistos: 0, proximo: null });
});

test("em dia é ter começado e visto tudo o que saiu", () => {
  assert.equal(emDia({ ...office, vistos: { 1: "1-6", 2: "1-4" } }), true);
  assert.equal(emDia({ ...office, vistos: { 1: "1-6", 2: "1-3" } }), false);
  assert.equal(emDia(office), false);
  assert.equal(emDia({ ...office, porTemporada: undefined, vistos: { 1: "1" } }), false, "sem saber os episódios, não dá para dizer");
  assert.equal(emDia(duna), false);
});

test("até um episódio: quais são, e se a pessoa já chegou lá ou passou dele", () => {
  assert.deepEqual(ateEste(office, { temporada: 2, episodio: 1 }), [...eps(1, 1, 2, 3, 4, 5, 6), ...eps(2, 1)]);
  assert.deepEqual(ateEste(office, { temporada: 9, episodio: 1 }).length, 10, "o que ainda não saiu não conta");
  const chegou = (vistos) => chegouA({ ...office, vistos }, { temporada: 1, episodio: 3 });
  assert.deepEqual([chegou(undefined), chegou({ 1: "1-2" }), chegou({ 1: "3" }), chegou({ 1: "1,5" }), chegou({ 2: "1" })], [false, false, true, true, true]);
  assert.equal(chegouA({ ...office, porTemporada: undefined, vistos: { 1: "1-6" } }, { temporada: 1, episodio: 1 }), false, "sem os episódios, não dá para saber");
});

test("a série que segue contando mostra o número dela, e não a posição na temporada", () => {
  const onePiece = { porTemporada: [[1, 61], [2, 16]], segueContando: true };
  assert.equal(numeroDo(onePiece, { temporada: 2, episodio: 1 }), 62);
  assert.equal(sigla(onePiece, { temporada: 2, episodio: 16 }), "T2 E77");
  assert.equal(sigla({ ...onePiece, segueContando: false }, { temporada: 2, episodio: 16 }), "T2 E16");
});

test("quem pula para a frente deixou os de antes; quem viu o logo antes não pulou nada agora", () => {
  const quais = (vistos, episodio) => pulados({ ...office, vistos }, episodio).map((e) => sigla(office, e));
  const [t1e4] = eps(1, 4);
  assert.deepEqual(quais({ 1: "4" }, t1e4), ["T1 E1", "T1 E2", "T1 E3"]);
  assert.deepEqual(quais({ 1: "1,4" }, t1e4), ["T1 E2", "T1 E3"]);
  assert.deepEqual(quais({ 1: "3-4" }, t1e4), [], "ela já sabia do buraco quando marcou o 3");
  assert.deepEqual(quais({ 1: "1" }, eps(1, 1)[0]), []);
  assert.deepEqual(quais({ 2: "1" }, eps(2, 1)[0]).length, 6, "os da temporada anterior também contam");
});

test("marcar um episódio põe a série na lista, e o último dela leva para Já vi", () => {
  const primeiro = nucleo.marcarEpisodios(office, eps(1, 1));
  assert.deepEqual([primeiro.entrou, primeiro.acabou, primeiro.voltou], [true, false, false]);
  assert.deepEqual([naMemoria(office).estado, naMemoria(office).vistos], ["quero", { 1: "1" }]);
  assert.ok(naMemoria(office).adicionado);

  const ultimos = nucleo.marcarEpisodios(office, [...eps(1, 2, 3, 4, 5, 6), ...eps(2, 1, 2, 3, 4)]);
  assert.deepEqual([ultimos.entrou, ultimos.acabou], [false, true]);
  assert.equal(naMemoria(office).estado, "visto");
  assert.ok(guardados.get(office.id).vistoEm);
  ultimos.desfazer();
  assert.deepEqual([naMemoria(office).estado, naMemoria(office).vistos, naMemoria(office).vistoEm], ["quero", { 1: "1" }, undefined]);
  primeiro.desfazer();
  assert.equal(guardados.size, 0);
});

/* Decisão do Rafael: README.md, o episódio aleatório. */

test("o episódio solto conta como visto e não muda a ordem da série: ela continua de onde a pessoa parou", () => {
  const serie = () => naMemoria(office);
  nucleo.marcarEpisodios(office, [solto(2, 3)]);
  assert.deepEqual([serie().vistos, serie().soltos, proximo(serie()), comecou(serie()), emDia(serie())], [{ 2: "3" }, { 2: "3" }, "T1 E1", false, false]);
  nucleo.marcarEpisodios(office, eps(1, 1, 2));
  const { desfazer } = nucleo.marcarEpisodios(office, [solto(1, 5)]);
  assert.deepEqual([proximo(serie()), andamento(serie()).vistos, comecou(serie())], ["T1 E3", 4, true]);
  nucleo.marcarEpisodios(office, eps(1, 3, 4));
  assert.equal(proximo(serie()), "T1 E6", "o que ela já viu solto não volta");
  desfazer();
  assert.deepEqual([serie().vistos, serie().soltos, proximo(serie())], [{ 1: "1-2", 2: "3" }, { 2: "3" }, "T1 E3"]);
  nucleo.marcarEpisodios(office, [...eps(1, 3, 4, 5, 6), ...eps(2, 1, 2)]);
  assert.equal(proximo(serie()), "T2 E4");
  assert.equal(nucleo.marcarEpisodios(office, [solto(2, 4)]).acabou, true, "o último que faltava, mesmo solto, acaba a série");
  assert.equal(serie().estado, "visto");
});

test("quem vê na ordem o que tinha visto solto passa por ele, e o que já viu na ordem não vira solto", () => {
  const visto = comEpisodios(office, [solto(1, 4)]);
  const naOrdem = comEpisodios(visto, eps(1, 4));
  assert.deepEqual([naOrdem.vistos, naOrdem.soltos, proximo(naOrdem)], [{ 1: "4" }, null, "T1 E5"]);
  const deNovo = comEpisodios(naOrdem, [solto(1, 4), solto(1, 6)]);
  assert.deepEqual([deNovo.vistos, deNovo.soltos, proximo(deNovo)], [{ 1: "4,6" }, { 1: "6" }, "T1 E5"]);
  const desmarcado = comEpisodios(visto, eps(1, 4), false);
  assert.deepEqual([desmarcado.vistos, desmarcado.soltos], [null, null]);
  nucleo.marcarEpisodios(office, [solto(1, 4)]);
  nucleo.marcarVisto(office);
  assert.deepEqual([naMemoria(office).estado, naMemoria(office).soltos], ["visto", undefined], "quem viu tudo não tem mais episódio solto");
  nucleo.adicionar(office);
  assert.deepEqual([naMemoria(office).vistos, naMemoria(office).soltos], [{ 1: "4" }, { 1: "4" }], "e a que volta de Já vi, sem querer, volta como estava");
});

test("o solto não leva a pessoa até ele, não deixa nada para trás e não faz a série passar na frente do que vem antes dela", () => {
  const t = comEpisodios(office, [solto(2, 2)]);
  assert.equal(chegouA(t, { temporada: 1, episodio: 3 }), false);
  assert.deepEqual(pulados(t, solto(2, 2)), []);
  assert.equal(oQueFalta({ ...t, sequencia: { antes: [duna] } }, { achar: () => null }).antes.length, 1);
  assert.deepEqual(paraSortear({ ...t, vistos: { 1: "1-6", 2: "2" } }), [...eps(2, 1), solto(2, 3), solto(2, 4)], "só o que ela ainda não viu, e o próximo dela não é solto");
  assert.deepEqual(paraSortear({ ...office, estado: "visto" }), []);
});

test("o episódio aleatório sai entre os que ela ainda não viu, sem repetir, e abre no streaming dela quando se sabe o endereço", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let pedidos = 0;
  let avisos = 0;
  const deCada = { netflix: "https://www.netflix.com/watch/", disney: "https://www.disneyplus.com/play/" };
  const lugares = (...servicos) => ({ temporada, episodio }) => servicos.map((s) => ({ s, link: `${deCada[s]}pagina`, video: `${deCada[s]}${temporada}0${episodio}`, deGraca: false }));
  const serie = { ...office, vistos: { 1: "1-6" } };
  estado.fonte = { enderecosDosEpisodios: async () => (pedidos++, lugares("disney", "netflix")) };
  const doAcaso = criarEpisodioAleatorio(() => avisos++);
  assert.equal(doAcaso.qual(), null);
  const sairam = new Set();
  for (let i = 0; i < 4; i++) {
    doAcaso.tirar(serie);
    doAcaso.procurar();
    const { temporada, episodio, solto: fora = false } = doAcaso.qual();
    assert.deepEqual([temporada, fora, doAcaso.ondeAbre("netflix")], [2, episodio !== 1, null]);
    sairam.add(episodio);
  }
  assert.equal(sairam.size, 4, "saem os quatro antes de um repetir");
  t.mock.timers.tick(2400);
  await new Promise(setImmediate);
  assert.equal(pedidos, 0, "quem sorteia de novo logo não gasta a cota dos links");
  t.mock.timers.tick(200);
  await new Promise(setImmediate);
  assert.deepEqual([pedidos, avisos, doAcaso.semEndereco()], [1, 1, true], "e só se pergunta pelo que ficou na tela");
  const { temporada, episodio } = doAcaso.qual();
  assert.deepEqual(doAcaso.ondeAbre("netflix"), { s: "netflix", nome: "Netflix", caminho: { href: `https://www.netflix.com/watch/${temporada}0${episodio}`, como: "episodio" } });
  estado.ajustes.meus = ["disney"];
  assert.equal(doAcaso.ondeAbre("netflix").s, "disney", "sem ele onde ela ia ver, noutro dela");
  estado.ajustes.meus = ["hbomax"];
  assert.equal(doAcaso.ondeAbre("hbomax"), null);

  // Já se sabe onde os dela abrem: não se pergunta de novo, e só sai o que abre.
  estado.ajustes.meus = [];
  const so = (este) => async () => (e) => (e.episodio === este ? lugares("netflix")(e) : []);
  const outra = { ...serie, id: "serie-5", tmdb: 5 };
  estado.fonte.enderecosDosEpisodios = so(3);
  doAcaso.tirar(outra);
  const procura = doAcaso.procurar();
  t.mock.timers.tick(2600);
  await procura;
  for (let i = 0; i < 5; i++) {
    doAcaso.tirar(outra);
    assert.deepEqual([doAcaso.qual(), doAcaso.ondeAbre("netflix").caminho.href], [solto(2, 3), "https://www.netflix.com/watch/203"]);
  }
  // O endereço de outro site não serve, e a falha deixa perguntar de novo na próxima vez.
  estado.fonte.enderecosDosEpisodios = async () => () => [{ s: "netflix", link: "https://exemplo.invalid/title/1", video: null, deGraca: false }];
  const deFora = { ...serie, id: "serie-6", tmdb: 6 };
  doAcaso.tirar(deFora);
  const outraProcura = doAcaso.procurar();
  t.mock.timers.tick(2600);
  await outraProcura;
  assert.equal(doAcaso.ondeAbre("netflix"), null);
  doAcaso.tirar({ ...office, porTemporada: undefined });
  assert.equal(doAcaso.qual(), null, "a série de que não se sabem os episódios");
});

test("a que está no ar não acaba: fica na lista, em dia, até sair outro episódio", () => {
  const { acabou } = nucleo.marcarEpisodios(noAr, [...daTemporada(noAr, 1), ...daTemporada(noAr, 2)]);
  assert.equal(acabou, false);
  assert.equal(naMemoria(noAr).estado, "quero");
  assert.ok(emDia(naMemoria(noAr)));
  assert.equal(proximo(nucleo.juntarFicha(naMemoria(noAr), { ...noAr, porTemporada: [[1, 6], [2, 5]] }, [])), "T2 E5");
});

test("desmarcar um episódio da que está em Já vi traz a série de volta para a lista", () => {
  nucleo.marcarVisto(office);
  assert.deepEqual(naMemoria(office).vistos, { 1: "1-6", 2: "1-4" });
  const { voltou } = nucleo.marcarEpisodios(office, eps(2, 4), false);
  assert.equal(voltou, true);
  assert.deepEqual([naMemoria(office).estado, proximo(naMemoria(office))], ["quero", "T2 E4"]);
});

test("a série que volta de Já vi recomeça; a mandada para lá sem querer volta a onde estava", () => {
  estado.titulos.set(office.id, tituloConferido({ ...office, estado: "visto", vistoEm: 5, vistos: { 1: "1-6", 2: "1-4" } }));
  nucleo.adicionar(office);
  assert.deepEqual([naMemoria(office).estado, proximo(naMemoria(office))], ["quero", "T1 E1"], "ver de novo é do começo");

  nucleo.marcarEpisodios(office, eps(1, 1, 2));
  nucleo.marcarVisto(office);
  assert.equal(proximo(naMemoria(office)), null);
  nucleo.adicionar(office);
  assert.equal(proximo(naMemoria(office)), "T1 E3");
});

test("o Já vi tudo da série que ainda pode ter outro episódio a deixa na lista, em dia, e de novo ele desmarca", () => {
  nucleo.marcarEpisodios(noAr, eps(1, 1, 2));
  const desfazer = nucleo.marcarVisto(noAr);
  const emDiaAgora = naMemoria(noAr);
  assert.deepEqual([emDiaAgora.estado, emDiaAgora.vistos, emDiaAgora.vistoEm, emDia(emDiaAgora)], ["quero", { 1: "1-6", 2: "1-4" }, undefined, true]);
  nucleo.adicionar(noAr);
  assert.equal(proximo(naMemoria(noAr)), "T1 E3", "ela volta a onde a pessoa estava");
  desfazer();
  assert.equal(proximo(naMemoria(noAr)), "T1 E3");

  // Marcada antes de se saber os episódios, a série só ganha o lugar dela quando a ficha chega.
  const semEpisodios = { ...noAr, id: "serie-10", tmdb: 10, titulo: "Outra", porTemporada: undefined, terminou: undefined };
  nucleo.marcarVisto(semEpisodios);
  assert.equal(naMemoria(semEpisodios).estado, "visto");
  assert.equal(nucleo.juntarFicha(naMemoria(semEpisodios), noAr, []).estado, "quero");
  assert.equal(nucleo.juntarFicha(naMemoria(semEpisodios), office, []).estado, "visto");
});

test("a que está em Já vi volta para a lista quando se sabe de outro episódio, e segue dele", () => {
  const emJaVi = tituloConferido({ ...noAr, estado: "visto", vistoEm: 5, vistos: { 1: "1-6", 2: "1-4" } });
  const acabada = nucleo.juntarFicha(emJaVi, { ...noAr, terminou: true }, []);
  assert.deepEqual([acabada.estado, acabada.vistoEm], ["visto", 5], "a que acabou fica lá");
  const comNovo = nucleo.juntarFicha(emJaVi, { ...noAr, porTemporada: [[1, 6], [2, 5]] }, []);
  assert.deepEqual([comNovo.estado, comNovo.vistoEm, proximo(comNovo)], ["quero", null, "T2 E5"]);
  // O último de todos, já no dia em que ele sai, leva a série de volta para Já vi.
  const oUltimo = nucleo.juntarFicha(emJaVi, { ...noAr, porTemporada: [[1, 6], [2, 5]], terminou: true }, []);
  assert.deepEqual([oUltimo.estado, proximo(oUltimo)], ["quero", "T2 E5"]);
  estado.titulos.set(noAr.id, oUltimo);
  assert.equal(nucleo.marcarEpisodios(oUltimo, eps(2, 5)).acabou, true);
  assert.equal(naMemoria(noAr).estado, "visto");
});

test("a ficha nova não mexe nos vistos, tira a data que passou e acerta a série que acabou", () => {
  const noMeio = tituloConferido({ ...noAr, estado: "quero", vistos: { 1: "1-3" }, proximoEm: "2026-01-05" });
  const depois = nucleo.juntarFicha(noMeio, { ...noAr, proximoEm: null }, []);
  assert.deepEqual([depois.vistos, depois.proximoEm], [{ 1: "1-3" }, null]);
  assert.equal(nucleo.juntarFicha(noMeio, { titulo: "A do momento" }, []).proximoEm, "2026-01-05", "a resposta sem essa parte não apaga a data");

  const semEpisodios = tituloConferido({ ...noAr, porTemporada: undefined, estado: "visto", vistoEm: 5 });
  assert.deepEqual(nucleo.juntarFicha(semEpisodios, noAr, []).vistos, { 1: "1-6", 2: "1-4" }, "a que já estava em Já vi foi vista até onde ela vai hoje");

  const vistaAteOFim = tituloConferido({ ...noAr, estado: "quero", vistos: { 1: "1-6", 2: "1-4" } });
  const acabou = nucleo.juntarFicha(vistaAteOFim, { ...noAr, terminou: true }, [], 500);
  assert.deepEqual([acabou.estado, acabou.vistoEm], ["visto", 500]);
});

test("a série sem os episódios ou com um marcado para hoje é conferida mesmo que já tenha sido hoje", async () => {
  const agora = Date.now();
  const pedidas = [];
  estado.fonte = { automatica: true, detalhar: async (t) => (pedidas.push(t.id), { ...t, porTemporada: t.porTemporada || [[1, 6]], proximoEm: null }) };
  const conferida = { ...office, estado: "quero", completo: true, ondeEm: agora };
  for (const [id, campos] of [["serie-1", {}], ["serie-2", { porTemporada: undefined }], ["serie-3", { proximoEm: "2020-01-01" }], ["serie-4", { proximoEm: "2099-01-01" }]])
    estado.titulos.set(id, tituloConferido({ ...conferida, ...campos, id }));
  await nucleo.conferirOnde(agora);
  assert.deepEqual(pedidas.sort(), ["serie-2", "serie-3"]);
  await nucleo.conferirOnde(agora);
  assert.equal(pedidas.length, 2, "conferidas, não são pedidas de novo");
});

test("os nomes da temporada são pedidos uma vez, avisam quando chegam e, com episódio novo, são pedidos de novo", async () => {
  const pedidas = [];
  let avisos = 0;
  const parar = nucleo.ouvir(() => avisos++);
  const daVez = { ...noAr, id: "serie-77", tmdb: 77 };
  estado.fonte = { temporada: async (t, qual) => (pedidas.push(qual), [{ nome: "Piloto", minutos: 24, estreia: "2005-03-24" }]) };
  assert.equal(nucleo.temporadaDe(daVez, 1), null, "quem pergunta não espera");
  assert.equal(nucleo.temporadaDe(daVez, 1), null);
  await new Promise(setImmediate);
  assert.equal(nucleo.temporadaDe(daVez, 1)[0].nome, "Piloto");
  assert.deepEqual([pedidas, avisos], [[1], 1]);
  nucleo.temporadaDe({ ...daVez, porTemporada: [[1, 7]] }, 1);
  assert.deepEqual(pedidas, [1, 1]);
  parar();
  estado.fonte = { temporada: async () => (pedidas.push("falhou"), Promise.reject(new ErroDaFonte("rede"))) };
  const semResposta = { ...daVez, id: "serie-78" };
  nucleo.temporadaDe(semResposta, 1);
  await new Promise(setImmediate);
  assert.equal(nucleo.temporadaDe(semResposta, 1), null);
  assert.equal(pedidas.filter((p) => p === "falhou").length, 1, "sem resposta, espera antes de pedir de novo");
  estado.fonte = {};
  assert.equal(nucleo.temporadaDe(daVez, 1), null, "a fonte que não tem os episódios");
});

test("os episódios guardados entram conferidos", () => {
  const t = (campos) => tituloConferido({ ...office, ...campos });
  assert.deepEqual(t({ vistos: { 1: "1-3,5", 2: "torto", x: "1", 3: 4 } }).vistos, { 1: "1-3,5" });
  assert.equal(t({ vistos: { 1: "" } }).vistos, undefined);
  assert.equal(t({ vistos: "1-3" }).vistos, undefined);
  assert.deepEqual(t({ soltos: { 1: "2", 2: "torto" } }).soltos, { 1: "2" });
  assert.deepEqual(t({ porTemporada: [[1, 6], [2, 0], ["3", 4], [4], null, [5, 10]] }).porTemporada, [[1, 6], [5, 10]]);
  assert.equal(t({ proximoEm: "amanhã" }).proximoEm, undefined);
});

test("o dia do próximo episódio leva o ano só quando está longe", () => {
  const natal = new Date("2026-12-25T12:00:00").getTime();
  assert.equal(diaMarcado("2027-01-07", natal), "07/01");
  assert.equal(diaMarcado("2027-09-01", natal), "01/09/2027");
  const ano = Number(hoje().slice(0, 4));
  assert.deepEqual([noMes(`${ano}-03-10`), noMes(`${ano + 1}-01-01`)], ["em março", `em ${ano + 1}`]);
});

/* Decisão do Rafael: README.md, marcar o que foi visto. */

test("na volta do filme, só pergunta depois de 80% do tempo dele, e por uma semana", () => {
  nucleo.adicionar(duna);
  const em = 1_000_000_000_000;
  assert.equal(paraPerguntar(em), null);
  foiVer(duna, { agora: em });
  assert.equal(paraPerguntar(em + 123 * UM_MINUTO), null);
  assert.deepEqual([paraPerguntar(em + 124 * UM_MINUTO).t.id, paraPerguntar(em + 6 * UM_DIA).episodios], [duna.id, []]);
  assert.equal(paraPerguntar(em + 8 * UM_DIA), null);
  assert.equal(paraPerguntar(em + 124 * UM_MINUTO), null, "passada a semana, ela esquece");
  foiVer(duna, { agora: em });
  nucleo.marcarVisto(duna);
  assert.equal(paraPerguntar(em + UM_DIA), null, "a pessoa já marcou por conta própria");
  foiVer(duna, { agora: em });
  assert.equal(paraPerguntar(em + UM_DIA), null, "rever o que já está em Já vi não tem o que marcar");
});

test("quem para no meio e abre o mesmo de novo segue contando do primeiro toque; o que já deu o tempo começa outra vez", () => {
  const em = 1_000_000_000_000;
  foiVer(duna, { agora: em });
  foiVer(duna, { agora: em + 60 * UM_MINUTO });
  assert.ok(paraPerguntar(em + 130 * UM_MINUTO));
  foiVer(duna, { agora: em + 130 * UM_MINUTO });
  assert.equal(paraPerguntar(em + 140 * UM_MINUTO), null);
  assert.ok(paraPerguntar(em + 260 * UM_MINUTO));
  foiVer({ ...duna, id: "filme-2", tmdb: 2, titulo: "Outro" }, { agora: em + 130 * UM_MINUTO });
  assert.equal(paraPerguntar(em + 260 * UM_MINUTO).t.titulo, "Outro", "vale o último que a pessoa abriu");
});

test("na volta da série, pergunta do episódio da vez e dos seguintes que deu tempo de ver", async () => {
  nucleo.marcarEpisodios(office, eps(1, 1, 2, 3, 4));
  const em = 1_000_000_000_000;
  const quais = (minutos) => paraPerguntar(em + minutos * UM_MINUTO)?.episodios.map((e) => sigla(office, e)) ?? null;
  // A tela pode ter ficado com o título de antes: vale o que está na lista.
  foiVer(office, { agora: em });
  assert.equal(quais(17), null);
  assert.deepEqual(quais(18), ["T1 E5"]);
  assert.deepEqual(quais(39), ["T1 E5"]);
  assert.deepEqual(quais(40), ["T1 E5", "T1 E6"]);
  assert.deepEqual(quais(600), ["T1 E5", "T1 E6", "T2 E1", "T2 E2", "T2 E3", "T2 E4"], "até o último que saiu");
  estado.fonte = { temporada: async () => Array.from({ length: 6 }, (_, i) => ({ minutos: i === 4 ? 50 : 22 })) };
  nucleo.temporadaDe(naMemoria(office), 1);
  await new Promise(setImmediate);
  esquecer();
  foiVer(office, { agora: em });
  assert.equal(quais(18), null, "com o tempo de cada episódio, vale o dele");
  assert.deepEqual(quais(40), ["T1 E5"]);
  nucleo.marcarEpisodios(office, eps(1, 5));
  assert.equal(quais(600), null);
  foiVer({ ...office, id: "serie-1", tmdb: 1, titulo: "Sem episódios", porTemporada: undefined }, { agora: em });
  assert.equal(quais(600), null, "sem saber os episódios, não há o que marcar");
});

test("na volta de um episódio solto, pergunta dele e dos que o streaming emendou, e nenhum muda o próximo da série", () => {
  nucleo.marcarEpisodios(office, eps(1, 1, 2));
  const em = 1_000_000_000_000;
  foiVer(office, { episodio: solto(2, 1), agora: em });
  assert.equal(sigla(office, vendoEste(office, em)), "T2 E1");
  const { episodios } = paraPerguntar(em + 40 * UM_MINUTO);
  assert.deepEqual(episodios.map((e) => [sigla(office, e), e.solto]), [["T2 E1", true], ["T2 E2", true]]);
  nucleo.marcarEpisodios(office, episodios);
  assert.deepEqual([naMemoria(office).vistos, proximo(naMemoria(office))], [{ 1: "1-2", 2: "1-2" }, "T1 E3"]);
  assert.equal(paraPerguntar(em + 10 * UM_MINUTO), null, "marcado, não há mais o que perguntar");
});

test("conta umas quatro horas de episódios seguidos: mais dos curtos, menos dos compridos", () => {
  const em = 1_000_000_000_000;
  const quantos = (minutos) => {
    esquecer();
    foiVer({ id: "serie-9", tmdb: 9, tipo: "serie", titulo: "De teste", duracao: minutos, porTemporada: [[1, 20], [2, 40]] }, { agora: em });
    return paraPerguntar(em + UM_DIA).episodios.length;
  };
  assert.deepEqual([3, 11, 50, 65, 300].map(quantos), [30, 22, 5, 4, 1]);
});

test("nos de graça, a pergunta espera também os intervalos", () => {
  const em = 1_000_000_000_000;
  foiVer(duna, { deGraca: true, agora: em });
  assert.equal(paraPerguntar(em + 142 * UM_MINUTO), null);
  assert.ok(paraPerguntar(em + 143 * UM_MINUTO));
  assert.equal(vendoEste(duna, em).ate, em + 178.25 * UM_MINUTO);
});

test("a ficha sabe o que está sendo contado, e até quando", () => {
  nucleo.marcarEpisodios(office, eps(1, 1, 2, 3, 4));
  const em = 1_000_000_000_000;
  const vez = (minutos, t = office) => vendoEste(t, em + minutos * UM_MINUTO);
  assert.equal(vez(0), null);
  foiVer(office, { agora: em });
  assert.deepEqual([vez(0), vez(21)].map((p) => [sigla(office, p), (p.ate - em) / UM_MINUTO]), [["T1 E5", 22], ["T1 E5", 22]]);
  assert.equal(sigla(office, vez(22)), "T1 E6");
  assert.deepEqual([vez(0).ultima, vez(6 * 22 - 1).ultima, vez(6 * 22)], [false, true, null], "acabou tudo o que se contou");
  assert.equal(vez(0, duna), null);
  esquecer();
  assert.equal(vez(0), null);
});
