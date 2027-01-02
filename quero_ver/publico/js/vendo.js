/**
 * O que a pessoa foi ver. Nenhum streaming conta a outro aplicativo o que está tocando nele; então o app guarda a hora em que
 * ela tocou em Abrir, ou disse que ia ver na TV, e as horas em que cada parte acaba. Daí saem o aviso no celular (avisos.js) e
 * a pergunta de quando ela volta ao app (README.md, Decisões do Rafael). Na TV, com o ajudante ligado, quem sabe se ela viu é
 * ele (ajudante.js), e o app só pergunta pelo que ele perdeu.
 */

import { acompanharNaTv, comoVaiOToque, conferirAjudante, misturarNaTv, naTvAgora, ondeNaTv, pararNaTv, responder, temAjudante, trocarNaTv } from "./ajudante.js";
import { avisarNoFim, avisosAgora, cancelarAvisos, ligarAvisos } from "./avisos.js";
import { COM_INTERVALOS, MAIS_SEGUIDOS, PARTE_VISTA, TEMPO_COMUM, andamento, episodiosDe, mesmoEpisodio, quemViu } from "./episodios.js";
import { ondeDeGraca } from "./filtros.js";
import { mudou, naLista, temporadaDe } from "./nucleo.js";

const NO_CELULAR = "quero-ver:vendo";
const UM_MINUTO = 60_000;
/** Depois de uma semana, a pergunta já não ajuda. */
const VALIDADE = 7 * 24 * 60 * UM_MINUTO;
/** Por quanto tempo o app imagina que a pessoa emendou um episódio no outro: cinco de 50 minutos ou vinte e dois de 11. */
const EMENDADOS = 4 * 60 * UM_MINUTO;

function lerDoCelular() {
  try {
    const guardado = JSON.parse(localStorage.getItem(NO_CELULAR));
    return guardado?.partes ? guardado : null;
  } catch {
    return null;
  }
}

/**
 * {t, em, partes, deGraca, feitas, soNoAviso, comAjudante}: o título, a hora do toque, as partes na ordem ({de, ate}, na série também
 * o episódio de cada uma e, onde há intervalos, o tempo dela sem eles, `semIntervalos`), se há intervalos no meio, quantas já têm
 * resposta, se quem pergunta pelas outras é só o aviso do celular e se o ajudante está olhando a TV.
 */
let vendo = lerDoCelular();

function guardar(novo) {
  vendo = novo;
  try {
    if (novo) localStorage.setItem(NO_CELULAR, JSON.stringify(novo));
    else localStorage.removeItem(NO_CELULAR);
  } catch {
    // Sem onde guardar, vale enquanto o app estiver aberto.
  }
  mudou();
}

const oTitulo = () => naLista(vendo.t) || vendo.t;
const deuOTempo = ({ de, ate }, agora) => agora >= de + (ate - de) * PARTE_VISTA;

/**
 * Quanto dura, em ms, o filme ou o `episodio` da série, com os intervalos de onde ele é de graça: sem eles, a pergunta chegaria no meio
 * do final.
 */
export function tempoDe(t, episodio, deGraca) {
  const minutos = (episodio && temporadaDe(t, episodio.temporada)?.[episodio.episodio - 1]?.minutos) || t.duracao || TEMPO_COMUM[t.tipo];
  return Math.round(minutos * UM_MINUTO * (deGraca ? COM_INTERVALOS : 1));
}

/** Onde há intervalos, também o tempo só do vídeo, {semIntervalos}: a TV que diz em que ponto está não conta os comerciais. */
export const soDoVideo = (t, episodio, deGraca) => (deGraca ? { semIntervalos: tempoDe(t, episodio) } : null);

/** As horas em que o filme, ou cada episódio a partir de `episodio`, começa e acaba. O que o streaming emenda num solto também é solto. */
function partesDe(t, episodio, em, deGraca) {
  const todos = episodio ? episodiosDe(t) : [{}];
  const daqui = Math.max(0, todos.findIndex((e) => mesmoEpisodio(e, episodio)));
  const partes = [];
  for (const e of todos.slice(daqui, daqui + MAIS_SEGUIDOS)) {
    const de = partes.at(-1)?.ate ?? em;
    if (de - em >= EMENDADOS) break;
    const este = episodio && e;
    partes.push({ ...e, ...(episodio?.solto && { solto: true }), de, ate: de + tempoDe(t, este, deGraca), ...soDoVideo(t, este, deGraca) });
  }
  return partes;
}

