/**
 * Quem estava vendo: o que a TV diz pelo nome conta como da pessoa, com um toque para dizer que não era ela; o que pode ser outra coisa
 * fica guardado, e só vai para a lista com a resposta dela.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { andamento } from "../publico/js/episodios.js";
import { deQuandoAQuando } from "../servidor/brasilia.js";
import {
  DARK, DESLIGADA, DUNA, HBO, NA_HBO, NO_INICIO, PELO_RELOGIO, QUARTO, UM_MINUTO, acaoDe, acompanhar, ambiente, as, daLista, dono, foiVer, olhar, porNaLista, relogio, tocando, tocar,
} from "./sala_da_tv.mjs";

const UMA_HORA = 60;
const UM_DIA = 24 * UMA_HORA;
const MATRIX = { ...DUNA, id: "filme-603", tmdb: 603, titulo: "Matrix", original: "The Matrix", duracao: 136 };
const ANEIS = { ...DUNA, id: "filme-120", tmdb: 120, titulo: "O Senhor dos Anéis", original: "", duracao: 179 };
/** Uma série de episódios de vinte minutos, no mesmo streaming dos filmes. */
const PARQUE = { ...DARK, id: "serie-2190", tmdb: 2190, titulo: "Parque", duracao: 20, porTemporada: [[1, 13], [2, 40]], onde: { assinatura: [HBO] } };
/** O tempo da ficha não é o do vídeo: pode ser outro título de mesmo nome, e ele pergunta. */
const DUVIDOSOS = [DUNA, MATRIX, ANEIS].map((t) => ({ ...t, duracao: Math.round(t.duracao * 1.2) }));
const OUTRO_PARQUE = { ...PARQUE, duracao: 50 };
const daSerie = (temporada, ...numeros) => numeros.map((episodio) => ({ temporada, episodio, ms: 20 * UM_MINUTO }));
/** A LG e a Samsung só dizem o streaming que está aberto. */
const NA_LG = { ligada: true, app: "com.hbo.hbomax", nome: "HBO Max" };
/** Quantos minutos a TV fica no streaming antes de ele perguntar se é o que ela parou ali: até lá, ela pode estar escolhendo. */
const ESCOLHER = 12;

const oApp = () => dono("GET", "ajudante");
/** Ela mexeu no título pelo app. */
const mudarNoApp = (minuto, t) => dono("POST", "trocar", { desde: 0, mudancas: [{ id: `titulos/${t.id}`, dados: t, mudou: as(minuto) }] });
const responder = async (n, resposta, marcou) => assert.deepEqual(await dono("POST", "ajudante/era", { n, resposta, marcou }), { ok: true });
const vistosDe = async (t) => (await daLista(t)).vistos ?? null;

/** Uma noite de três filmes seguidos: das 20h às 3h30. */
const TRES_FILMES = (m) => (m < 156 ? tocando(NA_HBO, "Duna", m, 156) : m < 292 ? tocando(NA_HBO, "Matrix", m - 156, 136) : m < 450 ? tocando(NA_HBO, "O Senhor dos Anéis", m - 292, 179) : DESLIGADA);
const estadosDe = (...titulos) => Promise.all(titulos.map(async (t) => (await daLista(t)).estado));

/* Decisão do Rafael: README.md, o que passa na TV conta sozinho. */
test("três filmes seguidos sem ninguém dizer nada: cada um vai para Já vi quando acaba, e o aviso dos da madrugada espera a manhã", async () => {
  await porNaLista(DUNA, MATRIX, ANEIS);
  // Sozinho, o celular só olha de 15 em 15 minutos.
  const achou = await olhar(12, TRES_FILMES(12));
  assert.deepEqual([achou.fixo.titulo, achou.fixo.texto, achou.espera], ["Duna na TV", "12 min de 2h36. Marco sozinho quando acabar.", 20]);
  assert.deepEqual(achou.fixo.botoes.map(([nome]) => nome), ["Não sou eu"]);
  assert.deepEqual((await acompanhar(13, 460, TRES_FILMES)).avisos, [[156, "Duna foi para Já vi"]]);
  assert.deepEqual(await estadosDe(DUNA, MATRIX, ANEIS), ["visto", "visto", "visto"]);
  assert.deepEqual((await oApp()).passou, [], "não há o que perguntar");

  const { avisos } = await olhar(UM_DIA, NO_INICIO);
  assert.deepEqual(avisos.map(({ titulo, botoes }) => [titulo, botoes.map(([nome]) => nome)]), [["Matrix foi para Já vi", ["Não era eu", "Gostei", "Não gostei"]], ["O Senhor dos Anéis foi para Já vi", ["Não era eu", "Gostei", "Não gostei"]]]);
  assert.deepEqual((await olhar(UM_DIA + 1, NO_INICIO)).avisos, [], "uma vez só");
  // O filme do meio da noite, com outro visto depois dele.
  await tocar(UM_DIA + 2, acaoDe(avisos[0], "Não era eu"));
  assert.deepEqual(await estadosDe(DUNA, MATRIX, ANEIS), ["visto", "quero", "visto"]);
  await tocar(UM_DIA + 2, acaoDe(avisos[0], "Não era eu"));
  assert.deepEqual(await estadosDe(DUNA, MATRIX, ANEIS), ["visto", "quero", "visto"], "o segundo toque não mexe em nada");
});

test("o Não sou eu, no meio da maratona de outra pessoa, tira tudo o que foi marcado naquela vez, e só isso", async () => {
  const noEpisodio = (m) => tocando(NA_HBO, `Parque: T1:E${2 + Math.floor(m / 20)}`, (m % 20) + 1, 20);
  await porNaLista({ ...PARQUE, vistos: { 1: "1" } }, DUNA);
  const { fixo, avisos } = await acompanhar(0, 45, noEpisodio);
  assert.deepEqual([avisos, fixo.titulo], [[[20, "Parque T1 E2 visto"], [40, "Parque T1 E3 visto"]], "Parque T1 E4 na TV"]);
  const { naTv } = await oApp();
  assert.deepEqual([naTv.texto, naTv.duvida, naTv.negar.respostas], ["6 min de 20 min. Marco sozinho quando acabar.", null, [["Não sou eu", "nao"]]]);
  await responder(naTv.negar.n, "nao");
  assert.deepEqual([await vistosDe(PARQUE), (await oApp()).naTv, (await oApp()).parou], [{ 1: "1" }, null, {}]);

  // Ninguém mais conta aquilo enquanto a TV continuar nele, com uma pausa de meia hora no meio.
  for (const minuto of [46, 60, 75, 105, 120]) assert.equal((await olhar(minuto, noEpisodio(minuto))).fixo, null, String(minuto));
  assert.deepEqual(await vistosDe(PARQUE), { 1: "1" });
  assert.equal((await olhar(121, tocando(NA_HBO, "Duna", 1, 155))).fixo.titulo, "Duna na TV", "outro título pode ser dela");
  await acompanhar(122, 162, DESLIGADA);
  assert.equal((await olhar(163, noEpisodio(63))).fixo.titulo, "Parque T1 E5 na TV");
});

test("o que outra pessoa largou no meio não fica como o lugar em que ela parou, se ela disser que não era ela", async () => {
  await porNaLista(DUNA, PARQUE);
  await foiVer(PARQUE, { partes: daSerie(1, 1, 2) });
  await acompanhar(0, 9, NA_HBO, { sessao: 0 });
  await acompanhar(10, 50, DESLIGADA);
  const onde = async () => Object.entries((await oApp()).parou).map(([id, { episodio, visto }]) => [id, episodio, visto / UM_MINUTO]);
  assert.deepEqual(await onde(), [[PARQUE.id, 1, 10]]);

  /** A TV passa `naTv` por meia hora e é desligada. Devolve o aviso de que parou. */
  const largar = async (de, naTv) => {
    await acompanhar(de, de + 9, (m) => naTv(m - de + 1));
    const avisos = [];
    for (let minuto = de + 10; minuto <= de + 25; minuto++) avisos.push(...(await olhar(minuto, DESLIGADA)).avisos);
    assert.equal(avisos.length, 1);
    return avisos[0];
  };
  const filme = await largar(1000, (m) => tocando(NA_HBO, "Duna", m, 155));
  assert.deepEqual([filme.titulo, filme.texto, filme.botoes.map(([nome]) => nome)], ["Duna parou em 11 min", "Quando você voltar a ver, continuo daí.", ["Não era eu"]]);
  assert.deepEqual(await onde(), [[PARQUE.id, 1, 10], [DUNA.id, undefined, 11]]);
  await tocar(1030, acaoDe(filme, "Não era eu"));
  assert.deepEqual(await onde(), [[PARQUE.id, 1, 10]]);
  const serie = await largar(1100, (m) => tocando(NA_HBO, "Parque: T1:E2", m, 20));
  assert.deepEqual([serie.titulo, await onde()], ["Parque T1 E2 parou em 11 min", [[PARQUE.id, 2, 11]]]);
  await tocar(1130, acaoDe(serie, "Não era eu"));
  assert.deepEqual(await onde(), [[PARQUE.id, 1, 10]], "volta para onde ela tinha ficado");
});

