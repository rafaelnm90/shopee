'use strict';
/* "O som do celular está baixo demais?": as cenas, na ordem das frases do roteiro. O som aparece em tudo pelo tamanho das
 * notas: baixinho, elas saem pequenas; alto, enormes. */
const AVO = 'old-woman-medium-light-skin-tone', NETA = 'woman-medium-light-skin-tone', AVOH = 'old-man-medium-skin-tone';
/* Onde ficam os botões do lado, na altura da tela: o do volume, comprido, e o de ligar embaixo dele. */
const VOLUME = [600, 1240], LIGAR = [1330, 1590];

/* O vídeo que toca no celular: a cantora no palco, as luzes e o tempo correndo. */
function show(f) {
  const p = f.desenho('show', `<div style="position:relative;width:1080px;height:2520px;overflow:hidden;background:radial-gradient(circle at 50% 44%,#FF9A5A,#D8316F 36%,#5A1E96 70%,#1E0B4A)">${[0, 1, 2].map(() => '<i class="luz" style="position:absolute;left:390px;top:-300px;width:300px;height:2300px;background:linear-gradient(rgba(255,240,200,.5),rgba(255,240,200,0) 80%);clip-path:polygon(42% 0,58% 0,100% 100%,0 100%);transform-origin:50% 0"></i>').join('')}<img src="ic/woman-singer-medium-light-skin-tone.svg" style="position:absolute;left:70px;top:760px;width:940px"><i style="position:absolute;left:0;right:0;bottom:0;height:700px;background:linear-gradient(rgba(10,6,40,0),rgba(10,6,40,.8))"></i><i style="position:absolute;left:80px;right:80px;bottom:300px;height:18px;border-radius:9px;background:rgba(255,255,255,.35)"><b style="display:block;height:18px;border-radius:9px;background:#fff"></b></i></div>`);
  const luzes = [...p.querySelectorAll('.luz')], tempo = p.querySelector('b'), moca = p.querySelector('img');
  p.toca = t => { luzes.forEach((l, i) => { l.style.transform = `rotate(${26 * (i - 1) + 9 * Math.sin(t * 1.7 + i * 2)}deg)`; }); tempo.style.width = 12 + t * .6 % 80 + '%'; moca.style.transform = `translateY(${-16 * Math.abs(Math.sin(t * 5))}px) rotate(${4 * Math.sin(t * 5)}deg)`; };
  return p;
}
/* Este vídeo mesmo, passando no celular de quem assiste. */
const esteVideo = f => f.desenho('este', `<div style="position:relative;width:1080px;height:2520px;background:#F4F5FA;color:${NOITE}"><div style="position:absolute;left:0;top:150px;width:1080px;height:608px;overflow:hidden;background:linear-gradient(135deg,${COR.azul[0]},${COR.azul[1]})"><span style="position:absolute;left:90px;top:170px;font-size:170px;color:#fff">Passo</span><span style="position:absolute;left:610px;top:90px;width:340px;height:340px;border-radius:50%;background:#fff;color:${COR.azul[0]};font-size:260px;line-height:326px;text-align:center">1</span><img src="ic/turtle.svg" style="position:absolute;left:150px;top:370px;width:200px;transform:scaleX(-1)"><i style="position:absolute;left:0;bottom:0;height:18px;width:19%;background:${AMARELO}"></i></div><div style="position:absolute;left:52px;top:806px;font-size:88px;line-height:1.14">O som do seu celular<br>está baixo demais?</div>${[0, 1, 2].map(i => `<div style="position:absolute;left:52px;top:${1130 + 400 * i}px;display:flex;gap:44px;align-items:center"><i style="width:430px;height:300px;border-radius:44px;background:${['#CFE0FB', '#FBE3C4', '#D3F0DF'][i]}"></i><span style="display:grid;gap:34px">${linhaLisa(470)}${linhaLisa(330)}</span></div>`).join('')}</div>`);

/* A tela de quem está numa ligação: o nome, o tempo que passa e os botões. */
const BOTOES_DA_LIGACAO = [['sem microfone', 'Mudo'], ['teclado', 'Teclado'], ['som', 'Viva-voz']];
function naLigacao(f, nome, foto) {
  const p = f.desenho('ligacao', `<div style="position:relative;width:1080px;height:2520px;background:linear-gradient(170deg,#1F8A70,#0E4F4A 55%,#082B33);color:#fff;text-align:center"><div style="position:absolute;left:0;right:0;top:250px;font-size:168px;line-height:1.05">${nome}</div><div class="tempo" style="position:absolute;left:0;right:0;top:450px;font-size:92px;font-weight:600;opacity:.9">0:12</div><div style="position:absolute;left:240px;top:640px;width:600px;height:600px;border-radius:50%;background:rgba(255,255,255,.16);display:flex;align-items:center;justify-content:center"><img src="ic/${foto}.svg" style="width:470px"></div>
    ${BOTOES_DA_LIGACAO.map(([i, x], n) => `<i class="b" style="position:absolute;left:${60 + 340 * n}px;top:1420px;width:280px;height:280px;border-radius:50%;background:rgba(255,255,255,.18);display:flex;align-items:center;justify-content:center">${icone(i, 150)}</i><span style="position:absolute;left:${20 + 340 * n}px;top:1722px;width:360px;font-size:76px">${x}</span>`).join('')}<i style="position:absolute;left:390px;top:1980px;width:300px;height:300px;border-radius:50%;background:#E5433A;display:flex;align-items:center;justify-content:center"><b style="transform:rotate(135deg)">${icone('fone', 170, '#fff')}</b></i></div>`);
  const tempo = p.querySelector('.tempo'), viva = p.querySelectorAll('.b')[2];
  p.passa = s => { tempo.textContent = `0:${String(12 + Math.floor(Math.max(0, s))).padStart(2, '0')}`; };
  p.viva = k => { viva.style.background = `rgba(255,255,255,${mix(.18, 1, k)})`; viva.style.color = k > .5 ? '#0E4F4A' : '#fff'; };
  p.viva(0);
  return p;
}

/* Os botões do lado, saltados para fora: o do volume, amarelo, com o mais em cima e o menos embaixo, e o de ligar. */
function botoesDoLado(f) {
  f.botao.style.display = 'none';
  const faz = ([y1, y2], cor, h = '') => { const b = el(f.raiz, '', h, { position: 'absolute', right: '-112px', top: y1 + 'px', width: '100px', height: y2 - y1 + 'px', borderRadius: '34px', background: cor, color: NOITE, zIndex: -1, fontSize: '96px', lineHeight: 1, textAlign: 'center' }); b.aperta = k => { b.style.transform = `translateX(${-34 * k}px)`; }; return b; };
  return { volume: faz(VOLUME, AMARELO, '<span style="position:absolute;left:14px;right:0;top:10px">+</span><span style="position:absolute;left:14px;right:0;bottom:22px">−</span>'), ligar: faz(LIGAR, '#A9B4CA') };
}
/* O ponto do dedo no botão, por fora do celular. */
const noBotao = (f, y, k) => f.ponto(1080 + 112 - 34 * k, y);
/* A barrinha do volume que aparece na tela, do lado do botão: v de 0 a 1, k a presença. */
function barraDoVolume(f, nome = 'nota', cor = '#2F6BE0') {
  const e = el(f.por_cima, '', `<i style="position:absolute;left:0;right:0;bottom:0;background:${cor}"></i><span style="position:absolute;left:35px;bottom:44px">${icone(nome, 120, '#fff')}</span>`, { position: 'absolute', right: '50px', top: VOLUME[0] - 60 + 'px', width: '190px', height: '610px', borderRadius: '100px', overflow: 'hidden', background: '#E4E8F2', boxShadow: '0 24px 80px rgba(0,0,0,.5)' });
  e.nivel = (v, k = 1) => { e.firstChild.style.height = v * 100 + '%'; e.style.opacity = k; e.style.visibility = k <= .003 ? 'hidden' : 'visible'; e.style.transform = `translateX(${150 * (1 - k)}px)`; };
  return e;
}
/* O volume depois de cada aperto: começa em `v0` e sobe `passo` em cada instante de `toques`. */
const subindo = (t, toques, v0, passo) => toques.reduce((v, q) => v + passo * sai(en(t, q, q + .3)), v0);

/* As notas que saem de [x, y]: quanto mais alto o som na hora em que a nota nasce, maior ela é e mais longe vai. Quando o som
 * abaixa, as que já estão no ar encolhem junto. */
