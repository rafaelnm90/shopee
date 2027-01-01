/** A guarda da lista: no celular na hora, na internet logo depois, e nada se perde no caminho. */

import assert from "node:assert/strict";
import { test } from "node:test";
import { guardaDaNuvem, guardaDoClaude } from "../publico/js/guarda.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { montar } from "../servidor/index.js";
import { atualizarItem, guardarItem, lerItem } from "../servidor/lista.js";
import { bancoDeMentira } from "./banco_de_mentira.mjs";

/** O que a página ouve do navegador: {acontecimento: quem ouve}. */
const ouvintes = {};
globalThis.window ??= { addEventListener: (nome, ouvir) => (ouvintes[nome] = ouvir) };
globalThis.document ??= { addEventListener() {} };

const loja = () => {
  const dados = new Map();
  return { getItem: (k) => dados.get(k) ?? null, setItem: (k, v) => dados.set(k, v), removeItem: (k) => dados.delete(k), dados };
};

/** O servidor de verdade com um banco de mentira, já com a senha criada; cada celular entra com o próprio passe. */
async function nuvem() {
  const ambiente = { BANCO: bancoDeMentira() };
  const servidor = montar({});
  const pedir = (caminho, corpo, cookie = "") => servidor.fetch(new Request(`https://app.exemplo/api/${caminho}`, { method: "POST", headers: { cookie }, body: JSON.stringify(corpo) }), ambiente);
  await pedir("comecar", { senha: "pipoca doce" });
  /** Com `fora`, não há internet; com `cai`, ela acaba depois de tantos pedidos, uma vez. */
  const rede = { fora: false, cai: null };
  return {
    rede,
    banco: ambiente.BANCO,
    async celular(minhaLoja = loja()) {
      const cookie = (await pedir("entrar", { senha: "pipoca doce" })).headers.get("set-cookie").split(";")[0];
      const guarda = guardaDaNuvem({ loja: minhaLoja, espera: 1e6, trocar: async (corpo) => {
        const caiu = rede.cai === 0;
        rede.cai = caiu ? null : rede.cai && rede.cai - 1;
        if (rede.fora || caiu) throw Object.assign(new Error("rede"), { motivo: "rede" });
        const resposta = await pedir("trocar", corpo, cookie);
        const dados = await resposta.json();
        if (!resposta.ok) throw Object.assign(new Error(dados.erro), { motivo: dados.erro });
        return dados;
      } });
      const visto = { titulos: [], ajustes: {}, confirmado: false };
      const ditas = [];
      guarda.abrir({ aoChegar: (chegou) => Object.assign(visto, chegou), aoFalhar: (m) => assert.fail(m), aoMudarNuvem: ({ situacao }) => ditas.push(situacao) });
      return { guarda, visto, ditas, loja: minhaLoja, nomes: () => visto.titulos.map((t) => t.titulo).sort() };
    },
  };
}

test("o celular resetado recebe a lista e os ajustes de volta", async () => {
  const casa = await nuvem();
  const antigo = await casa.celular();
  antigo.guarda.salvar({ id: "filme-1", titulo: "Duna" });
  antigo.guarda.salvar({ id: "serie-2", titulo: "Dark" });
  antigo.guarda.salvarAjustes({ meus: ["netflix"], comecou: true });
  await antigo.guarda.sincronizar();

  const novo = await casa.celular();
  assert.equal(novo.guarda.temDados(), false);
  await novo.guarda.recomecar();
  assert.deepEqual(novo.nomes(), ["Dark", "Duna"]);
  assert.deepEqual(novo.visto.ajustes, { meus: ["netflix"], comecou: true });
  assert.equal(novo.visto.confirmado, true);
});

test("só diz que está salvando quando há o que mandar, e não a cada vez que busca o que mudou", async () => {
  const { guarda, ditas } = await (await nuvem()).celular();
  await guarda.sincronizar();
  assert.deepEqual(ditas.splice(0), ["salvo"]);
  guarda.salvar({ id: "filme-1", titulo: "Duna" });
  await guarda.sincronizar();
  assert.deepEqual(ditas, ["salvando", "salvo"]);
});

test("sem internet, a mudança fica no celular, sobrevive a fechar o app e vai quando a rede volta", async () => {
  const casa = await nuvem();
  const a = await casa.celular();
  casa.rede.fora = true;
  a.guarda.salvar({ id: "filme-1", titulo: "Duna" });
  await a.guarda.sincronizar();
  assert.deepEqual(a.guarda.nuvem(), { situacao: "rede", faltam: 1 });

  const reaberto = await casa.celular(a.loja);
  assert.deepEqual(reaberto.nomes(), ["Duna"]);
  casa.rede.fora = false;
  await reaberto.guarda.sincronizar();
  assert.deepEqual(reaberto.guarda.nuvem(), { situacao: "salvo", faltam: 0 });
  const outro = await casa.celular();
  await outro.guarda.recomecar();
  assert.deepEqual(outro.nomes(), ["Duna"]);

  // Com a lista já no celular, ele a abre sem esperar a rede, sabendo que é ela inteira.
  casa.rede.fora = true;
  const semRede = await casa.celular(outro.loja);
  assert.deepEqual([semRede.nomes(), semRede.visto.confirmado], [["Duna"], true]);
});

