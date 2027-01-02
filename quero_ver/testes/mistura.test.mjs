/** A mistura, pelo lado do servidor: a TV passa um episódio atrás do outro, sem ninguém tocar em nada, e nunca é tomada de quem a usa. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { andamento } from "../publico/js/episodios.js";
import {
  DESLIGADA, DUNA, HBO, NA_HBO, NA_NETFLIX, NETFLIX, NO_INICIO, SALA, SO_O_CONTROLE, UM_MINUTO, acaoDe, ajudante, ambiente, as, daLista, deixarPassar, dono, foiVer, olhar, porNaLista, relogio, tocando, tocar,
} from "./sala_da_tv.mjs";

const RICK = { id: "serie-60625", tmdb: 60625, tipo: "serie", titulo: "Rick and Morty", ano: 2013, duracao: 22, terminou: true, porTemporada: [[1, 11], [2, 10]], estado: "quero", adicionado: 1, onde: { assinatura: [HBO] } };
const BOJACK = { id: "serie-61222", tmdb: 61222, tipo: "serie", titulo: "BoJack Horseman", ano: 2014, duracao: 26, terminou: true, porTemporada: [[1, 12]], estado: "quero", adicionado: 1, onde: { assinatura: [NETFLIX] } };
const PINGU = { id: "serie-2085", tmdb: 2085, tipo: "serie", titulo: "Pingu", ano: 1990, duracao: 5, terminou: true, porTemporada: [[1, 26]], estado: "quero", adicionado: 1, onde: { assinatura: [HBO] } };
const NO_YOUTUBE = { ligada: true, app: "com.google.android.youtube.tv" };
/** A que diz que o aplicativo da tela está tocando, mas não em que ponto. */
const [TOCA_NA_HBO, TOCA_NA_NETFLIX] = [NA_HBO, NA_NETFLIX].map((tv) => ({ ...tv, tocando: true }));
const NAO_CONTA = "Esta TV não me conta quando acaba, nem se está em pausa.";

const endereco = (t, episodio) => `https://exemplo.invalid/${t.id}/${episodio}`;
/** O que o ajudante recebe para abrir na TV do lugar `tv` da rodada. */
const paraAbrir = (tv, t, episodio) => ({ tv, link: endereco(t, episodio), aplicativos: t === BOJACK ? ["com.netflix.ninja"] : ["com.wbd.stream", "com.hbo.hbonow"] });
const item = (t, episodio, resto) => ({
  id: t.id, temporada: 1, episodio, ms: t.duracao * UM_MINUTO, nome: `${t.titulo} T1 E${episodio}`, servico: t.onde.assinatura[0], link: `${endereco(t, episodio)}/pagina`, video: endereco(t, episodio), ...resto,
});
const FILA = [item(RICK, 1), item(BOJACK, 1), item(BOJACK, 2), item(RICK, 2)];

/** Ela tocou em Começar na TV. */
async function comecar(fila = FILA, { em = 0, topico = "Desenho" } = {}) {
  relogio(em);
  return dono("PUT", "mistura", { em: as(em), topico, fila });
}
const vistosDe = async (t) => andamento(await daLista(t)).vistos;

/**
 * Uma Google TV que toca o que o ajudante manda abrir. `conta` é o que ela diz: "tudo", com o título e o ponto, se o aplicativo "toca",
 * só qual é o "aplicativo" ou "nada". `noFim` é o que ela faz sozinha quando o episódio acaba: "inicio", volta à tela inicial; "emenda",
 * o streaming segue para outro episódio da mesma série; "parada", fica em pausa no último segundo dele. Ela leva `demora` minutos para
 * trocar.
 */
function tvQueToca({ conta = "tudo", noFim = "inicio", demora = 0.1, ligaEm = 0 } = {}) {
  const abertos = [];
  let noAr = null;
  let proximo = null;
  return {
    abertos,
    abrir(link, minuto) {
      abertos.push([link, minuto]);
      proximo = { t: [RICK, BOJACK, PINGU].find(({ id }) => link.includes(id)), desde: minuto + demora };
    },
    mostra(minuto) {
      if (minuto < ligaEm) return DESLIGADA;
      if (conta === "nada") return SO_O_CONTROLE;
      if (proximo && minuto >= proximo.desde) [noAr, proximo] = [proximo, null];
      if (!noAr) return NO_INICIO;
      const { t, desde } = noAr;
      const tv = t === BOJACK ? NA_NETFLIX : NA_HBO;
      const passou = minuto - desde;
      const acabou = passou >= t.duracao;
      if (acabou && noFim === "inicio") return NO_INICIO;
      if (conta === "aplicativo") return tv;
      if (conta === "toca") return { ...tv, tocando: true };
      if (acabou && noFim === "parada") return { ...tocando(tv, t.titulo, t.duracao - 0.02, t.duracao), tocando: false };
      return tocando(tv, t.titulo, passou % t.duracao, t.duracao);
    },
  };
}

/** Quanto tempo, em minutos, a TV esperou entre o fim de cada episódio e a hora de abrir o seguinte. */
const folgasDe = (tv, fila) => tv.abertos.slice(1).map(([, quando], i) => quando - tv.abertos[i][1] - 0.1 - fila[i].ms / UM_MINUTO);
const titulosDe = (avisos) => avisos.map((a) => a.titulo);

beforeEach(() => porNaLista(RICK, BOJACK, PINGU, DUNA));

const QUE_DIZ = { tudo: "tudo", toca: "se toca", aplicativo: "só o aplicativo" };
for (const [conta, noFim] of [["tudo", "inicio"], ["tudo", "emenda"], ["tudo", "parada"], ["toca", "inicio"], ["toca", "emenda"], ["aplicativo", "inicio"]]) {
  test(`a TV que diz ${QUE_DIZ[conta]} (no fim, ${noFim}) passa um episódio atrás do outro, sem ninguém tocar em nada`, async () => {
    await comecar();
    const tv = tvQueToca({ conta, noFim });
    const { avisos, minuto } = await deixarPassar(tv, 0, 300);
    assert.deepEqual(tv.abertos.map(([link]) => link), FILA.map(({ video }) => video), "na ordem do sorteio, cada um uma vez");
    // A que não diz o ponto nem sai do episódio deixa passar um minuto do fim, para não cortar o final de ninguém.
    const [cedo, tarde] = conta === "tudo" ? [-0.1, 0.2] : noFim === "inicio" ? [0, 0.2] : [1, 1.3];
    for (const folga of folgasDe(tv, FILA)) assert.ok(folga >= cedo && folga <= tarde, `abriu ${folga.toFixed(2)} min depois do fim`);
    assert.deepEqual([await vistosDe(RICK), await vistosDe(BOJACK)], [2, 2]);
    assert.deepEqual(avisos.map(([titulo]) => titulo), ["Rick and Morty T1 E1 visto", "BoJack Horseman T1 E1 visto", "BoJack Horseman T1 E2 visto", "Rick and Morty T1 E2 visto", "O sorteio automático de Desenho acabou"]);
    assert.ok(minuto < 102, "acabou, o ajudante dorme");
    assert.deepEqual((await dono("GET", "ajudante")).ficou, [], "o tempo da mistura não vira pergunta");
  });
}

