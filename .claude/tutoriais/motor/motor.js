'use strict';
/* O motor das cenas: cada frase é uma cena, com a cor e a passagem dela, o número do passo no canto e a legenda da voz.
 * O cenas.js de cada vídeo tem a função montar(), que chama cena(...) na ordem e devolve os passos: [[a frase em que cada
 * passo começa], a frase em que o último acaba], e a função capa(e), a imagem do vídeo no YouTube (?capa na página). */
const COR = { azul: ['#2A74F0', '#0C43B0'], verde: ['#0F9A63', '#055A37'], roxo: ['#7C4DFF', '#4420B8'], laranja: ['#EA5B0C', '#A93403'],
  amarelo: ['#FFD95A', '#FFB400'], marinho: ['#1D3F78', '#0A1B38'], teal: ['#0E9A97', '#075158'], rosa: ['#E23D7B', '#96184A'] };
const PASSOS = ['azul', 'verde', 'roxo', 'laranja', 'teal', 'rosa'], NUMEROS = ['um', 'dois', 'tres', 'quatro', 'cinco', 'seis'];
const AMARELO = '#FFD43B', NOITE = '#10223F', TERRA = '#B93A04';
const palco = document.getElementById('palco');
const cenas = [];

/* Uma cena: começa em `de`, na cor, com a passagem `entra` de `d` segundos em volta do começo:
 * chicote (de lado), sobe (de baixo), circulo (abre do ponto cx, cy), perto (a de antes passa pela câmera) ou corte. */
function cena(nome, de, cor, entra, d, monta, { cx = 960, cy = 480 } = {}) {
  const e = el(palco, 'cena', '', { background: `linear-gradient(135deg, ${COR[cor][0]}, ${COR[cor][1]})` });
  const bolhas = [[260, 820, 520], [1720, 130, 640], [1100, 980, 420]].map(([x, y, r]) => [el(e, 'bolha', '', { width: r + 'px', height: r + 'px' }), x, y]);
  const c = { nome, de, cor, entra, d, e, bolhas, cx, cy };
  c.anima = monta(e, c) || (() => {});
  c.pe = el(e, 'pe', '', { background: `linear-gradient(to top, ${COR[cor][1]} 22%, ${COR[cor][1]}00)` });
  cenas.push(c);
  if (entra === 'chicote' || entra === 'sobe' || entra === 'perto') som(de - d * .45, 'sopro', .9);
  return c;
}
const titulo = (pai, itens, x, y, tam, larg = 860, css = {}) => new Palavras(pai, itens, { left: x + 'px', top: y + 'px', width: larg + 'px', fontSize: tam + 'px', ...css });
const desenho = (pai, nome, larg, css = {}) => img(pai, `ic/${nome}.svg`, { position: 'absolute', left: 0, top: 0, width: larg + 'px', ...css });
/* O papelzinho com a palavra que se procura na tela. */
const bilhete = (pai, palavra, tam, { em_cima = 'Procure', css = {} } = {}) =>
  el(pai, 'bilhete', `<small>${em_cima}</small><span style="display:inline-block">${palavra}</span>`, { fontSize: tam + 'px', padding: `${tam * .22}px ${tam * .5}px ${tam * .38}px`, lineHeight: 1.08, ...css });

/* O número do passo: entra enorme e vira a etiqueta do canto. */
function etiquetas(comeca, fim) {
  const cima = el(palco, '', '', { position: 'absolute', inset: 0, zIndex: 50 }), total = comeca.length;
  const feitas = comeca.map((k, i) => {
    const de = F(k).de - .18, ate = F(comeca[i + 1] || fim).de - .25, vai = diz(k, NUMEROS[i]) + .75;
    const tr = el(cima, 'trilha', `Passo ${i + 1} de ${total}<br>${comeca.map((_, n) => `<i style="${n <= i ? 'background:#FFD43B' : ''}"></i>`).join('')}`);
    const nome = el(cima, '', 'Passo', { position: 'absolute', left: 0, top: 0, fontSize: '210px' }), b = el(cima, 'passo', `<b style="color:${COR[PASSOS[i]][0]}">${i + 1}</b>`);
    som(de, 'passo', 1); som(vai, 'sopro', .5);
    return t => {
      const s = salto(t, de, 1e9, .5), k2 = io(en(t, vai, vai + .6)), f = sv(en(t, ate, ate + .2)), vis = t >= de - .02 && t < ate + .25;
      b.style.display = tr.style.display = nome.style.display = vis ? '' : 'none';
      if (!vis) return;
      lugar(b, mix(1230, 100, k2), mix(480, 98, k2), { s: s.s * mix(1, .168, k2), o: s.o * (1 - f) });
      lugar(nome, 560, 470, { o: s.o * (1 - sv(en(k2, 0, .4))), s: s.s });
      tr.style.opacity = sv(en(k2, .7, 1)) * (1 - f);
    };
  });
  return t => feitas.forEach(f => f(t));
}

