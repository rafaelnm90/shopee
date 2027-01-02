/**
 * A chave Perguntar antes de marcar, de cada TV: com ela ligada, o que passa ali só vai para Já vi depois de a pessoa dizer que era ela
 * (README.md, Decisões do Rafael).
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import {
  DARK, DUNA, HBO, NA_HBO, NO_INICIO, QUARTO, SALA, UM_MINUTO, acaoDe, acompanhar, ajudante, ambiente, as, daLista, dono, foiVer, olhar, porNaLista, relogio, tocando, tocar,
} from "./sala_da_tv.mjs";

const MATRIX = { ...DUNA, id: "filme-603", tmdb: 603, titulo: "Matrix", original: "The Matrix", duracao: 136 };
/** Uma série de episódios de vinte minutos, no mesmo streaming. */
const PARQUE = { ...DARK, id: "serie-2190", tmdb: 2190, titulo: "Parque", duracao: 20, porTemporada: [[1, 13]], onde: { assinatura: [HBO] } };
const LIGADA = { versao: 22, perguntar: [SALA.tv] };
const DESLIGADA = { versao: 22, perguntar: [] };

const duna = (m) => tocando(NA_HBO, "Duna", m, 155);
const matrix = (m) => tocando(NA_HBO, "Matrix", m, 136);
/** Os episódios da série, um atrás do outro, desde o minuto 0. */
const parque = (m) => tocando(NA_HBO, "Parque", m % 20, 20, { temporada: 1, episodio: 1 + Math.floor(m / 20) });
/** O aviso que pergunta ou, quando não há dúvida, o controle do alto das notificações, com os botões dele. */
const noCelular = ({ fixo, controle }) => (fixo ? [fixo.titulo, fixo.botoes.map(([rotulo]) => rotulo)] : [controle.titulo, controle.outros.map(({ rotulo }) => rotulo)]);
const DELA = ["Tirar daqui"];
const DA_PARA_NEGAR = ["Não sou eu", "Tirar daqui"];
const cartao = ({ cartoes: [primeiro] }) => primeiro;
const rotulos = (resposta) => cartao(resposta).botoes.map(({ rotulo }) => rotulo);
const estado = async (t) => (await daLista(t)).estado;
const vistos = async () => (await daLista(PARQUE)).vistos ?? null;

test("o que passa na TV com a chave ligada só vai para Já vi depois da resposta, e a que não tem a chave segue marcando sozinha", async () => {
  await porNaLista(DUNA, MATRIX);
  const comecou = await olhar(1, duna(1), LIGADA);
  assert.deepEqual(noCelular(comecou), ["Duna na TV?", ["Sou eu", "Não sou eu"]]);
  assert.deepEqual([cartao(comecou).vendo, cartao(comecou).texto], ["Duna", "É você que está vendo? Sem resposta, guardo o que passar e pergunto no fim."]);
  assert.deepEqual(rotulos(comecou).slice(0, 3), ["Controle remoto", "Sou eu", "Não sou eu"]);
  const acabou = await acompanhar(2, 158, (m) => (m < 155 ? duna(m) : NO_INICIO), LIGADA);
  assert.deepEqual(acabou.avisos.map(([, titulo]) => titulo), ["Era você vendo Duna?"]);
  assert.equal(await estado(DUNA), "quero", "sem a resposta, ele não entra");
  const { passou: [pergunta] } = await dono("GET", "ajudante");
  await tocar(160, `era-${pergunta.n}`);
  assert.equal(await estado(DUNA), "visto");

  // No mesmo celular, a outra TV não tem a chave.
  const noQuarto = (m) => [{ ...SALA, ...NO_INICIO }, { ...QUARTO, ...matrix(m - 200) }];
  assert.deepEqual(noCelular(await olhar(201, noQuarto(201), LIGADA)), ["Matrix", DA_PARA_NEGAR]);
  await acompanhar(202, 340, (m) => (m < 336 ? noQuarto(m) : [{ ...SALA, ...NO_INICIO }, { ...QUARTO, ...NO_INICIO }]), LIGADA);
  assert.equal(await estado(MATRIX), "visto");
});

test("o Não sou eu não deixa nada na lista; o Sou eu vale até o fim e na volta ao mesmo título, e o título seguinte pergunta de novo", async () => {
  await porNaLista(DUNA, MATRIX);
  const outro = await olhar(1, matrix(1), LIGADA);
  await tocar(1, acaoDe(outro.fixo, "Não sou eu"));
  assert.deepEqual((await acompanhar(2, 140, (m) => (m < 136 ? matrix(m) : NO_INICIO), LIGADA)).avisos, []);
  assert.equal(await estado(MATRIX), "quero");

  const dela = await olhar(200, duna(1), LIGADA);
  await tocar(200, acaoDe(dela.fixo, "Sou eu"));
  assert.deepEqual(noCelular(await olhar(201, duna(2), LIGADA)), ["Duna", DELA]);
  // Ela saiu por uma hora e voltou ao mesmo.
  await acompanhar(202, 260, NO_INICIO, LIGADA);
  assert.deepEqual(noCelular(await olhar(261, duna(3), LIGADA)), ["Duna", DELA], "ela já disse que era ela");
  await acompanhar(262, 413, (m) => duna(m - 258), LIGADA);
  assert.deepEqual(noCelular(await olhar(415, matrix(1), LIGADA)), ["Matrix na TV?", ["Sou eu", "Não sou eu"]]);
  assert.equal(await estado(DUNA), "visto");
});

