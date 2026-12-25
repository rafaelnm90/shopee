'use strict';
/* "Propaganda pulando na tela do celular?": as cenas, na ordem das frases do roteiro. A propaganda tampa a foto da neta no
 * começo, e a foto volta inteira no fim. O aplicativo culpado, as propagandas e as listas de aplicativos são inventados. */
const AVO = 'old-woman-medium-light-skin-tone', NETA = 'girl-medium-light-skin-tone', AVOH = 'old-man-medium-skin-tone', CULPADO = 'Lanterna Xereta';

/* Nas telas de verdade: a linha Apps das configurações e a Play Store na tela inicial. */
const LINHA_DE_APPS = [1126, 1316], LOJA_NA_TELA = [954, 1896];

/* A foto que a pessoa abriu: a neta, os balões e o bolo do aniversário dela. */
const FOTO = `<div style="position:relative;width:1080px;height:2520px;overflow:hidden;background:linear-gradient(#69C3F2,#BFE8FB 1500px,#F4C084 1500px,#DD8F4C)"><svg viewBox="0 0 1080 420" width="1080" style="position:absolute;left:0;top:130px;overflow:visible"><path d="M-20 40 Q540 260 1100 40" fill="none" stroke="#fff" stroke-width="10"/>${['#FF5C8A', '#FFD43B', '#6A3BEF', '#22B35E', '#FF7A1A', '#2F6BE0', '#FF5C8A'].map((c, i) => { const x = 70 + 157 * i, y = 40 + 220 * (1 - ((x - 540) / 560) ** 2) * .5; return `<path d="M${x - 62} ${y} H${x + 62} L${x} ${y + 150} Z" fill="${c}"/>`; }).join('')}</svg>
  <img src="ic/balloon.svg" style="position:absolute;left:-40px;top:520px;width:400px"><img src="ic/balloon.svg" style="position:absolute;left:740px;top:440px;width:400px;filter:hue-rotate(215deg)"><img src="ic/${NETA}.svg" style="position:absolute;left:150px;top:660px;width:780px"><img src="ic/birthday-cake.svg" style="position:absolute;left:255px;top:1360px;width:570px"></div>`;
const foto = (f, nome = 'foto') => f.desenho(nome, FOTO);

/* As propagandas: [fundo, letra, desenho, o que diz, botão, a cor dele e a da letra dele]. */
const PROPAGANDAS = {
  premio: ['#FFE75E,#FF9416', '#9C0A2E', 'wrapped-gift', 'VOCÊ<br>GANHOU!', 'PEGAR AGORA', '#E0163F', '#fff'],
  virus: ['#FF6257,#B0001C', '#fff', 'microbe', 'CELULAR<br>COM VÍRUS!', 'LIMPAR JÁ', '#FFE45C', '#8E0B2B'],
  dinheiro: ['#4FE387,#07823D', '#fff', 'money-bag', 'DINHEIRO<br>FÁCIL!', 'CLIQUE AQUI', '#FFE45C', '#0A5C30'],
  antivirus: ['#5CBBFF,#0A48B8', '#fff', 'shield', 'ANTIVÍRUS<br>MILAGROSO!', 'BAIXE JÁ', '#FFE45C', '#0A3C95'],
};
/* Uma propaganda de 900 x 1040, com o xis no canto; quem a usa escolhe o tamanho pela escala. */
function propaganda(pai, tipo, css = {}) {
  const [fundo, letra, emoji, diz_, botao, corB, letraB] = PROPAGANDAS[tipo];
  const e = el(pai, 'peca', `<div style="font-size:${diz_.length > 20 ? 126 : 160}px;line-height:1.02;letter-spacing:-.02em;padding-top:66px">${diz_}</div><img src="ic/${emoji}.svg" style="position:absolute;left:275px;top:420px;width:350px"><b class="b" style="position:absolute;left:78px;right:78px;bottom:62px;height:164px;border-radius:82px;background:${corB};color:${letraB};font-size:88px;line-height:152px;box-shadow:0 14px 0 rgba(0,0,0,.22)">${botao}</b><i class="x" style="position:absolute;right:-38px;top:-38px;width:128px;height:128px;border-radius:50%;background:#fff;border:9px solid #59627A"><svg viewBox="0 0 100 100" width="110" style="display:block"><path d="M30 30 L70 70 M70 30 L30 70" stroke="#59627A" stroke-width="13" stroke-linecap="round"/></svg></i>`,
    { width: '900px', height: '1040px', borderRadius: '74px', background: `linear-gradient(160deg,${fundo})`, color: letra, textAlign: 'center', border: '12px solid rgba(255,255,255,.85)', boxShadow: '0 40px 100px rgba(0,0,0,.45)', ...css });
  const b = e.querySelector('.b'); e.x = e.querySelector('.x'); e.img = e.querySelector('img');
  e.pulsa = t => { b.style.transform = `scale(${1 + .05 * Math.sin(t * 9)})`; e.img.style.transform = `rotate(${7 * Math.sin(t * 6)}deg)`; };
  return e;
}
/* O pulo da propaganda: sobe e cai sem parar, e amassa quando bate no chão. Devolve [quanto subiu, a escala]. */
const pulo = (t, alto = 60, ritmo = 1.9) => { const k = Math.abs(Math.sin(Math.PI * t * ritmo / 2)); return [alto * k, 1 + .05 * (1 - k)]; };

/* O desenho do aplicativo culpado: uma lanterna. Os olhos só aparecem quando ele é descoberto. */
function culpado(pai, lado, classe = 'peca') {
  const e = el(pai, classe, '<img src="ic/flashlight.svg" style="position:absolute;left:15%;top:13%;width:72%"><img src="ic/eyes.svg" style="position:absolute;left:7%;top:50%;width:46%">', { width: lado + 'px', height: lado + 'px', borderRadius: lado * .27 + 'px', background: 'linear-gradient(145deg,#FF7FB2,#C2185B)', boxShadow: `0 ${lado * .07}px ${lado * .17}px rgba(0,0,0,.35)`, flex: 'none', position: classe === 'peca' ? '' : 'relative' });
  const olhos = e.lastElementChild; e.olha = k => { olhos.style.opacity = k; olhos.style.visibility = k <= .003 ? 'hidden' : 'visible'; olhos.style.transform = `scale(${mix(.3, 1, mola(k))})`; }; e.olha(0);
  return e;
}
/* O carimbo que cai em cima de alguma coisa, e o jeito de ele cair. */
const carimbo = (pai, texto, tam, cor = '#D6281E') => el(pai, 'peca', texto, { fontSize: tam + 'px', lineHeight: 1.1, color: cor, border: `${tam * .09}px solid ${cor}`, borderRadius: tam * .24 + 'px', padding: `${tam * .02}px ${tam * .3}px ${tam * .13}px`, background: '#fff', whiteSpace: 'nowrap', boxShadow: '0 26px 60px rgba(0,0,0,.4)' });
const cai = (t, em) => ({ s: mix(2.3, 1, sai(en(t, em, em + .2))), o: en(t, em, em + .07) });

/* Os três botões de baixo, em cada marca, da esquerda para a direita: x de cada um, e a altura deles na tela. */
const NA_BARRA = [227, 540, 847], ALTO_DA_BARRA = 2452;
const BARRA = {
  Motorola: ['<path d="M62 18 L24 46 L62 74 Z"/>', '<circle cx="46" cy="46" r="26"/>', '<rect x="22" y="22" width="48" height="48" rx="5"/>'],
  Samsung: ['<path d="M24 20V72M46 20V72M68 20V72"/>', '<rect x="20" y="20" width="52" height="52" rx="17" fill="none"/>', '<path d="M57 18 L30 46 L57 74" fill="none"/>'],
};
function barra(pai, marca) {
  pai.style.isolation = 'isolate';          // sem isso, a barra ficaria por cima da luz do holofote
  const e = el(pai, '', BARRA[marca].map((d, i) => `<svg viewBox="0 0 92 92" width="124" height="124" fill="#fff" stroke="#fff" stroke-width="8" stroke-linejoin="round" stroke-linecap="round" style="position:absolute;left:${NA_BARRA[i] - 62}px;top:14px">${d}</svg>`).join(''), { position: 'absolute', left: 0, top: ALTO_DA_BARRA - 84 + 'px', width: '1080px', height: '170px', background: 'rgba(10,16,32,.78)', zIndex: 5 });
  return e;
}
/* O lugar do botão i, para o holofote. */
const naBarra = (i, folga = 100) => [NA_BARRA[i] - folga, ALTO_DA_BARRA - 71, NA_BARRA[i] + folga, ALTO_DA_BARRA + 53];

