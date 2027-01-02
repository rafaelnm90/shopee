/**
 * O que está na TV, nas telas do app: como vai a conta, a pergunta de se é a pessoa que está vendo, com as respostas dela, e o botão de
 * quem vai ver na TV, que com o ajudante é o Vamos assistir. O que se sabe vem do ajudante.js e do vendo.js.
 */

import { paraATv } from "./abrir_na_tv.js";
import { abreNaTv, abrirAjudante, ajudantes, naTvAgora, seguirNaTv, temAjudante } from "./ajudante.js";
import { avisosAgora, ligarAvisos, podeOferecerAvisos } from "./avisos.js";
import { asHoras, avisar, h, hoje, icone } from "./base.js";
import { sigla } from "./episodios.js";
import { ligarAutomatico } from "./mistura_na_tela.js";
import { naLista } from "./nucleo.js";
import { dizerOEpisodio, dizerOQueVe } from "./o_que_viu.js";
import { recadoVivo } from "./pecas.js";
import { cancelar, foiVerNaTv, responderDaTv, temOQueVer, vendoEste } from "./vendo.js";

/** O que o ajudante diz deste título na TV. Null é que ele não está nela. */
const agoraDe = (t) => (naTvAgora()?.id === t.id ? naTvAgora() : null);
/** O que decide os botões do naTv de um título. Enquanto for igual, só anda a frase de como ele vai (contando). */
export function oQueOferece(t) {
  const { comecou, calado, mistura, duvida, negar } = agoraDe(t) || {};
  return [...[contando(t), calado, mistura, t.porTemporada && comecou].map(Boolean), duvida, negar];
}

/** O Parar do sorteio automático é o mesmo que desligar a chave dele. */
const pararOSorteio = () => ligarAutomatico(false, naTvAgora().mistura.topico);

/** Como está na TV, enquanto o ajudante não respondeu também: o de outro celular olha de tempo em tempo; o deste, calado, só abrindo-o. */
function comoEsta({ texto, chamando, calado }) {
  if (calado) return "O ajudante não respondeu. Toque em Abrir o ajudante, e ele procura a TV na hora.";
  return chamando && !ajudantes().daqui ? `${texto} O ajudante está em outro celular: pode levar até 15 minutos.` : texto;
}
const chamarDeNovo = ({ calado }) => calado && h("button", { type: "button", class: "botao aceso", onclick: abrirAjudante }, "Abrir o ajudante");

