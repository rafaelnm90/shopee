/** O sorteio automático, pelo lado do app: que séries entram, por que as outras ficam de fora e a fila. O do servidor: mistura.test.mjs. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { setTimeout as esperar } from "node:timers/promises";
import { ErroDaFonte } from "../publico/js/base.js";
import { ABREM_NA_TV, MAIS_SERIES, comoEntra, escolherSeries, montarMistura, nestaMistura, pedirOsTempos, podeEntrar, podemPassar, podemSair, sortearFila } from "../publico/js/mistura.js";
import { estado } from "../publico/js/nucleo.js";
import { servicoDa } from "../servidor/tv.js";

const UM_MINUTO = 60_000;
const HBO = { s: "hbomax", nome: "HBO Max" };
const NETFLIX = { s: "netflix", nome: "Netflix" };
const DISNEY = { s: "disney", nome: "Disney+" };
const MERCADO = { s: "mercadoplay", nome: "Mercado Play" };
const serie = (n, titulo, porTemporada, lugares, mais) => ({ id: `serie-${n}`, tmdb: n, tipo: "serie", titulo, duracao: 22, porTemporada, estado: "quero", onde: { assinatura: lugares }, ...mais });
const rick = serie(60625, "Rick and Morty", [[1, 3], [2, 2]], [HBO]);
const bojack = serie(61222, "BoJack Horseman", [[1, 4]], [NETFLIX]);
const bobs = serie(32726, "Bob's Burgers", [[1, 2]], [DISNEY]);

/** Os endereços de uma série que está inteira no streaming `s`, menos os episódios que o `falta` diz. */
const em = (s, falta = () => false) => (e) => (falta(e) ? [] : [{ s, link: `https://${s}.exemplo/${e.temporada}/${e.episodio}`, video: null, deGraca: false }]);
const quais = (episodios) => episodios.map(({ temporada, episodio }) => `T${temporada} E${episodio}`).join(", ");
/** Como cada uma fica, do jeito que a tela faz: só pergunta aos links pela que ainda pode entrar. */
const comoFica = async (t, opcoes) => nestaMistura(t, opcoes) || nestaMistura(t, { ...opcoes, resposta: await comoEntra(t) });
const entram = (...titulos) => Promise.all(titulos.map((t) => comoFica(t)));
const aoAcaso = (...titulos) => Promise.all(titulos.map((t) => comoFica(t, { aoAcaso: true })));
const nomes = (fila) => fila.map((e) => e.nome);

beforeEach(() => {
  estado.titulos = new Map();
  estado.ajustes = { meus: ["hbomax", "netflix"], nomes: {} };
  estado.fonte = { enderecosDosEpisodios: async (t) => em(t.onde.assinatura[0].s) };
});

test("todo streaming em que a fila manda a TV entrar, o servidor reconhece na tela dela", () => {
  const naGoogleTv = ["com.netflix.ninja", "com.amazon.amazonvideo.livingroom", "com.wbd.stream", "com.disney.disneyplus", "com.globo.globotv", "com.apple.atve.androidtv.appletv",
    "com.cbs.ott", "com.crunchyroll.crunchyroid", "com.mubi", "tv.pluto.android"];
  assert.deepEqual(naGoogleTv.map((app) => servicoDa({ app, nome: "" })), ABREM_NA_TV);
});

