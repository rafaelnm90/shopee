/** O ajudante que olha a TV, pelo lado do servidor: o que ele soma, o que marca sozinho e quando deixa a pergunta para o celular. */

import assert from "node:assert/strict";
import { test } from "node:test";
import { andamento } from "../publico/js/episodios.js";
import { montar } from "../servidor/index.js";
import { SENHA } from "./celular.mjs";
import {
  APP, DARK, DESLIGADA, DUNA, HBO, NA_HBO, NA_NETFLIX, NETFLIX, NO_INICIO, OITO, PELO_RELOGIO, QUARTO, SALA, UM_MINUTO, acaoDe, acompanhar, ajudante, ambiente, as, celular, daLista, dono,
  episodios, foiVer, ligado, olhar, passeDoDono, pedir, perguntas, porNaLista, relogio, servidor, tocando, tocar,
} from "./sala_da_tv.mjs";

/** Depois do nome da TV que ele achou, o que a pessoa faz para começar. */
const COM_O_CONTROLE = "está ligada. Entre na HBO Max com o controle e ponha o filme: eu conto e marco sozinho.";
/** Os sinais das TVs na tela do ajudante. Decisão do Rafael: README.md, as cores da bolinha. */
const [VERDE, AMARELO, VERMELHO, CINZA] = ["#5ff2a6", "#ffe04a", "#ff4d4d", "#bdb8f0"];
/** O que o cartão diz do que passa na TV e a pessoa não pôs na lista. */
const FORA_DA_LISTA = "Não achei este nome na sua lista, então não conto nem marco nada.";

test("liga pelo convite, que vale uma vez e por 15 minutos; só ele conta o que a TV mostra, e a senha nova o desliga", async () => {
  assert.deepEqual((await dono("GET", "ajudante")).ligados, [{ nome: "Celular da Ana", tv: "", tipo: "", versao: 0, desde: OITO, noticia: 0, abre: false, abreUm: false }]);
  const { convite } = await dono("POST", "ajudante/convite");
  assert.equal((await pedir("POST", "ajudante/ligar", { convite: "outro", nome: "x" })).status, 403);
  assert.equal((await pedir("POST", "ajudante/ligar", { convite })).status, 200);
  assert.equal((await pedir("POST", "ajudante/ligar", { convite })).status, 403, "o convite já foi usado");
  const { convite: velho } = await dono("POST", "ajudante/convite");
  relogio(16);
  assert.equal((await pedir("POST", "ajudante/ligar", { convite: velho })).status, 403);
  for (const semPasse of [{}, { authorization: `Bearer ${"0".repeat(64)}` }, { cookie: passeDoDono }]) for (const caminho of ["olhou", "tocou", "procurou", "abriu", "sair"]) assert.equal((await pedir("POST", `ajudante/${caminho}`, { olhadas: [] }, semPasse)).status, 401, caminho);
  for (const caminho of ["ajudante", "ajudante/aplicativo"]) assert.equal((await pedir("GET", caminho)).status, 401);

  await olhar(20, NO_INICIO);
  assert.deepEqual((await dono("GET", "ajudante")).ligados[0], { nome: "Celular da Ana", tv: "TV da sala", tipo: "google", versao: 3, desde: OITO, noticia: OITO + 20 * UM_MINUTO, abre: true, abreUm: true });
  for (const torto of [{}, { olhadas: [] }, { olhadas: [{ em: "agora" }] }, { sessao: "ontem", olhadas: [{ em: 1 }] }]) assert.equal((await ajudante("olhou", torto)).status, 400);
  assert.equal((await pedir("POST", "senha", { atual: SENHA, nova: "outra senha" }, { cookie: "" })).status, 401);
  await dono("POST", "senha", { atual: SENHA, nova: "outra senha" });
  assert.equal((await ajudante("olhou", { olhadas: [{ em: 1 }] })).status, 401);
});

test("desliga um pelo app ou no próprio aplicativo; quem se liga de novo não fica repetido", async () => {
  const outro = await ligado("Celular do Bruno", 1);
  assert.deepEqual((await dono("GET", "ajudante")).ligados.map((a) => a.nome), ["Celular da Ana", "Celular do Bruno"]);
  await dono("POST", "ajudante/desligar", { desde: OITO });
  assert.equal((await ajudante("olhou", { olhadas: [{ em: 1 }] })).status, 401);
  assert.equal((await outro("olhou", { olhadas: [{ em: 1 }] })).status, 200);

  relogio(2);
  const { convite } = await dono("POST", "ajudante/convite");
  assert.equal((await outro("ligar", { convite: "outro", nome: "Celular do Bruno" })).status, 403);
  assert.equal((await outro("olhou", { olhadas: [{ em: 1 }] })).status, 200, "o convite que não vale não desliga quem já estava ligado");
  const { passe } = (await outro("ligar", { convite, nome: "Celular do Bruno" })).dados;
  assert.deepEqual((await dono("GET", "ajudante")).ligados.map((a) => a.desde), [OITO + 2 * UM_MINUTO]);
  assert.equal((await pedir("POST", "ajudante/sair", {}, { authorization: `Bearer ${passe}` })).status, 200);
  assert.deepEqual((await dono("GET", "ajudante")).ligados, []);
});

test("o celular baixa o aplicativo daqui, e o app sabe qual é a versão dele", async () => {
  const baixar = async (deQuem) => deQuem.fetch(new Request(`${APP}/api/ajudante/aplicativo`, { headers: { cookie: passeDoDono } }), ambiente);
  const resposta = await baixar(servidor);
  assert.deepEqual([resposta.status, resposta.headers.get("content-type"), await resposta.text()], [200, "application/vnd.android.package-archive", "o aplicativo"]);
  assert.match(resposta.headers.get("content-disposition"), /^attachment; filename="[\w-]+\.apk"$/);
  assert.equal((await dono("GET", "ajudante")).versao, 3);
  assert.equal((await baixar(montar({}))).status, 404);
});

test("o ajudante busca aqui a versão nova dele, com o próprio passe, e nada vem quando a que ele tem é a última", async () => {
  const { convite } = await dono("POST", "ajudante/convite");
  const { passe } = (await pedir("POST", "ajudante/ligar", { convite, nome: "Celular da Ana" })).dados;
  const buscar = async (tem, cabecalhos = { authorization: `Bearer ${passe}` }, deQuem = servidor) => deQuem.fetch(new Request(`${APP}/api/ajudante/novo?tem=${tem}`, { headers: cabecalhos }), ambiente);
  const nova = await buscar(2);
  assert.deepEqual([nova.status, nova.headers.get("x-versao"), await nova.text()], [200, "3", "o aplicativo"]);
  for (const tem of [3, 4]) assert.equal((await buscar(tem)).status, 204, `quem tem a ${tem}`);
  assert.equal((await buscar(2, undefined, montar({}))).status, 204, "sem o aplicativo no servidor, não há versão nova");
  for (const semPasse of [{}, { authorization: `Bearer ${"0".repeat(64)}` }, { cookie: passeDoDono }]) assert.equal((await buscar(2, semPasse)).status, 401);
});

test("no filme, conta o tempo em que a TV fica no streaming certo e marca sozinho quando ele acaba", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  const { cartoes, nenhuma, tvs, naTv, ...inicio } = await olhar(0, NO_INICIO, { sessao: 0 });
  assert.deepEqual(inicio, {
    fixo: { titulo: "Duna", texto: `TV da sala ${COM_O_CONTROLE}`, botoes: [["Parar", "parar"]], abrir: "#t-filme-438631" },
    avisos: [], espera: 10, dormir: 900, abrirNaTv: null,
  });
  await acompanhar(1, 4, NO_INICIO);
  assert.equal((await olhar(5, NA_HBO)).fixo.texto, `Começou agora. ${PELO_RELOGIO}`);
  assert.equal((await acompanhar(6, 50, NA_HBO)).fixo.texto, `45 min de 2h35. ${PELO_RELOGIO}`);
  assert.deepEqual((await dono("GET", "ajudante")).naTv, { id: DUNA.id, titulo: "Duna", episodio: "", onde: null, nela: true, comecou: true, chamando: false, texto: `45 min de 2h35. ${PELO_RELOGIO}`, daVez: null, duvida: null, negar: null, aberto: null, mistura: null });
  assert.equal((await daLista(DUNA)).estado, "quero");

  const fim = await acompanhar(51, 160, NA_HBO);
  assert.deepEqual(fim.avisos, [[160, "Duna foi para Já vi"]]);
  assert.deepEqual([fim.fixo, fim.espera, fim.dormir], [null, null, 900]);
  const visto = await daLista(DUNA);
  assert.deepEqual([visto.estado, visto.vistoEm, visto.duracao], ["visto", OITO + 160 * UM_MINUTO, 155]);
  assert.equal((await dono("GET", `ajudante?em=${OITO}`)).situacao, "acabou");
  assert.deepEqual((await acompanhar(161, 190, NA_HBO)).avisos, [], "marcado, não conta outra vez");
});

test("quem sai do streaming ou desliga a TV quando só falta o fim já viu; a pausa e uma olhada sem resposta não dizem que saiu", async () => {
  const viuAte = async (em, minutos) => {
    await foiVer({ ...DUNA, id: `filme-${em}` }, { em });
    assert.deepEqual((await acompanhar(em, em + minutos, NA_HBO, { sessao: em })).avisos, []);
    return em + minutos + 1;
  };
  let saiu = await viuAte(0, 130);
  assert.deepEqual((await acompanhar(saiu, saiu + 5, NO_INICIO)).avisos, [[saiu + 2, "Duna foi para Já vi"]]);
  // A LG desligada só deixa de responder.
  saiu = await viuAte(1000, 130);
  assert.deepEqual((await acompanhar(saiu, saiu + 5, { erro: "sem resposta" })).avisos, [[saiu + 2, "Duna foi para Já vi"]]);

  saiu = await viuAte(2000, 130);
  assert.equal((await acompanhar(saiu, saiu + 1, { erro: "sem resposta" })).avisos.length, 0);
  assert.equal((await olhar(saiu + 2, NA_HBO)).fixo.texto, `2h13 de 2h35. ${PELO_RELOGIO}`);
  // Quem dormiu com o filme em pausa nos créditos também viu.
  const pausa = await acompanhar(saiu + 3, saiu + 43, { ...NA_HBO, tocando: false });
  assert.deepEqual([pausa.avisos, pausa.fixo], [[[saiu + 43, "Duna foi para Já vi"]], null]);

  // Parou perto do fim e continua no outro dia: não vale antes de ela voltar ao filme.
  saiu = await viuAte(3000, 130);
  await ajudante("tocou", { acao: "parar" });
  await foiVer({ ...DUNA, id: "filme-3000" }, { em: 4000 });
  assert.deepEqual((await acompanhar(4000, 4061, NO_INICIO, { sessao: 4000 })).avisos, [[4061, "Duna parou em 2h10"]]);
  await foiVer({ ...DUNA, id: "filme-3000" }, { em: 5000 });
  assert.deepEqual((await acompanhar(5000, 5010, NO_INICIO, { sessao: 5000 })).avisos, []);
  assert.deepEqual((await acompanhar(5011, 5040, NA_HBO)).avisos, [[5036, "Duna foi para Já vi"]]);
});

test("outro streaming, a pausa e a TV desligada não contam; a que só não respondeu conta quando volta", async () => {
  await foiVer(DUNA);
  await acompanhar(0, 30, NA_HBO, { sessao: 0 });
  assert.equal((await acompanhar(31, 40, NA_NETFLIX)).fixo.texto, "Parado em 31 min. Volto a contar quando a TV estiver na HBO Max.");
  assert.equal((await acompanhar(41, 50, { ...NA_HBO, tocando: false })).fixo.texto, "Em pausa, em 31 min. Volto a contar quando você der o play.");
  await acompanhar(51, 55, { ligada: false });
  await olhar(56, NA_HBO);
  assert.equal((await olhar(57, { erro: "sem resposta" })).fixo.texto, `31 min de 2h35. ${PELO_RELOGIO}`);
  await acompanhar(58, 59, { erro: "sem resposta" });
  assert.equal((await olhar(60, NA_HBO)).fixo.texto, `35 min de 2h35. ${PELO_RELOGIO}`);
  assert.equal((await acompanhar(61, 67, { erro: "sem resposta" })).fixo.texto, "TV desligada. Você parou em 35 min, e eu continuo daí quando ela ligar.");
  assert.equal((await olhar(68, NA_HBO)).fixo.texto, `35 min de 2h35. ${PELO_RELOGIO}`, "de tanto tempo sem ver a TV, não se sabe o que ela mostrou");
});

