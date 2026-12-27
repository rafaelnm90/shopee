/**
 * A ficha de um título, com a caixinha dele na prateleira e os dados na beirada. Abre por cima da tela em que a pessoa
 * está, e o voltar do celular fecha, porque ela tem endereço próprio.
 */

import { duracao, h, hoje, icone, noDia, nomeDoTipo, normalizar, nota, plural, quando, quandoFoi } from "./base.js";
import { IMAGENS, caixinha, larguraDoTexto } from "./capa.js";
import { andamento, comecou, emDia } from "./episodios.js";
import { criarEpisodios } from "./ficha_episodios.js";
import { ondeAlugar, ondeDeGraca, ondeVer } from "./filtros.js";
import { acharPaginas, comPaginas, completar, editar, estado, naLista, novidadeDe, procurandoPagina, vendoOnde } from "./nucleo.js";
import { contando, depoisDaTv, duvidaDe, naTv } from "./na_tv.js";
import { criarOrdemDaFicha } from "./ordem_na_tela.js";
import { botaoJaVi, botaoQuero, cartaoDoCatalogo, conhecidos, eloDeFora, eloParaVer, explicar, lembrar, marcaDoServico, prateleira } from "./pecas.js";
import { SERVICOS, buscaNoJustWatch, caminhoNoServico, dadosDoServico, exemploDaPagina, noServico } from "./servicos.js";
import { criarTopicosDaFicha } from "./topicos_na_tela.js";

const VALIDADE = 30 * 60 * 1000;
/** Quem para na ficha por este tempo está lendo, e não só passando por ela. */
const TEMPO_DE_PASSAR = 1500;
/** O que o Abrir faz quando ainda não se sabe qual é a página do título. */
const AONDE_ABRE = { busca: "abre na busca", inicio: "abre na tela inicial" };
/** Quanto a sinopse em português pode demorar, e a licença dos textos da Wikipédia. */
const ESPERA_DA_SINOPSE = 40_000;
const LICENCA_DA_WIKIPEDIA = "https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br";
/** Quanto a palavra mais larga de um nome ocupa, em letras. A conta é a das maiúsculas das capas, que são mais largas que as da ficha. */
const maiorPalavra = (nome) => Math.max(1, ...nome.toUpperCase().split(/\s+/).map((palavra) => larguraDoTexto(palavra)));
/** Se o TMDB já tem a sinopse em português, que é a melhor de todas. */
const temSinopse = (t) => Boolean(t.sinopse && !t.sinopseEmIngles);