/** Como vai o que a pessoa foi ver, em uma frase: o que o ajudante conta da TV ou quando vem a pergunta. Null é que não está contando. */
export function contando(t) {
  const pelaTv = naTvAgora();
  if (pelaTv?.id === t.id && pelaTv.duvida) return `${pelaTv.onde || `Na TV: ${[t.titulo, pelaTv.episodio].filter(Boolean).join(" ")}`}. ${pelaTv.texto}`;
  // Até começar, a própria frase diz o episódio.
  if (pelaTv?.id === t.id) return [pelaTv.comecou && pelaTv.episodio, comoEsta(pelaTv)].filter(Boolean).join(": ");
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

/** Os botões do que ela pode responder sobre o que está na TV, {n, respostas}. */
const respostasDaTv = ({ n, respostas }) => respostas.map(([rotulo, resposta]) =>
  h("button", { type: "button", class: resposta === "sou" ? "botao aceso" : "botao", onclick: () => AO_RESPONDER[resposta](n) }, rotulo));

/**
 * O que o ajudante acompanha, como o naTvAgora o conta: a pessoa vê que ele está contando, diz se é ela ou não, e pula ou para o
 * automático. Até a TV começar, ninguém diz que um episódio está nela (README.md, Decisões do Rafael).
 */
export const recadoDaTv = () => recadoVivo((naTv) => {
  const { id, titulo, episodio, onde, nela, comecou, duvida, negar, mistura } = naTv;
  const automatico = mistura && `Sorteio automático${mistura.topico && ` de ${mistura.topico}`}`;
  const oTitulo = () => h("a", { href: `#t-${id}` }, [titulo, comecou && episodio].filter(Boolean).join(" "));
  return [
    h("p", null, automatico && !comecou ? automatico : onde || [nela && "Na TV: ", oTitulo()], `. ${comoEsta(naTv)}`),
    (duvida || negar) && h("div", { class: "botoes" }, respostasDaTv(duvida || negar)),
    chamarDeNovo(naTv),
    automatico && comecou && h("p", { class: "apoio" }, `${automatico}: ${mistura.vez} de ${mistura.total}.`),
    mistura && h("div", { class: "botoes" },
      h("button", { type: "button", class: "botao", disabled: mistura.esperando, onclick: () => seguirNaTv() }, mistura.seguir),
      h("button", { type: "button", class: "botao", onclick: pararOSorteio }, "Parar o sorteio")),
  ];
});

/**
 * Quem vê na TV não passa pelo Abrir: diz aqui, e o tempo conta do mesmo jeito. Com o ajudante, a TV que deixa já abre no que ela
 * escolheu. Contando, por aqui ou pelo Abrir, no lugar do botão fica como vai e, na série que já começou, o botão para a pessoa dizer que
 * o episódio não é aquele. O que ele achou sozinho tem o Não sou eu no lugar do Cancelar e, na dúvida, a pergunta. O `episodio` é o que
 * ela vai ver, quando não é o próximo dela, `grande` é o botão do sorteio, e o `aoIr`, o que ele faz quando não é só pôr este na TV.
 * Null é que não há o que marcar depois.
 */
export function naTv(t, episodio, { grande = false, aoIr } = {}) {
  const frase = contando(t);
  const agora = agoraDe(t);
  if (agora?.duvida) return h("div", { class: "contando" }, h("p", { role: "status" }, frase), h("div", { class: "botoes" }, respostasDaTv(agora.duvida)));
  const [rotulo, parar] = agora?.mistura ? ["Parar o sorteio", pararOSorteio] : ["Cancelar", () => cancelar(t)];
  if (frase) return h("div", { class: "contando" },
    h("p", { role: "status" }, frase),
    agora && chamarDeNovo(agora),
    agora?.negar ? respostasDaTv(agora.negar) : h("button", { type: "button", class: "botao", onclick: parar }, rotulo),
    t.porTemporada && (!agora || agora.comecou) && h("button", { type: "button", class: "botao", onclick: () => dizerOEpisodio(t) }, "É outro episódio"));
  if (!temOQueVer(t) || t.estreia > hoje()) return null;
  const vamos = temAjudante();
  return h("button", { type: "button", class: `botao${vamos ? " aceso" : ""}${grande ? " grande" : ""}`, dados: { qual: `${t.id} ${episodio ? sigla(t, episodio) : ""}${aoIr ? " e segue" : ""}` }, onclick: async () => {
    if (aoIr) return aoIr();
    if (!vamos && podeOferecerAvisos()) await ligarAvisos();
    foiVerNaTv(t, { episodio, abrir: vamos ? paraATv(t, episodio) : null });
  } }, icone("catalogos"), vamos ? "Vamos assistir" : "Vou ver na TV");
}

/** Ela não quer mais este: o que esperava uma TV e ainda não começou, também com o sorteio automático, não abre mais nela. */
export function desistirDaTv(t) {
  const agora = agoraDe(t);
  if (agora && !agora.comecou) cancelar(t);
}

/** O que acontece depois do Vamos assistir ou do Vou ver na TV, para quem ainda não tocou nele. */
export function depoisDaTv() {
  if (temAjudante()) return `${abreNaTv() ? "Abro na TV, se ela deixar" : "Ponha na TV com o controle"}: eu conto o tempo e marco sozinho quando acabar.`;
  return `Toque na hora de começar, e o ${avisosAgora() === "ligados" || podeOferecerAvisos() ? "celular pergunta no fim" : "app pergunta na volta"} se você viu.`;
}
