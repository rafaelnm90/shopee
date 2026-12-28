/**
 * O Vamos assistir numa LG que se comporta como a de casa: o aplicativo pede o perfil sempre que começa do zero, cai na página inicial com
 * o endereço que não entende e, fechado, esquece tudo. O celular de mentira faz a volta inteira do ajudante, o que ele pede à TV e as fotos
 * que tira dela, até o vídeo começar ou o servidor desistir.
 */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { DARK, DUNA, HBO, ajudante, ambiente, as, dono, episodios, foiVer, porNaLista, relogio } from "./sala_da_tv.mjs";

const HBO_MAX = "com.wbd.stream";
const [O_VIDEO, A_VERSAO, A_SERIE] = ["1", "2", "3"].map((n) => `${n.repeat(8)}-${n.repeat(4)}-4${n.repeat(3)}-8${n.repeat(3)}-${n.repeat(12)}`);
const VIDEO = `https://play.hbomax.com/video/watch/${O_VIDEO}/${A_VERSAO}`;
const PAGINA = `https://play.hbomax.com/show/${A_SERIE}`;
const APLICATIVOS = { "com.webos.app.livetv": "Live TV", [HBO_MAX]: "HBO Max" };
const NOME = "TV da varanda";
const UM_SEGUNDO = 1 / 60;
const O_MODELO = JSON.stringify({ handledBy: "app", contentTarget: "$CONTENTID" });

/** O que se lê na foto de cada tela. */
const TELAS = {
  logotipo: ["HBO", "max"],
  perfil: ["Quem está assistindo?", "Ana", "Beto"],
  inicial: ["HBO ORIGINAL", "Harry Potter", "Novo episódio em 3 de janeiro", "Vá para a série", "Assistir T 1 Ep. 2", "Os imperdíveis de hoje", "Novo", "Chegou Agora"],
  pagina: ["1997 4 temporadas Animação", "Assistir T 1 Ep. 3", "Episódios", "Semelhantes", "Detalhes"],
  erro: ["Algo deu errado", "Não foi possível abrir este título.", "OK"],
  video: [],
};

/**
 * A TV. O `entende` diz a que tela leva o que chega no `contentTarget`; o `guarda`, se o aplicativo lembra dele depois da escolha do
 * perfil; o `reabre`, se um pedido com ele já aberto o faz começar do zero; o `modelo`, os campos que ele diz que usa; e o `semFoto`,
 * se ela é "negada" ou se fica "perdida" no caminho. O `fez` são os pedidos de fechar e de abrir que chegaram a ela, e o `pediram`, os
 * endereços.
 */
function aLg({ entende = {}, guarda = false, reabre = false, modelo = O_MODELO, tela = "antena", semFoto = "" } = {}) {
  const lg = { tela, semFoto, perfis: 0, fez: [], pediram: [], abertos: 0 };
  const zerar = () => Object.assign(lg, { tela: "logotipo", pendente: null, abertos: lg.abertos + 1 });
  lg.pedir = ({ uri, payload = {}, so }) => {
    lg.fez.push(...(uri.match(/(?:close|launch)$/) || []));
    if (uri.endsWith("/close")) lg.tela = "antena";
    if (uri.endsWith("/listApps")) return [{ id: so, version: "7.8.0", ...(modelo !== null && { deeplinkingParams: modelo }) }];
    if (uri.endsWith("/launch")) {
      const alvo = payload.params?.contentTarget;
      lg.pediram.push(alvo);
      if (lg.tela === "antena" || reabre) {
        zerar();
        lg.pendente = entende[alvo];
      } else if (lg.tela !== "perfil") lg.tela = entende[alvo] || "inicial";
    }
    return { type: "response", payload: { returnValue: true } };
  };
  /** Passa um tempo, e a pessoa escolhe o perfil dela quando a TV pergunta. */
  lg.passar = (segundos) => {
    if (lg.tela === "logotipo" && segundos >= 5) lg.tela = "perfil";
    else if (lg.tela === "perfil" && segundos >= 2) Object.assign(lg, { tela: (guarda && lg.pendente) || "inicial", perfis: lg.perfis + 1 });
  };
  lg.olhada = () => (lg.tela === "antena" ? { app: "com.webos.app.livetv", nome: "Live TV" } : { app: HBO_MAX, nome: "HBO Max" });
  return lg;
}

