/**
 * A escolha dos streamings que a pessoa assina, igual na primeira vez e nos ajustes: uma placa por serviço, que acende, e a
 * lista de todos eles, que são dezenas. A lista fica aberta enquanto a pessoa acende quantos quiser (README.md, Decisões do
 * Rafael).
 */

import { h, icone, normalizar } from "./base.js";
import { estado } from "./nucleo.js";
import { marcaDoServico } from "./pecas.js";
import { SERVICOS, dadosDoServico } from "./servicos.js";

const DE_FABRICA = SERVICOS.map((s) => s.id);

/** `aoMudar` recebe os ids escolhidos e os nomes deles (o serviço que o app não conhece de fábrica só tem o nome do TMDB). */
export function escolhaDeStreamings(aoMudar) {
  let escolhidos = [...estado.ajustes.meus];
  const nomes = { ...estado.ajustes.nomes };
  const placas = h("div", { class: "placas", role: "group", "aria-label": "Streamings que você assina" });
  const lista = listaDeTodos({ aoTocar: alternar, aoFechar: desenhar });
  const el = h("div", { class: "escolha-de-streamings" }, placas,
    estado.fonte?.servicos && [h("button", { type: "button", class: "botao largo", onclick: abrirLista }, icone("busca"), "Ver todos os streamings"), lista.el]);

  /** Os de fábrica e os outros que estão acesos. */
  const daqui = () => [...new Set([...DE_FABRICA, ...escolhidos])].map((s) => ({ s, nome: dadosDoServico(s, nomes[s]).nome }));

  function alternar(id, nome) {
    escolhidos = escolhidos.includes(id) ? escolhidos.filter((s) => s !== id) : [...escolhidos, id];
    if (id.startsWith("x-")) nomes[id] = nome;
    acender();
    aoMudar(escolhidos, nomes);
  }

  /** O que está escolhido fica aceso nas placas e na lista. */
  function acender() {
    for (const botao of el.querySelectorAll("[data-servico]")) botao.setAttribute("aria-pressed", String(escolhidos.includes(botao.dataset.servico)));
  }

  /** A placa que a pessoa apaga continua no lugar até a lista fechar: quem errou o toque desfaz ali mesmo. */
  function desenhar() {
    placas.replaceChildren(...daqui().map(({ s, nome }) => {
      const { cor, tinta } = dadosDoServico(s);
      return h("button", { type: "button", class: "placa-botao", dados: { servico: s }, estilo: { "--cor": cor, "--tinta": tinta }, onclick: () => alternar(s, nome) }, nome);
    }));
    acender();
  }

  function mostrar(doTmdb, recado) {
    const todos = new Map([...daqui(), ...doTmdb].map((servico) => [servico.s, servico]));
    lista.mostrar([...todos.values()].sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR")), recado);
    acender();
  }

  /** A lista abre na hora com os que o app já conhece; os outros, e os logos, são os do TMDB no Brasil. */
  function abrirLista() {
    mostrar([]);
    lista.abrir();
    estado.fonte.servicos().then(mostrar).catch(() => mostrar([], "Os outros não vieram agora. Confira a internet e abra a lista de novo."));
  }

  desenhar();
  // Já fica pedido, para a lista abrir cheia.
  estado.fonte?.servicos?.().catch(() => {});
  return el;
}

/** Para comparar o nome de um streaming com o que a pessoa escreveu: "plutotv" e "Pluto TV" são o mesmo. */
const semEspacos = (nome) => normalizar(nome).replaceAll(" ", "");

/** A lista com todos, por cima da tela: cada toque acende ou apaga um, e ela só sai quando a pessoa sai. */
function listaDeTodos({ aoTocar, aoFechar }) {
  const campo = h("input", { type: "search", placeholder: "Procurar pelo nome", "aria-label": "Procurar streaming pelo nome", autocomplete: "off", enterkeyhint: "done", maxlength: 60, oninput: filtrar });
  const limpar = h("button", { type: "button", class: "botao-icone limpar", "aria-label": "Limpar a busca", onclick: () => {
    campo.value = "";
    filtrar();
    campo.focus();
  } }, icone("fechar"));
  const linhas = h("ul");
  const situacao = h("p", { class: "apoio", role: "status" });
  const rolo = h("div", { class: "rolo" }, linhas, situacao);
  const fechar = () => el.close();
  // Aberta com showModal, ela também sai pelo gesto de voltar do celular.
  const el = h("dialog", { class: "por-cima todos-os-streamings", "aria-label": "Todos os streamings", onclose: aoFechar },
    h("header", { class: "barra-de-titulo" }, h("button", { type: "button", class: "botao-icone", "aria-label": "Voltar", onclick: fechar }, icone("voltar")), h("h2", null, "Todos os streamings")),
    h("form", { class: "busca", role: "search", onsubmit: (evento) => {
      evento.preventDefault();
      campo.blur();
    } }, campo, limpar),
    rolo,
    h("footer", null, h("button", { type: "button", class: "botao forte grande", onclick: fechar }, "Fechar a lista")));
  let recado = "";

  function filtrar() {
    const procurado = semEspacos(campo.value);
    for (const linha of linhas.children) linha.hidden = !linha.dataset.nome.includes(procurado);
    const achou = [...linhas.children].some((linha) => !linha.hidden);
    situacao.textContent = achou ? recado : `Nenhum streaming com o nome "${campo.value.trim()}".`;
    rolo.scrollTop = 0;
  }

  return {
    el,
    abrir() {
      campo.value = "";
      filtrar();
      el.showModal();
    },
    mostrar(servicos, novoRecado = "") {
      recado = novoRecado;
      linhas.replaceChildren(...servicos.map((servico) => h("li", { dados: { nome: semEspacos(servico.nome) } },
        h("button", { type: "button", class: "streaming", dados: { servico: servico.s }, onclick: () => aoTocar(servico.s, servico.nome) },
          marcaDoServico(servico), h("strong", null, servico.nome), h("span", { class: "bolinha" }, icone("feito"))))));
      filtrar();
    },
  };
}
