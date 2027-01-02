/**
 * Uma TV da LG, uma da Samsung, uma Fire TV e uma Google TV de mentira, para os testes do ajudante: atendem nas mesmas portas e com as
 * mesmas conversas das de verdade, tiradas das bibliotecas abertas que falam com elas (aiowebostv, samsungtvws, adb-shell,
 * androidtvremote2 e PyChromecast). O código que a Google TV mostra se testa com a emulada (ensaio.mjs).
 *
 * Cada uma recebe o endereço em que fica e devolve a TV: o que ela mostra são os campos dela, que o teste muda à vontade.
 */

import { execFile, execFileSync, spawn } from "node:child_process";
import { createHash, createPublicKey, publicDecrypt, randomBytes, constants } from "node:crypto";
import { once } from "node:events";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import http from "node:http";
import https from "node:https";
import net from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import tls from "node:tls";
import { fileURLToPath } from "node:url";

/** O sal que a RFC 6455 manda misturar à chave de quem pede uma conversa por WebSocket. */
const SAL = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
const [TEXTO, FIM, PING, PONG] = [1, 8, 9, 10];

/** O certificado que a própria TV assina, como o das de verdade: {key, cert}. */
function certificado(quem = "TV") {
  const pem = execFileSync("openssl", ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", "-", "-out", "-", "-days", "30", "-subj", `/CN=${quem.replaceAll("/", "\\/")}`], { stdio: ["ignore", "pipe", "ignore"] });
  return { key: pem, cert: pem };
}

function quadro(tipo, corpo, ultimo = true) {
  const bytes = Buffer.from(corpo);
  const tamanho = bytes.length < 126 ? Buffer.from([bytes.length]) : bytes.length < 65536 ? Buffer.from([126, bytes.length >> 8, bytes.length & 255]) : Buffer.concat([Buffer.from([127]), (() => {
    const oito = Buffer.alloc(8);
    oito.writeBigUInt64BE(BigInt(bytes.length));
    return oito;
  })()]);
  return Buffer.concat([Buffer.from([(ultimo ? 0x80 : 0) | tipo]), tamanho, bytes]);
}

/** Atende uma conversa por WebSocket. `aoOuvir` recebe cada recado, já lido pelo `ler`; o que volta manda recados e encerra. */
function conversar(pedido, ligacao, aoOuvir, ler = JSON.parse) {
  ligacao.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${createHash("sha1").update(pedido.headers["sec-websocket-key"] + SAL).digest("base64")}\r\n\r\n`);
  const conversa = {
    /** Os recados compridos vão em dois pedaços, com um ping no meio, como a regra deixa. */
    mandar(recado) {
      const texto = Buffer.from(JSON.stringify(recado));
      if (texto.length < 400) return ligacao.write(quadro(TEXTO, texto));
      ligacao.write(Buffer.concat([quadro(TEXTO, texto.subarray(0, 300), false), quadro(PING, "oi"), quadro(0, texto.subarray(300))]));
    },
    encerrar: () => ligacao.end(quadro(FIM, "")),
    pongs: 0,
  };
  let guardado = Buffer.alloc(0);
  ligacao.on("data", (pedaco) => {
    guardado = Buffer.concat([guardado, pedaco]);
    while (guardado.length >= 6) {
      let tamanho = guardado[1] & 127;
      let onde = 2;
      if (!(guardado[1] & 128)) return ligacao.destroy(new Error("quem liga tem de embaralhar"));
      if (tamanho === 126) [tamanho, onde] = [guardado.readUInt16BE(2), 4];
      if (guardado.length < onde + 4 + tamanho) return;
      const mistura = guardado.subarray(onde, onde + 4);
      const corpo = Buffer.from(guardado.subarray(onde + 4, onde + 4 + tamanho).map((b, i) => b ^ mistura[i % 4]));
      const tipo = guardado[0] & 15;
      guardado = guardado.subarray(onde + 4 + tamanho);
      if (tipo === PONG) conversa.pongs++;
      if (tipo === TEXTO) aoOuvir(ler(corpo.toString()));
    }
  });
  ligacao.on("error", () => {});
  return conversa;
}

const ouvir = (servidor, porta, endereco) => new Promise((pronto, falhou) => servidor.once("error", falhou).listen(porta, endereco, () => pronto(servidor)));

/**
 * O que toda TV daqui tem em comum: atender em `portas`, [[servidor, porta]], cortar as ligações que estão abertas, sem deixar de
 * atender, e fechar tudo no fim. As que têm controle avisam de cada tecla ao `aoTocar`, se o teste puser um.
 */
async function atender(tv, endereco, portas) {
  const abertas = new Set();
  for (const [servidor, porta] of portas) {
    servidor.on(servidor instanceof tls.Server ? "secureConnection" : "connection", (ligacao) => {
      abertas.add(ligacao);
      ligacao.on("close", () => abertas.delete(ligacao)).on("error", () => {});
    });
    await ouvir(servidor, porta, endereco);
  }
  tv.cortar = () => {
    for (const ligacao of abertas) ligacao.destroy();
  };
  tv.fechar = () => {
    tv.cortar();
    for (const [servidor] of portas) servidor.close();
  };
  return tv;
}

/**
 * A LG: {ligada, app, tocando, aceita, demora}. `nova` é a que só atende na porta cifrada e recusa o pedido assinado; sem ela, a
 * que só atende na outra e não sabe dizer se está ligada nem se toca. O `aceita` é a resposta da pessoa à pergunta na tela, com
 * null para quem não responde, a `demora`, quanto ela leva, e o `mais`, {serviço: resposta}, o que a TV sabe além do que o
 * ajudante pergunta. A `foto` são os bytes da que ela tira da tela, null na que não tira, e a `fotoEm`, o endereço em que diz que ela
 * está, no lugar do certo. O `wifi` é o nome do em que ela está, vazio na que está no cabo e null na que não sabe dizer. O que o celular
 * mandou abrir ou fechar fica no `mandou`, [serviço, dados]. As teclas do controle só valem com um vídeo aberto, e as de voltar e de
 * avançar ficam nos `pulos`. As do controle inteiro chegam por outra conversa, num endereço só daquela vez, e ficam nos `botoes`; a que não
 * tem esse controle é a `semControle`. O pedido que a desliga também a liga, e o `aoDesligar` diz se ela "responde", fica "muda", "some" da
 * rede ou o "recusa".
 */
export async function abrirLg(endereco, { nova = true } = {}) {
  const tv = { ligada: "Active", app: "netflix", tocando: "playing", aceita: true, demora: 50, chaves: new Set(), perguntou: 0, mais: {}, foto: null, fotoEm: "", fotos: 0, wifi: "Casa 2G", mandou: [], pulos: [], botoes: [], semControle: false, aoDesligar: "responde", aplicativos: [["netflix", "Netflix"], ["com.wbd.stream", "HBO Max"], ["com.webos.app.livetv", "Live TV"]] };
  let caminhoDaFoto;
  let caminhoDosBotoes;
  /** Cada foto fica num endereço só dela. */
  const fotografar = () => {
    if (!tv.foto) return null;
    tv.fotos++;
    caminhoDaFoto = `/resources/${randomBytes(8).toString("hex")}/capture.jpg`;
    return { imageUri: (tv.fotoEm || `${nova ? "https" : "http"}://${endereco}:${nova ? 3001 : 3000}`) + caminhoDaFoto };
  };
  const paginas = ({ url }, resposta) => {
    resposta.writeHead(url === caminhoDaFoto ? 200 : 404, { "content-type": "image/jpeg" });
    resposta.end(url === caminhoDaFoto ? tv.foto : "");
  };
  const servidor = nova ? https.createServer(certificado(), paginas) : http.createServer(paginas);
  const botao = (texto) => {
    const nome = texto.match(/^type:button\nname:(\w+)\n\n$/)?.[1];
    tv.botoes.push(nome);
    tv.aoTocar?.(nome);
  };
  servidor.on("upgrade", (pedido, ligacao) => {
    if (pedido.url === caminhoDosBotoes) return conversar(pedido, ligacao, botao, String);
    let entrou = false;
    const certo = (id, payload) => conversa.mandar({ type: "response", id, payload: { returnValue: true, ...payload } });
    const erro = (id, dizeres) => conversa.mandar({ type: "error", id, error: dizeres, payload: {} });
    const aceitar = (id, chave) => {
      entrou = true;
      tv.chaves.add(chave);
      conversa.mandar({ type: "registered", id, payload: { "client-key": chave } });
    };
    const emQueRede = () => tv.wifi !== null && {
      wired: { state: tv.wifi ? "disconnected" : "connected" }, wifi: tv.wifi ? { state: "connected", interfaceName: "wlan0", ssid: tv.wifi } : { state: "disconnected" },
    };
    const respostas = {
      [`com.webos.service.connectionmanager/${nova ? "getStatus" : "getstatus"}`]: emQueRede,
      "com.webos.applicationManager/getForegroundAppInfo": () => ({ appId: tv.app, windowId: "", processId: "1" }),
      "com.webos.service.tvpower/power/getPowerState": () => nova && { state: tv.ligada, processing: tv.andamento },
      "com.webos.media/getForegroundAppInfo": () => nova && { foregroundAppInfo: tv.tocando ? [{ appId: tv.app, playState: tv.tocando, type: "media" }] : [] },
      "tv/executeOneShot": fotografar,
      "com.webos.service.networkinput/getPointerInputSocket": () => !tv.semControle && {
        socketPath: `${nova ? "wss" : "ws"}://${endereco}:${nova ? 3001 : 3000}${(caminhoDosBotoes = `/resources/${randomBytes(8).toString("hex")}/netinput.pointer.sock`)}`,
      },
      "media.controls/play": () => tv.tocando && ((tv.tocando = "playing"), {}),
      "media.controls/pause": () => tv.tocando && ((tv.tocando = "paused"), {}),
      "media.controls/rewind": () => tv.tocando && (tv.pulos.push("voltou"), {}),
      "media.controls/fastForward": () => tv.tocando && (tv.pulos.push("avançou"), {}),
      "com.webos.applicationManager/listLaunchPoints": () => ({ launchPoints: tv.aplicativos.map(([id, title]) => ({ id, title, icon: `http://${endereco}:3000/${"i".repeat(200)}` })) }),
      "com.webos.applicationManager/listApps": () => ({ apps: tv.aplicativos.map(([id, title]) => ({ id, title, deeplinkingParams: '{"contentTarget":"$CONTENTID"}' })) }),
      "system.launcher/launch": ({ id }) => tv.aplicativos.some(([dele]) => dele === id) && ((tv.app = id), { id, sessionId: "1" }),
      "system.launcher/close": ({ id }) => ((tv.app = tv.app === id ? "" : tv.app), { sessionId: "" }),
    };
    const conversa = conversar(pedido, ligacao, ({ id, type, uri = "", payload }) => {
      if (type === "hello") return conversa.mandar({ type: "hello", id, payload: { protocolVersion: 1, deviceType: "tv", deviceOS: "webOS", deviceOSVersion: "7.2.0", deviceUUID: "lg-de-mentira", pairingTypes: ["PIN", "PROMPT"] } });
      if (type === "register") {
        if (nova && payload.manifest.signed) return erro(id, "403 invalid manifest");
        const chave = payload["client-key"];
        if (tv.chaves.has(chave)) return aceitar(id, chave);
        tv.perguntou++;
        certo(id, { pairingType: "PROMPT" });
        return tv.aceita === null || setTimeout(() => (tv.aceita ? aceitar(id, randomBytes(8).toString("hex")) : erro(id, "403 User rejected pairing")), tv.demora);
      }
      const qual = uri.replace("ssap://", "");
      if (entrou && qual === "system/turnOff" && tv.aoDesligar !== "recusa") {
        Object.assign(tv, tv.ligada === "Active" ? { ligada: "Active Standby", app: "" } : { ligada: "Active" });
        if (tv.aoDesligar === "some") ligacao.destroy();
        return tv.aoDesligar === "responde" && certo(id, {});
      }
      if (entrou && qual.startsWith("system.launcher/")) tv.mandou.push([qual.split("/")[1], payload]);
      const resposta = entrou && (respostas[qual]?.(payload) || tv.mais[qual]);
      resposta ? certo(id, resposta) : erro(id, entrou ? "404 no such service or method" : "401 insufficient permissions");
    });
    tv.conversa = conversa;
  });
  return atender(tv, endereco, [[servidor, nova ? 3001 : 3000]]);
}

