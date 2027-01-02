/**
 * A conta de quanto já passou na TV do que a pessoa foi ver, a cada olhada do ajudante: em qual das TVs ele está, o ponto, a
 * passagem de um episódio ao outro e o que acabou. Nada aqui fala com o banco: tudo mexe no `vendo` (ajudante.js).
 */

import { PARTE_VISTA, episodiosDe, mesmoEpisodio, oEpisodio } from "../publico/js/episodios.js";
import { abreNela, ehEste, episodioDa, mostrando, naTelaInicial, oQueToca, servicoDa, soOAplicativo } from "./tv.js";

export const UM_MINUTO = 60_000;
/** Até quanto o tempo entre duas olhadas na TV conta. Quando ela não respondeu no meio, pode ter sido desligada e ligada de novo. */
const MAIOR_FALHA = 5 * UM_MINUTO;
/** Quando ninguém olhou no meio, foi o celular que dormiu: sem o aviso fixo, o Android só o acorda de 15 em 15 minutos. */
const MAIOR_SONO = 20 * UM_MINUTO;
/** Fora do streaming, ou com a TV desligada, por este tempo, a pessoa saiu: se faltava só o fim, ela já tinha visto. */
const SAIU = 2 * UM_MINUTO;
/** Quem volta dentro deste tempo ainda está na mesma vez: foi só jantar. */
export const MESMA_VEZ = 40 * UM_MINUTO;
/** Entre um episódio e o seguinte, o streaming pula os créditos e, muitas vezes, a abertura. Sem descontar isso, a conta de quem emenda vários se atrasaria a cada um, e o último não seria marcado. */
const EMENDADO = 0.95;
/** Sem nenhum sinal da pessoa por este tempo, na TV que não diz se toca alguma coisa, ela pode ter dormido. */
export const SEM_SINAL = 4 * 60 * UM_MINUTO;
/** A TV desligada quase nunca diz que está: só deixa de responder. Uma olhada sem resposta pode ser o Wi-Fi; tantas seguidas, não. */
const CALADAS = 2;
/** Os erros que são do celular, e não dela. */
export const DO_CELULAR = ["sem-wifi", "outro-wifi", "nao-conhece"];
/** De quantos em quantos episódios a fila cresce. */
const SEGUIDOS = 5;
/** Na mistura, a TV que não diz o ponto passa ao seguinte só este tanto depois do fim: mostrar os créditos é melhor do que cortar o final. */
const FOLGA_DA_MISTURA = UM_MINUTO;
/** Daqui em diante, de 0 a 1, do episódio só faltam os créditos: a TV que sai dele sozinha chegou ao fim. */
export const CREDITOS = 0.9;
/**
 * Quanto a TV leva para chegar ao que acabou de receber: até aí, a que segue no mesmo ainda pode estar no de antes, e não se diz que não
 * abriu.
 */
export const TROCANDO = 2 * UM_MINUTO;
/** O episódio acabou quando falta isto para o fim, pelo que a TV conta. */
const NO_FIM = 5000;
/** Quanto dura, no máximo, um intervalo comercial. */
const INTERVALO = 3 * UM_MINUTO;
/** De quantos em quantos segundos olhar a TV que conta em que ponto está: é o tempo real da pessoa (README.md, Decisões do Rafael). */
export const EM_TEMPO_REAL = 20;
/** Em pausa por mais do que isto, a pessoa foi fazer outra coisa, e o celular olha menos. */
const PAUSA_LONGA = 10 * UM_MINUTO;
/** De quanto do tempo da ficha em diante o episódio já pode ter acabado: muitas contam também os comerciais da TV. */
const PODE_TER_ACABADO = 2 / 3;
/** Por este tempo depois da hora do fim, a volta à tela inicial ainda pode ser o episódio que acabou: a conta do relógio é aproximada. */
const ATRASO_DO_FIM = 10 * UM_MINUTO;

/**
 * O que não se pode dar como visto sem perguntar. O `porque` diz de onde veio a dúvida: a TV conta o "nome", mas pode ser outro título
 * igual, só se sabe o "lugar", que é o streaming em que a pessoa parou nele, ou faz muito "tempo" que ela não dá sinal. O `n` é o número da
 * pergunta, que volta com a resposta; as `partes`, as que acabaram enquanto isso, e `perguntadas`, quantas o último aviso já disse. O
 * palpite do lugar tem mais três campos (comecar, no quem_via.js).
 */
