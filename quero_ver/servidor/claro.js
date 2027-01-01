/**
 * A página de um título no Claro tv+, para o Abrir cair nela (README.md, Decisões do Rafael). A API dos links não cobre o Claro, e as
 * páginas de lá vencem: o mesmo filme tem uma de cada canal que o passa, com o prazo dela, e a da loja, que é de alugar. Quem sabe qual
 * vale hoje é a busca do próprio site, que responde a qualquer visitante.
 *
 * Cada título são dois pedidos, ou três, e a resposta fica guardada. Dos que a pessoa quer ver, quem cuida é o relógio do servidor, com o
 * app fechado: a página vai para dentro do título, na lista, e é trocada quando vence. A do que está na tela sem ela, o app pede na hora.
 */

import { normalizar } from "../publico/js/base.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { atualizarItem } from "./lista.js";
import { lerJson } from "./segredos.js";

export const TABELAS_DO_CLARO = ["CREATE TABLE IF NOT EXISTS no_claro (titulo TEXT PRIMARY KEY, link TEXT, ate INTEGER NOT NULL)"];

const CLARO = "https://www.clarotvmais.com.br";
/** O site, entre os aparelhos em que o Claro passa. */
const NO_SITE = { channel: "PCTV" };
/** Quantos da busca são olhados: as versões do mesmo título vêm na frente, algumas com o nome em inglês. */
const DA_BUSCA = 20;
const ESPERA = 15_000;

const UM_MINUTO = 60_000;
const UM_DIA = 24 * 60 * UM_MINUTO;
/** Por quanto tempo vale a página que não vence logo, porque pode chegar uma de canal melhor, e a que não foi achada. */
const VALIDADE = 30 * UM_DIA;
const VALIDADE_DA_QUE_FALTA = 7 * UM_DIA;
/** De quanto em quanto tempo o relógio vê se há o que cuidar. */
const DE_NOVO = 15 * UM_MINUTO;
/** Quanto ele espera quando o site recusa, o que costuma durar pouco. Cada recusa seguida soma mais uma: quem não quer não é incomodado. */
const PAUSA = 5 * UM_MINUTO;

/** Como o site chama cada tipo, na ficha e no endereço da página. A busca às vezes chama um filme de série: vale o que a ficha diz. */
const TIPOS = { movie: { la: "movie", pasta: "filme" }, tv: { la: "tvshow", pasta: "series-programa-de-tv" } };

/** Um pedido ao site, que quer os parâmetros também num cabeçalho e, sem ele, recusa. */
async function pedir(casa, caminho, parametros, cabecalhos = {}) {
  const busca = String(new URLSearchParams(parametros));
  const headers = { accept: "application/json", "user-agent": "lista-de-filmes/1.0", ...cabecalhos, "x-querystring": busca };
  const resposta = await fetch(`${casa}/avsclient/${caminho}?${busca}`, { headers, signal: AbortSignal.timeout(ESPERA) });
  if (!resposta.ok) throw new Error(`o Claro respondeu ${resposta.status}`);
  return (await resposta.json()).response;
}

const SEM_PRAZO = Date.UTC(9999, 0);
const vence = ({ expiresDate }) => Date.parse(expiresDate) || SEM_PRAZO;
/** Do canal que vem para todos ao que é vendido à parte; a versão sem canal nenhum é a da loja. */
const valor = ({ tvChannels }) => Math.max(0, ...(tvChannels || []).map(({ isFree, hasLive }) => (isFree ? 3 : hasLive ? 2 : 1)));

/** A página do título no site, {link, ate}, a do melhor canal e, entre iguais, a que dura mais. Sem nenhuma que valha hoje, o link é null. */
async function procurar(casa, titulo, { nome, original, ano }, agora) {
  const { la, pasta } = TIPOS[titulo.split("/")[0]];
  const fichas = (quais, mais = []) => quais.length ? pedir(casa, "contents", [...Object.entries(NO_SITE), ...mais, ...quais.map(({ id }) => ["id", id])]) : [];
  const { carousels } = await pedir(casa, "1.3/contents/search", { ...NO_SITE, query: nome }, { "x-carouselvod": `catalog=SC&pageNumber=0&pageSize=${DA_BUSCA}` });
  const achados = (carousels || []).flatMap(({ contents }) => contents || []).filter(({ title }) => !/acessibilidade/i.test(title));
  const nomes = [nome, original].filter(Boolean).map(normalizar);
  const doTitulo = (await fichas(achados)).filter((v) => v.type === la && nomes.includes(normalizar(v.title)) && Math.abs(v.releaseYear - ano) <= 1);
  // O prazo vem com os detalhes, e só no filme: os da série não o têm e trazem todos os episódios.
  const versoes = la === "movie" ? await fichas(doTitulo, [["include", "details"]]) : doTitulo;
  const [melhor] = versoes.filter((v) => vence(v) > agora && !(Date.parse(v.startDate) > agora)).sort((a, b) => valor(b) - valor(a) || vence(b) - vence(a));
  if (!melhor) return { link: null, ate: agora + VALIDADE_DA_QUE_FALTA };
  return { link: `${CLARO}/${pasta}/${normalizar(melhor.title).replace(/[^a-z0-9]+/g, "-")}/${melhor.id}`, ate: Math.min(vence(melhor), agora + VALIDADE) };
}

