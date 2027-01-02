/**
 * A TV em tempo real, pelo lado do servidor (contagem.js e controle.js): o ponto, a pausa e os comerciais que ela conta, o controle dela no
 * ajudante e o convite para a Google TV contar tudo.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { andamento } from "../publico/js/episodios.js";
import {
  DARK, DESLIGADA, DUNA, NA_HBO, NA_NETFLIX, NETFLIX, NO_INICIO, PELO_RELOGIO, QUARTO, SALA, SO_O_CONTROLE, UM_MINUTO, acompanhar, ajudante, ambiente, as, daLista, deixarPassar, dono, foiVer, olhar, porNaLista, relogio,
  tocando, tocar,
} from "./sala_da_tv.mjs";

const PLUTO = { s: "pluto", nome: "Pluto TV" };
const serie = (n, titulo, minutos, onde) => ({ id: `serie-${n}`, tmdb: n, tipo: "serie", titulo, ano: 2013, duracao: minutos, terminou: true, porTemporada: [[1, 11]], estado: "quero", adicionado: 1, onde });
const RICK = serie(60625, "Rick and Morty", 25, { gratis: [PLUTO] });
const BOJACK = serie(61222, "BoJack Horseman", 26, { assinatura: [NETFLIX] });
/** O episódio na ficha, com os comerciais do lugar de graça, e sem eles. */
const [COM_COMERCIAIS, NA_FICHA] = [28.75 * UM_MINUTO, 25 * UM_MINUTO];
const DEPOIS = "Depois: BoJack Horseman T1 E1.";

/** A Google TV em que a pessoa já ligou a depuração, com a Pluto TV na frente. */
const NA_PLUTO = { ligada: true, app: "tv.pluto.android", depurou: true };
/** O que ela conta do tocador do aplicativo: se toca ou está em pausa e em que ponto, mas não de quanto é o vídeo. */
const noPonto = (minuto, resto) => ({ ...NA_PLUTO, titulo: "Rick and Morty", tocando: true, posicao: Math.round(minuto * UM_MINUTO), ...resto });
const emPausa = (minuto, resto) => noPonto(minuto, { tocando: false, ...resto });
/** O vídeo que chegou ao fim, ou do qual a pessoa saiu: nem toca, nem está em pausa. */
const parou = (minuto, resto) => noPonto(minuto, { tocando: undefined, cru: `{"sessao":"state=PlaybackState {state=STOPPED(1), position=${Math.round(minuto * UM_MINUTO)}}"}`, ...resto });

const item = (t, episodio, resto) => ({
  id: t.id, temporada: 1, episodio, ms: t.duracao * UM_MINUTO, nome: `${t.titulo} T1 E${episodio}`, servico: t.onde.assinatura?.[0] ?? t.onde.gratis[0],
  link: `https://exemplo.invalid/${t.id}/${episodio}/pagina`, video: `https://exemplo.invalid/${t.id}/${episodio}`, ...resto,
});
const NA_FILA = [item(RICK, 1, { ms: COM_COMERCIAIS, semIntervalos: NA_FICHA }), item(BOJACK, 1)];
async function comecar(fila = NA_FILA, em = 0) {
  await porNaLista(RICK, BOJACK, DUNA);
  relogio(em);
  return dono("PUT", "mistura", { em: as(em), topico: "", fila });
}
const vistosDe = async (t) => andamento(await daLista(t)).vistos;
const naMistura = (minuto, tv, opcoes) => olhar(minuto, tv, { sessao: 0, versao: 15, ...opcoes });

/**
 * A Google TV passando o que recebe para abrir. O primeiro vídeo tem `dura` minutos, com as `pausas`, [[ponto, minutos]], e, no fim, ela
 * mostra o `fim` dele.
 */
function tvQueConta({ dura, pausas = [], fim = parou }) {
  const abertos = [];
  return {
    abertos,
    abrir: (link, minuto) => abertos.push([link, minuto]),
    mostra(minuto) {
      const [, desde] = abertos.at(-1) || [];
      if (!abertos.length || minuto < desde + 0.1) return { ...NO_INICIO, depurou: true };
      if (abertos.length > 1) return noPonto(minuto - desde - 0.1, { ...NA_NETFLIX, titulo: "BoJack Horseman" });
      let passou = minuto - desde - 0.1;
      for (const [ponto, quanto] of pausas) {
        if (passou < ponto) break;
        if (passou < ponto + quanto) return emPausa(ponto);
        passou -= quanto;
      }
      return passou < dura ? noPonto(passou) : fim(dura);
    },
  };
}

/* Decisão do Rafael: README.md, o Sorteio automático só passa ao seguinte quando o episódio acaba de verdade. */
test("pausado no começo, no meio e no último segundo, por quanto tempo for, o episódio só passa ao seguinte quando acaba na TV", async () => {
  await comecar();
  // Na TV ele tem 24:29, e a ficha diz 25 minutos, ou 29 com os comerciais.
  const pausas = [[0.7, 90], [12, 45], [24.47, 8]];
  const tv = tvQueConta({ dura: 24 + 29 / 60, pausas });
  const acabou = 0.1 + 24 + 29 / 60 + 143;
  const antes = await deixarPassar(tv, 0, acabou, { versao: 15 });
  assert.deepEqual([tv.abertos.length, antes.avisos, await vistosDe(RICK)], [1, [], 0], "nem no último segundo a pausa vale como fim");
  const { avisos } = await deixarPassar(tv, antes.minuto, antes.minuto + 2, { versao: 15, sessao: 0 });
  assert.deepEqual([tv.abertos.length, avisos.map(([titulo]) => titulo), await vistosDe(RICK)], [2, ["Rick and Morty T1 E1 visto"], 1]);
  const [, abriu] = tv.abertos[1];
  assert.ok(abriu >= acabou && abriu < acabou + 0.34, `abriu ${((abriu - acabou) * 60).toFixed(0)} s depois do fim`);
});

test("quem deixa o episódio em pausa por mais de quatro horas não volta mais a ele: o sorteio automático acaba e diz onde ele ficou", async () => {
  await comecar();
  const { avisos, minuto } = await deixarPassar(tvQueConta({ dura: 25, pausas: [[10, 900]] }), 0, 900, { versao: 15 });
  assert.deepEqual(avisos.map(([titulo]) => titulo), ["O sorteio automático parou"]);
  assert.ok(minuto > 250 && minuto < 252, `parou aos ${minuto} min`);
});

for (const [quanto, dura] of [["mais curto", 22.4], ["mais comprido", 27.3]]) test(`o episódio ${quanto} que a ficha passa ao seguinte no fim dele, e não no dela`, async () => {
  await comecar();
  const tv = tvQueConta({ dura });
  await deixarPassar(tv, 0, 29, { versao: 15 });
  const [, abriu] = tv.abertos[1];
  assert.ok(abriu >= 0.1 + dura && abriu < 0.5 + dura, `abriu aos ${abriu.toFixed(2)} min, e ele acabou aos ${(0.1 + dura).toFixed(2)}`);
  assert.equal(await vistosDe(RICK), 1);
});

