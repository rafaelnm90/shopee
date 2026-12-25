/**
 * O que faz o app abrir na hora e sem internet: a casca dele fica guardada no celular, por versão, e os pôsteres vão
 * sendo guardados conforme aparecem. A VERSAO e a marca de cada arquivo saem do ferramentas/versao.mjs: mudou qualquer um,
 * muda ela, e o celular troca a casca inteira na próxima abertura.
 */

const VERSAO = "9c609327bf";
const CASCA = `casca-${VERSAO}`;
const POSTERES = "posteres";
const LIMITE_DE_POSTERES = 500;
const ARQUIVOS = {
  "/": "sha256-2O8A8USFB6x/+uLLkJcjPrY3cmctvPPXM/Lee6Yil9M=",
  "/app.js": "sha256-m3EfeVYvYUHCUnpL5d+0jlgAGZ6iqIdLOX73cs8PQG4=",
  "/js/base.js": "sha256-sBIsXm1ICEPy8zwr23SKWOn+JKWL/h7Ag2MANwPaVgQ=",
  "/js/busca.js": "sha256-B+nVmdYn/LEoG9jo/6+k6U+oN9/VZAy6g2HPem0XKTo=",
  "/js/capa.js": "sha256-JVSeW8SJ5jnbkNXExZMU0UkAe5wSO4NMBh1VjQxKIDE=",
  "/js/claude.js": "sha256-rFhW+R8hvFEknrL13AiHlEnjT3fq+IUlYKEQ5x4yC38=",
  "/js/episodios.js": "sha256-xeyyh92q+mU7bPuI4KiKqK+LwAhWGdz1BAl/w1U5HTs=",
  "/js/ficha.js": "sha256-7Bk4Gb6GOugVF1dZrSyTo2Sur5I5ynThNlvTHOrlLFY=",
  "/js/ficha_episodios.js": "sha256-ANXqhVHTFrbYNE/mRaif2dcWAqtsJcJb2e1F8SgBQP8=",
  "/js/filtros.js": "sha256-7XLksH/hctgjCIXQRUVgdJJRGnDgHNJzukrkzDKP8fo=",
  "/js/generos.js": "sha256-VVC790YxR2xbNoT/bSQAigPJXjG4Z6tPstfEyN7fYRI=",
  "/js/guarda.js": "sha256-aAcMxaj1LF+P0o0FP2oNCyzab5tLJ0ftcon/7c8w78M=",
  "/js/nucleo.js": "sha256-NLf4by4oK4SDf05qNQx91T/1rXH86hNKwQ5dDOgBzEs=",
  "/js/originais.js": "sha256-X+Duh67TaaeOr/eHVcVTWWuL3hCXsiTjdvL0ljHGcI8=",
  "/js/paginas.js": "sha256-+osAyIKCSfPgZ5LSE/A3sBh8vtsrWXcmuhQn1yFSF0I=",
  "/js/pecas.js": "sha256-Ig5U6L+H6Y3MMduPsQgVkDLaO9nMhSVnwrvuoN7G3U4=",
  "/js/pergunta.js": "sha256-3bKxOCq6keCjA8X85tc1jRIdVbYrHZRcLGEG9yGB3iQ=",
  "/js/porta.js": "sha256-Ij8EeIf4VLi419/6wBtcODpgt+vQHratnah3ZX4dmH4=",
  "/js/servicos.js": "sha256-0yCPN6GKpnsZ2F78srwseLSqmHdO8rSzvlFFvorM2jE=",
  "/js/servidor.js": "sha256-n06uYf5EnWGcBaVjTPhJExUYkHIOrkYH6gYyUVqJmKA=",
  "/js/streamings.js": "sha256-7mB/hD8g4JzPNM3Vgz3rtvemFRT3Zc+cDd4MHnKV/6I=",
  "/js/sugestoes.js": "sha256-cWm9NmDK/l+oAWpdZJs3nE9VAlHY+nNM2qWcaxlCb24=",
  "/js/tela_ajustes.js": "sha256-a2hL0TCC4707A+KjIQznTvgDQDDYk5urmQHk7LjQyN8=",
  "/js/tela_catalogos.js": "sha256-nxa30Q+FoUM264Q4orBYE/3bg73jcGZHfqgi0TCuMCE=",
  "/js/tela_estante.js": "sha256-hO+zB0l1tApbv6FxHEh95WWDkvuhn4xmcmYeId7c/b0=",
  "/js/tela_lista.js": "sha256-zKX1f4QZfUHJvvzuFzKDLAHhC1SSYFeTfmKhJ2eB2uw=",
  "/js/tela_sorteio.js": "sha256-9e3rbDnrQg525n9ORsGd20FBZzAa3vEBMP/07vyhjqE=",
  "/js/titulo.js": "sha256-gyAWZLUM3L23Sm7uKj1fph8gWcKB4YgARG5D2vfM7k4=",
  "/js/tmdb.js": "sha256-3z2txp35+ZIKP6c55bhDcZT1QP2R2ZossZ1UAFW8SUE=",
  "/js/trilho.js": "sha256-8ZmjEaK7gEc2JPBiXLPEGSWedbK3mW3gmrE4ehaxgd0=",
  "/js/vendo.js": "sha256-5F5MYcuwGAOce405HJXZ4VnynFh6l1KLicJ+6sp0k2k=",
  "/estilo.css": "sha256-0wMwRJwwDoOvnd+fNlsxhd9flXAwjs+cn/2vKJxt2n4=",
  "/fontes/archivo.woff2": "sha256-46KOreIakAxxVaJHdX9LKDTAe7fvB61++lXOuqwej14=",
  "/fontes/neon.woff2": "sha256-U4qP1tdWjr7vUrvdBLQ1KETybVGXSoCubtj4ol+91AI=",
  "/icones/icone.svg": "sha256-uyTUc3rrp5+u+pAW+7WHaDPOhCUI0NtkCc2A4h1A4L8=",
  "/icones/icone-192.png": "sha256-BT9ueJZZ6TBqwcNPiyBvA7vFe7Mrqjyxa8hsbUQFgOE=",
  "/manifest.webmanifest": "sha256-dYl4Bpikm0PL2oA8CzokzT22zGxowZ9LosIvpGtAo3k=",
};

/**
 * A casca nova entra inteira ou não entra. Por alguns segundos depois de uma publicação, a Cloudflare entrega arquivos das
 * duas versões, e uma casca misturada não abriria mais: o arquivo que não tem a marca desta versão desfaz a troca, e o
 * celular segue com a casca que já tem até a próxima abertura.
 */
self.addEventListener("install", (evento) => {
  evento.waitUntil(caches.open(CASCA)
    .then((copia) => copia.addAll(Object.entries(ARQUIVOS).map(([arquivo, integrity]) => new Request(arquivo, { cache: "reload", integrity }))))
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
