/** Os avisos no celular, dos dois lados: o servidor na hora certa e o celular que mostra e responde, com o app fechado ou não. */

import assert from "node:assert/strict";
import { after, before, beforeEach, describe, test } from "node:test";
import { montar } from "../servidor/index.js";
import { aparelhoDeMentira, conferirAssinatura } from "./avisos_de_mentira.mjs";
import { bancoDeMentira } from "./banco_de_mentira.mjs";
import { abrirCasa } from "./casa.mjs";
import { SENHA, abrirCelular, chromium, daVez, irAoStreaming, oferecerInstalar, porNaLista, primeiraVez, tudoSalvo, voltarDepoisDe } from "./celular.mjs";
import { haDias } from "./tmdb_de_mentira.mjs";

const UM_MINUTO = 60_000;
const APP = "https://app.exemplo.invalid";
/** Oito da noite de Brasília. */
const OITO = Date.parse("2026-12-25T20:00:00-03:00");

describe("no servidor", () => {
  const servidor = montar({});
  let ambiente;
  let celular;
  let dono;
  /** A chave do app, que o celular pede para se inscrever. */
  let chave;
  let chegaram;
  /** O que o serviço de avisos responde; sem nada, aceita. */
  let respostas;

  beforeEach(async (t) => {
    ambiente = { BANCO: bancoDeMentira() };
    celular = aparelhoDeMentira("https://empurra.exemplo.invalid/um");
    chegaram = [];
    respostas = [];
    t.mock.method(console, "error", () => {});
    t.mock.method(globalThis, "fetch", async (endereco, { headers, body }) => {
      const status = respostas.shift() ?? 201;
      if (!status) throw new TypeError("fetch failed");
      if (status === 201) chegaram.push({ endereco, headers, ...celular.abrir(Buffer.from(body)) });
      return new Response(null, { status });
    });
    dono = await entrar();
    ({ chave } = (await dono("GET", "avisos")).dados);
  });

  async function entrar() {
    const pedir = (metodo, caminho, corpo, cookie) =>
      servidor.fetch(new Request(`${APP}/api/${caminho}`, { method: metodo, headers: { "content-type": "application/json", cookie }, body: corpo && JSON.stringify(corpo) }), ambiente);
    const cookie = (await pedir("POST", "comecar", { senha: SENHA })).headers.get("set-cookie").split(";")[0];
    return async (metodo, caminho, corpo) => {
      const resposta = await pedir(metodo, caminho, corpo, cookie);
      return { status: resposta.status, dados: await resposta.json() };
    };
  }

  const relogio = (minutos) => servidor.scheduled({ scheduledTime: OITO + minutos * UM_MINUTO }, ambiente);
  const partes = (...pares) => pares.map(([nome, minutos]) => ({ nome, ate: OITO + minutos * UM_MINUTO }));
  const foiVer = (sessao = {}) => dono("PUT", "avisos", { inscricao: celular.inscricao, sessao: sessao && { em: OITO, id: "filme-438631", nome: "Duna", partes: partes(["", 155]), ...sessao } });
  const responder = (acao, aviso) => dono("POST", "avisos/resposta", { acao, ...aviso.data });
  const office = { id: "serie-2316", nome: "The Office", partes: partes(["T1 E5", 22], ["T1 E6", 44], ["T2 E1", 66], ["T2 E2", 88]) };

  test("no fim do filme, uma pergunta só, cifrada para aquele celular e assinada pelo app", async () => {
    assert.equal((await foiVer({ imagem: "/fundo1.jpg" })).status, 200);
    await relogio(154);
    assert.equal(chegaram.length, 0);
    await relogio(155);
    await relogio(156);
    assert.equal(chegaram.length, 1);
    const [{ endereco, headers, ...aviso }] = chegaram;
    assert.equal(endereco, celular.inscricao.endpoint);
    assert.deepEqual([headers["content-encoding"], headers.ttl, headers.urgency], ["aes128gcm", "43200", "high"]);
    const assinatura = conferirAssinatura(headers.authorization);
    assert.deepEqual([assinatura.aud, assinatura.sub, assinatura.chave], ["https://empurra.exemplo.invalid", APP, chave]);
    assert.equal((await dono("GET", "avisos")).dados.chave, chave, "a chave não muda: a inscrição só vale com ela");
    assert.ok(assinatura.exp > Date.now() / 1000 && assinatura.exp < Date.now() / 1000 + 86_400, "os serviços recusam a assinatura de mais de um dia");
    assert.deepEqual(aviso, {
      titulo: "Viu Duna até o fim?",
      body: "Toque para responder.",
      actions: [{ action: "vi", title: "Vi" }, { action: "nao", title: "Ainda não" }],
      image: "https://image.tmdb.org/t/p/w780/fundo1.jpg",
      tag: "quero-ver",
      silent: false,
      data: { id: "filme-438631", aparelho: celular.inscricao.endpoint, em: OITO, desde: 0, feitas: 1 },
    });
  });

  test("na série, pergunta no fim de cada episódio, só do que ainda não tem resposta, e só o primeiro aviso toca", async () => {
    await foiVer(office);
    await relogio(22);
    await relogio(44);
    await responder("vi", chegaram[1]);
    await relogio(66);
    assert.deepEqual(chegaram.map((a) => [a.titulo, a.actions.map((b) => b.title).join(), a.silent]), [
      ["Viu The Office T1 E5 até o fim?", "Vi,Ainda não", false],
      ["The Office: viu até o T1 E6?", "Vi os 2,Escolher", true],
      ["Viu The Office T2 E1 até o fim?", "Vi,Ainda não", true],
    ]);
    assert.deepEqual([chegaram[2].data.desde, chegaram[2].data.feitas], [2, 3]);
    await responder("nao", chegaram[2]);
    await relogio(600);
    assert.equal(chegaram.length, 3, "quem disse que não viu parou de ver");
  });

  test("quem emenda uma noite de episódios curtos responde uma vez só, no fim", async () => {
    await foiVer({ id: "serie-1", nome: "Aqua Teen", partes: partes(...Array.from({ length: 22 }, (_, i) => [`T1 E${i + 1}`, (i + 1) * 11])) });
    for (let minuto = 0; minuto <= 300; minuto++) await relogio(minuto);
    assert.equal(chegaram.length, 22);
    assert.deepEqual([chegaram.at(-1).titulo, chegaram.at(-1).actions[0].title, chegaram.filter((a) => !a.silent).length], ["Aqua Teen: viu até o T1 E22?", "Vi os 22", 1]);
  });

  test("vale o último que a pessoa foi ver; quem responde no app ou desiste não recebe mais nada", async () => {
    await foiVer(office);
    await relogio(22);
    await responder("vi", chegaram[0]);
    await foiVer({ em: OITO + 1 });
    // A resposta atrasada de um aviso de antes não mexe no de agora.
    await responder("nao", chegaram[0]);
    await relogio(155);
    assert.deepEqual(chegaram.map((a) => a.titulo), ["Viu The Office T1 E5 até o fim?", "Viu Duna até o fim?"]);
    await foiVer({ em: OITO + 2 });
    await foiVer(null);
    await relogio(155);
    assert.equal(chegaram.length, 2);
  });

  test("sem resposta do serviço de avisos, tenta de novo a cada minuto, por uma hora; a inscrição desfeita sai na hora", async () => {
    await foiVer();
    respostas = [0, 503, 429];
    for (const minuto of [155, 156, 157, 158, 159]) await relogio(minuto);
    assert.equal(chegaram.length, 1);
    await foiVer({ em: OITO + 1 });
    respostas = [503, 503];
    await relogio(155);
    await relogio(155 + 60);
    await relogio(155 + 61);
    assert.equal(chegaram.length, 1, "depois de uma hora, a pergunta já não ajuda");
    await foiVer({ ...office, em: OITO + 2 });
    respostas = [410];
    await relogio(22);
    await relogio(44);
    assert.equal(chegaram.length, 1);
    // O aviso chegou, só a confirmação dele se perdeu: quem já respondeu não é perguntado outra vez.
    await foiVer({ ...office, em: OITO + 3 });
    respostas = [0];
    await relogio(22);
    await responder("vi", { data: { aparelho: celular.inscricao.endpoint, em: OITO + 3, feitas: 1 } });
    await relogio(23);
    await relogio(44);
    assert.deepEqual(chegaram.slice(1).map((a) => a.titulo), ["Viu The Office T1 E6 até o fim?"]);
  });

  test("o aviso de teste sai na hora, e o app fica sabendo quando o serviço de avisos o recusa", async () => {
    const testar = () => dono("POST", "avisos/teste", { inscricao: celular.inscricao });
    assert.equal((await testar()).status, 200);
    assert.deepEqual([chegaram[0].titulo, chegaram[0].data], ["Avisos ligados", {}]);
    respostas = [403];
    const recusado = await testar();
    assert.deepEqual([recusado.status, recusado.dados], [502, { erro: "fora", veio: 403 }]);
  });

  test("só quem entrou marca avisos, só com pedido inteiro, e a senha nova apaga os que estavam marcados", async () => {
    const semPasse = await servidor.fetch(new Request(`${APP}/api/avisos`, { method: "PUT", body: "{}" }), ambiente);
    assert.equal(semPasse.status, 401);
    const { inscricao } = celular;
    for (const torto of [{}, { inscricao: { endpoint: "nada", keys: inscricao.keys } }, { inscricao: { ...inscricao, keys: { ...inscricao.keys, auth: "AAAA" } } }]) assert.equal((await dono("PUT", "avisos", torto)).status, 400);
    for (const torta of [{ partes: [] }, { partes: [{ nome: "T1 E1", ate: "amanhã" }] }, { em: null }]) assert.equal((await foiVer(torta)).status, 400);
    await foiVer();
    await dono("POST", "senha", { atual: SENHA, nova: "outra senha" });
    await relogio(155);
    assert.equal(chegaram.length, 0);
  });
});

