/**
 * A LG. Ela só conta em que aplicativo está, e nenhum aplicativo dela abre um endereço como os da Google TV e da Fire TV: cada um o recebe
 * num campo, escrito como o streaming quis, e quase nenhum diz como. O ajudante, da versão 11 em diante, faz nela os pedidos que saem
 * daqui (Lg.java) e fotografa a tela sem ninguém pedir (foto.js). É a foto que diz aonde a TV chegou: com ela se descobre o jeito que
 * serve a cada aplicativo, e o tempo só conta quando o vídeo começa. Sem ninguém ter dito o que vê, é ela que o conta, quando o nome
 * aparece na tela; depois disso, diz se o vídeo está em pausa e se a pessoa saiu dele.
 *
 * São duas gavetas. A `lg` guarda o que já se sabe de cada aplicativo, pelo código dele:
 * - `video`, `pagina`: do endereço que abre tocando e do da página, o jeito `certo`, que serviu, e os `errados`, que não serviram;
 * - `modelo`: os campos em que ele recebe o endereço, como a TV contou, ou vazio, se ela não os diz;
 * - `obedece`, `reabre`: se, já aberto, ele foi aonde o endereço mandava, e se o pedido o faz começar do zero;
 * - `perfil`: se ele pergunta quem está assistindo.
 *
 * A `na-tela` guarda como está a tela de cada TV, pelas fotos:
 * - `em`, `app`, `oQue`: a hora da última, o aplicativo e em que parte dele a TV estava, "abrindo", "perfil", "catalogo", "pagina" ou
 *   "video", se não deixa fotografar, "negada", ou vazio, se não deu para ler;
 * - `negou`: desde quando ela só responde que não dá a foto;
 * - `lido`: o título, o episódio e o ponto do que passa, como numa olhada (tv.js), quando dava para saber;
 * - `fora`, `iguais`, `mudou`: se ela está fora do vídeo, quantas fotos seguidas dizem o mesmo disso, e desde quando, com o `doMeio` se
 *   a primeira de todas já mostrou o vídeo;
 * - `parado`, `outro`, `comecou`, `acaba`: se o vídeo está em pausa, se os controles dele dizem um nome que não é de nada da lista e,
 *   com qualquer nome, a que horas ele começou e acaba;
 * - `dela`: o título da lista da última página que se viu, com a hora em `em`;
 * - `dia`, `fotos`: quantas ela já deu neste dia.
 */

import { TEMPO_COMUM, episodiosDe, mesmoEpisodio } from "../publico/js/episodios.js";
import { MESMA_VEZ, UM_MINUTO, nosCreditos } from "./contagem.js";
import { seguiuNele, soOLugar } from "./quem_via.js";
import { lerJson } from "./segredos.js";
import { aplicativoDe, ehEste, episodioDa, servicoDa } from "./tv.js";

/** Os jeitos de escrever o endereço para um aplicativo, na ordem em que se tentam. O que não vale para este endereço dá vazio. */
const JEITOS = {
  inteiro: ({ href }) => href,
  codigo: ({ pathname, searchParams }) => searchParams.get("gti") || pathname.match(UM_CODIGO)?.[0] || pathname.split("/").findLast(Boolean),
  antigo: ({ href }) => (href.startsWith(DA_HBO) ? href.replace(DA_HBO, "https://play.max.com/") : ""),
  caminho: ({ pathname, search }) => pathname.slice(1) + search,
  barra: ({ pathname, search }) => pathname + search,
};
const DA_HBO = "https://play.hbomax.com/";
/** O do vídeo vem antes do da versão dele, quando o endereço tem os dois. */
const UM_CODIGO = /[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}/i;
/** O jeito com que se começa num aplicativo, quando não é o primeiro: com o endereço do vídeo inteiro, a HBO Max parou na inicial. */
const COMECA_POR = { "com.wbd.stream": { video: "codigo" } };
/** De quantos jeitos se tenta o endereço que abre tocando antes de tentar a página do título, de onde só falta a pessoa dar o play. */
const ANTES_DA_PAGINA = 2;
/**
 * Em que campos o endereço vai enquanto a TV não disse quais são os deste aplicativo: os nomes que eles costumam ter. Cada um só olha
 * o seu, e o `handledBy` diz que é ele, e não a TV, quem cuida do endereço que chega com ele já aberto.
 */
