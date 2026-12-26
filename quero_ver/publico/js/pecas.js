/** As peças de tela que se repetem: o letreiro, as caixinhas e as prateleiras, a linha da busca, os seletores e os recados. */

import { naTvAgora, pararNaTv, seguirNaTv, temAjudante } from "./ajudante.js";
import { avisosAgora, ligarAvisos, podeOferecerAvisos } from "./avisos.js";
import { ErroDaFonte, asHoras, avisar, diaMarcado, h, hoje, icone, linhaCurta, noDia, plural, quando, semMovimento, trocarFilhos } from "./base.js";
import { DO_NEON, IMAGENS, caixinha, cartaz, larguraDoTexto, repartir } from "./capa.js";
import { andamento, sigla } from "./episodios.js";
import { ondeAlugar, ondeDeGraca, ondeVer, parteDaLista } from "./filtros.js";
import { adicionar, estado, marcarEpisodios, marcarVisto, naLista, novidadeDe, remover, vendoOnde } from "./nucleo.js";
import { dadosDoServico } from "./servicos.js";
import { cancelar, foiVer, foiVerNaTv, responderDaTv, temOQueVer, vendoEste } from "./vendo.js";

/** Os títulos que já passaram pela tela, para a ficha abrir na hora, também a do que não está na lista. */
export const conhecidos = new Map();
/** O que é da pessoa, e não da obra, só a lista sabe: aqui, ficaria valendo depois de ela desfazer ou tirar o título. */
const DA_PESSOA = ["estado", "adicionado", "vistoEm", "vistos", "topicos", "foraDeOrdem"];

export function lembrar(t) {
  const daObra = Object.fromEntries(Object.entries(t).filter(([campo]) => !DA_PESSOA.includes(campo)));
  conhecidos.set(t.id, { ...conhecidos.get(t.id), ...daObra });
  return t;
}

const EXPLICACOES = {
  rede: "Sem internet agora. A sua lista continua aqui.",
  chave: "O TMDB não aceitou a chave. Confira em Ajustes.",
  entrar: "Entre de novo com a sua senha para continuar.",
  limite: "O limite do Claude acabou por agora. Tente de novo mais tarde.",
  permissao: "O Claude só pesquisa se você permitir. Feche e abra o app: o pedido aparece de novo na próxima busca.",
  "sem-claude": "O Claude não pode pesquisar nesta conta agora. Dá para cadastrar à mão.",
  sessao: "Entre de novo na sua conta do Claude e tente outra vez.",
  estranha: "O Claude não conseguiu montar a resposta desta vez. Tente de novo.",
  "nada-novo": "O Claude não trouxe nenhum título novo desta vez. Tente de novo ou mude os filtros.",
  parou: "Pesquisa parada.",
  devagar: "Foram pedidos demais de uma vez. Espere um minuto e tente de novo.",
  sumiu: "Não achei esse título.",
  copia: "Esse texto não é uma cópia do Quero Ver.",
  cheio: "Acabou o espaço para guardar. Tire alguns títulos da lista.",
  guardar: "A última mudança não foi salva. Faça de novo.",
  abrir: "Não consegui abrir a sua lista. Feche e abra o app de novo.",
  senha: "Senha errada.",
  "senha-curta": "A senha precisa de pelo menos 6 letras ou números.",
  "ja-tem": "Este app já tem senha. Entre com ela.",
  convite: "Este app ainda não tem dono. Para criar a sua senha, abra pelo link de convite que você recebeu.",
  espera: "Muitas senhas erradas. Espere 15 minutos.",
};

export const explicar = (erro) => EXPLICACOES[erro instanceof ErroDaFonte ? erro.motivo : erro] || "A busca não respondeu. Tente de novo.";

/** Quanto do letreiro as letras podem tomar, em cqw: o resto é a moldura e o ar em volta. */
const LARGURA_DO_NEON = 82;

/**
 * Parte o texto em até `maximo` linhas do mesmo tamanho, na maior letra que cabe, como num letreiro de verdade. As medidas
 * são em cqw: `maior` é a maior letra, e `altura`, o espaço de todas as linhas juntas.
 */
