/**
 * O controle da TV no ajudante (README.md, Decisões do Rafael), no cartão de cada TV e no aviso que fica no celular: da versão 17 em
 * diante, as teclas de voltar, pausar ou tocar e avançar, com os desenhos do controle remoto, e, nas 15 e 16, só o Pausar e o Dar play, em
 * letras. Da 21 em diante, as do aviso ficam no alto das notificações (no_alto.js), e, da 22, o cartão abre o controle remoto inteiro
 * (ControleRemoto.java). E o convite para a Google TV contar em tempo real o que mostra (GoogleTv.java).
 *
 * A tecla vai direto do celular à TV, e daqui só se sabe dela na olhada seguinte. A TV que conta se está em pausa já diz no que deu. Da
 * que não conta, vale o que a pessoa mandou, até a TV mostrar outra coisa: a gaveta `teclas` guarda a última de cada uma, {tv: {acao,
 * em, app}}, com a hora dela e o aplicativo que estava na frente.
 */

import { lerJson } from "./segredos.js";
import { emEspera, inteiro, mostrando, naoDizOnde, texto } from "./tv.js";

const CONTROLA = 15;
const DESENHA = 17;
const ENSINA = 19;
const NO_ALTO = 21;
const REMOTO = 22;
/**
 * O que o ajudante desta versão faz: `controla`, apertando as teclas e lendo a Google TV pela depuração, `desenha` cada uma delas, `ensina`
 * a ligar a depuração, com os passos num cartão, os nomes que a pessoa procura na TV em destaque e a espera até ela ligar, `desliga` a TV,
 * tem o controle `remoto` inteiro e, na página de cada TV, a chave de perguntar antes de marcar.
 */
export const oQueSabe = (versao) =>
  ({ controla: versao >= CONTROLA, desenha: versao >= DESENHA, ensina: versao >= ENSINA, desliga: versao >= NO_ALTO, remoto: versao >= REMOTO });
/** Se ele põe as teclas no alto das notificações do celular. */
export const poeNoAlto = (versao) => versao >= NO_ALTO;

const MAIS_TECLAS = 20;
/** As que dizem como a TV deve ficar, como o ajudante as chama, com o rótulo e o que o botão em letras diz enquanto ela não atende. */
const DA_PAUSA = { pausar: { rotulo: "Pausar", fazendo: "Pausando…" }, tocar: { rotulo: "Dar play", fazendo: "Dando play…" } };
export const aDaVez = (emPausa) => (emPausa ? "tocar" : "pausar");
/** Na que não diz se toca, é uma tecla só que troca uma coisa pela outra, como em muitos controles. */
const TROCAR = { rotulo: "Pausar ou dar play" };
/** As três teclas, na ordem do controle, {tecla, rotulo}: o rótulo é para quem não vê o desenho. */
export const asTres = (daVez) => [{ tecla: "voltar", rotulo: "Voltar" }, { tecla: daVez, rotulo: (DA_PAUSA[daVez] || TROCAR).rotulo }, { tecla: "adiantar", rotulo: "Avançar" }];

/* As teclas que a pessoa apertou. */

/**
 * Passa a última `tecla` de uma TV por uma olhada nela: a que a pessoa pausou por aqui, e não conta isso, fica em pausa, com o `mandada`.
 * Devolve se a tecla ainda diz algo. A foto da LG de depois dela (lg.js) já mostra como a TV ficou.
 */
function aindaVale(tecla, olhada) {
  const { erro, ligada, app, tocando, tela } = olhada;
  if (erro) return true;
  tecla.app ??= app;
  if (ligada === false || app !== tecla.app || tocando !== null) return false;
  const jaNaFoto = tela?.em > tecla.em;
  if (tecla.acao === "pausar") {
    if (jaNaFoto && tela.parado) return false;
    Object.assign(olhada, { tocando: false, mandada: true });
    return true;
  }
  if (jaNaFoto || !tela?.parado) return false;
  olhada.tela = { ...tela, parado: false };
  return true;
}