let agora;
beforeEach(() => (agora = 0));

const naTv = (lg) => ({ tv: NOME, tipo: "lg", ligada: true, em: as(agora), ...lg.olhada() });
async function olhar(lg, sessao) {
  relogio(agora);
  const { status, dados } = await ajudante("olhou", { versao: 14, sessao: as(sessao), tvs: [{ tv: NOME, tipo: "lg", aplicativos: APLICATIVOS }], olhadas: [naTv(lg)] });
  assert.equal(status, 200);
  return dados;
}
async function fotografar(lg) {
  relogio(agora);
  if (lg.semFoto === "perdida") return false;
  const linhas = TELAS[lg.tela];
  ambiente.IA = { run: async () => ({ choices: [{ message: { content: linhas.join("\n") || "SEM TEXTO" } }] }) };
  const mostrou = lg.semFoto ? { erro: "timeout" } : { foto: Buffer.from("a foto").toString("base64") };
  const { status, dados } = await ajudante("foto", { vez: 1, sozinha: true, olhada: naTv(lg), ...mostrou });
  assert.equal(status, 200);
  return dados.olhar;
}

/**
 * A volta do ajudante desde o toque, por `segundos` ou até o celular dizer o `ate`. Devolve o que ele disse, sem repetir, e se o vídeo
 * começou.
 */
async function acompanhar(lg, segundos, ate = /^Começou/) {
  const [sessao, disse] = [agora, []];
  let resposta;
  for (const fim = agora + segundos * UM_SEGUNDO; agora < fim; ) {
    resposta = await olhar(lg, sessao);
    const frase = resposta.fixo?.texto.replaceAll("\u00a0", " ");
    if (frase && disse.at(-1) !== frase) disse.push(frase);
    const { abrirNaTv, fotografar: paraVer } = resposta;
    if (abrirNaTv) {
      const linhas = abrirNaTv.pedidos.map((pedido) => `${pedido.uri}: ${JSON.stringify(lg.pedir(pedido))}\n`);
      await ajudante("abriu", { link: abrirNaTv.link, volta: abrirNaTv.volta, disse: linhas.join("") });
    }
    const falta = paraVer ? paraVer.daqui : resposta.espera;
    if (!falta && !paraVer) break;
    lg.passar(falta);
    agora += (falta + 1) * UM_SEGUNDO;
    // A foto diz se vale olhar já. Sem ela, ele olha na hora de sempre.
    if (paraVer && lg.tela !== "antena" && !(await fotografar(lg))) {
      const resta = Math.max(0, (resposta.espera ?? 0) - falta);
      lg.passar(resta);
      agora += resta * UM_SEGUNDO;
    }
    if (ate.test(disse.at(-1))) break;
  }
  return { disse, comecou: (await dono("GET", "ajudante")).naTv?.comecou === true };
}

