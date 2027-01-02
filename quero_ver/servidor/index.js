/**
 * O servidor do Quero Ver, um Worker da Cloudflare. Faz oito coisas, quase todas em /api (o resto do endereço são os arquivos
 * do app, que o arquivos.js entrega):
 *
 * - guarda a lista na internet, para ela voltar inteira num celular novo ou resetado (POST /api/trocar);
 * - confere quem entra: o app tem um dono só, que cria a senha na primeira vez (/api/comecar, /api/entrar, /api/senha), e,
 *   com um CONVITE nos segredos do Worker, só pelo link que o traz: sem isso, a senha seria de quem achasse o endereço antes;
 * - pergunta ao TMDB no lugar do celular, para a chave nunca sair daqui (GET /api/tmdb/..., PUT /api/chave);
 * - sabe a página de cada título dentro dos streamings, para o Abrir cair nela, e os lugares que o TMDB não conhece
 *   (GET /api/links/..., PUT /api/links/chave);
 * - escreve em português a sinopse que o TMDB só tem em inglês (GET e POST /api/sinopses/...; sinopses.js);
 * - pergunta no celular se a pessoa viu até o fim, na hora em que acaba (/api/avisos; avisos.js);
 * - marca sozinho o que ela vê na TV, pelo que o ajudante conta (/api/ajudante, /api/vendo; ajudante.js) ou pela foto da tela, no
 *   toque dela (foto.js), guarda o que passou sem ninguém dizer que era ela, até a resposta (perguntas.js), e põe na TV o que ela
 *   escolheu (entrega.js) ou um episódio atrás do outro (/api/mistura; mistura.js);
 * - confere todo dia as séries que esperam episódio, e avisa quando sai (episodios_novos.js).
 *
 * O banco é o D1. A senha e o passe de cada aparelho ficam nele só embaralhados (hash).
 *
 * Outra pessoa tem o app dela: este mesmo servidor noutro endereço, com a lista e a senha num BANCO só dela. Do banco de quem a convidou,
 * o COMUM, ela só usa as chaves e o que não é de ninguém: as páginas dos títulos nos streamings e as sinopses já escritas.
 */

import { TABELAS_DAS_LEITURAS, anotarADepuracao } from "./a_fundo.js";
import { TABELAS_DO_AJUDANTE, abriu, ajudanteDo, ajudantes, comoVai, convidar, desligar, foiVerNaTv, ligar, olhou, sair, tocou } from "./ajudante.js";
import { entregar } from "./arquivos.js";
import { TABELAS_DOS_AVISOS, chaveDosAvisos, lembrarCelular, mandarAvisos, marcarAvisos, responderAviso, testarAviso } from "./avisos.js";
import { TABELAS_DO_CLARO, cuidarDoClaro, paginaNoClaro } from "./claro.js";
import { TABELAS_DA_COTA, contarPergunta, sobramPoucas } from "./cota.js";
import { conferirALista } from "./conferencia.js";
import { disseAoDesligar } from "./desligar.js";
import { chegouOEndereco } from "./entrega.js";
import { conferirEpisodios } from "./episodios_novos.js";
import { lerAFoto, verATela } from "./foto.js";
import { oVolume } from "./infravermelho.js";
import { comecarMistura, seguirMistura, soEste } from "./mistura.js";
import { respondeu } from "./perguntas.js";
import { cuidarDasSaidas } from "./saidas.js";
import { emHexa, iguais, lerJson, marcaDo, segredos, sortear } from "./segredos.js";
import { TABELAS_DAS_SINOPSES, escreverSinopse, sinopseGuardada } from "./sinopses.js";
import { TABELAS_DO_TOP_10, top10 } from "./top10.js";
import { anotarProcura } from "./tv.js";
import { comoSeOuve } from "../publico/js/por_streaming.js";
import { COM_TOP_10, NOS_LINKS, paginaNoServico } from "../publico/js/servicos.js";

const TMDB = "https://api.themoviedb.org/3";
/** A Streaming Availability API, do Movie of the Night. O plano grátis dá mil perguntas por mês e deixa guardar as respostas. */
const LINKS = "https://api.movieofthenight.com/v4";

/** O que o app pergunta ao TMDB; qualquer outro caminho é recusado. */
const PERGUNTAS = /^(search\/(multi|movie|tv|person)|person\/\d+|(movie|tv)\/\d+(\/watch\/providers|\/recommendations)?|tv\/\d+\/season\/\d+|collection\/\d+|discover\/(movie|tv)|watch\/providers\/(movie|tv))$/;

