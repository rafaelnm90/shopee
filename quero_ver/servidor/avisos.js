/**
 * Os avisos no celular: quando acaba o filme ou o episódio que a pessoa foi ver, "Viu Duna até o fim?", com o Vi e o Ainda
 * não no próprio aviso (README.md, Decisões do Rafael). O app diz o que ela foi ver e a que horas cada parte acaba, e o
 * relógio do Worker, que bate a cada minuto, manda a pergunta na hora. Os dos episódios novos (episodios_novos.js) e os do que
 * chegou aos streamings dela (conferencia.js) saem daqui também, para todos os celulares que ligaram os avisos.
 *
 * Quem leva o aviso até o celular é o serviço de avisos do navegador dele (Web Push). O servidor entrega lá uma mensagem que
 * só aquele aparelho abre (RFC 8291), assinada com a chave do app (VAPID, RFC 8292), que nasce aqui na primeira vez.
 */

import { MAIS_SEGUIDOS } from "../publico/js/episodios.js";
import { comoVaiOToque } from "./ajudante.js";

const UM_MINUTO = 60_000;
/** O celular desligado ou sem internet ainda recebe a pergunta por este tempo. */
const VALIDADE = 12 * 60 * UM_MINUTO;
/** Por quanto tempo o servidor insiste quando o serviço de avisos não responde. */
const INSISTE = 60 * UM_MINUTO;
/** Quantos avisos saem em cada batida do relógio: cada um gasta uns 2 dos 10 ms de processador do plano grátis. */
const POR_BATIDA = 4;
/** De quanto em quanto tempo a pergunta confere se o ajudante continua acompanhando a TV. */
const ESPERA_O_AJUDANTE = 5 * UM_MINUTO;

export const TABELAS_DOS_AVISOS = [
  "CREATE TABLE IF NOT EXISTS avisos (aparelho TEXT PRIMARY KEY, chaves TEXT NOT NULL, em INTEGER NOT NULL, sessao TEXT NOT NULL, feitas INTEGER NOT NULL, quando INTEGER NOT NULL)",
  "CREATE INDEX IF NOT EXISTS avisos_por_hora ON avisos (quando)",
  "CREATE TABLE IF NOT EXISTS celulares (aparelho TEXT PRIMARY KEY, chaves TEXT NOT NULL)",
];

const bytesDe = (texto) => new TextEncoder().encode(texto);
const juntar = (...partes) => Uint8Array.from(partes.flatMap((parte) => [...parte]));
const emBase64 = (bytes) => btoa(String.fromCharCode(...bytes)).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
const deBase64 = (texto) => Uint8Array.from(atob(texto.replaceAll("-", "+").replaceAll("_", "/")), (letra) => letra.charCodeAt(0));

/** A mensagem que só o aparelho daquelas chaves abre. */
async function cifrar(mensagem, { p256dh, auth }) {
  const curva = { name: "ECDH", namedCurve: "P-256" };
  const dele = deBase64(p256dh);
  const par = await crypto.subtle.generateKey(curva, true, ["deriveBits"]);
  const minha = new Uint8Array(await crypto.subtle.exportKey("raw", par.publicKey));
  const nosDois = await crypto.subtle.deriveBits({ name: "ECDH", public: await crypto.subtle.importKey("raw", dele, curva, false, []) }, par.privateKey, 256);
  const derivar = async (material, salt, info, quantos) =>
    new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info }, await crypto.subtle.importKey("raw", material, "HKDF", false, ["deriveBits"]), quantos * 8));
  const sal = crypto.getRandomValues(new Uint8Array(16));
  const raiz = await derivar(nosDois, deBase64(auth), juntar(bytesDe("WebPush: info\0"), dele, minha), 32);
  const chave = await crypto.subtle.importKey("raw", await derivar(raiz, sal, bytesDe("Content-Encoding: aes128gcm\0"), 16), "AES-GCM", false, ["encrypt"]);
  const iv = await derivar(raiz, sal, bytesDe("Content-Encoding: nonce\0"), 12);
  // O 2 fecha a mensagem, que vai num pedaço só; antes dela vão o sal, o tamanho do pedaço (4096) e a chave de um lado.
  const cifrada = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv }, chave, juntar(bytesDe(mensagem), [2])));
  return juntar(sal, [0, 0, 16, 0, minha.length], minha, cifrada);
}

