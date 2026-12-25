/**
 * O servidor do Quero Ver, um Worker da Cloudflare. Faz três coisas, todas em /api (o resto do endereço são os arquivos do
 * app, que o arquivos.js entrega):
 *
 * - guarda a lista na internet, para ela voltar inteira num celular novo ou resetado (POST /api/trocar);
 * - confere quem entra: o app tem um dono só, que cria a senha na primeira vez (/api/comecar, /api/entrar, /api/senha), e,
 *   com um CONVITE nos segredos do Worker, só pelo link que o traz: sem isso, a senha seria de quem achasse o endereço antes;
 * - pergunta ao TMDB no lugar do celular, para a chave nunca sair daqui (GET /api/tmdb/..., PUT /api/chave).
 *
 * O banco é o D1. A senha e o passe de cada aparelho ficam nele só embaralhados (hash).
 */

import { entregar } from "./arquivos.js";

const TMDB = "https://api.themoviedb.org/3";

/** O que o app pergunta ao TMDB; qualquer outro caminho é recusado. */
const PERGUNTAS = /^(search\/multi|(movie|tv)\/\d+(\/watch\/providers|\/recommendations)?|tv\/\d+\/season\/\d+|collection\/\d+|discover\/(movie|tv)|watch\/providers\/(movie|tv))$/;

const ID_DE_ITEM = /^(titulos|ajustes)\/[A-Za-z0-9_.~:@+-]{1,150}$/;
/** Em cada direção. Cem fichas gastam uns 2 ms de processador, e o plano grátis da Cloudflare dá 10 por pedido. */
const ITENS_POR_VEZ = 100;
const UM_ANO = 60 * 60 * 24 * 365;

/** Dez senhas erradas fecham a porta por 15 minutos. */
const ERROS_ATE_FECHAR = 10;
const PORTA_FECHADA = 15 * 60 * 1000;
const MENOR_SENHA = 6;

const TABELAS = [
  "CREATE TABLE IF NOT EXISTS itens (id TEXT PRIMARY KEY, dados TEXT NOT NULL, mudou INTEGER NOT NULL, ordem INTEGER NOT NULL)",
  "CREATE INDEX IF NOT EXISTS itens_por_ordem ON itens (ordem)",
  "CREATE TABLE IF NOT EXISTS segredos (nome TEXT PRIMARY KEY, valor TEXT NOT NULL)",
  "CREATE TABLE IF NOT EXISTS passes (marca TEXT PRIMARY KEY, criado INTEGER NOT NULL)",
];

/** O erro que o app sabe explicar: o número do HTTP e uma palavra. */
class Recusa extends Error {
  constructor(status, erro) {
    super(erro);
    this.status = status;
  }
}

const responder = (dados, status = 200, cabecalhos = {}) =>
  new Response(JSON.stringify(dados), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...cabecalhos },
  });

const emHexa = (bytes) => [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, "0")).join("");
const deHexa = (texto) => Uint8Array.from(texto.match(/../g), (par) => parseInt(par, 16));
const sortear = (quantos) => emHexa(crypto.getRandomValues(new Uint8Array(quantos)));
const marcaDo = async (passe) => emHexa(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(passe)));

/** O embaralhado da senha. As 10 mil voltas gastam uns 2 dos 10 ms de processador do plano grátis; 100 mil passariam. */
async function embaralhar(senha, sal) {
  const chave = await crypto.subtle.importKey("raw", new TextEncoder().encode(senha.normalize("NFC")), "PBKDF2", false, ["deriveBits"]);
  return emHexa(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: deHexa(sal), iterations: 10_000 }, chave, 256));
}

function iguais(a, b) {
  if (a.length !== b.length) return false;
  let diferenca = 0;
  for (let i = 0; i < a.length; i++) diferenca |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diferenca === 0;
}

const bancosProntos = new WeakSet();

async function prepararBanco(banco) {
  if (bancosProntos.has(banco)) return;
  await banco.batch(TABELAS.map((t) => banco.prepare(t)));
  bancosProntos.add(banco);
}

const segredos = (banco) => ({
  async ler(nome) {
    return (await banco.prepare("SELECT valor FROM segredos WHERE nome = ?1").bind(nome).first())?.valor ?? null;
  },
  async guardar(nome, valor) {
    await banco.prepare("INSERT INTO segredos (nome, valor) VALUES (?1, ?2) ON CONFLICT (nome) DO UPDATE SET valor = excluded.valor").bind(nome, valor).run();
  },
  /** Guarda só se ainda não existe; diz se guardou. Duas primeiras vezes ao mesmo tempo não criam duas senhas. */
  async criar(nome, valor) {
    const feito = await banco.prepare("INSERT INTO segredos (nome, valor) VALUES (?1, ?2) ON CONFLICT (nome) DO NOTHING").bind(nome, valor).run();
    return feito.meta.changes > 0;
  },
});

