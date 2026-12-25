/**
 * Junta os arquivos de publico/ e o aplicativo do ajudante ao servidor, para o app inteiro ir à Cloudflare num envio só (o
 * porquê está no servidor/arquivos.js). O wrangler o chama sozinho antes de publicar e de ligar o app neste computador, e o que
 * sai daqui, o começo do Worker e uma cópia de cada arquivo, vai para a pasta .publicar/, feita de novo a cada vez.
 */

import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const PUBLICO = fileURLToPath(new URL("../publico", import.meta.url));
export const PRONTOS = fileURLToPath(new URL("../ajudante/pronto", import.meta.url));
const SAIDA = fileURLToPath(new URL("../.publicar", import.meta.url));

/** Os arquivos do app como o servidor os entrega: { "/app.js": { corpo, marca } }, com a página em "/". */
export function arquivosDoApp() {
  const nomes = readdirSync(PUBLICO, { recursive: true, withFileTypes: true }).filter((a) => a.isFile()).map((a) => relative(PUBLICO, join(a.parentPath, a.name)));
  return Object.fromEntries(nomes.sort().map((nome) => {
    const corpo = readFileSync(join(PUBLICO, nome));
    return [nome === "index.html" ? "/" : `/${nome}`, { corpo, marca: createHash("sha256").update(corpo).digest("hex").slice(0, 16) }];
  }));
}

/** A versão mais nova do aplicativo do ajudante já montado e assinado, ajudante/pronto/ajudante-<versão>.apk. Zero é nenhuma. */
export const versaoPronta = (pasta = PRONTOS) => Math.max(0, ...readdirSync(pasta).map((nome) => Number(nome.match(/^ajudante-(\d+)\.apk$/)?.[1] || 0)));

export function aplicativoPronto(pasta = PRONTOS) {
  const versao = versaoPronta(pasta);
  return { corpo: readFileSync(join(pasta, `ajudante-${versao}.apk`)), versao };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  rmSync(SAIDA, { recursive: true, force: true });
  mkdirSync(SAIDA);
  const arquivos = Object.entries(arquivosDoApp());
  const aplicativo = aplicativoPronto();
  arquivos.forEach(([, { corpo }], n) => writeFileSync(join(SAIDA, `${n}.bin`), corpo));
  writeFileSync(join(SAIDA, "ajudante.bin"), aplicativo.corpo);
  writeFileSync(join(SAIDA, "entrada.js"), [
    `import { montar } from "../servidor/index.js";`,
    `import ajudante from "./ajudante.bin";`,
    ...arquivos.map((_, n) => `import a${n} from "./${n}.bin";`),
    "export default montar({",
    ...arquivos.map(([endereco, { marca }], n) => `  ${JSON.stringify(endereco)}: { corpo: a${n}, marca: "${marca}" },`),
    `}, { corpo: ajudante, versao: ${aplicativo.versao} });\n`,
  ].join("\n"));
}
