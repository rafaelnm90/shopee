/**
 * O que a pessoa foi ver. Nenhum streaming conta a outro aplicativo o que está tocando nele; então o app guarda a hora do
 * toque no Abrir e, quando ela volta depois de dar o tempo do filme ou do episódio, sabe o que perguntar (README.md,
 * Decisões do Rafael).
 */

import { andamento, episodiosDe, mesmoEpisodio, quemViu } from "./episodios.js";
import { naLista, temporadaDe } from "./nucleo.js";

const NO_CELULAR = "quero-ver:vendo";
const UM_MINUTO = 60_000;
/** De quanto do tempo dele em diante o título conta como visto até o fim. */
const PARTE_VISTA = 0.8;
/** Depois de uma semana, a pergunta já não ajuda. */
const VALIDADE = 7 * 24 * 60 * UM_MINUTO;
/** O tempo de quem ninguém sabe quanto dura, em minutos. */
const TEMPO_COMUM = { filme: 100, serie: 40 };
/** Até quantos episódios seguidos o app imagina que a pessoa viu. */
const SEGUIDOS = 5;

function lerDoCelular() {
  try {
    return JSON.parse(localStorage.getItem(NO_CELULAR));
  } catch {
    return null;
  }
}

/** {t, episodio, em}: o título, o episódio da vez (só na série) e a hora do toque. */
let vendo = lerDoCelular();

function guardar(novo) {
  vendo = novo;
  try {
    if (novo) localStorage.setItem(NO_CELULAR, JSON.stringify(novo));
    else localStorage.removeItem(NO_CELULAR);
  } catch {
    // Sem onde guardar, vale enquanto o app estiver aberto.
  }
}

/** A pessoa tocou em Abrir. O que ela já viu, e a série de que não se sabem os episódios, não têm o que marcar depois. */
export function foiVer(titulo, agora = Date.now()) {
  const t = naLista(titulo) || titulo;
  const { proximo } = andamento(t);
  if (t.tipo === "serie" ? !proximo : t.estado === "visto") return;
  const jaDeuOTempo = paraPerguntar(agora);
  // Quem parou no meio e abriu o mesmo de novo segue contando do primeiro toque.
  if (!jaDeuOTempo && vendo?.t.id === t.id && mesmoEpisodio(vendo.episodio, proximo)) return;
  guardar({ t, episodio: proximo, em: agora });
}

export const esquecer = () => guardar(null);

/** Quantos destes tempos, em minutos, um depois do outro, couberam em `passou`: o último conta a partir dos 80% dele. */
export function quantosCouberam(tempos, passou) {
  let couberam = 0;
  for (const tempo of tempos) {
    if (passou < tempo * PARTE_VISTA) break;
    passou -= tempo;
    couberam++;
  }
  return couberam;
}

/** O que perguntar agora: {t, episodios}, com os episódios que deu tempo de ver (no filme, nenhum); null é que não há o quê. */
export function paraPerguntar(agora = Date.now()) {
  if (!vendo?.t) return null;
  const { episodio, em } = vendo;
  const t = naLista(vendo.t) || vendo.t;
  if (agora - em > VALIDADE || (episodio ? quemViu(t)(episodio) : t.estado === "visto")) {
    esquecer();
    return null;
  }
  const tempoDe = (e) => (e && temporadaDe(t, e.temporada)?.[e.episodio - 1]?.minutos) || t.duracao || TEMPO_COMUM[t.tipo];
  const passou = (agora - em) / UM_MINUTO;
  if (!episodio) return quantosCouberam([tempoDe()], passou) ? { t, episodios: [] } : null;
  const todos = episodiosDe(t);
  const daqui = todos.findIndex((e) => mesmoEpisodio(e, episodio));
  const seguidos = daqui < 0 ? [] : todos.slice(daqui, daqui + SEGUIDOS);
  const episodios = seguidos.slice(0, quantosCouberam(seguidos.map(tempoDe), passou));
  return episodios.length ? { t, episodios } : null;
}
