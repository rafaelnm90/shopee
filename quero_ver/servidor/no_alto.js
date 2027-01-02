/**
 * O controle da TV no alto das notificações do celular (README.md, Decisões do Rafael), da versão 21 do ajudante em diante: fica no lugar do
 * tocador de música do Android, acima das outras, e não sai com o dedo (Controle.java). Está lá enquanto uma TV está em uso, também com o que
 * não é da lista da pessoa, como um vídeo do YouTube.
 */

import { noServico } from "../publico/js/servicos.js";
import { ondeVai } from "./como_esta.js";
import { EM_TEMPO_REAL, MESMA_VEZ, UM_MINUTO, acabouNoRelogio } from "./contagem.js";
import { aDaVez, asTres, naTela } from "./controle.js";
import { noControle } from "./mistura.js";
import { emEspera, mostrando, naoDizOnde, nomeDoServico, servicoDa } from "./tv.js";

/**
 * Em quantos segundos olhar de novo só por causa dele: a TV que conta o que toca, no EM_TEMPO_REAL, a que não conta ou está em pausa e a que
 * não respondeu. Com a tela do celular apagada ninguém o vê, e o celular descansa.
 */
const SEM_TOCAR = 60;
const SERA_QUE_DESLIGOU = 15;
const APAGADA = 5 * 60;
/** Com uma TV dela por perto, ele logo aparece: o ajudante não dorme mais que isto. */
const PERTO = 5 * 60;
/** Quem volta à tela inicial pode estar só trocando de aplicativo, e a TV em pausa põe a de descanso por cima: por este tempo, ele continua lá. */
const TROCANDO_DE_APLICATIVO = 5 * UM_MINUTO;

const IMAGENS = "https://image.tmdb.org/t/p/";
/** A imagem do título, a deitada primeiro: o cartão do tocador é mais largo que alto. */
const aImagem = ({ fundo, poster }) => (fundo ? `${IMAGENS}w780${fundo}` : poster ? `${IMAGENS}w500${poster}` : null);

/** Se a TV está em uso: num aplicativo, também no menu dele ou com o vídeo parado, ou sem dizer em qual. */
const emUso = (olhada) =>
  !olhada.erro && olhada.ligada !== false && !emEspera(olhada) && mostrando({ ...olhada, tocando: null, noMenu: false });

/** Há quanto tempo a TV conta o mesmo, pelo `diario` (anotarNoDiario). */
const haQuanto = ({ tv, em }, diario) => em - (diario.findLast((linha) => linha.tv === tv)?.em ?? -Infinity);

/** Onde a TV está, para a linha de baixo do controle. */
function aonde(olhada) {
  if (emEspera(olhada)) return olhada.descansa ? "na tela de descanso" : "na tela inicial";
  const s = servicoDa(olhada);
  return s || olhada.nome ? noServico(s, nomeDoServico(olhada)) : "";
}
const maiuscula = (frase) => frase.charAt(0).toUpperCase() + frase.slice(1);

/**
 * O que ele mostra desta TV, {tv, titulo, texto, teclas, posicao, duracao, capa, abrir, pular}: o nome do que passa nela ou, sem saber, o
 * dela; as teclas, com a do meio dizendo se toca; o ponto e a duração, em ms, ou null; a imagem do título da lista; o lugar do Quero Ver que
 * o toque abre, vazio para a tela do próprio ajudante; e, no sorteio automático, o botão que passa ao seguinte, [rótulo, ação]. O `cartao` é
 * o dela na tela do ajudante (como_esta.js), e o `vendo`, o que se acompanha, se estiver nela.
 */
