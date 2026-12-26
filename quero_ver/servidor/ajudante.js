/**
 * O ajudante: um aplicativo pequeno no celular da pessoa (ajudante/), que olha pela rede de casa o que cada TV dela está
 * mostrando e conta aqui. Ele só olha, mostra os avisos que vêm prontos daqui e devolve o toque nos botões deles. Quem sabe o que ela foi
 * ver, conta quanto passou na TV e marca sozinho no fim é esta parte: assim ela melhora sem ninguém instalar o aplicativo de
 * novo.
 *
 * Na gaveta dos segredos ficam `vendo` (o que está sendo visto na TV), `marcas` (o que o ajudante marcou por último, para o
 * Desfazer), `tv-contou` e `tv-cru` (o que a TV foi contando, para descobrir como cada aplicativo dela fala).
 */

import { duracao as emHoras } from "../publico/js/base.js";
import { MAIS_SEGUIDOS, andamento, mesmoEpisodio, sigla } from "../publico/js/episodios.js";
import { ondeVer } from "../publico/js/filtros.js";
import { noServico } from "../publico/js/servicos.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { MAIOR_PULO, UM_MINUTO, fechar, partesDaqui, passar, tvDaVez } from "./contagem.js";
import { lerItem } from "./lista.js";
import { comNome, desmarcar, marcarAs } from "./marcas.js";
import { iguais, lerJson, marcaDo, sortear } from "./segredos.js";
import { anotarNoDiario, comoATvEsta, ehEste, episodioDa, inteiro, mostrando, oQueToca, olhadaCerta, porqueSemTv, servicoDa, texto } from "./tv.js";

/** Quanto o ajudante espera a TV chegar ao streaming e, depois, voltar a ele. */
const ESPERA_COMECAR = 60 * UM_MINUTO;
const ESPERA_VOLTAR = 40 * UM_MINUTO;
/** O que já estava na TV na hora do toque não toma o lugar do que a pessoa disse que ia ver; o que segue nela depois disto, sim. */
const ESPERA_TROCAR = 10 * UM_MINUTO;
/** Quem parou no meio e volta dentro deste tempo segue de onde estava. */
const VOLTA_AO_MEIO = 14 * 24 * 60 * UM_MINUTO;
/** O que a pessoa mandou parar não recomeça sozinho enquanto continua na TV, por este tempo. */
const SEM_RECOMECAR = 6 * 60 * UM_MINUTO;
/** Sem notícia por este tempo, o ajudante se perdeu: quem pergunta é o app, ou o aviso do celular. A primeira pode demorar mais, quando ele está em outro celular e só olha a TV na hora marcada. */
const SEM_NOTICIA = 10 * UM_MINUTO;
const SEM_A_PRIMEIRA = 20 * UM_MINUTO;
/** O toque no Vou ver na TV chama o ajudante, que pode falar com o servidor antes do app. */
const ESPERA_O_APP = 2 * UM_MINUTO;
/** Depois disto, o pedido de abrir o título na TV já não vale: a pessoa seguiu em frente. */
const VALIDADE_DO_ABRIR = 2 * UM_MINUTO;
const VALIDADE_DO_CONVITE = 15 * UM_MINUTO;
/** O tempo de um filme e de um episódio, em minutos, quando ninguém sabe dizer. */
const TEMPO_COMUM = { filme: 100, serie: 40 };
const MAIS_OLHADAS = 500;

/** De quanto em quanto tempo o ajudante olha a TV, em segundos: enquanto o app não conta o que é, enquanto a pessoa vê e, sozinho, no resto do dia. */
const LOGO = 5;
const DE_NOVO = 60;
const DORMIR = 15 * 60;

export const TABELAS_DO_AJUDANTE = [
  "CREATE TABLE IF NOT EXISTS ajudantes (marca TEXT PRIMARY KEY, nome TEXT NOT NULL, desde INTEGER NOT NULL, tv TEXT NOT NULL DEFAULT '', tipo TEXT NOT NULL DEFAULT '', versao INTEGER NOT NULL DEFAULT 0, noticia INTEGER NOT NULL DEFAULT 0)",
];

const minutos = (ms) => emHoras(Math.round(ms / UM_MINUTO)) || "1 min";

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

