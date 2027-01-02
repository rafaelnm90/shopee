/** O app inteiro num celular emulado, do primeiro toque ao celular resetado. O servidor é o de verdade; o TMDB, de mentira. */

import assert from "node:assert/strict";
import { after, before, describe, test } from "node:test";
import { isDeepStrictEqual } from "node:util";
import { marcaDe } from "../ferramentas/versao.mjs";
import { DA_IA, abrirCasa } from "./casa.mjs";
import { CHAVE, SENHA, abrirCelular, chromium, daVez, escolherStreamings, filtrarSorteio, irAoStreaming, oferecerInstalar, porNaLista, primeiraVez, tudoSalvo, voltarDepoisDe } from "./celular.mjs";
import { CHAVE_DOS_LINKS, haDias } from "./tmdb_de_mentira.mjs";

const UM_DIA = 86_400_000;
const CONVITE = "0123456789abcdef0123456789abcdef";
let navegador;
before(async () => (navegador = await chromium.launch()));
after(() => navegador.close());

/** Um teste com a própria casa: nada de um passa para o outro. O que fica preso acaba num minuto, para a rodada dizer qual foi. */
const naCasa = (nome, funcao, opcoesDaCasa) => test(nome, { timeout: 60_000 }, async () => {
  const casa = await abrirCasa(opcoesDaCasa);
  try {
    await funcao(casa, (opcoes) => abrirCelular(navegador, casa, opcoes));
  } finally {
    await casa.fechar();
  }
});

/**
 * Confere o Onde assistir da ficha aberta: em cada linha, o lugar, o que está escrito e se o botão está aceso. Vale quando as linhas param
 * de mudar: a ficha nova chega depois da guardada, e a cada uma o app procura as páginas que faltam.
 */
async function conferirOnde(pagina, esperadas, porque) {
  const ler = () => pagina.locator(".onde li").evaluateAll((linhas) => linhas.map((li) => [
    li.querySelector("strong").innerText, li.querySelector(".apoio").innerText, Boolean(li.querySelector("a")?.matches(".aceso")),
  ]));
  let vistas = null;
  for (let vez = 0; vez < 50; vez++) {
    const agora = await ler();
    if (isDeepStrictEqual(agora, esperadas) && isDeepStrictEqual(agora, vistas)) return;
    vistas = agora;
    await pagina.waitForTimeout(200);
  }
  assert.deepEqual(vistas, esperadas, porque);
}

/** O texto sem as quebras de linha nem os espaços que não se partem. */
const emUmaLinha = (texto) => texto.replace(/\s+/g, " ");

