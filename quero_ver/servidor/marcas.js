/** O que o ajudante marca na lista da pessoa, o aviso de cada marca e o Desfazer dele. */

import { comEpisodios, comoVisto, episodiosDe, mesmoEpisodio, quemViu, sigla } from "../publico/js/episodios.js";
import { guardarItem, lerItem } from "./lista.js";
import { lerJson } from "./segredos.js";

const MARCAS_GUARDADAS = 40;

export const comNome = (t, parte) => (parte?.episodio ? `${t.titulo} ${sigla(t, parte)}` : t.titulo);

/** Os episódios numa frase: "T1 E4", "T1 E4 e T1 E5", "T1 E4 a T1 E8" ou, quando não são seguidos, um por um. */
export function quais(t, partes) {
  const todos = episodiosDe(t);
  const lugares = partes.map((p) => todos.findIndex((e) => mesmoEpisodio(e, p)));
  const nomes = partes.map((p) => sigla(t, p));
  if (nomes.length > 2 && lugares.every((lugar, i) => lugar === lugares[0] + i)) return `${nomes[0]} a ${nomes.at(-1)}`;
  return [nomes.slice(0, -1).join(", "), nomes.at(-1)].filter(Boolean).join(" e ");
}

/** Destas partes de um título, as que a lista ainda não dá como vistas. */
export function porVer(t, partes) {
  const viu = quemViu(t);
  return partes.filter((p) => !viu(p));
}

/** Marca como vistas as `partes` de um título. Devolve o aviso para o celular, numa lista: um Desfazer para todas, ou nenhum aviso se já estavam marcadas. */
export async function marcar(banco, gaveta, t, partes, agora) {
  if (!partes.length) return [];
  const id = `titulos/${t.id}`;
  const naLista = await lerItem(banco, id);
  const ficha = naLista || t;
  const novas = porVer(ficha, partes);
  if (!novas.length) return [];
  const episodios = novas.filter((p) => p.episodio).map(({ temporada, episodio }) => ({ temporada, episodio }));
  const marcado = episodios.length ? comEpisodios(ficha, episodios, true, agora) : comoVisto(ficha, agora);
  await guardarItem(banco, id, marcado, agora);
  const marcas = (await lerJson(gaveta, "marcas")) || [];
  // O número nunca se repete: o Desfazer de um aviso antigo, ainda na tela do celular, não pode mexer em outro título.
  const n = Math.max(agora, (marcas.at(-1)?.n || 0) + 1);
  const destas = (episodios.length ? episodios : [undefined]).map((episodio) => ({ n, id, episodio, entrou: !naLista }));
  await gaveta.guardar("marcas", JSON.stringify([...marcas, ...destas].slice(-MARCAS_GUARDADAS)));
  return [{
    id: `marca-${n}`,
    titulo: marcado.estado === "visto" ? `${episodios.length ? `${ficha.titulo} acabou e` : ficha.titulo} foi para Já vi` : `${ficha.titulo} ${quais(ficha, novas)} ${novas.length > 1 ? "vistos" : "visto"}`,
    texto: "Marquei sozinho, pelo que passou na TV.",
    botoes: [["Desfazer", `desfazer-${n}`]],
    abrir: `#t-${t.id}`,
  }];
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