/**
 * A Samsung: {ligada, app, aceita, quieta, quadro}, e a `quieta` não manda recados que ninguém pediu. `nova` é a que conversa na porta
 * cifrada, diz se está ligada e dá a lista dos aplicativos; sem ela, a que faz tudo na porta aberta e só responde ligada. As teclas que o
 * celular apertou ficam nas `teclas`. A de ligar e desligar, no `quadro`, só vale segurada, e um toque o põe na parede, em `arte`.
 */
export async function abrirSamsung(endereco, { nova = true } = {}) {
  const tv = { ligada: "on", app: "3201907018807", aceita: true, chave: "", quadro: false, arte: false, perguntas: [], teclas: [], aplicativos: { "3201907018807": "Netflix", "3202301029760": "HBO Max", "111299001912": "YouTube", "org.tizen.browser": "Internet" } };
  const porHttp = (pedido, resposta) => {
    const caminho = new URL(pedido.url, "http://tv").pathname;
    tv.perguntas.push(caminho);
    const id = caminho.match(/^\/api\/v2\/applications\/(.+)$/)?.[1];
    const aparelho = { id: "uuid:samsung-de-mentira", name: "[TV] Samsung da sala", type: "Samsung SmartTV", device: { duid: "uuid:samsung-de-mentira", name: "[TV] Samsung da sala", modelName: "QN65", ...(nova && { PowerState: tv.ligada, FrameTVSupport: String(tv.quadro) }) } };
    const corpo = id ? tv.aplicativos[id] && { id, name: tv.aplicativos[id], running: tv.app === id, version: "1.0", visible: tv.app === id } : caminho === "/api/v2/" && aparelho;
    resposta.writeHead(corpo ? 200 : 404, { "content-type": "application/json" });
    resposta.end(JSON.stringify(corpo || { code: 404, message: "Not found error.", status: 404 }));
  };
  const porConversa = (pedido, ligacao) => {
    const { pathname, searchParams } = new URL(pedido.url, "http://tv");
    if (pathname !== "/api/v2/channels/samsung.remote.control" || Buffer.from(searchParams.get("name"), "base64").toString() !== "Quero Ver") return ligacao.destroy();
    let segurou = Infinity;
    const teclar = ({ Cmd, DataOfCmd }) => {
      if (Cmd === "Press") return (segurou = Date.now());
      const segurada = Cmd === "Release" && Date.now() - segurou >= SEGURADA;
      tv.teclas.push(segurada ? `${DataOfCmd} segurada` : DataOfCmd);
      tv.aoTocar?.(DataOfCmd);
      if (DataOfCmd !== "KEY_POWER") return;
      if (tv.quadro && !segurada && tv.ligada === "on") tv.arte = true;
      else tv.ligada = tv.ligada === "on" ? "standby" : "on";
    };
    const conversa = conversar(pedido, ligacao, ({ method, params }) => {
      if (method === "ms.remote.control" && params.TypeOfRemote === "SendRemoteKey") teclar(params);
      if (method !== "ms.channel.emit" || params.event !== "ed.installedApp.get" || !nova) return;
      if (!tv.quieta) conversa.mandar({ event: "ed.edenTV.update", data: {} });
      conversa.mandar({ event: "ed.installedApp.get", from: "host", data: { data: Object.entries(tv.aplicativos).map(([appId, name]) => ({ appId, app_type: appId.startsWith("org.") ? 4 : 2, icon: "/opt/share/webappservice/icone.png", is_lock: 0, name })) } });
    });
    const conhece = !nova || (tv.chave && searchParams.get("token") === tv.chave);
    if (!conhece && !tv.aceita) return conversa.mandar({ event: "ms.channel.unauthorized" });
    if (nova) tv.chave ||= String(randomBytes(4).readUInt32BE());
    conversa.mandar({ event: "ms.channel.connect", data: { clients: [], id: "1", ...(nova && { token: tv.chave }) } });
  };
  const aberta = http.createServer(porHttp).on("upgrade", (pedido, ligacao) => (nova ? ligacao.destroy() : porConversa(pedido, ligacao)));
  const cifrada = nova && https.createServer(certificado(), porHttp).on("upgrade", porConversa);
  return atender(tv, endereco, [[aberta, 8001], ...(nova ? [[cifrada, 8002]] : [])]);
}

