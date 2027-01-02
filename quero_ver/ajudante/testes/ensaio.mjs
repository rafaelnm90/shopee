/**
 * O caminho do ajudante, com um celular e uma Google TV emulados e o Quero Ver do testes/casa.mjs: baixar, instalar, ligar e
 * digitar o código. Daí ele segue por um de quatro trechos, porque inteiro levaria mais de uma hora:
 * - "tvs": ver um filme curto na TV com o celular bloqueado, desfazer, acordar a TV com o toque, pôr também uma LG de mentira, ler o nome
 *   do que passa nela numa foto da tela, abrir um filme nela, dar um nome a ela, desligá-la e ligá-la pela chave, pôr um Fire TV de mentira
 *   que está com a depuração desligada, ler o que está escrito na tela dele, usar o controle remoto dele, passar uma mistura nele, tirar as
 *   duas e desligar o ajudante;
 * - "tempo": apertar as teclas do controle da TV no alto das notificações e no cartão, também na que não diz em que aplicativo está, ligar
 *   a leitura em tempo real dela, que ele percebe sozinho, respondendo à pergunta que ela faz, deixar a TV passar uma mistura sozinha, com
 *   uma pausa mais comprida que o episódio, e ligar de novo a que esqueceu o celular;
 * - "alto": ver o controle da TV aparecer sozinho no alto das notificações, tirá-lo de lá e pô-lo de volta, deixá-lo em pausa por mais
 *   tempo do que o Android guarda um tocador parado, usá-lo na tela bloqueada e desligar a TV pelo timer, com o celular dormindo;
 * - "versoes": usar o controle remoto inteiro da TV, ligar a chave de perguntar antes de marcar, trocar-se três vezes por uma versão nova,
 *   ser fechado à força e voltar a acordar, reiniciar e, no fim, abrir o aplicativo assinado, o da pasta pronto/.
 * Quem liga os dois e abre as portas entre eles é o quero_ver_ajudante.yml.
 *
 * A porta 5555 desta máquina tem de estar livre: no "tempo", é por ela que a depuração da TV passa a atender quando a pessoa a liga.
 *
 * Uso: TRECHO=tvs node ensaio.mjs CELULAR TV AJUDANTE.apk SEGUNDO.apk TERCEIRO.apk QUARTO.apk, os dois primeiros pelo nome que o
 * adb lhes dá e, os outros, as versões 101 a 104 dele, com a mesma assinatura: o servidor trata as antigas de outro jeito, e estas
 * são sempre mais novas que a de verdade. O tocador.apk e o leitor.apk, das pastas daqui, ficam na pasta de onde se roda.
 */

import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import net from "node:net";
import { networkInterfaces } from "node:os";
import { join } from "node:path";
import { PRONTOS, versaoPronta } from "../../ferramentas/empacotar.mjs";
import { VER_EM_TEMPO_REAL } from "../../servidor/controle.js";
import { minutos } from "../../servidor/vendo.js";
import { abrirCasa } from "../../testes/casa.mjs";
import { SENHA, primeiraVez } from "../../testes/celular.mjs";
import { LEITOR, aparelho, dizer, esperar } from "./aparelho.mjs";
import { abrirFireFechado, abrirLg, abrirSamsung } from "./tvs_de_mentira.mjs";

