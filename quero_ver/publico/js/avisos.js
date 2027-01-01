/**
 * Os avisos no celular, por este lado: ligar, desligar e contar ao servidor o que a pessoa foi ver, para ele perguntar na hora
 * em que acaba (servidor/avisos.js). Os dos episódios novos e os do que chegou aos streamings dela ele manda sozinho a cada
 * celular que ligou os avisos. Quem mostra o aviso e recebe o toque nele é o sw.js, mesmo com o app fechado.
 */

import { avisar, esperar } from "./base.js";
import { sigla } from "./episodios.js";
import { estado, mudou } from "./nucleo.js";
import { pedirAoServidor } from "./servidor.js";

/** O que a pessoa decidiu neste celular, "sim" ou "nao". Sem nada, o app ainda pode convidar. */
const NO_CELULAR = "quero-ver:avisos";
/** Onde o sw.js deixa as respostas dadas nos avisos. */
const RESPOSTAS = "respostas";
/** Quanto o aviso de teste, ou o sw.js na primeira abertura do app, pode demorar. */
const ESPERA = 20_000;

/** Como estão os avisos: "ligados", "desligados", "bloqueados" pelo celular, ou null onde não dá para ter. */
export function avisosAgora() {
  if (estado.noClaude || !("PushManager" in globalThis && "Notification" in globalThis)) return null;
  if (Notification.permission === "denied") return "bloqueados";
  return Notification.permission === "granted" && localStorage.getItem(NO_CELULAR) === "sim" ? "ligados" : "desligados";
}

/** Se vale oferecer: quem já disse que sim ou que não decide de novo só nos ajustes. */
export const podeOferecerAvisos = () => avisosAgora() === "desligados" && !localStorage.getItem(NO_CELULAR);

function decidir(resposta) {
  localStorage.setItem(NO_CELULAR, resposta);
  mudou();
}

export const recusarAvisos = () => decidir("nao");

const registro = () => Promise.race([navigator.serviceWorker.ready, esperar(ESPERA).then(() => Promise.reject(new Error("o sw.js não entrou")))]);

/** A inscrição deste celular no serviço de avisos do navegador, feita de novo se ele a perdeu. */
async function inscrever() {
  const { pushManager } = await registro();
  return (await pushManager.getSubscription()) || pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: (await pedirAoServidor("GET", "avisos")).chave });
}

const desinscrever = async () => (await (await registro()).pushManager.getSubscription())?.unsubscribe();

/** Conta ao servidor se este celular quer os avisos dos episódios novos. */
const querEpisodiosNovos = async (quer) => pedirAoServidor("PUT", "avisos/celular", { corpo: { inscricao: await inscrever(), quer } });

/** A cada abertura do app, porque o navegador troca a inscrição sem contar a ninguém. */
export async function lembrarDesteCelular() {
  if (avisosAgora() === "ligados") await querEpisodiosNovos(true);
}

/** Pede a permissão do celular e se inscreve. Só no toque de um botão. */
export async function ligarAvisos() {
  if ((await Notification.requestPermission()) !== "granted") {
    if (avisosAgora() === "bloqueados") avisar("O celular bloqueou os avisos. Nos ajustes está como liberar.");
    return mudou();
  }
  try {
    // Uma que deixou de funcionar também se conserta desligando e ligando: cada ligar começa outra.
    await desinscrever();
    await querEpisodiosNovos(true);
  } catch {
    return avisar("O celular não conseguiu ligar os avisos. Confira a internet e tente de novo.");
  }
  decidir("sim");
  // Quem tocou em Vou ver na TV não espera o teste.
  testarAvisos().catch(() => false).then((chegou) => avisar(chegou ? "Avisos ligados neste celular." : "Liguei, mas o aviso de teste não apareceu. Nos ajustes está o que conferir."));
}

export async function desligarAvisos() {
  const estavam = avisosAgora() === "ligados";
  decidir("nao");
  if (!estavam) return;
  await contar(null);
  await querEpisodiosNovos(false).catch(() => {});
  await desinscrever();
}

/** Pede um aviso agora e diz se ele apareceu. */
export async function testarAvisos() {
  const parar = new AbortController();
  const chegou = new Promise((pronto) => {
    navigator.serviceWorker.addEventListener("message", ({ data }) => data === "chegou" && pronto(true), { signal: parar.signal });
    setTimeout(() => pronto(false), ESPERA);
  });
  try {
    await pedirAoServidor("POST", "avisos/teste", { corpo: { inscricao: await inscrever() } });
    return await chegou;
  } finally {
    parar.abort();
  }
}

let fila = Promise.resolve();

/** Conta ao servidor o que a pessoa foi ver, no lugar do que ele sabia, ou, com null, que não há mais o que perguntar. */
function contar(sessao) {
  // Um de cada vez: o cancelar de um filme não pode chegar depois do começo do seguinte.
  fila = fila.then(async () => {
    for (const aviso of await (await registro()).getNotifications({ tag: "quero-ver" })) aviso.close();
    await pedirAoServidor("PUT", "avisos", { corpo: { inscricao: await inscrever(), sessao }, mesmoSaindo: true });
  }).catch(() => {
    // Sem o servidor, a pergunta continua esperando a pessoa no app.
  });
  return fila;
}

/** A pessoa foi ver o título `t`; as `partes` são as do vendo.js. */
export function avisarNoFim({ t, em, partes }) {
  if (avisosAgora() !== "ligados") return;
  contar({ em, id: t.id, nome: t.titulo, imagem: t.fundo, partes: partes.map((p) => ({ nome: p.episodio ? sigla(t, p) : "", ate: p.ate })) });
}

export function cancelarAvisos() {
  if (avisosAgora() === "ligados") contar(null);
}

/** As respostas dadas nos avisos com o app fechado, na ordem. Cada uma sai daqui uma vez só. */
export async function respostasDosAvisos() {
  if (!avisosAgora()) return [];
  const guardadas = await caches.open(RESPOSTAS);
  const lidas = await Promise.all((await guardadas.keys()).map(async (pedido) => {
    const resposta = await guardadas.match(pedido);
    return (await guardadas.delete(pedido)) ? resposta?.json() : null;
  }));
  return lidas.filter(Boolean);
}

export const aoResponderNoAviso = (funcao) => navigator.serviceWorker?.addEventListener("message", ({ data }) => data === "respondeu" && funcao());