/* Decisão do Rafael: README.md, o Sorteio automático só passa ao seguinte quando o episódio acaba de verdade. */
for (const conta of ["aplicativo", "nada"]) test(`a TV que não diz se está em pausa (conta: ${conta}) não passa ao seguinte pelo relógio: o celular pergunta uma vez, e o toque dela passa`, async () => {
  await comecar([item(RICK, 1), item(BOJACK, 1)]);
  const tv = tvQueToca({ conta, noFim: "emenda" });
  const pergunta = "Rick and Morty T1 E1 acabou?";
  // Ela parou o episódio logo no começo e só voltou a ele quase uma hora depois.
  const parada = await deixarPassar(tv, 0, 75);
  assert.deepEqual([tv.abertos.length, parada.avisos.map(([titulo]) => titulo), await vistosDe(RICK)], [1, [pergunta], 0]);
  assert.ok(parada.avisos[0][1] >= 22 && parada.avisos[0][1] < 22.5, "pergunta na hora em que ele devia acabar");
  const seAcabou = `Se acabou, toque em Próximo, e eu abro BoJack Horseman T1 E1. ${NAO_CONTA}`;
  assert.deepEqual([parada.fixo, parada.espera], [{ titulo: pergunta, texto: seAcabou, botoes: [["Próximo", "parar"], ["Parar", "chega"]], abrir: "#lista" }, 60]);
  const { naTv } = await dono("GET", "ajudante");
  assert.deepEqual([naTv.texto, naTv.mistura.seguir], [seAcabou, "Próximo"]);

  await tocar(76, "parar");
  const passou = await olhar(76.1, tv.mostra(76.1), { sessao: 0 });
  assert.deepEqual([titulosDe(passou.avisos), passou.abrirNaTv.link], [["Rick and Morty T1 E1 visto"], endereco(BOJACK, 1)]);
  tv.abrir(passou.abrirNaTv.link, 76.1);
  await olhar(76.3, tv.mostra(76.3), { sessao: 0 });
  // A ficha conta os comerciais da TV, e o episódio acaba antes do tempo dela.
  const { fixo } = await olhar(95, tv.mostra(95), { sessao: 0 });
  assert.equal(fixo.texto, `19 min de 26 min, pelo relógio. Quando acabar, toque em Acabou, que é o último da fila. ${NAO_CONTA}`);
  await tocar(95.1, acaoDe(fixo, "Acabou"));
  assert.deepEqual(titulosDe((await olhar(95.2, tv.mostra(95.2), { sessao: 0 })).avisos), ["BoJack Horseman T1 E1 visto", "O sorteio automático de Desenho acabou"]);
});

test("na pergunta de se acabou, o toque no aviso de um episódio de antes não vale, e sem resposta nenhuma por 4 horas ela acaba", async () => {
  await comecar([item(RICK, 1), item(RICK, 2), item(RICK, 3)]);
  const tv = tvQueToca({ conta: "nada" });
  const perguntou = [];
  const ver = async (de, ate) => {
    for (let minuto = de; minuto <= ate; minuto++) {
      const { avisos, abrirNaTv, fixo } = await olhar(minuto, tv.mostra(minuto), { sessao: 0 });
      perguntou.push(...avisos);
      if (abrirNaTv) tv.abrir(abrirNaTv.link, minuto);
      if (!fixo) return minuto;
    }
  };
  await ver(0, 25);
  const [{ botoes: [[rotulo, doPrimeiro]] }] = perguntou;
  assert.equal(rotulo, "Próximo");
  await tocar(25.5, doPrimeiro);
  await ver(26, 50);
  assert.deepEqual(titulosDe(perguntou), ["Rick and Morty T1 E1 acabou?", "Rick and Morty T1 E1 visto", "Rick and Morty T1 E2 acabou?"]);
  await tocar(50.5, doPrimeiro);
  await ver(51, 60);
  assert.deepEqual([tv.abertos.length, perguntou.length], [2, 3], "o toque atrasado não passa outro");

  // A conta das 4 horas é do último toque dela.
  assert.equal(await ver(61, 400), 266);
  assert.deepEqual([titulosDe(perguntou).slice(3), await vistosDe(RICK)], [["Rick and Morty T1 E2 visto"], 2]);
});

test("a TV que se calou no meio do episódio e volta a dizer que toca, sem o ponto, não o acaba pela conta do relógio; desligada, ele não passou do fim", async () => {
  await comecar();
  await olhar(0, NO_INICIO, { sessao: 0 });
  for (let minuto = 1; minuto <= 5; minuto++) await olhar(minuto, TOCA_NA_HBO, { sessao: 0 });
  for (let minuto = 6; minuto <= 50; minuto++) await olhar(minuto, NA_HBO, { sessao: 0 });
  for (let minuto = 51; minuto <= 60; minuto++) assert.equal((await olhar(minuto, TOCA_NA_HBO, { sessao: 0 })).abrirNaTv, null);
  const { fixo } = await olhar(61, DESLIGADA, { sessao: 0 });
  assert.match(fixo.texto, /^TV desligada\. Você parou em 22 min\. /);
  assert.deepEqual(titulosDe((await olhar(64, DESLIGADA, { sessao: 0 })).avisos), ["Rick and Morty T1 E1 visto"]);
});

test("a TV que voltou a dizer o ponto, bem depois da pergunta, é quem diz que o episódio acabou", async () => {
  await comecar();
  await olhar(0, NO_INICIO, { sessao: 0 });
  for (let minuto = 1; minuto <= 50; minuto++) await olhar(minuto, NA_HBO, { sessao: 0 });
  assert.equal((await olhar(51, tocando(NA_HBO, "Rick and Morty", 12, 22), { sessao: 0 })).fixo.texto, "12 min de 22 min. Depois: BoJack Horseman T1 E1.");
  assert.equal((await olhar(61, tocando(NA_HBO, "Rick and Morty", 22, 22), { sessao: 0 })).abrirNaTv.link, endereco(BOJACK, 1));

  // Só o ponto, sem dizer se toca, também basta.
  const soOPonto = (minuto) => ({ ...tocando(NA_NETFLIX, "BoJack Horseman", minuto, 26), tocando: undefined });
  for (let minuto = 1; minuto <= 12; minuto++) await olhar(61 + minuto, soOPonto(minuto), { sessao: 0 });
  assert.equal((await olhar(74, soOPonto(13), { sessao: 0 })).fixo.texto, "13 min de 26 min. Depois: BoJack Horseman T1 E2.");
});

test("na TV que só diz o aplicativo, quem volta à tela inicial bem depois da pergunta saiu por conta própria: nada abre sozinho", async () => {
  await comecar();
  await olhar(0, NO_INICIO, { sessao: 0 });
  for (let minuto = 1; minuto <= 50; minuto++) await olhar(minuto, NA_HBO, { sessao: 0 });
  const { avisos, abrirNaTv, fixo } = await olhar(51, NO_INICIO, { sessao: 0 });
  assert.deepEqual([titulosDe(avisos), abrirNaTv, fixo.botoes[0]], [["Rick and Morty T1 E1 visto"], null, ["Continuar", "parar"]]);
});

test("o Próximo no começo do episódio só o pula, e a TV que costuma dizer se toca e falhou uma vez não faz o celular perguntar", async () => {
  await comecar([item(RICK, 1), item(BOJACK, 1)]);
  await olhar(0, SO_O_CONTROLE, { sessao: 0 });
  await olhar(1, SO_O_CONTROLE, { sessao: 0 });
  assert.equal((await olhar(5, SO_O_CONTROLE, { sessao: 0 })).fixo.texto, `4 min de 22 min, pelo relógio. Quando acabar, toque em Próximo, e eu abro BoJack Horseman T1 E1. ${NAO_CONTA}`);
  await tocar(12, "parar");
  const { avisos, abrirNaTv } = await olhar(12.1, SO_O_CONTROLE, { sessao: 0 });
  assert.deepEqual([avisos, abrirNaTv.link, await vistosDe(RICK)], [[], endereco(BOJACK, 1), 0]);

  for (let minuto = 13; minuto <= 36; minuto++) await olhar(minuto, TOCA_NA_NETFLIX, { sessao: 0 });
  const falhou = await olhar(40, NA_NETFLIX, { sessao: 0 });
  assert.deepEqual([titulosDe(falhou.avisos), falhou.fixo], [["BoJack Horseman T1 E1 visto", "O sorteio automático de Desenho acabou"], null]);
});