test("de dois títulos da lista com o mesmo nome, vale o que tem o tempo do vídeo", async () => {
  const [de1994, de2019] = [[88, 8587], [118, 420818]].map(([duracao, tmdb]) => ({ ...DUNA, id: `filme-${tmdb}`, tmdb, titulo: "O Rei Leão", original: "The Lion King", duracao }));
  await porNaLista(de1994, de2019);
  await acompanhar(0, 121, (m) => (m < 118 ? tocando(NA_HBO, "O Rei Leão", m, 118) : NO_INICIO));
  assert.deepEqual(await estadosDe(de1994, de2019), ["quero", "visto"]);
});

test("com que tempo o que a TV diz pelo nome é com certeza o da lista, e com qual ele pergunta", async () => {
  const curto = { ...DUNA, id: "filme-1", tmdb: 1, titulo: "Curto", original: "", duracao: 7 };
  const semTempo = { ...DUNA, id: "filme-2", tmdb: 2, titulo: "Sem Tempo", original: "", duracao: undefined };
  await porNaLista(DUNA, PARQUE, curto, semTempo);
  const desconhecido = { ligada: true, app: "com.exemplo.tocador" };
  let minuto = 0;
  for (const [esperado, tv, titulo, total] of [
    ["conta", NA_HBO, "Duna", 163], ["pergunta", NA_HBO, "Duna", 166], ["conta", NA_HBO, "Duna", 147], ["pergunta", NA_HBO, "Duna", 144], ["nada", NA_HBO, "Duna", 100],
    ["conta", desconhecido, "Duna", 155], ["pergunta", desconhecido, "Duna", 140],
    ["conta", NA_HBO, "Curto", 8], ["pergunta", NA_HBO, "Curto", 8.5],
    ["conta", NA_HBO, "Parque", 44], ["pergunta", NA_HBO, "Parque", 45], ["conta", NA_HBO, "Parque", 10], ["pergunta", NA_HBO, "Parque", 9], ["nada", NA_HBO, "Parque", 2],
    ["conta", NA_HBO, "Sem Tempo", 110], ["pergunta", desconhecido, "Sem Tempo", 110],
  ]) {
    const { fixo } = await olhar(minuto, tocando(tv, titulo, 1, total));
    assert.equal(!fixo ? "nada" : fixo.titulo.endsWith("?") ? "pergunta" : "conta", esperado, `${titulo}, ${total} min`);
    if (fixo) await tocar(minuto, acaoDe(fixo, "Não sou eu"));
    minuto += 60;
  }
  // Sem ela dizer o tempo, basta estar num streaming que o tem.
  for (const [titulo, tv] of [["Duna na TV", NA_HBO], ["Duna na TV?", desconhecido]]) {
    const { fixo } = await olhar(minuto, { ...tv, tocando: true, titulo: "Duna" });
    assert.equal(fixo.titulo, titulo);
    await tocar(minuto, acaoDe(fixo, "Não sou eu"));
    minuto += 60;
  }
});

test("quem diz que o episódio é outro disse que é ela: no lugar do Não sou eu, volta o Parar, e o Não era eu do que já saiu é só dele", async () => {
  await porNaLista(PARQUE);
  const naTv = (m) => tocando(NA_HBO, "Parque", (m % 20) + 1, 20);
  await acompanhar(0, 19, naTv);
  const { avisos: [marcou], fixo } = await olhar(20, naTv(20));
  assert.deepEqual([marcou.titulo, fixo.botoes.map(([nome]) => nome)], ["Parque T1 E1 visto", ["Não sou eu"]]);
  await dono("PUT", "vendo", { trocar: true, t: PARQUE, servicos: [HBO], partes: daSerie(2, 5, 6, 7) });
  const depois = await acompanhar(21, 41, naTv);
  assert.deepEqual([depois.avisos, depois.fixo.titulo, depois.fixo.botoes, (await oApp()).naTv.negar], [[[40, "Parque T2 E5 visto"]], "Parque T2 E6 na TV", [["Parar", "parar"]], null]);
  assert.deepEqual(await vistosDe(PARQUE), { 1: "1", 2: "5" });
  await tocar(41, acaoDe(marcou, "Não era eu"));
  assert.deepEqual([await vistosDe(PARQUE), (await olhar(42, naTv(42))).fixo?.titulo], [{ 2: "5" }, "Parque T2 E6 na TV"]);
});

/* Decisão do Rafael: README.md, a TV com outra pessoa. */
test("o que ela disse que ia ver não se nega, e o que veio depois na mesma TV, sim, também quando volta a ele depois de parar", async () => {
  await porNaLista(DUNA, MATRIX);
  const botoesDo = ({ fixo }) => [fixo.titulo, fixo.botoes.map(([nome]) => nome)];
  await foiVer(DUNA);
  assert.deepEqual(botoesDo(await acompanhar(0, 154, (m) => tocando(NA_HBO, "Duna", m, 155), { sessao: 0 })), ["Duna na TV", ["Parar"]]);
  assert.deepEqual(botoesDo(await acompanhar(155, 180, (m) => tocando(NA_HBO, "Matrix", m - 154, 136))), ["Matrix na TV", ["Não sou eu"]]);
  await acompanhar(181, 220, DESLIGADA);
  const { avisos: [parou] } = await olhar(221, DESLIGADA);
  assert.deepEqual([parou.titulo, parou.botoes.map(([nome]) => nome)], ["Matrix parou em 27 min", ["Não era eu"]], "quem sai da TV por meia hora ainda é ela");
  assert.deepEqual(botoesDo(await olhar(230, tocando(NA_HBO, "Matrix", 26, 136))), ["Matrix na TV", ["Não sou eu"]]);
});

test("outra pessoa trocou o que ela via: o Não sou eu tira da lista o que foi marcado dali em diante, e o Sou eu o põe de volta", async () => {
  await porNaLista(DUNA, PARQUE);
  const noEpisodio = (m) => tocando(NA_HBO, `Parque: T1:E${1 + Math.floor((m - 30) / 20)}`, ((m - 30) % 20) + 1, 20);
  await foiVer(DUNA);
  const { avisos } = await acompanhar(0, 75, (m) => (m < 30 ? tocando(NA_HBO, "Duna", m + 1, 155) : noEpisodio(m)), { sessao: 0, versao: 20 });
  assert.deepEqual(avisos, [[50, "Parque T1 E1 visto"], [70, "Parque T1 E2 visto"]]);
  const { naTv: { negar } } = await oApp();
  await responder(negar.n, "nao");
  const { fixo, cartoes: [{ botoes }] } = await olhar(76, noEpisodio(76), { versao: 20 });
  assert.deepEqual([await vistosDe(PARQUE), fixo, (await oApp()).parou[DUNA.id].visto / UM_MINUTO], [null, null, 30], "Duna continua onde ela o deixou");
  await tocar(77, botoes.find(({ rotulo }) => rotulo === "Sou eu").toque);
  assert.deepEqual(await vistosDe(PARQUE), { 1: "1-2" });
  assert.deepEqual((await olhar(78, noEpisodio(78), { versao: 20 })).fixo.botoes.map(([nome]) => nome), ["Encerrar"], "ela já disse");
});

test("quem nunca disse que era ela continua podendo dizer que não é quando a TV volta ao mesmo, e o que ela tinha parado antes fica", async () => {
  await porNaLista(DUNA, PARQUE);
  await foiVer(PARQUE, { partes: daSerie(1, 1, 2) });
  await acompanhar(0, 9, NA_HBO, { sessao: 0 });
  await acompanhar(10, 50, DESLIGADA);
  const noEpisodio = (m) => tocando(NA_HBO, "Parque: T1:E2", m, 20);
  await acompanhar(600, 605, (m) => noEpisodio(m - 599));
  await acompanhar(606, 620, DESLIGADA);
  const voltou = await olhar(640, noEpisodio(7));
  assert.deepEqual([voltou.fixo.titulo, voltou.fixo.botoes.map(([nome]) => nome)], ["Parque T1 E2 na TV", ["Não sou eu"]]);
  await tocar(641, acaoDe(voltou.fixo, "Não sou eu"));
  const { parou } = await oApp();
  assert.deepEqual([parou[PARQUE.id].episodio, parou[PARQUE.id].visto / UM_MINUTO], [2, 7], "da primeira vez ela não disse que não era");
});

