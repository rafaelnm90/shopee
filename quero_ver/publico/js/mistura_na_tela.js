/** A tela da mistura (mistura.js): as séries do tópico que entram, as que ficam de fora e por quê, o que falta para a TV, e o botão que começa. */

import { abreNaTv, abrirAjudante, ajudantes } from "./ajudante.js";
import { avisar, h, icone, plural } from "./base.js";
import { sigla } from "./episodios.js";
import { ordenar, parteDaLista } from "./filtros.js";
import { comoEntra, pedirOsTempos, sortearFila } from "./mistura.js";
import { ouvir } from "./nucleo.js";
import { explicar, recadoVivo } from "./pecas.js";
import { abrirPorCima, botaoDoTitulo, tituloParado } from "./por_cima.js";
import { dadosDoServico } from "./servicos.js";
import { doTopico } from "./topicos.js";
import { misturar } from "./vendo.js";

const aosAjustes = (rotulo) => h("a", { class: "botao", href: "#ajustes" }, rotulo);

/** O que falta para a TV passar a mistura: o ajudante ou, nele, uma TV que deixe. Null é que está tudo pronto. */
function oQueFalta() {
  const { ligados, daqui } = ajudantes();
  if (!ligados.length) return { ajudante: true };
  return abreNaTv() ? null : { daqui: Boolean(daqui), nome: ligados[0].nome };
}

const recadoDoQueFalta = () => recadoVivo(({ ajudante, daqui, nome }) => ajudante
  ? [h("p", null, "Quem abre os episódios na TV é o ajudante, um aplicativo pequeno para o celular, e ele ainda não está ligado."), h("div", { class: "botoes" }, aosAjustes("Ligar o ajudante"))]
  : [
    h("p", null, `Só a TV com Google TV deixa o celular abrir um episódio nela, e o ajudante ainda não conhece a sua. Com ela ligada e o celular no mesmo Wi-Fi, abra o ajudante${daqui ? "" : ` no ${nome}`} e toque em Pôr outra TV.`),
    daqui && h("div", { class: "botoes" }, h("button", { type: "button", class: "botao", onclick: abrirAjudante }, "Abrir o ajudante")),
  ]);

export function abrirMistura(topico) {
  const paraVer = ordenar(doTopico(topico), "recentes").filter((t) => parteDaLista(t) === "quero");
  const series = paraVer.filter((t) => t.tipo === "serie");
  const filmes = paraVer.length - series.length;
  /** Como cada série fica, pelo id, assim que se sabe; e as que a pessoa apagou. */
  const respostas = new Map();
  const apagadas = new Set();
  const acesas = () => [...respostas.values()].filter(({ t, episodios }) => episodios && !apagadas.has(t.id));

  const falta = recadoDoQueFalta();
  const linhas = new Map(series.map((t) => [t.id, h("li", null, tituloParado(t, "Procurando os episódios…"))]));
  const entram = h("ul", { "aria-label": "Entram na mistura" }, ...linhas.values());
  const nenhuma = h("p", { hidden: true }, "Nenhuma série deste tópico pode passar agora.");
  const deFora = h("ul", { "aria-label": "Ficam de fora" });
  const ajustar = aosAjustes("Abrir os ajustes");
  const fora = h("div", { class: "ficam-de-fora", hidden: !filmes }, h("h3", { class: "divisa" }, "Ficam de fora"), deFora, ajustar,
    filmes > 0 && h("p", { class: "apoio" }, `${plural(filmes, "filme", "filmes")}: a mistura é só de episódios.`));
  const comecar = h("button", { type: "button", class: "botao forte grande", onclick: () => {
    const fila = sortearFila(acesas());
    el.close();
    misturar({ topico, fila }).catch((erro) => avisar(explicar(erro)));
  } }, icone("catalogos"), "Começar na TV");

  function linhaDaSerie({ t, episodios, porque }) {
    if (!episodios) return tituloParado(t, porque);
    const [{ lugar, ...primeiro }] = episodios;
    return botaoDoTitulo(t, { aceso: true, apoio: `A partir do ${sigla(t, primeiro)} · ${dadosDoServico(lugar.s).nome}`, aoTocar(entra) {
      apagadas[entra ? "delete" : "add"](t.id);
      atualizar();
    } });
  }

  function atualizar() {
    falta.mostrar(oQueFalta());
    comecar.disabled = Boolean(oQueFalta()) || respostas.size < series.length || !acesas().length;
  }

  async function perguntar(t) {
    const resposta = await comoEntra(t);
    respostas.set(t.id, resposta);
    linhas.get(t.id).replaceChildren(linhaDaSerie(resposta));
    const semLugar = series.filter(({ id }) => respostas.get(id)?.porque);
    deFora.replaceChildren(...semLugar.map(({ id }) => linhas.get(id)));
    fora.hidden = !semLugar.length && !filmes;
    ajustar.hidden = !semLugar.some(({ id }) => respostas.get(id).nosAjustes);
    entram.hidden = !entram.children.length;
    nenhuma.hidden = !entram.hidden;
    atualizar();
    if (respostas.size === series.length && acesas().length) pedirOsTempos(acesas());
  }

  ajustar.hidden = true;
  const parar = ouvir(atualizar);
  const el = abrirPorCima({ classe: "dos-titulos", titulo: "Misturar na TV", aoFechar: parar },
    h("p", null, `Sorteio um episódio de ${topico} atrás do outro: quando um acaba na TV, abro o seguinte sozinho. Cada série continua de onde você parou.`),
    h("div", { class: "rolo" }, falta.el, entram, nenhuma, fora,
      h("p", { class: "apoio" }, "Dica: no seu perfil do streaming, desligue a reprodução automática do próximo episódio. Sem isso, ele pode aparecer por alguns segundos antes do sorteado.")),
    h("footer", null, comecar));
  atualizar();
  series.forEach(perguntar);
}