test("a página que esperava a senha recebe a lista quando outra, no mesmo celular, entra com ela", async () => {
  const casa = await nuvem();
  const outro = await casa.celular();
  outro.guarda.salvar({ id: "filme-1", titulo: "Duna" });
  await outro.guarda.sincronizar();

  const umaPagina = await casa.celular();
  const aQueEspera = await casa.celular(umaPagina.loja);
  await umaPagina.guarda.recomecar();
  ouvintes.storage({ key: "quero-ver:itens", newValue: umaPagina.loja.getItem("quero-ver:itens") });
  assert.deepEqual([aQueEspera.nomes(), aQueEspera.visto.confirmado], [["Duna"], true]);
});

test("entre dois celulares vale a mudança mais nova, e o tirado some nos dois", async () => {
  const casa = await nuvem();
  let hora = 1000;
  const deVerdade = Date.now;
  Date.now = () => ++hora;
  try {
    const [a, b] = [await casa.celular(), await casa.celular()];
    a.guarda.salvar({ id: "filme-1", titulo: "Duna", estado: "quero" });
    await a.guarda.sincronizar();
    await b.guarda.sincronizar();
    b.guarda.salvar({ id: "filme-1", titulo: "Duna", estado: "visto" });
    await b.guarda.sincronizar();
    await a.guarda.sincronizar();
    assert.equal(a.visto.titulos[0].estado, "visto");
    a.guarda.apagar("filme-1");
    await a.guarda.sincronizar();
    await b.guarda.sincronizar();
    assert.deepEqual([a.nomes(), b.nomes()], [["Duna"], []], "quem tirou não precisa do aviso; o outro, sim");
    assert.equal(JSON.parse(b.loja.getItem("quero-ver:itens"))["titulos/filme-1"], undefined);
  } finally {
    Date.now = deVerdade;
  }
});

test("o que o app soube sozinho não esconde nem apaga o que foi marcado sem este celular saber", async () => {
  const casa = await nuvem();
  const a = await casa.celular();
  const dark = { id: "serie-2", tipo: "serie", titulo: "Dark", estado: "quero", adicionado: 1 };
  a.guarda.salvar(dark);
  await a.guarda.sincronizar();
  const marcado = { ...dark, vistos: { 1: "1" } };
  await guardarItem(casa.banco, "titulos/serie-2", marcado, Date.now());
  // A ficha nova chega antes da marca, e é guardada por cima da cópia que este celular ainda tem.
  a.guarda.salvar({ ...dark, sinopse: "Quatro famílias." }, { sozinho: true });
  await a.guarda.sincronizar();
  const outro = await casa.celular();
  await outro.guarda.recomecar();
  for (const { visto } of [a, outro]) assert.deepEqual(visto.titulos, [marcado]);

  // Sem ninguém ter mexido nele, o que o app soube vai para os outros aparelhos; e o que a pessoa muda vale mais que a marca.
  a.guarda.salvar({ ...marcado, sinopse: "Quatro famílias." }, { sozinho: true });
  await a.guarda.sincronizar();
  await outro.guarda.sincronizar();
  assert.equal(outro.visto.titulos[0].sinopse, "Quatro famílias.");
  a.guarda.salvar(dark);
  await a.guarda.sincronizar();
  await outro.guarda.sincronizar();
  assert.deepEqual(outro.visto.titulos, [dark]);
});

test("com o relógio do celular adiantado, a marca do servidor também vale mais que o que o app soube sozinho", async (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: 9_000_000 });
  const casa = await nuvem();
  const a = await casa.celular();
  const dark = { id: "serie-2", tipo: "serie", titulo: "Dark", estado: "quero", adicionado: 1 };
  a.guarda.salvar(dark);
  await a.guarda.sincronizar();
  await guardarItem(casa.banco, "titulos/serie-2", { ...dark, vistos: { 1: "1" } }, 1_000_000);
  for (const nota of [7, 8, 9]) a.guarda.salvar({ ...dark, nota }, { sozinho: true });
  await a.guarda.sincronizar();
  assert.deepEqual(a.visto.titulos[0].vistos, { 1: "1" });
});

