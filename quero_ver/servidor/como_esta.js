/**
 * Como está, em palavras: o que o ajudante acompanha, para o aviso que fica no celular e a ficha do título, e cada TV que ele olha,
 * para a tela dele.
 */

import { sigla } from "../publico/js/episodios.js";
import { noServico } from "../publico/js/servicos.js";
import { UM_MINUTO, desligou } from "./contagem.js";
import { SE_VOLTAR, comoNoAviso, controleNoCartao, controleRemoto, podeVerEmTempoReal, porDeVolta, verEmTempoReal } from "./controle.js";
import { comoDesligou, foiOTimer, timerNoCartao } from "./desligar.js";
import { estaAbrindo } from "./entrega.js";
import { comNome } from "./marcas.js";
import { botoesDoCartao, comoEstaAMistura } from "./mistura.js";
import { SOU_EU_SIM, botoesDe, faltaOEpisodio, perguntaDeAgora, podeNaoSer } from "./perguntas.js";
import { ondeEle, soOLugar } from "./quem_via.js";
import { daDesligada, emEspera, foraDosStreamings, naoAchada, naoDizOnde, nomeDoServico, pedirParaLigar, porqueSemTv, semNenhumaTv, servicoDa, soOAplicativo } from "./tv.js";
import { minutos, quanto } from "./vendo.js";

/** A TV em que ela via foi desligada: onde ela parou. */
function comoFicou({ duvida, marcada, visto, tipoDaTv, semResposta }) {
  const { estado, volta } = daDesligada(tipoDaTv, semResposta);
  if (duvida) return `${estado} Era você que estava vendo?`;
  if (marcada) return `${estado} Este já marquei como visto.`;
  return `${estado} ${visto < UM_MINUTO ? `Quando ${volta}, conto de novo.` : `Você parou em ${minutos(visto)}, e eu continuo daí quando ${volta}.`}`;
}

const MARCO_SOZINHO = "eu conto e marco sozinho.";

/** Onde a TV abre, ou a pessoa põe, o que ela escolheu, "na HBO Max", e se a TV que ele achou já está lá. */
function aondeVai({ servicos, abrir, entregue, achada }) {
  const quais = servicos.filter(({ s }) => s === (entregue || abrir)?.s);
  return { onde: ondeEle({ servicos: quais.length ? quais : servicos }), jaLa: servicos.some(({ s }) => s === achada?.s) };
}

const oQueE = (t, parte) => (parte.episodio ? `o ${sigla(t, parte)}` : "o filme");
/** O que a TV recebeu para abrir: o que a pessoa vai ver ou, quando o endereço é o da página dele, a página. */
function oQueAbre({ t, partes: [primeira], entregue: { qual, pagina } }) {
  const daPagina = qual ? qual === "pagina" : Boolean(pagina);
  return { daPagina, oQue: daPagina ? `a página ${primeira.episodio ? "da série" : "do filme"}` : oQueE(t, primeira) };
}
const darOPlay = (t, parte) => `Dê o play${parte.episodio ? ` no ${sigla(t, parte)}` : ""}: ${MARCO_SOZINHO}`;
/** O que falta a pessoa fazer na LG, pelo que a foto da tela mostrou (lg.js), ou vazio. */
function faltaNaTela(vendo) {
  const { t, partes: [primeira], entregue, tela } = vendo;
  if (tela?.oQue === "perfil") return `Escolha o seu perfil nela${entregue && !entregue.so ? `, e eu abro ${oQueAbre(vendo).oQue} em seguida` : ""}.`;
  return tela?.oQue === "pagina" ? darOPlay(t, primeira) : "";
}

/**
 * O que a TV está abrindo, `onde` for. Da segunda vez em diante, o que só a LG tem, ela parou na página inicial, e ele insiste com o
 * aplicativo aberto como está: a pessoa só precisa saber que é para esperar.
 */
function abrindoNela(vendo, onde) {
  const { t, partes: [primeira], entregue: { vez = 0, tentou = [], quantas, pedePerfil } } = vendo;
  const { daPagina, oQue } = oQueAbre(vendo);
  if (vez) {
    const como = tentou.length ? `Estou tentando de outro jeito (${tentou.length + 1} de ${quantas})` : `Estou pedindo ${oQue} de novo`;
    return `${tentou.length ? "ainda está" : "está"} na página inicial ${onde.replace(/^n/, "d")}. ${como}: espere uns segundos, sem mexer nela.`;
  }
  return `está abrindo ${oQue} ${onde}.${daPagina ? ` ${darOPlay(t, primeira)}` : pedePerfil ? " Se ela pedir, escolha o seu perfil." : ""}`;
}