export const novaDuvida = (porque, em) => ({ n: em, porque, de: em, partes: [], perguntadas: 0 });

/** Se o vídeo que a TV diz tem o tempo deste filme, ou null, se não se sabe. O minuto arredondado da ficha pesa nos curtos. */
export function doTempoDele(t, { duracao: dita }) {
  const esperado = t.duracao * UM_MINUTO;
  if (t.tipo !== "filme" || !esperado || !dita) return null;
  return Math.abs(dita - esperado) <= Math.max(UM_MINUTO, esperado * 0.06);
}

/**
 * Se a TV diz outro nome, e a pessoa pôs outro. Quando ela disse o que ia ver, só o nome não basta, porque ele pode vir em
 * inglês, ou ser o do episódio: o título já precisa ter aparecido com o nome dele, ou o filme, ter outro tempo. Da LG, quem o diz é a foto
 * da tela, no `outro` (lg.js).
 */
function ehOutro({ t, peloNome, duvida }, olhada) {
  if (olhada.outro) return true;
  if (!olhada.titulo || ehEste(t, olhada)) return false;
  return Boolean(peloNome) || doTempoDele(t, olhada) === false || duvida?.porque === "lugar";
}

/** Se a TV está com certeza num streaming dele, ou diz o nome dele. */
const certeza = ({ t, servicos }, olhada) => ehEste(t, olhada) || servicos.some(({ s }) => s === servicoDa(olhada));

/**
 * Se a TV está no que a pessoa foi ver. O aplicativo que ninguém conhece vale quando ela disse que ia ver, e os que se sabe que
 * são outra coisa ficam de fora. Só não vale noutra TV que não a de antes: ali pode ser outra pessoa.
 */
function noLugar(vendo, olhada) {
  if (!mostrando(olhada) || olhada.deOutro || ehOutro(vendo, olhada)) return false;
  if (certeza(vendo, olhada)) return true;
  if (vendo.duvida && vendo.duvida.porque !== "tempo") return false;
  const aberto = servicoDa(olhada);
  return (!aberto || aberto.startsWith("x-") || !vendo.servicos.length) && (!vendo.tv || vendo.tv === olhada.tv);
}

/** Se o que a pessoa foi ver espera uma TV que o abra sozinha (entrega.js), ou se uma acabou de o receber e ainda vai chegar a ele. */
const querUmaQueAbra = ({ mistura, abrir, entregue, antes, certoEm, naoAbriu }, em) =>
  Boolean(mistura || (!certoEm && (abrir || (entregue && !naoAbriu && em - antes.em < TROCANDO))));

/** Se esta TV abre o que espera por uma, ou o que já recebeu: 2, a que recebe o endereço; 1, a LG, em que ele pode não servir; 0, não. */
function quantoAbre({ mistura, abrir, entregue }, olhada) {
  if (olhada.abre) return 2;
  return !mistura && abreNela(olhada, (abrir || entregue).s) ? 1 : 0;
}

/**
 * Das TVs olhadas na mesma hora, a que vale para o que a pessoa foi ver: uma em que ele está com certeza, de preferência
 * tocando e a mesma de antes. Se não está em nenhuma, a que mais tem a dizer; no empate, a primeira da lista do celular. O que a TV
 * vai abrir sozinha é de uma que faça isso e tenha respondido, e começa numa em que ninguém esteja vendo nada: a que não responde
 * pode estar em outra casa. A mistura só passa numa dessas, e segue nela até o fim.
 */
