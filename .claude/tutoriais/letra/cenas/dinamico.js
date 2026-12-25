'use strict';
/* A versão dinâmica: cada frase é uma cena, com a câmera entrando na tela do celular. */
const COR = { azul: ['#2A74F0', '#0C43B0'], verde: ['#0F9A63', '#055A37'], roxo: ['#7C4DFF', '#4420B8'], laranja: ['#EA5B0C', '#A93403'],
  amarelo: ['#FFD95A', '#FFB400'], marinho: ['#1D3F78', '#0A1B38'], teal: ['#0E9A97', '#075158'] };
const PASSOS = ['azul', 'verde', 'roxo', 'laranja'];
const palco = document.getElementById('palco');
const cenas = [];
const AMARELO = '#FFD43B', NOITE = '#10223F';

/* Uma cena: começa em `de`, na cor, com a passagem `entra` (chicote, sobe, circulo, corte) de `d` segundos em volta do começo. */
function cena(nome, de, cor, entra, d, monta) {
  const e = el(palco, 'cena', '', { background: `linear-gradient(135deg, ${COR[cor][0]}, ${COR[cor][1]})` });
  const bolhas = [[260, 820, 520], [1720, 130, 640], [1100, 980, 420]].map(([x, y, r]) => [el(e, 'bolha', '', { width: r + 'px', height: r + 'px' }), x, y]);
  const c = { nome, de, cor, entra, d, e, bolhas, x0: 960, y0: 480 };
  c.anima = monta(e, c) || (() => {});
  el(e, 'pe', '', { background: `linear-gradient(to top, ${COR[cor][1]} 22%, ${COR[cor][1]}00)` });
  cenas.push(c);
  if (entra === 'chicote' || entra === 'sobe') som(de - d * .45, 'sopro', .9);
  return c;
}
const titulo = (pai, itens, x, y, tam, larg = 860, css = {}) => new Palavras(pai, itens, { left: x + 'px', top: y + 'px', width: larg + 'px', fontSize: tam + 'px', ...css });