export const ajudantes = async (banco) => (await banco.prepare("SELECT nome, tv, versao, desde, noticia FROM ajudantes ORDER BY desde").all()).results;
/** Desliga pelo app o ajudante que se ligou na hora `desde`. */
export const desligar = (banco, { desde }) => banco.prepare("DELETE FROM ajudantes WHERE desde = ?1").bind(inteiro(desde)).run();

/* O que a pessoa foi ver. */

/**
 * O que ela foi ver na TV, no lugar do que estivesse guardado: {em, t, servicos: [{s, nome}], partes: [{temporada, episodio,
 * ms}], abrir}, uma parte só no filme e uma para cada episódio na série. O `abrir` é o endereço do título no streaming, para a
 * TV o abrir. Com o `trocar`, no lugar do `em`, as partes são o que passa de verdade na série que já está na TV. Sem o título,
 * ela desistiu do que tem o `id`. Devolve false para o pedido torto.
 */
export async function foiVerNaTv(banco, gaveta, { em, t, id, servicos, partes, abrir, trocar }, agora = Date.now()) {
  if (t === null) {
    await parar(gaveta, agora, id);
    return true;
  }
  const certas = (Array.isArray(partes) ? partes : []).slice(0, MAIS_SEGUIDOS).map((p) => ({ ...(p?.episodio && { temporada: p.temporada, episodio: p.episodio }), ms: p?.ms }));
  const certa = (p) => Object.values(p).every((n) => inteiro(n) !== null) && p.ms >= UM_MINUTO;
  const conferido = tituloConferido(t);
  if (!conferido || !(trocar || Number.isInteger(em)) || !certas.length || !certas.every(certa)) return false;
  const antes = await lerJson(gaveta, "vendo");
  if (trocar) {
    if (antes && !antes.fim && antes.t.id === conferido.id) await trocarPartes(banco, gaveta, antes, certas, agora);
    return true;
  }
  const lugares = (Array.isArray(servicos) ? servicos : []).slice(0, 12).map((s) => ({ s: texto(s?.s, 60), nome: texto(s?.nome, 60) })).filter((s) => s.s && s.nome);
  const vendo = comecar(antes, { em, t: conferido, servicos: lugares, partes: certas }, agora);
  if (/^https:\/\/\S{1,500}$/.test(abrir)) vendo.abrir = abrir;
  // Foi ver outra coisa nos créditos do de antes, que está visto. O aviso dele sai na próxima olhada.
  const largou = antes && !antes.fim && !vendo.visto ? fechar(antes) : [];
  vendo.avisos = [...(antes?.avisos || []), ...(await marcarAs(largou, banco, gaveta, antes?.t, agora))];
  await gaveta.guardar("vendo", JSON.stringify(vendo));
  return true;
}

/** O começo do que está sendo visto; quem tinha parado no meio do mesmo segue de onde estava. */
function comecar(antes, { em, t, servicos, partes }, agora) {
  const noMeio = antes && !antes.marcada && antes.t.id === t.id && mesmoEpisodio(antes.partes[antes.parte], partes[0]) && agora - antes.desde < VOLTA_AO_MEIO;
  return { em, desde: agora, t, servicos, partes, parte: 0, visto: noMeio ? antes.visto : 0, marcada: false };
}

/**
 * A maioria das TVs não diz o episódio, e o app imagina que é o seguinte da pessoa. Ela diz que é outro: o tempo que passou é
 * deste, e o imaginado, se já estava marcado, volta a não visto.
 */
async function trocarPartes(banco, gaveta, vendo, partes, agora) {
  if (vendo.marcada) {
    const marcas = (await lerJson(gaveta, "marcas")) || [];
    // Só a de agora: o episódio que ela já tinha visto noutro dia continua visto.
    const deAgora = marcas.findLast((m) => m.n >= vendo.desde && m.id === `titulos/${vendo.t.id}` && mesmoEpisodio(m.episodio, vendo.partes[vendo.parte]));
    await desmarcar(banco, gaveta, marcas, deAgora, agora);
  }
  await gaveta.guardar("vendo", JSON.stringify({ ...vendo, partes, parte: 0, marcada: false }));
}

/** Ela não está mais vendo: o ajudante para na próxima olhada, e ninguém pergunta nada depois. Com o `id`, só se for ele o que está na TV. */
async function parar(gaveta, agora, id) {
  const vendo = await lerJson(gaveta, "vendo");
  if (vendo && (!id || vendo.t.id === id)) await gaveta.guardar("vendo", JSON.stringify({ ...vendo, fim: "acabou", largouEm: agora }));
}

