/**
 * A LG. Ela só conta em que aplicativo está, e nenhum aplicativo dela abre um endereço como os da Google TV e da Fire TV: cada um o recebe
 * num campo, escrito como o streaming quis, e quase nenhum diz como. O ajudante, da versão 11 em diante, faz nela os pedidos que saem
 * daqui (Lg.java) e fotografa a tela sem ninguém pedir (foto.js). É a foto que diz aonde a TV chegou: com ela se descobre o jeito que
 * serve a cada aplicativo, e o tempo só conta quando o vídeo começa.
 *
 * São duas gavetas. A `lg` guarda o que já se sabe de cada aplicativo, {código: {video, pagina}}, um {certo, errados} para o endereço
 * que abre tocando e outro para o da página: o jeito que serviu e os que não serviram. A `na-tela` guarda a última foto de cada TV,
 * {tv: {em, app, oQue, lido}}: em que parte do streaming ela estava, "abrindo", "perfil", "catalogo", "pagina" ou "video", se não
 * deixou fotografar, "negada", e, quando dava para ler, o título, o episódio e o ponto, como numa olhada (tv.js).
 */

import { UM_MINUTO } from "./contagem.js";
import { lerJson } from "./segredos.js";
import { aplicativoDe, servicoDa } from "./tv.js";

/** Os jeitos de escrever o endereço para um aplicativo, na ordem em que se tentam. */
const JEITOS = {
  inteiro: ({ href }) => href,
  caminho: ({ pathname, search }) => pathname.slice(1) + search,
  codigo: ({ pathname }) => pathname.split("/").findLast(Boolean),
};
/** Os nomes que o campo dele costuma ter. Cada aplicativo só olha o seu. */
const CAMPOS = ["contentTarget", "contentId", "deeplink", "url"];
/** Em segundos: quanto o aplicativo leva para se fechar e, depois de aberto, para sair da tela de entrada. */
const FECHANDO = 2;
const ABRINDO = 8;

/** Onde o vídeo ainda não está. */
const ANTES_DO_VIDEO = ["abrindo", "perfil", "catalogo", "pagina"];
/** A tela preta pode ser só a passagem de uma à outra, e o catálogo, um instante a caminho do vídeo: vale o que duas fotos mostram. */
const COM_CERTEZA = 2;
const ENTRE_FOTOS = 6000;
/** Até quando a foto ainda diz como a TV está e, com o nome e o tempo do vídeo nela, em que ponto ele vai. */
const AINDA_VALE = 2.5 * UM_MINUTO;
const O_PONTO_VALE = UM_MINUTO / 2;
/** Quanto esperar pela primeira foto, com a TV no streaming. Sem ela, o tempo conta como nas que não se deixam fotografar. */
const PRIMEIRA_FOTO = 45_000;
/** A TV que não deixou fotografar não é incomodada de novo por este tempo. */
const NAO_DEIXA = 7 * 24 * 60 * UM_MINUTO;
const TELAS_GUARDADAS = 10;

/* A foto da tela. */

/** Guarda o que a foto mostrou. Devolve se vale o ajudante olhar a TV de novo já, porque a tela mudou ou porque o vídeo começou. */
export async function guardarATela(gaveta, { tv, app, em }, { oQue, lido = null }) {
  const { [tv]: antes, ...outras } = (await lerJson(gaveta, "na-tela")) || {};
  const telas = [...Object.entries(outras), [tv, { em, app, oQue, lido }]].slice(-TELAS_GUARDADAS);
  await gaveta.guardar("na-tela", JSON.stringify(Object.fromEntries(telas)));
  return oQue === "video" || antes?.oQue !== oQue || antes.app !== app;
}

/**
 * Completa as olhadas nas LGs com a última foto da tela delas: a `tela`, o `noMenu`, se o vídeo ainda não está nela, e o que estava
 * escrito. Da que não se deixa fotografar, sai o `fotografa`.
 */
export async function comATela(gaveta, rodada) {
  const lgs = rodada.filter(({ fotografa, erro }) => fotografa && !erro);
  const telas = lgs.length ? (await lerJson(gaveta, "na-tela")) || {} : {};
  for (const olhada of lgs) {
    const tela = telas[olhada.tv];
    const faz = olhada.em - tela?.em;
    if (tela?.oQue === "negada") olhada.fotografa = faz > NAO_DEIXA;
    else if (tela?.app === olhada.app && faz < AINDA_VALE) {
      Object.assign(olhada, { tela, noMenu: ANTES_DO_VIDEO.includes(tela.oQue) });
      const { posicao, ...escrito } = tela.lido || {};
      if (tela.lido && faz < O_PONTO_VALE) Object.assign(olhada, escrito, { posicao: posicao === null ? null : posicao + faz, lido: true });
    }
  }
}

/** Se a foto mostra o vídeo, e não só uma tela preta de passagem. */
const noVideo = ({ oQue, seguidas, lido }) => oQue === "video" && (Boolean(lido) || seguidas >= COM_CERTEZA);

/**
 * O que a tela da LG mostrou desde que ela entrou no streaming do que a pessoa foi ver: fica no `vendo`, em `tela`, {desde, em, oQue, lido,
 * seguidas}, com a conta das fotos iguais. Enquanto o vídeo não aparece nela, a olhada fica com o `noMenu`, e o tempo não conta.
 */
