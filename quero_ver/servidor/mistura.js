/**
 * A mistura, que para a pessoa é o Sorteio automático na TV: episódios de várias séries, sorteados pelo app, que a TV passa um atrás do
 * outro sem ninguém mexer (README.md, Decisões do Rafael). Cada um é um `vendo` como outro qualquer (ajudante.js), e a fila inteira vai
 * com ele em `mistura`: {em, topico, fila, vez, pergunta}, a hora do toque, o tópico de onde ela saiu ("" é a lista inteira), os
 * episódios, o lugar do da vez e, quando ele só abre depois que a pessoa mandar, o porquê: "saiu", a TV já não estava no de antes, ou
 * "sinal", faz horas que ela não mexe em nada.
 *
 * A TV nunca é tomada de ninguém: o seguinte só abre sozinho quando o de antes chegou ao fim nela. Da que não conta quando ele acaba, nem
 * se está em pausa, o relógio não basta: na hora em que ele devia acabar, o celular pergunta, e o toque da pessoa passa ao seguinte.
 */

import { oEpisodio, quemViu } from "../publico/js/episodios.js";
import { noServico } from "../publico/js/servicos.js";
import { tituloConferido } from "../publico/js/titulo.js";
import {
  CREDITOS, EM_TEMPO_REAL, MESMA_VEZ, SEM_SINAL, TROCANDO, UM_MINUTO, acabouNoRelogio, calouAgora, comoAcabou, contaEmTempoReal, desligou, nosCreditos, oTempo, podeTerAcabado,
} from "./contagem.js";
import { SE_VOLTAR, comOControle, rotuloDoParar } from "./controle.js";
import { ESPERA_ABRIR, aindaNaoEEle, endereco, entregar, estaAbrindo, podeAcordar } from "./entrega.js";
import { lerItem } from "./lista.js";
import { comNome } from "./marcas.js";
import { comecar, descalar, lerQuemVia, parouEm } from "./quem_via.js";
import { lerJson } from "./segredos.js";
import { daDesligada, inteiro, pedirParaLigar, semNenhumaTv, texto } from "./tv.js";
import { acabar, emAndamento, estaNela, guardarOsDois, minutos, naoSeguir, pararEste, quanto } from "./vendo.js";

const MAIS_NA_FILA = 60;

/** De quanto em quanto tempo olhar a TV, em segundos: no meio do episódio, perto do fim ou de algo mudar, e no fim, com a TV que diz o ponto. */
const NO_MEIO = 60;
const DE_PERTO = 10;
const NO_FIM = 5;

/**
 * As ações dos botões dos avisos. O ajudante até a versão 4 só olha a TV na hora do toque quando a ação se chama "parar": no aviso
 * da mistura, ela é a do botão que mexe na TV (rotuloDoSeguir), e quem para é o "chega".
 */
const SEGUIR = "parar";
const PARAR = "chega";

/* Começar e seguir. */

/**
 * Um episódio da fila, conferido: {id, temporada, episodio, solto, ms, semIntervalos, nome, servico: {s, nome}, link, video}. O tempo é o
 * do oTempo (contagem.js), e o `video`, o endereço que já abre tocando, se houver.
 */
function itemDaFila(bruto) {
  const { id, temporada, episodio, ms, semIntervalos = ms, nome, servico, link, video } = bruto || {};
  const item = {
    id, ...oEpisodio(bruto || {}), ...oTempo(bruto || {}), nome: texto(nome, 220), servico: { s: texto(servico?.s, 60), nome: texto(servico?.nome, 60) },
    link: endereco(link), video: endereco(video),
  };
  const oNumero = [temporada, episodio, ms, semIntervalos].every(inteiro) && ms >= UM_MINUTO && semIntervalos <= ms;
  return /^[a-z0-9-]{3,120}$/.test(id) && oNumero && item.nome && item.servico.s && item.servico.nome && item.link ? item : null;
}

/**
 * O primeiro da fila, depois do lugar `vez`, que a pessoa ainda não viu, pronto para acompanhar, ou null se ela acabou. O `em` e o
 * `sinal` são como no quem_via.js, e a `tv`, a que passava o de antes.
 */
