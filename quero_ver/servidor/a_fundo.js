/**
 * O aplicativo da Fire TV que não conta ao Android o que está tocando. O ajudante, da versão 6 em diante, lê nele o que se pede
 * daqui, pelo nome (AFundo.java): o `som`, se ele toca alguma coisa; as `partes`, as telas de que é feito, com o que cada uma recebeu
 * para mostrar; e a `tela`, o que está escrito nela, com o que ela tem dentro em `feita`.
 *
 * O som diz se ele está tocando ou em pausa. A tela, enquanto os controles do vídeo estão à vista, diz o título, o episódio e o
 * ponto; um título escrito sem eles pode ser só um cartaz do catálogo ou um programa dos canais ao vivo.
 *
 * A tabela `leituras` guarda as últimas, uma para cada tela diferente: é por ela que se aprende como cada aplicativo se mostra.
 */

import { normalizar } from "../publico/js/base.js";
import { emBrasilia } from "./brasilia.js";
import { UM_MINUTO } from "./contagem.js";
import { nomesDaLista } from "./lista.js";
import { marcaDo } from "./segredos.js";
import { episodioEm, paraLer, pedacosDe, texto } from "./tv.js";

/** De quanto em quanto tempo ele lê tudo. Para ler a tela, a TV trabalha mais por uns segundos: no meio disso, basta o som. */
const TUDO = 5 * UM_MINUTO;
const LEITURAS_GUARDADAS = 60;
const MAIOR_LEITURA = 30_000;

/** "12:34" ou "-1:02:03". */
const TEMPO = /^([-−]?)(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)$/;
/** O mesmo "12:34" pode ser uma hora: a do relógio da TV, que pode estar uns minutos torto, ou o começo e o fim de um programa, que dura no máximo isto. Em minutos. */
const RELOGIO_TORTO = 3;
const MAIOR_PROGRAMA = 5 * 60;
const UM_DIA = 24 * 60;

export const TABELAS_DAS_LEITURAS = ["CREATE TABLE IF NOT EXISTS leituras (tela TEXT PRIMARY KEY, app TEXT NOT NULL, em INTEGER NOT NULL, dados TEXT NOT NULL)"];

/** O que o ajudante deve ler na próxima olhada, daqui a tantos segundos, no aplicativo que não contar o título: {código: [leituras]}. Na pausa, que costuma deixar os controles à vista, tudo. */
export function oQueLer(olhadas, agora, segundos) {
  const quando = agora + segundos * 1000;
  const emPausa = olhadas.some(({ aFundo, tocando }) => aFundo && tocando === false);
  const leituras = emPausa || Math.floor(quando / TUDO) > Math.floor(agora / TUDO) ? ["som", "partes", "tela"] : ["som"];
  return Object.fromEntries(paraLer(olhadas).map((app) => [app, leituras]));
}

/**
 * Completa cada uma das `olhadas` com o que o ajudante leu a fundo, que veio na `bruta` dela. Ficam com `aFundo` as do aplicativo que
 * ele leu e com `lido` as em que o título estava escrito na tela.
 */
export async function lerAFundo(banco, brutas, olhadas) {
  for (const [i, olhada] of olhadas.entries()) {
    const { aFundo } = brutas[i];
    if (!aFundo || typeof aFundo !== "object") continue;
    const [som, partes, tela, feita, erro] = ["som", "partes", "tela", "feita", "erro"].map((qual) => texto(aFundo[qual], MAIOR_LEITURA));
    olhada.aFundo = true;
    olhada.tocando ??= peloSom(som);
    const escrito = tela.split("\n").map((linha) => linha.split("\t")[2]).filter(Boolean);
    const tempos = temposDoVideo(escrito, olhada.em);
    if (tempos) Object.assign(olhada, noTocador(escrito, tempos, await nomesDaLista(banco)));
    if (partes || tela || feita) await guardarLeitura(banco, { em: olhada.em, app: olhada.app, som, partes, tela, feita, ...(erro && { erro }) });
  }
}

/**
 * Se o aplicativo toca alguma coisa: true, false, em pausa, ou null, sem saber. A primeira linha é o número dele, e cada uma das
 * outras, um som da TV, com o dono e o estado, separados por espaços ou, até o Android 9, por traços. Os cliques dos menus não
 * contam: a TV os dá por tocando para sempre.
 */
