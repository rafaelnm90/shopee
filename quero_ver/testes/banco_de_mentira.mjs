/** Um D1 de mentira para os testes: o mesmo jeito de pedir, com o SQLite do próprio Node por baixo. */

import { DatabaseSync } from "node:sqlite";

export function bancoDeMentira() {
  const db = new DatabaseSync(":memory:");
  const preparar = (sql, valores = {}) => {
    // O D1 usa ?1, ?2; o SQLite do Node só aceita lugar marcado com nome.
    const pronto = () => db.prepare(sql.replace(/\?(\d+)/g, ":p$1"));
    return {
      bind: (...lista) => preparar(sql, Object.fromEntries(lista.map((v, i) => [`p${i + 1}`, v]))),
      first: async () => pronto().get(valores) ?? null,
      all: async () => ({ results: pronto().all(valores) }),
      run: async () => ({ meta: { changes: Number(pronto().run(valores).changes) } }),
    };
  };
  return {
    prepare: (sql) => preparar(sql),
    async batch(pedidos) {
      const feitos = [];
      for (const p of pedidos) feitos.push(await p.run());
      return feitos;
    },
  };
}
