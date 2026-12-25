/** O aplicativo do ajudante que vai para os celulares: o da pasta ajudante/pronto/, montado pelo ferramentas/ajudante.mjs. */

import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { inflateRawSync } from "node:zlib";
import { PRONTOS, aplicativoPronto } from "../ferramentas/empacotar.mjs";

/** Os números que o Android dá aos atributos do manifesto. */
const VERSAO = 0x0101021b;
const DEPURAVEL = 0x0101000f;
const SEM_CIFRA = 0x010104ec;

/** Um arquivo de dentro do aplicativo, que é um zip. */
function dentroDo(zip, nome) {
  const fim = zip.lastIndexOf("PK\x05\x06", undefined, "latin1");
  for (let i = zip.readUInt32LE(fim + 16); i < fim; i += 46 + zip.readUInt16LE(i + 28) + zip.readUInt16LE(i + 30) + zip.readUInt16LE(i + 32)) {
    if (zip.toString("utf8", i + 46, i + 46 + zip.readUInt16LE(i + 28)) !== nome) continue;
    const lugar = zip.readUInt32LE(i + 42);
    const comeco = lugar + 30 + zip.readUInt16LE(lugar + 26) + zip.readUInt16LE(lugar + 28);
    const corpo = zip.subarray(comeco, comeco + zip.readUInt32LE(i + 20));
    return zip.readUInt16LE(i + 10) ? inflateRawSync(corpo) : corpo;
  }
  throw new Error(`o aplicativo não tem ${nome}`);
}

/** O valor de cada atributo do manifesto, pelo número dele. Pronto, ele não é mais um XML, e sim pedaços: o tipo, o tamanho e o conteúdo de cada um. */
function atributos(manifesto) {
  const achados = {};
  let numeros = [];
  for (let i = 8; i < manifesto.length; i += manifesto.readUInt32LE(i + 4)) {
    const tipo = manifesto.readUInt16LE(i);
    if (tipo === 0x0180) numeros = Array.from({ length: manifesto.readUInt32LE(i + 4) / 4 - 2 }, (_, n) => manifesto.readUInt32LE(i + 8 + 4 * n));
    if (tipo !== 0x0102) continue;
    const primeiro = i + 16 + manifesto.readUInt16LE(i + 24);
    for (let n = 0; n < manifesto.readUInt16LE(i + 28); n++) achados[numeros[manifesto.readUInt32LE(primeiro + 20 * n + 4)]] = manifesto.readUInt32LE(primeiro + 20 * n + 16);
  }
  return achados;
}

test("vai o aplicativo de número maior, e não o último pela ordem do nome", () => {
  const pasta = mkdtempSync(join(tmpdir(), "pronto-"));
  try {
    assert.throws(() => aplicativoPronto(pasta));
    for (const nome of ["ajudante-9.apk", "ajudante-10.apk", "certificado.der", "outro-99.apk"]) writeFileSync(join(pasta, nome), nome);
    const { corpo, versao } = aplicativoPronto(pasta);
    assert.deepEqual([versao, String(corpo)], [10, "ajudante-10.apk"]);
  } finally {
    rmSync(pasta, { recursive: true });
  }
});

test("o aplicativo pronto é da versão do nome dele, tem a assinatura de sempre e não é o dos testes", () => {
  const { corpo, versao } = aplicativoPronto();
  const tem = atributos(dentroDo(corpo, "AndroidManifest.xml"));
  assert.equal(tem[VERSAO], versao);
  assert.equal(tem[DEPURAVEL], undefined);
  assert.equal(tem[SEM_CIFRA], undefined);
  assert.ok(corpo.includes(readFileSync(join(PRONTOS, "certificado.der"))), "a assinatura mudou: o celular recusaria a versão nova");
});
