'use strict';
/* As peças que se repetem de um vídeo para o outro: os desenhos dos botões do Android, as telas desenhadas (a ligação chegando,
 * o painel do alto) e as cenas que todo vídeo tem (a despedida). O que só um vídeo usa fica no cenas.js dele. */

/* Os desenhos do sistema (Material Icons, do Google, Apache 2.0): os mesmos que a pessoa vê no celular dela. */
const ICONE = {
  fone: 'M6.62 10.79c1.44 2.83 3.76 5.14 6.59 6.59l2.2-2.2c.27-.27.67-.36 1.02-.24 1.12.37 2.33.57 3.57.57.55 0 1 .45 1 1V20c0 .55-.45 1-1 1-9.39 0-17-7.61-17-17 0-.55.45-1 1-1h3.5c.55 0 1 .45 1 1 0 1.25.2 2.45.57 3.57.11.35.03.74-.25 1.02l-2.2 2.2z',
  perdida: 'M19.59 7L12 14.59 6.41 9H11V7H3v8h2v-4.59l7 7 9-9z',
  aviao: 'M21 16v-2l-8-5V3.5c0-.83-.67-1.5-1.5-1.5S10 2.67 10 3.5V9l-8 5v2l8-2.5V19l-2 1.5V22l3.5-1 3.5 1v-1.5L13 19v-5.5l8 2.5z',
  internet: 'M1 9l2 2c4.97-4.97 13.03-4.97 18 0l2-2C16.93 2.93 7.08 2.93 1 9zm8 8l3 3 3-3c-1.65-1.66-4.34-1.66-6 0zm-4-4l2 2c2.76-2.76 7.24-2.76 10 0l2-2C15.14 9.14 8.87 9.14 5 13z',
  bluetooth: 'M17.71 7.71L12 2h-1v7.59L6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 11 14.41V22h1l5.71-5.71-4.3-4.29 4.3-4.29zM13 5.83l1.88 1.88L13 9.59V5.83zm1.88 10.46L13 18.17v-3.76l1.88 1.88z',
  lanterna: 'M6 14l3 3v5h6v-5l3-3V9H6zm5-12h2v3h-2zM3.5 5.875L4.914 4.46l2.12 2.122L5.62 7.997zm13.46.71l2.123-2.12 1.414 1.414L18.375 8z',
  som: 'M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02zM14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z',
  sino: 'M12 22c1.1 0 2-.9 2-2h-4c0 1.1.89 2 2 2zm6-6v-5c0-3.07-1.64-5.64-4.5-6.32V4c0-.83-.67-1.5-1.5-1.5s-1.5.67-1.5 1.5v.68C7.63 5.36 6 7.92 6 11v5l-2 2v1h16v-1l-2-2z',
  mudo: 'M20 18.69L7.84 6.14 5.27 3.49 4 4.76l2.8 2.8v.01c-.52.99-.8 2.16-.8 3.42v5l-2 2v1h13.73l2 2L21 19.72l-1-1.03zM12 22c1.11 0 2-.89 2-2h-4c0 1.11.89 2 2 2zm6-7.32V11c0-3.08-1.64-5.64-4.5-6.32V4c0-.83-.67-1.5-1.5-1.5s-1.5.67-1.5 1.5v.68c-.15.03-.29.08-.42.12-.1.03-.2.07-.3.11h-.01c-.01 0-.01 0-.02.01-.23.09-.46.2-.68.31 0 0-.01 0-.01.01L18 14.68z',
  vibrar: 'M0 15h2V9H0v6zm3 2h2V7H3v10zm19-8v6h2V9h-2zm-3 8h2V7h-2v10zM16.5 3h-9C6.67 3 6 3.67 6 4.5v15c0 .83.67 1.5 1.5 1.5h9c.83 0 1.5-.67 1.5-1.5v-15c0-.83-.67-1.5-1.5-1.5zM16 19H8V5h8v14z',
  desligar: 'M13 3h-2v10h2V3zm4.83 2.17l-1.42 1.42C17.99 7.86 19 9.81 19 12c0 3.87-3.13 7-7 7s-7-3.13-7-7c0-2.19 1.01-4.14 2.58-5.42L6.17 5.17C4.23 6.82 3 9.26 3 12c0 4.97 4.03 9 9 9s9-4.03 9-9c0-2.74-1.23-5.18-3.17-6.83z',
  lua: 'M12 3a9 9 0 1 0 9 9c0-.46-.04-.92-.1-1.36a5.389 5.389 0 0 1-4.4 2.26 5.403 5.403 0 0 1-3.14-9.8c-.44-.06-.9-.1-1.36-.1z',
  bateria: 'M15.67 4H14V2h-4v2H8.33C7.6 4 7 4.6 7 5.33v15.33C7 21.4 7.6 22 8.33 22h7.33c.74 0 1.34-.6 1.34-1.33V5.33C17 4.6 16.4 4 15.67 4z',
  tocar: 'M8 5v14l11-7z',
};
/* O círculo com o tracinho do Não perturbe, em traços: assim ele pode ser desenhado aos poucos (d1 e d2, de 0 a 1). */
const tracinho = (cor, d1 = 1, d2 = 1, grosso = 2.1) => `<circle cx="12" cy="12" r="9" fill="none" stroke="${cor}" stroke-width="${grosso}" stroke-linecap="round" transform="rotate(-90 12 12)" pathLength="1" stroke-dasharray="${d1} 2" ${d1 <= .002 ? 'visibility="hidden"' : ''}/>`
  + `<path d="M7.6 12 H16.4" fill="none" stroke="${cor}" stroke-width="${grosso * 1.15}" stroke-linecap="round" pathLength="1" stroke-dasharray="${d2} 2" ${d2 <= .002 ? 'visibility="hidden"' : ''}/>`;
