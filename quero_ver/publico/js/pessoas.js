/**
 * Quem faz os filmes: de quem é o nome que a pessoa escreve na lupa e quais são os trabalhos dele, do mais visto ao menos visto (README.md,
 * Decisões do Rafael, 02/01/2027). Lê o que o TMDB responde na busca e na página de cada um. Funções puras.
 */

import { maiuscula, normalizar } from "./base.js";
import { naoSeLe } from "./em_portugues.js";

/**
 * A fama de alguém é a do trabalho dele que mais gente avaliou no TMDB. Com esta, ele é conhecido. Quem tem menos só aparece pelo nome
 * inteiro, e nem assim com menos do que a outra: um nome qualquer sempre é também o de um figurante.
 */
const CONHECIDO = 300;
const ALGUEM = 10;
/**
 * Para o que também é nome de um título conhecido, só se oferece alguém que as pessoas andam procurando, pela conta do TMDB: o figurante de
 * sobrenome Duna não interessa a quem escreve "Duna", e o Elvis Presley, a quem escreve "Elvis", sim.
 */
const PROCURADO = 1;
const FAMA_DO_PROCURADO = 100;
/** Quantos podem ser oferecidos para o que ela escreveu. */
const MAIS_PESSOAS = 5;
/** Com menos episódios do que isto, foi só uma visita: o filme é "com" ele, a série não. */
const POUCOS_EPISODIOS = 3;

/** "Filmes do Tarantino", "séries com Wagner Moura": o começo diz o tipo, e o resto, de quem. */
const PEDIDO = /^(?:(?:tod[oa]s )?[oa]s )?(filme|serie)s?(?: dirigid[oa]s?)? (?:d[aeo]s?|com|por|pel[oa]) (?:[oa] )?(.+)$/;
/** O papel de quem aparece como ele mesmo e o das cenas de arquivo: entrevista e premiação não são trabalho dele. */
const ELE_MESMO = /^(self|himself|herself|themsel(f|ves)|ele mesmo|ela mesma|si mesm[oa])\b/i;
const DE_ARQUIVO = /archive (footage|sound)|imagens de arquivo/i;

const junto = (nome) => normalizar(nome).replaceAll(" ", "");
const nomeProprio = (texto) => texto.trim().split(/\s+/).map(maiuscula).join(" ");

/** O que ela escreveu, sem o "filmes do": {nome, tipo}, com o tipo vazio quando ela não diz. */
export function quemEla(texto) {
  const [, tipo = "", nome = texto] = normalizar(texto).match(PEDIDO) || [];
  return { nome, tipo };
}

/**
 * As pessoas de uma busca do TMDB: [{id, nome, foto, faz, fama, procura, antes}], em que `procura` é a conta dele de quanto se procura por ela
 * e `antes`, que ela veio na frente dos títulos. Quem só tem o nome em outro alfabeto foi achado pelo que ela escreveu, e fica com ele.
 */
export const pessoasAchadas = (resultados, escrito) => resultados.flatMap((r, lugar) => ((r.media_type || "person") !== "person" ? [] : [{
  id: r.id,
  nome: naoSeLe(r.name) ? nomeProprio(escrito) : r.name,
  foto: r.profile_path || null,
  faz: r.known_for_department || "",
  fama: Math.max(0, ...(r.known_for || []).map((t) => t.vote_count || 0)),
  procura: r.popularity || 0,
  antes: lugar === 0,
}]));

/** Se tudo o que ela escreveu são palavras do nome dele: "Mazzaropi" é o Amácio, e "jim car" ainda não é ninguém. */
const ehParteDe = (escrito, nome) => normalizar(escrito).split(" ").every((palavra) => normalizar(nome).split(" ").includes(palavra));

/** Os votos do mais conhecido dos títulos que têm esse nome, sem mais nada. */
const votosDoNome = (nome, itens) => Math.max(0, ...itens.filter((t) => [t.titulo, t.original].some((dele) => junto(dele) === junto(nome))).map((t) => t.votos));

/** As que vale oferecer para um texto que não é, com certeza, o nome de ninguém: as conhecidas ou, sem nenhuma, as que têm aquilo no nome. */
export function paraOferecer(nome, { pessoas, itens }) {
  const comFoto = pessoas.filter((p) => p.foto);
  if (votosDoNome(nome, itens) >= CONHECIDO) return comFoto.filter((p) => p.procura >= PROCURADO && p.fama >= FAMA_DO_PROCURADO && junto(p.nome) !== junto(nome)).slice(0, MAIS_PESSOAS);
  const conhecidas = comFoto.filter((p) => p.fama >= CONHECIDO);
  const comONome = (p) => (p.fama >= ALGUEM && ehParteDe(nome, p.nome)) || (nome.includes(" ") && junto(p.nome) === junto(nome));
  return (conhecidas.length ? conhecidas : comFoto.filter(comONome)).slice(0, MAIS_PESSOAS);
}

/**
 * De quem são os trabalhos que este nome pede, ou null, quando ele é mais nome de título. Vale o nome inteiro ("Jim Carrey") ou um pedaço
 * dele, quando é a pessoa que vem na frente ("Tarantino"). O filme de mesmo nome que é mais conhecido do que ela ganha: "Malcolm X".
 */
