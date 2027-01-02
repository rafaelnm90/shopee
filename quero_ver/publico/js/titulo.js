/**
 * O título como ele fica guardado: só os campos que o app usa, cada um conferido. Serve para o que vai à guarda e para o
 * que volta dela ou de uma cópia de segurança, que pode ter sido mexida ou vir de uma versão antiga do app.
 */

import { normalizar, umaLinha } from "./base.js";
import { NOMES_DOS_GENEROS } from "./generos.js";
import { AGORA_NAO, GOSTOU, NAO_GOSTOU } from "./gosto.js";
import { paginaNoServico } from "./servicos.js";
import { ARTIGO } from "./wikipedia.js";

const texto = (limite) => (v) => (typeof v === "string" && v ? v.slice(0, limite) : null);
const numero = (v) => (typeof v === "number" && Number.isFinite(v) && v > 0 ? v : null);
const simOuNao = (v) => (v === true ? true : null);
const nomes = (v) => (Array.isArray(v) ? v.filter((n) => typeof n === "string" && n).map((n) => n.slice(0, 80)).slice(0, 12) : []);
/** O caminho de uma imagem no TMDB: "/abc123.jpg". */
const imagem = (v) => (typeof v === "string" && /^\/[\w.-]+$/.test(v) ? v : null);

const servicos = (v) =>
  (Array.isArray(v) ? v : [])
    .filter((s) => typeof s?.s === "string" && typeof s.nome === "string")
    .map((s) => semVazios({ s: s.s.slice(0, 60), nome: s.nome.slice(0, 60), logo: imagem(s.logo), canal: texto(40)(s.canal), link: paginaNoServico(s, s.link), pede: texto(40)(s.pede) }));

const onde = (v) => {
  if (!v || typeof v !== "object") return null;
  const link = typeof v.link === "string" && /^https:\/\/\S+$/.test(v.link) ? v.link : null;
  return semVazios({ assinatura: servicos(v.assinatura), gratis: servicos(v.gratis), aluguel: servicos(v.aluguel), compra: servicos(v.compra), link, pelaEstreia: simOuNao(v.pelaEstreia) });
};

const id = (v) => (typeof v === "string" && /^[a-z0-9-]{3,120}$/.test(v) ? v : null);

const episodio = (v) => (Number.isInteger(v?.temporada) && Number.isInteger(v?.episodio) && v.temporada > 0 && v.episodio > 0 ? { temporada: v.temporada, episodio: v.episodio } : null);

/** Os ids dos streamings em que um título está. */
const emQuais = (v) => (Array.isArray(v) ? v.filter((s) => typeof s === "string" && /^[a-z0-9-]{1,60}$/.test(s)).slice(0, 20) : null);

/**
 * Um dos que vêm antes: um filme ou, com o `tipo`, uma série, em que `ate` é o episódio que basta ter visto; sem ele, ela inteira. O
 * `semOnde` diz que ele não está nem para alugar. Na guarda da nuvem, de quem também está na lista só vêm o id e o `ate` (guarda.js).
 */
const anterior = (f) => semVazios({
  id: id(f?.id), tmdb: numero(f?.tmdb), tipo: f?.tipo === "serie" ? f.tipo : null, titulo: texto(200)(f?.titulo), ano: numero(f?.ano), poster: imagem(f?.poster),
  ate: episodio(f?.ate), em: emQuais(f?.em), semOnde: simOuNao(f?.semOnde),
});

/** Quantos podem vir antes de um: a Marvel já passa de quarenta. */
const MAIS_ANTES = 100;

/**
 * O que vem antes deste, na ordem, e quando o app soube (`em`). Sem o campo, ainda não se sabe; com ele vazio, não há nada. Dá para ver sem
 * os outros quem conta a história outra vez, desde o começo (`deNovo`), e quem é de uma saga de histórias inteiras (`inteiras`).
 */
const sequencia = (v) => (Array.isArray(v?.antes) ? {
  antes: v.antes.map(anterior).filter((f) => f.id).slice(0, MAIS_ANTES),
  ...semVazios({ deNovo: simOuNao(v.deNovo), inteiras: simOuNao(v.inteiras), em: numero(v.em) }),
} : null);

/** Quantos episódios já saíram em cada temporada: [[1, 6], [2, 22]]. */
const porTemporada = (v) => (Array.isArray(v) ? v.filter((par) => Array.isArray(par) && par.length === 2 && par.every((n) => Number.isInteger(n) && n > 0 && n < 5000)).slice(0, 120) : []);

