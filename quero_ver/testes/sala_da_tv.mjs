/**
 * A casa de quem usa o ajudante, pelo lado do servidor: o app da pessoa, o ajudante no celular dela e o que as TVs contam, com o
 * relógio na mão. Cada teste começa com um banco vazio e às oito da noite de Brasília. Usada pelos testes do ajudante e de quem
 * estava vendo.
 */

import assert from "node:assert/strict";
import { beforeEach } from "node:test";
import { montar } from "../servidor/index.js";
import { aparelhoDeMentira } from "./avisos_de_mentira.mjs";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { SENHA } from "./celular.mjs";

export const UM_MINUTO = 60_000;
export const APP = "https://app.exemplo.invalid";
/** Oito da noite de Brasília. */
export const OITO = Date.parse("2026-12-25T20:00:00-03:00");
/** Tantos minutos depois das oito, em milissegundos. */
export const as = (minuto) => Math.round(OITO + minuto * UM_MINUTO);

export const HBO = { s: "hbomax", nome: "HBO Max" };
export const NETFLIX = { s: "netflix", nome: "Netflix" };
export const DUNA = { id: "filme-438631", tmdb: 438631, tipo: "filme", titulo: "Duna", original: "Dune", ano: 2021, duracao: 155, estado: "quero", adicionado: 1, onde: { assinatura: [HBO] } };
export const DARK = { id: "serie-70523", tmdb: 70523, tipo: "serie", titulo: "Dark", ano: 2017, duracao: 50, terminou: true, porTemporada: [[1, 2], [2, 1]], estado: "quero", adicionado: 1, onde: { assinatura: [NETFLIX] } };

/** O que a Google TV conta: o aplicativo aberto, pelo código. */
export const NA_HBO = { ligada: true, app: "com.wbd.stream" };
export const NA_NETFLIX = { ligada: true, app: "com.netflix.ninja" };
export const NO_INICIO = { ligada: true, app: "com.google.android.apps.tv.launcherx" };
export const DESLIGADA = { ligada: false };
/** A Google TV que, desde uma versão nova do serviço do controle dela, só dá o nome dele, seja o que for que esteja na tela. */
export const SO_O_CONTROLE = { ligada: true, app: "com.google.android.tv.remote.service" };
/** O que o cartão e o aviso dizem do que passa na TV que não conta em que ponto está, nem se está em pausa. */
export const PELO_RELOGIO = "Marco sozinho pelo relógio: esta TV não me conta se está em pausa.";
export const SALA = { tv: "TV da sala", tipo: "google" };
export const QUARTO = { tv: "TV do quarto", tipo: "fire" };

export const servidor = montar({}, { corpo: Buffer.from("o aplicativo"), versao: 3 });
export const celular = aparelhoDeMentira("https://empurra.exemplo.invalid/um");
export let ambiente;
export let dono;
export let passeDoDono;
export let ajudante;
export let relogio;
/** O que chegou ao serviço de avisos do celular. */
export let perguntas;

beforeEach(async (t) => {
  ambiente = { BANCO: bancoDeMentira() };
  perguntas = [];
  t.mock.timers.enable({ apis: ["Date"], now: OITO });
  relogio = (minuto) => t.mock.timers.setTime(as(minuto));
  t.mock.method(globalThis, "fetch", async (_, { body }) => {
    perguntas.push(celular.abrir(Buffer.from(body)).titulo);
    return new Response(null, { status: 201 });
  });
  passeDoDono = (await pedir("POST", "comecar", { senha: SENHA })).resposta.headers.get("set-cookie").split(";")[0];
  dono = async (metodo, caminho, corpo) => (await pedir(metodo, caminho, corpo, { cookie: passeDoDono })).dados;
  ajudante = await ligado("Celular da Ana");
});

export async function pedir(metodo, caminho, corpo, cabecalhos = {}) {
  const resposta = await servidor.fetch(new Request(`${APP}/api/${caminho}`, { method: metodo, headers: { "content-type": "application/json", ...cabecalhos }, body: corpo && JSON.stringify(corpo) }), ambiente);
  return { resposta, status: resposta.status, dados: await resposta.json() };
}

/** Um ajudante com o próprio passe, ligado pelo convite que o app dá. */
export async function ligado(nome, minuto = 0) {
  relogio(minuto);
  const { convite, em } = await dono("POST", "ajudante/convite");
  assert.equal(em, as(minuto), "a hora do convite é a do servidor");
  const { passe } = (await pedir("POST", "ajudante/ligar", { convite, nome })).dados;
  return async (caminho, corpo) => pedir("POST", `ajudante/${caminho}`, corpo, { authorization: `Bearer ${passe}` });
}

