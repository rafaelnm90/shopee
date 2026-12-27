/**
 * O Sorteio automático na TV (mistura.js), nas telas: o botão que o abre e a tela dele, com as séries que entram, as que ficam de fora e
 * por quê, o que falta para a TV e o botão que começa.
 */

import { abrirAjudante, ajudantes, passaNaTv, temAjudante } from "./ajudante.js";
import { avisar, h, icone, plural, trocarFilhos } from "./base.js";
import { sigla } from "./episodios.js";
import { ordenar, parteDaLista } from "./filtros.js";
import { MAIS_SERIES, comoEntra, escolherSeries, nestaMistura, pedirOsTempos, sortearFila } from "./mistura.js";
import { ouvir } from "./nucleo.js";
import { chaveDoAleatorio, explicar, recadoVivo } from "./pecas.js";
import { abrirPorCima, botaoDoTitulo, tituloParado } from "./por_cima.js";
import { dadosDoServico } from "./servicos.js";
import { misturar } from "./vendo.js";

const NOME = "Sorteio automático na TV";

/** O botão que abre o sorteio automático. O `apoio`, embaixo do nome, diz o que vai acontecer: só pelo nome, ninguém adivinha. */
export const botaoDoAutomatico = (apoio, aoTocar) => h("button", { type: "button", class: "botao largo do-automatico", "aria-label": NOME, "aria-description": apoio, onclick: aoTocar },
  icone("catalogos"), h("span", { class: "linha-texto" }, h("strong", null, NOME), h("span", { class: "apoio" }, apoio)));

const aosAjustes = (rotulo) => h("a", { class: "botao", href: "#ajustes" }, rotulo);

/**
 * O que falta para a TV passar os episódios: o ajudante ou, nele, uma TV que deixe, ou a versão que abre na Fire TV que ele já olha.
 * Null é que está tudo pronto.
 */
function oQueFalta() {
  const { ligados, daqui } = ajudantes();
  if (!ligados.length) return { ajudante: true };
  if (passaNaTv()) return null;
  const naFire = ligados.find(({ tipo }) => tipo?.includes("fire"));
  return { daqui: Boolean(daqui), nome: (naFire || ligados[0]).nome, velho: Boolean(naFire) };
}

const recadoDoQueFalta = () => recadoVivo(({ ajudante, velho, daqui, nome }) => {
  if (ajudante) return [h("p", null, "Quem abre os episódios na TV é o ajudante, um aplicativo pequeno para o celular, e ele ainda não está ligado."), h("div", { class: "botoes" }, aosAjustes("Ligar o ajudante"))];
  const oAjudante = `o ajudante${daqui ? "" : ` no ${nome}`}`;
  return [
    h("p", null, velho ? `Quem abre os episódios na sua Fire TV é a versão nova do ajudante. Abra ${oAjudante}: ele se atualiza sozinho.`
      : `Só a Google TV e a Fire TV deixam o celular abrir um episódio nelas, e o ajudante ainda não conhece a sua. Com ela ligada e o celular no mesmo Wi-Fi, abra ${oAjudante} e toque em Pôr outra TV.`),
    daqui && h("div", { class: "botoes" }, h("button", { type: "button", class: "botao", onclick: abrirAjudante }, "Abrir o ajudante")),
  ];
});

/**
 * Abre a tela do sorteio automático entre os `titulos`, que são do `topico` ou, sem ele, da lista inteira. O `primeiro`, {t, episodio}, é
 * o que a pessoa já sorteou: a TV começa por ele. Com o episódio `aleatorio`, que ela já pediu no sorteio, a chave dele vem ligada.
 */
