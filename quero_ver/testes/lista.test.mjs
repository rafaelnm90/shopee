/** A lista: o que entra, o que sai, os filtros, o sorteio e a cópia de segurança. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { ErroDaFonte, duracao, idDoNome, linhaCurta } from "../publico/js/base.js";
import { comAFichaNova } from "../publico/js/ficha_nova.js";
import { achadosDeAntes, cartazesDaFita, contar, daParaVer, eDela, escolhasDeAno, filtrar, jaAchados, jaEstreou, lugarDo, lugaresDe, melhorLugar, ondeAlugar, ondeVer, oQueFalta, oQueTemNaLista, ordenar, parteDaLista, pelaData, porGosto, porNomeParecido, soNoClaro, sortear, sortearConhecido } from "../publico/js/filtros.js";
import * as nucleo from "../publico/js/nucleo.js";
import { capaOriginal, conhecerCapas, nomeNoBrasil } from "../publico/js/originais.js";
import { mesmaObra, semOsDe, semRepetirObra, tituloConferido } from "../publico/js/titulo.js";

const { estado } = nucleo;
const UM_DIA = 86_400_000;
const em = (...servicos) => ({ assinatura: servicos.map((s) => ({ s, nome: s })) });
const duna = { id: "filme-438631", tmdb: 438631, tipo: "filme", titulo: "Duna", original: "Dune", ano: 2021, duracao: 155, nota: 7.8, generos: ["Ficção científica"], onde: em("hbomax") };
const dark = { id: "serie-70523", tmdb: 70523, tipo: "serie", titulo: "Dark", ano: 2017, duracao: 53, nota: 8.4, generos: ["Mistério"], onde: em("netflix") };

let guardados;
beforeEach(() => {
  guardados = new Map();
  estado.titulos = new Map();
  estado.ajustes = { meus: [], nomes: {}, comecou: false };
  estado.fonte = estado.links = null;
  nucleo.ligarGuarda({
    abrir: ({ aoChegar }) => aoChegar({ titulos: [], ajustes: {}, confirmado: true }),
    salvar: (t) => guardados.set(t.id, t),
    apagar: (id) => guardados.delete(id),
    salvarAjustes: (a) => guardados.set("ajustes", a),
  });
});

test("pôr na lista guarda, e o Desfazer tira", () => {
  const desfazer = nucleo.adicionar(duna);
  assert.equal(guardados.get(duna.id).estado, "quero");
  desfazer();
  assert.equal(guardados.size, 0);
  assert.equal(nucleo.lista().length, 0);
});

test("o visto que volta para a lista perde a data de visto e guarda a de quando entrou", () => {
  nucleo.adicionar(duna);
  const entrou = guardados.get(duna.id).adicionado;
  const desfazer = nucleo.marcarVisto(duna);
  assert.equal(guardados.get(duna.id).estado, "visto");
  assert.ok(guardados.get(duna.id).vistoEm);
  nucleo.adicionar(duna);
  assert.equal(guardados.get(duna.id).estado, "quero");
  assert.equal(guardados.get(duna.id).vistoEm, undefined);
  assert.equal(guardados.get(duna.id).adicionado, entrou);
  desfazer();
  assert.equal(guardados.get(duna.id).estado, "quero");
});

test("o mesmo título de outra origem é reconhecido pelo nome, com um ano de folga, e nunca entra duas vezes", () => {
  nucleo.adicionar({ id: "claude-duna-2021", tipo: "filme", titulo: "Duna", ano: 2021 });
  assert.equal(nucleo.naLista(duna).id, "claude-duna-2021");
  assert.equal(nucleo.naLista({ ...duna, ano: 2022 }).id, "claude-duna-2021");
  assert.equal(nucleo.naLista({ ...duna, ano: 1984 }), null);
  assert.equal(nucleo.naLista({ ...duna, tipo: "serie" }), null);
  nucleo.adicionar(duna);
  assert.equal(nucleo.lista().length, 1);
});

test("duas obras do TMDB com o mesmo nome e ano parecido são duas", () => {
  nucleo.adicionar(duna);
  assert.equal(nucleo.naLista({ ...duna, id: "filme-9", tmdb: 9, ano: 2020 }), null);
});

test("o cadastro à mão sem streaming fica sem saber onde está, e não como fora de todos", () => {
  nucleo.adicionarAMao({ titulo: "Fita do casamento", tipo: "filme", ano: null, duracao: 95, servico: null });
  const [t] = nucleo.lista();
  assert.equal(t.id, "manual-fita-do-casamento");
  assert.equal(t.onde, undefined);
  nucleo.adicionarAMao({ titulo: "Aula", tipo: "serie", ano: 2020, servico: { id: "youtube", nome: "YouTube" } });
  assert.deepEqual(nucleo.lista()[1].onde, { assinatura: [{ s: "youtube", nome: "YouTube" }] });
});

test("o título que chega num streaming da pessoa é notado; o que já estava lá ou não é dela, não", () => {
  const antes = { ...duna, estado: "quero", ondeEm: 1, onde: em("hbomax") };
  const junta = (servicos, meus) => nucleo.juntarFicha(antes, { ...duna, onde: em(...servicos) }, meus, 500).chegou;
  assert.deepEqual(junta(["hbomax", "netflix"], ["netflix"]), { s: "netflix", em: 500 });
  assert.equal(junta(["hbomax", "netflix"], ["hbomax"]), undefined);
  assert.equal(junta(["hbomax", "netflix"], []), undefined);
  assert.equal(nucleo.juntarFicha({ ...antes, ondeEm: undefined }, { ...duna, onde: em("netflix") }, ["netflix"]).chegou, undefined, "na primeira conferência nada é novidade");
});

test("o que o título pede no Claro tv+ atravessa a conferência do dia, e o que pede mais alguma coisa não é notícia", () => {
  const LINK = "https://www.clarotvmais.com.br/filme/duna/2386254";
  const noClaro = (mais) => ({ assinatura: [{ s: "claro", nome: "Claro tv+", ...mais }] });
  const conferida = (antes, onde = noClaro()) => nucleo.juntarFicha({ ...duna, estado: "quero", ondeEm: 1, onde: antes }, { ...duna, onde }, ["claro"], 500);
  const chegou = { s: "claro", em: 500 };
  for (const pede of ["HBO", "loja"]) {
    const depois = conferida(noClaro({ link: LINK, pede }));
    assert.deepEqual([depois.onde, depois.chegou], [noClaro({ link: LINK, pede }), undefined], pede);
  }
  assert.deepEqual(conferida(noClaro({ link: LINK })).onde, noClaro({ link: LINK }));
  // Acabou de chegar, e ainda não se sabe o que pede: a notícia sai da ficha quando se souber.
  const novo = conferida(em("netflix"));
  assert.deepEqual([novo.chegou, nucleo.novidadeDe(novo, 600)], [chegou, chegou]);
  assert.equal(nucleo.novidadeDe({ ...novo, onde: noClaro({ link: LINK, pede: "HBO" }) }, 600), null);
  // Saiu do Claro: o que ele pedia lá não passa a outro streaming.
  assert.deepEqual(conferida(noClaro({ link: LINK, pede: "HBO" }), em("netflix")).onde, em("netflix"));
});

test("a página do Claro tv+ do título que está na tela vem com o que ela pede, e a da lista guarda os dois", async () => {
  const LINK = "https://www.clarotvmais.com.br/filme/duna/2386254";
  const respostas = [{ link: LINK, pede: "HBO" }, { link: LINK, pede: null }, { link: null, pede: null }];
  const ficha = (n, pede) => ({ ...duna, id: `filme-${n}`, tmdb: n, titulo: `Filme ${n}`, onde: { assinatura: [{ s: "claro", nome: "Claro tv+", ...(pede && { pede }) }] } });
  estado.fonte = { paginas: async () => new Map(), noClaro: async () => respostas.shift() };
  const aSaber = async (t) => (await nucleo.acharPaginasDeste(t), nucleo.comPaginas(t).onde.assinatura);
  const oQueSeSabe = (t) => [nucleo.faltaPerguntarAoClaro(t), nucleo.sumiuDoClaro(t)];
  nucleo.adicionar(ficha(11));
  assert.deepEqual([ficha(11), ficha(13)].map(oQueSeSabe), [[true, false], [true, false]]);
  assert.deepEqual(await aSaber(ficha(11)), [{ s: "claro", nome: "Claro tv+", link: LINK, pede: "HBO" }]);
  assert.deepEqual(guardados.get("filme-11").onde.assinatura, [{ s: "claro", nome: "Claro tv+", link: LINK, pede: "HBO" }]);
  const comTudo = ficha(14, "HBO");
  assert.deepEqual(nucleo.comPaginas(comTudo).onde, comTudo.onde, "o que já veio com o título vale sem perguntar");
  assert.deepEqual(await aSaber(ficha(12, "HBO")), [{ s: "claro", nome: "Claro tv+", link: LINK }], "o canal passou a vir no plano");
  assert.deepEqual(await aSaber(ficha(13)), [{ s: "claro", nome: "Claro tv+" }], "não achou: fica como estava");
  assert.deepEqual([ficha(11), ficha(13)].map(oQueSeSabe), [[false, false], [false, true]]);

  // As páginas dos outros streamings podem chegar depois da do Claro.
  respostas.push({ link: LINK, pede: "Looke" });
  estado.fonte.paginas = async (titulos) => (await new Promise((pronto) => setTimeout(pronto, 5)), new Map(titulos.map((t) => [t.id, { links: {}, faltou: false }])));
  assert.deepEqual(await aSaber(ficha(15)), [{ s: "claro", nome: "Claro tv+", link: LINK, pede: "Looke" }]);
});

test("dentro do Claude nada é anunciado como chegado: a pesquisa que achou mais um streaming não é notícia", () => {
  estado.noClaude = true;
  try {
    const antes = { ...duna, estado: "quero", ondeEm: 1, onde: em("hbomax") };
    assert.equal(nucleo.juntarFicha(antes, { ...duna, onde: em("hbomax", "netflix") }, ["netflix"], 500).chegou, undefined);
    assert.equal(nucleo.novidadeDe({ ...antes, chegou: { s: "netflix", em: 500 } }, 600), null, "nem o que uma versão de antes do app anotou");
  } finally {
    estado.noClaude = false;
  }
  assert.deepEqual(nucleo.novidadeDe({ ...duna, chegou: { s: "netflix", em: 500 } }, 600), { s: "netflix", em: 500 });
});

test("a capa original casa pelo tipo, por um dos nomes e pelo ano, com um de folga", () => {
  conhecerCapas([
    { tipo: "filme", nomes: ["Uma Batalha Após a Outra", "One Battle After Another"], ano: 2025, arquivo: "batalha.jpg" },
    { tipo: "filme", nomes: ["Duna", "Dune"], ano: 1984, arquivo: "duna-1984.jpg" },
    { tipo: "filme", nomes: ["Duna", "Dune"], ano: 2021, arquivo: "duna-2021.jpg" },
    { tipo: "serie", nomes: ["O Escritório", "The Office"], ano: 2005, arquivo: "office.jpg" },
  ]);
  const capa = (t) => capaOriginal(t)?.split("/capas/")[1] ?? null;
  assert.equal(capa(duna), "duna-2021.jpg");
  assert.equal(capa({ ...duna, ano: 1985 }), "duna-1984.jpg");
  assert.equal(capa({ ...duna, ano: 1999 }), null);
  assert.equal(capa({ ...duna, tipo: "serie" }), null);
  assert.equal(capa({ tipo: "filme", titulo: "uma batalha apos a outra" }), "batalha.jpg", "sem o ano, vale o nome");
  assert.equal(capa({ tipo: "serie", titulo: "The Office: Vida de Escritório", original: "The Office", ano: 2005 }), "office.jpg");
  const batalha = { tipo: "filme", titulo: "Batalha Atrás de Batalha", original: "One Battle After Another", ano: 2025 };
  assert.equal(capa(batalha), "batalha.jpg");
  assert.equal(nomeNoBrasil(batalha), "Uma Batalha Após a Outra");
  assert.equal(nomeNoBrasil({ ...batalha, titulo: "One Battle After Another" }), "One Battle After Another", "o nome original também vale");
  assert.equal(nomeNoBrasil(dark), "Dark");
  conhecerCapas([]);
  assert.equal(capa(duna), null);
});

test("a mesma obra com outro nome aparece uma vez só, com o onde de quem o tem", () => {
  const batalha = { id: "claude-a", tipo: "filme", titulo: "Uma Batalha Após a Outra", original: "One Battle After Another", ano: 2025 };
  const outra = { ...batalha, id: "claude-b", titulo: "Batalha Atrás de Batalha", ano: 2026, onde: em("hbomax"), ondeEm: 7 };
  assert.deepEqual(semRepetirObra([batalha, duna, outra]), [{ ...batalha, onde: em("hbomax"), ondeEm: 7 }, duna]);
  assert.deepEqual(semRepetirObra([duna, { ...duna, id: "filme-9", tmdb: 9 }, { ...duna, id: "serie-9", tmdb: 9, tipo: "serie" }]).length, 3, "outro número do TMDB ou outro tipo é outra obra");
  assert.deepEqual(semOsDe([outra, dark, dark], [batalha]).map((t) => t.id), [dark.id]);
  const agora = 100 * UM_DIA;
  const guardados = new Map([["a", { em: agora, itens: [batalha] }], ["b", { em: agora - 1, itens: [outra, dark] }]]);
  assert.deepEqual(jaAchados(guardados, "a", { ids: ["hbomax", "netflix"] }, agora).deFora.map((t) => t.id), [dark.id]);
});

test("a ficha nova troca o onde assistir inteiro, guarda o que é da pessoa e não apaga o que veio vazio", () => {
  const antes = { ...duna, estado: "visto", adicionado: 5, vistoEm: 9, sinopse: "In English.", sinopseEmIngles: true, elenco: ["Zendaya"] };
  const depois = nucleo.juntarFicha(antes, { ...duna, sinopse: "Em português.", elenco: [], onde: em("netflix") }, []);
  assert.deepEqual(depois.onde, em("netflix"));
  assert.deepEqual([depois.estado, depois.adicionado, depois.vistoEm], ["visto", 5, 9]);
  assert.deepEqual(depois.elenco, ["Zendaya"]);
  assert.equal(depois.sinopse, "Em português.");
  assert.ok(!depois.sinopseEmIngles);
});

test("a sinopse que o app achou em português fica até o TMDB ter a dele, e só com o artigo de onde ela saiu", () => {
  const sinopseEmPortugues = { texto: "Uma família cuida de um deserto.", artigo: "https://pt.wikipedia.org/wiki/Duna" };
  const antes = tituloConferido({ ...duna, estado: "quero", sinopse: "In English.", sinopseEmIngles: true, sinopseEmPortugues });
  assert.deepEqual(antes.sinopseEmPortugues, sinopseEmPortugues);
  assert.deepEqual(nucleo.juntarFicha(antes, { ...duna, sinopse: "In English.", sinopseEmIngles: true }, []).sinopseEmPortugues, sinopseEmPortugues);
  assert.deepEqual(nucleo.juntarFicha(antes, { ...duna, sinopse: "" }, []).sinopseEmPortugues, sinopseEmPortugues);
  assert.equal(nucleo.juntarFicha(antes, { ...duna, sinopse: "Em português." }, []).sinopseEmPortugues, null);
  for (const artigo of ["javascript:alert(1)", "https://pt.wikipedia.org.golpe.exemplo/wiki/Duna", "https://ru.wikipedia.org/wiki/Duna", undefined])
    assert.ok(!tituloConferido({ ...duna, sinopseEmPortugues: { ...sinopseEmPortugues, artigo } }).sinopseEmPortugues, String(artigo));
  assert.ok(!tituloConferido({ ...duna, sinopseEmPortugues: { artigo: sinopseEmPortugues.artigo } }).sinopseEmPortugues);
});

test("as sinopses que faltam na lista são procuradas antes de alguém abrir a ficha, uma por vez, e a que ninguém tem espera um mês", async () => {
  const achada = { texto: "Uma família cuida de um deserto.", artigo: "https://pt.wikipedia.org/wiki/Duna" };
  const pedidas = [];
  let respostas = {};
  let andando = 0;
  estado.fonte = { sinopse: async ({ id }) => {
    assert.equal(++andando, 1, "uma por vez");
    pedidas.push(id);
    await new Promise(setImmediate);
    andando--;
    if (respostas[id] === "caiu") throw new ErroDaFonte("rede");
    return respostas[id] || null;
  } };
  const por = (n, mais) => {
    const t = tituloConferido({ ...duna, id: `filme-${n}`, tmdb: n, titulo: `Farol ${n}`, estado: "quero", adicionado: 100 - n, completo: true, sinopse: "In English.", sinopseEmIngles: true, ...mais });
    estado.titulos.set(t.id, t);
    return t.id;
  };
  const buscar = async () => (await nucleo.procurarSinopsesDaLista(0), pedidas.splice(0));
  const visto = por(1, { estado: "visto", vistoEm: 5 });
  const [comArtigo, semArtigo, semNada] = [por(2), por(3), por(4, { sinopse: "", sinopseEmIngles: false })];
  por(5, { sinopse: "Em português.", sinopseEmIngles: false });
  por(6, { sinopseEmPortugues: achada });
  por(7, { completo: false });
  respostas = { [comArtigo]: achada };
  const juntas = Promise.all([nucleo.procurarSinopsesDaLista(0), nucleo.procurarSinopsesDaLista(0)]);
  const chegouDepois = por(8);
  await juntas;
  assert.deepEqual(pedidas.splice(0), [comArtigo, semArtigo, semNada, chegouDepois, visto], "a do que ela já viu vai por último, e a do que entrou no meio também vai");
  assert.deepEqual(guardados.get(comArtigo).sinopseEmPortugues, achada);
  assert.ok(Date.now() - guardados.get(semArtigo).semSinopseEm < 5000 && !guardados.get(semArtigo).sinopseEmPortugues);
  assert.deepEqual(await buscar(), []);

  // O app aberto de novo não sabe mais do que procurou: vale o que ficou guardado em cada título.
  const daqui = (dias) => nucleo.faltaASinopse({ ...guardados.get(semArtigo), id: "filme-30" }, Date.now() + dias * UM_DIA);
  assert.deepEqual([daqui(0), daqui(29), daqui(31)], [false, false, true]);
  assert.equal(nucleo.faltaASinopse({ ...guardados.get(comArtigo), id: "filme-30" }, Date.now() + 400 * UM_DIA), false);

  // Três sem resposta em seguida: a internet caiu ou a cota da IA acabou. Na volta ao app, elas têm outra chance.
  const cinco = [11, 12, 13, 14, 15].map((n) => por(n));
  respostas = Object.fromEntries(cinco.map((id) => [id, "caiu"]));
  assert.deepEqual(await buscar(), cinco.slice(0, 3));
  assert.ok(!estado.titulos.get(cinco[0]).semSinopseEm, "sem resposta não é o mesmo que não existir");
  respostas[cinco[1]] = achada;
  assert.deepEqual(await buscar(), cinco, "uma queda ou outra não para a fila");
  estado.fonte = { automatica: true };
  assert.deepEqual(await buscar(), [], "o Claude escreve as dele em português");
});

test("o app confere o que o servidor deixou passar e o que está estreando, a série com episódio hoje na frente, e para quando a internet cai", async () => {
  const pedidos = [];
  // A conferência não repete pergunta do que já se sabe (soConfere).
  estado.fonte = { automatica: true, detalhar: async (t, { soConfere }) => {
    if (soConfere) pedidos.push(t.id);
    if (t.id === "filme-3") throw new ErroDaFonte("rede");
    return { ...t, onde: em("netflix"), ondeEm: Date.now(), completo: true };
  } };
  const agora = new Date(2026, 11, 25, 22).getTime();
  const HORA = UM_DIA / 24;
  const filme = (n, horas, mais) => ({ ...duna, id: `filme-${n}`, tmdb: n, completo: true, ondeEm: agora - horas * HORA, ...mais });
  const itens = [
    // O conferido ontem de madrugada passou uma noite sem o servidor; o do meio-dia, ainda não.
    filme(1, 34),
    filme(2, 43),
    filme(3, 42),
    { ...duna, id: "filme-4", tmdb: 4 },
    { ...duna, id: "manual-x", tmdb: undefined },
    // Na estreia, o que não está em lugar nenhum, ou só se supõe que está, pode chegar a qualquer hora.
    filme(5, 4, { onde: em(), estreia: "2026-12-01" }),
    filme(6, 5, { onde: { ...em("netflix"), pelaEstreia: true } }),
    filme(7, 2, { onde: em(), estreia: "2026-12-01" }),
    filme(8, 6, { onde: em(), estreia: "2026-11-01" }),
    filme(9, 4, { onde: em("netflix"), estreia: "2026-12-01" }),
    { ...dark, completo: true, ondeEm: agora - HORA, porTemporada: [[1, 3]], proximoEm: "2026-12-25" },
  ];
  for (const t of itens) estado.titulos.set(t.id, tituloConferido({ ...t, estado: "quero" }));
  const [conferidos, juntos] = await Promise.all([nucleo.conferirOnde(agora), nucleo.conferirOnde(agora)]);
  assert.deepEqual([conferidos, juntos], [3, 3], "duas ao mesmo tempo são uma só");
  assert.deepEqual(pedidos, [dark.id, "filme-4", "filme-2", "filme-3"]);
  estado.titulos.delete("filme-3");
  pedidos.length = 0;
  estado.titulos.get(dark.id).proximoEm = null;
  await nucleo.conferirOnde(agora);
  assert.deepEqual(pedidos, ["filme-6", "filme-5"]);
  // A conta de um dado da ficha mudou às cinco da tarde: a que veio antes disso é pedida de novo.
  pedidos.length = 0;
  estado.fonte.fichasDesde = agora - 5 * HORA;
  await nucleo.conferirOnde(agora);
  assert.deepEqual(pedidos, ["filme-1", "filme-8"]);
});

test("a ficha nova nunca mexe no que é da pessoa, nem quando vem com isso", () => {
  const antes = tituloConferido({ ...duna, estado: "visto", vistoEm: 50, adicionado: 40 });
  const t = comAFichaNova(antes, { ...duna, estado: "quero", vistoEm: 1, adicionado: 2, duracao: 156 }, [], 99);
  assert.deepEqual([t.estado, t.vistoEm, t.adicionado, t.duracao], ["visto", 50, 40, 156]);
});

test("a cópia de segurança volta inteira, sem repetir o que já está na lista", () => {
  nucleo.adicionar(duna);
  nucleo.marcarVisto(dark);
  nucleo.salvarAjustes({ meus: ["netflix"], comecou: true });
  const copia = nucleo.exportar();
  estado.titulos = new Map();
  estado.ajustes = { meus: [], nomes: {}, comecou: false };
  nucleo.adicionar(duna);
  assert.equal(nucleo.importar(copia), 1);
  assert.deepEqual(nucleo.lista().map((t) => [t.titulo, t.estado]), [["Duna", "quero"], ["Dark", "visto"]]);
  assert.deepEqual(estado.ajustes.meus, ["netflix"]);
  assert.throws(() => nucleo.importar("qualquer coisa"), { motivo: "copia" });
  assert.throws(() => nucleo.importar('{"app":"outro","titulos":[]}'), { motivo: "copia" });
});

test("os títulos trazidos do Claude viram os do TMDB, com o que a pessoa já tinha marcado", async () => {
  nucleo.marcarVisto({ id: "claude-duna-2021", tipo: "filme", titulo: "Duna", ano: 2021, foraDeOrdem: true, gostou: "sim" });
  nucleo.adicionar({ id: "manual-fita", tipo: "filme", titulo: "Fita do casamento" });
  estado.fonte = { nome: "tmdb", buscar: async (nome) => ({ itens: nome === "Duna" ? [{ ...duna, id: "filme-9", ano: 1984, tmdb: 9 }, duna] : [] }), detalhar: async (t) => ({ ...t, completo: true }) };
  assert.equal(await nucleo.casarComTmdb(), 1);
  assert.deepEqual(nucleo.lista().map((t) => [t.id, t.estado]).sort(), [["filme-438631", "visto"], ["manual-fita", "quero"]]);
  assert.ok(!guardados.has("claude-duna-2021"));
  assert.deepEqual([guardados.get("filme-438631").foraDeOrdem, guardados.get("filme-438631").gostou], [true, "sim"]);
});

test("o Gostei fica no título, o mesmo toque de novo tira, e o Desfazer volta ao que era", () => {
  nucleo.marcarVisto(duna);
  const gostou = () => guardados.get(duna.id).gostou;
  const desfazer = nucleo.dizerSeGostou(duna, "sim");
  assert.equal(gostou(), "sim");
  desfazer();
  assert.equal(gostou(), undefined);
  nucleo.dizerSeGostou(duna, "nao");
  const trocou = nucleo.dizerSeGostou(duna, "sim");
  assert.equal(gostou(), "sim");
  trocou();
  assert.equal(gostou(), "nao");
  nucleo.dizerSeGostou(duna, "nao");
  assert.deepEqual([gostou(), guardados.get(duna.id).estado], [undefined, "visto"]);
});

test("o título pulado na ordem fica guardado, vai na cópia de segurança, e volta a contar quando a pessoa o põe na lista", () => {
  for (const t of [duna, dark, duna]) nucleo.pularNaOrdem(t);
  assert.deepEqual(guardados.get("ajustes").pulados, [dark.id, duna.id], "uma vez só cada um");
  const copia = nucleo.exportar();
  nucleo.pularNaOrdem(dark, false);
  assert.deepEqual([nucleo.pulou(dark), nucleo.pulou(duna)], [false, true]);
  nucleo.adicionar(duna);
  assert.deepEqual(estado.ajustes.pulados, []);
  nucleo.importar(copia);
  assert.deepEqual(estado.ajustes.pulados, [dark.id, duna.id]);
  const chegar = (pulados) => nucleo.ligarGuarda({ abrir: ({ aoChegar }) => aoChegar({ titulos: [], ajustes: { pulados }, confirmado: true }) });
  chegar(["filme-1", null, 7, "filme-1"]);
  assert.deepEqual(estado.ajustes.pulados, ["filme-1"]);
  chegar("x");
  assert.deepEqual(estado.ajustes.pulados, []);
});

test("o nome na placa entra conferido e vai na cópia de segurança", () => {
  const chegar = (ajustes) => nucleo.ligarGuarda({ abrir: ({ aoChegar }) => aoChegar({ titulos: [], ajustes, confirmado: true }), salvarAjustes() {} });
  chegar({ placa: "  da   Ana  " });
  assert.equal(estado.ajustes.placa, "da Ana");
  const copia = nucleo.exportar();
  chegar({ placa: { nome: "x" } });
  assert.equal(estado.ajustes.placa, "");
  nucleo.importar(copia);
  assert.equal(estado.ajustes.placa, "da Ana");
  chegar({ placa: "x".repeat(80) });
  assert.equal(estado.ajustes.placa.length, nucleo.MAIOR_PLACA);
});

test("o que o Claude já achou serve para as outras escolhas, sem repetir e sem o que passou da validade", () => {
  const agora = 100 * UM_DIA;
  const guardados = new Map([
    ["netflix-tudo-todos", { em: agora - 2 * UM_DIA, itens: [dark] }],
    ["hbomax.netflix-tudo-todos", { em: agora - UM_DIA, itens: [duna, dark, { ...dark, id: "serie-2", titulo: "Outra" }] }],
    ["mubi-tudo-todos", { em: agora - 40 * UM_DIA, itens: [{ ...dark, id: "serie-3" }] }],
    ["torto", { em: agora, itens: "nada" }],
    ["vazio", null],
  ]);
  const ids = (escolha, chave = "x") => {
    const { daqui, deFora } = jaAchados(guardados, chave, escolha, agora);
    return [daqui.map((t) => t.id), deFora.map((t) => t.id)];
  };
  assert.deepEqual(ids({ ids: ["netflix"], tipo: "tudo", genero: "" }, "netflix-tudo-todos"), [["serie-70523"], ["serie-2"]]);
  assert.deepEqual(ids({ ids: ["hbomax"], tipo: "tudo" }), [[], ["filme-438631"]]);
  assert.deepEqual(ids({ ids: ["netflix"], tipo: "filme" }), [[], []]);
  assert.deepEqual(ids({ ids: [], genero: "Ficção científica" }), [[], ["filme-438631"]]);
  assert.deepEqual(ids({}), [[], ["filme-438631", "serie-70523", "serie-2"]], "sem streaming escolhido, vale qualquer um");
});

test("para a busca, o achado de antes vale pela data de quando se viu onde ele está", () => {
  const agora = 100 * UM_DIA;
  const guardados = new Map([["busca", { em: agora, itens: [{ ...dark, ondeEm: agora - 40 * UM_DIA }, { ...duna, ondeEm: agora - UM_DIA }] }], ["mubi", { em: agora - 2 * UM_DIA, itens: [{ ...duna, nota: 1 }] }]]);
  assert.deepEqual(achadosDeAntes(guardados, agora).map((t) => [t.titulo, t.nota]), [["Duna", 7.8]]);
});

test("a busca põe o nome igual na frente, depois o que começa com ele e o que tem ele no meio", () => {
  const titulos = ["A Matrix de Ouro", "Automatrix", "Matrix Reloaded", "Matrix", "Outro"].map((titulo) => ({ titulo }));
  assert.deepEqual(porNomeParecido([...titulos, { titulo: "Ruptura", original: "Matrix: Severance" }], "matríx").map((t) => t.titulo), ["Matrix", "Matrix Reloaded", "Ruptura", "A Matrix de Ouro", "Automatrix"]);
  assert.deepEqual(porNomeParecido(titulos, "  "), []);
});

test("a busca de um streaming separa o que está nele, o que está em outros, o que está fora e o que falta ver", () => {
  const so = (onde) => lugarDo({ onde }, ["netflix", "prime"]);
  assert.deepEqual([em("hbomax", "prime"), { gratis: [{ s: "netflix", nome: "Netflix" }] }, em("hbomax"), { aluguel: [{ s: "prime", nome: "Prime Video" }] }, em(), null].map(so), ["aqui", "aqui", "outros", "fora", "fora", "sem-saber"]);
});

test("a mesma obra em duas fontes: um dos nomes e o ano, com um de folga; o número do TMDB decide sozinho", () => {
  const doClaude = { id: "claude-dune-2020", tipo: "filme", titulo: "Dune", ano: 2020 };
  assert.ok(mesmaObra(duna, doClaude) && mesmaObra(duna, { ...doClaude, ano: null }));
  assert.ok(!mesmaObra(duna, { ...doClaude, ano: 1984 }) && !mesmaObra(duna, { ...doClaude, tipo: "serie" }) && !mesmaObra(duna, { ...doClaude, titulo: "Dark" }));
  assert.ok(!mesmaObra(duna, { ...duna, tmdb: 9 }));
});

test("as sugestões vêm do que mais combina com a lista para o que menos combina", () => {
  const de = (id, nota, ...generos) => ({ id, nota, generos });
  const lista = [de("a", 8, "Terror"), de("b", 8, "Terror", "Suspense"), de("c", 8, "Drama")];
  const ordem = porGosto([de("comedia", 9, "Comédia"), de("terror", 6, "Terror"), de("drama", 7, "Drama"), de("sem", null)], lista).map((t) => t.id);
  assert.deepEqual(ordem, ["terror", "drama", "comedia", "sem"]);
  assert.deepEqual(porGosto([de("fraco", 5), de("bom", 9)], []).map((t) => t.id), ["bom", "fraco"], "com a lista vazia, pela nota");
  const comGosto = (gostou) => porGosto([de("comedia", 7, "Comédia"), de("terror", 7, "Terror")], [{ generos: ["Comédia"] }, { generos: ["Terror"], gostou }]).map((t) => t.id);
  assert.deepEqual([comGosto("sim"), comGosto("nao")], [["terror", "comedia"], ["comedia", "terror"]], "o que ela achou de cada um pesa no gênero dele");
});

test("os filtros da lista", () => {
  const lista = [{ ...duna, estado: "quero" }, { ...dark, estado: "quero" }, { ...duna, id: "x", titulo: "Visto", estado: "visto" }];
  const emDia = (titulo, proximoEm) => ({ ...dark, id: titulo, titulo, estado: "quero", porTemporada: [[1, 2]], vistos: { 1: "1-2" }, proximoEm });
  const nomes = (filtro, meus) => filtrar(lista, filtro, meus).map((t) => t.titulo);
  assert.deepEqual(nomes({ tipo: "serie" }), ["Dark"]);
  assert.deepEqual(nomes({ ate: 60 }), ["Dark"]);
  assert.deepEqual(nomes({ servico: "meus" }, ["hbomax"]), ["Duna", "Visto"]);
  const comEspera = [...lista, emDia("Sem data"), emDia("Em março", "2027-03-01"), emDia("Em janeiro", "2027-01-03")];
  const naParte = (parte) => comEspera.filter((t) => parteDaLista(t) === parte);
  assert.deepEqual(naParte("quero").map((t) => t.titulo), ["Duna", "Dark"], "a série em dia não tem o que ver agora");
  assert.deepEqual(pelaData(naParte("espera")).map((t) => t.titulo), ["Em janeiro", "Em março", "Sem data"]);
  assert.deepEqual(naParte("visto").map((t) => t.titulo), ["Visto"]);
  assert.deepEqual(nomes({ genero: "Mistério" }), ["Dark"]);
  const comGeneros = (titulo, original, ...generos) => ({ ...duna, id: titulo, titulo, original, generos });
  const desenhos = [comGeneros("Doraemon", "ドラえもん", "Animação", "Comédia"), comGeneros("Pingu", "Pingu", "Animação", "Comédia"), comGeneros("Farol", "Farol", "Animação")];
  const juntos = (filtro) => filtrar(desenhos, filtro).map((t) => t.titulo);
  assert.deepEqual([juntos({ genero: ["Animação", "Comédia"] }), juntos({ genero: [] }), juntos({ genero: ["Animação"], anime: true })], [["Doraemon", "Pingu"], ["Doraemon", "Pingu", "Farol"], ["Doraemon"]]);
  assert.deepEqual(nomes({ texto: "DUNÁ" }), ["Duna"]);
  assert.deepEqual(nomes({ texto: "dune" }), ["Duna", "Visto"]);
  assert.deepEqual(filtrar([{ ...duna, duracao: undefined }], { ate: 200 }), [], "sem duração conhecida, fica fora do filtro de tempo");
  assert.deepEqual(contar(lista), { filmes: 2, series: 1 });
  assert.deepEqual(oQueTemNaLista(lista), { servicos: [{ id: "hbomax", nome: "hbomax", quantos: 2 }, { id: "netflix", nome: "netflix", quantos: 1 }], generos: ["Ficção científica", "Mistério"], anos: [2021, 2017] });
  assert.deepEqual(ordenar(lista, "curtos").map((t) => t.titulo), ["Dark", "Duna", "Visto"]);
  assert.deepEqual(ordenar(lista, "nota").map((t) => t.titulo), ["Dark", "Duna", "Visto"]);
});

test("o filtro de ano: por época ou um ano só, e, na lista, só o que acha alguma coisa", () => {
  const lista = [duna, dark, { ...duna, id: "x", titulo: "Sem ano", ano: undefined }];
  const nomes = (anos) => filtrar(lista, { anos }).map((t) => t.titulo);
  assert.deepEqual([nomes("2010-2019"), nomes("2021-2021"), nomes("1-1969"), nomes("")], [["Dark"], ["Duna"], [], ["Duna", "Dark", "Sem ano"]]);
  const [todos, epocas, anos] = escolhasDeAno(null, 2026);
  assert.deepEqual(todos, ["", "Qualquer ano"]);
  assert.deepEqual(epocas.opcoes.map(([, nome]) => nome), ["De 2025 para cá", "Anos 2020", "Anos 2010", "Anos 2000", "Anos 90", "Anos 80", "Anos 70", "Antes de 1970"]);
  assert.deepEqual([epocas.opcoes[0], epocas.opcoes[4], anos.opcoes[0], anos.opcoes.at(-1)], [["2025-2026", "De 2025 para cá"], ["1990-1999", "Anos 90"], ["2026-2026", "2026"], ["1970-1970", "1970"]]);
  const daLista = escolhasDeAno([2021, 2017], 2026).slice(1).map((g) => g.opcoes.map(([, nome]) => nome));
  assert.deepEqual(daLista, [["Anos 2020", "Anos 2010"], ["2021", "2017"]]);
});

test("os streamings da pessoa vêm primeiro no onde assistir", () => {
  const t = { onde: { ...em("globoplay", "netflix"), gratis: [{ s: "pluto", nome: "Pluto TV" }] } };
  assert.deepEqual(ondeVer(t, ["netflix"]).map((s) => s.s), ["netflix", "globoplay", "pluto"]);
});

/* Decisão do Rafael: README.md, 01/01/2027, a página do Claro sem o botão de assistir. */
test("o melhor lugar é o que tem a página do título, e o Claro que não o acha só serve quando não há outro", () => {
  const [claro, hbo, apple] = [{ s: "claro" }, { s: "hbomax" }, { s: "apple", link: "https://tv.apple.com/a" }];
  const melhor = (assinatura, ids, semClaro) => melhorLugar({ onde: { assinatura } }, ids, semClaro);
  const meus = ["claro", "hbomax"];
  const comPagina = { ...hbo, link: "https://play.hbomax.com/movie/1" };
  assert.equal(melhor([claro, hbo, apple], meus), claro, "sem página nenhuma, a ordem do TMDB; a loja que ela não tem não passa na frente");
  assert.equal(melhor([claro, comPagina], meus), comPagina);
  assert.equal(melhor([claro, hbo], meus, true), hbo);
  assert.equal(melhor([claro, apple], meus, true), claro);
  assert.equal(melhor([{ ...claro, pede: "HBO", link: "https://www.clarotvmais.com.br/filme/a/1" }, hbo], meus), hbo, "o canal à parte não é dela, nem com a página");
  assert.equal(melhor([apple], meus), apple);
  assert.equal(melhor([], meus), undefined);
});