export function linhasDoLetreiro(texto, { maximo = 3, maior = 14.5, altura = Infinity } = {}) {
  const palavras = String(texto).toUpperCase().split(/\s+/).filter(Boolean);
  let melhor = { corpo: 0, linhas: [] };
  for (let quantas = 1; quantas <= Math.min(maximo, palavras.length); quantas++) {
    const linhas = repartir(palavras, quantas, DO_NEON);
    const corpo = Math.min(maior, LARGURA_DO_NEON / Math.max(...linhas.map((l) => larguraDoTexto(l, DO_NEON))), altura / (quantas * 1.1));
    // Uma linha a mais só quando a letra cresce de verdade.
    if (corpo > melhor.corpo * 1.1) melhor = { corpo, linhas };
  }
  return melhor;
}

/** O letreiro de neon de cada tela: diz onde a pessoa está ou o que o sorteio tirou. */
export function letreiro(opcoes) {
  const painel = h("div", { class: "letreiro-painel" });
  const el = h("div", { class: "letreiro" }, painel);
  let escrito = "";
  return {
    el,
    escrever({ cima, nome, baixo }) {
      const novo = [cima, nome, baixo].join("|");
      if (novo === escrito) return;
      escrito = novo;
      const { corpo, linhas } = linhasDoLetreiro(nome, opcoes);
      painel.replaceChildren(
        ...[
          cima && h("p", { class: "letreiro-menor" }, cima),
          h("h1", { class: "letreiro-nome", "aria-label": nome, estilo: { "font-size": `${corpo.toFixed(2)}cqw` } }, linhas.map((l) => h("span", null, l))),
          baixo && h("p", { class: "letreiro-menor" }, baixo),
        ].filter(Boolean),
      );
    },
  };
}

/** A placa de um streaming, na cor dele. */
export function placa({ s, nome }, { resto = "" } = {}) {
  const dados = dadosDoServico(s, nome);
  return h("span", { class: "placa", estilo: { "--cor": dados.cor, "--tinta": dados.tinta } }, h("span", null, dados.nome), resto && h("b", null, resto));
}

/** O logo de um streaming, que vem do TMDB; sem ele, a primeira letra do nome, na cor do serviço. */
export function marcaDoServico({ s, nome, logo }) {
  const dados = dadosDoServico(s, nome);
  const letra = h("span", { class: "marca", "aria-hidden": "true", estilo: { "--cor": dados.cor, "--tinta": dados.tinta } }, dados.nome[0].toUpperCase());
  if (!logo) return letra;
  const imagem = h("img", { class: "marca", src: `${IMAGENS}w92${logo}`, alt: "", loading: "lazy", crossorigin: "anonymous", onerror: () => imagem.replaceWith(letra) });
  return imagem;
}

/** O que vai na beirada da prateleira, embaixo da caixinha da lista: o streaming, na cor dele só quando a pessoa assina. */
function rodapeDoCartaz(t) {
  if (t.estado === "visto") return h("span", { class: "placa apagada" }, h("span", null, t.vistoEm ? `Visto em ${quando(t.vistoEm)}` : "Visto"));
  const { meus } = estado.ajustes;
  const onde = ondeVer(t, meus);
  if (!onde.length) {
    return h("span", { class: "placa apagada" }, h("span", null, ondeAlugar(t).length ? "Só aluguel" : t.onde ? "Sem streaming" : vendoOnde(t) ? "Procurando…" : "Onde está?"));
  }
  const p = placa(onde[0], { resto: onde.length > 1 ? `+${onde.length - 1}` : "" });
  if (meus.length && !meus.includes(onde[0].s)) p.classList.add("de-fora");
  return p;
}

const SEM_DATA = "Sem data";

/**
 * Quando sai o próximo episódio de uma série: "hoje", "hoje à noite" ou "em 07/01". O de hoje que a conferência de hoje ainda
 * não contou é o que o streaming só solta à noite (NOITE_DA_HBO, no tmdb.js); os outros já contam desde cedo.
 */
export function quandoSai({ proximoEm, ondeEm }) {
  const aNoite = proximoEm === hoje() && hoje(new Date(ondeEm || 0)) === hoje();
  return `${noDia(proximoEm)}${aNoite ? " à noite" : ""}`;
}

