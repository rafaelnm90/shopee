'use strict';
/* node render.js VIDEO SAIDA.mp4 [mudou | de-ate,de-ate...]: o vídeo em pedaços de 5 s, 4 ao mesmo tempo. Com `mudou`, cada
 * pedaço guardado é comparado com a página de agora, 4 vezes por segundo, e só o que ficou diferente é refeito: nenhum pedaço
 * velho sobra no arquivo pronto. Com os trechos (em segundos), só os deles, sem comparar. Escreve também VIDEO/sons.json.
 * Com RASCUNHO=1 no ambiente, sai com metade do tamanho e dos quadros, em um quarto do tempo, para ver o andamento. */
const { fork, spawn, execFileSync } = require('child_process'), fs = require('fs'), path = require('path');
const RASCUNHO = !!process.env.RASCUNHO, FPS = RASCUNHO ? 15 : 30, POR = 5 * FPS, OPERARIOS = 4;
/* O pedaço guardado não é mais o da página? As cores de cada quadradinho, na tela de 240 x 135; a compressão muda uns 3 níveis. */
const LARGO = 240, ALTO = 135, LADO = 5, DIFERENTE = 9;
const cru = (entrada, extra, dados) => execFileSync('ffmpeg', ['-v', 'error', ...entrada, '-vf', `${extra}scale=${LARGO}:${ALTO}:flags=area,format=rgb24`, '-f', 'rawvideo', '-'], { input: dados, maxBuffer: 1 << 28 });
async function mudou(a, n, total, arquivo) {
  if (!fs.existsSync(arquivo)) return true;
  const quantos = Math.min(total, (n + 1) * POR) - n * POR, um = LARGO * ALTO * 3, passo = Math.round(FPS / 4), ns = [];
  let velho; try { velho = cru(['-i', arquivo], ''); } catch { return true; }   // cortado no meio por uma parada
  if (velho.length !== quantos * um) return true;
  for (let i = 0; i < quantos; i += passo) ns.push(i);
  if (ns.at(-1) !== quantos - 1) ns.push(quantos - 1);
  const fotos = []; for (const i of ns) fotos.push(await a.quadro((n * POR + i) / FPS, true, RASCUNHO ? .5 : 1));   // do tamanho do vídeo: menor, o navegador desenha a letra de outro jeito
  const novo = cru(['-f', 'image2pipe', '-c:v', 'mjpeg', '-i', '-'], '', Buffer.concat(fotos));
  return ns.some((i, k) => {
    for (let y = 0; y < ALTO; y += LADO) for (let x = 0; x < LARGO; x += LADO) for (let c = 0; c < 3; c++) {
      let d = 0; for (let v = y; v < y + LADO; v++) for (let u = x; u < x + LADO; u++) { const o = (v * LARGO + u) * 3 + c; d += velho[i * um + o] - novo[k * um + o]; }
      if (Math.abs(d) / (LADO * LADO) > DIFERENTE) return true;
    }
    return false;
  });
}
async function operario(video, pasta) {
  const { abrir } = require('./pagina.js'), a = await abrir(video), total = Math.round(a.duracao * FPS);
  process.on('message', async m => {
    if (m === null) { await a.fechar(); process.exit(0); }
    const { n, olha } = m, saida = path.join(pasta, `${String(n).padStart(3, '0')}.mp4`);
    if (olha && !await mudou(a, n, total, saida)) return process.send({ igual: n });
    const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', FPS, '-i', '-', '-vf', 'scale=in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int+full_chroma_inp+bicubic,format=yuv420p',
      '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-maxrate', '14M', '-bufsize', '28M', '-g', '60', '-threads', '1', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', saida], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let i = n * POR; i < Math.min(total, (n + 1) * POR); i++) if (!ff.stdin.write(await a.quadro(i / FPS, true, RASCUNHO ? .5 : 1))) await new Promise(ok => ff.stdin.once('drain', ok));
    ff.stdin.end(); const c = await new Promise(ok => ff.on('close', ok));
    if (c || a.erros.length) { console.error('pedaço', n, c, a.erros.slice(0, 5).join('\n')); process.exit(1); }
    process.send({ feito: n });
  });
  process.send({});
}
if (process.argv[2] === '--operario') operario(process.argv[3], process.argv[4]).catch(e => { console.error(e); process.exit(1); });
else (async () => {
  const [video, saida, trechos] = process.argv.slice(2), t0 = Date.now(), pasta = saida.replace(/\.mp4$/, '_pedacos');
  fs.mkdirSync(pasta, { recursive: true });
  const { abrir } = require('./pagina.js'), a = await abrir(video);
  fs.writeFileSync(path.join(video, 'sons.json'), JSON.stringify(await a.p.evaluate(() => window.sons)));
  const total = Math.ceil(Math.round(a.duracao * FPS) / POR); await a.fechar();
  let fila = [...Array(total).keys()];
  const olha = trechos === 'mudou', refeitos = [];
  if (trechos && !olha) { const r = trechos.split(',').map(x => x.split('-').map(Number)); fila = fila.filter(n => r.some(([x, y]) => (n + 1) * POR / FPS > x && n * POR / FPS < y) || !fs.existsSync(path.join(pasta, `${String(n).padStart(3, '0')}.mp4`))); }
  const quantos = fila.length;
  await Promise.all([...Array(Math.min(OPERARIOS, quantos))].map(() => new Promise((ok, nao) => { const f = fork(__filename, ['--operario', video, pasta]); f.on('message', m => { if (m.feito !== undefined) refeitos.push(m.feito * POR / FPS); f.send(fila.length ? { n: fila.shift(), olha } : null); }); f.on('exit', c => c ? nao(Error('operário parou')) : ok()); })));
  const lista = saida + '.txt'; fs.writeFileSync(lista, [...Array(total).keys()].map(n => `file '${path.resolve(pasta, String(n).padStart(3, '0') + '.mp4')}'`).join('\n'));
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lista, '-c', 'copy', saida]); fs.unlinkSync(lista);
  if (olha) console.log('mudaram os pedaços que começam aos', refeitos.sort((x, y) => x - y).join(', ') || 'nenhum', 's');
  console.log(`${refeitos.length} de ${total} pedaços em ${((Date.now() - t0) / 1000).toFixed(0)} s → ${saida} (${(fs.statSync(saida).size / 1e6).toFixed(1)} MB)`);
})().catch(e => { console.error(e); process.exit(1); });
