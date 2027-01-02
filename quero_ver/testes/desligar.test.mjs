/**
 * O timer que desliga a TV, pelo lado do servidor (desligar.js): o que ele oferece em cada TV, quando manda o celular desligá-la e o que
 * diz antes e depois.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { andamento } from "../publico/js/episodios.js";
import {
  DARK, DESLIGADA, DUNA, NA_HBO, NA_NETFLIX, NO_INICIO, QUARTO, SALA, SO_O_CONTROLE, UM_MINUTO, ajudante, ambiente, as, daLista, dono, episodios, foiVer, olhar, pedir, porNaLista, relogio, tocando, tocar,
} from "./sala_da_tv.mjs";

const O_TIMER = "Timer para desligar a TV";
const VERSAO = 21;
const ver = (minuto, tv, opcoes) => olhar(minuto, Array.isArray(tv) ? tv : [{ ...SALA, ...tv }], { versao: VERSAO, ...opcoes });
const NO_YOUTUBE = { ligada: true, app: "com.google.android.youtube.tv" };
const SEM_RESPOSTA = { erro: "sem resposta" };

const rotulosDe = (botoes) => botoes.map(({ rotulo }) => rotulo);
const botaoDe = ({ cartoes }, rotulo, lugar = 0) => cartoes[lugar].botoes.find((botao) => botao.rotulo === rotulo);
const aPagina = (resposta, lugar) => botaoDe(resposta, O_TIMER, lugar)?.escolher;
/** O que o cartão diz do timer que corre: a hora e o que dá para mudar. */
const comoCorre = ({ cartoes: [{ destaque, botoes }] }) => [destaque, rotulosDe(botoes.filter(({ toque }) => /^(mais|manter)-/.test(toque)))];
const noApp = async () => dono("GET", "ajudante");
const primeira = (resposta) => aPagina(resposta).opcoes[0].rotulo;
/** Ela abre a página do timer no cartão da TV e escolhe uma das opções. */
async function programar(minuto, tv, rotulo, opcoes) {
  const { toque } = aPagina(await ver(minuto, tv, opcoes)).opcoes.find((opcao) => opcao.rotulo.startsWith(rotulo));
  await tocar(minuto, toque);
}
const respondeu = (minuto, corpo) => {
  relogio(minuto);
  return ajudante("desligou", corpo);
};

/* Decisão do Rafael: README.md, o timer para desligar a TV. */
test("o cartão da TV ligada oferece o timer, e escolhida a espera, a TV se desliga na hora", async () => {
  const pagina = aPagina(await ver(0, NO_YOUTUBE));
  assert.equal(pagina.titulo, "Quando desligar a TV?");
  assert.match(pagina.texto, /^Quem desliga a TV é este celular/);
  assert.deepEqual(rotulosDe(pagina.opcoes), ["Em 15 minutos", "Em 30 minutos", "Em 45 minutos", "Em 1 hora", "Em 1 hora e meia", "Em 2 horas", "Agora"]);

  await programar(0, NO_YOUTUBE, "Em 30 minutos");
  const correndo = await ver(0.1, NO_YOUTUBE);
  assert.deepEqual(comoCorre(correndo), ["Desliga às 20h30.", ["Mais 15 min", "Não desligar"]]);
  assert.equal(aPagina(correndo), undefined);
  // O celular só desliga a TV se ficar acordado, também com a tela apagada.
  assert.deepEqual([correndo.espera, correndo.apagada, correndo.desligarTv], [60, undefined, undefined]);
  assert.deepEqual([correndo.fixo.titulo, correndo.fixo.botoes, correndo.fixo.abrir], [
    "TV da sala: desliga às 20h30", [["Mais 15 min", `mais-${SALA.tv}`], ["Não desligar", `manter-${SALA.tv}`]], "",
  ]);
  assert.equal(correndo.controle.texto, "Desliga às 20h30. No YouTube");

  const quase = await ver(29.5, NO_YOUTUBE);
  assert.deepEqual([quase.espera, quase.desligarTv], [30, undefined]);
  const naHora = await ver(30, NO_YOUTUBE);
  assert.deepEqual([naHora.desligarTv, naHora.espera, ...comoCorre(naHora), naHora.fixo.titulo, naHora.fixo.botoes], [{ tv: 0 }, 10, "Desligando…", [], "TV da sala: desligando", []]);
  await respondeu(30.1, { tv: SALA.tv, disse: "" });

  const desligada = await ver(30.2, DESLIGADA, { noAlto: { tv: SALA.tv, calou: false } });
  assert.deepEqual([desligada.cartoes[0].estado, desligada.cartoes[0].texto, desligada.cartoes[0].botoes], ["TV desligada.", "Desliguei às 20h30, como você pediu.", []]);
  assert.deepEqual([desligada.fixo, desligada.controle, desligada.espera, desligada.avisos], [null, null, null, []]);
  assert.equal((await ver(39, DESLIGADA)).cartoes[0].texto, "Desliguei às 20h30, como você pediu.");
  // Ligada de novo, o timer de antes não vale mais.
  const deNovo = await ver(40, NO_YOUTUBE);
  assert.deepEqual([deNovo.desligarTv, deNovo.cartoes[0].destaque], [undefined, undefined]);
  assert.ok(aPagina(deNovo));
  assert.equal((await ver(41, DESLIGADA)).cartoes[0].texto, "");
});

