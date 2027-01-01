/**
 * O app inteiro numa porta deste computador, para os testes: os arquivos de publico/, o servidor de verdade com um banco
 * de mentira, e o TMDB, a API dos links, o site do Claro tv+, a IA e o serviço de avisos de mentira. Para abrir à mão no navegador: node
 * testes/casa.mjs
 */

import { createServer } from "node:http";
import { fileURLToPath } from "node:url";
import { arquivosDoApp } from "../ferramentas/empacotar.mjs";
import { montar } from "../servidor/index.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { responderClaro } from "./claro_de_mentira.mjs";
import { responderLinks, responderTmdb } from "./tmdb_de_mentira.mjs";

export const DA_IA = "Em Londres, uma mulher toca um café que ninguém visita. Entre uma confusão e outra com a família, ela conta para a câmera tudo o que esconde dos outros.";

/**
 * Sobe a casa, com o `aplicativo` do ajudante que o celular baixa, {corpo, versao}, se houver. A de quem foi convidado usa as chaves do
 * banco `comum`, o de outra casa. No meio do teste, `mundo.mudar` troca um título do TMDB, `mundo.claro` é o que o Claro tv+ tem, ou a
 * promessa disso, `mundo.fora` tira a internet do celular, `mundo.ouvir(caminho, corpo)` é o que o servidor recebe no lugar do que lhe
 * mandaram, `mundo.pedidos` e `mundo.respondidos` são os que chegaram e os que já tiveram resposta, `mundo.arquivos` são os arquivos do app
 * que estão no ar, `mundo.relogio(hora)` é a batida do relógio do Worker, `mundo.aoAvisar(corpo)` recebe o que o servidor manda ao serviço
 * de avisos do celular e `mundo.ia(pedido)` é o que a IA responde ao que o servidor lhe dá: o trecho de um artigo ou, em partes, a
 * pergunta e a foto da tela da TV.
 */
export async function abrirCasa({ porta = 0, convite, comum, aplicativo } = {}) {
  const mundo = { mudar: {}, claro: [], fora: false, ouvir: (_caminho, corpo) => corpo, pedidos: [], respondidos: [], arquivos: arquivosDoApp(), ia: () => DA_IA };
  const ambiente = { BANCO: bancoDeMentira(), COMUM: comum, CONVITE: convite, IA: { run: async (_modelo, { messages }) => ({ choices: [{ message: { content: await mundo.ia(messages.at(-1).content) } }] }) } };
  const servidor = montar(mundo.arquivos, aplicativo);
  mundo.relogio = (hora) => servidor.scheduled({ scheduledTime: hora }, ambiente);
  const http = createServer(async (req, res) => {
    const url = new URL(req.url, `http://localhost:${http.address().port}`);
    const pedido = `${req.method} ${url.pathname}${url.search}`;
    mundo.pedidos.push(pedido);
    if (/^\/(tmdb|links)\//.test(url.pathname)) {
      const [status, dados] = url.pathname.startsWith("/tmdb/") ? responderTmdb(url, mundo) : responderLinks(url, req.headers["x-api-key"]);
      res.writeHead(status, { "content-type": "application/json" });
      return res.end(JSON.stringify(dados));
    }
    if (url.pathname.startsWith("/avsclient/")) {
      const [status, dados] = responderClaro(url, req.headers, await mundo.claro);
      return res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(dados));
    }
    const pedacos = [];
    for await (const pedaco of req) pedacos.push(pedaco);
    const corpo = Buffer.concat(pedacos);
    if (url.pathname === "/avisos-do-navegador") {
      await mundo.aoAvisar(corpo);
      return res.writeHead(201).end();
    }
    if (mundo.fora) return req.socket.destroy();
    const resposta = await servidor.fetch(new Request(url, { method: req.method, headers: req.headers, body: corpo.length ? mundo.ouvir(url.pathname, corpo) : undefined }), ambiente);
    res.writeHead(resposta.status, Object.fromEntries(resposta.headers));
    res.end(Buffer.from(await resposta.arrayBuffer()));
    mundo.respondidos.push(pedido);
  });
  await new Promise((pronto) => http.listen(porta, "127.0.0.1", pronto));
  const endereco = `http://localhost:${http.address().port}`;
  Object.assign(ambiente, { TMDB: `${endereco}/tmdb`, LINKS: `${endereco}/links`, CLARO: endereco });
  return { endereco, mundo, banco: ambiente.BANCO, fechar: () => new Promise((pronto) => (http.closeAllConnections(), http.close(pronto))) };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) console.log((await abrirCasa({ porta: 8787 })).endereco);
