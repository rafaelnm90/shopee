/** O ajudante que olha a TV, pelo lado do app: ligar, o Vou ver na TV que o chama e o que a pessoa vê enquanto ele conta. */

import assert from "node:assert/strict";
import { after, before, describe, test } from "node:test";
import { abrirCasa } from "./casa.mjs";
import { SENHA, abrirCelular, chromium, daVez, porNaLista, primeiraVez, tudoSalvo, voltarDepoisDe } from "./celular.mjs";

const UM_MINUTO = 60_000;
const NO_INICIO = { ligada: true, app: "com.google.android.apps.tv.launcherx" };
const NA_HBO = { ligada: true, app: "com.wbd.stream" };
const NA_NETFLIX = { ligada: true, app: "com.netflix.ninja" };
const DESLIGADA = { ligada: false };
/** A TV que diz o nome e o ponto do que passa na HBO Max, um atrás do outro, cada um com `duracao` minutos. */
const passando = (titulo, duracao, desde = 0) => (m) => ({ ...NA_HBO, tocando: true, titulo, posicao: (desde + (m % duracao) + 1) * UM_MINUTO, duracao: duracao * UM_MINUTO });

/** Roda dentro da página: guarda os toques que abririam o aplicativo do ajudante, que aqui não existe. */
function anotarChamadas() {
  window.chamadas = [];
  document.addEventListener("click", (evento) => {
    const elo = evento.target.closest?.('a[href^="intent:"]');
    if (!elo) return;
    evento.preventDefault();
    window.chamadas.push(elo.getAttribute("href"));
  }, { capture: true });
}

