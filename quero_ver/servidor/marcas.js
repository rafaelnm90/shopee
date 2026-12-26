/** O que o ajudante marca sozinho na lista da pessoa, o aviso de cada marca e o Desfazer dele. */

import { comEpisodios, comoVisto, quemViu, sigla } from "../publico/js/episodios.js";
import { guardarItem, lerItem } from "./lista.js";
import { lerJson } from "./segredos.js";

const MARCAS_GUARDADAS = 10;

export const comNome = (t, parte) => (parte?.episodio ? `${t.titulo} ${sigla(t, parte)}` : t.titulo);

/** Marca como vista uma parte do que ela foi ver. Devolve o aviso para o celular, ou null se já estava marcada. */
async function marcar(banco, gaveta, t, parte, agora) {
  const id = `titulos/${t.id}`;
  const naLista = await lerItem(banco, id);
  const ficha = naLista || t;
  const episodio = parte.episodio && { temporada: parte.temporada, episodio: parte.episodio };
  if (episodio ? quemViu(ficha)(episodio) : ficha.estado === "visto") return null;
  const marcado = episodio ? comEpisodios(ficha, [episodio], true, agora) : comoVisto(ficha, agora);
  await guardarItem(banco, id, marcado, agora);
  const marcas = (await lerJson(gaveta, "marcas")) || [];
  // O número nunca se repete: o Desfazer de um aviso antigo, ainda na tela do celular, não pode mexer em outro título.
  const n = Math.max(agora, (marcas.at(-1)?.n || 0) + 1);
  await gaveta.guardar("marcas", JSON.stringify([...marcas, { n, id, episodio, entrou: !naLista }].slice(-MARCAS_GUARDADAS)));
  return {
    id: `marca-${n}`,
    titulo: marcado.estado === "visto" ? `${episodio ? `${ficha.titulo} acabou e` : ficha.titulo} foi para Já vi` : `${comNome(ficha, parte)} visto`,
    texto: "Marquei sozinho, pelo que passou na TV.",
    botoes: [["Desfazer", `desfazer-${n}`]],
    abrir: `#t-${t.id}`,
  };
}

/** Marca as `partes` de um título e devolve os avisos delas. */
export async function marcarAs(partes, banco, gaveta, t, agora) {
  const avisos = [];
  for (const parte of partes) avisos.push(await marcar(banco, gaveta, t, parte, agora));
  return avisos.filter(Boolean);
}

/** Tira uma das `marcas` do ajudante, e o título volta como estava. Devolve false se ela já não existe. */
export async function desmarcar(banco, gaveta, marcas, marca, agora) {
  if (!marca) return false;
  await gaveta.guardar("marcas", JSON.stringify(marcas.filter((m) => m !== marca)));
  const t = await lerItem(banco, marca.id);
  if (t) await guardarItem(banco, marca.id, marca.entrou ? null : marca.episodio ? comEpisodios(t, [marca.episodio], false, agora) : { ...t, estado: "quero", vistoEm: null }, agora);
  return true;
}
