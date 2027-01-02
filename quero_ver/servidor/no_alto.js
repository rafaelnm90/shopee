/**
 * O controle da TV no alto das notificações do celular (README.md, Decisões do Rafael), da versão 21 do ajudante em diante: fica no lugar do
 * tocador de música do Android, acima das outras, e volta sozinho depois que alguém o esconde com o dedo (Controle.java). Está lá enquanto
 * uma TV está em uso, também com o que não é da lista da pessoa, como um vídeo do YouTube.
 */

import { dadosDoServico, noServico } from "../publico/js/servicos.js";
import { ondeVai } from "./como_esta.js";
import { DO_CELULAR, EM_TEMPO_REAL, MESMA_VEZ, UM_MINUTO, acabouNoRelogio } from "./contagem.js";
import { TIRAR, aDaVez, asTres, naTela, tirarDaqui } from "./controle.js";
import { quandoDesliga } from "./desligar.js";
import { noControle } from "./mistura.js";
import { botoesDe, podeNaoSer } from "./perguntas.js";
import { O_CONTROLE, calado, calar, guardarQuemVia, lerQuemVia, ouvirDeNovo } from "./quem_via.js";
import { emEspera, mostrando, naoDizOnde, nomeDoServico, servicoDa } from "./tv.js";

/**
 * Em quantos segundos olhar de novo só por causa dele: a TV que conta o que toca, no EM_TEMPO_REAL, a que não conta ou está em pausa e a que
 * não respondeu. Com a tela do celular apagada ninguém o vê, e o celular descansa.
 */
const SEM_TOCAR = 60;
const SERA_QUE_DESLIGOU = 15;
const APAGADA = 5 * 60;
/** Com uma TV que pode estar na mesma casa, o ajudante não dorme mais que isto (o PERTO do Vigia.java): ligada, ele logo aparece. */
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

/** Onde a TV está quando não se sabe o que passa nela: "No YouTube". */
function aonde(olhada) {
  const s = servicoDa(olhada);
  const onde = emEspera(olhada) ? aEspera(olhada) : s || olhada.nome ? noServico(s, nomeDoServico(olhada)) : "";
  return onde.charAt(0).toUpperCase() + onde.slice(1);
}
const aEspera = ({ descansa }) => (descansa ? "na tela de descanso" : "na tela inicial");

/**
 * O streaming, ou o aplicativo, em que passa o que se sabe o nome; da TV que não diz qual é, o que ela recebeu para abrir. Vem na frente do
 * nome da TV: o celular corta a linha comprida no fim (README.md, Decisões do Rafael).
 */
function oStreaming(olhada, vendo) {
  if (servicoDa(olhada) || olhada.nome) return nomeDoServico(olhada);
  return naoDizOnde(olhada) && vendo?.entregue?.s ? dadosDoServico(vendo.entregue.s).nome : "";
}
const juntar = (...dizeres) => dizeres.filter(Boolean).join(" · ");

/** O toque no botão que o tira dali ou no que o põe de volta. Sem este, ele só volta quando ela for ver algo ou ligar a TV de novo. */
export async function tirarOuPor(gaveta, qual, tv, agora) {
  const quemVia = await lerQuemVia(gaveta, agora);
  if (qual === TIRAR) calar(quemVia, tv, O_CONTROLE, agora);
  else ouvirDeNovo(quemVia, tv, O_CONTROLE);
  await guardarQuemVia(gaveta, quemVia);
}
/** Anota, em cada TV da `rodada`, se ela o tirou: `semControle`. Isso vale até a TV desligar. */
export function lembrarDosTirados(quemVia, rodada) {
  for (const olhada of rodada) {
    if (olhada.ligada === false) ouvirDeNovo(quemVia, olhada.tv, O_CONTROLE);
    olhada.semControle = !olhada.erro && calado(quemVia, olhada, O_CONTROLE);
  }
}

/** Do que conta como dela sem ela ter dito nada, o botão que nega: a TV pode estar com outra pessoa. */
const naoSouEu = (vendo) => {
  const pergunta = vendo && podeNaoSer(vendo);
  return pergunta ? botoesDe(pergunta).map(([rotulo, acao]) => ({ desenho: "nao-sou-eu", rotulo, acao })) : [];
};

/**
 * O que ele mostra desta TV, {tv, titulo, texto, teclas, outros, posicao, duracao, capa, abrir}: o nome do que passa nela ou, sem saber, o
 * dela; a hora em que ela desliga, se houver, em que streaming e em que TV; as teclas, com a do meio dizendo se toca; os `outros` botões,
 * {desenho, rotulo, acao}, o que passa ao seguinte do sorteio automático, o Não sou eu e o que tira o controle dali; o ponto e a duração,
 * em ms, ou null; a imagem do título da lista; e o lugar do Quero Ver que o toque abre, vazio para a tela do próprio ajudante. O `cartao` é
 * o dela na tela do ajudante (como_esta.js), e o `vendo`, o que se acompanha, se estiver nela.
 */
function oQueMostra(olhada, cartao, vendo) {
  const { tv, apelido, tocando, parou, timer } = olhada;
  const calada = naoDizOnde(olhada);
  // Do que é só um palpite, o cartão não diz o nome.
  const sabe = Boolean(vendo && cartao.vendo);
  const daVez = sabe && !vendo.marcada ? vendo.partes[vendo.parte] : null;
  const emPausa = vendo ? vendo.emPausa : tocando === false || parou || emEspera(olhada);
  const { texto: depois, outros = [], ...doSorteio } = (sabe && vendo.mistura && noControle(vendo)) || {};
  const texto = !cartao.vendo ? aonde(olhada) || (calada ? "Ligada agora" : "Em uso")
    : emEspera(olhada) ? `${apelido}, ${aEspera(olhada)}` : juntar(oStreaming(olhada, sabe && vendo), depois || apelido);
  return {
    tv,
    titulo: cartao.vendo || apelido,
    texto: [quandoDesliga(timer, vendo), texto].filter(Boolean).join(" "),
    teclas: asTres(calada && !vendo ? "trocar" : aDaVez(emPausa)),
    outros: [...outros, ...naoSouEu(vendo), tirarDaqui(tv)],
    ...(daVez ? { posicao: vendo.visto, duracao: daVez.ms } : sabe ? { posicao: null, duracao: null } : ondeVai(olhada)),
    capa: sabe ? aImagem(vendo.t) : null,
    abrir: sabe ? `#t-${vendo.t.id}` : "",
    ...doSorteio,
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
  if (acompanhada) return acompanhada.semControle ? null : desta(acompanhada, vendo);
  // Da TV em que ela disse que não é ela, o controle é de quem está vendo.
  const dela = rodada.filter(({ naoConta, semControle }) => naoConta !== "calado" && !semControle);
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
  const jaDiz = controle && teclas && !acabouNoRelogio(vendo);
  const comOsDois = { ...resposta, controle, fixo: resposta.fixo && !jaDiz ? aviso : null };
  if (resposta.espera) return comOsDois;
  if (!controle) return { ...comOsDois, dormir: rodada.some(({ erro }) => !DO_CELULAR.includes(erro)) ? Math.min(resposta.dormir, PERTO) : resposta.dormir };
  const { tocando } = rodada.find(({ tv }) => tv === controle.tv);
  return { ...comOsDois, espera: tocando ? EM_TEMPO_REAL : SEM_TOCAR, apagada: APAGADA };
}
