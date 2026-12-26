/**
 * O ajudante, por este lado: o aplicativo pequeno (ajudante/) que olha a TV pela rede de casa e, com o servidor
 * (servidor/ajudante.js), marca sozinho o que a pessoa viu. Daqui o app o liga, o chama no Vou ver na TV e pergunta ao
 * servidor como vai.
 */

import { avisar, h } from "./base.js";
import { sigla } from "./episodios.js";
import { ondeAlugar, ondeDeGraca, ondeVer } from "./filtros.js";
import { estado, mudou } from "./nucleo.js";
import { dadosDoServico, quemAbre, semRepetir } from "./servicos.js";
import { pedirAoServidor } from "./servidor.js";

const NO_CELULAR = "quero-ver:ajudante";
/** De quanto em quanto tempo o app pergunta como vai a TV, enquanto está à vista. */
const DE_NOVO = 30_000;

/**
 * O que se sabe dos ajudantes, também sem internet: os `ligados` ({nome, tv, versao, desde, noticia}), a `versao` que há para
 * baixar, o `daqui`, que é a hora em que se ligou o deste celular, e o `convite`, a hora do que ainda não foi usado.
 */
let sei = { ligados: [], versao: null, daqui: 0, convite: 0, ...lerDoCelular() };
/** O que está na TV agora, {id, titulo, episodio, texto}. */
let agora = null;
/** Como vai cada Vou ver na TV, pela hora do toque: "vendo", "acabou" ou "perdeu". */
const situacoes = new Map();
/** O que está indo para o servidor: ele só é perguntado depois de saber. A resposta de antes do último toque não vale. */
let indo = Promise.resolve();
let vez = 0;
let relogio;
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
export const naTvAgora = () => agora;
/** Como vai o que a pessoa foi ver no toque `em`; undefined é que ainda não se sabe. */
export const comoVaiOToque = (em) => (temAjudante() ? situacoes.get(em) : "perdeu");

/**
 * Pergunta ao servidor pelos ajudantes, pelo toque `em` e pelo que está na TV. Com algum ligado, pergunta de novo de tempo em
 * tempo: ele acha sozinho o que começa na TV, e o que marcou, ou a pessoa desfez no aviso, vem junto, na lista.
 */
export async function conferirAjudante(em) {
  clearTimeout(relogio);
  const minha = ++vez;
  try {
    await indo;
    const { ligados, versao, situacao, naTv } = await pedirAoServidor("GET", "ajudante", { params: { em } });
    if (minha !== vez) return;
    const novo = sei.convite && ligados.find((a) => a.desde >= sei.convite);
    guardar({ ligados, versao, daqui: novo ? novo.desde : sei.daqui, convite: novo ? 0 : sei.convite });
    if (em) situacoes.set(em, situacao);
    agora = naTv;
    if (temAjudante()) estado.guarda.sincronizar();
  } catch {
    // Sem internet, vale o que já se sabia.
    if (minha !== vez) return;
  }
  if (temAjudante()) relogio = setTimeout(() => document.hidden || conferirAjudante(em), DE_NOVO);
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

/** Onde a TV vai estar: nos streamings da pessoa que têm o título e nos de graça; senão, em qualquer um que o tenha. Vazio serve para todos. */
export function ondeNaTv(t) {
  const { meus } = estado.ajustes;
  const todos = ondeVer(t, meus);
  const deGraca = ondeDeGraca(t).map((s) => s.s);
  const dela = todos.filter((s) => meus.includes(s.s) || deGraca.includes(s.s));
  const lugares = [dela, todos, ondeAlugar(t)].find((l) => l.length) || [];
  // O canal assinado por dentro de outro streaming passa no aplicativo desse outro.
  return semRepetir(lugares.map((s) => dadosDoServico(quemAbre(s), s.nome)).map(({ id, nome }) => ({ s: id, nome })));
}

/** O título e o tempo de cada parte, como o servidor os recebe. As `partes` são as do vendo.js. */
const oQueVai = (t, partes) => ({ t, servicos: ondeNaTv(t), partes: partes.map(({ temporada, episodio, de, ate }) => ({ temporada, episodio, ms: ate - de })) });

/** A pessoa foi ver na TV o título `t`. O ajudante de outro celular fica sabendo na próxima olhada dele. */
export async function acompanharNaTv({ t, em, partes }) {
  agora = { id: t.id, titulo: t.titulo, episodio: "", texto: "Chamando o ajudante…" };
  contar({ em, ...oQueVai(t, partes) });
  if (sei.daqui) chamar("acompanhar", { em });
  await conferirAjudante(em);
}

/** O que passa na TV é outro episódio de `t`: o primeiro das `partes`, e depois dele os outros. */
export function trocarNaTv(t, partes) {
  if (agora?.id === t.id) agora = { ...agora, episodio: sigla(t, partes[0]) };
  contar({ trocar: true, ...oQueVai(t, partes) });
}

/** Ela não vai mais ver o título `id`: o ajudante para na próxima olhada, se é isso que está na TV. */
export function pararNaTv(id) {
  if (agora?.id === id) agora = null;
  contar({ t: null, id });
  conferirAjudante();
}

/** Conta ao servidor o que ela foi ver ou deixou de ver, mesmo que o app saia da tela logo depois. */
function contar(corpo) {
  indo = pedirAoServidor("PUT", "vendo", { corpo, mesmoSaindo: true }).catch(() => {});
}
