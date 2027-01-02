/**
 * O que a pessoa escreve na lupa quando quer um pedaço do catálogo, e não um nome: "anos 90", "1994", "comédias dos anos 80", "séries de
 * terror na HBO" (README.md, Decisões do Rafael). Só é um recorte o texto em que toda palavra tem um sentido destes: "Anos Incríveis" e
 * "Guerra Mundial Z" continuam sendo nomes. Funções puras.
 */

import { normalizar } from "./base.js";
import { GENEROS, NOMES_DOS_GENEROS, generosDe } from "./generos.js";
import { noServico } from "./servicos.js";

/** As décadas que se dizem por extenso: o celular escreve assim o que ela fala no microfone do teclado. */
const POR_EXTENSO = { vinte: 20, trinta: 30, quarenta: 40, cinquenta: 50, sessenta: 60, setenta: 70, oitenta: 80, noventa: 90 };
/** "Antigos" e "velhos", sem dizer de quando. */
const ANTIGOS = 1979;

/** Como se escreve cada streaming, sem acento nem sinal, com o nome mais comprido antes: o que sobra dele seria uma palavra sem sentido. */
const STREAMINGS = {
  netflix: "netflix",
  prime: "amazon prime video|prime video|amazon prime|prime|amazon",
  hbomax: "hbo ?max|hbo|max",
  disney: "disney plus|disney",
  globoplay: "globo ?play",
  apple: "apple tv plus|apple tv|apple",
  paramount: "paramount plus|paramount",
  crunchyroll: "crunchyroll",
  telecine: "telecine",
  claro: "claro tv plus|claro tv mais|claro tv|claro video|claro",
  mubi: "mubi",
  looke: "looke",
  mercadoplay: "mercado ?play",
  pluto: "pluto tv|pluto",
  youtube: "youtube",
  google: "google play",
  "x-netmovies": "net ?movies",
  "x-plex": "plex",
};

/** O que dizem as outras palavras: o tipo e, do desenho e do anime, o que eles costumam ser (`tende`), quando ela não diz o tipo. */
const TIPOS = [
  ["filmes?|longas?( metragens?)?", { tipo: "filme" }],
  ["series?|seriados?", { tipo: "serie" }],
  ["desenhos?( animados?)?", { genero: "Animação", tende: "serie" }],
  ["animes?", { genero: "Animação", tende: "serie", anime: true }],
  ["melhor(es)?", { ordem: "nota" }],
];

/** As palavras de ligação, que não mudam nada. */
const LIGACAO = "a|o|as|os|um|uns|uma|umas|de|do|da|dos|das|em|entre|no|na|nos|nas|e|com|para|pra|so|apenas|todos|todas|ver|assistir|lancad[ao]s?|feit[ao]s?";

/** O primeiro ano da década que se diz "90", "2000" ou "10": a mais nova das que já começaram. Null é que isso não é uma década. */
function comecoDa(dita, agora) {
  const numero = Number(dita);
  if (numero % 10) return null;
  return numero > 99 ? numero : numero + (2000 + numero <= agora ? 2000 : 1900);
}

/** Uma época no meio do texto: o sinal não sobra de nada que a pessoa escreva, porque o `normalizar` o tira. */
const epoca = (de, ate) => ` <${de}-${ate}> `;
const EPOCA = "<(\\d+)-(\\d+)>";
const UMA_DECADA = "\\d\\d|(?:19|20)\\d0";
/** O que liga uma época à seguinte: "80 e 90", "de 80 até os anos 2000", "1990-1995". */
const LIGA = "(?:(?:e|a|ate|aos)(?: os| de| dos)? )?";

/** Troca de novo até não haver o que trocar: cada troca pode deixar outra à mostra, como nos "anos 70, 80 e 90". */
function trocar(texto, regra, como) {
  const novo = texto.replace(new RegExp(regra, "g"), como).replace(/ +/g, " ");
  return novo === texto ? texto : trocar(novo, regra, como);
}

/**
 * O texto com as épocas que ele diz trocadas por `epoca`, e juntas numa só quando são "dos 80 aos 90", "antes de" ou "para cá". Com `soltas`,
 * o 90 sozinho também é a década, como em "filmes de 90".
 */
function comEpocas(texto, agora, soltas) {
  const daDecada = (inteiro, dita) => {
    const de = comecoDa(dita, agora);
    return de === null ? inteiro : epoca(de, de + 9);
  };
  let dito = texto
    .replace(/\b(vinte|trinta|quarenta|cinquenta|sessenta|setenta|oitenta|noventa)\b/g, (nome) => POR_EXTENSO[nome])
    .replace(/\b(dois|2) mil\b/g, "2000")
    .replace(new RegExp(`\\b(?:anos|decadas?)(?: (?:de|dos|dos anos|de anos))? (${UMA_DECADA})s?\\b`, "g"), daDecada)
    .replace(/\b(\d0) ?s\b/g, daDecada);
  if (soltas) dito = dito.replace(/\b([3-9]0)\b(?![->])/g, daDecada);
  dito = trocar(dito, `(${EPOCA} )${LIGA}(${UMA_DECADA})\\b(?![->])`, (_, antes, de, ate, dita) => antes + daDecada(dita, dita))
    .replace(/\b(?:ano (?:de )?)?((?:19|20)\d\d)\b(?![->])/g, (inteiro, ano) => (Number(ano) <= agora + 1 ? epoca(ano, ano) : inteiro))
    .replace(/\b(novos|novas|lancamentos?|recentes?)\b/g, epoca(agora - 1, agora))
    .replace(/\b(antig[ao]s?|velh[ao]s?)\b/g, epoca(1, ANTIGOS));
  return [
    [`${EPOCA} ${LIGA}${EPOCA}`, (_, a, b, c, d) => epoca(Math.min(a, c), Math.max(b, d))],
    [`\\bantes d(?:e|os|o) ${EPOCA}`, (_, de) => epoca(1, de - 1)],
    [`\\bate (?:os )?${EPOCA}`, (_, de, ate) => epoca(1, ate)],
    [`\\bdepois d(?:e|os|o) ${EPOCA}`, (_, de, ate) => epoca(Number(ate) + 1, agora)],
    [`\\b(?:desde|a partir d(?:e|os|o))(?: os)? ${EPOCA}`, (_, de) => epoca(de, agora)],
    [`${EPOCA} (?:para ca|pra ca|em diante|ate hoje)\\b`, (_, de) => epoca(de, agora)],
  ].reduce((ate, [regra, como]) => trocar(ate, regra, como), dito);
}

