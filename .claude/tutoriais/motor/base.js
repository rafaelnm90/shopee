'use strict';
/* As peças de todo tutorial: tudo é função do instante t, para o vídeo sair quadro a quadro. A página abre com ?v=PASTA, e as
 * telas, os tempos e as cenas são os da pasta do vídeo. */
const DO_VIDEO = `../${new URLSearchParams(location.search).get('v')}/`;
const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const en = (t, a, b) => b <= a ? (t >= a ? 1 : 0) : cl((t - a) / (b - a));       // quanto do caminho de a até b já passou
const sv = x => x * x * (3 - 2 * x);                                             // começa e termina devagar
const io = x => x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;        // devagar, rápido, devagar
const sai = x => 1 - Math.pow(1 - x, 3);                                         // chega devagar
const mola = x => x <= 0 ? 0 : x >= 1 ? 1 : 1 + 2.4 * Math.pow(x - 1, 3) + 1.4 * Math.pow(x - 1, 2);   // passa um pouco e volta
const mix = (a, b, k) => a + (b - a) * k;
const aparece = (t, de, ate, e = .35, s = .25) => Math.min(sv(en(t, de, de + e)), 1 - sv(en(t, ate - s, ate)));

function el(pai, classe = '', html = '', css = {}) {
  const d = document.createElement('div');
  if (classe) d.className = classe;
  if (html) d.innerHTML = html;
  Object.assign(d.style, css);
  pai.appendChild(d);
  return d;
}
function img(pai, src, css = {}, classe = '') {
  const i = document.createElement('img');
  i.src = src;
  if (classe) i.className = classe;
  Object.assign(i.style, css);
  pai.appendChild(i);
  return i;
}
/* Põe a peça no lugar pelo centro dela (x, y), com a escala, o giro e a presença. */
function lugar(e, x, y, { s = 1, g = 0, o = 1, extra = '' } = {}) {
  e.style.opacity = o;
  e.style.visibility = o <= .003 || s <= .002 ? 'hidden' : 'visible';
  e.style.transform = `translate(${x}px,${y}px) translate(-50%,-50%) ${extra} rotate(${g}deg) scale(${s})`;
}
/* Entra com um salto no instante `em` (e sai em `ate`, se tiver). Devolve {s, o}. */
function salto(t, em, ate = 1e9, d = .42) {
  const k = en(t, em, em + d), f = sv(en(t, ate, ate + .22));
  return { s: mix(.35, 1, mola(k)) * (1 - .25 * f), o: Math.min(1, k * 3) * (1 - f) };
}

/* --- A linha do tempo da voz --- */
let T = null;
const F = k => T.frases[k];
const norma = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]/g, '');
function palavra(k, p, n = 0) {
  const l = F(k).palavras.filter(x => norma(x[0]) === norma(p));
  if (!l[n]) throw Error(`sem a palavra ${p} (${n}) em ${k}`);
  return l[n];
}
const diz = (k, p, n = 0) => palavra(k, p, n)[1];        // quando a palavra começa
const disse = (k, p, n = 0) => palavra(k, p, n)[2];      // quando ela acaba

/* --- Os sons: cada cena anota os dela, e a mistura os põe --- */
const sons = [];
const som = (t, tipo, volume = 1) => { sons.push({ t: +t.toFixed(3), tipo, volume }); return t; };

