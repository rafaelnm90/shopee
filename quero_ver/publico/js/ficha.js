/**
 * A ficha de um título, com a caixinha dele na prateleira e os dados na beirada. Abre por cima da tela em que a pessoa
 * está, e o voltar do celular fecha, porque ela tem endereço próprio.
 */

import { avisar, duracao, h, icone, nomeDoTipo, normalizar, nota, plural, quando } from "./base.js";
import { IMAGENS, caixinha } from "./capa.js";
import { ondeAlugar, ondeVer } from "./filtros.js";
import { acharPaginas, adicionar, comPaginas, completar, editar, estado, marcarVisto, naLista, novidadeDe, procurandoPagina, remover, vendoOnde } from "./nucleo.js";
import { cartaoDoCatalogo, conhecidos, eloDeFora, explicar, lembrar, prateleira } from "./pecas.js";
import { SERVICOS, buscaNoJustWatch, caminhoNoServico, dadosDoServico, exemploDaPagina } from "./servicos.js";

const VALIDADE = 30 * 60 * 1000;
/** Quem para na ficha por este tempo está lendo, e não só passando por ela. */
const TEMPO_DE_PASSAR = 1500;
/** O que o Abrir faz quando ainda não se sabe qual é a página do título. */
const AONDE_ABRE = { busca: "abre na busca", inicio: "abre na tela inicial", fora: "abre no JustWatch" };

