/**
 * O app inteiro numa porta deste computador, para os testes: os arquivos de publico/, o servidor de verdade com um banco
 * de mentira e o TMDB de mentira. Para abrir à mão no navegador: node testes/casa.mjs
 */

import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import servidor from "../servidor/index.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { responderTmdb } from "./tmdb_de_mentira.mjs";

const PUBLICO = fileURLToPath(new URL("../publico/", import.meta.url));
const TIPOS = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2", ".webmanifest": "application/manifest+json" };

async function arquivo(pedido) {
  const { pathname } = new URL(pedido.url);
  const caminho = normalize(join(PUBLICO, pathname === "/" ? "index.html" : pathname));
  if (!caminho.startsWith(PUBLICO)) return new Response("", { status: 404 });
  try {
    return new Response(await readFile(caminho), { headers: { "content-type": TIPOS[extname(caminho)] || "application/octet-stream" } });
  } catch {
    return new Response("", { status: 404 });
  }
}

/** Sobe a casa. `mundo.mudar` troca um título do TMDB no meio do teste; `mundo.fora` tira a internet do celular. */
export async function abrirCasa({ porta = 0, convite } = {}) {
  const mundo = { mudar: {}, fora: false, pedidos: [] };
  const ambiente = { BANCO: bancoDeMentira(), ARQUIVOS: { fetch: arquivo }, CONVITE: convite };
  const http = createServer(async (req, res) => {
    const url = new URL(req.url, `http://localhost:${http.address().port}`);
    mundo.pedidos.push(`${req.method} ${url.pathname}${url.search}`);
    if (url.pathname.startsWith("/tmdb/")) {
      const [status, dados] = responderTmdb(url, mundo);
      res.writeHead(status, { "content-type": "application/json" });
      return res.end(JSON.stringify(dados));
    }
    if (mundo.fora) return req.socket.destroy();
    const pedacos = [];
    for await (const pedaco of req) pedacos.push(pedaco);
    const resposta = await servidor.fetch(new Request(url, { method: req.method, headers: req.headers, body: pedacos.length ? Buffer.concat(pedacos) : undefined }), ambiente);
    res.writeHead(resposta.status, Object.fromEntries(resposta.headers));
    res.end(Buffer.from(await resposta.arrayBuffer()));
  });
  await new Promise((pronto) => http.listen(porta, "127.0.0.1", pronto));
  const endereco = `http://localhost:${http.address().port}`;
  ambiente.TMDB = `${endereco}/tmdb`;
  return { endereco, mundo, fechar: () => new Promise((pronto) => (http.closeAllConnections(), http.close(pronto))) };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) console.log((await abrirCasa({ porta: 8787 })).endereco);