/* Decisão do Rafael: README.md, 01/01/2027, a página do Claro sem o botão de assistir. */
test("o que no Claro tv+ é de um canal vendido à parte não é da pessoa, e o que lá só se aluga vai com as lojas", () => {
  const noClaro = (pede, mais = {}) => ({ id: "filme-11", tmdb: 11, tipo: "filme", titulo: `O Farol ${pede}`, estado: "quero", onde: { assinatura: [{ s: "claro", nome: "Claro tv+", ...(pede && { pede }) }, ...(mais.assinatura || [])], aluguel: mais.aluguel } });
  const [doPlano, daHbo, daLoja] = [noClaro(), noClaro("HBO"), noClaro("loja")];
  const meus = ["claro", "hbomax"];
  const ids = (lugares) => lugares.map(({ s }) => s);
  assert.deepEqual([doPlano, daHbo, daLoja].map((t) => [ids(ondeVer(t, meus)), ids(ondeAlugar(t)), lugaresDe(t), daParaVer(t, meus), lugarDo(t, meus)]), [
    [["claro"], [], ["claro"], true, "aqui"], [["claro"], [], [], false, "outros"], [[], ["claro"], [], false, "fora"],
  ]);
  // Com a HBO Max, o filme é da pessoa por ela, que vem na frente.
  const nosDois = noClaro("HBO", { assinatura: [{ s: "hbomax", nome: "HBO Max" }] });
  assert.deepEqual([ids(ondeVer(nosDois, meus)), daParaVer(nosDois, meus), lugaresDe(nosDois)], [["hbomax", "claro"], true, ["hbomax"]]);
  assert.deepEqual(ids(ondeAlugar(noClaro("loja", { aluguel: [{ s: "claro", nome: "Claro tv+" }, { s: "apple", nome: "Apple TV" }] }))), ["claro", "apple"], "a loja do Claro é uma só");
  const daLista = [doPlano, daHbo, daLoja, nosDois];
  assert.deepEqual(["claro", "meus"].map((servico) => filtrar(daLista, { servico }, meus)), [[doPlano], [doPlano, nosDois]]);
  assert.deepEqual(oQueTemNaLista(daLista).servicos.map(({ id, quantos }) => [id, quantos]), [["claro", 1], ["hbomax", 1]]);
  assert.deepEqual([eDela(doPlano.onde.assinatura[0], meus), eDela(doPlano.onde.assinatura[0], []), eDela(daHbo.onde.assinatura[0], meus)], [true, false, false]);
  assert.deepEqual(tituloConferido(JSON.parse(JSON.stringify(daHbo))).onde.assinatura, [{ s: "claro", nome: "Claro tv+", pede: "HBO" }], "e volta da guarda");

  // Só se espera a resposta do Claro pelo que, dos streamings do sorteio, está só nele, peça ele alguma coisa ou não.
  const naPluto = { ...doPlano, deGraca: [{ s: "pluto", nome: "Pluto TV" }] };
  assert.deepEqual([doPlano, daHbo, daLoja, nosDois, naPluto].map((t) => [["claro"], meus, ["claro", "pluto"]].map((escolhidos) => soNoClaro(t, escolhidos))), [
    [true, true, true], [true, true, true], [true, true, true], [true, false, true], [true, true, false],
  ]);
  assert.deepEqual([soNoClaro(nosDois, ["hbomax"]), soNoClaro(doPlano, ["netflix"]), soNoClaro({ titulo: "sem ficha" }, meus)], [false, false, false]);
});