const VAGO = "$CONTENTID";
const MODELO = JSON.stringify({ handledBy: "app", contentTarget: VAGO, contentId: VAGO, deeplink: VAGO, url: VAGO });
/**
 * Em segundos: quanto o aplicativo leva para se fechar, para sair da tela de entrada e, já aberto, para ir aonde se pediu. Este é com
 * folga: a TV antiga demora, e a página inicial vista cedo demais faria largar o jeito certo.
 */
const FECHANDO = 2;
const ABRINDO = 8;
const JA_ABERTO = 10;

/** Onde o vídeo não está. */
const FORA_DO_VIDEO = ["abrindo", "perfil", "catalogo", "pagina"];
/** A tela preta pode ser só a passagem de uma à outra, e o catálogo, um instante a caminho do vídeo: vale o que duas fotos mostram. */
const COM_CERTEZA = 2;
const ENTRE_FOTOS = 6000;
/** Com a TV na escolha do perfil, elas vão mais juntas: é logo depois dela que se vê se o endereço se perdeu. */
const NO_PERFIL = 3000;
/** O que cada foto igual à de antes aumenta nesse tempo: a pessoa pode ter saído dali sem cancelar, e a cota do dia é uma só. */
const A_CADA_IGUAL = 300;
/** Até quando a foto ainda diz como a TV está e, com o nome e o tempo do vídeo nela, em que ponto ele vai. */
const AINDA_VALE = 2.5 * UM_MINUTO;
const O_PONTO_VALE = UM_MINUTO / 2;
/** Quanto a pessoa leva, no máximo, da página de um título ao vídeo dele. */
const DA_PAGINA_AO_VIDEO = UM_MINUTO;
/** Quanto ainda dura o vídeo de que só se sabe o nome. */
const UM_EPISODIO = TEMPO_COMUM.serie * UM_MINUTO;
/** Quanto esperar pela primeira foto, com a TV no streaming. Sem ela, o tempo conta como nas que não se deixam fotografar. */
const PRIMEIRA_FOTO = 45_000;
/** Quanto a TV que não deixa fotografar fica sem ser incomodada. A que acabou de ligar pode só não estar pronta: vale o não repetido. */
const NAO_DEIXA = 7 * 24 * 60 * UM_MINUTO;
const REPETIU = 3 * UM_MINUTO;
const TELAS_GUARDADAS = 10;

/**
 * De quanto em quanto tempo ela é fotografada. O nome do que passa só aparece no começo do vídeo, na pausa e entre um episódio e o outro:
 * enquanto não se sabe o que é, e logo que a tela muda, as fotos vão em seguida. Depois, basta uma por minuto.
 */
const EM_SEGUIDA = 10_000;
const DE_VEZ_EM_QUANDO = 30_000;
const ACABOU_DE_COMECAR = 3 * UM_MINUTO;
const MUITO_PROCUROU = 30 * UM_MINUTO;
/** Depois de tanto tempo sem saber o que é, o celular pode dormir: basta ver, de longe em longe, se mudou. */
const DESISTIU = 2 * 60 * UM_MINUTO;
const DE_LONGE_EM_LONGE = 15 * UM_MINUTO;
/** A cota grátis da IA dá para umas 2.000 por dia, e as sinopses também saem dela. */
const FOTOS_POR_DIA = 1400;
const UM_DIA = 24 * 60 * UM_MINUTO;

/* A foto da tela. */

/** A tela que não se sabe de quem é pode ser a lista de episódios, mais abaixo na mesma página: dali, a pessoa põe o que quiser. */
const aindaNaPagina = (antes, dela) => (dela === undefined && antes.dela ? { ...antes.dela, temporada: null, episodio: null } : null);

