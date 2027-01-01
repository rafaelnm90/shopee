/** O que a TV abre no Vamos assistir, pelo lado do app: em qual streaming da pessoa e em que endereço. O do servidor: entrega.test.mjs. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";

const HBO = { s: "hbomax", nome: "HBO Max", link: "https://play.hbomax.com/show/a-pagina" };
const MERCADO = { s: "mercadoplay", nome: "Mercado Play" };
const SERIE = { id: "serie-900900", tmdb: 900900, tipo: "serie", titulo: "Uma Série", duracao: 22, porTemporada: [[1, 3]], vistos: { 1: "1" }, estado: "quero", onde: { assinatura: [HBO] } };
const DUNA = { id: "filme-438631", tmdb: 438631, tipo: "filme", titulo: "Duna", duracao: 155, estado: "quero", onde: { assinatura: [HBO] } };

/** A LG: abre o que ela escolheu, e não passa os episódios sozinha. */
const COM_A_LG = JSON.stringify({ ligados: [{ nome: "Celular da Ana", desde: 1, abre: false, abreUm: true }] });
globalThis.localStorage = { getItem: () => COM_A_LG, setItem() {} };
const { paraATv } = await import("../publico/js/abrir_na_tv.js");
const { foiVerNaTv, trocarEpisodio } = await import("../publico/js/vendo.js");
const { passaNaTv } = await import("../publico/js/ajudante.js");
const { estado } = await import("../publico/js/nucleo.js");

const lugar = (s, video) => ({ s, link: `https://${s}.exemplo/pagina`, video: video ? `https://${s}.exemplo/${video}` : null, deGraca: false });
let pedidos;
beforeEach(() => {
  pedidos = [];
  estado.titulos = new Map();
  estado.ajustes = { meus: ["hbomax", "netflix"], nomes: {} };
  estado.fonte = {
    automatica: true,
    enderecosDosEpisodios: async () => ({ temporada, episodio }) => (pedidos.push(`T${temporada} E${episodio}`), [lugar("netflix"), lugar("hbomax", `tocar/${episodio}`)]),
    enderecosDoFilme: async ({ titulo }) => (pedidos.push(titulo), [lugar("disney", "tocar"), lugar("hbomax", "tocar")]),
  };
});
const vai = async (...t) => {
  const abrir = paraATv(...t);
  return abrir && [abrir.s, await abrir.endereco];
};

test("vai o endereço que já abre tocando, no streaming da pessoa, com o da página de reserva: o do próximo episódio dela, o do que ela escolheu e o do filme", async () => {
  const tocando = (qual) => ["hbomax", { s: "hbomax", link: `https://hbomax.exemplo/${qual}`, pagina: false, aPagina: "https://hbomax.exemplo/pagina" }];
  assert.deepEqual(await vai(SERIE), tocando("tocar/2"));
  assert.deepEqual(await vai(SERIE, { temporada: 1, episodio: 3 }), tocando("tocar/3"));
  assert.deepEqual(await vai(DUNA), tocando("tocar"));
  assert.deepEqual(pedidos, ["T1 E2", "T1 E3", "Duna"]);
});

test("sem ele, vai a página do episódio e, sem nem isso, a do título", async () => {
  estado.ajustes.meus = ["netflix"];
  assert.deepEqual(await vai({ ...SERIE, onde: { assinatura: [{ s: "netflix", nome: "Netflix" }] } }), ["netflix", { s: "netflix", link: "https://netflix.exemplo/pagina", pagina: true }]);
  estado.ajustes.meus = ["hbomax"];
  const aPagina = ["hbomax", { s: "hbomax", link: HBO.link, pagina: true }];
  estado.fonte.enderecosDosEpisodios = async () => () => [];
  assert.deepEqual(await vai(SERIE), aPagina, "os links não sabem deste episódio");
  estado.fonte.enderecosDosEpisodios = async () => { throw new Error("a cota do mês acabou"); };
  assert.deepEqual(await vai(SERIE), aPagina);
  estado.ajustes.meus = ["netflix", "hbomax"];
  assert.deepEqual(await vai({ ...SERIE, onde: { assinatura: [{ s: "netflix", nome: "Netflix" }, HBO] } }), aPagina, "de dois, o de que se sabe a página");
  const semPagina = { ...SERIE, onde: { assinatura: [{ s: "hbomax", nome: "HBO Max" }] } };
  assert.deepEqual(await vai(semPagina), ["hbomax", null], "aí é ela que põe, com o controle");
});

test("onde nenhuma TV abre, nada vai, e a cota dos links não se gasta", async () => {
  assert.equal(await vai({ ...SERIE, onde: { assinatura: [MERCADO] } }), null, "o ajudante não conhece o aplicativo dele nas TVs");
  estado.ajustes.meus = ["netflix"];
  assert.equal(await vai(SERIE), null, "só passa num que ela não assina");
  estado.ajustes.meus = ["hbomax"];
  assert.equal(await vai({ ...SERIE, tmdb: undefined }), null);
  assert.deepEqual(pedidos, []);
});

test("a LG abre o que ela escolheu, mas o sorteio automático não conta com ela", () => assert.equal(passaNaTv(), false));

/** O que o servidor recebe quando a pessoa vai ver algo na TV: `aoVer(fazer)` é {partes, servicos…}. */
function noServidor(teste) {
  const foram = [];
  globalThis.location = { origin: "https://app.exemplo.invalid" };
  globalThis.document = { hidden: true };
  // Só o que vai interessa: sem resposta, o app não segue perguntando.
  teste.mock.method(globalThis, "fetch", async (_, { body } = {}) => (body && foram.push(JSON.parse(body)), Response.json({ erro: "fora" }, { status: 503 })));
  return async (fazer) => {
    foram.length = 0;
    fazer();
    while (!foram.some(({ partes }) => partes)) await new Promise((pronto) => setTimeout(pronto, 1));
    return foram.find(({ partes }) => partes);
  };
}

test("no que é de graça, o servidor recebe o tempo com os comerciais e o do vídeo sem eles, que é o que a TV conta", async (teste) => {
  const aoVer = noServidor(teste);
  const tempos = async (fazer) => (await aoVer(fazer)).partes.map(({ episodio, ms, semIntervalos }) => [episodio, ms / 60_000, semIntervalos === undefined ? null : semIntervalos / 60_000]);
  const deGraca = { ...SERIE, duracao: 20, onde: { gratis: [{ s: "hbomax", nome: "HBO Max" }] } };
  assert.deepEqual(await tempos(() => foiVerNaTv(deGraca)), [[2, 23, 20], [3, 23, 20]]);
  assert.deepEqual(await tempos(() => trocarEpisodio(deGraca, { temporada: 1, episodio: 3 })), [[3, 23, 20]]);
  assert.deepEqual(await tempos(() => foiVerNaTv(SERIE)), [[2, 22, null], [3, 22, null]]);
});

test("na TV, a série é esperada nos streamings da pessoa, e não no Claro tv+ em que ela pede um canal à parte", async (teste) => {
  const aoVer = noServidor(teste);
  estado.ajustes.meus = ["hbomax", "claro"];
  const ondeVai = async (...assinatura) => (await aoVer(() => foiVerNaTv({ ...SERIE, onde: { assinatura } }))).servicos.map(({ s }) => s);
  const claro = (pede) => ({ s: "claro", nome: "Claro tv+", ...(pede && { pede }) });
  assert.deepEqual([await ondeVai(claro("HBO"), HBO), await ondeVai(claro(), HBO), await ondeVai(claro("HBO"))], [["hbomax"], ["claro", "hbomax"], ["claro"]]);
});