/** O dia de `n` dias atrás como o app o escreve: "25/12". */
const diaEMes = (n) => haDias(n).split("-").slice(1).reverse().join("/");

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
      await pagina.getByText("Sua prateleira está vazia").waitFor();
      await pagina.getByRole("heading", { name: "Nos seus streamings" }).waitFor();
      await c.fiscalizar("prateleira vazia");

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
      assert.deepEqual(await c.cartazes("Para ver"), ["fita do casamento", "Duna"]);

      await elo("Catálogos").click();
      await botao("Pôr Dark na lista").click();
      await c.fiscalizar("catálogo dos meus");
      await botao("Globoplay").click();
      await botao("Pôr Ainda Estou Aqui na lista").click();
      for (const nome of await c.cartazes("Títulos do catálogo")) assert.match(nome, /^(Cidade de Deus|Ainda Estou Aqui)/);
      await pagina.getByLabel("Outros streamings").selectOption({ label: "Oldflix" });
      await pagina.getByText("Oldflix não tem título com esses filtros.").waitFor();
      await elo("Minha lista").click();
      assert.deepEqual(await c.cartazes("Para ver"), ["Ainda Estou Aqui", "Dark", "fita do casamento", "Duna"]);
      await pagina.getByRole("heading", { name: "Para ver — 4 títulos" }).waitFor();
      await pagina.getByRole("heading", { name: "Você também pode gostar" }).waitFor();
      assert.equal(await c.letreiro(), "LOCADORA QUERO VER");
      await c.fiscalizar("prateleiras");

      await elo(/^Duna,/).click();
      await pagina.getByText("Conferido hoje").waitFor();
      await pagina.getByRole("heading", { name: "Parecidos" }).waitFor();
      assert.match(await pagina.locator(".onde.tem").innerText(), /HBO Max\s+Você assina/);
      assert.equal(await elo("Abrir Duna em HBO Max").getAttribute("href"), "https://play.hbomax.com/movie/e7dc7b3a-a494-4ef1-8107-f4308aa6bbf7");
      await c.fiscalizar("ficha");
      await botao("Já vi").click();
      await botao("Voltar").click();
      assert.deepEqual(await c.cartazes("Já vi"), ["Duna"]);
      await c.fiscalizar("prateleiras com os vistos");
      await elo("Ver tudo o que já vi").click();
      assert.deepEqual(await c.cartazes("Títulos da lista"), ["Duna"]);
      await botao("Para ver 3").click();
      assert.deepEqual(await c.cartazes("Títulos da lista"), ["Ainda Estou Aqui", "Dark", "fita do casamento"]);
      await c.fiscalizar("estante");
      await botao("Assistindo 0").click();
      await pagina.getByText("Nada começado por enquanto").waitFor();
      await c.fiscalizar("a estante de quem não começou nada");
      await botao("Voltar").click();

      await elo("Ajustes").click();
      await pagina.getByText("Tudo salvo.").waitFor();
      await botao("Trocar a senha").click();
      await botao("Trocar a chave").click();
      await c.fiscalizar("ajustes");
      await c.fechar();
    });
  }

  naCasa("a lista de todos os streamings fica aberta enquanto a pessoa acende quantos quiser", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao } = c;
    const lista = pagina.getByRole("dialog", { name: "Todos os streamings" });
    const placas = pagina.getByRole("group", { name: "Streamings que você assina" });
    const nomes = () => lista.locator(".streaming:visible strong").allInnerTexts();
    const acesos = (onde) => onde.locator('[aria-pressed="true"]').allInnerTexts().then((textos) => textos.map((t) => t.trim()));
    await pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
    await botao("Criar a senha").click();
    await pagina.getByLabel("Chave da API").fill(CHAVE);
    await botao("Conferir e guardar").click();
    await botao("Netflix", placas).click();

    await botao("Ver todos os streamings").click();
    await botao("Oldflix", lista).waitFor();
    assert.deepEqual(await acesos(lista), ["Netflix"], "o que já estava aceso vem aceso");
    const todos = await nomes();
    const [oDela, ...outros] = todos;
    assert.equal(oDela, "Netflix", "o que ela assina vem primeiro");
    assert.deepEqual(outros, [...outros].sort((a, b) => a.localeCompare(b, "pt-BR")));
    // O Mercado Play não é do TMDB, e o Plex não é de fábrica: a lista tem os dois.
    for (const nome of ["Mercado Play", "Plex", "Pluto TV"]) assert.ok(todos.includes(nome), nome);
    await c.fiscalizar("todos os streamings");
    for (const nome of ["Plex", "Oldflix", "Crunchyroll"]) await botao(nome, lista).click();
    assert.ok(await lista.isVisible(), "a lista não sai a cada toque");
    assert.deepEqual(await acesos(lista), ["Netflix", "Crunchyroll", "Oldflix", "Plex"], "o que ela acende não muda de lugar debaixo do dedo");

    const busca = lista.getByRole("searchbox", { name: "Procurar streaming pelo nome" });
    for (const jeito of ["pluto", "PLUTOTV"]) {
      await busca.fill(jeito);
      assert.deepEqual(await nomes(), ["Pluto TV"], jeito);
    }
    await botao("Pluto TV", lista).click();
    await busca.fill("locadora da esquina");
    await lista.getByText('Nenhum streaming com o nome "locadora da esquina".').waitFor();
    assert.deepEqual(await nomes(), []);
    await botao("Limpar a busca", lista).click();
    assert.deepEqual(await nomes(), todos);
    await botao("Fechar a lista").click();
    await lista.waitFor({ state: "hidden" });
    // Fechada a lista, os de fora de fábrica ganham a placa deles; o navegador avisa que ela fechou um instante depois.
    await botao("Oldflix", placas).waitFor();
    assert.deepEqual(await acesos(placas), ["Netflix", "Crunchyroll", "Pluto TV", "Plex", "Oldflix"]);
    await botao("Pronto").click();
    await pagina.locator("#porta").waitFor({ state: "hidden" });
    assert.deepEqual(await pagina.evaluate(async () => (await import("/js/nucleo.js")).estado.ajustes.meus), ["netflix", "x-plex", "x-oldflix", "crunchyroll", "pluto"]);
    await c.fechar();
  });

  naCasa("nos ajustes, cada toque na lista de streamings já fica salvo, e ela sai de todo jeito que a pessoa tentar", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const lista = pagina.getByRole("dialog", { name: "Todos os streamings" });
    const placas = pagina.getByRole("group", { name: "Streamings que você assina" });
    const meus = () => pagina.evaluate(async () => (await import("/js/nucleo.js")).estado.ajustes.meus);
    await primeiraVez(c, { assina: ["Netflix"] });
    await elo("Ajustes").click();
    const abrirLista = async () => {
      await botao("Ver todos os streamings").click();
      await lista.waitFor();
    };
    await abrirLista();
    await botao("Plex", lista).click();
    assert.deepEqual(await meus(), ["netflix", "x-plex"]);
    await botao("Voltar", lista).click();
    await lista.waitFor({ state: "hidden" });
    await botao("Plex", placas).waitFor();

    // A placa apagada fica no lugar, para quem errou o toque, e sai quando a lista fecha.
    await botao("Plex", placas).click();
    assert.deepEqual([await meus(), await botao("Plex", placas).getAttribute("aria-pressed")], [["netflix"], "false"]);
    await abrirLista();
    await pagina.keyboard.press("Escape");
    await lista.waitFor({ state: "hidden" });
    await botao("Plex", placas).waitFor({ state: "detached" });

    await abrirLista();
    await pagina.evaluate(() => (location.hash = "#lista"));
    await lista.waitFor({ state: "hidden" });
    await elo("Catálogos").click();
    await botao("Pôr Dark na lista").waitFor();
    await tudoSalvo(pagina);
    await c.fechar();
  });

  naCasa("a lista de todos os streamings sem a resposta do TMDB: os que o app conhece e o recado", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const lista = pagina.getByRole("dialog", { name: "Todos os streamings" });
    await primeiraVez(c, { assina: ["Netflix"] });
    await pagina.route("**/api/tmdb/watch/providers/**", (rota) => rota.fulfill({ status: 502, json: { erro: "fora" } }));
    await pagina.reload();
    await elo("Ajustes").click();
    await botao("Ver todos os streamings").click();
    await lista.getByText("Os outros não vieram agora.").waitFor();
    await botao("Pluto TV", lista).click();
    assert.equal(await botao("Plex", lista).count(), 0);
    await c.fiscalizar("a lista sem a resposta");
    await pagina.unroute("**/api/tmdb/watch/providers/**");
    await botao("Fechar a lista").click();
    await botao("Ver todos os streamings").click();
    await botao("Plex", lista).waitFor();
    assert.equal(await lista.getByText("Os outros não vieram agora.").count(), 0);
    await c.fechar();
  });

  naCasa("celular resetado: a senha certa traz a lista, os vistos e os streamings de volta", async (casa, abrir) => {
    const antigo = await abrir();
    await primeiraVez(antigo);
    await porNaLista(antigo, "Duna", "Dark");
    await antigo.elo(/^Dark,/).click();
    await antigo.botao("Já vi tudo").click();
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
    assert.deepEqual(await novo.cartazes("Para ver"), ["Duna"]);
    assert.deepEqual(await novo.cartazes("Já vi"), ["Dark"]);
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
    assert.deepEqual(await c.cartazes("Para ver"), ["Dark"]);
    await elo("Sortear").click();
    await botao("Sortear").click();
    await pagina.getByRole("heading", { name: "Dark" }).waitFor();
    await elo("Catálogos").click();
    await pagina.getByRole("region", { name: "Catálogos" }).getByText("Sem internet agora. A sua lista continua aqui.").waitFor();
    await pagina.goto(`${casa.endereco}/#ajustes`);
    await pagina.getByText("1 mudança espera para ser salva. Sem internet agora; o app salva sozinho quando ela voltar.").waitFor();
    casa.mundo.fora = false;
    await pagina.evaluate(() => dispatchEvent(new Event("online")));
    await pagina.getByText("Tudo salvo.").waitFor();
    await c.fechar();
  });

  naCasa("publicação pela metade: o celular não guarda arquivos de duas versões, e troca quando a nova chega inteira", async (casa, abrir) => {
    const c = await abrir({ semInternet: true });
    const { pagina } = c;
    const { arquivos } = casa.mundo;
    await primeiraVez(c);
    await tudoSalvo(pagina);
    await pagina.evaluate(() => navigator.serviceWorker.ready);
    const cheias = () => pagina.evaluate(async () => {
      const cascas = (await caches.keys()).filter((nome) => nome.startsWith("casca-"));
      const quantos = await Promise.all(cascas.map(async (nome) => (await (await caches.open(nome)).keys()).length));
      return cascas.filter((_, i) => quantos[i]);
    });
    /** O que o Chrome faz quando a pessoa abre o app de novo: procura versão nova. Devolve se ela entrou ou foi desfeita. */
    const procurar = () => pagina.evaluate(async () => {
      const registro = await navigator.serviceWorker.ready;
      return new Promise((fim) => {
        registro.addEventListener("updatefound", () => {
          const nova = registro.installing;
          nova.addEventListener("statechange", () => ["activated", "redundant"].includes(nova.state) && fim(nova.state));
        }, { once: true });
        registro.update();
      });
    });
    const [antes] = await cheias();

    const velho = arquivos["/js/vendo.js"].corpo;
    const novo = Buffer.concat([velho, Buffer.from("// a versão nova\n")]);
    const sw = arquivos["/sw.js"].corpo.toString().replace(marcaDe(velho), marcaDe(novo)).replace(antes.replace("casca-", ""), "nova");
    arquivos["/sw.js"] = { corpo: Buffer.from(sw), marca: "sw-novo" };
    assert.equal(await procurar(), "redundant");
    assert.deepEqual(await cheias(), [antes]);

    arquivos["/js/vendo.js"] = { corpo: novo, marca: "vendo-novo" };
    assert.equal(await procurar(), "activated");
    assert.deepEqual(await cheias(), ["casca-nova"]);
    casa.mundo.fora = true;
    await pagina.reload();
    await c.elo("Ajustes").waitFor();
    await c.fechar();
  });

  naCasa("a versão nova entra sozinha: na hora em quem acabou de abrir, e depois, sem perder o que a pessoa escrevia", async (casa, abrir) => {
    const c = await abrir({ semInternet: true });
    const { pagina, botao, elo } = c;
    const { arquivos } = casa.mundo;
    /** Põe no ar uma versão em que a página diz o próprio nome. */
    function publicar(nome) {
      const velho = arquivos["/app.js"].corpo;
      const novo = Buffer.concat([velho, Buffer.from(`document.documentElement.dataset.versao = "${nome}";\n`)]);
      const sw = arquivos["/sw.js"].corpo.toString().replace(marcaDe(velho), marcaDe(novo)).replace(/^const VERSAO = .*$/m, `const VERSAO = "${nome}";`);
      arquivos["/app.js"] = { corpo: novo, marca: `app-${nome}` };
      arquivos["/sw.js"] = { corpo: Buffer.from(sw), marca: `sw-${nome}` };
    }
    const naTela = () => pagina.evaluate(() => document.documentElement.dataset.versao);
    // Baixar o app inteiro e recarregar leva segundos; com os outros testes rodando junto, quase dez.
    const chegar = (nome) => pagina.waitForFunction((v) => document.documentElement.dataset.versao === v, nome, { timeout: 25_000 });
    /** Sai uma versão, a pessoa volta ao app `minutos` depois, e a página que estava aberta fica sabendo dela. */
    async function sairComOAppAberto(nome, minutos) {
      publicar(nome);
      await pagina.evaluate(() => navigator.serviceWorker.addEventListener("controllerchange", () => (window.soube = true), { once: true }));
      await voltarDepoisDe(pagina, minutos);
      await pagina.waitForFunction(() => window.soube);
    }
    await primeiraVez(c);
    await tudoSalvo(pagina);
    await pagina.evaluate(() => navigator.serviceWorker.ready);
    await elo("Catálogos").click();
    // Com os pedidos interceptados, o Chromium instala a versão de novo a cada recarga e segura a página até ela entrar, o que às vezes
    // não acontece nunca. O Chrome de quem usa não faz isso: daqui em diante, aqui também não.
    await c.contexto.unrouteAll();

    publicar("segunda");
    await pagina.reload();
    await chegar("segunda");
    assert.equal(await pagina.evaluate(() => location.hash), "#catalogos", "a página volta no mesmo lugar");

    // Com o app aberto, ele procura quando volta à frente, de 10 em 10 minutos no máximo. A pessoa já mexia, e vai fazer uma busca.
    await elo("Minha lista").click();
    await pagina.evaluate(() => {
      const { prototype } = ServiceWorkerRegistration;
      const { update } = prototype;
      window.procuras = 0;
      prototype.update = function () {
        window.procuras++;
        return update.call(this);
      };
    });
    await voltarDepoisDe(pagina, 5);
    await sairComOAppAberto("terceira", 6);
    assert.equal(await pagina.evaluate(() => window.procuras), 1);
    const busca = pagina.locator("#busca-lista");
    await busca.fill("du");
    await elo(/^Duna/).first().click();
    await botao("Voltar").click();
    assert.deepEqual([await naTela(), await busca.inputValue()], ["segunda", "du"]);
    await botao("Limpar a busca").click();
    assert.equal(await naTela(), "segunda", "sem mudar de tela, nada pisca");
    await elo("Sortear").click();
    await chegar("terceira");
    assert.equal(await pagina.evaluate(() => location.hash), "#sorteio");

    // Quem sai do app encontra a versão nova na volta, tenha ela chegado antes ou depois.
    const irEmbora = () => pagina.evaluate(() => {
      Object.defineProperty(document, "hidden", { value: true });
      document.dispatchEvent(new Event("visibilitychange"));
    });
    await elo("Catálogos").click();
    await sairComOAppAberto("quarta", 25);
    assert.equal(await naTela(), "terceira");
    await irEmbora();
    await chegar("quarta");
    await elo("Minha lista").click();
    publicar("quinta");
    await voltarDepoisDe(pagina, 40);
    await irEmbora();
    await chegar("quinta");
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
    await pagina.getByRole("list", { name: "Para ver" }).waitFor();
    assert.equal((await c.cartazes("Para ver")).length, 2);

    // Da estante para a ficha e de volta, uma tela por vez.
    await elo("Ver tudo o que quero ver").click();
    await pagina.getByRole("list", { name: "Títulos da lista" }).getByRole("link").first().click();
    await pagina.goBack();
    await pagina.getByRole("list", { name: "Títulos da lista" }).waitFor();
    assert.equal(await onde(), "#estante");
    await pagina.goBack();
    await pagina.getByRole("list", { name: "Para ver" }).waitFor();

    // Quem volta e abre a mesma ficha logo em seguida fica nela.
    await elo(/^Duna,/).click();
    await botao("Voltar").waitFor();
    const ficha = await onde();
    assert.equal(await pagina.evaluate(async (ficha) => {
      const voltou = new Promise((pronto) => addEventListener("hashchange", pronto, { once: true }));
      document.querySelector('#ficha [aria-label="Voltar"]').click();
      await voltou;
      location.hash = ficha;
      await new Promise((pronto) => setTimeout(pronto, 400));
      return location.hash;
    }, ficha), ficha);

    // Direto numa ficha, como quem abre um endereço guardado: o voltar da tela leva à lista, e não para fora.
    const outra = await c.contexto.newPage();
    await outra.goto(`${casa.endereco}/#t-filme-438631`);
    await outra.getByRole("heading", { name: "Duna", exact: true }).waitFor();
    await outra.getByRole("button", { name: "Voltar", exact: true }).click();
    await outra.locator("#ficha").waitFor({ state: "hidden" });
    assert.match(outra.url(), /#lista$/);
    await c.fechar();
  });

  naCasa("as sugestões saem da lista da pessoa, entram nela com um toque e valem por um dia", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    // Com a lista vazia, a prateleira mostra o que os streamings dela têm.
    await pagina.getByRole("heading", { name: "Nos seus streamings" }).waitFor();
    await porNaLista(c, "Duna", "Dark");
    await pagina.getByRole("heading", { name: "Você também pode gostar" }).waitFor();
    // As de antes ficam na prateleira até as novas chegarem.
    await pagina.waitForFunction(() => !document.querySelector('ul[aria-label="Você também pode gostar"] [aria-label^="Succession 2"]'));
    const sugestoes = await c.cartazes("Você também pode gostar");
    assert.ok(sugestoes.length > 5 && !sugestoes.includes("Duna") && !sugestoes.includes("Dark"), sugestoes.join());
    const recomendados = () => casa.mundo.pedidos.filter((p) => /^GET \/api\/tmdb\/(movie|tv)\/\d+\/recommendations/.test(p)).length;
    assert.equal(recomendados(), 2, "uma pergunta para cada título da lista");

    // A que entra na lista fica onde está até a pessoa voltar: ela pode estar olhando as vizinhas.
    const [primeira] = sugestoes;
    await botao(`Pôr ${primeira} na lista`).click();
    await botao(`Tirar ${primeira} da lista`).waitFor();
    assert.deepEqual(await c.cartazes("Você também pode gostar"), sugestoes);
    assert.deepEqual(await c.cartazes("Para ver"), [primeira, "Dark", "Duna"]);
    await elo("Sortear").click();
    await elo("Minha lista").click();
    await pagina.waitForFunction((nome) => ![...document.querySelectorAll('ul[aria-label="Você também pode gostar"] .cartao')].some((e) => e.getAttribute("aria-label").startsWith(nome)), primeira);

    // A lista mudou, então as de agora são outras: uma pergunta por título, de novo.
    await pagina.waitForFunction(() => JSON.parse(localStorage.getItem("quero-ver:catalogos")).sugestoes.chave.split(",").length === 5);
    const antes = recomendados();
    assert.equal(antes, 5);
    await pagina.reload();
    await pagina.getByRole("list", { name: "Você também pode gostar" }).getByRole("link").first().waitFor();
    await elo("Catálogos").click();
    await elo("Minha lista").click();
    await pagina.getByRole("list", { name: "Você também pode gostar" }).getByRole("link").first().waitFor();
    assert.equal(recomendados(), antes, "no mesmo dia e com a mesma lista, valem as guardadas");
    await c.fechar();
  });

  /* Decisão do Rafael: README.md, 02/01/2027, Gostei e Não gostei. */
  naCasa("Gostei e Não gostei, na ficha do que ela viu: as sugestões mudam na hora, e o mesmo toque de novo tira", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Fleabag");
    const ficha = pagina.locator("#ficha");
    /** O tipo de cada sugestão. O TMDB de mentira recomenda outros filmes a quem viu um filme, e outras séries a quem viu uma série. */
    const sugeridos = () => pagina.locator('ul[aria-label="Você também pode gostar"] a').evaluateAll((elos) => elos.map((e) => e.hash.match(/filme|serie/)[0]));
    const ate = async (quais) => {
      await pagina.waitForFunction(([filmes, series]) => {
        const tipos = [...document.querySelectorAll('ul[aria-label="Você também pode gostar"] a')].map((e) => e.hash.match(/filme|serie/)[0]);
        return tipos.length > 3 && tipos.includes("filme") === filmes && tipos.includes("serie") === series;
      }, quais);
      return sugeridos();
    };
    await ate([true, true]);
    await elo(/^Duna,/).click();
    await ficha.locator(".creditos").waitFor();
    assert.equal(await botao("Gostei", ficha).count(), 0, "só se pergunta do que ela viu");
    await botao("Já vi", ficha).click();
    await botao("Não gostei", ficha).click();
    await pagina.getByText("Vou sugerir menos títulos como Duna.").waitFor();
    const aceso = (nome) => botao(nome, ficha).getAttribute("aria-pressed");
    assert.deepEqual([await aceso("Gostei"), await aceso("Não gostei")], ["false", "true"]);
    await c.fiscalizar("a ficha com o Não gostei");
    await botao("Voltar").click();
    await ate([false, true]);

    await elo(/^Duna,/).first().click();
    await ficha.locator(".creditos").waitFor();
    await botao("Gostei", ficha).click();
    await pagina.getByText("Vou sugerir mais títulos como Duna.").waitFor();
    assert.deepEqual([await aceso("Gostei"), await aceso("Não gostei")], ["true", "false"]);
    await botao("Voltar").click();
    const tipos = await ate([true, true]);
    assert.deepEqual(tipos.slice(0, 3), ["filme", "filme", "filme"]);
    await pagina.getByText("Porque você gostou de Duna.").waitFor();
    await c.fiscalizar("as sugestões pelo que ela gostou");

    await elo(/^Duna,/).first().click();
    await ficha.locator(".creditos").waitFor();
    await botao("Gostei", ficha).click();
    assert.deepEqual([await aceso("Gostei"), await aceso("Não gostei")], ["false", "false"]);
    await botao("Voltar").click();
    await pagina.getByText("Porque você gostou de Duna.").waitFor({ state: "hidden" });
    // Da série que ela ainda está vendo também: não precisa chegar ao fim para saber.
    await elo(/^Fleabag,/).first().click();
    await ficha.locator(".creditos").waitFor();
    assert.equal(await botao("Gostei", ficha).count(), 0);
    await botao("Vi este", ficha).click();
    await botao("Gostei", ficha).waitFor();
    await c.fechar();
  });

  naCasa("a tela inicial pergunta se ela gostou do último que viu: a resposta ou o X encerram, e ninguém pergunta dos de antes", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Barbie", "Fleabag");
    const ficha = pagina.locator("#ficha");
    const pergunta = pagina.locator(".novidades", { hasText: "Gostou?" });
    const jaViu = async (nome) => {
      await elo(nome).first().click();
      await ficha.locator(".creditos").waitFor();
      await botao("Já vi", ficha).click();
      await botao("Voltar").click();
    };
    await jaViu(/^Duna,/);
    await jaViu(/^Barbie,/);
    await pergunta.getByText("Você viu Barbie. Gostou?").waitFor();
    await c.fiscalizar("a pergunta do que ela achou");
    await botao("Agora não", pergunta).click();
    await pergunta.waitFor({ state: "hidden" });
    await tudoSalvo(pagina);
    await pagina.reload();
    await elo(/^Fleabag,/).first().waitFor();
    assert.equal(await pergunta.count(), 0, "nem do Barbie de novo, nem da Duna, que ela viu antes");

    await elo(/^Fleabag,/).first().click();
    await ficha.locator(".creditos").waitFor();
    await botao("Já vi tudo", ficha).click();
    await botao("Voltar").click();
    await pergunta.getByText("Você terminou Fleabag. Gostou?").waitFor();
    await botao("Gostei", pergunta).click();
    await pergunta.waitFor({ state: "hidden" });
    await pagina.getByText("Vou sugerir mais títulos como Fleabag.").waitFor();
    await botao("Desfazer", pagina.locator("#aviso")).click();
    await pergunta.getByText("Você terminou Fleabag. Gostou?").waitFor();
    await botao("Não gostei", pergunta).click();
    await pergunta.waitFor({ state: "hidden" });
    await elo(/^Fleabag,/).first().click();
    await ficha.locator(".creditos").waitFor();
    assert.equal(await botao("Não gostei", ficha).getAttribute("aria-pressed"), "true");
    await c.fechar();
  });

  naCasa("as setas passam a prateleira, que diz em que caixinha está", async (casa, abrir) => {
    const c = await abrir({ movimento: true });
    const { pagina, botao } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Dark", "Succession", "Barbie", "Parasita", "Fleabag", "Ruptura");
    const prateleira = pagina.getByRole("region", { name: "Para ver" });
    const posicao = async () => (await prateleira.locator(".posicao").innerText()).toLowerCase();
    assert.equal(await posicao(), "2 de 7 na prateleira");
    assert.ok(await botao("Para ver: voltar").isDisabled());
    while (await botao("Para ver: avançar").isEnabled()) {
      const antes = await posicao();
      await botao("Para ver: avançar").click();
      await pagina.waitForFunction((a) => document.querySelector('section[aria-label="Para ver"] .posicao').textContent.toLowerCase() !== a, antes);
      await pagina.waitForTimeout(500);
    }
    assert.equal(await posicao(), "7 de 7 na prateleira");
    await botao("Para ver: voltar").click();
    await pagina.waitForFunction(() => !/^7 /.test(document.querySelector('section[aria-label="Para ver"] .posicao').textContent));
    await c.fechar();
  });

  naCasa("o nome na placa aparece no letreiro, neste e no outro celular", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao } = c;
    await primeiraVez(c);
    await pagina.goto(`${casa.endereco}/#ajustes`);
    await pagina.getByRole("textbox", { name: "Locadora" }).fill("da Maria Aparecida e Zé");
    await botao("Pôr na placa").click();
    await botao("Voltar").click();
    assert.equal(await c.letreiro(), "LOCADORA DA MARIA APARECIDA E ZÉ");
    await c.fiscalizar("letreiro com o nome");
    await tudoSalvo(pagina);
    const outro = await abrir();
    await outro.pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
    await outro.botao("Entrar").click();
    await outro.pagina.locator("#porta").waitFor({ state: "hidden" });
    assert.equal(await outro.letreiro(), "LOCADORA DA MARIA APARECIDA E ZÉ");
    await outro.fechar();
    await c.fechar();
  });

  naCasa("o nome comprido cabe na lombada e na capa, e o curto não estica", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao } = c;
    await primeiraVez(c, { assina: ["Netflix"] });
    for (const nome of ["It", "Dr. Fantástico ou: Como Aprendi a Parar de Me Preocupar e Amar a Bomba", "千と千尋の神隠し", "Pneumonoultramicroscopicossilicovulcanoconiótico"]) {
      await pagina.getByRole("searchbox").fill(nome);
      await botao("Cadastrar à mão").click();
      await botao("Pôr na lista").click();
    }
    const sobras = await pagina.evaluate(async () => {
      await document.fonts.ready;
      return [...document.querySelectorAll('ul[aria-label="Para ver"] .caixinha')].map((caixa) => {
        const faixa = document.createRange();
        faixa.selectNodeContents(caixa.querySelector(".lombada span"));
        const [letras, lombada, quadro] = [faixa, caixa.querySelector(".lombada"), caixa.querySelector(".quadro")].map((e) => e.getBoundingClientRect());
        const linhas = [...caixa.querySelectorAll(".capa-nome span")].map((l) => ((faixa.selectNodeContents(l)), faixa.getBoundingClientRect()));
        return { nome: caixa.textContent.slice(0, 20), lombada: lombada.height - letras.height, capa: quadro.width - Math.max(...linhas.map((l) => l.width)) };
      });
    });
    for (const s of sobras) assert.ok(s.lombada >= 4 && s.capa >= 0, JSON.stringify(s));
    await c.fechar();
  });

  naCasa("a primeira senha só sai pelo link de convite, e o celular seguinte entra só com ela", async (casa, abrir) => {
    const semLink = await abrir();
    await semLink.pagina.getByText("abra pelo link de convite que você recebeu").waitFor();
    assert.equal(await semLink.pagina.getByLabel("Senha", { exact: true }).count(), 0);
    await semLink.fiscalizar("sem o convite");
    await semLink.fechar();

    const dono = await abrir({ noCaminho: `/#convite-${CONVITE}` });
    await primeiraVez(dono);
    await dono.pagina.getByText("Sua prateleira está vazia").waitFor();
    assert.equal(new URL(dono.pagina.url()).hash, "", "o convite sai do endereço");
    await porNaLista(dono, "Duna");
    await tudoSalvo(dono.pagina);
    await dono.fechar();

    const novo = await abrir();
    await novo.pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
    await novo.botao("Entrar").click();
    assert.deepEqual(await novo.cartazes("Para ver"), ["Duna"]);
    await novo.fechar();
  }, { convite: CONVITE });

  naCasa("o app de quem foi convidado: o link abre direto na senha dela, sem pedir chave, com a lista só dela", async (casa, abrir) => {
    const dono = await abrir();
    await primeiraVez(dono);
    await porNaLista(dono, "Duna");
    await tudoSalvo(dono.pagina);

    const casaDela = await abrirCasa({ convite: CONVITE, comum: casa.banco });
    try {
      const ela = await abrirCelular(navegador, casaDela, { tela: [360, 640], noCaminho: `/#convite-${CONVITE}` });
      const { pagina, botao, elo } = ela;
      await pagina.getByRole("heading", { name: "Crie a senha da sua lista" }).waitFor();
      await pagina.getByText("Aqui ficam os filmes e as séries que você quer ver").waitFor();
      await ela.fiscalizar("a primeira tela de quem foi convidado");
      await pagina.getByLabel("Senha", { exact: true }).fill("guaraná com pipoca");
      await botao("Criar a senha").click();
      await escolherStreamings(ela, ["Netflix"]);
      await pagina.getByText("Sua prateleira está vazia").waitFor();
      await porNaLista(ela, "Dark");
      assert.deepEqual(await ela.cartazes("Para ver"), ["Dark"]);

      // As chaves não são dela: os ajustes nem falam delas.
      await elo("Ajustes").click();
      await pagina.getByText("Tudo salvo.").waitFor();
      const secoes = () => pagina.locator(".ajustes > section:visible > h2").allInnerTexts();
      assert.deepEqual(await secoes(), ["Meus streamings", "Nome na placa", "Avisos no celular", "Sua lista na internet", "Cópia da lista", "Sobre"]);
      await pagina.getByText(`Abra no navegador ${new URL(casaDela.endereco).host}, ponha a senha`).waitFor();
      await ela.fiscalizar("os ajustes de quem foi convidado");
      await ela.fechar();
    } finally {
      await casaDela.fechar();
    }

    await dono.pagina.reload();
    assert.deepEqual(await dono.cartazes("Para ver"), ["Duna"]);
    // Quem chega direto nos ajustes, como o ajudante faz, também vê as chaves e como elas estão.
    await dono.pagina.goto(`${casa.endereco}/#ajustes`);
    await dono.pagina.reload();
    await dono.pagina.getByRole("heading", { name: "Chave do TMDB" }).waitFor();
    await dono.pagina.getByText("A chave está guardada no servidor do app, e não no celular.").waitFor();
    await dono.fechar();
  });

  naCasa("o convite para instalar: o botão abre a janela do celular, e o Agora não vale para sempre", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao } = c;
    await primeiraVez(c);
    await pagina.getByText("Sua prateleira está vazia").waitFor();
    const convite = pagina.getByText("Ponha o Quero Ver na tela do celular, para abrir como um aplicativo.");
    assert.equal(await convite.isHidden(), true, "sem ter como instalar, não há o que oferecer");
    assert.equal(await oferecerInstalar(pagina), false, "a faixa do próprio Chrome não aparece");
    await convite.waitFor();
    await c.fiscalizar("o convite para instalar");
    await botao("Instalar").click();
    await convite.waitFor({ state: "hidden" });
    assert.equal(await pagina.evaluate(() => window.pediram), 1);

    await oferecerInstalar(pagina);
    await botao("Agora não").click();
    await convite.waitFor({ state: "hidden" });
    await pagina.reload();
    await pagina.getByText("Sua prateleira está vazia").waitFor();
    await oferecerInstalar(pagina);
    assert.equal(await convite.isHidden(), true);
    await c.fechar();
  });

  naCasa("no iPhone, que não instala por um botão, o app diz onde tocar", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640], iphone: true });
    await primeiraVez(c);
    await c.pagina.getByText("toque em Compartilhar, o quadrado com a seta para cima, e em Adicionar à Tela de Início.").waitFor();
    assert.equal(await c.botao("Instalar").isHidden(), true);
    await c.fiscalizar("como pôr na tela do iPhone");
    await c.botao("Agora não").first().click();
    await c.pagina.getByText("Adicionar à Tela de Início").waitFor({ state: "hidden" });
    await c.fechar();
  });

  naCasa("o sorteio tira da lista, respeita os filtros e passa por todos antes de repetir", async (casa, abrir) => {
    const c = await abrir({ movimento: true });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await elo("Sortear").click();
    await pagina.getByText("Sua lista está vazia").waitFor();
    await elo("Minha lista").click();
    await porNaLista(c, "A Origem", "Dark", "Succession");
    await elo("Sortear").click();
    await pagina.getByText("3 títulos no sorteio").waitFor();
    await botao("Sortear").click();
    // Um segundo toque com a fita correndo não começa outro sorteio.
    assert.ok(await pagina.locator(".comando button").isDisabled());
    await botao("Sortear outro").waitFor();
    const nome = await pagina.locator(".letreiro:visible h1").getAttribute("aria-label");
    assert.ok(["A Origem", "Dark", "Succession"].includes(nome), nome);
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
    await filtrarSorteio(c, { Tipo: "Filmes" });
    await pagina.getByText("1 título no sorteio").waitFor();
    await botao("Sortear").click();
    await pagina.getByRole("heading", { name: "A Origem", exact: true }).waitFor();

    await c.fechar();
  });

  naCasa("no sorteio, a sequência sai como qualquer outro, o que vai estrear e o que só se aluga ficam de fora, e o que já saiu fica lembrado", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c, { assina: ["Netflix", "HBO Max", "Prime Video"] });
    await porNaLista(c, "Estreia do Mês que Vem");
    await elo("Sortear").click();
    await pagina.getByText("Nada para ver ainda").waitFor();
    await c.fiscalizar("nada para sortear ainda");
    await elo("Minha lista").click();
    await porNaLista(c, "Matrix", "Matrix Reloaded", "Matrix Revolutions", "Dark", "Barbie", "Fleabag", "Succession", "A Origem");
    await elo("Sortear").click();
    await pagina.getByText("7 títulos no sorteio").waitFor();
    await pagina.getByText("1 título fica de fora: não está nos seus streamings.").waitFor();
    await c.fiscalizar("com um de fora do sorteio");
    const tirar = async () => {
      await botao(/^Sortear( outro)?$/).click();
      await pagina.locator(".comando button:not([disabled])", { hasText: "Sortear outro" }).waitFor();
      return pagina.locator(".letreiro:visible h1").getAttribute("aria-label");
    };
    const sairam = [await tirar(), await tirar(), await tirar()];
    await pagina.reload();
    sairam.push(await tirar(), await tirar(), await tirar());
    assert.deepEqual(sairam.sort(), ["A Origem", "Barbie", "Dark", "Fleabag", "Matrix", "Succession"]);
    await c.fechar();
  });

  naCasa("o sorteio de um streaming inteiro: o tipo, o gênero e o ano escolhem, e o que sai pode ir para a lista", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
    await porNaLista(c, "Dark");
    await elo("Sortear").click();
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    const escolher = (campo, opcao) => filtrarSorteio(c, { [campo]: opcao });
    const conta = (texto) => sorteio.getByText(texto, { exact: true }).waitFor();
    await conta("1 título no sorteio");
    await c.fiscalizar("sortear da lista");
    await botao(/^Filtros/).click();
    assert.ok(await pagina.getByRole("dialog", { name: "Filtros" }).getByLabel("Nota").isHidden(), "a nota é só do catálogo");
    await c.fiscalizar("os filtros do sorteio da lista");
    await botao("Pronto").click();
    await botao("Dos streamings").click();
    await conta("91 títulos nos seus streamings");
    await c.fiscalizar("sortear dos streamings");
    await botao("Netflix").click();
    await conta("56 títulos na Netflix");
    await escolher("Tipo", "Filmes");
    await conta("28 títulos na Netflix");
    await escolher("Ano de lançamento", "2024");
    await conta("14 títulos na Netflix");
    await escolher("Gênero", "Aventura");
    await conta("7 títulos na Netflix");
    // O gênero que o tipo novo não tem sai do filtro, em vez de não achar nada.
    await escolher("Tipo", "Séries");
    await escolher("Gênero", "Reality");
    await sorteio.getByText("Nada com esses filtros").waitFor();
    assert.equal(await botao("Sortear").count(), 0);
    await escolher("Tipo", "Filmes");
    await conta("14 títulos na Netflix");
    await escolher("Gênero", "Animação");
    await conta("7 títulos na Netflix");
    await c.fiscalizar("sortear com os filtros");

    // Quem mexeu nos filtros está lá embaixo: ao sortear, a tela sobe até o letreiro.
    await pagina.evaluate(() => scrollTo(0, 1e6));
    await botao("Sortear").click();
    await botao("Sortear outro").waitFor();
    assert.equal(await pagina.evaluate(() => scrollY), 0);
    const nome = await pagina.locator(".letreiro:visible h1").getAttribute("aria-label");
    assert.match(nome, /^Robô Selvagem( \d)?$/);
    assert.match(await c.letreiro(), /2024 · Filme · 1h42 · Netflix$/);
    assert.match(await elo("Abrir Netflix").getAttribute("href"), /^https:\/\/www\.netflix\.com\//);
    await botao("Quero ver").click();
    await botao("Na lista").waitFor();
    await c.fiscalizar("sorteado do streaming");
    // O que já está na lista não sai mais, e os outros seis saem todos antes de um repetir.
    const sairam = new Set();
    for (let i = 0; i < 6; i++) {
      await botao("Sortear outro").click();
      await pagina.waitForFunction((antes) => ![...antes, "Hoje tem...", "Procurando"].includes([...document.querySelectorAll(".letreiro h1")].find((el) => el.checkVisibility()).getAttribute("aria-label")), [...sairam, nome]);
      sairam.add(await pagina.locator(".letreiro:visible h1").getAttribute("aria-label"));
    }
    assert.equal(sairam.size, 6);
    await botao("Já vi", pagina).click();
    await pagina.getByText("foi para Já vi.").waitFor();
    await elo("Minha lista").click();
    assert.deepEqual((await c.cartazes("Para ver")).sort(), ["Dark", nome].sort());
    assert.deepEqual(await c.cartazes("Já vi"), [[...sairam].at(-1)]);
    await c.fechar();
  });

  /* Decisão do Rafael: README.md, o sorteio só com o que está na lista, ou no streaming escolhido, e dá para ver. */
  naCasa("no sorteio de um streaming, só vem antes o que está nele: o primeiro filme que está em outro é avisado, e não toma a vez", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
    await elo("Sortear").click();
    await pagina.getByText("Sua lista está vazia").waitFor();
    await botao("Dos streamings").click();
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    const naPlaca = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
    await filtrarSorteio(c, { Tipo: "Filmes", Gênero: "Aventura", "Ano de lançamento": "2024" });
    await sorteio.getByText("7 títulos nos seus streamings").waitFor();
    // A sorte que tira o primeiro do catálogo: Duna: Parte Dois, nos dois streamings. A primeira está só na HBO Max.
    await pagina.evaluate(() => (Math.random = () => 0));
    await botao("Netflix").click();
    await sorteio.getByText("7 títulos na Netflix").waitFor();
    await botao("Sortear").click();
    await naPlaca("Duna: Parte Dois");
    await pagina.getByText("Antes dele vem Duna, de 2021, que não está na Netflix.").waitFor();
    assert.equal(await botao(/^Pôr/).count(), 0, "o que falta não é pôr na lista");
    await elo("Abrir Netflix").waitFor();
    await c.fiscalizar("o que vem antes em outro streaming");

    await botao("Os meus").click();
    await sorteio.getByText("7 títulos nos seus streamings").waitFor();
    await botao("Sortear").click();
    await naPlaca("Duna");
    await pagina.getByText("Saiu Duna: Parte Dois, mas este vem antes.").waitFor();
    await elo("Abrir HBO Max").waitFor();
    await c.fechar();
  });

  /* Decisão do Rafael: README.md, dos streamings, só o que está neles por assinatura ou de graça. */
  naCasa("o que o catálogo ainda conta e já saiu do streaming não sai no sorteio dele: a vez é de outro", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    // O TMDB leva uns dias para tirar do catálogo o que saiu: a ficha de Duna: Parte Dois já diz que ele só está na HBO Max.
    casa.mundo.mudar[693134] = { 8: [1899], 9: [8] };
    await primeiraVez(c, { assina: ["Netflix"] });
    await elo("Sortear").click();
    await botao("Dos streamings").click();
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    await filtrarSorteio(c, { Tipo: "Filmes", Gênero: "Aventura", "Ano de lançamento": "2024" });
    await sorteio.getByText("7 títulos na Netflix").waitFor();
    await pagina.evaluate(() => (Math.random = () => 0));
    await botao("Sortear").click();
    await pagina.getByRole("heading", { name: "Duna: Parte Dois 2", exact: true }).waitFor();
    await elo("Abrir Netflix").waitFor();
    await c.fechar();
  });

  /* Decisão do Rafael: README.md, o episódio aleatório. */
  naCasa("o episódio aleatório só vale com a chave ligada: sai um qualquer da série, o Abrir vai direto a ele, e a ordem dela não muda", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    const chave = sorteio.getByRole("switch", { name: /^Episódio aleatório/ });
    const diz = (frase) => sorteio.getByText(frase).waitFor();
    const abreEm = (endereco) => sorteio.locator(`a[href="${endereco}"]`, { hasText: "Abrir Netflix" }).waitFor();
    const consultas = () => casa.mundo.pedidos.filter((p) => p.includes("series_granularity=episode")).length;
    await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
    await pagina.evaluate((valor) => fetch("/api/links/chave", { method: "PUT", body: JSON.stringify({ chave: valor }) }), CHAVE_DOS_LINKS);
    await pagina.reload();
    await porNaLista(c, "Matrix", "Dark");
    await elo("Sortear").click();
    await diz("2 títulos no sorteio");
    assert.equal(await chave.getAttribute("aria-checked"), "false", "ela começa sempre desligada");
    assert.equal(await sorteio.getByRole("switch", { name: /^Sorteio automático na TV/ }).getAttribute("aria-checked"), "false", "e a de cima também");
    await chave.click();
    await diz("1 série no sorteio");
    assert.deepEqual(await sorteio.getByLabel("Tipo").locator("option").allInnerTexts(), ["Séries"]);
    await c.fiscalizar("a chave do episódio aleatório");

    // A sorte tira sempre o último dos que ela ainda não viu.
    await pagina.evaluate(() => (Math.random = () => 0.999));
    await botao("Sortear").click();
    await diz("“O Fim da Linha”, sorteado fora da ordem.");
    assert.match(await c.letreiro(), /Dark\s+T3 E9 · 52 min · Netflix$/i);
    await abreEm("https://www.netflix.com/title/80100172");
    assert.equal(consultas(), 0, "quem sorteia de novo logo não gasta a cota dos links");
    await abreEm("https://www.netflix.com/watch/70523309");
    await c.fiscalizar("o episódio aleatório");
    await botao("Vi este episódio").click();
    await diz("Você já viu o T3 E9.");
    assert.equal(await elo("Abrir Netflix").count(), 0);
    await c.fiscalizar("o episódio aleatório já visto");
    await botao("Outro episódio dela").click();
    await diz("“O Encontro”, sorteado fora da ordem.");
    await abreEm("https://www.netflix.com/watch/70523308");
    assert.equal(consultas(), 1, "os endereços da série vêm todos de uma vez");

    // Na ficha, a série ainda não começou, e quem segue nela vai na ordem.
    await elo("Ver a ficha").click();
    await daVez(pagina, "Comece pelo T1 E1 Piloto 52 min · Você viu 1 de 27");
    await botao("Vi este").click();
    await daVez(pagina, "O próximo é o T1 E2 A Chegada 52 min · Você viu 2 de 27");
    await botao("Voltar").click();
    await diz("“O Encontro”, sorteado fora da ordem. Na série, você continua no T1 E2.");
    // O acaso também pode cair no próximo dela.
    await pagina.evaluate(() => (Math.random = () => 0));
    await botao("Outro episódio dela").click();
    await diz("“A Chegada”, que é o próximo da série mesmo.");
    await botao("Vi este episódio").click();
    await elo("Minha lista").click();
    await pagina.getByText("Continuar T1 E3").waitFor();

    await tudoSalvo(pagina);
    await pagina.reload();
    await elo("Sortear").click();
    await diz("2 títulos no sorteio");
    assert.equal(await chave.getAttribute("aria-checked"), "false", "quem quer de novo liga de novo");
    await c.fechar();
  });

  naCasa("com o episódio aleatório, nenhuma série espera a de antes, o filme fica de fora, e o Sortear do tópico volta ao de sempre", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    const chave = sorteio.getByRole("switch", { name: /^Episódio aleatório/ });
    const conta = (texto) => sorteio.getByText(texto, { exact: true }).waitFor();
    /** O que a placa mostra nos próximos sorteios. */
    const sorteios = async (quantos) => {
      const nomes = [];
      for (let i = 0; i < quantos; i++) {
        await botao(/^Sortear( outro)?$/, sorteio).click();
        await botao("Sortear outro", sorteio).waitFor();
        await elo("Ver a ficha").waitFor();
        nomes.push(await pagina.locator(".letreiro:visible h1").getAttribute("aria-label"));
      }
      return nomes.sort();
    };
    const criar = async (topico, ...titulos) => {
      await botao("Novo tópico").click();
      await botao(topico).click();
      for (const nome of titulos) await botao(nome, pagina.getByRole("dialog", { name: /^Pôr em / })).click();
      await botao("Pronto").click();
    };
    await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
    await porNaLista(c, "Esferas", "Esferas Z", "Matrix");
    await criar("Desenho", /^Esferas .*2001/, /^Esferas Z/);
    await criar("Terror", /^Matrix/);
    await elo("Sortear").click();
    await botao("Desenho", sorteio).click();
    await conta("2 títulos em Desenho");
    assert.deepEqual(await sorteios(2), ["Esferas", "Esferas"], "na ordem, a primeira vem antes");
    await chave.click();
    await conta("2 séries em Desenho");
    assert.deepEqual(await sorteios(2), ["Esferas", "Esferas Z"]);

    await botao("Terror", sorteio).click();
    await sorteio.getByRole("heading", { name: "Nenhum episódio para sortear" }).waitFor();
    await sorteio.getByText("O que há para ver em Terror é filme.").waitFor();
    await c.fiscalizar("nenhum episódio para sortear");
    await botao("Desligar o episódio aleatório").click();
    await conta("1 título em Terror");
    assert.equal(await chave.getAttribute("aria-checked"), "false");

    await chave.click();
    await elo("Minha lista").click();
    await botao("Desenho 2").click();
    await botao("Sortear", pagina.locator(".do-topico")).click();
    await sorteio.getByText(/Comece pelo T1\sE1, “Piloto”/).waitFor();
    assert.equal(await chave.getAttribute("aria-checked"), "false", "o Sortear do tópico tira um título, na ordem");

    // Do streaming também: a série que sai não está na lista, e o episódio visto a põe nela.
    await chave.click();
    await botao("Dos streamings").click();
    await sorteio.getByText(/^\d+ séries nos seus streamings$/).waitFor();
    const [nome] = await sorteios(1);
    assert.match(await c.letreiro(), / · T\d+\sE\d+ · |\sT\d+\sE\d+ · /);
    await botao("Quero ver", sorteio).waitFor();
    await botao("Vi este episódio").click();
    await sorteio.getByText(/^Você já viu o T\d+\sE\d+\.$/).waitFor();
    await elo("Minha lista").click();
    await pagina.getByRole("list", { name: /^(Para ver|Assistindo)$/ }).getByRole("link", { name: nome }).first().waitFor();
    await c.fechar();
  });

  naCasa("no sorteio da lista, o que vem antes e não está nela é avisado, entra com um toque, e a fita volta até ele", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    const naPlaca = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
    await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
    await porNaLista(c, "Hereditário");
    await elo("Sortear").click();
    // O único da lista só se aluga: não há o que sortear nos streamings dela.
    await sorteio.getByRole("heading", { name: "Nada nos seus streamings" }).waitFor();
    assert.equal(await botao("Sortear").count(), 0);
    await c.fiscalizar("nada nos streamings da pessoa");
    await botao("Sortear de qualquer lugar").click();
    await sorteio.getByText("1 título no sorteio").waitFor();
    await botao("Sortear").click();
    await naPlaca("Hereditário");
    await elo("Minha lista").click();
    await porNaLista(c, "Duna: Parte Dois");
    await elo("Sortear").click();
    await filtrarSorteio(c, { "Onde ver": "Só nos meus streamings" });
    await sorteio.getByText("1 título no sorteio").waitFor();
    await botao("Sortear").click();
    await naPlaca("Duna: Parte Dois");
    await pagina.getByText("Antes dele vem Duna, de 2021, que não está na sua lista.").waitFor();
    await c.fiscalizar("o que vem antes e não está na lista");
    await botao("Pôr Duna na lista").click();
    await naPlaca("Duna");
    await pagina.getByText("Saiu Duna: Parte Dois, mas este vem antes.").waitFor();
    assert.match(await c.letreiro(), /^Antes, veja DUNA 2021 · Filme · 2h35 · HBO Max$/);
    await botao("Desfazer").click();
    await naPlaca("Duna: Parte Dois");
    await botao("Pôr Duna na lista").waitFor();
    await c.fechar();
  });

  for (const tela of [[360, 640], [393, 852]]) {
    naCasa(`os tópicos: os desenhos num grupo, sem sair da lista, e o sorteio só deles, em ${tela.join("x")}`, async (casa, abrir) => {
      const c = await abrir({ tela });
      const { pagina, botao, elo } = c;
      const topicosEm = (nome) => pagina.getByRole("region", { name: nome }).getByRole("group", { name: "Tópicos" });
      const porCima = pagina.getByRole("dialog", { name: /^Pôr em / });
      const linhas = porCima.locator(".streaming");
      const doTopico = pagina.locator(".estante");
      await primeiraVez(c, { assina: ["Netflix", "HBO Max", "Prime Video"] });
      assert.equal(await botao("Novo tópico").count(), 0, "sem nada na lista, não há o que agrupar");
      await porNaLista(c, "Dan Da Dan", "Succession", "A Viagem de Chihiro", "Fleabag");
      await c.fiscalizar("a tela inicial sem tópico");
      await botao("Novo tópico").click();
      await c.fiscalizar("o nome do tópico");
      await botao("Criar o tópico").click();
      await pagina.getByText("Escreva um nome.").waitFor();
      await botao("Desenho").click();
      assert.deepEqual(await linhas.locator("strong").allInnerTexts(), ["A Viagem de Chihiro", "Dan Da Dan", "Fleabag", "Succession"], "o que parece ser dele vem primeiro");
      assert.equal(await porCima.getByRole("searchbox").count(), 0, "a lista curta cabe na tela");
      await c.fiscalizar("os títulos do tópico");
      for (const nome of [/^Dan Da Dan/, /^A Viagem de Chihiro/, /^Succession/, /^Succession/]) await botao(nome, porCima).click();
      await botao("Pronto").click();
      await botao("Desenho 2").waitFor();
      await pagina.getByRole("heading", { name: "Para ver — 4 títulos" }).waitFor();
      await c.fiscalizar("a tela inicial com o tópico");

      // O desenho que entra na lista depois é sugerido, e só entra no tópico quando a pessoa diz.
      await porNaLista(c, "Robô Selvagem");
      await botao("Desenho 2").click();
      await doTopico.getByRole("heading", { name: "Desenho" }).waitFor();
      assert.deepEqual((await c.cartazes("Títulos da lista")).sort(), ["A Viagem de Chihiro", "Dan Da Dan"]);
      await doTopico.getByText("Robô Selvagem parece ser daqui.").waitFor();
      await c.fiscalizar("a página do tópico");
      // Quem viu a lista toda e o deixou de fora não ouve a mesma sugestão de novo.
      await botao("Escolher").click();
      await botao("Pronto").click();
      await doTopico.getByText("parece ser daqui").waitFor({ state: "hidden" });
      await botao("Pôr títulos").click();
      await botao(/^Robô Selvagem/, porCima).click();
      await botao("Pronto").click();
      await botao("Para ver 3").waitFor();

      // Três sorteios, três desenhos: nenhum repete, e nada de fora do tópico aparece.
      await botao("Sortear", doTopico).click();
      const sairam = [];
      for (let i = 0; i < 3; i++) {
        if (i) await botao("Sortear outro").click();
        await elo("Ver a ficha").waitFor();
        sairam.push((await pagina.locator(".letreiro:visible h1").getAttribute("aria-label")));
      }
      assert.deepEqual(sairam.sort(), ["A Viagem de Chihiro", "Dan Da Dan", "Robô Selvagem"]);
      const sorteio = pagina.locator("[aria-label=Sorteio]");
      assert.equal(await botao("Desenho", sorteio).getAttribute("aria-pressed"), "true");
      await c.fiscalizar("o sorteio do tópico");
      await botao("Tudo", sorteio).click();
      await sorteio.getByText("5 títulos no sorteio").waitFor();
      await botao("Desenho", sorteio).click();
      await sorteio.getByText("3 títulos em Desenho").waitFor();

      // Na ficha, um botão diz em quais tópicos o título está e abre a lista deles. Cada toque põe ou tira, e o novo já nasce com o título.
      await elo("Minha lista").click();
      await elo(/^Fleabag,/).click();
      const ficha = pagina.locator("#ficha");
      const naFicha = ficha.getByRole("group", { name: "Tópicos" });
      const emQuais = naFicha.getByRole("button").first();
      const aberta = async () => [await emQuais.getAttribute("aria-expanded"), (await naFicha.getByRole("button").allInnerTexts()).slice(1)];
      assert.equal(await emQuais.innerText(), "Sem tópico");
      assert.deepEqual(await aberta(), ["false", []], "fechada, ela não mostra tópico nenhum");
      await emQuais.click();
      assert.deepEqual(await aberta(), ["true", ["Desenho", "Novo tópico"]]);
      await botao("Desenho", ficha).click();
      assert.equal(await botao("Desenho", ficha).getAttribute("aria-pressed"), "true");
      assert.equal(await emQuais.innerText(), "Tópico: Desenho");
      await botao("Novo tópico", ficha).click();
      await pagina.getByLabel("Ou escreva outro nome").fill("  para   rir ");
      await botao("Criar o tópico").click();
      assert.equal(await botao("para rir", ficha).getAttribute("aria-pressed"), "true");
      assert.equal(await emQuais.innerText(), "Tópicos: Desenho e para rir");
      await c.fiscalizar("a ficha com a lista dos tópicos aberta");
      await botao("Desenho", ficha).click();
      assert.equal(await botao("Desenho", ficha).getAttribute("aria-pressed"), "false");
      assert.equal(await emQuais.innerText(), "Tópico: para rir");
      assert.deepEqual(await aberta(), ["true", ["Desenho", "para rir", "Novo tópico"]], "ela espera a pessoa marcar todos os que quiser");
      await emQuais.click();
      assert.deepEqual(await aberta(), ["false", []]);
      await c.fiscalizar("a ficha com os tópicos");
      await emQuais.click();
      await botao("Na lista", ficha).click();
      await botao("Quero ver", ficha).waitFor();
      assert.ok(await naFicha.isHidden(), "fora da lista, não há tópico");
      await botao("Desfazer").click();
      assert.equal(await emQuais.innerText(), "Tópico: para rir");
      assert.deepEqual(await aberta(), ["false", []]);
      await emQuais.click();
      await botao("Voltar", ficha).click();
      await elo(/^Fleabag,/).click();
      assert.deepEqual(await aberta(), ["false", []], "a ficha abre com ela fechada");
      await botao("Voltar", ficha).click();

      // O nome novo vale em toda parte; apagado, o tópico volta pelo Desfazer, com os títulos.
      await botao("Desenho 3").click();
      await botao("Mudar o tópico").click();
      await c.fiscalizar("mudar o tópico");
      await pagina.getByLabel("Nome do tópico").fill("Animação");
      await botao("Guardar o nome").click();
      await doTopico.getByRole("heading", { name: "Animação" }).waitFor();
      assert.deepEqual(await topicosEm("Estante").getByRole("button").allInnerTexts(), ["Tudo", "Animação", "para rir", "Novo tópico"]);
      await botao("Mudar o tópico").click();
      await botao("Apagar o tópico").click();
      await doTopico.getByRole("heading", { name: "Estante" }).waitFor();
      assert.equal((await c.cartazes("Títulos da lista")).length, 5, "os títulos continuam na lista");
      await botao("Desfazer").click();
      await botao("Animação", topicosEm("Estante")).click();
      assert.equal((await c.cartazes("Títulos da lista")).length, 3);
      await tudoSalvo(pagina);

      const outro = await abrir({ tela });
      await outro.pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
      await outro.botao("Entrar").click();
      await outro.botao("Animação 3").waitFor();
      await outro.botao("para rir 1").click();
      assert.deepEqual(await outro.cartazes("Títulos da lista"), ["Fleabag"]);
      await outro.fechar();
      await c.fechar();
    });
  }

  naCasa("o tópico sem nada para ver diz por quê, na estante e no sorteio, e a lista comprida tem busca", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    const porCima = pagina.getByRole("dialog", { name: /^Pôr em / });
    await primeiraVez(c);
    const nomes = ["Duna", "Parasita", "Cidade de Deus", "A Origem", "Interestelar", "Barbie", "Hereditário", "Succession", "Dark", "Ruptura", "O Urso", "The Last of Us", "Fleabag"];
    await porNaLista(c, ...nomes);
    await botao("Novo tópico").click();
    await botao("Sitcom").click();
    // O TMDB diz que é sitcom pelas marcas da obra, que só a ficha dela traz.
    await pagina.getByText("O resto da sua lista").waitFor();
    assert.deepEqual(await porCima.locator(".streaming strong").first().innerText(), "O Urso");
    await pagina.getByRole("searchbox", { name: "Procurar na sua lista" }).fill("ta 2");
    await porCima.getByText('Nada na sua lista com o nome "ta 2".').waitFor();
    await pagina.getByRole("searchbox", { name: "Procurar na sua lista" }).fill("parasi");
    assert.deepEqual(await porCima.locator(".streaming:visible strong").allInnerTexts(), ["Parasita"]);
    assert.ok(await porCima.getByText("O resto da sua lista").isHidden());
    await c.fiscalizar("a busca nos títulos");
    await botao("Voltar", porCima).click();

    await botao("Sitcom 0").click();
    await pagina.getByRole("heading", { name: "Sitcom ainda está vazio" }).waitFor();
    await c.fiscalizar("o tópico vazio");
    await elo("Sortear").click();
    await botao("Sitcom", sorteio).click();
    await sorteio.getByRole("heading", { name: "Sitcom ainda está vazio" }).waitFor();
    await botao("Pôr títulos", sorteio).click();
    await botao(/^Barbie/, porCima).click();
    await botao("Pronto").click();
    await sorteio.getByText("1 título em Sitcom").waitFor();
    await botao("Sortear", sorteio).click();
    await botao("Já vi", sorteio).click();
    await botao("Desenho").count();
    await elo("Minha lista").click();
    await botao("Sitcom 1").click();
    await pagina.getByRole("heading", { name: "Nada para ver em Sitcom" }).waitFor();
    assert.ok(await botao("Sortear", pagina.locator(".do-topico")).isDisabled());
    await botao("Já vi 1").click();
    assert.deepEqual(await c.cartazes("Títulos da lista"), ["Barbie"]);
    await elo("Sortear").click();
    await botao("Tudo", sorteio).click();
    await botao("Sitcom", sorteio).click();
    await sorteio.getByRole("heading", { name: "Nada para ver em Sitcom" }).waitFor();
    await c.fiscalizar("o tópico já visto no sorteio");
    await c.fechar();
  });

  naCasa("saiu a continuação de um filme que a pessoa não viu: o sorteio indica o primeiro por ver, e o Já vi anda na ordem", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const naPlaca = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
    await primeiraVez(c);
    await porNaLista(c, "Matrix", "Matrix Reloaded", "Matrix Revolutions", "Matrix Resurrections");
    await elo("Sortear").click();
    // O ano deixa só o último da sequência no sorteio: os de antes seguram a vez dele do mesmo jeito.
    await filtrarSorteio(c, { "Ano de lançamento": "2021" });
    await pagina.getByText("1 título no sorteio").waitFor();
    await botao("Sortear").click();
    await naPlaca("Matrix");
    await pagina.getByText("Saiu Matrix Resurrections, mas este vem antes, mesmo fora dos filtros.").waitFor();
    assert.match(await c.letreiro(), /^Antes, veja MATRIX /i);
    assert.equal(await elo("Ver a ficha").getAttribute("href"), "#t-filme-603");
    assert.equal(await elo(/^Abrir/).getAttribute("href"), "https://play.hbomax.com/movie/012cacbd-5893-4379-b7a6-d3737c61d4b5");
    await c.fiscalizar("o que vem antes");
    await botao("Já vi este").click();
    await naPlaca("Matrix Reloaded");
    await botao("Desfazer").click();
    await naPlaca("Matrix");
    await botao("Já vi os 2 de antes").click();
    await naPlaca("Matrix Resurrections");
    assert.match(await c.letreiro(), /^Hoje tem /i);
    await pagina.getByText("Antes dele vem Matrix Revolutions, de 2003, que não está nos seus streamings.").waitFor();
    assert.equal(await botao(/^(Já vi (este|os)|Pôr)/).count(), 0);
    await botao("Sortear outro").click();
    await naPlaca("Matrix Resurrections");
    await elo("Minha lista").click();
    assert.deepEqual((await c.cartazes("Já vi")).sort(), ["Matrix", "Matrix Reloaded"]);
    assert.deepEqual((await c.cartazes("Para ver")).sort(), ["Matrix Resurrections", "Matrix Revolutions"]);
    await c.fechar();
  });

  naCasa("a ordem na ficha: todos os da história, o que falta antes deste, e o pular e o ver assim mesmo com volta", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const ordem = pagina.getByRole("region", { name: "Na ordem" });
    const pe = (texto) => ordem.locator(".pe-da-prateleira").getByText(texto, { exact: true }).waitFor();
    // Os de antes vêm com o título; os outros, quando a fonte responde.
    const fitas = async () => {
      await ordem.getByText("5º · em 2099", { exact: true }).waitFor();
      return ordem.locator(".selo").allTextContents();
    };
    const naPlaca = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
    await primeiraVez(c);
    await porNaLista(c, "Matrix", "Matrix Reloaded");
    await elo(/^Matrix Reloaded,/).click();
    await pe("Falta um antes deste: Matrix, de 1999.");
    assert.deepEqual(await fitas(), ["1º", "2º · este", "3º", "4º", "5º · em 2099"]);
    assert.equal(await ordem.locator(".posicao").isVisible(), false, "o número de cada um está na caixinha");
    await ordem.scrollIntoViewIfNeeded();
    await c.fiscalizar("a ordem na ficha");
    await elo("Matrix", ordem.locator(".pe-da-prateleira")).click();
    await pe("É por este que a história começa.");
    await botao("Já vi", pagina.locator("#ficha")).click();
    await pe("O próximo é Matrix Reloaded, de 2003.");
    await botao("Voltar").click();
    await pe("Você já viu o que vem antes deste.");
    assert.deepEqual(await fitas(), ["1º · visto", "2º · este", "3º", "4º", "5º · em 2099"]);
    // O que ela já viu se vê de longe, e um toque sem querer não o tira da lista.
    const [visto, naLista] = [botao("Abrir Matrix, que você já viu", ordem), botao("Tirar Matrix Reloaded da lista", ordem)];
    assert.deepEqual([await visto.innerText(), await naLista.innerText()], ["Visto", "Na lista"]);
    const corDe = (lugar) => lugar.evaluate((el) => getComputedStyle(el).backgroundColor);
    const verde = await corDe(ordem.getByText("1º · visto"));
    assert.equal(await corDe(visto.locator("span")), verde);
    for (const outro of [naLista.locator("span"), ordem.getByText("2º · este"), ordem.getByText("3º", { exact: true })]) assert.notEqual(await corDe(outro), verde);
    await c.fiscalizar("o que já viu, na ordem");
    await visto.click();
    await naPlaca("Matrix");
    const jaVi = botao("Já vi", pagina.locator("#ficha"));
    assert.deepEqual([await jaVi.getAttribute("aria-pressed"), await corDe(jaVi)], ["true", verde]);
    await botao("Voltar").click();
    await naPlaca("Matrix Reloaded");
    await botao("Voltar").click();

    // No sorteio: pular o que vem antes, ou ver assim mesmo. Na ficha, cada um tem a volta.
    await porNaLista(c, "Matrix Resurrections");
    await elo("Sortear").click();
    await filtrarSorteio(c, { "Ano de lançamento": "2021" });
    await botao("Sortear").click();
    await naPlaca("Matrix Reloaded");
    await botao("Ver o que saiu mesmo assim").click();
    await naPlaca("Matrix Resurrections");
    await botao("Desfazer").click();
    await naPlaca("Matrix Reloaded");
    await botao("Pular este").click();
    await naPlaca("Matrix Resurrections");
    await elo("Ver a ficha").click();
    await pe("Falta um antes deste: Matrix Revolutions, de 2003.");
    await elo(/^Matrix Reloaded,/, ordem).click();
    await pe("Você pulou este: os que vêm depois não esperam por ele.");
    await c.fiscalizar("o pulado na ficha");
    await botao("Não pular mais").click();
    await pe("Você já viu o que vem antes deste.");
    await c.fechar();
  });

  naCasa("quem conta a história de novo fica na ordem, com o aviso, e a saga inteira entra na lista num toque só", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const ordem = pagina.getByRole("region", { name: "Na ordem" });
    const pe = (texto) => ordem.locator(".pe-da-prateleira").getByText(texto, { exact: true }).waitFor();
    const naPlaca = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
    const fitas = () => ordem.locator(".selo").allTextContents();
    await primeiraVez(c);
    await porNaLista(c, "Varinhas: A Série", "Rick and Morty: O Anime");
    await elo(/^Varinhas: A Série,/).click();
    await pe("Faltam 2 antes deste. Comece por Varinhas, de 2001. Este conta a história de novo, desde o começo: dá para ver sem os outros.");
    assert.deepEqual((await fitas()).filter((fita) => !/2099/.test(fita)), ["1º", "2º", "3º · este"]);
    await ordem.scrollIntoViewIfNeeded();
    await c.fiscalizar("a outra versão na ficha");

    // O que ainda vai sair também entra: ele fica na lista, à espera.
    await botao("Pôr na lista os 3 que faltam").click();
    await pagina.getByText("3 títulos entraram na lista.").waitFor();
    assert.equal(await ordem.getByText("Na lista", { exact: true }).count(), 4);
    assert.equal(await botao(/^Pôr na lista os/).count(), 0);
    await botao("Desfazer").click();
    await botao("Pôr na lista os 3 que faltam").click();
    await botao("Voltar").click();

    // No sorteio, ela espera os filmes, e a tela diz que não precisa.
    await elo("Sortear").click();
    await filtrarSorteio(c, { "Ano de lançamento": "2024" });
    await botao("Sortear").click();
    // São duas de 2024, e o outro sorteio nunca repete a que acabou de sair.
    const daVezNaPlaca = pagina.getByRole("heading", { name: /^(Varinhas|Rick and Morty: O Anime)$/ });
    await daVezNaPlaca.waitFor();
    if (/^rick/i.test(await daVezNaPlaca.textContent())) await botao("Sortear outro").click();
    await naPlaca("Varinhas");
    await pagina.getByText("Saiu Varinhas: A Série, mas este vem antes, mesmo fora dos filtros. O que saiu conta a história de novo, desde o começo: dá para ver sem os outros.").waitFor();
    await c.fiscalizar("a outra versão no sorteio");
    await botao("Ver o que saiu mesmo assim").click();
    await naPlaca("Varinhas: A Série");
    await elo("Ver a ficha").click();
    await botao("Voltar à ordem").click();
    await botao("Ver sem esperar os outros").click();
    await pe("Você quis ver este sem esperar os de antes.");
    await botao("Voltar").click();

    // No desenho em que cada um é uma história inteira, o que conta de novo também tem o número dele.
    await elo("Minha lista").click();
    await elo(/^Rick and Morty: O Anime,/).click();
    await pe("Falta um antes deste: Rick and Morty, até o T2 E9. Este conta a história de novo, desde o começo: dá para ver sem os outros.");
    assert.deepEqual((await fitas()).map((fita) => fita.replace(/\s/g, " ")), ["1º · até T2 E9", "2º · este"]);
    const versoes = pagina.getByRole("region", { name: "Outras versões" });
    assert.equal(await versoes.count(), 0);
    await botao("Voltar").click();

    // Quem conta a mesma história com outros atores fica à parte: não há ordem para seguir.
    await porNaLista(c, "Mansão Nova");
    await elo(/^Mansão Nova,/).click();
    await versoes.getByText("A mesma história, contada de outros jeitos. Dá para ver este sem nenhuma delas.", { exact: true }).waitFor();
    assert.equal(await ordem.count(), 0);
    await versoes.scrollIntoViewIfNeeded();
    await c.fiscalizar("as outras versões na ficha");
    await elo(/^Mansão: O Desenho,/, versoes).click();
    await elo(/^Mansão Nova,/, versoes).waitFor();
    assert.equal(await versoes.getByRole("listitem").count(), 2);
    await botao("Voltar").click();

    // A que está num streaming vem antes da que não está, e fica no lugar depois do Quero ver.
    const nomes = async () => (await versoes.getByRole("link").evaluateAll((elos) => elos.map((el) => el.getAttribute("aria-label")))).map((nome) => nome.split(",")[0]);
    await elo(/^Mansão,.* sem streaming/, versoes).waitFor();
    assert.deepEqual(await nomes(), ["Mansão: O Desenho", "Mansão"]);
    await botao("Pôr as 2 na lista").click();
    await pagina.getByText("2 títulos entraram na lista.").waitFor();
    assert.deepEqual(await nomes(), ["Mansão: O Desenho", "Mansão"]);
    await c.fechar();
  });

  naCasa("onde cada um é uma história inteira, o sorteio também segue a ordem, e a ficha deixa ver um sem esperar os outros", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const ordem = pagina.getByRole("region", { name: "Na ordem" });
    const pe = (texto) => ordem.locator(".pe-da-prateleira").getByText(texto, { exact: true }).waitFor();
    const naPlaca = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
    await primeiraVez(c);
    await porNaLista(c, "Bigodes", "Bigodes: O Filme", "O Novo Bigodes");
    await elo("Sortear").click();
    await filtrarSorteio(c, { "Ano de lançamento": "1995" });
    await botao("Sortear").click();
    await naPlaca("Bigodes");
    await pagina.getByText("Saiu O Novo Bigodes, mas este vem antes, mesmo fora dos filtros.").waitFor();
    await botao("Já vi até o T2 E9").click();
    await naPlaca("Bigodes: O Filme");
    await elo("O Novo Bigodes").click();
    await pe("Falta um antes deste: Bigodes: O Filme, de 1988. Cada um costuma ser uma história inteira: dá para ver sem os outros.");
    await ordem.getByText("4º", { exact: true }).waitFor();
    assert.deepEqual(await ordem.locator(".selo").allTextContents(), ["1º · visto", "2º", "3º · este", "4º"]);
    await ordem.scrollIntoViewIfNeeded();
    await c.fiscalizar("as histórias inteiras na ficha");
    await botao("Ver sem esperar os outros").click();
    await pe("Você quis ver este sem esperar os de antes.");
    await botao("Voltar").click();
    await naPlaca("O Novo Bigodes");
    await c.fechar();
  });

  naCasa("a ficha diz a duração de verdade, também onde a tradução erra, e a palavra comprida do nome não quebra no meio", async (casa, abrir) => {
    casa.mundo.mudar[900009] = { noBrasil: 1 };
    const c = await abrir({ tela: [360, 640] });
    const { pagina, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Extraordinários: A Reunião");
    await elo(/^Extraordinários: A Reunião,/).click();
    await pagina.locator(".ficha-beirada").getByText("1h14", { exact: true }).waitFor();
    assert.deepEqual(await pagina.locator(".ficha-beirada .dado").allTextContents(), ["Filme", "2024", "1h14"]);
    const quebradas = () => pagina.locator("#ficha-nome").evaluate(({ firstChild: texto }) => [...texto.data.matchAll(/\S+/g)].filter(({ 0: palavra, index }) => {
      const trecho = document.createRange();
      trecho.setStart(texto, index);
      trecho.setEnd(texto, index + palavra.length);
      return new Set([...trecho.getClientRects()].map(({ top }) => Math.round(top))).size > 1;
    }).map(([palavra]) => palavra));
    for (const largura of [320, 360, 412, 760]) {
      await pagina.setViewportSize({ width: largura, height: 740 });
      assert.deepEqual(await quebradas(), [], `na tela de ${largura}`);
    }
    await c.fiscalizar("o nome comprido na ficha");
    await c.fechar();
  });

  naCasa("na ficha, o Quero ver de um parecido muda na hora, e a prateleira fica onde estava", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna");
    await elo(/^Duna,/).click();
    const parecidos = pagina.getByRole("list", { name: "Parecidos" });
    await parecidos.evaluate((el) => el.scrollTo({ left: 300, behavior: "instant" }));
    const rolada = await parecidos.evaluate((el) => el.scrollLeft);
    assert.ok(rolada > 200);
    await parecidos.getByRole("button").nth(2).click();
    await parecidos.getByRole("button").nth(2).getByText("Na lista", { exact: true }).waitFor();
    assert.equal(await parecidos.evaluate((el) => el.scrollLeft), rolada);
    await c.fechar();
  });

  naCasa("a saga que nenhuma coleção junta: o filme volta à série, até o episódio de que ele precisa", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const naPlaca = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
    await primeiraVez(c);
    await porNaLista(c, "Esferas", "Esferas: A Última Luz");
    await elo("Sortear").click();
    await filtrarSorteio(c, { Tipo: "Filmes" });
    await botao("Sortear").click();
    await naPlaca("Esferas");
    await pagina.getByText("Saiu Esferas: A Última Luz, mas este vem antes, mesmo fora dos filtros. Comece pelo T1 E1, “Piloto”, e vá até o T2 E9.").waitFor();
    await c.fiscalizar("a série antes do filme");
    await botao("Já vi até o T2 E9").click();
    await naPlaca("Esferas: A Última Luz");
    await pagina.getByText("Esferas: visto até o T2 E9.").waitFor();
    await elo("Ver a ficha").click();
    const ordem = pagina.getByRole("region", { name: "Na ordem" });
    await ordem.getByText("Você já viu o que vem antes deste.").waitFor();
    await ordem.getByText("3º", { exact: true }).waitFor();
    assert.deepEqual(await ordem.locator(".selo").allTextContents(), ["1º · visto", "2º · este", "3º"]);
    await elo(/^Esferas,/, ordem).click();
    await daVez(pagina, "T3 E1");
    await c.fechar();
  });

  naCasa("a série episódio por episódio: marca na ficha, segue na prateleira, e o sorteio continua do próximo", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "The Last of Us");
    const ficha = pagina.locator("#ficha");
    await elo(/^The Last of Us,/).click();
    await daVez(pagina, "Comece pelo T1 E1 Piloto 52 min · 16 episódios");
    await botao("Vi este").click();
    await pagina.getByText("The Last of Us: T1 E1 visto.").waitFor();
    await daVez(pagina, "O próximo é o T1 E2 A Chegada 52 min · Você viu 1 de 16");
    await botao("Desfazer").click();
    await daVez(pagina, "Comece pelo");

    // Quem já está adiantada marca o último que viu, e os de antes vão num toque.
    await botao("Ver os episódios").click();
    const temporada = ficha.getByLabel("Temporada");
    assert.deepEqual(await temporada.locator("option").allTextContents(), ["Temporada 1", "Temporada 2"]);
    await temporada.selectOption("Temporada 2");
    await botao("T2 E3, O Segredo").click();
    await pagina.getByText("Viu também os 11 de antes?").waitFor();
    await c.fiscalizar("a pessoa pulou para a frente");
    await botao("Vi", pagina.locator("#aviso")).click();
    await daVez(pagina, "T2 E4 A Volta 52 min · Você viu 12 de 16");
    assert.deepEqual(await temporada.locator("option").allTextContents(), ["Temporada 1 · vista", "Temporada 2 · 3 de 7"]);
    assert.equal(await ficha.locator(".episodio[aria-pressed=true]").count(), 3);
    await botao("T2 E3, O Segredo").click();
    await daVez(pagina, "T2 E3 O Segredo");
    await botao("T2 E3, O Segredo").click();
    await c.fiscalizar("a lista dos episódios");

    await botao("Voltar").click();
    assert.deepEqual(await c.cartazes("Assistindo"), ["The Last of Us"]);
    await elo(/^The Last of Us,.*, ver t2 e4$/).waitFor();
    await c.fiscalizar("a prateleira das começadas");
    // Na estante, o que ela está assistindo tem a parte dele, com o próximo episódio, e continua no que há para ver. A outra série
    // é de um streaming apagado: o sorteio lá embaixo só tem a começada para tirar.
    await porNaLista(c, "Fleabag");
    await elo("Ver tudo o que estou assistindo").click();
    const estante = pagina.locator(".estante");
    assert.equal(await botao("Assistindo 1").getAttribute("aria-pressed"), "true");
    const partes = await estante.getByRole("group", { name: "Mostrar" }).getByRole("button").evaluateAll((botoes) => botoes.map((b) => b.innerText.replace(/\s+/g, " ")));
    assert.deepEqual(partes, ["Para ver 2", "Assistindo 1", "Esperando 0", "Já vi 0"]);
    assert.deepEqual(await c.cartazes("Assistindo"), ["The Last of Us"]);
    assert.equal(await estante.locator(".cartao").count(), 1);
    await elo(/^The Last of Us,.*, próximo: t2 e4$/).waitFor();
    await c.fiscalizar("a estante do que ela está assistindo");
    await botao("Para ver 2").click();
    assert.deepEqual(await c.cartazes("Títulos da lista"), ["Fleabag", "The Last of Us"]);
    assert.equal(await estante.locator(".cartao").count(), 2);
    await elo("Minha lista").click();
    // O toque na capa abre a ficha, e marcar é lá dentro.
    await elo(/^The Last of Us,.*, próximo: t2 e4$/).click();
    await daVez(pagina, "T2 E4 A Volta 52 min · Você viu 12 de 16");
    await botao("Vi este").click();
    await daVez(pagina, "T2 E5 Do Outro Lado");
    await botao("Voltar").click();
    await pagina.getByText("Continuar T2 E5").waitFor();
    await tudoSalvo(pagina);
    await pagina.reload();
    await pagina.getByText("Continuar T2 E5").waitFor();

    await elo("Sortear").click();
    await botao("Sortear").click();
    await pagina.getByText("Continue no T2 E5, “Do Outro Lado”.").waitFor();
    assert.match(await c.letreiro(), /T2 E5 · 52 min · HBO Max$/);
    await c.fiscalizar("a série começada no sorteio");
    await botao("Vi este episódio").click();
    await pagina.getByText("Continue no T2 E6, “A Carta”.").waitFor();
    await c.fechar();
  });

  /* Decisão do Rafael: README.md, as melhorias aprovadas em 02/01/2027. */
  naCasa("sem o ajudante, o Continuar da prateleira abre o streaming da pessoa no celular; a série que não está em nenhum dela só diz qual é o próximo", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo, contexto } = c;
    await primeiraVez(c);
    await porNaLista(c, "The Last of Us", "Fleabag");
    for (const nome of ["The Last of Us", "Fleabag"]) {
      await elo(new RegExp(`^${nome},`)).first().click();
      await botao("Vi este").click();
      await botao("Voltar").click();
    }
    const assistindo = pagina.getByRole("region", { name: "Assistindo" });
    await assistindo.getByText("Próximo: T1 E2", { exact: true }).waitFor();
    const continuar = elo("Continuar The Last of Us, T1 E2");
    assert.equal(await assistindo.locator(".continuar").count(), 1);
    assert.match(await continuar.getAttribute("href"), /^https:\/\/play\.hbomax\.com\//);
    await c.fiscalizar("a prateleira com o Continuar");

    await contexto.route("https://play.hbomax.com/**", (rota) => rota.fulfill({ contentType: "text/html", body: "" }));
    const [janela] = await Promise.all([contexto.waitForEvent("page"), continuar.click()]);
    await janela.close();
    assert.equal(await pagina.locator("#ficha").isHidden(), true, "ela não passa pela ficha");
    await assistindo.getByText("Vendo agora").waitFor();
    assert.equal(await continuar.count(), 0);
    await voltarDepoisDe(pagina, 60);
    await pagina.locator("#pergunta").getByText(/The Last of Us/).waitFor();
    await c.fechar();
  });

  naCasa("a primeira tela é das prateleiras: o letreiro é pequeno, e a etiqueta fica na beirada da capa, sem tampar o nome dela nem ser cortada", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const conferirEtiquetas = async (onde) => {
      // Acha e mede de uma vez só: a prateleira que se redesenha no meio deixaria a etiqueta sem tamanho nenhum.
      const todas = await pagina.evaluate((aqui) => [...document.querySelectorAll(`${aqui} .etiqueta`)].filter((el) => el.checkVisibility()).map((el) => {
        const [etiqueta, capa, corte] = [el, el.closest(".caixinha"), el.closest(".fileira, .fita") || document.body].map((parte) => parte.getBoundingClientRect());
        return { dentro: etiqueta.bottom - capa.top, altura: etiqueta.height, sobra: etiqueta.top - corte.top };
      }), onde);
      assert.ok(todas.length, onde);
      for (const { dentro, altura, sobra } of todas) assert.ok(dentro > 0 && dentro < altura / 2 && sobra >= 0, `${onde}: ${JSON.stringify({ dentro, altura, sobra })}`);
    };
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Dark");
    const painel = await pagina.locator(".pequeno .letreiro-painel").boundingBox();
    assert.ok(painel.width <= 236 && painel.height <= 72, JSON.stringify(painel));
    await conferirEtiquetas('[aria-label="Minha lista"]');
    await elo(/^Duna,/).first().click();
    await pagina.locator("#ficha .creditos").waitFor();
    await conferirEtiquetas("#ficha .ficha-cabeca");
    await botao("Voltar").click();
    await elo("Catálogos").click();
    await pagina.locator('[aria-label="Catálogos"] .etiqueta').first().waitFor();
    await conferirEtiquetas('[aria-label="Catálogos"]');
    await elo("Sortear").click();
    await botao("Sortear").click();
    await pagina.locator(".fita.parada").waitFor();
    await conferirEtiquetas(".fita.parada .escolhido");
    await c.fechar();
  });

  naCasa("o que vai sair do streaming tem o último dia na capa, na ficha e no sorteio e, no último mês, a prateleira dele", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    /** O servidor soube da API até que dia o título fica num streaming. */
    const fica = (id, servico, dias) => casa.banco.prepare("UPDATE itens SET dados = json_set(dados, ?2, json(?3)), ordem = (SELECT MAX(ordem) + 1 FROM itens), mudou = mudou + 1 WHERE id = ?1")
      .bind(`titulos/${id}`, "$.porStreaming", JSON.stringify({ [servico]: { ate: Date.parse(`${haDias(-dias)}T23:59:00`) } })).run();
    const saem = pagina.getByRole("region", { name: "Saindo do ar" });
    const fitas = (onde) => onde.locator("li").evaluateAll((lis) => lis.map((li) => [li.querySelector("a").getAttribute("aria-label").split(",")[0], li.querySelector(".selo")?.innerText || ""]));
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Dark", "Matrix", "The Last of Us");
    await elo(/^The Last of Us,/).first().click();
    await botao("Vi este").click();
    await botao("Voltar").click();
    assert.equal(await saem.isVisible(), false);
    await tudoSalvo(pagina);
    for (const [id, servico, dias] of [["filme-438631", "hbomax", 40], ["serie-70523", "netflix", 9], ["serie-100088", "hbomax", 1], ["filme-603", "netflix", 5]]) await fica(id, servico, dias);
    await pagina.reload();
    await saem.waitFor();
    assert.deepEqual(await fitas(saem), [["The Last of Us", "Até amanhã"], ["Dark", `Até ${diaEMes(-9)}`]], "o Matrix ela vê na HBO Max, e o Duna ainda demora");
    assert.deepEqual(await fitas(pagina.getByRole("region", { name: "Assistindo" })), [["The Last of Us", "Até amanhã"]]);
    const paraVer = pagina.getByRole("region", { name: "Para ver", exact: true });
    assert.deepEqual(Object.fromEntries(await fitas(paraVer)), { Duna: `Até ${diaEMes(-40)}`, Dark: `Até ${diaEMes(-9)}`, Matrix: "", "The Last of Us": "Até amanhã" });
    assert.match(await saem.getByRole("link", { name: /^Dark,/ }).getAttribute("aria-label"), new RegExp(`, até ${diaEMes(-9)}$`));
    await c.fiscalizar("o que vai sair do streaming");

    await elo(/^Duna,/).first().click();
    await pagina.locator("#ficha .onde").getByText(`Fica até ${diaEMes(-40)}`, { exact: true }).waitFor();
    await c.fiscalizar("a ficha do que vai sair");
    await botao("Voltar").click();
    await elo("Sortear").click();
    await botao("Da minha lista").click();
    const ficaAte = pagina.getByText(`Fica na HBO Max até ${diaEMes(-40)}.`, { exact: true });
    // São quatro na lista, e o que saiu só volta depois dos outros.
    for (let vez = 0; vez < 4 && !(await ficaAte.isVisible()); vez++) {
      await botao(vez ? "Sortear outro" : "Sortear").click();
      await botao("Sortear outro").and(pagina.locator(":enabled")).waitFor();
    }
    assert.match(await c.letreiro(), /^Hoje tem DUNA /);
    await ficaAte.waitFor();

    // O que ela viu não tem mais pressa.
    await elo("Minha lista").click();
    for (const nome of ["The Last of Us", "Dark"]) {
      await saem.getByRole("link", { name: new RegExp(`^${nome},`) }).click();
      await botao("Já vi tudo").click();
      await botao("Voltar").click();
    }
    await saem.waitFor({ state: "hidden" });
    await c.fechar();
  });

  naCasa("cada streaming diz se o título é dublado, e o sorteio da lista pode trazer só os dublados", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    const ficha = pagina.locator("#ficha .onde");
    /** O servidor soube da API como se ouve um título em cada streaming. */
    const ouve = (id, sons) => casa.banco.prepare("UPDATE itens SET dados = json_set(dados, '$.porStreaming', json(?2)), ordem = (SELECT MAX(ordem) + 1 FROM itens), mudou = mudou + 1 WHERE id = ?1")
      .bind(`titulos/${id}`, JSON.stringify(Object.fromEntries(Object.entries(sons).map(([s, som]) => [s, { som }])))).run();
    const noLugar = async (nome, lugar) => {
      await elo(new RegExp(`^${nome},`)).first().click();
      const dito = emUmaLinha(await ficha.locator("li", { hasText: lugar }).locator(".apoio").first().innerText());
      await c.fiscalizar(`a ficha de ${nome} com o áudio`);
      await botao("Voltar").click();
      return dito;
    };
    await primeiraVez(c, { assina: ["Netflix", "HBO Max", "Globoplay"] });
    await porNaLista(c, "Duna", "Dark", "Matrix", "Cidade de Deus");
    await tudoSalvo(pagina);
    await elo("Sortear").click();
    await botao(/^Filtros/).click();
    const folha = pagina.getByRole("dialog", { name: "Filtros" });
    await folha.getByLabel("Tipo", { exact: true }).waitFor();
    // O feito aqui já se ouve em português, com ou sem a API.
    assert.equal(await folha.getByLabel("Áudio", { exact: true }).isVisible(), true);
    await botao("Pronto", folha).click();
    await filtrarSorteio(c, { Áudio: "Só dublados" });
    await sorteio.getByText("1 título no sorteio").waitFor();
    await sorteio.getByText("3 títulos ficam de fora: não sei se são dublados.", { exact: true }).waitFor();

    await ouve("filme-438631", { hbomax: "dublado" });
    await ouve("serie-70523", { netflix: "legendado" });
    await ouve("filme-598", { globoplay: "dublado", netflix: "legendado" });
    await pagina.reload();
    await elo("Minha lista").click();
    assert.equal(await noLugar("Duna", "HBO Max"), "Você assina · Dublado");
    assert.equal(await noLugar("Dark", "Netflix"), "Você assina · Só legendado");
    assert.equal(await noLugar("Cidade de Deus", "Globoplay"), "Você assina · abre na busca", "ele já foi feito em português");

    await elo("Sortear").click();
    await filtrarSorteio(c, { Áudio: "Só dublados" });
    await sorteio.getByText("2 títulos no sorteio").waitFor();
    await sorteio.getByText("1 título fica de fora: não sei se é dublado.", { exact: true }).waitFor();
    assert.equal(emUmaLinha(await botao(/^Filtros/).locator(".apoio").innerText()), "Filme e série · Só dublados · Só nos meus streamings");
    await c.fiscalizar("o sorteio só dos dublados");
    await filtrarSorteio(c, { Tipo: "Séries" });
    await sorteio.getByText("Nada com esses filtros").waitFor();
    await botao("Tirar os filtros", sorteio).click();

    // Sem o filtro, o que saiu diz como ele se ouve no lugar em que abre.
    await filtrarSorteio(c, { Tipo: "Séries" });
    await botao("Sortear", sorteio).click();
    await sorteio.getByText("Só legendado na Netflix.", { exact: true }).waitFor();
    assert.match(await c.letreiro(), /^Hoje tem DARK /);
    await c.fiscalizar("o que saiu, com o áudio");

    // A continuação dublada não entra enquanto o que vem antes dela é só legendado: é ele que o sorteio mandaria ver.
    await elo("Minha lista").click();
    await porNaLista(c, "Duna: Parte Dois");
    await tudoSalvo(pagina);
    await ouve("filme-693134", { hbomax: "dublado" });
    await pagina.reload();
    await elo("Sortear").click();
    await filtrarSorteio(c, { Áudio: "Só dublados" });
    await sorteio.getByText("3 títulos no sorteio").waitFor();
    await ouve("filme-438631", { hbomax: "legendado" });
    await pagina.reload();
    await elo("Sortear").click();
    await filtrarSorteio(c, { Áudio: "Só dublados" });
    await sorteio.getByText("1 título no sorteio").waitFor();
    await sorteio.getByText("1 título fica de fora: não sei se é dublado.", { exact: true }).waitFor();
    await c.fechar();
  });

  naCasa("no sorteio dos streamings, o dublado é conferido na hora: quem não é dá a vez, e um sorteio só faz algumas perguntas", async (casa, abrir) => {
    // De 2024, na HBO Max, ficam só duas continuações, as duas da Duna.
    casa.mundo.mudar = Object.fromEntries([2, 3, 4, 5, 6].map((volta) => [volta * 10_000_000 + 693134, { 8: [] }]));
    const c = await abrir();
    const { pagina, botao, elo, contexto } = c;
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    const perguntados = [];
    let som = () => "legendado";
    await contexto.route("**/api/links/movie/*", (rota) => {
      const [, id] = rota.request().url().match(/movie\/(\d+)/);
      perguntados.push(id);
      return rota.fulfill({ json: { opcoes: [{ servico: "hbo", tipo: "subscription", video: null, som: som(id), link: "https://play.hbomax.com/movie/33333333-2222-3333-4444-555555555555" }], ate: Date.now() + 1e9 } });
    });
    await primeiraVez(c, { assina: ["Netflix", "HBO Max", "Claro tv+"] });
    await elo("Sortear").click();
    await botao("Dos streamings").click();
    await botao(/^Filtros/).click();
    assert.equal(await pagina.getByRole("dialog", { name: "Filtros" }).getByLabel("Áudio", { exact: true }).isVisible(), false, "sem a chave dos links, ninguém sabe");
    await pagina.evaluate((chave) => fetch("/api/links/chave", { method: "PUT", body: JSON.stringify({ chave }) }), CHAVE_DOS_LINKS);
    await pagina.reload();
    await elo("Sortear").click();
    await botao("Dos streamings").click();
    await filtrarSorteio(c, { Tipo: "Filmes", Áudio: "Só dublados" });
    await sorteio.getByText("Se é dublado, eu confiro na hora. O que só está no Claro tv+ fica de fora: lá, não dá para saber.", { exact: true }).waitFor();
    await c.fiscalizar("o sorteio dos streamings só com os dublados");

    const sortear = async () => {
      const antes = perguntados.length;
      await botao(/^Sortear( outro)?$/, sorteio).click();
      await botao(/^Sortear( outro)?$/, sorteio).and(pagina.locator(":enabled")).waitFor();
      return perguntados.slice(antes);
    };
    await botao("HBO Max", sorteio).click();
    await sorteio.getByText("Se é dublado, eu confiro na hora.", { exact: true }).waitFor();
    const quatro = await sortear();
    await sorteio.getByText("Nenhum dos que saíram agora é dublado. Sorteie de novo ou mude os filtros.").waitFor();
    assert.equal(new Set(quatro).size, 4, "cada um é perguntado uma vez, e o sorteio para no quarto");
    som = () => (perguntados.length % 2 ? "legendado" : "dublado");
    await sortear();
    assert.match(await c.letreiro(), /^(Hoje tem|Antes, veja) /);
    assert.equal(await sorteio.getByText(/^(Dublado|Só legendado)/).count(), 0, "ela já pediu os dublados");

    // Numa franquia, o que conta é o som do que o sorteio manda ver antes.
    for (const [umDublado, esperado] of [["693134", "O QUE VER HOJE? "], ["438631", "Antes, veja DUNA "]]) {
      som = (id) => (id === umDublado ? "dublado" : "legendado");
      await pagina.reload();
      await elo("Sortear").click();
      await botao("Dos streamings").click();
      await botao("HBO Max", sorteio).click();
      await filtrarSorteio(c, { Tipo: "Filmes", Áudio: "Só dublados", "Ano de lançamento": "2024" });
      assert.deepEqual([...new Set(await sortear())], ["438631"]);
      assert.ok((await c.letreiro()).startsWith(esperado), await c.letreiro());
    }

    // Com poucas perguntas sobrando no mês, elas ficam para o Abrir e para a TV.
    await casa.banco.prepare("INSERT INTO perguntas (dia, quantas) VALUES (?1, 800) ON CONFLICT (dia) DO UPDATE SET quantas = 800").bind(haDias(0)).run();
    await pagina.reload();
    await elo("Sortear").click();
    await botao("Dos streamings").click();
    await botao(/^Filtros/).click();
    assert.equal(await pagina.getByRole("dialog", { name: "Filtros" }).getByLabel("Áudio", { exact: true }).isVisible(), false);
    await c.fechar();
  });

  naCasa("no alto da ficha, do que o título trata e o trailer: a história comprida abre no Ler tudo, e a curta não tem o que abrir", async (casa, abrir) => {
    casa.mundo.mudar[438631] = { sinopse: "Uma frase comprida conta o começo da história deste filme. ".repeat(8).trim() };
    casa.mundo.mudar[603] = { sinopse: "Uma história curta.", semTrailer: true };
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const ficha = pagina.locator("#ficha");
    const historia = ficha.locator(".sinopse");
    const linhas = () => historia.evaluate((el) => [el.clientHeight, el.scrollHeight].map((altura) => Math.round(altura / parseFloat(getComputedStyle(el).lineHeight))));
    const noAlto = async (alvo) => (await alvo.boundingBox()).y;
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Matrix");
    await elo(/^Duna,/).first().click();
    await ficha.locator(".creditos").waitFor();
    await botao("Ler tudo", ficha).waitFor();
    const [aparecem, todas] = await linhas();
    assert.ok(aparecem === 3 && todas > 8, `${aparecem} de ${todas} linhas`);
    const naLista = botao("Na lista", ficha);
    assert.ok(await noAlto(historia) < await noAlto(naLista) && await noAlto(naLista) < 640, "do que ele trata vem antes dos botões, na primeira tela");
    const trailer = elo("Trailer", ficha);
    assert.ok(await noAlto(trailer) < 160);
    assert.equal(await trailer.getAttribute("href"), "https://www.youtube.com/watch?v=8g18jFHCLXk");
    await c.fiscalizar("o alto da ficha");

    await botao("Ler tudo", ficha).click();
    assert.deepEqual(await linhas(), [todas, todas]);
    await c.fiscalizar("a ficha com a história inteira");
    // O que muda na ficha não fecha o que a pessoa está lendo.
    await naLista.click();
    await botao("Quero ver", ficha).waitFor();
    assert.deepEqual(await linhas(), [todas, todas]);
    await botao("Ler menos", ficha).click();
    assert.deepEqual(await linhas(), [3, todas]);
    await botao("Ler tudo", ficha).click();
    await botao("Voltar").click();

    await elo(/^Matrix,/).first().click();
    await ficha.getByText("Uma história curta.").waitFor();
    await ficha.locator(".creditos").waitFor();
    assert.equal(await ficha.getByRole("button", { name: /^Ler/ }).count(), 0);
    assert.match(await elo("Buscar trailer", ficha).getAttribute("href"), /youtube\.com\/results\?search_query=Matrix%201999%20trailer$/);
    await c.fiscalizar("a ficha com a história curta e sem trailer");
    await c.fechar();
  });

  naCasa("a série em dia espera o próximo episódio fora do sorteio, e a que acabou vai para Já vi", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c, { assina: ["Netflix", "Prime Video"] });
    await porNaLista(c, "Dan Da Dan", "Fleabag");
    const ficha = pagina.locator("#ficha");
    const verTudo = async (nome) => {
      await elo(new RegExp(`^${nome},`)).click();
      // A ficha nova troca os elementos de lugar quando chega, e o clique do mouse que começa antes e acaba depois dela se perde.
      await ficha.locator(".creditos").waitFor();
      await botao("Ver os episódios").click();
      for (const qual of ["Temporada 1", "Temporada 2"]) {
        await ficha.getByLabel("Temporada").selectOption(qual);
        await botao("Vi todos").click();
        await botao("Desmarcar").waitFor();
      }
    };
    await verTudo("Dan Da Dan");
    await ficha.getByText("Você viu os 22 episódios").waitFor();
    await daVez(pagina, "O próximo sai em 07/01/2099. Quando ele sair, ela volta sozinha para Assistindo, no alto da lista.");
    // A 2ª temporada segue a conta da primeira: do 13 ao 22, e os dois que ainda vão sair.
    await ficha.locator(".por-sair").first().waitFor();
    assert.deepEqual(await ficha.locator(".episodio-numero").allTextContents(), Array.from({ length: 12 }, (_, i) => String(13 + i)));
    assert.deepEqual(await ficha.locator(".por-sair .apoio").allTextContents(), ["Sai em 07/01/2099", "Ainda sem data"]);
    await c.fiscalizar("a série em dia");
    // Tirada da lista, a série não guarda o que a pessoa viu; desfeito, volta tudo.
    await botao("Na lista").click();
    await daVez(pagina, "Comece pelo T1 E1");
    assert.equal(await ficha.locator(".episodio[aria-pressed=true]").count(), 0);
    await botao("Desfazer").click();
    await daVez(pagina, "Você viu os 22 episódios");
    await botao("Voltar").click();
    await elo(/^Dan Da Dan,.*, sai 07\/01\/2099$/).waitFor();
    assert.deepEqual([await c.cartazes("Esperando episódio novo"), await c.cartazes("Para ver")], [["Dan Da Dan"], ["Fleabag"]]);
    assert.equal(await pagina.getByRole("heading", { name: /^Assistindo/ }).isHidden(), true);

    await elo("Sortear").click();
    await pagina.getByText("1 título no sorteio").waitFor();
    await botao("Sortear").click();
    await pagina.getByText("Comece pelo T1 E1, “Piloto”.").waitFor();
    await elo("Minha lista").click();
    await verTudo("Fleabag");
    await pagina.getByText("Fleabag acabou e foi para Já vi.").waitFor();
    await ficha.getByText("A série acabou.").waitFor();
    await botao("Voltar").click();
    assert.deepEqual(await c.cartazes("Já vi"), ["Fleabag"]);
    await elo("Sortear").click();
    await botao("Sortear outro").waitFor();
    await filtrarSorteio(c, { Tipo: "Séries" });
    await pagina.getByText("Você está em dia").waitFor();
    await c.fiscalizar("em dia no sorteio");
    await c.fechar();
  });

  naCasa("o Já vi tudo da série que ainda vai ter episódio não a tira da lista: ela espera, com a data do próximo", async (casa, abrir) => {
    const c = await abrir({ tela: [320, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Estreia da Semana", "Dan Da Dan", "Duna");
    const ficha = pagina.locator("#ficha");
    await elo(/^Dan Da Dan,/).click();
    await botao("Já vi tudo").click();
    await pagina.getByText("Dan Da Dan fica na lista. O próximo episódio sai em 07/01/2099.").waitFor();
    await botao("Voltar").click();
    const acesos = () => ficha.locator(".ficha-acoes button").evaluateAll((botoes) => botoes.map((b) => [b.innerText.trim(), b.getAttribute("aria-pressed")]));
    await elo(/^Estreia da Semana,/).click();
    await botao("Vi este").click();
    await botao("Já vi tudo").click();
    await pagina.getByText(`Estreia da Semana fica na lista. O próximo episódio sai em ${diaEMes(-5)}.`).waitFor();
    const semDizer = [["Gostei", "false"], ["Não gostei", "false"]];
    assert.deepEqual(await acesos(), [["Na lista", "true"], ["Já vi tudo", "true"], ...semDizer]);
    await daVez(pagina, `Você viu os 2 episódios O próximo sai em ${diaEMes(-5)}. Quando ele sair, ela volta sozinha para Assistindo, no alto da lista.`);
    assert.equal(await botao("Vou ver na TV").count(), 0, "não há o que ver agora");
    await c.fiscalizar("a série vista até onde vai");

    await botao("Já vi tudo").click();
    await pagina.getByText("Estreia da Semana: episódios desmarcados.").waitFor();
    assert.deepEqual(await acesos(), [["Na lista", "true"], ["Já vi tudo", "false"], ...semDizer]);
    await daVez(pagina, "O próximo é o T1 E2");
    await botao("Desfazer").click();
    await daVez(pagina, "Você viu os 2 episódios");

    await botao("Voltar").click();
    assert.deepEqual([await c.cartazes("Esperando episódio novo"), await c.cartazes("Para ver")], [["Estreia da Semana", "Dan Da Dan"], ["Duna"]], "a do episódio mais próximo primeiro");
    await elo(new RegExp(`^Estreia da Semana,.*, sai ${diaEMes(-5)}$`)).waitFor();
    assert.equal(await pagina.getByRole("heading", { name: /^Já vi/ }).isHidden(), true);
    await c.fiscalizar("a prateleira das que esperam episódio");
    await elo("Ver tudo o que espera episódio novo").click();
    assert.equal(await botao("Esperando 2").getAttribute("aria-pressed"), "true");
    await elo(/^Estreia da Semana,/).waitFor();
    assert.deepEqual(await c.cartazes("Títulos da lista"), ["Estreia da Semana", "Dan Da Dan"]);
    await c.fiscalizar("a estante das que esperam episódio");
    await botao("Já vi 0").click();
    await pagina.getByText("Você ainda não marcou nada como visto").waitFor();
    await elo("Minha lista").click();
    await pagina.getByRole("searchbox").fill("Dark");
    await elo(/^Dark/).click();
    await botao("Já vi tudo").waitFor();
    await c.fiscalizar("a ficha da série que não está na lista, no celular pequeno");
    await c.fechar();
  });

  naCasa("a temporada comprida vem em partes, e cada uma abre no episódio da vez", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "One Piece: A Série");
    const ficha = pagina.locator("#ficha");
    await elo(/^One Piece/).click();
    await botao("Ver os episódios").click();
    const temporada = ficha.getByLabel("Temporada");
    assert.deepEqual(await temporada.locator("option").allTextContents(), ["T1 · 1 a 50", "T1 · 51 a 100", "T1 · 101 a 120"]);
    await temporada.selectOption("T1 · 51 a 100");
    assert.equal(await ficha.locator(".episodio").count(), 50);
    await botao("T1 E60, Episódio 60").click();
    await pagina.getByText("Viu também os 59 de antes?").waitFor();
    await botao("Vi", pagina.locator("#aviso")).click();
    await daVez(pagina, "Você viu 60 de 120");
    await c.fiscalizar("a temporada em partes");
    await tudoSalvo(pagina);
    await pagina.reload();
    await botao("Ver os episódios").click();
    assert.equal(await temporada.inputValue(), "1-51");
    await c.fechar();
  });

  naCasa("quem volta do streaming depois de dar o tempo diz num toque o que viu", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Dark");
    const pergunta = pagina.locator("#pergunta");

    await elo(/^Duna,/).click();
    await irAoStreaming(c);
    await voltarDepoisDe(pagina, 60);
    assert.equal(await pergunta.isHidden(), true, "no meio do filme, não pergunta");
    await voltarDepoisDe(pagina, 65);
    await pergunta.getByText("Viu Duna até o fim?").waitFor();
    await c.fiscalizar("a pergunta por cima da ficha");
    await botao("Voltar").click();
    await c.fiscalizar("a pergunta por cima da lista");
    await botao("Vi", pergunta).click();
    await pagina.getByText("Duna foi para Já vi.").waitFor();
    assert.equal(await pergunta.isHidden(), true);
    assert.deepEqual(await c.cartazes("Já vi"), ["Duna"]);

    // Na série, a ficha aberta já sabe qual é a vez, e o tempo que passou deu para dois.
    await elo(/^Dark,/).click();
    await botao("Vi este").click();
    await irAoStreaming(c);
    await voltarDepoisDe(pagina, 100);
    await pergunta.getByText("Dark: até qual você viu?").waitFor();
    assert.deepEqual(await pergunta.getByRole("button").allTextContents(), ["T1\u00a0E2", "T1\u00a0E3", "Nenhum"], "o T1 não se separa do E2 no fim da linha");
    await c.fiscalizar("a pergunta da série");
    await botao("T1 E3", pergunta).click();
    await pagina.getByText("Dark: T1 E2 e T1 E3 vistos.").waitFor();
    await daVez(pagina, "Você viu 3 de 27");

    // O app fechado e aberto de novo ainda pergunta; quem não acabou responde uma vez só.
    await irAoStreaming(c);
    // Aberta de novo, a página volta ao relógio de verdade.
    await pagina.evaluate(() => {
      const vendo = JSON.parse(localStorage.getItem("quero-ver:vendo"));
      const passaram = Date.now() - performance.timeOrigin + 50 * 60_000;
      const partes = vendo.partes.map((p) => ({ ...p, de: p.de - passaram, ate: p.ate - passaram }));
      localStorage.setItem("quero-ver:vendo", JSON.stringify({ ...vendo, partes, em: vendo.em - passaram }));
    });
    await pagina.reload();
    await pergunta.getByText("Viu Dark T1 E4 até o fim?").waitFor();
    await botao("Ainda não", pergunta).click();
    assert.equal(await pergunta.isHidden(), true);
    await pagina.reload();
    await daVez(pagina, "T1 E4");
    assert.equal(await pergunta.isHidden(), true);
    await c.fechar();
  });

  naCasa("quem emendou muitos episódios escolhe até qual pelos números, uma temporada embaixo da outra", async (casa, abrir) => {
    casa.mundo.mudar[70523] = { minutos: 11 };
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Dark");
    const pergunta = pagina.locator("#pergunta");
    await elo(/^Dark,/).click();
    await irAoStreaming(c);
    await pagina.getByText("Quando você voltar, o app pergunta se você viu o T1 E1 até o fim. Se emendar os próximos, ele pergunta até qual.").waitFor();
    await c.fiscalizar("a ficha, contando a série");
    await voltarDepoisDe(pagina, 24 * 60);
    await pergunta.getByText("Dark: até qual você viu?").waitFor();
    assert.deepEqual(await pergunta.locator(".ate-qual").allInnerTexts().then((linhas) => linhas.map((l) => l.split(/\s+/).join(" "))), ["T1 1 2 3 4 5 6 7 8 9", "T2 1 2 3 4 5 6 7 8 9", "T3 1 2 3 4"]);
    await c.fiscalizar("a pergunta com muitos episódios");
    await botao("T2 E3", pergunta).click();
    await pagina.getByText("Dark: T1 E1 a T2 E3 vistos.").waitFor();
    await daVez(pagina, "Você viu 12 de 27");
    await c.fechar();
  });

  naCasa("os filtros do Sortear ficam num botão só, que diz quais estão valendo; a folha conta quantos títulos sobram e tira todos", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Dark", "Matrix");
    await elo("Sortear").click();
    const filtros = botao(/^Filtros/);
    const folha = pagina.getByRole("dialog", { name: "Filtros" });
    const valem = async () => [emUmaLinha(await filtros.locator(".apoio").innerText()), (await filtros.getAttribute("class")).includes("filtrando")];
    const sobram = (texto) => folha.getByRole("status").getByText(texto, { exact: true }).waitFor();
    const deSaida = ["Filme e série · Só nos meus streamings", false];
    await pagina.getByText("3 títulos no sorteio").waitFor();
    assert.deepEqual(await valem(), deSaida);

    await filtros.click();
    await sobram("3 títulos no sorteio");
    assert.equal(await botao("Tirar os filtros", folha).count(), 0);
    await folha.getByLabel("Tipo", { exact: true }).selectOption({ label: "Filmes" });
    await sobram("2 títulos no sorteio");
    await folha.getByLabel("Ano de lançamento", { exact: true }).selectOption({ label: "2021" });
    await sobram("1 título no sorteio");
    await c.fiscalizar("a folha dos filtros do sorteio");
    // O gesto de voltar do celular fecha a folha, e o que foi escolhido fica.
    await pagina.keyboard.press("Escape");
    await folha.waitFor({ state: "hidden" });
    assert.deepEqual(await valem(), ["Filmes · 2021 · Só nos meus streamings", true]);
    await c.fiscalizar("o Sortear com os filtros valendo");
    await botao("Dos streamings").click();
    assert.deepEqual(await valem(), ["Filmes · 2021", true], "o onde ver é só da lista");
    await botao("Da minha lista").click();
    await filtros.click();
    await botao("Tirar os filtros", folha).click();
    await sobram("3 títulos no sorteio");
    await botao("Pronto", folha).click();
    assert.deepEqual(await valem(), deSaida);

    await filtrarSorteio(c, { Duração: "Até 30 min" });
    await pagina.getByText("Nada com esses filtros").waitFor();
    await c.fiscalizar("nada com esses filtros");
    await botao("Mudar os filtros").click();
    await sobram("Nada no sorteio");
    await botao("Pronto", folha).click();
    await botao("Tirar os filtros").click();
    await pagina.getByText("3 títulos no sorteio").waitFor();
    assert.deepEqual(await valem(), deSaida);
    await c.fechar();
  });

  naCasa("mudar o filtro com a fita correndo começa de novo, sem mostrar o que ia sair", async (casa, abrir) => {
    const c = await abrir({ movimento: true });
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Matrix Resurrections", "Dark");
    await elo("Sortear").click();
    await filtrarSorteio(c, { Tipo: "Filmes" });
    await botao("Sortear").click();
    await pagina.locator(".letreiro.correndo").waitFor();
    await pagina.evaluate(() => {
      window.recados = [];
      const aviso = document.querySelector("[aria-label=Sorteio] [role=status]");
      new MutationObserver(() => aviso.textContent && window.recados.push(aviso.textContent)).observe(aviso, { childList: true, subtree: true });
    });
    await filtrarSorteio(c, { Tipo: "Séries" });
    await pagina.getByText("1 título no sorteio").waitFor();
    assert.ok(await botao("Sortear").isEnabled());
    // O tempo de a fita antiga chegar ao fim, com a volta até o filme que vem antes.
    await pagina.waitForTimeout(5500);
    assert.match(await c.letreiro(), /1 título no sorteio$/i);
    assert.deepEqual(await pagina.evaluate(() => window.recados), []);
    await botao("Sortear").click();
    await pagina.getByRole("heading", { name: "Dark", exact: true }).waitFor();
    await botao("Sortear outro").waitFor();
    await c.fechar();
  });

  naCasa("o Abrir cai na página do título dentro do streaming, e, sem ela, no próprio streaming", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, contexto, botao, elo } = c;
    await contexto.route("https://play.hbomax.com/", (rota) => rota.fulfill({ contentType: "text/html", body: "" }));
    await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
    await porNaLista(c, "Duna", "O Farol Achado", "O Farol Sumido", "Parasita", "Hereditário");
    const naFicha = async (nome) => {
      await elo(new RegExp(`^${nome},`), pagina.getByRole("list", { name: "Para ver" })).click();
      await pagina.locator("#ficha").getByRole("heading", { name: nome, exact: true }).waitFor();
    };
    const linha = (servico) => pagina.locator(".onde li", { hasText: servico });
    await naFicha("Duna");
    assert.equal(await elo("Abrir Duna em HBO Max").getAttribute("href"), "https://play.hbomax.com/movie/e7dc7b3a-a494-4ef1-8107-f4308aa6bbf7", "a conferida");
    await botao("Voltar").click();
    await naFicha("O Farol Achado");
    await pagina.locator('.onde a[href="https://play.hbomax.com/movie/99999999-2222-3333-4444-555555555555"]').waitFor();
    assert.match(await linha("HBO Max").innerText(), /Você assina\s+Abrir/, "com a página certa, não há o que explicar");
    await botao("Voltar").click();
    await naFicha("O Farol Sumido");
    await linha("HBO Max").getByText("Você assina · abre na tela inicial").waitFor();
    await pagina.getByText("Onde abre na tela inicial, o nome vai copiado: é só colar na busca.").waitFor();
    assert.equal(await elo("Abrir O Farol Sumido em HBO Max").getAttribute("href"), "https://play.hbomax.com/");
    await c.fiscalizar("ficha sem a página do título");
    const [janela] = await Promise.all([contexto.waitForEvent("page"), elo("Abrir O Farol Sumido em HBO Max").click()]);
    await janela.close();
    assert.equal(await pagina.evaluate(() => navigator.clipboard.readText()), "O Farol Sumido");
    await botao("Voltar").click();
    await naFicha("Parasita");
    assert.equal(await elo("Abrir Parasita em Prime Video").getAttribute("href"), "https://www.primevideo.com/search?phrase=Parasita");
    await botao("Voltar").click();
    await naFicha("Hereditário");
    await linha("Apple TV").getByText("Para alugar ou comprar · abre na busca").waitFor();
    await c.fiscalizar("ficha só com aluguel");

    // No sorteio, quem vai cair na tela inicial fica sabendo antes de tocar.
    await botao("Voltar").click();
    await elo("Sortear").click();
    const recado = pagina.getByText("O nome vai copiado: é só colar na busca.", { exact: true });
    const placa = pagina.locator(".letreiro:visible h1");
    for (let nome = await placa.getAttribute("aria-label"); nome !== "O Farol Sumido";) {
      assert.equal(await recado.isHidden(), true, nome);
      await botao(/^Sortear/).click();
      await pagina.waitForFunction((antes) => ![antes, "Hoje tem...", "Procurando"].includes([...document.querySelectorAll(".letreiro h1")].find((el) => el.checkVisibility()).getAttribute("aria-label")), nome);
      nome = await placa.getAttribute("aria-label");
    }
    await recado.waitFor();
    await c.fiscalizar("sorteado sem a página do título");
    await c.fechar();
  });

  naCasa("no Onde assistir, cada loja que aluga ou vende tem a própria linha com o Abrir, depois dos streamings", async (casa, abrir) => {
    casa.mundo.mudar = { 693134: { 8: [1899], 9: [10, 2] }, 157336: { 8: [119, 1899], 9: [2, 10] }, 346698: { 8: [1825], 9: [1899, 2] } };
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c, { assina: ["HBO Max"] });
    const conferir = async (nome, esperadas, porque) => {
      await pagina.getByRole("searchbox").fill(nome);
      await elo(new RegExp(`^${nome}`)).first().click();
      await pagina.locator("#ficha").getByRole("heading", { name: nome, exact: true }).waitFor();
      await conferirOnde(pagina, esperadas, porque);
    };
    // Na loja, mesmo com a página do título, o botão não acende: há onde ver sem pagar à parte.
    await conferir("Duna: Parte Dois", [
      ["HBO Max", "Você assina", true], ["Apple TV", "Para alugar ou comprar · abre na busca", false], ["Prime Video", "Para alugar ou comprar", false],
    ]);
    assert.match(await elo("Abrir Duna: Parte Dois em Prime Video").getAttribute("href"), /^https:\/\/www\.primevideo\.com\/detail\/\w+$/);
    assert.equal(await elo("Abrir Duna: Parte Dois em Apple TV").getAttribute("href"), "https://tv.apple.com/br/search?term=Duna%3A%20Parte%20Dois");
    await c.fiscalizar("ficha com streaming e lojas");
    await botao("Voltar").click();
    await conferir("Interestelar", [
      ["HBO Max", "Você assina", true], ["Prime Video", "Por assinatura, aluguel ou compra · abre na busca", false], ["Apple TV", "Para alugar ou comprar · abre na busca", false],
    ], "a loja que também é streaming não se repete");
    await botao("Voltar").click();
    await conferir("Barbie", [
      ["HBO Max", "Você assina, canal dentro do Prime Video · abre na busca", false], ["Apple TV", "Para alugar ou comprar · abre na busca", false], ["HBO Max", "Para alugar ou comprar", false],
    ], "a loja e o canal do mesmo nome dentro de outro são dois lugares");
    await c.fechar();
  });

  /* Decisão do Rafael: README.md, 01/01/2027, o que ele assina separado e com mais destaque do que o resto. */
  naCasa("o que a pessoa assina vem na frente e em destaque, e o resto, separado e apagado, em todas as telas", async (casa, abrir) => {
    casa.mundo.mudar = { 157336: { 8: [8, 1899], 9: [2] } };
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c, { assina: [] });
    const assinar = (...meus) => pagina.evaluate(async (ids) => (await import("/js/nucleo.js")).salvarAjustes({ meus: ids }), meus);
    const naFicha = async (esperadas, grupos) => {
      await elo(/^Interestelar,/).first().click();
      await pagina.locator("#ficha").getByRole("heading", { name: "Interestelar", exact: true }).waitFor();
      await conferirOnde(pagina, esperadas);
      assert.deepEqual(await pagina.locator(".onde").evaluateAll((listas) => listas.map((l) => [l.className, l.children.length])), grupos);
    };
    const separa = pagina.getByRole("heading", { name: "Fora da sua assinatura", exact: true });
    const naoDa = pagina.getByText("Não dá para ver com o que você assina hoje.", { exact: true });
    await porNaLista(c, "Interestelar");

    // Sem dizer o que assina, não há o que separar: acende o melhor de todos.
    const [netflix, apple] = [["Netflix", "Por assinatura · abre na busca", false], ["Apple TV", "Para alugar ou comprar · abre na busca", false]];
    await naFicha([netflix, ["HBO Max", "Por assinatura", true], apple], [["onde", 3]]);
    assert.equal(await separa.count(), 0);
    await botao("Voltar").click();
    const trilho = pagina.locator("[aria-label=Catálogos]").getByRole("group", { name: "Streaming" });
    const placas = () => trilho.locator("> :not(.seletor)").evaluateAll((partes) => partes.map((p) => `${p.className}: ${p.innerText.replace("\u00a0", " ")}`));
    await elo("Catálogos").click();
    await botao("Netflix", trilho).waitFor();
    assert.ok((await placas()).every((p) => p.startsWith("placa-botao: ")), "sem dizer o que assina, todas as placas são iguais");

    await assinar("hbomax", "crunchyroll");
    await trilho.locator(".divisa-do-trilho").waitFor();
    const comDivisa = await placas();
    assert.deepEqual(comDivisa.slice(0, 5), ["placa-botao minha: Os meus", "placa-botao minha: HBO Max", "placa-botao minha: Crunchyroll", "divisa-do-trilho: Você não assina", "placa-botao de-fora: Netflix"]);
    assert.ok(comDivisa.slice(4).every((p) => p.startsWith("placa-botao de-fora: ")));
    await elo("Minha lista").click();
    await naFicha([["HBO Max", "Você assina", true], netflix, apple], [["onde tem", 1], ["onde de-fora", 2]]);
    await separa.waitFor();
    assert.equal(await naoDa.count(), 0);
    // O que ela faz com o que assina fica junto dele: o Vou ver na TV vem antes do que está fora.
    const alturaDe = (qual) => qual.evaluate((e) => e.getBoundingClientRect().top);
    assert.ok(await alturaDe(botao("Vou ver na TV")) < await alturaDe(separa));
    await c.fiscalizar("ficha com os streamings separados");
    await botao("Voltar").click();
    // Sem nada que ela tenha, a ficha diz isso, e nem o que abre na página do filme acende.
    await assinar("crunchyroll");
    await naFicha([netflix, ["HBO Max", "Por assinatura", false], apple], [["onde de-fora", 3]]);
    await naoDa.waitFor();
    assert.ok(await alturaDe(separa) < await alturaDe(botao("Vou ver na TV")));
    await botao("Voltar").click();
    await assinar("hbomax", "crunchyroll");

    // Na busca, só a etiqueta do que ela assina é colorida; o filtro da estante e o cadastro à mão vêm em dois grupos.
    await pagina.getByRole("searchbox").fill("Interestelar");
    const etiquetas = pagina.locator(".linha", { hasText: "Interestelar" }).first().locator(".placa");
    await etiquetas.nth(1).waitFor();
    assert.deepEqual(await etiquetas.evaluateAll((todas) => todas.map((p) => [p.innerText, p.className])), [["HBO Max", "placa"], ["Netflix", "placa de-fora"]]);
    await botao("Limpar a busca").click();
    const osGrupos = async (campo) => {
      await campo.locator("optgroup").nth(1).waitFor({ state: "attached" });
      return campo.locator("optgroup").evaluateAll((grupos) => grupos.map((g) => [g.label, [...g.children].map((o) => o.label)]));
    };
    await elo("Ver tudo o que quero ver").click();
    assert.deepEqual(await osGrupos(pagina.getByLabel("Streaming", { exact: true })), [["Você assina", ["HBO Max (1)"]], ["Você não assina", ["Netflix (1)"]]]);
    await botao("Voltar").click();
    await pagina.getByRole("searchbox").fill("A fita do casamento");
    await botao("Cadastrar à mão").click();
    const ondeEsta = await osGrupos(pagina.getByLabel("Onde está"));
    assert.deepEqual([ondeEsta[0], ondeEsta[1][0], ondeEsta[1][1][0]], [["Você assina", ["HBO Max", "Crunchyroll"]], "Você não assina", "Netflix"]);

    // Nos ajustes, o que ela acende ou apaga só muda de lugar quando a tela se refaz: quem errou o toque desfaz ali mesmo.
    await elo("Ajustes").click();
    const nosAjustes = pagina.getByRole("group", { name: "Streamings que você assina" });
    const nomes = async () => {
      await botao("Netflix", nosAjustes).waitFor();
      return (await nosAjustes.locator("> *").allInnerTexts()).slice(0, 5).map((nome) => nome.toLowerCase());
    };
    const antes = ["hbo max", "crunchyroll", "você não assina", "netflix", "prime video"];
    assert.deepEqual(await nomes(), antes);
    await botao("Prime Video", nosAjustes).click();
    await botao("HBO Max", nosAjustes).click();
    assert.deepEqual(await nomes(), antes);
    await botao("Voltar").click();
    await elo("Ajustes").click();
    assert.deepEqual(await nomes(), ["prime video", "crunchyroll", "você não assina", "netflix", "hbo max"]);
    await c.fiscalizar("ajustes com os streamings separados");
    await c.fechar();
  });

  naCasa("no Claro tv+, o Abrir cai na página do título que está na tela, e a dos da lista o servidor já deixa pronta", async (casa, abrir) => {
    const { mundo } = casa;
    mundo.mudar = { 157336: { 8: [484] }, 27205: { 8: [], 9: [484] }, 346698: { 8: [484] }, 1184918: { 8: [484] }, 129: { 8: [484] }, 496243: { 8: [484] } };
    const doClaro = (id, title, ano, canais = [{ name: "Claro Video", isFree: true }]) => ({ id, title, type: "movie", ano, canais });
    let chegar;
    mundo.claro = new Promise((pronto) => (chegar = () => pronto([
      doClaro(3001, "Interestelar", 2014), doClaro(3002, "A Origem", 2010), doClaro(3003, "Robô Selvagem", 2024), doClaro(3004, "A Viagem de Chihiro", 2001),
      doClaro(3005, "Parasita", 2019),
    ])));
    const c = await abrir({ tela: [360, 640] });
    const { pagina, contexto, botao, elo } = c;
    await contexto.route("https://www.clarotvmais.com.br/**", (rota) => rota.fulfill({ contentType: "text/html", body: "" }));
    await primeiraVez(c, { assina: ["Claro tv+"] });
    const pedidos = () => mundo.pedidos.filter((p) => p.startsWith("GET /api/claro/")).map((p) => decodeURIComponent(p.slice("GET /api/claro/".length)));
    const daBusca = async (nome) => {
      await pagina.getByRole("searchbox").fill(nome);
      await elo(new RegExp(`^${nome}`)).first().click();
      await pagina.locator("#ficha").getByRole("heading", { name: nome, exact: true }).waitFor();
    };
    const linha = pagina.locator(".onde li", { hasText: "Claro tv+" });
    const naPagina = async (id, nome) => assert.equal(await elo(`Abrir ${nome} em Claro tv+`).getAttribute("href"), `https://www.clarotvmais.com.br/filme/${id}`);

    await daBusca("Interestelar");
    await linha.getByText("Você assina · achando a página…").waitFor();
    // A procura nos outros lugares acaba antes, e o Claro continua sendo esperado.
    await pagina.waitForTimeout(700);
    assert.match(await linha.innerText(), /achando a página…/);
    chegar();
    await linha.getByText("Você assina", { exact: true }).waitFor();
    await naPagina("interestelar/3001", "Interestelar");
    await botao("Voltar").click();
    await daBusca("A Origem");
    await linha.getByText("Para alugar ou comprar", { exact: true }).waitFor();
    await naPagina("a-origem/3002", "A Origem");
    await pagina.getByText("Não dá para ver com o que você assina hoje.", { exact: true }).waitFor();
    assert.equal(await linha.locator("a.aceso").count(), 0, "só há a loja: nada acende");
    await botao("Voltar").click();
    // Este não está lá com o nome dele: o Abrir vai à busca, com o nome escrito e também copiado.
    await daBusca("Barbie");
    await linha.getByText("Você assina · abre na busca").waitFor();
    await pagina.getByText("O nome também vai copiado: se a busca do Claro tv+ abrir vazia, é só colar.").waitFor();
    assert.equal(await elo("Abrir Barbie em Claro tv+").getAttribute("href"), "https://www.clarotvmais.com.br/busca?q=Barbie");
    await c.fiscalizar("ficha que abre na busca do Claro");
    const [janela] = await Promise.all([contexto.waitForEvent("page"), elo("Abrir Barbie em Claro tv+").click()]);
    await janela.close();
    assert.equal(await pagina.evaluate(() => navigator.clipboard.readText()), "Barbie");
    await botao("Voltar").click();
    // O que já foi visto não é pedido de novo.
    await daBusca("Interestelar");
    await naPagina("interestelar/3001", "Interestelar");
    assert.deepEqual(pedidos(), ["movie/157336?nome=Interestelar&original=Interstellar&ano=2014", "movie/27205?nome=A+Origem&original=Inception&ano=2010", "movie/346698?nome=Barbie&original=Barbie&ano=2023"]);
    await botao("Quero ver", pagina.locator("#ficha")).first().click();
    await botao("Voltar").click();

    // Com o app aberto ou fechado, o servidor acha a página dos que estão na lista, e ela vem com eles.
    await porNaLista(c, "Robô Selvagem", "A Viagem de Chihiro");
    await tudoSalvo(pagina);
    for (let minuto = 0; minuto < 2; minuto++) await mundo.relogio(Date.now() + minuto * 60_000);
    await pagina.reload();
    for (const [nome, id] of [["Robô Selvagem", "robo-selvagem/3003"], ["A Viagem de Chihiro", "a-viagem-de-chihiro/3004"], ["Interestelar", "interestelar/3001"]]) {
      await elo(new RegExp(`^${nome},`), pagina.getByRole("list", { name: "Para ver" })).click();
      await linha.getByText("Você assina", { exact: true }).waitFor();
      await naPagina(id, nome);
      await botao("Voltar").click();
    }
    assert.equal(pedidos().length, 3);

    // No sorteio, a do que saiu e o servidor ainda não procurou vem na hora.
    await porNaLista(c, "Parasita");
    await elo("Sortear").click();
    await filtrarSorteio(c, { Gênero: "Comédia" });
    await pagina.getByText("1 título no sorteio", { exact: true }).waitFor();
    await botao("Sortear").click();
    await pagina.locator('a[href="https://www.clarotvmais.com.br/filme/parasita/3005"]').waitFor();
    assert.equal(await elo("Abrir Claro tv+").getAttribute("href"), "https://www.clarotvmais.com.br/filme/parasita/3005");
    assert.equal(pedidos().length, 4);
    await c.fechar();
  });

  /* Decisão do Rafael: README.md, 01/01/2027, a página do Claro sem o botão de assistir. */
  naCasa("no Claro tv+, o filme de um canal vendido à parte não conta como dela, e o que lá só se aluga vai com as lojas", async (casa, abrir) => {
    const { mundo } = casa;
    mundo.mudar = { 157336: { 8: [484], 9: [] }, 1184918: { 8: [1899, 484], 9: [] }, 129: { 8: [484], 9: [] }, 496243: { 8: [484], 9: [] }, 346698: { 8: [484], 9: [484] } };
    const HBO = { name: "HBO", hasLive: true };
    const doClaro = (id, title, ano, ...canais) => ({ id, title, type: "movie", ano, canais });
    mundo.claro = [
      doClaro(3001, "Interestelar", 2014, { name: "Claro Video", isFree: true }), doClaro(3002, "Robô Selvagem", 2024, HBO), doClaro(3003, "A Viagem de Chihiro", 2001),
      doClaro(3004, "Parasita", 2019, { name: "Looke" }), doClaro(3005, "Barbie", 2023, HBO),
    ];
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c, { assina: ["HBO Max", "Claro tv+"] });
    const naFicha = (nome) => pagina.locator("#ficha").getByRole("heading", { name: nome, exact: true }).waitFor();
    // Na tela, a ficha só sabe do canal depois que o servidor pergunta ao site.
    await pagina.getByRole("searchbox").fill("Barbie");
    await elo(/^Barbie/).first().click();
    await naFicha("Barbie");
    await conferirOnde(pagina, [["Claro tv+", "Com o canal HBO no plano, aluguel ou compra", false]]);
    await botao("Voltar").click();

    await porNaLista(c, "Interestelar", "Robô Selvagem", "A Viagem de Chihiro", "Parasita");
    await tudoSalvo(pagina);
    for (let minuto = 0; minuto < 4; minuto++) await mundo.relogio(Date.now() + minuto * 60_000);
    await pagina.reload();
    for (const [nome, esperadas] of [
      ["Interestelar", [["Claro tv+", "Você assina", true]]],
      ["Robô Selvagem", [["HBO Max", "Você assina · abre na tela inicial", false], ["Claro tv+", "Só com o canal HBO no plano", false]]],
      ["A Viagem de Chihiro", [["Claro tv+", "Para alugar ou comprar", false]]],
      ["Parasita", [["Claro tv+", "Só com o canal Looke no plano", false]]],
    ]) {
      await elo(new RegExp(`^${nome},`), pagina.getByRole("list", { name: "Para ver" })).click();
      await naFicha(nome);
      await conferirOnde(pagina, esperadas);
      if (nome === "Robô Selvagem") await c.fiscalizar("ficha com um canal do Claro vendido à parte");
      await botao("Voltar").click();
    }

    // O sorteio não conta com o que ela não pode ver lá.
    await elo("Sortear").click();
    await pagina.getByText("2 títulos no sorteio", { exact: true }).waitFor();
    await pagina.getByText("2 títulos ficam de fora: não estão nos seus streamings.", { exact: true }).waitFor();
    await c.fechar();
  });

  /* Decisão do Rafael: README.md, 01/01/2027, a página do Claro sem o botão de assistir. */
  naCasa("no sorteio dos streamings, o que só está no Claro tv+ é conferido antes de sair, e o que não dá para ver lá dá a vez a outro", async (casa, abrir) => {
    const { mundo } = casa;
    const [LOOKE, ABERTO] = [{ name: "Looke" }, { name: "Claro Video", isFree: true }];
    /** Os que, dos streamings dela, o TMDB só põe no Claro, na ordem em que este acaso os tira. Lá, Barbie só se aluga. */
    const [LA_LA_LAND, ROBO, HEREDITARIO, BARBIE, INTERESTELAR, CHIHIRO, PARASITA] = [313369, 1184918, 493922, 346698, 157336, 129, 496243];
    mundo.claro = [[LA_LA_LAND, "La La Land: Cantando Estações", 2016, LOOKE], [ROBO, "Robô Selvagem", 2024, LOOKE], [BARBIE, "Barbie", 2023], [INTERESTELAR, "Interestelar", 2014, LOOKE], [PARASITA, "Parasita", 2019, ABERTO]]
      .map(([id, title, ano, ...canais]) => ({ id, title, type: "movie", ano, canais }));
    // A busca de lá não acha Hereditário, A Viagem de Chihiro nem Fleabag.
    const [DARK, FLEABAG] = [70523, 67070];
    mundo.claro.push({ id: DARK, title: "Dark", type: "tvshow", ano: 2017, canais: [LOOKE] });
    mundo.mudar = Object.fromEntries([...mundo.claro.map(({ id }) => id), HEREDITARIO, CHIHIRO, FLEABAG].map((n) => [n, { 8: [484], 9: [] }]));
    mundo.mudar[BARBIE] = { 8: [484, 8], 9: [] };
    const perguntou = () => mundo.pedidos.filter((p) => p.startsWith("GET /api/claro/")).map((p) => Number(p.match(/(?:movie|tv)\/(\d+)/)[1]));
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c, { assina: ["Claro tv+", "HBO Max"] });
    await elo("Sortear").click();
    await botao("Dos streamings").click();
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    const placas = sorteio.getByRole("group", { name: "Streaming" });
    await botao("Claro tv+", placas).click();
    await pagina.evaluate(() => (Math.random = () => 0.999));
    const avisos = async () => (await sorteio.locator(".na-ordem:visible").allInnerTexts()).join(" | ");
    const oAbrir = () => sorteio.locator(".acoes-do-sorteio a", { hasText: "Abrir" }).evaluate((a) => `${a.innerText.trim()}, ${a.matches(".aceso") ? "aceso" : "apagado"}`);
    const escolher = async (tipo, quantos) => {
      await filtrarSorteio(c, { Tipo: tipo });
      await pagina.getByText(quantos).waitFor();
    };
    const doAno = async (ano, quantos) => {
      await filtrarSorteio(c, { "Ano de lançamento": ano });
      await pagina.getByText(quantos).waitFor();
    };
    const sortear = async () => {
      await botao(/^Sortear/).click();
      await botao("Sortear outro").and(pagina.locator(":enabled")).waitFor();
    };

    // Ela voltou à lista antes de o sorteio perguntar ao Claro: a resposta que chega não mexe mais no letreiro.
    await escolher("Filmes", /^7 títulos /);
    let soltar;
    await c.contexto.route(`**/api/tmdb/movie/${LA_LA_LAND}?*`, async (rota) => (await new Promise((pronto) => (soltar = pronto)), rota.continue()), { times: 1 });
    await botao("Sortear").click();
    while (!soltar) await pagina.waitForTimeout(20);
    await botao("Da minha lista").click();
    const daListaVazia = await c.letreiro();
    const respondeu = pagina.waitForResponse("**/api/claro/**");
    soltar();
    await respondeu;
    await pagina.waitForTimeout(200);
    assert.equal(await c.letreiro(), daListaVazia);
    await botao("Dos streamings").click();

    // O sorteio espera três respostas. O seguinte sai como o TMDB diz, e o porquê chega depois. E ninguém espera saber o que vem antes do
    // Robô Selvagem, que não dá para ver lá.
    await escolher("Filmes", /^7 títulos /);
    let soltarAOrdem;
    await c.contexto.route("**/api/tmdb/search/*?*query=The+Wild+Robot*", async (rota) => (await new Promise((pronto) => (soltarAOrdem = pronto)), rota.continue()), { times: 1 });
    await sortear();
    assert.ok(soltarAOrdem, "a ordem dele ainda não chegou");
    soltarAOrdem();
    assert.match(await c.letreiro(), /^Hoje tem INTERESTELAR 2014 /);
    await sorteio.getByText("No Claro tv+, só com o canal Looke no plano.", { exact: true }).waitFor();
    assert.equal(await oAbrir(), "Abrir Claro tv+, apagado");
    assert.deepEqual(perguntou(), [LA_LA_LAND, ROBO, HEREDITARIO, BARBIE, INTERESTELAR]);
    // O que a busca de lá não acha também dá a vez a outro.
    await sortear();
    assert.equal(await c.letreiro(), "Hoje tem PARASITA 2019 · Filme · 2h13 · Claro tv+");
    assert.deepEqual(perguntou().slice(5), [CHIHIRO, PARASITA]);
    assert.deepEqual([await avisos(), await oAbrir()], ["", "Abrir Claro tv+, aceso"]);

    // Sem um que dê para ver lá, sai o primeiro, com o porquê.
    await escolher("Séries", /^2 títulos /);
    await sortear();
    assert.match(await c.letreiro(), /^Hoje tem FLEABAG /);
    assert.match(await avisos(), /A busca do Claro tv\+ não achou este\. Ele pode ter saído de lá\./);
    assert.equal(await oAbrir(), "Abrir Claro tv+, apagado");
    await escolher("Filmes", /^7 títulos /);
    await doAno("2023", /^1 título /);
    await sortear();
    assert.match(await c.letreiro(), /^Hoje tem BARBIE .* Netflix$/);
    assert.deepEqual([await avisos(), await oAbrir()], ["No Claro tv+, só para alugar ou comprar.", "Abrir Netflix, apagado"]);
    // E com o que vem antes dele.
    const DUNA_2 = 693134;
    mundo.claro.push({ id: DUNA_2, title: "Duna: Parte Dois", type: "movie", ano: 2024, canais: [LOOKE] });
    Object.assign(mundo.mudar, { [DUNA_2]: { 8: [484], 9: [] }, [ROBO]: { 8: [8], 9: [] } });
    await doAno("2024", /^1 título /);
    await sortear();
    assert.match(await c.letreiro(), /^Hoje tem DUNA: PARTE DOIS 2024 /);
    assert.match(await avisos(), /Antes dele vem Duna, de 2021, que não está no Claro tv\+\./);

    // O que está também na HBO Max sai por ela, sem aviso, mesmo que o Claro só o alugue ou nem o ache, e também quando isso já se sabe.
    for (const n of [BARBIE, HEREDITARIO]) mundo.mudar[n] = { 8: [484, 1899], 9: [] };
    await pagina.evaluate(() => localStorage.removeItem("quero-ver:sorteio"));
    await pagina.reload();
    await botao("Dos streamings").click();
    await pagina.evaluate(() => (Math.random = () => 0));
    await escolher("Filmes", /^\d+ títulos nos seus streamings/);
    for (const [ano, quantos, numero, saiu] of [["2023", /^7 títulos /, BARBIE, /^Hoje tem BARBIE 2023 .* HBO Max$/], ["2018", /^1 título /, HEREDITARIO, /^Hoje tem HEREDITÁRIO 2018 .* HBO Max$/]]) {
      await doAno(ano, quantos);
      const respondeu = pagina.waitForResponse(`**/api/claro/movie/${numero}?*`);
      await sortear();
      await respondeu;
      assert.match(await c.letreiro(), saiu);
      assert.doesNotMatch(await avisos(), /Claro/);
    }
    await sortear();
    assert.match(await c.letreiro(), /^Hoje tem HEREDITÁRIO 2018 .* HBO Max$/);
    // Quem sorteia de um streaming que não assina quer ver nele: o Abrir acende.
    await botao("Netflix", placas).click();
    await doAno("Qualquer ano", /^\d+ títulos na Netflix/);
    await sortear();
    assert.match(await c.letreiro(), / Netflix$/);
    assert.equal(await oAbrir(), "Abrir Netflix, aceso");

    // O catálogo do Claro avisa que boa parte dele é assim; o dos outros, não.
    await elo("Catálogos").click();
    await botao("Claro tv+", pagina.locator("[aria-label=Catálogos]").getByRole("group", { name: "Streaming" })).click();
    const doClaro = pagina.locator("[aria-label=Catálogos]").getByText(/^Boa parte daqui é de canais que a Claro vende à parte/);
    await doClaro.waitFor();
    await c.fiscalizar("o catálogo do Claro com o aviso");
    await pagina.locator("#busca-catalogos").fill("du");
    await doClaro.waitFor({ state: "hidden" });
    await botao("Limpar a busca", pagina.locator("[aria-label=Catálogos]")).click();
    await doClaro.waitFor();
    await botao("Netflix", pagina.locator("[aria-label=Catálogos]").getByRole("group", { name: "Streaming" })).click();
    await doClaro.waitFor({ state: "hidden" });
    await c.fechar();
  });

  naCasa("com a chave dos links diretos, o Abrir cai na página do que já estava na lista e do que sai no sorteio", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, contexto, botao, elo } = c;
    const paginaDoFarol = "https://play.hbomax.com/movie/88888888-2222-3333-4444-555555555555";
    const perguntas = () => casa.mundo.pedidos.filter((p) => /\/links\/shows\/(?!top)/.test(p)).map((p) => decodeURIComponent(p.match(/shows\/([^?]+)/)[1]));
    await primeiraVez(c, { assina: ["HBO Max"] });
    await porNaLista(c, "O Farol Sumido");
    await elo(/^O Farol Sumido,/).click();
    await pagina.getByText("Você assina · abre na tela inicial").waitFor();
    await botao("Voltar").click();
    assert.deepEqual(perguntas(), [], "sem a chave, ninguém pergunta");

    await elo("Ajustes").click();
    const links = pagina.locator(".ajustes > section", { has: pagina.getByRole("heading", { name: "Links diretos" }) });
    await links.getByLabel("API Key").fill("uma-chave-que-ninguem-conhece");
    await botao("Conferir e guardar", links).click();
    await links.getByText("O Movie of the Night não reconheceu essa chave").waitFor();
    await c.fiscalizar("links diretos sem a chave");
    // A API de fora respondeu algo que ninguém esperava: o recado leva o número, e a chave não é guardada.
    await contexto.route("**/api/links/chave", (rota) => rota.fulfill({ status: 502, json: { erro: "fora", veio: 503 } }));
    await botao("Conferir e guardar", links).click();
    await links.getByText("O Movie of the Night não respondeu como devia (erro 503). A chave não foi guardada").waitFor();
    await contexto.unroute("**/api/links/chave");
    await links.getByLabel("API Key").fill(CHAVE_DOS_LINKS);
    await botao("Conferir e guardar", links).click();
    await links.getByText("Ligados: o Abrir vai direto à página do título, e a ficha mostra também onde ele está de graça.").waitFor();
    assert.equal(await links.getByLabel("API Key").isHidden(), true);
    await c.fiscalizar("links diretos ligados");
    await botao("Voltar").click();
    await elo(/^O Farol Sumido,/).click();
    await pagina.locator(`.onde a[href="${paginaDoFarol}"]`).waitFor();
    assert.match(await pagina.locator(".onde li").innerText(), /Você assina\s+Abrir/);
    await botao("Voltar").click();
    await elo("Sortear").click();
    await botao("Sortear").click();
    await elo("Abrir HBO Max").waitFor();
    assert.equal(await elo("Abrir HBO Max").getAttribute("href"), paginaDoFarol);
    await tudoSalvo(pagina);
    assert.deepEqual(perguntas().slice(-1), ["movie/900002"]);

    // Outro celular já chega com os links ligados, e o que foi perguntado uma vez não gasta outra pergunta.
    const quantas = perguntas().length;
    const outro = await abrir({ tela: [360, 640] });
    await outro.pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
    await outro.botao("Entrar").click();
    await outro.elo(/^O Farol Sumido,/).click();
    await outro.pagina.locator(`.onde a[href="${paginaDoFarol}"]`).waitFor();
    assert.equal(perguntas().length, quantas);
    await outro.fechar();

    // As consultas do mês acabaram: os ajustes explicam.
    await contexto.route("**/api/estado", async (rota) => {
      const resposta = await rota.fetch();
      const dados = await resposta.json();
      await rota.fulfill({ response: resposta, json: { ...dados, links: { ...dados.links, parados: "cota" } } });
    });
    await pagina.goto(casa.endereco);
    await elo("Ajustes").click();
    await links.getByText("As mil consultas grátis do mês acabaram.").waitFor();
    await botao("Trocar a chave", links).click();
    await c.fiscalizar("links diretos parados");
    await c.fechar();
  });

  /* Decisão do Rafael: README.md, os lugares que o TMDB não conhece. */
  naCasa("de graça ou na assinatura, num lugar que o TMDB não conhece: a ficha e a lista mostram, e o Abrir vai à página de lá", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c, { assina: ["Pluto TV"] });
    await porNaLista(c, "La La Land: Cantando Estações", "Cidade de Deus", "Estreia de Outro País", "O Farol Vizinho");
    for (const nome of [/^La La Land/, /^Estreia de Outro País/]) {
      await elo(nome).click();
      await pagina.getByText("Não está em nenhum streaming do Brasil agora.").waitFor();
      await botao("Voltar").click();
    }
    await tudoSalvo(pagina);

    await pagina.evaluate((chave) => fetch("/api/links/chave", { method: "PUT", body: JSON.stringify({ chave }) }), CHAVE_DOS_LINKS);
    const naEstreia = new Set();
    pagina.on("request", (pedido) => {
      const { pathname, searchParams } = new URL(pedido.url());
      if (searchParams.has("estreia")) naEstreia.add(pathname);
    });
    await pagina.reload();
    const caixinha = (nome) => pagina.locator(".prateleira .cartao", { hasText: nome }).first().locator(".rodape");
    await caixinha("La La Land").getByText("Mercado Play").waitFor();
    // A Pluto TV está acesa nos streamings dela: vem antes da Netflix e do Globoplay.
    await caixinha("Cidade de Deus").getByText("Pluto TV").waitFor();
    await elo(/^La La Land/).click();
    const linha = pagina.locator(".onde li");
    await linha.locator('a[href="https://play.mercadolivre.com.br/assistir/la-la-land/0123456789abcdef0123456789abcdef"]').waitFor();
    assert.match(await linha.innerText(), /Mercado Play\s+De graça\s+Abrir/);
    await pagina.getByText(/^Conferido hoje, às? .+, com dados do JustWatch e do Movie of the Night\.$/).waitFor();
    await c.fiscalizar("ficha com um lugar grátis");
    await botao("Voltar").click();
    await caixinha("Estreia de Outro País").getByText("Disney+").waitFor();
    assert.deepEqual([...naEstreia], ["/api/links/tv/900004"], "o servidor sabe qual delas acabou de estrear");
    await elo(/^Estreia de Outro País/).click();
    await linha.locator('a[href="https://www.disneyplus.com/pt-br/browse/entity-99999999-2222-3333-4444-555555555555"]').waitFor();
    assert.match(await linha.innerText(), /Disney\+\s+Por assinatura\s+Abrir/);
    await pagina.getByText(/^Conferido hoje, às? .+, com dados do JustWatch e do Movie of the Night\.$/).waitFor();
    await botao("Voltar").click();
    // Este o TMDB acha na HBO Max, e a página dele só vem de outros países: o código é o mesmo. Na Netflix, só está lá fora.
    await elo(/^O Farol Vizinho/).click();
    await linha.locator('a[href="https://play.hbomax.com/movie/10101010-2222-3333-4444-555555555555"]').waitFor();
    assert.match(await linha.innerText(), /HBO Max\s+Por assinatura\s+Abrir/);
    assert.equal(await linha.locator("a.aceso").count(), 0, "fora da assinatura dela, nenhum Abrir acende");
    await botao("Voltar").click();
    casa.mundo.mudar = { 313369: { 8: [8] } };
    await pagina.reload();
    await elo(/^La La Land/).click();
    await linha.nth(1).waitFor();
    assert.deepEqual(await linha.locator("strong").allInnerTexts(), ["Mercado Play", "Netflix"], "o de graça vem antes da assinatura que ela não tem");
    await botao("Voltar").click();
    await elo(/^Cidade de Deus/).click();
    await linha.nth(2).waitFor();
    assert.deepEqual(await linha.locator("strong").allInnerTexts(), ["Pluto TV", "Globoplay", "Netflix"]);
    assert.deepEqual([await elo("Abrir Cidade de Deus em Globoplay").getAttribute("href"), await linha.filter({ has: pagina.locator("a.aceso") }).locator("strong").allInnerTexts()], ["https://globoplay.globo.com/cidade-de-deus/t/0MENTIRA00/", ["Pluto TV"]]);
    assert.match(await linha.first().innerText(), /Pluto TV\s+De graça\s+Abrir/, "acesa nos streamings dela, continua de graça");
    assert.equal(await linha.first().getByRole("link").getAttribute("href"), "https://pluto.tv/br/movies/0123456789abcdef01234567/");
    // Lá o filme de 129 minutos tem intervalos, e a pergunta espera por eles.
    await irAoStreaming(c);
    const [{ de, ate }] = await pagina.evaluate(() => JSON.parse(localStorage.getItem("quero-ver:vendo")).partes);
    assert.equal(Math.round((ate - de) / 60_000), 148);
    await c.fechar();
  });

  naCasa("a sinopse que só existe em inglês: a ficha procura uma em português e a mostra, com o crédito dela, e nada em inglês enquanto isso", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const ficha = pagina.locator("#ficha");
    const pedidas = () => casa.mundo.pedidos.filter((p) => p.includes("/api/sinopses/"));
    await primeiraVez(c);
    // A IA só responde quando o teste deixa.
    let responder;
    const trechos = [];
    casa.mundo.ia = (trecho) => (trechos.push(trecho), new Promise((pronto) => (responder = pronto)));
    await pagina.getByRole("searchbox").fill("Fleabag");
    await elo(/^Fleabag/).click();
    await ficha.getByText("Procurando a sinopse em português…").waitFor();
    while (!responder) await pagina.waitForTimeout(20);
    assert.doesNotMatch(await ficha.innerText(), /important family|inglês/);
    await c.fiscalizar("ficha procurando a sinopse");
    responder(DA_IA);
    await ficha.getByText(DA_IA).waitFor();
    assert.equal(trechos.length, 1);
    assert.match(trechos[0], /^Fleabag is a television series.+\n\nA woman runs a small café.+family\.$/s);
    assert.match(await ficha.innerText(), /Resumo de IA, a partir da Wikipédia, CC BY-SA\./);
    assert.deepEqual([await elo("Wikipédia", ficha).getAttribute("href"), await ficha.locator(".sinopse").getAttribute("lang")], ["https://en.wikipedia.org/wiki/Fleabag", null]);
    await c.fiscalizar("ficha com a sinopse da Wikipédia");

    // Vai junto para a lista, e nem ela nem o servidor pedem de novo.
    await botao("Quero ver", ficha).click();
    await tudoSalvo(pagina);
    await pagina.reload();
    await ficha.getByText(DA_IA).waitFor();
    assert.deepEqual(pedidas(), ["GET /api/sinopses/tv/67070", "POST /api/sinopses/tv/67070"]);
    await botao("Voltar").click();
    await ficha.waitFor({ state: "hidden" });

    // Quem já tem a do TMDB nunca diz que procura, nem enquanto a ficha não chega.
    await pagina.getByRole("searchbox").fill("Barbie");
    let soltar;
    await c.contexto.route("**/api/tmdb/movie/346698?*language=pt-BR**", async (rota) => (await new Promise((pronto) => (soltar = pronto)), rota.continue()));
    await elo(/^Barbie/).click();
    await ficha.locator(".sinopse").waitFor();
    assert.equal(await ficha.getByText("Procurando a sinopse").count(), 0);
    while (!soltar) await pagina.waitForTimeout(20);
    soltar();
    await ficha.locator(".creditos").waitFor();
    assert.equal(await ficha.getByText(/em português/).count(), 0);
    await botao("Voltar").click();
    await botao("Limpar a busca").click();

    // Quando a do TMDB chega, é ela que vale.
    casa.mundo.mudar[67070] = { sinopse: "A sinopse que o TMDB traduziu." };
    await voltarDepoisDe(pagina, 45);
    await elo(/^Fleabag/).first().click();
    await ficha.getByText("A sinopse que o TMDB traduziu.").waitFor();
    assert.equal(await ficha.getByText("Wikipédia").count(), 0);
    await c.fechar();
  });

  naCasa("o que o TMDB só tem em inglês aparece em português: na busca, na ficha e na lista que já estava guardada; lá fora, vale o nome original", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const ficha = pagina.locator("#ficha");
    await primeiraVez(c);
    await pagina.getByRole("searchbox").fill("doctor who colisão no tempo");
    await elo(/^Doctor Who: Colisão no Tempo/).click();
    await ficha.getByText(/^A TARDIS do Décimo Doutor bate em outra TARDIS/).waitFor();
    await ficha.locator(".parecidos").waitFor();
    assert.match(await ficha.innerText(), /Colisão no Tempo\s+Doctor Who: Time Crash/, "o nome original fica embaixo do daqui");
    assert.equal(await ficha.getByText(/em português|em inglês|important family/).count(), 0);
    assert.match(await botao("Abrir", ficha).or(elo(/^Abrir/, ficha)).first().getAttribute("href"), /netflix\.com\/search\?q=Doctor%20Who%3A%20Time%20Crash$/);
    await c.fiscalizar("ficha com o nome e a sinopse escritos para o app");
    await botao("Quero ver", ficha).click();
    await tudoSalvo(pagina);
    assert.deepEqual(casa.mundo.pedidos.filter((p) => p.includes("/api/sinopses/")), []);

    // Quem o pôs na lista antes disso não espera a ficha nova.
    await botao("Voltar").click();
    await c.contexto.route("**/api/**", (rota) => rota.abort());
    await pagina.evaluate(() => {
      const itens = JSON.parse(localStorage.getItem("quero-ver:itens"));
      Object.assign(itens["titulos/filme-419786"].dados, { titulo: "Doctor Who: Time Crash", sinopse: "An important family.", sinopseEmIngles: true });
      localStorage.setItem("quero-ver:itens", JSON.stringify(itens));
    });
    await pagina.reload();
    await elo(/^Doctor Who: Colisão no Tempo/).first().click();
    await ficha.getByText(/^A TARDIS do Décimo Doutor bate em outra TARDIS/).waitFor();
    await c.fechar();
  });

  naCasa("na lista, a sinopse em português é procurada antes de abrir a ficha; sem ela, a ficha diz o que se sabe do título, e a que falhou é procurada de novo", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const ficha = pagina.locator("#ficha");
    casa.mundo.mudar[346698] = { sinopse: "" };
    casa.mundo.ia = () => { throw new Error("a cota do dia acabou"); };
    const pedidas = () => casa.mundo.pedidos.filter((p) => p.includes("/api/sinopses/"));
    await primeiraVez(c);
    await porNaLista(c, "Barbie", "Fleabag");
    for (let i = 0; i < 100 && pedidas().length < 3; i++) await pagina.waitForTimeout(50);
    assert.deepEqual(pedidas().sort(), ["GET /api/sinopses/movie/346698", "GET /api/sinopses/tv/67070", "POST /api/sinopses/tv/67070"], "o que não tem artigo não vai à IA");

    await elo(/^Barbie/).click();
    await ficha.getByText("Ainda não achei a história em português.").waitFor();
    assert.match(await ficha.locator(".sinopse").innerText(), /^Filme de comédia de 2023, dirigido por .+, com .+ e .+\.$/);
    assert.equal(await ficha.getByRole("heading", { name: "Sobre", exact: true }).count(), 1);
    assert.doesNotMatch(await ficha.innerText(), /important family|inglês/);
    await c.fiscalizar("ficha sem sinopse em português");
    await botao("Voltar").click();
    assert.equal(pedidas().length, 3, "ninguém pergunta de novo da que não existe");

    casa.mundo.ia = () => DA_IA;
    await elo(/^Fleabag/).click();
    await ficha.getByText(DA_IA).waitFor();
    // Fica na lista: da outra vez que o app abre, ela já vem.
    await tudoSalvo(pagina);
    await pagina.reload();
    await ficha.getByText(DA_IA).waitFor();
    await ficha.locator(".parecidos").waitFor();
    assert.equal(pedidas().length, 5);
    await c.fechar();
  });

  naCasa("o DVD que só junta episódios de uma série diz isso na ficha, em português e sem esperar por nada", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, elo } = c;
    const ficha = pagina.locator("#ficha");
    casa.mundo.mudar[346698] = { sinopse: "", 2: "Fleabag Vol. 2: The Café", 3: "Fleabag Vol. 2: The Café" };
    await primeiraVez(c);
    await porNaLista(c, "Fleabag", "Barbie");
    await elo(/^Fleabag Vol/).click();
    await ficha.getByText("Volume 2 de uma coletânea de episódios de “Fleabag”.").waitFor();
    assert.doesNotMatch(await ficha.innerText(), /important family|em português|inglês/);
    await c.fiscalizar("ficha de uma coletânea");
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
    assert.match(await c.elo(/^Duna,/).locator(".selo").innerText(), /^chegou$/i);
    assert.equal(await pagina.locator(".rodape").innerText(), "Netflix");
    await c.fechar();
  });

  naCasa("a estreia: a série já aparece no streaming da emissora, o filme, no anunciado, e quem ainda não chegou é conferido todo dia", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const ficha = pagina.locator("#ficha");
    const doJustWatch = ficha.getByText(/^Conferido hoje, (às|à) \d+h\d*, com dados do JustWatch\.$/);
    await primeiraVez(c, { assina: ["HBO Max"] });
    await porNaLista(c, "Estreia da Semana", "Estreia do Mês que Vem", "Filme de Hoje");
    await elo(/^Filme de Hoje,.* em Netflix/).click();
    await ficha.getByText("O JustWatch ainda não diz em que streaming do Brasil ele está. Este é o anunciado no lançamento.").waitFor();
    assert.match(await ficha.locator(".onde").innerText(), /Netflix/);
    await c.fiscalizar("o filme que saiu hoje no streaming");
    await botao("Voltar").click();
    await elo(/^Estreia da Semana,.* em HBO Max/).click();
    await ficha.getByText("Estreou há pouco, e o JustWatch ainda não diz onde ela está no Brasil. Este é o streaming da emissora.").waitFor();
    assert.match(await ficha.locator(".onde").innerText(), /HBO Max\s+Você assina/);
    assert.equal(await doJustWatch.count(), 0);
    await botao("Vi este").click();
    await daVez(pagina, "T1 E2");
    await botao("Vi este").click();
    await daVez(pagina, `Você viu os 2 episódios O próximo sai em ${diaEMes(-5)}.`);
    await c.fiscalizar("a série que acabou de estrear");
    await botao("Voltar").click();
    await elo(/^Estreia do Mês que Vem,/).click();
    await ficha.getByText(`Ainda não estreou: sai em ${diaEMes(-30)}.`).waitFor();
    await botao("Voltar").click();
    await tudoSalvo(pagina);

    // No dia seguinte o TMDB já sabe dos dois.
    casa.mundo.mudar[900003] = { 8: [1899] };
    casa.mundo.mudar[900005] = { 4: haDias(1), 8: [1899] };
    await pagina.evaluate((passou) => {
      const itens = JSON.parse(localStorage.getItem("quero-ver:itens"));
      for (const id of ["serie-900003", "filme-900005"]) itens[`titulos/${id}`].dados.ondeEm -= passou;
      localStorage.setItem("quero-ver:itens", JSON.stringify(itens));
    }, UM_DIA);
    await pagina.reload();
    await pagina.getByText("Chegou no que você assina: Estreia do Mês que Vem (HBO Max)").waitFor();
    await elo(/^Estreia do Mês que Vem,/).click();
    await ficha.getByText(/^Chegou na HBO Max em \d\d\/\d\d\.$/).waitFor();
    await botao("Voltar").click();
    await elo(/^Estreia da Semana,/).click();
    await doJustWatch.waitFor();
    assert.equal(await ficha.getByText("Estreou há pouco").count(), 0);
    await c.fechar();
  });

  naCasa("de volta ao app, ele confere o que estreia e o que o servidor deixou passar, sem desfazer o que mudou em outro aparelho", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    await primeiraVez(c, { assina: ["HBO Max"] });
    await porNaLista(c, "Estreia do Mês que Vem", "Estreia da Semana", "Duna", "Dark");
    await elo(/^Estreia da Semana,/).click();
    await botao("Já vi tudo").click();
    await botao("Voltar").click();
    assert.deepEqual(await c.cartazes("Esperando episódio novo"), ["Estreia da Semana"]);
    await elo(/^Dark,.* em Netflix/).waitFor();
    await tudoSalvo(pagina);

    // Enquanto o app está fora da tela, o outro celular marca a Duna, a estreia chega à HBO Max, a série que a pessoa já tinha
    // visto ganha o terceiro episódio e a internet fica lenta.
    const outro = await abrir({ tela: [360, 640] });
    await outro.pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
    await outro.botao("Entrar").click();
    await outro.elo(/^Duna,/).click();
    await outro.botao("Já vi").click();
    await tudoSalvo(outro.pagina);
    await outro.fechar();
    casa.mundo.mudar[900005] = { 4: haDias(0), 8: [1899] };
    casa.mundo.mudar[900003] = { noAr: { porTemporada: [8], ultimo: [1, 3], proximo: haDias(-12) } };
    await pagina.route("**/api/trocar", async (rota) => (await new Promise((pronto) => setTimeout(pronto, 400)), rota.continue()));

    const jaPedidos = casa.mundo.pedidos.length;
    await voltarDepoisDe(pagina, 24 * 60);
    await elo(/^Estreia do Mês que Vem,.* em HBO Max/).waitFor();
    await pagina.getByText("Continuar T1 E3").waitFor();
    assert.deepEqual(await c.cartazes("Assistindo"), ["Estreia da Semana"]);
    assert.deepEqual((await c.cartazes("Para ver")).sort(), ["Dark", "Estreia da Semana", "Estreia do Mês que Vem"]);
    assert.deepEqual(await c.cartazes("Já vi"), ["Duna"]);
    assert.equal(await pagina.getByRole("heading", { name: /^Esperando/ }).isHidden(), true);
    await c.fiscalizar("a série que esperava, com episódio novo");
    await tudoSalvo(pagina);
    const conferidos = () => casa.mundo.pedidos.slice(jaPedidos).filter((p) => /^GET \/tmdb\/(movie|tv)\/\d+\?.*language=pt-BR/.test(p)).map((p) => p.match(/\/(\d+)\?/)[1]).sort();
    assert.deepEqual(conferidos(), ["900003", "900005"], "a lista inteira, todo dia, é com o servidor");
    await voltarDepoisDe(pagina, 13 * 60);
    const deHaPouco = (ids) => ids.every((id) => Date.now() - JSON.parse(localStorage.getItem("quero-ver:itens"))[`titulos/${id}`].dados.ondeEm < 60_000);
    await pagina.waitForFunction(deHaPouco, ["filme-438631", "serie-70523"]);
    await tudoSalvo(pagina);
    const osDaVolta = ["438631", "70523", "900003", "900003", "900005"];
    assert.deepEqual(conferidos(), osDaVolta, "um dia e meio sem ele, o app confere o resto, e de novo a que só se supõe onde está");
    await voltarDepoisDe(pagina, 10);
    await pagina.waitForTimeout(1200);
    assert.deepEqual(conferidos(), osDaVolta, "logo depois, ninguém é conferido de novo");

    const depois = await abrir();
    await depois.pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
    await depois.botao("Entrar").click();
    await depois.elo(/^Dark,/).waitFor();
    assert.deepEqual((await depois.cartazes("Para ver")).sort(), ["Dark", "Estreia da Semana", "Estreia do Mês que Vem"], "a Duna segue em Já vi");
    await depois.fechar();
    await c.fechar();
  });

  naCasa("o dia da estreia: com o TMDB atrasado, os episódios de hoje já aparecem, contados pela data de cada um", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const ficha = pagina.locator("#ficha");
    await primeiraVez(c, { assina: ["HBO Max"] });
    await porNaLista(c, "Estreia de Hoje");
    await elo(/^Estreia de Hoje,.* em HBO Max/).click();
    await daVez(pagina, "Comece pelo T1 E1 Piloto 52 min · estreia hoje · 2 episódios");
    await botao("Ver os episódios").click();
    await ficha.locator(".por-sair").first().waitFor();
    assert.deepEqual(await ficha.locator(".episodio .apoio").allTextContents(), ["52 min · estreia hoje", "52 min · estreia hoje"]);
    assert.deepEqual(await ficha.locator(".por-sair .apoio").allTextContents(), [`Sai em ${diaEMes(-9)}`, "Ainda sem data", "Ainda sem data"]);
    await c.fiscalizar("a série no dia da estreia");
    await botao("Vi todos").click();
    await daVez(pagina, `Você viu os 2 episódios O próximo sai em ${diaEMes(-9)}.`);
    await c.fechar();
  });

  naCasa("no dia do episódio da semana, o da HBO só sai à noite: a capa e a ficha dizem isso, e às dez ele entra", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const sao = (hora, dia = 0) => pagina.clock.setSystemTime(new Date(`${haDias(dia)}T${hora}:00-03:00`));
    await sao("22:00", 1);
    await primeiraVez(c, { assina: ["HBO Max"] });
    casa.mundo.mudar[900003] = { noAr: { porTemporada: [8], ultimo: [1, 2], proximo: haDias(0) } };
    await porNaLista(c, "Estreia da Semana");
    await elo(/^Estreia da Semana,/).click();
    await botao("Já vi tudo").click();
    await daVez(pagina, `O próximo sai em ${diaEMes(0)}.`);
    await botao("Voltar").click();
    await tudoSalvo(pagina);

    // De manhã, antes de conferir, o app só sabe que é hoje.
    casa.mundo.fora = true;
    await sao("09:00");
    await voltarDepoisDe(pagina, 0);
    await elo(/^Estreia da Semana,/).click();
    await daVez(pagina, "O próximo sai hoje. Quando ele sair");
    await botao("Voltar").click();
    await elo(/^Estreia da Semana, .*, sai hoje$/).waitFor();
    casa.mundo.fora = false;
    await voltarDepoisDe(pagina, 0);
    await elo(/^Estreia da Semana, .*, hoje à noite$/).click();
    await daVez(pagina, "O próximo sai hoje à noite. Quando ele sair");
    await botao("Ver os episódios").click();
    assert.equal(await pagina.locator("#ficha .por-sair .apoio").first().textContent(), "Sai hoje à noite");
    await botao("Já vi tudo").click();
    await pagina.getByText("Estreia da Semana: episódios desmarcados.").waitFor();
    await botao("Já vi tudo").click();
    await pagina.getByText("Estreia da Semana fica na lista. O próximo episódio sai hoje à noite.").waitFor();
    await c.fiscalizar("a série no dia do episódio da noite");
    await botao("Voltar").click();
    assert.deepEqual(await c.cartazes("Esperando episódio novo"), ["Estreia da Semana"]);
    await c.fiscalizar("a lista no dia do episódio da noite");

    await sao("22:00");
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText("Continuar T1 E3").waitFor();
    assert.deepEqual(await c.cartazes("Assistindo"), ["Estreia da Semana"]);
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

  naCasa("a lupa dos catálogos: o streaming escolhido vem primeiro, e tocar em outro só muda os grupos", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const nomes = (grupo) => pagina.getByRole("list", { name: grupo, exact: true }).locator(".linha strong").allInnerTexts();
    const titulo = (grupo) => pagina.getByRole("heading", { name: grupo, exact: true }).waitFor();
    const catalogo = pagina.getByRole("list", { name: "Títulos do catálogo" });
    await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
    await elo("Catálogos").click();
    await catalogo.getByRole("link").first().waitFor();
    await pagina.evaluate(() => scrollTo(0, 420));
    await pagina.getByRole("searchbox", { name: "Buscar nos seus streamings" }).fill("duna");
    await titulo("Nos seus streamings");
    assert.deepEqual([await nomes("Nos seus streamings"), await catalogo.count(), await pagina.evaluate(() => scrollY)], [["Duna", "Duna: Parte Dois"], 0, 0]);
    await botao("Limpar a busca").click();
    await catalogo.waitFor();
    assert.equal(await pagina.evaluate(() => scrollY), 420, "fechar a lupa volta ao ponto do catálogo");

    await pagina.getByRole("searchbox").fill("duna");
    await titulo("Nos seus streamings");
    const pedidos = () => casa.mundo.pedidos.filter((p) => /search|watch\/providers/.test(p)).length;
    const antes = pedidos();
    await botao("Netflix").click();
    await titulo("Em outros streamings");
    assert.deepEqual([await nomes("Na Netflix"), await nomes("Em outros streamings")], [["Duna: Parte Dois"], ["Duna"]]);
    assert.equal(await pagina.getByRole("searchbox", { name: "Buscar na Netflix" }).inputValue(), "duna");
    await botao("Disney+").click();
    await pagina.getByText("Nada com esse nome no Disney+.").waitFor();
    assert.equal(await botao("Conferir com o Claude").count(), 0);
    assert.equal(pedidos(), antes, "o que veio serve para qualquer streaming");
    await c.fiscalizar("a lupa do catálogo");
    await botao("Pôr Duna na lista").click();
    await botao("Tirar Duna da lista").waitFor();
    await botao("Limpar a busca").click();
    await elo(/^O Urso,/, catalogo).first().waitFor();
    assert.ok((await c.cartazes("Títulos do catálogo")).every((n) => n.startsWith("O Urso")), "o catálogo que abre é o do streaming escolhido na lupa");

    await pagina.getByRole("searchbox").fill("hered");
    await titulo("Fora dos streamings");
    await pagina.getByText("Só para alugar ou comprar").waitFor();
    await pagina.getByRole("searchbox").fill("zzzz");
    await pagina.getByText('Nada com o nome "zzzz".').waitFor();
    await botao("Cadastrar à mão").click();
    assert.equal(await pagina.getByLabel("Onde está").inputValue(), "disney", "o cadastro já vem com o streaming da tela");
    await c.fechar();
  });

  naCasa("a lupa da tela inicial: a lista da pessoa na frente, o onde de cada um e o resto dos resultados", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao, elo } = c;
    const linhas = (grupo) => pagina.getByRole("list", { name: grupo, exact: true }).locator(".linha");
    await primeiraVez(c, { assina: ["Netflix"] });
    await porNaLista(c, "Matrix Resurrections");
    const campo = pagina.getByRole("searchbox", { name: "Buscar em todos os streamings" });
    await campo.fill("matrix");
    await pagina.getByText("Em nenhum streaming agora").or(pagina.getByText("Só para alugar ou comprar")).first().waitFor();
    assert.match((await linhas("Na sua lista").allInnerTexts()).join(), /^Matrix Resurrections\s+2021 · Filme.*\s+Netflix$/);
    assert.deepEqual(await linhas("Para adicionar").locator("strong").allInnerTexts(), ["Matrix", "Matrix Reloaded", "Matrix Revolutions"]);
    // Tirado da lista, continua no lugar, para o Desfazer estar à mão.
    await botao("Tirar Matrix Resurrections da lista").click();
    await botao("Pôr Matrix Resurrections na lista", linhas("Na sua lista")).waitFor();
    await c.fiscalizar("a lupa da tela inicial");

    await campo.fill("the");
    await botao("Mais resultados").click();
    await pagina.waitForFunction(() => document.querySelectorAll('[aria-label="Para adicionar"] .linha').length === 7);
    await botao("Mais resultados").waitFor({ state: "hidden" });
    assert.ok(await pagina.evaluate(async () => {
      const { vendoOnde } = await import("/js/nucleo.js");
      const { conhecidos } = await import("/js/pecas.js");
      const acabou = () => conhecidos.size > 7 && ![...conhecidos.values()].some(vendoOnde);
      for (let i = 0; i < 40 && !acabou(); i++) await new Promise((pronto) => setTimeout(pronto, 50));
      return acabou();
    }), "a lupa avisa que acabou de ver o onde também no Mais resultados");
    casa.mundo.fora = true;
    await campo.fill("the b");
    await pagina.getByText("Sem internet agora.").waitFor();
    assert.deepEqual(await linhas("Para adicionar").locator("strong").allInnerTexts(), ["O Urso"], "o que já tinha vindo continua na tela");
    casa.mundo.fora = false;
    await botao("Tentar de novo").click();
    await pagina.getByText("Sem internet agora.").waitFor({ state: "hidden" });
    await c.fechar();
  });

  /* Decisão do Rafael: README.md, 02/01/2027, a lupa que entende "anos 90". */
  /** A prateleira do Top 10: as placas, os números com os nomes e a frase de onde a lista veio. */
