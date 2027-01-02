/**
 * O timer que desliga a TV (README.md, Decisões do Rafael), da versão 21 do ajudante em diante: daqui a tantos minutos ou quando acabar o
 * que a pessoa vê. Quem manda a TV desligar é o celular, pelo Wi-Fi de casa (Tv.java), e por isso ele fica olhando para ela até a hora.
 *
 * A gaveta `desligar` guarda o de cada TV, {tv: {em, noFim, sumiu, pediu, vezes, falhou, desligada}}: a hora de desligar ou, até acabar o que
 * passa nela, a hora em que a pessoa pediu isso, no `noFim`; desde quando a TV não responde; a última vez em que ele mandou o celular
 * desligá-la, quantas foram e se ela não atendeu; e, depois, a hora em que ela se desligou.
 */

import { anotarODesligar } from "./a_fundo.js";
import { aQueHoras } from "./brasilia.js";
import { DO_CELULAR, UM_MINUTO, nosCreditos } from "./contagem.js";
import { comoNoAviso, naTela } from "./controle.js";
import { lerJson } from "./segredos.js";

/** Em minutos: as esperas que a pessoa escolhe e quanto o "Mais" dá a mais. */
const ESPERAS = [[15, "Em 15 minutos"], [30, "Em 30 minutos"], [45, "Em 45 minutos"], [60, "Em 1 hora"], [90, "Em 1 hora e meia"], [120, "Em 2 horas"]];
const MAIS = 15;
/** Quantas vezes ele pede, e de quanto em quanto tempo: a TV leva uns segundos para se apagar. */
const MAIS_VEZES = 3;
const ENTRE_PEDIDOS = 30_000;
/** A TV que não responde há tanto tempo já foi desligada pela pessoa, ou o celular está longe dela. */
const DESISTE = 10 * UM_MINUTO;
/** O que passou da hora há mais do que isto não vale mais: a TV pode já ser de outra pessoa. E o fim de um filme não demora tanto. */
const ATRASADO = 30 * UM_MINUTO;
const MAIOR_ESPERA = 6 * 60 * UM_MINUTO;
/** Por quanto tempo o cartão da TV ainda conta que foi ele quem a desligou. */
const LEMBRAR = 12 * 60 * UM_MINUTO;
/** Em segundos: com a TV se desligando, ou nos créditos do que tem de acabar, e até lá. */
const DE_PERTO = 10;
const DE_NOVO = 60;

/** As ações dos botões dele, com o nome da TV no fim: programar, `desligar-30-TV` ou `desligar-fim-TV`, dar mais tempo e desistir. */
const DESLIGAR = "desligar";
const DAR_MAIS = "mais";
const MANTER = "manter";
export const DO_TIMER = [DESLIGAR, DAR_MAIS, MANTER];

const correndo = (timer) => Boolean(timer) && !timer.desligada;
/** Se algum corre numa das TVs da `rodada`. */
export const algumCorre = (timers, rodada) => rodada.some(({ tv }) => correndo(timers[tv]));

export const guardarTimers = (gaveta, timers) => gaveta.guardar("desligar", JSON.stringify(timers));

/** Os que ainda valem, pelo nome da TV. */
export async function osTimers(gaveta, agora) {
  const vale = ({ em, noFim, desligada }) => (desligada ? agora - desligada < LEMBRAR : em ? agora - em < ATRASADO : agora - noFim < MAIOR_ESPERA);
  return Object.fromEntries(Object.entries((await lerJson(gaveta, "desligar")) || {}).filter(([, timer]) => vale(timer)));
}

/** O toque num botão dele: a ação `qual`, de DO_TIMER, e o `resto` dela. */
export async function mexerNoTimer(gaveta, qual, resto, agora) {
  const timers = await osTimers(gaveta, agora);
  const [, quando, tv] = (qual === DESLIGAR && String(resto).match(/^(\d{1,3}|fim)-(.+)$/s)) || [];
  if (tv) timers[tv] = quando === "fim" ? { noFim: agora } : { em: agora + quando * UM_MINUTO };
  else if (qual === DAR_MAIS && timers[resto]?.em) timers[resto] = { em: Math.max(agora, timers[resto].em) + MAIS * UM_MINUTO };
  else if (qual === MANTER) delete timers[resto];
  await guardarTimers(gaveta, timers);
}

