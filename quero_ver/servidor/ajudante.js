/**
 * O ajudante: um aplicativo pequeno no celular da pessoa (ajudante/), que olha pela rede de casa o que cada TV dela está
 * mostrando e conta aqui. Ele só olha, mostra os avisos que vêm prontos daqui e devolve o toque nos botões deles. Quem sabe o
 * que ela foi ver, conta quanto passou na TV (contagem.js), pergunta se era ela quando há dúvida (perguntas.js), marca
 * sozinho no fim e põe na TV o episódio seguinte da mistura (mistura.js) é esta parte: assim ela melhora sem ninguém instalar o
 * aplicativo de novo.
 *
 * Na gaveta dos segredos ficam `vendo` (o que está sendo visto na TV), `quem-via` (o que ela parou no meio e o que passou sem
 * resposta), `marcas` (o que o ajudante marcou por último, para o Desfazer), `tv-contou` e `tv-cru` (o que a TV foi contando,
 * para descobrir como cada aplicativo dela fala).
 */

import { MAIS_SEGUIDOS, PARTE_VISTA, mesmoEpisodio, oEpisodio, sigla, vemAntes } from "../publico/js/episodios.js";
import { noServico } from "../publico/js/servicos.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { MAIOR_LEITURA, anotarOQueAbriu, faltaADuracao, lerAFundo, oQueLer } from "./a_fundo.js";
import { descobrir, retomar } from "./achar.js";
import { DIZER, cartoesDa, comoConto, comoEsta, emPalavras, soImagina } from "./como_esta.js";
import {
  EM_TEMPO_REAL, MESMA_VEZ, SEM_SINAL, TROCANDO, UM_MINUTO, acabouNoRelogio, calouAgora, comoAcabou, contaEmTempoReal, desligou, novaDuvida, oTempo, ouvirSeDesligou, passar, saiu, tvDaVez,
} from "./contagem.js";
import { DEVOLVER, TIRAR, comAsTeclas, comOControle, esquecerATecla, oQueSabe, podeVerEmTempoReal, poeNoAlto, rotuloDoParar } from "./controle.js";
import { DO_TIMER, algumCorre, apagaram, comOsTimers, ehOUltimo, guardarTimers, mexerNoTimer, osTimers, passarTimers, quandoDesliga } from "./desligar.js";
import { abriuOuNao, aindaNaoEEle, buscarOEndereco, entregar, largarOEndereco, naoTomarATv, paraAbrir, podeAcordar, respostaPerdida } from "./entrega.js";
import { aprenderAAbrir, comATela, faltaEspiar, oDeAntes, pedidosPara, procurarNaTela, quandoFotografar, seguirATela } from "./lg.js";
import { DO_GOSTO, comNome, desmarcar, dizerSeGostou, marcar, naoEraEu } from "./marcas.js";
import { aMistura, depoisDaOlhada, jaPassa, naoLargaATv, seguirMistura } from "./mistura.js";
import { lembrarDosTirados, porNoAlto, tirarOuPor } from "./no_alto.js";
import { SOU_EU_SIM, botoesDe, deMadrugada, faltaOEpisodio, oQuePassou, perguntaDeAgora, perguntar, podeNaoSer, respondeu, souEuSim } from "./perguntas.js";
import {
  abertoAgora, calado, comOEscrito, comecar, daquiEmDiante, descalar, disseOQueVe, emAberto, encerrar, ficouNele, guardarQuemVia, guardouDemais, lembrarDoEscrito, lerQuemVia, naoAdivinhar, ninguemDisse, ondeFicou, ondeParou,
  ouvirOSilencio, saiuDosOutros, seguiuNele, soOLugar,
} from "./quem_via.js";
import { iguais, lerJson, marcaDo, sortear } from "./segredos.js";
import {
  abreNela, abreSozinha, acordaSozinha, anotarNoDiario, aprenderVizinhas, codigosDe, deOndeSaiu, ehEste, inteiro, mexeNaLg, nomeDoServico, olhadaCerta, pelaDepuracao, servicoDa, soElaAqui,
  texto,
} from "./tv.js";
import { acabar, emAndamento, estaNela, guardarOsDois, minutos, pararEste } from "./vendo.js";

/**
 * Quanto o ajudante espera a TV chegar ao streaming. Depois, ele espera que ela volte (MESMA_VEZ), e menos quando ninguém disse que é a
 * pessoa que está vendo.
 */
const ESPERA_COMECAR = 60 * UM_MINUTO;
const ESPERA_NA_DUVIDA = 10 * UM_MINUTO;
/** O que já estava na TV na hora do toque não toma o lugar do que a pessoa disse que ia ver; o que segue nela depois disto, sim. */
const ESPERA_TROCAR = 10 * UM_MINUTO;
/** Sem notícia por este tempo, o ajudante se perdeu: quem pergunta é o app, ou o aviso do celular. A primeira pode demorar mais, quando ele está em outro celular e só olha a TV na hora marcada. */
const SEM_NOTICIA = 10 * UM_MINUTO;
const SEM_A_PRIMEIRA = 20 * UM_MINUTO;
/** O toque no Vamos assistir chama o ajudante, que pode falar com o servidor antes do app. */
const ESPERA_O_APP = 2 * UM_MINUTO;
/** Depois do toque, por este tempo, ela está na frente da TV, ligando ou escolhendo: ele olha de perto. */
const NO_COMECO = 5 * UM_MINUTO;
const VALIDADE_DO_CONVITE = 15 * UM_MINUTO;
const MAIS_OLHADAS = 500;
const MAIS_TVS = 20;
const MAIS_APLICATIVOS = 200;
const PARADOS_GUARDADOS = 20;

/**
 * De quanto em quanto tempo o ajudante olha a TV, em segundos: enquanto o app não conta o que é, até começar, quando ela para de
 * responder, enquanto a pessoa vê e, sozinho, no resto do dia.
 */
