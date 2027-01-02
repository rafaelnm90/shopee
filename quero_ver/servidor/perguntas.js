/**
 * As perguntas à pessoa sobre o que passou na TV sem ela dizer que ia ver, quando há dúvida, no aviso do ajudante e no app, e o que
 * fazer com cada resposta. O que fica guardado enquanto ela não responde é do quem_via.js.
 */

import { emFrase, oEpisodio, sigla } from "../publico/js/episodios.js";
import { deQuandoAQuando, emBrasilia } from "./brasilia.js";
import { lerItem } from "./lista.js";
import { desmarcar, marcar, porVer } from "./marcas.js";
import {
  calar, eEla, encerrar, errouOPalpite, guardarQuemVia, lerQuemVia, naoEraEla, ninguemDisse, ondeEle, ouvirDeNovo, parouEm, seguiuNele, semResposta, viuAlgoNele,
} from "./quem_via.js";
import { lerJson } from "./segredos.js";

const AGORA = [["Sou eu", "sou"], ["Outra coisa", "outra"], ["Não sou eu", "nao"]];
const DEPOIS = [["Era eu", "era"], ["Outra coisa", "outra"], ["Não era eu", "nao"]];
const AINDA = [["Estava", "era"], ["Não estava", "nao"]];

/** As respostas que cabem, [[rótulo, resposta], ...]: a pessoa só pode ter visto outra coisa na TV que diz apenas o streaming. */
const comOutra = (respostas, porque) => respostas.filter(([, resposta]) => resposta !== "outra" || porque === "lugar");

/**
 * Do que conta como dela sem ela ter dito nada, a única resposta que falta, {n, respostas}: que não é ela. Vale também para o que veio na
 * TV depois do que ela disse que via: o controle pode ter mudado de mão. Null é que não há o que negar.
 */
export const podeNaoSer = (vendo) => (ninguemDisse(vendo) && !vendo.duvida ? { n: vendo.em, respostas: [["Não sou eu", "nao"]] } : null);

/** Os botões da pergunta `n` num aviso do ajudante. */
export const botoesDe = ({ n, respostas }) => respostas.map(([rotulo, resposta]) => [rotulo, `${resposta}-${n}`]);

/* Perguntar. */

/**
 * Se o Sou eu ainda não basta para marcar: no palpite de uma série, o que deu tempo de acabar pode não ser o que ela viu, e só ela sabe
 * em qual episódio está (README.md, Decisões do Rafael).
 */
export const faltaOEpisodio = ({ duvida, partes }) => duvida?.porque === "lugar" && Boolean(duvida.partes.length && partes[0].episodio);

/**
 * A pergunta de enquanto está passando, para o aviso que fica no celular e para o app: {n, onde, texto, respostas}. O `onde`, uma
 * frase sem o ponto, só vem quando a TV disse apenas o streaming: o título é um palpite, e ninguém afirma que ele está nela.
 */
export function perguntaDeAgora(vendo) {
  const { t, duvida: { n, porque, partes } } = vendo;
  const [parou] = vendo.partes;
  const pergunta = {
    lugar: `É você que voltou a ver ${t.titulo}?${parou.episodio ? ` Da última vez, ficou no ${sigla(t, parou)}.` : ""}`,
    nome: "É você que está vendo?",
    tempo: "Já faz mais de 4 horas. Ainda é você que está vendo?",
  }[porque];
  const guardei = partes.length ? `Já guardei ${emFrase(t, partes)}, e pergunto no fim.` : "Sem resposta, guardo o que passar e pergunto no fim.";
  return { n, onde: porque === "lugar" ? `A TV está ${ondeEle(vendo)}` : null, texto: `${pergunta} ${guardei}`, respostas: comOutra(AGORA, porque) };
}

/**
 * A pergunta pelo que já passou: {n, pergunta, texto, respostas}. O `texto` é uma frase sem o ponto: "Passou na TV ontem, das 21h às
 * 22h30" ou, na que só diz o streaming, "A TV ficou na HBO Max das 21h às 22h30".
 */
function perguntaDeDepois(t, { n, porque, onde, de, ate }, agora) {
  const passou = { lugar: `A TV ficou ${onde}`, nome: "Passou na TV", tempo: `A TV seguiu ${onde}` }[porque];
  const tempo = porque === "tempo";
  return {
    n,
    pergunta: tempo ? `Você ainda estava vendo ${t.titulo}?` : `Era você vendo ${t.titulo}?`,
    texto: `${passou} ${deQuandoAQuando(de, ate, agora)}`,
    respostas: tempo ? AINDA : comOutra(DEPOIS, porque),
  };
}

const daLista = async (banco, t) => (await lerItem(banco, `titulos/${t.id}`)) || t;

/** De madrugada, o celular não toca pelo que ela não disse que ia ver: pode ser outra pessoa vendo, e ela, dormindo. */
export const deMadrugada = (ms) => emBrasilia(ms).getUTCHours() < 8;