test("depois do Não sou eu, a TV que continua no streaming sem dizer mais nada não vira palpite do que ela parou nele", async () => {
  await porNaLista(DUNA, PARQUE);
  await foiVer(PARQUE, { partes: daSerie(1, 1, 2) });
  await acompanhar(0, 9, NA_HBO, { sessao: 0 });
  await acompanhar(10, 50, DESLIGADA);
  const { fixo } = await acompanhar(600, 605, (m) => tocando(NA_HBO, "Duna", m - 599, 155));
  await tocar(605, acaoDe(fixo, "Não sou eu"));
  assert.equal((await acompanhar(606, 640, NA_HBO)).fixo, null);
  await acompanhar(641, 690, DESLIGADA);
  assert.equal((await acompanhar(691, 725, NA_HBO)).fixo?.titulo, "A TV está na HBO Max", "noutra vez, pode ser ela, e ele pergunta");
});

test("a pergunta que ficou sem resposta não é feita de novo, e não segura o que depois é com certeza o da lista", async () => {
  const [duna] = DUVIDOSOS;
  await porNaLista(duna);
  await acompanhar(0, 134, (m) => tocando(NA_HBO, "Duna", m, 135));
  await acompanhar(135, 150, DESLIGADA);
  assert.deepEqual((await oApp()).passou.map((p) => p.t.titulo), ["Duna"]);
  assert.equal((await olhar(300, tocando(NA_HBO, "Duna", 1, 155))).fixo, null);
  assert.deepEqual((await acompanhar(400, 590, (m) => (m < 586 ? tocando(NA_HBO, "Duna", m - 400, duna.duracao) : NO_INICIO))).avisos, []);
  assert.deepEqual([(await daLista(duna)).estado, (await oApp()).passou], ["visto", []]);
});

test("o que pode ser outro título de mesmo nome não vai para a lista: o celular pergunta por cada um, e o Era eu marca depois", async () => {
  await porNaLista(...DUVIDOSOS);
  const achou = await olhar(12, TRES_FILMES(12));
  assert.deepEqual([achou.fixo.titulo, achou.fixo.texto, achou.espera], ["Duna na TV?", "É você que está vendo? Sem resposta, guardo o que passar e pergunto no fim.", 20]);
  const noite = await acompanhar(13, 460, TRES_FILMES);
  assert.deepEqual(noite.avisos, [[156, "Era você vendo Duna?"]], "de madrugada, o celular não toca");
  assert.deepEqual(await estadosDe(DUNA, MATRIX, ANEIS), ["quero", "quero", "quero"]);

  // No outro dia, ela diz de cada um, no app ou no aviso, que vem quando o celular volta a olhar a TV.
  const manha = await acompanhar(UM_DIA, UM_DIA + 5, NO_INICIO);
  assert.deepEqual(manha.avisos, [[UM_DIA, "Era você vendo Matrix?"], [UM_DIA, "Era você vendo O Senhor dos Anéis?"]]);
  const { passou, naTv: agora } = await oApp();
  assert.equal(agora, null);
  assert.deepEqual(passou.map((p) => [p.t.titulo, p.episodios, p.texto, p.aberto]), [
    ["Duna", [], "Passou na TV ontem, das 20h12 às 22h35.", null],
    ["Matrix", [], "Passou na TV de ontem, às 22h36, até hoje, à 0h51.", null],
    ["O Senhor dos Anéis", [], "Passou na TV da 0h52 às 3h29.", null],
  ]);
  assert.deepEqual(passou[0].respostas, [["Era eu", "era"], ["Não era eu", "nao"]]);
  const [marcou, ...mais] = await tocar(UM_DIA + 5, `era-${passou[0].n}`);
  assert.deepEqual([marcou.titulo, marcou.botoes.map(([nome]) => nome), mais], ["Duna foi para Já vi", ["Desfazer", "Gostei", "Não gostei"], []], "o que ele marcou com o toque já vem na resposta");
  await responder(passou[1].n, "era");
  await responder(passou[2].n, "nao");
  assert.deepEqual(await estadosDe(DUNA, MATRIX, ANEIS), ["visto", "visto", "quero"]);
  assert.deepEqual((await oApp()).passou, []);
  assert.deepEqual(await tocar(UM_DIA + 5, `era-${passou[0].n}`), [], "a pergunta já respondida não marca de novo");
  assert.deepEqual(await tocar(UM_DIA + 5, "ninguem-1"), [], "nem o botão que não existe");
});

test("o Sou eu, no meio, marca o que já tinha passado e segue sem perguntar; a volta dela à mesma TV também não é perguntada", async () => {
  await porNaLista(OUTRO_PARQUE);
  const noEpisodio = (episodio, minuto) => tocando(NA_HBO, `Parque: T1:E${episodio}`, minuto, 20);
  const naTv = (m) => noEpisodio(1 + Math.floor(m / 20), (m % 20) + 1);
  const { fixo, avisos } = await acompanhar(0, 45, naTv);
  assert.deepEqual(avisos, [], "enquanto a TV segue nela, a pergunta fica só no aviso fixo");
  assert.deepEqual([fixo.titulo, fixo.texto], ["Parque T1 E3 na TV?", "É você que está vendo? Já guardei T1 E1 e T1 E2, e pergunto no fim."]);
  assert.deepEqual(fixo.botoes.map(([nome]) => nome), ["Sou eu", "Não sou eu"]);
  assert.equal(await vistosDe(PARQUE), null);
  assert.deepEqual(await tocar(46, acaoDe(fixo, "Sou eu")), [], "o do que ainda está na TV vem na olhada seguinte");
  const agora = await olhar(46, naTv(46));
  assert.deepEqual([agora.fixo.titulo, agora.fixo.botoes, agora.avisos[0].titulo], ["Parque T1 E3 na TV", [["Parar", "parar"]], "Parque T1 E1 e T1 E2 vistos"]);
  assert.deepEqual((await acompanhar(47, 60, naTv)).avisos, [[60, "Parque T1 E3 visto"]]);

  // O Desfazer é um só para os dois.
  await tocar(61, acaoDe(agora.avisos[0], "Desfazer"));
  assert.deepEqual(await vistosDe(PARQUE), { 1: "3" });

  // Saiu no meio do quarto e voltou duas horas depois, na mesma TV: é ela de novo. Na outra, não se sabe.
  await acompanhar(61, 65, naTv);
  assert.equal((await acompanhar(66, 106, DESLIGADA)).fixo, null);
  assert.equal((await olhar(190, noEpisodio(4, 8))).fixo.titulo, "Parque T1 E4 na TV");
  await acompanhar(191, 231, DESLIGADA);
  assert.equal((await olhar(240, [{ ...QUARTO, ...noEpisodio(4, 9) }])).fixo.titulo, "Parque T1 E4 na TV?");
  await acompanhar(241, 251, [{ ...QUARTO, ...DESLIGADA }]);
  assert.equal((await olhar(66 + 5 * UMA_HORA, noEpisodio(4, 9))).fixo.titulo, "Parque T1 E4 na TV?", "depois de quatro horas sem sinal dela, também não");
});

test("o Não sou eu cala a pergunta enquanto a TV continuar naquilo; quarenta minutos depois de ela sair, ele volta a perguntar", async () => {
  await porNaLista(OUTRO_PARQUE, DUVIDOSOS[0]);
  const naTv = (m) => tocando(NA_HBO, `Parque: T1:E${1 + (Math.floor(m / 20) % 13)}`, (m % 20) + 1, 20);
  const { fixo } = await acompanhar(0, 30, naTv);
  await tocar(30, acaoDe(fixo, "Não sou eu"));
  // De quinze em quinze minutos, por duas horas, e uma pausa de meia hora no meio.
  for (const minuto of [45, 60, 75, 105, 120, 135, 150]) assert.deepEqual([(await olhar(minuto, naTv(minuto))).fixo, (await oApp()).passou], [null, []], String(minuto));
  assert.equal(await vistosDe(PARQUE), null);
  assert.equal((await olhar(151, tocando(NA_HBO, "Duna", 1, 155))).fixo.titulo, "Duna na TV?", "outro título pode ser outra pessoa");
  await tocar(151, acaoDe((await olhar(151, tocando(NA_HBO, "Duna", 1, 155))).fixo, "Não sou eu"));
  await acompanhar(152, 192, DESLIGADA);
  assert.equal((await olhar(193, naTv(193))).fixo.titulo, "Parque T1 E10 na TV?");

  // Quem diz que vai ver não precisa esperar.
  await tocar(193, acaoDe((await olhar(193, naTv(193))).fixo, "Não sou eu"));
  await foiVer(PARQUE, { em: 194, partes: daSerie(1, 1, 2) });
  assert.equal((await olhar(194, naTv(194), { sessao: 194 })).fixo.titulo, "Parque T1 E10 na TV");
});