/** O que a fita colada na capa conta da série que a pessoa segue, ou que o título chegou num streaming dela. */
function seloDo(t) {
  if (t.tipo !== "serie" || !t.vistos) return novidadeDe(t) ? "Chegou" : "";
  if (t.estado === "visto") return "";
  const { proximo } = andamento(t);
  if (proximo) return `Ver ${sigla(t, proximo)}`;
  if (!(t.proximoEm >= hoje())) return SEM_DATA;
  if (t.proximoEm > hoje()) return `Sai ${diaMarcado(t.proximoEm)}`;
  return quandoSai(t) === "hoje" ? "Sai hoje" : "Hoje à noite";
}

/** Tudo o que o cartaz mostra, dito em palavras para quem usa leitor de tela. */
function emPalavras(t, selo = "") {
  const onde = ondeVer(t, estado.ajustes.meus).map((s) => s.nome).join(", ");
  return [t.titulo, linhaCurta(t), onde && `em ${onde}`, selo.toLowerCase()].filter(Boolean).join(", ");
}

const desenhoDo = (t) => `${t.poster || ""}|${t.titulo}|${t.tipo}|${(t.generos || [])[0] || ""}`;

/** A caixinha da lista: abre a ficha e mostra em que streaming o título está. */
export function cartaoDaLista(t) {
  const lugar = h("span", { class: "lugar" });
  const rodape = h("span", { class: "rodape" });
  const elo = h("a", { class: "cartao" }, lugar, rodape);
  let desenhado = "";
  const atualizar = (novo) => {
    lembrar(novo);
    elo.href = `#t-${novo.id}`;
    const selo = seloDo(novo);
    elo.setAttribute("aria-label", emPalavras(novo, selo));
    const desenho = `${desenhoDo(novo)}|${selo}`;
    if (desenho !== desenhado) {
      desenhado = desenho;
      lugar.replaceChildren(caixinha(novo), ...(selo ? [h("span", { class: selo === SEM_DATA ? "selo apagado" : "selo" }, selo)] : []));
    }
    rodape.replaceChildren(rodapeDoCartaz(novo));
  };
  atualizar(t);
  return { el: h("li", null, elo), atualizar };
}

/** A caixinha de uma série começada: a etiqueta da beirada marca o episódio da vez como visto sem sair da tela. */
export function cartaoDaComecada(t) {
  const lugar = h("span", { class: "lugar" });
  const elo = h("a", { class: "cartao" }, lugar);
  const botao = h("button", { type: "button", class: "por", onclick: () => viEpisodio(t, andamento(t).proximo) });
  let desenhado = "";
  const atualizar = (novo) => {
    t = lembrar(novo);
    elo.href = `#t-${t.id}`;
    elo.setAttribute("aria-label", emPalavras(t));
    const { proximo } = andamento(t);
    botao.setAttribute("aria-label", `Vi ${sigla(t, proximo)} de ${t.titulo}`);
    botao.replaceChildren(h("span", null, icone("feito"), `Vi ${sigla(t, proximo)}`));
    if (desenhoDo(t) !== desenhado) lugar.replaceChildren(caixinha(t));
    desenhado = desenhoDo(t);
  };
  atualizar(t);
  return { el: h("li", null, elo, botao), atualizar };
}

/** O botão de pôr e tirar da lista: "+" quando está fora, aceso com o visto quando está dentro. `escrito` põe o texto junto. */
function botaoDaLista(t, { escrito = false } = {}) {
  const botao = h("button", { type: "button", class: escrito ? "por" : "mais" });
  const atualizar = () => {
    const dentro = Boolean(naLista(t));
    botao.setAttribute("aria-pressed", String(dentro));
    botao.setAttribute("aria-label", dentro ? `Tirar ${t.titulo} da lista` : `Pôr ${t.titulo} na lista`);
    const sinal = icone(dentro ? "feito" : "mais");
    botao.replaceChildren(escrito ? h("span", null, sinal, dentro ? "Na lista" : "Quero ver") : sinal);
  };
  botao.addEventListener("click", () => {
    const item = naLista(t);
    if (item) avisar(`${t.titulo} saiu da lista.`, ["Desfazer", remover(item.id)]);
    else avisar(`${t.titulo} entrou na lista.`, ["Desfazer", adicionar(conhecidos.get(t.id) || t)]);
  });
  atualizar();
  return { el: botao, atualizar };
}