test("conta como vai no aviso do celular e no app, com o que vem depois", async () => {
  await comecar();
  assert.deepEqual((({ texto, comecou, chamando }) => [texto, comecou, chamando])((await dono("GET", "ajudante")).naTv), ["Procurando a sua TV…", false, true]);
  const abriu = await olhar(0, NO_INICIO, { sessao: 0 });
  assert.deepEqual(abriu.abrirNaTv, paraAbrir(0, RICK, 1));
  assert.deepEqual([abriu.fixo, abriu.espera], [{ titulo: "Rick and Morty T1 E1 na TV", texto: "Abrindo na HBO Max.", botoes: [["Pular", "parar"], ["Parar", "chega"]], abrir: "#lista" }, 10]);
  assert.equal((await olhar(0.5, TOCA_NA_HBO, { sessao: 0 })).fixo.texto, "Começou agora. Depois: BoJack Horseman T1 E1.");
  const { fixo, espera, abrirNaTv, cartoes } = await olhar(5.5, TOCA_NA_HBO, { sessao: 0 });
  assert.deepEqual([fixo.texto, espera, abrirNaTv], ["5 min de 22 min. Depois: BoJack Horseman T1 E1.", 60, null]);
  assert.deepEqual(cartoes, [{ ativa: true, cor: "#5ff2a6", estado: "TV ativa agora, na HBO Max.", vendo: "Rick and Morty T1 E1", foi: 23, texto: fixo.texto, botoes: [] }], "quem escolheu o episódio foi ele");
  assert.deepEqual((await dono("GET", "ajudante")).naTv, {
    id: RICK.id, titulo: "Rick and Morty", episodio: "T1 E1", onde: null, nela: true, comecou: true, chamando: false, texto: "5 min de 22 min. Depois: BoJack Horseman T1 E1.", daVez: { temporada: 1, episodio: 1, visto: 5 * UM_MINUTO }, duvida: null, negar: null, aberto: null, mistura: { topico: "Desenho", vez: 1, total: 4, seguir: "Pular" },
  });
  // A TV que não respondeu uma vez não some da conta. O celular sem Wi-Fi não sabe dela, e diz isso.
  assert.equal((await olhar(5.7, { erro: "calada" }, { sessao: 0 })).fixo.texto, "5 min de 22 min. Depois: BoJack Horseman T1 E1.");
  assert.equal((await olhar(5.8, { erro: "sem-wifi" }, { sessao: 0 })).fixo.texto, "O celular está sem Wi-Fi. Ligue o Wi-Fi dele, e eu sigo daqui.");
  assert.equal((await olhar(6, { ...NA_HBO, tocando: false }, { sessao: 0 })).fixo.texto, "Em pausa, em 6 min. Depois: BoJack Horseman T1 E1.");
});

test("com a TV desligada, espera ela ligar para abrir; se ela não liga em 20 minutos, desiste e diz", async () => {
  await comecar();
  const { fixo, espera, abrirNaTv } = await olhar(0, DESLIGADA, { sessao: 0 });
  assert.deepEqual([fixo.titulo, fixo.texto, espera, abrirNaTv], ["Sorteio automático", "TV da sala está desligada. Ligue, e eu começo por Rick and Morty T1 E1 na HBO Max.", 10, null]);
  assert.equal((await dono("GET", "ajudante")).naTv.comecou, false);
  assert.equal((await olhar(0.1, { erro: "sem resposta" }, { sessao: 0 })).fixo.texto, "Não achei nenhuma TV neste Wi-Fi. Ligue a sua, com o celular no mesmo Wi-Fi dela, e eu começo por Rick and Morty T1 E1 na HBO Max.");
  // Com o celular fora do Wi-Fi da TV, o recado diz para qual passar.
  relogio(0.2);
  const { fixo: { texto: longe } } = (await ajudante("olhou", { versao: 12, sessao: as(0), tvs: [{ ...SALA, wifi: "Casa 5G" }], olhadas: [{ em: as(0.2), ...SALA, erro: "outro-wifi" }] })).dados;
  assert.equal(longe, "Não achei nenhuma TV neste Wi-Fi. TV da sala fica no Wi-Fi Casa 5G: passe o celular para ele, e eu começo por Rick and Morty T1 E1 na HBO Max.");
  const tv = tvQueToca({ ligaEm: 12 });
  await deixarPassar(tv, 0.5, 13);
  assert.equal(tv.abertos.length, 1);
  assert.ok(tv.abertos[0][1] < 12.2);

  await comecar(FILA, { em: 60 });
  const { avisos, minuto } = await deixarPassar(tvQueToca({ ligaEm: 999 }), 60, 200);
  assert.deepEqual(avisos.map(([titulo]) => titulo), ["O sorteio automático de Desenho não começou"]);
  assert.ok(minuto > 80 && minuto < 80.5);

  // Os vinte minutos contam de quando ela ligou.
  await comecar(FILA, { em: 200 });
  await olhar(200, DESLIGADA, { sessao: 200 });
  assert.equal((await olhar(215, NO_INICIO, { sessao: 200 })).abrirNaTv.link, endereco(RICK, 1));
  assert.equal((await olhar(234, NO_INICIO, { sessao: 200 })).fixo.texto, "A TV não abriu sozinha. Abra o episódio na HBO Max pelo controle ou toque em Pular.");
  assert.deepEqual(titulosDe((await olhar(236, NO_INICIO, { sessao: 200 })).avisos), ["O sorteio automático de Desenho não começou"]);
});

test("o toque dela liga a TV desligada, no começo e no Continuar; entre um episódio e outro, ninguém acende a TV", async () => {
  const naDe11 = async (minuto, tv, opcoes) => (({ fixo, abrirNaTv }) => [fixo?.texto, abrirNaTv])(await olhar(minuto, tv, { sessao: 0, versao: 11, ...opcoes }));
  await comecar();
  assert.deepEqual(await naDe11(0, DESLIGADA), ["TV da sala está ligando, para abrir na HBO Max.", { ...paraAbrir(0, RICK, 1), acordar: true }]);
  assert.deepEqual(await naDe11(0.2, NO_INICIO), ["Abrindo na HBO Max.", null]);
  await naDe11(0.5, NA_HBO);
  // Ela desligou a TV no meio. O Continuar é o toque dela.
  for (const minuto of [5, 6, 7]) await naDe11(minuto, DESLIGADA);
  assert.deepEqual(await naDe11(8, DESLIGADA, { versao: 10 }), ["TV desligada. Você parou em 5 min. Para voltar, ligue a TV e toque em Continuar.", null]);
  assert.deepEqual(await naDe11(8.1, DESLIGADA), ["TV desligada. Você parou em 5 min. Para voltar, toque em Continuar, que eu ligo a TV.", null]);
  await dono("PUT", "mistura", { em: as(9) });
  assert.deepEqual((await naDe11(9, DESLIGADA, { sessao: 9 }))[1], { ...paraAbrir(0, RICK, 1), acordar: true });
  // A que não acorda espera ser ligada.
  await ajudante("abriu", { link: endereco(RICK, 1), disse: "continua desligada" });
  assert.deepEqual(await naDe11(9.2, DESLIGADA, { sessao: 9 }), ["TV da sala está desligada. Ligue, e eu começo por Rick and Morty T1 E1 na HBO Max.", null]);

  // Ela desligou a TV entre um episódio e outro, e a resposta que abriria o seguinte se perdeu no caminho.
  await comecar(FILA, { em: 100 });
  await naDe11(100, NO_INICIO, { sessao: 100 });
  assert.deepEqual(await naDe11(100.2, DESLIGADA, { sessao: 100 }), ["Abrindo na HBO Max.", null], "só diz que está ligando a TV que ele acordou");
  let minuto = 101;
  for (let abriu = null; !abriu; minuto += 0.5) [, abriu] = await naDe11(minuto, minuto < 122 ? NA_HBO : NO_INICIO, { sessao: 100 });
  relogio(minuto);
  const olhadas = [{ em: as(minuto - 0.5), ...SALA, ...NO_INICIO }, { em: as(minuto), ...SALA, ...DESLIGADA }];
  const { fixo, abrirNaTv } = (await ajudante("olhou", { versao: 11, sessao: as(100), olhadas })).dados;
  assert.deepEqual([fixo.texto, abrirNaTv], ["TV da sala está desligada. Ligue, e eu abro BoJack Horseman T1 E1 na Netflix.", null]);
});

