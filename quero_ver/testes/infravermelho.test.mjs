/**
 * O volume da TV em que um Fire TV está: os toques do infravermelho de cada marca, que têm de ser os que os controles delas mandam, e qual
 * delas a TV parece ser. E o botão que abre o controle remoto, no cartão de cada TV.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { DESLIGADA, NA_HBO, NO_INICIO, QUARTO, SALA, ajudante, ambiente, olhar, pedir as pedirSemPasse } from "./sala_da_tv.mjs";

const pedir = async (corpo) => {
  const { status, dados } = await ajudante("volume", { tv: "Fire TV", ...corpo });
  assert.equal(status, 200);
  return dados;
};
const jeitos = async () => Object.fromEntries((await pedir({ raio: true })).jeitos.map(({ nome, ...jeito }) => [nome, jeito]));

/** O que um toque quer dizer, em hexadecimal, na ordem em que a luz pisca: depois das `antes` primeiras partes, cada bit é o `qual` de cada duas. */
function ler(toque, { antes = 2, bits = 32, qual = 1, um }) {
  const ditos = Array.from({ length: bits }, (_, i) => (toque[antes + 2 * i + qual] === um ? 1 : 0));
  return Array.from({ length: bits / 4 }, (_, i) => parseInt(ditos.slice(4 * i, 4 * i + 4).join(""), 2).toString(16)).join("").toUpperCase();
}
const osTres = (jeito, como) => ["mais", "menos", "mudo"].map((tecla) => (jeito[tecla] ? ler(jeito[tecla][0], como) : null));

test("os códigos de cada marca são os que os controles delas mandam", async () => {
  const deles = await jeitos();
  const NEC = { um: 1687 };
  // Publicados por donos dessas TVs e, o da Hisense, por ela mesma.
  assert.deepEqual(osTres(deles.Samsung, { um: 1690 }), ["E0E0E01F", "E0E0D02F", "E0E0F00F"]);
  assert.deepEqual(osTres(deles.LG, NEC), ["20DF40BF", "20DFC03F", "20DF906F"]);
  assert.deepEqual(osTres(deles["TCL ou Semp"], { bits: 24, um: 2000 }), ["F2F0D0", "F2E0D1", "F3F0C0"]);
  assert.deepEqual(osTres(deles.Sony, { antes: 1, bits: 12, um: 1200 }), ["490", "C90", "290"]);
  assert.deepEqual(osTres(deles.Panasonic, { bits: 48, um: 1263 }), ["400401000405", "400401008485", "400401004C4D"]);
  assert.deepEqual(osTres(deles.Toshiba, NEC), ["02FD58A7", "02FD7887", "02FD08F7"]);
  assert.deepEqual(osTres(deles.Hisense, NEC), ["20DF659A", "20DFA55A", null]);
  assert.deepEqual(osTres(deles["Com Roku (AOC, Philco, Semp)"], NEC), ["57E3F00F", "57E308F7", "57E304FB"]);
});

test("a Sharp manda o código duas vezes, a segunda ao avesso, e a Philips troca de forma a cada toque", async () => {
  const { Sharp, Philips } = await jeitos();
  // O aparelho 1, o código 20, a extensão e a conferência, com o bit menor primeiro.
  const bits = (toque, antes) => Array.from({ length: 15 }, (_, i) => (toque[antes + 2 * i + 1] === 1680 ? 1 : 0)).join("");
  const [mais] = Sharp.mais;
  assert.deepEqual([bits(mais, 0), bits(mais, 32)], ["10000" + "00101000" + "10", "10000" + "11010111" + "01"]);

  assert.deepEqual(["mais", "menos", "mudo"].map((tecla) => Philips[tecla].length), [2, 2, 2]);
  const [um, outro] = Philips.mais;
  // O começo, o bit 1 e os três do modo, o largo, que é o que muda, o aparelho 0 e o código 16: 0001 0000.
  const unidades = (toque) => toque.slice(0, -1).map((quanto) => quanto / 444).join("");
  const resto = `${"1".repeat(20)}221111111`;
  assert.equal(unidades(um), `621211111221${resto}`);
  assert.equal(unidades(outro), `6212111133${resto}`);
});