/** O que a TV respondeu quando o celular a mandou desligar ou, no `erro`, por que não deu. */
export async function disseAoDesligar(banco, gaveta, { tv, disse, erro }, agora = Date.now()) {
  await anotarODesligar(banco, { tv, disse: erro || disse }, agora);
  const timers = await osTimers(gaveta, agora);
  if (!erro || !timers[tv]) return;
  timers[tv].falhou = true;
  await guardarTimers(gaveta, timers);
}

/* A cada olhada. */

/** Se o que a pessoa vê é o último: quando acabar, a TV em que ele está desliga. */
export const ehOUltimo = (timers, vendo) => Boolean(timers[vendo.tv]?.noFim);

/** As TVs da `rodada` que se apagaram depois de ele pedir. A que some da rede também, a não ser que nem o pedido tenha chegado a ela. */
export function apagaram(timers, rodada, agora) {
  const sumiu = ({ tv, erro }) => Boolean(erro) && !DO_CELULAR.includes(erro) && !timers[tv].falhou;
  const destas = rodada.filter((olhada) => timers[olhada.tv]?.pediu && (olhada.ligada === false || sumiu(olhada)));
  for (const { tv } of destas) timers[tv] = { desligada: agora };
  return destas.map(({ tv }) => tv);
}

/** Por que ele desistiu, num aviso. Da TV que só parou de responder, nada: foi a pessoa que a desligou antes da hora. */
function avisoDe(oQue, { tv, apelido, erro }) {
  const aviso = (titulo, texto) => [{ id: `desligar-${tv}`, titulo, texto, botoes: [], abrir: "" }];
  if (oQue === "insistiu") return aviso(`${apelido} não desligou`, "Mandei três vezes, e ela continua ligada. Desligue pelo controle dela.");
  return DO_CELULAR.includes(erro) ? aviso(`${apelido}: timer cancelado`, "O celular ficou fora do Wi-Fi dela, e é por ele que eu a desligo.") : [];
}

/**
 * O que fazer com o `timer` desta TV, que pode mudar: "desligar" agora, largá-lo, porque ela "sumiu", já "passou" ou ele "insistiu" demais, ou
 * nada. O `vendo` é se o que se acompanha está nela, e o `acabou`, se ele chegou ao fim agora.
 */
function aHoraDele(timer, { erro, ligada }, { vendo, acabou }, agora) {
  if (erro && timer.desligada) return null;
  if (erro) {
    timer.sumiu ??= agora;
    return agora - timer.sumiu >= DESISTE ? "sumiu" : null;
  }
  delete timer.sumiu;
  if (acabou) timer.em = agora;
  // Ela foi ver o que ele não acompanha, e não há mais nenhum fim para esperar.
  if (!timer.desligada && !timer.em && !vendo) return "passou";
  // Antes da hora, foi a pessoa quem a desligou. Depois de desligada, ela voltou a ser usada.
  if ((ligada === false) !== Boolean(timer.desligada)) return "passou";
  if (!(timer.em <= agora) || agora - timer.pediu < ENTRE_PEDIDOS) return null;
  return timer.vezes >= MAIS_VEZES ? "insistiu" : "desligar";
}

/**
 * Passa os `timers` por uma `rodada`, e os muda: o `vendo` é o que se acompanha depois dela, e o `acabou`, a TV em que o último chegou ao
 * fim. Devolve {desligarTv, avisos}, a que o celular tem de desligar agora, {tv}, pelo lugar dela na rodada, ou null, e o que há para dizer.
 */