/** Na ficha e no sorteio: põe na lista, ou tira dela. `destaque` é para onde este é o botão principal, e `nome`, para onde ele não é do título em cartaz. */
export function botaoQuero(t, { destaque = false, nome = "Quero ver" } = {}) {
  const item = naLista(t);
  const quer = item?.estado === "quero";
  const viu = item?.estado === "visto";
  const aoTocar = () => {
    if (quer) avisar(`${t.titulo} saiu da lista.`, ["Desfazer", remover(item.id)]);
    else avisar(viu ? `${t.titulo} voltou para a lista.` : `${t.titulo} entrou na lista.`, ["Desfazer", adicionar(t)]);
  };
  return h("button", { type: "button", class: quer ? "botao aceso" : destaque && !viu ? "botao forte" : "botao", "aria-pressed": String(quer), onclick: aoTocar },
    icone(quer ? "feito" : "mais"), quer ? "Na lista" : viu ? "Ver de novo" : nome);
}

/** Para onde foi o que a pessoa acabou de ver: a série que ainda pode ter outro episódio fica na lista. */
export function ondeFicou(t) {
  if (t.estado === "visto") return `${t.titulo} foi para Já vi.`;
  return `${t.titulo} fica na lista${t.proximoEm >= hoje() ? `. O próximo episódio sai ${quandoSai(t)}.` : " até sair outro episódio."}`;
}

/** Na ficha e no sorteio: marca como visto, ou traz de volta para ver de novo. */
export function botaoJaVi(t) {
  const item = naLista(t);
  const espera = Boolean(item) && parteDaLista(item) === "espera";
  const viu = item?.estado === "visto" || espera;
  const aoTocar = () => {
    if (viu) return avisar(espera ? `${t.titulo}: episódios desmarcados.` : `${t.titulo} voltou para a lista.`, ["Desfazer", adicionar(item)]);
    const desfazer = marcarVisto(t);
    avisar(ondeFicou(naLista(t)), ["Desfazer", desfazer]);
  };
  return h("button", { type: "button", class: viu ? "botao aceso" : "botao", "aria-pressed": String(viu), onclick: aoTocar }, icone(viu ? "feito" : "olho"), t.porTemporada ? "Já vi tudo" : "Já vi");
}

/** O que dizer depois de marcar episódios: a série que acabou, a que entrou na lista ou o que foi marcado (`feito`). */
export function avisarEpisodios(t, { entrou, acabou, voltou, desfazer }, feito = "") {
  const texto = acabou ? `${t.titulo} acabou e foi para Já vi.` : entrou ? `${t.titulo} entrou na lista.` : voltou ? `${t.titulo} voltou para a lista.` : feito;
  if (texto) avisar(texto, ["Desfazer", desfazer]);
}

/** Marca o episódio da vez como visto. */
export const viEpisodio = (t, episodio) => avisarEpisodios(t, marcarEpisodios(t, [episodio]), `${t.titulo}: ${sigla(t, episodio)} visto.`);

/**
 * A caixinha do catálogo: abre a ficha, e a etiqueta da beirada põe na lista sem sair da tela. `fitaDe(t)`, quando vem, é o que a
 * fita colada na capa conta dele: {texto, apagada}.
 */
export function cartaoDoCatalogo(t, fitaDe = null) {
  lembrar(t);
  const botao = botaoDaLista(t, { escrito: true });
  const caixa = caixinha(t);
  const lugar = h("span", { class: "lugar" }, caixa);
  const elo = h("a", { class: "cartao", href: `#t-${t.id}` }, lugar);
  const atualizar = (novo = t) => {
    t = novo;
    const fita = fitaDe?.(t);
    trocarFilhos(lugar, [caixa, fita && h("span", { class: fita.apagada ? "selo apagado" : "selo" }, fita.texto)].filter(Boolean));
    elo.setAttribute("aria-label", emPalavras(t, fita?.texto));
    botao.atualizar();
  };
  atualizar();
  return { el: h("li", null, elo, botao.el), atualizar };
}