export function abrirMistura({ topico = "", titulos, aleatorio = false, primeiro = null }) {
  const paraVer = ordenar(titulos, "recentes").filter((t) => parteDaLista(t) === "quero");
  const filmes = paraVer.filter((t) => t.tipo === "filme").length;
  const primeira = primeiro?.t;
  const { series, de } = escolherSeries(paraVer.filter((t) => t.tipo === "serie"), { primeira, aoAcaso: aleatorio });
  /** As de que já se perguntou, as respostas que chegaram, pelo id, e as que a pessoa apagou. */
  const perguntadas = new Set();
  const respostas = new Map();
  const apagadas = new Set();
  const comoFica = (t) => nestaMistura(t, { resposta: respostas.get(t.id), aoAcaso: aleatorio, primeiro: t.id === primeira?.id && primeiro.episodio });
  const acesas = () => series.map(comoFica).filter((serie) => serie?.episodios && !apagadas.has(serie.t.id));

  /** A que a pessoa sorteou não pode passar: isso vem no alto, para ela não ver a TV começar por outra sem saber o porquê. */
  const semEla = h("p", { class: "sem-ela", role: "status", hidden: true });
  const oQueFaz = h("p");
  const falta = recadoDoQueFalta();
  const linhas = new Map(series.map((t) => [t.id, h("li")]));
  const entram = h("ul", { "aria-label": "Entram no sorteio" });
  const nenhuma = h("p", { hidden: true }, "Nenhuma destas séries pode passar agora.");
  const deFora = h("ul", { "aria-label": "Ficam de fora" });
  const ajustar = aosAjustes("Abrir os ajustes");
  const fora = h("div", { class: "ficam-de-fora" }, h("h3", { class: "divisa" }, "Ficam de fora"), deFora, ajustar,
    filmes > 0 && h("p", { class: "apoio" }, `${plural(filmes, "filme", "filmes")}: o sorteio automático é só de episódios.`));
  const comecar = h("button", { type: "button", class: "botao forte grande", onclick: () => {
    const fila = sortearFila(acesas(), { primeira: primeira?.id });
    el.close();
    misturar({ topico, fila }).catch((erro) => avisar(explicar(erro)));
  } }, icone("catalogos"), "Começar na TV");
  const chave = chaveDoAleatorio({ ligada: aleatorio, aoMudar(ligada) {
    aleatorio = ligada;
    series.forEach(escrever);
    arrumar();
  } });

  function linhaDaSerie(t) {
    const { episodios, porque } = comoFica(t) || { porque: "Procurando os episódios…" };
    if (!episodios) return tituloParado(t, porque);
    const [{ lugar, ...este }] = episodios;
    const quais = t.id === primeira?.id ? `Começo pelo ${sigla(t, este)}` : aleatorio ? plural(episodios.length, "episódio por ver", "episódios por ver") : `A partir do ${sigla(t, este)}`;
    return botaoDoTitulo(t, { aceso: !apagadas.has(t.id), apoio: `${quais} · ${dadosDoServico(lugar.s).nome}`, aoTocar(entra) {
      apagadas[entra ? "delete" : "add"](t.id);
      atualizar();
    } });
  }
  const escrever = (t) => linhas.get(t.id).replaceChildren(linhaDaSerie(t));

  function atualizar() {
    falta.mostrar(oQueFalta());
    comecar.disabled = Boolean(oQueFalta()) || !series.every(comoFica) || !acesas().length;
    const porque = primeira && comoFica(primeira)?.porque;
    semEla.hidden = !porque;
    semEla.textContent = porque ? `${primeira.titulo} fica de fora: ${porque[0].toLowerCase()}${porque.slice(1)}${temAjudante() ? " Para ver só este, volte e toque em Vamos assistir." : ""}` : "";
    const comecaPorEla = primeira && !apagadas.has(primeira.id) && !porque;
    oQueFaz.textContent = `${comecaPorEla ? `Começo por ${primeira.titulo}. Quando o episódio acaba,` : "Quando um episódio acaba na TV,"} sorteio outra série ${topico ? `de ${topico}` : "da sua lista"
    } e abro o dela sozinho, no streaming em que ela estiver.${aleatorio ? "" : " Cada uma continua de onde você parou."}`;
  }

  /** Cada linha na lista dela: a das que entram, com as que ainda não se sabe, ou a das que ficam de fora. */
  function arrumar() {
    const semLugar = series.filter((t) => comoFica(t)?.porque);
    const asLinhas = (quais) => quais.map(({ id }) => linhas.get(id));
    trocarFilhos(entram, asLinhas(series.filter((t) => !semLugar.includes(t))));
    trocarFilhos(deFora, asLinhas(semLugar));
    fora.hidden = !semLugar.length && !filmes;
    ajustar.hidden = !semLugar.some((t) => comoFica(t).nosAjustes);
    entram.hidden = !entram.children.length;
    nenhuma.hidden = !entram.hidden;
    atualizar();
    perguntar();
    if (series.every(comoFica) && acesas().length) pedirOsTempos(acesas());
  }

  /** Pergunta pelas que ainda podem entrar, uma vez cada. A chave muda quais são. */
  function perguntar() {
    for (const t of series.filter((t) => !comoFica(t) && !perguntadas.has(t.id))) {
      perguntadas.add(t.id);
      comoEntra(t).then((resposta) => {
        respostas.set(t.id, resposta);
        escrever(t);
        arrumar();
      });
    }
  }

  const parar = ouvir(atualizar);
  const el = abrirPorCima({ classe: "dos-titulos", titulo: NOME, aoFechar: parar },
    semEla, oQueFaz,
    h("div", { class: "rolo" }, falta.el, chave.el,
      de > 0 && h("p", { class: "apoio" }, `Você tem ${de} séries que podem passar. Para agora, tirei ${MAIS_SERIES} delas ao acaso.`),
      entram, nenhuma, fora,
      h("p", { class: "apoio" }, "Dica: no seu perfil do streaming, desligue a reprodução automática do próximo episódio. Sem isso, ele pode aparecer por alguns segundos antes do sorteado.")),
    h("footer", null, comecar));
  series.forEach(escrever);
  arrumar();
}
