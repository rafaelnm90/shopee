/**
 * A mistura, que para a pessoa é o Sorteio automático na TV: episódios de várias séries, sorteados pelo app, que a TV passa um atrás do
 * outro sem ninguém mexer (README.md, Decisões do Rafael). Cada um é um `vendo` como outro qualquer (ajudante.js), e a fila inteira vai
 * com ele em `mistura`: {em, topico, fila, vez, pergunta}, a hora do toque, o tópico de onde ela saiu ("" é a lista inteira), os
 * episódios, o lugar do da vez e, quando ele só abre depois que a pessoa mandar, o porquê: "saiu", a TV já não estava no de antes, ou
 * "sinal", faz horas que ela não mexe em nada.
 *
 * A TV nunca é tomada de ninguém: o seguinte só abre sozinho quando o de antes chegou ao fim nela.
 */

import { oEpisodio, quemViu } from "../publico/js/episodios.js";
import { noServico } from "../publico/js/servicos.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { CREDITOS, MESMA_VEZ, SEM_SINAL, UM_MINUTO, calouAgora, comoAcabou, desligou, nosCreditos } from "./contagem.js";
import { lerItem } from "./lista.js";
import { comNome } from "./marcas.js";
import { comecar, descalar, lerQuemVia, parouEm } from "./quem_via.js";
import { lerJson } from "./segredos.js";
import { inteiro, porqueSemTv, texto } from "./tv.js";
import { acabar, emAndamento, estaNela, guardarOsDois, minutos, naoSeguir } from "./vendo.js";

const MAIS_NA_FILA = 60;
/** Quanto a TV tem para ligar e chegar ao episódio. */
const ESPERA_ABRIR = 20 * UM_MINUTO;
/** Quanto ela leva para trocar de episódio: até aí, a que segue no mesmo ainda pode estar no de antes, e não se diz que não abriu. */
const TROCANDO = 2 * UM_MINUTO;

/** De quanto em quanto tempo olhar a TV, em segundos: no meio do episódio, perto do fim ou de algo mudar, e no fim, com a TV que diz o ponto. */
const NO_MEIO = 60;
const DE_PERTO = 10;
const NO_FIM = 5;

/**
 * As ações dos botões dos avisos. O ajudante até a versão 4 só olha a TV na hora do toque quando a ação se chama "parar": no aviso
 * da mistura, ela é a do botão que mexe na TV, o Pular e o Continuar, e quem para é o "chega".
 */
const SEGUIR = "parar";
const PARAR = "chega";

/* Começar e seguir. */

const endereco = (v) => (/^https:\/\/\S{1,500}$/.test(v) ? v : null);

/**
 * Um episódio da fila, conferido: {id, temporada, episodio, solto, ms, nome, servico: {s, nome}, link, video}. O `video` é o endereço que
 * já abre tocando, se houver.
 */
function itemDaFila(bruto) {
  const { id, temporada, episodio, ms, nome, servico, link, video } = bruto || {};
  const item = { id, ...oEpisodio(bruto || {}), ms, nome: texto(nome, 220), servico: { s: texto(servico?.s, 60), nome: texto(servico?.nome, 60) }, link: endereco(link), video: endereco(video) };
  const certo = /^[a-z0-9-]{3,120}$/.test(id) && [temporada, episodio, ms].every(inteiro) && ms >= UM_MINUTO && item.nome && item.servico.s && item.servico.nome && item.link;
  return certo ? item : null;
}

/**
 * O primeiro da fila, depois do lugar `vez`, que a pessoa ainda não viu, pronto para acompanhar, ou null se ela acabou. O `em` e o
 * `sinal` são como no quem_via.js, e a `tv`, a que passava o de antes.
 */
async function daVez(banco, quemVia, mistura, { em, sinal, tv }, agora) {
  const titulos = new Map();
  for (let vez = mistura.vez + 1; vez < mistura.fila.length; vez++) {
    const { id, ms, servico, ...item } = mistura.fila[vez];
    const este = oEpisodio(item);
    if (!titulos.has(id)) titulos.set(id, tituloConferido(await lerItem(banco, `titulos/${id}`)));
    const t = titulos.get(id);
    if (!t || quemViu(t)(este)) continue;
    descalar(quemVia, { t, servicos: [servico] });
    return { ...comecar(quemVia, { em, t, servicos: [servico], partes: [{ ...este, ms }], sinal }, agora), tv, mistura: { ...mistura, vez, pergunta: null } };
  }
  return null;
}

const oItem = ({ mistura: { fila, vez } }) => fila[vez];
/** O episódio da vez, como a TV o diz: a API dos links e o TMDB nem sempre contam os episódios do mesmo jeito. */
const nomeDele = ({ t, partes }) => comNome(t, partes[0]);
const paraAbrir = (vendo) => ({ ...vendo, abrir: oItem(vendo).video || oItem(vendo).link });