test("no dia seguinte, a TV desligada não fala mais do timer", async () => {
  await programar(0, NO_YOUTUBE, "Agora");
  await ver(0, NO_YOUTUBE);
  await ver(0.2, DESLIGADA);
  assert.equal((await ver(11 * 60, DESLIGADA)).cartoes[0].texto, "Desliguei às 20h, como você pediu.");
  assert.equal((await ver(13 * 60, DESLIGADA)).cartoes[0].texto, "");
});

test("sem a versão 21, com a TV desligada ou sem resposta, não há timer para oferecer", async () => {
  assert.equal(aPagina(await ver(0, NO_YOUTUBE, { versao: 20 })), undefined);
  assert.equal(aPagina(await ver(1, DESLIGADA)), undefined);
  assert.equal(aPagina(await ver(2, SEM_RESPOSTA)), undefined);
  // No menu dela, parada, dá para desligar.
  assert.ok(aPagina(await ver(3, NO_INICIO)));
});

test("a pessoa dá mais tempo, desiste ou desliga na hora, pelo cartão ou pelo aviso", async () => {
  await programar(0, NO_YOUTUBE, "Em 15 minutos");
  await tocar(5, `mais-${SALA.tv}`);
  assert.equal((await ver(5, NO_YOUTUBE)).cartoes[0].destaque, "Desliga às 20h30.");
  assert.equal((await ver(15, NO_YOUTUBE)).desligarTv, undefined);
  await tocar(16, `manter-${SALA.tv}`);
  const desistiu = await ver(16, NO_YOUTUBE);
  assert.deepEqual([desistiu.cartoes[0].destaque, desistiu.fixo, desistiu.apagada], [undefined, null, 300]);
  assert.equal((await ver(31, NO_YOUTUBE)).desligarTv, undefined);

  await programar(32, NO_YOUTUBE, "Agora");
  assert.deepEqual((await ver(32, NO_YOUTUBE)).desligarTv, { tv: 0 });
  // O Mais de um timer que já não existe não cria outro.
  await tocar(33, `mais-${QUARTO.tv}`);
  assert.equal((await ver(33, [{ ...QUARTO, ...NA_HBO }])).cartoes[0].destaque, undefined);
});

test("a TV que não atende é mandada desligar três vezes, e então ele desiste e diz, sem acordar ninguém", async () => {
  await programar(0, NO_YOUTUBE, "Agora");
  const pedidos = [];
  for (let segundo = 0; segundo <= 80; segundo += 10) if ((await ver(segundo / 60, NO_YOUTUBE)).desligarTv) pedidos.push(segundo);
  assert.deepEqual(pedidos, [0, 30, 60]);
  const { avisos, cartoes, fixo } = await ver(1.5, NO_YOUTUBE);
  assert.deepEqual([avisos.length, avisos[0].id, avisos[0].titulo, avisos[0].mudo, avisos[0].abrir], [1, `desligar-${SALA.tv}`, "TV da sala não desligou", true, ""]);
  assert.deepEqual([cartoes[0].destaque, fixo], [undefined, null]);
});