/* Decisão do Rafael: README.md, a TV desligada. */
test("a TV que para de responder foi desligada: o celular confere logo, e o aviso, a tela do ajudante e o app dizem onde ela parou", async () => {
  await porNaLista(DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2], [2, 1]) });
  await acompanhar(0, 60, NA_NETFLIX, { sessao: 0 });
  const CALADA = { erro: "sem resposta" };
  const doApp = async () => {
    const { naTv, parou } = await dono("GET", "ajudante");
    return [naTv && [naTv.nela, naTv.texto], parou[DARK.id]];
  };
  const contando = [[true, `10 min de 50 min. ${PELO_RELOGIO}`], undefined];
  assert.deepEqual(await doApp(), contando, "o que está na TV ainda não parou");

  const { espera, fixo } = await olhar(61, CALADA);
  assert.deepEqual([espera, fixo.titulo, await doApp()], [15, "Dark T1 E2 na TV", contando], "uma vez só pode ser o Wi-Fi");
  assert.equal((await olhar(61, CALADA)).espera, 15, "a mesma olhada, de novo: a resposta não tinha chegado ao celular");
  const desligou = await olhar(61.3, CALADA);
  const frase = "TV desligada. Você parou em 10 min, e eu continuo daí quando ela ligar.";
  assert.deepEqual([desligou.espera, desligou.fixo.titulo, desligou.fixo.texto], [60, "Dark T1 E2", frase]);
  assert.deepEqual(desligou.cartoes, [{ ativa: false, cor: VERMELHO, estado: "TV desligada.", vendo: "", foi: null, texto: "Você parou Dark T1 E2 em 10 min.", botoes: [] }]);
  assert.deepEqual(await doApp(), [[false, frase], { temporada: 1, episodio: 2, ms: 50 * UM_MINUTO, visto: 10 * UM_MINUTO }]);

  // Ela ligou de novo: segue de onde estava, sem perguntar nada.
  const voltou = await acompanhar(75, 76, NA_NETFLIX);
  assert.deepEqual([voltou.fixo.titulo, voltou.fixo.texto.slice(0, 16)], ["Dark T1 E2 na TV", "11 min de 50 min"]);
  // A que diz que está desligada não deixa dúvida. Quando ela não volta, o app segue sabendo onde a pessoa parou.
  assert.match((await olhar(77, DESLIGADA)).fixo.texto, /^TV desligada\. Você parou em 12 min,/);
  assert.deepEqual((await acompanhar(78, 120, DESLIGADA)).avisos, [[117, "Dark T1 E2 parou em 12 min"]]);
  assert.deepEqual(await doApp(), [null, { temporada: 1, episodio: 2, ms: 50 * UM_MINUTO, visto: 12 * UM_MINUTO }]);
  // Do que ela vai ver de novo, e a TV ainda não mostra, vale onde parou.
  await foiVer(DARK, { em: 200, partes: episodios([1, 2], [2, 1]) });
  assert.deepEqual((await doApp())[1].visto, 12 * UM_MINUTO);
});

/* Decisão do Rafael: README.md, o Fire TV parado com a TV na antena. */
test("o Fire TV parado não é a TV desligada: o ajudante, o aviso e o app dizem que ele está conectado, em espera", async () => {
  const [PARADO, NA_FIRE] = [{ ...QUARTO, ...DESLIGADA, app: "com.amazon.tv.launcher" }, { ...QUARTO, ...NA_HBO }];
  const resumo = ({ cartoes }) => cartoes.map(({ cor, estado, texto }) => [cor, estado, texto]);
  const conectado = "Fire TV conectado, em espera.";
  const parado = await olhar(0, [PARADO, { ...SALA, ...DESLIGADA }]);
  assert.deepEqual(resumo(parado), [[AMARELO, conectado, ""], [VERMELHO, "TV desligada.", ""]]);
  assert.deepEqual(parado.cartoes.map(({ ativa }) => ativa), [true, false], "a versão que não conhece o amarelo o mostra em verde, como conectado");

  await foiVer(DUNA, { em: 10 });
  const fixo = async (minuto) => (await olhar(minuto, [PARADO])).fixo.texto;
  assert.equal(await fixo(10), "TV do quarto está em espera. Aperte a casinha no controle do Fire TV, e eu começo a contar.");
  await olhar(11, [NA_FIRE]);
  assert.equal(await fixo(11.5), "Fire TV em espera. Quando você voltar a ele, conto de novo.");
  await acompanhar(12, 32, [NA_FIRE]);
  const parou = "Fire TV em espera. Você parou em 21 min, e eu continuo daí quando você voltar a ele.";
  assert.equal(await fixo(32.1), parou);
  assert.equal((await dono("GET", "ajudante")).naTv.texto, parou);
  assert.deepEqual(resumo(await olhar(33, [PARADO])), [[AMARELO, conectado, "Você parou Duna em 21 min."]]);

  // Na tela de descanso, o aplicativo continua atrás dela, com o vídeo em pausa.
  const cru = (forca) => JSON.stringify({ forca, frente: "mCurrentFocus=Window{985756b u0 com.hbo.hbonow/com.wbd.beam.BeamActivity}" });
  assert.deepEqual(resumo(await olhar(33.2, [{ ...NA_FIRE, tocando: false, cru: cru("Dreaming") }]))[0].slice(0, 2), [AMARELO, conectado]);
  assert.deepEqual(resumo(await olhar(33.4, [{ ...NA_FIRE, tocando: false, cru: cru("Awake") }]))[0].slice(0, 2), [VERDE, "Fire TV ativo agora, na HBO Max."]);
  assert.equal(await fixo(33.6), parou);

  // O que se alimenta da própria TV se apaga com ela, e deixa de responder. Uma vez só pode ser do Wi-Fi.
  const calado = async (minuto) => {
    const resposta = await olhar(minuto, [{ ...QUARTO, erro: "sem resposta" }]);
    return [...resumo(resposta)[0], resposta.fixo.texto];
  };
  assert.deepEqual(await calado(34), [AMARELO, "Fire TV em espera.", "Você parou Duna em 21 min.", parou]);
  assert.deepEqual(await calado(35), [VERMELHO, "Fire TV desligado.", "Você parou Duna em 21 min.", "Fire TV desligado. Você parou em 21 min, e eu continuo daí quando ele ligar."]);
  assert.equal(await fixo(36), parou);
});

test("o celular que sai do Wi-Fi não diz que a TV foi desligada", async () => {
  await foiVer(DUNA);
  await acompanhar(0, 10, NA_HBO, { sessao: 0 });
  for (const erro of ["outro-wifi", "sem-wifi"]) assert.doesNotMatch((await acompanhar(11, 14, { erro })).fixo.texto, /desligada/, erro);
});

test("as olhadas que ficaram sem internet para mandar contam quando chegam", async () => {
  await foiVer(DUNA);
  await olhar(0, NA_HBO, { sessao: 0 });
  relogio(160);
  const olhadas = Array.from({ length: 155 }, (_, i) => ({ em: OITO + (i + 1) * UM_MINUTO, ...NA_HBO }));
  const { dados } = await ajudante("olhou", { sessao: OITO, tv: "TV da sala", olhadas });
  assert.deepEqual(dados.avisos.map((a) => a.titulo), ["Duna foi para Já vi"]);
});

test("quem para no meio é avisado e, quando volta a ver, segue de onde estava", async () => {
  await foiVer(DUNA);
  await acompanhar(0, 60, NA_HBO, { sessao: 0 });
  const parou = await acompanhar(61, 101, NO_INICIO);
  assert.deepEqual(parou.avisos, [[101, "Duna parou em 1h01"]]);
  assert.equal(parou.fixo, null);
  assert.equal((await dono("GET", `ajudante?em=${OITO}`)).situacao, "acabou");
  assert.equal(await daLista(DUNA), undefined, "o que ela não acabou de ver não entra na lista");

  const amanha = 24 * 60;
  await foiVer(DUNA, { em: amanha });
  assert.equal((await olhar(amanha, NA_HBO, { sessao: amanha })).fixo.texto, `1h01 de 2h35. ${PELO_RELOGIO}`);
  assert.deepEqual((await acompanhar(amanha + 1, amanha + 94, NA_HBO)).avisos, [[amanha + 94, "Duna foi para Já vi"]]);
  assert.equal((await daLista(DUNA)).estado, "visto", "o que não estava na lista entra em Já vi");
});

test("na série, marca cada episódio na hora dele, e a que acaba vai para Já vi", async () => {
  await porNaLista(DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2], [2, 1]) });
  const noite = await acompanhar(0, 145, NA_NETFLIX, { sessao: 0 });
  assert.deepEqual(noite.avisos, [[50, "Dark T1 E1 visto"], [98, "Dark T1 E2 visto"], [145, "Dark acabou e foi para Já vi"]]);
  assert.equal(noite.fixo, null);
  const { estado, vistos } = await daLista(DARK);
  assert.deepEqual([estado, vistos], ["visto", { 1: "1-2", 2: "1" }]);
});

/* Decisão do Rafael: README.md, 02/01/2027, Gostei e Não gostei. */
test("o aviso do que acabou de vez pergunta também se ela gostou, e o toque fica guardado no título", async () => {
  await porNaLista(DUNA, DARK);
  const rotulos = ({ botoes }) => botoes.map(([nome]) => nome);
  /** O primeiro aviso que sai com a TV neste lugar desde a hora em que ela foi ver. */
  const marcaDe = async (inicio, tv) => {
    for (let minuto = inicio; minuto < inicio + 200; minuto++) {
      const { avisos } = await olhar(minuto, tv, { sessao: inicio });
      if (avisos.length) return avisos[0];
    }
    return assert.fail("não marcou");
  };
  await foiVer(DUNA);
  const doFilme = await marcaDe(0, NA_HBO);
  assert.deepEqual([doFilme.titulo, rotulos(doFilme)], ["Duna foi para Já vi", ["Desfazer", "Gostei", "Não gostei"]]);
  const { vistoEm } = await daLista(DUNA);
  assert.deepEqual(await tocar(200, acaoDe(doFilme, "Gostei")), []);
  const duna = await daLista(DUNA);
  assert.deepEqual([duna.gostou, duna.estado, duna.vistoEm], ["sim", "visto", vistoEm]);

  // Do episódio, só no fim da série, e a marca que ela desfez não guarda mais nada.
  await foiVer(DARK, { em: 1000, partes: episodios([1, 1], [1, 2]) });
  const doEpisodio = await marcaDe(1000, NA_NETFLIX);
  assert.deepEqual([doEpisodio.titulo, rotulos(doEpisodio)], ["Dark T1 E1 visto", ["Desfazer"]]);
  await foiVer(await daLista(DARK), { em: 2000, partes: episodios([2, 1]) });
  await dono("POST", "trocar", { desde: 0, mudancas: [{ id: `titulos/${DARK.id}`, dados: { ...DARK, vistos: { 1: "1-2" } }, mudou: as(2000) }] });
  const daSerie = await marcaDe(2000, NA_NETFLIX);
  assert.deepEqual([daSerie.titulo, rotulos(daSerie)], ["Dark acabou e foi para Já vi", ["Desfazer", "Gostei", "Não gostei"]]);
  await tocar(2200, acaoDe(daSerie, "Desfazer"));
  await tocar(2201, acaoDe(daSerie, "Não gostei"));
  assert.deepEqual([(await daLista(DARK)).estado, (await daLista(DARK)).gostou], ["quero", undefined]);

  // Quem já disse não ouve de novo.
  await dono("POST", "trocar", { desde: 0, mudancas: [{ id: `titulos/${DUNA.id}`, dados: { ...duna, estado: "quero", vistoEm: null }, mudou: as(3000) }] });
  await foiVer(DUNA, { em: 3000 });
  assert.deepEqual(rotulos(await marcaDe(3000, NA_HBO)), ["Desfazer"]);
});

/* Decisão do Rafael: README.md, o episódio aleatório. */
test("o episódio que ela vê ao acaso é marcado sem mudar o próximo da série, também o que o streaming emenda nele", async () => {
  const serie = { ...DARK, porTemporada: [[1, 6], [2, 6]], vistos: { 1: "1" } };
  await porNaLista(serie);
  await foiVer(serie, { partes: [{ temporada: 2, episodio: 3, solto: true, ms: 50 * UM_MINUTO }, { temporada: 2, episodio: 4, solto: true, ms: 50 * UM_MINUTO }] });
  await olhar(0, NA_NETFLIX, { sessao: 0 });
  assert.deepEqual((await dono("GET", "ajudante")).naTv.daVez, { temporada: 2, episodio: 3, solto: true, visto: 0 }, "o app sabe que ele é solto");
  const noite = await acompanhar(1, 160, NA_NETFLIX, { sessao: 0 });
  assert.deepEqual(noite.avisos.map(([, titulo]) => titulo), ["Dark T2 E3 visto", "Dark T2 E4 visto", "Dark T2 E5 visto"], "a fila cresce, e os seguintes também são soltos");
  const visto = await daLista(serie);
  assert.deepEqual([visto.vistos, visto.soltos], [{ 1: "1", 2: "3-5" }, { 2: "3-5" }]);
  assert.deepEqual(andamento(visto).proximo, { temporada: 1, episodio: 2 });
});

