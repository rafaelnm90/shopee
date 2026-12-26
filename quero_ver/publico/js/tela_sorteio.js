/**
 * O sorteio: para quando a pessoa quer ver algo e não sabe o quê. As caixinhas correm na prateleira e param na sorteada,
 * que sai da lista dela, inteira ou só de um tópico, ou do catálogo de um streaming, sempre com os filtros que ela escolher. Quando a sorteada
 * é a continuação de um filme que a pessoa ainda não viu, a fita volta até ele: as sequências são vistas na ordem. E a
 * série começada continua do próximo episódio (README.md, Decisões do Rafael).
 */

import { ErroDaFonte, avisar, duracao, esperar, h, hoje, icone, linhaCurta, plural, semMovimento } from "./base.js";
import { caixinha } from "./capa.js";
import { andamento, emDia, sigla } from "./episodios.js";
import { cartazesDaFita, escolhasDeAno, filtrar, jaEstreou, oQueTemNaLista, ondeVer, porVerNaOrdem, sortearConhecido } from "./filtros.js";
import { generosDe } from "./generos.js";
import { acharPaginas, aprenderSequencias, comPaginas, estado, lista, marcarVisto, naLista, procurandoPagina, temporadaDe } from "./nucleo.js";
import { botaoJaVi, botaoQuero, conhecidos, eloParaVer, explicar, lembrar, letreiro, naTv, quandoSai, recado, segmentos, seletor, viEpisodio } from "./pecas.js";
import { caminhoNoServico } from "./servicos.js";
import { doTopico } from "./topicos.js";
import { criarTrilhoDeTopicos, escolherTitulos } from "./topicos_na_tela.js";
import { criarTrilho } from "./trilho.js";

const TEMPOS = [["", "Qualquer duração"], ["30", "Até 30 min"], ["60", "Até 1 hora"], ["100", "Até 1h40"], ["130", "Até 2h10"]];
const NOTAS = [["", "Qualquer nota"], ["6", "Nota 6 ou mais"], ["7", "Nota 7 ou mais"], ["8", "Nota 8 ou mais"]];
/** Quantas vezes o sorteio procura um título que a pessoa ainda não tenha e que ainda não tenha saído. */
const TENTATIVAS = 4;
/** Quantas caixinhas passam pela moldura até a sorteada, e quantas a fita mostra de cada lado dela. */
const PASSAM = 22;
const AO_LADO = 4;
const TEMPO_DA_FITA = 3000;
/** O nome da continuação sorteada fica no letreiro por este tempo, e depois a fita volta. */
const TEMPO_DE_LER = 1400;
const TEMPO_DA_VOLTA = 900;
/** Os que já saíram ficam guardados no celular: quem sorteia de novo noutro dia não recebe os mesmos. */
const NO_CELULAR = "quero-ver:sorteio";
const LEMBRA = 300;

function osQueSairam() {
  try {
    const guardados = JSON.parse(localStorage.getItem(NO_CELULAR));
    return new Set(Array.isArray(guardados) ? guardados : []);
  } catch {
    return new Set();
  }
}

function guardarOsQueSairam(sairam) {
  try {
    localStorage.setItem(NO_CELULAR, JSON.stringify([...sairam].slice(-LEMBRA)));
  } catch {
    // Sem onde guardar, valem só enquanto o app está aberto.
  }
}