/* Em muitas séries, a ficha conta também os comerciais da TV: diz 30 minutos, e o episódio tem 22. */
const DE_MEIA_HORA = { ...RICK, id: "serie-1", tmdb: 1, titulo: "Meia Hora", duracao: 30 };
const CURTO = 22.3;
/** O que a TV faz no fim dele, `passou` minutos depois, e o que ela diz na linha de baixo do episódio `n`. */
const NO_FIM_DELE = {
  "para no fim": [() => parou(CURTO), () => ""],
  "fica em pausa no último segundo e para ali": [(passou) => (passou < 2 ? emPausa(CURTO) : parou(CURTO)), () => ""],
  "emenda o seguinte sem dizer qual é": [(passou) => noPonto(passou), () => ""],
  "emenda o seguinte e diz qual é": [(passou) => noPonto(passou), (n) => `T1 E${n}`],
};
for (const [como, [fim, linha]] of Object.entries(NO_FIM_DELE)) test(`o episódio que acaba bem antes do tempo da ficha é visto quando a TV ${como}`, async () => {
  const naTv = (minuto, n) => ({ ...(minuto < CURTO ? noPonto(minuto) : fim(minuto - CURTO)), titulo: "Meia Hora", mais: linha(minuto < CURTO ? n : n + 1) });
  await porNaLista(DE_MEIA_HORA, BOJACK);
  // Sozinho, o seguinte dele entra na conta.
  await foiVer(DE_MEIA_HORA, { servicos: [PLUTO], partes: [1, 2, 3].map((episodio) => ({ temporada: 1, episodio, ms: 30 * UM_MINUTO })) });
  const { avisos, fixo } = await deixarPassar({ mostra: (minuto) => naTv(minuto, 1) }, 0, 25, { versao: 15 });
  assert.deepEqual(avisos.map(([titulo]) => titulo), ["Meia Hora T1 E1 visto"]);
  assert.equal(fixo.titulo, "Meia Hora T1 E2 na TV");

  // No sorteio automático, a vez passa ao da outra série.
  relogio(100);
  await dono("PUT", "mistura", { em: as(100), topico: "", fila: [item(DE_MEIA_HORA, 2), item(BOJACK, 1)] });
  const abertos = [];
  const naMistura = { mostra: (minuto) => (abertos.length ? naTv(minuto - 100.1, 2) : { ...NO_INICIO, depurou: true }), abrir: (link, minuto) => abertos.push([link, minuto]) };
  await deixarPassar(naMistura, 100, 125, { versao: 15 });
  assert.equal(abertos[1]?.[0], `https://exemplo.invalid/${BOJACK.id}/1`);
  assert.ok(abertos[1][1] < 100.1 + CURTO + 2.4);
});

test("quem volta no episódio, escolhe outro que não é o seguinte ou retoma o seguinte no meio não acabou com ele", async () => {
  await porNaLista(DE_MEIA_HORA);
  const partes = [1, 2, 3].map((episodio) => ({ temporada: 1, episodio, ms: 30 * UM_MINUTO, semIntervalos: 29 * UM_MINUTO }));
  const casos = [
    ["voltou ao começo", 14, "", 0, "T1 E1"], ["voltou uns minutos", 20, "", 12, "T1 E1"], ["pôs o terceiro", 22, "T1 E3", 0, "T1 E3"], ["retomou o segundo", 22, "T1 E2", 15, "T1 E2"],
  ];
  for (const [i, [caso, ate, mais, ponto, esperado]] of casos.entries()) {
    const em = i * 100;
    await foiVer(DE_MEIA_HORA, { em, servicos: [PLUTO], partes });
    await acompanhar(em, em + ate, (m) => noPonto(m - em, { titulo: "Meia Hora" }), { versao: 15 });
    const depois = (m) => noPonto(ponto + m - em - ate, { titulo: "Meia Hora", mais });
    // Só o ponto que volta ao começo pode ser o de um anúncio, e espera um pouco para valer.
    const naHora = (await olhar(em + ate + 0.3, depois(em + ate + 0.3), { versao: 15 })).fixo.texto.split(".")[0];
    if (ponto) assert.equal(naHora, `${ponto} min de 29 min`, caso);
    const { avisos, fixo } = await acompanhar(em + ate + 1, em + ate + 5, depois, { versao: 15 });
    assert.deepEqual([avisos, fixo.titulo, fixo.texto.split(".")[0], await vistosDe(DE_MEIA_HORA)], [[], `Meia Hora ${esperado} na TV`, `${ponto + 5} min de 29 min`, 0], caso);
  }
  // Um filme que recomeça não emenda em nada.
  await foiVer(DUNA, { em: 500 });
  await acompanhar(500, 620, (m) => tocando(NA_HBO, "Duna", m - 500, 155), { versao: 15 });
  assert.equal((await olhar(621, tocando(NA_HBO, "Duna", 1, 155), { versao: 15 })).fixo.texto, "1 min de 2h35. Marco sozinho quando acabar.");
});

test("a TV que se cala ou volta ao menu no fim do episódio também passa ao seguinte; a que se cala no meio, não", async () => {
  const calada = () => ({ ...NA_PLUTO });
  for (const [em, fim] of [[0, calada], [100, () => ({ ...NO_INICIO, depurou: true })]]) {
    await comecar([item(RICK, em ? 2 : 1, { ms: COM_COMERCIAIS, semIntervalos: NA_FICHA }), item(BOJACK, 1)], em);
    const tv = tvQueConta({ dura: 24.5, fim });
    await deixarPassar(tv, em, em + 27, { versao: 15 });
    assert.equal(tv.abertos.length, 2);
    assert.ok(tv.abertos[1][1] - em < 25.5);
  }
  await comecar(NA_FILA.map((parte, i) => (i ? parte : { ...parte, episodio: 3, nome: "Rick and Morty T1 E3" })), 200);
  const noMeio = tvQueConta({ dura: 12, fim: calada });
  const { fixo } = await deixarPassar(noMeio, 200, 235, { versao: 15 });
  assert.deepEqual([noMeio.abertos.length, fixo.texto], [1, "Parei em 12 min, porque a TV saiu do episódio. Toque em Continuar para voltar a ele."]);
});

test("o vídeo que parou no meio é o mesmo que a pessoa ter saído dele: não conta, nem marca", async () => {
  await porNaLista(RICK);
  await foiVer(RICK, { servicos: [PLUTO], partes: [{ temporada: 1, episodio: 1, ms: COM_COMERCIAIS, semIntervalos: NA_FICHA }] });
  await acompanhar(0, 14, (m) => noPonto(m), { versao: 15 });
  const { avisos, fixo } = await acompanhar(15, 45, () => parou(14), { versao: 15 });
  assert.deepEqual([avisos, fixo.texto, await vistosDe(RICK)], [[], "Parado em 14 min. Volto a contar quando você der o play.", 0]);
});

test("quem pausa no finzinho e sai do vídeo dali já viu o episódio: o seguinte entra", async () => {
  await comecar();
  await naMistura(0, { ...NO_INICIO, depurou: true });
  for (let m = 0; m <= 23; m++) await naMistura(0.1 + m, noPonto(m));
  for (const m of [23.5, 25, 40]) assert.equal((await naMistura(m, emPausa(23.4))).abrirNaTv, null);
  const { avisos, abrirNaTv, fixo } = await naMistura(40.3, parou(23.4));
  assert.deepEqual([avisos.map(({ titulo }) => titulo), abrirNaTv.link], [["Rick and Morty T1 E1 visto"], NA_FILA[1].video]);
  assert.deepEqual(fixo.botoes.map(([rotulo]) => rotulo), ["Pular", "Encerrar"]);
});