const icone = (nome, lado, cor = 'currentColor') => `<svg viewBox="0 0 24 24" width="${lado}" height="${lado}" style="display:block;flex:none">${nome === 'nao perturbe' ? tracinho(cor) : `<path fill="${cor}" d="${ICONE[nome]}"/>`}</svg>`;

/* Um aplicativo como na tela do celular: o desenho num quadradinho e o nome embaixo. */
function aplicativo(pai, lado, desenhar, nome = '', tam = 0) {
  const e = el(pai, 'peca', '', { width: lado + 'px', height: lado + 'px' });
  const q = el(e, '', '', { position: 'absolute', inset: 0, borderRadius: lado * .3 + 'px', background: '#fff', boxShadow: '0 22px 50px rgba(0,0,0,.28)', display: 'flex', alignItems: 'center', justifyContent: 'center' });
  desenhar(q);
  if (nome) el(e, '', nome, { position: 'absolute', left: '50%', top: lado * 1.12 + 'px', transform: 'translateX(-50%)', whiteSpace: 'nowrap', fontSize: tam + 'px' });
  return e;
}
/* A linha de uma lista de configurações sem nada escrito, para o nome que importa aparecer sozinho. */
const linhaLisa = (larg, alto = 40) => `<i style="display:block;width:${larg}px;height:${alto}px;border-radius:20px;background:#D9DCE6"></i>`;
/* A etiqueta com o nome da marca ou o que a peça é. */
const etiqueta = (pai, texto, tam = 96, css = {}) => el(pai, 'peca', texto, { fontSize: tam + 'px', background: '#fff', color: NOITE, borderRadius: tam * .32 + 'px', padding: `${tam * .04}px ${tam * .42}px ${tam * .15}px`, whiteSpace: 'nowrap', boxShadow: '0 16px 36px rgba(0,0,0,.3)', ...css });
/* O dedo que chega de baixo até o ponto [x, y], aperta em `tq` e sai depois de `fim`. */
function dedoToca(m, [x, y], t, tq, fim, { de = tq - .95, tam = 330, larga = 130 } = {}) {
  const k = io(en(t, de, tq - .12)), l = larga * io(en(t, tq + .35, tq + .85));
  m.por(mix(x + 420, x, k) + l, mix(y + 420, y, k) + l, { o: Math.min(sv(en(t, de, de + .35)), 1 - sv(en(t, fim - .1, fim + .15))), aperto: aperto(t, tq), tam });
  m.ondas(x, y, t, tq, 1.5);
}
/* A página que abre por cima, vinda da direita, como no celular. */
function abrePelaDireita(camada, k) {
  camada.style.visibility = k > 0 ? 'visible' : 'hidden';
  camada.style.transform = `translateX(${1080 * (1 - k)}px)`;
  camada.style.boxShadow = '-40px 0 80px rgba(0,0,0,.25)';
}