const doTop10 = (pagina) => pagina.locator(".top-10").evaluate((el) => ({
  placas: [...el.querySelectorAll(".servicos > *")].map((p) => p.textContent.replace("\u00a0", " ")),
  acesas: [...el.querySelectorAll("[aria-pressed=true]:not(.por)")].map((b) => b.textContent),
  titulos: [...el.querySelectorAll(".cartao")].map((a) => `${a.querySelector(".no-top").textContent} ${a.getAttribute("aria-label").split(",")[0]}`),
  frase: [...el.querySelectorAll(".pe-da-prateleira p")].map((linha) => linha.textContent).join(" "),
}));

/** O app com a chave dos links guardada antes de a prateleira do Top 10 aparecer: até ali, a janela é baixa, e ela fica longe. */
async function antesDoTop10(c, { assina }) {
  const { pagina } = c;
  await pagina.setViewportSize({ width: 375, height: 160 });
  await primeiraVez(c, { assina });
  await pagina.evaluate((chave) => fetch("/api/links/chave", { method: "PUT", body: JSON.stringify({ chave }) }), CHAVE_DOS_LINKS);
  const faixa = pagina.getByRole("region", { name: "Top 10" });
  await faixa.waitFor();
  return { faixa, async verAFaixa() {
    await pagina.setViewportSize({ width: 375, height: 740 });
    await faixa.scrollIntoViewIfNeeded();
  } };
}