async function corpoDo(pedido) {
  const dados = await pedido.json().catch(() => null);
  if (!dados || typeof dados !== "object") throw new Recusa(400, "pedido");
  return dados;
}

function senhaDo(valor) {
  if (typeof valor !== "string" || valor.length < MENOR_SENHA || valor.length > 200) throw new Recusa(400, "senha-curta");
  return valor;
}

async function senhaNova(senha) {
  const sal = sortear(16);
  return `${sal}:${await embaralhar(senha, sal)}`;
}

/** Confere a senha contando os erros; o acerto zera a conta. */
async function conferirSenha(banco, senha) {
  const gaveta = segredos(banco);
  const guardada = await gaveta.ler("senha");
  if (!guardada) throw new Recusa(409, "sem-senha");
  const agora = Date.now();
  let erros = JSON.parse((await gaveta.ler("erros")) || '{"vezes":0,"desde":0}');
  if (agora - erros.desde > PORTA_FECHADA) erros = { vezes: 0, desde: agora };
  if (erros.vezes >= ERROS_ATE_FECHAR) throw new Recusa(429, "espera");
  const [sal, embaralhada] = guardada.split(":");
  if (typeof senha !== "string" || senha.length > 200 || !iguais(await embaralhar(senha, sal), embaralhada)) {
    await gaveta.guardar("erros", JSON.stringify({ vezes: erros.vezes + 1, desde: erros.vezes ? erros.desde : agora }));
    throw new Recusa(403, "senha");
  }
  if (erros.vezes) await gaveta.guardar("erros", '{"vezes":0,"desde":0}');
}

/** Um passe novo para este aparelho, num cookie que a página não lê. */
async function comPasse(banco) {
  const passe = sortear(32);
  await banco.prepare("INSERT INTO passes (marca, criado) VALUES (?1, ?2)").bind(await marcaDo(passe), Date.now()).run();
  return responder({ ok: true }, 200, { "set-cookie": cookieDo(passe, UM_ANO) });
}

const cookieDo = (passe, segundos) => `passe=${passe}; Max-Age=${segundos}; Path=/api; HttpOnly; Secure; SameSite=Strict`;
const passeDo = (pedido) => (pedido.headers.get("cookie") || "").match(/(?:^|;\s*)passe=([0-9a-f]{64})/)?.[1] || null;

async function exigirPasse(pedido, banco) {
  const passe = passeDo(pedido);
  const achado = passe && (await banco.prepare("SELECT 1 AS sim FROM passes WHERE marca = ?1").bind(await marcaDo(passe)).first());
  if (!achado) throw new Recusa(401, "entrar");
  return passe;
}

/** Recebe o que mudou no aparelho e devolve o que mudou nos outros desde a última vez. Vale a mudança mais nova. */
async function trocar(pedido, banco) {
  const { desde, mudancas } = await corpoDo(pedido);
  if (!Number.isInteger(desde) || desde < 0 || !Array.isArray(mudancas) || mudancas.length > ITENS_POR_VEZ) throw new Recusa(400, "pedido");
  for (const m of mudancas) {
    const inteiro = m && ID_DE_ITEM.test(m.id) && Number.isInteger(m.mudou) && (m.dados === null || (typeof m.dados === "object" && !Array.isArray(m.dados)));
    if (!inteiro) throw new Recusa(400, "pedido");
  }
  if (mudancas.length) {
    // Uma consulta só para todas: o plano grátis deixa fazer 50 por pedido.
    await banco.prepare(`
      INSERT INTO itens (id, dados, mudou, ordem)
      SELECT value ->> 'id', value -> 'dados', value ->> 'mudou', (SELECT COALESCE(MAX(ordem), 0) FROM itens) + key + 1
      FROM json_each(?1) WHERE true
      ON CONFLICT (id) DO UPDATE SET dados = excluded.dados, mudou = excluded.mudou, ordem = excluded.ordem
      WHERE excluded.mudou >= itens.mudou`).bind(JSON.stringify(mudancas)).run();
  }
  const { results } = await banco.prepare("SELECT id, dados, mudou, ordem FROM itens WHERE ordem > ?1 ORDER BY ordem LIMIT ?2").bind(desde, ITENS_POR_VEZ).all();
  return responder({
    itens: results.map((i) => ({ id: i.id, dados: JSON.parse(i.dados), mudou: i.mudou })),
    ate: results.length ? results[results.length - 1].ordem : desde,
    temMais: results.length === ITENS_POR_VEZ,
  });
}

