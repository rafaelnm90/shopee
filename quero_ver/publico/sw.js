/**
 * O que faz o app abrir na hora e sem internet: a casca dele fica guardada no celular, por versão, e os pôsteres vão
 * sendo guardados conforme aparecem. A VERSAO é calculada pelo ferramentas/versao.mjs a partir dos próprios arquivos:
 * mudou qualquer um, muda ela, e o celular troca a casca inteira na próxima abertura.
 */

const VERSAO = "fe3a3fb8e9";
const CASCA = `casca-${VERSAO}`;
const POSTERES = "posteres";
const LIMITE_DE_POSTERES = 500;
const ARQUIVOS = [
  "/",
  "/app.js",
  "/js/base.js",
  "/js/busca.js",
  "/js/capa.js",
  "/js/claude.js",
  "/js/episodios.js",
  "/js/ficha.js",
  "/js/ficha_episodios.js",
  "/js/filtros.js",
  "/js/generos.js",
  "/js/guarda.js",
  "/js/nucleo.js",
  "/js/originais.js",
  "/js/paginas.js",
  "/js/pecas.js",
  "/js/pergunta.js",
  "/js/porta.js",
  "/js/servicos.js",
  "/js/servidor.js",
  "/js/streamings.js",
  "/js/sugestoes.js",
  "/js/tela_ajustes.js",
  "/js/tela_catalogos.js",
  "/js/tela_estante.js",
  "/js/tela_lista.js",
  "/js/tela_sorteio.js",
  "/js/titulo.js",
  "/js/tmdb.js",
  "/js/trilho.js",
  "/js/vendo.js",
  "/estilo.css",
  "/fontes/archivo.woff2",
  "/fontes/neon.woff2",
  "/icones/icone.svg",
  "/icones/icone-192.png",
  "/manifest.webmanifest",
];

self.addEventListener("install", (evento) => {
  evento.waitUntil(caches.open(CASCA)
    .then((copia) => copia.addAll(ARQUIVOS.map((arquivo) => new Request(arquivo, { cache: "reload" }))))
    .then(() => self.skipWaiting()));
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(caches.keys()
    .then((nomes) => Promise.all(nomes.filter((n) => n.startsWith("casca-") && n !== CASCA).map((n) => caches.delete(n))))
    .then(() => self.clients.claim()));
});

async function daCasca(pedido) {
  const pagina = pedido.mode === "navigate";
  const guardado = await caches.match(pagina ? "/" : pedido, { cacheName: CASCA, ignoreSearch: pagina });
  return guardado || fetch(pedido);
}

async function doPoster(pedido) {
  const copia = await caches.open(POSTERES);
  const guardado = await copia.match(pedido);
  if (guardado) return guardado;
  const resposta = await fetch(pedido);
  if (resposta.ok) {
    await copia.put(pedido, resposta.clone());
    const todos = await copia.keys();
    await Promise.all(todos.slice(0, Math.max(0, todos.length - LIMITE_DE_POSTERES)).map((velho) => copia.delete(velho)));
  }
  return resposta;
}

self.addEventListener("fetch", (evento) => {
  const { request: pedido } = evento;
  const url = new URL(pedido.url);
  if (pedido.method !== "GET") return;
  if (url.hostname === "image.tmdb.org") evento.respondWith(doPoster(pedido));
  // A lista e o TMDB passam direto: quem cuida do sem internet, ali, é a guarda do app.
  else if (url.origin === location.origin && !url.pathname.startsWith("/api/")) evento.respondWith(daCasca(pedido));
});
