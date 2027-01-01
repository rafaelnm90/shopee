/**
 * O que faz o app abrir na hora e sem internet: a casca dele fica guardada no celular, por versão, e os pôsteres vão
 * sendo guardados conforme aparecem. A VERSAO e a marca de cada arquivo saem do ferramentas/versao.mjs: mudou qualquer um,
 * muda ela, e o celular troca a casca inteira. A página que já está aberta passa para a nova pelo js/versao_nova.js.
 */

const VERSAO = "e2f2b5cbfb";
const CASCA = `casca-${VERSAO}`;
const POSTERES = "posteres";
const LIMITE_DE_POSTERES = 500;
const ARQUIVOS = {
  "/": "sha256-44l5JgYo8E20MfD8kwUdBqsSeZX7AveUffVtBXlSrzU=",
  "/app.js": "sha256-rMkjbyVd/+B6tZ1H4xVqfKbIC3kC+TcWKixolurdkRk=",
  "/js/abrir_na_tv.js": "sha256-5yU1HKInoH//S4VRxXOntejjf0H4l7x8AW7pjSv7oug=",
  "/js/ajudante.js": "sha256-/Tng6Hr1Foi0+3QJJ329ZQGZunFhGsymQVIzHeitiKA=",
  "/js/anime.js": "sha256-0uAf5vSYRZVMLhz6N1KfAmHWocSkoOyWCofjQyLOd98=",
  "/js/avisos.js": "sha256-W0ZgOa/YSTNw7H3lDH5i21Hl6/T1banMJthhBySPztY=",
  "/js/base.js": "sha256-N34eBCKGMgU8bC3fOQ+yN7Xb3W8urYfWTqztue8NhBw=",
  "/js/busca.js": "sha256-RYWqr2rkpnOAQBS4HdxLC3luYwgnH5zm4JoW8qMK004=",
  "/js/capa.js": "sha256-8AuIzwobqlb4y9PVHApHpGVXw77ldIkadaGAenb1g74=",
  "/js/claude.js": "sha256-L7qbZL4TtQZ7OrL7Hk2kzSEdhFAldULut+bqrV1xhOQ=",
  "/js/coletanea.js": "sha256-5n4kwesYEj7zg9LVfO6Zw8R2/cyWo/MU4PxX3YE1VNk=",
  "/js/em_portugues.js": "sha256-tvOcC5Gxh3s0gh/qdC5yCnCHnpzw8U8u3wTTsFjd5yU=",
  "/js/episodio_aleatorio.js": "sha256-wy77/sLhis/ovdMF402Z0A7FkY+vIKMHrVaIyeaLDUM=",
  "/js/episodios.js": "sha256-r4sXCirdiVzJax8fIn7+R66Ped/jQ/IUC6dp/eff0T4=",
  "/js/ficha.js": "sha256-jdNidS/cDcIts0aO4leE9W4ugn9jnV5ME1O/p8q5lsY=",
  "/js/ficha_episodios.js": "sha256-aIgeM1akKRMtX4wUgviIXscJD37TWwb7ubuFvX5xnQQ=",
  "/js/ficha_nova.js": "sha256-4t6g3kaSOQLXY/Twa57rM91rYWN6Po924KzLlPl97y0=",
  "/js/filtros.js": "sha256-mkr+b906tQVDMgsXCbnOCvuiMVuejGDSYsSe0V86p7w=",
  "/js/franquias.js": "sha256-bezOg6Nr1p0qq3SQdZkjHTeHA7JcRGl7UqXofJcISH4=",
  "/js/generos.js": "sha256-ySmiXTmfHZVQR4M1Wda96bFpxMAq0OwKIDPEQcwWdQk=",
  "/js/guarda.js": "sha256-Drvob4cxVzfwQCp9v/qBOF5lrPmIi40tP8CWJMIZv5Q=",
  "/js/instalar.js": "sha256-7GZZaGA+yOmifsWonLZfRIhkC8eUtvpDHwDMdD2GDBY=",
  "/js/item_tmdb.js": "sha256-DJhGtnj0QVmn8kPKCG5s972D3tu/ERzRDfW4VDLFKoM=",
  "/js/mistura.js": "sha256-u7QG6MrzZl/WVDIn4E64gG+QzHezbIzAlOW7siWU21c=",
  "/js/mistura_na_tela.js": "sha256-HFDK8iaVG+G3QrvwsqwnX2HMrNlU0XARDQ/s3p5EcfQ=",
  "/js/na_tv.js": "sha256-Ve14/2ORnoTDjOy5zZetru89ioHhGzPsFTRUGpqZD6M=",
  "/js/nucleo.js": "sha256-ciUOPoyEgnefeJZmmuliNZ1elJteGTGZztewRPuXLD8=",
  "/js/o_que_viu.js": "sha256-bUdi5PHecmAUE2ANm2Mt+guD+kcwbwzOadVXTR2pB4s=",
  "/js/ordem_na_tela.js": "sha256-VASVqKWwW5bpZpoYQYnyIlf0xW7mNLqg6BYb1wribHw=",
  "/js/originais.js": "sha256-X+Duh67TaaeOr/eHVcVTWWuL3hCXsiTjdvL0ljHGcI8=",
  "/js/paginas.js": "sha256-LQcgLScLR1ZtzDhmEJL23MvaU+oOlAPm+j2hrdMKiPI=",
  "/js/pecas.js": "sha256-b41ktTelG8CYeIv2Ecz8TC6rqDJ83sz0vpPMzLqOCtg=",
  "/js/pergunta.js": "sha256-Na0PUu0PK1KG4OWX2xo59jVnhZ8KbA2bQSkXxNH3CWU=",
  "/js/por_cima.js": "sha256-uNXbrM3FQ6h9do6a4IuA0+VxFJAY0qG+PR89PTCwYb4=",
  "/js/porta.js": "sha256-UNRatJhDmKKSnpRvBewba1GmcQmtZ8gLyhhVZ6BCO7M=",
  "/js/saga.js": "sha256-giVhUhJODzsyRafCW64owGUJcbyNeRkfmDCKWwOUMaY=",
  "/js/servicos.js": "sha256-zI2JJuXXh14iAwJmNcz9p4QyDEUmDW5fzCsBzGL29U8=",
  "/js/servidor.js": "sha256-TC2a/0wIyusmZ3B3bnkPt8RdW/MpC80h17pIFGfXk7Q=",
  "/js/streamings.js": "sha256-CvhuvXr1sJXFZ+UZR6HIOpZLap9LmtAY9wAeeSONbrA=",
  "/js/sugestoes.js": "sha256-j/WNnyPMou0601sctQn+Z4SjUlCSYwDQazpZaLDD2Lc=",
  "/js/tela_ajustes.js": "sha256-Go5mFr+qQWIbTNFRm1ku+1rTM36rJ2SIf+iamdYS8uY=",
  "/js/tela_catalogos.js": "sha256-2uca4cx5rLR0K/o7giaLWsc3aQrSSziB4Dx/91+PGf0=",
  "/js/tela_estante.js": "sha256-b711D406NdY+ojParmvIMnI/NiCwJD3kYKe7XmBndrA=",
  "/js/tela_lista.js": "sha256-Z8rLOVJL+fVu+xuRNZty+LRqA1t7TwQXIldZFxLSyOo=",
  "/js/tela_sorteio.js": "sha256-j89aPMU1+/BcmD2anIPNd0SLzUGWHmAIXdd2pd8eeT4=",
  "/js/titulo.js": "sha256-D2oPgdsbTE58EC6tDt8E6DP2ShTWBnL58xqGO0c/QfM=",
  "/js/tmdb.js": "sha256-M0nsLngA414laZJJwXMxlSl29lhl4ResQU+JSDa59QU=",
  "/js/topicos.js": "sha256-cxR8pyoeup5/UoEGC8ClK4rQeXRQCwHeIWnSSPaX1k0=",
  "/js/topicos_na_tela.js": "sha256-CUmc/swPJVSsWNtnECaOA2nLcxYHsxHnpYtZCVJpLOs=",
  "/js/trilho.js": "sha256-OW+8zn46noRQpd12ybdpp7+9yD/CBlT+JMFw5CPdaG8=",
  "/js/vendo.js": "sha256-ge+cWiXro2h3jl8uPn5fMiKxHPaGO4x3GU3JQh9OSPk=",
  "/js/versao_nova.js": "sha256-0WTLqmJcT8+KNaQDl2SDxm3kTmo2rWZFQMlb+znhKPE=",
  "/js/wikipedia.js": "sha256-WTu+QvSCwWfXXlIXP9liE0Bko46xGvEZGb5vs8C5I/A=",
  "/estilo.css": "sha256-qkjqniwgxEnr+sPyuFfOXhNemDNaV5ZION0Xb9K094w=",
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
