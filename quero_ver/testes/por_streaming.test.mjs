/** O que a API dos links diz de um título em cada streaming: como se ouve lá, até quando ele fica e o que vai sair primeiro. */

import assert from "node:assert/strict";
import { test } from "node:test";
import { ateQuando, ateQuandoAqui, comoSeOuve, emPortuguesNos, porStreaming, somAqui, vaoSair } from "../publico/js/por_streaming.js";
import { tituloConferido } from "../publico/js/titulo.js";

const UM_DIA = 24 * 60 * 60 * 1000;
const AGORA = Date.parse("2027-01-04T20:00:00-03:00");
const em = (dias) => AGORA + dias * UM_DIA;
const [HBO, NETFLIX, PLUTO] = [{ s: "hbomax", nome: "HBO Max" }, { s: "netflix", nome: "Netflix" }, { s: "pluto", nome: "Pluto TV" }];

test("o som em português é o daqui, ou o que não diz de onde é", () => {
  const de = (audios, legendas) => comoSeOuve({ audios: audios?.map(([language, region]) => ({ language, region })), subtitles: legendas?.map(([language, region]) => ({ closedCaptions: false, locale: { language, region } })) });
  for (const [certo, audios, legendas] of [
    ["dublado", [["eng", "USA"], ["por", "BRA"]], [["por", "BRA"]]],
    ["dublado", [["por"]], []],
    ["legendado", [["eng", "USA"], ["por", "PRT"]], [["spa"], ["por", "BRA"]]],
    ["legendado", [["jpn"]], [["por"]]],
    ["nenhum", [["eng"]], [["por", "PRT"]]],
    ["nenhum", [["eng"]], undefined],
  ]) assert.equal(de(audios, legendas), certo, JSON.stringify([audios, legendas]));
  for (const semNada of [de([], [["por"]]), de(undefined, undefined), comoSeOuve(), comoSeOuve({ audios: "por" })]) assert.equal(semNada, null, "a API que não diz o som não diz que falta");
});

test("de cada streaming conhecido fica o que a API diz, e o de dois jeitos no mesmo lugar só sai quando sair dos dois", () => {
  const de = (...opcoes) => porStreaming(opcoes.map(([servico, tipo, ate, som]) => ({ servico, tipo, ate, som })));
  assert.deepEqual(de(["netflix", "subscription", null, "legendado"], ["hbo", "subscription", 5, "dublado"]), { hbomax: { ate: 5, som: "dublado" }, netflix: { som: "legendado" } });
  assert.equal(JSON.stringify(de(["netflix", "free", 7], ["hbo", "free", 5])), JSON.stringify(de(["hbo", "free", 5], ["netflix", "free", 7])), "sempre na mesma ordem");
  assert.deepEqual(de(["hbo", "subscription", 5, "legendado"], ["hbo", "subscription", 9, "dublado"]), { hbomax: { ate: 9, som: "dublado" } });
  assert.deepEqual(de(["hbo", "subscription", 5, "nenhum"], ["hbo", "subscription", null, "legendado"]), { hbomax: { som: "legendado" } }, "um deles fica");
  for (const nada of [[], [["prime", "rent", 5, "dublado"]], [["prime", "buy", 5]], [["outro", "subscription", 5]], [["hbo", "subscription"]]]) assert.equal(de(...nada), null);
});

/** Um título nos dois, com o `som` que a API diz de cada um. */
const comSons = (idioma, sons) => ({ idioma, onde: { assinatura: [HBO, NETFLIX] }, porStreaming: Object.fromEntries(Object.entries(sons).map(([s, som]) => [s, { som }])) });

test("cada lugar diz como se ouve o título, a não ser o que já foi feito em português", () => {
  const t = comSons("en", { hbomax: "legendado" });
  assert.equal(somAqui(t, HBO), "legendado");
  assert.equal(somAqui(t, NETFLIX), null);
  assert.equal(somAqui(t, { ...HBO, canal: "Prime Video" }), null, "o canal dele no Prime é outro lugar");
  assert.equal(somAqui(comSons("pt", { hbomax: "dublado" }), HBO), null);
  assert.equal(somAqui(comSons(undefined, { hbomax: "dublado" }), HBO), null, "sem a língua dele, ele pode ser daqui");
});

test("em português nos streamings dela: sim, não ou sem saber", () => {
  const [D, L] = ["dublado", "legendado"];
  for (const [certo, sons, ids] of [
    [true, { hbomax: D }, ["hbomax"]],
    [true, { hbomax: L, netflix: D }, ["hbomax", "netflix"]],
    [false, { hbomax: L, netflix: D }, ["hbomax"]],
    [false, { hbomax: "nenhum", netflix: L }, []],
    [true, { netflix: D }, []],
    [null, { netflix: D }, ["hbomax"]],
    [null, { hbomax: L }, ["hbomax", "netflix"]],
    [null, {}, []],
    [null, { hbomax: D }, ["globoplay"]],
  ]) assert.equal(emPortuguesNos(comSons("en", sons), ids), certo, JSON.stringify([sons, ids]));
  assert.equal(emPortuguesNos(comSons("pt", {}), ["hbomax"]), true, "o feito aqui dispensa a dublagem");
  assert.equal(emPortuguesNos(comSons(undefined, { hbomax: D }), ["hbomax"]), true);
  assert.equal(emPortuguesNos({ ...comSons("en", { hbomax: D }), onde: { assinatura: [{ ...HBO, pede: "HBO" }] } }, ["hbomax"]), null, "o canal à parte não é dela");
});