/** O que a foto diz do que passa, e do que está na tela, a partir do que já se sabia, em `antes`. */
function comoFicou(antes, { oQue, lido = null, dela, outro = false, passou = 0, falta = 0 }, em) {
  const fora = FORA_DO_VIDEO.includes(oQue);
  if (oQue !== "video" && !fora) {
    const negou = oQue ? (antes.negou ?? em) : antes.negou;
    return { mudou: em, comecou: 0, acaba: 0, ...antes, negou, oQue: em - negou >= REPETIU ? oQue : "", lido: null };
  }
  const segue = antes.fora === fora;
  const tela = { oQue, fora, iguais: segue ? antes.iguais + 1 : 1, mudou: segue ? antes.mudou : em, doMeio: segue ? antes.doMeio : antes.fora === undefined };
  if (fora) return { ...tela, lido: null, outro: false, comecou: 0, acaba: 0, parado: false, dela: dela ? { ...dela, em } : aindaNaPagina(antes, dela) };
  const comNome = Boolean(lido) || outro;
  // Depois da página de um título, o vídeo é dele, mesmo que os controles não digam nada.
  const veioDela = !comNome && tela.iguais >= COM_CERTEZA && em - antes.dela?.em < DA_PAGINA_AO_VIDEO;
  const { titulo, temporada, episodio } = antes.dela || {};
  const passa = veioDela ? { titulo, temporada, episodio, posicao: null, duracao: null } : lido;
  const { outro: seguia, comecou, acaba } = segue ? antes : { outro: false, comecou: 0, acaba: 0 };
  return {
    ...tela, lido: passa, dela: comNome ? null : (antes.dela ?? null), parado: Boolean(lido) && lido.posicao !== null && lido.posicao === antes.lido?.posicao,
    ...(comNome || veioDela ? { outro, comecou: em - passou, acaba: em + (falta || UM_EPISODIO) } : { outro: seguia, comecou, acaba }),
  };
}

/** Guarda o que a foto mostrou (foto.js). Devolve se vale o ajudante olhar a TV já, porque ela diz algo que a de antes não dizia. */
export async function guardarATela(gaveta, { tv, app, em }, foto) {
  const { [tv]: ultima, ...outras } = (await lerJson(gaveta, "na-tela")) || {};
  const antes = ultima?.app === app && em - ultima.em < MESMA_VEZ ? ultima : {};
  const dia = Math.floor(em / UM_DIA);
  const tela = { ...comoFicou(antes, foto, em), em, app, dia, fotos: ultima?.dia === dia ? ultima.fotos + 1 : 1 };
  await gaveta.guardar("na-tela", JSON.stringify(Object.fromEntries([...Object.entries(outras), [tv, tela]].slice(-TELAS_GUARDADAS))));
  const chegouAoVideo = tela.oQue === "video" && tela.iguais <= COM_CERTEZA;
  return chegouAoVideo || antes.oQue !== tela.oQue || Boolean(antes.parado) !== Boolean(tela.parado) || Boolean(tela.lido && !tela.parado);
}

/** Uma TV deu a foto no toque da pessoa: se antes ela só dizia que não, já dá para pedir outras. */
export async function deixouFotografar(gaveta, { tv }) {
  const telas = (await lerJson(gaveta, "na-tela")) || {};
  if (!telas[tv]?.negou) return;
  Object.assign(telas[tv], { oQue: "", negou: undefined });
  await gaveta.guardar("na-tela", JSON.stringify(telas));
}

/**
 * Completa as olhadas nas LGs com a `tela` de cada uma, pelas fotos, e o que estava escrito nela. Da que não se deixa fotografar, sai o
 * `fotografa`; o `chega` é que a cota do dia acabou.
 */
export async function comATela(gaveta, rodada) {
  const lgs = rodada.filter(({ fotografa, erro }) => fotografa && !erro);
  const telas = lgs.length ? (await lerJson(gaveta, "na-tela")) || {} : {};
  for (const olhada of lgs) {
    const { em, app, tv } = olhada;
    const tela = telas[tv];
    olhada.chega = Object.values(telas).reduce((soma, { dia, fotos }) => soma + (dia === Math.floor(em / UM_DIA) ? fotos : 0), 0) >= FOTOS_POR_DIA;
    if (tela?.oQue === "negada") olhada.fotografa = em - tela.em > NAO_DEIXA;
    else if (tela?.app === app && em - tela.em < MESMA_VEZ) {
      const faz = em - tela.em;
      const { posicao, ...escrito } = tela.lido || {};
      if (tela.lido && faz < O_PONTO_VALE) Object.assign(olhada, escrito, { posicao: posicao === null ? null : posicao + faz, lido: true });
      olhada.tela = tela;
    }
  }
}