test("o que ela põe pelo Vamos assistir marca sozinho, com os episódios seguintes; o que vier depois na mesma TV pergunta", async () => {
  await porNaLista(PARQUE, DUNA);
  await foiVer(PARQUE, { servicos: [HBO], partes: [1, 2, 3].map((episodio) => ({ temporada: 1, episodio, ms: 20 * UM_MINUTO })) });
  const { avisos } = await acompanhar(0, 59, parque, LIGADA);
  assert.deepEqual(avisos.map(([, titulo]) => titulo), ["Parque T1 E1 visto", "Parque T1 E2 visto"]);
  assert.deepEqual(await vistos(), { 1: "1-2" });
  assert.deepEqual(noCelular(await olhar(70, duna(1), LIGADA)), ["Duna na TV?", ["Sou eu", "Não sou eu"]]);
});

test("ligada com algo já contando sozinho, a chave passa a perguntar por ele, e o Não era eu do que já tinha saído continua valendo", async () => {
  await porNaLista(PARQUE);
  const { avisos } = await acompanhar(0, 24, parque, DESLIGADA);
  assert.deepEqual([avisos.map(([, titulo]) => titulo), await vistos()], [["Parque T1 E1 visto"], { 1: "1" }]);
  const agora = await olhar(25, parque(25), LIGADA);
  assert.deepEqual(noCelular(agora), ["Parque T1 E2 na TV?", ["Sou eu", "Não sou eu"]]);
  await acompanhar(26, 44, parque, LIGADA);
  assert.deepEqual(await vistos(), { 1: "1" }, "o que acabou depois dela espera a resposta");
  await tocar(44, `nao-${as(0)}`);
  assert.equal(await vistos(), null, "o que já tinha saído sozinho também não era ela");
  const segue = await olhar(45, parque(45), LIGADA);
  assert.deepEqual(noCelular(segue), ["Parque T1 E3 na TV?", ["Sou eu", "Não sou eu"]]);
  await tocar(45, acaoDe(segue.fixo, "Sou eu"));
  assert.deepEqual(await vistos(), { 1: "2" }, "o que passou desde que ela ligou a chave");
});

test("o que contava sozinho antes da chave, sem ninguém ter dito que era ela, não vale como resposta quando a TV volta a ele", async () => {
  await porNaLista(DUNA);
  await acompanhar(0, 30, duna, DESLIGADA);
  await acompanhar(31, 90, NO_INICIO, DESLIGADA);
  assert.deepEqual(noCelular(await olhar(91, duna(31), LIGADA)), ["Duna na TV?", ["Sou eu", "Não sou eu"]]);
});

test("desligada a chave, o que esperava a resposta continua esperando, e o seguinte conta sozinho", async () => {
  await porNaLista(DUNA, MATRIX);
  await olhar(1, duna(1), LIGADA);
  assert.deepEqual(noCelular(await olhar(2, duna(2), DESLIGADA)), ["Duna na TV?", ["Sou eu", "Não sou eu"]]);
  await acompanhar(3, 154, duna, DESLIGADA);
  assert.deepEqual(noCelular(await olhar(160, matrix(1), DESLIGADA)), ["Matrix", DA_PARA_NEGAR]);
  assert.equal(await estado(DUNA), "quero");
});

test("na LG, que só conta o aplicativo, o nome lido na foto da tela também vira uma pergunta", async () => {
  const LG = { tv: "TV da varanda", tipo: "lg", ligada: true, app: "com.wbd.stream", nome: "HBO Max" };
  const opcoes = { versao: 22, perguntar: [LG.tv] };
  await porNaLista(DUNA);
  const procura = await olhar(0, [LG], opcoes);
  assert.equal(procura.fixo.texto, "Quando aparecer na tela algo da sua lista que falta ver, eu pergunto se é você.");
  assert.equal(cartao(procura).texto, "Olho a tela dela de tempo em tempo: quando aparecer algo da sua lista que falta ver, eu pergunto se é você.");
  ambiente.IA = { run: async () => ({ choices: [{ message: { content: "Duna\n00:10:00\n-02:25:00" } }] }) };
  relogio(0.5);
  await ajudante("foto", { vez: 1, sozinha: true, olhada: { em: as(0.5), ...LG }, foto: "Zm90bw==" });
  assert.deepEqual(noCelular(await olhar(0.6, [LG], opcoes)), ["Duna na TV?", ["Sou eu", "Não sou eu"]]);
});

test("quem acaba de dizer que não é ele fica sabendo da chave, no cartão do ajudante que a tem, se ela estiver desligada", async () => {
  await porNaLista(DUNA);
  const NAO_CONTO = "Você disse que não é você, então não conto nem marco nada.";
  const depoisDoNao = async (minuto, opcoes) => {
    const { toque } = cartao(await olhar(minuto, duna(1), opcoes)).botoes.find(({ rotulo }) => rotulo === "Não sou eu");
    await tocar(minuto, toque);
    return cartao(await olhar(minuto + 1, duna(2), opcoes)).texto;
  };
  assert.equal(await depoisDoNao(0, DESLIGADA), `2 min de 2h35. ${NAO_CONTO} Mais gente usa esta TV? Toque no nome dela e ligue Perguntar antes de marcar.`);
  assert.equal(await depoisDoNao(200, LIGADA), `2 min de 2h35. ${NAO_CONTO}`);
  assert.equal(await depoisDoNao(400, { ...DESLIGADA, versao: 21 }), `2 min de 2h35. ${NAO_CONTO}`);
  const foraDaLista = cartao(await olhar(600, tocando(NA_HBO, "Receita de bolo", 5, 30), DESLIGADA)).texto;
  assert.match(foraDaLista, /^5 min de 30 min\. Não achei este nome na sua lista/);
  assert.doesNotMatch(foraDaLista, /Mais gente usa/, "só quem acabou de dizer que não é ela");
});