/** Passa pelas `olhadas` o tocar e o pausar `apertados` no ajudante desde a última vez, [{tv, acao, em}], cada coisa na sua hora. */
export async function comAsTeclas(gaveta, apertadas, olhadas) {
  const antes = (await lerJson(gaveta, "teclas")) || {};
  const teclas = structuredClone(antes);
  const novas = (Array.isArray(apertadas) ? apertadas : []).slice(-MAIS_TECLAS)
    .map((tecla) => ({ tv: texto(tecla?.tv, 80), acao: tecla?.acao, em: inteiro(tecla?.em) })).filter(({ tv, acao, em }) => tv && Object.hasOwn(DA_PAUSA, acao) && em);
  for (const cada of [...novas, ...olhadas].sort((a, b) => a.em - b.em)) {
    if (cada.acao) teclas[cada.tv] = { acao: cada.acao, em: cada.em };
    else if (teclas[cada.tv] && !aindaVale(teclas[cada.tv], cada)) delete teclas[cada.tv];
  }
  if (JSON.stringify(teclas) !== JSON.stringify(antes)) await gaveta.guardar("teclas", JSON.stringify(teclas));
}

/** Esta TV recebeu algo novo para abrir: a pausa de antes já não é dela. */
export async function esquecerATecla(gaveta, tv) {
  const { [tv]: tecla, ...outras } = (await lerJson(gaveta, "teclas")) || {};
  if (tecla) await gaveta.guardar("teclas", JSON.stringify(outras));
}

/* As teclas na tela. */

/** Se o que se acompanha está na tela da TV, tocando ou em pausa. */
export const naTela = ({ certo, emPausa }) => Boolean(certo || emPausa);

/**
 * O `aviso` que fica no celular com as teclas da TV em que está o que se acompanha: no `controle`, {tv, teclas}, ou, em letras, com a da
 * vez antes dos outros botões, [rótulo, ação, tv].
 */
export function comOControle(aviso, vendo) {
  const { controla, desenha, achada, tv, emPausa } = vendo;
  if (!controla || achada?.tv !== tv || !naTela(vendo)) return aviso;
  const tecla = aDaVez(emPausa);
  return desenha ? { ...aviso, controle: { tv, teclas: asTres(tecla) } } : { ...aviso, botoes: [[DA_PAUSA[tecla].rotulo, tecla, tv], ...aviso.botoes] };
}

/** Ao lado do Pausar, um "Parar" confundiria: ali, o botão que encerra tem outro nome. */
export const rotuloDoParar = (controla) => (controla ? "Encerrar" : "Parar");

/**
 * O cartão de uma TV ligada, {controle, botoes}, com as mesmas teclas: os `botoes` são os outros, e a tecla em letras é {rotulo, tecla,
 * fazendo}. Com o que se acompanha na tela dela, é igual ao aviso. Sem isso, vale o que ela mostra: o vídeo que parou já não toca, e a que
 * não diz nem em que aplicativo está pode estar em qualquer coisa.
 */
export function controleNoCartao(olhada, acompanhado, botoes) {
  const nela = Boolean(acompanhado) && naTela(acompanhado);
  const calada = naoDizOnde(olhada);
  const emAlgo = !emEspera(olhada) && !calada && !olhada.parou && mostrando({ ...olhada, tocando: null });
  if (!olhada.controla || !(nela || emAlgo || (calada && olhada.desenha))) return { botoes };
  const tecla = nela || emAlgo ? aDaVez(olhada.tocando === false) : "trocar";
  return olhada.desenha ? { controle: asTres(tecla), botoes } : { botoes: [{ ...DA_PAUSA[tecla], tecla }, ...botoes] };
}

/**
 * O botão que abre o controle remoto desta TV: [{rotulo, remoto}], ou nada, se ela não atende. Desligada, a LG só volta pelo botão dela; as
 * outras que ainda respondem, ele liga.
 */
export const controleRemoto = ({ remoto, erro, ligada, tipo }) => (remoto && !erro && (ligada !== false || tipo !== "lg") ? [{ rotulo: "Controle remoto", remoto: true }] : []);

/**
 * O botão do cartão que faz o mesmo que o de um aviso, [rótulo, ação]: {rotulo, toque, aviso, fazendo}. O toque tira da tela o `aviso` que
 * perguntava a mesma coisa, se ele ainda estiver lá.
 */
export const comoNoAviso = ([rotulo, toque], aviso = "") => ({ rotulo, toque, aviso, fazendo: "Um instante…" });

