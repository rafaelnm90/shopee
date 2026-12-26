/**
 * O que faz o app abrir na hora e sem internet: a casca dele fica guardada no celular, por versão, e os pôsteres vão
 * sendo guardados conforme aparecem. A VERSAO e a marca de cada arquivo saem do ferramentas/versao.mjs: mudou qualquer um,
 * muda ela, e o celular troca a casca inteira. A página que já está aberta passa para a nova pelo js/versao_nova.js.
 */

const VERSAO = "b5d3e75edc";
const CASCA = `casca-${VERSAO}`;
const POSTERES = "posteres";
const LIMITE_DE_POSTERES = 500;
const ARQUIVOS = {
  "/": "sha256-eNAvI5BVEsJ3FI7tzx0lFPUnqqMt+G09ikLnMCnfr1k=",
  "/app.js": "sha256-gCJRgas9zUP+Ed3/3qdR7lOGpwzCTx+teAIWiX1ixt4=",
  "/js/ajudante.js": "sha256-nvCaT3jzYluxYXf2IzzTKe106wt2p1XP28IvUXT2uQY=",
  "/js/avisos.js": "sha256-mjUJrgrQjDInS8LcbLo4IHTpk+2kpgcLpIMLZqBlAKQ=",
  "/js/base.js": "sha256-+BX2M4uNxrCCNS6LPl3rfelipjEBPDPjD7sq0pAP+fk=",
  "/js/busca.js": "sha256-mgx/aOH8o7+yNYQZBSGTgtrtc6MvW/pL5fD6riN/roY=",
  "/js/capa.js": "sha256-JVSeW8SJ5jnbkNXExZMU0UkAe5wSO4NMBh1VjQxKIDE=",
  "/js/claude.js": "sha256-rFhW+R8hvFEknrL13AiHlEnjT3fq+IUlYKEQ5x4yC38=",
  "/js/episodios.js": "sha256-YzjYT4lfRHiWTsuU0VvwpRSrwU28pniAphTGByzSiC8=",
  "/js/ficha.js": "sha256-Qr/S6hAlBxTEwrFGlGv8DksLkodB5CbX0a19kHgnPqE=",
  "/js/ficha_episodios.js": "sha256-GwNStC/uOyJxdn6Un1OMMc537nURh+LomEGu3Imeqnc=",
  "/js/filtros.js": "sha256-QkVZhRoxnnXkDZidUcWIRb4rvasw5IRwhJZxa2n/mR8=",
  "/js/generos.js": "sha256-ySmiXTmfHZVQR4M1Wda96bFpxMAq0OwKIDPEQcwWdQk=",
  "/js/guarda.js": "sha256-52BaXbVWC6Kd29GKVpNRqpCGvui9KNVy/nKJSFb+8vM=",
  "/js/mistura.js": "sha256-8GlsSgxrsMnzMLFiGcUMvi7Rndls2GWEThse6SIcRvs=",
  "/js/mistura_na_tela.js": "sha256-fxBSsd+YMcs81EDDG3AP1+pgRdavaLTxDk4RfR1QV0Q=",
  "/js/nucleo.js": "sha256-GzzA50Tx5qDC2mxcvAofKwuy8cBneOuPafDby0/cEvo=",
  "/js/o_que_viu.js": "sha256-+LWvAxO1rLWbDCYSPmQ3VA59+2Ho0pud9y54uOzaS8A=",
  "/js/originais.js": "sha256-X+Duh67TaaeOr/eHVcVTWWuL3hCXsiTjdvL0ljHGcI8=",
  "/js/paginas.js": "sha256-4mIbLJQmOHvGxoRtQm/jowECi23SxSZFkHZEAAklY4M=",
  "/js/pecas.js": "sha256-3Kvsl6gLENNxj1+arvmavm6mTqk5Yuf/WvpvkFNIXqc=",
  "/js/pergunta.js": "sha256-hRrZtkaBnb+A9bmwiDHlPPFKc7YmYOWQHfeNXD6pkv0=",
  "/js/por_cima.js": "sha256-0tnOuGobKQOZaHnpdCl6arXTNI7zkMXU7HXVXhygdYU=",
  "/js/porta.js": "sha256-Ij8EeIf4VLi419/6wBtcODpgt+vQHratnah3ZX4dmH4=",
  "/js/servicos.js": "sha256-4ll9Boxyf4W1ADR3fJNf6IcIa3xx3k4U35VD4dGBLWw=",
  "/js/servidor.js": "sha256-TC2a/0wIyusmZ3B3bnkPt8RdW/MpC80h17pIFGfXk7Q=",
  "/js/streamings.js": "sha256-NldVXXOUn1078zu3f7QemglipbfB0gKK5ETNFK4Wmc4=",
  "/js/sugestoes.js": "sha256-j/WNnyPMou0601sctQn+Z4SjUlCSYwDQazpZaLDD2Lc=",
  "/js/tela_ajustes.js": "sha256-+9knzKf3m0kM4fM871jwfrlOuYLgfN8AtgNZO6VmNsg=",
  "/js/tela_catalogos.js": "sha256-QYGLmZGDtCa4npEkqI6FqgCmf4EEPdlHF60S9Va1P18=",
  "/js/tela_estante.js": "sha256-FnPvp0CkP7R9n8qr42qFAisCp64SCRwewFhLkH1UbEc=",
  "/js/tela_lista.js": "sha256-typC2MOesrPhAL4TXaMX0pAhbI7erdDtSkZdqfGAW8Q=",
  "/js/tela_sorteio.js": "sha256-Xs6BOtogf10hMrna73Q5tnWQeZRUIGiHlr9ECdZhSFw=",
  "/js/titulo.js": "sha256-iNAndCHcjgH2rTLxYlwlJYWkMu2/OsuvagNGWOlH39Y=",
  "/js/tmdb.js": "sha256-OUXBEh0SldWTi8PaSP2YJG+UHaYuHljYbJc8UTxplWs=",
  "/js/topicos.js": "sha256-cxR8pyoeup5/UoEGC8ClK4rQeXRQCwHeIWnSSPaX1k0=",
  "/js/topicos_na_tela.js": "sha256-KW4hSs2HxuoFUDLUUuL9LtI9tYN/3N5nbdDrEWk7Zsc=",
  "/js/trilho.js": "sha256-8ZmjEaK7gEc2JPBiXLPEGSWedbK3mW3gmrE4ehaxgd0=",
  "/js/vendo.js": "sha256-DNkhkkAwL7On/nl4qaeojcr8m94uKBVTQkq+pLx0xUo=",
  "/js/versao_nova.js": "sha256-0WTLqmJcT8+KNaQDl2SDxm3kTmo2rWZFQMlb+znhKPE=",
  "/js/wikipedia.js": "sha256-0OXFpKsfTIR1JBm0yb9yVNblqqn4mZLcTJYEenMQ8p4=",
  "/estilo.css": "sha256-3K3u2xOmzrnwI7zLy/jGaS3H827v2Au2A+FDeWAZpjs=",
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