test("Pular abre o seguinte na hora, pelo aviso ou pelo app, e o pulado não é marcado nem volta; Parar acaba com tudo", async () => {
  await comecar();
  const { fixo } = await olhar(0, NO_INICIO, { sessao: 0 });
  await olhar(1, TOCA_NA_HBO, { sessao: 0 });
  await tocar(5, acaoDe(fixo, "Pular"));
  assert.equal((await olhar(5.01, TOCA_NA_HBO, { sessao: 0 })).abrirNaTv.link, endereco(BOJACK, 1));
  await olhar(6, TOCA_NA_NETFLIX, { sessao: 0 });
  relogio(9);
  assert.deepEqual(await dono("PUT", "mistura", { em: as(9) }), { ok: true });
  assert.equal((await dono("GET", "ajudante")).naTv.texto, "Abrindo na Netflix.");
  assert.equal((await olhar(9.05, TOCA_NA_NETFLIX, { sessao: 9 })).abrirNaTv.link, endereco(BOJACK, 2));
  assert.deepEqual([await vistosDe(RICK), await vistosDe(BOJACK)], [0, 0]);

  // No fim do episódio, quem pula os créditos já o tinha visto.
  for (let minuto = 10; minuto <= 34; minuto++) await olhar(minuto, TOCA_NA_NETFLIX, { sessao: 9 });
  await tocar(34.5, "parar");
  const { avisos, abrirNaTv } = await olhar(34.51, TOCA_NA_NETFLIX, { sessao: 9 });
  assert.deepEqual([avisos.map((a) => a.titulo), abrirNaTv.link], [["BoJack Horseman T1 E2 visto"], endereco(RICK, 2)]);

  await tocar(36, acaoDe(fixo, "Parar"));
  assert.deepEqual([(await olhar(36.1, TOCA_NA_HBO, { sessao: 9 })).fixo, (await dono("GET", "ajudante")).naTv], [null, null]);
});

test("Pular o último acaba com a mistura", async () => {
  await comecar([item(RICK, 1)]);
  await olhar(0, NO_INICIO, { sessao: 0 });
  await olhar(1, NA_HBO, { sessao: 0 });
  await tocar(3, "parar");
  const { fixo, avisos } = await olhar(3.01, NA_HBO, { sessao: 0 });
  assert.deepEqual([fixo, avisos.map((a) => a.titulo)], [null, ["O sorteio automático de Desenho acabou"]]);
  for (const tv of [NA_HBO, tocando(NA_HBO, "Rick and Morty", 4, 22)]) assert.equal((await olhar(4, tv)).fixo, null, "a TV segue no que ela pulou, e ninguém pergunta se é ela");
  assert.equal((await dono("PUT", "mistura", { em: as(5) })).erro, "pedido", "não há o que pular");
});

test("Parar, ou Pular o último, com a TV ainda abrindo o episódio: quando ele aparece nela, ninguém pergunta se é ela", async () => {
  for (const [em, episodio, acao] of [[0, 1, "chega"], [100, 2, "parar"]]) {
    await comecar([item(RICK, episodio)], { em });
    assert.equal((await olhar(em, NO_INICIO, { sessao: em })).abrirNaTv.link, endereco(RICK, episodio));
    await tocar(em + 0.1, acao);
    for (const minuto of [0.2, 5, 20]) assert.equal((await olhar(em + minuto, tocando(NA_HBO, "Rick and Morty", minuto, 22))).fixo, null, acao);
  }
  // Quem já tinha saído do episódio quando parou pode voltar a ele, e a conta segue.
  await comecar([item(RICK, 3)], { em: 200 });
  await olhar(200, NO_INICIO, { sessao: 200 });
  await olhar(201, tocando(NA_HBO, "Rick and Morty", 1, 22), { sessao: 200 });
  await olhar(204, NO_YOUTUBE, { sessao: 200 });
  await tocar(205, "chega");
  assert.equal((await olhar(206, tocando(NA_HBO, "Rick and Morty", 2, 22))).fixo.titulo, "Rick and Morty T1 E3 na TV");
});

/* Decisão do Rafael: README.md, a chave do Sorteio automático na TV. */
for (const [como, conta, pausa] of [["que conta tudo", "tudo"], ["que só diz o aplicativo", "aplicativo"], ["em pausa", "tudo", true]]) {
  test(`desligado no meio, na TV ${como}: o episódio que está nela segue contando até o fim, e nenhum outro abre`, async () => {
    const tv = tvQueToca({ conta });
    await comecar();
    const passar = async (de, ate, mostra = tv.mostra) => {
      let veio;
      for (let minuto = de; minuto <= ate; minuto++) {
        veio = await olhar(minuto, mostra(minuto), { sessao: 0 });
        if (veio.abrirNaTv) tv.abrir(veio.abrirNaTv.link, minuto);
      }
      return veio;
    };
    await passar(0, 10);
    const parada = { ...tv.mostra(10), tocando: false };
    if (pausa) await passar(11, 12, () => parada);
    assert.deepEqual(await dono("PUT", "mistura", { soEste: true }), { ok: true });
    const { naTv } = await dono("GET", "ajudante");
    assert.deepEqual([naTv.titulo, naTv.episodio, naTv.mistura], ["Rick and Morty", "T1 E1", null]);
    assert.equal(await vistosDe(RICK), 0);
    const { fixo } = await passar(13, 14, pausa ? () => parada : undefined);
    assert.deepEqual([fixo.titulo, fixo.botoes], ["Rick and Morty T1 E1 na TV", [["Parar", "parar"]]], "e daqui ela o encerra como a qualquer outro");
    await passar(15, 60);
    assert.deepEqual([await vistosDe(RICK), await vistosDe(BOJACK), tv.abertos.length], [1, 0, 1]);
  });
}

test("desligado antes de a TV chegar ao episódio: o que ela já recebeu conta, e o que esperava por ela, ou pela pessoa, não abre mais", async () => {
  const desligar = () => dono("PUT", "mistura", { soEste: true });
  const naTela = async () => (await dono("GET", "ajudante")).naTv?.episodio ?? null;
  // Ela recebeu o endereço e ainda não o mostrou.
  await comecar();
  assert.ok((await olhar(0, NO_INICIO, { sessao: 0 })).abrirNaTv);
  await desligar();
  assert.equal((await olhar(1, tocando(NA_HBO, "Rick and Morty", 1, 22))).fixo.titulo, "Rick and Morty T1 E1 na TV");
  // Nenhuma TV respondeu.
  await comecar(FILA, { em: 100 });
  await olhar(100, DESLIGADA, { sessao: 100 });
  await desligar();
  assert.deepEqual([await naTela(), (await olhar(101, NO_INICIO, { sessao: 100 })).abrirNaTv], [null, null]);
  // O episódio acabou com ela em outra coisa, e o seguinte espera o Continuar.
  await comecar(FILA, { em: 200 });
  await olhar(200, NO_INICIO, { sessao: 200 });
  for (let minuto = 201; minuto <= 225; minuto++) await olhar(minuto, minuto < 222 ? NA_HBO : NO_YOUTUBE, { sessao: 200 });
  assert.equal((await dono("GET", "ajudante")).naTv.mistura.seguir, "Continuar");
  await desligar();
  assert.deepEqual([await naTela(), (await olhar(226, NO_INICIO, { sessao: 200 })).abrirNaTv], [null, null]);
  // Posto na TV por ela mesma, ele conta como qualquer outro.
  assert.equal((await olhar(227, tocando(NA_NETFLIX, "BoJack Horseman", 1, 26))).fixo.titulo, "BoJack Horseman T1 E1 na TV");

  assert.equal((await desligar()).erro, "pedido", "não há o que desligar");
  await foiVer(DUNA, { em: 300 });
  assert.equal((await desligar()).erro, "pedido", "o título que ela pôs por conta própria não é deste sorteio");
  assert.equal((await dono("GET", "ajudante")).naTv.titulo, "Duna");
});

test("o relógio do servidor adiantado não deixa o Pular do aviso sem as olhadas do celular", async () => {
  await comecar();
  await olhar(0, NO_INICIO, { sessao: 0 });
  await olhar(1, NA_HBO, { sessao: 0 });
  await tocar(15, "parar");
  const noCelular = async (minuto, tv) => (await ajudante("olhou", { versao: 4, sessao: as(0), olhadas: [{ em: as(minuto), ...SALA, ...tv }] })).dados;
  assert.equal((await noCelular(5, NA_HBO)).abrirNaTv.link, endereco(BOJACK, 1));
  assert.equal((await noCelular(6, TOCA_NA_NETFLIX)).fixo.texto, "Começou agora. Depois: BoJack Horseman T1 E2.");
});