export function passarTimers(timers, { rodada, vendo, acabou }, agora) {
  let desligarTv = null;
  const avisos = [];
  for (const [lugar, olhada] of rodada.entries()) {
    const { tv } = olhada;
    const timer = timers[tv];
    const oQue = timer && aHoraDele(timer, olhada, { vendo: vendo?.tv === tv, acabou: acabou === tv }, agora);
    if (oQue === "desligar") {
      // Uma de cada vez: a outra vai na olhada seguinte.
      if (desligarTv) continue;
      Object.assign(timer, { pediu: agora, vezes: (timer.vezes || 0) + 1, falhou: false });
      desligarTv = { tv: lugar };
    } else if (oQue) {
      delete timers[tv];
      avisos.push(...avisoDe(oQue, olhada));
    }
  }
  return { desligarTv, avisos };
}

/* Dizer como vai. */

/** O que tem de acabar, numa frase. */
const esteQue = (vendo) => (vendo?.partes[vendo.parte]?.episodio ? "este episódio" : "o filme");

/** Quando a TV desliga, em uma frase, ou vazio. */
export function quandoDesliga(timer, vendo) {
  if (!correndo(timer)) return "";
  return timer.pediu ? "Desligando…" : timer.em ? `Desliga ${aQueHoras(timer.em)}.` : `Desliga quando acabar ${esteQue(vendo)}.`;
}

/** O que a pessoa pode mudar no que está correndo, [rótulo, ação]. Do que já foi pedido à TV, nada. */
const mudar = (tv, { em, pediu }) => (pediu ? [] : [...(em ? [[`Mais ${MAIS} min`, `${DAR_MAIS}-${tv}`]] : []), ["Não desligar", `${MANTER}-${tv}`]]);

/**
 * A primeira opção, quando se sabe o que passa: o fim dele. A TV que só tem o relógio não conta quando acaba, nem se está em pausa: dela, vai
 * a hora em que ele deve acabar.
 */
function noFimDele({ tv, em }, vendo) {
  const daVez = vendo?.partes[vendo.parte];
  if (!daVez || vendo.marcada || vendo.duvida || !naTela(vendo)) return [];
  if (!vendo.peloRelogio && (vendo.posicao || vendo.achada?.conta)) return [[`Quando acabar ${esteQue(vendo)}`, `${DESLIGAR}-fim-${tv}`]];
  const falta = Math.ceil((daVez.ms - vendo.visto) / UM_MINUTO) + 1;
  return falta > 1 ? [[`Quando ${esteQue(vendo).replace("este", "o")} deve acabar, ${aQueHoras(em + falta * UM_MINUTO)}`, `${DESLIGAR}-${falta}-${tv}`]] : [];
}

const PELO_CELULAR = "Quem desliga a TV é este celular: até lá, deixe-o ligado e no Wi-Fi dela.";
/** O Fire TV é um aparelho encaixado na TV, e quem apaga a própria TV, junto com ele, é o HDMI-CEC. Entre asteriscos, os nomes dos menus. */
const COMO_APAGAR_JUNTO = {
  titulo: "Para a TV apagar junto",
  texto: [
    "O Fire TV é um aparelho encaixado na TV. Um só desliga o outro com o HDMI-CEC ligado nos dois, e isso se faz uma vez só:",
    "1. No Fire TV, abra *Configurações* e entre em *Tela e som*.",
    "2. Ligue o *Controle de dispositivo HDMI-CEC*.",
    "3. Nos ajustes da TV, ligue o HDMI-CEC também. Na Samsung, ele se chama *Anynet+*; na LG, *SimpLink*; na Sony, *Bravia Sync*.",
  ].join("\n\n"),
  opcoes: [],
};

/**
 * Ele no cartão de uma TV ligada, na tela do ajudante: {destaque, botoes}. Parado, o botão que abre uma página, {rotulo, escolher: {titulo,
 * texto, opcoes}}, com as `opcoes` no formato dos botões do cartão; correndo, quando ela desliga e o que dá para mudar. O `vendo` é o que se
 * acompanha nela.
 */
