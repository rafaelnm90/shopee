/**
 * O que faz o app abrir na hora e sem internet: a casca dele fica guardada no celular, por versão, e os pôsteres vão
 * sendo guardados conforme aparecem. A VERSAO e a marca de cada arquivo saem do ferramentas/versao.mjs: mudou qualquer um,
 * muda ela, e o celular troca a casca inteira. A página que já está aberta passa para a nova pelo js/versao_nova.js.
 */

const VERSAO = "ceec689ab2";
const CASCA = `casca-${VERSAO}`;
const POSTERES = "posteres";
const LIMITE_DE_POSTERES = 500;
const ARQUIVOS = {
  "/": "sha256-n8o96bnP6adLXlIsWYKKuI57kmpIrW6S1q2/Vb9UOlc=",
  "/app.js": "sha256-UYEQoBx38KcSzCYNiarmaHHLjXPI3zGXrn4s0gEelm8=",
  "/js/ajudante.js": "sha256-IQlr2z2282YCDqaIL6F1hZ1Bdzz2Gd4gg3AGfr8Euv4=",
  "/js/anime.js": "sha256-zBVfF31ibS9DNhtZOFkl/MN7viDlURruy0zSLSdeEvM=",
  "/js/avisos.js": "sha256-mjUJrgrQjDInS8LcbLo4IHTpk+2kpgcLpIMLZqBlAKQ=",
  "/js/base.js": "sha256-OHhDl0yG5eLc67OuQwTUoGPMyGg5hsLRh5vfsY0SSDA=",
  "/js/busca.js": "sha256-mgx/aOH8o7+yNYQZBSGTgtrtc6MvW/pL5fD6riN/roY=",
  "/js/capa.js": "sha256-8AuIzwobqlb4y9PVHApHpGVXw77ldIkadaGAenb1g74=",
  "/js/claude.js": "sha256-L7qbZL4TtQZ7OrL7Hk2kzSEdhFAldULut+bqrV1xhOQ=",
  "/js/coletanea.js": "sha256-PwWcbbDZhhp9Mqg2wSNJ55lT2ac/gr/gNGN0+LGELPY=",
  "/js/episodio_aleatorio.js": "sha256-wy77/sLhis/ovdMF402Z0A7FkY+vIKMHrVaIyeaLDUM=",
  "/js/episodios.js": "sha256-qvdsdthTA114fm2fP2ew15Aszztb5RYjgixdPvg/MZo=",
  "/js/ficha.js": "sha256-kdNRHWm5HEv4OTsqgmAVOEf2Wrmgn7y/NFqFWh6aS7I=",
  "/js/ficha_episodios.js": "sha256-nJNXCbIyo23Y7VULv3mhfqb8YPYLaCnUW+JJxEwuMPQ=",
  "/js/filtros.js": "sha256-3vIHCyWuoPW+0Jp43fWSortljvqTRu00JvGJzOB5vOA=",
  "/js/franquias.js": "sha256-vu5HxtdE4KTyHuem6mtPyE3PIQB1XB9umforu9zqVhQ=",
  "/js/generos.js": "sha256-ySmiXTmfHZVQR4M1Wda96bFpxMAq0OwKIDPEQcwWdQk=",
  "/js/guarda.js": "sha256-Yx+p38pIW2PwiVLaxLacMARZKdmqxqi5syRhZ8++vPs=",
  "/js/item_tmdb.js": "sha256-PVbElVCOb6CX01Pcisb7+j6sjnmGyk9i9pswhjGq4P0=",
  "/js/mistura.js": "sha256-9E8kDK058NijbyZEGcKSgnHBLxgRwI7rhTsmb78f8dY=",
  "/js/mistura_na_tela.js": "sha256-puHjB64sXqHezsvPKuHirtuoXJUbLXnpxMtGyqAwup4=",
  "/js/na_tv.js": "sha256-m0SzaL8ah05UV4rc3ScKinaBNt5PktOWcW15daf1JaE=",
  "/js/nucleo.js": "sha256-gtF/HB7lehb6fZh1hAE/nFAbGWRWiYkGrwDLIcT55TM=",
  "/js/o_que_viu.js": "sha256-vlbfJyU0g6ocADTDn250zDG/9SngzC8DGIm9RBrvOrM=",
  "/js/ordem_na_tela.js": "sha256-mYtGRdqy2NVrKTxHA3I6nBn/OhOHd3rNxs/Ze/4PrT8=",
  "/js/originais.js": "sha256-X+Duh67TaaeOr/eHVcVTWWuL3hCXsiTjdvL0ljHGcI8=",
  "/js/paginas.js": "sha256-4mIbLJQmOHvGxoRtQm/jowECi23SxSZFkHZEAAklY4M=",
  "/js/pecas.js": "sha256-FeezOm/ZnL31LiO3OLr4t1/M1y7E95RVEEffO8RB1mQ=",
  "/js/pergunta.js": "sha256-hRrZtkaBnb+A9bmwiDHlPPFKc7YmYOWQHfeNXD6pkv0=",
  "/js/por_cima.js": "sha256-vwLjucnRlwJjHGanJ5YsHOU1NmKifN2/x+SE6igfzZQ=",
  "/js/porta.js": "sha256-Ij8EeIf4VLi419/6wBtcODpgt+vQHratnah3ZX4dmH4=",
  "/js/saga.js": "sha256-MRChNOGAOUf9fEgd3H5KOh7/jJI92ENzGNMQafjZunM=",
  "/js/servicos.js": "sha256-lvLNlsK9KRbQYFjyM5YDGSYbjTUKLltxU1SsMMv1CMk=",
  "/js/servidor.js": "sha256-TC2a/0wIyusmZ3B3bnkPt8RdW/MpC80h17pIFGfXk7Q=",
  "/js/streamings.js": "sha256-NldVXXOUn1078zu3f7QemglipbfB0gKK5ETNFK4Wmc4=",
  "/js/sugestoes.js": "sha256-j/WNnyPMou0601sctQn+Z4SjUlCSYwDQazpZaLDD2Lc=",
  "/js/tela_ajustes.js": "sha256-yaQhbL+N+F7FR/tNea7gg8KB66qirAtTQ0sNumdjEGk=",
  "/js/tela_catalogos.js": "sha256-QYGLmZGDtCa4npEkqI6FqgCmf4EEPdlHF60S9Va1P18=",
  "/js/tela_estante.js": "sha256-25zt5KoBOuwUJZKdMYsWNJe6md+Hi87Zaqey5tBxWiY=",
  "/js/tela_lista.js": "sha256-F2FaIBqbXx8iij+bV05ixVNDeX2e49leLuT68hqLWFk=",
  "/js/tela_sorteio.js": "sha256-h9pV4BwFw+HQl0fN645SV8d6c92Rsy0+PX9LPHotZig=",
  "/js/titulo.js": "sha256-bGTyBDKum+Vd/46rIRml8dVfUldqSHOcaTVbCFFy2DE=",
  "/js/tmdb.js": "sha256-hdF4XX8B3Eb1CYzYf788t5eaa+OEtK27Y+fe419yzFw=",
  "/js/topicos.js": "sha256-cxR8pyoeup5/UoEGC8ClK4rQeXRQCwHeIWnSSPaX1k0=",
  "/js/topicos_na_tela.js": "sha256-KW4hSs2HxuoFUDLUUuL9LtI9tYN/3N5nbdDrEWk7Zsc=",
  "/js/trilho.js": "sha256-8ZmjEaK7gEc2JPBiXLPEGSWedbK3mW3gmrE4ehaxgd0=",
  "/js/vendo.js": "sha256-k2ZeAgMtfr0sRMzJZOCD3nufruqmAeX7XsTCaQGMECo=",
  "/js/versao_nova.js": "sha256-0WTLqmJcT8+KNaQDl2SDxm3kTmo2rWZFQMlb+znhKPE=",
  "/js/wikipedia.js": "sha256-WTu+QvSCwWfXXlIXP9liE0Bko46xGvEZGb5vs8C5I/A=",
  "/estilo.css": "sha256-NBjpATDJ20AWMfzYwIvbD1a5FDDKbATeuNc3+d/RPx0=",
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