for (const [onde, foraDela] of [["noutro aplicativo", NO_YOUTUBE], ["na tela inicial", NO_INICIO]]) test(`quem sai do episódio no meio não perde a TV, ${onde}: o Continuar volta a ele de onde parou, e sem ele a mistura acaba`, async () => {
  await comecar();
  await olhar(0, NO_INICIO, { sessao: 0 });
  for (let minuto = 1; minuto <= 9; minuto++) await olhar(minuto, NA_HBO, { sessao: 0 });
  const foi = await olhar(10, foraDela, { sessao: 0 });
  assert.deepEqual([foi.fixo.texto, foi.fixo.botoes[0], foi.abrirNaTv], ["Parei em 9 min, porque a TV saiu do episódio. Toque em Continuar para voltar a ele.", ["Continuar", "parar"], null]);
  for (let minuto = 11; minuto <= 30; minuto++) assert.equal((await olhar(minuto, foraDela, { sessao: 0 })).abrirNaTv, null);
  await tocar(31, "parar");
  assert.equal((await olhar(31.01, foraDela, { sessao: 0 })).abrirNaTv.link, endereco(RICK, 1));
  assert.equal((await olhar(32, TOCA_NA_HBO, { sessao: 0 })).fixo.texto, "9 min de 22 min. Depois: BoJack Horseman T1 E1.");

  const { avisos, minuto } = await deixarPassar({ mostra: () => foraDela }, 33, 200);
  assert.deepEqual(avisos.map(([titulo]) => titulo), ["O sorteio automático de Desenho parou"]);
  assert.ok(minuto > 72 && minuto < 75, "a mesma vez dura 40 minutos");
});

for (const [onde, foraDela] of [["noutro aplicativo", NO_YOUTUBE], ["na tela inicial", NO_INICIO]]) test(`quem sai quando só faltava o fim já tinha visto, ${onde}, e o seguinte espera o Continuar`, async () => {
  await comecar();
  await olhar(0, NO_INICIO, { sessao: 0 });
  for (let minuto = 1; minuto <= 19; minuto++) await olhar(minuto, NA_HBO, { sessao: 0 });
  await olhar(20, foraDela, { sessao: 0 });
  await olhar(21, foraDela, { sessao: 0 });
  const { avisos, fixo, abrirNaTv } = await olhar(22, foraDela, { sessao: 0 });
  assert.deepEqual(avisos.map((a) => a.titulo), ["Rick and Morty T1 E1 visto"]);
  assert.deepEqual([fixo.titulo, fixo.texto, fixo.botoes[0], abrirNaTv], ["O sorteio automático parou", "A TV não estava mais no episódio quando ele acabou. Toque em Continuar, e abro BoJack Horseman T1 E1 na Netflix.", ["Continuar", "parar"], null]);
  await tocar(25, "parar");
  assert.equal((await olhar(25.01, foraDela, { sessao: 0 })).abrirNaTv.link, endereco(BOJACK, 1));
});

test("o fim do vídeo que ela pôs noutro aplicativo não é o do episódio", async () => {
  await comecar();
  await olhar(0, NO_INICIO, { sessao: 0 });
  for (let minuto = 1; minuto <= 9; minuto++) await olhar(minuto, NA_HBO, { sessao: 0 });
  const { fixo } = await olhar(10, tocando(NO_YOUTUBE, "Um vídeo", 22, 22), { sessao: 0 });
  assert.deepEqual([fixo.titulo, fixo.botoes[0]], ["Rick and Morty T1 E1 na TV", ["Continuar", "parar"]]);
});

test("na espera do Continuar, o que ela põe na TV encerra a mistura, e o streaming que não diz o quê fica guardado para ela dizer", async () => {
  await comecar();
  await olhar(0, NO_INICIO, { sessao: 0 });
  for (let minuto = 1; minuto <= 19; minuto++) await olhar(minuto, NA_HBO, { sessao: 0 });
  for (let minuto = 20; minuto <= 50; minuto++) await olhar(minuto, minuto < 23 ? NO_YOUTUBE : NA_NETFLIX, { sessao: 0 });
  assert.equal((await olhar(51, tocando(NA_HBO, "Duna", 1, 155), { sessao: 0 })).fixo.titulo, "Duna na TV");
  relogio(75);
  assert.deepEqual((await dono("GET", "ajudante")).ficou.map(({ texto }) => texto), ["A TV ficou na Netflix das 20h23 às 20h50."]);
});

test("a TV que para nos últimos segundos ou volta à tela inicial nos créditos chegou ao fim, também quando ainda fala do episódio em pausa", async () => {
  const emPausa = (minuto) => ({ ...tocando(NA_HBO, "Rick and Morty", minuto, 22), tocando: false });
  for (const [em, episodio, noFim] of [[0, 1, emPausa(21.95)], [100, 2, { ...emPausa(20.5), ...NO_INICIO }]]) {
    await comecar([item(RICK, episodio), item(BOJACK, episodio)], { em });
    await olhar(em, NO_INICIO, { sessao: em });
    await olhar(em + 1, tocando(NA_HBO, "Rick and Morty", 20, 22), { sessao: em });
    assert.equal((await olhar(em + 2, noFim, { sessao: em })).abrirNaTv?.link, endereco(BOJACK, episodio));
  }
});

test("nos créditos, a pausa e a TV desligada não passam ao seguinte", async () => {
  await comecar();
  await olhar(0, NO_INICIO, { sessao: 0 });
  await olhar(1, tocando(NA_HBO, "Rick and Morty", 20.8, 22), { sessao: 0 });
  const pausa = await olhar(1.2, { ...tocando(NA_HBO, "Rick and Morty", 21, 22), tocando: false }, { sessao: 0 });
  assert.deepEqual([pausa.abrirNaTv, pausa.fixo.texto], [null, "Em pausa, em 21 min. Depois: BoJack Horseman T1 E1."]);
  await olhar(5, tocando(NA_HBO, "Rick and Morty", 21.1, 22), { sessao: 0 });
  assert.equal((await olhar(5.2, { ...NA_HBO, ...DESLIGADA }, { sessao: 0 })).abrirNaTv, null);
  const { avisos, fixo } = await olhar(7.5, { ...NA_HBO, ...DESLIGADA }, { sessao: 0 });
  assert.deepEqual([titulosDe(avisos), fixo.titulo], [["Rick and Morty T1 E1 visto"], "O sorteio automático parou"]);
});

test("outro título da lista posto no meio encerra a mistura; o que o streaming emenda nos créditos, não", async () => {
  await comecar();
  await olhar(0, NO_INICIO, { sessao: 0 });
  await olhar(1, tocando(NA_HBO, "Rick and Morty", 1, 22), { sessao: 0 });
  const { fixo } = await olhar(5, tocando(NA_HBO, "Duna", 1, 155), { sessao: 0 });
  assert.equal(fixo.titulo, "Duna na TV", "ela trocou, e continua sendo ela");
  assert.equal((await dono("GET", "ajudante")).naTv.mistura, null);

  await comecar(FILA, { em: 10 });
  await olhar(10, NO_INICIO, { sessao: 10 });
  await olhar(11, tocando(NA_HBO, "Rick and Morty", 21, 22), { sessao: 10 });
  assert.equal((await olhar(11.2, tocando(NA_HBO, "Duna", 0, 155), { sessao: 10 })).abrirNaTv.link, endereco(BOJACK, 1));
});

test("depois de 4 horas sem ela tocar em nada, pergunta antes de abrir o seguinte", async () => {
  await comecar([...Array.from({ length: 11 }, (_, i) => item(RICK, i + 1)), item(BOJACK, 1), item(BOJACK, 2)]);
  const tv = tvQueToca();
  const { avisos } = await deixarPassar(tv, 0, 245);
  assert.ok(avisos.some(([titulo, minuto]) => titulo === "Ainda está vendo?" && minuto > 240), JSON.stringify(avisos));
  const abertos = tv.abertos.length;
  assert.equal(abertos, 11, "nada mais toca para quem pode ter dormido");
  const { fixo } = await olhar(246, NO_INICIO, { sessao: 0 });
  assert.equal(fixo.titulo, "Ainda está vendo?");
  await tocar(247, `segue-${abertos - 1}`);
  assert.equal((await olhar(247.1, NO_INICIO, { sessao: 0 })).abrirNaTv, null, "a resposta a outra pergunta não vale");
  await tocar(248, `segue-${abertos}`);
  assert.equal((await olhar(248.1, NO_INICIO, { sessao: 0 })).abrirNaTv.link, endereco(BOJACK, 1));
  assert.equal((await olhar(249, TOCA_NA_NETFLIX, { sessao: 0 })).fixo.texto, "Começou agora. Depois: BoJack Horseman T1 E2.");
});

