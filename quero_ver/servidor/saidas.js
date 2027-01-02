/**
 * O que vai sair dos streamings (README.md, Decisões do Rafael). Até quando cada título da lista fica no que a pessoa assina, e se lá ele
 * está em português, só a API dos links sabe, e ela dá mil perguntas por mês, que são também as do Abrir. Por isso o servidor pergunta por
 * um título de cada vez, uma vez por mês, e toda semana pelo que está para sair: o streaming que renova muda a data. O que ela diz fica
 * com o título (porStreaming, no por_streaming.js), e o app o mostra; o aviso no celular sai daqui, de manhã.
 */

import { eDela, ondeVer, parteDaLista } from "../publico/js/filtros.js";
import { ateQuando, ateQuandoAqui, porStreaming } from "../publico/js/por_streaming.js";
import { NOS_LINKS, doServico, dadosDoServico, noServico } from "../publico/js/servicos.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { avisarCelulares } from "./avisos.js";
import { aQueHoras, emBrasilia } from "./brasilia.js";
import { atualizarItem, lerItem } from "./lista.js";
import { lerJson } from "./segredos.js";

const UM_DIA = 24 * 60 * 60 * 1000;
/** Nestas horas, cada batida já tem a conferência da lista e a dos episódios novos, e o plano grátis dá 10 ms de processador a cada uma. */
const [TRES_DA_MANHA, MEIO_DIA] = [3, 12];
/** Antes disto, o aviso espera: ele não acorda ninguém. */
const DEZ_DA_MANHA = 10;
/** Por quanto tempo vale a resposta guardada: a de sempre e a de um título que sai nos próximos dias. */
const VALIDADE = 30 * UM_DIA;
const VALIDADE_DO_QUE_SAI = 7 * UM_DIA;
/** A resposta guardada antes desta hora não diz nada do som. */
const COM_O_SOM_DESDE = Date.UTC(2027, 0, 2, 14, 0);
/** Sem nada a fazer, ou com a API parada, a batida só olha de novo depois disto. */
const DE_NOVO = 15 * 60 * 1000;
/** Com tantas perguntas feitas no último mês, as que sobram ficam para o Abrir e para confirmar o que está para sair. */
const CABEM = 800;
/** Com quantos dias de sobra o aviso sai: um filme cabe numa noite, e uma série, não. */
const ANTES = { filme: 7, serie: 30 };
/** Quantos nomes o aviso diz de cada streaming. */
const NOMES_NO_AVISO = 3;

/** O que a pessoa quer ver e está num destes streamings, cada um com o que já se guardou nele. */
const DA_LISTA = `
  SELECT id, dados -> 'porStreaming' AS diz, CASE dados ->> 'tipo' WHEN 'serie' THEN 'tv/' ELSE 'movie/' END || (dados ->> 'tmdb') AS titulo
  FROM itens
  WHERE id LIKE 'titulos/%' AND dados ->> 'estado' = 'quero' AND dados ->> 'tmdb' IS NOT NULL AND EXISTS (
    SELECT 1 FROM json_each(json_array(dados -> '$.onde.assinatura', dados -> '$.onde.gratis', dados -> 'deGraca', dados -> 'naAssinatura')) AS grupo,
      json_each(grupo.value) AS lugar
    WHERE lugar.value ->> 's' IN (SELECT value FROM json_each(?1)))`;

/** As respostas guardadas destes títulos, só com o que interessa aqui: os endereços, que pesam, ficam. */
const GUARDADAS = `
  SELECT titulo, em, (
    SELECT json_group_array(json_object('servico', o.value ->> 'servico', 'tipo', o.value ->> 'tipo', 'ate', o.value ->> 'ate', 'som', o.value ->> 'som'))
    FROM json_each(opcoes) AS o WHERE o.value ->> 'tipo' IN ('subscription', 'free')) AS opcoes
  FROM links WHERE titulo IN (SELECT value FROM json_each(?1))`;

/** Um deles, ao acaso: o que nunca dá certo não segura os outros. */
const algum = (lista) => lista[Math.floor(Math.random() * lista.length)];

const meusStreamings = async (banco) => (await lerItem(banco, "ajustes/geral"))?.meus || [];

