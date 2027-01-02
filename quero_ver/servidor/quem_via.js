/**
 * Quem estava vendo. O que a TV diz pelo nome conta como da pessoa, até ela dizer que não é. O que é só um palpite fica guardado, e só
 * vai para a lista quando ela disser que era ela, na hora ou depois de ver tudo (README.md, Decisões do Rafael). As perguntas e as
 * respostas são do perguntas.js.
 *
 * A gaveta `quem-via` guarda:
 * - `parou`: onde ela parou em cada título, para continuar daí: {temporada, episodio, ms, visto, depoisDe, servicos, aberto, tv,
 *   dizONome, sinal, em, presumo, errou}, o `aberto` é o streaming em que o via, o `presumo`, que ela nunca disse que era ela, e o
 *   `errou`, quantas vezes a TV voltou a ele e não era isso;
 * - `passou`: a dúvida de cada título que ficou sem resposta, com os campos dela (contagem.js) e {ate, t, servicos, onde, tv,
 *   aberto, seguinte}: até que hora passou, o título, os streamings dele, em qual a TV estava e onde ele ficou, como no `parou`,
 *   ou null se não sobrou nada;
 * - `ficou`: o streaming que ficou aberto numa TV que não diz o que toca, sem ninguém dizer o quê: {n, tv, tipo, s, nome, de, desde,
 *   ate, adivinhar, sabido, sabeAte, fechado}, o `desde` é quando a TV entrou nele pela última vez, e só há com ela ainda ali, o
 *   `adivinhar` é que ainda se pode perguntar se é o que ela tinha parado nele, o `sabido`, quanto desse tempo as fotos da tela já
 *   disseram o que era, até a hora `sabeAte`, e o `fechado`, que dali em diante ela disse o que via;
 * - `calados`: o que ela já disse que não era com ela, por TV, e até que horas ninguém pergunta. O controle da TV que ela tirou do alto das
 *   notificações (no_alto.js) fica aqui também;
 * - `contam`: os aplicativos em que a TV vista pela depuração já disse se algo tocava: {em, caladaEm}, a última vez e a primeira
 *   olhada depois dela sem dizer nada;
 * - `nada`: quantas vezes seguidas ela disse, de um streaming com canais ao vivo, que não viu nele nada da lista;
 * - `deManha`: os avisos do que foi marcado de madrugada sem ninguém dizer que era ela, que esperam a manhã;
 * - `leu`: o que estava escrito por último na tela de cada TV (a_fundo.js): {em, titulo, temporada, episodio, posicao, duracao}.
 */

import { MAIS_SEGUIDOS, mesmoEpisodio, quemViu } from "../publico/js/episodios.js";
import { noServico } from "../publico/js/servicos.js";
import { aQueHoras, deQuandoAQuando, desdeQuando } from "./brasilia.js";
import { MESMA_VEZ, UM_MINUTO, desligou, novaDuvida, saiu } from "./contagem.js";
import { lerJson } from "./segredos.js";
import { contaOQueToca, mostrando, oQueToca, pelaDepuracao, servicoDa, soOAplicativo } from "./tv.js";

const UM_DIA = 24 * 60 * UM_MINUTO;
/** Por quanto tempo valem o ponto em que ela parou e a pergunta sem resposta. Do que viu num streaming, sem o nome, ninguém lembra tanto. */
const LEMBRAR = 14 * UM_DIA;
const LEMBRAR_O_LUGAR = 7 * UM_DIA;
/** Uma versão nova do aplicativo pode deixar de contar o que toca. */
const LEMBRAR_DE_QUEM_CONTA = 30 * UM_DIA;
/** Com o streaming aberto, ela ainda pode estar escolhendo o que ver. Passado este tempo, a pergunta vem já na segunda olhada. */
export const ESCOLHENDO = 12 * UM_MINUTO;
/** Entre uma olhada e outra, a TV não saiu dali se elas têm, no máximo, este tempo entre si. */
const EM_SEGUIDA = 20 * UM_MINUTO;
/** Menos que isto num streaming não dá nem um episódio. Com a TV ainda nele, a pergunta espera uma hora, para não vir no começo do filme. */
const DEU_PARA_VER = 15 * UM_MINUTO;
const AINDA_NELE = 60 * UM_MINUTO;
/** Sem notícia da TV por este tempo, ela já saiu dali. Antes disso, passado o AGORA_MESMO, ninguém diz que ela ainda está. */
const SEM_NOTICIA_DALI = 20 * UM_MINUTO;
const AGORA_MESMO = 2 * UM_MINUTO;
const LUGARES_GUARDADOS = 30;
/** Quantas vezes ele imagina que ela voltou ao que tinha parado, ou que viu algo da lista num canal ao vivo, antes de desistir. */
const PALPITES = 2;
/** Os que também passam canais ao vivo, e a TV não diz quando é um deles. */
const COM_CANAIS = ["claro", "pluto"];
/** No YouTube se vê de tudo: a TV aberta nele não diz nada sobre os filmes e as séries da lista. */
const DE_TUDO = ["youtube"];