/** A chave com que o app se apresenta aos serviços de avisos: {origem, jwk}. Não muda nunca: as inscrições só valem com ela. */
async function chaveDoApp(gaveta, origem) {
  const guardada = await gaveta.ler("avisos");
  if (guardada) return JSON.parse(guardada);
  const { privateKey } = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]);
  await gaveta.criar("avisos", JSON.stringify({ origem, jwk: await crypto.subtle.exportKey("jwk", privateKey) }));
  return JSON.parse(await gaveta.ler("avisos"));
}

const publicaDa = ({ jwk }) => emBase64(juntar([4], deBase64(jwk.x), deBase64(jwk.y)));

/** A chave pública, com que o celular se inscreve. */
export const chaveDosAvisos = async (gaveta, origem) => publicaDa(await chaveDoApp(gaveta, origem));

async function assinar(endereco, { origem, jwk }) {
  const emTexto = (dados) => emBase64(bytesDe(JSON.stringify(dados)));
  const dizeres = `${emTexto({ typ: "JWT", alg: "ES256" })}.${emTexto({ aud: new URL(endereco).origin, exp: Math.floor((Date.now() + VALIDADE) / 1000), sub: origem })}`;
  const chave = await crypto.subtle.importKey("jwk", jwk, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  return `${dizeres}.${emBase64(new Uint8Array(await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, chave, bytesDe(dizeres))))}`;
}

/** Entrega um aviso ao serviço do celular e devolve o número que ele respondeu; sem resposta, 0. */
async function entregar(aparelho, chaves, aviso, app) {
  const headers = {
    authorization: `vapid t=${await assinar(aparelho, app)}, k=${publicaDa(app)}`,
    "content-encoding": "aes128gcm",
    "content-type": "application/octet-stream",
    ttl: String(VALIDADE / 1000),
    urgency: "high",
    // O que ainda não chegou ao celular dá lugar ao mais novo do mesmo assunto. O serviço aceita até 32 letras.
    topic: aviso.tag.slice(0, 32),
  };
  const resposta = await fetch(aparelho, { method: "POST", headers, body: await cifrar(JSON.stringify(aviso), chaves), signal: AbortSignal.timeout(10_000) }).catch(() => null);
  return resposta?.status ?? 0;
}

const deuCerto = (status) => status >= 200 && status < 300;
/** A inscrição que o celular desfez, ou que não é desta chave: não adianta mandar mais nada para ela. */
const sumiu = (status) => status >= 400 && status < 500 && status !== 429;

/** A inscrição do navegador, conferida: [aparelho, chaves]. O aparelho é o endereço dele no serviço de avisos. */
function inscricaoCerta(inscricao) {
  const { endpoint, keys } = inscricao || {};
  const chave = (texto, bytes) => typeof texto === "string" && /^[\w-]+$/.test(texto) && deBase64(texto).length === bytes;
  if (typeof endpoint !== "string" || endpoint.length > 1000 || !URL.canParse(endpoint) || !chave(keys?.p256dh, 65) || !chave(keys?.auth, 16)) return null;
  return [endpoint, { p256dh: keys.p256dh, auth: keys.auth }];
}

const texto = (v, limite) => (typeof v === "string" ? v.slice(0, limite) : "");

/**
 * O que a pessoa foi ver neste aparelho, no lugar do que estivesse marcado nele: {em, id, nome, imagem, partes: [{nome, ate}]},
 * uma parte só no filme e uma para cada episódio na série. Sem a sessão, só desmarca. Devolve false para o pedido torto.
 */
export async function marcarAvisos(banco, { inscricao, sessao }) {
  const [aparelho, chaves] = inscricaoCerta(inscricao) || [];
  if (!aparelho) return false;
  if (!sessao) {
    await banco.prepare("DELETE FROM avisos WHERE aparelho = ?1").bind(aparelho).run();
    return true;
  }
  const partes = (Array.isArray(sessao.partes) ? sessao.partes : []).slice(0, MAIS_SEGUIDOS).map((p) => ({ nome: texto(p?.nome, 40), ate: p?.ate }));
  if (!Number.isInteger(sessao.em) || !partes.length || !partes.every((p) => Number.isInteger(p.ate))) return false;
  const guardada = { id: texto(sessao.id, 150), nome: texto(sessao.nome, 200), imagem: texto(sessao.imagem, 100), partes };
  await banco.prepare(`
    INSERT INTO avisos (aparelho, chaves, em, sessao, feitas, quando) VALUES (?1, ?2, ?3, ?4, 0, ?5)
    ON CONFLICT (aparelho) DO UPDATE SET chaves = excluded.chaves, em = excluded.em, sessao = excluded.sessao, feitas = 0, quando = excluded.quando`)
    .bind(aparelho, JSON.stringify(chaves), sessao.em, JSON.stringify(guardada), partes[0].ate).run();
  return true;
}

/** O toque num aviso: o Vi vale para as partes perguntadas, e as seguintes continuam; o Ainda não acaba com as perguntas. */
export async function responderAviso(banco, { aparelho, em, feitas, acao }) {
  if (typeof aparelho !== "string" || !Number.isInteger(em)) return;
  if (acao === "vi" && Number.isInteger(feitas)) await banco.prepare("UPDATE avisos SET feitas = ?3 WHERE aparelho = ?1 AND em = ?2").bind(aparelho, em, feitas).run();
  if (acao === "nao") await banco.prepare("DELETE FROM avisos WHERE aparelho = ?1 AND em = ?2").bind(aparelho, em).run();
}

/** O que perguntar quando acaba a parte `ate`: sobre ela e as de antes que ainda estão sem resposta. No formato do showNotification. */
function pergunta({ id, nome, imagem, partes }, { aparelho, em, feitas }, ate) {
  const abertas = partes.slice(feitas, ate + 1);
  const varias = abertas.length > 1;
  const ultima = abertas.at(-1).nome;
  return {
    titulo: varias ? `${nome}: viu até o ${ultima}?` : `Viu ${[nome, ultima].filter(Boolean).join(" ")} até o fim?`,
    body: varias ? "Toque para escolher até qual." : "Toque para responder.",
    actions: varias
      ? [{ action: "vi", title: `Vi os ${abertas.length}` }, { action: "abrir", title: "Escolher" }]
      : [{ action: "vi", title: "Vi" }, { action: "nao", title: "Ainda não" }],
    ...(/^\/[\w.-]+$/.test(imagem) && { image: `https://image.tmdb.org/t/p/w780${imagem}` }),
    // Um aviso só na tela, e só o primeiro toca: quem vê vários episódios seguidos não é chamado a cada um.
    tag: "quero-ver",
    silent: ate > 0,
    data: { id, aparelho, em, desde: feitas, feitas: ate + 1 },
  };
}

/**
 * A batida do relógio: manda as perguntas cuja hora chegou e marca a hora da seguinte. Enquanto o ajudante acompanha o que a
 * pessoa vê na TV, quem marca é ele, e a pergunta só fica de prontidão para o caso de ele se perder.
 */
export async function mandarAvisos(banco, gaveta, agora) {
  const { results } = await banco.prepare("SELECT * FROM avisos WHERE quando <= ?1 ORDER BY quando LIMIT ?2").bind(agora, POR_BATIDA).all();
  if (!results.length) return;
  const app = JSON.parse(await gaveta.ler("avisos"));
  for (const linha of results) {
    const sessao = JSON.parse(linha.sessao);
    const situacao = await comoVaiOToque(gaveta, linha.em, agora);
    if (situacao !== "perdeu") {
      if (situacao === "vendo") await banco.prepare("UPDATE avisos SET quando = ?3 WHERE aparelho = ?1 AND em = ?2").bind(linha.aparelho, linha.em, agora + ESPERA_O_AJUDANTE).run();
      else await banco.prepare("DELETE FROM avisos WHERE aparelho = ?1 AND em = ?2").bind(linha.aparelho, linha.em).run();
      continue;
    }
    const ate = sessao.partes.findLastIndex((p) => p.ate <= agora);
    // Quem já respondeu por esta parte no app ou no aviso anterior não é perguntado de novo.
    const status = ate < linha.feitas ? 200 : await entregar(linha.aparelho, JSON.parse(linha.chaves), pergunta(sessao, linha, ate), app);
    if (!deuCerto(status)) console.error("aviso não entregue:", status);
    if (!deuCerto(status) && !sumiu(status) && agora - linha.quando < INSISTE) continue;
    const seguinte = !sumiu(status) && sessao.partes[ate + 1];
    // Se a pessoa foi ver outra coisa enquanto o aviso saía, a hora marcada já é a da outra.
    if (seguinte) await banco.prepare("UPDATE avisos SET quando = ?3 WHERE aparelho = ?1 AND em = ?2").bind(linha.aparelho, linha.em, seguinte.ate).run();
    else await banco.prepare("DELETE FROM avisos WHERE aparelho = ?1 AND em = ?2").bind(linha.aparelho, linha.em).run();
  }
}

/** Este celular quer os avisos que não dependem do que ele foi ver ou, com `quer` falso, não quer mais. Devolve false para o pedido torto. */
export async function lembrarCelular(banco, { inscricao, quer }) {
  const [aparelho, chaves] = inscricaoCerta(inscricao) || [];
  if (!aparelho) return false;
  if (quer) await banco.prepare("INSERT INTO celulares (aparelho, chaves) VALUES (?1, ?2) ON CONFLICT (aparelho) DO UPDATE SET chaves = excluded.chaves WHERE chaves <> excluded.chaves").bind(aparelho, JSON.stringify(chaves)).run();
  else await banco.prepare("DELETE FROM celulares WHERE aparelho = ?1").bind(aparelho).run();
  return true;
}

/** Manda um aviso a todos os celulares que os querem. Devolve false se nenhum recebeu e vale tentar de novo. */
export async function avisarCelulares(banco, gaveta, aviso) {
  const { results } = await banco.prepare("SELECT aparelho, chaves FROM celulares").all();
  if (!results.length) return true;
  const app = JSON.parse(await gaveta.ler("avisos"));
  const respostas = await Promise.all(results.map(({ aparelho, chaves }) => entregar(aparelho, JSON.parse(chaves), aviso, app)));
  for (const [i, status] of respostas.entries()) {
    if (!deuCerto(status)) console.error("aviso não entregue:", status);
    if (sumiu(status)) await banco.prepare("DELETE FROM celulares WHERE aparelho = ?1").bind(results[i].aparelho).run();
  }
  return respostas.some(deuCerto) || respostas.every(sumiu);
}

/** Um aviso agora, para a pessoa ver que eles chegam. Devolve o número que o serviço de avisos respondeu, ou null no pedido torto. */
export async function testarAviso(gaveta, origem, { inscricao }) {
  const [aparelho, chaves] = inscricaoCerta(inscricao) || [];
  if (!aparelho) return null;
  const aviso = { titulo: "Avisos ligados", body: "É assim que o Quero Ver vai perguntar se você viu até o fim.", tag: "teste", data: {} };
  return entregar(aparelho, chaves, aviso, await chaveDoApp(gaveta, origem));
}
