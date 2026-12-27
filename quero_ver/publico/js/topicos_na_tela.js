/** O que as telas mostram dos tópicos: a fileira deles, a tela do nome, a lista para pôr títulos e os da ficha. */

import { avisar, h, icone, linhaCurta } from "./base.js";
import { ordenar } from "./filtros.js";
import { estado, lista } from "./nucleo.js";
import { abrirPorCima, botaoDoTitulo, criarListaPorCima, divisaDaLista, linhaDaLista } from "./por_cima.js";
import { MAIOR_TOPICO, estaNoTopico, mesmoTopico } from "./titulo.js";
import { apagarTopico, conferiuTopico, criarTopico, doTopico, osTopicos, parecemDe, porNoTopico, renomearTopico } from "./topicos.js";

/** Nomes prontos, a um toque, para quem ainda não tem um. */
const PRONTOS = ["Desenho", "Sitcom", "Anime", "Terror", "Em família"];
/** Com menos títulos que isso, a lista cabe em pouco mais de uma tela, e a busca só tomaria o lugar dela. */
const COM_BUSCA = 12;

const juntos = new Intl.ListFormat("pt-BR", { type: "conjunction" });

/** A tela do nome de um tópico: o novo ou, com o `antes`, o que muda de nome ou é apagado. */
function pedirNome({ titulo, antes = "", explicacao, botao, aoDizer, aoApagar }) {
  const campo = h("input", { type: "text", id: "nome-do-topico", maxlength: MAIOR_TOPICO, value: antes, autocomplete: "off", autocapitalize: "sentences", enterkeyhint: "done" });
  const resposta = h("p", { class: "resposta", role: "status" });
  const responder = (nome) => {
    if (!nome.trim()) return (resposta.textContent = "Escreva um nome.");
    el.close();
    aoDizer(nome);
  };
  const prontos = antes ? [] : PRONTOS.filter((nome) => !osTopicos().some((outro) => mesmoTopico(outro, nome)));
  const el = abrirPorCima({ classe: "do-nome", titulo },
    h("div", { class: "rolo" },
      h("p", { class: "apoio" }, explicacao),
      prontos.length > 0 && h("div", { class: "placas" }, prontos.map((nome) => h("button", { type: "button", class: "placa-botao", onclick: () => responder(nome) }, nome))),
      h("form", { class: "formulario", onsubmit: (evento) => {
        evento.preventDefault();
        responder(campo.value);
      } }, h("label", { for: campo.id }, prontos.length ? "Ou escreva outro nome" : "Nome do tópico"), campo, resposta, h("button", { type: "submit", class: "botao forte" }, botao)),
      aoApagar && h("button", { type: "button", class: "botao", onclick: () => {
        el.close();
        aoApagar();
      } }, "Apagar o tópico")));
}

const pedirNovo = (aoCriar) => pedirNome({
  titulo: "Novo tópico", botao: "Criar o tópico", aoDizer: (nome) => aoCriar(criarTopico(nome)),
  explicacao: "Um tópico junta títulos da sua lista, como os desenhos. Eles continuam na lista geral, e dá para sortear só dele.",
});

/** Muda o nome do tópico ou o apaga. O `aoMudar` recebe o nome que ficou, ou "" quando ele não existe mais. */
export const mudarTopico = (topico, aoMudar) => pedirNome({
  titulo: "Mudar o tópico", antes: topico, botao: "Guardar o nome", aoDizer: (nome) => aoMudar(renomearTopico(topico, nome)),
  explicacao: "Apagar o tópico não tira nenhum título da lista.",
  aoApagar() {
    const desfazer = apagarTopico(topico);
    aoMudar("");
    avisar(`Apaguei o tópico ${topico}. Os títulos continuam na lista.`, ["Desfazer", desfazer]);
  },
});

/** A lista toda, para dizer o que é do tópico: primeiro o que já é ou parece ser dele, depois o resto, e no fim o que a pessoa já viu. */
export function escolherTitulos(topico, aoFechar = () => {}) {
  const todos = ordenar(lista(), "recentes").sort((a, b) => (a.estado === "visto") - (b.estado === "visto"));
  if (!todos.length) return aoFechar();
  const parecidos = parecemDe(topico, todos);
  const daqui = todos.filter((t) => estaNoTopico(t, topico) || parecidos.includes(t));
  const resto = todos.filter((t) => !daqui.includes(t));
  const linha = (t) => linhaDaLista(`${t.titulo} ${t.original || ""}`, botaoDoTitulo(t, {
    aceso: estaNoTopico(t, topico), apoio: [linhaCurta(t), t.estado === "visto" && "Já vi"].filter(Boolean).join(" · "), aoTocar: (entra) => porNoTopico(t.id, topico, entra),
  }));
  const comBusca = todos.length > COM_BUSCA;
  const porCima = criarListaPorCima({
    classe: `dos-titulos ${comBusca ? "com-busca" : ""}`, titulo: `Pôr em ${topico}`, antes: h("p", null, "Toque nos que são daqui. Eles continuam na lista geral."),
    procurar: comBusca && "Procurar na sua lista", nenhum: (nome) => `Nada na sua lista com o nome "${nome}".`, sair: "Pronto",
    aoFechar() {
      porCima.el.remove();
      aoFechar();
    },
  });
  porCima.mostrar([...daqui.map(linha), ...(daqui.length && resto.length ? [divisaDaLista("O resto da sua lista")] : []), ...resto.map(linha)]);
  document.body.append(porCima.el);
  porCima.abrir();
  conferiuTopico(topico);
}

