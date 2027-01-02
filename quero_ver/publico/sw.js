/**
 * O que faz o app abrir na hora e sem internet: a casca dele fica guardada no celular, por versão, e os pôsteres vão
 * sendo guardados conforme aparecem. A VERSAO e a marca de cada arquivo saem do ferramentas/versao.mjs: mudou qualquer um,
 * muda ela, e o celular troca a casca inteira. A página que já está aberta passa para a nova pelo js/versao_nova.js.
 */

const VERSAO = "a309acfb1c";
const CASCA = `casca-${VERSAO}`;
const POSTERES = "posteres";
const LIMITE_DE_POSTERES = 500;
const ARQUIVOS = {
  "/": "sha256-U6xQrWSxmra7mRO0DXeGPkynARWso+bxioiDatX/d0A=",
  "/app.js": "sha256-rMkjbyVd/+B6tZ1H4xVqfKbIC3kC+TcWKixolurdkRk=",
  "/js/abrir_na_tv.js": "sha256-5yU1HKInoH//S4VRxXOntejjf0H4l7x8AW7pjSv7oug=",
  "/js/ajudante.js": "sha256-6anGXyD7mf/IUEHiZc6gZ2pb8P6bd6SvnRnMf84hg0I=",
  "/js/anime.js": "sha256-0uAf5vSYRZVMLhz6N1KfAmHWocSkoOyWCofjQyLOd98=",
  "/js/avisos.js": "sha256-W0ZgOa/YSTNw7H3lDH5i21Hl6/T1banMJthhBySPztY=",
  "/js/base.js": "sha256-qridzlIqc9rQ9Wah78z/jRDxnz+NOC6mew1AbMIWA1E=",
  "/js/busca.js": "sha256-H9K5bNZB+JGeShPpMXJW//VG3edJuHAwx1n+RIMiN5k=",
  "/js/capa.js": "sha256-8AuIzwobqlb4y9PVHApHpGVXw77ldIkadaGAenb1g74=",
  "/js/claude.js": "sha256-fVo41acGgD4bJHl+xv5QB2TEa+bA9eKvHGMHTwIc2D4=",
  "/js/coletanea.js": "sha256-5n4kwesYEj7zg9LVfO6Zw8R2/cyWo/MU4PxX3YE1VNk=",
  "/js/continuar.js": "sha256-Jj+Ek0j5WnmPIfSGucP/xHX2Td/oG22JM2pEn89cAYc=",
  "/js/em_portugues.js": "sha256-tvOcC5Gxh3s0gh/qdC5yCnCHnpzw8U8u3wTTsFjd5yU=",
  "/js/episodio_aleatorio.js": "sha256-wy77/sLhis/ovdMF402Z0A7FkY+vIKMHrVaIyeaLDUM=",
  "/js/episodios.js": "sha256-pBSKbRLZv/ZCcp5PwCPzUdcGUMZm8eVsnHPuYUu05tI=",
  "/js/ficha.js": "sha256-OBuLCb26+yj8qm43wfx7V1VWPjgRpn3A+5C0rlHna9g=",
  "/js/ficha_episodios.js": "sha256-aIgeM1akKRMtX4wUgviIXscJD37TWwb7ubuFvX5xnQQ=",
  "/js/ficha_nova.js": "sha256-4t6g3kaSOQLXY/Twa57rM91rYWN6Po924KzLlPl97y0=",
  "/js/filtros.js": "sha256-nsC0qIlcUvhKlcGfSBmgZNeKznv9mqOQbBXwTKwOST8=",
  "/js/filtros_do_sorteio.js": "sha256-SoFO615Wt3xkO7g/FDcUOu05zF1nW5sTRMEJYy/90ac=",
  "/js/franquias.js": "sha256-bezOg6Nr1p0qq3SQdZkjHTeHA7JcRGl7UqXofJcISH4=",
  "/js/generos.js": "sha256-jfQuP6T9SD6G4Gb2SFashDd0uAssWlj3iHNuqUlV3JA=",
  "/js/gosto.js": "sha256-urZ246zFtfeMz2nt201mWG+IgoGo9Nt+/am9fsGISps=",
  "/js/guarda.js": "sha256-Drvob4cxVzfwQCp9v/qBOF5lrPmIi40tP8CWJMIZv5Q=",
  "/js/instalar.js": "sha256-7GZZaGA+yOmifsWonLZfRIhkC8eUtvpDHwDMdD2GDBY=",
  "/js/item_tmdb.js": "sha256-DJhGtnj0QVmn8kPKCG5s972D3tu/ERzRDfW4VDLFKoM=",
  "/js/mistura.js": "sha256-nVrRwohl20mUBj885DK8OTQCdfWhK0RZZ1fGScrynKc=",
  "/js/mistura_na_tela.js": "sha256-pXAZ0n8n+yftc3kJ2ab00Zt7wotRHfERycL3yc/C9vY=",
  "/js/na_tv.js": "sha256-JozoLN/PCSP97JFUVAAYbo6PrnMqFSZhPBAt7Aw0TvY=",
  "/js/nucleo.js": "sha256-pFN/KUQXjF/cdKWlOSoutL5Y0hGyDH9Dwl7Yptd3+7U=",
  "/js/o_que_viu.js": "sha256-bUdi5PHecmAUE2ANm2Mt+guD+kcwbwzOadVXTR2pB4s=",
  "/js/ordem_na_tela.js": "sha256-VASVqKWwW5bpZpoYQYnyIlf0xW7mNLqg6BYb1wribHw=",
  "/js/originais.js": "sha256-X+Duh67TaaeOr/eHVcVTWWuL3hCXsiTjdvL0ljHGcI8=",
  "/js/paginas.js": "sha256-LQcgLScLR1ZtzDhmEJL23MvaU+oOlAPm+j2hrdMKiPI=",
  "/js/pecas.js": "sha256-Wc4ssLH6kCqPvOh5j5ME1iS1eXxrRvwoqBlAqLrsgfg=",
  "/js/pergunta.js": "sha256-Na0PUu0PK1KG4OWX2xo59jVnhZ8KbA2bQSkXxNH3CWU=",
  "/js/pessoas.js": "sha256-I0CcQaNXkaM7Zeb0TdLdiiJhsVVn7dd2fWIr8nU1hYY=",
  "/js/por_cima.js": "sha256-uNXbrM3FQ6h9do6a4IuA0+VxFJAY0qG+PR89PTCwYb4=",
  "/js/por_streaming.js": "sha256-m7mm+LkwtyITapvhH+3JMZ2DIM7X8pxtqlg7wYVicM8=",
  "/js/porta.js": "sha256-UNRatJhDmKKSnpRvBewba1GmcQmtZ8gLyhhVZ6BCO7M=",
  "/js/recorte.js": "sha256-ep+HzfauZ+vHEwwCUvFuhONX29oGpTLOdQ5mDylfQFU=",
  "/js/recorte_na_tela.js": "sha256-yZPJ8yx1SZT6yYi4gxgB7fRid5qygLu8yL1E3MqAoJ8=",
  "/js/saga.js": "sha256-giVhUhJODzsyRafCW64owGUJcbyNeRkfmDCKWwOUMaY=",
  "/js/servicos.js": "sha256-pKIhEBmKhQMsV38c8r4pMH0/ygpWYcDoM99+ddCq+Es=",
  "/js/servidor.js": "sha256-TC2a/0wIyusmZ3B3bnkPt8RdW/MpC80h17pIFGfXk7Q=",
  "/js/streamings.js": "sha256-CvhuvXr1sJXFZ+UZR6HIOpZLap9LmtAY9wAeeSONbrA=",
  "/js/sugestoes.js": "sha256-/iMCIsZVYZc9sKeH7PzzEFss6ELNzwjiwQqHGDKakRA=",
  "/js/tela_ajustes.js": "sha256-pd1CM5b6IL2QHab3E5K/dFzZuff7eaFtp/k0AwhBLEs=",
  "/js/tela_catalogos.js": "sha256-nMVTBREn8G3nTKggryMcQSMAngc9y/JAxReB74QYeIs=",
  "/js/tela_estante.js": "sha256-+pLHso7XBIu8Css4cMPqDI6A2fBepKlmU/0spK826bw=",
  "/js/tela_lista.js": "sha256-BYAPuhFMJ4wuQaARcrpWTBArG6ytdb8Nd10ulY0Jz2w=",
  "/js/tela_sorteio.js": "sha256-0jWtzIy70wJgyjUUPFVozTck++E7RO9NdlsVKubR9Os=",
  "/js/titulo.js": "sha256-7CsJ6aXX+COf0v7+KdlygqmVh7i1rBxLU8Awue8KiuM=",
  "/js/tmdb.js": "sha256-syQbL+qhbJTA46pH87n8RR171n/N2Ccu/cVDBckCvPs=",
  "/js/top10_na_tela.js": "sha256-ASqXnf6eE0rmtHG7PxfQXHtTmrx10Z6C0tVWfFcZgQQ=",
  "/js/topicos.js": "sha256-cxR8pyoeup5/UoEGC8ClK4rQeXRQCwHeIWnSSPaX1k0=",
  "/js/topicos_na_tela.js": "sha256-CUmc/swPJVSsWNtnECaOA2nLcxYHsxHnpYtZCVJpLOs=",
  "/js/trilho.js": "sha256-0M5ibZo27CYbwRtKY3QHZU4zxoNenHs7692L7LxSGZQ=",
  "/js/vendo.js": "sha256-qnGW5EP+GQMV4SX7qlYcCy/Dp6kmutPGOZfAzZJF11k=",
  "/js/versao_nova.js": "sha256-0WTLqmJcT8+KNaQDl2SDxm3kTmo2rWZFQMlb+znhKPE=",
  "/js/wikipedia.js": "sha256-WTu+QvSCwWfXXlIXP9liE0Bko46xGvEZGb5vs8C5I/A=",
  "/estilo.css": "sha256-AwwVzvXBQ44PJbLCr/vtv7Ll9GIJYSKmYNB18fyk0VA=",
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
