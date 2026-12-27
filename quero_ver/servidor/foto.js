/**
 * O que a tela mostra na TV que só conta em que streaming está, como a LG. O ajudante a fotografa, e a IA da Cloudflare copia o que está
 * escrito na foto. No toque da pessoa, ele tira uma depois da outra, e o título da lista que está tocando passa a ser acompanhado, como
 * se ela o tivesse dito no app; sozinho, quando o servidor pede, a foto diz em que parte do streaming a TV está (lg.js).
 *
 * A IA só copia o que está na tela. Quem procura na lista é este código: o TMDB, de onde vêm os nomes, não deixa uma IA trabalhar com
 * os textos dele. A foto não fica guardada; o que estava escrito nela, sim, com as outras leituras (a_fundo.js), para aprender como
 * cada aplicativo se mostra.
 */

import { comecou, mesmoEpisodio } from "../publico/js/episodios.js";
import { ondeVer } from "../publico/js/filtros.js";
import { servicoPeloNome } from "../publico/js/servicos.js";
import { guardarLeitura, pontoPelos, porNome, saoDoVideo, temposEscritos, titulosEscritos } from "./a_fundo.js";
import { daLista, filaDe, oQueFalta, tempoNaTv } from "./achar.js";
import { foiVerNaTv, verEste } from "./ajudante.js";
import { DIZER, estadoDa, lerNaTela, naFicha } from "./como_esta.js";
import { UM_MINUTO } from "./contagem.js";
import { perguntarAIa } from "./ia.js";
import { guardarATela } from "./lg.js";
import { nomesDaLista } from "./lista.js";
import { comNome } from "./marcas.js";
import { respondeu } from "./perguntas.js";
import { lerQuemVia, seguiuNele, soOLugar } from "./quem_via.js";
import { lerJson } from "./segredos.js";
import { episodioDa, episodioEm, mostrando, nomeDoServico, olhadaCerta, servicoDa, texto } from "./tv.js";
import { emAndamento } from "./vendo.js";

/** Quantas fotos ele tira em cada toque, e quanto espera entre uma e outra, em segundos: nesse tempo a pessoa pausa, e o nome aparece. */
const FOTOS = 8;
const ENTRE_FOTOS = 3;
/** Em letras: a foto que o ajudante manda, de 960 por 540, não chega perto disto. */
const MAIOR_FOTO = 2_000_000;
const EM_LETRAS = /^[A-Za-z0-9+/]+={0,2}$/;

const PEDIDO = "Esta é a foto da tela de uma TV. Transcreva todo o texto que aparece nela, de cima para baixo, uma linha para cada texto. Copie as letras e os números exatamente como estão, sem traduzir, corrigir, explicar nem acrescentar nada. Não descreva a imagem. Se não houver nenhum texto, responda só: SEM TEXTO";
const SEM_TEXTO = /^sem texto\W*$/i;

