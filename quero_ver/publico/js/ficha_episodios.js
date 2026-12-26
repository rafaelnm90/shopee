/**
 * Os episódios na ficha de uma série: o da vez, com um toque para dizer que viu, e a lista das temporadas, em que a pessoa
 * mostra onde está, ou diz qual episódio está vendo. Só existe para a série de que se sabem os episódios, e isso vem do TMDB.
 */

import { avisosAgora } from "./avisos.js";
import { avisar, duracao, h, hoje, icone, plural } from "./base.js";
import { andamento, daTemporada, mesmoEpisodio, numeroDo, pulados, quemViu, sigla } from "./episodios.js";
import { marcarEpisodios, naLista, temporadaDe } from "./nucleo.js";
import { avisarEpisodios, quandoSai, seletor, viEpisodio } from "./pecas.js";
import { trocarEpisodio, vendoEste } from "./vendo.js";

/** A temporada comprida, de novela ou de anime, vem em pedaços deste tamanho: inteira, não acabaria mais de rolar. */
const POR_PARTE = 50;
/** Quantos episódios já marcados para sair aparecem no fim da temporada que está no ar. */
const POR_SAIR = 3;

const partesDe = (t) => t.porTemporada.flatMap(([temporada, quantos]) =>
  Array.from({ length: Math.ceil(quantos / POR_PARTE) }, (_, i) => daTemporada(t, temporada).slice(i * POR_PARTE, (i + 1) * POR_PARTE)));

/** O tempo do episódio e, no dia dele, que estreia hoje: do streaming que não espera a noite, ninguém diz a hora. */
const dadosDo = (sobre) => [duracao(sobre?.minutos), sobre?.estreia === hoje() && "estreia hoje"].filter(Boolean);

/** Uma parte se chama pelo primeiro episódio dela. */
const chaveDa = ([{ temporada, episodio }]) => `${temporada}-${episodio}`;

