/** O aplicativo da Fire TV que não conta o que toca: o que se tira do som, do que está escrito na tela dele e das leituras guardadas. */

import assert from "node:assert/strict";
import { test } from "node:test";
import { DARK, DESLIGADA, DUNA, QUARTO, UM_MINUTO, acaoDe, acompanhar, ambiente, as, daLista, dono, foiVer, olhar as olharNaSala, porNaLista, tocar } from "./sala_da_tv.mjs";

const CLARO = { s: "claro", nome: "Claro tv+" };
const ESFERAS = { ...DARK, id: "serie-12609", tmdb: 12609, titulo: "Esferas", original: "Orbs", duracao: 24, porTemporada: [[1, 30]], onde: { assinatura: [CLARO] } };
const NO_CLARO = { ...QUARTO, ligada: true, app: "br.com.claro.now.smarttvclient" };
const FORA = { ...QUARTO, ligada: true, app: "com.amazon.tv.launcher" };

const umSom = (dono, estado, tipo = "AudioTrack") => `  AudioPlaybackConfiguration piid:127 type:android.media.${tipo} u/pid:${dono} state:${estado} attr:…`;
/** O que a TV diz do som: o de outro aplicativo, que ficou tocando atrás, o clique dos menus do que está na frente e, com o `estado`, o do vídeo dele. */
const som = (estado) => ["4242 4250", umSom("10088/999", "started"), umSom("10057/4242", "started", "SoundPool"), ...(estado ? [umSom("10057/4250", estado)] : [])].join("\n");
const escrito = (...ditos) => ditos.map((dito, i) => `60,${40 * i},600,${40 * i + 40}\ttexto_${i}\t${dito}`).join("\n");
/** O Claro tv+ com o som neste estado e, na tela, estes dizeres. */
const lendo = (estado, ...ditos) => ({ ...NO_CLARO, aFundo: { som: som(estado), partes: "tela video", tela: escrito(...ditos) } });
const olhar = (minuto, tv, opcoes) => olharNaSala(minuto, [tv], { versao: 6, ...opcoes });
const seguir = (de, ate, tv, opcoes) => acompanhar(de, ate, typeof tv === "function" ? (m) => [tv(m)] : [tv], { versao: 6, ...opcoes });
const daSerie = (...numeros) => numeros.map((episodio) => ({ temporada: 1, episodio, ms: 24 * UM_MINUTO }));

test("o ajudante que sabe ler recebe o que ler nos aplicativos de streaming; a tela, só de cinco em cinco minutos", async () => {
  await porNaLista(ESFERAS);
  const parado = await olhar(1, { ...NO_CLARO, app: "br.com.netmovies.tv" });
  assert.equal(parado.dormir, 15 * 60);
  assert.deepEqual(["br.com.claro.now.smarttvclient", "com.hbo.hbonow", "br.com.netmovies.tv"].map((app) => parado.aFundo[app]), Array(3).fill(["som", "partes", "tela"]));
  assert.deepEqual(["com.google.android.youtube.tv", "com.amazon.firetv.youtube", "com.amazon.tv.launcher", ""].map((app) => parado.aFundo[app]), Array(4).fill(undefined));
  await foiVer(ESFERAS, { em: 10, partes: daSerie(1, 2) });
  const daTela = [];
  for (let segundo = 600; segundo < 1200;) {
    const { aFundo, espera } = await olhar(segundo / 60, lendo("started"), { sessao: 10 });
    segundo += espera;
    if (aFundo[NO_CLARO.app].length > 1) daTela.push(segundo / 60);
  }
  assert.deepEqual(daTela, [15, 20]);
  assert.equal((await olhar(21, lendo("paused"), { sessao: 10 })).aFundo[NO_CLARO.app].length, 3, "em pausa, os controles costumam ficar na tela");
  assert.equal((await olhar(22, NO_CLARO, { sessao: 10, versao: 5 })).aFundo, undefined, "a versão que não sabe ler não recebe nada");
});

