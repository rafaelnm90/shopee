/**
 * A caixinha de cada título, como as da locadora: a lombada com o nome, a etiqueta de filme, curta ou série e a capa. A capa é o
 * pôster do TMDB, a original que veio com o app ou, sem elas (cadastro à mão, busca pelo Claude, sem internet), uma
 * desenhada aqui. A desenhada segue os cartazes de tipo de madeira: cada linha do título cresce até encher a largura, em
 * cima de um desenho do gênero (a lua com dentes do terror, o planeta da ficção científica).
 */

import { h, nomeDoTipo, normalizar } from "./base.js";
import { capaOriginal } from "./originais.js";

export const IMAGENS = "https://image.tmdb.org/t/p/";

/** Largura das letras, em centésimos do corpo (medida nos arquivos das fontes). A das capas: a Archivo na largura 62, peso 800. */
const DA_CAPA = {
  A: 50, B: 48, C: 50, D: 50, E: 45, F: 40, G: 53, H: 50, I: 24, J: 43, K: 50, L: 41, M: 68, N: 51, O: 54, P: 47, Q: 54,
  R: 50, S: 45, T: 46, U: 50, V: 47, W: 70, X: 49, Y: 48, Z: 46, 0: 43, 1: 36, 2: 42, 3: 42, 4: 41, 5: 43, 6: 43, 7: 38,
  8: 42, 9: 43, " ": 12, "-": 24, "–": 31, ":": 22, ".": 21, ",": 21, "…": 64, "!": 26, "?": 41, "'": 20, "’": 20, '"': 36,
  "“": 35, "”": 35, "&": 53, "/": 27, "(": 37, ")": 37, "+": 51, "#": 48, "º": 28, "ª": 30, outra: 100,
};
/** A do letreiro: a Tilt Neon. */
export const DO_NEON = {
  A: 65, B: 54, C: 60, D: 66, E: 52, F: 50, G: 65, H: 69, I: 27, J: 45, K: 59, L: 50, M: 81, N: 69, O: 73, P: 56, Q: 73,
  R: 60, S: 52, T: 50, U: 67, V: 62, W: 89, X: 62, Y: 58, Z: 60, 0: 59, 1: 34, 2: 50, 3: 49, 4: 52, 5: 50, 6: 53, 7: 48,
  8: 54, 9: 53, " ": 22, "-": 34, "–": 56, ":": 26, ".": 26, ",": 27, "…": 78, "!": 26, "?": 51, "'": 30, "’": 28, '"': 50,
  "“": 47, "”": 47, "&": 63, "/": 49, "(": 45, ")": 45, "+": 54, "#": 70, "º": 49, "ª": 50, outra: 100,
};

/** Tudo em cqw, os centésimos da largura da capa: a mesma capa serve da miniatura à tela cheia. */
const LARGURA_UTIL = 86;
const ALTURA_UTIL = 78;
const MAIOR_CORPO = 46;

export function larguraDoTexto(texto, letras = DA_CAPA) {
  let soma = 0;
  for (const letra of texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "")) soma += letras[letra] ?? letras.outra;
  return soma / 100;
}

/** O acento da maiúscula precisa de espaço em cima, senão encosta na linha de antes. */
const alturaDaLinha = (texto) => (/[ÀÁÂÃÉÊÍÓÔÕÚÜÑ]/.test(texto) ? 0.92 : 0.78);

/** Reparte as palavras em `quantas` linhas seguidas, deixando a mais larga delas o menor possível. */
export function repartir(palavras, quantas, letras = DA_CAPA) {
  const larguras = palavras.map((p) => larguraDoTexto(p, letras));
  const trecho = (de, ate) => larguras.slice(de, ate).reduce((a, b) => a + b, 0) + ((ate - de - 1) * letras[" "]) / 100;
  const melhor = Array.from({ length: quantas + 1 }, () => Array(palavras.length + 1).fill(null));
  melhor[0][0] = { pior: 0, corte: 0 };
  for (let k = 1; k <= quantas; k++)
    for (let ate = k; ate <= palavras.length; ate++)
      for (let de = k - 1; de < ate; de++) {
        const antes = melhor[k - 1][de];
        if (!antes) continue;
        const pior = Math.max(antes.pior, trecho(de, ate));
        if (!melhor[k][ate] || pior < melhor[k][ate].pior) melhor[k][ate] = { pior, corte: de };
      }
  const linhas = [];
  for (let k = quantas, ate = palavras.length; k > 0; k--) {
    const { corte } = melhor[k][ate];
    linhas.unshift(palavras.slice(corte, ate).join(" "));
    ate = corte;
  }
  return linhas;
}

