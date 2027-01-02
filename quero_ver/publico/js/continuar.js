/**
 * A caixinha do que a pessoa está assistindo, com o Continuar na beirada (README.md, Decisões do Rafael): num toque, sem passar pela
 * ficha, a TV abre o episódio da vez, ou o filme de onde ela parou, como no Vamos assistir. Sem o ajudante, ele abre no streaming deste
 * aparelho, e o que não está em nenhum dos dela só diz em que ponto ela está.
 */

import { paraATv } from "./abrir_na_tv.js";
import { naTvAgora, ondeParou, temAjudante } from "./ajudante.js";
import { avisar, h, icone } from "./base.js";
import { nomeLaFora } from "./em_portugues.js";
import { andamento, sigla } from "./episodios.js";
import { eDela, melhorLugar } from "./filtros.js";
import { comPaginas, estado, naLista, sumiuDoClaro } from "./nucleo.js";
import { caixinhaDaLista, eloParaVer, emMinutos, ultimoDia } from "./pecas.js";
import { caminhoNoServico } from "./servicos.js";
import { cancelar, foiVerNaTv, vendoEste } from "./vendo.js";

/** Em que ponto do filme, ou em qual episódio, ela parou ou, sem isso, qual é o próximo da série. */
function emQuePe(t) {
  const parou = ondeParou(t);
  if (!parou) return `Próximo: ${sigla(t, andamento(t).proximo)}`;
  return `Parou: ${parou.episodio ? sigla(t, parou) : emMinutos(parou.visto)}`;
}

/** O que dizer no lugar do Continuar enquanto ela já está vendo este título, na TV ou no celular. Com a TV desligada no meio, ele volta. */
function vendoJa(t) {
  const naTv = naTvAgora();
  if (naTv?.id === t.id) return naTv.nela ? "Na TV agora" : naTv.comecou ? "" : "Esperando a TV";
  return vendoEste(t) ? "Vendo agora" : "";
}

function porNaTv(id) {
  const t = naLista({ id });
  const abrir = paraATv(t);
  const { proximo } = andamento(t);
  const oQue = [t.titulo, proximo && sigla(t, proximo)].filter(Boolean).join(" ");
  foiVerNaTv(t, { abrir });
  avisar(abrir ? `Pondo ${oQue} na TV.` : `Ponha ${oQue} na TV com o controle, e eu conto o tempo.`, ["Cancelar", () => cancelar(t)]);
}

/** O Continuar deste título, ou null: ela já está vendo, ou ele não está em nenhum dos streamings dela. */
function botaoContinuar(t) {
  const { meus } = estado.ajustes;
  const lugar = vendoJa(t) ? null : melhorLugar(comPaginas(t), meus, sumiuDoClaro(t));
  if (!lugar || !eDela(lugar, meus)) return null;
  const { proximo } = andamento(t);
  const ponto = proximo ? sigla(t, proximo) : emMinutos(ondeParou(t).visto);
  // Na estante, a caixinha é estreita, e fica só o ponto.
  const dizeres = h("span", null, icone("tocar"), h("span", { class: "palavra" }, proximo ? "Continuar" : "Continuar de"), ` ${ponto}`);
  if (temAjudante()) return h("button", { type: "button", class: "por continuar", "aria-label": `Continuar ${t.titulo}, ${ponto}, na TV`, dados: { id: t.id }, onclick: () => porNaTv(t.id) }, dizeres);
  const caminho = caminhoNoServico(lugar, nomeLaFora(t));
  const elo = caminho && eloParaVer(t, lugar, caminho, "por continuar", dizeres);
  elo?.setAttribute("aria-label", `Continuar ${t.titulo}, ${ponto}`);
  return elo;
}

const plaquinha = (t) => h("span", { class: "placa apagada" }, h("span", null, vendoJa(t) || emQuePe(t)));

/** O toque na capa abre a ficha; marcar é lá, porque aqui bastaria um toque sem querer. */
export const cartaoDaComecada = caixinhaDaLista(ultimoDia, plaquinha, (t) => [emQuePe(t), ultimoDia(t)].filter(Boolean).join(", "), botaoContinuar);