export function criarFicha(raiz, { aoFechar }) {
  let id = null;
  let pedido = null;
  let relogio = null;
  let situacao = "";
  /** As fichas buscadas há pouco, com os parecidos, que não ficam guardados na lista. */
  const frescas = new Map();
  /** Até onde cada ficha estava rolada, para o voltar cair no mesmo lugar. */
  const rolagens = new Map();
  /** Dos títulos sem sinopse em português, como vai a procura de uma: "procurando", "falhou" ou "acabou". */
  const sinopses = new Map();
  const episodios = criarEpisodios();
  const topicos = criarTopicosDaFicha();
  const ordem = criarOrdemDaFicha({ aoChegar: (deQuem) => deQuem === id && desenhar() });
  const parecidos = prateleira(cartaoDoCatalogo, { nome: "Parecidos", onde: "nos parecidos" });
  parecidos.el.classList.add("da-ficha", "parecidos");
  let desenhada = "";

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
      if (t) acharPaginas([t]);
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
      const ficha = estado.titulos.has(meu) ? await completar(meu, { sinal: pedido.signal }) : await fonte.detalhar({ id: meu }, { sinal: pedido.signal });
      frescas.set(meu, { ficha, em: Date.now() });
      lembrar(ficha);
      if (meu === id) situacao = "";
    } catch (erro) {
      if (meu !== id || erro.name === "AbortError") return;
      situacao = explicar(erro);
    }
    if (meu === id) desenhar();
  }

  /** O TMDB só tem a sinopse em inglês, ou nenhuma: o app procura uma em português, uma vez por abertura dele. */
  async function procurarSinopse(t) {
    const { fonte } = estado;
    if (!fonte?.sinopse || !t || !frescas.has(t.id) || temSinopse(t) || t.sinopseEmPortugues || sinopses.has(t.id)) return;
    sinopses.set(t.id, "procurando");
    try {
      const sinopseEmPortugues = await fonte.sinopse(t, { sinal: AbortSignal.timeout(ESPERA_DA_SINOPSE) });
      sinopses.set(t.id, "acabou");
      if (sinopseEmPortugues) {
        lembrar({ id: t.id, sinopseEmPortugues });
        if (estado.titulos.has(t.id)) editar(t.id, { sinopseEmPortugues });
      }
    } catch {
      sinopses.set(t.id, "falhou");
    }
    if (t.id === id) desenhar();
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

  function linhaDoServico(t, s, texto) {
    const dados = dadosDoServico(s.s, s.nome);
    const caminho = caminhoNoServico(s, t.titulo);
    const direto = caminho?.como === "pagina";
    const achando = !direto && procurandoPagina(t) && exemploDaPagina(s);
    return h("li", null, marcaDoServico(s),
      h("span", { class: "onde-texto" }, h("strong", null, dados.nome), h("span", { class: "apoio" }, [texto, achando ? "achando a página…" : AONDE_ABRE[caminho?.como]].filter(Boolean).join(" · "))),
      caminho && eloParaVer(t, s, caminho, direto ? "botao aceso" : "botao", "Abrir", h("span", { class: "so-leitor" }, ` ${t.titulo} em ${dados.nome}`)));
  }

  function ondeAssistir(t) {
    const { meus } = estado.ajustes;
    const partes = [h("h2", null, "Onde assistir")];
    const lista = ondeVer(t, meus);
    const pagos = ondeAlugar(t);
    if (lista.length) {
      const gratis = new Set(ondeDeGraca(t).map((s) => s.s));
      partes.push(h("ul", { class: "onde" }, lista.map((s) => linhaDoServico(t, s, [
        // Quem acendeu a Pluto TV não a assina: ela é de graça para todo mundo.
        gratis.has(s.s) ? "De graça" : meus.includes(s.s) ? "Você assina" : "Por assinatura",
        s.canal && `canal dentro do ${s.canal}`,
      ].filter(Boolean).join(", ")))));
    } else if (pagos.length) partes.push(h("ul", { class: "onde" }, pagos.map((s) => linhaDoServico(t, s, "Para alugar ou comprar"))));
    // Sem nada no TMDB, a API dos links ainda pode saber onde está.
    else if (t.onde && procurandoPagina(t)) partes.push(h("p", { class: "apoio" }, "Vendo se está em algum lugar…"));
    else if (t.onde) partes.push(h("p", null, t.estreia > hoje() ? `Ainda não estreou: sai ${noDia(t.estreia)}.` : "Não está em nenhum streaming do Brasil agora."));
    else if (situacao === "carregando") partes.push(h("p", { class: "apoio" }, "Conferindo os streamings…"));
    else partes.push(h("p", { class: "apoio" }, vendoOnde(t) ? "Vendo onde está…" : "Ainda não sei onde está."));
    if (!procurandoPagina(t) && (lista.length ? lista : pagos).some((s) => caminhoNoServico(s, t.titulo)?.como === "inicio"))
      partes.push(h("p", { class: "apoio" }, "Onde abre na tela inicial, o nome vai copiado: é só colar na busca."));
    if (lista.length && pagos.length) partes.push(h("p", { class: "apoio" }, `Para alugar ou comprar: ${pagos.map((s) => s.nome).join(", ")}.`));
    const tv = naTv(t);
    partes.push(tv, tv?.matches(".botao") && h("p", { class: "apoio" }, depoisDaTv()));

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
    } }, h("option", { value: "" }, "Não sei"), SERVICOS.map((s) => h("option", { value: s.id, selected: s.id === agora }, s.nome)));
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

  /** A sinopse em português; enquanto não há uma, a inglesa. A que sai da Wikipédia leva o crédito e a licença dela. */
  function aSinopse(t) {
    const sobre = sobreOTitulo(t);
    const achada = !temSinopse(t) && t.sinopseEmPortugues;
    // A procura só começa com a ficha na mão, mas quem lê sabe dela desde o começo.
    const vaiProcurar = Boolean(estado.fonte?.sinopse) && situacao === "carregando" && !sinopses.has(t.id);
    const procurando = !temSinopse(t) && !achada && (vaiProcurar || sinopses.get(t.id) === "procurando");
    if (!t.sinopse && !achada && !procurando && !sobre) return null;
    return h("section", null,
      h("h2", null, "Sinopse"),
      achada ? h("p", { class: "sinopse" }, achada.texto)
        : t.sinopse ? h("p", { class: "sinopse", lang: t.sinopseEmIngles ? "en" : null }, t.sinopse)
          : !procurando && h("p", { class: "sinopse" }, "Sem sinopse."),
      achada ? h("p", { class: "apoio menor" }, "Resumo feito por IA a partir da ", eloDeFora(achada.artigo, "elo", "Wikipédia"), ", com a licença ", eloDeFora(LICENCA_DA_WIKIPEDIA, "elo", "CC BY-SA"), ".")
        : procurando ? h("p", { class: "apoio menor", role: "status" }, "Procurando a sinopse em português…")
          : t.sinopseEmIngles && h("p", { class: "apoio menor" }, "Ainda sem sinopse em português."),
      sobre && h("p", { class: "apoio" }, sobre));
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
          h("h1", { id: "ficha-nome", estilo: { "--cabe": `${(100 / maiorPalavra(t.titulo)).toFixed(1)}cqi` } }, t.titulo),
          outroNome && h("p", { class: "apoio" }, outroNome),
          t.nota && h("p", { class: "ficha-nota" }, h("strong", null, nota(t.nota)), ` no ${t.tmdb ? "TMDB" : "IMDb"}`)),
        h("p", { class: "ficha-beirada" },
          [nomeDoTipo(t), t.ano, tamanho].filter(Boolean).map((dado) => h("span", { class: "dado" }, String(dado))),
          t.classificacao && h("span", { class: "classificacao", dados: { idade: t.classificacao }, "aria-label": t.classificacao === "L" ? "Livre" : `${t.classificacao} anos` }, t.classificacao))),
      h("div", { class: "ficha-acoes" }, botaoQuero(t, { destaque: true }), botaoJaVi(t)),
      topicos.el,
      chegou && h("p", { class: "novidades" }, `Chegou ${noServico(chegou.s, ondeVer(t).find((s) => s.s === chegou.s)?.nome)} em ${quando(chegou.em)}.`),
      situacao && !["carregando", "pesquisando"].includes(situacao) && h("p", { class: "apoio", role: "status" }, situacao),
      ondeAssistir(t),
      episodios.el,
      ...ordem.els,
      pedidoAoClaude(t),
      aSinopse(t),
      h("section", null, eloDeFora(t.trailer ? `https://www.youtube.com/watch?v=${t.trailer}` : `https://www.youtube.com/results?search_query=${encodeURIComponent(`${t.titulo} ${t.ano || ""} trailer`)}`, "botao largo", icone("trailer"), t.trailer ? "Ver o trailer" : "Procurar o trailer")),
      creditos(t),
      parecidos.el,
    ];
  }

  function desenhar() {
    if (id === null) return;
    const t = doTitulo();
    procurarSinopse(t);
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
    const agora = JSON.stringify([resto, naLista(t || { id })?.estado, Boolean(t) && comecou(t) && Boolean(andamento(t).proximo), Boolean(t) && emDia(t), situacao, Boolean(t) && procurandoPagina(t), Boolean(t) && vendoOnde(t), Boolean(estado.fonte), estado.ajustes.meus, frescas.has(id), Boolean(t && contando(t)), t && duvidaDe(t), depoisDaTv(), sinopses.get(id)]);
    if (agora === desenhada) {
      // O tempo que o ajudante conta anda sozinho, sem mexer no resto da ficha.
      const frase = raiz.querySelector(".contando p");
      if (frase && frase.textContent !== contando(t)) frase.textContent = contando(t);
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
      if (sinopses.get(id) === "falhou") sinopses.delete(id);
      situacao = "";
      desenhada = "";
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
    },
    aoMudar() {
      if (id === null) return;
      carregar();
      desenhar();
    },
  };
}