const LOGO = 5;
const ATE_COMECAR = 10;
const SERA_QUE_DESLIGOU = 15;
const DE_NOVO = 60;
const DORMIR = 15 * 60;
/** O mesmo no streaming que não conta o que toca: o nome só fica na tela com os controles do vídeo, e é preciso olhar mais para o achar. */
const LENDO = 5 * 60;
/** A primeira versão do ajudante que lê a tela da TV. */
const SABE_LER = 6;
/** A primeira que põe à parte, na tela dela, as TVs que não achou. */
const SEPARA_AS_DE_LONGE = 12;

export const TABELAS_DO_AJUDANTE = [
  "CREATE TABLE IF NOT EXISTS ajudantes (marca TEXT PRIMARY KEY, nome TEXT NOT NULL, desde INTEGER NOT NULL, tv TEXT NOT NULL DEFAULT '', tipo TEXT NOT NULL DEFAULT '', versao INTEGER NOT NULL DEFAULT 0, noticia INTEGER NOT NULL DEFAULT 0)",
];

/* Ligar e desligar. */

/** O convite com que o aplicativo se liga a este app, e a hora dele: o Quero Ver o entrega no próprio celular, e vale uma vez só. */
export async function convidar(gaveta, agora = Date.now()) {
  const convite = sortear(16);
  await gaveta.guardar("ajudante-convite", JSON.stringify({ convite, ate: agora + VALIDADE_DO_CONVITE }));
  return { convite, em: agora };
}

/** Troca o convite pelo passe do ajudante, que só serve para contar o que a TV mostra. Null é o convite que não vale. `antes` é a marca de quem já estava ligado e se liga de novo. */
export async function ligar(banco, gaveta, antes, { convite, nome }, agora = Date.now()) {
  const guardado = await lerJson(gaveta, "ajudante-convite");
  if (typeof convite !== "string" || !guardado || guardado.ate < agora || !iguais(convite, guardado.convite)) return null;
  await gaveta.guardar("ajudante-convite", "null");
  const passe = sortear(32);
  await banco.prepare("INSERT INTO ajudantes (marca, nome, desde) VALUES (?1, ?2, ?3)").bind(await marcaDo(passe), texto(nome, 60) || "Celular", agora).run();
  if (antes) await sair(banco, antes);
  return passe;
}

/** A pessoa desligou o ajudante no próprio aplicativo. */
export const sair = (banco, quem) => banco.prepare("DELETE FROM ajudantes WHERE marca = ?1").bind(quem).run();

/** A marca de quem está falando, se for um ajudante ligado. */
export async function ajudanteDo(banco, pedido) {
  const passe = (pedido.headers.get("authorization") || "").match(/^Bearer ([0-9a-f]{64})$/)?.[1];
  const marca = passe && (await marcaDo(passe));
  return marca && (await banco.prepare("SELECT marca FROM ajudantes WHERE marca = ?1").bind(marca).first()) ? marca : null;
}

/**
 * Os ligados, do mais antigo ao mais novo: {nome, tv, tipo, versao, desde, noticia, abre, abreUm}, com o `abre` se uma TV dele passa os
 * episódios sozinha, um atrás do outro, e o `abreUm` se ela abre ao menos o que a pessoa escolheu.
 */
export async function ajudantes(banco) {
  const { results } = await banco.prepare("SELECT nome, tv, tipo, versao, desde, noticia FROM ajudantes ORDER BY desde").all();
  return results.map((a) => {
    const alguma = (sabe) => (a.tipo || "").split(", ").some((tipo) => sabe(tipo, a.versao));
    return { ...a, abre: alguma(abreSozinha), abreUm: alguma(abreSozinha) || alguma(mexeNaLg) };
  });
}
/** Desliga pelo app o ajudante que se ligou na hora `desde`. */
export const desligar = (banco, { desde }) => banco.prepare("DELETE FROM ajudantes WHERE desde = ?1").bind(inteiro(desde)).run();

/* O que a pessoa foi ver. */

/**
 * O que ela foi ver na TV, no lugar do que estivesse guardado: {em, t, servicos: [{s, nome}], partes: [{temporada, episodio, solto,
 * ms, semIntervalos}]}, uma parte só no filme e uma para cada episódio na série, com o `solto` nos que ela vê ao acaso (episodios.js) e,
 * onde há comerciais, o tempo sem eles (oTempo, na contagem.js). Quem já estava vendo diz também quanto já viu da primeira, `ja`, em ms,
 * e em que streaming aberto, o `n` do abertoAgora (quem_via.js). O `abrir` é o que uma TV deve abrir sozinha (entrega.js). Com o
 * `trocar`, no lugar do `em`, as partes são o que passa de verdade na série que já está na TV. Sem o título, ela desistiu do que tem o
 * `id` ou, sem ele, do que estiver nela. Devolve false para o pedido torto.
 */
export async function foiVerNaTv(banco, gaveta, { em, t, id, servicos, partes, trocar, abrir, n = null, ja = null }, agora = Date.now()) {
  if (t === null) {
    await parar(gaveta, agora, id);
    return true;
  }
  const certas = (Array.isArray(partes) ? partes : []).slice(0, MAIS_SEGUIDOS).map((p) => ({ ...(p?.episodio && oEpisodio(p)), ...oTempo(p || {}) }));
  const certa = ({ solto, ...p }) => Object.values(p).every((n) => inteiro(n) !== null) && p.ms >= UM_MINUTO && !(p.semIntervalos > p.ms);
  const conferido = tituloConferido(t);
  if (!conferido || !(trocar || Number.isInteger(em)) || !certas.length || !certas.every(certa)) return false;
  if (ja !== null && (inteiro(ja) === null || ja >= certas[0].ms * PARTE_VISTA)) return false;
  if (trocar) {
    const antes = await lerJson(gaveta, "vendo");
    if (emAndamento(antes) && antes.t.id === conferido.id) await trocarPartes(banco, gaveta, await lerQuemVia(gaveta, agora), antes, { partes: certas, ja }, agora);
    return true;
  }
  const lugares = (Array.isArray(servicos) ? servicos : []).slice(0, 12).map((s) => ({ s: texto(s?.s, 60), nome: texto(s?.nome, 60) })).filter((s) => s.s && s.nome);
  await verEste(banco, gaveta, { em, t: conferido, servicos: lugares, partes: certas, n, ja, abrir: abrir ? paraAbrir(abrir) : null }, agora);
  return true;
}