/** Por quanto tempo a Samsung que vira um quadro quer a tecla apertada para se desligar. */
const SEGURADA = 2500;
/** Quanto a Google TV leva para montar o teclado de cada controle que se liga a ela. A tecla que chega antes disso se perde. */
const MONTANDO_O_TECLADO = 200;
/** Como a Google TV se apresenta no certificado dela: o modelo, o nome e o número. */
const DA_GOOGLE = "atvremote/modelo/modelo/TV da sala/AA:BB:CC:DD:EE:FF";

const inteiro = (n) => (n > 127 ? [(n & 127) | 128, ...inteiro(n >>> 7)] : [n]);

/** Uma mensagem como a Google TV as escreve: {campo: número, texto ou outra mensagem}. */
const mensagem = (campos) => Object.entries(campos).flatMap(([campo, valor]) => {
  if (typeof valor === "number") return [...inteiro(campo << 3), ...inteiro(valor)];
  const bytes = typeof valor === "string" ? [...Buffer.from(valor)] : mensagem(valor);
  return [...inteiro((campo << 3) | 2), ...inteiro(bytes.length), ...bytes];
});

/** A do controle dela, com o tamanho na frente. */
function noControle(campos) {
  const bytes = mensagem(campos);
  return Buffer.from([...inteiro(bytes.length), ...bytes]);
}

