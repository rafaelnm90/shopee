/**
 * A conta de quanto já passou na TV do que a pessoa foi ver, a cada olhada do ajudante: em qual das TVs ele está, o ponto, a
 * passagem de um episódio ao outro e o que acabou. Nada aqui fala com o banco: tudo mexe no `vendo` (ajudante.js).
 */

import { PARTE_VISTA, episodiosDe, mesmoEpisodio } from "../publico/js/episodios.js";
import { ehEste, episodioDa, mostrando, oQueToca, servicoDa } from "./tv.js";

export const UM_MINUTO = 60_000;
/** Duas olhadas mais longe que isto uma da outra não dizem o que a TV mostrou entre elas. */
export const MAIOR_PULO = 5 * UM_MINUTO;
/** Fora do streaming, ou com a TV desligada, por este tempo, a pessoa saiu: se faltava só o fim, ela já tinha visto. */
const SAIU = 2 * UM_MINUTO;
/** Entre um episódio e o seguinte, o streaming pula os créditos e, muitas vezes, a abertura. Sem descontar isso, a conta de quem emenda vários se atrasaria a cada um, e o último não seria marcado. */
const EMENDADO = 0.95;
/** De quantos em quantos episódios o ajudante segue na série que a TV diz qual é. */
const SEGUIDOS = 5;

/**
 * Se a TV diz outro nome, e a pessoa pôs outro. Só o nome não basta, porque ele pode vir em inglês, ou ser o do episódio: o
 * filme precisa ter também outro tempo, e a série, já ter aparecido com o nome dela.
 */
function ehOutro({ t, peloNome }, olhada) {
  if (!olhada.titulo || ehEste(t, olhada)) return false;
  return t.tipo === "serie" ? Boolean(peloNome) : Boolean(t.duracao && olhada.duracao) && Math.abs(olhada.duracao / (t.duracao * UM_MINUTO) - 1) > 0.06;
}

/** Se a TV está com certeza num streaming dele, ou diz o nome dele. */
const certeza = ({ t, servicos }, olhada) => ehEste(t, olhada) || servicos.some(({ s }) => s === servicoDa(olhada));

/**
 * Se a TV está no que a pessoa foi ver. O aplicativo que ninguém conhece vale: ela acabou de dizer que ia ver, e os que se
 * sabe que são outra coisa ficam de fora. Só não vale noutra TV que não a de antes: ali pode ser outra pessoa.
 */
export function noLugar(vendo, olhada) {
  if (!mostrando(olhada) || olhada.deOutro || ehOutro(vendo, olhada)) return false;
  if (certeza(vendo, olhada)) return true;
  const aberto = servicoDa(olhada);
  return (!aberto || aberto.startsWith("x-") || !vendo.servicos.length) && (!vendo.tv || vendo.tv === olhada.tv);
}

/**
 * Das TVs olhadas na mesma hora, a que vale para o que a pessoa foi ver: uma em que ele está com certeza, de preferência
 * tocando e a mesma de antes. Se não está em nenhuma, a que mais tem a dizer; no empate, a primeira da lista do celular.
 */
export function tvDaVez(vendo, rodada) {
  const pontos = (olhada) => {
    const nele = Boolean(vendo) && noLugar(vendo, { ...olhada, tocando: null });
    const aDeAntes = Boolean(vendo) && vendo.tv === olhada.tv;
    // A de antes que não respondeu agora não diz que a pessoa saiu dali (passar).
    const calada = aDeAntes && vendo.certo && Boolean(olhada.erro);
    return [nele && certeza(vendo, olhada), calada, nele && olhada.tocando !== false, nele && aDeAntes, nele && ehEste(vendo.t, olhada),
      mostrando(olhada), olhada.ligada === true, !olhada.erro, olhada.erro !== "outro-wifi"].map(Number).join("");
  };
  return rodada.reduce((melhor, olhada) => (pontos(olhada) > pontos(melhor) ? olhada : melhor));
}

/** O filme, ou este episódio e os seguintes, cada um com o mesmo tempo. */
export function partesDaqui(t, primeiro, ms) {
  if (!primeiro) return [{ ms }];
  const todos = episodiosDe(t);
  const daqui = todos.findIndex((e) => mesmoEpisodio(e, primeiro));
  return todos.slice(daqui, daqui + SEGUIDOS).map((e) => ({ ...e, ms }));
}

const irPara = (vendo, parte, visto = 0) => Object.assign(vendo, { parte, visto, marcada: false });

/** Quanto tempo leva a parte da vez. O ponto que a TV diz já conta o que o streaming pulou. */
const tempoDa = ({ partes, parte, posicao }) => partes[parte].ms * (parte && !posicao ? EMENDADO : 1);

/** Se da parte da vez falta só o fim, que muita gente não vê: os créditos. */
const quaseToda = (vendo) => Boolean(vendo.partes[vendo.parte]) && vendo.visto >= tempoDa(vendo) * PARTE_VISTA;

/** A parte da vez acabou, ou a pessoa parou nela. Devolve o que há para marcar: ela, se foi vista, ou nada. */
export function fechar(vendo) {
  if (vendo.marcada || !quaseToda(vendo)) return [];
  vendo.marcada = true;
  return [vendo.partes[vendo.parte]];
}

