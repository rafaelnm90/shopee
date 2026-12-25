'use strict';
/* "O celular não toca quando ligam?": as cenas, na ordem das frases do roteiro. */

/* A página Som e vibração do celular: a linha do Volume do toque, e a régua dele. */
const TOQUE = { linha: [34, 1062, 1046, 1278], x1: 184, x2: 996, y: 1206, desenho: [94, 1206] };
const FUNDO_DA_PAGINA = '#F0EFF4', AZUL_DA_REGUA = '#3B5E9B';
/* A linha Som e vibração na lista das configurações, e quanto a lista sobe até ela ficar no meio. */
const LINHA_DO_SOM = [1922, 2112], SOBE_A_LISTA = 700;

/* A página de som com a régua do toque desenhada por cima da de verdade: arrastá-la no celular faria barulho. */
function paginaDoSom(f) {
  const p = f.desenho('som', `<img src="${DO_VIDEO}telas/som.png" style="width:1080px;display:block">`), { x1, x2, y, desenho: [ix, iy] } = TOQUE;
  const peca = (l, t, w, h, css) => el(p, '', '', { position: 'absolute', left: l + 'px', top: t + 'px', width: w + 'px', height: h + 'px', ...css });
  peca(x1 - 46, y - 46, x2 - x1 + 92, 92, { background: FUNDO_DA_PAGINA }); peca(ix - 46, iy - 46, 92, 92, { background: FUNDO_DA_PAGINA });
  const desenhos = ['vibrar', 'sino'].map(n => { const d = peca(ix - 34, iy - 34, 68, 68, {}); d.innerHTML = icone(n, 68, '#44474F'); return d; });
  peca(x1, y - 7, x2 - x1, 14, { borderRadius: '7px', background: '#C5CAD6' });
  const cheio = peca(x1, y - 7, 0, 14, { borderRadius: '7px', background: AZUL_DA_REGUA }), bola = peca(-29, y - 29, 58, 58, { borderRadius: '50%', background: AZUL_DA_REGUA });
  /* a bolinha no lugar: k de 0 (ponta esquerda, mudo) a 1 (o som todo); `cresce`, a bolinha apertada */
  p.regua = (k, cresce = 0) => {
    const x = mix(x1, x2, k); cheio.style.width = x - x1 + 'px'; bola.style.transform = `translateX(${x}px) scale(${1 + .35 * cresce})`;
    desenhos[0].style.visibility = k < .02 ? 'visible' : 'hidden'; desenhos[1].style.visibility = k < .02 ? 'hidden' : 'visible';
  };
  p.regua(0);
  return p;
}

const BLOQUEIO = `<div style="width:1080px;height:2520px;background:linear-gradient(165deg,#6F56D9,#33449B 48%,#16244F);color:#fff;text-align:center"><div style="padding-top:240px;font-size:330px;line-height:1;font-weight:700">10:30</div></div>`;
const FAMILIA = [['Minha filha', 'woman-medium-light-skin-tone'], ['Meu neto', 'boy-medium-skin-tone'], ['Vizinha', 'woman-medium-skin-tone']];
const AVO = 'old-woman-medium-light-skin-tone';

/* As costas do celular, para quando ele é virado. */
const COSTAS = `<div style="width:1080px;height:2520px;background:linear-gradient(150deg,#5B6C8F,#34425F 60%,#26324B)"><div style="position:absolute;left:80px;top:90px;width:430px;height:430px;border-radius:120px;background:#1B2538">${[[60, 60], [230, 60], [60, 230], [230, 230]].map(([x, y], i) => `<i style="position:absolute;left:${x}px;top:${y}px;width:140px;height:140px;border-radius:50%;background:${i === 3 ? '#FFF3C4' : 'radial-gradient(circle at 36% 34%,#7FA2E8,#0E1420 58%)'};${i === 3 ? 'transform:scale(.55)' : 'box-shadow:0 0 0 12px #3B4964'}"></i>`).join('')}</div></div>`;

/* A capa no YouTube: a pergunta em letras enormes, a ligação na tela e o sino cortado. */
function capa(e) {
  Object.assign(e.style, { background: 'radial-gradient(circle at 74% 46%,#8F63FF,#4A25BE 46%,#1C0C58)' });
  const f = new Fone(e); f.desenho('lig', ligacao(...FAMILIA[0])); f.camera({ x: 1480, y: 520, px: 540, py: 1150, l: 580, rx: 4, ry: -14, rz: 7 });
  lugar(desenho(e, 'bell-with-slash', 470), 1560, 835, { g: 8 });
  [['Não toca', 84, 30, 236, AMARELO], ['quando', 92, 292, 220, '#fff'], ['ligam?', 92, 530, 250, '#fff']].forEach(([w, a, b, tam, cor]) => el(e, '', w, { position: 'absolute', left: a + 'px', top: b + 'px', fontSize: tam + 'px', lineHeight: 1.06, letterSpacing: '-.02em', color: cor, textShadow: '0 12px 40px rgba(0,0,0,.45)', whiteSpace: 'nowrap' }));
  el(e, '', 'Arrume em 4 passos', { position: 'absolute', left: '92px', top: '868px', fontSize: '96px', lineHeight: 1, background: '#12A56B', borderRadius: '40px', padding: '26px 52px 36px', whiteSpace: 'nowrap', boxShadow: '0 20px 50px rgba(0,0,0,.4)' });
}

