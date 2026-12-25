/* node fotos.js VIDEO PASTA INSTANTE... : a foto de cada instante (3 abas ao mesmo tempo). O instante é o número de segundos ou o
 * rótulo da fala: a1, a1$, a1:tela, a1:tela+0.3 (motor.js, quando). */
const { abrir } = require('./pagina.js'), fs = require('fs');
(async () => {
  const [video, pasta, ...ts] = process.argv.slice(2); fs.rmSync(pasta, { recursive: true, force: true }); fs.mkdirSync(pasta, { recursive: true });
  const lados = [0, 1, 2].map(l => ts.filter((_, i) => i % 3 === l)).filter(l => l.length);
  await Promise.all(lados.map(async l => { const a = await abrir(video); for (const x of l) { const t = await a.p.evaluate(y => window.quando(y), x); fs.writeFileSync(`${pasta}/${t.toFixed(2).padStart(7, '0')}.png`, await a.quadro(t)); } if (a.erros.length) console.error(a.erros.slice(0, 4).join('\n')); await a.fechar(); }));
})();
