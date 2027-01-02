/**
 * A ficha de um título, com a caixinha dele na prateleira e os dados na beirada. Abre por cima da tela em que a pessoa
 * está, e o voltar do celular fecha, porque ela tem endereço próprio.
 */

import { ondeParou } from "./ajudante.js";
import { ateODia, duracao, h, hoje, icone, noDia, nomeDoTipo, normalizar, nota, plural, quando, quandoFoi, semPartir } from "./base.js";
import { IMAGENS, caixinha, larguraDoTexto } from "./capa.js";
import { coletanea, soOsFatos } from "./coletanea.js";
import { nomeLaFora } from "./em_portugues.js";
import { andamento, comecou, emDia } from "./episodios.js";
import { criarEpisodios } from "./ficha_episodios.js";
import { eDela, ondeAlugar, ondeDeGraca, ondeVer } from "./filtros.js";
import { acharPaginasDeste, comPaginas, comoVaiASinopse, completar, esquecerAQueda, estado, faltaASinopse, lista, mudou, naLista, novidadeDe, procurandoPagina, procurarSinopse, temSinopse, vendoOnde } from "./nucleo.js";
import { contando, depoisDaTv, naTv, oQueOferece } from "./na_tv.js";
import { criarOrdemDaFicha } from "./ordem_na_tela.js";
import {
  ateOnde, botaoJaVi, botaoQuero, botoesDoGosto, cartaoDoCatalogo, conhecidos, eloDeFora, eloParaVer, explicar, jaViu, lembrar, marcaDoServico, opcoesDeStreaming, prateleira,
} from "./pecas.js";
import { COMO_SE_OUVE, ateQuandoAqui, somAqui } from "./por_streaming.js";
import { ASSINA, buscaNoJustWatch, caminhoNoServico, dadosDoServico, exemploDaPagina, noServico } from "./servicos.js";
import { criarTopicosDaFicha } from "./topicos_na_tela.js";

const VALIDADE = 30 * 60 * 1000;
/** Quem para na ficha por este tempo está lendo, e não só passando por ela. */
const TEMPO_DE_PASSAR = 1500;
/** O que o Abrir faz quando ainda não se sabe qual é a página do título. */
const AONDE_ABRE = { busca: "abre na busca", inicio: "abre na tela inicial" };
/** A licença dos textos da Wikipédia. */
const LICENCA_DA_WIKIPEDIA = "https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br";
/** Quanto a palavra mais larga de um nome ocupa, em letras. A conta é a das maiúsculas das capas, que são mais largas que as da ficha. */
const maiorPalavra = (nome) => Math.max(1, ...nome.toUpperCase().split(/\s+/).map((palavra) => larguraDoTexto(palavra)));

