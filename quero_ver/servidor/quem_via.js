/**
 * Quem estava vendo. O que passa na TV sem a pessoa ter dito que ia ver pode ser dela ou de outra pessoa da casa: fica
 * guardado, e só vai para a lista quando ela disser que era ela, na hora ou depois de ver tudo (README.md, Decisões do Rafael).
 * As perguntas e as respostas são do perguntas.js.
 *
 * A gaveta `quem-via` guarda:
 * - `parou`: onde ela parou em cada título, para continuar daí: {temporada, episodio, ms, visto, depoisDe, servicos, aberto, tv,
 *   dizONome, sinal, em, errou}, o `aberto` é o streaming em que o via, e o `errou`, quantas vezes a TV voltou a ele e não era isso;
 * - `passou`: a dúvida de cada título que ficou sem resposta, com os campos dela (contagem.js) e {ate, t, servicos, onde, tv,
 *   aberto, seguinte}: até que hora passou, o título, os streamings dele, em qual a TV estava e onde ele ficou, como no `parou`,
 *   ou null se não sobrou nada;
 * - `ficou`: o streaming que ficou aberto numa TV que não diz o que toca, sem ninguém dizer o quê: {n, tv, s, nome, de, ate,
 *   adivinhar}, o `adivinhar` é que ainda se pode perguntar se é o que ela tinha parado ali;
 * - `calados`: o que ela já disse que não era com ela, por TV, e até que horas ninguém pergunta;
 * - `contam`: os aplicativos em que uma Fire TV já disse se algo tocava: {em, caladaEm}, a última vez e a primeira olhada depois
 *   dela sem dizer nada;
 * - `nada`: quantas vezes seguidas ela disse, de um streaming com canais ao vivo, que não viu nele nada da lista;
 * - `leu`: o que estava escrito por último na tela de cada TV (a_fundo.js): {em, titulo, temporada, episodio, posicao, duracao}.
 */

import { MAIS_SEGUIDOS, PARTE_VISTA, mesmoEpisodio, quemViu } from "../publico/js/episodios.js";
import { noServico } from "../publico/js/servicos.js";
import { deQuandoAQuando } from "./brasilia.js";
import { MESMA_VEZ, UM_MINUTO, novaDuvida } from "./contagem.js";
import { lerJson } from "./segredos.js";
import { contaOQueToca, mostrando, oQueToca, servicoDa } from "./tv.js";

const UM_DIA = 24 * 60 * UM_MINUTO;
/** Por quanto tempo valem o ponto em que ela parou e a pergunta sem resposta. Do que viu num streaming, sem o nome, ninguém lembra tanto. */
const LEMBRAR = 14 * UM_DIA;
const LEMBRAR_O_LUGAR = 7 * UM_DIA;
/** Uma versão nova do aplicativo pode deixar de contar o que toca. */
const LEMBRAR_DE_QUEM_CONTA = 30 * UM_DIA;
/** Sozinho, o celular só olha a TV de 15 em 15 minutos: quando ele a acha num streaming, ela já está lá, em média, há metade disso. */
const JA_ESTAVA = 7.5 * UM_MINUTO;
/** Com o streaming aberto, ela ainda pode estar escolhendo o que ver. Passado este tempo, a pergunta vem já na segunda olhada. */
export const ESCOLHENDO = 12 * UM_MINUTO;
/** Entre uma olhada e outra, a TV não saiu dali se elas têm, no máximo, este tempo entre si. */
const EM_SEGUIDA = 20 * UM_MINUTO;
/** Menos que isto num streaming não dá nem um episódio. Com a TV ainda nele, a pergunta espera uma hora, para não vir no começo do filme. */
const DEU_PARA_VER = 15 * UM_MINUTO;
const AINDA_NELE = 60 * UM_MINUTO;
/** Sem notícia da TV por este tempo, ela já saiu dali. */
const SEM_NOTICIA_DALI = 20 * UM_MINUTO;
const LUGARES_GUARDADOS = 30;
/** Quantas vezes ele imagina que ela voltou ao que tinha parado, ou que viu algo da lista num canal ao vivo, antes de desistir. */
const PALPITES = 2;
/** Os que também passam canais ao vivo, e a TV não diz quando é um deles. */
const COM_CANAIS = ["claro", "pluto"];
/** No YouTube se vê de tudo: a TV aberta nele não diz nada sobre os filmes e as séries da lista. */
const DE_TUDO = ["youtube"];