/* A ligação chegando (ou `chamando`, quando é a pessoa que liga): uma tela desenhada, com o nome de quem é da família. */
const ligacao = (nome, foto, { em_cima = 'Ligação de', chamando = false } = {}) => `<style>
.lg{position:relative;width:1080px;height:2520px;background:linear-gradient(170deg,#2B7A9B,#12385C 55%,#0A1F38);color:#fff;text-align:center;font-weight:700}
.lg .alto{position:absolute;left:0;right:0;top:0;height:120px;padding:26px 64px;display:flex;justify-content:space-between;font-size:48px}
.lg small{position:absolute;left:0;right:0;top:270px;font-size:78px;font-weight:600;opacity:.85}
.lg h1{position:absolute;left:0;right:0;top:370px;font-size:178px;line-height:1.05;font-weight:800;white-space:nowrap}
.lg .rosto{position:absolute;left:190px;top:760px;width:700px;height:700px;border-radius:50%;background:rgba(255,255,255,.16);display:flex;align-items:center;justify-content:center}
.lg .rosto img{width:540px}
.lg i{position:absolute;top:1840px;width:300px;height:300px;border-radius:50%;display:flex;align-items:center;justify-content:center}
.lg span.r{position:absolute;top:2170px;width:420px;font-size:66px}
</style><div class="lg"><div class="alto"><span>10:30</span><span>87%</span></div><small>${em_cima}</small><h1>${nome}</h1><div class="rosto"><img src="ic/${foto}.svg"></div>
${chamando ? `<i style="left:390px;background:#E5433A"><b style="transform:rotate(135deg)">${icone('fone', 170, '#fff')}</b></i><span class="r" style="left:330px">Desligar</span>`
    : `<i style="left:130px;background:#E5433A"><b style="transform:rotate(135deg)">${icone('fone', 170, '#fff')}</b></i><i class="sim" style="left:650px;background:#22B35E">${icone('fone', 170, '#fff')}</i><span class="r" style="left:70px">Recusar</span><span class="r" style="left:590px">Atender</span>`}</div>`;

/* O painel que desce do alto da tela, desenhado: o de verdade mostraria a rede e os avisos de quem gravou. `aceso` diz os
 * botões ligados; `painel.pinta(nome, k)` apaga e acende um deles (k de 0 a 1). */
const BOTOES_DO_PAINEL = [['internet', 'Internet'], ['bluetooth', 'Bluetooth'], ['nao perturbe', 'Não perturbe'], ['lanterna', 'Lanterna'], ['aviao', 'Modo avião'], ['bateria', 'Economia']];
const LIGADO = [47, 93, 170], DESLIGADO = [217, 221, 232];
function botaoDoPainel(pai, nome, texto, larg = 490, alto = 230) {
  const e = el(pai, '', '', { width: larg + 'px', height: alto + 'px', borderRadius: alto * .34 + 'px', display: 'flex', alignItems: 'center', gap: alto * .09 + 'px', padding: `0 ${alto * .15}px`, fontSize: alto * .2 + 'px', fontWeight: 700, whiteSpace: 'nowrap', letterSpacing: '-.01em' });
  e.innerHTML = icone(nome, alto * .37) + `<span>${texto}</span>`;
  e.pinta = k => { e.style.background = `rgb(${DESLIGADO.map((d, i) => Math.round(mix(d, LIGADO[i], k)))})`; e.style.color = k > .5 ? '#fff' : '#2B3140'; };
  e.pinta(0);
  return e;
}
function painel(f, aceso = ['internet', 'nao perturbe']) {
  const e = el(f.tela, '', `<div style="position:absolute;left:0;right:0;top:0;height:120px;padding:26px 64px;display:flex;justify-content:space-between;font-size:48px;color:#2B3140;font-weight:700"><span>10:30</span><span>87%</span></div>`,
    { position: 'absolute', left: 0, top: 0, width: '1080px', height: '1330px', background: '#F3F4F9', borderRadius: '0 0 90px 90px', boxShadow: '0 40px 90px rgba(0,0,0,.35)' });
  el(e, '', `<i style="position:absolute;left:0;top:0;bottom:0;width:62%;border-radius:60px;background:#2F5DAA"></i><img src="ic/sun.svg" style="position:absolute;left:34px;top:16px;width:88px">`, { position: 'absolute', left: '40px', right: '40px', top: '170px', height: '120px', borderRadius: '60px', background: '#D9DDE8', overflow: 'hidden' });
  const g = el(e, '', '', { position: 'absolute', left: '40px', top: '350px', width: '1000px', display: 'flex', flexWrap: 'wrap', gap: '20px' });
  e.botoes = Object.fromEntries(BOTOES_DO_PAINEL.map(([n, x]) => [n, botaoDoPainel(g, n, x)]));
  el(e, '', '', { position: 'absolute', left: '440px', bottom: '36px', width: '200px', height: '14px', borderRadius: '7px', background: '#B7BDCB' });
  e.pinta = (n, k) => e.botoes[n].pinta(k);
  aceso.forEach(n => e.pinta(n, 1));
  /* quanto dele já desceu: 0 escondido no alto, 1 inteiro */
  e.desce = k => { e.style.transform = `translateY(${-1420 * (1 - k)}px)`; e.style.visibility = k <= .002 ? 'hidden' : 'visible'; };
  return e;
}
/* Onde fica cada botão do painel, na tela do celular: [x1, y1, x2, y2]. */
const lugarNoPainel = nome => { const i = BOTOES_DO_PAINEL.findIndex(b => b[0] === nome), x = 40 + 510 * (i % 2), y = 350 + 250 * Math.floor(i / 2); return [x, y, x + 490, y + 230]; };