/** Episódios de cada temporada, em faixas: {"1": "1-6", "2": "1-3,5"}. */
const emFaixas = (v) => {
  const certos = Object.entries(v && typeof v === "object" ? v : {}).filter(([n, faixas]) => /^\d{1,3}$/.test(n) && typeof faixas === "string" && /^\d{1,4}(-\d{1,4})?(,\d{1,4}(-\d{1,4})?)*$/.test(faixas));
  return certos.length ? Object.fromEntries(certos) : null;
};

const data = (v) => (/^\d{4}-\d\d-\d\d$/.test(v) ? v : null);

/** O que a API dos links diz do título em cada streaming, {hbomax: {ate, som}} (por_streaming.js). */
const porStreaming = (v) => {
  const certos = Object.entries(v && typeof v === "object" && !Array.isArray(v) ? v : {}).slice(0, 20)
    .filter(([s]) => /^[a-z][\w-]{0,40}$/.test(s)).map(([s, dele]) => [s, semVazios({ ate: numero(dele?.ate), som: ["dublado", "legendado", "nenhum"].includes(dele?.som) ? dele.som : null })])
    .filter(([, dele]) => Object.keys(dele).length);
  return certos.length ? Object.fromEntries(certos) : null;
};

/** O maior nome de um tópico (topicos.js) e quantos deles podem existir. */
export const MAIOR_TOPICO = 24;
const MAIS_TOPICOS = 40;

/** Para comparar dois tópicos: "Séries de Comédia" e "series de comedia" são o mesmo. O nome que é só um emoji vale como está. */
const chaveDo = (topico) => normalizar(topico) || topico;
export const mesmoTopico = (a, b) => chaveDo(a) === chaveDo(b);
export const estaNoTopico = (t, topico) => (t.topicos || []).some((outro) => mesmoTopico(outro, topico));

/** Os nomes de tópico que valem, cada um uma vez, como foram escritos primeiro. */
export function topicosConferidos(v) {
  const nomes = new Map();
  for (const nome of (Array.isArray(v) ? v : []).map((bruto) => umaLinha(bruto, MAIOR_TOPICO)).filter(Boolean)) if (!nomes.has(chaveDo(nome))) nomes.set(chaveDo(nome), nome);
  return [...nomes.values()].slice(0, MAIS_TOPICOS);
}

const CAMPOS = {
  id,
  tmdb: numero,
  tipo: (v) => (v === "serie" ? "serie" : "filme"),
  titulo: texto(200),
  original: texto(200),
  // A língua em que ele foi feito, com o código de duas letras: "pt", "en", "ja".
  idioma: (v) => (/^[a-z]{2}$/.test(v) ? v : null),
  ano: numero,
  estreia: data,
  sinopse: texto(2000),
  sinopseEmIngles: simOuNao,
  // A que o app achou quando o TMDB só tinha em inglês, com o artigo da Wikipédia de onde ela saiu.
  sinopseEmPortugues: (v) => (texto(1000)(v?.texto) && ARTIGO.test(v.artigo) ? { texto: v.texto.slice(0, 1000), artigo: v.artigo } : null),
  // Quando o app a procurou e não achou nada.
  semSinopseEm: numero,
  nota: numero,
  generos: (v) => nomes(v).filter((g) => NOMES_DOS_GENEROS.includes(g)),
  poster: imagem,
  fundo: imagem,
  duracao: numero,
  temporadas: numero,
  episodios: numero,
  terminou: simOuNao,
  porTemporada,
  // A série numera os episódios sem recomeçar a cada temporada.
  segueContando: simOuNao,
  // Quando sai o próximo episódio.
  proximoEm: data,
  vistos: emFaixas,
  // Destes, os que ela viu ao acaso, fora da ordem da série (episodios.js).
  soltos: emFaixas,
  classificacao: texto(4),
  direcao: nomes,
  elenco: nomes,
  trailer: (v) => (typeof v === "string" && /^[\w-]{5,20}$/.test(v) ? v : null),
  onde,
  ondeEm: numero,
  // O que a API dos links sabe e o TMDB não: os lugares grátis e, do título que ele não acha no Brasil, os de assinatura. E
  // até quando vale a resposta dela.
  deGraca: servicos,
  naAssinatura: servicos,
  deGracaAte: numero,
  // Até quando ele fica em cada streaming e se lá há português, que também só ela sabe.
  porStreaming,
  // Quando o app perguntou onde ele está e ninguém soube dizer.
  perguntadoEm: numero,
  // Quando o app procurou a página do título nos streamings, com ou sem sucesso.
  paginasEm: numero,
  wikidata: (v) => (typeof v === "string" && /^Q\d{1,12}$/.test(v) ? v : null),
  sequencia,
  // A pessoa quis ver este sem ver antes o que vem antes dele.
  foraDeOrdem: simOuNao,
  // O que ela achou dele (gosto.js).
  gostou: (v) => ([GOSTOU, NAO_GOSTOU, AGORA_NAO].includes(v) ? v : null),
  completo: simOuNao,
  estado: (v) => (v === "visto" ? "visto" : "quero"),
  adicionado: numero,
  vistoEm: numero,
  // Os tópicos em que a pessoa o pôs, sem sair da lista.
  topicos: topicosConferidos,
  chegou: (v) => (typeof v?.s === "string" && numero(v.em) ? { s: v.s.slice(0, 60), em: v.em } : null),
};