export function tvDaVez(vendo, rodada) {
  const abrindo = Boolean(vendo) && querUmaQueAbra(vendo, rodada[0].em);
  const pontos = (olhada) => {
    const nele = Boolean(vendo) && noLugar(vendo, { ...olhada, tocando: null });
    const aDeAntes = Boolean(vendo) && vendo.tv === olhada.tv;
    // A de antes que não respondeu agora não diz que a pessoa saiu dali (passar).
    const calada = aDeAntes && vendo.certo && Boolean(olhada.erro);
    const responde = !olhada.erro && (Boolean(vendo?.mistura) || olhada.ligada !== false);
    const abre = abrindo && (aDeAntes || responde) ? quantoAbre(vendo, olhada) : 0;
    return [abre, abre && (vendo.tv ? aDeAntes : olhada.tocando !== true), nele && certeza(vendo, olhada), calada, nele && olhada.tocando !== false, nele && aDeAntes, nele && ehEste(vendo.t, olhada),
      mostrando(olhada), olhada.ligada === true, !olhada.erro, olhada.erro !== "outro-wifi"].map(Number).join("");
  };
  return rodada.reduce((melhor, olhada) => (pontos(olhada) > pontos(melhor) ? olhada : melhor));
}

/**
 * Quanto uma parte leva na TV, {ms, semIntervalos}, tirado de onde estiver no meio de outras coisas. O `semIntervalos`, que só existe onde
 * há comerciais, é o tempo do vídeo sem eles.
 */
export const oTempo = ({ ms, semIntervalos }) => ({ ms, ...(semIntervalos && { semIntervalos }) });

/** O filme, ou este episódio e os seguintes, cada um com o mesmo `tempo` (oTempo). O que o streaming emenda num solto também é solto. */
export function partesDaqui(t, primeiro, tempo, quantas = SEGUIDOS) {
  if (!primeiro) return [oTempo(tempo)];
  const todos = episodiosDe(t);
  const daqui = todos.findIndex((e) => mesmoEpisodio(e, primeiro));
  return todos.slice(daqui, daqui + quantas).map((e) => ({ ...oEpisodio({ ...e, solto: primeiro.solto }), ...oTempo(tempo) }));
}

const irPara = (vendo, parte, visto = 0) => Object.assign(vendo, { parte, visto, marcada: false });

/** O tempo do vídeo da parte, sem os comerciais, enquanto a TV não diz quanto ele tem de verdade. */
const doVideo = ({ ms, semIntervalos, exata }) => (exata ? ms : (semIntervalos ?? ms));

/** Quanto tempo leva a parte da vez. O ponto que a TV diz já conta o que o streaming pulou. */
const tempoDa = ({ partes, parte, posicao, mistura }) => partes[parte].ms * (parte && !posicao ? EMENDADO : 1) + (mistura && !posicao ? FOLGA_DA_MISTURA : 0);

/** Se da parte da vez falta só o fim, que muita gente não vê: os créditos. */
const quaseToda = (vendo) => Boolean(vendo.partes[vendo.parte]) && vendo.visto >= tempoDa(vendo) * PARTE_VISTA;

/** A parte da vez acabou, ou a pessoa parou nela. Devolve ela, se foi vista, ou nada. */
function fechar(vendo) {
  if (vendo.marcada || !quaseToda(vendo)) return [];
  vendo.marcada = true;
  return [vendo.partes[vendo.parte]];
}

/**
 * O tempo que passou do fim de uma parte já é da seguinte. Na mistura, o relógio sozinho não acaba com nenhuma: o episódio pode estar em
 * pausa, e o seguinte entraria por cima dele (README.md, Decisões do Rafael).
 */
function fecharAsQueAcabaram(vendo) {
  const vistas = [];
  const daVez = vendo.partes[vendo.parte];
  if (vendo.mistura && vendo.peloRelogio && daVez) {
    vendo.visto = Math.min(vendo.visto, daVez.ms);
    return vistas;
  }
  while (vendo.partes[vendo.parte] && vendo.visto >= tempoDa(vendo)) {
    vistas.push(...fechar(vendo));
    irPara(vendo, vendo.parte + 1, vendo.visto - tempoDa(vendo));
  }
  return vistas;
}

/** A série segue enquanto a pessoa emendar os episódios: a fila tem sempre um a mais que o da vez, até acabarem todos. Na mistura, o seguinte é de outra. */
function porAsSeguintes(vendo) {
  const ultima = vendo.partes.at(-1);
  if (!vendo.mistura && ultima.episodio && vendo.parte >= vendo.partes.length - 1) vendo.partes.push(...partesDaqui(vendo.t, ultima, ultima).slice(1));
}