const ID_DE_ITEM = /^(titulos|ajustes)\/[A-Za-z0-9_.~:@+-]{1,150}$/;
/** Quantas mudanças cabem num pedido do aparelho: cada uma é conferida, e o plano grátis da Cloudflare dá 10 ms de processador. */
const RECEBE_POR_VEZ = 100;
/** E quantas ele leva de volta: 250 fichas, que saem como estão no banco, gastam uns 4 ms. */
const MANDA_POR_VEZ = 250;
const UM_ANO = 60 * 60 * 24 * 365;

const UMA_HORA = 60 * 60 * 1000;
const UM_DIA = 24 * UMA_HORA;
/**
 * Por quanto tempo vale o que a API dos links disse de um título. Ela dá mil perguntas por mês, e o TMDB, que não as gasta, diz todo dia em
 * que streamings ele está: a página já achada e o "em lugar nenhum" valem por um mês. Volta antes a pergunta que só ela responde: a página
 * que falta, que no título que acabou de estrear pode chegar a qualquer dia, e se continua lá o que o TMDB não acha.
 */
const VALIDADE_DOS_LINKS = 30 * UM_DIA;
const VALIDADE_DO_QUE_MUDA = 7 * UM_DIA;
const VALIDADE_NA_ESTREIA = 4 * UM_DIA;
/** Antes desta hora só se perguntava pelo Brasil: a página que falta numa resposta guardada até ali pode estar na de outro país. */
const DE_TODOS_OS_PAISES_DESDE = Date.UTC(2027, 0, 1, 5, 7);
/** Até quantos títulos guardados sobram perguntas do mês para os novos e para os episódios. Com mais, as validades crescem com eles. */
const CABEM_NO_MES = 500;
/** As dos episódios de uma série, que ficam só no celular, em segundos: a que ainda ganha episódio e a que já acabou. */
const VALIDADE_DOS_EPISODIOS = 7 * 24 * 60 * 60;
const VALIDADE_DOS_DA_QUE_ACABOU = 30 * 24 * 60 * 60;
/** Os jeitos de ver que a API dos links conhece, do melhor ao pior: a mesma página pode vir em mais de um. */
const JEITOS_DE_VER = ["free", "subscription", "addon", "rent", "buy"];
/** Com as perguntas do mês acabadas ou a chave recusada, o servidor espera isto para perguntar de novo. */
const PAUSA_DOS_LINKS = UMA_HORA;
/** Quanto uma pergunta dos links pode demorar, a dos episódios, que vem com a resposta inteira para o celular, e a espera antes de repetir a que foi recusada pela pressa. */
const ESPERA_DOS_LINKS = 20_000;
const ESPERA_DOS_EPISODIOS = 60_000;
const FOLGA_DOS_LINKS = 1500;

/** Dez senhas erradas fecham a porta por 15 minutos. */
const ERROS_ATE_FECHAR = 10;
const PORTA_FECHADA = 15 * 60 * 1000;
const MENOR_SENHA = 6;

const TABELAS = [
  "CREATE TABLE IF NOT EXISTS itens (id TEXT PRIMARY KEY, dados TEXT NOT NULL, mudou INTEGER NOT NULL, ordem INTEGER NOT NULL)",
  "CREATE INDEX IF NOT EXISTS itens_por_ordem ON itens (ordem)",
  "CREATE TABLE IF NOT EXISTS segredos (nome TEXT PRIMARY KEY, valor TEXT NOT NULL)",
  "CREATE TABLE IF NOT EXISTS passes (marca TEXT PRIMARY KEY, criado INTEGER NOT NULL)",
  "CREATE TABLE IF NOT EXISTS links (titulo TEXT PRIMARY KEY, opcoes TEXT NOT NULL, em INTEGER NOT NULL)",
  ...TABELAS_DOS_AVISOS,
  ...TABELAS_DO_AJUDANTE,
  ...TABELAS_DAS_LEITURAS,
  ...TABELAS_DO_CLARO,
  ...TABELAS_DAS_SINOPSES,
  ...TABELAS_DO_TOP_10,
  ...TABELAS_DA_COTA,
];

/** Onde ficam as chaves, os links e as sinopses: no banco de quem convidou a pessoa ou, sem convite de ninguém, no dela mesma. */
const comum = (ambiente) => ambiente.COMUM || ambiente.BANCO;

/** O erro que o app sabe explicar: o número do HTTP e uma palavra, o `motivo`. Em `veio`, o número que o serviço de fora respondeu. */
class Recusa extends Error {
  constructor(status, motivo, veio) {
    super(motivo);
    this.status = status;
    this.motivo = motivo;
    this.veio = veio;
  }
}

/** O aplicativo do ajudante, para o celular baixar e instalar. A `x-versao` é para o próprio ajudante, quando se atualiza. */
function entregarAplicativo(aplicativo) {
  if (!aplicativo) throw new Recusa(404, "sumiu");
  return new Response(aplicativo.corpo, {
    headers: {
      "content-type": "application/vnd.android.package-archive",
      "content-disposition": 'attachment; filename="ajudante-do-quero-ver.apk"',
      "cache-control": "no-store",
      "x-content-type-options": "nosniff",
      "x-versao": String(aplicativo.versao),
    },
  });
}

