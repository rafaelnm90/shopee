/** O Vamos assistir na LG, pelo lado do servidor: os pedidos que abrem o streaming, o que a foto da tela diz e o que se aprende com ela. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { DARK, DUNA, HBO, NO_INICIO, SALA, ajudante, ambiente, as, daLista, dono, episodios, foiVer, porNaLista, relogio } from "./sala_da_tv.mjs";

const LINK = "https://play.hbomax.com/video/watch/duna/1?a=b";
const PAGINA = "https://play.hbomax.com/show/dark";
const NA_REDE = { abrir: { s: "hbomax", link: LINK } };
const LG = { tv: "TV da varanda", tipo: "lg", ligada: true };
const NA_HBO = { ...LG, app: "com.wbd.stream", nome: "HBO Max" };
const NA_ANTENA = { ...LG, app: "com.webos.app.livetv", nome: "Live TV" };
const APLICATIVOS = { "com.webos.app.livetv": "Live TV", "com.wbd.stream": "HBO Max", globoplaywebos: "Globoplay" };
const FOTO = Buffer.from("a foto da tela, em JPG").toString("base64");
const PERFIS = ["Quem está assistindo?", "Ana", "Beto", "Gerenciar perfis"];
/** O catálogo costuma abrir com um título em destaque, que pode ser o dela. */
const CATALOGO = ["Início", "Séries", "Filmes", "Minha lista", "Duna", "Assistir"];
const NEGADA = "404 no such service or method";

let sessao;
beforeEach(() => (sessao = 0));

/** O ajudante olha a LG, com as outras TVs da casa, se houver. */
async function olhar(minuto, tvs, { versao = 11, aplicativos = APLICATIVOS } = {}) {
  relogio(minuto);
  const olhadas = [tvs].flat().map((uma) => ({ em: as(minuto), ...uma }));
  const ligadas = olhadas.map(({ tv, tipo }) => ({ tv, tipo, apelido: "", ...(tipo === "lg" && { aplicativos }) }));
  const { status, dados } = await ajudante("olhou", { versao, sessao: as(sessao), tvs: ligadas, olhadas });
  assert.equal(status, 200);
  return dados;
}

/** Tira a foto que o servidor pediu: uma lista com os dizeres da tela, "preta" ou o erro da TV. Devolve se é para olhar já. */
async function foto(minuto, tela, tv = NA_HBO) {
  relogio(minuto);
  ambiente.IA = { run: async () => ({ choices: [{ message: { content: tela.join("\n") || "SEM TEXTO" } }] }) };
  const mostrou = Array.isArray(tela) ? { foto: FOTO } : tela === "preta" ? { preta: true } : { erro: tela };
  const { status, dados } = await ajudante("foto", { vez: 1, sozinha: true, olhada: { em: as(minuto), ...tv }, ...mostrou });
  assert.deepEqual([status, dados.avisos], [200, []]);
  return dados.olhar;
}
/** Fotografa e olha de novo, como ele faz: o que o celular diz, e daqui a quantos segundos vai outra foto. */
async function fotoEOlhar(minuto, tela) {
  await foto(minuto, tela);
  const { fixo, fotografar } = await olhar(minuto + 0.02, NA_HBO);
  return [fixo.texto, fotografar?.daqui ?? null];
}
const uris = ({ abrirNaTv }) => abrirNaTv.pedidos.map(({ uri }) => uri.split("/").at(-1));
const aberta = ({ abrirNaTv }) => abrirNaTv.pedidos.find(({ uri }) => uri.endsWith("/launch")).payload;
const abriu = (link, volta, resposta = { type: "response", payload: { returnValue: true } }) =>
  ajudante("abriu", { link, volta, disse: `system.launcher/close: {}\nsystem.launcher/launch: ${JSON.stringify(resposta)}\ncom.webos.applicationManager/listApps: [{"id":"com.wbd.stream"}]\n` });
