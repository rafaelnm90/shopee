/**
 * Os títulos da lista que ainda estão em outra língua, e o jeito de escrever o que falta:
 *
 *   node ferramentas/em_portugues.mjs            mostra os da lista sem sinopse em português e os que têm só o nome original
 *   node ferramentas/em_portugues.mjs ARQUIVO    põe as entradas do arquivo na tabela do publico/js/em_portugues.js, uma por linha, no
 *                                                formato dela, cada uma no lugar do seu número; a que já está lá é trocada
 *
 * O primeiro só lê o banco, e o que ele mostra é a lista de uma pessoa: não vai a commit nem a registro público. Pede o
 * CLOUDFLARE_API_TOKEN e o CLOUDFLARE_ACCOUNT_ID, como o wrangler. Depois do segundo, node ferramentas/versao.mjs.
 */

import { readFileSync, writeFileSync } from "node:fs";
import { argv } from "node:process";
import { fileURLToPath } from "node:url";
import { emPortugues } from "../publico/js/em_portugues.js";

const MODULO = fileURLToPath(new URL("../publico/js/em_portugues.js", import.meta.url));
const COMECO = "const TABELA = `\n";
const FIM = "\n`;\n";
const LARGURA = 140;

/** Uma entrada em linhas de até 140 letras, as de baixo começando com dois espaços. */
function emLinhas(entrada) {
  const linhas = [""];
  for (const palavra of entrada.trim().split(/\s+/)) {
    const comEla = `${linhas.at(-1)} ${palavra}`.replace(/^ (?! )/, "");
    if (comEla.length <= LARGURA) linhas[linhas.length - 1] = comEla;
    else linhas.push(`  ${palavra}`);
  }
  return linhas.join("\n");
}

/** O módulo com estas entradas na tabela. */
export function comEntradas(modulo, novas) {
  const inicio = modulo.indexOf(COMECO) + COMECO.length;
  const fim = modulo.lastIndexOf(FIM);
  const chave = (entrada) => entrada.match(/^[fs]\d+(?= )/)?.[0];
  const tabela = new Map([...modulo.slice(inicio, fim).split(/\n(?! )/), ...novas.map(emLinhas)].map((entrada) => [chave(entrada), entrada]));
  if (tabela.has(undefined)) throw new Error(`entrada sem número: ${tabela.get(undefined)}`);
  const numero = ([entrada]) => Number(entrada.slice(1));
  return modulo.slice(0, inicio) + [...tabela].sort((a, b) => numero(a) - numero(b)).map(([, entrada]) => entrada).join("\n") + modulo.slice(fim);
}

async function daLista() {
  const { CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID } = process.env;
  const pedir = async (caminho, corpo) => {
    const resposta = await fetch(`https://api.cloudflare.com/client/v4/accounts/${CLOUDFLARE_ACCOUNT_ID}/d1/database${caminho}`, {
      method: corpo ? "POST" : "GET",
      headers: { authorization: `Bearer ${CLOUDFLARE_API_TOKEN}`, "content-type": "application/json" },
      body: corpo && JSON.stringify(corpo),
    });
    const { success, result, errors } = await resposta.json();
    if (!success) throw new Error(`a Cloudflare respondeu ${resposta.status}: ${JSON.stringify(errors)}`);
    return result;
  };
  const { uuid } = (await pedir("?name=quero-ver")).find((banco) => banco.name === "quero-ver");
  const [{ results }] = await pedir(`/${uuid}/query`, { sql: "SELECT dados FROM itens WHERE id LIKE 'titulos/%' AND dados <> 'null'" });
  return results.map(({ dados }) => emPortugues(JSON.parse(dados)));
}

if (argv[1] === fileURLToPath(import.meta.url)) {
  const [, , arquivo] = argv;
  if (arquivo) writeFileSync(MODULO, comEntradas(readFileSync(MODULO, "utf8"), readFileSync(arquivo, "utf8").split("\n").filter((linha) => linha.trim())));
  else {
    const lista = await daLista();
    const dizer = (oQue, quais) => console.log(`${oQue}: ${quais.length}\n${quais.map((t) => `  ${t.id} ${t.original || t.titulo} (${t.ano || "?"})${t.sinopseEmPortugues ? ", com o resumo da Wikipédia" : ""}`).join("\n")}`);
    dizer(`dos ${lista.length} da lista, sem sinopse em português`, lista.filter((t) => !t.sinopse || t.sinopseEmIngles));
    dizer("só com o nome original", lista.filter((t) => t.titulo === (t.original || t.titulo)));
  }
}