/**
 * Ela vê isto agora, no lugar do que estivesse sendo acompanhado: porque o disse no app ou, com a `olhada`, porque pediu para ler o nome
 * na tela da TV (foto.js). O `desde` é quando começou a ver, e o resto é como no foiVerNaTv. Devolve como o `vendo` ficou.
 */
export async function verEste(banco, gaveta, { em, t, servicos, partes, n, ja, abrir = null, desde = em - ja, olhada }, agora) {
  const antes = await lerJson(gaveta, "vendo");
  const quemVia = await lerQuemVia(gaveta, agora);
  const estava = emAndamento(antes);
  const segue = estava && antes.t.id === t.id && mesmoEpisodio(antes.partes[antes.parte], partes[0]);
  const avisos = antes?.avisos || [];
  // Quem foi ver outra coisa nos créditos do de antes já o tinha visto. O aviso dele sai na próxima olhada.
  if (estava && !segue) avisos.push(...(await acabar(banco, gaveta, quemVia, antes, agora)));
  if (segue) encerrar(quemVia, antes);
  descalar(quemVia, { t, servicos });
  if (n !== null) disseOQueVe(quemVia, n, desde);
  const vendo = { ...comecar(quemVia, { em, t, servicos, partes, segue, ja }, agora), avisos, ...(abrir && { abrir }) };
  if (olhada) {
    Object.assign(vendo, semOToque(antes), { noticia: agora });
    avisos.push(...(await marcar(banco, gaveta, t, passar(vendo, olhada), agora)));
  }
  await guardarOsDois(gaveta, vendo, quemVia);
  return vendo;
}

/**
 * A maioria das TVs não diz o episódio, e o app imagina que é o seguinte da pessoa. Ela diz que é outro, o primeiro das `partes`, e o
 * tempo que passou é dele, a não ser que ela diga quanto já viu, `ja`. O que o ajudante marcou desta vez dali em diante ela ainda não
 * viu, e o imaginado, se já estava marcado, também não: voltam a não vistos. Os que ela tinha visto noutro dia continuam vistos.
 */
async function trocarPartes(banco, gaveta, quemVia, vendo, { partes, ja }, agora) {
  const marcas = (await lerJson(gaveta, "marcas")) || [];
  const imaginado = vendo.marcada ? vendo.partes[vendo.parte] : null;
  const errada = ({ n, id, episodio }) => n >= vendo.desde && id === `titulos/${vendo.t.id}` && episodio && (mesmoEpisodio(episodio, imaginado) || !vemAntes(episodio, partes[0]));
  await desmarcar(banco, gaveta, marcas, marcas.filter(errada), agora);
  daquiEmDiante(quemVia, vendo, agora);
  await guardarOsDois(gaveta, { ...vendo, partes: vendo.mistura ? partes.slice(0, 1) : partes, parte: 0, visto: ja ?? vendo.visto, marcada: false }, quemVia);
}

/** Ela não está mais vendo: o ajudante para na próxima olhada, e ninguém pergunta nada depois. Com o `id`, só se for ele o que está na TV. */
async function parar(gaveta, agora, id) {
  const vendo = await lerJson(gaveta, "vendo");
  if (vendo && (!id || vendo.t.id === id)) await pararEste(gaveta, vendo, agora, estaNela(vendo));
}

/* O que a TV conta. */

/** A pessoa não viu o que o ajudante marcou: ele desmarca e para de contar aquilo, a não ser que a TV já esteja noutro episódio. */
async function desfazer(banco, gaveta, n, agora) {
  const marcas = (await lerJson(gaveta, "marcas")) || [];
  const destas = marcas.filter((m) => m.n === n);
  if (!destas.length) return;
  await desmarcar(banco, gaveta, marcas, destas, agora);
  const vendo = await lerJson(gaveta, "vendo");
  const daVez = vendo.partes[vendo.parte];
  const jaNoutro = daVez && !destas.some(({ episodio }) => mesmoEpisodio(episodio, daVez));
  if (jaNoutro || destas[0].id !== `titulos/${vendo.t.id}`) return;
  // Ela parou neste, e não no seguinte.
  vendo.marcada = false;
  await pararEste(gaveta, vendo, agora, true);
}

/** O toque num botão dos avisos que o ajudante mostra. Devolve os avisos que ele traz; os do que ainda está na TV saem na próxima olhada. */
export async function tocou(banco, gaveta, { acao }, agora = Date.now()) {
  // O número da pergunta, da marca ou da vez ou, no que é só de uma TV, o nome dela.
  const [, qual, n] = String(acao).match(/^([a-z]+)(?:-(.+))?$/s) || [];
  if (qual === "parar" && (await seguirMistura(banco, gaveta, {}, agora))) return [];
  if (qual === SOU_EU_SIM) return souEuSim(banco, gaveta, n, agora);
  if (DO_TIMER.includes(qual)) await mexerNoTimer(gaveta, qual, n, agora);
  else if ([TIRAR, DEVOLVER].includes(qual)) await tirarOuPor(gaveta, qual, n, agora);
  else if (["parar", "chega"].includes(qual)) await parar(gaveta, agora);
  else if (qual === "segue") await seguirMistura(banco, gaveta, { vez: Number(n) }, agora);
  else if (qual === "desfazer") await desfazer(banco, gaveta, Number(n), agora);
  else if (DO_GOSTO[qual]) await dizerSeGostou(banco, gaveta, Number(n), DO_GOSTO[qual], agora);
  else return (await respondeu(banco, gaveta, { n: Number(n), resposta: qual }, agora)) || [];
  return [];
}

/** Nada para acompanhar: o ajudante tira o aviso fixo e dorme até a próxima olhada. */
const NADA = { fixo: null, avisos: [], espera: null, dormir: DORMIR, abrirNaTv: null };
const fixo = (titulo, dizeres, resto) => ({ titulo, texto: dizeres, ...resto });
/** O botão que encerra o que se acompanha. */
const encerra = ({ controla }) => [rotuloDoParar(controla), "parar"];

