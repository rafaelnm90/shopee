/** Filtro, ordem e sorteio da lista. Funções puras: recebem a lista e devolvem outra, sem tocar na tela. */

import { normalizar } from "./base.js";
import { semRepetir } from "./servicos.js";

/** Onde dá para ver sem pagar à parte (assinatura ou grátis), os streamings da pessoa primeiro. */
export function ondeVer(t, meus = []) {
  const todos = semRepetir([...(t.onde?.assinatura || []), ...(t.onde?.gratis || [])]);
  return [...todos.filter((s) => meus.includes(s.s)), ...todos.filter((s) => !meus.includes(s.s))];
}

const estaNosMeus = (t, meus) => ondeVer(t).some((s) => meus.includes(s.s));

/**
 * `filtro`: {estado, tipo, genero, servico, ate, texto}, tudo opcional. O servico pode ser um id ou "meus"; o `ate` é o
 * tempo máximo em minutos (o do episódio, em série), e o título sem duração conhecida fica de fora dele.
 */
export function filtrar(titulos, filtro, meus = []) {
  const texto = normalizar(filtro.texto);
  return titulos.filter((t) => {
    if (filtro.estado && t.estado !== filtro.estado) return false;
    if (filtro.tipo && filtro.tipo !== "tudo" && t.tipo !== filtro.tipo) return false;
    if (filtro.genero && !(t.generos || []).includes(filtro.genero)) return false;
    if (filtro.servico === "meus" && !estaNosMeus(t, meus)) return false;
    if (filtro.servico && filtro.servico !== "meus" && !ondeVer(t).some((s) => s.s === filtro.servico)) return false;
    if (filtro.ate && !(t.duracao && t.duracao <= filtro.ate)) return false;
    if (texto && !normalizar(`${t.titulo} ${t.original || ""}`).includes(texto)) return false;
    return true;
  });
}

const porNome = (a, b) => a.titulo.localeCompare(b.titulo, "pt-BR", { sensitivity: "base", numeric: true });
const maiorPrimeiro = (campo) => (a, b) => (b[campo] || 0) - (a[campo] || 0) || porNome(a, b);

export const ORDENS_DA_LISTA = {
  recentes: { nome: "Adicionados por último", comparar: maiorPrimeiro("adicionado") },
  nome: { nome: "Ordem alfabética", comparar: porNome },
  nota: { nome: "Melhor nota", comparar: maiorPrimeiro("nota") },
  ano: { nome: "Mais novos", comparar: maiorPrimeiro("ano") },
  curtos: { nome: "Mais curtos", comparar: (a, b) => (a.duracao || 9999) - (b.duracao || 9999) || porNome(a, b) },
};

export const ordenar = (titulos, ordem) => [...titulos].sort((ORDENS_DA_LISTA[ordem] || ORDENS_DA_LISTA.recentes).comparar);

export function contar(titulos) {
  const series = titulos.filter((t) => t.tipo === "serie").length;
  return { filmes: titulos.length - series, series };
}

/** Os streamings e os gêneros que aparecem na lista, do mais comum ao mais raro, para os filtros só oferecerem o que existe. */
export function oQueTemNaLista(titulos) {
  const servicos = new Map();
  const generos = new Map();
  for (const t of titulos) {
    for (const s of ondeVer(t)) servicos.set(s.s, { id: s.s, nome: s.nome, quantos: (servicos.get(s.s)?.quantos || 0) + 1 });
    for (const g of t.generos || []) generos.set(g, (generos.get(g) || 0) + 1);
  }
  return {
    servicos: [...servicos.values()].sort((a, b) => b.quantos - a.quantos || a.nome.localeCompare(b.nome)),
    generos: [...generos].sort((a, b) => a[0].localeCompare(b[0], "pt-BR")).map(([nome]) => nome),
  };
}

/**
 * Tira um título ao acaso sem repetir: os que já saíram (`sairam`, um Set que este sorteio atualiza) só voltam depois
 * que todos passaram, e mesmo aí nunca o último duas vezes seguidas.
 */
export function sortear(titulos, sairam, sorte = Math.random) {
  if (!titulos.length) return null;
  let livres = titulos.filter((t) => !sairam.has(t.id));
  if (!livres.length) {
    const ultimo = [...sairam].at(-1);
    for (const t of titulos) sairam.delete(t.id);
    livres = titulos.length > 1 ? titulos.filter((t) => t.id !== ultimo) : titulos;
  }
  const escolhido = livres[Math.floor(sorte() * livres.length)];
  sairam.add(escolhido.id);
  return escolhido;
}

/**
 * Os cartazes que correm no sorteio: `antes` deles, o escolhido e `depois` deles. Ninguém repete quem está perto; com
 * dois ou três títulos na lista, eles se revezam.
 */
export function cartazesDaFita(titulos, escolhido, antes, depois, sorte = Math.random) {
  const perto = Math.min(4, titulos.length - 1);
  const fita = [escolhido];
  const encher = (quantos) => {
    for (let i = 0; i < quantos; i++) {
      const vizinhos = perto > 0 ? fita.slice(-perto).map((t) => t.id) : [];
      const podem = titulos.filter((t) => !vizinhos.includes(t.id));
      fita.push(podem[Math.floor(sorte() * podem.length)]);
    }
  };
  // Do escolhido para fora, dos dois lados: é nele que a fita para, e é ali que a repetição apareceria.
  encher(antes);
  fita.reverse();
  encher(depois);
  return fita;
}