/* --- O celular: uma tela de 1080 x 2520 na moldura, vista por uma câmera --- */
class Fone {
  constructor(pai, { brilho = true } = {}) {
    this.raiz = el(pai, 'fone');
    this.botao = el(this.raiz, 'fone-botao');
    this.corpo = el(this.raiz, 'fone-corpo');
    this.tela = el(this.raiz, 'fone-tela');
    this.t = {};
    this.marca = el(this.raiz, '', '', { position: 'absolute', width: '0', height: '0' });
    this.noite = el(this.raiz, 'fone-tela', '', { background: '#04060c', visibility: 'hidden' });
    this.por_cima = el(this.raiz, 'fone-tela', '', { background: 'transparent' });
    if (brilho) this.reflexo = el(this.por_cima, 'fone-reflexo');
  }
  camada(nome, arquivo, css = {}) {
    return this.t[nome] = img(this.tela, `${DO_VIDEO}telas/${arquivo || nome}.png`, { position: 'absolute', left: 0, top: 0, width: '1080px', ...css });
  }
  /* uma tela desenhada, no lugar da gravada */
  desenho(nome, html, css = {}) {
    return this.t[nome] = el(this.tela, '', html, { position: 'absolute', left: 0, top: 0, width: '1080px', ...css });
  }
  /* A grossura do celular, para ele poder virar: devolve a borda da direita e a da esquerda, cada uma com `tecla([y1, y2], cor)`,
   * que põe um botão nela, na altura da tela. A câmera só mostra a borda que está de frente para quem olha (com peças atrás, o
   * navegador desenha ora uma, ora outra na frente), e cada borda são três peças: numa só, alta, a ponta às vezes não é desenhada. */
  lados(grosso = 220) {
    this.raiz.style.transformStyle = 'preserve-3d'; this.botao.style.display = 'none'; this.corpo.style.boxShadow = 'inset 0 0 0 5px #4a5160';
    return this.bordas = [[1114, '0 50%', 90], [-34 - grosso, '100% 50%', -90]].map(([x, eixo, g]) => {
      const partes = [[116, 472], [1288, 2404], [470, 1290]].map(([a, b]) => el(this.raiz, '', '', { position: 'absolute', left: x + 'px', top: a + 'px', width: grosso + 'px', height: b - a + 'px', transformOrigin: eixo, transform: `rotateY(${g}deg)`, background: 'linear-gradient(90deg,#3A4356,#667189 22%,#4A546A 60%,#2A3140)' }));
      const tecla = ([y1, y2], cor) => { const n = y1 < 1290 ? 2 : 1; return el(partes[n], '', '', { position: 'absolute', left: grosso / 4 + 'px', top: y1 - [116, 1288, 470][n] + 'px', width: grosso / 2 + 'px', height: y2 - y1 + 'px', borderRadius: '40px', background: cor, boxShadow: '0 0 0 6px rgba(0,0,0,.35), inset 0 8px 0 rgba(255,255,255,.35)' }); };
      return { partes, tecla };
    });
  }
  /* a tela apagando: 0 acesa, 1 apagada */
  apagar(k) {
    this.noite.style.opacity = k;
    this.noite.style.visibility = k <= .003 ? 'hidden' : 'visible';
  }
  /* x, y: onde fica no quadro o ponto (px, py) da tela; l: a largura da tela no quadro. */
  camera(c) {
    this.c = c;
    this.raiz.style.transform = `translate(${c.x}px,${c.y}px) perspective(2600px) rotateX(${c.rx || 0}deg) rotateY(${c.ry || 0}deg) `
      + `rotateZ(${c.rz || 0}deg) ${this.bordas ? `scale3d(${[1, 1, 1].fill(c.l / 1080)})` : `scale(${c.l / 1080})`} translate(${-c.px}px,${-c.py}px)`;
    if (this.bordas) { const olho = c.px - 2600 * Math.sin((c.ry || 0) * Math.PI / 180) * 1080 / c.l; this.bordas.forEach((b, i) => b.partes.forEach(x => { x.style.visibility = (i ? olho < -34 : olho > 1114) ? 'visible' : 'hidden'; })); }
    this.raiz.style.opacity = c.o === undefined ? 1 : c.o;
  }
  ponto(px, py) {
    this.marca.style.left = px + 'px';
    this.marca.style.top = py + 'px';
    const r = this.marca.getBoundingClientRect();
    return [r.left, r.top];
  }
}
/* A câmera entre os pontos-chave [t, {x, y, px, py, l, rx, ry, rz}]; o que um ponto não diz fica como no anterior. */
function camera(t, chaves, curva = io) {
  let a = { rx: 0, ry: 0, rz: 0, o: 1, ...chaves[0][1] }, ta = chaves[0][0];
  for (let i = 1; i < chaves.length; i++) {
    const [tb, cb, da] = chaves[i], b = { ...a, ...cb }, de = da === undefined ? ta : da;
    if (t < tb) {
      const k = curva(en(t, de, tb)), r = {};
      for (const n in b) r[n] = n === 'l' ? Math.exp(mix(Math.log(a.l), Math.log(b.l), k)) : mix(a[n], b[n], k);
      return r;
    }
    a = b; ta = tb;
  }
  return a;
}
/* O valor entre os pontos-chave [t, v]; com 3 números, [t, v, começo do movimento]. */
function valor(t, chaves, curva = io) {
  let [ta, a] = chaves[0];
  for (let i = 1; i < chaves.length; i++) {
    const [tb, b, da] = chaves[i];
    if (t < tb) return mix(a, b, curva(en(t, da === undefined ? ta : da, tb)));
    a = b; ta = tb;
  }
  return a;
}

