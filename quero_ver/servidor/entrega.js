/**
 * Pôr na TV o que a pessoa mandou abrir: o título do Vamos assistir (ajudante.js) e cada episódio da mistura (mistura.js). No `vendo`, o
 * `abrir`, {s, link, pagina, aPagina, so}, é o streaming e o endereço que esperam uma TV, com o `link` null enquanto o app ainda o
 * procura, a `pagina` quando ele não abre tocando, o endereço dela em `aPagina` quando ele abre, para a TV que não o entender, e o `so`
 * quando não há endereço e só resta abrir o streaming, o que só a LG faz; quando uma recebe, ele passa a `entregue`, com o que ela
 * mostrava nessa hora em `antes`. Daqui só sai o endereço: quem o abre nela é o ajudante, do jeito que a LG quer (lg.js), e quem escolhe
 * a TV é o tvDaVez (contagem.js).
 */

import { mesmoEpisodio } from "../publico/js/episodios.js";
import { TROCANDO, UM_MINUTO } from "./contagem.js";
import { guardarOModelo, naoAbriuNela } from "./lg.js";
import { lerJson } from "./segredos.js";
import { abreNela, aplicativoDe, codigosDe, ehEste, episodioDa, inteiro, mostrando, texto } from "./tv.js";
import { emAndamento } from "./vendo.js";

/** Quanto a TV tem para ligar e receber o que vai abrir. */
export const ESPERA_ABRIR = 20 * UM_MINUTO;
/** Quanto o app tem para achar o endereço, contado do toque. */
const ESPERA_O_ENDERECO = 45_000;
/** O que o streaming emendou há menos que isto, quando a TV recebe o que abrir, vale como o que ela recebeu: é o mesmo começo. */
const ACABOU_DE_COMECAR = 5000;

export const endereco = (v) => (/^https:\/\/\S{1,500}$/.test(v) && URL.canParse(v) ? v : null);

/**
 * O que o app quer que uma TV abra, conferido. Null é o streaming cujo aplicativo não se conhece nas TVs: mandar o endereço não adiantaria.
 */
export function paraAbrir({ s, link, pagina, aPagina } = {}) {
  const certo = texto(s, 60);
  const reserva = pagina ? { pagina: true } : endereco(aPagina) && { aPagina };
  return codigosDe(certo).length ? { s: certo, link: endereco(link), ...reserva } : null;
}

/**
 * O app achou o que uma TV deve abrir do que ela foi ver no toque `em`, ou viu que não há, com o `abrir` null. Isso fica numa gaveta à
 * parte: o ajudante pode estar mexendo no `vendo` nesta mesma hora, e um apagaria o que o outro gravou.
 */
export const chegouOEndereco = (gaveta, { em, abrir }) => gaveta.guardar("endereco", JSON.stringify({ em: inteiro(em), abrir: abrir ? paraAbrir(abrir) : null }));

/** Põe no `vendo` o endereço que ele esperava, se já chegou, com a TV que vale agora na `olhada`. */
export async function buscarOEndereco(gaveta, vendo, olhada) {
  if (!vendo.abrir || vendo.abrir.link || vendo.abrir.so) return;
  const chegou = await lerJson(gaveta, "endereco");
  if (chegou?.em !== vendo.em) return;
  if (chegou.abrir?.link) vendo.abrir = chegou.abrir;
  else semEndereco(vendo, olhada);
}

/** Não há endereço para dar à TV: a LG ainda pode abrir o streaming, e nas outras quem o abre é a pessoa. */
function semEndereco(vendo, { aplicativos }) {
  const { s } = vendo.abrir;
  if (aplicativoDe(aplicativos, s)) vendo.abrir = { s, so: true };
  else delete vendo.abrir;
}

/**
 * Na primeira olhada, bem depois do toque, a TV já está num streaming: quem a pôs ali foi a pessoa, com o controle, porque ninguém tinha
 * aberto nada. Ela não é tomada dela.
 */
export function naoTomarATv(vendo, [primeira]) {
  const passando = (olhada) => mostrando({ ...olhada, tocando: null });
  if (vendo.abrir && !vendo.mistura && !vendo.olhou && primeira[0].em - vendo.em >= TROCANDO && primeira.some(passando)) delete vendo.abrir;
}

/** Do que a pessoa foi ver, o endereço que não serve mais: ele já está numa TV, não foi achado, ou nenhuma que o abra ligou a tempo. */
export function largarOEndereco(vendo, olhada) {
  const { abrir, certoEm, mistura } = vendo;
  if (!abrir || mistura) return;
  const espera = olhada.em - vendo.em;
  if (certoEm || espera > ESPERA_ABRIR) delete vendo.abrir;
  else if (!abrir.link && (abrir.so || espera > ESPERA_O_ENDERECO)) semEndereco(vendo, olhada);
}

/**
 * Se a TV já está no título e no episódio que ela receberia: abrir de novo voltaria ao começo. A que não diz o episódio pode estar noutro.
 */
function jaEstaNele({ t, partes: [primeira] }, olhada) {
  if (!ehEste(t, olhada) || !mostrando({ ...olhada, tocando: null })) return false;
  return !primeira.episodio || mesmoEpisodio(episodioDa(olhada, t), primeira);
}

/**
 * Se a TV segue no vídeo que mostrava, no ponto `antes`, quando recebeu o que abrir: parada nele ou andando com o relógio. O que começou
 * dali em diante é outro, também quando os dois são da mesma série.
 */
