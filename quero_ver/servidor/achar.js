/**
 * O que está na TV sem ninguém ter avisado: um título da lista, pelo nome que a TV diz, ou, na que só diz o streaming, o que a
 * pessoa parou no meio nele. Quem sabe se é ela que está vendo é ela mesma (perguntas.js).
 *
 * As duas procuras devolvem o título pronto para acompanhar, {t, servicos, partes, porque, sinal, nele, ponto} (comecar, no
 * quem_via.js), ou null.
 */

import { TEMPO_COMUM, andamento, oEpisodio, quemViu } from "../publico/js/episodios.js";
import { ondeVer } from "../publico/js/filtros.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { SEM_SINAL, UM_MINUTO, partesDaqui } from "./contagem.js";
import { lerItem, nomesDaLista } from "./lista.js";
import { calado, esperaResposta, jaEscolheu, lugarDe, soOLugar } from "./quem_via.js";
import { ehEste, episodioDa, mostrando, oQueToca, servicoDa } from "./tv.js";

export const daLista = async (banco, id) => tituloConferido(await lerItem(banco, `titulos/${id}`));

/** O que falta ver deste título, da lista: o `episodio` que a TV diz ou, sem ele, o de onde a pessoa parou. {} é o filme, e null, que não falta nada. */
export function oQueFalta(quemVia, t, episodio) {
  if (t.tipo === "filme") return t.estado === "visto" ? null : {};
  if (episodio) return quemViu(t)(episodio) ? null : episodio;
  const daqui = lugarDe(quemVia, t) || andamento(t).proximo;
  return daqui?.episodio ? oEpisodio(daqui) : null;
}

export const filaDe = (t, primeiro, ms) => partesDaqui(t, primeiro.episodio ? primeiro : null, ms);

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

/**
 * O título da lista que a TV diz estar tocando. Vale quando o streaming é um dos dele ou quando o tempo do vídeo é o do filme. O que
 * ela mesma via nesta TV há pouco, e parou no meio, é com certeza ela de novo.
 */
export async function descobrir(banco, quemVia, olhada) {
  if (!oQueToca(olhada) || !mostrando(olhada)) return null;
  for (const { id } of (await nomesDaLista(banco)).filter((linha) => ehEste(linha, olhada))) {
    if (calado(quemVia, olhada, id) || esperaResposta(quemVia, id)) continue;
    const t = await daLista(banco, id);
    const primeiro = t && oQueFalta(quemVia, t, episodioDa(olhada, t));
    if (!primeiro) continue;
    const ms = tempoNaTv(t, olhada.duracao);
    if (!ms) continue;
    const servicos = ondeVer(t, []).map(({ s, nome }) => ({ s, nome }));
    const aberto = servicoDa(olhada);
    const mesmoTempo = t.tipo === "filme" && t.duracao && olhada.duracao && Math.abs(olhada.duracao / (t.duracao * UM_MINUTO) - 1) < 0.1;
    if (aberto && servicos.length && !servicos.some(({ s }) => s === aberto) && !mesmoTempo) continue;
    const parou = quemVia.parou[id];
    const elaDeNovo = parou?.tv === olhada.tv && olhada.em - parou.sinal < SEM_SINAL;
    return { t, servicos, partes: filaDe(t, primeiro, ms), porque: elaDeNovo ? null : "nome", sinal: elaDeNovo ? parou.sinal : olhada.em, ponto: olhada.ponto };
  }
  return null;
}

/**
 * O que a pessoa parou por último no streaming que a TV mostra sem dizer o que toca. É só um palpite, e espera o tempo de ela
 * escolher o que ver. A TV que costuma dizer o nome dele, e agora não diz, não está nele; e a que já estava no streaming antes, com
 * ela vendo ou não outra coisa, também não.
 */
export async function retomar(banco, quemVia, olhada) {
  const s = soOLugar(olhada);
  const nele = s && !calado(quemVia, olhada, s) ? jaEscolheu(quemVia, olhada, s) : null;
  if (!nele) return null;
  const ali = ({ aberto, servicos }) => (aberto === undefined ? servicos.some((servico) => servico.s === s) : aberto === s);
  const pontos = [quemVia.parou, Object.fromEntries(Object.entries(quemVia.passou).map(([id, { seguinte }]) => [id, seguinte]))]
    .flatMap(Object.entries).filter(([, ponto]) => ponto && ali(ponto)).sort(([, a], [, b]) => b.em - a.em);
  for (const [id, { servicos, ms, tv, dizONome }] of pontos) {
    if ((dizONome && tv === olhada.tv) || esperaResposta(quemVia, id)) continue;
    const t = await daLista(banco, id);
    const primeiro = t && oQueFalta(quemVia, t);
    if (primeiro) return { t, servicos, partes: filaDe(t, primeiro, ms), porque: "lugar", sinal: olhada.em, nele };
  }
  return null;
}
