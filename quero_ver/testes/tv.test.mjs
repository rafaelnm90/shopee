/** O ajudante que olha a TV, pelo lado do app: ligar, o Vamos assistir que o chama e o que a pessoa vê enquanto ele conta. */

import assert from "node:assert/strict";
import { after, before, describe, test } from "node:test";
import { deMadrugada } from "../servidor/perguntas.js";
import { abrirCasa } from "./casa.mjs";
import { SENHA, abrirCelular, chromium, daVez, filtrarSorteio, porNaLista, primeiraVez, tudoSalvo, voltarDepoisDe } from "./celular.mjs";
import { CHAVE_DOS_LINKS } from "./tmdb_de_mentira.mjs";

const UM_MINUTO = 60_000;
const NO_INICIO = { ligada: true, app: "com.google.android.apps.tv.launcherx" };
const NA_HBO = { ligada: true, app: "com.wbd.stream" };
const NA_NETFLIX = { ligada: true, app: "com.netflix.ninja" };
const DESLIGADA = { ligada: false };
/** A Google TV que só dá o nome do próprio controle, seja o que for que esteja na tela. */
const CALADA = { ligada: true, app: "com.google.android.tv.remote.service" };
const PELO_RELOGIO = "Marco sozinho pelo relógio: esta TV não me conta se está em pausa.";
const A_LG = { ...NO_INICIO, tv: "LG do quarto", tipo: "lg" };
/** A TV que diz o nome e o ponto do que passa na HBO Max, um atrás do outro, cada um com `duracao` minutos. */
const passando = (titulo, duracao, desde = 0) => (m) => ({ ...NA_HBO, tocando: true, titulo, posicao: (desde + (m % duracao) + 1) * UM_MINUTO, duracao: duracao * UM_MINUTO });

