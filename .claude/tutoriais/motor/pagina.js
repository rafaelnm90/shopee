'use strict';
/* Abre as cenas de um vídeo no Chromium, por um servidor pequeno daqui mesmo, e tira o quadro de cada instante. */
const http = require('http'), fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const RAIZ = path.dirname(__dirname);
const TIPOS = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css', '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
async function abrir(video, extra = '') {
  const srv = http.createServer((q, r) => {
    const f = path.join(RAIZ, path.normalize(decodeURIComponent(q.url.split('?')[0])));
    if (!f.startsWith(RAIZ + path.sep) || !fs.existsSync(f) || !fs.statSync(f).isFile()) { r.writeHead(404); return r.end(); }
    r.writeHead(200, { 'content-type': TIPOS[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r);
  });
  await new Promise(ok => srv.listen(0, '127.0.0.1', ok));
  const b = await chromium.launch({ args: ['--disable-gpu', '--force-color-profile=srgb', '--no-proxy-server'] });
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  const erros = []; p.on('pageerror', e => erros.push(e.stack || String(e))); p.on('console', m => m.type() === 'error' && erros.push(m.text()));
  p.on('response', r => r.status() >= 400 && erros.push(r.status() + ' ' + r.url()));
  await p.goto(`http://127.0.0.1:${srv.address().port}/motor/cena.html?v=${path.basename(video)}${extra}`);
  try { await p.evaluate(() => window.pronto); } catch (e) { erros.push(String(e)); }
  if (erros.length) { console.error(erros.slice(0, 6).join('\n')); await b.close(); srv.close(); process.exit(1); }
  const c = await p.context().newCDPSession(p);
  return {
    p, erros, duracao: await p.evaluate(() => window.duracao),
    async quadro(t, jpeg = false, escala = 1) {
      await p.evaluate(x => window.ir(x), t);
      const corte = escala === 1 ? {} : { clip: { x: 0, y: 0, width: 1920, height: 1080, scale: escala } };
      return Buffer.from((await c.send('Page.captureScreenshot', { ...(jpeg ? { format: 'jpeg', quality: escala === 1 ? 96 : 88 } : { format: 'png' }), optimizeForSpeed: true, ...corte })).data, 'base64');
    },
    async fechar() { await b.close(); srv.close(); },
  };
}
module.exports = { abrir };