export function criarFicha(raiz, { aoFechar }) {
  let id = null;
  let pedido = null;
  let relogio = null;
  let situacao = "";
  /** As fichas buscadas há pouco, com os parecidos, que não ficam guardados na lista. */
  const frescas = new Map();
  /** Até onde cada ficha estava rolada, para o voltar cair no mesmo lugar. */
  const rolagens = new Map();
  const episodios = criarEpisodios();
  const topicos = criarTopicosDaFicha();
  const ordem = criarOrdemDaFicha({ aoChegar: (deQuem) => deQuem === id && desenhar() });
  const parecidos = prateleira(cartaoDoCatalogo, { nome: "Parecidos", onde: "nos parecidos" });
  parecidos.el.classList.add("da-ficha", "parecidos");
  let desenhada = "";
  /** Se a pessoa abriu a sinopse inteira nesta ficha. */
  let lendo = false;
  /** Com a sinopse fechada, o Ler tudo só aparece quando ela passa das linhas que cabem. */
  const medida = new ResizeObserver(([{ target }]) => {
    if (!lendo) target.nextElementSibling.hidden = target.scrollHeight <= target.clientHeight + 1;
  });

  const doTitulo = () => {
    const daLista = estado.titulos.get(id);
    const conhecido = conhecidos.get(id);
    if (!daLista && !conhecido) return null;
    return comPaginas({ ...conhecido, ...frescas.get(id)?.ficha, ...daLista, id });
  };

  /** Acha a página do título nos streamings, para o Abrir. No Claude isso gasta do limite: fora da lista, só para quem parou na ficha. */
  function acharPagina() {
    clearTimeout(relogio);
    const meu = id;
    relogio = setTimeout(() => {
      const t = meu === id && doTitulo();
      if (t) acharPaginasDeste(t);
    }, estado.fonte?.automatica || estado.titulos.has(meu) ? 0 : TEMPO_DE_PASSAR);
  }

  /** Pede a ficha ao TMDB. Vem sempre antes do desenhar, para a tela já dizer que está conferindo. */
  async function carregar() {
    const { fonte } = estado;
    const meu = id;
    const jaVeio = frescas.get(meu);
    if (!fonte?.automatica || !/^(filme|serie)-\d+$/.test(meu) || situacao === "carregando" || (jaVeio && Date.now() - jaVeio.em < VALIDADE)) return;
    situacao = "carregando";
    pedido = new AbortController();
    try {
      const opcoes = { sinal: pedido.signal, comParecidos: true };
      const ficha = estado.titulos.has(meu) ? await completar(meu, opcoes) : await fonte.detalhar({ id: meu }, opcoes);
      frescas.set(meu, { ficha, em: Date.now() });
      lembrar(ficha);
      if (meu === id) situacao = "";
    } catch (erro) {
      if (meu !== id || erro.name === "AbortError") return;
      situacao = explicar(erro);
    }
    if (meu === id) desenhar();
  }

  /** Com a ficha na mão, já se sabe se o TMDB tem a sinopse em português. A que ele não tem é procurada, se ainda não foi. */
  function procurarASinopse(t) {
    if (!t || !frescas.has(t.id) || !faltaASinopse(t)) return;
    procurarSinopse(t).then((sinopseEmPortugues) => {
      if (!sinopseEmPortugues) return;
      // Na lista, ela já ficou guardada; o título de fora só existe aqui.
      lembrar({ id: t.id, sinopseEmPortugues });
      mudou();
    });
  }

  /** Dentro do Claude, a ficha inteira só vem quando a pessoa pede, porque cada pesquisa gasta do limite dela. */
  async function pedirAoClaude() {
    const meu = id;
    const t = doTitulo();
    situacao = "pesquisando";
    pedido = new AbortController();
    desenhar();
    try {
      const daLista = estado.titulos.has(meu);
      const ficha = daLista ? await completar(meu, { sinal: pedido.signal }) : await estado.fonte.detalhar(t, { sinal: pedido.signal });
      if (!daLista) lembrar({ ...ficha, id: meu });
      if (meu === id) situacao = "";
    } catch (erro) {
      if (meu !== id) return;
      situacao = explicar(erro);
    }
    if (meu === id) desenhar();
  }

  /**
   * Onde o título está, na ordem de quem quer ver: primeiro o que a pessoa assina ou é de graça, depois a assinatura que ela não tem, nem
   * que seja a de um canal dentro do streaming dela, e, por último, a loja. A que também passa o título por assinatura diz as duas coisas
   * numa linha só.
   */
  function lugaresEmOrdem(t) {
    const { meus } = estado.ajustes;
    const [streamings, lojas] = [ondeVer(t, meus), ondeAlugar(t)];
    const gratis = new Set(ondeDeGraca(t).map((s) => s.s));
    const oMesmo = (s) => (outro) => outro.s === s.s && outro.canal === s.canal;
    const noStreaming = (s) => {
      const naLoja = lojas.some(oMesmo(s));
      // Quem acendeu a Pluto TV não a assina: ela é de graça para todo mundo.
      const [vez, como] = gratis.has(s.s) ? [0, "De graça"] : eDela(s, meus) ? [0, ASSINA]
        : s.pede ? [1, naLoja ? `Com o canal ${s.pede} no plano, aluguel ou compra` : `Só com o canal ${s.pede} no plano`]
        : [1, naLoja ? "Por assinatura, aluguel ou compra" : "Por assinatura"];
      return { s, vez, texto: [como, s.canal && `canal dentro do ${s.canal}`].filter(Boolean).join(", "), som: COMO_SE_OUVE[somAqui(t, s)], sai: ateQuandoAqui(t, s) };
    };
    const soNaLoja = lojas.filter((s) => !streamings.some(oMesmo(s)));
    return [...streamings.map(noStreaming), ...soNaLoja.map((s) => ({ s, vez: 2, texto: "Para alugar ou comprar" }))].sort((a, b) => a.vez - b.vez);
  }

  /** A linha de um lugar. O Abrir do melhor jeito de ver `acende`, se cai na página do título. */
  function linhaDoServico(t, { s, texto, som, sai }, acende) {
    const dados = dadosDoServico(s.s, s.nome);
    const caminho = caminhoNoServico(s, nomeLaFora(t));
    const direto = caminho?.como === "pagina";
    const aonde = !direto && procurandoPagina(t) && exemploDaPagina(s) ? "achando a página…" : AONDE_ABRE[caminho?.como];
    return h("li", null, marcaDoServico(s),
      h("span", { class: "onde-texto" }, h("strong", null, dados.nome), h("span", { class: "apoio" }, [texto, som].filter(Boolean).join(" · "), aonde && " · ", aonde && h("span", null, aonde)),
        sai && h("span", { class: "sai" }, `Fica ${ateODia(sai)}`)),
      caminho && eloParaVer(t, s, caminho, direto && acende ? "botao aceso" : "botao", "Abrir", h("span", { class: "so-leitor" }, ` ${t.titulo} em ${dados.nome}`)));
  }

  /** O que dizer embaixo destes lugares quando o Abrir de um deles deixa para a pessoa colar o nome. */
  function seTemDeColar(t, lugares) {
    const caminhos = procurandoPagina(t) ? [] : lugares.map(({ s }) => caminhoNoServico(s, nomeLaFora(t)));
    if (caminhos.some((c) => c?.como === "inicio")) return "Onde abre na tela inicial, o nome vai copiado: é só colar na busca.";
    return caminhos.some((c) => c?.colar) ? "O nome também vai copiado: se a busca do Claro tv+ abrir vazia, é só colar." : "";
  }

  /** O que dizer de um título que não está em lugar nenhum, ou que ainda não se sabe onde está. */
  function semLugarNenhum(t) {
    // Sem nada no TMDB, a API dos links ainda pode saber onde está.
    if (t.onde && procurandoPagina(t)) return h("p", { class: "apoio" }, "Vendo se está em algum lugar…");
    if (t.onde) return h("p", null, t.estreia > hoje() ? `Ainda não estreou: sai ${noDia(t.estreia)}.` : "Não está em nenhum streaming do Brasil agora.");
    if (situacao === "carregando") return h("p", { class: "apoio" }, "Conferindo os streamings…");
    return h("p", { class: "apoio" }, vendoOnde(t) ? "Vendo onde está…" : "Ainda não sei onde está.");
  }

  /**
   * O que a pessoa tem vem primeiro e em destaque, com o botão de ver na TV logo embaixo; o que está fora da assinatura dela, depois, menor
   * e apagado (README.md, Decisões do Rafael). Quem ainda não disse o que assina vê todos do mesmo jeito.
   */
  function ondeAssistir(t) {
    const lugares = lugaresEmOrdem(t);
    const separa = estado.ajustes.meus.length > 0;
    const tem = separa ? lugares.filter(({ vez }) => !vez) : lugares;
    const deFora = lugares.filter((lugar) => !tem.includes(lugar));
    const [aqui, la] = [tem, deFora].map((quais) => seTemDeColar(t, quais));
    const dizer = (frase) => frase && h("p", { class: "apoio" }, frase);
    const oQueTem = tem.length > 0 && [h("ul", { class: separa ? "onde tem" : "onde" }, tem.map((lugar) => linhaDoServico(t, lugar, lugar.vez === tem[0].vez))), dizer(aqui)];
    const osOutros = deFora.length > 0 && [
      // As páginas que ainda vêm podem trazer um lugar de graça.
      !oQueTem && !procurandoPagina(t) && h("p", null, "Não dá para ver com o que você assina hoje."),
      h("h3", null, "Fora da sua assinatura"),
      h("ul", { class: "onde de-fora" }, deFora.map((lugar) => linhaDoServico(t, lugar))),
      la !== aqui && dizer(la),
    ];
    const tv = naTv(t);
    const parou = t.tipo === "filme" && ondeParou(t);
    const paraATv = [parou && h("p", null, `${ateOnde(parou)}.`), tv, tv?.matches(".botao") && h("p", { class: "apoio" }, depoisDaTv())];
    const partes = [h("h2", null, "Onde assistir"), ...(oQueTem ? [oQueTem, paraATv, osOutros] : [osOutros || semLugarNenhum(t), paraATv]).flat()];

    if (t.id.startsWith("manual-") && estado.titulos.has(t.id)) partes.push(escolherOnde(t));
    const elos = [];
    if (t.onde?.link) elos.push(eloDeFora(t.onde.link, "elo", t.tmdb ? "Ver os links diretos" : "Ver de onde veio a informação"));
    if (!t.tmdb) elos.push(eloDeFora(buscaNoJustWatch(t.titulo), "elo", "Procurar no JustWatch"));
    if (elos.length) partes.push(h("p", { class: "elos" }, elos));
    if (t.onde?.pelaEstreia) partes.push(h("p", { class: "apoio" }, t.tipo === "serie"
      ? "Estreou há pouco, e o JustWatch ainda não diz onde ela está no Brasil. Este é o streaming da emissora."
      : "O JustWatch ainda não diz em que streaming do Brasil ele está. Este é o anunciado no lançamento."));
    else if (t.ondeEm) partes.push(h("p", { class: "apoio menor" }, t.tmdb ? `Conferido ${quandoFoi(t.ondeEm)}, com dados do JustWatch${t.deGraca?.length || t.naAssinatura?.length ? " e do Movie of the Night" : ""}.` : `Pesquisado pelo Claude ${quandoFoi(t.ondeEm)}. Pode ter mudado.`));
    return h("section", null, partes.filter(Boolean));
  }

  /** O título cadastrado à mão não tem quem confira: a própria pessoa diz onde ele está. */
  function escolherOnde(t) {
    const agora = t.onde?.assinatura?.[0]?.s || "";
    const campo = h("select", { id: "ficha-onde", onchange: () => {
      const servico = campo.value && dadosDoServico(campo.value);
      editar(t.id, { onde: servico ? { assinatura: [{ s: servico.id, nome: servico.nome }] } : null });
    } }, opcoesDeStreaming(agora));
    return h("div", { class: "formulario" }, h("label", { for: "ficha-onde" }, "Onde está"), campo);
  }

  function pedidoAoClaude(t) {
    if (!estado.noClaude || !estado.fonte) return null;
    if (situacao === "pesquisando") {
      return h("section", { role: "status" }, h("p", { class: "apoio pesquisando" }, "O Claude está pesquisando na internet. Pode levar um minuto."), h("button", { type: "button", class: "botao", onclick: () => pedido?.abort() }, "Parar"));
    }
    return h("section", null, h("button", { type: "button", class: "botao largo", onclick: pedirAoClaude }, icone("girar"), t.completo ? "Conferir de novo com o Claude" : "Completar a ficha com o Claude"));
  }

  function creditos(t) {
    const linha = (rotulo, nomes) => nomes?.length && [h("span", null, rotulo), " ", nomes.join("  "), "  "];
    const conteudo = [linha(t.tipo === "serie" ? "criação" : "direção", t.direcao), linha("com", t.elenco)].filter(Boolean);
    return conteudo.length ? h("p", { class: "creditos" }, conteudo) : null;
  }

  /** O gênero e, na série, quantos episódios e de quanto tempo: "Drama · Crime · 62 episódios de 49 min". */
  function sobreOTitulo(t) {
    const cadaUm = t.tipo === "serie" && t.duracao ? `${t.duracao} min` : "";
    const episodios = t.episodios ? plural(t.episodios, "episódio", "episódios") + (cadaUm && ` de ${cadaUm}`) : cadaUm && `${cadaUm} por episódio`;
    return [...(t.generos || []), episodios].filter(Boolean).join(" · ");
  }

  /**
   * A sinopse em português: a do TMDB ou a escrita para o app, a que saiu da Wikipédia, com o crédito e a licença dela, ou, no DVD que só
   * junta episódios, o que ele é. Sem nenhuma, uma frase com o que se sabe do título: nada aparece em outra língua. Ela fica no alto da
   * ficha, com o começo à vista e o Ler tudo para o resto (README.md, Decisões do Rafael).
   */
  function aSinopse(t) {
    const sobre = sobreOTitulo(t);
    const doTmdb = temSinopse(t) && t.sinopse;
    const achada = !doTmdb && t.sinopseEmPortugues;
    const oQueE = !doTmdb && !achada && coletanea(t, lista());
    // A procura só começa com a ficha na mão, mas quem lê sabe dela desde o começo.
    const vaiProcurar = situacao === "carregando" && faltaASinopse({ ...t, completo: true });
    const procurando = !doTmdb && !achada && !oQueE && (vaiProcurar || comoVaiASinopse(t) === "procurando");
    const historia = doTmdb || achada?.texto || oQueE;
    const fatos = !historia && !procurando && soOsFatos(t);
    if (!historia && !fatos && !procurando && !sobre) return null;
    return h("section", { class: "do-que-trata" },
      h("h2", { class: "so-leitor" }, historia || procurando ? "Sinopse" : "Sobre"),
      sobre && h("p", { class: "apoio" }, sobre),
      (historia || fatos) && oTexto(historia || fatos),
      procurando && h("p", { class: "apoio", role: "status" }, "Procurando a sinopse em português…"),
      fatos && h("p", { class: "apoio menor" }, "Ainda não achei a história em português."),
      achada && h("p", { class: "apoio menor" }, "Resumo de IA, a partir da ", eloDeFora(achada.artigo, "elo", "Wikipédia"), ", ", eloDeFora(LICENCA_DA_WIKIPEDIA, "elo", "CC BY-SA"), "."));
  }

  function oTexto(texto) {
    const paragrafo = h("p", { class: "sinopse" }, texto);
    // Ele só aparece depois de se medir que o texto não coube.
    const botao = h("button", { type: "button", class: "ler-tudo", hidden: !lendo, onclick: () => {
      lendo = !lendo;
      arrumar();
    } });
    function arrumar() {
      paragrafo.classList.toggle("inteira", lendo);
      botao.textContent = lendo ? "Ler menos" : "Ler tudo";
      botao.setAttribute("aria-expanded", String(lendo));
    }
    arrumar();
    medida.disconnect();
    medida.observe(paragrafo);
    return [paragrafo, botao];
  }

  /** O trailer ou, de quem o TMDB não diz qual é, a busca por ele: o botão já diz qual dos dois vai abrir. */
  function oTrailer(t) {
    const href = t.trailer ? `https://www.youtube.com/watch?v=${t.trailer}` : `https://www.youtube.com/results?search_query=${encodeURIComponent(`${nomeLaFora(t)} ${t.ano || ""} trailer`)}`;
    return eloDeFora(href, "o-trailer", h("span", null, icone("tocar"), t.trailer ? "Trailer" : "Buscar trailer"));
  }

  /** Do que ela já viu, nem que seja uma parte da série: se gostou. */
  function oGosto(t) {
    const item = naLista(t);
    return (jaViu(item) || (item && comecou(item))) && botoesDoGosto(item);
  }

  function corpo(t) {
    const chegou = novidadeDe(t);
    const outroNome = t.original && normalizar(t.original) !== normalizar(t.titulo) ? t.original : "";
    const tamanho = t.tipo === "serie" ? t.temporadas && plural(t.temporadas, "temporada", "temporadas") : duracao(t.duracao);
    return [
      h("div", { class: "ficha-fundo" }, t.fundo && h("img", { src: `${IMAGENS}w780${t.fundo}`, alt: "", crossorigin: "anonymous", onerror: (evento) => evento.target.remove() })),
      h("header", { class: "ficha-cabeca" },
        caixinha(t),
        h("div", { class: "ficha-nome" },
          oTrailer(t),
          h("h1", { id: "ficha-nome", estilo: { "--cabe": `${(100 / maiorPalavra(t.titulo)).toFixed(1)}cqi` } }, t.titulo),
          outroNome && h("p", { class: "apoio" }, outroNome),
          t.nota && h("p", { class: "ficha-nota" }, h("strong", null, nota(t.nota)), ` no ${t.tmdb ? "TMDB" : "IMDb"}`)),
        h("p", { class: "ficha-beirada" },
          [nomeDoTipo(t), t.ano, tamanho].filter(Boolean).map((dado) => h("span", { class: "dado" }, String(dado))),
          t.classificacao && h("span", { class: "classificacao", dados: { idade: t.classificacao }, "aria-label": t.classificacao === "L" ? "Livre" : `${t.classificacao} anos` }, t.classificacao))),
      aSinopse(t),
      h("div", { class: "ficha-acoes" }, botaoQuero(t, { destaque: true }), botaoJaVi(t), oGosto(t)),
      topicos.el,
      chegou && h("p", { class: "novidades" }, `Chegou ${noServico(chegou.s, ondeVer(t).find((s) => s.s === chegou.s)?.nome)} em ${quando(chegou.em)}.`),
      situacao && !["carregando", "pesquisando"].includes(situacao) && h("p", { class: "apoio", role: "status" }, situacao),
      ondeAssistir(t),
      episodios.el,
      ...ordem.els,
      pedidoAoClaude(t),
      creditos(t),
      parecidos.el,
    ];
  }

  function desenhar() {
    if (id === null) return;
    const t = doTitulo();
    procurarASinopse(t);
    desenharCorpo(t);
    // Os episódios, os tópicos e as prateleiras se acertam sozinhos: marcar um não pode fazer a ficha inteira piscar.
    episodios.mostrar(t);
    topicos.mostrar(t);
    ordem.mostrar(t, frescas.has(id));
    const osParecidos = frescas.get(id)?.ficha.parecidos || [];
    parecidos.el.hidden = !osParecidos.length;
    parecidos.mostrar(osParecidos);
  }

  function desenharCorpo(t) {
    const { vistos, soltos, vistoEm, topicos: _, foraDeOrdem, sequencia, ...resto } = t || {};
    // Redesenha só quando algo desta ficha mudou: a pessoa pode estar no meio da leitura.
    const agora = JSON.stringify([resto, naLista(t || { id })?.estado, Boolean(t) && comecou(t) && Boolean(andamento(t).proximo), Boolean(t) && emDia(t), situacao, Boolean(t) && procurandoPagina(t), Boolean(t) && vendoOnde(t), Boolean(estado.fonte), estado.ajustes.meus, frescas.has(id), t && oQueOferece(t), t?.tipo === "filme" && ondeParou(t), depoisDaTv(), Boolean(t) && comoVaiASinopse(t), Boolean(t) && coletanea(t, lista())]);
    if (agora === desenhada) {
      // O tempo que o ajudante conta anda sozinho, sem mexer no resto da ficha.
      const frase = raiz.querySelector(".contando p");
      const dizeres = frase && semPartir(contando(t));
      if (frase && frase.textContent !== dizeres) frase.textContent = dizeres;
      return;
    }
    const mesma = desenhada && raiz.dataset.id === id;
    const rolado = raiz.scrollTop;
    const fileiras = [...raiz.querySelectorAll(".trilho")].map((fileira) => [fileira, fileira.scrollLeft]);
    const foco = document.activeElement;
    desenhada = agora;
    raiz.dataset.id = id;
    const voltar = h("button", { type: "button", class: "botao-icone ficha-voltar", "aria-label": "Voltar", onclick: aoFechar }, icone("voltar"));
    const vazia = h("p", { class: "recado" }, situacao && situacao !== "carregando" ? situacao : estado.fonte?.automatica || estado.procurandoFonte || !estado.pronto ? "Abrindo…" : "Não achei esse título.");
    raiz.replaceChildren(voltar, h("div", { class: "ficha-corpo" }, (t ? corpo(t) : [vazia]).filter(Boolean)));
    if (mesma) raiz.scrollTop = rolado;
    // Eles mudam de lugar junto com a ficha: seguem rolados até onde estavam, e quem estava num deles segue nele.
    for (const [fileira, ate] of fileiras) fileira.scrollLeft = ate;
    if ([episodios.el, topicos.el, ...ordem.els, parecidos.el].some((el) => el.contains(foco))) foco.focus({ preventScroll: true });
    acharPagina();
  }

  return {
    aberta: () => id !== null,
    abrir(novo) {
      if (novo === id) return;
      if (id) rolagens.set(id, raiz.scrollTop);
      pedido?.abort();
      id = novo;
      // A sinopse que não veio por falta de internet é procurada de novo.
      esquecerAQueda(id);
      situacao = "";
      desenhada = "";
      lendo = false;
      raiz.hidden = false;
      carregar();
      desenhar();
      raiz.scrollTop = rolagens.get(id) || 0;
      raiz.focus({ preventScroll: true });
    },
    fechar() {
      if (id === null) return;
      pedido?.abort();
      clearTimeout(relogio);
      id = null;
      rolagens.clear();
      raiz.hidden = true;
      raiz.replaceChildren();
      topicos.mostrar(null);
    },
    aoMudar() {
      if (id === null) return;
      carregar();
      desenhar();
    },
  };
}
