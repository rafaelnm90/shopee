'use strict';
/* node render.js VIDEO SAIDA.mp4 [de-ate,de-ate...]: o vídeo em pedaços de 5 s, 4 ao mesmo tempo. Com os trechos (em
 * segundos), só os pedaços deles são refeitos, e o resto fica como estava. Escreve também VIDEO/sons.json.
 * Com RASCUNHO=1 no ambiente, sai com metade do tamanho e dos quadros, em um quarto do tempo, para ver o andamento. */
const { fork, spawn, execFileSync } = require('child_process'), fs = require('fs'), path = require('path');
const RASCUNHO = !!process.env.RASCUNHO, FPS = RASCUNHO ? 15 : 30, POR = 5 * FPS, OPERARIOS = 4;
async function operario(video, pasta) {
  const { abrir } = require('./pagina.js'), a = await abrir(video), total = Math.round(a.duracao * FPS);
  process.on('message', async n => {
    if (n === null) { await a.fechar(); process.exit(0); }
    const saida = path.join(pasta, `${String(n).padStart(3, '0')}.mp4`);
    const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', FPS, '-i', '-', '-vf', 'scale=in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int+full_chroma_inp+bicubic,format=yuv420p',
      '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-maxrate', '14M', '-bufsize', '28M', '-g', '60', '-threads', '1', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', saida], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let i = n * POR; i < Math.min(total, (n + 1) * POR); i++) if (!ff.stdin.write(await a.quadro(i / FPS, true, RASCUNHO ? .5 : 1))) await new Promise(ok => ff.stdin.once('drain', ok));
    ff.stdin.end(); const c = await new Promise(ok => ff.on('close', ok));
    if (c || a.erros.length) { console.error('pedaço', n, c, a.erros.slice(0, 5).join('\n')); process.exit(1); }
    process.send('feito');
  });
  process.send('feito');
}
if (process.argv[2] === '--operario') operario(process.argv[3], process.argv[4]).catch(e => { console.error(e); process.exit(1); });
else (async () => {
  const [video, saida, trechos] = process.argv.slice(2), t0 = Date.now(), pasta = saida.replace(/\.mp4$/, '_pedacos');
  fs.mkdirSync(pasta, { recursive: true });
  const { abrir } = require('./pagina.js'), a = await abrir(video);
  fs.writeFileSync(path.join(video, 'sons.json'), JSON.stringify(await a.p.evaluate(() => window.sons)));
  const total = Math.ceil(Math.round(a.duracao * FPS) / POR); await a.fechar();
  let fila = [...Array(total).keys()];
  if (trechos) { const r = trechos.split(',').map(x => x.split('-').map(Number)); fila = fila.filter(n => r.some(([x, y]) => (n + 1) * POR / FPS > x && n * POR / FPS < y) || !fs.existsSync(path.join(pasta, `${String(n).padStart(3, '0')}.mp4`))); }
  const quantos = fila.length;
  await Promise.all([...Array(Math.min(OPERARIOS, quantos))].map(() => new Promise((ok, nao) => { const f = fork(__filename, ['--operario', video, pasta]); f.on('message', () => f.send(fila.length ? fila.shift() : null)); f.on('exit', c => c ? nao(Error('operário parou')) : ok()); })));
  const lista = saida + '.txt'; fs.writeFileSync(lista, [...Array(total).keys()].map(n => `file '${path.resolve(pasta, String(n).padStart(3, '0') + '.mp4')}'`).join('\n'));
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lista, '-c', 'copy', saida]); fs.unlinkSync(lista);
  console.log(`${quantos} de ${total} pedaços em ${((Date.now() - t0) / 1000).toFixed(0)} s → ${saida} (${(fs.statSync(saida).size / 1e6).toFixed(1)} MB)`);
})().catch(e => { console.error(e); process.exit(1); });