/** A partir de que hora a foto diz aonde a TV foi com o que recebeu, ou 0, se ela não recebeu nada. */
const jaChegou = ({ entregue, antes }) => (entregue ? antes.em + (entregue.novo ? ABRINDO : JA_ABERTO) * 1000 : 0);

/** Se a foto mostra o vídeo, e não só uma tela preta de passagem. */
const noVideo = ({ oQue, seguidas, lido }) => oQue === "video" && (Boolean(lido) || seguidas >= COM_CERTEZA);

/**
 * O que a tela da LG mostrou desde que ela entrou no streaming do que a pessoa foi ver: fica no `vendo`, em `tela`, {desde, em, oQue, lido,
 * seguidas}, com a conta das fotos iguais. A que já estava pedida quando ela recebeu o endereço pode vir cedo demais, e não diz nada dele.
 * Enquanto o vídeo não aparece nela, a olhada fica com o `noMenu`, e o tempo não conta.
 */
export function seguirATela(vendo, olhada) {
  const { fotografa, tela, em } = olhada;
  const nele = !olhada.erro && [vendo.entregue, ...vendo.servicos].some((onde) => onde && onde.s === servicoDa(olhada));
  if (!fotografa || !nele || vendo.mistura) return void delete vendo.tela;
  if (vendo.certoEm || vendo.achado) {
    delete vendo.tela;
    return oQueATelaDesmente(vendo, olhada);
  }
  const antes = vendo.tela || { desde: em, em: vendo.antes?.em ?? vendo.em, oQue: "", seguidas: 0 };
  vendo.tela = tela?.em > antes.em && tela.em >= jaChegou(vendo) ? { ...antes, em: tela.em, oQue: tela.oQue, lido: tela.lido, seguidas: tela.oQue === antes.oQue ? antes.seguidas + 1 : 1 } : antes;
  const { oQue, desde } = vendo.tela;
  olhada.noMenu = oQue ? !noVideo(vendo.tela) && em - vendo.tela.em < AINDA_VALE : em - desde < PRIMEIRA_FOTO;
}

/**
 * Com a conta andando, a tela diz quando ela deve parar: o vídeo está em pausa, a pessoa voltou ao catálogo ou pôs um que não é da lista.
 * Este, só no aplicativo que já mostrou o nome do que ela via: há os que não o escrevem junto dos controles.
 */
function oQueATelaDesmente(vendo, olhada) {
  const { tela, em, app, lido, posicao } = olhada;
  if (lido && posicao !== null && ehEste(vendo.t, olhada)) vendo.escreve = app;
  if (!tela || em - tela.em > AINDA_VALE) return;
  if (tela.fora && tela.iguais >= COM_CERTEZA) olhada.noMenu = true;
  if (tela.parado) olhada.tocando = false;
  if (tela.outro && tela.acaba > em && vendo.escreve === app) olhada.outro = true;
}

/**
 * O episódio que a LG acabou de mostrar antes deste que se achou nela, ou null. O celular pode ter acordado com ele no meio, e o nome só
 * aparece no começo: quando o seguinte emenda, já se sabe qual era. Do que ele viu começar, precisa ter passado ao menos a metade.
 */
export function oDeAntes({ t, partes: [este] }, olhada) {
  const { tela, em, posicao, duracao } = olhada;
  if (!tela || !posicao || posicao > ACABOU_DE_COMECAR || !episodioDa(olhada, t)) return null;
  const todos = episodiosDe(t);
  const passou = em - posicao - tela.mudou;
  return passou >= (tela.doMeio ? ACABOU_DE_COMECAR : duracao / 2) ? (todos[todos.findIndex((e) => mesmoEpisodio(e, este)) - 1] ?? null) : null;
}

