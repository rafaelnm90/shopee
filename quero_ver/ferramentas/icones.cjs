/**
 * Gera os ícones em PNG a partir do publico/icones/icone.svg. Rodar quando o desenho mudar: node ferramentas/icones.cjs
 * O redondo tem o fundo até a borda, porque o Android recorta o ícone no formato de cada celular. O dos avisos é a fita
 * numa cor só: na barra do alto do celular, ele só usa o contorno.
 */

const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { chromium } = require("playwright");

const pasta = join(__dirname, "../publico/icones");
const desenho = readFileSync(join(pasta, "icone.svg"), "utf8");
const semCantos = desenho.replace(' rx="112"', "");
/** O desenho a 80% do tamanho fica inteiro no círculo que o Android garante mostrar. */
const redondo = semCantos.replace(/(<rect[^>]+>)([\s\S]+)(<\/svg>)/, '$1<g transform="translate(256 256) scale(.8) translate(-256 -256)">$2</g>$3');
const fita = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"><path fill="#fff" fill-rule="evenodd" d="M14 18h68a10 10 0 0 1 10 10v40a10 10 0 0 1-10 10H14A10 10 0 0 1 4 68V28a10 10 0 0 1 10-10Zm9 9v7h50v-7ZM30 43a12 12 0 1 0 0 24a12 12 0 1 0 0-24Zm36 0a12 12 0 1 0 0 24a12 12 0 1 0 0-24Z"/></svg>';

(async () => {
  const navegador = await chromium.launch();
  const pagina = await navegador.newPage();
  for (const [arquivo, lado, svg] of [["icone-192.png", 192, desenho], ["icone-512.png", 512, desenho], ["icone-redondo-512.png", 512, redondo], ["icone-180.png", 180, semCantos], ["aviso.png", 96, fita]]) {
    await pagina.setViewportSize({ width: lado, height: lado });
    await pagina.setContent(`<style>*{margin:0}svg{display:block;width:${lado}px;height:${lado}px}</style>${svg}`);
    await pagina.screenshot({ path: join(pasta, arquivo), omitBackground: true });
  }
  await navegador.close();
})();
