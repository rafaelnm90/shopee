'use strict';
/* A versão calma: o celular parado à direita, uma instrução grande de cada vez à esquerda e a frase da voz embaixo. */
const palco = document.getElementById('palco'), LAR = '#E8590C';
const anima = [];
const textos = [];
/* Um texto da coluna da esquerda: entra subindo de leve e sai antes do seguinte. */
function texto(html, de, ate, css = {}) { textos.push({ e: el(palco, 'texto', html, css), de, ate }); }

/* O que importa salta da tela, maior e com a borda laranja: a região (x1, y1, x2, y2) da imagem, no lugar `na` da tela. */
class Salta {
  constructor(arquivo, reg, raio = 36) {
    this.reg = reg; this.e = el(palco, 'salta', '', { borderRadius: raio + 'px' });
    const [x1, y1, x2, y2] = reg; this.l = x2 - x1; this.a = y2 - y1;
    Object.assign(this.e.style, { width: this.l + 'px', height: this.a + 'px', boxSizing: 'content-box' });
    this.i = img(this.e, `telas/${arquivo}.png`, { position: 'absolute', left: -x1 + 'px', top: -y1 + 'px', width: '1080px' });
  }
  /* de: [x, y, escala] no quadro; para: idem; k: quanto já saltou */
  por(de, para, k, o = 1) {
    const s = mix(de[2], para[2], k); this.c = [mix(de[0], para[0], k), mix(de[1], para[1], k), s];
    this.e.style.visibility = k <= .002 && o < 1 || o <= .003 ? 'hidden' : 'visible'; this.e.style.opacity = o;
    this.e.style.transform = `translate(${this.c[0]}px,${this.c[1]}px) translate(-50%,-50%) scale(${s})`;
  }
  ponto(px, py) { return [this.c[0] + (px - (this.reg[0] + this.reg[2]) / 2) * this.c[2], this.c[1] + (py - (this.reg[1] + this.reg[3]) / 2) * this.c[2]]; }
}

