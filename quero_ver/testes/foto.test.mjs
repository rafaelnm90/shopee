/** O nome lido na foto da tela da TV que só conta o aplicativo: o que se tira do que está escrito nela, e a conta que começa dali. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import {
  DARK, DUNA, HBO, NETFLIX, UM_MINUTO, acaoDe, acompanhar, ajudante, ambiente, as, daLista, dono, episodios, foiVer, olhar, pedir, porNaLista, relogio, tocar,
} from "./sala_da_tv.mjs";

const LG = { tv: "TV da varanda", tipo: "lg", ligada: true };
const NA_HBO = { ...LG, app: "com.wbd.stream", nome: "HBO Max" };
const NA_NETFLIX = { ...LG, app: "netflix", nome: "Netflix" };
const NO_MENU = { ...LG, app: "com.webos.app.home" };
/** Não é uma imagem de verdade: quem a abre é só a IA. */
const FOTO = Buffer.from("a foto da tela, em JPG").toString("base64");
const MATRIX = { ...DUNA, id: "filme-603", tmdb: 603, titulo: "Matrix", original: "The Matrix", ano: 1999, duracao: 136 };

/** O que a IA recebeu, um pedido por foto. */
let pedidos;
beforeEach(() => (pedidos = []));

/** O ajudante mandou uma foto da tela da TV, com estes dizeres nela. Com uma função no lugar deles, é ela que faz as vezes da IA. */
async function foto(minuto, dizeres, { tv = NA_HBO, ...resto } = {}) {
  relogio(minuto);
  const ia = typeof dizeres === "function" ? dizeres : () => dizeres.join("\n");
  ambiente.IA = { run: async (...pedido) => {
    pedidos.push(pedido);
    return { choices: [{ message: { content: ia() } }] };
  } };
  const { status, dados } = await ajudante("foto", { vez: 1, olhada: { em: as(minuto), ...tv }, foto: FOTO, ...resto });
  assert.equal(status, 200);
  return dados;
}
const rotulos = ({ botoes }) => botoes.map(({ rotulo }) => rotulo);
const naTv = async (minuto, tv = NA_HBO) => (({ vendo, foi, texto }) => [vendo, foi, texto])((await olhar(minuto, [tv])).cartoes[0]);
const leituras = async () => (await ambiente.BANCO.prepare("SELECT app, dados FROM leituras ORDER BY em").all()).results.map(({ app, dados }) => [app, JSON.parse(dados)]);

test("o filme lido na tela passa a ser contado do ponto em que está, e é marcado quando acaba", async () => {
  await porNaLista(DUNA, MATRIX);
  await acompanhar(0, 3, [NA_HBO]);
  assert.deepEqual(await foto(4, ["DUNA", "31:00", "-2:04:00"]), {
    titulo: "Achei: Duna", texto: "Foi o que li na tela da TV. Vou contando, e marco sozinho quando acabar.",
    botoes: [{ rotulo: "Abrir no Quero Ver", abrir: "#t-filme-438631" }], deNovo: null,
  });
  assert.deepEqual(await naTv(5), ["Duna", 21, "32 min de 2h35. Marco sozinho quando acabar."]);
  assert.deepEqual((await acompanhar(6, 127, [NA_HBO])).avisos, []);
  assert.deepEqual((await acompanhar(128, 129, [NA_HBO])).avisos, [[128, "Duna foi para Já vi"]]);
  assert.deepEqual([(await daLista(DUNA)).estado, (await daLista(MATRIX)).estado], ["visto", "quero"]);
});

