/**
 * O que a pessoa diz que viu, ou que está vendo: marca na lista e, quando a TV só soube contar em que streaming está, pergunta o
 * quê, com o que ela quer ver e está nele. Do que está vendo, pergunta também em que ponto está.
 */

import { abertoNaTv, naTvAgora, ondeFicou, passaNo } from "./ajudante.js";
import { avisar, duracao, h, linhaCurta } from "./base.js";
import { MAIS_SEGUIDOS, PARTE_VISTA, andamento, comecou, daTemporada, emFrase, episodiosDe, mesmoEpisodio, numeroDo, sigla } from "./episodios.js";
import { jaEstreou, ordenar } from "./filtros.js";
import { lista, marcarEpisodios, marcarVisto, ouvir, temporadaDe } from "./nucleo.js";
import { avisarEpisodios, perguntarDosDeAntes, seletor } from "./pecas.js";
import { abrirPorCima, botaoDoTitulo, botaoParaOTitulo, criarListaPorCima, linhaDaLista, tituloParado } from "./por_cima.js";
import { noServico } from "./servicos.js";
import { foiVerNaTv, responderDaTv, temOQueVer, tempoDe, trocarEpisodio, vendoEste } from "./vendo.js";

const UM_MINUTO = 60_000;
/** Sozinho, o celular só olha a TV de 15 em 15 minutos: ela entrou no streaming antes da primeira olhada e saiu depois da última. */
const ENTRE_OLHADAS = 15 * UM_MINUTO;
/** Quantos episódios a mais do que cabe no tempo a pessoa pode escolher. */
const DE_FOLGA = 2;
/** O que já passou, ela diz de tantos em tantos minutos. */
const DE_CINCO = 5;
/** Quanto ela leva, mais ou menos, para escolher o que ver depois de abrir o streaming. */
const ESCOLHENDO = 5 * UM_MINUTO;
/** Com mais títulos que isto, a lista tem a busca pelo nome. */
const CABEM_NA_TELA = 8;

const marcarUm = ({ t, episodios }) => (episodios.length ? marcarEpisodios(t, episodios).desfazer : marcarVisto(t));

/** Marca o que a pessoa disse que viu: cada um é {t, episodios}, sem episódios no filme. O Desfazer é um só. */
export function marcarOQueViu(...vistos) {
  if (vistos.length > 1) {
    const desfazer = vistos.map(marcarUm);
    return avisar("Marquei o que você viu.", ["Desfazer", () => desfazer.forEach((volta) => volta())]);
  }
  const [{ t, episodios }] = vistos;
  if (!episodios.length) return avisar(`${t.titulo} foi para Já vi.`, ["Desfazer", marcarVisto(t)]);
  avisarEpisodios(t, marcarEpisodios(t, episodios), `${t.titulo}: ${emFrase(t, episodios)} ${episodios.length > 1 ? "vistos" : "visto"}.`);
}

/** O que ela quer ver e está no streaming `s`: as séries começadas, que são o mais provável, e depois o resto. */
function paraEscolher(s) {
  const daqui = ordenar(lista(), "recentes").filter((t) => jaEstreou(t) && temOQueVer(t) && passaNo(t, s));
  return [...daqui.filter(comecou), ...daqui.filter((t) => !comecou(t))];
}

/** O streaming aberto agora na TV, para ela dizer o que está vendo; null é que não há, ou que nada da lista está nele. */
export function lugarDeAgora() {
  const lugar = abertoNaTv();
  return lugar && paraEscolher(lugar.s).length ? lugar : null;
}

/**
 * O último tempo de TV de que a pessoa pode dizer o que viu; undefined é que não há, que ela ainda está nele ou que nada da lista está
 * naquele streaming.
 */
export const lugarParaPerguntar = () => ondeFicou().findLast(({ n, s }) => n !== abertoNaTv()?.n && paraEscolher(s).length);

/** Os episódios que a pessoa pode ter visto, a partir do próximo dela, e quantos cabem em `ms`. */
function seguidos(t, ms) {
  const cabem = Math.min(MAIS_SEGUIDOS, Math.max(1, Math.round(ms / tempoDe(t))));
  const todos = episodiosDe(t);
  const daqui = todos.findIndex((e) => mesmoEpisodio(e, andamento(t).proximo));
  const episodios = todos.slice(daqui, daqui + Math.min(MAIS_SEGUIDOS, cabem + DE_FOLGA));
  return { episodios, cabem: Math.min(cabem, episodios.length) };
}

/**
 * Abre, por cima da tela, os títulos que ela pode ter visto no streaming `s`. O `naLinha` diz o que vai na linha de cada um, com o
 * `apoio` que fica embaixo do nome; o `resto` é o que fica no pé da tela (criarListaPorCima).
 */
