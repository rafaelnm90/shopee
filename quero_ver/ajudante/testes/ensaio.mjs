/**
 * O caminho inteiro do ajudante, com um celular e uma Google TV emulados e o Quero Ver do testes/casa.mjs: baixar, instalar,
 * ligar, digitar o código, ver um filme curto na TV com o celular bloqueado, desfazer, reiniciar e desligar. No fim, o
 * aplicativo assinado, o da pasta pronto/, abre. Quem liga os dois e abre as portas entre eles é o quero_ver_ajudante.yml.
 *
 * Uso: node ensaio.mjs CELULAR TV AJUDANTE.apk, os dois primeiros pelo nome que o adb lhes dá.
 */

import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { PRONTOS, versaoPronta } from "../../ferramentas/empacotar.mjs";
import { abrirCasa } from "../../testes/casa.mjs";
import { SENHA, primeiraVez } from "../../testes/celular.mjs";

const { _android } = createRequire(import.meta.url)("playwright");
const [, , CELULAR, TV, APK] = process.argv;
const PORTA = 8787;
const AJUDANTE = "quero.ver.ajudante";
const PORTA_DO_CHROME = 9333;
const comecou = Date.now();
const esperar = (ms) => new Promise((pronto) => setTimeout(pronto, ms));
const dizer = (...o) => console.log(`[${Math.round((Date.now() - comecou) / 1000)}s]`, ...o);

/** Um dos dois aparelhos, comandado pelo adb. */
function aparelho(nome) {
  const adb = (...args) => execFileSync("adb", ["-s", nome, ...args], { maxBuffer: 64e6, timeout: 60_000 });
  const shell = (comando) => adb("shell", comando).toString().trim();
  /** O que está escrito na tela, com o meio e o fim de cada coisa: [{texto, classe, id, x, y, embaixo, marcado}]. */
  function tela() {
    try {
      const xml = shell("uiautomator dump /sdcard/tela.xml > /dev/null 2>&1; cat /sdcard/tela.xml; rm -f /sdcard/tela.xml");
      return [...xml.matchAll(/<node [^>]*>/g)].map(([no]) => {
        const de = (campo) => (no.match(new RegExp(` ${campo}="([^"]*)"`))?.[1] || "").replaceAll("&#10;", " ").replaceAll("&quot;", '"').replaceAll("&amp;", "&");
        const [a, b, c, d] = de("bounds").match(/\d+/g).map(Number);
        return { texto: de("text") || de("content-desc"), classe: de("class").split(".").at(-1), id: de("resource-id"), x: Math.round((a + c) / 2), y: Math.round((b + d) / 2), embaixo: d, marcado: de("checked") === "true" };
      });
    } catch {
      // A tela que está mudando não se deixa ler: fica para a próxima vez.
      return [];
    }
  }
  const escrito = () => tela().map((no) => no.texto).filter(Boolean).join(" | ").slice(0, 900);
  /** Espera aparecer `oQue`, um pedaço do texto ou uma expressão, e devolve o lugar. */
  async function achar(oQue, segundos = 40) {
    for (const ate = Date.now() + segundos * 1000; Date.now() < ate; await esperar(700)) {
      const no = tela().find(({ texto }) => (oQue instanceof RegExp ? oQue.test(texto) : texto.includes(oQue)));
      if (no) return no;
    }
    throw new Error(`${nome}: não apareceu ${oQue}`);
  }
  const tocarEm = async ({ x, y }) => (shell(`input tap ${x} ${y}`), esperar(1500));
  const tocar = async (oQue, segundos) => tocarEm(await achar(oQue, segundos));
  /** A tela vai pequena para o registro, que é o único lugar de onde se pode vê-la depois. */
  function foto(titulo) {
    const pequena = execFileSync("convert", ["png:-", "-resize", "540x", "-quality", "60", "jpg:-"], { input: adb("exec-out", "screencap", "-p"), maxBuffer: 64e6 });
    console.log(`FOTO ${titulo.replace(/[^\p{L}\d]+/gu, "_")} ${pequena.toString("base64")}`);
  }
  return { nome, adb, shell, tela, escrito, achar, tocar, tocarEm, foto };
}