/** Põe num título da lista o que a API disse dele. */
async function porNoItem(banco, id, dito) {
  const { dados } = (await banco.prepare("SELECT dados FROM itens WHERE id = ?1").bind(id).first()) || {};
  const t = tituloConferido(JSON.parse(dados ?? "null"));
  if (t) await atualizarItem(banco, id, dados, { ...t, porStreaming: dito });
}

/** Por que perguntar de novo por um título: "falta" a resposta dele, ou "vai sair" logo de um dos streamings `meus`, e a data pode ter mudado. */
function porquePerguntar(guardada, meus, agora) {
  if (!guardada || guardada.em < COM_O_SOM_DESDE) return "falta";
  const vaiSair = Object.entries(guardada.dito || {}).some(([s, { ate }]) => meus.includes(s) && ate > agora && ate - agora < (ANTES.serie + 2) * UM_DIA);
  if (vaiSair && agora - guardada.em > VALIDADE_DO_QUE_SAI) return "vai sair";
  return agora - guardada.em > VALIDADE ? "falta" : "";
}

/** Cuida de um título da lista: põe nele o que já se guardou ou, sem nenhum assim, pergunta por um à API. Diz se havia algum. */
async function cuidarDeUm(banco, guardadas, perguntar, agora) {
  const meus = (await meusStreamings(banco)).filter((s) => Object.values(NOS_LINKS).includes(s));
  if (!meus.length) return false;
  const { results: daLista } = await banco.prepare(DA_LISTA).bind(JSON.stringify(meus)).all();
  const { results: respostas } = await guardadas.prepare(GUARDADAS).bind(JSON.stringify(daLista.map(({ titulo }) => titulo))).all();
  const resposta = new Map(respostas.map(({ titulo, em, opcoes }) => [titulo, { em, dito: porStreaming(JSON.parse(opcoes)) }]));
  const atrasado = algum(daLista.filter(({ titulo, diz }) => resposta.has(titulo) && JSON.stringify(resposta.get(titulo).dito) !== (diz ?? "null")));
  if (atrasado) {
    await porNoItem(banco, atrasado.id, resposta.get(atrasado.titulo).dito);
    return true;
  }
  const faltam = daLista.map((item) => ({ ...item, porque: porquePerguntar(resposta.get(item.titulo), meus, agora) })).filter(({ porque }) => porque);
  if (!faltam.length) return false;
  const { quantas } = await guardadas.prepare("SELECT COUNT(*) AS quantas FROM links WHERE em > ?1").bind(agora - VALIDADE).first();
  const t = algum(quantas < CABEM ? faltam : faltam.filter(({ porque }) => porque === "vai sair"));
  if (!t) return false;
  await porNoItem(banco, t.id, porStreaming(await perguntar(t.titulo)));
  return true;
}

const oDia = (ms) => emBrasilia(ms).toISOString().slice(0, 10);
/** Quantos dias faltam, no calendário de Brasília: 0 é o de hoje. */
const quantosDias = (ate, agora) => Math.round((Date.parse(oDia(ate)) - Date.parse(oDia(agora))) / UM_DIA);
/** "hoje", "amanhã" ou "28/02". */
const ateODia = (ate, agora) => ["hoje", "amanhã"][quantosDias(ate, agora)] || oDia(ate).split("-").slice(1).reverse().join("/");