test("uma lista maior que uma remessa vai e volta inteira", async () => {
  const casa = await nuvem();
  const a = await casa.celular();
  for (let i = 1; i <= 750; i++) a.guarda.salvar({ id: `filme-${i}`, titulo: `Filme ${i}` });
  await a.guarda.sincronizar();
  const b = await casa.celular();
  await b.guarda.recomecar();
  assert.equal(b.visto.titulos.length, 750);
  assert.equal(b.visto.confirmado, true, "também quando ela enche a última remessa, e ainda vem uma vazia");

  // A internet que cai no meio não deixa a lista sem saber que está inteira.
  const c = await casa.celular();
  casa.rede.cai = 2;
  await c.guarda.recomecar();
  assert.deepEqual([c.visto.titulos.length, c.visto.confirmado, c.guarda.nuvem().situacao], [500, false, "rede"]);
  await c.guarda.sincronizar();
  assert.deepEqual([c.visto.titulos.length, c.visto.confirmado], [750, true]);
});

test("na ordem de cada título, quem também está na lista é guardado só como um número, e volta inteiro nos dois celulares", async () => {
  const casa = await nuvem();
  const a = await casa.celular();
  const onde = { assinatura: [{ s: "max", nome: "HBO Max" }] };
  const [um, serie, deFora] = [{ id: "filme-1", tmdb: 1, titulo: "Farol", ano: 2001, poster: "/a.jpg" }, { id: "serie-2", tmdb: 2, tipo: "serie", titulo: "Farol: A Série", ano: 2002 }, { id: "filme-3", tmdb: 3, titulo: "Farol 2", ano: 2003 }];
  a.guarda.salvar({ ...um, tipo: "filme", onde, sequencia: { antes: [], em: 5 } });
  a.guarda.salvar({ ...serie, onde: { compra: [], gratis: [] } });
  a.guarda.salvar({ id: "filme-4", titulo: "Farol 3", sequencia: { antes: [um, { ...serie, ate: { temporada: 1, episodio: 3 } }, deFora], inteiras: true, em: 7 } });
  await a.guarda.sincronizar();
  const guardado = () => JSON.parse(a.loja.getItem("quero-ver:itens"))["titulos/filme-4"].dados.sequencia;
  assert.deepEqual(guardado(), { antes: [{ id: "filme-1" }, { id: "serie-2", ate: { temporada: 1, episodio: 3 } }, deFora], inteiras: true, em: 7 });

  const deVolta = (visto) => tituloConferido(visto.titulos.find((t) => t.id === "filme-4")).sequencia;
  const inteira = { antes: [{ ...um, em: ["max"] }, { ...serie, ate: { temporada: 1, episodio: 3 }, semOnde: true }, deFora], inteiras: true, em: 7 };
  const novo = await casa.celular();
  await novo.guarda.recomecar();
  assert.deepEqual([deVolta(novo.visto), deVolta((await casa.celular(a.loja)).visto)], [inteira, inteira]);

  // O servidor também mexe nos títulos, com o que a TV mostrou ou com a página nova de um streaming, e a ordem fica inteira.
  const noBanco = () => lerItem(casa.banco, "titulos/filme-4");
  await guardarItem(casa.banco, "titulos/filme-4", { ...(await noBanco()), estado: "visto" }, Date.now() + 1);
  await atualizarItem(casa.banco, "titulos/filme-4", JSON.stringify(await noBanco()), { ...(await noBanco()), ano: 2004 });
  await novo.guarda.sincronizar();
  assert.deepEqual([(await noBanco()).sequencia, deVolta(novo.visto), novo.visto.titulos.find((t) => t.id === "filme-4").ano], [guardado(), inteira, 2004]);

  // Quem sai da lista leva junto o que se sabia dele: a ordem vem sem ele e sem a hora em que foi aprendida, para o app perguntar de novo.
  a.guarda.apagar("filme-1");
  await a.guarda.sincronizar();
  assert.deepEqual(deVolta((await casa.celular(a.loja)).visto), { antes: inteira.antes.slice(1), inteiras: true });
});

test("a remessa que pesa demais para o servidor vai em partes, e o título que passa do limite sozinho vai sozinho", async () => {
  const pesos = [];
  const guarda = guardaDaNuvem({ loja: loja(), espera: 1e6, trocar: async ({ mudancas }) => (pesos.push(mudancas.map((m) => m.dados.sinopse.length / 1000)), { itens: [], ate: 1, temMais: false }) });
  for (const [i, mil] of [90, 90, 90, 300, 10, 10].entries()) guarda.salvar({ id: `filme-${i}`, titulo: "Farol", sinopse: "a".repeat(mil * 1000) });
  await guarda.sincronizar();
  assert.deepEqual(pesos, [[90, 90], [90], [300], [10, 10]]);
  assert.deepEqual(guarda.nuvem(), { situacao: "salvo", faltam: 0 });
});