function segueNoDeAntes(antes, { em, posicao }) {
  const [andou, passou] = [posicao - antes.posicao, em - antes.em];
  return andou === 0 || (andou > 0 && andou <= passou + UM_MINUTO && posicao > passou + ACABOU_DE_COMECAR);
}

/**
 * Se o que a TV mostra ainda não é o que ela vai abrir: ela espera receber, ou continua no que mostrava quando recebeu. Sem isto, o fim
 * do episódio de antes valeria para o da mistura, e a fila inteira seria marcada sem passar. A TV que só diz o aplicativo não deixa saber,
 * e conta desde que o recebeu; na Fire TV se ouve se ele toca, e o silêncio de antes de começar é o menu ou a escolha do perfil.
 *
 * O que ela foi ver pode começar também sem isso, com o controle: numa TV que não abre, na que já está nele, naquela em que a troca já
 * teria acontecido, e enquanto o ajudante, sem internet, só guardava o que via: nada do que veio bem antes da última olhada, a da hora
 * `ate`, teve como abrir por aqui.
 */
export function aindaNaoEEle(vendo, olhada, ate = olhada.em) {
  const { abrir, entregue, antes, certoEm, mistura } = vendo;
  const { em, titulo, mais, posicao, mudo } = olhada;
  const semInternet = ate - em >= TROCANDO;
  if (mistura ? abrir || mistura.pergunta : abrir && abreNela(olhada, abrir.s) && !semInternet && !certoEm && !jaEstaNele(vendo, olhada)) return true;
  if (!entregue || (!mistura && (certoEm || em - antes.em >= TROCANDO))) return false;
  if (!(titulo || posicao)) return Boolean(mudo) && !certoEm;
  if (titulo !== antes.titulo || mais !== antes.mais) return false;
  if (posicao === null && antes.posicao === null) return em - antes.em < TROCANDO;
  return posicao !== null && antes.posicao !== null && segueNoDeAntes(antes, olhada);
}

/**
 * Se é para acordar esta TV antes de abrir: só com o toque da pessoa, que na mistura é o que a começa ou a continua, e a que não acordou
 * não recebe outro. A ligada também o recebe, porque pode estar com a tela apagada ou em outra entrada, menos a que toca algo, que alguém
 * vê. A olhada diz se dá para acordá-la, em `acorda` (ajudante.js).
 */
export const podeAcordar = ({ naoAcorda, mistura, toque }, { acorda, tocando }) => Boolean(acorda && !naoAcorda && tocando !== true && (!mistura || toque));

/**
 * Entrega à TV, na resposta ao ajudante, o que ela ainda não recebeu, e o devolve, {s, link, pagina, so, acordar, dormia}, ou null. A
 * desligada só recebe com o `acordar` (podeAcordar), e fica anotado que ela `dormia`.
 */
export function entregar(vendo, olhada, acordar = false) {
  const { abrir, certoEm, mistura } = vendo;
  const { em, tv, titulo, mais, posicao, ligada } = olhada;
  const pronto = abrir?.link || abrir?.so;
  const dormia = ligada === false;
  if (!pronto || certoEm || !(ligada === true || (dormia && acordar)) || !(mistura ? olhada.abre : abreNela(olhada, abrir.s))) return null;
  Object.assign(vendo, { entregue: { ...abrir, acordar, dormia }, antes: { em, titulo, mais, posicao }, tv });
  for (const jaPassou of ["abrir", "naoAbriu", "tela"]) delete vendo[jaPassou];
  return vendo.entregue;
}

/** Uma resposta ao ajudante se perdeu no caminho, e podia ser a que levava o endereço: se a TV ainda não chegou a ele, vai de novo. */
export function respostaPerdida(vendo) {
  if (vendo.entregue && !vendo.certoEm) vendo.abrir = vendo.entregue;
}

/** Se a TV acabou de receber o que vai abrir e ainda pode estar chegando a ele, na última olhada nela. */
export const estaAbrindo = ({ entregue, abrir, antes, certoEm, naoAbriu, olhou }) => Boolean(entregue && !abrir && !certoEm && !naoAbriu) && olhou - antes.em < TROCANDO;

/** O que uma TV diz quando não abriu: nenhum aplicativo dela conhece o endereço (FireTv.java), ou o que conhece não abriu. */
const NAO_ABRIU = /^(nenhum aplicativo|Error)/m;
/** O que diz a que não acordou (GoogleTv.java). */
const NAO_ACORDOU = /^continua desligada/;
/**
 * A TV respondeu ao pedido de abrir o endereço `link`. Se ela não o abriu, a pessoa fica sabendo na hora, sem esperar a troca; se nem
 * acordou, ele volta a esperar que ela ligue a TV.
 */
export async function abriuOuNao(gaveta, { link, disse, volta }) {
  const vendo = await lerJson(gaveta, "vendo");
  if (!emAndamento(vendo) || !vendo.entregue || (vendo.entregue.link || "") !== link) return;
  if (volta?.tipo === "lg" && vendo.entregue.app) await guardarOModelo(gaveta, vendo.entregue.app, disse);
  if (NAO_ACORDOU.test(disse)) {
    Object.assign(vendo, { abrir: vendo.entregue, naoAcorda: true });
    delete vendo.entregue;
  } else if (volta?.tipo === "lg" ? naoAbriuNela(disse) : NAO_ABRIU.test(disse)) vendo.naoAbriu = true;
  else return;
  await gaveta.guardar("vendo", JSON.stringify(vendo));
}
