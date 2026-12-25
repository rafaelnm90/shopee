/** A estante: a lista inteira do que a pessoa quer ver ou já viu, com os filtros. Abre pelo Ver tudo da tela inicial. */

import { h, icone } from "./base.js";
import { ORDENS_DA_LISTA, contar, filtrar, oQueTemNaLista, ordenar } from "./filtros.js";
import { estado, lista } from "./nucleo.js";
import { caixinhasVazias, cartaoDaLista, contagem, grade, recado, segmentos, seletor } from "./pecas.js";

/** Com menos títulos que isso, a estante inteira cabe na tela e os filtros só tomariam o lugar dela. */
const COM_FILTRO = 7;

export function criarTelaEstante({ aoVoltar }) {
  const filtro = { estado: "quero", tipo: "", servico: "", genero: "", ordem: "recentes" };
  const quantos = h("p", { class: "apoio" });
  const grid = grade(cartaoDaLista, { rotulo: "Títulos da lista" });
  const recados = h("div");

  const mudar = (campo) => (valor) => {
    filtro[campo] = valor;
    desenhar();
  };
  const abas = segmentos({ rotulo: "Mostrar", opcoes: [["quero", "Para ver"], ["visto", "Já vi"]], valor: "quero", aoMudar: mudar("estado") });
  const tipo = seletor({ rotulo: "Tipo", opcoes: [["", "Filme e série"], ["filme", "Filmes"], ["serie", "Séries"]], aoMudar: mudar("tipo") });
  const servico = seletor({ rotulo: "Streaming", opcoes: [["", "Qualquer streaming"]], aoMudar: mudar("servico") });
  const genero = seletor({ rotulo: "Gênero", opcoes: [["", "Qualquer gênero"]], aoMudar: mudar("genero") });
  const ordem = seletor({ rotulo: "Ordem", opcoes: Object.entries(ORDENS_DA_LISTA).map(([v, o]) => [v, o.nome]), aoMudar: mudar("ordem") });
  const seletores = h("div", { class: "trilho filtros" }, tipo.el, servico.el, genero.el, ordem.el);
  const el = h("section", { class: "tela estante", "aria-label": "Estante" },
    h("header", { class: "barra-de-titulo" }, h("button", { type: "button", class: "botao-icone", "aria-label": "Voltar", onclick: aoVoltar }, icone("voltar")), h("h1", null, "Estante"), quantos),
    abas.el, seletores, grid.el, recados);

  function limparFiltros() {
    Object.assign(filtro, { tipo: "", servico: "", genero: "" });
    for (const s of [tipo, servico, genero]) s.escolher("");
    desenhar();
  }

  function recadoDaVez(todos) {
    if (!todos.length) return recado("Sua estante está vazia", "Escolha títulos nos catálogos dos streamings ou busque pelo nome.", ["Ver os catálogos", "#catalogos"]);
    if (filtro.tipo || filtro.servico || filtro.genero) return recado("Nada com esses filtros", "", ["Limpar os filtros", limparFiltros]);
    if (filtro.estado === "visto") return recado("Você ainda não marcou nada como visto", "Abra um título e toque em Já vi. Ele sai do sorteio e vem para cá.");
    return recado("Você já viu tudo da lista", "Hora de pôr mais títulos.", ["Ver os catálogos", "#catalogos"]);
  }

  function desenhar() {
    if (!estado.pronto) {
      abas.el.hidden = seletores.hidden = true;
      return recados.replaceChildren(caixinhasVazias(6));
    }
    const todos = lista();
    const paraVer = todos.filter((t) => t.estado === "quero").length;
    abas.el.hidden = !todos.length;
    seletores.hidden = todos.length < COM_FILTRO && !filtro.tipo && !filtro.servico && !filtro.genero;
    abas.escrever("quero", `Para ver ${paraVer}`);
    abas.escrever("visto", `Já vi ${todos.length - paraVer}`);

    const tem = oQueTemNaLista(todos.filter((t) => t.estado === filtro.estado));
    const { meus } = estado.ajustes;
    filtro.servico = servico.oferecer([["", "Qualquer streaming"], ...(meus.length ? [["meus", "Só os meus"]] : []), ...tem.servicos.map((s) => [s.id, `${s.nome} (${s.quantos})`])], filtro.servico);
    filtro.genero = genero.oferecer([["", "Qualquer gênero"], ...tem.generos.map((g) => [g, g])], filtro.genero);

    const visiveis = ordenar(filtrar(todos, filtro, meus), filtro.ordem);
    quantos.textContent = contagem(contar(visiveis));
    grid.mostrar(visiveis);
    recados.replaceChildren(...(visiveis.length ? [] : [recadoDaVez(todos)]));
  }

  return {
    el,
    nome: "Estante",
    aoEntrar: desenhar,
    aoMudar: desenhar,
    /** Escolhe a aba antes de a tela abrir: "quero" ou "visto". */
    mostrar(qual) {
      filtro.estado = qual;
      abas.marcar(qual);
    },
  };
}