export function criarEpisodios() {
  let t = null;
  let aberta = false;
  /** A parte que a pessoa escolheu; sem escolha, a do episódio da vez. */
  let escolhida = "";
  let listada = "";
  /** Para onde a tela volta quando a pessoa disser qual episódio está vendo; null é que ela não está dizendo. */
  let voltarPara = null;

  const daVez = h("div", { class: "da-vez" });
  const partes = seletor({ rotulo: "Temporada", opcoes: [["", ""]], filtra: false, aoMudar: (chave) => {
    escolhida = chave;
    desenhar();
  } });
  const todos = h("button", { type: "button", class: "botao", onclick: () => (voltarPara ? acabarDeEscolher() : marcarParte()) });
  const linhas = h("ul", { class: "episodios" });
  const temporadas = h("div", { class: "temporadas", hidden: true }, h("div", { class: "temporadas-cabeca" }, partes.el, todos), linhas);
  const abrir = h("button", { type: "button", class: "botao largo", "aria-expanded": "false", onclick: () => {
    aberta = !aberta;
    desenhar();
  } }, "Ver os episódios");
  const el = h("section", { class: "dos-episodios", hidden: true }, h("h2", null, "Episódios"), daVez, abrir, temporadas);

  /** Marca e, quando a pessoa pulou para a frente, pergunta dos que ficaram para trás: quem viu o 8 quase sempre viu o 7. */
  function marcar(quais, viu) {
    const resultado = marcarEpisodios(t, quais, viu);
    const deAntes = viu ? pulados(naLista(t), quais[0]) : [];
    if (deAntes.length) avisar(deAntes.length === 1 ? "Viu também o de antes?" : `Viu também os ${deAntes.length} de antes?`, ["Vi", () => marcar(deAntes, true)]);
    else avisarEpisodios(t, resultado);
  }

  /** A lista fica só para a pessoa tocar no episódio que está vendo, e depois a tela volta ao que era. */
  function escolherOutro() {
    const tela = el.closest("[role=dialog]");
    voltarPara = { tela, rolado: tela.scrollTop, aberta };
    aberta = true;
    desenhar();
    el.scrollIntoView();
    partes.el.querySelector("select").focus({ preventScroll: true });
  }

  function acabarDeEscolher(episodio) {
    const { tela, rolado, aberta: antes } = voltarPara;
    voltarPara = null;
    aberta = antes;
    escolhida = "";
    if (episodio) {
      trocarEpisodio(t, episodio);
      avisar(`Contando o ${sigla(t, episodio)}.`);
    }
    desenhar();
    tela.scrollTop = rolado;
  }

  const aEscolhida = (asPartes) => asPartes.find((parte) => chaveDa(parte) === partes.valor());

  function marcarParte() {
    const parte = aEscolhida(partesDe(t));
    const viu = quemViu(t);
    marcar(parte.every(viu) ? parte : parte.filter((e) => !viu(e)), !parte.every(viu));
  }

  function desenharDaVez({ total, vistos, proximo }) {
    if (voltarPara) return daVez.replaceChildren(h("p", { class: "linha-texto" }, h("strong", null, "Qual você está vendo?"), h("span", { class: "apoio" }, "Escolha a temporada e toque no episódio.")));
    const quantos = vistos ? `Você viu ${vistos} de ${total}` : plural(total, "episódio", "episódios");
    if (!proximo) {
      const vem = t.terminou ? "A série acabou."
        : `${t.proximoEm >= hoje() ? `O próximo sai ${quandoSai(t)}.` : "Ainda não há data para o próximo."} Quando ele sair, ${avisosAgora() === "ligados" ? "o celular avisa e " : ""}ela volta sozinha para Assistindo, no alto da lista.`;
      return daVez.replaceChildren(h("p", { class: "linha-texto" }, h("strong", null, total === 1 ? "Você viu o episódio que saiu" : `Você viu os ${total} episódios`), h("span", { class: "apoio" }, vem)));
    }
    const sobre = temporadaDe(t, proximo.temporada)?.[proximo.episodio - 1];
    daVez.replaceChildren(
      h("p", { class: "linha-texto" },
        h("span", { class: "apoio" }, vistos ? "O próximo é o" : "Comece pelo"),
        h("strong", null, h("b", null, sigla(t, proximo)), sobre?.nome && ` ${sobre.nome}`),
        // Cada dado fica inteiro na linha: "10 de 186" não se parte no meio.
        h("span", { class: "apoio" }, [...dadosDo(sobre), quantos].map((dado) => dado.replaceAll(" ", "\u00a0")).join(" · "))),
      h("button", { type: "button", class: "botao", onclick: () => viEpisodio(t, proximo) }, icone("olho"), "Vi este"),
      h("span", { class: "quanto-viu", "aria-hidden": "true", estilo: { "--viu": `${(vistos / total) * 100}%` } }));
  }

  /** O nome da parte no seletor, com quanto dela a pessoa viu. */
  function nomeDa(parte, viu) {
    const { temporada } = parte[0];
    if (daTemporada(t, temporada).length > POR_PARTE) return `T${temporada} · ${numeroDo(t, parte[0])} a ${numeroDo(t, parte.at(-1))}`;
    const vistos = parte.filter(viu).length;
    return `Temporada ${temporada}${vistos === parte.length ? " · vista" : vistos ? ` · ${vistos} de ${parte.length}` : ""}`;
  }

  function linhaDo(episodio, sobre) {
    const nome = sobre?.nome || `Episódio ${numeroDo(t, episodio)}`;
    const dados = dadosDo(sobre).join(" · ");
    const botao = h("button", { type: "button", class: "episodio", "aria-label": `${sigla(t, episodio)}, ${nome}`, onclick: () => (voltarPara ? acabarDeEscolher(episodio) : marcar([episodio], botao.getAttribute("aria-pressed") !== "true")) },
      h("span", { class: "episodio-numero" }, String(numeroDo(t, episodio))),
      h("span", { class: "linha-texto" }, h("strong", null, nome), dados && h("span", { class: "apoio" }, dados)),
      h("span", { class: "bolinha" }, icone("feito")));
    return h("li", null, botao);
  }

  const linhaPorSair = (episodio, sobre) => h("li", { class: "por-sair" },
    h("span", { class: "episodio-numero" }, String(numeroDo(t, episodio))),
    h("span", { class: "linha-texto" }, h("strong", null, sobre.nome || `Episódio ${numeroDo(t, episodio)}`), h("span", { class: "apoio" }, sobre.estreia ? `Sai ${quandoSai({ ...t, proximoEm: sobre.estreia })}` : "Ainda sem data")));

  function desenharTemporadas({ proximo }) {
    const viu = quemViu(t);
    const asPartes = partesDe(t);
    const daqui = (voltarPara && vendoEste(t)) || proximo;
    const temODaqui = (parte) => parte.some((e) => mesmoEpisodio(e, daqui));
    partes.oferecer(asPartes.map((parte) => [chaveDa(parte), nomeDa(parte, viu)]), escolhida || chaveDa(asPartes.find(temODaqui) || asPartes.at(-1)));
    // Quem marca o último da temporada continua nela, até escolher outra.
    escolhida = partes.valor();
    const parte = aEscolhida(asPartes);
    const { temporada, episodio } = parte.at(-1);
    const nomes = temporadaDe(t, temporada);
    todos.replaceChildren(voltarPara ? "Não trocar" : parte.every(viu) ? "Desmarcar" : "Vi todos");
    const lista = `${t.id}|${chaveDa(parte)}|${parte.length}|${Boolean(nomes)}`;
    if (lista !== listada) {
      listada = lista;
      const ultima = asPartes.at(-1) === parte && !t.terminou;
      linhas.replaceChildren(...parte.map((e) => linhaDo(e, nomes?.[e.episodio - 1])),
        ...(ultima ? (nomes || []).slice(episodio, episodio + POR_SAIR).map((sobre, i) => linhaPorSair({ temporada, episodio: episodio + 1 + i }, sobre)) : []));
    }
    parte.forEach((e, i) => {
      const botao = linhas.children[i].firstChild;
      if (voltarPara) botao.removeAttribute("aria-pressed");
      else botao.setAttribute("aria-pressed", String(viu(e)));
    });
  }

  function desenhar() {
    const agora = andamento(t);
    desenharDaVez(agora);
    abrir.hidden = Boolean(voltarPara);
    abrir.setAttribute("aria-expanded", String(aberta));
    abrir.replaceChildren(aberta ? "Esconder os episódios" : "Ver os episódios");
    temporadas.hidden = !aberta;
    temporadas.classList.toggle("escolhendo", Boolean(voltarPara));
    if (aberta) desenharTemporadas(agora);
  }

  return {
    el,
    escolherOutro,
    /** Mostra os da série que está na ficha; outra série começa com a lista fechada. */
    mostrar(novo) {
      if (novo?.id !== t?.id) {
        aberta = false;
        escolhida = "";
        voltarPara = null;
      }
      t = novo;
      el.hidden = !t?.porTemporada;
      if (!el.hidden) desenhar();
    },
  };
}
