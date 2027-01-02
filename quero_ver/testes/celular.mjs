/** O celular dos testes: um Chrome emulado, com toque, ligado na casa do testes/casa.mjs. E o fiscal, que olha cada tela. */

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { responderWikidata, responderWikipedia } from "./tmdb_de_mentira.mjs";

export const { chromium } = createRequire(import.meta.url)("playwright");
export const SENHA = "pipoca doce";
export const CHAVE = "chave-de-mentira-para-o-teste";
const CLAUDE = fileURLToPath(new URL("claude_de_mentira.js", import.meta.url));

/** Um cartaz de mentira, na cor do número do título. */
function cartaz(rota) {
  const numero = Number(rota.request().url().match(/(\d+)\.jpg/)?.[1] || 0);
  return rota.fulfill({ contentType: "image/svg+xml", headers: { "access-control-allow-origin": "*" }, body: `<svg xmlns="http://www.w3.org/2000/svg" width="342" height="513"><rect width="342" height="513" fill="hsl(${(numero * 47) % 360} 45% 38%)"/></svg>` });
}

/** Roda dentro da página: "undefined" e parecidos num texto da tela viram um erro do teste, em qualquer hora dele. */
function acusarPalavraDePrograma() {
  new MutationObserver((mudancas) => {
    for (const no of mudancas.flatMap((m) => (m.type === "characterData" ? [m.target] : [...m.addedNodes])))
      if (/\b(undefined|null|NaN)\b|\[object /.test(no.textContent || "")) console.error(`palavra de programa na tela: ${no.textContent.slice(0, 120)}`);
  }).observe(document, { childList: true, characterData: true, subtree: true });
}

/**
 * Cada celular tem a própria memória: um novo é como o de antes resetado. `erros` junta o que a página reclamou. `capas`
 * é a lista das capas originais que vão com a versão do Claude; sem ela, a pasta não existe. `permissoes` são as que a pessoa
 * já deu ao app, `android` é o Chrome que se apresenta como o do Android, e `iphone`, o que se passa pelo navegador do iPhone.
 */
export async function abrirCelular(navegador, casa, { tela = [393, 852], claude = false, capas = null, semInternet = false, movimento = false, noCaminho = "/", permissoes = [], android = false, iphone = false } = {}) {
  const contexto = await navegador.newContext({
    ...(android && { userAgent: `Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${navegador.version().split(".")[0]}.0.0.0 Mobile Safari/537.36` }),
    ...(iphone && { userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1" }),
    viewport: { width: tela[0], height: tela[1] }, isMobile: tela[0] < 700, hasTouch: tela[0] < 700, locale: "pt-BR", timezoneId: "America/Sao_Paulo",
    reducedMotion: movimento ? "no-preference" : "reduce", serviceWorkers: semInternet ? "allow" : "block", permissions: ["clipboard-read", "clipboard-write", ...permissoes],
  });
  const erros = [];
  contexto.on("weberror", (e) => erros.push(String(e.error()?.stack)));
  contexto.on("console", (m) => m.type() === "error" && !/Failed to load resource|Service Worker registration blocked/.test(m.text()) && erros.push(m.text()));
  await contexto.addInitScript(acusarPalavraDePrograma);
  await contexto.route("https://image.tmdb.org/**", cartaz);
  await contexto.route("https://query.wikidata.org/**", (rota) => (casa.mundo.fora ? rota.abort("internetdisconnected")
    : rota.fulfill({ json: responderWikidata(new URL(rota.request().url()).searchParams.get("query")), headers: { "access-control-allow-origin": "*" } })));
  await contexto.route(/^https:\/\/\w+\.wikipedia\.org\/w\/api\.php\?/, (rota) => rota.fulfill({ json: responderWikipedia(new URL(rota.request().url())), headers: { "access-control-allow-origin": "*" } }));
  if (claude) {
    await contexto.addInitScript({ path: CLAUDE });
    await contexto.route((url) => url.origin !== casa.endereco || url.pathname.startsWith("/api/"), (rota) => (erros.push(`dentro do Claude, pediu ${rota.request().url()}`), rota.abort()));
    if (capas) await contexto.route("**/capas/*", (rota) => (rota.request().url().endsWith("/lista.json") ? rota.fulfill({ json: capas }) : /sumiu/.test(rota.request().url()) ? rota.fulfill({ status: 404 }) : cartaz(rota)));
  }
  const pagina = await contexto.newPage();
  pagina.setDefaultTimeout(8000);
  await pagina.goto(casa.endereco + noCaminho);
  const celular = { pagina, contexto, erros };
  celular.botao = (nome, onde = pagina) => onde.getByRole("button", { name: nome, exact: typeof nome === "string" });
  // O Top 10 repete títulos que estão nas outras prateleiras da mesma tela: quem testa o dele procura dentro dele.
  celular.elo = (nome, onde = pagina) => onde.getByRole("link", { name: nome, exact: typeof nome === "string" }).and(pagina.locator(":not(.top-10 *)"));
  /** Os nomes das caixinhas de uma prateleira ou grade, na ordem. */
  celular.cartazes = async (rotulo) => {
    const lista = pagina.getByRole("list", { name: rotulo });
    // A tela troca um instante depois do toque.
    await lista.waitFor();
    return lista.locator(".cartao").evaluateAll((elos) => elos.map((e) => e.getAttribute("aria-label").split(", ")[0]));
  };
  celular.letreiro = () => pagina.locator(".letreiro:visible").innerText().then((t) => t.replace(/\s+/g, " "));
  celular.fiscalizar = (nome) => fiscalizar(pagina, nome);
  celular.fechar = async () => {
    await contexto.close();
    assert.deepEqual(erros, []);
  };
  return celular;
}

/** A primeira vez de alguém: a senha, a chave do TMDB e os streamings que assina. */
export async function primeiraVez({ pagina, botao }, { assina = ["Netflix", "HBO Max"] } = {}) {
  await pagina.getByLabel("Senha", { exact: true }).fill(SENHA);
  await botao("Criar a senha").click();
  await pagina.getByLabel("Chave da API").fill(CHAVE);
  await botao("Conferir e guardar").click();
  await escolherStreamings({ pagina, botao }, assina);
}

export async function escolherStreamings({ pagina, botao }, assina) {
  for (const nome of assina) await botao(nome, pagina.locator("#porta")).click();
  await botao("Pronto").click();
  await pagina.locator("#porta").waitFor({ state: "hidden" });
}

/** Escolhe nos filtros do Sortear, {Tipo: "Filmes"}, e volta para ele. */
export async function filtrarSorteio({ pagina, botao }, escolhas) {
  await botao(/^Filtros/).click();
  const folha = pagina.getByRole("dialog", { name: "Filtros" });
  for (const [campo, label] of Object.entries(escolhas)) await folha.getByLabel(campo, { exact: true }).selectOption({ label });
  await botao("Pronto", folha).click();
}

/** Procura e põe na lista pela busca, com a tela da lista aberta. */
export async function porNaLista({ pagina, botao }, ...nomes) {
  for (const nome of nomes) {
    await pagina.getByRole("searchbox").fill(nome);
    await botao(`Pôr ${nome} na lista`).click();
  }
  await botao("Limpar a busca").click();
}

/** Diz ao app que dá para instalar, como o Chrome do celular diz. Falso é o app ter ficado com a vez, no lugar da faixa do Chrome. */
export const oferecerInstalar = (pagina) => pagina.evaluate(() => {
  const evento = new Event("beforeinstallprompt", { cancelable: true });
  evento.prompt = () => (window.pediram = (window.pediram || 0) + 1);
  return dispatchEvent(evento);
});

/** Espera o painel do episódio da vez, na ficha, dizer isto. */
export const daVez = (pagina, frase) => pagina.waitForFunction((f) => document.querySelector("#ficha .da-vez")?.innerText.replace(/\s+/g, " ").includes(f), frase);

/** Espera a mudança chegar ao servidor. */
export const tudoSalvo = (pagina) => pagina.waitForFunction(() => localStorage.getItem("quero-ver:saida") === "[]");

/** A pessoa toca no Abrir da ficha, vai ao streaming, que aqui é uma janela vazia, e fecha. */
export async function irAoStreaming({ pagina, contexto, elo }) {
  await contexto.route(/^https:\/\/(www\.netflix\.com|play\.hbomax\.com|pluto\.tv)\//, (rota) => rota.fulfill({ contentType: "text/html", body: "" }));
  const [janela] = await Promise.all([contexto.waitForEvent("page"), elo(/^Abrir/, pagina.locator("#ficha")).first().click()]);
  await janela.close();
}

/** E volta para o app `minutos` depois. */
export const voltarDepoisDe = (pagina, minutos) => pagina.evaluate((ms) => {
  const antes = Date.now;
  Date.now = () => antes() + ms;
  document.dispatchEvent(new Event("visibilitychange"));
}, minutos * 60_000);

/**
 * O que atrapalha quem usa no dedo, em qualquer tela: página que rola para o lado, letra miúda, texto cortado no seletor,
 * botão pequeno demais e botão tampado pela barra de baixo com a tela rolada até o fim. O aviso do rodapé não conta: ele
 * some no toque seguinte.
 */
export async function fiscalizar(pagina, nome) {
  const queixas = await pagina.evaluate(() => {
    const achadas = new Set();
    // A última que abriu por cima de tudo é a tela da vez, e nela só o meio rola.
    const porCima = [...document.querySelectorAll("dialog[open]")].at(-1);
    const raiz = porCima || [...document.querySelectorAll("#porta, #ficha")].find((el) => !el.hidden) || document.getElementById("casca");
    const rolo = porCima ? porCima.querySelector(".rolo") : raiz.id === "casca" ? document.scrollingElement : raiz;
    if (rolo.scrollWidth > rolo.clientWidth) achadas.add(`rola para o lado: ${rolo.scrollWidth} em ${rolo.clientWidth}`);
    if (raiz.id !== "casca" && getComputedStyle(document.documentElement).overflowY !== "hidden") achadas.add("a página de trás rola junto");
    const visivel = (el) => el.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && !el.closest(".so-leitor, [aria-hidden=true]");
    const quem = (el) => `${el.tagName.toLowerCase()}.${el.className} "${(el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 30)}"`;
    // A pergunta de quem volta do streaming fica por cima da tela, e a lista aberta, por cima dela.
    const partes = porCima ? [porCima] : [raiz, document.getElementById("pergunta")];
    for (const andador of partes.map((parte) => document.createTreeWalker(parte, NodeFilter.SHOW_TEXT)))
      for (let no; (no = andador.nextNode());) {
        if (!no.data.trim() || !visivel(no.parentElement) || no.parentElement.closest("option, .capa")) continue;
        const letra = parseFloat(getComputedStyle(no.parentElement).fontSize);
        if (letra < 13) achadas.add(`letra de ${letra}px: ${quem(no.parentElement)}`);
      }
    // O link no meio de uma frase segue a altura da frase.
    const tocaveis = partes.flatMap((parte) => [...parte.querySelectorAll("a[href], button, select, input, textarea")]).filter((el) => visivel(el) && !el.matches(".elo, .novidades a, [type=checkbox], [tabindex='-1']"));
    for (const el of tocaveis) {
      const { width, height } = el.getBoundingClientRect();
      if (width < 43.9 || height < 43.9) achadas.add(`alvo de ${Math.round(width)}x${Math.round(height)}: ${quem(el)}`);
      if (el.matches("input, select, textarea") && parseFloat(getComputedStyle(el).fontSize) < 16) achadas.add(`campo que faz o celular dar zoom: ${quem(el)}`);
    }
    for (const el of tocaveis.filter((el) => el.matches(".segmentos button, .ficha-acoes button"))) {
      const texto = [...el.childNodes].find((no) => no.nodeType === Node.TEXT_NODE);
      const faixa = document.createRange();
      faixa.selectNodeContents(texto);
      if (faixa.getClientRects().length > 1 || el.scrollWidth > el.clientWidth) achadas.add(`nome do botão em duas linhas ou cortado: ${quem(el)}`);
    }
    for (const el of tocaveis.filter((el) => el.matches("select"))) {
      const estilo = getComputedStyle(el);
      const regua = Object.assign(document.createElement("span"), { textContent: el.selectedOptions[0]?.text });
      Object.assign(regua.style, { position: "absolute", whiteSpace: "nowrap", font: estilo.font, fontStretch: estilo.fontStretch, letterSpacing: estilo.letterSpacing });
      document.body.append(regua);
      const cabe = el.clientWidth - parseFloat(estilo.paddingLeft) - parseFloat(estilo.paddingRight);
      if (regua.getBoundingClientRect().width > cabe + 0.5) achadas.add(`texto cortado no seletor: ${regua.textContent} (${Math.round(regua.getBoundingClientRect().width)} em ${Math.round(cabe)})`);
      regua.remove();
    }
    const antes = rolo.scrollTop;
    rolo.scrollTop = 1e6;
    for (const el of tocaveis) {
      const c = el.getBoundingClientRect();
      const [meioX, meioY] = [c.left + c.width / 2, c.top + c.height / 2];
      // O que ainda está para o lado, num trilho que se arrasta, ou fora da vista do que rola não conta.
      const { left, right } = (el.closest(".trilho") || document.documentElement).getBoundingClientRect();
      const { top, bottom } = el.closest(".rolo")?.getBoundingClientRect() || { top: 0, bottom: innerHeight };
      if (meioY < top || meioY > bottom || meioX < left || meioX > right) continue;
      // O meio e o meio de cada lado: um botão com só um pedaço coberto também está errado.
      for (const [x, y] of [[meioX, meioY], [meioX, c.top + 4], [meioX, c.bottom - 4], [c.left + 4, meioY], [c.right - 4, meioY]]) {
        if (el.closest(".rolo") && (y < top || y > bottom)) continue;
        const emCima = document.elementFromPoint(x, y);
        // O que passa por baixo do que fica grudado no alto aparece rolando; o Limpar mora dentro do campo da busca.
        if (emCima && !el.contains(emCima) && !emCima.contains(el) && !emCima.closest(".busca")?.contains(el) && !emCima.closest("#aviso, .cabeceira, .ficha-voltar")) achadas.add(`tampado por ${quem(emCima)}: ${quem(el)}`);
      }
    }
    rolo.scrollTop = antes;
    return [...achadas];
  });
  assert.deepEqual(queixas, [], nome);
}