/* Os aplicativos abertos, como o celular mostra: um cartão para cada um, com o desenho do dono em cima dele. */
const DONO = [540, 470];
function abertos(f) {
  const p = f.desenho('abertos', '', { height: '2520px', background: 'linear-gradient(165deg,#4A5F96,#1A2443)' });
  const cartao = (x, h) => el(p, '', h, { position: 'absolute', left: x + 'px', top: '640px', width: '740px', height: '1560px', borderRadius: '64px', overflow: 'hidden', boxShadow: '0 40px 90px rgba(0,0,0,.45)', background: '#E9ECF5' });
  cartao(-650, `<div style="transform:scale(.686);transform-origin:0 0">${FOTO}</div>`); const c = cartao(170, ''); c.style.background = 'linear-gradient(#59627A,#2A3144)'; const a = propaganda(c, 'premio'); lugar(a, 370, 440, { s: .74 });
  const outro = el(p, '', '<img src="ic/framed-picture.svg" style="width:150px">', { position: 'absolute', left: '-400px', top: '360px', width: '230px', height: '230px', borderRadius: '62px', background: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center' });
  p.dono = culpado(p, 250); lugar(p.dono, ...DONO); p.anuncio = a; p.outro = outro;
  return p;
}
/* A tela inicial desenhada: os aplicativos são só quadradinhos de cor, para nenhum de verdade aparecer. */
const CORES_DA_GRADE = ['#5B8DEF', '#22B35E', '#FFB020', '#8E63F5', '#FF7A59', '#14A5A2', '#E5508A', '#6C7A96', '#3FA7F0', '#F2683C', '#7BC043', '#A45BE0'];
const VAGA = [540, 1100];         // o lugar vazio da grade, onde o aplicativo culpado se instala
const GRADE = `<div style="position:relative;width:1080px;height:2520px;background:linear-gradient(165deg,#5476C4,#22356B)">${CORES_DA_GRADE.map((c, i) => i === 4 ? '' : `<i style="position:absolute;left:${100 + 320 * (i % 3)}px;top:${620 + 360 * Math.floor(i / 3)}px;width:240px;height:240px;border-radius:66px;background:linear-gradient(145deg,rgba(255,255,255,.35),rgba(255,255,255,0)),${c}"></i>`).join('')}</div>`;
/* As páginas do celular com a lista dos aplicativos: desenhadas, com riscos de cor no lugar dos nomes, para nenhum de verdade
 * aparecer. Cada uma diz onde fica o que se toca nela: [x1, y1, x2, y2]. */
const TOPO = (cor = '#2B3140') => `<div style="position:absolute;left:0;right:0;top:0;height:120px;padding:26px 64px;display:flex;justify-content:space-between;font-size:46px;font-weight:600;color:${cor}"><span>10:30</span><span>87%</span></div>`;
const pagina = (dentro, fundo = '#F1F0F4') => `<div style="position:relative;width:1080px;height:2520px;overflow:hidden;background:${fundo};color:${NOITE}">${TOPO()}${dentro}</div>`;
const quadradinho = (cor, lado = 124) => `<i style="flex:none;width:${lado}px;height:${lado}px;border-radius:${lado * .27}px;background:linear-gradient(145deg,rgba(255,255,255,.4),rgba(255,255,255,0)),${cor}"></i>`;
const linhaDeApp = (y, cor, larg, menor = 0) => `<div style="position:absolute;left:64px;top:${y}px;height:190px;display:flex;align-items:center;gap:50px">${quadradinho(cor)}<span style="display:grid;gap:24px">${linhaLisa(larg, 38)}${menor ? linhaLisa(menor, 26) : ''}</span></div>`;
const TODOS = [30, 1105, 1050, 1285], LINHA_ALTA = 200;
const paginaDeApps = f => f.desenho('apps', `<img src="${DO_VIDEO}telas/apps.png" style="display:block;width:1080px">${[0, 1].map(i => `<div style="position:absolute;left:72px;top:${764 + 199 * i}px;display:flex;align-items:center;gap:48px">${quadradinho(CORES_DA_GRADE[[0, 6][i]], 112)}<span style="display:grid;gap:22px">${linhaLisa([330, 420][i], 38)}${linhaLisa([170, 210][i], 26)}</span></div>`).join('')}`);
const LISTA = (de, ate) => [420, 300, 520, 380, 460, 340, 560, 400, 300, 0, 480, 360, 520, 300, 440, 380, 500, 320].map((l, i) => i < de || i >= ate ? '' : linhaDeApp(470 + LINHA_ALTA * i, CORES_DA_GRADE[(i * 5) % 12], l, 200)).join('');
/* A lista inteira, que sobe até o culpado: `p.sobe(px)`. Tirado ele, as linhas de baixo fecham o lugar: `p.tira(k)`. */
function listaDeApps(f) {
  const p = f.desenho('todos', pagina(`<div class="l" style="position:absolute;left:0;top:0;width:1080px">${LISTA(0, 9)}<div class="d" style="position:absolute;left:0;top:0;width:1080px">${LISTA(10, 18)}</div><div class="c" style="position:absolute;left:64px;top:${470 + LINHA_ALTA * 9}px;height:190px;display:flex;align-items:center;gap:50px;font-size:72px"><span>${CULPADO}</span></div></div><div style="position:absolute;left:0;top:0;width:1080px;height:430px;background:#F1F0F4">${TOPO()}<span style="position:absolute;left:60px;top:170px">${icone('volta', 84, '#44464E')}</span><b style="position:absolute;left:64px;top:280px;font-size:92px;font-weight:600">Todos os apps</b></div>`));
  const l = p.querySelector('.l'), c = p.querySelector('.c'), d = culpado(c, 124, 'icone'); c.insertBefore(d, c.firstChild); const d_ = p.querySelector('.d'); p.sobe = y => { l.style.transform = `translateY(${-y}px)`; }; p.tira = k => { c.style.opacity = 1 - sv(en(k, 0, .5)); d_.style.transform = `translateY(${-LINHA_ALTA * io(en(k, .4, 1))}px)`; };
  return p;
}
const BOTAO_TIRAR = [372, 990, 708, 1230], BOTAO_OK = [786, 1490, 990, 1640];
/* A página do aplicativo culpado, com os três botões, e a pergunta que aparece depois do toque. */
function paginaDoCulpado(f) {
  const p = f.desenho('dele', pagina(`<span style="position:absolute;left:60px;top:170px">${icone('volta', 84, '#44464E')}</span><div class="i" style="position:absolute;left:425px;top:480px"></div><div style="position:absolute;left:0;right:0;top:750px;text-align:center;font-size:84px">${CULPADO}</div>${[['abrir', 'Abrir'], ['lixeira', 'Desinstalar'], ['parar', 'Forçar parada']].map(([d, n], i) => `<div style="position:absolute;left:${30 + 342 * i}px;top:990px;width:336px;height:240px;border-radius:50px;background:#E2E6F3;display:grid;place-items:center;align-content:center;gap:18px;font-size:${i === 2 ? 46 : 56}px;color:#2F5DAA">${icone(d, 92)}<span style="white-space:nowrap">${n}</span></div>`).join('')}${[0, 1, 2, 3, 4].map(i => `<div style="position:absolute;left:64px;top:${1340 + 210 * i}px;display:grid;gap:24px">${linhaLisa([440, 380, 520, 300, 460][i], 38)}${linhaLisa([600, 420, 340, 520, 380][i], 26)}</div>`).join('')}<div class="veu" style="position:absolute;inset:0;background:rgba(10,16,32,.55)"></div><div class="perg" style="position:absolute;left:70px;top:1080px;width:940px;height:600px;border-radius:80px;background:#fff;box-shadow:0 40px 100px rgba(0,0,0,.4)"><div style="position:absolute;left:70px;top:60px;font-size:84px">${CULPADO}</div><div style="position:absolute;left:70px;top:190px;font-size:64px;font-weight:600;color:#3A4358">Desinstalar este app?</div><div style="position:absolute;left:350px;top:430px;font-size:72px;color:#2F5DAA">Cancelar</div><div style="position:absolute;left:762px;top:430px;font-size:72px;color:#2F5DAA">OK</div></div>`));
  culpado(p.querySelector('.i'), 230, 'icone').olha(1); const veu = p.querySelector('.veu'), perg = p.querySelector('.perg');
  p.pergunta = k => { veu.style.opacity = k; perg.style.opacity = Math.min(1, k * 1.6); perg.style.transform = `scale(${mix(.8, 1, mola(k))})`; [veu, perg].forEach(x => { x.style.visibility = k <= .003 ? 'hidden' : 'visible'; }); }; p.pergunta(0);
  return p;
}
/* A Play Store: a página da loja, o menu da conta e a página do Play Protect. */
const LOJINHA = lado => `<svg viewBox="0 0 100 100" width="${lado}" height="${lado}" style="display:block;flex:none"><path d="M16 8 L56 50 L16 92 Z" fill="#00B8F1"/><path d="M16 8 L70 36 L56 50 Z" fill="#00D977"/><path d="M16 92 L70 64 L56 50 Z" fill="#F43249"/><path d="M70 36 L92 50 L70 64 L56 50 Z" fill="#FFC900"/></svg>`;
const PERFIL = [960, 226], LINHA_PROTECT = [70, 910, 1010, 1090], BOTAO_VERIFICAR = [270, 1500, 810, 1670], ESCUDO = [540, 860];
const rostinho = (lado, foto_ = AVO) => `<i style="flex:none;width:${lado}px;height:${lado}px;border-radius:50%;background:#9FD6C9;display:flex;align-items:center;justify-content:center;overflow:hidden"><img src="ic/${foto_}.svg" style="width:${lado * .82}px"></i>`;
function paginaDaLoja(f) {
  const p = f.desenho('loja', pagina(`<div class="r">${[0, 1, 2, 3].map(n => `<div style="position:absolute;left:44px;top:${410 + 690 * n}px">${linhaLisa([520, 420, 600, 480][n], 48)}<div style="display:flex;gap:44px;margin-top:56px">${[0, 1, 2].map(i => `<span style="display:grid;gap:26px">${quadradinho(CORES_DA_GRADE[(n * 4 + i * 3 + 1) % 12], 330)}${linhaLisa([240, 280, 200][i], 34)}${linhaLisa(130, 26)}</span>`).join('')}</div></div>`).join('')}</div><div style="position:absolute;left:0;top:0;width:1080px;height:350px;background:#fff">${TOPO()}<div style="position:absolute;left:40px;top:150px;width:810px;height:152px;border-radius:76px;background:#E6E9F3;display:flex;align-items:center;gap:34px;padding:0 44px">${LOJINHA(82)}${linhaLisa(420, 36)}</div><span style="position:absolute;left:${PERFIL[0] - 76}px;top:${PERFIL[1] - 76}px">${rostinho(152)}</span></div>`, '#fff'));
  const r = p.querySelector('.r'); p.rola = y => { r.style.transform = `translateY(${-y}px)`; };
  return p;
}
const menuDaConta = f => f.desenho('menu', `<div style="position:absolute;inset:0;height:2520px;background:rgba(10,16,32,.5)"></div><div style="position:absolute;left:40px;top:150px;width:1000px;height:1560px;border-radius:80px;background:#fff;color:${NOITE};box-shadow:0 50px 120px rgba(0,0,0,.4)"><div style="position:absolute;left:60px;top:70px;display:flex;gap:44px;align-items:center">${rostinho(170)}<span style="display:grid;gap:28px">${linhaLisa(420, 42)}${linhaLisa(560, 30)}</span></div>${[0, 1, 2, 3, 4, 5].map(i => i === 2 ? `<div style="position:absolute;left:60px;top:${760}px;height:180px;display:flex;align-items:center;gap:52px;font-size:88px">${icone('escudo', 104, '#0F9A63')}<span>Play Protect</span></div>` : `<div style="position:absolute;left:66px;top:${380 + 190 * i}px;height:180px;display:flex;align-items:center;gap:60px"><i style="width:92px;height:92px;border-radius:50%;background:#D9DCE6"></i>${linhaLisa([560, 480, 0, 420, 600, 360][i], 40)}</div>`).join('')}</div>`);
/* A página do Play Protect. `p.procura(k, t)`: k é quanto da procura já andou, de 0 a 1. */
function paginaDoProtect(f) {
  const p = f.desenho('protect', pagina(`<span style="position:absolute;left:60px;top:170px">${icone('volta', 84, '#44464E')}</span><b style="position:absolute;left:190px;top:160px;font-size:86px;font-weight:600">Play Protect</b><svg viewBox="0 0 560 560" width="560" style="position:absolute;left:${ESCUDO[0] - 280}px;top:${ESCUDO[1] - 280}px;overflow:visible"><circle cx="280" cy="280" r="250" fill="#DDF3E7"/><circle class="arco" cx="280" cy="280" r="250" fill="none" stroke="#0F9A63" stroke-width="34" stroke-linecap="round" pathLength="1" transform="rotate(-90 280 280)"/></svg><span style="position:absolute;left:${ESCUDO[0] - 170}px;top:${ESCUDO[1] - 170}px">${icone('escudo', 340, '#0F9A63')}</span><div class="diz" style="position:absolute;left:0;right:0;top:1190px;text-align:center;font-size:84px"></div><div class="v" style="position:absolute;left:${BOTAO_VERIFICAR[0]}px;top:${BOTAO_VERIFICAR[1]}px;width:540px;height:170px;border-radius:85px;background:#0F9A63;color:#fff;font-size:88px;line-height:158px;text-align:center">Verificar</div><div style="position:absolute;left:64px;top:1800px;display:grid;gap:44px">${[620, 480, 560, 400].map(l => linhaLisa(l, 40)).join('')}</div>`, '#fff'));
  const arco = p.querySelector('.arco'), diz_ = p.querySelector('.diz'), v = p.querySelector('.v');
  p.procura = (k, t) => { arco.style.visibility = k <= .002 ? 'hidden' : 'visible'; arco.setAttribute('stroke-dasharray', `${k} 2`); const x = k <= .002 ? '' : k < 1 ? 'Verificando…' : 'Tudo certo!'; if (diz_.textContent !== x) diz_.textContent = x; v.style.opacity = k > .002 ? .35 : 1; }; p.procura(0, 0);
  return p;
}
/* A linha que se procura, como ela se chama no Samsung: o cartão com o nome no meio de linhas sem nada escrito. */
function noSamsung(pai, cabeca, desenho_, nome) {
  const e = el(pai, 'peca', '', { width: '760px', height: '560px' }), c = el(e, '', `<div style="font-size:64px;font-weight:700;margin-bottom:20px">${cabeca}</div>${[0, 1, 2].map(i => i === 1 ? `<div class="alvo" style="display:flex;align-items:center;gap:34px;height:150px;margin:8px -22px;padding:0 22px;border-radius:40px;background:${AMARELO}">${icone(desenho_, 92, '#2B3140')}<span style="font-size:96px">${nome}</span></div>` : `<div style="display:flex;gap:34px;align-items:center;height:104px"><i style="width:72px;height:72px;border-radius:50%;background:#D9DCE6"></i>${linhaLisa([400, 0, 480][i])}</div>`).join('')}`, { position: 'absolute', left: 0, top: '80px', width: '760px', height: '500px', borderRadius: '56px', background: '#F5F6FA', color: NOITE, boxShadow: '0 34px 80px rgba(0,0,0,.3)', padding: '40px 50px' });
  el(e, '', 'Samsung', { position: 'absolute', left: '50%', top: 0, transform: 'translateX(-50%)', fontSize: '84px', background: '#fff', color: NOITE, borderRadius: '30px', padding: '4px 38px 14px', boxShadow: '0 16px 36px rgba(0,0,0,.3)', whiteSpace: 'nowrap' }); e.alvo = c.querySelector('.alvo');
  return e;
}
/* O aviso, escrito, para o celular que não tem os três botões. */
const semBotoes = (e, texto, css = {}) => el(e, 'cartao', `<span style="display:grid;gap:6px;text-align:left"><small style="font-size:54px;font-weight:600;color:#4A5670">Seu celular não tem os botões?</small><span>${texto}</span></span>`, { fontSize: '74px', padding: '26px 52px 34px', borderRadius: '46px', ...css });

/* A capa no YouTube: a pergunta em letras enormes e o celular com a foto da neta tampada de propaganda. */
function capa(e) {
  Object.assign(e.style, { background: 'radial-gradient(circle at 72% 44%,#3E8BFF,#1547C8 46%,#071B5C)' });
  const f = new Fone(e); foto(f); f.camera({ x: 1450, y: 470, px: 540, py: 1090, l: 640, rx: 4, ry: -14, rz: 6 });
  [['virus', 1232, 196, .35, -12], ['dinheiro', 1716, 236, .35, 11], ['premio', 1450, 800, .52, -4]].forEach(([n, x, y, s, g]) => lugar(propaganda(e, n), x, y, { s, g }));
  lugar(desenho(e, 'prohibited', 430), 1450, 800);
  [['Propaganda', 84, 52, 158, '#fff'], ['pulando', 84, 238, 236, AMARELO], ['na tela?', 84, 506, 226, '#fff']].forEach(([w, a, b, tam, cor]) => el(e, '', w, { position: 'absolute', left: a + 'px', top: b + 'px', fontSize: tam + 'px', lineHeight: 1.06, letterSpacing: '-.02em', color: cor, textShadow: '0 12px 40px rgba(0,0,0,.55)', whiteSpace: 'nowrap', zIndex: 4 }));
  el(e, '', 'Tire em 4 passos', { position: 'absolute', left: '84px', top: '850px', fontSize: '98px', lineHeight: 1, background: '#12A56B', borderRadius: '40px', padding: '26px 52px 38px', whiteSpace: 'nowrap', boxShadow: '0 20px 50px rgba(0,0,0,.4)', zIndex: 4 });
}

function montar() {
  /* ---------- Abertura ---------- */
  cena('a1', 0, 'marinho', 'corte', 0, (e) => {
    const luz = el(e, 'peca', '', { width: '1500px', height: '1500px', borderRadius: '50%', background: 'radial-gradient(circle,rgba(255,170,60,.45),rgba(255,170,60,0) 62%)' }), f = new Fone(e); foto(f);
    const p = ['virus', 'premio', 'dinheiro'].map(n => propaganda(e, n)), q = [diz('a1', 'pulando') + .35, -9, diz('a1', 'tela') - .05];
    const w = titulo(e, [['Propaganda', -1, { tam: 176, bate: diz('a1', 'propaganda') + .1 }], ['|'], ['pulando', -1, { cor: AMARELO, tam: 236, bate: diz('a1', 'pulando') }], ['|'], ['na tela?', -1, { bate: diz('a1', 'tela') }]], 96, 90, 200, 1080);
    [q[0], q[2]].forEach(x => som(x, 'pop', .9)); som(diz('a1', 'pulando'), 'pop', .7);
    return t => {
      w.em(t); f.camera(camera(t, [[-.5, { x: 1500, y: 540, px: 540, py: 1240, l: 440, ry: -20, rx: 6, rz: 4 }], [F('a1').ate + .3, { l: 470, ry: -9, rx: 3, rz: 2 }]], sai)); lugar(luz, 1480, 500, { o: .8 + .2 * Math.sin(t * 5) });
      [[1330, 640, -9, .36], [1530, 470, 6, .54], [1720, 760, 10, .34]].forEach(([x, y, g, s], i) => { const n = salto(t, q[i], 1e9, .45), [sobe, amassa] = pulo(t + i * .37, 70 + 20 * i, 2 + .2 * i); p[i].pulsa(t); lugar(p[i], x, y - sobe, { s: s * n.s * amassa, o: n.o, g: g + 3 * Math.sin(t * 5 + i) }); });
    };
  });
  cena('a2', F('a2').de - .12, 'teal', 'chicote', .5, (e) => {
    const vo = desenho(e, AVO, 520), f = new Fone(e, { brilho: false }); foto(f); const p = propaganda(f.tela, 'premio'), bate = diz('a2', 'anuncio') - .1, some = bate + .3;
    const linda = el(e, 'peca', 'Que linda!', { background: '#fff', color: NOITE, borderRadius: '70px', padding: '14px 60px 30px', fontSize: '124px', whiteSpace: 'nowrap', boxShadow: '0 26px 60px rgba(0,0,0,.28)' }), cade = el(e, 'peca', 'Cadê a foto?', { background: AMARELO, color: NOITE, borderRadius: '70px', padding: '14px 60px 30px', fontSize: '124px', whiteSpace: 'nowrap', boxShadow: '0 26px 60px rgba(0,0,0,.28)' });
    som(diz('a2', 'foto') - .05, 'sino', .6); som(bate, 'apaga', 1); som(some, 'pop', .9);
    return (t, c) => {
      const susto = t > bate ? Math.exp(-2.6 * (t - bate)) : 0; f.camera(camera(t, [[c.de - .3, { x: 1370, y: 520, px: 540, py: 1130, l: 560, ry: -16 }], [bate, { l: 640, ry: -5 }], [bate + .12, { l: 610 }], [F('a2').ate + .5, { l: 650 }]]));
      lugar(vo, 470, 610 - 70 * susto + 5 * Math.sin(t * 2.2), { s: 1 + .1 * susto, g: -4 + 9 * susto * Math.sin(t * 38) }); p.pulsa(t); const k = en(t, bate, bate + .24); lugar(p, 540, mix(500, 1130, sai(k)) - pulo(Math.max(0, t - bate - .24), 46)[0], { s: mix(1.7, 1.06, sai(k)), o: Math.min(1, k * 5), g: 5 * Math.sin(t * 5) });
      const a = salto(t, diz('a2', 'foto') - .05, bate, .45), b = salto(t, some, 1e9, .45); lugar(linda, 540, 210, { s: a.s, o: a.o, g: -3 }); lugar(cade, 540, 210, { s: b.s, o: b.o, g: 3 + 2 * Math.sin(t * 9) });
    };
  });
  cena('a3', F('a3').de - .1, 'amarelo', 'circulo', .5, (e) => {
    const w = titulo(e, [['Calma,', diz('a3', 'calma') - .1], ['|'], ['isso', diz('a3', 'isso') - .06, { tam: 176 }], ['tem', diz('a3', 'isso') + .06, { tam: 176 }], ['|'], ['jeito!', diz('a3', 'isso') + .1, { cor: TERRA, tam: 270, bate: diz('a3', 'jeito') }]], 120, 110, 250, 1000, { color: NOITE });
    const f = new Fone(e); foto(f); const p = ['virus', 'premio', 'dinheiro'].map(n => propaganda(e, n)), vas = desenho(e, 'broom', 620), v0 = diz('a3', 'isso') - .15, brilha = [0, 1, 2].map(() => desenho(e, 'sparkles', 200)); som(v0, 'risca', 1); som(v0 + .12, 'sopro', .8); som(v0 + .75, 'sino', 1);
    return t => {
      w.em(t); f.camera({ x: 1450, y: 540, px: 540, py: 1190, l: 480, ry: -8, rz: 2 }); const k = io(en(t, v0, v0 + .8)), x = mix(960, 1980, k);
      // a vassoura passa e leva as propagandas com ela
      [[1300, 330, -8], [1480, 560, 6], [1610, 300, 10]].forEach(([px, py, g], i) => { const d = Math.max(0, x - 40 - px) / 260, sai_ = Math.min(1, d); p[i].pulsa(t); lugar(p[i], px + 760 * sai_ * sai_, py - 420 * sai_ * sai_, { s: [.34, .44, .32][i], g: g + 220 * sai_ * sai_, o: 1 - sv(en(sai_, .7, 1)) }); });
      const s = salto(t, F('a3').de - .2, 1e9, .5); lugar(vas, mix(1080, 1900, k), 560 + 60 * Math.sin(k * Math.PI * 5), { s: s.s, o: s.o * (1 - sv(en(k, .9, 1))), g: mix(-30, 16, k) });
      brilha.forEach((b, i) => { const z = salto(t, v0 + .72 + .07 * i, 1e9, .35); lugar(b, [1200, 1720, 1190][i], [250, 420, 720][i], { s: z.s * (1 + .15 * Math.sin(t * 8 + i)), o: z.o }); });
    };
  }, { cx: 470, cy: 660 });
  cena('a4', F('a4').de - .12, 'marinho', 'sobe', .5, (e) => {
    // os quatro passos, cada um com o desenho dele
    const x = [285, 735, 1185, 1635], q = [diz('a4', 'sao'), diz('a4', 'quatro'), diz('a4', 'quatro') + .26, diz('a4', 'passos') + .08].map(v => v - .04), bem = diz('a4', 'bem') - .1;
    const c = x.map((_, i) => el(e, 'peca', `<b style="position:absolute;left:0;right:0;top:22px;font-size:190px;line-height:1;text-align:center">${i + 1}</b><img src="ic/${['raised-hand-medium-light-skin-tone', 'magnifying-glass-tilted-left', 'wastebasket', 'shield'][i]}.svg" style="position:absolute;left:90px;top:236px;width:210px">`, { width: '390px', height: '490px', borderRadius: '56px', background: `linear-gradient(160deg,${COR[PASSOS[i]][0]},${COR[PASSOS[i]][1]})`, border: '6px solid rgba(255,255,255,.28)', boxShadow: '0 26px 60px rgba(0,0,0,.38)' }));
    const tart = desenho(e, 'turtle', 250); q.forEach((v, i) => som(v, 'tom' + (i + 1), 1));
    return t => {
      c.forEach((b, i) => { const s = salto(t, q[i], 1e9, .45), k = en(t, bem, F('a4').ate + .9), perto = Math.exp(-(((mix(120, 1800, k) - x[i]) / 190) ** 2)) * sv(en(t, bem, bem + .3)); lugar(b, x[i], 330 - 22 * perto, { s: s.s * (1 + .05 * perto), o: s.o }); });
      const s = salto(t, bem), k = en(t, bem, F('a4').ate + .9); lugar(tart, mix(120, 1800, k), 745 + 6 * Math.sin(t * 9), { s: s.s, o: s.o, g: 3 * Math.sin(t * 9), extra: 'scaleX(-1)' });
    };
  });

  /* ---------- Passo 1: não tocar, e sair pelo botão do meio ---------- */
  cena('b1', F('b1').de - .2, 'azul', 'circulo', .5, (e) => {
    const f = new Fone(e); foto(f); const p = propaganda(f.tela, 'premio'), m = new Mao(e), n = diz('b1', 'um') + .8, na = diz('b1', 'nao') - .1, para = desenho(e, 'raised-hand-medium-light-skin-tone', 330);
    const w = titulo(e, [['Não', na, { tam: 200 }], ['|'], ['toque!', na + .12, { cor: AMARELO, tam: 220, bate: diz('b1', 'toque') }]], 1110, 350, 210, 780); som(n, 'sopro', .5); som(na, 'apaga', .9); som(diz('b1', 'toque'), 'pop', .8);
    return t => {
      f.camera(camera(t, [[n - .1, { x: 640, y: 1900, px: 540, py: 1130, l: 600 }], [n + .5, { y: 520, ry: 8 }], [F('b1').ate + .7, { l: 630, ry: 3 }]])); p.pulsa(t); lugar(p, 540, 1130 - pulo(t, 40)[0], { s: 1.06, g: 3 * Math.sin(t * 5) });
      // o dedo vai chegando, leva o susto e volta
      const vai = io(en(t, n + .1, na + .05)), volta = sai(en(t, na + .12, na + .6)), [gx, gy] = f.ponto(690, 1550); m.por(mix(gx + 420, gx + 90, vai) + 760 * volta, mix(gy + 300, gy + 60, vai) + 260 * volta, { o: sv(en(t, n + .1, n + .4)) * (1 - sv(en(volta, .5, .9))), tam: 330 });
      const s = salto(t, na, 1e9, .4); lugar(para, 1470, 196, { s: s.s * (1 + .04 * Math.sin(t * 8)), o: s.o, g: 6 * Math.sin(t * 7) }); w.em(t);
    };
  });
  cena('b2', F('b2').de - .12, 'azul', 'chicote', .5, (e) => {
    const pr = propaganda(e, 'premio'), vi = propaganda(e, 'virus'), cara = desenho(e, 'lying-face', 330), q = [F('b2').de - .02, diz('b2', 'celular') - .25], me = diz('b2', 'mentira') - .08, car = [0, 1].map(() => carimbo(e, 'MENTIRA!', 150)); q.forEach(x => som(x, 'pop', 1)); [me, me + .22].forEach(x => som(x, 'apaga', 1));
    return t => {
      [[pr, 500], [vi, 1420]].forEach(([a, x], i) => { const s = salto(t, q[i], 1e9, .5), falso = sv(en(t, me + .22 * i, me + .22 * i + .2)), [sobe, amassa] = pulo(t + i * .4, 36 * (1 - falso)); a.pulsa(t); a.style.filter = `grayscale(${falso}) brightness(${mix(1, .72, falso)})`; lugar(a, i ? x : mix(960, x, io(en(t, q[1] - .2, q[1] + .35))), 552 - sobe, { s: .64 * s.s * amassa, o: s.o, g: [-3, 3][i] + 2 * Math.sin(t * 5 + i) * (1 - falso) }); const c = cai(t, me + .22 * i); lugar(car[i], x, 590, { s: c.s, o: c.o, g: [-11, 9][i] }); });
      const z = salto(t, me + .1, 1e9, .5); lugar(cara, 960, 300, { s: z.s, o: z.o, g: 5 * Math.sin(t * 6) });
    };
  });
  cena('b3', F('b3').de - .12, 'azul', 'sobe', .5, (e) => {
    const f = new Fone(e, { brilho: false }); foto(f); const p = ['premio', 'virus', 'dinheiro', 'antivirus'].map(n => propaganda(f.tela, n)), m = new Mao(e), xis = diz('b3', 'xis') - .12, tq = disse('b3', 'xis') + .12, mais = [tq + .18, tq + .55, tq + .92], cara = desenho(e, 'lying-face', 360), men = diz('b3', 'mentira') - .1;
    const w = titulo(e, [['Nem no', diz('b3', 'nem') - .06, { tam: 170 }], ['|'], ['X!', xis, { cor: AMARELO, tam: 330 }]], 1160, 70, 200, 700), w2 = titulo(e, [['O X também', diz('b3', 'ele') - .06], ['|'], ['mente!', diz('b3', 'tambem') + .1, { cor: AMARELO, tam: 200, bate: men }]], 1130, 480, 116, 770);
    som(xis, 'pop', .8); som(tq, 'toc', 1.1); mais.forEach((x, i) => som(x, 'pop', .8 + .1 * i)); som(diz('b3', 'ele') - .06, 'pop', .7);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 620, y: 520, px: 540, py: 1100, l: 640, ry: 8 }], [xis - .15, { ry: 3 }], [xis + .4, { x: 640, y: 470, px: 760, py: 760, l: 1040, ry: 0 }], [tq + .15, { l: 1060 }], [tq + .75, { x: 730, y: 520, px: 540, py: 1130, l: 610 }], [F('b3').ate + 1, { l: 630 }]]));
      const [ , amassa] = pulo(t, 0); p[0].pulsa(t); lugar(p[0], 540, 1130, { s: 1.02 * amassa, g: 0 }); p[0].x.style.boxShadow = `0 0 0 ${10 + 26 * (.5 + .5 * Math.sin(t * 8))}px rgba(255,212,59,${.85 * sv(en(t, xis, xis + .2)) * (1 - sv(en(t, tq + .1, tq + .3)))})`;
      [[350, 960, -9], [770, 1420, 9], [400, 1690, -5]].forEach(([x, y, g], i) => { const s = salto(t, mais[i], 1e9, .4), n = p[i + 1]; n.pulsa(t); lugar(n, x, y - pulo(t + i * .3, 34)[0], { s: .82 * s.s, o: s.o, g: g + 3 * Math.sin(t * 6 + i) }); });
      const [gx, gy] = f.ponto(540 + 1.02 * 424, 1130 - 1.02 * 494); dedoToca(m, [gx, gy], t, tq, tq + .3, { tam: 320 }); w.em(t, diz('b3', 'ele') - .2); w2.em(t); const z = salto(t, diz('b3', 'ele') - .1, 1e9, .5); lugar(cara, 1500, 260, { s: z.s, o: z.o, g: 5 * Math.sin(t * 6) });
    };
  });
  cena('b4', F('b4').de - .12, 'azul', 'chicote', .5, (e) => {
    const f = new Fone(e); f.camada('home'); const tampa = foto(f), escuro = el(f.tela, '', '', { position: 'absolute', inset: 0, background: 'rgba(10,16,32,.35)' }), p = propaganda(f.tela, 'premio'); barra(f.tela, 'Motorola'); const luz = new Holofote(f, { escuro: .62, borda: 11 }), m = new Mao(e), bo = diz('b4', 'botao') - .2, tq = diz('b4', 'tela') + .12, ab = tq + .2;
    const nome = etiqueta(e, 'Botão do meio', 132, { background: AMARELO }), av = semBotoes(e, 'Arraste de baixo para cima'), ufa = titulo(e, [['Pronto,', ab + .3, { tam: 170 }], ['|'], ['saiu!', ab + .4, { cor: AMARELO, tam: 260 }]], 1060, 110, 200, 780); som(bo + .1, 'pop', .8); som(tq, 'toc', 1.1); som(ab, 'desce', .7); som(ab + .3, 'sino', 1);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 960, y: 520, px: 540, py: 1130, l: 600, ry: 12 }], [diz('b4', 'saia'), { ry: 4 }], [bo + .75, { x: 960, y: 560, py: 2300, l: 1300, ry: 0 }], [tq + .1, { l: 1340 }], [ab + .7, { x: 620, y: 520, py: 1260, l: 520 }], [ab + 3, { l: 540 }]]));
      const s = io(en(t, ab, ab + .4)), some = sv(en(s, .2, .9)); [tampa, escuro].forEach(x => { x.style.opacity = 1 - some; }); p.pulsa(t); lugar(p, 540, mix(1130 - pulo(t, 40)[0] * (1 - s), 2380, s), { s: mix(1.06, .08, s), o: 1 - sv(en(s, .75, 1)), g: 3 * Math.sin(t * 5) });
      luz.por(...naBarra(1), 80, Math.min(sv(en(t, bo + .35, bo + .7)), 1 - sv(en(t, ab, ab + .2))), .5 + .5 * Math.sin(t * 6)); dedoToca(m, f.ponto(NA_BARRA[1] + 10, ALTO_DA_BARRA - 8), t, tq, ab + .05, { tam: 330, lado: true });
      const n = salto(t, bo + .5, tq - .05, .45), a = salto(t, ab + .3, 1e9, .4); lugar(nome, 960, 330, { s: n.s, o: n.o, g: -2 }); ufa.em(t); lugar(av, 1400, 730, { s: a.s * .88, o: a.o });
    };
  });

  /* ---------- Passo 2: o dono da propaganda ---------- */
  cena('c1', F('c1').de - .2, 'verde', 'circulo', .5, (e) => {
    // a tartaruga detetive segue as pegadas
    const tart = desenho(e, 'turtle', 560), chapeu = desenho(e, 'top-hat', 250), lupa = desenho(e, 'magnifying-glass-tilted-left', 330), n = diz('c1', 'dois') + .95, cu = diz('c1', 'culpado') - .12;
    const w = titulo(e, [['Quem é o', n + .1, { tam: 160 }], ['|'], ['culpado?', cu, { cor: AMARELO, tam: 180 }]], 1050, 150, 170, 850), pe = [0, 1, 2, 3].map(i => desenho(e, 'footprints', 130, { filter: 'brightness(0) invert(1)' })), vulto = culpado(e, 300);
    som(n - .15, 'sopro', .5); pe.forEach((_, i) => som(n + .15 + .2 * i, 'pegada', .8)); som(cu, 'pop', 1); vulto.style.filter = 'brightness(0) opacity(.5)'; const duvida = el(e, 'peca', '?', { fontSize: '250px', lineHeight: 1, color: AMARELO });
    return t => {
      const k = io(en(t, n - .15, n + .5)), x = mix(-760, 400, k), b = 8 * Math.abs(Math.sin(t * 5)); lugar(tart, x, 600 - b, { g: 2 * Math.sin(t * 5), extra: 'scaleX(-1)' }); lugar(chapeu, x + 168, 396 - b, { g: 9 + 2 * Math.sin(t * 5) }); lugar(lupa, x + 370, 600 - b + 10 * Math.sin(t * 3), { g: 10 * Math.sin(t * 2.4) });
      pe.forEach((p, i) => { const s = salto(t, n + .15 + .2 * i, 1e9, .35); lugar(p, 960 + 135 * i, 770 + (i % 2 ? -36 : 36), { s: s.s, o: s.o * .85, g: 90 }); }); w.em(t); const s = salto(t, cu, 1e9, .45); lugar(vulto, 1640, 700, { s: s.s, o: s.o, g: 3 * Math.sin(t * 4) }); lugar(duvida, 1640, 690, { s: s.s * (1 + .06 * Math.sin(t * 7)), o: s.o });
    };
  });
  cena('c2', F('c2').de - .12, 'teal', 'chicote', .5, (e) => {
    // o aplicativo vira um carro, e a propaganda pede carona
    el(e, 'peca', '', { top: '716px', width: '1920px', height: '400px', background: '#2B3346' }); const faixas = [0, 1, 2, 3, 4, 5, 6].map(i => el(e, 'peca', '', { width: '170px', height: '18px', borderRadius: '9px', background: '#FFD43B' }));
    const f = new Fone(e); f.desenho('grade', GRADE); const roda = [0, 1].map(() => el(e, 'peca', '<i style="position:absolute;left:34px;top:34px;width:44px;height:44px;border-radius:50%;background:#C9D2E2"></i><i style="position:absolute;left:50px;top:8px;width:12px;height:96px;background:#8390A8"></i>', { width: '112px', height: '112px', borderRadius: '50%', background: '#141A28', border: '6px solid #4A5670' }));
    const carro = culpado(e, 330), p = propaganda(e, 'premio'), dedao = desenho(e, 'thumbs-up', 210), nome = etiqueta(e, 'Aplicativo', 92), veio = etiqueta(e, 'Você baixou!', 86, { background: AMARELO });
    const pe = diz('c2', 'pega'), ca = diz('c2', 'carona') + .1, ap = diz('c2', 'aplicativo') - .1, vai = ap + .75, ba = diz('c2', 'baixou') + .25; som(pe - .5, 'arrasta', .9); som(ca, 'sobe', .8); som(ca + .42, 'pop', 1); som(ap, 'pop', .8); som(vai, 'arrasta', .9); som(ba, 'toc', 1); som(ba + .1, 'pop', .9);
    return (t, c) => {
      f.camera({ x: 1590, y: 500, px: 540, py: 1180, l: 380, ry: -10 }); const chega = sai(en(t, pe - .55, ca - .1)), anda = Math.pow(en(t, vai, ba), 2), x = mix(mix(-260, 760, chega), 1590, anda), entra = sv(en(t, ba - .12, ba + .12)), y = 556 + 3 * Math.sin(t * 22) * (chega < 1 || anda > 0 ? 1 : .4), gira = x * 1.1, [vx, vy] = f.ponto(...VAGA);
      faixas.forEach((d, i) => lugar(d, ((i * 320 - x * .5) % 2240 + 2240) % 2240 - 100, 838)); roda.forEach((r, i) => lugar(r, x + [-92, 92][i], 746, { g: gira, o: 1 - entra, s: 1 - .5 * entra })); lugar(carro, mix(x, vx, entra), mix(y, vy, entra), { s: mix(1, .256, entra) });
      const pula = en(t, ca, ca + .42), px = mix(1090, x, sv(pula)), py = mix(560, 258, sv(pula)) - 170 * Math.sin(Math.PI * pula) + (pula >= 1 ? y - 556 : -pulo(t, 26)[0]); p.pulsa(t); lugar(p, mix(px, vx, entra), mix(py, vy, entra), { s: mix(.26, .1, entra), o: 1 - entra, g: pula >= 1 ? 3 * Math.sin(t * 14) * (anda > 0 ? 1 : .3) : 4 * Math.sin(t * 5) }); carro.olha(0);
      const d = salto(t, c.de + .1, ca - .02, .4); lugar(dedao, 1090 - 190, 610, { s: d.s, o: d.o, g: -78 + 9 * Math.sin(t * 9) }); const s = salto(t, ap, ba - .1), z = salto(t, diz('c2', 'voce') - .1); lugar(nome, x - 444, 440, { s: s.s, o: s.o, g: -3 }); lugar(veio, 1560, 120, { s: z.s, o: z.o, g: -3 });
    };
  });
  cena('c3', F('c3').de - .12, 'verde', 'sobe', .5, (e) => {
    const f = new Fone(e), ab = abertos(f); f.t.abertos.style.zIndex = 1; const tampa = foto(f), p = propaganda(f.tela, 'premio'); barra(f.tela, 'Samsung'); const luz = new Holofote(f, { escuro: .62, borda: 11 }), m = new Mao(e), nov = diz('c3', 'aparecer') + .05, to = diz('c3', 'toque') - .15, ri = diz('c3', 'tres') - .1, tq = F('c3').ate + .1, ab2 = tq + .2; tampa.style.zIndex = 2; p.style.zIndex = 3;
    const marca = etiqueta(e, 'Samsung', 96), nome = etiqueta(e, 'Três risquinhos', 132, { background: AMARELO }), w = titulo(e, [['Apareceu', diz('c3', 'quando') + .1, { tam: 130 }], ['|'], ['de novo?', nov, { cor: AMARELO, tam: 158, bate: diz('c3', 'novo') }]], 1110, 330, 150, 780); som(nov, 'apaga', .9); som(ri, 'pop', .9); som(tq, 'toc', 1.1); som(ab2, 'abre', 1);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 660, y: 520, px: 540, py: 1130, l: 600, ry: 10 }], [to, { l: 620, ry: 4 }], [to + .85, { x: 1130, y: 600, px: 440, py: 2350, l: 1300, ry: 0 }], [tq + .1, { l: 1340 }], [ab2 + .7, { x: 960, y: 560, px: 540, py: 1240, l: 620 }], [ab2 + 3, { l: 640 }]]));
      const k = en(t, nov, nov + .24), s = io(en(t, ab2, ab2 + .45)), some = sv(en(s, .3, .9)); tampa.style.opacity = 1 - some; tampa.style.transformOrigin = '540px 1500px'; tampa.style.transform = `scale(${mix(1, .69, s)})`; p.pulsa(t); lugar(p, 540, mix(mix(500, 1130, sai(k)) - pulo(Math.max(0, t - nov - .24), 40)[0] * (1 - s), 1080, s), { s: mix(mix(1.7, 1.06, sai(k)), .74, s), o: Math.min(1, k * 5) * (1 - some), g: 3 * Math.sin(t * 5) * (1 - s) }); ab.style.opacity = 1; ab.anuncio.pulsa(t);
      luz.por(...naBarra(0), 80, Math.min(sv(en(t, ri, ri + .3)), 1 - sv(en(t, ab2, ab2 + .2))), .5 + .5 * Math.sin(t * 6)); dedoToca(m, f.ponto(NA_BARRA[0] + 10, ALTO_DA_BARRA - 8), t, tq, ab2 + .02, { de: diz('c3', 'embaixo'), tam: 330, lado: true });
      w.em(t, to); const a = salto(t, to + .55, tq + .05, .4), n = salto(t, ri, tq + .05, .45); lugar(marca, 960, 130, { s: a.s, o: a.o }); lugar(nome, 960, 330, { s: n.s, o: n.o, g: -2 });
    };
  });
  cena('c4', F('c4').de - .12, 'verde', 'chicote', .5, (e) => {
    const f = new Fone(e); const p = propaganda((foto(f), f.tela), 'premio'); barra(f.tela, 'Motorola'); const luz = new Holofote(f, { escuro: .62, borda: 11 }), m = new Mao(e), qu = diz('c4', 'um') - .12, tq = F('c4').ate + .1, marca = etiqueta(e, 'Motorola', 96), nome = etiqueta(e, 'Quadradinho', 132, { background: AMARELO }), av = semBotoes(e, 'Arraste de baixo e segure');
    som(F('c4').de + .02, 'pop', .7); som(qu, 'pop', .9); som(tq, 'toc', 1.1);
    return (t, c) => {
      p.pulsa(t); lugar(p, 540, 1130 - pulo(t, 40)[0], { s: 1.06, g: 3 * Math.sin(t * 5) }); f.camera(camera(t, [[c.de - .3, { x: 790, y: 446, px: 640, py: 2350, l: 1160 }], [F('c4').ate + 1.2, { l: 1220 }]], sv));
      luz.por(...naBarra(2), 80, sv(en(t, qu, qu + .3)), .5 + .5 * Math.sin(t * 6)); dedoToca(m, f.ponto(NA_BARRA[2] + 10, ALTO_DA_BARRA - 8), t, tq, tq + 3, { tam: 330, lado: true });
      const a = salto(t, c.de + .15, 1e9, .4), n = salto(t, qu, 1e9, .45), s = salto(t, F('c4').de + .5, 1e9, .45); lugar(marca, 1016, 90, { s: a.s, o: a.o }); lugar(nome, 1016, 262, { s: n.s, o: n.o, g: 2 }); lugar(av, 900, 790, { s: s.s * .9, o: s.o });
    };
  });
  cena('c5', F('c5').de - .12, 'verde', 'perto', .5, (e) => {
    const f = new Fone(e), ab = abertos(f), lupa = desenho(e, 'magnifying-glass-tilted-left', 640), de = diz('c5', 'desenho') - .15, pr = diz('c5', 'propaganda') - .1, cu = diz('c5', 'culpado') - .12, car = carimbo(e, 'CULPADO!', 190), sirene = [0, 1].map(() => desenho(e, 'police-car-light', 260)), aro = el(f.por_cima, '', '', { position: 'absolute', borderRadius: '90px', border: `14px solid ${AMARELO}` });
    som(de, 'sopro', .7); som(de + .5, 'sino', .7); som(cu, 'apaga', 1.1); som(cu + .25, 'pop', .8);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 960, y: 560, px: 540, py: 1180, l: 620 }], [de, { l: 640 }], [de + .7, { x: 960, y: 330, px: DONO[0], py: DONO[1], l: 1240 }], [pr - .35, { l: 1260 }], [pr + .35, { y: 212, l: 1060 }], [cu - .1, { l: 1080 }], [cu + .5, { y: 300, l: 1240 }], [F('c5').ate + 1.4, { l: 1300 }]])); ab.anuncio.pulsa(t); const g = sv(en(t, cu, cu + .15)), treme = Math.exp(-5 * Math.max(0, t - cu)) * (t > cu ? 1 : 0); lugar(ab.dono, DONO[0], DONO[1], { s: 1 + .05 * Math.sin(t * 6), g: 10 * treme * Math.sin(t * 60) }); ab.dono.olha(g);
      const k = sv(en(t, de + .45, de + .75)), f2 = 12 * (.5 + .5 * Math.sin(t * 6)); Object.assign(aro.style, { left: DONO[0] - 160 - f2 + 'px', top: DONO[1] - 160 - f2 + 'px', width: 320 + 2 * f2 + 'px', height: 320 + 2 * f2 + 'px', opacity: k });
      const v = io(en(t, de - .1, de + .6)), sai_ = sv(en(t, de + 1, de + 1.35)), [lx, ly] = f.ponto(...DONO); lugar(lupa, mix(2200, lx + 88, v) + 14 * Math.sin(t * 3), mix(1000, ly + 92, v) + 10 * Math.cos(t * 2.6), { o: 1 - sai_, s: 1 + .2 * sai_ });
      const x = cai(t, cu); lugar(car, 960, 680, { s: x.s, o: x.o, g: -6 }); sirene.forEach((s, i) => { const z = salto(t, cu + .2 + .08 * i, 1e9, .4), luz = Math.sin(t * 9 + i * Math.PI) > 0; s.style.filter = `brightness(${luz ? 1.25 : .7})`; lugar(s, [390, 1530][i], 470, { s: z.s, o: z.o }); });
    };
  }, { cx: 960, cy: 560 });
  cena('c6', F('c6').de - .12, 'verde', 'chicote', .5, (e) => {
    // os suspeitos na parede da delegacia
    el(e, 'peca', [0, 1, 2, 3, 4].map(i => `<i style="position:absolute;left:0;right:0;top:${40 + 130 * i}px;height:8px;background:rgba(16,34,63,.16)"></i>`).join(''), { top: '200px', width: '1920px', height: '660px', background: '#EDE6D3' }); el(e, 'peca', '', { top: '824px', width: '1920px', height: '300px', background: '#B98A57' });
    const acende = diz('c6', 'pense') - .1, ul = diz('c6', 'ultimo') + .25, q = [diz('c6', 'lanterna') - .2, diz('c6', 'joguinho') - .15], x = [300, 740, 1180, 1620], nomes = ['Lanterna', 'Joguinho', 'Limpador', 'Figurinhas'], quem = [null, 'video-game', 'broom', 'zany-face'];
    const s4 = nomes.map((n, i) => { const g = el(e, 'peca', '<i style="position:absolute;left:78px;bottom:0;width:26px;height:96px;background:#3A4358;border-radius:0 0 13px 13px"></i><i style="position:absolute;right:78px;bottom:0;width:26px;height:96px;background:#3A4358;border-radius:0 0 13px 13px"></i>', { width: '290px', height: '380px' }); const a = quem[i] ? aplicativo(g, 290, d => img(d, `ic/${quem[i]}.svg`, { width: '205px' })) : culpado(g, 290); a.style.top = 0; return { g, a, placa: etiqueta(e, n, 70), duv: el(e, 'peca', '?', { fontSize: '230px', lineHeight: 1, color: '#fff' }) }; });
    const w = titulo(e, [['O último que', acende + .05, { tam: 96 }], ['você baixou', diz('c6', 'ultimo') - .1, { cor: AMARELO, tam: 96, bate: diz('c6', 'baixou') }]], 590, 46, 96, 1310); const w0 = titulo(e, [['Não sabe', F('c6').de - .05, { tam: 104 }], ['quem foi?', F('c6').de + .05, { cor: AMARELO, tam: 104, bate: diz('c6', 'saber') }]], 590, 40, 104, 1310); som(F('c6').de + .05, 'pegada', .8); som(acende, 'acende', 1); q.forEach(v => som(v, 'pop', 1)); [0, 1, 2, 3].forEach(i => som(ul + .3 * i, 'pegada', .6));
    return (t, c) => {
      const luz = sv(en(t, acende, acende + .2)); w0.em(t, acende - .12); w.em(t);
      s4.forEach(({ g, a, placa, duv }, i) => {
        const s = salto(t, c.de + .02 + .07 * i, 1e9, .45), meu = i < 2 ? aparece(t, q[i], i ? 1e9 : q[1], .15, .2) : 0, outro = Math.max(aparece(t, q[0], q[1], .15, .2), sv(en(t, q[1], q[1] + .15))), onda = Math.sin(Math.PI * en(t, ul + .3 * i, ul + .3 * i + .35)), pula_ = Math.max(.6 * onda, i < 2 && t > q[i] ? Math.abs(Math.sin((t - q[i]) * 6)) * Math.exp(-1.4 * (t - q[i])) : 0);
        lugar(g, x[i], 624 - 80 * pula_, { s: s.s * (1 + .12 * meu), o: s.o, g: 1.5 * Math.sin(t * 3 + i) }); a.style.filter = `brightness(${mix(0, mix(1, .5, outro * (1 - meu)), luz)})`; const d = salto(t, F('c6').de + .1 + .1 * i, acende, .4), n = salto(t, acende + .1 + .06 * i); lugar(duv, x[i], 560, { s: d.s, o: d.o }); lugar(placa, x[i], 842, { s: n.s * (1 + .08 * meu), o: n.o * mix(1, .62, outro * (1 - meu)) });
      });
    };
  });

  /* ---------- Passo 3: tirar o culpado ---------- */
  cena('d1', F('d1').de - .2, 'roxo', 'circulo', .5, (e) => {
    // a chinelada da avó
    const vo = desenho(e, AVO, 470), f = new Fone(e); f.desenho('grade', GRADE); const c = culpado(e, 330), ch = desenho(e, 'thong-sandal', 300), pof = desenho(e, 'collision', 380), n = diz('d1', 'tres') + .9, joga = diz('d1', 'tire') + .1, bate = diz('d1', 'culpado') + .02, w = titulo(e, [['Fora!', bate + .12, { cor: AMARELO }]], 1300, 500, 220, 600);
    som(n - .1, 'sopro', .5); som(joga, 'arrasta', .8); som(bate, 'apaga', 1.2); som(bate + .12, 'pop', .8);
    return t => {
      f.camera(camera(t, [[n - .15, { x: 1060, y: 1900, px: 540, py: 1230, l: 400, ry: -6 }], [n + .45, { y: 520 }], [bate, {}], [bate + .1, { rz: 5, x: 1076 }], [bate + .5, { rz: 0, x: 1060 }]])); const s = salto(t, n - .05, 1e9, .5), forca = Math.sin(Math.PI * en(t, joga - .3, joga + .25)); lugar(vo, 400 + 40 * forca, 590 + 5 * Math.sin(t * 2.4), { s: s.s, o: s.o, g: 7 * forca });
      const [cx, cy] = f.ponto(...VAGA), sai_ = en(t, bate, bate + .85), a = t < bate ? 1 : 0; c.olha(sv(en(t, joga - .2, joga))); const cresce = sv(en(t, n + .3, n + .6)); lugar(c, mix(cx, 2150, sai_), cy - 1500 * sai_ * (1 - .35 * sai_), { s: mix(.27, .5, cresce) * mix(1, 1.5, sai_), o: s.o, g: 620 * sai_ + a * 3 * Math.sin(t * 6) });
      const k = en(t, joga, bate), volta = en(t, bate, bate + .7); lugar(ch, k < 1 ? mix(600, cx - 40, k) : cx - 40 - 260 * volta, (k < 1 ? mix(470, cy, k) - 130 * Math.sin(Math.PI * k) : cy + 1100 * volta * volta), { o: t < joga - .45 ? 0 : Math.min(1, en(t, joga - .45, joga - .3)) * (1 - sv(en(volta, .8, 1))), g: -60 + 700 * k + 200 * volta }); const z = salto(t, bate, bate + .3, .18); lugar(pof, cx, cy, { s: z.s, o: z.o }); w.em(t);
    };
  });
  cena('d2', F('d2').de - .12, 'roxo', 'sobe', .5, (e) => {
    const f = new Fone(e); f.camada('gaveta'); const luz = new Holofote(f), l = f.camada('lista'), luz2 = new Holofote(f), pg = paginaDeApps(f), m = new Mao(e), en_ = diz('d2', 'engrenagem'), tq = en_ + .5, ab = tq + .4, z2 = ab + .5, tq2 = disse('d2', 'apps') + .22, ab2 = tq2 + .45, meio = (LINHA_DE_APPS[0] + LINHA_DE_APPS[1]) / 2, nome = etiqueta(e, 'Configurar', 100, { background: AMARELO }), sam = noSamsung(e, 'Configurações', 'apps', 'Aplicativos'), sa = diz('d2', 'samsung') - .15, m2 = new Mao(e), tq3 = F('d2').ate + .3;
    som(F('d2').de + .2, 'sopro', .5); som(tq, 'toc', 1.1); som(ab, 'abre', .9); som(tq2, 'toc', 1.1); som(ab2, 'abre', .9); som(en_, 'pop', .8); som(sa, 'pop', .9); som(tq3, 'toc', 1);
    return (t, c) => {
      f.camera(camera(t, [[c.de - .3, { x: 960, y: 500, px: 540, py: 900, l: 640, ry: 10 }], [F('d2').de + .1, { ry: 4 }], [en_, { x: 940, y: 440, py: 815, l: 1500, ry: 0 }], [ab, { l: 1540 }], [ab + .55, { x: 960, y: 440, py: meio, l: 1440 }], [ab2 - .05, { l: 1500 }], [ab2 + .6, { x: 600, y: 520, py: 880, l: 620 }], [F('d2').ate + 2, { l: 640 }]]));
      const a = io(en(t, ab, ab + .45)), pulso = .5 + .5 * Math.sin(t * 5); l.style.transformOrigin = '540px 800px'; l.style.visibility = a > 0 ? 'visible' : 'hidden'; l.style.opacity = sv(en(a, 0, .35)); l.style.transform = `scale(${mix(.12, 1, a)})`; l.style.borderRadius = mix(400, 0, a) + 'px';
      if (t < ab + .3) dedoToca(m, f.ponto(566, 800), t, tq, ab - .05, { de: en_ - .45, larga: 150, lado: true }); else dedoToca(m, f.ponto(640, meio + 10), t, tq2, ab2, { de: tq2 - .7 });
      luz.por(438, 688, 642, 975, 46, Math.min(sv(en(t, en_ - .3, en_)), 1 - sv(en(t, ab, ab + .25))), pulso); luz2.por(24, LINHA_DE_APPS[0], 1056, LINHA_DE_APPS[1], 40, Math.min(sv(en(t, z2 - .05, z2 + .25)), 1 - sv(en(t, ab2, ab2 + .25))), pulso); abrePelaDireita(pg, io(en(t, ab2, ab2 + .5)));
      const s = salto(t, en_, ab + .1), z = salto(t, Math.max(sa, ab2 + .25), 1e9, .5); lugar(nome, 1490, 148, { s: s.s, o: s.o, g: 3 }); lugar(sam, 1410, 440, { s: z.s * 1.08, o: z.o, g: 1.5 }); sam.alvo.style.transform = `scale(${1 + .05 * Math.sin(Math.PI * en(t, diz('d2', 'aplicativos'), diz('d2', 'aplicativos') + .5)) - .06 * Math.sin(Math.PI * en(t, tq3 - .05, tq3 + .3))})`; dedoToca(m2, [1762, 612], t, tq3, tq3 + .75, { de: tq3 - .9, tam: 320 });
    };
  });
  cena('d3', F('d3').de - .12, 'roxo', 'corte', 0, (e) => {
    const f = new Fone(e), pg = paginaDeApps(f), luz = new Holofote(f), li = listaDeApps(f), luz2 = new Holofote(f), dele = paginaDoCulpado(f), m = new Mao(e), tq = disse('d3', 'todos') + .1, ab = tq + .3, ac = diz('d3', 'ache') - .1, de = diz('d3', 'desenho') - .1, tq2 = disse('d3', 'nele') + .25, ab2 = tq2 + .35, desce = 470 + LINHA_ALTA * 9 + 95 - 1240;
    const ja = el(e, 'cartao', '<span style="display:grid;gap:4px;text-align:left"><small style="font-size:58px;font-weight:600;color:#4A5670">No Samsung,</small><span>a lista já aparece</span></span>', { fontSize: '78px', padding: '26px 52px 36px', borderRadius: '46px' }), papel = el(e, 'bilhete', '<small style="font-size:62px">Procure</small><span class="d" style="display:block;width:330px;height:330px;margin:10px auto 0"></span>', { fontSize: '100px', padding: '26px 70px 50px' }), igual = culpado(papel.querySelector('.d'), 330, 'icone');
    som(tq, 'toc', 1.1); som(ab, 'abre', .9); som(ab + .3, 'arrasta', .9); som(ac, 'papel', 1); som(de + .1, 'sino', .8); som(tq2, 'toc', 1.1); som(ab2, 'abre', .9); som(F('d3').de + .1, 'pop', .7);
    return (t, c) => {
      const pulso = .5 + .5 * Math.sin(t * 5); f.camera(camera(t, [[c.de, { x: 600, y: 520, px: 540, py: 880, l: 640 }], [c.de + .75, { x: 700, y: 430, py: 1195, l: 1000 }], [ab, { l: 1030 }], [ab + .5, { x: 640, y: 480, py: 1200, l: 860 }], [de, {}], [de + .5, { y: 460, py: 1240, l: 1060 }], [ab2 + .1, { l: 1090 }], [ab2 + .7, { x: 640, y: 500, py: 860, l: 800 }]]));
      li.sobe(valor(t, [[ab + .3, 0], [de + .15, desce]], sv)); abrePelaDireita(li, io(en(t, ab, ab + .4))); abrePelaDireita(dele, io(en(t, ab2, ab2 + .45))); luz.por(...TODOS, 50, Math.min(sv(en(t, c.de + .5, c.de + .8)), 1 - sv(en(t, ab, ab + .2))), pulso); luz2.por(26, 1140, 1054, 1340, 50, Math.min(sv(en(t, de + .15, de + .4)), 1 - sv(en(t, ab2, ab2 + .2))), pulso);
      if (t < ac) dedoToca(m, f.ponto(700, 1215), t, tq, ab + .05, { de: tq - .7 }); else dedoToca(m, f.ponto(860, 1250), t, tq2, ab2);
      const a = salto(t, F('d3').de + .1, ac - .05, .45), b = salto(t, ac, 1e9, .5); lugar(ja, 1530, 420, { s: a.s * .94, o: a.o, g: 2 }); lugar(papel, 1530, 440, { s: b.s, o: b.o, g: 4 + 1.6 * Math.sin(t * 2.6) }); igual.style.transform = `scale(${1 + .08 * Math.sin(Math.PI * en(t, de, de + .5))})`;
    };
  });
  cena('d4', F('d4').de - .12, 'roxo', 'corte', 0, (e) => {
    const f = new Fone(e), li = listaDeApps(f); li.sobe(470 + LINHA_ALTA * 9 + 95 - 1240); const p = paginaDoCulpado(f), luz = new Holofote(f), m = new Mao(e), ds = diz('d4', 'desinstalar'), tq = disse('d4', 'desinstalar') + .05, ab = tq + .25, jo = diz('d4', 'mesmo') - .3, ok = diz('d4', 'ok') - .1, tq2 = disse('d4', 'ok') + .15, cai_ = tq2 + .2, lixo = desenho(e, 'wastebasket', 500), c2 = culpado(e, 260), nome = etiqueta(e, 'Jogar fora', 124), tchau = etiqueta(e, 'Tchau!', 170, { background: AMARELO });
    c2.olha(1); som(ds - .1, 'pop', .8); som(tq, 'toc', 1.1); som(ab, 'pop', .8); som(jo, 'pop', .9); som(tq2, 'toc', 1.1); som(cai_, 'desce', .7); som(cai_ + .4, 'apaga', 1); som(cai_ + .6, 'sino', .9);
    return (t, c) => {
      const pulso = .5 + .5 * Math.sin(t * 5); f.camera(camera(t, [[c.de, { x: 640, y: 500, px: 540, py: 860, l: 800 }], [ds - .35, {}], [ds + .25, { x: 1010, y: 470, py: 1060, l: 1380 }], [ab + .1, { l: 1420 }], [ab + .8, { x: 560, y: 500, py: 1300, l: 860 }], [ok - .1, { l: 880 }], [ok + .45, { x: 560, y: 480, px: 600, py: 1440, l: 1040 }], [tq2 + .3, { l: 1050 }], [tq2 + .9, { x: 560, y: 500, px: 540, py: 1240, l: 800 }]]));
      p.pergunta(Math.min(sv(en(t, ab, ab + .25)), 1 - sv(en(t, tq2 + .15, tq2 + .35)))); const fecha = io(en(t, tq2 + .3, tq2 + .8)); abrePelaDireita(p, 1 - fecha); li.tira(en(t, tq2 + .75, tq2 + 1.6));
      const l1 = Math.min(sv(en(t, ds - .1, ds + .2)), 1 - sv(en(t, ab, ab + .15))), l2 = Math.min(sv(en(t, ok, ok + .3)), 1 - sv(en(t, tq2 + .15, tq2 + .3))); if (t < jo) luz.por(...BOTAO_TIRAR, 60, l1, pulso); else luz.por(...BOTAO_OK, 50, l2, pulso);
      if (t < jo) dedoToca(m, f.ponto(560, 1190), t, tq, ab, { de: tq - .7 }); else dedoToca(m, f.ponto(920, 1580), t, tq2, tq2 + .3, { de: tq2 - .7 });
      const z = salto(t, jo, 1e9, .5), k = en(t, cai_, cai_ + .4), treme = t > cai_ + .38 ? Math.exp(-6 * (t - cai_ - .38)) * Math.sin(t * 50) : 0; lugar(lixo, 1500 + 8 * treme, 570, { s: z.s, o: z.o, g: 3 * treme }); lugar(c2, 1500 + 30 * Math.sin(t * 3) * (1 - k), mix(170, 550, k * k), { s: z.s * mix(1, .7, k), o: z.o * (1 - sv(en(k, .75, 1))), g: 9 * Math.sin(t * 3) * (1 - k) + 40 * k });
      const n = salto(t, diz('d4', 'jogar') - .1, ok - .2, .45), h = salto(t, cai_ + .5, 1e9, .45); lugar(nome, 1500, 752, { s: n.s * .92, o: n.o, g: -2 }); lugar(tchau, 1500, 190, { s: h.s, o: h.o, g: -5 });
    };
  });
  cena('d5', F('d5').de - .12, 'roxo', 'chicote', .5, (e) => {
    const q = [F('d5').de - .6, diz('d5', 'conversas') - .1], cx = [500, 1420], ok = [0, 1].map(() => desenho(e, 'check-mark-button', 210)), fi = diz('d5', 'ficam') - .1;
    const a = el(e, 'peca', ['girl-medium-light-skin-tone', 'dog-face', 'birthday-cake'].map((n, i) => `<i style="position:absolute;left:${[30, 270, 150][i]}px;top:${[40, 20, 190][i]}px;width:300px;height:330px;background:#fff;border-radius:22px;box-shadow:0 18px 44px rgba(0,0,0,.3);transform:rotate(${[-8, 7, -1][i]}deg);padding:22px"><b style="display:flex;align-items:center;justify-content:center;height:236px;border-radius:12px;background:${['#A8DDF8', '#FFE1A8', '#F9C6D8'][i]}"><img src="ic/${n}.svg" style="width:200px"></b></i>`).join(''), { width: '600px', height: '540px' }), b = el(e, 'peca', '', { width: '640px', height: '540px' });
    [['Bênção, vó!', 0, 0, '#fff'], ['Deus te abençoe', 150, 190, '#C9F5D9'], ['Te amo!', 0, 380, '#fff']].forEach(([x, l, y, cor]) => el(b, '', x, { position: 'absolute', left: l + 'px', top: y + 'px', background: cor, color: NOITE, borderRadius: '46px', padding: '18px 44px 30px', fontSize: '70px', whiteSpace: 'nowrap', boxShadow: '0 18px 44px rgba(0,0,0,.28)' }));
    const w = titulo(e, [['Tudo', fi], ['no lugar!', fi + .12, { cor: AMARELO, bate: diz('d5', 'lugar') }]], 560, 26, 130, 1300, { justifyContent: 'center' }); q.forEach(x => som(x, 'pop', .9)); [0, .16].forEach(d => som(fi + .2 + d, 'sino', .6));
    return t => { [a, b].forEach((x, i) => { const s = salto(t, q[i], 1e9, .5), z = salto(t, fi + .2 + .16 * i); lugar(x, cx[i], 530, { s: s.s, o: s.o, g: 1.5 * Math.sin(t * 2 + i) }); lugar(ok[i], cx[i] + 330, 760, { s: z.s, o: z.o }); }); w.em(t); };
  });

  /* ---------- Passo 4: a procura do próprio celular ---------- */
  cena('e1', F('e1').de - .2, 'laranja', 'circulo', .5, (e) => {
    // a tartaruga detetive passa a lupa nos aplicativos, e um deles tem olhos
    const n = diz('e1', 'quatro') + .95, ou = diz('e1', 'outro') - .1, es = diz('e1', 'escondido') - .1, tart = desenho(e, 'turtle', 410), chapeu = desenho(e, 'top-hat', 182), lupa = desenho(e, 'magnifying-glass-tilted-left', 420), pos = [...Array(12)].map((_, i) => [900 + 260 * (i % 4), 190 + 250 * Math.floor(i / 4)]), alvo = 6;
    const apps = pos.map((_, i) => el(e, 'peca', i === alvo ? '<img src="ic/eyes.svg" style="position:absolute;left:35px;top:45px;width:130px">' : '', { width: '200px', height: '200px', borderRadius: '56px', background: `linear-gradient(145deg,rgba(255,255,255,.35),rgba(255,255,255,0)),${CORES_DA_GRADE[(i * 7 + 2) % 12]}`, boxShadow: '0 18px 44px rgba(0,0,0,.28)' })), olhos = apps[alvo].firstChild, roda = [[n, 1], [n + .55, 4], [ou + .15, 11], [es + .1, alvo]], w = titulo(e, [['Tem', n + .1, { tam: 120 }], ['|'], ['outro?', ou, { cor: AMARELO, tam: 170 }]], 90, 186, 140, 640); lupa.style.zIndex = 5;
    som(n - .1, 'sopro', .5); som(n + .1, 'pop', .7); som(ou, 'pop', .8); som(es + .15, 'pisca', 1.2); som(es + .55, 'pisca', 1);
    return t => {
      const k = io(en(t, n - .15, n + .45)), x = mix(-760, 330, k), b = 7 * Math.abs(Math.sin(t * 5)); lugar(tart, x, 748 - b, { g: 2 * Math.sin(t * 5), extra: 'scaleX(-1)' }); lugar(chapeu, x + 123, 599 - b, { g: 9 }); w.em(t);
      apps.forEach((a, i) => { const s = salto(t, n + .03 * i, 1e9, .4), v = i === alvo && t > es ? Math.exp(-2 * (t - es)) * Math.sin(t * 40) : 0; lugar(a, pos[i][0] + 8 * v, pos[i][1], { s: s.s * (1 + (i === alvo ? .1 * sv(en(t, es, es + .3)) : 0)), o: s.o }); }); const pisca = t > es + .55 && t < es + .7 ? .1 : 1; olhos.style.transform = `scale(${mola(en(t, es, es + .35))},${mola(en(t, es, es + .35)) * pisca})`; olhos.style.visibility = t < es ? 'hidden' : 'visible';
      const lx = valor(t, roda.map(([em, i]) => [em, pos[i][0]])), ly = valor(t, roda.map(([em, i]) => [em, pos[i][1]])), s = salto(t, n - .05); lugar(lupa, lx + 64, ly + 68, { s: s.s, o: s.o });
    };
  });
  cena('e2', F('e2').de - .12, 'laranja', 'sobe', .5, (e) => {
    const f = new Fone(e); f.camada('home'); const luz = new Holofote(f), loja = paginaDaLoja(f), luz2 = new Holofote(f), menu = menuDaConta(f), m = new Mao(e), pl = diz('e2', 'play') - .3, tq = disse('e2', 'store') + .12, ab = tq + .3, lo = diz('e2', 'loja') - .1, bo = diz('e2', 'bolinha') - .3, tq2 = F('e2').ate + .1, ab2 = tq2 + .3;
    const nome = etiqueta(e, 'Play Store', 124, { background: AMARELO }), diz_ = titulo(e, [['A loja', lo], ['|'], ['dos aplicativos', lo + .12, { cor: AMARELO, tam: 96, bate: diz('e2', 'aplicativos', 0) }]], 1100, 330, 170, 790), ou = el(e, 'cartao', `${rostinho(210)}<span style="font-size:88px;color:#4A5670">ou</span><i style="width:210px;height:210px;border-radius:50%;background:#7C4DFF;color:#fff;font-size:150px;line-height:196px;text-align:center;font-style:normal">M</i>`, { width: '700px', height: '290px', gap: '40px', borderRadius: '145px' }), sf = diz('e2', 'foto') - .4;
    som(pl + .1, 'pop', .8); som(tq, 'toc', 1.1); som(ab, 'abre', .9); som(sf, 'pop', .9); som(tq2, 'toc', 1.1); som(ab2, 'abre', .9); som(ab2 + .55, 'papel', .9); const papel = bilhete(e, 'Play<br>Protect', 150);
    return (t, c) => {
      const pulso = .5 + .5 * Math.sin(t * 5), pp = salto(t, ab2 + .55, 1e9, .5); lugar(papel, 1500, 430, { s: pp.s, o: pp.o, g: 4 + 1.6 * Math.sin(t * 2.6) }); loja.rola(valor(t, [[lo + .35, 0], [lo + 1.3, 560], [bo - .75, 560], [bo - .05, 0]], io)); f.camera(camera(t, [[c.de - .3, { x: 960, y: 500, px: 540, py: 1200, l: 480, ry: 10 }], [pl - .1, { ry: 3 }], [pl + .55, { x: 960, y: 440, px: 860, py: 1910, l: 1400, ry: 0 }], [tq + .1, { l: 1440 }], [ab + .7, { x: 660, y: 520, px: 540, py: 1130, l: 720 }], [bo - .1, { l: 740 }], [bo + .7, { x: 720, y: 330, px: 800, py: 260, l: 1300 }], [tq2 + .15, { l: 1340 }], [ab2 + .6, { x: 700, y: 520, px: 540, py: 1000, l: 760 }]]));
      luz.por(LOJA_NA_TELA[0] - 104, LOJA_NA_TELA[1] - 104, LOJA_NA_TELA[0] + 104, LOJA_NA_TELA[1] + 152, 46, Math.min(sv(en(t, pl + .2, pl + .5)), 1 - sv(en(t, ab, ab + .2))), pulso); const a = io(en(t, ab, ab + .45)); loja.style.transformOrigin = `${LOJA_NA_TELA[0]}px ${LOJA_NA_TELA[1]}px`; loja.style.visibility = a > 0 ? 'visible' : 'hidden'; loja.style.opacity = sv(en(a, 0, .35)); loja.style.transform = `scale(${mix(.12, 1, a)})`;
      luz2.por(PERFIL[0] - 100, PERFIL[1] - 100, PERFIL[0] + 100, PERFIL[1] + 100, 100, Math.min(sv(en(t, bo + .35, bo + .7)), 1 - sv(en(t, ab2, ab2 + .2))), pulso); const g = io(en(t, ab2, ab2 + .4)); menu.style.opacity = sv(g); menu.style.visibility = g > .003 ? 'visible' : 'hidden';
      if (t < lo + .4) dedoToca(m, f.ponto(LOJA_NA_TELA[0], LOJA_NA_TELA[1] + 4), t, tq, ab + .05, { de: tq - .75, lado: true }); else dedoToca(m, f.ponto(PERFIL[0], PERFIL[1] + 10), t, tq2, ab2, { tam: 320 });
      const n = salto(t, pl + .15, ab, .45), o = salto(t, sf, 1e9, .45); lugar(nome, 620, 250, { s: n.s, o: n.o, g: -3 }); diz_.em(t, bo - .1); lugar(ou, 1400, 700, { s: o.s, o: o.o * (1 - sv(en(t, ab2 + .1, ab2 + .3))) });
    };
  });
  cena('e3', F('e3').de - .12, 'laranja', 'corte', 0, (e) => {
    const f = new Fone(e); paginaDaLoja(f); menuDaConta(f); const luz = new Holofote(f), pg = paginaDoProtect(f), luz2 = new Holofote(f), m = new Mao(e), pl = diz('e3', 'play') - .2, tq = disse('e3', 'protect') + .12, ab = tq + .3, ve = diz('e3', 'verificar') - .15, tq2 = F('e3').ate + .15, vai = tq2 + .2, papel = bilhete(e, 'Play<br>Protect', 150), w = titulo(e, [['Verificar', ve, { cor: AMARELO }]], 1140, 380, 152, 770);
    som(tq, 'toc', 1.1); som(ab, 'abre', .9); som(ve, 'pop', .8); som(tq2, 'toc', 1.1); som(vai, 'sobe', .8);
    return (t, c) => {
      const pulso = .5 + .5 * Math.sin(t * 5); f.camera(camera(t, [[c.de, { x: 700, y: 520, px: 540, py: 1000, l: 760 }], [pl, {}], [pl + .5, { x: 640, y: 440, l: 1100 }], [ab, { l: 1130 }], [ab + .6, { x: 800, y: 560, py: 900, l: 720 }], [ve - .45, {}], [ve + .1, { x: 560, y: 520, py: 1420, l: 960 }], [tq2 + .15, { l: 980 }], [tq2 + .9, { y: 500, py: 1090, l: 780 }]]));
      luz.por(...LINHA_PROTECT, 50, Math.min(sv(en(t, pl + .1, pl + .4)), 1 - sv(en(t, ab, ab + .2))), pulso); abrePelaDireita(pg, io(en(t, ab, ab + .45))); luz2.por(...BOTAO_VERIFICAR, 90, Math.min(sv(en(t, ve + .2, ve + .5)), 1 - sv(en(t, vai, vai + .25))), pulso); pg.procura(.62 * sv(en(t, vai, vai + 2.6)), t);
      if (t < ab + .3) dedoToca(m, f.ponto(760, 1010), t, tq, ab, { de: tq - .7 }); else dedoToca(m, f.ponto(690, 1600), t, tq2, vai + .15); const s = salto(t, F('e3').de - 9, ve - .4, .5); lugar(papel, 1500, 430, { s: s.s, o: s.o, g: 4 + 1.6 * Math.sin(t * 2.6) }); w.em(t);
    };
  });
  cena('e4', F('e4').de - .12, 'laranja', 'corte', 0, (e) => {
    const f = new Fone(e), pg = paginaDoProtect(f), gr = diz('e4', 'graca') - .25, nb = diz('e4', 'nao') - .12, an = diz('e4', 'antivirus') - .1, p = propaganda(e, 'antivirus'), nao = desenho(e, 'prohibited', 560), w = titulo(e, [['Procura', diz('e4', 'procura') - .1, { tam: 150 }], ['|'], ['sozinho,', diz('e4', 'sozinho') - .1, { tam: 150 }], ['|'], ['de graça!', gr, { cor: AMARELO, tam: 160, bate: diz('e4', 'graca') }]], 1080, 190, 170, 820), w2 = titulo(e, [['Não baixe!', nb, { cor: AMARELO }]], 1010, 30, 156, 880, { justifyContent: 'center' }), fim = F('e4').de + 2.9, apps = [0, 1, 2, 3, 4].map(i => el(e, 'peca', '', { width: '120px', height: '120px', borderRadius: '34px', background: `linear-gradient(145deg,rgba(255,255,255,.4),rgba(255,255,255,0)),${CORES_DA_GRADE[(i * 3 + 1) % 12]}`, boxShadow: '0 14px 30px rgba(0,0,0,.3)' }));
    som(gr, 'pop', .9); som(fim, 'sino', 1); som(nb, 'apaga', .9); som(an, 'pop', .8); som(an + .5, 'risca', 1);
    return (t, c) => {
      const k = mix(.62, 1, sv(en(t, c.de, fim))); pg.procura(k, t); f.camera(camera(t, [[c.de, { x: 560, y: 500, px: 540, py: 1090, l: 780 }], [nb - .1, {}], [nb + .6, { x: 480, l: 700 }]])); w.em(t, nb - .1); w2.em(t);
      apps.forEach((a, i) => { const g = 2 * Math.PI * (t * .42 + i / 5) + 1, [gx, gy] = f.ponto(...ESCUDO); a.style.zIndex = 5; lugar(a, gx + 345 * Math.cos(g), gy + 120 * Math.sin(g) + 20, { s: .85 + .3 * Math.sin(g), o: t < nb - .1 ? sv(en(t, c.de + .1, c.de + .5)) : 1 - sv(en(t, nb - .1, nb + .1)) }); });
      const s = salto(t, nb + .15, 1e9, .5), z = salto(t, an + .5, 1e9, .3); p.pulsa(t < an + .5 ? t : 0); lugar(p, 1450, 560, { s: .62 * s.s, o: s.o, g: 3 }); p.style.filter = `grayscale(${sv(en(t, an + .5, an + .8))})`; lugar(nao, 1450, 580, { s: z.s * mix(1.5, 1, sai(en(t, an + .5, an + .75))), o: z.o });
    };
  });

  /* ---------- A diferença, o resumo, o pedido e a despedida ---------- */
  cena('f1', F('f1').de - .12, 'azul', 'circulo', .55, (e) => {
    const an = diz('f1', 'antes') - .12, ag = diz('f1', 'agora') - .12, certo = desenho(e, 'check-mark-button', 330), w = titulo(e, [['Pronto!', diz('f1', 'pronto') - .1]], 160, 560, 260, 1600, { justifyContent: 'center' }), chuva = papelPicado(e, F('f1').de, 70), f = [new Fone(e, { brilho: false }), new Fone(e, { brilho: false })]; f.forEach(x => foto(x)); const p = ['virus', 'premio', 'dinheiro'].map(n => propaganda(f[0].tela, n)), r = [etiqueta(e, 'Antes', 130, { background: '#A9BEDF' }), etiqueta(e, 'Agora', 160, { background: AMARELO })], feliz = desenho(e, AVO, 330), cor = [0, 1, 2, 3].map(() => desenho(e, 'red-heart', 120));
    som(F('f1').de, 'festa', .9); som(an, 'pop', .7); som(ag, 'pop', .9); som(ag + .3, 'sino', 1);
    return t => {
      const a = salto(t, F('f1').de - .1, an - .1, .4); lugar(certo, 960, 330, { s: a.s, o: a.o }); w.em(t, an - .1); chuva(t); const k = io(en(t, an - .25, an + .3)), g = sv(en(t, ag, ag + .3)); f.forEach((x, i) => x.camera({ x: mix([-420, 2340][i], [500, 1330][i], k), y: 620, px: 540, py: 1180, l: 470 + (i ? 26 * g : 0), ry: [8, -6][i] })); f[0].raiz.style.filter = `brightness(${mix(1, .62, g)})`; f[1].raiz.style.filter = `brightness(${mix(.4, 1, g)})`;
      [[360, 940, -9], [560, 1300, 5], [760, 1640, 9]].forEach(([x, y, r_], i) => { p[i].pulsa(t); lugar(p[i], x, y - pulo(t + i * .35, 40)[0] * (1 - g), { s: [.78, .9, .7][i], g: r_ + 3 * Math.sin(t * 5 + i) }); });
      const s = salto(t, an), u = salto(t, ag, 1e9, .5); lugar(r[0], 500, 126, { s: s.s, o: s.o, g: -3 }); lugar(r[1], 1330, 142, { s: u.s, o: u.o, g: 3 }); lugar(feliz, 1710, 640 - 26 * Math.abs(Math.sin(t * 6)), { s: u.s, o: u.o });
      cor.forEach((c, i) => { const d = t - ag - .3 - i * .28, n = en(d % 2.2, 0, 2.2); lugar(c, [1650, 1790, 1590, 1840][i] + 20 * Math.sin(d * 3 + i), 500 - 380 * n, { s: mix(.4, .9, sai(n)), o: d > 0 ? Math.min(1, (d % 2.2) * 4) * (1 - sv(en(n, .6, 1))) : 0 }); });
    };
  });
  cena('f2', F('f2').de - .12, 'marinho', 'sobe', .5, (e) => {
    const q = [diz('f2', 'nao'), diz('f2', 'ache'), diz('f2', 'desinstale'), diz('f2', 'mande')].map(x => x - .12), c = cartoesDoResumo(e, ['Não<br>toque', 'Ache o<br>culpado', ['Desinstale', { fontSize: '74px', bottom: '96px' }], 'Mande<br>verificar'], q), [a, b, d, g] = c.cartoes;
    const pr = propaganda(a, 'premio'), mao = img(a, 'ic/raised-hand-medium-light-skin-tone.svg', { position: 'absolute', left: '222px', top: '245px', width: '160px' }), cu = culpado(b, 210), lu = img(b, 'ic/magnifying-glass-tilted-left.svg', { position: 'absolute', left: '150px', top: '230px', width: '230px' }), li = img(d, 'ic/wastebasket.svg', { position: 'absolute', left: '105px', top: '250px', width: '210px' }), cu2 = culpado(d, 120), es = el(g, '', icone('escudo', 250, '#fff'), { position: 'absolute', left: '84px', top: '200px' }); d.insertBefore(cu2, li); cu.olha(1);
    const w = titulo(e, [['Vamos', diz('f2', 'vamos') - .05], ['|'], ['repetir?', diz('f2', 'vamos') + .1, { cor: AMARELO, bate: diz('f2', 'repetir') }]], 160, 220, 250, 1600, { justifyContent: 'center' }); som(diz('f2', 'repetir') - .05, 'pop', .8); q.forEach((x, i) => som(x, i < 3 ? 'pop' : 'sino', 1)); som(q[2] + .7, 'apaga', .6);
    return t => { w.em(t, q[0] - .32); c.anima(t); lugar(pr, 190, 312, { s: .25, g: -5 }); mao.style.transform = `rotate(${8 * Math.sin(t * 6)}deg)`; lugar(cu, 195, 300, { g: 3 * Math.sin(t * 5) }); lu.style.transform = `translate(${12 * Math.sin(t * 2.6)}px,${10 * Math.cos(t * 2.2)}px)`; const k = en(t, q[2] + .35, q[2] + .8); lugar(cu2, 210, mix(196, 400, k * k), { s: mix(1, .7, k), o: 1 - sv(en(k, .7, 1)), g: 60 * k }); es.style.transform = `scale(${1 + .05 * Math.sin(t * 5)})`; };
  });
  cena('f3', F('f3').de - .12, 'roxo', 'chicote', .5, (e) => {
    const me = diz('f3', 'mande') - .1, ajuda = teAjudou(e, 'f3', me + .05), br = diz('f3', 'brigando') - .15, chega = F('f3').ate - .2, cara = desenho(e, AVOH, 460), chin = desenho(e, 'thong-sandal', 230), certo = desenho(e, 'check-mark-button', 200), p = ['virus', 'premio', 'dinheiro', 'antivirus'].map(n => propaganda(e, n));
    // o vídeo que a pessoa manda é este mesmo
    const env = el(e, 'peca', `<b style="position:absolute;left:46px;top:38px;font-size:92px;line-height:1.04">Propaganda<br><span style="color:${AMARELO}">na tela?</span></b><i style="position:absolute;right:40px;bottom:36px;width:130px;height:130px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center">${icone('tocar', 96, '#4420B8')}</i>`, { width: '640px', height: '360px', borderRadius: '48px', background: `linear-gradient(135deg,${COR.azul[0]},${COR.azul[1]})`, border: '10px solid #fff', boxShadow: '0 30px 70px rgba(0,0,0,.35)' });
    som(me + .1, 'pop', .9); p.forEach((_, i) => som(br + .13 * i, 'pop', .7)); som(chega - .5, 'sobe', .8); som(chega + .08, 'sino', .9); [br + .55, br + 1].forEach(x => som(x, 'apaga', .6));
    return t => {
      ajuda(t); const s = salto(t, me + .25, 1e9, .5), a = salto(t, me + .1, 1e9, .5), q = salto(t, chega + .05), briga = t > br ? sv(en(t, br, br + .2)) * (1 - sv(en(t, chega - .1, chega + .1))) : 0, k = io(en(t, chega - .55, chega + .05)), bate = Math.sin(t * 13), meio = -460 * io(en(t, chega + .02, chega + .5)); lugar(cara, 1420 + meio, 650 + 6 * Math.sin(t * 3), { s: s.s, o: s.o, g: 4 + 5 * briga * bate }); lugar(chin, 1680 + 40 * briga * bate, 700 - 90 * briga * Math.abs(bate), { s: s.s, o: s.o * (1 - sv(en(t, chega, chega + .3))), g: -30 + 34 * briga * bate });
      p.forEach((x, i) => { const z = salto(t, br + .13 * i, chega - .08 + .05 * i, .4), g = t * 2.1 + i * Math.PI / 2; x.pulsa(t); lugar(x, 1410 + 330 * Math.cos(g), 270 + 110 * Math.sin(g) + (i % 2 ? -20 : 20), { s: .24 * z.s, o: z.o, g: 9 * Math.sin(t * 6 + i) }); });
      lugar(env, mix(450, 1420, k), 560 + 90 * Math.sin(Math.PI * k), { s: a.s * mix(1, .25, k), o: a.o * (1 - sv(en(k, .92, 1))), g: mix(-4, 8, k) + 1.5 * Math.sin(t * 4) }); lugar(certo, 1200 + meio, 470, { s: q.s, o: q.o });
    };
  });
  despedida('f4');
  return [['b1', 'c1', 'd1', 'e1'], 'f1'];
}