const { _android } = createRequire(import.meta.url)("playwright");
const [, , CELULAR, TV, APK, ...SEGUINTES] = process.argv;
const PORTA = 8787;
const AJUDANTE = "quero.ver.ajudante";
const { TRECHO } = process.env;
if (!["tvs", "tempo", "alto", "versoes"].includes(TRECHO)) throw new Error("falta dizer o TRECHO: tvs, tempo, alto ou versoes");
const NOS_DA_TV = "Ajustes desta TV";
const PORTA_DO_CHROME = 9333;
const celular = aparelho(CELULAR);
/** O mesmo celular, com a gaveta aberta ou a tela bloqueada: a barra do controle da TV, que fica nelas, anda sem parar. */
const gaveta = aparelho(CELULAR, { mexe: true });
const tv = aparelho(TV);
let falhas = 0;
function conferir(oQue, certo, ...mais) {
  if (!certo) falhas++;
  dizer(certo ? "certo:" : "ERRADO:", oQue, ...mais);
}
/** Espera a `funcao` dar algo que valha, olhando de 3 em 3 segundos ou de tanto em tanto. Sem isso, a parte do caminho acaba ali. */
async function ate(oQue, funcao, segundos, deQuantoEmQuanto = 3000) {
  for (const fim = Date.now() + segundos * 1000; Date.now() < fim; await esperar(deQuantoEmQuanto)) {
    const deu = await funcao();
    if (deu) return dizer("certo:", oQue, deu);
  }
  throw new Error(`${oQue}: nada em ${segundos} s`);
}
/** Os avisos do ajudante que estão no celular, "título: texto". */
const avisos = () => celular.shell("dumpsys notification --noredact").split(/NotificationRecord\(/).slice(1).filter((r) => r.includes(`pkg=${AJUDANTE}`))
  .map((r) => [r.match(/android\.title=\w+ \((.*)\)/)?.[1], r.match(/android\.text=\w+ \((.*)\)/)?.[1]].join(": "));
const temAviso = (qual) => () => avisos().find((a) => qual.test(a));
/** O número do estado de um tocador, no Android. */
const EM_PAUSA = 2;
const TOCANDO = 3;
/**
 * O controle da TV no alto das notificações, como o Android o conhece, ou null: {dizeres, tocando, ponto}. Os `dizeres` são o título e a
 * linha de baixo, "Duna, HBO Max · TV da sala", e o `ponto`, os milésimos de segundo do vídeo na última olhada.
 */
function noAlto() {
  const [, dele] = celular.shell("dumpsys media_session").split(`package=${AJUDANTE}`);
  if (!dele) return null;
  const [, estado, ponto] = dele.match(/state=PlaybackState \{state=(?:\w+\()?(\d)\)?, position=(-?\d+)/) || [];
  const dizeres = dele.match(/metadata:.*description=(.*), null/)?.[1].replaceAll("\u00a0", " ");
  return { dizeres, tocando: Number(estado) === TOCANDO, ponto: Number(ponto) };
}
/** Se ele diz isto, tocando ou, com o `tocando` false, em pausa. */
const oAlto = (qual, tocando = true) => () => {
  const controle = noAlto();
  return controle && qual.test(controle.dizeres) && controle.tocando === tocando && JSON.stringify(controle);
};
/** A tela que está na frente no celular. No meio de uma troca de tela, o Android não diz nenhuma: aí se pergunta de novo. */
async function naFrente() {
  for (let vez = 1; ; vez++) {
    const qual = celular.shell("dumpsys activity activities | grep -m1 -i topResumedActivity; true");
    if (qual || vez === 5) return qual;
    await esperar(1000);
  }
}

const PRIMEIRA = 101;
const aplicativo = { corpo: readFileSync(APK), versao: PRIMEIRA };
const casa = await abrirCasa({ porta: PORTA, aplicativo });
/** O Quero Ver passa a ter a versão seguinte do ajudante. */
const sairVersao = () => Object.assign(aplicativo, { corpo: readFileSync(SEGUINTES[aplicativo.versao - PRIMEIRA]), versao: aplicativo.versao + 1 });
// Um filme de seis minutos: o fim dele dá para esperar.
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

/** Acha `oQue` na tela do ajudante, também no que só aparece rolando. */
async function rolarAte(oQue, segundos = 40) {
  for (const fim = Date.now() + segundos * 1000; Date.now() < fim; celular.shell("input swipe 500 700 500 2200 100; input swipe 500 700 500 2200 100")) {
    for (let vez = 1; vez <= 4; vez++) {
      const no = await celular.achar(oQue, 2).catch(() => null);
      if (no) return no;
      celular.shell("input swipe 500 1700 500 900 600");
    }
  }
  throw new Error(`o ajudante não mostrou ${oQue}`);
}
const tocarRolando = async (oQue, segundos) => celular.tocarEm(await rolarAte(oQue, segundos));

const chromeNaFrente = async () => (celular.shell("am start -n com.android.chrome/com.google.android.apps.chrome.Main"), esperar(2500));

/** A porta que o Chrome abre a quem programa. O nome dela muda com o jeito como ele foi aberto; as de outros aplicativos acabam com um número. */
const portaDoChrome = () => celular.shell("cat /proc/net/unix").match(/[^\s@]*devtools_remote$/m)?.[0];

/** As páginas do Quero Ver abertas no Chrome do celular, por essa porta. */
async function paginasAbertas() {
  celular.adb("forward", `tcp:${PORTA_DO_CHROME}`, `localabstract:${portaDoChrome()}`);
  const abas = await (await fetch(`http://127.0.0.1:${PORTA_DO_CHROME}/json/list`, { signal: AbortSignal.timeout(5000) })).json();
  return abas.filter((a) => a.type === "page" && a.url.startsWith(casa.endereco));
}

/**
 * Roda `funcao` dentro da página do Quero Ver aberta no celular. A leitura da tela do Android às vezes só enxerga a barra do
 * Chrome, e com o Playwright a página se acharia sempre à vista.
 */
async function naPagina(funcao, ...args) {
  const linha = new WebSocket((await paginasAbertas())[0].webSocketDebuggerUrl);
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

/**
 * O que a pessoa lê na página como `oQue`, trazido para o meio dela, com o lugar na tela do celular. O que ainda está chegando na
 * página empurra o que já está nela, e ler a tela do Android demora: só vale o lugar que se repete. Dali em diante, a página
 * anota onde sente o dedo, e o que cair fora do alvo não aperta nada.
 */
async function acharNaPagina(oQue, segundos = 90) {
  let porque, antes;
  for (const ate = Date.now() + segundos * 1000; Date.now() < ate; await esperar(700)) {
    try {
      const fim = fimDaPagina();
      const achado = await naPagina((fonte) => {
        const QUAIS = "a, button, p, strong";
        const lido = (no) => (no.getAttribute("aria-label") || no.innerText).replace(/\s+/g, " ").trim();
        const serve = (no) => Boolean(no) && new RegExp(fonte).test(lido(no));
        const no = [...document.querySelectorAll(QUAIS)].find((n) => n.checkVisibility() && serve(n));
        if (!no) return null;
        no.scrollIntoView({ block: "center" });
        window.pararDeSentir?.abort();
        window.pararDeSentir = new AbortController();
        window.sentiu = [];
        for (const tipo of ["pointerdown", "click"])
          addEventListener(tipo, (evento) => {
            if (!evento.isTrusted) return;
            const certo = serve(evento.target.closest(QUAIS));
            window.sentiu.push({ tipo, certo, x: evento.clientX, y: evento.clientY });
            if (certo) return;
            evento.preventDefault();
            evento.stopImmediatePropagation();
          }, { capture: true, signal: window.pararDeSentir.signal });
        const { x, y, width, height } = no.getBoundingClientRect();
        return { texto: lido(no), x: x + width / 2, y: y + height / 2, altura: innerHeight, escala: devicePixelRatio };
      }, oQue.source);
      // A altura conta de baixo para cima: em cima, a barra do Chrome entra e sai.
      const lugar = achado && { ...achado, naTela: { x: Math.round(achado.x * achado.escala), y: Math.round(fim + (achado.y - achado.altura) * achado.escala) } };
      if (lugar && JSON.stringify(lugar) === antes) return lugar;
      antes = JSON.stringify(lugar);
    } catch (erro) {
      porque = erro;
    }
  }
  throw new Error(`a página não tem ${oQue}`, { cause: porque });
}

/** Quanto a página sentiu o dedo fora de onde ele foi posto, na última vez que ele errou. */
let desvio = { x: 0, y: 0 };
/** Toca no que a pessoa lê na página como `oQue`. O dedo que a página sente fora dele ensina o lugar certo, e vai de novo. */
async function tocarNaPagina(oQue) {
  for (let vez = 1; vez <= 4; vez++) {
    const { texto, x, y, escala, naTela } = await acharNaPagina(oQue);
    await celular.tocarEm({ x: naTela.x + desvio.x, y: naTela.y + desvio.y });
    // A página que não responde deu lugar ao aplicativo que o toque abriu.
    const sentiu = await naPagina(() => window.sentiu).catch(() => null);
    if (!sentiu || sentiu.some((s) => s.tipo === "click" && s.certo)) return;
    dizer(`o toque ${vez} em "${texto}" não valeu:`, JSON.stringify({ x, y, naTela, desvio, sentiu }));
    const [dedo] = sentiu;
    if (dedo && !dedo.certo) desvio = { x: desvio.x + Math.round((x - dedo.x) * escala), y: desvio.y + Math.round((y - dedo.y) * escala) };
  }
  throw new Error(`a página não sentiu o toque em ${oQue}`);
}

/**
 * O celular emulado às vezes liga sem entrar no Wi-Fi dele ou, depois de reiniciar, ganha o endereço e não o caminho, ou só o
 * caminho do IPv6; e é pelo do IPv4 que o ajudante fala com a TV. Devolve o que ele ganhou.
 */
async function ligarOWifi() {
  const caminho = () => celular.shell("ip route show table all dev wlan0 | grep '^default via 10[.]'; true");
  for (let vez = 1; vez <= 5; vez++) {
    for (const fim = Date.now() + 25_000; Date.now() < fim; await esperar(2000)) if (caminho()) return caminho();
    dizer("sem Wi-Fi:", redes());
    celular.shell("svc wifi disable; sleep 2; svc wifi enable; sleep 3; cmd wifi connect-network AndroidWifi open; true");
  }
  return "não entrou";
}

/** As redes do celular, como o Android as vê e como o sistema por baixo dele as usa. */
const redes = () => celular.shell("dumpsys connectivity | grep -o 'NetworkAgentInfo{.*' | cut -c1-900; ip route show table all | grep '^default\\|^10\\.'; true");

/** O que o Android sabe dos avisos que a gaveta não mostra: de quem são, se a barra do celular está ligada a eles e o que ela disse. */
const contaDosAvisos = () => celular.shell([
  "dumpsys notification --noredact | grep -E '^ +NotificationRecord|Live notification listeners|systemui.*(Listener|enabled)' | cut -c1-230 | head -20",
  `dumpsys notification --noredact | grep -A 45 'NotificationRecord(.*pkg=${AJUDANTE}' | grep -E 'mHidden|mImportance=|mIntercept|suspend|visib|flags=|seen' | cut -c1-200 | head -20`,
  "logcat -d -v time | grep -iE 'inflat|NotificationListener|NotifCollection|NotifPipeline|HeadsUp|ANR in|Process com.android.systemui|Start proc.*systemui' | grep -v uiautomator | cut -c1-260 | tail -50",
].join("; echo ----; "));

/**
 * Abre a gaveta e devolve o lugar do `aviso` nela. Aberta logo depois de o celular acordar, ela às vezes vem vazia, com o aviso lá.
 * E a barra do celular emulado, que às vezes trava ao ligar, pode não mostrar aviso de ninguém: aí ela começa de novo.
 */
async function abrirAGaveta(aviso, vezes = 3) {
  celular.shell("cmd statusbar collapse; sleep 1; cmd statusbar expand-notifications");
  await esperar(2500);
  try {
    return await gaveta.achar(aviso, 12);
  } catch (erro) {
    if (vezes === 1) throw erro;
    dizer("a gaveta veio sem o aviso:", gaveta.escrito());
    if (vezes === 2) {
      dizer("os avisos, para o Android:\n" + contaDosAvisos());
      celular.shell("am crash com.android.systemui");
      await esperar(12000);
    }
    return abrirAGaveta(aviso, vezes - 1);
  }
}

/**
 * Toca num botão de um aviso. Na gaveta, só o primeiro aviso mostra os botões: os outros se abrem puxando para baixo. Quando há
 * vários do ajudante, eles vêm num monte: a primeira puxada abre o monte e, a segunda, o aviso.
 */
async function tocarNoAviso(aviso, qual) {
  let lugar = await abrirAGaveta(aviso);
  dizer("avisos:", gaveta.escrito());
  celular.foto("avisos");
  for (let vez = 1; vez <= 2 && !gaveta.tela().some((no) => qual.test(no.texto)); vez++) {
    if (vez > 1) lugar = await gaveta.achar(aviso, 12);
    celular.shell(`input swipe ${lugar.x} ${lugar.y} ${lugar.x} ${lugar.y + 500} 300`);
    await esperar(2000);
  }
  await gaveta.tocar(qual, 20);
}

/* O controle do alto, na gaveta e na tela bloqueada: é o tocador de música do Android, com os nomes que ele dá a cada lugar. */
const NO_ALTO = ({ id }) => id === "com.android.systemui:id/header_title";
const DO_MEIO = ({ id }) => id === "com.android.systemui:id/actionPlayPause";
/** Um dos outros botões dele, pelo nome. Ao que pausa e toca, quem dá o nome é o Android. */
const botaoDoAlto = (nome) => ({ texto, id }) => texto === nome && id.startsWith("com.android.systemui:id/action");
/** Abre a gaveta e toca neste botão do controle. */
async function tocarNoAlto(qual) {
  await abrirAGaveta(NO_ALTO);
  await gaveta.tocar(qual, 20);
}
/** Ele aberto na gaveta, nos dois temas do celular: os botões todos à vista, e ele acima dos avisos de qualquer aplicativo. */
async function conferirNaGaveta(nome, botoes) {
  for (const [tema, noite] of [["escuro", "yes"], ["claro", "no"]]) {
    celular.shell(`cmd uimode night ${noite}`);
    const titulo = await abrirAGaveta(NO_ALTO);
    celular.foto(`o controle no alto, no tema ${tema}`);
    const tela = gaveta.tela();
    conferir(`o controle no tema ${tema}`, titulo.texto === nome && [DO_MEIO, ...botoes.map(botaoDoAlto)].every((qual) => tela.some(qual)), gaveta.escrito());
    const outros = tela.filter(({ id }) => id === "android:id/title");
    conferir("ele está acima dos avisos", outros.every(({ alto }) => alto > titulo.embaixo), outros.map(({ texto }) => texto).join(" | "));
  }
  celular.shell("cmd statusbar collapse");
}

/**
 * O celular que acabou de ligar ainda arruma a casa por uns minutos: antes disso, os toques se perdem, e o Android diz que a barra dele não
 * responde. Devolve quanto trabalho ele tem quando sossega, pela conta do próprio sistema.
 */
async function esperarSossegar() {
  const carga = () => Number(celular.shell("cut -d' ' -f1 /proc/loadavg"));
  for (const fim = Date.now() + 240_000; Date.now() < fim; await esperar(5000)) {
    const aguarde = celular.tela().find(({ texto }) => /^(Aguarde|Wait)$/.test(texto));
    if (aguarde) {
      dizer("o Android se atrasou:", celular.escrito());
      await celular.tocarEm(aguarde);
    } else if (carga() < 4) break;
  }
  return carga();
}

/** O Chrome novo em folha faz as perguntas dele antes de mostrar a primeira página. Os avisos, quem já o usa já respondeu. */
async function estrearOChrome() {
  celular.shell("pm grant com.android.chrome android.permission.POST_NOTIFICATIONS");
  await chromeNaFrente();
  for (const fim = Date.now() + 60_000; Date.now() < fim; await esperar(1500)) {
    const tela = celular.tela();
    if (tela.some((no) => /Personalizar e controlar o Google Chrome/.test(no.texto))) return;
    // O Aguarde é do recado do Android que se atrasou, como no instalar().
    const pular = tela.find((no) => /^(Usar sem uma conta|Continuar sem uma conta|Agora não|Não, obrigado|Entendi|Mais|Aguarde|Wait)$/i.test(no.texto));
    if (pular) await celular.tocarEm(pular);
  }
  dizer("o Chrome ficou em:", celular.escrito());
}

/** Passa pelas telas do celular até o aplicativo estar instalado, como a pessoa faria. */
async function instalar() {
  let permitido = 0;
  const passos = [
    // A máquina emprestada às vezes se atrasa, e o Android tampa a tela para dizer que algo dele demorou.
    [/^(Aguarde|Wait)$/],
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

/** As últimas linhas do registro de um aparelho que `serve` aceita e `sobra` não, separadas aqui: o grep dele às vezes cai no meio. */
function doRegistro(qual, serve, sobra, quantas) {
  const linhas = qual.adb("logcat", "-d", "-v", "time").toString().split("\n");
  return linhas.filter((linha) => serve.test(linha) && !sobra.test(linha)).slice(-quantas).map((linha) => linha.slice(0, 260)).join("\n");
}

/** O que o Android fez com as telas do ajudante: quando as criou, as refez e as fechou. */
const daTela = () => celular.shell("logcat -b events -d -v time | grep -E 'wm_.*quero.ver.ajudante' | tail -30 | cut -c1-200");

/**
 * Uma parte do caminho. A que falha conta o que havia nas telas, e as seguintes ainda são conferidas: uma rodada leva uns
 * quinze minutos. Devolve se ela chegou ao fim.
 */
async function parte(nome, fazer) {
  dizer(`== ${nome}`);
  try {
    await fazer();
    return true;
  } catch (erro) {
    falhas++;
    dizer("PAROU:", erro);
    dizer("no celular:", gaveta.tela().filter(({ texto }) => texto).map(({ texto, id }) => `${id.split("/").at(-1)}=${texto}`).join(" | ").slice(0, 3000));
    dizer("no alto dele:", JSON.stringify(noAlto()));
    dizer("na página:", portaDoChrome(), await naPagina(() => document.body.innerText.replace(/\s+/g, " ").slice(0, 900)).catch((e) => `${e} ${e.cause}`));
    dizer("no servidor:", JSON.stringify(await dono("GET", "ajudante").catch(String)));
    dizer("na TV:", tv.escrito());
    dizer("avisos:", avisos().join(" | "));
    dizer("redes:", redes());
    dizer("no registro:\n" + doRegistro(celular, /QueroVer|PackageInstaller|quero\.ver\.ajudante|[EF]\/AndroidRuntime/, /adbd|dumpsys|uiautomator|AccessibilityNodeInfoDumper/, 60));
    dizer("o que o Android fez com as telas dele:\n" + daTela());
    dizer("no registro da TV:\n" + doRegistro(tv, /remote|uinput|PowerManager|keycode|quero\.ver/i, /uiautomator|dumpsys/, 120));
    celular.foto("celular parou");
    tv.foto("tv parou");
    celular.shell("cmd statusbar collapse; input keyevent WAKEUP; wm dismiss-keyguard");
    return false;
  }
}

await parte("baixar e instalar pelo Chrome", async () => {
  tunel();
  dizer("Android", celular.shell("getprop ro.build.version.release"), "e", tv.shell("getprop ro.build.version.release"), "|", celular.shell("getprop persist.sys.locale"));
  dizer("Chrome", celular.shell("dumpsys package com.android.chrome | grep -m1 versionName"), "|", await ligarOWifi());
  // O registro de cada um guarda pouco, e o que se quer saber dele, quando algo falha, é de minutos antes.
  for (const qual of [celular, tv]) qual.adb("logcat", "-G", "8M");
  tv.adb("install", "-r", "tocador.apk");
  celular.adb("push", "leitor.apk", LEITOR);
  dizer("o celular sossegou com", await esperarSossegar());
  const lido = gaveta.escrito();
  if (!lido) throw new Error(`o leitor não leu: ${celular.shell(`${gaveta.ler} /sdcard/tela.xml 2>&1; true`)}`);
  conferir("o leitor da gaveta lê o mesmo que o do Android", [lido, gaveta.escrito()].includes(celular.escrito()), lido);

  /* O Quero Ver no Chrome do celular. O Playwright só o deixa pronto: com ele, a página se acha sempre à vista, e não perceberia a volta de outro aplicativo. */
  await estrearOChrome();
  const contexto = await (await _android.devices()).find((d) => d.serial() === CELULAR).launchBrowser();
  const pagina = contexto.pages()[0] || (await contexto.newPage());
  pagina.setDefaultTimeout(30_000);
  // O Chrome do Android 16 já tem outra guia, e a que fica atrás dela não recebe toque nenhum.
  await pagina.bringToFront();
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
  await instalar();
  await contexto.close().catch(() => {});
  await celular.achar(/^App instalado/, 20);
  celular.foto("instalado");
  await celular.tocar(/^Concluído$/, 5);
});
if (falhas) celular.adb("install", "-r", APK);

/** O código que a TV mostra para se ligar ao celular. */
const oCodigo = async () => (await tv.achar(/^[0-9A-F]( ?[0-9A-F]){5}$/i)).texto.replaceAll(" ", "");

// O Chrome, que o Android fechou na instalação, abre de novo na mesma página.
const ligou = await parte("ligar: o convite, a TV, o código e as permissões", async () => {
  // O celular emulado acha que tem um teclado de verdade, e não abriria o da tela.
  celular.shell("settings put secure show_ime_with_hard_keyboard 1");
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
  celular.foto("o código");
  const codigo = await oCodigo();
  tv.foto("codigo na TV");
  // Primeiro um código errado, e depois o certo.
  celular.shell(`input text ${codigo.replace(/.$/, (n) => (n === "0" ? "1" : "0"))}`);
  await celular.tocar(/^Pronto$/);
  await celular.achar("Não é esse código");
  celular.foto("codigo errado");
  celular.shell(`input text ${codigo}`);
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

  await tocarRolando(/^Voltar ao Quero Ver$/);
  await esperar(3000);
  dizer("nos ajustes:", (await acharNaPagina(/\(este celular\)/)).texto);
  celular.foto("ajustes ligado");
});

/**
 * Se ele conta este título, que toca na TV: quem o diz é o servidor, e o controle do alto mostra o mesmo. A TV emulada conta pelo Cast o
 * que passa em qualquer aplicativo, também sem a leitura ligada. A de verdade, só nos que deixam.
 */
const contando = (nome) => async () => {
  const { naTv } = await dono("GET", "ajudante");
  return naTv?.nela && [naTv.titulo, naTv.episodio].filter(Boolean).join(" ") === nome && oAlto(new RegExp(`^${nome}, `))();
};
/** A página do Duna na HBO Max sai do Wikidata, que daqui é o de verdade: se ele não responder, quem o põe na TV é a pessoa. */
const CHAMADO = /^Duna: .*(está abrindo a página do filme na HBO Max|Entre na HBO Max com o controle)/;
const vendo = ligou && TRECHO === "tvs" && await parte("o Vamos assistir", async () => {
  await tocarNaPagina(/^Minha lista$/);
  await tocarNaPagina(/^Duna,/);
  await tocarNaPagina(/^Vamos assistir$/);
  celular.foto("ficha chamando");
  await esperar(1500);
  const segue = await naFrente();
  conferir("o Chrome segue na frente", /chrome/.test(segue), segue);
  await ate("o ajudante começou", temAviso(CHAMADO), 60);
  tv.shell("am start -n quero.ver.tocador/.Tocador --es titulo Duna --ei posicao 0 --ei duracao 360");
  await ate("contando", contando("Duna"), 90);
  dizer("na ficha:", (await acharNaPagina(/\d min de 6 min\. Marco sozinho quando acabar/, 150)).texto);
  celular.foto("ficha contando");
  celular.shell("cmd statusbar expand-notifications");
  await esperar(2000);
  celular.foto("o controle no alto");
  celular.shell("cmd statusbar collapse");
});

// O celular bloqueado e parado, como quem o largou no sofá.
if (vendo) {
  await parte("marcar sozinho, com o celular dormindo, e desfazer", async () => {
    celular.shell("input keyevent SLEEP; dumpsys battery unplug; dumpsys deviceidle enable all > /dev/null; dumpsys deviceidle force-idle");
    dizer("dormindo:", celular.shell("dumpsys deviceidle get deep; dumpsys power | grep -m1 mWakefulness="));
    await ate("marcou sozinho", temAviso(/^Duna foi para Já vi:/), 540);
    dizer("ainda dormindo:", celular.shell("dumpsys deviceidle get deep"));
    conferir("está em Já vi", (await naLista("filme-438631")).estado === "visto");
    conferir("o aviso fixo saiu", !avisos().some((a) => / na TV: /.test(a)), avisos().join(" | "));
    celular.shell("dumpsys deviceidle unforce; dumpsys battery reset; input keyevent WAKEUP; wm dismiss-keyguard");
    await tocarNoAviso("Duna foi para Já vi", /^Desfazer$/);
    await ate("desfez", async () => (await naLista("filme-438631")).estado === "quero", 20);
    conferir("o aviso saiu com o Desfazer", !avisos().some((a) => /Já vi/.test(a)));
    celular.shell("cmd statusbar collapse");
    // O Quero Ver ficou aberto por baixo dos avisos: ele mostra o que mudou sem a pessoa sair dele.
    dizer("na ficha, por baixo dos avisos:", (await acharNaPagina(/^Vamos assistir$/, 40)).texto);
  });
}

/** O ajudante na frente, no alto da tela dele. */
async function abrirOAjudante() {
  celular.shell(`input keyevent WAKEUP; wm dismiss-keyguard; am start -n ${AJUDANTE}/.Tela`);
  await celular.achar("Tudo ligado", 60);
}
/** Troca o nome de uma TV na tela do ajudante e, da que não conta em qual Wi-Fi está, diz qual é o `wifi`. */
async function darNome(tv, nome, wifi) {
  await tocarRolando(tv);
  await celular.achar(NOS_DA_TV);
  celular.foto("os ajustes da TV");
  await celular.tocar("Nome da TV");
  await esperar(1500);
  // O de antes fica escolhido no toque: o que se digita vai no lugar dele.
  celular.shell(`input text ${nome}`);
  // O Enter do teclado passa ao lugar seguinte e, no último, vale pelo Pronto.
  if (wifi) celular.shell(`input keyevent ENTER; input text ${wifi}`);
  celular.foto("os nomes escritos");
  celular.shell("input keyevent ENTER");
  await celular.achar(new RegExp(`^${nome}$`));
  if (wifi) await celular.achar(`Wi-Fi ${wifi}`);
  await ate("o servidor sabe o nome", async () => (await ajudante()).tv.includes(nome) && nome, 20);
}
const chaves = () => celular.tela().filter((no) => no.classe === "Switch");
/** As chaves, quando os cartões param de mudar de tamanho: o que cada TV conta chega depois da tela. */
async function chavesParadas() {
  for (let antes = "", vez = 0; vez < 15; vez++) {
    const agora = chaves();
    if (agora.length && JSON.stringify(agora) === antes) return agora;
    antes = JSON.stringify(agora);
    await esperar(1500);
  }
  throw new Error("os cartões não param de mudar");
}
/** O sinal na frente do que se diz da TV tem a cor que o servidor mandou. */
async function conferirSinal(oQue, cor) {
  // A tela que ainda rola tem os pontos em outro lugar.
  await esperar(1500);
  const no = await celular.achar(oQue);
  const quantos = celular.pontosDaCor(no, cor);
  conferir(`o sinal ${cor} em "${no.texto}"`, quantos > 200, quantos, "pontos");
}
/** Leva o celular à tela inicial e espera por ela. A tecla Início volta antes, e o que se abre logo em seguida o Android pode descartar. */
const AO_INICIO = "am start -W -a android.intent.action.MAIN -c android.intent.category.HOME";
/** O toque no Quero Ver chama o ajudante com a hora dele. */
const chamarOAjudante = (em) => celular.shell(`input keyevent WAKEUP; wm dismiss-keyguard; ${AO_INICIO}; am start -a android.intent.action.VIEW -d 'quero-ver-ajudante://acompanhar?em=${em}'`);
/** A pessoa quer ver o Duna, neste streaming e com este endereço, na TV que o abrir. */
async function vamosAssistir(s, nome, link) {
  const em = Date.now();
  await dono("PUT", "vendo", { em, t: await naLista("filme-438631"), servicos: [{ s, nome }], partes: [{ ms: 360_000 }], abrir: { s, link } });
  chamarOAjudante(em);
}
/** Na TV de verdade, quem abre o endereço é o streaming; aqui, o tocador. */
const SITE = "tocador.example";
const oEnderecoDe = (titulo, segundos) => `https://${SITE}/ver?titulo=${encodeURIComponent(titulo)}&duracao=${segundos}`;
/** Os streamings já têm a licença de abrir os endereços deles. */
const deixarAbrir = () => tv.shell(`pm set-app-links-allowed --user 0 --package quero.ver.tocador true; pm set-app-links-user-selection --user 0 --package quero.ver.tocador true ${SITE}`);
/** Põe na lista estas séries, [[número, título]…], todas na Netflix, e as devolve. */
async function porAsSeries(...quais) {
  const series = quais.map(([tmdb, titulo]) => ({
    id: `serie-${tmdb}`, tmdb, tipo: "serie", titulo, duracao: 2, porTemporada: [[1, 10]], estado: "quero", adicionado: 1, onde: { assinatura: [{ s: "netflix", nome: "Netflix" }] },
  }));
  await dono("POST", "trocar", { desde: 0, mudancas: series.map((t) => ({ id: `titulos/${t.id}`, dados: t, mudou: Date.now() })) });
  return series;
}
/** Toca tantas vezes seguidas na tecla que está neste lugar da tela, sem esperar entre uma e outra. */
const tocarSeguido = ({ x, y }, vezes) => celular.shell(Array(vezes).fill(`input tap ${x} ${y}`).join("; "));
/** Se as `teclas` do controle da TV estão todas à vista e inteiras: elas são redondas, e a que sai cortada fica mais baixa do que larga. */
function temAsTeclas(teclas) {
  const tela = celular.tela();
  const lugares = teclas.map((tecla) => tela.find(({ texto }) => texto === tecla));
  return lugares.every((no) => no && Math.abs(no.direita - no.esquerda - (no.embaixo - no.alto)) <= 2);
}
/** O mesmo no cartão da TV, rolando até a linha delas caber na tela: a que o cartão cortasse não ficaria inteira em lugar nenhum. */
async function oCartaoTemAsTeclas(teclas) {
  await rolarAte(/^Ver em tempo real$/, 60);
  for (let vez = 0; vez < 4; vez++) {
    if (temAsTeclas(teclas)) return true;
    celular.shell("input swipe 500 1100 500 1400 600");
    await esperar(800);
  }
  return temAsTeclas(teclas);
}
/** A pessoa toca em Cancelar na ficha do Duna: ele para de o contar, e o controle sai do alto, porque o que passa na TV já não é dela. */
async function cancelarODuna() {
  await dono("PUT", "vendo", { t: null, id: "filme-438631" });
  await ate("parou de contar", () => !noAlto() && "nada no alto", 60);
}
/** O tocador fechado de vez não conta mais o que tocava. */
const fecharOTocador = () => tv.shell("am force-stop quero.ver.tocador; input keyevent HOME");
/** Se a TV emulada está dormindo. */
const dormiu = () => tv.shell("dumpsys power | grep -m1 mWakefulness=").match(/Asleep|Dozing/)?.[0];
/** Ela dorme, e o controle dela já sabe. */
async function dormirATv() {
  tv.shell("input keyevent SLEEP");
  await ate("a TV dormiu", dormiu, 30);
  await esperar(3000);
}
/** Quantas vezes a TV já respondeu ao celular que lhe pediu para abrir algo. */
const respostasDaTv = () => Number(celular.shell("logcat -d -s QueroVer | grep -c 'ao abrir, a TV disse'; true"));
const tocaNaTv = (titulo) => () => tv.shell("dumpsys media_session | grep -o 'description=[^,]*'; true").split("\n").find((d) => d.includes(titulo));
/** Como o tocador da TV está, pelo que ele diz ao Android dela: {estado, ponto}, o número do estado e os milissegundos de vídeo. */
function noTocador() {
  const [, estado, ponto] = tv.shell("dumpsys media_session").split("package=quero.ver.tocador")[1]?.match(/state=PlaybackState \{state=(?:\w+\()?(\d)\)?, position=(\d+)/) || [];
  return { estado: Number(estado), ponto: Number(ponto) };
}
/** Uma imagem com só este desenho, em branco, no fundo preto. */
const imagem = (desenho) => execFileSync("convert", ["-size", "1280x720", "xc:black", "-fill", "white", "-draw", desenho, "jpg:-"]);

if (ligou && TRECHO === "tvs") {
  await parte("a TV que se apaga, e o Encerrar no aviso", async () => {
    fecharOTocador();
    // Quem sai do Quero Ver e volta o encontra com o que mudou enquanto isso.
    celular.shell(AO_INICIO);
    await chromeNaFrente();
    const antes = respostasDaTv();
    await tocarNaPagina(/^Vamos assistir$/);
    await ate("começou de novo", temAviso(CHAMADO), 60);
    // O pedido vai à TV logo depois do aviso, e a que se apagasse nesse meio seria acordada por ele. Sem a página do Duna, não há pedido.
    const semPedido = temAviso(/^Duna: .*Entre na HBO Max com o controle/);
    await ate("o pedido chegou à TV", () => respostasDaTv() > antes || semPedido(), 60);
    await dormirATv();
    celular.shell(`am start -n ${AJUDANTE}/.Tela`);
    await celular.achar("TV desligada.", 100);
    await conferirSinal("TV desligada.", "#ff4d4d");
    celular.foto("a TV apagada");
    await tocarNoAviso("Duna", /^Encerrar$/);
    await ate("parou", () => !avisos().some((a) => /^Duna/.test(a)), 30);
    celular.shell("cmd statusbar collapse");
  });

  await parte("o toque acorda a TV que está dormindo, e ela abre o filme", async () => {
    deixarAbrir();
    await vamosAssistir("netflix", "Netflix", oEnderecoDe("Duna", 360));
    await ate("ela acordou e abriu", tocaNaTv("Duna"), 60);
    await ate("contando", contando("Duna"), 60);
    await cancelarODuna();
  });

  let lg;
  await parte("pôr também uma LG, que não dá código e pergunta na tela dela", async () => {
    lg = await abrirLg("127.0.0.1");
    await abrirSamsung("127.0.0.1");
    lg.demora = 8000;
    await abrirOAjudante();
    await tocarRolando(/^Pôr outra TV$/);
    await celular.achar("Qual é a sua TV?", 90);
    const { texto: aDeAntes } = await celular.achar(/ \(já ligada\)$/, 5);
    celular.foto("as TVs da casa");
    // O endereço já vem com o começo, que é o mesmo do celular.
    await tocarRolando(/^Digitar o endereço da TV$/);
    await celular.achar("Qual é o endereço da TV?");
    celular.shell("input text 2");
    celular.foto("o endereço da TV");
    await celular.tocar(/^Pronto$/);
    await celular.achar("Qual é a sua TV?", 40);
    await celular.tocar(/^TV LG$/);
    await celular.achar("Olhe para a TV");
    celular.foto("olhe para a TV");
    await celular.achar("Tudo ligado", 40);
    await ate("cada TV conta o que mostra", () => {
      const cartoes = celular.escrito();
      return /TV LG \| Wi-Fi Casa 2G \| Olhar para TV LG \| [^|]*TV ativa agora, na Netflix\./.test(cartoes) && cartoes.includes(aDeAntes.replace(" (já ligada)", "")) && !/Vendo como ela está/.test(cartoes) && cartoes;
    }, 40);
    celular.foto("duas TVs ligadas");
    conferir("as duas estão por perto", !/Suas (outras )?TVs/.test(celular.escrito()), celular.escrito());
    dizer("no servidor:", JSON.stringify(await ajudante()));
  });

  await parte("com a chave da LG desligada, nem a foto que já estava marcada", async () => {
    await celular.achar(/^Olho a tela dela de tempo em tempo/);
    await celular.tocar(/^Olhar para TV LG$/);
    // O cartão da que ele não olha vai para baixo dos outros.
    await rolarAte("Não olho para ela.");
    // A que já estava no meio acaba. A próxima viria em até 10 s.
    await esperar(3000);
    lg.conversa = null;
    await esperar(12_000);
    conferir("ninguém fala com a LG", lg.conversa === null);
    await tocarRolando(/^Olhar para TV LG$/);
    await rolarAte(/^Olho a tela dela de tempo em tempo/);
  });

  await parte("a LG não diz o nome do que passa: o ajudante o lê numa foto da tela dela", async () => {
    const serie = { id: "serie-61222", tmdb: 61222, tipo: "serie", titulo: "BoJack Horseman", duracao: 25, porTemporada: [[1, 12]], estado: "quero", adicionado: 1, onde: { assinatura: [{ s: "netflix", nome: "Netflix" }] } };
    await dono("POST", "trocar", { desde: 0, mudancas: [{ id: `titulos/${serie.id}`, dados: serie, mudou: Date.now() }] });
    // O que se lê nela é a IA de mentira que diz: para o ajudante, só importa se a foto é preta ou tem algo claro.
    let recebida;
    casa.mundo.ia = (pedido) => ((recebida = pedido.at(-1).image_url.url), "BoJack Horseman\nT1:E3 O nome do episódio\n10:00\n-15:00");
    // O vídeo que o streaming protege sai preto, até a pessoa pausar e os dizeres aparecerem por cima dele.
    lg.foto = imagem("point 0,0");
    await tocarRolando(/^Ler o nome na tela da TV$/, 60);
    await celular.achar("Lendo a tela da TV");
    await celular.achar("A foto da tela veio toda preta.");
    celular.foto("lendo a tela da LG");
    conferir("a foto preta não vai à IA", !recebida);
    lg.foto = imagem("rectangle 60,60 600,120");
    await celular.achar("Achei: BoJack Horseman T1 E3");
    celular.foto("leu na tela da LG");
    conferir("a IA recebeu a foto, em JPG", recebida?.startsWith("data:image/jpeg;base64,/9j/"), recebida?.length);
    // Com o play de volta, os controles somem da tela, e o tempo corre.
    lg.foto = imagem("point 0,0");
    await celular.tocar(/^É outro episódio$/);
    await ate("o botão abre a ficha no Quero Ver", async () => (await paginasAbertas().catch(() => [])).some(({ url }) => url.endsWith(`#t-${serie.id}`)) && serie.titulo, 30);
    await abrirOAjudante();
    await rolarAte("Vendo: BoJack Horseman T1 E3");
    await rolarAte(/^1\d min de 25 min\. Marco sozinho quando acabar\.$/);
    celular.foto("o que passa na LG");
  });

  await parte("o Vamos assistir na LG: ela abre o streaming, e a conta só começa quando a foto mostra o vídeo", async () => {
    // Com a Google TV dormindo, a que recebe é a LG.
    await dormirATv();
    Object.assign(lg, { app: "", mandou: [] });
    // A foto que ainda vem do que passava nela não pode já mostrar a escolha do perfil: o aplicativo parado ali não precisa ser fechado.
    const saiu = Date.now();
    await ate("a LG saiu da Netflix", async () => (await ajudante()).noticia > saiu + 5000, 60);
    lg.foto = imagem("rectangle 60,60 600,120");
    casa.mundo.ia = () => "Quem está assistindo?\nAna\nBeto";
    const link = "https://www.netflix.com/watch/438631";
    await vamosAssistir("netflix", "Netflix", link);
    await ate("ela fechou e abriu o aplicativo com o endereço", () => lg.mandou.map(([oQue]) => oQue).join() === "close,launch" && lg.mandou[1][1].contentId === link && JSON.stringify(lg.mandou), 60);
    await ate("espera a pessoa escolher o perfil", temAviso(/^Duna: .* está na Netflix\. Escolha o seu perfil nela, e eu abro o filme em seguida\.$/), 60);
    celular.foto("a LG na escolha do perfil");
    lg.foto = imagem("point 0,0");
    await ate("contando", contando("Duna"), 60);
    // A tela continua a dizer o que passa: sem ninguém tocar em nada, a conta para no catálogo e passa a outro da lista.
    lg.foto = imagem("rectangle 60,60 600,120");
    casa.mundo.ia = () => "Início\nSéries\nFilmes\nMinha lista";
    await ate("a conta parou no catálogo", temAviso(/^Duna na TV: (Esperando começar na Netflix|Parado em )/), 60);
    casa.mundo.ia = () => "BoJack Horseman\nT1:E4 O nome do episódio\n01:00\n-24:00";
    await ate("e passou ao que a pessoa pôs com o controle", contando("BoJack Horseman T1 E4"), 60);
    await tocarNoAlto(botaoDoAlto("Não sou eu"));
    await ate("quem não era ela não tem o controle", () => !noAlto() && "nada no alto", 40);
    celular.shell("cmd statusbar collapse");
    // Na antena não há o que fotografar: daqui em diante, o assunto são as outras TVs. A que tivesse um vídeo, também em pausa, ficaria com
    // o controle do alto assim que a da vez saísse dele.
    lg.app = "com.webos.app.livetv";
    tv.shell("input keyevent WAKEUP");
    fecharOTocador();
  });

  await parte("dar um nome a uma TV, desligá-la e ligá-la de novo pela chave", async () => {
    const olhadas = async () => (await ajudante()).tv;
    await abrirOAjudante();
    await darNome(/^TV LG$/, "Quarto");

    await tocarRolando(/^Olhar para Quarto$/);
    await rolarAte("Não olho para ela.");
    await ate("o servidor sabe que ele não a olha", async () => (await olhadas()) && !/Quarto/.test(await olhadas()) && olhadas(), 20);
    celular.foto("uma TV com a chave desligada");
    lg.conversa = null;
    await esperar(12_000);
    conferir("ele não procura a LG", lg.conversa === null);

    await tocarRolando(/^Olhar para (?!Quarto$)/);
    await rolarAte("Não estou olhando nenhuma TV");
    await ate("o servidor sabe que ele não olha nenhuma", async () => (await olhadas()) === "" && "nenhuma", 20);
    celular.foto("todas com a chave desligada");
    // O Vamos assistir leva a esta tela, que diz por que ele não começa.
    chamarOAjudante(1);
    await celular.achar("Não estou olhando nenhuma TV");
    for (const { texto } of chaves()) {
      // A primeira que volta muda os cartões de lugar.
      await chavesParadas();
      await tocarRolando(new RegExp(`^${texto}$`));
    }
    await rolarAte("Tudo ligado");
    await ate("as duas voltaram", async () => (await olhadas()).split(", ").length === 2 && olhadas(), 20);

    // O voltar do celular leva à tela de antes. Com o teclado aberto, o primeiro só o fecha.
    await tocarRolando(/^Quarto$/);
    await celular.tocar("Nome da TV");
    for (let vez = 0; vez < 2 && celular.escrito().includes(NOS_DA_TV); vez++) {
      celular.shell("input keyevent BACK");
      await esperar(1500);
    }
    await celular.achar("Tudo ligado", 5);
  });

  /** Tira uma TV do ajudante, pelo nome dela. */
  const tirarTv = async (nome) => {
    await abrirOAjudante();
    await tocarRolando(new RegExp(`^${nome}$`));
    await tocarRolando(/^Tirar esta TV$/);
    await celular.achar("Tirar esta TV?");
    celular.foto(`tirar ${nome}`);
    await celular.tocar(new RegExp(`^Tirar ${nome}$`));
    await celular.achar("Tudo ligado");
    // O cartão das outras pode falar desta até a olhada seguinte, e o servidor também só sabe com ela.
    await ate(`${nome} saiu`, async () => !chaves().some(({ texto }) => texto === `Olhar para ${nome}`) && !(await ajudante()).tv.includes(nome) && (await ajudante()).tv, 20);
  };

  let fire;
  await parte("o Fire TV com a depuração desligada: o celular o reconhece, mostra os passos e segue sozinho quando ela é ligada", async () => {
    // As outras TVs estão no endereço de dentro desta máquina: este fica no da rede.
    const endereco = Object.values(networkInterfaces()).flat().find((rede) => rede.family === "IPv4" && !rede.internal).address;
    const fechado = await abrirFireFechado(endereco);
    await abrirOAjudante();
    await tocarRolando(/^Pôr outra TV$/);
    await tocarRolando(/^Digitar o endereço da TV$/, 90);
    await celular.achar("Qual é o endereço da TV?");
    celular.shell(`input keyevent KEYCODE_MOVE_END; input keyevent ${"KEYCODE_DEL ".repeat(15)}; input text ${endereco}`);
    await celular.tocar(/^Pronto$/);
    // Quem responde pelo Fire TV é este mesmo Node, que fica preso enquanto lê a tela do celular.
    await esperar(12_000);
    await celular.achar("Achei um Fire TV", 40);
    await esperar(6000);
    celular.foto("os passos no Fire TV");
    await rolarAte("Quando você ligar, eu percebo e sigo sozinho.");
    fire = await fechado.ligarADepuracao();
    await celular.achar("Tudo ligado", 40);
    conferir("e a TV entrou sem nenhum toque", celular.escrito().includes("Fire TV"), celular.escrito());
  });

  if (fire) await parte("a Fire TV num aplicativo que não conta o que toca: o ajudante lê a tela dela", async () => {
    Object.assign(fire, { app: "br.com.claro.now.smarttvclient", som: "started", escrito: [["nome", "Dark"], ["qual", "T1 E2"], ["passou", "12:00"], ["total", "50:00"]] });
    const dark = { id: "serie-70523", tmdb: 70523, tipo: "serie", titulo: "Dark", duracao: 50, porTemporada: [[1, 10]], estado: "quero", adicionado: 1, onde: { assinatura: [{ s: "claro", nome: "Claro tv+" }] } };
    await dono("POST", "trocar", { desde: 0, mudancas: [{ id: `titulos/${dark.id}`, dados: dark, mudou: Date.now() }] });
    await abrirOAjudante();
    await rolarAte("Fire TV ativo agora, no Claro tv+.", 90);
    await conferirSinal("Fire TV ativo agora", "#5ff2a6");
    await rolarAte("Vendo: Dark T1 E2", 90);
    celular.foto("o que ele leu na Fire TV");
    await ate("conta sem perguntar", contando("Dark T1 E2"), 60);
    dizer("no Quero Ver:", JSON.stringify((await dono("GET", "ajudante")).naTv));
    // Os controles somem da tela, e ele continua contando.
    fire.escrito = [["marca", "claro"]];
    const sumiram = Date.now();
    await ate("segue contando sem nada escrito", async () => {
      const { naTv, ligados } = await dono("GET", "ajudante");
      return ligados[0].noticia > sumiram + 10_000 && /T1 E2/.test(naTv?.episodio) && JSON.stringify(naTv);
    }, 120);
    conferir("e o cartão ainda diz o que passa", /Vendo: Dark T1 E2/.test(celular.escrito()), celular.escrito());
    await tocarNoAlto(botaoDoAlto("Não sou eu"));
    await ate("quem não era ela não conta mais", async () => (await dono("GET", "ajudante")).naTv === null && !noAlto() && "nada na TV, nem no alto", 40);
    celular.shell("cmd statusbar collapse");
  });

  // O celular emulado não tem infravermelho. Decisão do Rafael: README.md, o controle remoto inteiro no celular.
  if (fire) await parte("o controle remoto do Fire TV: as teclas vão por ele, e o volume, que é da TV, tem a página dele", async () => {
    const antes = fire.teclas.length;
    const foram = () => fire.teclas.slice(antes).join(", ");
    await abrirOAjudante();
    await rolarAte("Fire TV ativo agora", 60);
    await tocarRolando(/^Controle remoto$/);
    await celular.achar(/^Pode usar\.$/, 40);
    await celular.tocar("Para baixo");
    await celular.tocar("OK");
    await ate("as teclas chegaram a ele", () => foram() === "KEYCODE_DPAD_DOWN, KEYCODE_DPAD_CENTER" && foram(), 20, 500);
    celular.foto("o controle remoto do Fire TV");
    await celular.tocar(/^O volume não mexe\? Toque aqui\.$/);
    await celular.achar("O volume da TV");
    await celular.tocar(/^Pelo próprio Fire TV$/);
    await ate("a do volume também", () => foram().endsWith("KEYCODE_VOLUME_UP") && foram(), 20, 500);
    celular.foto("o volume da TV do Fire TV");
    await celular.tocar(/^Voltar ao controle$/);
    await celular.achar(/^Pode usar\.$/, 40);
    await tocarRolando(/^Fechar o controle$/);
    await celular.achar("Tudo ligado");
  });

  if (fire) await parte("a mistura na Fire TV: cada episódio no aplicativo dele, e o que ela não abre aparece na hora", async () => {
    // Com a Google TV dormindo, a que está livre para tocar é ela.
    await dormirATv();
    Object.assign(fire, { app: "com.amazon.tv.launcher", som: "", escrito: null, abre: { "https://": ["com.amazon.cloud9/.Navegador"], "https://play.hbomax.com/video": ["com.hbo.hbonow/.Tela"] } });
    const fila = [
      [60625, "Rick and Morty", { s: "hbomax", nome: "HBO Max" }, "https://play.hbomax.com/video/watch/2"],
      [2085, "Pingu", { s: "netflix", nome: "Netflix" }, "https://www.netflix.com/watch/2"],
    ].map(([tmdb, titulo, servico, link]) => ({ id: `serie-${tmdb}`, temporada: 1, episodio: 2, ms: 60_000, nome: `${titulo} T1 E2`, servico, link }));
    await porAsSeries([60625, "Rick and Morty"], [2085, "Pingu"]);
    const em = Date.now();
    conferir("começou", (await dono("PUT", "mistura", { em, topico: "Desenho", fila })).ok);
    chamarOAjudante(em);
    await ate("ela abriu o episódio na HBO Max", () => fire.abriu[0]?.[1] === "com.hbo.hbonow/.Tela" && fire.abriu[0][0], 60);
    // Primeiro vem a escolha do perfil: o aplicativo aberto, sem tocar nada.
    fire.app = "com.hbo.hbonow";
    await ate("espera ele tocar", temAviso(/^Rick and Morty T1 E2 na TV: Abrindo na HBO Max\.$/), 40);
    fire.som = "started";
    await ate("contando", oAlto(/^Rick and Morty T1 E2, HBO Max · Depois: Pingu T1 E2$/), 60);
    await ate("o seguinte, que ela não abre, aparece na hora", temAviso(/^Pingu T1 E2 na TV: A TV não abriu sozinha\./), 200);
    conferir("o navegador dela ficou de fora", fire.abriu.length === 1, JSON.stringify(fire.abriu));
    await tocarNoAviso("Pingu T1 E2 na TV", /^Encerrar$/);
    celular.shell("cmd statusbar collapse");
    tv.shell("input keyevent WAKEUP");
  });

  if (fire) await parte("tirar a Fire TV", async () => {
    // Dormindo, ela ainda responde: é um aparelho encaixado na TV, que pode estar na antena.
    Object.assign(fire, { forca: "Asleep", app: "com.amazon.tv.launcher", som: "", escrito: null });
    await abrirOAjudante();
    await rolarAte("Fire TV conectado, em espera.", 60);
    await conferirSinal("Fire TV conectado", "#ffe04a");
    celular.foto("o Fire TV em espera");
    await tirarTv("Fire TV do quarto");
    fire.fechar();
  });

  await parte("tirar a LG e desligar pelo aplicativo", async () => {
    await tirarTv("Quarto");
    await abrirOAjudante();
    await tocarRolando(/^Desligar o ajudante$/);
    await celular.achar("Falta ligar ao Quero Ver");
    celular.foto("desligado");
    await ate("o servidor sabe que desligou", async () => !(await ajudante()), 15);
  });
}

if (ligou && TRECHO === "tempo") {
  /** O que está guardado neste `campo` da ficha da TV. */
  const naFicha = (campo) => celular.shell(`run-as ${AJUDANTE} cat shared_prefs/ajudante.xml`).replaceAll("&quot;", '"').match(new RegExp(`"${campo}":"([^"]+)"`))?.[1];
  /** O que se toca na pergunta do Android, pelo nome que ele dá a cada coisa: os dizeres mudam de um Android para outro. */
  const naPergunta = (qual) => celular.achar(({ id }) => qual.test(id), 20);
  const responder = async (qual) => celular.tocarEm(await naPergunta(qual));
  const NAO = /permission_(deny|no_upgrade)/;
  const SIM = /permission_allow_foreground/;
  /** Toca no Nome do Wi-Fi, nos Ajustes do celular, e espera a pergunta do Android, que a `resposta` responde. */
  const pedirONome = async (resposta) => {
    await tocarRolando(/^Nome do Wi-Fi$/);
    await naPergunta(NAO);
    dizer("a pergunta:", celular.escrito());
    celular.foto("a pergunta da localização");
    await resposta();
    await esperar(2500);
  };
  const seguiuNoAjudante = async (quem) => {
    const qual = await naFrente();
    conferir(`${quem} fica no ajudante`, qual.includes(AJUDANTE), qual);
  };
  await parte("o nome do Wi-Fi, para quem não dá a permissão de localização", async () => {
    celular.shell("cmd location set-location-enabled false");
    await abrirOAjudante();
    await celular.achar(/^Toque para pôr o nome do Wi-Fi$/);
    await pedirONome(() => celular.shell("input keyevent BACK"));
    await seguiuNoAjudante("quem fecha a pergunta");
    for (const vez of [1, 2]) {
      await pedirONome(() => responder(NAO));
      await seguiuNoAjudante(`quem diz não ${vez}`);
    }
    // Depois do segundo não, o Android não pergunta mais.
    await tocarRolando(/^Nome do Wi-Fi$/);
    await ate("as informações do ajudante abriram", async () => (await naFrente()).match(/.*com\.android\.settings.*/)?.[0], 20);
    celular.foto("as informações do ajudante");
  });
  await parte("o nome do Wi-Fi que a TV não conta: o celular conta, com a permissão de localização", async () => {
    for (const qual of ["FINE", "COARSE"]) celular.shell(`pm clear-permission-flags ${AJUDANTE} android.permission.ACCESS_${qual}_LOCATION user-set user-fixed`);
    await abrirOAjudante();
    await pedirONome(async () => {
      const { texto } = await naPergunta(SIM);
      conferir("a resposta que o ajudante sugere está lá", /^Durante o uso do app$/i.test(texto), texto);
      await responder(/accuracy_radio_coarse/);
      await responder(SIM);
    });
    await rolarAte(/^Você deixou só a localização aproximada/);
    celular.foto("só a aproximada");
    await pedirONome(() => responder(SIM));
    await rolarAte(/^Ligue a localização do celular: /);
    celular.foto("falta ligar a localização");
    conferir("com ela desligada, o nome não vem", !naFicha("wifiDoCelular"));
    celular.shell("cmd location set-location-enabled true");
    await abrirOAjudante();
    await ate("o cartão tem o nome do Wi-Fi", () => /\| Wi-Fi AndroidWifi \|/.test(celular.escrito()) && celular.escrito(), 40);
    celular.foto("o nome do Wi-Fi no cartão");
    conferir("quem o contou foi o celular", naFicha("wifiDoCelular") === "AndroidWifi" && !naFicha("wifi"), naFicha("wifi"));
    await rolarAte(/^Nome do Wi-Fi permitido$/);
    celular.foto("o nome do Wi-Fi permitido");
  });

  await parte("sem a leitura, as teclas do cartão chegam à TV pelo controle dela", async () => {
    tv.shell("am start -n quero.ver.tocador/.Tocador --es titulo Dark --es mais Segredos --ei posicao 600 --ei duracao 3000");
    await abrirOAjudante();
    // Mais de uma vez: a tecla que se perde na TV às vezes se perde, e às vezes não.
    for (const vez of [1, 2, 3]) {
      await tocarRolando(/^Pausar$/, 60);
      await ate(`a TV pausou (${vez})`, () => noTocador().estado === EM_PAUSA, 30);
      if (vez === 3) break;
      await tocarRolando(/^Dar play$/, 60);
      await ate(`a TV voltou a tocar (${vez})`, () => noTocador().estado === TOCANDO, 30);
    }
    await esperar(6000);
    const inteiras = await oCartaoTemAsTeclas(["Voltar", "Dar play", "Avançar"]);
    celular.foto("as teclas no cartão");
    conferir("o cartão tem as teclas, inteiras", inteiras, celular.escrito());
    const { ponto } = noTocador();
    tocarSeguido(await rolarAte(/^Avançar$/, 60), 3);
    await ate("os três toques seguidos no avançar chegaram", () => noTocador().ponto === ponto + 90_000, 30);
    await tocarRolando(/^Voltar$/, 60);
    await ate("e o do voltar", () => noTocador().ponto === ponto + 60_000, 30);
    conferir("sem tirar da pausa", noTocador().estado === EM_PAUSA);
  });

  await parte("a resposta do servidor que falta uma vez não tira as teclas do cartão", async () => {
    await abrirOAjudante();
    await rolarAte(/^Dar play$/, 60);
    const olhadas = () => casa.mundo.pedidos.filter((pedido) => pedido === "POST /api/ajudante/olhou").length;
    const antes = olhadas();
    casa.mundo.fora = true;
    try {
      await ate("uma olhada ficou sem resposta", () => olhadas() > antes, 30, 200);
      await esperar(500);
      const tela = celular.tela();
      conferir("as teclas continuam lá", tela.some(({ texto }) => texto === "Dar play"), tela.map(({ texto }) => texto).filter(Boolean).join(" | "));
      await celular.achar("Sem internet para falar com o Quero Ver.", 60);
    } finally {
      casa.mundo.fora = false;
    }
    await rolarAte(/^Dar play$/, 60);
  });

  await parte("a TV que não diz em que aplicativo está tem uma tecla só para pausar e tocar", async () => {
    // O serviço do controle das Google TVs de hoje só diz o nome dele (servidor/tv.js), e o Cast quase nunca diz algo. A TV emulada é mais
    // antiga, e ainda conta o resto.
    const comoVeio = casa.mundo.ouvir;
    casa.mundo.ouvir = (caminho, corpo) => {
      if (caminho !== "/api/ajudante/olhou") return corpo;
      const dito = JSON.parse(corpo);
      const olhadas = dito.olhadas.map(({ em, tv: nome, tipo, erro, ligada }) => ({ em, tv: nome, tipo, erro, ligada, app: ligada ? "com.google.android.tv.remote.service" : "" }));
      return JSON.stringify({ ...dito, olhadas });
    };
    try {
      await abrirOAjudante();
      await tocarRolando(/^Pausar ou dar play$/, 60);
      await ate("a TV voltou a tocar", () => noTocador().estado === TOCANDO, 30);
      await esperar(6000);
      const inteiras = await oCartaoTemAsTeclas(["Voltar", "Pausar ou dar play", "Avançar"]);
      celular.foto("a tecla que pausa e toca");
      conferir("o cartão tem as teclas, inteiras", inteiras, celular.escrito());
      await tocarRolando(/^Pausar ou dar play$/, 60);
      await ate("a TV pausou", () => noTocador().estado === EM_PAUSA, 30);
    } finally {
      casa.mundo.ouvir = comoVeio;
    }
  });

  const lendo = await parte("ligar a leitura da Google TV: ela pergunta se permite, e o cartão passa a dizer o que está nela", async () => {
    // A pergunta vem no idioma da TV, e é em português que o celular fala dela.
    tv.shell("cmd locale set-app-locales com.android.systemui --user 0 --locales pt-BR");
    tv.shell("am start -n quero.ver.tocador/.Tocador --es titulo Dark --es mais Segredos --ei posicao 600 --ei duracao 3000");
    await abrirOAjudante();
    await tocarRolando(/^Ver em tempo real$/, 60);
    await celular.achar(VER_EM_TEMPO_REAL.depurar.titulo);
    await esperar(6000);
    celular.foto("os passos na TV");
    await rolarAte("Quando você ligar, eu percebo e sigo sozinho.");
    // Uma porta aberta em que ninguém responde ainda não é a TV: ele diz que não deu, e não fica insistindo.
    const ligacoes = [];
    const calada = net.createServer((ligacao) => ligacoes.push(ligacao.on("error", () => {}))).listen(5555, "127.0.0.1");
    await celular.achar(VER_EM_TEMPO_REAL.depurar.fechada.titulo, 60);
    await esperar(8000);
    conferir("com a porta aberta e calada, ele só tenta de novo quando algo mudar", celular.escrito().includes(VER_EM_TEMPO_REAL.depurar.fechada.titulo), celular.escrito());
    celular.foto("a TV ainda não deixou");
    calada.close();
    for (const ligacao of ligacoes) ligacao.destroy();
    await esperar(6000);
    // Com alguma ligação de antes ainda nela, o emulador não a pega, e é só na resposta que ele o diz.
    await ate("a porta da TV abriu", () => {
      const disse = String(tv.adb("emu", "redir", "add", "tcp:5555:5555"));
      return String(tv.adb("emu", "redir", "list")).match(/.*tcp:5555 .*/)?.[0] || dizer("ainda não:", disse);
    }, 90);
    let perguntas = 0;
    const deuCerto = ate("o celular diz que deu certo", async () => {
      const naTela = tv.tela();
      const sim = naTela.find(({ texto }) => /^(Permitir|Allow|OK)$/i.test(texto));
      const caixinha = naTela.find((no) => no.classe === "CheckBox");
      if (!caixinha) {
        // O sistema da TV também tem recados, com um OK, que tampam a tela.
        if (sim?.texto === "OK") await tv.tocarEm(sim);
        return celular.tela().find(({ texto }) => texto === VER_EM_TEMPO_REAL.depurar.aceitou.titulo)?.texto;
      }
      perguntas++;
      dizer("a pergunta na TV:", tv.escrito(), "| no celular:", celular.escrito());
      tv.foto(`a pergunta na TV ${perguntas}`);
      celular.foto(`olhe para a TV que pergunta ${perguntas}`);
      conferir("a caixinha tem o nome que o celular diz", /^Sempre permitir/.test(caixinha.texto), caixinha.texto);
      // Na primeira vez, a pessoa se esquece dela.
      if (perguntas > 1) await tv.tocarEm(caixinha);
      await tv.tocarEm(sim);
    }, 180);
    await deuCerto;
    conferir("com a caixinha marcada, ela não pergunta mais", perguntas === 2, perguntas);
    celular.foto("a leitura ligada");
    conferir("a TV não vai esquecer o celular", tv.shell("settings get global adb_allowed_connection_time") === "0");
    await celular.tocar(/^Ver as TVs$/);
    await rolarAte("Vendo: Dark", 60);
    celular.foto("o que ela conta");
    const { valor: crus } = await casa.banco.prepare("SELECT valor FROM segredos WHERE nome = 'tv-cru'").first();
    dizer("o que a TV respondeu:", JSON.parse(crus).at(-1));
    conferir("sem o convite no cartão", /\| Pausar \|/.test(celular.escrito()) && !/Ver em tempo real/.test(celular.escrito()), celular.escrito());
    // A TV emulada do Android 13 em diante fica no cabo: não tem nome a contar, e o que o celular pôs continua ali.
    const estado = tv.shell("cmd wifi status | grep connected");
    const dela = estado.includes("not connected") ? undefined : "AndroidWifi";
    const noCartao = await rolarAte(/^Wi-Fi AndroidWifi$/).catch(() => null);
    conferir(`no cartão, o nome do Wi-Fi (${estado})`, naFicha("wifi") === dela && noCartao, naFicha("wifi"), celular.escrito());
  });

  if (lendo) await parte("as teclas do alto e do cartão chegam à TV, e a conta vai junto", async () => {
    deixarAbrir();
    await vamosAssistir("netflix", "Netflix", oEnderecoDe("Duna", 360));
    await ate("contando", contando("Duna"), 60);
    await ate("o controle segue o ponto da TV", () => noAlto().ponto > 60_000 && noAlto().ponto, 90);
    await conferirNaGaveta("Duna", ["Voltar", "Avançar", "Tirar daqui"]);
    await tocarNoAlto(DO_MEIO);
    conferir("o controle muda na hora", oAlto(/^Duna, /, false)(), JSON.stringify(noAlto()));
    await ate("a TV pausou", () => noTocador().estado === EM_PAUSA, 30, 100);
    const ditos = [];
    for (const fim = Date.now() + 8000; Date.now() < fim; await esperar(200)) ditos.push(noAlto().tocando);
    conferir("nem a olhada de depois do toque o faz piscar", !ditos.includes(true), ditos.join());
    const { ponto } = noTocador();
    celular.foto("em pausa, no alto");
    tocarSeguido(await gaveta.achar(botaoDoAlto("Voltar"), 20), 2);
    const voltou = Math.max(0, ponto - 60_000);
    await ate("os dois toques no voltar chegaram", () => noTocador().ponto === voltou, 30);
    celular.shell("cmd statusbar collapse");
    await abrirOAjudante();
    await rolarAte(`Em pausa, em ${minutos(voltou)}.`, 60);
    celular.foto("em pausa, no cartão");
    conferir("em pausa, o vídeo não anda", noTocador().ponto === voltou, ponto);
    await tocarRolando(/^Dar play$/);
    await ate("a TV voltou a tocar", () => noTocador().estado === TOCANDO, 30);
    await ate("o cartão também", () => /\| Pausar \|/.test(celular.escrito()) && !/Dar play/.test(celular.escrito()), 40);
    await cancelarODuna();
  });

  // Decisão do Rafael: README.md, o Sorteio automático só passa ao seguinte quando o episódio acaba de verdade.
  if (lendo) await parte("a mistura: o seguinte só abre quando o da vez acaba na TV, por mais que ele fique em pausa", async () => {
    fecharOTocador();
    const series = await porAsSeries([60625, "Rick and Morty"], [2085, "Pingu"], [61222, "BoJack Horseman"]);
    const vistos = async () => (await Promise.all(series.map(async ({ id }) => (await naLista(id)).vistos?.[1] || "nada"))).join(", ");
    const segundos = [180, 240, 60];
    const em = Date.now();
    const fila = series.map((t, i) => ({
      id: t.id, temporada: 1, episodio: 1, ms: segundos[i] * 1000, nome: `${t.titulo} T1 E1`, servico: t.onde.assinatura[0], link: oEnderecoDe(t.titulo, segundos[i]),
    }));
    conferir("começou", (await dono("PUT", "mistura", { em, topico: "Desenho", fila })).ok);
    chamarOAjudante(em);
    await ate("a TV abriu o primeiro", tocaNaTv("Rick and Morty"), 60);
    await ate("contando", oAlto(/^Rick and Morty T1 E1, Depois: Pingu T1 E1$/), 60);
    await tocarNoAlto(DO_MEIO);
    await ate("a TV pausou", () => noTocador().estado === EM_PAUSA, 30);
    celular.foto("a mistura em pausa");
    celular.shell("cmd statusbar collapse; input keyevent SLEEP");
    // Pelo relógio, ele já teria acabado, com folga.
    await esperar(Math.max(0, em + (segundos[0] + 90) * 1000 - Date.now()));
    conferir("em pausa, a TV continua nele", noTocador().estado === EM_PAUSA && tocaNaTv("Rick and Morty")(), JSON.stringify(noTocador()));
    conferir("e nada foi marcado", (await vistos()) === "nada, nada, nada", await vistos());
    await abrirOAjudante();
    await tocarRolando(/^Dar play$/, 60);
    celular.shell("input keyevent SLEEP");
    await ate("ele acabou na TV, e ela abriu o segundo sozinha", tocaNaTv("Pingu"), segundos[0] + 60);
    conferir("marcou o primeiro", (await vistos()) === "1, nada, nada", await vistos());
    await abrirOAjudante();
    await rolarAte(/Depois: BoJack Horseman T1 E1\.$/, 60);
    celular.foto("a mistura no cartão");
    await tocarNoAlto(botaoDoAlto("Pular"));
    await ate("o Pular do alto abriu o terceiro", tocaNaTv("BoJack Horseman"), 60);
    celular.shell("cmd statusbar collapse");
    await ate("acabou", temAviso(/^O sorteio automático de Desenho acabou:/), 180);
    conferir("marcou os que viu até o fim, e não o que pulou", (await vistos()) === "1, nada, 1", await vistos());
  });

  if (lendo) await parte("a TV que esqueceu o celular: ele diz isso, ela dá outro código, e o convite para ligar a leitura volta", async () => {
    // Sem a identidade que tinha, ele faz outra, que a TV não conhece.
    celular.shell(`input keyevent HOME; am force-stop ${AJUDANTE}; run-as ${AJUDANTE} rm files/identidade.p12`);
    await abrirOAjudante();
    await rolarAte("A TV esqueceu este celular. Toque em Pôr outra TV e escolha esta de novo.", 60);
    celular.foto("a TV esqueceu o celular");
    await tocarRolando(/^Pôr outra TV$/);
    await tocarRolando(/ \(já ligada\)$/, 90);
    await celular.achar("Digite o código da TV");
    celular.shell(`input text ${await oCodigo()}`);
    await celular.tocar(/^Pronto$/);
    await celular.achar("Tudo ligado");
    await rolarAte(/^Ver em tempo real$/, 60);
    celular.foto("ligada de novo");
  });
}

/**
 * A hora marcada, sem esperar por ela. O comando só volta quando o ajudante acaba, e ele fala com o servidor, que é este mesmo programa:
 * esperar pelo comando aqui deixaria os dois parados.
 */
const aHoraMarcada = (qual = `${AJUDANTE}.HORA`, mais = "") => celular.shell(`nohup su 0 am broadcast ${mais} -a ${qual} -n ${AJUDANTE}/.Despertar > /dev/null 2>&1 &`);

if (ligou && TRECHO === "alto") {
  const VIDEO = "Receita de bolo";
  // Parada, a TV emulada põe a tela de descanso e, depois, se apaga.
  tv.shell("settings put system screen_off_timeout 86400000; settings put secure sleep_timeout -1; settings put secure screensaver_enabled 0");

  await parte("o controle aparece sozinho no alto com a TV em uso, também no que não é da lista", async () => {
    celular.shell("input keyevent HOME");
    conferir("com a TV na tela inicial, nada", !noAlto());
    tv.shell(`am start -n quero.ver.tocador/.Tocador --es titulo '${VIDEO}' --ei posicao 600 --ei duracao 6000`);
    await esperar(3000);
    aHoraMarcada();
    await ate("apareceu", oAlto(/^Receita de bolo, /), 60);
    await ate("com o ponto do vídeo", () => noAlto().ponto > 600_000 && noAlto().ponto, 60);
    await conferirNaGaveta(VIDEO, ["Voltar", "Avançar", "Tirar daqui"]);
    conferir("e sem nenhum outro aviso dele", avisos().length === 1, avisos().join(" | "));
  });

  // O Android esconde o tocador de quem passa o dedo nele para o lado, sem contar isso ao aplicativo.
  await parte("quem passa o dedo nele o tem de volta quando acende a tela do celular", async () => {
    const { y } = await abrirAGaveta(NO_ALTO);
    celular.shell(`input swipe 900 ${y} 100 ${y} 250`);
    await esperar(2000);
    dizer("depois do dedo, ele", gaveta.tela().some(NO_ALTO) ? "continua lá" : "sumiu");
    celular.foto("depois de passar o dedo nele");
    celular.shell("cmd statusbar collapse; sleep 1; input keyevent SLEEP; sleep 3; input keyevent WAKEUP; sleep 1; wm dismiss-keyguard; sleep 1; cmd statusbar expand-notifications");
    await gaveta.achar(NO_ALTO, 20);
    conferir("ele está lá", oAlto(/^Receita de bolo, /)(), JSON.stringify(noAlto()));
    celular.foto("de volta com a tela acesa");
    celular.shell("cmd statusbar collapse");
  });

  await parte("tirá-lo dali, e pô-lo de volta pelo cartão da TV", async () => {
    await tocarNoAlto(botaoDoAlto("Tirar daqui"));
    await ate("saiu do alto", () => !noAlto() && "nada no alto", 40);
    conferir("a TV segue tocando", noTocador().estado === TOCANDO);
    celular.shell("cmd statusbar collapse");
    aHoraMarcada();
    await esperar(8000);
    conferir("e ele não volta sozinho", !noAlto());
    await abrirOAjudante();
    await tocarRolando(/^Pôr os botões nas notificações$/, 60);
    await ate("voltou", oAlto(/^Receita de bolo, /), 40);
  });

  // O Android tira do alto o tocador que passa dez minutos em pausa. Decisão do Rafael: README.md, o controle da TV fica sempre lá.
  await parte("em pausa por mais de dez minutos, com o celular largado, ele continua no alto", async () => {
    await tocarNoAlto(DO_MEIO);
    await ate("a TV pausou", () => noTocador().estado === EM_PAUSA, 30);
    await ate("o controle também", oAlto(/^Receita de bolo, /, false), 20);
    // O celular emulado vem sem a tela de bloqueio.
    celular.shell("cmd statusbar collapse; locksettings set-disabled false; input keyevent SLEEP");
    await esperar(11 * 60_000);
    conferir("ele ainda existe", oAlto(/^Receita de bolo, /, false)(), JSON.stringify(noAlto()));
    celular.shell("input keyevent WAKEUP");
    await esperar(3000);
    celular.foto("na tela bloqueada");
    conferir("está na tela bloqueada", gaveta.tela().some(NO_ALTO), gaveta.escrito());
    celular.shell("wm dismiss-keyguard");
    await esperar(1500);
    await abrirAGaveta(NO_ALTO);
    celular.foto("depois de onze minutos em pausa");
    await tocarNoAlto(DO_MEIO);
    await ate("a tecla dele ainda vale", () => noTocador().estado === TOCANDO, 30);
    celular.shell("cmd statusbar collapse");
  });

  const DESLIGA = /: desliga (às|à) \d+h\d\d: /;
  /** Programa a TV para daqui a 15 minutos, na tela do ajudante. Para o servidor, são dois: ninguém espera tanto. */
  async function programar() {
    const comoVeio = casa.mundo.ouvir;
    casa.mundo.ouvir = (caminho, corpo) => (caminho === "/api/ajudante/tocou" ? String(corpo).replace("desligar-15-", "desligar-2-") : corpo);
    try {
      await abrirOAjudante();
      await tocarRolando(/^Timer para desligar a TV$/, 60);
      await celular.achar("Quando desligar a TV?");
      celular.foto("quando desligar a TV");
      await tocarRolando(/^Em 15 minutos$/);
      await rolarAte(/^Desliga (às|à) \d+h\d\d\.$/, 60);
    } finally {
      casa.mundo.ouvir = comoVeio;
    }
  }
  await parte("o timer, e o Não desligar", async () => {
    await programar();
    celular.foto("a hora de desligar no cartão");
    await ate("o aviso diz a hora", temAviso(DESLIGA), 30);
    conferir("o controle do alto também", /, Desliga (às|à) \d+h\d\d\. /.test(noAlto()?.dizeres), noAlto()?.dizeres);
    await tocarNoAviso(/: desliga (às|à) /, /^Não desligar$/);
    await ate("desistiu", () => !avisos().some((aviso) => DESLIGA.test(aviso)) && "sem a hora", 40);
    celular.shell("cmd statusbar collapse");
  });
  await parte("na hora do timer, o celular que dorme acorda e desliga a TV", async () => {
    await programar();
    celular.shell("input keyevent SLEEP; dumpsys battery unplug; dumpsys deviceidle enable all > /dev/null; dumpsys deviceidle force-idle");
    dizer("dormindo:", celular.shell("dumpsys deviceidle get deep; dumpsys power | grep -m1 mWakefulness="));
    await ate("a TV se desligou", dormiu, 240);
    await ate("o controle saiu do alto", () => !noAlto() && "nada no alto", 60);
    conferir("e nenhum aviso ficou", avisos().length === 0, avisos().join(" | "));
    celular.shell("dumpsys deviceidle unforce; dumpsys battery reset; input keyevent WAKEUP; wm dismiss-keyguard");
    await abrirOAjudante();
    await rolarAte(/^Desliguei (às|à) \d+h\d\d, como você pediu\.$/, 60);
    celular.foto("a TV desligada pelo timer");
  });
  await parte("com a TV fora da rede, como fica a maioria das desligadas, ele volta a olhar em 5 minutos", async () => {
    const marcada = () => Number(celular.shell(`run-as ${AJUDANTE} cat shared_prefs/ajudante.xml`).match(/name="hora" value="(\d+)"/)?.[1]) / 1000;
    /** Daqui a quantos segundos ele acorda. A hora que deixa marcada e o uptime contam desde que o celular ligou. */
    const falta = () => Math.round(marcada() - parseFloat(celular.shell("cat /proc/uptime")));
    celular.shell("input keyevent HOME");
    tv.adb("emu", "redir", "del", "tcp:6466");
    const antes = marcada();
    aHoraMarcada();
    await ate("a hora seguinte é logo", () => marcada() !== antes && falta() > 200 && falta() <= 300 && `em ${falta()} s`, 60);
    tv.adb("emu", "redir", "add", "tcp:6466:6466");
  });
}

if (ligou && TRECHO === "versoes") {
  const instalada = () => Number(celular.shell(`dumpsys package ${AJUDANTE} | grep -m1 -o 'versionCode=[0-9]*'`).split("=")[1]);
  /** A última versão que saiu já está no lugar da outra. */
  const entrou = () => instalada() === aplicativo.versao && `versão ${aplicativo.versao}`;
  const oServidorSabe = async () => (await ajudante()).versao === aplicativo.versao && String(aplicativo.versao);
  const pedeALocalizacao = () => celular.shell(`dumpsys package ${AJUDANTE}`).includes("android.permission.ACCESS_FINE_LOCATION");
  /** Abre o ajudante, que acha a versão nova e diz que vai se trocar por ela. É tela de poucos segundos, e ler uma leva quase isso: ficam as fotos. */
  const abrirNaVersaoNova = async () => {
    celular.shell(`${AO_INICIO}; am start -n ${AJUDANTE}/.Tela`);
    for (let vez = 1; vez <= 3; vez++) {
      await esperar(700);
      celular.foto(`atualizando ${vez}`);
    }
  };
  /** A pergunta do próprio Android, e não a tela do ajudante. */
  const responderAoAndroid = async (resposta) => {
    await celular.achar(/^Cancelar$/i, 30);
    dizer("a pergunta:", celular.escrito());
    celular.foto("a pergunta do Android");
    await celular.tocar(resposta);
  };

  // Decisão do Rafael: README.md, o controle remoto inteiro no celular.
  await parte("o controle remoto inteiro: as setas, o OK, o play, o volume, o voltar, o início e o ligar chegam à TV", async () => {
    const receita = () => tv.shell("input keyevent WAKEUP; am start -n quero.ver.tocador/.Tocador --es titulo 'Receita de bolo' --ei posicao 600 --ei duracao 6000");
    const noTocadorDela = () => /quero\.ver\.tocador/.test(tv.shell("dumpsys activity activities | grep -m1 -i topResumedActivity; true"));
    const chegaram = () => [...tv.shell("logcat -d -s tocador:I").matchAll(/KEYCODE_(\w+)/g)].map(([, tecla]) => tecla);
    receita();
    await abrirOAjudante();
    await tocarRolando(/^Controle remoto$/, 60);
    await celular.achar("Pode usar. Os botões de volume do celular também mexem no da TV.", 40);
    celular.foto("o controle remoto");
    const naTela = celular.escrito();
    conferir("cabe inteiro na tela", ["Ligar ou desligar a TV", "Para cima", "OK", "Início", "Tirar ou pôr o som", "Pausar ou dar play", "Fechar o controle"].every((tecla) => naTela.includes(tecla)), naTela);

    tv.adb("logcat", "-c");
    const setas = { "Para cima": "DPAD_UP", "Para a direita": "DPAD_RIGHT", "Para baixo": "DPAD_DOWN", "Para a esquerda": "DPAD_LEFT", OK: "DPAD_CENTER" };
    for (const rotulo of Object.keys(setas)) await celular.tocar(rotulo);
    await ate("as setas e o OK chegaram, uma vez cada", () => chegaram().join() === Object.values(setas).join() && chegaram().join(), 20);
    const { x, y } = await celular.achar("Para baixo");
    celular.shell(`input swipe ${x} ${y} ${x} ${y} 1600`);
    await esperar(2500);
    const repetidas = chegaram().length - Object.keys(setas).length;
    conferir("com o dedo parado, a seta se repete, e para com ele", repetidas >= 3 && repetidas <= 12, repetidas);

    await celular.tocar("Pausar ou dar play");
    await ate("a TV pausou", () => noTocador().estado === EM_PAUSA, 20);
    const volume = (qual) => Number(qual.shell("cmd media_session volume --stream 3 --get").match(/volume is (\d+)/)?.[1]);
    tv.shell("cmd media_session volume --stream 3 --set 5");
    const doCelular = volume(celular);
    await celular.tocar("Aumentar o volume");
    await ate("o volume da TV subiu", () => volume(tv) > 5 && volume(tv), 20);
    const subiu = volume(tv);
    celular.shell("input keyevent VOLUME_DOWN");
    await ate("e desceu com o botão do celular", () => volume(tv) < subiu && volume(tv), 20);
    conferir("o do celular ficou como estava", volume(celular) === doCelular, doCelular, volume(celular));

    await celular.tocar(/^Início$/);
    await ate("o Início leva à tela inicial da TV", () => !noTocadorDela() && "fora do tocador", 20);
    receita();
    await ate("de novo no tocador", () => noTocadorDela() && "nele", 20);
    await celular.tocar(/^Voltar$/);
    await ate("o Voltar sai dele", () => !noTocadorDela() && "fora do tocador", 20);

    await celular.tocar("Ligar ou desligar a TV");
    await ate("a TV se desligou", dormiu, 30);
    await esperar(5000);
    await celular.tocar("Ligar ou desligar a TV");
    await ate("e ligou de novo", () => !dormiu() && "ligada", 30);
    celular.foto("depois de ligar a TV");
    await tocarRolando(/^Fechar o controle$/);
    await celular.achar("Tudo ligado");
  });

  // Decisão do Rafael: README.md, na TV que mais gente usa, ele pergunta antes de marcar.
  await parte("com a chave Perguntar antes de marcar, o que passa na TV espera ela dizer que é ela", async () => {
    fecharOTocador();
    await abrirOAjudante();
    const aTv = chaves()[0].texto.replace("Olhar para ", "");
    const mudarAChave = async (ligada) => {
      await tocarRolando(aTv);
      await celular.achar(NOS_DA_TV);
      await tocarRolando("Perguntar antes de marcar");
      conferir(`a chave ficou ${ligada ? "ligada" : "desligada"}`, chaves()[0].marcado === ligada);
      celular.foto("os ajustes desta TV");
      await tocarRolando(/^Pronto$/);
      await celular.achar("Tudo ligado");
    };
    await mudarAChave(true);
    tv.shell("am start -n quero.ver.tocador/.Tocador --es titulo Duna --ei posicao 0 --ei duracao 360");
    await ate("perguntou", temAviso(/^Duna na TV\?: É você que está vendo\?/), 90);
    await rolarAte(/^Sou eu$/, 60);
    celular.foto("a pergunta no cartão");
    await tocarNoAviso(/^Duna na TV\?/, /^Sou eu$/);
    await ate("contando", contando("Duna"), 60);
    celular.shell("cmd statusbar collapse");
    await cancelarODuna();
    fecharOTocador();
    await abrirOAjudante();
    await mudarAChave(false);
  });

  const podeSeTrocar = await parte("a permissão de se atualizar, e a versão nova que entra sozinha quando ele é aberto", async () => {
    await abrirOAjudante();
    await darNome(chaves()[0].texto.replace("Olhar para ", ""), "Sala", "Casa-5G");
    await rolarAte(/^Atualização automática$/);
    celular.foto("a permissão que falta");
    await celular.tocar(/^Atualização automática$/);
    await celular.tocar(/^Permitir (desta|dessa) fonte$/i);
    celular.foto("a permissão dada");
    // O Android fecha o ajudante quando ele ganha a permissão: na volta, a tela é refeita, e o convite de quando ele se ligou já não vale.
    celular.shell("input keyevent BACK");
    await celular.achar("Tudo ligado");
    await rolarAte(/^Atualização automática permitida$/);
    celular.foto("os ajustes feitos");

    conferir("a versão de antes não pede a localização", !pedeALocalizacao());
    sairVersao();
    await abrirNaVersaoNova();
    await ate("trocou-se", entrou, 60);
    conferir("a nova pede, e entrou sem pergunta nenhuma", pedeALocalizacao());
    await ate("avisou que já pode ser aberto", temAviso(/^Ajudante atualizado: Toque para abrir de novo\.$/), 30);
    await ate("o Quero Ver sabe qual é a versão", oServidorSabe, 60);
    await celular.tocarEm(await abrirAGaveta(/^Ajudante atualizado$/));
    await celular.achar("Tudo ligado");
    conferir("a TV continua lá, com os nomes", /Sala \| Wi-Fi Casa-5G/.test(celular.escrito()) && chaves().length === 1, celular.escrito());
    conferir("o aviso saiu", !avisos().some((a) => /^Ajudante atualizado/.test(a)));
  });

  if (podeSeTrocar) {
    await parte("a troca em que o Android pergunta: a pessoa não quer e, depois, quer", async () => {
      // Logo depois de uma troca sem pergunta, o Android faz questão de perguntar. Aqui, esse logo dura uma hora.
      // O comando que muda isso acaba com o número 1 mesmo quando dá certo.
      dizer("no Android:", celular.shell("pm help | grep -A 7 set-silent-updates-policy; pm set-silent-updates-policy --throttle-time 3600; echo acabou com $?"));
      sairVersao();
      await abrirNaVersaoNova();
      await responderAoAndroid(/^Cancelar$/i);
      await rolarAte("Saiu uma versão nova, mas ela não foi instalada.", 20);
      celular.foto("a versão nova que não entrou");
      await tocarRolando(/^Atualizar$/);
      await responderAoAndroid(/^(Atualizar|Instalar)$/i);
      dizer("depois do sim:", celular.escrito());
      await ate("trocou-se", entrou, 60);
    });

    await parte("a versão nova que entra sem ninguém abrir o ajudante", async () => {
      tv.shell("input keyevent HOME");
      celular.shell("input keyevent HOME; pm set-silent-updates-policy --reset; true");
      sairVersao();
      // O Android também só troca de novo sem perguntar meio minuto depois da última vez.
      await esperar(40_000);
      aHoraMarcada();
      await ate("trocou-se", entrou, 60);
      await ate("o Quero Ver sabe qual é a versão", oServidorSabe, 60);
      conferir("sem aviso nenhum", !avisos().some((a) => /[Aa]judante/.test(a)), avisos().join(" | "));
    });
  }

  // É o que alguns celulares fazem com o aplicativo que não conhecem.
  await parte("fechado à força pelo celular, ele volta a acordar quando é aberto, e conta quanto tempo ficou parado", async () => {
    const marcada = () => new RegExp(`Alarm\\{[^}]* ${AJUDANTE.replaceAll(".", "\\.")}\\}`).test(celular.shell("dumpsys alarm"));
    conferir("a hora de acordar está marcada", marcada());
    celular.shell(`input keyevent HOME; am force-stop ${AJUDANTE}`);
    conferir("fechado à força, não está mais", !marcada());
    await abrirOAjudante();
    await ate("aberto, está de novo", marcada, 15);
    conferir("uns minutos parado não são motivo de aviso", !/deixou parado/.test(celular.escrito()), celular.escrito());

    // Esperar uma noite não dá: a hora em que ele devia ter acordado passa a ser de três horas antes de o celular ligar.
    const acordarAtrasado = (porque) => {
      celular.shell(`input keyevent HOME; am force-stop ${AJUDANTE}; run-as ${AJUDANTE} sed -i 's/name="hora" value="[0-9]*"/name="hora" value="-10800000"/' shared_prefs/ajudante.xml`);
      aHoraMarcada(porque, "--include-stopped-packages");
    };
    // O celular que se reinicia de madrugada só avisa os aplicativos quando a pessoa o desbloqueia.
    acordarAtrasado("android.intent.action.BOOT_COMPLETED");
    await ate("ligado o celular, a hora está marcada", marcada, 30);
    conferir("e as horas até o desbloquearem não contam", !avisos().some((a) => /deixou parado/.test(a)));
    acordarAtrasado(`${AJUDANTE}.HORA`);
    await ate("avisou", temAviso(/^O celular me deixou parado: /), 60);
    await celular.tocarEm(await abrirAGaveta(/^O celular me deixou parado$/));
    dizer("na tela:", (await rolarAte(/^O celular me deixou parado por [34] horas, até hoje às \d+h\d\d\. Nesse tempo, não olhei a TV\.$/)).texto);
    celular.foto("parado pelo celular");
    conferir("o aviso saiu", !avisos().some((a) => /deixou parado/.test(a)));
    await tocarRolando(/^Já ajustei$/);
    await esperar(1000);
    conferir("com os ajustes feitos, não diz mais nada", !/deixou parado/.test(celular.escrito()), celular.escrito());
    conferir("e eles continuam à vista, como feitos", /Bateria sem restrição/.test(celular.escrito()));
  });

  await parte("reiniciado, o celular volta a olhar sem ninguém abrir nada", async () => {
    celular.adb("reboot");
    await esperar(20_000);
    // A olhada que estava a caminho quando ele se apagou também chega, e não é dele ligado de novo.
    const { noticia } = await ajudante();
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
    await ate("e o controle da TV está no alto", oAlto(/^Dark, /), 60);
  });
}

// É o que vai para os celulares. Para o Android ele não é o mesmo dos testes, que sai antes.
if (TRECHO === "versoes") await parte("o assinado instala, abre e só aceita um Quero Ver com https", async () => {
  celular.adb("uninstall", AJUDANTE);
  celular.adb("install", join(PRONTOS, `ajudante-${versaoPronta()}.apk`));
  const convidar = (outraCasa) => celular.shell(`am start -a android.intent.action.VIEW -d 'quero-ver-ajudante://ligar?casa=${outraCasa}&convite=nenhum' ${AJUDANTE}`);
  convidar(casa.endereco);
  await celular.achar("Falta ligar ao Quero Ver");
  convidar("https://quero-ver.example");
  const doConvite = "O que a TV mostra vai só para o seu Quero Ver: quero-ver.example.";
  await celular.achar(doConvite);
  celular.foto("o assinado");
  // O Android refaz as telas quando as cores ou os botões do celular mudam, e o convite que ainda não foi aceito continua nela.
  const botoes = (quais) => celular.shell(`cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.${quais} || true`);
  botoes("threebutton");
  await esperar(3000);
  botoes("gestural");
  await esperar(3000);
  dizer("o que o Android fez com a tela:\n" + daTela());
  await celular.achar(doConvite);
});

dizer("registro do ajudante:\n" + celular.shell("logcat -d -s QueroVer:V AndroidRuntime:E | tail -80"));
dizer(falhas ? `${falhas} falhas` : "tudo certo");
// O que ainda não saiu para o registro se perderia com o fim.
await new Promise((pronto) => process.stdout.write("", pronto));
process.exit(falhas ? 1 : 0);