test("a chamada de meio minuto que passa antes do episódio, com o nome da série, não é ele, nem o canal que a repete por horas", async () => {
  await porNaLista(DARK);
  await foiVer(DARK, { partes: [{ temporada: 1, episodio: 1, ms: 50 * UM_MINUTO }] });
  const naTv = (minuto, ponto, total) => olhar(minuto, tocando(NA_NETFLIX, "Dark", ponto, total), { versao: 15 });
  for (const [minuto, ponto, total] of [[0, 0.1, 0.5], [0.3, 0.45, 0.5], [0.7, 130, 180]]) assert.deepEqual((await naTv(minuto, ponto, total)).avisos, []);
  assert.match((await naTv(2, 1.2, 49)).fixo.texto, /^1 min de 49 min\. Marco sozinho quando acabar\./);
  assert.equal(await vistosDe(DARK), 0);
});

const COMERCIAIS = {
  "a TV se cala": () => ({ ...NA_PLUTO }),
  "o anúncio tem o ponto dele, com o nome da série": (passou) => noPonto(passou),
  "o ponto do episódio fica parado, como se tocasse": () => noPonto(8),
  "o anúncio diz outro nome": (passou) => noPonto(passou, { titulo: "Compre já" }),
};
for (const [como, anuncio] of Object.entries(COMERCIAIS)) test(`nos comerciais, quando ${como}, a conta espera, e o episódio não acaba`, async () => {
  await comecar();
  await naMistura(0, { ...NO_INICIO, depurou: true });
  for (let ponto = 0; ponto <= 8; ponto += 0.5) await naMistura(0.1 + ponto, noPonto(ponto));
  await naMistura(8.3, emPausa(8));
  // Ela dá o play, e entram dois minutos e meio de anúncios.
  for (let passou = 0.1; passou < 2.5; passou += 1 / 3) {
    const { avisos, abrirNaTv, fixo } = await naMistura(8.4 + passou, anuncio(passou));
    assert.deepEqual([avisos, abrirNaTv, fixo.texto, fixo.botoes[0][0]], [[], null, `8 min de 25 min. ${DEPOIS}`, "Pausar"], `com ${passou.toFixed(1)} min de anúncio`);
  }
  const { avisos, fixo } = await naMistura(12.6, noPonto(10));
  assert.deepEqual([avisos, fixo.texto, await vistosDe(RICK)], [[], `10 min de 25 min. ${DEPOIS}`, 0]);
});

test("com a TV calada por mais tempo que uns comerciais, a pessoa saiu do episódio, e o que ela diz noutra linha já é o seguinte", async () => {
  const partes = [1, 2, 3].map((episodio) => ({ temporada: 1, episodio, ms: COM_COMERCIAIS, semIntervalos: NA_FICHA }));
  const daVez = async (minuto, tv) => (await olhar(minuto, tv, { sessao: 0, versao: 15 })).fixo;
  await porNaLista(RICK);
  await foiVer(RICK, { servicos: [PLUTO], partes });
  for (let m = 0; m <= 8; m++) await daVez(m, noPonto(m, { mais: "T1 E1" }));
  const { fixo: calada } = await deixarPassar({ mostra: () => ({ ...NA_PLUTO }) }, 8.1, 15, { versao: 15, sessao: 0 });
  assert.equal(calada.texto, "Parado em 8 min. Volto a contar quando você der o play.");
  await daVez(16, noPonto(8.2, { mais: "T1 E1" }));
  const { titulo, texto } = await daVez(16.3, noPonto(0.1, { mais: "T1 E2" }));
  assert.deepEqual([titulo, texto, await vistosDe(RICK)], ["Rick and Morty T1 E2 na TV", "Começou agora. Marco sozinho quando acabar.", 0], "ela trocou no meio");
});

test("com o ponto que a TV conta, o tempo do episódio é o do vídeo; só com o relógio, entram os comerciais", async () => {
  await porNaLista(RICK);
  const partes = [{ temporada: 1, episodio: 1, ms: COM_COMERCIAIS, semIntervalos: NA_FICHA }];
  await foiVer(RICK, { servicos: [PLUTO], partes });
  const { app, ligada } = NA_PLUTO;
  assert.match((await acompanhar(0, 8, { app, ligada })).fixo.texto, /^8 min de 29 min\. Marco sozinho pelo relógio: /);
  await foiVer(RICK, { em: 100, servicos: [PLUTO], partes });
  assert.match((await acompanhar(100, 108, (m) => noPonto(m - 100), { versao: 15 })).fixo.texto, /^8 min de 25 min\. Marco sozinho quando acabar\./);
  // A que diz também de quanto é o vídeo vale mais que a ficha.
  assert.match((await olhar(109, noPonto(9, { duracao: 24.48 * UM_MINUTO }), { versao: 15 })).fixo.texto, /^9 min de 24 min\./);
  // Do mais comprido que a ficha, ninguém sabe o fim: falta sempre ao menos um minuto.
  await foiVer(RICK, { em: 200, servicos: [PLUTO], partes });
  await acompanhar(200, 224, (m) => noPonto(m - 200), { versao: 15 });
  assert.match((await acompanhar(225, 228, (m) => noPonto(m - 199.8), { versao: 15 })).fixo.texto, /^28 min de 29 min\./);

  for (const torto of [30 * UM_MINUTO, -1, "25"]) {
    assert.equal((await foiVer(RICK, { em: 300, servicos: [PLUTO], partes: [{ ...partes[0], semIntervalos: torto }] })).erro, "pedido");
    assert.equal((await comecar([{ ...NA_FILA[0], semIntervalos: torto }], 300)).erro, "pedido");
  }
});

test("a pausa dada nos últimos segundos, na TV que só tem o relógio, também não acaba com o episódio", async () => {
  await porNaLista(RICK);
  await foiVer(RICK, { servicos: [PLUTO], partes: [{ temporada: 1, episodio: 1, ms: 25 * UM_MINUTO }] });
  const naTv = (minuto, teclas) => olhar(minuto, SO_O_CONTROLE, { sessao: 0, versao: 15, teclas });
  for (let m = 0; m <= 24; m++) await naTv(m);
  for (const [minuto, teclas] of [[25.1, [[SALA.tv, "pausar", 24.6]]], [26], [60]]) {
    const { avisos, fixo } = await naTv(minuto, teclas);
    assert.deepEqual([avisos, fixo.texto], [[], `Em pausa, em 25 min. ${SE_VOLTAR}`]);
  }
  await naTv(61, [[SALA.tv, "tocar", 60.9]]);
  assert.deepEqual((await naTv(62)).avisos.map(({ titulo }) => titulo), ["Rick and Morty T1 E1 visto"]);
});

test("a TV que conta em tempo real é olhada de 20 em 20 segundos, e de minuto em minuto numa pausa longa; a que não conta, de minuto em minuto", async () => {
  await comecar();
  await naMistura(0, { ...NO_INICIO, depurou: true });
  assert.equal((await naMistura(1, noPonto(1))).espera, 20);
  assert.equal((await naMistura(2, emPausa(1.5))).espera, 20);
  assert.equal((await naMistura(10.9, emPausa(1.5))).espera, 20);
  assert.equal((await naMistura(11.1, emPausa(1.5))).espera, 60);
  assert.equal((await naMistura(30, noPonto(1.6))).espera, 20);
  // Perto do fim, de mais perto ainda.
  assert.deepEqual([(await naMistura(52, noPonto(23.5))).espera, (await naMistura(53.4, noPonto(24.9))).espera], [10, 6]);

  await foiVer(DUNA, { em: 100 });
  assert.equal((await olhar(100, NA_HBO, { versao: 15 })).espera, 60);
  assert.equal((await olhar(101, tocando(NA_HBO, "Duna", 1, 155), { versao: 15 })).espera, 20);
  // A que diz se toca, mas não o ponto, também mostra a pausa na hora.
  await foiVer(DUNA, { em: 200 });
  assert.equal((await olhar(200, { ...NA_HBO, depurou: true, tocando: true }, { versao: 15 })).espera, 20);
});