/**
 * O aviso que pergunta, uma vez, pelo que passou sem resposta: o que está guardado e o `saiu`, que o ajudante ainda acompanha, mas já
 * não está na TV.
 */
export async function perguntar(banco, quemVia, saiu, agora) {
  if (deMadrugada(agora)) return [];
  const avisos = [];
  for (const [dona, duvida] of [...Object.values(quemVia.passou).map((guardada) => [guardada, guardada]), ...(saiu?.duvida ? [[saiu.duvida, semResposta(saiu)]] : [])]) {
    if (duvida.partes.length <= duvida.perguntadas) continue;
    dona.perguntadas = duvida.partes.length;
    const t = await daLista(banco, duvida.t);
    const partes = porVer(t, duvida.partes);
    if (!partes.length) continue;
    const feita = perguntaDeDepois(t, duvida, agora);
    const deu = partes[0].episodio ? `: ${duvida.porque === "nome" ? "" : "deu para "}${emFrase(t, partes)}` : "";
    const marco = `Se ${duvida.porque === "tempo" ? "estava" : "era você"}, marco ${partes.length > 1 ? "todos" : "como visto"}.`;
    avisos.push({ id: `era-${duvida.n}`, titulo: feita.pergunta, texto: `${feita.texto}${deu}. ${marco}`, botoes: botoesDe(feita), abrir: `#t-${t.id}` });
  }
  return avisos;
}

/**
 * O que passou na TV e ainda não tem resposta, para o app perguntar, do mais antigo ao mais novo: a pergunta de cada um, com {t,
 * episodios, aberto}. O `aberto`, {s, nome, de, ate}, só vem quando a TV disse apenas o streaming. O `saiu` é como no `perguntar`.
 */
export async function oQuePassou(banco, quemVia, saiu, agora) {
  const perguntas = [];
  const duvidas = [...Object.values(quemVia.passou), ...(saiu?.duvida && !saiu.fim ? [semResposta(saiu)] : [])];
  for (const duvida of duvidas.sort((a, b) => a.ate - b.ate)) {
    const t = await daLista(banco, duvida.t);
    const partes = porVer(t, duvida.partes);
    if (!partes.length) continue;
    const feita = perguntaDeDepois(t, duvida, agora);
    const episodios = partes.filter((p) => p.episodio).map(oEpisodio);
    perguntas.push({ ...feita, texto: `${feita.texto}.`, t, episodios, aberto: duvida.porque === "lugar" ? lugarAberto(duvida) : null });
  }
  return perguntas;
}

/** Em que streaming a TV estava, e de quando a quando. */
function lugarAberto({ servicos, aberto, de, ate }) {
  const servico = servicos.find(({ s }) => s === aberto);
  return servico ? { ...servico, de, ate } : null;
}

/* Responder. */

/**
 * A resposta dela à pergunta `n`: "sou" eu que estou vendo, "era" eu que vi o que passou, "outra" coisa, que ela ainda vai dizer
 * qual, ou "nao". Quem marca na lista é daqui, a não ser que o app já tenha marcado (`marcou`): "tudo" o que passou ou só uma
 * "parte", até onde ela viu. Devolve os avisos do que foi marcado, ou null para o pedido torto; os do que ainda está na TV ficam
 * para a próxima olhada.
 */
export async function respondeu(banco, gaveta, { n, resposta, marcou }, agora = Date.now()) {
  if (!Number.isInteger(n) || !["sou", "era", "outra", "nao"].includes(resposta)) return null;
  const avisos = [];
  const quemVia = await lerQuemVia(gaveta, agora);
  const vendo = await lerJson(gaveta, "vendo");
  const guardada = Object.values(quemVia.passou).find((duvida) => duvida.n === n);
  if (vendo && !vendo.fim && vendo.duvida?.n === n) {
    vendo.avisos = [...(vendo.avisos || []), ...(await respondeuNaHora(banco, gaveta, quemVia, vendo, { resposta, marcou }, agora))];
    await gaveta.guardar("vendo", JSON.stringify(vendo));
  } else if (guardada) {
    const { t, tv, partes, ate, seguinte } = guardada;
    const lugar = lugarAberto(guardada);
    if (["outra", "nao"].includes(resposta)) naoEraIsso(quemVia, guardada, resposta, lugar && { n, tv, ...lugar });
    else {
      delete quemVia.passou[t.id];
      if (!marcou) avisos.push(...(await marcar(banco, gaveta, t, partes, agora)));
      const jaPassouDisso = quemVia.parou[t.id]?.em > ate;
      if (marcou !== "parte" && !jaPassouDisso) parouEm(quemVia, t, seguinte);
    }
  } else if (resposta !== "nao" || !(await naoSouEu(banco, gaveta, quemVia, vendo, n, agora))) disseOQueViu(quemVia, n, resposta, agora);
  await guardarQuemVia(gaveta, quemVia);
  return avisos;
}

/**
 * O que contava como dela desde a hora `vez` não era: sai da lista tudo o que foi marcado então e, se foi a última vez em que se
 * acompanhou algo, ninguém mais conta aquilo enquanto a TV continuar nele. Devolve false se não houve nada nessa hora.
 */