export function criarTelaSorteio() {
  const topo = letreiro({ maximo: 3, altura: 36 });
  // Com a altura já reservada, a fita não pula quando o nome sorteado aparece.
  topo.el.classList.add("alto");
  const filtro = { topico: "", tipo: "", genero: "", anos: "", ate: "", nota: "", servico: "" };
  /** De onde se sorteia: da "lista" ou do "streaming" escolhido no trilho. */
  let deOnde = "lista";
  /** O catálogo do streaming com os filtros de agora: {chave, chegou}, e depois {total, itens, aoAcaso} ou {erro}. */
  let catalogo = null;
  const sairam = osQueSairam();
  /** O que saiu no sorteio: os filmes por ver antes do sorteado, na ordem, e ele no fim. Vazio, ainda não houve sorteio. */
  let saiu = [];
  /** Onde o que saiu começa na fita, e qual deles está na moldura. */
  let comeco = 0;
  let naMoldura = 0;
  let girando = false;
  /** A pessoa pediu o sorteio de outra tela: ele começa assim que esta abrir. */
  let girarAoEntrar = false;
  /** O número do sorteio que vale: quem muda um filtro no meio dele começa de novo, e o que ainda ia chegar é ignorado. */
  let vez = 0;
  /** O que deu errado no último sorteio: fica na tela até a pessoa tentar de novo, mesmo que a lista mude por trás. */
  let falha = "";
  let naFita = "";
  /** De quem a ficha já foi pedida neste sorteio. */
  const perguntados = new Set();

  const correia = h("div", { class: "fita-trilho" });
  const fita = h("div", { class: "fita", "aria-hidden": "true" }, correia);
  const acoes = h("div", { class: "acoes-do-sorteio" });
  const aviso = h("div", { role: "status" });
  const botao = h("button", { type: "button", class: "botao forte grande", onclick: girar }, icone("dado"), h("span", null, "Sortear"));

  const mudar = (campo) => (valor) => {
    filtro[campo] = valor;
    voltarAoComeco();
  };
  const fontes = segmentos({ rotulo: "Sortear de onde", opcoes: [["lista", "Da minha lista"], ["streaming", "Dos streamings"]], valor: "lista", aoMudar: (v) => {
    deOnde = v;
    voltarAoComeco();
  } });
  const tipo = seletor({ rotulo: "Tipo", opcoes: [["", "Filme e série"], ["filme", "Filmes"], ["serie", "Séries"]], aoMudar: mudar("tipo") });
  const genero = seletor({ rotulo: "Gênero", opcoes: [["", "Qualquer gênero"]], aoMudar: mudar("genero") });
  const ano = seletor({ rotulo: "Ano de lançamento", opcoes: [["", "Qualquer ano"]], aoMudar: mudar("anos") });
  const nota = seletor({ rotulo: "Nota", opcoes: NOTAS, aoMudar: mudar("nota") });
  const tempo = seletor({ rotulo: "Duração", opcoes: TEMPOS, aoMudar: mudar("ate") });
  const soOsMeus = seletor({ rotulo: "Streaming", opcoes: [["", "Em qualquer lugar"], ["meus", "Só no que eu assino"]], aoMudar: mudar("servico") });
  const trilho = criarTrilho({ aoEscolher: voltarAoComeco, aoSaber: () => desenhar() });
  const topicos = criarTrilhoDeTopicos({ escolhe: true, aoEscolher: mudar("topico") });
  const el = h("section", { class: "tela", "aria-label": "Sorteio" },
    topo.el, fita, h("div", { class: "comando" }, botao), aviso, acoes, fontes.el, topicos.el, trilho.el,
    h("div", { class: "filtros-do-sorteio" }, tipo.el, genero.el, ano.el, nota.el, tempo.el, soOsMeus.el));

  const daLista = () => deOnde === "lista";
  const queroVer = () => lista().filter((t) => t.estado === "quero");
  /** O que entra no sorteio da lista: tudo o que ela quer ver ou, com um tópico, só o que é dele. */
  const doSorteio = () => (filtro.topico ? doTopico(filtro.topico, queroVer()) : queroVer());
  /** O que cada um faz aparecer: a continuação, o primeiro filme ainda por ver. */
  const indicadoPor = (t) => porVerNaOrdem(t, naLista)[0];
  /** O que há para ver hoje: sem as séries em dia, até sair episódio novo, e sem o que ainda vai estrear. */
  const paraVer = () => doSorteio().filter((t) => !emDia(t) && jaEstreou(indicadoPor(t)));
  /** O que vale nos dois: o tipo, o gênero, os anos e o tempo. */
  const escolhas = () => ({ tipo: filtro.tipo, genero: filtro.genero, anos: filtro.anos, ate: Number(filtro.ate) });
  const candidatos = () => {
    const { meus } = estado.ajustes;
    return filtrar(paraVer(), { ...escolhas(), servico: meus.length ? filtro.servico : "" }, meus);
  };

  /** Abre o catálogo da escolha de agora, se ele ainda não estiver aberto. */
  function abrirCatalogo() {
    const escolha = { ids: trilho.ids(), ...escolhas(), nota: Number(filtro.nota) };
    const chave = JSON.stringify(escolha);
    if (catalogo?.chave === chave) return;
    catalogo?.parar.abort();
    const este = (catalogo = { chave, parar: new AbortController() });
    este.chegou = estado.fonte.catalogoInteiro(escolha, { sinal: este.parar.signal })
      .then((aberto) => Object.assign(este, aberto), (erro) => Object.assign(este, { erro }))
      .then(() => este === catalogo && desenhar());
  }

  function tentarDeNovo() {
    catalogo = null;
    voltarAoComeco();
  }

  function voltarAoComeco() {
    vez++;
    saiu = [];
    falha = "";
    girando = botao.disabled = false;
    topo.el.classList.remove("correndo");
    for (const corrida of correia.getAnimations()) corrida.cancel();
    desenhar();
  }

  /** A posição da fita com a caixinha de número `i` no meio da moldura. */
  const noMeio = (i) => `translateX(calc(var(--passo) * ${-i} - var(--caixa) / 2))`;

  async function levarAte(i, { ms = 0, ritmo = "ease-in-out" } = {}) {
    const passos = [{ transform: correia.style.transform }, { transform: noMeio(i) }];
    correia.style.transform = noMeio(i);
    if (ms && !semMovimento()) await correia.animate(passos, { duration: ms, easing: ritmo }).finished.catch(() => {});
  }

  /** Acende, na moldura, o de número `i` do que saiu. */
  function porNaMoldura(i, opcoes) {
    naMoldura = i;
    fita.classList.add("parada");
    correia.querySelector(".escolhido")?.classList.remove("escolhido");
    correia.children[comeco + i].classList.add("escolhido");
    return levarAte(comeco + i, opcoes);
  }

  /** As caixinhas paradas na fita antes do sorteio: um pedaço do que está valendo. */
  function encherFita(titulos) {
    const chave = titulos.map((t) => t.id).join();
    if (chave === naFita) return;
    naFita = chave;
    levarAte(AO_LADO);
    correia.replaceChildren(...titulos.map((t) => h("span", { class: "fita-item" }, caixinha(t))));
  }

  /** Os filtros que valem para de onde se sorteia, cada um só com o que acha alguma coisa. */
  function arrumarFiltros() {
    const temCatalogo = Boolean(estado.fonte?.catalogoInteiro);
    fontes.el.hidden = !temCatalogo;
    if (!temCatalogo && !daLista()) {
      deOnde = "lista";
      fontes.marcar(deOnde);
    }
    trilho.el.hidden = nota.el.hidden = daLista();
    topicos.el.hidden = !daLista() || !lista().length;
    filtro.topico = topicos.oferecer(filtro.topico);
    soOsMeus.el.hidden = !daLista() || !estado.ajustes.meus.length;
    const tem = daLista() ? oQueTemNaLista(paraVer()) : { generos: generosDe(filtro.tipo), anos: null };
    filtro.genero = genero.oferecer([["", "Qualquer gênero"], ...tem.generos.map((g) => [g, g])], filtro.genero);
    filtro.anos = ano.oferecer(escolhasDeAno(tem.anos), filtro.anos);
  }

  /** O que há para sortear agora: os títulos que enchem a fita, o que o letreiro diz deles e, sem nenhum, o recado. */
  function noSorteio() {
    if (daLista()) {
      const titulos = candidatos();
      const { topico } = filtro;
      if (titulos.length) return { titulos, conta: `${plural(titulos.length, "título", "títulos")} ${topico ? `em ${topico}` : "no sorteio"}` };
      return { titulos, conta: "Nada no sorteio", vazio: paraVer().length
        ? recado("Nada com esses filtros", "Mude os filtros aqui embaixo para voltar a sortear.")
        : topico ? recado(doTopico(topico).length ? `Nada para ver em ${topico}` : `${topico} ainda está vazio`,
          doTopico(topico).length ? "O que está nele você já viu, ou ainda vai sair." : "Diga quais títulos da sua lista são daqui.",
          ["Pôr títulos", () => escolherTitulos(topico, voltarAoComeco)])
        : queroVer().length ? recado(...(queroVer().every(emDia)
          ? ["Você está em dia", "As séries da sua lista esperam episódio novo. Ponha outros títulos para sortear."]
          : ["Nada para ver ainda", "O que está na sua lista ainda vai sair. Ponha outros títulos para sortear."]), ["Ver os catálogos", "#catalogos"])
        : recado("Sua lista está vazia", "O sorteio tira um título do que você quer ver. Ponha alguns primeiro.", ["Ver os catálogos", "#catalogos"]) };
    }
    const { total, itens = [], erro } = catalogo;
    if (erro) return { titulos: [], conta: trilho.nome(), vazio: recado("", explicar(erro), ["Tentar de novo", tentarDeNovo]) };
    if (total) return { titulos: itens, conta: `${plural(total, "título", "títulos")} ${trilho.em()}` };
    if (total === undefined) return { titulos: [], conta: "Contando os títulos…" };
    return { titulos: [], conta: "Nada no sorteio", vazio: trilho.acompanhado()
      ? recado("Nada com esses filtros", "Mude os filtros aqui embaixo ou escolha outro streaming.")
      : recado("Sem catálogo aqui", "O TMDB, de onde vêm os catálogos, não acompanha esse streaming.") };
  }

  function desenhar() {
    if (!daLista()) trilho.entrar();
    arrumarFiltros();
    if (girando) return;
    if (!daLista()) abrirCatalogo();
    if (saiu.length) return mostrarResultado();
    const { titulos, conta, vazio } = noSorteio();
    topo.escrever({ nome: "O que ver hoje?", baixo: conta });
    acoes.replaceChildren();
    aviso.replaceChildren(...[vazio || (falha && recado("", falha))].filter(Boolean));
    botao.lastChild.textContent = "Sortear";
    botao.hidden = fita.hidden = Boolean(vazio);
    fita.classList.remove("parada");
    if (titulos.length) encherFita(Array.from({ length: AO_LADO * 2 + 1 }, (_, i) => titulos[i % titulos.length]));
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

  /** Onde ver o indicado: no streaming de que se sorteia ou, sem ele, no melhor para a pessoa. */
  function ondeVerO(t) {
    const doTrilho = daLista() ? [] : trilho.ids();
    const primeiro = ondeVer(t, doTrilho)[0];
    return doTrilho.includes(primeiro?.s) ? primeiro : ondeVer(t, estado.ajustes.meus)[0];
  }

  /** Por que o indicado não é o que saiu, ou o que faltou saber do que saiu. */
  function porque(t, antes, sorteado) {
    if (antes.length) {
      const foraDosFiltros = daLista() && naLista(t) && !candidatos().some((c) => c.id === t.id);
      const foraDoStreaming = !daLista() && t.onde && !ondeVer(t).some((s) => trilho.ids().includes(s.s));
      return ["Saiu ", h("a", { class: "elo", href: `#t-${sorteado.id}` }, sorteado.titulo), `, mas este vem antes${foraDosFiltros ? ", mesmo fora dos filtros" : foraDoStreaming ? `, e não está ${trilho.em()}` : ""}.`];
    }
    if (t.tipo === "serie") return daSerie(t);
    return t.sequencia ? [] : ["Não consegui ver se ele é continuação de outro filme."];
  }

  /** O que se sabe do episódio da vez: {proximo, vistos, total} e, quando o TMDB responde, o `sobre` dele. */
  function episodioDe(t) {
    if (t.tipo !== "serie" || !t.porTemporada || t.estado === "visto") return {};
    const agora = andamento(t);
    return { ...agora, sobre: agora.proximo && temporadaDe(t, agora.proximo.temporada)?.[agora.proximo.episodio - 1] };
  }

  /** De que episódio a pessoa continua, ou por qual começa. */
  function daSerie(t) {
    const { proximo, vistos, total, sobre } = episodioDe(t);
    if (!total) return [];
    if (!proximo) return ["Você está em dia.", t.proximoEm >= hoje() && ` O próximo episódio sai ${quandoSai(t)}.`].filter(Boolean);
    return [`${vistos ? "Continue no" : "Comece pelo"} ${sigla(t, proximo)}${sobre?.nome ? `, “${sobre.nome}”` : ""}.`];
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
    guardarOsQueSairam(sairam);
    perguntarPor(saiu[lugar]);
    acharPaginas([t]);
    const melhor = ondeVerO(t);
    const caminho = melhor && caminhoNoServico(melhor, t.titulo);
    const { proximo, vistos, sobre } = episodioDe(t);
    // Com as temporadas à vista já se sabe que é série, e a linha cabe inteira no letreiro.
    const daObra = proximo && vistos ? [sigla(t, proximo), duracao(sobre?.minutos || t.duracao)] : linhaCurta(t, { comTipo: !t.temporadas }).split(" · ");
    // Cada dado fica inteiro na linha: "3 temporadas" não se parte no meio.
    const dados = [...daObra, melhor?.nome].filter(Boolean).map((dado) => dado.replaceAll(" ", "\u00a0"));
    topo.escrever({ cima: antes.length ? "Antes, veja" : "Hoje tem", nome: t.titulo, baixo: dados.join(" · ") });
    acoes.replaceChildren(
      ...[
        caminho && eloParaVer(t, melhor, caminho, "botao aceso", `Abrir ${melhor.nome}`, icone("abrir")),
        proximo && h("button", { type: "button", class: "botao", onclick: () => viEpisodio(t, proximo) }, icone("feito"), "Vi este episódio"),
        !daLista() && botaoQuero(t),
        // Quem já viu o que a lista ainda não sabe diz aqui, e a fita anda para o seguinte.
        antes.length ? h("button", { type: "button", class: "botao", onclick: jaVi([t]) }, icone("olho"), "Já vi este") : botaoJaVi(t),
        antes.length > 1 && h("button", { type: "button", class: "botao", onclick: jaVi(antes) }, `Já vi os ${antes.length} de antes`),
        naTv(t),
        h("a", { class: "botao", href: `#t-${t.id}` }, "Ver a ficha"),
      ].filter(Boolean));
    const explicacao = porque(t, antes, sorteado);
    const soNaEntrada = caminho?.como === "inicio" && !procurandoPagina(t);
    aviso.replaceChildren(...[
      explicacao.length && h("p", { class: "na-ordem" }, explicacao),
      soNaEntrada && h("p", { class: "na-ordem apoio" }, "O nome vai copiado: é só colar na busca."),
    ].filter(Boolean));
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
    correia.replaceChildren(...cartazesDaFita(titulos, saiu, comeco, AO_LADO).map((t, i) => {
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

  /** Um punhado de títulos ao acaso do streaming, sem os que a pessoa já pôs na lista ou já viu. */
  async function doCatalogo() {
    const este = catalogo;
    await este.chegou;
    if (este.erro) throw este.erro;
    for (let i = 0; i < TENTATIVAS; i++) {
      const novos = (await este.aoAcaso({ sinal: este.parar.signal })).filter((t) => !naLista(t));
      if (novos.length) return novos.map(juntarAoConhecido);
    }
    throw new ErroDaFonte("nada");
  }

  /** O sorteado com o que ainda falta saber para valer: de que filmes ele é continuação e, no do streaming, a ficha. */
  async function conhecer(t) {
    if (!daLista()) {
      perguntados.add(t.id);
      return juntarAoConhecido({ ...t, ...(await estado.fonte.detalhar(t, { sinal: catalogo.parar.signal }).catch(() => null)) });
    }
    if (t.tipo === "filme" && !t.sequencia) {
      topo.escrever({ nome: "Um instante", baixo: "Vendo se é continuação de outro" });
      await aprenderSequencias(t);
    }
    return estado.titulos.get(t.id) || t;
  }

  async function girar() {
    if (girando) return;
    const minha = ++vez;
    const aindaVale = () => minha === vez;
    girando = botao.disabled = true;
    falha = "";
    perguntados.clear();
    acoes.replaceChildren();
    aviso.replaceChildren();
    // Quem estava lá embaixo, nos filtros, sobe até o letreiro, onde o nome vai aparecer.
    if (topo.el.getBoundingClientRect().top < 0) scrollTo({ top: 0, behavior: semMovimento() ? "auto" : "smooth" });
    try {
      if (!daLista()) topo.escrever({ nome: "Procurando", baixo: trilho.nome() });
      const titulos = daLista() ? candidatos() : await doCatalogo();
      if (!aindaVale()) return;
      const sorteado = await sortearConhecido(titulos, sairam, { quem: (t) => indicadoPor(t).id, conhecer, tentativas: TENTATIVAS });
      if (!aindaVale()) return;
      saiu = porVerNaOrdem(sorteado, naLista).map(juntarAoConhecido);
      perguntarPor(saiu[0]);
      // Com a página achada enquanto a fita corre, o Abrir já aparece indo direto a ela.
      acharPaginas([saiu[0]]);
      topo.escrever({ nome: "Hoje tem...", baixo: "Procurando na prateleira" });
      await correr(titulos, aindaVale);
      if (!aindaVale()) return;
      girando = botao.disabled = false;
      mostrarResultado();
    } catch (erro) {
      if (!aindaVale()) return;
      girando = botao.disabled = false;
      saiu = [];
      falha = erro.motivo === "nada" ? "O que saiu com esses filtros já está na sua lista. Sorteie de novo ou mude os filtros." : explicar(erro);
      desenhar();
    }
  }

  return {
    el,
    nome: "Sorteio",
    aoEntrar() {
      desenhar();
      if (girarAoEntrar && !botao.hidden) girar();
      girarAoEntrar = false;
    },
    aoMudar: desenhar,
    /** Só o que é do tópico, sem os filtros de antes: o sorteio começa sozinho quando a tela abrir. */
    sortearDe(topico) {
      deOnde = "lista";
      fontes.marcar(deOnde);
      Object.assign(filtro, { topico, tipo: "", genero: "", anos: "", ate: "", servico: "" });
      for (const seletor of [tipo, genero, ano, tempo, soOsMeus]) seletor.escolher("");
      voltarAoComeco();
      girarAoEntrar = true;
    },
  };
}

