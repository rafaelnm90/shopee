/**
 * A LG sem toque nenhum: ela só conta o aplicativo aberto, e quem diz o que passa são as fotos da tela que o servidor pede. O celular daqui
 * olha, fotografa e dorme como o de verdade (Vigia.java, Olheiro.java e Despertar.java).
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import { DARK as SO_NA_NETFLIX, DUNA, HBO, acaoDe, ajudante, ambiente, as, daLista, dono, foiVer, porNaLista, relogio, tocar } from "./sala_da_tv.mjs";

const LG = { tv: "TV da varanda", tipo: "lg", ligada: true };
const NA_HBO = { ...LG, app: "com.wbd.stream", nome: "HBO Max" };
const NA_ANTENA = { ...LG, app: "com.webos.app.livetv", nome: "Live TV" };
const DARK = { ...SO_NA_NETFLIX, onde: { assinatura: [HBO] } };

/** A entrada da HBO Max, como a IA a leu numa LG de verdade. */
const ENTRADA = [
  "HBO", "max", "RESIDENT EVIL", "TOP 10 18 2026 Ação", "Um entregador médico luta para sobreviver a uma", "noite repleta de caos e criaturas monstruosas nesta",
  "reinvenção da icônica saga de terror.", "Ir para o filme", "Assistir agora", "Os imperdíveis de hoje", "Chegou Agora", "Novo", "Novo",
];
/** O vídeo com os controles à vista, no ponto `minuto` de um de `total`. */
const controles = (nome, minuto, total, episodio = []) => [nome, ...episodio, tempo(minuto), `-${tempo(total - minuto)}`, "Episódios", "Você também pode gostar"];
const doDark = (episodio, minuto) => controles("Dark", minuto, 50, [`${episodio}: Segredos`]);
const tempo = (minutos) => [Math.floor(minutos / 60), Math.floor(minutos % 60), Math.round((minutos * 60) % 60)].map((n) => String(n).padStart(2, "0")).join(":");

const PROCURANDO = "Quando aparecer na tela algo da sua lista que falta ver, eu conto e marco sozinho.";
/** A tela de que a TV não dá a foto. */
const NEGA = "java.io.IOException: 404 no such service or method";

async function olhar(minuto, tv, versao = 11, teclas = []) {
  relogio(minuto);
  const { status, dados } = await ajudante("olhou", { versao, sessao: null, teclas: teclas.map(([acao, em]) => ({ tv: LG.tv, acao, em: as(em) })), tvs: [{ tv: LG.tv, tipo: "lg", apelido: "", aplicativos: { "com.wbd.stream": "HBO Max" } }], olhadas: [{ em: as(minuto), ...tv }] });
  assert.equal(status, 200);
  return dados;
}
/** Tira a foto da tela, com estes dizeres nela. Null é a IA que não respondeu. Devolve o que o servidor respondeu ao ajudante. */
async function mandarFoto(minuto, dizeres, tv, sozinha) {
  relogio(minuto);
  ambiente.IA = { run: async () => {
    if (!dizeres) throw new Error("acabou a cota");
    return { choices: [{ message: { content: dizeres.join("\n") || "SEM TEXTO" } }] };
  } };
  return (await ajudante("foto", { vez: 1, sozinha, olhada: { em: as(minuto), ...tv }, ...(dizeres === NEGA ? { erro: NEGA } : { foto: "Zm90bw==" }) })).dados;
}
/** A foto que o servidor pediu. Devolve se é para olhar já. */
const foto = async (minuto, dizeres, tv = NA_HBO) => (await mandarFoto(minuto, dizeres, tv, true)).olhar;

/**
 * Deixa passar o tempo, de um minuto a outro. A `cena` diz, em cada minuto, os dizeres da tela da HBO Max ou, se a TV está noutra coisa, o
 * que ela conta. Devolve os avisos, [[minuto, título]], cada texto novo do aviso fixo, sem os números, [[minuto, título, texto]], os
 * minutos das fotos e quanto o celular dormiu de cada vez, [[minuto, minutos]].
 */