/** De quanto em quanto tempo fotografar esta LG, em ms, sem se saber o que passa nela. O `desde` é quando ela entrou no streaming. */
function ateAchar({ tela, em }, desde = 0) {
  if (!tela) return EM_SEGUIDA;
  const { oQue, acaba, mudou } = tela;
  // Já se sabe o que é, e não é para contar: basta ver se ela sai dele. Quando ele acaba, começa outro.
  if (acaba > em) return UM_MINUTO;
  const faz = em - Math.max(mudou, acaba, desde);
  if (faz >= DESISTIU) return DE_LONGE_EM_LONGE;
  return oQue && faz < MUITO_PROCUROU ? EM_SEGUIDA : DE_VEZ_EM_QUANDO;
}

/** O mesmo, com a conta do `vendo` andando nela. */
function depoisDeAchar({ tela, em }, vendo) {
  const { oQue, fora, parado, lido, mudou } = tela || {};
  if (!oQue || parado) return DE_VEZ_EM_QUANDO;
  // O ponto que se acabou de ler pode ser o de uma pausa: a foto seguinte diz.
  const deOlho = fora || (lido && lido.posicao !== null) || em - mudou < ACABOU_DE_COMECAR || vendo.visto < ACABOU_DE_COMECAR || nosCreditos(vendo);
  return deOlho ? EM_SEGUIDA : UM_MINUTO;
}

/** Daqui a quantos segundos vai a próxima foto, que é uma a `cada` tantos ms: a primeira, já. */
const faltam = (tela, em, cada) => (tela ? Math.max(0, Math.ceil((cada - (em - tela.em)) / 1000)) : 0);

/**
 * Quando fotografar a tela da LG em que está o que a pessoa vê, {daqui, cada}, em segundos: daqui a quanto e, dali em diante, uma a cada
 * quanto. Null é que não é preciso. O `abriu` é que ela acabou de receber o que abrir.
 */
export function quandoFotografar(vendo, olhada, abriu) {
  const { fotografa, chega, tv, em, tela } = olhada;
  if (!fotografa) return null;
  if (vendo.abrir?.espiar) return { daqui: 0, cada: ENTRE_FOTOS / 1000 };
  if (!vendo.certoEm) {
    if (!vendo.tela && !abriu) return null;
    const { oQue, seguidas = 0 } = vendo.tela || {};
    const cada = Math.min(DE_VEZ_EM_QUANDO, Math.max(oQue === "perfil" ? NO_PERFIL : ENTRE_FOTOS, seguidas * A_CADA_IGUAL));
    return { daqui: Math.max(faltam(vendo.tela, em, cada), Math.ceil((jaChegou(vendo) - em) / 1000)), cada: Math.ceil(cada / 1000) };
  }
  if (chega || tv !== vendo.tv || !soOLugar({ ...olhada, tocando: null, noMenu: false })) return null;
  const sabe = servicoDa(olhada) === vendo.aberto && vendo.duvida?.porque !== "lugar";
  const cada = sabe ? depoisDeAchar(olhada, vendo) : ateAchar(olhada);
  return { daqui: faltam(tela, em, cada), cada: cada / 1000 };
}

/**
 * A LG que está num streaming sem ninguém ter dito o que vê nele, para as fotos dela contarem: {olhada, nele, daqui, cada}, com o registro
 * dela no `ficou` (quem_via.js) e o resto como no quandoFotografar. Null é que não há nenhuma, ou que o celular pode dormir até a próxima.
 */
export function procurarNaTela(quemVia, rodada) {
  for (const olhada of rodada.filter(({ fotografa, erro, chega }) => fotografa && !erro && !chega)) {
    const nele = seguiuNele(quemVia, olhada, soOLugar(olhada));
    // Sem o registro de agora, ela já disse que não é com ela.
    if (nele?.ate !== olhada.em) continue;
    const cada = ateAchar(olhada, nele.desde);
    const daqui = faltam(olhada.tela, olhada.em, cada);
    if (cada < DE_LONGE_EM_LONGE || !daqui) return { olhada, nele, daqui, cada: (cada < DE_LONGE_EM_LONGE ? cada : EM_SEGUIDA) / 1000 };
  }
  return null;
}

/* Abrir nela. */

const oNome = ({ qual, jeito }) => `${qual} ${jeito}`;