/** Se o vídeo `parou` no fim dele: um tocador que só parou, sem estar em pausa, já tendo passado tempo bastante. */
const parouNoFim = (este, { parou, posicao }) => Boolean(parou) && posicao >= doVideo(este) * PODE_TER_ACABADO;

/**
 * Em que ponto do vídeo da vez a TV diz que está, {posicao, ms, exata, noFim}: quanto já passou, de quanto ele é, se foi ela que o disse e
 * se ele acabou. Null é que ela não disse o ponto, ou que ele é de outra coisa, como um anúncio.
 *
 * Quase nenhuma diz de quanto é o vídeo, e aí vale o tempo da ficha. Ele é só aproximado: o vídeo que segue tocando depois dele é mais
 * comprido, e cortar o final de um episódio é pior do que esperar. Já o que parou no fim fica nele, e ali o ponto é a duração. A duração
 * lida antes, onde há comerciais, também não diz o fim, porque eles podem ir na conta do ponto.
 */
function pontoDa({ partes, parte, posicao: antes, pontoEm }, olhada) {
  const { em, posicao, duracao } = olhada;
  const este = partes[parte];
  if (!este || !posicao) return null;
  const dita = duracao || (parouNoFim(este, olhada) ? posicao : 0);
  const ms = dita || doVideo(este);
  if (ms < este.ms * 0.5 || ms > este.ms * 2) return null;
  const exata = Boolean(dita || este.exata);
  if (posicao <= ms) return { posicao, ms, exata, noFim: exata && ms - posicao <= NO_FIM && Boolean(dita || !este.semIntervalos) };
  const seguiu = !dita && posicao - antes <= em - pontoEm + UM_MINUTO;
  return seguiu ? { posicao, ms: posicao + UM_MINUTO, exata: false, noFim: false } : null;
}

/** O ponto que a TV diz vale mais que a soma do tempo, que não sabe onde a pessoa retomou nem o que ela pulou. */
function pelaPosicao(vendo, olhada) {
  const ponto = pontoDa(vendo, olhada);
  // O aplicativo que repete o mesmo ponto, sem ter parado nele, não está contando nada.
  if (ponto === null || (olhada.posicao === vendo.posicao && !vendo.emPausa && !olhada.parou)) return false;
  const este = vendo.partes[vendo.parte];
  // O ponto escrito na tela some com os controles: dali em diante, é a soma do tempo que vale, e nela entram os comerciais.
  if (!olhada.lido) Object.assign(vendo, { posicao: olhada.posicao, pontoEm: olhada.em, dito: oQueToca(olhada) });
  if (!olhada.lido || !este.semIntervalos) Object.assign(este, { ms: ponto.ms, exata: ponto.exata });
  // O tempo todo, só do que parou no fim: de resto, quem passa para o episódio seguinte é a TV, e os créditos deste ainda estão na tela.
  const cabe = olhada.parou && ponto.noFim ? este.ms : este.ms - 1;
  vendo.visto = Math.min(cabe, Math.round((ponto.posicao / ponto.ms) * este.ms));
  return true;
}

/**
 * Se a TV parece estar nos comerciais do que se acompanha, nos lugares que os têm: o ponto do episódio andava há pouco, longe do fim, e
 * agora, no mesmo aplicativo, ela se cala ou diz um ponto que parou ou voltou ao começo. O nome da série com outra linha embaixo já é
 * outro episódio.
 */
function noIntervalo({ t, partes, parte, posicao, pontoEm, dito, aberto }, olhada) {
  const este = partes[parte];
  const podeSer = este?.semIntervalos && olhada.em - pontoEm <= INTERVALO && este.ms - posicao > UM_MINUTO && !parouNoFim(este, olhada);
  if (!podeSer || olhada.ligada === false || olhada.tocando === false || olhada.deOutro || servicoDa(olhada) !== aberto) return false;
  if (oQueToca(olhada) !== dito && ehEste(t, olhada)) return false;
  return olhada.posicao === null || olhada.posicao === posicao || olhada.posicao < Math.min(posicao, INTERVALO);
}