/* O controle da TV no ajudante. */

const SE_VOLTAR = "Para voltar, dê o play no ajudante: se for pelo controle da TV, eu não fico sabendo.";
const DA_VARANDA = { tv: "TV da varanda" };
const NAO_CONTAM = {
  "a Google TV só com o relógio": { ...SALA, ...SO_O_CONTROLE },
  "a LG": { ...DA_VARANDA, tipo: "lg", ...NA_HBO, nome: "HBO Max" },
  "a Samsung": { ...DA_VARANDA, tipo: "samsung", ligada: true, app: "3202301029760", nome: "HBO Max" },
};
for (const [qual, tv] of Object.entries(NAO_CONTAM)) test(`${qual} pausada pelo ajudante para a conta até o Dar play, porque ela não conta a pausa`, async () => {
  const naTv = (minuto, teclas) => olhar(minuto, [tv], { sessao: 0, versao: 15, teclas: teclas?.map(([acao, em]) => [tv.tv, acao, em]) });
  const botoes = ({ fixo }) => fixo.botoes;
  await foiVer(DUNA);
  for (let m = 0; m <= 10; m++) await naTv(m);
  const contando = await naTv(10.1);
  assert.deepEqual(botoes(contando), [["Pausar", "pausar", tv.tv], ["Encerrar", "parar"]]);
  assert.deepEqual(contando.cartoes[0].botoes[0], { rotulo: "Pausar", tecla: "pausar", fazendo: "Pausando…" });
  // A LG só começa a contar depois da primeira foto dela.
  const parada = Number(contando.fixo.texto.match(/^(\d+) min/)[1]);

  const pausou = await naTv(10.3, [["pausar", 10.2]]);
  assert.deepEqual([pausou.fixo.texto, botoes(pausou)], [`Em pausa, em ${parada} min. ${SE_VOLTAR}`, [["Dar play", "tocar", tv.tv], ["Encerrar", "parar"]]]);
  assert.deepEqual(pausou.cartoes[0].botoes[0], { rotulo: "Dar play", tecla: "tocar", fazendo: "Dando play…" });
  // A resposta que se perdeu no caminho faz a mesma tecla vir de novo.
  await naTv(11.3, [["pausar", 10.2]]);
  for (let m = 12; m <= 35; m++) await naTv(m);
  assert.equal((await naTv(36)).fixo.texto, `Em pausa, em ${parada} min. ${SE_VOLTAR}`);

  await naTv(36.2, [["tocar", 36.1]]);
  for (let m = 37; m <= 41; m++) await naTv(m);
  const { fixo } = await naTv(41.2);
  assert.ok(fixo.texto.startsWith(`${parada + 5} min de 2h35. `), fixo.texto);
  assert.deepEqual(fixo.botoes[0], ["Pausar", "pausar", tv.tv]);
});

test("a pausa dada pelo ajudante acaba quando a TV mostra outra coisa, se apaga, diz sozinha se toca ou recebe algo para abrir", async () => {
  const tv = { ...DA_VARANDA, tipo: "lg", ...NA_HBO, nome: "HBO Max" };
  const naTv = async (minuto, resto, teclas) => (await olhar(minuto, [{ ...tv, ...resto }], { sessao: 0, versao: 15, teclas })).cartoes[0].botoes.find(({ tecla }) => tecla)?.rotulo;
  const casos = [
    ["ela trocou de aplicativo", { ...NA_NETFLIX, nome: "Netflix" }], ["ela se apagou", DESLIGADA], ["ela diz que toca", { tocando: true }],
  ];
  for (const [i, [caso, depois]] of casos.entries()) {
    const de = i * 10;
    assert.equal(await naTv(de, {}, [[tv.tv, "pausar", de - 0.1]]), "Dar play", caso);
    assert.equal(await naTv(de + 1, { ligada: undefined, app: "", nome: "", erro: "sem resposta" }), undefined, "a que não respondeu não diz nada");
    assert.equal(await naTv(de + 2, {}), "Dar play", "e a pausa continua");
    await naTv(de + 3, depois);
    assert.equal(await naTv(de + 4, {}), "Pausar", caso);
  }

  // O seguinte da fila entra tocando, na TV em que ela tinha pausado o de antes.
  await comecar([item(RICK, 1), item(BOJACK, 1)], 100);
  const naSala = (minuto, teclas) => olhar(minuto, { ...SO_O_CONTROLE }, { sessao: 100, versao: 15, teclas });
  await naSala(100);
  await naSala(101);
  assert.match((await naSala(105, [[SALA.tv, "pausar", 104.9]])).fixo.texto, /^Em pausa, em 4 min\. Para voltar, /);
  await tocar(110, "parar");
  assert.equal((await naSala(110.1)).abrirNaTv.link, `https://exemplo.invalid/${BOJACK.id}/1`);
  await naSala(111);
  assert.match((await naSala(113)).fixo.texto, /^2 min de 26 min, pelo relógio\. /);
});

test("a tecla torta, ou de uma TV que não é dela, não muda nada, e a que a TV confirma vale como ela diz", async () => {
  await foiVer(DUNA);
  const naTv = (minuto, tv, teclas) => olhar(minuto, tv, { sessao: 0, versao: 15, teclas });
  await naTv(0, NA_HBO);
  await naTv(1, NA_HBO, [["Outra TV", "pausar", 0.5], [SALA.tv, "desligar", 0.5], [SALA.tv, "constructor", 0.5], [undefined, "pausar", 0.5], [SALA.tv, "pausar", undefined]]);
  const { valor } = await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = 'teclas'").first();
  assert.deepEqual(JSON.parse(valor), { "Outra TV": { acao: "pausar", em: as(0.5) } });
  assert.equal((await naTv(2, NA_HBO)).fixo.texto, `2 min de 2h35. ${PELO_RELOGIO} Para ela contar, toque em Ver em tempo real no ajudante.`);
  relogio(3);
  for (const teclas of [null, "pausar", [null, 5, {}], { tv: SALA.tv }]) assert.equal((await ajudante("olhou", { versao: 15, sessao: as(0), teclas, olhadas: [{ em: as(3), ...SALA, ...NA_HBO }] })).status, 200);
  // A que conta se está em pausa não precisa que a pessoa volte pelo ajudante.
  assert.equal((await naTv(5, { ...NA_HBO, tocando: false }, [[SALA.tv, "pausar", 4.9]])).fixo.texto, "Em pausa, em 5 min. Volto a contar quando você der o play.");
  assert.match((await naTv(6, { ...NA_HBO, tocando: true })).fixo.texto, /^5 min de 2h35\. Marco sozinho quando acabar\./);
});

test("sem internet, as teclas e as olhadas chegam juntas, e cada tecla vale da hora dela em diante", async () => {
  await foiVer(DUNA);
  relogio(9);
  const olhadas = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((minuto) => ({ em: as(minuto), ...SALA, ...NA_HBO }));
  const teclas = [["pausar", 3.5], ["tocar", 6.5]].map(([acao, minuto]) => ({ tv: SALA.tv, acao, em: as(minuto) }));
  const { fixo } = (await ajudante("olhou", { versao: 15, sessao: as(0), teclas, olhadas })).dados;
  assert.match(fixo.texto, /^6 min de 2h35\./);
});

