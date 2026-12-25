/**
 * Monta a versão seguinte do aplicativo do ajudante, já assinada, em ajudante/pronto/: node ferramentas/ajudante.mjs
 *
 * O celular só troca um aplicativo pela versão nova quando as duas têm a mesma assinatura. A chave dela nasce na primeira vez e
 * fica só no banco do app, na gaveta dos segredos, nunca no repositório: se ela se perder, todo celular terá de tirar o
 * ajudante e pôr outro. O certificado.der, ao lado do aplicativo, é a parte que todos podem ver, e com ele o
 * testes/pronto.test.mjs confere que a assinatura é a de sempre.
 *
 * Pede o CLOUDFLARE_API_TOKEN e o CLOUDFLARE_ACCOUNT_ID, como o wrangler, e as ferramentas do ajudante/montar.sh.
 */

import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { PRONTOS, versaoPronta } from "./empacotar.mjs";

const AJUDANTE = fileURLToPath(new URL("../ajudante", import.meta.url));
const CERTIFICADO = join(PRONTOS, "certificado.der");
const { CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID } = process.env;

async function pedir(caminho, corpo) {
  const resposta = await fetch(`https://api.cloudflare.com/client/v4/accounts/${CLOUDFLARE_ACCOUNT_ID}/d1/database${caminho}`, {
    method: corpo ? "POST" : "GET",
    headers: { authorization: `Bearer ${CLOUDFLARE_API_TOKEN}`, "content-type": "application/json" },
    body: corpo && JSON.stringify(corpo),
  });
  const { success, result, errors } = await resposta.json();
  if (!success) throw new Error(`a Cloudflare respondeu ${resposta.status}: ${JSON.stringify(errors)}`);
  return result;
}

const { uuid } = (await pedir("?name=quero-ver")).find((banco) => banco.name === "quero-ver");
const noBanco = async (sql, ...params) => (await pedir(`/${uuid}/query`, { sql, params }))[0].results;
const chaveGuardada = async () => JSON.parse((await noBanco("SELECT valor FROM segredos WHERE nome = 'ajudante-chave'"))[0]?.valor ?? "null");

const pasta = mkdtempSync(join(tmpdir(), "ajudante-"));
const cofre = join(pasta, "chave.p12");
const keytool = (senha, ...pedido) => execFileSync("keytool", [...pedido, "-keystore", cofre, "-alias", "ajudante", "-storepass:env", "SENHA"], { env: { ...process.env, SENHA: senha }, stdio: ["ignore", "ignore", "pipe"] });

try {
  let chave = await chaveGuardada();
  if (!chave) {
    // Com um certificado de antes, há celular com a assinatura dele: outra chave não serviria para eles.
    if (existsSync(CERTIFICADO)) throw new Error("a chave do certificado.der não está no banco");
    const senha = randomBytes(24).toString("hex");
    keytool(senha, "-genkeypair", "-storetype", "PKCS12", "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000", "-dname", "CN=Ajudante do Quero Ver");
    await noBanco("INSERT INTO segredos (nome, valor) VALUES ('ajudante-chave', ?1) ON CONFLICT (nome) DO NOTHING", JSON.stringify({ senha, cofre: readFileSync(cofre, "base64") }));
    // A que vale é a que ficou no banco.
    chave = await chaveGuardada();
    console.log("chave da assinatura criada e guardada no banco");
  }
  writeFileSync(cofre, chave.cofre, { encoding: "base64", mode: 0o600 });
  mkdirSync(PRONTOS, { recursive: true });
  const antes = versaoPronta();
  const aplicativo = (versao) => join(PRONTOS, `ajudante-${versao}.apk`);
  execFileSync("bash", [join(AJUDANTE, "montar.sh"), AJUDANTE, aplicativo(antes + 1), String(antes + 1)], { env: { ...process.env, CHAVE: cofre, SENHA_DA_CHAVE: chave.senha }, stdio: ["ignore", "inherit", "inherit"] });
  if (!existsSync(CERTIFICADO)) keytool(chave.senha, "-exportcert", "-file", CERTIFICADO);
  if (antes) rmSync(aplicativo(antes));
} finally {
  rmSync(pasta, { recursive: true, force: true });
}