/**
 * O que ainda se pode mandar ao aplicativo `app` para ele abrir isto, na ordem, cada um {qual, jeito, valor}, com o `qual` "video" ou
 * "pagina": primeiro o jeito que já serviu e, depois, os que nunca falharam. Os que esta vez já `tentou` ficam de fora.
 */
function oQueTentar(sabe, app, { link, pagina, aPagina, tentou = [] }) {
  const enderecos = pagina ? { pagina: link } : { video: link, pagina: aPagina };
  const [video, daPagina] = ["video", "pagina"].map((qual) => {
    const { certo, errados = [] } = sabe[qual] || {};
    const jeitos = enderecos[qual] ? new Set([certo, COMECA_POR[app]?.[qual], ...Object.keys(JEITOS)].filter(Boolean)) : [];
    return [...jeitos].map((jeito) => ({ qual, jeito, valor: JEITOS[jeito](new URL(enderecos[qual])), errado: errados.includes(jeito) }));
  });
  return [...video.slice(0, ANTES_DA_PAGINA), ...daPagina.slice(0, 1), ...video.slice(ANTES_DA_PAGINA), ...daPagina.slice(1)]
    .filter((um) => um.valor && !um.errado && !tentou.includes(oNome(um)));
}

/** Os campos do aplicativo com o endereço no lugar dele. */
const preencher = (modelo, valor) => JSON.parse(modelo, (_, campo) => (typeof campo === "string" ? campo.replaceAll(VAGO, () => valor) : campo));

/** Se a última foto do aplicativo, que está na frente ou acabou de sair dela, não era a de um vídeo: ele não precisa ser fechado. */
function foraDoVideo(tela, app, { em, app: naFrente }) {
  return tela?.app === app && FORA_DO_VIDEO.includes(tela.oQue) && em - tela.em < (naFrente === app ? AINDA_VALE : MESMA_VEZ);
}

/**
 * Se, antes de mandar o endereço, falta ver como está o aplicativo, que já é o da frente: só o que está num vídeo precisa ser fechado. Uma
 * foto basta, e fica pedida no `espiar`, do `abrir`; se ela não vier, vai sem.
 */
export function faltaEspiar({ abrir, certoEm }, { fotografa, chega, aplicativos, app, tela, em }) {
  if (!abrir?.link || certoEm || !fotografa || chega || aplicativoDe(aplicativos, abrir.s) !== app) return false;
  abrir.espiar = abrir.espiar === undefined && !(tela?.oQue && em - tela.em < AINDA_VALE);
  return abrir.espiar;
}

/**
 * O que o ajudante pede à LG para abrir o que o `vendo` acabou de lhe entregar: {pedidos, volta}, com o que volta junto da resposta dela.
 * Sem um jeito de mandar o endereço, abre só o aplicativo, e o `so` diz isso.
 *
 * O aplicativo que pode estar num vídeo é fechado antes: ele pode não ligar para o endereço, e o vídeo de antes passaria pelo novo. Os
 * outros, não, que fechar faz a pessoa escolher o perfil de novo. Na primeira vez de cada um, vai junto a pergunta de como ele é.
 */
export async function pedidosPara(gaveta, { entregue }, olhada) {
  const app = aplicativoDe(olhada.aplicativos, entregue.s);
  const sabe = (await lerJson(gaveta, "lg"))?.[app] || {};
  const tela = (await lerJson(gaveta, "na-tela"))?.[olhada.tv];
  const restam = entregue.link ? oQueTentar(sabe, app, entregue) : [];
  const [{ qual = null, jeito = null, valor } = {}] = restam;
  const naFrente = olhada.app === app;
  const fechar = Boolean(jeito) && !entregue.vez && !foraDoVideo(tela, app, olhada) && (naFrente || !sabe.obedece);
  const quantas = (entregue.tentou?.length ?? 0) + restam.length;
  Object.assign(entregue, { app, qual, jeito, so: !jeito, sabido: false, novo: fechar || !naFrente, perfil: false, pedePerfil: Boolean(sabe.perfil), quantas });
  const pedidos = [
    fechar && { uri: "system.launcher/close", payload: { id: app }, espera: FECHANDO },
    { uri: "system.launcher/launch", payload: { id: app, ...(jeito && { contentId: valor, params: preencher(sabe.modelo || MODELO, valor) }) } },
    sabe.modelo === undefined && { uri: OS_APLICATIVOS, so: app },
    sabe.modelo === undefined && { uri: "com.webos.service.update/getCurrentSWInformation" },
  ];
  return { pedidos: pedidos.filter(Boolean), volta: { tipo: "lg", app, jeito: jeito && oNome({ qual, jeito }) } };
}
const OS_APLICATIVOS = "com.webos.applicationManager/listApps";