naCasa("o Top 10 de cada streaming: a lista oficial só é pedida quando a prateleira aparece, e uma vez para os filmes e as séries", async (casa, abrir) => {
  const c = await abrir();
  const { pagina, elo } = c;
  const pedidas = () => casa.mundo.pedidos.filter((p) => p.includes("/links/shows/top")).map((p) => p.match(/service=(\w+)/)[1]);
  const perguntas = [];
  pagina.on("request", (pedido) => pedido.url().includes("/api/top10/") && perguntas.push(pedido.url().split("/").at(-1)));
  const { faixa, verAFaixa } = await antesDoTop10(c, { assina: ["Claro tv+", "HBO Max"] });
  await tudoSalvo(pagina);
  await pagina.waitForTimeout(300);
  assert.deepEqual(pedidas(), []);

  await verAFaixa();
  await faixa.getByText("Top 10 oficial da HBO Max, conferido hoje.").waitFor();
  await faixa.getByRole("button", { name: "Claro tv+" }).waitFor();
  const filmes = await doTop10(pagina);
  assert.deepEqual(filmes.placas, ["HBO Max", "Claro tv+", "Você não assina", "Netflix", "Prime Video", "Disney+", "Apple TV", "Paramount+", "Globoplay", "Crunchyroll"]);
  assert.deepEqual(filmes.acesas, ["HBO Max", "Filmes"]);
  assert.deepEqual([filmes.titulos.length, filmes.titulos[0], filmes.titulos[9]], [10, "1 Duna: Parte Dois 3", "10 Duna"], "na ordem que o streaming publica, e não na do catálogo");
  assert.match(await faixa.getByRole("link", { name: /^Duna, 2021/ }).getAttribute("aria-label"), /10º lugar$/);
  await c.fiscalizar();

  await faixa.getByRole("button", { name: "Séries", exact: true }).click();
  await faixa.getByRole("link", { name: /^Succession, / }).waitFor();
  const series = await doTop10(pagina);
  assert.deepEqual([series.titulos.length, series.titulos[9], series.frase], [10, "10 Succession", "Top 10 oficial da HBO Max, conferido hoje."]);
  assert.deepEqual([pedidas(), perguntas], [["hbo"], ["hbomax"]], "as duas listas vêm na mesma pergunta");

  // A que publica um só com séries, sete delas, e a que a fonte não conhece: os outros vêm do catálogo, e a prateleira diz.
  await faixa.getByRole("button", { name: "Crunchyroll" }).click();
  await faixa.getByText("Top 10 oficial da Crunchyroll, conferido hoje. Vieram 7 dos 10.").waitFor();
  await faixa.getByRole("button", { name: "Filmes", exact: true }).click();
  await faixa.getByText("Não achei filmes na Crunchyroll.").waitFor();
  casa.mundo.mudar[157336] = { 8: [484, 531] };
  await faixa.getByRole("button", { name: "Claro tv+" }).click();
  await faixa.getByText("Não achei um Top 10 oficial do Claro tv+. Estes são os filmes mais em alta lá.").waitFor();
  const doClaro = await doTop10(pagina);
  assert.deepEqual(doClaro.titulos, ["1 Interestelar"]);
  assert.match(doClaro.frase, /canais que a Claro vende à parte/);
  await faixa.getByRole("button", { name: "Netflix" }).click();
  await faixa.getByText("Top 10 oficial da Netflix, conferido hoje.").waitFor();
  assert.deepEqual([(await doTop10(pagina)).acesas, pedidas()], [["Netflix", "Filmes"], ["hbo", "crunchyroll", "netflix"]]);

  // A caixinha é a dos catálogos: põe na lista dali mesmo, e o toque abre a ficha.
  const primeiro = faixa.locator("li").first();
  const [nome] = (await primeiro.locator("a").getAttribute("aria-label")).split(",");
  await primeiro.getByRole("button").click();
  await pagina.getByText(`${nome} entrou na lista.`).waitFor();
  await primeiro.getByText("Na lista").waitFor();
  assert.deepEqual([(await doTop10(pagina)).acesas, pedidas().length], [["Netflix", "Filmes"], 3], "continua onde estava");
  await primeiro.locator("a").click();
  await pagina.locator("#ficha").getByRole("heading", { name: nome }).waitFor();
  await elo("Minha lista").waitFor({ state: "attached" });
});

