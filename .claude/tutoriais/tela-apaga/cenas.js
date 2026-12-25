'use strict';
/* "A tela do celular apaga rápido demais?": as cenas, na ordem das frases do roteiro. */

/* A receita que a pessoa está lendo quando a tela apaga: uma tela desenhada, de 1080 de largura. */
const INGREDIENTES = [['canned-food', '1 lata de leite<br>condensado'], ['glass-of-milk', '2 latas de leite'], ['egg', '3 ovos'], ['salt', '1 xícara de açúcar']];
const RECEITA = `<style>
.rc{width:1080px;background:#FFFDF7;color:#3A2A18;font-weight:700}
.rc .foto{height:800px;background:radial-gradient(circle at 50% 45%,#FFF1CF,#FFCB73);display:flex;align-items:center;justify-content:center;padding-top:90px}
.rc h1{font-size:150px;line-height:1;margin:56px 64px 18px;font-weight:800}
.rc .sub{font-size:62px;color:#8A7355;margin:0 64px 40px;font-weight:600}
.rc h2{font-size:92px;color:#D4570A;margin:26px 64px 14px;font-weight:800}
.rc p{display:flex;align-items:center;gap:44px;font-size:78px;line-height:1.08;min-height:196px;margin:0 64px;border-top:4px solid #F1E4CC}
.rc p img{width:140px}
.rc p b{width:112px;height:112px;border-radius:50%;background:#D4570A;color:#fff;display:flex;align-items:center;justify-content:center;font-size:74px;flex:none}
.rc .alto{position:absolute;left:0;right:0;top:0;height:120px;padding:26px 64px;display:flex;justify-content:space-between;font-size:48px;color:#6b4a1a;font-weight:700}
</style><div class="rc"><div class="alto"><span>10:30</span><span>87%</span></div><div class="foto"><img src="ic/custard.svg" width="600"></div>
<h1>Pudim de leite</h1><div class="sub">1 hora e meia · 8 pedaços</div><h2>Ingredientes</h2>
${INGREDIENTES.map(([i, x]) => `<p><img src="ic/${i}.svg"><span>${x}</span></p>`).join('')}
<h2>Modo de fazer</h2>${['Derreta o açúcar até virar calda.', 'Bata o resto no liquidificador.', 'Asse em banho-maria por 1 hora e meia.', 'Deixe esfriar e leve à geladeira.'].map((x, i) => `<p><b>${i + 1}</b><span>${x}</span></p>`).join('')}<div style="height:300px"></div></div>`;