test("quem desliga a TV antes da hora não a encontra desligada depois, e a que sumiu da rede também sai do timer", async () => {
  await programar(0, NO_YOUTUBE, "Em 30 minutos");
  await ver(10, DESLIGADA);
  assert.equal((await ver(11, NO_YOUTUBE)).cartoes[0].destaque, undefined);

  await programar(11, NO_YOUTUBE, "Em 2 horas");
  // Uns minutos sem resposta podem ser só o Wi-Fi: o timer continua, sem correr atrás dela.
  const calada = await ver(20, SEM_RESPOSTA);
  assert.deepEqual([calada.espera, calada.fixo.titulo], [60, "TV da sala: desliga às 22h11"]);
  await ver(24, SEM_RESPOSTA);
  assert.equal((await ver(25, NO_YOUTUBE)).cartoes[0].destaque, "Desliga às 22h11.");
  await ver(40, SEM_RESPOSTA);
  assert.ok((await ver(45, SEM_RESPOSTA)).fixo, "a conta recomeça a cada vez que ela responde");
  const sumiu = await ver(50, SEM_RESPOSTA);
  assert.deepEqual([sumiu.fixo, sumiu.espera, sumiu.avisos], [null, null, []], "foi a pessoa que a desligou");
  assert.equal((await ver(51, NO_YOUTUBE)).cartoes[0].destaque, undefined);
});

test("com o celular fora do Wi-Fi da TV, ele cancela o timer e diz por quê", async () => {
  await programar(0, NO_YOUTUBE, "Em 1 hora");
  await ver(5, { erro: "outro-wifi" });
  assert.deepEqual((await ver(14, { erro: "sem-wifi" })).avisos, []);
  const [aviso, ...outros] = (await ver(15, { erro: "sem-wifi" })).avisos;
  assert.deepEqual([aviso.titulo, aviso.mudo, outros], ["TV da sala: timer cancelado", true, []]);
  assert.equal((await ver(60, NO_YOUTUBE)).desligarTv, undefined);
});

test("a TV que some da rede ao desligar foi desligada, a não ser que o pedido nem tenha chegado a ela", async () => {
  const noFire = [{ ...QUARTO, ...NA_HBO }];
  const calado = [{ ...QUARTO, ...SEM_RESPOSTA }];
  await programar(0, noFire, "Agora");
  await ver(0, noFire);
  await respondeu(0.1, { tv: QUARTO.tv, disse: "Asleep" });
  for (const minuto of [0.2, 5, 20]) {
    const [{ estado, texto, longe }] = (await ver(minuto, calado)).cartoes;
    assert.deepEqual([estado, texto, longe], ["Fire TV desligado.", "Desliguei às 20h, como você pediu.", undefined], `no minuto ${minuto}`);
  }
  // Longe dali, ela volta para as outras TVs da pessoa.
  assert.equal((await ver(30, [{ ...QUARTO, erro: "outro-wifi" }])).cartoes[0].longe, true);

  await programar(60, NO_YOUTUBE, "Agora");
  await ver(60, NO_YOUTUBE);
  await respondeu(60.1, { tv: SALA.tv, erro: "java.net.SocketTimeoutException" });
  const semOPedido = await ver(60.2, SEM_RESPOSTA);
  assert.deepEqual([semOPedido.cartoes[0].texto, semOPedido.espera], ["", 60], "com a hora já passada, ele não corre atrás dela");
  assert.deepEqual((await ver(61, NO_YOUTUBE)).desligarTv, { tv: 0 }, "ela voltou ligada, e ele pede de novo");
  // Fora do Wi-Fi, o celular não sabe como ela ficou.
  assert.equal((await ver(61.2, { erro: "sem-wifi" })).cartoes[0].texto, "");
  assert.deepEqual((await ver(62, NO_YOUTUBE)).desligarTv, { tv: 0 });
  assert.equal((await ver(62.2, SEM_RESPOSTA)).cartoes[0].texto, "Desliguei às 21h02, como você pediu.", "este pedido chegou a ela");
});