export async function lerQuemVia(gaveta, agora) {
  const { parou = {}, passou = {}, ficou = [], calados = {}, contam = {}, nada = {}, leu = {}, deManha = [] } = (await lerJson(gaveta, "quem-via")) || (await daUltimaVez(gaveta));
  const soOs = (mapa, vale) => Object.fromEntries(Object.entries(mapa).filter(([, v]) => vale(v)));
  return {
    parou: soOs(parou, ({ em }) => agora - em < LEMBRAR),
    passou: soOs(passou, ({ ate }) => agora - ate < LEMBRAR),
    ficou: ficou.filter(({ ate }) => agora - ate < LEMBRAR_O_LUGAR).slice(-LUGARES_GUARDADOS),
    calados: soOs(calados, (ate) => ate > agora),
    contam: soOs(contam, ({ em }) => agora - em < LEMBRAR_DE_QUEM_CONTA),
    nada,
    leu,
    deManha,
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
 * `porque` diz de onde veio a dúvida, e a que já havia dele, sem resposta, continua. O `segue` é ela dizer que vai ver o que a TV já
 * está passando, o `sinal`, a última vez em que se soube dela, o `ponto`, quanto já tinha passado, quando a TV o disse, e o `ja`,
 * quanto ela diz que já viu.
 *
 * Na dúvida que só sabe o lugar, o `nele` é o do `ficou`, e tudo é palpite: conta só o que passou do tempo de ela escolher, para ninguém
 * dar como visto o episódio em que ela ainda está. A dúvida leva esse tempo, `escolhendo`, até a TV sair dali (largar, na contagem.js),
 * o `nele` e, em `antes`, a que já havia: os dois voltam como eram se o palpite não der em nada.
 */
export function comecar(quemVia, { em, t, servicos, partes, porque = null, segue = false, sinal = em, nele, ponto, ja }, agora) {
  const pendente = quemVia.passou[t.id];
  const lugar = [(porque || segue) && pendente?.seguinte, quemVia.parou[t.id]].find((l) => l && mesmoEpisodio(l, partes[0]));
  if (pendente && (porque || !pendente.partes.length)) delete quemVia.passou[t.id];
  const visto = ponto ?? ja ?? lugar?.visto ?? 0;
  const { n, de, partes: guardadas, perguntadas } = pendente || { ...novaDuvida(porque, em), ...(nele && { de: nele.desde }) };
  quemVia.ficou = quemVia.ficou.filter((f) => f !== nele);
  return {
    em, desde: agora, sinal, t, servicos, partes, parte: 0, marcada: false,
    visto: nele ? visto + em - nele.desde - ESCOLHENDO : visto,
    duvida: porque ? { n, porque, de, partes: [...guardadas], perguntadas, ...(nele && { escolhendo: ESCOLHENDO, nele, antes: pendente }) } : null,
  };
}

/** Os streamings em que a TV está, ou pode estar, com o que ela foi ver, numa frase: "na HBO Max ou na Netflix". */
export function ondeEle({ servicos, aberto }) {
  const certo = servicos.filter(({ s }) => s === aberto);
  return (certo.length ? certo : servicos).map(({ s, nome }) => noServico(s, nome)).join(" ou ") || "no streaming";
}

/**
 * Se ela nunca disse que é ela que vê o que se acompanha: o que a TV disse sozinha (`presumo`) ou o que veio nela depois do que ela disse
 * que via (`emendou`).
 */
export const ninguemDisse = ({ presumo, emendou }) => Boolean(presumo || emendou);
/** Agora ela disse. */
export const eEla = (vendo, agora) => Object.assign(vendo, { duvida: null, presumo: false, emendou: false, sinal: agora });

/** O ponto da fila em que ela para, com `visto` já passado da parte de número `i`, ou null se a fila acabou antes. */
function lugarEm(vendo, i, visto) {
  const { partes, servicos, aberto, tv, peloNome, sinal, certoEm } = vendo;
  if (!partes[i]) return null;
  const { temporada, episodio } = partes[i - 1] || {};
  const presumo = ninguemDisse(vendo);
  return { ...partes[i], visto, ...(episodio && { depoisDe: { temporada, episodio } }), servicos, aberto, tv, dizONome: Boolean(peloNome), sinal, em: certoEm, ...(presumo && { presumo }) };
}

/** A dúvida como ela fica guardada até a resposta. */
export const semResposta = (vendo, seguinte = null) => {
  const { t, servicos, tv, aberto, certoEm, duvida: { n, porque, de, partes, perguntadas } } = vendo;
  return { n, porque, de, partes, perguntadas, ate: certoEm, t, servicos, onde: ondeEle(vendo), tv, aberto, seguinte };
};

/** O que fica guardado do palpite: só o que deu tempo de ver. Sem nada disso, ela pode nem ter voltado ao título, e vale o de antes. */
function doPalpite(vendo, seguinte) {
  const { antes, partes } = vendo.duvida;
  return partes.length > (antes?.partes.length || 0) ? semResposta(vendo, seguinte) : antes;
}

/** Esta vez na TV acabou: fica guardado onde ela parou e, na dúvida, o que passou. O `parouAntes` é onde ela tinha parado até aqui. */
export function encerrar(quemVia, vendo) {
  const { t, partes, parte, marcada, visto, duvida, certoEm } = vendo;
  Object.assign(vendo, { fim: certoEm ? "acabou" : "perdeu", parouAntes: quemVia.parou[t.id] });
  if (!certoEm) return;
  const lugar = lugarEm(vendo, parte + (marcada ? 1 : 0), marcada ? 0 : visto);
  if (!duvida) return parouEm(quemVia, t, lugar);
  // Até faltar sinal dela, era ela.
  if (duvida.porque === "tempo") parouEm(quemVia, t, lugarEm(vendo, partes.findIndex((p) => mesmoEpisodio(p, duvida.partes[0] || partes[parte])), 0));
  const guardada = duvida.porque === "lugar" ? doPalpite(vendo, lugar) : semResposta(vendo, lugar);
  if (guardada) quemVia.passou[t.id] = guardada;
}

export function parouEm({ parou }, { id }, lugar) {
  if (lugar) parou[id] = lugar;
  else delete parou[id];
}

/** O que contava como dela não era: ela continua onde tinha parado antes. */
export function naoEraEla(quemVia, vendo) {
  if (vendo.fim) parouEm(quemVia, vendo.t, vendo.parouAntes);
  vendo.fim = "acabou";
}

/** A TV voltou ao streaming em que ela tinha parado neste título, e não era ela, ou não era isso. */
export function errouOPalpite({ parou }, { id }) {
  if (!parou[id]) return;
  parou[id].errou = (parou[id].errou || 0) + 1;
  if (parou[id].errou >= PALPITES) delete parou[id];
}

/** Ela disse em que episódio está. O que passou antes disso segue sem resposta, menos o palpite desta vez, que não era aquele. */
export function daquiEmDiante(quemVia, vendo, agora) {
  const { t, duvida } = vendo;
  const guardada = duvida?.porque === "lugar" ? duvida.antes : duvida && semResposta(vendo);
  if (guardada?.partes.length) quemVia.passou[t.id] = { ...guardada, seguinte: null };
  eEla(vendo, agora);
}

/**
 * Onde ela parou no meio de cada título, para o app dizer: {id: {temporada, episodio, ms, visto}}, com o tempo do filme, ou do episódio, e
 * quanto dele ela já viu. O que está na TV ainda não parou, e o que mal tinha começado não conta.
 */
export function ondeParou({ parou }, vendo, agora) {
  const lugares = { ...parou };
  if (vendo?.certoEm && !vendo.fim && !vendo.duvida) {
    lugares[vendo.t.id] = !vendo.marcada && (desligou(vendo) || saiu(vendo, agora)) ? lugarEm(vendo, vendo.parte, vendo.visto) : null;
  }
  return Object.fromEntries(Object.entries(lugares).filter(([, lugar]) => lugar?.visto >= UM_MINUTO)
    .map(([id, { temporada, episodio, ms, visto }]) => [id, { temporada, episodio, ms, visto }]));
}

/* Quando não perguntar. */

const chaveDe = (tv, oQue) => `${tv}|${oQue}`;

/** O nome do controle entre os `calados`. */
export const O_CONTROLE = "controle";

/** Enquanto esta TV continuar nisto, um título ou um streaming, ninguém pergunta se é ela. */
export const calar = ({ calados }, tv, oQue, em) => Object.assign(calados, { [chaveDe(tv, oQue)]: em + MESMA_VEZ });

/** Se é para ficar calado sobre o que esta TV mostra. Cada olhada em que ela segue nisto renova o silêncio. */
export function calado(quemVia, { tv, em }, oQue) {
  if (!(quemVia.calados[chaveDe(tv, oQue)] > em)) return false;
  calar(quemVia, tv, oQue, em);
  return true;
}

/** Ela voltou atrás no que disse desta TV, ou só neste `oQue`: do que passar nela, já se pode contar e perguntar. */
export function ouvirDeNovo({ calados }, tv, oQue) {
  const esta = (chave) => (oQue ? chave === chaveDe(tv, oQue) : chave.slice(0, chave.lastIndexOf("|")) === tv);
  for (const chave of Object.keys(calados)) if (esta(chave)) delete calados[chave];
}

/** Ela disse que vai ver: do título e dos streamings dele, em qualquer TV, já se pode perguntar, e o controle volta ao alto. */
export function descalar({ calados, nada }, { t, servicos }) {
  const dele = [t.id, O_CONTROLE, ...servicos.map(({ s }) => s)];
  for (const chave of Object.keys(calados)) if (dele.includes(chave.split("|").at(-1))) delete calados[chave];
  for (const s of dele) delete nada[s];
}

/**
 * Da TV vista pela depuração que já contou se este aplicativo tocava, o silêncio também diz algo: ela está no menu dele, e a olhada fica
 * com o `noMenu`. O vídeo que parou é o mesmo que nada. Uma sozinha assim pode ser só a troca de um vídeo por outro. As outras TVs
 * respondem ao celular por duas conversas, e nelas o silêncio pode ser só a que falhou.
 */
export function ouvirOSilencio({ contam }, olhadas) {
  for (const olhada of olhadas.filter(pelaDepuracao)) {
    const chave = chaveDe(olhada.tv, olhada.app || olhada.nome);
    const antes = contam[chave];
    if (contaOQueToca(olhada) && !olhada.parou) contam[chave] = { em: olhada.em };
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

/** O streaming que esta TV mostra sem dizer o quê, ou null. O nome que uma foto da tela da LG leu (lg.js) não é a TV que o diz. */
export function soOLugar(olhada) {
  const { fotografa, lido } = olhada;
  const s = mostrando(olhada) && ((fotografa && lido) || !oQueToca(olhada)) ? servicoDa(olhada) : null;
  return DE_TUDO.includes(s) ? null : s;
}

/** O registro de que esta TV segue neste streaming desde antes, sem ninguém ter dito o que vê. */
export const seguiuNele = ({ ficou }, { tv, em }, s) => ficou.find((f) => f.tv === tv && f.s === s && !f.fechado && em - f.ate <= MESMA_VEZ);

/** O registro de que ela está neste streaming há tempo bastante para já ter escolhido o que ver, enquanto ainda se pode perguntar se é o que tinha parado nele. */
export function jaEscolheu(quemVia, olhada, s) {
  const nele = seguiuNele(quemVia, olhada, s);
  return nele?.adivinhar && olhada.em - nele.desde >= ESCOLHENDO && olhada.em - nele.ate <= EM_SEGUIDA ? nele : null;
}

/** A TV não está mais nos outros streamings: se voltar a um deles, ela vai escolher de novo o que ver. */
export function saiuDosOutros({ ficou }, { tv, erro }, s) {
  if (!erro) for (const f of ficou) if (f.tv === tv && f.s !== s) delete f.desde;
}

/** O que ela vê nesta TV já se sabe: o streaming que segue aberto depois disso não é ela voltando a ele. */
export function naoAdivinhar({ ficou }, tv) {
  for (const f of ficou) if (f.tv === tv) delete f.adivinhar;
}

/** Guarda desde quando e até quando a TV ficou num streaming, para o app perguntar o que ela viu. */
export function ficouNele(quemVia, { tv, tipo, em, tela }, { s, nome }, adivinhar) {
  if (quemVia.nada[s] >= PALPITES) return;
  let aberto = seguiuNele(quemVia, { tv, em }, s);
  if (aberto) Object.assign(aberto, { ...(tipo && { tipo }), desde: em - aberto.ate <= EM_SEGUIDA ? (aberto.desde ?? em) : em, ate: em });
  else {
    // O número da pergunta é só dela, e o das dúvidas é a hora em que começaram.
    let n = em + 1;
    while (quemVia.ficou.some((f) => f.n === n)) n++;
    aberto = { n, tv, tipo, s, nome, de: em, desde: em, ate: em, ...(adivinhar && { adivinhar }) };
    quemVia.ficou.push(aberto);
  }
  // O que as fotos da tela da LG já disseram que passou (lg.js), e não é para contar, ninguém pergunta.
  const [comecou, acabou] = [Math.max(tela?.comecou ?? 0, aberto.sabeAte ?? aberto.de), Math.min(tela?.acaba ?? 0, em)];
  if (acabou > comecou) Object.assign(aberto, { sabido: (aberto.sabido ?? 0) + acabou - comecou, sabeAte: acabou });
}

/** Quanto tempo a TV ficou neste streaming sem se saber no quê. */
const semSaber = ({ de, ate, sabido = 0 }) => ate - de - sabido;

/** Ela disse o que está vendo no streaming aberto `n`, desde a hora `desde`. O que passou ali antes disso ainda espera a resposta dela. */
export function disseOQueVe(quemVia, n, desde) {
  for (const lugar of quemVia.ficou.filter((f) => f.n === n)) Object.assign(lugar, { ate: Math.min(lugar.ate, desde), adivinhar: undefined, fechado: true });
  quemVia.ficou = quemVia.ficou.filter((f) => f.n !== n || semSaber(f) >= DEU_PARA_VER);
}

/** Ela disse se viu algo da lista neste streaming. Onde quase sempre é um canal ao vivo, ninguém pergunta para sempre. */
export function viuAlgoNele({ nada }, s, viu) {
  if (viu) delete nada[s];
  else if (COM_CANAIS.includes(s)) nada[s] = (nada[s] || 0) + 1;
}

/**
 * O streaming aberto agora numa TV que não diz o que toca, para ela contar ao app o que está vendo: {n, s, nome, de, texto}, ou null.
 * A TV que costuma dizer pode só estar no menu dele, com ela ainda escolhendo.
 */
export function abertoAgora({ ficou }, agora) {
  const abertos = ficou.filter(({ tipo, desde, ate }) => desde && agora - ate <= SEM_NOTICIA_DALI && (soOAplicativo({ tipo }) || ate - desde >= ESCOLHENDO));
  return abertos.length ? emAberto(abertos.reduce((a, b) => (b.ate >= a.ate ? b : a)), agora) : null;
}

/** O mesmo, de um streaming em que se sabe que a TV está `desde` uma hora, e em que ela foi vista pela última vez às `ate`. */
export function emAberto({ n, s, nome, desde, ate }, agora) {
  const onde = noServico(s, nome);
  return { n, s, nome, de: desde, texto: agora - ate <= AGORA_MESMO ? `A TV está ${onde} ${desdeQuando(desde, agora)}.` : `A TV estava ${onde} ${aQueHoras(ate)}.` };
}

/** O tempo dos streamings que ela ainda pode dizer o que viu, para o app: [{n, s, nome, de, ate, texto}]. */
export const ondeFicou = ({ ficou }, agora) => ficou
  .filter((lugar) => semSaber(lugar) >= (agora - lugar.ate > SEM_NOTICIA_DALI ? DEU_PARA_VER : AINDA_NELE))
  .map(({ n, s, nome, de, ate }) => ({ n, s, nome, de, ate, texto: `A TV ficou ${noServico(s, nome)} ${deQuandoAQuando(de, ate, agora)}.` }));
