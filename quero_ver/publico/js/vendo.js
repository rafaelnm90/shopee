/**
 * O que a pessoa foi ver. Nenhum streaming conta a outro aplicativo o que está tocando nele; então o app guarda a hora em que
 * ela tocou em Abrir, ou disse que ia ver na TV, e as horas em que cada parte acaba. Daí saem o aviso no celular (avisos.js) e
 * a pergunta de quando ela volta ao app (README.md, Decisões do Rafael).
 */

import { avisarNoFim, avisosAgora, cancelarAvisos, ligarAvisos } from "./avisos.js";
import { andamento, episodiosDe, mesmoEpisodio, quemViu } from "./episodios.js";
import { mudou, naLista, temporadaDe } from "./nucleo.js";

const NO_CELULAR = "quero-ver:vendo";
const UM_MINUTO = 60_000;
/** De quanto do tempo dele em diante o título conta como visto até o fim. */
const PARTE_VISTA = 0.8;
/** Depois de uma semana, a pergunta já não ajuda. */
const VALIDADE = 7 * 24 * 60 * UM_MINUTO;
/** O tempo de quem ninguém sabe quanto dura, em minutos. */
const TEMPO_COMUM = { filme: 100, serie: 40 };
/** Nos de graça, os intervalos esticam o filme, uns 9 minutos a cada hora. Sem isso, a pergunta chegaria no meio do final dele. */
const COM_INTERVALOS = 1.15;
/** Até quantos episódios seguidos o app imagina que a pessoa viu. */
const SEGUIDOS = 5;

function lerDoCelular() {
  try {
    const guardado = JSON.parse(localStorage.getItem(NO_CELULAR));
    return guardado?.partes ? guardado : null;
  } catch {
    return null;
  }
}

/**
 * {t, em, partes, feitas, soNoAviso}: o título, a hora do toque, as partes na ordem ({de, ate}, e na série também o episódio de
 * cada uma), quantas já têm resposta e se quem pergunta pelas outras é só o aviso do celular.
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

/** As horas em que o filme, ou cada episódio a partir de `episodio`, começa e acaba. */
function partesDe(t, episodio, em, deGraca) {
  const todos = episodio ? episodiosDe(t) : [{}];
  const daqui = Math.max(0, todos.findIndex((e) => mesmoEpisodio(e, episodio)));
  let ate = em;
  return todos.slice(daqui, daqui + SEGUIDOS).map((e) => {
    const minutos = (e.episodio && temporadaDe(t, e.temporada)?.[e.episodio - 1]?.minutos) || t.duracao || TEMPO_COMUM[t.tipo];
    const de = ate;
    ate += Math.round(minutos * UM_MINUTO * (deGraca ? COM_INTERVALOS : 1));
    return { ...e, de, ate };
  });
}

/** Se há o que marcar depois. Não há no que a pessoa já viu, nem na série de que não se sabem os episódios. */
export const temOQueVer = (t) => (t.tipo === "serie" ? Boolean(andamento(t).proximo) : t.estado !== "visto");

/** A pessoa tocou em Abrir, num streaming `deGraca` ou num que ela assina, ou disse que vai ver na TV. */
export function foiVer(titulo, { deGraca = false, agora = Date.now() } = {}) {
  const t = naLista(titulo) || titulo;
  if (!temOQueVer(t)) return;
  const { proximo } = andamento(t);
  const daVez = vendo?.partes[vendo.feitas];
  // Quem parou no meio e abriu o mesmo de novo segue contando do primeiro toque.
  if (vendo?.t.id === t.id && mesmoEpisodio(daVez, proximo) && !deuOTempo(daVez, agora)) return;
  guardar({ t, em: agora, partes: partesDe(t, proximo, agora, deGraca), feitas: 0 });
  avisarNoFim(vendo);
}

/** Não há mais o que perguntar, nem aqui nem no aviso do celular. */
export function esquecer() {
  if (!vendo) return;
  guardar(null);
  cancelarAvisos();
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

/** A parte que a pessoa está vendo deste título agora; null é que ela não foi ver, ou que o tempo já acabou. */
export function vendoEste(t, agora = Date.now()) {
  if (!vendo || oTitulo().id !== t.id) return null;
  return vendo.partes.slice(vendo.feitas).find((p) => p.ate > agora) || null;
}

/** O que perguntar agora: {t, episodios}, com os episódios que deu tempo de ver (no filme, nenhum); null é que não há o quê. */
export function paraPerguntar(agora = Date.now()) {
  if (!vendo) return null;
  const t = oTitulo();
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
  if (vendo?.em !== em) return null;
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
