/**
 * O sorteio: para quando a pessoa quer ver algo e não sabe o quê. As caixinhas correm na prateleira e param na sorteada,
 * que sai da lista dela, inteira ou só de um tópico, ou do catálogo de um streaming, sempre com os filtros que ela escolher. Da lista,
 * só sai o que passa nos streamings dela. Quando antes da sorteada há outro filme, ou outra série, da mesma saga que a pessoa ainda não
 * viu, a fita volta até ele, se este sorteio o alcança: as sagas são vistas na ordem, a não ser que ela peça a sorteada assim mesmo. E a
 * série começada continua do próximo episódio, a não ser que ela ligue a chave do episódio aleatório: aí não há ordem nenhuma, e da
 * série que sai, sai também um episódio. Com o ajudante, o que saiu só pede uma escolha: Vamos assistir, que já o põe na TV (na_tv.js), ou
 * Sortear outro. Com a chave do sorteio automático ligada (mistura_na_tela.js), só saem séries que a TV pode passar, e o Vamos assistir a
 * deixa seguindo sozinha, uma série atrás da outra, a começar por esta (README.md, Decisões do Rafael).
 */

import { temAjudante } from "./ajudante.js";
import { ErroDaFonte, ateODia, avisar, duracao, esperar, h, hoje, icone, linhaCurta, plural, semMovimento, trocarFilhos } from "./base.js";
import { caixinha } from "./capa.js";
import { nomeLaFora } from "./em_portugues.js";
import { criarEpisodioAleatorio } from "./episodio_aleatorio.js";
import { andamento, ateEste, comecou, emDia, mesmoEpisodio, paraSortear, quemViu, sigla } from "./episodios.js";
import { pedeNoClaro } from "./ficha_nova.js";
import { cartazesDaFita, daParaVer, eDela, escolhasDeAno, filtrar, jaEstreou, lugaresDe, melhorLugar, oQueFalta, oQueTemNaLista, semLugar, soNoClaro, sortearConhecido } from "./filtros.js";
import { generosDe } from "./generos.js";
import { montarMistura, podeEntrar } from "./mistura.js";
import { abrirAsSeries, automaticoLigado, chaveDoAutomatico, comecarNaTv, faltaNaTv, ligarAutomatico, passandoSozinha, recadoDoQueFalta } from "./mistura_na_tela.js";
import { desistirDaTv, naTv, recadoDaTv } from "./na_tv.js";
import { acharPaginasDeste, aprenderSequencias, assina, comPaginas, comSequencia, editar, estado, faltaASequencia, faltaPerguntarAoClaro, lista, marcarEpisodios, marcarVisto, naLista, procurandoPagina, pularNaOrdem, pulou, saberDoClaro, sumiuDoClaro, temporadaDe } from "./nucleo.js";
import { botaoJaVi, botaoQuero, chaveDoAleatorio, conhecidos, eloParaVer, explicar, lembrar, letreiro, ondeFicou, quandoSai, recado, segmentos, seletor, viEpisodio } from "./pecas.js";
import { ateQuandoAqui } from "./por_streaming.js";
import { caminhoNoServico, noServico } from "./servicos.js";
import { doTopico } from "./topicos.js";
import { criarTrilhoDeTopicos, escolherTitulos } from "./topicos_na_tela.js";
import { criarTrilho } from "./trilho.js";

const TIPOS = [["", "Filme e série"], ["filme", "Filmes"], ["serie", "Séries"]];
const TEMPOS = [["", "Qualquer duração"], ["30", "Até 30 min"], ["60", "Até 1 hora"], ["100", "Até 1h40"], ["130", "Até 2h10"]];
const NOTAS = [["", "Qualquer nota"], ["6", "Nota 6 ou mais"], ["7", "Nota 7 ou mais"], ["8", "Nota 8 ou mais"]];
/** Quantas vezes o sorteio procura um título que a pessoa ainda não tenha e que ainda não tenha saído. */
const TENTATIVAS = 4;
/** Quantas vezes um sorteio espera o Claro dizer se o que saiu vem no plano. Lá, quase tudo é de um canal à parte, e a resposta demora. */
const PERGUNTAS_AO_CLARO = 3;
/** Quantas caixinhas passam pela moldura até a sorteada, e quantas a fita mostra de cada lado dela. */
const PASSAM = 22;
const AO_LADO = 4;
const TEMPO_DA_FITA = 3000;
/** O nome da continuação sorteada fica no letreiro por este tempo, e depois a fita volta: quanto mais longe, mais devagar. */
const TEMPO_DE_LER = 1400;
const tempoDaVolta = (caixinhas) => Math.min(2200, 840 + 60 * Math.abs(caixinhas));
/** Os que já saíram ficam guardados no celular: quem sorteia de novo noutro dia não recebe os mesmos. */
const NO_CELULAR = "quero-ver:sorteio";
const LEMBRA = 300;

function osQueSairam() {
  try {
    const guardados = JSON.parse(localStorage.getItem(NO_CELULAR));
    return new Set(Array.isArray(guardados) ? guardados : []);
  } catch {
    return new Set();
  }
}

function guardarOsQueSairam(sairam) {
  try {
    localStorage.setItem(NO_CELULAR, JSON.stringify([...sairam].slice(-LEMBRA)));
  } catch {
    // Sem onde guardar, valem só enquanto o app está aberto.
  }
}