/* O que a TV conta. */

/**
 * O título da lista que a TV diz estar tocando sem ninguém ter avisado, pronto para acompanhar, ou null. Vale quando o streaming
 * é um dos dele ou quando o tempo do vídeo é o do filme: o trailer e o vídeo de mesmo nome não são ele.
 */
async function descobrir(banco, antes, olhada, agora) {
  const naTv = oQueToca(olhada);
  if (!naTv || !mostrando(olhada) || (antes?.naTv === naTv && agora - antes.largouEm < SEM_RECOMECAR)) return null;
  const { results } = await banco.prepare("SELECT id, dados ->> 'tipo' AS tipo, dados ->> 'titulo' AS titulo, dados ->> 'original' AS original FROM itens WHERE id LIKE 'titulos/%' AND dados <> 'null'").all();
  for (const { id } of results.filter((linha) => ehEste(linha, olhada))) {
    const t = tituloConferido(await lerItem(banco, id));
    if (!t || (t.tipo === "serie" ? !andamento(t).total : t.estado === "visto")) continue;
    const primeiro = t.tipo === "serie" ? episodioDa(olhada, t) || andamento(t).proximo : null;
    if (t.tipo === "serie" && !primeiro) continue;
    const esperado = (t.duracao || TEMPO_COMUM[t.tipo]) * UM_MINUTO;
    const ms = olhada.duracao || esperado;
    const [menor, maior] = t.tipo === "serie" ? [0.3, 4] : [0.7, 1.4];
    if (ms < esperado * menor || ms > esperado * maior) continue;
    const lugares = ondeVer(t, []).map(({ s, nome }) => ({ s, nome }));
    const aberto = servicoDa(olhada);
    const mesmoTempo = t.tipo === "filme" && t.duracao && olhada.duracao && Math.abs(olhada.duracao / esperado - 1) < 0.1;
    if (aberto && lugares.length && !lugares.some(({ s }) => s === aberto) && !mesmoTempo) continue;
    return { t, servicos: lugares, partes: partesDaqui(t, primeiro, ms) };
  }
  return null;
}

/* Contar e marcar. */

/** A pessoa não viu o que o ajudante marcou: ele desmarca e para de contar aquilo, a não ser que a TV já esteja noutro episódio. */
async function desfazer(banco, gaveta, n, agora) {
  const marcas = (await lerJson(gaveta, "marcas")) || [];
  const marca = marcas.find((m) => m.n === n);
  if (!(await desmarcar(banco, gaveta, marcas, marca, agora))) return;
  const { partes, parte } = await lerJson(gaveta, "vendo");
  const jaNoutro = partes[parte] && !mesmoEpisodio(marca.episodio, partes[parte]);
  if (!jaNoutro) await parar(gaveta, agora, marca.id.slice("titulos/".length));
}

/** O toque num botão dos avisos que o ajudante mostra. */
export async function tocou(banco, gaveta, { acao }, agora = Date.now()) {
  const [, qual, n] = String(acao).match(/^([a-z]+)(?:-(\d+))?$/) || [];
  if (qual === "parar") await parar(gaveta, agora);
  if (qual === "desfazer") await desfazer(banco, gaveta, Number(n), agora);
}

/** Como está, em uma frase, para o aviso que fica no celular enquanto ele olha e para a ficha do título. */
function comoEsta(vendo) {
  const parte = vendo.partes[vendo.parte] || vendo.partes.at(-1);
  const onde = vendo.servicos.map(({ s, nome }) => noServico(s, nome)).join(" ou ") || "no streaming";
  if (!vendo.noticia) return "Chamando o ajudante. Se ele estiver em outro celular, leva até 15 minutos.";
  if (vendo.marcada) return "Já marquei. Se vier outro episódio, sigo contando.";
  if (vendo.certo) return `${vendo.visto < UM_MINUTO ? "Começou agora" : `${minutos(vendo.visto)} de ${minutos(parte.ms)}`}. Marco sozinho quando acabar.`;
  if (vendo.semTv) return porqueSemTv(vendo.semTv);
  if (vendo.outro) return "A TV está em outro título. Volto a contar quando este voltar.";
  if (vendo.visto < UM_MINUTO) return `Esperando a TV entrar ${onde}.`;
  return `Parado em ${minutos(vendo.visto)}. Volto a contar quando ${vendo.pausado ? "você der o play" : `a TV estiver ${onde}`}.`;
}