test("o som diz se o aplicativo toca ou está em pausa, também no Android 9, que o escreve de outro jeito", async () => {
  await porNaLista(ESFERAS);
  const umDoNove = (dono, estado, tipo = "AudioTrack", uso = "USAGE_MEDIA") => `  ID:55 -- type:android.media.${tipo} -- u/pid:${dono} -- state:${estado} -- attr:AudioAttributes: usage=${uso} content=CONTENT_TYPE_MOVIE flags=0x0`;
  const doNove = (estado) => [
    "4104", umDoNove("1000/1927", "idle", "SoundPool", "USAGE_ASSISTANCE_SONIFICATION"), umDoNove("10051/4104", "started", "SoundPool", "USAGE_ASSISTANCE_SONIFICATION"),
    ...(estado ? [umDoNove("10051/4104", estado)] : []), "12-26 22:56:10:223 setForceUse(FOR_VIBRATE_RINGING, FORCE_NONE) due to muteRingerModeStreams() from u/pid:1000/1927",
  ].join("\n");
  for (const escrever of [som, doNove]) {
    const dica = async (estado) => (await olhar(0, { ...NO_CLARO, aFundo: { som: escrever(estado) } })).cartoes[0].texto;
    assert.match(await dica("started"), /^Se for um filme ou série da sua lista/);
    assert.match(await dica("paused"), /^Em pausa\./);
    assert.equal(await dica(""), "", "só com o clique dos menus, não sabe");
  }
});

test("com os controles do vídeo à vista, o nome, o episódio e o ponto escritos na tela valem; sem eles, conta o tempo do som", async () => {
  await porNaLista(ESFERAS);
  const noMenu = await olhar(0, lendo("", "Início", "Esferas", "20:00"));
  assert.deepEqual([noMenu.fixo, noMenu.dormir, noMenu.tvs], [null, 5 * 60, ["🟢 Fire TV ativo agora, no Claro tv+."]], "um cartaz e o relógio da TV não são o que toca");
  const achou = await olhar(5, lendo("started", "Esferas", "T1:E3 • O Começo", "12:00", "24:00"));
  assert.deepEqual([achou.fixo.titulo, achou.cartoes[0].vendo, achou.cartoes[0].foi, achou.espera], ["Esferas T1 E3 na TV", "Esferas T1 E3", 50, 20]);
  // Os controles somem, e o episódio acaba doze minutos depois do que estava escrito. O tempo em pausa não conta.
  const { avisos, fixo, cartoes } = await seguir(6, 26, (m) => lendo(m > 10 && m <= 15 ? "paused" : "started"));
  assert.deepEqual([avisos, fixo.titulo, fixo.texto], [[[22, "Esferas T1 E3 visto"]], "Esferas T1 E4 na TV", "4 min de 24 min. Marco sozinho quando acabar. Se for outro episódio, toque aqui."]);
  assert.deepEqual([cartoes[0].vendo, cartoes[0].texto], ["Esferas T1 E4", "4 min de 24 min. Marco sozinho quando acabar."], "o que ele já acompanha não precisa de outra pausa");
  // O que ela põe em seguida no mesmo aplicativo também se lê, e o ponto escrito acerta a conta.
  const outro = await olhar(30, lendo("started", "Esferas", "T1:E9", "-22:00", "2:00"));
  assert.deepEqual([outro.fixo.titulo, outro.fixo.texto.split(".")[0]], ["Esferas T1 E9 na TV", "2 min de 24 min"]);
});

test("o ponto escrito só vale na hora em que foi lido: dali em diante, os episódios emendados são contados pelo tempo", async () => {
  await porNaLista(ESFERAS);
  await olhar(0, lendo("started", "Esferas", "T1 E1", "12:00", "24:00"));
  // Doze minutos do primeiro e, do segundo, sem os créditos que o streaming pula, menos de vinte e três.
  assert.deepEqual((await seguir(1, 35, lendo("started"))).avisos, [[12, "Esferas T1 E1 visto"], [35, "Esferas T1 E2 visto"]]);
});