test("sem resposta à pergunta, a mistura acaba calada, e o que o streaming emendou enquanto isso não conta", async () => {
  await comecar([...Array.from({ length: 11 }, (_, i) => item(RICK, i + 1)), item(RICK, 1, { temporada: 2 })]);
  const { avisos, minuto } = await deixarPassar(tvQueToca({ noFim: "emenda" }), 0, 400);
  assert.equal(avisos.at(-1)[0], "Ainda está vendo?");
  assert.ok(minuto > 280 && minuto < 285);
  assert.equal(await vistosDe(RICK), 11);
});

test("o fim do episódio de antes, ainda na TV, não vale para o que ela acabou de receber", async () => {
  await comecar([item(RICK, 1), item(RICK, 2), item(RICK, 3)]);
  await olhar(0, NO_INICIO, { sessao: 0 });
  await olhar(1, tocando(NA_HBO, "Rick and Morty", 21, 22), { sessao: 0 });
  const noFim = { ...tocando(NA_HBO, "Rick and Morty", 22, 22), tocando: false };
  assert.equal((await olhar(2, noFim, { sessao: 0 })).abrirNaTv.link, endereco(RICK, 2));
  for (let minuto = 3; minuto <= 12; minuto++) assert.equal((await olhar(minuto, noFim, { sessao: 0 })).abrirNaTv, null, "a TV que não abriu não gasta a fila");
  assert.equal(await vistosDe(RICK), 1);
  assert.equal((await olhar(13, noFim, { sessao: 0 })).fixo.texto, "A TV não abriu sozinha. Abra o episódio na HBO Max pelo controle ou toque em Pular.");
  assert.equal((await olhar(14, tocando(NA_HBO, "Rick and Morty", 0.5, 22), { sessao: 0 })).fixo.texto, "Começou agora. Depois: Rick and Morty T1 E3.");

  // Também na tela inicial, a Google TV ainda conta o que tocou por último.
  await comecar([item(RICK, 2), item(RICK, 3)], { em: 60 });
  const tocouAntes = { ...noFim, ...NO_INICIO, nome: "HBO Max" };
  assert.equal((await olhar(60, tocouAntes, { sessao: 60 })).abrirNaTv.link, endereco(RICK, 2));
  assert.equal((await olhar(61, tocouAntes, { sessao: 60 })).abrirNaTv, null);
  assert.equal(await vistosDe(RICK), 1);
});

test("a TV que diz o nome, mas não o ponto, ainda pode estar no de antes por dois minutos; se a linha de baixo mudou, já é o seguinte", async () => {
  await comecar([item(RICK, 1), item(RICK, 2), item(RICK, 3)]);
  const diz = (mais) => ({ ...NA_HBO, tocando: true, titulo: "Rick and Morty", mais });
  const passar = async (de, tv) => {
    for (let minuto = de; ; minuto++) if ((await olhar(minuto, tv, { sessao: 0 })).abrirNaTv) return minuto;
  };
  await olhar(0, NO_INICIO, { sessao: 0 });
  const primeiro = await passar(1, diz("Um"));
  assert.equal((await olhar(primeiro + 1.9, diz("Um"), { sessao: 0 })).fixo.texto, "Abrindo na HBO Max.");
  assert.equal((await olhar(primeiro + 2, diz("Um"), { sessao: 0 })).fixo.texto, "Começou agora. Depois: Rick and Morty T1 E3.");
  const segundo = await passar(primeiro + 3, diz("Um"));
  assert.equal((await olhar(segundo + 0.2, diz("Outro"), { sessao: 0 })).fixo.texto, "Começou agora. É o último da fila.");
});

test("a TV que não larga o que passava tem o mesmo tempo para abrir o episódio", async () => {
  await comecar();
  const duna = (minuto) => tocando(NA_HBO, "Duna", 10 + minuto, 155);
  assert.equal((await olhar(0, duna(0), { sessao: 0 })).abrirNaTv.link, endereco(RICK, 1));
  for (let minuto = 1; minuto <= 20; minuto++) assert.equal((await olhar(minuto, duna(minuto), { sessao: 0 })).fixo.titulo, "Rick and Morty T1 E1 na TV");
  assert.deepEqual(titulosDe((await olhar(21, duna(21), { sessao: 0 })).avisos), ["O sorteio automático de Desenho não começou"]);
  assert.equal((await olhar(22, duna(22), { sessao: 0 })).fixo.titulo, "Duna na TV");
});

test("os desenhos curtos também passam um atrás do outro sem demora", async () => {
  const fila = [item(PINGU, 1), item(BOJACK, 1), item(PINGU, 2), item(PINGU, 3)];
  await comecar(fila);
  const tv = tvQueToca();
  await deixarPassar(tv, 0, 60);
  assert.equal(tv.abertos.length, 4);
  for (const folga of folgasDe(tv, fila)) assert.ok(folga <= 0.2, `abriu ${folga.toFixed(2)} min depois do fim`);
});

test("quando o celular dorme, só conta o episódio que ele mandou abrir, e não os que cabiam no tempo", async () => {
  /** O que fica marcado quando o celular dorme quinze minutos no meio de um desenho de cinco. */
  const dormindo = async (em, episodio, tv, antes = () => {}) => {
    await comecar([item(PINGU, episodio), item(RICK, 1)], { em });
    await olhar(em, NO_INICIO, { sessao: em });
    await olhar(em + 1, tv, { sessao: em });
    await antes();
    return titulosDe((await olhar(em + 16, TOCA_NA_HBO, { sessao: em })).avisos);
  };
  assert.deepEqual(await dormindo(0, 1, TOCA_NA_HBO), ["Pingu T1 E1 visto"]);
  const partes = [11, 12, 13].map((episodio) => ({ temporada: 1, episodio, ms: 5 * UM_MINUTO }));
  assert.deepEqual(await dormindo(100, 2, TOCA_NA_HBO, () => dono("PUT", "vendo", { trocar: true, t: PINGU, servicos: [HBO], partes })), ["Pingu T1 E11 visto"]);
  assert.deepEqual(await dormindo(200, 3, { ...TOCA_NA_HBO, titulo: "Pingu", temporada: 1, episodio: 7 }), ["Pingu T1 E7 visto"]);
});

test("o episódio que ela desmarcou no finzinho não é dado por acabado antes de abrir", async () => {
  await foiVer(RICK, { partes: [{ temporada: 1, episodio: 1, ms: 22 * UM_MINUTO }] });
  for (let minuto = 0; minuto <= 21; minuto++) await olhar(minuto, NA_HBO, { sessao: 0 });
  const avisos = [];
  for (const minuto of [22, 23, 24]) avisos.push(...(await olhar(minuto, NO_INICIO, { sessao: 0 })).avisos);
  assert.equal(avisos[0].titulo, "Rick and Morty T1 E1 visto");
  await tocar(25, acaoDe(avisos[0], "Desfazer"));
  assert.equal(await vistosDe(RICK), 0);
  await comecar(FILA, { em: 26 });
  assert.equal((await olhar(26, NO_INICIO, { sessao: 26 })).abrirNaTv.link, endereco(RICK, 1));
});

test("o Não sou eu de antes da mistura não vale mais depois dela: o que seguir na TV volta a contar", async () => {
  const { fixo } = await olhar(0, tocando(NA_HBO, "Rick and Morty", 1, 22));
  await tocar(1, acaoDe(fixo, "Não sou eu"));
  await comecar([item(RICK, 2)], { em: 2 });
  await olhar(2, NO_INICIO, { sessao: 2 });
  await olhar(3, tocando(NA_HBO, "Rick and Morty", 21, 22), { sessao: 2 });
  assert.deepEqual(titulosDe((await olhar(4, tocando(NA_HBO, "Rick and Morty", 22, 22), { sessao: 2 })).avisos), ["Rick and Morty T1 E2 visto", "O sorteio automático de Desenho acabou"]);
  assert.equal((await olhar(5, tocando(NA_HBO, "Rick and Morty", 0.5, 22))).fixo.titulo, "Rick and Morty T1 E3 na TV");
});