function semVazios(objeto) {
  return Object.fromEntries(Object.entries(objeto).filter(([, v]) => v != null && !(Array.isArray(v) && !v.length)));
}

/** O título conferido, sem campos vazios; null quando falta o id ou o nome. */
export function tituloConferido(bruto) {
  if (!bruto || typeof bruto !== "object") return null;
  const t = semVazios(Object.fromEntries(Object.entries(CAMPOS).map(([campo, conferir]) => [campo, conferir(bruto[campo])])));
  return t.id && t.titulo ? t : null;
}

/** Se os dois são a mesma obra, venham de onde vierem: o tipo, um dos nomes e o ano, com um de folga. O número do TMDB decide sozinho. */
export function mesmaObra(a, b) {
  if (a.tipo !== b.tipo) return false;
  if (a.tmdb && b.tmdb) return a.tmdb === b.tmdb;
  const nomes = (t) => [t.titulo, t.original].filter(Boolean).map(normalizar);
  return nomes(a).some((n) => nomes(b).includes(n)) && (!a.ano || !b.ano || Math.abs(a.ano - b.ano) <= 1);
}

/**
 * Quem procura um título entre obras já conhecidas ({tipo, ano, nomes}): vale a do mesmo tipo, com um dos nomes e o ano,
 * com um de folga. As refilmagens têm o mesmo nome: sem o ano, só serve quando uma obra só se chama assim.
 */
export function procuradorDe(obras) {
  const porNome = new Map();
  for (const obra of obras)
    for (const nome of new Set(obra.nomes.map(normalizar))) {
      const chave = `${obra.tipo}|${nome}`;
      porNome.set(chave, [...(porNome.get(chave) || []), obra]);
    }
  return (t) => {
    for (const nome of [t.original, t.titulo].filter(Boolean)) {
      const servem = (porNome.get(`${t.tipo}|${normalizar(nome)}`) || []).filter((obra) => !t.ano || Math.abs(obra.ano - t.ano) <= 1);
      if (servem.length === 1) return servem[0];
    }
    return null;
  };
}

/**
 * Sem repetir a obra, que pode ter vindo com outro nome em outra pesquisa: fica a primeira, que ganha o onde da repetida
 * quando não tem o dela.
 */
export function semRepetirObra(titulos) {
  const unicos = [];
  /** De cada id e de cada nome, os lugares em `unicos`: comparar todos com todos travaria o celular nas listas grandes. */
  const lugares = new Map();
  for (const t of titulos) {
    const chaves = [t.id, ...[t.titulo, t.original].filter(Boolean).map((nome) => `${t.tipo}|${normalizar(nome)}`)];
    let lugar = chaves.flatMap((chave) => lugares.get(chave) || []).find((i) => unicos[i].id === t.id || mesmaObra(unicos[i], t));
    if (lugar === undefined) lugar = unicos.push(t) - 1;
    else if (!unicos[lugar].onde && t.onde) unicos[lugar] = { ...unicos[lugar], onde: t.onde, ondeEm: t.ondeEm };
    for (const chave of chaves) lugares.set(chave, [...(lugares.get(chave) || []), lugar]);
  }
  return unicos;
}

/** Os `novos` que ainda não estão entre `estes`, nem com outro nome. */
export function semOsDe(novos, estes) {
  const ids = new Set(estes.map((t) => t.id));
  return semRepetirObra([...estes, ...novos]).filter((t) => !ids.has(t.id));
}
