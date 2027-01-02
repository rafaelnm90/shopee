/**
 * Peças pequenas que todas as telas usam: montar elementos, ícones, formatos e o aviso do rodapé.
 * Todo texto que vem de fora (TMDB, Claude, o que a pessoa digita) entra como texto, nunca como HTML.
 */

const SVG = "http://www.w3.org/2000/svg";

/** A frase em que "T1 E3" não se parte entre duas linhas. */
export const semPartir = (frase) => frase.replace(/\bT(\d+) E(?=\d)/g, "T$1\u00a0E");

/** Monta um elemento. `estilo` recebe propriedades de CSS, `dados` vira data-*, e "onclick" liga o clique. */
export function h(nome, props, ...filhos) {
  const el = nome === "svg" ? document.createElementNS(SVG, nome) : document.createElement(nome);
  for (const [chave, valor] of Object.entries(props || {})) {
    if (valor == null || valor === false) continue;
    if (chave === "estilo") for (const [p, v] of Object.entries(valor)) el.style.setProperty(p, v);
    else if (chave === "dados") Object.assign(el.dataset, valor);
    else if (chave.startsWith("on")) el.addEventListener(chave.slice(2), valor);
    else el.setAttribute(chave, valor === true ? "" : valor);
  }
  el.append(...filhos.flat(Infinity).filter((f) => f != null && f !== false).map((f) => (typeof f === "string" ? semPartir(f) : f)));
  return el;
}

/** Troca os filhos de `el` sem mexer nos que já estão iguais no lugar: o botão refeito embaixo do dedo da pessoa perde o toque. */
export function trocarFilhos(el, novos) {
  novos.forEach((novo, i) => {
    const antigo = el.childNodes[i];
    if (!antigo) el.append(novo);
    else if (!antigo.isEqualNode(novo)) antigo.replaceWith(novo);
  });
  while (el.childNodes.length > novos.length) el.lastChild.remove();
}

const TRACOS = {
  busca: "M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM15.3 15.3 20 20",
  ajustes: "M4 7h9M17 7h3M4 17h3M11 17h9M13 4.5v5M7 14.5v5",
  lista: "M4 4.5h4.5V17H4zM10.5 4.5H15V17h-4.5zM17 5.8l3.4-.9 2.6 11.2-3.3.8zM2.5 20.5h19",
  catalogos: "M3.5 5h17v11.5h-17zM8.5 20h7M12 16.5V20",
  mais: "M12 5v14M5 12h14",
  feito: "m5 12.5 4.5 4.5L19 7.5",
  voltar: "M14.5 5 7.5 12l7 7",
  antes: "M20 12H5M11 6l-6 6 6 6",
  depois: "M4 12h15M13 6l6 6-6 6",
  entrar: "M9.5 5l7 7-7 7",
  fechar: "M6 6l12 12M18 6 6 18",
  abrir: "M13 5h6v6M19 5l-8.5 8.5M17 14v5H5V7h5",
  tocar: "M8 5.5v13l10.5-6.5z",
  copiar: "M9 9h10v11H9zM15 9V4H5v11h4",
  baixar: "M12 4v11M7.5 11 12 15.5 16.5 11M5 20h14",
  olho: "M2.8 12S6.5 6 12 6s9.2 6 9.2 6-3.7 6-9.2 6-9.2-6-9.2-6ZM12 9.4a2.6 2.6 0 1 0 0 5.2 2.6 2.6 0 0 0 0-5.2Z",
  lapis: "m5 19 .8-4L16 4.8l3.2 3.2L9 18.2zM13.6 7.2l3.2 3.2",
  girar: "M5 12a7 7 0 0 1 12.2-4.7L19.5 9M19.5 4.5V9H15M19 12a7 7 0 0 1-12.2 4.7L4.5 15M4.5 19.5V15H9",
  gostei: "M4 10.5h3.5v9H4zM7.5 11l4-7.5c1.5 0 2.4 1.1 2.1 2.5l-.8 3.5h5.4c1.3 0 2.2 1.2 1.9 2.4l-1.5 6c-.3 1-1.1 1.6-2.1 1.6h-9",
  "nao-gostei": "M4 13.5h3.5v-9H4zM7.5 13l4 7.5c1.5 0 2.4-1.1 2.1-2.5l-.8-3.5h5.4c1.3 0 2.2-1.2 1.9-2.4l-1.5-6c-.3-1-1.1-1.6-2.1-1.6h-9",
};