/** A pessoa pediu a mistura no app, no lugar do que estivesse vendo: {em, topico, fila}. Devolve false para o pedido torto. */
export async function comecarMistura(banco, gaveta, { em, topico, fila }, agora = Date.now()) {
  const itens = (Array.isArray(fila) ? fila : []).slice(0, MAIS_NA_FILA).map(itemDaFila);
  if (!Number.isInteger(em) || !itens.length || !itens.every(Boolean)) return false;
  const antes = await lerJson(gaveta, "vendo");
  const quemVia = await lerQuemVia(gaveta, agora);
  const avisos = antes?.avisos || [];
  if (emAndamento(antes)) avisos.push(...(await acabar(banco, gaveta, quemVia, antes, agora)));
  const vendo = await daVez(banco, quemVia, { em, topico: texto(topico, 60), fila: itens, vez: -1 }, { em, sinal: em }, agora);
  if (vendo || antes) await guardarOsDois(gaveta, { ...(vendo ? paraAbrir(vendo) : antes), avisos }, quemVia);
  return true;
}

/** Se a TV já esteve no episódio da vez e saiu dele. */
const saiuDele = ({ certoEm, saiuEm }) => Boolean(certoEm && saiuEm);
/** Se a mistura espera a pessoa mandar abrir o da vez. Senão, o toque dela passa ao seguinte. */
const esperaEla = (vendo) => Boolean(vendo.mistura.pergunta) || saiuDele(vendo);

/**
 * O toque no botão que mexe na TV: o Pular, com ela no episódio, passa ao seguinte, e o Continuar, com a mistura parada, abre o da
 * vez. O `em` é a hora do toque no app, que chama o ajudante com ela; no aviso, ele já está olhando. A `vez` é a da pergunta que a
 * pessoa respondeu, e a que ficou velha não vale. Devolve false quando não há mistura.
 */
export async function seguirMistura(banco, gaveta, { em, vez } = {}, agora = Date.now()) {
  const vendo = await lerJson(gaveta, "vendo");
  if (!emAndamento(vendo) || !vendo.mistura) return false;
  if (vez !== undefined && !(vendo.mistura.pergunta && vendo.mistura.vez === vez)) return true;
  const quemVia = await lerQuemVia(gaveta, agora);
  // Do aviso não vem a hora do celular: vale a da última olhada dele, que o relógio daqui pode estar adiantado e as próximas não contariam.
  const hora = Number.isInteger(em) ? em : (vendo.olhou ?? vendo.em) + 1;
  const pulou = !esperaEla(vendo);
  const mistura = { ...vendo.mistura, em: Number.isInteger(em) ? em : vendo.mistura.em, vez: vendo.mistura.vez - (pulou ? 0 : 1) };
  const avisos = [...(vendo.avisos || []), ...(await acabar(banco, gaveta, quemVia, vendo, agora))];
  // Quem pulou não parou no meio: ninguém pergunta depois se voltou a ver.
  if (pulou) parouEm(quemVia, vendo.t, null);
  const seguinte = await daVez(banco, quemVia, mistura, { em: hora, sinal: hora, tv: vendo.tv }, agora);
  if (!seguinte) {
    avisos.push(avisoDoFim(mistura));
    if (estaNela(vendo)) naoSeguir(quemVia, vendo, agora);
  }
  await guardarOsDois(gaveta, { ...(seguinte ? paraAbrir(seguinte) : vendo), avisos }, quemVia);
  return true;
}

/* A cada olhada na TV. */

/**
 * Se o que a TV mostra ainda não é o episódio da vez: ele espera a TV ligar ou a pessoa mandar, ou ela continua no que mostrava
 * quando o recebeu. Sem isto, o fim do de antes valeria para ele, e a fila inteira seria marcada sem passar. A TV que só diz o
 * aplicativo não deixa saber, e conta desde que o recebeu; na Fire TV se ouve se ele toca, e o silêncio de antes de começar é o
 * menu ou a escolha do perfil.
 */
export function aindaNaoEEle({ abrir, antes, certoEm, mistura }, { em, titulo, mais, posicao, mudo }) {
  if (abrir || mistura.pergunta) return true;
  if (!(titulo || posicao)) return Boolean(mudo) && !certoEm;
  if (titulo !== antes.titulo || mais !== antes.mais) return false;
  if (posicao === null && antes.posicao === null) return em - antes.em < TROCANDO;
  return posicao !== null && antes.posicao !== null && posicao >= antes.posicao;
}

/**
 * Se outro título da lista que aparece na TV não encerra a mistura: é o que passava antes, ou o que o streaming emenda nos créditos.
 * O que a pessoa põe no meio do episódio encerra, e o que ela pôs depois de sair dele também.
 */
