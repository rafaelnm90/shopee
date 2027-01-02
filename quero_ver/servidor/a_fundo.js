/**
 * O aplicativo que não conta ao Android o que está tocando, na Fire TV e na Google TV vista pela depuração. O ajudante, da versão 6 em
 * diante, lê nele o que se pede daqui, pelo nome (AFundo.java): o `som`, se ele toca alguma coisa; as `partes`, as telas de que é feito,
 * com o que cada uma recebeu para mostrar; e a `tela`, o que está escrito nela, com o que ela tem dentro em `feita`.
 *
 * O som diz se ele está tocando ou em pausa. A tela, enquanto os controles do vídeo estão à vista, diz o título, o episódio e o
 * ponto; um título escrito sem eles pode ser só um cartaz do catálogo ou um programa dos canais ao vivo.
 *
 * A tabela `leituras` guarda as últimas, uma para cada tela diferente, com as das fotos (foto.js) e o que a Fire TV respondeu quando
 * se quis abrir um episódio nela: é por ela que se aprende como cada aplicativo se mostra e que endereços ele abre.
 */

import { normalizar } from "../publico/js/base.js";
import { TEMPO_COMUM } from "../publico/js/episodios.js";
import { emBrasilia } from "./brasilia.js";
import { UM_MINUTO } from "./contagem.js";
import { nomesDaLista } from "./lista.js";
import { marcaDo } from "./segredos.js";
import { ehEste, episodioEm, paraLer, pedacosDe, texto } from "./tv.js";

/** De quanto em quanto tempo ele lê tudo. Para ler a tela, a TV trabalha mais por uns segundos: no meio disso, basta o som. */
const TUDO = 5 * UM_MINUTO;
/** Depois de tanto tempo em pausa sem a tela dizer de quanto é o vídeo, ela não vai dizer. */
const PROCURAR_A_DURACAO = 2 * UM_MINUTO;
/** O ponto escrito na tela é o mesmo que a TV conta se não passar disto dele: cada um arredonda para um lado. */
const MESMO_PONTO = 5000;
const LEITURAS_GUARDADAS = 150;
/** E de cada aplicativo, para o que mais se lê não tirar o lugar dos outros. */
const DE_CADA_UM = 50;
export const MAIOR_LEITURA = 30_000;

/** "12:34" ou "-1:02:03". */
const TEMPO = /^([-−]?)(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)$/;
/** O mesmo "12:34" pode ser uma hora: a do relógio da TV, que pode estar uns minutos torto, ou o começo e o fim de um programa, que dura no máximo isto. Em minutos. */
const RELOGIO_TORTO = 3;
const MAIOR_PROGRAMA = 5 * 60;
const UM_DIA = 24 * 60;

export const TABELAS_DAS_LEITURAS = ["CREATE TABLE IF NOT EXISTS leituras (tela TEXT PRIMARY KEY, app TEXT NOT NULL, em INTEGER NOT NULL, dados TEXT NOT NULL)"];

/**
 * O que o ajudante deve ler na próxima olhada, daqui a tantos segundos, no aplicativo que não contar o título: {código: [leituras]}. Na
 * pausa, que costuma deixar os controles à vista, tudo. Com o `procura`, também no que conta o título: falta saber de quanto é o vídeo, o
 * que só a tela dele diz.
 */
export function oQueLer(olhadas, agora, segundos, procura) {
  const quando = agora + segundos * 1000;
  const emPausa = olhadas.some(({ aFundo, tocando }) => aFundo && tocando === false);
  const tudo = procura || emPausa || Math.floor(quando / TUDO) > Math.floor(agora / TUDO);
  const leituras = [...(procura ? ["sempre"] : []), ...(tudo ? ["som", "partes", "tela"] : ["som"])];
  return Object.fromEntries(paraLer(olhadas).map((app) => [app, leituras]));
}

/**
 * Se vale procurar na tela de quanto é o vídeo do que se acompanha: a TV já disse o ponto dele, mas não isso, e a pessoa acabou de o
 * pausar.
 */
export const faltaADuracao = ({ controla, emPausa, certoEm, olhou, posicao, partes, parte }) =>
  Boolean(controla && emPausa && posicao && partes[parte] && !partes[parte].exata) && olhou - certoEm < PROCURAR_A_DURACAO;