/** Nada para acompanhar: o ajudante tira o aviso fixo e dorme até a próxima olhada. */
const NADA = { fixo: null, avisos: [], espera: null, dormir: DORMIR, abrirNaTv: null };
const fixo = (titulo, dizeres, abrir) => ({ titulo, texto: dizeres, botoes: [["Parar", "parar"]], ...(abrir && { abrir }) });

/**
 * O ajudante olhou as TVs: {versao, sessao, olhadas}, a versão dele, a hora do Vou ver na TV que o chamou (null quando ele
 * acordou sozinho) e as olhadas na ordem, com as que ficaram sem internet para mandar. Cada uma traz o nome e a marca da TV
 * (`tv` e `tipo`), que nas versões até a 3 vêm fora delas, e as que têm a mesma hora são de uma rodada, uma de cada TV. A
 * resposta traz o aviso que fica no celular enquanto ele olha (`fixo`, ou null para o tirar), os `avisos` para mostrar agora,
 * em quantos segundos olhar de novo (`espera`, acordado, ou `dormir`), o endereço para abrir numa TV, se houver (`abrirNaTv`:
 * {tv, link}, com o lugar dela na última rodada), e como está cada uma dessa rodada, para a tela dele (`tvs` e, para as versões
 * até a 3, `naTv`). Null é o pedido torto.
 */
export async function olhou(banco, gaveta, quem, { versao, sessao = null, tv, tipo, olhadas: brutas }, agora = Date.now()) {
  if (!(sessao === null || Number.isInteger(sessao)) || !Array.isArray(brutas) || !brutas.length || brutas.length > MAIS_OLHADAS || !brutas.every((o) => Number.isInteger(o?.em))) return null;
  const olhadas = brutas.map((o) => olhadaCerta({ tv, tipo, ...o }));
  const rodadas = [...Map.groupBy(olhadas, ({ em }) => em).values()];
  const rodada = rodadas.at(-1);
  const juntas = (campo) => rodada.map((o) => o[campo]).join(", ").slice(0, 200);
  await banco.prepare("UPDATE ajudantes SET tv = ?2, tipo = ?3, versao = ?4, noticia = ?5 WHERE marca = ?1").bind(quem, juntas("tv"), juntas("tipo"), inteiro(versao) ?? 0, agora).run();
  await anotarNoDiario(gaveta, brutas, olhadas);
  const tvs = rodada.map(comoATvEsta);
  return { ...(await acompanhar(banco, gaveta, sessao, rodadas, agora)), tvs, naTv: tvs[0] };
}

