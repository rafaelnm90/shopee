/**
 * As perguntas à pessoa sobre o que passou na TV sem ela dizer que ia ver, no aviso do ajudante e no app, e o que fazer com cada
 * resposta. O que fica guardado enquanto ela não responde é do quem_via.js.
 */

import { emFrase, sigla } from "../publico/js/episodios.js";
import { deQuandoAQuando, emBrasilia } from "./brasilia.js";
import { lerItem } from "./lista.js";
import { marcar, porVer } from "./marcas.js";
import { calar, encerrar, errouOPalpite, guardarQuemVia, lerQuemVia, ondeEle, parouEm, seguiuNele, semResposta, viuAlgoNele } from "./quem_via.js";
import { lerJson } from "./segredos.js";

const AGORA = [["Sou eu", "sou"], ["Outra coisa", "outra"], ["Não sou eu", "nao"]];
const DEPOIS = [["Era eu", "era"], ["Outra coisa", "outra"], ["Não era eu", "nao"]];
const AINDA = [["Estava", "era"], ["Não estava", "nao"]];

/** As respostas que cabem, [[rótulo, resposta], ...]: a pessoa só pode ter visto outra coisa na TV que diz apenas o streaming. */
const comOutra = (respostas, porque) => respostas.filter(([, resposta]) => resposta !== "outra" || porque === "lugar");

/** Os botões da pergunta `n` num aviso do ajudante. */
export const botoesDe = ({ n, respostas }) => respostas.map(([rotulo, resposta]) => [rotulo, `${resposta}-${n}`]);

/* Perguntar. */

/**
 * A pergunta de enquanto está passando, para o aviso que fica no celular e para o app: {n, onde, texto, respostas}. O `onde`, uma
 * frase sem o ponto, só vem quando a TV disse apenas o streaming: o título é um palpite, e ninguém afirma que ele está nela.
 */
export function perguntaDeAgora(vendo) {
  const { t, parte, duvida: { n, porque, partes } } = vendo;
  const daVez = vendo.partes[parte] || vendo.partes.at(-1);
  const pergunta = {
    lugar: `É você que voltou a ver ${t.titulo}?${daVez.episodio ? ` Se for, já deve estar no ${sigla(t, daVez)}.` : ""}`,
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

/** De madrugada, o celular não toca para perguntar: pode ser outra pessoa vendo, e ela, dormindo. */
const deMadrugada = (ms) => emBrasilia(ms).getUTCHours() < 8;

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
    const episodios = partes.filter((p) => p.episodio).map(({ temporada, episodio }) => ({ temporada, episodio }));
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
    const { t, partes, ate, seguinte } = guardada;
    if (["outra", "nao"].includes(resposta)) naoEraIsso(quemVia, guardada, resposta);
    else {
      delete quemVia.passou[t.id];
      if (!marcou) avisos.push(...(await marcar(banco, gaveta, t, partes, agora)));
      const jaPassouDisso = quemVia.parou[t.id]?.em > ate;
      if (marcou !== "parte" && !jaPassouDisso) parouEm(quemVia, t, seguinte);
    }
  } else disseOQueViu(quemVia, n, resposta, agora);
  await guardarQuemVia(gaveta, quemVia);
  return avisos;
}

/** O que passou não era aquilo, ou não era ela. Se ela viu outra coisa, dali fica o tempo no streaming, para ela dizer o quê. */
function naoEraIsso(quemVia, guardada, resposta) {
  const { n, t, tv, porque } = guardada;
  delete quemVia.passou[t.id];
  if (porque === "lugar") errouOPalpite(quemVia, t);
  const lugar = resposta === "outra" && lugarAberto(guardada);
  if (lugar) quemVia.ficou.push({ n, tv, ...lugar });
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
  const { t, tv, aberto, duvida } = vendo;
  if (["outra", "nao"].includes(resposta)) {
    encerrar(quemVia, vendo);
    naoEraIsso(quemVia, semResposta(vendo), resposta);
    if (resposta === "nao") for (const oQue of [t.id, aberto]) calar(quemVia, tv, oQue, agora);
    return [];
  }
  if (resposta === "era" && !vendo.saiuEm) {
    // A pergunta era pelo que já tinha passado. A TV voltou a ele depois disso, e agora pode ser outra pessoa.
    const dela = duvida.partes.splice(0, marcou ? duvida.partes.length : duvida.perguntadas);
    Object.assign(duvida, { perguntadas: 0, de: vendo.em });
    return marcou ? [] : marcar(banco, gaveta, t, dela, agora);
  }
  Object.assign(vendo, { duvida: null, sinal: agora });
  // Quem não viu até o fim não parou onde a TV parou.
  if (marcou === "parte") vendo.fim = "acabou";
  return marcou ? [] : marcar(banco, gaveta, t, duvida.partes, agora);
}