export const naoLargaATv = (vendo, olhada) => vendo.mistura.pergunta !== "saiu" && (aindaNaoEEle(vendo, olhada) || nosCreditos(vendo));

/** Se ela já esperou demais: a TV que não ligou, não abriu ou não voltou, ou a resposta da pessoa. */
const demorou = ({ em: comecou, certoEm, antes, mistura }, em) => em - (certoEm ?? antes?.em ?? comecou) > (certoEm || mistura.pergunta ? MESMA_VEZ : ESPERA_ABRIR);

/** Se o episódio da vez acabou nesta olhada, a vez é do seguinte. Devolve {vendo, avisos}, com o que acompanhar daqui em diante. */
async function passarAVez(banco, gaveta, quemVia, vendo, { vistas, olhada }, agora) {
  const acabou = comoAcabou(vendo, vistas, olhada);
  if (!acabou) return { vendo, avisos: [] };
  const { em } = olhada;
  const avisos = await acabar(banco, gaveta, quemVia, vendo, agora);
  const seguinte = await daVez(banco, quemVia, vendo.mistura, { em, sinal: vendo.sinal, tv: vendo.tv }, agora);
  if (!seguinte) return { vendo, avisos: [...avisos, avisoDoFim(vendo.mistura)] };
  Object.assign(seguinte, { noticia: agora, olhou: em });
  const { mistura } = seguinte;
  mistura.pergunta = acabou === "fora" ? "saiu" : em - vendo.sinal > SEM_SINAL ? "sinal" : null;
  if (mistura.pergunta === "sinal") avisos.push({ id: "mistura", ...oFixo(seguinte), botoes: [["Continuar", `segue-${mistura.vez}`]] });
  return { vendo: mistura.pergunta ? seguinte : paraAbrir(seguinte), avisos };
}

/** Entrega à TV, na resposta ao ajudante, o episódio que ela ainda não recebeu, e devolve o endereço dele, ou null. O que ela mostra nessa hora fica anotado (aindaNaoEEle). */
function entregar(vendo, olhada) {
  const { em, tv, titulo, mais, posicao, ligada } = olhada;
  if (!vendo.abrir || ligada !== true || !olhada.abre) return null;
  Object.assign(vendo, { entregue: vendo.abrir, antes: { em, titulo, mais, posicao }, tv });
  delete vendo.abrir;
  return vendo.entregue;
}

/** O que uma TV diz quando não abriu: nenhum aplicativo dela conhece o endereço (FireTv.java), ou o que conhece não abriu. */
const NAO_ABRIU = /^(nenhum aplicativo|Error)/m;
/** A TV respondeu ao pedido de abrir o endereço `link`. Se ela não o abriu, a pessoa fica sabendo na hora, sem esperar a troca. */
export async function abriuOuNao(gaveta, { link, disse }) {
  const vendo = await lerJson(gaveta, "vendo");
  if (emAndamento(vendo) && vendo.mistura && vendo.entregue === link && NAO_ABRIU.test(disse)) await gaveta.guardar("vendo", JSON.stringify({ ...vendo, naoAbriu: true }));
}

/** Uma resposta ao ajudante se perdeu no caminho, e podia ser a que levava o episódio: se a TV ainda não chegou a ele, vai de novo. */
export function respostaPerdida(vendo) {
  if (vendo.entregue && !vendo.certoEm) vendo.abrir = vendo.entregue;
}

/** Em quantos segundos olhar de novo. */
function proximaOlhada(vendo) {
  const { certo, certoEm, abrir, antes, olhou, partes: [{ ms }], visto, posicao, mistura: { pergunta } } = vendo;
  if (pergunta || abrir || calouAgora(vendo)) return DE_PERTO;
  if (!certoEm) return olhou - antes.em < TROCANDO ? DE_PERTO : NO_MEIO;
  if (!certo) return NO_MEIO;
  const ate = (parte) => Math.ceil((ms * parte - visto) / 1000);
  if (ate(CREDITOS) > 0) return Math.min(NO_MEIO, Math.max(DE_PERTO, ate(CREDITOS)));
  return posicao ? Math.min(DE_PERTO, Math.max(NO_FIM, ate(1))) : DE_PERTO;
}

/**
 * Depois de cada olhada: passa a vez, entrega o seguinte à TV e diz como vai. `vistas` são as partes que acabaram nela. Devolve
 * {vendo, avisos, link, fixo, espera}: o que acompanhar daqui em diante, os avisos para mostrar, o endereço para a TV abrir, o aviso
 * que fica no celular e em quantos segundos olhar de novo. Sem o `fixo`, a mistura acabou.
 */
