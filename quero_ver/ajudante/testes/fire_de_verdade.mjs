/**
 * O leitor da Fire TV contra a depuração de um Android de verdade: uma TV emulada das versões em que os Fire TV Stick se
 * baseiam. Responde à pergunta na tela dela, sem a caixinha de lembrar e depois com ela, e, já conhecido, confere o que ela
 * conta tocando, em pausa, no fim do vídeo, na tela inicial, num aplicativo que não diz nada ao Android e apagada, em qual Wi-Fi
 * está, se atende ao pausar e ao tocar do ajudante e se abre um título pelo endereço dele, também dormindo.
 *
 * Uso: node fire_de_verdade.mjs TV, pelo nome que o adb lhe dá, com a depuração dela na porta 5555 desta máquina, o tocador.apk
 * nesta pasta e a org.json no JSON_JAR, como no marcas.test.mjs.
 */

import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { mkdtempSync, readFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { peloSom } from "../../servidor/a_fundo.js";
import { olhadaCerta } from "../../servidor/tv.js";
import { aparelho, dizer, esperar } from "./aparelho.mjs";
import { compilar } from "./compilar.mjs";

const tv = aparelho(process.argv[2]);
const classes = compilar(resolve("classes")).split(":").map((parte) => resolve(parte)).join(":");

/** Um celular novo, que nenhuma TV conhece: a pasta em que o ajudante guarda quem ele é. */
const celularNovo = () => mkdtempSync(join(tmpdir(), "celular-"));

/**
 * O celular que esta TV já conhece. Quem escreve a lista dos que ela conhece é o emulador, e o Android dela não consegue pôr
 * mais ninguém ali, nem com a caixinha marcada: nela está só o adb desta máquina, e o celular usa a chave dele.
 */
function celularConhecido() {
  const pasta = celularNovo();
  const chave = join(homedir(), ".android", "adbkey");
  const [certificado, cofre] = ["certificado.pem", "identidade.p12"].map((nome) => join(pasta, nome));
  execFileSync("openssl", ["req", "-new", "-x509", "-key", chave, "-subj", "/CN=adb", "-days", "30", "-out", certificado]);
  execFileSync("openssl", ["pkcs12", "-export", "-inkey", chave, "-in", certificado, "-name", "ajudante", "-passout", "pass:quero-ver", "-out", cofre]);
  return pasta;
}

/** Roda o ajudante de fora do celular, na pasta dele, com os `dados` do pedido (Olhar.java). O `aoDizer` recebe o que ele vai dizendo. */
const rodar = (pasta, pedido, { aoDizer = () => {}, dados = [] } = {}) => new Promise((pronto, falhou) => {
  const programa = spawn("java", ["-cp", classes, "quero.ver.ajudante.tv.Olhar", pedido, "fire", "127.0.0.1", ...dados], { cwd: pasta, timeout: 90_000 });
  let escrito = "";
  let erro = "";
  programa.stdout.on("data", (pedaco) => {
    escrito += pedaco;
    aoDizer(String(pedaco));
  });
  programa.stderr.on("data", (pedaco) => (erro += pedaco));
  programa.on("close", (codigo) => (codigo ? falhou(new Error(erro || `saiu com ${codigo}`)) : pronto(escrito.trim())));
});

/** O que a TV anotou da pergunta: serve quando ela não aparece ou não vale. */
const daPergunta = () => tv.shell("logcat -d").split("\n").filter((l) => /AdbDebugging|UsbDebugging/.test(l)).slice(-30).join("\n");

/** Responde que sim à pergunta da depuração, na tela da TV. Na segunda vez, com a caixinha de lembrar deste celular marcada. */
async function aceitar(vez) {
  const SIM = /^(OK|Allow)$/i;
  await tv.achar(SIM, 40).catch((erro) => {
    dizer("na tela da TV:", tv.escrito());
    throw new Error(`${erro.message}\n${daPergunta()}`);
  });
  dizer("na tela da TV:", tv.escrito());
  if (vez === 2) {
    const caixinha = () => tv.tela().find((no) => no.classe === "CheckBox");
    await tv.tocarEm(caixinha());
    assert.equal(caixinha()?.marcado, true, "a caixinha ficou marcada");
  }
  tv.foto(`a TV pergunta ${vez}`);
  await tv.tocar(SIM, 20);
}

const conhecido = celularConhecido();
const olhar = async (leituras = {}) => {
  const vista = JSON.parse(await rodar(conhecido, "olhar", { dados: [JSON.stringify(leituras)] }));
  dizer(JSON.stringify(vista).slice(0, 1500));
  return vista;
};
const apertar = (tecla, vezes = 1) => rodar(conhecido, "apertar", { dados: [tecla, String(vezes)] });
const tocar = async (pedido) => {
  tv.shell(`am start -n quero.ver.tocador/.Tocador --es titulo Dark --es mais Segredos --ei duracao 3000 ${pedido}`);
  await esperar(5000);
};

// Sem a depuração pela rede, que nas Fire TV é a única, o Android 11 fecha a pergunta por não ver um cabo USB.
tv.adb("tcpip", "5555");
await esperar(3000);
tv.adb("wait-for-device");
dizer("Android", tv.shell("getprop ro.build.version.release"), "| pergunta antes de aceitar:", tv.shell("getprop ro.adb.secure") || "0", "| pela rede:", tv.shell("getprop service.adb.tcp.port") || "não");
tv.adb("install", "-r", "tocador.apk");
if (tv.shell("getprop ro.adb.secure") === "1") {
  const perguntas = [];
  const dito = await rodar(celularNovo(), "ligar", {
    aoDizer: (pedaco) => {
      if (/^na TV:/m.test(pedaco)) perguntas.push(aceitar(perguntas.length + 1).catch((erro) => dizer("não aceitei:", erro.message)));
    },
  });
  dizer(dito);
  await Promise.all(perguntas);
  // Ela aceita as três, mas não lembra de ninguém: o ajudante percebe, pede a caixinha e, na terceira, para de incomodar.
  assert.deepEqual([perguntas.length, dito.match(/marque a caixinha Sempre permitir antes de aceitar/g)?.length, dito.split("\n").at(-1)], [3, 2, "desistiu"], daPergunta());
}
assert.match(await rodar(conhecido, "ligar"), /^ligada /, "quem ela já conhece entra sem pergunta nenhuma");

await tocar("--ei posicao 600");
let vista = await olhar();
assert.deepEqual([vista.ligada, vista.app, vista.tocando, vista.titulo, vista.mais], [true, "quero.ver.tocador", true, "Dark", "Segredos"]);
assert.ok(vista.posicao > 603_000 && vista.posicao < 660_000, `tocando desde os 600 s, está em ${vista.posicao}`);
// Todo Android emulado está num Wi-Fi com este nome.
const { wifi } = JSON.parse(readFileSync(join(conhecido, "fire-127.0.0.1.json"), "utf8"));
dizer("está no Wi-Fi", wifi);
assert.equal(wifi, "AndroidWifi");
// O Android 11 responde numa linha só, e o 9 não responde nada. A Fire TV esconde o nome em alguns dos lugares em que ele é escrito: o
// ajudante o procura em todos, e cada um conta.
const fonte = readFileSync(new URL("../src/quero/ver/ajudante/tv/Android.java", import.meta.url), "utf8");
const perguntar = (qual) => tv.shell(`${new Function(`return ${fonte.match(new RegExp(` ${qual} = ([^]*?);\\n`))[1]}`)()}; true`);
const estado = perguntar("COMO_ESTA_O_WIFI");
dizer("como ela diz que está:", estado || "não sabe dizer");
assert.equal(estado, tv.shell("getprop ro.build.version.sdk") >= 30 ? 'Wifi is connected to "AndroidWifi"' : "");
const lugares = perguntar("EM_QUE_REDE").split("\n").map((linha) => linha.trim());
dizer("onde ela escreve o nome dele:", JSON.stringify(lugares));
assert.ok(lugares.filter((linha) => linha.includes('"AndroidWifi"')).length >= 3, `em três lugares ou mais, entre aspas. As redes: ${tv.shell("dumpsys wifi | grep -E 'Net ID: |ID: [0-9]+ SSID: ' | cut -c1-300")}`);

await tocar("--ei posicao 660 --ez pausa true");
vista = await olhar();
assert.deepEqual([vista.app, vista.tocando, vista.posicao], ["quero.ver.tocador", false, 660_000]);

await apertar("tocar");
await esperar(3000);
vista = await olhar();
assert.equal(vista.tocando, true, "o tocar do ajudante chegou a ela");
assert.ok(vista.posicao > 662_000 && vista.posicao < 720_000, `de volta desde os 660 s, está em ${vista.posicao}`);
await apertar("pausar");
const { tocando, posicao } = await olhar();
assert.equal(tocando, false, "e o pausar também");
await esperar(3000);
assert.equal((await olhar()).posicao, posicao, "em pausa, o vídeo não anda");
await apertar("adiantar", 2);
assert.equal((await olhar()).posicao, posicao + 60_000, "os dois toques no avançar chegaram a ela");
await apertar("voltar");
vista = await olhar();
assert.deepEqual([vista.posicao, vista.tocando], [posicao + 30_000, false], "e o voltar, sem tirar da pausa");

await tocar("--ei posicao 2998");
vista = await olhar();
const { parou } = olhadaCerta(vista);
assert.deepEqual([vista.titulo, vista.tocando, vista.posicao, parou], ["Dark", undefined, 3_000_000, true], "o vídeo que acabou parou no fim dele");

tv.shell("input keyevent HOME");
await esperar(4000);
vista = await olhar();
assert.equal(vista.ligada, true);
assert.notEqual(vista.app, "quero.ver.tocador");
assert.equal(vista.titulo, undefined, "o que ficou em pausa não é o que ela mostra");

// O aplicativo que não diz nada ao Android: o celular lê por fora se ele toca e o que está escrito na tela.
const LEITURAS = { "quero.ver.tocador": ["som", "partes", "tela"] };
tv.shell("am force-stop quero.ver.tocador");
await tocar("--ez calado true");
vista = await olhar(LEITURAS);
assert.deepEqual([vista.app, vista.tocando, vista.titulo, peloSom(vista.aFundo.som)], ["quero.ver.tocador", undefined, undefined, true]);
assert.match(vista.aFundo.tela, /^[\d,]+\ttitle\tDark\n[\d,]+\tsummary\tSegredos$/m);
assert.match(vista.aFundo.partes, /\btitle summary\b/);
tv.foto("o aplicativo calado");
// Ele também não atende às teclas, e o pedido não pode dar em erro por isso.
await apertar("pausar");
await tocar("--ez calado true --ez pausa true");
assert.equal(peloSom((await olhar(LEITURAS)).aFundo.som), false);

// O que é uma página da internet por dentro só diz o que tem a quem já a leu uma vez. Há TV emulada sem o que abre páginas.
const comPaginas = tv.shell("pm list packages").match(/\S*webview\S*/)?.[0];
dizer("quem abre páginas:", comPaginas || "ninguém");
if (comPaginas) {
  const naPagina = async () => {
    tv.shell("am force-stop quero.ver.tocador");
    await tocar("--ez calado true --ez pagina true --ez pausa true");
  };
  await naPagina();
  // Há leitura que não encontra tela nenhuma, com a máquina emprestada ocupada: aqui é só para o registro.
  const lida = () => tv.shell("rm -f /data/local/tmp/pagina.xml; uiautomator dump /data/local/tmp/pagina.xml; cat /data/local/tmp/pagina.xml; true").includes("Segredos");
  dizer("três leituras seguidas da mesma página:", lida(), lida(), lida());
  await naPagina();
  const { aFundo } = await olhar(LEITURAS);
  tv.foto("a página da internet");
  assert.match(aFundo.tela, /\tDark\n.*\tSegredos$/);
  assert.match(aFundo.feita, /\bWebView\b/);
}

// O endereço de um título abre no aplicativo que o conhece, já tocando. Quem abre qualquer endereço, como um navegador, fica de fora.
const abrir = async (link, mais) => {
  const disse = await rodar(conhecido, "abrir", { dados: [JSON.stringify({ link, aplicativos: ["quero.ver.tocador"], ...mais })] });
  dizer(disse);
  await esperar(5000);
  return disse;
};
const PAGINA = "cmd package query-activities --brief -a android.intent.action.VIEW -d";
dizer("quem abre qualquer endereço:", tv.shell(`${PAGINA} https://quero-ver.invalid/`));
tv.shell("am force-stop quero.ver.tocador");
assert.match(await abrir("https://tocador.example/ver?titulo=Pingu&duracao=300"), /^Starting: Intent \{ act=android\.intent\.action\.VIEW .*cmp=quero\.ver\.tocador\/\.Tocador \}/m);
vista = await olhar();
assert.deepEqual([vista.app, vista.tocando, vista.titulo], ["quero.ver.tocador", true, "Pingu"]);
// Com ele já aberto, vem o seguinte no lugar.
await abrir("https://tocador.example/ver?titulo=Dark&duracao=3000");
assert.equal((await olhar()).titulo, "Dark");
const ninguem = await abrir("https://outro.example/ver");
assert.match(ninguem, /^nenhum aplicativo abre https:\/\/outro\.example\/ver\nquero\.ver\.tocador:\n/);
assert.match(ninguem, /Authority: "tocador\.example"/, "e ela conta os que ele abre");
assert.equal((await olhar()).titulo, "Dark", "a TV fica como estava");

/** O que está na TV depois de abrir este título, e se ela está ligada. */
const depoisDeAbrir = async (titulo, mais) => {
  const disse = await abrir(`https://tocador.example/ver?titulo=${titulo}&duracao=300`, mais);
  const { ligada, app, titulo: qual } = await olhar();
  return [disse.split("\n")[0].split(" ")[0], ligada, app === "quero.ver.tocador" && qual];
};
// No toque da pessoa, ela volta antes à tela inicial, e o que abre fica na frente dela.
assert.deepEqual(await depoisDeAbrir("Pingu", { acordar: true }), ["Starting:", true, "Pingu"]);
tv.shell("input keyevent SLEEP");
await esperar(4000);
assert.deepEqual((await depoisDeAbrir("Matrix")).slice(0, 2), ["continua", false], "sem o toque, ninguém a acorda");
assert.deepEqual(await depoisDeAbrir("Duna", { acordar: true }), ["Starting:", true, "Duna"]);
// A tela de descanso, que nem toda TV emulada tem, sai da frente do que abre.
tv.shell("am start -n com.android.systemui/.Somnambulator");
await esperar(5000);
const forca = () => tv.shell("dumpsys power | grep mWakefulness=").trim();
dizer("na tela de descanso:", forca());
if (forca().endsWith("Dreaming")) {
  assert.deepEqual(await depoisDeAbrir("Dark"), ["Starting:", true, "Dark"]);
  assert.match(forca(), /=Awake$/);
}
dizer("tudo certo");
process.exit(0);
