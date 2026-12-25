/**
 * Carimba a versão do app. Rodar depois de mexer em qualquer arquivo de publico/: node ferramentas/versao.mjs
 *
 * Escreve no sw.js os arquivos que ficam guardados no celular, cada um com a marca (hash) dele, e a versão, que sai das
 * marcas juntas: sem a versão nova, o celular continuaria abrindo os arquivos antigos. E escreve no index.html a lista dos
 * módulos, para o navegador pedir todos de uma vez, em vez de descobrir um dentro do outro. O teste testes/versao.test.mjs
 * acusa o carimbo velho.
 */

import { createHash } from "node:crypto";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const PUBLICO = fileURLToPath(new URL("../publico/", import.meta.url));
const ler = (arquivo) => readFileSync(PUBLICO + arquivo, "utf8");

/** A marca de um arquivo no formato que o navegador confere sozinho, o do `integrity`. */
export const marcaDe = (corpo) => `sha256-${createHash("sha256").update(corpo).digest("base64")}`;

export function carimbar() {
  const modulos = ["app.js", ...readdirSync(`${PUBLICO}js`).sort().map((nome) => `js/${nome}`)];
  const pagina = ler("index.html").replace(/(?:<link rel="modulepreload"[^>]*>\n)+/, modulos.map((m) => `<link rel="modulepreload" href="${m}">\n`).join(""));
  const arquivos = [...modulos, "estilo.css", "fontes/archivo.woff2", "fontes/neon.woff2", "icones/icone.svg", "icones/icone-192.png", "icones/aviso.png", "manifest.webmanifest"];
  // A página entra como "/": o endereço /index.html leva a ela, e um desvio não pode ficar guardado.
  const lista = [["", pagina], ...arquivos.map((arquivo) => [arquivo, readFileSync(PUBLICO + arquivo)])].map(([endereco, corpo]) => `  "/${endereco}": "${marcaDe(corpo)}",\n`).join("");
  const sw = ler("sw.js")
    .replace(/^const VERSAO = .*;$/m, `const VERSAO = "${createHash("sha256").update(lista).digest("hex").slice(0, 10)}";`)
    .replace(/^const ARQUIVOS = \{[\s\S]*?\};$/m, `const ARQUIVOS = {\n${lista}};`);
  return { "index.html": pagina, "sw.js": sw };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) for (const [arquivo, texto] of Object.entries(carimbar())) writeFileSync(PUBLICO + arquivo, texto);