test("a série passa do próximo dela em diante, sem o que a pessoa já viu, sem o que falta no streaming, e para na temporada que ele não tem", () => {
  assert.equal(quais(podemPassar(rick, em("hbomax"))), "T1 E1, T1 E2, T1 E3, T2 E1, T2 E2");
  assert.equal(quais(podemPassar({ ...rick, vistos: { 1: "1-2" } }, em("hbomax"))), "T1 E3, T2 E1, T2 E2");
  assert.equal(quais(podemPassar({ ...rick, vistos: { 1: "1,3" } }, em("hbomax"))), "T2 E1, T2 E2", "o que ela pulou continua pulado");
  assert.equal(quais(podemPassar({ ...rick, vistos: { 1: "2", 2: "1-2" } }, em("hbomax"))), "T1 E1, T1 E3", "sem nada adiante, é a vez dele");
  assert.equal(quais(podemPassar(rick, em("hbomax", ({ temporada, episodio }) => temporada === 1 && episodio === 2))), "T1 E1, T1 E3, T2 E1, T2 E2");
  const longa = { ...rick, porTemporada: [[1, 2], [2, 2], [3, 2]] };
  assert.equal(quais(podemPassar(longa, em("hbomax", ({ temporada }) => temporada === 2))), "T1 E1, T1 E2", "a história não pula uma temporada");
  const semAPrimeira = em("hbomax", ({ temporada }) => temporada === 1);
  assert.equal(quais(podemPassar(rick, semAPrimeira)), "");
  assert.equal(quais(podemPassar({ ...rick, vistos: { 1: "1-3" } }, semAPrimeira)), "T2 E1, T2 E2", "a que ela já viu não faz falta");
});

test("cada episódio abre num streaming da pessoa que a TV abre: antes o sem intervalos, e o que já abre tocando", () => {
  const lugar = (s, deGraca, video) => ({ s, link: `https://${s}.exemplo/pagina`, video: video ? `https://${s}.exemplo/tocar` : null, deGraca });
  const em4 = () => [lugar("pluto", true, true), lugar("netflix", false, false), lugar("hbomax", false, true), lugar("mercadoplay", false, true)];
  const abreEm = (...meus) => {
    estado.ajustes.meus = meus;
    return podemPassar(bojack, em4)[0]?.lugar.s;
  };
  assert.equal(abreEm("pluto", "netflix", "hbomax", "mercadoplay"), "hbomax");
  assert.equal(abreEm("pluto", "netflix"), "netflix");
  assert.equal(abreEm("pluto", "mercadoplay"), "pluto");
  assert.equal(abreEm("mercadoplay"), undefined);
  assert.equal(abreEm(), "hbomax", "quem não disse o que assina pode ter qualquer um");
});

test("a série que fica de fora diz por quê, e só pergunta aos links quando ainda pode entrar", async () => {
  let pedidos = 0;
  const fora = async (t, responder = () => em(t.onde.assinatura[0].s)) => {
    estado.fonte = { enderecosDosEpisodios: async () => (pedidos++, responder()) };
    const { porque, nosAjustes, episodios } = await comoFica(t);
    assert.equal(episodios, undefined);
    return [porque, Boolean(nosAjustes)];
  };
  assert.deepEqual(await fora({ ...rick, porTemporada: null }), ["Ainda não tem episódio para ver.", false]);
  assert.deepEqual(await fora({ ...rick, vistos: { 1: "1-3", 2: "1-2" } }), ["Você já viu tudo o que saiu.", false]);
  assert.deepEqual(await fora({ ...rick, onde: { assinatura: [], aluguel: [{ s: "apple", nome: "Apple TV" }] } }), ["Não está em nenhum streaming do Brasil agora.", false]);
  assert.deepEqual(await fora(bobs), ["Está no Disney+, que você não acendeu nos seus streamings.", true]);
  assert.deepEqual(await fora({ ...bobs, onde: { assinatura: [DISNEY, { s: "prime", nome: "Prime Video" }, { s: "globoplay", nome: "Globoplay" }] } }), ["Está no Disney+, no Prime Video e no Globoplay, que você não acendeu nos seus streamings.", true]);
  assert.deepEqual(await fora({ ...rick, tmdb: null }), ["Não sei o endereço dos episódios dela.", false]);
  const nosDois = { ...rick, onde: { assinatura: [HBO, MERCADO] } };
  estado.ajustes.meus = ["mercadoplay"];
  assert.deepEqual(await fora(nosDois), ["Só está no Mercado Play, que ainda não sei abrir na TV.", false]);
  assert.equal(pedidos, 0, "a cota dos links é para as que podem entrar");

  estado.ajustes.meus = ["hbomax"];
  const falha = (motivo) => () => { throw new ErroDaFonte(motivo); };
  assert.deepEqual(await fora({ ...rick, vistos: { 1: "1" } }, () => em("netflix")), ["Não achei T1 E2 nos seus streamings.", false]);
  assert.deepEqual(await fora(rick, falha("cota")), ["As consultas grátis do mês aos links acabaram. Elas voltam sozinhas.", false]);
  assert.deepEqual(await fora(rick, falha("chave")), ["Falta a chave dos links diretos, que é quem diz o endereço dos episódios.", true]);
  assert.deepEqual(await fora(rick, falha("rede")), ["Não consegui perguntar onde estão os episódios. Tente de novo.", false]);
  assert.equal(pedidos, 4);
  estado.fonte = { enderecosDosEpisodios: async () => em("hbomax") };
  estado.ajustes.meus = ["hbomax", "mercadoplay"];
  assert.equal(quais((await comoFica(nosDois)).episodios).split(", ").length, 5, "basta um que a TV abra");
});