/** As linhas do título na capa e o corpo de cada uma: das repartições que cabem, a que mais enche a área. */
export function linhasDaCapa(titulo) {
  const palavras = String(titulo).toUpperCase().split(/\s+/).filter(Boolean).slice(0, 16);
  if (!palavras.length) return [];
  let melhor = null;
  for (let quantas = 1; quantas <= Math.min(7, palavras.length); quantas++) {
    const linhas = repartir(palavras, quantas).map((texto) => {
      const largura = larguraDoTexto(texto);
      return { texto, largura, altura: alturaDaLinha(texto), corpo: Math.min(MAIOR_CORPO, LARGURA_UTIL / largura) };
    });
    const total = linhas.reduce((soma, l) => soma + l.corpo * l.altura, 0);
    const escala = Math.min(1, ALTURA_UTIL / total);
    for (const l of linhas) l.corpo = Math.round(l.corpo * escala * 10) / 10;
    const area = linhas.reduce((soma, l) => soma + l.corpo * l.corpo * l.largura, 0);
    if (!melhor || area > melhor.area) melhor = { area, linhas };
  }
  return melhor.linhas;
}

const circulo = (x, y, r, resto = "") => `<circle cx="${x}" cy="${y}" r="${r}" ${resto}/>`;
const fio = (d, grossura, { cor = "--forma", resto = "" } = {}) => `<path d="${d}" fill="none" stroke="var(${cor})" stroke-width="${grossura}" ${resto}/>`;
const SEGUNDA = 'fill="var(--forma2)"';
const NO_FUNDO = 'fill="var(--fundo)"';

function raios() {
  let d = "";
  for (let i = 0; i < 14; i++) {
    const a = (i / 14) * Math.PI * 2;
    const ponto = (angulo, r) => `${(100 + Math.cos(angulo) * r).toFixed(1)} ${(88 + Math.sin(angulo) * r).toFixed(1)}`;
    d += `M${ponto(a, 26)}L${ponto(a - 0.12, 190)}L${ponto(a + 0.12, 190)}Z`;
  }
  return `<path d="${d}"/>${circulo(100, 88, 24, SEGUNDA)}`;
}

function espiral() {
  let d = "";
  for (let i = 0; i <= 150; i++) {
    const a = (i / 150) * Math.PI * 9;
    const r = 3 + i * 0.52;
    d += `${i ? "L" : "M"}${(100 + Math.cos(a) * r).toFixed(1)} ${(84 + Math.sin(a) * r).toFixed(1)}`;
  }
  return fio(d, 6);
}

const estrela = (x, y, r) => `<path d="M${x} ${y - r}Q${x} ${y} ${x + r} ${y}Q${x} ${y} ${x} ${y + r}Q${x} ${y} ${x - r} ${y}Q${x} ${y} ${x} ${y - r}Z" ${SEGUNDA}/>`;