/** Um tempo no meio de outras palavras, com o sinal de menos que ele tiver. */
const TEMPOS = /(?<![\d:])[-−–]?(?:\d{1,2}:)?\d{1,3}:[0-5]\d(?![\d:])/g;
/** Um tempo só pode ser o do vídeo ou uma hora qualquer: com poucos dizeres em volta, é o do vídeo. */
const POUCOS_DIZERES = 8;
/** O que o streaming em pausa pode dizer no lugar do tempo. */
const ASSISTINDO = /(?<!quem )\best[áa] assistindo\b|\byou(?:['’]re| are) watching\b/i;
/** Os que mostram um tempo só, sem sinal nenhum: o que falta. */
const SO_O_QUE_FALTA = ["netflix"];
const CABE_NA_FRASE = 60;
/** Em quantas linhas da tela cabe um nome. */
const MAIS_LINHAS = 4;

/** O que os streamings escrevem onde ainda não há vídeo: na escolha do perfil, no menu e na página de um título. */
const DO_PERFIL = /\bquem (?:est[áa]|vai) (?:assist|ver|vendo)|\bwho['’]?s watching|\b(?:escolh|selecion|gerenci|adicion|cri)\w* (?:o |um |seu |seus |novo )*perfi[ls]/i;
const DO_MENU = /^(?:in[íi]cio|home|s[ée]ries|filmes|novelas|minha lista|minhas coisas|buscar?|pesquisar?|categorias|g[êe]neros|novidades|em alta|ao vivo|agora na tv|canais|esportes|infantil|configura[çc][õo]es|(?:continue|continuar) assistindo|continue watching|para voc[êe])$/i;
const DA_PAGINA = /^(?:assistir|assista|reproduzir|continuar|retomar|come[çc]ar|ver agora|play|trailers?|mais informa[çc][õo]es|mais detalhes|detalhes|semelhantes|mais como est[ea]|elenco|extras)\b/i;
/** Um destes dizeres sozinho pode ser da cena; dois, não. */
const DIZERES_DO_MENU = 2;
/** O que a TV responde quando nunca vai dar a foto. O resto pode ser só o Wi-Fi. */
const NAO_DEIXA = /\b40[0-5]\b|permission|no such|denied|not supported/i;

/* O que está na foto. */

/** O que está escrito nela, uma linha para cada texto. */
async function lerAsLinhas(ia, foto) {
  const pedido = [{ type: "text", text: PEDIDO }, { type: "image_url", image_url: { url: `data:image/jpeg;base64,${foto}` } }];
  const linhas = (await perguntarAIa(ia, [{ role: "user", content: pedido }])).split("\n").map((linha) => linha.trim());
  return linhas.filter((linha) => linha && !SEM_TEXTO.test(linha));
}

/** Os tempos escritos na tela, e se ela é a do vídeo: a página de um título e as do catálogo também têm o nome dele. */
function osTempos(linhas, em) {
  const tempos = temposEscritos(linhas.flatMap((linha) => linha.match(TEMPOS) || []).map((tempo) => tempo.replace(/^[−–]/, "-")), em);
  const umSo = tempos.length === 1 && (tempos[0].hora === null || linhas.length <= POUCOS_DIZERES);
  return { tempos, noVideo: saoDoVideo(tempos) || umSo || linhas.some((linha) => ASSISTINDO.test(linha)) };
}

/**
 * Os títulos da lista com o nome nesta tela. O comprido, em letras grandes, ocupa várias linhas, e a primeira pode ser o nome de outro:
 * "Duna" e "Parte 2".
 */
function osNomes(linhas, nomes) {
  for (let quantas = MAIS_LINHAS; quantas; quantas--) {
    const juntas = linhas.slice(quantas - 1).map((_, i) => linhas.slice(i, i + quantas).join(" "));
    const achados = titulosEscritos(juntas, nomes);
    if (achados.length) return achados;
  }
  return [];
}

/** Destes, da lista, os que passam no streaming em que a TV está ou, se nenhum passa, todos. */
async function osDaqui(banco, achados, olhada) {
  const titulos = [];
  for (const { id } of achados) titulos.push(await daLista(banco, id));
  const certos = titulos.filter(Boolean);
  const daqui = certos.filter((t) => ondeVer(t, []).some(({ s }) => s === servicoDa(olhada)));
  return daqui.length ? daqui : certos;
}

/** O ponto e a duração do vídeo, em ms, {posicao, duracao}, com o que não se sabe de fora. */
function ondeEsta(t, tempos, olhada) {
  if (tempos.length !== 1) return pontoPelos(tempos, t.duracao);
  const [{ falta, ms }] = tempos;
  return falta || SO_O_QUE_FALTA.includes(servicoDa(olhada)) ? { posicao: Math.max(0, tempoNaTv(t) - ms) } : {};
}

/**
 * Dos que têm o mesmo nome, vem primeiro o que já se acompanhava nesta TV, `seguia`; depois, o que tem o tempo do vídeo e o que a pessoa
 * está vendo.
 */
function doMaisProvavel(possiveis, quemVia, seguia) {
  const nota = ({ t, episodio, ms }) => {
    const falta = oQueFalta(quemVia, t);
    return [t.id === seguia?.t.id, t.tipo === "filme" && Math.abs(ms / UM_MINUTO - t.duracao) <= 2, Boolean(episodio && falta) && mesmoEpisodio(episodio, falta), comecou(t), Boolean(falta)].map(Number).join("");
  };
  return possiveis.toSorted((a, b) => nota(b).localeCompare(nota(a)));
}

/**
 * O título da lista que está tocando nesta tela: {t, episodio, ms, ponto, outros}, com o `episodio` se ela o disser, a duração, quanto
 * já passou, se der para saber, e os `outros` de mesmo nome; ou só o `porque` de não ser nenhum.
 */
async function oQueToca(banco, quemVia, seguia, olhada, linhas) {
  const achados = osNomes(linhas, porNome(await nomesDaLista(banco)));
  if (!achados.length) return { porque: `Li "${linhas[0].slice(0, CABE_NA_FRASE)}" na tela, mas não o nome de nada da sua lista.` };
  const { tempos, noVideo } = osTempos(linhas, olhada.em);
  if (!noVideo) return { porque: `Vi "${achados[0].titulo}" na tela, mas não o tempo do vídeo. Comece a ver e pause.` };
  const daqui = await osDaqui(banco, achados, olhada);
  if (daqui.some(({ titulo }) => titulo !== daqui[0].titulo)) return { porque: "Há mais de um nome da sua lista na tela, e não sei qual deles é o vídeo." };
  const possiveis = daqui.map((t) => {
    const { posicao = null, duracao } = ondeEsta(t, tempos, olhada);
    const episodio = t.tipo === "serie" ? episodioDa({ ...olhada, ...episodioEm(linhas.join(" | ")) }, t) : null;
    return { t, episodio, ms: tempoNaTv(t, duracao), ponto: posicao };
  }).filter(({ ms }) => ms);
  if (!possiveis.length) return { porque: `Vi "${daqui[0].titulo}" na tela, mas o vídeo tem outro tempo: pode ser só o trailer.` };
  const [este, ...outros] = doMaisProvavel(possiveis, quemVia, seguia);
  return { ...este, outros: outros.map(({ t }) => t) };
}

/**
 * Em que parte do streaming a TV está (lg.js), pelo que está escrito nela. O `t` é o que a pessoa foi ver, se foi, para saber se é a página
 * dele. Na cena só há a legenda ou os créditos: o que não é de nenhuma outra parte é o vídeo.
 */
function parteDoStreaming(linhas, olhada, t) {
  if (linhas.length && linhas.every((linha) => servicoPeloNome(linha)?.s === servicoDa(olhada))) return "abrindo";
  if (linhas.some((linha) => DO_PERFIL.test(linha))) return "perfil";
  if (osTempos(linhas, olhada.em).noVideo) return "video";
  const [menu, pagina] = [DO_MENU, DA_PAGINA].map((dizeres) => linhas.filter((linha) => dizeres.test(linha)).length);
  if (menu < DIZERES_DO_MENU && pagina && t && osNomes(linhas, porNome([t])).length) return "pagina";
  return menu + pagina >= DIZERES_DO_MENU ? "catalogo" : "video";
}

/* O que fazer com ele. */

/**
 * Passa a acompanhar nesta TV o que ele leu nela, no lugar do que já `seguia`. Devolve o que dizer à pessoa, ou null se falta saber o
 * episódio.
 */
async function comecarAContar(banco, gaveta, quemVia, seguia, olhada, { t, episodio, ms, ponto, outros }, agora) {
  const daVez = seguia?.t.id === t.id ? seguia.partes[seguia.parte] : null;
  // Sem o episódio na tela, vale o que já se acompanhava ou, sem isso, o seguinte dela.
  const primeiro = t.tipo === "filme" ? {} : episodio || daVez || oQueFalta(quemVia, t);
  if (!primeiro) return null;
  const partes = filaDe(t, primeiro, ms);
  const palpite = seguia?.duvida?.porque === "lugar";
  if (daVez && !mesmoEpisodio(daVez, primeiro)) await foiVerNaTv(banco, gaveta, { t, partes, trocar: true, ja: palpite ? 0 : null }, agora);
  else if (palpite && !daVez) await respondeu(banco, gaveta, { n: seguia.duvida.n, resposta: "outra" }, agora);

  const s = servicoDa(olhada);
  const servicos = [s && { s, nome: nomeDoServico(olhada) }, ...ondeVer(t, []).filter((dele) => dele.s !== s).map((dele) => ({ s: dele.s, nome: dele.nome }))].filter(Boolean);
  const n = seguiuNele(await lerQuemVia(gaveta, agora), olhada, s)?.n ?? null;
  const { visto } = await verEste(banco, gaveta, { em: olhada.em, t, servicos, partes, n, ja: ponto, desde: olhada.em - (ponto ?? ms), olhada }, agora);
  const serie = t.tipo === "serie";
  return {
    titulo: `Achei: ${comNome(t, partes[0])}${outros.length && t.ano ? ` (${t.ano})` : ""}`,
    texto: [
      serie && !episodio ? "A tela não diz o episódio. Se não for este, me diga qual é." : "Foi o que li na tela da TV.",
      visto < UM_MINUTO && ponto === null ? "Não vi quanto já passou, e conto a partir de agora." : "Vou contando, e marco sozinho quando acabar.",
    ].join(" "),
    botoes: [
      naFicha(serie ? "É outro episódio" : "Abrir no Quero Ver", t),
      ...outros.slice(0, 2).map((outro) => naFicha(`É ${outro.tipo === "serie" ? "a série" : "o filme"} de ${outro.ano}`, outro)),
    ],
    deNovo: null,
  };
}

const eFoto = (foto) => typeof foto === "string" && foto.length <= MAIOR_FOTO && EM_LETRAS.test(foto);

/** Guarda o que uma foto mostrou, com as leituras dos outros aplicativos. */
const anotarAFoto = (banco, { app, nome, em }, partes, linhas = []) => guardarLeitura(banco, { app: app || nome, em, partes, tela: linhas.join("\n") });

/**
 * Uma foto da tela de uma TV, no toque da pessoa: {vez, olhada, foto, preta, erro}, a quantas o ajudante está neste toque, o que a TV
 * contou na mesma hora (tv.js), a foto, um JPG em base64, ou, sem ela, se veio toda `preta` ou o `erro` com que a TV a negou. Devolve o
 * que a tela dele diz, {titulo, texto, botoes, deNovo}, com os botões do como_esta.js e o `deNovo` em quantos segundos tirar outra, ou
 * null quando já não há o que esperar. Null é o pedido torto.
 */
export async function lerAFoto(banco, gaveta, ia, { vez, olhada: bruta, foto, preta, erro }, agora = Date.now()) {
  if (!Number.isInteger(vez) || !Number.isInteger(bruta?.em)) return null;
  const olhada = olhadaCerta(bruta);
  const naoAchei = (dizeres, botoes) => ({ titulo: "Não achei o nome na tela", texto: dizeres, botoes: [lerNaTela("Tentar de novo"), ...botoes], deNovo: null });
  const acabou = (dizeres) => naoAchei(`${dizeres} Se preferir, diga você o que é: eu conto do mesmo jeito.`, [DIZER]);
  /** Ainda há fotos para tirar neste toque, ou esta era a última: `noFim` é o que se diz então, quando é outra coisa. */
  const ainda = (dizeres, noFim = dizeres) => (vez < FOTOS ? { titulo: "", texto: dizeres, botoes: [], deNovo: ENTRE_FOTOS } : acabou(noFim));
  if (!mostrando({ ...olhada, tocando: null })) return naoAchei(estadoDa(olhada), []);

  if (preta) {
    await anotarAFoto(banco, olhada, "foto preta");
    return ainda("A foto da tela veio toda preta. Pause e deixe o nome aparecer.", "As fotos da tela vieram todas pretas: há vídeos que a TV não deixa fotografar.");
  }
  if (erro) {
    await anotarAFoto(banco, olhada, "foto negada", [texto(erro, 300)]);
    return acabou("Esta TV não me deu a foto da tela dela.");
  }
  if (!eFoto(foto)) return null;
  let linhas;
  try {
    linhas = await lerAsLinhas(ia, foto);
  } catch (falhou) {
    console.error("a foto da TV não foi lida:", falhou?.message);
    return acabou("Não consegui ler a foto agora.");
  }
  await anotarAFoto(banco, olhada, "foto", linhas);
  if (!linhas.length) return ainda("Ainda não vi nada escrito na tela.", "Não vi nada escrito na tela da TV.");
  const quemVia = await lerQuemVia(gaveta, agora);
  const vendo = await lerJson(gaveta, "vendo");
  const seguia = emAndamento(vendo) && vendo.tv === olhada.tv ? vendo : null;
  const lido = await oQueToca(banco, quemVia, seguia, olhada, linhas);
  if (lido.porque) return ainda(lido.porque);
  return (await comecarAContar(banco, gaveta, quemVia, seguia, olhada, lido, agora)) || ainda(`Vi "${lido.t.titulo}" na tela, mas não em qual episódio está.`);
}

/** O que a foto que ninguém pediu mostra, para o guardarATela: {oQue, lido}. Vazio é que não deu para saber. */
async function oQueMostra(banco, gaveta, ia, olhada, { foto, preta, erro }, agora) {
  if (preta) {
    await anotarAFoto(banco, olhada, "foto preta");
    return { oQue: "video" };
  }
  if (erro) {
    await anotarAFoto(banco, olhada, "foto negada", [texto(erro, 300)]);
    return { oQue: NAO_DEIXA.test(erro) ? "negada" : "" };
  }
  let linhas;
  try {
    linhas = await lerAsLinhas(ia, foto);
  } catch (falhou) {
    console.error("a foto da TV não foi lida:", falhou?.message);
    return { oQue: "" };
  }
  await anotarAFoto(banco, olhada, "foto", linhas);
  const vendo = await lerJson(gaveta, "vendo");
  const seguia = emAndamento(vendo) ? vendo : null;
  const oQue = parteDoStreaming(linhas, olhada, seguia?.t);
  const lido = oQue === "video" && linhas.length ? await oQueToca(banco, await lerQuemVia(gaveta, agora), seguia, olhada, linhas) : null;
  if (!lido?.t) return { oQue };
  const { t, episodio, ms, ponto } = lido;
  return { oQue, lido: { titulo: t.titulo, temporada: episodio?.temporada ?? null, episodio: episodio?.episodio ?? null, posicao: ponto, duracao: ponto === null ? null : ms } };
}

/**
 * Uma foto que o servidor pediu (lg.js), sem ninguém tocar em nada: {olhada, foto, preta, erro}, como no lerAFoto. Devolve {avisos, olhar},
 * com o `olhar` se a tela mudou e vale olhar a TV já. Null é o pedido torto.
 */
export async function verATela(banco, gaveta, ia, { olhada: bruta, foto, preta, erro }, agora = Date.now()) {
  const olhada = Number.isInteger(bruta?.em) ? olhadaCerta(bruta) : null;
  if (!olhada) return null;
  // Entre o pedido e a foto, a pessoa saiu do streaming ou desligou a TV: o que há na tela já não interessa.
  if (!soOLugar(olhada)) return { avisos: [], olhar: false };
  if (!preta && !erro && !eFoto(foto)) return null;
  return { avisos: [], olhar: await guardarATela(gaveta, olhada, await oQueMostra(banco, gaveta, ia, olhada, { foto, preta, erro }, agora)) };
}
