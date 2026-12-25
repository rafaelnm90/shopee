/**
 * O sorteio: para quando a pessoa quer ver algo e não sabe o quê. As caixinhas correm na prateleira e param na sorteada.
 * Quando ela é a continuação de um filme que a pessoa ainda não viu, a fita volta até ele: as sequências são vistas na
 * ordem (README.md, Decisões do Rafael).
 */

import { ErroDaFonte, avisar, esperar, h, icone, linhaCurta, plural, semMovimento } from "./base.js";
import { caixinha } from "./capa.js";
import { cartazesDaFita, filtrar, oQueTemNaLista, ondeVer, porVerNaOrdem, sortear } from "./filtros.js";
import { NOMES_DOS_GENEROS } from "./generos.js";
import { acharPaginas, aprenderSequencias, comPaginas, estado, lista, marcarVisto, naLista } from "./nucleo.js";
import { conhecidos, eloDeFora, explicar, lembrar, letreiro, recado, segmentos, seletor } from "./pecas.js";
import { caminhoNoServico } from "./servicos.js";

const TEMPOS = [["", "Qualquer duração"], ["30", "Até 30 min"], ["60", "Até 1 hora"], ["100", "Até 1h40"], ["130", "Até 2h10"]];
/** Quantas caixinhas passam pela moldura até a sorteada, e quantas a fita mostra de cada lado dela. */
const PASSAM = 22;
const AO_LADO = 4;
const TEMPO_DA_FITA = 3000;
/** O nome da continuação sorteada fica no letreiro por este tempo, e depois a fita volta. */
const TEMPO_DE_LER = 1400;
const TEMPO_DA_VOLTA = 900;