/**
 * A linha de um resultado da busca: aqui o nome, o ano e o streaming ajudam a escolher o título certo. O onde pode chegar
 * depois da linha. `primeiros()` são os streamings que aparecem antes, e `semOnde(t)`, o que dizer enquanto não se sabe.
 */
export function linhaDeResultado(t, { primeiros, semOnde }) {
  const botao = botaoDaLista(t);
  const onde = h("span", { class: "linha-onde" });
  let escrito = "";
  const mostrarOnde = (novo) => {
    const lista = ondeVer(novo, primeiros());
    const resto = lista.length > 3 ? `+${lista.length - 3}` : "";
    const texto = lista.length ? resto : !novo.onde ? semOnde(novo) : ondeAlugar(novo).length ? "Só para alugar ou comprar" : "Em nenhum streaming agora";
    const agora = [...lista.map((s) => s.s), texto].join();
    if (agora === escrito) return;
    escrito = agora;
    onde.replaceChildren(...lista.slice(0, 3).map((s) => placa(s)), ...(texto ? [h("span", { class: "apoio" }, texto)] : []));
  };
  const atualizar = (novo) => {
    if (novo) mostrarOnde(lembrar(novo));
    botao.atualizar();
  };
  atualizar(t);
  const elo = h("a", { class: "linha-elo", href: `#t-${t.id}` },
    h("span", { class: "quadro" }, cartaz(t, "w185")),
    h("span", { class: "linha-texto" }, h("strong", null, t.titulo), h("span", { class: "apoio" }, linhaCurta(t)), onde),
  );
  return { el: h("li", { class: "linha" }, elo, botao.el), atualizar };
}

/** Uma lista de cartões que troca só o que mudou: o cartaz que continua na tela não pisca nem carrega de novo. */
export function grade(criar, { classe = "grade", rotulo } = {}) {
  const el = h("ul", { class: classe, "aria-label": rotulo });
  let cartoes = new Map();
  return {
    el,
    mostrar(titulos) {
      const novos = new Map();
      for (const t of titulos) {
        if (novos.has(t.id)) continue;
        const cartao = cartoes.get(t.id) || criar(t);
        if (cartoes.has(t.id)) cartao.atualizar(t);
        const noLugar = el.children[novos.size];
        if (noLugar !== cartao.el) el.insertBefore(cartao.el, noLugar || null);
        novos.set(t.id, cartao);
      }
      while (el.children.length > novos.size) el.lastChild.remove();
      cartoes = novos;
    },
    atualizar() {
      for (const cartao of cartoes.values()) cartao.atualizar();
    },
  };
}

/**
 * Uma prateleira: a fileira de caixinhas em cima da tábua, que passa com o dedo ou com as setas. Embaixo dela, até onde a
 * pessoa já passou ("3 de 7 na prateleira", que sai com o `onde` vazio), a `acao` e o `pe`, para o que mais a tela quiser dizer.
 */