test("o sorteio passa por todos antes de repetir, e os últimos a sair esperam mais um pouco", () => {
  for (const [quantos, esperam] of [[1, 0], [2, 1], [4, 2], [9, 3]]) {
    const titulos = Array.from({ length: quantos }, (_, i) => ({ id: `t${i}` }));
    for (let vez = 0; vez < 40; vez++) {
      const sairam = new Set();
      const ordem = Array.from({ length: quantos * 4 }, () => sortear(titulos, sairam).id);
      assert.equal(new Set(ordem.slice(0, quantos)).size, quantos);
      ordem.forEach((id, i) => assert.ok(!ordem.slice(Math.max(0, i - esperam), i).includes(id), `voltou cedo: ${ordem.slice(0, i + 1)}`));
    }
  }
  assert.equal(sortear([], new Set()), null);
});

test("o que ainda vai estrear não é para ver hoje", () => {
  const quais = [{ estreia: "2026-12-26" }, { estreia: "2026-12-27", ano: 2026 }, { ano: 2026 }, { ano: 2027 }, {}];
  assert.deepEqual(quais.map((t) => jaEstreou(t, "2026-12-26")), [true, false, true, false, true]);
});

test("na fita do sorteio, o escolhido fica no lugar dele e ninguém repete quem está perto", () => {
  for (const [quantos, longe] of [[2, 1], [3, 2], [5, 4], [30, 4]]) {
    const titulos = Array.from({ length: quantos }, (_, i) => ({ id: `t${i}` }));
    for (let vez = 0; vez < 60; vez++) {
      const escolhido = titulos[vez % quantos];
      const fita = cartazesDaFita(titulos, [escolhido], 22, 4).map((t) => t.id);
      assert.equal(fita.length, 27);
      assert.equal(fita[22], escolhido.id);
      for (let i = 1; i < fita.length; i++) for (let d = 1; d <= longe && d <= i; d++) assert.notEqual(fita[i], fita[i - d], `${quantos} títulos, lugares ${i - d} e ${i}`);
    }
  }
  assert.deepEqual(new Set(cartazesDaFita([{ id: "só" }], [{ id: "só" }], 22, 4).map((t) => t.id)), new Set(["só"]));
  const emOrdem = ["antes", "meio", "sorteado"].map((id) => ({ id }));
  const fita = cartazesDaFita([...Array.from({ length: 9 }, (_, i) => ({ id: `t${i}` })), emOrdem[2]], emOrdem, 20, 4).map((t) => t.id);
  assert.deepEqual([fita.length, fita.slice(20, 23)], [27, ["antes", "meio", "sorteado"]], "os que vêm antes ficam ao lado do sorteado, na ordem");
});

