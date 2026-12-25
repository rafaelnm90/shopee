'use strict';
/* node conferir.js VIDEO: anda pelo vídeo inteiro, de 0,25 em 0,25 s, atrás da letra que o olho deixa passar: a que sai da
 * tela, a que passa da borda do cartão ou do botão, uma por cima da outra, a solta em cima da tela do celular e a que fica
 * atrás da etiqueta do passo ou da legenda. E o texto que some antes de dar tempo de ler (T21), o que dá para ler no 1º segundo
 * do vídeo e o quadro que muda conforme o de antes (T31). As passagens de uma cena para a outra não contam. Escreve também o VIDEO/sons.json, para a mistura do som
 * poder ser medida antes de o vídeo ser feito. */
const { abrir } = require('./pagina.js');
function andar(passo) {          // roda dentro da página
  const achados = new Map(), vistos = new Map(), comeco = [], cobre = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
  const area = r => r.width * r.height, junta = l => ({ left: Math.min(...l.map(r => r.left)), top: Math.min(...l.map(r => r.top)), right: Math.max(...l.map(r => r.right)), bottom: Math.max(...l.map(r => r.bottom)) });
  const fundo = s => s.backgroundImage !== 'none' || (/rgba?\(([^)]+)\)/.exec(s.backgroundColor)?.[1].split(',')[3] ?? 1) > .5;
  const cena = () => cenas.filter(c => c.e.style.display !== 'none').map(c => c.e.outerHTML).join('').replace(/style="([^"]*)"/g, (_, x) => /visibility: hidden/.test(x) || x.split(/;\s*/).sort().join()), soltos = [];
  for (let t = 0; t < window.duracao; t += passo) {
    window.ir(t); const seguido = cena(); window.ir((t * 7.3 + 11) % window.duracao); window.ir(t);
    if (cena() !== seguido) soltos.push(t);
    const vivas = cenas.filter(c => c.e.style.display !== 'none');
    if (vivas.length !== 1) continue;
    const anota = (tipo, texto) => { const k = tipo + ': ' + texto, a = achados.get(k); a ? (a.ate = t, a.n++) : achados.set(k, { de: t, ate: t, n: 1, cena: vivas[0].nome }); };
    const letras = [], anda = document.createTreeWalker(palco, NodeFilter.SHOW_TEXT);
    while (anda.nextNode()) {
      const no = anda.currentNode, texto = no.data.trim();
      if (!texto || no.parentElement.closest('style')) continue;
      let presenca = 1, caixa = null, some = false;
      for (let e = no.parentElement; e && e !== palco; e = e.parentElement) {
        const s = getComputedStyle(e); presenca *= +s.opacity; some = some || s.display === 'none' || (e === no.parentElement && s.visibility === 'hidden');
        if (!caixa && s.display !== 'inline' && (fundo(s) || e.querySelector(':scope > svg')) && !e.classList.contains('cena')) caixa = e;
      }
      if (some || presenca < .6) continue;
      const faixa = document.createRange(); faixa.selectNodeContents(no); const linhas = [...faixa.getClientRects()].filter(r => r.width > 1).map(r => ({ left: r.left, right: r.right, top: r.top + .2 * r.height, bottom: r.bottom - .18 * r.height })); if (!linhas.length) continue;
      const r = junta(linhas); r.width = r.right - r.left; r.height = r.bottom - r.top;
      const cresce = +no.parentElement.dataset.cresce, agora = cresce ? new DOMMatrix(getComputedStyle(no.parentElement).transform).a : 0;
      r.vai = agora > .995 ? r.left + r.width / agora * (1 + cresce) : r.right;          // até onde a palavra chega quando bate
      letras.push({ texto, r, caixa, fone: no.parentElement.closest('.fone'), legenda: no.parentElement.closest('.pilula'), passo: no.parentElement.closest('.trilha,.passo'), bloco: no.parentElement.closest('.palavras,.peca,.cartao,.bilhete,.fone') || no.parentElement });
    }
    const soltas = letras.filter(l => !l.legenda && !l.passo && !l.fone); if (t === 1) comeco.push(...soltas.map(l => l.texto));
    for (const { texto } of soltas) { const k = vivas[0].nome + '|' + texto, v = vistos.get(k); v ? v.n++ : vistos.set(k, { cena: vivas[0].nome, texto, de: t, n: 1 }); }
    const tampa = [...document.querySelectorAll('.trilha,.pilula')].filter(e => { const s = getComputedStyle(e); return s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > .5; }).map(e => [e.classList[0] === 'pilula' ? 'da legenda' : 'da etiqueta do passo', e.getBoundingClientRect()]);
    const desenhos = [...vivas[0].e.querySelectorAll('img,svg')].filter(d => { if (d.closest('.fone') || d.parentElement.closest('svg')) return false; let p = 1; for (let e = d; e && e !== palco; e = e.parentElement) { const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden') return false; p *= +s.opacity; } return p > .5; }).map(d => ({ d, nome: (d.getAttribute('src') || 'um desenho feito aqui').split('/').pop(), r: d.getBoundingClientRect() }));
    letras.forEach((a, i) => {
      if (a.legenda || a.passo) { if (a.r.left < 20 || a.r.right > 1900) anota('fora da tela', a.texto); return; }
      if (!a.fone && (a.r.left < 28 || a.r.vai > 1892 || a.r.top < 0 || a.r.bottom > 1080)) anota('perto demais da borda da tela', a.texto);
      if (a.caixa) { const c = a.caixa.getBoundingClientRect(), f = 6; if (a.r.left < c.left + f || a.r.right > c.right - f || a.r.top < c.top - f || a.r.bottom > c.bottom + f) anota('passa da borda do cartão', a.texto); }
      for (const [nome, c] of tampa) if (cobre(a.r, c) > .12 * area(a.r) && (!a.fone || (nome !== 'da legenda' && a.r.height > 24))) anota('atrás ' + nome, a.texto);
      if (a.fone) return;
      if (!a.caixa) for (const f of document.querySelectorAll('.cena .fone')) { if (f.closest('.cena') !== vivas[0].e || +getComputedStyle(f).opacity < .5) continue; const c = f.querySelector('.fone-tela').getBoundingClientRect(); if (cobre(a.r, c) > .08 * area(a.r)) anota('solta em cima da tela do celular', a.texto); }
      for (const { d, nome, r } of desenhos) if (!a.bloco.contains(d) && !(a.caixa && a.caixa.contains(d)) && !d.contains(a.bloco) && cobre(a.r, r) > .02 * area(a.r)) anota('com ' + nome + ' encostado', a.texto);
      letras.slice(i + 1).forEach(b => { if (!b.fone && !b.legenda && !b.passo && b.bloco !== a.bloco && cobre(a.r, b.r) > .06 * Math.min(area(a.r), area(b.r))) anota('uma por cima da outra', a.texto + ' × ' + b.texto); });
    });
  }
  // o que muda sozinho (o relógio, o texto sendo digitado) não conta: vale o último, que fica
  const vs = [...vistos.values()], rapidos = vs.filter(v => /[a-zà-ú]{3}/i.test(v.texto) && v.n * passo < (/\s/.test(v.texto) ? 1.5 : 1) && !vs.some(o => o !== v && o.cena === v.cena && (o.texto.startsWith(v.texto) || o.texto.replace(/\d/g, '') === v.texto.replace(/\d/g, ''))));
  rapidos.forEach(v => achados.set(`só ${(v.n * passo).toFixed(2)} s na tela: ${v.texto}`, { de: v.de, ate: v.de + v.n * passo, n: 2, cena: v.cena }));
  return { comeco, soltos, achados: [...achados].map(([k, a]) => ({ k, ...a })).filter(a => a.n > 1 || !/encostado/.test(a.k)).sort((a, b) => a.de - b.de) };
}
(async () => {
  const video = process.argv[2], a = await abrir(video), { achados, comeco, soltos } = await a.p.evaluate(`(${andar})(.25)`);
  require('fs').writeFileSync(video + '/sons.json', JSON.stringify(await a.p.evaluate(() => window.sons))); await a.fechar();
  console.log('no 1º segundo dá para ler:', comeco.join(' ') || 'nada');
  if (soltos.length) console.log(`o quadro muda conforme o de antes (dá uma piscada na emenda dos pedaços): ${soltos.length} instantes, o 1º aos ${soltos[0].toFixed(2)} s`);
  achados.forEach(x => console.log(`${x.cena}  ${x.de.toFixed(2)} a ${x.ate.toFixed(2)}  ${x.k}`));
  console.log(achados.length ? `${achados.length} para olhar` : 'nenhuma letra fora do lugar');
})();