/** A pergunta ao TMDB com a chave da pessoa. Serve tanto a "Chave da API" quanto o "Token de leitura", que começa com eyJ. */
function perguntarAoTmdb(ambiente, chave, caminho, params = new URLSearchParams()) {
  const endereco = new URL(`${ambiente.TMDB || TMDB}/${caminho}`);
  for (const [nome, valor] of params) if (nome !== "api_key") endereco.searchParams.append(nome, valor);
  const porToken = chave.startsWith("eyJ");
  if (!porToken) endereco.searchParams.set("api_key", chave);
  return fetch(endereco, { headers: { accept: "application/json", ...(porToken && { authorization: `Bearer ${chave}` }) } }).catch(() => {
    throw new Recusa(502, "fora");
  });
}

async function tmdb(url, ambiente) {
  const caminho = url.pathname.slice("/api/tmdb/".length);
  if (!PERGUNTAS.test(caminho)) throw new Recusa(404, "sumiu");
  const chave = await segredos(ambiente.BANCO).ler("tmdb");
  if (!chave) throw new Recusa(424, "chave");
  const resposta = await perguntarAoTmdb(ambiente, chave, caminho, url.searchParams);
  if (resposta.status === 401) throw new Recusa(424, "chave");
  if (resposta.status === 404) throw new Recusa(404, "sumiu");
  if (resposta.status === 429) throw new Recusa(429, "devagar");
  if (!resposta.ok) throw new Recusa(502, "fora");
  // O próprio celular guarda a resposta: voltar à mesma tela é na hora e não pergunta de novo.
  const validade = caminho.startsWith("watch/providers/") ? 86_400 : 3_600;
  return new Response(resposta.body, { headers: { "content-type": "application/json; charset=utf-8", "cache-control": `private, max-age=${validade}` } });
}

async function guardarChave(pedido, ambiente) {
  const chave = String((await corpoDo(pedido)).chave ?? "").trim();
  if (!/^[\w.-]{20,600}$/.test(chave)) throw new Recusa(422, "chave");
  const resposta = await perguntarAoTmdb(ambiente, chave, "configuration");
  if (resposta.status === 401) throw new Recusa(422, "chave");
  if (!resposta.ok) throw new Recusa(502, "fora");
  await segredos(ambiente.BANCO).guardar("tmdb", chave);
  return responder({ ok: true });
}

async function atender(pedido, ambiente) {
  const url = new URL(pedido.url);
  const banco = ambiente.BANCO;
  await prepararBanco(banco);
  switch (`${pedido.method} ${url.pathname}`) {
    case "GET /api/estado": {
      const gaveta = segredos(banco);
      const temSenha = Boolean(await gaveta.ler("senha"));
      return responder({ app: "quero-ver", temSenha, temChave: Boolean(await gaveta.ler("tmdb")), pedeConvite: !temSenha && Boolean(ambiente.CONVITE) });
    }
    case "POST /api/comecar": {
      const { senha, convite } = await corpoDo(pedido);
      if (ambiente.CONVITE && !iguais(String(convite), ambiente.CONVITE)) throw new Recusa(403, "convite");
      if (!(await segredos(banco).criar("senha", await senhaNova(senhaDo(senha))))) throw new Recusa(409, "ja-tem");
      return comPasse(banco);
    }
    case "POST /api/entrar":
      await conferirSenha(banco, (await corpoDo(pedido)).senha);
      return comPasse(banco);
  }
  const passe = await exigirPasse(pedido, banco);
  switch (`${pedido.method} ${url.pathname}`) {
    case "POST /api/trocar":
      return trocar(pedido, banco);
    case "PUT /api/chave":
      return guardarChave(pedido, ambiente);
    case "POST /api/senha": {
      // Senha nova tira o passe dos outros aparelhos: é o jeito de fechar a porta de um celular perdido.
      const { atual, nova } = await corpoDo(pedido);
      senhaDo(nova);
      await conferirSenha(banco, atual);
      await segredos(banco).guardar("senha", await senhaNova(nova));
      await banco.prepare("DELETE FROM passes").run();
      return comPasse(banco);
    }
    case "POST /api/sair":
      await banco.prepare("DELETE FROM passes WHERE marca = ?1").bind(await marcaDo(passe)).run();
      return responder({ ok: true }, 200, { "set-cookie": cookieDo("", 0) });
  }
  if (pedido.method === "GET" && url.pathname.startsWith("/api/tmdb/")) return tmdb(url, ambiente);
  throw new Recusa(404, "sumiu");
}

/** O Worker inteiro, com os arquivos do app; quem os põe é o ferramentas/empacotar.mjs. */
export const montar = (arquivos) => ({
  async fetch(pedido, ambiente) {
    if (!new URL(pedido.url).pathname.startsWith("/api/")) return entregar(arquivos, pedido);
    try {
      return await atender(pedido, ambiente);
    } catch (erro) {
      if (erro instanceof Recusa) return responder({ erro: erro.message }, erro.status);
      console.error("erro no servidor:", erro?.message);
      return responder({ erro: "fora" }, 500);
    }
  },
});