async function passar(de, ate, cena, versao) {
  const passou = { avisos: [], fixos: [], fotos: [], dormiu: [] };
  const naTv = (minuto) => (cena(minuto)?.tv ? cena(minuto) : NA_HBO);
  let minuto = de;
  let acordado = false;
  while (minuto <= ate) {
    const veio = await olhar(minuto, naTv(minuto), versao);
    passou.avisos.push(...veio.avisos.map(({ titulo }) => [Math.round(minuto), titulo]));
    if (veio.fixo) {
      const texto = veio.fixo.texto.replace(/\d+ min/g, "N min").replace(/ Se for outro .*/, "");
      const antes = passou.fixos.at(-1);
      if (antes?.[1] !== veio.fixo.titulo || antes[2] !== texto) passou.fixos.push([Math.round(minuto), veio.fixo.titulo, texto]);
    }
    if (!veio.espera) {
      passou.dormiu.push([Math.round(minuto), veio.dormir / 60]);
      minuto += veio.dormir / 60;
      acordado = false;
      continue;
    }
    // Quem acordou sozinho só chama o serviço, que olha de novo e tira a foto.
    if (!acordado) {
      acordado = true;
      minuto += 0.01;
      continue;
    }
    let seguinte = minuto + veio.espera / 60;
    if (veio.fotografar) {
      const quando = minuto + veio.fotografar.daqui / 60;
      passou.fotos.push(quando);
      const jaOlhar = await foto(quando, cena(quando), naTv(quando));
      seguinte = jaOlhar ? quando + 0.05 : Math.max(seguinte, quando + 0.05);
    }
    minuto = seguinte;
  }
  return passou;
}
const entre = (minuto, de, ate) => minuto >= de && minuto < ate;
const porMinuto = (fotos, de, ate) => Math.round(fotos.filter((minuto) => entre(minuto, de, ate)).length / (ate - de));
const vistos = async () => (await daLista(DARK)).vistos;
const gaveta = async (nome) => JSON.parse((await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = ?1").bind(nome).first()).valor);
const perguntasDoApp = async () => (await dono("GET", "ajudante")).ficou;

test("o nome que aparece na tela basta: ele conta, marca no fim e segue no episódio que emenda", async () => {
  await porNaLista(DUNA, DARK);
  const { avisos, fixos, fotos } = await passar(0, 58, (m) => {
    if (m < 1 || m > 56) return ENTRADA;
    if (entre(m, 1.1, 1.3)) return doDark("T1 Ep.1", m - 1);
    return entre(m, 51.1, 51.3) ? doDark("T1 Ep.2", m - 51) : [];
  });
  assert.deepEqual(fixos, [
    [0, "TV da varanda na HBO Max", PROCURANDO],
    [1, "Dark T1 E1 na TV", "Começou agora. Marco sozinho quando acabar."],
    [2, "Dark T1 E1 na TV", "N min de N min. Marco sozinho quando acabar."],
    [51, "Dark T1 E2 na TV", "Começou agora. Marco sozinho quando acabar."],
    [52, "Dark T1 E2 na TV", "N min de N min. Marco sozinho quando acabar."],
    [56, "Dark T1 E2 na TV", "Parado em N min. Volto a contar quando você der o play."],
  ]);
  assert.deepEqual([avisos, await vistos()], [[[51, "Dark T1 E1 visto"]], { 1: "1" }]);
  assert.ok(fotos.length > 60 && fotos.length < 130, `no meio do episódio, basta uma foto por minuto: foram ${fotos.length}`);
});

test("da página do título ao vídeo: é ele, no episódio do botão, mesmo sem o nome aparecer de novo", async () => {
  await porNaLista(DUNA, { ...DARK, vistos: { 1: "1" } });
  const daPagina = ["Dark", "2017 Suspense", "Continuar T2 E1", "Episódios", "Mais como este", "Duna"];
  const { fixos } = await passar(0, 5, (m) => (m < 1 ? ENTRADA : m < 2 ? daPagina : []));
  assert.deepEqual(fixos.slice(0, 2).map(([minuto, titulo]) => [minuto, titulo]), [[0, "TV da varanda na HBO Max"], [2, "Dark T2 E1 na TV"]]);
});

test("a página só diz de quem é o vídeo quando foi a última coisa vista antes dele", async () => {
  await porNaLista(DUNA, { ...DARK, vistos: { 1: "1" } });
  const daPagina = ["Dark", "Assistir T2 E1", "Episódios"];
  const osEpisodios = ["Temporada 1", "1. Segredos", "50 min", "2. Mentiras", "44 min", "3. Passado", "46 min", "4. Futuro", "47 min"];
  const [NADA, DELE] = ["TV da varanda na HBO Max", "Dark T1 E2 na TV"];
  const casos = [
    ["a entrada, entre uma e o outro", ENTRADA, NADA],
    ["a página de um que não é da lista", ["Outra Série", "Assistir T1 E1", "Episódios"], NADA],
    ["a entrada, com o cartaz de um da lista, que muda sozinho", ["HBO", "max", "DUNA", "Uma família nobre.", "Ir para o filme", "Assistir agora"], NADA],
    ["uma tela com o nome de dois da lista em cima do botão", ["Dark", "DUNA", "Assistir agora"], NADA],
    ["muito tempo sem dar para ler a tela", null, NADA],
    ["a lista de episódios, mais abaixo na mesma página: dali, vale o próximo dele", osEpisodios, DELE],
  ];
  for (const [i, [caso, depois, esperado]] of casos.entries()) {
    const de = i * 100;
    const { fixos } = await passar(de, de + 4, (m) => (m < de + 1 ? daPagina : m < de + (depois ? 1.5 : 2.1) ? depois : []));
    assert.equal(fixos.at(-1)[1], esperado, caso);
  }
});

test("a pausa para a conta, e o play a retoma", async () => {
  await porNaLista(DARK);
  const { fixos, avisos } = await passar(0, 62, (m) => {
    if (m < 0.3) return doDark("T1 Ep.1", m);
    return entre(m, 20, 30) ? doDark("T1 Ep.1", 20) : [];
  });
  assert.deepEqual(fixos.map(([minuto, , texto]) => [minuto, texto]).slice(1, 7), [
    [0, "Começou agora. Marco sozinho quando acabar."],
    [1, "N min de N min. Marco sozinho quando acabar."],
    [20, "Em pausa, em N min. Volto a contar quando você der o play."],
    [30, "N min de N min. Marco sozinho quando acabar."],
    [60, "Começou agora. Marco sozinho quando acabar."],
    [61, "N min de N min. Marco sozinho quando acabar."],
  ]);
  assert.deepEqual(avisos, [[60, "Dark T1 E1 visto"]], "os 10 minutos de pausa não contam");
});

test("o Pausar e o Dar play do ajudante valem na hora, e a foto de depois diz como ela ficou", async () => {
  await porNaLista(DARK);
  const PARADA = doDark("T1 Ep.1", 10);
  const textoDe = async (minuto, teclas) => (await olhar(minuto, NA_HBO, 15, teclas)).fixo.texto.replace(/ Se for outro .*/, "");
  const [CONTANDO, PELO_AJUDANTE, PELA_FOTO] = [/^1\d min de 50 min\. Marco sozinho quando acabar\.$/, /^Em pausa, em 1\d min\. Para voltar, dê o play no ajudante:/, /^Em pausa, em 1\d min\. Volto a contar quando você der o play\.$/];
  await passar(0, 10, (m) => (m < 0.3 ? doDark("T1 Ep.1", m) : []), 15);

  assert.match(await textoDe(10.3, [["pausar", 10.2]]), PELO_AJUDANTE);
  await foto(10.4, []);
  await foto(10.6, []);
  assert.match(await textoDe(10.7), PELO_AJUDANTE, "sem os controles na tela, a foto não diz que ela voltou a tocar");
  await foto(11, PARADA);
  await foto(11.2, PARADA);
  assert.match(await textoDe(11.3), PELA_FOTO);
  // Daí em diante, quem dá o play com o controle da TV também é visto.
  await foto(12, []);
  await foto(12.2, []);
  assert.match(await textoDe(12.3), CONTANDO);

  // O play pelo ajudante não espera a foto seguinte, e a que mostra a pausa de novo vale mais que ele.
  await foto(13, PARADA);
  await foto(13.2, PARADA);
  assert.match(await textoDe(13.3), PELA_FOTO);
  assert.match(await textoDe(13.5, [["desligar", 13.4]]), PELA_FOTO, "o que ele não conhece não muda nada");
  assert.match(await textoDe(13.7, [["tocar", 13.6]]), CONTANDO);
  assert.match(await textoDe(14), CONTANDO);
  await foto(14.5, PARADA);
  assert.match(await textoDe(14.6), PELA_FOTO);
});

test("voltou ao catálogo: a conta para. Noutro título da lista, passa a ele; num que não é dela, espera e volta a procurar", async () => {
  await porNaLista(DUNA, DARK);
  const { fixos, avisos } = await passar(0, 40, (m) => {
    if (m < 0.3) return doDark("T1 Ep.1", m);
    if (entre(m, 10, 12) || entre(m, 20, 22)) return ENTRADA;
    if (entre(m, 12, 12.3)) return controles("DUNA", m - 12, 155);
    return entre(m, 22, 22.3) ? controles("Resident Evil", m - 22, 110) : [];
  });
  assert.deepEqual(fixos.slice(1).map(([minuto, titulo, texto]) => [minuto, titulo.replace(" na TV", ""), texto.split(".")[0]]), [
    [0, "Dark T1 E1", "Começou agora"], [1, "Dark T1 E1", "N min de N min"], [10, "Dark T1 E1", "Parado em N min"],
    [12, "Duna", "Começou agora"], [13, "Duna", "N min de 2h35"], [20, "Duna", "Parado em N min"], [22, "Duna", "A TV está em outro título"],
    [31, "TV da varanda na HBO Max", PROCURANDO.slice(0, -1)],
  ]);
  assert.deepEqual(avisos, [[31, "Duna parou em 8 min"]]);
});

test("um nome que não é da lista não para a conta do que nunca se leu nos controles deste aplicativo", async () => {
  await porNaLista(DARK);
  const { fixos } = await passar(0, 12, (m) => (m < 1 ? ["Dark", "Assistir T1 E1", "Episódios"] : entre(m, 5, 6) ? controles("Segredos", 4, 50) : []));
  assert.equal(fixos.at(-1)[2], "N min de N min. Marco sozinho quando acabar.");
});

test("o que não é da lista, ou já foi visto: uma foto por minuto, só para saber se ela saiu dele, até acabar", async () => {
  await porNaLista({ ...DARK, vistos: { 1: "1" } }, { ...DUNA, estado: "visto" });
  const casos = [
    ["não é da lista", (m) => controles("Resident Evil", m, 50)],
    ["não é da lista, e a tela só diz o que falta", (m) => ["Resident Evil", `-${tempo(50 - m)}`, "Episódios"]],
    ["não é da lista, e a tela diz o tempo todo dele", (m) => ["Resident Evil", `${tempo(m)} / ${tempo(50)}`, "Episódios"]],
    ["o episódio que ela já viu", (m) => doDark("T1 Ep.1", m)],
    ["o filme que ela já viu", (m) => controles("DUNA", 105 + m, 155)],
  ];
  for (const [i, [caso, noComeco]] of casos.entries()) {
    const de = i * 200;
    const { fixos, fotos, avisos } = await passar(de, de + 100, (m) => (m > de + 60 ? { ...LG, ligada: false } : m < de + 0.3 ? noComeco(m - de) : []));
    assert.deepEqual([porMinuto(fotos, de + 1, de + 49), porMinuto(fotos, de + 50.5, de + 59.5)], [1, 6], caso);
    assert.deepEqual([fixos.map(([, , texto]) => texto), avisos], [[PROCURANDO], []], caso);
  }
  assert.deepEqual(await perguntasDoApp(), [], "o que já se sabe o que era não se pergunta");
});

test("o que a TV mostrou sem ninguém saber o quê, o app pergunta depois; o que as fotos disseram, não", async () => {
  await porNaLista(DARK);
  const desligada = { ...LG, ligada: false };
  /** De que minuto a que minuto, de 10 em 10, sobra tempo para ela dizer o que viu, depois de a TV mostrar isto por duas horas. */
  const sobrou = async (de, cena) => {
    const antes = (await perguntasDoApp()).length;
    await passar(de, de + 160, (m) => (m < de + 120 ? cena(m - de) : desligada));
    return (await perguntasDoApp()).slice(antes).map(({ de: comecou, ate }) => [comecou, ate].map((hora) => Math.round((hora - as(de)) / 600_000) * 10));
  };
  assert.deepEqual(await sobrou(0, () => []), [[0, 120]]);
  assert.deepEqual(await sobrou(200, (m) => (entre(m, 40, 40.3) ? controles("Resident Evil", 38, 118) : [])), [], "o que passou antes da pausa também era ele");
  assert.deepEqual(await sobrou(400, (m) => (entre(m, 40, 40.3) ? controles("Resident Evil", 0.1, 80) : [])), [[0, 120]], "do que passou antes dele, ninguém sabe");
  assert.deepEqual(await sobrou(600, (m) => (m < 0.3 ? controles("Resident Evil", m, 110) : entre(m, 10, 11) ? ENTRADA : [])), [[0, 120]], "ela saiu dele no começo");
  assert.deepEqual(await sobrou(800, (m) => (entre(m, 38, 38.3) ? doDark("T1 Ep.1", 0.1) : m < 100 ? [] : desligada)), [[0, 40]], "nem do que passou antes do que é da lista");
});

test("depois do que ela viu da lista, o tempo é outro: não se junta ao de antes na mesma pergunta", async () => {
  await porNaLista({ ...DARK, duracao: 11, vistos: { 1: "1-2" } });
  const { avisos } = await passar(0, 130, (m) => (entre(m, 20, 20.3) ? controles("Dark", m - 20, 11, ["T2 Ep.1: Segredos"]) : m < 90 ? [] : { ...LG, ligada: false }));
  assert.deepEqual(avisos, [[31, "Dark acabou e foi para Já vi"]]);
  assert.deepEqual((await perguntasDoApp()).map(({ de, ate }) => [de, ate].map((hora) => Math.round((hora - as(0)) / 600_000) * 10)), [[0, 20], [30, 90]]);
});

test("quando o nome só aparece no meio do episódio, já se sabe o que era desde que ele começou", async () => {
  await porNaLista(DARK);
  await passar(0, 90, (m) => (entre(m, 38, 38.3) ? doDark("T1 Ep.1", 37) : m < 60 ? [] : { ...LG, ligada: false }));
  assert.deepEqual([await vistos(), await perguntasDoApp()], [{ 1: "1" }, []]);
  assert.deepEqual((await gaveta("quem-via")).ficou, [], "nem ocupa o lugar do que ainda se pergunta");
});

test("o cartão da TV diz o que o ajudante faz, e o aviso leva a dizer o que ela vê", async () => {
  await porNaLista(DARK);
  await olhar(0, NA_HBO);
  const { fixo, cartoes } = await olhar(0.1, NA_HBO);
  assert.deepEqual([fixo.abrir, fixo.botoes.map(([rotulo]) => rotulo)], ["#na-tv", ["Não sou eu"]]);
  assert.deepEqual([cartoes[0].estado, cartoes[0].texto], ["TV ativa agora, na HBO Max.", "Olho a tela dela de tempo em tempo: quando aparecer algo da sua lista que falta ver, eu conto e marco sozinho."]);
});

test("da página do que já foi visto, o vídeo também é ele, e nada conta", async () => {
  await porNaLista({ ...DUNA, estado: "visto" });
  const { fixos, fotos } = await passar(0, 20, (m) => (m < 1 ? ["DUNA", "Assistir novamente", "Trailer"] : []));
  assert.deepEqual([fixos.length, porMinuto(fotos, 3, 20)], [1, 1]);
});

test("horas sem saber o que é: as fotos vão rareando, e o celular dorme", async () => {
  await porNaLista(DARK);
  const { fotos, fixos, dormiu } = await passar(0, 240, (m) => (m < 1 ? ENTRADA : []));
  assert.deepEqual([[1, 31], [31, 121], [121, 240]].map(([de, ate]) => porMinuto(fotos, de, ate)), [6, 2, 0]);
  assert.ok(fotos.some((m) => m > 200));
  assert.deepEqual([fixos.length, dormiu[0]], [1, [121, 5]]);
  assert.ok(dormiu.length > 20, `depois da foto, ele dorme de novo: foram ${dormiu.length} vezes`);
});

test("a cota do dia: acabou, ninguém fotografa mais até o seguinte", async () => {
  await porNaLista(DARK);
  // Sempre algo novo na tela, de manhã até a noite: a cota conta de meia-noite a meia-noite de Greenwich, as nove da noite daqui.
  const { fotos } = await passar(60, 25 * 60 + 15, (m) => (Math.floor(m / 20) % 2 ? ENTRADA : []));
  assert.equal(fotos.filter((m) => m < 25 * 60).length, 1400);
  assert.ok(fotos.filter((m) => m >= 25 * 60).length > 20);
});

test("Não sou eu: ninguém fotografa nem pergunta mais nada enquanto ela continuar ali", async () => {
  await porNaLista(DARK);
  await passar(0, 2, () => ENTRADA);
  await tocar(2.1, acaoDe((await olhar(2.05, NA_HBO)).fixo, "Não sou eu"));
  const { fixos, fotos, dormiu } = await passar(2.2, 90, () => doDark("T1 Ep.1", 5));
  assert.deepEqual([fixos, fotos, dormiu[0]], [[], [], [2, 5]]);
  assert.deepEqual(await perguntasDoApp(), []);
  // Ela sai do streaming, e noutra hora volta a ele.
  await passar(90, 140, () => NA_ANTENA);
  assert.equal((await passar(140, 142, () => doDark("T1 Ep.1", 5))).fixos.at(-1)[1], "Dark T1 E1 na TV");
});

test("o Não sou eu do cartão da LG faz o mesmo que o do aviso, e o Sou eu que vem no lugar dele traz as fotos de volta", async () => {
  await porNaLista(DARK);
  const ver = (minuto) => olhar(minuto, NA_HBO, 20);
  const botoes = ({ cartoes: [cartao] }) => cartao.botoes.map(({ rotulo }) => rotulo);
  const toqueDe = ({ cartoes: [cartao] }, qual) => cartao.botoes.find(({ rotulo }) => rotulo === qual).toque;
  await ver(0);
  const procurando = await ver(0.1);
  assert.deepEqual(botoes(procurando), ["Ler o nome na tela da TV", "Dizer o que estou vendo", "Não sou eu"]);
  await tocar(0.2, toqueDe(procurando, "Não sou eu"));
  const calada = await ver(0.3);
  assert.deepEqual([calada.fotografar, calada.cartoes[0].texto, botoes(calada).at(-1)], [undefined, "Você disse que não é você, então não conto nem marco nada.", "Sou eu"]);
  await tocar(0.4, toqueDe(calada, "Sou eu"));
  assert.ok((await ver(0.5)).fotografar);
});

test("fora dos streamings, no YouTube, com a TV desligada ou com o ajudante de antes, nada de foto", async () => {
  await porNaLista(DARK);
  const { fixo, fotografar, dormir } = await olhar(0, NA_ANTENA);
  assert.deepEqual([fixo, fotografar, dormir], [null, undefined, 300], "ligada, ela pode entrar num streaming a qualquer hora");
  assert.deepEqual((({ fixo, fotografar, dormir }) => [fixo, fotografar, dormir])(await olhar(5, { ...LG, app: "youtube.leanback.v4", nome: "YouTube" })), [null, undefined, 300]);
  assert.equal((await olhar(10, { ...LG, ligada: false })).dormir, 900);
  assert.equal((await olhar(15, { tv: LG.tv, tipo: "lg", erro: "timeout" })).dormir, 900);
  assert.deepEqual((({ fixo, fotografar, dormir }) => [fixo, fotografar, dormir])(await olhar(20, NA_HBO, 10)), [null, undefined, 900]);
});

test("o celular acorda no meio de um episódio: quando o seguinte emenda, o de antes também foi visto", async () => {
  await porNaLista(DARK);
  // Ele não viu o primeiro começar nem o nome dele, e o segundo começa aos 18 minutos.
  const { avisos } = await passar(0, 20, (m) => (entre(m, 18, 18.3) ? doDark("T1 Ep.2", m - 18) : []));
  assert.deepEqual([avisos, await vistos(), await perguntasDoApp()], [[[18, "Dark T1 E1 visto"]], { 1: "1" }, []]);
});

test("o de antes só foi visto se passou mesmo, e não quando a pessoa já começa pelo segundo", async () => {
  const oSegundo = (m, comecou) => (entre(m, comecou, comecou + 0.3) ? doDark("T1 Ep.2", m - comecou) : []);
  const casos = [
    ["ela estava escolhendo", (m) => (m < 20 ? ENTRADA : oSegundo(m, 21)), {}],
    ["ele viu o vídeo começar, e não passou nem a metade", (m) => (m < 5 ? ENTRADA : oSegundo(m, 25)), {}],
    ["o segundo já ia no meio, e podia ser ele desde o começo", (m) => (entre(m, 20, 20.3) ? doDark("T1 Ep.2", 10) : []), {}],
    ["passou mais da metade", (m) => (m < 5 ? ENTRADA : oSegundo(m, 31)), { 1: "1" }],
  ];
  await porNaLista({ ...DARK, vistos: {} });
  for (const [i, [caso, cena, esperado]] of casos.entries()) {
    const de = i * 200;
    await passar(de, de + 100, (m) => (m < de + 40 ? cena(m - de) : { ...LG, ligada: false }));
    assert.deepEqual(await vistos(), esperado, caso);
  }
});

test("o tempo escrito na tela não é o dele, e pode ser outro com o mesmo nome: com a dúvida, o de antes também não se marca", async () => {
  await porNaLista(DARK);
  const { fixos } = await passar(0, 22, (m) => (entre(m, 20, 20.3) ? controles("Dark", m - 20, 20, ["T1 Ep.2: Segredos"]) : []));
  assert.deepEqual([fixos.at(-1).slice(0, 2), await vistos()], [[20, "Dark T1 E2 na TV?"], undefined]);
});

test("o palpite de que ela voltou ao que tinha parado: a tela confirma ou diz que é outro", async () => {
  await porNaLista(DUNA, DARK);
  const desligada = { ...LG, ligada: false };
  await passar(0, 30, (m) => (m < 0.3 ? doDark("T1 Ep.1", m) : m < 10 ? [] : desligada));
  const palpite = [12, "A TV está na HBO Max"];
  for (const [de, tela, titulo] of [[60, doDark("T1 Ep.1", 20), "Dark T1 E1 na TV"], [180, controles("DUNA", 20, 155), "Duna na TV"]]) {
    const { fixos } = await passar(de, de + 24, (m) => (m < de + 1 ? ENTRADA : entre(m, de + 16, de + 16.3) ? tela : []));
    assert.deepEqual(fixos.map(([minuto, dizia]) => [minuto - de, dizia]).slice(1, 3), [palpite, [16, titulo]]);
    assert.equal(fixos.at(-1)[2], "N min de N min. Marco sozinho quando acabar.".replace("de N min", titulo === "Duna na TV" ? "de 2h35" : "de N min"));
    await passar(de + 24, de + 60, () => desligada);
  }
});

test("sem palpite enquanto a tela mostra o catálogo, ou o que não é da lista", async () => {
  await porNaLista(DARK);
  const desligada = { ...LG, ligada: false };
  await passar(0, 30, (m) => (m < 0.3 ? doDark("T1 Ep.1", m) : m < 10 ? [] : desligada));
  for (const [de, cena] of [[60, () => ENTRADA], [180, (m) => (m < 180.3 ? controles("Resident Evil", 1, 110) : [])]]) {
    const { fixos } = await passar(de, de + 25, cena);
    assert.deepEqual(fixos.map(([, , texto]) => texto), [PROCURANDO]);
    await passar(de + 25, de + 60, () => desligada);
  }
});

test("a TV que não se deixa fotografar, e a IA fora do ar", async () => {
  await porNaLista(DARK);
  const semLer = await passar(0, 3, () => null);
  assert.deepEqual([semLer.fixos.length, semLer.fotos.length], [1, 7], "uma a cada meio minuto, até ela voltar");
  const negando = await passar(4, 60, () => NEGA);
  assert.deepEqual([negando.fixos.length, negando.fotos.length, Math.round(negando.fotos.at(-1))], [1, 7, 7], "ela insiste no não por 3 minutos");
  const UMA_SEMANA = 7 * 24 * 60;
  const { fixos, fotos } = await passar(60, UMA_SEMANA - 60, () => []);
  assert.deepEqual([fixos, fotos], [[], []]);
  assert.equal((await passar(UMA_SEMANA + 60, UMA_SEMANA + 61, () => [])).fixos.length, 1, "ela pode ter mudado");
});

test("a TV que acabou de ligar pode dizer que não dá a foto, e logo depois dar", async () => {
  await porNaLista(DUNA, DARK);
  const { fixos } = await passar(0, 5, (m) => (m < 2 ? NEGA : m < 2.5 ? doDark("T1 Ep.1", m - 2) : []));
  assert.deepEqual(fixos.slice(0, 2).map(([minuto, titulo]) => [minuto, titulo]), [[0, "TV da varanda na HBO Max"], [2, "Dark T1 E1 na TV"]]);
  // O não de antes de uma foto já não conta: são outros 3 minutos.
  assert.equal((await passar(60, 62, (m) => (m < 60.4 ? [] : NEGA))).fotos.length > 3, true);
  assert.equal((await gaveta("na-tela"))[LG.tv].oQue, "");
});

test("a foto que deu certo no toque da pessoa desfaz o não de antes", async () => {
  await porNaLista(DUNA, DARK);
  await passar(0, 5, () => NEGA);
  assert.equal((await olhar(6, NA_HBO)).fotografar, undefined);
  assert.equal((await mandarFoto(6.1, NEGA, NA_HBO)).texto.startsWith("Esta TV não me deu a foto da tela dela."), true);
  assert.equal((await olhar(6.2, NA_HBO)).fotografar, undefined, "o toque que também ouviu um não");
  assert.equal((await mandarFoto(6.3, ENTRADA, NA_HBO)).deNovo, 3);
  assert.deepEqual((await olhar(6.4, NA_HBO)).fotografar, { tv: 0, daqui: 0 });
  // O não que vier agora é outro: conta do começo.
  await foto(6.5, NEGA);
  assert.ok((await olhar(6.6, NA_HBO)).fotografar);
  await passar(7, 12, () => NEGA);
  assert.equal((await olhar(13, NA_HBO)).fotografar, undefined);
  // Toda preta é a do vídeo sem os controles: a TV deixou.
  relogio(13.1);
  await ajudante("foto", { vez: 1, olhada: { em: as(13.1), ...NA_HBO }, preta: true });
  assert.ok((await olhar(13.2, NA_HBO)).fotografar);
});

test("em que parte do streaming a TV está, pelo que está escrito nela", async () => {
  await porNaLista(DUNA, DARK);
  const naTela = async (minuto, dizeres, tv) => {
    await foto(minuto, dizeres, tv);
    return (await gaveta("na-tela"))[LG.tv].oQue;
  };
  const [DA_DUNA, DO_DARK] = [["DUNA", "Assistir agora"], ["Dark", "Assistir T1 E1"]];
  for (const [i, [caso, dizeres, esperado, tv]] of [
    ["um pedaço do logotipo", ["max"], "abrindo"],
    ["o logotipo em duas linhas, que sozinhas não dizem nada", ["globo", "play"], "abrindo", { ...LG, app: "globoplaywebos", nome: "Globoplay" }],
    ["a escolha do perfil", ["Quem está assistindo?", "Ana", "Bia"], "perfil"],
    ["o que há sobre um título", ["Trailers", "Detalhes", "Elenco"], "catalogo"],
    ["a página de um da lista, que ela só está olhando", DO_DARK, "catalogo"],
    ["um só destes dizeres pode ser da cena", ["Detalhes"], "video"],
  ].entries()) assert.equal(await naTela(i / 10, dizeres, tv), esperado, caso);
  await foiVer(DARK, { em: 1, servicos: [HBO] });
  assert.deepEqual([await naTela(1.1, DO_DARK), await naTela(1.2, DA_DUNA)], ["pagina", "catalogo"], "só a do que ela foi ver é a página que falta o play");
});

test("o tempo sozinho na tela da Netflix é o que falta do vídeo; na dos outros, o que já passou", async () => {
  for (const [tv, esperado] of [[{ ...LG, app: "netflix", nome: "Netflix" }, [0, 50]], [NA_HBO, [-50, 40]]]) {
    await foto(0, ["Resident Evil", tempo(50), "Episódios"], tv);
    const { comecou, acaba } = (await gaveta("na-tela"))[LG.tv];
    assert.deepEqual([comecou, acaba].map((hora) => (hora - as(0)) / 60_000), esperado, tv.nome);
  }
});

test("do que alguém vê, só fica guardado o que as telas do aplicativo dizem: a legenda, não", async () => {
  await porNaLista(DARK);
  await passar(0, 2, (m) => (m < 0.5 ? ENTRADA : m < 1 ? ["— Onde está o Jonas?", "— Ele saiu."] : m < 1.5 ? doDark("T1 Ep.1", m) : []));
  const { results } = await ambiente.BANCO.prepare("SELECT dados FROM leituras ORDER BY em").all();
  assert.deepEqual(results.map(({ dados }) => JSON.parse(dados).tela.split("\n")[0]), ["HBO", "Dark"]);
});

test("de quanto em quanto tempo ele fotografa: em seguida quando o nome pode aparecer, e uma por minuto no resto", async () => {
  await porNaLista(DARK);
  const { fotos, avisos } = await passar(0, 80, (m) => {
    if (m < 0.3) return doDark("T1 Ep.1", m);
    if (entre(m, 10, 20)) return ENTRADA;
    return entre(m, 30, 35) ? doDark("T1 Ep.1", 20) : [];
  });
  assert.deepEqual(avisos, [[65, "Dark T1 E1 visto"]]);
  for (const [oQue, de, ate, quantas] of [
    ["acabou de começar", 0, 3, 6], ["no meio", 4, 10, 1], ["no catálogo", 11, 20, 6], ["voltou ao vídeo, que pode ser outro", 20.5, 22.5, 6], ["no meio, de novo", 24, 30, 1],
    ["em pausa", 31, 35, 2], ["no meio, depois dela", 37, 59, 1], ["nos créditos", 61, 65, 6], ["o seguinte começou", 65.5, 67.5, 6], ["no meio dele", 69, 80, 1],
  ]) assert.equal(porMinuto(fotos, de, ate), quantas, oQue);
});

test("a foto diz quando vale olhar a TV já, e quando nada mudou", async () => {
  await porNaLista(DARK);
  const parado = doDark("T1 Ep.1", 1);
  const casos = [
    ["a primeira", ENTRADA, true], ["a mesma", ENTRADA, false], ["pode ser o vídeo", [], true], ["é o vídeo", [], true], ["segue nele", [], false],
    ["o nome", parado, true], ["parou", parado, true], ["segue parado", parado, false], ["voltou a andar", [], true],
  ];
  for (const [i, [caso, dizeres, esperado]] of casos.entries()) {
    await olhar(i / 4, NA_HBO);
    assert.equal(await foto(i / 4 + 0.1, dizeres), esperado, caso);
  }
});

test("uma foto só, ou a que não deu para ler, não muda o que já se sabia", async () => {
  await porNaLista(DUNA, DARK);
  const daPagina = ["Dark", "Assistir T1 E1", "Episódios"];
  /** Passa por estas telas, uma a cada 10 segundos a partir do minuto, e diz como ficou. */
  const depoisDe = async (de, ...telas) => {
    for (const [i, dizeres] of telas.entries()) {
      await olhar(de + i / 6, NA_HBO);
      await foto(de + i / 6 + 0.1, dizeres);
    }
    const { fixo } = await olhar(de + telas.length / 6, NA_HBO);
    return fixo && `${fixo.titulo.replace(" na TV", "")}: ${fixo.texto.split(".")[0]}`;
  };
  const NADA = `TV da varanda na HBO Max: ${PROCURANDO.slice(0, -1)}`;
  assert.equal(await depoisDe(0, daPagina, [], daPagina), NADA, "a tela preta entre uma e outra não é o vídeo");
  assert.equal(await depoisDe(2, daPagina, controles("Resident Evil", 0.1, 110), [], []), NADA, "os controles valem mais que a página");
  assert.equal(await depoisDe(3, daPagina, [], controles("Resident Evil", 0.1, 110)), NADA);
  assert.equal(await depoisDe(4, daPagina, controles("DUNA", 0.1, 155), [], []), "Duna: Começou agora");
  assert.equal(await depoisDe(6, ENTRADA, null, ENTRADA), "Duna: Parado em 2 min", "a que ele não leu não desfaz a conta das duas");
  assert.equal(await depoisDe(8, [], ENTRADA, []), "Duna: 3 min de 2h35", "uma do catálogo, sozinha, também não a para");
});

test("a foto velha não segura a conta, e o tempo solto na tela não é pausa", async () => {
  await porNaLista(DUNA);
  for (const minuto of [0, 0.2]) {
    await olhar(minuto, NA_HBO);
    await foto(minuto + 0.1, controles("DUNA", 20.1, 155));
  }
  assert.equal((await olhar(0.35, NA_HBO)).fixo.texto, "Em pausa, em 20 min. Volto a contar quando você der o play.");
  assert.match((await olhar(2.35, NA_HBO)).fixo.texto, /^Em pausa, em 20 min/);
  // As fotos deixam de chegar: vale o que a TV conta, que é estar na HBO Max.
  for (const [minuto, texto] of [[3.35, "20 min de 2h35"], [4.35, "21 min de 2h35"]]) assert.equal((await olhar(minuto, NA_HBO)).fixo.texto.split(".")[0], texto);
  for (const minuto of [5, 5.2]) {
    await foto(minuto, ["DUNA", "01:13:02"]);
    assert.match((await olhar(minuto + 0.1, NA_HBO)).fixo.texto, /^22 min de 2h35/);
  }
});

test("o que não é da lista acaba, e a conta do de antes segue; o nome dele na tela a retoma na hora", async () => {
  await porNaLista(DARK);
  const { fixos } = await passar(0, 32, (m) => {
    if (m < 0.3) return doDark("T1 Ep.1", m);
    if (entre(m, 10, 10.3)) return controles("Um Curta", m - 10, 5);
    if (entre(m, 20, 20.3)) return controles("Resident Evil", m - 20, 110);
    return entre(m, 25, 25.3) ? doDark("T1 Ep.1", m - 10) : [];
  });
  const naConta = "N min de N min. Marco sozinho quando acabar.";
  const NOUTRO = fixos.find(([, , texto]) => /outro título/.test(texto))[2];
  assert.deepEqual(fixos.map(([minuto, , texto]) => [minuto, texto]).slice(2), [[1, naConta], [10, NOUTRO], [15, naConta], [20, NOUTRO], [25, naConta]]);
});

test("sem o episódio na tela, o de antes não se adivinha", async () => {
  await porNaLista(DARK);
  // Ela parou no segundo, sem ter visto o primeiro.
  await passar(0, 40, (m) => (m < 0.3 ? doDark("T1 Ep.2", m) : m < 5 ? [] : { ...LG, ligada: false }));
  const { avisos, fixos } = await passar(60, 74, (m) => (entre(m, 70, 70.3) ? controles("Dark", m - 70, 50) : []));
  assert.deepEqual([avisos, fixos.at(-1)[1], await vistos()], [[], "Dark T1 E2 na TV", undefined]);
});

test("ela volta ao streaming, já num vídeo: as fotos vão em seguida de novo", async () => {
  await porNaLista(DARK);
  const { fotos } = await passar(0, 50, (m) => (entre(m, 35, 40) ? NA_ANTENA : []));
  assert.equal(porMinuto(fotos, 45, 50), 6);
});

test("na conta também: a cota do dia acaba, o palpite pede as fotos em seguida, e o Não sou eu as para", async () => {
  await porNaLista(DARK);
  await passar(0, 60, (m) => (m < 0.3 ? doDark("T1 Ep.1", m) : m < 10 ? [] : { ...LG, ligada: false }));
  // Ela volta: o palpite vem aos 12 minutos, e ainda não se sabe o que é.
  const { fixos, fotos } = await passar(60, 80, () => []);
  assert.deepEqual([fixos.at(-1).slice(0, 2), porMinuto(fotos, 73, 79)], [[72, "A TV está na HBO Max"], 6]);
  await ambiente.BANCO.prepare("UPDATE segredos SET valor = json_set(valor, '$.\"TV da varanda\".fotos', 1400) WHERE nome = 'na-tela'").run();
  assert.deepEqual((await passar(80.1, 84, () => doDark("T1 Ep.1", 20))).fotos, []);
});

test("Não sou eu, já com a conta andando: o que ele procurou antes disso não traz as fotos de volta", async () => {
  await porNaLista(DARK);
  await passar(0, 26, (m) => (m < 25 ? ENTRADA : doDark("T1 Ep.1", m - 25)));
  await tocar(26.1, acaoDe((await olhar(26.05, NA_HBO)).fixo, "Não sou eu"));
  const { fixos, fotos } = await passar(26.2, 60, () => doDark("T1 Ep.1", 5));
  assert.deepEqual([fixos, fotos], [[], []]);
});