function notas(e, quantas = 7, tam = 170) {
  const n = [...Array(quantas)].map((_, i) => desenho(e, i % 3 === 1 ? 'musical-notes' : 'musical-note', tam, { filter: 'brightness(0) invert(1) drop-shadow(0 10px 18px rgba(0,0,0,.25))' }));
  return (t, [x, y], forca, { giro = 0, abre = 75, o = 1, taxa = .5, longe = 560 } = {}) => n.forEach((m, i) => {
    const f = ((t * taxa + i / quantas) % 1 + 1) % 1, k = typeof forca === 'function' ? Math.min(forca(t - f / taxa), forca(t) + .12) : forca, a = (giro - 90 + abre * (((i * 5) % quantas) / (quantas - 1) * 2 - 1)) * Math.PI / 180, r = mix(30, mix(110, longe, k), sai(f));
    lugar(m, x + r * Math.cos(a) + 18 * Math.sin(t * 3 + i), y + r * Math.sin(a), { s: mix(.2, 1.15, k) * mix(.55, 1, sai(f)), o: k <= .01 ? 0 : o * Math.min(1, f * 7) * (1 - sv(en(f, .66, 1))), g: 13 * Math.sin(t * 4 + i) });
  });
}
/* O balão de fala; `s` é o tamanho da letra. */
const balao = (pai, texto, lado = 'esquerda', tam = 150, css = {}) => el(pai, 'peca', `<span>${texto}</span><i style="position:absolute;${lado === 'esquerda' ? 'left' : 'right'}:${tam * .5}px;bottom:${-tam * .3}px;width:${tam * .5}px;height:${tam * .5}px;background:#fff;clip-path:polygon(${lado === 'esquerda' ? '0 0,100% 0,0 100%' : '0 0,100% 0,100% 100%'})"></i>`, { background: '#fff', color: NOITE, borderRadius: tam * .5 + 'px', padding: `${tam * .12}px ${tam * .5}px ${tam * .26}px`, fontSize: tam + 'px', whiteSpace: 'nowrap', boxShadow: '0 26px 60px rgba(0,0,0,.28)', ...css });

/* A borda de baixo do celular, vista de frente: a entrada do carregador e os furinhos do som. */
const FUROS = [0, 1, 2, 3, 4, 5].map(i => 1090 + 82 * i);
function borda(e) {
  const b = el(e, 'peca', '', { width: '1680px', height: '270px', borderRadius: '135px', background: 'linear-gradient(#76829B,#4A556C 18%,#343D50 62%,#222938)', boxShadow: '0 50px 110px rgba(0,0,0,.45), inset 0 4px 0 rgba(255,255,255,.28)' });
  el(b, '', '<i style="position:absolute;left:52px;right:52px;top:38px;height:16px;border-radius:8px;background:#4B566E"></i>', { position: 'absolute', left: '700px', top: '89px', width: '280px', height: '92px', borderRadius: '46px', background: '#0A0E17', boxShadow: 'inset 0 6px 12px #000, 0 2px 0 rgba(255,255,255,.2)' });
  el(b, '', '', { position: 'absolute', left: '560px', top: '121px', width: '28px', height: '28px', borderRadius: '50%', background: '#0A0E17' });
  b.furos = FUROS.map(x => el(b, '', '', { position: 'absolute', left: x - 27 + 'px', top: '108px', width: '54px', height: '54px', borderRadius: '50%', background: '#0A0E17', boxShadow: 'inset 0 6px 10px #000, 0 2px 0 rgba(255,255,255,.2)' }));
  return b;
}
/* O meio dos furinhos no quadro, com a borda em (x, y) e a escala s. */
const nosFuros = (x, y, s = 1) => [x + ((FUROS[0] + FUROS[5]) / 2 - 840) * s, y];

/* Uma torneira: `abre` (0 a 1) é a água; fechada, cai uma gota de vez em quando. */
function torneira(e, larg, cor) {
  const x = el(e, 'peca', `<svg viewBox="0 0 300 470" width="${larg}" style="display:block;overflow:visible"><g fill="none" stroke-linecap="butt"><rect class="agua" x="219" y="262" width="58" height="0" rx="20" fill="#6FD0FF"/><rect class="brilho" x="234" y="262" width="12" height="0" rx="6" fill="#D5F2FF"/><path class="gota" d="M248 0 c14 22 20 30 20 42 a20 20 0 0 1 -40 0 c0 -12 6 -20 20 -42z" fill="#6FD0FF"/>
    <path d="M22 150 H186 a62 62 0 0 1 62 62 V262" stroke="#8C9CB4" stroke-width="66"/><path d="M22 134 H190 a76 76 0 0 1 74 74" stroke="#D7E0EC" stroke-width="13"/><rect x="206" y="244" width="84" height="26" rx="10" fill="#6B7A92"/><rect x="6" y="96" width="38" height="108" rx="12" fill="#6B7A92"/><rect x="112" y="66" width="38" height="60" fill="#8C9CB4"/></g>
    <g class="volta"><rect x="56" y="34" width="150" height="42" rx="21" fill="${cor}"/><circle cx="131" cy="55" r="27" fill="${cor}" stroke="rgba(255,255,255,.55)" stroke-width="6"/></g></svg>`);
  const [agua, brilho] = ['.agua', '.brilho'].map(q => x.querySelector(q)), gota = x.querySelector('.gota'), volta = x.querySelector('.volta');
  x.abre = (k, t, girou = 0) => {
    const h = 230 * sai(k); agua.setAttribute('height', h); brilho.setAttribute('height', Math.max(0, h - 24)); brilho.setAttribute('x', 234 + 12 * Math.sin(t * 21)); agua.setAttribute('width', 58 + 3 * Math.sin(t * 30)); agua.style.visibility = brilho.style.visibility = h < 4 ? 'hidden' : 'visible';
    const g = (t * .9) % 1; gota.style.visibility = k > .02 ? 'hidden' : 'visible'; gota.setAttribute('transform', `translate(0,${268 + (g < .45 ? 0 : 420 * (g - .45) ** 2)}) `); gota.style.opacity = Math.min(1, g * 5) * (1 - en(g, .92, 1));
    volta.setAttribute('transform', `translate(131 55) scale(${Math.cos(girou * Math.PI * 2)} 1) translate(-131 -55)`);
  };
  return x;
}

/* A capa no YouTube: a pergunta em letras enormes, o celular cantando baixinho e a orelha encostada nele. */
function capa(e) {
  Object.assign(e.style, { background: 'radial-gradient(circle at 72% 42%,#FF8A3D,#E2540B 46%,#6E2100)' });
  const f = new Fone(e); show(f).toca(2); f.camera({ x: 1380, y: 560, px: 540, py: 1180, l: 560, rx: 4, ry: -14, rz: 6 });
  lugar(desenho(e, 'ear-medium-light-skin-tone', 560), 1700, 420, { g: 6 });
  [['Som', 92, 26, 270, '#fff'], ['baixo', 92, 290, 270, AMARELO], ['demais?', 92, 566, 226, '#fff']].forEach(([w, a, b, tam, cor]) => el(e, '', w, { position: 'absolute', left: a + 'px', top: b + 'px', fontSize: tam + 'px', lineHeight: 1.06, letterSpacing: '-.02em', color: cor, textShadow: '0 12px 40px rgba(0,0,0,.45)', whiteSpace: 'nowrap' }));
  el(e, '', 'Aumente em 4 passos', { position: 'absolute', left: '92px', top: '868px', fontSize: '92px', lineHeight: 1, background: '#12A56B', borderRadius: '40px', padding: '26px 52px 36px', whiteSpace: 'nowrap', boxShadow: '0 20px 50px rgba(0,0,0,.4)' });
}