/* Decisão do Rafael: README.md, a ordem das sequências no sorteio. */
const filme = (n, antes = [], estado = "quero") => ({ id: `filme-${n}`, tmdb: n, tipo: "filme", titulo: `Matrix ${n}`, ano: 1998 + n, estado, sequencia: { antes: antes.map((a) => ({ id: `filme-${a}`, tmdb: a, titulo: `Matrix ${a}`, ano: 1998 + a })) } });
const naLista = (lista) => (f) => lista.find((t) => t.id === f.id) || null;
const naOrdem = (lista, n) => {
  const t = lista.find((um) => um.tmdb === n);
  return [...oQueFalta(t, { achar: naLista(lista) }).antes, t].map((um) => um.tmdb);
};

test("saiu a continuação e o primeiro não foi visto: o indicado é o primeiro ainda por ver", () => {
  assert.deepEqual(naOrdem([filme(2, [1])], 2), [1, 2], "o que nem está na lista também conta como não visto");
  assert.deepEqual(naOrdem([filme(1, [], "visto"), filme(2, [1])], 2), [2]);
  assert.deepEqual(naOrdem([filme(1, [], "visto"), filme(3, [1, 2])], 3), [2, 3]);
  assert.deepEqual(naOrdem([filme(1), filme(2, [1], "visto"), filme(3, [1, 2])], 3), [1, 3], "o do meio já visto é pulado");
  assert.deepEqual(naOrdem([filme(1)], 1), [1]);
  assert.deepEqual(oQueFalta(dark, { achar: () => null }), { antes: [], fora: [] }, "série e filme sem essa resposta valem por si");
});

