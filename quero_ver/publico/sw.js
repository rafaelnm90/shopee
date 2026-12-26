/**
 * O que faz o app abrir na hora e sem internet: a casca dele fica guardada no celular, por versão, e os pôsteres vão
 * sendo guardados conforme aparecem. A VERSAO e a marca de cada arquivo saem do ferramentas/versao.mjs: mudou qualquer um,
 * muda ela, e o celular troca a casca inteira. A página que já está aberta passa para a nova pelo js/versao_nova.js.
 */

const VERSAO = "6299abe154";
const CASCA = `casca-${VERSAO}`;
const POSTERES = "posteres";
const LIMITE_DE_POSTERES = 500;
const ARQUIVOS = {
  "/": "sha256-pKYFCxc3j3PBtIZTMMYfw4AJovRFQH/Xi/8nd0FhXW4=",
  "/app.js": "sha256-XIlZVt+JO45qnNIjAA4LX2x3iiX3rqJkCefHrebCMvg=",
  "/js/ajudante.js": "sha256-dRjamPJ/uM0FOhNzB6lseDWMatcHooXqHqUU2O8lSag=",
  "/js/avisos.js": "sha256-mjUJrgrQjDInS8LcbLo4IHTpk+2kpgcLpIMLZqBlAKQ=",
  "/js/base.js": "sha256-cxwJfJU5HF3Sb5/I/JvH5f+aGeJj1PPo67w/vb+RvSE=",
  "/js/busca.js": "sha256-B+nVmdYn/LEoG9jo/6+k6U+oN9/VZAy6g2HPem0XKTo=",
  "/js/capa.js": "sha256-JVSeW8SJ5jnbkNXExZMU0UkAe5wSO4NMBh1VjQxKIDE=",
  "/js/claude.js": "sha256-rFhW+R8hvFEknrL13AiHlEnjT3fq+IUlYKEQ5x4yC38=",
  "/js/episodios.js": "sha256-YzjYT4lfRHiWTsuU0VvwpRSrwU28pniAphTGByzSiC8=",
  "/js/ficha.js": "sha256-Rc2+yFGVcuEzOAjc985g254Y37T+TLlQ03xcndN4dfA=",
  "/js/ficha_episodios.js": "sha256-GwNStC/uOyJxdn6Un1OMMc537nURh+LomEGu3Imeqnc=",
  "/js/filtros.js": "sha256-JXDeilZyrG5l9q26ha2qQeWE/5sC0P1Wgo1V7m7hong=",
  "/js/generos.js": "sha256-VVC790YxR2xbNoT/bSQAigPJXjG4Z6tPstfEyN7fYRI=",
  "/js/guarda.js": "sha256-52BaXbVWC6Kd29GKVpNRqpCGvui9KNVy/nKJSFb+8vM=",
  "/js/nucleo.js": "sha256-PX7cPVrDOgbuuA5JPruyKwjJtqzbk3UFd13gbNG8R8E=",
  "/js/o_que_viu.js": "sha256-2eVfKEAT763dQIi3ZZtU7HFVmMhDmRVFeFTiD5vdkPo=",
  "/js/originais.js": "sha256-X+Duh67TaaeOr/eHVcVTWWuL3hCXsiTjdvL0ljHGcI8=",
  "/js/paginas.js": "sha256-4mIbLJQmOHvGxoRtQm/jowECi23SxSZFkHZEAAklY4M=",
  "/js/pecas.js": "sha256-VSoBjvduK2Sm415nrpqGttQtaCgomNNoFx0czcSy3ys=",
  "/js/pergunta.js": "sha256-hRrZtkaBnb+A9bmwiDHlPPFKc7YmYOWQHfeNXD6pkv0=",
  "/js/porta.js": "sha256-Ij8EeIf4VLi419/6wBtcODpgt+vQHratnah3ZX4dmH4=",
  "/js/servicos.js": "sha256-4ll9Boxyf4W1ADR3fJNf6IcIa3xx3k4U35VD4dGBLWw=",
  "/js/servidor.js": "sha256-TC2a/0wIyusmZ3B3bnkPt8RdW/MpC80h17pIFGfXk7Q=",
  "/js/streamings.js": "sha256-BSbvyK2+at/GCdhbtGR7YGfagdRJq2Q1WYiCAZBoR4k=",
  "/js/sugestoes.js": "sha256-cWm9NmDK/l+oAWpdZJs3nE9VAlHY+nNM2qWcaxlCb24=",
  "/js/tela_ajustes.js": "sha256-XkvwDClsy+H25/L2ckh0SGBIrjNM7AZS1pGGOcu9Nzw=",
  "/js/tela_catalogos.js": "sha256-nxa30Q+FoUM264Q4orBYE/3bg73jcGZHfqgi0TCuMCE=",
  "/js/tela_estante.js": "sha256-sPId92RwY1dAKy+bbpgLtPyBf5v4Z0JdEhjpyKnq0E4=",
  "/js/tela_lista.js": "sha256-tlV+Gnx7M1BTR6WbVT7ygEuMkOTGDLKoyCyw0QegKog=",
  "/js/tela_sorteio.js": "sha256-G+28H76nG+nrNVrl8NTn0CPZnq1LT40dohRHevGbG40=",
  "/js/titulo.js": "sha256-Yz2PhZeA5O+zgcpdpRdDP/6wZAJ4pd538ydK1F1RKXM=",
  "/js/tmdb.js": "sha256-iTSKLOWh+gpylr3IgLBYXcUAKWrIk/4exdz3OEnmyQo=",
  "/js/trilho.js": "sha256-8ZmjEaK7gEc2JPBiXLPEGSWedbK3mW3gmrE4ehaxgd0=",
  "/js/vendo.js": "sha256-BLUYdM4KQjfVVzUFjnwFuPdhU48Qm9j4HmbiXDBIdb0=",
  "/js/versao_nova.js": "sha256-0WTLqmJcT8+KNaQDl2SDxm3kTmo2rWZFQMlb+znhKPE=",
  "/js/wikipedia.js": "sha256-0OXFpKsfTIR1JBm0yb9yVNblqqn4mZLcTJYEenMQ8p4=",
  "/estilo.css": "sha256-O/OvwaLd0ztRl+EuTkEosVGF+Xbn7PAI5kTL7nPnXy8=",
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