function abrirLista({ titulo, texto, s, nome, foraDaLista, naLinha, ...resto }) {
  const titulos = paraEscolher(s);
  const apoioDe = (t) => t.tipo === "serie" ? [`Próximo: ${sigla(t, andamento(t).proximo)}`, duracao(t.duracao)].filter(Boolean).join(" · ") : linhaCurta(t);
  const { el, mostrar, abrir } = criarListaPorCima({
    classe: "dos-titulos", titulo, antes: h("p", null, texto), procurar: titulos.length > CABEM_NA_TELA && "Procurar na sua lista pelo nome",
    nenhum: (escrito) => `Nada com o nome "${escrito}" na sua lista ${noServico(s, nome)}. ${foraDaLista}`,
    aoFechar: () => el.remove(), ...resto,
  });
  mostrar(titulos.map((t) => linhaDaLista(`${t.titulo} ${t.original || ""}`, naLinha(t, apoioDe(t)))), `Só aparece o que está na sua lista. ${foraDaLista}`);
  document.body.append(el);
  abrir();
  return el;
}

/**
 * Pergunta o que ela viu no streaming `s` entre `de` e `ate`. A resposta à pergunta `n` vai ao servidor; quem fecha sem dizer nada
 * é perguntado de novo depois.
 */
export function perguntarOQueViu({ n, s, nome, de, ate, texto }) {
  /** O que está escolhido: do título ao que ele diz ter sido visto. */
  const escolhidos = new Map();
  const restam = () => [...escolhidos.values()].reduce((ms, { t, episodios }) => ms - tempoDe(t) * (episodios.length || 1), ate - de + ENTRE_OLHADAS);

  const responder = (resposta) => () => {
    const vistos = [...escolhidos.values()];
    el.close();
    if (resposta === "era") marcarOQueViu(...vistos);
    responderDaTv({ n, resposta, marcou: resposta === "era" ? "tudo" : undefined });
  };
  const pronto = h("button", { type: "button", class: "botao forte grande", disabled: true, onclick: responder("era") }, "Pronto");
  const nada = h("button", { type: "button", class: "botao largo", onclick: responder("nao") }, "Nada disso");

  /** O botão do título e, na série acesa, até qual episódio ela viu. */
  function naLinha(t, apoio) {
    const ateQual = h("div", { class: "ate-onde", hidden: true });
    const aoTocar = (aceso) => {
      ateQual.replaceChildren();
      if (!aceso) escolhidos.delete(t.id);
      else if (t.tipo === "filme") escolhidos.set(t.id, { t, episodios: [] });
      else {
        const { episodios, cabem } = seguidos(t, restam());
        const dizer = (i) => escolhidos.set(t.id, { t, episodios: episodios.slice(0, Number(i) + 1) });
        dizer(cabem - 1);
        ateQual.append("Até qual?", seletor({ rotulo: `${t.titulo}: até qual`, opcoes: episodios.map((e, i) => [String(i), sigla(t, e)]), valor: String(cabem - 1), filtra: false, aoMudar: dizer }).el);
      }
      ateQual.hidden = !ateQual.childElementCount;
      pronto.disabled = !escolhidos.size;
    };
    return [botaoDoTitulo(t, { apoio, aoTocar }), ateQual];
  }

  const el = abrirLista({ titulo: "O que você viu?", texto, s, nome, foraDaLista: "O que não está, procure pela lupa e toque em Já vi.", naLinha, botoes: [pronto, nada] });
}

/** "2. O voo", ou só "Episódio 2", quando ninguém sabe o nome dele. */
function nomeDo(t, episodio, sobre) {
  const numero = numeroDo(t, episodio);
  return sobre?.nome && !/^epis[óo]dio \d+$/i.test(sobre.nome) ? `${numero}. ${sobre.nome}` : `Episódio ${numero}`;
}

/**
 * Pergunta em que ponto de `t` ela está, começando do que se sabe: o `episodio`, na série, e quanto já `passou` dele, em ms, a não ser
 * que a própria TV diga isso (null). O `aoDizer` recebe o episódio e, só se ela mexeu nele, o tempo.
 */
