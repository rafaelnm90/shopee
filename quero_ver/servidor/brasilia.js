/** As horas como quem usa o app as lê: o relógio do Worker conta em UTC, e a pessoa está em Brasília. */

const FUSO = -3 * 60 * 60_000;
const UM_DIA = 24 * 60 * 60_000;

/** A data em que os campos em UTC (getUTCHours, toISOString) dizem o dia e a hora de Brasília. */
export const emBrasilia = (ms) => new Date(ms + FUSO);

const oDia = (ms) => emBrasilia(ms).toISOString().slice(0, 10);

/** "hoje", "ontem" ou "24/12". */
function dia(ms, agora) {
  const [, mes, numero] = oDia(ms).split("-");
  return oDia(ms) === oDia(agora) ? "hoje" : oDia(ms) === oDia(agora - UM_DIA) ? "ontem" : `${numero}/${mes}`;
}

/** A hora com o "às" ou o "das" na frente, que na uma é "à" e "da": "às 22h35", "à 1h". */
function hora(ms, [umas, uma]) {
  const [horas, minutos] = emBrasilia(ms).toISOString().slice(11, 16).split(":");
  return `${Number(horas) === 1 ? uma : umas} ${Number(horas)}h${minutos === "00" ? "" : minutos}`;
}

/** De quando a quando algo passou, no meio de uma frase: "das 21h05 às 22h58", "ontem, das 21h às 22h" ou "de ontem, às 23h, até hoje, à 1h20". */
export function deQuandoAQuando(de, ate, agora) {
  const as = ["às", "à"];
  if (oDia(de) !== oDia(ate)) return `de ${dia(de, agora)}, ${hora(de, as)}, até ${dia(ate, agora)}, ${hora(ate, as)}`;
  const quando = dia(ate, agora);
  return `${{ hoje: "", ontem: "ontem, " }[quando] ?? `em ${quando}, `}${hora(de, ["das", "da"])} ${hora(ate, as)}`;
}
