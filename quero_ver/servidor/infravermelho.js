/**
 * O volume da TV em que um Fire TV está encaixado. Ele não tem volume, e quem mexe no da TV é o infravermelho: o do controle dele ou o do
 * celular que o tem (Volume.java). Cada marca tem os códigos dela e um jeito de os piscar, e tudo isso fica aqui: assim, uma marca nova não
 * pede outra versão do ajudante.
 *
 * Um toque é a lista do que a luz faz, em milionésimos de segundo: quanto fica acesa, quanto fica apagada, acesa de novo… A última parte é
 * o silêncio até poder vir outro.
 *
 * Os tempos são os da infrared-protocols (pypi.org/project/infrared-protocols), a biblioteca do Home Assistant, e os códigos, os que os
 * donos de cada marca publicaram, com o porquê ao lado quando só um os contou.
 */

import { MAIOR_LEITURA, anotarOVolume } from "./a_fundo.js";
import { texto } from "./tv.js";

/* Piscar. */

const doMenor = (numero, quantos) => Array.from({ length: quantos }, (_, i) => (numero >> i) & 1);
const doMaior = (numero, quantos) => doMenor(numero, quantos).reverse();
const avesso = (byte) => byte ^ 0xff;

/** Cada bit acende a luz pelo mesmo tempo, e quanto ela fica apagada depois diz qual é: [o do 0, o do 1]. */
const piscar = (bits, aceso, apagado) => bits.flatMap((bit) => [aceso, apagado[bit]]);

/** O toque inteiro, com o silêncio que falta para ele durar o `periodo`. O que acaba de luz apagada já está nele. */
function ateO(periodo, pulsos) {
  const acesos = pulsos.length % 2 ? pulsos : pulsos.slice(0, -1);
  return [...acesos, periodo - acesos.reduce((soma, ms) => soma + ms, 0)];
}

/** Há marca que só acredita no toque que se repete. */
const vezes = (quantas, pulsos) => Array(quantas).fill(pulsos).flat();

/** O mais comum: dois bytes do aparelho, o do código e o avesso dele. */
const nec = (...aparelho) => (codigo) =>
  [ateO(110_000, [9000, 4500, ...piscar([...aparelho, codigo, avesso(codigo)].flatMap((byte) => doMenor(byte, 8)), 562, [562, 1687]), 562])];

const daSamsung = (codigo) => [ateO(108_000, [4500, 4500, ...piscar([0x07, 0x07, codigo, avesso(codigo)].flatMap((byte) => doMenor(byte, 8)), 560, [560, 1690]), 560])];

/** O aparelho e o código, e os dois de novo ao avesso. */
function daTcl(codigo) {
  const bits = [...doMaior(0xf, 4), ...doMaior(codigo, 8)];
  return [vezes(2, ateO(64_000, [4000, 4000, ...piscar([...bits, ...bits.map((bit) => 1 - bit)], 500, [1000, 2000]), 500]))];
}

/** Aqui o que muda é por quanto tempo a luz fica acesa. */
const daSony = (codigo) => [vezes(3, ateO(45_000, [2400, ...[...doMenor(codigo, 7), ...doMenor(1, 5)].flatMap((bit) => [600, bit ? 1200 : 600])]))];

/** No fim, a conta que confere os três bytes de antes dela. */
const daPanasonic = (codigo) =>
  [ateO(130_000, [3368, 1684, ...piscar([0x40, 0x04, 0x01, 0x00, codigo, 0x01 ^ codigo].flatMap((byte) => doMaior(byte, 8)), 421, [421, 1263]), 421])];

/** O código vai duas vezes, a segunda ao avesso, e sem nenhum começo que o anuncie. */
function daSharp(codigo) {
  const metade = (muda) => [...piscar([...doMenor(1, 5), ...[...doMenor(codigo, 8), 1, 0].map((bit) => bit ^ muda)], 320, [680, 1680]), 320, 40_000];
  return [[...metade(0), ...metade(1)]];
}

/**
 * Cada bit é uma troca de aceso para apagado, ou o contrário, e um deles, mais largo, muda a cada toque: é por ele que a TV sabe que foram
 * dois, e não um comprido. Por isso há duas formas.
 */
function daPhilips(codigo) {
  const troca = (bit) => [bit, 1 - bit];
  return [0, 1].map((largo) => {
    const luz = [1, 1, 1, 1, 1, 1, 0, 0, ...[1, 0, 0, 0].flatMap(troca), largo, largo, 1 - largo, 1 - largo, ...[...doMaior(0, 8), ...doMaior(codigo, 8)].flatMap(troca)];
    const pulsos = [];
    for (const [i, acesa] of luz.entries()) {
      if (acesa === luz[i - 1]) pulsos[pulsos.length - 1] += 444;
      else pulsos.push(444);
    }
    return ateO(107_000, pulsos);
  });
}

/* As marcas. */