/* Decisões do Rafael: README.md, a ordem das franquias e o Sorteio automático na TV. */
test("na ordem, a série espera a que vem antes dela na franquia; ao acaso, ou já começada, não espera ninguém", async () => {
  const antes = [{ id: rick.id, titulo: rick.titulo, tipo: "serie", ano: 2013 }, { id: "filme-9", titulo: "Rick and Morty: O Filme", tipo: "filme", ano: 2020 }];
  const depois = serie(9, "Rick and Morty: Vindicators", [[1, 3]], [HBO], { sequencia: { antes } });
  const porque = async (t, opcoes) => (await comoFica(t, opcoes)).porque;
  const naLista = (...titulos) => (estado.titulos = new Map(titulos.map((t) => [t.id, t])));
  naLista(rick, depois);
  assert.equal(await porque(depois), "Antes dela vem Rick and Morty, que você ainda não viu.");
  assert.equal(await porque(depois, { aoAcaso: true }), undefined);
  assert.equal(await porque({ ...depois, vistos: { 1: "1" } }), undefined);
  assert.equal(await porque({ ...depois, foraDeOrdem: true }), undefined, "ela já disse que não quer esperar");
  naLista({ ...rick, estado: "visto" }, depois);
  assert.equal(await porque(depois), undefined, "o filme não está na lista");
  naLista({ ...rick, onde: { assinatura: [DISNEY] } }, depois);
  assert.equal(await porque(depois), undefined, "a de antes ela não tem como ver");
});

test("da lista inteira entra um punhado de séries ao acaso, só das que podem; sendo poucas, vão todas, com o porquê das que não entram", () => {
  const muitas = Array.from({ length: 40 }, (_, i) => serie(100 + i, `Série ${i}`, [[1, 5]], [HBO]));
  const { series, de } = escolherSeries([...muitas, bobs]);
  assert.deepEqual([series.length, de, new Set(series).size], [MAIS_SERIES, 40, MAIS_SERIES]);
  assert.ok(!series.includes(bobs), "a que não pode não toma o lugar de outra");
  assert.ok(new Set(Array.from({ length: 8 }, () => escolherSeries(muitas).series.map((t) => t.id).join())).size > 1, "ao acaso");
  assert.deepEqual(escolherSeries([bobs, rick, bojack]), { series: [bobs, rick, bojack], de: 0 });
});

test("a fila começa pela série que ela sorteou, e a seguinte já é outra", async () => {
  for (let vez = 0; vez < 20; vez++) {
    const fila = sortearFila(await entram(rick, bojack, serie(3, "Série 3", [[1, 9]], [HBO])), { primeira: bojack.id });
    assert.equal(fila[0].nome, "BoJack Horseman T1 E1");
    assert.notEqual(fila[1].id, bojack.id);
    assert.equal(new Set(fila.slice(0, 3).map((e) => e.id)).size, 3, "ela só volta depois de todas passarem");
  }
  assert.equal(sortearFila(await entram(rick), { primeira: bojack.id })[0].id, rick.id, "a que ela apagou, ou que não pode passar, não segura as outras");
  // Ao acaso, é o episódio que saiu que abre; na ordem, o próximo dela.
  const primeiro = { temporada: 2, episodio: 1, solto: true };
  const abre = async (aoAcaso) => sortearFila([await comoFica(rick, { aoAcaso, primeiro })], { primeira: rick.id }).map((e) => e.nome);
  const osCinco = await abre(true);
  assert.deepEqual([osCinco[0], osCinco.length, new Set(osCinco).size], ["Rick and Morty T2 E1", 5, 5]);
  assert.equal((await abre(false))[0], "Rick and Morty T1 E1");
  const semEla = em("hbomax", ({ temporada }) => temporada === 2);
  estado.fonte = { enderecosDosEpisodios: async () => semEla };
  assert.match((await abre(true))[0], /T1 E\d$/, "o que a TV não abre dá lugar a outro dela");
});