export function prateleira(criar, { nome, onde = "na prateleira", acao = null }) {
  const titulo = h("span");
  const quantos = h("em");
  const fila = grade(criar, { classe: "fileira trilho", rotulo: nome });
  const andar = (lado) => () => fila.el.scrollBy({ left: lado * fila.el.clientWidth * 0.8, behavior: semMovimento() ? "auto" : "smooth" });
  const antes = h("button", { type: "button", class: "seta", "aria-label": `${nome}: voltar`, onclick: andar(-1) }, icone("antes"));
  const depois = h("button", { type: "button", class: "seta", "aria-label": `${nome}: avançar`, onclick: andar(1) }, icone("depois"));
  const setas = h("div", { class: "setas" }, antes, depois);
  const vaga = h("div", { class: "fileira vaga", hidden: true });
  const posicao = h("p", { class: "posicao", "aria-hidden": "true" });
  const embaixo = h("div", { class: "sob-a-tabua" }, posicao, acao);
  const pe = h("div", { class: "pe-da-prateleira" });
  const el = h("section", { class: "prateleira", "aria-label": nome },
    h("div", { class: "prateleira-cabeca" }, h("h2", null, titulo, " ", quantos), setas), vaga, fila.el, embaixo, pe);
  let total = 0;
  let naPonta;

  function medir() {
    const { scrollLeft, clientWidth, scrollWidth, children } = fila.el;
    const sobra = scrollWidth - clientWidth;
    setas.hidden = sobra < 8;
    antes.disabled = scrollLeft < 8;
    depois.disabled = scrollLeft > sobra - 8;
    // Com tudo à vista, não há até onde passar.
    embaixo.hidden = !vaga.hidden || ((sobra < 8 || !onde) && !acao);
    const inteiras = [...children].filter((li) => li.offsetLeft + li.offsetWidth <= scrollLeft + clientWidth + 4).length;
    posicao.replaceChildren(h("b", null, String(inteiras)), ` de ${total} ${onde}`);
  }
  fila.el.addEventListener("scroll", medir, { passive: true });
  new ResizeObserver(medir).observe(fila.el);

  return {
    el,
    pe,
    /**
     * `quantosTem`: quantos títulos existem, quando a prateleira mostra só os primeiros. `vazia`: o que fica no lugar das
     * caixinhas. `em`: o número da que fica à vista quando a prateleira se abre, em vez da primeira.
     */
    mostrar(titulos, { titulo: escrito = nome, contagem: texto = "", quantosTem = titulos.length, vazia = null, em = 0 } = {}) {
      titulo.textContent = escrito;
      quantos.textContent = texto;
      total = quantosTem;
      fila.mostrar(titulos);
      fila.el.hidden = Boolean(vazia);
      vaga.hidden = !vazia;
      vaga.replaceChildren(...(vazia ? [vazia] : []));
      // Com outra caixinha na ponta, a prateleira volta ao lugar dela: sozinho, o navegador seguiria a que estava à vista.
      const ponta = `${em} ${titulos[em]?.id}`;
      if (ponta !== naPonta) {
        const caixa = em && fila.el.children[em];
        fila.el.scrollTo({ left: caixa ? caixa.offsetLeft - (fila.el.clientWidth - caixa.offsetWidth) / 2 : 0, behavior: "instant" });
      }
      naPonta = ponta;
      medir();
    },
    atualizar: fila.atualizar,
  };
}

const caixinhaVazia = () => h("span", null, h("span", { class: "caixinha" }, h("span", { class: "lombada" }), h("span", { class: "quadro" })), h("span", { class: "rodape" }));
/** As caixinhas apagadas que seguram o lugar enquanto as de verdade chegam, na estante ou numa prateleira só. */
export const caixinhasVazias = (quantas, classe = "grade") => h("div", { class: `${classe} esperando`, "aria-hidden": "true" }, Array.from({ length: quantas }, caixinhaVazia));

const opcao = ([valor, nome]) => h("option", { value: valor }, nome);

/**
 * Um seletor do próprio celular; aceso quando está filtrando, a não ser o que só escolhe o que mostrar (`filtra` falso).
 * `opcoes` é [[valor, nome], ...], com {grupo, opcoes} no meio para as que andam juntas.
 */
export function seletor({ rotulo, opcoes, valor = "", filtra = true, aoMudar }) {
  const campo = h("select", { "aria-label": rotulo, onchange: () => {
    marcar();
    aoMudar(campo.value);
  } });
  const el = h("span", { class: "seletor" }, campo);
  const marcar = () => el.classList.toggle("aceso", filtra && campo.selectedIndex > 0);
  let oferecidas = "";
  const oferecer = (novas, escolhido = campo.value) => {
    const quais = JSON.stringify(novas);
    // Trocar as opções fecharia o seletor que a pessoa está com ele aberto: só quando mudam de verdade.
    if (quais !== oferecidas) campo.replaceChildren(...novas.filter((o) => !o.grupo || o.opcoes.length).map((o) => (o.grupo ? h("optgroup", { label: o.grupo }, o.opcoes.map(opcao)) : opcao(o))));
    oferecidas = quais;
    campo.value = [...campo.options].some((o) => o.value === escolhido) ? escolhido : campo.options[0].value;
    marcar();
    return campo.value;
  };
  oferecer(opcoes, valor);
  const escolher = (novo) => {
    campo.value = novo;
    marcar();
  };
  return { el, oferecer, escolher, valor: () => campo.value };
}