const DESENHO = { ...DARK, servicos: [HBO], partes: episodios([1, 3]) };
const vamosAssistir = (abrir = { s: "hbomax", link: VIDEO, aPagina: PAGINA }) => foiVer(DARK, { em: agora, servicos: DESENHO.servicos, partes: DESENHO.partes, abrir });
const cancelar = async () => {
  relogio(agora);
  await dono("PUT", "vendo", { t: null, id: DARK.id });
  agora += 10 * UM_SEGUNDO;
};
const oQueSabe = async () => JSON.parse((await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = 'lg'").first())?.valor ?? "{}")[HBO_MAX];

test("o endereço se perde na escolha do perfil: ele pede de novo com o aplicativo aberto, e a pessoa escolhe o perfil uma vez só", async () => {
  await porNaLista(DARK);
  await vamosAssistir();
  const lg = aLg({ entende: { [O_VIDEO]: "video" } });
  const { disse, comecou } = await acompanhar(lg, 60);
  assert.deepEqual([comecou, lg.perfis, lg.abertos, lg.pediram], [true, 1, 1, [O_VIDEO, O_VIDEO]]);
  assert.deepEqual(disse, [
    "TV da varanda está abrindo o T1 E3 na HBO Max.",
    "TV da varanda está na HBO Max. Escolha o seu perfil nela, e eu abro o T1 E3 em seguida.",
    "TV da varanda está na página inicial da HBO Max. Estou pedindo o T1 E3 de novo: espere uns segundos, sem mexer nela.",
    "Começou agora. Marco sozinho quando acabar. Se for outro episódio, toque aqui.",
  ]);
  const { video, obedece, perfil, modelo } = await oQueSabe();
  assert.deepEqual({ video, obedece, perfil, modelo }, { video: { certo: "codigo", errados: [] }, obedece: true, perfil: true, modelo: O_MODELO });

  // Da vez seguinte, com a TV de volta à antena, ele já sabe o jeito e não o fecha: o aplicativo, que ficou aberto, nem pergunta o perfil.
  agora += 60;
  const { olhada, pedir } = lg;
  Object.assign(lg, { fez: [], pediram: [], perfis: 0, olhada: () => ({ app: "com.webos.app.livetv", nome: "Live TV" }) });
  lg.pedir = (pedido) => {
    lg.olhada = olhada;
    return pedir(pedido);
  };
  await vamosAssistir();
  const depois = await acompanhar(lg, 60);
  assert.deepEqual([depois.comecou, lg.fez, lg.perfis, lg.pediram], [true, ["launch"], 0, [O_VIDEO]]);
  assert.match(depois.disse[0], /na HBO Max\. Se ela pedir, escolha o seu perfil\.$/);
});

test("o formato que a TV não entende: ele tenta os outros com o aplicativo aberto, e guarda o que serviu", async () => {
  await vamosAssistir();
  const antigo = VIDEO.replace("hbomax", "max");
  const lg = aLg({ entende: { [VIDEO]: "erro", [antigo]: "video" } });
  const { disse, comecou } = await acompanhar(lg, 120);
  assert.deepEqual([comecou, lg.perfis, lg.abertos], [true, 1, 1]);
  assert.deepEqual(lg.pediram, [O_VIDEO, O_VIDEO, VIDEO, PAGINA, antigo]);
  assert.ok(disse.includes("TV da varanda ainda está na página inicial da HBO Max. Estou tentando de outro jeito (2 de 10): espere uns segundos, sem mexer nela."), disse.join("\n"));
  assert.deepEqual((await oQueSabe()).video, { certo: "antigo", errados: [] });
});

test("cancelar e tocar de novo: ele segue de onde parou, sem fechar o aplicativo nem pedir o perfil outra vez", async () => {
  await vamosAssistir();
  const lg = aLg({ entende: { [PAGINA]: "pagina" } });
  // Ela desiste com a TV na página inicial, sem a foto que diria se o segundo jeito serviu.
  await acompanhar(lg, 60, /outro jeito \(2 de/);
  assert.deepEqual([lg.tela, lg.perfis, lg.pediram], ["inicial", 1, [O_VIDEO, O_VIDEO, VIDEO]]);
  assert.deepEqual((await oQueSabe()).video.errados, ["codigo"]);
  await cancelar();
  lg.pediram = [];
  await vamosAssistir();
  await acompanhar(lg, 60);
  assert.deepEqual([lg.tela, lg.perfis, lg.abertos, lg.pediram], ["pagina", 1, 1, [VIDEO, PAGINA]]);
});

test("a TV que só abre a página da série: ele leva a pessoa até ela e, da vez seguinte, vai direto", async () => {
  await vamosAssistir();
  const lg = aLg({ entende: { [PAGINA]: "pagina" } });
  const { disse, comecou } = await acompanhar(lg, 90);
  assert.deepEqual([comecou, lg.perfis, lg.tela, lg.pediram], [false, 1, "pagina", [O_VIDEO, O_VIDEO, VIDEO, PAGINA]]);
  assert.equal(disse.at(-1), "TV da varanda está na página da série na HBO Max. Dê o play no T1 E3: eu conto e marco sozinho.");
  assert.ok(disse.some((frase) => frase.includes("Estou tentando de outro jeito (3 de 10)")));

  await cancelar();
  Object.assign(lg, { pediram: [], tela: "inicial" });
  await vamosAssistir();
  await acompanhar(lg, 30);
  assert.deepEqual([lg.tela, lg.perfis, lg.pediram], ["pagina", 1, [PAGINA]]);
});

test("a TV que não entende nada: ele diz que não conseguiu, sem voltar ao perfil, e da vez seguinte só abre o streaming", async () => {
  await vamosAssistir();
  const lg = aLg();
  const { disse, comecou } = await acompanhar(lg, 300);
  assert.deepEqual([comecou, lg.perfis, lg.abertos, lg.pediram.length], [false, 1, 1, 11]);
  assert.equal(disse.at(-1), "TV da varanda já está na HBO Max, mas não consegui abrir o T1 E3 nela. Ponha com o controle: eu conto e marco sozinho.");
  assert.equal(new Set(lg.pediram).size, 10, "nenhum formato vai duas vezes, fora o que podia ter se perdido no perfil");

  await cancelar();
  lg.pediram = [];
  await vamosAssistir();
  const depois = await acompanhar(lg, 30);
  assert.deepEqual([lg.pediram, lg.perfis], [[undefined], 1]);
  assert.equal(depois.disse.at(-1), "TV da varanda já está na HBO Max. Ponha o T1 E3: eu conto e marco sozinho.");
});

test("a TV que começa do zero a cada pedido: ele não insiste, para a pessoa não ficar escolhendo o perfil sem parar", async () => {
  await vamosAssistir();
  const lg = aLg({ reabre: true });
  const { disse } = await acompanhar(lg, 200);
  assert.deepEqual([lg.perfis, lg.pediram], [2, [O_VIDEO, O_VIDEO]]);
  assert.match(disse.at(-1), /mas não consegui abrir o T1 E3 nela/);
  // Cada toque tenta mais um jeito, com uma escolha de perfil só.
  await cancelar();
  await vamosAssistir();
  await acompanhar(lg, 200);
  assert.deepEqual([lg.perfis, lg.pediram.at(-1)], [3, VIDEO]);
});

test("o jeito que já serviu e falhou uma vez continua sendo o primeiro", async () => {
  await vamosAssistir();
  const lg = aLg({ entende: { [O_VIDEO]: "video" }, guarda: true });
  assert.equal((await acompanhar(lg, 60)).comecou, true);
  assert.deepEqual([lg.pediram, (await oQueSabe()).obedece], [[O_VIDEO], undefined], "a TV que guarda o endereço nem precisa do segundo pedido");
  // Neste dia, a HBO Max está fora do ar.
  agora += 60;
  const forma = aLg({ tela: "inicial" });
  await vamosAssistir();
  await acompanhar(forma, 300);
  assert.deepEqual([forma.pediram.length, new Set(forma.pediram).size], [10, 10], "cada um vai uma vez só");
  const { video } = await oQueSabe();
  assert.equal(video.certo, "codigo");
  assert.ok(!video.errados.includes("codigo"));
  await cancelar();
  agora += 60;
  const boa = aLg({ entende: { [O_VIDEO]: "video" }, guarda: true });
  await vamosAssistir();
  assert.equal((await acompanhar(boa, 60)).comecou, true);
  assert.deepEqual(boa.pediram, [O_VIDEO]);
});

test("o endereço vai nos campos que a TV diz que o aplicativo usa, e o que não se entende fica com os nomes comuns", async () => {
  const campos = [];
  const comModelo = (modelo) => {
    const lg = aLg({ modelo });
    const pedir = lg.pedir;
    lg.pedir = (pedido) => {
      if (pedido.uri.endsWith("/launch")) campos.push(pedido.payload.params);
      return pedir(pedido);
    };
    return lg;
  };
  await vamosAssistir();
  await acompanhar(comModelo('{"origem":"lg","contentTarget":"id=$CONTENTID&de=$CONTENTID"}'), 40);
  const comuns = { handledBy: "app", contentTarget: O_VIDEO, contentId: O_VIDEO, deeplink: O_VIDEO, url: O_VIDEO };
  assert.deepEqual(campos.slice(0, 2), [comuns, { origem: "lg", contentTarget: `id=${O_VIDEO}&de=${O_VIDEO}` }]);
  for (const torto of [null, "isto não é", "7", '{"contentTarget":"sem lugar"}', `{"contentTarget":"$CONTENTID${"a".repeat(600)}"}`]) {
    await ambiente.BANCO.prepare("DELETE FROM segredos WHERE nome = 'lg'").run();
    await cancelar();
    agora += 60;
    campos.length = 0;
    await vamosAssistir();
    await acompanhar(comModelo(torto), 40);
    assert.deepEqual([campos[1], (await oQueSabe()).modelo], [comuns, ""], String(torto));
  }
});

test("o aplicativo já aberto só é fechado antes se estiver num vídeo: uma foto diz, para ninguém escolher o perfil à toa", async () => {
  const [PROCURANDO, ABRINDO] = ["Procurando o T1 E3 na HBO Max…", "TV da varanda está abrindo o T1 E3 na HBO Max."];
  // Uma foto de `ha` tantos minutos o mostrava na página inicial, e já não diz como ele está agora.
  for (const [ha, como, fez, perfis, primeiro] of [
    [10, { tela: "inicial" }, ["launch"], 0, PROCURANDO],
    // O vídeo de antes passaria pelo novo.
    [10, { tela: "video" }, ["close", "launch", "launch"], 1, PROCURANDO],
    [10, { tela: "inicial", semFoto: "negada" }, ["close", "launch"], 1, PROCURANDO],
    [10, { tela: "inicial", semFoto: "perdida" }, ["close", "launch"], 1, PROCURANDO],
    [60, { tela: "antena" }, ["close", "launch", "launch"], 1, ABRINDO],
  ]) {
    await ambiente.BANCO.prepare("DELETE FROM segredos WHERE nome IN ('lg', 'na-tela')").run();
    await fotografar(aLg({ tela: "inicial" }));
    agora += ha;
    await vamosAssistir();
    const lg = aLg({ entende: { [O_VIDEO]: "video" }, ...como });
    const { disse } = await acompanhar(lg, 60);
    assert.deepEqual([lg.fez, lg.perfis, disse[0]], [fez, perfis, primeiro], JSON.stringify(como));
    await cancelar();
  }

  // Com a tela vista há pouco, nem precisa dela.
  await vamosAssistir();
  const lg = aLg({ entende: { [O_VIDEO]: "video" } });
  await acompanhar(lg, 60);
  await cancelar();
  lg.fez = [];
  await foiVer(DUNA, { em: agora, abrir: { s: "hbomax", link: PAGINA, pagina: true } });
  const { disse } = await acompanhar(lg, 20);
  assert.deepEqual([lg.fez.slice(0, 2), disse[0]], [["close", "launch"], "TV da varanda está abrindo a página do filme na HBO Max. Dê o play: eu conto e marco sozinho."]);
});

test("a TV esquecida na escolha do perfil: as fotos vão rareando, para não levar a cota do dia", async () => {
  await vamosAssistir();
  const lg = aLg();
  lg.passar = (segundos) => (lg.tela = lg.tela === "logotipo" && segundos >= 5 ? "perfil" : lg.tela);
  await acompanhar(lg, 50 * 60);
  const { "TV da varanda": tela } = JSON.parse((await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = 'na-tela'").first()).valor);
  assert.equal(tela.oQue, "perfil");
  assert.ok(tela.fotos < 200, `${tela.fotos} fotos`);
});