/* Decisão do Rafael: README.md, o episódio aleatório. */
test("nos episódios aleatórios, cada série dá qualquer um que a pessoa ainda não viu e que a TV abre, de qualquer temporada", async () => {
  const vista = { ...rick, vistos: { 1: "1-2" } };
  const semA2 = em("hbomax", ({ temporada, episodio }) => temporada === 2 && episodio === 1);
  const saem = podemSair(vista, semA2);
  assert.deepEqual([quais(saem).split(", ").sort(), quais(saem.filter((e) => e.solto))], [["T1 E3", "T2 E2"], "T2 E2"], "o próximo dela não é solto");
  const longa = serie(1, "Série 1", [[1, 20], [2, 20]], [HBO]);
  const ordens = new Set(Array.from({ length: 10 }, () => quais(podemSair(longa, em("hbomax")))));
  assert.ok(ordens.size > 1 && ![...ordens].includes(quais(podemPassar(longa, em("hbomax")))), "embaralhados");

  // Na ordem, a série para na temporada que o streaming não tem; ao acaso, ela entra com as outras.
  estado.fonte = { enderecosDosEpisodios: async () => em("hbomax", ({ temporada }) => temporada === 1) };
  const resposta = await comoEntra(rick);
  assert.equal(nestaMistura(rick, { resposta }).porque, "Não achei T1 E1 nos seus streamings.");
  assert.equal(quais(nestaMistura(rick, { resposta, aoAcaso: true }).episodios).split(", ").sort().join(), "T2 E1,T2 E2");
  estado.fonte = { enderecosDosEpisodios: async () => em("netflix") };
  estado.ajustes.meus = ["hbomax"];
  const [semNenhum, semStreaming] = await aoAcaso(rick, bobs);
  assert.equal(semNenhum.porque, "Não achei nenhum episódio dela nos seus streamings.");
  assert.equal(semStreaming.porque, "Está no Disney+, que você não acendeu nos seus streamings.", "o motivo de não entrar é o mesmo");
});

test("a fila de episódios aleatórios diz ao servidor que cada um é solto, e não repete nenhum", async () => {
  const fila = sortearFila(await aoAcaso(rick, bojack));
  assert.deepEqual([fila.length, new Set(nomes(fila)).size, nomes(fila.filter((e) => !e.solto)).length], [9, 9, 2], "só o próximo de cada uma não é solto");
  estado.fonte = { enderecosDosEpisodios: async () => em("hbomax", ({ episodio }) => episodio === 1) };
  const [primeiro] = sortearFila(await aoAcaso(serie(7, "Um só", [[1, 2]], [HBO])));
  assert.deepEqual(primeiro, { id: "serie-7", temporada: 1, episodio: 2, solto: true, ms: 22 * UM_MINUTO, nome: "Um só T1 E2", servico: { s: "hbomax", nome: "HBO Max" }, link: "https://hbomax.exemplo/1/2", video: null });
});