async function daVez(banco, quemVia, mistura, { em, sinal, tv }, agora) {
  const titulos = new Map();
  for (let vez = mistura.vez + 1; vez < mistura.fila.length; vez++) {
    const { id, servico, ...item } = mistura.fila[vez];
    const este = oEpisodio(item);
    if (!titulos.has(id)) titulos.set(id, tituloConferido(await lerItem(banco, `titulos/${id}`)));
    const t = titulos.get(id);
    if (!t || quemViu(t)(este)) continue;
    descalar(quemVia, { t, servicos: [servico] });
    return { ...comecar(quemVia, { em, t, servicos: [servico], partes: [{ ...este, ...oTempo(item) }], sinal }, agora), tv, mistura: { ...mistura, vez, pergunta: null } };
  }
  return null;
}

const oItem = ({ mistura: { fila, vez } }) => fila[vez];
/** O episódio da vez, como a TV o diz: a API dos links e o TMDB nem sempre contam os episódios do mesmo jeito. */
const nomeDele = ({ t, partes }) => comNome(t, partes[0]);
const paraAbrir = (vendo) => ({ ...vendo, abrir: { s: oItem(vendo).servico.s, link: oItem(vendo).video || oItem(vendo).link } });
/** O mesmo, com a pessoa mandando agora: só assim a TV desligada acorda (podeAcordar, no entrega.js). */
const noToque = (vendo) => ({ ...paraAbrir(vendo), toque: true });

/** A pessoa pediu a mistura no app, no lugar do que estivesse vendo: {em, topico, fila}. Devolve false para o pedido torto. */
export async function comecarMistura(banco, gaveta, { em, topico, fila }, agora = Date.now()) {
  const itens = (Array.isArray(fila) ? fila : []).slice(0, MAIS_NA_FILA).map(itemDaFila);
  if (!Number.isInteger(em) || !itens.length || !itens.every(Boolean)) return false;
  const antes = await lerJson(gaveta, "vendo");
  const quemVia = await lerQuemVia(gaveta, agora);
  const avisos = antes?.avisos || [];
  if (emAndamento(antes)) avisos.push(...(await acabar(banco, gaveta, quemVia, antes, agora)));
  const vendo = await daVez(banco, quemVia, { em, topico: texto(topico, 60), fila: itens, vez: -1 }, { em, sinal: em }, agora);
  if (vendo || antes) await guardarOsDois(gaveta, { ...(vendo ? noToque(vendo) : antes), avisos }, quemVia);
  return true;
}

/** Se a TV já esteve no episódio da vez e saiu dele. */
const saiuDele = ({ certoEm, saiuEm }) => Boolean(certoEm && saiuEm);
/** Se a mistura espera a pessoa mandar abrir o da vez. Senão, o toque dela passa ao seguinte. */
const esperaEla = (vendo) => Boolean(vendo.mistura.pergunta) || saiuDele(vendo);

/**
 * O toque no botão que mexe na TV: o Pular, ou o Próximo, com ela no episódio, passa ao seguinte, e o Continuar, com a mistura parada,
 * abre o da vez. O `em` é a hora do toque no app, que chama o ajudante com ela; no aviso, ele já está olhando. A `vez` é a da pergunta
 * que a pessoa respondeu, e a que ficou velha não vale. Devolve false quando não há mistura.
 */
export async function seguirMistura(banco, gaveta, { em, vez } = {}, agora = Date.now()) {
  const vendo = await lerJson(gaveta, "vendo");
  if (!emAndamento(vendo) || !vendo.mistura) return false;
  if (vez !== undefined && !((vendo.mistura.pergunta || vendo.perguntou) && vendo.mistura.vez === vez)) return true;
  const quemVia = await lerQuemVia(gaveta, agora);
  // Do aviso não vem a hora do celular: vale a da última olhada dele, que o relógio daqui pode estar adiantado e as próximas não contariam.
  const hora = Number.isInteger(em) ? em : (vendo.olhou ?? vendo.em) + 1;
  const pulou = !esperaEla(vendo);
  const mistura = { ...vendo.mistura, em: Number.isInteger(em) ? em : vendo.mistura.em, vez: vendo.mistura.vez - (pulou ? 0 : 1) };
  if (pulou) podeTerAcabado(vendo);
  const avisos = [...(vendo.avisos || []), ...(await acabar(banco, gaveta, quemVia, vendo, agora))];
  // Quem pulou não parou no meio: ninguém pergunta depois se voltou a ver.
  if (pulou) parouEm(quemVia, vendo.t, null);
  const seguinte = await daVez(banco, quemVia, mistura, { em: hora, sinal: hora, tv: vendo.tv }, agora);
  if (!seguinte) {
    avisos.push(avisoDoFim(mistura));
    if (estaNela(vendo)) naoSeguir(quemVia, vendo, agora);
  }
  await guardarOsDois(gaveta, { ...(seguinte ? noToque(seguinte) : vendo), avisos }, quemVia);
  return true;
}