/*
 * No alto das notificações (no_alto.js) ele volta sozinho depois que alguém o esconde com o dedo, e a TV pode estar com outra pessoa: um
 * botão ali mesmo o tira e outro, no cartão dela, o põe de volta. As ações dos dois levam o nome da TV no fim.
 */
export const TIRAR = "tirar";
export const DEVOLVER = "devolver";
export const tirarDaqui = (tv) => ({ desenho: TIRAR, rotulo: "Tirar daqui", acao: `${TIRAR}-${tv}` });
export const porDeVolta = (tv) => comoNoAviso(["Pôr os botões nas notificações", `${DEVOLVER}-${tv}`]);

/** O que se diz da TV que a pessoa pausou por aqui e que, com o play dado pelo controle dela, não conta que voltou. */
export const SE_VOLTAR = "Para voltar, dê o play no ajudante: se for pelo controle da TV, eu não fico sabendo.";

/* A Google TV em tempo real. */

/** Se esta é uma Google TV que ainda não conta tudo, mas pode contar: a pessoa liga a depuração dela uma vez. */
export const podeVerEmTempoReal = ({ tipo, controla, depurou }) => Boolean(tipo === "google" && controla && depurou !== true);

/**
 * O botão que ensina a ligá-la, {rotulo, depurar}, com o que a tela do ajudante diz antes e depois de tentar (Tela.java): `aceitou`,
 * `recusou`, `fechada`, a TV que não abriu a porta, e `sumiu`, a que não respondeu. Cada marca chama os itens de um jeito. Entre
 * asteriscos vêm os nomes que a pessoa procura na TV.
 */
export const VER_EM_TEMPO_REAL = {
  rotulo: "Ver em tempo real",
  depurar: {
    titulo: "Ligue uma opção na TV, uma vez só",
    texto: [
      "Com ela, esta TV me conta o que está aberto, em que minuto está e se está em pausa. Com o controle da TV:",
      "1. Na tela inicial, abra *Configurações*, a engrenagem do alto. Se aparecer *Todas as configurações*, entre nela.",
      "2. Entre em *Sistema* ou em *Preferências do dispositivo*, o que houver.",
      "3. Entre em *Sobre* e desça até *Build do SO do Android TV*. Se o nome for outro, é o que tem *Build* ou *Compilação*, e não o da Versão.",
      "4. Aperte *OK 7 vezes* nele, até a TV dizer que você é um desenvolvedor.",
      "5. Volte uma tela e entre em *Opções do desenvolvedor*.",
      "6. Ligue a *Depuração USB* e confirme.",
      "Depois, olhe para a TV, que vai perguntar se permite.",
    ].join("\n\n"),
    rotulo: "Já liguei",
    aceitou: { titulo: "Pronto!", texto: "Agora esta TV me conta em tempo real o que está aberto, em que minuto está e se está em pausa. Você não precisa fazer isso de novo.", rotulo: "Ver as TVs" },
    recusou: { titulo: "Ela não aceitou", texto: "Quando a TV perguntar se permite a depuração, marque primeiro a caixinha Sempre permitir e só depois escolha Permitir ou OK.", rotulo: "Tentar de novo" },
    fechada: {
      titulo: "A TV ainda não deixou",
      texto: [
        "Confira se a Depuração USB ficou ligada, em Configurações, Sistema, Opções do desenvolvedor. Se houver ali também uma Depuração por Wi-Fi, de rede ou ADB, ligue.",
        "Com tudo ligado, tire a TV da tomada por 10 segundos, ligue de novo e tente outra vez.",
        "Se ainda não der, esta TV não abre isso para o celular, e eu continuo contando como antes.",
      ].join("\n\n"),
      rotulo: "Tentar de novo",
    },
    sumiu: { titulo: "Não achei a TV", texto: "Ligue a TV, com o celular no mesmo Wi-Fi dela, e tente de novo.", rotulo: "Tentar de novo" },
  },
};

const { depurar } = VER_EM_TEMPO_REAL;
const SEM_DESTAQUE = { ...VER_EM_TEMPO_REAL, depurar: { ...depurar, texto: depurar.texto.replaceAll("*", "").replace("Depois, olhe", "Depois, toque em Já liguei e olhe") } };
/** O mesmo botão como o ajudante desta TV o sabe mostrar. */
export const verEmTempoReal = ({ ensina }) => (ensina ? VER_EM_TEMPO_REAL : SEM_DESTAQUE);