export function deQuemE(nome, { pessoas, itens }) {
  const inteiro = pessoas.find((p) => junto(p.nome) === junto(nome));
  const pedaco = pessoas.find((p) => p.antes && p.fama >= CONHECIDO && (!itens.length || ehParteDe(nome, p.nome)));
  const achada = inteiro?.fama >= (inteiro?.antes || normalizar(nome).includes(" ") ? ALGUEM : CONHECIDO) ? inteiro : pedaco;
  return achada && votosDoNome(nome, itens) < achada.fama ? achada : null;
}

/** Quantas letras é preciso trocar, pôr ou tirar para ir de um nome ao outro. */
function diferenca(a, b) {
  let linha = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const nova = [i];
    for (let j = 1; j <= b.length; j++) nova[j] = Math.min(nova[j - 1] + 1, linha[j] + 1, linha[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    linha = nova;
  }
  return linha[b.length];
}

/** Se há entre eles um título que muita gente viu. */
export const temConhecido = (itens) => itens.some((t) => t.votos >= CONHECIDO);

/**
 * Se o nome pode estar com uma letra errada: a busca não achou ninguém conhecido, nem título que muita gente viu com isso no nome, nem outro
 * que se chame mesmo assim. Uma palavra curta fica como está: ela é quase sempre o começo de um título.
 */
export const podeEstarErrado = (nome, { pessoas, itens }) => junto(nome).length >= (nome.includes(" ") ? 5 : 6)
  && !pessoas.some((p) => p.fama >= CONHECIDO) && votosDoNome(nome, itens) < ALGUEM
  && !temConhecido(itens.filter((t) => [t.titulo, t.original].some((dele) => junto(dele).includes(junto(nome)))));

/** O que procurar quando o nome pode estar errado: sem o fim da última palavra ("jim c"), e só por ela ("cage"). De uma palavra só, o começo. */
export function pedacosDe(nome) {
  const palavras = normalizar(nome).split(" ");
  const ultima = palavras.at(-1);
  return palavras.length === 1 ? [ultima.slice(0, 4)] : [[...palavras.slice(0, -1), ultima[0]].join(" "), ultima];
}

/**
 * O conhecido de nome mais parecido com o que ela escreveu, a uma letra ou, no nome comprido, a duas de distância; ou null. No empate, o que
 * mais se procura: Alfred Hitchcock, e não o produtor de mesmo sobrenome.
 */
export function oMaisParecido(nome, pessoas) {
  const dito = normalizar(nome);
  const longe = (p) => Math.min(...(dito.includes(" ") ? [normalizar(p.nome)] : normalizar(p.nome).split(" ")).map((dele) => diferenca(dito, dele)));
  return pessoas.filter((p) => p.fama >= CONHECIDO).map((p) => [longe(p), p]).filter(([letras]) => letras <= (dito.length < 10 ? 1 : 2))
    .sort(([a, p], [b, q]) => a - b || q.procura - p.procura)[0]?.[1] || null;
}

/** Se o crédito é de um trabalho dela: o papel, a direção, a criação da série e o que ela mais faz ("Writing", no caso de um escritor). */
function ehTrabalho(c, faz) {
  if (c.adult || (c.media_type === "tv" && c.job !== "Creator" && (c.episode_count ?? POUCOS_EPISODIOS) < POUCOS_EPISODIOS)) return false;
  if (c.job) return c.job === "Director" || c.job === "Creator" || (c.department === faz && !["Acting", "Crew"].includes(faz));
  // O documentário sobre ele, em que o primeiro nome é o dele, conta; a entrevista, não.
  return !DE_ARQUIVO.test(c.character) && !(ELE_MESMO.test(c.character) && (c.media_type === "tv" || c.order > 0));
}

/** Os créditos dos trabalhos dela, um por título. Quem só aparece como ele mesmo, como o Pelé, fica com todos os que tem. */
export function trabalhosDe({ known_for_department: faz, combined_credits: { cast = [], crew = [] } = {} }) {
  const todos = [...cast, ...crew].filter((c) => c.media_type === "movie" || c.media_type === "tv");
  const dela = todos.filter((c) => ehTrabalho(c, faz));
  const porTitulo = new Map((dela.length ? dela : todos.filter((c) => !c.adult)).map((c) => [`${c.media_type}/${c.id}`, c]));
  return [...porTitulo.values()].sort((a, b) => b.vote_count - a.vote_count);
}

/** O que ela faz, para quem ainda vai escolher: "Jim Carrey, elenco". */
const TRABALHOS = { Acting: "Elenco", Directing: "Direção", Writing: "Roteiro", Production: "Produção", Sound: "Música", Camera: "Fotografia" };
export const oQueFaz = ({ faz }) => TRABALHOS[faz] || "Cinema e TV";

/** Os trabalhos dela numa frase: "Filmes com Jim Carrey", "Séries de Vince Gilligan". */
export const dizerTrabalhos = ({ nome, faz }, tipo) => `${tipo === "serie" ? "Séries" : "Filmes"} ${faz === "Acting" ? "com" : "de"} ${nome}`;