const gaveta = async (nome) => JSON.parse((await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = ?1").bind(nome).first())?.valor ?? "null");

test("abre o streaming com o endereço, espera o vídeo aparecer na foto e só então começa a contar", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA, NA_REDE);
  const veio = await olhar(0, NA_ANTENA);
  assert.equal(veio.fixo.texto, "TV da varanda está abrindo o filme na HBO Max.");
  const campos = { handledBy: "app", contentTarget: "1", contentId: "1", deeplink: "1", url: "1" };
  assert.deepEqual(veio.abrirNaTv, {
    tv: 0, link: LINK, aplicativos: ["com.wbd.stream", "com.hbo.hbonow"], volta: { tipo: "lg", app: "com.wbd.stream", jeito: "video codigo" },
    pedidos: [
      { uri: "system.launcher/close", payload: { id: "com.wbd.stream" }, espera: 2 },
      { uri: "system.launcher/launch", payload: { id: "com.wbd.stream", contentId: "1", params: campos } },
      { uri: "com.webos.applicationManager/listApps", so: "com.wbd.stream" },
      { uri: "com.webos.service.update/getCurrentSWInformation" },
    ],
  });
  assert.deepEqual(veio.fotografar, { tv: 0, daqui: 8 });
  await abriu(LINK, veio.abrirNaTv.volta);

  for (const [minuto, logotipo] of [[0.15, ["HBO Max"]], [0.25, ["HBO", "max"]]]) assert.deepEqual(await fotoEOlhar(minuto, logotipo), ["TV da varanda está abrindo o filme na HBO Max.", 5]);
  assert.equal((await dono("GET", "ajudante")).naTv.comecou, false, "o aplicativo abriu, e o vídeo ainda não");
  assert.deepEqual(await fotoEOlhar(0.3, PERFIS), ["TV da varanda está na HBO Max. Escolha o seu perfil nela, e eu abro o filme em seguida.", 2]);
  assert.deepEqual(await fotoEOlhar(0.5, "preta"), ["TV da varanda está abrindo o filme na HBO Max.", 5], "pode ser só a passagem de uma tela à outra");
  assert.deepEqual(await fotoEOlhar(0.6, "preta"), ["Começou agora. Marco sozinho quando acabar.", 9], "daí em diante, é a foto que diz se ele parou");
  assert.equal((await olhar(10.6, NA_HBO)).fixo.texto, "10 min de 2h35. Marco sozinho quando acabar.");
  assert.deepEqual(await gaveta("lg"), { "com.wbd.stream": { modelo: "", perfil: true, video: { certo: "codigo", errados: [] } } });

  // Da vez seguinte, há muito que ninguém vê a tela dela: antes de fechar o aplicativo, uma foto diz se ele está mesmo num vídeo.
  sessao = 20;
  await foiVer(DUNA, { em: 20, ...NA_REDE });
  const antes = await olhar(20, NA_HBO);
  assert.deepEqual([antes.abrirNaTv, antes.fotografar, antes.fixo.texto], [null, { tv: 0, daqui: 0 }, "Procurando o filme na HBO Max…"]);
  assert.equal(await foto(20.05, "preta"), true, "ela está à espera disto para abrir");
  assert.deepEqual(uris(await olhar(20.06, NA_HBO)), ["close", "launch"], "o que já se sabe do aplicativo não se pergunta de novo");
});

