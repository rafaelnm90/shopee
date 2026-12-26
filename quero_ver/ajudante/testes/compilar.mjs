/** O que o ajudante sabe das TVs, compilado para rodar fora do Android, com o testes/Olhar.java por cima. */

import { execFileSync } from "node:child_process";
import { readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";

const FONTES = fileURLToPath(new URL("../src/quero/ver/ajudante/tv/", import.meta.url));

/** Compila para a `pasta` e devolve o que vai no -cp do java. A org.json, que no Android já vem com o sistema, fica no JSON_JAR. */
export function compilar(pasta) {
  const { JSON_JAR } = process.env;
  execFileSync("javac", ["--release", "17", "-encoding", "UTF-8", "-cp", JSON_JAR, "-d", pasta, ...readdirSync(FONTES).map((arquivo) => FONTES + arquivo), fileURLToPath(new URL("Olhar.java", import.meta.url))], { stdio: ["ignore", "ignore", "inherit"] });
  return `${pasta}:${JSON_JAR}`;
}