function perguntarOnde(t, { texto, episodio, passou, aoDizer }) {
  const contados = passou === null ? null : Math.floor(passou / UM_MINUTO);
  let minutos = contados;
  const daVez = episodio && { ...episodio };

  const temporadas = daVez && seletor({
    rotulo: "Temporada", filtra: false, opcoes: t.porTemporada.map(([temporada]) => [String(temporada), `Temporada ${temporada}`]), valor: String(daVez.temporada),
    aoMudar(temporada) {
      Object.assign(daVez, { temporada: Number(temporada), episodio: 1 });
      oferecer();
    },
  });
  const episodios = daVez && seletor({ rotulo: "Episódio", filtra: false, opcoes: [["", ""]], aoMudar(numero) {
    daVez.episodio = Number(numero);
    oferecer();
  } });
  const jaPassou = contados !== null && seletor({ rotulo: "Quanto já passou", filtra: false, opcoes: [["", ""]], aoMudar: (m) => (minutos = Number(m)) });

  /** O que dá para dizer do que está escolhido: quem quase acabou já viu, e o episódio mais curto não tem tantos minutos. */
  function oferecer() {
    if (daVez) {
      const nomes = temporadaDe(t, daVez.temporada);
      episodios.oferecer(daTemporada(t, daVez.temporada).map((e) => [String(e.episodio), nomeDo(t, e, nomes?.[e.episodio - 1])]), String(daVez.episodio));
    }
    if (!jaPassou) return;
    const inteiro = tempoDe(t, daVez) / UM_MINUTO;
    const cabem = Array.from({ length: Math.ceil((inteiro * PARTE_VISTA) / DE_CINCO) }, (_, i) => i * DE_CINCO);
    if (contados < inteiro && !cabem.includes(contados)) cabem.push(contados);
    if (!cabem.includes(minutos)) minutos = Math.max(...cabem.filter((m) => m < minutos));
    jaPassou.oferecer(cabem.sort((a, b) => a - b).map((m) => [String(m), m ? duracao(m) : "Começou agora"]), String(minutos));
  }

  const campo = (rotulo, { el: oSeletor }) => h("label", null, rotulo, oSeletor);
  oferecer();
  const el = abrirPorCima({ classe: "em-que-ponto", titulo: daVez ? "Em qual episódio você está?" : "Quanto já passou do filme?", aoFechar: ouvir(oferecer) },
    h("div", { class: "rolo" }, tituloParado(t, texto), h("div", { class: "formulario" },
      daVez && t.porTemporada.length > 1 && campo("Temporada", temporadas), daVez && campo("Episódio", episodios), jaPassou && campo("Quanto já passou", jaPassou))),
    h("footer", null, h("button", { type: "button", class: "botao forte grande", onclick: () => {
      el.close();
      aoDizer(daVez, minutos === contados ? undefined : minutos * UM_MINUTO);
    } }, "Pronto")));
}

/** Diz que a conta é do que ela escolheu ou, se ela pulou episódios, pergunta por eles. */
function confirmar(t, episodio, aoMarcarOsDeAntes) {
  if (!episodio || !perguntarDosDeAntes(t, episodio, aoMarcarOsDeAntes)) avisar(`Certo, estou contando ${episodio ? `o ${sigla(t, episodio)}` : t.titulo}.`);
}

/** Ela diz em que ponto está da série `t`: a TV quase nunca diz o episódio, e o que se está contando pode ser só um palpite. */
export function dizerOEpisodio(t) {
  const naTv = naTvAgora()?.id === t.id ? naTvAgora() : null;
  const { de, ...vez } = vendoEste(t) || { ...andamento(t).proximo, de: Date.now() };
  const { temporada, episodio, solto, visto } = naTv?.daVez || { ...vez, visto: Date.now() - de };
  perguntarOnde(t, {
    texto: naTv?.aberto?.texto || `Estou contando o ${sigla(t, { temporada, episodio })}.`, episodio: { temporada, episodio }, passou: visto,
    aoDizer(qual, ja) {
      const outro = { ...qual, solto };
      trocarEpisodio(t, outro, { ja });
      confirmar(t, outro);
    },
  });
}

/**
 * Pergunta o que ela está vendo no streaming `s`, em que a TV entrou na hora `de`: o título e, depois, em que ponto dele. Dali em
 * diante o ajudante conta e marca sozinho, como no Vamos assistir.
 */
function perguntarOQueVe({ n, s, nome, de, texto }) {
  const aoEscolher = (t) => () => {
    const { proximo } = andamento(t);
    const desdeQueEscolheu = Math.max(0, Date.now() - de - ESCOLHENDO);
    // Quem está ali há mais tempo do que isto dura já viu outra coisa antes.
    const passou = desdeQueEscolheu < tempoDe(t, proximo) * PARTE_VISTA ? desdeQueEscolheu - (desdeQueEscolheu % (DE_CINCO * UM_MINUTO)) : 0;
    perguntarOnde(t, { texto, episodio: proximo, passou, aoDizer(episodio, ja = passou) {
      el.close();
      foiVerNaTv(t, { episodio, ja, n });
      confirmar(t, episodio, () => responderDaTv({ n, resposta: "era", marcou: "tudo" }));
    } });
  };
  const el = abrirLista({
    titulo: "O que você está vendo?", texto, s, nome, foraDaLista: "O que não está, procure pela lupa e toque em Vamos assistir.",
    naLinha: (t, apoio) => botaoParaOTitulo(t, { apoio, aoTocar: aoEscolher(t) }),
    botoes: h("button", { type: "button", class: "botao largo", onclick: () => el.close() }, "Agora não"),
  });
}

/** Pergunta o que ela está vendo na TV ou diz por que não há o que perguntar. */
export function dizerOQueVe() {
  const lugar = lugarDeAgora();
  if (lugar) return perguntarOQueVe(lugar);
  // O que ele já acompanha está no alto da lista.
  if (naTvAgora()) return;
  const aberto = abertoNaTv();
  avisar(aberto ? `Nada da sua lista está ${noServico(aberto.s, aberto.nome)}. Procure o título pela lupa e toque em Vamos assistir.` : "Não vi nenhum streaming aberto na TV agora.");
}