test("o nome lido com o vídeo em pausa vale para quando ele voltar a tocar, a não ser que ela diga outra coisa", async () => {
  await porNaLista(ESFERAS, { ...DUNA, onde: { assinatura: [CLARO] } });
  const emPausa = await olhar(0, lendo("paused", "Orbs", "Temporada 1", "Episódio 5", "06:00 / 24:00"));
  assert.deepEqual([emPausa.fixo, emPausa.dormir, emPausa.tvs], [null, 60, ["🟢 Fire TV ativo agora, no Claro tv+.\nVendo: Esferas T1 E5\nEm pausa. 6 min de 24 min."]]);
  assert.equal((await olhar(4, lendo(""))).fixo, null, "sem som nenhum, o vídeo ainda não voltou");
  const voltou = await olhar(5, lendo("started"));
  assert.deepEqual([voltou.fixo.titulo, voltou.espera], ["Esferas T1 E5 na TV", 20]);
  const { avisos, fixo } = await seguir(6, 23, lendo("started"));
  assert.deepEqual(avisos, [[23, "Esferas T1 E5 visto"]], "faltavam dezoito minutos");
  await tocar(24, acaoDe(fixo, "Não sou eu"));
  assert.deepEqual([(await olhar(24, lendo("started"))).fixo, (await daLista(ESFERAS)).vistos ?? null], [null, null]);

  // O toque dela, depois do que estava escrito, vale mais.
  await olhar(100, lendo("paused", "Esferas", "T1 E7", "06:00", "24:00"));
  await foiVer({ ...DUNA, onde: { assinatura: [CLARO] } }, { em: 101 });
  assert.equal((await seguir(101, 130, lendo("started"), { sessao: 101 })).fixo.titulo, "Duna na TV");
  // E o que estava escrito faz tempo já não é o que toca.
  await seguir(131, 140, { ...FORA }, { sessao: 101 });
  await dono("PUT", "vendo", { em: as(140), t: null });
  await olhar(150, lendo("paused", "Esferas", "T1 E7", "06:00", "24:00"));
  assert.equal((await olhar(171, lendo("started"))).fixo, null);
});

test("o que já foi visto, com o nome na tela, não vira pergunta", async () => {
  await porNaLista({ ...DUNA, onde: { assinatura: [CLARO] }, estado: "visto" });
  const { cartoes } = await seguir(0, 40, (m) => lendo("started", "Duna", `0:${String(m).padStart(2, "0")}:00`, "2:35:00"));
  assert.equal(cartoes[0].texto, "40 min de 2h35. Você já viu este, então não marco nada.");
  // Os controles do vídeo somem da tela, e o nome lido continua valendo.
  assert.equal((await olhar(41, lendo("started"))).cartoes[0].texto, "Você já viu este, então não marco nada.");
  await olhar(42, DESLIGADA);
  await olhar(70, DESLIGADA);
  assert.deepEqual((await dono("GET", "ajudante")).ficou, []);
});

test("dois títulos da lista na mesma tela, ou nenhum, não dizem o que toca", async () => {
  await porNaLista(ESFERAS, DUNA, { ...DUNA, id: "filme-1", tmdb: 1, titulo: "$", original: "$", duracao: 24 });
  for (const ditos of [["Esferas", "Duna", "12:00", "24:00"], ["•", "12:00", "24:00"], ["Farol", "T1 E2", "12:00", "24:00"], ["Esferas: a origem", "12:00", "24:00"], ["Duna: T1 E1", "12:00", "24:00"]]) {
    const { fixo, tvs } = await olhar(0, lendo("started", ...ditos));
    assert.deepEqual([fixo, tvs], [null, ["🟢 Fire TV ativo agora, no Claro tv+.\nSe for um filme ou série da sua lista, pause por uns segundos: o nome aparece na tela, e eu leio."]], ditos.join());
  }
  assert.deepEqual((await olhar(1, lendo("paused", "Farol", "12:00", "24:00"))).tvs, ["🟢 Fire TV ativo agora, no Claro tv+.\nEm pausa. Não li na tela o nome de nada da sua lista."]);
});

