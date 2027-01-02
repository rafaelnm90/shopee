/**
 * O que está na TV sem ninguém ter avisado: um título da lista, pelo nome que a TV diz, ou, na que só diz o streaming, o que a
 * pessoa parou no meio nele. O que a TV diz pelo nome conta como dela, sem perguntar (README.md, Decisões do Rafael); o que é só um
 * palpite, ou pode ser outro título de mesmo nome, espera a resposta (perguntas.js).
 *
 * As duas procuras devolvem o título pronto para acompanhar, {t, servicos, partes, porque, presumo, sinal, nele, ponto} (comecar, no
 * quem_via.js), ou null, e a olhada fica com o porquê de o que passa nela não contar, para o cartão da TV o dizer (como_esta.js).
 */

import { COM_INTERVALOS, TEMPO_COMUM, andamento, oEpisodio, quemViu } from "../publico/js/episodios.js";
import { ondeDeGraca, ondeVer } from "../publico/js/filtros.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { SEM_SINAL, UM_MINUTO, doTempoDele, partesDaqui } from "./contagem.js";
import { lerItem, nomesDaLista } from "./lista.js";
import { calado, esperaResposta, jaEscolheu, lugarDe, soOLugar } from "./quem_via.js";
import { ehEste, episodioDa, mostrando, oQueToca, servicoDa } from "./tv.js";

/** De quanto a quanto do episódio da ficha um vídeo ainda é da mesma série: há os duplos e os que são meio episódio. */
const DO_TAMANHO = [0.5, 2.2];

export const daLista = async (banco, id) => tituloConferido(await lerItem(banco, `titulos/${id}`));

/** O que falta ver deste título, da lista: o `episodio` que a TV diz ou, sem ele, o de onde a pessoa parou. {} é o filme, e null, que não falta nada. */
export function oQueFalta(quemVia, t, episodio) {
  if (t.tipo === "filme") return t.estado === "visto" ? null : {};
  if (episodio) return quemViu(t)(episodio) ? null : episodio;
  const daqui = lugarDe(quemVia, t) || andamento(t).proximo;
  return daqui?.episodio ? oEpisodio(daqui) : null;
}

/** O filme, ou o `primeiro` episódio e os que vêm depois dele, cada um com este `tempo` (oTempo, na contagem.js). */
export const filaDe = (t, primeiro, tempo) => partesDaqui(t, primeiro.episodio ? primeiro : null, tempo);

/** Quanto leva, no streaming `s`, o vídeo de tantos `ms`: onde ele é de graça, há comerciais no meio. */
const tempoLa = (t, s, ms) => (ondeDeGraca(t).some((onde) => onde.s === s) ? { ms: Math.round(ms * COM_INTERVALOS), semIntervalos: ms } : { ms });

/**
 * Quanto dura este título na TV, em ms: o tempo que ela diz ou, sem ele, o da ficha. Null é o de outro tamanho: o trailer e o vídeo de
 * mesmo nome não são ele.
 */
export function tempoNaTv(t, dito) {
  const esperado = (t.duracao || TEMPO_COMUM[t.tipo]) * UM_MINUTO;
  const ms = dito || esperado;
  const [menor, maior] = t.tipo === "serie" ? [0.3, 4] : [0.7, 1.4];
  return ms >= esperado * menor && ms <= esperado * maior ? ms : null;
}

const vezes = ({ duracao: ficha }, { duracao: dita }) => dita / (ficha * UM_MINUTO);

/** Dos de mesmo nome, vem primeiro o de tempo mais perto do que a TV diz: o filme e o que o refez, a série e o filme dela. */
const doMaisPerto = (linhas, olhada) => {
  const longe = ({ tipo, duracao }) => Math.abs(Math.log(vezes({ duracao: duracao || TEMPO_COMUM[tipo] }, olhada)));
  return olhada.duracao ? linhas.toSorted((a, b) => longe(a) - longe(b)) : linhas;
};

/**
 * Se o que a TV diz é este título, e não outro igual, como o filme refeito e o desenho que virou série com atores: o vídeo tem o tempo
 * do filme ou o tamanho dos episódios. Sem se saber o tempo, basta ela estar num streaming que o tem, `nele`.
 */
function semDuvida(t, olhada, nele) {
  if (!t.duracao || !olhada.duracao) return nele;
  if (t.tipo === "filme") return doTempoDele(t, olhada);
  const [menor, maior] = DO_TAMANHO;
  return vezes(t, olhada) >= menor && vezes(t, olhada) <= maior;
}