naCasa("o Top 10 que não veio dá lugar aos mais em alta, e é pedido de novo; sem internet, a prateleira diz e tenta outra vez", async (casa, abrir) => {
  const c = await abrir();
  const { pagina, elo } = c;
  await c.contexto.route("**/api/top10/*", (rota) => rota.fulfill({ status: 502, json: { erro: "fora" } }));
  casa.mundo.mudar[129] = { 8: [283] };
  const { faixa, verAFaixa } = await antesDoTop10(c, { assina: ["Netflix"] });
  await verAFaixa();
  await faixa.getByText("O Top 10 da Netflix não veio agora. Estes são os filmes mais em alta lá.").waitFor();
  const emAlta = (await doTop10(pagina)).titulos;
  assert.deepEqual([emAlta.length, emAlta[0]], [10, "1 Duna: Parte Dois"]);

  await c.contexto.unroute("**/api/top10/*");
  await elo("Catálogos").click();
  await pagina.getByRole("region", { name: "Catálogos" }).waitFor();
  await elo("Minha lista").click();
  await faixa.scrollIntoViewIfNeeded();
  await faixa.getByText("Top 10 oficial da Netflix, conferido hoje.").waitFor();

  await faixa.getByRole("button", { name: "Crunchyroll" }).click();
  await faixa.getByText("O Top 10 da Crunchyroll não traz filmes agora. Estes são os filmes mais em alta lá.").waitFor();
  assert.deepEqual((await doTop10(pagina)).titulos, ["1 A Viagem de Chihiro"]);

  casa.mundo.fora = true;
  await faixa.getByRole("button", { name: "HBO Max" }).click();
  await faixa.getByRole("button", { name: "Tentar de novo" }).waitFor();
  assert.deepEqual((await doTop10(pagina)).titulos, []);
  casa.mundo.fora = false;
  await faixa.getByRole("button", { name: "Tentar de novo" }).click();
  await faixa.getByText("Top 10 oficial da HBO Max, conferido hoje.").waitFor();
  assert.equal((await doTop10(pagina)).titulos.length, 10);

  // Quem sai da tela sem tocar nele encontra a lista na volta.
  casa.mundo.fora = true;
  await faixa.getByRole("button", { name: "Globoplay" }).click();
  await faixa.getByRole("button", { name: "Tentar de novo" }).waitFor();
  casa.mundo.fora = false;
  await elo("Catálogos").click();
  await pagina.getByRole("region", { name: "Catálogos" }).waitFor();
  await elo("Minha lista").click();
  await faixa.getByRole("button", { name: "Tentar de novo" }).waitFor({ state: "hidden" });
});

