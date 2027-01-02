/**
 * O ajudante, por este lado: o aplicativo pequeno (ajudante/) que olha a TV pela rede de casa e, com o servidor
 * (servidor/ajudante.js), marca sozinho o que a pessoa viu. Daqui o app o liga, o chama no Vamos assistir e na mistura, pergunta
 * ao servidor como vai e leva a ele as respostas dela: se era ela que estava vendo o que passou sem ninguém avisar.
 */

import { avisar, h } from "./base.js";
import { andamento, comecou, mesmoEpisodio, quemViu, sigla } from "./episodios.js";
import { eDela, ondeAlugar, ondeDeGraca, ondeVer, parteDaLista } from "./filtros.js";
import { estado, mudou, naLista } from "./nucleo.js";
import { dadosDoServico, quemAbre, semRepetir } from "./servicos.js";
import { pedirAoServidor } from "./servidor.js";

const NO_CELULAR = "quero-ver:ajudante";
/** De quanto em quanto tempo o app pergunta como vai a TV, enquanto está à vista: logo depois do toque, até ela começar, e no resto. */
const LOGO = { por: 45_000, cada: 2_500 };
const ATE_COMECAR = 10_000;
const DE_NOVO = 30_000;
/** Quanto o ajudante deste celular leva para responder ao chamado. Calado por mais que isso, só abrindo-o. */
const RESPONDE = 25_000;
/** O que se soube da TV há mais tempo que isto pode não ser mais verdade: ninguém o diz como se fosse de agora. */
const JA_MUDOU = 60_000;

/**
 * O que se sabe dos ajudantes, também sem internet: os `ligados` ({nome, tv, tipo, versao, desde, noticia}), a `versao` que há para
 * baixar, o `daqui`, que é a hora em que se ligou o deste celular, o `convite`, a hora do que ainda não foi usado, e onde ela `parou`
 * em cada título na TV (ondeParou).
 */
let sei = { ligados: [], versao: null, daqui: 0, convite: 0, parou: {}, ...lerDoCelular() };
/**
 * O que está na TV agora, ou o ajudante espera que esteja, {id, titulo, episodio, onde, nela, comecou, chamando, calado, texto, daVez,
 * duvida, negar, aberto, mistura}: o `nela` diz que ele já está nela, com ela ligada; o `comecou`, que já esteve, desde o toque; o
 * `chamando`, que o ajudante ainda não respondeu, e o `calado`, que ele, neste celular, já devia ter respondido; o `daVez`, {temporada,
 * episodio, solto, visto}, é o episódio que se conta e quanto já passou dele, null na TV que diz o ponto; a `duvida`, {n, respostas}, a
 * pergunta de se é a pessoa que está vendo, com o `onde`, "A TV está na HBO Max", e o streaming `aberto`, como o de baixo, quando ela só
 * disse o streaming e o título é um palpite; o `negar`, também {n, respostas}, o Não sou eu do que ele achou sozinho e já conta como dela;
 * e a `mistura`, {topico, vez, total, seguir, esperando}, o lugar dele na fila e o botão que mexe nela, Pular ou Continuar, que não vale
 * enquanto se espera a resposta ao último toque.
 */
let agora = null;
/** A hora do último toque dela que chamou o ajudante, e a da última resposta do servidor. */
let tocou = 0;
let soube = 0;
/** O que ela ainda pode responder: o que passou na TV sem ninguém dizer que era ela, e o streaming que ficou aberto sem se saber no quê (servidor/perguntas.js e quem_via.js). */
let passou = [];
let ficou = [];
/** O streaming que está aberto agora numa TV que não conta o que passa nele, {n, s, nome, de, texto}: só ela sabe o que está vendo. */
let aberto = null;
/** Como vai cada Vou ver na TV, pela hora do toque: "vendo", "acabou" ou "perdeu". */
const situacoes = new Map();
/** O que está indo para o servidor: ele só é perguntado depois de saber. A resposta de antes do último toque não vale. */
let indo = Promise.resolve();
let vez = 0;
let conferindo;
let relogio;
/** O que a tela diz logo depois da resposta dela, até o servidor contar como vai. */
const SEGUINDO = "Certo, sigo contando.";
/** O convite que já veio e ainda não foi entregue ao aplicativo. */
let convidado = null;