/** Se há o que marcar depois. Não há no que a pessoa já viu, nem na série de que não se sabem os episódios. */
export const temOQueVer = (t) => (t.tipo === "serie" ? Boolean(andamento(t).proximo) : t.estado !== "visto");

/** A pessoa tocou em Abrir, num streaming `deGraca` ou num que ela assina, para ver o `episodio` ou, sem ele, o próximo dela. */
export function foiVer(titulo, { episodio, deGraca = false, agora = Date.now() } = {}) {
  const t = naLista(titulo) || titulo;
  if (!temOQueVer(t)) return;
  // Ela desistiu da TV e abriu aqui: nenhuma TV toma para si, depois, o que já está sendo visto no celular.
  const naTv = naTvAgora();
  if (vendo?.comAjudante && !naTv?.comecou) esquecer();
  else if (naTv?.mistura && !naTv.comecou) pararNaTv();
  const este = episodio || andamento(t).proximo;
  const daVez = vendo?.partes[vendo.feitas];
  // Quem parou no meio e abriu o mesmo de novo segue contando do primeiro toque.
  if (vendo?.t.id === t.id && mesmoEpisodio(daVez, este) && !deuOTempo(daVez, agora)) return;
  guardar({ t, em: agora, partes: partesDe(t, este, agora, deGraca), deGraca, feitas: 0 });
  avisarNoFim(vendo);
}

/**
 * Ela disse que vai ver na TV. O ajudante, se houver, conta o tempo de verdade, e cada toque começa de novo; com o `abrir`
 * (abrir_na_tv.js), uma TV também o abre. Quem já estava vendo diz o `episodio`, quanto já viu dele, `ja`, em ms, e em que streaming
 * aberto, o `n` do abertoNaTv.
 */
export function foiVerNaTv(titulo, { episodio, ja = 0, n, abrir, agora = Date.now() } = {}) {
  if (!temAjudante()) return foiVer(titulo, { episodio, agora });
  const t = naLista(titulo) || titulo;
  const osDeGraca = ondeDeGraca(t).map((s) => s.s);
  const lugares = ondeNaTv(t);
  const deGraca = lugares.length > 0 && lugares.every(({ s }) => osDeGraca.includes(s));
  guardar({ t, em: agora, partes: partesDe(t, episodio || andamento(t).proximo, agora - ja, deGraca), deGraca, feitas: 0, comAjudante: true });
  avisarNoFim(vendo);
  acompanharNaTv({ ...vendo, n, ja, abrir });
}

/** Ela pediu uma mistura na TV, {topico, t, fila} (misturarNaTv), no lugar do que estivesse vendo nela: o de antes, o servidor encerra. */
export function misturar(mistura, agora = Date.now()) {
  if (vendo?.comAjudante) {
    guardar(null);
    cancelarAvisos();
  }
  return misturarNaTv({ em: agora, ...mistura });
}

/**
 * O app imagina que a pessoa vê o episódio seguinte dela, e ela diz em qual está: a conta passa a ser dele e dos que vêm depois, com o
 * tempo que já passou ou, se ela disser quanto já viu, em ms, com o `ja`.
 */
export function trocarEpisodio(titulo, episodio, { ja, agora = Date.now() } = {}) {
  const t = naLista(titulo) || titulo;
  const daqui = vendo && oTitulo().id === t.id ? vendo : null;
  const comecou = ja === undefined ? vendoEste(t, agora)?.de : agora - ja;
  const partes = partesDe(t, episodio, comecou ?? agora, daqui?.deGraca);
  if (naTvAgora()?.id === t.id || daqui?.comAjudante) trocarNaTv(t, partes, ja);
  if (daqui) {
    guardar({ ...daqui, partes, feitas: 0, soNoAviso: false });
    avisarNoFim(vendo);
  }
  conferirNaTv();
}