test("o que a TV responde ao desligar fica guardado, e só o ajudante ligado pode contar", async () => {
  for (const corpo of [{ tv: SALA.tv, disse: "mWakefulness=Asleep" }, { tv: QUARTO.tv, erro: "caiu" }]) assert.equal((await respondeu(0, corpo)).status, 200);
  const { results } = await ambiente.BANCO.prepare("SELECT app, dados FROM leituras ORDER BY app").all();
  assert.deepEqual(results.map(({ app, dados }) => [app, JSON.parse(dados).disse]), [["desligar de TV da sala", "mWakefulness=Asleep"], ["desligar de TV do quarto", "caiu"]]);
  assert.equal((await pedir("POST", "ajudante/desligou", { tv: SALA.tv, disse: "" })).status, 401);
});

test("no Fire TV, ele diz o que falta para a TV apagar junto, e, quando sabe, que ela vai ficar acesa", async () => {
  const noFire = (cec) => [{ ...QUARTO, ...NA_HBO, cru: `{"forca":"Awake","cec":"${cec}"}` }];
  const pagina = aPagina(await ver(0, noFire("1")));
  assert.match(pagina.texto, /a TV apaga junto se o HDMI-CEC estiver ligado nos dois/);
  const { escolher: passos } = pagina.opcoes.at(-1);
  assert.deepEqual([pagina.opcoes.at(-1).rotulo, passos.titulo, passos.opcoes], ["Como ligar o HDMI-CEC", "Para a TV apagar junto", []]);
  assert.match(passos.texto, /\n\n1\. No Fire TV, abra \*Configurações\*/);
  assert.match(aPagina(await ver(1, noFire("0"))).texto, /a TV fica acesa: o HDMI-CEC dele está desligado/);
  assert.match(aPagina(await ver(2, noFire("null"))).texto, /a TV apaga junto se/);

  await programar(3, noFire("1"), "Agora");
  await ver(3, noFire("1"));
  const [cartao] = (await ver(3.2, [{ ...QUARTO, ligada: false, cru: '{"forca":"Asleep","cec":"1"}' }])).cartoes;
  assert.deepEqual([cartao.estado, cartao.texto, cartao.botoes], ["Fire TV conectado, em espera.", "Desliguei às 20h03, como você pediu.", [{ rotulo: "A TV continuou acesa?", escolher: passos }]]);
});

test("quando acabar o filme: a TV desliga no fim dele, ele fica visto, e o aviso chega sem som", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  const naTv = (minuto, resto) => tocando(NA_HBO, "Duna", minuto, 155, resto);
  const opcoes = aPagina(await ver(1, naTv(1), { sessao: 0 })).opcoes;
  assert.equal(opcoes[0].rotulo, "Quando acabar o filme");
  await tocar(1, opcoes[0].toque);
  const correndo = await ver(1, naTv(1), { sessao: 0 });
  assert.deepEqual(comoCorre(correndo), ["Desliga quando acabar o filme.", ["Não desligar"]]);
  assert.equal((await noApp()).naTv.texto, "1 min de 2h35. Marco sozinho quando acabar. Desliga quando acabar o filme.");
  assert.deepEqual([correndo.fixo.titulo, correndo.controle.texto, correndo.espera], ["TV da sala: desliga quando acabar o filme", "Desliga quando acabar o filme. TV da sala, na HBO Max", 20]);
  for (let minuto = 20; minuto <= 140; minuto += 20) assert.equal((await ver(minuto, naTv(minuto), { sessao: 0 })).desligarTv, undefined);
  // A pausa, por mais perto do fim que seja, não é ele.
  const nosCreditos = await ver(154, naTv(154, { tocando: false }), { sessao: 0 });
  assert.deepEqual([nosCreditos.desligarTv, nosCreditos.espera], [undefined, 10]);

  const fim = await ver(155, naTv(155), { sessao: 0 });
  assert.deepEqual([fim.desligarTv, fim.cartoes[0].destaque], [{ tv: 0 }, "Desligando…"]);
  assert.deepEqual(fim.avisos.map(({ titulo, mudo }) => [titulo, mudo]), [["Duna foi para Já vi", true]]);
  assert.equal((await daLista(DUNA)).estado, "visto");
  assert.equal((await ver(155.2, DESLIGADA, { sessao: 0 })).cartoes[0].texto, "Desliguei às 22h35, como você pediu.");
});