/** Ícone de traço, na cor do texto. O dado do sorteio tem pintas cheias, por isso é desenhado à parte. */
export function icone(nome) {
  const svg = h("svg", { viewBox: "0 0 24 24", "aria-hidden": "true", class: "icone" });
  const traco = (d) => {
    const p = document.createElementNS(SVG, "path");
    p.setAttribute("d", d);
    return p;
  };
  if (nome === "dado") {
    svg.append(traco("M7 3.5h10A3.5 3.5 0 0 1 20.5 7v10a3.5 3.5 0 0 1-3.5 3.5H7A3.5 3.5 0 0 1 3.5 17V7A3.5 3.5 0 0 1 7 3.5Z"));
    for (const [x, y] of [[8.3, 8.3], [15.7, 8.3], [12, 12], [8.3, 15.7], [15.7, 15.7]]) {
      const pinta = document.createElementNS(SVG, "circle");
      pinta.setAttribute("cx", x);
      pinta.setAttribute("cy", y);
      pinta.setAttribute("r", 1.35);
      pinta.setAttribute("class", "cheio");
      svg.append(pinta);
    }
    return svg;
  }
  svg.append(traco(TRACOS[nome]));
  return svg;
}

export const maiuscula = (frase) => frase.charAt(0).toUpperCase() + frase.slice(1);

/** Os nomes numa frase: "A", "A e B", "A, B e C". */
export const juntos = (nomes) => [nomes.slice(0, -1).join(", "), nomes.at(-1)].filter(Boolean).join(" e ");