const placaDeNovo = (rotulo, aoTocar) => h("button", { type: "button", class: "placa-botao nova", onclick: aoTocar }, icone("mais"), rotulo);

/**
 * A fileira dos tópicos, com o botão de criar outro no fim. Quando ela `escolhe`, o aceso é o que vale, e Tudo é a lista inteira;
 * quando não, cada um é um atalho e diz quantos títulos tem.
 */
export function criarTrilhoDeTopicos({ escolhe = false, aoEscolher }) {
  const el = h("div", { class: "trilho topicos", role: "group", "aria-label": "Tópicos" });
  const novo = placaDeNovo("Novo tópico", () => pedirNovo((topico) => escolherTitulos(topico, () => escolhe && aoEscolher(topico))));
  let desenhado = "";
  return {
    el,
    /** Mostra os que existem e devolve o escolhido, ou "" quando ele não existe mais. */
    oferecer(escolhido = "") {
      const topicos = osTopicos();
      const vale = topicos.find((topico) => mesmoTopico(topico, escolhido)) || "";
      const placas = [...(escolhe && topicos.length ? [["", "Tudo"]] : []), ...topicos.map((topico) => [topico, topico, escolhe ? null : String(doTopico(topico).length)])];
      // Só refaz as placas quando elas mudam: quem toca numa continua com o foco nela.
      if (JSON.stringify(placas) !== desenhado) {
        desenhado = JSON.stringify(placas);
        el.replaceChildren(...placas.map(([topico, nome, quantos]) => h("button", { type: "button", class: "placa-botao", dados: { topico }, onclick: () => aoEscolher(topico) }, nome, quantos && [" ", h("b", null, quantos)])), novo);
      }
      if (escolhe) for (const placa of el.querySelectorAll("[data-topico]")) placa.setAttribute("aria-pressed", String(placa.dataset.topico === vale));
      return vale;
    },
  };
}

/**
 * Na ficha: um botão que diz em quais tópicos o título está e abre, embaixo dele, a lista de todos, para a pessoa marcar os que quer
 * (README.md, Decisões do Rafael). Só o que está na lista dela pode estar num deles.
 */
export function criarTopicosDaFicha() {
  let id = null;
  let desenhado = "";
  const linhas = h("ul");
  const opcoes = h("div", { class: "opcoes", id: "topicos-da-ficha", hidden: true }, linhas, placaDeNovo("Novo tópico", () => pedirNovo((topico) => porNoTopico(id, topico))));
  const botao = h("button", { type: "button", class: "abre-a-lista", "aria-controls": opcoes.id, onclick: () => abrir(opcoes.hidden) });
  const el = h("div", { role: "group", "aria-label": "Tópicos", hidden: true }, botao, opcoes);

  function abrir(sim) {
    opcoes.hidden = !sim;
    botao.setAttribute("aria-expanded", String(sim));
  }

  return {
    el,
    mostrar(t) {
      const item = t && estado.titulos.get(t.id);
      el.hidden = !item;
      // A ficha de outro título começa com a lista fechada.
      if (item?.id !== id) abrir(false);
      id = item?.id;
      if (!item) return;
      const topicos = osTopicos();
      if (JSON.stringify(topicos) !== desenhado) {
        desenhado = JSON.stringify(topicos);
        linhas.replaceChildren(...topicos.map((topico) => h("li", null, h("button", { type: "button", class: "streaming", dados: { topico }, onclick: () => porNoTopico(id, topico, !estaNoTopico(estado.titulos.get(id), topico)) },
          h("strong", null, topico), h("span", { class: "bolinha" }, icone("feito"))))));
      }
      for (const linha of linhas.querySelectorAll("[data-topico]")) linha.setAttribute("aria-pressed", String(estaNoTopico(item, linha.dataset.topico)));
      const dele = topicos.filter((topico) => estaNoTopico(item, topico));
      botao.textContent = dele.length ? `${dele.length > 1 ? "Tópicos" : "Tópico"}: ${juntos.format(dele)}` : "Sem tópico";
    },
  };
}