test("a fila reveza as séries, cada uma na ordem dela, até acabarem os episódios", async () => {
  assert.deepEqual(nomes(sortearFila(await entram(rick, bojack), { sorte: () => 0 })), [
    "Rick and Morty T1 E1", "BoJack Horseman T1 E1", "Rick and Morty T1 E2", "BoJack Horseman T1 E2", "Rick and Morty T1 E3", "BoJack Horseman T1 E3",
    "Rick and Morty T2 E1", "BoJack Horseman T1 E4", "Rick and Morty T2 E2",
  ]);
  const de = (n, quantos) => serie(n, `Série ${n}`, [[1, quantos]], [HBO]);
  const muitas = await entram(de(1, 12), de(2, 12), de(3, 12));
  for (let vez = 0; vez < 30; vez++) {
    // No fim da fila, pode só restar uma.
    const ids = sortearFila(muitas).slice(0, 24).map((e) => e.id);
    assert.ok(ids.every((id, i) => id !== ids[i - 1]), `a mesma série duas vezes seguidas: ${ids}`);
  }
  assert.ok(new Set(Array.from({ length: 20 }, () => sortearFila(muitas)[0].id)).size > 1, "nem sempre começa pela mesma");
  assert.deepEqual(nomes(sortearFila(await entram(bojack))), [1, 2, 3, 4].map((n) => `BoJack Horseman T1 E${n}`), "uma série só passa na ordem");
  assert.equal(quais(muitas[0].episodios).split(", ").length, 12, "sortear não gasta os episódios: dá para começar outra");
});

test("cada episódio vai na fila do jeito que o servidor o recebe", async () => {
  const [primeiro] = sortearFila(await entram(bojack));
  assert.deepEqual(primeiro, { id: "serie-61222", temporada: 1, episodio: 1, ms: 22 * UM_MINUTO, nome: "BoJack Horseman T1 E1", servico: { s: "netflix", nome: "Netflix" }, link: "https://netflix.exemplo/1/1", video: null });
});

test("a fila para em 40 episódios ou em doze horas, o que vier primeiro", async () => {
  const longa = (duracao) => ({ ...rick, duracao, porTemporada: [[1, 100]] });
  assert.equal(sortearFila(await entram(longa(11))).length, 40);
  const fila = sortearFila(await entram(longa(50)));
  assert.equal(fila.length, 15);
  assert.equal(fila.reduce((soma, { ms }) => soma + ms, 0), 750 * UM_MINUTO);
});

test("o tempo de cada um é o do episódio, com os intervalos de onde ele é de graça, e se pede antes do toque", async () => {
  const pedidas = [];
  estado.fonte.temporada = async (t, qual) => (pedidas.push(`${t.titulo} T${qual}`), Array.from({ length: 30 }, (_, i) => ({ minutos: 30 + i })));
  const longa = (n) => serie(n, `Série ${n}`, [[1, 8], [2, 30], [3, 30]], [HBO]);
  const uma = await entram(longa(101));
  const sem = sortearFila(uma).map((e) => e.ms / UM_MINUTO);
  assert.equal(sem[0], 22, "sem saber o tempo dele, vale o da série");
  assert.ok(sortearFila(uma).every((e) => !("semIntervalos" in e)), "na assinatura, não há comerciais");
  pedirOsTempos(uma);
  await esperar(0);
  assert.deepEqual(new Set(pedidas), new Set(["Série 101 T1", "Série 101 T2", "Série 101 T3"]));
  assert.deepEqual(sortearFila(uma).slice(0, 2).map((e) => e.ms / UM_MINUTO), [30, 31]);
  pedidas.length = 0;
  pedirOsTempos(await entram(longa(102), longa(103)));
  assert.deepEqual(pedidas, ["Série 102 T1", "Série 102 T2", "Série 103 T1", "Série 103 T2"], "só das temporadas que cabem na fila");

  estado.ajustes.meus = ["pluto"];
  estado.fonte = { enderecosDosEpisodios: async () => () => [{ s: "pluto", link: "https://pluto.exemplo/1", video: null, deGraca: true }] };
  const [deGraca] = sortearFila(await entram({ ...rick, duracao: 20, onde: { gratis: [{ s: "pluto", nome: "Pluto TV" }] } }));
  assert.deepEqual([deGraca.ms, deGraca.semIntervalos], [23 * UM_MINUTO, 20 * UM_MINUTO], "a TV que diz o ponto não conta os comerciais");
});

/* Decisão do Rafael: README.md, a chave do Sorteio automático na TV. */