/** Roda dentro da página: a inscrição que o serviço de avisos do navegador daria. */
function servicoDeAvisosDeMentira(inscricao) {
  const INSCRITO = "teste:inscrito";
  const daqui = () => (localStorage.getItem(INSCRITO) ? { ...inscricao, unsubscribe: async () => localStorage.removeItem(INSCRITO) } : null);
  PushManager.prototype.getSubscription = async () => daqui();
  PushManager.prototype.subscribe = async () => (localStorage.setItem(INSCRITO, "sim"), daqui());
}

/** Espera `confere` dar certo. */
async function expectativa(confere) {
  for (const limite = Date.now() + 5000; !(await confere()); await new Promise((pronto) => setTimeout(pronto, 50))) assert.ok(Date.now() < limite, `demorou: ${confere}`);
}

/** Espera o servidor saber pela enésima vez, desde o começo, o que a pessoa foi ver, ou que não há mais o que perguntar. */
const marcados = (casa, vezes) => expectativa(() => casa.mundo.respondidos.filter((p) => p === "PUT /api/avisos").length === vezes);

describe("no celular", { concurrency: 3 }, () => {
  // Só o Chromium completo mostra avisos; o reduzido, dos outros testes, os tem sempre bloqueados. Este adianta a ligação com
  // o site do elo tocado, e nada daqui pode sair deste computador.
  let navegador;
  before(async () => (navegador = await chromium.launch({ channel: "chromium", args: ["--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost"] })));
  after(() => navegador.close());

  /** Um celular que recebe avisos: o serviço do navegador, que não existe aqui, é o da casa, e a entrega é a do Chrome. */
  async function comAvisos(funcao, { permissoes = ["notifications"], ...opcoes } = {}) {
    const casa = await abrirCasa();
    try {
      const aparelho = aparelhoDeMentira(`${casa.endereco}/avisos-do-navegador`);
      const c = await abrirCelular(navegador, casa, { semInternet: true, permissoes, ...opcoes });
      await c.contexto.addInitScript(servicoDeAvisosDeMentira, aparelho.inscricao);
      await c.pagina.reload();
      const { contexto, pagina } = c;
      const noSw = async (funcao, dado) => (contexto.serviceWorkers()[0] || (await contexto.waitForEvent("serviceworker"))).evaluate(funcao, dado);
      const cdp = await contexto.newCDPSession(pagina);
      const registrado = new Promise((pronto) => cdp.on("ServiceWorker.workerRegistrationUpdated", ({ registrations }) => registrations.length && pronto(registrations[0].registrationId)));
      await cdp.send("ServiceWorker.enable");
      await noSw(() => {
        const { showNotification } = ServiceWorkerRegistration.prototype;
        self.mostrados = [];
        ServiceWorkerRegistration.prototype.showNotification = async function (titulo, opcoes) {
          await showNotification.call(this, titulo, opcoes);
          self.mostrados.push({ titulo, silent: opcoes.silent });
        };
      });
      const mostrados = () => noSw(() => self.mostrados);
      /** Os avisos de um assunto que estão na tela: as perguntas ou, com o id dela na `tag`, os de uma série. */
      const naTela = (tag = "quero-ver") => noSw(async (tag) => (await registration.getNotifications({ tag })).map((a) => a.title), tag);
      Object.assign(c, {
        avisos: [],
        noSw,
        mostrados,
        naTela,
        telaVazia: (tag) => expectativa(async () => !(await naTela(tag)).length),
        /** Volta quando o aviso já está na tela: olhar para ela no meio disso faz o Chrome descartar o que está chegando. */
        async entregar(aviso) {
          const { length } = await mostrados();
          await cdp.send("ServiceWorker.deliverPushMessage", { origin: casa.endereco, registrationId: await registrado, data: JSON.stringify(aviso) });
          await expectativa(async () => (await mostrados()).length > length);
        },
        /** O toque num botão do aviso que está na tela ou, sem dizer qual, no próprio aviso. Devolve para onde ele levou. */
        async tocar(acao = "", tag = "quero-ver") {
          const foi = await noSw(async ([action, tag]) => {
            const [notification] = await registration.getNotifications({ tag });
            const foi = [];
            clients.openWindow = async (endereco) => void foi.push(endereco);
            WindowClient.prototype.focus = async () => void foi.push("a janela aberta");
            const toque = new NotificationEvent("notificationclick", { notification, action });
            // Quem espera pelo toque de verdade é o Chrome; aqui, o teste.
            let acabou;
            toque.waitUntil = (promessa) => (acabou = promessa);
            dispatchEvent(toque);
            await acabou;
            return foi;
          }, [acao, tag]);
          // O aviso some um instante depois do toque, e levaria junto o seguinte, que toma o lugar dele.
          await c.telaVazia(tag);
          return foi;
        },
      });
      casa.mundo.aoAvisar = async (corpo) => {
        const aviso = aparelho.abrir(corpo);
        c.avisos.push(aviso);
        await c.entregar(aviso);
      };
      await funcao(c, casa);
      await c.fechar();
    } finally {
      await casa.fechar();
    }
  }

  test("quem vai ver na TV liga os avisos no mesmo toque, e o Vi com o app fechado marca o filme", () => comAvisos(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna", "Dark");
    await c.fiscalizar("o convite dos avisos");
    await elo(/^Duna,/).click();
    await pagina.getByText("Toque na hora de começar, e o celular pergunta no fim se você viu.").waitFor();
    await botao("Vou ver na TV").click();
    await pagina.getByText(/^O celular pergunta às? \d+h\d* se você viu até o fim\.$/).waitFor();
    await pagina.getByText("Avisos ligados neste celular.").waitFor();
    await marcados(casa, 1);
    await c.fiscalizar("a ficha, contando");
    await pagina.goto("about:blank");

    const noFim = Date.now() + 155 * UM_MINUTO;
    await casa.mundo.relogio(noFim - UM_MINUTO);
    assert.deepEqual(c.avisos.map((a) => a.titulo), ["Avisos ligados"]);
    await casa.mundo.relogio(noFim);
    assert.deepEqual(await c.naTela(), ["Viu Duna até o fim?"]);
    assert.deepEqual(await c.tocar("vi"), [], "o Vi não abre o app");

    await pagina.addInitScript((ms) => {
      const antes = Date.now;
      Date.now = () => antes() + ms;
      addEventListener("DOMContentLoaded", () =>
        new MutationObserver(() => (window.perguntou = true)).observe(document.querySelector("#pergunta"), { childList: true }));
    }, 155 * UM_MINUTO);
    await pagina.goto(casa.endereco);
    await pagina.getByText("Duna foi para Já vi.").waitFor();
    assert.equal(await pagina.evaluate(() => window.perguntou), undefined, "quem já respondeu não vê a pergunta nem de relance");
    assert.deepEqual(await c.cartazes("Já vi"), ["Duna"]);
    await pagina.reload();
    await elo("Ajustes").waitFor();
    assert.equal(await pagina.getByText("Duna foi para Já vi.").count(), 0, "a mesma resposta não vale duas vezes");
  }));

  test("na série, o Escolher abre o app na ficha com a pergunta, e o Vi vale na hora em que o app está aberto", () => comAvisos(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Dark");
    await botao("Ligar os avisos").click();
    await pagina.getByText("Avisos ligados neste celular.").waitFor();
    const pergunta = pagina.locator("#pergunta");
    const comeco = Date.now();
    await elo(/^Dark,/).click();
    await irAoStreaming(c);
    await pagina.getByText(/^O celular pergunta às? \d+h\d* se você viu o T1\sE1 até o fim\. Se emendar os próximos, ele pergunta até qual\.$/).waitFor();
    await botao("Voltar").click();
    // O segundo aviso toma o lugar do primeiro. Cada episódio tem 52 minutos.
    for (const [minutos, titulo] of [[53, "Viu Dark T1 E1 até o fim?"], [105, "Dark: viu até o T1 E2?"]]) {
      await casa.mundo.relogio(comeco + minutos * UM_MINUTO);
      assert.deepEqual(await c.naTela(), [titulo]);
    }
    // O tempo que passou no servidor passou também no celular.
    await pagina.evaluate((ms) => {
      const antes = Date.now;
      Date.now = () => antes() + ms;
    }, 105 * UM_MINUTO);
    assert.deepEqual(await c.tocar("abrir"), ["a janela aberta"]);
    await pagina.locator("#ficha").getByRole("heading", { name: "Dark" }).waitFor();
    await pergunta.getByText("Dark: até qual você viu?").waitFor();
    await botao("T1 E1", pergunta).click();
    await pagina.getByText("Dark: T1 E1 visto.").waitFor();
    await marcados(casa, 2);
    await c.telaVazia();
    await casa.mundo.relogio(comeco + 600 * UM_MINUTO);
    assert.equal(c.avisos.length, 3, "respondido no app, o celular não pergunta mais");

    const outra = Date.now() + 105 * UM_MINUTO;
    await botao("Vou ver na TV").click();
    await pagina.getByText(/se você viu o T1\sE2 até o fim/).waitFor();
    await marcados(casa, 3);
    await casa.mundo.relogio(outra + 53 * UM_MINUTO);
    assert.deepEqual(await c.naTela(), ["Viu Dark T1 E2 até o fim?"]);
    await c.tocar("vi");
    await pagina.getByText("Dark: T1 E2 visto.").waitFor();
    await voltarDepoisDe(pagina, 100);
    await casa.mundo.relogio(outra + 105 * UM_MINUTO);
    assert.deepEqual(await c.naTela(), ["Viu Dark T1 E3 até o fim?"]);
    assert.equal(await pergunta.isHidden(), true, "o episódio seguinte, só no aviso");
    await c.tocar("nao");
    await casa.mundo.relogio(outra + 600 * UM_MINUTO);
    assert.equal(c.avisos.length, 5);
  }, { tela: [360, 640] }));

  test("o Ainda não de quem está no meio do filme deixa a pergunta para o fim; o Cancelar e a resposta no app a desfazem", () => comAvisos(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna");
    await botao("Ligar os avisos").click();
    await pagina.getByText("Avisos ligados neste celular.").waitFor();
    const pergunta = pagina.locator("#pergunta");
    const comeco = Date.now();
    await elo(/^Duna,/).click();
    await irAoStreaming(c);
    await voltarDepoisDe(pagina, 130);
    await botao("Ainda não", pergunta).click();
    assert.equal(await pergunta.isHidden(), true);
    await pagina.getByText(/^O celular pergunta/).waitFor();
    await casa.mundo.relogio(comeco + 156 * UM_MINUTO);
    assert.deepEqual(await c.naTela(), ["Viu Duna até o fim?"]);
    // O toque no próprio aviso, sem escolher o botão, traz a pergunta para o app.
    assert.deepEqual(await c.tocar(), ["a janela aberta"]);
    await botao("Ainda não", pergunta).waitFor();
    await voltarDepoisDe(pagina, 30);
    await botao("Ainda não", pergunta).click();
    await marcados(casa, 2);

    await botao("Vou ver na TV").click();
    await marcados(casa, 3);
    await botao("Cancelar").click();
    await marcados(casa, 4);
    await casa.mundo.relogio(comeco + 9999 * UM_MINUTO);
    assert.equal(c.avisos.length, 2, "cancelado, não pergunta");

    await botao("Vou ver na TV").click();
    await marcados(casa, 5);
    await casa.mundo.relogio(comeco + 9999 * UM_MINUTO);
    assert.deepEqual(await c.naTela(), ["Viu Duna até o fim?"]);
    await voltarDepoisDe(pagina, 200);
    await botao("Vi", pergunta).click();
    await c.telaVazia();
  }));

  test("sem o ajudante, quem está vendo outro episódio também diz qual, e é por ele que o celular pergunta, na mesma hora", () => comAvisos(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Dark");
    await botao("Ligar os avisos").click();
    await pagina.getByText("Avisos ligados neste celular.").waitFor();
    const comeco = Date.now();
    await elo(/^Dark,/).click();
    await botao("Vou ver na TV").click();
    await marcados(casa, 1);
    await voltarDepoisDe(pagina, 20);
    await botao("É outro episódio").click();
    const tela = pagina.getByRole("dialog", { name: "Em qual episódio você está?" });
    await tela.getByRole("combobox", { name: "Temporada" }).selectOption({ label: "Temporada 3" });
    await tela.getByRole("combobox", { name: "Episódio" }).selectOption("2");
    await botao("Pronto", tela).click();
    await pagina.getByText(/^O celular pergunta às? \d+h\d* se você viu o T3\sE2 até o fim\. /).waitFor();
    await marcados(casa, 2);
    await casa.mundo.relogio(comeco + 53 * UM_MINUTO);
    assert.deepEqual(await c.naTela(), ["Viu Dark T3 E2 até o fim?"], "os 20 minutos que já tinham passado são dele");
    await c.tocar("vi");
    await pagina.getByText("Dark: T3 E2 visto.").waitFor();
  }));

  test("quem ainda não instalou o app vê primeiro essa oferta e, depois dela, a dos avisos", () => comAvisos(async (c) => {
    const { pagina, botao } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna");
    await botao("Ligar os avisos").waitFor();
    await oferecerInstalar(pagina);
    await botao("Instalar").waitFor();
    assert.equal(await botao("Ligar os avisos").isHidden(), true, "uma de cada vez");
    await botao("Instalar").click();
    await botao("Ligar os avisos").waitFor();
    assert.equal(await botao("Instalar").isHidden(), true);
  }));

  test("nos ajustes: o aviso de teste, desligar e ligar de novo; e quem sai do app deixa de receber", () => comAvisos(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna");
    await botao("Agora não").click();
    await botao("Ligar os avisos").waitFor({ state: "hidden" });
    await pagina.reload();
    await elo(/^Duna,/).click();
    assert.equal(await botao("Ligar os avisos").isHidden(), true, "o convite vem uma vez só");
    await pagina.getByText("Toque na hora de começar, e o app pergunta na volta se você viu.").waitFor();
    await botao("Vou ver na TV").click();
    await pagina.getByText("Quando você voltar, o app pergunta se você viu até o fim.").waitFor();
    assert.equal(c.avisos.length, 0, "quem disse que não quer não é perguntado de novo");
    await botao("Voltar").click();
    await elo("Ajustes").click();
    await c.fiscalizar("os avisos desligados");

    // Ligando agora, vale também para o filme que já está correndo.
    const comeco = Date.now();
    await botao("Ligar os avisos").click();
    await pagina.getByText("Avisos ligados neste celular.").waitFor();
    await marcados(casa, 1);
    // Também quando o navegador perdeu a inscrição: o app faz outra.
    await pagina.evaluate(() => localStorage.removeItem("teste:inscrito"));
    await botao("Mandar um de teste").click();
    await pagina.getByText("Chegou. Está tudo certo.").waitFor();
    await c.fiscalizar("os avisos ligados");
    await casa.mundo.relogio(comeco + 156 * UM_MINUTO);
    assert.deepEqual(await c.naTela(), ["Viu Duna até o fim?"]);

    await botao("Desligar").click();
    await marcados(casa, 2);
    await c.telaVazia();
    await botao("Ligar os avisos").click();
    await marcados(casa, 3);
    await botao("Voltar").click();
    await elo(/^Duna,/).click();
    await botao("Cancelar").click();
    await botao("Vou ver na TV").click();
    await marcados(casa, 5);
    await botao("Voltar").click();
    await elo("Ajustes").click();
    await botao("Sair deste celular").click();
    await pagina.getByLabel("Senha", { exact: true }).waitFor();
    const antes = c.avisos.length;
    await casa.mundo.relogio(comeco + 9999 * UM_MINUTO);
    assert.equal(c.avisos.length, antes, "quem saiu não recebe mais nada");
  }));

  /** As dez da manhã, daqui a tantos dias. */
  const asDez = (dias) => Date.parse(`${haDias(-dias)}T10:00:00-03:00`);
  /** O que o TMDB diz de uma série no ar: os episódios de cada temporada e, da última, quantos já saíram. */
  const saiu = (porTemporada, quantos) => ({ noAr: { porTemporada, ultimo: [porTemporada.length, quantos], proximo: null } });

  test("no dia em que sai episódio da série que ela viu até onde ia, o celular avisa, e o toque leva a ele", () => comAvisos(async (c, casa) => {
    const { pagina, botao, elo } = c;
    const id = "serie-900003";
    await primeiraVez(c);
    await porNaLista(c, "Estreia da Semana");
    await elo(/^Estreia da Semana,/).click();
    await botao("Já vi tudo").click();
    await daVez(pagina, ". Quando ele sair, ela volta sozinha para Assistindo, no alto da lista.");
    await botao("Voltar").click();
    await botao("Ligar os avisos").click();
    await pagina.getByText("Avisos ligados neste celular.").waitFor();
    await elo(/^Estreia da Semana,/).click();
    await daVez(pagina, ". Quando ele sair, o celular avisa e ela volta sozinha para Assistindo, no alto da lista.");
    await c.fiscalizar("a série que espera episódio, com os avisos ligados");
    await tudoSalvo(pagina);
    await pagina.goto("about:blank");

    casa.mundo.mudar[900003] = saiu([8], 3);
    await casa.mundo.relogio(asDez(1));
    assert.deepEqual(await c.naTela(id), ["Saiu episódio novo de Estreia da Semana"]);
    const [endereco] = await c.tocar("", id);
    await pagina.goto(casa.endereco + endereco);
    await daVez(pagina, "O próximo é o T1 E3");
    await botao("Voltar").click();
    assert.deepEqual(await c.cartazes("Assistindo"), ["Estreia da Semana"]);

    // Na semana seguinte, com o app aberto noutra tela.
    await elo(/^Estreia da Semana,.*, próximo: t1 e3$/).click();
    await botao("Vi este").click();
    await botao("Voltar").click();
    await elo("Sortear").click();
    await tudoSalvo(pagina);
    casa.mundo.mudar[900003] = saiu([8], 5);
    await casa.mundo.relogio(asDez(8));
    assert.deepEqual(await c.naTela(id), ["Saíram 2 episódios novos de Estreia da Semana"]);
    assert.deepEqual(await c.tocar("", id), ["a janela aberta"]);
    await daVez(pagina, "O próximo é o T1 E4");
  }, { tela: [360, 640] }));

  test("quem troca a senha continua recebendo os avisos de episódio novo; quem os desliga ou sai do app, não", () => comAvisos(async (c, casa) => {
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Estreia da Semana", "Dan Da Dan", "The Last of Us", "One Piece: A Série");
    for (const nome of ["Estreia da Semana", "Dan Da Dan", "The Last of Us", "One Piece: A Série"]) {
      await elo(new RegExp(`^${nome},`)).click();
      await botao("Já vi tudo").click();
      await botao("Voltar").click();
    }
    await botao("Ligar os avisos").click();
    await pagina.getByText("Avisos ligados neste celular.").waitFor();
    await tudoSalvo(pagina);
    let dia = 0;
    /** Os avisos do dia em que sai um episódio da série. */
    const noDiaDe = async (tmdb, porTemporada, quantos) => {
      const antes = c.avisos.length;
      casa.mundo.mudar[tmdb] = saiu(porTemporada, quantos);
      dia++;
      for (let i = 0; i < 4; i++) await casa.mundo.relogio(asDez(dia) + i * UM_MINUTO);
      return c.avisos.slice(antes).filter((a) => a.tag.startsWith("serie-")).map((a) => a.titulo);
    };
    const lembrados = (vezes) => expectativa(() => casa.mundo.respondidos.filter((p) => p === "PUT /api/avisos/celular").length === vezes);

    await elo("Ajustes").click();
    await botao("Trocar a senha").first().click();
    await pagina.getByLabel("Senha atual").fill(SENHA);
    await pagina.getByLabel("Senha nova").fill("outra senha");
    await pagina.getByLabel("Senha nova").press("Enter");
    await pagina.getByText("Senha trocada.").waitFor();
    await lembrados(2);
    assert.deepEqual(await noDiaDe(900003, [8], 3), ["Saiu episódio novo de Estreia da Semana"]);
    await botao("Desligar").click();
    await lembrados(3);
    await botao("Ligar os avisos").waitFor();
    assert.deepEqual(await noDiaDe(240411, [12, 10, 8], 1), []);
    await botao("Ligar os avisos").click();
    await lembrados(4);
    assert.deepEqual(await noDiaDe(100088, [9, 7, 8], 1), ["Saiu episódio novo de The Last of Us"]);
    // A cada abertura do app, a inscrição de agora vai ao servidor: o navegador a troca sem contar a ninguém.
    await pagina.reload();
    await lembrados(5);
    await botao("Sair deste celular").click();
    await pagina.getByLabel("Senha", { exact: true }).waitFor();
    assert.deepEqual(await noDiaDe(111110, [120, 8], 1), []);
  }));

  test("com os avisos bloqueados, o app ensina a liberar e pergunta na volta", () => comAvisos(async (c) => {
    const { pagina, botao, elo } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna");
    assert.equal(await botao("Ligar os avisos").isHidden(), true);
    await elo(/^Duna,/).click();
    await botao("Vou ver na TV").click();
    await pagina.getByText("Quando você voltar, o app pergunta se você viu até o fim.").waitFor();
    await voltarDepoisDe(pagina, 130);
    await pagina.locator("#pergunta").getByText("Viu Duna até o fim?").waitFor();
    await botao("Voltar").click();
    await elo("Ajustes").click();
    await pagina.getByText("O celular está bloqueando os avisos do Quero Ver.").waitFor();
    await c.fiscalizar("os avisos bloqueados");
  }, { permissoes: [], tela: [360, 640] }));

  test("de madrugada, o aviso chega sem som", () => comAvisos(async (c) => {
    const { pagina, botao } = c;
    await primeiraVez(c);
    await porNaLista(c, "Duna");
    await botao("Ligar os avisos").click();
    await pagina.getByText("Avisos ligados neste celular.").waitFor();
    for (const [hora, silencio] of [[6, true], [7, false], [23, false], [0, true]]) {
      await c.noSw((agora) => (Date.prototype.getHours = () => agora), hora);
      await c.entregar(c.avisos[0]);
      assert.equal((await c.mostrados()).at(-1).silent, silencio, `às ${hora}h`);
    }
  }));
});
