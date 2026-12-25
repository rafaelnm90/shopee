/** A gaveta em que o servidor guarda os segredos e o que mais precisa lembrar, e os passes, que ficam no banco só embaralhados (hash). */

export const segredos = (banco) => ({
  async ler(nome) {
    return (await banco.prepare("SELECT valor FROM segredos WHERE nome = ?1").bind(nome).first())?.valor ?? null;
  },
  async guardar(nome, valor) {
    await banco.prepare("INSERT INTO segredos (nome, valor) VALUES (?1, ?2) ON CONFLICT (nome) DO UPDATE SET valor = excluded.valor").bind(nome, valor).run();
  },
  /** Guarda só se ainda não existe; diz se guardou. Duas primeiras vezes ao mesmo tempo não criam duas senhas. */
  async criar(nome, valor) {
    const feito = await banco.prepare("INSERT INTO segredos (nome, valor) VALUES (?1, ?2) ON CONFLICT (nome) DO NOTHING").bind(nome, valor).run();
    return feito.meta.changes > 0;
  },
});

export const lerJson = async (gaveta, nome) => JSON.parse((await gaveta.ler(nome)) || "null");

export const emHexa = (bytes) => [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, "0")).join("");
export const sortear = (quantos) => emHexa(crypto.getRandomValues(new Uint8Array(quantos)));
export const marcaDo = async (passe) => emHexa(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(passe)));

export function iguais(a, b) {
  if (a.length !== b.length) return false;
  let diferenca = 0;
  for (let i = 0; i < a.length; i++) diferenca |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diferenca === 0;
}
