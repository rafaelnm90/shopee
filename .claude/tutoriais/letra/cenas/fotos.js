/* node fotos.js PAGINA PASTA t1 t2 ... : a foto de cada instante (2 abas ao mesmo tempo). */
const { abrir } = require('./pagina.js'), fs = require('fs');
(async () => {
  const [pagina, pasta, ...ts] = process.argv.slice(2); fs.mkdirSync(pasta, { recursive: true });
  const n = ts.map(Number), lados = [n.filter((_, i) => i % 3 === 0), n.filter((_, i) => i % 3 === 1), n.filter((_, i) => i % 3 === 2)].filter(l => l.length);
  await Promise.all(lados.map(async l => { const a = await abrir(pagina); for (const t of l) fs.writeFileSync(`${pasta}/${t.toFixed(2).padStart(7, '0')}.png`, await a.quadro(t)); if (a.erros.length) console.error(a.erros.slice(0, 4).join('\n')); await a.fechar(); }));
})();
