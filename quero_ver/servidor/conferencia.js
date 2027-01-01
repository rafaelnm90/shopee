/**
 * A conferência da lista (README.md, Decisões do Rafael). Todo dia, das três da manhã em diante, o servidor busca de novo a ficha de um
 * título a cada batida do relógio: em que streamings ele está hoje e o que mais mudou nele. O que chegou a um streaming da pessoa vai num
 * aviso só, de manhã.
 *
 * O app sabe fazer a mesma conferência (conferirOnde, no nucleo.js), mas só enquanto está na tela: com centenas de títulos ela leva
 * minutos, e quem o abre depressa não a veria acabar. Ele fica com o que passar um dia e meio sem a daqui.
 */

import { episodiosDe } from "../publico/js/episodios.js";
import { comAFichaNova } from "../publico/js/ficha_nova.js";
import { eDela, ondeVer } from "../publico/js/filtros.js";
import { noServico } from "../publico/js/servicos.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { fonteTmdb } from "../publico/js/tmdb.js";
import { avisarCelulares } from "./avisos.js";
import { emBrasilia } from "./brasilia.js";
import { atualizarItem, lerItem } from "./lista.js";
import { lerJson } from "./segredos.js";

const TRES_DA_MANHA = 3;
/** Antes disto, o aviso do que chegou espera: ele não acorda ninguém. */
const DEZ_DA_MANHA = 10;
/** Quantos nomes o aviso diz de cada streaming. */
const NOMES_NO_AVISO = 3;

/** Os ids dos títulos que não foram conferidos desde esta hora: os que nunca foram na frente, e depois os de conferência mais antiga. */
async function osDeHoje(banco, desde) {
  const { results } = await banco.prepare(`
    SELECT id FROM itens
    WHERE id LIKE 'titulos/%' AND dados ->> 'tmdb' IS NOT NULL AND coalesce(dados ->> 'ondeEm', 0) < ?1
    ORDER BY dados ->> 'ondeEm'`).bind(desde).all();
  return results.map(({ id }) => id);
}

const meusStreamings = async (banco) => (await lerItem(banco, "ajustes/geral"))?.meus || [];
const nosMeus = (t, meus) => ondeVer(t, meus).filter((s) => eDela(s, meus));

/**
 * A ficha nova da série com os episódios que a lista já conhecia. Quem cuida deles é a conferência das dez (episodios_novos.js), que só
 * avisa do que saiu se a série ainda estiver como a pessoa a deixou. Ela olha as que não acabaram, e a que tinha acabado e voltou é uma.
 */
function semOQueSaiu(ficha, antes) {
  if (antes.tipo !== "serie" || !antes.completo || (antes.terminou && ficha.terminou)) return ficha;
  const { porTemporada, segueContando, proximoEm } = antes;
  return { ...ficha, porTemporada, segueContando, proximoEm, terminou: false };
}

/**
 * Confere um título e guarda a ficha nova. Diz se agora a pessoa pode vê-lo num streaming dela, e antes não podia. A série sem episódio
 * nenhum ainda não se pode ver: dela, quem avisa é o primeiro que sair.
 */
async function conferir(banco, fonte, id, agora) {
  const { dados } = await banco.prepare("SELECT dados FROM itens WHERE id = ?1").bind(id).first();
  const antes = tituloConferido(JSON.parse(dados));
  // A pessoa o tirou da lista depois das três.
  if (!antes) return false;
  const meus = await meusStreamings(banco);
  const t = { ...comAFichaNova(antes, semOQueSaiu(await fonte.detalhar(antes, { soConfere: true }), antes), meus, agora), ondeEm: agora };
  await atualizarItem(banco, id, dados, t);
  return t.chegou?.em === agora && !nosMeus(antes, meus).length && (t.tipo === "filme" || episodiosDe(t).length > 0);
}

/**
 * O aviso do que chegou hoje, no formato do showNotification; null quando não sobrou o que dizer. O toque nele abre a ficha ou, quando são
 * vários, o app.
 */
async function avisoDoQueChegou(banco, ids) {
  const { results } = await banco.prepare("SELECT dados FROM itens WHERE id IN (SELECT value FROM json_each(?1))").bind(JSON.stringify(ids)).all();
  const meus = await meusStreamings(banco);
  const chegaram = results.map(({ dados }) => tituloConferido(JSON.parse(dados))).filter((t) => t?.estado === "quero").flatMap((t) => {
    const lugar = nosMeus(t, meus).find(({ s }) => s === t.chegou?.s);
    // Do Claro, só a página de lá diz se o título vem no plano: sem ela, ainda não se sabe.
    return lugar && (lugar.s !== "claro" || lugar.link) ? [[noServico(lugar.s, lugar.nome), t]] : [];
  });
  if (!chegaram.length) return null;
  const [[onde, t]] = chegaram;
  if (chegaram.length === 1) {
    return {
      titulo: `Chegou ${onde}: ${t.titulo}`,
      body: "Está na sua lista. Toque para abrir.",
      ...(t.fundo && { image: `https://image.tmdb.org/t/p/w780${t.fundo}` }),
      tag: t.id,
      renotify: true,
      data: { id: t.id },
    };
  }
  const juntos = new Intl.ListFormat("pt-BR", { type: "conjunction" });
  const porLugar = Map.groupBy(chegaram, ([onde]) => onde);
  const frases = [...porLugar].map(([onde, aqui]) => {
    const nomes = aqui.map(([, t]) => t.titulo);
    const aMais = nomes.length - NOMES_NO_AVISO;
    return `${onde[0].toUpperCase()}${onde.slice(1)}: ${juntos.format(aMais > 0 ? [...nomes.slice(0, NOMES_NO_AVISO), `mais ${aMais}`] : nomes)}.`;
  });
  return { titulo: `Chegaram ${chegaram.length} títulos da sua lista`, body: frases.join(" "), tag: "chegaram", renotify: true, data: {} };
}

/** A batida do relógio. `perguntar` é a pergunta ao TMDB (caminho, params). Na gaveta ficam quem falta conferir no dia e quem chegou. */
export async function conferirALista(banco, gaveta, perguntar, agora) {
  // O dia da pessoa é o de Brasília.
  const la = emBrasilia(agora);
  const [dia, hora] = [la.toISOString().slice(0, 10), la.getUTCHours()];
  if (hora < TRES_DA_MANHA) return;
  const fonte = fonteTmdb({ perguntar, relogio: () => ({ dia, hora }) });
  const guardar = (faltam, chegaram) => gaveta.guardar("conferencia", JSON.stringify({ dia, faltam, chegaram }));
  const guardado = await lerJson(gaveta, "conferencia");
  // A ficha de antes de o app mudar a conta de um dado dela também é refeita, mesmo a de hoje.
  if (guardado?.dia !== dia) return guardar(await osDeHoje(banco, Math.max(Date.parse(`${dia}T00:00-03:00`), fonte.fichasDesde)), []);
  const { faltam: [id, ...outros], chegaram } = guardado;
  if (id) {
    // Ele sai da fila antes da pergunta: o que falhar não segura os outros, e amanhã é o primeiro.
    await guardar(outros, chegaram);
    const chegou = await conferir(banco, fonte, id, agora).catch((erro) => console.error("título não conferido:", erro.message));
    if (chegou) await guardar(outros, [...chegaram, id]);
  } else if (chegaram.length && hora >= DEZ_DA_MANHA) {
    const aviso = await avisoDoQueChegou(banco, chegaram);
    // O que não chegou a nenhum celular vai de novo na batida seguinte.
    if (!aviso || (await avisarCelulares(banco, gaveta, aviso))) await guardar([], []);
  }
}
