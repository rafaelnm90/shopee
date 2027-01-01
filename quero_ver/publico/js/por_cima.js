/**
 * As telas que abrem por cima da que está aberta: a que pergunta alguma coisa e a lista com a busca pelo nome no alto. O que não é
 * lista fica sempre à vista, e só as linhas rolam. Cada toque vale na hora.
 */

import { h, icone, normalizar } from "./base.js";
import { cartaz } from "./capa.js";

/** Aberta com `showModal`, ela sai pela seta, por um `close` e pelo gesto de voltar do celular. */
export function telaPorCima({ classe, titulo, aoFechar }, ...partes) {
  const el = h("dialog", { class: `por-cima ${classe}`, "aria-label": titulo, onclose: aoFechar },
    h("header", { class: "barra-de-titulo" }, h("button", { type: "button", class: "botao-icone", "aria-label": "Voltar", onclick: () => el.close() }, icone("voltar")), h("h2", null, titulo)),
    ...partes);
  return el;
}

/** Abre uma tela dessas para usar uma vez só. */
export function abrirPorCima({ aoFechar, ...opcoes }, ...partes) {
  const el = telaPorCima({ ...opcoes, aoFechar: () => {
    el.remove();
    aoFechar?.();
  } }, ...partes);
  document.body.append(el);
  el.showModal();
  return el;
}

const capaENome = (t, apoio) => [h("span", { class: "quadro" }, cartaz(t, "w185")), h("span", { class: "linha-texto" }, h("strong", null, t.titulo), h("span", { class: "apoio" }, apoio))];

/** A linha de um título que não dá para tocar. */
export const tituloParado = (t, apoio) => h("div", { class: "streaming" }, capaENome(t, apoio));

/** O botão de um título, com a capa: acende e apaga no toque, e o `aoTocar` recebe se ele ficou aceso. */
export function botaoDoTitulo(t, { aceso = false, apoio, aoTocar }) {
  const botao = h("button", { type: "button", class: "streaming", "aria-pressed": String(aceso), onclick: () => {
    aceso = !aceso;
    botao.setAttribute("aria-pressed", String(aceso));
    aoTocar(aceso);
  } }, capaENome(t, apoio), h("span", { class: "bolinha" }, icone("feito")));
  return botao;
}

/** O botão de um título, com a capa, que leva a outra tela. */
export const botaoParaOTitulo = (t, { apoio, aoTocar }) => h("button", { type: "button", class: "streaming", onclick: aoTocar }, capaENome(t, apoio), icone("depois"));

/** Para comparar um nome com o que a pessoa escreveu: "plutotv" e "Pluto TV" são o mesmo. */
const semEspacos = (nome) => normalizar(nome).replaceAll(" ", "");

/** Uma linha da lista: o botão que acende no toque e o que houver embaixo dele. Os `nomes` são por onde a busca a acha. */
export const linhaDaLista = (nomes, ...partes) => h("li", { dados: { nome: semEspacos(nomes) } }, partes);

/** O nome de um grupo de linhas, que some enquanto a pessoa procura; `apagada`, o do grupo que não pede destaque. */
export const divisaDaLista = (texto, { apagada = false } = {}) => h("li", { class: apagada ? "divisa apagada" : "divisa" }, texto);

/**
 * `procurar` é o nome do campo da busca, que só aparece com ele; `nenhum`, o que dizer quando ela não acha nada; e `sair`, o que
 * está escrito no botão de baixo, a não ser que a tela tenha os próprios `botoes`.
 */
export function criarListaPorCima({ classe, titulo, antes, procurar, nenhum, sair, botoes, aoFechar }) {
  const campo = h("input", { type: "search", placeholder: "Procurar pelo nome", "aria-label": procurar, autocomplete: "off", enterkeyhint: "done", maxlength: 60, oninput: filtrar });
  const limpar = h("button", { type: "button", class: "botao-icone limpar", "aria-label": "Limpar a busca", onclick: () => {
    campo.value = "";
    filtrar();
    campo.focus();
  } }, icone("fechar"));
  const linhas = h("ul");
  const situacao = h("p", { class: "apoio", role: "status" });
  const rolo = h("div", { class: "rolo" }, linhas, situacao);
  const el = telaPorCima({ classe, titulo, aoFechar }, antes,
    procurar && h("form", { class: "busca", role: "search", onsubmit: (evento) => {
      evento.preventDefault();
      campo.blur();
    } }, campo, limpar),
    rolo,
    h("footer", null, botoes || h("button", { type: "button", class: "botao forte grande", onclick: () => el.close() }, sair)));
  let recado = "";

  function filtrar() {
    const procurado = semEspacos(campo.value);
    for (const linha of linhas.children) linha.hidden = Boolean(procurado) && !linha.dataset.nome?.includes(procurado);
    const achou = [...linhas.children].some((linha) => !linha.hidden);
    situacao.textContent = achou ? recado : nenhum(campo.value.trim());
    rolo.scrollTop = 0;
  }

  return {
    el,
    abrir() {
      campo.value = "";
      filtrar();
      el.showModal();
    },
    /** As linhas que ela mostra e, embaixo delas, um recado. */
    mostrar(novas, novoRecado = "") {
      recado = novoRecado;
      linhas.replaceChildren(...novas);
      filtrar();
    },
  };
}
