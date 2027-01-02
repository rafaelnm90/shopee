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
/** Quantos pedidos saíram de um toque da pessoa. A busca por um nome são dois: os nomes e o onde. */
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
      await botao("Globoplay").click();
      await pagina.getByText("Este catálogo ainda não foi montado").waitFor();
      await c.fiscalizar("catálogo por montar");
      await botao("Os meus").click();
      await botao("Tirar Duna da lista").waitFor();
      await mandar(pagina, { demora: 1500 });
      await botao("Trazer mais títulos").click();
      await pagina.getByText("O Claude está pesquisando na internet.").waitFor();
      await c.fiscalizar("esperando a pesquisa");
      await mandar(pagina, { demora: 5 });
      await botao("Trazer mais títulos").waitFor();
      assert.equal(await botao("Tirar Duna da lista").count(), 1, "o que já está na lista aparece marcado");
      await botao("Pôr Dark na lista").click();
      await c.fiscalizar("catálogo montado");
      assert.equal(await pedidos(pagina), 3);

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
      assert.equal(await pagina.getByRole("switch").count(), 0, "daqui não se sabem os episódios de série nenhuma");
      await c.fiscalizar("sorteio");
      await pagina.goto(`${casa.endereco}/#ajustes`);
      await pagina.getByText("com 2 títulos na lista").waitFor();
      assert.equal(await pagina.getByText("senha").count(), 0);
      await c.fiscalizar("ajustes");
      await c.fechar();
    });
  }

  test("os tópicos ficam no banco do artifact: voltam quando o app abre de novo, e o sorteio tira só deles, sem o automático, que é do ajudante", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Netflix", "HBO Max"]);
    for (const [nome, tipo] of [["Fita do casamento", "Filme"], ["Fita da formatura", "Série"], ["Desenho da escola", "Filme"]]) {
      await pagina.getByRole("searchbox").fill(nome);
      await botao("Cadastrar à mão").click();
      await botao(tipo, pagina.locator("form.formulario:visible")).click();
      await botao("Pôr na lista").click();
      await elo(new RegExp(`^${nome},`)).waitFor();
    }
    await botao("Novo tópico").click();
    await pagina.getByLabel("Ou escreva outro nome").fill("Fita");
    await botao("Criar o tópico").click();
    for (const nome of [/^Fita do casamento/, /^Fita da formatura/]) await botao(nome, pagina.getByRole("dialog")).click();
    await botao("Pronto").click();
    await botao("Fita 2").waitFor();
    await pagina.reload();
    await botao("Fita 2").click();
    assert.deepEqual((await c.cartazes("Títulos da lista")).sort(), ["Fita da formatura", "Fita do casamento"]);
    assert.equal(await pedidos(pagina), 0, "o tópico não gasta do limite do Claude");
    assert.equal(await pagina.getByRole("switch", { name: /^Sorteio automático na TV/ }).count(), 0);
    await botao("Sortear", pagina.locator(".do-topico")).click();
    await elo("Ver a ficha").waitFor();
    assert.match(await c.letreiro(), /FITA/);
    await c.fechar();
  });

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
    await mandar(pagina, { demora: 400, semFim: true });
    await botao("Trazer mais títulos").click();
    const antes = await pagina.getByText(/títulos? até agora/).textContent();
    // O botão refeito a cada título que chega perderia o toque de quem já está com o dedo nele.
    await botao("Parar").evaluate((el) => (el.marcado = true));
    await pagina.waitForFunction((frase) => [...document.querySelectorAll(".pesquisando")].some((el) => /até agora/.test(el.textContent) && el.textContent !== frase), antes);
    assert.equal(await botao("Parar").evaluate((el) => el.marcado), true);
    await botao("Parar").click();
    await pagina.getByRole("list", { name: "Títulos do catálogo" }).getByRole("link").first().waitFor();
    await mandar(pagina, { erro: "rate_limited", razao: "usage_limit", demora: 5, semFim: false });
    await botao("Disney+").click();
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

  test("abrir direto nos catálogos, com a lista ainda por chegar: nada aparece como sendo de um streaming que a pessoa não escolheu", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Globoplay", "HBO Max"]);
    await elo("Catálogos").click();
    await botao("Montar o catálogo").click();
    await botao("Trazer mais títulos").waitFor();
    await c.contexto.addInitScript(() => (window.mentira.demoraDoBanco = 1200));
    await pagina.reload();
    await pagina.locator(".letreiro:visible").waitFor();
    assert.match(await c.letreiro(), /^CATÁLOGOS/);
    assert.equal(await botao("Montar o catálogo").count(), 0);
    await botao("Trazer mais títulos").waitFor();
    assert.match(await c.letreiro(), /^MEUS STREAMINGS/);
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

  test("as capas originais que vão com o app aparecem em todas as telas, e o nome de Portugal vira o do Brasil", async () => {
    const c = await abrir({ capas: [
      { tipo: "filme", nomes: ["Uma Batalha Após a Outra", "One Battle After Another"], ano: 2025, arquivo: "filme-1.jpg" },
      { tipo: "serie", nomes: ["Dark"], ano: 2017, arquivo: "serie-2.jpg" },
      { tipo: "filme", nomes: ["Duna", "Dune"], ano: 2021, arquivo: "sumiu-3.jpg" },
    ] });
    const { pagina, botao, elo } = c;
    const agora = Date.now();
    // O que já estava guardado antes de as capas existirem, com o nome que a pesquisa trouxe.
    const naNetflix = { assinatura: [{ s: "netflix", nome: "Netflix" }] };
    await pagina.evaluate(([ajustes, titulos, itens]) => localStorage.setItem("banco-de-mentira", JSON.stringify({ "ajustes/geral": ajustes, ...titulos, "catalogos/netflix-tudo-todos": { itens, em: Date.now() } })), [
      { meus: ["netflix"], nomes: {}, comecou: true },
      { "titulos/claude-dark-serie-2017": { id: "claude-dark-serie-2017", tipo: "serie", titulo: "Dark", ano: 2017, estado: "quero", adicionado: 1, completo: true, ondeEm: agora, onde: naNetflix, chegou: { s: "netflix", em: agora } } },
      [
        { id: "claude-batalha-atras-de-batalha-2025", tipo: "filme", titulo: "Batalha Atrás de Batalha", original: "One Battle After Another", ano: 2025, onde: naNetflix },
        { id: "claude-1917-2019", tipo: "filme", titulo: "1917", ano: 2019, onde: naNetflix },
      ],
    ]);
    await pagina.reload();
    /** O arquivo da capa original que a caixinha mostra, ou "desenhada". */
    const capa = (nome, onde) => elo(new RegExp(`^${nome},`), onde).evaluate((el) => el.querySelector("img")?.src.split("/capas/")[1] || (el.querySelector(".capa") && "desenhada"));
    assert.equal(await capa("Dark", pagina.getByRole("list", { name: "Para ver" })), "serie-2.jpg");
    assert.equal(await pagina.getByText(/chegou/i).count(), 0, "o streaming a mais de uma pesquisa não é notícia");

    await elo("Catálogos").click();
    const noCatalogo = pagina.getByRole("list", { name: "Títulos do catálogo" });
    assert.equal(await capa("Uma Batalha Após a Outra", noCatalogo), "filme-1.jpg");
    assert.equal(await capa("1917", noCatalogo), "desenhada", "a obra que não veio com o app segue com a capa desenhada");
    await botao("Pôr Uma Batalha Após a Outra na lista").click();

    // O nome de Portugal numa pesquisa nova é a mesma obra: não vira outra caixinha.
    await mandar(pagina, { resposta: { titulos: [
      { titulo: "Batalha Atrás de Batalha", original: "One Battle After Another", ano: 2025, tipo: "filme", assinatura: ["Netflix"] },
      { titulo: "Duna", original: "Dune", ano: 2021, tipo: "filme", assinatura: ["Netflix"] },
    ] } });
    await botao("Trazer mais títulos").click();
    await botao("Pôr Duna na lista").waitFor();
    assert.deepEqual((await c.cartazes("Títulos do catálogo")).sort(), ["1917", "Duna", "Uma Batalha Após a Outra"]);
    // O arquivo da capa dela não abre: a desenhada fica no lugar.
    await noCatalogo.getByRole("link", { name: /^Duna,/ }).locator(".capa").waitFor();
    await mandar(pagina, { resposta: null });

    await elo(/^Uma Batalha Após a Outra,/, noCatalogo).click();
    await pagina.locator("#ficha img[src$='/capas/filme-1.jpg']").first().waitFor();
    await c.fiscalizar("ficha com a capa original");
    await pagina.goto(`${casa.endereco}/#ajustes`);
    await pagina.getByText("As capas originais vêm do").waitFor();
    await c.fiscalizar("ajustes com as capas");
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

  /** Procura com o Claude, espera ele dizer onde está e põe na lista. */
  const porNaLista = async ({ pagina, botao }, ...nomes) => {
    for (const nome of nomes) {
      await pagina.getByRole("searchbox").fill(nome);
      await botao(`Procurar "${nome}" com o Claude`).click();
      await pagina.locator(".linha .placa").first().waitFor();
      await botao(`Pôr ${nome} na lista`).click();
    }
    await botao("Limpar a busca").click();
  };
  const naPlaca = ({ pagina }, nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();

  test("a lupa: os nomes vêm na frente, o onde chega depois, e a ficha aberta no meio também recebe", async () => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Netflix", "HBO Max"]);
    await mandar(pagina, { demora: 5, demoraDoOnde: 1500 });
    await pagina.getByRole("searchbox", { name: "Buscar em todos os streamings" }).fill("duna");
    await botao("Buscar").click();
    await pagina.getByText("1 título achado. O Claude está vendo onde ele está").waitFor();
    await pagina.locator(".linha", { hasText: "Vendo onde está…" }).waitFor();
    await c.fiscalizar("vendo onde está");
    await elo(/^Duna/).click();
    await pagina.locator("#ficha").getByText("Vendo onde está…").waitFor();
    await pagina.locator("#ficha .onde li", { hasText: "HBO Max" }).waitFor();
    await botao("Voltar").click();
    await pagina.locator(".linha .placa", { hasText: "HBO Max" }).waitFor();
    assert.equal(await pagina.getByText("O Claude está vendo").count(), 0);

    await mandar(pagina, { erroDoOnde: "rate_limited", demoraDoOnde: 5 });
    await pagina.getByRole("searchbox").fill("ruptura");
    await botao("Buscar").click();
    await pagina.getByText("Espere um minuto e tente de novo. Faltou ver onde eles estão.").waitFor();
    await pagina.locator(".linha", { hasText: "Ainda não sei onde está" }).waitFor();
    await mandar(pagina, { erroDoOnde: null, demoraDoOnde: 60_000 });
    await botao("Tentar de novo").click();
    await pagina.locator(".linha", { hasText: "Vendo onde está…" }).waitFor();
    await botao("Parar").click();
    await pagina.getByText("Pesquisa parada. Faltou ver onde eles estão.").waitFor();
    await c.fiscalizar("a pesquisa parada");
    await c.fechar();
  });

  test("a lupa dos catálogos: procura pensando no streaming escolhido, e o que já foi achado aparece na hora em qualquer lupa", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const ultimo = () => pagina.evaluate(() => window.mentira.pedidos.findLast((p) => p.pedido.includes("Diga onde assistir")).pedido);
    await escolherStreamings(c, ["Netflix", "Globoplay"]);
    await elo("Catálogos").click();
    await pagina.getByRole("searchbox", { name: "Buscar nos seus streamings" }).fill("cidade de deus");
    await botao('Procurar "cidade de deus" com o Claude').click();
    await pagina.getByRole("heading", { name: "Nos seus streamings" }).waitFor();
    assert.ok((await ultimo()).includes("Ela procura isso em: Netflix, Globoplay."));
    await botao("Netflix").click();
    await pagina.getByText("Nada com esse nome na Netflix.").waitFor();
    assert.equal(await botao("Conferir com o Claude").count(), 0, "a Netflix já estava na pesquisa");
    await botao("Disney+").click();
    await pagina.getByText("Nada com esse nome no Disney+.").waitFor();
    await c.fiscalizar("nada no streaming escolhido");
    await botao("Conferir com o Claude").click();
    await botao("Conferir com o Claude").waitFor({ state: "hidden" });
    assert.ok((await ultimo()).includes("Ela procura isso em: Disney+."));
    await pagina.getByText("Nada com esse nome no Disney+.").waitFor();
    assert.equal(await pedidos(pagina), 4);

    await elo("Minha lista").click();
    const naInicial = pagina.getByRole("region", { name: "Minha lista" });
    const jaAparece = async () => {
      await naInicial.getByRole("searchbox").fill("cid");
      await naInicial.locator(".linha .placa", { hasText: "Globoplay" }).waitFor();
    };
    await jaAparece();
    await pagina.reload();
    await jaAparece();
    assert.equal(await pedidos(pagina), 0);
    await c.fechar();
  });

  test("quem põe na lista antes de o Claude ver onde está não fica sem saber: o app pergunta depois, de uma vez", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Netflix"]);
    await mandar(pagina, { demora: 5, demoraDoOnde: 60_000 });
    for (const nome of ["Dark", "Ruptura"]) {
      await pagina.getByRole("searchbox").fill(nome);
      await botao(`Procurar "${nome}" com o Claude`).click();
      await botao(`Pôr ${nome} na lista`).click();
    }
    await botao("Limpar a busca").click();
    const caixinha = (nome, onde) => elo(new RegExp(`^${nome},`), pagina.getByRole("list", { name: "Para ver" })).filter({ hasText: onde }).waitFor();
    await caixinha("Dark", "Onde está?");
    await caixinha("Dark", "Netflix");
    await caixinha("Ruptura", "Apple TV");
    const ondes = await pagina.evaluate(() => window.mentira.ondes);
    assert.equal(ondes.length, 1);
    assert.match(ondes[0], /1\. "Dark" \(série, 2017\)\n2\. "Ruptura" \("Severance", série, 2022\)\n/);
    await c.fechar();
  });

  test("o que o catálogo já tinha trazido quando a pessoa passou para outro streaming fica guardado", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Netflix", "Globoplay"]);
    await elo("Catálogos").click();
    await mandar(pagina, { demora: 400 });
    await botao("Montar o catálogo").click();
    await pagina.getByText(/títulos? até agora/).waitFor();
    await botao("Crunchyroll").click();
    await pagina.getByText("Este catálogo ainda não foi montado").waitFor();
    await botao("Os meus").click();
    await botao("Trazer mais títulos").waitFor();
    assert.ok((await c.cartazes("Títulos do catálogo")).includes("O Auto da Compadecida"));
    assert.equal(await pedidos(pagina), 1);
    await c.fechar();
  });

  test("o sorteio pergunta uma vez só de que filme cada um é continuação, e indica o que vem antes quando ele está na lista", async () => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Netflix", "Paramount+"]);
    await porNaLista(c, "Top Gun: Maverick");
    await elo("Sortear").click();
    await mandar(pagina, { demora: 600 });
    await botao("Sortear").click();
    await pagina.getByText("Vendo o que vem antes dele").waitFor();
    await mandar(pagina, { demora: 5 });
    await naPlaca(c, "Top Gun: Maverick");
    await pagina.getByText("Antes dele vem Top Gun: Ases Indomáveis, de 1986, que não está na sua lista.").waitFor();
    const ultimo = await pagina.evaluate(() => window.mentira.pedidos.at(-1));
    assert.ok(ultimo.pedido.includes('1. "Top Gun: Maverick" (filme, 2022)') && !ultimo.webSearch, "a pergunta é curta e sem pesquisa");
    await botao("Pôr Top Gun: Ases Indomáveis na lista").click();
    await naPlaca(c, "Top Gun: Ases Indomáveis");
    await pagina.getByText("Saiu Top Gun: Maverick, mas este vem antes.").waitFor();
    await c.fiscalizar("o que vem antes");
    await botao("Já vi este").click();
    await naPlaca(c, "Top Gun: Maverick");
    await pagina.locator('.acoes-do-sorteio a[href="https://www.paramountplus.com/br/movies/top-gun-maverick/"]').waitFor();
    const antes = await pedidos(pagina);
    await botao("Sortear outro").click();
    await naPlaca(c, "Top Gun: Maverick");
    assert.equal(await pedidos(pagina), antes, "a resposta ficou guardada");
    await c.fechar();
  });

  test("sem a resposta da sequência, o sorteio vale e diz o que não conseguiu ver", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await escolherStreamings(c, ["Netflix", "Prime Video"]);
    await porNaLista(c, "1917");
    await elo("Sortear").click();
    await mandar(pagina, { erro: "rate_limited", razao: "usage_limit" });
    await botao("Sortear").click();
    await naPlaca(c, "1917");
    await pagina.getByText("Não consegui ver se há outro antes deste.").waitFor();
    await c.fechar();
  });

  test("o Abrir: o Claude acha a página do título, só a do streaming certo serve, e a procura não se repete", async () => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const procuras = () => pagina.evaluate(() => window.mentira.procuras);
    await escolherStreamings(c, ["Netflix", "Prime Video"]);
    await mandar(pagina, { demoraDaPagina: 1500 });
    await porNaLista(c, "Hereditário", "La La Land: Cantando Estações");
    await elo(/^Hereditário,/, pagina.getByRole("list", { name: "Para ver" })).click();
    const linha = (servico) => pagina.locator(".onde li", { hasText: servico });
    await linha("Prime Video").getByText("Você assina · achando a página…").waitFor();
    assert.equal(await elo("Abrir Hereditário em Prime Video").getAttribute("href"), "https://www.primevideo.com/search?phrase=Heredit%C3%A1rio", "enquanto procura, já abre na busca");
    await c.fiscalizar("achando a página");
    await pagina.locator('.onde a[href="https://www.primevideo.com/detail/0MENTIRAMENTIRAMENTIRA0001"]').waitFor();
    await botao("Voltar").click();
    await elo(/^La La Land/, pagina.getByRole("list", { name: "Para ver" })).click();
    // A procura que não achou também fica guardada com o título.
    await pagina.waitForFunction(() => Object.values(JSON.parse(localStorage.getItem("banco-de-mentira"))).some((t) => /^La La Land/.test(t.titulo) && t.paginasEm));
    await linha("Netflix").getByText("Você assina · abre na busca").waitFor();
    assert.equal(await elo(/^Abrir La La Land/).getAttribute("href"), "https://www.netflix.com/search?q=La%20La%20Land%3A%20Cantando%20Esta%C3%A7%C3%B5es", "a matéria da Netflix não é a página do filme");
    assert.ok((await procuras()).every((p) => /^1\. .*: (Netflix|Prime Video)$/m.test(p)));

    await pagina.reload();
    await pagina.waitForTimeout(600);
    assert.deepEqual([await procuras(), await pagina.evaluate(() => window.mentira.ondes)], [[], []], "o que foi achado, e o que não foi, fica guardado");
    await botao("Voltar").click();
    await elo(/^Hereditário,/, pagina.getByRole("list", { name: "Para ver" })).click();
    assert.equal(await elo("Abrir Hereditário em Prime Video").getAttribute("href"), "https://www.primevideo.com/detail/0MENTIRAMENTIRAMENTIRA0001");
    await c.fechar();
  });

  test("a pergunta de quem volta do streaming vale no filme, e a série daqui, sem os episódios, segue com o Já vi", async () => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, contexto, botao, elo } = c;
    await contexto.route(/^https:\/\/(www\.netflix|play\.hbomax|www\.hbomax)\.com\//, (rota) => rota.fulfill({ contentType: "text/html", body: "" }));
    await escolherStreamings(c, ["Netflix", "HBO Max"]);
    await porNaLista(c, "Duna", "Dark");
    const pergunta = pagina.locator("#pergunta");
    const irEVoltarDepoisDe = async (minutos) => {
      const [janela] = await Promise.all([contexto.waitForEvent("page"), elo(/^Abrir/, pagina.locator("#ficha")).first().click()]);
      await janela.close();
      await pagina.evaluate((ms) => {
        const antes = Date.now;
        Date.now = () => antes() + ms;
        document.dispatchEvent(new Event("visibilitychange"));
      }, minutos * 60_000);
    };

    await elo(/^Dark,/).click();
    await elo(/^Abrir/, pagina.locator("#ficha")).first().waitFor();
    assert.equal(await pagina.getByRole("heading", { name: "Episódios" }).isHidden(), true);
    assert.equal(await botao("Já vi", pagina.locator("#ficha")).isVisible(), true);
    await irEVoltarDepoisDe(200);
    assert.equal(await pergunta.isHidden(), true, "sem saber o episódio, não há o que marcar");
    await botao("Voltar").click();

    await elo(/^Duna,/).click();
    await irEVoltarDepoisDe(200);
    await pergunta.getByText("Viu Duna até o fim?").waitFor();
    await c.fiscalizar("a pergunta, dentro do Claude");
    await botao("Vi", pergunta).click();
    await botao("Voltar").click();
    assert.deepEqual(await c.cartazes("Já vi"), ["Duna"]);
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
    await c.elo("Catálogos").click();
    const nosCatalogos = c.pagina.getByRole("searchbox", { name: "Buscar na Netflix" });
    await nosCatalogos.fill("dar");
    await c.pagina.evaluate(() => window.mentira.versaoNova()).catch(() => {});
    await c.botao('Procurar "dar" com o Claude').waitFor();
    assert.equal(await nosCatalogos.inputValue(), "dar");
    await c.elo("Minha lista").click();
    await c.botao('Procurar "a viagem de chi" com o Claude').waitFor();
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