const celular = aparelho(CELULAR);
const tv = aparelho(TV);
let falhas = 0;
function conferir(oQue, certo, ...mais) {
  if (!certo) falhas++;
  dizer(certo ? "certo:" : "ERRADO:", oQue, ...mais);
}
/** Espera a `funcao` dar algo que valha, olhando de 3 em 3 segundos. */
async function ate(oQue, funcao, segundos) {
  let deu;
  for (const fim = Date.now() + segundos * 1000; !deu && Date.now() < fim; deu || (await esperar(3000))) deu = await funcao();
  conferir(oQue, Boolean(deu), deu || `(nada em ${segundos} s)`);
  return deu;
}
/** Os avisos do ajudante que estão no celular, "título: texto". */
const avisos = () => celular.shell("dumpsys notification --noredact").split(/NotificationRecord\(/).slice(1).filter((r) => r.includes(`pkg=${AJUDANTE}`))
  .map((r) => [r.match(/android\.title=\w+ \((.*)\)/)?.[1], r.match(/android\.text=\w+ \((.*)\)/)?.[1]].join(": "));
const temAviso = (qual) => () => avisos().find((a) => qual.test(a));

const casa = await abrirCasa({ porta: PORTA, aplicativo: { corpo: readFileSync(APK), versao: 1 } });
// Um filme de seis minutos: 80% dele dá para esperar.
casa.mundo.mudar[438631] = { 6: 6 };
const tunel = () => celular.adb("reverse", `tcp:${PORTA}`, `tcp:${PORTA}`);
let cookie = "";
/** O que o dono pergunta ao servidor sem passar pelo Chrome. */
async function dono(metodo, caminho, corpo) {
  const pedir = (c, m, o) => fetch(`${casa.endereco}/api/${c}`, { method: m, headers: { "content-type": "application/json", cookie }, body: o && JSON.stringify(o) });
  if (!cookie) cookie = (await pedir("entrar", "POST", { senha: SENHA })).headers.get("set-cookie").split(";")[0];
  return (await pedir(caminho, metodo, corpo)).json();
}
const ajudante = async () => (await dono("GET", "ajudante")).ligados[0];
const naLista = async (id) => (await dono("POST", "trocar", { desde: 0, mudancas: [] })).itens.find((i) => i.id === `titulos/${id}`)?.dados;

const chromeNaFrente = async () => (celular.shell("am start -n com.android.chrome/com.google.android.apps.chrome.Main"), esperar(2500));

/** A porta que o Chrome abre a quem programa. O nome dela muda com o jeito como ele foi aberto; as de outros aplicativos acabam com um número. */
const portaDoChrome = () => celular.shell("cat /proc/net/unix").match(/[^\s@]*devtools_remote$/m)?.[0];

/**
 * Roda `funcao` dentro da página do Quero Ver aberta no celular, por essa porta. A leitura da tela do Android às vezes só
 * enxerga a barra do Chrome, e com o Playwright a página se acharia sempre à vista.
 */
async function naPagina(funcao, ...args) {
  celular.adb("forward", `tcp:${PORTA_DO_CHROME}`, `localabstract:${portaDoChrome()}`);
  const abas = await (await fetch(`http://127.0.0.1:${PORTA_DO_CHROME}/json/list`, { signal: AbortSignal.timeout(5000) })).json();
  const linha = new WebSocket(abas.find((a) => a.type === "page" && a.url.startsWith(casa.endereco)).webSocketDebuggerUrl);
  try {
    return await new Promise((pronto, falhou) => {
      setTimeout(falhou, 5000, new Error("a página não respondeu"));
      linha.onerror = linha.onclose = () => falhou(new Error("a página não atendeu"));
      linha.onopen = () => linha.send(JSON.stringify({ id: 1, method: "Runtime.evaluate", params: { expression: `(${funcao})(...${JSON.stringify(args)})`, returnByValue: true } }));
      linha.onmessage = ({ data }) => pronto(JSON.parse(data).result.result.value);
    });
  } finally {
    linha.close();
  }
}

/** Onde a página do Chrome acaba na tela do celular. O nome da área dela é o título da página, ou um genérico enquanto o Android ainda não a leu. */
function fimDaPagina() {
  const tela = celular.tela();
  const partes = [tela.find((no) => no.classe === "WebView" || no.texto === "Visualização na Web"), tela.find((no) => no.id === "android:id/content")];
  if (!partes[0]) throw new Error("o Chrome não está na tela");
  return Math.min(...partes.filter(Boolean).map((no) => no.embaixo));
}

/** O que a pessoa lê na página como `oQue`, trazido para o meio dela, com o lugar na tela do celular. */
async function acharNaPagina(oQue, segundos = 90) {
  let porque;
  for (const ate = Date.now() + segundos * 1000; Date.now() < ate; await esperar(1500)) {
    const achado = await naPagina((fonte) => {
      const lido = (no) => (no.getAttribute("aria-label") || no.innerText).replace(/\s+/g, " ").trim();
      const no = [...document.querySelectorAll("a, button, p, strong")].find((n) => n.checkVisibility() && new RegExp(fonte).test(lido(n)));
      no?.scrollIntoView({ block: "center" });
      const { x, y, width, height } = no?.getBoundingClientRect() || {};
      // A altura conta de baixo para cima: em cima, a barra do Chrome entra e sai.
      return no && { texto: lido(no), x: (x + width / 2) * devicePixelRatio, y: (y + height / 2 - innerHeight) * devicePixelRatio };
    }, oQue.source).catch((erro) => void (porque = erro));
    try {
      if (achado) return { texto: achado.texto, x: Math.round(achado.x), y: Math.round(fimDaPagina() + achado.y) };
    } catch (erro) {
      porque = erro;
    }
  }
  throw new Error(`a página não tem ${oQue}`, { cause: porque });
}
const tocarNaPagina = async (oQue) => celular.tocarEm(await acharNaPagina(oQue));

/** O celular emulado às vezes liga sem entrar no Wi-Fi dele, e é por ele que o ajudante fala com a TV. Devolve o endereço que o celular ganhou. */
async function ligarOWifi() {
  const endereco = () => celular.shell("ip -4 addr show wlan0 | grep -o 'inet [0-9.]*' || true");
  for (const fim = Date.now() + 90_000; !endereco() && Date.now() < fim; await esperar(8000)) celular.shell("svc wifi enable; cmd wifi connect-network AndroidWifi open || true");
  return endereco();
}

/** Toca num botão de um aviso. Na gaveta, só o primeiro aviso mostra os botões: os outros se abrem puxando para baixo. */
async function tocarNoAviso(aviso, qual) {
  celular.shell("cmd statusbar expand-notifications");
  await esperar(2500);
  const { x, y } = await celular.achar(aviso);
  dizer("avisos:", celular.escrito());
  celular.foto("avisos");
  if (!celular.tela().some((no) => qual.test(no.texto))) celular.shell(`input swipe ${x} ${y} ${x} ${y + 500} 300`);
  await celular.tocar(qual, 20);
}

/** O Chrome novo em folha faz as perguntas dele antes de mostrar a primeira página. Os avisos, quem já o usa já respondeu. */
async function estrearOChrome() {
  celular.shell("pm grant com.android.chrome android.permission.POST_NOTIFICATIONS");
  await chromeNaFrente();
  for (const fim = Date.now() + 60_000; Date.now() < fim; await esperar(1500)) {
    const tela = celular.tela();
    if (tela.some((no) => /Personalizar e controlar o Google Chrome/.test(no.texto))) return;
    const pular = tela.find((no) => /^(Usar sem uma conta|Continuar sem uma conta|Agora não|Não, obrigado|Entendi|Mais)$/i.test(no.texto));
    if (pular) await celular.tocarEm(pular);
  }
  dizer("o Chrome ficou em:", celular.escrito());
}

/** Passa pelas telas do celular até o aplicativo estar instalado, como a pessoa faria. */
async function instalar() {
  let permitido = 0;
  const passos = [
    [/^(Fazer (o )?download mesmo assim|Baixar mesmo assim|Fazer download)$/i],
    [/^Configurações$/i],
    // Ao permitir, o Android fecha o Chrome e, logo depois, põe a pergunta de instalar na frente: voltar antes a tiraria.
    [/^Permitir (desta|dessa) fonte$/i, async (no) => {
      const chave = celular.tela().find((n) => n.classe === "Switch");
      if (!chave?.marcado) await celular.tocarEm(chave || no);
      else if (++permitido > 4) celular.shell("input keyevent BACK");
    }],
    [/^(Instalar|Continuar)$/i],
    [/^Abrir$/i],
  ];
  let antes = "";
  for (const fim = Date.now() + 120_000; Date.now() < fim; await esperar(1500)) {
    if (celular.shell(`pm path ${AJUDANTE} || true`)) return true;
    const tela = celular.tela();
    const escrito = tela.map((no) => no.texto).filter(Boolean).join(" | ").slice(0, 700);
    if (escrito !== antes) {
      dizer("instalando:", escrito);
      celular.foto("instalando");
    }
    antes = escrito;
    for (const [qual, fazer = celular.tocarEm] of passos) {
      const no = tela.find((n) => qual.test(n.texto));
      if (!no) continue;
      await fazer(no);
      break;
    }
  }
  return false;
}

try {
  tunel();
  dizer("Android", celular.shell("getprop ro.build.version.release"), "e", tv.shell("getprop ro.build.version.release"), "|", celular.shell("getprop persist.sys.locale"));
  dizer("Chrome", celular.shell("dumpsys package com.android.chrome | grep -m1 versionName"), "|", await ligarOWifi());
  tv.adb("install", "-r", "tocador.apk");

  /* O Quero Ver no Chrome do celular. O Playwright só o deixa pronto: com ele, a página se acha sempre à vista, e não perceberia a volta de outro aplicativo. */
  await estrearOChrome();
  const contexto = await (await _android.devices()).find((d) => d.serial() === CELULAR).launchBrowser();
  const pagina = contexto.pages()[0] || (await contexto.newPage());
  pagina.setDefaultTimeout(30_000);
  await pagina.goto(casa.endereco);
  const botao = (nome) => pagina.getByRole("button", { name: nome, exact: typeof nome === "string" });
  const elo = (nome) => pagina.getByRole("link", { name: nome, exact: typeof nome === "string" });
  await primeiraVez({ pagina, botao });
  await pagina.getByRole("searchbox").fill("Duna");
  await botao("Pôr Duna na lista").click();
  await botao("Limpar a busca").click();
  await elo("Ajustes").click();
  await elo("Baixar o ajudante").scrollIntoViewIfNeeded();
  await esperar(1500);
  celular.foto("ajustes");

  /* Baixar e instalar. */
  await elo("Baixar o ajudante").click();
  await esperar(5000);
  if (!(await instalar())) {
    conferir("instalou pelo Chrome", false, celular.shell("ls -la /sdcard/Download"));
    celular.adb("install", "-r", APK);
  }
  await contexto.close().catch(() => {});
  await celular.achar(/^App instalado/, 20).catch(() => {});
  dizer("instalado:", celular.escrito());
  celular.foto("instalado");
  await celular.tocar(/^Concluído$/, 5).catch(() => {});

  /* Ligar: o convite, a TV, o código e as permissões. O Chrome, que o Android fechou, abre de novo na mesma página. */
  await chromeNaFrente();
  await tocarNaPagina(/^Ligar o ajudante$/);
  await celular.achar("Eu marco sozinho o que você vê na TV");
  celular.foto("ligar");
  await celular.tocar(/^Ligar$/);
  await celular.achar(/^(Achei a sua TV|Qual é a sua TV\?)$/, 90);
  celular.foto("achou a TV");
  const [daTv] = celular.tela().filter((no) => no.classe === "Button");
  dizer("a TV:", daTv.texto);
  await celular.tocarEm(daTv);
  await celular.achar("Digite o código da TV");
  const { texto: codigo } = await tv.achar(/^[0-9A-F]( ?[0-9A-F]){5}$/i);
  tv.foto("codigo na TV");
  // Primeiro um código errado, e depois o certo.
  const errado = codigo.replaceAll(" ", "").replace(/.$/, (n) => (n === "0" ? "1" : "0"));
  celular.shell(`input text ${errado}`);
  await celular.tocar(/^Pronto$/);
  await celular.achar("Não é esse código");
  celular.foto("codigo errado");
  celular.shell(`input text ${codigo.replaceAll(" ", "")}`);
  await celular.tocar(/^Pronto$/);
  await celular.achar("Faltam duas permissões");
  await celular.tocar(/^Permitir$/);
  dizer("permissão:", celular.escrito());
  celular.foto("permissao dos avisos");
  await celular.tocar(/^Permitir$/);
  dizer("permissão:", celular.escrito());
  celular.foto("permissao da bateria");
  await celular.tocar(/^Permitir$/);
  await celular.achar("Tudo ligado");
  await esperar(4000);
  dizer("pronto:", celular.escrito());
  celular.foto("tudo ligado");
  dizer("no servidor:", JSON.stringify(await ajudante()));

  /* O Vou ver na TV. */
  await celular.tocar(/^Voltar ao Quero Ver$/);
  await esperar(3000);
  dizer("nos ajustes:", (await acharNaPagina(/\(este celular\)/)).texto);
  celular.foto("ajustes ligado");
  await tocarNaPagina(/^Minha lista$/);
  await tocarNaPagina(/^Duna,/);
  await tocarNaPagina(/^Vou ver na TV$/);
  await esperar(2500);
  conferir("o Chrome segue na frente", /chrome/.test(celular.shell("dumpsys activity activities | grep -m1 -i topResumedActivity")), celular.shell("dumpsys activity activities | grep -m1 -i topResumedActivity"));
  await ate("o ajudante começou", temAviso(/^Duna na TV: Esperando a TV entrar/), 40);
  tv.shell("am start -n quero.ver.tocador/.Tocador --es titulo Duna --ei posicao 0 --ei duracao 360");
  await ate("contando", temAviso(/^Duna na TV: .*Marco sozinho daqui a/), 90);
  dizer("na ficha:", (await acharNaPagina(/\d min de 6 min\. Marco sozinho daqui a/, 150)).texto);
  celular.foto("ficha contando");
  celular.shell("cmd statusbar expand-notifications");
  await esperar(2000);
  celular.foto("aviso fixo");
  celular.shell("cmd statusbar collapse");

  /* O celular bloqueado e parado, como quem o largou no sofá. */
  celular.shell("input keyevent SLEEP; dumpsys battery unplug; dumpsys deviceidle enable all > /dev/null; dumpsys deviceidle force-idle");
  dizer("dormindo:", celular.shell("dumpsys deviceidle get deep; dumpsys power | grep -m1 mWakefulness="));
  await ate("marcou sozinho", temAviso(/^Duna foi para Já vi:/), 420);
  dizer("ainda dormindo:", celular.shell("dumpsys deviceidle get deep"));
  conferir("está em Já vi", (await naLista("filme-438631")).estado === "visto");
  conferir("o aviso fixo saiu", !avisos().some((a) => / na TV: /.test(a)), avisos().join(" | "));
  celular.shell("dumpsys deviceidle unforce; dumpsys battery reset; input keyevent WAKEUP; wm dismiss-keyguard");
  await tocarNoAviso("Duna foi para Já vi", /^Desfazer$/);
  await ate("desfez", async () => (await naLista("filme-438631")).estado === "quero", 20);
  conferir("o aviso saiu com o Desfazer", !avisos().some((a) => /Já vi/.test(a)));
  celular.shell("cmd statusbar collapse");

  /* A TV que se apaga, e o Parar no aviso. */
  tv.shell("input keyevent HOME");
  await chromeNaFrente();
  await tocarNaPagina(/^Vou ver na TV$/);
  await ate("começou de novo", temAviso(/^Duna na TV:/), 40);
  tv.shell("input keyevent SLEEP");
  await ate("sabe que a TV apagou", async () => (await dono("GET", "ajudante")).naTv?.texto, 80);
  await tocarNoAviso("Duna na TV", /^Parar$/);
  await ate("parou", () => !avisos().some((a) => / na TV: /.test(a)), 30);
  celular.shell("cmd statusbar collapse");
  tv.shell("input keyevent WAKEUP");

  /* Reiniciado, o celular volta a olhar sem ninguém abrir nada. */
  const { noticia } = await ajudante();
  celular.adb("reboot");
  await esperar(20_000);
  await ate("reiniciou", () => {
    try {
      return celular.shell("getprop sys.boot_completed") === "1";
    } catch {
      return false;
    }
  }, 300);
  tunel();
  dizer("no Wi-Fi:", await ligarOWifi());
  tv.shell("am start -n quero.ver.tocador/.Tocador --es titulo Dark --ei posicao 0 --ei duracao 3000");
  await ate("olhou sozinho depois de reiniciar", async () => (await ajudante()).noticia > noticia, 240);

  /* Desligar pelo aplicativo. */
  celular.shell(`input keyevent WAKEUP; wm dismiss-keyguard; am start -n ${AJUDANTE}/.Tela`);
  await celular.achar("Tudo ligado", 60);
  celular.shell("input swipe 500 1500 500 500");
  await celular.tocar(/^Desligar o ajudante$/);
  await celular.achar("Falta ligar ao Quero Ver");
  celular.foto("desligado");
  await ate("o servidor sabe que desligou", async () => !(await ajudante()), 15);

  /* O assinado, que é o que vai para os celulares, instala, abre e só aceita um Quero Ver com https. Para o Android ele não é o mesmo dos testes, que sai antes. */
  celular.adb("uninstall", AJUDANTE);
  celular.adb("install", join(PRONTOS, `ajudante-${versaoPronta()}.apk`));
  const convidar = (outraCasa) => celular.shell(`am start -a android.intent.action.VIEW -d 'quero-ver-ajudante://ligar?casa=${outraCasa}&convite=nenhum' ${AJUDANTE}`);
  convidar(casa.endereco);
  await celular.achar("Falta ligar ao Quero Ver");
  convidar("https://quero-ver.example");
  await celular.achar("O que a TV mostra vai só para o seu Quero Ver: quero-ver.example.");
  celular.foto("o assinado");
} catch (erro) {
  falhas++;
  dizer("PAROU:", erro);
  dizer("no celular:", celular.escrito());
  dizer("na página:", portaDoChrome(), await naPagina(() => document.body.innerText.replace(/\s+/g, " ").slice(0, 900)).catch((e) => `${e} ${e.cause}`));
  dizer("na TV:", tv.escrito());
  dizer("avisos:", avisos().join(" | "));
  celular.foto("celular parou");
  tv.foto("tv parou");
}
dizer("registro do ajudante:\n" + celular.shell("logcat -d -s QueroVer:V AndroidRuntime:E | tail -60"));
dizer(falhas ? `${falhas} falhas` : "tudo certo");
process.exit(falhas ? 1 : 0);