test("quem sai do filme nos créditos, para outro aplicativo, ainda está usando a TV: ela não desliga", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  const naTv = (minuto) => tocando(NA_HBO, "Duna", minuto, 155);
  await programar(1, naTv(1), "Quando acabar o filme", { sessao: 0 });
  for (let minuto = 20; minuto <= 140; minuto += 20) await ver(minuto, naTv(minuto), { sessao: 0 });
  const ditos = [];
  for (const minuto of [141, 142, 143, 144]) {
    const { avisos, desligarTv } = await ver(minuto, tocando(NO_YOUTUBE, "Receita de bolo", 1, 20), { sessao: 0 });
    assert.equal(desligarTv, undefined, `no minuto ${minuto}`);
    ditos.push(...avisos.map(({ titulo }) => titulo));
  }
  assert.deepEqual(ditos, ["Duna foi para Já vi"]);
  assert.equal((await ver(145, NO_YOUTUBE)).cartoes[0].destaque, undefined);
});

test("quando acabar este episódio: o streaming emenda o seguinte, e a TV desliga sem contar nada dele", async () => {
  await porNaLista(DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2], [2, 1]) });
  // A TV vista pela depuração não diz de quanto é o vídeo.
  const naTv = (minuto, episodio = 1) => ({ ...NA_NETFLIX, depurou: true, titulo: "Dark", temporada: 1, episodio, tocando: true, posicao: Math.round(minuto * UM_MINUTO) });
  await programar(1, naTv(1), "Quando acabar este episódio", { sessao: 0 });
  for (let minuto = 10; minuto <= 50; minuto += 10) assert.equal((await ver(minuto, naTv(minuto), { sessao: 0 })).desligarTv, undefined);
  const emendou = await ver(50.5, naTv(0.2, 2), { sessao: 0 });
  assert.deepEqual([emendou.desligarTv, emendou.avisos.map(({ titulo }) => titulo)], [{ tv: 0 }, ["Dark T1 E1 visto"]]);
  await ver(50.7, DESLIGADA, { sessao: 0 });
  assert.equal(andamento(await daLista(DARK)).vistos, 1);
});

const item = (t, temporada, episodio) => ({
  id: t.id, temporada, episodio, ms: t.duracao * UM_MINUTO, nome: `${t.titulo} T${temporada} E${episodio}`, servico: t.onde.assinatura[0], link: `https://exemplo.invalid/${episodio}/pagina`, video: `https://exemplo.invalid/${episodio}`,
});

test("no sorteio automático, este vira o último: nada entra depois dele, e, quem desiste, segue com a fila", async () => {
  await porNaLista(DARK);
  await dono("PUT", "mistura", { em: as(0), topico: "", fila: [item(DARK, 1, 1), item(DARK, 1, 2)] });
  const naTv = (minuto, resto) => tocando({ ...NA_NETFLIX, depurou: true }, "Dark", minuto, 50, resto);
  await ver(0, { ...NO_INICIO, depurou: true }, { sessao: 0 });
  await programar(1, naTv(1), "Quando acabar este episódio", { sessao: 0 });
  const ultimo = await ver(2, naTv(2), { sessao: 0 });
  assert.deepEqual([ultimo.cartoes[0].texto, ultimo.controle.texto], ["2 min de 50 min.", "Desliga quando acabar este episódio. TV da sala, na Netflix"]);
  await tocar(3, `manter-${SALA.tv}`);
  assert.equal((await ver(3, naTv(3), { sessao: 0 })).cartoes[0].texto, "3 min de 50 min. Depois: Dark T1 E2.");

  await programar(4, naTv(4), "Quando acabar este episódio", { sessao: 0 });
  await ver(30, naTv(30), { sessao: 0 });
  const fim = await ver(50, naTv(50), { sessao: 0 });
  assert.deepEqual([fim.desligarTv, fim.abrirNaTv], [{ tv: 0 }, null]);
  const depois = await ver(50.2, DESLIGADA, { sessao: 0 });
  assert.deepEqual([depois.abrirNaTv, depois.espera, depois.fixo], [null, null, null]);
  assert.equal((await noApp()).naTv, null, "o app não diz que ele continua");
});