/**
 * Se o streaming emendou o episódio seguinte antes de dar o tempo da ficha: o ponto vinha andando e voltou ao começo. Na TV que diz o
 * episódio, `na`, ele tem de ser esse.
 */
function emendou({ t, partes, parte, visto, posicao }, na, ponto) {
  const este = partes[parte];
  if (!este?.episodio || !posicao || !ponto || ponto.posicao >= visto * 0.5 || visto < doVideo(este) * PODE_TER_ACABADO) return false;
  return !na || mesmoEpisodio(na, partesDaqui(t, este, este, 2)[1]);
}

/**
 * A TV passou da parte da vez a outra: a que ela diz ou, se ela só dá sinal de que aquela acabou, a seguinte. O sinal é voltar
 * ao começo quando só faltava o fim ou, na TV que não diz o ponto, a pessoa ter saído no fim e `voltado`. Devolve o que há para
 * marcar.
 */
function mudarDeParte(vendo, olhada, voltou) {
  const na = episodioDa(olhada, vendo.t);
  const ponto = pontoDa(vendo, olhada);
  if (emendou(vendo, na, ponto)) vendo.visto = tempoDa(vendo);
  const acabou = ponto === null ? voltou && vendo.marcada && !vendo.posicao : quaseToda(vendo) && ponto.posicao < ponto.ms * 0.5;
  vendo.disse = Boolean(na);
  if (na ? mesmoEpisodio(na, vendo.partes[vendo.parte]) : !acabou) return [];
  const vistas = fechar(vendo);
  const lugar = na ? vendo.partes.findIndex((p) => mesmoEpisodio(p, na)) : vendo.parte + 1;
  if (lugar < 0) vendo.partes = partesDaqui(vendo.t, { ...na, solto: vendo.partes[0].solto }, vendo.partes[0], vendo.mistura ? 1 : SEGUIDOS);
  irPara(vendo, Math.max(0, lugar));
  return vistas;
}

const maiorPulo = ({ falhou }) => (falhou ? MAIOR_FALHA : MAIOR_SONO);

/**
 * Se quanto já passou é só o que diz o relógio: há minutos, desde o `contouEm`, a TV não diz se toca nem em que ponto está, e uma pausa
 * não apareceria. Na mistura, em que o fim abre o seguinte, basta um tempo assim no meio do episódio para a conta não servir mais, até
 * ela dizer o ponto.
 */
function soORelogio({ certoEm, contouEm, mistura, peloRelogio, posicao }, olhada) {
  if (!certoEm) return false;
  const calada = !(olhada.em - contouEm <= MAIOR_FALHA) && !soOAplicativo(olhada);
  return calada || Boolean(mistura && peloRelogio && !posicao);
}

/** Quanto já passou da parte da vez com mais este tempo. Quem pausou no meio dele não chegou ao fim: a pausa nunca é o fim. */
function andando(vendo, passou) {
  const ate = vendo.emPausa && vendo.partes[vendo.parte] ? tempoDa(vendo) - 1 : Infinity;
  return Math.min(vendo.visto + passou, ate);
}

/** Soma ao que está sendo visto o que uma TV respondeu. Devolve as partes que acabaram. */
function somar(vendo, olhada) {
  const vistas = [];
  const passou = olhada.em - (vendo.ultima ?? olhada.em);
  const estava = vendo.certo;
  vendo.ultima = olhada.em;
  vendo.certo = noLugar(vendo, olhada);
  vendo.outro = mostrando(olhada) && ehOutro(vendo, olhada);
  if (vendo.certo) {
    vendo.certoEm = olhada.em;
    vendo.tv = olhada.tv;
    vendo.aberto = servicoDa(olhada);
    vendo.peloNome = ehEste(vendo.t, olhada);
  }
  // Em pausa, a TV que diz o ponto diz também onde a pessoa parou, e em qual episódio.
  const nele = vendo.certo || (vendo.emPausa && Boolean(vendo.certoEm) && vendo.tv === olhada.tv);
  if (nele) vistas.push(...mudarDeParte(vendo, olhada, vendo.certo && !estava));
  const contada = nele && pelaPosicao(vendo, olhada);
  if (contada || (olhada.tocando !== null && !olhada.mandada)) vendo.contouEm = olhada.em;
  vendo.peloRelogio = soORelogio(vendo, olhada);
  // O tempo em que ela não respondeu só conta se ela volta ao mesmo lugar, nem que em pausa: a que volta noutra coisa já tinha saído dali.
  const seguiu = !olhada.parou && (vendo.certo || vendo.pausado || !vendo.falhou);
  if (!contada && estava && seguiu && passou > 0 && passou <= maiorPulo(vendo)) vendo.visto = andando(vendo, passou);
  vistas.push(...fecharAsQueAcabaram(vendo));
  porAsSeguintes(vendo);
  return vistas;
}

