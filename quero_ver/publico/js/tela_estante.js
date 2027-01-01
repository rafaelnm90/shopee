/**
 * A estante: a lista inteira, ou só um tópico dela, em partes: o que há para ver, o que a pessoa está assistindo, as séries que esperam
 * episódio e o que ela já viu. Com um tópico escolhido, ela é a página dele: dali se sorteia só dele, também sem parar na TV, e se diz o
 * que é dele.
 */

import { estaAssistindo, naTvAgora } from "./ajudante.js";
import { h, icone } from "./base.js";
import { ORDENS_DA_LISTA, contar, filtrar, oQueTemNaLista, ordenar, parteDaLista, pelaData } from "./filtros.js";
import { abrirMistura, botaoDoAutomatico } from "./mistura_na_tela.js";
import { recadoDaTv } from "./na_tv.js";
import { estado, lista } from "./nucleo.js";
import { caixinhasVazias, cartaoDaComecada, cartaoDaLista, contagem, grade, recado, segmentos, seletor } from "./pecas.js";
import { ASSINA, NAO_ASSINA } from "./servicos.js";
import { mesmoTopico } from "./titulo.js";
import { doTopico, paraOTopico } from "./topicos.js";
import { criarTrilhoDeTopicos, escolherTitulos, mudarTopico } from "./topicos_na_tela.js";

/** Com menos títulos que isso, a estante inteira cabe na tela e os filtros só tomariam o lugar dela. */
const COM_FILTRO = 7;
/** O que a pessoa está assistindo também continua no que há para ver. */
const PARTES = { quero: "Para ver", assistindo: "Assistindo", espera: "Esperando", visto: "Já vi" };
const daParte = (parte) => (t) => (parte === "assistindo" ? estaAssistindo(t) : parteDaLista(t) === parte);

