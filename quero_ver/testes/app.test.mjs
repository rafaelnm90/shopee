/** O app inteiro num celular emulado, do primeiro toque ao celular resetado. O servidor é o de verdade; o TMDB, de mentira. */

import assert from "node:assert/strict";
import { after, before, describe, test } from "node:test";
import { abrirCasa } from "./casa.mjs";
import { CHAVE, SENHA, abrirCelular, chromium, primeiraVez } from "./celular.mjs";

const UM_DIA = 86_400_000;
let navegador;
before(async () => (navegador = await chromium.launch()));
after(() => navegador.close());

/** Um teste com a própria casa: nada de um passa para o outro. */
const naCasa = (nome, funcao) => test(nome, async () => {
  const casa = await abrirCasa();
  try {
    await funcao(casa, (opcoes) => abrirCelular(navegador, casa, opcoes));
  } finally {
    await casa.fechar();
  }
});

/** Procura e põe na lista pela busca, com a tela da lista aberta. */
async function porNaLista({ pagina, botao }, ...nomes) {
  for (const nome of nomes) {
    await pagina.getByRole("searchbox").fill(nome);
    await botao(`Pôr ${nome} na lista`).click();
  }
  await botao("Limpar a busca").click();
}

/** Espera a mudança chegar ao servidor. */
const tudoSalvo = (pagina) => pagina.waitForFunction(() => localStorage.getItem("quero-ver:saida") === "[]");