test("a TV que só tem o relógio não sabe quando o episódio acaba: a opção é a hora em que ele deve acabar", async () => {
  await foiVer(DARK, { partes: episodios([1, 1]) });
  await ver(0, SO_O_CONTROLE, { sessao: 0 });
  await ver(10, SO_O_CONTROLE, { sessao: 0 });
  const [opcao] = aPagina(await ver(10, SO_O_CONTROLE, { sessao: 0 })).opcoes;
  assert.equal(opcao.rotulo, "Quando o episódio deve acabar, às 20h51");
  await tocar(10, opcao.toque);
  assert.equal((await ver(10.5, SO_O_CONTROLE, { sessao: 0 })).cartoes[0].destaque, "Desliga às 20h51.");
  assert.deepEqual((await ver(51, SO_O_CONTROLE, { sessao: 0 })).desligarTv, { tv: 0 });
});

test("no Fire TV, o aplicativo que conta só se toca também diz do fim; o que não conta nada, só a hora dele", async () => {
  await foiVer(DARK, { partes: episodios([1, 1]) });
  const tocaNele = [{ ...QUARTO, ...NA_NETFLIX, tocando: true }];
  await ver(0, tocaNele, { sessao: 0 });
  assert.equal(primeira(await ver(1, tocaNele, { sessao: 0 })), "Quando acabar este episódio");

  await foiVer(DUNA, { em: 2 });
  const mudo = [{ ...QUARTO, ...NA_HBO }];
  for (const minuto of [2, 5, 8]) await ver(minuto, mudo, { sessao: 2 });
  assert.equal(primeira(await ver(11, mudo, { sessao: 2 })), "Quando o filme deve acabar, às 22h38");
});

test("no sorteio automático da TV que só tem o relógio, a hora em que o último deve acabar já vale como o fim", async () => {
  await porNaLista(DARK);
  await dono("PUT", "mistura", { em: as(0), topico: "", fila: [item(DARK, 1, 1), item(DARK, 1, 2)] });
  await ver(0, NO_INICIO, { sessao: 0 });
  for (let minuto = 1; minuto <= 41; minuto += 10) await ver(minuto, SO_O_CONTROLE, { sessao: 0 });
  // Com ele já no fim, e a pergunta se acabou, não há hora para oferecer.
  const noFim = await ver(56, SO_O_CONTROLE, { sessao: 0 });
  assert.deepEqual([noFim.desligarTv, primeira(noFim)], [undefined, "Em 15 minutos"]);
  await tocar(57, `desligar-fim-${SALA.tv}`);
  assert.deepEqual((await ver(57, SO_O_CONTROLE, { sessao: 0 })).desligarTv, { tv: 0 });
});

test("só o que passa agora, com certeza, tem um fim para oferecer, e quem para de ver larga o timer do fim", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  const naTv = (minuto) => tocando(NA_HBO, "Duna", minuto, 155);
  assert.equal(primeira(await ver(1, naTv(1), { sessao: 0 })), "Quando acabar o filme");
  assert.equal(primeira(await ver(2, tocando(NO_YOUTUBE, "Receita de bolo", 1, 20), { sessao: 0 })), "Em 15 minutos");

  await programar(3, naTv(2), "Quando acabar o filme", { sessao: 0 });
  await dono("PUT", "vendo", { t: null, id: DUNA.id });
  const parou = await ver(4, naTv(3), { sessao: 0 });
  assert.deepEqual([parou.cartoes[0].destaque, parou.desligarTv, primeira(parou)], [undefined, undefined, "Em 15 minutos"]);
});

test("o episódio que já foi marcado, com a pessoa de volta aos créditos dele, não tem fim para oferecer", async () => {
  await porNaLista(DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2]) });
  const naTv = (minuto) => tocando(NA_NETFLIX, "Dark", minuto, 50, { temporada: 1, episodio: 1 });
  for (let minuto = 1; minuto <= 45; minuto += 11) await ver(minuto, naTv(minuto), { sessao: 0 });
  for (const minuto of [46, 47, 48, 49]) await ver(minuto, NO_INICIO, { sessao: 0 });
  assert.equal(andamento(await daLista(DARK)).vistos, 1);
  const deVolta = await ver(50, naTv(46), { sessao: 0 });
  assert.deepEqual([deVolta.cartoes[0].vendo, primeira(deVolta)], ["Dark T1 E1", "Em 15 minutos"]);
});

