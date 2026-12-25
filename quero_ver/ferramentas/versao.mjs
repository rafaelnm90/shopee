/**
 * Carimba a versão do app. Rodar depois de mexer em qualquer arquivo de publico/: node ferramentas/versao.mjs
 *
 * Escreve no sw.js a lista dos arquivos que ficam guardados no celular e a versão, que é a marca (hash) deles juntos: sem
 * a versão nova, o celular continuaria abrindo os arquivos antigos. E escreve no index.html a lista dos módulos, para o
 * navegador pedir todos de uma vez, em vez de descobrir um dentro do outro. O teste testes/versao.test.mjs acusa o carimbo velho.
 */

import { createHash } from "node:crypto";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const PUBLICO = fileURLToPath(new URL("../publico/", import.meta.url));
const ler = (arquivo) => readFileSync(PUBLICO + arquivo, "utf8");

export function carimbar() {
  const modulos = ["app.js", ...readdirSync(`${PUBLICO}js`).sort().map((nome) => `js/${nome}`)];
  const pagina = ler("index.html").replace(/(?:<link rel="modulepreload"[^>]*>\n)+/, modulos.map((m) => `<link rel="modulepreload" href="${m}">\n`).join(""));
  const arquivos = [...modulos, "estilo.css", "fontes/archivo.woff2", "fontes/neon.woff2", "icones/icone.svg", "icones/icone-192.png", "manifest.webmanifest"];
  const marca = createHash("sha256").update(pagina);
  for (const arquivo of arquivos) marca.update(arquivo).update(readFileSync(PUBLICO + arquivo));
  const sw = ler("sw.js")
    .replace(/^const VERSAO = .*;$/m, `const VERSAO = "${marca.digest("hex").slice(0, 10)}";`)
    // A página entra como "/": o endereço /index.html leva a ela, e um desvio não pode ficar guardado.
    .replace(/^const ARQUIVOS = \[[\s\S]*?\];$/m, `const ARQUIVOS = [\n${["", ...arquivos].map((a) => `  "/${a}",\n`).join("")}];`);
  return { "index.html": pagina, "sw.js": sw };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) for (const [arquivo, texto] of Object.entries(carimbar())) writeFileSync(PUBLICO + arquivo, texto);