/** Os textos de uma mensagem, pelo número do campo de cada um. As do Cast não têm nenhum de mais de dois bytes de tamanho. */
function textosDa(bytes) {
  const textos = {};
  for (let i = 0; i < bytes.length; ) {
    const campo = bytes[i++];
    let tamanho = bytes[i++];
    if (campo & 7 && tamanho > 127) tamanho = (tamanho & 127) | (bytes[i++] << 7);
    if (campo & 7) textos[campo >> 3] = bytes.subarray(i, (i += tamanho)).toString();
  }
  return textos;
}

/**
 * O Cast dela: responde com o aplicativo e o que ele toca, {nome, titulo, mais, tocando, posicao, duracao}, em segundos. Null é o que não
 * conta nada.
 */
const peloCast = (tv) => (ligacao) => {
  let guardado = Buffer.alloc(0);
  ligacao.on("data", (pedaco) => {
    guardado = Buffer.concat([guardado, pedaco]);
    while (guardado.length >= 4 && guardado.length >= 4 + guardado.readUInt32BE()) {
      const { 3: aQuem, 4: assunto, 6: recado } = textosDa(guardado.subarray(4, 4 + guardado.readUInt32BE()));
      guardado = guardado.subarray(4 + guardado.readUInt32BE());
      if (JSON.parse(recado).type !== "GET_STATUS") continue;
      const { nome, titulo, mais, tocando, posicao, duracao } = tv.cast || {};
      const app = { displayName: nome, transportId: "web-1", namespaces: titulo ? [{ name: "urn:x-cast:com.google.cast.media" }] : [] };
      const resposta = aQuem === "receiver-0"
        ? { type: "RECEIVER_STATUS", status: { applications: tv.cast ? [app] : [] } }
        : { type: "MEDIA_STATUS", status: [{ playerState: tocando ? "PLAYING" : "PAUSED", currentTime: posicao, media: { duration: duracao, metadata: { title: titulo, subtitle: mais } } }] };
      const corpo = Buffer.from(mensagem({ 1: 0, 2: aQuem, 3: "sender-0", 4: assunto, 5: 0, 6: JSON.stringify(resposta) }));
      const tamanho = Buffer.alloc(4);
      tamanho.writeUInt32BE(corpo.length);
      ligacao.write(Buffer.concat([tamanho, corpo]));
    }
  });
};

