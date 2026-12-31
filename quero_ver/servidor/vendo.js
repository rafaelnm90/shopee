/**
 * O `vendo` da gaveta dos segredos (ajudante.js): se ainda está em andamento, como ele se guarda e como acaba. Serve ao título que
 * a pessoa foi ver e a cada episódio da mistura (mistura.js).
 */

import { duracao as emHoras } from "../publico/js/base.js";
import { UM_MINUTO, largar } from "./contagem.js";
import { marcar } from "./marcas.js";
import { calar, encerrar, ficouNele, guardarQuemVia, lerQuemVia } from "./quem_via.js";

/** Um tempo em palavras: "12 min", "1h05". */
export const minutos = (ms) => emHoras(Math.round(ms / UM_MINUTO)) || "1 min";
/** Quanto de um tempo já passou, em palavras. */
export const quanto = (passou, total) => (passou < UM_MINUTO ? "Começou agora" : `${minutos(passou)} de ${minutos(total)}`);

export const emAndamento = (vendo) => Boolean(vendo) && !vendo.fim;

/** Se a TV está no que se acompanha, ou chegando: o episódio da mistura que ela acabou de receber ainda vai aparecer nela. */
export const estaNela = ({ certo, certoEm, entregue }) => Boolean(certo || (entregue && !certoEm));

export async function guardarOsDois(gaveta, vendo, quemVia) {
  await gaveta.guardar("vendo", JSON.stringify(vendo));
  await guardarQuemVia(gaveta, quemVia);
}

/** Esta vez na TV acabou: do que faltava só o fim, ela já tinha visto. Devolve os avisos do que foi marcado. */
export async function acabar(banco, gaveta, quemVia, vendo, agora) {
  const avisos = await marcar(banco, gaveta, vendo.t, largar(vendo), agora, vendo);
  encerrar(quemVia, vendo);
  return avisos;
}

/**
 * Ela mandou parar. A hora fica na gaveta, para se saber quanto ela esperou por uma TV que não respondeu. Com o `calado`, a TV continua
 * no mesmo, e ele não recomeça sozinho.
 */
export async function pararEste(gaveta, vendo, agora, calado) {
  const quemVia = await lerQuemVia(gaveta, agora);
  if (emAndamento(vendo)) encerrar(quemVia, vendo);
  if (calado) naoSeguir(quemVia, vendo, agora);
  Object.assign(vendo, { fim: "acabou", paradoEm: agora });
  await guardarOsDois(gaveta, vendo, quemVia);
}

/** A TV continua no que ela mandou parar, e ninguém pergunta se é ela. Do streaming fica só o tempo, para ela dizer depois o que viu. */
export function naoSeguir(quemVia, { t, tv, aberto, peloNome, servicos }, agora) {
  calar(quemVia, tv, t.id, agora);
  const lugar = servicos.find(({ s }) => s === aberto);
  if (lugar && !peloNome) ficouNele(quemVia, { tv, em: agora }, lugar);
}
