/**
 * A IA da Cloudflare, de graça até uma cota por dia, para as duas partes do servidor que precisam dela: a sinopse em português
 * (sinopses.js) e o que está escrito na foto da tela da TV (foto.js). O modelo é um só, e lê também imagens:
 * https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/
 */

const MODELO = "@cf/google/gemma-4-26b-a4b-it";
/** Quase sempre ela responde em 3 segundos. */
const ESPERA = 25_000;
const MAIOR_RESPOSTA = 400;

/** O que a IA responde às `mensagens`, como veio, ou vazio. Sem resposta, vem um erro. */
export async function perguntarAIa(ia, mensagens, temperatura = 0) {
  let relogio;
  const demorou = new Promise((_, falhar) => (relogio = setTimeout(() => falhar(new Error("a IA demorou")), ESPERA)));
  try {
    const pedido = { messages: mensagens, temperature: temperatura, max_completion_tokens: MAIOR_RESPOSTA, chat_template_kwargs: { enable_thinking: false } };
    const resposta = await Promise.race([ia.run(MODELO, pedido), demorou]);
    return String(resposta?.choices?.[0]?.message?.content ?? "");
  } finally {
    clearTimeout(relogio);
  }
}