export function seguirATela(vendo, olhada) {
  const { fotografa, tela, em } = olhada;
  const nele = !olhada.erro && [vendo.entregue, ...vendo.servicos].some((onde) => onde && onde.s === servicoDa(olhada));
  if (!fotografa || !nele || vendo.certoEm || vendo.mistura) return void delete vendo.tela;
  const antes = vendo.tela || { desde: em, em: vendo.antes?.em ?? vendo.em, oQue: "", seguidas: 0 };
  vendo.tela = tela?.em > antes.em ? { ...antes, ...tela, seguidas: tela.oQue === antes.oQue ? antes.seguidas + 1 : 1 } : antes;
  const { oQue, desde } = vendo.tela;
  olhada.noMenu = oQue ? !noVideo(vendo.tela) && em - vendo.tela.em < AINDA_VALE : em - desde < PRIMEIRA_FOTO;
}

/**
 * Daqui a quantos segundos fotografar a tela da LG, ou null, se não é preciso: até o vídeo começar, a cada olhada. O `abriu` é que ela
 * acabou de receber o que abrir.
 */
export function quandoFotografar(vendo, { fotografa, em }, abriu) {
  if (!fotografa || vendo.certoEm || !(abriu || vendo.tela)) return null;
  return abriu ? ABRINDO : Math.max(0, Math.ceil((ENTRE_FOTOS - (em - vendo.tela.em)) / 1000));
}

/* Abrir nela. */

const queEndereco = ({ pagina }) => (pagina ? "pagina" : "video");
/** O jeito que serviu ao aplicativo ou, sem ele, o primeiro que ainda não falhou. Null é que todos falharam. */
function oJeito(memoria, { app, ...entregue }) {
  const { certo, errados = [] } = memoria[app]?.[queEndereco(entregue)] || {};
  return certo || Object.keys(JEITOS).find((jeito) => !errados.includes(jeito)) || null;
}

/**
 * O que o ajudante pede à LG para abrir o que o `vendo` acabou de lhe entregar: {pedidos, volta}, com o que volta junto da resposta dela.
 * Sem um jeito de mandar o endereço, abre só o aplicativo, e o `so` diz isso.
 *
 * O aplicativo é fechado antes: aberto noutro vídeo, ele pode não ligar para o endereço, e o de antes passaria pelo novo. Na segunda
 * tentativa, não, que a pessoa já pode ter escolhido o perfil dela. Na primeira vez de cada um, vai junto a pergunta de como ele é.
 */
export async function pedidosPara(gaveta, { entregue }, { aplicativos }) {
  const memoria = (await lerJson(gaveta, "lg")) || {};
  const app = aplicativoDe(aplicativos, entregue.s);
  const jeito = entregue.link ? oJeito(memoria, { ...entregue, app }) : null;
  Object.assign(entregue, { app, jeito, so: !jeito, sabido: false });
  const valor = jeito && JEITOS[jeito](new URL(entregue.link));
  const pedidos = [
    jeito && !entregue.vez && { uri: "system.launcher/close", payload: { id: app }, espera: FECHANDO },
    { uri: "system.launcher/launch", payload: { id: app, ...(jeito && { contentId: valor, params: Object.fromEntries(CAMPOS.map((campo) => [campo, valor])) }) } },
    !memoria[app] && { uri: "com.webos.applicationManager/listApps", so: app },
    !memoria[app] && { uri: "com.webos.service.update/getCurrentSWInformation" },
  ];
  return { pedidos: pedidos.filter(Boolean), volta: { tipo: "lg", app, jeito } };
}

/** Se ela não abriu o aplicativo, pelo que respondeu a cada pedido, numa linha para cada um. Sem a resposta, nem recebeu. */
export function naoAbriuNela(disse) {
  try {
    const { type, payload } = JSON.parse(disse.match(/^system\.launcher\/launch: (.*)$/m)[1]);
    return type === "error" || payload?.returnValue === false;
  } catch {
    return true;
  }
}

/**
 * A foto mostrou aonde a LG chegou com o endereço: guarda se o jeito serviu. Se não serviu e ainda há outro, ele volta a esperar por ela;
 * o que já tinha servido antes pode ter falhado só desta vez, e fica para a próxima.
 */
export async function aprenderAAbrir(gaveta, vendo) {
  const { entregue, tela } = vendo;
  if (!entregue?.jeito || entregue.sabido || !tela) return;
  const serviu = tela.oQue === "pagina" || noVideo(tela);
  if (!serviu && !(tela.oQue === "catalogo" && tela.seguidas >= COM_CERTEZA)) return;
  const { app, jeito, s, link, pagina, vez = 0 } = entregue;
  const memoria = (await lerJson(gaveta, "lg")) || {};
  const { certo, errados = [] } = memoria[app]?.[queEndereco(entregue)] || {};
  const aprendido = serviu ? { certo: jeito, errados } : { errados: certo ? errados : [...errados, jeito] };
  memoria[app] = { ...memoria[app], [queEndereco(entregue)]: aprendido };
  await gaveta.guardar("lg", JSON.stringify(memoria));
  entregue.sabido = true;
  if (serviu) return;
  if (!certo && oJeito(memoria, entregue)) vendo.abrir = { s, link, ...(pagina && { pagina }), vez: vez + 1 };
  else vendo.naoAbriu = true;
}