/** O que acabou vai para a lista. Na dúvida, fica guardado até a pessoa dizer que era ela. */
function separar(vendo, vistas) {
  if (!vendo.duvida) return vistas;
  const { partes } = vendo.duvida;
  partes.push(...vistas.filter((p) => !partes.some((guardada) => mesmoEpisodio(guardada, p))));
  return [];
}

/**
 * A pessoa parou, ou foi ver outra coisa: se da parte da vez faltava só o fim, ela já tinha visto. No palpite, a conta deixa de fora o
 * tempo de ela escolher; aqui ele volta, porque a pergunta agora é por tudo o que deu para ver. Devolve o que há para marcar.
 */
export function largar(vendo) {
  if (!vendo.certoEm) return [];
  const vistas = [];
  if (vendo.duvida?.escolhendo) {
    vendo.visto += vendo.duvida.escolhendo;
    delete vendo.duvida.escolhendo;
    vistas.push(...fecharAsQueAcabaram(vendo));
    porAsSeguintes(vendo);
  }
  return separar(vendo, [...vistas, ...fechar(vendo)]);
}

/** Se a pessoa saiu do que via há tempo bastante para não ser só uma troca de episódio. */
export const saiu = ({ certoEm, saiuEm }, em) => Boolean(certoEm && saiuEm) && em - saiuEm >= SAIU;

/**
 * Passa uma olhada pelo que está sendo visto. Devolve as partes para marcar: as que acabaram e a que a pessoa largou no fim.
 *
 * Na TV que não diz o que toca nem em que ponto está, depois de horas sem sinal dela, o episódio que começa pode estar passando
 * para quem dormiu: daí em diante, há dúvida.
 */
export function passar(vendo, olhada) {
  const daVez = vendo.parte;
  const vistas = [];
  vendo.semTv = olhada.erro;
  // Nos comerciais o episódio não anda, e a pessoa continua nele.
  if (!olhada.erro && noIntervalo(vendo, olhada)) {
    Object.assign(vendo, { ultima: olhada.em, certoEm: olhada.em, certo: true, emPausa: false, mandada: false, pausado: false, falhou: false, saiuEm: null });
    return vistas;
  }
  const noStreaming = !olhada.erro && noLugar(vendo, { ...olhada, tocando: null, noMenu: false });
  vendo.emPausa = noStreaming && olhada.tocando === false;
  vendo.mandada = vendo.emPausa && Boolean(olhada.mandada);
  vendo.pausado = vendo.emPausa || (noStreaming && Boolean(olhada.noMenu));
  // O celular sem Wi-Fi não sabe nada da TV, nem que a pessoa saiu dela.
  if (olhada.erro !== "sem-wifi") {
    // A TV que não respondeu agora não diz que saiu do streaming: a olhada seguinte conta as duas.
    if (!olhada.erro) vistas.push(...separar(vendo, somar(vendo, olhada)));
    vendo.falhou = Boolean(olhada.erro);
    vendo.saiuEm = noStreaming && !olhada.noMenu ? null : (vendo.saiuEm ?? olhada.em);
    if (saiu(vendo, olhada.em)) vistas.push(...largar(vendo));
  }
  if (olhada.em - (vendo.ultima ?? vendo.em) > maiorPulo(vendo)) vendo.certo = false;
  const comecouOutro = vendo.parte > daVez && Boolean(vendo.partes[vendo.parte]);
  if (comecouOutro && !vendo.duvida && !vendo.peloNome && !vendo.posicao && olhada.em - vendo.sinal > SEM_SINAL) vendo.duvida = novaDuvida("tempo", olhada.em);
  return vistas;
}