test("na LG, que só diz o streaming, ele volta sozinho de onde ela parou, pergunta se é ela, e no fim ela diz até qual viu", async () => {
  await porNaLista(PARQUE);
  await foiVer(PARQUE, { partes: daSerie(1, 1, 2, 3) });
  assert.deepEqual((await acompanhar(0, 25, NA_LG, { sessao: 0 })).avisos, [[20, "Parque T1 E1 visto"]]);
  const { avisos } = await acompanhar(26, 66, DESLIGADA);
  assert.deepEqual(avisos, [[66, "Parque T1 E2 parou em 6 min"]]);

  // No outro dia ela nem abre o app: o celular acha a TV na HBO Max quando acorda, uns minutos depois.
  assert.deepEqual([(await acompanhar(UM_DIA, UM_DIA + ESCOLHER - 1, NA_LG)).fixo, (await oApp()).naTv], [null, null], "ela ainda pode estar escolhendo o que ver");
  const voltou = await olhar(UM_DIA + ESCOLHER, NA_LG);
  // São os seis minutos de ontem: nos doze de agora, ela podia estar escolhendo o que ver.
  const doSegundo = "É você que voltou a ver Parque? Da última vez, ficou no T1 E2. Sem resposta, guardo o que passar e pergunto no fim.";
  assert.deepEqual([voltou.fixo.titulo, voltou.fixo.texto, voltou.espera], ["A TV está na HBO Max", doSegundo, 60]);
  assert.deepEqual(voltou.fixo.botoes.map(([nome]) => nome), ["Sou eu", "Outra coisa", "Não sou eu"]);
  const { naTv, ficou, aberto: solto } = await oApp();
  assert.deepEqual([naTv.onde, naTv.texto, naTv.duvida.respostas, ficou, solto], ["A TV está na HBO Max", doSegundo, [["Sou eu", "sou"], ["Outra coisa", "outra"], ["Não sou eu", "nao"]], [], null]);
  const { n: lugar, ...aberta } = naTv.aberto;
  assert.deepEqual([naTv.daVez, aberta, lugar !== naTv.duvida.n], [{ temporada: 1, episodio: 2, visto: 6 * UM_MINUTO }, { s: "hbomax", nome: "HBO Max", de: as(UM_DIA), texto: "A TV está na HBO Max desde as 20h." }, true]);
  assert.equal((await acompanhar(UM_DIA + 13, UM_DIA + 25, NA_LG)).fixo.texto, doSegundo);
  // Daqui em diante, um episódio pode ter acabado, e só o app tem como perguntar em qual ela está.
  const { fixo: deu } = await olhar(UM_DIA + 26, NA_LG);
  assert.equal(deu.texto, "É você que voltou a ver Parque? Da última vez, ficou no T1 E2. Já guardei T1 E2, e pergunto no fim. Se for você, toque aqui e diga em qual episódio está.");
  assert.deepEqual([deu.botoes.map(([nome]) => nome), deu.abrir], [["Outra coisa", "Não sou eu"], "#t-serie-2190"]);
  assert.deepEqual((await oApp()).naTv.duvida.respostas.map(([nome]) => nome), ["Sou eu", "Outra coisa", "Não sou eu"]);
  await acompanhar(UM_DIA + 27, UM_DIA + 50, NA_LG);
  const saiu = await olhar(UM_DIA + 51, NO_INICIO);
  assert.deepEqual([saiu.avisos, (await oApp()).passou.length], [[], 1], "no app, a pergunta já pode vir");
  await olhar(UM_DIA + 52, NO_INICIO);
  const [aviso] = (await olhar(UM_DIA + 53, NO_INICIO)).avisos;
  assert.deepEqual([aviso.titulo, aviso.texto], ["Era você vendo Parque?", "A TV ficou na HBO Max das 20h às 20h50: deu para T1 E2 a T1 E4. Se era você, marco todos."]);
  assert.deepEqual(aviso.botoes.map(([nome]) => nome), ["Era eu", "Outra coisa", "Não era eu"]);
  assert.deepEqual(await vistosDe(PARQUE), { 1: "1" });

  // Ela só viu dois, e o app cuida de marcar.
  const [{ n, episodios, aberto }] = (await oApp()).passou;
  assert.deepEqual([episodios.map((e) => e.episodio), aberto], [[2, 3, 4], { s: "hbomax", nome: "HBO Max", de: as(UM_DIA), ate: as(UM_DIA + 50) }]);
  await mudarNoApp(UM_DIA + 53, { ...PARQUE, vistos: { 1: "1-3" } });
  await responder(n, "era", "parte");
  assert.deepEqual((await oApp()).passou, []);
  assert.deepEqual((await acompanhar(UM_DIA + 54, UM_DIA + 100, NO_INICIO)).avisos, []);
  assert.match((await acompanhar(2 * UM_DIA, 2 * UM_DIA + ESCOLHER, NA_LG)).fixo.texto, /ficou no T1 E4\. Sem resposta, guardo /, "segue do último que ela viu");
});

test("sem resposta, o dia seguinte continua de depois do que ficou guardado, e um Era eu vale para tudo", async () => {
  await porNaLista(PARQUE);
  await foiVer(PARQUE, { partes: daSerie(1, 1) });
  await acompanhar(0, 21, NA_LG, { sessao: 0 });
  await acompanhar(22, 62, DESLIGADA);
  await acompanhar(UM_DIA, UM_DIA + 35, NA_LG);
  await acompanhar(UM_DIA + 36, UM_DIA + 50, DESLIGADA);
  const [{ n, episodios }] = (await oApp()).passou;
  assert.deepEqual(episodios.map((e) => e.episodio), [2, 3]);
  assert.match((await acompanhar(2 * UM_DIA, 2 * UM_DIA + ESCOLHER, NA_LG)).fixo.texto, /ficou no T1 E4\. Já guardei T1 E2 e T1 E3, /);
  assert.deepEqual((await oApp()).passou, [], "enquanto a TV está nela, a pergunta é a de agora");
  await acompanhar(2 * UM_DIA + ESCOLHER + 1, 2 * UM_DIA + 20, NA_LG);
  await acompanhar(2 * UM_DIA + 21, 2 * UM_DIA + 40, DESLIGADA);
  const [juntas] = (await oApp()).passou;
  assert.deepEqual([juntas.n, juntas.episodios.map((e) => e.episodio)], [n, [2, 3, 4]]);
  await tocar(2 * UM_DIA + 41, `era-${n}`);
  assert.deepEqual(await vistosDe(PARQUE), { 1: "1-4" });
  assert.match((await acompanhar(3 * UM_DIA, 3 * UM_DIA + ESCOLHER, NA_LG)).fixo.texto, /ficou no T1 E5\. Sem resposta, /);
  assert.deepEqual((await oApp()).naTv.daVez, { temporada: 1, episodio: 5, visto: UM_MINUTO }, "uma parte do quinto já tinha passado");
});

/* Decisão do Rafael: README.md, o episódio aleatório. */
test("na LG, depois de um episódio ao acaso, a pergunta do dia seguinte também é dos soltos, e o Era eu não muda o próximo da série", async () => {
  await porNaLista({ ...PARQUE, vistos: { 1: "1-2" } });
  await foiVer(PARQUE, { partes: daSerie(2, 5).map((p) => ({ ...p, solto: true })) });
  await acompanhar(0, 21, NA_LG, { sessao: 0 });
  await acompanhar(22, 62, DESLIGADA);
  await acompanhar(UM_DIA, UM_DIA + 35, NA_LG);
  await acompanhar(UM_DIA + 36, UM_DIA + 50, DESLIGADA);
  const [{ n, episodios }] = (await oApp()).passou;
  assert.deepEqual(episodios, [{ temporada: 2, episodio: 6, solto: true }, { temporada: 2, episodio: 7, solto: true }], "o app marca com o que vem aqui");
  await responder(n, "era");
  const visto = await daLista(PARQUE);
  assert.deepEqual([visto.vistos, visto.soltos, andamento(visto).proximo], [{ 1: "1-2", 2: "5-7" }, { 2: "5-7" }, { temporada: 1, episodio: 3 }]);
});