test("cada aplicativo escreve o episódio e os tempos do seu jeito", async () => {
  await porNaLista(ESFERAS);
  for (const [vez, [esperado, ...ditos]] of [
    ["T1 E2, Começou agora", "Esferas - T1 E2", "-12:00"],
    ["T1 E3, 12 min de 24 min", "Esferas T1:E3 O Começo", "0:12:00", "0:24:00"],
    ["T1 E4, 2 min de 23 min", "Esferas", "1ª temporada • Ep. 4", "01:40", "23:10"],
    ["T1 E5, 12 min de 24 min", "Esferas | Episódio 5", "24:00", "12:00", "-12:00"],
    ["T1 E6, 20 min de 23 min", "Esferas", "Temp. 1 - Episódio 6", "20:10", "-02:50"],
    ["T1 E7, 22 min de 24 min", "Esferas", "T1 E7", "22:00", "24:00"],
  ].entries()) {
    const minuto = 46 * vez;
    const { fixo } = await olhar(minuto, lendo("started", ...ditos));
    assert.equal(`${fixo.titulo.replace("Esferas ", "").replace(" na TV", "")}, ${fixo.texto.split(".")[0]}`, esperado);
    await seguir(minuto + 1, minuto + 45, FORA);
  }
  // Na série de várias temporadas, só o número não diz qual é o episódio: vale o de onde ela parou.
  const DE_DUAS = { ...DARK, onde: { assinatura: [CLARO] }, vistos: { 1: "1" } };
  await porNaLista(DE_DUAS);
  assert.equal((await olhar(300, lendo("started", "Dark", "Episódio 1", "12:00", "50:00"))).fixo.titulo, "Dark T1 E2 na TV");
});

test("quem leu o nome na tela e passou quatro horas sem ver outro pergunta se ainda é ela; com o Sou eu, não há mais o que negar", async () => {
  await porNaLista(ESFERAS);
  await olhar(0, lendo("paused", "Esferas", "T1:E1 • O Começo", "12:00", "24:00"));
  const { fixo } = await seguir(1, 270, lendo("started"));
  assert.match(fixo.titulo, /^Esferas T1 E\d+ na TV\?$/);
  const { naTv } = await dono("GET", "ajudante");
  assert.deepEqual([naTv.duvida.respostas.map(([nome]) => nome), naTv.negar], [["Sou eu", "Não sou eu"], null]);
  await tocar(271, acaoDe(fixo, "Sou eu"));
  assert.deepEqual((await olhar(271, lendo("started"))).fixo.botoes.map(([nome]) => nome), ["Parar"]);
});

test("a grade dos canais, o programa ao vivo e o relógio da TV também têm dois números com dois-pontos, e não são o vídeo", async () => {
  await porNaLista(ESFERAS);
  // O minuto 30 é às 20h30.
  for (const ditos of [
    ["Esferas", "20:15", "20:45"],
    ["Esferas", "20:15", "20:45", "20:31"],
    ["HBO2", "Esferas", "20:15", "21:00", "Farol", "21:00", "22:10"],
    ["Esferas", "T1 E1", "24:10", "T1 E2", "23:50", "T1 E3", "24:05"],
    ["Esferas", "23:40", "00:10"],
    ["Esferas", "20:28", "23:58"],
  ]) assert.equal((await olhar(30, lendo("started", ...ditos))).fixo, null, ditos.join());
  assert.equal((await olhar(30, lendo("started", "20:31", "Esferas", "T1 E2", "02:00", "23:58"))).fixo.titulo, "Esferas T1 E2 na TV", "o relógio não atrapalha os tempos do vídeo");
});

