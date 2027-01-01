/**
 * Os catálogos dos streamings, para achar o que pôr na lista, com a lupa que procura pelo nome no streaming escolhido. Com
 * o TMDB, o catálogo inteiro vem sozinho, página a página; com o Claude, ele monta uma parte do catálogo quando a pessoa
 * pede. O que ele já achou fica guardado e aparece na hora em qualquer filtro em que sirva, sem outra pesquisa.
 */

import { ErroDaFonte, h, normalizar, plural, quando, trocarFilhos } from "./base.js";
import { criarBusca } from "./busca.js";
import { jaAchados } from "./filtros.js";
import { generosDe } from "./generos.js";
import { estado, lista } from "./nucleo.js";
import { caixinhasVazias, cartaoDoCatalogo, explicar, grade, letreiro, nomeDoRecorte, recado, segmentos, seletor, semFonte } from "./pecas.js";
import { semOsDe } from "./titulo.js";
import { criarTrilho } from "./trilho.js";

const ORDENS = [["alta", "Em alta"], ["nota", "Melhor nota"], ["novos", "Mais novos"]];
const LIMITE_DO_GUARDADO = 240;

export function criarTelaCatalogos() {
  // Uma linha só: o letreiro não muda de altura quando a pessoa passa de um streaming para outro.
  const topo = letreiro({ maximo: 1 });
  const filtro = { tipo: "tudo", genero: "", ordem: "alta" };
  const trilho = criarTrilho({
    aoEscolher() {
      busca.aoTrocarEscopo();
      // Com a lupa aberta, o catálogo do outro streaming espera ela fechar.
      if (!busca.aberta()) recomecar();
    },
    aoSaber() {
      busca.aoTrocarEscopo();
      desenharTopo();
    },
  });
  /** O catálogo que o TMDB diz ser do Claro tem também o que não vem no plano, e só a ficha de cada um, que pergunta a ele, sabe qual é. */
  const doClaro = h("p", { class: "na-ordem apoio", hidden: true }, "Boa parte daqui é de canais que a Claro vende à parte, como HBO e Telecine, ou só se aluga. A ficha de cada título diz.");
  const arrumarODoClaro = () => (doClaro.hidden = busca.aberta() || !estado.fonte?.automatica || trilho.ids().join() !== "claro");
  const grid = grade(cartaoDoCatalogo, { rotulo: "Títulos do catálogo" });
  const pe = h("div", { class: "pe-do-catalogo" });

  let vez = 0;
  let pedido = null;
  let carregando = false;
  /** O Claude está pesquisando agora (e não só abrindo o que ele já montou). */
  let montando = false;
  let itens = [];
  /** Dos `itens`, os que o Claude montou para esta escolha, que ficam guardados com ela, e os que vieram das outras. */
  let daqui = [];
  let deFora = [];
  let pagina = 0;
  let temMais = false;
  let montadoEm = null;
  let mostrado = "";

  const mudar = (campo) => (valor) => {
    filtro[campo] = valor;
    oferecerGeneros();
    recomecar();
  };
  const tipo = segmentos({ rotulo: "Tipo", opcoes: [["tudo", "Tudo"], ["filme", "Filmes"], ["serie", "Séries"]], valor: "tudo", aoMudar: mudar("tipo") });
  const genero = seletor({ rotulo: "Gênero", opcoes: [["", "Qualquer gênero"]], aoMudar: mudar("genero") });
  const ordem = seletor({ rotulo: "Ordem", opcoes: ORDENS, valor: "alta", aoMudar: mudar("ordem") });
  const filtros = h("div", { class: "trilho filtros" }, tipo.el, genero.el, ordem.el);
  const oferecerGeneros = () => (filtro.genero = genero.oferecer([["", "Qualquer gênero"], ...generosDe(filtro.tipo).map((g) => [g, g])], filtro.genero));
  oferecerGeneros();

  /** Tudo o que decide o que está na tela: mudou, o catálogo começa de novo. */
  const escolha = () => [estado.procurandoFonte, estado.fonte?.nome, trilho.qual(), filtro.tipo, filtro.genero, filtro.ordem, ...estado.ajustes.meus].join("|");

  const busca = criarBusca({
    nome: "catalogos",
    escopo: () => ({ ids: trilho.ids(), nomes: trilho.ids().map(trilho.nomeDo), em: trilho.em() }),
    // Os streamings continuam à vista: tocar em outro mostra o que há com esse nome nele.
    aoAbrir(aberta) {
      for (const parte of [topo.el, filtros, grid.el, pe]) parte.hidden = aberta;
      arrumarODoClaro();
      if (!aberta) entrar();
    },
  });
  const el = h("section", { class: "tela", "aria-label": "Catálogos" },
    topo.el, h("div", { class: "cabeceira" }, busca.formulario), trilho.el, busca.el, filtros, doClaro, grid.el, pe);

  function desenharTopo() {
    // Antes de a lista chegar não se sabe quais são os streamings da pessoa, e o do trilho é um qualquer.
    topo.escrever({ nome: estado.pronto ? trilho.nome() : "Catálogos", baixo: [nomeDoRecorte(filtro.tipo), filtro.genero].filter(Boolean).join(" · ") });
    arrumarODoClaro();
  }

  function recomecar() {
    pedido?.abort();
    vez++;
    carregando = montando = false;
    itens = daqui = deFora = [];
    pagina = 0;
    temMais = true;
    montadoEm = null;
    mostrado = escolha();
    grid.mostrar([]);
    desenharTopo();
    if (!estado.fonte || !estado.pronto) desenharPe();
    else if (estado.fonte.automatica) carregar();
    else abrirGuardado();
  }

  /** Mais uma página do TMDB. */
  async function carregar() {
    if (carregando || !temMais) return;
    const minha = vez;
    carregando = true;
    pedido = new AbortController();
    desenharPe();
    try {
      const resposta = await estado.fonte.catalogo({ ids: trilho.ids(), tipo: filtro.tipo, genero: filtro.genero || null, ordem: filtro.ordem, pagina: pagina + 1 }, { sinal: pedido.signal });
      if (minha !== vez) return;
      pagina++;
      itens = [...itens, ...resposta.itens];
      ({ temMais } = resposta);
      carregando = false;
      grid.mostrar(itens);
      desenharPe();
    } catch (erro) {
      if (minha !== vez) return;
      carregando = false;
      desenharPe(erro);
    }
  }

  /** Onde o catálogo montado pelo Claude fica guardado: um por escolha de streaming, tipo e gênero. */
  function chave() {
    const quem = trilho.todosOsMeus() ? `meus.${[...trilho.ids()].sort().join(".")}` : trilho.qual();
    return [quem, filtro.tipo, normalizar(filtro.genero).replace(/ /g, "_") || "todos"].join("-").slice(0, 180);
  }

  async function abrirGuardado() {
    const minha = vez;
    carregando = true;
    desenharPe();
    const guardados = await estado.guarda.lerCatalogos().catch(() => new Map());
    if (minha !== vez) return;
    carregando = false;
    ({ daqui, deFora } = jaAchados(guardados, chave(), { ids: trilho.ids(), tipo: filtro.tipo, genero: filtro.genero }));
    itens = [...daqui, ...deFora];
    montadoEm = daqui.length ? guardados.get(chave()).em : null;
    grid.mostrar(itens);
    desenharPe();
  }

  /** Pede ao Claude mais uma leva; as caixinhas vão aparecendo enquanto ele escreve. */
  async function montar({ doZero = false } = {}) {
    if (carregando) return;
    const minha = vez;
    const daEscolha = chave();
    const jaTinha = daqui;
    const antes = doZero ? [] : itens;
    carregando = montando = true;
    const meu = (pedido = new AbortController());
    let chegaram = 0;
    desenharPe();
    try {
      const novos = await estado.fonte.catalogo({
        servicos: trilho.ids().map(trilho.nomeDo), tipo: filtro.tipo, genero: filtro.genero || null,
        menos: [...antes, ...lista()].map((t) => t.titulo),
      }, {
        sinal: meu.signal,
        aoChegar(parciais) {
          if (minha !== vez) return;
          chegaram = parciais.length;
          grid.mostrar([...antes, ...semOsDe(parciais, antes)]);
          desenharPe(null, chegaram);
        },
      });
      const ineditos = semOsDe(novos, antes);
      // O catálogo montado de novo só toma o lugar do antigo quando vem inteiro.
      const ficam = doZero && !meu.signal.aborted ? [] : jaTinha;
      const agora = { itens: [...ficam, ...semOsDe(ineditos, ficam)].slice(0, LIMITE_DO_GUARDADO), em: Date.now() };
      // O que veio antes de a pessoa passar para outro streaming também fica guardado: já gastou do limite dela.
      if (ineditos.length) estado.guarda.salvarCatalogo(daEscolha, agora);
      if (minha !== vez) return;
      if (!ineditos.length) throw new ErroDaFonte("nada-novo");
      daqui = agora.itens;
      itens = doZero ? [...daqui, ...semOsDe(deFora, daqui)] : [...antes, ...ineditos];
      montadoEm = agora.em;
      carregando = montando = false;
      grid.mostrar(itens);
      desenharPe();
    } catch (erro) {
      if (minha !== vez) return;
      carregando = montando = false;
      grid.mostrar(itens);
      desenharPe(erro);
    }
  }

  function peDoTmdb(erro) {
    if (erro) return [recado("", explicar(erro), erro.motivo === "chave" ? ["Abrir os ajustes", "#ajustes"] : ["Tentar de novo", carregar])];
    if (carregando) return itens.length ? [h("p", { class: "apoio" }, "Carregando mais…")] : [caixinhasVazias(12)];
    if (!itens.length) {
      const quem = trilho.todosOsMeus() ? "Os seus streamings não têm" : `${trilho.nome()} não tem`;
      // Dizer que o streaming "não tem título" enganaria quem assina um que o TMDB não acompanha.
      if (!trilho.acompanhado())
        return [recado(`${quem} catálogo aqui`, "O TMDB, de onde vêm os catálogos, não acompanha esse streaming. Os títulos dele você acha pelo nome, na lupa.")];
      return [recado("Nada por aqui", `${quem} título com esses filtros.`)];
    }
    return temMais ? [h("button", { type: "button", class: "botao", onclick: carregar }, "Carregar mais")] : [h("p", { class: "apoio" }, "O catálogo acaba aqui.")];
  }

  function peDoClaude(erro, chegaram = 0) {
    if (carregando && !montando) return [caixinhasVazias(6)];
    if (montando) {
      return [
        h("p", { class: "apoio pesquisando", role: "status" }, chegaram ? `O Claude está montando o catálogo. ${plural(chegaram, "título até agora", "títulos até agora")}.` : "O Claude está pesquisando na internet. Pode levar um ou dois minutos."),
        h("button", { type: "button", class: "botao", onclick: () => pedido?.abort() }, "Parar"),
        ...(itens.length || chegaram ? [] : [caixinhasVazias(6)]),
      ];
    }
    const queda = erro && h("p", { class: "apoio", role: "status" }, explicar(erro));
    if (!itens.length) {
      return [queda, recado("Este catálogo ainda não foi montado", `O Claude pesquisa na internet e traz até 20 títulos ${trilho.de()} por vez. Leva um ou dois minutos, usa o limite do seu plano e fica guardado.`, ["Montar o catálogo", () => montar()])].filter(Boolean);
    }
    return [
      queda,
      h("button", { type: "button", class: "botao forte", onclick: () => montar() }, "Trazer mais títulos"),
      montadoEm && h("button", { type: "button", class: "botao", onclick: () => montar({ doZero: true }) }, "Montar de novo"),
      h("p", { class: "apoio" }, montadoEm ? `Montado em ${quando(montadoEm)}. O que está em cada streaming muda todo mês.` : "São os que o Claude já tinha achado. Para ter mais, ele pesquisa de novo."),
    ].filter(Boolean);
  }

  function desenharPe(erro, chegaram) {
    const { fonte } = estado;
    if (!estado.pronto) pe.replaceChildren(caixinhasVazias(6));
    else if (!fonte) pe.replaceChildren(semFonte("trazer os catálogos"));
    else trocarFilhos(pe, fonte.automatica ? peDoTmdb(erro) : peDoClaude(erro, chegaram));
  }

  // Chegando perto do fim da página, a seguinte já vem; o botão fica para quando o celular não avisa.
  new IntersectionObserver((vistos) => {
    if (vistos.some((v) => v.isIntersecting) && !el.hidden && estado.fonte?.automatica && itens.length) carregar();
  }, { rootMargin: "900px" }).observe(pe);

  function entrar() {
    ordem.el.hidden = !estado.fonte?.automatica;
    trilho.entrar();
    busca.aoTrocarEscopo();
    if (busca.aberta()) busca.aoMudar();
    else if (escolha() !== mostrado || (!itens.length && !carregando)) recomecar();
  }

  return {
    el,
    nome: "Catálogos",
    aoEntrar: entrar,
    /** Com a tela já aberta, podem chegar a fonte e os streamings da pessoa; o resto só muda o botão de cada caixinha. */
    aoMudar: () => (busca.aberta() ? busca.aoMudar() : escolha() === mostrado ? grid.atualizar() : entrar()),
    digitado: busca.digitado,
    procurarPor: busca.procurarPor,
  };
}