test("na LG, quem estava vendo outra coisa diz só isso: o tempo no streaming fica guardado, para ela contar o quê", async () => {
  await porNaLista(PARQUE, DUNA);
  await foiVer(PARQUE, { partes: daSerie(1, 1) });
  await acompanhar(0, 21, NA_LG, { sessao: 0 });
  await acompanhar(22, 62, DESLIGADA);
  // Na hora: a TV segue no streaming, e o tempo segue contando.
  await tocar(UM_DIA + 20, acaoDe((await acompanhar(UM_DIA, UM_DIA + 20, NA_LG)).fixo, "Outra coisa"));
  for (let minuto = UM_DIA + 25; minuto <= UM_DIA + 115; minuto += 15) assert.equal((await olhar(minuto, NA_LG)).fixo, null);
  await acompanhar(UM_DIA + 116, UM_DIA + 160, DESLIGADA);
  const [lugar, ...repetidos] = (await oApp()).ficou;
  assert.deepEqual(repetidos, []);
  assert.deepEqual([lugar.texto, lugar.s, lugar.nome, lugar.de, lugar.ate], ["A TV ficou na HBO Max das 20h às 21h55.", "hbomax", "HBO Max", as(UM_DIA), as(UM_DIA + 115)]);
  await responder(lugar.n, "era", "tudo");
  assert.deepEqual((await oApp()).ficou, []);

  // Depois, pela pergunta do fim.
  await acompanhar(2 * UM_DIA, 2 * UM_DIA + 100, NA_LG);
  await acompanhar(2 * UM_DIA + 101, 2 * UM_DIA + 115, DESLIGADA);
  const [{ n }] = (await oApp()).passou;
  await tocar(2 * UM_DIA + 116, `outra-${n}`);
  relogio(2 * UM_DIA + 121);
  const { passou, ficou } = await oApp();
  assert.deepEqual([passou, ficou.map((f) => [f.n, f.texto])], [[], [[n, "A TV ficou na HBO Max das 20h às 21h40."]]]);
  assert.deepEqual(await vistosDe(PARQUE), { 1: "1" });
  assert.equal((await acompanhar(3 * UM_DIA, 3 * UM_DIA + 30, NA_LG)).fixo, null, "errou duas vezes: para de imaginar que ela voltou àquilo");
});

test("cinco horas na LG sem toque nenhum: ele guarda onde a TV ficou e por quanto tempo, e o app pergunta", async () => {
  await porNaLista(DUNA, MATRIX);
  const deQuinzeEmQuinze = async (de, ate, tv) => {
    for (let minuto = de; minuto <= ate; minuto += 15) assert.deepEqual([(await olhar(minuto, tv)).fixo, (await oApp()).passou], [null, []]);
  };
  await deQuinzeEmQuinze(5, 50, NA_LG);
  assert.deepEqual((await oApp()).ficou, [], "no começo, ela ainda está vendo");
  await deQuinzeEmQuinze(65, 305, NA_LG);
  assert.equal((await oApp()).ficou[0].texto, "A TV ficou na HBO Max de ontem, às 20h05, até hoje, à 1h05.");
  // Desligada por meia hora, é a mesma vez; por mais de quarenta minutos, é outra.
  await deQuinzeEmQuinze(335, 350, NA_LG);
  await deQuinzeEmQuinze(420, 435, { ...NA_LG, app: "netflix", nome: "Netflix" });
  await deQuinzeEmQuinze(500, 505, NA_LG);
  relogio(530);
  const { ficou } = await oApp();
  assert.deepEqual(ficou.map((f) => f.texto), ["A TV ficou na HBO Max de ontem, às 20h05, até hoje, à 1h50.", "A TV ficou na Netflix das 3h às 3h15."], "e cinco minutos não dão para ver nada");
  await responder(ficou[0].n, "era", "tudo");
  await responder(ficou[1].n, "nao");
  assert.deepEqual((await oApp()).ficou, []);

  // Se não era ela, e a TV continua ali, ele não volta a perguntar daquilo.
  await deQuinzeEmQuinze(UM_DIA, UM_DIA + 75, NA_LG);
  await responder((await oApp()).ficou[0].n, "nao");
  await deQuinzeEmQuinze(UM_DIA + 90, UM_DIA + 240, NA_LG);
  relogio(UM_DIA + 300);
  assert.deepEqual((await oApp()).ficou, []);
  await deQuinzeEmQuinze(UM_DIA + 330, UM_DIA + 390, NA_LG);
  relogio(UM_DIA + 411);
  assert.equal((await oApp()).ficou.length, 1, "mais tarde, já pode ser ela");
  relogio(8 * UM_DIA + 400);
  assert.deepEqual((await oApp()).ficou, [], "de uma semana atrás, ninguém lembra");
});

test("na LG, quatro horas depois do último sinal dela, ele segue contando, mas pergunta se ainda é ela", async () => {
  await porNaLista(PARQUE);
  await foiVer(PARQUE, { partes: daSerie(1, 1) });
  const { avisos, fixo } = await acompanhar(0, 290, NA_LG, { sessao: 0 });
  // Cada um leva dezenove minutos, por causa dos créditos, e o que tinha começado antes das quatro horas ainda é dela.
  assert.deepEqual(avisos.at(-1), [248, "Parque T1 E13 visto"]);
  assert.deepEqual([fixo.titulo, fixo.texto], ["Parque T2 E3 na TV?", "Já faz mais de 4 horas. Ainda é você que está vendo? Já guardei T2 E1 e T2 E2, e pergunto no fim."]);
  assert.deepEqual(fixo.botoes.map(([nome]) => nome), ["Sou eu", "Não sou eu"]);
  const [aviso] = (await acompanhar(291, 293, DESLIGADA), (await oApp()).passou);
  assert.deepEqual([aviso.pergunta, aviso.texto, aviso.respostas], ["Você ainda estava vendo Parque?", "A TV seguiu na HBO Max da 0h08 à 0h50.", [["Estava", "era"], ["Não estava", "nao"]]]);
  await responder(aviso.n, "nao");
  assert.deepEqual(await vistosDe(PARQUE), { 1: "1-13" });
  const voltou = await acompanhar(UM_DIA, UM_DIA + ESCOLHER, NA_LG);
  assert.match(voltou.fixo.texto, /ficou no T2 E1\. /, "volta para onde ela dormiu");

  // Quem diz que ainda está vendo ganha mais quatro horas.
  await tocar(UM_DIA + ESCOLHER, acaoDe(voltou.fixo, "Sou eu"));
  assert.equal((await acompanhar(UM_DIA + ESCOLHER + 1, UM_DIA + 240, NA_LG)).fixo.titulo, "Parque T2 E12 na TV");
  await tocar(UM_DIA + 270, acaoDe((await acompanhar(UM_DIA + 241, UM_DIA + 270, NA_LG)).fixo, "Sou eu"));
  assert.equal((await acompanhar(UM_DIA + 271, UM_DIA + 500, NA_LG)).fixo.titulo, "Parque T2 E26 na TV");
});

test("a TV que diz o que toca, ou em que ponto está, não faz ninguém repetir que está vendo", async () => {
  const novela = { ...PARQUE, id: "serie-7", tmdb: 7, titulo: "Novela", porTemporada: [[1, 200]] };
  await porNaLista(novela);
  await foiVer(novela, { partes: daSerie(1, 1) });
  const pelo = (nome) => (m) => tocando(NA_HBO, nome, (m % 20) + 1, 20);
  assert.equal((await acompanhar(0, 320, pelo("Novela"), { sessao: 0 })).fixo.titulo, "Novela T1 E17 na TV", "pelo nome");
  assert.equal((await acompanhar(321, 620, pelo(""))).fixo.titulo, "Novela T1 E32 na TV", "pelo ponto");
});

test("a TV esquecida ligada não junta episódios para sempre: trinta depois, ele para e pergunta", async () => {
  const novela = { ...PARQUE, id: "serie-7", tmdb: 7, titulo: "Novela", porTemporada: [[1, 200]] };
  await porNaLista(novela);
  await foiVer(novela, { partes: daSerie(1, 1) });
  await acompanhar(0, 21, NA_LG, { sessao: 0 });
  await acompanhar(22, 62, DESLIGADA);
  const { avisos, fixo } = await acompanhar(UM_DIA, UM_DIA + 700, NA_LG);
  assert.deepEqual([avisos, fixo], [[], null]);
  assert.equal((await oApp()).passou[0].episodios.length, 30);
  assert.deepEqual((await acompanhar(UM_DIA + 720, UM_DIA + 721, NO_INICIO)).avisos, [[UM_DIA + 720, "Era você vendo Novela?"]]);
});