export const porNaLista = (...titulos) => dono("POST", "trocar", { desde: 0, mudancas: titulos.map((t) => ({ id: `titulos/${t.id}`, dados: t, mudou: 1 })) });
export async function daLista(t) {
  const { itens } = await dono("POST", "trocar", { desde: 0, mudancas: [] });
  return itens.find((i) => i.id === `titulos/${t.id}`)?.dados;
}

/** Ela disse no app que vai ver isto na TV. O `abrir` é o que o Vamos assistir pede que uma TV abra. */
export const foiVer = (t, { em = 0, servicos = t.onde.assinatura, partes = [{ ms: t.duracao * UM_MINUTO }], abrir } = {}) => {
  relogio(em);
  return dono("PUT", "vendo", { em: as(em), t, servicos, partes, abrir });
};
export const episodios = (...lista) => lista.map(([temporada, episodio]) => ({ temporada, episodio, ms: 50 * UM_MINUTO }));

/**
 * O ajudante olha a TV agora. Sem a `sessao`, ele acordou sozinho. Com uma lista, são as TVs da casa, cada uma com o nome dela em `tv`. As
 * `teclas` são as que ela apertou por ele, [[tv, acao, minuto]], o `noAlto`, a TV do controle que está no alto das notificações, e o
 * `perguntar`, os nomes das que têm a chave de perguntar antes de marcar ligada.
 */
export async function olhar(minuto, tv, { sessao = null, versao = 3, teclas = [], noAlto, perguntar } = {}) {
  relogio(minuto);
  const olhadas = [tv].flat().map((uma) => ({ em: as(minuto), ...uma }));
  // Até a versão 3, ele só conhecia uma TV, e o nome dela vinha fora da olhada.
  const apertadas = teclas.map(([nome, acao, em]) => ({ tv: nome, acao, em: as(em) }));
  const tvs = perguntar && olhadas.map(({ tv: nome, tipo }) => ({ tv: nome ?? SALA.tv, tipo: tipo ?? SALA.tipo, perguntar: perguntar.includes(nome ?? SALA.tv) }));
  const { status, dados } = await ajudante("olhou", { versao, sessao: sessao === null ? null : as(sessao), ...(!Array.isArray(tv) && { tv: SALA.tv, tipo: SALA.tipo }), teclas: apertadas, noAlto, tvs, olhadas });
  assert.equal(status, 200);
  return dados;
}

/** Olha a TV de minuto em minuto. Devolve a última resposta e todos os avisos, cada um com o minuto em que veio. */
export async function acompanhar(de, ate, tv, opcoes) {
  const avisos = [];
  let resposta;
  for (let minuto = de; minuto <= ate; minuto++) {
    resposta = await olhar(minuto, typeof tv === "function" ? tv(minuto) : tv, opcoes);
    avisos.push(...resposta.avisos.map((a) => [minuto, a.titulo]));
  }
  return { ...resposta, avisos };
}

/**
 * O ajudante olha a `tv` de tanto em tanto tempo, como o servidor manda, até não haver o que acompanhar ou dar a hora. Ela diz o que
 * `mostra` em cada minuto e recebe o que `abrir`.
 */
export async function deixarPassar(tv, de, ate, opcoes) {
  const avisos = [];
  let minuto = de;
  let resposta;
  while (minuto <= ate) {
    resposta = await olhar(minuto, tv.mostra(minuto), { sessao: de, ...opcoes });
    avisos.push(...resposta.avisos.map((a) => [a.titulo, minuto]));
    if (resposta.abrirNaTv) tv.abrir(resposta.abrirNaTv.link, minuto);
    if (!resposta.espera) break;
    minuto += resposta.espera / 60;
  }
  return { ...resposta, avisos, minuto };
}

/** O toque num botão de um aviso do ajudante, pela ação dele. Devolve os avisos que vêm na resposta. */
export async function tocar(minuto, acao) {
  relogio(minuto);
  const { status, dados } = await ajudante("tocou", { acao });
  assert.equal(status, 200);
  return dados.avisos;
}
export const acaoDe = ({ botoes }, rotulo) => botoes.find(([nome]) => nome === rotulo)[1];

/** O que a TV conta quando sabe o que está tocando, no ponto `minuto` de um vídeo de `total` minutos. */
export const tocando = (tv, titulo, minuto, total, resto = {}) => ({ ...tv, tocando: true, titulo, posicao: Math.round(minuto * UM_MINUTO), duracao: total * UM_MINUTO, ...resto });
