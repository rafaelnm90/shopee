/**
 * O que faz o app abrir na hora e sem internet: a casca dele fica guardada no celular, por versão, e os pôsteres vão
 * sendo guardados conforme aparecem. A VERSAO e a marca de cada arquivo saem do ferramentas/versao.mjs: mudou qualquer um,
 * muda ela, e o celular troca a casca inteira. A página que já está aberta passa para a nova pelo js/versao_nova.js.
 */

const VERSAO = "eefc5d90b3";
const CASCA = `casca-${VERSAO}`;
const POSTERES = "posteres";
const LIMITE_DE_POSTERES = 500;
const ARQUIVOS = {
  "/": "sha256-FxLGGeJuhcDHLI1rSBoffeJ87ciUsEKAu9GPeVBZ9Dg=",
  "/app.js": "sha256-5zFgko+dOxabCZGj5zzX+twamnkYgRZcExDOnApge90=",
  "/js/ajudante.js": "sha256-POV5ZxvfUNvh74s6MTFI76+lhygHLJ5o0Kgu7Lxd4ts=",
  "/js/avisos.js": "sha256-mjUJrgrQjDInS8LcbLo4IHTpk+2kpgcLpIMLZqBlAKQ=",
  "/js/base.js": "sha256-cxwJfJU5HF3Sb5/I/JvH5f+aGeJj1PPo67w/vb+RvSE=",
  "/js/busca.js": "sha256-B+nVmdYn/LEoG9jo/6+k6U+oN9/VZAy6g2HPem0XKTo=",
  "/js/capa.js": "sha256-JVSeW8SJ5jnbkNXExZMU0UkAe5wSO4NMBh1VjQxKIDE=",
  "/js/claude.js": "sha256-rFhW+R8hvFEknrL13AiHlEnjT3fq+IUlYKEQ5x4yC38=",
  "/js/episodios.js": "sha256-awqHV8H/Z7XyvGc8vS0FA79C82CjwBJNPHIidsn2QLY=",
  "/js/ficha.js": "sha256-qQOPvwjVvKTGuZ6dCxaSz0MwcHjHniGgbOJKxl9FXNc=",
  "/js/ficha_episodios.js": "sha256-C9NGj9rcED7G6GaKDPAyf3BK5yXLDV101MnDTkRyNeE=",
  "/js/filtros.js": "sha256-DxjZR0xG0JcrLhVmENtqP2epm5bxtOi125hij/rop/A=",
  "/js/generos.js": "sha256-VVC790YxR2xbNoT/bSQAigPJXjG4Z6tPstfEyN7fYRI=",
  "/js/guarda.js": "sha256-52BaXbVWC6Kd29GKVpNRqpCGvui9KNVy/nKJSFb+8vM=",
  "/js/nucleo.js": "sha256-DIfWOul/0Z2XNLY7VLs0hco4KzJFqgnzzU3Vav/buxI=",
  "/js/originais.js": "sha256-X+Duh67TaaeOr/eHVcVTWWuL3hCXsiTjdvL0ljHGcI8=",
  "/js/paginas.js": "sha256-4mIbLJQmOHvGxoRtQm/jowECi23SxSZFkHZEAAklY4M=",
  "/js/pecas.js": "sha256-9deLtvogDvpK2bKWKoPKjySgKZFqkgZkWwo6AkwvFLI=",
  "/js/pergunta.js": "sha256-OmFATKbAyjY31Jbsyk+mb0uNOfuukNSIXNPtHWjXPKU=",
  "/js/porta.js": "sha256-Ij8EeIf4VLi419/6wBtcODpgt+vQHratnah3ZX4dmH4=",
  "/js/servicos.js": "sha256-4ll9Boxyf4W1ADR3fJNf6IcIa3xx3k4U35VD4dGBLWw=",
  "/js/servidor.js": "sha256-TC2a/0wIyusmZ3B3bnkPt8RdW/MpC80h17pIFGfXk7Q=",
  "/js/streamings.js": "sha256-7mB/hD8g4JzPNM3Vgz3rtvemFRT3Zc+cDd4MHnKV/6I=",
  "/js/sugestoes.js": "sha256-cWm9NmDK/l+oAWpdZJs3nE9VAlHY+nNM2qWcaxlCb24=",
  "/js/tela_ajustes.js": "sha256-5tFhvg1dLUPcan5XOcDVH29Cs3SeUs3xhfMbKNMSZOQ=",
  "/js/tela_catalogos.js": "sha256-nxa30Q+FoUM264Q4orBYE/3bg73jcGZHfqgi0TCuMCE=",
  "/js/tela_estante.js": "sha256-sPId92RwY1dAKy+bbpgLtPyBf5v4Z0JdEhjpyKnq0E4=",
  "/js/tela_lista.js": "sha256-lR6tIvpC6Qg8ixy4rf1fd8YYPi2ZUMNp7hmANxUXQSE=",
  "/js/tela_sorteio.js": "sha256-3a9rjIc6hKDxVIAh73Q0dmg06DX/CnY44m0iCRSer4w=",
  "/js/titulo.js": "sha256-YQfS3f1kOaxm2Pxi8Y8I70GbrfVvUiTVMKAkvR6nB38=",
  "/js/tmdb.js": "sha256-smy7Tl7ghM9phjrXZoTv48RPtt3OlVkrA9/44OUHQAM=",
  "/js/trilho.js": "sha256-8ZmjEaK7gEc2JPBiXLPEGSWedbK3mW3gmrE4ehaxgd0=",
  "/js/vendo.js": "sha256-7zwBx9gwn/edkHgOrGCqfAdUoFqNyL6gUeNCkYCmI/E=",
  "/js/versao_nova.js": "sha256-0WTLqmJcT8+KNaQDl2SDxm3kTmo2rWZFQMlb+znhKPE=",
  "/estilo.css": "sha256-5Pad8ggDBR9y4ij/VL7MNbFVvfxSMtED1jNr/FRnQFw=",
  "/fontes/archivo.woff2": "sha256-46KOreIakAxxVaJHdX9LKDTAe7fvB61++lXOuqwej14=",
  "/fontes/neon.woff2": "sha256-U4qP1tdWjr7vUrvdBLQ1KETybVGXSoCubtj4ol+91AI=",
  "/icones/icone.svg": "sha256-uyTUc3rrp5+u+pAW+7WHaDPOhCUI0NtkCc2A4h1A4L8=",
  "/icones/icone-192.png": "sha256-BT9ueJZZ6TBqwcNPiyBvA7vFe7Mrqjyxa8hsbUQFgOE=",
  "/icones/aviso.png": "sha256-8vBBVYzyWxFIOaNw/SRIMrTrnP2uEuvstYZKCRuZP/0=",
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

/* Os avisos no celular. O texto e os botões vêm prontos do servidor/avisos.js; o app usa as respostas pelo js/avisos.js. */

/** Até esta hora, quem dormiu no meio do filme não acorda com a pergunta: o aviso chega sem som. */
const FIM_DA_MADRUGADA = 7;

const janelas = () => self.clients.matchAll({ type: "window", includeUncontrolled: true });
const contarAoApp = async (recado) => (await janelas()).forEach((janela) => janela.postMessage(recado));

self.addEventListener("push", (evento) => {
  const { titulo, silent, ...aviso } = evento.data.json();
  const mostrar = self.registration.showNotification(titulo, {
    ...aviso,
    icon: "/icones/icone-192.png",
    badge: "/icones/aviso.png",
    silent: silent || new Date().getHours() < FIM_DA_MADRUGADA,
  });
  evento.waitUntil(mostrar.then(() => contarAoApp("chegou")));
});

async function responder(acao, dados) {
  if (dados.id) {
    // Fica guardada até o app abrir e marcar: assim a resposta não se perde, nem sem internet.
    const respostas = await caches.open("respostas");
    await respostas.put(`/respostas/${Date.now()}`, new Response(JSON.stringify({ acao, ...dados })));
  }
  if (acao === "abrir") {
    const [janela] = await janelas();
    await (janela ? janela.focus() : self.clients.openWindow(dados.id ? `/#t-${dados.id}` : "/"));
  }
  await contarAoApp("respondeu");
  if (dados.id) await fetch("/api/avisos/resposta", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ acao, ...dados }) }).catch(() => {});
}

self.addEventListener("notificationclick", (evento) => {
  evento.notification.close();
  evento.waitUntil(responder(evento.action || "abrir", evento.notification.data));
});
