/**
 * Monta a pasta da versão que abre dentro do Claude: node ferramentas/para_o_claude.mjs PASTA
 *
 * É o mesmo app, sem o que só serve para instalar pelo Chrome (manifesto, ícones, funcionamento sem internet, cabeçalhos).
 * A pasta tem de ser nova: tudo o que estiver nela vai junto na publicação.
 */

import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const destino = process.argv[2];
if (!destino) throw new Error("Diga a pasta: node ferramentas/para_o_claude.mjs PASTA");

/** O que o Claude lê para achar o app quando a pessoa o procura. */
const RESUMO = "Lista pessoal de filmes e séries para assistir (watchlist), com o streaming em que cada um está no Brasil: Netflix, Prime Video, HBO Max e outros. "
  + "A pessoa busca e cadastra títulos, passeia pelos catálogos dos streamings, marca o que já viu e sorteia um quando não sabe o que ver. "
  + "Tem cara de videolocadora: letreiro de neon, caixinhas de filme em prateleiras de madeira e parede azul. Lembra o JustWatch e o Letterboxd, em português.";

mkdirSync(destino);
cpSync(fileURLToPath(new URL("../publico/", import.meta.url)), destino, { recursive: true });
for (const sobra of ["manifest.webmanifest", "sw.js", "_headers", "icones"]) rmSync(join(destino, sobra), { recursive: true });
const pagina = readFileSync(join(destino, "index.html"), "utf8")
  .replace(/^<link rel="(manifest|icon|apple-touch-icon)".*\n/gm, "")
  .replace("</title>\n", `</title>\n<meta name="claude:search" content="${RESUMO}">\n`);
writeFileSync(join(destino, "index.html"), pagina);