test("a TV diz que o episódio ao acaso é outro: vale o dela, e ele também não muda o próximo da série", async () => {
  const serie = { ...DARK, porTemporada: [[1, 6], [2, 6]], vistos: { 1: "1" } };
  await porNaLista(serie);
  await foiVer(serie, { partes: [{ temporada: 2, episodio: 3, solto: true, ms: 50 * UM_MINUTO }] });
  const noQuinto = (minuto) => (minuto < 49 ? tocando(NA_NETFLIX, "Dark: T2:E5", minuto + 1, 50) : NO_INICIO);
  const { avisos } = await acompanhar(0, 52, noQuinto, { sessao: 0 });
  assert.deepEqual(avisos.map(([, titulo]) => titulo), ["Dark T2 E5 visto"]);
  const visto = await daLista(serie);
  assert.deepEqual([visto.vistos, visto.soltos], [{ 1: "1", 2: "5" }, { 2: "5" }]);
});

test("o solto que ela deixou no meio continua solto quando ela volta a ele", async () => {
  const serie = { ...DARK, porTemporada: [[1, 6], [2, 6]], vistos: { 1: "1" } };
  await porNaLista(serie);
  await foiVer(serie, { partes: [{ temporada: 2, episodio: 3, solto: true, ms: 50 * UM_MINUTO }] });
  await acompanhar(0, 20, NA_NETFLIX, { sessao: 0 });
  await acompanhar(21, 60, DESLIGADA, { sessao: 0 });
  const volta = await acompanhar(100, 140, (minuto) => tocando(NA_NETFLIX, "Dark", minuto - 80, 50), { sessao: 100 });
  assert.match(volta.avisos.map(([, titulo]) => titulo).join(), /Dark T2 E3/);
  relogio(141);
  const { quemVia } = await dono("GET", "ajudante");
  if (quemVia) await dono("PUT", "quem-via", { n: quemVia.n, resposta: "sou" });
  const visto = await daLista(serie);
  assert.deepEqual([visto.vistos, visto.soltos], [{ 1: "1", 2: "3" }, { 2: "3" }]);
});

test("a maratona numa TV que não diz nada: marca todos os que a pessoa viu, e nenhum a mais", async () => {
  const longa = { ...DARK, duracao: 60, porTemporada: [[1, 10]] };
  const partes = [1, 2, 3, 4, 5].map((episodio) => ({ temporada: 1, episodio, ms: 60 * UM_MINUTO }));
  const osVistos = async (em, minutos) => {
    await porNaLista({ ...longa, id: `serie-${em}` });
    await foiVer({ ...longa, id: `serie-${em}` }, { em, partes });
    const noite = await acompanhar(em, em + minutos, NA_NETFLIX, { sessao: em });
    const depois = await acompanhar(em + minutos + 1, em + minutos + 45, { erro: "sem resposta" });
    assert.equal(depois.fixo, null);
    const visto = (await daLista({ id: `serie-${em}` })).vistos;
    assert.equal([...noite.avisos, ...depois.avisos].filter(([, titulo]) => titulo.endsWith(" visto")).length, andamento({ ...longa, vistos: visto }).vistos, "um aviso de cada");
    return visto;
  };
  // De cada hora, o streaming pula uns cinco minutos: os créditos e a abertura.
  assert.deepEqual(await osVistos(0, 4 * 55), { 1: "1-4" });
  // Viu tudo, sem pular nada, e a TV demorou a entrar no primeiro.
  assert.deepEqual(await osVistos(1000, 4 * 60 + 3), { 1: "1-4" });
  assert.deepEqual(await osVistos(2000, 2 * 55 + 30), { 1: "1-2" }, "parou no meio do terceiro");
});

test("quem saiu no fim de um episódio e volta já está no seguinte; quando a TV só falhou, ainda é o mesmo", async () => {
  await porNaLista(DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2]) });
  await acompanhar(0, 42, NA_NETFLIX, { sessao: 0 });
  const saiu = await acompanhar(43, 60, { erro: "sem resposta" });
  assert.deepEqual([saiu.avisos, saiu.fixo.titulo, saiu.fixo.texto], [[[45, "Dark T1 E1 visto"]], "Dark T1 E1", "TV desligada. Este já marquei como visto."]);
  assert.deepEqual([(await olhar(61, NA_NETFLIX)).fixo.titulo, (await olhar(62, NA_NETFLIX)).fixo.texto], ["Dark T1 E2 na TV", `1 min de 50 min. ${PELO_RELOGIO} Se for outro episódio, toque aqui.`]);

  // A TV que diz o ponto volta pela tela inicial do streaming, e é o ponto que mostra em qual ela está.
  const no = (minuto) => tocando(NA_NETFLIX, "", minuto, 50);
  await foiVer(DARK, { em: 100, partes: episodios([1, 1], [1, 2]) });
  await acompanhar(100, 104, (m) => no(m - 60), { sessao: 100 });
  await acompanhar(105, 110, { ligada: false });
  assert.equal((await olhar(111, NA_NETFLIX)).fixo.titulo, "Dark T1 E1 na TV");
  const noFim = (await olhar(112, no(45))).fixo;
  assert.deepEqual([noFim.titulo, noFim.texto], ["Dark T1 E1 na TV", "Já marquei. Se vier outro episódio, sigo contando."]);
  assert.equal((await olhar(113, no(1))).fixo.titulo, "Dark T1 E2 na TV");

  await foiVer(DARK, { em: 200, partes: episodios([1, 2], [2, 1]) });
  await acompanhar(200, 242, NA_NETFLIX, { sessao: 200 });
  await acompanhar(243, 245, { erro: "sem resposta" });
  assert.equal((await olhar(246, NA_NETFLIX)).fixo.titulo, "Dark T1 E2 na TV");
  assert.equal((await acompanhar(247, 251, NA_NETFLIX)).fixo.titulo, "Dark T2 E1 na TV");

  // O que a própria pessoa desmarca na lista, com a TV já desligada, não volta.
  await foiVer(DARK, { em: 300, partes: episodios([1, 1], [1, 2]) });
  await acompanhar(300, 345, NA_NETFLIX, { sessao: 300 });
  await acompanhar(346, 348, { ligada: false });
  await dono("POST", "trocar", { desde: 0, mudancas: [{ id: `titulos/${DARK.id}`, dados: DARK, mudou: OITO + 349 * UM_MINUTO }] });
  assert.deepEqual((await acompanhar(349, 360, { ligada: false })).avisos, []);
  assert.equal(andamento(await daLista(DARK)).vistos, 0);
});

test("foi ver outra coisa nos créditos do de antes: ele está visto, e o aviso sai na próxima olhada", async () => {
  const outro = { ...DUNA, id: "filme-2", titulo: "Outro" };
  const noFimDe = async (t, em, minutos = 130) => {
    await foiVer(t, { em });
    await acompanhar(em, em + minutos, NA_HBO, { sessao: em });
  };
  const osAvisos = ({ avisos }) => avisos.map((a) => a.titulo);
  await noFimDe(DUNA, 0);
  await foiVer(outro, { em: 131 });
  assert.equal((await daLista(DUNA)).estado, "visto");
  await foiVer({ ...outro, id: "filme-3" }, { em: 131 });
  const seguinte = await olhar(131, NA_HBO, { sessao: 131 });
  assert.deepEqual([osAvisos(seguinte), seguinte.fixo.texto], [["Duna foi para Já vi"], `Começou agora. ${PELO_RELOGIO}`]);
  assert.deepEqual(osAvisos(await olhar(132, NA_HBO)), []);
  assert.equal(await daLista(outro), undefined, "o que ela nem começou não está visto");

  // Desistiu do outro antes da olhada seguinte.
  await noFimDe({ ...DUNA, id: "filme-4" }, 1000);
  await foiVer(outro, { em: 1131 });
  await dono("PUT", "vendo", { t: null, id: outro.id });
  assert.deepEqual(osAvisos(await olhar(1132, NO_INICIO)), ["Duna foi para Já vi"]);
  assert.deepEqual(osAvisos(await olhar(1133, NO_INICIO)), []);

  const naoViu = async (id, em, porque) => assert.deepEqual([osAvisos(await olhar(em, NA_HBO, { sessao: em })), await daLista({ id })], [[], undefined], porque);
  await noFimDe({ ...DUNA, id: "filme-5" }, 2000, 60);
  await foiVer(outro, { em: 2061 });
  await naoViu("filme-5", 2061, "ficou no meio");
  await noFimDe({ ...DUNA, id: "filme-7" }, 2200);
  await foiVer({ ...DUNA, id: "filme-7" }, { em: 2331 });
  await naoViu("filme-7", 2331, "é o mesmo, e ela ainda está vendo");
  await ajudante("tocou", { acao: "parar" });
  await foiVer(outro, { em: 2340 });
  await naoViu("filme-7", 2340, "ela mandou parar");

  // A TV que diz o título mostra que ela já está em outro.
  const matrix = { ...DUNA, id: "filme-603", titulo: "Matrix", original: "" };
  await porNaLista(matrix, { ...outro, id: "filme-6", original: "", duracao: 100 });
  await foiVer(matrix, { em: 3000 });
  await acompanhar(3000, 3010, (m) => tocando(NA_HBO, "Matrix", m - 2860, 155), { sessao: 3000 });
  const mudou = await olhar(3011, tocando(NA_HBO, "Outro", 1, 100));
  assert.deepEqual([osAvisos(mudou), mudou.fixo.titulo], [["Matrix foi para Já vi"], "Outro na TV"]);
});

test("a pessoa diz que o episódio é outro: o tempo que já passou é dele, e o imaginado, se já estava marcado, sai", async () => {
  const longa = { ...DARK, porTemporada: [[1, 10], [2, 10]] };
  const eOutro = (minuto, ...quais) => (relogio(minuto), dono("PUT", "vendo", { trocar: true, t: longa, partes: episodios(...quais) }));
  const osVistos = async () => (await daLista(longa)).vistos;
  await porNaLista(longa);
  await foiVer(longa, { partes: episodios([1, 1], [1, 2]) });
  // A TV não disse o episódio, e o aviso leva a pessoa à ficha, onde ela diz.
  const { fixo } = await acompanhar(0, 10, NA_NETFLIX, { sessao: 0 });
  assert.deepEqual([fixo.titulo, fixo.texto, fixo.abrir], ["Dark T1 E1 na TV", `10 min de 50 min. ${PELO_RELOGIO} Se for outro episódio, toque aqui.`, "#t-serie-70523"]);
  await eOutro(10, [1, 4], [1, 5]);
  const { ligados, ...agora } = await dono("GET", `ajudante?em=${OITO}`);
  assert.deepEqual([agora.situacao, agora.naTv.episodio, agora.naTv.texto], ["vendo", "T1 E4", `10 min de 50 min. ${PELO_RELOGIO}`]);
  assert.deepEqual((await acompanhar(11, 51, NA_NETFLIX)).avisos, [[50, "Dark T1 E4 visto"]]);

  // Ela já desligou a TV, e o aviso do que ele marcou é que a faz ver que era outro.
  await foiVer(longa, { em: 100, partes: episodios([1, 5], [1, 6]) });
  await acompanhar(100, 145, NA_NETFLIX, { sessao: 100 });
  assert.deepEqual((await acompanhar(146, 148, { ligada: false })).avisos, [[148, "Dark T1 E5 visto"]]);
  await eOutro(150, [2, 1]);
  assert.deepEqual(await osVistos(), { 1: "4" });
  assert.deepEqual((await olhar(151, { ligada: false })).avisos.map((a) => a.titulo), ["Dark T2 E1 visto"]);
  await ajudante("tocou", { acao: `desfazer-${OITO + 148 * UM_MINUTO}` });
  assert.deepEqual(await osVistos(), { 1: "4", 2: "1" }, "o Desfazer do que já saiu não mexe em mais nada");

  // Só troca o que está mesmo na TV: desligada há 40 minutos, aquela vez já acabou.
  assert.equal((await acompanhar(152, 190, { ligada: false })).fixo, null);
  await eOutro(191, [1, 1]);
  assert.equal((await olhar(192, { ligada: false })).fixo, null);
  assert.deepEqual(await osVistos(), { 1: "4", 2: "1" });

  // Vendo de novo o que o ajudante marcou da outra vez: aquele continua visto.
  await foiVer(longa, { em: 200, partes: episodios([2, 1], [2, 2]) });
  await acompanhar(200, 245, NA_NETFLIX, { sessao: 200 });
  assert.deepEqual((await acompanhar(246, 249, { ligada: false })).avisos, []);
  await eOutro(250, [1, 1], [1, 2]);
  assert.deepEqual((await olhar(251, { ligada: false })).avisos.map((a) => a.titulo), ["Dark T1 E1 visto"]);
  assert.deepEqual(await osVistos(), { 1: "1,4", 2: "1" });
  await foiVer(DUNA, { em: 300 });
  await eOutro(301, [1, 1]);
  assert.equal((await olhar(302, NA_HBO)).fixo.titulo, "Duna na TV");
});