function montar() {
  /* ---------- Abertura ---------- */
  cena('a1', 0, 'marinho', 'corte', 0, (e) => {
    const f = new Fone(e); f.camada('lista');
    // a lente: a mesma lista, maior, dentro de um círculo
    const lente = el(f.raiz, '', '', { position: 'absolute', width: '560px', height: '560px', borderRadius: '50%', overflow: 'hidden', background: '#F0EFF4', left: 0, top: 0 });
    const dentro = img(lente, 'telas/lista.png', { position: 'absolute', left: 0, top: 0, width: '1080px', transformOrigin: '0 0' });
    const aro = el(f.raiz, '', `<svg viewBox="0 0 700 700" width="1000" height="1000" style="overflow:visible"><line x1="410" y1="410" x2="610" y2="610" stroke="#2b2f3a" stroke-width="58" stroke-linecap="round"/><circle cx="210" cy="210" r="206" fill="none" stroke="#E9EDF5" stroke-width="30"/><circle cx="210" cy="210" r="190" fill="none" stroke="rgba(0,0,0,.18)" stroke-width="4"/></svg>`,
      { position: 'absolute', left: 0, top: 0, lineHeight: 0 });
    const w1 = titulo(e, [['Letra', -1]], 110, 170, 190), w2 = titulo(e, [['pequena', -1, { cor: AMARELO, bate: diz('a1', 'pequena') - .1 }]], 118, 420, 62),
      w3 = titulo(e, [['demais?', -1, { bate: diz('a1', 'demais') - .1 }]], 110, 520, 190);
    som(diz('a1', 'pequena') - .1, 'pop', .7); som(diz('a1', 'demais') - .1, 'pop', .9);
    return t => {
      f.camera(camera(t, [[-.6, { x: 1370, y: 500, px: 540, py: 980, l: 560, ry: -30, rx: 12, rz: 4 }], [F('a1').ate + .4, { l: 760, ry: -13, rx: 5, rz: 1.5 }]], sai));
      const cx = 520 + 120 * Math.sin(t * 1.1), cy = valor(t, [[0, 860], [1.6, 900], [4.3, 1560]], sv), z = 1.95;
      lente.style.transform = `translate(${cx - 280}px,${cy - 280}px)`;
      dentro.style.transform = `translate(${280 - cx * z}px,${280 - cy * z}px) scale(${z})`;
      aro.style.transform = `translate(${cx - 300}px,${cy - 300}px)`;
      w1.em(t); w2.em(t); w3.em(t);
    };
  });
  cena('a2', F('a2').de - .15, 'teal', 'chicote', .5, (e) => {
    const vo = img(e, 'ic/old-woman-medium-light-skin-tone.svg', { position: 'absolute', left: 0, top: 0, width: '560px' });
    const oc = img(e, 'ic/glasses.svg', { position: 'absolute', left: 0, top: 0, width: '330px' });
    const linha = el(e, '', '', { position: 'absolute', left: '740px', top: '470px', height: '0', borderTop: '14px dashed rgba(255,255,255,.75)' });
    const f = new Fone(e); f.camada('fonte_padrao');
    const q = [0, 1].map(i => el(e, '', '?', { position: 'absolute', left: 0, top: 0, fontSize: (210 - 60 * i) + 'px', color: AMARELO }));
    const longe = diz('a2', 'afastando');
    som(longe, 'sobe', .7); som(diz('a2', 'ler') - .05, 'pop', .9); som(diz('a2', 'ler') + .15, 'pop', .7);
    return (t, c) => {
      const k = valor(t, [[c.de, 0], [longe, 0], [disse('a2', 'celular') + .3, 1, longe]]), volta = Math.sin(en(t, disse('a2', 'celular') + .3, 99) * 60) * .03;
      const x = mix(1060, 1640, k + volta), l = mix(330, 190, k);
      f.camera({ x, y: 480, px: 540, py: 1260, l, ry: -24, rz: 5 });
      linha.style.width = Math.max(0, x - l / 2 - 790) + 'px';
      linha.style.opacity = sv(en(k, .08, .3));
      const o = t - diz('a2', 'conseguir');
      lugar(vo, 460 - 26 * k, 480, { g: -4 * k });
      lugar(oc, 456 - 26 * k, mix(60, 468, mola(en(o, 0, .5))), { o: en(o, 0, .1), g: -4 * k, s: 1 });
      const p = diz('a2', 'ler');
      const s0 = salto(t, p - .05), s1 = salto(t, p + .15);
      lugar(q[0], 800, 190, { s: s0.s, o: s0.o, g: 10 }); lugar(q[1], 950, 150, { s: s1.s, o: s1.o, g: 22 });
    };
  });
  cena('a3', F('a3').de - .1, 'amarelo', 'circulo', .55, (e) => {
    const w = titulo(e, [['Calma,', diz('a3', 'calma') - .05, { tam: 250 }], ['|'], ['isso', diz('a3', 'isso') - .05], ['tem', diz('a3', 'tem') - .05], ['jeito!', diz('a3', 'jeito') - .05, { cor: '#B93A04' }]], 130, 190, 172, 1200, { color: NOITE });
    const r = img(e, 'ic/smiling-face-with-smiling-eyes.svg', { position: 'absolute', left: 0, top: 0, width: '460px' });
    som(diz('a3', 'calma') - .05, 'pop', 1); som(diz('a3', 'jeito') - .05, 'sino', .6);
    return t => { w.em(t); const s = salto(t, F('a3').de + .12, 1e9, .55); lugar(r, 1560, 460, { s: s.s * (1 + .02 * Math.sin(t * 5)), o: s.o, g: 7 * Math.sin(t * 3.4) }); };
  });
  cena('a4', F('a4').de - .15, 'azul', 'chicote', .5, (e) => {
    const f = new Fone(e); f.camada('lista'); const grande = f.camada('lista_enorme');
    const fio = el(f.por_cima, '', '', { position: 'absolute', left: 0, right: 0, height: '16px', background: AMARELO, boxShadow: '0 0 60px 20px rgba(255,212,59,.7)' });
    const w = titulo(e, [['Como', F('a4').de + .15], ['aumentar', F('a4').de + .3], ['a', F('a4').de + .45], ['|'], ['letra', F('a4').de + .6, { cor: AMARELO, tam: 250 }], ['|'], ['do', F('a4').de + .75], ['celular', F('a4').de + .85]], 110, 120, 132, 900);
    const p = diz('a4', 'bem'); som(p - .1, 'sobe', .9); som(F('a4').de + .6, 'pop', .8);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 1400, y: 470, px: 540, py: 860, l: 560, ry: 26, rx: 6, rz: -3 }], [c.de + 1.4, { l: 640, ry: 8, rx: 2, rz: -1 }], [F('a4').ate + .7, { l: 700, ry: -6, rx: 0, rz: 0 }]]));
      const k = io(en(t, p - .1, p + .95));
      grande.style.clipPath = `inset(0 0 ${100 - 100 * k * .72}% 0)`; grande.style.visibility = k > 0 ? 'visible' : 'hidden';
      if (k >= 1) grande.style.clipPath = 'none';
      fio.style.top = 2520 * k * .72 + 'px'; fio.style.opacity = k > 0 && k < 1 ? 1 : 0;
      w.em(t);
      const l = w.itens.find(i => i.s.textContent === 'letra'); if (t > l.em + .4) l.s.style.transform = `scale(${1 + .16 * mola(en(t, p, p + .6))})`;
    };
  });
  cena('a5', F('a5').de - .12, 'marinho', 'sobe', .5, (e) => {
    const fio = el(e, '', '', { position: 'absolute', left: '330px', top: '391px', height: '22px', borderRadius: '11px', background: 'rgba(255,255,255,.28)' });
    const q = F('a5').de + .08, n = [1, 2, 3, 4].map(i => el(e, 'passo', `<b style="color:${COR[PASSOS[i - 1]][0]}">${i}</b>`));
    const tart = img(e, 'ic/turtle.svg', { position: 'absolute', left: 0, top: 0, width: '250px' });
    n.forEach((_, i) => som(q + i * .2, 'pop', .8));
    return t => {
      n.forEach((b, i) => { const s = salto(t, q + i * .2); lugar(b, 330 + 420 * i, 402, { s: s.s * .45, o: s.o }); });
      fio.style.width = 1260 * sai(en(t, q, q + .9)) + 'px';
      const v = diz('a5', 'eu'), k = en(t, v, F('a5').ate + .9), s = salto(t, v);
      lugar(tart, mix(560, 1250, k), 690 + 6 * Math.sin(t * 9), { s: s.s, o: s.o, g: 3 * Math.sin(t * 9), extra: 'scaleX(-1)' });
    };
  });
  cena('a6', F('a6').de - .12, 'teal', 'chicote', .5, (e) => {
    const b = el(e, '', '<div style="display:flex;gap:64px"><i style="width:84px;height:270px;border-radius:22px;background:#0B5E66"></i><i style="width:84px;height:270px;border-radius:22px;background:#0B5E66"></i></div>',
      { position: 'absolute', left: 0, top: 0, width: '540px', height: '540px', borderRadius: '50%', background: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 40px 90px rgba(0,0,0,.35)' });
    const m = new Mao(e), p = diz('a6', 'pausar') + .12; som(p, 'toc', 1);
    return t => {
      const s = salto(t, F('a6').de), a = aperto(t, p);
      lugar(b, 960, 440, { s: s.s * (1 - .06 * a), o: s.o });
      const k = io(en(t, F('a6').de + .35, p - .1));
      m.ondas(985, 470, t, p, 1.8); m.por(mix(1500, 985, k), mix(1000, 470, k), { o: sv(en(t, F('a6').de + .35, F('a6').de + .7)), aperto: a, tam: 360 });
    };
  });

  /* ---------- Passo 1: a engrenagem ---------- */
  const c1 = F('b1').de - .2;
  cena('b1', c1, 'azul', 'circulo', .5, (e) => {
    const g = engrenagem(e, 620), w = titulo(e, [['Procure', diz('b1', 'procure') - .05], ['a', diz('b1', 'uma') - .3], ['|'], ['engrenagem', diz('b1', 'engrenagem') - .05, { cor: AMARELO, tam: 158 }]], 100, 330, 150, 960);
    const nomes = ['Configurar', 'Configurações'].map(x => el(e, 'cartao', x, { fontSize: '112px', padding: '26px 56px 34px' }));
    const s1 = diz('b1', 'no') + .05, v = F('b2').de - .1, d1 = diz('b2', 'configurar') - .05, d2 = diz('b2', 'configuracoes') - .05;
    som(s1, 'pop', 1); som(diz('b1', 'engrenagem') - .05, 'pop', .8); som(d1, 'pop', 1); som(d2, 'pop', 1);
    return t => {
      const s = salto(t, s1, 1e9, .6), k = io(en(t, v, v + .6));
      g.girar((t - s1) * 26);
      lugar(g, mix(1450, 960, k), mix(470, 300, k), { s: s.s * mix(1, .66, k), o: s.o });
      w.em(t, v);
      [v + .5, d2].forEach((d, i) => { const n = salto(t, d); lugar(nomes[i], i ? 1330 : 480, 690, { s: n.s * (1 + (i ? 0 : .12 * Math.sin(Math.PI * en(t, d1, d1 + .45)))), o: n.o, g: i ? 2 : -2 }); });
    };
  });
  cena('b3', F('b3').de - .15, 'azul', 'chicote', .5, (e) => {
    const f = new Fone(e); f.camada('home'); const g = f.camada('gaveta'); const luz = new Holofote(f); const abre = f.camada('lista');
    const w = titulo(e, [['Não', diz('b3', 'nao') - .05], ['achou?', diz('b3', 'nao') + .05, { cor: AMARELO }]], 110, 330, 190, 860);
    const arr = diz('b3', 'arraste') - .1, sobe = seta(e, { alto: 360 });
    const w2 = titulo(e, [['Arraste', arr], ['|'], ['para', arr + .25], ['cima', arr + .35, { cor: AMARELO, bate: diz('b3', 'cima') - .05 }]], 330, 300, 150, 700);
    const w3 = titulo(e, [['Aparece', diz('b4', 'assim') + .1], ['|'], ['tudo!', diz('b4', 'tudo') - .1, { cor: AMARELO, tam: 250 }]], 110, 300, 190, 860);
    const selo = el(e, '', '1 vez<br>só!', { position: 'absolute', left: 0, top: 0, width: '330px', height: '330px', borderRadius: '50%', background: AMARELO, color: NOITE, fontSize: '104px', lineHeight: '1', textAlign: 'center', display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 24px 60px rgba(0,0,0,.35)' });
    const m = new Mao(e), dedo = diz('b3', 'dedo'), fim = disse('b3', 'cima') + .35, tq = diz('b5', 'toque') + .45, ab = F('b5').ate + .45;
    som(diz('b4', 'tudo') - .1, 'pop', .9); som(diz('b3', 'achou') - .05, 'pop', .8); som(arr + .1, 'arrasta', .9); som(tq, 'toc', 1.1); som(diz('b5', 'uma') - .05, 'pop', .9); som(ab, 'abre', .9);
    const z = F('b5').de - .1;
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 1390, y: 492, px: 540, py: 1260, l: 360, ry: -26, rx: 6, rz: 4 }], [dedo - .1, { l: 398, ry: -5, rx: 0, rz: 0 }], [fim + .1, {}], [fim + 1.2, { py: 800, y: 470, l: 700, ry: 0, x: 1400 }], [F('b4').ate + .3, { l: 740, ry: 4 }],
        [z + 1.1, { x: 1000, y: 430, px: 540, py: 815, l: 1500, ry: 0 }, z], [ab - .1, { l: 1580 }], [ab + .75, { x: 960, y: 470, px: 540, py: 800, l: 760, ry: 0 }]]));
      const k = io(en(t, arr + .1, fim));
      g.style.transform = `translateY(${2520 * (1 - k)}px)`;
      // a mão entra, vai ao meio da tela, arrasta e sai
      const y = mix(1400, 380, k), [mx, my] = f.ponto(560, y);
      const [gx, gy] = f.ponto(560, 830);
      const chega = io(en(t, dedo - .35, diz('b3', 'meio') + .15)), chega2 = io(en(t, z + .8, tq - .15));
      if (t < z + .4) m.por(mix(mx + 260, mx, chega), mix(my + 420, my, chega), { o: Math.min(sv(en(t, dedo - .35, dedo)), 1 - sv(en(t, fim + .15, fim + .45))), aperto: Math.min(sv(en(t, arr - .15, arr + .05)), 1 - sv(en(t, fim, fim + .2))), tam: 300 });
      else { const larga = 150 * io(en(t, tq + .3, tq + .8)); m.por(mix(gx + 560, gx, chega2) + larga, mix(gy + 20, gy, chega2), { o: Math.min(sv(en(t, z + .8, z + 1.1)), 1 - sv(en(t, ab - .1, ab + .15))), aperto: aperto(t, tq), tam: 330, giro: -84 }); }
      m.ondas(gx, gy, t, tq, 1.5);
      const hl = Math.min(sv(en(t, z + .7, z + 1.1)), 1 - sv(en(t, ab, ab + .25)));
      luz.por(438, 688, 642, 975, 46, hl, .5 + .5 * Math.sin(t * 5));
      // a página abre a partir do ícone
      const a = io(en(t, ab, ab + .5));
      abre.style.visibility = a > 0 ? 'visible' : 'hidden'; abre.style.opacity = sv(en(a, 0, .35));
      abre.style.transformOrigin = '540px 800px'; abre.style.transform = `scale(${mix(.12, 1, a)})`; abre.style.borderRadius = mix(400, 0, a) + 'px';
      w.em(t, arr - .3); w2.em(t, F('b4').de - .1); w3.em(t, z);
      const u = aparece(t, arr, F('b4').de + .1);
      lugar(sobe, 200, 470 - 90 * ((t * 1.1) % 1) + 40, { o: u * (1 - .55 * ((t * 1.1) % 1)) });
      const s = salto(t, diz('b5', 'uma') - .05, ab); lugar(selo, 1610, 300, { s: s.s, o: s.o, g: -10 + 2 * Math.sin(t * 6) });
    };
  });

  /* ---------- Passo 2: Tela ---------- */
  cena('c1', F('c1').de - .2, 'verde', 'circulo', .5, (e) => {
    const f = new Fone(e), l = f.camada('lista'); const abre = f.camada('tela'); const barra = img(f.tela, 'telas/tela.png', { position: 'absolute', left: 0, top: 0, width: '1080px', clipPath: 'inset(2393px 0 0 0)' });
    const luz = new Holofote(f), pr = diz('c1', 'procure') - .05;
    const w = titulo(e, [['Procure', pr]], 110, 230, 170, 800), alvo = el(e, 'cartao', 'Tela', { fontSize: '260px', padding: '14px 90px 44px' });
    const w0 = titulo(e, [['Abriu', diz('c1', 'abriu') + .35], ['|'], ['uma', diz('c1', 'uma') - .05], ['lista', diz('c1', 'lista') - .05, { cor: AMARELO }]], 110, 330, 190, 860); som(diz('c1', 'lista') - .05, 'pop', .8);
    const ar = diz('c2', 'arraste') - .1, sobe = seta(e, { alto: 360 }), w2 = titulo(e, [['Arraste', ar], ['|'], ['para', diz('c2', 'para', 1) - .05], ['cima', diz('c2', 'cima') - .05, { cor: AMARELO }]], 330, 300, 150, 700);
    const m = new Mao(e), a1 = [ar + .15, ar + 1.35], a2 = [diz('c2', 'devagar') - .15, diz('c2', 'devagar') + 1.25];
    const z = F('c3').de - .1, tq = diz('c3', 'toque') + .5, ab = F('c3').ate + .45;
    som(diz('c1', 'abriu') + .3, 'sopro', .5); som(pr, 'pop', .8); som(diz('c1', 'tela') - .05, 'pop', 1); som(a1[0], 'arrasta', .9); som(a2[0], 'arrasta', .9); som(tq, 'toc', 1.1); som(ab, 'abre', .9);
    return (t, c) => {
      f.camera(camera(t, [[diz('c1', 'dois') + .6, { x: 1390, y: 2150, px: 540, py: 860, l: 700, ry: 18, rx: 8 }], [diz('c1', 'dois') + 1.45, { y: 470, ry: 4, rx: 0 }], [F('c2').de, { ry: -3 }], [z, { ry: 0 }],
        [z + 1.0, { x: 1000, y: 430, px: 540, py: 1113, l: 1480 }, z], [ab - .05, { l: 1540 }], [ab + .7, { x: 960, y: 470, py: 860, l: 760 }]]));
      const rola = valor(t, [[a1[0], 0], [a1[1], 560], [a2[0], 560], [a2[1], 1120]], sv);
      l.style.transform = `translateY(${-rola}px)`;
      const arrasta = t < a2[0] - .35 ? a1 : a2, k = sv(en(t, ...arrasta)), [mx, my] = f.ponto(700, mix(1240, 680, k)), [gx, gy] = f.ponto(620, 1125);
      const chega = io(en(t, a1[0] - .8, a1[0] - .1)), chega2 = io(en(t, z + .6, tq - .12));
      if (t < z + .2) m.por(mix(mx + 260, mx, chega), mix(my + 420, my, chega), { o: Math.min(sv(en(t, a1[0] - .8, a1[0] - .4)), 1 - sv(en(t, a2[1] + .1, a2[1] + .4))), aperto: Math.max(...[a1, a2].map(([x, y]) => Math.min(sv(en(t, x - .15, x)), 1 - sv(en(t, y, y + .15))))), tam: 300 });
      else { const larga = 130 * io(en(t, tq + .35, tq + .85)); m.por(mix(gx + 420, gx, chega2) + larga, mix(gy + 420, gy, chega2) + larga, { o: Math.min(sv(en(t, z + .6, z + .9)), 1 - sv(en(t, ab - .1, ab + .15))), aperto: aperto(t, tq), tam: 330 }); }
      m.ondas(gx, gy, t, tq, 1.5);
      luz.por(24, 1022, 1056, 1202, 40, Math.min(sv(en(t, z + .55, z + .95)), 1 - sv(en(t, ab, ab + .25))), .5 + .5 * Math.sin(t * 5));
      const a = io(en(t, ab, ab + .5));
      abre.style.visibility = a > 0 ? 'visible' : 'hidden'; abre.style.transform = `translateX(${1080 * (1 - a)}px)`; abre.style.boxShadow = '-40px 0 80px rgba(0,0,0,.25)';
      const sai1 = ar - .35; w0.em(t, pr - .3); w.em(t, sai1); w2.em(t, z);
      const s = salto(t, diz('c1', 'tela') - .05, sai1, .5); lugar(alvo, 470, 620, { s: s.s, o: s.o, g: 3 * Math.sin(t * 3) });
      const u = aparece(t, ar, z + .1); lugar(sobe, 200, 470 - 90 * ((t * 1.1) % 1) + 40, { o: u * (1 - .55 * ((t * 1.1) % 1)) });
    };
  });
  cena('c4', F('c4').de - .15, 'verde', 'chicote', .5, (e) => {
    const cartoes = [['Tela', 'Na maioria dos celulares'], ['Visor', 'No Samsung']].map(([x, y]) => [el(e, 'cartao', x, { fontSize: '230px', width: '760px', height: '400px', paddingBottom: '24px' }), el(e, '', y, { position: 'absolute', left: 0, top: 0, fontSize: '66px', fontWeight: 700, whiteSpace: 'nowrap' })]);
    const igual = el(e, '', '=', { position: 'absolute', left: 0, top: 0, fontSize: '260px', color: AMARELO });
    const v = diz('c4', 'visor') - .15, j = diz('c4', 'mesma') - .35; som(v, 'vira', .9); som(j + .1, 'pop', 1); som(j + .35, 'sino', .5);
    return (t, c) => {
      const s = salto(t, c.de + .1), k = en(t, v, v + .5), a = io(en(t, j, j + .6)), g = Math.max(.001, Math.abs(Math.cos(Math.PI * io(k))));
      const frente = k < .5 ? 0 : 1;
      [0, 1].forEach(i => {
        const junto = a > 0, x = i ? mix(960, 1420, a) : mix(960, 500, a), vis = junto ? 1 : (i === frente ? 1 : 0);
        lugar(cartoes[i][0], x, 560, { o: vis * s.o, s: s.s, extra: `scaleX(${junto ? 1 : g})` });
        lugar(cartoes[i][1], x, 298, { o: (junto ? (i ? 1 : a) : (i ? sv(en(k, .5, 1)) : 1 - sv(en(k, 0, .5)))) * s.o });
      });
      cartoes[1][0].style.zIndex = 2;
      const q = salto(t, j + .3); lugar(igual, 960, 540, { s: q.s, o: q.o });
    };
  });

  /* ---------- Passo 3: Tamanho da fonte ---------- */
  cena('d1', F('d1').de - .2, 'roxo', 'circulo', .5, (e) => {
    const f = new Fone(e); f.camada('tela'); const abre = f.camada('fonte_padrao'); const luz = new Holofote(f), m = new Mao(e);
    const n = diz('d1', 'tres') + .7, z = diz('d1', 'toque') - .1, tq = diz('d1', 'fonte') + .35, ab = F('d1').ate + .45;
    som(n + .2, 'sopro', .5); som(tq, 'toc', 1.1); som(ab, 'abre', .9);
    return t => {
      f.camera(camera(t, [[n, { x: 1000, y: 2250, px: 540, py: 860, l: 760, rx: 10 }], [n + .8, { y: 470, rx: 0, py: 1100 }], [z + 1.1, { x: 1000, y: 430, py: 2030, l: 1480 }, Math.max(n + .8, z)], [ab - .05, { l: 1540 }], [ab + .7, { l: 760, y: 470, py: 1300 }]]));
      const [gx, gy] = f.ponto(700, 2040), k = io(en(t, tq - .95, tq - .12));
      m.por(mix(gx + 420, gx, k), mix(gy + 420, gy, k), { o: Math.min(sv(en(t, tq - .95, tq - .6)), 1 - sv(en(t, ab - .1, ab + .15))), aperto: aperto(t, tq), tam: 330 });
      m.ondas(gx, gy, t, tq, 1.5);
      luz.por(24, 1940, 1056, 2122, 40, Math.min(sv(en(t, z + .7, z + 1.1)), 1 - sv(en(t, ab, ab + .25))), .5 + .5 * Math.sin(t * 5));
      const a = io(en(t, ab, ab + .5)); abre.style.visibility = a > 0 ? 'visible' : 'hidden'; abre.style.transform = `translateX(${1080 * (1 - a)}px)`; abre.style.boxShadow = '-40px 0 80px rgba(0,0,0,.25)';
    };
  });
  cena('d2', F('d2').de - .12, 'roxo', 'sobe', .5, (e) => {
    const w = titulo(e, [['Fonte', diz('d2', 'fonte') - .05], ['=', diz('d2', 'so') - .05, { cor: 'rgba(255,255,255,.7)' }], ['letra', diz('d2', 'nome') - .05, { cor: AMARELO, bate: diz('d2', 'letra') - .05 }]], 60, 340, 280, 1800, { justifyContent: 'center' });
    som(diz('d2', 'fonte') - .05, 'pop', 1); som(diz('d2', 'so') - .05, 'pop', .6); som(diz('d2', 'nome') - .05, 'pop', .8); som(diz('d2', 'letra') - .1, 'sino', .6);
    return t => w.em(t);
  });
  cena('d3', F('d3').de - .15, 'roxo', 'chicote', .5, (e) => {
    const l = [['Tamanho e estilo da <span class="marca"><i></i>fonte</span>', diz('d3', 'uma') - .05, diz('d3', 'fonte') - .05], ['<span class="marca"><i></i>Texto</span> e tamanho de exibição', diz('d3', 'linha') + .2, diz('d3', 'texto') - .05]]
      .map(([x, em, ac]) => ({ e: el(e, 'cartao', `<span>${x}</span>`, { fontSize: '96px', fontWeight: 700, width: '1480px', height: '230px', justifyContent: 'flex-start', paddingLeft: '70px', paddingBottom: '8px' }), em, ac }));
    const lupa = img(e, 'ic/magnifying-glass-tilted-left.svg', { position: 'absolute', left: 0, top: 0, width: '330px' });
    l.forEach(x => { som(x.em, 'sopro', .6); som(x.ac, 'risca', .9); });
    const w = titulo(e, [['Não', diz('d3', 'nao') - .05], ['achou?', diz('d3', 'nao') + .05, { cor: AMARELO }]], 110, 370, 230, 1700, { justifyContent: 'center' });
    som(diz('d3', 'achou') - .05, 'pop', .8);
    return t => {
      w.em(t, l[0].em - .15);
      l.forEach((x, i) => { const k = sai(en(t, x.em, x.em + .55)); lugar(x.e, mix(i ? 2700 : -800, 960, k), i ? 690 : 400, { o: en(k, 0, .1), s: 1 + .05 * aparece(t, x.ac, x.ac + .7, .2, .4) }); x.e.querySelector('i').style.transform = `scaleX(${io(en(t, x.ac, x.ac + .4))})`; });
      const s = salto(t, l[0].em + .4), k = io(en(t, l[0].ac + .5, l[1].ac - .1));
      lugar(lupa, 1790 + 12 * Math.sin(t * 4), mix(430, 720, k) + 10 * Math.cos(t * 4), { s: s.s, o: s.o });
    };
  });

  /* ---------- Passo 4: escolher ---------- */
  cena('e1', F('e1').de - .2, 'laranja', 'circulo', .5, (e) => {
    const f = new Fone(e); f.camada('fonte_padrao'); const caixas = { position: 'absolute', clipPath: 'inset(1812px 0 0 0)' }, g1 = f.camada('g1', 'fonte_grande', caixas), g = f.camada('fonte_grande'), e2 = f.camada('e2', 'fonte_enorme', caixas), en2 = f.camada('fonte_enorme'); const fio = el(f.por_cima, '', '', { position: 'absolute', left: 0, right: 0, height: '14px', background: '#EA5B0C', boxShadow: '0 0 50px 16px rgba(234,91,12,.55)' }); const luz = new Holofote(f, { cor: '#EA5B0C', escuro: .5, borda: 12 }), m = new Mao(e, '#EA5B0C');
    const n = diz('e1', 'quatro') + .7, z = diz('e1', 'escolha') - .1, tg = diz('e2', 'grande') + .1, og = diz('e2', 'olha') - .1, te = diz('e3', 'enorme') + .1, qe = F('e3').de - .15, cg = diz('e2', 'letra'), ce = te + 1.15;
    const cx = [135, 405, 675, 945];
    som(n + .2, 'sopro', .5); [0, 1, 2, 3].forEach(i => som(z + .75 + i * .24, 'pop', .45)); som(tg, 'toc', 1.1); som(te, 'toc', 1.1); som(cg, 'cresce', 1); som(ce, 'cresce', 1.1);
    const boxes = { x: 960, y: 420, px: 540, py: 2020, l: 1560 }, texto = { x: 960, y: 215, px: 540, py: 850, l: 1420 };
    return t => {
      f.camera(camera(t, [[n, { x: 960, y: 2700, px: 540, py: 1400, l: 700, rx: 10 }], [n + .85, { y: 440, rx: 0 }], [Math.max(z, n + .75) + .8, boxes], [og + .1, {}], [og + .95, texto], [qe, { l: 1470 }], [qe + .8, boxes], [te + .45, {}], [te + 1.15, texto], [te + 3, { l: 1470 }]]));
      const kg = io(en(t, cg, cg + .9)), ke = io(en(t, ce, ce + .9)), desce = k => 800 + 920 * k;
      const kf = kg > 0 && kg < 1 ? kg : ke > 0 && ke < 1 ? ke : 0; fio.style.visibility = kf ? 'visible' : 'hidden'; fio.style.top = desce(kf) + 'px';
      const cres = (i, k) => { i.style.opacity = k; i.style.visibility = k > 0 ? 'visible' : 'hidden'; };
      cres(g1, t > tg + .1 ? 1 : 0); cres(g, kg > 0 ? 1 : 0); cres(e2, t > te + .1 ? 1 : 0); cres(en2, ke > 0 ? 1 : 0);
      g.style.clipPath = kg < 1 ? `inset(0 0 ${2520 - desce(kg)}px 0)` : 'none'; en2.style.clipPath = ke < 1 ? `inset(0 0 ${2520 - desce(ke)}px 0)` : 'none';
      const i = Math.floor((t - z - .75) / .24);
      const passeio = t > z + .7 && i >= 0 && i < 4;
      const alvo = t < tg + .9 ? 2 : 3, foco = alvo === 2 ? Math.min(sv(en(t, tg - .55, tg - .2)), 1 - sv(en(t, og + .1, og + .4))) : Math.min(sv(en(t, te - .55, te - .2)), 1 - sv(en(t, te + .35, te + .65)));
      if (passeio) luz.por(cx[i] - 96, 1862, cx[i] + 96, 2172, 40, .999, 0); else luz.por(cx[alvo] - 104, 1856, cx[alvo] + 104, 2180, 44, foco, .5 + .5 * Math.sin(t * 6));
      luz.e.style.boxShadow = passeio ? 'none' : luz.e.style.boxShadow;
      const tq = alvo === 2 ? tg : te, [gx, gy] = f.ponto(cx[alvo] + 10, 1965), k = io(en(t, tq - .8, tq - .1));
      m.por(mix(gx + 560, gx, k), mix(gy - 40, gy, k), { o: Math.min(sv(en(t, tq - .8, tq - .5)), 1 - sv(en(t, tq + .35, tq + .6))), aperto: aperto(t, tq), tam: 330, giro: -84 });
      m.ondas(gx, gy, t, tq, 1.5);
    };
  });
  cena('e4', F('e4').de - .15, 'laranja', 'chicote', .5, (e) => {
    const c = el(e, 'cartao', '', { width: '1560px', height: '600px' });
    const amostra = el(c, '', 'Que bom ler assim!', { position: 'absolute', left: '50%', top: '30px', height: '300px', display: 'flex', alignItems: 'center', transformOrigin: '50% 50%', fontSize: '150px', fontWeight: 700, whiteSpace: 'nowrap' });
    el(c, '', 'A', { position: 'absolute', left: '96px', top: '386px', fontSize: '76px', color: '#53627C' }); el(c, '', 'A', { position: 'absolute', right: '84px', top: '334px', fontSize: '160px', color: '#53627C' });
    el(c, '', '', { position: 'absolute', left: '230px', width: '1080px', top: '426px', height: '24px', borderRadius: '12px', background: '#D5DBE8' });
    const cheio = el(c, '', '', { position: 'absolute', left: '230px', top: '426px', height: '24px', borderRadius: '12px', background: '#EA5B0C' });
    const bola = el(c, '', '', { position: 'absolute', left: 0, top: 0, width: '116px', height: '116px', borderRadius: '50%', background: '#EA5B0C', boxShadow: '0 10px 26px rgba(0,0,0,.35)', border: '10px solid #fff' });
    const m = new Mao(e), feliz = img(e, 'ic/nerd-face.svg', { position: 'absolute', left: 0, top: 0, width: '330px' });
    const bl = diz('e4', 'bolinha') - .05, ar = diz('e5', 'arraste') - .05, ade = F('e5').ate + .35, me = diz('e6', 'mexer');
    som(bl, 'pop', 1); som(ar, 'arrasta', 1); som(diz('e6', 'olhos') - .1, 'sino', .6);
    return t => {
      const s = salto(t, F('e4').de + .05, 1e9, .5), v = valor(t, [[ar, .16], [ade, .88], [me, .88], [me + .8, .30], [me + 1.7, 1.0], [me + 2.6, .74]], sv);
      lugar(c, 960, 508, { s: s.s, o: s.o });
      const x = 230 + 1080 * v, pula = aparece(t, bl, bl + 1.1, .2, .4);
      cheio.style.width = x - 230 + 'px'; lugar(bola, x, 438, { s: 1 + .28 * pula * (.7 + .3 * Math.sin(t * 14)) });
      amostra.style.transform = `translateX(-50%) scale(${mix(.40, 1.0, v)})`;
      const px = 960 - 780 + x, py = 508 - 300 + 438, chega = io(en(t, diz('e5', 'dedo') - .45, diz('e5', 'bolinha') + .1));
      m.por(mix(px + 330, px, chega), mix(py + 380, py + 8, chega), { o: Math.min(sv(en(t, diz('e5', 'dedo') - .45, diz('e5', 'dedo'))), 1 - sv(en(t, me + 2.7, me + 3))), aperto: Math.min(sv(en(t, ar - .25, ar - .05)), 1 - sv(en(t, me + 2.5, me + 2.7))), tam: 250 });
      const f = salto(t, diz('e6', 'olhos') - .1); lugar(feliz, 1690, 200, { s: f.s, o: f.o, g: 8 * Math.sin(t * 4) });
    };
  });

  /* ---------- Pronto, resumo e despedida ---------- */
  cena('f1', F('f1').de - .15, 'verde', 'circulo', .5, (e) => {
    const conf = [...Array(90)].map((_, i) => { const r = n => (Math.sin(i * 127.1 + n * 311.7) * 43758.5453 % 1 + 1) % 1; return { e: el(e, '', '', { position: 'absolute', left: 0, top: 0, width: 18 + 16 * r(1) + 'px', height: 30 + 18 * r(2) + 'px', background: ['#FFD43B', '#FF7A59', '#5AC8FA', '#fff', '#B48CFF'][i % 5], borderRadius: '5px' }), x: 1920 * r(3), v: 420 + 380 * r(4), a: r(5), g: 200 + 500 * r(6) }; });
    const ok = el(e, '', '<svg viewBox="0 0 100 100" width="430"><circle cx="50" cy="50" r="48" fill="#fff"/><path d="M27 52 L44 69 L75 33" fill="none" stroke="#0F9A63" stroke-width="11" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/></svg>', { position: 'absolute', left: 0, top: 0, lineHeight: 0 });
    const w = titulo(e, [['Pronto!', diz('f1', 'pronto') - .05]], 160, 560, 260, 1600, { justifyContent: 'center' }), p = ok.querySelector('path'), a = F('f1').de;
    som(a, 'festa', 1); som(a + .3, 'sino', 1);
    return t => {
      const s = salto(t, a - .05, 1e9, .5); lugar(ok, 960, 310, { s: s.s, o: s.o }); p.style.strokeDashoffset = 1 - sai(en(t, a + .25, a + .7)); w.em(t);
      conf.forEach(c => { const d = t - a - c.a * .5; lugar(c.e, c.x + 40 * Math.sin(d * 3 + c.a * 9), -60 + c.v * d + 40 * d * d, { o: d > 0 ? 1 : 0, g: c.g * d, extra: `scaleY(${Math.cos(d * 7 + c.a * 6)})` }); });
    };
  });
  cena('f2', F('f2').de - .15, 'marinho', 'chicote', .5, (e) => {
    const f = ['lista', 'lista_enorme'].map(n => { const x = new Fone(e); x.camada(n); return x; });
    const r = [['Antes', '#8FA3C4'], ['Agora', AMARELO]].map(([x, c]) => el(e, '', x, { position: 'absolute', left: 0, top: 0, fontSize: '110px', background: c, color: NOITE, borderRadius: '34px', padding: '6px 46px 16px' }));
    const a = diz('f2', 'antes') - .1, b = diz('f2', 'agora') - .1; som(a, 'pop', .9); som(b, 'sino', .8); som(b, 'pop', 1);
    return (t, c) => {
      const ka = sv(en(t, a, a + .4)), kb = sv(en(t, b, b + .45)), entra = io(en(t, c.de - .1, c.de + .7));
      f[0].camera({ x: mix(-600, 490, entra), y: 650, px: 540, py: 930, l: 850, ry: 9 - 9 * ka });
      f[1].camera({ x: mix(2500, 1430, entra), y: 650, px: 540, py: 930, l: 850, ry: -9 + 9 * kb });
      f[0].raiz.style.filter = `brightness(${1 - .42 * kb})`; f[1].raiz.style.filter = `brightness(${1 - .42 * ka * (1 - kb)})`;
      f[1].raiz.style.zIndex = kb > .5 ? 2 : 1; f[0].raiz.style.zIndex = kb > .5 ? 1 : 2;
      const s = salto(t, a), u = salto(t, b); lugar(r[0], 490, 120, { s: s.s, o: s.o, g: -3 }); lugar(r[1], 1430, 120, { s: u.s * 1.1, o: u.o, g: 3 }); r.forEach(x => x.style.zIndex = 5);
    };
  });
  cena('f3', F('f3').de - .15, 'marinho', 'sobe', .5, (e) => {
    const quando = [diz('f3', 'engrenagem'), diz('f3', 'tela'), diz('f3', 'tamanho'), diz('f3', 'escolha')].map(x => x - .1);
    const nomes = ['Engrenagem', 'Tela', 'Tamanho<br>da fonte', 'Letra<br>maior'];
    const c = nomes.map((n, i) => {
      const x = el(e, '', '', { position: 'absolute', left: 0, top: 0, width: '430px', height: '700px', borderRadius: '48px', background: `linear-gradient(160deg, ${COR[PASSOS[i]][0]}, ${COR[PASSOS[i]][1]})`, boxShadow: '0 30px 70px rgba(0,0,0,.4)', border: '6px solid rgba(255,255,255,.22)' });
      el(x, '', i + 1 + '', { position: 'absolute', left: '50%', top: '34px', width: '128px', height: '128px', marginLeft: '-64px', borderRadius: '50%', background: '#fff', color: COR[PASSOS[i]][0], fontSize: '96px', lineHeight: '122px', textAlign: 'center' });
      el(x, '', n, { position: 'absolute', left: 0, right: 0, bottom: i > 1 ? '44px' : '84px', textAlign: 'center', fontSize: i ? '74px' : '59px', lineHeight: '1.04' });
      if (i === 1) el(x, '', 'Samsung: Visor', { position: 'absolute', left: 0, right: 0, bottom: '40px', textAlign: 'center', fontSize: '42px', fontWeight: 600 });
      return x;
    });
    const g = engrenagem(c[0], 220, { bola: 'rgba(255,255,255,.16)', sombra: false }); Object.assign(g.style, { left: '99px', top: '216px' });
    const figura = (i, h, css) => el(c[i], '', h, { position: 'absolute', left: 0, right: 0, top: '196px', height: '250px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '10px', ...css });
    figura(1, '<svg viewBox="0 0 24 24" width="220" fill="#fff"><path d="M20 8.69V4h-4.69L12 .69 8.69 4H4v4.69L.69 12 4 15.31V20h4.69L12 23.31 15.31 20H20v-4.69L23.31 12 20 8.69zM12 18c-.89 0-1.74-.2-2.5-.55C11.56 16.5 13 14.42 13 12s-1.44-4.5-3.5-5.45C10.26 6.2 11.11 6 12 6c3.31 0 6 2.69 6 6s-2.69 6-6 6z"/></svg>');
    figura(2, '<span style="font-size:96px">A</span><span style="font-size:210px">A</span>', { alignItems: 'baseline' });
    figura(3, '<span style="font-size:290px;color:#FFD43B">A</span>');
    quando.forEach(q => som(q, 'pop', 1)); som(quando[3] + .3, 'sino', .6);
    const w = titulo(e, [['Vamos', diz('f3', 'vamos') - .05], ['|'], ['repetir?', diz('f3', 'repetir') - .05, { cor: AMARELO }]], 160, 220, 250, 1600, { justifyContent: 'center' }); som(diz('f3', 'repetir') - .05, 'pop', .8);
    return t => (w.em(t, quando[0] - .3), c).forEach((x, i) => { const s = salto(t, quando[i], 1e9, .5), p = aparece(t, quando[i], quando[i] + .9, .25, .5); lugar(x, 285 + 450 * i, 420, { s: s.s * (.96 + .05 * p), o: s.o, g: (1 - Math.min(1, s.o)) * 8 }); if (!i) g.girar(t * 26); });
  });
  cena('f4', F('f4').de - .15, 'roxo', 'chicote', .5, (e) => {
    const f = new Fone(e); f.camada('lista_enorme'); const gente = ['old-man-medium-skin-tone', 'older-person-medium-dark-skin-tone', 'old-woman-light-skin-tone'].map(n => img(e, `ic/${n}.svg`, { position: 'absolute', left: 0, top: 0, width: '300px' }));
    const env = [0, 1, 2].map(() => el(e, 'cartao', '<svg viewBox="0 0 24 24" width="92" fill="#4420B8"><path d="M8 5v14l11-7z"/></svg>', { width: '170px', height: '124px', borderRadius: '30px' }));
    const m = diz('f4', 'mande'), pos = [[1080, 250], [1560, 330], [1230, 640]]; [0, 1, 2].forEach(i => { som(m + i * .35, 'sobe', .5); som(m + .75 + i * .35, 'pop', .9); });
    const joia = img(e, 'ic/thumbs-up.svg', { position: 'absolute', left: 0, top: 0, width: '420px' }), aj = diz('f4', 'este'); som(aj, 'pop', .9);
    return (t, c) => {
      const j = salto(t, aj, m - .1, .5); lugar(joia, 1330, 430, { s: j.s, o: j.o, g: 6 * Math.sin(t * 5) });
      f.camera(camera(t, [[c.de - .3, { x: 420, y: 520, px: 540, py: 900, l: 520, ry: 26 }], [F('f4').ate + .6, { l: 580, ry: 12 }]], sv));
      pos.forEach(([x, y], i) => {
        const a = m + i * .35, k = io(en(t, a, a + .75)), s = salto(t, a + .7, 1e9, .5);
        lugar(env[i], mix(560, x, k), mix(470, y, k) - 190 * Math.sin(Math.PI * k), { o: k > 0 && k < 1 ? 1 : 0, s: mix(.6, 1, k), g: -14 + 20 * k });
        lugar(gente[i], x, y, { s: s.s * (1 + .03 * Math.sin(t * 5 + i)), o: s.o, g: 5 * Math.sin(t * 3 + i * 2) });
      });
    };
  });
  cena('f5', F('f5').de - .15, 'teal', 'chicote', .5, (e) => {
    const c = el(e, 'cartao', '', { width: '1420px', height: '270px', justifyContent: 'flex-start', padding: '0 60px', gap: '44px', fontSize: '92px', fontWeight: 600 });
    img(c, 'ic/older-person.svg', { width: '180px' }); const x = el(c, '', ''), frase = 'Quero aprender a…', ini = diz('f5', 'o') - .1, fim = diz('f5', 'aprender') + .5;
    const s1 = seta(e, { alto: 330 }), p = diz('f5', 'embaixo') - .35; som(F('f5').de, 'pop', .9); som(p, 'pop', .8); som(ini, 'tecla', .8);
    return t => {
      const s = salto(t, F('f5').de), k = en(t, ini, fim); lugar(c, 960, 260, { s: s.s, o: s.o });
      x.innerHTML = frase.slice(0, Math.round(frase.length * k)) + `<span style="opacity:${(t * 2 % 1) < .55 ? 1 : 0};color:#0E9A97">|</span>`;
      const u = salto(t, p); lugar(s1, 960, 620 + 34 * Math.abs(Math.sin(t * 4.2)), { s: u.s, o: u.o, g: 180 });
    };
  });
  cena('f6', F('f6').de - .12, 'amarelo', 'circulo', .55, (e) => {
    const a = img(e, 'ic/smiling-face-with-open-hands.svg', { position: 'absolute', left: 0, top: 0, width: '470px' });
    const w = titulo(e, [['Até', diz('f6', 'ate') - .05], ['o', diz('f6', 'o') - .05], ['próximo!', diz('f6', 'proximo') - .05, { cor: '#B93A04' }]], 160, 610, 210, 1600, { color: NOITE, justifyContent: 'center' });
    const cor = [0, 1, 2, 3, 4].map(() => img(e, 'ic/red-heart.svg', { position: 'absolute', left: 0, top: 0, width: '130px' })); som(F('f6').de, 'pop', 1); som(diz('f6', 'proximo') - .05, 'sino', .8);
    return t => { const s = salto(t, F('f6').de - .05, 1e9, .55); lugar(a, 960, 330, { s: s.s * (1 + .03 * Math.sin(t * 5)), o: s.o, g: 5 * Math.sin(t * 3) }); w.em(t);
      cor.forEach((c, i) => { const d = (t - F('f6').de - .5 - i * .35), k = en(d, 0, 2.4); lugar(c, [430, 1500, 590, 1350, 1640][i] + 30 * Math.sin(d * 3 + i), 520 - 420 * k, { s: mix(.4, 1, sai(k)), o: d > 0 ? Math.min(1, d * 4) * (1 - sv(en(k, .6, 1))) : 0, g: 12 * Math.sin(d * 3 + i) }); }); };
  });

  /* ---------- O número do passo: entra enorme e vira a etiqueta do canto ---------- */
  const comeca = ['b1', 'c1', 'd1', 'e1'], nomeN = ['um', 'dois', 'tres', 'quatro'], acaba = ['c1', 'd1', 'e1', 'f1'];
  const cima = el(palco, '', '', { position: 'absolute', inset: 0, zIndex: 50 });
  const etiquetas = comeca.map((k, i) => {
    const de = F(k).de - .18, ate = F(acaba[i]).de - .25, vai = diz(k, nomeN[i]) + .75;
    const tr = el(cima, 'trilha', `Passo ${i + 1} de 4<br>${[0, 1, 2, 3].map(n => `<i style="${n <= i ? 'background:#FFD43B' : ''}"></i>`).join('')}`);
    const palavraPasso = el(cima, '', 'Passo', { position: 'absolute', left: 0, top: 0, fontSize: '210px' }), b = el(cima, 'passo', `<b style="color:${COR[PASSOS[i]][0]}">${i + 1}</b>`);
    som(de, 'passo', 1); som(vai, 'sopro', .5);
    return t => {
      const s = salto(t, de, 1e9, .5), k = io(en(t, vai, vai + .6)), f = sv(en(t, ate, ate + .2)), vis = t >= de - .02 && t < ate + .25;
      b.style.display = tr.style.display = palavraPasso.style.display = vis ? '' : 'none';
      if (!vis) return;
      lugar(b, mix(1230, 100, k), mix(480, 98, k), { s: s.s * mix(1, .168, k), o: s.o * (1 - f) });
      lugar(palavraPasso, 560, 470, { o: s.o * (1 - sv(en(k, 0, .4))), s: s.s });
      tr.style.opacity = sv(en(k, .7, 1)) * (1 - f);
    };
  });
  return t => etiquetas.forEach(f => f(t));
}

/* ---------- A legenda da voz: um pedaço de cada vez, com a palavra da hora em amarelo ---------- */
let LEG = [];
function montarLegenda(cortes) {
  const pilula = el(palco, 'pilula', '', { zIndex: 60 });
  for (const [k, texto] of Object.entries(cortes)) {
    let i = 0; const ps = F(k).palavras;
    for (const pedaco of texto.split('|')) {
      const n = pedaco.trim().split(/\s+/).length, w = ps.slice(i, i + n); i += n;
      LEG.push({ de: w[0][1] - .06, ate: w[n - 1][2] + .12, w, fim: i === ps.length ? F(k).ate + Math.min(.45, F(k).pausa * .6) : null });
    }
    if (i !== ps.length) throw Error(`legenda de ${k}: ${i} de ${ps.length} palavras`);
  }
  LEG.forEach((x, i) => { x.ate = x.fim || LEG[i + 1].de; });
  let atual = -1;
  return t => {
    const i = LEG.findIndex(x => t >= x.de && t < x.ate);
    if (i < 0) { pilula.style.visibility = 'hidden'; atual = -1; return; }
    if (i !== atual) { pilula.innerHTML = LEG[i].w.map(w => `<span>${w[0]}</span>`).join(' '); atual = i; }
    pilula.style.visibility = 'visible';
    LEG[i].w.forEach((w, n) => { const fala = t >= w[1] - .04 && t < (LEG[i].w[n + 1] ? LEG[i].w[n + 1][1] - .04 : LEG[i].ate); pilula.children[n].style.color = fala ? '#FFD43B' : t >= w[1] ? '#fff' : 'rgba(255,255,255,.66)'; });
    const k = sai(en(t, LEG[i].de, LEG[i].de + .16));
    pilula.style.transform = `translate(-50%,-50%) scale(${mix(.94, 1, k)})`;
    pilula.style.opacity = mix(.3, 1, k);
  };
}

let porCima, legenda;
function ir(t) {
  for (let i = 0; i < cenas.length; i++) {
    const c = cenas[i], p = cenas[i + 1], ini = c.de - c.d / 2, fim = p ? p.de + p.d / 2 : 1e9, s = c.e.style;
    const vis = t >= ini && t < fim;
    s.display = vis ? '' : 'none';
    if (!vis) continue;
    c.bolhas.forEach(([b, x, y], n) => { b.style.transform = `translate(${x - 260 + 40 * Math.sin(t * .35 + n * 2)}px,${y - 260 + 30 * Math.cos(t * .3 + n)}px)`; });
    s.transform = ''; c.anima(t, c);
    let tr = '', fi = '', cp = '', z = i + 1;
    if (c.d && t < c.de + c.d / 2) {
      const k = en(t, ini, c.de + c.d / 2), e = io(k), v = Math.sin(Math.PI * k);
      if (c.entra === 'chicote') { tr = `translateX(${1920 * (1 - e)}px)`; fi = v > .75 ? 'url(#bh2)' : v > .3 ? 'url(#bh1)' : ''; }
      if (c.entra === 'sobe') { tr = `translateY(${1080 * (1 - e)}px)`; fi = v > .75 ? 'url(#bv2)' : v > .3 ? 'url(#bv1)' : ''; }
      if (c.entra === 'circulo') cp = `circle(${1250 * io(k)}px at 960px 480px)`;
    }
    if (p && p.d && t > p.de - p.d / 2) {
      const k = en(t, p.de - p.d / 2, fim), e = io(k), v = Math.sin(Math.PI * k);
      if (p.entra === 'chicote') { tr = `translateX(${-1920 * e}px)`; fi = v > .75 ? 'url(#bh2)' : v > .3 ? 'url(#bh1)' : ''; }
      if (p.entra === 'sobe') { tr = `translateY(${-1080 * e}px)`; fi = v > .75 ? 'url(#bv2)' : v > .3 ? 'url(#bv1)' : ''; }
      if (p.entra === 'circulo') tr = `scale(${1 + .06 * e})`;
    }
    s.transform = tr; s.filter = fi; s.clipPath = cp; s.zIndex = z;
  }
  porCima(t); legenda(t);
}
window.pronto = (async () => {
  await carregar();
  porCima = montar(); legenda = montarLegenda(await (await fetch('legendas.json')).json());
  await imagens();
  window.ir = ir; window.sons = sons; window.duracao = T.duracao; ir(0);
  return true;
})();