export async function depoisDaOlhada(banco, gaveta, quemVia, daAntes, { vistas, olhada }, agora) {
  const { vendo, avisos } = await passarAVez(banco, gaveta, quemVia, daAntes, { vistas, olhada }, agora);
  if (emAndamento(vendo) && demorou(vendo, olhada.em)) {
    avisos.push(...(await acabar(banco, gaveta, quemVia, vendo, agora)), ...avisosDeQueParou(vendo));
  }
  if (!emAndamento(vendo)) return { vendo, avisos, link: null, fixo: null, espera: null };
  const link = entregar(vendo, olhada);
  return { vendo, avisos, link, fixo: oFixo(vendo), espera: proximaOlhada(vendo) };
}

/* Dizer como vai. */

const onde = ({ servico: { s, nome } }) => noServico(s, nome);

/** Como a mistura está, em uma frase, para o aviso que fica no celular e para o app. */
export function comoEstaAMistura(vendo) {
  const { mistura: { fila, vez, pergunta }, noticia, semTv, abrir, antes, naoAbriu, olhou, certo, certoEm, visto, partes: [{ ms }] } = vendo;
  const item = oItem(vendo);
  const depois = fila[vez + 1] ? ` Depois: ${fila[vez + 1].nome}.` : " É o último da fila.";
  if (pergunta === "sinal") return `Faz mais de 4 horas que você não mexe em nada. Toque em Continuar, e abro ${nomeDele(vendo)} na TV.`;
  if (pergunta === "saiu") return `A TV não estava mais no episódio quando ele acabou. Toque em Continuar, e abro ${nomeDele(vendo)} ${onde(item)}.`;
  if (!noticia) return vez ? `Abrindo ${onde(item)}.` : "Chamando o ajudante. Se ele estiver em outro celular, leva até 15 minutos.";
  if (desligou(vendo)) return `TV desligada. Você parou em ${minutos(visto)}. Para voltar, ligue a TV e toque em Continuar.`;
  if (semTv && (semTv === "sem-wifi" || !certo)) return porqueSemTv(semTv);
  if (abrir) return `Ligue a TV: assim que ela ligar, abro o episódio ${onde(item)}.`;
  if (!certoEm) return !naoAbriu && olhou - antes.em < TROCANDO ? `Abrindo ${onde(item)}.` : `A TV não abriu sozinha. Abra o episódio ${onde(item)} pelo controle ou toque em Pular.`;
  if (certo) return `${visto < UM_MINUTO ? "Começou agora" : `${minutos(visto)} de ${minutos(ms)}`}.${depois}`;
  if (saiuDele(vendo)) return `Parei em ${minutos(visto)}, porque a TV saiu do episódio. Toque em Continuar para voltar a ele.`;
  return `Em pausa, em ${minutos(visto)}.${depois}`;
}

const rotuloDoSeguir = (vendo) => (esperaEla(vendo) ? "Continuar" : "Pular");

/** O aviso que fica no celular. O toque nele abre o app na lista, que diz o mesmo no alto. */
const oFixo = (vendo) => ({
  titulo: { sinal: "Ainda está vendo?", saiu: "O sorteio automático parou" }[vendo.mistura.pergunta] || `${nomeDele(vendo)} na TV`,
  texto: comoEstaAMistura(vendo),
  botoes: [[rotuloDoSeguir(vendo), SEGUIR], ["Parar", PARAR]],
  abrir: "#lista",
});

const aviso = ({ topico }, oQue, dizeres) => ({ id: "mistura", titulo: `O sorteio automático${topico ? ` de ${topico}` : ""} ${oQue}`, texto: dizeres, botoes: [], abrir: "#lista" });
const avisoDoFim = (mistura) => aviso(mistura, "acabou", "Passou tudo o que foi sorteado. Para mais, comece outro no app.");

/** Ela parou sozinha: a TV não abriu o episódio ou saiu dele e não voltou. De quem não respondeu à pergunta, não há o que dizer. */
function avisosDeQueParou(vendo) {
  const { mistura, certoEm, visto } = vendo;
  if (mistura.pergunta) return [];
  const porque = certoEm ? `${nomeDele(vendo)} ficou em ${minutos(visto)}.` : `A TV não ligou, ou não abriu ${nomeDele(vendo)}.`;
  return [aviso(mistura, certoEm || mistura.vez ? "parou" : "não começou", `${porque} Para seguir, comece outro no app.`)];
}

/** O que o app mostra dela: {topico, vez, total, seguir}, com o rótulo do botão que mexe na TV. */
export const aMistura = (vendo) => ({ topico: vendo.mistura.topico, vez: vendo.mistura.vez + 1, total: vendo.mistura.fila.length, seguir: rotuloDoSeguir(vendo) });
