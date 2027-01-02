/**
 * O Sorteio automático na TV (mistura.js), nas telas: a chave que o liga, igual no Sortear e na página de um tópico, o que falta para a
 * TV e a tela das séries que entram, com o porquê das que ficam de fora. Ligado, o Vamos assistir do que saiu no Sortear deixa a TV
 * seguindo sozinha; desligado no meio, ela acaba o episódio em que está (README.md, Decisões do Rafael).
 */

import { abrirAjudante, ajudantes, naTvAgora, passaNaTv, soEsteNaTv } from "./ajudante.js";
import { avisar, h, plural, trocarFilhos } from "./base.js";
import { sigla } from "./episodios.js";
import { MAIS_SERIES } from "./mistura.js";
import { mudou, ouvir } from "./nucleo.js";
import { explicar, ligaDesliga, recadoVivo } from "./pecas.js";
import { abrirPorCima, botaoDoTitulo, tituloParado } from "./por_cima.js";
import { dadosDoServico } from "./servicos.js";
import { mesmoTopico } from "./titulo.js";
import { misturar } from "./vendo.js";

/** A pessoa ligou a chave, e a TV ainda não começou. Ela está sempre desligada quando o app abre, e volta a ficar quando a TV acaba. */
let ligado = false;
/** Já se mandou a TV começar. Até ela começar, a chave continua valendo, para o que a pessoa sortear no lugar. */
let mandou = false;
ouvir(() => {
  const agora = naTvAgora();
  if (mandou && agora?.mistura && agora.comecou) ligado = mandou = false;
});

/** O que a TV passa sozinha agora, se saiu deste `topico` ou, com "", da lista inteira. */
export function passandoSozinha(topico) {
  const agora = naTvAgora();
  return agora?.mistura && mesmoTopico(agora.mistura.topico, topico) ? agora : null;
}

/** Se ele está ligado neste `topico`: para o que vai sair, ou porque a TV já está nele. */
export const automaticoLigado = (topico) => ligado || Boolean(passandoSozinha(topico));

/** Liga ou desliga. Com a TV já nele, ela acaba o episódio em que está, e nenhum outro entra depois. */
export function ligarAutomatico(sim, topico) {
  const passando = sim ? null : passandoSozinha(topico);
  ligado = sim;
  if (passando) soEsteNaTv();
  if (passando?.comecou) avisar("Desliguei. O episódio que está na TV segue contando até o fim.");
  mudou();
}

/** Manda a TV começar pelo título `t` e seguir pela `fila` (montarMistura). Quando ela começar, é ela que diz se ele está ligado. */
export function comecarNaTv({ topico, t, fila }) {
  mandou = true;
  misturar({ topico, t, fila }).catch((erro) => avisar(explicar(erro)));
}

/** A chave, {el, arrumar}. O `topico()` é o de agora, e o `aoMudar(ligada)`, o que mais a tela faz. */
export function chaveDoAutomatico({ topico, aoMudar = () => {} }) {
  const chave = ligaDesliga({ nome: "Sorteio automático na TV", apoio: "Acaba um episódio, começa o de outra série.", aoMudar(ligada) {
    ligarAutomatico(ligada, topico());
    aoMudar(ligada);
  } });
  return { el: chave.el, arrumar: () => chave.marcar(automaticoLigado(topico())) };
}

const aosAjustes = (rotulo) => h("a", { class: "botao", href: "#ajustes" }, rotulo);

/**
 * O que falta para a TV passar os episódios: o ajudante ou, nele, uma TV que deixe, ou a versão que abre na Fire TV que ele já olha.
 * Null é que está tudo pronto.
 */
export function faltaNaTv() {
  const { ligados, daqui } = ajudantes();
  if (!ligados.length) return { ajudante: true };
  if (passaNaTv()) return null;
  const naFire = ligados.find(({ tipo }) => tipo?.includes("fire"));
  return { daqui: Boolean(daqui), nome: (naFire || ligados[0]).nome, velho: Boolean(naFire) };
}

export const recadoDoQueFalta = () => recadoVivo(({ ajudante, velho, daqui, nome }) => {
  if (ajudante) return [h("p", null, "Quem abre os episódios na TV é o ajudante, um aplicativo pequeno para o celular, e ele ainda não está ligado."), h("div", { class: "botoes" }, aosAjustes("Ligar o ajudante"))];
  const oAjudante = `o ajudante${daqui ? "" : ` no ${nome}`}`;
  return [
    h("p", null, velho ? `Quem abre os episódios no seu Fire TV é a versão nova do ajudante. Abra ${oAjudante}: ele se atualiza sozinho.`
      : `Só a Google TV e o Fire TV deixam o celular abrir um episódio neles, e o ajudante ainda não conhece a sua. Com ela ligada e o celular no mesmo Wi-Fi, abra ${oAjudante} e toque em Pôr outra TV.`),
    daqui && h("div", { class: "botoes" }, h("button", { type: "button", class: "botao", onclick: abrirAjudante }, "Abrir o ajudante")),
  ];
});