test("o jeito que a TV não entende: vai o seguinte, sem fechar o que a pessoa já abriu, e no fim só o streaming", async () => {
  await foiVer(DUNA, NA_REDE);
  const primeira = await olhar(0, NA_ANTENA);
  await foto(0.1, CATALOGO, { ...LG, app: "netflix", nome: "Netflix" });
  assert.equal((await olhar(0.12, NA_HBO)).abrirNaTv, null, "a tela de outro streaming não diz nada deste");
  assert.equal(await foto(0.2, CATALOGO), true);
  // O aplicativo estava abrindo quando recebeu o endereço, e pode tê-lo perdido: agora que está aberto, vai o mesmo.
  const segunda = await olhar(0.21, NA_HBO);
  assert.deepEqual([uris(primeira).slice(0, 2), uris(segunda).slice(0, 1)], [["close", "launch"], ["launch"]]);
  assert.deepEqual([segunda.abrirNaTv.volta.jeito, aberta(segunda).contentId, segunda.fotografar], ["video codigo", "1", { tv: 0, daqui: 10 }]);
  assert.equal(segunda.fixo.texto, "TV da varanda está na página inicial da HBO Max. Estou pedindo o filme de novo: espere uns segundos, sem mexer nela.");
  // Uma foto que já vinha a caminho chega antes de a TV ter como ir a algum lugar: não diz nada deste jeito.
  assert.equal(await foto(0.3, CATALOGO), true);
  const cedo = await olhar(0.32, NA_HBO);
  assert.deepEqual([cedo.abrirNaTv, cedo.fotografar, cedo.fixo.texto], [null, { tv: 0, daqui: 4 }, segunda.fixo.texto]);
  const mandou = [];
  for (let minuto = 0.4; minuto < 2; minuto += 0.25) {
    // Nada mudou na tela, e mesmo assim ele olha já: a pessoa está na frente da TV.
    assert.equal(await foto(minuto, CATALOGO), true);
    const { abrirNaTv, fixo } = await olhar(minuto + 0.05, NA_HBO);
    if (!abrirNaTv) break;
    mandou.push([abrirNaTv.volta.jeito, aberta({ abrirNaTv }).params.contentTarget, fixo.texto.match(/\((.*)\)/)[1]]);
  }
  assert.deepEqual(mandou, [
    ["video inteiro", LINK, "2 de 5"],
    ["video antigo", "https://play.max.com/video/watch/duna/1?a=b", "3 de 5"],
    ["video caminho", "video/watch/duna/1?a=b", "4 de 5"],
    ["video barra", "/video/watch/duna/1?a=b", "5 de 5"],
  ]);
  assert.deepEqual(await fotoEOlhar(1.7, CATALOGO), ["TV da varanda já está na HBO Max, mas não consegui abrir o filme nela. Ponha com o controle: eu conto e marco sozinho.", 5]);
  assert.deepEqual(await gaveta("lg"), { "com.wbd.stream": { video: { errados: ["codigo", "inteiro", "antigo", "caminho", "barra"] } } });

  // Ela o põe com o controle, e a conta começa com o vídeo.
  await fotoEOlhar(1.9, ["DUNA", "2021", "2 h 35 min", "Assistir", "Trailer"]);
  await fotoEOlhar(2.1, ["— Os sonhos são mensagens."]);
  assert.equal((await fotoEOlhar(2.3, []))[0], "Começou agora. Marco sozinho quando acabar.");

  // Da vez seguinte, ele não teima: abre o streaming, sem fechar nada.
  sessao = 20;
  await foiVer(DUNA, { em: 20, ...NA_REDE });
  const depois = await olhar(20, NA_ANTENA);
  assert.deepEqual([uris(depois).slice(0, 1), aberta(depois)], [["launch"], { id: "com.wbd.stream" }]);
  assert.equal(depois.fixo.texto, "TV da varanda está entrando na HBO Max. Ponha o filme: eu conto e marco sozinho.");
  assert.equal(depois.cartoes[0].texto, "Para ver Duna, entre na HBO Max com o controle: eu conto e marco sozinho.");
});

test("a TV que chega à página: a pessoa fica sabendo que falta o play, e o jeito vale para as páginas", async () => {
  await foiVer(DARK, { servicos: [HBO], partes: episodios([1, 2]), abrir: { s: "hbomax", link: PAGINA, pagina: true } });
  assert.equal((await olhar(0, NA_ANTENA)).fixo.texto, "TV da varanda está abrindo a página da série na HBO Max. Dê o play no T1 E2: eu conto e marco sozinho.");
  await foto(0.2, ["Dark", "3 temporadas", "Assistir T1 E1", "Episódios", "Mais como este"]);
  const { fixo, cartoes } = await olhar(0.21, NA_HBO);
  assert.equal(fixo.texto, "TV da varanda está na página da série na HBO Max. Dê o play no T1 E2: eu conto e marco sozinho.");
  assert.equal(cartoes[0].texto, "Dê o play no T1 E2: eu conto e marco sozinho.");
  assert.deepEqual(await gaveta("lg"), { "com.wbd.stream": { pagina: { certo: "inteiro", errados: [] } } });
  // Ela fica escolhendo por mais tempo do que o celular esperaria pela TV que não diz nada.
  await foto(3, ["Dark", "Assistir T1 E1", "Episódios", "Mais como este"]);
  assert.match((await olhar(4, NA_HBO)).fixo.texto, /^TV da varanda está na página da série/);
  assert.equal((await dono("GET", "ajudante")).naTv.comecou, false);
});