test("a resposta que se perde no caminho não deixa a TV sem o episódio", async () => {
  await comecar();
  const olhada = (minuto, tv) => ({ em: as(minuto), ...SALA, ...tv });
  const mandar = async (...olhadas) => (await ajudante("olhou", { versao: 4, sessao: as(0), olhadas })).dados.abrirNaTv;
  relogio(1);
  assert.equal((await mandar(olhada(0, NA_HBO))).link, endereco(RICK, 1));
  // O celular não recebeu a resposta: a olhada vai de novo, com a seguinte.
  assert.equal((await mandar(olhada(0, NA_HBO), olhada(1, NA_HBO))).link, endereco(RICK, 1));
  relogio(2);
  assert.equal(await mandar(olhada(2, NA_HBO)), null);
  assert.equal(await mandar(olhada(2, NA_HBO), olhada(2.2, NA_HBO)), null, "com o episódio já na TV, não");
});

/* Decisão do Rafael: README.md, o episódio aleatório. */
test("a mistura de episódios aleatórios marca cada um sem mudar o próximo da série", async () => {
  const fila = [item(RICK, 9, { solto: true }), item(BOJACK, 5, { solto: true }), item(RICK, 4, { temporada: 2, solto: true, nome: "Rick and Morty T2 E4" })];
  await comecar(fila);
  const { avisos } = await deixarPassar(tvQueToca(), 0, 120);
  assert.deepEqual(avisos.map(([titulo]) => titulo).slice(0, 3), ["Rick and Morty T1 E9 visto", "BoJack Horseman T1 E5 visto", "Rick and Morty T2 E4 visto"]);
  const visto = await daLista(RICK);
  assert.deepEqual([visto.vistos, visto.soltos, andamento(visto).proximo], [{ 1: "9", 2: "4" }, { 1: "9", 2: "4" }, { temporada: 1, episodio: 1 }]);
});

test("pula o que ela já viu e o que saiu da lista, e a fila acaba quando não sobra nada", async () => {
  await dono("POST", "trocar", { desde: 0, mudancas: [{ id: `titulos/${BOJACK.id}`, dados: null, mudou: 2 }, { id: `titulos/${RICK.id}`, dados: { ...RICK, vistos: { 1: "1" } }, mudou: 2 }] });
  await comecar();
  assert.equal((await olhar(0, NO_INICIO, { sessao: 0 })).abrirNaTv.link, endereco(RICK, 2));
});

test("o que passa é outro episódio: vale o que ela disse, ou o que a TV diz, e a mistura segue", async () => {
  const curta = [item(RICK, 1), item(BOJACK, 1)];
  await comecar(curta);
  await olhar(0, NO_INICIO, { sessao: 0 });
  await olhar(1, TOCA_NA_HBO, { sessao: 0 });
  relogio(5);
  await dono("PUT", "vendo", { trocar: true, t: RICK, servicos: [HBO], partes: [4, 5, 6].map((episodio) => ({ temporada: 1, episodio, ms: 22 * UM_MINUTO })) });
  assert.deepEqual([(await dono("GET", "ajudante")).naTv].map(({ episodio, mistura }) => [episodio, mistura.total]), [["T1 E4", 2]]);
  const disse = [];
  for (let minuto = 6; minuto <= 25; minuto++) {
    const { avisos, abrirNaTv } = await olhar(minuto, TOCA_NA_HBO, { sessao: 0 });
    disse.push(...avisos.map((a) => a.titulo), ...(abrirNaTv ? [abrirNaTv.link] : []));
  }
  assert.deepEqual(disse, ["Rick and Morty T1 E4 visto", endereco(BOJACK, 1)]);

  await comecar(curta.map((i) => ({ ...i, episodio: i.episodio + 1, nome: `${i.nome}0` })), { em: 100 });
  await olhar(100, NO_INICIO, { sessao: 100 });
  const { fixo } = await olhar(101, { ...tocando(NA_HBO, "Rick and Morty", 1, 22), temporada: 1, episodio: 7 }, { sessao: 100 });
  assert.equal(fixo.titulo, "Rick and Morty T1 E7 na TV", "a API dos links pode contar os episódios de outro jeito");
  const { avisos, abrirNaTv } = await olhar(122, { ...tocando(NA_HBO, "Rick and Morty", 22, 22), temporada: 1, episodio: 7 }, { sessao: 100 });
  assert.deepEqual([avisos.map((a) => a.titulo), abrirNaTv.link], [["Rick and Morty T1 E7 visto"], endereco(BOJACK, 1)]);
  assert.deepEqual((await daLista(RICK)).vistos, { 1: "4,7" });
});

test("a mistura toca na Google TV, também com outra ligada, e toma o lugar do que ela via", async () => {
  await foiVer(DUNA);
  const daLg = { tv: "TV LG", tipo: "lg", ligada: true, app: "com.wbd.stream" };
  for (let minuto = 0; minuto <= 140; minuto++) await olhar(minuto, [daLg, { ...SALA, ...DESLIGADA }], { sessao: 0 });
  await comecar(FILA, { em: 141 });
  const { avisos, abrirNaTv } = await olhar(141, [daLg, { ...SALA, ...NO_INICIO }], { sessao: 141 });
  assert.deepEqual([avisos.map((a) => a.titulo), abrirNaTv], [["Duna foi para Já vi"], paraAbrir(1, RICK, 1)], "do filme só faltavam os créditos");
  assert.equal((await olhar(142, [daLg, { ...SALA, ...NA_HBO }], { sessao: 141 })).fixo.titulo, "Rick and Morty T1 E1 na TV");
  await foiVer(DUNA, { em: 143 });
  assert.equal((await dono("GET", "ajudante")).naTv.mistura, null, "o Vou ver na TV toma o lugar dela");
});

test("com duas Google TVs, começa na que está livre e segue nela: a do outro quarto não é tomada de ninguém", async () => {
  await comecar([item(BOJACK, 1), item(RICK, 1), item(BOJACK, 2)]);
  const noQuarto = (minuto) => ({ tv: "TV do quarto", tipo: "google", ...tocando(NA_NETFLIX, "Friends", minuto, 22) });
  const naSala = async (minuto, tv) => (await olhar(minuto, [noQuarto(minuto), { ...SALA, ...tv }], { sessao: 0 })).abrirNaTv;
  assert.deepEqual(await naSala(1, NO_INICIO), paraAbrir(1, BOJACK, 1));
  await naSala(2, NA_NETFLIX);
  await tocar(3, "parar");
  assert.deepEqual(await naSala(3.1, NA_NETFLIX), paraAbrir(1, RICK, 1));
  // A do quarto ficou livre, e a mistura continua na da sala, que está tocando.
  const noFim = [{ tv: "TV do quarto", tipo: "google", ...NO_INICIO }, { ...SALA, ...tocando(NA_HBO, "Rick and Morty", 22, 22) }];
  await olhar(4, [noFim[0], { ...SALA, ...tocando(NA_HBO, "Rick and Morty", 1, 22) }], { sessao: 0 });
  assert.deepEqual((await olhar(25, noFim, { sessao: 0 })).abrirNaTv, paraAbrir(1, BOJACK, 2));
});

/* Decisão do Rafael: README.md, falar só da TV que ele achou, e dizer o que fazer. */
test("na TV que não abre sozinha, diz que ali ele não funciona e o que fazer, e segue esperando uma que abra", async () => {
  await comecar();
  const daLg = { tv: "TV LG", tipo: "lg", ...NA_HBO, nome: "HBO Max" };
  const { abrirNaTv, fixo, cartoes } = await olhar(0, [{ ...SALA, erro: "outro-wifi" }, daLg], { sessao: 0 });
  const dizeres = "Só o Fire TV e a Google TV deixam o celular passar os episódios sozinho, e aqui só achei TV LG. Nela, sorteie um e toque em Vamos assistir.";
  assert.deepEqual([abrirNaTv, fixo.titulo, fixo.texto, cartoes[1].texto], [null, "Sorteio automático", dizeres, dizeres]);
  assert.deepEqual((await olhar(5, [{ ...SALA, ...NO_INICIO }, daLg], { sessao: 0 })).abrirNaTv, paraAbrir(0, RICK, 1));
});