describe("no celular", { concurrency: 4 }, () => {
  for (const tela of [[360, 640], [393, 852], [1280, 800]]) {
    naCasa(`da primeira vez até a lista cheia, em ${tela.join("x")}`, async (casa, abrir) => {
      const c = await abrir({ tela });
      const { pagina, botao, elo } = c;
      await pagina.getByLabel("Senha", { exact: true }).fill("curta");
      await c.fiscalizar("senha");
      await pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
      await botao("Criar a senha").click();
      await pagina.getByLabel("Chave da API").fill("uma-chave-que-nao-existe-no-tmdb");
      await botao("Conferir e guardar").click();
      await pagina.getByText("O TMDB não reconheceu essa chave").waitFor();
      await c.fiscalizar("chave");
      await pagina.getByLabel("Chave da API").fill(CHAVE);
      await botao("Conferir e guardar").click();
      await botao("Netflix").click();
      await botao("HBO Max").click();
      await c.fiscalizar("streamings");
      await botao("Pronto").click();
      await pagina.getByText("Sua lista está vazia").waitFor();
      await c.fiscalizar("lista vazia");

      await pagina.getByRole("searchbox").fill("du");
      await pagina.locator(".linha .placa", { hasText: "HBO Max" }).first().waitFor();
      await c.fiscalizar("busca");
      await botao("Pôr Duna na lista").click();
      await pagina.getByRole("status").getByText("Duna entrou na lista.").waitFor();
      await pagina.getByRole("searchbox").fill("fita do casamento");
      await pagina.getByText('Nada com o nome "fita do casamento".').waitFor();
      await botao("Cadastrar à mão").click();
      await c.fiscalizar("cadastro à mão");
      await pagina.getByLabel("Minutos").fill("95");
      await botao("Pôr na lista").click();
      assert.deepEqual(await c.cartazes("Títulos da lista"), ["fita do casamento", "Duna"]);

      await elo("Catálogos").click();
      await botao("Pôr Dark na lista").click();
      await c.fiscalizar("catálogo dos meus");
      await botao("Globoplay").click();
      await botao("Pôr Ainda Estou Aqui na lista").click();
      for (const nome of await c.cartazes("Títulos do catálogo")) assert.match(nome, /^(Cidade de Deus|Ainda Estou Aqui)/);
      await pagina.getByLabel("Outros streamings").selectOption({ label: "Oldflix" });
      await pagina.getByText("Oldflix não tem título com esses filtros.").waitFor();
      await elo("Minha lista").click();
      assert.deepEqual(await c.cartazes("Títulos da lista"), ["Ainda Estou Aqui", "Dark", "fita do casamento", "Duna"]);
      assert.equal(await c.letreiro(), "QUERO VER 3 filmes · 1 série");
      await c.fiscalizar("lista");

      await elo(/^Duna,/).click();
      await pagina.getByText("Conferido em").waitFor();
      await pagina.getByRole("heading", { name: "Parecidos" }).waitFor();
      assert.match(await pagina.locator(".onde").innerText(), /HBO Max\s+Você assina/);
      assert.equal(await elo("Abrir Duna em HBO Max").getAttribute("href"), "https://www.themoviedb.org/movie/438631/watch?locale=BR");
      await c.fiscalizar("ficha");
      await botao("Já vi").click();
      await botao("Voltar").click();
      await botao("Já vi 1").click();
      assert.deepEqual(await c.cartazes("Títulos da lista"), ["Duna"]);

      await elo("Ajustes").click();
      await pagina.getByText("Tudo salvo.").waitFor();
      await botao("Trocar a senha").click();
      await botao("Trocar a chave").click();
      await c.fiscalizar("ajustes");
      await c.fechar();
    });
  }

  naCasa("celular resetado: a senha certa traz a lista, os vistos e os streamings de volta", async (casa, abrir) => {
    const antigo = await abrir();
    await primeiraVez(antigo);
    await porNaLista(antigo, "Duna", "Dark");
    await antigo.elo(/^Dark,/).click();
    await antigo.botao("Já vi").click();
    await tudoSalvo(antigo.pagina);
    await antigo.fechar();

    const novo = await abrir();
    await novo.pagina.getByText("Entre com a sua senha").waitFor();
    await novo.pagina.getByLabel("Senha", { exact: true }).fill("não é essa");
    await novo.botao("Entrar").click();
    await novo.pagina.getByText("Senha errada.").waitFor();
    await novo.pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
    await novo.botao("Entrar").click();
    await novo.pagina.locator("#porta").waitFor({ state: "hidden" });
    assert.deepEqual(await novo.cartazes("Títulos da lista"), ["Duna"]);
    await novo.botao("Já vi 1").click();
    assert.deepEqual(await novo.cartazes("Títulos da lista"), ["Dark"]);
    await novo.elo("Catálogos").click();
    await novo.botao("Os meus").waitFor();
    await novo.fechar();
  });

  naCasa("sem internet: o app abre, a lista muda, e o que mudou vai sozinho quando ela volta", async (casa, abrir) => {
    const c = await abrir({ semInternet: true });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Dark");
    await tudoSalvo(pagina);
    await pagina.evaluate(() => navigator.serviceWorker.ready);
    casa.mundo.fora = true;
    await pagina.reload();
    await elo(/^Duna,/).click();
    await botao("Já vi").click();
    await botao("Voltar").click();
    assert.deepEqual(await c.cartazes("Títulos da lista"), ["Dark"]);
    await elo("Sortear").click();
    await botao("Sortear").click();
    await pagina.getByRole("heading", { name: "Dark" }).waitFor();
    await elo("Catálogos").click();
    await pagina.getByText("Sem internet agora. A sua lista continua aqui.").waitFor();
    await pagina.goto(`${casa.endereco}/#ajustes`);
    await pagina.getByText("1 mudança espera para ser salva. Sem internet agora; o app salva sozinho quando ela voltar.").waitFor();
    casa.mundo.fora = false;
    await pagina.evaluate(() => dispatchEvent(new Event("online")));
    await pagina.getByText("Tudo salvo.").waitFor();
    await c.fechar();
  });

  naCasa("o voltar do celular: da ficha para onde estava, das telas para a lista, e nunca para fora do app no meio", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Dark");
    const onde = () => pagina.evaluate(() => location.hash);
    await elo("Catálogos").click();
    await elo("Sortear").click();
    await elo("Catálogos").click();
    await elo(/^Parasita|^Barbie/).first().click();
    await pagina.getByRole("heading", { name: "Parecidos" }).waitFor();
    await pagina.getByRole("list", { name: "Parecidos" }).getByRole("link").first().click();
    await pagina.goBack();
    await pagina.goBack();
    assert.equal(await onde(), "#catalogos");
    assert.ok(await pagina.locator("#ficha").isHidden());
    await pagina.goBack();
    await pagina.getByRole("list", { name: "Títulos da lista" }).waitFor();
    assert.equal((await c.cartazes("Títulos da lista")).length, 2);

    // Direto numa ficha, como quem abre um endereço guardado: o voltar da tela leva à lista, e não para fora.
    const outra = await c.contexto.newPage();
    await outra.goto(`${casa.endereco}/#t-filme-438631`);
    await outra.getByRole("heading", { name: "Duna", exact: true }).waitFor();
    await outra.getByRole("button", { name: "Voltar" }).click();
    await outra.locator("#ficha").waitFor({ state: "hidden" });
    assert.match(outra.url(), /#lista$/);
    await c.fechar();
  });

  naCasa("o sorteio tira da lista, respeita os filtros e passa por todos antes de repetir", async (casa, abrir) => {
    const c = await abrir({ movimento: true });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await elo("Sortear").click();
    await pagina.getByText("Sua lista está vazia").last().waitFor();
    await elo("Minha lista").click();
    await porNaLista(c, "Duna", "Dark", "Succession");
    await elo("Sortear").click();
    await pagina.getByText("3 títulos no sorteio").waitFor();
    await botao("Sortear").click();
    // Um segundo toque com a fita correndo não começa outro sorteio.
    assert.ok(await pagina.locator(".comando button").isDisabled());
    await botao("Sortear outro").waitFor();
    const nome = await pagina.locator(".letreiro:visible h1").getAttribute("aria-label");
    assert.ok(["Duna", "Dark", "Succession"].includes(nome), nome);
    assert.equal(await pagina.locator(".escolhido").getAttribute("href"), await elo("Ver a ficha").getAttribute("href"));
    // O escolhido para bem no meio da moldura.
    const [quadro, fita] = await Promise.all([".escolhido", ".fita"].map((s) => pagina.locator(s).boundingBox()));
    assert.ok(Math.abs(quadro.x + quadro.width / 2 - (fita.x + fita.width / 2)) < 1.5);
    await c.fiscalizar("sorteado");
    await pagina.locator(".escolhido").click();
    await pagina.locator("#ficha").getByRole("heading", { name: nome, exact: true }).waitFor();
    await botao("Voltar").click();

    await pagina.emulateMedia({ reducedMotion: "reduce" });
    const sairam = new Set([nome]);
    for (let i = 0; i < 2; i++) {
      const antes = await pagina.locator(".letreiro:visible h1").getAttribute("aria-label");
      await botao("Sortear outro").click();
      await pagina.waitForFunction((a) => ![a, "Hoje tem..."].includes([...document.querySelectorAll(".letreiro h1")].find((el) => el.checkVisibility()).getAttribute("aria-label")), antes);
      sairam.add(await pagina.locator(".letreiro:visible h1").getAttribute("aria-label"));
    }
    assert.equal(sairam.size, 3);
    await pagina.locator("[aria-label=Sorteio]").getByLabel("Tipo").selectOption({ label: "Filmes" });
    await pagina.getByText("1 título no sorteio").waitFor();
    await botao("Sortear").click();
    await pagina.getByRole("heading", { name: "Duna", exact: true }).waitFor();

    await botao("Dos catálogos").click();
    await botao("Sortear").click();
    await elo("Ver a ficha").waitFor();
    const achado = await pagina.locator(".letreiro:visible h1").getAttribute("aria-label");
    assert.notEqual(achado, "Duna");
    assert.match(await c.letreiro(), /Filme · \dh\d\d · (Netflix|HBO Max)$/);
    await c.fechar();
  });

  naCasa("o título que chega num streaming da pessoa ganha o selo e o aviso", async (casa, abrir) => {
    const c = await abrir();
    const { pagina } = c;
    await primeiraVez(c, { assina: ["Netflix"] });
    await porNaLista(c, "Duna");
    await pagina.locator(".rodape", { hasText: "HBO Max" }).waitFor();
    await tudoSalvo(pagina);
    casa.mundo.mudar[438631] = { 8: [8] };
    await pagina.evaluate((dias) => {
      const itens = JSON.parse(localStorage.getItem("quero-ver:itens"));
      itens["titulos/filme-438631"].dados.ondeEm -= dias;
      localStorage.setItem("quero-ver:itens", JSON.stringify(itens));
    }, 4 * UM_DIA);
    await pagina.reload();
    await pagina.getByText("Chegou no que você assina: Duna (Netflix)").waitFor();
    assert.equal(await pagina.locator(".selo").innerText(), "Chegou");
    assert.equal(await pagina.locator(".rodape").innerText(), "Netflix");
    await c.fechar();
  });

  naCasa("o Compartilhar de outro aplicativo abre a busca com o nome", async (casa, abrir) => {
    const c = await abrir();
    await primeiraVez(c);
    await tudoSalvo(c.pagina);
    await c.pagina.goto(`${casa.endereco}/?texto=${encodeURIComponent('Dê uma olhada em "Dark" na Netflix https://www.netflix.com/title/80100172')}`);
    await c.botao("Pôr Dark na lista").waitFor();
    assert.equal(await c.pagina.getByRole("searchbox").inputValue(), "Dark");
    assert.equal(new URL(c.pagina.url()).search, "");
    await c.fechar();
  });

  naCasa("a cópia da lista sai de um lugar e entra no outro, e os trazidos do Claude viram os do TMDB", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao } = c;
    await primeiraVez(c);
    await pagina.goto(`${casa.endereco}/#ajustes`);
    await pagina.getByLabel("Trazer uma cópia").fill(JSON.stringify({ app: "quero-ver", versao: 1, titulos: [
      { id: "claude-duna-2021", tipo: "filme", titulo: "Duna", ano: 2021, estado: "quero", adicionado: 5 },
      { id: "claude-dark-2017", tipo: "serie", titulo: "Dark", ano: 2017, estado: "visto", adicionado: 6, vistoEm: 7 },
    ] }));
    await botao("Trazer o texto").click();
    await pagina.getByText("2 títulos ganharam o pôster e a ficha do TMDB.").waitFor();
    await botao("Copiar a lista").click();
    await pagina.getByText("Lista copiada.").waitFor();
    const copia = JSON.parse(await pagina.evaluate(() => navigator.clipboard.readText()));
    assert.deepEqual(copia.titulos.map((t) => [t.id, t.estado]), [["filme-438631", "quero"], ["serie-70523", "visto"]]);
    assert.ok(!JSON.stringify(copia).includes(CHAVE));
    await pagina.getByLabel("Trazer uma cópia").fill("oi");
    await botao("Trazer o texto").click();
    await pagina.getByText("Esse texto não é uma cópia do Quero Ver.").waitFor();
    await c.fechar();
  });

  naCasa("trocar a senha tira os outros aparelhos, e sair limpa este", async (casa, abrir) => {
    const [a, b] = [await abrir(), await abrir()];
    await primeiraVez(a);
    await porNaLista(a, "Duna");
    await tudoSalvo(a.pagina);
    await b.pagina.reload();
    await b.pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
    await b.botao("Entrar").click();
    await b.elo(/^Duna,/).waitFor();

    await a.pagina.goto(`${casa.endereco}/#ajustes`);
    await a.botao("Trocar a senha").click();
    await a.pagina.getByLabel("Senha atual").fill(SENHA);
    await a.pagina.getByLabel("Senha nova").fill("outra senha boa");
    await a.botao("Trocar a senha").last().click();
    await a.pagina.getByText("Senha trocada.").waitFor();

    await b.pagina.reload();
    await b.pagina.getByText("Entre com a sua senha").waitFor();
    await b.pagina.getByLabel("Senha", { exact: true }).fill("outra senha boa");
    await b.botao("Entrar").click();
    await b.elo(/^Duna,/).waitFor();

    await a.botao("Sair deste celular").click();
    await a.pagina.getByText("Entre com a sua senha").waitFor();
    assert.equal(await a.pagina.evaluate(() => Object.keys(localStorage).filter((k) => /itens|saida|ate|chave/.test(k)).length), 0);
    await a.fechar();
    await b.fechar();
  });

  naCasa("sem a chave do TMDB, dá para cadastrar à mão e pôr a chave depois", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
    await botao("Criar a senha").click();
    await botao("Fazer isso depois").click();
    await botao("Netflix").click();
    await botao("Mercado Play").click();
    await botao("Pronto").click();
    await pagina.getByRole("searchbox").fill("Duna");
    await botao("Cadastrar à mão").click();
    await pagina.getByLabel("Onde está").selectOption({ label: "HBO Max" });
    await botao("Pôr na lista").click();
    await elo("Catálogos").click();
    await pagina.getByRole("heading", { name: "Falta a chave do TMDB" }).waitFor();
    await elo("Pôr a chave").click();
    await pagina.getByLabel("Chave da API").fill(CHAVE);
    await botao("Conferir e guardar").click();
    await pagina.getByText("Chave guardada.").waitFor();
    await elo("Catálogos").click();
    await botao("Pôr Dark na lista").waitFor();
    // O TMDB não acompanha todo streaming: a tela diz isso, e não que ele está vazio.
    await botao("Mercado Play").click();
    await pagina.getByRole("heading", { name: "Mercado Play não tem catálogo aqui" }).waitFor();
    await c.fiscalizar("streaming sem catálogo");
    await elo("Ir para a busca").click();
    await pagina.getByRole("searchbox").waitFor();
    await c.fechar();
  });
});