const responderTexto = (json, status = 200, cabecalhos = {}) =>
  new Response(json, {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...cabecalhos },
  });
const responder = (dados, ...resto) => responderTexto(JSON.stringify(dados), ...resto);

const deHexa = (texto) => Uint8Array.from(texto.match(/../g), (par) => parseInt(par, 16));

/** O embaralhado da senha. As 10 mil voltas gastam uns 2 dos 10 ms de processador do plano grátis; 100 mil passariam. */
async function embaralhar(senha, sal) {
  const chave = await crypto.subtle.importKey("raw", new TextEncoder().encode(senha.normalize("NFC")), "PBKDF2", false, ["deriveBits"]);
  return emHexa(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: deHexa(sal), iterations: 10_000 }, chave, 256));
}

const bancosProntos = new WeakSet();

async function prepararBanco(banco) {
  if (bancosProntos.has(banco)) return;
  await banco.batch(TABELAS.map((t) => banco.prepare(t)));
  bancosProntos.add(banco);
}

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

async function exigirAjudante(pedido, banco) {
  const quem = await ajudanteDo(banco, pedido);
  if (!quem) throw new Recusa(401, "desligado");
  return quem;
}

/** Recebe o que mudou no aparelho e devolve o que mudou nos outros desde a última vez. Vale a mudança mais nova. */
async function trocar(pedido, banco) {
  const { desde, mudancas } = await corpoDo(pedido);
  if (!Number.isInteger(desde) || desde < 0 || !Array.isArray(mudancas) || mudancas.length > RECEBE_POR_VEZ) throw new Recusa(400, "pedido");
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
  const { results } = await banco.prepare("SELECT id, dados, mudou, ordem FROM itens WHERE ordem > ?1 ORDER BY ordem LIMIT ?2").bind(desde, MANDA_POR_VEZ).all();
  const itens = results.map(({ id, dados, mudou }) => `{"id":${JSON.stringify(id)},"mudou":${mudou},"dados":${dados}}`);
  return responderTexto(`{"itens":[${itens}],"ate":${results.at(-1)?.ordem ?? desde},"temMais":${results.length === MANDA_POR_VEZ}}`);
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

const chaveDoTmdb = (ambiente) => segredos(comum(ambiente)).ler("tmdb");

/** A pergunta ao TMDB com a chave guardada, e a resposta dele quando é uma que serve. */
async function comAChaveDele(ambiente, caminho, params, guardada = chaveDoTmdb(ambiente)) {
  const chave = await guardada;
  const semChave = () => new Recusa(424, ambiente.COMUM ? "chave-emprestada" : "chave");
  if (!chave) throw semChave();
  const resposta = await perguntarAoTmdb(ambiente, chave, caminho, params);
  if (resposta.status === 401) throw semChave();
  if (resposta.status === 404) throw new Recusa(404, "sumiu");
  if (resposta.status === 429) throw new Recusa(429, "devagar");
  if (!resposta.ok) throw new Recusa(502, "fora");
  return resposta;
}

/** O `perguntar` de quem faz muitas perguntas de uma vez. A chave é lida uma só: o plano grátis deixa fazer 50 consultas ao banco. */
function perguntador(ambiente) {
  let chave;
  return async (caminho, params) => (await comAChaveDele(ambiente, caminho, new URLSearchParams(params), (chave ??= chaveDoTmdb(ambiente)))).json();
}

async function tmdb(url, ambiente) {
  const caminho = url.pathname.slice("/api/tmdb/".length);
  if (!PERGUNTAS.test(caminho)) throw new Recusa(404, "sumiu");
  const resposta = await comAChaveDele(ambiente, caminho, url.searchParams);
  // O próprio celular guarda a resposta: voltar à mesma tela é na hora e não pergunta de novo.
  const validade = caminho.startsWith("watch/providers/") ? 86_400 : 3_600;
  return new Response(resposta.body, { headers: { "content-type": "application/json; charset=utf-8", "cache-control": `private, max-age=${validade}` } });
}

/** A chave que a pessoa colou, sem espaço em volta. */
async function chaveDo(pedido) {
  const chave = String((await corpoDo(pedido)).chave ?? "").trim();
  if (!/^[\w.-]{20,600}$/.test(chave)) throw new Recusa(422, "chave");
  return chave;
}

/** Quem usa as chaves de outra pessoa não as troca: elas são também o app dela. */
function exigirChavesProprias(ambiente) {
  if (ambiente.COMUM) throw new Recusa(403, "chave-emprestada");
}

async function guardarChave(pedido, ambiente) {
  exigirChavesProprias(ambiente);
  const chave = await chaveDo(pedido);
  const resposta = await perguntarAoTmdb(ambiente, chave, "configuration");
  if (resposta.status === 401) throw new Recusa(422, "chave");
  if (!resposta.ok) throw new Recusa(502, "fora", resposta.status);
  await segredos(ambiente.BANCO).guardar("tmdb", chave);
  return responder({ ok: true });
}

/* As páginas dos títulos nos streamings. Na gaveta dos segredos, `links` é {chave, desde} e `links-pausa`, {porque, ate}. */

/** O que o app precisa saber dos links: desde quando há chave, por que estão parados e se sobram `poucas` perguntas. Sem chave, null. */
async function estadoDosLinks(gaveta, banco) {
  const guardada = await lerJson(gaveta, "links");
  if (!guardada) return null;
  const pausa = await lerJson(gaveta, "links-pausa");
  return { desde: guardada.desde, parados: pausa?.ate > Date.now() ? pausa.porque : null, poucas: await sobramPoucas(banco) };
}

/**
 * O endereço de um título ("movie/2565") na API dos links: ele inteiro, em todos os países, que gastam a mesma pergunta que um só; ou, com
 * os `episodios`, cada um deles no Brasil, porque a de todos seria grande demais.
 */
const naApi = (titulo, { episodios = false } = {}) => `${encodeURIComponent(titulo)}?series_granularity=${episodios ? "episode&country=br" : "show"}`;

/** O que a API dos links responde. Null é o que ela não conhece. */
async function perguntarAosLinks(ambiente, chave, caminho, espera = ESPERA_DOS_LINKS) {
  const endereco = `${ambiente.LINKS || LINKS}/shows/${caminho}`;
  // O Worker não se apresenta sozinho, e há serviço que recusa quem chega sem User-Agent.
  const headers = { accept: "application/json", "user-agent": "lista-de-filmes/1.0", "x-api-key": chave };
  const pedir = () => fetch(endereco, { headers, signal: AbortSignal.timeout(espera) }).catch(() => {
    throw new Recusa(502, "fora");
  });
  let resposta = await pedir();
  // O mesmo 429 serve para a pressa e para a cota do mês: só o segundo seguido diz que ela acabou.
  if (resposta.status === 429) {
    await new Promise((segue) => setTimeout(segue, ambiente.FOLGA ?? FOLGA_DOS_LINKS));
    resposta = await pedir();
  }
  if (resposta.ok || resposta.status === 404) await contarPergunta(comum(ambiente));
  if (resposta.status === 404) return null;
  if (resposta.ok) return resposta;
  // A documentação não diz o número de cada recusa: o motivo que vem escrito desempata.
  const motivo = String((await resposta.json().catch(() => null))?.message ?? "");
  if ([402, 429].includes(resposta.status) || /quota|limit/i.test(motivo)) throw new Recusa(429, "cota");
  if ([401, 403].includes(resposta.status) || /api.?key/i.test(motivo)) throw new Recusa(424, "chave");
  throw new Recusa(502, "fora", resposta.status);
}

/** Faz a pergunta aos links com a chave guardada. Depois de uma recusa, ninguém pergunta de novo por um tempo. */
async function comAChaveDosLinks(ambiente, perguntar) {
  const gaveta = segredos(comum(ambiente));
  const agora = Date.now();
  const { chave } = (await lerJson(gaveta, "links")) || {};
  if (!chave) throw new Recusa(424, "chave");
  const pausa = await lerJson(gaveta, "links-pausa");
  if (pausa?.ate > agora) throw new Recusa(pausa.porque === "cota" ? 429 : 424, pausa.porque);
  return perguntar(chave).catch(async (erro) => {
    if (erro instanceof Recusa && erro.motivo !== "fora") await gaveta.guardar("links-pausa", JSON.stringify({ porque: erro.motivo, ate: agora + PAUSA_DOS_LINKS }));
    throw erro;
  });
}

const ehEndereco = (link) => /^https:\/\/\S+$/.test(link);

/**
 * A página do título nos streamings de que a API não soube a do Brasil, do `daqui`: o código dele é o mesmo em todos os países, e vale a
 * que mais deles dão. O `tipo` "fora" é porque ela só diz o endereço: se ele está lá no Brasil, quem sabe é o TMDB.
 */
function paginasDeFora(outros, daqui) {
  const aPagina = (servico, link) => NOS_LINKS[servico] && paginaNoServico({ s: NOS_LINKS[servico] }, link);
  const jaTemos = new Set(daqui.filter(({ servico, link }) => aPagina(servico, link)).map(({ servico }) => servico));
  const votos = new Map();
  for (const { service, link } of Object.values(outros).flat()) {
    const pagina = !jaTemos.has(service?.id) && aPagina(service?.id, link);
    if (pagina) votos.set(`${service.id} ${pagina}`, (votos.get(`${service.id} ${pagina}`) || 0) + 1);
  }
  const eleitas = new Map([...votos].sort(([, a], [, b]) => a - b).map(([voto]) => voto.split(" ")));
  return [...eleitas].map(([servico, link]) => ({ servico, link, video: null, tipo: "fora" }));
}

/**
 * As páginas de um título nos streamings, que a API devolve todas de uma vez: [{servico, link, video, tipo, ate, som}], o `video` é o
 * endereço que já abre tocando, ou null, o `tipo` é o jeito de ver, o `ate`, quando ele sai de lá, e o `som`, se há português
 * (por_streaming.js), estes dois só quando ela sabe. Null é o título que ela não conhece.
 */
async function paginasDoTitulo(ambiente, chave, titulo) {
  const resposta = await perguntarAosLinks(ambiente, chave, naApi(titulo));
  if (!resposta) return null;
  const dados = await resposta.json().catch(() => {
    throw new Recusa(502, "fora", resposta.status);
  });
  const { br, ...outros } = dados?.streamingOptions || {};
  const unicas = new Map();
  for (const { service, link, videoLink, type: tipo, expiresOn, ...sons } of (br || []).sort((a, b) => JEITOS_DE_VER.indexOf(a.type) - JEITOS_DE_VER.indexOf(b.type))) {
    const chave = `${service?.id} ${link}`;
    if (typeof service?.id !== "string" || !ehEndereco(link) || unicas.has(chave)) continue;
    const som = comoSeOuve(sons);
    unicas.set(chave, { servico: service.id, link, video: ehEndereco(videoLink) ? videoLink : null, tipo: tipo ?? null, ...(expiresOn && { ate: expiresOn * 1000 }), ...(som && { som }) });
  }
  const daqui = [...unicas.values()];
  return [...daqui, ...paginasDeFora(outros, daqui)];
}

/**
 * Os endereços de cada episódio de uma série ("tv/2190") nos streamings, como a API os manda: {seasons: [...]}. Numa série longa
 * é mais de 1 MB, e o Worker, que no plano grátis tem 10 ms de processador, só passa adiante: quem lê e guarda é o celular, por mais
 * tempo os da série que `acabou`.
 */
async function linksDosEpisodios(titulo, acabou, ambiente) {
  const resposta = await comAChaveDosLinks(ambiente, (chave) => perguntarAosLinks(ambiente, chave, naApi(titulo, { episodios: true }), ESPERA_DOS_EPISODIOS));
  const validade = acabou ? VALIDADE_DOS_DA_QUE_ACABOU : VALIDADE_DOS_EPISODIOS;
  const headers = new Headers({ "content-type": "application/json; charset=utf-8", "cache-control": `private, max-age=${validade}` });
  // Sem dizer que vai comprimida, o Worker a abriria.
  const comprimida = resposta?.headers.get("content-encoding");
  if (comprimida) headers.set("content-encoding", comprimida);
  return new Response(resposta ? resposta.body : "{}", { headers });
}

/** Até quando vale a resposta que veio `em`, com a `folga` de quando há títulos demais, e só até um lugar grátis dela sair. */
function valeAte(opcoes, em, { falta, video, estreia }, folga = 1) {
  // A guardada sem o jeito de ver não diz o que é grátis, e a sem o `video` só faz falta a quem vai abrir na TV.
  if (opcoes.some((o) => o.tipo === undefined || (video && o.video === undefined))) return 0;
  const soElaSabe = falta.includes("onde");
  const semPagina = !soElaSabe && falta.some((servico) => !opcoes.some((o) => o.servico === servico));
  if (semPagina && em < DE_TODOS_OS_PAISES_DESDE) return 0;
  const podeSair = soElaSabe && opcoes.some(({ tipo }) => ["free", "subscription"].includes(tipo));
  const validade = semPagina && estreia ? VALIDADE_NA_ESTREIA : semPagina || podeSair ? VALIDADE_DO_QUE_MUDA : VALIDADE_DOS_LINKS;
  return Math.min(em + validade * folga, ...opcoes.filter((o) => o.tipo === "free" && o.ate > em).map((o) => o.ate));
}

/** Pergunta pelas páginas de um título e guarda a resposta no lugar da de antes. */
async function perguntarPelasPaginas(titulo, ambiente, agora = Date.now()) {
  const opcoes = (await comAChaveDosLinks(ambiente, (chave) => paginasDoTitulo(ambiente, chave, titulo))) || [];
  await comum(ambiente).prepare("INSERT INTO links (titulo, opcoes, em) VALUES (?1, ?2, ?3) ON CONFLICT (titulo) DO UPDATE SET opcoes = excluded.opcoes, em = excluded.em")
    .bind(titulo, JSON.stringify(opcoes), agora).run();
  return opcoes;
}

/**
 * Cada título é perguntado uma vez e fica guardado. `falta` são os streamings de que o app procura a página, ou "onde", no título que o
 * TMDB não acha no Brasil. O `video` é o app querer o endereço que já abre tocando, e o `estreia`, o título ter acabado de estrear. Sem
 * resposta nova, vale a de antes, mesmo vencida. Vai junto o `ate`, quando o app pode perguntar de novo.
 */
async function links(titulo, quer, ambiente) {
  const banco = comum(ambiente);
  const agora = Date.now();
  const linha = await banco.prepare("SELECT opcoes, em, (SELECT COUNT(*) FROM links) AS quantos FROM links WHERE titulo = ?1").bind(titulo).first();
  const deAntes = linha && { opcoes: JSON.parse(linha.opcoes) };
  if (deAntes) deAntes.ate = valeAte(deAntes.opcoes, linha.em, quer, Math.max(1, linha.quantos / CABEM_NO_MES));
  if (deAntes?.ate > agora) return responder(deAntes);
  try {
    const opcoes = await perguntarPelasPaginas(titulo, ambiente, agora);
    return responder({ opcoes, ate: valeAte(opcoes, agora, quer) });
  } catch (erro) {
    if (erro instanceof Recusa && deAntes) return responder(deAntes);
    throw erro;
  }
}

async function guardarChaveDosLinks(pedido, ambiente) {
  exigirChavesProprias(ambiente);
  const chave = await chaveDo(pedido);
  let parados = null;
  // O Poderoso Chefão serve de prova: se nem ele a API conhece, os endereços dela mudaram, e a chave não adiantaria nada. A
  // chave certa com as perguntas do mês acabadas também vale.
  const prova = await perguntarAosLinks(ambiente, chave, naApi("movie/238")).catch((erro) => {
    if (erro.motivo !== "cota") throw erro.motivo === "chave" ? new Recusa(422, "chave") : erro;
    parados = "cota";
    return true;
  });
  if (!prova) throw new Recusa(502, "fora", 404);
  const desde = Date.now();
  const gaveta = segredos(ambiente.BANCO);
  await gaveta.guardar("links", JSON.stringify({ chave, desde }));
  await gaveta.guardar("links-pausa", JSON.stringify(parados && { porque: parados, ate: desde + PAUSA_DOS_LINKS }));
  return responder({ desde, parados });
}

/** O Top 10 de um streaming do app ("hbomax"). Sem o tipo, a API dá os filmes e as séries na mesma pergunta. */
async function oTop10(servico, ambiente) {
  const [nome] = Object.entries(NOS_LINKS).find(([, s]) => s === servico && COM_TOP_10.includes(s)) || [];
  if (!nome) throw new Recusa(404, "sumiu");
  const aosLinks = () => comAChaveDosLinks(ambiente, async (chave) => {
    const resposta = await perguntarAosLinks(ambiente, chave, `top?country=br&service=${nome}`);
    if (!resposta) throw new Recusa(502, "fora", 404);
    return resposta.json();
  });
  return responder(await top10(comum(ambiente), servico, { aosLinks, perguntar: perguntador(ambiente) }));
}

/** A página de um título ("movie/438631") no Claro tv+ e o que ele pede lá, {link, pede}: o app diz o nome, com o original, e o ano. */
async function noClaro(titulo, busca, ambiente) {
  const quem = { nome: busca.get("nome"), original: busca.get("original"), ano: Number(busca.get("ano")) };
  if (!quem.nome || !quem.ano) throw new Recusa(400, "pedido");
  return responder(await paginaNoClaro(ambiente, comum(ambiente), titulo, quem).catch((erro) => {
    console.error("página do Claro não achada:", erro.message);
    throw new Recusa(502, "fora");
  }));
}

/** A sinopse em português de um título ("tv/711"): no GET, a que já está guardada; no POST, a que a IA escreve com os artigos que o celular leu. */
async function sinopse(pedido, titulo, ambiente) {
  const banco = comum(ambiente);
  if (pedido.method === "GET") return responder({ sinopse: await sinopseGuardada(banco, titulo) });
  const pedida = await corpoDo(pedido);
  const escrita = await escreverSinopse(banco, ambiente.IA, titulo, pedida).catch((erro) => {
    console.error("a sinopse não saiu:", erro?.message);
    throw new Recusa(502, "fora");
  });
  if (!escrita) throw new Recusa(400, "pedido");
  return responder({ sinopse: escrita });
}

async function atender(pedido, ambiente, aplicativo) {
  const url = new URL(pedido.url);
  const banco = ambiente.BANCO;
  await prepararBanco(banco);
  switch (`${pedido.method} ${url.pathname}`) {
    case "GET /api/estado": {
      const temSenha = Boolean(await segredos(banco).ler("senha"));
      const chaves = segredos(comum(ambiente));
      return responder({
        app: "quero-ver",
        temSenha,
        pedeConvite: !temSenha && Boolean(ambiente.CONVITE),
        temChave: Boolean(await chaves.ler("tmdb")),
        links: await estadoDosLinks(chaves, comum(ambiente)),
        emprestadas: Boolean(ambiente.COMUM),
      });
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
    case "POST /api/ajudante/ligar": {
      const passe = await ligar(banco, segredos(banco), await ajudanteDo(banco, pedido), await corpoDo(pedido));
      if (!passe) throw new Recusa(403, "convite");
      return responder({ passe });
    }
    case "POST /api/ajudante/olhou": {
      const quem = await exigirAjudante(pedido, banco);
      const resposta = await olhou(banco, segredos(banco), quem, await corpoDo(pedido));
      if (!resposta) throw new Recusa(400, "pedido");
      return responder(resposta);
    }
    case "POST /api/ajudante/foto": {
      await exigirAjudante(pedido, banco);
      const corpo = await corpoDo(pedido);
      const resposta = await (corpo.sozinha ? verATela : lerAFoto)(banco, segredos(banco), ambiente.IA, corpo);
      if (!resposta) throw new Recusa(400, "pedido");
      return responder(resposta);
    }
    case "POST /api/ajudante/tocou":
      await exigirAjudante(pedido, banco);
      return responder({ avisos: await tocou(banco, segredos(banco), await corpoDo(pedido)) });
    case "POST /api/ajudante/procurou":
      await exigirAjudante(pedido, banco);
      await anotarProcura(segredos(banco), await corpoDo(pedido));
      return responder({ ok: true });
    case "POST /api/ajudante/abriu":
      await exigirAjudante(pedido, banco);
      await abriu(banco, segredos(banco), await corpoDo(pedido));
      return responder({ ok: true });
    case "POST /api/ajudante/desligou":
      await exigirAjudante(pedido, banco);
      await disseAoDesligar(banco, segredos(banco), await corpoDo(pedido));
      return responder({ ok: true });
    case "POST /api/ajudante/volume":
      await exigirAjudante(pedido, banco);
      return responder(await oVolume(banco, await corpoDo(pedido)));
    case "POST /api/ajudante/depurou":
      await exigirAjudante(pedido, banco);
      await anotarADepuracao(banco, await corpoDo(pedido));
      return responder({ ok: true });
    case "GET /api/ajudante/novo":
      // O ajudante quer se trocar pela versão nova dele: vai junto na resposta, ou nada, quando a que ele tem é a última.
      await exigirAjudante(pedido, banco);
      return aplicativo?.versao > Number(url.searchParams.get("tem")) ? entregarAplicativo(aplicativo) : new Response(null, { status: 204, headers: { "cache-control": "no-store" } });
    case "POST /api/ajudante/sair":
      await sair(banco, await exigirAjudante(pedido, banco));
      return responder({ ok: true });
  }
  const passe = await exigirPasse(pedido, banco);
  switch (`${pedido.method} ${url.pathname}`) {
    case "POST /api/trocar":
      return trocar(pedido, banco);
    case "PUT /api/chave":
      return guardarChave(pedido, ambiente);
    case "PUT /api/links/chave":
      return guardarChaveDosLinks(pedido, ambiente);
    case "GET /api/avisos":
      return responder({ chave: await chaveDosAvisos(segredos(banco), url.origin) });
    case "PUT /api/avisos":
      if (!(await marcarAvisos(banco, await corpoDo(pedido)))) throw new Recusa(400, "pedido");
      return responder({ ok: true });
    case "PUT /api/avisos/celular":
      if (!(await lembrarCelular(banco, await corpoDo(pedido)))) throw new Recusa(400, "pedido");
      return responder({ ok: true });
    case "POST /api/avisos/resposta":
      await responderAviso(banco, await corpoDo(pedido));
      return responder({ ok: true });
    case "POST /api/avisos/teste": {
      const veio = await testarAviso(segredos(banco), url.origin, await corpoDo(pedido));
      if (veio === null) throw new Recusa(400, "pedido");
      if (veio < 200 || veio > 299) throw new Recusa(502, "fora", veio);
      return responder({ ok: true });
    }
    case "GET /api/ajudante":
      return responder({ ligados: await ajudantes(banco), versao: aplicativo?.versao ?? null, ...(await comoVai(banco, segredos(banco), Number(url.searchParams.get("em")))) });
    case "GET /api/ajudante/aplicativo":
      return entregarAplicativo(aplicativo);
    case "POST /api/ajudante/convite":
      return responder(await convidar(segredos(banco)));
    case "POST /api/ajudante/era":
      if (!(await respondeu(banco, segredos(banco), await corpoDo(pedido)))) throw new Recusa(400, "pedido");
      return responder({ ok: true });
    case "POST /api/ajudante/desligar":
      await desligar(banco, await corpoDo(pedido));
      return responder({ ok: true });
    case "PUT /api/vendo":
      if (!(await foiVerNaTv(banco, segredos(banco), await corpoDo(pedido)))) throw new Recusa(400, "pedido");
      return responder({ ok: true });
    case "PUT /api/vendo/endereco":
      await chegouOEndereco(segredos(banco), await corpoDo(pedido));
      return responder({ ok: true });
    case "PUT /api/mistura": {
      const pedida = await corpoDo(pedido);
      const gaveta = segredos(banco);
      const foi = pedida.soEste ? await soEste(gaveta) : await (pedida.fila ? comecarMistura : seguirMistura)(banco, gaveta, pedida);
      if (!foi) throw new Recusa(pedida.fila ? 400 : 409, "pedido");
      return responder({ ok: true });
    }
    case "POST /api/senha": {
      // Senha nova tira o passe dos outros aparelhos: é o jeito de fechar a porta de um celular perdido.
      const { atual, nova } = await corpoDo(pedido);
      senhaDo(nova);
      await conferirSenha(banco, atual);
      await segredos(banco).guardar("senha", await senhaNova(nova));
      await banco.batch(["passes", "avisos", "celulares", "ajudantes"].map((tabela) => banco.prepare(`DELETE FROM ${tabela}`)));
      return comPasse(banco);
    }
    case "POST /api/sair":
      await banco.prepare("DELETE FROM passes WHERE marca = ?1").bind(await marcaDo(passe)).run();
      return responder({ ok: true }, 200, { "set-cookie": cookieDo("", 0) });
  }
  if (pedido.method === "GET" && url.pathname.startsWith("/api/tmdb/")) return tmdb(url, ambiente);
  const doTop = pedido.method === "GET" && url.pathname.match(/^\/api\/top10\/([a-z]{2,20})$/)?.[1];
  if (doTop) return oTop10(doTop, ambiente);
  const semSinopse = ["GET", "POST"].includes(pedido.method) && url.pathname.match(/^\/api\/sinopses\/((?:movie|tv)\/\d{1,9})$/)?.[1];
  if (semSinopse) return sinopse(pedido, semSinopse, ambiente);
  const titulo = pedido.method === "GET" && url.pathname.match(/^\/api\/links\/((?:movie|tv)\/\d{1,9})$/)?.[1];
  const pede = (qual) => url.searchParams.has(qual);
  if (titulo) return links(titulo, { falta: (url.searchParams.get("falta") || "").split(",").filter(Boolean), video: pede("video"), estreia: pede("estreia") }, ambiente);
  const serie = pedido.method === "GET" && url.pathname.match(/^\/api\/links\/(tv\/\d{1,9})\/episodios$/)?.[1];
  if (serie) return linksDosEpisodios(serie, pede("acabou"), ambiente);
  const doClaro = pedido.method === "GET" && url.pathname.match(/^\/api\/claro\/((?:movie|tv)\/\d{1,9})$/)?.[1];
  if (doClaro) return noClaro(doClaro, url.searchParams, ambiente);
  throw new Recusa(404, "sumiu");
}

/** O Worker inteiro, com os arquivos do app e o aplicativo do ajudante, {corpo, versao}; quem os põe é o ferramentas/empacotar.mjs. */
export const montar = (arquivos, aplicativo = null) => ({
  async fetch(pedido, ambiente) {
    if (!new URL(pedido.url).pathname.startsWith("/api/")) return entregar(arquivos, pedido);
    try {
      return await atender(pedido, ambiente, aplicativo);
    } catch (erro) {
      if (erro instanceof Recusa) return responder({ erro: erro.motivo, veio: erro.veio }, erro.status);
      console.error("erro no servidor:", erro?.message);
      return responder({ erro: "fora" }, 500);
    }
  },
  /** O relógio, que bate a cada minuto (wrangler.jsonc). */
  async scheduled({ scheduledTime }, ambiente) {
    const { BANCO: banco } = ambiente;
    const gaveta = segredos(banco);
    await prepararBanco(banco);
    const perguntar = perguntador(ambiente);
    await mandarAvisos(banco, gaveta, scheduledTime);
    await conferirEpisodios(banco, gaveta, perguntar, scheduledTime);
    await conferirALista(banco, gaveta, perguntar, scheduledTime);
    await cuidarDoClaro(ambiente, comum(ambiente), gaveta, scheduledTime);
    await cuidarDasSaidas(banco, comum(ambiente), gaveta, (titulo) => perguntarPelasPaginas(titulo, ambiente, scheduledTime), scheduledTime);
  },
});