export function criarTelaSorteio() {
  const topo = letreiro({ maximo: 3, altura: 36 });
  // Com a altura já reservada, a fita não pula quando o nome sorteado aparece.
  topo.el.classList.add("alto");
  const filtro = { tipo: "", genero: "", ate: "", servico: "" };
  let deOnde = "lista";
  const sairam = new Set();
  /** O que saiu no sorteio: os filmes por ver antes do sorteado, na ordem, e ele no fim. Vazio, ainda não houve sorteio. */
  let saiu = [];
  /** Onde o que saiu começa na fita, e qual deles está na moldura. */
  let comeco = 0;
  let naMoldura = 0;
  let girando = false;
  /** O número do sorteio que vale: quem muda um filtro no meio dele começa de novo, e o que ainda ia chegar é ignorado. */
  let vez = 0;
  let pedido = null;
  /** O que deu errado no último sorteio: fica na tela até a pessoa tentar de novo, mesmo que a lista mude por trás. */
  let falha = "";
  let naFita = "";
  /** De quem a ficha já foi pedida neste sorteio. */
  const perguntados = new Set();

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
    topo.el, fita, h("div", { class: "comando" }, botao), aviso, acoes, fontes.el,
    h("div", { class: "trilho filtros" }, tipo.el, soOsMeus.el, tempo.el, genero.el));

  const candidatos = () => filtrar(lista(), { ...filtro, estado: "quero", ate: Number(filtro.ate) || 0 }, estado.ajustes.meus);

  function voltarAoComeco() {
    vez++;
    saiu = [];
    falha = "";
    girando = botao.disabled = false;
    pedido?.abort();
    topo.el.classList.remove("correndo");
    for (const corrida of trilho.getAnimations()) corrida.cancel();
    desenhar();
  }

  /** A posição da fita com a caixinha de número `i` no meio da moldura. */
  const noMeio = (i) => `translateX(calc(var(--passo) * ${-i} - var(--caixa) / 2))`;

  async function levarAte(i, { ms = 0, ritmo = "ease-in-out" } = {}) {
    const passos = [{ transform: trilho.style.transform }, { transform: noMeio(i) }];
    trilho.style.transform = noMeio(i);
    if (ms && !semMovimento()) await trilho.animate(passos, { duration: ms, easing: ritmo }).finished.catch(() => {});
  }

  /** Acende, na moldura, o de número `i` do que saiu. */
  function porNaMoldura(i, opcoes) {
    naMoldura = i;
    fita.classList.add("parada");
    trilho.querySelector(".escolhido")?.classList.remove("escolhido");
    trilho.children[comeco + i].classList.add("escolhido");
    return levarAte(comeco + i, opcoes);
  }

  /** As caixinhas paradas na fita antes do sorteio: um pedaço do que está valendo. */
  function encherFita(titulos) {
    const chave = titulos.map((t) => t.id).join();
    if (chave === naFita) return;
    naFita = chave;
    levarAte(AO_LADO);
    trilho.replaceChildren(...titulos.map((t) => h("span", { class: "fita-item" }, caixinha(t))));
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
    if (saiu.length) return mostrarResultado();

    acoes.replaceChildren();
    aviso.replaceChildren(...(falha ? [recado("", falha)] : []));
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
    encherFita(titulos.length ? Array.from({ length: AO_LADO * 2 + 1 }, (_, i) => titulos[i % titulos.length]) : []);
    if (!titulos.length) fita.hidden = true;
  }

  /** O tempo e o streaming do filme que não está na lista: o TMDB responde na hora, e o resultado se completa. */
  async function perguntarPor(t) {
    if (t.completo || naLista(t) || !t.tmdb || !estado.fonte?.automatica || perguntados.has(t.id)) return;
    perguntados.add(t.id);
    const ficha = await estado.fonte.detalhar(t).catch(() => null);
    const i = saiu.indexOf(t);
    if (!ficha || i < 0) return;
    saiu[i] = juntarAoConhecido(ficha);
    if (!girando) mostrarResultado();
  }

  /** O título com o que o app já sabe dele por outras telas; na lista ou fora dela, vale o que `t` diz. */
  const juntarAoConhecido = (t) => (lembrar(t), { ...conhecidos.get(t.id), estado: t.estado });

  const jaVi = (filmes) => () => {
    const desfazer = filmes.map(marcarVisto);
    avisar(filmes.length > 1 ? `Os ${filmes.length} foram para Já vi.` : `${filmes[0].titulo} foi para Já vi.`, ["Desfazer", () => desfazer.reverse().forEach((volta) => volta())]);
  };

  /** Por que o indicado não é o que saiu, ou o que faltou saber do que saiu. */
  function porque(t, antes, sorteado) {
    if (antes.length) {
      const foraDosFiltros = deOnde === "lista" && naLista(t) && !candidatos().some((c) => c.id === t.id);
      return ["Saiu ", h("a", { class: "elo", href: `#t-${sorteado.id}` }, sorteado.titulo), `, mas este vem antes${foraDosFiltros ? ", mesmo fora dos filtros" : ""}.`];
    }
    return t.tipo === "filme" && !t.sequencia ? ["Não consegui ver se ele é continuação de outro filme."] : [];
  }

  /** Mostra o indicado: o primeiro ainda por ver do que saiu. */
  function mostrarResultado() {
    const agora = saiu.map((t) => naLista(t) || t);
    const sorteado = agora.at(-1);
    const antes = agora.slice(0, -1).filter((f) => f.estado !== "visto");
    const lugar = antes.length ? agora.indexOf(antes[0]) : agora.length - 1;
    const t = comPaginas(agora[lugar]);
    if (lugar !== naMoldura) porNaMoldura(lugar, { ms: TEMPO_DA_VOLTA });
    sairam.add(t.id);
    perguntarPor(saiu[lugar]);
    acharPaginas([t]);
    const melhor = ondeVer(t, estado.ajustes.meus)[0];
    const caminho = melhor && caminhoNoServico(melhor, t.titulo);
    // Cada dado fica inteiro na linha: "3 temporadas" não se parte no meio.
    const dados = [...linhaCurta(t).split(" · "), melhor?.nome].filter(Boolean).map((dado) => dado.replaceAll(" ", "\u00a0"));
    topo.escrever({ cima: antes.length ? "Antes, veja" : "Hoje tem", nome: t.titulo, baixo: dados.join(" · ") });
    acoes.replaceChildren(
      ...[
        caminho && caminho.como !== "fora" && eloDeFora(caminho.href, "botao aceso", `Abrir ${melhor.nome}`, icone("abrir")),
        // Quem já viu o que a lista ainda não sabe diz aqui, e a fita anda para o seguinte.
        antes.length && h("button", { type: "button", class: "botao", onclick: jaVi([t]) }, icone("olho"), "Já vi este"),
        antes.length > 1 && h("button", { type: "button", class: "botao", onclick: jaVi(antes) }, `Já vi os ${antes.length} de antes`),
        h("a", { class: "botao", href: `#t-${t.id}` }, "Ver a ficha"),
      ].filter(Boolean));
    const explicacao = porque(t, antes, sorteado);
    aviso.replaceChildren(...(explicacao.length ? [h("p", { class: "na-ordem" }, explicacao)] : []));
    botao.hidden = false;
    botao.lastChild.textContent = "Sortear outro";
  }

  /**
   * Põe as caixinhas na fita e corre até a sorteada. Se há filme por ver antes dela, a fita para ali e volta até ele.
   * `aindaVale` diz se a pessoa não começou de novo no meio do caminho.
   */
  async function correr(titulos, aindaVale) {
    naFita = "";
    const ultimo = saiu.length - 1;
    comeco = AO_LADO + Math.max(0, PASSAM - ultimo);
    trilho.replaceChildren(...cartazesDaFita(titulos, saiu, comeco, AO_LADO).map((t, i) => {
      // O que saiu também abre a ficha, no toque; no teclado, quem abre é o botão de baixo.
      const q = i >= comeco && i <= comeco + ultimo
        ? h("a", { class: "fita-item", href: `#t-${t.id}`, tabindex: "-1" }, caixinha(t))
        : h("span", { class: "fita-item" }, caixinha(t));
      q.querySelector("img")?.setAttribute("loading", "eager");
      return q;
    }));
    fita.hidden = false;
    fita.classList.remove("parada");
    if (!semMovimento()) {
      topo.el.classList.add("correndo");
      levarAte(AO_LADO);
      await levarAte(comeco + ultimo, { ms: TEMPO_DA_FITA, ritmo: "cubic-bezier(.12,.6,.08,1)" });
      if (!aindaVale()) return;
      topo.el.classList.remove("correndo");
      if (ultimo) {
        porNaMoldura(ultimo);
        topo.escrever({ cima: "Saiu", nome: saiu[ultimo].titulo, baixo: "Mas tem um que vem antes" });
        await esperar(TEMPO_DE_LER);
        if (!aindaVale()) return;
      }
    }
    await porNaMoldura(0, { ms: ultimo && TEMPO_DA_VOLTA });
    navigator.vibrate?.(35);
  }

  /** O sorteado com o que ainda falta saber para valer: de que filmes ele é continuação e, no do catálogo, a ficha. */
  async function conhecer(t) {
    if (deOnde === "catalogos") {
      perguntados.add(t.id);
      return juntarAoConhecido({ ...t, ...(await estado.fonte.detalhar(t, { sinal: pedido.signal }).catch(() => null)) });
    }
    if (t.tipo === "filme" && !t.sequencia) {
      topo.escrever({ nome: "Um instante", baixo: "Vendo se é continuação de outro" });
      await aprenderSequencias(t);
    }
    return estado.titulos.get(t.id) || t;
  }

  async function girar() {
    if (girando) return;
    const { fonte } = estado;
    const minha = ++vez;
    const aindaVale = () => minha === vez;
    let titulos = candidatos();
    girando = botao.disabled = true;
    falha = "";
    perguntados.clear();
    acoes.replaceChildren();
    aviso.replaceChildren();
    try {
      if (deOnde === "catalogos") {
        topo.escrever({ nome: "Procurando", baixo: "Entre os bem avaliados do que você assina" });
        pedido = new AbortController();
        const daLista = new Set(lista().map((t) => t.id));
        const achados = await fonte.aoAcaso({ ids: estado.ajustes.meus, tipo: filtro.tipo || "tudo", genero: filtro.genero || null }, { sinal: pedido.signal });
        if (!aindaVale()) return;
        titulos = achados.filter((t) => !daLista.has(t.id));
        if (!titulos.length) throw new ErroDaFonte("nada");
      }
      const sorteado = await conhecer(sortear(titulos, sairam, { quem: (t) => porVerNaOrdem(t, naLista)[0].id }));
      if (!aindaVale()) return;
      saiu = porVerNaOrdem(sorteado, naLista).map(juntarAoConhecido);
      perguntarPor(saiu[0]);
      topo.escrever({ nome: "Hoje tem...", baixo: "Procurando na prateleira" });
      await correr(titulos, aindaVale);
      if (!aindaVale()) return;
      girando = botao.disabled = false;
      mostrarResultado();
    } catch (erro) {
      if (!aindaVale()) return;
      girando = botao.disabled = false;
      saiu = [];
      falha = erro.motivo === "nada" ? "Não achei nada bem avaliado com esses filtros. Tente outro gênero." : explicar(erro);
      desenhar();
    }
  }

  return {
    el,
    nome: "Sorteio",
    aoEntrar: desenhar,
    aoMudar: desenhar,
  };
}