test("o nome, o episódio e o tempo escritos na tela acertam a conta logo no começo", async () => {
  const NA_LISTA = { ...DARK, onde: { assinatura: [HBO] } };
  await porNaLista(NA_LISTA);
  await foiVer(NA_LISTA, { partes: episodios([1, 1], [1, 2]), ...NA_REDE });
  await olhar(0, NA_ANTENA);
  await foto(0.3, ["Dark", "T1 E2 Mentiras", "10:20", "-39:40", "Mais como este"]);
  const { fixo, fotografar } = await olhar(0.6, NA_HBO);
  assert.deepEqual([fixo.texto, fotografar], ["11 min de 50 min. Marco sozinho quando acabar.", { tv: 0, daqui: 0 }], "o vídeo andou desde a foto, e a seguinte diz se era uma pausa");
  // O que estava escrito logo deixa de valer, e a pessoa pode dizer que é outro.
  const depois = (await olhar(1, NA_HBO)).fixo;
  assert.deepEqual([depois.titulo, depois.texto], ["Dark T1 E2 na TV", "11 min de 50 min. Marco sozinho quando acabar. Se for outro episódio, toque aqui."]);
});

test("a entrada do streaming tem o cartaz de um título, com o botão de assistir, e não é o vídeo nem a página dele", async () => {
  await foiVer(DUNA, NA_REDE);
  await olhar(0, NA_ANTENA);
  const deOutro = ["HBO", "max", "RESIDENT EVIL", "TOP 10 18 2026 Ação", "Um entregador médico luta para sobreviver.", "Ir para o filme", "Assistir agora", "Novo"];
  const doMesmo = ["HBO ORIGINAL", "DUNA", "Em 10 de janeiro", "Vá para o filme", "Assistir", "Novo"];
  for (const [minuto, cartaz] of [[0.2, deOutro], [0.4, doMesmo], [0.6, deOutro], [0.8, doMesmo]]) assert.doesNotMatch((await fotoEOlhar(minuto, cartaz))[0], /Começou|Dê o play/);
  assert.equal((await dono("GET", "ajudante")).naTv.comecou, false);
  // Os botões do vídeo e a legenda são dele.
  await fotoEOlhar(1, ["Assistir aos créditos", "Próximo episódio em 5"]);
  assert.equal((await fotoEOlhar(1.1, ["Começar de novo, em outro lugar."]))[0], "Começou agora. Marco sozinho quando acabar.");
});

test("a TV que não se deixa fotografar conta assim mesmo, e a que insiste no não fica uns dias sem ser incomodada", async () => {
  await foiVer(DUNA, NA_REDE);
  await olhar(0, NA_ANTENA);
  // A que acabou de ligar também diz que não.
  assert.deepEqual(await fotoEOlhar(0.2, NEGADA), ["TV da varanda está abrindo o filme na HBO Max.", 5]);
  assert.deepEqual(await fotoEOlhar(1, NEGADA), ["Começou agora. Marco sozinho quando acabar.", 29]);
  assert.deepEqual(await fotoEOlhar(3.3, NEGADA), ["2 min de 2h35. Marco sozinho quando acabar.", null]);
  sessao = 60 * 24;
  await foiVer(DUNA, { em: sessao, ...NA_REDE });
  const noutroDia = await olhar(sessao, NA_ANTENA);
  assert.deepEqual([uris(noutroDia).slice(0, 2), noutroDia.fotografar], [["close", "launch"], undefined]);
  sessao = 60 * 24 * 8;
  await foiVer(DUNA, { em: sessao, ...NA_REDE });
  assert.deepEqual((await olhar(sessao, NA_ANTENA)).fotografar, { tv: 0, daqui: 8 });
});

test("sem notícia da foto, por falha do Wi-Fi ou da IA, a conta espera um pouco e começa", async () => {
  await foiVer(DUNA, NA_REDE);
  await olhar(0, NA_ANTENA);
  await foto(0.2, "SocketTimeoutException: demorou");
  assert.equal((await olhar(0.3, NA_HBO)).fixo.texto, "TV da varanda está abrindo o filme na HBO Max.");
  assert.equal((await olhar(0.9, NA_HBO)).fixo.texto, "TV da varanda está abrindo o filme na HBO Max.");
  assert.equal((await olhar(1.1, NA_HBO)).fixo.texto, "Começou agora. Marco sozinho quando acabar.");

  // As fotos pararam de chegar com a TV na escolha do perfil.
  sessao = 10;
  await foiVer(DUNA, { em: 10, ...NA_REDE });
  await olhar(10, NA_ANTENA);
  assert.equal((await fotoEOlhar(10.2, PERFIS))[0], "TV da varanda está na HBO Max. Escolha o seu perfil nela, e eu abro o filme em seguida.");
  assert.equal((await olhar(13, NA_HBO)).fixo.texto, "Começou agora. Marco sozinho quando acabar.");
});