export async function lerQuemVia(gaveta, agora) {
  const { parou = {}, passou = {}, ficou = [], calados = {}, contam = {}, nada = {}, leu = {} } = (await lerJson(gaveta, "quem-via")) || (await daUltimaVez(gaveta));
  const soOs = (mapa, vale) => Object.fromEntries(Object.entries(mapa).filter(([, v]) => vale(v)));
  return {
    parou: soOs(parou, ({ em }) => agora - em < LEMBRAR),
    passou: soOs(passou, ({ ate }) => agora - ate < LEMBRAR),
    ficou: ficou.filter(({ ate }) => agora - ate < LEMBRAR_O_LUGAR).slice(-LUGARES_GUARDADOS),
    calados: soOs(calados, (ate) => ate > agora),
    contam: soOs(contam, ({ em }) => agora - em < LEMBRAR_DE_QUEM_CONTA),
    nada,
    leu,
  };
}

export const guardarQuemVia = (gaveta, quemVia) => gaveta.guardar("quem-via", JSON.stringify(quemVia));

/** Quem usava o ajudante antes de haver esta gaveta: onde ela parou da última vez ainda está no `vendo`. */
async function daUltimaVez(gaveta) {
  const quemVia = { parou: {}, passou: {} };
  const vendo = await lerJson(gaveta, "vendo");
  if (vendo?.fim) encerrar(quemVia, vendo);
  return quemVia;
}

/* Começar e acabar. */

/**
 * De onde o título `t`, da lista, continua: de depois do que passou sem resposta ou de onde ela parou. Null é que não se sabe: ela
 * já viu dali em diante por outro caminho, ou desmarcou o que vinha antes.
 */
export function lugarDe({ passou, parou }, t) {
  const viu = quemViu(t);
  const lugar = parou[t.id];
  const aindaVale = lugar && (!lugar.depoisDe || viu(lugar.depoisDe));
  return [passou[t.id]?.seguinte, aindaVale && lugar].find((l) => l && !viu(l)) || null;
}

/** Uma TV esquecida ligada não junta episódios para sempre. */
export const guardouDemais = (duvida) => (duvida?.partes.length || 0) >= MAIS_SEGUIDOS;

/** Se o que falta deste título já passou, ou já passou demais, e espera a resposta dela. */
export const esperaResposta = ({ passou }, id) => Boolean(passou[id]) && (!passou[id].seguinte || guardouDemais(passou[id]));

/**
 * O começo do que está sendo visto; quem tinha parado no meio do mesmo segue de onde estava. Quando ninguém disse que é ela, o
 * `porque` diz de onde veio a dúvida, e a que já havia dele, sem resposta, continua; na que só sabe o lugar, o `nele` é desde
 * quando a TV está ali, como no `ficou`. O `segue` é ela dizer que vai ver o que a TV já está passando, o `sinal`, a última vez
 * em que se soube dela, e o `ponto`, quanto já tinha passado, quando a TV o disse.
 */
export function comecar(quemVia, { em, t, servicos, partes, porque = null, segue = false, sinal = em, nele, ponto }, agora) {
  const pendente = quemVia.passou[t.id];
  const lugar = [(porque || segue) && pendente?.seguinte, quemVia.parou[t.id]].find((l) => l && mesmoEpisodio(l, partes[0]));
  if (pendente && (porque || !pendente.partes.length)) delete quemVia.passou[t.id];
  const visto = ponto ?? lugar?.visto ?? 0;
  const { n, de, partes: guardadas, perguntadas } = pendente || { ...novaDuvida(porque, em), ...(nele && { de: nele.de }) };
  quemVia.ficou = quemVia.ficou.filter((f) => f !== nele);
  return {
    em, desde: agora, sinal, t, servicos, partes, parte: 0, marcada: false,
    visto: nele ? Math.min(visto + JA_ESTAVA, partes[0].ms * PARTE_VISTA - 1) + em - nele.de : visto,
    duvida: porque ? { n, porque, de, partes: guardadas, perguntadas } : null,
  };
}