/**
 * O recorte que o `texto` pede, nos termos do `filtrar`: {tipo, tipos, genero, anos, servico, anime, ordem, podeSerNome}; ou null, quando ele
 * é um nome ou ainda falta escrever. Os `tipos` são os que têm os gêneros todos, e o `tipo`, o que ela disse, ou vazio. O `podeSerNome` é o
 * do texto que também dá nome a filme, como "1917" e "Fantasia".
 */
export function lerRecorte(texto, agora = new Date().getFullYear()) {
  let resto = normalizar(texto);
  const genero = new Set();
  const dito = {};
  const ler = (jeitos, { genero: qual, ...mais }) => {
    resto = resto.replace(new RegExp(`\\b(${jeitos})\\b`, "g"), () => {
      if (qual) genero.add(qual);
      Object.assign(dito, mais);
      return " ";
    });
  };
  for (const [jeitos, oQueDiz] of TIPOS) ler(jeitos, oQueDiz);
  for (const { nome, dito: jeitos } of GENEROS) ler(jeitos, { genero: nome });
  for (const [servico, jeitos] of Object.entries(STREAMINGS)) ler(jeitos, { servico });
  resto = comEpocas(resto, agora, Boolean(dito.tipo) || genero.size > 0);
  const epocas = [...resto.matchAll(new RegExp(EPOCA, "g"))].map(([, de, ate]) => [Number(de), Number(ate)]);
  resto = resto.replace(new RegExp(EPOCA, "g"), " ");
  ler(LIGACAO, {});
  const [[de, ate] = []] = epocas;
  if (resto.trim() || epocas.length > 1 || de > ate) return null;

  const { tipo: pedido, tende, servico, anime, ordem = "alta" } = dito;
  if (!epocas.length && !genero.size && !(pedido && (servico || dito.ordem))) return null;
  const tipos = ["filme", "serie"].filter((tipo) => [...genero].every((g) => generosDe(tipo).includes(g)));
  const tipo = [pedido, tende].find((qual) => tipos.includes(qual)) || "";
  const podeSerNome = !pedido && !servico && !anime && !dito.ordem && de === ate;
  return { tipo, tipos, genero: [...genero], anos: epocas.length ? `${de}-${ate}` : "", servico, anime, ordem, podeSerNome };
}

const minuscula = (nome) => nome.charAt(0).toLowerCase() + nome.slice(1);
const comE = (nomes) => [nomes.slice(0, -1).join(", "), nomes.at(-1)].filter(Boolean).join(" e ");

/** A época numa frase: "dos anos 90", "de 1994", "de antes de 1980", "até 1985". */
export function epocaDita(anos, agora = new Date().getFullYear()) {
  const [de, ate] = anos.split("-").map(Number);
  if (de === 1) return ate % 10 === 9 ? `de antes de ${ate + 1}` : `até ${ate}`;
  if (de === ate) return `de ${de}`;
  if (ate === agora) return `de ${de} para cá`;
  const decada = (ano) => (ano >= 1930 && ano < 2000 ? ano - 1900 : ano);
  if (de % 10 || ate % 10 !== 9 || ate - de > 19) return `de ${de} a ${ate}`;
  return ate - de === 9 ? `dos anos ${decada(de)}` : `dos anos ${decada(de)} e ${decada(ate - 9)}`;
}

/** Como se chamam os títulos de um tipo, com o artigo; e, dos gêneros que já são um nome, como eles se chamam. */
const SE_CHAMAM = { filme: ["os", "filmes"], serie: ["as", "séries"] };
const PELO_GENERO = {
  Documentário: { filme: ["os", "documentários"], serie: ["as", "séries de documentário"] },
  Novela: { serie: ["as", "novelas"] },
  Reality: { serie: ["os", "realities"] },
  Sitcom: { serie: ["as", "sitcoms"] },
};
const ANIMES = { filme: ["os", "filmes de anime"], serie: ["os", "animes"] };

/** O que o recorte pede, numa frase, para a pessoa ver que foi entendida: "Filmes de comédia dos anos 90", "Os melhores animes na Netflix". */
export function dizerRecorte({ genero, anos, servico, anime, ordem }, tipo, agora) {
  const comNome = genero.find((g) => PELO_GENERO[g]?.[tipo]);
  const [artigo, nome] = anime ? ANIMES[tipo] : comNome ? PELO_GENERO[comNome][tipo] : SE_CHAMAM[tipo];
  const quais = NOMES_DOS_GENEROS.filter((g) => genero.includes(g) && g !== comNome && !(anime && g === "Animação")).map(minuscula);
  const inteiro = [
    ordem === "nota" && `${artigo} melhores`, nome, quais.length > 0 && `${nome.includes(" de ") ? "e" : "de"} ${comE(quais)}`,
    anos && epocaDita(anos, agora), servico && noServico(servico),
  ].filter(Boolean).join(" ");
  return inteiro.charAt(0).toUpperCase() + inteiro.slice(1);
}