function lerDoCelular() {
  try {
    return JSON.parse(localStorage.getItem(NO_CELULAR));
  } catch {
    return null;
  }
}

function guardar(novo) {
  sei = novo;
  try {
    localStorage.setItem(NO_CELULAR, JSON.stringify(sei));
  } catch {
    // Sem onde guardar, vale enquanto o app estiver aberto.
  }
}

/** O que os ajustes mostram: {ligados, versao, daqui}, o `daqui` é o deste celular, se houver. */
export const ajudantes = () => ({ ligados: sei.ligados, versao: sei.versao, daqui: sei.ligados.find((a) => a.desde === sei.daqui) || null });
export const temAjudante = () => !estado.noClaude && sei.ligados.length > 0;
/** Se alguma TV que eles olham abre o que a pessoa escolheu, e se alguma passa os episódios sozinha, um atrás do outro (servidor/tv.js). */
export const abreNaTv = () => sei.ligados.some(({ abre, abreUm }) => abreUm ?? abre);
export const passaNaTv = () => sei.ligados.some(({ abre }) => abre);
export const naTvAgora = () => agora;
/** As perguntas do que já passou, sem o que a pessoa marcou na lista enquanto isso. */
export const oQuePassou = () => passou.flatMap((p) => {
  const daqui = naLista(p.t) || p.t;
  const episodios = p.episodios.filter((e) => !quemViu(daqui)(e));
  return (p.episodios.length ? episodios.length : daqui.estado !== "visto") ? [{ ...p, episodios }] : [];
});
/** Os tempos em que um streaming ficou aberto na TV, do mais antigo ao mais novo: [{n, s, nome, de, ate, texto}]. */
export const ondeFicou = () => ficou;
export const abertoNaTv = () => aberto;
/**
 * Onde a pessoa parou na TV, no meio do filme ou do próximo episódio dela: {temporada, episodio, ms, visto}, com o tempo dele e quanto
 * ela já viu. Null é que não parou, ou que já o viu por outro caminho.
 */
export function ondeParou(t) {
  const lugar = temAjudante() && sei.parou[t.id];
  return lugar && (lugar.episodio ? mesmoEpisodio(andamento(t).proximo, lugar) : t.estado !== "visto") ? lugar : null;
}
/** Se a pessoa está assistindo a este título da lista: a série de que já viu um episódio e tem outro para ver, ou o que parou no meio. */
export const estaAssistindo = (t) => parteDaLista(t) === "quero" && Boolean((comecou(t) && andamento(t).proximo) || ondeParou(t));
/** Como vai o que a pessoa foi ver no toque `em`; undefined é que ainda não se sabe. */
export const comoVaiOToque = (em) => (temAjudante() ? situacoes.get(em) : "perdeu");

/**
 * Pergunta ao servidor pelos ajudantes, pelo toque `em` e pelo que está na TV. Com algum ligado, pergunta de novo de tempo em
 * tempo: ele acha sozinho o que começa na TV, e o que marcou, ou a pessoa desfez no aviso, vem junto, na lista. Quem espera por
 * ela recebe a resposta à última pergunta, que é a que vale.
 */
export const conferirAjudante = (em) => (conferindo = conferir(em));

async function conferir(em) {
  clearTimeout(relogio);
  const minha = ++vez;
  const deAntes = agora;
  // Quem volta ao app depois de um tempo acha o título, mas não o que a TV fazia quando ela saiu.
  if (agora && Date.now() - Math.max(soube, tocou) > JA_MUDOU) {
    agora = { ...agora, onde: null, nela: false, duvida: null, negar: null, texto: "Vendo como está a TV…" };
    mudou();
  }
  try {
    await indo;
    const { ligados, versao, situacao, naTv, parou = {}, ...semResposta } = await pedirAoServidor("GET", "ajudante", { params: { em } });
    if (minha !== vez) return conferindo;
    const novo = sei.convite && ligados.find((a) => a.desde >= sei.convite);
    guardar({ ligados, versao, parou, daqui: novo ? novo.desde : sei.daqui, convite: novo ? 0 : sei.convite });
    if (em) situacoes.set(em, situacao);
    soube = Date.now();
    agora = naTv && { ...naTv, calado: naTv.chamando && Boolean(sei.daqui) && soube - tocou > RESPONDE };
    ({ passou = [], ficou = [], aberto = null } = semResposta);
    if (temAjudante()) estado.guarda.sincronizar();
  } catch {
    // Sem internet, vale o que já se sabia.
    if (minha !== vez) return conferindo;
    agora = deAntes;
  }
  const deNovo = Date.now() - tocou < LOGO.por ? LOGO.cada : agora && !agora.comecou ? ATE_COMECAR : DE_NOVO;
  if (temAjudante()) relogio = setTimeout(() => document.hidden || conferirAjudante(em), deNovo);
  mudou();
}

