/**
 * A tela inicial, a locadora: o letreiro, a busca e as prateleiras do que a pessoa começou, do que vai sair dos streamings dela,
 * do que ela quer ver, das séries que esperam episódio, do que ela pode gostar e do que ela já viu. Cada prateleira mostra os mais
 * recentes; a lista inteira, com os filtros, fica na estante.
 */

import { estaAssistindo, naTvAgora, temAjudante } from "./ajudante.js";
import { podeOferecerAvisos, recusarAvisos } from "./avisos.js";
import { h, icone, plural } from "./base.js";
import { criarBusca } from "./busca.js";
import { cartaoDaComecada } from "./continuar.js";
import { ordenar, parteDaLista, pelaData } from "./filtros.js";
import { AGORA_NAO, paraPerguntar } from "./gosto.js";
import { comoInstalar, instalar, recusarInstalar } from "./instalar.js";
import { recadoDaTv } from "./na_tv.js";
import { dizerSeGostou, estado, lista, novidadeDe } from "./nucleo.js";
import { dizerOQueVe, lugarDeAgora, lugarParaPerguntar, perguntarOQueViu } from "./o_que_viu.js";
import { botoesDoGosto, caixinhasVazias, cartaoDaLista, convite, letreiro, prateleira, recadoVivo } from "./pecas.js";
import { vaoSair } from "./por_streaming.js";
import { dadosDoServico } from "./servicos.js";
import { criarSugestoes } from "./sugestoes.js";
import { criarTop10 } from "./top10_na_tela.js";
import { criarTrilhoDeTopicos } from "./topicos_na_tela.js";
import { perguntarPeloCelular, responderDaTv } from "./vendo.js";

const NA_PRATELEIRA = 24;