/* Decisão do Rafael: README.md, o Sou eu que marcou o episódio que ele ainda via. */
test("o ajudante já marcou dois, e ela ainda está no segundo: ao dizer isso, o que ele marcou dali em diante sai, e o que ela viu noutro dia fica", async () => {
  const longa = { ...DARK, porTemporada: [[1, 10], [2, 10]], vistos: { 1: "5", 2: "1" } };
  await porNaLista(longa);
  await foiVer(longa, { partes: episodios([1, 1], [1, 2], [1, 3]) });
  assert.deepEqual((await acompanhar(0, 110, NA_NETFLIX, { sessao: 0 })).avisos, [[50, "Dark T1 E1 visto"], [98, "Dark T1 E2 visto"]]);
  relogio(110);
  assert.deepEqual((await dono("GET", "ajudante")).naTv.daVez, { temporada: 1, episodio: 3, visto: 12.5 * UM_MINUTO });
  await dono("PUT", "vendo", { trocar: true, t: longa, partes: episodios([1, 2], [1, 3]), ja: 30 * UM_MINUTO });
  assert.deepEqual((await daLista(longa)).vistos, { 1: "1,5", 2: "1" });
  assert.equal((await olhar(111, NA_NETFLIX)).fixo.texto, `31 min de 50 min. ${PELO_RELOGIO} Se for outro episódio, toque aqui.`);
  for (const ja of [-1, 40 * UM_MINUTO, "5"]) assert.deepEqual(await dono("PUT", "vendo", { trocar: true, t: longa, partes: episodios([1, 2]), ja }), { erro: "pedido" }, String(ja));
  assert.deepEqual((await acompanhar(112, 131, NA_NETFLIX)).avisos, [[130, "Dark T1 E2 visto"]]);
});

test("o Desfazer devolve o título como estava; o ajudante para de contar aquilo, mas não o episódio seguinte; o Parar para tudo", async () => {
  await porNaLista(DUNA, DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2]) });
  await acompanhar(0, 49, NA_NETFLIX, { sessao: 0 });
  const seguinte = await olhar(50, NA_NETFLIX);
  const desfazer = `desfazer-${OITO + 50 * UM_MINUTO}`;
  assert.deepEqual(seguinte.avisos, [{ id: `marca-${OITO + 50 * UM_MINUTO}`, titulo: "Dark T1 E1 visto", texto: "Marquei pelo relógio: esta TV não me conta se está em pausa. Se ainda não acabou, desfaça aqui.", botoes: [["Desfazer", desfazer]], abrir: "#t-serie-70523" }]);
  assert.equal(seguinte.fixo.titulo, "Dark T1 E2 na TV");
  await ajudante("tocou", { acao: desfazer });
  assert.equal(andamento(await daLista(DARK)).vistos, 0);
  assert.deepEqual((await acompanhar(51, 98, NA_NETFLIX)).avisos, [[98, "Dark T1 E2 visto"]]);

  await foiVer(DARK, { em: 100, partes: episodios([1, 1], [1, 2]) });
  await acompanhar(100, 145, NA_NETFLIX, { sessao: 100 });
  await acompanhar(146, 148, NO_INICIO);
  await ajudante("tocou", { acao: `desfazer-${OITO + 148 * UM_MINUTO}` });
  assert.deepEqual((await daLista(DARK)).vistos, { 1: "2" });
  assert.equal((await olhar(149, NA_NETFLIX)).fixo, null, "era o último em que ela tinha estado");

  // O último, com os créditos ainda na tela, também não recomeça sozinho.
  const noUltimo = (minuto) => tocando(NA_NETFLIX, "Dark: T2 E1", minuto, 50);
  await foiVer(DARK, { em: 160, partes: episodios([2, 1]) });
  await acompanhar(160, 170, (m) => noUltimo(m - 120), { sessao: 160 });
  assert.deepEqual((await olhar(171, noUltimo(50))).avisos.map((a) => a.titulo), ["Dark T2 E1 visto"]);
  await ajudante("tocou", { acao: `desfazer-${OITO + 171 * UM_MINUTO}` });
  assert.equal((await olhar(172, noUltimo(50))).fixo, null);

  // Quem não tinha o filme na lista também não fica com ele depois de desfazer.
  await porNaLista({ ...DUNA, id: "filme-1", titulo: "Outro" });
  await foiVer({ ...DUNA, id: "filme-2" }, { em: 200 });
  await acompanhar(200, 354, NA_HBO, { sessao: 200 });
  const [doFilme] = (await olhar(355, NA_HBO)).avisos;
  assert.equal((await daLista({ id: "filme-2" })).estado, "visto");
  await ajudante("tocou", { acao: desfazer });
  assert.equal((await daLista({ id: "filme-2" })).estado, "visto", "o botão de um aviso antigo não mexe em outro título");
  await ajudante("tocou", { acao: doFilme.botoes[0][1] });
  assert.equal(await daLista({ id: "filme-2" }), null);

  await foiVer(DUNA, { em: 400 });
  await acompanhar(400, 530, NA_HBO, { sessao: 400 });
  await ajudante("tocou", { acao: "parar" });
  assert.deepEqual([(await olhar(531, NA_HBO)).fixo, (await daLista(DUNA)).estado], [null, "quero"], "quem manda parar não quer a marca");
  assert.equal((await dono("GET", `ajudante?em=${OITO + 400 * UM_MINUTO}`)).situacao, "acabou");
});

test("o ajudante que chega antes do app espera por ele; o Cancelar do app também o para", async () => {
  await foiVer(DARK, { partes: episodios([1, 1]) });
  await dono("PUT", "vendo", { t: null });
  const cedo = await olhar(10, NA_HBO, { sessao: 10 });
  assert.deepEqual([cedo.fixo.texto, cedo.espera], ["Começando…", 5]);
  await foiVer(DUNA, { em: 10 });
  assert.equal((await olhar(10, NA_HBO, { sessao: 10 })).fixo.titulo, "Duna na TV");
  await dono("PUT", "vendo", { t: null, id: DARK.id });
  assert.equal((await olhar(11, NA_HBO, { sessao: 10 })).fixo.titulo, "Duna na TV", "quem respondeu sobre um não para o outro");
  await dono("PUT", "vendo", { t: null, id: DUNA.id });
  assert.equal((await olhar(11, NA_HBO, { sessao: 10 })).fixo, null);
  assert.equal((await olhar(33, NA_HBO, { sessao: 30 })).fixo, null, "o app não contou nada em dois minutos");
  for (const torto of [{}, { em: OITO, t: DUNA, partes: [] }, { em: OITO, t: DUNA, partes: [{ ms: "muito" }] }, { t: DUNA, partes: [{ ms: 9_000_000 }] }])
    assert.deepEqual(await dono("PUT", "vendo", torto), { erro: "pedido" });
});

test("a TV que não chega ao streaming não marca nada, e a pergunta fica com o celular", async () => {
  await foiVer(DUNA);
  assert.equal((await dono("GET", "ajudante")).naTv.texto, "Procurando a sua TV…");
  relogio(21);
  assert.deepEqual(await dono("GET", `ajudante?em=${OITO}`).then(({ situacao, naTv }) => [situacao, naTv]), ["perdeu", null], "ele não deu notícia");
  await acompanhar(0, 60, NO_INICIO, { sessao: 0 });
  assert.equal((await dono("GET", `ajudante?em=${OITO}`)).situacao, "vendo");
  const desistiu = await olhar(61, NO_INICIO);
  assert.deepEqual([desistiu.fixo, desistiu.avisos], [null, []]);
  assert.equal((await dono("GET", `ajudante?em=${OITO}`)).situacao, "perdeu");
});

test("o aviso do celular só pergunta o que o ajudante não viu", async () => {
  const noFim = (...minutos) => minutos.map((m, i) => ({ nome: `T1 E${i + 1}`, ate: OITO + m * UM_MINUTO }));
  const { inscricao } = celular;
  await dono("GET", "avisos");
  const marcar = (em, t, partes) => dono("PUT", "avisos", { inscricao, sessao: { em: OITO + em * UM_MINUTO, id: t.id, nome: t.titulo, partes } });
  const bater = async (de, ate) => {
    for (let minuto = de; minuto <= ate; minuto++) await servidor.scheduled({ scheduledTime: OITO + minuto * UM_MINUTO }, ambiente);
  };
  await porNaLista(DUNA, DARK);
  await marcar(0, DUNA, noFim(155));
  await foiVer(DUNA);
  // Ela começou meia hora depois do toque: na hora do fim, o ajudante ainda está contando.
  await acompanhar(0, 29, NO_INICIO, { sessao: 0 });
  await acompanhar(30, 160, NA_HBO);
  await bater(100, 161);
  await acompanhar(161, 185, NA_HBO);
  await bater(162, 230);
  assert.deepEqual(perguntas, [], "o filme já está marcado");
  assert.equal((await daLista(DUNA)).estado, "visto");

  // O ajudante ficou sem bateria no meio do segundo episódio: a pergunta é só do que ele não marcou.
  await marcar(300, DARK, noFim(350, 400));
  await foiVer(DARK, { em: 300, partes: episodios([1, 1], [1, 2]) });
  await acompanhar(300, 365, NA_NETFLIX, { sessao: 300 });
  await bater(350, 420);
  assert.deepEqual(perguntas, ["Viu Dark T1 E2 até o fim?"]);
});

test("a TV que conta o título: o ajudante descobre sozinho o que está na lista e marca pelo ponto em que ela está", async () => {
  await porNaLista(DUNA, { ...DUNA, id: "filme-693134", tmdb: 693134, titulo: "Duna: Parte 2", original: "Dune: Part Two", duracao: 167 });
  const { cartoes, nenhuma, tvs, naTv, ...nada } = await olhar(0, NA_HBO);
  assert.deepEqual(nada, { fixo: null, avisos: [], espera: null, dormir: 900, abrirNaTv: null }, "sem dizer o título, não há o que descobrir");
  const achou = await olhar(15, tocando(NA_HBO, "DUNA: PARTE 2", 40, 166));
  assert.deepEqual([achou.fixo.titulo, achou.fixo.texto, achou.espera], ["Duna: Parte 2 na TV", "40 min de 2h46. Marco sozinho quando acabar.", 20]);
  assert.equal((await dono("GET", "ajudante")).naTv.id, "filme-693134");
  // Ela pulou para perto do fim e saiu nos créditos.
  assert.deepEqual((await acompanhar(16, 60, (m) => tocando(NA_HBO, "Duna: Parte 2", 100 + m, 166))).avisos, []);
  assert.deepEqual((await acompanhar(61, 65, NO_INICIO)).avisos, [[63, "Duna: Parte 2 foi para Já vi"]]);
  assert.deepEqual([(await daLista(DUNA)).estado, (await daLista({ id: "filme-693134" })).estado], ["quero", "visto"]);
});

test("sem o toque, não toma por filme da lista o trailer, o vídeo de mesmo nome nem o que já foi visto", async () => {
  await porNaLista(DUNA, { ...DARK, estado: "visto" });
  const noYoutube = { ligada: true, app: "com.google.android.youtube.tv" };
  for (const tv of [
    tocando(NA_HBO, "Duna", 1, 3),
    tocando(noYoutube, "Duna", 10, 130),
    { ...noYoutube, tocando: true, titulo: "Duna" },
    tocando(NA_HBO, "Duna: Parte 2", 10, 155),
    { ...tocando(NA_HBO, "Duna", 10, 155), tocando: false },
    tocando(NA_NETFLIX, "Dark", 10, 50),
  ]) assert.equal((await olhar(10, tv)).fixo, null, JSON.stringify(tv));
  assert.equal((await olhar(10, tocando(noYoutube, "Dune", 10, 155))).fixo.titulo, "Duna na TV", "o filme inteiro é ele em qualquer lugar");
});

test("na série, a TV diz o episódio: vale o dela, e o seguinte entra quando ela volta ao começo", async () => {
  const lost = { ...DARK, id: "serie-4607", tmdb: 4607, titulo: "Lost", duracao: 45, porTemporada: [[1, 10], [2, 10]], vistos: { 1: "1-3" }, terminou: true };
  await porNaLista(lost);
  const noEpisodio = (episodio, minuto, resto) => tocando(NA_NETFLIX, `Lost: T1:E${episodio}`, minuto, 42, resto);
  const { fixo } = await olhar(0, noEpisodio(6, 5));
  assert.deepEqual([fixo.titulo, fixo.texto], ["Lost T1 E6 na TV", "5 min de 42 min. Marco sozinho quando acabar."]);
  assert.deepEqual((await acompanhar(1, 37, (m) => noEpisodio(6, 5 + m))).avisos, []);
  const mudou = await olhar(38, noEpisodio(7, 1));
  assert.deepEqual([mudou.avisos.map((a) => a.titulo), mudou.fixo.titulo], [["Lost T1 E6 visto"], "Lost T1 E7 na TV"]);
  // Do que só diz o nome da série, o episódio seguinte se sabe pelo ponto.
  const semNumero = (minuto) => tocando(NA_NETFLIX, "Lost", minuto, 42);
  assert.deepEqual((await acompanhar(39, 76, (m) => semNumero(m - 37))).avisos, []);
  const voltou = await olhar(80, semNumero(1));
  assert.deepEqual([voltou.avisos.map((a) => a.titulo), voltou.fixo.titulo], [["Lost T1 E7 visto"], "Lost T1 E8 na TV"]);
  // Pulou para outra temporada.
  assert.equal((await olhar(81, tocando(NA_NETFLIX, "Um nome qualquer", 1, 42, { mais: "Lost · Temporada 2, episódio 4" }))).fixo.titulo, "Lost T2 E4 na TV");
  assert.deepEqual((await daLista(lost)).vistos, { 1: "1-3,6-7" });
});