/** O desenho de cada gênero, na parte de cima de uma folha de 200 x 300. São textos fixos daqui, nunca dado de fora. */
const DESENHOS = {
  acao: raios(),
  aventura: `${circulo(142, 58, 27, SEGUNDA)}<path d="M-12 178 70 58l42 62 28-34 72 92Z"/>`,
  animacao: `${circulo(64, 74, 46)}${circulo(142, 46, 25, SEGUNDA)}${circulo(150, 122, 33)}${circulo(96, 146, 14, SEGUNDA)}`,
  comedia: `${circulo(66, 58, 13, SEGUNDA)}${circulo(134, 58, 13, SEGUNDA)}${fio("M38 90Q100 178 162 90", 17, { resto: 'stroke-linecap="round"' })}`,
  crime: `${[18, 40, 62, 84, 106, 128, 150].map((y, i) => `<rect x="${i * 5}" y="${y}" width="200" height="11"/>`).join("")}${circulo(128, 86, 34, SEGUNDA)}`,
  documentario: `${fio("M100 22a62 62 0 1 0 .1 0Z", 11)}${fio("M100 48a36 36 0 1 0 .1 0Z", 9)}${circulo(100, 84, 15, SEGUNDA)}`,
  drama: `<path d="M26 142a74 74 0 0 1 148 0Z"/><rect x="26" y="150" width="148" height="6" ${SEGUNDA}/><rect x="50" y="163" width="100" height="6" ${SEGUNDA}/>`,
  familia: `<path d="M34 164V90l66-56 66 56v74Z"/><path d="M82 164v-40h36v40Z" ${SEGUNDA}/>${circulo(100, 88, 11, NO_FUNDO)}`,
  fantasia: `<path d="M118 22a66 66 0 1 0 42 112A54 54 0 0 1 118 22Z"/>${estrela(150, 56, 15)}${estrela(128, 98, 9)}${estrela(172, 92, 7)}`,
  faroeste: `${circulo(104, 82, 46, SEGUNDA)}<path d="M-4 178v-44h38l9-22h42l9 22h44l12-34h54v78Z"/>`,
  ficcao: `${circulo(100, 86, 43)}<ellipse cx="100" cy="86" rx="88" ry="19" fill="none" stroke="var(--forma2)" stroke-width="8" transform="rotate(-20 100 86)"/><path d="M58.5 97.5A43 43 0 0 1 139 68.6Z"/>${circulo(34, 32, 3, SEGUNDA)}${circulo(168, 146, 4, SEGUNDA)}${circulo(158, 24, 3, SEGUNDA)}`,
  guerra: `${fio("M46 84l54-46 54 46", 17)}${fio("M46 118l54-46 54 46", 17)}${fio("M46 152l54-46 54 46", 17, { cor: "--forma2" })}`,
  historia: `<path d="M28 62 100 24l72 38Z"/>${[40, 70, 112, 142].map((x) => `<rect x="${x}" y="72" width="18" height="70" ${SEGUNDA}/>`).join("")}<rect x="28" y="150" width="144" height="14"/>`,
  misterio: `${circulo(100, 66, 37)}<path d="M80 92h40l16 74H64Z"/>`,
  musica: `${circulo(100, 86, 66)}${fio("M100 38a48 48 0 1 0 .1 0Z", 2.5, { cor: "--fundo" })}${fio("M100 50a36 36 0 1 0 .1 0Z", 2.5, { cor: "--fundo" })}${circulo(100, 86, 22, SEGUNDA)}${circulo(100, 86, 5, NO_FUNDO)}`,
  romance: `${circulo(76, 84, 49)}${circulo(126, 84, 49, `${SEGUNDA} opacity=".82"`)}`,
  suspense: espiral(),
  terror: `${circulo(104, 82, 47, SEGUNDA)}<path d="M-2-2h204v50l-20 34-20-34-20 34-20-34-20 34-20-34-20 34-20-34-20 34-22-34ZM-2 178v-24l20-26 20 26 20-26 20 26 20-26 20 26 20-26 20 26 20-26 22 26v24Z"/>`,
  feixe: `<path d="M38 96 206 6v166Z" opacity=".92"/>${circulo(36, 98, 19, SEGUNDA)}<rect x="-2" y="80" width="34" height="37" ${SEGUNDA}/>`,
};

/** Por gênero: o desenho e as cores [fundo, forma, segunda forma, letra]. Duas versões, para dois dramas não ficarem iguais. */
const CARTAZES = {
  "Ação": ["acao", ["#d93a26", "#ffb238", "#1c0a13", "#fff8ee"], ["#ffb52e", "#e2442f", "#1c0a13", "#1c0a13"]],
  "Animação": ["animacao", ["#ffd23f", "#ff5f7e", "#1aa6a6", "#2a0f3a"], ["#2ec4b6", "#ffd23f", "#ff5f7e", "#0d2f2c"]],
  "Aventura": ["aventura", ["#1c6e66", "#f3c64e", "#ff7a4d", "#fff8ee"], ["#f2b84b", "#7a3b1e", "#fff3d6", "#2a1206"]],
  "Comédia": ["comedia", ["#ffbe0b", "#d62839", "#23101a", "#23101a"], ["#ff8fa3", "#6a0f2d", "#fff3d6", "#3d0719"]],
  "Crime": ["crime", ["#20242e", "#8d96a8", "#e8c547", "#f4f1ea"], ["#3b1f2b", "#b9838f", "#f4e3c1", "#fff8ee"]],
  "Documentário": ["documentario", ["#dfe5dc", "#2f5d62", "#d1495b", "#17302f"], ["#264653", "#e9c46a", "#e76f51", "#fdf6e3"]],
  "Drama": ["drama", ["#28448c", "#f59e8b", "#ffd9c7", "#ffffff"], ["#efe3d0", "#c2452d", "#3b2a4a", "#33203f"]],
  "Família": ["familia", ["#7bcbd1", "#fff8ee", "#e4572e", "#0f3b42"], ["#f9c74f", "#2a6f97", "#f94144", "#1d2f3f"]],
  "Fantasia": ["fantasia", ["#3f2b7b", "#f7d774", "#ff9fb2", "#fff8ee"], ["#0f5c4c", "#d9f2b4", "#ffd166", "#f4ffe8"]],
  "Faroeste": ["faroeste", ["#e39b54", "#7a2e12", "#f7e1b5", "#3b1206"], ["#7a2e12", "#2c0f07", "#f0a04b", "#ffe9c9"]],
  "Ficção científica": ["ficcao", ["#0e2c47", "#ff8f6b", "#cfe8ff", "#f2f8ff"], ["#c9d6df", "#173f5f", "#ed553b", "#11293d"]],
  "Guerra": ["guerra", ["#5d6248", "#d8cfa7", "#c4441c", "#fbf7e4"], ["#c9b88f", "#4b4a32", "#a4301a", "#2c2a17"]],
  "História": ["historia", ["#8d2f23", "#f0d9a8", "#e0a95c", "#fff3da"], ["#e9d8b4", "#6b3e26", "#b5651d", "#3a1f10"]],
  "Mistério": ["misterio", ["#0f3d3e", "#e8c547", "#e8c547", "#f6efd2"], ["#4b2840", "#f2a65a", "#f2a65a", "#ffeede"]],
  "Música": ["musica", ["#ff5c8a", "#23102b", "#ffe066", "#2a0716"], ["#119da4", "#0c2230", "#ffc857", "#f3fdfd"]],
  "Romance": ["romance", ["#f7b2c0", "#d7263d", "#ff7f50", "#4a0a1c"], ["#8c1c3f", "#ff9eb0", "#ffd3b5", "#fff0f3"]],
  "Suspense": ["suspense", ["#d62828", "#1c0a13", "#1c0a13", "#fff8ee"], ["#e8dccb", "#b3261e", "#b3261e", "#2a1016"]],
  "Terror": ["terror", ["#5c0f1a", "#0d0609", "#f2e6d8", "#fff1e6"], ["#17301f", "#050a07", "#c8f08f", "#eaffd8"]],
};
const SEM_GENERO = ["feixe", ["#4a2038", "#ffe2ad", "#ff5436", "#fff8ee"], ["#17494d", "#fdf0d5", "#ff7a59", "#f3fbfa"]];

