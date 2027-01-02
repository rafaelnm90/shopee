/** Filtro, ordem, gosto e sorteio da lista. Funções puras: recebem a lista e devolvem outra, sem tocar na tela. */

import { hoje, normalizar } from "./base.js";
import { chegouA, comecou, emDia } from "./episodios.js";
import { peso } from "./gosto.js";
import { semRepetir } from "./servicos.js";
import { estaNoTopico, semOsDe, semRepetirObra } from "./titulo.js";

/** O que está em cada streaming muda todo mês: depois disso, o achado de uma pesquisa do Claude não vale para outra. */
const VALIDADE_DO_ACHADO = 31 * 24 * 60 * 60 * 1000;

/** Onde é de graça: o que o TMDB sabe e o que só a API dos links conhece. */
export const ondeDeGraca = (t) => semRepetir([...(t.onde?.gratis || []), ...(t.deGraca || [])]);

/**
 * O TMDB põe na assinatura do Claro tv+ também o que lá é de um canal vendido à parte ou só se aluga. Quem sabe qual é o caso é o site do
 * Claro, e o lugar fica com o que ele `pede`: o nome do canal ou "loja" (servidor/claro.js).
 */
const soNaLoja = ({ pede }) => pede === "loja";

/** Se a pessoa já pode ver neste lugar: é um dos streamings `meus` e não pede mais nada. */
export const eDela = ({ s, pede }, meus) => meus.includes(s) && !pede;

/** Onde dá para ver por assinatura ou de graça, primeiro onde a pessoa já pode. */
export function ondeVer(t, meus = []) {
  const todos = semRepetir([...(t.onde?.assinatura || []).filter((s) => !soNaLoja(s)), ...(t.naAssinatura || []), ...ondeDeGraca(t)]);
  return [...todos.filter((s) => eDela(s, meus)), ...todos.filter((s) => !eDela(s, meus))];
}

/** Onde alugar ou comprar. */
export const ondeAlugar = (t) => semRepetir([...(t.onde?.aluguel || []), ...(t.onde?.compra || []), ...(t.onde?.assinatura || []).filter(soNaLoja)]);

/** Já se sabe que o título não está em lugar nenhum, nem para alugar. */
export const semLugar = (t) => Boolean(t.onde) && !ondeVer(t).length && !ondeAlugar(t).length;

/** O TMDB acha o título em algum lugar do Brasil, e não só pelo que se supõe na estreia dele. */
export const noTmdb = (onde) => Boolean(onde) && !onde.pelaEstreia && !semLugar({ onde });

const estaNosMeus = (t, meus) => ondeVer(t).some((s) => eDela(s, meus));

/** Se dá para ver em casa: num dos streamings da pessoa ou, se ela não disse quais tem, em qualquer um. De quem ainda não se sabe o lugar, vale que sim. */
export const daParaVer = (t, meus) => !t.onde || (meus.length ? estaNosMeus(t, meus) : ondeVer(t).length > 0);

/** Os streamings em que basta assinar, ou nem isso, para ver o título. */
const semMaisNada = (t) => ondeVer(t).filter((s) => !s.pede);

/** Os ids deles. Quem o app só conhece da ordem de outro título os traz em `em`. */
export const lugaresDe = (t) => (t.onde ? semMaisNada(t).map((s) => s.s) : t.em || []);

/** Dos streamings `ids`, o título só está no Claro, onde o TMDB não separa o que vem no plano do que pede mais alguma coisa. */
export function soNoClaro(t, ids) {
  const aqui = [...(t.onde?.assinatura || []), ...ondeVer(t)].filter(({ s }) => ids.includes(s));
  return aqui.length > 0 && aqui.every(({ s }) => s === "claro");
}

/** Onde ver o título, dos streamings `ids`: o que tem a página dele. O Claro que não o acha, `semClaro`, só serve sem outro. */
export function melhorLugar(t, ids, semClaro = false) {
  const lugares = ondeVer(t, ids);
  const dela = lugares.filter((s) => eDela(s, ids) && !(semClaro && s.s === "claro"));
  return dela.find((s) => s.link) || dela[0] || lugares[0];
}