test("sem o endereço, abre ao menos o streaming; sem o aplicativo dele na TV, quem o abre é a pessoa", async () => {
  await foiVer(DUNA, { abrir: { s: "hbomax" } });
  assert.equal((await olhar(0, NA_ANTENA)).fixo.texto, "Procurando o filme na HBO Max…");
  await dono("PUT", "vendo/endereco", { em: as(0), abrir: null });
  const veio = await olhar(0.2, NA_ANTENA);
  assert.deepEqual([aberta(veio), veio.fixo.texto], [{ id: "com.wbd.stream" }, "TV da varanda está entrando na HBO Max. Ponha o filme: eu conto e marco sozinho."]);
  await abriu("", veio.abrirNaTv.volta, { type: "error", error: "404 no such app" });
  assert.equal((await olhar(0.3, NA_ANTENA)).fixo.texto, "TV da varanda não abriu sozinha. Entre na HBO Max com o controle e ponha o filme: eu conto e marco sozinho.");

  sessao = 10;
  await foiVer(DUNA, { em: 10, ...NA_REDE });
  const semEle = await olhar(10, NA_ANTENA, { aplicativos: { globoplaywebos: "Globoplay" } });
  assert.deepEqual([semEle.abrirNaTv, semEle.fixo.texto], [null, "TV da varanda está ligada. Entre na HBO Max com o controle e ponha o filme: eu conto e marco sozinho."]);
  // O ajudante de antes não sabe abrir nela, nem a fotografa.
  const antigo = await olhar(10.2, NA_ANTENA, { versao: 10 });
  assert.deepEqual([antigo.abrirNaTv, antigo.fotografar], [null, undefined]);
});

test("a LG só abre o que ela escolheu: com outra TV que recebe o endereço, é essa; e a mistura não passa nela", async () => {
  await porNaLista(DARK);
  await foiVer(DUNA, NA_REDE);
  assert.equal((await olhar(0, [NA_ANTENA, { ...SALA, ...NO_INICIO }])).abrirNaTv.tv, 1);
  const item = { id: DARK.id, temporada: 1, episodio: 1, ms: 50 * 60_000, nome: "Dark T1 E1", servico: HBO, link: PAGINA, video: null };
  sessao = 10;
  relogio(10);
  await dono("PUT", "mistura", { em: as(10), topico: "", fila: [item] });
  // A foto que ele já ia tirar para o de antes chega depois de ela começar.
  await foto(10.05, PERFIS);
  const veio = await olhar(10.1, NA_HBO);
  assert.deepEqual([veio.abrirNaTv, veio.fotografar], [null, undefined]);
  for (const texto of [veio.fixo.texto, veio.cartoes[0].texto]) assert.match(texto, /^Só o Fire TV e a Google TV deixam/);
});

test("o ajudante diz ao app se há onde abrir o que ela escolheu, e se a TV passa os episódios sozinha", async () => {
  await olhar(0, NA_ANTENA);
  const sabe = async () => (({ abre, abreUm }) => [abre, abreUm])((await dono("GET", "ajudante")).ligados[0]);
  assert.deepEqual(await sabe(), [false, true]);
  await olhar(1, NA_ANTENA, { versao: 10 });
  assert.deepEqual(await sabe(), [false, false]);
  await olhar(2, { ...SALA, ...NO_INICIO });
  assert.deepEqual(await sabe(), [true, true]);
});

test("a foto de quando a TV já saiu do streaming não diz nada, e o pedido torto não passa", async () => {
  await foiVer(DUNA, NA_REDE);
  await olhar(0, NA_ANTENA);
  assert.equal(await foto(0.2, ["Duna"], NA_ANTENA), false);
  assert.equal(await gaveta("na-tela"), null);
  for (const torto of [{ sozinha: true }, { sozinha: true, olhada: { em: as(0), ...NA_HBO } }, { sozinha: true, olhada: { em: as(0), ...NA_HBO }, foto: "isto não é" }]) {
    assert.equal((await ajudante("foto", torto)).status, 400, JSON.stringify(torto));
  }
  assert.equal(await daLista(DUNA), undefined);
});