function montar() {
  /* ---------- Abertura ---------- */
  cena('a1', 0, 'marinho', 'corte', 0, (e) => {
    const luz = el(e, 'peca', '', { width: '1500px', height: '1500px', borderRadius: '50%', background: 'radial-gradient(circle,rgba(255,130,90,.42),rgba(255,130,90,0) 62%)' }), f = new Fone(e), v = show(f), nt = notas(e, 5), orelha = desenho(e, 'ear-medium-light-skin-tone', 470);
    // a pergunta inteira já está na tela no primeiro quadro; cada palavra bate quando é dita
    const w = titulo(e, [['Som', -1, { bate: diz('a1', 'som') }], ['|'], ['baixo', -1, { cor: AMARELO, bate: diz('a1', 'baixo') }], ['|'], ['demais?', -1, { bate: diz('a1', 'demais') }]], 100, 84, 222, 900);
    som(diz('a1', 'baixo'), 'pop', .7); som(diz('a1', 'demais'), 'pop', .8);
    return t => {
      w.em(t); v.toca(t); f.camera(camera(t, [[-.5, { x: 1320, y: 540, px: 540, py: 1240, l: 440, ry: -22, rx: 7, rz: 3 }], [F('a1').ate + .3, { l: 476, ry: -9, rx: 3, rz: 1 }]], sai)); lugar(luz, 1320, 500, { o: .8 + .2 * Math.sin(t * 5) });
      const k = sv(en(t, .1, 1.1)); lugar(orelha, mix(1770, 1680, k) + 10 * Math.sin(t * 3), 430 + 8 * Math.sin(t * 2.2), { s: 1 + .03 * Math.sin(t * 6), g: 8 + 3 * Math.sin(t * 2.6) }); nt(t, [1500, 700], .1, { giro: 70, abre: 40 });
    };
  });
  cena('a2', F('a2').de - .12, 'teal', 'chicote', .5, (e) => {
    const vo = desenho(e, AVO, 560), neta = desenho(e, NETA, 430), f = new Fone(e, { brilho: false }); naLigacao(f, 'Minha neta', NETA);
    const cola = diz('a2', 'ouvido') - .15, nada = diz('a2', 'nem') - .1, oi = balao(e, 'Oi, vó!', 'direita', 34), ha = balao(e, 'Hã?', 'esquerda', 200), fio = [0, 1, 2, 3, 4, 5, 6].map(() => el(e, 'peca', '', { width: '26px', height: '26px', borderRadius: '50%', background: 'rgba(255,255,255,.55)' }));
    som(cola, 'toc', .9); som(nada, 'pop', .6); som(diz('a2', 'escuta') - .1, 'pop', 1);
    return (t, c) => {
      const k = io(en(t, cola - .55, cola)), aperta = .5 + .5 * Math.sin(t * 7), b = salto(t, c.de + .15, 1e9, .5); lugar(vo, 470, 500 + 5 * Math.sin(t * 2.2), { g: mix(-3, 9, k) }); lugar(neta, 1540, 580 + 5 * Math.sin(t * 2.4), { s: b.s, o: b.o, g: -3 });
      f.camera({ x: mix(980, 742, k), y: mix(760, 510, k), px: 540, py: 1260, l: 190, rz: mix(-14, 10, k) + 2 * k * aperta }); fio.forEach((d, i) => lugar(d, 930 + 62 * i, 600, { o: b.o * (.35 + .65 * Math.max(0, Math.sin(t * 6 + i * .9))), s: 1 }));
      const s = salto(t, nada, 1e9, .4), h = salto(t, diz('a2', 'escuta') - .1, 1e9, .5); lugar(oi, 1420, 330, { s: s.s * (1 + .06 * Math.sin(t * 9)), o: s.o }); lugar(ha, 1080, 180, { s: h.s, o: h.o, g: -4 + 2 * Math.sin(t * 8) });
    };
  });
  cena('a3', F('a3').de - .1, 'amarelo', 'circulo', .5, (e) => {
    const w = titulo(e, [['Calma,', diz('a3', 'calma') - .1], ['|'], ['isso', diz('a3', 'isso') - .06, { tam: 176 }], ['tem', diz('a3', 'isso') + .06, { tam: 176 }], ['|'], ['jeito!', diz('a3', 'isso') + .1, { cor: TERRA, tam: 270, bate: diz('a3', 'jeito') }]], 120, 110, 250, 1000, { color: NOITE });
    const alto = ['low', 'medium', 'high'].map(n => desenho(e, `speaker-${n}-volume`, 640)), j = [F('a3').de - .3, diz('a3', 'tem') - .05, diz('a3', 'jeito') + .02]; som(j[1], 'pop', .7); som(j[2], 'sino', 1);
    return t => { w.em(t); const s = salto(t, j[0], 1e9, .5), i = t < j[1] ? 0 : t < j[2] ? 1 : 2, p = Math.exp(-5 * Math.max(0, t - j[i])); alto.forEach((a, n) => lugar(a, 1450, 470, { s: s.s * (.82 + .1 * i + .12 * p), o: n === i ? s.o : 0, g: 4 * Math.sin(t * (4 + 9 * i)) })); };
  }, { cx: 1450, cy: 480 });
  cena('a4', F('a4').de - .12, 'marinho', 'sobe', .5, (e) => {
    // os quatro passos são as quatro barras do volume
    const x = [420, 780, 1140, 1500], alt = [230, 340, 450, 560], q = [diz('a4', 'sao'), diz('a4', 'quatro'), diz('a4', 'quatro') + .26, diz('a4', 'passos') + .08].map(v => v - .04), pr = diz('a4', 'primeiro') - .12, ag = diz('a4', 'agora') - .1;
    const b = x.map((_, i) => el(e, 'peca', `<span style="position:absolute;left:0;right:0;bottom:26px;text-align:center;font-size:170px;line-height:1">${i + 1}</span>`, { width: '270px', borderRadius: '54px', background: `linear-gradient(${COR[PASSOS[i]][0]},${COR[PASSOS[i]][1]})`, border: '6px solid rgba(255,255,255,.28)', boxShadow: '0 24px 60px rgba(0,0,0,.35)' })), tart = desenho(e, 'turtle', 210);
    const w = titulo(e, [['Agora,', ag, {}], ['comigo!', ag + .14, { cor: AMARELO, bate: diz('a4', 'comigo') }]], 130, 64, 160, 1300); q.forEach((v, i) => som(v, 'tom' + (i + 1), 1)); som(pr, 'pop', 1); som(ag, 'pop', .8);
    return t => {
      const d = sv(en(t, pr, pr + .35)); w.em(t);
      b.forEach((c, i) => { const k = mola(en(t, q[i], q[i] + .45)), salta = i ? 0 : 60 * Math.abs(Math.sin(Math.max(0, t - pr) * 5.2)) * Math.exp(-.5 * Math.max(0, t - pr)); c.style.height = Math.max(230, alt[i] * k) + 'px'; const h = Math.max(230, alt[i] * k); lugar(c, x[i], 850 - h / 2 - salta, { o: Math.min(1, en(t, q[i], q[i] + .12)) * (i ? mix(1, .55, d) : 1), s: i ? 1 : 1 + .06 * d }); });
      const v = diz('a4', 'bem') - .1, s = salto(t, v), k = en(t, v, pr + .3); lugar(tart, mix(300, 760, k), 190 + 6 * Math.sin(t * 9), { s: s.s, o: s.o * (1 - sv(en(t, pr - .1, pr + .2))), g: 3 * Math.sin(t * 9), extra: 'scaleX(-1)' });
    };
  });

  /* ---------- Passo 1: o botão do lado, com o vídeo tocando ---------- */
  cena('b1', F('b1').de - .2, 'azul', 'circulo', .5, (e) => {
    const f = new Fone(e), v = show(f), [dir, esq] = f.lados(), n = diz('b1', 'um') + .82, la = diz('b1', 'lado') - .25, bt = diz('b2', 'botao') - .2, vo = diz('b2', 'volume') - .12, ou = diz('b2', 'alguns') - .2;
    const t1 = dir.tecla(VOLUME, '#A9B4CA'), t2 = esq.tecla(VOLUME, AMARELO); dir.tecla(LIGAR, '#A9B4CA');
    const st = seta(e, { alto: 260 }), aqui = titulo(e, [['Do lado', la + .25]], 1200, 340, 160, 640), nome = etiqueta(e, 'Volume', 190, { background: AMARELO }), outro = etiqueta(e, 'Ou aqui!', 170, { background: AMARELO });
    som(n, 'sopro', .5); som(la, 'vira', 1); som(la + .3, 'pop', .7); som(bt + .1, 'acende', .8); som(vo, 'pop', 1); som(ou, 'vira', 1); som(ou + .55, 'pop', .9);
    return t => {
      v.toca(t); f.camera(camera(t, [[n - .1, { x: 960, y: 1800, px: 540, py: 1180, l: 430, ry: 0, rx: 6 }], [n + .5, { y: 520, rx: 0 }], [la, {}], [la + .8, { x: 760, y: 500, px: 1080, py: 1020, l: 800, ry: -48 }], [bt - .1, { l: 830 }], [bt + .8, { l: 960, ry: -56, x: 700 }], [ou, { l: 990 }], [ou + .85, { x: 1230, px: 0, l: 960, ry: 54 }], [F('b2').ate + 1, { l: 990 }]]));
      const p = .5 + .5 * Math.sin(t * 6), g = sv(en(t, bt, bt + .3)); t1.style.background = `rgb(${[169, 180, 202].map((a, i) => Math.round(mix(a, [255, 212, 59][i], g)))})`; [t1, t2].forEach(x => { x.style.boxShadow = `0 0 0 6px rgba(0,0,0,.35), 0 0 ${70 * p * g}px ${26 * p * g}px rgba(255,212,59,.8)`; });
      aqui.em(t, vo - .15); const s = salto(t, vo, ou, .45), z = salto(t, ou + .55, 1e9, .45); lugar(nome, 1400, 370, { s: s.s, o: s.o, g: -3 }); lugar(outro, 500, 380, { s: z.s, o: z.o, g: 3 });
      const u = salto(t, la + .5, ou, .4), w = salto(t, ou + .7, 1e9, .4), dx = 26 * Math.sin(t * 6); if (t < ou + .3) lugar(st, 1050 + dx, 620, { s: u.s, o: u.o, g: -90 }); else lugar(st, 880 - dx, 620, { s: w.s, o: w.o, g: 90 });
    };
  });
  cena('b3', F('b3').de - .12, 'azul', 'sobe', .5, (e) => {
    const f = new Fone(e, { brilho: false }); esteVideo(f); const bt = botoesDoLado(f), barra = barraDoVolume(f), nt = notas(e, 9), m = new Mao(e), aro = el(f.por_cima, '', '', { position: 'absolute', left: '-6px', top: '144px', width: '1092px', height: '620px', border: `14px solid ${AMARELO}`, borderRadius: '30px' });
    const aq = diz('b3', 'aqui') - .15, ap = diz('b3', 'aperte') - .15, no = diz('b4', 'novo') - .15, q = [diz('b3', 'cima') + .3, diz('b4', 'novo') + .1, diz('b4', 'vez') + .1], fim = F('b4').ate;
    const w0 = titulo(e, [['Com um vídeo', F('b3').de + .05, { tam: 104 }], ['|'], ['tocando', F('b3').de + .2, { cor: AMARELO, tam: 178, bate: diz('b3', 'tocando') }]], 1110, 340, 146, 760), w = titulo(e, [['Pode ser', diz('b3', 'pode') - .06], ['|'], ['este aqui!', diz('b3', 'pode') + .02, { cor: AMARELO, bate: diz('b3', 'aqui') }]], 1130, 334, 138, 760), w2 = titulo(e, [['Aperte', ap], ['|'], ['agora!', ap + .16, { cor: AMARELO, tam: 200 }]], 1190, 36, 180, 700), w3 = titulo(e, [['De novo!', no, { cor: AMARELO, bate: q[2] }]], 1180, 134, 146, 720);
    const mais = q.map(() => el(e, 'peca', '+', { fontSize: '230px', lineHeight: 1, color: AMARELO, textShadow: '0 10px 30px rgba(0,0,0,.3)' })), forca = x => subindo(x, q, .12, .3);
    som(diz('b3', 'pode') - .06, 'pop', .8); som(ap, 'pop', .9); q.forEach((x, i) => { som(x, 'botao', 1); som(x + .05, 'tom' + (i + 1), .9); });
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 560, y: 130, px: 540, py: 0, l: 600, ry: 14 }], [aq - .3, { l: 620, ry: 6 }], [aq + .45, { x: 570, y: 76, l: 860, ry: 0 }], [ap - .1, {}], [ap + .75, { x: 470, y: 90, l: 800 }], [fim + 1.8, { l: 820 }]]));
      aro.style.opacity = Math.min(sv(en(t, aq, aq + .2)), 1 - sv(en(t, ap - .1, ap + .2))) * (.6 + .4 * Math.sin(t * 9));
      const prox = q.find(x => t < x + .3) || q[2], p = aperto(t, prox, prox + .14), k = io(en(t, q[0] - 1.05, q[0] - .15)), larga = io(en(t, fim + .5, fim + 1)); bt.volume.aperta(p); bt.volume.style.boxShadow = `0 0 ${60 * (.5 + .5 * Math.sin(t * 7))}px 14px rgba(255,212,59,${.7 * sv(en(t, ap, ap + .3))})`; barra.nivel(mix(.3, 1, (forca(t) - .12) / .9), sv(en(t, q[0], q[0] + .25)));
      const [gx, gy] = noBotao(f, 760, p); m.por(gx + 8 + 620 * (1 - k) + 260 * larga, gy + 26, { o: sv(en(t, q[0] - 1.05, q[0] - .8)) * (1 - larga), aperto: p, tam: 380, giro: -96 });
      nt(t, f.ponto(940, 330), forca, { o: sv(en(t, c.de + .4, c.de + .8)), giro: 20, abre: 34, longe: 350 }); w0.em(t, diz('b3', 'pode') - .16); w.em(t, ap - .15); w2.em(t, no - .12); w3.em(t);
      mais.forEach((x, i) => { const d = en(t, q[i], q[i] + .8); lugar(x, gx + 88, gy - 130 - 210 * sai(d), { s: mix(.5, 1, sai(d)), o: d > 0 && d < 1 ? 1 - sv(en(d, .5, 1)) : 0 }); });
    };
  });
  cena('b5', F('b5').de - .12, 'teal', 'circulo', .5, (e) => {
    // a tartaruga do canal pergunta, de microfone na mão
    const nt = notas(e, 8, 190), tart = desenho(e, 'turtle', 560), mic = desenho(e, 'microphone', 230), me = diz('b5', 'melhor') - .08, w = titulo(e, [['Está me', diz('b5', 'esta') - .06, { tam: 124 }], ['|'], ['ouvindo', diz('b5', 'ouvindo') - .06, { tam: 166 }], ['|'], ['melhor?', me, { cor: AMARELO, tam: 210 }]], 1030, 120, 166, 860);
    const fone = el(e, 'cartao', '', { width: 'max-content', height: '170px', borderRadius: '85px', gap: '30px', fontSize: '62px', justifyContent: 'flex-start', padding: '0 54px 0 30px' }); img(fone, 'ic/headphone.svg', { width: '120px' }); el(fone, '', 'De fone? Vá com calma'); som(me, 'sino', .9); som(F('b5').de + .5, 'pop', .7);
    return (t, c) => { const s = salto(t, c.de, 1e9, .5), z = salto(t, F('b5').de + .5), b = Math.abs(Math.sin(t * 5)); w.em(t); nt(t, [780, 500], .8, { giro: 0, abre: 22, longe: 470, o: s.o }); lugar(tart, 420, 560 - 14 * b, { s: s.s, o: s.o, g: 3 * Math.sin(t * 5), extra: 'scaleX(-1)' }); lugar(mic, 745, 620 - 10 * b, { s: s.s, o: s.o, g: -62 }); lugar(fone, 1400, 800, { s: z.s, o: z.o }); };
  }, { cx: 520, cy: 480 });
  cena('b6', F('b6').de - .12, 'azul', 'chicote', .5, (e) => {
    const f = new Fone(e, { brilho: false }), v = show(f), bt = botoesDoLado(f), m = new Mao(e), nt = notas(e, 6), ap = diz('b6', 'apagou') - .1, li = diz('b6', 'ligar') - .3, ou = diz('b6', 'outra') + .1, ac = ou + .2;
    const w = titulo(e, [['A tela', diz('b6', 'tela') - .06], ['|'], ['apagou?', ap + .1, { cor: AMARELO }]], 1080, 80, 190, 800), nome = etiqueta(e, 'Ligar', 150), w2 = titulo(e, [['Aperte', diz('b6', 'aperte') - .06], ['|'], ['outra vez', diz('b6', 'outra') - .06, { cor: AMARELO }]], 1080, 80, 164, 820), certo = desenho(e, 'check-mark-button', 190);
    som(ap, 'botao', 1); som(ap + .06, 'apaga', 1); som(li, 'pop', .9); som(ou, 'botao', 1); som(ac, 'acende', 1); som(diz('b6', 'acende') + .1, 'sino', .7);
    return (t, c) => {
      v.toca(t); f.camera(camera(t, [[c.de - .3, { x: 480, y: 500, px: 620, py: 1120, l: 720, ry: 14 }], [ap - .2, { l: 760, ry: 0 }], [F('b6').ate + .8, { l: 820 }]])); f.apagar(t < ac ? apagando(t, ap + .06) : 1 - sv(en(t, ac, ac + .22)));
      const prox = t < li ? ap : ou, p = aperto(t, prox, prox + .16), k = io(en(t, ap - .6, ap - .1)), y = (LIGAR[0] + LIGAR[1]) / 2, [gx, gy] = noBotao(f, y, p), g = sv(en(t, li, li + .25)); bt.ligar.aperta(p); bt.ligar.style.background = `rgb(${[169, 180, 202].map((a, i) => Math.round(mix(a, [255, 122, 107][i], g)))})`;
      const vai = io(en(t, ap + .45, ap + .95)) * (1 - io(en(t, ou - .75, ou - .15))); m.por(gx + 8 + 420 * (1 - k) + 210 * vai, gy + 26 + 110 * vai, { o: sv(en(t, ap - .6, ap - .35)) * (1 - .0 * vai), aperto: p, tam: 360, giro: -96 });
      const s = salto(t, li, diz('b6', 'aperte') - .1), q = salto(t, ac + .3); lugar(nome, 1260, 560, { s: s.s, o: s.o, g: -3 }); lugar(certo, 1570, 620, { s: q.s, o: q.o }); w.em(t, li - .1); w2.em(t); nt(t, [480, 330], x => x < ap || x > ac ? .55 : 0, { longe: 420 });
    };
  });

  /* ---------- Passo 2: na ligação, o mesmo botão ---------- */
  cena('c1', F('c1').de - .2, 'verde', 'circulo', .5, (e) => {
    const n = diz('c1', 'dois') + .95, li = diz('c1', 'ligacao') - .12, ou = diz('c1', 'outro') - .1, medida = (nome, cor, ic) => { const x = el(e, 'peca', `<i style="position:absolute;left:0;right:0;bottom:0;background:${cor}"></i><span style="position:absolute;left:55px;bottom:48px">${icone(ic, 170, '#fff')}</span>`, { width: '280px', height: '580px', borderRadius: '140px', overflow: 'hidden', background: 'rgba(255,255,255,.28)', boxShadow: '0 30px 70px rgba(0,0,0,.3)' }); x.nome = etiqueta(e, nome, 96); return x; };
    const a = medida('Vídeos', '#2F6BE0', 'nota'), b = medida('Ligação', '#FF7A59', 'fone'), w = titulo(e, [['Outro', li + .35, { bate: ou + .1 }], ['|'], ['volume!', li + .47, { cor: AMARELO, bate: diz('c1', 'volume') }]], 1130, 326, 162, 740); som(n, 'sopro', .5); som(n + .1, 'pop', .8); som(li, 'pop', 1); som(li + .4, 'pop', .7);
    return t => { w.em(t); [[a, 400, n + .05, 1, .5], [b, 850, li, .3, .8]].forEach(([x, px, em, v, d], i) => { const s = salto(t, em, 1e9, .45); lugar(x, px, 474, { s: s.s, o: s.o }); lugar(x.nome, px, 814, { s: s.s, o: s.o }); x.firstChild.style.height = 100 * v * sai(en(t, em, em + d)) + (i ? 1.6 * Math.sin(t * 7) : 0) + '%'; }); };
  });
  cena('c2', F('c2').de - .12, 'teal', 'chicote', .5, (e) => {
    const parede = [0, 1].map(i => el(e, 'peca', '', { width: '800px', height: '620px', borderRadius: '60px', background: `repeating-linear-gradient(0deg,rgba(255,255,255,.34) 0 6px,transparent 6px 124px),repeating-linear-gradient(90deg,rgba(255,255,255,.34) 0 6px,transparent 6px 124px),${['#F2B84B', '#7DB8F0'][i]}`, boxShadow: '0 30px 70px rgba(0,0,0,.28)' })), tor = [torneira(e, 360, '#E5433A'), torneira(e, 360, '#2F6BE0')], pia = [0, 1].map(() => el(e, 'peca', '', { width: '620px', height: '96px', borderRadius: '20px 20px 90px 90px', background: 'linear-gradient(#fff,#CBD5E4)', boxShadow: '0 16px 34px rgba(0,0,0,.25)' }));
    const nomes = ['Cozinha', 'Banheiro'].map(n => etiqueta(e, n, 92)), q = [diz('c2', 'cozinha') - .15, diz('c2', 'nao') - .1], ab = diz('c2', 'abrir'); som(ab, 'arrasta', .9); som(q[0], 'pop', .7); som(q[1], 'pop', .7); [.55, 1.65].forEach(d => som(q[1] + d, 'pisca', .8));
    return (t, c) => { [500, 1420].forEach((x, i) => { const s = salto(t, c.de + .02 + .12 * i, 1e9, .5), z = salto(t, q[i]), k = i ? 0 : io(en(t, ab, ab + .6)), sacode = i ? 3 * Math.sin((t - q[1]) * 26) * Math.exp(-3 * Math.max(0, t - q[1])) * (t > q[1] ? 1 : 0) : 0; lugar(parede[i], x, 500, { s: s.s, o: s.o }); lugar(tor[i], x - 60 + sacode, 466, { s: s.s, o: s.o }); tor[i].abre(k, t, k); lugar(pia[i], x + 40, 742, { s: s.s, o: s.o }); lugar(nomes[i], x, 822, { s: z.s, o: z.o, g: i ? 2 : -2 }); }); };
  });
  cena('c3', F('c3').de - .12, 'verde', 'sobe', .5, (e) => {
    const f = new Fone(e, { brilho: false }), lig = naLigacao(f, 'Minha neta', NETA), bt = botoesDoLado(f), barra = barraDoVolume(f, 'fone', '#FF7A59'), m = new Mao(e), me = diz('c3', 'mesmo') + .05, q = [me, diz('c3', 'botao') + .25, F('c3').ate + .55], fala = balao(e, 'Oi, vó!', 'direita', 200), neta = desenho(e, NETA, 300), forca = x => subindo(x, q, .1, .3);
    const w0 = titulo(e, [['No meio', F('c3').de + .05, { tam: 130 }], ['|'], ['da ligação', F('c3').de + .2, { cor: AMARELO, tam: 136, bate: diz('c3', 'ligacao') }]], 1100, 44, 140, 790), w = titulo(e, [['O mesmo', diz('c3', 'mesmo') - .3, { tam: 130 }], ['|'], ['botão!', diz('c3', 'botao') - .06, { cor: AMARELO, tam: 180 }]], 1150, 40, 150, 740); q.forEach((x, i) => { som(x, 'botao', 1); som(x + .05, 'tom' + (i + 1), .9); }); som(diz('c3', 'botao') - .06, 'pop', .6);
    return (t, c) => {
      lig.passa(t - c.de); f.camera(camera(t, [[c.de - .3, { x: 520, y: 70, px: 540, py: 0, l: 640, ry: 13 }], [me - 1.3, { l: 660, ry: 5 }], [me - .4, { x: 470, y: 86, l: 800, ry: 0 }], [F('c3').ate + 2.2, { l: 820 }]]));
      const prox = q.find(x => t < x + .3) || q[2], p = aperto(t, prox, prox + .14), k = io(en(t, q[0] - .9, q[0] - .12)), [gx, gy] = noBotao(f, 760, p); bt.volume.aperta(p); barra.nivel(mix(.3, 1, (forca(t) - .1) / .9), sv(en(t, q[0], q[0] + .25))); m.por(gx + 8 + 150 * (1 - k), gy + 26 + 520 * (1 - k), { o: sv(en(t, q[0] - .9, q[0] - .65)), aperto: p, tam: 360, giro: -96 });
      const s = salto(t, c.de + .3, 1e9, .5), v = forca(t); lugar(neta, 1720, 780, { s: s.s, o: s.o, g: 3 * Math.sin(t * 3) }); lugar(fala, 1590, mix(570, 520, v), { s: s.s * mix(.16, .62, v) * (1 + .03 * Math.sin(t * 8)), o: s.o, g: -3 }); w0.em(t, diz('c3', 'mesmo') - .42); w.em(t);
    };
  });
  cena('c4', F('c4').de - .12, 'verde', 'perto', .5, (e) => {
    const on = ondas(e, 470), f = new Fone(e, { brilho: false }), lig = naLigacao(f, 'Minha neta', NETA), luz = new Holofote(f, { escuro: .55, borda: 11 }), m = new Mao(e), to = diz('c4', 'toque') - .1, tq = diz('c4', 'viva-voz') + .35, liga = tq + .08, X = 880, Y = 1560;
    const w = titulo(e, [['Ainda', diz('c4', 'ainda') - .06], ['|'], ['baixo?', diz('c4', 'ainda') + .08, { cor: AMARELO, bate: diz('c4', 'baixo') }]], 1140, 300, 196, 760), fala = balao(e, 'Oi, vó!', 'direita', 184); som(diz('c4', 'ainda') + .02, 'pop', .7); som(tq, 'toc', 1.1); som(liga + .04, 'sobe', .9); som(liga + .75, 'pop', 1);
    return (t, c) => {
      lig.passa(6 + t - c.de); lig.viva(sv(en(t, liga, liga + .15))); f.camera(camera(t, [[c.de - .3, { x: 690, y: 500, px: 540, py: 1430, l: 580, ry: 10 }], [to - .1, { l: 600, ry: 4 }], [to + .85, { x: 1060, y: 440, px: X, py: 1590, l: 1700, ry: 0 }], [liga + .45, { l: 1740 }], [liga + 1.1, { x: 710, y: 560, px: 540, py: 1500, l: 620 }]]));
      luz.por(X - 176, 1392, X + 176, 1840, 90, Math.min(sv(en(t, to + .4, to + .8)), 1 - sv(en(t, liga + .4, liga + .7))), .3 + .3 * Math.sin(t * 5)); dedoToca(m, f.ponto(X + 40, Y), t, tq, liga + .5, { de: to + .4, larga: 180, lado: true });
      w.em(t, to - .1); const s = salto(t, liga + .8, 1e9, .5), k = sv(en(t, liga + .7, liga + 1.1)); lugar(fala, 1450, 330, { s: s.s * (1 + .03 * Math.sin(t * 9)), o: s.o, g: 3 }); lugar(on, 710, 420, { o: k, s: mix(.8, 1.12, k) }); on.bate(t, k); if (t > liga) f.raiz.style.transform += ` translate(${5 * Math.sin(t * 47)}px,${4 * Math.sin(t * 53)}px)`;
    };
  });
  cena('c5', F('c5').de - .12, 'teal', 'sobe', .5, (e) => {
    // a ligação em cima da mesa, longe do ouvido
    el(e, 'peca', '', { left: 0, top: '716px', width: '1920px', height: '420px', background: 'linear-gradient(#E0A974,#B87A47)', borderTop: '16px solid #F2C596' }); const vo = desenho(e, AVO, 500), xic = desenho(e, 'hot-beverage', 250), on = ondas(e, 250), f = new Fone(e, { brilho: false }), lig = naLigacao(f, 'Minha neta', NETA), fala = balao(e, 'Tomou o café, vó?', 'direita', 92), ok = balao(e, 'Tomei!', 'esquerda', 110), re = diz('c5', 'ouvido') - .2; lig.viva(1);
    som(F('c5').de + .1, 'pop', .8); som(re, 'pop', .8);
    return (t, c) => { lig.passa(12 + t - c.de); const s = salto(t, c.de + .1, 1e9, .5), a = salto(t, F('c5').de + .1, 1e9, .5), b = salto(t, re, 1e9, .5); lugar(vo, 450, 520 + 5 * Math.sin(t * 2.4), { g: 3 * Math.sin(t * 2) }); lugar(xic, 830, 700, { s: s.s, o: s.o }); f.camera({ x: 1520, y: 640, px: 540, py: 1260, l: 270, rx: 16, ry: -10, rz: 2 + .5 * Math.sin(t * 40) }); lugar(on, 1520, 610, { o: s.o }); on.bate(t, 1); lugar(fala, 1150, 180, { s: a.s, o: a.o, g: 1.5 }); lugar(ok, 960, 430, { s: b.s, o: b.o, g: -3 }); };
  });

  /* ---------- Passo 3: pela tela ---------- */
  cena('d1', F('d1').de - .2, 'roxo', 'circulo', .5, (e) => {
    const f = new Fone(e), v = show(f), bt = botoesDoLado(f), m = new Mao(e), n = diz('d1', 'tres') + .82, qb = diz('d1', 'quebrado') - .1, te = diz('d1', 'aumentar') - .2, faixa = desenho(e, 'adhesive-bandage', 300), q = [diz('d1', 'botao') + .1, qb + .3];
    const w = titulo(e, [['O botão', diz('d1', 'botao') - .06], ['|'], ['quebrou?', qb, { cor: AMARELO }]], 1120, 50, 162, 780), w2 = titulo(e, [['Pela', te], ['|'], ['tela!', te + .14, { cor: AMARELO, bate: diz('d1', 'tela') }]], 1180, 240, 260, 700), luz = el(f.por_cima, '', '', { position: 'absolute', inset: 0, borderRadius: '118px', border: `22px solid ${AMARELO}`, boxSizing: 'border-box' }); bt.volume.style.background = '#8E97AB';
    som(n, 'sopro', .5); q.forEach(x => som(x, 'botao', .8)); som(qb, 'papel', 1); som(te, 'vira', .8); som(diz('d1', 'tela') - .1, 'sino', .8);
    return t => {
      v.toca(t); f.camera(camera(t, [[n - .1, { x: 470, y: 1700, px: 540, py: 0, l: 800 }], [n + .5, { y: 80 }], [te - .1, { l: 820 }], [te + .8, { x: 620, y: 500, py: 1200, l: 560 }]]));
      const prox = t < q[0] + .3 ? q[0] : q[1], p = .35 * aperto(t, prox, prox + .12), k = io(en(t, q[0] - .75, q[0] - .1)), some = sv(en(t, te - .1, te + .25)), [gx, gy] = noBotao(f, 760, p); bt.volume.aperta(p); m.por(gx + 8 + 520 * (1 - k), gy + 26, { o: sv(en(t, q[0] - .75, q[0] - .5)) * (1 - some), aperto: aperto(t, prox, prox + .12), tam: 360, giro: -96 });
      const s = salto(t, qb, te, .45), [fx, fy] = f.ponto(1140, 1010); lugar(faixa, fx + 6, fy, { s: s.s * .9, o: s.o, g: 45 }); w.em(t, te - .15); w2.em(t); luz.style.opacity = sv(en(t, te + .3, te + .7)) * (.6 + .4 * Math.sin(t * 7));
    };
  });
  cena('d2', F('d2').de - .12, 'roxo', 'sobe', .5, (e) => {
    const f = new Fone(e); f.camada('gaveta'); const luz = new Holofote(f), l = f.camada('lista'), luz2 = new Holofote(f), pg = paginaDoSom(f, 'midia'), m = new Mao(e), en_ = diz('d2', 'engrenagem'), tq = en_ + .5, ab = tq + .45, z2 = Math.max(diz('d2', 'som') - .45, ab + 1.1), tq2 = Math.max(diz('d2', 'vibracao') + .45, z2 + .95), ab2 = tq2 + .75, meio = (LINHA_DO_SOM[0] + LINHA_DO_SOM[1]) / 2 - SOBE_A_LISTA, nome = etiqueta(e, 'Configurar', 100, { background: AMARELO });
    som(F('d2').de + .2, 'sopro', .5); som(tq, 'toc', 1.1); som(ab, 'abre', .9); som(ab + .35, 'arrasta', .7); som(tq2, 'toc', 1.1); som(ab2, 'abre', .9); som(en_, 'pop', .8);
    pg.regua(.12);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 960, y: 500, px: 540, py: 900, l: 640, ry: 10 }], [F('d2').de + .15, { ry: 4 }], [en_, { x: 940, y: 440, py: 815, l: 1500, ry: 0 }], [ab, { l: 1540 }], [ab + .6, { x: 980, y: 440, py: meio, l: 1180 }], [z2, {}], [z2 + .6, { l: 1440 }], [ab2 - .05, { l: 1500 }], [ab2 + .7, { x: 1000, y: 470, py: 900, l: 760 }]]));
      const a = io(en(t, ab, ab + .45)), sb = valor(t, [[ab + .3, 0], [ab + 1.1, SOBE_A_LISTA]], sv), pulso = .5 + .5 * Math.sin(t * 5); l.style.transformOrigin = '540px 800px'; l.style.visibility = a > 0 ? 'visible' : 'hidden'; l.style.opacity = sv(en(a, 0, .35)); l.style.transform = `translateY(${-sb}px) scale(${mix(.12, 1, a)})`; l.style.borderRadius = mix(400, 0, a) + 'px';
      if (t < ab + .4) dedoToca(m, f.ponto(566, 800), t, tq, ab, { de: en_ - .45, larga: 150, lado: true }); else dedoToca(m, f.ponto(620, meio + 10), t, tq2, ab2);
      luz.por(438, 688, 642, 975, 46, Math.min(sv(en(t, en_ - .3, en_)), 1 - sv(en(t, ab, ab + .25))), pulso); luz2.por(24, LINHA_DO_SOM[0] - SOBE_A_LISTA, 1056, LINHA_DO_SOM[1] - SOBE_A_LISTA, 40, Math.min(sv(en(t, z2 + .1, z2 + .5)), 1 - sv(en(t, ab2, ab2 + .25))), pulso); abrePelaDireita(pg, io(en(t, ab2, ab2 + .5)));
      const s = salto(t, en_, ab + .1); lugar(nome, 1480, 190, { s: s.s, o: s.o, g: 3 });
    };
  });
  cena('d3', F('d3').de - .12, 'roxo', 'chicote', .5, (e, c) => volumeNoSamsung(e, c, 'Mídia', diz('d3', 'depois') + .35, diz('d3', 'samsung') - .1, '#6A3BEF'));
  cena('d4', F('d4').de - .12, 'roxo', 'sobe', .5, (e) => {
    const f = new Fone(e), pg = paginaDoSom(f, 'midia'), luz = new Holofote(f), pp = F('d4').de - .02, pm = pp + .16, vi = diz('d4', 'videos') - .15, au = diz('d4', 'audios') - .15, b = bilhete(e, 'Volume<br>de mídia', 190), chip = (ic, x) => { const k = el(e, 'cartao', '', { width: '800px', height: '270px', borderRadius: '70px', gap: '44px', fontSize: '130px', justifyContent: 'flex-start', padding: '0 56px' }); img(k, `ic/${ic}.svg`, { width: '180px' }); el(k, '', x); return k; }, k1 = chip('television', 'Vídeos'), k2 = chip('speech-balloon', 'Áudios');
    pg.regua(.12); som(pp, 'papel', 1); som(diz('d4', 'volume') - .1, 'pop', 1); som(vi, 'pop', .9); som(au, 'pop', .9);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 1390, y: 500, px: 540, py: 960, l: 640, ry: -14 }], [pm + .2, { l: 760, ry: -4, py: 860 }], [F('d4').ate + .8, { l: 800, ry: 0 }]])); luz.por(...REGUA_DO_SOM.midia.linha, 44, sv(en(t, pm + .35, pm + .7)), .5 + .5 * Math.sin(t * 5));
      const s = salto(t, pp, vi - .02, .5), w = salto(t, pm, 1e9, .45), bate = .08 * Math.sin(Math.PI * en(t, diz('d4', 'volume'), diz('d4', 'volume') + .42)); b.lastElementChild.style.opacity = w.o; b.lastElementChild.style.transform = `scale(${w.s + bate})`; lugar(b, 510, 520, { s: .92 * s.s, o: s.o, g: -5 + 1.6 * Math.sin(t * 2.6) });
      const a = salto(t, vi, 1e9, .45), d = salto(t, au, 1e9, .45); lugar(k1, 500, 390, { s: a.s, o: a.o, g: -2 }); lugar(k2, 500, 710, { s: d.s, o: d.o, g: 1.5 });
    };
  });
  cena('d5', F('d5').de - .12, 'roxo', 'perto', .5, (e) => {
    const f = new Fone(e), pg = paginaDoSom(f, 'midia'), R = REGUA_DO_SOM.midia, luz = new Holofote(f, { escuro: .66 }), nt = notas(e, 11, 190), a0 = diz('d5', 'arraste') + .3, a1 = disse('d5', 'direita') + .5, st = seta(e, { alto: 260 }), nome = etiqueta(e, 'Para a direita', 150, { background: AMARELO }), m = new Mao(e), forca = x => mix(.1, 1, valor(x, [[a0, .12], [a1, 1]], sv));
    som(a0, 'cresce', .8); som(a0 + .1, 'arrasta', 1); som(a1, 'toc', .8); som(a1 + .3, 'sino', 1);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 960, y: 360, px: 540, py: 710, l: 1300 }], [a1, { l: 1440 }], [F('d5').ate + 2.2, { l: 1480 }]])); const k = valor(t, [[a0, .12], [a1, 1]], sv), aperta = Math.min(sv(en(t, a0 - .2, a0)), 1 - sv(en(t, a1 + .1, a1 + .35))); pg.regua(k, aperta); luz.por(...R.linha, 44, sv(en(t, c.de, c.de + .4)), 0);
      const [gx, gy] = f.ponto(mix(R.x1, R.x2, k), R.y), chega = io(en(t, a0 - .7, a0 - .05)), larga = 150 * io(en(t, a1 + .5, a1 + 1)); nt(t, [gx, gy - 200], forca, { abre: 80, longe: 400 }); m.por(mix(gx + 320, gx, chega) + larga, mix(gy + 420, gy, chega) + larga, { o: Math.min(sv(en(t, a0 - .7, a0 - .45)), 1 - sv(en(t, a1 + 1.1, a1 + 1.4))), aperto: aperta, tam: 300 });
      const u = salto(t, diz('d5', 'para') - .1), v = (t * 1.1) % 1; lugar(nome, 820, 800, { s: u.s, o: u.o, g: -1.5 }); lugar(st, 1500 + 110 * v, 800, { s: u.s, o: u.o * (1 - .6 * v), g: 90 });
    };
  });

  /* ---------- Passo 4: os furinhos ---------- */
  cena('e1', F('e1').de - .2, 'laranja', 'circulo', .5, (e) => {
    const f = new Fone(e, { brilho: false }), v = show(f), b = borda(e), n = diz('e1', 'quatro') + .82, em = diz('e1', 'embaixo') - .1, vira = em + .15, st = seta(e, { alto: 250 }), w = titulo(e, [['Embaixo!', em, { cor: AMARELO }]], 1110, 650, 158, 760), nt = notas(e, 7); som(n, 'sopro', .5); som(em, 'pop', .8); som(vira, 'vira', 1); som(vira + .5, 'toc', .6);
    return t => {
      v.toca(t); const k = io(en(t, vira, vira + .75)); f.camera(camera(t, [[n - .1, { x: 760, y: 2100, px: 540, py: 1500, l: 480, rx: 0 }], [n + .5, { y: 400 }], [em - .2, { l: 500 }], [vira, { py: 1700, l: 540 }], [vira + .75, { x: 960, y: 420, py: 2540, l: 1400, rx: 84 }]])); f.raiz.style.opacity = 1 - sv(en(k, .7, .95));
      lugar(b, 960, 420, { s: mix(.42, 1, sv(en(k, .5, 1))), o: sv(en(k, .55, .85)), extra: `scaleY(${mix(.25, 1, sv(en(k, .5, 1)))})` }); w.em(t); const u = salto(t, em, vira + .15); lugar(st, 1010, 640 + 30 * Math.sin(t * 8), { s: u.s, o: u.o, g: 180 }); nt(t, nosFuros(960, 420), x => x > vira + .7 ? .6 : 0, { giro: 10, abre: 60, longe: 330 });
    };
  });
  cena('e2', F('e2').de - .12, 'laranja', 'corte', 0, (e) => {
    const b = borda(e), nt = notas(e, 11, 190), fu = diz('e2', 'furinhos') - .25, na = diz('e2', 'nao') - .12, ma = diz('e2', 'mao') - .25, ca = diz('e2', 'capinha') - .3, X = 960, Y = 420, [cx] = nosFuros(X, Y), aro = el(e, 'peca', '', { width: '560px', height: '150px', borderRadius: '75px', border: `14px solid ${AMARELO}` });
    const mao = desenho(e, 'raised-hand-medium-light-skin-tone', 640), capinha = el(e, 'peca', '<i style="position:absolute;left:690px;top:60px;width:340px;height:150px;border-radius:75px;background:#B23A08"></i>', { width: '1760px', height: '330px', borderRadius: '165px', background: 'linear-gradient(#FF8FB4,#E23D7B 45%,#A8235A)', boxShadow: '0 40px 90px rgba(0,0,0,.45)' }), xis = [0, 1].map(() => el(e, 'peca', icone('sem nota', 210, '#fff'), { width: '300px', height: '300px', borderRadius: '50%', background: '#D6281E', display: 'flex', alignItems: 'center', justifyContent: 'center', border: '12px solid #fff', boxShadow: '0 20px 50px rgba(0,0,0,.4)' }));
    const aqui = titulo(e, [['O som', diz('e2', 'som') - .06], ['sai aqui', diz('e2', 'sai') - .06, { cor: AMARELO }]], 130, 640, 150, 1500), w = titulo(e, [['Não', na], ['tampe!', na + .14, { cor: AMARELO }]], 130, 632, 170, 1000); som(na, 'pop', .8); som(fu, 'pop', .9); som(ma + .3, 'apaga', .9); som(ca - .05, 'sopro', .7); som(ca + .35, 'apaga', .9);
    return t => {
      const m = Math.min(io(en(t, ma - .25, ma + .3)), 1 - io(en(t, ca - .5, ca - .05))), k = io(en(t, ca - .2, ca + .35)), som_ = x => mix(.85, .05, Math.max(Math.min(sv(en(x, ma - .05, ma + .3)), 1 - sv(en(x, ca - .45, ca - .15))), sv(en(x, ca - .1, ca + .3))));
      lugar(b, X, Y); const p = .5 + .5 * Math.sin(t * 7), a = Math.min(sv(en(t, fu, fu + .25)), 1 - sv(en(t, na, na + .3))); lugar(aro, cx, Y, { o: a, s: 1 + .06 * p }); nt(t, [cx, Y], som_, { giro: 14, abre: 84, longe: 500 }); lugar(mao, cx + 10, mix(1500, Y + 90, m), { o: m > 0 ? 1 : 0, g: 4 }); lugar(capinha, X, mix(1500, Y + 6, k), { o: k > 0 ? 1 : 0 });
      const s1 = salto(t, ma + .28, ca - .4, .35), s2 = salto(t, ca + .35, 1e9, .35); lugar(xis[0], cx + 250, 210, { s: s1.s, o: s1.o, g: -8 }); lugar(xis[1], cx + 200, 230, { s: s2.s, o: s2.o, g: -8 }); aqui.em(t, na - .22); w.em(t);
    };
  });
  cena('e3', F('e3').de - .12, 'laranja', 'chicote', .5, (e) => {
    const b = borda(e), pa = diz('e3', 'passe') - .1, es = diz('e3', 'escova') - .25, lv = diz('e3', 'bem') - .1, le = F('e3').ate + .25, X = 700, Y = 430, S = 1.5, r = n => (Math.sin(n * 127.1) * 43758.5453 % 1 + 1) % 1, pos = FUROS.map(x => X + (x - 840 - 250) * S);
    const po = [...Array(66)].map((_, i) => el(e, 'peca', '', { width: 20 + 26 * r(i) + 'px', height: 16 + 20 * r(i + 99) + 'px', borderRadius: '50%', background: ['#B9A58C', '#8D7A63', '#D8C7AE', '#6F5F4C'][i % 4] })), escova = desenho(e, 'toothbrush', 760), nt = notas(e, 9, 190), brilha = [0, 1, 2].map(() => desenho(e, 'sparkles', 210));
    const w = titulo(e, [['Sujos?', F('e3').de, { cor: AMARELO, bate: diz('e3', 'sujos') }]], 700, 44, 160, 900), seca = etiqueta(e, 'Limpa e seca', 120, { background: AMARELO }), leve = etiqueta(e, 'Bem de leve', 120); som(F('e3').de, 'pop', .8); som(pa + .15, 'pop', .9); som(lv, 'pop', .8); [0, 1, 2, 3, 4].forEach(i => som(es + .35 + i * .42, 'risca', .9)); som(le, 'sino', 1);
    return t => {
      lugar(b, X - 250 * S + 0, Y, { s: S }); const vai = en(t, es + .3, le - .1), onde = 960 + (pos[0] - 960) + (pos[5] - pos[0]) * (.5 - .5 * Math.cos(Math.max(0, t - es - .3) * 7.4)), chega = io(en(t, es - .3, es + .3)), sai_ = io(en(t, le - .1, le + .4));
      po.forEach((d, i) => { const f = i % 6, some = .1 + .8 * r(i + 7), x0 = pos[f] + 74 * (r(i + 31) - .5), y0 = Y + 74 * (r(i + 53) - .5), k = Math.max(0, vai - some) * (le - es) * 1.4, vx = 260 * (r(i + 71) - .5), cai = Math.min(1, k); lugar(d, x0 + vx * cai, y0 + 760 * cai * cai, { o: 1 - sv(en(cai, .7, 1)), g: 90 * r(i) + 200 * cai }); });
      lugar(escova, mix(1900, onde - 175, chega) + 900 * sai_, mix(1100, Y + 190, chega) + 300 * sai_, { o: chega > 0 && sai_ < 1 ? 1 : 0, g: 2 + 5 * Math.sin(t * 15) });
      const a = salto(t, pa + .15, lv - .2), q = salto(t, lv); lugar(seca, 1080, 130, { s: a.s, o: a.o, g: -2 }); lugar(leve, 1080, 130, { s: q.s, o: q.o, g: 2 }); w.em(t, pa - .05);
      nt(t, [pos[2] + 60, Y], x => x > le + .1 ? 1 : .05, { abre: 150, longe: 480 }); brilha.forEach((s, i) => { const z = salto(t, le + .06 * i, 1e9, .35); lugar(s, pos[[0, 3, 5][i]], Y + [-170, 175, -150][i], { s: z.s * (1 + .15 * Math.sin(t * 8 + i)), o: z.o }); });
    };
  });
  cena('e4', F('e4').de - .12, 'laranja', 'sobe', .5, (e) => {
    const q = [diz('e4', 'agua') - .2, diz('e4', 'agulha') - .3], faz = (n, x, i) => { const c = el(e, 'peca', '', { width: '620px', height: '620px', borderRadius: '50%', background: '#fff', boxShadow: '0 34px 80px rgba(0,0,0,.35)' }), d = img(c, `ic/${n}.svg`, { position: 'absolute', left: '140px', top: '140px', width: '340px' }), s = el(c, '', '<svg viewBox="0 0 100 100" width="620" height="620" style="display:block"><circle cx="50" cy="50" r="45.5" fill="none" stroke="#D6281E" stroke-width="9" pathLength="1" stroke-dasharray="0 2" transform="rotate(-135 50 50)"/><path d="M18 18 L82 82" fill="none" stroke="#D6281E" stroke-width="9" pathLength="1" stroke-dasharray="0 2"/></svg>', { position: 'absolute', left: 0, top: 0 }); return { c, d, s: s.querySelectorAll('circle,path'), n: etiqueta(e, x, 120), i }; };
    const a = [faz('droplet', 'Água', 0), faz('sewing-needle', 'Agulha', 1)]; [0, .16].forEach(d => som(F('e4').de - .05 + d, 'pop', .8)); q.forEach(x => { som(x + .3, 'risca', 1); som(x + .55, 'apaga', .7); });
    return t => a.forEach(({ c, d, s, n, i }) => { const z = salto(t, F('e4').de - .05 + .16 * i, 1e9, .5), k = sai(en(t, q[i] + .28, q[i] + .62)), l = sai(en(t, q[i] + .55, q[i] + .8)), x = [660, 1400][i], treme = 10 * Math.exp(-6 * Math.max(0, t - q[i] - .8)) * (t > q[i] + .8 ? Math.sin(t * 60) : 0); lugar(c, x + treme, 416, { s: .88 * z.s, o: z.o, g: i ? 3 : -3 }); s[0].setAttribute('stroke-dasharray', `${k} 2`); s[1].setAttribute('stroke-dasharray', `${l} 2`); [k, l].forEach((v, j) => { s[j].style.visibility = v < .01 ? 'hidden' : 'visible'; }); d.style.opacity = 1; lugar(n, x, 796, { s: z.s, o: z.o, g: i ? 2 : -2 }); });
  });

  /* ---------- A diferença, o resumo, o pedido e a despedida ---------- */
  cena('f1', F('f1').de - .12, 'azul', 'circulo', .55, (e) => {
    const an = diz('f1', 'antes') - .12, ag = diz('f1', 'agora') - .12, certo = desenho(e, 'check-mark-button', 330), w = titulo(e, [['Pronto!', diz('f1', 'pronto') - .1]], 160, 560, 260, 1600, { justifyContent: 'center' }), chuva = papelPicado(e, F('f1').de, 70), f = [new Fone(e, { brilho: false }), new Fone(e, { brilho: false })], v = f.map(show), nt = [notas(e, 5), notas(e, 12, 230)], r = [etiqueta(e, 'Antes', 130, { background: '#A9BEDF' }), etiqueta(e, 'Agora', 160, { background: AMARELO })], orelha = desenho(e, 'ear-medium-light-skin-tone', 250), feliz = desenho(e, AVO, 300);
    som(F('f1').de, 'festa', .9); som(an + .25, 'sino', .16); som(ag + .25, 'sino', 1.5); som(ag, 'pop', .9);
    return t => {
      const a = salto(t, F('f1').de - .1, an - .1, .4); lugar(certo, 960, 330, { s: a.s, o: a.o }); w.em(t, an - .1); chuva(t); const k = io(en(t, an - .25, an + .3)), g = sv(en(t, ag, ag + .3)), treme = g * 1; f.forEach((x, i) => { v[i].toca(t); x.camera({ x: mix([-420, 2340][i], [520, 1400][i], k) + (i ? treme * 6 * Math.sin(t * 50) : 0), y: 640 + (i ? treme * 4 * Math.sin(t * 57) : 0), px: 540, py: 1200, l: 480, ry: [8, -8][i] }); }); f[0].raiz.style.filter = `brightness(${mix(1, .62, g)})`; f[1].raiz.style.filter = `brightness(${mix(.4, 1, g)})`;
      nt[0](t, [520, 330], x => x > an + .1 ? .1 : 0, { longe: 260, o: 1 - .4 * g }); nt[1](t, [1400, 400], x => x > ag ? 1 : 0, { longe: 640, abre: 100, taxa: .7 }); const s = salto(t, an), u = salto(t, ag, 1e9, .5); lugar(r[0], 520, 110, { s: s.s, o: s.o, g: -3 }); lugar(r[1], 1400, 110, { s: u.s, o: u.o, g: 3 }); lugar(orelha, 180, 480, { s: s.s, o: s.o * (1 - .4 * g), g: 10 + 4 * Math.sin(t * 3), extra: 'scaleX(-1)' }); lugar(feliz, 1790, 640 - 26 * Math.abs(Math.sin(t * 6)), { s: u.s, o: u.o });
    };
  });
  cena('f2', F('f2').de - .12, 'marinho', 'sobe', .5, (e) => {
    const q = [diz('f2', 'botao'), diz('f2', 'ligacao'), diz('f2', 'volume'), diz('f2', 'furinhos')].map(x => x - .12), c = cartoesDoResumo(e, ['O botão<br>do lado', ['Na ligação,<br>também', { fontSize: '68px' }], 'Volume<br>de mídia', 'Furinhos<br>livres'], q), mini = (cor, ic) => { const x = el(e, '', `<i style="position:absolute;left:0;top:0;width:190px;height:270px;border-radius:40px;background:#fff;color:${cor};display:flex;align-items:center;justify-content:center">${icone(ic, 130)}</i><i class="t" style="position:absolute;left:198px;top:40px;width:34px;height:140px;border-radius:12px;background:${AMARELO}"></i>`, { position: 'absolute', left: '94px', top: '190px', width: '240px', height: '270px' }); return x; };
    const m1 = mini(COR.azul[1], 'nota'), m2 = mini(COR.verde[1], 'fone'); c.cartoes[0].appendChild(m1); c.cartoes[1].appendChild(m2); const r = el(c.cartoes[2], '', '<i style="position:absolute;left:0;top:0;height:20px;border-radius:10px;background:#FFD43B"></i><b style="position:absolute;top:-28px;width:76px;height:76px;margin-left:-38px;border-radius:50%;background:#FFD43B;box-shadow:0 8px 20px rgba(0,0,0,.3)"></b>', { position: 'absolute', left: '60px', top: '330px', width: '300px', height: '20px', borderRadius: '10px', background: 'rgba(255,255,255,.4)' }), [cheio, bola] = r.children;
    const fur = el(c.cartoes[3], '', [0, 1, 2, 3].map(i => `<i style="position:absolute;left:${24 + 76 * i}px;top:29px;width:52px;height:52px;border-radius:50%;background:#0A0E17"></i>`).join(''), { position: 'absolute', left: '46px', top: '300px', width: '328px', height: '110px', borderRadius: '55px', background: 'linear-gradient(#8592AC,#4A556C)' }), brilho = img(c.cartoes[3], 'ic/sparkles.svg', { position: 'absolute', left: '250px', top: '190px', width: '130px' });
    const w = titulo(e, [['Vamos', diz('f2', 'vamos') - .05], ['|'], ['repetir?', diz('f2', 'vamos') + .1, { cor: AMARELO, bate: diz('f2', 'repetir') }]], 160, 220, 250, 1600, { justifyContent: 'center' }); som(diz('f2', 'repetir') - .05, 'pop', .8); q.forEach((x, i) => som(x, i < 3 ? 'pop' : 'sino', 1)); [q[0] + .45, q[1] + .55].forEach(x => som(x, 'botao', .9)); som(q[2] + .35, 'arrasta', .8);
    return t => { w.em(t, q[0] - .32); c.anima(t); [m1, m2].forEach((m, i) => { const a = q[i] + [.45, .55][i]; m.querySelector('.t').style.transform = `translateX(${-14 * Math.max(aperto(t, a, a + .1), aperto(t, a + .5, a + .6))}px)`; }); const k = io(en(t, q[2] + .35, q[2] + 1.05)); cheio.style.width = 300 * k + 'px'; bola.style.left = 300 * k + 'px'; brilho.style.transform = `scale(${1 + .15 * Math.sin(t * 7)})`; };
  });
  cena('f3', F('f3').de - .12, 'roxo', 'chicote', .5, (e) => {
    const me = diz('f3', 'mande') - .1, ajuda = teAjudou(e, 'f3', me + .05), fa = diz('f3', 'fala') - .1, chega = F('f3').ate + .3, cara = desenho(e, AVOH, 480), tel = desenho(e, 'telephone-receiver', 240), berro = balao(e, 'Fala<br>mais alto!', 'direita', 146, { lineHeight: 1, textAlign: 'center' }), certo = desenho(e, 'check-mark-button', 200);
    // o vídeo que a pessoa manda é este mesmo
    const env = el(e, 'peca', `<i style="position:absolute;left:52px;top:40px;font-size:112px;line-height:1.02">Som<br><span style="color:${AMARELO}">baixo?</span></i><i style="position:absolute;right:46px;bottom:40px;width:150px;height:150px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center">${icone('tocar', 110, '#4420B8')}</i>`, { width: '640px', height: '360px', borderRadius: '48px', background: `linear-gradient(135deg,${COR.azul[0]},${COR.azul[1]})`, border: '10px solid #fff', boxShadow: '0 30px 70px rgba(0,0,0,.35)' });
    som(me + .1, 'pop', .9); som(fa, 'pop', 1); som(diz('f3', 'alto') - .1, 'pop', .9); som(chega - .5, 'sobe', .8); som(chega + .08, 'sino', .9);
    return t => {
      ajuda(t); const s = salto(t, me + .25, 1e9, .5), a = salto(t, me + .1, 1e9, .5), b = salto(t, fa, chega - .1, .5), q = salto(t, chega + .05), grita = t > fa ? Math.exp(-.7 * (t - fa)) : 0, k = io(en(t, chega - .55, chega + .05)); lugar(cara, 1420, 640 + 6 * Math.sin(t * 3), { s: s.s * (1 + .05 * grita * Math.sin(t * 38)), o: s.o, g: 4 }); lugar(tel, 1670, 680, { s: s.s, o: s.o, g: 78 + 5 * Math.sin(t * 9) });
      lugar(berro, 1230, 200, { s: b.s * (1 + .035 * grita * Math.sin(t * 30)), o: b.o, g: -3 }); lugar(env, mix(450, 1420, k), 560 + 90 * Math.sin(Math.PI * k), { s: a.s * mix(1, .25, k), o: a.o * (1 - sv(en(k, .92, 1))), g: mix(-4, 8, k) + 1.5 * Math.sin(t * 4) }); lugar(certo, 1190, 460, { s: q.s, o: q.o });
    };
  });
  despedida('f4');
  return [['b1', 'c1', 'd1', 'e1'], 'f1'];
}