/* O mostrador do tempo: a volta que enche (k de 0 a 1), com o número no meio. */
function relogio(pai, lado, { cor = AMARELO, fundo = 'rgba(255,255,255,.16)', dentro = 'rgba(0,0,0,.20)', raio = 80 } = {}) {
  const e = el(pai, 'peca', `<svg viewBox="0 0 200 200" width="${lado}" height="${lado}" style="display:block"><circle cx="100" cy="100" r="${raio}" fill="${dentro}"/><circle cx="100" cy="100" r="86" fill="none" stroke="${fundo}" stroke-width="20"/><circle class="v" cx="100" cy="100" r="86" fill="none" stroke="${cor}" stroke-width="20" stroke-linecap="round" transform="rotate(-90 100 100)" pathLength="1" stroke-dasharray="0 2"/></svg>`, { width: lado + 'px', height: lado + 'px' });
  const v = e.querySelector('.v'), meio = el(e, '', '', { position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', lineHeight: 1 });
  e.volta = (k, c) => { v.setAttribute('stroke-dasharray', `${Math.max(.0001, k)} 2`); v.style.visibility = k <= .002 ? 'hidden' : 'visible'; if (c) v.setAttribute('stroke', c); };
  e.meio = meio;
  return e;
}
const minutos = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
/* O rosto dormindo no celular apagado. */
const dorme = (e, larg) => { const r = desenho(e, 'sleeping-face', larg); return r; };
/* Um aplicativo como na tela do celular: o desenho num quadradinho e o nome embaixo. */
function aplicativo(pai, lado, desenhar, nome = '', tam = 0) {
  const e = el(pai, 'peca', '', { width: lado + 'px', height: lado + 'px' });
  const q = el(e, '', '', { position: 'absolute', inset: 0, borderRadius: lado * .3 + 'px', background: '#fff', boxShadow: '0 22px 50px rgba(0,0,0,.28)', display: 'flex', alignItems: 'center', justifyContent: 'center' });
  desenhar(q);
  if (nome) el(e, '', nome, { position: 'absolute', left: '50%', top: lado * 1.12 + 'px', transform: 'translateX(-50%)', whiteSpace: 'nowrap', fontSize: tam + 'px' });
  return e;
}
/* A linha de uma lista de configurações, para mostrar o nome em outro celular. */
const linhaLisa = (larg, alto = 40) => `<i style="display:block;width:${larg}px;height:${alto}px;border-radius:20px;background:#D9DCE6"></i>`;

/* A capa no YouTube: o problema em poucas palavras enormes e o celular dormindo. */
function capa(e) {
  Object.assign(e.style, { background: 'radial-gradient(circle at 74% 46%,#3565C4,#12295A 46%,#081633)' });
  const f = new Fone(e); f.desenho('receita', RECEITA); f.apagar(1);
  f.camera({ x: 1440, y: 560, px: 540, py: 1180, l: 640, rx: 4, ry: -14, rz: 7 });
  const [x, y] = f.ponto(560, 1120); lugar(desenho(e, 'sleeping-face', 500), x, y, { g: 5 });
  [['A tela', 96, 40, 200, '#fff'], ['apaga', 84, 216, 330, AMARELO], ['rápido?', 92, 556, 236, '#fff']].forEach(([w, a, b, tam, cor]) => el(e, '', w, { position: 'absolute', left: a + 'px', top: b + 'px', fontSize: tam + 'px', lineHeight: 1.06, letterSpacing: '-.02em', color: cor, textShadow: '0 12px 40px rgba(0,0,0,.45)', whiteSpace: 'nowrap' }));
  el(e, '', 'Arrume em 4 passos', { position: 'absolute', left: '92px', top: '868px', fontSize: '96px', lineHeight: 1, background: '#12A56B', borderRadius: '40px', padding: '26px 52px 36px', whiteSpace: 'nowrap', boxShadow: '0 20px 50px rgba(0,0,0,.4)' });
}

function montar() {
  /* ---------- Abertura ---------- */
  cena('a1', 0, 'marinho', 'corte', 0, (e) => {
    const f = new Fone(e), ap = diz('a1', 'apaga') + .16; f.desenho('receita', RECEITA);
    const luz = el(e, 'peca', '', { width: '1500px', height: '1500px', borderRadius: '50%', background: 'radial-gradient(circle,rgba(255,236,190,.55),rgba(255,236,190,0) 62%)' }); e.insertBefore(luz, f.raiz);
    const w1 = titulo(e, [['A tela', -1]], 110, 64, 190), w2 = titulo(e, [['apaga', diz('a1', 'apaga') - .08, { cor: AMARELO }]], 104, 240, 290), w3 = titulo(e, [['rápido', diz('a1', 'rapido') - .06], ['|'], ['demais?', diz('a1', 'demais') - .06]], 112, 568, 134, 800);
    const sono = dorme(e, 300), escuro = el(e, 'peca', '', { inset: 0, background: '#030814' }); e.insertBefore(escuro, w1.e);
    som(diz('a1', 'apaga') - .08, 'pop', .9); som(ap, 'apaga', 1); som(diz('a1', 'demais') - .06, 'pop', .7);
    return t => {
      const c = camera(t, [[-.5, { x: 1370, y: 500, px: 540, py: 1130, l: 620, ry: -24, rx: 8, rz: 3 }], [F('a1').ate + .3, { l: 740, ry: -9, rx: 3, rz: 1 }]], sai);
      f.camera(c);
      const k = apagando(t, ap); f.apagar(k); escuro.style.opacity = .5 * k; lugar(luz, 1370, 480, { o: 1 - k });
      w1.em(t); w2.em(t); w3.em(t);
      w2.itens[0].s.style.color = k > .5 ? '#7F8FB0' : AMARELO; w2.itens[0].s.style.textShadow = k > .5 ? 'none' : '0 0 50px rgba(255,212,59,.55)';
      const s = salto(t, ap + .5), [x, y] = f.ponto(540, 1130); lugar(sono, x, y - 20 + 10 * Math.sin(t * 3), { s: s.s * (1 + .04 * Math.sin(t * 3)), o: s.o });
    };
  });
  cena('a2', F('a2').de - .12, 'teal', 'chicote', .5, (e) => {
    el(e, 'peca', '', { left: 0, top: '736px', width: '1920px', height: '400px', background: 'linear-gradient(#E0A974,#B87A47)', borderTop: '16px solid #F2C596' });
    const f = new Fone(e, { brilho: false }); f.desenho('receita', RECEITA);
    const moca = desenho(e, 'old-woman-medium-light-skin-tone', 460);
    const coisas = [['bowl-with-spoon', 330, 1290, 640], ['egg', 120, 1515, 712], ['egg', 120, 1610, 722], ['glass-of-milk', 220, 1755, 650]].map(([n, l, x, y]) => [desenho(e, n, l), x, y]);
    const preto = el(e, 'peca', '', { inset: 0, background: '#04060C', zIndex: 41 }), ap = diz('a2', 'escuro') - .02;
    const olhos = [0, 1].map(() => el(e, 'peca', '<i style="position:absolute;left:50%;top:50%;width:56px;height:56px;margin:-28px;border-radius:50%;background:#0A0F1C"></i>', { width: '120px', height: '150px', borderRadius: '50%', background: '#fff', overflow: 'hidden', zIndex: 42 }));
    som(ap, 'apaga', 1.15); som(ap + .62, 'pisca', 1); som(ap + 1.25, 'pisca', .8);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 860, y: 500, px: 540, py: 1260, l: 330, ry: 20, rz: -3 }], [ap, { l: 372, ry: 10 }]], sv));
      f.t.receita.style.transform = `translateY(${-valor(t, [[c.de, 330], [ap, 690]], sv)}px)`;
      lugar(moca, 400, 470 + 5 * Math.sin(t * 2.4), { g: 5 + 2 * Math.sin(t * 2.1) });
      coisas.forEach(([p, x, y], i) => { const s = salto(t, c.de + .12 + i * .09); lugar(p, x, y, { s: s.s, o: s.o }); });
      const k = apagando(t, ap); preto.style.opacity = k;
      const d = t - ap - .5, vis = d > 0 ? 1 : 0, pisca = Math.min(1, Math.abs(d - .14) / .07, Math.abs(d - .78) / .07);
      olhos.forEach((o, i) => { lugar(o, 400 - 78 + 156 * i, 470, { o: vis, extra: `scaleY(${Math.max(.04, pisca)})`, s: 1 }); o.firstChild.style.transform = `translate(${26 * Math.sin(Math.max(0, d) * 5.2)}px,${-6}px)`; });
    };
  });
  cena('a3', F('a3').de - .1, 'amarelo', 'circulo', .5, (e) => {
    const raios = el(e, 'peca', `<svg viewBox="-100 -100 200 200" width="1500" height="1500">${[...Array(16)].map((_, i) => `<path d="M0 0 L-7 -100 L7 -100 Z" fill="rgba(255,255,255,.34)" transform="rotate(${i * 22.5})"/>`).join('')}</svg>`, { lineHeight: 0 });
    const w = titulo(e, [['Calma,', diz('a3', 'calma') - .06, { tam: 250 }], ['|'], ['não é', diz('a3', 'nao') - .06], ['|'], ['defeito!', diz('a3', 'defeito') - .06, { cor: TERRA, tam: 230 }]], 130, 90, 190, 1200, { color: NOITE });
    const l = desenho(e, 'light-bulb', 560);
    som(F('a3').de - .12, 'acende', 1); som(diz('a3', 'defeito') - .06, 'sino', .7);
    return t => { w.em(t); const s = salto(t, F('a3').de - .25, 1e9, .55), g = 5 * Math.sin(t * 3); lugar(raios, 1490, 430, { g: t * 9, o: .9 }); lugar(l, 1490, 470, { s: s.s * (1 + .02 * Math.sin(t * 5)), o: s.o, g }); };
  }, { cx: 1490, cy: 430 });
  cena('a4', F('a4').de - .12, 'azul', 'chicote', .5, (e) => {
    const f = new Fone(e), r = relogio(e, 720); f.desenho('receita', RECEITA);
    const luz = el(e, 'peca', '', { width: '1300px', height: '1300px', borderRadius: '50%', background: 'radial-gradient(circle,rgba(255,240,200,.6),rgba(255,240,200,0) 62%)' }); e.insertBefore(luz, f.raiz);
    const a = F('a4').de + .1, b = F('a4').ate + .1, marcos = [[a, '30', 'segundos', .1], [mix(a, b, .34), '1', 'minuto', .2], [mix(a, b, .6), '2', 'minutos', .4], [mix(a, b, .84), '5', 'minutos', 1]];
    marcos.forEach(([em], i) => som(em, i === 3 ? 'sino' : 'tique', i === 3 ? .8 : 1)); som(marcos[1][0], 'sobe', .6);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 1420, y: 500, px: 540, py: 1130, l: 560, ry: -22, rz: 3 }], [b, { l: 680, ry: -8, rz: 0 }]], sv));
      const i = marcos.reduce((n, m, j) => t >= m[0] ? j : n, 0), m = marcos[i], s = salto(t, m[0], 1e9, .4), k = valor(t, marcos.map((x, j) => [x[0] + .3, x[3], j ? x[0] - .12 : undefined]), sv);
      r.volta(t < a ? 0 : Math.min(k, .9999)); r.meio.innerHTML = `<div style="font-size:310px;transform:scale(${i ? mix(.72, 1, s.s) : 1})">${m[1]}</div><div style="font-size:96px;margin-top:-6px">${m[2]}</div>`;
      const q = salto(t, c.de - .05, 1e9, .5); lugar(r, 560, 470, { s: q.s * (1 + .03 * aparece(t, m[0], m[0] + .5, .1, .35)), o: q.o });
      lugar(luz, 1420, 480, { o: mix(.35, 1, k), s: mix(.75, 1.1, k) });
    };
  });
  cena('a5', F('a5').de - .12, 'marinho', 'sobe', .5, (e) => {
    const sola = '<svg viewBox="0 0 100 220" width="170" height="374" style="display:block"><path d="M50 4 C82 4 97 40 91 86 C87 112 77 128 73 142 L27 142 C23 128 13 112 9 86 C3 40 18 4 50 4 Z" fill="COR"/><path d="M29 156 H71 C79 182 74 215 50 215 C26 215 21 182 29 156 Z" fill="COR"/></svg>';
    const q = [diz('a5', 'so') - .05, diz('a5', 'quatro') - .05, diz('a5', 'quatro') + .22, diz('a5', 'passos')], lados = [[300, 300], [740, 470], [1180, 300], [1620, 470]];
    const p = lados.map((_, i) => [el(e, 'peca', sola.replaceAll('COR', COR[PASSOS[i]][0]), { filter: 'drop-shadow(0 16px 26px rgba(0,0,0,.35)) brightness(1.18)' }), el(e, 'peca', i + 1 + '', { fontSize: '150px' })]);
    const tart = desenho(e, 'turtle', 270); q.forEach((x, i) => som(x, 'pegada', 1 + .1 * i));
    return t => {
      p.forEach(([b, n], i) => { const s = salto(t, q[i], 1e9, .34), [x, y] = lados[i]; lugar(b, x, y, { s: mix(1.5, 1, s.o) * Math.min(1, s.s + .2), o: s.o, g: 90 + (i % 2 ? 7 : -7) }); lugar(n, x + 74, y + (i % 2 ? 4 : -14), { s: s.s, o: s.o }); });
      const v = diz('a5', 'eu') - .1, s = salto(t, v), k = en(t, v, F('a5').ate + .9);
      lugar(tart, mix(420, 1050, k), 745 + 6 * Math.sin(t * 9), { s: s.s, o: s.o, g: 3 * Math.sin(t * 9), extra: 'scaleX(-1)' });
    };
  });

  /* ---------- Passo 1: a engrenagem ---------- */
  cena('b1', F('b1').de - .2, 'azul', 'circulo', .5, (e) => {
    const nomes = ['camera', 'envelope', 'musical-note', 'spiral-calendar', null, 'telephone-receiver', 'world-map', 'shopping-cart', 'sun-behind-cloud'];
    const pos = nomes.map((_, i) => [1050 + 330 * (i % 3), 190 + 270 * Math.floor(i / 3)]), p = diz('b1', 'procure') - .1, g0 = diz('b1', 'engrenagem') - .1;
    const w = titulo(e, [['Procure', diz('b1', 'procure') - .05], ['|'], ['este desenho:', diz('b1', 'este') - .05, { tam: 104 }], ['|'], ['a engrenagem', g0, { cor: AMARELO, tam: 122 }]], 90, 300, 170, 830);
    let g; const ap = nomes.map(n => aplicativo(e, 210, q => { if (n) img(q, `ic/${n}.svg`, { width: '140px' }); else { q.style.background = '#3C5A99'; g = engrenagem(q, 210, { sombra: false, bola: 'transparent' }); } }));
    ap[4].style.zIndex = 3; const lupa = desenho(e, 'magnifying-glass-tilted-left', 400, { zIndex: 4 });
    som(p, 'pop', .8); som(p + .16, 'pop', .6); som(p + .3, 'pop', .5); som(g0, 'sino', .8); som(g0 - .05, 'cresce', .5);
    const roda = [[p + .35, 0], [p + .8, 2], [p + 1.25, 7], [g0 - .1, 4]];
    return t => {
      w.em(t); const k = sv(en(t, g0 - .05, g0 + .5));
      ap.forEach((a, i) => { const s = salto(t, p + .05 * i, 1e9, .4), [x, y] = pos[i]; lugar(a, mix(x, 1380, i === 4 ? k : 0), mix(y, 470, i === 4 ? k : 0), i === 4 ? { s: s.s * mix(1, 2.35, mola(en(t, g0 - .05, g0 + .6))), o: s.o } : { s: s.s * (1 - .25 * k), o: s.o * (1 - .82 * k), g: 3 * Math.sin(t * 2 + i) }); });
      g.girar(t < g0 ? 0 : (t - g0) * 40);
      const lx = valor(t, roda.map(([em, i]) => [em, pos[i][0]])), ly = valor(t, roda.map(([em, i]) => [em, pos[i][1]])), ls = salto(t, p + .1);
      lugar(lupa, lx + 62, ly + 66, { s: ls.s, o: ls.o * (1 - sv(en(t, g0 + .1, g0 + .4))) });
    };
  });
  cena('b2', F('b2').de - .12, 'azul', 'chicote', .5, (e) => {
    const quando = [diz('b2', 'configurar') - .08, diz('b2', 'configuracoes') - .08], gs = [];
    const ap = ['Configurar', 'Configurações'].map((n, i) => aplicativo(e, 360, q => { q.style.background = '#3C5A99'; gs[i] = engrenagem(q, 360, { sombra: false, bola: 'transparent' }); }, n, 118));
    const ou = el(e, 'peca', 'ou', { fontSize: '120px', color: AMARELO }), qo = diz('b2', 'ou') - .06;
    const nomes = ap.map(a => a.lastElementChild), entra = [F('b2').de + .1, quando[1]];
    nomes.forEach(n => { n.style.transformOrigin = '50% 50%'; });
    quando.forEach(q => som(q, 'pop', 1)); som(qo, 'pop', .5);
    return t => {
      ap.forEach((a, i) => {
        const s = salto(t, entra[i], 1e9, .5), k = salto(t, quando[i], 1e9, .4);
        lugar(a, mix(960, i ? 1400 : 500, i ? 1 : io(en(t, qo - .5, qo + .05))), 400, { s: s.s, o: s.o }); gs[i].girar((t - entra[i]) * 30);
        if (!i) { nomes[i].style.opacity = k.o; nomes[i].style.transform = `translateX(-50%) scale(${k.s})`; }
      });
      const s = salto(t, qo); lugar(ou, 960, 400, { s: s.s, o: s.o });
    };
  });
  cena('b3', F('b3').de - .12, 'azul', 'sobe', .5, (e) => {
    const f = new Fone(e); f.camada('home'); const gv = f.camada('gaveta'), luz = new Holofote(f), abre = f.camada('lista'), m = new Mao(e);
    const ar = diz('b3', 'arraste') - .1, ini = diz('b3', 'baixo') - .35, fim = disse('b3', 'cima') + .25, tudo = diz('b3', 'aparece') - .06, z = F('b4').de - .1, tq = diz('b4', 'toque') + .42, ab = F('b4').ate + .55;
    const w = titulo(e, [['Não está', diz('b3', 'nao') - .05], ['|'], ['na sua tela?', diz('b3', 'sua') - .05, { cor: AMARELO }]], 1090, 300, 134, 800);
    const w2 = titulo(e, [['Arraste', ar + .02], ['|'], ['de baixo', diz('b3', 'baixo') - .2], ['|'], ['para cima', diz('b3', 'cima') - .2, { cor: AMARELO }]], 1290, 250, 128, 620);
    const w3 = titulo(e, [['Aparece', tudo], ['|'], ['tudo!', diz('b3', 'tudo') - .05, { cor: AMARELO, tam: 230 }]], 1290, 270, 142, 620);
    const sobe = seta(e, { alto: 400 }), selo = el(e, 'peca', '1 vez<br>só!', { width: '330px', height: '330px', borderRadius: '50%', background: AMARELO, color: NOITE, fontSize: '104px', lineHeight: '1', textAlign: 'center', display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 24px 60px rgba(0,0,0,.35)' });
    som(diz('b3', 'sua') - .05, 'pop', .8); som(ini, 'arrasta', 1); som(diz('b3', 'tudo') - .05, 'pop', 1); som(tq, 'toc', 1.1); som(diz('b4', 'uma') - .05, 'pop', .9); som(ab, 'abre', .9);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .2, { x: 780, y: 492, px: 540, py: 1260, l: 352, ry: 24, rx: 5, rz: -4 }], [ar - .1, { l: 398, ry: 4, rx: 0, rz: 0 }], [fim + .05, {}], [fim + .95, { py: 860, y: 480, l: 660, x: 900, ry: 0 }], [z, { l: 690, ry: -3 }],
        [z + 1.05, { x: 940, y: 430, px: 540, py: 815, l: 1500, ry: 0 }, z], [ab - .1, { l: 1580 }], [ab + .75, { x: 960, y: 470, px: 540, py: 800, l: 760 }]]));
      const k = io(en(t, ini + .05, fim)); gv.style.transform = `translateY(${2520 * (1 - k)}px)`;
      const [mx, my] = f.ponto(560, mix(2330, 700, k)), [gx, gy] = f.ponto(560, 830), chega = io(en(t, diz('b3', 'dedo') - .5, ini - .05)), chega2 = io(en(t, z + .7, tq - .12));
      if (t < z + .4) m.por(mix(mx + 260, mx, chega), mix(my + 300, my, chega), { o: Math.min(sv(en(t, diz('b3', 'dedo') - .5, diz('b3', 'dedo') - .1)), 1 - sv(en(t, fim + .1, fim + .4))), aperto: Math.min(sv(en(t, ini - .15, ini + .05)), 1 - sv(en(t, fim, fim + .2))), tam: 300 });
      else { const larga = 150 * io(en(t, tq + .3, tq + .8)); m.por(mix(gx + 420, gx, chega2) + larga, mix(gy + 420, gy, chega2) + larga, { o: Math.min(sv(en(t, z + .7, z + 1)), 1 - sv(en(t, ab - .1, ab + .15))), aperto: aperto(t, tq), tam: 330 }); }
      m.ondas(gx, gy, t, tq, 1.5);
      luz.por(438, 688, 642, 975, 46, Math.min(sv(en(t, z + .6, z + 1)), 1 - sv(en(t, ab, ab + .25))), .5 + .5 * Math.sin(t * 5));
      const a = io(en(t, ab, ab + .5)); abre.style.visibility = a > 0 ? 'visible' : 'hidden'; abre.style.opacity = sv(en(a, 0, .35)); abre.style.transformOrigin = '540px 800px'; abre.style.transform = `scale(${mix(.12, 1, a)})`; abre.style.borderRadius = mix(400, 0, a) + 'px';
      w.em(t, ar - .2); w2.em(t, tudo - .2); w3.em(t, z);
      const u = aparece(t, ar, tudo - .05), v = (t * 1.1) % 1; lugar(sobe, 1150, 500 - 110 * v, { o: u * (1 - .55 * v) });
      const s = salto(t, diz('b4', 'uma') - .05, ab); lugar(selo, 1600, 300, { s: s.s, o: s.o, g: -10 + 2 * Math.sin(t * 6) });
    };
  });

  /* ---------- Passo 2: Tela ---------- */
  cena('c1', F('c1').de - .2, 'verde', 'circulo', .5, (e) => {
    const f = new Fone(e), l = f.camada('lista'), abre = f.camada('tela_30s'), luz = new Holofote(f), m = new Mao(e);
    const n = diz('c1', 'dois') + .7, pp = diz('c1', 'procure') - .1, pt = diz('c1', 'tela') - .1, ar = diz('c2', 'arraste') - .15, a1 = [ar + .2, ar + 1.4], a2 = [diz('c2', 'devagar') - .1, diz('c2', 'devagar') + 1.35], z = F('c3').de - .1, tq = diz('c3', 'toque') + .45, ab = F('c3').ate + .55;
    const b = bilhete(e, 'Tela', 262), tart = desenho(e, 'turtle', 250);
    som(n, 'sopro', .5); som(pp, 'papel', 1); som(pt, 'pop', 1); som(a1[0], 'arrasta', .9); som(a2[0], 'arrasta', .9); som(tq, 'toc', 1.1); som(ab, 'abre', .9);
    return t => {
      f.camera(camera(t, [[n - .1, { x: 1370, y: 2150, px: 540, py: 900, l: 700, ry: 14, rx: 8 }], [n + .8, { y: 480, ry: 0, rx: 0 }], [z, { l: 720 }], [z + 1, { x: 980, y: 430, px: 540, py: 1113, l: 1480 }, z], [ab - .05, { l: 1540 }], [ab + .7, { x: 960, y: 470, py: 1000, l: 780 }]]));
      l.style.transform = `translateY(${-valor(t, [[a1[0], 0], [a1[1], 560], [a2[0], 560], [a2[1], 1120]], sv)}px)`;
      const arrasta = t < a2[0] - .35 ? a1 : a2, [mx, my] = f.ponto(700, mix(1340, 780, sv(en(t, ...arrasta)))), [gx, gy] = f.ponto(620, 1125), chega = io(en(t, a1[0] - .8, a1[0] - .1)), chega2 = io(en(t, z + .55, tq - .12));
      if (t < z + .2) m.por(mix(mx + 260, mx, chega), mix(my + 420, my, chega), { o: Math.min(sv(en(t, a1[0] - .8, a1[0] - .4)), 1 - sv(en(t, a2[1] + .1, a2[1] + .4))), aperto: Math.max(...[a1, a2].map(([x, y]) => Math.min(sv(en(t, x - .15, x)), 1 - sv(en(t, y, y + .15))))), tam: 300 });
      else { const larga = 130 * io(en(t, tq + .35, tq + .85)); m.por(mix(gx + 420, gx, chega2) + larga, mix(gy + 420, gy, chega2) + larga, { o: Math.min(sv(en(t, z + .55, z + .85)), 1 - sv(en(t, ab - .1, ab + .15))), aperto: aperto(t, tq), tam: 330 }); }
      m.ondas(gx, gy, t, tq, 1.5);
      // achou: a linha acende assim que chega
      const viu = Math.min(sv(en(t, a2[1] - .15, a2[1] + .1)), 1 - sv(en(t, z + .1, z + .3)));
      luz.por(24, 1022, 1056, 1202, 40, Math.max(viu * .999, Math.min(sv(en(t, z + .5, z + .9)), 1 - sv(en(t, ab, ab + .25)))), .5 + .5 * Math.sin(t * 5));
      const a = io(en(t, ab, ab + .5)); abre.style.visibility = a > 0 ? 'visible' : 'hidden'; abre.style.transform = `translateX(${1080 * (1 - a)}px)`; abre.style.boxShadow = '-40px 0 80px rgba(0,0,0,.25)';
      const w = salto(t, pt, 1e9, .45); b.lastElementChild.style.opacity = w.o; b.lastElementChild.style.transform = `scale(${w.s})`;
      const s = salto(t, pp, z + .15, .5), g = io(en(t, ar, ar + .6)); lugar(b, 480, mix(540, 500, g), { s: s.s * mix(1, .88, g), o: s.o, g: -5 + 1.6 * Math.sin(t * 2.6) });
      const v = diz('c2', 'devagar') - .15, ts = salto(t, v, z + .1); lugar(tart, mix(250, 640, en(t, v, z + .2)), 800 + 5 * Math.sin(t * 9), { s: ts.s, o: ts.o, g: 3 * Math.sin(t * 9), extra: 'scaleX(-1)' });
    };
  });
  cena('c4', F('c4').de - .12, 'verde', 'chicote', .5, (e) => {
    const tela = (nome, i) => `<div style="padding:330px 70px 0;width:1080px;height:2520px;background:#F0EFF4;color:#1b1b1f">${[620].map(x => `<div style="display:flex;gap:60px;align-items:center;height:230px"><i style="width:110px;height:110px;border-radius:50%;background:#D9DCE6"></i>${linhaLisa(x, 56)}</div>`).join('')}
      <div style="display:flex;gap:56px;align-items:center;height:330px;margin:20px -34px;padding:0 34px;border-radius:70px;background:#FFE680;border:14px solid ${AMARELO}"><i style="flex:none;width:130px;height:130px;border-radius:50%;background:${i ? '#4C8DF6' : '#3C5A99'};display:flex;align-items:center;justify-content:center"><svg viewBox="0 0 24 24" width="90" fill="#fff"><path d="M20 8.69V4h-4.69L12 .69 8.69 4H4v4.69L.69 12 4 15.31V20h4.69L12 23.31 15.31 20H20v-4.69L23.31 12 20 8.69zM12 18c-3.31 0-6-2.69-6-6s2.69-6 6-6 6 2.69 6 6-2.69 6-6 6z"/></svg></i><span style="font-size:230px;line-height:1">${nome}</span></div>${[560, 700].map(x => `<div style="display:flex;gap:60px;align-items:center;height:230px"><i style="width:110px;height:110px;border-radius:50%;background:#D9DCE6"></i>${linhaLisa(x, 56)}</div>`).join('')}</div>`;
    const f = ['Tela', 'Visor'].map((n, i) => { const x = new Fone(e); x.desenho('t', tela(n, i)); return x; });
    const r = ['Quase todos', 'Samsung'].map(x => el(e, 'peca', x, { fontSize: '96px', background: '#fff', color: NOITE, borderRadius: '30px', padding: '4px 40px 14px', whiteSpace: 'nowrap', boxShadow: '0 16px 36px rgba(0,0,0,.3)' }));
    const igual = el(e, 'peca', '=', { fontSize: '330px', color: AMARELO, textShadow: '0 10px 40px rgba(0,0,0,.35)' });
    const v = diz('c4', 'samsung') - .2, j = diz('c4', 'mesma') - .3; som(v, 'pop', .9); som(diz('c4', 'visor') - .05, 'sino', .5); som(j, 'pop', 1);
    return (t, c) => {
      const k = io(en(t, c.de, c.de + .7)), k2 = io(en(t, v - .1, v + .6)), p = aparece(t, diz('c4', 'visor') - .1, diz('c4', 'visor') + .9, .25, .4), junto = io(en(t, j, j + .5));
      f[0].camera({ x: mix(420, 470, junto), y: mix(1500, 650, k), px: 540, py: 745, l: 700, ry: 8 }); f[1].camera({ x: mix(1500, 1450, junto), y: mix(1900, 650, k2), px: 540, py: 745, l: 700 * (1 + .06 * p), ry: -8 });
      const s0 = salto(t, c.de + .3), s1 = salto(t, v + .3); lugar(r[0], 450, 300, { s: s0.s, o: s0.o, g: -2 }); lugar(r[1], 1470, 300, { s: s1.s, o: s1.o, g: 2 });
      const q = salto(t, j); lugar(igual, 960, 610, { s: q.s, o: q.o });
    };
  });

  /* ---------- Passo 3: Tempo limite da tela ---------- */
  cena('d1', F('d1').de - .2, 'roxo', 'circulo', .5, (e) => {
    const f = new Fone(e); f.camada('tela_30s'); const abre = f.camada('tempo_30s'), luz = new Holofote(f), m = new Mao(e);
    const n = diz('d1', 'tres') + .65, z = Math.max(n + .7, diz('d1', 'toque') - .2), tq = diz('d1', 'limite') + .75, ab = F('d1').ate + .55;
    som(n, 'sopro', .5); som(tq, 'toc', 1.1); som(ab, 'abre', .9);
    return t => {
      f.camera(camera(t, [[n - .1, { x: 960, y: 2250, px: 540, py: 1000, l: 760, rx: 10 }], [n + .7, { y: 470, rx: 0 }], [z + 1, { x: 980, y: 430, py: 1502, l: 1480 }, z], [ab - .05, { l: 1540 }], [ab + .7, { x: 960, l: 760, y: 470, py: 1150 }]]));
      const [gx, gy] = f.ponto(700, 1510), k = io(en(t, tq - .95, tq - .12)), larga = 130 * io(en(t, tq + .35, tq + .85));
      m.por(mix(gx + 420, gx, k) + larga, mix(gy + 420, gy, k) + larga, { o: Math.min(sv(en(t, tq - .95, tq - .6)), 1 - sv(en(t, ab - .1, ab + .15))), aperto: aperto(t, tq), tam: 330 });
      m.ondas(gx, gy, t, tq, 1.5);
      luz.por(24, 1408, 1056, 1592, 40, Math.min(sv(en(t, z + .6, z + 1)), 1 - sv(en(t, ab, ab + .25))), .5 + .5 * Math.sin(t * 5));
      const a = io(en(t, ab, ab + .5)); abre.style.visibility = a > 0 ? 'visible' : 'hidden'; abre.style.transform = `translateX(${1080 * (1 - a)}px)`; abre.style.boxShadow = '-40px 0 80px rgba(0,0,0,.25)';
    };
  });
  cena('d2', F('d2').de - .12, 'roxo', 'sobe', .5, (e) => {
    const f = new Fone(e), r = relogio(e, 660); f.desenho('receita', RECEITA);
    const a = diz('d2', 'quanto') - .1, b = diz('d2', 'apagar') + .1; for (let i = 0; i < 9; i++) som(mix(a, b, i / 9), 'tique', .55 + .05 * i); som(b, 'apaga', 1.1);
    const sono = dorme(e, 270);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 540, y: 500, px: 540, py: 1130, l: 560, ry: 20, rz: -3 }], [b, { l: 640, ry: 8, rz: 0 }]], sv));
      const k = 1 - en(t, a, b), s = salto(t, c.de), v = Math.ceil(30 * k - .001); f.apagar(apagando(t, b));
      r.volta(k, k > .5 ? '#5BE08B' : k > .2 ? AMARELO : '#FF6B5B'); r.meio.innerHTML = `<div style="font-size:290px">${Math.max(0, v)}</div><div style="font-size:76px">segundos</div>`;
      lugar(r, 1360, 470, { s: s.s * (1 + (k < .2 && k > 0 ? .03 * Math.sin(t * 26) : 0)), o: s.o });
      const z = salto(t, b + .3), [x, y] = f.ponto(540, 1130); lugar(sono, x, y - 20, { s: z.s, o: z.o });
    };
  });
  cena('d3', F('d3').de - .12, 'roxo', 'chicote', .5, (e) => {
    // o mesmo lugar com dois nomes: o do Motorola em cima, e o do Samsung escrito na hora em que a voz o diz
    const c = [['Motorola', '#fff', 'Tempo limite da tela', 250], ['Samsung', AMARELO, '', 280]].map(([marca, cor, texto, alto], i) => {
      const x = el(e, 'cartao', texto, { background: cor, fontSize: '132px', width: '1640px', height: alto + 'px', paddingTop: '34px' });
      el(x, '', marca, { position: 'absolute', left: '60px', top: '-52px', height: '104px', padding: '0 40px', borderRadius: '30px', background: NOITE, color: '#fff', fontSize: '66px', lineHeight: '96px', border: '4px solid rgba(255,255,255,.35)' });
      return x;
    });
    const p = [['Duração', 'duracao'], ['da', 'da'], ['luz', 'luz'], ['de', 'de'], ['fundo', 'fundo']].map(([x, w]) => [x, diz('d3', w) - .06]);
    const w = titulo(c[1], p, 10, 88, 126, 1612, { justifyContent: 'center', color: NOITE }), l = desenho(e, 'light-bulb', 230), lz = diz('d3', 'luz') - .06, ss = diz('d3', 'samsung') - .15;
    const traco = el(c[1], '', '', { position: 'absolute', left: '64px', top: '86px', width: '14px', height: '138px', borderRadius: '7px', background: NOITE });
    som(ss, 'papel', 1); som(p[0][1], 'pop', .8); som(lz, 'acende', .6); som(p[4][1], 'pop', .6);
    return (t, x) => {
      const a = salto(t, x.de + .05, 1e9, .45), b = salto(t, ss, 1e9, .5), s = salto(t, lz);
      lugar(c[0], 960, 360, { s: a.s, o: a.o * (1 - .28 * sv(en(t, p[0][1], p[0][1] + .4))) }); lugar(c[1], 960, 700, { s: b.s * (1 + .03 * aparece(t, p[0][1], disse('d3', 'fundo') + .3, .3, .4)), o: b.o, g: -1.5 });
      w.em(t); traco.style.opacity = t < p[0][1] && Math.floor((t - ss) * 2.6) % 2 === 0 ? 1 : 0; lugar(l, 1730, 510, { s: s.s, o: s.o, g: 8 * Math.sin(t * 4) });
    };
  });
  cena('d4', F('d4').de - .12, 'roxo', 'sobe', .5, (e) => {
    const b = [bilhete(e, 'Tempo', 176), bilhete(e, 'Suspensão', 176, { em_cima: 'ou' })], q = [diz('d4', 'tempo') - .15, diz('d4', 'suspensao') - .15];
    const w = titulo(e, [['Não', diz('d4', 'nao') - .05], ['achou?', diz('d4', 'achou') - .05, { cor: AMARELO }]], 160, 340, 240, 1600, { justifyContent: 'center' }), lupa = desenho(e, 'magnifying-glass-tilted-left', 340);
    som(diz('d4', 'achou') - .05, 'pop', .8); q.forEach(x => som(x, 'papel', 1));
    return t => {
      w.em(t, diz('d4', 'procure') - .15);
      b.forEach((x, i) => { const s = salto(t, q[i], 1e9, .5); lugar(x, i ? 1310 : 440, i ? 520 : 470, { s: s.s, o: s.o, g: (i ? 3 : -5) + 1.4 * Math.sin(t * 2.4 + i) }); });
      const s = salto(t, diz('d4', 'procure') - .05), k = io(en(t, q[1] - .55, q[1] + .15)); lugar(lupa, mix(960, 2180, k) + 12 * Math.sin(t * 4), mix(700, 760, k) + 10 * Math.cos(t * 4), { s: s.s, o: s.o });   // sai da tela: nada por cima da palavra
    };
  });

  /* ---------- Passo 4: o tempo ---------- */
  cena('e1', F('e1').de - .2, 'laranja', 'circulo', .5, (e) => {
    const f = new Fone(e); f.camada('tempo_30s'); const novo = f.camada('tempo_5min'), luz = new Holofote(f, { cor: '#EA5B0C', escuro: .5, borda: 12 }), m = new Mao(e, '#EA5B0C');
    const n = diz('e1', 'quatro') + .65, passeio = diz('e1', 'escolha') - .1, z = F('e2').de - .15, tq = diz('e2', 'cinco') + .15, L = OPCOES;
    const w = titulo(e, [['Escolha', diz('e1', 'escolha') - .05], ['|'], ['o tempo', diz('e1', 'tempo') - .05, { cor: AMARELO }]], 100, 330, 200, 900), cinco = el(e, 'peca', '5<small style="display:block;font-size:.26em;line-height:1">minutos</small>', { fontSize: '310px', lineHeight: '.95', textAlign: 'center', width: '480px', height: '480px', paddingTop: '50px', borderRadius: '50%', background: AMARELO, color: NOITE, boxShadow: '0 24px 60px rgba(0,0,0,.35)' });
    som(n, 'sopro', .5); L.forEach((_, i) => som(passeio + .12 + i * .16, 'tique', .7)); som(tq, 'toc', 1.1); som(tq + .22, 'sino', .7); som(diz('e2', 'cinco') - .05, 'pop', .8);
    return t => {
      f.camera(camera(t, [[n - .1, { x: 1370, y: 2350, px: 540, py: MEIO_DAS_OPCOES, l: 760, rx: 10 }], [n + .7, { y: 470, rx: 0 }], [z, { l: 780 }], [z + .9, { x: 1240, y: 430, py: L[4], l: 1360 }, z], [tq + 1.6, { l: 1420 }], [F('e3').de + .3, { l: 1440 }]]));
      novo.style.visibility = t >= tq + .1 ? 'visible' : 'hidden';
      const i = Math.floor((t - passeio - .12) / .16), anda = i >= 0 && i < L.length;
      if (anda) luz.por(30, L[i] - 84, 1050, L[i] + 84, 44, .999, 0); else luz.por(24, L[4] - 88, 1056, L[4] + 88, 44, sv(en(t, z + .4, z + .8)), .5 + .5 * Math.sin(t * 6));
      if (anda) luz.e.style.boxShadow = 'none';
      const [gx, gy] = f.ponto(560, L[4] + 6), k = io(en(t, tq - .85, tq - .1)), larga = 170 * io(en(t, tq + .35, tq + .9));
      m.por(mix(gx + 380, gx, k) + larga, mix(gy + 420, gy, k) + larga, { o: Math.min(sv(en(t, tq - .85, tq - .5)), 1 - sv(en(t, tq + 1.5, tq + 1.8))), aperto: aperto(t, tq), tam: 330 }); m.ondas(gx, gy, t, tq, 1.5);
      w.em(t, z - .05); const s = salto(t, diz('e2', 'cinco') - .05, 1e9, .5); lugar(cinco, 300, 520, { s: s.s * (1 + .02 * Math.sin(t * 5)), o: s.o, g: -6 });
    };
  });
  cena('e3', F('e3').de - .12, 'teal', 'chicote', .5, (e) => {
    el(e, 'peca', '', { left: 0, top: '736px', width: '1920px', height: '400px', background: 'linear-gradient(#E0A974,#B87A47)', borderTop: '16px solid #F2C596' });
    const luz = el(e, 'peca', '', { width: '1100px', height: '1100px', borderRadius: '50%', background: 'radial-gradient(circle,rgba(255,240,200,.6),rgba(255,240,200,0) 62%)' });
    const f = new Fone(e, { brilho: false }); f.desenho('receita', RECEITA);
    const moca = desenho(e, 'old-woman-medium-light-skin-tone', 460), tigela = desenho(e, 'bowl-with-spoon', 340), pudim = desenho(e, 'custard', 470), bri = [0, 1, 2].map(() => desenho(e, 'sparkles', 150));
    const p = diz('e3', 'inteira') - .1; som(p, 'cresce', .8); som(p + .1, 'pop', .8);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 900, y: 480, px: 540, py: 1260, l: 372, ry: 10, rz: -2 }], [F('e3').ate + .5, { l: 396, ry: 4, rz: 0 }]], sv)); lugar(luz, 900, 470, { o: .8 });
      f.t.receita.style.transform = `translateY(${-valor(t, [[c.de + .2, 0], [F('e3').ate - .4, 700]], sv)}px)`;
      const y = 470 + 5 * Math.sin(t * 2.4); lugar(moca, 400, y, { g: 5 + 2 * Math.sin(t * 2.1) });
      const s = salto(t, c.de + .2, p, .4); lugar(tigela, 1480, 640, { s: s.s, o: s.o, g: 5 * Math.sin(t * 9) });
      const q = salto(t, p, 1e9, .55); lugar(pudim, 1480, 590, { s: q.s, o: q.o });
      bri.forEach((b, i) => { const u = salto(t, p + .2 + i * .15); lugar(b, [1250, 1700, 1560][i], [420, 480, 300][i], { s: u.s * (.85 + .2 * Math.sin(t * 6 + i * 2)), o: u.o }); });
    };
  });
  cena('e4', F('e4').de - .12, 'laranja', 'chicote', .5, (e) => {
    const nomes = ['5 minutos', '10 minutos', '30 minutos'], fichas = nomes.map((n, i) => el(e, 'cartao', n, { fontSize: '120px', width: '760px', height: '190px', borderRadius: '95px', paddingBottom: '16px' }));
    const riscos = [1, 2].map(i => el(fichas[i], '', '', { position: 'absolute', left: '40px', top: '86px', height: '16px', width: '680px', borderRadius: '8px', background: '#D63A2F', transformOrigin: '0 50%' })), ok = desenho(e, 'check-mark-button', 150);
    const mais = diz('e4', 'mais') - .1, b = diz('e4', 'tela') - .15, g = diz('e4', 'gasta') - .1, fim = F('e4').ate + .35;
    const f = new Fone(e); f.desenho('receita', RECEITA); const pilha = el(e, 'peca', '<div style="position:absolute;right:-46px;top:104px;width:40px;height:132px;border-radius:0 26px 26px 0;background:#fff"></div><div style="position:absolute;inset:0;border:20px solid #fff;border-radius:60px"></div><i style="position:absolute;left:40px;top:40px;bottom:40px;border-radius:28px"></i>', { width: '760px', height: '340px' }), carga = pilha.querySelector('i');
    const num = el(e, 'peca', '', { fontSize: '170px' });
    som(mais, 'risca', 1); som(mais + .22, 'risca', .9); som(g, 'desce', 1);
    return (t, c) => {
      const some = sv(en(t, b - .1, b + .25)), s = nomes.map((_, i) => salto(t, c.de + .05 + i * .1));
      fichas.forEach((x, i) => { const k = i ? io(en(t, mais + (i - 1) * .22, mais + .35 + (i - 1) * .22)) : 0; lugar(x, 960 - 900 * some, 250 + 225 * i, { s: s[i].s * (i ? 1 - .08 * k : 1 + .05 * sv(en(t, mais, mais + .4))), o: s[i].o * (1 - .45 * k) * (1 - some) }); if (i) riscos[i - 1].style.transform = `scaleX(${k})`; });
      const q = salto(t, mais, b - .1); lugar(ok, 1440, 250, { s: q.s, o: q.o });
      const v = io(en(t, b, b + .6)); f.camera({ x: mix(-500, 480, v), y: 500, px: 540, py: 1130, l: 620, ry: 12, rz: -2 });
      const nivel = mix(90, 12, sv(en(t, g, fim))), p = salto(t, b + .15, 1e9, .5); lugar(pilha, 1320, 400, { s: p.s, o: p.o }); lugar(num, 1300, 690, { s: p.s, o: p.o });
      carga.style.width = 680 * nivel / 100 + 'px'; carga.style.background = nivel > 50 ? '#3DDC84' : nivel > 25 ? AMARELO : '#FF3B30'; num.textContent = Math.round(nivel) + '%';
    };
  });

  /* ---------- Pronto, o antes e o depois, o resumo e a despedida ---------- */
  cena('f1', F('f1').de - .15, 'verde', 'circulo', .5, (e) => {
    const conf = [...Array(90)].map((_, i) => { const r = n => (Math.sin(i * 127.1 + n * 311.7) * 43758.5453 % 1 + 1) % 1; return { e: el(e, 'peca', '', { width: 18 + 16 * r(1) + 'px', height: 30 + 18 * r(2) + 'px', background: ['#FFD43B', '#FF7A59', '#5AC8FA', '#fff', '#B48CFF'][i % 5], borderRadius: '5px' }), x: 1920 * r(3), v: 420 + 380 * r(4), a: r(5), g: 200 + 500 * r(6) }; });
    const ok = el(e, 'peca', '<svg viewBox="0 0 100 100" width="430"><circle cx="50" cy="50" r="48" fill="#fff"/><path d="M27 52 L44 69 L75 33" fill="none" stroke="#0F9A63" stroke-width="11" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/></svg>', { lineHeight: 0 });
    const w = titulo(e, [['Pronto!', diz('f1', 'pronto') - .05]], 160, 560, 260, 1600, { justifyContent: 'center' }), p = ok.querySelector('path'), a = F('f1').de;
    som(a, 'festa', 1); som(a + .3, 'sino', 1);
    return t => {
      const s = salto(t, a - .05, 1e9, .5); lugar(ok, 960, 310, { s: s.s, o: s.o }); p.style.strokeDashoffset = 1 - sai(en(t, a + .25, a + .7)); w.em(t);
      conf.forEach(c => { const d = t - a - c.a * .5; lugar(c.e, c.x + 40 * Math.sin(d * 3 + c.a * 9), -60 + c.v * d + 40 * d * d, { o: d > 0 ? 1 : 0, g: c.g * d, extra: `scaleY(${Math.cos(d * 7 + c.a * 6)})` }); });
    };
  });
  cena('f2', F('f2').de - .12, 'marinho', 'chicote', .5, (e) => {
    const f = [0, 1].map(() => { const x = new Fone(e); x.desenho('receita', RECEITA); return x; }), sono = dorme(e, 220);
    const r = [['Antes', '#8FA3C4'], ['Agora', AMARELO]].map(([x, c]) => el(e, 'peca', x, { fontSize: '110px', background: c, color: NOITE, borderRadius: '34px', padding: '6px 46px 16px', zIndex: 5 }));
    const rel = [0, 1].map(i => { const x = relogio(e, 420, { cor: i ? AMARELO : '#FF7A6B', dentro: '#0A1B38', raio: 99, fundo: 'rgba(255,255,255,.22)' }); x.style.zIndex = 4; return x; });
    const a = diz('f2', 'antes') - .1, ap = disse('f2', 'segundos') - .1, b = diz('f2', 'agora') - .1, fim = F('f2').ate + .9;
    som(a, 'pop', .9); for (let i = 0; i < 5; i++) som(mix(a + .3, ap, i / 5), 'tique', .7); som(ap, 'apaga', 1); som(b, 'pop', 1); for (let i = 0; i < 10; i++) som(mix(b + .2, fim, i / 10), 'tique', .5); som(fim, 'sino', .9);
    return (t, c) => {
      const entra = io(en(t, c.de - .1, c.de + .6)), kb = sv(en(t, b, b + .45)), k0 = en(t, a + .2, ap), k1 = en(t, b + .1, fim);
      f[0].camera({ x: mix(-500, 520, entra), y: 640, px: 540, py: 1130, l: 640, ry: 6 }); f[1].camera({ x: mix(2400, 1400, entra), y: 640, px: 540, py: 1130, l: 640, ry: -6 });
      f[0].apagar(apagando(t, ap)); f[1].raiz.style.filter = `brightness(${mix(.42, 1, kb)})`;
      const s = salto(t, a), u = salto(t, b); lugar(r[0], 520, 100, { s: s.s, o: s.o, g: -3 }); lugar(r[1], 1400, 100, { s: u.s * 1.1, o: u.o, g: 3 });
      lugar(rel[0], 520, 670, { s: s.s, o: s.o }); lugar(rel[1], 1400, 670, { s: u.s, o: u.o });
      rel[0].volta(.1 * k0); rel[1].volta(Math.min(.9999, k1)); [[0, 30 * k0], [1, 300 * k1]].forEach(([i, v]) => { rel[i].meio.innerHTML = `<div style="font-size:132px">${minutos(v)}</div>`; });
      const q = salto(t, ap + .35), [x, y] = f[0].ponto(540, 640); lugar(sono, x, y, { s: q.s, o: q.o });
    };
  });
  cena('f3', F('f3').de - .12, 'teal', 'perto', .5, (e) => {
    const f = new Fone(e); f.desenho('receita', RECEITA); const m = new Mao(e); f.botao.style.cssText = 'position:absolute;right:-74px;top:700px;width:56px;height:340px;border-radius:22px;background:#FFD43B;z-index:-1';
    const bt = diz('f3', 'botao') - .1, tq = diz('f3', 'hora') - .15, w = titulo(e, [['Acabou', diz('f3', 'acabou') - .05], ['|'], ['de usar?', diz('f3', 'usar') - .1, { cor: AMARELO }]], 1080, 270, 190, 820), w2 = titulo(e, [['Botão', bt], ['|'], ['do lado', diz('f3', 'lado') - .06, { cor: AMARELO }]], 1160, 64, 168, 720);
    som(diz('f3', 'usar') - .1, 'pop', .8); som(bt, 'pop', .9); som(tq, 'botao', 1); som(tq + .06, 'apaga', 1);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 560, y: 520, px: 540, py: 1000, l: 700, ry: 10 }], [bt - .2, { ry: 4 }], [bt + .7, { x: 470, y: 670, px: 640, py: 900, l: 980, ry: 0 }]]));
      f.apagar(apagando(t, tq + .06)); const p = aperto(t, tq, tq + .2), brilho = t > bt ? .5 + .5 * Math.sin((t - bt) * 7) : 0; f.botao.style.transform = `translateX(${-26 * p}px)`; f.botao.style.boxShadow = `0 0 ${20 + 60 * brilho}px ${10 * brilho}px rgba(255,212,59,.75)`;
      const [gx, gy] = f.ponto(1080 + 74 - 26 * p, 870), k = io(en(t, bt + .5, tq - .15)); m.por(mix(gx + 620, gx + 6, k), gy + 30, { o: sv(en(t, bt + .45, bt + .8)), aperto: p, tam: 420, giro: -96 });
      w.em(t, bt - .3); w2.em(t);
    };
  });
  cena('f4', F('f4').de - .12, 'marinho', 'sobe', .5, (e) => {
    const quando = [diz('f4', 'engrenagem'), diz('f4', 'tela'), diz('f4', 'tempo'), diz('f4', 'cinco')].map(x => x - .1), nomes = ['Engrenagem', 'Tela', 'Tempo limite<br>da tela', '5 minutos'];
    const c = nomes.map((n, i) => {
      const x = el(e, 'peca', '', { width: '430px', height: '700px', borderRadius: '48px', background: `linear-gradient(160deg, ${COR[PASSOS[i]][0]}, ${COR[PASSOS[i]][1]})`, boxShadow: '0 30px 70px rgba(0,0,0,.4)', border: '6px solid rgba(255,255,255,.22)' });
      el(x, '', i + 1 + '', { position: 'absolute', left: '50%', top: '34px', width: '128px', height: '128px', marginLeft: '-64px', borderRadius: '50%', background: '#fff', color: COR[PASSOS[i]][0], fontSize: '96px', lineHeight: '122px', textAlign: 'center' });
      el(x, '', n, { position: 'absolute', left: 0, right: 0, bottom: i === 2 ? '50px' : '88px', textAlign: 'center', fontSize: ['60px', '84px', '64px', '78px'][i], lineHeight: '1.06' });
      if (i === 1) el(x, '', 'Samsung: Visor', { position: 'absolute', left: 0, right: 0, bottom: '40px', textAlign: 'center', fontSize: '42px', fontWeight: 600 });
      return x;
    });
    const g = engrenagem(c[0], 220, { bola: 'rgba(255,255,255,.16)', sombra: false }); Object.assign(g.style, { left: '99px', top: '216px' });
    const figura = (i, h, css) => el(c[i], '', h, { position: 'absolute', left: 0, right: 0, top: '196px', height: '250px', display: 'flex', alignItems: 'center', justifyContent: 'center', ...css });
    figura(1, '<svg viewBox="0 0 24 24" width="220" fill="#fff"><path d="M20 8.69V4h-4.69L12 .69 8.69 4H4v4.69L.69 12 4 15.31V20h4.69L12 23.31 15.31 20H20v-4.69L23.31 12 20 8.69zM12 18c-.89 0-1.74-.2-2.5-.55C11.56 16.5 13 14.42 13 12s-1.44-4.5-3.5-5.45C10.26 6.2 11.11 6 12 6c3.31 0 6 2.69 6 6s-2.69 6-6 6z"/></svg>');
    figura(2, '<img src="ic/stopwatch.svg" width="230">'); figura(3, `<span style="font-size:300px;color:${AMARELO}">5</span>`);
    quando.forEach(q => som(q, 'pop', 1)); som(quando[3] + .3, 'sino', .6);
    const w = titulo(e, [['Vamos', diz('f4', 'vamos') - .05], ['|'], ['repetir?', diz('f4', 'repetir') - .05, { cor: AMARELO }]], 160, 220, 250, 1600, { justifyContent: 'center' }); som(diz('f4', 'repetir') - .05, 'pop', .8);
    return t => { w.em(t, quando[0] - .3); c.forEach((x, i) => { const s = salto(t, quando[i], 1e9, .5), p = aparece(t, quando[i], quando[i] + .9, .25, .5); lugar(x, 285 + 450 * i, 420, { s: s.s * (.96 + .05 * p), o: s.o, g: (1 - Math.min(1, s.o)) * 8 }); if (!i) g.girar(t * 26); }); };
  });
  cena('f5', F('f5').de - .12, 'roxo', 'chicote', .5, (e) => {
    const joia = desenho(e, 'thumbs-up', 460), aj = F('f5').de + .02, me = diz('f5', 'mande') - .1, f = new Fone(e), m = new Mao(e), cara = desenho(e, 'old-man-medium-skin-tone', 430), bravo = desenho(e, 'speech-balloon', 1); f.desenho('receita', RECEITA);
    const env = el(e, 'cartao', '<svg viewBox="0 0 24 24" width="120" fill="#4420B8"><path d="M8 5v14l11-7z"/></svg>', { width: '230px', height: '166px', borderRadius: '38px' });
    const toques = [0, 1, 2, 3].map(i => mix(diz('f5', 'tocando') - .15, disse('f5', 'apagar') - .25, i / 3)), chega = me + .75;
    som(aj, 'pop', .9); som(me, 'sobe', .8); som(chega, 'pop', 1); toques.forEach(x => som(x, 'toc', .9));
    return (t, c) => {
      const j = salto(t, aj, me + .1, .5); lugar(joia, 960, 440, { s: j.s, o: j.o, g: 6 * Math.sin(t * 5) });
      const v = io(en(t, me - .1, me + .6)); f.camera({ x: mix(2500, 1330, v), y: 520, px: 540, py: 1130, l: 620, ry: -12, rz: 2 });
      const k = io(en(t, me, chega)), s = salto(t, me + .35, 1e9, .5); lugar(cara, 520, 440 + 4 * Math.sin(t * 4), { s: s.s, o: s.o, g: 4 + 3 * Math.sin(t * 3) });
      lugar(env, mix(-160, 520, k), mix(820, 330, k) - 160 * Math.sin(Math.PI * k), { o: k > 0 && k < 1 ? 1 : 0, g: -16 + 24 * k });
      // a tela vai escurecendo, e o dedo dele a acorda, de novo e de novo
      let ult = me + .3; for (const x of toques) if (t >= x) ult = x; f.apagar(.72 * sv(en(t, ult + .1, ult + 1.0)));
      const prox = toques.find(x => t < x + .16) || toques[3], [gx, gy] = f.ponto(560, 1250), p = aperto(t, prox); m.por(gx + 60 * (1 - p), gy + 70 * (1 - p), { o: sv(en(t, me + .5, me + .9)), aperto: p, tam: 330 }); m.ondas(gx, gy, t, toques.filter(x => t >= x).pop() ?? 1e9, 1.3);
    };
  });
  cena('f6', F('f6').de - .12, 'teal', 'sobe', .5, (e) => {
    const c = el(e, 'cartao', '', { width: '1560px', height: '290px', justifyContent: 'flex-start', padding: '0 60px', gap: '44px', fontSize: '96px', fontWeight: 600 });
    img(c, 'ic/older-person.svg', { width: '190px' }); const x = el(c, '', ''), frase = 'O mais difícil é…', ini = diz('f6', 'que') - .1, fim = diz('f6', 'voce') + .2;
    const s1 = seta(e, { alto: 330 }), p = diz('f6', 'embaixo') - .35; som(F('f6').de, 'pop', .9); som(p, 'pop', .8); som(ini, 'tecla', .8);
    return t => {
      const s = salto(t, F('f6').de), k = en(t, ini, fim); lugar(c, 960, 270, { s: s.s, o: s.o });
      x.innerHTML = frase.slice(0, Math.round(frase.length * k)) + `<span style="opacity:${(t * 2 % 1) < .55 ? 1 : 0};color:#0E9A97">|</span>`;
      const u = salto(t, p); lugar(s1, 960, 640 + 34 * Math.abs(Math.sin(t * 4.2)), { s: u.s, o: u.o, g: 180 });
    };
  });
  cena('f7', F('f7').de - .12, 'amarelo', 'circulo', .55, (e) => {
    const tart = desenho(e, 'turtle', 560), mao = desenho(e, 'waving-hand-medium-light-skin-tone', 250), cor = [0, 1, 2, 3, 4].map(() => desenho(e, 'red-heart', 130));
    const w = titulo(e, [['Até', diz('f7', 'ate') - .05], ['o', diz('f7', 'o') - .05], ['próximo!', diz('f7', 'proximo') - .05, { cor: TERRA }]], 160, 640, 210, 1600, { color: NOITE, justifyContent: 'center' });
    som(F('f7').de, 'pop', 1); som(diz('f7', 'proximo') - .05, 'sino', .8);
    return t => {
      const s = salto(t, F('f7').de - .05, 1e9, .55), a = diz('f7', 'ate') - .1, q = salto(t, a); w.em(t);
      lugar(tart, 900, 350 + 8 * Math.sin(t * 4), { s: s.s, o: s.o, g: 2.5 * Math.sin(t * 4), extra: 'scaleX(-1)' }); lugar(mao, 1330, 250, { s: q.s, o: q.o, g: 20 * Math.sin((t - a) * 9) });
      cor.forEach((c, i) => { const d = t - F('f7').de - .35 - i * .3, k = en(d, 0, 2.4); lugar(c, [430, 1560, 600, 1660, 1200][i] + 30 * Math.sin(d * 3 + i), 540 - 430 * k, { s: mix(.4, 1, sai(k)), o: d > 0 ? Math.min(1, d * 4) * (1 - sv(en(k, .6, 1))) : 0, g: 12 * Math.sin(d * 3 + i) }); });
    };
  });
  return [['b1', 'c1', 'd1', 'e1'], 'f1'];
}
/* Onde ficam as opções na página do tempo limite: a altura do meio de cada linha. */
const OPCOES = [788, 958, 1128, 1298, 1468, 1638, 1808], MEIO_DAS_OPCOES = 1180;