/* A legenda da voz: um pedaço de cada vez, com a palavra da hora em amarelo. A barra do roteiro diz onde ela troca. */
function legendas() {
  const pilula = el(palco, 'pilula', '', { zIndex: 60 }), pedacos = [];
  for (const [k, f] of Object.entries(T.frases)) {
    let i = 0;
    for (const pedaco of f.legenda.split('|')) {
      const n = pedaco.trim().split(/\s+/).length, w = f.palavras.slice(i, i + n); i += n;
      pedacos.push({ de: w[0][1] - .06, w, fim: i === f.palavras.length ? f.ate + Math.min(.45, f.pausa * .6) : null });
    }
    if (i !== f.palavras.length) throw Error(`legenda de ${k}: ${i} de ${f.palavras.length} palavras`);
  }
  pedacos.forEach((x, i) => { x.ate = x.fim || pedacos[i + 1].de; });
  let atual = -1;
  return t => {
    const i = pedacos.findIndex(x => t >= x.de && t < x.ate);
    if (i < 0) { pilula.style.visibility = 'hidden'; atual = -1; return; }
    const { de, ate, w } = pedacos[i];
    if (i !== atual) { pilula.innerHTML = w.map(p => `<span>${p[0]}</span>`).join(' '); atual = i; }
    pilula.style.visibility = 'visible';
    w.forEach((p, n) => { const fala = t >= p[1] - .04 && t < (w[n + 1] ? w[n + 1][1] - .04 : ate); pilula.children[n].style.color = fala ? AMARELO : t >= p[1] ? '#fff' : 'rgba(255,255,255,.66)'; });
    const k = sai(en(t, de, de + .16));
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
    s.transform = '';                        // o lugar da mão é medido na tela: com a cena já deslizando, ele sairia errado
    c.anima(t, c);
    let tr = '', fi = '', cp = '', o = 1;
    if (c.d && t < c.de + c.d / 2) {
      const k = en(t, ini, c.de + c.d / 2), e = io(k), v = Math.sin(Math.PI * k);
      if (c.entra === 'chicote') { tr = `translateX(${1920 * (1 - e)}px)`; fi = v > .75 ? 'url(#bh2)' : v > .3 ? 'url(#bh1)' : ''; }
      if (c.entra === 'sobe') { tr = `translateY(${1080 * (1 - e)}px)`; fi = v > .75 ? 'url(#bv2)' : v > .3 ? 'url(#bv1)' : ''; }
      if (c.entra === 'circulo') cp = `circle(${2100 * io(k)}px at ${c.cx}px ${c.cy}px)`;
      if (c.entra === 'perto') { tr = `scale(${mix(.72, 1, sai(k))})`; o = sv(en(k, .25, .8)); }
    }
    if (p && p.d && t > p.de - p.d / 2) {
      const k = en(t, p.de - p.d / 2, fim), e = io(k), v = Math.sin(Math.PI * k);
      if (p.entra === 'chicote') { tr = `translateX(${-1920 * e}px)`; fi = v > .75 ? 'url(#bh2)' : v > .3 ? 'url(#bh1)' : ''; }
      if (p.entra === 'sobe') { tr = `translateY(${-1080 * e}px)`; fi = v > .75 ? 'url(#bv2)' : v > .3 ? 'url(#bv1)' : ''; }
      if (p.entra === 'circulo') tr = `scale(${1 + .06 * e})`;
      if (p.entra === 'perto') tr = `scale(${1 + .9 * k * k})`;
    }
    s.transform = tr; s.filter = fi; s.clipPath = cp; s.opacity = o; s.zIndex = i + 1;
  }
  porCima(t); legenda(t);
}
/* O instante de um rótulo: 12.5, a1 (o começo da frase), a1$ (o fim), a1:tela (a palavra), a1:tela#1 (a 2ª vez dela), com +0.3 ou -0.3. */
function quando(x) {
  if (!isNaN(x)) return +x;
  const m = /^([a-z]\d+)(\$)?(?::([a-zà-ú]+)(?:#(\d))?)?([+-][\d.]+)?$/i.exec(x);
  if (!m) throw Error('instante sem sentido: ' + x);
  return (m[3] ? diz(m[1], m[3], +(m[4] || 0)) : m[2] ? F(m[1]).ate : F(m[1]).de) + +(m[5] || 0);
}
async function iniciar() {
  await carregar();
  if (new URLSearchParams(location.search).has('capa')) { capa(el(palco, 'cena')); await imagens(); return true; }
  porCima = etiquetas(...montar()); legenda = legendas();
  await imagens();
  Object.assign(window, { ir, sons, quando, duracao: T.duracao });
  ir(0);
  return true;
}