/* As ondas do som saindo de um ponto, dos dois lados (k: a força). */
function ondas(pai, raio = 300, cor = AMARELO) {
  const e = el(pai, 'peca', `<svg viewBox="-100 -100 200 200" width="${raio * 2}" height="${raio * 2}" style="display:block;overflow:visible">${[52, 72, 92].flatMap(r => [-1, 1].map(l => `<path class="o" d="M${l * r * .77} ${-r * .64} A${r} ${r} 0 0 ${l > 0 ? 1 : 0} ${l * r * .77} ${r * .64}" fill="none" stroke="${cor}" stroke-width="9" stroke-linecap="round"/>`)).join('')}</svg>`, { lineHeight: 0 });
  const p = [...e.querySelectorAll('.o')];
  e.bate = (t, k) => p.forEach((x, i) => { x.style.opacity = k * Math.max(0, Math.sin(t * 9 - Math.floor(i / 2) * 1.1)); });
  return e;
}

/* A despedida, igual em todos os vídeos: a tartaruga do "bem devagar" acena, e sobem os corações. */
function despedida(k) {
  cena(k, F(k).de - .12, 'amarelo', 'circulo', .55, (e) => {
    const tart = desenho(e, 'turtle', 560), mao = desenho(e, 'waving-hand-medium-light-skin-tone', 250), cor = [0, 1, 2, 3, 4].map(() => desenho(e, 'red-heart', 130));
    const w = titulo(e, [['Até', diz(k, 'ate') - .05], ['o', diz(k, 'o') - .05], ['próximo!', diz(k, 'proximo') - .05, { cor: TERRA }]], 160, 640, 210, 1600, { color: NOITE, justifyContent: 'center' });
    som(F(k).de, 'pop', 1); som(diz(k, 'proximo') - .05, 'sino', .8);
    return t => {
      const s = salto(t, F(k).de - .05, 1e9, .55), a = diz(k, 'ate') - .1, q = salto(t, a); w.em(t);
      lugar(tart, 900, 350 + 8 * Math.sin(t * 4), { s: s.s, o: s.o, g: 2.5 * Math.sin(t * 4), extra: 'scaleX(-1)' }); lugar(mao, 1330, 250, { s: q.s, o: q.o, g: 20 * Math.sin((t - a) * 9) });
      cor.forEach((c, i) => { const d = t - F(k).de - .35 - i * .3, n = en(d, 0, 2.4); lugar(c, [430, 1560, 600, 1660, 1200][i] + 30 * Math.sin(d * 3 + i), 540 - 430 * n, { s: mix(.4, 1, sai(n)), o: d > 0 ? Math.min(1, d * 4) * (1 - sv(en(n, .6, 1))) : 0, g: 12 * Math.sin(d * 3 + i) }); });
    };
  });
}
/* Os lugares tracejados dos cartões do resumo, para a tela não ficar vazia à espera deles. `quando`: a hora de cada
   cartão; `antes`, a peça que fica por cima. Devolve a função que os põe no lugar em cada instante. */
