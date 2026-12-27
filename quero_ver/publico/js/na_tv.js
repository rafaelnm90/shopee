/**
 * O que está na TV, nas telas do app: como vai a conta, a pergunta de se é a pessoa que está vendo, com as respostas dela, e o botão de
 * quem vai ver na TV. O que se sabe vem do ajudante.js e do vendo.js.
 */

import { naTvAgora, pararNaTv, seguirNaTv, temAjudante } from "./ajudante.js";
import { avisosAgora, ligarAvisos, podeOferecerAvisos } from "./avisos.js";
import { asHoras, avisar, h, hoje, icone } from "./base.js";
import { sigla } from "./episodios.js";
import { naLista } from "./nucleo.js";
import { dizerOEpisodio, dizerOQueVe } from "./o_que_viu.js";
import { recadoVivo } from "./pecas.js";
import { cancelar, foiVerNaTv, responderDaTv, temOQueVer, vendoEste } from "./vendo.js";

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

/** O que cada resposta faz, pelo número da pergunta. */
const AO_RESPONDER = {
  /** Quando a TV só disse o streaming, o Sou eu ainda não conta em que episódio ela está (README.md, Decisões do Rafael). */
  sou(n) {
    const { id, onde, daVez } = naTvAgora();
    const serie = onde && daVez && naLista({ id });
    if (serie) dizerOEpisodio(serie);
    else responderDaTv({ n, resposta: "sou" });
  },
  outra(n) {
    responderDaTv({ n, resposta: "outra" });
    dizerOQueVe();
  },
  nao(n) {
    responderDaTv({ n, resposta: "nao" });
    avisar("Certo, não conto este.");
  },
};

/** Os botões da pergunta sobre o que está na TV, {n, respostas}. */
const respostasDaTv = ({ n, respostas }) => h("div", { class: "botoes" }, respostas.map(([rotulo, resposta]) =>
  h("button", { type: "button", class: resposta === "sou" ? "botao aceso" : "botao", onclick: () => AO_RESPONDER[resposta](n) }, rotulo)));

/** O que o ajudante acompanha, como o naTvAgora o conta: a pessoa vê que ele está contando, diz se é ela, e pula ou para o automático. */
export const recadoDaTv = () => recadoVivo(({ id, titulo, episodio, onde, nela, texto, duvida, mistura }) => [
  h("p", null, onde || [nela && "Na TV: ", h("a", { href: `#t-${id}` }, [titulo, episodio].filter(Boolean).join(" "))], `. ${texto}`),
  duvida && respostasDaTv(duvida),
  mistura && h("p", { class: "apoio" }, `Sorteio automático${mistura.topico && ` de ${mistura.topico}`}: ${mistura.vez} de ${mistura.total}.`),
  mistura && h("div", { class: "botoes" },
    h("button", { type: "button", class: "botao", disabled: mistura.esperando, onclick: () => seguirNaTv() }, mistura.seguir),
    h("button", { type: "button", class: "botao", onclick: () => pararNaTv() }, "Parar")),
]);

/**
 * Quem vê na TV não passa pelo Abrir: diz aqui, e o tempo conta do mesmo jeito. Contando, por aqui ou pelo Abrir, no lugar do
 * botão fica como vai e, na série, o botão para a pessoa dizer que o episódio não é aquele. Quando ninguém disse que é ela, o que
 * fica é a pergunta. O `episodio` é o que ela vai ver, quando não é o próximo dela. Null é que não há o que marcar depois.
 */
export function naTv(t, episodio) {
  const frase = contando(t);
  const duvida = duvidaDe(t);
  if (duvida) return h("div", { class: "contando" }, h("p", { role: "status" }, frase), respostasDaTv(duvida));
  if (frase) return h("div", { class: "contando" },
    h("p", { role: "status" }, frase),
    h("button", { type: "button", class: "botao", onclick: () => cancelar(t) }, naMistura(t) ? "Parar o sorteio" : "Cancelar"),
    t.porTemporada && h("button", { type: "button", class: "botao", onclick: () => dizerOEpisodio(t) }, "É outro episódio"));
  if (!temOQueVer(t) || t.estreia > hoje()) return null;
  return h("button", { type: "button", class: "botao", onclick: async () => {
    if (!temAjudante() && podeOferecerAvisos()) await ligarAvisos();
    foiVerNaTv(t, { episodio });
  } }, icone("catalogos"), "Vou ver na TV");
}

/** O que acontece depois do Vou ver na TV, para quem ainda não tocou nele. */
export const depoisDaTv = () => temAjudante() ? "Toque na hora de começar, e o ajudante marca sozinho quando acabar."
  : `Toque na hora de começar, e o ${avisosAgora() === "ligados" || podeOferecerAvisos() ? "celular pergunta no fim" : "app pergunta na volta"} se você viu.`;