/**
 * Se o que a TV diz é mesmo o título `id`, da lista, e falta vê-lo: ele pronto para acompanhar ou, em uma palavra, por que não conta. Vale
 * quando o streaming é um dos dele ou quando o tempo do vídeo é o do filme. O que ela mesma via nesta TV há pouco, e parou no meio, é com
 * certeza ela de novo; o `presumo` é que ninguém disse que era ela. Na TV em que ela quer dizer se é ela, `perguntar`, só não há dúvida do
 * que ela já disse há pouco que via.
 */
async function conferir(banco, quemVia, olhada, id) {
  if (calado(quemVia, olhada, id)) return "calado";
  const t = await daLista(banco, id);
  const primeiro = t && oQueFalta(quemVia, t, episodioDa(olhada, t));
  if (!primeiro) return "visto";
  const ms = tempoNaTv(t, olhada.duracao);
  if (!ms) return "outro";
  const servicos = ondeVer(t, []).map(({ s, nome }) => ({ s, nome }));
  const aberto = servicoDa(olhada);
  const nele = servicos.some(({ s }) => s === aberto);
  if (aberto && servicos.length && !nele && !doTempoDele(t, olhada)) return "outro";
  const parou = quemVia.parou[id];
  const elaDeNovo = parou?.tv === olhada.tv && olhada.em - parou.sinal < SEM_SINAL;
  const certo = olhada.perguntar ? elaDeNovo && !parou.presumo : elaDeNovo || semDuvida(t, olhada, nele);
  if (!certo && esperaResposta(quemVia, id)) return "espera";
  return {
    t, servicos, partes: filaDe(t, primeiro, tempoLa(t, aberto, ms)), porque: certo ? null : "nome", presumo: certo && (!elaDeNovo || Boolean(parou.presumo)),
    sinal: elaDeNovo ? parou.sinal : olhada.em, ponto: olhada.ponto,
  };
}

/**
 * O título da lista que a TV diz estar tocando. Sem nenhum, a olhada fica com o `naoConta`: "fora" da lista, já "visto", "outro" vídeo de
 * mesmo nome, o que "espera" a resposta dela sobre a vez de antes ou o "calado", que ela disse que não era com ela. O que está em pausa
 * ainda não começa, mas a pessoa já precisa saber se vai contar.
 */
export async function descobrir(banco, quemVia, olhada) {
  if (!oQueToca(olhada) || !mostrando({ ...olhada, tocando: null })) return null;
  let naoConta;
  for (const { id } of doMaisPerto((await nomesDaLista(banco)).filter((linha) => ehEste(linha, olhada)), olhada)) {
    const achado = await conferir(banco, quemVia, olhada, id);
    if (achado.t) return mostrando(olhada) ? achado : null;
    naoConta ??= achado;
  }
  olhada.naoConta = naoConta || "fora";
  return null;
}

/**
 * O que a pessoa parou por último no streaming que a TV mostra sem dizer o que toca. É só um palpite, e espera o tempo de ela
 * escolher o que ver. A TV que costuma dizer o nome dele, e agora não diz, não está nele; a que já estava no streaming antes, com
 * ela vendo ou não outra coisa, também não; nem a LG em que a foto da tela mostra o catálogo ou o que não é da lista.
 */
export async function retomar(banco, quemVia, olhada) {
  const s = soOLugar(olhada);
  if (s && calado(quemVia, olhada, s)) olhada.naoConta = "calado";
  const nele = s && !olhada.naoConta ? jaEscolheu(quemVia, olhada, s) : null;
  if (!nele || olhada.tela?.fora || olhada.tela?.acaba > olhada.em) return null;
  const ali = ({ aberto, servicos }) => (aberto === undefined ? servicos.some((servico) => servico.s === s) : aberto === s);
  const pontos = [quemVia.parou, Object.fromEntries(Object.entries(quemVia.passou).map(([id, { seguinte }]) => [id, seguinte]))]
    .flatMap(Object.entries).filter(([, ponto]) => ponto && ali(ponto)).sort(([, a], [, b]) => b.em - a.em);
  for (const [id, { servicos, tv, dizONome, ...parte }] of pontos) {
    if ((dizONome && tv === olhada.tv) || esperaResposta(quemVia, id)) continue;
    const t = await daLista(banco, id);
    const primeiro = t && oQueFalta(quemVia, t);
    if (primeiro) return { t, servicos, partes: filaDe(t, primeiro, parte), porque: "lugar", sinal: olhada.em, nele };
  }
  return null;
}
