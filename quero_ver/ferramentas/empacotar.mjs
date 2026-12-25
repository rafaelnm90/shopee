/**
 * Junta os arquivos de publico/ ao servidor, para o app inteiro ir à Cloudflare num envio só (o porquê está no
 * servidor/arquivos.js). O wrangler o chama sozinho antes de publicar e de ligar o app neste computador, e o que sai daqui, o
 * começo do Worker e uma cópia de cada arquivo, vai para a pasta .publicar/, feita de novo a cada vez.
 */

import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const PUBLICO = fileURLToPath(new URL("../publico", import.meta.url));
const SAIDA = fileURLToPath(new URL("../.publicar", import.meta.url));

/** Os arquivos do app como o servidor os entrega: { "/app.js": { corpo, marca } }, com a página em "/". */
export function arquivosDoApp() {
  const nomes = readdirSync(PUBLICO, { recursive: true, withFileTypes: true }).filter((a) => a.isFile()).map((a) => relative(PUBLICO, join(a.parentPath, a.name)));
  return Object.fromEntries(nomes.sort().map((nome) => {
    const corpo = readFileSync(join(PUBLICO, nome));
    return [nome === "index.html" ? "/" : `/${nome}`, { corpo, marca: createHash("sha256").update(corpo).digest("hex").slice(0, 16) }];
  }));
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  rmSync(SAIDA, { recursive: true, force: true });
  mkdirSync(SAIDA);
  const arquivos = Object.entries(arquivosDoApp());
  arquivos.forEach(([, { corpo }], n) => writeFileSync(join(SAIDA, `${n}.bin`), corpo));
  writeFileSync(join(SAIDA, "entrada.js"), [
    `import { montar } from "../servidor/index.js";`,
    ...arquivos.map((_, n) => `import a${n} from "./${n}.bin";`),
    "export default montar({",
    ...arquivos.map(([endereco, { marca }], n) => `  ${JSON.stringify(endereco)}: { corpo: a${n}, marca: "${marca}" },`),
    "});\n",
  ].join("\n"));
}