/** Duas ou três escolhas lado a lado; a acesa é a que vale. */
export function segmentos({ rotulo, opcoes, valor, aoMudar }) {
  const botoes = new Map();
  const el = h("div", { class: "segmentos", role: "group", "aria-label": rotulo });
  const marcar = (novo) => {
    valor = novo;
    for (const [v, b] of botoes) b.setAttribute("aria-pressed", String(v === novo));
  };
  for (const [v, nome] of opcoes) {
    const b = h("button", { type: "button", onclick: () => {
      if (v === valor) return;
      marcar(v);
      aoMudar(v);
    } }, nome);
    botoes.set(v, b);
    el.append(b);
  }
  marcar(valor);
  return { el, marcar, escrever: (v, nome) => botoes.get(v).replaceChildren(nome) };
}

/** Os botões de um recado, o primeiro deles em destaque. Cada ação é [rótulo, função ou endereço]. */
const botoesDas = (acoes) => acoes.filter(Boolean).map(([rotulo, acao], i) => typeof acao === "string"
  ? h("a", { class: i ? "botao" : "botao forte", href: acao }, rotulo)
  : h("button", { type: "button", class: i ? "botao" : "botao forte", onclick: acao }, rotulo));

/** Um recado no meio da tela: o que houve e o que fazer. */
export const recado = (titulo, texto, ...acoes) => h("div", { class: "recado" }, titulo && h("h2", null, titulo), texto && h("p", null, texto), botoesDas(acoes));

/** O que fica na prateleira ainda vazia: o lugar da primeira caixinha e o que fazer para ela chegar. */
export const convite = (titulo, texto, ...acoes) => h("div", { class: "convite" }, h("div", null, h("strong", null, titulo), h("p", null, texto), botoesDas(acoes)));

/** Sem de onde buscar: no app instalado, falta a chave; dentro do Claude, a página não conseguiu falar com ele. */
export function semFonte(paraQue) {
  if (estado.procurandoFonte) return caixinhasVazias(6);
  if (estado.noClaude) return recado("O Claude não respondeu", `Sem ele, o app não consegue ${paraQue}. Feche e abra de novo.`);
  return recado("Falta a chave do TMDB", `É ela que deixa o app ${paraQue}. É grátis, e você põe uma vez só.`, ["Pôr a chave", "#ajustes"]);
}

/** Um endereço de fora do app, que abre no navegador ou no aplicativo do serviço. */
export const eloDeFora = (href, classe, ...filhos) => h("a", { class: classe, href, target: "_blank", rel: "noopener noreferrer" }, ...filhos);

/**
 * O Abrir do streaming `s`, com o caminho que o caminhoNoServico deu: leva a pessoa até lá e guarda que ela foi ver o título,
 * para o app perguntar na volta. Quando só dá para chegar à entrada, o nome vai copiado, para ela colar na busca de lá.
 */
export function eloParaVer(t, s, { href, como }, classe, ...filhos) {
  const elo = eloDeFora(href, classe, ...filhos);
  elo.addEventListener("click", () => {
    foiVer(t, { deGraca: ondeDeGraca(t).some((outro) => outro.s === s.s) });
    if (como === "inicio") navigator.clipboard?.writeText(t.titulo).catch(() => {});
  });
  return elo;
}

/** A pergunta de se é a pessoa que está vendo o que está na TV, se for este título: {n, respostas}. */
export const duvidaDe = (t) => (naTvAgora()?.id === t.id ? naTvAgora().duvida : null);

const naMistura = (t) => naTvAgora()?.id === t.id && Boolean(naTvAgora().mistura);

/** Como vai o que a pessoa foi ver, em uma frase: o que o ajudante conta da TV ou quando vem a pergunta. Null é que não está contando. */
export function contando(t) {
  const pelaTv = naTvAgora();
  if (pelaTv?.id === t.id && pelaTv.duvida) return `${pelaTv.onde || `Na TV: ${[t.titulo, pelaTv.episodio].filter(Boolean).join(" ")}`}. ${pelaTv.texto}`;
  if (pelaTv?.id === t.id) return [pelaTv.episodio, pelaTv.texto].filter(Boolean).join(": ");
  const vez = vendoEste(t);
  if (!vez) return null;
  const oQue = vez.episodio ? `o ${sigla(t, vez)} ` : "";
  const quem = avisosAgora() === "ligados" ? `O celular pergunta ${asHoras(vez.ate)}` : "Quando você voltar, o app pergunta";
  return `${quem} se você viu ${oQue}até o fim.${vez.ultima ? "" : " Se emendar os próximos, ele pergunta até qual."}`;
}