/**
 * A Google TV que já conhece o celular: {ligada, app, quieta, mandou, tecla, rede, cast}. Diz se está ligada e, sem a `quieta`, o
 * aplicativo da frente. Só atende à tecla de ligar e desligar, como a de verdade, e a `tecla` diz se ela "liga", "teima", fica "muda" ou
 * "some" da rede.
 * A `rede` é o que o Cast dela conta da rede em que está, null na que não conta nada, e o `cast`, o que ele conta do que toca (peloCast).
 * O que o celular mandou abrir ou apertar fica no `mandou`, em letras.
 */
export async function abrirGoogleConhecida(endereco) {
  const tv = { ligada: true, tecla: "liga", app: "com.google.android.apps.tv.launcherx", quieta: false, rede: null, cast: null, mandou: [] };
  const conversar = (ligacao) => {
    const comoEsta = () => {
      ligacao.write(noControle({ 40: { 1: Number(tv.ligada) } }));
      if (tv.ligada && !tv.quieta) ligacao.write(noControle({ 20: { 1: { 12: tv.app } } }));
    };
    let teclado = 0;
    let guardado = Buffer.alloc(0);
    ligacao.write(noControle({ 1: { 1: 639, 2: { 1: "Modelo 55", 2: "Marca", 6: "7.1.10351" } } }));
    ligacao.on("data", (pedaco) => {
      guardado = Buffer.concat([guardado, pedaco]);
      // Nenhuma das que o celular manda aqui passa de 127 bytes, e o tamanho é uma letra só.
      while (guardado.length && guardado.length > guardado[0]) {
        const veio = guardado.subarray(1, 1 + guardado[0]);
        guardado = guardado.subarray(1 + guardado[0]);
        const campo = (veio[0] & 127) | (veio[0] & 128 && veio[1] << 7);
        if (campo >> 3 === 1 && !teclado) {
          teclado = Date.now() + MONTANDO_O_TECLADO;
          ligacao.write(noControle({ 2: { 1: 639 } }));
        } else if (campo >> 3 === 2) comoEsta();
        else if (campo >> 3 === 10 && Date.now() >= teclado) {
          const tecla = (veio[3] & 127) | (veio[3] & 128 && veio[4] << 7);
          tv.mandou.push(`tecla ${tecla}`);
          tv.aoTocar?.(tecla);
          if (tecla !== 26 || tv.tecla === "muda") continue;
          if (tv.tecla !== "teima") tv.ligada = !tv.ligada;
          if (tv.tecla === "some") ligacao.destroy();
          else setTimeout(comoEsta, 50);
        } else if (campo >> 3 === 90) tv.mandou.push(veio.subarray(5).toString());
      }
    });
  };
  const paginas = http.createServer(({ url }, resposta) => {
    const tem = tv.rede && url === "/setup/eureka_info?params=wifi";
    resposta.writeHead(tem ? 200 : 404, { "content-type": "application/json" });
    resposta.end(tem ? JSON.stringify(tv.rede) : "");
  });
  return atender(tv, endereco, [
    [tls.createServer({ ...certificado(), requestCert: true, rejectUnauthorized: false }, conversar), 6466],
    [tls.createServer(certificado(DA_GOOGLE)), 6467], [paginas, 8008], [tls.createServer(certificado(), peloCast(tv)), 8009],
  ]);
}

