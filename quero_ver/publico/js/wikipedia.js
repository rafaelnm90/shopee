/**
 * A Wikipédia, de onde sai a sinopse em português do título que o TMDB só tem em inglês. O TMDB não deixa uma IA trabalhar com os
 * textos dele; os da Wikipédia são livres, com o crédito. O app acha o artigo pelo Wikidata e leva ao servidor o começo dele e o da
 * história, e a IA de lá escreve a sinopse (servidor/sinopses.js).
 */

import { ErroDaFonte } from "./base.js";

/** As línguas em que o app lê, a melhor primeiro. */
const LINGUAS = ["pt", "en"];
/** O endereço de um artigo numa delas. */
export const ARTIGO = /^https:\/\/(pt|en)\.wikipedia\.org\/wiki\/[^\s"<>]{1,300}$/;
/** O número do título no TMDB, como o Wikidata o guarda. */
const DO_TMDB = { filme: "P4947", serie: "P4983" };

/** Como se chama a parte do artigo que conta a história ou, num programa sem história, o que se vê nele. */
const DA_HISTORIA = /^(enredo|sinopse|premissa|hist[óo]ria|trama|resumo|argumento|formato|conceito|vis[ãa]o geral|o programa|((plot|story|series|show|program|programme) )?(plot|premise|synopsis|story|storyline|summary|format|concept|overview))( (e|and) .+)?$/i;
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

/**
 * Os trechos dos artigos sobre um título, [{artigo, texto}], no máximo um por língua, o que tem a parte da história na frente.
 * O inglês só é lido quando o português não a tem.
 */
export async function artigosDe(t, { noWikidata, ler = lerArtigo, sinal }) {
  const item = t.wikidata ? `VALUES ?item { wd:${t.wikidata} }` : `?item wdt:${DO_TMDB[t.tipo]} "${t.tmdb}" .`;
  const sites = LINGUAS.map((lingua) => `<https://${lingua}.wikipedia.org/>`).join(" ");
  const { results } = await noWikidata(`SELECT ?artigo WHERE { ${item} VALUES ?site { ${sites} } ?artigo schema:about ?item ; schema:isPartOf ?site }`, sinal);
  const enderecos = results.bindings.map((b) => b.artigo.value);
  const trechos = [];
  for (const lingua of LINGUAS) {
    const artigo = enderecos.find((endereco) => endereco.startsWith(`https://${lingua}.wikipedia.org/wiki/`));
    const trecho = artigo && trechoDo(await ler(artigo, sinal));
    if (trecho) trechos.push({ artigo, ...trecho });
    if (trecho?.temHistoria) break;
  }
  return trechos.sort((a, b) => b.temHistoria - a.temHistoria).map(({ artigo, texto }) => ({ artigo, texto }));
}