/** Os streamings em que a TV está, ou pode estar, com o que ela foi ver, numa frase: "na HBO Max ou na Netflix". */
export function ondeEle({ servicos, aberto }) {
  const certo = servicos.filter(({ s }) => s === aberto);
  return (certo.length ? certo : servicos).map(({ s, nome }) => noServico(s, nome)).join(" ou ") || "no streaming";
}

/** O ponto da fila em que ela para, com `visto` já passado da parte de número `i`, ou null se a fila acabou antes. */
function lugarEm({ partes, servicos, aberto, tv, peloNome, sinal, certoEm }, i, visto) {
  if (!partes[i]) return null;
  const { temporada, episodio } = partes[i - 1] || {};
  return { ...partes[i], visto, ...(episodio && { depoisDe: { temporada, episodio } }), servicos, aberto, tv, dizONome: Boolean(peloNome), sinal, em: certoEm };
}

/** A dúvida como ela fica guardada até a resposta. */
export const semResposta = (vendo, seguinte = null) => {
  const { t, servicos, tv, aberto, certoEm, duvida } = vendo;
  return { ...duvida, ate: certoEm, t, servicos, onde: ondeEle(vendo), tv, aberto, seguinte };
};

/** Esta vez na TV acabou: fica guardado onde ela parou e, na dúvida, o que passou. */
export function encerrar(quemVia, vendo) {
  const { t, partes, parte, marcada, visto, duvida, certoEm } = vendo;
  vendo.fim = certoEm ? "acabou" : "perdeu";
  if (!certoEm) return;
  const lugar = lugarEm(vendo, parte + (marcada ? 1 : 0), marcada ? 0 : visto);
  if (!duvida) parouEm(quemVia, t, lugar);
  else {
    // Até faltar sinal dela, era ela.
    if (duvida.porque === "tempo") parouEm(quemVia, t, lugarEm(vendo, partes.findIndex((p) => mesmoEpisodio(p, duvida.partes[0] || partes[parte])), 0));
    quemVia.passou[t.id] = semResposta(vendo, lugar);
  }
}

export function parouEm({ parou }, { id }, lugar) {
  if (lugar) parou[id] = lugar;
  else delete parou[id];
}

/** A TV voltou ao streaming em que ela tinha parado neste título, e não era ela, ou não era isso. */
export function errouOPalpite({ parou }, { id }) {
  if (!parou[id]) return;
  parou[id].errou = (parou[id].errou || 0) + 1;
  if (parou[id].errou >= PALPITES) delete parou[id];
}

/** Ela está vendo, mas o que passou antes disso segue sem resposta. */
export function daquiEmDiante(quemVia, vendo, agora) {
  if (vendo.duvida?.partes.length) quemVia.passou[vendo.t.id] = semResposta(vendo);
  Object.assign(vendo, { duvida: null, sinal: agora });
}

/* Quando não perguntar. */

const chaveDe = (tv, oQue) => `${tv}|${oQue}`;

/** Enquanto esta TV continuar nisto, um título ou um streaming, ninguém pergunta se é ela. */
export const calar = ({ calados }, tv, oQue, em) => Object.assign(calados, { [chaveDe(tv, oQue)]: em + MESMA_VEZ });

/** Se é para ficar calado sobre o que esta TV mostra. Cada olhada em que ela segue nisto renova o silêncio. */
export function calado(quemVia, { tv, em }, oQue) {
  if (!(quemVia.calados[chaveDe(tv, oQue)] > em)) return false;
  calar(quemVia, tv, oQue, em);
  return true;
}

/** Ela disse que vai ver: do título e dos streamings dele, em qualquer TV, já se pode perguntar. */
export function descalar({ calados, nada }, { t, servicos }) {
  const dele = [t.id, ...servicos.map(({ s }) => s)];
  for (const chave of Object.keys(calados)) if (dele.includes(chave.split("|").at(-1))) delete calados[chave];
  for (const s of dele) delete nada[s];
}

/**
 * Da Fire TV que já contou se este aplicativo tocava, o silêncio também diz algo: ela está no menu dele, e a olhada fica com o
 * `noMenu`. Uma sozinha sem dizer nada pode ser só a troca de um vídeo por outro. As outras TVs respondem ao celular por duas
 * conversas, e nelas o silêncio pode ser só a que falhou.
 */