/** O aviso que fica no celular enquanto o título está na TV. */
function oFixo(vendo) {
  const { t, partes, duvida, certo } = vendo;
  const parte = partes[vendo.parte];
  const desligada = desligou(vendo);
  const seForOutro = certo && !desligada && soImagina(vendo) ? " Se for outro episódio, toque aqui." : "";
  const pergunta = duvida ? perguntaDeAgora(vendo) : podeNaoSer(vendo);
  const titulo = (!vendo.saiuEm && pergunta?.onde) || `${comNome(t, parte)}${vendo.certoEm && !desligada ? " na TV" : ""}${duvida ? "?" : ""}`;
  // O botão do aviso não tem como perguntar o episódio: quem pergunta é o app, que o toque no aviso abre.
  const soNoApp = faltaOEpisodio(vendo);
  if (soNoApp) pergunta.respostas = pergunta.respostas.filter(([, resposta]) => resposta !== "sou");
  const aviso = fixo(titulo, comoEsta(vendo) + seForOutro + (soNoApp ? " Se for você, toque aqui e diga em qual episódio está." : ""), {
    botoes: pergunta ? botoesDe(pergunta) : [encerra(vendo)], abrir: `#t-${t.id}`,
  });
  return duvida ? aviso : comOControle(aviso, vendo);
}

/** O aviso de enquanto as fotos da LG ainda não dizem o que passa nela (lg.js). O `nele` é o do `ficou` (quem_via.js). */
const oFixoDaProcura = ({ apelido, perguntar }, { n, s, nome }) =>
  fixo(`${apelido} ${noServico(s, nome)}`, `Quando aparecer na tela algo da sua lista que falta ver, eu ${comoConto(perguntar)}.`, { botoes: [["Não sou eu", `nao-${n}`]], abrir: DIZER.abrir });

/** Ela parou no meio, e a TV não voltou. */
function avisosDeQueParou(vendo) {
  const { em, t, partes, parte, marcada, duvida, visto } = vendo;
  if (!partes[parte] || marcada || duvida || visto < UM_MINUTO) return [];
  return [{ id: "parou", titulo: `${comNome(t, partes[parte])} parou em ${minutos(visto)}`, texto: "Quando você voltar a ver, continuo daí.", botoes: ninguemDisse(vendo) ? [naoEraEu(em)] : [], abrir: `#t-${t.id}` }];
}

/**
 * O ajudante olhou as TVs: {versao, celular, sessao, parado, tvs, teclas, noAlto, olhadas}, a versão dele, o nome do celular, a hora do
 * Vamos assistir que o chamou (null quando ele acordou sozinho), a última vez em que o celular não o deixou acordar, {de, ate}, as TVs
 * que a pessoa quer que ele olhe agora, {tv, tipo, apelido, wifi, aplicativos, perguntar}, os da LG em {código: nome}, as teclas que ela
 * apertou por ele (controle.js) e as olhadas na ordem, com as que ficaram sem internet para mandar. O `noAlto`, e o que vem na resposta
 * por ele, é do controle do alto das notificações (no_alto.js). Cada olhada traz o nome e a marca da TV (`tv` e `tipo`), que nas versões
 * até a 3 vêm fora delas, e as que têm a mesma hora são de uma rodada, uma de cada TV. O `tv` é o nome dela na rede, que não muda: o que
 * a pessoa lhe deu é o `apelido`, o `wifi`, o nome do Wi-Fi em que ela está, quando se sabe, e o `perguntar`, se é para só marcar o que
 * passar nela depois de a pessoa dizer que era ela. As versões até a 4 não mandam as `tvs`, e valem as da última rodada.
 *
 * A resposta traz o aviso que fica no celular enquanto ele olha (`fixo`, ou null para o tirar), os `avisos` para mostrar agora, em
 * quantos segundos olhar de novo (`espera`, acordado, ou `dormir`), o que abrir numa TV, se houver (`abrirNaTv`: {tv, link, aplicativos,
 * acordar, pedidos, volta}, com o lugar dela na última rodada e os códigos do aplicativo do streaming ou, na LG, os pedidos do lg.js), a
 * LG para fotografar (`fotografar`: {tv, daqui}, em segundos), a TV que é hora de desligar (`desligarTv`: {tv}, do desligar.js), como está
 * cada uma dessa rodada, para a tela dele (os `cartoes`, do como_esta.js; em palavras, `tvs`, para as versões até a 8, e `naTv`, para as
 * até a 3), o recado de quando não achou `nenhuma` e o que ler, da próxima vez, no aplicativo que não contar o título (`aFundo`:
 * a_fundo.js). Null é o pedido torto.
 */
