/**
 * Os filtros do Sortear num botão só, que diz quais estão valendo (README.md, Decisões do Rafael). O toque abre a folha com todos: nela,
 * cada escolha vale na hora, e embaixo aparece quantos títulos sobraram.
 */

import { h, icone } from "./base.js";
import { seletor } from "./pecas.js";
import { telaPorCima } from "./por_cima.js";

export const TIPOS = [["", "Filme e série"], ["filme", "Filmes"], ["serie", "Séries"]];
const TEMPOS = [["", "Qualquer duração"], ["30", "Até 30 min"], ["60", "Até 1 hora"], ["100", "Até 1h40"], ["130", "Até 2h10"]];
const AUDIOS = [["", "Qualquer áudio"], ["dublado", "Só dublados"]];
const NOTAS = [["", "Qualquer nota"], ["6", "Nota 6 ou mais"], ["7", "Nota 7 ou mais"], ["8", "Nota 8 ou mais"]];

/** O nome de cada filtro e o que ele oferece de saída, na ordem da folha. A primeira opção, vazia, não filtra nada. */
const CAMPOS = {
  tipo: ["Tipo", TIPOS],
  genero: ["Gênero", [["", "Qualquer gênero"]]],
  anos: ["Ano de lançamento", [["", "Qualquer ano"]]],
  nota: ["Nota", NOTAS],
  ate: ["Duração", TEMPOS],
  audio: ["Áudio", AUDIOS],
  lugares: ["Onde ver", [["", "Só nos meus streamings"]]],
};
const TODOS = Object.keys(CAMPOS);
/** Os que o botão diz mesmo sem ela ter escolhido nada: o que sai e de onde. */
const SEMPRE = ["tipo", "lugares"];

/** O `filtro` é o que vale agora, com um campo para cada um: a escolha o muda antes de o `aoMudar` ser chamado. */
export function criarFiltrosDoSorteio({ filtro, aoMudar }) {
  const seletores = Object.fromEntries(TODOS.map((campo) => [campo, seletor({ rotulo: CAMPOS[campo][0], opcoes: CAMPOS[campo][1], aoMudar: (valor) => {
    filtro[campo] = valor;
    aoMudar();
  } })]));
  const linhas = Object.fromEntries(TODOS.map((campo) => [campo, h("label", null, h("span", null, CAMPOS[campo][0]), seletores[campo].el)]));
  const valendo = h("span", { class: "apoio" });
  const sobraram = h("p", { class: "apoio", role: "status" });
  const limpar = h("button", { type: "button", class: "botao", onclick: () => {
    tirar();
    aoMudar();
  } }, "Tirar os filtros");
  const calar = () => (sobraram.textContent = "");
  const folha = telaPorCima({ classe: "os-filtros", titulo: "Filtros", aoFechar: calar },
    h("div", { class: "rolo" }, Object.values(linhas)),
    h("footer", null, sobraram, limpar, h("button", { type: "button", class: "botao forte grande", onclick: () => {
      folha.close();
      calar();
    } }, "Pronto")));
  const el = h("button", { type: "button", class: "liga filtros", "aria-haspopup": "dialog", onclick: abrir },
    h("span", { class: "linha-texto" }, h("strong", null, "Filtros"), valendo), icone("entrar"));
  let conta = "";

  const aVista = () => TODOS.filter((campo) => !linhas[campo].hidden);
  // A escolha que a folha não oferece agora, como Filmes com uma das chaves ligada, não conta: ela está só guardada.
  const filtra = () => aVista().some((campo) => filtro[campo] && seletores[campo].valor() === filtro[campo]);

  function abrir() {
    folha.showModal();
    escrever(conta);
  }

  /** Volta todos à primeira opção. */
  function tirar() {
    for (const campo of TODOS) {
      filtro[campo] = "";
      seletores[campo].escolher("");
    }
  }

  /** Diz no botão o que está valendo e, com a folha aberta, quantos títulos sobraram: fechada, quem diz é o letreiro. */
  function escrever(nova) {
    conta = nova;
    valendo.textContent = aVista().filter((campo) => filtro[campo] || SEMPRE.includes(campo)).map((campo) => seletores[campo].nome()).join("\u00a0· ");
    el.classList.toggle("filtrando", filtra());
    limpar.hidden = !filtra();
    sobraram.textContent = folha.open ? conta : "";
  }

  return {
    el,
    folha,
    abrir,
    tirar,
    escrever,
    /** Quais deles servem para de onde se sorteia, {campo: sim ou não}. */
    mostrar(quais) {
      for (const [campo, serve] of Object.entries(quais)) linhas[campo].hidden = !serve;
    },
    /** As opções que acham alguma coisa. Devolve a que ficou: a escolhida que saiu delas dá lugar à primeira. */
    oferecer: (campo, opcoes) => seletores[campo].oferecer(opcoes, filtro[campo]),
    escolher(campo, valor) {
      filtro[campo] = valor;
      seletores[campo].escolher(valor);
    },
  };
}