/**
 * Ela desligou o sorteio automático: o episódio que está na TV, ou chegando a ela, segue contando até o fim, e nenhum outro entra depois.
 * O que ainda esperava a TV, ou a própria pessoa, não abre mais. Devolve false quando não há mistura.
 */
export async function soEste(gaveta, agora = Date.now()) {
  const vendo = await lerJson(gaveta, "vendo");
  if (!emAndamento(vendo) || !vendo.mistura) return false;
  if (estaNela(vendo) || (vendo.certoEm && vendo.emPausa)) {
    delete vendo.mistura;
    await gaveta.guardar("vendo", JSON.stringify(vendo));
  } else await pararEste(gaveta, vendo, agora, false);
  return true;
}

/* A cada olhada na TV. */

/**
 * Se outro título da lista que aparece na TV não encerra a mistura: é o que passava antes, ou o que o streaming emenda nos créditos.
 * O que a pessoa põe no meio do episódio encerra, e o que ela pôs depois de sair dele também.
 */
export const naoLargaATv = (vendo, olhada) => vendo.mistura.pergunta !== "saiu" && (aindaNaoEEle(vendo, olhada) || nosCreditos(vendo));

/**
 * Se ela já esperou demais: a TV que não ligou, não abriu ou não voltou, ou a resposta da pessoa. O episódio em pausa continua na TV, e
 * ela pode voltar a ele horas depois.
 */
function demorou(vendo, em) {
  const { em: comecou, certoEm, antes, mistura, sinal, emPausa } = vendo;
  if (emPausa && certoEm) return em - certoEm > SEM_SINAL;
  if (acabouNoRelogio(vendo)) return em - sinal > SEM_SINAL;
  return em - (certoEm ?? antes?.em ?? comecou) > (certoEm || mistura.pergunta ? MESMA_VEZ : ESPERA_ABRIR);
}

/** Se o episódio da vez acabou nesta olhada, a vez é do seguinte. Devolve {vendo, avisos}, com o que acompanhar daqui em diante. */
async function passarAVez(banco, gaveta, quemVia, vendo, { vistas, olhada }, agora) {
  const acabou = comoAcabou(vendo, vistas, olhada);
  if (!acabou) return { vendo, avisos: [] };
  const { em } = olhada;
  const avisos = await acabar(banco, gaveta, quemVia, vendo, agora);
  const seguinte = await daVez(banco, quemVia, vendo.mistura, { em, sinal: vendo.sinal, tv: vendo.tv }, agora);
  if (!seguinte) return { vendo, avisos: [...avisos, avisoDoFim(vendo.mistura)] };
  Object.assign(seguinte, { noticia: agora, olhou: em, controla: vendo.controla });
  const { mistura } = seguinte;
  mistura.pergunta = acabou === "fora" ? "saiu" : em - vendo.sinal > SEM_SINAL ? "sinal" : null;
  if (mistura.pergunta === "sinal") avisos.push({ id: "mistura", ...oFixo(seguinte), botoes: [["Continuar", `segue-${mistura.vez}`]] });
  return { vendo: mistura.pergunta ? seguinte : paraAbrir(seguinte), avisos };
}

/** Na hora em que o episódio devia acabar, na TV que não conta isso, o celular toca uma vez, para a pessoa dizer se acabou. */
function perguntarSeAcabou(vendo) {
  if (vendo.perguntou || !acabouNoRelogio(vendo)) return [];
  vendo.perguntou = vendo.olhou;
  return [{ id: "mistura", ...oFixo(vendo), botoes: [[rotuloDoSeguir(vendo), `segue-${vendo.mistura.vez}`]] }];
}

/** Em quantos segundos olhar de novo. */
function proximaOlhada(vendo) {
  const { certo, certoEm, abrir, antes, olhou, partes: [{ ms }], visto, posicao, mistura: { pergunta } } = vendo;
  if (pergunta || abrir || calouAgora(vendo)) return DE_PERTO;
  if (!certoEm) return olhou - antes.em < TROCANDO ? DE_PERTO : NO_MEIO;
  const noMeio = contaEmTempoReal(vendo) ? EM_TEMPO_REAL : NO_MEIO;
  if (!certo) return noMeio;
  const ate = (parte) => Math.ceil((ms * parte - visto) / 1000);
  if (ate(CREDITOS) > 0) return Math.min(noMeio, Math.max(DE_PERTO, ate(CREDITOS)));
  if (acabouNoRelogio(vendo)) return NO_MEIO;
  return posicao ? Math.min(DE_PERTO, Math.max(NO_FIM, ate(1))) : DE_PERTO;
}