function oQueMostra(olhada, cartao, vendo) {
  const { tv, apelido, tocando, parou } = olhada;
  const calada = naoDizOnde(olhada);
  // Do que é só um palpite, o cartão não diz o nome.
  const sabe = Boolean(vendo && cartao.vendo);
  const daVez = sabe && !vendo.marcada ? vendo.partes[vendo.parte] : null;
  const emPausa = vendo ? vendo.emPausa : tocando === false || parou || emEspera(olhada);
  return {
    tv,
    titulo: cartao.vendo || apelido,
    texto: (cartao.vendo ? [apelido, aonde(olhada)].filter(Boolean).join(", ") : maiuscula(aonde(olhada))) || (calada ? "Ligada agora" : "Em uso"),
    teclas: asTres(calada && !vendo ? "trocar" : aDaVez(emPausa)),
    ...(daVez ? { posicao: vendo.visto, duracao: daVez.ms } : sabe ? { posicao: null, duracao: null } : ondeVai(olhada)),
    capa: sabe ? aImagem(vendo.t) : null,
    abrir: sabe ? `#t-${vendo.t.id}` : "",
    pular: null,
    ...(sabe && vendo.mistura && noControle(vendo)),
  };
}

/**
 * O controle desta vez, null para o tirar ou undefined para o deixar como está. Vale primeiro a TV do que se acompanha, depois a que ele já
 * mostrava e a que está tocando. O `tinha` é o que o celular diz do que está no alto dele, {tv, calou}: de que TV é e se ela já não tinha
 * respondido da última vez.
 */
function oControle({ rodada, cartoes, vendo, onde, diario, tinha }) {
  const desta = (olhada, acompanhado) => oQueMostra(olhada, cartoes[rodada.indexOf(olhada)], acompanhado);
  const acompanhada = vendo && naTela(vendo) && rodada.find(({ tv, erro }) => tv === onde && !erro);
  if (acompanhada) return desta(acompanhada, vendo);
  // Da TV em que ela disse que não é ela, o controle é de quem está vendo.
  const dela = rodada.filter(({ naoConta }) => naoConta !== "calado");
  const antes = dela.find(({ tv }) => tv === tinha?.tv);
  // A TV que não respondeu uma vez pode ter só perdido o pedido.
  if (antes?.erro && !tinha.calou) return undefined;
  const usadas = dela.filter(emUso);
  const esta = usadas.find((olhada) => olhada === antes) || usadas.find(({ tocando }) => tocando) || usadas[0];
  if (esta) return desta(esta);
  const atras = antes?.descansa && antes.tocando === false ? MESMA_VEZ : TROCANDO_DE_APLICATIVO;
  return antes && !antes.erro && antes.ligada !== false && haQuanto(antes, diario) < atras ? desta(antes) : null;
}

/**
 * A `resposta` a um ajudante que põe o controle no alto: {controle, fixo, espera, apagada, dormir}, e o resto como veio. Sem o `controle`, os
 * dois ficam no celular como estão. O aviso comum, `fixo`, só vai quando há o que o controle não diz: uma pergunta ou o que falta para
 * começar. A `apagada` é a espera com a tela do celular apagada, quando é só por ele que se olha.
 */
export function porNoAlto(resposta, vez) {
  const { rodada, vendo } = vez;
  const controle = oControle(vez);
  if (controle === undefined) return { ...resposta, fixo: undefined, espera: resposta.espera ?? SERA_QUE_DESLIGOU };
  const { controle: teclas, ...aviso } = resposta.fixo || {};
  const daPessoa = resposta.fixo && !(teclas && !acabouNoRelogio(vendo)) ? aviso : null;
  const comOsDois = { ...resposta, controle, fixo: daPessoa };
  if (resposta.espera) return comOsDois;
  if (!controle) return { ...comOsDois, dormir: rodada.some(({ erro }) => !erro) ? Math.min(resposta.dormir, PERTO) : resposta.dormir };
  const { tocando } = rodada.find(({ tv }) => tv === controle.tv);
  return { ...comOsDois, espera: tocando ? EM_TEMPO_REAL : SEM_TOCAR, apagada: APAGADA };
}
