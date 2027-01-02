/**
 * O que uma TV conta quando o ajudante a olha: conferir a resposta e reconhecer nela o streaming, o título e o episódio. Quem soma o
 * tempo e marca é o ajudante.js, e quem diz em palavras como ela está, o como_esta.js.
 */

import { normalizar } from "../publico/js/base.js";
import { episodiosDe, numeroDo } from "../publico/js/episodios.js";
import { dadosDoServico, servicoPeloNome } from "../publico/js/servicos.js";
import { lerJson } from "./segredos.js";

const LINHAS_DO_DIARIO = 80;
const CRUS_GUARDADOS = 15;
const PROCURAS_GUARDADAS = 20;
/** As marcas de TV que o ajudante conhece. */
const TIPOS = ["google", "lg", "samsung", "fire"];

/** O streaming de cada aplicativo que a TV só diz pelo código, como a Google TV e a Fire TV. O que vem com nome, como na LG e na Samsung, não precisa estar aqui. */
const APLICATIVOS = {
  "br.com.claro.now.smarttvclient": "claro",
  "com.netflix.ninja": "netflix",
  "com.amazon.amazonvideo.livingroom": "prime",
  "com.amazon.firebat": "prime",
  "com.amazon.avod": "prime",
  "com.amazon.avod.thirdpartyclient": "prime",
  "com.wbd.stream": "hbomax",
  "com.hbo.hbonow": "hbomax",
  "com.disney.disneyplus": "disney",
  "com.globo.globotv": "globoplay",
  "com.apple.atve.androidtv.appletv": "apple",
  "com.apple.atve.amazon.appletv": "apple",
  "com.crunchyroll.crunchyroid": "crunchyroll",
  "com.mubi": "mubi",
  "com.cbs.ott": "paramount",
  "tv.pluto.android": "pluto",
  "com.google.android.youtube.tv": "youtube",
  "com.amazon.firetv.youtube": "youtube",
  "com.google.android.videos": "google",
};

/** Quase todo streaming põe a marca no código do aplicativo, e por ela se reconhece o que ainda não se viu numa TV: [a marca, o streaming, o nome do que não está na lista do app]. */
const MARCAS = [
  [/netflix/, "netflix"], [/amazonvideo|primevideo/, "prime"], [/\b(hbo|wbd)/, "hbomax"], [/disneyplus/, "disney"], [/globoplay|globotv/, "globoplay"], [/paramount/, "paramount"],
  [/crunchyroll/, "crunchyroll"], [/telecine/, "telecine"], [/\.(claro|netcombo)/, "claro"], [/\bmubi\b/, "mubi"], [/\blooke\b/, "looke"], [/mercado(play|libre|livre)/, "mercadoplay"],
  [/\bpluto/, "pluto"], [/youtube/, "youtube"], [/netmovies/, "x-netmovies", "NetMovies"], [/\bplex/, "x-plex", "Plex"],
];
const daMarca = (app) => MARCAS.find(([marca]) => marca.test(app.toLowerCase())) || [];
const peloCodigo = (app) => APLICATIVOS[app] || daMarca(app)[1] || null;
/** Os aplicativos em que pode ser preciso ler a tela da TV para saber o que toca (a_fundo.js): os da lista e os destas olhadas. No YouTube não adianta: nele se vê de tudo. */
export const paraLer = (olhadas) => [...Object.keys(APLICATIVOS), ...olhadas.map(({ app }) => app)].filter((app) => ![null, "youtube"].includes(peloCodigo(app)));