function montar() {
  const f = new Fone(palco, { brilho: false });
  const c = {}; for (const [n, a] of [['lista0', 'lista'], ['grande0', 'lista_enorme'], ['home', 'home'], ['gaveta', 'gaveta'], ['lista', 'lista'], ['tela', 'tela'], ['padrao', 'fonte_padrao'], ['g1', 'fonte_grande'], ['grande', 'fonte_grande'], ['e1', 'fonte_enorme'], ['enorme', 'fonte_enorme'], ['fim', 'lista_enorme']]) c[n] = f.camada(n, a);
  c.g1.style.clipPath = c.e1.style.clipPath = 'inset(1812px 0 0 0)';
  const f2 = new Fone(palco, { brilho: false }); f2.camada('lista');
  const mostra = (i, k) => { i.style.opacity = k; i.style.visibility = k <= .003 ? 'hidden' : 'visible'; };
  const S = 560 / 1080, X = 1405, TOPO = 48;
  const noQuadro = (px, py, alto) => [X + (px - 540) * S, TOPO + (py - alto) * S];

  /* ---------- Textos da esquerda ---------- */
  const F1 = k => F(k).de - .1, SAI_F2 = F('f3').de - .75;
  texto('A letra está<br><b>pequena</b><br>demais?', F1('a1') - .4, F1('a3'), { top: '120px', fontSize: '132px' });
  texto('Isso tem<br><b>jeito!</b>', F1('a3'), F1('a4'), { fontSize: '170px', top: '150px' });
  texto('Como<br>aumentar<br>a <b>letra</b> do<br>celular', F1('a4'), F1('b1') - .1, { top: '70px', fontSize: '146px' });
  texto('Procure a<br><b>engrenagem</b>', F1('b1'), F1('b3'));
  texto('Arraste<br>o dedo<br><b>para cima</b>', F1('b3'), F1('b5'));
  texto('Toque na<br><b>engrenagem</b><small>Uma vez só.</small>', F1('b5'), F1('c1') - .1);
  texto('Procure<br>a palavra<br><b>Tela</b>', F1('c1'), F1('c2'));
  texto('Arraste<br><b>para cima</b>,<br>devagar', F1('c2'), F1('c3'));
  texto('Toque em<br><b>Tela</b>', F1('c3'), F1('c4'));
  texto('No Samsung,<br>é <b>Visor</b><small>Visor e Tela são<br>a mesma coisa.</small>', F1('c4'), F1('d1') - .1);
  texto('Toque em<br><b>Tamanho<br>da fonte</b>', F1('d1'), F1('d2'));
  texto('<b>Fonte</b><br>é a letra', F1('d2'), F1('d3'));
  texto('Procure<br><b>fonte</b><br>ou <b>texto</b>', F1('d3'), F1('e1') - .1);
  texto('Escolha<br>o <b>tamanho</b><br>da letra', F1('e1'), F1('e2'));
  texto('Toque em<br><b>Grande</b>', F1('e2'), F1('e3'));
  texto('Toque em<br><b>Enorme</b>', F1('e3'), F1('e4'));
  texto('Tem uma<br><b>bolinha</b>?', F1('e4'), F1('e5'));
  texto('Arraste<br>para a<br><b>direita</b>', F1('e5'), F1('e6'));
  texto('Até ficar<br><b>bom para<br>você</b>', F1('e6'), F1('f1') - .1);
  texto('<b>Pronto!</b><small>O celular já<br>guardou sozinho.</small>', F1('f1'), F1('f2'), { fontSize: '190px', top: '330px' });
  texto('Vamos<br><b>repetir?</b>', F1('f3'), diz('f3', 'engrenagem') - .25, { fontSize: '170px', top: '250px' });
  texto('<b>Te ajudou?</b><br>Mande para<br>quem precisa', F1('f4'), F1('f5'), { top: '110px', fontSize: '116px' });
  texto('Me conte<br><b>aqui<br>embaixo</b>', F1('f5'), F1('f6'), { top: '110px' });
  texto('<b>Até o<br>próximo!</b>', F1('f6'), 1e9, { fontSize: '190px', top: '190px' });

  /* ---------- O passo, no alto ---------- */
  const passos = ['b1', 'c1', 'd1', 'e1', 'f1'];
  passos.slice(0, 4).forEach((k, i) => {
    const e = el(palco, 'cab', `<em>${i + 1}</em><span>Passo ${i + 1} de 4<br>${[0, 1, 2, 3].map(n => `<i style="${n <= i ? 'background:#D63E0A' : ''}"></i>`).join('')}</span>`);
    const de = F1(k), ate = F1(passos[i + 1]) - .1; som(de, 'passo', .8);
    anima.push(t => { const o = Math.min(sv(en(t, de, de + .4)), 1 - sv(en(t, ate - .25, ate))); mostra(e, o); const s = salto(t, de, 1e9, .5); e.firstChild.style.transform = `scale(${s.s})`; });
  });

  /* ---------- Os desenhos da esquerda ---------- */
  const vo = img(palco, 'ic/old-woman-medium-light-skin-tone.svg', { position: 'absolute', left: 0, top: 0, width: '260px' }), oc = img(palco, 'ic/glasses.svg', { position: 'absolute', left: 0, top: 0, width: '158px' });
  const sorri = img(palco, 'ic/smiling-face-with-smiling-eyes.svg', { position: 'absolute', left: 0, top: 0, width: '260px' });
  const bolas = [1, 2, 3, 4].map(i => el(palco, '', i + '', { position: 'absolute', left: 0, top: 0, width: '104px', height: '104px', borderRadius: '50%', background: '#D63E0A', color: '#fff', fontSize: '76px', lineHeight: '98px', textAlign: 'center' }));
  const g = engrenagem(palco, 260); const nomes = ['Configurar', 'Configurações'].map(n => el(palco, 'cartao', n, { fontSize: '66px', padding: '14px 34px 20px', borderRadius: '28px' }));
  const joia = img(palco, 'ic/thumbs-up.svg', { position: 'absolute', left: 0, top: 0, width: '230px' }), gente = ['old-man-medium-skin-tone', 'older-person-medium-dark-skin-tone', 'old-woman-light-skin-tone'].map(n => img(palco, `ic/${n}.svg`, { position: 'absolute', left: 0, top: 0, width: '220px' }));
  const balao = el(palco, 'cartao', '', { width: '840px', height: '150px', justifyContent: 'flex-start', gap: '26px', paddingLeft: '30px', fontSize: '64px', fontWeight: 600 }); img(balao, 'ic/older-person.svg', { width: '106px' }); const escrito = el(balao, '', '');
  const desce = seta(palco, { cor: LAR, alto: 170 }), abraco = img(palco, 'ic/smiling-face-with-open-hands.svg', { position: 'absolute', left: 0, top: 0, width: '220px' });
  anima.push(t => {
    let s = salto(t, F('a2').de, F1('a3'), .5); const oo = diz('a2', 'conseguir'), k = mola(en(t, oo, oo + .5));
    lugar(vo, 230, 712, s); lugar(oc, 228, mix(592, 707, k), { o: s.o * en(t, oo, oo + .12) });
    s = salto(t, F('a3').de + .2, F1('a4'), .5); lugar(sorri, 230, 730, s);
    bolas.forEach((b, i) => { const q = salto(t, diz('a5', 'quatro') - .1 + i * .25, F1('b1') - .1, .5); lugar(b, 146 + 136 * i, 790, q); });
    s = salto(t, diz('b1', 'no') - .1, F1('b3'), .5); g.girar(t * 18); lugar(g, 230, 720, s);
    ['configurar', 'configuracoes'].forEach((n, i) => { const q = salto(t, diz('b2', n) - .05, F1('b3'), .45); lugar(nomes[i], i ? 660 : 605, i ? 785 : 655, q); });
    s = salto(t, F('f4').de + .3, F1('f5'), .5); gente.forEach((p, i) => { const q = salto(t, diz('f4', 'mande') + i * .3, F1('f5'), .5); lugar(p, 210 + 250 * i, 700, q); }); lugar(joia, 860, 690, { ...s, o: 0 });
    s = salto(t, F('f5').de + .1, F1('f6'), .5); lugar(balao, 510, 640, s); const fr = 'Quero aprender a…', de = diz('f5', 'o') - .1; escrito.innerHTML = fr.slice(0, Math.round(fr.length * en(t, de, diz('f5', 'aprender') + .5))) + `<span style="opacity:${t * 2 % 1 < .55 ? 1 : 0};color:${LAR}">|</span>`;
    s = salto(t, diz('f5', 'embaixo') - .3, F1('f6'), .5); lugar(desce, 820, 330 + 16 * Math.sin(t * 4), { ...s, g: 180 });
    s = salto(t, F('f6').de, 1e9, .5); lugar(abraco, 205, 750, s);
  });
  [diz('b2', 'configurar'), diz('b2', 'configuracoes')].forEach(x => som(x - .05, 'pop', .6)); [0, 1, 2, 3].forEach(i => som(diz('a5', 'quatro') - .1 + i * .25, 'pop', .6));
  som(F('a3').de + .2, 'sino', .6); [0, 1, 2].forEach(i => som(diz('f4', 'mande') + i * .3, 'pop', .6)); som(diz('f5', 'o') - .1, 'tecla', .6);

  /* ---------- O celular ---------- */
  const sG = new Salta('gaveta', [440, 690, 640, 975], 40), sT = new Salta('lista', [16, 2141, 1064, 2325]), sF = new Salta('tela', [16, 1938, 1064, 2124]), sB = new Salta('fonte_padrao', [566, 1866, 784, 2172], 44), sE = new Salta('fonte_grande', [836, 1866, 1054, 2172], 44);
  const reg = [84, 930, 996, 1440], sL = new Salta('fonte_padrao', reg, 44), l2 = ['fonte_grande', 'fonte_enorme'].map(n => img(sL.e, `telas/${n}.png`, { position: 'absolute', left: -reg[0] + 'px', top: -reg[1] + 'px', width: '1080px' })), fio = el(sL.e, '', '', { position: 'absolute', left: 0, right: 0, height: '12px', background: LAR, boxShadow: '0 0 40px 12px rgba(232,89,12,.45)' });
  const m = new Mao(palco, LAR); m.e.style.zIndex = 20; m.aneis.forEach(a => { a.style.zIndex = 19; });
  const luz = new Holofote(f, { cor: 'transparent', escuro: .38, borda: 0 });
  const tb = diz('b5', 'toque') + .45, tc = diz('c3', 'toque') + .5, td = diz('d1', 'fonte') + .35, te = diz('e2', 'grande') + .1, tn = diz('e3', 'enorme') + .1;
  const ab = F('b5').ate + .5, ac = F('c3').ate + .5, ad = F('d1').ate + .5, og = diz('e2', 'olha') - .1, cg = diz('e2', 'letra'), ce = tn + 1.3;
  [tb, tc, td, te, tn].forEach(x => som(x, 'toc', 1)); [ab, ac, ad].forEach(x => som(x, 'abre', .7)); som(cg, 'cresce', .9); som(ce, 'cresce', 1);
  const arr = diz('b3', 'arraste') - .1, fim = disse('b3', 'cima') + .45; som(arr, 'arrasta', .9);
  const a1 = [diz('c2', 'arraste') + .05, diz('c2', 'arraste') + 1.45], a2 = [diz('c2', 'devagar') - .15, diz('c2', 'devagar') + 1.35]; som(a1[0], 'arrasta', .8); som(a2[0], 'arrasta', .8);
  const p4 = diz('a4', 'bem') - .1; som(p4, 'sobe', .6); som(F('f1').de, 'festa', .7);
  anima.push(t => {
    const alto = valor(t, [[diz('d1', 'toque') - .3, 0], [diz('d1', 'toque') + .8, 1150], [ad, 1150], [ad + .6, 0], [diz('e1', 'escolha') - .2, 0], [diz('e1', 'escolha') + .9, 1000], [og, 1000], [og + .9, 330], [F1('e3'), 330], [F1('e3') + .9, 1000], [tn + .55, 1000], [tn + 1.3, 330], [F1('e4'), 330], [F1('e4') + .5, 0]]);
    const antes = F1('f2'), depois = SAI_F2, dois = Math.min(sv(en(t, antes, antes + .6)), 1 - sv(en(t, depois, depois + .5))), some = Math.min(sv(en(t, F1('e4'), F1('e4') + .5)), 1 - sv(en(t, F1('f1') - .1, F1('f1') + .4)));
    f.camera({ x: mix(X, 1430, dois), y: TOPO, px: 540, py: mix(alto, 225, dois), l: mix(560, 780, dois), o: 1 - .8 * some });
    f2.camera({ x: mix(-500, 490, dois), y: TOPO, px: 540, py: 225, l: 780, o: dois > 0 ? 1 : 0 });
    // o que está na tela
    mostra(c.lista0, t < F1('b1') ? 1 : 0); const k4 = io(en(t, p4, p4 + 1)); mostra(c.grande0, t < F1('b1') ? (k4 > 0 ? 1 : 0) : 0); c.grande0.style.clipPath = `inset(0 0 ${100 - 100 * k4 * .7}% 0)`; if (k4 >= 1) c.grande0.style.clipPath = 'none';
    mostra(c.home, sv(en(t, F1('b1') - .1, F1('b1') + .4))); mostra(c.gaveta, t > arr - .1 ? 1 : 0);
    const kg = io(en(t, arr + .05, fim)); c.gaveta.style.transform = `translateY(${2520 * (1 - kg)}px)`;
    const kb = io(en(t, ab, ab + .55)); mostra(c.lista, sv(en(kb, 0, .4))); const rola = valor(t, [[a1[0], 0], [a1[1], 560], [a2[0], 560], [a2[1], 1120]], sv); c.lista.style.transformOrigin = '540px 830px'; c.lista.style.transform = kb < 1 ? `scale(${mix(.15, 1, kb)})` : `translateY(${-rola}px)`;
    const kc = io(en(t, ac, ac + .55)), kd = io(en(t, ad, ad + .55)); mostra(c.tela, kc > 0 ? 1 : 0); c.tela.style.transform = `translateX(${1080 * (1 - kc)}px)`; mostra(c.padrao, kd > 0 ? 1 : 0); c.padrao.style.transform = `translateX(${1080 * (1 - kd)}px)`;
    mostra(c.g1, t > te + .1 ? 1 : 0); mostra(c.grande, sv(en(t, cg, cg + .6))); mostra(c.e1, t > tn + .1 ? 1 : 0); mostra(c.enorme, sv(en(t, ce, ce + .6))); mostra(c.fim, sv(en(t, F1('e4') + .1, F1('e4') + .5)));
    // o que salta, e a mão que toca ao lado da palavra
    const salta = (s, de, ate, no, para) => { const k = Math.min(io(en(t, de, de + .6)), 1 - io(en(t, ate, ate + .35))); s.por([...no, S], para, k, k > 0 ? 1 : 0); return k; };
    const kG = salta(sG, diz('b5', 'achou') + .1, ab - .35, noQuadro(540, 832, 0), [X, 470, 1.55]);
    const kT = salta(sT, diz('c3', 'achou') + .05, ac - .35, noQuadro(540, 1113, 0), [X - 40, noQuadro(540, 1113, 0)[1], .92]); // em cima da própria linha: noutro lugar, a palavra Tela aparecia duas vezes
    const kF = salta(sF, diz('d1', 'toque') + .5, ad - .35, noQuadro(540, 2031, alto), [X - 40, 470, .92]);
    const kB = salta(sB, diz('e2', 'toque') - .1, te + .5, noQuadro(675, 2019, alto), [X + 70, 520, 1.5]);
    const kE = salta(sE, diz('e3', 'toque') - .1, tn + .5, noQuadro(945, 2019, alto), [X + 120, 520, 1.5]);
    let fioL = 0; const vez = t < F1('e3') + .5 ? [og + .15, F1('e3') + .05] : [tn + .75, F1('e4') - .1]; const kL = salta(sL, ...vez, noQuadro(540, 1185, alto), [X - 40, 470, 1.0]); l2.forEach((i, n) => { const q = n ? ce : cg, x = io(en(t, q, q + 1)); mostra(i, x > 0 ? 1 : 0); i.style.clipPath = x < 1 ? `inset(0 0 ${2520 - mix(reg[1], reg[3], x)}px 0)` : 'none'; if (x > 0 && x < 1) fioL = x; });
    fio.style.visibility = fioL ? 'visible' : 'hidden'; fio.style.top = fioL * (reg[3] - reg[1]) - 6 + 'px';
    luz.por(-60, -60, -50, -50, 0, Math.max(kG, kT, kF, kB, kE, kL));
    const toque = (s, tq, px, py, ate) => { const [x, y] = s.ponto(px, py), k = io(en(t, tq - .95, tq - .12)), foge = 130 * io(en(t, tq + .35, tq + .85)); m.por(mix(x + 260, x, k) + foge, mix(y + 330, y, k) + foge, { o: Math.min(sv(en(t, tq - .95, tq - .6)), 1 - sv(en(t, ate - .2, ate))), aperto: aperto(t, tq), tam: 250 }); m.ondas(x, y, t, tq, 1.1); };
    if (t > tb - 1 && t < ab) toque(sG, tb, 560, 830, ab - .1); else if (t > tc - 1 && t < ac) toque(sT, tc, 780, 2235, ac - .1); else if (t > td - 1 && t < ad) toque(sF, td, 780, 2035, ad - .1); else if (t > te - 1 && t < te + .8) toque(sB, te, 690, 1965, te + .75); else if (t > tn - 1 && t < tn + .8) toque(sE, tn, 960, 1965, tn + .75);
    else {
      const arrasto = (de, ate, y1, y2, entra, sai1) => { const [x, y] = noQuadro(600, mix(y1, y2, sv(en(t, de, ate))), 0), k = io(en(t, entra, entra + .6)); m.por(mix(x + 160, x, k), mix(y + 260, y, k), { o: Math.min(sv(en(t, entra, entra + .4)), 1 - sv(en(t, sai1, sai1 + .3))), aperto: Math.min(sv(en(t, de - .15, de)), 1 - sv(en(t, ate, ate + .15))), tam: 230 }); };
      if (t > arr - 2 && t < fim + .6) { const [x, y] = noQuadro(600, mix(1260, 420, kg), 0), k = io(en(t, diz('b3', 'dedo') - .4, diz('b3', 'meio'))); m.por(mix(x + 160, x, k), mix(y + 260, y, k), { o: Math.min(sv(en(t, diz('b3', 'dedo') - .4, diz('b3', 'dedo'))), 1 - sv(en(t, fim + .1, fim + .4))), aperto: Math.min(sv(en(t, arr - .2, arr)), 1 - sv(en(t, fim, fim + .15))), tam: 230 }); }
      else if (t > a1[0] - 1 && t < a2[0] - .3) arrasto(...a1, 1240, 680, a1[0] - .85, 1e9); else if (t >= a2[0] - .3 && t < a2[1] + .6) arrasto(...a2, 1240, 680, -9, a2[1] + .15);
      else m.e.style.visibility = 'hidden';
      m.ondas(0, 0, -9, 0);
    }
  });

  /* ---------- A bolinha na linha (celulares com régua) ---------- */
  const regua = el(palco, 'cartao', '', { width: '860px', height: '560px', zIndex: 12 });
  const amostra = el(regua, '', 'Que bom ler!', { position: 'absolute', left: '50%', top: '50px', height: '230px', display: 'flex', alignItems: 'center', fontSize: '134px', fontWeight: 700 });
  el(regua, '', 'A', { position: 'absolute', left: '56px', top: '372px', fontSize: '60px', color: '#53627C' }); el(regua, '', 'A', { position: 'absolute', right: '46px', top: '334px', fontSize: '116px', color: '#53627C' });
  el(regua, '', '', { position: 'absolute', left: '140px', width: '560px', top: '398px', height: '22px', borderRadius: '11px', background: '#E3DCCB' }); const cheio = el(regua, '', '', { position: 'absolute', left: '140px', top: '398px', height: '22px', borderRadius: '11px', background: LAR });
  const bola = el(regua, '', '', { position: 'absolute', left: 0, top: 0, width: '104px', height: '104px', borderRadius: '50%', background: LAR, border: '9px solid #fff', boxShadow: '0 8px 22px rgba(0,0,0,.32)' }), m2 = new Mao(palco, LAR); m2.e.style.zIndex = 21;
  const bl = diz('e4', 'bolinha'), ar = diz('e5', 'arraste') - .05, ade = F('e5').ate + .4, me = diz('e6', 'mexer'); som(bl, 'pop', .8); som(ar, 'arrasta', .8);
  anima.push(t => {
    const s = salto(t, F('e4').de, F1('f1') - .1, .5), v = valor(t, [[ar, .14], [ade, .86], [me, .86], [me + 1, .42], [me + 2.2, .80]], sv), x = 140 + 560 * v;
    lugar(regua, X - 20, 460, s); cheio.style.width = x - 140 + 'px'; lugar(bola, x, 409, { s: 1 + .25 * aparece(t, bl, bl + 1.1, .25, .45) }); amostra.style.transform = `translateX(-50%) scale(${mix(.42, .98, v)})`;
    const px = X - 20 - 430 + x, py = 460 - 280 + 417, k = io(en(t, diz('e5', 'dedo') - .45, diz('e5', 'bolinha') + .1)); m2.por(mix(px + 220, px, k), mix(py + 260, py, k), { o: Math.min(sv(en(t, diz('e5', 'dedo') - .45, diz('e5', 'dedo'))), 1 - sv(en(t, me + 2.4, me + 2.7))), aperto: Math.min(sv(en(t, ar - .25, ar - .05)), 1 - sv(en(t, me + 2.2, me + 2.4))), tam: 240 });
  });

  /* ---------- Pronto, antes e agora, e o resumo ---------- */
  const ok = el(palco, '', '<svg viewBox="0 0 100 100" width="190"><circle cx="50" cy="50" r="48" fill="#2B8A3E"/><path d="M27 52 L44 69 L75 33" fill="none" stroke="#fff" stroke-width="11" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1"/></svg>', { position: 'absolute', left: 0, top: 0, lineHeight: 0 }), risco = ok.querySelector('path');
  const rot = [['Antes', '#53627C', '#fff'], ['Agora', '#D63E0A', '#fff']].map(([x, b, k]) => el(palco, '', x, { position: 'absolute', left: 0, top: 0, fontSize: '92px', background: b, color: k, borderRadius: '28px', padding: '4px 40px 14px', zIndex: 15 }));
  const an = diz('f2', 'antes') - .1, ag = diz('f2', 'agora') - .1; som(an, 'pop', .7); som(ag, 'sino', .8);
  const quando = ['engrenagem', 'tela', 'tamanho', 'escolha'].map(p => diz('f3', p) - .1), linhas = ['Engrenagem', 'Tela <small>(Samsung: Visor)</small>', 'Tamanho da fonte', 'Letra maior'].map((x, i) => el(palco, 'linha', `<em>${i + 1}</em><span>${x}</span>`, { top: 150 + 178 * i + 'px' }));
  quando.forEach(q => som(q, 'pop', .8)); som(quando[3] + .3, 'sino', .6);
  anima.push(t => {
    let s = salto(t, F('f1').de, F1('f2'), .5); lugar(ok, 190, 215, s); risco.style.strokeDashoffset = 1 - sai(en(t, F('f1').de + .25, F('f1').de + .75));
    s = salto(t, an, SAI_F2); lugar(rot[0], 490, 100, s); s = salto(t, ag, SAI_F2); lugar(rot[1], 1430, 100, s);
    const a = aparece(t, an, ag, .3, .3), b = aparece(t, ag, SAI_F2, .3, .3); f.raiz.style.filter = a > .01 ? `brightness(${1 - .3 * a})` : ''; f2.raiz.style.filter = b > .01 ? `brightness(${1 - .3 * b})` : '';
    linhas.forEach((l, i) => { const k = sai(en(t, quando[i], quando[i] + .5)), o = Math.min(k, 1 - sv(en(t, F1('f4') - .3, F1('f4')))); mostra(l, o); l.style.transform = `translateX(${-70 * (1 - k)}px)`; });
  });

  /* ---------- A frase da voz ---------- */
  const faixa = el(palco, 'faixa'), dentro = el(faixa), nomesF = Object.keys(T.frases); let atual = '';
  anima.push(t => {
    let k = nomesF[0]; for (const n of nomesF) if (t >= F(n).de - .12) k = n;
    if (k !== atual) { dentro.innerHTML = F(k).palavras.map(w => `<span>${w[0]}</span>`).join(' '); atual = k; }
    const ps = F(k).palavras; ps.forEach((w, i) => { const fala = t >= w[1] - .04 && t < (ps[i + 1] ? ps[i + 1][1] - .04 : F(k).ate + .15); dentro.children[i].style.color = fala ? '#FFD43B' : '#fff'; });
    dentro.style.opacity = sv(en(t, F(k).de - .12, F(k).de + .1)) * .75 + .25;
  });
}
function ir(t) {
  for (const x of textos) { const k = sai(en(t, x.de, x.de + .45)), o = Math.min(en(t, x.de, x.de + .3), 1 - sv(en(t, x.ate - .22, x.ate))); x.e.style.opacity = o; x.e.style.visibility = o <= .003 ? 'hidden' : 'visible'; x.e.style.transform = `translateY(${30 * (1 - k)}px)`; }
  anima.forEach(f => f(t));
}
window.pronto = (async () => { await carregar(); montar(); await imagens(); window.ir = ir; window.sons = sons; window.duracao = T.duracao; ir(0); return true; })();