/* Decisão do Rafael: README.md, o sorteio só com o que está na lista e dá para ver. */
test("só segura a vez quem este sorteio alcança, e quem viria ainda antes sai à parte, para a tela dizer", () => {
  const lista = [filme(1), filme(2), filme(3), filme(4, [1, 2, 3])];
  const falta = (serve, opcoes) => {
    const { antes, fora } = oQueFalta(lista[3], { achar: naLista(lista), serve: (t) => serve.includes(t.tmdb), ...opcoes });
    return [antes, fora].map((titulos) => titulos.map((t) => t.tmdb));
  };
  assert.deepEqual(falta([1, 2, 3]), [[1, 2, 3], []]);
  assert.deepEqual(falta([2, 3]), [[2, 3], [1]]);
  assert.deepEqual(falta([1, 3]), [[1, 3], []], "o que falta no meio só é dito quando for a vez dele");
  assert.deepEqual(falta([]), [[], [1, 2, 3]]);
  assert.deepEqual(falta([3], { pulou: (t) => t.tmdb === 1 }), [[3], [2]], "o que a pessoa pulou não falta");
  lista[0] = filme(1, [], "visto");
  assert.deepEqual(falta([3]), [[3], [2]]);
  assert.deepEqual(oQueFalta({ ...lista[3], foraDeOrdem: true }, { achar: naLista(lista) }), { antes: [], fora: [] }, "a pessoa quis ver este sem os de antes");
});

test("a série que vem antes: vista até o episódio de que o seguinte precisa, ela não falta; e a já começada segue sem esperar ninguém", () => {
  const serie = { id: "serie-7", tmdb: 7, tipo: "serie", titulo: "Esferas", estado: "quero", porTemporada: [[1, 3], [2, 3]] };
  const luz = { ...filme(8), sequencia: { antes: [{ id: "serie-7", tmdb: 7, tipo: "serie", titulo: "Esferas", ate: { temporada: 2, episodio: 1 } }] } };
  const falta = (vistos) => oQueFalta(luz, { achar: () => ({ ...serie, vistos }) }).antes.map((t) => [t.tipo, t.ate.episodio]);
  assert.deepEqual(falta(undefined), [["serie", 1]]);
  assert.deepEqual(falta({ 1: "1-3" }), [["serie", 1]]);
  assert.deepEqual(falta({ 1: "1-3", 2: "1" }), []);
  assert.deepEqual(falta({ 1: "1", 2: "2" }), [], "quem pulou uns no caminho já passou de lá");
  const depois = { ...serie, id: "serie-9", sequencia: { antes: [{ id: "filme-1", tmdb: 1, titulo: "Matrix 1" }] } };
  assert.equal(oQueFalta(depois, { achar: () => null }).antes.length, 1);
  assert.equal(oQueFalta({ ...depois, vistos: { 1: "1" } }, { achar: () => null }).antes.length, 0);
});