test("sem som depois de já ter tido, a pessoa está no menu; sem nunca se saber dele, vale o streaming aberto", async () => {
  await porNaLista(ESFERAS);
  await foiVer(ESFERAS, { partes: daSerie(1, 2) });
  await seguir(0, 10, lendo("started"), { sessao: 0 });
  const { fixo } = await seguir(11, 40, lendo(""), { sessao: 0 });
  assert.match(fixo.texto, /^Parado em 1[0-2] min\./);
  await seguir(41, 60, lendo("started"), { sessao: 0 });
  assert.equal((await daLista(ESFERAS)).vistos?.[1], "1");

  // A TV antiga, que não sabe dizer do som, só tem o nome na tela por um instante.
  const antiga = (...ditos) => ({ ...NO_CLARO, tv: "Fire TV antiga", aFundo: { som: "sh: pidof: not found", tela: escrito(...ditos), erro: "SocketTimeoutException" } });
  await foiVer(ESFERAS, { em: 100, partes: daSerie(2, 3) });
  await seguir(100, 125, (m) => (m === 101 ? antiga("Esferas", "T1 E2", "01:00", "24:00") : antiga()), { sessao: 100 });
  assert.equal((await daLista(ESFERAS)).vistos?.[1], "1-2");
});

test("cada tela diferente fica guardada uma vez, a mais nova, e só as últimas", async () => {
  const guardadas = async () => (await ambiente.BANCO.prepare("SELECT app, em, dados FROM leituras ORDER BY em").all()).results.map(({ dados, ...resto }) => ({ ...resto, ...JSON.parse(dados) }));
  await olhar(0, { ...NO_CLARO, aFundo: { som: som("started") } });
  assert.deepEqual(await guardadas(), [], "o som sozinho não ensina nada");
  await olhar(1, lendo("started", "Farol", "12:00"));
  await olhar(6, lendo("paused", "Farol", "17:00"));
  await olhar(7, lendo("paused", "Umi", "17:00"));
  assert.deepEqual((await guardadas()).map(({ em, app, tela }) => [em, app, tela.split("\n")[0].split("\t")[2]]), [[as(6), NO_CLARO.app, "Farol"], [as(7), NO_CLARO.app, "Umi"]]);
  await olhar(8, { ...NO_CLARO, aFundo: { tela: "ERROR: could not get idle state.", partes: { torto: true }, som: 3 } });
  assert.equal((await guardadas()).at(-1).tela, "ERROR: could not get idle state.");
  await olhar(8.5, { ...NO_CLARO, aFundo: { tela: "", feita: "FrameLayout WebView" } });
  assert.equal((await guardadas()).at(-1).feita, "FrameLayout WebView", "a tela sem nada escrito também ensina");
  // De cada aplicativo ficam as últimas 50, para o que se usa todo dia não apagar o que se aprendeu dos outros, e 150 ao todo.
  const doAplicativo = async (app) => (await guardadas()).filter((leitura) => leitura.app === app).map(({ em }) => em);
  const outra = (i) => lendo("started", `Farol ${String.fromCodePoint(97 + (i % 26)).repeat(1 + Math.floor(i / 26))}`);
  for (let i = 0; i < 60; i++) await olhar(9 + i, outra(i));
  assert.deepEqual(await doAplicativo(NO_CLARO.app), Array.from({ length: 50 }, (_, i) => as(19 + i)));
  for (let i = 0; i < 120; i++) await olhar(70 + i, { ...outra(i), app: `br.com.outro${i % 3}`, nome: `Outro ${i % 3}` });
  assert.deepEqual([(await guardadas()).length, (await doAplicativo(NO_CLARO.app)).length, (await doAplicativo("br.com.outro0")).length], [150, 30, 40]);
  assert.equal((await olhar(200, { ...QUARTO, ...DESLIGADA, aFundo: "torto" })).fixo, null);
});
