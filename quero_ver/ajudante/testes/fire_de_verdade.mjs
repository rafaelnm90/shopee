/**
 * O leitor da Fire TV contra a depuração de um Android de verdade: uma TV emulada das versões em que os Fire TV Stick se
 * baseiam. Aceita o celular pela pergunta na tela dela, sem a caixinha de lembrar e depois com ela, e confere o que ela conta
 * tocando, em pausa, na tela inicial e apagada.
 *
 * Uso: node fire_de_verdade.mjs TV, pelo nome que o adb lhe dá, com a depuração dela na porta 5555 desta máquina, o tocador.apk
 * nesta pasta e a org.json no JSON_JAR, como no marcas.test.mjs.
 */

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { aparelho, dizer, esperar } from "./aparelho.mjs";
import { compilar } from "./compilar.mjs";

const tv = aparelho(process.argv[2]);
const classes = compilar("classes");

/** Roda o ajudante de fora do celular. O `aoDizer` recebe cada pedaço do que ele escreve. */
const rodar = (pedido, aoDizer = () => {}) => new Promise((pronto, falhou) => {
  const programa = spawn("java", ["-cp", classes, "quero.ver.ajudante.tv.Olhar", pedido, "fire", "127.0.0.1"], { timeout: 90_000 });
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

const olhar = async () => {
  const vista = JSON.parse(await rodar("olhar"));
  dizer(JSON.stringify(vista).slice(0, 1500));
  return vista;
};
const tocar = async (pedido) => {
  tv.shell(`am start -n quero.ver.tocador/.Tocador --es titulo Dark --es mais Segredos --ei duracao 3000 ${pedido}`);
  await esperar(5000);
};

// Quem escreve a lista dos celulares que a TV emulada conhece é o emulador, e o Android dela não consegue pôr mais ninguém ali:
// numa TV de verdade, a lista é dele.
const LISTA = "/data/misc/adb/adb_keys";
dizer(tv.adb("root").toString().trim());
await esperar(3000);
tv.adb("wait-for-device");
dizer("a lista de quem ela conhece:", tv.shell(`ls -lZ ${LISTA} 2>&1`));
tv.shell(`chown system:shell ${LISTA}; chmod 640 ${LISTA}; restorecon ${LISTA}`);
dizer("e agora:", tv.shell(`ls -lZ ${LISTA} 2>&1`));
// Sem a depuração pela rede, que nas Fire TV é a única, o Android 11 fecha a pergunta por não ver um cabo USB.
tv.adb("tcpip", "5555");
await esperar(3000);
tv.adb("wait-for-device");
dizer("Android", tv.shell("getprop ro.build.version.release"), "| pergunta antes de aceitar:", tv.shell("getprop ro.adb.secure") || "0", "| pela rede:", tv.shell("getprop service.adb.tcp.port") || "não");
tv.adb("install", "-r", "tocador.apk");
const perguntas = [];
const dito = await rodar("ligar", (dito) => {
  if (/^na TV:/m.test(dito)) perguntas.push(aceitar(perguntas.length + 1).catch((erro) => dizer("não aceitei:", erro.message)));
});
dizer(dito);
await Promise.all(perguntas);
if (tv.shell("getprop ro.adb.secure") === "1") {
  assert.equal(perguntas.length, 2, `sem a caixinha, ela pergunta de novo; com ela, não mais\n${daPergunta()}`);
}

await tocar("--ei posicao 600");
let vista = await olhar();
assert.deepEqual([vista.ligada, vista.app, vista.tocando, vista.titulo, vista.mais], [true, "quero.ver.tocador", true, "Dark", "Segredos"]);
assert.ok(vista.posicao > 603_000 && vista.posicao < 660_000, `tocando desde os 600 s, está em ${vista.posicao}`);

await tocar("--ei posicao 660 --ez pausa true");
vista = await olhar();
assert.deepEqual([vista.app, vista.tocando, vista.posicao], ["quero.ver.tocador", false, 660_000]);

tv.shell("input keyevent HOME");
await esperar(4000);
vista = await olhar();
assert.equal(vista.ligada, true);
assert.notEqual(vista.app, "quero.ver.tocador");
assert.equal(vista.titulo, undefined, "o que ficou em pausa não é o que ela mostra");

tv.shell("input keyevent SLEEP");
await esperar(4000);
assert.equal((await olhar()).ligada, false);
dizer("tudo certo");
process.exit(0);
