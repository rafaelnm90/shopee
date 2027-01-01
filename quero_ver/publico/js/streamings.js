/**
 * A escolha dos streamings que a pessoa assina, igual na primeira vez e nos ajustes: uma placa por serviço, que acende, e a
 * lista de todos eles, que são dezenas. Nas duas, os que ela assina vêm primeiro, separados dos outros; o que ela acende ou apaga só muda
 * de lugar na vez seguinte. A lista fica aberta enquanto ela acende quantos quiser (README.md, Decisões do Rafael).
 */

import { h, icone } from "./base.js";
import { estado } from "./nucleo.js";
import { marcaDoServico } from "./pecas.js";
import { criarListaPorCima, divisaDaLista, linhaDaLista } from "./por_cima.js";
import { ASSINA, NAO_ASSINA, SERVICOS, dadosDoServico } from "./servicos.js";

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

  /** Os que a pessoa assina, na frente, e os outros. */
  const separar = (servicos, dela = escolhidos) => [true, false].map((assina) => servicos.filter(({ s }) => dela.includes(s) === assina));

  /** A placa que a pessoa apaga continua no lugar até a lista fechar: quem errou o toque desfaz ali mesmo. */
  function desenhar() {
    const placa = ({ s, nome }) => {
      const { cor, tinta } = dadosDoServico(s);
      return h("button", { type: "button", class: "placa-botao", dados: { servico: s }, estilo: { "--cor": cor, "--tinta": tinta }, onclick: () => alternar(s, nome) }, nome);
    };
    const [dela, outros] = separar(daqui());
    const divisa = dela.length > 0 && outros.length > 0 && h("span", { class: "divisa apagada" }, NAO_ASSINA);
    placas.replaceChildren(...[...dela.map(placa), divisa, ...outros.map(placa)].filter(Boolean));
    acender();
  }

  /** A lista abre na hora com os que o app já conhece; os outros, e os logos, são os do TMDB no Brasil. */
  function abrirLista() {
    // O que ela tocar antes de os outros chegarem não muda de lugar debaixo do dedo.
    const aoAbrir = escolhidos;
    const mostrar = (doTmdb, recado) => {
      const todos = [...new Map([...daqui(), ...doTmdb].map((servico) => [servico.s, servico])).values()];
      lista.mostrar(separar(todos.sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR")), aoAbrir), recado);
      acender();
    };
    mostrar([]);
    lista.abrir();
    estado.fonte.servicos().then((doTmdb) => mostrar(doTmdb)).catch(() => mostrar([], "Os outros não vieram agora. Confira a internet e abra a lista de novo."));
  }

  desenhar();
  // Já fica pedido, para a lista abrir cheia.
  estado.fonte?.servicos?.().catch(() => {});
  return el;
}

/** A lista com todos: cada toque acende ou apaga um, e ela só sai quando a pessoa sai. */
function listaDeTodos({ aoTocar, aoFechar }) {
  const lista = criarListaPorCima({
    classe: "com-busca", titulo: "Todos os streamings", procurar: "Procurar streaming pelo nome", nenhum: (nome) => `Nenhum streaming com o nome "${nome}".`,
    sair: "Fechar a lista", aoFechar,
  });
  const linha = (servico) => linhaDaLista(servico.nome, h("button", { type: "button", class: "streaming", dados: { servico: servico.s }, onclick: () => aoTocar(servico.s, servico.nome) },
    marcaDoServico(servico), h("strong", null, servico.nome), h("span", { class: "bolinha" }, icone("feito"))));
  return { ...lista, mostrar: ([dela, outros], recado) => lista.mostrar(dela.length
    ? [divisaDaLista(ASSINA), ...dela.map(linha), divisaDaLista(NAO_ASSINA, { apagada: true }), ...outros.map(linha)] : outros.map(linha), recado) };
}