naCasa("a lista do Top 10 que envelheceu é pedida de novo sem sumir da tela, e a que demorou não entra no lugar da que a pessoa foi ver", async (casa, abrir) => {
  const c = await abrir();
  const { pagina, contexto } = c;
  /** Segura as respostas de um Top 10 até alguém soltar. Devolve o que as solta, que espera o app receber a primeira. */
  const segurar = async (servico, mexer = (listas) => listas) => {
    let soltar;
    const preso = new Promise((ok) => (soltar = ok));
    await contexto.route(`**/api/top10/${servico}`, async (rota) => {
      await preso;
      const resposta = await rota.fetch();
      await rota.fulfill({ json: mexer(await resposta.json()) });
    });
    return async () => {
      const chegou = pagina.waitForResponse(`**/api/top10/${servico}`);
      soltar();
      await (await chegou).finished();
      await pagina.evaluate(() => new Promise((ok) => setTimeout(ok, 50)));
    };
  };
  // O YouTube, de que o TMDB não tem o catálogo, não ganha placa.
  const { faixa, verAFaixa } = await antesDoTop10(c, { assina: ["YouTube", "HBO Max", "Crunchyroll"] });
  await verAFaixa();
  await faixa.getByText("Top 10 oficial da HBO Max, conferido hoje.").waitFor();
  assert.deepEqual((await doTop10(pagina)).placas.slice(0, 3), ["HBO Max", "Crunchyroll", "Você não assina"]);
  // As séries, que a Crunchyroll também publica.
  await faixa.getByRole("button", { name: "Séries", exact: true }).click();
  await faixa.getByRole("link", { name: /^Succession, / }).waitFor();
  const daHbo = await doTop10(pagina);

  const soltarADaCrunchyroll = await segurar("crunchyroll");
  await faixa.getByRole("button", { name: "Crunchyroll" }).click();
  await faixa.locator(".vagas").waitFor();
  await faixa.getByRole("button", { name: "HBO Max" }).click();
  await faixa.getByText("Top 10 oficial da HBO Max, conferido hoje.").waitFor();
  await soltarADaCrunchyroll();
  assert.deepEqual(await doTop10(pagina), daHbo);

  // Uma hora depois, com outra ordem: os de antes ficam à vista até ela chegar, e os números mudam junto.
  const aoContrario = (titulos) => titulos.toReversed().map((t, i) => ({ ...t, lugar: i + 1 }));
  const soltarADaHbo = await segurar("hbomax", ({ series, ...resto }) => ({ ...resto, series: aoContrario(series) }));
  const pedida = pagina.waitForRequest("**/api/top10/hbomax");
  await voltarDepoisDe(pagina, 61);
  await pedida;
  assert.deepEqual((await doTop10(pagina)).titulos, daHbo.titulos);
  await soltarADaHbo();
  const nomes = daHbo.titulos.map((titulo) => titulo.replace(/^\d+ /, ""));
  assert.deepEqual((await doTop10(pagina)).titulos, nomes.toReversed().map((nome, i) => `${i + 1} ${nome}`));
});

