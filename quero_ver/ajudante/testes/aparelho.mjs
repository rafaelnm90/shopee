/** Um celular ou uma TV emulados, comandados pelo adb: o que os roteiros daqui fazem com a tela deles, e quem a TV já conhece. */

import { execFileSync } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";

const comecou = Date.now();
export const esperar = (ms) => new Promise((pronto) => setTimeout(pronto, ms));
export const dizer = (...o) => console.log(`[${Math.round((Date.now() - comecou) / 1000)}s]`, ...o);

/**
 * A identidade de um celular que a depuração da TV emulada já conhece, num arquivo como o que o ajudante guarda (Identidade.java). Quem
 * escreve a lista dos que ela conhece é o emulador, e o Android dela não consegue pôr mais ninguém ali, nem com a caixinha marcada: nela
 * está só o adb desta máquina, e a chave é a dele.
 */
export function identidadeConhecida() {
  const pasta = mkdtempSync(join(tmpdir(), "celular-"));
  const chave = join(homedir(), ".android", "adbkey");
  const [certificado, cofre] = ["certificado.pem", "identidade.p12"].map((nome) => join(pasta, nome));
  execFileSync("openssl", ["req", "-new", "-x509", "-key", chave, "-subj", "/CN=atvremote", "-days", "30", "-out", certificado]);
  // As cifras são as que o Android usa num cofre destes.
  const cifras = ["-keypbe", "PBE-SHA1-3DES", "-certpbe", "PBE-SHA1-3DES", "-macalg", "sha1"];
  execFileSync("openssl", ["pkcs12", "-export", "-inkey", chave, "-in", certificado, "-name", "ajudante", "-passout", "pass:quero-ver", ...cifras, "-out", cofre]);
  return cofre;
}

/** O aparelho, pelo nome que o adb lhe dá. */
export function aparelho(nome) {
  const adb = (...args) => execFileSync("adb", ["-s", nome, ...args], { maxBuffer: 64e6, timeout: 60_000 });
  const shell = (comando) => adb("shell", comando).toString().trim();
  /** O que está escrito na tela, com o meio (x, y) e os lados de cada coisa: [{texto, classe, id, marcado, focado, x, y, esquerda…}]. */
  function tela() {
    try {
      const xml = shell("uiautomator dump /sdcard/tela.xml > /dev/null 2>&1; cat /sdcard/tela.xml; rm -f /sdcard/tela.xml");
      return [...xml.matchAll(/<node [^>]*>/g)].map(([no]) => {
        const de = (campo) => (no.match(new RegExp(` ${campo}="([^"]*)"`))?.[1] || "").replace(/&#10;|&#160;|\u00a0/g, " ").replaceAll("&quot;", '"').replaceAll("&amp;", "&");
        const [esquerda, alto, direita, embaixo] = de("bounds").match(/\d+/g).map(Number);
        return {
          texto: de("text") || de("content-desc"), classe: de("class").split(".").at(-1), id: de("resource-id"), marcado: de("checked") === "true", focado: de("focused") === "true",
          x: Math.round((esquerda + direita) / 2), y: Math.round((alto + embaixo) / 2), esquerda, alto, direita, embaixo,
        };
      });
    } catch {
      // A tela que está mudando não se deixa ler: fica para a próxima vez.
      return [];
    }
  }
  const escrito = () => tela().map((no) => no.texto).filter(Boolean).join(" | ").slice(0, 1500);
  /** Espera aparecer `oQue`, um pedaço do texto ou uma expressão, e devolve o lugar. */
  async function achar(oQue, segundos = 40) {
    for (const ate = Date.now() + segundos * 1000; Date.now() < ate; await esperar(700)) {
      const agora = tela();
      const no = agora.find(({ texto }) => (oQue instanceof RegExp ? oQue.test(texto) : texto.includes(oQue)));
      if (no) return no;
      // A máquina emprestada às vezes se atrasa, e o Android tampa a tela para dizer que algo dele demorou.
      if (agora.some(({ texto }) => /não está respondendo$|isn't responding$/.test(texto))) {
        const espere = agora.find(({ texto }) => /^(Aguarde|Wait)$/.test(texto));
        if (espere) await tocarEm(espere);
      }
    }
    throw new Error(`${nome}: não apareceu ${oQue}`);
  }
  const tocarEm = async ({ x, y }) => (shell(`input tap ${x} ${y}`), esperar(1500));
  const tocar = async (oQue, segundos) => tocarEm(await achar(oQue, segundos));
  /** Quantos pontos deste pedaço da tela têm esta cor, "#rrggbb". O aparelho às vezes a arredonda em um ou dois. */
  function pontosDaCor({ esquerda, alto, direita, embaixo }, cor) {
    const crua = adb("exec-out", "screencap");
    const largura = crua.readUInt32LE(0);
    // Quatro bytes por ponto, depois de um cabeçalho que cresceu de um Android para outro.
    const comeco = crua.length - 4 * largura * crua.readUInt32LE(4);
    const desta = [1, 3, 5].map((n) => parseInt(cor.slice(n, n + 2), 16));
    let quantos = 0;
    for (let y = alto; y < embaixo; y++) {
      for (let x = esquerda; x < direita; x++) {
        const ponto = comeco + 4 * (y * largura + x);
        if (desta.every((c, i) => Math.abs(crua[ponto + i] - c) <= 2)) quantos++;
      }
    }
    return quantos;
  }
  /** A tela vai pequena para o registro, que é o único lugar de onde se pode vê-la depois. */
  function foto(titulo) {
    const pequena = execFileSync("convert", ["png:-", "-resize", "540x", "-quality", "60", "jpg:-"], { input: adb("exec-out", "screencap", "-p"), maxBuffer: 64e6 });
    console.log(`FOTO ${titulo.replace(/[^\p{L}\d]+/gu, "_")} ${pequena.toString("base64")}`);
  }
  return { nome, adb, shell, tela, escrito, achar, tocar, tocarEm, pontosDaCor, foto };
}