/** A mesma, com a depuração ligada, que é a de uma Fire TV: fica em `depuracao`. */
export async function abrirGoogleComDepuracao(endereco) {
  const tv = await abrirGoogleConhecida(endereco);
  const fechar = tv.fechar;
  tv.depuracao = await abrirFire(endereco);
  tv.fechar = () => {
    tv.depuracao.fechar();
    fechar();
  };
  return tv;
}

/**
 * A Google TV que não conhece o celular: na porta do código, diz quem é no certificado; na do controle, recusa o do celular com
 * um alerta no meio da ligação cifrada. O servidor do Node só desliga, sem o alerta, e quem o manda aqui é o do openssl.
 */
export async function abrirGoogle(endereco) {
  const quemE = certificado(DA_GOOGLE);
  const pasta = mkdtempSync(join(tmpdir(), "google-"));
  writeFileSync(join(pasta, "tv.pem"), quemE.key);
  const recusa = spawn("openssl", ["s_server", "-accept", `${endereco}:6466`, "-cert", join(pasta, "tv.pem"), "-Verify", "1", "-verify_return_error"], { stdio: ["pipe", "pipe", "ignore"] });
  await once(recusa.stdout, "data");
  rmSync(pasta, { recursive: true });
  const tv = await atender({}, endereco, [[tls.createServer(quemE), 6467]]);
  const fechar = tv.fechar;
  tv.fechar = () => {
    recusa.kill();
    fechar();
  };
  return tv;
}

const letras = (quatro) => Buffer.from(quatro).readUInt32LE();
const [APRESENTAR, PROVAR, ABRIR, CERTO, ESCREVER, FECHAR] = ["CNXN", "AUTH", "OPEN", "OKAY", "WRTE", "CLSE"].map(letras);
const [SORTEIO, ASSINATURA, CHAVE] = [1, 2, 3];
/** O que o adb põe antes do sorteio ao assinar: o nome da mistura SHA-1. */
const SHA1 = Buffer.from("3021300906052b0e03021a05000414", "hex");

/** A chave pública no formato do adb, conferida número por número. */
function lerChave(texto) {
  const [corpo, dono] = texto.replace("\0", "").split(/ (.*)/);
  const bytes = Buffer.from(corpo, "base64");
  const numero = (de, ate) => BigInt(`0x${Buffer.from(bytes.subarray(de, ate)).reverse().toString("hex")}`);
  const n = numero(8, 264);
  const palavra = 1n << 32n;
  if (bytes.length !== 524 || bytes.readUInt32LE(0) !== 64) throw new Error("chave de outro tamanho");
  if ((n * numero(4, 8) + 1n) % palavra !== 0n) throw new Error("a conta do n está errada");
  if (numero(264, 520) !== (1n << 4096n) % n) throw new Error("a conta do r está errada");
  const base64url = (inteiro) => Buffer.from(inteiro.toString(16).padStart(inteiro === 65537n ? 6 : 512, "0"), "hex").toString("base64url");
  return { dono, chave: createPublicKey({ key: { kty: "RSA", n: base64url(n), e: base64url(BigInt(bytes.readUInt32LE(520))) }, format: "jwk" }) };
}

/**
 * O nome do Wi-Fi em cada lugar em que ela o escreve, na forma de um Android 9: sem aspas no primeiro. O `mostra` troca o de alguns e, com
 * o `estado`, faz dela um Android mais novo, que também responde numa linha só.
 */
const ondeDizOWifi = ({ wifi, mostra }) => (wifi ? { info: wifi, ...Object.fromEntries(["rede", "salvo", "trafego", "agente", "sinal"].map((onde) => [onde, `"${wifi}"`])), ...mostra } : mostra);

/** O nome que o Android dá a cada tecla que o celular manda pelo número (https://developer.android.com/reference/android/view/KeyEvent). */
const NOMES = {
  3: "HOME", 4: "BACK", 19: "DPAD_UP", 20: "DPAD_DOWN", 21: "DPAD_LEFT", 22: "DPAD_RIGHT", 23: "DPAD_CENTER", 24: "VOLUME_UP", 25: "VOLUME_DOWN", 85: "MEDIA_PLAY_PAUSE", 89: "MEDIA_REWIND",
  90: "MEDIA_FAST_FORWARD", 126: "MEDIA_PLAY", 127: "MEDIA_PAUSE", 164: "VOLUME_MUTE",
};
/** Quanto o vídeo anda com cada uma destas teclas, em milissegundos. */
const PULOS = { KEYCODE_MEDIA_REWIND: -10_000, KEYCODE_MEDIA_FAST_FORWARD: 10_000 };