function semente(texto) {
  let soma = 7;
  for (const letra of normalizar(texto)) soma = (soma * 31 + letra.codePointAt(0)) >>> 0;
  return soma;
}

/** A capa sem pôster. O desenho e as cores vêm do gênero e do nome: o mesmo título sai sempre igual. */
function capaDesenhada(t) {
  const [desenho, ...versoes] = CARTAZES[(t.generos || []).find((g) => CARTAZES[g])] || SEM_GENERO;
  const sorte = semente(t.titulo);
  const [fundo, forma, forma2, letra] = versoes[sorte % versoes.length];
  const folha = h("svg", { viewBox: "0 0 200 300", preserveAspectRatio: "xMidYMin slice", "aria-hidden": "true" });
  folha.innerHTML = `<g fill="var(--forma)"${(sorte >> 3) % 2 ? ' transform="matrix(-1 0 0 1 200 0)"' : ""}>${DESENHOS[desenho]}</g>`;
  return h("span", { class: "capa", estilo: { "--fundo": fundo, "--forma": forma, "--forma2": forma2, "--letra": letra } },
    folha,
    h("span", { class: "capa-nome", "aria-hidden": "true" },
      linhasDaCapa(t.titulo).map((l) => h("span", { estilo: { "font-size": `${l.corpo}cqw`, "line-height": l.altura } }, l.texto))),
  );
}

/** A capa original do título. Sem ela, ou quando a imagem não abre, a desenhada fica no lugar. */
export function cartaz(t, tamanho = "w342") {
  const original = t.poster ? `${IMAGENS}${tamanho}${t.poster}` : capaOriginal(t);
  if (!original) return capaDesenhada(t);
  const imagem = h("img", { alt: "", loading: "lazy", decoding: "async", crossorigin: t.poster && "anonymous" });
  imagem.addEventListener("error", () => imagem.replaceWith(capaDesenhada(t)), { once: true });
  imagem.src = original;
  return imagem;
}

/** O maior corpo do nome na lombada e o comprimento dela, em centésimos da largura da caixinha. */
const LETRA_DA_LOMBADA = 7.4;
const COMPRIDO_DA_LOMBADA = 124;
/** A letra da lombada é a das capas, 30% mais larga e com um respiro entre uma e outra (`.lombada span`, no estilo.css). */
const larguraNaLombada = (nome) => larguraDoTexto(nome) * 1.3 + nome.length * 0.06;

/** A caixinha inteira. O nome já está escrito no cartão que a leva, então a lombada e a etiqueta são só para os olhos. */
export function caixinha(t, tamanho) {
  const nome = t.titulo.toUpperCase();
  const corpo = Math.min(LETRA_DA_LOMBADA, COMPRIDO_DA_LOMBADA / larguraNaLombada(nome));
  return h("span", { class: "caixinha" },
    h("span", { class: "lombada", "aria-hidden": "true" }, h("span", { estilo: { "font-size": `${corpo.toFixed(2)}cqw` } }, nome)),
    h("span", { class: "quadro" }, cartaz(t, tamanho)),
    h("span", { class: `etiqueta ${t.tipo}`, "aria-hidden": "true" }, nomeDoTipo(t)));
}