test("a TV que não respondeu não tem o que pausar", async () => {
  await foiVer(DUNA);
  for (let m = 0; m <= 5; m++) await olhar(m, NA_HBO, { sessao: 0, versao: 15 });
  const { fixo } = await olhar(5.2, { erro: "sem resposta" }, { sessao: 0, versao: 15 });
  assert.deepEqual(fixo.botoes.map(([rotulo]) => rotulo), ["Encerrar"]);
});

test("só o ajudante que sabe apertar as teclas recebe os botões, e só na TV em que está o que ele acompanha, sem dúvida de quem é", async () => {
  await comecar();
  await naMistura(0, { ...NO_INICIO, depurou: true });
  const rotulos = async (minuto, tv, opcoes) => (await naMistura(minuto, tv, opcoes)).fixo.botoes.map(([rotulo]) => rotulo);
  assert.deepEqual(await rotulos(1, noPonto(1)), ["Pausar", "Pular", "Encerrar"]);
  assert.deepEqual(await rotulos(2, emPausa(2)), ["Dar play", "Pular", "Encerrar"]);
  assert.deepEqual(await rotulos(3, noPonto(3), { versao: 14 }), ["Pular", "Parar"]);
  assert.deepEqual(await rotulos(4, { ...NO_INICIO, depurou: true }), ["Continuar", "Encerrar"], "fora do episódio, não há o que pausar");
  assert.deepEqual((await naMistura(5, noPonto(4), { versao: 14 })).cartoes[0].botoes, []);
  await tocar(6, "chega");

  // O que ele achou sozinho traz o Não sou eu no lugar do Encerrar; na pergunta de quem é, só as respostas.
  await porNaLista(DUNA);
  const achado = await olhar(100, tocando(NA_HBO, "Duna", 10, 155), { versao: 15 });
  assert.deepEqual(achado.fixo.botoes.map(([rotulo]) => rotulo), ["Pausar", "Não sou eu"]);
  await dono("PUT", "vendo", { em: as(101), t: null });
  const duvida = await olhar(200, tocando({ ...QUARTO, ...NA_HBO }, "Duna", 10, 120), { versao: 15 });
  assert.deepEqual([duvida.fixo.titulo, duvida.fixo.botoes.map(([rotulo]) => rotulo)], ["Duna na TV?", ["Sou eu", "Não sou eu"]]);
  // Em pausa, sem resposta, ela não espera horas.
  const parada = tocando({ ...QUARTO, ...NA_HBO }, "Duna", 11, 120, { tocando: false });
  await olhar(201, parada, { versao: 15 });
  assert.equal((await olhar(212, parada, { versao: 15 })).fixo, null);
});

test("da versão 17 em diante, o aviso e o cartão têm as três teclas em desenho, e os botões são só os outros", async () => {
  const teclas = (daVez, rotulo) => [{ tecla: "voltar", rotulo: "Voltar" }, { tecla: daVez, rotulo }, { tecla: "adiantar", rotulo: "Avançar" }];
  const [PAUSAR, TOCAR] = [teclas("pausar", "Pausar"), teclas("tocar", "Dar play")];
  const [oAviso, oCartao] = [({ fixo }) => [fixo.controle, fixo.botoes.map(([rotulo]) => rotulo)], ({ cartoes: [cartao] }) => [cartao.controle, cartao.botoes.map(({ rotulo }) => rotulo)]];
  const naSala = (minuto, tv, opcoes) => naMistura(minuto, [{ ...SALA, ...tv, depurou: true }], { versao: 17, ...opcoes });
  await comecar();
  await naSala(0, NO_INICIO);
  for (const [minuto, tv, quais] of [[1, noPonto(1), PAUSAR], [2, emPausa(2), TOCAR]]) {
    const veio = await naSala(minuto, tv);
    assert.deepEqual(oAviso(veio), [{ tv: SALA.tv, teclas: quais }, ["Pular", "Encerrar"]]);
    assert.deepEqual(oCartao(veio), [quais, ["Pular", "Encerrar"]]);
  }
  // O seguinte da fila, que ainda vai abrir, e a TV fora do episódio não têm o que pausar.
  await tocar(3, "parar");
  const abrindo = await naSala(3.1, noPonto(3));
  assert.deepEqual([oAviso(abrindo), abrindo.abrirNaTv?.link], [[undefined, ["Pular", "Encerrar"]], `https://exemplo.invalid/${BOJACK.id}/1`]);
  const noSeguinte = await naSala(4, noPonto(1, { ...NA_NETFLIX, titulo: "BoJack Horseman" }));
  assert.deepEqual(oAviso(noSeguinte), [{ tv: SALA.tv, teclas: PAUSAR }, ["Pular", "Encerrar"]]);
  assert.deepEqual(oAviso(await naSala(5, NO_INICIO)), [undefined, ["Continuar", "Encerrar"]]);
  await tocar(6, "chega");

  // Com um título só, e na pergunta de quem é, que só tem as respostas.
  await porNaLista(DUNA);
  const achado = await olhar(100, tocando(NA_HBO, "Duna", 10, 155), { versao: 17 });
  assert.deepEqual(oAviso(achado), [{ tv: SALA.tv, teclas: PAUSAR }, ["Não sou eu"]]);
  await dono("PUT", "vendo", { em: as(101), t: null });
  const duvida = await olhar(200, tocando({ ...QUARTO, ...NA_HBO }, "Duna", 10, 120), { versao: 17 });
  assert.deepEqual([oAviso(duvida), oCartao(duvida)[0]], [[undefined, ["Sou eu", "Não sou eu"]], PAUSAR]);
});

test("a TV que não diz em que aplicativo está tem uma tecla só para pausar e tocar, menos quando ele sabe como ela está", async () => {
  const oMeio = async (minuto, tv, opcoes) => (await olhar(minuto, [{ ...SALA, ...tv }], { versao: 17, ...opcoes })).cartoes[0].controle?.[1];
  const TROCAR = { tecla: "trocar", rotulo: "Pausar ou dar play" };
  assert.deepEqual(await oMeio(0, SO_O_CONTROLE), TROCAR);
  assert.equal(await oMeio(1, { ...SO_O_CONTROLE, ligada: false }), undefined);
  assert.equal((await olhar(2, [{ ...SALA, ...SO_O_CONTROLE }], { versao: 16 })).cartoes[0].controle, undefined, "a 16 não tem o desenho dela");
  // O Cast dela às vezes diz em que aplicativo está, mas não se toca.
  assert.deepEqual(await oMeio(3, { ...SO_O_CONTROLE, nome: "YouTube" }), { tecla: "pausar", rotulo: "Pausar" });
  // Com o que a pessoa pôs para ver nela, vale o que ela mandou por aqui.
  await foiVer(DUNA, { em: 50 });
  await olhar(50, SO_O_CONTROLE, { sessao: 50, versao: 17 });
  assert.equal((await oMeio(51, SO_O_CONTROLE, { sessao: 50 })).tecla, "pausar");
  assert.equal((await oMeio(52, SO_O_CONTROLE, { sessao: 50, teclas: [[SALA.tv, "pausar", 51.5]] })).tecla, "tocar");
});