test("cada TV tem o seu timer: o de uma não mexe no que se vê na outra", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  const asDuas = (minuto, sala = tocando(NA_HBO, "Duna", minuto, 155)) => [{ ...SALA, ...sala }, { ...QUARTO, ...NO_YOUTUBE }];
  await ver(1, asDuas(1), { sessao: 0 });
  await tocar(1, `desligar-fim-${SALA.tv}`);
  await tocar(1, `desligar-30-${QUARTO.tv}`);
  for (const minuto of [10, 20, 30]) await ver(minuto, asDuas(minuto), { sessao: 0 });
  assert.deepEqual((await ver(31, asDuas(31), { sessao: 0 })).desligarTv, { tv: 1 });
  const semOQuarto = (minuto) => [asDuas(minuto)[0], { ...QUARTO, ...DESLIGADA }];
  const depois = await ver(31.2, semOQuarto(31.2), { sessao: 0 });
  assert.deepEqual(depois.cartoes.map(({ destaque, texto }) => [destaque, texto]), [["Desliga quando acabar o filme.", "31 min de 2h35. Marco sozinho quando acabar."], [undefined, "Desliguei às 20h31, como você pediu."]]);

  // O filme acaba numa, e a outra, de novo com a hora dela, continua.
  await ver(40, asDuas(40), { sessao: 0 });
  await tocar(40, `desligar-240-${QUARTO.tv}`);
  for (let minuto = 60; minuto <= 140; minuto += 20) await ver(minuto, asDuas(minuto), { sessao: 0 });
  const fim = await ver(155, asDuas(155), { sessao: 0 });
  assert.deepEqual([fim.desligarTv, fim.cartoes[1].destaque], [{ tv: 0 }, "Desliga à 0h40."]);
});

test("a TV que o timer desliga não encerra o que se vê em outra, mesmo na que não diz o nome do que passa", async () => {
  await foiVer(DARK, { partes: episodios([1, 1]) });
  const noQuarto = (tv) => [{ ...SALA, ...SO_O_CONTROLE }, { ...QUARTO, ...tv }];
  for (const minuto of [0, 5]) await ver(minuto, noQuarto(NO_YOUTUBE), { sessao: 0 });
  await tocar(5, `desligar-0-${QUARTO.tv}`);
  assert.deepEqual((await ver(5, noQuarto(NO_YOUTUBE), { sessao: 0 })).desligarTv, { tv: 1 });
  const depois = await ver(5.2, noQuarto(DESLIGADA), { sessao: 0 });
  assert.deepEqual(depois.cartoes.map(({ vendo, texto }) => vendo || texto), ["Dark T1 E1", "Desliguei às 20h05, como você pediu."]);
});

test("quem passa a ver algo em outra TV larga o timer do fim da primeira", async () => {
  await porNaLista(DUNA, DARK);
  await foiVer(DUNA);
  await programar(1, tocando(NA_HBO, "Duna", 1, 155), "Quando acabar o filme", { sessao: 0 });
  await foiVer(DARK, { em: 2, partes: episodios([1, 1]) });
  const noQuarto = { ...QUARTO, ...tocando(NA_NETFLIX, "Dark", 1, 50, { temporada: 1, episodio: 1 }) };
  await ver(3, [{ ...SALA, ...NO_INICIO }, noQuarto], { sessao: 2 });
  const { cartoes } = await ver(4, [{ ...SALA, ...NO_INICIO }, noQuarto], { sessao: 2 });
  assert.deepEqual(cartoes.map(({ vendo, destaque }) => [vendo, destaque]), [["", undefined], ["Dark T1 E1", undefined]]);
});

