/**
 * Os tópicos: os grupos que a pessoa faz com o que está na lista dela, como Desenho ou Sitcom. O título continua na lista geral e
 * pode estar em quantos ela quiser (README.md, Decisões do Rafael). Os nomes ficam nos ajustes, porque o tópico pode estar vazio, e
 * cada título guarda os dele.
 */

import { normalizar, umaLinha } from "./base.js";
import { NOMES_DOS_GENEROS } from "./generos.js";
import { editar, estado, lista, salvarAjustes } from "./nucleo.js";
import { MAIOR_TOPICO, estaNoTopico, mesmoTopico, topicosConferidos } from "./titulo.js";

/** Como se chama no dia a dia o gênero que o TMDB chama de outro jeito: o começo da palavra e o gênero. */
const NO_DIA_A_DIA = [["desenh", "Animação"], ["anim", "Animação"], ["cartoon", "Animação"], ["infan", "Família"], ["crianc", "Família"]];

/** Quando, em cada tópico, a pessoa olhou por último a lista toda para dizer o que é dele. */
const NO_CELULAR = "quero-ver:topicos";

function lerConferidos() {
  try {
    return JSON.parse(localStorage.getItem(NO_CELULAR)) || {};
  } catch {
    return {};
  }
}

/** Todos, na ordem em que foram criados. Vale também o que só um título conhece, que pode ter vindo de outro celular antes dos ajustes. */
export const osTopicos = () => topicosConferidos([...estado.ajustes.topicos, ...lista().flatMap((t) => t.topicos || [])]);

export const doTopico = (topico, titulos = lista()) => titulos.filter((t) => estaNoTopico(t, topico));

/** Cria o tópico e devolve o nome dele, que é o do que já existe quando é o mesmo; "" é que o nome não serve. */
export function criarTopico(nome) {
  const novo = umaLinha(nome, MAIOR_TOPICO);
  if (!novo) return "";
  const antes = osTopicos();
  const igual = antes.find((outro) => mesmoTopico(outro, novo));
  if (!igual) salvarAjustes({ topicos: [...antes, novo] });
  return igual || novo;
}

/** Põe um título da lista no tópico ou, com `entra` falso, tira. */
export function porNoTopico(id, topico, entra = true) {
  const { topicos = [] } = estado.titulos.get(id);
  editar(id, { topicos: entra ? [...topicos, topico] : topicos.filter((outro) => !mesmoTopico(outro, topico)) });
}

/** Troca os nomes dos tópicos, em cada título e nos ajustes. Devolve a função que desfaz. */
function trocarNomes(trocar) {
  const nosAjustes = osTopicos();
  const nosTitulos = lista().filter((t) => t.topicos).map(({ id, topicos }) => [id, topicos]);
  const guardar = (conforme) => {
    salvarAjustes({ topicos: conforme(nosAjustes) });
    for (const [id, topicos] of nosTitulos) {
      const novos = conforme(topicos);
      if (estado.titulos.has(id) && String(estado.titulos.get(id).topicos || []) !== String(novos)) editar(id, { topicos: novos });
    }
  };
  guardar(trocar);
  return () => guardar((topicos) => topicos);
}

/** Muda o nome; se outro tópico já se chama assim, os dois viram um. Devolve o nome que ficou, ou "" quando ele não serve. */
export function renomearTopico(antes, nome) {
  const novo = umaLinha(nome, MAIOR_TOPICO);
  if (!novo) return "";
  trocarNomes((topicos) => topicos.map((outro) => (mesmoTopico(outro, antes) ? novo : outro)));
  return osTopicos().find((outro) => mesmoTopico(outro, novo));
}

/** Os títulos dele continuam na lista. Devolve a função que desfaz. */
export const apagarTopico = (topico) => trocarNomes((topicos) => topicos.filter((outro) => !mesmoTopico(outro, topico)));

/** O que o nome de um tópico diz: os gêneros e o tipo. "Filmes de terror" são os filmes do gênero Terror. */
export function oQueDiz(topico) {
  const palavras = normalizar(topico).split(" ");
  const comeca = (inicio) => palavras.some((palavra) => palavra.startsWith(inicio));
  const generos = new Set(NO_DIA_A_DIA.filter(([inicio]) => comeca(inicio)).map(([, genero]) => genero));
  for (const genero of NOMES_DOS_GENEROS) if (comeca(normalizar(genero).split(" ")[0])) generos.add(genero);
  const tipos = [["filme", /^filmes?$/], ["serie", /^series?$/]].filter(([, dito]) => palavras.some((palavra) => dito.test(palavra))).map(([tipo]) => tipo);
  return { generos: [...generos], tipo: tipos.length === 1 ? tipos[0] : "" };
}

/** Destes títulos, os que parecem ser do tópico: os do gênero ou do tipo que ele diz e os que têm o nome dele no próprio nome. */
export function parecemDe(topico, titulos) {
  const { generos, tipo } = oQueDiz(topico);
  const nome = normalizar(topico);
  const peloQueDiz = (t) => (generos.length || tipo) && (!tipo || t.tipo === tipo) && (!generos.length || generos.some((g) => (t.generos || []).includes(g)));
  const peloNome = (t) => nome.length > 2 && [t.titulo, t.original].some((dele) => ` ${normalizar(dele)} `.includes(` ${nome} `));
  return titulos.filter((t) => peloQueDiz(t) || peloNome(t));
}

/** O que entrou na lista depois da última olhada da pessoa e parece ser do tópico, mas ainda não está nele. */
export function paraOTopico(topico) {
  const olhou = lerConferidos()[normalizar(topico)] || 0;
  return parecemDe(topico, lista()).filter((t) => !estaNoTopico(t, topico) && (t.adicionado || 0) > olhou);
}

/** Ela acabou de dizer o que é do tópico: o que ficou de fora não é sugerido de novo. */
export function conferiuTopico(topico) {
  try {
    localStorage.setItem(NO_CELULAR, JSON.stringify({ ...lerConferidos(), [normalizar(topico)]: Date.now() }));
  } catch {
    // Sem onde guardar, a sugestão só volta a aparecer.
  }
}