function vagasDoResumo(e, antes, quando) {
  const v = quando.map((_, i) => { const x = el(e, 'peca', i + 1 + '', { width: '420px', height: '690px', borderRadius: '48px', border: '6px dashed rgba(255,255,255,.17)', color: 'rgba(255,255,255,.17)', fontSize: '260px', lineHeight: '620px', textAlign: 'center' }); e.insertBefore(x, antes); return x; });
  return t => v.forEach((x, i) => { const s = salto(t, quando[0] - .2 + .05 * i, 1e9, .4); lugar(x, 285 + 450 * i, 420, { s: s.s, o: s.o * (1 - sv(en(t, quando[i], quando[i] + .2))) }); });
}
/* O joinha com "Te ajudou?" embaixo, no pedido de mandar o vídeo para alguém: da frase `k` até o instante `ate`. */
function teAjudou(e, k, ate) {
  const joia = desenho(e, 'thumbs-up', 460), a = F(k).de + .02, b = diz(k, 'ajudou') - .05, w = titulo(e, [['Te', diz(k, 'te') - .05], ['ajudou?', b, { cor: AMARELO }]], 160, 610, 190, 1600, { justifyContent: 'center' });
  som(a, 'pop', .9); som(b, 'pop', .8);
  return t => { const j = salto(t, a, ate, .5); lugar(joia, 960, 350, { s: j.s * .92, o: j.o, g: 6 * Math.sin(t * 5) }); w.em(t, ate); };
}
/* O papel picado da comemoração, a partir do instante `a`. */
function papelPicado(e, a, quantos = 90) {
  const c = [...Array(quantos)].map((_, i) => { const r = n => (Math.sin(i * 127.1 + n * 311.7) * 43758.5453 % 1 + 1) % 1; return { e: el(e, 'peca', '', { width: 18 + 16 * r(1) + 'px', height: 30 + 18 * r(2) + 'px', background: ['#FFD43B', '#FF7A59', '#5AC8FA', '#fff', '#B48CFF'][i % 5], borderRadius: '5px' }), x: 1920 * r(3), v: 420 + 380 * r(4), a: r(5), g: 200 + 500 * r(6) }; });
  return t => c.forEach(p => { const d = t - a - p.a * .5; lugar(p.e, p.x + 40 * Math.sin(d * 3 + p.a * 9), -60 + p.v * d + 40 * d * d, { o: d > 0 ? 1 : 0, g: p.g * d, extra: `scaleY(${Math.cos(d * 7 + p.a * 6)})` }); });
}
/* O comentário sendo escrito e a seta que aponta para baixo. */
function comentario(k, frase, foto, de, ate, embaixo) {
  cena(k, F(k).de - .12, 'teal', 'sobe', .5, (e) => {
    const c = el(e, 'cartao', '', { width: '1560px', height: '290px', justifyContent: 'flex-start', padding: '0 60px', gap: '44px', fontSize: '96px', fontWeight: 600 });
    img(c, `ic/${foto}.svg`, { width: '190px' }); const x = el(c, '', ''), s1 = seta(e, { alto: 330 });
    som(F(k).de, 'pop', .9); som(embaixo, 'pop', .8); som(de, 'tecla', .8);
    return t => {
      const s = salto(t, F(k).de), n = en(t, de, ate); lugar(c, 960, 270, { s: s.s, o: s.o });
      x.innerHTML = frase.slice(0, Math.round(frase.length * n)) + `<span style="opacity:${(t * 2 % 1) < .55 ? 1 : 0};color:#0E9A97">|</span>`;
      const u = salto(t, embaixo); lugar(s1, 960, 640 + 34 * Math.abs(Math.sin(t * 4.2)), { s: u.s, o: u.o, g: 180 });
    };
  });
}