export async function olhou(banco, gaveta, quem, { versao, celular, sessao = null, parado, tv, tipo, tvs: ligadas, teclas, noAlto, olhadas: brutas }, agora = Date.now()) {
  if (!(sessao === null || Number.isInteger(sessao)) || !Array.isArray(brutas) || !(brutas.length || Array.isArray(ligadas)) || brutas.length > MAIS_OLHADAS || !brutas.every((o) => Number.isInteger(o?.em))) return null;
  const olhadas = brutas.map((o) => olhadaCerta({ tv, tipo, ...o }));
  const rodadas = [...Map.groupBy(olhadas, ({ em }) => em).values()];
  const rodada = rodadas.at(-1) || [];
  const daVez = Array.isArray(ligadas) ? ligadas.slice(0, MAIS_TVS).map(aFicha) : rodada;
  const juntas = (oQue) => daVez.map(oQue).join(", ").slice(0, 200);
  await banco.prepare("UPDATE ajudantes SET nome = COALESCE(NULLIF(?6, ''), nome), tv = ?2, tipo = ?3, versao = ?4, noticia = ?5 WHERE marca = ?1")
    .bind(quem, juntas((o) => o.apelido || o.tv), juntas((o) => o.tipo), inteiro(versao) ?? 0, agora, texto(celular, 60)).run();
  await lerAFundo(banco, brutas, olhadas);
  const diario = await anotarNoDiario(gaveta, brutas, olhadas);
  const fichas = new Map(daVez.map((o) => [o.tv, o]));
  for (const olhada of olhadas) {
    const { tv: nome, tipo: marca } = olhada;
    const { apelido, wifi, aplicativos, perguntar } = fichas.get(nome) || {};
    const naLg = mexeNaLg(marca, versao);
    Object.assign(olhada, { abre: abreSozinha(marca, versao), ...oQueSabe(versao), fotografa: naLg, aplicativos: naLg ? aplicativos : null, apelido: apelido || nome, wifi, perguntar });
  }
  const longe = deOndeSaiu(diario, rodada);
  const vizinhas = rodada.length > 1 ? await aprenderVizinhas(gaveta, diario, rodadas) : {};
  // Ninguém quer a TV da sala acesa por quem está no quarto: só a que está sozinha acorda.
  for (const olhada of rodada) Object.assign(olhada, { longe, acorda: acordaSozinha(olhada.tipo, versao) && soElaAqui(olhada, rodada, vizinhas) });
  await comATela(gaveta, rodada);
  await comAsTeclas(gaveta, teclas, olhadas);
  await anotarParado(gaveta, parado);
  await largarATvDesligada(gaveta, quem, daVez, agora);
  const timers = poeNoAlto(versao) ? await osTimers(gaveta, agora) : {};
  const [antes, quieto] = [JSON.stringify(timers), algumCorre(timers, rodada)];
  await pararNasApagadas(banco, gaveta, apagaram(timers, rodada, agora), agora);
  const { resposta: comum, vendo, onde, acabou } = rodada.length ? await acompanhar(banco, gaveta, quem, sessao, rodadas, timers, agora) : { resposta: NADA };
  const doTimer = passarTimers(timers, { rodada, vendo, acabou }, agora);
  if (JSON.stringify(timers) !== antes) await guardarTimers(gaveta, timers);
  for (const olhada of rodada) olhada.timer = timers[olhada.tv];
  if (comum.abrirNaTv) await esquecerATecla(gaveta, rodada[comum.abrirNaTv.tv].tv);
  const { cartoes, nenhuma } = cartoesDa(rodada, vendo, onde, versao >= SEPARA_AS_DE_LONGE);
  const resposta = poeNoAlto(versao) ? comOsTimers(porNoAlto(comum, { rodada, cartoes, vendo, onde, diario, tinha: noAlto }), { rodada, vendo, quieto, ...doTimer }, agora) : comum;
  const tvs = cartoes.map(emPalavras);
  const aFundo = versao >= SABE_LER ? oQueLer(rodada, agora, resposta.espera ?? resposta.dormir, Boolean(vendo) && faltaADuracao(vendo)) : undefined;
  return { ...resposta, cartoes, nenhuma, tvs, naTv: tvs[0], aFundo };
}

/** Uma das TVs que a pessoa quer que ele olhe, conferida. */
const aFicha = (o) =>
  ({ tv: texto(o?.tv, 80), tipo: texto(o?.tipo, 20), apelido: texto(o?.apelido, 40), wifi: texto(o?.wifi, 40), aplicativos: osAplicativos(o?.aplicativos), perguntar: o?.perguntar === true });

/** Os aplicativos que uma TV diz que tem, conferidos: {código: nome}. */
function osAplicativos(brutos) {
  const certos = Object.entries(brutos && typeof brutos === "object" ? brutos : {}).slice(0, MAIS_APLICATIVOS);
  return Object.fromEntries(certos.map(([app, nome]) => [texto(app, 100), texto(nome, 100)]));
}

/** O que uma TV respondeu quando o ajudante mandou que ela abrisse algo ou, se não deu, o porquê, com o `volta` que foi no pedido. */
export async function abriu(banco, gaveta, corpo) {
  const { volta } = corpo;
  const [link, disse] = [texto(corpo.link, 500), texto(corpo.disse, MAIOR_LEITURA)];
  await anotarOQueAbriu(banco, { link, disse, volta });
  await abriuOuNao(gaveta, { link, disse, volta });
}

/**
 * Guarda as vezes em que o celular não deixou o ajudante acordar, {de, ate}. Com as TVs desligadas ele não conta nada: é por aqui que
 * se sabe se um silêncio dele era só isso.
 */
async function anotarParado(gaveta, parado) {
  const vez = { de: inteiro(parado?.de), ate: inteiro(parado?.ate) };
  if (!vez.de || !vez.ate) return;
  const antes = (await lerJson(gaveta, "ajudante-parado")) || [];
  if (!antes.some(({ ate }) => ate === vez.ate)) await gaveta.guardar("ajudante-parado", JSON.stringify([...antes, vez].slice(-PARADOS_GUARDADOS)));
}

/** O timer desligou estas TVs: o que a pessoa via numa delas parou ali, e ninguém fica esperando que ela volte. */
async function pararNasApagadas(banco, gaveta, tvs, agora) {
  const vendo = tvs.length ? await lerJson(gaveta, "vendo") : null;
  if (!emAndamento(vendo) || !tvs.includes(vendo.tv)) return;
  const quemVia = await lerQuemVia(gaveta, agora);
  const avisos = [...(vendo.avisos || []), ...(await acabar(banco, gaveta, quemVia, vendo, agora))];
  await guardarOsDois(gaveta, { ...vendo, avisos }, quemVia);
}

/** A pessoa não quer mais que o ajudante `quem` olhe a TV em que ela via algo: aquela vez acabou. */
async function largarATvDesligada(gaveta, quem, ligadas, agora) {
  const vendo = await lerJson(gaveta, "vendo");
  if (emAndamento(vendo) && vendo.ajudante === quem && !ligadas.some(({ tv }) => tv === vendo.tv)) await pararEste(gaveta, vendo, agora, false);
}

/** Se a TV já ficou tempo demais fora do que a pessoa foi ver: aquela vez acabou. A que conta que ele segue nela, em pausa, não ficou. */
function demorou({ em: comecou, certoEm, duvida, presumo, emPausa, achada }, em) {
  if (certoEm && emPausa && achada?.conta && !duvida) return em - certoEm > SEM_SINAL;
  return em - (certoEm ?? comecou) > (!certoEm ? ESPERA_COMECAR : duvida || presumo ? ESPERA_NA_DUVIDA : MESMA_VEZ);
}

/**
 * Passa as rodadas pelo que está sendo visto: {resposta, vendo, onde, acabou}, a resposta ao ajudante e, se ele segue acompanhando algo, o
 * quê e em qual TV, a em que está ou, antes de começar, a que está na vez. O `acabou` é a TV em que chegou ao fim o que um dos `timers`
 * (desligar.js) esperava.
 */