describe("com o ajudante", { concurrency: 3 }, () => {
  let navegador;
  before(async () => (navegador = await chromium.launch()));
  after(() => navegador.close());

  /** Um celular com o app na casa que tem o ajudante para baixar. `opcoes` são as do abrirCelular. */
  async function noCelular(funcao, { versao = 1, ...opcoes } = {}) {
    const casa = await abrirCasa({ aplicativo: versao && { corpo: Buffer.from("o aplicativo"), versao } });
    try {
      const c = await abrirCelular(navegador, casa, { android: true, ...opcoes });
      await c.contexto.addInitScript(anotarChamadas);
      await c.pagina.reload();
      const { pagina } = c;
      /** O endereço que o último toque pediu ao celular para abrir: {onde, dados, semEle}. */
      c.chamada = async () => {
        await pagina.waitForFunction(() => window.chamadas.length);
        const [, onde, dados, resto] = (await pagina.evaluate(() => window.chamadas.splice(0).at(-1))).match(/^intent:\/\/(\w+)\?([^#]*)#Intent;scheme=quero-ver-ajudante;package=quero\.ver\.ajudante;(.*)end$/);
        return { onde, dados: Object.fromEntries(new URLSearchParams(dados)), semEle: decodeURIComponent(resto.match(/S\.browser_fallback_url=([^;]+);/)[1]) };
      };
      /** Espera a ficha dizer `frase` no lugar do botão. */
      c.contando = (frase) => pagina.locator("#ficha .contando").getByText(frase, { exact: true }).waitFor();
      /** Espera restarem no servidor só estas perguntas: os títulos do que passou e os streamings em que a TV ficou. */
      c.restam = async (...quais) => {
        let agora;
        for (let vez = 0; vez < 40; vez++) {
          const { passou, ficou } = await pagina.evaluate(async () => (await fetch("/api/ajudante")).json());
          agora = [...passou.map((p) => p.t.titulo), ...ficou.map((f) => f.s)];
          if (agora.join() === quais.join()) return;
          await pagina.waitForTimeout(100);
        }
        assert.deepEqual(agora, quais);
      };
      await primeiraVez(c);
      await funcao(c, casa);
      await c.fechar();
    } finally {
      await casa.fechar();
    }
  }

  /** O aplicativo do ajudante, que conta o que a TV mostra: liga-se com o convite e olha nas horas dadas. */
  async function ajudanteDeMentira(casa, convite, nome = "Xiaomi 14T") {
    let passe = "";
    const pedir = async (oQue, corpo) => {
      const resposta = await fetch(`${casa.endereco}/api/ajudante/${oQue}`, { method: "POST", headers: { "content-type": "application/json", authorization: `Bearer ${passe}` }, body: JSON.stringify(corpo) });
      return resposta.ok ? resposta.json() : resposta.status;
    };
    ({ passe } = await pedir("ligar", { convite, nome }));
    /** O toque num botão do aviso que ele mostrou. */
    const tocar = (acao) => pedir("tocou", { acao });
    /** Olha a TV de minuto em minuto, do minuto `de` ao `ate` depois da hora `desde`, e conta tudo de uma vez. */
    const olhar = (desde, de, ate, tv, sessao = desde) =>
      pedir("olhou", { versao: 1, sessao, tv: "da sala", tipo: "google", olhadas: Array.from({ length: ate - de + 1 }, (_, i) => ({ em: desde + (de + i) * UM_MINUTO, ...(typeof tv === "function" ? tv(de + i) : tv) })) });
    /** O que passou na TV por `minutos`, desde a hora `desde`, contado aos poucos, como o ajudante de verdade; depois, ela foi desligada. */
    const passou = async (desde, minutos, tv, passo = 5) => {
      for (let m = 0; m <= minutos; m += passo) await olhar(desde, m, m, tv, null);
      for (const m of [1, 3]) await olhar(desde + minutos * UM_MINUTO, m, m, DESLIGADA, null);
    };
    return { olhar, tocar, passou };
  }

  /** Liga o ajudante pelos ajustes, como a pessoa faz, e volta à lista. */
  async function ligar(c, casa) {
    const { pagina, botao, elo } = c;
    await elo("Ajustes").click();
    await botao("Ligar o ajudante").click();
    const { dados } = await c.chamada();
    const ajudante = await ajudanteDeMentira(casa, dados.convite);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText("Xiaomi 14T (este celular)").waitFor();
    await botao("Voltar").click();
    return ajudante;
  }

  test("nos ajustes: baixar, ligar, ver como está e desligar", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await elo("Ajustes").click();
    const [baixado] = await Promise.all([pagina.waitForEvent("download"), elo("Baixar o ajudante").click()]);
    assert.equal(baixado.suggestedFilename(), "ajudante-do-quero-ver.apk");
    await c.fiscalizar("como pôr o ajudante");
    await botao("Ligar o ajudante").click();
    const { onde, dados, semEle } = await c.chamada();
    assert.deepEqual([onde, dados.casa, semEle], ["ligar", casa.endereco, `${casa.endereco}/?ajudante=faltou#ajustes`]);
    const ajudante = await ajudanteDeMentira(casa, dados.convite);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText("Ainda não achou a TV.").waitFor();
    assert.equal(await elo("Baixar o ajudante").count(), 0);
    await pagina.getByText("Ele não acha a sua TV? A versão de agora pode conhecer mais marcas.").waitFor();
    await elo("Atualizar o ajudante").waitFor();
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText(/^TV: da sala\. Última olhada: \d\d\/\d\d, às? \d+h/).waitFor();
    assert.equal(await elo("Atualizar o ajudante").count(), 0, "a versão dele é a de agora");
    await c.fiscalizar("o ajudante ligado");
    await botao("Abrir o ajudante").click();
    assert.deepEqual((await c.chamada()).dados, {});

    // Quem o tirou do celular volta aos ajustes no toque que o chamaria.
    await pagina.goto(`${casa.endereco}/?ajudante=faltou#ajustes`);
    await pagina.getByText("Não achei o ajudante neste celular.").waitFor();
    await pagina.getByText("Para pôr o ajudante também neste celular:").waitFor();
    await elo("Baixar o ajudante").waitFor();
    assert.equal(new URL(pagina.url()).search, "");
    await botao("Desligar", pagina.locator(".ajudante")).click();
    await pagina.getByText("Xiaomi 14T").waitFor({ state: "hidden" });
    assert.equal(await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null), 401);
  }, { tela: [360, 640] }));

  test("a versão nova do ajudante é oferecida a quem tem a de antes", () => noCelular(async (c, casa) => {
    const { pagina, elo } = c;
    const ajudante = await ligar(c, casa);
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    await elo("Ajustes").click();
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText("Saiu uma versão nova do ajudante. É só instalar por cima.").waitFor();
    await elo("Atualizar o ajudante").waitFor();
    await c.fiscalizar("a versão nova do ajudante");
  }, { versao: 2 }));

  test("o Vou ver na TV chama o ajudante, a ficha diz como vai e o filme marcado chega sozinho", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Duna");
    const ajudante = await ligar(c, casa);
    assert.equal(await botao("Ligar os avisos").isHidden(), true, "com o ajudante, os avisos são os dele");
    await elo(/^Duna,/).click();
    await pagina.getByText("Toque na hora de começar, e o ajudante marca sozinho quando acabar.").waitFor();
    await botao("Vou ver na TV").click();
    const { onde, dados } = await c.chamada();
    const em = Number(dados.em);
    assert.equal(onde, "acompanhar");
    await c.contando("Chamando o ajudante. Se ele estiver em outro celular, leva até 15 minutos.");
    await c.fiscalizar("chamando o ajudante");

    assert.equal((await ajudante.olhar(em, 0, 0, NO_INICIO)).fixo.titulo, "Duna na TV");
    await voltarDepoisDe(pagina, 0);
    await c.contando("Esperando a TV entrar na HBO Max.");
    await ajudante.olhar(em, 1, 41, NA_HBO);
    // Com a ficha aberta, a frase muda sozinha, e o resto dela fica como estava.
    await pagina.evaluate(() => (document.querySelector("#ficha h1").marcado = true));
    await voltarDepoisDe(pagina, 1);
    await c.contando("40 min de 2h35. Marco sozinho quando acabar.");
    assert.equal(await pagina.evaluate(() => document.querySelector("#ficha h1").marcado), true);
    await botao("Voltar").click();
    await pagina.getByText("Na TV: Duna. 40 min de 2h35. Marco sozinho quando acabar.").waitFor();
    await c.fiscalizar("a tela inicial com o que está na TV");

    // Passou a hora do fim, mas ela ficou um tempo parada: quem sabe é o ajudante, e o app não pergunta nada.
    await voltarDepoisDe(pagina, 200);
    await pagina.waitForTimeout(300);
    assert.equal(await pagina.locator("#pergunta").isHidden(), true);
    const { avisos } = await ajudante.olhar(em, 42, 156, NA_HBO);
    assert.deepEqual(avisos.map((a) => a.titulo), ["Duna foi para Já vi"]);
    await voltarDepoisDe(pagina, 1);
    assert.deepEqual(await c.cartazes("Já vi"), ["Duna"]);
    await pagina.getByText("Na TV:").waitFor({ state: "hidden" });
    assert.equal(await pagina.locator("#pergunta").isHidden(), true);
  }));

  test("com o app à vista, o que o ajudante marca, desfaz ou acha sozinho aparece sem a pessoa fazer nada", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Duna");
    const ajudante = await ligar(c, casa);
    await pagina.clock.install();
    await elo(/^Duna,/).click();
    await botao("Vou ver na TV").click();
    const em = Number((await c.chamada()).dados.em);
    await c.contando("Chamando o ajudante. Se ele estiver em outro celular, leva até 15 minutos.");
    await botao("Voltar").click();
    // O que o próprio app ainda tinha para guardar vai antes, para não ser isso que traz a lista nova.
    await pagina.clock.fastForward(5_000);
    await pagina.waitForTimeout(300);
    const { avisos: [{ botoes: [[desfazer, acao]] }] } = await ajudante.olhar(em, 0, 155, NA_HBO);
    await pagina.clock.fastForward(31_000);
    assert.deepEqual(await c.cartazes("Já vi"), ["Duna"]);

    // O aviso do celular abre por cima do app: ele não sai da tela, só perde o foco e o recebe de volta.
    assert.equal(desfazer, "Desfazer");
    await ajudante.tocar(acao);
    await pagina.evaluate(() => window.dispatchEvent(new Event("focus")));
    assert.deepEqual(await c.cartazes("Para ver"), ["Duna"]);

    // Depois, sem toque nenhum, a TV começa a passar um título da lista: só conta se for a pessoa.
    await ajudante.olhar(em + 200 * UM_MINUTO, 0, 3, passando("Duna", 155, 29), null);
    await pagina.clock.fastForward(31_000);
    await pagina.getByText("Na TV: Duna. É você que está vendo? Sem resposta, guardo o que passar e pergunto no fim.").waitFor();
    await c.fiscalizar("a pergunta de quem está vendo, na lista");
    await botao("Sou eu").click();
    await pagina.getByText("Na TV: Duna. 33 min de 2h35. Marco sozinho quando acabar.").waitFor();
  }));

  test("na série, diz o episódio; o Cancelar para o ajudante, também no que ele achou sozinho", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark", "Duna");
    const ajudante = await ligar(c, casa);
    // A TV conta horas que já passaram, para o servidor, que segue o relógio de verdade.
    await voltarDepoisDe(pagina, -80);
    await elo(/^Dark,/).click();
    await botao("Vou ver na TV").click();
    const em = Number((await c.chamada()).dados.em);
    const resposta = await ajudante.olhar(em, 0, 60, NA_NETFLIX);
    assert.deepEqual(resposta.avisos.map((a) => a.titulo), ["Dark T1 E1 visto"]);
    await voltarDepoisDe(pagina, 0);
    await c.contando("T1 E2: 8 min de 52 min. Marco sozinho quando acabar.");
    await botao("Cancelar").click();
    await botao("Vou ver na TV").waitFor();
    assert.equal((await ajudante.olhar(em, 61, 61, NA_NETFLIX)).fixo, null);

    await botao("Voltar").click();
    const outro = em + 70 * UM_MINUTO;
    await ajudante.olhar(outro, 0, 3, passando("Duna", 155, 29), null);
    await voltarDepoisDe(pagina, 0);
    await elo("Duna", pagina.locator(".novidades")).click();
    await c.contando("Na TV: Duna. É você que está vendo? Sem resposta, guardo o que passar e pergunto no fim.");
    await c.fiscalizar("a pergunta de quem está vendo, na ficha");
    await botao("Sou eu", pagina.locator("#ficha")).click();
    await c.contando("33 min de 2h35. Marco sozinho quando acabar.");
    // A resposta de antes do Cancelar, que só chega depois dele, não traz o título de volta.
    const [respondida, entregue] = [Promise.withResolvers(), Promise.withResolvers()];
    await pagina.route("**/api/ajudante*", async (rota) => {
      const resposta = await rota.fetch();
      respondida.resolve();
      await entregue.promise;
      await rota.fulfill({ response: resposta });
    }, { times: 1 });
    await voltarDepoisDe(pagina, 0);
    await respondida.promise;
    await botao("Cancelar").click();
    await botao("Vou ver na TV").waitFor();
    entregue.resolve();
    await pagina.waitForTimeout(300);
    assert.equal(await botao("Vou ver na TV").isVisible(), true);
    assert.equal((await ajudante.olhar(outro, 4, 4, NA_HBO, null)).fixo, null);
  }));

  test("quem está vendo outro episódio diz qual, e o tempo que já passou é dele", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark");
    const ajudante = await ligar(c, casa);
    await elo(/^Dark,/).click();
    await botao("Vou ver na TV").click();
    const em = Number((await c.chamada()).dados.em);
    await ajudante.olhar(em, 0, 9, NA_NETFLIX);
    await voltarDepoisDe(pagina, 0);
    await c.contando(/^T1 E1: 9 min de /);
    await c.fiscalizar("a série na TV, com o episódio para trocar");
    const rolado = await pagina.locator("#ficha").evaluate((ficha) => (ficha.scrollTop = 40, ficha.scrollTop));
    await botao("É outro episódio").click();
    const pergunta = pagina.getByText("Qual você está vendo?");
    await pergunta.waitFor();
    const [voltar, embaixo] = await Promise.all([botao("Voltar").boundingBox(), pergunta.boundingBox()]);
    assert.ok(embaixo.y >= voltar.y + voltar.height, "a pergunta não fica embaixo do Voltar");
    await c.fiscalizar("a escolha do episódio que está na TV");
    await botao("Não trocar").click();
    await pergunta.waitFor({ state: "hidden" });
    await c.contando(/^T1 E1: 9 min de /);

    await botao("É outro episódio").click();
    await pagina.getByRole("combobox", { name: "Temporada" }).selectOption({ label: "Temporada 2" });
    await botao(/^T2 E3,/).click();
    await pagina.getByText("Contando o T2 E3.").waitFor();
    await c.contando(/^T2 E3: 9 min de /);
    assert.equal(await pagina.locator("#ficha").evaluate((ficha) => ficha.scrollTop), rolado, "a tela volta ao que era");
    assert.equal(await botao("Ver os episódios").getAttribute("aria-expanded"), "false");
    assert.deepEqual(await pagina.evaluate(() => window.chamadas), [], "o ajudante segue na mesma vez, sem ser chamado de novo");
    const { avisos } = await ajudante.olhar(em, 10, 60, NA_NETFLIX);
    assert.deepEqual(avisos.map((a) => a.titulo), ["Dark T2 E3 visto"]);
    await voltarDepoisDe(pagina, 0);
    await c.contando(/^T2 E4: /);
    await pagina.getByText("Você viu 1 de ").waitFor();
  }));

  test("o ajudante que se perdeu no meio da série deixa a pergunta só dos episódios que ele não marcou", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark");
    const ajudante = await ligar(c, casa);
    await elo(/^Dark,/).click();
    await botao("Vou ver na TV").click();
    const em = Number((await c.chamada()).dados.em);
    await ajudante.olhar(em, 0, 55, NA_NETFLIX);
    await pagina.route("**/api/ajudante?em=*", async (rota) => {
      const resposta = await rota.fetch();
      await rota.fulfill({ json: { ...(await resposta.json()), situacao: "perdeu", naTv: null } });
    });
    await voltarDepoisDe(pagina, 104);
    const pergunta = pagina.locator("#pergunta");
    await pergunta.getByText("Viu Dark T1 E2 até o fim?").waitFor();
    await botao("Vi", pergunta).click();
    await pagina.getByText("Dark: T1 E2 visto.").waitFor();
  }));

  test("o toque que não chegou ao servidor volta a ser uma pergunta do app; em outro celular, ele só avisa o servidor", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Duna");
    const ajudante = await ligar(c, casa);
    await elo(/^Duna,/).click();
    casa.mundo.fora = true;
    await botao("Vou ver na TV").click();
    await c.chamada();
    await c.contando("Chamando o ajudante…");
    casa.mundo.fora = false;
    await voltarDepoisDe(pagina, 130);
    const pergunta = pagina.locator("#pergunta");
    await botao("Vi", pergunta).waitFor();
    await botao("Ainda não", pergunta).click();

    // O mesmo app, num celular sem o ajudante.
    const outro = await abrirCelular(navegador, casa, { android: true });
    await outro.contexto.addInitScript(anotarChamadas);
    await outro.pagina.reload();
    await outro.pagina.getByRole("textbox", { name: "Senha" }).fill(SENHA);
    await outro.botao("Entrar").click();
    await outro.elo(/^Duna,/).click();
    await outro.botao("Vou ver na TV").click();
    await outro.pagina.locator(".contando").getByText("Se ele estiver em outro celular, leva até 15 minutos.").waitFor();
    assert.deepEqual(await outro.pagina.evaluate(() => window.chamadas), []);
    assert.equal((await ajudante.olhar(Date.now(), 0, 0, NA_HBO, null)).fixo.titulo, "Duna na TV", "o do outro celular descobre na hora marcada");
    await outro.fechar();
  }));

  test("o que passou na TV sem ela avisar espera a resposta: o filme e os episódios num toque, ou até qual", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Duna", "Barbie", "Succession", "The Last of Us");
    const ajudante = await ligar(c, casa);
    const pergunta = pagina.locator("#pergunta");
    const ontem = Date.now() - 24 * 60 * UM_MINUTO;
    await ajudante.passou(ontem, 150, passando("Duna", 155));
    await ajudante.passou(ontem + 200 * UM_MINUTO, 200, passando("Succession", 52), 4);
    await ajudante.passou(ontem + 500 * UM_MINUTO, 150, passando("The Last of Us", 52), 4);
    await ajudante.passou(ontem + 700 * UM_MINUTO, 110, passando("Barbie", 114));
    await voltarDepoisDe(pagina, 0);

    await pergunta.getByText("Era você vendo Duna?").waitFor();
    await pergunta.getByText(/^Passou na TV .*\d\.$/).waitFor();
    assert.deepEqual(await pergunta.getByRole("button").allTextContents(), ["Era eu", "Não era eu"]);
    await c.fiscalizar("a pergunta do que passou na TV");
    await botao("Era eu", pergunta).click();
    const aviso = pagina.locator("#aviso");
    await aviso.getByText("Duna foi para Já vi.").waitFor();

    // A seguinte já está na tela, e o aviso não cobre os botões dela.
    await pergunta.getByText("Era você vendo Succession?").waitFor();
    await pergunta.getByText(/^Passou na TV .*: T1\sE1 a T1\sE4\.$/).waitFor();
    const [emCima, embaixo] = await Promise.all([aviso.boundingBox(), pergunta.boundingBox()]);
    assert.ok(emCima.y + emCima.height <= embaixo.y);
    await c.fiscalizar("a pergunta de vários episódios");
    await botao("Era eu", pergunta).click();
    await pagina.getByText("Succession: T1 E1 a T1 E4 vistos.").waitFor();

    await pergunta.getByText("Era você vendo The Last of Us?").waitFor();
    await botao("Vi só uma parte", pergunta).click();
    await pergunta.getByText("The Last of Us: até qual você viu?").waitFor();
    await c.fiscalizar("até qual dos que passaram na TV");
    await botao("Voltar", pergunta).click();
    await botao("Vi só uma parte", pergunta).click();
    await botao("T1 E2", pergunta).click();
    await pagina.getByText("The Last of Us: T1 E1 e T1 E2 vistos.").waitFor();

    await pergunta.getByText("Era você vendo Barbie?").waitFor();
    await botao("Não era eu", pergunta).click();
    await pergunta.waitFor({ state: "hidden" });
    await tudoSalvo(pagina);
    await c.restam();
    await pagina.reload();
    assert.deepEqual([await c.cartazes("Já vi"), (await c.cartazes("Para ver")).includes("Barbie")], [["Duna"], true]);
    await elo(/^Succession,/).first().click();
    await daVez(pagina, "Você viu 4 de ");
  }));

  test("sem internet, a pergunta respondida só volta se a lista não mudou", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Duna", "Barbie", "Succession", "Dark");
    const ajudante = await ligar(c, casa);
    const pergunta = pagina.locator("#pergunta");
    const recado = pagina.getByText(/^A TV ficou na Netflix /);
    const ontem = Date.now() - 24 * 60 * UM_MINUTO;
    await ajudante.passou(ontem, 150, passando("Duna", 155));
    await ajudante.passou(ontem + 200 * UM_MINUTO, 96, passando("Succession", 52), 4);
    await ajudante.passou(ontem + 400 * UM_MINUTO, 110, passando("Barbie", 114));
    await ajudante.passou(ontem + 600 * UM_MINUTO, 60, NA_NETFLIX, 15);
    await voltarDepoisDe(pagina, 0);
    await pergunta.getByText("Era você vendo Duna?").waitFor();
    casa.mundo.fora = true;
    await botao("Era eu", pergunta).click();
    await pergunta.getByText("Era você vendo Succession?").waitFor();
    // O que ela marca por conta própria sai da pergunta.
    await elo(/^Succession,/).first().click();
    await botao("Vi este").click();
    await pergunta.getByText("Era você vendo Succession T1 E2?").waitFor();
    await botao("Voltar").click();
    await botao("Era eu", pergunta).click();
    await pergunta.getByText("Era você vendo Barbie?").waitFor();
    await botao("Não era eu", pergunta).click();
    await pergunta.waitFor({ state: "hidden" });
    await recado.waitFor();
    await botao("Não era eu").click();
    await recado.waitFor({ state: "hidden" });
    casa.mundo.fora = false;
    await voltarDepoisDe(pagina, 1);
    await pergunta.getByText("Era você vendo Barbie?").waitFor();
    await recado.waitFor();
    assert.deepEqual(await c.cartazes("Já vi"), ["Duna"]);
  }));

  test("na TV que só diz o streaming, ela conta o que viu, com um Desfazer para tudo", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark", "Cidade de Deus", "Duna: Parte Dois", "Barbie", "Robô Selvagem");
    const ajudante = await ligar(c, casa);
    const pergunta = pagina.locator("#pergunta");
    await elo(/^Robô Selvagem,/).click();
    await botao("Já vi", pagina.locator("#ficha")).click();
    await botao("Voltar").click();
    await voltarDepoisDe(pagina, -600);
    await elo(/^Dark,/).click();
    await botao("Vou ver na TV").click();
    const em = Number((await c.chamada()).dados.em);
    await botao("Voltar").click();
    await ajudante.passou(em, 55, NA_NETFLIX);
    // Horas depois, ela volta à Netflix: pode ser o Dark, que ela parou nela, ou outra coisa.
    await ajudante.passou(em + 200 * UM_MINUTO, 170, NA_NETFLIX);
    await voltarDepoisDe(pagina, 600);
    await pergunta.getByText("Era você vendo Dark?").waitFor();
    await pergunta.getByText(/^A TV ficou na Netflix .*: T1\sE2 a T1\sE4\.$/).waitFor();
    assert.deepEqual(await pergunta.getByRole("button").allTextContents(), ["Era eu", "Vi só uma parte", "Outra coisa", "Não era eu"]);
    await c.fiscalizar("a pergunta da TV que só diz o streaming");
    await botao("Outra coisa", pergunta).click();

    const escolha = pagina.getByRole("dialog", { name: "O que você viu?" });
    await escolha.getByText(/^A TV ficou na Netflix [^:]*\.$/).waitFor();
    assert.deepEqual(await escolha.locator("li strong").allTextContents(), ["Dark", "Duna: Parte Dois", "Cidade de Deus"], "a que ela começou na frente, e só o que ela não viu e está na Netflix");
    assert.equal(await botao("Pronto", escolha).isEnabled(), false);
    await botao(/^Cidade de Deus/, escolha).click();
    await botao(/^Dark/, escolha).click();
    const ateQual = escolha.getByRole("combobox", { name: "Dark: até qual" });
    assert.deepEqual(await ateQual.locator("option").allTextContents(), ["T1 E2", "T1 E3", "T1 E4"], "no tempo que o filme deixou, cabe um");
    assert.equal(await ateQual.inputValue(), "0");
    await ateQual.selectOption({ label: "T1 E3" });
    await c.fiscalizar("a escolha do que ela viu");
    // O segundo toque tira o que o primeiro pôs.
    await botao(/^Duna: Parte Dois/, escolha).click();
    await botao(/^Duna: Parte Dois/, escolha).click();
    await botao("Pronto", escolha).click();
    await escolha.waitFor({ state: "hidden" });
    await pagina.getByText("Marquei o que você viu.").waitFor();
    await botao("Vi T1 E4 de Dark").waitFor();
    assert.deepEqual(await c.cartazes("Já vi"), ["Cidade de Deus", "Robô Selvagem"]);
    await botao("Desfazer", pagina.locator("#aviso")).click();
    await elo(/^Dark,/).first().click();
    await daVez(pagina, "Você viu 1 de 27");
    await botao("Voltar").click();
    assert.deepEqual(await c.cartazes("Já vi"), ["Robô Selvagem"]);
    assert.equal(await pergunta.isHidden(), true);
  }, { tela: [360, 640] }));

  test("o streaming que ficou aberto na TV sem toque nenhum espera ela dizer o que viu, ou que não era ela", () => noCelular(async (c, casa) => {
    const { pagina, botao } = c;
    casa.mundo.mudar[900005] = { 8: [119] };
    await porNaLista(c, "Duna", "Dark", "Hereditário", "Estreia do Mês que Vem");
    const ajudante = await ligar(c, casa);
    const cedo = Date.now() - 10 * 60 * UM_MINUTO;
    // Dez minutos não dão para ver nada, e o filme que vai para o Prime Video ainda não estreou. O da Apple TV é alugado.
    await ajudante.passou(cedo, 10, NA_NETFLIX);
    await ajudante.passou(cedo + 60 * UM_MINUTO, 180, NA_HBO, 15);
    await ajudante.passou(cedo + 300 * UM_MINUTO, 120, { ligada: true, app: "com.apple.atve.androidtv.appletv" }, 15);
    await ajudante.passou(cedo + 480 * UM_MINUTO, 60, { ligada: true, app: "com.amazon.amazonvideo.livingroom" }, 15);
    await voltarDepoisDe(pagina, 0);
    // Uma por vez, a mais nova primeiro.
    const daApple = pagina.locator(".novidades").getByText(/^A TV ficou na Apple TV .*\. O que você viu\?$/);
    const daHbo = pagina.locator(".novidades").getByText(/^A TV ficou na HBO Max .*\. O que você viu\?$/);
    await daApple.waitFor();
    assert.deepEqual([await daHbo.count(), await pagina.locator("#pergunta").isHidden()], [0, true]);
    await c.fiscalizar("a lista, com o que falta dizer");
    await botao("Não era eu").click();
    await daHbo.waitFor();

    await botao("Escolher").click();
    const escolha = pagina.getByRole("dialog", { name: "O que você viu?" });
    await botao(/^Duna/, escolha).click();
    await botao(/^Duna/, escolha).click();
    assert.equal(await botao("Pronto", escolha).isEnabled(), false, "sem nada escolhido, não há o que confirmar");
    await botao(/^Duna/, escolha).click();
    await botao("Voltar", escolha).click();
    await escolha.waitFor({ state: "hidden" });
    assert.equal(await daHbo.isVisible(), true, "quem sai sem dizer é perguntado de novo");
    await botao("Escolher").click();
    assert.equal(await botao("Pronto", escolha).isEnabled(), false, "o que ela não confirmou não fica escolhido");
    await botao(/^Duna/, escolha).click();
    await botao("Pronto", escolha).click();
    await pagina.getByText("Duna foi para Já vi.").waitFor();
    await daHbo.waitFor({ state: "hidden" });
    await c.restam("prime");
  }));

  test("quem não está vendo o que a TV passa diz, na lista ou na ficha, e ninguém conta aquilo", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Duna", "Barbie");
    const ajudante = await ligar(c, casa);
    const ha20 = Date.now() - 20 * UM_MINUTO;
    assert.equal((await ajudante.olhar(ha20, 0, 0, passando("Duna", 155), null)).fixo.titulo, "Duna na TV?");
    await voltarDepoisDe(pagina, 0);
    await botao("Não sou eu").click();
    await pagina.getByText("Certo, não conto este.").waitFor();
    await pagina.getByText("Na TV:").waitFor({ state: "hidden" });
    await tudoSalvo(pagina);
    assert.equal((await ajudante.olhar(ha20, 5, 5, passando("Duna", 155), null)).fixo, null);

    // Quando começa outro, a pergunta é outra, e a ficha aberta passa a mostrá-la.
    await elo(/^Barbie,/).click();
    await botao("Vou ver na TV").waitFor();
    await ajudante.olhar(ha20, 10, 10, passando("Barbie", 114), null);
    await voltarDepoisDe(pagina, 0);
    await c.contando("Na TV: Barbie. É você que está vendo? Sem resposta, guardo o que passar e pergunto no fim.");
    await botao("Não sou eu", pagina.locator("#ficha")).click();
    await botao("Vou ver na TV").waitFor();
  }));

  test("na LG, a TV que volta ao streaming de onde ela parou pergunta se é ela, e o Outra coisa vira o que ela viu", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark", "Cidade de Deus");
    const ajudante = await ligar(c, casa);
    await voltarDepoisDe(pagina, -600);
    await elo(/^Dark,/).click();
    await botao("Vou ver na TV").click();
    const em = Number((await c.chamada()).dados.em);
    await botao("Voltar").click();
    await ajudante.passou(em, 55, NA_NETFLIX);
    await voltarDepoisDe(pagina, 600);
    const agora = Date.now() - 145 * UM_MINUTO;
    await ajudante.olhar(agora, 0, 10, NA_NETFLIX, null);
    await voltarDepoisDe(pagina, 0);
    const recado = pagina.getByText("Na TV: Dark T1 E2. A TV está na Netflix, onde você parou. É você que voltou a ver? Sem resposta, guardo o que passar e pergunto no fim.");
    await recado.waitFor();
    // Enquanto a resposta é a mesma, o recado não se refaz embaixo do dedo dela.
    await recado.evaluate((el) => (el.marcado = true));
    await voltarDepoisDe(pagina, 0);
    await pagina.waitForTimeout(300);
    assert.equal(await recado.evaluate((el) => el.marcado), true);
    await botao("Outra coisa").click();
    await pagina.getByText("Certo. Depois pergunto o que você viu. Ou abra o título e toque em Vou ver na TV.").waitFor();
    await recado.waitFor({ state: "hidden" });
    await ajudante.passou(agora, 135, NA_NETFLIX, 15);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText(/^A TV ficou na Netflix .*O que você viu\?$/).waitFor();
    await botao("Escolher").click();
    const escolha = pagina.getByRole("dialog", { name: "O que você viu?" });
    await botao(/^Dark/, escolha).click();
    // Entre uma olhada e outra passam 15 minutos: as duas horas que o celular viu podem ser quase duas e meia.
    assert.equal(await escolha.getByRole("combobox", { name: "Dark: até qual" }).locator("option:checked").textContent(), "T1 E4");
  }));

  test("sem o aplicativo no servidor, nada aparece; fora do Android, diz que ele não serve", async () => {
    await noCelular(async ({ pagina, elo }) => {
      await elo("Ajustes").click();
      await pagina.getByRole("heading", { name: "Sua lista na internet" }).waitFor();
      assert.equal(await pagina.getByRole("heading", { name: "Marcar sozinho pela TV" }).isVisible(), false);
    }, { versao: 0 });
    await noCelular(async ({ pagina, botao, elo }) => {
      await elo("Ajustes").click();
      await pagina.getByText("Ele só existe para Android").waitFor();
      assert.equal(await botao("Ligar o ajudante").count(), 0);
    }, { android: false });
  });
});