/**
 * Depois de cada olhada: passa a vez, entrega o seguinte à TV e diz como vai. `vistas` são as partes que acabaram nela. Devolve
 * {vendo, avisos, abrir, fixo, espera}: o que acompanhar daqui em diante, os avisos para mostrar, o que a TV vai abrir (entregar), o
 * aviso que fica no celular e em quantos segundos olhar de novo. Sem o `fixo`, a mistura acabou.
 */
export async function depoisDaOlhada(banco, gaveta, quemVia, daAntes, { vistas, olhada }, agora) {
  const { vendo, avisos } = await passarAVez(banco, gaveta, quemVia, daAntes, { vistas, olhada }, agora);
  if (emAndamento(vendo) && demorou(vendo, olhada.em)) {
    avisos.push(...(await acabar(banco, gaveta, quemVia, vendo, agora)), ...avisosDeQueParou(vendo));
  }
  if (!emAndamento(vendo)) return { vendo, avisos, abrir: null, fixo: null, espera: null };
  const abrir = entregar(vendo, olhada, podeAcordar(vendo, olhada));
  avisos.push(...perguntarSeAcabou(vendo));
  return { vendo, avisos, abrir, fixo: oFixo(vendo), espera: proximaOlhada(vendo) };
}

/* Dizer como vai. */

const onde = ({ servico: { s, nome } }) => noServico(s, nome);

/** Se ela já passou de esperar: uma TV já esteve num episódio dela, ou recebeu o primeiro. */
export const jaPassa = ({ mistura: { vez }, certoEm, entregue, abrir }) => Boolean(vez || certoEm || (entregue && !abrir));

/** Como a mistura está, em uma frase, para o aviso que fica no celular e para o app. */
export function comoEstaAMistura(vendo) {
  const { mistura: { fila, vez, pergunta }, noticia, semTv, achada, longe, abrir, entregue, certo, certoEm, visto, partes: [{ ms }] } = vendo;
  const item = oItem(vendo);
  const depois = fila[vez + 1] ? ` Depois: ${fila[vez + 1].nome}.` : " É o último da fila.";
  if (pergunta === "sinal") return `Faz mais de 4 horas que você não mexe em nada. Toque em Continuar, e abro ${nomeDele(vendo)} na TV.`;
  if (pergunta === "saiu") return `A TV não estava mais no episódio quando ele acabou. Toque em Continuar, e abro ${nomeDele(vendo)} ${onde(item)}.`;
  if (!noticia) return vez ? `Abrindo ${onde(item)}.` : "Procurando a sua TV…";
  if (desligou(vendo)) {
    const { estado, ligue, ligo } = daDesligada(vendo.tipoDaTv, vendo.semResposta);
    return `${estado} Você parou em ${minutos(visto)}. Para voltar, ${achada?.acorda ? `toque em Continuar, que eu ${ligo}` : `${ligue} e toque em Continuar`}.`;
  }
  const eEle = certoEm ? "sigo daqui" : `${jaPassa(vendo) ? "abro" : "começo por"} ${nomeDele(vendo)} ${onde(item)}`;
  if (semTv && (semTv === "sem-wifi" || !certo)) return semNenhumaTv(semTv, eEle, longe);
  if (abrir && achada && !achada.abre) return `Só o Fire TV e a Google TV deixam o celular passar os episódios sozinho, e aqui só achei ${achada.nome}. Nela, sorteie um e toque em Vamos assistir.`;
  if (abrir) return pedirParaLigar(achada || { nome: "A TV" }, eEle);
  if (!certoEm && estaAbrindo(vendo)) return entregue.dormia && !achada?.ligada ? `${achada?.nome || "A TV"} está ligando, para abrir ${onde(item)}.` : `Abrindo ${onde(item)}.`;
  if (!certoEm) return `A TV não abriu sozinha. Abra o episódio ${onde(item)} pelo controle ou toque em Pular.`;
  if (certo && vendo.peloRelogio) return noRelogio(vendo);
  if (certo) return `${quanto(visto, ms)}.${depois}`;
  if (saiuDele(vendo)) return `Parei em ${minutos(visto)}, porque a TV saiu do episódio. Toque em Continuar para voltar a ele.`;
  return `Em pausa, em ${minutos(visto)}.${vendo.mandada ? ` ${SE_VOLTAR}` : depois}`;
}