/** `aoSortear` recebe o tópico de que sortear. */
export function criarTelaEstante({ aoVoltar, aoSortear }) {
  const filtro = { parte: "quero", topico: "", tipo: "", servico: "", genero: "", ordem: "recentes" };
  const nome = h("h1");
  const lapis = h("button", { type: "button", class: "botao-icone", "aria-label": "Mudar o tópico", onclick: () => mudarTopico(filtro.topico, irAoTopico) }, icone("lapis"));
  const quantos = h("p", { class: "apoio" });
  const grid = grade(cartaoDaLista, { rotulo: "Títulos da lista" });
  /** A do que ela está assistindo diz o próximo episódio, ou onde parou. */
  const comecadas = grade(cartaoDaComecada, { rotulo: "Assistindo" });
  const recados = h("div");

  const mudar = (campo) => (valor) => {
    filtro[campo] = valor;
    desenhar();
  };
  const irAoTopico = mudar("topico");
  const topicos = criarTrilhoDeTopicos({ escolhe: true, aoEscolher: irAoTopico });
  const porTitulos = () => escolherTitulos(filtro.topico, desenhar);
  const sortear = h("button", { type: "button", class: "botao forte", onclick: () => aoSortear(filtro.topico) }, icone("dado"), "Sortear");
  const automatico = botaoDoAutomatico("Acaba um episódio, começa o de outra série", () => abrirMistura({ topico: filtro.topico, titulos: doTopico(filtro.topico) }));
  const doTopicoAberto = h("div", { class: "do-topico" }, sortear, h("button", { type: "button", class: "botao", onclick: porTitulos }, icone("mais"), "Pôr títulos"), automatico);
  const naTv = recadoDaTv();
  const parecem = h("p");
  /** O que entrou na lista há pouco e parece ser do tópico: nada entra nele sem a pessoa dizer. */
  const sugestao = h("div", { class: "novidades" }, parecem, h("div", { class: "botoes" }, h("button", { type: "button", class: "botao", onclick: porTitulos }, "Escolher")));
  const abas = segmentos({ rotulo: "Mostrar", opcoes: Object.entries(PARTES), valor: "quero", aoMudar: mudar("parte") });
  abas.el.classList.add("partes");
  const tipo = seletor({ rotulo: "Tipo", opcoes: [["", "Filme e série"], ["filme", "Filmes"], ["serie", "Séries"]], aoMudar: mudar("tipo") });
  const servico = seletor({ rotulo: "Streaming", opcoes: [["", "Qualquer streaming"]], aoMudar: mudar("servico") });
  const genero = seletor({ rotulo: "Gênero", opcoes: [["", "Qualquer gênero"]], aoMudar: mudar("genero") });
  const ordem = seletor({ rotulo: "Ordem", opcoes: Object.entries(ORDENS_DA_LISTA).map(([v, o]) => [v, o.nome]), aoMudar: mudar("ordem") });
  const seletores = h("div", { class: "trilho filtros" }, tipo.el, servico.el, genero.el, ordem.el);
  const el = h("section", { class: "tela estante", "aria-label": "Estante" },
    h("header", { class: "barra-de-titulo" }, h("button", { type: "button", class: "botao-icone", "aria-label": "Voltar", onclick: aoVoltar }, icone("voltar")), nome, lapis, quantos),
    topicos.el, doTopicoAberto, naTv.el, sugestao, abas.el, seletores, grid.el, comecadas.el, recados);

  function limparFiltros() {
    Object.assign(filtro, { tipo: "", servico: "", genero: "" });
    for (const s of [tipo, servico, genero]) s.escolher("");
    desenhar();
  }

  function recadoDaVez(todos) {
    if (!todos.length && filtro.topico) return recado(`${filtro.topico} ainda está vazio`, "Diga quais títulos da sua lista são daqui. Eles continuam na lista geral.", ["Pôr títulos", porTitulos]);
    if (!todos.length) return recado("Sua estante está vazia", "Escolha títulos nos catálogos dos streamings ou busque pelo nome.", ["Ver os catálogos", "#catalogos"]);
    if (filtro.tipo || filtro.servico || filtro.genero) return recado("Nada com esses filtros", "", ["Limpar os filtros", limparFiltros]);
    if (filtro.parte === "assistindo") return recado("Nada começado por enquanto", "O que você começar a ver fica aqui até acabar, com o próximo episódio ou o ponto em que parou.");
    if (filtro.parte === "espera") return recado("Nenhuma série esperando episódio", "A que você já viu até onde ela vai fica aqui e, quando sai o próximo, volta sozinha para Assistindo.");
    if (filtro.parte === "visto") return recado("Você ainda não marcou nada como visto", "Abra um título e toque em Já vi. Ele sai do sorteio e vem para cá.");
    if (filtro.topico) return recado(`Nada para ver em ${filtro.topico}`, "O que está nele você já viu, ou espera episódio novo.", ["Pôr títulos", porTitulos]);
    return recado("Você já viu tudo da lista", "Hora de pôr mais títulos.", ["Ver os catálogos", "#catalogos"]);
  }

  /** A página do tópico: o nome, o lápis, os botões dele e o que da lista parece ser dele. */
  function desenharTopico(todos) {
    filtro.topico = topicos.oferecer(filtro.topico);
    const { topico } = filtro;
    nome.textContent = topico || "Estante";
    lapis.hidden = !topico;
    // No tópico, as abas já dizem quantos são, e o nome dele pode ser comprido.
    quantos.hidden = Boolean(topico);
    topicos.el.hidden = !lista().length;
    const dele = topico ? doTopico(topico) : [];
    doTopicoAberto.hidden = !dele.length;
    const paraVer = dele.filter(daParte("quero"));
    sortear.disabled = !paraVer.length;
    const passando = topico && mesmoTopico(naTvAgora()?.mistura?.topico, topico) ? naTvAgora() : null;
    naTv.mostrar(passando);
    // Quem põe na TV é o ajudante, que não existe dentro do Claude, e só séries têm um episódio atrás do outro.
    automatico.hidden = estado.noClaude || Boolean(passando) || !paraVer.some((t) => t.tipo === "serie");
    const novos = dele.length ? paraOTopico(topico) : [];
    sugestao.hidden = !novos.length;
    parecem.textContent = novos.length > 1 ? `${novos.length} títulos da sua lista parecem ser daqui.` : novos.map((t) => `${t.titulo} parece ser daqui.`).join();
    return topico ? dele : todos;
  }

  function desenhar() {
    if (!estado.pronto) {
      nome.textContent = "Estante";
      for (const parte of [lapis, topicos.el, doTopicoAberto, sugestao, abas.el, seletores]) parte.hidden = true;
      return recados.replaceChildren(caixinhasVazias(6));
    }
    const todos = desenharTopico(lista());
    abas.el.hidden = !todos.length;
    seletores.hidden = todos.length < COM_FILTRO && !filtro.tipo && !filtro.servico && !filtro.genero;
    for (const [parte, nome] of Object.entries(PARTES)) abas.escrever(parte, `${nome} `, h("b", null, String(todos.filter(daParte(parte)).length)));

    const daqui = todos.filter(daParte(filtro.parte));
    const tem = oQueTemNaLista(daqui);
    const { meus } = estado.ajustes;
    const dosServicos = (dela) => tem.servicos.filter((s) => meus.includes(s.id) === dela).map((s) => [s.id, `${s.nome} (${s.quantos})`]);
    filtro.servico = servico.oferecer([["", "Qualquer streaming"], ...(meus.length
      ? [["meus", "Só os meus"], { grupo: ASSINA, opcoes: dosServicos(true) }, { grupo: NAO_ASSINA, opcoes: dosServicos(false) }] : dosServicos(false))], filtro.servico);
    filtro.genero = genero.oferecer([["", "Qualquer gênero"], ...tem.generos.map((g) => [g, g])], filtro.genero);

    // A série que espera episódio fica sempre na ordem dele: a do mais próximo primeiro.
    const espera = filtro.parte === "espera";
    ordem.el.hidden = espera;
    const servem = filtrar(daqui, filtro, meus);
    const visiveis = espera ? pelaData(servem) : ordenar(servem, filtro.ordem);
    quantos.textContent = contagem(contar(visiveis));
    const daVez = filtro.parte === "assistindo" ? comecadas : grid;
    for (const qual of [grid, comecadas]) {
      qual.el.hidden = qual !== daVez;
      qual.mostrar(qual === daVez ? visiveis : []);
    }
    recados.replaceChildren(...(visiveis.length ? [] : [recadoDaVez(todos)]));
  }

  return {
    el,
    nome: "Estante",
    aoEntrar: desenhar,
    aoMudar: desenhar,
    /** Escolhe a aba, uma das PARTES, e o tópico, antes de a tela abrir. */
    mostrar(qual, topico = "") {
      filtro.parte = qual;
      filtro.topico = topico;
      abas.marcar(qual);
    },
  };
}
