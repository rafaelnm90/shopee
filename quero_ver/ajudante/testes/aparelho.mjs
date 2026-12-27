/** Um celular ou uma TV emulados, comandados pelo adb: o que os roteiros daqui fazem com a tela deles. */

import { execFileSync } from "node:child_process";

const comecou = Date.now();
export const esperar = (ms) => new Promise((pronto) => setTimeout(pronto, ms));
export const dizer = (...o) => console.log(`[${Math.round((Date.now() - comecou) / 1000)}s]`, ...o);

/** O aparelho, pelo nome que o adb lhe dá. */
export function aparelho(nome) {
  const adb = (...args) => execFileSync("adb", ["-s", nome, ...args], { maxBuffer: 64e6, timeout: 60_000 });
  const shell = (comando) => adb("shell", comando).toString().trim();
  /** O que está escrito na tela, com o meio e o fim de cada coisa: [{texto, classe, id, x, y, embaixo, marcado}]. */
  function tela() {
    try {
      const xml = shell("uiautomator dump /sdcard/tela.xml > /dev/null 2>&1; cat /sdcard/tela.xml; rm -f /sdcard/tela.xml");
      return [...xml.matchAll(/<node [^>]*>/g)].map(([no]) => {
        const de = (campo) => (no.match(new RegExp(` ${campo}="([^"]*)"`))?.[1] || "").replace(/&#10;|&#160;|\u00a0/g, " ").replaceAll("&quot;", '"').replaceAll("&amp;", "&");
        const [a, b, c, d] = de("bounds").match(/\d+/g).map(Number);
        return { texto: de("text") || de("content-desc"), classe: de("class").split(".").at(-1), id: de("resource-id"), x: Math.round((a + c) / 2), y: Math.round((b + d) / 2), embaixo: d, marcado: de("checked") === "true" };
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
  /** A tela vai pequena para o registro, que é o único lugar de onde se pode vê-la depois. */
  function foto(titulo) {
    const pequena = execFileSync("convert", ["png:-", "-resize", "540x", "-quality", "60", "jpg:-"], { input: adb("exec-out", "screencap", "-p"), maxBuffer: 64e6 });
    console.log(`FOTO ${titulo.replace(/[^\p{L}\d]+/gu, "_")} ${pequena.toString("base64")}`);
  }
  return { nome, adb, shell, tela, escrito, achar, tocar, tocarEm, foto };
}