/**
 * Abre a tela das séries da `mistura` (montarMistura), do `topico` ou, sem ele, da lista inteira. A que já saiu no sorteio fica: a TV
 * começa por ela. Os `filmes` são quantos a pessoa quer ver e não entram.
 */
export function abrirAsSeries({ mistura, topico, aleatorio, filmes }) {
  const aPrimeira = () => mistura.primeira();
  const oQueFaz = h("p");
  const entram = h("ul", { "aria-label": "Entram no sorteio" });
  const nenhuma = h("p", { hidden: true }, "Nenhuma destas séries pode passar agora.");
  const deFora = h("ul", { "aria-label": "Ficam de fora" });
  const ajustar = aosAjustes("Abrir os ajustes");
  const fora = h("div", { class: "ficam-de-fora" }, h("h3", { class: "divisa" }, "Ficam de fora"), deFora, ajustar,
    filmes > 0 && h("p", { class: "apoio" }, `${plural(filmes, "filme", "filmes")}: o sorteio automático é só de episódios.`));
  const linhas = new Map();

  function linhaDaSerie(t) {
    const { episodios, porque } = mistura.comoFica(t) || { porque: "Procurando os episódios…" };
    if (!episodios) return tituloParado(t, porque);
    const [{ lugar, ...este }] = episodios;
    const onde = dadosDoServico(lugar.s).nome;
    if (t.id === aPrimeira()) return tituloParado(t, `Começo pelo ${sigla(t, este)} · ${onde}`);
    const quais = aleatorio ? plural(episodios.length, "episódio por ver", "episódios por ver") : `A partir do ${sigla(t, este)}`;
    return botaoDoTitulo(t, { aceso: !mistura.apagada(t), apoio: `${quais} · ${onde}`, aoTocar: (entra) => mistura.apagar(t, !entra) });
  }

  /** Cada linha na lista dela: a das que entram, com as que ainda não se sabe, ou a das que ficam de fora. */
  function arrumar() {
    const series = mistura.series();
    for (const t of series) if (!linhas.has(t.id)) escrever(t);
    const semLugar = series.filter((t) => mistura.comoFica(t)?.porque);
    const asLinhas = (quais) => quais.map(({ id }) => linhas.get(id));
    trocarFilhos(entram, asLinhas(series.filter((t) => !semLugar.includes(t))));
    trocarFilhos(deFora, asLinhas(semLugar));
    fora.hidden = !semLugar.length && !filmes;
    ajustar.hidden = !semLugar.some((t) => mistura.comoFica(t).nosAjustes);
    entram.hidden = !entram.children.length;
    nenhuma.hidden = !entram.hidden;
    const comeca = series.find(({ id }) => id === aPrimeira());
    oQueFaz.textContent = `${comeca && !semLugar.includes(comeca) ? `Começo por ${comeca.titulo}. Quando o episódio acaba,` : "Quando um episódio acaba na TV,"} sorteio outra série ${
      topico ? `de ${topico}` : "da sua lista"} e abro o dela sozinho, no streaming em que ela estiver.${aleatorio ? "" : " Cada uma continua de onde você parou."}`;
  }
  function escrever(t) {
    if (!linhas.has(t.id)) linhas.set(t.id, h("li"));
    linhas.get(t.id).replaceChildren(linhaDaSerie(t));
  }

  mistura.aoSaber = (t) => {
    escrever(t);
    arrumar();
  };
  const parar = ouvir(arrumar);
  const el = abrirPorCima({ classe: "dos-titulos", titulo: "Séries do sorteio automático", aoFechar() {
    parar();
    mistura.aoSaber = null;
    mudou();
  } },
    oQueFaz,
    h("div", { class: "rolo" },
      mistura.de > 0 && h("p", { class: "apoio" }, `Você tem ${mistura.de} séries que podem passar. Para agora, tirei ${MAIS_SERIES} delas ao acaso.`),
      entram, nenhuma, fora,
      h("p", { class: "apoio" }, "Dica: no seu perfil do streaming, desligue a reprodução automática do próximo episódio. Sem isso, ele pode aparecer por alguns segundos antes do sorteado.")),
    h("footer", null, h("button", { type: "button", class: "botao forte grande", onclick: () => el.close() }, "Pronto")));
  arrumar();
  mistura.perguntarTodas();
}