test("o que dá para ver em casa: num dos streamings da pessoa ou, sem ela dizer quais tem, em qualquer um", () => {
  const em = (...ids) => ({ onde: { assinatura: ids.map((s) => ({ s, nome: s })) } });
  assert.deepEqual([daParaVer(em("netflix"), ["netflix"]), daParaVer(em("hbomax"), ["netflix"]), daParaVer(em("hbomax"), [])], [true, false, true]);
  assert.deepEqual([daParaVer({ onde: { aluguel: [{ s: "apple", nome: "Apple TV" }] } }, []), daParaVer({ onde: {} }, []), daParaVer({}, ["netflix"])], [false, false, true], "sem saber onde está, vale que sim");
  assert.deepEqual([lugaresDe(em("netflix", "hbomax")), lugaresDe({ em: ["claro"] }), lugaresDe({ ...em("netflix"), em: ["claro"] }), lugaresDe({})], [["netflix", "hbomax"], ["claro"], ["netflix"], []]);
});

test("no sorteio, a sequência inteira tem a chance de um filme solto: nem mais, nem menos", async () => {
  const lista = [filme(1), filme(2, [1]), filme(3, [1, 2]), filme(4, [1, 2, 3]), dark, { id: "filme-9", tipo: "filme", titulo: "Solto", estado: "quero", sequencia: { antes: [] } }];
  const quem = (t) => (oQueFalta(t, { achar: naLista(lista) }).antes[0] || t).id;
  let semente = 7;
  const sorte = () => (semente = (semente * 16807) % 2147483647) / 2147483647;
  const primeiros = {};
  const dosMatrix = new Set();
  for (let vez = 0; vez < 600; vez++) {
    const sairam = new Set();
    const volta = [];
    for (let i = 0; i < 3; i++) volta.push(await sortearConhecido(lista, sairam, { quem, conhecer: async (t) => t, tentativas: 4, sorte }));
    assert.deepEqual(volta.map(quem).sort(), ["filme-1", "filme-9", "serie-70523"], "cada volta passa pelos três");
    primeiros[quem(volta[0])] = (primeiros[quem(volta[0])] || 0) + 1;
    for (const t of volta) if (quem(t) === "filme-1") dosMatrix.add(t.tmdb);
  }
  for (const [id, vezes] of Object.entries(primeiros)) assert.ok(vezes > 150 && vezes < 250, `${id} foi o primeiro em ${vezes} de 600`);
  assert.deepEqual([...dosMatrix].sort(), [1, 2, 3, 4], "qualquer um dela pode sair, e o app volta ao primeiro");
});

test("a continuação que só se descobre na hora do sorteio dá a vez a outro, se o filme de antes dela já saiu", async () => {
  const { sequencia, ...semSaber } = filme(2, [1]);
  const quem = (t) => (oQueFalta(t, { achar: () => null }).antes[0] || t).id;
  let perguntas = 0;
  const conhecer = async (t) => (perguntas++, t === semSaber ? { ...t, sequencia } : t);
  const tirar = async (titulos, jaSairam) => (await sortearConhecido(titulos, new Set(jaSairam), { quem, conhecer, tentativas: 4, sorte: () => 0 })).id;
  assert.equal(await tirar([semSaber, dark], []), "filme-2");
  assert.equal(await tirar([semSaber, dark], ["filme-1"]), "serie-70523");
  perguntas = 0;
  assert.deepEqual([await tirar([semSaber], ["filme-1"]), perguntas], ["filme-2", 4], "sem outro, vale ele mesmo");
});

test("o sorteado que, conhecido, não vale para o sorteio dá a vez a outro, e, sem nenhum que valha, não sai ninguém", async () => {
  const lista = [filme(11), filme(12), dark];
  const conhecidos = [];
  const tirar = (vale) => sortearConhecido(lista, new Set(), { quem: (t) => t.id, conhecer: async (t) => (conhecidos.push(t.id), t), vale, tentativas: 1, sorte: () => 0 });
  assert.equal((await tirar((t) => t === dark)).id, dark.id);
  assert.deepEqual(conhecidos.splice(0), ["filme-11", "filme-12", dark.id], "cada um é perguntado uma vez só");
  assert.equal(await tirar(() => false), null);
});

test("vários entram na lista de uma vez, as fichas vêm uma de cada vez, e o Desfazer tira todos menos o que já estava", async () => {
  let [juntas, maximo] = [0, 0];
  nucleo.marcarVisto(duna);
  estado.fonte = { automatica: true, detalhar: async (t) => {
    maximo = Math.max(maximo, ++juntas);
    await new Promise((ok) => setTimeout(ok, 1));
    juntas--;
    return { ...t, completo: true, nota: 7 };
  } };
  const saga = Array.from({ length: 12 }, (_, i) => ({ id: `filme-${i + 1}`, tmdb: i + 1, tipo: "filme", titulo: `Parte ${12 - i}` }));
  const desfazer = nucleo.adicionarTodos([...saga, duna]);
  assert.equal(nucleo.lista().filter((t) => t.estado === "quero").length, 13, "estão lá na hora, antes de qualquer ficha");
  assert.deepEqual(ordenar(nucleo.lista(), "recentes").filter((t) => t.id !== duna.id).map((t) => t.id), saga.map((t) => t.id), "na ordem da saga, e não na do alfabeto");
  while (saga.some(({ id }) => !guardados.get(id).completo)) await new Promise((ok) => setTimeout(ok, 5));
  assert.equal(maximo, 1);
  desfazer();
  assert.deepEqual(nucleo.lista().map((t) => [t.id, t.estado]), [[duna.id, "visto"]]);
});

test("aprende de uma vez a sequência de todos os da lista, guarda, e não pergunta de novo", async () => {
  const pedidos = [];
  estado.fonte = { sequencias: async (filmes) => (pedidos.push(filmes.map((t) => t.id)), new Map([["claude-rio-2-2014", { antes: [{ id: "claude-rio-2011", titulo: "Rio", ano: 2011 }] }], ["claude-klaus-2019", { antes: [] }]])) };
  for (const [id, titulo, tipo] of [["claude-klaus-2019", "Klaus", "filme"], ["claude-rio-2-2014", "Rio 2", "filme"], ["claude-dark-serie-2017", "Dark", "serie"]]) nucleo.adicionar({ id, titulo, tipo });
  const doRio = () => estado.titulos.get("claude-rio-2-2014");
  await nucleo.aprenderSequencias(doRio());
  assert.deepEqual(pedidos, [["claude-rio-2-2014", "claude-klaus-2019"]], "a do sorteado primeiro, e série não entra");
  assert.deepEqual(guardados.get("claude-rio-2-2014").sequencia.antes, [{ id: "claude-rio-2011", titulo: "Rio", ano: 2011 }]);
  assert.deepEqual(guardados.get("claude-klaus-2019").sequencia.antes, []);
  await nucleo.aprenderSequencias(doRio());
  assert.equal(pedidos.length, 1);
  estado.fonte = { sequencias: async () => Promise.reject(new ErroDaFonte("limite")) };
  nucleo.adicionar({ id: "claude-shrek-2-2004", titulo: "Shrek 2", tipo: "filme" });
  await nucleo.aprenderSequencias(estado.titulos.get("claude-shrek-2-2004"));
  assert.equal(guardados.get("claude-shrek-2-2004").sequencia, undefined, "sem resposta, continua por saber");
});

test("com o TMDB, o que vem antes é aprendido de um em um, vale por um mês, e a conta nova do app vale mais que a guardada", async () => {
  const pedidos = [];
  let fora = false;
  const antes = [{ id: "filme-1", tmdb: 1, titulo: "Matrix 1" }];
  estado.fonte = { automatica: true, sequenciasDesde: 0, detalhar: async (t) => ({ ...t, completo: true }), sequencias: async (titulos) => (pedidos.push(titulos.map((t) => t.tmdb)), fora ? new Map() : new Map([[titulos[0].id, { antes, deNovo: true }]])) };
  nucleo.marcarVisto({ ...duna, id: "filme-9", tmdb: 9, titulo: "O já visto" });
  nucleo.adicionar({ id: "manual-fita", tipo: "filme", titulo: "Fita do casamento" });
  nucleo.adicionar(duna);
  nucleo.adicionar(dark);
  await nucleo.aprenderAsDaLista();
  await nucleo.aprenderAsDaLista();
  assert.deepEqual(pedidos.map(String).sort(), ["438631", "70523"], "cada um numa pergunta, a série também, e só o que ela ainda quer ver");
  assert.deepEqual([guardados.get(dark.id).sequencia.antes, guardados.get(dark.id).sequencia.deNovo], [antes, true]);
  const daqui = (dias) => nucleo.faltaASequencia(estado.titulos.get(dark.id), Date.now() + dias * UM_DIA);
  assert.deepEqual([daqui(29), daqui(31)], [false, true]);
  estado.fonte.sequenciasDesde = Date.now() + 1;
  assert.equal(daqui(0), true, "o que foi guardado antes da conta nova é conferido de novo");

  // Sem internet, o primeiro sem resposta já diz tudo: os outros não são perguntados.
  [fora, pedidos.length] = [true, 0];
  await nucleo.aprenderAsDaLista();
  assert.equal(pedidos.length, 1);

  // De fora da lista, a resposta vem no título, e nada é guardado.
  const deFora = { ...duna, id: "filme-7", tmdb: 7, sequencia: undefined };
  assert.equal((await nucleo.comSequencia(deFora)).sequencia, undefined);
  fora = false;
  assert.deepEqual((await nucleo.comSequencia(deFora)).sequencia.antes, antes);
  assert.ok(!guardados.has("filme-7"));
});