/**
 * O que falta para começar na TV o que a pessoa escolheu: o que ele já está fazendo ou o que ela faz, com o nome da TV que ele achou. Só
 * quando não achou nenhuma se fala disso (README.md, Decisões do Rafael).
 */
function paraComecar(vendo) {
  const { t, partes: [primeira], semTv, achada, longe, abrir, entregue, tela, naoAbriu } = vendo;
  const { onde, jaLa } = aondeVai(vendo);
  const [oQue, pagina] = [oQueE(t, primeira), primeira.episodio ? "página da série" : "página do filme"];
  const depois = !abrir ? "começo a contar" : abrir.so ? `entro ${onde}` : `abro ${oQue} nela`;
  if (semTv || !achada) return semNenhumaTv(semTv, depois, longe);
  const { nome, ligada, abre } = achada;
  const abrindo = estaAbrindo(vendo);
  if (!ligada) return abrindo && entregue.dormia ? `${nome} está ligando, para abrir ${oQue} ${onde}.` : pedirParaLigar(achada, depois);
  if (faltaNaTela(vendo)) return `${nome} está ${tela.oQue === "pagina" ? `na ${pagina} ` : ""}${onde}. ${faltaNaTela(vendo)}`;
  if (abrindo && !entregue.so) return `${nome} ${abrindoNela(vendo, onde)}`;
  if (abrir && abre) return `Procurando ${oQue} ${onde}…`;
  if (jaLa && naoAbriu && !entregue.so) return `${nome} já está ${onde}, mas não consegui abrir ${oQue} nela. Ponha com o controle: ${MARCO_SOZINHO}`;
  if (jaLa || abrindo) return `${nome} ${jaLa ? "já está" : "está entrando"} ${onde}. Ponha ${oQue}: ${MARCO_SOZINHO}`;
  return `${nome} ${entregue ? "não abriu sozinha" : "está ligada"}. Entre ${onde} com o controle e ponha ${oQue}: ${MARCO_SOZINHO}`;
}

/** O que se acompanha, em uma frase, para o aviso que fica no celular enquanto ele olha e para a ficha do título. */
export function comoEsta(vendo) {
  if (vendo.mistura) return comoEstaAMistura(vendo);
  const parte = vendo.partes[vendo.parte] || vendo.partes.at(-1);
  if (!vendo.noticia) return "Procurando a sua TV…";
  if (!vendo.certoEm && !vendo.duvida) return paraComecar(vendo);
  if (vendo.semTv === "sem-wifi") return porqueSemTv(vendo.semTv);
  if (desligou(vendo)) return comoFicou(vendo);
  if (vendo.duvida && vendo.certo) return perguntaDeAgora(vendo).texto;
  if (vendo.marcada) return `${vendo.duvida ? "Já guardei" : "Já marquei"}. Se vier outro episódio, sigo contando.`;
  if (vendo.certo) return `${quanto(vendo.visto, parte.ms)}. Marco sozinho ${vendo.peloRelogio ? `pelo relógio: esta TV não me conta se está em pausa.${paraContar(vendo)}` : "quando acabar."}`;
  if (vendo.semTv === "outro-wifi") return `Parado em ${minutos(vendo.visto)}: o celular foi para outro Wi-Fi. Volto a contar quando ele voltar ao ${vendo.longe ? `Wi-Fi ${vendo.longe.wifi}` : "da TV"}.`;
  if (vendo.semTv) return porqueSemTv(vendo.semTv);
  if (vendo.outro) return "A TV está em outro título. Volto a contar quando este voltar.";
  if (vendo.mandada) return `Em pausa, em ${minutos(vendo.visto)}. ${SE_VOLTAR}`;
  if (vendo.emPausa && (vendo.posicao || vendo.visto >= UM_MINUTO)) return `Em pausa, em ${minutos(vendo.visto)}. Volto a contar quando você der o play.`;
  if (vendo.visto < UM_MINUTO) return vendo.pausado ? `Esperando começar ${ondeEle(vendo)}.` : `Esperando a TV entrar ${ondeEle(vendo)}.`;
  return `Parado em ${minutos(vendo.visto)}. Volto a contar quando ${vendo.pausado ? "você der o play" : `a TV estiver ${ondeEle(vendo)}`}.`;
}

