/**
 * A Wikipédia, de onde sai a sinopse em português do título que o TMDB só tem em inglês. O TMDB não deixa uma IA trabalhar com os
 * textos dele; os da Wikipédia são livres, com o crédito. O app acha o artigo pelo Wikidata e leva ao servidor o começo dele e o da
 * história, e a IA de lá escreve a sinopse (servidor/sinopses.js). O título que o Wikidata não liga ao TMDB é achado pelo nome, com
 * uma prova: o ano ou, na obra que ele adapta, quem a escreveu.
 */

import { ErroDaFonte, normalizar } from "./base.js";

/** As línguas em que o app lê, a melhor primeiro. A IA entende todas. */
export const LINGUAS = ["pt", "en", "es", "fr", "it", "de", "ja"];
/** O endereço de um artigo numa delas. */
export const ARTIGO = new RegExp(`^https://(${LINGUAS.join("|")})\\.wikipedia\\.org/wiki/[^\\s"<>]{1,300}$`);
/** O número do título no TMDB, como o Wikidata o guarda. */
const DO_TMDB = { filme: "P4947", serie: "P4983" };
/** Quantos artigos de uma obra são lidos à procura da história, e quantos vão ao servidor. */
const MAIS_LEITURAS = 4;
export const MAIS_ARTIGOS = 3;

/** Como se chama, em cada língua, a parte do artigo que conta a história ou, num programa sem história, o que se vê nele. */
const DA_HISTORIA = new RegExp(`^(${[
  "enredo|sinopse|premissa|hist[óo]ria|trama|resumo|argumento|formato|conceito|vis[ãa]o geral|o programa",
  "((plot|story|series|show|program|programme) )?(plot|premise|synopsis|story|storyline|summary|format|concept|overview)",
  "sinopsis|premisa|resumen|r[ée]sum[ée]|(l.)?(histoire|intrigue)|argument|sinossi|handlung|inhalt|あらすじ|ストーリー|物語|概要",
].join("|")})( (e|y|et|und|and) .+)?$`, "i");
/** Quantas letras vão de cada artigo. Da história comprida, só o começo: o final não vai nem à IA. */
const HISTORIA_CURTA = 900;
const MAIOR_TRECHO = 2500;
const COMECO_COM_HISTORIA = 600;
/** Menos que isto não conta nada. */
const MENOR_TRECHO = 80;

/** O começo de um texto, até a última frase que cabe inteira em `limite` letras. */
const comecoDe = (texto, limite) => (texto.length > limite ? texto.slice(0, limite).match(/^[\s\S]*[.!?…](?=\s)/)?.[0] || texto.slice(0, limite) : texto);

/**
 * O trecho que vai ao servidor, {texto, temHistoria}, do texto corrido de um artigo, com os títulos das partes entre sinais de
 * igual, "== Enredo ==". Null é que não sobrou nada que conte algo.
 */
export function trechoDo(artigo) {
  // Do split saem o começo e, de cada parte, os sinais de igual, o título e o texto.
  const [comeco, ...resto] = artigo.split(/^(={2,6})\s*(.+?)\s*\1\s*$/m);
  const partes = Array.from({ length: resto.length / 3 }, (_, i) => ({ nivel: resto[i * 3].length, titulo: resto[i * 3 + 1], texto: resto[i * 3 + 2].trim() }));
  /** O texto de uma parte com o das que estão dentro dela. */
  const inteira = (i) => {
    const fim = partes.findIndex((p, j) => j > i && p.nivel <= partes[i].nivel);
    return partes.slice(i, fim < 0 ? undefined : fim).map((p) => p.texto).filter(Boolean).join("\n");
  };
  const historia = partes.map((p, i) => (DA_HISTORIA.test(p.titulo) ? inteira(i) : "")).find((texto) => texto.length >= MENOR_TRECHO) || "";
  const texto = [
    comecoDe(comeco.trim(), historia ? COMECO_COM_HISTORIA : MAIOR_TRECHO),
    comecoDe(historia, Math.min(MAIOR_TRECHO, Math.max(HISTORIA_CURTA, historia.length / 2))),
  ].filter(Boolean).join("\n\n");
  return texto.length < MENOR_TRECHO ? null : { texto, temHistoria: Boolean(historia) };
}

/** O texto corrido de um artigo, sem as tabelas e as notas. */
async function lerArtigo(endereco, sinal) {
  const { origin, pathname } = new URL(endereco);
  // O `origin=*` é o jeito de a Wikipédia responder a uma página de outro site.
  const params = { action: "query", prop: "extracts", explaintext: 1, exsectionformat: "wiki", exlimit: 1, redirects: 1, titles: decodeURIComponent(pathname.slice("/wiki/".length)), format: "json", formatversion: 2, origin: "*" };
  const resposta = await fetch(`${origin}/w/api.php?${new URLSearchParams(params)}`, { signal: sinal });
  if (!resposta.ok) throw new ErroDaFonte("fora");
  return Object.values((await resposta.json()).query?.pages || {})[0]?.extract || "";
}