test("a página de cada título nos streamings: só procura as que faltam, as da pessoa primeiro, e guarda as que achou", async () => {
  const pedidos = [];
  const achadas = { "claude-psicose-1960": { links: { netflix: "https://www.netflix.com/title/123456" } } };
  estado.ajustes.meus = ["netflix"];
  estado.fonte = { paginas: async (titulos) => (pedidos.push(titulos.map((t) => [t.titulo, t.em.map((s) => s.s)])), new Map(titulos.map((t) => [t.id, achadas[t.id] || {}]))) };
  const por = (id, titulo, ...servicos) => nucleo.adicionar({ id, titulo, tipo: "filme", ondeEm: 5, onde: em(...servicos) });
  por("claude-psicose-1960", "Psicose", "disney", "globoplay", "apple", "netflix");
  por("claude-duna-2021", "Duna", "hbomax");
  por("claude-fita-2001", "Fita", "looke");
  por("claude-1917-2019", "1917", "prime");
  await nucleo.acharPaginasDaLista();
  assert.deepEqual(pedidos.map((leva) => leva.sort()), [[["1917", ["prime"]], ["Psicose", ["netflix", "disney", "globoplay"]]]], "a de Duna já é conferida, e a do Looke ninguém sabe como é");
  const links = (id) => nucleo.comPaginas(estado.titulos.get(id)).onde.assinatura.map((s) => s.link || null);
  assert.deepEqual(links("claude-psicose-1960"), [null, null, null, "https://www.netflix.com/title/123456"]);
  assert.deepEqual(links("claude-duna-2021"), ["https://play.hbomax.com/movie/e7dc7b3a-a494-4ef1-8107-f4308aa6bbf7"]);
  assert.equal(guardados.get("claude-psicose-1960").onde.assinatura[3].link, "https://www.netflix.com/title/123456");
  assert.ok(guardados.get("claude-1917-2019").paginasEm, "a que não foi achada não é procurada em toda abertura");
  await nucleo.acharPaginasDaLista();
  assert.equal(pedidos.length, 1);

  // Quando o onde assistir muda, procura de novo, e a página do streaming que continua fica.
  const nova = nucleo.juntarFicha(estado.titulos.get("claude-psicose-1960"), { titulo: "Psicose", tipo: "filme", onde: em("netflix", "prime"), ondeEm: Date.now() + 1000 }, ["netflix"]);
  assert.deepEqual(nova.onde.assinatura.map((s) => s.link || null), ["https://www.netflix.com/title/123456", null]);
  assert.deepEqual(nucleo.ondeFaltaPagina(nova).map((s) => s.s), ["prime"]);
});

test("os links diretos: a chave nova manda procurar de novo o que ficou sem página, e o que falhou não conta como procurado", async () => {
  const pedidos = [];
  let falha = true;
  estado.fonte = { automatica: true, paginas: async (titulos, opcoes) => (pedidos.push([titulos.map((t) => t.titulo).sort(), titulos[0].em.length, opcoes]), new Map(titulos.map((t) => [t.id, opcoes.links && !falha
    ? { links: { prime: "https://www.primevideo.com/detail/0MENTIRAMENTIRAMENTIRA0001" }, faltou: false }
    : { links: {}, faltou: opcoes.links }]))) };
  // O canal assinado no Prime Video e o próprio Prime Video abrem a mesma página.
  const onde = { assinatura: [{ s: "netflix", nome: "Netflix" }, { s: "disney", nome: "Disney+" }, { s: "globoplay", nome: "Globoplay" }, { s: "prime", nome: "Prime Video" }, { s: "paramount", nome: "Paramount+", canal: "Prime Video" }] };
  nucleo.adicionar({ id: "claude-links-2001", titulo: "Fita", tipo: "filme", ondeEm: 5, onde });
  await nucleo.acharPaginasDaLista();
  assert.deepEqual(pedidos, [[["Fita"], 5, { links: false }]], "uma pergunta só traz todos: vai cada streaming do título");
  const semChave = guardados.get("claude-links-2001").paginasEm;
  assert.ok(semChave);

  nucleo.ligarLinks({ desde: semChave + 1, parados: null });
  await nucleo.acharPaginasDaLista();
  assert.deepEqual(pedidos.at(-1), [["Fita"], 5, { links: true }]);
  assert.equal(guardados.get("claude-links-2001").paginasEm, semChave, "sem resposta, continua por procurar");
  falha = false;
  await nucleo.acharPaginasDaLista();
  assert.equal(pedidos.length, 2, "mas não nesta abertura");
  nucleo.ligarLinks({ desde: semChave + 2, parados: null });
  await nucleo.acharPaginasDaLista();
  assert.equal(pedidos.length, 3);
  assert.deepEqual(guardados.get("claude-links-2001").onde.assinatura.filter((s) => s.link).map((s) => [s.nome, s.link]), ["Prime Video", "Paramount+"].map((nome) => [nome, "https://www.primevideo.com/detail/0MENTIRAMENTIRAMENTIRA0001"]));
  assert.ok(guardados.get("claude-links-2001").paginasEm >= semChave);
});

/* Decisão do Rafael: README.md, os lugares que o TMDB não conhece. */
test("os lugares grátis da API dos links entram no onde assistir de quem a pessoa quer ver, uma pergunta por título até vencer", async () => {
  const PLUTO = { s: "pluto", nome: "Pluto TV", link: "https://pluto.tv/br/movies/0123456789abcdef01234567/" };
  const pedidos = [];
  const ate = Date.now() + UM_DIA;
  estado.ajustes.meus = ["pluto"];
  estado.fonte = { automatica: true, paginas: async (titulos) => (pedidos.push(titulos.map((t) => [t.id, t.semGratis])), new Map(titulos.map((t) => [t.id, { links: {}, faltou: false, deGraca: [PLUTO], deGracaAte: ate, porStreaming: { pluto: { som: "dublado" } } }]))) };
  nucleo.ligarLinks({ desde: 1, parados: null });
  const ficha = { ...duna, id: "filme-598", tmdb: 598, titulo: "Cidade de Deus", completo: true, ondeEm: 5, paginasEm: 5, onde: em("looke") };
  nucleo.adicionar(ficha);
  nucleo.adicionar({ ...ficha, id: "filme-1", tmdb: 1, titulo: "Já com resposta", deGracaAte: ate });
  nucleo.adicionar({ ...ficha, id: "filme-2", tmdb: 2, titulo: "Sai no ano que vem", estreia: "2099-01-01" });
  nucleo.adicionar({ id: "manual-fita", titulo: "Fita", tipo: "filme" });
  await nucleo.acharPaginasDaLista();
  assert.deepEqual(pedidos, [[["filme-598", true]]]);
  const cidade = () => estado.titulos.get("filme-598");
  assert.deepEqual(ondeVer(cidade(), ["pluto"]), [PLUTO, { s: "looke", nome: "looke" }]);
  assert.deepEqual(filtrar(nucleo.lista(), { servico: "meus" }, ["pluto"]).map((t) => t.titulo), ["Cidade de Deus"]);
  assert.deepEqual(tituloConferido(JSON.parse(JSON.stringify(guardados.get("filme-598")))).deGraca, [PLUTO], "e voltam da guarda");
  assert.equal(cidade().chegou, undefined, "sempre esteve lá: não é novidade");
  assert.deepEqual(cidade().porStreaming, { pluto: { som: "dublado" } }, "com o que mais ela sabe de cada lugar");

  // O TMDB confere de novo: o lugar que ele não conhece fica; o que ele passa a conhecer segue a palavra dele, até para sair.
  const conferida = (antes, onde) => nucleo.juntarFicha(antes, { titulo: "Cidade de Deus", tipo: "filme", onde, ondeEm: 6 }, ["pluto"]);
  const nomes = (t) => ondeVer(t).map((s) => s.s);
  assert.deepEqual(nomes(conferida(cidade(), em("prime"))), ["prime", "pluto"]);
  assert.deepEqual(conferida(cidade(), em("prime")).porStreaming, { pluto: { som: "dublado" } });
  const conhecida = conferida(cidade(), { gratis: [{ s: "pluto", nome: "Pluto TV" }] });
  assert.deepEqual([nomes(conhecida), conhecida.onde.gratis[0].link, conhecida.chegou], [["pluto"], PLUTO.link, undefined]);
  assert.deepEqual(nomes(conferida(conhecida, em("prime"))), ["prime"]);

  nucleo.adicionar({ ...ficha, id: "filme-3", tmdb: 3, titulo: "Já venceu", deGracaAte: Date.now() - 1 });
  nucleo.ligarLinks({ desde: 1, parados: "cota" });
  await nucleo.acharPaginasDaLista();
  assert.equal(pedidos.length, 1, "com as perguntas do mês acabadas, nem tenta");
  nucleo.ligarLinks({ desde: 1, parados: null });
  await nucleo.acharPaginasDaLista();
  assert.deepEqual(pedidos.at(-1), [["filme-3", true]]);
  nucleo.adicionar({ ...ficha, id: "filme-4", tmdb: 4, titulo: "O TMDB já diz", onde: { gratis: [{ s: "pluto", nome: "Pluto TV" }] } });
  await nucleo.acharPaginasDaLista();
  assert.deepEqual([estado.titulos.get("filme-4").deGraca, estado.titulos.get("filme-4").onde.gratis[0].nome], [undefined, "Pluto TV"]);
});

