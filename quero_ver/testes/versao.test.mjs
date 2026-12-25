/** O carimbo da versão: sem ele, o celular seguiria abrindo os arquivos antigos. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { carimbar } from "../ferramentas/versao.mjs";

test("o sw.js e o index.html estão com o carimbo dos arquivos de agora", () => {
  for (const [arquivo, texto] of Object.entries(carimbar()))
    assert.equal(readFileSync(new URL(`../publico/${arquivo}`, import.meta.url), "utf8"), texto, `${arquivo}: rode node ferramentas/versao.mjs`);
});