async function naoSouEu(banco, gaveta, quemVia, vendo, vez, agora) {
  const marcas = (await lerJson(gaveta, "marcas")) || [];
  const dessa = marcas.filter((marca) => marca.vez === vez);
  await desmarcar(banco, gaveta, marcas, dessa, agora);
  if (vendo?.em !== vez || !ninguemDisse(vendo)) return dessa.length > 0;
  naoEraEla(quemVia, vendo);
  vendo.negada = dessa.map(({ episodio = {} }) => episodio);
  for (const oQue of [vendo.t.id, vendo.aberto]) calar(quemVia, vendo.tv, oQue, agora);
  await gaveta.guardar("vendo", JSON.stringify(vendo));
  return true;
}

/** A ação do Sou eu que volta atrás no Não sou eu, com o nome da TV. */
export const SOU_EU_SIM = "ouvir";

/**
 * O Não sou eu desta `tv` foi um toque errado. O que se acompanhava nela segue de onde estava, com o que tinha saído da lista, e agora foi
 * ela quem disse que é ela; do que veio depois, já se pode contar. Devolve os avisos do que foi marcado de novo.
 */
export async function souEuSim(banco, gaveta, tv, agora = Date.now()) {
  const quemVia = await lerQuemVia(gaveta, agora);
  ouvirDeNovo(quemVia, tv);
  const vendo = await lerJson(gaveta, "vendo");
  const avisos = [];
  if (vendo?.negada && vendo.tv === tv) {
    const { negada, fim, ...volta } = vendo;
    const respondida = volta.duvida && (await respondeuNaHora(banco, gaveta, quemVia, volta, { resposta: "sou" }, agora));
    eEla(volta, agora);
    avisos.push(...(respondida || (await marcar(banco, gaveta, volta.t, negada, agora, volta))));
    await gaveta.guardar("vendo", JSON.stringify(volta));
  }
  await guardarQuemVia(gaveta, quemVia);
  return avisos;
}

/** O que passou não era aquilo, ou não era ela. Se ela viu outra coisa, fica o tempo da TV naquele `lugar`, para ela dizer o quê. */
function naoEraIsso(quemVia, { t, porque }, resposta, lugar) {
  delete quemVia.passou[t.id];
  if (porque === "lugar") errouOPalpite(quemVia, t);
  if (resposta === "outra" && lugar) quemVia.ficou.push(lugar);
}

/** Ela já disse o que viu no streaming que ficou aberto. Se não foi nada, e a TV ainda está nele, é outra pessoa que vê. */
function disseOQueViu(quemVia, n, resposta, agora) {
  const lugar = quemVia.ficou.find((f) => f.n === n);
  if (!lugar) return;
  if (resposta === "nao" && seguiuNele(quemVia, { tv: lugar.tv, em: agora }, lugar.s) === lugar) calar(quemVia, lugar.tv, lugar.s, agora);
  viuAlgoNele(quemVia, lugar.s, resposta !== "nao");
  quemVia.ficou = quemVia.ficou.filter((f) => f !== lugar);
}

/** A resposta sobre o que o ajudante ainda está acompanhando. Devolve os avisos do que foi marcado. */
async function respondeuNaHora(banco, gaveta, quemVia, vendo, { resposta, marcou }, agora) {
  const { t, tv, aberto, certoEm, duvida } = vendo;
  if (["outra", "nao"].includes(resposta)) {
    encerrar(quemVia, vendo);
    naoEraIsso(quemVia, { t, porque: duvida.porque }, resposta, duvida.nele && { ...duvida.nele, ate: certoEm, adivinhar: undefined });
    // A resposta é sobre agora: o que passou noutro dia ainda espera a dele.
    if (duvida.antes) quemVia.passou[t.id] = duvida.antes;
    if (resposta === "nao") {
      for (const oQue of [t.id, aberto]) calar(quemVia, tv, oQue, agora);
      vendo.negada = [];
    }
    return [];
  }
  if (resposta === "era" && !vendo.saiuEm) {
    // A pergunta era pelo que já tinha passado. A TV voltou a ele depois disso, e agora pode ser outra pessoa.
    const dela = duvida.partes.splice(0, marcou ? duvida.partes.length : duvida.perguntadas);
    Object.assign(duvida, { perguntadas: 0, de: vendo.em });
    return marcou ? [] : marcar(banco, gaveta, t, dela, agora);
  }
  // O Sou eu ao palpite diz que é ela, e não o que viu: o que deu tempo de acabar segue esperando a resposta.
  const falta = resposta === "sou" && faltaOEpisodio(vendo);
  if (falta) quemVia.passou[t.id] = semResposta(vendo);
  eEla(vendo, agora);
  // Quem não viu até o fim não parou onde a TV parou.
  if (marcou === "parte") vendo.fim = "acabou";
  return marcou || falta ? [] : marcar(banco, gaveta, t, duvida.partes, agora);
}
