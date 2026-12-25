/**
 * Os catálogos dos streamings, para achar o que pôr na lista. Com o TMDB, o catálogo inteiro vem sozinho, página a
 * página; com o Claude, ele monta uma parte do catálogo quando a pessoa pede. O que ele já achou fica guardado e aparece
 * na hora em qualquer filtro em que sirva, sem outra pesquisa.
 */

import { ErroDaFonte, h, normalizar, plural, quando } from "./base.js";
import { jaAchados } from "./filtros.js";
import { GENEROS } from "./generos.js";
import { estado, lista } from "./nucleo.js";
import { caixinhasVazias, cartaoDoCatalogo, explicar, grade, letreiro, nomeDoRecorte, recado, segmentos, seletor, semFonte } from "./pecas.js";
import { SERVICOS, dadosDoServico } from "./servicos.js";

const ORDENS = [["alta", "Em alta"], ["nota", "Melhor nota"], ["novos", "Mais novos"]];
/** Os streamings que ficam no trilho; os outros, dezenas deles, vão no seletor do fim. */
const NO_TRILHO = 10;
const LIMITE_DO_GUARDADO = 240;

export function criarTelaCatalogos() {
  // Uma linha só: o letreiro não muda de altura quando a pessoa passa de um streaming para outro.
  const topo = letreiro({ maximo: 1 });
  const filtro = { servico: "", tipo: "tudo", genero: "", ordem: "alta" };
  /** Enquanto a pessoa não toca num streaming, valem os que ela assina. */
  let escolheu = false;
  const trilho = h("div", { class: "trilho servicos", role: "group", "aria-label": "Streaming" });
  const grid = grade(cartaoDoCatalogo, { rotulo: "Títulos do catálogo" });
  const pe = h("div", { class: "pe-do-catalogo" });

  /** Os streamings que a fonte conhece, na ordem dela; até ela responder, os da lista do app. */
  let servicos = SERVICOS.map((s) => ({ s: s.id, nome: s.nome }));
  let pediuServicos = false;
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
    recomecar();
  };
  const tipo = segmentos({ rotulo: "Tipo", opcoes: [["tudo", "Tudo"], ["filme", "Filmes"], ["serie", "Séries"]], valor: "tudo", aoMudar: mudar("tipo") });
  const genero = seletor({ rotulo: "Gênero", opcoes: [["", "Qualquer gênero"]], aoMudar: mudar("genero") });
  const ordem = seletor({ rotulo: "Ordem", opcoes: ORDENS, valor: "alta", aoMudar: mudar("ordem") });
  const outros = seletor({ rotulo: "Outros streamings", opcoes: [["", "Outros"]], aoMudar: (id) => id && escolher(id) });
  const el = h("section", { class: "tela", "aria-label": "Catálogos" },
    topo.el, trilho, tipo.el, h("div", { class: "trilho filtros" }, genero.el, ordem.el), grid.el, pe);

  const nomeDo = (id) => servicos.find((s) => s.s === id)?.nome || dadosDoServico(id, estado.ajustes.nomes?.[id]).nome;
  const meus = () => estado.ajustes.meus;
  const idsPedidos = () => (filtro.servico === "meus" ? meus() : [filtro.servico]);
  /** Tudo o que decide o que está na tela: mudou, o catálogo começa de novo. */
  const escolha = () => [estado.procurandoFonte, estado.fonte?.nome, filtro.servico, filtro.tipo, filtro.genero, filtro.ordem, ...meus()].join("|");

  function escolher(id) {
    escolheu = true;
    if (filtro.servico === id) return;
    filtro.servico = id;
    desenharServicos();
    recomecar();
  }

  function desenharServicos() {
    const doDono = meus();
    if (!escolheu || (filtro.servico === "meus" && doDono.length < 2)) filtro.servico = doDono.length > 1 ? "meus" : doDono[0] || servicos[0].s;
    const resto = servicos.map((s) => s.s).filter((s) => !doDono.includes(s));
    const visiveis = [...doDono, ...resto.slice(0, Math.max(3, NO_TRILHO - doDono.length))];
    const botao = (id, nome, cores) => h("button", {
      type: "button", class: "placa-botao", "aria-pressed": String(filtro.servico === id), onclick: () => escolher(id),
      estilo: { "--cor": cores.cor, "--tinta": cores.tinta },
    }, nome);
    trilho.replaceChildren(
      ...(doDono.length > 1 ? [botao("meus", "Os meus", { cor: "var(--anil)", tinta: "#fff" })] : []),
      ...visiveis.map((id) => botao(id, nomeDo(id), dadosDoServico(id))),
      outros.el);
    const nosOutros = resto.slice(Math.max(3, NO_TRILHO - doDono.length)).sort((a, b) => nomeDo(a).localeCompare(nomeDo(b), "pt-BR"));
    outros.oferecer([["", "Outros"], ...nosOutros.map((id) => [id, nomeDo(id)])], filtro.servico);
    outros.el.hidden = !nosOutros.length;
  }

  function desenharTopo() {
    const nome = filtro.servico === "meus" ? "Meus streamings" : nomeDo(filtro.servico);
    topo.escrever({ nome, baixo: [nomeDoRecorte(filtro.tipo), filtro.genero].filter(Boolean).join(" · ") });
  }

  async function pedirServicos() {
    if (pediuServicos || !estado.fonte?.servicos) return;
    pediuServicos = true;
    try {
      servicos = await estado.fonte.servicos();
      desenharServicos();
      desenharTopo();
    } catch {
      pediuServicos = false;
    }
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
    if (!estado.fonte) desenharPe();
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
      const resposta = await estado.fonte.catalogo({ ids: idsPedidos(), tipo: filtro.tipo, genero: filtro.genero || null, ordem: filtro.ordem, pagina: pagina + 1 }, { sinal: pedido.signal });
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
    const quem = filtro.servico === "meus" ? `meus.${[...meus()].sort().join(".")}` : filtro.servico;
    return [quem, filtro.tipo, normalizar(filtro.genero).replace(/ /g, "_") || "todos"].join("-").slice(0, 180);
  }

  async function abrirGuardado() {
    const minha = vez;
    carregando = true;
    desenharPe();
    const guardados = await estado.guarda.lerCatalogos().catch(() => new Map());
    if (minha !== vez) return;
    carregando = false;
    ({ daqui, deFora } = jaAchados(guardados, chave(), { ids: idsPedidos(), tipo: filtro.tipo, genero: filtro.genero }));
    itens = [...daqui, ...deFora];
    montadoEm = daqui.length ? guardados.get(chave()).em : null;
    grid.mostrar(itens);
    desenharPe();
  }

  /** Pede ao Claude mais uma leva; as caixinhas vão aparecendo enquanto ele escreve. */
  async function montar({ doZero = false } = {}) {
    if (carregando) return;
    const minha = vez;
    const antes = doZero ? [] : itens;
    carregando = montando = true;
    pedido = new AbortController();
    const sem = (titulos, estes) => titulos.filter((t) => !estes.some((e) => e.id === t.id));
    let chegaram = 0;
    desenharPe();
    try {
      const novos = await estado.fonte.catalogo({
        servicos: idsPedidos().map(nomeDo), tipo: filtro.tipo, genero: filtro.genero || null,
        menos: [...antes, ...lista()].map((t) => t.titulo),
      }, {
        sinal: pedido.signal,
        aoChegar(parciais) {
          if (minha !== vez) return;
          chegaram = parciais.length;
          grid.mostrar([...antes, ...sem(parciais, antes)]);
          desenharPe(null, chegaram);
        },
      });
      if (minha !== vez) return;
      const ineditos = sem(novos, antes);
      if (!ineditos.length) throw new ErroDaFonte("nada-novo");
      daqui = [...(doZero ? [] : daqui), ...ineditos].slice(0, LIMITE_DO_GUARDADO);
      itens = doZero ? [...daqui, ...sem(deFora, daqui)] : [...antes, ...ineditos];
      montadoEm = Date.now();
      estado.guarda.salvarCatalogo(chave(), { itens: daqui, em: montadoEm });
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
      const quem = filtro.servico === "meus" ? "Os seus streamings não têm" : `${nomeDo(filtro.servico)} não tem`;
      // Há streaming que o TMDB não acompanha: dizer que ele "não tem título" enganaria quem o assina.
      if (!idsPedidos().some((id) => servicos.some((s) => s.s === id)))
        return [recado(`${quem} catálogo aqui`, "O TMDB, de onde vêm os catálogos, não acompanha esse streaming. Os títulos dele você acha pela busca, na sua lista.", ["Ir para a busca", "#lista"])];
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
      const quem = filtro.servico === "meus" ? "dos seus streamings" : `de ${nomeDo(filtro.servico)}`;
      return [queda, recado("Este catálogo ainda não foi montado", `O Claude pesquisa na internet e traz até 20 títulos ${quem} por vez. Leva um ou dois minutos, usa o limite do seu plano e fica guardado.`, ["Montar o catálogo", () => montar()])].filter(Boolean);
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
    if (!fonte) pe.replaceChildren(semFonte("trazer os catálogos"));
    else pe.replaceChildren(...(fonte.automatica ? peDoTmdb(erro) : peDoClaude(erro, chegaram)));
  }

  // Chegando perto do fim da página, a seguinte já vem; o botão fica para quando o celular não avisa.
  new IntersectionObserver((vistos) => {
    if (vistos.some((v) => v.isIntersecting) && !el.hidden && estado.fonte?.automatica && itens.length) carregar();
  }, { rootMargin: "900px" }).observe(pe);

  function entrar() {
    ordem.el.hidden = !estado.fonte?.automatica;
    genero.oferecer([["", "Qualquer gênero"], ...GENEROS.map((g) => [g.nome, g.nome])]);
    pedirServicos();
    desenharServicos();
    if (escolha() !== mostrado || (!itens.length && !carregando)) recomecar();
  }

  return {
    el,
    nome: "Catálogos",
    aoEntrar: entrar,
    /** Com a tela já aberta, podem chegar a fonte e os streamings da pessoa; o resto só muda o botão de cada caixinha. */
    aoMudar: () => (escolha() === mostrado ? grid.atualizar() : entrar()),
  };
}
