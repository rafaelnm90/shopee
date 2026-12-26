/**
 * A tela inicial, a locadora: o letreiro, a busca e as prateleiras das séries começadas, do que a pessoa quer ver, das séries
 * que esperam episódio, do que ela pode gostar e do que ela já viu. Cada prateleira mostra os mais recentes; a lista inteira,
 * com os filtros, fica na estante.
 */

import { naTvAgora, temAjudante } from "./ajudante.js";
import { podeOferecerAvisos, recusarAvisos } from "./avisos.js";
import { h, icone, plural } from "./base.js";
import { criarBusca } from "./busca.js";
import { andamento } from "./episodios.js";
import { ordenar, parteDaLista, pelaData } from "./filtros.js";
import { estado, lista, novidadeDe } from "./nucleo.js";
import { lugarParaPerguntar, perguntarOQueViu } from "./o_que_viu.js";
import { caixinhasVazias, cartaoDaComecada, cartaoDaLista, convite, letreiro, prateleira, respostasDaTv } from "./pecas.js";
import { dadosDoServico } from "./servicos.js";
import { criarSugestoes } from "./sugestoes.js";
import { criarTrilhoDeTopicos } from "./topicos_na_tela.js";
import { perguntarPeloCelular, responderDaTv } from "./vendo.js";

const NA_PRATELEIRA = 24;

/** Um recado do alto da lista, que só se refaz quando muda: o botão em que a pessoa está tocando não some do lugar. */
function recadoVivo(partes) {
  const el = h("div", { class: "novidades", hidden: true });
  let dito = "";
  return {
    el,
    mostrar(oQue) {
      const agora = JSON.stringify(oQue);
      if (agora === dito) return;
      dito = agora;
      el.hidden = !oQue;
      el.replaceChildren(...(oQue ? partes(oQue).filter(Boolean) : []));
    },
  };
}

