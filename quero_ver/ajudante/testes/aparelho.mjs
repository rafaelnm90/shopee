/** Um celular ou uma TV emulados, comandados pelo adb: o que os roteiros daqui fazem com a tela deles. */

import { execFileSync } from "node:child_process";

const comecou = Date.now();
export const esperar = (ms) => new Promise((pronto) => setTimeout(pronto, ms));
export const dizer = (...o) => console.log(`[${Math.round((Date.now() - comecou) / 1000)}s]`, ...o);
/**
 * O que tampa a tela sem ninguém pedir, e por onde se sai: o Android conta que algo dele demorou, porque a máquina emprestada às vezes se
 * atrasa, e que, sem a localização, o celular perdido não se acha.
 */
const RECADOS = [[/não está respondendo$|isn't responding$/, /^(Aguarde|Wait)$/], [/^Sem acesso ao local$/, /^Fechar$/]];

/** Onde fica, no aparelho, o leitor.apk, o da pasta leitor/. */
export const LEITOR = "/data/local/tmp/leitor.apk";

/**
 * O aparelho, pelo nome que o adb lhe dá. O Android só lê a tela parada: a que `mexe` sem parar, como a da gaveta com um tocador, quem lê é
 * o LEITOR, que o roteiro tem de pôr lá antes.
 */
export function aparelho(nome, { mexe = false } = {}) {
  const ler = mexe ? `CLASSPATH=/system/framework/uiautomator.jar:${LEITOR} app_process /system/bin quero.ver.leitor.Leitor` : "uiautomator dump";
  const adb = (...args) => execFileSync("adb", ["-s", nome, ...args], { maxBuffer: 64e6, timeout: 60_000 });
  const shell = (comando) => adb("shell", comando).toString().trim();
  /** O que está escrito na tela, com o meio (x, y) e os lados de cada coisa: [{texto, classe, id, marcado, focado, x, y, esquerda…}]. */
  function tela() {
    try {
      const xml = shell(`${ler} /sdcard/tela.xml > /dev/null 2>&1; cat /sdcard/tela.xml; rm -f /sdcard/tela.xml`);
      return [...xml.matchAll(/<node [^>]*>/g)].map(([no]) => {
        // Uma das TVs emuladas põe marcas de direção, que não se veem, em volta de tudo o que escreve.
        const de = (campo) => (no.match(new RegExp(` ${campo}="([^"]*)"`))?.[1] || "").replace(/&#10;|&#160;|\u00a0/g, " ").replace(/[\u200e\u200f]/g, "").replaceAll("&quot;", '"').replaceAll("&amp;", "&");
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
  /** Espera aparecer `oQue`, um pedaço do texto, uma expressão ou a função que o reconhece, e devolve o lugar. */
  async function achar(oQue, segundos = 40) {
    const serve = typeof oQue === "function" ? oQue : ({ texto }) => (oQue instanceof RegExp ? oQue.test(texto) : texto.includes(oQue));
    for (const ate = Date.now() + segundos * 1000; Date.now() < ate; await esperar(700)) {
      // O servidor de mentira roda neste mesmo programa, que fica parado enquanto lê a tela: antes disso, a vez é de quem espera por ele.
      await esperar(100);
      const agora = tela();
      const no = agora.find(serve);
      if (no) return no;
      const [, saida] = RECADOS.find(([recado]) => agora.some(({ texto }) => recado.test(texto))) || [];
      const sair = saida && agora.find(({ texto }) => saida.test(texto));
      if (sair) await tocarEm(sair);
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
    const pequena = execFileSync("convert", ["png:-", "-resize", "1200x1200", "-quality", "60", "jpg:-"], { input: adb("exec-out", "screencap", "-p"), maxBuffer: 64e6 });
    console.log(`FOTO ${titulo.replace(/[^\p{L}\d]+/gu, "_")} ${pequena.toString("base64")}`);
  }
  return { nome, adb, shell, ler, tela, escrito, achar, tocar, tocarEm, pontosDaCor, foto };
}