test("a data aparece dois meses antes, e a que passou é a de quem renovou", () => {
  const t = (ate) => ({ onde: { assinatura: [HBO] }, porStreaming: { hbomax: { ate } } });
  for (const dias of [59, 1, 0.01]) assert.equal(ateQuandoAqui(t(em(dias)), HBO, AGORA), em(dias));
  for (const dias of [61, -0.01, -30]) assert.equal(ateQuandoAqui(t(em(dias)), HBO, AGORA), null);
  for (const semData of [{}, { porStreaming: {} }, { porStreaming: { hbomax: { som: "dublado" } } }]) assert.equal(ateQuandoAqui(semData, HBO, AGORA), null);
  assert.equal(ateQuandoAqui(t(em(5)), { ...HBO, canal: "Prime Video" }, AGORA), null, "a data é a do HBO Max, e não a do canal dele no Prime");
});

test("o título só sai para a pessoa quando sai de todos os lugares em que ela o pode ver", () => {
  const t = (...lugares) => ({ onde: { assinatura: lugares.map(([lugar]) => lugar) }, porStreaming: Object.fromEntries(lugares.map(([{ s }, dias]) => [s, dias ? { ate: em(dias) } : { som: "dublado" }])) });
  const de = (meus, ...lugares) => ateQuando(t(...lugares), meus, AGORA);
  assert.equal(de(["hbomax"], [HBO, 9]), em(9));
  assert.equal(de(["hbomax", "netflix"], [HBO, 9], [NETFLIX, 20]), em(20), "o último a tirar é que conta");
  assert.equal(de(["hbomax", "netflix"], [HBO, 9], [NETFLIX, 0]), null, "ele continua na Netflix");
  assert.equal(de(["hbomax", "netflix"], [HBO, 9], [NETFLIX, 90]), null);
  assert.equal(de(["hbomax"], [HBO, 9], [NETFLIX, 0]), em(9), "a Netflix ela não tem");
  assert.equal(de(["netflix"], [HBO, 9]), null);
  assert.equal(de([], [HBO, 9]), null);
  assert.equal(de(["hbomax"], [{ ...HBO, pede: "HBO" }, 9]), null, "o que pede um canal à parte não é dela");
  const deGraca = { onde: { assinatura: [HBO] }, deGraca: [PLUTO], porStreaming: { hbomax: { ate: em(9) } } };
  assert.equal(ateQuando(deGraca, ["hbomax", "pluto"], AGORA), null, "de graça na Pluto TV, ele fica");
});

test("vão sair logo os do próximo mês, o primeiro a sair na frente", () => {
  const t = (titulo, dias) => ({ titulo, onde: { assinatura: [HBO] }, porStreaming: { hbomax: { ate: em(dias) } } });
  const titulos = [t("Dark", 29), t("Duna", 2), t("Matrix", 31), t("1917", -1), { titulo: "Fleabag", onde: { assinatura: [HBO] } }, t("Pingu", 7)];
  assert.deepEqual(vaoSair(titulos, ["hbomax"], AGORA).map(({ titulo }) => titulo), ["Duna", "Pingu", "Dark"]);
  assert.deepEqual(vaoSair(titulos, ["netflix"], AGORA), []);
});

test("na lista, o que a API disse fica como veio, e o que não é dela não entra", () => {
  const guardado = (v) => tituloConferido({ id: "filme-1", tmdb: 1, tipo: "filme", titulo: "Duna", porStreaming: v }).porStreaming;
  const certo = porStreaming([{ servico: "netflix", tipo: "subscription", som: "legendado" }, { servico: "hbo", tipo: "subscription", ate: em(5), som: "dublado" }, { servico: "plutotv", tipo: "free", ate: em(9) }]);
  assert.equal(JSON.stringify(guardado(certo)), JSON.stringify(certo), "palavra por palavra: é por aí que o servidor vê se mudou");
  assert.deepEqual(guardado({ hbomax: { ate: "amanhã", som: "dublado" }, netflix: { ate: -1, som: "alto" }, "<b>": { ate: 5 }, pluto: null, mubi: { ate: 7, outro: 1 } }), { hbomax: { som: "dublado" }, mubi: { ate: 7 } });
  for (const torto of [null, undefined, "hbomax", ["hbomax"], 5, {}, { netflix: {} }]) assert.equal(guardado(torto), undefined);
});