async function acompanhar(banco, gaveta, quem, sessao, rodadas, timers, agora) {
  let vendo = await lerJson(gaveta, "vendo");
  const rodada = rodadas.at(-1);
  const [{ em, controla, desenha }] = rodada;
  // As horas de quem olha e a do toque são do mesmo relógio, o do celular.
  if (sessao !== null && sessao > (vendo?.em ?? 0) && em - sessao < ESPERA_O_APP) return { resposta: { ...NADA, fixo: fixo("Quero Ver na TV", "Começando…", { botoes: [encerra({ controla })] }), espera: LOGO } };
  const quemVia = await lerQuemVia(gaveta, agora);
  ouvirOSilencio(quemVia, rodadas.flat());
  lembrarDoEscrito(quemVia, rodadas.flat());
  lembrarDosTirados(quemVia, rodada);
  // Ela ligou a chave com algo já na TV: o que contava sem ninguém ter dito nada também passa a esperar a resposta.
  const queremSaber = rodada.some(({ tv, perguntar }) => perguntar && tv === vendo?.tv);
  if (queremSaber && emAndamento(vendo) && ninguemDisse(vendo) && !vendo.duvida) Object.assign(vendo, { duvida: { ...novaDuvida("nome", em), de: vendo.em }, presumo: false, emendou: false });
  const avisos = [...(vendo?.avisos || []), ...(deMadrugada(agora) ? [] : quemVia.deManha.splice(0))];
  const avisar = (novos) => (vendo.presumo && deMadrugada(agora) ? quemVia.deManha : avisos).push(...novos);
  // O que passa agora, depois de muito tempo sem ninguém olhar a TV, já é outra vez.
  const seguinte = rodadas.map(([o]) => o.em).find((hora) => hora > (vendo?.ultima ?? 0));
  if (emAndamento(vendo) && vendo.certoEm && seguinte - vendo.ultima > MESMA_VEZ) avisar(await acabar(banco, gaveta, quemVia, vendo, agora));

  const { achado, ultima } = await oQuePassa(banco, quemVia, vendo, rodada);
  const trocou = achado && podeTrocar(vendo, ultima, em);
  if (trocou) {
    // Quem estava vendo e passou para outro título na mesma TV continua sendo ela, mas deste ninguém disse nada, e dá para negar.
    const elaMesma = emAndamento(vendo) && !vendo.duvida && vendo.tv === ultima.tv && !ultima.perguntar && !demorou(vendo, em);
    if (emAndamento(vendo)) avisar(await acabar(banco, gaveta, quemVia, vendo, agora));
    const { presumo } = elaMesma ? vendo : achado;
    vendo = { ...comecar(quemVia, { ...achado, ...(elaMesma && { porque: null, sinal: vendo.sinal }), em }, agora), ...semOToque(vendo), ...(presumo && { presumo }), ...(elaMesma && { emendou: true }) };
    // O tempo em que a TV já estava nele, sem dizer o que era, está explicado.
    const nele = seguiuNele(quemVia, ultima, servicoDa(ultima));
    if (nele) disseOQueVe(quemVia, nele.n, em - (ultima.posicao ?? 0));
    const deAntes = vendo.duvida ? null : oDeAntes(achado, ultima);
    if (deAntes) avisar(await marcar(banco, gaveta, achado.t, [deAntes], agora, vendo));
  }
  if (!emAndamento(vendo)) {
    anotarLugares(quemVia, rodadas.flat(), true);
    avisos.push(...(await perguntar(banco, quemVia, null, agora)));
    await guardarQuemVia(gaveta, quemVia);
    // Os do que ela viu antes de mandar parar ainda não tinham saído.
    if (avisos.length) await gaveta.guardar("vendo", JSON.stringify({ ...vendo, avisos: [] }));
    return { resposta: { ...NADA, avisos, ...semNadaParaContar(quemVia, rodada) } };
  }

  ultima.deOutro = Boolean(achado) && !trocou;
  // A olhada que vem de novo é a de uma resposta que não chegou ao celular.
  if (rodadas[0][0].em <= vendo.olhou) respostaPerdida(vendo);
  await buscarOEndereco(gaveta, vendo, ultima);
  naoTomarATv(vendo, rodadas);
  seguirATela(vendo, ultima);
  vendo.ultimo = ehOUltimo(timers, vendo);
  const jaFeitas = quantasFeitas(vendo);
  // O que já tinha sido olhado antes do toque não conta: a TV podia estar em qualquer coisa.
  const vistas = rodadas.filter(([o]) => o.em >= vendo.em && o.em > (vendo.ultima ?? 0)).flatMap((olhadas) => {
    ouvirSeDesligou(vendo, olhadas);
    const olhada = tvDaVez(vendo, olhadas);
    olhada.deOutro ||= aindaNaoEEle(vendo, olhada, em);
    return passar(vendo, olhada);
  });
  Object.assign(vendo, { noticia: agora, olhou: em, controla, desenha, achada: aAchada(vendo, ultima), longe: ultima.longe });
  largarOEndereco(vendo, ultima);
  await aprenderAAbrir(gaveta, vendo);
  avisar(await marcar(banco, gaveta, vendo.t, vistas, agora, vendo));
  const feitas = quantasFeitas(vendo);
  // Se o ajudante se perder daqui em diante, a pergunta do celular é só sobre o que ele não viu acabar.
  if (feitas > jaFeitas) await banco.prepare("UPDATE avisos SET feitas = MAX(feitas, ?2) WHERE em = ?1").bind(vendo.em, feitas).run();

  const resposta = { ...NADA, avisos };
  const tv = rodada.indexOf(ultima);
  const abrirNaTv = (abrir) => abrir && { tv, link: abrir.link, aplicativos: codigosDe(abrir.s), ...(abrir.acordar && { acordar: true }) };
  // A TV desliga quando este acabar, também na que só tem o relógio para o dizer.
  const acabou = vendo.ultimo && (comoAcabou(vendo, vistas, ultima) === "ali" || acabouNoRelogio(vendo)) ? vendo.tv : null;
  if (acabou) {
    avisar(await acabar(banco, gaveta, quemVia, vendo, agora));
  } else if (vendo.mistura) {
    const depois = await depoisDaOlhada(banco, gaveta, quemVia, vendo, { vistas, olhada: ultima }, agora);
    vendo = depois.vendo;
    avisos.push(...depois.avisos);
    Object.assign(resposta, { fixo: depois.fixo, espera: depois.espera, abrirNaTv: abrirNaTv(depois.abrir) });
  } else if (feitas >= vendo.partes.length || guardouDemais(vendo.duvida) || demorou(vendo, em)) {
    avisar([...(await acabar(banco, gaveta, quemVia, vendo, agora)), ...avisosDeQueParou(vendo)]);
  } else {
    const abrir = faltaEspiar(vendo, ultima) ? null : entregar(vendo, ultima, podeAcordar(vendo, ultima));
    const naLg = abrir && ultima.tipo === "lg" ? await pedidosPara(gaveta, vendo, ultima) : null;
    const foto = quandoFotografar(vendo, ultima, Boolean(naLg));
    const espera = Math.min(proximaOlhada(vendo), foto?.cada ?? Infinity);
    Object.assign(resposta, { fixo: oFixo(vendo), espera, abrirNaTv: abrir && { ...abrirNaTv(abrir), ...naLg }, ...(foto && { fotografar: { tv, daqui: foto.daqui } }) });
  }
  avisos.push(...(await perguntar(banco, quemVia, !vendo.fim && saiu(vendo, em) ? vendo : null, agora)));
  naoAdivinhar(quemVia, vendo.tv);
  anotarLugares(quemVia, rodada, false, ({ tv }) => tv === vendo.tv && !emOutraCoisa(vendo, em));
  if (!emAndamento(vendo)) Object.assign(resposta, semNadaParaContar(quemVia, rodada));
  if (vendo.tv && rodada.some(({ tv }) => tv === vendo.tv)) vendo.ajudante = quem;
  delete vendo.avisos;
  await guardarOsDois(gaveta, vendo, quemVia);
  return { resposta, vendo: emAndamento(vendo) ? vendo : null, onde: vendo.certoEm ? vendo.tv : ultima.tv, acabou };
}