naCasa("a lupa entende uma época: os da lista, os de cada lugar, e as séries num toque", async (casa, abrir) => {
    casa.mundo.mudar[157336] = { 8: [484, 531] };
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao } = c;
    const linhas = (grupo) => pagina.getByRole("list", { name: grupo, exact: true }).locator(".linha strong").allInnerTexts();
    const titulo = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
    const copias = (nome, de = 2) => Array.from({ length: 8 - de }, (_, i) => `${nome} ${i + de}`);
    await primeiraVez(c, { assina: ["Netflix", "HBO Max", "Claro tv+"] });
    await porNaLista(c, "A Origem");
    const campo = pagina.getByRole("searchbox", { name: "Buscar em todos os streamings" });
    await campo.fill("anos 2010");
    await titulo("Filmes dos anos 2010");
    await titulo("Nos seus streamings 7");
    assert.deepEqual([await linhas("Na sua lista"), await linhas("Nos seus streamings")], [["A Origem"], copias("A Origem")], "o que já está na lista aparece só no grupo dela");
    assert.deepEqual(await linhas("Só no Claro tv+"), ["Interestelar"]);
    await pagina.getByLabel("Minha lista", { exact: true }).getByText("Boa parte daqui é de canais que a Claro vende à parte").waitFor();
    assert.equal((await linhas("Em outros streamings")).length, 10);
    await pagina.locator(".linha", { hasText: "Parasita" }).first().getByText("Prime Video").waitFor();
    await c.fiscalizar("a lupa com uma época");
    await botao("Mais em outros streamings").click();
    await pagina.waitForFunction(() => document.querySelectorAll('[aria-label="Em outros streamings"] .linha').length === 13);
    assert.deepEqual([(await linhas("Em outros streamings")).sort(), await botao("Mais em outros streamings").count()], [["Parasita", ...copias("Parasita"), ...copias("Interestelar")].sort(), 0]);
    await botao("Pôr A Origem 2 na lista").click();
    await botao("Tirar A Origem 2 da lista").waitFor();
    assert.deepEqual(await linhas("Nos seus streamings"), copias("A Origem"), "posto na lista, continua no lugar");

    await botao("Séries").click();
    await titulo("Séries dos anos 2010");
    await titulo("Nos seus streamings 14");
    assert.ok((await linhas("Nos seus streamings")).every((nome) => /^(Succession|Dark)/.test(nome)));
    assert.equal(await pagina.getByRole("heading", { name: /^Na sua lista/ }).count(), 0, "a lista não tem série dessa época");
    await botao("Com esse nome").click();
    await pagina.getByText('Nada com o nome "anos 2010".').waitFor();
    assert.equal(await pagina.getByRole("heading", { name: "Séries dos anos 2010" }).count(), 0);
    await campo.fill("anos 2000");
    await titulo("Séries dos anos 2000");
    await campo.pressSequentially(" zz");
    await pagina.getByText('Nada com o nome "anos 2000 zz".').waitFor();
    assert.equal(await botao("Com esse nome").count(), 0, "o que virou um nome não tem mais o que escolher");
    await botao("Limpar a busca").click();

    // Com a lista cheia deles: os que faltam ver na frente, uns poucos à vista, e nada repetido nos streamings.
    await pagina.evaluate(async () => {
      const nucleo = await import("/js/nucleo.js");
      const { itens } = await nucleo.estado.fonte.catalogo({ tipo: "filme", ids: ["hbomax"], anos: "2010-2019" });
      for (const t of itens) if (!nucleo.naLista(t)) nucleo.adicionar(t);
      nucleo.marcarVisto(nucleo.lista().find((t) => t.titulo === "A Origem"));
    });
    await campo.fill("anos 2010");
    await titulo("Filmes dos anos 2010");
    await titulo("Na sua lista 7");
    assert.equal((await linhas("Na sua lista")).length, 6);
    await pagina.getByText("Todos os que há aqui já estão na sua lista.").waitFor();
    await botao("Mais 1 da sua lista").click();
    assert.equal((await linhas("Na sua lista")).at(-1), "A Origem", "o que já foi visto fica no fim");
    await campo.fill("melhores filmes");
    await titulo("Os melhores filmes");
    await titulo("Na sua lista 7");
    assert.equal((await linhas("Na sua lista")).length, 6, "outra busca começa com a lista recolhida");
    await c.fechar();
  });

  naCasa("quem muda o texto antes da resposta vê só os do último, e nenhum erro", async (casa, abrir) => {
    const c = await abrir();
    const { pagina } = c;
    await primeiraVez(c, { assina: ["HBO Max"] });
    let segurados = 0;
    await pagina.route(/discover\/movie.*gte=2010/, async (rota) => {
      segurados++;
      await new Promise((pronto) => setTimeout(pronto, 1500));
      await rota.continue().catch(() => {});
    });
    const campo = pagina.getByRole("searchbox", { name: "Buscar em todos os streamings" });
    const naHbo = pagina.getByRole("list", { name: "Na HBO Max", exact: true }).locator(".linha strong");
    await campo.fill("anos 2010");
    await pagina.getByText("Procurando…").waitFor();
    await pagina.waitForFunction(() => document.querySelector(".busca.procurando"));
    await campo.fill("anos 2020");
    await pagina.waitForTimeout(150);
    assert.equal(await pagina.getByRole("button", { name: "Tentar de novo" }).count(), 0, "a busca largada não é uma falha");
    await naHbo.first().waitFor();
    await pagina.waitForTimeout(1600);
    assert.ok(segurados > 0);
    assert.ok((await naHbo.allInnerTexts()).every((nome) => /^(Duna|Barbie)/.test(nome)));
    assert.equal(await pagina.getByRole("button", { name: "Tentar de novo" }).count(), 0);
    await c.fechar();
  });

  naCasa("a lupa com um ano ou gênero que também dá nome a filme, com um streaming no texto e sem internet", async (casa, abrir) => {
    const c = await abrir();
    const { pagina, botao } = c;
    const linhas = (grupo) => pagina.getByRole("list", { name: grupo, exact: true }).locator(".linha strong").allInnerTexts();
    const titulo = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
    await primeiraVez(c, { assina: ["Netflix"] });
    await porNaLista(c, "Dark");
    const campo = pagina.getByRole("searchbox", { name: "Buscar em todos os streamings" });
    await campo.fill("1917");
    await titulo("Com esse nome");
    await titulo("Filmes de 1917");
    assert.deepEqual(await linhas("Com esse nome"), ["1917"]);
    await pagina.getByText("Não achei filmes de 1917.").waitFor();
    await campo.fill("guerra");
    await pagina.getByText("Não achei filmes de guerra.").first().waitFor();
    assert.equal(await pagina.getByRole("heading", { name: "Com esse nome" }).count(), 0, "o filme de mesmo nome que quase ninguém viu não passa na frente");
    await campo.fill("séries de crime na hbo");
    await pagina.getByText("Não achei séries de crime na HBO Max.").waitFor();
    await campo.fill("séries de drama na netflix");
    await titulo("Na Netflix 14");
    assert.deepEqual(await linhas("Na sua lista"), ["Dark"]);
    assert.equal(await pagina.getByRole("heading", { name: "Em outros streamings" }).count(), 0, "o texto já disse onde");

    casa.mundo.fora = true;
    await campo.fill("séries de drama");
    await pagina.getByText("Sem internet agora.").waitFor();
    assert.deepEqual(await linhas("Na sua lista"), ["Dark"], "a lista está no celular");
    casa.mundo.fora = false;
    await botao("Tentar de novo").click();
    await pagina.getByRole("heading", { name: /^Na Netflix \d+$/ }).waitFor();
    await pagina.getByText("Sem internet agora.").waitFor({ state: "hidden" });
    await c.fechar();
  });

  naCasa("a lupa dos catálogos com uma época: o streaming escolhido, e tocar em outro procura nele", async (casa, abrir) => {
    const c = await abrir({ tela: [360, 640] });
    const { pagina, botao, elo } = c;
    const linhas = (grupo) => pagina.getByRole("list", { name: grupo, exact: true }).locator(".linha strong").allInnerTexts();
    const titulo = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
    casa.mundo.mudar[157336] = { 8: [484, 531] };
    await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
    await porNaLista(c, "A Origem");
    await elo("Catálogos").click();
    await pagina.getByRole("searchbox", { name: "Buscar nos seus streamings" }).fill("anos 2010");
    await titulo("Nos seus streamings 7");
    assert.equal((await linhas("Nos seus streamings"))[0], "A Origem", "aqui o que já está na lista vem junto, com a marca dele");
    await botao("Tirar A Origem da lista").waitFor();
    await botao("Netflix").click();
    await titulo("Em outros streamings 21");
    assert.deepEqual([await linhas("Na Netflix"), await pagina.getByText("Não achei filmes dos anos 2010.").count()], [[], 1]);
    await botao("Claro tv+").click();
    await titulo("No Claro tv+ 1");
    await pagina.getByText("Boa parte daqui é de canais que a Claro vende à parte").locator("visible=true").waitFor();
    await botao("HBO Max").click();
    await titulo("Na HBO Max 7");
    await c.fiscalizar("a lupa do catálogo com uma época");
    await c.fechar();
  });