const daWikipedia = (lingua) => `https://${lingua}.wikipedia.org/`;
const OS_SITES = `VALUES ?site { ${LINGUAS.map((lingua) => `<${daWikipedia(lingua)}>`).join(" ")} } ?artigo schema:about ?obra ; schema:isPartOf ?site .`;
/** Um nome dentro de uma consulta. */
const entreAspas = (nome) => JSON.stringify(nome.replace(/\s+/g, " ").slice(0, 200));

/** Os artigos sobre a própria obra, pelo número dela no Wikidata, no TMDB ou no IMDb. */
async function peloNumero({ tipo, tmdb, wikidata, imdb }, noWikidata, sinal) {
  const obras = [wikidata && `VALUES ?obra { wd:${wikidata} }`, `?obra wdt:${DO_TMDB[tipo]} "${tmdb}"`, imdb && `?obra wdt:P345 "${imdb}"`].filter(Boolean);
  const { results } = await noWikidata(`SELECT DISTINCT ?artigo WHERE { ${obras.map((obra) => `{ ${obra} }`).join(" UNION ")} ${OS_SITES} }`, sinal);
  return results.bindings.map((b) => b.artigo.value);
}

/**
 * Os artigos achados pelo nome, que tem de ser igual: os da própria obra, um filme ou uma série do mesmo ano, e os da obra que ela
 * adapta, escrita por um dos `autores` que o TMDB credita. Devolve [os dela, os da adaptada].
 */
async function peloNome({ tipo, tmdb, titulo, original, ano, lingua = "en", autores = [] }, noWikidata, sinal) {
  const nomes = [original, titulo].filter(Boolean).map(normalizar);
  const { results } = await noWikidata(`SELECT ?obra ?artigo ?deTela ?numero (GROUP_CONCAT(DISTINCT ?n ; separator="|") AS ?nomes) (GROUP_CONCAT(DISTINCT ?a ; separator="|") AS ?autores) (GROUP_CONCAT(DISTINCT STR(YEAR(?quando)) ; separator="|") AS ?anos) WHERE {
    SERVICE wikibase:mwapi {
      bd:serviceParam wikibase:endpoint "www.wikidata.org" ; wikibase:api "EntitySearch" ; mwapi:search ${entreAspas(original || titulo)} ; mwapi:language "${lingua}" .
      ?obra wikibase:apiOutputItem mwapi:item .
    }
    ${OS_SITES}
    ?obra rdfs:label|skos:altLabel ?n . FILTER(LANG(?n) IN ("${lingua}", "mul", "en", "pt", "pt-br"))
    BIND(EXISTS { ?obra wdt:P57|wdt:P449|wdt:P345|wdt:P4947|wdt:P4983 [] } AS ?deTela)
    OPTIONAL { ?obra wdt:${DO_TMDB[tipo]} ?numero }
    OPTIONAL { ?obra wdt:P577|wdt:P580 ?quando }
    OPTIONAL { ?obra wdt:P50|wdt:P170 ?quem . ?quem rdfs:label|skos:altLabel ?a . FILTER(LANG(?a) IN ("${lingua}", "mul", "en", "pt")) }
  } GROUP BY ?obra ?artigo ?deTela ?numero`, sinal);
  const doMesmoNome = results.bindings
    .map((b) => Object.fromEntries(Object.entries(b).map(([campo, { value }]) => [campo, ["nomes", "autores", "anos"].includes(campo) ? value.split("|").filter(Boolean) : value])))
    .filter((o) => o.nomes.some((nome) => nomes.includes(normalizar(nome))));
  const dela = doMesmoNome.filter((o) => o.deTela === "true" && (!o.numero || Number(o.numero) === tmdb) && o.anos.some((a) => Math.abs(a - ano) <= 1));
  const daAdaptada = doMesmoNome.filter((o) => o.deTela === "false" && o.autores.some((autor) => autores.some((outro) => normalizar(outro) === normalizar(autor))));
  return [dela, daAdaptada].map((obras) => obras.map((o) => o.artigo));
}

/**
 * Os trechos dos artigos sobre um título, [{artigo, texto}], o que tem a parte da história na frente. Lê um por língua, na ordem
 * delas, e para no primeiro que a tem; o que o título adapta só é lido quando os dele não a têm. O `t` leva também o que o TMDB diz
 * dele: o número no `imdb`, a `lingua` original e os `autores` da obra adaptada.
 */
export async function artigosDe(t, { noWikidata, ler = lerArtigo, sinal }) {
  const trechos = [];
  const temHistoria = async (enderecos) => {
    const daLingua = LINGUAS.map((lingua) => enderecos.find((endereco) => endereco.startsWith(`${daWikipedia(lingua)}wiki/`))).filter(Boolean);
    for (const artigo of daLingua.slice(0, MAIS_LEITURAS)) {
      const trecho = trechoDo(await ler(artigo, sinal));
      if (trecho) trechos.push({ artigo, ...trecho });
      if (trecho?.temHistoria) return true;
    }
    return false;
  };
  if (!(await temHistoria(await peloNumero(t, noWikidata, sinal)))) {
    const [dela, daAdaptada] = await peloNome(t, noWikidata, sinal);
    if (trechos.length || !(await temHistoria(dela))) await temHistoria(daAdaptada);
  }
  return trechos.sort((a, b) => b.temHistoria - a.temHistoria).slice(0, MAIS_ARTIGOS).map(({ artigo, texto }) => ({ artigo, texto }));
}