/** O que ela respondeu a um dos pedidos, que vêm um em cada linha, ou null. */
function aResposta(disse, uri) {
  try {
    return JSON.parse(disse.split("\n").find((linha) => linha.startsWith(`${uri}: `)).slice(uri.length + 2));
  } catch {
    return null;
  }
}

/** Se ela não abriu o aplicativo, pelo que respondeu ao pedido. Sem a resposta, nem recebeu. */
export function naoAbriuNela(disse) {
  const resposta = aResposta(disse, "system.launcher/launch");
  return !resposta || resposta.type === "error" || resposta.payload?.returnValue === false;
}

const MAIOR_MODELO = 500;
/** Os campos em que um aplicativo diz que recebe o endereço, conferidos. Vazio é que ele não diz, ou que não dá para usar. */
function oModelo(campos) {
  try {
    const certos = Object.values(JSON.parse(campos)).some((campo) => typeof campo === "string" && campo.includes(VAGO));
    return certos && campos.length <= MAIOR_MODELO ? campos : "";
  } catch {
    return "";
  }
}

/** Guarda como o aplicativo `app` recebe o endereço, se ela acabou de o contar. */
export async function guardarOModelo(gaveta, app, disse) {
  const contou = aResposta(disse, OS_APLICATIVOS);
  if (!Array.isArray(contou)) return;
  const memoria = (await lerJson(gaveta, "lg")) || {};
  memoria[app] = { ...memoria[app], modelo: oModelo(contou.find((um) => um?.id === app)?.deeplinkingParams) };
  await gaveta.guardar("lg", JSON.stringify(memoria));
}

/**
 * A foto mostrou aonde a LG chegou com o endereço. Se foi à página inicial, ele volta a esperar por ela: o mesmo, se pode ter se perdido
 * enquanto o aplicativo abria ou a pessoa escolhia o perfil, ou o seguinte, com o aplicativo aberto como está. O que já serviu uma vez
 * pode ter falhado só agora, e continua sendo o primeiro.
 */
export async function aprenderAAbrir(gaveta, vendo) {
  const { entregue, tela } = vendo;
  if (!entregue?.jeito || entregue.sabido || !tela) return;
  if (tela.oQue === "perfil") entregue.perfil = true;
  const serviu = tela.oQue === "pagina" || noVideo(tela);
  if (!serviu && tela.oQue !== "catalogo") return;
  entregue.sabido = true;
  const { app, s, link, pagina, aPagina, qual, jeito, novo, perfil, vez = 0, tentou = [] } = entregue;
  const memoria = (await lerJson(gaveta, "lg")) || {};
  const sabe = (memoria[app] ??= {});
  if (perfil) sabe.perfil = true;
  if (perfil && vez) sabe.reabre = true;
  const seguinte = { s, link, ...(pagina && { pagina }), ...(aPagina && { aPagina }), vez: vez + 1, tentou };
  const perdeu = !serviu && (novo || perfil) && !vez && !sabe.reabre;
  const { certo, errados = [] } = sabe[qual] || {};
  if (serviu) {
    sabe[qual] = { certo: jeito, errados: [] };
    if (!novo && !perfil) sabe.obedece = true;
  } else if (!perdeu) {
    seguinte.tentou = [...tentou, oNome(entregue)];
    if (jeito !== certo) sabe[qual] = { ...(certo && { certo }), errados: [...errados, jeito] };
  }
  await gaveta.guardar("lg", JSON.stringify(memoria));
  if (serviu) return;
  if (perdeu || (!sabe.reabre && oQueTentar(sabe, app, seguinte).length)) vendo.abrir = seguinte;
  else vendo.naoAbriu = true;
}