/** Onde está um achado da busca: "aqui" (num dos streamings `ids`), "outros", "fora" (só aluguel, ou em nenhum) ou "sem-saber". */
export const lugarDo = (t, ids) => (estaNosMeus(t, ids) ? "aqui" : ondeVer(t).length ? "outros" : t.onde ? "fora" : "sem-saber");

/** O primeiro e o último ano de uma escolha como "1990-1999"; sem escolha, qualquer um serve. */
export const anosDe = (escolha) => (escolha ? escolha.split("-").map(Number) : [0, Infinity]);

/** Em que parte da lista o título está: "quero", o que há para ver; "espera", a série em dia, até sair outro episódio; ou "visto". */
export const parteDaLista = (t) => (t.estado === "quero" && emDia(t) ? "espera" : t.estado);

/** As séries que esperam episódio, a do mais próximo primeiro; no fim, as que ainda não têm data para ele. */
export const pelaData = (titulos) => [...titulos].sort((a, b) => (a.proximoEm || "9999").localeCompare(b.proximoEm || "9999") || porNome(a, b));

/** Se o nome original está escrito em japonês. */
const emJapones = ({ original }) => /[\u3040-\u30ff\u3400-\u9fff]/.test(original || "");

/**
 * `filtro`: {topico, tipo, genero, anime, servico, anos, ate, texto}, tudo opcional. O genero pode ser vários, que valem juntos; o servico,
 * um id ou "meus"; `anos` é um começo e um fim, como nas escolhasDeAno; e o `ate` é o tempo máximo em minutos (o do episódio, em série). O
 * título sem ano ou sem duração conhecida fica de fora do filtro dele.
 */
export function filtrar(titulos, filtro, meus = []) {
  const texto = normalizar(filtro.texto);
  const [doAno, aoAno] = anosDe(filtro.anos);
  return titulos.filter((t) => {
    if (filtro.topico && !estaNoTopico(t, filtro.topico)) return false;
    if (filtro.tipo && filtro.tipo !== "tudo" && t.tipo !== filtro.tipo) return false;
    if (filtro.genero && ![filtro.genero].flat().every((g) => (t.generos || []).includes(g))) return false;
    if (filtro.anime && !emJapones(t)) return false;
    if (filtro.servico === "meus" && !estaNosMeus(t, meus)) return false;
    if (filtro.servico && filtro.servico !== "meus" && !semMaisNada(t).some((s) => s.s === filtro.servico)) return false;
    if (filtro.anos && !(t.ano >= doAno && t.ano <= aoAno)) return false;
    if (filtro.ate && !(t.duracao && t.duracao <= filtro.ate)) return false;
    if (texto && !normalizar(`${t.titulo} ${t.original || ""}`).includes(texto)) return false;
    return true;
  });
}

/**
 * As escolhas do filtro de ano: as épocas e, depois, um ano só. `tem` são os anos que existem na lista, para só oferecer o
 * que acha alguma coisa; sem ele, vêm todas.
 */
