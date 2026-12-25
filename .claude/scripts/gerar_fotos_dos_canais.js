/*
 * Gera as fotos do Canal Afiliados e do Viral (midia/foto_do_canal.jpg e midia/foto_do_viral.jpg), que o bot_mestre põe nos
 * canais (apresentacao_canais.FOTOS). O desenho é nosso, com a letra Caprasimo, livre (midia/estilos/LICENCAS.md): o nome de
 * agora do canal, sem a marca nem a sacola da Shopee, e tudo dentro do círculo em que o Telegram corta a foto.
 *
 * Uso: node .claude/scripts/gerar_fotos_dos_canais.js   (na raiz do projeto, no ambiente do Claude, que tem o Chromium)
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const {chromium} = require('playwright');

const MIDIA = path.resolve(__dirname, '..', '..', 'midia');
const LADO = 1024;
// Só o nome do canal, na letra Caprasimo, num fundo de uma cor só: legível também no tamanho da lista de conversas, e sem desenho
// pronto com cara de IA (a letra do perfil do Rafael na Shopee Vídeo). DECISOES.md, Canal principal.
const CREME = '#FFF3DC';
const nome = (x, y, tamanho, texto) =>
  `<text x="${x}" y="${y}" font-family="L" font-size="${tamanho}" fill="${CREME}" text-anchor="middle" letter-spacing="-8">${texto}</text>`;
const foto = (fundo, letras, ponto) =>
  `<svg width="${LADO}" height="${LADO}" viewBox="0 0 ${LADO} ${LADO}" xmlns="http://www.w3.org/2000/svg">` +
  `<rect width="${LADO}" height="${LADO}" fill="${fundo}"/>${letras}${ponto}</svg>`;
const DESENHOS = {
  'foto_do_canal.jpg': foto('#D9481C', nome(512, 500, 250, 'vídeos') + nome(478, 722, 206, 'prontos'),
    '<circle cx="902" cy="699" r="25" fill="#FFD23F"/>'),
  'foto_do_viral.jpg': foto('#1B2350', nome(512, 500, 250, 'vídeos') + nome(474, 736, 264, 'virais'),
    '<circle cx="880" cy="707" r="30" fill="#FF7A3D"/>'),
};

(async () => {
  const navegador = await chromium.launch();
  const pagina = await navegador.newPage({viewport: {width: LADO, height: LADO}});
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), 'fotos-'));
  for (const [nome, desenho] of Object.entries(DESENHOS)) {
    const html = path.join(pasta, nome.replace('.jpg', '.html'));
    fs.writeFileSync(html, `<!doctype html><meta charset="utf-8"><style>
      @font-face{font-family:L;src:url(file://${MIDIA}/estilos/letras/Caprasimo-Regular.ttf)} *{margin:0}</style>${desenho}`);
    await pagina.goto('file://' + html);
    await pagina.evaluate(() => document.fonts.ready);
    await pagina.screenshot({path: path.join(MIDIA, nome), type: 'jpeg', quality: 92});
  }
  fs.rmSync(pasta, {recursive: true});
  await navegador.close();
})();
