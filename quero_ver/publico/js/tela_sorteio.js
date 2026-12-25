/** O sorteio: para quando a pessoa quer ver algo e não sabe o quê. Os cartazes correm e param no escolhido. */

import { ErroDaFonte, h, icone, linhaCurta, plural, semMovimento } from "./base.js";
import { cartaz } from "./capa.js";
import { filtrar, oQueTemNaLista, ondeVer, sortear } from "./filtros.js";
import { NOMES_DOS_GENEROS } from "./generos.js";
import { estado, lista } from "./nucleo.js";
import { eloDeFora, explicar, lembrar, letreiro, recado, segmentos, seletor } from "./pecas.js";
import { buscaNoServico } from "./servicos.js";

const TEMPOS = [["", "Qualquer duração"], ["30", "Até 30 min"], ["60", "Até 1 hora"], ["100", "Até 1h40"], ["130", "Até 2h10"]];
/** Quantos cartazes passam na fita antes do escolhido, e quantos ficam depois dele. */
const PASSAM = 22;
const SOBRAM = 4;
/** Quantos ficam na fita parada: ímpar, para o do meio cair dentro da moldura. */
const PARADOS = 9;
const TEMPO_DA_FITA = 3000;

export function criarTelaSorteio() {
  const topo = letreiro({ maximo: 3, altura: 36 });
  // Com a altura já reservada, a fita não pula quando o nome sorteado aparece.
  topo.el.classList.add("alto");
  const filtro = { tipo: "", genero: "", ate: "", servico: "" };
  let deOnde = "lista";
  const sairam = new Set();
  let resultado = null;
  let girando = false;
  let pedido = null;
  let naFita = "";

  const trilho = h("div", { class: "fita-trilho" });
  const fita = h("div", { class: "fita", "aria-hidden": "true" }, trilho);
  const acoes = h("div", { class: "acoes-do-sorteio" });
  const aviso = h("div", { role: "status" });
  const botao = h("button", { type: "button", class: "botao forte grande", onclick: girar }, icone("dado"), h("span", null, "Sortear"));

  const mudar = (campo) => (valor) => {
    filtro[campo] = valor;
    voltarAoComeco();
  };
  const fontes = segmentos({ rotulo: "Sortear de onde", opcoes: [["lista", "Da minha lista"], ["catalogos", "Dos catálogos"]], valor: "lista", aoMudar: (v) => {
    deOnde = v;
    voltarAoComeco();
  } });
  const tipo = seletor({ rotulo: "Tipo", opcoes: [["", "Filme e série"], ["filme", "Filmes"], ["serie", "Séries"]], aoMudar: mudar("tipo") });
  const genero = seletor({ rotulo: "Gênero", opcoes: [["", "Qualquer gênero"]], aoMudar: mudar("genero") });
  const tempo = seletor({ rotulo: "Duração", opcoes: TEMPOS, aoMudar: mudar("ate") });
  const soOsMeus = seletor({ rotulo: "Streaming", opcoes: [["", "Em qualquer lugar"], ["meus", "Só no que eu assino"]], aoMudar: mudar("servico") });
  const el = h("section", { class: "tela", "aria-label": "Sorteio" },
    topo.el, fita, h("div", { class: "comando" }, botao), acoes, aviso, fontes.el,
    h("div", { class: "trilho filtros" }, tipo.el, soOsMeus.el, tempo.el, genero.el));

  const candidatos = () => filtrar(lista(), { ...filtro, estado: "quero", ate: Number(filtro.ate) || 0 }, estado.ajustes.meus);

  function voltarAoComeco() {
    resultado = null;
    pedido?.abort();
    desenhar();
  }

  /** Os cartazes parados na fita antes do sorteio: um pedaço do que está valendo. */
  function encherFita(titulos) {
    const chave = titulos.map((t) => t.id).join();
    if (chave === naFita) return;
    naFita = chave;
    trilho.style.transform = "";
    fita.classList.add("quieta");
    trilho.replaceChildren(...titulos.map((t) => h("span", { class: "quadro" }, cartaz(t, "w185"))));
  }

  function desenhar() {
    fontes.el.hidden = !estado.fonte?.aoAcaso;
    if (!estado.fonte?.aoAcaso && deOnde === "catalogos") {
      deOnde = "lista";
      fontes.marcar("lista");
    }
    const daLista = deOnde === "lista";
    tempo.el.hidden = !daLista;
    soOsMeus.el.hidden = !daLista || !estado.ajustes.meus.length;
    const generos = daLista ? oQueTemNaLista(lista().filter((t) => t.estado === "quero")).generos : NOMES_DOS_GENEROS;
    filtro.genero = genero.oferecer([["", "Qualquer gênero"], ...generos.map((g) => [g, g])], filtro.genero);
    if (girando) return;
    if (resultado) return mostrarResultado();

    acoes.replaceChildren();
    aviso.replaceChildren();
    botao.lastChild.textContent = "Sortear";
    const valendo = daLista ? candidatos() : [];
    const temLista = lista().some((t) => t.estado === "quero");
    botao.hidden = daLista && !valendo.length;
    fita.hidden = daLista && !valendo.length;
    fita.classList.remove("parada");
    topo.escrever({ nome: "O que ver hoje?", baixo: daLista ? (valendo.length ? `${plural(valendo.length, "título", "títulos")} no sorteio` : "Nada no sorteio") : "Entre os bem avaliados do que você assina" });
    if (daLista && !valendo.length) {
      aviso.replaceChildren(temLista
        ? recado("Nada com esses filtros", "Mude os filtros aqui embaixo para voltar a sortear.")
        : recado("Sua lista está vazia", "O sorteio tira um título do que você quer ver. Ponha alguns primeiro.", ["Ver os catálogos", "#catalogos"]));
      return;
    }
    const titulos = daLista ? valendo : lista();
    encherFita(titulos.length ? Array.from({ length: PARADOS }, (_, i) => titulos[i % titulos.length]) : []);
    if (!titulos.length) fita.hidden = true;
  }

  function mostrarResultado() {
    const t = estado.titulos.get(resultado.id) || resultado;
    const onde = ondeVer(t, estado.ajustes.meus);
    const melhor = onde[0];
    const direto = melhor && buscaNoServico(melhor.s, t.titulo);
    topo.escrever({ cima: "Hoje tem", nome: t.titulo, baixo: [linhaCurta(t), melhor?.nome].filter(Boolean).join(" · ") });
    acoes.replaceChildren(
      direto ? eloDeFora(direto, "botao aceso", `Abrir ${melhor.nome}`, icone("abrir")) : "",
      h("a", { class: "botao", href: `#t-${t.id}` }, "Ver a ficha"));
    aviso.replaceChildren();
    botao.hidden = false;
    botao.lastChild.textContent = "Sortear outro";
  }

  /** Põe os cartazes na fita, com o escolhido no lugar certo, e corre até ele parar no meio. */
  async function correr(titulos, escolhido) {
    const enchimento = (i) => titulos[(i * 7 + Math.floor(Math.random() * titulos.length)) % titulos.length];
    const passando = Array.from({ length: PASSAM }, (_, i) => enchimento(i));
    const depois = Array.from({ length: SOBRAM }, (_, i) => enchimento(i + PASSAM));
    naFita = "";
    trilho.replaceChildren(...[...passando, escolhido, ...depois].map((t, i) => {
      // O escolhido também abre a ficha, no toque; no teclado, quem abre é o botão de baixo.
      const q = i === PASSAM
        ? h("a", { class: "quadro escolhido", href: `#t-${t.id}`, tabindex: "-1" }, cartaz(t))
        : h("span", { class: "quadro" }, cartaz(t, "w185"));
      q.querySelector("img")?.setAttribute("loading", "eager");
      return q;
    }));
    fita.hidden = false;
    fita.classList.remove("parada", "quieta");
    const alvo = trilho.children[PASSAM];
    const ate = -(alvo.offsetLeft + alvo.offsetWidth / 2 - fita.clientWidth / 2);
    if (!semMovimento()) {
      topo.el.classList.add("correndo");
      const corrida = trilho.animate([{ transform: "translateX(0)" }, { transform: `translateX(${ate}px)` }], { duration: TEMPO_DA_FITA, easing: "cubic-bezier(.12,.6,.08,1)" });
      await corrida.finished.catch(() => {});
      topo.el.classList.remove("correndo");
    }
    trilho.style.transform = `translateX(${ate}px)`;
    fita.classList.add("parada");
    navigator.vibrate?.(35);
  }

  async function girar() {
    if (girando) return;
    const { fonte } = estado;
    let titulos = candidatos();
    girando = true;
    botao.disabled = true;
    acoes.replaceChildren();
    aviso.replaceChildren();
    try {
      if (deOnde === "catalogos") {
        topo.escrever({ nome: "Procurando", baixo: "Entre os bem avaliados do que você assina" });
        pedido = new AbortController();
        const daLista = new Set(lista().map((t) => t.id));
        const achados = await fonte.aoAcaso({ ids: estado.ajustes.meus, tipo: filtro.tipo || "tudo", genero: filtro.genero || null }, { sinal: pedido.signal });
        titulos = achados.filter((t) => !daLista.has(t.id));
        if (!titulos.length) throw new ErroDaFonte("nada");
      }
      const escolhido = lembrar(sortear(titulos, sairam));
      topo.escrever({ nome: "Hoje tem...", baixo: "Os cartazes estão correndo" });
      // O tempo e o onde assistir do que veio do catálogo chegam enquanto a fita corre.
      const ficha = !escolhido.completo && fonte?.automatica && escolhido.tmdb ? fonte.detalhar(escolhido).catch(() => null) : null;
      await correr(titulos, escolhido);
      resultado = lembrar({ ...escolhido, ...(await ficha) });
      girando = false;
      mostrarResultado();
    } catch (erro) {
      girando = false;
      if (erro.name === "AbortError") return desenhar();
      resultado = null;
      desenhar();
      aviso.replaceChildren(recado("", erro.motivo === "nada" ? "Não achei nada bem avaliado com esses filtros. Tente outro gênero." : explicar(erro)));
    } finally {
      botao.disabled = false;
    }
  }

  return {
    el,
    nome: "Sorteio",
    aoEntrar: desenhar,
    aoMudar: desenhar,
  };
}