test("todo toque cabe no que o Android deixa piscar, e acaba em silêncio, para o seguinte não se colar nele", async () => {
  for (const [nome, { hz, ...teclas }] of Object.entries(await jeitos())) {
    if (!hz) continue;
    assert.ok(hz >= 36_000 && hz <= 40_000, nome);
    for (const toque of Object.values(teclas).flat()) {
      assert.equal(toque.length % 2, 0, nome);
      assert.ok(toque.every((quanto) => Number.isInteger(quanto) && quanto > 0), nome);
      assert.ok(toque.at(-1) >= 7000, `${nome}: o silêncio do fim`);
      assert.ok(toque.reduce((a, b) => a + b) < 2_000_000, `${nome}: menos de dois segundos`);
    }
  }
});

test("a marca vem do que o Fire TV sabe da TV pelo cabo: a sigla da tela ou, no HDMI-CEC, o número do fabricante", async () => {
  const qual = async (disse) => {
    const { jeitos: deles, parece } = await pedir({ raio: true, disse });
    return parece === null ? null : deles[parece].nome;
  };
  assert.equal(await qual('Display 1 (HWC display 0): port=0 pnpId=GSM displayName="LG TV"\n#\n#\n'), "LG");
  assert.equal(await qual("#\nDeviceProductInfo{name=TV, manufacturerPnpId=PHL, productId=1}\n#\n"), "Philips");
  const noCabo = (lugar, numero) => `  CEC: logical_address: ${lugar} device_type: 0 vendor_id: ${numero} display_name: TV\n`;
  assert.equal(await qual(`#\n#\n${noCabo("0x00", 240)}`), "Samsung");
  assert.equal(await qual(`#\n#\n${noCabo("0x00", "0x080046")}`), "Sony");
  assert.equal(await qual(`#\n#\n${noCabo("0x05", 240)}${noCabo("0x00", 0x8ac72e)}`), "Com Roku (AOC, Philco, Semp)", "a barra de som não é a TV");
  assert.equal(await qual("pnpId=ONK"), null);
  assert.equal(await qual(undefined), null);
});

test("o celular sem infravermelho só tem as teclas do próprio Fire TV, e fica guardado o que a TV disse e o que a pessoa escolheu", async () => {
  assert.deepEqual(await pedir({ raio: false, disse: "pnpId=SAM" }), { jeitos: [{ nome: "Pelo próprio Fire TV" }], parece: null });
  const todos = (await pedir({ raio: true })).jeitos;
  assert.deepEqual(todos.at(-1), { nome: "Outra marca: pelo próprio Fire TV" });
  assert.deepEqual(await pedir({ raio: true, escolheu: "LG" }), {});
  assert.equal((await pedirSemPasse("POST", "ajudante/volume", { tv: "Fire TV", raio: true })).status, 401, "só um ajudante pergunta");
  const { results } = await ambiente.BANCO.prepare("SELECT app, dados FROM leituras ORDER BY app").all();
  assert.deepEqual(results.map(({ app, dados }) => [app, JSON.parse(dados).disse]), [["volume de Fire TV", "pnpId=SAM"], ["volume escolhido de Fire TV", "LG"]]);
});

/* Decisão do Rafael: README.md, o controle remoto inteiro no celular. */
test("o botão do controle remoto está no cartão da TV que atende, também no da desligada que ele sabe ligar", async () => {
  const LG = { tv: "TV da varanda", tipo: "lg" };
  const casa = [{ ...SALA, ...NA_HBO }, { ...QUARTO, ...NO_INICIO }, { ...QUARTO, tv: "Outro Fire TV", ...DESLIGADA }, { ...LG, ...DESLIGADA }, { ...LG, tv: "Outra LG", erro: "não respondeu" }];
  const comEle = async (minuto, versao) => (await olhar(minuto, casa, { versao })).cartoes.map(({ botoes }) => botoes.findIndex(({ remoto }) => remoto));
  assert.deepEqual(await comEle(1, 22), [0, 0, 0, -1, -1], "sempre o primeiro");
  assert.deepEqual(await comEle(2, 21), [-1, -1, -1, -1, -1]);
  const { cartoes: [sala] } = await olhar(3, casa, { versao: 22 });
  assert.deepEqual(sala.botoes[0], { rotulo: "Controle remoto", remoto: true });
});