/** O que se leu na tela, com um espaço comum no lugar do que não deixa a linha se partir. */
const comEspacos = (dizeres) => dizeres.replaceAll("\u00a0", " ");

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
      /** Espera o servidor saber o que a TV deve abrir, pela `vez` em que ela tocou no Vamos assistir. */
      c.temOEndereco = async (vez = 1) => {
        const quantos = () => casa.mundo.respondidos.filter((p) => p === "PUT /api/vendo/endereco").length;
        for (let i = 0; i < 100 && quantos() < vez; i++) await pagina.waitForTimeout(50);
        assert.equal(quantos(), vez);
      };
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
    /** Olha a TV, ou uma lista delas, de minuto em minuto, do minuto `de` ao `ate` depois da hora `desde`, e conta tudo de uma vez. */
    const olhar = (desde, de, ate, tv, sessao = desde) => {
      const noMinuto = (m) => [typeof tv === "function" ? tv(m) : tv].flat().map((uma) => ({ em: desde + m * UM_MINUTO, ...uma }));
      return pedir("olhou", { versao: 1, sessao, tv: "da sala", tipo: "google", olhadas: Array.from({ length: ate - de + 1 }, (_, i) => noMinuto(de + i)).flat() });
    };
    /** O que passou na TV por `minutos`, desde a hora `desde`, contado aos poucos, como o ajudante de verdade; depois, ela foi desligada. */
    const passou = async (desde, minutos, tv, passo = 5) => {
      for (let m = 0; m <= minutos; m += passo) await olhar(desde, m, m, tv, null);
      for (const m of [1, 3]) await olhar(desde + minutos * UM_MINUTO, m, m, DESLIGADA, null);
    };
    /** As TVs que a pessoa quer que ele olhe daqui em diante. */
    const escolher = (tvs, versao = 1) => pedir("olhou", { versao, tvs, olhadas: [] });
    return { olhar, tocar, passou, escolher };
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
    const daLg = pagina.getByText("o ajudante fotografa a tela de tempo em tempo");
    assert.ok(await daLg.isHidden(), "o que cada TV conta só aparece no toque");
    await pagina.getByText("O que cada TV conta a ele").click();
    await daLg.waitFor();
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
    await pagina.getByText(/^Olhando: da sala\. Última olhada: \d\d\/\d\d, às? \d+h/).waitFor();
    assert.equal(await elo("Atualizar o ajudante").count(), 0, "a versão dele é a de agora");
    assert.ok(await daLg.isVisible(), "e continua aberto quando o resto se redesenha");
    await c.fiscalizar("o ajudante ligado");
    // O nome que ela deu à TV no ajudante e, depois, a chave de todas desligada nele.
    await ajudante.escolher([{ tv: "da sala", tipo: "google", apelido: "TV da Ana" }, { tv: "TV LG", tipo: "lg" }]);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText(/^Olhando: TV da Ana, TV LG\. /).waitFor();
    await ajudante.escolher([]);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText("Não está olhando nenhuma TV. Abra o ajudante para ligar a sua.").waitFor();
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
    await pagina.getByText("Saiu uma versão nova do ajudante. É só instalar por cima. Dela em diante, ele se atualiza sozinho.").waitFor();
    await elo("Atualizar o ajudante").waitFor();
    await c.fiscalizar("a versão nova do ajudante");
    // A partir da versão 5, ele se troca sozinho.
    await ajudante.escolher([{ tv: "da sala", tipo: "google" }], 5);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText("Saiu uma versão nova do ajudante. Para ele se atualizar já, é só abri-lo. Se não der certo, instale por cima.").waitFor();
    await elo("Atualizar o ajudante").waitFor();
    await ajudante.escolher([{ tv: "da sala", tipo: "google" }], 6);
    await voltarDepoisDe(pagina, 0);
    await elo("Atualizar o ajudante").waitFor({ state: "detached" });
  }, { versao: 6 }));

  test("o Vamos assistir chama o ajudante, a TV abre a página, a ficha diz como vai e o filme marcado chega sozinho", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Duna");
    const ajudante = await ligar(c, casa);
    assert.equal(await botao("Ligar os avisos").isHidden(), true, "com o ajudante, os avisos são os dele");
    await elo(/^Duna,/).click();
    await pagina.getByText("Ponha na TV com o controle: eu conto o tempo e marco sozinho quando acabar.").waitFor();
    // Agora ele achou uma TV que deixa o celular abrir um título nela.
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText("Abro na TV, se ela deixar: eu conto o tempo e marco sozinho quando acabar.").waitFor();
    await botao("Vamos assistir").click();
    const { onde, dados } = await c.chamada();
    const em = Number(dados.em);
    assert.equal(onde, "acompanhar");
    await c.contando("Procurando a sua TV…");
    await c.fiscalizar("chamando o ajudante");

    // Sem a chave dos links, não se sabe o endereço que já abre tocando.
    await c.temOEndereco();
    const { fixo, abrirNaTv } = await ajudante.olhar(em, 0, 0, NO_INICIO);
    assert.equal(fixo.titulo, "Duna", "ainda não está nela");
    assert.match(abrirNaTv.link, /^https:\/\/play\.hbomax\.com\/movie\//);
    await voltarDepoisDe(pagina, 0);
    await c.contando("da sala está abrindo a página do filme na HBO Max. Dê o play: eu conto e marco sozinho.");
    await ajudante.olhar(em, 1, 41, NA_HBO);
    // Com a ficha aberta, a frase muda sozinha, e o resto dela fica como estava.
    await pagina.evaluate(() => (document.querySelector("#ficha h1").marcado = true));
    await voltarDepoisDe(pagina, 1);
    await c.contando(`40 min de 2h35. ${PELO_RELOGIO}`);
    assert.equal(await pagina.evaluate(() => document.querySelector("#ficha h1").marcado), true);
    await botao("Voltar").click();
    await pagina.getByText(`Na TV: Duna. 40 min de 2h35. ${PELO_RELOGIO}`).waitFor();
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

  /* Decisão do Rafael: README.md, as melhorias aprovadas em 02/01/2027. */
  test("o Continuar da prateleira põe na TV o episódio da vez, sem passar pela ficha, e o Cancelar desfaz o toque sem querer", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark");
    const ajudante = await ligar(c, casa);
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    await voltarDepoisDe(pagina, 0);
    await elo(/^Dark,/).click();
    await botao("Vi este").click();
    await botao("Voltar").click();
    const assistindo = pagina.getByRole("region", { name: "Assistindo" });
    const continuar = botao("Continuar Dark, T1 E2, na TV");
    await continuar.waitFor();
    await c.fiscalizar("a prateleira com o Continuar na TV");

    await continuar.click();
    assert.equal((await c.chamada()).onde, "acompanhar");
    await pagina.locator("#aviso").getByText("Pondo Dark T1 E2 na TV.").waitFor();
    await assistindo.getByText("Esperando a TV").waitFor();
    assert.deepEqual([await continuar.count(), await pagina.locator("#ficha").isHidden()], [0, true]);
    await c.temOEndereco(1);
    await botao("Cancelar", pagina.locator("#aviso")).click();
    await continuar.waitFor();

    await continuar.click();
    const em = Number((await c.chamada()).dados.em);
    await c.temOEndereco(2);
    const { fixo, abrirNaTv } = await ajudante.olhar(em, 0, 0, NO_INICIO);
    assert.match(abrirNaTv.link, /^https:\/\/www\.netflix\.com\/title\//);
    assert.match(fixo.titulo, /^Dark/);
    await ajudante.olhar(em, 1, 2, { ...NA_NETFLIX, tocando: true, titulo: "Dark: T1 E2", posicao: UM_MINUTO, duracao: 52 * UM_MINUTO });
    await voltarDepoisDe(pagina, 2);
    await assistindo.getByText("Na TV agora").waitFor();
    await c.fiscalizar("a prateleira com o que está na TV");
  }));

  test("com o app à vista, o que o ajudante marca, desfaz ou acha sozinho aparece sem a pessoa fazer nada", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Duna");
    const ajudante = await ligar(c, casa);
    await pagina.clock.install();
    await elo(/^Duna,/).click();
    await botao("Vamos assistir").click();
    const em = Number((await c.chamada()).dados.em);
    await c.contando("Procurando a sua TV…");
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

    // Depois, sem toque nenhum, a TV começa a passar um título da lista, e ele conta do mesmo jeito.
    await ajudante.olhar(em + 200 * UM_MINUTO, 0, 3, passando("Duna", 155, 29), null);
    await pagina.clock.fastForward(31_000);
    await pagina.getByText("Na TV: Duna. 33 min de 2h35. Marco sozinho quando acabar.").waitFor();
    await botao("Não sou eu").waitFor();
    await c.fiscalizar("o que ele achou sozinho na TV, na lista");
  }));

  test("a ficha que o aviso da marca abre mostra o episódio visto, mesmo quando os dados dela chegam antes da lista", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark");
    const ajudante = await ligar(c, casa);
    await voltarDepoisDe(pagina, -80);
    await elo(/^Dark,/).click();
    await botao("Vamos assistir").click();
    const em = Number((await c.chamada()).dados.em);
    await tudoSalvo(pagina);
    const antes = await pagina.evaluate(() => JSON.parse(localStorage.getItem("quero-ver:itens"))["titulos/serie-70523"].dados.ondeEm);
    // O app não está à vista quando o ajudante marca.
    await pagina.goto("about:blank");
    const { avisos: [aviso] } = await ajudante.olhar(em, 0, 60, NA_NETFLIX);
    assert.deepEqual([aviso.titulo, aviso.abrir], ["Dark T1 E1 visto", "#t-serie-70523"]);

    // A lista nova só chega depois de a ficha estar guardada.
    const segura = Promise.withResolvers();
    await pagina.route("**/api/trocar", async (rota) => {
      const resposta = await rota.fetch();
      await segura.promise;
      await rota.fulfill({ response: resposta });
    }, { times: 1 });
    await pagina.goto(casa.endereco + "/" + aviso.abrir);
    await pagina.waitForFunction((antes) => JSON.parse(localStorage.getItem("quero-ver:itens"))["titulos/serie-70523"].dados.ondeEm !== antes, antes);
    segura.resolve();
    await daVez(pagina, "O próximo é o T1 E2");
    await tudoSalvo(pagina);
    const { itens } = await pagina.evaluate(async () => (await fetch("/api/trocar", { method: "POST", body: JSON.stringify({ desde: 0, mudancas: [] }) })).json());
    assert.deepEqual(itens.find((i) => i.id === "titulos/serie-70523").dados.vistos, { 1: "1" });
  }));

  test("a TV desligada no meio: o app diz em que ponto a pessoa parou, na lista e na ficha, também depois que o ajudante para de esperar", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark", "Duna");
    const ajudante = await ligar(c, casa);
    await voltarDepoisDe(pagina, -150);
    await elo(/^Dark,/).click();
    await daVez(pagina, "Comece pelo T1 E1");
    await botao("Vamos assistir").click();
    const em = Number((await c.chamada()).dados.em);
    await ajudante.olhar(em, 0, 20, NA_NETFLIX);
    await ajudante.olhar(em, 21, 22, { erro: "sem resposta" });
    await voltarDepoisDe(pagina, 22);
    await c.contando("T1 E1: TV desligada. Você parou em 20 min, e eu continuo daí quando ela ligar.");
    await daVez(pagina, "Continue o T1 E1");
    await daVez(pagina, "Parou em 20 min de 52 min");
    await c.fiscalizar("a ficha com a TV desligada no meio do episódio");
    await botao("Voltar").click();
    await pagina.locator(".novidades p", { hasText: /^Dark T1\u00a0E1\. TV desligada\. Você parou em 20 min, e eu continuo daí quando ela ligar\.$/ }).waitFor();
    assert.deepEqual(await c.cartazes("Assistindo"), ["Dark"]);
    await elo(/^Dark, .*parou: t1.e1$/i).waitFor();
    await c.fiscalizar("a lista com a TV desligada no meio do episódio");

    // Ninguém a ligou de novo: o recado sai, e o lugar fica.
    const { avisos } = await ajudante.olhar(em, 23, 62, { ligada: false });
    assert.deepEqual(avisos.map((a) => a.titulo), ["Dark T1 E1 parou em 20 min"]);
    await voltarDepoisDe(pagina, 40);
    await pagina.getByText("TV desligada.").waitFor({ state: "hidden" });
    await elo(/^Dark, .*parou: t1.e1$/i).click();
    await daVez(pagina, "Continue o T1 E1");
    // O que ela diz que viu por outro caminho não ficou no meio.
    await botao("Vi este").click();
    await daVez(pagina, "O próximo é o T1 E2");
    await botao("Voltar").click();
    await elo(/^Dark, .*próximo: t1.e2$/i).waitFor();

    // O filme também: ele sobe para Assistindo, e a ficha diz até onde ela foi.
    await elo(/^Duna,/).click();
    await botao("Vamos assistir").click();
    const doFilme = Number((await c.chamada()).dados.em);
    await ajudante.olhar(doFilme, 0, 61, NA_HBO);
    await ajudante.olhar(doFilme, 62, 63, { ligada: false });
    await voltarDepoisDe(pagina, 63);
    await c.contando("TV desligada. Você parou em 1h02, e eu continuo daí quando ela ligar.");
    await pagina.locator("#ficha").getByText("Parou em 1h02 de 2h35.").waitFor();
    await c.fiscalizar("a ficha do filme com a TV desligada");
    await botao("Voltar").click();
    assert.deepEqual(await c.cartazes("Assistindo"), ["Duna", "Dark"]);
    await elo(/^Duna, .*parou: 1h02$/i).waitFor();
    await elo("Ver tudo o que estou assistindo").click();
    await botao("Assistindo 2").waitFor();
    assert.deepEqual(await c.cartazes("Assistindo"), ["Duna", "Dark"]);
    await botao("Continuar Duna, 1h02, na TV").waitFor();
  }, { tela: [360, 640] }));

  test("na série, diz o episódio; o Cancelar para o ajudante, também no que ele achou sozinho", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark", "Duna");
    const ajudante = await ligar(c, casa);
    // A TV conta horas que já passaram, para o servidor, que segue o relógio de verdade.
    await voltarDepoisDe(pagina, -80);
    await elo(/^Dark,/).click();
    await botao("Vamos assistir").click();
    const em = Number((await c.chamada()).dados.em);
    const resposta = await ajudante.olhar(em, 0, 60, NA_NETFLIX);
    assert.deepEqual(resposta.avisos.map((a) => a.titulo), ["Dark T1 E1 visto"]);
    await voltarDepoisDe(pagina, 0);
    await c.contando(`T1 E2: 8 min de 52 min. ${PELO_RELOGIO}`);
    await botao("Cancelar").click();
    await botao("Vamos assistir").waitFor();
    assert.equal((await ajudante.olhar(em, 61, 61, NA_NETFLIX)).fixo, null);

    await botao("Voltar").click();
    const outro = em + 70 * UM_MINUTO;
    // Outro tempo que não o da ficha pode ser outro filme de mesmo nome.
    await ajudante.olhar(outro, 0, 3, passando("Duna", 135, 29), null);
    await voltarDepoisDe(pagina, 0);
    await elo("Duna", pagina.locator(".novidades")).click();
    await c.contando("Na TV: Duna. É você que está vendo? Sem resposta, guardo o que passar e pergunto no fim.");
    await c.fiscalizar("a pergunta de quem está vendo, na ficha");
    await botao("Sou eu", pagina.locator("#ficha")).click();
    await c.contando("33 min de 2h15. Marco sozinho quando acabar.");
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
    await botao("Vamos assistir").waitFor();
    entregue.resolve();
    await pagina.waitForTimeout(300);
    assert.equal(await botao("Vamos assistir").isVisible(), true);
    assert.equal((await ajudante.olhar(outro, 4, 4, NA_HBO, null)).fixo, null);
  }));

  /** A tela que pergunta em que ponto ela está: o que há em cada campo, e o Pronto depois de mudar os dados. */
  const emQuePonto = ({ pagina, botao }, nome = "Em qual episódio você está?") => {
    const tela = pagina.getByRole("dialog", { name: nome });
    const campo = (rotulo) => tela.getByRole("combobox", { name: rotulo });
    return {
      tela, campo,
      escolhido: async () => (await tela.locator("option:checked").allTextContents()).join(" · "),
      async dizer(novos = {}) {
        for (const [rotulo, label] of Object.entries(novos)) await campo(rotulo).selectOption({ label });
        await botao("Pronto", tela).click();
        await tela.waitFor({ state: "hidden" });
      },
    };
  };

  test("quem está vendo outro episódio diz qual, e o tempo que já passou é dele", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark");
    const ajudante = await ligar(c, casa);
    await elo(/^Dark,/).click();
    await botao("Vamos assistir").click();
    const em = Number((await c.chamada()).dados.em);
    await c.contando("Procurando a sua TV…");
    assert.equal(await botao("É outro episódio").count(), 0, "ainda não há outro para ser");
    await ajudante.olhar(em, 0, 9, NA_NETFLIX);
    await voltarDepoisDe(pagina, 0);
    await c.contando(/^T1\u00a0E1: 9 min de /);
    await c.fiscalizar("a série na TV, com o episódio para trocar");
    await botao("É outro episódio").click();
    const pergunta = emQuePonto(c);
    await pergunta.tela.getByText("Estou contando o T1 E1.").waitFor();
    await pergunta.campo("Episódio").locator("option", { hasText: /^3\. / }).waitFor({ state: "attached" });
    assert.match(await pergunta.escolhido(), /^Temporada 1 · 1\. .+ · 9 min$/);
    await c.fiscalizar("a tela que pergunta em que ponto ela está");
    await botao("Voltar", pergunta.tela).click();
    await pergunta.tela.waitFor({ state: "hidden" });
    await c.contando(/^T1\u00a0E1: 9 min de /);

    await botao("É outro episódio").click();
    await pergunta.campo("Temporada").selectOption({ label: "Temporada 2" });
    assert.match(await pergunta.escolhido(), /^Temporada 2 · (1\. |Episódio 1).* · 9 min$/);
    await pergunta.campo("Episódio").locator("option", { hasText: /^3\. / }).waitFor({ state: "attached" });
    await pergunta.dizer({ Episódio: await pergunta.campo("Episódio").locator("option").nth(2).textContent() });
    // Ela pulou os de antes, e pode dizer aqui mesmo que já os viu.
    await pagina.getByText("Viu também os 11 de antes?").waitFor();
    await botao("Vi").click();
    await tudoSalvo(pagina);
    await c.contando(/^T2\u00a0E3: 9 min de /);
    assert.deepEqual(await pagina.evaluate(() => window.chamadas), [], "o ajudante segue na mesma vez, sem ser chamado de novo");
    const { avisos } = await ajudante.olhar(em, 10, 60, NA_NETFLIX);
    assert.deepEqual(avisos.map((a) => a.titulo), ["Dark T2 E3 visto"]);
    await voltarDepoisDe(pagina, 0);
    await c.contando(/^T2\u00a0E4: /);
    await pagina.getByText("Você viu 12 de ").waitFor();

    // O ajudante já passou para o quarto, e ela ainda está no meio do terceiro: ele volta a não visto.
    await botao("É outro episódio").click();
    await pergunta.dizer({ Episódio: await pergunta.campo("Episódio").locator("option").nth(2).textContent(), "Quanto já passou": "30 min" });
    await pagina.getByText("Certo, estou contando o T2 E3.").waitFor();
    await c.contando(/^T2\u00a0E3: 30 min de /);
    await pagina.getByText("Você viu 11 de ").waitFor();
  }));

  /* Decisão do Rafael: README.md, o Sou eu que marcou o episódio que ele ainda via. */
  test("na TV que só diz o streaming, o Sou eu pergunta em qual episódio ela está, e nada é marcado antes disso", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark");
    const ajudante = await ligar(c, casa);
    await voltarDepoisDe(pagina, -600);
    await elo(/^Dark,/).click();
    await botao("Vamos assistir").click();
    const em = Number((await c.chamada()).dados.em);
    // Dez minutos do primeiro, e ela desligou a TV. Horas depois, a TV ficou uma hora e meia no mesmo streaming.
    await ajudante.passou(em, 10, NA_NETFLIX);
    const ha90 = Date.now() - 90 * UM_MINUTO;
    for (let m = 0; m <= 90; m += 15) await ajudante.olhar(ha90, m, m, NA_NETFLIX, null);
    await voltarDepoisDe(pagina, 0);
    await c.contando("A TV está na Netflix. É você que voltou a ver Dark? Da última vez, ficou no T1 E1. Já guardei T1 E1, e pergunto no fim.");
    await c.fiscalizar("o palpite, na ficha");
    await botao("Sou eu", pagina.locator("#ficha")).click();
    const pergunta = emQuePonto(c);
    await pergunta.tela.getByText(/^A TV está na Netflix desde /).waitFor();
    await pergunta.campo("Episódio").locator("option", { hasText: /^2\. / }).waitFor({ state: "attached" });
    assert.match(await pergunta.escolhido(), /^Temporada 1 · 2\. .+ · 3\d min$/, "abre no que ele conta");
    await botao("Voltar", pergunta.tela).click();
    await pergunta.tela.waitFor({ state: "hidden" });
    await botao("Sou eu", pagina.locator("#ficha")).waitFor();

    // Ela ainda está no primeiro.
    await botao("Sou eu", pagina.locator("#ficha")).click();
    await pergunta.dizer({ Episódio: await pergunta.campo("Episódio").locator("option").first().textContent(), "Quanto já passou": "20 min" });
    await pagina.getByText("Certo, estou contando o T1 E1.").waitFor();
    await c.contando(/^T1\u00a0E1: 20 min de /);
    await pagina.getByText("Comece pelo").waitFor();
    // O que era só palpite não vira pergunta.
    await c.restam();
  }));

  test("o ajudante que se perdeu no meio da série deixa a pergunta só dos episódios que ele não marcou", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark");
    const ajudante = await ligar(c, casa);
    await elo(/^Dark,/).click();
    await botao("Vamos assistir").click();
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
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    await elo(/^Duna,/).click();
    casa.mundo.fora = true;
    await botao("Vamos assistir").click();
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
    await outro.botao("Vamos assistir").click();
    await outro.pagina.locator(".contando").getByText("Procurando a sua TV… O ajudante está em outro celular: pode levar até 15 minutos.", { exact: true }).waitFor();
    assert.deepEqual(await outro.pagina.evaluate(() => window.chamadas), []);
    await c.temOEndereco();
    assert.ok((await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null)).abrirNaTv.link, "o do outro celular descobre na hora marcada");
    await outro.fechar();
  }));

  // Nos dois testes daqui, os vídeos têm outro tempo que não o da ficha: podem ser outros de mesmo nome.
  test("o que passou na TV e pode não ser o da lista espera a resposta: o filme e os episódios num toque, ou até qual", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Duna", "Barbie", "Succession", "The Last of Us");
    const ajudante = await ligar(c, casa);
    const pergunta = pagina.locator("#pergunta");
    const ontem = Date.now() - 24 * 60 * UM_MINUTO;
    await ajudante.passou(ontem, 130, passando("Duna", 135));
    await ajudante.passou(ontem + 200 * UM_MINUTO, 76, passando("Succession", 20), 4);
    await ajudante.passou(ontem + 500 * UM_MINUTO, 56, passando("The Last of Us", 20), 4);
    await ajudante.passou(ontem + 700 * UM_MINUTO, 97, passando("Barbie", 100));
    await voltarDepoisDe(pagina, 0);

    await pergunta.getByText("Era você vendo Duna?").waitFor();
    await pergunta.getByText(/^Passou na TV .*\d+h(\d\d)?\.$/).waitFor();
    assert.deepEqual(await pergunta.getByRole("button").allTextContents(), ["Era eu", "Não era eu"]);
    await c.fiscalizar("a pergunta do que passou na TV");
    await botao("Era eu", pergunta).click();
    const aviso = pagina.locator("#aviso");
    await aviso.getByText("Duna foi para Já vi.").waitFor();

    // A seguinte já está na tela, e o aviso não cobre os botões dela.
    await pergunta.getByText("Era você vendo Succession?").waitFor();
    await pergunta.getByText(/^Passou na TV .*: T1\u00a0E1 a T1\u00a0E4\.$/).waitFor();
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
    await ajudante.passou(ontem, 130, passando("Duna", 135));
    await ajudante.passou(ontem + 200 * UM_MINUTO, 36, passando("Succession", 20), 4);
    await ajudante.passou(ontem + 400 * UM_MINUTO, 97, passando("Barbie", 100));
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
    await botao("Vamos assistir").click();
    const em = Number((await c.chamada()).dados.em);
    await botao("Voltar").click();
    await ajudante.passou(em, 55, NA_NETFLIX);
    // Horas depois, ela volta à Netflix: pode ser o Dark, que ela parou nela, ou outra coisa.
    await ajudante.passou(em + 200 * UM_MINUTO, 170, NA_NETFLIX);
    await voltarDepoisDe(pagina, 600);
    await pergunta.getByText("Era você vendo Dark?").waitFor();
    await pergunta.getByText(/^A TV ficou na Netflix .*: T1\u00a0E2 a T1\u00a0E4\.$/).waitFor();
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
    assert.deepEqual((await ateQual.locator("option").allTextContents()).map(comEspacos), ["T1 E2", "T1 E3", "T1 E4"], "no tempo que o filme deixou, cabe um");
    assert.equal(await ateQual.inputValue(), "0");
    await ateQual.selectOption({ label: "T1 E3" });
    await c.fiscalizar("a escolha do que ela viu");
    // O segundo toque tira o que o primeiro pôs.
    await botao(/^Duna: Parte Dois/, escolha).click();
    await botao(/^Duna: Parte Dois/, escolha).click();
    await botao("Pronto", escolha).click();
    await escolha.waitFor({ state: "hidden" });
    await pagina.getByText("Marquei o que você viu.").waitFor();
    await pagina.getByText("Continuar T1 E4").waitFor();
    assert.deepEqual(await c.cartazes("Já vi"), ["Cidade de Deus", "Robô Selvagem"]);
    await botao("Desfazer", pagina.locator("#aviso")).click();
    await elo(/^Dark,/).first().click();
    await daVez(pagina, "Você viu 1 de 27");
    await botao("Voltar").click();
    assert.deepEqual(await c.cartazes("Já vi"), ["Robô Selvagem"]);
    assert.equal(await pergunta.isHidden(), true);
  }, { tela: [360, 640] }));

  test("o streaming que ficou aberto na TV sem toque nenhum espera ela dizer o que viu, ou que não era ela", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    casa.mundo.mudar[900005] = { 8: [119] };
    await porNaLista(c, "Duna", "Dark", "Hereditário", "Estreia do Mês que Vem", "Barbie");
    await elo(/^Barbie,/).click();
    await botao("Já vi", pagina.locator("#ficha")).click();
    await botao("Voltar").click();
    const gostou = pagina.locator(".novidades", { hasText: "Gostou?" });
    await gostou.getByText("Você viu Barbie. Gostou?").waitFor();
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
    assert.deepEqual([await daHbo.count(), await pagina.locator("#pergunta").isHidden(), await gostou.count()], [0, true, 0]);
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
    // Se ela gostou, só depois de dizer tudo o que a TV não soube, e do último que viu.
    await gostou.getByText("Você viu Duna. Gostou?").waitFor();
    await c.restam("prime");
  }));

  test("quem não está vendo o que a TV passa diz, na lista ou na ficha, e ninguém conta aquilo", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Duna", "Dark");
    const ajudante = await ligar(c, casa);
    const ha20 = Date.now() - 20 * UM_MINUTO;
    assert.equal((await ajudante.olhar(ha20, 0, 0, passando("Duna", 155), null)).fixo.titulo, "Duna na TV");
    await voltarDepoisDe(pagina, 0);
    await botao("Não sou eu").click();
    await pagina.getByText("Certo, não conto este.").waitFor();
    await pagina.getByText("Na TV:").waitFor({ state: "hidden" });
    await tudoSalvo(pagina);
    assert.equal((await ajudante.olhar(ha20, 5, 5, passando("Duna", 155), null)).fixo, null);

    // Quando começa outro, a ficha aberta passa a contá-lo, e o que já tinha sido marcado volta atrás.
    await elo(/^Dark,/).click();
    await daVez(pagina, "Comece pelo T1 E1");
    const dark = (episodio, desde) => (m) => ({ ...passando("Dark", 52, desde)(m), ...NA_NETFLIX, temporada: 1, episodio });
    await ajudante.olhar(ha20, 10, 10, dark(1, 40), null);
    const { avisos } = await ajudante.olhar(ha20, 11, 14, dark(2, -10), null);
    // De madrugada, o aviso do que ninguém disse que ia ver espera a manhã.
    assert.deepEqual(avisos.map((a) => a.titulo), deMadrugada(Date.now()) ? [] : ["Dark T1 E1 visto"]);
    await voltarDepoisDe(pagina, 0);
    await daVez(pagina, "O próximo é o T1 E2");
    await c.contando("T1 E2: 5 min de 52 min. Marco sozinho quando acabar.");
    await c.fiscalizar("o que ele achou sozinho na TV, na ficha");
    await botao("Não sou eu", pagina.locator("#ficha")).click();
    await botao("Vamos assistir").waitFor();
    await daVez(pagina, "Comece pelo T1 E1");
  }));

  test("na LG, a TV que volta ao streaming de onde ela parou pergunta se é ela, e o Outra coisa vira o que ela viu", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark", "Cidade de Deus");
    const ajudante = await ligar(c, casa);
    await voltarDepoisDe(pagina, -600);
    await elo(/^Dark,/).click();
    await botao("Vamos assistir").click();
    const em = Number((await c.chamada()).dados.em);
    await botao("Voltar").click();
    await ajudante.passou(em, 55, NA_NETFLIX);
    await voltarDepoisDe(pagina, 600);
    const agora = Date.now() - 145 * UM_MINUTO;
    await ajudante.olhar(agora, 0, 0, NA_NETFLIX, null);
    await ajudante.olhar(agora, 14, 14, NA_NETFLIX, null);
    await voltarDepoisDe(pagina, 0);
    const recado = pagina.getByText("A TV está na Netflix. É você que voltou a ver Dark? Da última vez, ficou no T1 E2. Sem resposta, guardo o que passar e pergunto no fim.");
    await recado.waitFor();
    // Enquanto a resposta é a mesma, o recado não se refaz embaixo do dedo dela.
    await recado.evaluate((el) => (el.marcado = true));
    await voltarDepoisDe(pagina, 0);
    await pagina.waitForTimeout(300);
    assert.equal(await recado.evaluate((el) => el.marcado), true);
    // Quem vê outra coisa já diz o quê ou, sem dizer, é perguntada depois.
    await botao("Outra coisa").click();
    const lista = pagina.getByRole("dialog", { name: "O que você está vendo?" });
    await lista.getByText(/^A TV estava na Netflix /).waitFor();
    await botao("Agora não", lista).click();
    await recado.waitFor({ state: "hidden" });
    await ajudante.passou(agora, 135, NA_NETFLIX, 15);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText(/^A TV ficou na Netflix .*O que você viu\?$/).waitFor();
    await botao("Escolher").click();
    const escolha = pagina.getByRole("dialog", { name: "O que você viu?" });
    await botao(/^Dark/, escolha).click();
    // Entre uma olhada e outra passam 15 minutos: as duas horas que o celular viu podem ser quase duas e meia.
    assert.equal(comEspacos(await escolha.getByRole("combobox", { name: "Dark: até qual" }).locator("option:checked").textContent()), "T1 E4");
  }));

  /* Decisão do Rafael: README.md, a tela que diz se a TV está ativa e o que está sendo visto. */
  test("com o streaming aberto agora na LG, ela diz o que está vendo e em que ponto está, e o ajudante conta daí", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await porNaLista(c, "Dark", "Cidade de Deus", "Duna");
    const ajudante = await ligar(c, casa);
    const naLg = { ...A_LG, app: "netflix", nome: "Netflix" };
    const ha40 = Date.now() - 40 * UM_MINUTO;
    for (let m = 0; m <= 40; m += 10) await ajudante.olhar(ha40, m, m, naLg, null);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText(/^A TV está na Netflix desde .* O que você está vendo\?$/).waitFor();
    await c.fiscalizar("a pergunta do que está na TV agora");
    await botao("Escolher").click();
    const lista = pagina.getByRole("dialog", { name: "O que você está vendo?" });
    // Só o que passa ali: o Duna é da HBO Max.
    assert.deepEqual((await lista.getByRole("listitem").getByRole("button").allInnerTexts()).map((linha) => linha.split("\n")[0]).sort(), ["Cidade de Deus", "Dark"]);
    await c.fiscalizar("a lista do que ela pode estar vendo");
    await botao(/^Dark/, lista).click();
    const pergunta = emQuePonto(c);
    await pergunta.campo("Episódio").locator("option", { hasText: /^1\. / }).waitFor({ state: "attached" });
    assert.match(await pergunta.escolhido(), /^Temporada 1 · 1\. .+ · 35 min$/, "o tempo da TV ali, menos o de escolher");
    // O voltar é de uma tela de cada vez.
    await botao("Voltar", pergunta.tela).click();
    await pergunta.tela.waitFor({ state: "hidden" });
    await botao(/^Cidade de Deus/, lista).click();
    const doFilme = emQuePonto(c, "Quanto já passou do filme?");
    await c.fiscalizar("a tela que pergunta quanto do filme passou");
    assert.equal(await doFilme.escolhido(), "35 min");
    await doFilme.dizer({ "Quanto já passou": "20 min" });
    await lista.waitFor({ state: "hidden" });
    await pagina.getByText("Certo, estou contando Cidade de Deus.").waitFor();
    const { em } = (await c.chamada()).dados;
    await ajudante.olhar(Number(em), 0, 1, naLg);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText(/^Na TV: Cidade de Deus\. 2[01] min de /).waitFor();
    assert.equal(await pagina.getByText(/O que você está vendo\?$/).isVisible(), false);

    // O ajudante traz a pessoa direto para cá. Com o título já na conta, o alto da lista basta.
    await pagina.evaluate(() => (location.hash = "#na-tv"));
    await pagina.waitForFunction(() => location.hash === "#lista");
    await pagina.waitForTimeout(300);
    assert.equal(await lista.isVisible(), false);
    await elo("Cidade de Deus", pagina.locator(".novidades")).click();
    await botao("Cancelar").click();
    await botao("Voltar").click();
    await tudoSalvo(pagina);
    await ajudante.olhar(Date.now(), 0, 0, naLg, null);
    await pagina.evaluate(() => (location.hash = "#na-tv"));
    await lista.waitFor();
  }));

  /** Segura na rede o que o app pedir ao caminho, até a função devolvida ser chamada. */
  async function segurar(pagina, caminho) {
    let soltar;
    const solto = new Promise((pronto) => (soltar = pronto));
    await pagina.route(caminho, async (rota) => (await solto, rota.continue()));
    return async () => {
      const resposta = pagina.waitForResponse(caminho);
      soltar();
      await resposta;
      await pagina.unroute(caminho);
    };
  }

  /** Põe os títulos na lista e num tópico, e fica na tela inicial. */
  async function comTopico(c, topico, ...titulos) {
    const { pagina, botao } = c;
    await porNaLista(c, ...titulos);
    await botao("Novo tópico").click();
    await botao(topico).click();
    const linhas = pagina.getByRole("dialog", { name: /^Pôr em / });
    for (const titulo of titulos) await botao(new RegExp(`^${titulo}`), linhas).click();
    await botao("Pronto").click();
    await tudoSalvo(pagina);
  }
  const comLinks = async (pagina) => {
    await pagina.evaluate((chave) => fetch("/api/links/chave", { method: "PUT", body: JSON.stringify({ chave }) }), CHAVE_DOS_LINKS);
    await pagina.reload();
  };
  /** A chave do sorteio automático, que é igual no Sortear e na página do tópico. */
  const chaveEm = (lugar) => lugar.getByRole("switch", { name: /^Sorteio automático na TV/ });
  const ligada = async (lugar) => (await chaveEm(lugar).getAttribute("aria-checked")) === "true";
  const doSorteio = (pagina) => pagina.locator("[aria-label=Sorteio]");
  const dasSeries = (pagina) => pagina.getByRole("dialog", { name: "Séries do sorteio automático" });
  /** As linhas de uma das listas da tela das séries do sorteio automático: o título e o que ela diz dele. */
  const linhasDe = (pagina, lista) => dasSeries(pagina).getByRole("list", { name: lista }).getByRole("listitem").allInnerTexts().then((linhas) => linhas.map((l) => l.replace(/\s+/g, " ").trim()));
  /** Liga a chave no Sortear, só com o `topico`, sorteia e toca em Vamos assistir. Devolve a hora do toque. */
  async function comecarNaTv({ pagina, botao, elo, chamada }, topico) {
    const sorteio = doSorteio(pagina);
    await elo("Sortear").click();
    await botao(topico, sorteio).click();
    await chaveEm(sorteio).click();
    await botao("Sortear", sorteio).click();
    await botao("Vamos assistir", sorteio).click();
    const { onde, dados } = await chamada();
    assert.equal(onde, "acompanhar");
    return Number(dados.em);
  }

  /* Decisão do Rafael: README.md, a chave do Sorteio automático na TV. */
  test("a chave do sorteio automático vem desligada, diz o que falta para a TV, e quem entra e por que as outras ficam de fora", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    const [estante, sorteio, tela] = [pagina.locator(".estante"), doSorteio(pagina), dasSeries(pagina)];
    const asSeries = botao("Escolher as séries", sorteio);
    const fechar = async () => {
      await botao("Pronto", tela).click();
      await tela.waitFor({ state: "hidden" });
    };
    const consultas = () => casa.mundo.pedidos.filter((p) => p.includes("series_granularity=episode")).map((p) => p.match(/tv%2F(\d+)/i)[1]).sort();
    await comTopico(c, "Sitcom", "Robô Selvagem", "Dan Da Dan", "O Urso", "Succession", "Dark");
    // A da página do tópico e a do Sortear são a mesma.
    await botao("Sitcom 5").click();
    assert.equal(await ligada(estante), false);
    await c.fiscalizar("a página do tópico, com a chave do sorteio automático");
    await chaveEm(estante).click();
    assert.equal(await ligada(estante), true);
    await pagina.evaluate(() => (Math.random = () => 0));
    await botao("Sortear", estante).click();
    await sorteio.getByText("Quem abre os episódios na TV é o ajudante, um aplicativo pequeno para o celular, e ele ainda não está ligado.").waitFor();
    await botao("Sortear outro", sorteio).waitFor();
    assert.deepEqual([await ligada(sorteio), await asSeries.count()], [true, 0]);
    await c.fiscalizar("a chave ligada sem o ajudante, no que saiu");
    await botao("Tudo", sorteio).click();
    await sorteio.getByText("4 títulos no sorteio").waitFor();
    await c.fiscalizar("a chave ligada sem o ajudante");

    await elo("Ligar o ajudante", sorteio).click();
    await botao("Ligar o ajudante").click();
    const ajudante = await ajudanteDeMentira(casa, (await c.chamada()).dados.convite);
    await ajudante.olhar(Date.now(), 0, 0, A_LG, null);
    await voltarDepoisDe(pagina, 0);
    await pagina.getByText("Xiaomi 14T (este celular)").waitFor();
    await botao("Voltar").click();
    await sorteio.getByText("Só a Google TV e o Fire TV deixam o celular abrir um episódio neles, e o ajudante ainda não conhece a sua. Com ela ligada e o celular no mesmo Wi-Fi, abra o ajudante e toque em Pôr outra TV.").waitFor();
    await c.fiscalizar("a chave ligada com o ajudante de outra TV");
    await botao("Abrir o ajudante", sorteio).click();
    assert.equal((await c.chamada()).onde, "ligar");
    // Ela põe a Fire TV no ajudante e volta. Quem abre nela é a versão nova dele: atualizado, a tela que estava aberta já deixa.
    const daFire = [{ tv: "da sala", tipo: "fire" }];
    await ajudante.escolher(daFire, 9);
    await voltarDepoisDe(pagina, 0);
    await sorteio.getByText("Quem abre os episódios no seu Fire TV é a versão nova do ajudante. Abra o ajudante: ele se atualiza sozinho.").waitFor();
    assert.equal(await asSeries.count(), 0);
    await c.fiscalizar("a chave ligada com o ajudante velho");
    await ajudante.escolher(daFire, 10);
    await voltarDepoisDe(pagina, 0);
    await sorteio.getByText("Toque em Sortear e depois em Vamos assistir: dali em diante, a TV segue sozinha.").waitFor();
    assert.equal(await sorteio.getByText("Quem abre os episódios").count(), 0);
    await sorteio.getByText("3 séries no sorteio").waitFor();
    assert.deepEqual(await sorteio.getByLabel("Tipo").locator("option").allInnerTexts(), ["Séries"]);
    assert.deepEqual(await sorteio.getByLabel("Onde ver").locator("option").allInnerTexts(), ["Só nos meus streamings"]);
    await c.fiscalizar("a chave ligada");

    // Sem a chave dos links, ninguém sabe o endereço dos episódios.
    const SEM_LINKS = "Falta a chave dos links diretos, que é quem diz o endereço dos episódios.";
    await botao("Sortear", sorteio).click();
    await sorteio.getByText(SEM_LINKS).waitFor();
    await elo("Abrir os ajustes", sorteio).waitFor();
    await c.fiscalizar("a chave ligada sem a dos links");
    await asSeries.click();
    await tela.getByText("Nenhuma destas séries pode passar agora.").waitFor();
    assert.deepEqual(await linhasDe(pagina, "Ficam de fora"), [`Dan Da Dan ${SEM_LINKS}`, "O Urso Está no Disney+, que você não acendeu nos seus streamings.", `Succession ${SEM_LINKS}`, `Dark ${SEM_LINKS}`]);
    await c.fiscalizar("o sorteio automático sem ninguém");
    await fechar();

    // O app que abre de novo vem com ela desligada.
    await comLinks(pagina);
    await elo("Sortear").click();
    await sorteio.getByText("4 títulos no sorteio").waitFor();
    assert.equal(await ligada(sorteio), false);
    await chaveEm(sorteio).click();
    await asSeries.click();
    await tela.getByText("Não achei T1 E1 nos seus streamings.").waitFor();
    assert.deepEqual(await linhasDe(pagina, "Entram no sorteio"), ["Succession A partir do T1 E1 · HBO Max", "Dark A partir do T1 E1 · Netflix"]);
    assert.deepEqual(await linhasDe(pagina, "Ficam de fora"), ["Dan Da Dan Não achei T1 E1 nos seus streamings.", "O Urso Está no Disney+, que você não acendeu nos seus streamings."]);
    await tela.getByText("1 filme: o sorteio automático é só de episódios.").waitFor();
    await elo("Abrir os ajustes", tela).waitFor();
    await tela.getByText("Quando um episódio acaba na TV, sorteio outra série da sua lista e abro o dela sozinho, no streaming em que ela estiver. Cada uma continua de onde você parou.").waitFor();
    assert.deepEqual(consultas(), ["240411", "70523", "76331"], "a cota não se gasta com o que não pode entrar");
    await c.fiscalizar("as séries do sorteio automático");
    // A que ela apaga, ou que não pode passar, sai do sorteio.
    await botao(/^Dark/, tela).click();
    await fechar();
    await sorteio.getByText("1 série no sorteio").waitFor();
    await asSeries.click();
    await botao(/^Succession/, tela).click();
    await fechar();
    await sorteio.getByText("Nenhuma série para a TV passar").waitFor();
    assert.equal(await botao("Sortear", sorteio).count(), 0);
    await c.fiscalizar("a chave ligada sem série nenhuma");
    await botao("Desligar", sorteio).click();
    await sorteio.getByText("4 títulos no sorteio").waitFor();
    assert.equal(await ligada(sorteio), false);
    await chaveEm(sorteio).click();
    await sorteio.getByText("3 séries no sorteio").waitFor();
  }, { tela: [360, 640] }));

  /* Decisões do Rafael: README.md, o Sorteio automático na TV e o episódio aleatório. */
  test("com a chave ligada, a TV começa pela série que saiu e segue sozinha com outra; desligada no meio, o episódio dela segue contando", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    const [sorteio, tela] = [doSorteio(pagina), dasSeries(pagina)];
    const seguinte = sorteio.getByText("Quando acabar, a TV segue sozinha com outra série.");
    await comTopico(c, "Sitcom", "Duna", "Dark", "Succession");
    await comLinks(pagina);
    const ajudante = await ligar(c, casa);
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    await voltarDepoisDe(pagina, 0);
    await elo("Sortear").click();
    // Os filtros do Sortear valem para ela também.
    await filtrarSorteio(c, { Tipo: "Filmes" });
    assert.equal(await chaveEm(sorteio).count(), 0, "filme não tem episódio atrás do outro");
    await filtrarSorteio(c, { Tipo: "Filme e série" });
    // A sorte tira o primeiro que entrou na lista: o filme. Por ele a TV não começa, e a chave volta ao começo do sorteio.
    await pagina.evaluate(() => (Math.random = () => 0));
    await botao("Sitcom", sorteio).click();
    await botao("Sortear", sorteio).click();
    await botao("Vamos assistir", sorteio).waitFor();
    assert.match(await c.letreiro(), /Duna/i);
    await chaveEm(sorteio).click();
    await sorteio.getByText("2 séries no sorteio").waitFor();
    assert.equal(await botao("Vamos assistir", sorteio).count(), 0);
    await filtrarSorteio(c, { "Ano de lançamento": "2018" });
    await sorteio.getByText("1 série no sorteio").waitFor();
    await filtrarSorteio(c, { "Ano de lançamento": "Qualquer ano" });
    assert.ok(await ligada(sorteio));

    await botao("Sortear", sorteio).click();
    await sorteio.getByText("Comece pelo T1 E1, “Piloto”.").waitFor();
    await seguinte.waitFor();
    assert.match(await c.letreiro(), /Dark/i);
    assert.equal(await chaveEm(sorteio).count(), 1, "a de baixo vem para junto do que saiu");
    await c.fiscalizar("o que saiu, com a chave ligada");
    // Com o que saiu na tela, ela muda de ideia à vontade.
    await chaveEm(sorteio).click();
    await seguinte.waitFor({ state: "hidden" });
    assert.match(await c.letreiro(), /Dark/i);
    await c.fiscalizar("o que saiu, com a chave desligada");
    await chaveEm(sorteio).click();
    await seguinte.waitFor();
    await botao("Escolher as séries", sorteio).click();
    await tela.getByText("Começo por Dark. Quando o episódio acaba, sorteio outra série de Sitcom e abro o dela sozinho").waitFor();
    await tela.getByText("A partir do T1 E1 · HBO Max").waitFor();
    assert.deepEqual(await linhasDe(pagina, "Entram no sorteio"), ["Dark Começo pelo T1 E1 · Netflix", "Succession A partir do T1 E1 · HBO Max"]);
    assert.equal(await botao(/^Dark/, tela).count(), 0, "a que saiu não se apaga");
    await botao("Pronto", tela).click();
    // De volta ao começo do sorteio, nenhuma está na frente.
    await filtrarSorteio(c, { Duração: "Até 1h40" });
    await sorteio.getByText("2 séries no sorteio").waitFor();
    await botao("Escolher as séries", sorteio).click();
    await tela.getByText("Quando um episódio acaba na TV, sorteio outra série de Sitcom").waitFor();
    await botao("Pronto", tela).click();
    await filtrarSorteio(c, { Duração: "Qualquer duração" });
    for (let vez = 0; vez < 2; vez++) {
      await botao(vez ? "Sortear outro" : "Sortear", sorteio).click();
      await seguinte.waitFor();
    }
    assert.match(await c.letreiro(), /Dark/i);
    // A sorte agora tiraria a outra: quem manda é a que já saiu.
    await pagina.evaluate(() => (Math.random = () => 0.999));
    const [pedido] = await Promise.all([pagina.waitForRequest("**/api/mistura"), botao("Vamos assistir", sorteio).click()]);
    const { topico, fila } = pedido.postDataJSON();
    assert.deepEqual([topico, fila.slice(0, 4).map((e) => e.nome)], ["Sitcom", ["Dark T1 E1", "Succession T1 E1", "Dark T1 E2", "Succession T1 E2"]]);

    const daTv = sorteio.locator(".novidades").first();
    await daTv.getByText("Sorteio automático de Sitcom. Procurando a sua TV…").waitFor();
    assert.equal(await daTv.getByText("Dark").count(), 0, "até começar, ninguém diz que um episódio está na TV");
    assert.deepEqual([await ligada(sorteio), await botao("Vamos assistir", sorteio).count(), await seguinte.count()], [true, 0, 0]);
    assert.equal(await sorteio.locator(".contando").count(), 0, "como a TV vai se diz uma vez só, no alto");
    await c.fiscalizar("o Sortear com a TV começando");
    const em = Number((await c.chamada()).dados.em);
    assert.equal((await ajudante.olhar(em, 0, 0, NO_INICIO, em)).abrirNaTv.link, fila[0].video);
    await ajudante.olhar(em, 1, 2, (m) => ({ ...NA_NETFLIX, tocando: true, titulo: "Dark", posicao: m * UM_MINUTO, duracao: 50 * UM_MINUTO }), em);
    await voltarDepoisDe(pagina, 2);
    await daTv.getByText(/^Na TV: Dark T1\sE1\. \d min de \d+ min\. Depois: Succession T1\sE1\.$/).waitFor();
    // O que passa é do tópico: na lista inteira, ela está desligada.
    await botao("Tudo", sorteio).click();
    await daTv.waitFor({ state: "hidden" });
    assert.equal(await ligada(sorteio), false);
    await botao("Sitcom", sorteio).click();
    await daTv.waitFor();
    assert.equal(await ligada(sorteio), true);
    await c.fiscalizar("o Sortear com a TV passando");

    // Desligada, a TV acaba este, e o app segue contando.
    await Promise.all([pagina.waitForResponse("**/api/mistura"), chaveEm(sorteio).click()]);
    await pagina.getByText("Desliguei. O episódio que está na TV segue contando até o fim.").waitFor();
    assert.equal(await ligada(sorteio), false);
    const noFim = (m) => (m < 52 ? { ...NA_NETFLIX, tocando: true, titulo: "Dark", posicao: Math.min(m, 49.99) * UM_MINUTO, duracao: 50 * UM_MINUTO } : NO_INICIO);
    const { avisos, abrirNaTv } = await ajudante.olhar(em, 3, 54, noFim, em);
    assert.deepEqual([avisos.map((a) => a.titulo), abrirNaTv], [["Dark T1 E1 visto"], null]);
    await voltarDepoisDe(pagina, 55);
    await sorteio.getByText("3 títulos em Sitcom").waitFor();
    assert.deepEqual([await daTv.isHidden(), await ligada(sorteio)], [true, false]);
  }, { tela: [360, 640] }));

  /* Decisões do Rafael: README.md, o Vamos assistir. */
  test("do que saiu no Sortear, ela só escolhe: o Vamos assistir põe na TV e conta; o Sortear outro e o Abrir no celular desistem da TV", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    const sorteio = pagina.locator("[aria-label=Sorteio]");
    const [vamos, outro] = [botao("Vamos assistir", sorteio), botao("Sortear outro", sorteio)];
    const diz = (frase) => sorteio.locator(".contando").getByText(frase, { exact: true }).waitFor();
    const tocar = async () => {
      await vamos.click();
      return Number((await c.chamada()).dados.em);
    };
    await porNaLista(c, "Dark", "Succession");
    await comLinks(pagina);
    const ajudante = await ligar(c, casa);
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    await voltarDepoisDe(pagina, 0);
    await pagina.evaluate(() => (Math.random = () => 0));
    await elo("Sortear").click();
    await botao("Sortear", sorteio).click();
    await sorteio.getByText("Comece pelo T1 E1, “Piloto”.").waitFor();
    assert.match(await c.letreiro(), /Dark/i);
    // Os dois lado a lado, do mesmo tamanho, e o resto menor embaixo.
    const caixas = await Promise.all([vamos, outro, elo("Abrir no celular", sorteio)].map((el) => el.boundingBox()));
    const [doVamos, doOutro, doAbrir] = caixas.map(({ y, width, height }) => [y, width, height].map(Math.round));
    assert.deepEqual(doVamos, doOutro);
    assert.ok(doAbrir[0] > doVamos[0] + doVamos[2] && doAbrir[2] < doVamos[2]);
    await c.fiscalizar("a escolha do que saiu");

    // A TV abre, conta e marca, sem mais nenhum toque dela.
    let em = await tocar();
    await diz("Procurando a sua TV…");
    await c.temOEndereco();
    assert.equal((await ajudante.olhar(em, 0, 0, NO_INICIO)).abrirNaTv.link, "https://www.netflix.com/watch/70523101");
    await voltarDepoisDe(pagina, 0);
    await diz("da sala está abrindo o T1 E1 na Netflix.");
    assert.equal(await botao("É outro episódio", sorteio).count(), 0, "ainda não há outro para ser");
    await c.fiscalizar("o que saiu, a caminho da TV");
    // Ela preferiu outro antes de começar: a TV não recebe mais nada, e ele não conta.
    const desistiu = () => pagina.waitForResponse((r) => r.url().endsWith("/api/vendo") && r.request().postDataJSON()?.t === null);
    await Promise.all([desistiu(), outro.click()]);
    await sorteio.getByText("Comece pelo T1 E1, “Episódio 1”.").or(sorteio.getByText("Comece pelo T1 E1, “Piloto”.")).first().waitFor();
    await vamos.waitFor();
    assert.match(await c.letreiro(), /Succession/i);
    assert.equal((await ajudante.olhar(em, 1, 1, NO_INICIO)).fixo, null);

    // O que ela já está vendo segue contando enquanto ela sorteia outro.
    em = await tocar();
    await c.temOEndereco(2);
    assert.equal((await ajudante.olhar(em, 0, 0, NO_INICIO)).abrirNaTv.link, "https://play.hbomax.com/video/watch/76331101");
    await ajudante.olhar(em, 1, 3, passando("Succession", 60));
    await voltarDepoisDe(pagina, 3);
    await diz(/^T1\u00a0E1: \d min de .*\. Marco sozinho quando acabar\.$/);
    await outro.click();
    await vamos.waitFor();
    assert.match(await c.letreiro(), /Dark/i);
    assert.equal((await ajudante.olhar(em, 4, 4, passando("Succession", 60))).fixo.titulo, "Succession T1 E1 na TV");

    // Quem abriu no celular não vê na TV.
    em = await tocar();
    await c.contexto.route(/^https:\/\/www\.netflix\.com\//, (rota) => rota.fulfill({ contentType: "text/html", body: "" }));
    const [janela] = await Promise.all([c.contexto.waitForEvent("page"), desistiu(), elo("Abrir no celular", sorteio).click()]);
    await janela.close();
    await sorteio.locator(".contando").getByText("Quando você voltar, o app pergunta").waitFor();
    assert.equal((await ajudante.olhar(em, 1, 1, NO_INICIO)).fixo, null);
  }, { tela: [360, 740] }));

  test("a série que não pode passar sozinha não sai com a chave ligada; ligada depois, a tela diz por quê, e o Vamos assistir abre só ela", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    const sorteio = doSorteio(pagina);
    const naoEntra = sorteio.getByText("Ela não entra no sorteio automático");
    await comTopico(c, "Desenho", "Rick and Morty");
    await porNaLista(c, "Dark");
    await comLinks(pagina);
    const ajudante = await ligar(c, casa);
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    await voltarDepoisDe(pagina, 0);
    await pagina.evaluate(() => (Math.random = () => 0));
    await elo("Sortear").click();
    await botao("Sortear", sorteio).click();
    await botao("Vamos assistir", sorteio).waitFor();
    assert.match(await c.letreiro(), /Rick and Morty/i);
    const chegar = await segurar(pagina, /links\/tv\/\d+\/episodios/);
    await chaveEm(sorteio).click();
    await pagina.waitForTimeout(200);
    assert.ok(await botao("Vamos assistir", sorteio).isDisabled(), "ainda não se sabe o que ele faria");
    await chegar();
    await naoEntra.waitFor();
    assert.ok(await botao("Vamos assistir", sorteio).isEnabled());
    assert.equal(comEspacos(await naoEntra.textContent()), "Ela não entra no sorteio automático: não achei T1 E1 nos seus streamings. O Vamos assistir abre só ela.");
    await c.fiscalizar("a que saiu e não entra no sorteio automático");

    await botao("Vamos assistir", sorteio).click();
    const em = Number((await c.chamada()).dados.em);
    await c.temOEndereco();
    assert.match((await ajudante.olhar(em, 0, 0, NO_INICIO)).abrirNaTv.link, /^https:\/\/play\.hbomax\.com\/show\//);
    await voltarDepoisDe(pagina, 0);
    await sorteio.locator(".contando").getByText("da sala está abrindo a página da série na HBO Max. Dê o play no T1 E1: eu conto e marco sozinho.").waitFor();

    await botao("Sortear outro", sorteio).click();
    await sorteio.getByText("Quando acabar, a TV segue sozinha com outra série.").waitFor();
    assert.match(await c.letreiro(), /Dark/i);
    await botao("Sortear outro", sorteio).click();
    await sorteio.getByText("Quando acabar, a TV segue sozinha com outra série.").waitFor();
    assert.match(await c.letreiro(), /Dark/i, "é a única que a TV pode passar");

    // Perguntando às do tópico se abrem na TV, não sobra nenhuma.
    await botao("Desenho", sorteio).click();
    await sorteio.getByText("1 série no sorteio").waitFor();
    await botao("Sortear", sorteio).click();
    await sorteio.getByText("Nenhuma série para a TV passar").waitFor();
    await c.fiscalizar("o sorteio automático sem nenhuma que passe");
    await botao("Ver as séries", sorteio).click();
    assert.deepEqual(await linhasDe(pagina, "Ficam de fora"), ["Rick and Morty Não achei T1 E1 nos seus streamings."]);
    await botao("Pronto", dasSeries(pagina)).click();
    await botao("Desligar", sorteio).click();
    await sorteio.getByText("1 título em Desenho").waitFor();
  }));

  test("o recado da TV nunca é o de antes: quem volta espera a resposta, e o ajudante que não responde ganha um botão", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    const naLista = pagina.getByRole("region", { name: "Minha lista" }).locator(".novidades");
    await porNaLista(c, "Duna");
    const ajudante = await ligar(c, casa);
    await elo(/^Duna,/).click();
    await botao("Vamos assistir").click();
    const em = Number((await c.chamada()).dados.em);
    await voltarDepoisDe(pagina, 0.5);
    await c.contando("O ajudante não respondeu. Toque em Abrir o ajudante, e ele procura a TV na hora.");
    await c.fiscalizar("o ajudante calado, na ficha");
    await botao("Voltar").click();
    await naLista.getByText("Duna. O ajudante não respondeu.").waitFor();
    await c.fiscalizar("o ajudante calado, na lista");
    await botao("Abrir o ajudante", naLista).click();
    assert.equal((await c.chamada()).onde, "ligar");

    await ajudante.olhar(em, 1, 3, NA_HBO);
    await voltarDepoisDe(pagina, 2);
    await naLista.getByText(/^Na TV: Duna\. \d min de 2h35\. Marco sozinho pelo relógio: /).waitFor();
    // Ela deixou o app de lado, e a TV foi desligada nesse meio-tempo.
    await ajudante.olhar(em, 4, 5, DESLIGADA);
    const chegar = await segurar(pagina, "**/api/ajudante*");
    await voltarDepoisDe(pagina, 5);
    await naLista.getByText("Duna. Vendo como está a TV…").waitFor();
    assert.equal(await naLista.getByText("Na TV:").count(), 0);
    await chegar();
    await naLista.getByText("Duna. TV desligada. Você parou em").waitFor();
    // Sem internet, fica o que se sabia.
    casa.mundo.fora = true;
    await voltarDepoisDe(pagina, 5);
    await naLista.getByText("Duna. TV desligada. Você parou em").waitFor();
    casa.mundo.fora = false;
  }, { tela: [360, 740] }));

  test("com as duas chaves ligadas, a TV começa pelo episódio que saiu, e os outros também vão ao acaso", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    const [sorteio, tela] = [doSorteio(pagina), dasSeries(pagina)];
    await comTopico(c, "Sitcom", "Dark", "Succession");
    await comLinks(pagina);
    const ajudante = await ligar(c, casa);
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    await voltarDepoisDe(pagina, 0);
    await elo("Sortear").click();
    await botao("Sitcom", sorteio).click();
    await chaveEm(sorteio).click();
    await sorteio.getByRole("switch", { name: /^Episódio aleatório/ }).click();
    assert.ok(await ligada(sorteio), "uma não desliga a outra");
    // A sorte tira a última que entrou na lista, e dela o último episódio que a pessoa ainda não viu.
    await pagina.evaluate(() => (Math.random = () => 0.999));
    await botao("Sortear", sorteio).click();
    await sorteio.getByText("“O Fim da Linha”, sorteado fora da ordem.").waitFor();
    await sorteio.getByText("Quando acabar, a TV segue sozinha com outra série.").waitFor();
    assert.match(await c.letreiro(), /Succession\s+T4 E9/i);
    await c.fiscalizar("o episódio aleatório, com o sorteio automático");
    await botao("Escolher as séries", sorteio).click();
    await tela.getByText("27 episódios por ver · Netflix").waitFor();
    assert.deepEqual(await linhasDe(pagina, "Entram no sorteio"), ["Succession Começo pelo T4 E9 · HBO Max", "Dark 27 episódios por ver · Netflix"]);
    assert.equal(await tela.getByText("Cada uma continua de onde você parou.").count(), 0);
    await botao("Pronto", tela).click();
    await pagina.evaluate(() => (Math.random = () => 0));
    const [pedido] = await Promise.all([pagina.waitForRequest("**/api/mistura"), botao("Vamos assistir", sorteio).click()]);
    const { topico, fila } = pedido.postDataJSON();
    assert.deepEqual([topico, fila[0].nome, fila[0].solto, fila[1].id], ["Sitcom", "Succession T4 E9", true, "serie-70523"]);
    assert.ok(fila.length > 10 && fila.filter((e) => !e.solto).length <= 2, "só o próximo de cada uma não é solto");
    assert.equal(new Set(fila.map((e) => e.nome)).size, fila.length, "nenhum se repete");
    const em = Number((await c.chamada()).dados.em);
    assert.equal((await ajudante.olhar(em, 0, 0, NO_INICIO, em)).abrirNaTv.link, fila[0].video);
  }));

  test("o sorteio automático passa sozinho de um episódio ao outro na TV, e pelo app a pessoa pula, volta a ele e para", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    const estante = pagina.locator(".estante");
    const naEstante = estante.locator(".novidades");
    const diz = (frase) => naEstante.getByText(frase).waitFor();
    await comTopico(c, "Sitcom", "Dark", "Succession");
    await comLinks(pagina);
    const ajudante = await ligar(c, casa);
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    // A TV conta horas que já passaram, para o servidor, que segue o relógio de verdade.
    await voltarDepoisDe(pagina, -120);
    // O sorteio tira a primeira que entrou na lista, e depois uma e outra.
    await pagina.evaluate(() => (Math.random = () => 0));
    const em = await comecarNaTv(c, "Sitcom");
    await elo("Minha lista").click();
    await botao("Sitcom 2").click();
    // Até a TV começar, ninguém diz que um episódio está nela.
    await diz(/^Sorteio automático de Sitcom\. Procurando a sua TV…$/);
    assert.equal(await naEstante.getByText("1 de ").count(), 0);
    assert.equal(await ligada(estante), true);
    await c.fiscalizar("a página do tópico, com o sorteio automático começando");

    /** O que o ajudante recebe, a cada olhada, para abrir na TV. */
    const abriu = async (minuto, tv, sessao = em) => (await ajudante.olhar(em, minuto, minuto, tv, sessao)).abrirNaTv?.link ?? null;
    assert.equal(await abriu(0, NO_INICIO), "https://www.netflix.com/watch/70523101");
    await voltarDepoisDe(pagina, 0);
    await diz(/^Dark T1\u00a0E1\. Abrindo na Netflix\.$/);
    await diz("Sorteio automático de Sitcom: 1 de ");
    const dark = (posicao) => ({ ...NA_NETFLIX, tocando: true, titulo: "Dark", posicao: posicao * UM_MINUTO, duracao: 50 * UM_MINUTO });
    assert.equal(await abriu(1, dark(1)), null);
    assert.equal(await abriu(30, dark(30)), null);
    await voltarDepoisDe(pagina, 30);
    await diz(/^Na TV: Dark T1\u00a0E1\. \d+ min de .*\. Depois: Succession T1\u00a0E1\.$/);

    // Acabou: o seguinte abre sem ninguém tocar em nada, e o que passou já está visto na lista.
    const succession = (posicao) => ({ ...NA_HBO, tocando: true, titulo: "Succession", posicao: posicao * UM_MINUTO, duracao: 60 * UM_MINUTO });
    assert.equal(await abriu(50, dark(49.99)), "https://play.hbomax.com/video/watch/76331101");
    assert.equal(await abriu(52, succession(0.5)), null);
    await voltarDepoisDe(pagina, 22);
    await diz("Na TV: Succession T1 E1. Começou agora. Depois: Dark T1 E2.");
    await diz("Sorteio automático de Sitcom: 2 de ");
    await c.fiscalizar("a página do tópico, com o sorteio automático na TV");

    // O recado que não mudou não se refaz: o botão não some debaixo do dedo.
    await botao("Pular", naEstante).evaluate((el) => (el.id = "o-mesmo"));
    await Promise.all([pagina.waitForResponse("**/api/ajudante*"), voltarDepoisDe(pagina, 0)]);
    await pagina.waitForTimeout(100);
    assert.equal(await botao("Pular", naEstante).getAttribute("id"), "o-mesmo");
    // Pular abre o seguinte na hora, e dois toques não pulam dois.
    await botao("Pular", naEstante).dblclick();
    const pulou = Number((await c.chamada()).dados.em);
    await diz(/^Dark T1\u00a0E2\. Abrindo na Netflix\.$/);
    assert.equal((await ajudante.olhar(pulou, 0, 0, succession(2))).abrirNaTv.link, "https://www.netflix.com/watch/70523102");
    await ajudante.olhar(pulou, 1, 1, dark(1));
    await ajudante.olhar(pulou, 10, 10, dark(10));
    // A pessoa foi ver outra coisa: o sorteio espera ela, sem tomar a TV.
    for (const m of [12, 15]) assert.equal((await ajudante.olhar(pulou, m, m, NO_INICIO)).abrirNaTv, null);
    await voltarDepoisDe(pagina, 15);
    await diz(/^Dark T1\u00a0E2\. Parei em 1\d min, porque a TV saiu do episódio\. Toque em Continuar para voltar a ele\.$/);
    await botao("Continuar", naEstante).click();
    const continuou = Number((await c.chamada()).dados.em);
    await botao("Pular", naEstante).waitFor();
    assert.equal((await ajudante.olhar(continuou, 0, 0, NO_INICIO)).abrirNaTv.link, "https://www.netflix.com/watch/70523102");
    await ajudante.olhar(continuou, 1, 1, dark(11));

    // A inicial e a ficha dizem o mesmo, e de qualquer uma se para o sorteio.
    await voltarDepoisDe(pagina, 1);
    await diz(/^Na TV: Dark T1\u00a0E2\. 1\d min de /);
    await botao("Voltar").click();
    const naInicial = pagina.getByRole("region", { name: "Minha lista" }).locator(".novidades");
    await naInicial.getByText(/^Sorteio automático de Sitcom: 3 de \d+\.$/).waitFor();
    await c.fiscalizar("a tela inicial com o sorteio automático na TV");
    await elo("Dark T1 E2", naInicial).click();
    await daVez(pagina, "Você viu 1 de ");
    await c.fiscalizar("a ficha com o sorteio automático na TV");
    // O app ainda não soube que a TV já passou ao seguinte: é ele que segue contando, e depois dele não entra outro.
    assert.equal((await ajudante.olhar(continuou, 2, 2, dark(49.99))).abrirNaTv.link, "https://play.hbomax.com/video/watch/76331102");
    const ficha = pagina.locator("#ficha");
    const chegou = await segurar(pagina, "**/api/mistura");
    await botao("Parar o sorteio", ficha).click();
    await botao("Cancelar", ficha).waitFor();
    await chegou();
    const { fixo } = await ajudante.olhar(continuou, 4, 4, succession(1));
    assert.deepEqual([fixo.titulo, fixo.botoes], ["Succession T1 E2 na TV", [["Parar", "parar"]]]);
    await voltarDepoisDe(pagina, 4);
    await botao("Voltar", ficha).click();
    await naInicial.getByText(/^Na TV: Succession T1\sE2\. /).waitFor();
    assert.equal(await naInicial.getByText("Sorteio automático").count(), 0);
    await botao("Sitcom 2").click();
    assert.equal(await ligada(estante), false);
  }));

  test("com a TV que não conta se está em pausa, a tela não promete passar sozinha: diz o que fazer, e o Próximo passa", () => noCelular(async (c, casa) => {
    const { pagina, botao } = c;
    const daTv = doSorteio(pagina).locator(".novidades").first();
    await comTopico(c, "Sitcom", "Dark", "Succession");
    await comLinks(pagina);
    const ajudante = await ligar(c, casa);
    await ajudante.olhar(Date.now(), 0, 0, CALADA, null);
    await voltarDepoisDe(pagina, -120);
    await pagina.evaluate(() => (Math.random = () => 0));
    const em = await comecarNaTv(c, "Sitcom");
    await daTv.getByText("Procurando a sua TV…").waitFor();
    assert.ok((await ajudante.olhar(em, 0, 0, CALADA)).abrirNaTv.link);
    await ajudante.olhar(em, 1, 30, CALADA);
    await voltarDepoisDe(pagina, 30);
    await daTv.getByText(/^Na TV: \S+ T1\sE1\. \d+ min de .*, pelo relógio\. Quando acabar, toque em Próximo, e eu abro \S+ T1\sE1\. Esta TV não me conta quando acaba, nem se está em pausa\.$/).waitFor();
    await c.fiscalizar("o Sortear, com a TV que não conta se está em pausa");
    await botao("Próximo", daTv).click();
    const passou = Number((await c.chamada()).dados.em);
    // O servidor já sabe do toque.
    await daTv.getByText(/^\S+ T1\sE1\. Abrindo n[ao] /).waitFor();
    assert.ok((await ajudante.olhar(passou, 0, 0, CALADA)).abrirNaTv.link);
    await botao("Parar o sorteio", daTv).click();
  }));

  test("o sorteio automático que não chegou ao servidor avisa e deixa a chave ligada; o Parar, o Sortear outro e o Abrir no celular desistem do que não começou", () => noCelular(async (c, casa) => {
    const { pagina, botao } = c;
    const sorteio = doSorteio(pagina);
    const daTv = sorteio.locator(".novidades").first();
    const vamos = botao("Vamos assistir", sorteio);
    const passa = daTv.getByText("Sorteio automático de Sitcom.");
    await comTopico(c, "Sitcom", "Dark", "Succession");
    await comLinks(pagina);
    const ajudante = await ligar(c, casa);
    // Ele olha duas TVs, e basta uma que abra o episódio.
    await ajudante.olhar(Date.now(), 0, 0, [A_LG, NO_INICIO], null);
    await voltarDepoisDe(pagina, -120);
    await pagina.evaluate(() => (Math.random = () => 0));
    await c.elo("Sortear").click();
    await botao("Sitcom", sorteio).click();
    await chaveEm(sorteio).click();
    await botao("Sortear", sorteio).click();
    await sorteio.getByText("Quando acabar, a TV segue sozinha com outra série.").waitFor();
    // As séries da fila já foram perguntadas: sem internet no toque, só o servidor é que não soube.
    await pagina.waitForFunction(() => performance.getEntriesByType("resource").filter(({ name }) => /links\/tv\/\d+\/episodios/.test(name)).length >= 2);
    casa.mundo.fora = true;
    await vamos.click();
    await pagina.getByText("Sem internet").first().waitFor();
    await passa.waitFor({ state: "hidden" });
    await c.chamada();
    assert.ok(await ligada(sorteio));
    casa.mundo.fora = false;

    const chegar = await segurar(pagina, "**/api/mistura");
    await vamos.click();
    await daTv.getByText("Sorteio automático de Sitcom. Chamando o ajudante…").waitFor();
    assert.ok(await botao("Pular", daTv).isDisabled(), "ainda não há o que pular");
    let em = Number((await c.chamada()).dados.em);
    await chegar();
    await daTv.getByText("Sorteio automático de Sitcom. Procurando a sua TV…").waitFor();
    assert.ok(await botao("Pular", daTv).isEnabled());
    // Ela preferiu outro antes de a TV começar: a chave continua valendo para ele.
    await botao("Sortear outro", sorteio).click();
    await sorteio.getByText("Quando acabar, a TV segue sozinha com outra série.").waitFor();
    assert.match(await c.letreiro(), /Succession/i);
    assert.equal(await passa.count(), 0);
    assert.equal((await ajudante.olhar(em, 0, 0, NO_INICIO)).abrirNaTv, null);

    await vamos.click();
    em = Number((await c.chamada()).dados.em);
    await daTv.getByText("Sorteio automático de Sitcom. Procurando a sua TV…").waitFor();
    await Promise.all([pagina.waitForResponse("**/api/mistura"), botao("Parar o sorteio", daTv).click()]);
    await vamos.waitFor();
    assert.equal(await ligada(sorteio), false);
    assert.equal(await pagina.getByText("Desliguei.").count(), 0, "não havia episódio na TV");
    assert.equal((await ajudante.olhar(em, 0, 0, NO_INICIO)).abrirNaTv, null);

    // Quem abre no celular não vê na TV, nem o que viria depois.
    await chaveEm(sorteio).click();
    await sorteio.getByText("Quando acabar, a TV segue sozinha com outra série.").waitFor();
    await vamos.click();
    em = Number((await c.chamada()).dados.em);
    await daTv.getByText("Sorteio automático de Sitcom. Procurando a sua TV…").waitFor();
    await c.contexto.route(/^https:\/\/play\.hbomax\.com\//, (rota) => rota.fulfill({ contentType: "text/html", body: "" }));
    const [janela] = await Promise.all([c.contexto.waitForEvent("page"), pagina.waitForResponse("**/api/vendo"), c.elo("Abrir no celular", sorteio).click()]);
    await janela.close();
    await daTv.waitFor({ state: "hidden" });
    assert.equal((await ajudante.olhar(em, 0, 0, NO_INICIO)).abrirNaTv, null);
  }));

  test("o sorteio automático é só de séries por ver, e toma o lugar do que a pessoa via", () => noCelular(async (c, casa) => {
    const { pagina, botao, elo } = c;
    const [estante, sorteio] = [pagina.locator(".estante"), doSorteio(pagina)];
    const ficha = pagina.locator("#ficha");
    await comTopico(c, "Sitcom", "Duna", "Robô Selvagem");
    await comLinks(pagina);
    const ajudante = await ligar(c, casa);
    await ajudante.olhar(Date.now(), 0, 0, NO_INICIO, null);
    await botao("Sitcom 2").click();
    await botao("Pôr títulos").waitFor();
    assert.equal(await chaveEm(estante).count(), 0, "nos filmes, não há episódio atrás do outro");
    await elo(/^Duna,/, estante).click();
    await botao("Já vi", ficha).click();
    await botao("Voltar", ficha).click();
    await botao("Voltar", estante).click();
    await porNaLista(c, "Dark");
    await botao("Sitcom 2").click();
    await botao("Pôr títulos").click();
    await botao(/^Dark/, pagina.getByRole("dialog")).click();
    await botao("Pronto").click();

    // O que está na TV sem ser deste sorteio não liga a chave dele, nem aparece aqui.
    await elo(/^Dark,/, estante).click();
    await botao("Vamos assistir", ficha).click();
    await c.chamada();
    await ficha.getByText("Procurando a sua TV…").waitFor();
    await botao("Voltar", ficha).click();
    assert.equal(await ligada(estante), false);
    assert.equal(await estante.getByText("Na TV:").count(), 0);
    await chaveEm(estante).click();
    await botao("Sortear", estante).click();
    await sorteio.getByText("Comece pelo T1 E1").waitFor();
    await botao("Escolher as séries", sorteio).click();
    await pagina.getByText("1 filme: o sorteio automático é só de episódios.").waitFor();
    assert.deepEqual(await linhasDe(pagina, "Entram no sorteio"), ["Dark Começo pelo T1 E1 · Netflix"]);
    assert.deepEqual(await linhasDe(pagina, "Ficam de fora"), []);
    await c.fiscalizar("as séries do sorteio automático, com um filme no tópico");
    await botao("Pronto").click();
    // Ela já ia para a TV por conta própria: o Cancelar devolve o Vamos assistir, que agora segue sozinho.
    await botao("Cancelar", sorteio).click();
    await botao("Vamos assistir", sorteio).click();
    await sorteio.getByText("Sorteio automático de Sitcom. Procurando a sua TV…").waitFor();
    // Passou a hora do fim do que ela via, e ninguém pergunta por ele.
    await Promise.all([pagina.waitForResponse("**/api/ajudante*"), voltarDepoisDe(pagina, 60)]);
    await pagina.waitForTimeout(300);
    assert.ok(await pagina.locator("#pergunta").isHidden());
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