/** Não há mais o que perguntar, nem aqui, nem no aviso do celular, nem pelo ajudante. */
export function esquecer() {
  if (!vendo) return;
  if (vendo.comAjudante) pararNaTv(vendo.t.id);
  guardar(null);
  cancelarAvisos();
}

/** O Cancelar da ficha: também do que o ajudante achou sozinho na TV, e da mistura inteira, que já pode estar noutro título. */
export function cancelar(t) {
  if (vendo && oTitulo().id === t.id) esquecer();
  const naTv = naTvAgora();
  if (naTv?.id === t.id) pararNaTv(naTv.mistura ? undefined : t.id);
}

/** Ao abrir o app e a cada volta a ele, pergunta como vai na TV. */
export const conferirNaTv = () => conferirAjudante(vendo?.comAjudante ? vendo.em : undefined);

/** A resposta dela a uma pergunta sobre a TV (ajudante.js), e como ficou depois. */
export function responderDaTv(resposta) {
  responder(resposta);
  mudou();
  conferirNaTv();
}

/** O Ainda não na pergunta do app: a de antes do fim volta no aviso do celular, quando acabar mesmo. */
export function aindaNao(agora = Date.now()) {
  if (avisosAgora() === "ligados" && vendo?.partes[vendo.feitas].ate > agora) guardar({ ...vendo, soNoAviso: true });
  else esquecer();
}

/** Liga os avisos, também para o que a pessoa já está vendo. */
export async function perguntarPeloCelular() {
  await ligarAvisos();
  if (vendo?.partes.at(-1).ate > Date.now()) avisarNoFim(vendo);
}

/** A parte que a pessoa está vendo deste título agora, e se é a `ultima`; null é que ela não foi ver, ou que o tempo já acabou. */
export function vendoEste(t, agora = Date.now()) {
  if (!vendo || oTitulo().id !== t.id) return null;
  const parte = vendo.partes.slice(vendo.feitas).find((p) => p.ate > agora);
  return parte ? { ...parte, ultima: parte === vendo.partes.at(-1) } : null;
}

/** O que perguntar agora: {t, episodios}, com os episódios que deu tempo de ver (no filme, nenhum); null é que não há o quê. */
export function paraPerguntar(agora = Date.now()) {
  if (!vendo) return null;
  const t = oTitulo();
  if (vendo.comAjudante) {
    const situacao = comoVaiOToque(vendo.em);
    if (situacao === "acabou") guardar(null);
    if (situacao !== "perdeu") return null;
    // O ajudante que se perdeu no meio já marcou os primeiros: a pergunta é dos outros.
    const jaMarcados = vendo.partes.findIndex((p) => !p.episodio || !quemViu(t)(p));
    if (jaMarcados > vendo.feitas) guardar({ ...vendo, feitas: jaMarcados });
  }
  const abertas = vendo.partes.slice(vendo.feitas);
  if (agora - vendo.em > VALIDADE || (abertas[0].episodio ? quemViu(t)(abertas[0]) : t.estado === "visto")) {
    esquecer();
    return null;
  }
  const couberam = abertas.filter((p) => deuOTempo(p, agora));
  return couberam.length && !vendo.soNoAviso ? { t, episodios: couberam.filter((p) => p.episodio) } : null;
}

/**
 * O toque num aviso: o Vi, o Ainda não, ou o toque nele mesmo, que abre o app para responder aqui. Devolve o que a pessoa disse
 * que viu, {t, episodios}, ou null.
 */
export function respondeuNoAviso({ acao, em, desde, feitas }) {
  // O aviso pode ser de antes, ou de episódio novo, que não é resposta a nada que ela foi ver.
  if (!vendo || vendo.em !== em) return null;
  if (acao === "vi") {
    const visto = { t: oTitulo(), episodios: vendo.partes.slice(desde, feitas).filter((p) => p.episodio) };
    // Quem vê vários seguidos é perguntado de novo no fim do próximo, mas só no aviso: aqui, quem parou neste não acha pergunta.
    guardar(feitas < vendo.partes.length ? { ...vendo, feitas, soNoAviso: true } : null);
    return visto;
  }
  if (acao === "nao") esquecer();
  else guardar({ ...vendo, soNoAviso: false });
  return null;
}