/** O tempo que passou do fim de uma parte já é da seguinte. */
function fecharAsQueAcabaram(vendo) {
  const vistas = [];
  while (vendo.partes[vendo.parte] && vendo.visto >= tempoDa(vendo)) {
    vistas.push(...fechar(vendo));
    irPara(vendo, vendo.parte + 1, vendo.visto - tempoDa(vendo));
  }
  return vistas;
}

/** A série que a TV diz pelo nome segue enquanto a pessoa emendar. Só pelo tempo, não: ela podia ter dormido com a TV ligada. */
function porAsSeguintes(vendo) {
  const ultima = vendo.partes.at(-1);
  if (vendo.peloNome && vendo.parte >= vendo.partes.length) vendo.partes.push(...partesDaqui(vendo.t, ultima, ultima.ms).slice(1));
}

/** Quanto da parte da vez já passou, de 0 a 1, pelo ponto que a TV diz. Null é que ela não disse, ou que o ponto é de outra coisa, como um anúncio. A Fire TV não diz de quanto, e vale o tempo do título. */
function pontoDa(vendo, { posicao, duracao: dita }) {
  const parte = vendo.partes[vendo.parte];
  if (!parte || !posicao) return null;
  const duracao = dita || parte.ms;
  return posicao > duracao || duracao < parte.ms * 0.5 || duracao > parte.ms * 2 ? null : posicao / duracao;
}

/** O ponto que a TV diz vale mais que a soma do tempo, que não sabe onde a pessoa retomou nem o que ela pulou. */
function pelaPosicao(vendo, olhada) {
  const ponto = pontoDa(vendo, olhada);
  // O aplicativo que repete o mesmo ponto não está contando nada.
  if (ponto === null || olhada.posicao === vendo.posicao) return false;
  vendo.posicao = olhada.posicao;
  // Nunca o tempo todo: quem passa para o episódio seguinte é a TV, e não o fim deste, que fica na tela com os créditos.
  const { ms } = vendo.partes[vendo.parte];
  vendo.visto = Math.min(ms - 1, Math.round(ponto * ms));
  return true;
}

/**
 * A TV passou da parte da vez a outra: a que ela diz ou, se ela só dá sinal de que aquela acabou, a seguinte. O sinal é voltar
 * ao começo quando só faltava o fim ou, na TV que não diz o ponto, a pessoa ter saído no fim e `voltado`. Devolve o que há para
 * marcar.
 */
function mudarDeParte(vendo, olhada, voltou) {
  const na = episodioDa(olhada, vendo.t);
  const ponto = pontoDa(vendo, olhada);
  const acabou = ponto === null ? voltou && vendo.marcada && !vendo.posicao : quaseToda(vendo) && ponto < 0.5;
  vendo.disse = Boolean(na);
  if (na ? mesmoEpisodio(na, vendo.partes[vendo.parte]) : !acabou) return [];
  const vistas = fechar(vendo);
  const lugar = na ? vendo.partes.findIndex((p) => mesmoEpisodio(p, na)) : vendo.parte + 1;
  if (lugar < 0) vendo.partes = partesDaqui(vendo.t, na, vendo.partes[0].ms);
  irPara(vendo, Math.max(0, lugar));
  return vistas;
}

/** Soma ao que está sendo visto o que uma TV respondeu. Devolve as partes que acabaram. */
function somar(vendo, olhada) {
  const vistas = [];
  const passou = olhada.em - (vendo.ultima ?? olhada.em);
  const estava = vendo.certo;
  vendo.ultima = olhada.em;
  vendo.certo = noLugar(vendo, olhada);
  vendo.outro = mostrando(olhada) && ehOutro(vendo, olhada);
  if (vendo.certo) {
    vendo.certoEm = olhada.em;
    vendo.tv = olhada.tv;
    vendo.naTv = oQueToca(olhada);
    vendo.peloNome = ehEste(vendo.t, olhada);
    vistas.push(...mudarDeParte(vendo, olhada, !estava));
  }
  const contada = vendo.certo && pelaPosicao(vendo, olhada);
  if (!contada && estava && passou > 0 && passou <= MAIOR_PULO) vendo.visto += passou;
  vistas.push(...fecharAsQueAcabaram(vendo));
  porAsSeguintes(vendo);
  return vistas;
}

/** Passa uma olhada pelo que está sendo visto. Devolve as partes para marcar: as que acabaram e a que a pessoa largou no fim. */
export function passar(vendo, olhada) {
  vendo.semTv = olhada.erro;
  vendo.pausado = olhada.tocando === false;
  // A TV que não respondeu agora não diz que saiu do streaming: a olhada seguinte conta as duas.
  const vistas = olhada.erro ? [] : somar(vendo, olhada);
  const nele = !olhada.erro && noLugar(vendo, { ...olhada, tocando: null });
  vendo.saiuEm = nele ? null : (vendo.saiuEm ?? olhada.em);
  if (vendo.certoEm && !nele && olhada.em - vendo.saiuEm >= SAIU) vistas.push(...fechar(vendo));
  return vistas;
}
