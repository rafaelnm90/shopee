/**
 * O app inteiro numa porta deste computador, para os testes: os arquivos de publico/, o servidor de verdade com um banco
 * de mentira, e o TMDB e a API dos links de mentira. Para abrir à mão no navegador: node testes/casa.mjs
 */

import { createServer } from "node:http";
import { fileURLToPath } from "node:url";
import { arquivosDoApp } from "../ferramentas/empacotar.mjs";
import { montar } from "../servidor/index.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { responderLinks, responderTmdb } from "./tmdb_de_mentira.mjs";

/**
 * Sobe a casa. No meio do teste, `mundo.mudar` troca um título do TMDB, `mundo.fora` tira a internet do celular e
 * `mundo.arquivos` são os arquivos do app que estão no ar.
 */
export async function abrirCasa({ porta = 0, convite } = {}) {
  const mundo = { mudar: {}, fora: false, pedidos: [], arquivos: arquivosDoApp() };
  const ambiente = { BANCO: bancoDeMentira(), CONVITE: convite };
  const servidor = montar(mundo.arquivos);
  const http = createServer(async (req, res) => {
    const url = new URL(req.url, `http://localhost:${http.address().port}`);
    mundo.pedidos.push(`${req.method} ${url.pathname}${url.search}`);
    if (/^\/(tmdb|links)\//.test(url.pathname)) {
      const [status, dados] = url.pathname.startsWith("/tmdb/") ? responderTmdb(url, mundo) : responderLinks(url, req.headers["x-api-key"]);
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
  Object.assign(ambiente, { TMDB: `${endereco}/tmdb`, LINKS: `${endereco}/links` });
  return { endereco, mundo, fechar: () => new Promise((pronto) => (http.closeAllConnections(), http.close(pronto))) };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) console.log((await abrirCasa({ porta: 8787 })).endereco);