export function criarTelaSorteio() {
  const topo = letreiro({ maximo: 3, altura: 36 });
  // Com a altura já reservada, a fita não pula quando o nome sorteado aparece.
  topo.el.classList.add("alto");
  const filtro = { topico: "", tipo: "", genero: "", anos: "", ate: "", nota: "", lugares: "" };
  /** A pessoa ligou a chave do episódio aleatório. Ela começa sempre desligada. */
  let aleatorio = false;
  /** O sorteio automático das escolhas de agora, {chave, mistura}. Ele se guarda porque cada série gasta uma consulta dos links. */
  let montado = null;
  const doAcaso = criarEpisodioAleatorio(() => desenhar());
  /** De onde se sorteia: da "lista" ou do "streaming" escolhido no trilho. */
  let deOnde = "lista";
  /** O catálogo do streaming com os filtros de agora: {chave, chegou}, e depois {total, itens, aoAcaso} ou {erro}. */
  let catalogo = null;
  const sairam = osQueSairam();
  /** O que saiu no sorteio: o que falta ver antes do sorteado, na ordem, e ele no fim. Vazio, ainda não houve sorteio. */
  let saiu = [];
  /** Onde o que saiu começa na fita, e qual deles está na moldura. */
  let comeco = 0;
  let naMoldura = 0;
  let girando = false;
  /** A pessoa pediu o sorteio de outra tela: ele começa assim que esta abrir. */
  let girarAoEntrar = false;
  /** O número do sorteio que vale: quem muda um filtro no meio dele começa de novo, e o que ainda ia chegar é ignorado. */
  let vez = 0;
  /** O recado do que deu errado no último sorteio: fica na tela até a pessoa tentar de novo, mesmo que a lista mude por trás. */
  let falha = null;
  let naFita = "";
  /** De quem a ficha já foi pedida neste sorteio. */
  const perguntados = new Set();

  const correia = h("div", { class: "fita-trilho" });
  const fita = h("div", { class: "fita", "aria-hidden": "true" }, correia);
  const acoes = h("div", { class: "acoes-do-sorteio" });
  const aviso = h("div", { role: "status" });
  const botao = h("button", { type: "button", class: "botao forte grande", onclick: girar }, icone("dado"), h("span", null, "Sortear"));
  /** O Vamos assistir do que saiu ou, no lugar dele, como ele vai na TV. */
  const vamos = h("div", { class: "vamos", hidden: true });

  const mudar = (campo) => (valor) => {
    filtro[campo] = valor;
    voltarAoComeco();
  };
  const fontes = segmentos({ rotulo: "Sortear de onde", opcoes: [["lista", "Da minha lista"], ["streaming", "Dos streamings"]], valor: "lista", aoMudar: (v) => {
    deOnde = v;
    voltarAoComeco();
  } });
  const tipo = seletor({ rotulo: "Tipo", opcoes: TIPOS, aoMudar: mudar("tipo") });
  const genero = seletor({ rotulo: "Gênero", opcoes: [["", "Qualquer gênero"]], aoMudar: mudar("genero") });
  const ano = seletor({ rotulo: "Ano de lançamento", opcoes: [["", "Qualquer ano"]], aoMudar: mudar("anos") });
  const nota = seletor({ rotulo: "Nota", opcoes: NOTAS, aoMudar: mudar("nota") });
  const tempo = seletor({ rotulo: "Duração", opcoes: TEMPOS, aoMudar: mudar("ate") });
  const lugares = seletor({ rotulo: "Onde ver", opcoes: [["", "Só nos meus streamings"]], aoMudar: mudar("lugares") });
  const trilho = criarTrilho({ aoEscolher: voltarAoComeco, aoSaber: () => desenhar() });
  const topicos = criarTrilhoDeTopicos({ escolhe: true, aoEscolher: mudar("topico") });
  const chaveDaTv = chaveDoAutomatico({ topico: () => filtro.topico, aoMudar: mudouOAutomatico });
  const falta = recadoDoQueFalta();
  const comoSegue = h("p", { class: "apoio" }, "Toque em Sortear e depois em Vamos assistir: dali em diante, a TV segue sozinha.");
  const asSeries = h("button", { type: "button", class: "botao", onclick: verAsSeries }, "Escolher as séries");
  /** A chave do sorteio automático, com o que falta para ele. Ela fica com as outras ou, quando sai uma série, junto dela. */
  const automatico = h("div", { class: "do-automatico" }, chaveDaTv.el, falta.el, comoSegue, asSeries);
  const doQueSaiu = h("div", { class: "do-que-saiu" });
  /** Como a TV vai, enquanto passa sozinha o que se sorteou daqui. */
  const daTv = recadoDaTv();
  const chave = chaveDoAleatorio({ aoMudar(ligada) {
    aleatorio = ligada;
    voltarAoComeco();
  } });
  /** Quantos ficam de fora por não estarem nos streamings dela: logo embaixo de onde ela muda isso. */
  const deFora = h("p", { class: "na-ordem apoio", hidden: true });
  const asChaves = h("div", { class: "do-sorteio" }, automatico, chave.el,
    h("div", { class: "filtros-do-sorteio" }, tipo.el, genero.el, ano.el, nota.el, tempo.el, lugares.el), deFora);
  const el = h("section", { class: "tela", "aria-label": "Sorteio" },
    topo.el, fita, h("div", { class: "comando" }, vamos, botao), daTv.el, aviso, doQueSaiu, acoes, fontes.el, topicos.el, trilho.el, asChaves);

  const daLista = () => deOnde === "lista";
  const queroVer = () => lista().filter((t) => t.estado === "quero");
  /** O que entra no sorteio da lista: tudo o que ela quer ver ou, com um tópico, só o que é dele. */
  const doSorteio = () => (filtro.topico ? doTopico(filtro.topico, queroVer()) : queroVer());
  /** Se a pessoa consegue ver este da lista: num dos streamings dela, a não ser que ela tenha pedido o sorteio de qualquer lugar. */
  const alcanca = (t) => filtro.lugares === "tudo" || daParaVer(t, estado.ajustes.meus);
  /** Quem pode sair neste sorteio: da lista, o que está nela e dá para ver; dos streamings, o que está nos escolhidos. */
  const serve = (t) => (daLista() ? Boolean(naLista(t)) && alcanca(t) : lugaresDe(t).some((s) => trilho.ids().includes(s)));
  const faltaAntes = (t) => (aleatorio ? { antes: [], fora: [] } : oQueFalta(t, { achar: naLista, pulou, serve }));
  /** O que cada um faz aparecer: a continuação, o primeiro da saga ainda por ver. */
  const indicadoPor = (t) => faltaAntes(t).antes[0] || t;
  /** O sorteio é o automático: ele está ligado, e a TV pode passar. Sem isso, a tela diz o que falta, e o sorteio é o de sempre. */
  const noAutomatico = () => daLista() && automaticoLigado(filtro.topico) && !faltaNaTv();
  /** Com uma das chaves, só saem séries. */
  const soSeries = () => aleatorio || noAutomatico();
  /** O que há para ver hoje: sem as séries em dia, até sair episódio novo, sem o que vai estrear e, com uma chave, só o que ela deixa. */
  function paraVer() {
    const mistura = noAutomatico() ? aMistura() : null;
    return doSorteio().filter((t) => !emDia(t) && jaEstreou(indicadoPor(t)) && (!aleatorio || paraSortear(t).length > 0) && (!mistura || mistura.podeSair(t)));
  }
  const oTipo = () => (soSeries() ? "serie" : filtro.tipo);
  /** O que vale nos dois: o tipo, o gênero, os anos e o tempo. */
  const escolhas = () => ({ tipo: oTipo(), genero: filtro.genero, anos: filtro.anos, ate: Number(filtro.ate) });
  const comOsFiltros = () => filtrar(paraVer(), escolhas());
  const candidatos = () => comOsFiltros().filter(alcanca);
  /** Tudo o que ela quer ver e os filtros deixam, também o que hoje não dá: o sorteio automático diz por que cada um fica de fora. */
  const comAsEscolhas = () => filtrar(doSorteio(), escolhas());
  /** O que a TV passa sozinha e saiu daqui: do tópico escolhido ou, sem ele, da lista inteira. */
  const passando = () => (daLista() ? passandoSozinha(filtro.topico) : null);
  /** Se há episódio para a TV passar sozinha, ou a chave para desligar. Quem põe nela é o ajudante, que não existe dentro do Claude. */
  const temAutomatico = () => daLista() && !estado.noClaude && (automaticoLigado(filtro.topico) || comAsEscolhas().some((t) => t.tipo === "serie" && !emDia(t)));

  function aMistura() {
    const series = comAsEscolhas().filter((t) => t.tipo === "serie");
    const chave = JSON.stringify([filtro.topico, aleatorio, series.map(({ id }) => id)]);
    if (montado?.chave !== chave) montado = { chave, mistura: montarMistura(series, { aoAcaso: aleatorio }) };
    return montado.mistura;
  }

  function verAsSeries() {
    abrirAsSeries({ mistura: aMistura(), topico: filtro.topico, aleatorio, filmes: doSorteio().filter((t) => t.tipo === "filme").length });
  }

  /** A pessoa mexeu na chave: o que já saiu continua, a não ser que a TV não possa começar por ele. */
  function mudouOAutomatico(ligada) {
    const t = saiu.length ? naLista(saiu[naMoldura]) : null;
    if (ligada) montado = null;
    if (girando || (ligada && saiu.length && !(t && podeEntrar(t, aleatorio)))) return voltarAoComeco();
    if (ligada && t && noAutomatico()) aMistura().perguntar(t).then(desenhar);
    desenhar();
  }

  /** Abre o catálogo da escolha de agora, se ele ainda não estiver aberto. */
  function abrirCatalogo() {
    const escolha = { ids: trilho.ids(), ...escolhas(), nota: Number(filtro.nota) };
    const chave = JSON.stringify(escolha);
    if (catalogo?.chave === chave) return;
    catalogo?.parar.abort();
    const este = (catalogo = { chave, parar: new AbortController() });
    este.chegou = estado.fonte.catalogoInteiro(escolha, { sinal: este.parar.signal })
      .then((aberto) => Object.assign(este, aberto), (erro) => Object.assign(este, { erro }))
      .then(() => este === catalogo && desenhar());
  }

  function tentarDeNovo() {
    catalogo = null;
    voltarAoComeco();
  }

  function voltarAoComeco() {
    vez++;
    saiu = [];
    doAcaso.esquecer();
    falha = null;
    girando = botao.disabled = false;
    topo.el.classList.remove("correndo");
    for (const corrida of correia.getAnimations()) corrida.cancel();
    desenhar();
  }

  /** A posição da fita com a caixinha de número `i` no meio da moldura. */
  const noMeio = (i) => `translateX(calc(var(--passo) * ${-i} - var(--caixa) / 2))`;

  async function levarAte(i, { ms = 0, ritmo = "ease-in-out" } = {}) {
    const passos = [{ transform: correia.style.transform }, { transform: noMeio(i) }];
    correia.style.transform = noMeio(i);
    if (ms && !semMovimento()) await correia.animate(passos, { duration: ms, easing: ritmo }).finished.catch(() => {});
  }

  /** Acende, na moldura, o de número `i` do que saiu. */
  function porNaMoldura(i, opcoes) {
    naMoldura = i;
    fita.classList.add("parada");
    correia.querySelector(".escolhido")?.classList.remove("escolhido");
    correia.children[comeco + i].classList.add("escolhido");
    return levarAte(comeco + i, opcoes);
  }

  /** As caixinhas paradas na fita antes do sorteio: um pedaço do que está valendo. */
  function encherFita(titulos) {
    const chave = titulos.map((t) => t.id).join();
    if (chave === naFita) return;
    naFita = chave;
    levarAte(AO_LADO);
    correia.replaceChildren(...titulos.map((t) => h("span", { class: "fita-item" }, caixinha(t))));
  }

  /** Os filtros que valem para de onde se sorteia, cada um só com o que acha alguma coisa. */
  function arrumarFiltros() {
    const temCatalogo = Boolean(estado.fonte?.catalogoInteiro);
    fontes.el.hidden = !temCatalogo;
    if (!temCatalogo && !daLista()) {
      deOnde = "lista";
      fontes.marcar(deOnde);
    }
    trilho.el.hidden = nota.el.hidden = daLista();
    topicos.el.hidden = !daLista() || !lista().length;
    filtro.topico = topicos.oferecer(filtro.topico);
    lugares.el.hidden = !daLista();
    tipo.oferecer(soSeries() ? TIPOS.slice(-1) : TIPOS, filtro.tipo);
    // Dentro do Claude não se sabem os episódios de série nenhuma.
    chave.el.hidden = estado.noClaude;
    // A TV só passa sozinha o que está nos streamings da pessoa.
    filtro.lugares = lugares.oferecer([["", estado.ajustes.meus.length ? "Só nos meus streamings" : "Só nos streamings"], ...(noAutomatico() ? [] : [["tudo", "Em qualquer lugar"]])], filtro.lugares);
    const tem = daLista() ? oQueTemNaLista(paraVer()) : { generos: generosDe(oTipo()), anos: null };
    filtro.genero = genero.oferecer([["", "Qualquer gênero"], ...tem.generos.map((g) => [g, g])], filtro.genero);
    filtro.anos = ano.oferecer(escolhasDeAno(tem.anos), filtro.anos);
  }

  function sortearDeQualquerLugar() {
    lugares.escolher("tudo");
    mudar("lugares")("tudo");
  }

  function desligarAChave() {
    chave.marcar((aleatorio = false));
    voltarAoComeco();
  }

  function desligarOAutomatico() {
    ligarAutomatico(false, filtro.topico);
    voltarAoComeco();
  }

  /** A chave do sorteio automático, e o que ela mostra embaixo. O `noQueSaiu` é se ela fica junto da série que saiu. */
  function arrumarOAutomatico(noQueSaiu) {
    const lugar = noQueSaiu ? doQueSaiu : asChaves;
    // Fora do lugar dela só quando muda de um para o outro: a chave refeita embaixo do dedo perde o toque.
    if (automatico.parentNode !== lugar) lugar.prepend(automatico);
    if (!noQueSaiu) montado?.mistura.comecarPor(null);
    automatico.hidden = !temAutomatico();
    chaveDaTv.arrumar();
    falta.mostrar(automaticoLigado(filtro.topico) ? faltaNaTv() : null);
    asSeries.hidden = !noAutomatico() || Boolean(passando());
    comoSegue.hidden = asSeries.hidden || saiu.length > 0;
  }

  /** "7 títulos" ou, no sorteio de episódios, "5 séries". */
  const quantos = (n) => (soSeries() ? plural(n, "série", "séries") : plural(n, "título", "títulos"));

  /** O que há para sortear agora: os títulos que enchem a fita, o que o letreiro diz deles, o que ficou de fora e, sem nenhum, o recado. */
  function noSorteio() {
    if (daLista()) {
      const titulos = candidatos();
      const { topico } = filtro;
      if (noAutomatico()) return titulos.length ? { titulos, conta: `${quantos(titulos.length)} no sorteio` } : { titulos, conta: "Nada no sorteio", vazio: recado(
        "Nenhuma série para a TV passar", "Veja por que cada uma ficou de fora ou desligue o sorteio automático.", ["Ver as séries", verAsSeries], ["Desligar", desligarOAutomatico]) };
      const semLugar = comOsFiltros().length - titulos.length;
      const nosSeus = estado.ajustes.meus.length ? "nos seus streamings" : "em streaming nenhum";
      if (titulos.length) return {
        titulos, conta: `${quantos(titulos.length)} ${topico ? `em ${topico}` : "no sorteio"}`,
        nota: semLugar && `${quantos(semLugar)} ${semLugar > 1 ? "ficam de fora: não estão" : "fica de fora: não está"} ${nosSeus}.`,
      };
      return { titulos, conta: "Nada no sorteio", vazio: semLugar
        ? recado("Nada nos seus streamings", `O que ${topico ? `há em ${topico}` : "você quer ver"} não está ${nosSeus}.`, ["Sortear de qualquer lugar", sortearDeQualquerLugar])
        : paraVer().length
        ? recado("Nada com esses filtros", "Mude os filtros aqui embaixo para voltar a sortear.")
        : aleatorio && doSorteio().some((t) => t.tipo === "filme")
        ? recado("Nenhum episódio para sortear", `O que há para ver ${topico ? `em ${topico}` : "na sua lista"} é filme.`, ["Desligar o episódio aleatório", desligarAChave])
        : topico ? recado(doTopico(topico).length ? `Nada para ver em ${topico}` : `${topico} ainda está vazio`,
          doTopico(topico).length ? "O que está nele você já viu, ou ainda vai sair." : "Diga quais títulos da sua lista são daqui.",
          ["Pôr títulos", () => escolherTitulos(topico, voltarAoComeco)])
        : queroVer().length ? recado(...(queroVer().every(emDia)
          ? ["Você está em dia", "As séries da sua lista esperam episódio novo. Ponha outros títulos para sortear."]
          : ["Nada para ver ainda", "O que está na sua lista ainda vai sair. Ponha outros títulos para sortear."]), ["Ver os catálogos", "#catalogos"])
        : recado("Sua lista está vazia", "O sorteio tira um título do que você quer ver. Ponha alguns primeiro.", ["Ver os catálogos", "#catalogos"]) };
    }
    const { total, itens = [], erro } = catalogo;
    if (erro) return { titulos: [], conta: trilho.nome(), vazio: recado("", explicar(erro), ["Tentar de novo", tentarDeNovo]) };
    if (total) return { titulos: itens, conta: `${quantos(total)} ${trilho.em()}` };
    if (total === undefined) return { titulos: [], conta: "Contando os títulos…" };
    return { titulos: [], conta: "Nada no sorteio", vazio: trilho.acompanhado()
      ? recado("Nada com esses filtros", "Mude os filtros aqui embaixo ou escolha outro streaming.")
      : recado("Sem catálogo aqui", "O TMDB, de onde vêm os catálogos, não acompanha esse streaming.") };
  }

  function desenhar() {
    if (!daLista()) trilho.entrar();
    arrumarFiltros();
    if (girando) return;
    if (!daLista()) abrirCatalogo();
    const { titulos, conta, nota: osDeFora, vazio } = noSorteio();
    deFora.hidden = !osDeFora;
    deFora.textContent = osDeFora || "";
    daTv.mostrar(passando());
    if (saiu.length) return doAcaso.qual() ? mostrarEpisodio() : mostrarResultado();
    arrumarOAutomatico(false);
    porOVamos(null);
    topo.escrever({ nome: "O que ver hoje?", baixo: conta });
    acoes.replaceChildren();
    aviso.replaceChildren(...[vazio || falha].filter(Boolean));
    botao.lastChild.textContent = "Sortear";
    botao.hidden = fita.hidden = Boolean(vazio);
    fita.classList.remove("parada");
    if (titulos.length) encherFita(Array.from({ length: AO_LADO * 2 + 1 }, (_, i) => titulos[i % titulos.length]));
  }

  /** O tempo e o streaming do filme que não está na lista: o TMDB responde na hora, e o resultado se completa. */
  async function perguntarPor(t) {
    if (t.completo || naLista(t) || !t.tmdb || !estado.fonte?.automatica || perguntados.has(t.id)) return;
    perguntados.add(t.id);
    const ficha = await estado.fonte.detalhar(t).catch(() => null);
    const i = saiu.indexOf(t);
    if (!ficha || i < 0) return;
    saiu[i] = juntarAoConhecido({ ...ficha, ate: t.ate });
    if (!girando) desenhar();
  }

  /** O título com o que o app já sabe dele por outras telas; na lista ou fora dela, vale o que `t` diz. O `ate` é só deste sorteio. */
  const juntarAoConhecido = ({ ate, ...t }) => (lembrar(t), { ...conhecidos.get(t.id), estado: t.estado, ate });

  /** Marca o que a pessoa diz que já viu: da série que ainda passava quando o sorteado estreou, só até o episódio de que ele precisa. */
  const jaVi = (titulos) => async () => {
    const desfazer = [];
    try {
      for (const t of titulos) {
        const inteiro = t.ate && !t.porTemporada ? { ...t, ...(await estado.fonte.detalhar(t)) } : t;
        desfazer.unshift(t.ate ? marcarEpisodios(inteiro, ateEste(inteiro, t.ate)).desfazer : marcarVisto(inteiro));
      }
    } catch (erro) {
      return avisar(explicar(erro));
    }
    const [t] = titulos;
    avisar(titulos.length > 1 ? `Marquei os ${titulos.length} de antes.` : t.ate ? `${t.titulo}: visto até o ${sigla(naLista(t), t.ate)}.` : ondeFicou(naLista(t)),
      ["Desfazer", () => desfazer.forEach((volta) => volta())]);
  };

  /** Este a pessoa não vai ver: ele não segura mais nenhum outro da saga. */
  function pular(t) {
    pularNaOrdem(t);
    avisar(`${t.titulo} pulado: não segura mais os outros.`, ["Desfazer", () => pularNaOrdem(t, false)]);
  }

  /** A pessoa quer o que saiu, e não o que vem antes. O da lista fica assim até ela voltar atrás; o do streaming, só neste sorteio. */
  function verAssimMesmo(sorteado) {
    if (naLista(sorteado)) {
      editar(sorteado.id, { foraDeOrdem: true });
      avisar(`${sorteado.titulo} não espera mais os de antes.`, ["Desfazer", () => editar(sorteado.id, { foraDeOrdem: null })]);
    } else saiu[saiu.length - 1] = { ...saiu.at(-1), foraDeOrdem: true };
    mostrarResultado();
  }

  /** Onde ver o indicado: no streaming de que se sorteia ou, sem ele, no melhor para a pessoa. */
  function ondeVerO(t) {
    const doTrilho = daLista() ? [] : trilho.ids();
    const [noTrilho, nosMeus] = [doTrilho, estado.ajustes.meus].map((ids) => melhorLugar(t, ids, sumiuDoClaro(t)));
    return noTrilho && eDela(noTrilho, doTrilho) ? noTrilho : nosMeus;
  }

  /** Se basta abrir o lugar: é um streaming dela ou deste sorteio, e não pede mais nada. Sem ela dizer quais tem, são todos. */
  function bastaAbrir(t, { s, pede }) {
    const ids = daLista() ? estado.ajustes.meus : [...estado.ajustes.meus, ...trilho.ids()];
    return !pede && (!ids.length || ids.includes(s)) && !(s === "claro" && sumiuDoClaro(t));
  }

  /** Por que não dá para ver em casa o que saiu e está no Claro, quando nem o `melhor` lugar dele basta. */
  function avisoDoClaro(t, melhor) {
    if (melhor && bastaAbrir(t, melhor)) return null;
    const pede = pedeNoClaro(t);
    const porque = pede === "loja" ? "No Claro tv+, só para alugar ou comprar."
      : pede ? `No Claro tv+, só com o canal ${pede} no plano.`
      : sumiuDoClaro(t) && "A busca do Claro tv+ não achou este. Ele pode ter saído de lá.";
    return porque && h("p", { class: "na-ordem apoio" }, porque);
  }

  /** Até quando o que saiu fica no lugar em que ele abre, se está para sair. */
  function avisoDaSaida(t, melhor) {
    const sai = melhor && ateQuandoAqui(t, melhor);
    return sai && h("p", { class: "na-ordem apoio" }, `Fica ${noServico(melhor.s, melhor.nome)} ${ateODia(sai)}.`);
  }

  const eloDaFicha = (t) => h("a", { class: "elo", href: `#t-${t.id}` }, t.titulo);

  /** Um dos que vêm antes que só falta pôr na lista: ele está num streaming da pessoa. Do que o Claude diz, ninguém sabe o lugar. */
  function soFaltaPor(f) {
    return daLista() && !naLista(f) && (filtro.lugares === "tudo" || !f.tmdb || lugaresDe(f).some(assina));
  }

  /** O que vem antes do indicado e este sorteio não alcança, em uma frase, para a pessoa saber que a ordem começa noutro. */
  function semAlcance(fora) {
    const onde = daLista() ? [...new Set(fora.map((f) => (soFaltaPor(f) ? "na sua lista" : "nos seus streamings")))].join(" ou ") : trilho.em();
    const primeiro = [eloDaFicha(fora[0]), fora[0].ano ? `, de ${fora[0].ano}` : ""];
    if (fora.length === 1) return ["Antes dele vem ", ...primeiro, `, que não está ${onde}.`];
    return [`Antes dele vêm outros ${fora.length}, que não estão ${onde}. O primeiro é `, ...primeiro, "."];
  }

  /** Por que o indicado não é o que saiu, ou o que faltou saber do que saiu. */
  function porque(t, antes, sorteado) {
    if (antes.length) {
      const foraDosFiltros = daLista() && !candidatos().some((c) => c.id === t.id);
      const semEles = sorteado.sequencia?.deNovo && "O que saiu conta a história de novo, desde o começo: dá para ver sem os outros. ";
      return ["Saiu ", eloDaFicha(sorteado), `, mas este vem antes${foraDosFiltros ? ", mesmo fora dos filtros" : ""}. `, semEles, ...daSerie(t)];
    }
    return [...daSerie(t), ...(!t.sequencia && faltaASequencia(t) ? ["Não consegui ver se há outro antes deste."] : [])];
  }

  /** O que se sabe do episódio da vez: {proximo, total} e, quando o TMDB responde, o `sobre` dele. */
  function episodioDe(t) {
    if (t.tipo !== "serie" || !t.porTemporada || t.estado === "visto") return {};
    const agora = andamento(t);
    return { ...agora, sobre: agora.proximo && temporadaDe(t, agora.proximo.temporada)?.[agora.proximo.episodio - 1] };
  }

  /** De que episódio a pessoa continua, ou por qual começa, e até qual basta ver para seguir na ordem. */
  function daSerie(t) {
    const { proximo, total, sobre } = episodioDe(t);
    if (!total) return [];
    if (!proximo) return ["Você está em dia. ", t.proximoEm >= hoje() && `O próximo episódio sai ${quandoSai(t)}. `].filter(Boolean);
    const nome = sobre?.nome ? `, “${sobre.nome}”` : "";
    const ate = t.ate && !mesmoEpisodio(proximo, t.ate) ? `${nome && ","} e vá até o ${sigla(t, t.ate)}` : "";
    return [`${comecou(t) ? "Continue no" : "Comece pelo"} ${sigla(t, proximo)}${nome}${ate}. `];
  }

  /** Os dados da linha de baixo do letreiro. Cada um fica inteiro na linha: "3 temporadas" não se parte no meio. */
  const emLinha = (dados) => dados.filter(Boolean).map((dado) => dado.replaceAll(" ", "\u00a0")).join(" · ");
  const verAFicha = (t) => h("a", { class: "botao", href: `#t-${t.id}` }, "Ver a ficha");
  const viEste = (t, episodio) => h("button", { type: "button", class: "botao", onclick: () => viEpisodio(t, episodio) }, icone("feito"), "Vi este episódio");

  /** Como a TV está no título que saiu, ou o botão que o põe nela. Com ela passando o sorteio automático, isso já está no alto. */
  const naTvEste = (t, episodio, opcoes) => (passando()?.id === t.id ? null : naTv(t, episodio, opcoes));

  /**
   * Como a série que saiu entra no sorteio automático, com a TV começando por ela: {episodios}, {porque} ou, enquanto não se sabe,
   * {esperando}. Null é que ele está desligado.
   */
  function noSorteioAutomatico(t, episodio) {
    if (!noAutomatico()) return null;
    const mistura = aMistura();
    mistura.comecarPor(t, episodio);
    const como = mistura.comoFica(naLista(t) || t) || { esperando: true };
    if (como.episodios && !passando()) mistura.adiantar();
    return como;
  }

  /** O que acontece depois deste episódio, ou por que a TV não segue sozinha a partir dele. */
  function depoisDeste(como) {
    if (!como || como.esperando || passando()) return null;
    const porque = como.porque && `${como.porque[0].toLowerCase()}${como.porque.slice(1)}`;
    return h("p", { class: "na-ordem apoio" }, porque ? `Ela não entra no sorteio automático: ${porque} O Vamos assistir abre só ela.` : "Quando acabar, a TV segue sozinha com outra série.");
  }

  function porOVamos(el) {
    trocarFilhos(vamos, el ? [el] : []);
    vamos.hidden = !el;
  }

  /**
   * Os botões de ver o que saiu, no próximo episódio dela ou no `sorteado`, ao acaso. Com o ajudante, a escolha é só uma, Vamos assistir
   * ou Sortear outro (README.md, Decisões do Rafael), e abrir no celular fica entre os menores; sem ele, é o da TV que fica. O `como` é o
   * do noSorteioAutomatico.
   */
  function paraVerEste(t, melhor, caminho, { sorteado, como }) {
    const aoIr = como?.episodios && (() => comecarNaTv({ topico: filtro.topico, t, fila: aMistura().fila() }));
    const naTela = temAjudante() ? naTvEste(t, sorteado, { grande: true, aoIr }) : null;
    if (naTela && como?.esperando) naTela.disabled = true;
    porOVamos(naTela);
    const abrir = (classe, rotulo) => caminho && eloParaVer(t, melhor, { ...caminho, episodio: sorteado }, classe, rotulo, icone("abrir"));
    return naTela || passando()?.id === t.id ? [abrir("botao", "Abrir no celular")]
      : [abrir(melhor && bastaAbrir(t, melhor) ? "botao aceso" : "botao", `Abrir ${melhor?.nome}`), !temAjudante() && naTvEste(t, sorteado)];
  }

  /** O que se faz de todo título que sai: ele não volta logo, e a página dele no streaming vem para o Abrir ir direto. */
  function saiuEste(t) {
    sairam.add(t.id);
    guardarOsQueSairam(sairam);
    acharPaginasDeste(t);
    botao.hidden = false;
    botao.lastChild.textContent = "Sortear outro";
  }

  /** Mostra o episódio que saiu ao acaso. Nele não há ordem, nem a da saga, nem a da série, e a pessoa continua dela de onde parou. */
  function mostrarEpisodio() {
    const t = comPaginas(naLista(saiu[0]) || saiu[0]);
    const episodio = doAcaso.qual();
    const qual = sigla(t, episodio);
    const sobre = temporadaDe(t, episodio.temporada)?.[episodio.episodio - 1];
    const daSerie = ondeVerO(t);
    const melhor = doAcaso.ondeAbre(daSerie?.s) || daSerie;
    const caminho = melhor?.caminho || (melhor && caminhoNoServico(melhor, nomeLaFora(t)));
    const jaViu = quemViu(t)(episodio);
    const outro = () => {
      doAcaso.tirar(t);
      mostrarEpisodio();
    };
    saiuEste(t);
    arrumarOAutomatico(!jaViu);
    const como = jaViu ? null : noSorteioAutomatico(t, episodio);
    topo.escrever({ cima: "Hoje tem", nome: t.titulo, baixo: emLinha([qual, duracao(sobre?.minutos || t.duracao), melhor?.nome]) });
    if (jaViu) porOVamos(null);
    acoes.replaceChildren(...[
      ...(jaViu ? [] : paraVerEste(t, melhor, caminho, { sorteado: episodio, como })),
      !jaViu && viEste(t, episodio),
      paraSortear(t).some((e) => !mesmoEpisodio(e, episodio)) && h("button", { type: "button", class: "botao", onclick: outro }, icone("dado"), "Outro episódio dela"),
      !daLista() && botaoQuero(t),
      verAFicha(t),
    ].filter(Boolean));
    const { proximo, vistos } = andamento(t);
    const nome = sobre?.nome && `“${sobre.nome}”`;
    const oSorteado = episodio.solto
      ? `${nome ? `${nome}, sorteado` : "Sorteado"} fora da ordem.${comecou(t) && proximo ? ` Na série, você continua no ${sigla(t, proximo)}.` : ""}`
      : `${nome ? `${nome}, que é` : "É"} ${vistos ? "o próximo" : "o primeiro"} da série mesmo.`;
    const comoAbre = { pagina: `O Abrir leva à página da série: lá, escolha o ${qual}.`, busca: `O Abrir leva à busca: lá, escolha o ${qual}.`, inicio: `O nome vai copiado: é só colar na busca e escolher o ${qual}.` };
    const soASerie = !jaViu && !temAjudante() && doAcaso.semEndereco() && !procurandoPagina(t) && comoAbre[caminho?.como];
    aviso.replaceChildren(...[
      h("p", { class: "na-ordem" }, jaViu ? `Você já viu o ${qual}.` : oSorteado),
      depoisDeste(como),
      avisoDaSaida(t, melhor),
      avisoDoClaro(t, melhor),
      soASerie && h("p", { class: "na-ordem apoio" }, soASerie),
    ].filter(Boolean));
    doAcaso.procurar();
  }

  /** Mostra o indicado: o primeiro ainda por ver do que saiu. */
  function mostrarResultado() {
    const sorteado = naLista(saiu.at(-1)) || saiu.at(-1);
    const { antes: faltam, fora } = faltaAntes(sorteado);
    const lugarDe = (f) => saiu.findIndex(({ id }) => id === f.id);
    // Um que vem antes acabou de entrar na lista: ele ganha a caixinha dele, e a fita volta até ela.
    if (faltam.some((f) => lugarDe(f) < 0)) {
      saiu = [...faltam.map((f) => saiu[lugarDe(f)] || juntarAoConhecido(f)), saiu.at(-1)];
      montarFita(noSorteio().titulos);
      porNaMoldura(saiu.length - 1);
    }
    const antes = faltam.map((f) => ({ ...(naLista(f) || saiu[lugarDe(f)]), ate: f.ate }));
    const lugar = antes.length ? lugarDe(antes[0]) : saiu.length - 1;
    const t = comPaginas(antes[0] || sorteado);
    // Do que não está em lugar nenhum não há o que dizer: a pessoa não teria o que fazer com ele.
    const foraDaqui = fora.filter((f) => !f.semOnde && !semLugar(f));
    const paraPor = foraDaqui.find(soFaltaPor);
    if (lugar !== naMoldura) porNaMoldura(lugar, { ms: tempoDaVolta(lugar - naMoldura) });
    saiuEste(t);
    perguntarPor(saiu[lugar]);
    const melhor = ondeVerO(t);
    const caminho = melhor && caminhoNoServico(melhor, nomeLaFora(t));
    const { proximo, sobre } = episodioDe(t);
    arrumarOAutomatico(Boolean(proximo));
    const como = proximo ? noSorteioAutomatico(t) : null;
    // Com as temporadas à vista já se sabe que é série, e a linha cabe inteira no letreiro.
    const daObra = proximo && comecou(t) ? [sigla(t, proximo), duracao(sobre?.minutos || t.duracao)] : linhaCurta(t, { comTipo: !t.temporadas }).split(" · ");
    topo.escrever({ cima: antes.length ? "Antes, veja" : "Hoje tem", nome: t.titulo, baixo: emLinha([...daObra, melhor?.nome]) });
    acoes.replaceChildren(
      ...[
        ...paraVerEste(t, melhor, caminho, { como }),
        proximo && !(antes.length && !comecou(t)) && viEste(t, proximo),
        !daLista() && botaoQuero(t),
        // Quem já viu o que a lista ainda não sabe, ou não quer ver, diz aqui, e a fita anda para o seguinte.
        antes.length ? h("button", { type: "button", class: "botao", onclick: jaVi([t]) }, icone("olho"), t.ate ? `Já vi até o ${sigla(t, t.ate)}` : "Já vi este") : botaoJaVi(t),
        antes.length > 0 && h("button", { type: "button", class: "botao", onclick: () => pular(t) }, "Pular este"),
        antes.length > 1 && h("button", { type: "button", class: "botao", onclick: jaVi(antes) }, `Já vi os ${antes.length} de antes`),
        antes.length > 0 && h("button", { type: "button", class: "botao", onclick: () => verAssimMesmo(sorteado) }, "Ver o que saiu mesmo assim"),
        paraPor && botaoQuero(paraPor, { nome: `Pôr ${paraPor.titulo} na lista` }),
        verAFicha(t),
      ].filter(Boolean));
    const explicacao = porque(t, antes, sorteado);
    const soNaEntrada = !temAjudante() && caminho?.como === "inicio" && !procurandoPagina(t);
    aviso.replaceChildren(...[
      explicacao.length && h("p", { class: "na-ordem" }, explicacao),
      depoisDeste(como),
      foraDaqui.length && h("p", { class: "na-ordem apoio" }, semAlcance(foraDaqui)),
      avisoDaSaida(t, melhor),
      avisoDoClaro(t, melhor),
      soNaEntrada && h("p", { class: "na-ordem apoio" }, "O nome vai copiado: é só colar na busca."),
    ].filter(Boolean));
  }

  /** Põe na fita as caixinhas do que saiu, com as outras em volta, e guarda onde elas começam. */
  function montarFita(titulos) {
    naFita = "";
    const ultimo = saiu.length - 1;
    comeco = AO_LADO + Math.max(0, PASSAM - ultimo);
    correia.replaceChildren(...cartazesDaFita(titulos.length ? titulos : saiu, saiu, comeco, AO_LADO).map((t, i) => {
      // O que saiu também abre a ficha, no toque; no teclado, quem abre é o botão de baixo.
      const q = i >= comeco && i <= comeco + ultimo
        ? h("a", { class: "fita-item", href: `#t-${t.id}`, tabindex: "-1" }, caixinha(t))
        : h("span", { class: "fita-item" }, caixinha(t));
      q.querySelector("img")?.setAttribute("loading", "eager");
      return q;
    }));
  }

  /**
   * Põe as caixinhas na fita e corre até a sorteada. Se há algo por ver antes dela, a fita para ali e volta até ele.
   * `aindaVale` diz se a pessoa não começou de novo no meio do caminho.
   */
  async function correr(titulos, aindaVale) {
    const ultimo = saiu.length - 1;
    montarFita(titulos);
    fita.hidden = false;
    fita.classList.remove("parada");
    if (!semMovimento()) {
      topo.el.classList.add("correndo");
      levarAte(AO_LADO);
      await levarAte(comeco + ultimo, { ms: TEMPO_DA_FITA, ritmo: "cubic-bezier(.12,.6,.08,1)" });
      if (!aindaVale()) return;
      topo.el.classList.remove("correndo");
      if (ultimo) {
        porNaMoldura(ultimo);
        topo.escrever({ cima: "Saiu", nome: saiu[ultimo].titulo, baixo: ultimo > 1 ? `Mas ${ultimo} vêm antes` : "Mas tem um que vem antes" });
        await esperar(TEMPO_DE_LER);
        if (!aindaVale()) return;
      }
    }
    await porNaMoldura(0, { ms: ultimo && tempoDaVolta(ultimo) });
    navigator.vibrate?.(35);
  }

  /** Um punhado de títulos ao acaso do streaming, sem os que a pessoa já pôs na lista ou já viu. */
  async function doCatalogo() {
    const este = catalogo;
    await este.chegou;
    if (este.erro) throw este.erro;
    for (let i = 0; i < TENTATIVAS; i++) {
      const novos = (await este.aoAcaso({ sinal: este.parar.signal })).filter((t) => !naLista(t));
      if (novos.length) return novos.map(juntarAoConhecido);
    }
    throw new ErroDaFonte("nada");
  }

  /** Se dá mesmo para ver, nos streamings escolhidos, o que saiu deles. */
  const daParaVerLa = (t) => !t.onde || (serve(t) && !(soNoClaro(t, trilho.ids()) && sumiuDoClaro(t)));

  /**
   * O sorteado com o que ainda falta saber para valer: o que vem antes dele e, no do streaming, a ficha. O `sorteio` que está correndo
   * espera ainda umas `perguntas` ao Claro, e guarda de `reserva` um que só está lá e não dá para ver. Este dá a vez a outro sem esperar
   * o que vem antes dele, que é perguntado ao mesmo tempo que o Claro.
   */
  async function conhecer(t, sorteio) {
    if (!daLista()) {
      perguntados.add(t.id);
      let ficha = comPaginas({ ...t, ...(await estado.fonte.detalhar(t, { sinal: catalogo.parar.signal }).catch(() => null)) });
      const soLa = soNoClaro(ficha, trilho.ids());
      const comOrdem = aleatorio ? ficha : comSequencia(ficha);
      if (soLa && faltaPerguntarAoClaro(ficha) && sorteio.perguntas-- > 0) {
        topo.escrever({ nome: "Um instante", baixo: "Vendo se vem no plano do Claro" });
        ficha = await saberDoClaro(ficha);
      }
      const inteira = async () => juntarAoConhecido(await comOrdem);
      if (!soLa || daParaVerLa(ficha)) return inteira();
      sorteio.reserva ||= inteira();
      return ficha;
    }
    if (!aleatorio && faltaASequencia(t)) {
      topo.escrever({ nome: "Um instante", baixo: "Vendo o que vem antes dele" });
      await aprenderSequencias(t);
    }
    const daqui = estado.titulos.get(t.id) || t;
    if (noAutomatico()) {
      topo.escrever({ nome: "Um instante", baixo: "Vendo se ela abre na TV" });
      const resposta = await aMistura().perguntar(daqui);
      // A que não veio para esta não viria para as outras: melhor dizer o que houve.
      if (resposta.falhou) throw Object.assign(new ErroDaFonte("links"), resposta);
    }
    return daqui;
  }

  async function girar() {
    if (girando) return;
    const minha = ++vez;
    const aindaVale = () => minha === vez;
    const sorteio = { perguntas: PERGUNTAS_AO_CLARO, reserva: null };
    girando = botao.disabled = true;
    // Ela preferiu outro: o de antes, se ainda esperava a TV, não abre mais nela. O lugar do Vamos assistir fica, para nada pular.
    if (saiu[naMoldura]) desistirDaTv(saiu[naMoldura]);
    if (vamos.firstChild?.matches(".botao")) vamos.firstChild.disabled = true;
    else porOVamos(null);
    falha = null;
    perguntados.clear();
    acoes.replaceChildren();
    aviso.replaceChildren();
    // Quem estava lá embaixo, nos filtros, sobe até o letreiro, onde o nome vai aparecer.
    if (topo.el.getBoundingClientRect().top < 0) scrollTo({ top: 0, behavior: semMovimento() ? "auto" : "smooth" });
    try {
      if (!daLista()) topo.escrever({ nome: "Procurando", baixo: trilho.nome() });
      let titulos;
      let sorteado = null;
      for (let i = 0; !sorteado; i++) {
        if (i === TENTATIVAS) {
          if (!sorteio.reserva) throw new ErroDaFonte("nada");
          sorteado = await sorteio.reserva;
          if (!aindaVale()) return;
          break;
        }
        titulos = daLista() ? candidatos() : await doCatalogo();
        if (!aindaVale()) return;
        sorteado = await sortearConhecido(titulos, sairam, {
          quem: (t) => indicadoPor(t).id,
          conhecer: (t) => conhecer(t, sorteio),
          vale: (t) => (daLista() ? !noAutomatico() || aMistura().podeSair(t) : daParaVerLa(t)),
          tentativas: TENTATIVAS,
        });
        if (!aindaVale()) return;
      }
      saiu = [...faltaAntes(sorteado).antes, sorteado].map(juntarAoConhecido);
      if (aleatorio) doAcaso.tirar(saiu[0]);
      perguntarPor(saiu[0]);
      // Com a página achada enquanto a fita corre, o Abrir já aparece indo direto a ela.
      acharPaginasDeste(saiu[0]);
      topo.escrever({ nome: "Hoje tem...", baixo: "Procurando na prateleira" });
      await correr(titulos, aindaVale);
      if (!aindaVale()) return;
      girando = botao.disabled = false;
      desenhar();
    } catch (erro) {
      if (!aindaVale()) return;
      girando = botao.disabled = false;
      saiu = [];
      falha = recado("", erro.porque || (erro.motivo === "nada" ? "O que saiu com esses filtros já está na sua lista. Sorteie de novo ou mude os filtros." : explicar(erro)),
        ...(erro.nosAjustes ? [["Abrir os ajustes", "#ajustes"]] : []));
      desenhar();
    }
  }

  return {
    el,
    nome: "Sorteio",
    aoEntrar() {
      desenhar();
      if (girarAoEntrar && !botao.hidden) girar();
      girarAoEntrar = false;
    },
    aoMudar: desenhar,
    /** Só o que é do tópico, sem os filtros de antes nem o episódio aleatório: o sorteio começa sozinho quando a tela abrir. */
    sortearDe(topico) {
      deOnde = "lista";
      fontes.marcar(deOnde);
      chave.marcar((aleatorio = false));
      Object.assign(filtro, { topico, tipo: "", genero: "", anos: "", ate: "", lugares: "" });
      for (const seletor of [tipo, genero, ano, tempo, lugares]) seletor.escolher("");
      voltarAoComeco();
      girarAoEntrar = true;
    },
  };
}