/** O que dizer a quem não está vendo o que a TV mostra. */
const DEPOIS_DO_NAO = {
  outra: "Certo. Depois pergunto o que você viu. Ou abra o título e toque em Vou ver na TV.",
  nao: "Certo, não conto este.",
};

/** Os botões da pergunta sobre o que está na TV, {n, respostas}. */
export const respostasDaTv = ({ n, respostas }) => h("div", { class: "botoes" }, respostas.map(([rotulo, resposta]) =>
  h("button", { type: "button", class: resposta === "sou" ? "botao aceso" : "botao", onclick: () => {
    responderDaTv({ n, resposta });
    if (DEPOIS_DO_NAO[resposta]) avisar(DEPOIS_DO_NAO[resposta]);
  } }, rotulo)));

/** Um recado no alto de uma tela, que some com null e só se refaz quando muda: o botão em que a pessoa está tocando não sai do lugar. */
export function recadoVivo(partes) {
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

/** O que o ajudante acompanha, como o naTvAgora o conta: a pessoa vê que ele está contando, diz se é ela, e pula ou para a mistura. */
export const recadoDaTv = () => recadoVivo(({ id, titulo, episodio, onde, texto, duvida, mistura }) => [
  h("p", null, onde || ["Na TV: ", h("a", { href: `#t-${id}` }, [titulo, episodio].filter(Boolean).join(" "))], `. ${texto}`),
  duvida && respostasDaTv(duvida),
  mistura && h("p", { class: "apoio" }, `Mistura${mistura.topico && ` de ${mistura.topico}`}: ${mistura.vez} de ${mistura.total}.`),
  mistura && h("div", { class: "botoes" },
    h("button", { type: "button", class: "botao", disabled: mistura.esperando, onclick: () => seguirNaTv() }, mistura.seguir),
    h("button", { type: "button", class: "botao", onclick: () => pararNaTv() }, "Parar")),
]);

/**
 * Quem vê na TV não passa pelo Abrir: diz aqui, e o tempo conta do mesmo jeito. Contando, por aqui ou pelo Abrir, no lugar do
 * botão fica como vai, com o `eOutro`, na série, para a pessoa dizer que o episódio não é aquele. Quando ninguém disse que é ela,
 * o que fica é a pergunta. Null é que não há o que marcar depois.
 */
export function naTv(t, eOutro) {
  const frase = contando(t);
  const duvida = duvidaDe(t);
  if (duvida) return h("div", { class: "contando" }, h("p", { role: "status" }, frase), respostasDaTv(duvida));
  if (frase) return h("div", { class: "contando" },
    h("p", { role: "status" }, frase),
    h("button", { type: "button", class: "botao", onclick: () => cancelar(t) }, naMistura(t) ? "Parar a mistura" : "Cancelar"),
    eOutro && t.porTemporada && h("button", { type: "button", class: "botao", onclick: eOutro }, "É outro episódio"));
  if (!temOQueVer(t) || t.estreia > hoje()) return null;
  return h("button", { type: "button", class: "botao", onclick: async () => {
    if (!temAjudante() && podeOferecerAvisos()) await ligarAvisos();
    foiVerNaTv(t);
  } }, icone("catalogos"), "Vou ver na TV");
}

/** O que acontece depois do Vou ver na TV, para quem ainda não tocou nele. */
export const depoisDaTv = () => temAjudante() ? "Toque na hora de começar, e o ajudante marca sozinho quando acabar."
  : `Toque na hora de começar, e o ${avisosAgora() === "ligados" || podeOferecerAvisos() ? "celular pergunta no fim" : "app pergunta na volta"} se você viu.`;

export const contagem = ({ filmes, series }) =>
  [filmes && plural(filmes, "filme", "filmes"), series && plural(series, "série", "séries")].filter(Boolean).join(" · ");

export const nomeDoRecorte = (tipo) => ({ filme: "Filmes", serie: "Séries" })[tipo] || "Filmes e séries";
