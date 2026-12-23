/*
 * Gera as fotos do Canal Afiliados e do Viral (midia/foto_do_canal.jpg e midia/foto_do_viral.jpg), que o bot_mestre põe nos
 * canais (apresentacao_canais.FOTOS). O desenho é nosso, com a letra Inter, livre (midia/Inter-OFL.txt): o nome de agora do
 * canal, sem a marca nem a sacola da Shopee, e tudo dentro do círculo em que o Telegram corta a foto.
 *
 * Uso: node .claude/scripts/gerar_fotos_dos_canais.js   (na raiz do projeto, no ambiente do Claude, que tem o Chromium)
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const {chromium} = require('playwright');

const MIDIA = path.resolve(__dirname, '..', '..', 'midia');
const LADO = 1024;
const DESENHOS = {
  'foto_do_canal.jpg': `<svg width="1024" height="1024" viewBox="0 0 1024 1024" xmlns="http://www.w3.org/2000/svg">
<defs>
<radialGradient id="f" cx="50%" cy="34%" r="80%"><stop offset="0" stop-color="#FF8A3D"/><stop offset=".55" stop-color="#F4551E"/><stop offset="1" stop-color="#C5300B"/></radialGradient>
<linearGradient id="t" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2B2F77"/><stop offset="1" stop-color="#121433"/></linearGradient>
<filter id="s" x="-40%" y="-30%" width="180%" height="170%"><feDropShadow dx="0" dy="18" stdDeviation="20" flood-color="#7A1B02" flood-opacity=".5"/></filter>
</defs>
<rect width="1024" height="1024" fill="url(#f)"/>
<circle cx="512" cy="392" r="350" fill="#fff" opacity=".09"/>
<g filter="url(#s)" transform="rotate(-6 500 380)">
<rect x="352" y="98" width="306" height="572" rx="54" fill="#fff"/>
<rect x="376" y="124" width="258" height="520" rx="34" fill="url(#t)"/>
<rect x="456" y="140" width="98" height="20" rx="10" fill="#fff" opacity=".85"/>
<path d="M444 316 q0 -32 28 -17 l128 74 q26 16 0 32 l-128 74 q-28 15 -28 -17z" fill="#fff"/>
</g>
<g filter="url(#s)">
<circle cx="678" cy="566" r="98" fill="#FFD23F"/>
<path d="M678 510 v92 M638 566 l40 42 l40 -42" fill="none" stroke="#7A2A05" stroke-width="26" stroke-linecap="round" stroke-linejoin="round"/>
</g>
<text x="512" y="800" font-family="L" font-size="108" fill="#fff" text-anchor="middle" letter-spacing="1">VÍDEOS</text>
<text x="512" y="900" font-family="L" font-size="94" fill="#FFE27A" text-anchor="middle" letter-spacing="1">PRONTOS</text>
</svg>`,
  'foto_do_viral.jpg': `<svg width="1024" height="1024" viewBox="0 0 1024 1024" xmlns="http://www.w3.org/2000/svg">
<defs>
<radialGradient id="f" cx="50%" cy="38%" r="78%"><stop offset="0" stop-color="#2B2F77"/><stop offset=".6" stop-color="#15173F"/><stop offset="1" stop-color="#0A0B22"/></radialGradient>
<radialGradient id="luz" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#FF7A1A" stop-opacity=".55"/><stop offset="1" stop-color="#FF7A1A" stop-opacity="0"/></radialGradient>
<linearGradient id="c" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFC531"/><stop offset=".5" stop-color="#FF7A18"/><stop offset="1" stop-color="#E8321A"/></linearGradient>
<linearGradient id="d" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF3B0"/><stop offset="1" stop-color="#FFC22E"/></linearGradient>
</defs>
<rect width="1024" height="1024" fill="url(#f)"/>
<circle cx="512" cy="410" r="400" fill="url(#luz)"/>
<path d="M548 92 C566 214 700 262 742 396 C786 540 690 684 512 684 C334 684 238 548 284 398 C300 346 332 312 356 272 C368 330 388 356 420 368 C404 262 452 158 548 92 Z" fill="url(#c)"/>
<path d="M528 330 C546 404 640 432 640 528 C640 606 584 652 512 652 C440 652 384 604 386 530 C388 470 424 448 440 408 C456 436 470 448 488 452 C482 404 494 362 528 330 Z" fill="url(#d)"/>
<path d="M470 498 q0 -26 23 -14 l108 62 q21 13 0 26 l-108 62 q-23 12 -23 -14z" fill="#D92B12" transform="translate(-14 -14)"/>
<text x="512" y="796" font-family="L" font-size="108" fill="#fff" text-anchor="middle" letter-spacing="1">VÍDEOS</text>
<text x="512" y="900" font-family="L" font-size="104" fill="#FFC531" text-anchor="middle" letter-spacing="1">VIRAIS</text>
</svg>`,
};

(async () => {
  const navegador = await chromium.launch();
  const pagina = await navegador.newPage({viewport: {width: LADO, height: LADO}});
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), 'fotos-'));
  for (const [nome, desenho] of Object.entries(DESENHOS)) {
    const html = path.join(pasta, nome.replace('.jpg', '.html'));
    fs.writeFileSync(html, `<!doctype html><meta charset="utf-8"><style>
      @font-face{font-family:L;src:url(file://${MIDIA}/Inter-ExtraBold.ttf)} *{margin:0}</style>${desenho}`);
    await pagina.goto('file://' + html);
    await pagina.evaluate(() => document.fonts.ready);
    await pagina.screenshot({path: path.join(MIDIA, nome), type: 'jpeg', quality: 92});
  }
  fs.rmSync(pasta, {recursive: true});
  await navegador.close();
})();