test("o voltar e o avançar não dizem como a TV ficou: da que foi pausada, a pausa continua", async () => {
  await foiVer(DUNA);
  const naTv = (minuto, teclas) => olhar(minuto, NA_HBO, { sessao: 0, versao: 17, teclas });
  for (let m = 0; m <= 5; m++) await naTv(m);
  await naTv(5.1, [[SALA.tv, "pausar", 5.05]]);
  const { fixo } = await naTv(7, [[SALA.tv, "adiantar", 6.2], [SALA.tv, "voltar", 6.4]]);
  assert.deepEqual([fixo.texto, fixo.controle.teclas[1].tecla], [`Em pausa, em 5 min. ${SE_VOLTAR}`, "tocar"]);
});

test("no cartão, o botão de pausar aparece no que passa em cada TV, e não na que está em espera, desligada, com o vídeo parado ou sem dizer onde está", async () => {
  const teclaDe = async (minuto, tv, opcoes) => (await olhar(minuto, [{ ...SALA, ...tv }], { versao: 15, ...opcoes })).cartoes[0].botoes.find(({ tecla }) => tecla)?.tecla ?? null;
  const casos = [
    [noPonto(1), "pausar"], [emPausa(1), "tocar"], [NA_NETFLIX, "pausar"], [{ ligada: true, app: "br.com.claro.tv", depurou: true, titulo: "Warner Channel", tocando: true }, "pausar"],
    [parou(5), null], [NO_INICIO, null], [DESLIGADA, null], [{ erro: "sem resposta" }, null], [SO_O_CONTROLE, null], [{ ligada: true, app: "com.android.tv.settings" }, null],
    [{ ...emPausa(1), cru: '{"depuracao":{"forca":"Dreaming"}}' }, null],
  ];
  for (const [i, [tv, tecla]] of casos.entries()) assert.equal(await teclaDe(i, tv), tecla, JSON.stringify(tv));
  // Com o que ela pôs para ver nela, a que não diz onde está também tem o botão.
  await foiVer(DUNA, { em: 50 });
  await olhar(50, SO_O_CONTROLE, { sessao: 50, versao: 15 });
  assert.equal(await teclaDe(51, SO_O_CONTROLE, { sessao: 50 }), "pausar");
});

/** Os botões do cartão da TV em que está o sorteio, só com o rótulo, e o que o aviso que fica no celular traz. */
const noCartao = async (minuto, tv, opcoes) => {
  const { cartoes: [{ texto, botoes }], fixo } = await naMistura(minuto, [{ ...SALA, ...tv }], opcoes);
  return { texto, botoes, rotulos: botoes.map(({ rotulo }) => rotulo), noAviso: fixo?.botoes };
};
test("o cartão da TV tem os botões do sorteio automático que o aviso tem, e o toque neles faz o mesmo", async () => {
  await comecar();
  await naMistura(0, [{ ...SALA, ...NO_INICIO, depurou: true }]);
  const { rotulos, botoes, noAviso } = await noCartao(1, noPonto(1));
  assert.deepEqual([rotulos, noAviso.map(([rotulo]) => rotulo)], [["Pausar", "Pular", "Encerrar"], ["Pausar", "Pular", "Encerrar"]]);
  assert.deepEqual(botoes[1], { rotulo: "Pular", toque: "parar", aviso: "mistura", fazendo: "Um instante…" });
  assert.deepEqual(botoes.slice(1).map(({ toque }) => toque), noAviso.slice(1).map(([, acao]) => acao));
  assert.deepEqual((await noCartao(2, noPonto(2), { versao: 14 })).botoes, [], "a versão de antes não sabe o que fazer com eles");

  await tocar(3, botoes[1].toque);
  assert.equal((await naMistura(3.1, [{ ...SALA, ...noPonto(3) }])).abrirNaTv.link, `https://exemplo.invalid/${BOJACK.id}/1`);
  const seguinte = await noCartao(4, noPonto(1, { ...NA_NETFLIX, titulo: "BoJack Horseman" }));
  assert.deepEqual(seguinte.rotulos, ["Pausar", "Pular", "Encerrar"]);
  await tocar(5, seguinte.botoes[2].toque);
  assert.deepEqual((await noCartao(5.1, noPonto(2, { ...NA_NETFLIX, titulo: "BoJack Horseman" }))).noAviso, undefined);
});

test("o botão de que o texto do cartão fala está nele: o Próximo, no relógio, e o Continuar, com a TV fora do episódio ou desligada", async () => {
  await comecar();
  await noCartao(0, SO_O_CONTROLE);
  const noRelogio = await noCartao(8, SO_O_CONTROLE);
  assert.match(noRelogio.texto, /Quando acabar, toque em Próximo, .* Para ela contar, toque em Ver em tempo real\.$/, "no próprio ajudante, sem dizer que é nele");
  assert.deepEqual(noRelogio.rotulos, ["Pausar", "Próximo", "Encerrar", "Ver em tempo real"]);
  await tocar(9, "chega");

  await comecar(NA_FILA, 20);
  const depois = (minuto, tv) => noCartao(minuto, tv, { sessao: 20 });
  await depois(20, { ...NO_INICIO, depurou: true });
  for (let m = 21; m <= 26; m++) await depois(m, noPonto(m - 21));
  assert.deepEqual((await depois(27, emPausa(5))).rotulos, ["Dar play", "Pular", "Encerrar"]);
  // Com a tela de descanso por cima da pausa, o cartão e o aviso dizem o mesmo. O tocador que para no meio pode ser só um comercial.
  const naPausaLonga = emPausa(5, { cru: '{"depuracao":{"forca":"Dreaming"}}' });
  for (const [i, tv] of [naPausaLonga, naPausaLonga, parou(5), parou(5), parou(5), parou(5), parou(5)].entries()) {
    const { rotulos, noAviso, texto } = await depois(27.2 + 0.8 * i, tv);
    assert.deepEqual(rotulos, noAviso.map(([rotulo]) => rotulo), `${i}: ${texto}`);
  }
  const fora = await depois(33, { ...NO_INICIO, depurou: true });
  assert.match(fora.texto, /Toque em Continuar para voltar a ele\.$/);
  assert.deepEqual(fora.rotulos, ["Continuar", "Encerrar"]);
  const apagada = await depois(34, DESLIGADA);
  assert.deepEqual([apagada.texto, apagada.rotulos], ["Você parou Rick and Morty T1 E1 em 5 min.", ["Continuar", "Encerrar"]]);
  // A de outra casa não tem nada a ver com o sorteio daqui.
  const { cartoes } = await naMistura(35, [{ ...SALA, ...DESLIGADA }, { ...QUARTO, ...NA_NETFLIX }], { sessao: 20 });
  assert.deepEqual(cartoes.map(({ botoes }) => botoes.map(({ rotulo }) => rotulo)), [["Continuar", "Encerrar"], ["Pausar"]]);
});

/* A Google TV que passa a contar tudo. */