/** Põe as séries na lista e responde por cada uma quando o teste mandar: `chegar(id, abre)`, ou com um erro no lugar do `abre`. */
function aosPoucos(...titulos) {
  estado.titulos = new Map(titulos.map((t) => [t.id, t]));
  const esperam = new Map();
  const perguntadas = [];
  estado.fonte = { enderecosDosEpisodios: (t) => (perguntadas.push(t.id), new Promise((chegou, falhou) => esperam.set(t.id, { chegou, falhou }))) };
  const chegar = async (id, abre) => {
    const { chegou, falhou } = esperam.get(id);
    (abre instanceof Error ? falhou : chegou)(abre);
    await esperar(0);
  };
  return { perguntadas, chegar };
}

test("no sorteio automático sai quem ainda pode entrar: a série que não está nos streamings, a que os links não têm e a que ela apagou, não", async () => {
  const pingu = serie(2085, "Pingu", [[1, 26]], [HBO]);
  const filme = { id: "filme-1", tipo: "filme", titulo: "Duna", estado: "quero", onde: { assinatura: [HBO] } };
  const { perguntadas, chegar } = aosPoucos(rick, bojack, bobs, pingu);
  assert.deepEqual([rick, bobs, filme].map((t) => podeEntrar(t)), [true, false, false]);
  const mistura = montarMistura([rick, bojack, bobs, pingu]);
  const saem = () => [rick, bojack, bobs, pingu].filter(mistura.podeSair).map((t) => t.titulo);
  assert.deepEqual(saem(), ["Rick and Morty", "BoJack Horseman", "Pingu"], "de quem ainda não se sabe, ela pode sair");
  // Só se pergunta pela que saiu, e uma vez só.
  const duas = Promise.all([mistura.perguntar(rick), mistura.perguntar(rick)]);
  await chegar(rick.id, em("disney"));
  assert.deepEqual((await duas).map(({ porque }) => porque), Array(2).fill("Não achei T1 E1 nos seus streamings."));
  assert.deepEqual([perguntadas, saem()], [[rick.id], ["BoJack Horseman", "Pingu"]]);
  mistura.apagar(pingu, true);
  assert.deepEqual([mistura.apagada(pingu), saem()], [true, ["BoJack Horseman"]]);
  mistura.apagar(pingu, false);
  // A resposta que não veio não diz nada dela: pode vir na próxima vez.
  const semRede = mistura.perguntar(bojack);
  await chegar(bojack.id, new ErroDaFonte("rede"));
  assert.deepEqual([(await semRede).falhou, saem()], [true, ["BoJack Horseman", "Pingu"]]);
  // Quem adianta as perguntas não insiste com ela: a pessoa é que tenta de novo.
  mistura.adiantar();
  assert.deepEqual(perguntadas, [rick.id, bojack.id, pingu.id]);
  const deNovo = mistura.perguntar(bojack);
  await chegar(bojack.id, em("netflix"));
  assert.equal(quais((await deNovo).episodios), "T1 E1, T1 E2, T1 E3, T1 E4");
  await mistura.perguntar(bojack);
  assert.deepEqual(perguntadas, [rick.id, bojack.id, pingu.id, bojack.id]);
  // O que ela viu depois de a resposta chegar não passa de novo.
  estado.titulos.set(bojack.id, { ...bojack, vistos: { 1: "1-3" } });
  assert.equal(quais(mistura.comoFica(estado.titulos.get(bojack.id)).episodios), "T1 E4");
});

