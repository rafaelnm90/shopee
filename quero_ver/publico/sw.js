/**
 * O que faz o app abrir na hora e sem internet: a casca dele fica guardada no celular, por versão, e os pôsteres vão
 * sendo guardados conforme aparecem. A VERSAO e a marca de cada arquivo saem do ferramentas/versao.mjs: mudou qualquer um,
 * muda ela, e o celular troca a casca inteira. A página que já está aberta passa para a nova pelo js/versao_nova.js.
 */

const VERSAO = "11aa4485ed";
const CASCA = `casca-${VERSAO}`;
const POSTERES = "posteres";
const LIMITE_DE_POSTERES = 500;
const ARQUIVOS = {
  "/": "sha256-NRjrrcZ9sCn7rdp5JU4jyGELnm8WNbebd7+Fn6OgVLg=",
  "/app.js": "sha256-rMkjbyVd/+B6tZ1H4xVqfKbIC3kC+TcWKixolurdkRk=",
  "/js/abrir_na_tv.js": "sha256-28fGus+vjjC8VOkuMeSKOJbBPZO8+Q4R7CGneOTCWXM=",
  "/js/ajudante.js": "sha256-h0vipRkX2O34q0gV0yc5zPDKw+cw/bAmI7sF9KphpHQ=",
  "/js/anime.js": "sha256-0uAf5vSYRZVMLhz6N1KfAmHWocSkoOyWCofjQyLOd98=",
  "/js/avisos.js": "sha256-mjUJrgrQjDInS8LcbLo4IHTpk+2kpgcLpIMLZqBlAKQ=",
  "/js/base.js": "sha256-+gPPVYf5sLGp3FY7oqv031xjVUfXL4NsvceDjUkN4hY=",
  "/js/busca.js": "sha256-mgx/aOH8o7+yNYQZBSGTgtrtc6MvW/pL5fD6riN/roY=",
  "/js/capa.js": "sha256-8AuIzwobqlb4y9PVHApHpGVXw77ldIkadaGAenb1g74=",
  "/js/claude.js": "sha256-L7qbZL4TtQZ7OrL7Hk2kzSEdhFAldULut+bqrV1xhOQ=",
  "/js/coletanea.js": "sha256-5n4kwesYEj7zg9LVfO6Zw8R2/cyWo/MU4PxX3YE1VNk=",
  "/js/em_portugues.js": "sha256-SlWHpvEzpbkzm+AlLlrqNk+mTl8PsAfP9IxkBLc4+W4=",
  "/js/episodio_aleatorio.js": "sha256-wy77/sLhis/ovdMF402Z0A7FkY+vIKMHrVaIyeaLDUM=",
  "/js/episodios.js": "sha256-qvdsdthTA114fm2fP2ew15Aszztb5RYjgixdPvg/MZo=",
  "/js/ficha.js": "sha256-sA1Y7z+kJV7zfaIMMoQJEj8Bo4GzqEmjZ15kid6pDyM=",
  "/js/ficha_episodios.js": "sha256-aIgeM1akKRMtX4wUgviIXscJD37TWwb7ubuFvX5xnQQ=",
  "/js/filtros.js": "sha256-ZHUD8ojVjqSiBHx5L0DsRRUQq2VyvqH64/Nuer5abFc=",
  "/js/franquias.js": "sha256-R3OOr2EuD2VdaJ0Yp7HWAkXapZkibGTEvUrgorCejUg=",
  "/js/generos.js": "sha256-ySmiXTmfHZVQR4M1Wda96bFpxMAq0OwKIDPEQcwWdQk=",
  "/js/guarda.js": "sha256-a5d2HCJZxasj7wUSYN0WTpBDQ/Of5DNtLOArHied5BA=",
  "/js/instalar.js": "sha256-7GZZaGA+yOmifsWonLZfRIhkC8eUtvpDHwDMdD2GDBY=",
  "/js/item_tmdb.js": "sha256-hzZGImDg+gDc8/cmCqdw0P25+mvOEMv3lg+U6T4Pl5E=",
  "/js/mistura.js": "sha256-C7T5/mOiDcB7Uv57o0H8EU+3w8Bx5Rx9LOI17WBlkoU=",
  "/js/mistura_na_tela.js": "sha256-HFDK8iaVG+G3QrvwsqwnX2HMrNlU0XARDQ/s3p5EcfQ=",
  "/js/na_tv.js": "sha256-Ve14/2ORnoTDjOy5zZetru89ioHhGzPsFTRUGpqZD6M=",
  "/js/nucleo.js": "sha256-n+Iqr/0ofYEOUp4Y6oKzlOA8sMcZEAQQSYxbCPFRWd8=",
  "/js/o_que_viu.js": "sha256-bUdi5PHecmAUE2ANm2Mt+guD+kcwbwzOadVXTR2pB4s=",
  "/js/ordem_na_tela.js": "sha256-MsntgBkSNknTyI8ZIKyl3rXTsy3ltSXPibtxWsCp0WM=",
  "/js/originais.js": "sha256-X+Duh67TaaeOr/eHVcVTWWuL3hCXsiTjdvL0ljHGcI8=",
  "/js/paginas.js": "sha256-4mIbLJQmOHvGxoRtQm/jowECi23SxSZFkHZEAAklY4M=",
  "/js/pecas.js": "sha256-xEBdIRs8Pl24P94ORU7h2s4uaCNQbvipQ10aH26wrYM=",
  "/js/pergunta.js": "sha256-Na0PUu0PK1KG4OWX2xo59jVnhZ8KbA2bQSkXxNH3CWU=",
  "/js/por_cima.js": "sha256-vwLjucnRlwJjHGanJ5YsHOU1NmKifN2/x+SE6igfzZQ=",
  "/js/porta.js": "sha256-UNRatJhDmKKSnpRvBewba1GmcQmtZ8gLyhhVZ6BCO7M=",
  "/js/saga.js": "sha256-NcEBxyT+8HC4izqejY0qyxITQePIojwpQMzStvrv4Tk=",
  "/js/servicos.js": "sha256-lvLNlsK9KRbQYFjyM5YDGSYbjTUKLltxU1SsMMv1CMk=",
  "/js/servidor.js": "sha256-TC2a/0wIyusmZ3B3bnkPt8RdW/MpC80h17pIFGfXk7Q=",
  "/js/streamings.js": "sha256-NldVXXOUn1078zu3f7QemglipbfB0gKK5ETNFK4Wmc4=",
  "/js/sugestoes.js": "sha256-j/WNnyPMou0601sctQn+Z4SjUlCSYwDQazpZaLDD2Lc=",
  "/js/tela_ajustes.js": "sha256-cTRjucz3LbgOFNTbBVwqMIc41TKw0NMSjyFTPlOlbEk=",
  "/js/tela_catalogos.js": "sha256-QYGLmZGDtCa4npEkqI6FqgCmf4EEPdlHF60S9Va1P18=",
  "/js/tela_estante.js": "sha256-eHoab54xkUkD4yvOxCWheXUtqYlA2Rpwxayn1xJyZ7E=",
  "/js/tela_lista.js": "sha256-Z8rLOVJL+fVu+xuRNZty+LRqA1t7TwQXIldZFxLSyOo=",
  "/js/tela_sorteio.js": "sha256-hIQZQ0e+hPbkQSFFI1+jP984ZnboEe9Inst2RzzswZg=",
  "/js/titulo.js": "sha256-bGTyBDKum+Vd/46rIRml8dVfUldqSHOcaTVbCFFy2DE=",
  "/js/tmdb.js": "sha256-kJqnq+Udt2rbCzBsAuJ6oUuhWOF0f3FBx/1XJ3ZdcPI=",
  "/js/topicos.js": "sha256-cxR8pyoeup5/UoEGC8ClK4rQeXRQCwHeIWnSSPaX1k0=",
  "/js/topicos_na_tela.js": "sha256-CUmc/swPJVSsWNtnECaOA2nLcxYHsxHnpYtZCVJpLOs=",
  "/js/trilho.js": "sha256-8ZmjEaK7gEc2JPBiXLPEGSWedbK3mW3gmrE4ehaxgd0=",
  "/js/vendo.js": "sha256-FSkFZjo5KaHrMyHGLrtxU+biPGsJz+C+9BP3C4B1LOs=",
  "/js/versao_nova.js": "sha256-0WTLqmJcT8+KNaQDl2SDxm3kTmo2rWZFQMlb+znhKPE=",
  "/js/wikipedia.js": "sha256-WTu+QvSCwWfXXlIXP9liE0Bko46xGvEZGb5vs8C5I/A=",
  "/estilo.css": "sha256-8Axhc1cxfQMlNL06WuU9t8amp04+qvwifiaEL/XOYXk=",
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