/** A Fire TV: o aplicativo da frente e, se ele não conta o que passa, o som dele. */
const naFire = (app, som) => [{ tv: "TV do quarto", tipo: "fire", ligada: true, app, ...(som !== undefined && { aFundo: { som: `4321\n${som && `piid:7 type:android.media.AudioTrack u/pid:10057/4321 state:${som} attr:-`}` } }) }];
const [INICIO_DA_FIRE, MUDA, COM_SOM] = [naFire("com.amazon.tv.launcher"), naFire("com.hbo.hbonow", ""), naFire("com.hbo.hbonow", "started")];

test("com o Fire TV em descanso, ninguém diz que a TV está desligada: o recado manda acordar o Fire TV, ou é ele que o acorda no toque", async () => {
  const PARADO = naFire("com.amazon.tv.launcher").map((tv) => ({ ...tv, ligada: false }));
  const naTv = async (minuto, tv, versao) => (await olhar(minuto, tv, { sessao: 0, versao })).fixo.texto;
  await comecar();
  assert.equal(await naTv(0, PARADO, 10), "TV do quarto está em espera. Aperte a casinha no controle do Fire TV, e eu começo por Rick and Morty T1 E1 na HBO Max.");
  await naTv(1, INICIO_DA_FIRE, 10);
  for (let minuto = 2; minuto <= 7; minuto++) await naTv(minuto, COM_SOM, 10);
  await naTv(8, PARADO, 10);
  const parou = "Fire TV em espera. Você parou em 6 min. Para voltar,";
  assert.equal(await naTv(8.2, PARADO, 10), `${parou} aperte a casinha no controle do Fire TV e toque em Continuar.`);
  assert.equal(await naTv(8.4, PARADO, 11), `${parou} toque em Continuar, que eu acordo o Fire TV.`);
  const calado = [{ ...PARADO[0], ligada: undefined, erro: "sem resposta" }];
  await naTv(9, calado, 11);
  assert.equal(await naTv(10, calado, 11), "Fire TV desligado. Você parou em 6 min. Para voltar, ligue o Fire TV e toque em Continuar.");
});

test("na Fire TV, só o ajudante que sabe abrir começa, e a escolha do perfil não conta como episódio", async () => {
  await comecar();
  assert.equal((await olhar(0, INICIO_DA_FIRE, { sessao: 0, versao: 9 })).abrirNaTv, null);
  assert.equal((await dono("GET", "ajudante")).ligados[0].abre, false);
  const naTv = (minuto, tv) => olhar(minuto, tv, { sessao: 0, versao: 10 });
  assert.deepEqual((await naTv(0.1, INICIO_DA_FIRE)).abrirNaTv, paraAbrir(0, RICK, 1));
  assert.equal((await dono("GET", "ajudante")).ligados[0].abre, true);
  assert.equal((await naTv(1, MUDA)).fixo.texto, "Abrindo na HBO Max.");
  assert.equal((await naTv(3, MUDA)).fixo.texto, "A TV não abriu sozinha. Abra o episódio na HBO Max pelo controle ou toque em Pular.");
  assert.equal((await naTv(4, COM_SOM)).fixo.texto, "Começou agora. Depois: BoJack Horseman T1 E1.");
  assert.equal((await naTv(5, MUDA)).fixo.texto, "1 min de 22 min. Depois: BoJack Horseman T1 E1.", "depois de começar, um silêncio só não é o menu");
  for (let minuto = 6; minuto <= 26; minuto++) assert.equal((await naTv(minuto, COM_SOM)).abrirNaTv, null, `aos ${minuto} min, o episódio ainda não acabou`);
  const { avisos, abrirNaTv } = await naTv(27.1, COM_SOM);
  assert.deepEqual([titulosDe(avisos), abrirNaTv], [["Rick and Morty T1 E1 visto"], paraAbrir(0, BOJACK, 1)]);

  // Com outra TV no mesmo celular, ele continua sabendo abrir nesta.
  await ajudante("olhou", { versao: 10, tvs: [{ tv: "TV LG", tipo: "lg" }, { tv: "TV do quarto", tipo: "fire" }], olhadas: [] });
  assert.equal((await dono("GET", "ajudante")).ligados[0].abre, true);

  // A Fire TV antiga não sabe contar do som: só se sabe o aplicativo aberto.
  await comecar(FILA, { em: 40 });
  await olhar(40, INICIO_DA_FIRE, { sessao: 40, versao: 10 });
  assert.equal((await olhar(41, [{ ...naFire("com.netflix.ninja")[0], aFundo: { som: "sh: pidof: not found" } }], { sessao: 40, versao: 10 })).fixo.texto, `Começou agora. Quando acabar, toque em Próximo, e eu abro BoJack Horseman T1 E2. ${NAO_CONTA}`);
});

test("a TV que diz que não abriu não deixa ninguém esperando, e o que ela disse fica guardado", async () => {
  const comoVai = async () => (await dono("GET", "ajudante")).naTv.texto;
  const abriu = async (disse, link = endereco(RICK, 1)) => assert.equal((await ajudante("abriu", { link, disse })).status, 200);
  await comecar();
  await olhar(0, INICIO_DA_FIRE, { sessao: 0, versao: 10 });
  await abriu("Starting: Intent { act=android.intent.action.VIEW cmp=com.hbo.hbonow/.Tela }");
  await abriu("java.net.SocketTimeoutException: Read timed out");
  await abriu("nenhum aplicativo abre o de antes", endereco(PINGU, 9));
  assert.equal(await comoVai(), "Abrindo na HBO Max.");
  await abriu("nenhum aplicativo abre este\ncom.hbo.hbonow:\n  Scheme: \"https\"");
  assert.equal(await comoVai(), "A TV não abriu sozinha. Abra o episódio na HBO Max pelo controle ou toque em Pular.");
  // Ela abre pelo controle, e a conta segue daí. O erro do Android, no seguinte, também conta na hora.
  assert.equal((await olhar(0.5, COM_SOM, { sessao: 0, versao: 10 })).fixo.texto, "Começou agora. Depois: BoJack Horseman T1 E1.");
  await tocar(1, "parar");
  assert.deepEqual((await olhar(1.1, COM_SOM, { sessao: 0, versao: 10 })).abrirNaTv, paraAbrir(0, BOJACK, 1));
  assert.equal(await comoVai(), "Abrindo na Netflix.");
  await abriu("Starting: Intent { cmp=com.netflix.ninja/.Tela }\nError type 3\nError: Activity class {com.netflix.ninja/.Tela} does not exist.", endereco(BOJACK, 1));
  assert.equal(await comoVai(), "A TV não abriu sozinha. Abra o episódio na Netflix pelo controle ou toque em Pular.");
  const { results } = await ambiente.BANCO.prepare("SELECT app, dados FROM leituras").all();
  assert.deepEqual(results.map(({ app, dados }) => [app, JSON.parse(dados).link]), [["abrir em exemplo.invalid", endereco(BOJACK, 1)]], "do mesmo endereço, fica só o último");
  for (const torto of [{}, { link: 5, disse: null }]) assert.equal((await ajudante("abriu", torto)).status, 200);
});

test("sem o endereço que já abre tocando, vai o da página; o pedido torto é recusado", async () => {
  await comecar([item(RICK, 1, { video: undefined })]);
  assert.equal((await olhar(0, NO_INICIO, { sessao: 0 })).abrirNaTv.link, `${endereco(RICK, 1)}/pagina`);
  const certo = FILA[0];
  for (const fila of [[], [{ ...certo, link: "javascript:alert(1)" }], [{ ...certo, link: "http://exemplo.invalid/x" }], [{ ...certo, ms: 10 }], [{ ...certo, episodio: "1" }], [{ ...certo, servico: null }], [{ ...certo, id: "../x" }], [certo, null], "x"])
    assert.equal((await comecar(fila)).erro, "pedido", JSON.stringify(fila));
  assert.equal((await dono("PUT", "mistura", { em: "agora", fila: FILA })).erro, "pedido");
});