export function ouvirOSilencio({ contam }, olhadas) {
  for (const olhada of olhadas.filter(({ tipo }) => tipo === "fire")) {
    const chave = chaveDe(olhada.tv, olhada.app || olhada.nome);
    const antes = contam[chave];
    if (contaOQueToca(olhada)) contam[chave] = { em: olhada.em };
    else if (antes?.caladaEm < olhada.em) olhada.noMenu = true;
    else if (antes) antes.caladaEm = olhada.em;
  }
}

/* O nome escrito na tela. */

/** O nome do título só fica na tela com os controles do vídeo, e some com eles: guarda o que cada TV mostrou por último. */
export function lembrarDoEscrito({ leu }, olhadas) {
  for (const { lido, tv, app, em, titulo, temporada, episodio, posicao, duracao } of olhadas) if (lido) leu[chaveDe(tv, app)] = { em, titulo, temporada, episodio, posicao, duracao };
}

/** A olhada na TV que toca sem nada escrito, com o que estava escrito nela há pouco, se foi depois de `desde`. As outras voltam como são. */
export function comOEscrito({ leu }, olhada, desde) {
  const { em, posicao: ponto, ...lido } = leu[chaveDe(olhada.tv, olhada.app)] || {};
  return em > desde && olhada.em - em <= EM_SEGUIDA && olhada.tocando && !oQueToca(olhada) ? { ...olhada, ...lido, ponto } : olhada;
}

/* O streaming aberto na TV que não diz o que toca. */

/** O streaming que esta TV mostra sem dizer o quê, ou null. */
export function soOLugar(olhada) {
  const s = mostrando(olhada) && !oQueToca(olhada) ? servicoDa(olhada) : null;
  return DE_TUDO.includes(s) ? null : s;
}

/** O registro de que esta TV segue neste streaming desde antes, sem ninguém ter dito o que vê. */
export const seguiuNele = ({ ficou }, { tv, em }, s) => ficou.find((f) => f.tv === tv && f.s === s && em - f.ate <= MESMA_VEZ);

/** O registro de que ela está neste streaming há tempo bastante para já ter escolhido o que ver, enquanto ainda se pode perguntar se é o que tinha parado nele. */
export function jaEscolheu(quemVia, olhada, s) {
  const nele = seguiuNele(quemVia, olhada, s);
  return nele?.adivinhar && olhada.em - nele.de >= ESCOLHENDO && olhada.em - nele.ate <= EM_SEGUIDA ? nele : null;
}

/** O que ela vê nesta TV já se sabe: o streaming que segue aberto depois disso não é ela voltando a ele. */
export function naoAdivinhar({ ficou }, tv) {
  for (const f of ficou) if (f.tv === tv) delete f.adivinhar;
}

/** Guarda desde quando e até quando a TV ficou num streaming, para o app perguntar o que ela viu. */
export function ficouNele(quemVia, { tv, em }, { s, nome }, adivinhar) {
  if (quemVia.nada[s] >= PALPITES) return;
  const aberto = seguiuNele(quemVia, { tv, em }, s);
  if (aberto) return Object.assign(aberto, { ate: em });
  // O número da pergunta é só dela, e o das dúvidas é a hora em que começaram.
  let n = em + 1;
  while (quemVia.ficou.some((f) => f.n === n)) n++;
  quemVia.ficou.push({ n, tv, s, nome, de: em, ate: em, ...(adivinhar && { adivinhar }) });
}

/** Ela disse se viu algo da lista neste streaming. Onde quase sempre é um canal ao vivo, ninguém pergunta para sempre. */
export function viuAlgoNele({ nada }, s, viu) {
  if (viu) delete nada[s];
  else if (COM_CANAIS.includes(s)) nada[s] = (nada[s] || 0) + 1;
}

/** O tempo dos streamings que ela ainda pode dizer o que viu, para o app: [{n, s, nome, de, ate, texto}]. */
export const ondeFicou = ({ ficou }, agora) => ficou
  .filter(({ de, ate }) => ate - de >= (agora - ate > SEM_NOTICIA_DALI ? DEU_PARA_VER : AINDA_NELE))
  .map(({ n, s, nome, de, ate }) => ({ n, s, nome, de, ate, texto: `A TV ficou ${noServico(s, nome)} ${deQuandoAQuando(de, ate, agora)}.` }));