/** Abre o aplicativo do ajudante neste celular. O Chrome só deixa no toque da pessoa; sem o aplicativo, volta aos ajustes. */
function chamar(onde, dados = {}) {
  const semEle = encodeURIComponent(`${location.origin}/?ajudante=faltou#ajustes`);
  const elo = h("a", { hidden: true, href: `intent://${onde}?${new URLSearchParams(dados)}#Intent;scheme=quero-ver-ajudante;package=quero.ver.ajudante;S.browser_fallback_url=${semEle};end` });
  document.body.append(elo);
  elo.click();
  elo.remove();
}

/** O convite vai no próprio toque: o aplicativo o troca pelo passe dele, e na volta o app já o encontra ligado. */
export async function ligarAjudante() {
  convidado ||= await pedirAoServidor("POST", "ajudante/convite");
  // O Chrome só abre outro aplicativo logo depois do toque, e a internet pode ter demorado mais que isso.
  if (navigator.userActivation?.isActive === false) return avisar("A internet demorou. Toque de novo em Ligar o ajudante.");
  const { convite, em } = convidado;
  convidado = null;
  guardar({ ...sei, convite: em });
  chamar("ligar", { casa: location.origin, convite });
}

export const abrirAjudante = () => chamar("ligar");

/** O celular não achou o aplicativo: não adianta mais chamar. */
export const ajudanteFaltou = () => guardar({ ...sei, daqui: 0 });

export const desligarAjudante = ({ desde }) => pedirAoServidor("POST", "ajudante/desligar", { corpo: { desde } });

/** Os aplicativos da TV em que estes lugares passam: o canal assinado por dentro de outro streaming passa no desse outro. */
const nosAplicativos = (lugares) => semRepetir(lugares.map((s) => dadosDoServico(quemAbre(s), s.nome)).map(({ id, nome }) => ({ s: id, nome })));

/** Onde a TV vai estar: nos streamings da pessoa que têm o título e nos de graça; senão, em qualquer um que o tenha. Vazio serve para todos. */
export function ondeNaTv(t) {
  const { meus } = estado.ajustes;
  const todos = ondeVer(t, meus);
  const deGraca = ondeDeGraca(t).map((s) => s.s);
  const dela = todos.filter((s) => eDela(s, meus) || deGraca.includes(s.s));
  return nosAplicativos([dela, todos, ondeAlugar(t)].find((l) => l.length) || []);
}

/** Se o título passa no aplicativo `s` de uma TV. Ela pode ser de outra casa: vale também o streaming que a pessoa não assina. */
export const passaNo = (t, s) => nosAplicativos([ondeVer(t), ondeAlugar(t)].find((l) => l.length) || []).some((outro) => outro.s === s);

/** O título e o tempo de cada parte, como o servidor os recebe. As `partes` são as do vendo.js. */
const oQueVai = (t, partes) => ({
  t, servicos: ondeNaTv(t), partes: partes.map(({ temporada, episodio, solto, de, ate, semIntervalos }) => ({ temporada, episodio, solto, ms: ate - de, semIntervalos })),
});

/** O toque dela: o ajudante deste celular olha a TV na hora. O de outro fica sabendo na próxima olhada dele. */
function chamarOAjudante(em) {
  tocou = Date.now();
  if (sei.daqui) chamar("acompanhar", { em });
}

/**
 * A pessoa vai ver na TV o título `t`, ou já o está vendo há `ja` ms, no streaming aberto de número `n`. O `abrir` é o que uma TV deve
 * abrir, {s, endereco} (abrir_na_tv.js): o endereço vai ao servidor quando chega, e a TV é achada enquanto isso.
 */