export function peloSom(som) {
  const [numeros, ...linhas] = som.split("\n");
  const sons = linhas.map((linha) => linha.match(/type:(\S+).*?u\/pid:(\d+)\/(\d+)\D*?state:(\w+)(.*)/)).filter(Boolean)
    .map(([, tipo, dono, numero, estado, resto]) => ({ dono, numero, estado, clique: /SoundPool|SONIFICATION/.test(tipo + resto) }));
  const dono = sons.find(({ numero }) => numeros.split(" ").includes(numero))?.dono;
  const estados = sons.filter((umSom) => umSom.dono === dono && !umSom.clique).map(({ estado }) => estado);
  return estados.includes("started") || (estados.includes("paused") ? false : null);
}

/** Os tempos dos controles do vídeo, {ms, falta}: quanto já passou e o total ou, com o sinal de menos, quanto falta. Null é que não estão à vista. */
function temposDoVideo(escrito, em) {
  const agora = emBrasilia(em).getUTCHours() * 60 + emBrasilia(em).getUTCMinutes();
  const tempos = escrito.flatMap((dito) => dito.split(/\s*\/\s*/)).map((dito) => dito.match(TEMPO)).filter(Boolean).map(([, menos, horas, minutos, segundos]) => ({
    ms: ((Number(horas ?? 0) * 60 + Number(minutos)) * 60 + Number(segundos)) * 1000,
    falta: Boolean(menos),
    hora: menos || horas || minutos > 23 ? null : Number(minutos) * 60 + Number(segundos),
  })).filter(({ hora }) => hora === null || Math.abs(hora - agora) > RELOGIO_TORTO);
  if (tempos.some(({ falta }) => falta)) return tempos;
  // Um só pode ser qualquer coisa; mais de dois são a grade dos canais ou a lista dos episódios.
  if (tempos.length !== 2) return null;
  const [de, ate] = tempos.map(({ hora }) => hora);
  return de !== null && ate !== null && (ate - de + UM_DIA) % UM_DIA <= MAIOR_PROGRAMA ? null : tempos;
}

/** O ponto e a duração, pelos tempos do vídeo; só com o que falta, não se sabe. */
function pontoPelos(tempos) {
  const falta = tempos.find((tempo) => tempo.falta);
  const [passou, total] = tempos.filter((tempo) => !tempo.falta).map(({ ms }) => ms).sort((a, b) => a - b);
  return passou === undefined ? {} : { posicao: passou, duracao: falta ? passou + falta.ms : total };
}

/** O título da lista escrito junto dos controles do vídeo, com o episódio e o ponto. Com mais de um, não dá para saber qual deles toca. */
function noTocador(escrito, tempos, lista) {
  const nomes = new Map(lista.flatMap((t) => [t.titulo, t.original].filter(Boolean).map((nome) => [normalizar(nome), t])));
  nomes.delete("");
  const achados = new Set(escrito.flatMap((dito) => {
    const inteiro = nomes.get(normalizar(dito));
    // O nome no meio de outras palavras só vale com o episódio junto: "Dark: T1 E2".
    return inteiro ? [inteiro] : episodioEm(dito) ? pedacosDe(dito).map((pedaco) => nomes.get(normalizar(pedaco))).filter((t) => t?.tipo === "serie") : [];
  }).map((t) => t.titulo));
  if (achados.size !== 1) return null;
  const [titulo] = achados;
  return { titulo, ...episodioEm(escrito.join(" | ")), ...pontoPelos(tempos), lido: true };
}

/** Guarda a leitura no lugar da de antes da mesma tela, que é a que só muda nos números. */
async function guardarLeitura(banco, { app, em, ...leitura }) {
  const mesma = await marcaDo([app, leitura.partes, leitura.tela].join("\n").replace(/\{[0-9a-f]+|\d+/g, ""));
  await banco.batch([
    banco.prepare("INSERT INTO leituras (tela, app, em, dados) VALUES (?1, ?2, ?3, ?4) ON CONFLICT (tela) DO UPDATE SET em = excluded.em, dados = excluded.dados").bind(mesma, app, em, JSON.stringify(leitura)),
    banco.prepare("DELETE FROM leituras WHERE tela NOT IN (SELECT tela FROM leituras ORDER BY em DESC LIMIT ?1)").bind(LEITURAS_GUARDADAS),
  ]);
}
