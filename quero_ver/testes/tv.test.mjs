/** O ajudante que olha a TV, pelo lado do app: ligar, o Vou ver na TV que o chama e o que a pessoa vê enquanto ele conta. */

import assert from "node:assert/strict";
import { after, before, describe, test } from "node:test";
import { abrirCasa } from "./casa.mjs";
import { SENHA, abrirCelular, chromium, porNaLista, primeiraVez, voltarDepoisDe } from "./celular.mjs";

const UM_MINUTO = 60_000;
const NO_INICIO = { ligada: true, app: "com.google.android.apps.tv.launcherx" };
const NA_HBO = { ligada: true, app: "com.wbd.stream" };
const NA_NETFLIX = { ligada: true, app: "com.netflix.ninja" };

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
    return { olhar, tocar };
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
    await pagina.getByText("Toque na hora de começar, e o ajudante marca sozinho quando você tiver visto.").waitFor();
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
    await c.contando("40 min de 2h35. Marco sozinho daqui a 1h24.");
    assert.equal(await pagina.evaluate(() => document.querySelector("#ficha h1").marcado), true);
    await botao("Voltar").click();
    await pagina.getByText("Na TV: Duna. 40 min de 2h35. Marco sozinho daqui a 1h24.").waitFor();
    await c.fiscalizar("a tela inicial com o que está na TV");

    // Passou a hora do fim, mas ela ficou um tempo parada: quem sabe é o ajudante, e o app não pergunta nada.
    await voltarDepoisDe(pagina, 200);
    await pagina.waitForTimeout(300);
    assert.equal(await pagina.locator("#pergunta").isHidden(), true);
    const { avisos } = await ajudante.olhar(em, 42, 130, NA_HBO);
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
    const { avisos: [{ botoes: [[desfazer, acao]] }] } = await ajudante.olhar(em, 0, 130, NA_HBO);
    await pagina.clock.fastForward(31_000);
    assert.deepEqual(await c.cartazes("Já vi"), ["Duna"]);

    // O aviso do celular abre por cima do app: ele não sai da tela, só perde o foco e o recebe de volta.
    assert.equal(desfazer, "Desfazer");
    await ajudante.tocar(acao);
    await pagina.evaluate(() => window.dispatchEvent(new Event("focus")));
    assert.deepEqual(await c.cartazes("Para ver"), ["Duna"]);

    // Depois, sem toque nenhum, a TV começa a passar um título da lista.
    await ajudante.olhar(em + 200 * UM_MINUTO, 0, 3, (m) => ({ ...NA_HBO, tocando: true, titulo: "Duna", posicao: (30 + m) * UM_MINUTO, duracao: 155 * UM_MINUTO }), null);
    await pagina.clock.fastForward(31_000);
    await pagina.getByText("Na TV: Duna. 33 min de 2h35. Marco sozinho daqui a 1h31.").waitFor();
  }));

  test("na série, diz o episódio; o Cancelar para o ajudante, também no que ele achou sozinho", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark", "Duna");
    const ajudante = await ligar(c, casa);
    await elo(/^Dark,/).click();
    await botao("Vou ver na TV").click();
    const em = Number((await c.chamada()).dados.em);
    const resposta = await ajudante.olhar(em, 0, 60, NA_NETFLIX);
    assert.deepEqual(resposta.avisos.map((a) => a.titulo), ["Dark T1 E1 visto"]);
    await voltarDepoisDe(pagina, 0);
    await c.contando("T1 E2: 8 min de 52 min. Marco sozinho daqui a 34 min.");
    await botao("Cancelar").click();
    await botao("Vou ver na TV").waitFor();
    assert.equal((await ajudante.olhar(em, 61, 61, NA_NETFLIX)).fixo, null);

    await botao("Voltar").click();
    const outro = em + 70 * UM_MINUTO;
    await ajudante.olhar(outro, 0, 3, (m) => ({ ...NA_HBO, tocando: true, titulo: "Duna", posicao: (30 + m) * UM_MINUTO, duracao: 155 * UM_MINUTO }), null);
    await voltarDepoisDe(pagina, 0);
    await elo("Duna", pagina.locator(".novidades")).click();
    await c.contando("33 min de 2h35. Marco sozinho daqui a 1h31.");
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