/** Da TV que só tem o relógio, o que a pessoa faz para ela contar, se der. */
const paraContar = ({ achada }) => (achada?.podeContar ? " Para ela contar, toque em Ver em tempo real no ajudante." : "");

/** Se o episódio da vez é só o que se imagina: a TV não disse qual é, e a pessoa pode ter pulado algum. */
export const soImagina = ({ partes, parte, duvida, marcada, disse, mistura }) => Boolean(partes[parte]?.episodio) && !duvida && !marcada && !disse && !mistura;

/* O cartão de cada TV. */

/** Na tela do próprio ajudante, dizer que um botão fica "no ajudante" sobra. */
const nele = (dizeres) => dizeres.replace(" no ajudante", "");
const comoEstaAqui = (vendo) => nele(comoEsta(vendo));

/** Onde a TV ligada está, para depois do "TV ativa agora". */
function ondeEsta(olhada) {
  if (foraDosStreamings(olhada)) return "fora dos streamings";
  if (!olhada.app && !olhada.nome) return "sem nenhum streaming que eu conheça na tela";
  const s = servicoDa(olhada);
  return s ? noServico(s, nomeDoServico(olhada)) : "num aplicativo que ainda não conheço";
}

const porCento = (passou, total) => Math.min(100, Math.round((100 * passou) / total));

/** Nenhum filme ou episódio chega a tanto: o ponto maior que isto é o de um canal ao vivo, que conta as horas do jeito dele. */
const MAIOR_VIDEO = 6 * 60 * UM_MINUTO;
const sabeQuanto = ({ posicao, duracao }) => posicao !== null && duracao > 0 && posicao <= duracao;
/** O ponto do que a TV toca e de quanto ele é, {posicao, duracao}: null é o que ela não diz ou o que não faz sentido. */
export const ondeVai = (olhada) => ({ posicao: olhada.posicao <= MAIOR_VIDEO ? olhada.posicao : null, duracao: sabeQuanto(olhada) ? olhada.duracao : null });

/** Em que ponto está o que a TV conta. A que não diz de quanto é o vídeo, como a vista pela depuração, só diz em que minuto está. */
function oPonto(olhada) {
  const { posicao, duracao, tocando } = olhada;
  const emPausa = tocando === false;
  if (sabeQuanto(olhada)) return `${emPausa ? "Em pausa. " : ""}${quanto(posicao, duracao)}.`;
  if (posicao >= UM_MINUTO && posicao <= MAIOR_VIDEO) return `${emPausa ? "Em pausa, em" : "Está em"} ${minutos(posicao)}.`;
  return emPausa ? "Em pausa." : "";
}

/**
 * Por que o que a TV diz que toca não conta (README.md, Decisões do Rafael): pode ser outra pessoa vendo, e quem olha o cartão precisa
 * saber que não tem nada a fazer. As chaves são as do achar.js.
 */
const NAO_CONTA = {
  fora: "Não achei este nome na sua lista, então não conto nem marco nada.",
  visto: "Você já viu este, então não marco nada.",
  outro: "Tem o nome de um da sua lista, mas parece outro vídeo. Não conto nem marco nada.",
  espera: "Falta você dizer, no Quero Ver, se era você que estava vendo este.",
  calado: "Você disse que não é você, então não conto nem marco nada.",
};
/** Quem acabou de dizer que não é ele pode querer que ninguém conte nada desta TV sem ele dizer. */
const SE_MAIS_GENTE_USA = " Mais gente usa esta TV? Toque no nome dela e ligue Perguntar antes de marcar.";
const semContar = ({ naoConta, remoto, perguntar }) => `${NAO_CONTA[naoConta] || ""}${naoConta === "calado" && remoto && !perguntar ? SE_MAIS_GENTE_USA : ""}`;
/** Enquanto se acompanha algo numa TV, o que passa nas outras não conta: `sigo` é o nome da que vale. */
const porqueNaoConta = (olhada) => (olhada.sigo ? `Agora só conto o que passa na outra TV: ${olhada.sigo}.` : semContar(olhada));

/** O nome do que toca e, se couber, a linha de baixo dele: na HBO Max, o nome da série daquele episódio, e, no YouTube, o do canal. */
const MAIOR_NOME = 80;
function oNomeNela({ titulo, mais, temporada, episodio }) {
  const nome = `${titulo}${temporada && episodio ? ` T${temporada} E${episodio}` : ""}`;
  const inteiro = `${nome} (${mais})`;
  return mais && mais !== titulo && inteiro.length <= MAIOR_NOME ? inteiro : nome;
}