/**
 * Da TV que vale agora, o que as frases dizem dela (como_esta.js): {tv, nome, tipo, ligada, acorda, abre, s, conta, podeContar}, se ele a
 * liga, se ela abre o que espera por uma, o streaming em que está e se conta, ou pode contar, em tempo real o que toca. Null é que nenhuma
 * respondeu.
 */
function aAchada({ mistura, abrir }, olhada) {
  if (olhada.erro) return null;
  const { tv, apelido: nome, tipo, ligada, acorda } = olhada;
  const abre = mistura || !abrir ? olhada.abre : abreNela(olhada, abrir.s);
  return { tv, nome, tipo, ligada: ligada !== false, acorda, abre, s: servicoDa(olhada), conta: pelaDepuracao(olhada), podeContar: podeVerEmTempoReal(olhada) };
}

/**
 * O que o ajudante faz sem nada para acompanhar, para a resposta a ele: as fotos da LG procuram o que passa nela (lg.js), ou o celular
 * dorme. Com ela ligada, ou o aplicativo que ele lê a fundo aberto, dorme pouco: a pessoa pode começar a ver algo a qualquer hora, e o nome
 * só aparece no começo.
 */
function semNadaParaContar(quemVia, rodada) {
  const naTela = procurarNaTela(quemVia, rodada);
  if (naTela) {
    const { olhada, nele, daqui, cada } = naTela;
    olhada.procura = nele.n;
    return { fixo: oFixoDaProcura(olhada, nele), espera: cada, fotografar: { tv: rodada.indexOf(olhada), daqui } };
  }
  const podeComecar = ({ aFundo, fotografa, erro, ligada }) => aFundo || (fotografa && !erro && ligada !== false);
  return { dormir: rodada.some(({ lido }) => lido) ? DE_NOVO : rodada.some(podeComecar) ? LENDO : DORMIR };
}

/** Em quantos segundos olhar de novo o que a pessoa foi ver. */
function proximaOlhada(vendo) {
  const { abrir, antes, certoEm, em: comecou, olhou } = vendo;
  if (certoEm) return calouAgora(vendo) ? SERA_QUE_DESLIGOU : contaEmTempoReal(vendo) ? EM_TEMPO_REAL : DE_NOVO;
  if (abrir && !abrir.link) return LOGO;
  return abrir || olhou - comecou < NO_COMECO || (antes && olhou - antes.em < TROCANDO) ? ATE_COMECAR : DE_NOVO;
}

/** Quantas partes do que ela foi ver já passaram inteiras. */
const quantasFeitas = ({ parte, marcada }) => parte + (marcada ? 1 : 0);

/**
 * O que a TV mostra sem ninguém ter avisado, em `achado`, e a `ultima` olhada na TV que vale. Também no meio de um título, ela pode
 * dizer que já está em outro da lista. Sem nenhum, qualquer TV pode dizer.
 */
async function oQuePassa(banco, quemVia, vendo, rodada) {
  const seguindo = emAndamento(vendo);
  const ultima = tvDaVez(seguindo ? vendo : null, rodada);
  // O que ela disse que ia ver, ou o que já se sabe que está na TV, vale mais que o que estava escrito nela antes disso.
  const comONome = (olhada) => comOEscrito(quemVia, olhada, vendo?.em ?? 0);
  const descobrirNela = async (olhada) => {
    const inteira = comONome(olhada);
    const achado = await descobrir(banco, quemVia, inteira);
    olhada.naoConta = inteira.naoConta;
    return achado;
  };
  // O palpite que a TV confirma pelo nome deixa de ser um.
  const jaSabe = seguindo && vendo.duvida?.porque !== "lugar" && ehEste(vendo.t, comONome(ultima));
  if (seguindo) return { achado: jaSabe ? null : await descobrirNela(ultima), ultima };
  let achado = null;
  for (const olhada of rodada) achado ||= await descobrirNela(olhada);
  for (const olhada of rodada) achado ||= await retomar(banco, quemVia, olhada);
  return { achado, ultima };
}