test("com o passe vencido, a mudança espera a pessoa entrar de novo", async () => {
  const casa = await nuvem();
  const a = await casa.celular();
  const sem = guardaDaNuvem({ loja: a.loja, espera: 1e6, trocar: async () => {
    throw Object.assign(new Error("entrar"), { motivo: "entrar" });
  } });
  sem.salvar({ id: "filme-1", titulo: "Duna" });
  await sem.sincronizar();
  assert.deepEqual(sem.nuvem(), { situacao: "entrar", faltam: 1 });
});

test("sair do celular apaga o que está nele, e não o que está na internet", async () => {
  const casa = await nuvem();
  const a = await casa.celular();
  a.guarda.salvar({ id: "filme-1", titulo: "Duna" });
  await a.guarda.sincronizar();
  a.guarda.esquecer();
  assert.equal(a.loja.dados.size, 0);
  assert.equal(a.guarda.temDados(), false);
  const b = await casa.celular();
  await b.guarda.recomecar();
  assert.deepEqual(b.nomes(), ["Duna"]);
});

/** O banco do artifact, com as escritas na mão do teste. */
function bancoDoClaude() {
  const dados = new Map();
  const ouvintes = [];
  const falhas = [];
  const foto = (caminho) => ({ id: caminho.split("/").pop(), exists: dados.has(caminho), data: () => dados.get(caminho), metadata: { fromCache: false } });
  const avisar = () => ouvintes.forEach((f) => f());
  const doc = (caminho) => ({
    async set(valor) {
      if (falhas.length) throw Object.assign(new Error("de mentira"), { code: falhas.shift() });
      dados.set(caminho, valor);
      avisar();
    },
    async delete() {
      dados.delete(caminho);
      avisar();
    },
    get: async () => foto(caminho),
    onSnapshot: (f) => ouvintes.push(() => f(foto(caminho))) && f(foto(caminho)),
  });
  const collection = (nome) => {
    const tudo = () => ({ docs: [...dados.keys()].filter((c) => c.startsWith(`${nome}/`)).map(foto), metadata: { fromCache: false } });
    return { get: async () => tudo(), onSnapshot: (f) => ouvintes.push(() => f(tudo())) && f(tudo()) };
  };
  return { doc, collection, dados, falhas };
}
const folga = () => new Promise((p) => setTimeout(p, 5));

test("dentro do Claude: guarda no banco do artifact, tenta de novo na falha passageira e avisa na que não passa", async () => {
  const db = bancoDoClaude();
  const guarda = guardaDoClaude(db, { pausa: async () => {} });
  const visto = {};
  const avisos = [];
  guarda.abrir({ aoChegar: (c) => Object.assign(visto, c), aoFalhar: (m) => avisos.push(m) });
  assert.deepEqual([visto.titulos, visto.confirmado], [[], true]);
  db.falhas.push("unavailable");
  guarda.salvar({ id: "claude-duna-2021", titulo: "Duna" });
  await folga();
  assert.deepEqual(visto.titulos, [{ id: "claude-duna-2021", titulo: "Duna" }]);
  db.falhas.push("quota_exceeded");
  guarda.salvar({ id: "claude-dark-2017", titulo: "Dark" });
  await folga();
  assert.deepEqual(avisos, ["cheio"]);
  guarda.apagar("claude-duna-2021");
  await folga();
  assert.deepEqual(visto.titulos, []);
});

test("os catálogos: dentro do Claude, os de antes e os de agora ficam à mão; no celular, somem com a saída da pessoa", async () => {
  const db = bancoDoClaude();
  const [dark, duna] = [{ id: "claude-dark-2017", titulo: "Dark" }, { id: "claude-duna-2021", titulo: "Duna" }];
  db.dados.set("catalogos/netflix-tudo-todos", { itens: [dark], em: 5 });
  const guarda = guardaDoClaude(db, { pausa: async () => {} });
  guarda.abrir({ aoChegar() {}, aoFalhar() {} });
  assert.deepEqual([...await guarda.lerCatalogos()], [["netflix-tudo-todos", { itens: [dark], em: 5 }]]);
  guarda.salvarCatalogo("hbomax-tudo-todos", { itens: [duna], em: 6 });
  await folga();
  assert.deepEqual([...(await guarda.lerCatalogos()).keys()], ["netflix-tudo-todos", "hbomax-tudo-todos"]);
  assert.deepEqual(db.dados.get("catalogos/hbomax-tudo-todos"), { itens: [duna], em: 6 });

  const a = await (await nuvem()).celular();
  assert.equal((await a.guarda.lerCatalogos()).size, 0);
  a.guarda.salvarCatalogo("sugestoes", { chave: "x", itens: [3], em: 7 });
  assert.deepEqual((await a.guarda.lerCatalogos()).get("sugestoes"), { chave: "x", itens: [3], em: 7 });
  a.guarda.esquecer();
  assert.equal((await a.guarda.lerCatalogos()).size, 0);
});