test("quem emenda os episódios: o ajudante vai até onde a pessoa for, diga a TV o nome da série ou não", async () => {
  const curta = { ...DARK, id: "serie-9", tmdb: 9, titulo: "Curta", duracao: 10, porTemporada: [[1, 30]] };
  await porNaLista(curta);
  const naTv = (nome) => (m) => tocando(NA_NETFLIX, nome, (m % 10) + 1, 10);
  // Uma olhada sem resposta entre o último dos primeiros cinco e o seguinte não o faz perder nenhum dos dois.
  const avisos = (await acompanhar(0, 50, (m) => (m === 50 ? { erro: "sem resposta" } : naTv("Curta")(m)))).avisos;
  const sexto = await olhar(51, naTv("Curta")(51));
  assert.deepEqual([sexto.avisos.map((a) => a.titulo), sexto.fixo.titulo, sexto.espera], [["Curta T1 E5 visto"], "Curta T1 E6 na TV", 20], "sem parar de olhar entre um e outro");
  avisos.push(...(await acompanhar(52, 119, naTv("Curta"))).avisos);
  assert.deepEqual(avisos, [10, 20, 30, 40, 60, 70, 80, 90, 100, 110].map((minuto) => [minuto, `Curta T1 E${minuto / 10} visto`]));
  const outra = await olhar(120, naTv("Outra Série")(0));
  assert.deepEqual([outra.avisos.map((a) => a.titulo), outra.fixo.texto], [["Curta T1 E12 visto"], "A TV está em outro título. Volto a contar quando este voltar."]);
  assert.deepEqual((await acompanhar(121, 159, naTv("Outra Série"))).avisos, [], "outra série no mesmo streaming não é ela");

  await foiVer(curta, { em: 200, partes: [13, 14, 15].map((episodio) => ({ temporada: 1, episodio, ms: 10 * UM_MINUTO })) });
  const calada = await acompanhar(200, 300, NA_NETFLIX, { sessao: 200 });
  assert.deepEqual(calada.avisos.map(([, titulo]) => titulo), Array.from({ length: 10 }, (_, i) => `Curta T1 E${13 + i} visto`), "além dos três do toque");
});

test("os créditos de um episódio não contam como o seguinte inteiro", async () => {
  await porNaLista(DARK);
  await foiVer(DARK, { partes: episodios([1, 1], [1, 2]) });
  await acompanhar(0, 49, (m) => tocando(NA_NETFLIX, "", m, 50), { sessao: 0 });
  const creditos = await acompanhar(50, 54, tocando(NA_NETFLIX, "", 50, 50));
  assert.deepEqual(creditos.avisos, [[51, "Dark T1 E1 visto"]]);
  const segundo = await acompanhar(55, 90, (m) => tocando(NA_NETFLIX, "", m - 54, 50));
  assert.deepEqual([segundo.avisos, segundo.fixo.texto], [[], "36 min de 50 min. Marco sozinho quando acabar. Se for outro episódio, toque aqui."]);
});

test("depois do Parar, o que continua na TV não recomeça sozinho; no dia seguinte, sim", async () => {
  await porNaLista(DUNA);
  const naTv = (m) => tocando(NA_HBO, "Duna", m, 155);
  await foiVer(DUNA, { em: 10 });
  await tocar(11, acaoDe((await olhar(11, naTv(11), { sessao: 10 })).fixo, "Parar"));
  for (const minuto of [25, 40, 55]) assert.equal((await olhar(minuto, naTv(minuto))).fixo, null);
  assert.equal((await olhar(24 * 60, naTv(60))).fixo.titulo, "Duna na TV");
});

test("o que tocou por último noutro aplicativo não é o que está na frente", async () => {
  await porNaLista(DUNA);
  // A HBO Max ficou em pausa atrás da Netflix: o Google Cast ainda fala dela.
  assert.equal((await olhar(0, { ...tocando(NA_NETFLIX, "Duna", 100, 155), nome: "HBO Max" })).fixo, null);
  await foiVer(DUNA, { em: 1, servicos: [NETFLIX] });
  const vendo = await acompanhar(1, 11, { ...tocando(NA_NETFLIX, "Outro filme", 140, 155), nome: "HBO Max", tocando: false }, { sessao: 1 });
  assert.equal(vendo.fixo.texto, `10 min de 2h35. ${PELO_RELOGIO}`, "vale o aplicativo da frente, pelo tempo");
});

test("outro filme no mesmo streaming não conta; o mesmo com o nome em inglês, ou num aplicativo que ninguém conhece, conta", async () => {
  await foiVer(DUNA);
  assert.equal((await acompanhar(0, 30, (m) => tocando(NA_HBO, "Um filme qualquer", m, 95), { sessao: 0 })).fixo.texto, "TV da sala já está na HBO Max. Ponha o filme: eu conto e marco sozinho.");
  assert.equal((await olhar(31, tocando(NA_HBO, "Dune: Part One", 40, 156))).fixo.texto, "40 min de 2h36. Marco sozinho quando acabar.", "o tempo que a TV diz vale mais que o da ficha");
  await foiVer({ ...DUNA, id: "filme-3", titulo: "Joe Contra o Vulcão", original: "", duracao: 100 }, { em: 40, servicos: [{ s: "x-netmovies", nome: "NetMovies" }] });
  const naNetMovies = { ligada: true, app: "br.com.netmovies.tv", nome: "NetMovies TV" };
  assert.equal((await acompanhar(40, 60, naNetMovies, { sessao: 40 })).fixo.texto, `20 min de 1h40. ${PELO_RELOGIO}`);
  // A TV que só diz o nome do episódio não está em outra série.
  await foiVer(DARK, { em: 70, partes: episodios([1, 1]) });
  assert.equal((await acompanhar(70, 80, (m) => tocando(NA_NETFLIX, "Segredos", m - 69, 50), { sessao: 70 })).fixo.texto, "11 min de 50 min. Marco sozinho quando acabar. Se for outro episódio, toque aqui.");
});

test("a LG e a Samsung dizem o nome do aplicativo: é por ele que o streaming conta, e as partes da própria TV não são um", async () => {
  await foiVer(DUNA);
  const parado = `TV da sala ${COM_O_CONTROLE}`;
  for (const [minuto, tv] of [
    [0, { ligada: true, app: "com.webos.app.hdmi1", nome: "HDMI 1" }],
    [5, { ligada: true, app: "com.webos.app.browser", nome: "Navegador da web" }],
    [10, { ligada: true, app: "netflix", nome: "Netflix", tocando: true }],
    [15, { ligada: true, app: "", nome: "" }],
  ]) assert.equal((await acompanhar(minuto, minuto + 4, tv, { sessao: 0 })).fixo.texto, parado, tv.nome);
  assert.equal((await acompanhar(25, 35, { ligada: true, app: "3202301029760", nome: "HBO Max" })).fixo.texto, `10 min de 2h35. ${PELO_RELOGIO}`);
});

test("a Fire TV diz o ponto sem dizer de quanto: vale o tempo do título, e o ponto sem pé nem cabeça não conta", async () => {
  const naFire = (minuto) => ({ ligada: true, app: "com.wbd.stream", tocando: true, posicao: minuto * UM_MINUTO });
  await foiVer(DUNA);
  assert.equal((await olhar(0, naFire(60), { sessao: 0 })).fixo.texto, "1h de 2h35. Marco sozinho quando acabar.");
  // O canal ao vivo conta o ponto desde 1970.
  assert.equal((await olhar(1, naFire(29_000_000))).fixo.texto, "1h01 de 2h35. Marco sozinho quando acabar.");
  assert.deepEqual((await olhar(2, naFire(125))).avisos, []);
  assert.deepEqual((await acompanhar(3, 5, { ligada: false })).avisos, [[5, "Duna foi para Já vi"]]);
});

test("a pessoa passou para outro título da lista: segue o que está na TV, sem perder o que ela acabou de tocar", async () => {
  const senhor = { ...DUNA, id: "filme-120", tmdb: 120, titulo: "O Senhor dos Anéis", original: "The Lord of the Rings", duracao: 158 };
  // O Matrix da ficha tem outro tempo: pode ser outro filme de mesmo nome.
  await porNaLista(DUNA, senhor, { ...DUNA, id: "filme-603", titulo: "Matrix", original: "", duracao: 120 });
  // Na hora do toque, a TV ainda estava no fim do de antes, que dura quase o mesmo.
  await foiVer(DUNA);
  const cedo = await acompanhar(0, 5, (m) => tocando(NA_HBO, "O Senhor dos Anéis", 140 + m, 158), { sessao: 0 });
  assert.deepEqual([cedo.fixo.titulo, cedo.fixo.texto, cedo.avisos], ["Duna", "TV da sala já está na HBO Max. Ponha o filme: eu conto e marco sozinho.", []]);
  assert.equal((await acompanhar(6, 40, (m) => tocando(NA_HBO, "Duna", m, 155))).fixo.titulo, "Duna na TV");
  assert.equal((await olhar(41, tocando(NA_HBO, "The Lord of the Rings", 1, 158))).fixo.titulo, "O Senhor dos Anéis na TV");
  assert.equal((await dono("GET", `ajudante?em=${OITO}`)).situacao, "acabou");
  // Tocou num e pôs outro, que também pode ser de outra pessoa.
  await foiVer(DUNA, { em: 60 });
  const outro = (m) => tocando(NA_HBO, "Matrix", m - 40, 136);
  assert.equal((await acompanhar(60, 70, outro, { sessao: 60 })).fixo.titulo, "Duna");
  const { fixo } = await olhar(71, outro(71), { sessao: 60 });
  assert.equal(fixo.titulo, "Matrix na TV?");
  const doToque = async () => (await dono("GET", `ajudante?em=${as(60)}`)).situacao;
  assert.equal(await doToque(), "perdeu", "do que ela disse que ia ver, o celular ainda pergunta");
  await tocar(71, acaoDe(fixo, "Sou eu"));
  assert.equal(await doToque(), "acabou", "quem pôs outro não é perguntado sobre o do toque");

  // O que é com certeza da lista nem pergunta.
  await foiVer(DUNA, { em: 200 });
  await acompanhar(200, 211, (m) => tocando(NA_HBO, "O Senhor dos Anéis", m - 180, 158), { sessao: 200 });
  const { situacao, naTv } = await dono("GET", `ajudante?em=${as(200)}`);
  assert.deepEqual([situacao, naTv.titulo, naTv.duvida], ["acabou", "O Senhor dos Anéis", null]);
});

test("diz se a TV está ativa e em que streaming, para a tela do ajudante", async () => {
  const casos = [
    [NA_HBO, "na HBO Max"],
    [{ ligada: true, app: "br.com.netmovies.tv", nome: "NetMovies" }, "em NetMovies"],
    [{ ligada: true, app: "br.com.netmovies.tv" }, "em NetMovies"],
    [{ ligada: true, app: "br.com.claro.now.smarttvclient" }, "no Claro tv+"],
    [{ ligada: true, app: "br.com.netcombo.now" }, "no Claro tv+"],
    [{ ligada: true, app: "com.MercadoLibre.tv" }, "no Mercado Play"],
    [{ ligada: true, app: "com.google.android.youtube.tvmusic" }, "fora dos streamings"],
    [{ ligada: true, app: "com.exemplo.tv" }, "num aplicativo que ainda não conheço"],
    [{ ligada: true, app: "com.webos.app.browser", nome: "Navegador da web" }, "fora dos streamings"],
    [{ ligada: true, app: "3201907018807", nome: "Netflix" }, "na Netflix"],
    [{ ligada: true, app: "", nome: "" }, "sem nenhum streaming que eu conheça na tela"],
  ];
  const semNada = { vendo: "", foi: null, texto: "", botoes: [] };
  for (const [tv, onde] of casos) assert.deepEqual((await olhar(0, tv)).cartoes, [{ ativa: true, cor: VERDE, estado: `TV ativa agora, ${onde}.`, ...semNada }]);
  // A que uma atualização calou só dá o nome do próprio controle: dizer que não o conhece faria parecer que falta um streaming na lista.
  const calada = { ligada: true, app: "com.google.android.tv.remote.service" };
  const [{ texto, ...resto }] = (await olhar(0, calada)).cartoes;
  assert.deepEqual(resto, { ativa: true, cor: VERDE, estado: "TV ligada agora.", vendo: "", foi: null, botoes: [] });
  assert.match(texto, /^Uma atualização do Google fez esta TV parar de me dizer em que aplicativo está\. Toque em Vamos assistir/);
  assert.equal((await olhar(0, { ...calada, nome: "YouTube" })).cartoes[0].estado, "TV ativa agora, no YouTube.", "o Cast ainda diz o nome de alguns");
  // Na tela inicial e na de descanso, ninguém a usa.
  for (const tv of [NO_INICIO, { ligada: true, app: "com.webos.app.home" }, { ligada: true, app: "com.android.dreams.basic" }, { ligada: true, app: "com.amazon.cpl" }]) {
    const { cartoes, naTv } = await olhar(0, tv);
    assert.deepEqual([cartoes, naTv], [[{ ativa: true, cor: AMARELO, estado: "TV ligada, em espera.", ...semNada }], "🟡 TV ligada, em espera."]);
  }
  const naoAchei = "Não achei nenhuma TV neste Wi-Fi. Ligue a sua, com o celular no mesmo Wi-Fi dela.";
  const apagadas = [
    [{ ligada: false }, "TV desligada."],
    [{ erro: "java.net.ConnectException" }, "Desligada ou longe daqui.", naoAchei],
    [{ erro: "sem-wifi" }, "O celular está sem Wi-Fi, e é por ele que falo com a TV."],
    [{ erro: "nao-conhece" }, "A TV esqueceu este celular. Toque em Pôr outra TV e escolha esta de novo."],
    [{ erro: "outro-wifi" }, "Está em outro Wi-Fi.", naoAchei],
  ];
  for (const [tv, estado, texto = ""] of apagadas) {
    const { cartoes, naTv } = await olhar(0, tv);
    const longe = tv.erro && tv.erro !== "nao-conhece" ? { longe: true } : {};
    const [cor, bola] = tv.erro ? [CINZA, "⚪"] : [VERMELHO, "🔴"];
    assert.deepEqual([cartoes, naTv], [[{ ativa: false, cor, estado, vendo: "", foi: null, texto, botoes: [], ...longe }], [`${bola} ${estado}`, texto].filter(Boolean).join("\n")]);
  }
});