test("sem Wi-Fi, o celular não sabe se ela saiu; quando ele dorme uns minutos entre uma olhada e outra, o tempo conta; com a TV sem responder no meio, só até cinco", async () => {
  await foiVer(DUNA);
  await acompanhar(0, 130, NA_LG, { sessao: 0 });
  const longe = await acompanhar(131, 135, { erro: "sem-wifi" });
  assert.deepEqual([longe.avisos, longe.fixo.texto], [[], "O celular está sem Wi-Fi, e é por ele que falo com a TV."], "faltava só o fim, e nem por isso ela saiu");
  assert.equal((await olhar(136, NA_LG)).fixo.texto, `2h16 de 2h35. ${PELO_RELOGIO}`);

  await foiVer({ ...DUNA, id: "filme-2" }, { em: 200 });
  const minutos = async (minuto, tv = NA_LG) => (await olhar(minuto, tv, { sessao: 200 })).fixo.texto.split(" de ")[0];
  await minutos(200);
  assert.equal(await minutos(219), "19 min");
  assert.equal(await minutos(241), "19 min", "de mais que isso, não se sabe");
  await minutos(242, { erro: "sem resposta" });
  assert.equal(await minutos(246), "24 min");
  await minutos(247, { erro: "sem resposta" });
  assert.equal(await minutos(253), "24 min", "ela pode ter sido desligada e ligada de novo");
});

test("o Parar com a TV ainda no streaming só guarda o tempo; com ela desligada, a volta é perguntada", async () => {
  await porNaLista(PARQUE);
  await foiVer(PARQUE, { partes: daSerie(1, 1) });
  await tocar(30, acaoDe((await acompanhar(0, 30, NA_LG, { sessao: 0 })).fixo, "Parar"));
  for (const minuto of [31, 46, 61, 76, 91]) assert.equal((await olhar(minuto, NA_LG)).fixo, null);
  relogio(112);
  assert.equal((await oApp()).ficou[0].texto, "A TV ficou na HBO Max das 20h30 às 21h31.");
  await foiVer(PARQUE, { em: 200, partes: daSerie(1, 2) });
  await acompanhar(200, 205, NA_LG, { sessao: 200 });
  await tocar(207, acaoDe((await acompanhar(206, 207, DESLIGADA)).fixo, "Parar"));
  assert.equal((await acompanhar(230, 230 + ESCOLHER, NA_LG)).fixo.titulo, "A TV está na HBO Max");
});

test("o Vou ver na TV do que já está passando nela segue de onde está, e o que passou antes do toque continua esperando a resposta", async () => {
  await porNaLista(OUTRO_PARQUE);
  const naTv = (m) => tocando(NA_HBO, "Parque", (m % 20) + 1, 20);
  await acompanhar(0, 30, naTv);
  await foiVer(PARQUE, { em: 31, partes: daSerie(1, 2, 3) });
  const { fixo } = await olhar(31, naTv(31), { sessao: 31 });
  assert.deepEqual([fixo.titulo, fixo.texto], ["Parque T1 E2 na TV", "12 min de 20 min. Marco sozinho quando acabar. Se for outro episódio, toque aqui."]);
  const [antes] = (await oApp()).passou;
  assert.deepEqual([antes.episodios, antes.texto], [[{ temporada: 1, episodio: 1 }], "Passou na TV das 20h às 20h30."]);
  // O que ela marca à mão sai da pergunta.
  await mudarNoApp(32, { ...OUTRO_PARQUE, vistos: { 1: "1" } });
  assert.deepEqual((await oApp()).passou, []);
  assert.deepEqual((await acompanhar(33, 40, naTv)).avisos, [[40, "Parque T1 E2 visto"]]);
});

test("a resposta que o app dá: ele marca tudo ou uma parte, e o servidor só guarda de onde continuar", async () => {
  await porNaLista(OUTRO_PARQUE, DUNA);
  const guardar = async (dia) => {
    await acompanhar(dia, dia + 41, (m) => tocando(NA_HBO, "Parque", ((m - dia) % 20) + 1, 20));
    await acompanhar(dia + 42, dia + 60, DESLIGADA);
    return (await oApp()).passou[0];
  };
  const { n } = await guardar(0);
  await responder(n, "era", "tudo");
  assert.equal(await vistosDe(PARQUE), null, "quem marca é o app");
  await mudarNoApp(61, { ...OUTRO_PARQUE, vistos: { 1: "1-2" } });
  const depois = await guardar(UM_DIA);
  assert.deepEqual(depois.episodios.map((e) => e.episodio), [3, 4]);
  for (const torto of [{}, { n: "1", resposta: "era" }, { n: 1, resposta: "talvez" }]) assert.deepEqual(await dono("POST", "ajudante/era", torto), { erro: "pedido" });
  await responder(12345, "era");
  assert.equal((await oApp()).passou.length, 1, "a pergunta que já não existe não responde a outra");
});

test("quem já usava o ajudante antes de ele guardar onde ela parou: vale o da última vez", async () => {
  await porNaLista(PARQUE);
  await foiVer(PARQUE, { partes: daSerie(1, 1, 2) });
  await acompanhar(0, 23, NA_LG, { sessao: 0 });
  await acompanhar(24, 64, DESLIGADA);
  await ambiente.BANCO.prepare("DELETE FROM segredos WHERE nome = 'quem-via'").run();
  assert.match((await acompanhar(UM_DIA, UM_DIA + ESCOLHER, NA_LG)).fixo.texto, /^É você que voltou a ver Parque\? /);
  // O ponto guardado antes de ele anotar em que streaming ela o via vale em qualquer um dos que o têm.
  await tocar(UM_DIA + 13, "chega");
  await acompanhar(UM_DIA + 13, UM_DIA + 60, DESLIGADA);
  const { valor } = await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = 'quem-via'").first();
  await ambiente.BANCO.prepare("UPDATE segredos SET valor = ?1 WHERE nome = 'quem-via'").bind(valor.replaceAll('"aberto":"hbomax",', "")).run();
  assert.equal((await acompanhar(2 * UM_DIA, 2 * UM_DIA + ESCOLHER, NA_LG)).fixo.titulo, "A TV está na HBO Max");
});

/* Decisão do Rafael: README.md, o Sou eu que marcou o episódio que ele ainda via. */
const LONGA = { ...PARQUE, duracao: 50 };
const daLonga = (...numeros) => numeros.map((episodio) => ({ temporada: 1, episodio, ms: 50 * UM_MINUTO }));
/** Ela viu dez minutos do segundo episódio e desligou a TV. */
async function parouNoSegundo() {
  await porNaLista({ ...LONGA, vistos: { 1: "1" } });
  await foiVer(LONGA, { partes: daLonga(2, 3) });
  await acompanhar(0, 9, NA_LG, { sessao: 0 });
  await acompanhar(10, 50, DESLIGADA);
}

test("o streaming que ficou aberto sem ela ver nada não soma no palpite da vez seguinte, nem o tempo em que a TV esteve em outro", async () => {
  await parouNoSegundo();
  for (const dia of [UM_DIA, 2 * UM_DIA]) {
    await acompanhar(dia, dia + 14, NA_LG);
    assert.deepEqual((await oApp()).naTv.daVez, { temporada: 1, episodio: 2, visto: 12 * UM_MINUTO }, "os dez de verdade e os dois que passam do tempo de escolher");
    await acompanhar(dia + 15, dia + 60, DESLIGADA);
    const { passou, ficou } = await oApp();
    assert.deepEqual([passou, ficou], [[], []]);
  }
  // Dez minutos na HBO Max, cinco na Netflix, e de volta: ela está escolhendo de novo.
  const outroDia = 3 * UM_DIA;
  await acompanhar(outroDia, outroDia + 10, NA_LG);
  await acompanhar(outroDia + 11, outroDia + 15, { ligada: true, app: "netflix", nome: "Netflix" });
  assert.equal((await acompanhar(outroDia + 16, outroDia + 27, NA_LG)).fixo, null);
  assert.equal((await olhar(outroDia + 28, NA_LG)).fixo.titulo, "A TV está na HBO Max");
  const { daVez, aberto } = (await oApp()).naTv;
  assert.deepEqual([daVez.visto, aberto.texto], [10 * UM_MINUTO, "A TV está na HBO Max desde as 20h16."]);
});

/** Ela viu o primeiro episódio e, no dia seguinte, a TV ficou meia hora no mesmo streaming: deu para o segundo, e ninguém disse nada. */
async function semDizerNoOutroDia() {
  await porNaLista(PARQUE);
  await foiVer(PARQUE, { partes: daSerie(1, 1) });
  await acompanhar(0, 21, NA_LG, { sessao: 0 });
  await acompanhar(22, 62, DESLIGADA);
  await acompanhar(UM_DIA, UM_DIA + 30, NA_LG);
}
const esperando = async () => (await oApp()).passou.map((p) => [p.n, p.episodios.map((e) => e.episodio)]);

