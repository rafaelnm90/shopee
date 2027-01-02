/** As peças de tela que se repetem: o letreiro, as caixinhas e as prateleiras, a linha da busca, os seletores e os recados. */

import { ErroDaFonte, ateODia, avisar, diaMarcado, duracao, h, hoje, icone, linhaCurta, noDia, plural, quando, semMovimento, trocarFilhos } from "./base.js";
import { DO_NEON, IMAGENS, caixinha, cartaz, larguraDoTexto, repartir } from "./capa.js";
import { nomeLaFora } from "./em_portugues.js";
import { andamento, comecou, emDia, pulados, sigla } from "./episodios.js";
import { eDela, ondeAlugar, ondeDeGraca, ondeVer, parteDaLista } from "./filtros.js";
import { GOSTOU, NAO_GOSTOU } from "./gosto.js";
import { adicionar, dizerSeGostou, estado, marcarEpisodios, marcarVisto, naLista, novidadeDe, remover, vendoOnde } from "./nucleo.js";
import { ateQuando } from "./por_streaming.js";
import { ASSINA, NAO_ASSINA, SERVICOS, dadosDoServico } from "./servicos.js";
import { foiVer } from "./vendo.js";

/** Os títulos que já passaram pela tela, para a ficha abrir na hora, também a do que não está na lista. */
export const conhecidos = new Map();
/** O que é da pessoa, e não da obra, só a lista sabe: aqui, ficaria valendo depois de ela desfazer ou tirar o título. */
const DA_PESSOA = ["estado", "adicionado", "vistoEm", "vistos", "soltos", "topicos", "foraDeOrdem", "gostou"];

export function lembrar(t) {
  const daObra = Object.fromEntries(Object.entries(t).filter(([campo]) => !DA_PESSOA.includes(campo)));
  conhecidos.set(t.id, { ...conhecidos.get(t.id), ...daObra });
  return t;
}

/** Por quanto tempo vale a resposta do TMDB sobre onde um título está: quem procura vê o mesmo título em várias buscas. */
const VALIDADE_DO_ONDE = 60 * 60 * 1000;

/** O onde de um título no TMDB, que pede uma pergunta para cada um; null quando ela não responde. */
export async function perguntarOnde(t, sinal) {
  const jaSabe = conhecidos.get(t.id);
  if (jaSabe?.onde && Date.now() - (jaSabe.ondeEm || 0) < VALIDADE_DO_ONDE) return jaSabe;
  try {
    return lembrar({ ...t, onde: await estado.fonte.ondeAssistir(t, { sinal }), ondeEm: Date.now() });
  } catch {
    return null;
  }
}