/** O que a própria TV conta que toca, ou null. */
function oQueElaConta(olhada) {
  if (!olhada.titulo) return null;
  return {
    vendo: oNomeNela(olhada), foi: sabeQuanto(olhada) ? porCento(olhada.posicao, olhada.duracao) : null, texto: [oPonto(olhada), porqueNaoConta(olhada)].filter(Boolean).join(" "),
  };
}

/** O que se acompanha nesta TV e está na tela dela, ou null. O título que é só um palpite vem na pergunta: ninguém afirma que é ele que passa. */
function oQueAcompanha(vendo) {
  const naTela = vendo?.certo || (vendo?.pausado && vendo.certoEm);
  if (!naTela) return null;
  const { t, partes, parte, duvida, marcada, visto } = vendo;
  if (duvida?.porque === "lugar") return { vendo: "", foi: null, texto: comoEstaAqui(vendo) };
  const daVez = partes[parte];
  return { vendo: comNome(t, daVez || partes.at(-1)), foi: marcada || !daVez ? 100 : porCento(visto, daVez.ms), texto: comoEstaAqui(vendo) };
}

/** O que ele espera começar nesta TV, ou voltar a ela. Do que ninguém disse que era a pessoa, nada. */
function oQueEspera(vendo) {
  if (!vendo || vendo.duvida) return "";
  const oQue = comNome(vendo.t, vendo.partes[vendo.parte]);
  const { onde, jaLa } = aondeVai(vendo);
  if (faltaNaTela(vendo)) return faltaNaTela(vendo);
  if (estaAbrindo(vendo) && !vendo.entregue.so) return `Abrindo ${oQue} ${onde}.`;
  const como = comoEstaAqui(vendo);
  if (vendo.certoEm) return `${oQue}: ${como[0].toLowerCase()}${como.slice(1)}`;
  if (vendo.mistura) return como;
  return jaLa ? `Ponha ${oQue}: ${MARCO_SOZINHO}` : `Para ver ${oQue}, entre ${onde} com o controle: ${MARCO_SOZINHO}`;
}

/** O que ele faz quando acha na TV algo da lista. */
export const comoConto = (perguntar) => (perguntar ? "pergunto se é você" : "conto e marco sozinho");

/** Se esta TV está num streaming e nunca vai dizer o que passa nele, nem em pausa. */
const nuncaConta = (olhada) => soOAplicativo(olhada) && Boolean(soOLugar({ ...olhada, tocando: null }));

const PAROU_DE_DIZER = "Uma atualização do Google fez esta TV parar de me dizer em que aplicativo está.";
/** O que a pessoa pode fazer para ele saber o que passa na TV que não conta. */
function dica(olhada) {
  const liga = "você liga uma opção nela uma vez só, e eu passo a saber o que está aberto, em que minuto está e se está em pausa.";
  if (podeVerEmTempoReal(olhada) && olhada.depurou === false) return "Ela deixou de me contar em tempo real o que mostra. Toque em Ver em tempo real para ligar de novo.";
  if (naoDizOnde(olhada)) return `${PAROU_DE_DIZER} Toque em ${podeVerEmTempoReal(olhada) ? `Ver em tempo real: ${liga}` : "Vamos assistir no Quero Ver: eu abro nela, conto o tempo e marco."}`;
  if (olhada.aFundo && olhada.tocando !== null) {
    return olhada.tocando ? "Se for um filme ou série da sua lista, pause por uns segundos: o nome aparece na tela, e eu leio." : "Em pausa. Não li na tela o nome de nada da sua lista.";
  }
  if (olhada.procura) return `Olho a tela dela de tempo em tempo: quando aparecer algo da sua lista que falta ver, eu ${comoConto(olhada.perguntar)}.`;
  return nuncaConta(olhada) ? "Ela não me conta o nome do que está passando. Diga no Quero Ver o que é, e eu marco sozinho quando acabar." : "";
}

/*
 * Os botões da tela do ajudante: {rotulo, abrir}, que abre este lugar do Quero Ver, {rotulo, ler}, que lê o nome na foto da tela da TV
 * (foto.js), com o {titulo, texto} de enquanto ele lê, os do controle.js, o do timer (desligar.js) e os do sorteio automático (mistura.js).
 */
export const DIZER = { rotulo: "Dizer o que estou vendo", abrir: "#na-tv" };
export const naFicha = (rotulo, t) => ({ rotulo, abrir: `#t-${t.id}` });
export const lerNaTela = (rotulo) => ({
  rotulo,
  ler: { titulo: "Lendo a tela da TV", texto: "Com o controle da TV, pause o que está vendo e deixe o nome aparecer. A foto da tela só serve para eu ler o nome: não fica guardada." },
});