/** `aoVerTudo` abre a estante no que a pessoa quer ver ("quero") ou no que já viu ("visto") e, com um tópico, só no que é dele. */
export function criarTelaLista({ aoVerTudo }) {
  const topo = letreiro();
  topo.el.classList.add("da-casa");
  /** O que o ajudante está acompanhando, para a pessoa ver que ele está contando, ou dizer se é ela. */
  const naTv = recadoVivo(({ id, titulo, episodio, texto, duvida }) => [
    h("p", null, "Na TV: ", h("a", { href: `#t-${id}` }, [titulo, episodio].filter(Boolean).join(" ")), `. ${texto}`),
    duvida && respostasDaTv(duvida),
  ]);
  /** O que falta ela dizer: o que viu enquanto um streaming ficou aberto na TV. */
  const faltaDizer = recadoVivo((lugar) => [
    h("p", null, lugar.texto, " O que você viu?"),
    h("div", { class: "botoes" },
      h("button", { type: "button", class: "botao forte", onclick: () => perguntarOQueViu(lugar) }, "Escolher"),
      h("button", { type: "button", class: "botao", onclick: () => responderDaTv({ n: lugar.n, resposta: "nao" }) }, "Não era eu")),
  ]);
  const novidades = h("p", { class: "novidades", hidden: true });
  const paraOsAvisos = h("p");
  /** Uma vez só: depois do sim ou do não, os avisos ficam nos ajustes. */
  const ofertaDosAvisos = h("div", { class: "novidades", hidden: true },
    paraOsAvisos,
    h("div", { class: "botoes" },
      h("button", { type: "button", class: "botao forte", onclick: perguntarPeloCelular }, "Ligar os avisos"),
      h("button", { type: "button", class: "botao", onclick: recusarAvisos }, "Agora não")));
  const verTudo = (qual, rotulo) => h("a", { class: "ver-tudo", href: "#estante", "aria-label": rotulo, onclick: (evento) => {
    evento.preventDefault();
    aoVerTudo(qual);
  } }, "Ver tudo", icone("depois"));
  const assistindo = prateleira(cartaoDaComecada, { nome: "Assistindo" });
  const paraVer = prateleira(cartaoDaLista, { nome: "Para ver", acao: verTudo("quero", "Ver tudo o que quero ver") });
  const esperando = prateleira(cartaoDaLista, { nome: "Esperando episódio novo" });
  const jaVi = prateleira(cartaoDaLista, { nome: "Já vi", acao: verTudo("visto", "Ver tudo o que já vi") });
  const sugestoes = criarSugestoes();
  const topicos = criarTrilhoDeTopicos({ aoEscolher: (topico) => aoVerTudo("quero", topico) });
  paraVer.pe.append(topicos.el);

  const minha = h("div", null, naTv.el, faltaDizer.el, novidades, ofertaDosAvisos, assistindo.el, paraVer.el, esperando.el, sugestoes.el, jaVi.el, h("p", { class: "lema" }, "Aqui ninguém paga multa por atraso"));
  const busca = criarBusca({ nome: "lista", aoAbrir: (aberta) => {
    // Com o teclado aberto sobra meia tela: o letreiro sai para os resultados caberem.
    topo.el.hidden = minha.hidden = aberta;
    if (!aberta) aoEntrar();
  } });
  const el = h("section", { class: "tela", "aria-label": "Minha lista" },
    topo.el,
    h("div", { class: "cabeceira" }, busca.formulario, h("a", { class: "botao-icone", href: "#ajustes", "aria-label": "Ajustes" }, icone("ajustes"))),
    busca.el,
    minha);

  function mostrarNovidades(titulos) {
    const chegaram = titulos.map((t) => [t, novidadeDe(t)]).filter(([, n]) => n);
    novidades.hidden = !chegaram.length;
    novidades.replaceChildren(...chegaram.slice(0, 3).flatMap(([t, n], i) => [
      i ? ", " : "Chegou no que você assina: ",
      h("a", { href: `#t-${t.id}` }, t.titulo),
      ` (${dadosDoServico(n.s, t.onde?.assinatura?.find((s) => s.s === n.s)?.nome).nome})`,
    ]), chegaram.length > 3 ? ` e mais ${chegaram.length - 3}` : "");
  }

  /** Com o ajudante, quem sabe se a pessoa viu até o fim é ele; o episódio novo, só o servidor. */
  function mostrarOferta({ quer, espera }) {
    const doFim = quer.length && !temAjudante();
    ofertaDosAvisos.hidden = !(doFim || espera.length) || !podeOferecerAvisos();
    paraOsAvisos.textContent = `Quer que o celular ${doFim ? "pergunte se você viu até o fim, na hora em que acaba, e " : ""}avise quando sair episódio novo das suas séries?`;
  }

  function vaziaDaVez(todos) {
    if (!estado.pronto) return caixinhasVazias(6, "vagas");
    if (todos.length) return convite("Você já viu tudo da lista", "Hora de pôr mais títulos.", ["Ver os catálogos", "#catalogos"]);
    return convite("Sua prateleira está vazia", "Busque um nome aí em cima ou escolha nos catálogos dos streamings.", ["Ver os catálogos", "#catalogos"]);
  }

  function desenhar() {
    topo.escrever({ nome: "Locadora", baixo: estado.ajustes.placa || "Quero ver" });
    if (busca.aberta()) return busca.aoMudar();
    const todos = ordenar(lista(), "recentes");
    const naParte = (qual) => todos.filter((t) => parteDaLista(t) === qual);
    const quer = naParte("quero");
    const espera = pelaData(naParte("espera"));
    const viu = naParte("visto").sort((a, b) => (b.vistoEm || 0) - (a.vistoEm || 0));
    naTv.mostrar(naTvAgora());
    faltaDizer.mostrar(lugarParaPerguntar());
    mostrarNovidades(quer);
    mostrarOferta({ quer, espera });
    const comecadas = quer.filter((t) => t.vistos && andamento(t).proximo);
    assistindo.el.hidden = !comecadas.length;
    assistindo.mostrar(comecadas, { contagem: `— ${comecadas.length}` });
    paraVer.mostrar(quer.slice(0, NA_PRATELEIRA), {
      contagem: quer.length ? `— ${plural(quer.length, "título", "títulos")}` : "",
      quantosTem: quer.length,
      vazia: quer.length ? null : vaziaDaVez(todos),
    });
    topicos.el.hidden = !todos.length;
    topicos.oferecer();
    esperando.el.hidden = !espera.length;
    esperando.mostrar(espera, { contagem: `— ${espera.length}` });
    jaVi.el.hidden = !viu.length;
    jaVi.mostrar(viu.slice(0, NA_PRATELEIRA), { contagem: `— ${viu.length}`, quantosTem: viu.length });
    sugestoes.aoMudar();
  }

  function aoEntrar() {
    desenhar();
    sugestoes.aoEntrar();
  }

  return { el, nome: "Minha lista", aoEntrar, aoMudar: desenhar, procurarPor: busca.procurarPor, digitado: busca.digitado };
}