test("a IA só recebe a foto e o pedido de copiar o que está escrito nela: nada da lista vai junto, e a foto não fica guardada", async () => {
  await porNaLista(DUNA, DARK);
  await foto(0, ["DUNA", "31:00", "-2:04:00"]);
  const [[modelo, { messages, temperature }]] = pedidos;
  assert.match(modelo, /^@cf\//);
  assert.equal(temperature, 0);
  assert.deepEqual(messages.map(({ role, content }) => [role, content.map(({ type }) => type)]), [["user", ["text", "image_url"]]]);
  assert.equal(messages[0].content[1].image_url.url, `data:image/jpeg;base64,${FOTO}`);
  assert.doesNotMatch(messages[0].content[0].text, /duna|dune|dark/i);
  assert.deepEqual(await leituras(), [["com.wbd.stream", { partes: "foto", tela: "DUNA\n31:00\n-2:04:00" }]]);
});

test("a série lida na tela vai para o episódio que ela diz; sem ele, para o seguinte da pessoa", async () => {
  await porNaLista({ ...DARK, onde: { assinatura: [HBO] }, vistos: { 1: "1" } });
  const disse = await foto(0, ["Dark", "T2:E1 Começos e Fins", "10:00 / 50:00"]);
  assert.deepEqual([disse.titulo, disse.texto, disse.botoes], ["Achei: Dark T2 E1", "Foi o que li na tela da TV. Vou contando, e marco sozinho quando acabar.", [{ rotulo: "É outro episódio", abrir: "#t-serie-70523" }]]);
  assert.deepEqual((await naTv(1)).slice(0, 2), ["Dark T2 E1", 22]);
  // A pessoa mandou parar e foi a outro, com o nome no meio da linha.
  assert.equal((await foto(5, ["Dark: T1 E2 - Mentiras", "00:02:00", "-00:48:00"])).titulo, "Achei: Dark T1 E2");

  await dono("PUT", "vendo", { t: null });
  const semEle = await foto(60, ["DARK", "12:00", "-38:00"]);
  assert.deepEqual([semEle.titulo, semEle.texto], ["Achei: Dark T1 E2", "A tela não diz o episódio. Se não for este, me diga qual é. Vou contando, e marco sozinho quando acabar."]);
  assert.deepEqual((await naTv(61)).slice(0, 2), ["Dark T1 E2", 26]);
});

test("reconhece o nome como a tela o escreve: em outra língua, sem os sinais, em várias linhas, e nunca pela metade", async () => {
  const PARTE_2 = { ...DUNA, id: "filme-693134", tmdb: 693134, titulo: "Duna: Parte 2", original: "Dune: Part Two", duracao: 167 };
  const ESPACO = { ...DUNA, id: "filme-1", tmdb: 1, titulo: "A Casa do Relógio na Beira do Mar", original: "", duracao: 100 };
  await porNaLista(DUNA, PARTE_2, ESPACO, DARK);
  const achou = async (...dizeres) => {
    await dono("PUT", "vendo", { t: null });
    const { titulo, texto } = await foto(0, dizeres);
    return titulo || texto;
  };
  assert.equal(await achou("DUNA", "PARTE 2", "20:00", "-2:27:00"), "Achei: Duna: Parte 2", "a primeira linha é o nome de outro");
  assert.equal(await achou("dune part two", "20:00", "-2:27:00"), "Achei: Duna: Parte 2");
  assert.equal(await achou("A CASA DO", "RELÓGIO", "NA BEIRA", "DO MAR", "20:00", "-1:20:00"), "Achei: A Casa do Relógio na Beira do Mar");
  assert.equal(await achou("Voltar", "Duna", "Legendas", "20:00", "-2:15:00"), "Achei: Duna");
  assert.equal(await achou("Duna, a visita", "20:00", "-2:15:00"), 'Li "Duna, a visita" na tela, mas não o nome de nada da sua lista.');
  assert.equal(await achou("Mais como Dark", "20:00", "-20:00"), 'Li "Mais como Dark" na tela, mas não o nome de nada da sua lista.');
  await porNaLista({ ...DUNA, id: "filme-1271", tmdb: 1271, titulo: "300", original: "", duracao: 117 });
  assert.equal(await achou("Farol", "3:00", "-1:54:00"), 'Li "Farol" na tela, mas não o nome de nada da sua lista.', "um tempo não é o nome de um filme");
  assert.equal(await achou("300", "3:00", "-1:54:00"), "Achei: 300");
});

test("só vale a tela do vídeo: a página do título e as do catálogo também têm o nome, e a pessoa ainda não começou a ver", async () => {
  await porNaLista(DUNA, MATRIX, { ...DARK, onde: { assinatura: [HBO] } });
  const semVideo = { titulo: "", texto: 'Vi "Duna" na tela, mas não o tempo do vídeo. Comece a ver e pause.', botoes: [], deNovo: 3 };
  assert.deepEqual(await foto(0, ["DUNA", "2021", "2 h 35 min", "14", "Assistir"]), semVideo);
  assert.deepEqual(await foto(0, ["Continue assistindo", "Duna", "Para você"]), semVideo);
  assert.deepEqual(await foto(0, ["Quem está assistindo?", "Duna"]), semVideo);
  assert.deepEqual(await foto(0, ["Continue watching", "Duna"]), semVideo);
  assert.deepEqual(await foto(0, ["Duna", "20:01"]), semVideo, "a hora do relógio da TV");
  assert.deepEqual(await foto(0, ["Duna", "21:00", "22:35"]), semVideo, "o horário de um programa");
  const comUmaHora = ["Início", "Séries", "Filmes", "Duna", "Estreia hoje, 22:00", "Assistir", "Minha lista", "Trailer", "Detalhes"];
  assert.deepEqual(await foto(0, comUmaHora), semVideo, "um tempo só, no meio de muitos dizeres, é uma hora qualquer");
  assert.match((await foto(0, ["Dark", "T1 E2", "Continuar"])).texto, /^Vi "Dark" na tela, mas não o tempo do vídeo\./, "o episódio também está na página da série");
  assert.match((await foto(0, ["Duna", "Matrix", "10:00", "-20:00"])).texto, /^Há mais de um nome da sua lista na tela/);
  assert.match((await foto(0, ["Duna", "0:30", "-2:00"])).texto, /^Vi "Duna" na tela, mas o vídeo tem outro tempo: pode ser só o trailer\.$/);
  assert.equal((await olhar(1, [NA_HBO])).fixo, null, "nada começou a ser contado");
});

test("sem o ponto na tela, conta dali em diante; na Netflix, o tempo que aparece sozinho é o que falta", async () => {
  await porNaLista(DUNA, MATRIX, DARK);
  const semPonto = "Foi o que li na tela da TV. Não vi quanto já passou, e conto a partir de agora.";
  assert.equal((await foto(0, ["Duna", "41:00"])).texto, semPonto);
  assert.deepEqual((await naTv(1)).slice(0, 2), ["Duna", 1]);
  const muitosDizeres = ["Voltar", "Áudio", "Legendas", "Episódios", "Do começo", "Próximo", "Sinopse", "Elenco", "Matrix", "1:02:00"];
  assert.equal((await foto(5, muitosDizeres)).titulo, "Achei: Matrix", "o que não pode ser uma hora é o tempo do vídeo, com qualquer coisa em volta");
  const daNetflix = await foto(10, ["Matrix", "36:00"], { tv: NA_NETFLIX });
  assert.deepEqual([daNetflix.titulo, daNetflix.texto], ["Achei: Matrix", "Foi o que li na tela da TV. Vou contando, e marco sozinho quando acabar."]);
  assert.deepEqual(await naTv(11, NA_NETFLIX), ["Matrix", 74, "1h41 de 2h16. Marco sozinho quando acabar."]);
  // Parada há um tempo, ela troca os controles por um resumo.
  assert.equal((await foto(20, ["Você está assistindo", "Dark", "Temporada 1: Ep. 2", "Mentiras"], { tv: NA_NETFLIX })).titulo, "Achei: Dark T1 E2");
});

test("sem o sinal de menos, o segundo tempo é o total ou o que falta, o que chegar mais perto da duração do título", async () => {
  await porNaLista(DUNA);
  const onde = async (minuto, ...tempos) => {
    await foto(minuto, ["Duna", ...tempos]);
    return (await naTv(minuto)).at(-1).split(".")[0];
  };
  assert.equal(await onde(0, "31:00", "2:35:00"), "31 min de 2h35");
  assert.equal(await onde(1, "31:00", "2:04:00"), "31 min de 2h35", "o que falta");
  assert.equal(await onde(2, "2:04:00", "31:00"), "2h04 de 2h35", "o que falta, depois do meio");
});

test("de dois com o mesmo nome no mesmo streaming, vale o que combina com a tela, e o outro fica a um toque", async () => {
  const [ANTIGA, NOVA] = [1998, 2016].map((ano, i) => ({ ...DARK, id: `serie-${i + 1}`, tmdb: i + 1, titulo: "Trio", original: "Trio", ano, duracao: 22, porTemporada: [[1, 9], [2, 9]], onde: { assinatura: [HBO] } }));
  await porNaLista(ANTIGA, { ...NOVA, vistos: { 1: "1-2" } });
  const nova = await foto(0, ["Trio", "T1 E3", "2:00", "-20:00"]);
  assert.deepEqual([nova.titulo, nova.botoes], ["Achei: Trio T1 E3 (2016)", [{ rotulo: "É outro episódio", abrir: "#t-serie-2" }, { rotulo: "É a série de 1998", abrir: "#t-serie-1" }]]);
  await dono("PUT", "vendo", { t: null });
  assert.equal((await foto(1, ["Trio", "T1 E1", "2:00", "-20:00"])).titulo, "Achei: Trio T1 E1 (1998)");
  assert.equal((await foto(2, ["Trio", "T1 E3", "2:00", "-20:00"])).titulo, "Achei: Trio T1 E3 (1998)", "o que já se acompanhava nesta TV");

  // Entre filmes, o tempo do vídeo; e o que está neste streaming vale mais que o de outro.
  const DE_1984 = { ...DUNA, id: "filme-841", tmdb: 841, ano: 1984, duracao: 137 };
  await porNaLista(DUNA, DE_1984);
  const umFilme = await foto(3, ["Duna", "17:00", "-2:00:00"]);
  assert.deepEqual([umFilme.titulo, rotulos(umFilme)], ["Achei: Duna (1984)", ["Abrir no Quero Ver", "É o filme de 2021"]]);
});

test("de dois com o mesmo nome, só entra o que passa no streaming em que a TV está", async () => {
  await porNaLista(DUNA, { ...DUNA, id: "filme-841", tmdb: 841, ano: 1984, duracao: 137, onde: { assinatura: [NETFLIX] } });
  const daqui = await foto(0, ["Duna", "17:00"]);
  assert.deepEqual([daqui.titulo, rotulos(daqui), daqui.botoes[0].abrir], ["Achei: Duna", ["Abrir no Quero Ver"], "#t-filme-438631"]);
  assert.equal((await foto(1, ["Duna", "17:00"], { tv: NA_NETFLIX })).botoes[0].abrir, "#t-filme-841");
});

const quemVia = async () => JSON.parse((await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = 'quem-via'").first()).valor);

/** Meia hora do primeiro episódio e, horas depois, a TV de novo no streaming: o palpite é que ela voltou a ele, com tempo de acabar. */
async function palpiteDeDark(...outras) {
  const NA_LISTA = { ...DARK, onde: { assinatura: [HBO] } };
  await porNaLista(NA_LISTA);
  await foiVer(NA_LISTA, { partes: episodios([1, 1], [1, 2]) });
  await acompanhar(0, 30, [NA_HBO, ...outras], { sessao: 0 });
  await acompanhar(31, 75, [{ ...NA_HBO, ligada: false }, ...outras]);
  assert.match((await acompanhar(300, 340, [NA_HBO, ...outras])).cartoes[0].texto, /^É você que voltou a ver Dark\? .*Já guardei T1 E1/);
}

test("a tela desmente o palpite: o que passa é outro título, e ninguém pergunta pelo que era só imaginado", async () => {
  await porNaLista(MATRIX);
  await palpiteDeDark();
  assert.equal((await foto(341, ["Matrix", "10:00", "-2:06:00"])).titulo, "Achei: Matrix");
  const { passou, naTv: agora } = await dono("GET", "ajudante");
  assert.deepEqual([passou, agora.titulo, agora.duvida], [[], "Matrix", null]);
  assert.deepEqual([(await daLista(DARK)).vistos, (await quemVia()).parou["serie-70523"].visto], [undefined, 31 * UM_MINUTO], "ela continua parada onde estava");
});

test("a tela acerta o episódio do palpite, e a conta recomeça dele", async () => {
  await palpiteDeDark();
  // O palpite já ia no segundo.
  assert.equal((await foto(341, ["Dark", "T1 E1", "35:00", "-15:00"])).titulo, "Achei: Dark T1 E1");
  assert.deepEqual([(await dono("GET", "ajudante")).passou, (await naTv(342)).slice(0, 2)], [[], ["Dark T1 E1", 72]]);
  assert.equal((await daLista(DARK)).vistos, undefined);
});

test("sem o ponto na tela, o episódio que ela diz começa do zero, e não de onde o palpite ia", async () => {
  await palpiteDeDark();
  assert.equal((await foto(341, ["Você está assistindo", "Dark", "T2 E1"])).texto, "Foi o que li na tela da TV. Não vi quanto já passou, e conto a partir de agora.");
  assert.deepEqual((await naTv(342)).slice(0, 2), ["Dark T2 E1", 2]);
});

test("o palpite de outra TV não é desmentido pela tela desta: continua esperando a resposta", async () => {
  await porNaLista(MATRIX);
  const OUTRA = { ...NA_HBO, tv: "TV da cozinha" };
  await palpiteDeDark({ ...OUTRA, ligada: false });
  await foto(341, ["Matrix", "10:00", "-2:06:00"], { tv: OUTRA });
  assert.deepEqual((await dono("GET", "ajudante")).passou.map(({ pergunta, episodios: quais }) => [pergunta, quais]), [["Era você vendo Dark?", [{ temporada: 1, episodio: 1 }]]]);
});

test("o tempo que a TV já estava no streaming, sem ninguém dizer o que era, é do que a tela mostra, se couber nele", async () => {
  await porNaLista(DUNA);
  await acompanhar(0, 40, [NA_HBO]);
  await foto(41, ["Você está assistindo", "Duna"]);
  await acompanhar(42, 70, [NA_HBO]);
  assert.deepEqual((await dono("GET", "ajudante")).ficou, []);
  // Ela parou, e volta horas depois ao mesmo: segue de onde estava.
  await acompanhar(71, 75, [{ ...NA_HBO, ligada: false }]);
  assert.equal((await foto(300, ["Você está assistindo", "Duna"])).texto, "Foi o que li na tela da TV. Vou contando, e marco sozinho quando acabar.");
  assert.deepEqual((await naTv(301)).slice(0, 2), ["Duna", 20]);
});

test("a tela diz que ela ainda está num episódio de antes: o que ele marcou dali em diante volta a não visto", async () => {
  const NA_LISTA = { ...DARK, onde: { assinatura: [HBO] } };
  await porNaLista(NA_LISTA);
  await foiVer(NA_LISTA, { partes: episodios([1, 1], [1, 2]) });
  assert.deepEqual((await acompanhar(0, 60, [NA_HBO], { sessao: 0 })).avisos, [[50, "Dark T1 E1 visto"]]);
  // Ela tinha parado um tempo no meio.
  assert.equal((await foto(61, ["Dark", "T1 E1", "42:00", "-8:00"])).titulo, "Achei: Dark T1 E1");
  assert.equal((await daLista(NA_LISTA)).vistos, undefined);
  assert.deepEqual((await acompanhar(62, 75, [NA_HBO])).avisos, [[69, "Dark T1 E1 visto"]]);
  assert.deepEqual((await daLista(NA_LISTA)).vistos, { 1: "1" });
});

test("a tela confirma o que já se acompanhava, e o ponto dela acerta a conta", async () => {
  await porNaLista(DUNA, MATRIX, { ...DARK, onde: { assinatura: [HBO] } });
  await foiVer(DUNA);
  await acompanhar(0, 30, [NA_HBO], { sessao: 0 });
  assert.equal((await foto(31, ["Duna", "10:00", "-2:25:00"])).titulo, "Achei: Duna");
  assert.deepEqual((await naTv(32)).slice(0, 2), ["Duna", 7]);
  // Sem o episódio na tela, ele segue no que ela tinha dito, e não no seguinte dela.
  await foiVer(DARK, { em: 40, servicos: [HBO], partes: episodios([2, 1]) });
  await acompanhar(40, 50, [NA_HBO], { sessao: 40 });
  assert.equal((await foto(51, ["Dark", "20:00", "-30:00"])).titulo, "Achei: Dark T2 E1");
  // O toque no Vou ver na TV de antes não espera mais nada.
  const doToque = async () => (await dono("GET", `ajudante?em=${as(40)}`)).situacao;
  await foto(52, ["Matrix", "20:00", "-1:56:00"]);
  assert.equal(await doToque(), "acabou");
});

test("a foto de outra TV leva a conta para ela, e o tempo de antes neste streaming continua esperando a resposta", async () => {
  await porNaLista(DUNA, MATRIX);
  const OUTRA = { ...NA_HBO, tv: "TV da cozinha" };
  await foiVer(DUNA);
  await acompanhar(0, 90, [NA_HBO, OUTRA], { sessao: 0 });
  assert.equal((await foto(91, ["Matrix", "21:00", "-1:55:00"], { tv: OUTRA })).titulo, "Achei: Matrix");
  const { cartoes } = await olhar(92, [NA_HBO, OUTRA]);
  assert.deepEqual(cartoes.map(({ vendo }) => vendo), ["", "Matrix"]);
  assert.equal((await quemVia()).parou["filme-438631"].visto, 90 * UM_MINUTO, "Duna fica parado onde estava");
  await olhar(130, [{ ...NA_HBO, ligada: false }, OUTRA]);
  assert.deepEqual((await dono("GET", "ajudante")).ficou.map(({ texto }) => texto), ["A TV ficou na HBO Max das 20h às 21h10."]);
});

test("tenta algumas vezes, dizendo o que falta, e no fim deixa a pessoa dizer o que é", async () => {
  await porNaLista(DUNA);
  const depois = " Se preferir, diga você o que é: eu conto do mesmo jeito.";
  const fim = (texto) => ({ titulo: "Não achei o nome na tela", texto, botoes: ["Tentar de novo", "Dizer o que estou vendo"], deNovo: null });
  const dito = async (...pedido) => {
    const resposta = await foto(0, ...pedido);
    return { ...resposta, botoes: rotulos(resposta) };
  };
  assert.deepEqual(await dito(["Farol", "10:00"]), { titulo: "", texto: 'Li "Farol" na tela, mas não o nome de nada da sua lista.', botoes: [], deNovo: 3 });
  assert.deepEqual(await dito(["Farol", "10:00"], { vez: 8 }), fim(`Li "Farol" na tela, mas não o nome de nada da sua lista.${depois}`));
  assert.deepEqual(await dito(["SEM TEXTO"]), { titulo: "", texto: "Ainda não vi nada escrito na tela.", botoes: [], deNovo: 3 });
  assert.deepEqual(await dito([""], { vez: 8 }), fim(`Não vi nada escrito na tela da TV.${depois}`));

  // O vídeo protegido pode sair preto, com os controles por cima ou sem eles.
  pedidos = [];
  assert.match((await dito([], { foto: undefined, preta: true })).texto, /^A foto da tela veio toda preta\. Pause/);
  assert.deepEqual(await dito([], { foto: undefined, preta: true, vez: 8 }), fim(`As fotos da tela vieram todas pretas: há vídeos que a TV não deixa fotografar.${depois}`));
  assert.deepEqual(await dito([], { foto: undefined, erro: "404 no such service or method" }), fim(`Esta TV não me deu a foto da tela dela.${depois}`));
  assert.deepEqual(pedidos, [], "sem foto, não há o que ler");
  assert.deepEqual(await dito(() => { throw new Error("sem cota"); }), fim(`Não consegui ler a foto agora.${depois}`));
  assert.deepEqual((await leituras()).find(([, { partes }]) => partes === "foto negada"), ["com.wbd.stream", { partes: "foto negada", tela: "404 no such service or method" }], "o porquê fica guardado, para aprender com ele");
});

test("a TV que saiu do streaming não tem o que ler, e o pedido torto ou de quem não é o ajudante não passa", async () => {
  await porNaLista(DUNA);
  for (const [tv, texto] of [
    [{ ...LG, ligada: false }, "TV desligada."],
    [{ ...LG, ligada: undefined, erro: "outro-wifi" }, "Está em outro Wi-Fi."],
    [NO_MENU, "TV ativa agora, fora dos streamings."],
  ]) {
    const resposta = await foto(0, ["Duna", "10:00"], { tv });
    assert.deepEqual([resposta.titulo, resposta.texto, rotulos(resposta), resposta.deNovo], ["Não achei o nome na tela", texto, ["Tentar de novo"], null]);
  }
  assert.deepEqual(pedidos, []);
  const olhada = { em: as(0), ...NA_HBO };
  for (const torto of [{}, { vez: 1 }, { vez: "1", olhada, foto: FOTO }, { vez: 1, olhada: { ...olhada, em: "agora" }, foto: FOTO }, { vez: 1, olhada }, { vez: 1, olhada, foto: "isto não é" }, { vez: 1, olhada, foto: "A".repeat(2_000_001) }]) {
    assert.equal((await ajudante("foto", torto)).status, 400, JSON.stringify(torto).slice(0, 80));
  }
  assert.equal((await pedir("POST", "ajudante/foto", { vez: 1, olhada, foto: FOTO })).status, 401);
});

test("na TV que ela já pôs em outra coisa, o Sou eu e o Outra coisa de antes não mudam o que a tela disse", async () => {
  await porNaLista(DUNA, MATRIX);
  await foiVer(DUNA);
  await acompanhar(0, 30, [NA_HBO], { sessao: 0 });
  await acompanhar(31, 75, [{ ...NA_HBO, ligada: false }]);
  const { fixo } = await acompanhar(200, 230, [NA_HBO]);
  await foto(231, ["Matrix", "10:00", "-2:06:00"]);
  for (const rotulo of ["Outra coisa", "Não sou eu"]) await tocar(232, acaoDe(fixo, rotulo));
  assert.deepEqual((await naTv(232)).slice(0, 2), ["Matrix", 8]);
});