test("o Sou eu ao palpite não marca nada sozinho: o que já deu tempo de acabar espera ela dizer se viu", async () => {
  await semDizerNoOutroDia();
  // O toque num aviso de um minuto atrás, que ainda tinha o botão.
  const { n } = (await oApp()).naTv.duvida;
  await responder(n, "sou");
  assert.deepEqual(await vistosDe(PARQUE), { 1: "1" });
  assert.deepEqual([(await oApp()).naTv.duvida, await esperando()], [null, [[n, [2]]]]);
  await responder(n, "era");
  assert.deepEqual([await vistosDe(PARQUE), await esperando()], [{ 1: "1-2" }, []]);
});

test("a resposta ao palpite é só sobre agora: o que passou noutro dia continua esperando a dele", async () => {
  await semDizerNoOutroDia();
  await acompanhar(UM_DIA + 31, UM_DIA + 80, DESLIGADA);
  const [[n, doOutroDia]] = await esperando();
  assert.deepEqual(doOutroDia, [2]);
  for (const [dia, rotulo] of [[2 * UM_DIA, "Outra coisa"], [3 * UM_DIA, "Não sou eu"]]) {
    const { fixo } = await acompanhar(dia, dia + ESCOLHER, NA_LG);
    assert.match(fixo.texto, /ficou no T1 E3\. Já guardei T1 E2, /);
    await tocar(dia + 13, acaoDe(fixo, rotulo));
    assert.deepEqual([await esperando(), (await oApp()).naTv], [[[n, [2]]], null], rotulo);
    await acompanhar(dia + 14, dia + 60, DESLIGADA);
  }
});

test("no palpite, ela diz o episódio e quanto já viu: a conta segue daí, e o que passou noutro dia ainda espera a resposta", async () => {
  await semDizerNoOutroDia();
  await acompanhar(UM_DIA + 31, UM_DIA + 80, DESLIGADA);
  await acompanhar(2 * UM_DIA, 2 * UM_DIA + 40, NA_LG);
  relogio(2 * UM_DIA + 40);
  assert.deepEqual(await dono("PUT", "vendo", { trocar: true, t: PARQUE, partes: daSerie(1, 6, 7), ja: 15 * UM_MINUTO }), { ok: true });
  const { fixo, avisos } = await olhar(2 * UM_DIA + 41, NA_LG);
  assert.deepEqual([fixo.titulo, fixo.texto, avisos.length], ["Parque T1 E6 na TV", `16 min de 20 min. ${PELO_RELOGIO} Se for outro episódio, toque aqui.`, 0]);
  assert.deepEqual((await esperando()).map(([, quais]) => quais), [[2]], "o palpite de hoje, que não era aquele, não vira pergunta");
  assert.deepEqual((await acompanhar(2 * UM_DIA + 42, 2 * UM_DIA + 46, NA_LG)).avisos, [[2 * UM_DIA + 45, "Parque T1 E6 visto"]]);
  assert.deepEqual(await vistosDe(PARQUE), { 1: "1,6" });
});

/* Decisão do Rafael: README.md, a tela que diz se a TV está ativa e o que está sendo visto. */
test("o streaming aberto agora na TV que só diz isso: o app pergunta o que ela está vendo, e a conta começa de quanto ela diz que já viu", async () => {
  const naSala = [{ tv: "TV da sala", tipo: "lg", ...NA_LG }];
  await porNaLista(PARQUE, DUNA);
  await acompanhar(0, 30, naSala);
  const { naTv, aberto, ficou } = await oApp();
  assert.deepEqual([naTv, aberto.texto, aberto.s, aberto.nome, aberto.de, ficou], [null, "A TV está na HBO Max desde as 20h.", "hbomax", "HBO Max", as(0), []]);
  relogio(35);
  assert.equal((await oApp()).aberto.texto, "A TV estava na HBO Max às 20h30.");
  relogio(51);
  assert.equal((await oApp()).aberto, null, "sem notícia dela, ninguém diz que ainda está lá");

  await acompanhar(52, 60, naSala);
  const { n } = (await oApp()).aberto;
  const vendo = (resto) => dono("PUT", "vendo", { em: as(60), t: PARQUE, servicos: [HBO], partes: daSerie(1, 3, 4), n, ...resto });
  for (const ja of [-1, 16 * UM_MINUTO, 1.5, "5"]) assert.deepEqual(await vendo({ ja }), { erro: "pedido" }, String(ja));
  assert.deepEqual(await vendo({ ja: 5 * UM_MINUTO }), { ok: true });
  assert.equal((await olhar(61, naSala, { sessao: 60 })).fixo.texto, "5 min de 20 min. Marco sozinho quando acabar. Se for outro episódio, toque aqui.");
  assert.deepEqual((await acompanhar(62, 77, naSala)).avisos, [[76, "Parque T1 E3 visto"]]);
  await acompanhar(78, 130, [{ ...naSala[0], ligada: false }]);
  assert.deepEqual((await oApp()).ficou.map((f) => f.texto), ["A TV ficou na HBO Max das 20h às 20h55."], "o que ela viu antes disso ainda falta dizer");

  // Quem respondeu que era outra coisa volta a ter o streaming aberto, sem palpite nenhum.
  const { fixo } = await acompanhar(UM_DIA, UM_DIA + 20, naSala);
  await tocar(UM_DIA + 20, acaoDe(fixo, "Outra coisa"));
  assert.deepEqual([(await oApp()).naTv, (await oApp()).aberto.texto], [null, "A TV está na HBO Max desde as 20h."]);
  assert.equal((await acompanhar(UM_DIA + 21, UM_DIA + 60, naSala)).fixo, null);
  await olhar(UM_DIA + 61, [{ ...naSala[0], ...NO_INICIO }]);
  assert.equal((await oApp()).aberto, null, "a TV saiu dali");
});

test("na TV que costuma dizer o que toca, o streaming só aberto pode ser o menu: a pergunta espera o tempo de ela escolher", async () => {
  await porNaLista(DUNA);
  await acompanhar(0, 11, NA_HBO);
  assert.equal((await oApp()).aberto, null);
  await olhar(12, NA_HBO);
  assert.equal((await oApp()).aberto.texto, "A TV está na HBO Max desde as 20h.");
});

/* Decisão do Rafael: README.md, a HBO Max aberta sem ele ver nada. */
test("o streaming só aberto, com ela olhando o que há, não vira pergunta; e a pergunta que vem depois não afirma o que está na TV", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA);
  await acompanhar(0, 30, NA_LG, { sessao: 0 });
  await acompanhar(31, 71, DESLIGADA);
  const naFire = (app) => [{ ...QUARTO, ligada: true, app }];
  const semPergunta = async (de, ate, tv) => assert.deepEqual([(await acompanhar(de, ate, tv)).fixo, (await oApp()).naTv], [null, null]);
  await semPergunta(UM_DIA, UM_DIA, naFire("com.amazon.tv.launcher"));
  await semPergunta(UM_DIA + 1, UM_DIA + 4, naFire("com.hbo.hbonow"));
  await semPergunta(UM_DIA + 5, UM_DIA + 60, naFire("br.com.claro.now.smarttvclient"));
  assert.deepEqual((await oApp()).passou, [], "nem depois");
  // Uma hora mais tarde, ela volta e fica. O celular, sozinho, só olha de quinze em quinze minutos.
  assert.equal((await olhar(UM_DIA + 120, naFire("com.hbo.hbonow"))).fixo, null);
  const { fixo } = await olhar(UM_DIA + 135, naFire("com.hbo.hbonow"));
  assert.deepEqual([fixo.titulo, fixo.texto], ["A TV está na HBO Max", "É você que voltou a ver Duna? Sem resposta, guardo o que passar e pergunto no fim."]);
  // Se a TV sai dali no meio da pergunta, ninguém diz que ela continua lá.
  assert.equal((await olhar(UM_DIA + 136, naFire("com.amazon.tv.launcher"))).fixo.titulo, "Duna na TV?");
  await tocar(UM_DIA + 137, acaoDe((await olhar(UM_DIA + 137, naFire("com.hbo.hbonow"))).fixo, "Sou eu"));
  // Os 31 minutos do outro dia, os três, dos quinze entre as duas olhadas, que passam do tempo de escolher, e o que passou depois.
  const { fixo: segue } = await olhar(UM_DIA + 138, naFire("com.hbo.hbonow"));
  assert.deepEqual([segue.titulo, segue.texto], ["Duna na TV", `36 min de 2h35. ${PELO_RELOGIO}`]);
});