/**
 * Na ordem da lista que a pessoa vê. A marca da TV, o Fire TV a sabe pela sigla que a tela dela manda pelo cabo (`tela`, da lista do UEFI)
 * ou, com o HDMI-CEC ligado, pelo número do fabricante (`cabo`, do IEEE).
 */
const MARCAS = [
  { nome: "Samsung", tela: ["SAM"], cabo: [0x0000f0], hz: 38_000, pisca: daSamsung, mais: 0x07, menos: 0x0b, mudo: 0x0f },
  { nome: "LG", tela: ["GSM"], cabo: [0x00e091], hz: 38_000, pisca: nec(0x04, 0xfb), mais: 0x02, menos: 0x03, mudo: 0x09 },
  { nome: "TCL ou Semp", tela: ["TCL"], cabo: [], hz: 38_000, pisca: daTcl, mais: 0x2f, menos: 0x2e, mudo: 0x3f },
  { nome: "Philips", tela: ["PHL"], cabo: [0x00903e], hz: 36_000, pisca: daPhilips, mais: 0x10, menos: 0x11, mudo: 0x0d },
  { nome: "Sony", tela: ["SNY"], cabo: [0x080046], hz: 40_000, pisca: daSony, mais: 0x12, menos: 0x13, mudo: 0x14 },
  { nome: "Panasonic", tela: ["MEI"], cabo: [0x008045], hz: 37_000, pisca: daPanasonic, mais: 0x04, menos: 0x84, mudo: 0x4c },
  // Muitas marcas menores usam a mesma placa, com os códigos dela.
  { nome: "Toshiba", tela: ["TSB"], cabo: [0x000039], hz: 38_000, pisca: nec(0x40, 0xbf), mais: 0x1a, menos: 0x1e, mudo: 0x10 },
  // Os da folha que a própria Hisense publicou, que não traz o de tirar o som.
  { nome: "Hisense", tela: ["HEC"], cabo: [], hz: 38_000, pisca: nec(0x04, 0xfb), mais: 0xa6, menos: 0xa5 },
  { nome: "Sharp", tela: ["SHP"], cabo: [0x08001f], hz: 38_000, pisca: daSharp, mais: 0x14, menos: 0x15, mudo: 0x17 },
  { nome: "Com Roku (AOC, Philco, Semp)", tela: [], cabo: [0x8ac72e], hz: 38_000, pisca: nec(0xea, 0xc7), mais: 0x0f, menos: 0x10, mudo: 0x20 },
];

/** O jeito de cada marca, como o ajudante o usa: {nome, hz, mais, menos, mudo}, cada tecla com as formas do toque dela. */
const jeitoDa = ({ nome, hz, pisca, ...teclas }) =>
  ({ nome, hz, ...Object.fromEntries(["mais", "menos", "mudo"].filter((tecla) => tecla in teclas).map((tecla) => [tecla, pisca(teclas[tecla])])) });

/** Há TV que aceita o volume pelo cabo, com o HDMI-CEC ligado: aí bastam as teclas do próprio Fire TV. */
const peloFireTv = (raio) => ({ nome: raio ? "Outra marca: pelo próprio Fire TV" : "Pelo próprio Fire TV" });

/** O lugar, entre as MARCAS, da que a TV do outro lado do cabo parece ser, pelo que o Fire TV disse dela (FireTv.java), ou null. */
function qualParece(disse) {
  const siglas = [...disse.matchAll(/pnpId=([A-Z]{3})/gi)].map(([, sigla]) => sigla.toUpperCase());
  // No cabo pode haver também uma barra de som: a TV é sempre o aparelho zero.
  const numeros = disse.split("\n").filter((linha) => linha.includes("logical_address: 0x00"))
    .flatMap((linha) => [...linha.matchAll(/vendor_id: ?(0x[0-9a-f]+|\d+)/gi)]).map(([, numero]) => Number(numero));
  const qual = MARCAS.findIndex(({ tela, cabo }) => siglas.some((sigla) => tela.includes(sigla)) || numeros.some((numero) => cabo.includes(numero)));
  return qual < 0 ? null : qual;
}

/**
 * O ajudante quer mexer no volume da TV em que o Fire TV `tv` está encaixado: {jeitos, parece}, os que este celular pode usar, com ou sem o
 * `raio`, o infravermelho, e o lugar do que parece ser o dela, pelo que ele `disse`. Com o `escolheu`, a pessoa já tocou num deles. Fica
 * guardado o que foi dito e o escolhido: é como se descobre o que vale em cada TV.
 */
export async function oVolume(banco, corpo, agora = Date.now()) {
  const [tv, disse, escolheu] = [texto(corpo.tv, 80), texto(corpo.disse, MAIOR_LEITURA) || "", texto(corpo.escolheu, 80)];
  if (disse || escolheu) await anotarOVolume(banco, { tv, disse, escolheu }, agora);
  if (escolheu) return {};
  return corpo.raio ? { jeitos: [...MARCAS.map(jeitoDa), peloFireTv(true)], parece: qualParece(disse) } : { jeitos: [peloFireTv(false)], parece: null };
}