/* Decisão do Rafael: README.md, os lugares que o TMDB não conhece. */
test("do título que o TMDB não acha no Brasil, ou só supõe pela estreia, vale a assinatura que a API dos links diz", async () => {
  const DISNEY = { s: "disney", nome: "Disney+", link: "https://www.disneyplus.com/pt-br/browse/entity-11111111-2222-3333-4444-555555555555" };
  estado.ajustes.meus = [];
  estado.fonte = { automatica: true, paginas: async (titulos) => new Map(titulos.map((t) => [t.id, { links: { disney: DISNEY.link }, faltou: false, deGraca: [], naAssinatura: [DISNEY], deGracaAte: Date.now() + UM_DIA }])) };
  nucleo.ligarLinks({ desde: 1, parados: null });
  const ficha = { ...duna, completo: true, ondeEm: 5, paginasEm: 5 };
  const naEstreia = { ...em("hbomax"), pelaEstreia: true };
  const casos = { 11: em(), 12: naEstreia, 13: em("netflix"), 14: { aluguel: [{ s: "prime", nome: "Prime Video" }] }, 15: undefined };
  for (const [tmdb, onde] of Object.entries(casos)) nucleo.adicionar({ ...ficha, id: `filme-${tmdb}`, tmdb: Number(tmdb), titulo: `Filme ${tmdb}`, onde });
  await nucleo.acharPaginasDaLista();
  const daLista = (tmdb) => estado.titulos.get(`filme-${tmdb}`);
  const lugares = (t) => [ondeVer(t).map((s) => s.s).join(), Boolean(t.onde?.pelaEstreia)];
  assert.deepEqual(Object.keys(casos).map((tmdb) => lugares(daLista(tmdb))), [["disney", false], ["disney", false], ["netflix", false], ["", false], ["disney", false]]);
  assert.deepEqual(ondeVer(daLista(11)), [DISNEY], "com a página dele");
  assert.deepEqual(tituloConferido(JSON.parse(JSON.stringify(guardados.get("filme-11")))).naAssinatura, [DISNEY], "e volta da guarda");

  // A conferência do dia: o TMDB segue calado, volta a supor, e um dia ele sabe.
  const conferida = (antes, onde) => nucleo.juntarFicha(antes, { titulo: "Filme", tipo: "filme", onde, ondeEm: 6 }, ["disney"]);
  assert.deepEqual([em(), naEstreia, em("netflix")].map((onde) => lugares(conferida(daLista(11), onde))), [["disney", false], ["disney", false], ["netflix", false]]);
  const conhecida = conferida(daLista(11), em("disney"));
  assert.deepEqual([conhecida.onde.assinatura[0].link, conhecida.naAssinatura, conhecida.chegou], [DISNEY.link, [], undefined], "o TMDB só confirmou: não é novidade");
  assert.deepEqual(lugares(conferida(conhecida, em())), ["", false], "o TMDB sabia dele e agora não acha: saiu");
});

test("sem resposta na procura das páginas, nada é guardado, e a mesma procura não se repete nesta abertura", async () => {
  let vezes = 0;
  estado.fonte = { paginas: async () => Promise.reject(new ErroDaFonte("limite", vezes++)) };
  for (let i = 0; i < 12; i++) nucleo.adicionar({ id: `claude-x-${i}`, titulo: `X ${i}`, tipo: "filme", ondeEm: 5, onde: em("netflix") });
  await nucleo.acharPaginasDaLista();
  assert.equal(vezes, 1, "o limite acabou: a segunda leva nem é pedida");
  assert.equal(guardados.get("claude-x-11").paginasEm, undefined);
  assert.ok(!nucleo.procurandoPagina({ id: "claude-x-11" }));
});

test("o título que entrou na lista antes de se saber onde está: a busca diz quando acha, ou o app pergunta depois", async () => {
  const semOnde = (id, titulo) => ({ id, titulo, tipo: "filme", ano: 2020 });
  const perguntas = [];
  const lugares = { "claude-b": em("netflix"), "claude-c": em() };
  estado.fonte = { ondeEstao: async (titulos) => {
    perguntas.push(titulos.map((t) => t.id));
    assert.ok(titulos.every(nucleo.vendoOnde), "a caixinha diz que está procurando");
    if (perguntas.length === 1) nucleo.adicionar(semOnde("claude-e", "E"));
    return new Map(titulos.filter((t) => lugares[t.id]).map((t) => [t.id, { onde: lugares[t.id], ondeEm: 7, completo: true }]));
  } };
  for (const letra of ["a", "b", "c", "d"]) nucleo.adicionar(semOnde(`claude-${letra}`, letra.toUpperCase()));
  nucleo.adicionar({ ...semOnde("manual-fita", "Fita") });
  nucleo.marcarVisto(semOnde("claude-v", "V"));

  const busca = {};
  nucleo.procurarNaLupa(busca, [semOnde("claude-a", "A"), duna]);
  assert.deepEqual(["claude-a", duna.id].map((id) => nucleo.vendoOnde({ id })), [true, false]);
  nucleo.saberOnde({ ...semOnde("claude-a", "A"), onde: em("hbomax"), ondeEm: 6 });
  nucleo.saberOnde(duna);
  nucleo.procurarNaLupa(busca, null);
  assert.ok(!nucleo.vendoOnde({ id: "claude-a" }));
  assert.deepEqual([guardados.get("claude-a").onde.assinatura[0].s, guardados.has(duna.id)], ["hbomax", false], "a busca não põe ninguém na lista");
  nucleo.saberOnde({ ...semOnde("claude-a", "A"), onde: em("mubi") });
  assert.equal(guardados.get("claude-a").onde.assinatura[0].s, "hbomax", "o que já se sabe fica");

  await nucleo.acharOndeDaLista();
  assert.deepEqual(perguntas.map((p) => p.sort()), [["claude-b", "claude-c", "claude-d"], ["claude-e"]], "sem o cadastrado à mão, o já visto e o que já tem onde");
  assert.deepEqual([guardados.get("claude-b").onde.assinatura[0].s, guardados.get("claude-b").completo, Boolean(guardados.get("claude-c").onde)], ["netflix", true, true]);
  assert.ok(!guardados.get("claude-d").onde && guardados.get("claude-d").perguntadoEm, "o que ninguém achou não é perguntado em toda abertura");
  await nucleo.acharOndeDaLista();
  assert.equal(perguntas.length, 2);
  await nucleo.acharOndeDaLista(Date.now() + 4 * UM_DIA);
  assert.deepEqual(perguntas.at(-1).sort(), ["claude-d", "claude-e"], "dias depois, pergunta de novo");

  estado.fonte = { ondeEstao: async () => Promise.reject(new ErroDaFonte("limite")) };
  nucleo.adicionar(semOnde("claude-f", "F"));
  await nucleo.acharOndeDaLista();
  assert.equal(guardados.get("claude-f").perguntadoEm, undefined, "sem resposta, continua por perguntar");
  assert.ok(!nucleo.vendoOnde({ id: "claude-f" }));
});

test("o que é guardado só leva campos conhecidos e conferidos", () => {
  assert.equal(tituloConferido(null), null);
  assert.equal(tituloConferido({ id: "filme-1" }), null);
  assert.equal(tituloConferido({ id: "../fora", titulo: "X" }), null);
  const t = tituloConferido({ ...duna, poster: "https://ruim.exemplo/x.jpg", trailer: "abc\"><b", votos: 9, onde: { assinatura: [{ s: "netflix", nome: "Netflix", logo: "/ok.jpg", link: "https://www.netflix.com/br/title/70136120?x=1" }, { s: "prime", nome: "Prime Video", link: "https://ruim.exemplo/detail/x" }, "x"], link: "javascript:alert(1)" } });
  assert.deepEqual(t.onde, { assinatura: [{ s: "netflix", nome: "Netflix", logo: "/ok.jpg", link: "https://www.netflix.com/title/70136120" }, { s: "prime", nome: "Prime Video" }] });
  for (const campo of ["poster", "trailer", "votos"]) assert.ok(!(campo in t), campo);
});

test("a sequência guardada: ausente é não saber, vazia é não haver nada antes, e o torto não entra", () => {
  const de = (sequencia) => tituloConferido({ ...duna, sequencia }).sequencia;
  assert.equal(de(undefined), undefined);
  assert.equal(de({ antes: "x" }), undefined);
  assert.deepEqual(de({ antes: [] }), { antes: [] });
  assert.deepEqual(de({ antes: [{ id: "filme-1", tmdb: 1, titulo: "Um", ano: 1999, poster: "/um.jpg", nota: 9 }, { titulo: "Sem id" }, null] }), { antes: [{ id: "filme-1", tmdb: 1, titulo: "Um", ano: 1999, poster: "/um.jpg" }] });
  const serie = { id: "serie-7", tmdb: 7, tipo: "serie", titulo: "Esferas", ate: { temporada: 2, episodio: 9 }, em: ["hbomax", "x-oldflix"], semOnde: true };
  assert.deepEqual(de({ antes: [serie], em: 5 }), { antes: [serie], em: 5 });
  const daLista = [{ id: "filme-1" }, { id: "serie-7", ate: serie.ate }];
  assert.deepEqual(de({ antes: daLista, em: 5 }), { antes: daLista, em: 5 }, "na guarda da nuvem, quem também está na lista é só um número");
  assert.deepEqual([de({ antes: [serie], deNovo: true }).deNovo, de({ antes: [serie], deNovo: "sim" }).deNovo], [true, undefined]);
  assert.deepEqual(de({ antes: [{ ...serie, tipo: "outro", ate: { temporada: 0, episodio: 9 }, em: ["<b>", 7], semOnde: "sim" }], em: "ontem" }), { antes: [{ id: "serie-7", tmdb: 7, titulo: "Esferas" }] });
  assert.equal(de({ antes: Array(150).fill(serie) }).antes.length, 100);
});

test("os formatos dos textos curtos", () => {
  assert.deepEqual([45, 60, 125, 155, 0].map(duracao), ["45 min", "1h", "2h05", "2h35", ""]);
  assert.equal(linhaCurta(duna), "2021 · Filme · 2h35");
  assert.deepEqual([5, 39, 40, null].map((minutos) => linhaCurta({ tipo: "filme", ano: 2012, duracao: minutos })), ["2012 · Curta · 5 min", "2012 · Curta · 39 min", "2012 · Filme · 40 min", "2012 · Filme"]);
  assert.equal(linhaCurta({ tipo: "serie", ano: 2019, temporadas: 1 }), "2019 · Série · 1 temporada");
  assert.equal(idDoNome("claude", "Ação & Reação!", 2020), "claude-acao-reacao-2020");
  assert.match(idDoNome("claude", "기생충", null), /^claude-\w+$/);
});
