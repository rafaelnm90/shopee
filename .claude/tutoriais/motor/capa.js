/* node capa.js VIDEO SAIDA.jpg : a capa do vídeo no YouTube (a função capa do cenas.js), em 1920 x 1080 e com menos de 2 MB. */
const { abrir } = require('./pagina.js'), fs = require('fs');
(async () => {
  const [video, saida] = process.argv.slice(2), a = await abrir(video, '&capa');
  fs.writeFileSync(saida, await a.p.screenshot({ type: 'jpeg', quality: 92 }));
  if (a.erros.length) console.error(a.erros.slice(0, 4).join('\n'));
  console.log(saida, (fs.statSync(saida).size / 1e6).toFixed(2), 'MB'); await a.fechar();
})();
