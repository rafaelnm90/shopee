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
  const corpo = h("div", { class: "porta-corpo" });
  raiz.replaceChildren(h("div", { class: "tela" }, topo.el, corpo));

  const passo = (baixo, montar) => new Promise((pronto) => {
    raiz.hidden = false;
    topo.escrever({ nome: "Quero ver", baixo });
    corpo.replaceChildren(...montar(pronto).filter(Boolean));
    raiz.scrollTop = 0;
  });

  return {
    aberta: () => !raiz.hidden,
    fechar: () => (raiz.hidden = true),

    /** `nova`: a pessoa cria a senha; senão, entra com a que já tem. Devolve true quando a senha já existia. */
    senha({ nova }) {
      return passo(nova ? "Primeira vez" : "Que bom te ver de novo", (pronto) => {
        const campo = h("input", { type: "password", id: "senha", autocomplete: nova ? "new-password" : "current-password", minlength: nova ? 6 : null, maxlength: 200, required: true });
        const mostrar = h("input", { type: "checkbox", id: "mostrar-senha", onchange: () => (campo.type = mostrar.checked ? "text" : "password") });
        const resposta = h("p", { class: "resposta", role: "status" });
        const botao = h("button", { type: "submit", class: "botao forte grande" }, nova ? "Criar a senha" : "Entrar");
        return [
          h("h2", null, nova ? "Crie a senha da sua lista" : "Entre com a sua senha"),
          h("p", { class: "apoio" }, nova
            ? "A lista fica guardada na internet, e a senha é só sua. É com ela que tudo volta se você trocar ou resetar o celular."
            : "A lista que está guardada na internet volta inteira para este celular."),
          h("form", {
            class: "formulario",
            onsubmit: async (evento) => {
              evento.preventDefault();
              botao.disabled = true;
              resposta.textContent = "";
              try {
                await pedirAoServidor("POST", nova ? "comecar" : "entrar", { corpo: { senha: campo.value } });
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
      return passo("Falta a chave dos filmes", (pronto) => [
        h("h2", null, "Ligue a busca de filmes e séries"),
        h("p", { class: "apoio" }, "Os dados vêm do TMDB, um site grátis. Ele pede uma chave, que você cria e põe aqui uma vez só."),
        formularioDaChave(() => pronto(true)),
        h("button", { type: "button", class: "botao", onclick: () => pronto(false) }, "Fazer isso depois"),
      ]);
    },

    streamings() {
      return passo("O que você assina?", (pronto) => {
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
      return passo("Não abriu ainda", (pronto) => [
        h("h2", null, "Não consegui abrir a sua lista"),
        h("p", { class: "apoio" }, porque),
        h("button", { type: "button", class: "botao forte grande", onclick: () => pronto() }, "Tentar de novo"),
      ]);
    },
  };
}
