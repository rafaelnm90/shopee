/**
 * O que o ajudante marca na lista da pessoa, o aviso de cada marca e o Desfazer dele. O que ninguém disse que era ela tem, no lugar, o Não
 * era eu, que tira tudo o que foi marcado na mesma `vez`: a hora em que ele achou aquilo na TV (perguntas.js). O aviso do que acabou de vez
 * pergunta também se ela gostou.
 */

import { comEpisodios, comoVisto, emFrase, oEpisodio, quemViu, sigla } from "../publico/js/episodios.js";
import { GOSTOU, NAO_GOSTOU } from "../publico/js/gosto.js";
import { guardarItem, lerItem } from "./lista.js";
import { lerJson } from "./segredos.js";

const MARCAS_GUARDADAS = 40;
/** O que cada botão do aviso diz do título. */
export const DO_GOSTO = { gostei: GOSTOU, naogostei: NAO_GOSTOU };

export const comNome = (t, parte) => (parte?.episodio ? `${t.titulo} ${sigla(t, parte)}` : t.titulo);

/** Destas partes de um título, as que a lista ainda não dá como vistas. */
export function porVer(t, partes) {
  const viu = quemViu(t);
  return partes.filter((p) => !viu(p));
}

export const naoEraEu = (vez) => ["Não era eu", `nao-${vez}`];

/**
 * Marca como vistas as `partes` de um título. Devolve o aviso para o celular, numa lista: um Desfazer para todas, ou nenhum aviso se já
 * estavam marcadas. O último é o `vendo` de onde elas vêm, se for dele que se marca sozinho.
 */
export async function marcar(banco, gaveta, t, partes, agora, { presumo, emendou, em: vez, peloRelogio } = {}) {
  if (!partes.length) return [];
  const id = `titulos/${t.id}`;
  const naLista = await lerItem(banco, id);
  const ficha = naLista || t;
  const novas = porVer(ficha, partes);
  if (!novas.length) return [];
  const episodios = novas.filter((p) => p.episodio).map(oEpisodio);
  const marcado = episodios.length ? comEpisodios(ficha, episodios, true, agora) : comoVisto(ficha, agora);
  await guardarItem(banco, id, marcado, agora);
  const marcas = (await lerJson(gaveta, "marcas")) || [];
  // O número nunca se repete: o Desfazer de um aviso antigo, ainda na tela do celular, não pode mexer em outro título.
  const n = Math.max(agora, (marcas.at(-1)?.n || 0) + 1);
  const destas = (episodios.length ? episodios : [undefined]).map((episodio) => ({ n, id, episodio, entrou: !naLista, ...((presumo || emendou) && { vez }) }));
  await gaveta.guardar("marcas", JSON.stringify([...marcas, ...destas].slice(-MARCAS_GUARDADAS)));
  const perguntar = marcado.estado === "visto" && !marcado.gostou;
  return [{
    id: `marca-${n}`,
    titulo: marcado.estado === "visto" ? `${episodios.length ? `${ficha.titulo} acabou e` : ficha.titulo} foi para Já vi` : `${ficha.titulo} ${emFrase(ficha, novas)} ${novas.length > 1 ? "vistos" : "visto"}`,
    texto: peloRelogio ? "Marquei pelo relógio: esta TV não me conta se está em pausa. Se ainda não acabou, desfaça aqui." : "Marquei sozinho, pelo que passou na TV.",
    botoes: [presumo ? naoEraEu(vez) : ["Desfazer", `desfazer-${n}`], ...(perguntar ? [["Gostei", `gostei-${n}`], ["Não gostei", `naogostei-${n}`]] : [])],
    abrir: `#t-${t.id}`,
  }];
}

/** Guarda o que ela achou do título da marca `n`, dito no aviso dela. */
export async function dizerSeGostou(banco, gaveta, n, disse, agora) {
  const marca = ((await lerJson(gaveta, "marcas")) || []).find((m) => m.n === n);
  const t = marca && (await lerItem(banco, marca.id));
  if (t) await guardarItem(banco, marca.id, { ...t, gostou: disse }, agora);
}

/** Tira da lista o que estas `marcas` do ajudante puseram nela, e o título volta como estava. As que `saem` são de um título só. */
export async function desmarcar(banco, gaveta, marcas, saem, agora) {
  if (!saem.length) return;
  const [{ id, entrou }] = saem;
  await gaveta.guardar("marcas", JSON.stringify(marcas.filter((m) => !saem.includes(m))));
  const t = await lerItem(banco, id);
  if (!t) return;
  const episodios = saem.map((m) => m.episodio).filter(Boolean);
  const resto = episodios.length ? comEpisodios(t, episodios, false, agora) : { ...t, estado: "quero", vistoEm: null };
  await guardarItem(banco, id, entrou && !resto.vistos ? null : resto, agora);
}