/** Como vai na TV que não conta nada: só se tem o relógio, e quem diz que o episódio acabou é a pessoa (README.md, Decisões do Rafael). */
function noRelogio(vendo) {
  const { visto, mistura: { fila, vez }, partes: [{ ms }] } = vendo;
  const quando = acabouNoRelogio(vendo) ? "Se acabou" : `${quanto(visto, ms)}${visto < UM_MINUTO ? "" : ", pelo relógio"}. Quando acabar`;
  const seguinte = fila[vez + 1] ? `e eu abro ${fila[vez + 1].nome}` : "que é o último da fila";
  const paraContar = vendo.achada?.podeContar ? " Para ela contar, toque em Ver em tempo real no ajudante." : "";
  return `${quando}, toque em ${rotuloDoSeguir(vendo)}, ${seguinte}. Esta TV não me conta quando acaba, nem se está em pausa.${paraContar}`;
}

/** O nome do botão que mexe na TV. Na que não conta quando o episódio acaba, é por ele que a pessoa o diz. */
function rotuloDoSeguir(vendo) {
  if (esperaEla(vendo)) return "Continuar";
  if (!vendo.peloRelogio) return "Pular";
  return vendo.mistura.fila[vendo.mistura.vez + 1] ? "Próximo" : "Acabou";
}

/** Os botões dela, [rótulo, ação]: o que mexe na TV e o que a encerra. */
const osBotoes = (vendo) => [[rotuloDoSeguir(vendo), SEGUIR], [rotuloDoParar(vendo.controla), PARAR]];

/**
 * Os mesmos no cartão da TV, na tela do ajudante, {rotulo, toque, aviso, fazendo}: o texto dele manda tocar em um deles. O toque responde
 * também à pergunta do `aviso`, que assim sai da tela.
 */
export const botoesDoCartao = (vendo) => osBotoes(vendo).map(([rotulo, toque]) => ({ rotulo, toque, aviso: "mistura", fazendo: "Um instante…" }));

/** O que muda com ela no controle do alto das notificações (no_alto.js): a linha de baixo diz o que vem depois, e um botão passa a ele. */
export function noControle(vendo) {
  const seguinte = vendo.mistura.fila[vendo.mistura.vez + 1];
  return { texto: seguinte ? `Depois: ${seguinte.nome}` : "É o último da fila", abrir: "#lista", pular: [rotuloDoSeguir(vendo), SEGUIR] };
}

/** O aviso que fica no celular. O toque nele abre o app na lista, que diz o mesmo no alto. */
const oFixo = (vendo) => comOControle({
  titulo: { sinal: "Ainda está vendo?", saiu: "O sorteio automático parou" }[vendo.mistura.pergunta] || (acabouNoRelogio(vendo) ? `${nomeDele(vendo)} acabou?`
    : jaPassa(vendo) ? `${nomeDele(vendo)} na TV` : "Sorteio automático"),
  texto: comoEstaAMistura(vendo),
  botoes: osBotoes(vendo),
  abrir: "#lista",
}, vendo);

const aviso = ({ topico }, oQue, dizeres) => ({ id: "mistura", titulo: `O sorteio automático${topico ? ` de ${topico}` : ""} ${oQue}`, texto: dizeres, botoes: [], abrir: "#lista" });
const avisoDoFim = (mistura) => aviso(mistura, "acabou", "Passou tudo o que foi sorteado. Para mais, comece outro no app.");

/** Ela parou sozinha: a TV não abriu o episódio ou saiu dele e não voltou. De quem não respondeu à pergunta, não há o que dizer. */
function avisosDeQueParou(vendo) {
  const { mistura, certoEm, visto } = vendo;
  if (mistura.pergunta || vendo.perguntou) return [];
  const porque = certoEm ? `${nomeDele(vendo)} ficou em ${minutos(visto)}.` : `A TV não ligou, ou não abriu ${nomeDele(vendo)}.`;
  return [aviso(mistura, certoEm || mistura.vez ? "parou" : "não começou", `${porque} Para seguir, comece outro no app.`)];
}

/** O que o app mostra dela: {topico, vez, total, seguir}, com o rótulo do botão que mexe na TV. */
export const aMistura = (vendo) => ({ topico: vendo.mistura.topico, vez: vendo.mistura.vez + 1, total: vendo.mistura.fila.length, seguir: rotuloDoSeguir(vendo) });