/**
 * As teclas de um comando nela, com um espaço entre uma e outra, que ela anota pelo nome. A de ligar também desliga, uma troca o tocar pelo
 * pausar, e a que não está no `atende` não faz nada.
 */
function apertar(tv, apertadas) {
  const teclas = apertadas.replace(/\b\d+\b/g, (numero) => `KEYCODE_${NOMES[numero]}`);
  tv.teclas.push(teclas);
  tv.aoTocar?.(teclas);
  for (const tecla of teclas.split(" ").filter((qual) => tv.atende.includes(qual))) {
    if (!tecla.startsWith("KEYCODE_MEDIA")) tv.forca = tecla === "KEYCODE_SLEEP" || (tecla === "KEYCODE_POWER" && tv.forca === "Awake") ? "Asleep" : "Awake";
    else if (tv.sessao && PULOS[tecla]) tv.sessao.posicao += PULOS[tecla];
    else if (tv.sessao) tv.sessao = { ...tv.sessao, tocando: tecla.endsWith("PLAY_PAUSE") ? !tv.sessao.tocando : tecla.endsWith("PLAY") };
  }
}

/**
 * A Fire TV: {forca, app, sessao, som, saida, encaixada, escrito, abre, wifi, mostra, atende, cec, some, aceita, marcada}. Roda de
 * verdade o comando que o celular manda, com os programas da pasta fire no lugar dos do Android: o que eles escrevem sai desses campos. O
 * `som` é o estado do que o aplicativo toca, a `saida`, por onde ele sai, a `encaixada`, o que ela sabe da TV do outro lado do cabo
 * (fire/dumpsys.mjs), o `escrito`, o que há na tela, o `wifi`, o nome do em que ela está, o `mostra`, o que ela põe no lugar dele em alguns
 * dos lugares em que o escreve, o `atende`, as teclas a que ela obedece, o `cec`, o ajuste do HDMI-CEC dela, o `some`, se ela sai da rede
 * ao dormir, e o `abre`, os endereços que cada aplicativo abre, {começo do endereço: [telas]}. O que o celular mandou abrir fica no
 * `abriu`, as teclas que apertou, nas `teclas`, as de um comando juntas, e o que mudou nos ajustes dela, no `ajustou`. A `marcada` recebe a
 * vez da pergunta e diz se a pessoa marcou a caixinha de lembrar do celular.
 */