export async function acompanharNaTv({ t, em, partes, n, ja, abrir }) {
  agora = { id: t.id, titulo: t.titulo, episodio: "", texto: "Chamando o ajudante…" };
  aberto = null;
  contar("PUT", "vendo", { em, n, ja, abrir: abrir ? { s: abrir.s } : undefined, ...oQueVai(t, partes) });
  chamarOAjudante(em);
  abrir?.endereco.then((achado) => {
    contar("PUT", "vendo/endereco", { em, abrir: achado });
  });
  await conferirAjudante(em);
}

/** O que passa na TV é o primeiro episódio das `partes` de `t`, e depois dele os outros. O `ja` é quanto já passou dele, se ela o disse. */
export function trocarNaTv(t, partes, ja) {
  if (agora?.id === t.id) agora = { ...agora, episodio: sigla(t, partes[0]), negar: null, ...(agora.duvida && { duvida: null, onde: null, texto: SEGUINDO }) };
  contar("PUT", "vendo", { trocar: true, ja, ...oQueVai(t, partes) });
}

/**
 * Começa uma mistura (mistura.js) na hora `em`, pelo título `t`. A `fila` é a promessa dos episódios sorteados, na ordem, como o
 * servidor/mistura.js os recebe: a TV é achada enquanto isso. A promessa daqui traz o erro de quando ela não chegou lá.
 */
export function misturarNaTv({ em, topico, t, fila }) {
  agora = { id: t.id, titulo: t.titulo, episodio: "", texto: "Chamando o ajudante…", mistura: { topico, vez: 1, total: 1, seguir: "Pular", esperando: true } };
  const foi = contar("PUT", "mistura", fila.then((quais) => ({ em, topico, fila: quais })));
  chamarOAjudante(em);
  mudou();
  return foi.catch((erro) => {
    agora = null;
    throw erro;
  }).finally(() => conferirAjudante());
}

/** O Pular e o Continuar da mistura. O botão só volta a valer quando o servidor responde: dois toques seguidos pulariam dois episódios. */
export function seguirNaTv(em = Date.now()) {
  agora = { ...agora, texto: "Avisando o ajudante…", mistura: { ...agora.mistura, esperando: true } };
  contar("PUT", "mistura", { em });
  chamarOAjudante(em);
  mudou();
  conferirAjudante();
}

/** Ela desligou a mistura: a TV acaba o episódio em que está, que segue contando, e o que ainda não começou não abre mais. */
export function soEsteNaTv() {
  agora = agora.comecou ? { ...agora, mistura: null } : null;
  contar("PUT", "mistura", { soEste: true });
  mudou();
  conferirAjudante();
}

/** Ela não vai mais ver o título `id` ou, sem ele, o que estiver na TV, como a mistura inteira: o ajudante para na próxima olhada. */
export function pararNaTv(id) {
  if (!id || agora?.id === id) agora = null;
  contar("PUT", "vendo", { t: null, id });
  mudou();
  conferirAjudante();
}

/**
 * A resposta dela à pergunta `n` sobre a TV: "sou" eu que estou vendo, "era" eu que vi o que passou, "outra" coisa ou "nao". O
 * `marcou` diz que o app já pôs na lista "tudo" o que passou, ou só uma "parte". A pergunta some da tela na hora.
 */
export function responder({ n, resposta, marcou }) {
  passou = passou.filter((p) => p.n !== n);
  ficou = ficou.filter((f) => f.n !== n);
  if (aberto?.n === n) aberto = null;
  if ((agora?.duvida || agora?.negar)?.n === n) {
    // O streaming segue aberto, e ela já pode dizer o que vê nele.
    if (resposta === "outra") aberto = agora.aberto;
    agora = resposta === "sou" ? { ...agora, duvida: null, texto: SEGUINDO } : null;
  }
  contar("POST", "ajudante/era", { n, resposta, marcou });
}

/**
 * Conta ao servidor o que ela disse, uma coisa depois da outra, mesmo que o app saia da tela logo depois. O `corpo` pode ser uma
 * promessa, e quem quiser saber se chegou espera a que esta devolve.
 */
function contar(metodo, caminho, corpo) {
  const foi = indo.then(async () => pedirAoServidor(metodo, caminho, { corpo: await corpo, mesmoSaindo: true }));
  indo = foi.catch(() => {});
  return foi;
}