const LIGA = "você liga uma opção nela uma vez só, e eu passo a saber o que está aberto, em que minuto está e se está em pausa.";
test("a Google TV que não conta tudo tem o botão Ver em tempo real, com o que fazer nela; a que já conta e as outras marcas, não", async () => {
  const cartao = async (minuto, tv, opcoes) => {
    const [{ texto, botoes }] = (await olhar(minuto, [{ ...SALA, ...tv }], { versao: 15, ...opcoes })).cartoes;
    return [texto, botoes.find(({ depurar }) => depurar)];
  };
  const [texto, botao] = await cartao(0, SO_O_CONTROLE);
  assert.equal(texto, `Uma atualização do Google fez esta TV parar de me dizer em que aplicativo está. Toque em Ver em tempo real: ${LIGA}`);
  assert.equal(botao.rotulo, "Ver em tempo real");
  const { titulo, texto: passos, rotulo, ...depois } = botao.depurar;
  assert.deepEqual([titulo, rotulo, Object.keys(depois)], ["Ligue uma opção na TV, uma vez só", "Já liguei", ["aceitou", "recusou", "fechada", "sumiu"]]);
  const NOMES = ["Configurações", "Todas as configurações", "Sistema", "Sobre", "Build do SO do Android TV", "OK 7 vezes", "Opções do desenvolvedor", "Depuração USB"];
  for (const nome of NOMES) assert.ok(passos.includes(nome), nome);
  assert.ok(!passos.includes("*"), "esta versão mostraria os asteriscos");
  assert.match(passos, /toque em Já liguei e olhe para a TV/);
  for (const tela of Object.values(depois)) assert.ok(tela.titulo && tela.texto && tela.rotulo);

  assert.deepEqual(await cartao(1, { ...SO_O_CONTROLE, depurou: false }), ["Ela deixou de me contar em tempo real o que mostra. Toque em Ver em tempo real para ligar de novo.", botao]);
  for (const [i, tv] of [{ ...NA_NETFLIX, depurou: true }, { ...SO_O_CONTROLE, tipo: "lg" }, DESLIGADA, { erro: "sem resposta" }].entries()) assert.equal((await cartao(2 + i, tv))[1], undefined, JSON.stringify(tv));
  // A que destaca os nomes percebe sozinha que a opção foi ligada.
  const { depurar: { texto: destacados, ...resto } } = (await cartao(8, SO_O_CONTROLE, { versao: 19 }))[1];
  assert.deepEqual([resto.titulo, resto.rotulo, Object.keys(resto)], [titulo, rotulo, Object.keys({ titulo, rotulo, ...depois })]);
  for (const nome of NOMES) assert.ok(destacados.includes(`*${nome}*`), nome);
  assert.deepEqual(destacados.match(/^\d(?=\. )/gm), ["1", "2", "3", "4", "5", "6"]);
  assert.doesNotMatch(destacados, /Já liguei/);
  const [daDe14, semBotao] = await cartao(9, SO_O_CONTROLE, { versao: 14 });
  assert.match(daDe14, /Toque em Vamos assistir no Quero Ver: eu abro nela, conto o tempo e marco\.$/);
  assert.equal(semBotao, undefined);
});

test("com a leitura ligada, o cartão diz o aplicativo e o canal que estão na tela, como a Claro tv+", async () => {
  const claro = { ...SALA, ligada: true, app: "br.com.claro.now.smarttvclient", depurou: true };
  const cartao = async (minuto, resto) => (({ estado, vendo, texto }) => [estado, vendo, texto])((await olhar(minuto, [{ ...claro, ...resto }], { versao: 15 })).cartoes[0]);
  assert.deepEqual(await cartao(0, { titulo: "Warner Channel", tocando: true }), ["TV ativa agora, no Claro tv+.", "Warner Channel", "Não achei este nome na sua lista, então não conto nem marco nada."]);
  assert.deepEqual((await cartao(1, {})).slice(0, 2), ["TV ativa agora, no Claro tv+.", ""], "sem dizer o canal, ao menos o aplicativo");
  for (const app of ["br.com.claro.tvmais", "com.claro.tv", "br.com.clarotvmais", "br.com.netcombo.now"]) assert.equal((await cartao(2, { app }))[0], "TV ativa agora, no Claro tv+.", app);
});

test("o que a TV disse quando a pessoa ligou a leitura fica guardado, a última de cada uma", async () => {
  const lidas = async () => (await ambiente.BANCO.prepare("SELECT app, dados FROM leituras WHERE app LIKE 'depura%'").all()).results.map(({ app, dados }) => [app, JSON.parse(dados).disse]);
  for (const disse of ["FaltaPreparar", "Marca Tal, Modelo 1, Android 12\ntv.pluto.android"]) assert.equal((await ajudante("depurou", { tv: SALA.tv, disse })).status, 200);
  await ajudante("depurou", { tv: "TV do quarto", disse: "null" });
  assert.deepEqual(await lidas(), [["depuração de TV da sala", "Marca Tal, Modelo 1, Android 12\ntv.pluto.android"], ["depuração de TV do quarto", "null"]]);
});

/* De quanto é o vídeo, escrito na tela da TV em pausa. */

const escrito = (...ditos) => ({ aFundo: { som: "4242\n", partes: "tela video", tela: ditos.map((dito, i) => `60,${40 * i},600,${40 * i + 40}\ttexto_${i}\t${dito}`).join("\n") } });
test("em pausa, a tela da TV diz de quanto é o vídeo que ela não contou, e é por esse tempo que o episódio acaba", async () => {
  const PEDE = ["sempre", "som", "partes", "tela"];
  await comecar();
  await naMistura(0, { ...NO_INICIO, depurou: true });
  const tocandoAinda = await naMistura(1, noPonto(0.6));
  assert.ok(!tocandoAinda.aFundo["tv.pluto.android"].includes("sempre"));
  assert.deepEqual((await naMistura(1.3, emPausa(0.7))).aFundo["tv.pluto.android"], PEDE);
  // Como no tocador da Pluto TV: quanto falta, com o sinal de menos.
  const leu = await naMistura(1.6, emPausa(0.7, escrito("Rick and Morty", "-23:47", "00:42", "Rick and Morty 24h")));
  assert.equal(leu.fixo.texto, `Em pausa, em 1 min. ${DEPOIS}`);
  assert.ok(!leu.aFundo["tv.pluto.android"].includes("sempre"), "já sabe");
  assert.equal((await naMistura(20, noPonto(12))).fixo.texto, `12 min de 24 min. ${DEPOIS}`);
  // Com comerciais no meio, o ponto pode passar do fim escrito: quem diz que acabou é a TV.
  assert.equal((await naMistura(33, noPonto(24.45))).abrirNaTv, null);
  assert.equal((await naMistura(33.1, parou(24.48))).abrirNaTv.link, `https://exemplo.invalid/${BOJACK.id}/1`);
});

test("o tempo escrito que não bate com o ponto da TV não vale, e depois de dois minutos em pausa ninguém procura mais", async () => {
  await comecar();
  await naMistura(0, { ...NO_INICIO, depurou: true });
  await naMistura(1, noPonto(0.6));
  await naMistura(1.3, emPausa(0.7, escrito("Outro", "10:00", "-05:00")));
  assert.ok((await naMistura(2, emPausa(0.7))).aFundo["tv.pluto.android"].includes("sempre"), "ainda não sabe");
  assert.ok(!(await naMistura(4, emPausa(0.7))).aFundo["tv.pluto.android"].includes("sempre"));
  assert.equal((await naMistura(10, noPonto(5))).fixo.texto, `5 min de 25 min. ${DEPOIS}`);
  assert.ok(!(await naMistura(11, emPausa(6), { versao: 14 })).aFundo["tv.pluto.android"].includes("sempre"), "o ajudante de antes não conhece esse pedido");
  await comecar(NA_FILA, 100);
  await olhar(100, { ...NO_INICIO, depurou: true }, { sessao: 100, versao: 15 });
  await olhar(101, noPonto(0.6, { posicao: undefined }), { sessao: 100, versao: 15 });
  const semPonto = await olhar(101.3, emPausa(0.7, { posicao: undefined }), { sessao: 100, versao: 15 });
  assert.ok(!semPonto.aFundo["tv.pluto.android"].includes("sempre"), "sem o ponto da TV, não há com que comparar");
});