export function criarFicha(raiz, { aoFechar }) {
  let id = null;
  let pedido = null;
  let relogio = null;
  let situacao = "";
  /** As fichas buscadas há pouco, com os parecidos, que não ficam guardados na lista. */
  const frescas = new Map();
  /** Até onde cada ficha estava rolada, para o voltar cair no mesmo lugar. */
  const rolagens = new Map();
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

  function botoesDaLista(t) {
    const item = naLista(t);
    const quer = item?.estado === "quero";
    const viu = item?.estado === "visto";
    const aoQuerer = () => {
      if (quer) avisar(`${t.titulo} saiu da lista.`, ["Desfazer", remover(item.id)]);
      else avisar(viu ? `${t.titulo} voltou para a lista.` : `${t.titulo} entrou na lista.`, ["Desfazer", adicionar(doTitulo())]);
    };
    const aoVer = () => {
      if (viu) avisar(`${t.titulo} voltou para a lista.`, ["Desfazer", adicionar(item)]);
      else avisar(`${t.titulo} foi para Já vi.`, ["Desfazer", marcarVisto(doTitulo())]);
    };
    return h("div", { class: "ficha-acoes" },
      h("button", { type: "button", class: quer ? "botao aceso" : viu ? "botao" : "botao forte", "aria-pressed": String(quer), onclick: aoQuerer }, icone(quer ? "feito" : "mais"), quer ? "Na lista" : viu ? "Ver de novo" : "Quero ver"),
      h("button", { type: "button", class: viu ? "botao aceso" : "botao", "aria-pressed": String(viu), onclick: aoVer }, icone(viu ? "feito" : "olho"), "Já vi"));
  }

  function linhaDoServico(t, s, texto) {
    const dados = dadosDoServico(s.s, s.nome);
    const letra = h("span", { class: "marca", "aria-hidden": "true", estilo: { "--cor": dados.cor, "--tinta": dados.tinta } }, dados.nome[0].toUpperCase());
    const marca = s.logo ? h("img", { class: "marca", src: `${IMAGENS}w92${s.logo}`, alt: "", loading: "lazy", crossorigin: "anonymous", onerror: () => marca.replaceWith(letra) }) : letra;
    const { href, como } = caminhoNoServico(s, t.titulo);
    const achando = como !== "pagina" && procurandoPagina(t) && exemploDaPagina(s);
    return h("li", null, marca,
      h("span", { class: "onde-texto" }, h("strong", null, dados.nome), h("span", { class: "apoio" }, [texto, achando ? "achando a página…" : AONDE_ABRE[como]].filter(Boolean).join(" · "))),
      eloDeFora(href, como === "pagina" ? "botao aceso" : "botao", "Abrir", h("span", { class: "so-leitor" }, ` ${t.titulo} em ${dados.nome}`)));
  }

  function ondeAssistir(t) {
    const { meus } = estado.ajustes;
    const partes = [h("h2", null, "Onde assistir")];
    const lista = ondeVer(t, meus);
    const pagos = ondeAlugar(t);
    if (lista.length) {
      const gratis = new Set((t.onde.gratis || []).map((s) => s.s));
      partes.push(h("ul", { class: "onde" }, lista.map((s) => linhaDoServico(t, s, [
        meus.includes(s.s) ? "Você assina" : gratis.has(s.s) ? "De graça" : "Por assinatura",
        s.canal && `canal dentro do ${s.canal}`,
      ].filter(Boolean).join(", ")))));
      if (pagos.length) partes.push(h("p", { class: "apoio" }, `Para alugar ou comprar: ${pagos.map((s) => s.nome).join(", ")}.`));
    } else if (pagos.length) partes.push(h("ul", { class: "onde" }, pagos.map((s) => linhaDoServico(t, s, "Para alugar ou comprar"))));
    else if (t.onde) partes.push(h("p", null, "Não está em nenhum streaming do Brasil agora."));
    else if (situacao === "carregando") partes.push(h("p", { class: "apoio" }, "Conferindo os streamings…"));
    else partes.push(h("p", { class: "apoio" }, vendoOnde(t) ? "Vendo onde está…" : "Ainda não sei onde está."));

    if (t.id.startsWith("manual-") && estado.titulos.has(t.id)) partes.push(escolherOnde(t));
    const elos = [];
    if (t.onde?.link) elos.push(eloDeFora(t.onde.link, "elo", t.tmdb ? "Ver os links diretos" : "Ver de onde veio a informação"));
    if (!t.tmdb) elos.push(eloDeFora(buscaNoJustWatch(t.titulo), "elo", "Procurar no JustWatch"));
    if (elos.length) partes.push(h("p", { class: "elos" }, elos));
    if (t.ondeEm) partes.push(h("p", { class: "apoio menor" }, t.tmdb ? `Conferido em ${quando(t.ondeEm)}, com dados do JustWatch.` : `Pesquisado pelo Claude em ${quando(t.ondeEm)}. Pode ter mudado.`));
    return h("section", null, partes);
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

  function corpo(t) {
    const chegou = novidadeDe(t);
    const outroNome = t.original && normalizar(t.original) !== normalizar(t.titulo) ? t.original : "";
    const tamanho = t.tipo === "serie" ? t.temporadas && plural(t.temporadas, "temporada", "temporadas") : duracao(t.duracao);
    const sobre = sobreOTitulo(t);
    const { parecidos } = frescas.get(id)?.ficha || {};
    const parecida = parecidos?.length ? prateleira(cartaoDoCatalogo, { nome: "Parecidos", onde: "nos parecidos" }) : null;
    parecida?.el.classList.add("parecidos");
    parecida?.mostrar(parecidos);
    return [
      h("div", { class: "ficha-fundo" }, t.fundo && h("img", { src: `${IMAGENS}w780${t.fundo}`, alt: "", crossorigin: "anonymous", onerror: (evento) => evento.target.remove() })),
      h("header", { class: "ficha-cabeca" },
        caixinha(t),
        h("div", { class: "ficha-nome" },
          h("h1", { id: "ficha-nome" }, t.titulo),
          outroNome && h("p", { class: "apoio" }, outroNome),
          t.nota && h("p", { class: "ficha-nota" }, h("strong", null, nota(t.nota)), ` no ${t.tmdb ? "TMDB" : "IMDb"}`)),
        h("p", { class: "ficha-beirada" },
          [nomeDoTipo(t.tipo), t.ano, tamanho].filter(Boolean).map((dado) => h("span", { class: "dado" }, String(dado))),
          t.classificacao && h("span", { class: "classificacao", dados: { idade: t.classificacao }, "aria-label": t.classificacao === "L" ? "Livre" : `${t.classificacao} anos` }, t.classificacao))),
      botoesDaLista(t),
      chegou && h("p", { class: "novidades" }, `Chegou em ${dadosDoServico(chegou.s, ondeVer(t).find((s) => s.s === chegou.s)?.nome).nome} em ${quando(chegou.em)}.`),
      situacao && !["carregando", "pesquisando"].includes(situacao) && h("p", { class: "apoio", role: "status" }, situacao),
      ondeAssistir(t),
      pedidoAoClaude(t),
      (t.sinopse || sobre) && h("section", null,
        h("h2", null, "Sinopse"),
        h("p", { class: "sinopse", lang: t.sinopseEmIngles ? "en" : null }, t.sinopse || "Sem sinopse."),
        t.sinopseEmIngles && h("p", { class: "apoio menor" }, "Ainda sem sinopse em português."),
        sobre && h("p", { class: "apoio" }, sobre)),
      h("section", null, eloDeFora(t.trailer ? `https://www.youtube.com/watch?v=${t.trailer}` : `https://www.youtube.com/results?search_query=${encodeURIComponent(`${t.titulo} ${t.ano || ""} trailer`)}`, "botao largo", icone("trailer"), t.trailer ? "Ver o trailer" : "Procurar o trailer")),
      creditos(t),
      parecida?.el,
    ];
  }

  function desenhar() {
    if (id === null) return;
    const t = doTitulo();
    // Redesenha só quando algo desta ficha mudou: a pessoa pode estar no meio da leitura.
    const agora = JSON.stringify([t, naLista(t || { id })?.estado, situacao, Boolean(t) && procurandoPagina(t), Boolean(t) && vendoOnde(t), Boolean(estado.fonte), estado.ajustes.meus, frescas.has(id)]);
    if (agora === desenhada) return;
    const mesma = desenhada && raiz.dataset.id === id;
    const rolado = raiz.scrollTop;
    desenhada = agora;
    raiz.dataset.id = id;
    const voltar = h("button", { type: "button", class: "botao-icone ficha-voltar", "aria-label": "Voltar", onclick: aoFechar }, icone("voltar"));
    const vazia = h("p", { class: "recado" }, situacao && situacao !== "carregando" ? situacao : estado.fonte?.automatica || estado.procurandoFonte || !estado.pronto ? "Abrindo…" : "Não achei esse título.");
    raiz.replaceChildren(voltar, h("div", { class: "ficha-corpo" }, (t ? corpo(t) : [vazia]).filter(Boolean)));
    if (mesma) raiz.scrollTop = rolado;
    acharPagina();
  }

  return {
    aberta: () => id !== null,
    abrir(novo) {
      if (novo === id) return;
      if (id) rolagens.set(id, raiz.scrollTop);
      pedido?.abort();
      id = novo;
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