function montar() {
  /* ---------- Abertura ---------- */
  cena('a1', 0, 'marinho', 'corte', 0, (e) => {
    const f = new Fone(e), carimbo = diz('a1', 'tocou') + .1; f.desenho('lig', ligacao(...FAMILIA[0])); const sim = f.t.lig.querySelector('.sim');
    const luz = el(e, 'peca', '', { width: '1500px', height: '1500px', borderRadius: '50%', background: 'radial-gradient(circle,rgba(90,190,230,.5),rgba(90,190,230,0) 62%)' }); e.insertBefore(luz, f.raiz);
    const w = titulo(e, [['Ligaram', -1, { tam: 210 }], ['|'], ['para você,', diz('a1', 'para') - .06, { tam: 150 }], ['|'], ['e o celular', diz('a1', 'celular') - .32, { tam: 130 }], ['|'], ['não tocou?', diz('a1', 'nao') - .06, { cor: AMARELO, tam: 190 }]], 100, 60, 190, 1020);
    const mudo = desenho(e, 'bell-with-slash', 350);
    som(diz('a1', 'para') - .06, 'pop', .5); som(diz('a1', 'nao') - .06, 'pop', .9); som(carimbo, 'apaga', 1.1);
    return t => {
      f.camera(camera(t, [[-.5, { x: 1440, y: 480, px: 540, py: 1205, l: 440, ry: -24, rx: 8, rz: 3 }], [F('a1').ate + .3, { l: 506, ry: -9, rx: 3, rz: 1 }]], sai));
      const p = .5 + .5 * Math.sin(t * 7); sim.style.boxShadow = `0 0 0 ${10 + 46 * p}px rgba(34,179,94,${.42 * (1 - p)})`; sim.style.transform = `scale(${1 + .07 * p})`; lugar(luz, 1440, 470, { o: .75 + .25 * p });
      w.em(t); const s = salto(t, carimbo, 1e9, .4); lugar(mudo, 1690, 330, { s: s.s * mix(1.9, 1, sai(en(t, carimbo, carimbo + .28))), o: s.o, g: 12 });
    };
  });
  cena('a2', F('a2').de - .12, 'teal', 'chicote', .5, (e) => {
    const f = new Fone(e, { brilho: false }); f.desenho('bloq', BLOQUEIO);
    const q = ['tres', 'chamadas', 'perdidas'].map(x => diz('a2', x) - .1);
    const avisos = FAMILIA.map(([n, foto], i) => el(f.tela, '', `<img src="ic/${foto}.svg" style="width:170px"><span style="flex:1;text-align:left;line-height:1.12"><b style="display:block;font-size:88px">${n}</b><small style="font-size:60px;font-weight:600;color:#C4332A">Chamada perdida</small></span><i style="width:120px;height:120px;border-radius:50%;background:#E5433A;display:flex;align-items:center;justify-content:center">${icone('perdida', 84, '#fff')}</i>`,
      { position: 'absolute', left: '40px', top: 720 + 290 * i + 'px', width: '1000px', height: '260px', borderRadius: '70px', background: '#fff', color: NOITE, display: 'flex', alignItems: 'center', gap: '36px', padding: '0 46px', boxShadow: '0 24px 50px rgba(0,0,0,.3)' }));
    const vo = desenho(e, AVO, 430), tres = el(e, 'peca', '3', { width: '380px', height: '380px', borderRadius: '50%', background: '#E5433A', fontSize: '310px', lineHeight: '360px', textAlign: 'center', boxShadow: '0 30px 70px rgba(0,0,0,.35)' });
    const w = titulo(e, [['chamadas', q[1] + .04], ['|'], ['perdidas!', q[2] + .04, { cor: AMARELO }]], 1240, 600, 116, 660, { justifyContent: 'center' });
    q.forEach((x, i) => som(x, 'pop', .8 + .15 * i)); som(q[0], 'papel', .8);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 900, y: 520, px: 540, py: 1050, l: 480, ry: 16, rz: -3 }], [F('a2').ate, { l: 540, ry: 4, rz: 0 }]], sv));
      const susto = Math.exp(-3 * Math.max(0, t - q[0])) * (t > q[0] ? 1 : 0);
      lugar(vo, 340, 500 + 5 * Math.sin(t * 2.4) - 60 * susto, { g: 5 + 2 * Math.sin(t * 2.1) + 9 * susto * Math.sin(t * 40), s: 1 + .14 * susto });
      avisos.forEach((a, i) => { const s = salto(t, q[i], 1e9, .42); a.style.opacity = s.o; a.style.visibility = s.o <= .003 ? 'hidden' : 'visible'; a.style.transform = `translateY(${-90 * (1 - Math.min(1, s.o))}px) scale(${s.s})`; });
      const s = salto(t, q[0], 1e9, .5); lugar(tres, 1570, 340, { s: s.s * (1 + .03 * Math.sin(t * 6)), o: s.o, g: -6 }); w.em(t);
    };
  });
  cena('a3', F('a3').de - .1, 'amarelo', 'circulo', .5, (e) => {
    const w = titulo(e, [['Quase nunca', diz('a3', 'quase') - .06], ['|'], ['é defeito!', diz('a3', 'defeito') - .3, { cor: TERRA }]], 120, 90, 160, 1150, { color: NOITE });
    const w2 = titulo(e, [['É só o som', diz('a3', 'so') - .1], ['|'], ['desligado', diz('a3', 'desligado') - .06, { cor: TERRA }]], 120, 500, 160, 1150, { color: NOITE });
    const sinos = ['bell-with-slash', 'bell'].map(n => desenho(e, n, 450)), chave = el(e, 'peca', '<i style="position:absolute;top:24px;width:172px;height:172px;border-radius:50%;background:#fff;box-shadow:0 10px 24px rgba(0,0,0,.3)"></i>', { width: '440px', height: '220px', borderRadius: '110px' }), bola = chave.firstChild;
    const liga = F('a3').ate + .02; som(diz('a3', 'so') - .1, 'pop', .8); som(liga, 'toc', .8); som(liga + .08, 'sino', 1);
    return t => {
      w.em(t); w2.em(t); const s = salto(t, F('a3').de - .2, 1e9, .55), k = io(en(t, liga - .05, liga + .2)), g = 16 * Math.sin((t - liga) * 16) * Math.exp(-1.6 * Math.max(0, t - liga));
      lugar(sinos[0], 1490, 320, { s: s.s, o: s.o * (1 - k), g: 5 * Math.sin(t * 3) }); lugar(sinos[1], 1490, 320, { s: 1 + .12 * Math.sin(Math.PI * k), o: k, g });
      lugar(chave, 1490, 690, { s: s.s, o: s.o }); chave.style.background = `rgb(${[150, 158, 175].map((a, i) => Math.round(mix(a, [15, 154, 99][i], k)))})`; bola.style.left = mix(24, 244, k) + 'px';
    };
  }, { cx: 1490, cy: 330 });
  cena('a4', F('a4').de - .12, 'marinho', 'sobe', .5, (e) => {
    // o teclado do telefone: as quatro teclas são os quatro passos
    const letras = ['&nbsp;', 'ABC', 'DEF', 'GHI'], x = [315, 745, 1175, 1605], q = [diz('a4', 'em') - .05, diz('a4', 'quatro') - .02, diz('a4', 'quatro') + .3, diz('a4', 'passos')];
    const teclas = x.map((_, i) => el(e, 'peca', `<b style="display:block;font-size:220px;line-height:1">${i + 1}</b><small style="font-size:58px;font-weight:700;letter-spacing:.14em;opacity:.8">${letras[i]}</small>`, { width: '350px', height: '350px', borderRadius: '50%', textAlign: 'center', paddingTop: '34px', lineHeight: 1 }));
    const w = titulo(e, [['Vamos', diz('a4', 'vamos') - .05], ['arrumar', diz('a4', 'arrumar') - .05], ['juntos!', diz('a4', 'juntos') - .05, { cor: AMARELO }]], 110, 80, 134, 1700, { justifyContent: 'center' }), tart = desenho(e, 'turtle', 250);
    q.forEach((v, i) => som(v, 'tom' + (i + 1), 1)); som(diz('a4', 'juntos') - .05, 'pop', .7);
    return (t, c) => {
      w.em(t);
      teclas.forEach((b, i) => { const k = sv(en(t, q[i], q[i] + .1)), s = salto(t, c.de + .05 + i * .06, 1e9, .45), p = aparece(t, q[i], q[i] + .45, .1, .3); lugar(b, x[i], 440, { s: s.s * (1 + .1 * p), o: s.o }); const cor = COR[PASSOS[i]][0].match(/\w\w/g).map(h => parseInt(h, 16)); b.style.background = `rgb(${[38, 66, 112].map((a, n) => Math.round(mix(a, cor[n], k)))})`; b.style.boxShadow = `0 24px 60px rgba(0,0,0,.35), 0 0 0 ${12 * k}px rgba(255,255,255,.9)`; });
      const v = diz('a4', 'bem') - .1, s = salto(t, v), k = en(t, v, F('a4').ate + .9); lugar(tart, mix(420, 1150, k), 745 + 6 * Math.sin(t * 9), { s: s.s, o: s.o, g: 3 * Math.sin(t * 9), extra: 'scaleX(-1)' });
    };
  });

  /* ---------- Passo 1: a engrenagem e a linha do som ---------- */
  cena('b1', F('b1').de - .2, 'azul', 'circulo', .5, (e) => {
    const nomes = ['camera', 'envelope', 'musical-note', 'spiral-calendar', null, 'telephone-receiver', 'world-map', 'shopping-cart', 'sun-behind-cloud'], pos = nomes.map((_, i) => [1050 + 330 * (i % 3), 190 + 270 * Math.floor(i / 3)]);
    const p = diz('b1', 'procure') - .1, g0 = diz('b1', 'engrenagem') - .1, n = diz('b1', 'nome') - .15, q = [diz('b1', 'configurar') - .08, diz('b1', 'configuracoes') - .08], qo = diz('b1', 'ou') - .06;
    const w = titulo(e, [['Procure', diz('b1', 'procure') - .05], ['|'], ['a engrenagem', g0, { cor: AMARELO, tam: 122 }]], 90, 340, 170, 830), gs = [];
    const app = (m, lado, i) => aplicativo(e, lado, a => { if (m) img(a, `ic/${m}.svg`, { width: '140px' }); else { a.style.background = '#3C5A99'; gs[i] = engrenagem(a, lado, { sombra: false, bola: 'transparent' }); } });
    const ap = nomes.map(m => app(m, 210, 0)), dois = app(null, 360, 1), nome = ['Configurar', 'Configurações'].map(x => el(e, 'peca', x, { fontSize: '118px', whiteSpace: 'nowrap' })), ou = el(e, 'peca', 'ou', { fontSize: '120px', color: AMARELO });
    ap[4].style.zIndex = 3; const lupa = desenho(e, 'magnifying-glass-tilted-left', 400, { zIndex: 4 }), roda = [[p + .3, 0], [p + .65, 2], [p + 1, 7], [g0 - .05, 4]];
    som(p, 'pop', .8); som(p + .16, 'pop', .6); som(g0, 'sino', .8); som(g0 - .05, 'cresce', .5); som(n, 'sopro', .5); q.forEach(x => som(x, 'pop', 1));
    return t => {
      w.em(t, n - .1); const k = sv(en(t, g0 - .05, g0 + .5)), m = io(en(t, n, n + .55));
      ap.forEach((a, i) => { const s = salto(t, p + .05 * i, 1e9, .4), [x, y] = pos[i]; if (i === 4) lugar(a, mix(mix(x, 1380, k), 500, m), mix(mix(y, 470, k), 400, m), { s: s.s * mix(mix(1, 2.35, mola(en(t, g0 - .05, g0 + .6))), 360 / 210, m), o: s.o }); else lugar(a, x, y, { s: s.s * (1 - .25 * k), o: s.o * (1 - k), g: 3 * Math.sin(t * 2 + i) }); });
      gs[0].girar(t < g0 ? 0 : (t - g0) * 40); gs[1].girar(t * 30);
      const lx = valor(t, roda.map(([em, i]) => [em, pos[i][0]])), ly = valor(t, roda.map(([em, i]) => [em, pos[i][1]])), ls = salto(t, p + .1); lugar(lupa, lx + 62, ly + 66, { s: ls.s, o: ls.o * (1 - sv(en(t, g0 + .1, g0 + .4))) });
      const s2 = salto(t, q[1], 1e9, .5), so = salto(t, qo); lugar(dois, 1400, 400, { s: s2.s, o: s2.o }); lugar(ou, 960, 400, { s: so.s, o: so.o });
      nome.forEach((x, i) => { const s = salto(t, q[i], 1e9, .4); lugar(x, i ? 1400 : 500, 690, { s: s.s, o: s.o }); });
    };
  });
  cena('b2', F('b2').de - .12, 'azul', 'sobe', .5, (e) => {
    const f = new Fone(e); f.camada('home'); const gv = f.camada('gaveta'), luz = new Holofote(f), l = f.camada('lista'), luz2 = new Holofote(f), pg = paginaDoSom(f), m = new Mao(e);
    const ar = diz('b2', 'arraste') - .1, ini = diz('b2', 'baixo') - .35, fim = disse('b2', 'cima') + .25, z = F('b3').de - .1, tq = diz('b3', 'toque') + .42, ab = F('b3').ate + .55;
    const r1 = F('b4').de - .1, r2 = r1 + 1.15, z2 = diz('b4', 'toque') - .35, tq2 = diz('b4', 'vibracao') + .45, ab2 = F('b4').ate + .7, meio = (LINHA_DO_SOM[0] + LINHA_DO_SOM[1]) / 2 - SOBE_A_LISTA;
    const w = titulo(e, [['Não está', diz('b2', 'nao') - .05], ['|'], ['na sua tela?', diz('b2', 'sua') - .05, { cor: AMARELO }]], 1090, 300, 134, 800);
    const w2 = titulo(e, [['Arraste', ar + .02], ['|'], ['de baixo', diz('b2', 'baixo') - .2], ['|'], ['para cima', diz('b2', 'cima') - .2, { cor: AMARELO }]], 1290, 260, 112, 600), sobe = seta(e, { alto: 400 });
    const selo = el(e, 'peca', '1 vez<br>só!', { width: '330px', height: '330px', borderRadius: '50%', background: AMARELO, color: NOITE, fontSize: '104px', lineHeight: '1', textAlign: 'center', display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 24px 60px rgba(0,0,0,.35)' });
    som(diz('b2', 'sua') - .05, 'pop', .8); som(ini, 'arrasta', 1); som(tq, 'toc', 1.1); som(diz('b3', 'uma') - .05, 'pop', .9); som(ab, 'abre', .9); som(r1, 'arrasta', .8); som(tq2, 'toc', 1.1); som(ab2, 'abre', .9);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .2, { x: 780, y: 492, px: 540, py: 1260, l: 352, ry: 24, rx: 5, rz: -4 }], [ar - .1, { l: 398, ry: 4, rx: 0, rz: 0 }], [fim + .05, {}], [fim + .8, { py: 860, y: 480, l: 660, x: 900, ry: 0 }], [z, { l: 690, ry: -3 }],
        [z + 1.05, { x: 940, y: 430, py: 815, l: 1500, ry: 0 }, z], [ab - .1, { l: 1580 }], [ab + .75, { x: 1000, y: 470, py: 900, l: 760 }], [z2, {}], [z2 + .95, { x: 980, y: 440, py: meio, l: 1440 }, z2], [ab2 - .05, { l: 1500 }], [ab2 + .7, { x: 1000, y: 470, py: 900, l: 760 }]]));
      const k = io(en(t, ini + .05, fim)); gv.style.transform = `translateY(${2520 * (1 - k)}px)`;
      l.style.transformOrigin = '540px 800px'; const a = io(en(t, ab, ab + .5)), sb = valor(t, [[r1, 0], [r2, SOBE_A_LISTA]], sv);
      l.style.visibility = a > 0 ? 'visible' : 'hidden'; l.style.opacity = sv(en(a, 0, .35)); l.style.transform = `translateY(${-sb}px) scale(${mix(.12, 1, a)})`; l.style.borderRadius = mix(400, 0, a) + 'px';
      if (t < z + .4) { const [x, y] = f.ponto(560, mix(2330, 700, k)), n = io(en(t, diz('b2', 'dedo') - .5, ini - .05)); m.por(mix(x + 260, x, n), mix(y + 300, y, n), { o: Math.min(sv(en(t, diz('b2', 'dedo') - .5, diz('b2', 'dedo') - .1)), 1 - sv(en(t, fim + .1, fim + .4))), aperto: Math.min(sv(en(t, ini - .15, ini + .05)), 1 - sv(en(t, fim, fim + .2))), tam: 300 }); }
      else if (t < ab + .4) dedoToca(m, f.ponto(560, 830), t, tq, ab, { de: z + .7, larga: 150 });
      else if (t < r2 + .5) { m.ondas(0, 0, 0, 9); const [x, y] = f.ponto(700, mix(1560, 860, sv(en(t, r1, r2)))), n = io(en(t, r1 - .6, r1 - .05)); m.por(mix(x + 260, x, n), mix(y + 420, y, n), { o: Math.min(sv(en(t, r1 - .6, r1 - .3)), 1 - sv(en(t, r2 + .05, r2 + .35))), aperto: Math.min(sv(en(t, r1 - .15, r1)), 1 - sv(en(t, r2, r2 + .15))), tam: 300 }); }
      else dedoToca(m, f.ponto(620, meio + 10), t, tq2, ab2);
      const pulso = .5 + .5 * Math.sin(t * 5); luz.por(438, 688, 642, 975, 46, Math.min(sv(en(t, z + .6, z + 1)), 1 - sv(en(t, ab, ab + .25))), pulso);
      luz2.por(24, LINHA_DO_SOM[0] - SOBE_A_LISTA, 1056, LINHA_DO_SOM[1] - SOBE_A_LISTA, 40, Math.min(sv(en(t, z2 + .25, z2 + .6)), 1 - sv(en(t, ab2, ab2 + .25))), pulso);
      abrePelaDireita(pg, io(en(t, ab2, ab2 + .5)));
      w.em(t, ar - .2); w2.em(t, fim + .35); const u = aparece(t, ar, fim + .3), v = (t * 1.1) % 1; lugar(sobe, 1150, 500 - 110 * v, { o: u * (1 - .55 * v) });
      const s = salto(t, diz('b3', 'uma') - .05, ab); lugar(selo, 1600, 300, { s: s.s, o: s.o, g: -10 + 2 * Math.sin(t * 6) });
    };
  });

  /* ---------- Passo 2: Volume do toque ---------- */
  cena('c1', F('c1').de - .2, 'verde', 'circulo', .5, (e) => {
    const f = new Fone(e), pg = paginaDoSom(f), luz = new Holofote(f), n = diz('c1', 'dois') + .7, pp = diz('c1', 'procure') - .1, pt = diz('c1', 'volume') - .1;
    const b = bilhete(e, 'Volume<br>do toque', 170); som(n, 'sopro', .5); som(pp, 'papel', 1); som(pt, 'pop', 1); pg.regua(0);
    return t => {
      f.camera(camera(t, [[n - .1, { x: 1370, y: 2150, px: 540, py: 1000, l: 700, ry: 14, rx: 8 }], [n + .8, { y: 480, ry: 0, rx: 0 }], [F('c1').ate + .8, { l: 740 }]]));
      const w = salto(t, pt, 1e9, .45); b.lastElementChild.style.opacity = w.o; b.lastElementChild.style.transform = `scale(${w.s})`;
      const s = salto(t, pp, 1e9, .5); lugar(b, 480, 520, { s: s.s, o: s.o, g: -5 + 1.6 * Math.sin(t * 2.6) });
      luz.por(...TOQUE.linha, 44, sv(en(t, diz('c1', 'toque') + .1, diz('c1', 'toque') + .45)), .5 + .5 * Math.sin(t * 5));
    };
  });
  cena('c2', F('c2').de - .12, 'verde', 'chicote', .5, (e) => {
    const li = diz('c2', 'liga') - .05, tr = disse('c2', 'liga') - .06, o = ondas(e, 420), tel = desenho(e, 'telephone', 560);
    const w = titulo(e, [['É o som', diz('c2', 'e') - .05], ['|'], ['de quando', diz('c2', 'quando') - .2, { tam: 112 }], ['|'], ['alguém', diz('c2', 'alguem') - .05, { tam: 112 }], ['|'], ['liga!', li, { cor: AMARELO, tam: 210 }]], 130, 196, 140, 860);
    som(li, 'pop', .8); som(tr, 'trim', 1);
    return (t, c) => { w.em(t); const s = salto(t, c.de + .1, 1e9, .5), k = t > tr ? Math.max(.35, Math.exp(-.7 * (t - tr))) : 0; lugar(tel, 1390, 480 - 14 * k * Math.abs(Math.sin(t * 30)), { s: s.s, o: s.o, g: 5 * k * Math.sin(t * 46) }); lugar(o, 1390, 440, { o: 1 }); o.bate(t - tr, k > 0 ? 1 : 0); };
  });
  cena('c3', F('c3').de - .12, 'verde', 'sobe', .5, (e) => {
    const f = new Fone(e), pg = paginaDoSom(f), luz = new Holofote(f, { escuro: .66 }), m = new Mao(e), [x1, y1, x2, y2] = TOQUE.linha;
    const mudo = desenho(e, 'bell-with-slash', 330), sino = desenho(e, 'bell', 380), o = ondas(e, 330), certo = desenho(e, 'check-mark-button', 180), notas = [0, 1, 2, 3, 4].map(() => desenho(e, 'musical-note', 130, { filter: 'brightness(0) invert(1)' }));
    const b0 = diz('c3', 'bolinha') - .15, md = diz('c3', 'mudo') - .1, a0 = diz('c4', 'arraste') + .25, a1 = disse('c4', 'fim') + .35, tr = diz('c5', 'toca') - .05;
    const alvo = el(f.por_cima, '', '', { position: 'absolute', width: '150px', height: '150px', borderRadius: '50%', border: '14px solid #E5433A' });
    const w = etiqueta(e, 'Mudo!', 170, { background: AMARELO }), w2 = etiqueta(e, 'Até o fim!', 150, { background: AMARELO });
    som(b0, 'pop', .8); som(md, 'apaga', .9); som(a0, 'cresce', .7); som(a0 + .1, 'arrasta', 1); som(a1, 'toc', .8); som(a1 + .45, 'sino', 1); som(tr, 'trim', .55); som(F('c5').ate + .05, 'trim', .9);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 960, y: 400, px: 540, py: (y1 + y2) / 2, l: 1300 }], [md, { l: 1420 }], [F('c4').ate + 2, { l: 1480 }], [tr - .1, {}], [tr + .5, { x: 1010, y: 560, l: 900, py: 1000 }]]));
      const k = valor(t, [[a0, 0], [a1, 1]], sv), aperta = Math.min(sv(en(t, a0 - .2, a0)), 1 - sv(en(t, a1 + .1, a1 + .35))); pg.regua(k, aperta);
      const bx = mix(TOQUE.x1, TOQUE.x2, k), [gx, gy] = f.ponto(bx, TOQUE.y), chega = io(en(t, a0 - .85, a0 - .1)), larga = 150 * io(en(t, a1 + .5, a1 + 1));
      m.por(mix(gx + 320, gx, chega) + larga, mix(gy + 420, gy, chega) + larga, { o: Math.min(sv(en(t, a0 - .85, a0 - .5)), 1 - sv(en(t, a1 + 1.2, a1 + 1.5))), aperto: aperta, tam: 330 });
      luz.por(x1, y1, x2, y2, 44, sv(en(t, c.de, c.de + .4)) * (1 - sv(en(t, tr - .2, tr + .1))), 0);
      const p = .5 + .5 * Math.sin(t * 6), oa = Math.min(sv(en(t, b0, b0 + .2)), 1 - sv(en(t, a0 - .1, a0 + .1))); Object.assign(alvo.style, { left: TOQUE.x1 - 75 + 'px', top: TOQUE.y - 75 + 'px', opacity: oa, visibility: oa <= .003 ? 'hidden' : 'visible', transform: `scale(${1 + .16 * p})` });
      const s = salto(t, md, F('c4').de + .1); lugar(mudo, 690, 730, { s: s.s, o: s.o, g: 6 * Math.sin(t * 4) }); lugar(w, 1170, 730, { s: s.s, o: s.o, g: -2 }); const u = salto(t, diz('c4', 'fim') - .2, tr - .15); lugar(w2, 900, 730, { s: u.s, o: u.o, g: -2 }); const v = salto(t, a1 + .45, tr - .15, .45); lugar(certo, 1440, 730, { s: v.s, o: v.o });
      // a amostra do toque: o sino balança, e as notas sobem
      const q = salto(t, tr - .05, 1e9, .5), forca = t > tr ? .45 + .55 * Math.abs(Math.sin((t - tr) * 2.2)) : 0; lugar(sino, 1640, 420, { s: q.s, o: q.o, g: 16 * forca * Math.sin(t * 17) }); lugar(o, 1640, 420, { o: q.o }); o.bate(t - tr, forca);
      notas.forEach((x, i) => { const d = t - tr - .1 - i * .32, n = en(d, 0, 1.7); lugar(x, [300, 420, 240, 480, 340][i] + 40 * Math.sin(d * 4 + i), 780 - 560 * n, { s: mix(.5, 1.1, sai(n)), o: d > 0 ? Math.min(1, d * 5) * (1 - sv(en(n, .6, 1))) : 0, g: 14 * Math.sin(d * 5 + i) }); });
    };
  });
  cena('c6', F('c6').de - .12, 'verde', 'chicote', .5, (e) => {
    // no Samsung, as réguas ficam uma página adiante: a linha Volume, e dentro dela o Toque
    const cartao = (h, css) => el(e, 'peca', h, { width: '780px', height: '640px', borderRadius: '60px', background: '#F5F6FA', color: NOITE, boxShadow: '0 34px 80px rgba(0,0,0,.3)', padding: '44px 54px', ...css }), v = diz('c6', 'volume') - .1, tq = v + .55, ab = v + .85;
    const a = cartao(`<div style="font-size:72px;margin-bottom:26px">Sons e vibração</div>${[0, 1, 2].map(i => i === 1 ? '<div class="alvo" style="display:flex;align-items:center;gap:36px;height:170px;margin:14px -24px;padding:0 24px;border-radius:44px">' + icone('som', 96, '#0F9A63') + '<span style="font-size:112px">Volume</span></div>' : `<div style="display:flex;gap:36px;align-items:center;height:120px"><i style="width:80px;height:80px;border-radius:50%;background:#D9DCE6"></i>${linhaLisa([430, 0, 520][i])}</div>`).join('')}`);
    const regua = (nome, k, forte) => `<div style="height:${forte ? 230 : 130}px;padding-top:10px"><div style="font-size:${forte ? 96 : 0}px;line-height:1.1">${nome}</div>${forte ? '' : linhaLisa(260, 30)}<div class="${forte ? 'r' : ''}" style="position:relative;height:16px;border-radius:8px;background:#C9CEDA;margin-top:${forte ? 44 : 34}px"><i style="position:absolute;left:0;top:0;height:16px;width:${k * 100}%;border-radius:8px;background:${forte ? '#0F9A63' : '#A9B1C2'}"></i><b style="position:absolute;left:${k * 100}%;top:-24px;width:64px;height:64px;margin-left:-32px;border-radius:50%;background:${forte ? '#0F9A63' : '#A9B1C2'}"></b></div></div>`;
    const d = cartao(`<div style="font-size:72px;margin-bottom:26px">Volume</div>${regua('Toque', .02, true)}${regua('', .5)}${regua('', .7)}`), marca = etiqueta(e, 'Samsung', 96), m = new Mao(e), st = seta(e, { alto: 210 });
    const alvo = a.querySelector('.alvo'), r = d.querySelector('.r'), [cheio, bola] = r.children; som(diz('c6', 'samsung') - .1, 'pop', .9); som(tq, 'toc', 1); som(ab, 'abre', .9); som(ab + .75, 'sino', .7);
    return (t, c) => {
      const s = salto(t, c.de + .02, 1e9, .45), q = salto(t, ab, 1e9, .5), n = salto(t, diz('c6', 'samsung') - .1), k = valor(t, [[ab + .3, .02], [ab + .85, 1]], io), z = io(en(t, ab - .1, ab + .4));
      lugar(a, mix(960, 480, z), 530, { s: s.s, o: s.o, g: -1.5 }); lugar(d, 1440, 530, { s: q.s, o: q.o, g: 1.5 }); lugar(marca, 960, 130, { s: n.s, o: n.o }); lugar(st, 960, 530, { s: q.s, o: q.o, g: 90 });
      alvo.style.background = `rgba(255,212,59,${sv(en(t, v, v + .25))})`; cheio.style.width = k * 100 + '%'; bola.style.left = k * 100 + '%';
      dedoToca(m, [mix(960, 480, z) + 270, 590], t, tq, ab + .1, { de: v - .35, tam: 300 });
    };
  });
  cena('c7', F('c7').de - .12, 'teal', 'sobe', .5, (e) => {
    const f = new Fone(e); f.desenho('video', `<div style="width:1080px;height:2520px;background:linear-gradient(165deg,#0E2A44,#0A1626)"><div style="position:absolute;left:0;top:640px;width:1080px;height:620px;background:linear-gradient(135deg,#FF9A5A,#E23D7B 60%,#7C4DFF);display:flex;align-items:center;justify-content:center"><i style="width:300px;height:300px;border-radius:50%;background:rgba(255,255,255,.92);display:flex;align-items:center;justify-content:center">${icone('tocar', 210, '#E23D7B')}</i></div></div>`); f.botao.style.display = 'none'; const m = new Mao(e), tecla = [620, 960].map(y => el(f.raiz, '', '', { position: 'absolute', right: '-78px', top: y + 'px', width: '60px', height: '300px', borderRadius: '24px', background: AMARELO, zIndex: -1 }));
    const barra = (n, ic) => { const x = el(e, 'peca', `<img src="ic/${ic}.svg" style="width:170px"><span style="flex:1"><b style="display:block;font-size:96px;line-height:1.1">${n}</b><i style="display:flex;gap:14px;margin-top:14px">${[...Array(7)].map(() => '<u style="flex:1;height:54px;border-radius:14px;background:rgba(255,255,255,.22)"></u>').join('')}</i></span>`, { width: '800px', height: '270px', borderRadius: '56px', background: 'rgba(5,40,44,.45)', display: 'flex', alignItems: 'center', gap: '36px', padding: '0 44px' }); x.passos = [...x.querySelectorAll('u')]; return x; };
    const v = barra('Vídeos', 'television'), l = barra('Ligações', 'bell-with-slash'), a0 = diz('c7', 'sempre') - .1, a1 = diz('c7', 'videos') + .1, toques = [0, 1, 2, 3, 4].map(i => mix(a0, a1, i / 4)), so = diz('c7', 'so') - .05, x = el(e, 'peca', '', {});
    toques.forEach(q => som(q, 'botao', .8)); som(so, 'pop', .8);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 350, y: 510, px: 640, py: 960, l: 620, ry: 14 }], [F('c7').ate, { l: 670, ry: 4 }]], sv)); f.apagar(0);
      const n = toques.filter(q => t >= q).length, prox = toques.find(q => t < q + .16) || toques[4], p = aperto(t, prox); tecla[0].style.transform = `translateX(${-26 * p}px)`;
      const [gx, gy] = f.ponto(1080 + 78 - 26 * p, 780); m.por(gx + 8, gy + 24, { o: sv(en(t, c.de + .2, c.de + .5)), aperto: p, tam: 300, giro: -96 });
      const s = salto(t, c.de + .15, 1e9, .45), q = salto(t, c.de + .3, 1e9, .45); lugar(v, 1470, 350, { s: s.s * (1 + .04 * aparece(t, so, so + .9, .2, .5)), o: s.o }); lugar(l, 1470, 680, { s: q.s, o: q.o * mix(1, .72, sv(en(t, so, so + .3))) });
      v.passos.forEach((u, i) => { u.style.background = i < 2 + n ? AMARELO : 'rgba(255,255,255,.22)'; }); l.passos.forEach((u, i) => { u.style.background = i < 1 ? '#FF7A6B' : 'rgba(255,255,255,.22)'; });
    };
  });

  /* ---------- Passo 3: o painel do alto da tela ---------- */
  cena('d1', F('d1').de - .2, 'roxo', 'circulo', .5, (e) => {
    const f = new Fone(e); f.camada('home'); const escuro = el(f.tela, '', '', { position: 'absolute', inset: 0, background: '#0A1220' }), p = painel(f), m = new Mao(e);
    const n = diz('d1', 'tres') + .65, ini = diz('d1', 'alto') - .1, fim = disse('d1', 'baixo') + .35;
    const w = titulo(e, [['Do alto', diz('d1', 'alto') - .1], ['|'], ['da tela', diz('d1', 'tela') - .06], ['|'], ['para baixo', diz('d1', 'baixo') - .25, { cor: AMARELO }]], 1290, 220, 104, 600), d = seta(e, { alto: 360 }), de_novo = etiqueta(e, 'Não achou?<br>Arraste de novo!', 68, { textAlign: 'center', lineHeight: 1.15, padding: '14px 40px 22px' });
    som(n, 'sopro', .5); som(ini, 'arrasta', 1); som(fim - .1, 'abre', .7); som(F('d1').ate + .5, 'pop', .8);
    return t => {
      f.camera(camera(t, [[n - .1, { x: 830, y: 2250, px: 540, py: 900, l: 560, rx: 10 }], [n + .7, { y: 490, rx: 0 }], [fim + .3, { l: 580 }], [fim + 1.1, { l: 690, py: 700, y: 490, x: 880 }], [F('d1').ate + 2.1, { l: 715 }]]));
      const k = io(en(t, ini + .05, fim)); p.desce(k); escuro.style.opacity = .55 * k;
      const [x, y] = f.ponto(560, mix(40, 1290, k)), c = io(en(t, ini - .7, ini - .05)); m.por(mix(x + 240, x, c), mix(y + 340, y, c), { o: Math.min(sv(en(t, ini - .7, ini - .35)), 1 - sv(en(t, fim + .1, fim + .4))), aperto: Math.min(sv(en(t, ini - .15, ini + .05)), 1 - sv(en(t, fim, fim + .2))), tam: 300 });
      w.em(t); const u = aparece(t, diz('d1', 'arraste') - .05, fim + .5), v = (t * 1.1) % 1; lugar(d, 1172, 330 + 110 * v, { s: .82, o: u * (1 - .55 * v), g: 180 }); const z = salto(t, F('d1').ate + .5); lugar(de_novo, 1575, 700, { s: z.s, o: z.o, g: -2 });
    };
  });
  cena('d2', F('d2').de - .12, 'roxo', 'chicote', .5, (e) => {
    const q = [diz('d2', 'circulo') - .15, diz('d2', 'tracinho') - .1], fundo = el(e, 'peca', '', { width: '720px', height: '720px', borderRadius: '150px', background: '#fff', boxShadow: '0 34px 80px rgba(0,0,0,.3)', display: 'flex', alignItems: 'center', justifyContent: 'center' });
    const w = titulo(e, [['Procure', diz('d2', 'procure') - .05], ['|'], ['este', diz('d2', 'este') - .05], ['|'], ['desenho', diz('d2', 'desenho') - .05, { cor: AMARELO }]], 130, 220, 170, 850), w2 = titulo(e, [['Um círculo', q[0]], ['|'], ['com um', q[1] - .25, { tam: 110 }], ['|'], ['tracinho', q[1], { cor: AMARELO }]], 130, 240, 158, 900);
    som(diz('d2', 'desenho') - .05, 'pop', .7); som(q[0], 'risca', 1.2); som(q[1], 'risca', 1); som(q[1] + .25, 'sino', .7);
    return (t, c) => {
      const s = salto(t, c.de, 1e9, .5), a = io(en(t, q[0], q[0] + .75)), b = sai(en(t, q[1], q[1] + .3)), p = t > q[1] + .3 ? .03 * Math.sin((t - q[1] - .3) * 6) : 0;
      lugar(fundo, 1400, 450, { s: s.s * (1 + p), o: s.o }); fundo.innerHTML = `<svg viewBox="0 0 24 24" width="600" height="600">${t < q[0] ? tracinho('#DAD3F2') : tracinho('#4420B8', a, b)}</svg>`; w.em(t, q[0] - .1); w2.em(t);
    };
  });
  cena('d3', F('d3').de - .12, 'roxo', 'sobe', .5, (e) => {
    const b = botaoDoPainel(e, 'nao perturbe', 'Não perturbe', 1200, 370); Object.assign(b.style, { position: 'absolute', left: 0, top: 0, fontSize: '132px', gap: '46px', padding: '0 66px', boxShadow: '0 34px 80px rgba(0,0,0,.3)' });
    const ac = diz('d3', 'aceso') - .08, md = diz('d3', 'mudo') - .1, chip = etiqueta(e, 'Aceso', 100, { background: AMARELO }), sam = etiqueta(e, 'No Samsung: Não perturbar', 66), sinos = ['bell', 'bell-with-slash'].map(x => desenho(e, x, 280));
    som(ac, 'acende', .9); som(md, 'apaga', 1); som(F('d3').de + .3, 'pop', .6);
    return (t, c) => {
      const s = salto(t, c.de + .02, 1e9, .5), k = sv(en(t, ac, ac + .18)), q = salto(t, ac), z = salto(t, F('d3').de + .3), m = sv(en(t, md, md + .12)), n = salto(t, ac - .1), fora = Math.exp(-3 * Math.max(0, t - md));
      b.pinta(k); lugar(b, 1060, 400, { s: s.s * (1 + .05 * aparece(t, ac, ac + .5, .1, .35)), o: s.o }); lugar(chip, 1590, 210, { s: q.s, o: q.o, g: 7 }); lugar(sam, 640, 740, { s: z.s, o: z.o, g: -2 });
      lugar(sinos[0], 1440, 745, { s: n.s, o: n.o * (1 - m), g: 14 * Math.sin(t * 16) }); lugar(sinos[1], 1440, 745, { s: 1 + .25 * fora * m, o: m, g: 8 * fora * Math.sin(t * 40) });
    };
  });
  cena('d4', F('d4').de - .12, 'roxo', 'perto', .5, (e) => {
    const f = new Fone(e); f.camada('home'); el(f.tela, '', '', { position: 'absolute', inset: 0, background: '#0A1220', opacity: .55 }); const p = painel(f), luz = new Holofote(f, { escuro: .45, borda: 11 }), m = new Mao(e), [x1, y1, x2, y2] = lugarNoPainel('nao perturbe'); p.desce(1);
    const tq = diz('d4', 'toque') + .4, off = tq + .1, ok = desenho(e, 'check-mark-button', 250), chip = etiqueta(e, 'Apagado', 130, { background: '#fff' }); som(diz('d4', 'aceso') - .1, 'acende', .6); som(tq, 'toc', 1.1); som(off + .02, 'apaga', .8); som(F('d4').ate + .35, 'sino', .9);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 960, y: 480, px: 540, py: 720, l: 860 }], [diz('d4', 'aceso') + .5, { x: 960, y: 420, px: 330, py: (y1 + y2) / 2, l: 1640 }], [F('d4').ate + 2.2, { l: 1720 }]]));
      const k = 1 - sv(en(t, off, off + .16)); p.pinta('nao perturbe', k); luz.escuro = mix(.5, .8, sv(en(t, off, off + .4))); luz.por(x1 - 14, y1 - 14, x2 + 14, y2 + 14, 90, sv(en(t, c.de + .3, c.de + .7)), .3 + .3 * Math.sin(t * 5));
      dedoToca(m, f.ponto((x1 + x2) / 2 + 60, (y1 + y2) / 2 + 30), t, tq, F('d4').ate + 1.1, { larga: 190 });
      const z = F('d4').ate + .35, s = salto(t, z, 1e9, .45); lugar(chip, 880, 745, { s: s.s, o: s.o, g: -2 }); lugar(ok, 1390, 745, { s: s.s, o: s.o });
    };
  });
  cena('d5', F('d5').de - .12, 'roxo', 'chicote', .5, (e) => {
    const cartao = nome => el(e, 'peca', icone(nome, 330, '#fff') + '<span style="font-size:88px;margin-top:20px">Não perturbe</span>', { width: '660px', height: '580px', borderRadius: '110px', background: 'rgb(47,93,170)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', boxShadow: '0 34px 80px rgba(0,0,0,.35)', border: '8px solid rgba(255,255,255,.28)' });
    const a = cartao('nao perturbe'), b = cartao('lua'), igual = el(e, 'peca', '=', { fontSize: '330px', color: AMARELO, textShadow: '0 10px 40px rgba(0,0,0,.35)' }), l = diz('d5', 'lua') - .12; som(F('d5').de, 'pop', .6); som(l, 'pop', 1); som(l + .1, 'sino', .7);
    return (t, c) => { const s = salto(t, c.de + .02), q = salto(t, l, 1e9, .5), k = io(en(t, l - .45, l + .05)); lugar(a, mix(960, 480, k), 480, { s: s.s, o: s.o, g: -2 }); lugar(b, 1440, 480, { s: q.s * (1 + .02 * Math.sin(t * 5)), o: q.o, g: 2 }); lugar(igual, 960, 440, { s: q.s, o: q.o }); };
  });
  cena('d6', F('d6').de - .12, 'azul', 'sobe', .5, (e) => {
    const f = new Fone(e, { brilho: false }); f.desenho('bloq', BLOQUEIO); const lig = f.desenho('lig', ligacao(...FAMILIA[0])), b = botaoDoPainel(e, 'aviao', 'Modo avião', 810, 300); Object.assign(b.style, { position: 'absolute', left: 0, top: 0, fontSize: '106px', gap: '34px', padding: '0 48px', boxShadow: '0 34px 80px rgba(0,0,0,.3)' });
    const bolha = el(e, 'peca', '', { width: '740px', height: '740px', borderRadius: '50%', border: '12px solid rgba(255,255,255,.75)', background: 'rgba(170,205,255,.20)' }), ac = diz('d6', 'aceso') - .08, chip = etiqueta(e, 'Aceso', 90, { background: AMARELO }), q = [diz('d6', 'nenhuma') - .1, diz('d6', 'ligacao') - .1, diz('d6', 'chega') - .15], off = F('d6').ate + .2, ult = off + .55;
    const bola = () => el(e, 'peca', icone('fone', 110, '#fff'), { width: '190px', height: '190px', borderRadius: '50%', background: '#22B35E', display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 18px 40px rgba(0,0,0,.35)' }), ligs = q.map(bola), boa = bola(), aviao = desenho(e, 'airplane', 330), certo = etiqueta(e, 'Deixe apagado!', 100), m = new Mao(e);
    som(diz('d6', 'aviaozinho') - .1, 'sopro', 1); som(ac, 'acende', .8); q.forEach(x => som(x + .3, 'pop', 1)); som(off, 'toc', .9); som(off + .1, 'apaga', .7); som(ult + .4, 'trim', .8);
    return (t, c) => {
      const chegou = t >= ult + .38, treme = chegou ? 2.2 * Math.sin(t * 55) : 0; f.camera(camera(t, [[c.de - .3, { x: 1290, y: 520, px: 540, py: 1130, l: 320, ry: -14, rz: 3 }], [F('d6').ate, { l: 340, ry: -4, rz: 0 }]], sv)); f.raiz.style.transform += ` rotate(${treme}deg)`; lig.style.visibility = chegou ? 'visible' : 'hidden';
      const s = salto(t, c.de + .05, 1e9, .5), k = Math.min(sv(en(t, ac, ac + .18)), 1 - sv(en(t, off + .08, off + .25))); b.pinta(k); lugar(b, 465, 420, { s: s.s * (1 + .05 * aparece(t, ac, ac + .5, .1, .35)), o: s.o });
      const n = salto(t, ac, off + .05); lugar(chip, 780, 250, { s: n.s, o: n.o, g: 7 }); const z = salto(t, off + .15); lugar(certo, 465, 700, { s: z.s, o: z.o, g: -2 }); dedoToca(m, [600, 440], t, off, off + .34, { de: off - .5, tam: 300 });
      const bk = salto(t, ac + .05, off + .1, .5); lugar(bolha, 1290, 470, { s: bk.s * (1 + .012 * Math.sin(t * 9)), o: bk.o });
      const v = en(t, diz('d6', 'veja') - .1, diz('d6', 'aviaozinho') + 1.1); lugar(aviao, mix(-250, 2200, v), 760 - 520 * v, { o: v > 0 && v < 1 ? 1 : 0, g: 14 });
      // cada ligação bate na bolha, volta e cai; a última, com o avião apagado, chega ao celular
      ligs.forEach((x, i) => { const bate = q[i] + .3, a = en(t, q[i] - .15, bate), d = Math.max(0, t - bate), alto = [300, 420, 560][i], bx = 1290 + [345, 372, 360][i] + 80; lugar(x, t < bate ? mix(bx + 420, bx, a * a) : bx + 230 * d, t < bate ? alto : alto - 260 * d + 1500 * d * d, { o: a > 0 ? 1 : 0, g: 260 * d }); });
      const u = en(t, ult - .1, ult + .4); lugar(boa, mix(2060, 1330, io(u)), 470, { o: u > 0 ? 1 - sv(en(u, .85, 1)) : 0, s: mix(1, .7, sv(en(u, .7, 1))) });
    };
  });

  /* ---------- Passo 4: o teste ---------- */
  cena('e1', F('e1').de - .2, 'laranja', 'circulo', .5, (e) => {
    const f = new Fone(e, { brilho: false }); f.desenho('lig', ligacao(...FAMILIA[0])); const o = ondas(e, 420), n = diz('e1', 'quatro') + 1.05, tt = diz('e1', 'teste') - .1, pe = diz('e1', 'peca') - .1, li = diz('e1', 'ligar') - .1, tr = F('e1').ate + .12;
    const vo = desenho(e, AVO, 380), filha = desenho(e, FAMILIA[0][1], 380), w = titulo(e, [['O', tt], ['teste!', tt + .06, { cor: AMARELO }]], 520, 210, 196, 890, { justifyContent: 'center' });
    const fala = (x) => el(e, 'cartao', x, { fontSize: '92px', padding: '18px 54px 30px', borderRadius: '60px' }), f1 = fala('Me liga?'), f2 = fala('Já vai!'), fios = [0, 1, 2, 3, 4].map(() => el(e, 'peca', icone('fone', 60, '#22B35E'), { width: '100px', height: '100px', borderRadius: '50%', background: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center' }));
    som(n, 'sopro', .5); som(tt, 'pop', .8); som(pe, 'pop', .8); som(li, 'pop', .7); som(tr, 'trim', 1.05); som(tr + 1.0, 'trim', .9);
    return t => {
      const s1 = salto(t, n), s2 = salto(t, n + .12), toca = t > tr ? 1 : 0, treme = toca * 3 * Math.sin(t * 55);
      lugar(vo, 330, 590 + 5 * Math.sin(t * 2.4) - 20 * toca * Math.abs(Math.sin(t * 8)), { s: s1.s, o: s1.o, g: 4 }); lugar(filha, 1600, 590 + 5 * Math.sin(t * 2.2 + 1), { s: s2.s, o: s2.o, g: -4 });
      f.camera(camera(t, [[pe - .2, { x: 960, y: 1900, px: 540, py: 1130, l: 330 }], [pe + .5, { y: 640 }], [tr - .05, {}], [tr + .3, { l: 390, y: 610, rz: 0 }]])); f.raiz.style.transform += ` rotate(${treme}deg)`; f.apagar(1 - toca); lugar(o, 960, 420, { o: toca }); o.bate(t - tr, toca);
      w.em(t, pe + .1); const a = salto(t, pe, li + .2), b = salto(t, li, tr); lugar(f1, 480, 300, { s: a.s, o: a.o, g: -4 }); lugar(f2, 1500, 300, { s: b.s, o: b.o, g: 4 });
      fios.forEach((x, i) => { const k = en(t, li + .25 + i * .22, li + .95 + i * .22); lugar(x, mix(1480, 1090, k), 560 - 90 * Math.sin(Math.PI * k), { o: k > 0 && k < 1 ? 1 : 0, s: mix(.7, 1, k) }); });
    };
  });
  cena('e2', F('e2').de - .12, 'amarelo', 'circulo', .5, (e) => {
    const a = diz('e2', 'que') - .1, chuva = papelPicado(e, a, 80), sino = desenho(e, 'bell', 380), dan = desenho(e, 'woman-dancing-medium-light-skin-tone', 470), o = ondas(e, 250, '#E07B00');
    const w = titulo(e, [['Tocou?', diz('e2', 'tocou') - .06]], 160, 250, 230, 1600, { color: NOITE, justifyContent: 'center' }), w2 = titulo(e, [['Que', a], ['beleza!', diz('e2', 'beleza') - .06, { cor: TERRA }]], 160, 640, 230, 1600, { color: NOITE, justifyContent: 'center' }); som(a, 'festa', 1);
    return (t, c) => { w.em(t); w2.em(t); const s = salto(t, c.de, 1e9, .5), q = salto(t, a, 1e9, .5); lugar(o, 290, 420, { o: s.o }); o.bate(t, .9); lugar(sino, 290, 420, { s: s.s, o: s.o, g: 15 * Math.sin(t * 15) }); lugar(dan, 1610, 410 - 26 * Math.abs(Math.sin(t * 7)), { s: q.s, o: q.o, g: 5 * Math.sin(t * 7) }); chuva(t); };
  });
  cena('e3', F('e3').de - .12, 'laranja', 'chicote', .5, (e) => {
    const f = new Fone(e); f.camada('home'); const lig = f.desenho('lig', ligacao(...FAMILIA[0])), gira = el(e, 'peca', '<svg viewBox="-50 -50 100 100" width="190">' + [...Array(8)].map((_, i) => `<circle r="7" cx="${36 * Math.cos(i * Math.PI / 4)}" cy="${36 * Math.sin(i * Math.PI / 4)}" fill="#fff" opacity="${.15 + .12 * i}"/>`).join('') + '</svg>', { lineHeight: 0 });
    const q = [diz('e3', 'desligue') - .1, diz('e3', 'ligue') - .1, diz('e3', 'tente') - .1], w = titulo(e, [['Não', diz('e3', 'nao') - .05], ['|'], ['tocou?', diz('e3', 'tocou') - .05, { cor: AMARELO }]], 1030, 260, 230, 830);
    const linhas = [['desligar', '#D63A2F', 'Desligue'], ['desligar', '#12A56B', 'Ligue de novo'], ['fone', '#2A74F0', 'Tente outra vez']].map(([i, cor, x]) => el(e, 'cartao', `<i style="flex:none;width:170px;height:170px;border-radius:50%;background:${cor};display:flex;align-items:center;justify-content:center">${icone(i, 112, '#fff')}</i><span>${x}</span>`, { width: '980px', height: '218px', borderRadius: '109px', justifyContent: 'flex-start', gap: '36px', padding: '0 30px 0 24px', fontSize: '94px' }));
    const off = q[0] + .35, on = q[1] + .3, casa = on + .75; som(diz('e3', 'tocou') - .05, 'pop', .7); som(q[0], 'pop', .9); som(off, 'apaga', 1); som(q[1], 'pop', .9); som(on, 'acende', .8); som(q[2], 'pop', .9); som(F('e3').ate - .04, 'trim', .7);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 520, y: 640, px: 540, py: 1130, l: 480, ry: 16, rz: -2 }], [F('e3').ate, { l: 510, ry: 5, rz: 0 }]], sv)); w.em(t, q[0] - .1);
      const tem = t >= q[2] + .5; lig.style.visibility = tem ? 'visible' : 'hidden'; f.apagar(t < off ? 0 : t < casa ? apagando(t, off) : 1 - sv(en(t, casa, casa + .3))); if (tem) f.raiz.style.transform += ` rotate(${2 * Math.sin(t * 55)}deg)`;
      const [x, y] = f.ponto(540, 1100); lugar(gira, x, y, { o: Math.min(sv(en(t, on, on + .15)), 1 - sv(en(t, casa - .1, casa + .1))), g: t * 300 });
      linhas.forEach((l, i) => { const s = salto(t, q[i], 1e9, .45); lugar(l, 1340, 250 + 250 * i, { s: s.s * (1 + .03 * aparece(t, q[i], q[i] + .9, .2, .5)), o: s.o }); });
    };
  });
  cena('e4', F('e4').de - .12, 'teal', 'sobe', .5, (e) => {
    el(e, 'peca', '', { left: 0, top: '736px', width: '1920px', height: '400px', background: 'linear-gradient(#E0A974,#B87A47)', borderTop: '16px solid #F2C596' });
    const f = new Fone(e, { brilho: false }), v = new Fone(e, { brilho: false }); f.desenho('bloq', BLOQUEIO); v.desenho('costas', COSTAS); v.botao.style.display = 'none';
    const mo = diz('e4', 'motorola') - .15, vi = diz('e4', 'virar') - .1, ti = diz('e4', 'tirar') - .1, volta = F('e4').ate + .1, chip = etiqueta(e, 'Motorola', 100), sinos = ['bell', 'bell-with-slash'].map(x => desenho(e, x, 300)), certo = desenho(e, 'check-mark-button', 190);
    const w = titulo(e, [['Tela', diz('e4', 'tela') - .05], ['sempre', diz('e4', 'sempre') - .05], ['|'], ['para cima!', diz('e4', 'cima') - .2, { cor: AMARELO, tam: 190 }]], 110, 210, 150, 1000), w2 = titulo(e, [['Virado', vi], ['|'], ['para baixo,', diz('e4', 'baixo') - .15], ['|'], ['pode ficar mudo', ti, { cor: AMARELO, tam: 120 }]], 110, 220, 150, 1050);
    som(diz('e4', 'cima') - .2, 'pop', .8); som(mo, 'pop', .9); som(vi, 'sopro', .9); som(vi + .5, 'toc', 1); som(ti, 'apaga', 1); som(volta, 'sopro', .8); som(volta + .45, 'sino', .8);
    return (t, c) => {
      const g = valor(t, [[vi, 0], [vi + .6, 180], [volta, 180], [volta + .5, 360]], io), n = ((g + 90) % 360) - 90, lado = { x: 1390, y: 500, px: 540, py: 1260, l: 350 + 26 * Math.sin(Math.PI * (g % 180) / 180), rx: 8 };
      f.camera({ ...lado, ry: n > 90 ? 0 : n }); f.raiz.style.visibility = n > 90 ? 'hidden' : 'visible'; v.camera({ ...lado, ry: n - 180 }); v.raiz.style.visibility = n > 90 ? 'visible' : 'hidden'; v.tela.style.visibility = v.raiz.style.visibility;
      w.em(t, mo - .1); w2.em(t, volta); const s = salto(t, mo, vi - .05); lugar(chip, 470, 430, { s: s.s * 1.25, o: s.o, g: -3 });
      const k = t >= ti && t < volta + .3 ? 1 : 0, b = salto(t, c.de + .2, 1e9, .45), fora = Math.exp(-3 * Math.max(0, t - ti)); lugar(sinos[0], 1715, 250, { s: b.s, o: b.o * (1 - k), g: 13 * Math.sin(t * 14) }); lugar(sinos[1], 1715, 250, { s: 1 + .2 * fora, o: k });
      const q = salto(t, diz('e4', 'cima') + .1, vi - .1), q2 = salto(t, volta + .4); lugar(certo, 1195, 640, { s: Math.max(q.s * q.o, q2.s * q2.o), o: Math.max(q.o, q2.o) });
    };
  });

  /* ---------- O resumo, o pedido e a despedida ---------- */
  cena('f1', F('f1').de - .12, 'marinho', 'sobe', .5, (e) => {
    const q = [diz('f1', 'engrenagem'), diz('f1', 'volume'), diz('f2', 'alto'), F('f2').ate + .22].map(x => x - .1), nomes = ['Som e<br>vibração', 'Volume<br>do toque', 'Os dois<br>apagados', 'Peça para<br>ligarem'], ss = diz('f1', 'som') - .1, di = diz('f1', 'direita') - .35, ap = diz('f2', 'apagados') - .1;
    const c = nomes.map((n, i) => {
      const x = el(e, 'peca', '', { width: '430px', height: '700px', borderRadius: '48px', background: `linear-gradient(160deg, ${COR[PASSOS[i]][0]}, ${COR[PASSOS[i]][1]})`, boxShadow: '0 30px 70px rgba(0,0,0,.4)', border: '6px solid rgba(255,255,255,.22)' });
      el(x, '', i + 1 + '', { position: 'absolute', left: '50%', top: '34px', width: '128px', height: '128px', marginLeft: '-64px', borderRadius: '50%', background: '#fff', color: COR[PASSOS[i]][0], fontSize: '96px', lineHeight: '122px', textAlign: 'center' });
      x.nome = el(x, '', n, { position: 'absolute', left: 0, right: 0, bottom: '56px', textAlign: 'center', fontSize: '76px', lineHeight: '1.06' }); return x;
    });
    const vagas = nomes.map((_, i) => { const v = el(e, 'peca', i + 1 + '', { width: '420px', height: '690px', borderRadius: '48px', border: '6px dashed rgba(255,255,255,.17)', color: 'rgba(255,255,255,.17)', fontSize: '260px', lineHeight: '620px', textAlign: 'center' }); e.insertBefore(v, c[0]); return v; });
    const g = engrenagem(c[0], 230, { bola: 'rgba(255,255,255,.16)', sombra: false }); Object.assign(g.style, { left: '94px', top: '210px' });
    const r = el(c[1], '', '<i style="position:absolute;left:0;top:0;height:20px;border-radius:10px;background:#FFD43B"></i><b style="position:absolute;top:-28px;width:76px;height:76px;margin-left:-38px;border-radius:50%;background:#FFD43B;box-shadow:0 8px 20px rgba(0,0,0,.3)"></b>', { position: 'absolute', left: '60px', top: '330px', width: '300px', height: '20px', borderRadius: '10px', background: 'rgba(255,255,255,.4)' }), [cheio, bola] = r.children;
    const mini = ['nao perturbe', 'aviao'].map((n, i) => { const x = botaoDoPainel(c[2], n, '', 170, 170); Object.assign(x.style, { position: 'absolute', left: 32 + 184 * i + 'px', top: '240px', justifyContent: 'center', gap: 0, padding: 0, borderRadius: '56px' }); x.innerHTML = icone(n, 116); return x; });
    const tel = img(c[3], 'ic/mobile-phone-with-arrow.svg', { position: 'absolute', left: '99px', top: '200px', width: '220px' });
    q.forEach((x, i) => som(x, i < 3 ? 'pop' : 'sino', 1)); som(ss, 'pop', .7); som(di, 'arrasta', .9); som(ap, 'apaga', .7); som(q[3] + .1, 'trim', .7);
    const w = titulo(e, [['Vamos', diz('f1', 'vamos') - .05], ['|'], ['repetir?', diz('f1', 'repetir') - .05, { cor: AMARELO }]], 160, 220, 250, 1600, { justifyContent: 'center' }); som(diz('f1', 'repetir') - .05, 'pop', .8);
    return t => {
      w.em(t, q[0] - .32); vagas.forEach((v, i) => { const s = salto(t, q[0] - .2 + .05 * i, 1e9, .4); lugar(v, 285 + 450 * i, 420, { s: s.s, o: s.o * (1 - sv(en(t, q[i], q[i] + .2))) }); }); c.forEach((x, i) => { const s = salto(t, q[i], 1e9, .5), p = aparece(t, q[i], q[i] + .9, .25, .5); lugar(x, 285 + 450 * i, 420, { s: s.s * (.96 + .05 * p), o: s.o, g: (1 - Math.min(1, s.o)) * 8 }); });
      g.girar(t * 26); c[0].nome.style.opacity = salto(t, ss).o; const k = io(en(t, di, di + .8)); cheio.style.width = 300 * k + 'px'; bola.style.left = 300 * k + 'px'; mini.forEach(x => x.pinta(1 - sv(en(t, ap, ap + .2)))); tel.style.transform = `rotate(${t > q[3] + .1 ? 7 * Math.sin(t * 40) : 0}deg)`;
    };
  });
  cena('f3', F('f3').de - .12, 'roxo', 'chicote', .5, (e) => {
    const joia = desenho(e, 'thumbs-up', 460), aj = F('f3').de + .02, me = diz('f3', 'mande') - .1, quem = ['Meu compadre', 'old-man-medium-skin-tone'], f = new Fone(e, { brilho: false }); f.desenho('lig', ligacao('Compadre', quem[1], { em_cima: 'Chamando…', chamando: true }));
    const cara = desenho(e, quem[1], 430), sono = desenho(e, 'zzz', 200, { filter: 'brightness(0) invert(1)' }), env = el(e, 'cartao', icone('tocar', 130, '#4420B8'), { width: '250px', height: '176px', borderRadius: '38px' }), sino = desenho(e, 'bell', 250), pontos = f.t.lig.querySelector('small'), atendeu = etiqueta(e, 'Atendeu!', 130, { background: AMARELO });
    const sai_ = diz('f3', 'pessoa') - .1, chega = sai_ + .8, ac = disse('f3', 'ligacao') - .06, tu = [me + .55, diz('f3', 'nunca') + .1]; const te = titulo(e, [['Te', diz('f3', 'te') - .05], ['ajudou?', diz('f3', 'ajudou') - .05, { cor: AMARELO }]], 160, 610, 190, 1600, { justifyContent: 'center' }); som(aj, 'pop', .9); som(diz('f3', 'ajudou') - .05, 'pop', .8); som(sai_, 'sobe', .8); som(chega, 'pop', 1); tu.forEach(x => som(x, 'tuu', 1)); som(ac, 'trim', .8); som(ac + .45, 'pop', .8);
    return t => {
      const j = salto(t, aj, me + .1, .5); lugar(joia, 960, 350, { s: j.s * .92, o: j.o, g: 6 * Math.sin(t * 5) }); te.em(t, me + .1);
      const v = io(en(t, me - .1, me + .6)); f.camera({ x: mix(-600, 560, v), y: 540, px: 540, py: 1130, l: 540, ry: 12, rz: -2 }); pontos.textContent = t > ac + .5 ? 'Atendeu!' : 'Chamando' + '.'.repeat(1 + Math.floor(t * 2.5) % 3); pontos.style.color = t > ac + .5 ? AMARELO : ''; pontos.style.fontWeight = t > ac + .5 ? 800 : 600;
      const s = salto(t, me + .3, 1e9, .5), acorda = t >= ac ? 1 : 0, pulo = Math.exp(-2.4 * Math.max(0, t - ac)) * acorda; lugar(cara, 1400, 500 - 90 * pulo * Math.abs(Math.sin((t - ac) * 9)), { s: s.s, o: s.o, g: acorda ? 6 * pulo * Math.sin(t * 40) : 12 + 2 * Math.sin(t * 2) });
      lugar(sono, 1640, 250 + 12 * Math.sin(t * 2.4), { s: s.s * (1 + .06 * Math.sin(t * 3)), o: s.o * (1 - acorda) }); const q = salto(t, ac, 1e9, .4), u = salto(t, ac + .45); lugar(atendeu, 1400, 790, { s: u.s, o: u.o, g: -2 }); lugar(sino, 1690, 260, { s: q.s, o: q.o, g: 16 * Math.sin(t * 17) });
      const k = io(en(t, sai_, chega)); lugar(env, mix(760, 1330, k), mix(520, 420, k) - 220 * Math.sin(Math.PI * k), { o: k > 0 && k < 1 ? 1 : 0, g: -16 + 24 * k });
    };
  });
  comentario('f4', 'Voltou a tocar!', AVO, diz('f4', 'seu') - .1, F('f4').ate + .1, diz('f4', 'embaixo') - .35);
  despedida('f5');
  return [['b1', 'c1', 'd1', 'e1'], 'f1'];
}