export async function abrirFire(endereco) {
  const tv = { forca: "Awake", app: "com.amazon.firebat", sessao: null, som: "", saida: "hdmi", encaixada: {}, escrito: null, pagina: "", abre: null, wifi: "Casa 2G", mostra: {}, cec: "1", some: false, atende: ["KEYCODE_WAKEUP", "KEYCODE_SLEEP", "KEYCODE_POWER", "KEYCODE_MEDIA_PLAY", "KEYCODE_MEDIA_PAUSE", "KEYCODE_MEDIA_PLAY_PAUSE", ...Object.keys(PULOS)], abriu: [], teclas: [], ajustou: [], aceita: true, marcada: () => true, chaves: [], donos: [], perguntou: 0 };
  const servidor = net.createServer((ligacao) => {
    let guardado = Buffer.alloc(0);
    let entrou = false;
    let sorteio;
    let falta = [];
    const mandar = (tipo, de, para, corpo = "") => {
      const bytes = Buffer.from(corpo);
      const cabeca = Buffer.alloc(24);
      [tipo, de, para, bytes.length, bytes.reduce((soma, b) => soma + b, 0) >>> 0, ~tipo >>> 0].forEach((n, i) => cabeca.writeUInt32LE(n, i * 4));
      ligacao.write(Buffer.concat([cabeca, bytes]));
    };
    const sortear = () => mandar(PROVAR, SORTEIO, 0, (sorteio = randomBytes(20)));
    const aceitar = () => ((entrou = true), mandar(APRESENTAR, 0x01000000, 4096, "device::ro.product.name=mantis;ro.product.model=AFTMM;ro.product.device=mantis;"));
    const assinou = (assinatura) => tv.chaves.some((key) => {
      try {
        return publicDecrypt({ key, padding: constants.RSA_PKCS1_PADDING }, assinatura).equals(Buffer.concat([SHA1, sorteio]));
      } catch {
        return false;
      }
    });
    const atenderRecado = (tipo, de, corpo) => {
      if (tipo === APRESENTAR) return sortear();
      if (tipo === PROVAR && de === ASSINATURA) return assinou(corpo) ? aceitar() : sortear();
      if (tipo === PROVAR && de === CHAVE) {
        const { chave, dono } = lerChave(corpo.toString());
        tv.perguntou++;
        if (!tv.aceita) return setTimeout(() => ligacao.end(), 50);
        if (tv.marcada(tv.perguntou)) tv.chaves.push(chave);
        tv.donos.push(dono);
        return setTimeout(aceitar, 50);
      }
      if (!entrou) return ligacao.destroy();
      if (tipo === CERTO) return falta.shift()?.();
      if (tipo !== ABRIR) return;
      const comando = corpo.toString().replace(/^shell:|\0$/g, "");
      const { PATH } = process.env;
      const emLetras = (o) => (o ? JSON.stringify(o) : "");
      const env = { PATH: `${fileURLToPath(new URL("fire", import.meta.url))}:${PATH}`, FORCA: tv.forca, NA_FRENTE: tv.app, SOM: tv.som, SAIDA: tv.saida, ENCAIXADA: JSON.stringify(tv.encaixada), SESSAO: emLetras(tv.sessao), ESCRITO: emLetras(tv.escrito), PAGINA: tv.pagina, WIFI: JSON.stringify(ondeDizOWifi(tv)), ABRE: emLetras(tv.abre), CEC: tv.cec };
      execFile("sh", ["-c", comando], { env }, (_, escrito) => {
        if (comando.includes("uiautomator")) tv.pagina &&= "acordada";
        if (comando.startsWith("am start ")) tv.abriu.push(comando.match(/ -d '(.*)' -n '(.*)'$/).slice(1));
        if (comando.startsWith("input keyevent ")) apertar(tv, comando.slice("input keyevent ".length));
        if (tv.some && tv.forca === "Asleep") return ligacao.destroy();
        if (comando.startsWith("settings put ")) tv.ajustou.push(comando.match(/ put (.*?);/)[1]);
        // Um pedaço de cada vez, e o seguinte só depois do certo do celular. Os Android antigos acabam as linhas com dois sinais.
        const pedacos = escrito.replaceAll("\n", "\r\n").match(/[^]{1,1000}/g) || [];
        mandar(CERTO, 7, de);
        falta = [...pedacos.slice(1).map((pedaco) => () => mandar(ESCREVER, 7, de, pedaco)), () => mandar(FECHAR, 7, de)];
        pedacos.length ? mandar(ESCREVER, 7, de, pedacos[0]) : falta.shift()();
      });
    };
    ligacao.on("data", (pedaco) => {
      guardado = Buffer.concat([guardado, pedaco]);
      while (guardado.length >= 24 && guardado.length >= 24 + guardado.readUInt32LE(12)) {
        const tamanho = guardado.readUInt32LE(12);
        const corpo = guardado.subarray(24, 24 + tamanho);
        const [tipo, de] = [guardado.readUInt32LE(0), guardado.readUInt32LE(4)];
        guardado = guardado.subarray(24 + tamanho);
        try {
          atenderRecado(tipo, de, corpo);
        } catch (erro) {
          tv.erro = erro;
          ligacao.destroy();
        }
      }
    });
  });
  return atender(tv, endereco, [[servidor, 5555]]);
}

/** Um aparelho que só atende no DIAL, onde diz se tem um aplicativo: só tem este. O que se pediu a ele fica nos `pedidos`. */
export function abrirDial(endereco, { aplicativo }) {
  const pedidos = [];
  const servidor = http.createServer(({ method, url }, resposta) => {
    pedidos.push(`${method} ${url}`);
    const tem = url === `/apps/${aplicativo}`;
    resposta.writeHead(tem ? 200 : 404, { "content-type": "application/xml" }).end(tem ? `<?xml version="1.0"?><service xmlns="urn:dial-multiscreen-org:schemas:dial" dialVer="2.1"><name>${aplicativo}</name><state>stopped</state></service>` : "");
  });
  return atender({ pedidos }, endereco, [[servidor, 8009]]);
}

/** O Fire TV com a depuração desligada. O `ligarADepuracao` faz o que a pessoa faria nos ajustes dele, e devolve a TV de depois. */
export async function abrirFireFechado(endereco) {
  const tv = await abrirDial(endereco, { aplicativo: "FireTVRemote" });
  const { fechar } = tv;
  tv.ligarADepuracao = async () => {
    const aberta = await abrirFire(endereco);
    tv.fechar = () => {
      aberta.fechar();
      fechar();
    };
    return aberta;
  };
  return tv;
}

/** Um aparelho que aceita a ligação nesta porta e não diz nada. */
export const abrirCalado = (endereco, { porta }) => atender({}, endereco, [[net.createServer(), porta]]);