/* A tela que apaga em `em`: pisca uma vez e cai, como no celular. Devolve quanto dela já apagou. */
const apagando = (t, em) => t < em ? 0 : t < em + .07 ? .55 : t < em + .13 ? .25 : mix(.45, 1, sai(en(t, em + .13, em + .42)));

/* A luz em volta do que importa: o resto da tela escurece. */
class Holofote {
  constructor(fone, { cor = '#FFD43B', escuro = .58, borda = 9 } = {}) {
    this.e = el(fone.por_cima, '', '', { position: 'absolute', boxSizing: 'border-box' });
    this.cor = cor; this.escuro = escuro; this.borda = borda;
  }
  por(x1, y1, x2, y2, raio, k, pulso = 0) {
    const f = 14 * pulso;
    Object.assign(this.e.style, {
      left: x1 - f + 'px', top: y1 - f + 'px', width: x2 - x1 + 2 * f + 'px', height: y2 - y1 + 2 * f + 'px', borderRadius: raio + f + 'px',
      visibility: k <= .003 ? 'hidden' : 'visible', opacity: k, border: `${this.borda}px solid ${this.cor}`,
      boxShadow: `0 0 0 6000px rgba(8,20,44,${this.escuro})`,
    });
  }
}

/* A mão (a ponta do dedo fica no ponto) e as ondas do toque. */
class Mao {
  constructor(pai, cor = '#FFD43B') {
    this.aneis = [0, 1].map(() => el(pai, 'anel', '', { borderColor: cor }));
    this.e = img(pai, 'mao.png', { position: 'absolute', left: 0, top: 0, width: '692px', transformOrigin: '297px 116px' });
  }
  por(x, y, { o = 1, aperto = 0, tam = 250, giro = -10 } = {}) {
    const s = tam / 512 * (1 - .13 * aperto);
    this.e.style.opacity = o;
    this.e.style.visibility = o <= .003 ? 'hidden' : 'visible';
    this.e.style.transform = `translate(${x - 297}px,${y - 116 + 30 * (1 - aperto) + 70 * (1 - o)}px) rotate(${giro}deg) scale(${s})`;
  }
  ondas(x, y, t, em, tam = 1) {
    this.aneis.forEach((a, i) => {
      const p = en(t, em + i * .16, em + i * .16 + .7);
      const s = mix(.25, 1.25, sai(p)) * tam;
      a.style.visibility = p > 0 && p < 1 ? 'visible' : 'hidden';
      a.style.opacity = (1 - p);
      a.style.transform = `translate(${x}px,${y}px) translate(-50%,-50%) scale(${s})`;
    });
  }
}
/* O dedo apertando entre `de` e `ate`. */
const aperto = (t, de, ate = de + .16) => Math.min(sv(en(t, de - .18, de)), 1 - sv(en(t, ate, ate + .22)));