test("o timer do fim de uma TV que saiu da lista não cala os avisos das outras, e em 6 horas não vale mais", async () => {
  await porNaLista(DUNA, DARK);
  await foiVer(DUNA);
  await programar(1, tocando(NA_HBO, "Duna", 1, 155), "Quando acabar o filme", { sessao: 0 });
  // A chave da TV da sala foi desligada no ajudante. Na outra, ele marca o que ela viu, e o aviso toca.
  await foiVer(DARK, { em: 3, partes: episodios([1, 1]) });
  const noQuarto = (tv) => [{ ...QUARTO, ...tv }];
  for (let visto = 1; visto < 50; visto += 8) await ver(3 + visto, noQuarto(tocando(NA_NETFLIX, "Dark", visto, 50, { temporada: 1, episodio: 1 })), { sessao: 3 });
  const ditos = [];
  for (let minuto = 53; minuto < 57; minuto += 1) ditos.push(...(await ver(minuto, noQuarto(NO_INICIO), { sessao: 3 })).avisos);
  assert.deepEqual(ditos.map(({ titulo, mudo }) => [titulo, mudo]), [["Dark T1 E1 visto", undefined]]);

  const SEIS_HORAS = 6 * 60;
  await foiVer(DUNA, { em: SEIS_HORAS + 2 });
  const outraVez = await ver(SEIS_HORAS + 3, tocando(NA_HBO, "Duna", 1, 155), { sessao: SEIS_HORAS + 2 });
  assert.equal(outraVez.cartoes[0].destaque, undefined);
});

test("o timer no meio do filme: a pessoa parou ali, e ninguém fica esperando a TV voltar", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  const naTv = (minuto) => tocando(NA_HBO, "Duna", minuto, 155);
  await programar(1, naTv(1), "Em 30 minutos", { sessao: 0 });
  for (let minuto = 10; minuto <= 31; minuto += 7) await ver(minuto, naTv(minuto), { sessao: 0 });
  const apagou = await ver(31.2, DESLIGADA, { sessao: 0 });
  assert.deepEqual([apagou.avisos, apagou.fixo, apagou.espera, apagou.cartoes[0].texto], [[], null, null, "Desliguei às 20h31, como você pediu."]);
  const { naTv: agora, parou } = await noApp();
  assert.deepEqual([agora, Math.round(parou[DUNA.id].visto / UM_MINUTO)], [null, 31]);
});

test("o celular que dormiu passa da hora e ainda desliga a TV, mas não horas depois; com duas, uma de cada vez", async () => {
  await programar(0, NO_YOUTUBE, "Em 15 minutos");
  assert.deepEqual((await ver(44, NO_YOUTUBE)).desligarTv, { tv: 0 });
  await ver(44.2, DESLIGADA);
  await programar(60, NO_YOUTUBE, "Em 15 minutos");
  const tarde = await ver(106, NO_YOUTUBE);
  assert.deepEqual([tarde.desligarTv, tarde.cartoes[0].destaque], [undefined, undefined]);

  const asDuas = [{ ...SALA, ...NO_YOUTUBE }, { ...QUARTO, ...NA_HBO }];
  await tocar(200, `desligar-0-${SALA.tv}`);
  await tocar(200, `desligar-0-${QUARTO.tv}`);
  const [uma, outra] = [await ver(200, asDuas), await ver(200.02, asDuas)];
  assert.deepEqual([uma.desligarTv, uma.espera, outra.desligarTv], [{ tv: 0 }, 1, { tv: 1 }]);
});

test("com outro aviso da pessoa no celular, ele diz a hora ali mesmo", async () => {
  await porNaLista(DUNA);
  const duvida = (minuto) => tocando(NA_HBO, "Duna", 10 + minuto, 120);
  // Do que ele só acha que é, não há fim para oferecer.
  await ver(0, duvida(0));
  assert.equal(primeira(await ver(0.2, duvida(0.2))), "Em 15 minutos");
  await programar(0.3, duvida(0.3), "Em 1 hora");
  const { fixo } = await ver(1, duvida(1));
  assert.deepEqual([fixo.titulo, fixo.botoes.map(([rotulo]) => rotulo)], ["Duna na TV?", ["Sou eu", "Não sou eu"]]);
  assert.match(fixo.texto, / Desliga às 21h\.$/);
  // A TV que não respondeu uma vez pode ter só perdido o pedido: os dois ficam no celular como estavam.
  assert.equal((await ver(2, SEM_RESPOSTA, { noAlto: { tv: SALA.tv, calou: false } })).fixo, undefined);
});