/**
 * Conta as olhadas seguidas, `caladas`, em que a TV do que a pessoa via não respondeu, pelo que as TVs disseram na mesma hora, e guarda,
 * para as frases, a marca dela, `tipoDaTv`, e se ela nem responde mais, `semResposta`. Vem antes do `passar`. A olhada que vem de novo, de
 * uma resposta que não chegou ao celular, já foi contada.
 */
export function ouvirSeDesligou(vendo, rodada) {
  const dela = vendo.certoEm && rodada.find(({ tv }) => tv === vendo.tv);
  if (!dela || dela.em <= (vendo.olhou ?? 0) || DO_CELULAR.includes(dela.erro)) return;
  vendo.caladas = dela.ligada === false ? CALADAS : dela.erro ? (vendo.caladas || 0) + 1 : 0;
  vendo.tipoDaTv = dela.tipo;
  vendo.semResposta = Boolean(dela.erro && vendo.falhou);
}

/** Se a TV em que ela via foi desligada. */
export const desligou = ({ caladas = 0 }) => caladas >= CALADAS;
/** Se a TV acabou de não responder: vale olhar de novo logo, para saber se foi desligada. */
export const calouAgora = ({ caladas }) => caladas === 1;

/** Se o tempo do episódio da mistura acabou só no relógio: quem sabe se ele acabou de verdade é a pessoa. */
export const acabouNoRelogio = ({ mistura, peloRelogio, certo, partes, parte, visto }) => Boolean(mistura && peloRelogio && certo && partes[parte]) && visto >= partes[parte].ms;

/** Na TV que só tem o relógio, a pessoa mandou passar ao seguinte: do fim em diante, isso diz que o episódio acabou. */
export function podeTerAcabado(vendo) {
  const daVez = vendo.partes[vendo.parte];
  if (!vendo.peloRelogio || !daVez || vendo.visto < daVez.ms * PODE_TER_ACABADO) return;
  Object.assign(vendo, { visto: tempoDa(vendo), peloRelogio: false });
}

/**
 * Se a TV do que se acompanha conta o que toca nela: vale olhar mais vezes, menos quando a pausa já é longa. A `achada` é a do ajudante.js.
 */
export const contaEmTempoReal = ({ certo, emPausa, certoEm, olhou, posicao, achada }) =>
  Boolean((certo || (emPausa && olhou - certoEm < PAUSA_LONGA)) && (posicao || achada?.conta));

/** Se do episódio da vez só faltam os créditos. */
export const nosCreditos = ({ partes, parte, visto }) => Boolean(partes[parte]) && visto >= partes[parte].ms * CREDITOS;

/**
 * Como o episódio da mistura acabou nesta olhada, depois de ela passar: "ali", quando a TV chegou ao fim dele e já pode abrir o
 * seguinte; "fora", quando ele valeu, mas a pessoa saiu antes; null é que não acabou. Sem dizer o fim, a TV mostra que chegou a ele
 * quando, nos créditos, volta sozinha à tela inicial ou começa outro título no mesmo streaming. A pausa, por mais perto do fim que seja,
 * não é ele (README.md, Decisões do Rafael). Se já fazia tempo que o celular perguntava se ele tinha acabado, foi a pessoa que saiu.
 * `vistas` são as partes que acabaram.
 */
export function comoAcabou(vendo, vistas, olhada) {
  if (!vendo.certoEm) return null;
  const naInicial = naTelaInicial(olhada);
  const noStreaming = olhada.ligada !== false && servicoDa(olhada) === vendo.aberto;
  const ali = (vendo.certo || naInicial || noStreaming) && !saiu(vendo, olhada.em);
  const parada = olhada.tocando === false && !naInicial;
  const chegou = ali && Boolean(pontoDa(vendo, olhada)?.noFim);
  const passouAdiante = ali && !vendo.certo && !parada && nosCreditos(vendo);
  if (!vistas.length && !chegou && !passouAdiante) return null;
  const saiuEla = !vendo.certo && olhada.em - vendo.perguntou > ATRASO_DO_FIM;
  return ali && !saiuEla ? "ali" : "fora";
}