const EXPLICACOES = {
  rede: "Sem internet agora. A sua lista continua aqui.",
  chave: "O TMDB não aceitou a chave. Confira em Ajustes.",
  "chave-emprestada": "O TMDB não aceitou a chave, que fica no Quero Ver de quem convidou você. Peça a essa pessoa para conferir nos ajustes dela.",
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

/** A etiqueta de um lugar em que o título está, na cor do streaming; a do que a pessoa não assina é só o contorno. */
function placa(lugar, { resto = "" } = {}) {
  const { meus } = estado.ajustes;
  const dados = dadosDoServico(lugar.s, lugar.nome);
  const classe = meus.length && !eDela(lugar, meus) ? "placa de-fora" : "placa";
  return h("span", { class: classe, estilo: { "--cor": dados.cor, "--tinta": dados.tinta } }, h("span", null, dados.nome), resto && h("b", null, resto));
}

/** As opções de um campo que diz em que streaming um título está: os que a pessoa assina na frente. */
export function opcoesDeStreaming(escolhido) {
  const { meus } = estado.ajustes;
  const opcoes = (dela) => SERVICOS.filter((s) => meus.includes(s.id) === dela).map((s) => h("option", { value: s.id, selected: s.id === escolhido }, s.nome));
  const grupos = [[ASSINA, opcoes(true)], [NAO_ASSINA, opcoes(false)]].filter(([, quais]) => quais.length);
  return [h("option", { value: "" }, "Não sei"), ...(grupos.length > 1 ? grupos.map(([label, quais]) => h("optgroup", { label }, quais)) : grupos.flatMap(([, quais]) => quais))];
}

/** O logo de um streaming, que vem do TMDB; sem ele, a primeira letra do nome, na cor do serviço. */
export function marcaDoServico({ s, nome, logo }) {
  const dados = dadosDoServico(s, nome);
  const letra = h("span", { class: "marca", "aria-hidden": "true", estilo: { "--cor": dados.cor, "--tinta": dados.tinta } }, dados.nome[0].toUpperCase());
  if (!logo) return letra;
  const imagem = h("img", { class: "marca", src: `${IMAGENS}w92${logo}`, alt: "", loading: "lazy", crossorigin: "anonymous", onerror: () => imagem.replaceWith(letra) });
  return imagem;
}

/** O que vai na beirada da prateleira, embaixo da caixinha da lista. */
function rodapeDoCartaz(t) {
  if (t.estado === "visto") return h("span", { class: "placa visto" }, h("span", null, t.vistoEm ? `Visto em ${quando(t.vistoEm)}` : "Visto"));
  const onde = ondeVer(t, estado.ajustes.meus);
  if (!onde.length) {
    return h("span", { class: "placa apagada" }, h("span", null, ondeAlugar(t).length ? "Só aluguel" : t.onde ? "Sem streaming" : vendoOnde(t) ? "Procurando…" : "Onde está?"));
  }
  return placa(onde[0], { resto: onde.length > 1 ? `+${onde.length - 1}` : "" });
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

/** O último dia do título no que a pessoa assina, "Até 28/02", quando ele está para sair e ela ainda tem o que ver nele. */
export function ultimoDia(t) {
  const ate = parteDaLista(t) === "quero" && ateQuando(t, estado.ajustes.meus);
  return ate ? ateODia(ate).replace("até", "Até") : "";
}

/**
 * O que a fita colada na capa conta do que está para sair, que passa na frente, da série que a pessoa segue, ou que o título chegou num
 * streaming dela.
 */
function seloDo(t) {
  const sai = ultimoDia(t);
  if (sai) return sai;
  if (!comecou(t) && !emDia(t)) return novidadeDe(t) ? "Chegou" : "";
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

const classeDoSelo = (selo) => (selo === SEM_DATA ? "selo apagado" : selo.startsWith("Até ") ? "selo sai" : "selo");

const desenhoDo = (t) => `${t.poster || ""}|${t.titulo}|${t.tipo}|${(t.generos || [])[0] || ""}`;

/**
 * A caixinha de uma prateleira da lista. O toque, em qualquer lugar dela, abre a ficha. `fitaDe(t)` diz o que vai colado na capa,
 * `beiradaDe(t)` faz a plaquinha de baixo, e `ditoDe(t)` é o que o leitor de tela ouve a mais. Quando o `botaoDe(t)` devolve um botão, é
 * ele que fica no lugar da plaquinha, e só a capa abre a ficha.
 */
export const caixinhaDaLista = (fitaDe, beiradaDe, ditoDe = fitaDe, botaoDe = () => null) => (t) => {
  const lugar = h("span", { class: "lugar" });
  const rodape = h("span", { class: "rodape" });
  const elo = h("a", { class: "cartao" }, lugar, rodape);
  const el = h("li", null, elo);
  let desenhado = "";
  const atualizar = (novo) => {
    lembrar(novo);
    elo.href = `#t-${novo.id}`;
    const selo = fitaDe(novo);
    elo.setAttribute("aria-label", emPalavras(novo, ditoDe(novo)));
    const desenho = `${desenhoDo(novo)}|${selo}`;
    if (desenho !== desenhado) {
      desenhado = desenho;
      lugar.replaceChildren(caixinha(novo), ...(selo ? [h("span", { class: classeDoSelo(selo) }, selo)] : []));
    }
    const botao = botaoDe(novo);
    rodape.hidden = Boolean(botao);
    rodape.replaceChildren(...(botao ? [] : [beiradaDe(novo)]));
    trocarFilhos(el, botao ? [elo, botao] : [elo]);
  };
  atualizar(t);
  return { el, atualizar };
};

/** A da lista mostra em que streaming o título está. */
export const cartaoDaLista = caixinhaDaLista(seloDo, rodapeDoCartaz);

export const emMinutos = (ms) => duracao(Math.max(1, Math.round(ms / 60_000)));
/** Até onde a pessoa foi no filme, ou no episódio, em que parou (ondeParou, no ajudante.js): "Parou em 1h01 de 2h35". */
export const ateOnde = ({ visto, ms }) => `Parou em ${emMinutos(visto)} de ${emMinutos(ms)}`;

/** Se a pessoa já viu o título da lista ou, da série que ainda vai ter episódio, tudo o que saiu. */
export const jaViu = (item) => Boolean(item) && ["visto", "espera"].includes(parteDaLista(item));

/** O rosto de quem faz os filmes, pequeno e redondo. Sem a foto, ou quando ela não abre, fica só o nome. */
export function rosto({ foto }) {
  const imagem = foto && h("img", { class: "rosto", src: `${IMAGENS}w185${foto}`, alt: "", loading: "lazy", crossorigin: "anonymous", onerror: () => imagem.remove() });
  return imagem;
}

/**
 * O botão de pôr e tirar da lista: "+" quando está fora, aceso quando está dentro. O do que a pessoa já viu é verde e só abre a ficha:
 * tirar da lista aqui, num toque sem querer, apagaria que ela viu. `escrito` põe o texto junto.
 */
function botaoDaLista(t, { escrito = false } = {}) {
  const botao = h("button", { type: "button", class: escrito ? "por" : "mais" });
  const atualizar = () => {
    const item = naLista(t);
    const viu = jaViu(item);
    botao.classList.toggle("visto", viu);
    if (viu) botao.removeAttribute("aria-pressed");
    else botao.setAttribute("aria-pressed", String(Boolean(item)));
    botao.setAttribute("aria-label", viu ? `Abrir ${t.titulo}, que você já viu` : item ? `Tirar ${t.titulo} da lista` : `Pôr ${t.titulo} na lista`);
    const sinal = icone(item ? "feito" : "mais");
    botao.replaceChildren(escrito ? h("span", null, sinal, viu ? "Visto" : item ? "Na lista" : "Quero ver") : sinal);
  };
  botao.addEventListener("click", () => {
    const item = naLista(t);
    if (jaViu(item)) location.hash = `t-${item.id}`;
    else if (item) avisar(`${t.titulo} saiu da lista.`, ["Desfazer", remover(item.id)]);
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
  const viu = jaViu(item);
  const aoTocar = () => {
    if (viu) return avisar(item.estado === "quero" ? `${t.titulo}: episódios desmarcados.` : `${t.titulo} voltou para a lista.`, ["Desfazer", adicionar(item)]);
    const desfazer = marcarVisto(t);
    avisar(ondeFicou(naLista(t)), ["Desfazer", desfazer]);
  };
  return h("button", { type: "button", class: viu ? "botao visto" : "botao", "aria-pressed": String(viu), onclick: aoTocar }, icone(viu ? "feito" : "olho"), t.porTemporada ? "Já vi tudo" : "Já vi");
}

/** Gostei e Não gostei, para um título da lista. O aceso é o que ela já disse, e o toque nele tira. */
export const botoesDoGosto = (t) => [[GOSTOU, "gostei", "Gostei", "mais"], [NAO_GOSTOU, "nao-gostei", "Não gostei", "menos"]].map(([disse, desenho, rotulo, quanto]) => {
  const aceso = t.gostou === disse;
  const aoTocar = () => {
    const desfazer = dizerSeGostou(t, disse);
    if (!aceso) avisar(`Vou sugerir ${quanto} títulos como ${t.titulo}.`, ["Desfazer", desfazer]);
  };
  return h("button", { type: "button", class: aceso ? "botao aceso" : "botao", "aria-pressed": String(aceso), onclick: aoTocar }, icone(desenho), rotulo);
});

/** O que dizer depois de marcar episódios: a série que acabou, a que entrou na lista ou o que foi marcado (`feito`). */
export function avisarEpisodios(t, { entrou, acabou, voltou, desfazer }, feito = "") {
  const texto = acabou ? `${t.titulo} acabou e foi para Já vi.` : entrou ? `${t.titulo} entrou na lista.` : voltou ? `${t.titulo} voltou para a lista.` : feito;
  if (texto) avisar(texto, ["Desfazer", desfazer]);
}

/**
 * Quem pulou para a frente quase sempre viu também os de antes: pergunta por eles e, com o sim, marca e chama o `aoMarcar`. Devolve
 * se havia algum.
 */
export function perguntarDosDeAntes(t, episodio, aoMarcar) {
  const deAntes = pulados(naLista(t) || t, episodio);
  if (deAntes.length) avisar(deAntes.length === 1 ? "Viu também o de antes?" : `Viu também os ${deAntes.length} de antes?`, ["Vi", () => {
    avisarEpisodios(t, marcarEpisodios(t, deAntes));
    aoMarcar?.();
  }]);
  return deAntes.length > 0;
}

/** Marca o episódio da vez como visto. */
export const viEpisodio = (t, episodio) => avisarEpisodios(t, marcarEpisodios(t, [episodio]), `${t.titulo}: ${sigla(t, episodio)} visto.`);

/**
 * A caixinha do catálogo: abre a ficha, e a etiqueta da beirada põe na lista sem sair da tela. `fitaDe(t)`, quando vem, é o que a
 * fita colada na capa conta dele: {texto, cor, dito}, com a cor "apagado", "visto" ou "no-top", que é o número do Top 10; sem ela, a fita
 * acende. O `dito` é o que o leitor de tela ouve no lugar do texto.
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
    trocarFilhos(lugar, [caixa, fita && h("span", { class: ["selo", fita.cor].filter(Boolean).join(" ") }, fita.texto)].filter(Boolean));
    elo.setAttribute("aria-label", emPalavras(t, fita?.dito || fita?.texto));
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
 * Um grupo de resultados da lupa, que some quando não tem o que mostrar: o nome e quantos são, o que há para `dizer` dele, as linhas e, se
 * há mais do que elas, o botão que traz as outras ([nome, ação]).
 */
export function grupoDeLinhas(linha) {
  const titulo = h("h2");
  const nota = h("div", { class: "situacao" });
  const linhas = grade(linha, { classe: "linhas" });
  let trazer = null;
  const botao = h("button", { type: "button", class: "botao", onclick: () => trazer() });
  const el = h("section", { class: "grupo", hidden: true }, titulo, nota, linhas.el, botao);
  return {
    el,
    mostrar({ nome = "", quantos = 0, dizer = [], titulos = [], mais = null }) {
      el.hidden = !titulos.length && !dizer.length;
      titulo.replaceChildren(nome, ...(quantos ? [" ", h("em", null, quantos.toLocaleString("pt-BR"))] : []));
      trocarFilhos(nota, dizer);
      linhas.el.setAttribute("aria-label", nome);
      linhas.mostrar(titulos);
      botao.hidden = !mais;
      if (mais) [botao.textContent, trazer] = mais;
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
  return { el, oferecer, escolher, valor: () => campo.value, nome: () => campo.selectedOptions[0].textContent };
}

/** Umas poucas escolhas lado a lado; a acesa é a que vale. */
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
  return { el, marcar, escrever: (v, ...dizeres) => botoes.get(v).replaceChildren(...dizeres) };
}

/** Uma chave de liga e desliga, com o que ela faz embaixo do nome. `aoMudar(ligada)` é chamada a cada toque. */
export function ligaDesliga({ nome, apoio, ligada = false, aoMudar }) {
  const marcar = (nova) => {
    ligada = nova;
    el.setAttribute("aria-checked", String(ligada));
  };
  const el = h("button", { type: "button", class: "liga", role: "switch", "aria-label": nome, "aria-description": apoio, onclick: () => {
    marcar(!ligada);
    aoMudar(ligada);
  } }, h("span", { class: "linha-texto" }, h("strong", null, nome), h("span", { class: "apoio" }, apoio)), h("span", { class: "trava" }));
  marcar(ligada);
  return { el, marcar };
}

/** A chave do episódio aleatório, igual no sorteio e no automático. */
export const chaveDoAleatorio = (opcoes) => ligaDesliga({ nome: "Episódio aleatório", apoio: "Qualquer um que você ainda não viu, sem seguir a ordem da série.", ...opcoes });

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
 * O Abrir do streaming `s`, com o caminho que o caminhoNoServico deu: leva a pessoa até lá e guarda que ela foi ver o título, ou o
 * `episodio` dele que não é o próximo dela, para o app perguntar na volta. Quando só dá para chegar à entrada, ou a busca pode abrir
 * vazia, o nome por que ele o conhece vai copiado, para ela colar lá.
 */
export function eloParaVer(t, s, { href, como, colar, episodio }, classe, ...filhos) {
  const elo = eloDeFora(href, classe, ...filhos);
  elo.addEventListener("click", () => {
    foiVer(t, { episodio, deGraca: ondeDeGraca(t).some((outro) => outro.s === s.s) });
    if (como === "inicio" || colar) navigator.clipboard?.writeText(nomeLaFora(t)).catch(() => {});
  });
  return elo;
}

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

export const contagem = ({ filmes, series }) =>
  [filmes && plural(filmes, "filme", "filmes"), series && plural(series, "série", "séries")].filter(Boolean).join(" · ");

export const nomeDoRecorte = (tipo) => ({ filme: "Filmes", serie: "Séries" })[tipo] || "Filmes e séries";
