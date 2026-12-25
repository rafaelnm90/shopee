/** A escolha dos streamings que a pessoa assina, igual na primeira vez e nos ajustes: uma placa por serviço, que acende. */

import { h } from "./base.js";
import { estado } from "./nucleo.js";
import { seletor } from "./pecas.js";
import { SERVICOS, dadosDoServico } from "./servicos.js";

/** `aoMudar` recebe os ids escolhidos e os nomes deles (o serviço que o app não conhece de fábrica só tem o nome do TMDB). */
export function escolhaDeStreamings(aoMudar) {
  let escolhidos = [...estado.ajustes.meus];
  const nomes = { ...estado.ajustes.nomes };
  const placas = h("div", { class: "placas", role: "group", "aria-label": "Streamings que você assina" });
  const mais = seletor({ rotulo: "Outro streaming", opcoes: [["", "Outro streaming"]], aoMudar: (id) => id && alternar(id) });
  let todos = SERVICOS.map((s) => ({ s: s.id, nome: s.nome }));

  function alternar(id) {
    escolhidos = escolhidos.includes(id) ? escolhidos.filter((s) => s !== id) : [...escolhidos, id];
    if (id.startsWith("x-")) nomes[id] = todos.find((s) => s.s === id)?.nome || nomes[id];
    desenhar();
    aoMudar(escolhidos, nomes);
  }

  function desenhar() {
    const deFabrica = SERVICOS.map((s) => s.id);
    const visiveis = [...deFabrica, ...escolhidos.filter((s) => !deFabrica.includes(s))];
    const noFoco = document.activeElement?.dataset?.servico;
    placas.replaceChildren(...visiveis.map((id) => {
      const dados = dadosDoServico(id, nomes[id]);
      return h("button", {
        type: "button", class: "placa-botao", dados: { servico: id }, "aria-pressed": String(escolhidos.includes(id)),
        estilo: { "--cor": dados.cor, "--tinta": dados.tinta }, onclick: () => alternar(id),
      }, dados.nome);
    }));
    if (noFoco) placas.querySelector(`[data-servico="${CSS.escape(noFoco)}"]`)?.focus();
    const resto = todos.filter((s) => !visiveis.includes(s.s)).sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
    mais.oferecer([["", "Outro streaming"], ...resto.map((s) => [s.s, s.nome])], "");
    mais.el.hidden = !resto.length;
  }

  desenhar();
  estado.fonte?.servicos?.().then((lista) => {
    todos = lista;
    desenhar();
  }).catch(() => {});
  return h("div", { class: "escolha-de-streamings" }, placas, mais.el);
}