/** O aviso do que vai sair, no formato do showNotification, de [{t, lugar, ate}], o primeiro a sair na frente. */
function avisoDasSaidas(saem, agora) {
  const [{ t, lugar, ate }] = saem;
  if (saem.length === 1) {
    const dias = quantosDias(ate, agora);
    const [da, na] = [doServico(lugar.s, lugar.nome), noServico(lugar.s, lugar.nome)];
    return {
      titulo: dias ? `Sai ${da} ${dias === 1 ? "amanhã" : `em ${dias} dias`}: ${t.titulo}` : `Último dia ${na}: ${t.titulo}`,
      body: `Dá para ver lá até ${ateODia(ate, agora)}${dias ? "" : `, ${aQueHoras(ate)}`}. Toque para abrir.`,
      ...(t.fundo && { image: `https://image.tmdb.org/t/p/w780${t.fundo}` }),
      tag: `sai-${t.id}`,
      renotify: true,
      data: { id: t.id },
    };
  }
  const juntos = new Intl.ListFormat("pt-BR", { type: "conjunction" });
  const porLugar = Map.groupBy(saem, (sai) => `${dadosDoServico(sai.lugar.s, sai.lugar.nome).nome}, até ${ateODia(sai.ate, agora)}`);
  const frases = [...porLugar].map(([onde, aqui]) => {
    const aMais = aqui.length - NOMES_NO_AVISO;
    const nomes = aqui.map((sai) => sai.t.titulo);
    return `${onde}: ${juntos.format(aMais > 0 ? [...nomes.slice(0, NOMES_NO_AVISO), `mais ${aMais}`] : nomes)}.`;
  });
  return { titulo: `${saem.length} títulos da sua lista vão sair`, body: frases.join(" "), tag: "vao-sair", renotify: true, data: {} };
}

/**
 * Avisa do que está para sair e a pessoa ainda não viu: uma vez com dias de sobra e outra no último. `ditos` é o que já se disse de cada um,
 * {id: [ate, "antes" ou "fim"]}, e devolve como ele fica, ou null, quando o aviso não chegou a nenhum celular e vale tentar outra vez.
 */
async function avisar(banco, gaveta, ditos, agora) {
  const { results } = await banco.prepare(`
    SELECT dados FROM itens WHERE id LIKE 'titulos/%' AND dados ->> 'estado' = 'quero' AND EXISTS (
      SELECT 1 FROM json_each(dados -> 'porStreaming') WHERE value ->> 'ate' BETWEEN ?1 AND ?2)`).bind(agora, agora + (ANTES.serie + 1) * UM_DIA).all();
  const meus = await meusStreamings(banco);
  const ficam = {};
  const saem = [];
  for (const t of results.map(({ dados }) => tituloConferido(JSON.parse(dados)))) {
    const ate = t && parteDaLista(t) === "quero" && ateQuando(t, meus, agora);
    const dias = ate && quantosDias(ate, agora);
    if (!ate || dias > ANTES[t.tipo]) continue;
    const vez = dias ? "antes" : "fim";
    const [deQuando, qual] = ditos[t.id] || [];
    ficam[t.id] = [ate, vez];
    // A data que mudou é outra saída.
    if (deQuando !== ate || qual !== vez) saem.push({ t, ate, lugar: ondeVer(t, meus).find((s) => eDela(s, meus) && ateQuandoAqui(t, s, agora) === ate) });
  }
  if (!saem.length) return ficam;
  return (await avisarCelulares(banco, gaveta, avisoDasSaidas(saem.sort((a, b) => a.ate - b.ate), agora))) ? ficam : null;
}

/**
 * A batida do relógio. `guardadas` é o banco das respostas da API, e `perguntar(titulo)` lhe pergunta por um ("movie/603") e as devolve. Na
 * gaveta ficam o `dia` do último aviso, o que ele já disse e, em `em`, desde quando não há o que fazer.
 */
export async function cuidarDasSaidas(banco, guardadas, gaveta, perguntar, agora) {
  const la = emBrasilia(agora);
  const [dia, hora] = [la.toISOString().slice(0, 10), la.getUTCHours()];
  const como = (await lerJson(gaveta, "saidas")) || {};
  const anotar = (novo) => gaveta.guardar("saidas", JSON.stringify({ ...como, ...novo }));
  if (hora >= DEZ_DA_MANHA && como.dia !== dia) {
    const ditos = await avisar(banco, gaveta, como.ditos || {}, agora);
    return ditos && anotar({ dia, ditos });
  }
  if ((hora >= TRES_DA_MANHA && hora < MEIO_DIA) || agora < (como.em || 0) + DE_NOVO) return;
  // A recusa da API, que vem com o motivo, não é defeito: daqui a pouco ele tenta outra vez.
  const fez = await cuidarDeUm(banco, guardadas, perguntar, agora).catch((erro) => (erro.motivo ? false : console.error("saída não conferida:", erro.message)));
  if (!fez) await anotar({ em: agora });
}