async function acompanhar(banco, gaveta, sessao, rodadas, agora) {
  let vendo = await lerJson(gaveta, "vendo");
  const rodada = rodadas.at(-1);
  const [{ em }] = rodada;
  // As horas de quem olha e a do toque são do mesmo relógio, o do celular.
  if (sessao !== null && vendo?.em !== sessao && em - sessao < ESPERA_O_APP) return { ...NADA, fixo: fixo("Quero Ver na TV", "Começando…"), espera: LOGO };
  const seguindo = vendo && !vendo.fim;
  const ultima = tvDaVez(seguindo ? vendo : null, rodada);
  // Também no meio de um título, a TV pode dizer que a pessoa já está em outro da lista. Sem nenhum, qualquer TV pode dizer.
  let achado = null;
  if (!seguindo || !ehEste(vendo.t, ultima)) for (const olhada of seguindo ? [ultima] : rodada) achado ||= await descobrir(banco, vendo, olhada, agora);
  // Noutra TV pode ser outra pessoa: ela só toma o lugar da que contava depois de um tempo sem esta voltar.
  const logo = seguindo && vendo.certoEm && vendo.tv === ultima.tv;
  const trocar = achado && (!seguindo || logo || em - (vendo.certoEm ?? vendo.em) > ESPERA_TROCAR);
  const avisos = vendo?.avisos || [];
  if (!seguindo && !trocar) {
    // Ela desistiu do que ia ver, e o aviso do que viu antes ainda não tinha saído.
    if (avisos.length) await gaveta.guardar("vendo", JSON.stringify({ ...vendo, avisos: [] }));
    return { ...NADA, avisos };
  }
  if (trocar) {
    if (seguindo) avisos.push(...(await marcarAs(fechar(vendo), banco, gaveta, vendo.t, agora)));
    vendo = { ...comecar(vendo, { ...achado, em }, agora), trocou: seguindo ? vendo.em : null };
  }
  ultima.deOutro = Boolean(achado) && !trocar;
  // O que já tinha sido olhado antes do toque não conta: a TV podia estar em qualquer coisa.
  const vistas = rodadas.filter(([o]) => o.em >= vendo.em && o.em > (vendo.ultima ?? 0)).flatMap((olhadas) => passar(vendo, tvDaVez(vendo, olhadas)));
  if (em - (vendo.ultima ?? vendo.em) > MAIOR_PULO) vendo.certo = false;
  vendo.noticia = agora;
  const desistiu = em - (vendo.certoEm ?? vendo.em) > (vendo.certoEm ? ESPERA_VOLTAR : ESPERA_COMECAR);
  if (desistiu && vendo.certoEm) vistas.push(...fechar(vendo));
  avisos.push(...(await marcarAs(vistas, banco, gaveta, vendo.t, agora)));
  delete vendo.avisos;
  const marcadas = vendo.parte + (vendo.marcada ? 1 : 0);
  // Se o ajudante se perder daqui em diante, a pergunta do celular é só sobre o que ele não marcou.
  if (vistas.length) await banco.prepare("UPDATE avisos SET feitas = MAX(feitas, ?2) WHERE em = ?1").bind(vendo.em, marcadas).run();
  const acabou = marcadas >= vendo.partes.length;
  if (acabou || desistiu) vendo.fim = vendo.certoEm ? "acabou" : "perdeu";
  const resposta = { ...NADA, avisos };
  if (vendo.abrir && (ultima.ligada === true || agora - vendo.desde > VALIDADE_DO_ABRIR)) {
    if (agora - vendo.desde <= VALIDADE_DO_ABRIR) resposta.abrirNaTv = { tv: rodada.indexOf(ultima), link: vendo.abrir };
    delete vendo.abrir;
  }
  await gaveta.guardar("vendo", JSON.stringify(vendo));
  const parte = vendo.partes[vendo.parte];
  const daVez = comNome(vendo.t, parte);
  const ficha = `#t-${vendo.t.id}`;
  // Sem a TV dizer o episódio, vale a ordem deles, e só a pessoa sabe se pulou algum.
  const seForOutro = parte?.episodio && vendo.certo && !vendo.marcada && !vendo.disse ? " Se for outro episódio, toque aqui." : "";
  if (!vendo.fim) return { ...resposta, fixo: fixo(`${daVez} na TV`, comoEsta(vendo) + seForOutro, ficha), espera: DE_NOVO };
  if (!acabou && !vendo.marcada && vendo.visto >= UM_MINUTO)
    resposta.avisos.push({ id: "parou", titulo: `${daVez} parou em ${minutos(vendo.visto)}`, texto: "Quando voltar a ver, toque em Vou ver na TV: continuo daí.", botoes: [], abrir: ficha });
  return resposta;
}

/**
 * Como vai o que ela foi ver no toque `em`, e o que está na TV agora: {situacao, naTv: {id, titulo, episodio, texto}}.
 * A situação é "vendo", "acabou" (o ajudante viu até onde deu, ou ela parou ou trocou) ou "perdeu" (ele não viu nada ou
 * sumiu, e quem pergunta é o app ou o aviso do celular).
 */
export async function comoVai(gaveta, em, agora = Date.now()) {
  const vendo = await lerJson(gaveta, "vendo");
  const seguindo = vendo && !vendo.fim && agora - Math.max(vendo.noticia || 0, vendo.desde) < (vendo.noticia ? SEM_NOTICIA : SEM_A_PRIMEIRA);
  const doToque = vendo?.em === em ? vendo.fim || (seguindo && "vendo") : vendo?.trocou === em && "acabou";
  const parte = vendo?.partes[vendo.parte];
  return { situacao: doToque || "perdeu", naTv: seguindo ? { id: vendo.t.id, titulo: vendo.t.titulo, episodio: parte?.episodio ? sigla(vendo.t, parte) : "", texto: comoEsta(vendo) } : null };
}
