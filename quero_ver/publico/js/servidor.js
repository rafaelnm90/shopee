/** A conversa do app com o servidor dele (servidor/index.js). Todo erro vira um ErroDaFonte, que as telas explicam. */

import { ErroDaFonte } from "./base.js";

export async function pedirAoServidor(metodo, caminho, { corpo, params, sinal } = {}) {
  const endereco = new URL(`/api/${caminho}`, location.origin);
  for (const [nome, valor] of Object.entries(params || {})) if (valor != null && valor !== "") endereco.searchParams.set(nome, valor);
  let resposta;
  try {
    resposta = await fetch(endereco, {
      method: metodo,
      signal: sinal,
      headers: corpo ? { "content-type": "application/json" } : undefined,
      body: corpo ? JSON.stringify(corpo) : undefined,
    });
  } catch (erro) {
    if (erro.name === "AbortError") throw erro;
    throw new ErroDaFonte("rede");
  }
  const dados = await resposta.json().catch(() => null);
  if (resposta.ok && dados) return dados;
  throw new ErroDaFonte(dados?.erro || "fora", dados?.veio);
}