/** Os do sorteio automático, se é nesta TV que ele está. As versões que não a controlam não sabem o que fazer com eles. */
const daMistura = (olhada, acompanhado) => (olhada.controla && acompanhado?.mistura ? botoesDoCartao(acompanhado) : []);

/**
 * As respostas à pergunta de quem está vendo, sem a pessoa sair dali. Em qual episódio ela está, só o app tem como perguntar, e a outra
 * coisa que ela vê, ela diz no `DIZER`, se ele já estiver no cartão. As versões que não sabem responder abrem a ficha.
 */
function respostasDela(olhada, vendo, temDizer) {
  const noApp = naFicha("Responder no Quero Ver", vendo.t);
  if (!olhada.controla) return vendo.duvida.porque === "lugar" ? [] : [noApp];
  const { n, respostas } = perguntaDeAgora(vendo);
  const soNoApp = faltaOEpisodio(vendo);
  const daqui = respostas.filter(([, resposta]) => !(soNoApp && resposta === "sou") && !(temDizer && resposta === "outra"));
  return [...(soNoApp ? [noApp] : []), ...botoesDe({ n, respostas: daqui }).map((botao) => comoNoAviso(botao, `era-${n}`))];
}

/**
 * O que nega, com o nome da TV em que outra pessoa pode estar: o Não sou eu do que conta, ou vai contar, como dela sem ela ter dito nada e,
 * depois dele, o Sou eu, para o toque errado.
 */
function deOutraPessoa({ controla, tv, naoConta, procura }, vendo) {
  if (!controla) return [];
  if (naoConta === "calado") return [comoNoAviso(["Sou eu", `${SOU_EU_SIM}-${tv}`])];
  const pergunta = procura ? { n: procura, respostas: [["Não sou eu", "nao"]] } : vendo && podeNaoSer(vendo);
  return pergunta ? botoesDe(pergunta).map((botao) => comoNoAviso(botao)) : [];
}

/**
 * O que ela pode fazer além do controle da TV: passar ao seguinte do sorteio, dizer se é ela, acertar o episódio que a TV não disse, pôr de
 * volta nas notificações o controle que tirou e, na que não conta, ligar o que a faz contar, dizer o que vê ou deixar ler.
 */
function botoesDa(olhada, acompanhado) {
  const naoConta = nuncaConta(olhada);
  const nela = oQueAcompanha(acompanhado);
  const sabe = Boolean(nela?.vendo);
  const temDizer = naoConta && !sabe;
  const tirou = olhada.semControle && olhada.naoConta !== "calado" && !emEspera(olhada);
  return [
    ...daMistura(olhada, acompanhado),
    ...(nela && acompanhado.duvida ? respostasDela(olhada, acompanhado, temDizer) : []),
    podeVerEmTempoReal(olhada) && verEmTempoReal(olhada),
    naoConta && olhada.tipo === "lg" && lerNaTela(sabe ? "Conferir na tela da TV" : "Ler o nome na tela da TV"),
    temDizer && DIZER,
    sabe && soImagina(acompanhado) && naFicha("É outro episódio", acompanhado.t),
    ...deOutraPessoa(olhada, nela && acompanhado),
    tirou && porDeVolta(olhada.tv),
  ].filter(Boolean);
}

/** Se a TV está ativa e em que streaming ou, sem isso, o porquê, numa frase. */
export function estadoDa(olhada) {
  const naFire = olhada.tipo === "fire";
  if (olhada.erro) return nele(porqueSemTv(olhada.erro));
  if (emEspera(olhada)) return naFire ? "Fire TV conectado, em espera." : "TV ligada, em espera.";
  if (olhada.ligada === false) return daDesligada(olhada.tipo).estado;
  if (naoDizOnde(olhada)) return "TV ligada agora.";
  return `${naFire ? "Fire TV ativo" : "TV ativa"} agora, ${ondeEsta(olhada)}.`;
}

/**
 * O sinal de cada TV na tela do ajudante (README.md, Decisões do Rafael). A `cor` vai pronta para ele, que assim não precisa de outra
 * versão quando uma muda; a `bola` é a das versões que só têm palavras.
 */
