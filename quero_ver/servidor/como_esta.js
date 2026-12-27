/**
 * Como está, em palavras: o que o ajudante acompanha, para o aviso que fica no celular e a ficha do título, e cada TV que ele olha,
 * para a tela dele.
 */

import { noServico } from "../publico/js/servicos.js";
import { UM_MINUTO } from "./contagem.js";
import { comNome } from "./marcas.js";
import { comoEstaAMistura } from "./mistura.js";
import { perguntaDeAgora } from "./perguntas.js";
import { ondeEle, soOLugar } from "./quem_via.js";
import { foraDosStreamings, nomeDoServico, porqueSemTv, servicoDa } from "./tv.js";
import { minutos } from "./vendo.js";

/** As marcas de TV que só dizem o aplicativo da frente, e nunca o que passa nele. */
const SO_O_APLICATIVO = ["lg", "samsung"];

const quanto = (passou, total) => (passou < UM_MINUTO ? "Começou agora" : `${minutos(passou)} de ${minutos(total)}`);

/** O que se acompanha, em uma frase, para o aviso que fica no celular enquanto ele olha e para a ficha do título. */
export function comoEsta(vendo) {
  if (vendo.mistura) return comoEstaAMistura(vendo);
  const parte = vendo.partes[vendo.parte] || vendo.partes.at(-1);
  if (!vendo.noticia) return "Chamando o ajudante. Se ele estiver em outro celular, leva até 15 minutos.";
  if (vendo.semTv === "sem-wifi") return porqueSemTv(vendo.semTv);
  if (vendo.duvida && vendo.certo) return perguntaDeAgora(vendo).texto;
  if (vendo.marcada) return `${vendo.duvida ? "Já guardei" : "Já marquei"}. Se vier outro episódio, sigo contando.`;
  if (vendo.certo) return `${quanto(vendo.visto, parte.ms)}. Marco sozinho quando acabar.`;
  if (vendo.semTv) return porqueSemTv(vendo.semTv);
  if (vendo.outro) return "A TV está em outro título. Volto a contar quando este voltar.";
  if (vendo.visto < UM_MINUTO) return vendo.pausado ? `Esperando começar ${ondeEle(vendo)}.` : `Esperando a TV entrar ${ondeEle(vendo)}.`;
  return `Parado em ${minutos(vendo.visto)}. Volto a contar quando ${vendo.pausado ? "você der o play" : `a TV estiver ${ondeEle(vendo)}`}.`;
}

/* O cartão de cada TV. */

/** Onde a TV ligada está, para depois do "TV ativa agora". */
function ondeEsta(olhada) {
  if (foraDosStreamings(olhada)) return "fora dos streamings";
  if (!olhada.app && !olhada.nome) return "sem nenhum streaming que eu conheça na tela";
  const s = servicoDa(olhada);
  return s ? noServico(s, nomeDoServico(olhada)) : "num aplicativo que ainda não conheço";
}

const porCento = (passou, total) => Math.min(100, Math.round((100 * passou) / total));

/** O que a própria TV conta que toca, ou null. */
function oQueElaConta({ titulo, temporada, episodio, posicao, duracao, tocando }) {
  if (!titulo) return null;
  const sabe = posicao !== null && duracao > 0 && posicao <= duracao;
  return {
    vendo: `${titulo}${temporada && episodio ? ` T${temporada} E${episodio}` : ""}`,
    foi: sabe ? porCento(posicao, duracao) : null,
    texto: [tocando === false && "Em pausa.", sabe && `${quanto(posicao, duracao)}.`].filter(Boolean).join(" "),
  };
}

/** O que se acompanha nesta TV e está na tela dela, ou null. O título que é só um palpite vem na pergunta: ninguém afirma que é ele que passa. */
function oQueAcompanha(vendo) {
  const naTela = vendo?.certo || (vendo?.pausado && vendo.certoEm);
  if (!naTela) return null;
  const { t, partes, parte, duvida, marcada, visto } = vendo;
  if (duvida?.porque === "lugar") return { vendo: "", foi: null, texto: comoEsta(vendo) };
  const daVez = partes[parte];
  return { vendo: comNome(t, daVez || partes.at(-1)), foi: marcada || !daVez ? 100 : porCento(visto, daVez.ms), texto: comoEsta(vendo) };
}

/** O que ele espera começar nesta TV, ou voltar a ela. Do que ninguém disse que era a pessoa, nada. */
function oQueEspera(vendo) {
  if (!vendo || vendo.duvida) return "";
  const como = comoEsta(vendo);
  return `${comNome(vendo.t, vendo.partes[vendo.parte])}: ${como[0].toLowerCase()}${como.slice(1)}`;
}

/** O que a pessoa pode fazer para ele saber o que passa na TV que não conta. */
function dica(olhada) {
  if (olhada.aFundo && olhada.tocando !== null) {
    return olhada.tocando ? "Se for um filme ou série da sua lista, pause por uns segundos: o nome aparece na tela, e eu leio." : "Em pausa. Não li na tela o nome de nada da sua lista.";
  }
  return SO_O_APLICATIVO.includes(olhada.tipo) && soOLugar(olhada) ? "Ela não me conta o nome do que está passando. Diga no Quero Ver o que é, e eu marco sozinho quando acabar." : "";
}

/**
 * O cartão desta TV na tela do ajudante: {ativa, estado, vendo, foi, texto}. O `vendo` é o nome do que passa nela, vazio quando não se
 * sabe, o `foi`, quanto dele já passou, de 0 a 100, ou null, e o `texto`, o resto que há para dizer. O `acompanhado` é o que ele
 * acompanha nesta TV, se for nela.
 */
export function cartaoDa(olhada, acompanhado) {
  if (olhada.erro || olhada.ligada === false) return { ativa: false, estado: olhada.erro ? porqueSemTv(olhada.erro) : "TV desligada.", vendo: "", foi: null, texto: "" };
  // O que passa agora vale mais que o que ele espera voltar.
  const passa = oQueAcompanha(acompanhado) || oQueElaConta(olhada) || { vendo: "", foi: null, texto: oQueEspera(acompanhado) || dica(olhada) };
  return { ativa: true, estado: `TV ativa agora, ${ondeEsta(olhada)}.`, ...passa };
}

/** O cartão em palavras, para as versões até a 8 do ajudante, que só têm um lugar para elas. */
export const emPalavras = ({ ativa, estado, vendo, texto }) => [`${ativa ? "🟢" : "⚪"} ${estado}`, vendo && `Vendo: ${vendo}`, texto].filter(Boolean).join("\n");