/* Decisão do Rafael: README.md, 02/01/2027, a lupa que entende quem faz os filmes. */

/** O que a lupa mostra de alguém: a frase do alto, e cada grupo com os títulos dele. */
const daPessoa = (pagina) => pagina.evaluate(() => {
  const naTela = [...document.querySelectorAll(".achados")].find((el) => el.checkVisibility());
  return [naTela.querySelector(".entendido")?.textContent || "", Object.fromEntries([...naTela.querySelectorAll(".grupo")].filter((g) => g.checkVisibility())
    .map((g) => [g.querySelector("h2").textContent, [...g.querySelectorAll(".linha strong")].map((nome) => nome.textContent)]))];
});

naCasa("a lupa com o nome de um ator ou de quem dirige traz os trabalhos dele, primeiro os dos streamings dela", async (casa, abrir) => {
  const c = await abrir({ tela: [360, 640] });
  const { pagina, botao } = c;
  const titulo = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
  await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
  await porNaLista(c, "Duna: Parte Dois");
  const campo = pagina.getByRole("searchbox", { name: "Buscar em todos os streamings" });
  const doChalamet = ["Filmes com Timothée Chalamet", { "Na sua lista 1": ["Duna: Parte Dois"], "Nos seus streamings": ["Duna"], "Em outros streamings": ["Interestelar"] }];
  await campo.fill("timothee chalamet");
  await titulo("Nos seus streamings");
  assert.deepEqual(await daPessoa(pagina), doChalamet);
  assert.equal(await pagina.locator(".entendido img").getAttribute("src"), "https://image.tmdb.org/t/p/w185/rosto101.jpg");
  assert.equal(await botao("Séries").count(), 0, "foi só uma visita a uma série");
  await c.fiscalizar("os trabalhos de alguém");
  await botao("Pôr Duna na lista").click();
  await botao("Tirar Duna da lista").waitFor();
  assert.deepEqual(await daPessoa(pagina), doChalamet, "posto na lista, continua no lugar");

  await botao("Com esse nome").click();
  await pagina.getByText('Nada com o nome "timothee chalamet".').waitFor();
  await botao("Filmes").click();
  await titulo("Filmes com Timothée Chalamet");

  await Promise.all([pagina.waitForResponse(/search\/person/), campo.fill("timotee chalamet")]);
  await titulo("Nos seus streamings");
  assert.equal((await daPessoa(pagina))[0], "Filmes com Timothée Chalamet", "com uma letra errada");
  await campo.fill("filmes do villeneuve");
  await titulo("Filmes de Denis Villeneuve");
  await titulo("Na sua lista 2");

  // O Filmes em que ela tocou vale para o nome seguinte; o que ela escreve vale mais.
  await campo.fill("Barbie Nogueira");
  await titulo("Filmes com Barbie Nogueira");
  await pagina.getByRole("link", { name: /^Barbie/ }).waitFor();
  await campo.fill("séries com Barbie Nogueira");
  await titulo("Séries com Barbie Nogueira");
  await titulo("Em outros streamings");
  assert.deepEqual((await daPessoa(pagina))[1], { "Nos seus streamings": [], "Em outros streamings": ["O Urso"] });
  await pagina.getByText("Não achei séries com Barbie Nogueira.").waitFor();
  await campo.fill("filmes da Barbie Nogueira");
  await titulo("Filmes com Barbie Nogueira");
  await botao("Limpar a busca").click();
  await pagina.getByRole("heading", { name: "Filmes com Barbie Nogueira" }).waitFor({ state: "hidden" });
});

naCasa("o nome que também é de um título traz os títulos, com as pessoas num toque, e a que não veio fica para tentar de novo", async (casa, abrir) => {
  const c = await abrir({ tela: [360, 640] });
  const { pagina, botao, contexto } = c;
  const campo = pagina.getByRole("searchbox", { name: "Buscar em todos os streamings" });
  const pessoas = pagina.getByRole("group", { name: "Pessoas" }).locator("visible=true").getByRole("button");
  await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
  await campo.fill("Barbie");
  await pessoas.first().waitFor();
  assert.deepEqual([await pessoas.allInnerTexts(), await daPessoa(pagina)], [["Barbie Nogueira\nElenco"], ["", { "Para adicionar": ["Barbie"] }]]);
  await c.fiscalizar("as pessoas que a lupa oferece");

  await contexto.route("**/api/tmdb/person/*", (rota) => rota.fulfill({ status: 502, json: { erro: "fora" } }));
  await pessoas.click();
  await pagina.getByText('Nada com o nome "Barbie Nogueira".').waitFor();
  assert.deepEqual([await campo.inputValue(), await pessoas.allInnerTexts()], ["Barbie Nogueira", ["Barbie Nogueira\nElenco"]]);
  await contexto.unroute("**/api/tmdb/person/*");
  await pessoas.click();
  await pagina.getByRole("heading", { name: "Séries com Barbie Nogueira" }).waitFor();
  assert.equal(await pessoas.count(), 0);
  await botao("Com esse nome").click();
  await pagina.getByText('Nada com o nome "Barbie Nogueira".').waitFor();
  assert.equal(await pessoas.count(), 0, "ela acabou de dizer que quer os títulos");

  // O nome que vem de outro aplicativo é o de um título.
  await pagina.goto(`${casa.endereco}/?texto=${encodeURIComponent("Denis Villeneuve")}`);
  await pagina.getByText('Nada com o nome "Denis Villeneuve".').waitFor();
  assert.deepEqual(await pessoas.allInnerTexts(), ["Denis Villeneuve\nDireção"]);
});

naCasa("de quem fez muita coisa, a lupa pergunta aos poucos onde cada trabalho está, e diz os que não estão em streaming nenhum", async (casa, abrir) => {
  const c = await abrir();
  const { pagina, botao, contexto } = c;
  const titulo = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
  const perguntas = () => casa.mundo.pedidos.filter((p) => /^GET \/api\/tmdb\/movie\/\d+\?append/.test(p)).length;
  // Um filme de cada, sem as cópias dele: um em streaming nenhum, e outro de que não se sabe.
  casa.mundo.mudar[157336] = { 8: [], 9: [] };
  await contexto.route("**/api/tmdb/movie/598?*", (rota) => rota.fulfill({ status: 502, json: { erro: "fora" } }));
  await primeiraVez(c, { assina: ["Apple TV"] });
  const campo = pagina.getByRole("searchbox", { name: "Buscar em todos os streamings" });
  const antes = perguntas();
  await campo.fill("Zelda Incansável");
  await titulo("Filmes com Zelda Incansável");
  await titulo("Em outros streamings");
  assert.equal(perguntas() - antes, 83, "como nenhum está na Apple TV, perguntou de todos, menos do que a rede recusou");
  const [, grupos] = await daPessoa(pagina);
  assert.deepEqual(Object.entries(grupos).map(([nome, titulos]) => [nome, titulos.length]), [["Na Apple TV", 0], ["Em outros streamings", 10], ["Fora dos streamings", 7], ["Falta ver onde estão", 1]]);
  assert.ok(grupos["Fora dos streamings"].includes("Interestelar") && grupos["Falta ver onde estão"].includes("Cidade de Deus"));
});

naCasa("a lupa dos catálogos com o nome de um ator: o streaming escolhido primeiro, e os outros embaixo", async (casa, abrir) => {
  const c = await abrir();
  const { pagina, botao, elo } = c;
  const titulo = (nome) => pagina.getByRole("heading", { name: nome, exact: true }).waitFor();
  await primeiraVez(c, { assina: ["Netflix", "HBO Max"] });
  await elo("Catálogos").click();
  await pagina.getByRole("searchbox", { name: "Buscar nos seus streamings" }).fill("Zelda Incansável");
  await titulo("Nos seus streamings");
  await botao("Mais nos seus streamings").click();
  await pagina.waitForFunction(() => document.querySelectorAll('[aria-label="Nos seus streamings"] .linha').length === 20);
  await botao("Netflix").click();
  await titulo("Na Netflix");
  const nomes = (await daPessoa(pagina))[1]["Na Netflix"];
  assert.ok(nomes.length === 10 && nomes.every((nome) => /^(Duna: Parte Dois|Cidade de Deus|A Viagem de Chihiro|Robô Selvagem)/.test(nome)), nomes.join());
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
    await pagina.getByText("Os títulos dele você acha pelo nome, na lupa.").waitFor();
    await pagina.getByRole("searchbox", { name: "Buscar no Mercado Play" }).waitFor();
    await c.fechar();
  });
});