test("diz o que está sendo visto na TV: o que ela conta ou, sem isso, o que o ajudante acompanha nela", async () => {
  const cartao = async (minuto, tv, opcoes) => (({ vendo, foi, texto }) => [vendo, foi, texto])((await olhar(minuto, tv, opcoes)).cartoes[0]);
  // O que ela conta, também do que não está na lista.
  assert.deepEqual(await cartao(0, tocando({ ...NA_HBO, nome: "Max" }, "Farol", 40, 100)), ["Farol", 40, `40 min de 1h40. ${FORA_DA_LISTA}`]);
  assert.deepEqual(await cartao(0, { ...tocando(NA_NETFLIX, "Farol", 1, 50, { temporada: 2, episodio: 3 }), tocando: false }), ["Farol T2 E3", 2, `Em pausa. 1 min de 50 min. ${FORA_DA_LISTA}`]);
  assert.deepEqual(await cartao(0, { ...NA_HBO, tocando: true, titulo: "Jornal", posicao: null, duracao: null }), ["Jornal", null, FORA_DA_LISTA]);
  // Sem a duração, o ponto. O canal ao vivo pode contar as horas de outro jeito, e o dele não quer dizer nada.
  const semDuracao = (posicao, tocando = true) => cartao(0, { ...NA_HBO, tocando, titulo: "Farol", posicao, duracao: null });
  assert.deepEqual(await semDuracao(11 * UM_MINUTO), ["Farol", null, `Está em 11 min. ${FORA_DA_LISTA}`]);
  assert.deepEqual(await semDuracao(11 * UM_MINUTO, false), ["Farol", null, `Em pausa, em 11 min. ${FORA_DA_LISTA}`]);
  assert.deepEqual(await semDuracao(20_000, false), ["Farol", null, `Em pausa. ${FORA_DA_LISTA}`]);
  assert.deepEqual(await semDuracao(Date.UTC(2027, 0, 1)), ["Farol", null, FORA_DA_LISTA]);
  assert.equal((await olhar(0, tocando(NA_HBO, "Farol", 40, 100))).naTv, `🟢 TV ativa agora, na HBO Max.\nVendo: Farol\n40 min de 1h40. ${FORA_DA_LISTA}`, "as versões até a 8 têm um lugar só para tudo");
  // A HBO Max dá o nome do episódio e, embaixo, o da série.
  const comLinha = async (mais, resto) => (await cartao(0, { ...NA_HBO, tocando: true, titulo: "A Ponte", mais, ...resto }))[0];
  assert.deepEqual([await comLinha("Ilha Deserta"), await comLinha("A Ponte"), await comLinha("Ilha", { temporada: 1, episodio: 2 })], ["A Ponte (Ilha Deserta)", "A Ponte", "A Ponte T1 E2 (Ilha)"]);
  assert.equal(await comLinha("Um canal de nome tão comprido que não cabe na linha de ninguém, nem na do celular deitado"), "A Ponte");

  // A LG só conta o aplicativo: o nome vem do que a pessoa disse que ia ver.
  const lg = (tv) => [{ tv: "TV da varanda", tipo: "lg", ...tv }];
  const [NO_MENU, NA_LG] = [lg({ ligada: true, app: "com.webos.app.home" }), lg({ ligada: true, app: "com.wbd.stream", nome: "HBO Max" })];
  const semNome = "Ela não me conta o nome do que está passando. Diga no Quero Ver o que é, e eu marco sozinho quando acabar.";
  assert.deepEqual([await cartao(1, NA_LG), await cartao(1, NO_MENU), await cartao(1, lg({ ligada: true, app: "youtube.leanback.v4", nome: "YouTube" }))], [["", null, semNome], ["", null, ""], ["", null, ""]]);
  await foiVer(DUNA, { em: 2 });
  assert.deepEqual(await cartao(2, NO_MENU, { sessao: 2 }), ["", null, "Para ver Duna, entre na HBO Max com o controle: eu conto e marco sozinho."]);
  await acompanhar(3, 33, NA_LG);
  const { cartoes, naTv } = await olhar(34, [...NA_LG, { ...QUARTO, ...NA_HBO }, { ...SALA, ligada: false }]);
  assert.deepEqual(cartoes.map(({ botoes, ...cartao }) => cartao), [
    { ativa: true, cor: VERDE, estado: "TV ativa agora, na HBO Max.", vendo: "Duna", foi: 20, texto: "31 min de 2h35. Marco sozinho quando acabar." },
    { ativa: true, cor: VERDE, estado: "Fire TV ativo agora, na HBO Max.", vendo: "", foi: null, texto: "" },
    { ativa: false, cor: VERMELHO, estado: "TV desligada.", vendo: "", foi: null, texto: "" },
  ]);
  assert.equal(naTv, "🟢 TV ativa agora, na HBO Max.\nVendo: Duna\n31 min de 2h35. Marco sozinho quando acabar.");
  assert.deepEqual(await cartao(35, NO_MENU), ["", null, "Duna: parado em 32 min. Volto a contar quando a TV estiver na HBO Max."], "o que ela deixou não é o que está na tela");
});

/* Decisão do Rafael: README.md, o cartão diz se o que passa na TV conta, e o Não sou eu está nele. */
test("o que passa na TV e não conta vem com o porquê, tocando ou em pausa, para quem não é a pessoa que vê não precisar fazer nada", async () => {
  const texto = async (minuto, tvs) => (await olhar(minuto, tvs, { versao: 20 })).cartoes.map((cartao) => cartao.texto);
  const naSala = (titulo, minuto, total, resto) => ({ ...SALA, ...tocando(NA_HBO, titulo, minuto, total, resto) });
  const outraDuna = { ...DARK, id: "serie-99", tmdb: 99, titulo: "Duna", original: "Duna", duracao: 20 };
  await porNaLista({ ...DUNA, estado: "visto" }, outraDuna, { ...DARK, titulo: "Parque", onde: { assinatura: [HBO] }, porTemporada: [[1, 2]], vistos: { 1: "1" } });
  assert.deepEqual(await texto(0, [naSala("Duna", 10, 155)]), ["10 min de 2h35. Você já viu este, então não marco nada."], "dos dois de mesmo nome, vale o de tempo mais perto");
  assert.deepEqual(await texto(1, [naSala("Duna", 10, 155, { tocando: false })]), ["Em pausa. 10 min de 2h35. Você já viu este, então não marco nada."]);
  assert.deepEqual(await texto(2, [naSala("Parque", 10, 50, { temporada: 1, episodio: 1 })]), ["10 min de 50 min. Você já viu este, então não marco nada."]);
  assert.deepEqual(await texto(3, [naSala("Parque", 1, 3)]), ["1 min de 3 min. Tem o nome de um da sua lista, mas parece outro vídeo. Não conto nem marco nada."], "o trailer dela");
  assert.deepEqual(await texto(4, [naSala("Parque", 10, 50, { tocando: false })]), ["Em pausa. 10 min de 50 min."], "este ainda conta, quando voltar a tocar");

  // Enquanto se acompanha uma TV, o que passa na outra não conta.
  const [daLista, daOutra] = [naSala("Parque", 10, 50), { ...QUARTO, ...tocando(NA_NETFLIX, "Farol", 30, 100) }];
  assert.deepEqual(await texto(5, [daOutra, daLista]), ["30 min de 1h40. Agora só conto o que passa na outra TV: TV da sala.", "10 min de 50 min. Marco sozinho quando acabar."]);
  // Com o nome que a pessoa deu a ela.
  const { dados } = await ajudante("olhou", { versao: 20, tvs: [{ tv: SALA.tv, tipo: SALA.tipo, apelido: "Varanda" }], olhadas: [daOutra, daLista].map((tv) => ({ em: as(5.5), ...tv })) });
  assert.match(dados.cartoes[0].texto, /só conto o que passa na outra TV: Varanda\.$/);
  // A outra que só está ligada não tem o que explicar.
  assert.deepEqual((await texto(6, [{ ...QUARTO, ...NA_HBO }, daLista]))[0], "");
});

test("o Não sou eu está no cartão do que conta como dela; depois dele, o cartão diz que não conta, e o Sou eu desfaz o toque errado", async () => {
  await porNaLista({ ...DARK, titulo: "Parque", onde: { assinatura: [HBO] }, porTemporada: [[1, 5]] });
  const naTv = (minuto) => [{ ...SALA, ...tocando(NA_HBO, `Parque: T1:E${1 + Math.floor(minuto / 50)}`, minuto % 50, 50) }];
  const oCartao = async (minuto, versao = 20) => (({ vendo, texto, botoes }) => ({ vendo, texto, botoes: botoes.filter(({ depurar }) => !depurar) }))((await olhar(minuto, naTv(minuto), { versao })).cartoes[0]);
  const vistos = async () => (await daLista(DARK)).vistos;
  const { avisos } = await acompanhar(0, 109, naTv, { versao: 20 });
  assert.deepEqual([avisos.map(([, titulo]) => titulo), await vistos()], [["Parque T1 E1 visto", "Parque T1 E2 visto"], { 1: "1-2" }]);
  const conta = await oCartao(110);
  const [naoSouEu] = conta.botoes;
  assert.deepEqual([conta.vendo, conta.texto, conta.botoes.length, naoSouEu.rotulo, naoSouEu.fazendo], ["Parque T1 E3", "10 min de 50 min. Marco sozinho quando acabar.", 1, "Não sou eu", "Um instante…"]);
  assert.deepEqual((await oCartao(110.1, 14)).botoes, [], "até a 14, o ajudante não sabe o que fazer com ele");

  await tocar(111, naoSouEu.toque);
  const depois = await oCartao(111.1);
  const [souEu] = depois.botoes;
  assert.deepEqual([depois.vendo, depois.texto, depois.botoes.length, souEu.rotulo], ["Parque: T1:E3", "11 min de 50 min. Você disse que não é você, então não conto nem marco nada.", 1, "Sou eu"]);
  assert.equal(await vistos(), undefined);

  // O toque errado: volta o que tinha sido marcado, e a conta segue. Agora foi ela quem disse que é ela.
  assert.deepEqual((await tocar(113, souEu.toque)).map(({ titulo }) => titulo), ["Parque T1 E1 e T1 E2 vistos"]);
  const voltou = await oCartao(113.1);
  assert.deepEqual([voltou.vendo, voltou.texto, voltou.botoes, await vistos()], ["Parque T1 E3", "13 min de 50 min. Marco sozinho quando acabar.", [], { 1: "1-2" }]);
  assert.deepEqual((await acompanhar(114, 151, naTv, { versao: 20 })).avisos.map(([, titulo]) => titulo), ["Parque T1 E3 visto"]);
});