const SINAIS = {
  emUso: { cor: "#5ff2a6", bola: "🟢" },
  emEspera: { cor: "#ffe04a", bola: "🟡" },
  desligada: { cor: "#ff4d4d", bola: "🔴" },
  semResposta: { cor: "#bdb8f0", bola: "⚪" },
};
const sinalDa = (olhada) => (olhada.erro ? "semResposta" : emEspera(olhada) ? "emEspera" : olhada.ligada === false ? "desligada" : "emUso");

/** Onde ela parou na TV que foi desligada. Do que ninguém disse que era ela, ou do que mal tinha começado, nada. */
function ondeParouNela({ t, partes, parte, duvida, marcada, visto }) {
  if (duvida || marcada || visto < UM_MINUTO || !partes[parte]) return "";
  return `Você parou ${comNome(t, partes[parte])} em ${minutos(visto)}.`;
}

/**
 * O cartão desta TV na tela do ajudante: {ativa, cor, estado, vendo, foi, texto, controle, destaque, botoes}. A `cor` é a do sinal; nas
 * versões até a 13, o da `ativa` é verde, e o das outras, cinza. O `vendo` é o nome do que passa nela, vazio quando não se sabe, o `foi`,
 * quanto dele já passou, de 0 a 100, ou null, o `texto`, o resto que há para dizer, e o `destaque`, a hora em que ela desliga. O da que não
 * foi achada, e não é a que a pessoa acabou de desligar, traz o `longe`. O `acompanhado` é o que ele acompanha nesta TV, se for nela.
 */
function cartaoDa(olhada, acompanhado) {
  const desligada = Boolean(acompanhado) && desligou(acompanhado);
  // A que a pessoa via e se apagou, ou a que o timer desligou, não responde mais, e ele sabe por quê.
  const sabePorque = Boolean(olhada.erro) && (desligada || foiOTimer(olhada));
  const { sinal, estado } = sabePorque ? daDesligada(olhada.tipo, !desligada || acompanhado.semResposta) : { sinal: sinalDa(olhada), estado: estadoDa(olhada) };
  const longe = !sabePorque && (naoAchada(olhada) || olhada.erro === "sem-wifi");
  const comEstado = { ativa: ["emUso", "emEspera"].includes(sinal), cor: SINAIS[sinal].cor, estado };
  if (olhada.erro || olhada.ligada === false) {
    const { texto, botoes } = desligada ? { texto: ondeParouNela(acompanhado), botoes: daMistura(olhada, acompanhado) } : comoDesligou(olhada);
    return { ...comEstado, vendo: "", foi: null, texto, botoes: [...controleRemoto(olhada), ...botoes], ...(longe && { longe }) };
  }
  // O que passa agora vale mais que o que ele espera voltar.
  const passa = oQueAcompanha(acompanhado) || oQueElaConta(olhada) || { vendo: "", foi: null, texto: oQueEspera(acompanhado) || semContar(olhada) || dica(olhada) };
  const { botoes: doTimer = [], ...destaque } = olhada.desliga ? timerNoCartao(olhada, acompanhado) : {};
  return { ...comEstado, ...passa, ...destaque, ...controleNoCartao(olhada, acompanhado, [...controleRemoto(olhada), ...botoesDa(olhada, acompanhado), ...doTimer]) };
}

/**
 * Os `cartoes` das TVs da `rodada`, com o que ele acompanha na de nome `onde`, e o que fazer quando não achou `nenhuma`, que se diz uma vez
 * só: à parte, para a versão que o `separa`, ou no primeiro cartão.
 */
export function cartoesDa(rodada, acompanhado, onde, separa) {
  const dele = rodada.find(({ tv }) => acompanhado && tv === onde);
  const sigo = dele && (dele.apelido || dele.tv);
  const cartoes = rodada.map((olhada) => (olhada === dele ? cartaoDa(olhada, acompanhado) : cartaoDa({ ...olhada, sigo }, null)));
  const nenhuma = cartoes.length && cartoes.every(({ longe }) => longe) ? semNenhumaTv(rodada[0].erro, "", rodada[0].longe) : "";
  if (nenhuma && !separa && rodada.every(naoAchada)) cartoes[0].texto = nenhuma;
  return { cartoes, nenhuma };
}

/** O cartão em palavras, para as versões até a 8 do ajudante, que só têm um lugar para elas. */
export function emPalavras({ cor, estado, vendo, texto }) {
  const { bola } = Object.values(SINAIS).find((sinal) => sinal.cor === cor);
  return [`${bola} ${estado}`, vendo && `Vendo: ${vendo}`, texto].filter(Boolean).join("\n");
}