test("sabendo de quanto é o vídeo, num lugar sem comerciais, o seguinte entra assim que ele acaba, mesmo que a TV diga que ainda toca", async () => {
  await comecar([item(BOJACK, 1), { ...NA_FILA[0] }]);
  const doBojack = { ...NA_NETFLIX, depurou: true, titulo: "BoJack Horseman" };
  await naMistura(0, { ...NO_INICIO, depurou: true });
  await naMistura(1, noPonto(0.6, doBojack));
  await naMistura(1.6, emPausa(0.7, { ...doBojack, ...escrito("BoJack Horseman", "-23:18", "00:42") }));
  assert.equal((await naMistura(20, noPonto(12, doBojack))).fixo.texto, "12 min de 24 min. Depois: Rick and Morty T1 E1.");
  assert.equal((await naMistura(31.8, noPonto(23.8, doBojack))).abrirNaTv, null);
  assert.equal((await naMistura(32, noPonto(23.95, doBojack))).abrirNaTv.link, NA_FILA[0].video);
});

test("onde há comerciais, o ponto lido na tela é uma parte do tempo com eles: dali em diante, só o relógio conta", async () => {
  await porNaLista(RICK);
  await foiVer(RICK, { servicos: [PLUTO], partes: [{ temporada: 1, episodio: 1, ms: COM_COMERCIAIS, semIntervalos: NA_FICHA }] });
  const calada = (ditos = []) => ({ ...NA_PLUTO, aFundo: { ...escrito(...ditos).aFundo, som: "4242\nstarted" } });
  const { fixo } = await olhar(10, calada(["Rick and Morty", "T1 E1", "12:30", "25:00"]), { versao: 15 });
  assert.match(fixo.texto, /^14 min de 29 min\./);
  assert.match((await acompanhar(11, 20, () => calada(), { versao: 15 })).fixo.texto, /^24 min de 29 min\./);
});

/* O que a TV recebe para abrir. */

test("dois episódios da mesma série na fila: o que segue na TV ainda é o de antes, e o que começou depois já é o seguinte, onde quer que comece", async () => {
  const doBojack = { ...NA_NETFLIX, depurou: true, titulo: "BoJack Horseman" };
  const NO_FIM = parou(26, doBojack);
  const casos = [
    ["parada no fim do de antes, por mais um minuto", 26, NO_FIM, (passou) => (passou < 1 ? noPonto(26, { ...doBojack, tocando: undefined }) : noPonto(passou - 1, doBojack)), 1],
    ["o streaming o tinha emendado três segundos antes", 26, noPonto(0.05, doBojack), (passou) => noPonto(passou + 0.05, doBojack), 0],
    ["ela retoma o seguinte de onde tinha parado, antes do ponto do outro", 26, NO_FIM, (passou) => noPonto(passou + 9, doBojack), -9],
    // No meio do episódio, é a pessoa que pula para o seguinte.
    ["ela retoma o seguinte num ponto bem depois do outro", 5, noPonto(5, doBojack), (passou) => noPonto(passou + 15, doBojack), -15],
  ];
  for (const [i, [caso, ate, naTroca, depois, atraso]] of casos.entries()) {
    const em = i * 100;
    const fila = [item(BOJACK, 2 * i + 1), item(BOJACK, 2 * i + 2)];
    await comecar(fila, em);
    const naTv = (minuto, tv) => olhar(em + minuto, tv, { sessao: em, versao: 15 });
    await naTv(0, { ...NO_INICIO, depurou: true });
    for (let m = 0; m < ate; m++) await naTv(0.1 + m, noPonto(m, doBojack));
    if (ate < 26) await tocar(em + ate, "parar");
    const recebeu = await naTv(ate + 0.1, naTroca);
    assert.equal(recebeu.abrirNaTv.link, fila[1].video, caso);
    for (const passou of [0.1, 0.4, 0.8]) assert.deepEqual((await naTv(ate + 0.1 + passou, depois(passou))).avisos, [], caso);
    for (const passou of [1.2, 2, 3, 4]) await naTv(ate + 0.1 + passou, depois(passou));
    const { fixo } = await naTv(ate + 5.1, depois(5));
    assert.deepEqual([fixo.titulo, fixo.texto.split(".")[0]], [`${fila[1].nome} na TV`, `${5 - atraso} min de 26 min`], caso);
  }
});

test("a pausa de outro episódio, antes de o da vez começar, não troca o que ela vai ver; e a de outra TV não é dela", async () => {
  await comecar([item(BOJACK, 1), NA_FILA[0]]);
  const doBojack = { ...NA_NETFLIX, depurou: true, titulo: "BoJack Horseman" };
  await naMistura(0, { ...NO_INICIO, depurou: true });
  await naMistura(0.2, noPonto(10, { ...doBojack, tocando: false, mais: "T1 E5" }));
  assert.equal((await naMistura(0.6, noPonto(0.2, doBojack))).fixo.titulo, "BoJack Horseman T1 E1 na TV");

  await porNaLista(DARK);
  await foiVer(DARK, { em: 100, partes: [1, 2].map((episodio) => ({ temporada: 1, episodio, ms: 50 * UM_MINUTO })) });
  const doDark = (ponto, resto) => tocando({ ...NA_NETFLIX, mais: "T1 E1" }, "Dark", ponto, 50, resto);
  const asDuas = (minuto, sala, quarto) => olhar(minuto, [{ ...SALA, ...sala }, { ...QUARTO, ...quarto }], { sessao: 100, versao: 15 });
  for (let m = 0; m <= 10; m++) await asDuas(100 + m, doDark(m), NO_INICIO);
  const { fixo } = await asDuas(111, NO_INICIO, doDark(30, { mais: "T1 E2", tocando: false }));
  assert.equal(fixo.titulo, "Dark T1 E1 na TV");
});

test("o episódio de uma série achada sozinha na Google TV é contado pelo ponto dela, com a pausa e o fim de verdade", async () => {
  await porNaLista({ ...DARK, vistos: { 1: "1" } });
  const naTv = (m, resto) => ({ ...NA_NETFLIX, depurou: true, titulo: "Dark", mais: "T1 E2", tocando: true, posicao: Math.round(m * UM_MINUTO), ...resto });
  const achou = await olhar(0, naTv(3), { versao: 15 });
  assert.deepEqual([achou.fixo.titulo, achou.fixo.texto, achou.espera], ["Dark T1 E2 na TV", "3 min de 50 min. Marco sozinho quando acabar.", 20]);
  await acompanhar(1, 30, (m) => naTv(3 + m), { versao: 15 });
  // Sem ela ter dito nada, uma pausa longa também continua sendo uma pausa.
  assert.equal((await acompanhar(31, 131, naTv(33, { tocando: false }), { versao: 15 })).fixo.texto, "Em pausa, em 33 min. Volto a contar quando você der o play.");
  const { avisos } = await acompanhar(132, 150, (m) => (m < 147 ? naTv(33 + m - 132) : naTv(47.5, { tocando: undefined, cru: "state=PlaybackState {state=1, position=2850000}" })), { versao: 15 });
  assert.deepEqual(avisos, [[147, "Dark T1 E2 visto"]], "acabou antes do tempo da ficha");
});