/** Texto sem acento, sem pontuação e em minúsculas, para comparar nomes ("Ação!" e "acao" são iguais). */
export function normalizar(texto) {
  return String(texto ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

/** Um nome que a pessoa escreveu, numa linha só, sem espaço sobrando e com no máximo `limite` letras; "" para o que não é texto. */
export const umaLinha = (texto, limite) => (typeof texto === "string" ? texto.replace(/\s+/g, " ").trim().slice(0, limite).trim() : "");

/** O id de um título que não veio do TMDB: "claude-duna-2021". Só letras sem acento, números e hífen. */
export function idDoNome(origem, titulo, ano) {
  const nome = normalizar(titulo).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
  return [origem, nome || Date.now().toString(36), ano].filter(Boolean).join("-");
}

/**
 * O erro de busca que as telas sabem explicar. O `motivo` é uma palavra: "chave", "rede", "limite"... Em `veio`, quando há, o
 * número que o serviço de fora respondeu.
 */
export class ErroDaFonte extends Error {
  constructor(motivo, veio) {
    super(motivo);
    this.motivo = motivo;
    this.veio = veio;
  }
}

/** Com menos minutos que isto, não é um filme: é o curta que passou junto de outro, ou um especial. */
export const MENOR_FILME = 40;
export const nomeDoTipo = ({ tipo, duracao }) => (tipo === "serie" ? "Série" : duracao > 0 && duracao < MENOR_FILME ? "Curta" : "Filme");

/** 155 vira "2h35"; 45 vira "45 min". */
export function duracao(minutos) {
  if (!minutos) return "";
  const horas = Math.floor(minutos / 60);
  const resto = minutos % 60;
  if (!horas) return `${resto} min`;
  return resto ? `${horas}h${String(resto).padStart(2, "0")}` : `${horas}h`;
}

export const nota = (valor) => (valor ? valor.toFixed(1).replace(".", ",") : "");

export function plural(quantos, um, varios) {
  return `${quantos.toLocaleString("pt-BR")} ${quantos === 1 ? um : varios}`;
}

/** A linha curta do título: "2021 · Filme · 2h35" ou "2019 · Série · 5 temporadas". */
export function linhaCurta(t, { comTipo = true } = {}) {
  const tamanho = t.tipo === "serie" ? (t.temporadas ? plural(t.temporadas, "temporada", "temporadas") : "") : duracao(t.duracao);
  return [t.ano, comTipo && nomeDoTipo(t), tamanho].filter(Boolean).join(" · ");
}

/** A data de hoje no relógio da pessoa, em AAAA-MM-DD (o toISOString daria o dia de Londres). */
export function hoje(agora = new Date()) {
  const dois = (n) => String(n).padStart(2, "0");
  return `${agora.getFullYear()}-${dois(agora.getMonth() + 1)}-${dois(agora.getDate())}`;
}

export function quando(ms) {
  return new Date(ms).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" });
}

/** "2027-01-07" vira "07/01", com o ano quando faltam mais de seis meses. */
export function diaMarcado(data, agora = Date.now()) {
  const dia = new Date(`${data}T12:00:00`);
  const longe = dia - agora > 183 * 24 * 60 * 60 * 1000;
  return dia.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", ...(longe && { year: "numeric" }) });
}

/** Quando algo sai, numa frase: "hoje" ou "em 07/01". */
export const noDia = (data) => (data === hoje() ? "hoje" : `em ${diaMarcado(data)}`);
/** Até que dia algo fica: "até hoje", "até amanhã" ou "até 28/02". */
export function ateODia(ms) {
  const dia = hoje(new Date(ms));
  const amanha = new Date();
  amanha.setDate(amanha.getDate() + 1);
  return dia === hoje() ? "até hoje" : dia === hoje(amanha) ? "até amanhã" : `até ${diaMarcado(dia)}`;
}
/** O dia de um mês em poucas letras: "em março" ou, do outro ano em diante, "em 2029". */
export const noMes = (data) => (data.slice(0, 4) > hoje().slice(0, 4) ? `em ${data.slice(0, 4)}`
  : `em ${new Date(`${data}T12:00:00`).toLocaleDateString("pt-BR", { month: "long" })}`);

/** A hora como se fala: "às 22h35", "à 1h", "à 0h10". */
export function asHoras(ms) {
  const quando = new Date(ms);
  const minutos = quando.getMinutes();
  return `${quando.getHours() < 2 ? "à" : "às"} ${quando.getHours()}h${minutos ? String(minutos).padStart(2, "0") : ""}`;
}

/** Quando algo foi feito, numa frase: "hoje, às 22h35" ou "em 24/12". */
export const quandoFoi = (ms) => (hoje(new Date(ms)) === hoje() ? `hoje, ${asHoras(ms)}` : `em ${quando(ms)}`);

export const esperar = (ms) => new Promise((pronto) => setTimeout(pronto, ms));

export const semMovimento = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

let relogioDoAviso;

/** O aviso do rodapé, que some sozinho. `acao` é [rótulo, função], como o Desfazer. */
export function avisar(texto, acao) {
  const caixa = document.getElementById("aviso");
  // O toque seguinte em qualquer outro lugar tira o aviso, que senão cobriria por uns segundos o que está embaixo dele.
  if (!relogioDoAviso) document.addEventListener("click", (evento) => (caixa.hidden ||= !caixa.contains(evento.target)), { capture: true });
  clearTimeout(relogioDoAviso);
  const desfazer = acao && h("button", {
    type: "button",
    onclick: () => {
      caixa.hidden = true;
      acao[1]();
    },
  }, acao[0]);
  // O replaceChildren escreveria "undefined" no lugar do botão que não existe.
  caixa.replaceChildren(h("span", null, texto), ...(desfazer ? [desfazer] : []));
  caixa.hidden = false;
  relogioDoAviso = setTimeout(() => (caixa.hidden = true), acao ? 7000 : 4000);
}