test("a TV que segue no streaming depois do que ela disse que ia ver não vira palpite de outro título", async () => {
  await porNaLista(PARQUE, { ...DUNA, duracao: 30 });
  await foiVer(PARQUE, { partes: daSerie(1, 1) });
  await acompanhar(0, 10, NA_LG, { sessao: 0 });
  await acompanhar(11, 51, DESLIGADA);
  // Ela já estava ali havia cinco minutos quando disse que ia ver o filme, e a TV ficou ligada depois dele.
  await acompanhar(UM_DIA, UM_DIA + 5, NA_LG);
  await foiVer({ ...DUNA, duracao: 30 }, { em: UM_DIA + 6, partes: [{ ms: 30 * UM_MINUTO }] });
  const { avisos, fixo } = await acompanhar(UM_DIA + 6, UM_DIA + 80, NA_LG, { sessao: UM_DIA + 6 });
  assert.deepEqual([avisos.map(([, titulo]) => titulo), fixo], [["Duna foi para Já vi"], null]);
});

test("a TV desligada entre uma olhada e outra não conta como tempo de escolher, e o que ela parou num streaming não é palpite em outro", async () => {
  await porNaLista({ ...DUNA, onde: { assinatura: [HBO, { s: "pluto", nome: "Pluto TV" }] } });
  await foiVer(DUNA, { servicos: [HBO, { s: "pluto", nome: "Pluto TV" }] });
  await acompanhar(0, 30, NA_LG, { sessao: 0 });
  await acompanhar(31, 71, DESLIGADA);
  assert.equal((await acompanhar(UM_DIA, UM_DIA + 60, { ligada: true, app: "plutotv", nome: "Pluto TV" })).fixo, null);
  await olhar(2 * UM_DIA, NA_LG);
  await olhar(2 * UM_DIA + 15, DESLIGADA);
  assert.equal((await olhar(2 * UM_DIA + 30, NA_LG)).fixo, null);
  assert.equal((await olhar(2 * UM_DIA + 45, NA_LG)).fixo.titulo, "A TV está na HBO Max");
});

test("a Fire TV que já disse que o aplicativo tocava e agora não diz nada está no menu dele: não conta, não pergunta e, no fim, vale como sair", async () => {
  await porNaLista(DUNA);
  const naFire = (resto) => [{ ...QUARTO, ...NA_HBO, ...resto }];
  const noPonto = (m) => naFire({ tocando: true, posicao: m * UM_MINUTO });
  await foiVer(DUNA);
  assert.equal((await acompanhar(0, 0, naFire(), { sessao: 0 })).fixo.texto, `Começou agora. ${PELO_RELOGIO}`, "antes disso, não se sabe");
  assert.equal((await olhar(0.5, naFire({ tocando: false }))).fixo.texto, "Esperando começar na HBO Max.");
  await acompanhar(1, 40, noPonto);
  // Uma olhada sem dizer nada pode ser só a troca de um vídeo por outro.
  assert.equal((await olhar(41, naFire())).fixo.texto, "41 min de 2h35. Marco sozinho quando acabar.");
  for (const minuto of [42, 43, 60]) assert.equal((await olhar(minuto, naFire())).fixo.texto, "Parado em 42 min. Volto a contar quando você der o play.", String(minuto));
  assert.equal((await acompanhar(61, 100, naFire())).fixo, null);
  // No outro dia, uma hora no menu. A resposta que se perdeu no caminho traz a mesma olhada de novo.
  await olhar(UM_DIA, noPonto(42));
  await tocar(UM_DIA, "chega");
  for (let minuto = UM_DIA + 60; minuto <= UM_DIA + 120; minuto += 15) assert.equal((await olhar(minuto, naFire())).fixo, null);
  const { ficou, passou } = await oApp();
  assert.deepEqual([ficou, passou], [[], []]);
  // Saiu para o menu nos créditos: já tinha visto.
  await foiVer(DUNA, { em: 2 * UM_DIA });
  assert.deepEqual((await acompanhar(2 * UM_DIA, 2 * UM_DIA + 12, (m) => (m < 2 * UM_DIA + 8 ? noPonto(145 + m - 2 * UM_DIA) : naFire()), { sessao: 2 * UM_DIA })).avisos.map(([, titulo]) => titulo), ["Duna foi para Já vi"]);
  // Um mês sem dizer nada, e o silêncio volta a não querer dizer nada: o aplicativo pode ter mudado.
  for (let minuto = 33 * UM_DIA; minuto <= 33 * UM_DIA + 60; minuto += 15) await olhar(minuto, naFire());
  assert.equal((await oApp()).ficou.length, 1);
});

test("no Claro tv+, que também passa canais ao vivo, quem diz duas vezes que não viu nada da lista não é mais perguntado, até dizer que vai ver algo nele", async () => {
  const CLARO = { s: "claro", nome: "Claro tv+" };
  const esferas = { ...PARQUE, id: "serie-7", tmdb: 7, titulo: "Esferas", onde: { assinatura: [CLARO] } };
  await porNaLista(esferas);
  const noClaro = [{ ...QUARTO, ligada: true, app: "br.com.claro.now.smarttvclient" }];
  const umaHora = async (de, tv = noClaro) => {
    for (let minuto = de; minuto <= de + 60; minuto += 15) assert.equal((await olhar(minuto, tv)).fixo, null);
    return (await oApp()).ficou;
  };
  // Ter visto algo entre um não e outro recomeça a conta.
  for (const [i, resposta] of ["nao", "era", "nao", "nao"].entries()) {
    const [lugar, ...mais] = await umaHora((i + 1) * UM_DIA);
    assert.deepEqual([lugar.texto, mais], ["A TV ficou no Claro tv+ das 20h às 21h.", []]);
    await responder(lugar.n, resposta);
  }
  assert.deepEqual(await umaHora(5 * UM_DIA), []);
  // Na HBO Max, que não tem canais, a resposta era só daquela vez.
  for (const dia of [6, 7, 8].map((n) => n * UM_DIA)) await responder((await umaHora(dia, NA_LG))[0].n, "nao");

  await foiVer(esferas, { em: 9 * UM_DIA, partes: daSerie(1, 1) });
  const { avisos } = await acompanhar(9 * UM_DIA, 9 * UM_DIA + 45, noClaro, { sessao: 9 * UM_DIA });
  assert.deepEqual(avisos.map(([, titulo]) => titulo), ["Esferas T1 E1 visto", "Esferas T1 E2 visto"]);
  await acompanhar(9 * UM_DIA + 46, 9 * UM_DIA + 90, NO_INICIO);
  const voltou = await acompanhar(10 * UM_DIA, 10 * UM_DIA + ESCOLHER, noClaro);
  assert.deepEqual([voltou.fixo.titulo, voltou.fixo.texto.split(" Sem ")[0]], ["A TV está no Claro tv+", "É você que voltou a ver Esferas? Da última vez, ficou no T1 E3."]);
});

test("de quando a quando, na hora de Brasília e nas palavras de quem lê", () => {
  const hora = (dia, h, m = 0) => Date.parse(`2026-12-${dia}T${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:00-03:00`);
  const agora = hora(26, 14);
  assert.deepEqual([
    deQuandoAQuando(hora(26, 0, 10), hora(26, 1, 20), agora),
    deQuandoAQuando(hora(26, 1), hora(26, 3), agora),
    deQuandoAQuando(hora(25, 21, 5), hora(25, 22, 58), agora),
    deQuandoAQuando(hora(25, 23, 10), hora(26, 1, 20), agora),
    deQuandoAQuando(hora(24, 19), hora(24, 21, 30), agora),
    deQuandoAQuando(hora(23, 23), hora(24, 1), agora),
    deQuandoAQuando(hora(25, 22, 58), hora(25, 22, 58), agora),
  ], ["da 0h10 à 1h20", "da 1h às 3h", "ontem, das 21h05 às 22h58", "de ontem, às 23h10, até hoje, à 1h20", "em 24/12, das 19h às 21h30", "de 23/12, às 23h, até 24/12, à 1h", "ontem, às 22h58"]);
});

test("a TV que abre o YouTube não diz nada dos filmes e das séries da lista", async () => {
  const noYoutube = { ligada: true, app: "youtube.leanback.v4", nome: "YouTube" };
  const filme = { ...DUNA, onde: { gratis: [{ s: "youtube", nome: "YouTube" }] } };
  await porNaLista(filme);
  await foiVer(filme, { servicos: filme.onde.gratis });
  assert.equal((await acompanhar(0, 30, noYoutube, { sessao: 0 })).fixo.texto, `30 min de 2h35. ${PELO_RELOGIO}`);
  await acompanhar(31, 71, DESLIGADA);
  for (let minuto = UM_DIA; minuto < UM_DIA + 120; minuto += 15) assert.equal((await olhar(minuto, noYoutube)).fixo, null);
  assert.deepEqual((await oApp()).ficou, []);
});