/**
 * A página do título ("movie/438631") no Claro, a guardada ou, sem ela, a que o site diz agora. `quem` é como ele se chama e de que ano é,
 * {nome, original, ano}. Null é que ele não está lá, ou está com outro nome, e o site que não responde vira um erro.
 */
export async function paginaNoClaro({ CLARO: casa = CLARO }, guardadas, titulo, quem, agora = Date.now()) {
  const guardada = await guardadas.prepare("SELECT link, ate FROM no_claro WHERE titulo = ?1").bind(titulo).first();
  if (guardada?.ate > agora) return guardada.link;
  const { link, ate } = await procurar(casa, titulo, quem, agora);
  await guardadas.prepare("INSERT INTO no_claro (titulo, link, ate) VALUES (?1, ?2, ?3) ON CONFLICT (titulo) DO UPDATE SET link = excluded.link, ate = excluded.ate").bind(titulo, link, ate).run();
  return link;
}

/** Os títulos que a pessoa quer ver e que estão na assinatura do Claro, cada um com a página que já tem. */
const DA_LISTA = `
  SELECT itens.id, dados ->> 'titulo' AS nome, dados ->> 'original' AS original, dados ->> 'ano' AS ano, lugar.value ->> 'link' AS link,
    CASE dados ->> 'tipo' WHEN 'serie' THEN 'tv/' ELSE 'movie/' END || (dados ->> 'tmdb') AS titulo
  FROM itens, json_each(dados, '$.onde.assinatura') AS lugar
  WHERE itens.id LIKE 'titulos/%' AND dados ->> 'estado' = 'quero' AND dados ->> 'tmdb' IS NOT NULL AND lugar.value ->> 's' = 'claro'`;

/** Põe a página, ou nenhuma, no lugar do Claro de um título da lista. */
async function porNoItem(banco, id, link) {
  const { dados } = (await banco.prepare("SELECT dados FROM itens WHERE id = ?1").bind(id).first()) || {};
  const t = tituloConferido(JSON.parse(dados ?? "null"));
  if (!t?.onde?.assinatura) return;
  await atualizarItem(banco, id, dados, { ...t, onde: { ...t.onde, assinatura: t.onde.assinatura.map((s) => (s.s === "claro" ? { ...s, link } : s)) } });
}

/**
 * A batida do relógio: cuida de um título da lista, dos que estão no Claro sem a página que vale hoje. Enquanto houver o que fazer, é um
 * por batida; senão, na gaveta fica desde quando ele descansa e, se foi o site que recusou, quantas vezes seguidas e o porquê.
 */
export async function cuidarDoClaro(ambiente, guardadas, gaveta, agora) {
  const { em = 0, recusas = 0 } = (await lerJson(gaveta, "claro")) || {};
  if (agora < em + (recusas * PAUSA || DE_NOVO)) return;
  const { results: daLista } = await ambiente.BANCO.prepare(DA_LISTA).all();
  const { results: queValem } = await guardadas.prepare("SELECT titulo, link FROM no_claro WHERE ate > ?1").bind(agora).all();
  const aPagina = new Map(queValem.map(({ titulo, link }) => [titulo, link]));
  const faltam = daLista.filter(({ titulo, link }) => aPagina.get(titulo) !== link);
  const anotar = (como) => gaveta.guardar("claro", JSON.stringify(como));
  if (!faltam.length) return anotar({ em: agora });
  // Um ao acaso: o título que o site nunca responder não segura os outros.
  const t = faltam[Math.floor(Math.random() * faltam.length)];
  try {
    await porNoItem(ambiente.BANCO, t.id, await paginaNoClaro(ambiente, guardadas, t.titulo, t, agora));
    if (recusas) await anotar({});
  } catch (erro) {
    await anotar({ em: agora, recusas: recusas + 1, porque: erro.message });
  }
}