/**
 * Completa cada uma das `olhadas` com o que o ajudante leu a fundo, que veio na `bruta` dela. Ficam com `aFundo` as do aplicativo que
 * ele leu, com `mudo` as em que ele está aberto sem som nenhum e com `lido` as em que o título estava escrito na tela. Da TV que já
 * contou o ponto, a tela só diz a duração.
 */
export async function lerAFundo(banco, brutas, olhadas) {
  for (const [i, olhada] of olhadas.entries()) {
    const { aFundo } = brutas[i];
    if (!aFundo || typeof aFundo !== "object") continue;
    const [som, partes, tela, feita, erro] = ["som", "partes", "tela", "feita", "erro"].map((qual) => texto(aFundo[qual], MAIOR_LEITURA));
    olhada.aFundo = true;
    olhada.tocando ??= peloSom(som);
    // O número dele na frente diz que a TV sabe contar do som; a antiga, que não sabe, também não diz nada.
    olhada.mudo = olhada.tocando === null && /^\d/.test(som);
    const escrito = tela.split("\n").map((linha) => linha.split("\t")[2]).filter(Boolean);
    const tempos = temposEscritos(escrito.flatMap((dito) => dito.split(/\s*\/\s*/)), olhada.em);
    if (saoDoVideo(tempos)) Object.assign(olhada, olhada.posicao === null ? noTocador(escrito, tempos, await nomesDaLista(banco)) : comADuracao(olhada, tempos, await nomesDaLista(banco)));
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

/**
 * Os tempos no meio do que está escrito, cada um sozinho no seu texto: {ms, falta, hora}, com o sinal de menos em `falta` e a `hora` do
 * dia que ele também pode ser. O do relógio da TV fica de fora.
 */
export function temposEscritos(escrito, em) {
  const agora = emBrasilia(em).getUTCHours() * 60 + emBrasilia(em).getUTCMinutes();
  return escrito.map((dito) => dito.match(TEMPO)).filter(Boolean).map(([, menos, horas, minutos, segundos]) => ({
    ms: ((Number(horas ?? 0) * 60 + Number(minutos)) * 60 + Number(segundos)) * 1000,
    falta: Boolean(menos),
    hora: menos || horas || minutos > 23 ? null : Number(minutos) * 60 + Number(segundos),
  })).filter(({ hora }) => hora === null || Math.abs(hora - agora) > RELOGIO_TORTO);
}

/**
 * Se estes são os tempos dos controles do vídeo: quanto já passou e o total ou, com o sinal de menos, quanto falta. Um só pode ser
 * qualquer coisa; mais de dois são a grade dos canais ou a lista dos episódios.
 */
export function saoDoVideo(tempos) {
  if (tempos.some(({ falta }) => falta)) return true;
  if (tempos.length !== 2) return false;
  const [de, ate] = tempos.map(({ hora }) => hora);
  return de === null || ate === null || (ate - de + UM_DIA) % UM_DIA > MAIOR_PROGRAMA;
}

/**
 * O ponto e a duração, pelos tempos do vídeo; só com o que falta, não se sabe. Sem o sinal de menos, o segundo tanto pode ser o total
 * quanto o que falta: vale o que chega mais perto dos `minutos` que o título costuma ter.
 */
export function pontoPelos(tempos, minutos) {
  const falta = tempos.find((tempo) => tempo.falta);
  const ditos = tempos.filter((tempo) => !tempo.falta).map(({ ms }) => ms);
  const [passou, total] = ditos.toSorted((a, b) => a - b);
  if (passou === undefined) return {};
  if (falta) return { posicao: passou, duracao: passou + falta.ms };
  const longe = (ms) => Math.abs(ms - minutos * UM_MINUTO);
  return longe(passou + total) < longe(total) ? { posicao: ditos[0], duracao: passou + total } : { posicao: passou, duracao: total };
}

/** Só as letras e os números: o espaço e os sinais de um nome mudam de uma tela para outra. */
const soLetras = (nome) => normalizar(nome).replaceAll(" ", "");

/** Os títulos da lista (nomesDaLista) por cada nome que têm. */
export function porNome(lista) {
  const nomes = new Map();
  for (const t of lista) for (const nome of new Set([t.titulo, t.original].map(soLetras))) if (nome) nomes.set(nome, [...(nomes.get(nome) || []), t]);
  return nomes;
}

/**
 * Os títulos da lista, vinda do porNome, com o nome escrito num destes textos. No meio de outras palavras, ele só vale com o episódio
 * junto: "Dark: T1 E2". O tempo de um vídeo não é nome: "3:00" não é "300".
 */
export function titulosEscritos(escrito, nomes) {
  const com = (dito) => nomes.get(soLetras(dito)) || [];
  return [...new Set(escrito.filter((dito) => !TEMPO.test(dito)).flatMap((dito) => {
    const inteiro = com(dito);
    return inteiro.length || !episodioEm(dito) ? inteiro : pedacosDe(dito).flatMap(com).filter(({ tipo }) => tipo === "serie");
  }))];
}

/** De quanto é o vídeo que a TV diz estar tocando, {duracao}, pelos tempos escritos nela, se o ponto deles for mesmo o que ela conta. */
function comADuracao(olhada, tempos, lista) {
  const { posicao, duracao } = pontoPelos(tempos, lista.find((t) => ehEste(t, olhada))?.duracao || TEMPO_COMUM.serie);
  return Math.abs(posicao - olhada.posicao) <= MESMO_PONTO ? { duracao } : null;
}

/** O título da lista escrito junto dos controles do vídeo, com o episódio e o ponto. Com mais de um, não dá para saber qual deles toca. */
function noTocador(escrito, tempos, lista) {
  const [t, ...outros] = titulosEscritos(escrito, porNome(lista));
  if (!t || outros.some(({ titulo }) => titulo !== t.titulo)) return null;
  return { titulo: t.titulo, ...episodioEm(escrito.join(" | ")), ...pontoPelos(tempos, t.duracao), lido: true };
}

/**
 * O que uma TV respondeu ao pedido de abrir um endereço nela. Os de um streaming são todos do mesmo jeito: fica o último de cada um. Na LG,
 * o último de cada jeito de o mandar (lg.js).
 */
export function anotarOQueAbriu(banco, { link, disse, volta }, agora = Date.now()) {
  const onde = volta?.app ? `${texto(volta.app, 100)}, ${texto(volta.jeito, 20) || "só o aplicativo"}` : link.split("/")[2];
  return guardarLeitura(banco, { em: agora, app: `abrir em ${onde}`, link, disse });
}

const anotarDaTv = (banco, oQue, { tv, disse }, agora) => guardarLeitura(banco, { em: agora, app: `${oQue} de ${texto(tv, 80)}`, disse: texto(disse, MAIOR_LEITURA) });
/** O que a Google TV disse de si quando a pessoa ligou a depuração dela, a marca, o modelo e os aplicativos que tem, ou por que não deu. */
export const anotarADepuracao = (banco, disse, agora = Date.now()) => anotarDaTv(banco, "depuração", disse, agora);
/** O que uma TV respondeu quando o celular a mandou desligar, ou por que não deu. */
export const anotarODesligar = (banco, disse, agora) => anotarDaTv(banco, "desligar", disse, agora);
/** O que um Fire TV sabe da TV em que está encaixado ou, com o `escolheu`, o jeito de mexer no volume dela que a pessoa escolheu. */
export const anotarOVolume = (banco, { tv, disse, escolheu }, agora) => anotarDaTv(banco, escolheu ? "volume escolhido" : "volume", { tv, disse: escolheu || disse }, agora);

/** Guarda a leitura no lugar da de antes da mesma tela, que é a que só muda nos números. */
export async function guardarLeitura(banco, { app, em, ...leitura }) {
  const mesma = await marcaDo([app, leitura.partes, leitura.tela].join("\n").replace(/\{[0-9a-f]+|\d+/g, ""));
  await banco.batch([
    banco.prepare("INSERT INTO leituras (tela, app, em, dados) VALUES (?1, ?2, ?3, ?4) ON CONFLICT (tela) DO UPDATE SET em = excluded.em, dados = excluded.dados").bind(mesma, app, em, JSON.stringify(leitura)),
    banco.prepare("DELETE FROM leituras WHERE app = ?1 AND tela NOT IN (SELECT tela FROM leituras WHERE app = ?1 ORDER BY em DESC LIMIT ?2)").bind(app, DE_CADA_UM),
    banco.prepare("DELETE FROM leituras WHERE tela NOT IN (SELECT tela FROM leituras ORDER BY em DESC LIMIT ?1)").bind(LEITURAS_GUARDADAS),
  ]);
}