/** `aoVerTudo` abre a estante numa das partes dela (PARTES, na tela_estante.js) e, com um tópico, só no que é dele. */
export function criarTelaLista({ aoVerTudo }) {
  const topo = letreiro({ maior: 12.7 });
  topo.el.classList.add("da-casa", "pequeno");
  const naTv = recadoDaTv();
  /** O que falta ela dizer da TV que só conta o streaming: o que está vendo nele agora e o que viu enquanto ele ficou aberto. */
  const perguntaDaTv = (pergunta, aoEscolher, naoEu) => recadoVivo((lugar) => [
    h("p", null, `${lugar.texto} ${pergunta}`),
    h("div", { class: "botoes" },
      h("button", { type: "button", class: "botao forte", onclick: () => aoEscolher(lugar) }, "Escolher"),
      h("button", { type: "button", class: "botao", onclick: () => responderDaTv({ n: lugar.n, resposta: "nao" }) }, naoEu)),
  ]);
  const vendoAgora = perguntaDaTv("O que você está vendo?", dizerOQueVe, "Não sou eu");
  const faltaDizer = perguntaDaTv("O que você viu?", perguntarOQueViu, "Não era eu");
  /** O que ela acabou de ver, para ela dizer se gostou. */
  const gostou = recadoVivo((t) => [
    h("p", null, t.tipo === "serie" ? "Você terminou " : "Você viu ", h("a", { href: `#t-${t.id}` }, t.titulo), ". Gostou?"),
    h("button", { type: "button", class: "botao-icone agora-nao", "aria-label": "Agora não", onclick: () => dizerSeGostou(t, AGORA_NAO) }, icone("fechar")),
    h("div", { class: "botoes" }, botoesDoGosto(t)),
  ]);
  const novidades = h("p", { class: "novidades", hidden: true });
  const paraOsAvisos = h("p");
  /** Uma vez só: depois do sim ou do não, os avisos ficam nos ajustes. */
  const ofertaDosAvisos = h("div", { class: "novidades", hidden: true },
    paraOsAvisos,
    h("div", { class: "botoes" },
      h("button", { type: "button", class: "botao forte", onclick: perguntarPeloCelular }, "Ligar os avisos"),
      h("button", { type: "button", class: "botao", onclick: recusarAvisos }, "Agora não")));
  const paraInstalar = h("p");
  const botaoDeInstalar = h("button", { type: "button", class: "botao forte", onclick: instalar }, "Instalar");
  const ofertaDeInstalar = h("div", { class: "novidades", hidden: true },
    paraInstalar,
    h("div", { class: "botoes" }, botaoDeInstalar, h("button", { type: "button", class: "botao", onclick: recusarInstalar }, "Agora não")));
  const verTudo = (qual, rotulo) => h("a", { class: "ver-tudo", href: "#estante", "aria-label": rotulo, onclick: (evento) => {
    evento.preventDefault();
    aoVerTudo(qual);
  } }, "Ver tudo", icone("depois"));
  const assistindo = prateleira(cartaoDaComecada, { nome: "Assistindo", acao: verTudo("assistindo", "Ver tudo o que estou assistindo") });
  const saindo = prateleira(cartaoDaLista, { nome: "Saindo do ar" });
  const paraVer = prateleira(cartaoDaLista, { nome: "Para ver", acao: verTudo("quero", "Ver tudo o que quero ver") });
  const esperando = prateleira(cartaoDaLista, { nome: "Esperando episódio novo", acao: verTudo("espera", "Ver tudo o que espera episódio novo") });
  const jaVi = prateleira(cartaoDaLista, { nome: "Já vi", acao: verTudo("visto", "Ver tudo o que já vi") });
  const top10 = criarTop10();
  const sugestoes = criarSugestoes();
  const topicos = criarTrilhoDeTopicos({ aoEscolher: (topico) => aoVerTudo("quero", topico) });
  paraVer.pe.append(topicos.el);

  const minha = h("div", null, naTv.el, vendoAgora.el, faltaDizer.el, gostou.el, novidades, ofertaDeInstalar, ofertaDosAvisos, assistindo.el, saindo.el, paraVer.el, esperando.el, top10.el, sugestoes.el, jaVi.el, h("p", { class: "lema" }, "Aqui ninguém paga multa por atraso"));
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

  /** Uma oferta de cada vez: a de instalar e, depois dela, a dos avisos. */
  function mostrarOferta({ quer, espera }) {
    const como = comoInstalar();
    ofertaDeInstalar.hidden = !como;
    botaoDeInstalar.hidden = como !== "botao";
    paraInstalar.textContent = como === "iphone"
      ? "Para abrir o Quero Ver como um aplicativo, toque em Compartilhar, o quadrado com a seta para cima, e em Adicionar à Tela de Início."
      : "Ponha o Quero Ver na tela do celular, para abrir como um aplicativo.";
    // Com o ajudante, quem sabe se a pessoa viu até o fim é ele; o episódio novo, só o servidor.
    const doFim = quer.length && !temAjudante();
    ofertaDosAvisos.hidden = Boolean(como) || !(doFim || espera.length) || !podeOferecerAvisos();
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
    const daTv = [lugarDeAgora(), lugarParaPerguntar()];
    vendoAgora.mostrar(daTv[0]);
    faltaDizer.mostrar(daTv[1]);
    // Uma pergunta de cada vez: as da TV, que dizem o que ela viu, vêm antes.
    const acabou = !daTv.some(Boolean) && paraPerguntar(viu);
    gostou.mostrar(acabou ? { id: acabou.id, tipo: acabou.tipo, titulo: acabou.titulo } : null);
    mostrarNovidades(quer);
    mostrarOferta({ quer, espera });
    const comecadas = quer.filter(estaAssistindo);
    assistindo.el.hidden = !comecadas.length;
    assistindo.mostrar(comecadas, { contagem: `— ${comecadas.length}` });
    const saem = vaoSair(quer, estado.ajustes.meus);
    saindo.el.hidden = !saem.length;
    saindo.mostrar(saem, { contagem: `— ${saem.length}` });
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
    top10.desenhar();
    sugestoes.aoMudar();
  }

  function aoEntrar() {
    desenhar();
    sugestoes.aoEntrar();
  }

  return { el, nome: "Minha lista", aoEntrar, aoMudar: desenhar, procurarPor: busca.procurarPor, digitado: busca.digitado };
}