export function escolhasDeAno(tem = null, agora = new Date().getFullYear()) {
  const existe = ([valor]) => {
    const [de, ate] = anosDe(valor);
    return !tem || tem.some((ano) => ano >= de && ano <= ate);
  };
  const decadas = Array.from({ length: Math.floor(agora / 10) - 196 }, (_, i) => Math.floor(agora / 10) * 10 - i * 10);
  const epocas = [[`${agora - 1}-${agora}`, `De ${agora - 1} para cá`], ...decadas.map((d) => [`${d}-${d + 9}`, `Anos ${d < 2000 ? d - 1900 : d}`]), ["1-1969", "Antes de 1970"]];
  const anos = Array.from({ length: agora - 1969 }, (_, i) => [`${agora - i}-${agora - i}`, String(agora - i)]);
  return [["", "Qualquer ano"], { grupo: "Época", opcoes: epocas.filter(existe) }, { grupo: "Um ano só", opcoes: anos.filter(existe) }];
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

/** Os streamings (do mais comum ao mais raro), os gêneros e os anos que aparecem na lista, para os filtros só oferecerem o que existe. */
export function oQueTemNaLista(titulos) {
  const servicos = new Map();
  const generos = new Map();
  for (const t of titulos) {
    for (const s of semMaisNada(t)) servicos.set(s.s, { id: s.s, nome: s.nome, quantos: (servicos.get(s.s)?.quantos || 0) + 1 });
    for (const g of t.generos || []) generos.set(g, (generos.get(g) || 0) + 1);
  }
  return {
    servicos: [...servicos.values()].sort((a, b) => b.quantos - a.quantos || a.nome.localeCompare(b.nome)),
    generos: [...generos].sort((a, b) => a[0].localeCompare(b[0], "pt-BR")).map(([nome]) => nome),
    anos: [...new Set(titulos.map((t) => t.ano).filter(Boolean))],
  };
}

const itensDo = (catalogo) => (Array.isArray(catalogo?.itens) ? catalogo.itens : []).filter((t) => t?.id && t.titulo);

/** Tudo o que as pesquisas do Claude já acharam e ainda vale, do mais novo ao mais antigo. `guardados`: Map de chave para {itens, em}. */
export function achadosDeAntes(guardados, agora = Date.now()) {
  return semRepetirObra([...guardados.values()]
    .sort((a, b) => (b?.em || 0) - (a?.em || 0))
    .flatMap((catalogo) => itensDo(catalogo).filter((t) => agora - (t.ondeEm || catalogo.em || 0) < VALIDADE_DO_ACHADO)));
}

/**
 * O que já foi achado e serve para esta escolha, sem pesquisar de novo: `daqui` são os do catálogo da própria chave, e
 * `deFora`, os dos outros que estão num dos streamings `ids` (vazio é qualquer um) e passam no tipo e no gênero.
 */
export function jaAchados(guardados, chave, { ids = [], tipo = "", genero = "" }, agora = Date.now()) {
  const daqui = itensDo(guardados.get(chave));
  const servem = filtrar(achadosDeAntes(guardados, agora), { tipo, genero }).filter((t) => (ids.length ? estaNosMeus(t, ids) : ondeVer(t).length));
  return { daqui, deFora: semOsDe(servem, daqui) };
}

/** Os que têm o texto no nome, do mais parecido ao menos: o nome igual, o que começa com ele e o que tem ele no meio. */
export function porNomeParecido(titulos, texto) {
  const procurado = normalizar(texto);
  if (!procurado) return [];
  const distancia = (t) => Math.min(...[t.titulo, t.original].filter(Boolean).map(normalizar)
    .map((n) => (n === procurado ? 0 : n.startsWith(procurado) ? 1 : ` ${n}`.includes(` ${procurado}`) ? 2 : n.includes(procurado) ? 3 : 9)));
  return titulos.map((t) => [distancia(t), t]).filter(([d]) => d < 9).sort(([a], [b]) => a - b).map(([, t]) => t);
}

/** Do que mais combina com a lista para o que menos combina: pesam os gêneros do que a pessoa guarda, se ela gostou e, um pouco, a nota. */
export function porGosto(candidatos, titulos) {
  const doGenero = new Map();
  for (const t of titulos) for (const g of t.generos || []) doGenero.set(g, (doGenero.get(g) || 0) + peso(t) / titulos.length);
  const gosto = ({ generos = [], nota }) => generos.reduce((soma, g) => soma + (doGenero.get(g) || 0), 0) / (generos.length || 1) + (nota || 6) / 20;
  return candidatos.map((t) => [gosto(t), t]).sort(([a], [b]) => b - a).map(([, t]) => t);
}

/** Se a pessoa já viu deste o que precisa para seguir na ordem: ele todo ou, com `ate`, a série até esse episódio. */
export const vistoNaOrdem = (t) => t.estado === "visto" || emDia(t) || Boolean(t.ate && chegouA(t, t.ate));

/**
 * O que falta ver antes deste, na ordem da saga: {antes, fora}. Em `antes`, os que seguram a vez dele, o primeiro na frente: é este que o
 * sorteio indica. Só conta quem `serve` para este sorteio, e quem não serve e viria ainda antes sai em `fora`, para a tela dizer. `achar`
 * diz qual da lista é cada um. A série começada segue de onde parou, e o que a pessoa quis ver fora da ordem não espera ninguém.
 */
export function oQueFalta(t, { achar, pulou = () => false, serve = () => true }) {
  if (t.foraDeOrdem || comecou(t)) return { antes: [], fora: [] };
  const faltam = (t.sequencia?.antes || []).map(({ ate, ...f }) => {
    const titulo = { generos: t.generos, ...f, tipo: f.tipo || "filme" };
    return { ...(achar(titulo) || titulo), ...(ate && { ate }) };
  }).filter((f) => !vistoNaOrdem(f) && !pulou(f));
  const primeiro = faltam.findIndex(serve);
  return { antes: faltam.filter(serve), fora: primeiro < 0 ? faltam : faltam.slice(0, primeiro) };
}

/** Se já dá para ver: o filme do ano que vem fica na lista, à espera. Sem a data vale o ano, e quem não tem nenhum dos dois conta como estreado. */
export const jaEstreou = (t, dia = hoje()) => (t.estreia ? t.estreia <= dia : !t.ano || t.ano <= Number(dia.slice(0, 4)));

/**
 * Tira um título ao acaso sem repetir. `quem` diz o que cada um faz aparecer, e é entre isso que se sorteia: os oito Harry
 * Potter, que levam todos ao primeiro por ver, têm juntos a mesma chance de um filme solto. O que já saiu (`sairam`, um Set
 * que este sorteio atualiza) só volta depois que todos passaram, e os últimos a sair esperam mais um pouco.
 */
export function sortear(titulos, sairam, { quem = (t) => t.id, sorte = Math.random } = {}) {
  if (!titulos.length) return null;
  const osDe = new Map();
  for (const t of titulos) osDe.set(quem(t), [...(osDe.get(quem(t)) || []), t]);
  const livres = () => [...osDe.keys()].filter((q) => !sairam.has(q));
  if (!livres().length) {
    const naOrdem = [...sairam].filter((q) => osDe.has(q));
    const esperam = Math.min(Math.ceil(naOrdem.length / 3), naOrdem.length - 1);
    for (const q of naOrdem.slice(0, naOrdem.length - esperam)) sairam.delete(q);
  }
  const aoAcaso = (quais) => quais[Math.floor(sorte() * quais.length)];
  const saiu = aoAcaso(livres());
  sairam.add(saiu);
  return aoAcaso(osDe.get(saiu));
}

/**
 * Sorteia e devolve o que saiu já conhecido por inteiro, pelo `conhecer`. Se só aí se soube que ele é continuação, e de um
 * filme que já saiu, a vez é de outro. O que, conhecido, não `vale` para este sorteio também dá a vez; null é que nenhum valia.
 */
export async function sortearConhecido(titulos, sairam, { quem, conhecer, vale = () => true, tentativas, sorte }) {
  let podem = titulos;
  for (let i = 1; podem.length; ) {
    const tirado = sortear(podem, sairam, { quem, sorte });
    const eraPara = quem(tirado);
    const t = await conhecer(tirado);
    if (!vale(t)) podem = podem.filter(({ id }) => id !== tirado.id);
    else if (i++ === tentativas || quem(t) === eraPara || !sairam.has(quem(t))) return t;
  }
  return null;
}

/**
 * Os cartazes que correm no sorteio: `antes` deles, os de `emOrdem` (a sequência por ver, com o indicado na frente) e
 * `depois` deles. Ninguém repete quem está perto; com dois ou três títulos na lista, eles se revezam.
 */
export function cartazesDaFita(titulos, emOrdem, antes, depois, sorte = Math.random) {
  const perto = Math.min(4, titulos.length - 1);
  const fita = [...emOrdem].reverse();
  const encher = (quantos) => {
    for (let i = 0; i < quantos; i++) {
      const vizinhos = perto > 0 ? fita.slice(-perto).map((t) => t.id) : [];
      const podem = titulos.filter((t) => !vizinhos.includes(t.id));
      fita.push(podem[Math.floor(sorte() * podem.length)]);
    }
  };
  // Do meio para fora, dos dois lados: é ali que a fita para, e é ali que a repetição apareceria.
  encher(antes);
  fita.reverse();
  encher(depois);
  return fita;
}