test("a fila do sorteio automático começa pela que saiu, espera pouco por quem demora, e já foi perguntada antes do toque", async (ctx) => {
  ctx.mock.timers.enable({ apis: ["setTimeout", "Date"], now: Date.now() });
  const passar = async (ms) => {
    for (let i = 0; i < ms; i += 100) {
      ctx.mock.timers.tick(100);
      for (let j = 0; j < 8; j++) await null;
    }
  };
  const de = (n) => serie(n, `Série ${n}`, [[1, 2]], [HBO]);
  const quatro = [1, 2, 3, 4].map(de);
  const perguntadas = [];
  const respondem = new Map();
  estado.titulos = new Map(quatro.map((t) => [t.id, t]));
  const semDemora = async () => [{ minutos: 22 }, { minutos: 23 }];
  estado.fonte = { enderecosDosEpisodios: (t) => (perguntadas.push(t.id), respondem.get(t.id) || new Promise(() => {})), temporada: () => new Promise(() => {}) };
  for (const t of quatro.slice(0, 2)) respondem.set(t.id, Promise.resolve(em("hbomax")));
  const mistura = montarMistura(quatro);
  mistura.comecarPor(quatro[1]);
  assert.equal(mistura.series()[0], quatro[1]);
  mistura.adiantar();
  mistura.adiantar();
  await passar(100);
  assert.deepEqual(perguntadas, [2, 1, 3, 4].map((n) => `serie-${n}`), "cada uma uma vez só");

  // Duas já podem passar, e ainda é pouco: ela espera pela terceira, mas não pela última, que não responde.
  let fila = null;
  mistura.fila().then((pronta) => (fila = pronta));
  await passar(9000);
  assert.equal(fila, null);
  let terceira;
  respondem.set("serie-3", new Promise((chegou) => (terceira = chegou)));
  const outra = montarMistura(quatro);
  outra.comecarPor(quatro[2]);
  outra.fila().then((pronta) => (fila = pronta));
  await passar(1000);
  terceira(em("hbomax"));
  await passar(4000);
  assert.equal(fila, null, "por pouco tempo, todas ainda podem entrar");
  await passar(4000);
  assert.deepEqual([fila[0].nome, new Set(fila.map(({ id }) => id))], ["Série 3 T1 E1", new Set(["serie-3", "serie-1", "serie-2"])], "nem o tempo dos episódios segura a fila");

  // Com a resposta de todas e o tempo de cada episódio, ela sai na hora.
  fila = null;
  estado.fonte.temporada = semDemora;
  const novas = [5, 6].map(de);
  for (const t of novas) {
    estado.titulos.set(t.id, t);
    respondem.set(t.id, Promise.resolve(em("hbomax")));
  }
  const prontas = montarMistura(novas);
  prontas.comecarPor(novas[0]);
  prontas.adiantar();
  await passar(100);
  prontas.fila().then((pronta) => (fila = pronta));
  await passar(0);
  for (let i = 0; i < 20; i++) await null;
  assert.deepEqual([fila.length, fila[0].nome, fila[0].ms], [4, "Série 5 T1 E1", 22 * UM_MINUTO]);
  // Sem o tempo ainda, ela o espera um pouco. A que a pessoa apagou não vai.
  const [setima, oitava] = [7, 8].map(de);
  for (const t of [setima, oitava]) {
    estado.titulos.set(t.id, t);
    respondem.set(t.id, Promise.resolve(em("hbomax")));
  }
  let osTempos;
  estado.fonte.temporada = () => new Promise((chegou) => (osTempos = () => chegou([{ minutos: 22 }, { minutos: 23 }])));
  const comTempo = montarMistura([setima, oitava]);
  comTempo.apagar(oitava, true);
  fila = null;
  comTempo.fila().then((pronta) => (fila = pronta));
  await passar(2000);
  assert.equal(fila, null);
  osTempos();
  await passar(200);
  assert.deepEqual(fila.map(({ nome, ms }) => [nome, ms / UM_MINUTO]), [["Série 7 T1 E1", 22], ["Série 7 T1 E2", 23]]);
  // Quem volta ao começo do Sortear já não tem nenhuma na frente.
  prontas.comecarPor(null);
  assert.equal(prontas.primeira(), undefined);
});

test("da lista com dezenas de séries, a fila leva a que saiu e mais umas tantas ao acaso, e só se pergunta por essas", async () => {
  const muitas = Array.from({ length: 40 }, (_, i) => serie(100 + i, `Série ${i}`, [[1, 5]], [HBO]));
  const { perguntadas } = aosPoucos(...muitas);
  const mistura = montarMistura(muitas);
  const fora = muitas.find((t) => !mistura.series().includes(t));
  mistura.comecarPor(fora);
  assert.deepEqual([mistura.de, mistura.series().length, mistura.series()[0]], [40, MAIS_SERIES, fora]);
  mistura.adiantar();
  assert.equal(new Set(perguntadas).size, MAIS_SERIES);
  assert.ok(muitas.every(mistura.podeSair), "no sorteio, todas ainda podem sair");
});