/* Uma frase em que cada palavra salta na hora dela: [[texto, instante, {cor, tam, bate}], ...]; '|' quebra a linha. `bate` é a
 * hora em que a palavra que já estava na tela cresce um pouco, só para a direita, sem encostar na de antes: com ele, a frase
 * inteira pode estar lá desde o começo. */
class Palavras {
  constructor(pai, itens, css = {}) {
    this.e = el(pai, 'palavras', '', css);
    this.itens = itens.map(([texto, em, op = {}]) => {
      if (texto === '|') { el(this.e, '', '', { flexBasis: '100%', height: '0' }); return null; }
      const s = el(this.e, 'palavra', texto, { color: op.cor || '', fontSize: op.tam ? op.tam + 'px' : '', ...(op.css || {}) });
      if (op.bate !== undefined) s.dataset.cresce = .12;           // para o conferir.js ver até onde ela chega
      return { s, em, op };
    }).filter(Boolean);
  }
  em(t, ate = 1e9) {
    let algum = false;
    for (const { s, em, op } of this.itens) {
      const k = salto(t, em, ate, .38), b = op.bate === undefined ? 0 : .12 * Math.sin(Math.PI * en(t, op.bate, op.bate + .42));
      s.style.opacity = k.o;
      s.style.visibility = k.o <= .003 ? 'hidden' : 'visible';
      s.style.transform = `translate(${b * 50}%, ${(1 - Math.min(1, k.o)) * 40}px) scale(${k.s + b})`;
      algum = algum || k.o > 0;
    }
    this.e.style.visibility = algum ? 'visible' : 'hidden';
  }
}

const ENGRENAGEM = 'M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l2.03-1.58c.18-.14.23-.41.12-.61l-1.92-3.32c-.12-.22-.37-.29-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54c-.04-.24-.24-.41-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96c-.22-.08-.47 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.05.3-.09.63-.09.94s.02.64.07.94l-2.03 1.58c-.18.14-.23.41-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61l-2.01-1.58zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6s1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6z';
/* O ícone das Configurações, em desenho: a bola azul e a engrenagem branca, que gira. */
function engrenagem(pai, lado, { bola = '#3C5A99', cor = '#fff', sombra = true } = {}) {
  const e = el(pai, '', `<svg viewBox="0 0 24 24" width="100%" height="100%"><path fill="${cor}" d="${ENGRENAGEM}"/></svg>`, {
    position: 'absolute', left: 0, top: 0, width: lado + 'px', height: lado + 'px', borderRadius: '50%', background: bola,
    boxShadow: sombra ? '0 30px 70px rgba(0,0,0,.35)' : 'none', display: 'flex', alignItems: 'center', justifyContent: 'center' });
  const s = e.firstChild;
  s.style.width = s.style.height = '66%';
  e.girar = g => { s.style.transform = `rotate(${g}deg)`; };
  return e;
}
function seta(pai, { cor = '#FFD43B', alto = 300 } = {}) {   // uma seta grande para cima
  return el(pai, '', `<svg viewBox="0 0 100 150" height="${alto}"><path d="M50 4 L94 56 H67 V146 H33 V56 H6 Z" fill="${cor}" stroke="rgba(0,0,0,.18)" stroke-width="2" stroke-linejoin="round"/></svg>`,
    { position: 'absolute', left: 0, top: 0, lineHeight: 0 });
}

async function carregar() {
  T = await (await fetch(DO_VIDEO + 'tempo.json')).json();
  await document.fonts.load('800 100px Atk', 'Aç');
  for (const peso of [600, 700, 800]) await document.fonts.load(peso + ' 100px Zero', '0');
  await document.fonts.ready;
}
async function imagens() { await Promise.all([...document.images].map(i => i.decode())); }