/**
 * Se o achado na TV toma o lugar do que se acompanhava. Noutra TV pode ser outra pessoa: só o que nunca começou, é só palpite ou já
 * demorou a voltar dá o lugar a ela. A mistura que espera a pessoa o dá a tudo o que ela puser na TV.
 */
function podeTrocar(vendo, ultima, em) {
  if (!emAndamento(vendo) || vendo.duvida?.porque === "lugar" || demorou(vendo, em)) return true;
  if (vendo.mistura && naoLargaATv(vendo, ultima)) return false;
  return vendo.certoEm || vendo.mistura?.pergunta ? vendo.tv === ultima.tv : em - vendo.em > ESPERA_TROCAR;
}

/**
 * O que veio sem nenhum toque no app lembra do que o título de `antes` teve: a hora dele, `trocou`, e se a TV nem chegou àquele,
 * `semVer` (comoVaiOToque).
 */
const semOToque = (antes) => ({ achado: true, ...(antes?.achado ? { trocou: antes.trocou, semVer: antes.semVer } : { trocou: antes?.em, semVer: antes?.fim === "perdeu" }) });

/**
 * O tempo de cada TV que só diz o streaming, sem ninguém dizer o que vê nele: o `sabe` conta de quais já se sabe. O `adivinhar` é como
 * no `ficou` (quem_via.js).
 */
function anotarLugares(quemVia, olhadas, adivinhar, sabe = () => false) {
  for (const olhada of olhadas) {
    const s = soOLugar(olhada);
    saiuDosOutros(quemVia, olhada, s);
    if (s && !sabe(olhada) && !calado(quemVia, olhada, s)) ficouNele(quemVia, olhada, { s, nome: nomeDoServico(olhada) }, adivinhar);
  }
}

/** Se a TV do que se acompanha está em outra coisa. Entre um episódio e outro, a mistura ainda está nela. */
const emOutraCoisa = (vendo, em) => Boolean(vendo.fim) || (vendo.mistura ? vendo.mistura.pergunta === "saiu" || saiu(vendo, em) : !vendo.certo);

const comNoticia = (vendo, agora) => agora - Math.max(vendo.noticia || 0, vendo.desde) < (vendo.noticia ? SEM_NOTICIA : SEM_A_PRIMEIRA);

/**
 * Como vai o que ela foi ver no toque `em`: "vendo", "acabou" (o ajudante viu até onde deu, ou ela parou ou trocou) ou "perdeu"
 * (ele não viu nada ou sumiu, e quem pergunta é o app ou o aviso do celular).
 */
export async function comoVaiOToque(gaveta, em, agora = Date.now()) {
  const vendo = await lerJson(gaveta, "vendo");
  // Quem tocou num título e pôs outro mudou de ideia, mas só ela sabe se é ela que está vendo este.
  const mudouDeIdeia = vendo?.trocou === em && !(vendo.semVer && vendo.duvida);
  if (vendo?.em !== em) return mudouDeIdeia ? "acabou" : "perdeu";
  return vendo.fim || (comNoticia(vendo, agora) ? "vendo" : "perdeu");
}

function oQueEstaNaTv(vendo, timer, agora) {
  const { t, partes, parte, visto, posicao, certoEm, duvida, mistura } = vendo;
  const { n, onde = null, respostas } = duvida ? perguntaDeAgora(vendo) : {};
  const daVez = partes[parte]?.episodio ? partes[parte] : null;
  return {
    id: t.id, titulo: t.titulo, episodio: daVez ? sigla(t, daVez) : "", onde, nela: !desligou(vendo) && Boolean(vendo.certo || vendo.pausado),
    comecou: mistura ? jaPassa(vendo) : Boolean(certoEm), chamando: !vendo.noticia, texto: `${comoEsta(vendo)} ${quandoDesliga(timer, vendo)}`.trim(),
    daVez: daVez && { ...oEpisodio(daVez), visto: posicao ? null : visto },
    duvida: respostas ? { n, respostas } : null, negar: podeNaoSer(vendo), aberto: duvida?.nele ? emAberto({ ...duvida.nele, ate: certoEm }, agora) : null,
    mistura: mistura ? aMistura(vendo) : null,
  };
}

/**
 * O que o app quer saber: a `situacao` do toque `em`; o que está na TV agora, ou vai para ela, `naTv` ({id, titulo, episodio, onde, nela,
 * comecou, chamando, texto, daVez, duvida, negar, aberto, mistura}: o `nela` diz se ele já está nela, e ela ligada; o `comecou`, se já
 * esteve nela desde o toque; o `chamando`, se o ajudante ainda não respondeu; o `daVez` é o episódio e quanto já se contou dele, null na TV
 * que diz o ponto; a `duvida`, a pergunta, {n, respostas}, quando não se sabe se é ela, com o `onde` dela (perguntaDeAgora) e, no palpite,
 * o streaming `aberto`; o `negar`, o mesmo do que já conta como dela sem ela ter dito (podeNaoSer); e a mistura de que ele faz parte, se
 * houver) ou, sem isso, só o streaming `aberto` nela, para a pessoa dizer o que está vendo; o que ela ainda pode responder: o que `passou`
 * (perguntas.js) e onde a TV `ficou` (quem_via.js, também o `aberto`); e onde ela `parou` em cada título (ondeParou).
 */
export async function comoVai(banco, gaveta, em, agora = Date.now()) {
  const vendo = await lerJson(gaveta, "vendo");
  const quemVia = await lerQuemVia(gaveta, agora);
  const naTv = emAndamento(vendo) && comNoticia(vendo, agora) && !(vendo.duvida && vendo.saiuEm);
  return {
    situacao: await comoVaiOToque(gaveta, em, agora),
    naTv: naTv ? oQueEstaNaTv(vendo, (await osTimers(gaveta, agora))[vendo.tv], agora) : null,
    aberto: naTv ? null : abertoAgora(quemVia, agora),
    passou: await oQuePassou(banco, quemVia, naTv ? null : vendo, agora),
    ficou: ondeFicou(quemVia, agora),
    parou: ondeParou(quemVia, vendo, agora),
  };
}