test("o Sou eu vale só na TV dele: a outra, em que ela também disse que não era, continua sem contar", async () => {
  await porNaLista(DUNA, { ...DARK, titulo: "Parque", onde: { assinatura: [HBO] }, porTemporada: [[1, 5]] });
  const naSala = (minuto) => ({ ...SALA, ...tocando(NA_HBO, "Duna", 10 + minuto, 155) });
  const noQuarto = (minuto) => ({ ...QUARTO, ...tocando(NA_HBO, "Parque: T1:E1", 5 + minuto, 50) });
  const cartao = async (minuto, tvs, qual = 0) => (({ texto, botoes }) => ({ texto, dela: botoes.find(({ rotulo }) => /sou eu$/i.test(rotulo)) }))((await olhar(minuto, tvs, { versao: 20 })).cartoes[qual]);
  await tocar(1, (await cartao(0, [naSala(0)])).dela.toque);
  await tocar(3, (await cartao(2, [noQuarto(2)])).dela.toque);
  const nasDuas = (minuto) => [naSala(minuto), noQuarto(minuto)];
  const calada = await cartao(4, nasDuas(4));
  assert.equal(calada.dela.rotulo, "Sou eu");
  await tocar(5, calada.dela.toque);
  assert.match((await cartao(6, nasDuas(6))).texto, /^16 min de 2h35\. Marco sozinho/);
  await dono("PUT", "vendo", { em: as(7), t: null });
  const aOutra = await cartao(8, [noQuarto(8)]);
  assert.deepEqual([aOutra.texto, aOutra.dela.rotulo], ["13 min de 50 min. Você disse que não é você, então não conto nem marco nada.", "Sou eu"]);
});

test("na dúvida, as respostas estão no cartão; o episódio, quem pergunta é o app; e o Sou eu depois do Não sou eu já é a resposta", async () => {
  await porNaLista(DUNA);
  const rotulos = ({ cartoes: [{ botoes }] }) => botoes.filter(({ depurar }) => !depurar).map(({ rotulo, abrir }) => [rotulo, ...(abrir ? [abrir] : [])]);
  const toqueDe = ({ cartoes: [{ botoes }] }, qual) => botoes.find(({ rotulo }) => rotulo === qual).toque;
  // O tempo não é o do filme: pode ser outro de mesmo nome.
  const naTv = (minuto) => [{ ...SALA, ...tocando(NA_HBO, "Duna", minuto, 135) }];
  const duvida = await olhar(10, naTv(10), { versao: 20 });
  assert.deepEqual([duvida.cartoes[0].texto, rotulos(duvida)], ["É você que está vendo? Sem resposta, guardo o que passar e pergunto no fim.", [["Sou eu"], ["Não sou eu"]]]);
  await tocar(11, toqueDe(duvida, "Não sou eu"));
  const calado = await olhar(12, naTv(12), { versao: 20 });
  assert.deepEqual(rotulos(calado), [["Sou eu"]]);
  assert.deepEqual(await tocar(13, toqueDe(calado, "Sou eu")), []);
  const voltou = await olhar(14, naTv(14), { versao: 20 });
  assert.deepEqual([voltou.cartoes[0].texto, rotulos(voltou), voltou.fixo.titulo], ["14 min de 2h15. Marco sozinho quando acabar.", [], "Duna na TV"]);
  await dono("PUT", "vendo", { em: as(15), t: null });

  // Na TV que só diz o streaming, a série pode já estar noutro episódio, e o que ela vê em vez disso, ela diz no Quero Ver.
  const serie = { ...DARK, titulo: "Parque", onde: { assinatura: [HBO] }, porTemporada: [[1, 5]] };
  await porNaLista(serie);
  await foiVer(serie, { em: 100, partes: episodios([1, 1], [1, 2], [1, 3]) });
  const naLg = [{ tv: "TV da varanda", tipo: "lg", ligada: true, app: "com.wbd.stream", nome: "HBO Max" }];
  await acompanhar(100, 110, naLg, { sessao: 100, versao: 10 });
  await acompanhar(111, 155, [{ ...naLg[0], ligada: false }], { versao: 10 });
  const palpite = async (minuto) => rotulos(await olhar(minuto, naLg, { versao: 20 })).map(([rotulo]) => rotulo);
  await olhar(700, naLg, { versao: 10 });
  await olhar(713, naLg, { versao: 10 });
  assert.deepEqual(await palpite(714), ["Sou eu", "Não sou eu", "Ler o nome na tela da TV", "Dizer o que estou vendo"]);
  await acompanhar(715, 770, naLg, { versao: 10 });
  assert.deepEqual(await palpite(771), ["Responder no Quero Ver", "Não sou eu", "Ler o nome na tela da TV", "Dizer o que estou vendo"]);
});

test("o que é só um palpite vem como pergunta, e ninguém afirma que é o que passa na TV", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  const naLg = { tv: "TV da varanda", tipo: "lg", ligada: true, app: "com.wbd.stream", nome: "HBO Max" };
  await acompanhar(0, 30, [naLg], { sessao: 0 });
  await acompanhar(31, 75, [{ ...naLg, ligada: false }]);
  const { fixo, cartoes } = await acompanhar(600, 615, [naLg]);
  const [{ botoes, ...cartao }] = cartoes;
  assert.deepEqual([fixo.titulo, cartao], ["A TV está na HBO Max", { ativa: true, cor: VERDE, estado: "TV ativa agora, na HBO Max.", vendo: "", foi: null, texto: "É você que voltou a ver Duna? Sem resposta, guardo o que passar e pergunto no fim." }]);
  await tocar(616, acaoDe(fixo, "Sou eu"));
  assert.match((await olhar(616, [naLg])).naTv, /^🟢 TV ativa agora, na HBO Max\.\nVendo: Duna\n\d+ min de 2h35\. Marco sozinho quando acabar\.$/);
});

test("cada cartão da tela do ajudante traz o que se pode fazer: dizer o que é, ler na tela da LG, responder ou acertar o episódio", async () => {
  await porNaLista(DUNA, DARK);
  const naHbo = { ligada: true, app: "com.wbd.stream", nome: "HBO Max" };
  const [NA_LG, NA_SAMSUNG] = [{ tv: "TV da varanda", tipo: "lg", ...naHbo }, { tv: "TV da cozinha", tipo: "samsung", ...naHbo }];
  const botoes = async (minuto, tvs, opcoes) => (await olhar(minuto, tvs, opcoes)).cartoes.map((cartao) => cartao.botoes.map(({ rotulo, abrir, ler }) => [rotulo, abrir || Object.keys(ler)]));
  const [LER, DIZER] = [["Ler o nome na tela da TV", ["titulo", "texto"]], ["Dizer o que estou vendo", "#na-tv"]];
  assert.deepEqual(await botoes(0, [NA_LG, NA_SAMSUNG, { ...QUARTO, ...NA_HBO }, { ...NA_LG, app: "com.webos.app.home", nome: "" }, { ...NA_LG, app: "youtube.leanback.v4", nome: "YouTube" }]), [[LER, DIZER], [DIZER], [], [], []]);

  // Com ela dizendo que ia ver, só falta conferir; na série, ainda pode ser outro episódio.
  await foiVer(DUNA, { em: 1 });
  assert.deepEqual(await botoes(1, [NA_LG], { sessao: 1 }), [[["Conferir na tela da TV", ["titulo", "texto"]]]]);
  await foiVer(DARK, { em: 2, servicos: [HBO], partes: episodios([1, 1], [1, 2]) });
  assert.deepEqual(await botoes(2, [{ ...NA_LG, app: "com.webos.app.home", nome: "" }], { sessao: 2 }), [[]], "a TV ainda não chegou ao streaming");
  assert.deepEqual(await botoes(2.5, [NA_LG], { sessao: 2 }), [[["Conferir na tela da TV", ["titulo", "texto"]], ["É outro episódio", "#t-serie-70523"]]]);
  assert.deepEqual(await botoes(3, [{ ...NA_LG, ligada: false }, NA_SAMSUNG], { sessao: 2 }), [[], [["É outro episódio", "#t-serie-70523"]]]);

  // A TV que conta o nome não precisa de nada disso, a não ser que ele possa ser o de outro.
  assert.deepEqual(await botoes(60, [{ ...SALA, ...tocando(NA_HBO, "Duna", 40, 135) }]), [[["Responder no Quero Ver", "#t-filme-438631"]]]);
  assert.deepEqual(await botoes(61, [{ ...SALA, ...tocando(NA_NETFLIX, "Farol", 40, 100) }]), [[]]);
  await foiVer(DARK, { em: 120, partes: episodios([1, 1], [1, 2]) });
  const semOEpisodio = { ...SALA, ...tocando(NA_NETFLIX, "Dark", 10, 50) };
  assert.deepEqual(await botoes(120, [semOEpisodio], { sessao: 120 }), [[["É outro episódio", "#t-serie-70523"]]]);
  assert.deepEqual(await botoes(121, [{ ...semOEpisodio, tocando: false }], { sessao: 120 }), [[["É outro episódio", "#t-serie-70523"]]], "em pausa, também");
  assert.deepEqual(await botoes(122, [{ ...semOEpisodio, temporada: 1, episodio: 1 }], { sessao: 120 }), [[]]);
});