/** A tela a que a TV volta quando o aplicativo se fecha: a inicial, a de descanso ou, na Fire TV, uma da Amazon que aparece sozinha. */
const TELA_INICIAL = /launcher|dream|backdrop|screensaver|^com\.webos\.app\.home$|^com\.amazon\.cpl$/i;
/** Como a TV vista pela depuração conta, na resposta inteira dela, que a tela de descanso está por cima do aplicativo da frente. */
const EM_DESCANSO = /"forca":"Dreaming"/;
/** E que o vídeo do aplicativo da frente parou, porque acabou ou porque a pessoa saiu dele: nem toca, nem está em pausa. */
const PAROU = /state=PlaybackState \{state=(?:\w+\()?[01]\b/;
/** E que o HDMI-CEC dela está desligado: a TV em que o Fire TV está encaixado não se apaga com ele. */
const SEM_CEC = /"cec":"0"/;
/** O que ela mostra sem ser streaming: essas duas, os ajustes, os canais, as entradas, a loja, a música e as partes da própria LG. */
const NAO_E_STREAMING = /launcher|dream|backdrop|screensaver|settings|setup|systemui|vending|venezia|katniss|tvcenter|playtv|tvinput|livetv|livechannels|\.tvx|android\.tv$|\.tv\.tvplayer|music|spotify|^com\.webos\.app\./i;

export const texto = (v, limite) => (typeof v === "string" ? v.slice(0, limite) : "");
export const inteiro = (v) => (Number.isInteger(v) && v >= 0 ? v : null);
const simOuNao = (v) => (typeof v === "boolean" ? v : null);

/**
 * Uma olhada numa TV, conferida. Toda TV diz se está ligada e o aplicativo aberto, pelo código (`app`) ou pelo nome (`nome`);
 * algumas contam também o que está tocando: `titulo`, `mais` (a linha de baixo), o episódio, a `posicao` e a `duracao`, em ms, e se ele
 * `parou`. A que está na tela de descanso, com um aplicativo atrás, `descansa`, a vista pela depuração diz se está `semCec`, e a Google TV
 * em que a pessoa já a ligou, se ela atendeu desta vez, em `depurou`.
 */
export function olhadaCerta(o) {
  const olhada = {
    em: o.em, tv: texto(o.tv, 80), tipo: texto(o.tipo, 20), app: texto(o.app, 100), nome: texto(o.nome, 100), ligada: simOuNao(o.ligada), tocando: simOuNao(o.tocando),
    titulo: texto(o.titulo, 200), mais: texto(o.mais, 200), temporada: inteiro(o.temporada), episodio: inteiro(o.episodio),
    posicao: inteiro(o.posicao), duracao: inteiro(o.duracao), erro: texto(o.erro, 200), ...(o.rede && { rede: texto(o.rede, 1500) }),
    ...(EM_DESCANSO.test(o.cru) && { descansa: true }), ...(PAROU.test(o.cru) && { parou: true }), ...(SEM_CEC.test(o.cru) && { semCec: true }),
    ...(typeof o.depurou === "boolean" && { depurou: o.depurou }),
  };
  // A Google TV conta o que tocou por último, que pode estar em pausa atrás do aplicativo da frente.
  const [naFrente, deQuem] = [peloCodigo(olhada.app), servicoPeloNome(olhada.nome)?.s];
  const deOutro = naFrente && deQuem && !deQuem.startsWith("x-") && naFrente !== deQuem;
  return deOutro ? { ...olhada, nome: "", tocando: null, titulo: "", mais: "", temporada: null, episodio: null, posicao: null, duracao: null } : olhada;
}

export const oQueToca = ({ titulo, mais }) => [titulo, mais].filter(Boolean).join(" | ");

/**
 * "T1 E3", "S01E03", "Temporada 1, episódio 3" ou "1ª temporada, ep. 3", com o número que a série dá ao episódio; e só "Episódio 3" ou,
 * nas novelas, "Capítulo 45".
 */
const EPISODIO = /(?:\b(?:[ts]|temp\.?|temporada|season)\s*0*(\d{1,3})|\b0*(\d{1,3})ª?\s*(?:temp\.|temporada))[^\p{L}\d]{0,4}(?:e|ep\.?|epis[oó]dio|episode)\s*0*(\d{1,4})(?!\d)/iu;
const SO_O_EPISODIO = /\b(?:ep\.?|epis[oó]dio|episode|cap[ií]tulo)\s*0*(\d{1,4})(?!\d)/iu;

/** O episódio escrito no meio de outras palavras, {temporada, episodio}, com a temporada null se ela não estiver, ou null. */
export function episodioEm(dizeres) {
  const [, umJeito, outroJeito, daTemporada] = dizeres.match(EPISODIO) || [];
  const episodio = daTemporada ?? dizeres.match(SO_O_EPISODIO)?.[1];
  return episodio ? { temporada: daTemporada ? Number(umJeito ?? outroJeito) : null, episodio: Number(episodio) } : null;
}

/** O episódio que a TV diz estar tocando, na posição dele na temporada, se a série o tiver. Sem a temporada, só dá para saber na série que tem uma. */
export function episodioDa(olhada, t) {
  const { temporada, episodio } = (olhada.episodio ? olhada : episodioEm(oQueToca(olhada))) || {};
  if (!episodio) return null;
  const todos = episodiosDe(t);
  const qual = temporada ?? (new Set(todos.map((e) => e.temporada)).size === 1 ? todos[0].temporada : null);
  return todos.find((e) => e.temporada === qual && [e.episodio, numeroDo(t, e)].includes(episodio)) || null;
}

/** O que se diz numa linha e cada parte dela: "Dark: Segredos" e "Dark T1 E3" também dizem "Dark". */
export const pedacosDe = (dito) => [dito, dito.slice(0, Math.max(0, dito.search(EPISODIO))), ...dito.split(/\s*[:|•·,]\s+|\s+[–—-]\s+/)];

/** Se a TV diz o nome deste título. O da série pode vir no meio de outras palavras ("Dark: T1 E3"); o do filme, só inteiro: "Duna" não é "Duna: Parte 2". */
export function ehEste(t, { titulo, mais }) {
  const ditos = [titulo, mais].filter(Boolean);
  const pedacos = t.tipo === "serie" ? ditos.flatMap(pedacosDe) : ditos;
  const nomes = [t.titulo, t.original].filter(Boolean).map(normalizar);
  return pedacos.map(normalizar).some((dito) => dito && nomes.includes(dito));
}

export const servicoDa = ({ app, nome }) => peloCodigo(app) || servicoPeloNome(nome)?.s || null;
/** O nome do streaming em que ela está, para uma frase. */
export const nomeDoServico = (olhada) => dadosDoServico(servicoDa(olhada), olhada.nome || daMarca(olhada.app)[2]).nome;
export const naTelaInicial = ({ ligada, app }) => ligada === true && TELA_INICIAL.test(app);
/** Se ela está conectada, mas ninguém a usa: na tela inicial ou na de descanso e, a Fire TV, também dormindo. */
export const emEspera = (olhada) => !olhada.erro && (naTelaInicial(olhada) || Boolean(olhada.descansa) || (olhada.tipo === "fire" && olhada.ligada === false));
export const foraDosStreamings = ({ app }) => NAO_E_STREAMING.test(app);
/** A primeira versão do ajudante que abre um episódio na Fire TV, e a que abre um streaming na LG (lg.js) e acorda as outras duas. */
const ABRE_NA_FIRE = 10;
const ABRE_NA_LG = 11;
/** Se o ajudante desta versão consegue abrir um episódio na TV desta marca e, quando ele acaba, outro. */
export const abreSozinha = (tipo, versao) => tipo === "google" || (tipo === "fire" && versao >= ABRE_NA_FIRE);
/** Se ele abre na LG, e a fotografa sem ninguém pedir. */
export const mexeNaLg = (tipo, versao) => tipo === "lg" && versao >= ABRE_NA_LG;
/** As marcas que, desligadas, continuam respondendo na rede: são as que ele acorda. */
const RESPONDEM_DESLIGADAS = ["google", "fire"];
/** Se ele acorda a TV desta marca que está desligada. */
export const acordaSozinha = (tipo, versao) => RESPONDEM_DESLIGADAS.includes(tipo) && versao >= ABRE_NA_LG;
/** Os códigos que se conhecem do aplicativo de um streaming. */
export const codigosDe = (s) => Object.keys(APLICATIVOS).filter((app) => APLICATIVOS[app] === s);
/** Dos `aplicativos` que uma TV diz que tem, {código: nome}, o código do de um streaming, ou null. */
export const aplicativoDe = (aplicativos, s) => Object.keys(aplicativos || {}).find((app) => servicoDa({ app, nome: aplicativos[app] }) === s) || null;
/** Se esta TV abre algo do streaming `s`: a que recebe o endereço ou a LG que tem o aplicativo dele. */
export const abreNela = ({ abre, aplicativos }, s) => Boolean(abre || aplicativoDe(aplicativos, s));
/** As que só dizem o aplicativo da frente, e nunca o que passa nele. */
export const soOAplicativo = ({ tipo }) => ["lg", "samsung"].includes(tipo);
/** As que contam tudo o que o Android sabe do aplicativo da frente: a Fire TV e a Google TV em que a pessoa ligou a depuração. */
export const pelaDepuracao = ({ tipo, depurou }) => tipo === "fire" || depurou === true;
export const mostrando = ({ ligada, tocando, noMenu, app, nome }) => ligada !== false && tocando !== false && !noMenu && Boolean(app || nome) && !foraDosStreamings({ app });
/** Se ela conta alguma coisa do que toca no aplicativo da frente, e não só qual é ele. O que estava escrito na tela some com os controles do vídeo, e não conta. */
export const contaOQueToca = (olhada) => olhada.tocando !== null || (!olhada.lido && (olhada.posicao !== null || Boolean(oQueToca(olhada))));

/** O serviço do controle remoto da Google TV: da versão 7.1 em diante, é sempre o nome dele que ela dá, no lugar do aplicativo da tela. */
const DO_CONTROLE = "com.google.android.tv.remote.service";
/** Se a TV ligada não conta nem em que aplicativo está. O Cast, que é outra conversa com ela, ainda pode dizer algo. */
export const naoDizOnde = ({ app, nome }) => app === DO_CONTROLE && !nome;

/** Os porquês que só a pessoa resolve, com qualquer TV. */
const SO_A_PESSOA = {
  "sem-wifi": "O celular está sem Wi-Fi, e é por ele que falo com a TV.",
  "nao-conhece": "A TV esqueceu este celular. Toque em Pôr outra TV no ajudante e escolha esta de novo.",
};
/**
 * Por que esta TV não respondeu, sem fazer disso um problema: as da pessoa podem ser de casas diferentes (README.md, Decisões do Rafael).
 */
export const porqueSemTv = (erro) => SO_A_PESSOA[erro] || (erro === "outro-wifi" ? "Está em outro Wi-Fi." : "Desligada ou longe daqui.");
/** O que se diz da TV desligada: o `sinal`, o `estado`, o que a pessoa faz para ligá-la, o que ele faz por ela e quando ela `volta`. */
const DESLIGADA = { sinal: "desligada", estado: "TV desligada.", ligue: "ligue a TV", ligo: "ligo a TV", volta: "ela ligar" };
/**
 * A Fire TV quase sempre é um aparelho encaixado na TV. Dormindo, ela responde, sem saber se a TV está desligada ou em outra entrada, com a
 * pessoa vendo a antena: dela só se diz que está em espera (README.md, Decisões do Rafael). A que nem responde está desligada mesmo.
 */
const FIRE_EM_ESPERA = { sinal: "emEspera", estado: "Fire TV em espera.", ligue: "aperte a casinha no controle do Fire TV", ligo: "acordo o Fire TV", volta: "você voltar a ele" };
const FIRE_DESLIGADO = { sinal: "desligada", estado: "Fire TV desligado.", ligue: "ligue o Fire TV", ligo: "ligo o Fire TV", volta: "ele ligar" };
export const daDesligada = (tipo, semResposta) => (tipo !== "fire" ? DESLIGADA : semResposta ? FIRE_DESLIGADO : FIRE_EM_ESPERA);
/** A TV que ele achou está desligada, e só a pessoa pode ligá-la. O `depois` é o que ele faz então. */
export const pedirParaLigar = ({ nome, tipo }, depois) =>
  `${nome} está ${tipo === "fire" ? "em espera. Aperte a casinha no controle do Fire TV" : "desligada. Ligue"}, e eu ${depois}.`;
/** Se a TV só não foi achada. */
export const naoAchada = ({ erro }) => Boolean(erro) && !SO_A_PESSOA[erro];
/**
 * Nenhuma TV da pessoa respondeu: o que ela faz e, com o `depois`, o que ele faz então. A `longe` é a TV para a qual ela deve levar o
 * celular, {nome, wifi}, quando se sabe qual (deOndeSaiu).
 */
export function semNenhumaTv(erro, depois = "", longe = null) {
  if (erro === "nao-conhece") return porqueSemTv(erro);
  const dizeres = erro === "sem-wifi" ? "O celular está sem Wi-Fi. Ligue o Wi-Fi dele"
    : longe ? `Não achei nenhuma TV neste Wi-Fi. ${longe.nome} fica no Wi-Fi ${longe.wifi}: passe o celular para ele`
      : "Não achei nenhuma TV neste Wi-Fi. Ligue a sua, com o celular no mesmo Wi-Fi dela";
  return `${dizeres}${depois && `, e eu ${depois}`}.`;
}

/** Por quanto tempo a TV de que o celular se afastou continua sendo a que a pessoa quer: na mesma casa, ele passa de um Wi-Fi ao outro. */
const ACABOU_DE_SAIR = 3 * 60 * 60_000;

/**
 * A TV de cujo Wi-Fi o celular acabou de sair, {nome, wifi}, quando ele está num em que nenhuma das dela fica, ou null. O `diario` é o
 * que cada uma foi contando (anotarNoDiario): a hora em que ela sumiu é a do primeiro erro depois da última resposta.
 */
export function deOndeSaiu(diario, rodada) {
  if (!rodada.length || !rodada.every(({ erro }) => erro === "outro-wifi")) return null;
  const sumiu = ({ tv }) => {
    const dela = diario.filter((o) => o.tv === tv);
    const ultima = dela.findLastIndex(({ erro }) => !erro);
    return ultima < 0 ? 0 : (dela[ultima + 1]?.em ?? 0);
  };
  const [em, qual] = rodada.map((olhada) => [sumiu(olhada), olhada]).reduce((a, b) => (b[0] > a[0] ? b : a));
  return qual.wifi && qual.em - em < ACABOU_DE_SAIR ? { nome: qual.apelido, wifi: qual.wifi } : null;
}

/** Se a TV está onde o celular está: a que não o conhece mais também responde. */
const estaAqui = ({ erro }) => !erro || erro === "nao-conhece";

/**
 * Que TVs dela ficam na mesma casa: {tv: {outra: sim ou não}}, da Google TV e da Fire TV, que respondem também desligadas. As que já
 * responderam juntas ficam; a que se calou com a outra respondendo, não. Do celular sem Wi-Fi, nada se aprende. O `diario` serve a quem já
 * usava o ajudante antes disto.
 */
export async function aprenderVizinhas(gaveta, diario, rodadas) {
  const antes = await lerJson(gaveta, "vizinhas");
  const vizinhas = structuredClone(antes) || {};
  for (const rodada of [...Map.groupBy(diario, ({ em }) => em).values(), ...rodadas]) {
    for (const { tv } of rodada.filter(estaAqui)) {
      const outras = rodada.filter((outra) => outra.tv !== tv && outra.erro !== "sem-wifi" && RESPONDEM_DESLIGADAS.includes(outra.tipo));
      for (const outra of outras) (vizinhas[tv] ||= {})[outra.tv] ||= estaAqui(outra);
    }
  }
  if (JSON.stringify(vizinhas) !== JSON.stringify(antes)) await gaveta.guardar("vizinhas", JSON.stringify(vizinhas));
  return vizinhas;
}

/**
 * Se nenhuma outra TV dela pode estar onde esta está. A que não responde pode ser a que ela vai ligar, mas não a de outra casa: duas
 * casas podem ter o Wi-Fi com os mesmos endereços, e daqui só parece que a de lá está desligada.
 */
export const soElaAqui = ({ tv }, rodada, vizinhas) => rodada.every((outra) => outra.tv === tv || outra.erro === "outro-wifi" || vizinhas[outra.tv]?.[tv] === false);

/**
 * O que cada TV foi contando, uma linha a cada mudança, e a resposta inteira dela para cada aplicativo: é daqui que se aprende como cada
 * um fala. Devolve o diário, com as linhas novas.
 */
export async function anotarNoDiario(gaveta, brutas, olhadas) {
  const diario = (await lerJson(gaveta, "tv-contou")) || [];
  // O erro de uma TV fora de alcance traz a porta por onde o celular saiu, outra a cada vez: sem os números, é o mesmo.
  const semNumeros = ({ erro }) => String(erro).replace(/\d+/g, "");
  const igual = (a, b) => a && semNumeros(a) === semNumeros(b) && ["app", "nome", "titulo", "mais", "episodio", "ligada", "tocando", "descansa"].every((campo) => a[campo] === b[campo]);
  const antes = new Map(diario.map((o) => [o.tv, o]));
  const novas = olhadas.filter((o) => {
    // A resposta da que não soube dizer o nome do Wi-Fi (`rede`) entra uma vez.
    const mudou = !igual(antes.get(o.tv), o) || (o.rede && !diario.some(({ tv, rede }) => tv === o.tv && rede));
    antes.set(o.tv, o);
    return mudou;
  });
  if (!novas.length) return diario;
  diario.push(...novas);
  await gaveta.guardar("tv-contou", JSON.stringify(diario.slice(-LINHAS_DO_DIARIO)));
  const crus = new Map((await lerJson(gaveta, "tv-cru")) || []);
  brutas.forEach(({ cru }, i) => {
    if (typeof cru !== "string" || !cru || !novas.includes(olhadas[i])) return;
    const { em, tipo, app, nome, titulo, tocando } = olhadas[i];
    const chave = [tipo, app, nome, Boolean(titulo), tocando].join("|");
    crus.delete(chave);
    crus.set(chave, { em, cru: cru.slice(0, 4000) });
  });
  await gaveta.guardar("tv-cru", JSON.stringify([...crus].slice(-CRUS_GUARDADOS)));
  return diario;
}

/**
 * O que uma procura do ajudante viu na rede, só em números: as TVs de cada marca que `responderam`, as `portas` delas abertas, os
 * aparelhos que atendem na porta do `dial`, os `fireTvs` que há entre eles, também os que estão com a depuração desligada, e os
 * `aparelhos` da rede. É daqui que se descobre por que uma TV não apareceu.
 */
export async function anotarProcura(gaveta, { responderam, portas, dial, fireTvs, aparelhos }, agora = Date.now()) {
  const quantos = (n) => inteiro(n) ?? 0;
  const deCada = (o) => TIPOS.map((tipo) => quantos(o?.[tipo]));
  const antes = (await lerJson(gaveta, "tv-procuras")) || [];
  const esta = { em: agora, responderam: deCada(responderam), portas: deCada(portas), dial: quantos(dial), fireTvs: quantos(fireTvs), aparelhos: quantos(aparelhos) };
  await gaveta.guardar("tv-procuras", JSON.stringify([...antes, esta].slice(-PROCURAS_GUARDADAS)));
}
