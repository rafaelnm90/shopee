/** A porta: o que aparece antes do app, na primeira vez ou num celular novo. A senha, a chave do TMDB e os streamings. */

import { h } from "./base.js";
import { estado, salvarAjustes } from "./nucleo.js";
import { explicar, letreiro } from "./pecas.js";
import { pedirAoServidor } from "./servidor.js";
import { escolhaDeStreamings } from "./streamings.js";
import { formularioDaChave } from "./tela_ajustes.js";

/** Cada passo devolve uma promessa que se cumpre quando a pessoa termina ele. */
export function criarPorta(raiz) {
  const topo = letreiro();
  topo.el.classList.add("da-casa");
  topo.escrever({ nome: "Locadora", baixo: "Quero ver" });
  const corpo = h("div", { class: "porta-corpo" });
  raiz.replaceChildren(h("div", { class: "tela" }, topo.el, corpo));

  const passo = (montar) => new Promise((pronto) => {
    raiz.hidden = false;
    corpo.replaceChildren(...montar(pronto).filter(Boolean));
    raiz.scrollTop = 0;
  });

  return {
    aberta: () => !raiz.hidden,
    fechar: () => (raiz.hidden = true),

    /** `nova`: a pessoa cria a senha, com o convite do link; senão, entra com a que já tem. */
    senha({ nova, convite }) {
      return passo((pronto) => {
        const campo = h("input", { type: "password", id: "senha", autocomplete: nova ? "new-password" : "current-password", minlength: nova ? 6 : null, maxlength: 200, required: true });
        const mostrar = h("input", { type: "checkbox", id: "mostrar-senha", onchange: () => (campo.type = mostrar.checked ? "text" : "password") });
        const resposta = h("p", { class: "resposta", role: "status" });
        const botao = h("button", { type: "submit", class: "botao forte grande" }, nova ? "Criar a senha" : "Entrar");
        return [
          h("h2", null, nova ? "Crie a senha da sua lista" : "Que bom te ver de novo"),
          h("p", { class: "apoio" }, nova
            ? "Aqui ficam os filmes e as séries que você quer ver, com o streaming de cada um e um sorteio para quando não souber o que escolher. A lista é só sua: fica guardada na internet, e é com a senha que tudo volta se você trocar ou resetar o celular."
            : "Entre com a sua senha: a lista que está guardada na internet volta inteira para este celular."),
          h("form", {
            class: "formulario",
            onsubmit: async (evento) => {
              evento.preventDefault();
              botao.disabled = true;
              resposta.textContent = "";
              try {
                await pedirAoServidor("POST", nova ? "comecar" : "entrar", { corpo: { senha: campo.value, convite } });
                pronto();
              } catch (erro) {
                resposta.textContent = explicar(erro);
                botao.disabled = false;
                campo.focus();
              }
            },
          },
            // O campo do nome é para o gerenciador de senhas do celular guardar a senha e trazê-la de volta sozinho.
            h("input", { type: "text", autocomplete: "username", value: "quero-ver", class: "so-leitor", tabindex: "-1", "aria-hidden": "true", readonly: true }),
            h("label", { for: "senha" }, "Senha"), campo,
            h("label", { class: "marcar" }, mostrar, "Mostrar a senha"),
            botao, resposta),
          nova && h("p", { class: "apoio menor" }, "Quando o celular oferecer para salvar a senha, aceite: ele preenche para você depois."),
        ];
      });
    },

    /** Devolve true quando a chave foi guardada e false quando a pessoa deixou para depois. */
    chave() {
      return passo((pronto) => [
        h("h2", null, "Ligue a busca de filmes e séries"),
        h("p", { class: "apoio" }, "Os dados vêm do TMDB, um site grátis que pede uma chave. É só desta vez: ela fica guardada no app e vale também nos outros celulares."),
        formularioDaChave(() => pronto(true)),
        h("button", { type: "button", class: "botao", onclick: () => pronto(false) }, "Fazer isso depois"),
      ]);
    },

    streamings() {
      return passo((pronto) => {
        // Quem toca em Pronto sem mexer em nada fica com o que já estava aceso.
        let escolha = { meus: estado.ajustes.meus, nomes: estado.ajustes.nomes || {} };
        return [
          h("h2", null, "Acenda os streamings que você assina"),
          h("p", { class: "apoio" }, "Os catálogos abrem por eles, e a lista mostra o que você já pode ver. Dá para mudar depois, nos ajustes."),
          escolhaDeStreamings((meus, nomes) => (escolha = { meus, nomes })),
          h("button", {
            type: "button", class: "botao forte grande", onclick: () => {
              salvarAjustes({ ...escolha, comecou: true });
              pronto();
            },
          }, "Pronto"),
        ];
      });
    },

    /** Sem conseguir abrir: diz o porquê e espera a pessoa tentar de novo. */
    tentarDeNovo(porque) {
      return passo((pronto) => [
        h("h2", null, "Não consegui abrir a sua lista"),
        h("p", { class: "apoio" }, porque),
        h("button", { type: "button", class: "botao forte grande", onclick: () => pronto() }, "Tentar de novo"),
      ]);
    },
  };
}