test("guarda, só em números, o que cada procura viu na rede, para descobrir por que uma TV não apareceu", async () => {
  const procurou = async (minuto, corpo) => {
    relogio(minuto);
    assert.equal((await ajudante("procurou", corpo)).status, 200);
  };
  await procurou(0, { responderam: { google: 1 }, portas: { lg: 2, samsung: 1, fire: "duas" }, dial: 3, fireTvs: 1, aparelhos: 9, endereco: "192.168.0.7" });
  await procurou(1, { portas: { fire: -1 } });
  const ler = async () => JSON.parse((await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = 'tv-procuras'").first()).valor);
  assert.deepEqual(await ler(), [
    { em: as(0), responderam: [1, 0, 0, 0], portas: [0, 2, 1, 0], dial: 3, fireTvs: 1, aparelhos: 9 },
    { em: as(1), responderam: [0, 0, 0, 0], portas: [0, 0, 0, 0], dial: 0, fireTvs: 0, aparelhos: 0 },
  ]);
  for (let n = 2; n < 25; n++) await procurou(n, {});
  assert.deepEqual([(await ler()).length, (await ler()).at(-1).em], [20, as(24)]);
});

test("guarda o que a TV foi contando, uma linha a cada mudança, para descobrir como cada aplicativo fala", async () => {
  const cru = (tv) => ({ ...tv, cru: JSON.stringify(tv) });
  await acompanhar(0, 5, cru(NO_INICIO));
  await acompanhar(6, 9, cru({ ligada: true, app: "br.com.netmovies.tv" }));
  await acompanhar(10, 12, cru(tocando(NA_HBO, "Duna", 1, 155)));
  const ler = async (nome) => JSON.parse((await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = ?1").bind(nome).first()).valor);
  assert.deepEqual((await ler("tv-contou")).map((o) => [(o.em - OITO) / UM_MINUTO, o.app, o.titulo]), [[0, NO_INICIO.app, ""], [6, "br.com.netmovies.tv", ""], [10, NA_HBO.app, "Duna"]]);
  assert.deepEqual((await ler("tv-cru")).map(([, { cru: guardado }]) => JSON.parse(guardado).app), [NO_INICIO.app, "br.com.netmovies.tv", NA_HBO.app]);

  // Com duas TVs, cada uma muda na sua vez.
  await acompanhar(13, 15, [cru({ ...SALA, ...NA_NETFLIX }), cru({ ...QUARTO, ...NA_NETFLIX })]);
  await acompanhar(16, 18, [cru({ ...SALA, ...NA_NETFLIX }), cru({ ...QUARTO, ligada: false })]);
  assert.deepEqual((await ler("tv-contou")).slice(3).map((o) => [(o.em - OITO) / UM_MINUTO, o.tv, o.ligada]), [[13, "TV da sala", true], [13, "TV do quarto", true], [16, "TV do quarto", false]]);
  assert.deepEqual((await ler("tv-cru")).slice(3).map(([, { cru: guardado }]) => JSON.parse(guardado).tipo), ["google", "fire", "fire"], "o mesmo aplicativo fala de outro jeito noutra marca");

  // A TV fora de alcance é uma notícia só, mesmo com o celular saindo de outra porta a cada vez.
  await acompanhar(19, 25, (minuto) => ({ ...QUARTO, erro: `failed to connect to /192.168.0.9 (port 3000) from /192.168.0.7 (port ${38000 + minuto})` }));
  await acompanhar(26, 27, { ...QUARTO, erro: "outro-wifi" });
  assert.deepEqual((await ler("tv-contou")).slice(6).map((o) => (o.em - OITO) / UM_MINUTO), [19, 26]);

  // O que respondeu a que não soube dizer o nome do Wi-Fi entra uma vez, para se descobrir como perguntar a ela.
  const disse = (rede) => ({ ...QUARTO, ligada: true, app: "netflix", ...(rede && { rede }) });
  for (const [minuto, rede] of [[28], [29, "404 no such service"], [30, "404 no such service"], [31], [90, "404 outra vez"]]) await olhar(minuto, disse(rede), { sessao: null });
  assert.deepEqual((await ler("tv-contou")).slice(8).map((o) => [(o.em - OITO) / UM_MINUTO, o.rede]), [[28, undefined], [29, "404 no such service"]]);
});

test("guarda cada vez em que o celular não deixou o ajudante acordar, para saber se um silêncio dele era só a TV desligada", async () => {
  const contar = async (minuto, parado) => {
    relogio(minuto);
    assert.equal((await ajudante("olhou", { parado, tvs: [], olhadas: [] })).status, 200);
  };
  const ler = async () => JSON.parse((await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = 'ajudante-parado'").first())?.valor ?? "null");
  for (const nada of [undefined, null, "ontem", {}, { de: "ontem", ate: as(0) }]) await contar(0, nada);
  assert.equal(await ler(), null);
  const noite = { de: as(-600), ate: as(-1) };
  // Ele conta a última até a pessoa fazer os ajustes: é uma vez só.
  await contar(1, noite);
  await contar(2, noite);
  assert.deepEqual(await ler(), [noite]);
  for (let n = 3; n < 25; n++) await contar(n, { de: as(n - 60), ate: as(n) });
  assert.deepEqual([(await ler()).length, (await ler()).at(-1)], [20, { de: as(-36), ate: as(24) }]);
});

test("longe de casa, conta a TV que está perto do celular, e diz como está cada uma", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  const longe = { ...SALA, erro: "outro-wifi" };
  const inicio = await olhar(0, [longe, { ...QUARTO, ...NO_INICIO }], { sessao: 0 });
  assert.deepEqual([inicio.tvs, inicio.fixo.texto], [["⚪ Está em outro Wi-Fi.", "🟡 Fire TV conectado, em espera.\nPara ver Duna, entre na HBO Max com o controle: eu conto e marco sozinho."], `TV do quarto ${COM_O_CONTROLE}`]);
  assert.equal((await dono("GET", "ajudante")).ligados[0].tv, "TV da sala, TV do quarto");
  assert.deepEqual((await acompanhar(1, 160, [longe, { ...QUARTO, ...NA_HBO }])).avisos, [[156, "Duna foi para Já vi"]]);
});

/** Uma olhada da versão 5 em diante, que diz também as TVs que a pessoa quer que ele olhe, cada uma com o nome que ela lhe deu. */
const olharNelas = async (minuto, olhadas, { quem = ajudante, tvs = olhadas, celular, sessao = null } = {}) => {
  relogio(minuto);
  const { status, dados } = await quem("olhou", {
    versao: 5, celular, sessao: sessao === null ? null : as(sessao), tvs: tvs.map(({ tv, tipo, apelido }) => ({ tv, tipo, apelido })), olhadas: olhadas.map(({ apelido, ...uma }) => ({ em: as(minuto), ...uma })),
  });
  assert.equal(status, 200);
  return dados;
};

test("os nomes que a pessoa deu às TVs e o do celular aparecem no app; sem nenhuma TV para olhar, ele só conta isso", async () => {
  const noApp = async () => (({ nome, tv, tipo, versao }) => [nome, tv, tipo, versao])((await dono("GET", "ajudante")).ligados[0]);
  await olharNelas(0, [{ ...SALA, ...NO_INICIO, apelido: "Sala" }, { ...QUARTO, ...NO_INICIO, apelido: "" }], { celular: "POCO da Ana" });
  assert.deepEqual(await noApp(), ["POCO da Ana", "Sala, TV do quarto", "google, fire", 5]);
  // A olhada que ficou sem internet é de quando ele ainda olhava as duas.
  await olharNelas(1, [{ ...SALA, ...NO_INICIO }, { ...QUARTO, ...NO_INICIO }], { tvs: [{ ...QUARTO, apelido: "Quarto da Ana" }] });
  assert.deepEqual(await noApp(), ["POCO da Ana", "Quarto da Ana", "fire", 5], "sem o nome do celular, fica o de antes");
  assert.deepEqual(await olharNelas(2, []), { fixo: null, avisos: [], espera: null, dormir: 900, abrirNaTv: null, cartoes: [], nenhuma: "", tvs: [] });
  assert.deepEqual(await noApp(), ["POCO da Ana", "", "", 5]);
  for (const torto of [{ tvs: "nenhuma", olhadas: [] }, { tvs: [], olhadas: "nenhuma" }]) assert.equal((await ajudante("olhou", torto)).status, 400);
  assert.equal((await ajudante("olhou", { tvs: [null, { tv: 5 }], olhadas: [] })).status, 200);
});

test("a pessoa desliga a TV em que via algo: ele para de contar, e o filme continua dali quando ela voltar; as outras TVs e o outro celular não mexem nisso", async () => {
  await porNaLista(DUNA);
  const [naSala, noQuarto] = [{ ...SALA, ...NA_HBO }, { ...QUARTO, ...NO_INICIO }];
  const doBruno = await ligado("Celular do Bruno");
  const dizeres = async (minuto, olhadas, opcoes) => (await olharNelas(minuto, olhadas, opcoes)).fixo?.texto;
  const situacao = async (minuto) => (await dono("GET", `ajudante?em=${as(minuto)}`)).situacao;
  await foiVer(DUNA);
  assert.equal(await dizeres(0, [noQuarto, { ...SALA, ...NO_INICIO }], { sessao: 0 }), `TV do quarto ${COM_O_CONTROLE}`);
  assert.equal(await dizeres(1, [{ ...SALA, ...NO_INICIO }]), `TV da sala ${COM_O_CONTROLE}`, "antes de ele aparecer numa TV, qualquer uma serve");
  for (let minuto = 2; minuto <= 30; minuto++) await olharNelas(minuto, [noQuarto, naSala]);
  assert.equal(await dizeres(31, [naSala]), `29 min de 2h35. ${PELO_RELOGIO}`, "a outra desligada não muda nada");
  await olharNelas(32, [noQuarto], { quem: doBruno });
  assert.equal(await situacao(0), "vendo");
  assert.equal(await dizeres(33, [noQuarto]), undefined);
  assert.equal(await situacao(0), "acabou");

  // De novo, agora com a última que ele olhava.
  await foiVer(DUNA, { em: 40 });
  assert.equal(await dizeres(40, [naSala], { sessao: 40 }), `30 min de 2h35. ${PELO_RELOGIO}`);
  await olharNelas(41, []);
  assert.equal(await situacao(40), "acabou");
  // As versões até a 4, que não dizem quais são, só deixam de olhar a que a pessoa tirou.
  await foiVer(DUNA, { em: 50 });
  await olhar(50, [noQuarto, naSala], { sessao: 50 });
  await olhar(51, [noQuarto]);
  assert.equal(await situacao(50), "acabou");
  assert.equal((await daLista(DUNA)).estado, "quero");
  // Quem liga a chave de novo quer que ele volte a olhar: a TV que diz o filme é seguida sem ela tocar em nada, e é ela.
  const dizOFilme = (m) => [{ ...SALA, ...tocando(NA_HBO, "Duna", m, 155) }];
  await foiVer(DUNA, { em: 60 });
  await olharNelas(60, dizOFilme(40), { sessao: 60 });
  await olharNelas(61, []);
  assert.equal((await olharNelas(62, dizOFilme(42))).fixo.titulo, "Duna na TV");
});

test("com outra pessoa vendo a outra TV, segue a de quem tocou, também em pausa ou sem responder; quem muda de TV continua contando", async () => {
  const conta = async (...olhadas) => (await acompanhar(...olhadas)).fixo.texto;
  const noQuarto = { ...QUARTO, ...NA_NETFLIX };
  await foiVer(DUNA);
  assert.equal(await conta(0, 10, [noQuarto, { ...SALA, ...NA_HBO }], { sessao: 0 }), `10 min de 2h35. ${PELO_RELOGIO}`);
  assert.equal(await conta(11, 15, [noQuarto, { ...SALA, ...NA_HBO, tocando: false }]), "Em pausa, em 11 min. Volto a contar quando você der o play.");
  assert.equal(await conta(16, 20, [noQuarto, { ...SALA, ...NA_HBO }]), "15 min de 2h35. Marco sozinho quando acabar.");
  assert.equal(await conta(21, 21, [{ ...QUARTO, ligada: false }, { ...SALA, erro: "sem resposta" }]), "15 min de 2h35. Marco sozinho quando acabar.");
  assert.equal(await conta(22, 22, [{ ...QUARTO, ligada: false }, { ...SALA, erro: "sem resposta" }]), "TV desligada. Você parou em 15 min, e eu continuo daí quando ela ligar.");
  assert.equal(await conta(23, 23, [{ ...QUARTO, ligada: false }, { ...SALA, ...NA_HBO }]), `18 min de 2h35. ${PELO_RELOGIO}`);
  // O aplicativo que ninguém conhece só vale na TV em que ela estava.
  assert.equal(await conta(24, 30, [{ ...QUARTO, ligada: true, app: "com.exemplo.jogo" }, { ...SALA, ligada: false }]), "TV desligada. Você parou em 19 min, e eu continuo daí quando ela ligar.");
  assert.equal(await conta(31, 40, [{ ...QUARTO, ...NA_HBO }, { ...SALA, ligada: false }]), `28 min de 2h35. ${PELO_RELOGIO}`);
  // As duas no mesmo streaming: a que ela via antes, se não está em pausa.
  assert.equal(await conta(41, 41, [{ ...SALA, ...NA_HBO }, { ...QUARTO, ...NA_HBO, tocando: true, posicao: 90 * UM_MINUTO }]), "1h30 de 2h35. Marco sozinho quando acabar.");
  assert.equal(await conta(42, 42, [{ ...SALA, ...NA_HBO, tocando: true, posicao: 100 * UM_MINUTO }, { ...QUARTO, ...NA_HBO, tocando: false, posicao: 90 * UM_MINUTO }]), "1h40 de 2h35. Marco sozinho quando acabar.");
  assert.equal(await conta(43, 43, [{ ...SALA, erro: "sem resposta" }, { ...QUARTO, ...NA_HBO, tocando: true, posicao: 110 * UM_MINUTO }]), "1h50 de 2h35. Marco sozinho quando acabar.");
});

test("no começo, a TV que está no streaming certo ou diz o nome do filme passa na frente das outras", async () => {
  await foiVer(DUNA);
  const jogo = { ...QUARTO, ligada: true, app: "com.exemplo.jogo" };
  const dizeres = async (minuto, ...tvs) => (await olhar(minuto, tvs)).fixo.texto;
  assert.equal(await dizeres(0, { ...SALA, erro: "outro-wifi" }, { ...QUARTO, erro: "sem resposta" }), "Não achei nenhuma TV neste Wi-Fi. Ligue a sua, com o celular no mesmo Wi-Fi dela, e eu começo a contar.");
  assert.equal(await dizeres(1, { ...QUARTO, erro: "sem resposta" }, { ...SALA, ligada: false }), "TV da sala está desligada. Ligue, e eu começo a contar.");
  assert.equal(await dizeres(2, jogo, { ...SALA, ...NA_HBO, tocando: true, posicao: 60 * UM_MINUTO }), "1h de 2h35. Marco sozinho quando acabar.");
  assert.equal(await dizeres(3, jogo, { ...SALA, ...NA_HBO, tocando: false, posicao: 61.6 * UM_MINUTO }), "Em pausa, em 1h02. Volto a contar quando você der o play.");

  await foiVer(DUNA, { em: 10 });
  assert.equal(await dizeres(10, { ...QUARTO, ...NA_HBO }, { ...SALA, ...tocando(NA_HBO, "Duna", 90, 155) }), "1h30 de 2h35. Marco sozinho quando acabar.");
});

test("sem ninguém avisar, qualquer uma das TVs pode dizer o que está na lista; no meio de um título, a outra só depois de um tempo sem ele", async () => {
  await porNaLista(DUNA, { ...DUNA, id: "filme-120", tmdb: 120, titulo: "O Senhor dos Anéis", original: "The Lord of the Rings", duracao: 158, onde: { assinatura: [NETFLIX] } });
  const noQuarto = (m) => ({ ...QUARTO, ...tocando(NA_NETFLIX, "O Senhor dos Anéis", m, 158) });
  const naSala = (m) => ({ ...SALA, ...tocando(NA_HBO, "Duna", m, 155) });
  const titulo = async (...olhadas) => (await acompanhar(...olhadas)).fixo.titulo;
  assert.equal(await titulo(0, 5, (m) => [{ ...QUARTO, ...NA_NETFLIX }, naSala(m)]), "Duna na TV");
  assert.equal(await titulo(6, 20, (m) => [noQuarto(m), naSala(m)]), "Duna na TV");
  const soNoQuarto = (m) => [{ ...SALA, ...NO_INICIO }, noQuarto(m)];
  assert.equal(await titulo(21, 30, soNoQuarto), "Duna na TV", "quem saiu do filme por um minuto não trocou de filme");
  assert.equal(await titulo(31, 31, soNoQuarto), "O Senhor dos Anéis na TV");
  // Quando ela disse que é ela, o filme em pausa espera mais.
  await foiVer({ ...DUNA, id: "filme-120", titulo: "O Senhor dos Anéis", duracao: 158 }, { em: 32, servicos: [NETFLIX] });
  assert.equal(await titulo(32, 32, soNoQuarto, { sessao: 32 }), "O Senhor dos Anéis na TV");
  const voltou = (m) => [{ ...QUARTO, ...NO_INICIO }, naSala(m)];
  assert.equal(await titulo(33, 72, voltou), "O Senhor dos Anéis na TV");
  assert.equal(await titulo(73, 73, voltou), "Duna na TV");
});