export function timerNoCartao({ tv, em, tipo, semCec, timer }, vendo) {
  const botoes = (quais) => quais.map((qual) => comoNoAviso(qual));
  if (correndo(timer)) return { destaque: quandoDesliga(timer, vendo), botoes: botoes(mudar(tv, timer)) };
  const opcoes = botoes([...noFimDele({ tv, em }, vendo), ...ESPERAS.map(([minutos, rotulo]) => [rotulo, `${DESLIGAR}-${minutos}-${tv}`]), ["Agora", `${DESLIGAR}-0-${tv}`]]);
  const dizeres = [PELO_CELULAR];
  if (tipo === "fire") {
    dizeres.push(semCec ? "O Fire TV desliga, mas a TV fica acesa: o HDMI-CEC dele está desligado." : "O Fire TV desliga, e a TV apaga junto se o HDMI-CEC estiver ligado nos dois.");
    opcoes.push({ rotulo: "Como ligar o HDMI-CEC", escolher: COMO_APAGAR_JUNTO });
  }
  return { botoes: [{ rotulo: "Timer para desligar a TV", escolher: { titulo: "Quando desligar a TV?", texto: dizeres.join("\n\n"), opcoes } }] };
}

/** Se foi ele que desligou esta TV. Com o celular longe dela, tanto faz. */
export const foiOTimer = ({ timer, erro }) => Boolean(timer?.desligada) && !DO_CELULAR.includes(erro);

/** O que o cartão da TV desligada por ele diz, {texto, botoes}. O Fire TV não sabe se a TV apagou junto. */
export function comoDesligou(olhada) {
  if (!foiOTimer(olhada)) return { texto: "", botoes: [] };
  const { tipo, timer } = olhada;
  return { texto: `Desliguei ${aQueHoras(timer.desligada)}, como você pediu.`, botoes: tipo === "fire" ? [{ rotulo: "A TV continuou acesa?", escolher: COMO_APAGAR_JUNTO }] : [] };
}

/** O aviso que fica no celular enquanto ele corre: é por aqui que a pessoa o muda sem abrir nada. */
function oFixo({ tv, apelido, timer }, vendo) {
  const frase = quandoDesliga(timer, vendo);
  return { titulo: `${apelido}: ${frase[0].toLowerCase()}${frase.slice(1, -1)}`, texto: PELO_CELULAR, botoes: mudar(tv, timer), abrir: "" };
}

/** Em quantos segundos olhar de novo por causa dele. O que ainda não tem a hora espera o fim do que se acompanha, o `vendo`. */
function esperaDele({ em, sumiu, pediu }, vendo, agora) {
  if (sumiu) return DE_NOVO;
  if (pediu) return DE_PERTO;
  if (em) return Math.min(DE_NOVO, Math.max(1, Math.ceil((em - agora) / 1000)));
  return nosCreditos(vendo) ? DE_PERTO : DE_NOVO;
}

/**
 * A `resposta` ao ajudante com os timers que correm nas TVs da `rodada`, cada uma já com o `timer` dela: o celular fica acordado até a hora,
 * também com a tela apagada, e desliga a do `desligarTv`. O aviso comum é o dele ou, se já houver outro, diz a hora também. O `quieto` é se
 * algum corria até aqui: a pessoa pode ter dormido, e nada do que há para dizer toca.
 */
export function comOsTimers(resposta, { rodada, vendo, quieto, desligarTv, avisos: dele }, agora) {
  const avisos = [...resposta.avisos, ...dele].map((aviso) => (quieto ? { ...aviso, mudo: true } : aviso));
  const destas = rodada.filter(({ timer }) => correndo(timer));
  if (!destas.length) return { ...resposta, avisos };
  const [esta] = destas;
  const { apagada, fixo, ...resto } = resposta;
  return {
    ...resto,
    avisos,
    fixo: fixo === null ? oFixo(esta, vendo) : fixo && { ...fixo, texto: `${fixo.texto} ${quandoDesliga(esta.timer, vendo)}` },
    espera: Math.min(resposta.espera ?? Infinity, ...destas.map(({ timer }) => esperaDele(timer, vendo, agora))),
    ...(desligarTv && { desligarTv }),
  };
}
