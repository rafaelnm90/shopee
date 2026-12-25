/** A versão que abre dentro do Claude, com o Claude de mentira: a mesma lista, com a pesquisa dele no lugar do TMDB. */

import assert from "node:assert/strict";
import { after, before, describe, test } from "node:test";
import { abrirCasa } from "./casa.mjs";
import { abrirCelular, chromium, escolherStreamings } from "./celular.mjs";

let navegador;
let casa;
before(async () => ([navegador, casa] = await Promise.all([chromium.launch(), abrirCasa()])));
after(() => Promise.all([navegador.close(), casa.fechar()]));

const abrir = (opcoes) => abrirCelular(navegador, casa, { ...opcoes, claude: true });
/** Muda o Claude de mentira no meio do teste: demora, erro... */
const mandar = (pagina, campos) => pagina.evaluate((c) => Object.assign(window.mentira, c), campos);
const pedidos = (pagina) => pagina.evaluate(() => window.mentira.pedidos.length);

describe("dentro do Claude", { concurrency: 4 }, () => {
  for (const tela of [[360, 640], [393, 852], [1024, 768]]) {
    test(`busca, catálogo, ficha e lista guardada, em ${tela.join("x")}`, async () => {
      const c = await abrir({ tela });
      const { pagina, botao, elo } = c;
      await c.fiscalizar("streamings");
      await escolherStreamings(c, ["Netflix", "HBO Max"]);
      await pagina.getByRole("searchbox").fill("duna");
      assert.equal(await pedidos(pagina), 0, "digitar não gasta pesquisa");
      await botao('Procurar "duna" com o Claude').click();
      await botao("Pôr Duna na lista").click();
      await c.fiscalizar("busca");
      await botao("Limpar a busca").click();
      assert.deepEqual(await c.cartazes("Para ver"), ["Duna"]);
      await pagina.getByText("Quer uma sugestão?").waitFor();
      await c.fiscalizar("prateleiras");

      await elo("Catálogos").click();
      await pagina.getByText("Este catálogo ainda não foi montado").waitFor();
      await c.fiscalizar("catálogo por montar");
      await mandar(pagina, { demora: 1500 });
      await botao("Montar o catálogo").click();
      await pagina.getByText("O Claude está pesquisando na internet.").waitFor();
      await c.fiscalizar("esperando a pesquisa");
      await mandar(pagina, { demora: 5 });
      await botao("Trazer mais títulos").waitFor();
      assert.equal(await botao("Tirar Duna da lista").count(), 1, "o que já está na lista aparece marcado");
      await botao("Pôr Dark na lista").click();
      await c.fiscalizar("catálogo montado");
      assert.equal(await pedidos(pagina), 2);

      await pagina.reload();
      await botao("Trazer mais títulos").waitFor();
      assert.equal(await pedidos(pagina), 0, "o catálogo montado não gasta outra pesquisa");
      assert.match(await c.letreiro(), /^MEUS STREAMINGS/);

      await elo("Minha lista").click();
      await elo(/^Dark,/).waitFor();
      assert.deepEqual(await c.cartazes("Para ver"), ["Dark", "Duna"]);
      await elo(/^Dark,/).click();
      await botao("Completar a ficha com o Claude").click();
      await botao("Conferir de novo com o Claude").waitFor();
      await c.fiscalizar("ficha");
      await botao("Voltar").click();
      await elo("Sortear").click();
      await botao("Sortear").click();
      await elo("Ver a ficha").waitFor();
      assert.equal(await botao("Dos catálogos").count(), 0, "sortear dos catálogos gastaria pesquisa");
      await c.fiscalizar("sorteio");
      await pagina.goto(`${casa.endereco}/#ajustes`);
      await pagina.getByText("com 2 títulos na lista").waitFor();
      assert.equal(await pagina.getByText("senha").count(), 0);
      await c.fiscalizar("ajustes");
      await c.fechar();
    });
  }

  test("a pesquisa que para, a que cai e a sem permissão: a tela explica e deixa tentar de novo", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Netflix"]);
    await mandar(pagina, { erro: "not_granted" });
    await pagina.getByRole("searchbox").fill("dark");
    await botao(/Procurar "dark"/).click();
    await pagina.getByText("O Claude só pesquisa se você permitir.").waitFor();
    await mandar(pagina, { erro: null });
    await botao("Tentar de novo").click();
    await botao("Pôr Dark na lista").waitFor();
    await botao("Limpar a busca").click();

    await elo("Catálogos").click();
    await mandar(pagina, { demora: 400 });
    await botao("Montar o catálogo").click();
    await pagina.getByText(/títulos? até agora/).waitFor();
    await botao("Parar").click();
    await pagina.getByRole("list", { name: "Títulos do catálogo" }).getByRole("link").first().waitFor();
    await mandar(pagina, { erro: "rate_limited", razao: "usage_limit", demora: 5 });
    await botao("HBO Max").click();
    await botao("Montar o catálogo").click();
    await pagina.getByText("O limite do Claude acabou por agora.").waitFor();
    await mandar(pagina, { erro: null, resposta: { titulos: [] } });
    await botao("Montar o catálogo").click();
    await pagina.getByText("O Claude não trouxe nenhum título novo desta vez.").waitFor();
    await mandar(pagina, { resposta: { recado: "sem lista" } });
    await botao("Montar o catálogo").click();
    await pagina.getByText("O Claude não conseguiu montar a resposta desta vez.").waitFor();
    await c.fechar();
  });

  test("o que o Claude já achou aparece na hora nos outros filtros, sem outra pesquisa", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Netflix", "HBO Max", "Prime Video"]);
    await elo("Catálogos").click();
    await botao("Montar o catálogo").click();
    await botao("Trazer mais títulos").waitFor();
    const nomes = () => c.cartazes("Títulos do catálogo").then((n) => n.sort());
    await botao("Netflix").click();
    await botao("Trazer mais títulos").waitFor();
    assert.deepEqual(await nomes(), ["A Viagem de Chihiro", "Dark", "La La Land: Cantando Estações"]);
    assert.equal(await botao("Montar de novo").count(), 0, "este filtro ainda não teve a pesquisa dele");
    await botao("Séries").click();
    await pagina.waitForFunction(() => document.querySelectorAll('[aria-label="Títulos do catálogo"] .cartao').length === 1);
    assert.deepEqual(await nomes(), ["Dark"]);
    await botao("Tudo").click();
    const genero = pagina.getByRole("region", { name: "Catálogos" }).getByLabel("Gênero");
    await genero.selectOption("Animação");
    await pagina.waitForFunction(() => document.querySelectorAll('[aria-label="Títulos do catálogo"] .cartao').length === 1);
    assert.deepEqual(await nomes(), ["A Viagem de Chihiro"]);
    await genero.selectOption("Terror");
    await pagina.getByText("Este catálogo ainda não foi montado").waitFor();
    assert.equal(await pedidos(pagina), 1, "tudo saiu da primeira pesquisa");

    // Pedir mais neste filtro junta os novos aos que já estavam, e o guardado dele leva só os dele.
    await genero.selectOption("");
    await mandar(pagina, { resposta: { titulos: [{ titulo: "Round 6", ano: 2021, tipo: "serie", generos: ["Suspense"], assinatura: ["Netflix"] }] } });
    await botao("Trazer mais títulos").click();
    await botao("Montar de novo").waitFor();
    assert.deepEqual(await nomes(), ["A Viagem de Chihiro", "Dark", "La La Land: Cantando Estações", "Round 6"]);
    const guardado = await pagina.evaluate(() => JSON.parse(localStorage.getItem("banco-de-mentira"))["catalogos/netflix-tudo-todos"].itens.map((t) => t.titulo));
    assert.deepEqual(guardado, ["Round 6"]);
    await c.fechar();
  });

  test("as sugestões: na hora, o que o Claude já achou; no toque, uma leva escolhida para a pessoa", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Netflix", "HBO Max"]);
    assert.equal(await pagina.getByRole("heading", { name: "Nos seus streamings" }).count(), 0, "sem nada achado ainda, a prateleira não aparece");
    await elo("Catálogos").click();
    await botao("Montar o catálogo").click();
    await botao("Pôr A Viagem de Chihiro na lista").click();
    await botao("Trazer mais títulos").waitFor();
    await elo("Minha lista").click();
    // O resto do que foi achado nos streamings dela, sem outra pesquisa.
    await pagina.getByRole("heading", { name: "Você também pode gostar" }).waitFor();
    assert.deepEqual((await c.cartazes("Você também pode gostar")).sort(), ["Dark", "Duna", "La La Land: Cantando Estações"]);
    assert.equal(await pedidos(pagina), 1);

    await mandar(pagina, { demora: 1200, resposta: { titulos: [{ titulo: "Klaus", ano: 2019, tipo: "filme", generos: ["Animação"], assinatura: ["Netflix"] }, { titulo: "A Viagem de Chihiro", ano: 2001, tipo: "filme" }] } });
    await botao("Pedir ao Claude").click();
    await pagina.getByText("O Claude está pesquisando na internet.").waitFor();
    await c.fiscalizar("esperando a sugestão");
    // Ir ver outra tela não perde a pesquisa.
    await elo("Sortear").click();
    await mandar(pagina, { demora: 5 });
    await elo("Minha lista").click();
    await botao("Pôr Klaus na lista").waitFor();
    await botao("Pedir ao Claude").waitFor();
    assert.equal((await c.cartazes("Você também pode gostar"))[0], "Klaus", "as pedidas vêm na frente");
    await pagina.waitForTimeout(300);
    assert.equal(await pagina.getByRole("list", { name: "Você também pode gostar" }).evaluate((e) => e.scrollLeft), 0, "a prateleira mostra a que chegou, e não segue a que estava na ponta");
    assert.equal((await c.cartazes("Você também pode gostar")).length, 4, "o que já está na lista não é sugestão");
    assert.ok((await pagina.evaluate(() => window.mentira.pedidos.at(-1).pedido)).includes('["A Viagem de Chihiro"]'));

    await mandar(pagina, { resposta: null, erro: "rate_limited", razao: "usage_limit" });
    await botao("Pedir ao Claude").click();
    await pagina.getByText("O limite do Claude acabou por agora.").waitFor();
    assert.equal((await c.cartazes("Você também pode gostar")).length, 4, "a pesquisa que cai não apaga as de antes");

    await pagina.reload();
    await botao("Pôr Klaus na lista").waitFor();
    assert.equal((await c.cartazes("Você também pode gostar"))[0], "Klaus");
    assert.equal(await pedidos(pagina), 0, "as guardadas aparecem na hora");
    await c.fechar();
  });

  test("trazer mais títulos sem nada novo, ou montar de novo sem resposta, não apaga o catálogo que já estava lá", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Netflix"]);
    await elo("Catálogos").click();
    await botao("Montar o catálogo").click();
    await botao("Trazer mais títulos").click();
    await pagina.getByText("O Claude não trouxe nenhum título novo desta vez.").waitFor();
    const antes = await c.cartazes("Títulos do catálogo");
    await mandar(pagina, { resposta: { titulos: [] } });
    await botao("Montar de novo").click();
    await pagina.getByText("O Claude não trouxe nenhum título novo desta vez.").waitFor();
    assert.deepEqual(await c.cartazes("Títulos do catálogo"), antes);
    await pagina.reload();
    await botao("Trazer mais títulos").waitFor();
    assert.deepEqual(await c.cartazes("Títulos do catálogo"), antes, "o guardado é o de antes");
    await c.fechar();
  });

  test("tocar em Pronto sem mexer em nada mantém os streamings que já estavam acesos", async () => {
    const c = await abrir();
    const { pagina, botao } = c;
    await pagina.evaluate(() => localStorage.setItem("banco-de-mentira", JSON.stringify({ "ajustes/geral": { meus: ["netflix", "mubi"] } })));
    await pagina.reload();
    await escolherStreamings(c, []);
    await pagina.goto(`${casa.endereco}/#ajustes`);
    assert.deepEqual([await botao("Netflix").getAttribute("aria-pressed"), await botao("MUBI").getAttribute("aria-pressed"), await botao("Disney+").getAttribute("aria-pressed")], ["true", "true", "false"]);
    await c.fechar();
  });

  test("a versão nova que chega no meio da digitação não apaga o que estava na busca", async () => {
    const c = await abrir();
    await escolherStreamings(c, ["Netflix"]);
    await c.pagina.getByRole("searchbox").fill("a viagem de chi");
    await c.pagina.evaluate(() => window.mentira.versaoNova()).catch(() => {});
    await c.botao('Procurar "a viagem de chi" com o Claude').waitFor();
    assert.equal(await c.pagina.getByRole("searchbox").inputValue(), "a viagem de chi");
    await c.fechar();
  });

  test("a cópia sai pela área de transferência, para levar a lista ao app instalado", async () => {
    const c = await abrir();
    await escolherStreamings(c, ["Netflix"]);
    await c.pagina.getByRole("searchbox").fill("1917");
    await c.botao(/Procurar "1917"/).click();
    await c.botao("Pôr 1917 na lista").click();
    await c.pagina.goto(`${casa.endereco}/#ajustes`);
    await c.botao("Copiar a lista").click();
    await c.pagina.getByText("Lista copiada.").waitFor();
    const copia = JSON.parse(await c.pagina.evaluate(() => navigator.clipboard.readText()));
    assert.deepEqual(copia.titulos.map((t) => t.id), ["claude-1917-2019"]);
    assert.equal(await c.botao("Baixar o arquivo").count(), 0, "dentro do Claude, baixar é bloqueado");
    await c.fechar();
  });
});
