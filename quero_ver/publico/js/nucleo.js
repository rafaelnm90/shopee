/**
 * O coração do app: a lista e os ajustes na memória, o que acontece quando a pessoa mexe neles e quem quer saber das
 * mudanças. As telas leem o `estado` e chamam as funções daqui. A guarda (onde a lista fica) e a fonte (de onde vêm os
 * dados) são ligadas no começo pelo app.js, e nada mais no app precisa saber quais são.
 */

import { ErroDaFonte, hoje, idDoNome, normalizar, umaLinha } from "./base.js";
import { emPortugues } from "./em_portugues.js";
import { anotar, comEpisodios, comoVisto, daTemporada, emDia, episodiosDe, noLugar } from "./episodios.js";
import { eDela, noTmdb, ondeAlugar, ondeVer, semLugar } from "./filtros.js";
import { paginaConferida } from "./paginas.js";
import { exemploDaPagina, quemAbre } from "./servicos.js";
import { mesmaObra, tituloConferido, topicosConferidos } from "./titulo.js";

const UM_DIA = 24 * 60 * 60 * 1000;
/** Tudo é conferido uma vez por dia, e o que não está em lugar nenhum, ou só pela estreia, de 3 em 3 horas: ele pode chegar a qualquer momento. */
const VALIDADE_DE_NENHUM = UM_DIA / 8;
/** Quantos títulos são conferidos de cada vez: uma lista maior que isto termina na volta seguinte ao app. */
const FICHAS_POR_VEZ = 100;
/** Por quanto tempo o Claude não é perguntado de novo de um título que ele não achou. */
const VALIDADE_DO_CLAUDE = 3 * UM_DIA;
/** Quanto o sorteio espera para saber o que vem antes de um título, e por quanto tempo essa resposta vale: numa saga sai filme novo. */
const ESPERA_DA_SEQUENCIA = 20_000;
const VALIDADE_DA_SEQUENCIA = 30 * UM_DIA;
/** Quantos títulos vão em cada pergunta de onde estão. */
const ONDE_POR_VEZ = 10;
/** Quantos títulos vão em cada procura de páginas, e em quantos streamings o Claude procura cada um. */
const PAGINAS_POR_VEZ = 8;
const STREAMINGS_POR_TITULO = 3;
const ESPERA_DE_QUEM_ESCOLHE = 4000;
/** Quanto o app espera para pedir de novo os nomes de uma temporada que não vieram. */
const ESPERA_DA_TEMPORADA = 30_000;
/** Quanto uma sinopse em português pode demorar, por quanto tempo vale não a ter achado e a pausa entre as procuras, na lista. */
const ESPERA_DA_SINOPSE = 40_000;
const VALIDADE_SEM_SINOPSE = 30 * UM_DIA;
const PAUSA_DAS_SINOPSES = 1500;
/** Depois de tantas procuras seguidas sem resposta, a internet caiu ou a cota da IA acabou: o resto fica para a próxima vez. */
const QUEDAS_DAS_SINOPSES = 3;
/** Por quantos dias o "Chegou na Netflix" fica no cartaz. */
const DIAS_DA_NOVIDADE = 14;
/** O maior nome que cabe embaixo do letreiro. */
export const MAIOR_PLACA = 24;
/** Os títulos pulados na ordem das sagas, pelo id: os últimos mil. */
const osPulados = (v) => (Array.isArray(v) ? [...new Set(v.filter((id) => typeof id === "string"))].slice(-1000) : []);

export const estado = {
  /** A lista já apareceu, nem que seja a cópia do celular. */
  pronto: false,
  /** A guarda respondeu: uma lista vazia é vazia mesmo. */
  confirmado: false,
  titulos: new Map(),
  ajustes: { meus: [], placa: "", topicos: [], pulados: [], comecou: false },
  guarda: null,
  fonte: null,
  /** Os links diretos que o servidor acha: {desde, parados}. Sem a chave deles, null. */
  links: null,
  /** As chaves se trocam neste app, e não no de quem convidou a pessoa. Só o servidor sabe. */
  chavesDaqui: false,
  nuvem: null,
  /** O app está aberto dentro do Claude, e não instalado pelo Chrome. */
  noClaude: false,
  /** Ainda não se sabe se há de onde buscar. */
  procurandoFonte: true,
};

const ouvintes = new Set();
let avisando = false;
let porNome = null;

export function ouvir(funcao) {
  ouvintes.add(funcao);
  return () => ouvintes.delete(funcao);
}

/** Junta as mudanças do mesmo instante num aviso só. */
export function mudou() {
  porNome = null;
  if (avisando) return;
  avisando = true;
  queueMicrotask(() => {
    avisando = false;
    for (const funcao of [...ouvintes]) funcao();
  });
}

export function ligarGuarda(guarda, { aoFalhar } = {}) {
  estado.guarda = guarda;
  guarda.abrir({
    aoChegar({ titulos, ajustes, confirmado }) {
      estado.titulos = new Map(titulos.map(tituloConferido).filter(Boolean).map((t) => [t.id, emPortugues(t)]));
      estado.ajustes = {
        meus: Array.isArray(ajustes.meus) ? ajustes.meus.filter((s) => typeof s === "string") : [],
        nomes: ajustes.nomes && typeof ajustes.nomes === "object" ? ajustes.nomes : {},
        placa: umaLinha(ajustes.placa, MAIOR_PLACA),
        topicos: topicosConferidos(ajustes.topicos),
        pulados: osPulados(ajustes.pulados),
        comecou: ajustes.comecou === true,
      };
      estado.confirmado ||= confirmado;
      estado.pronto ||= confirmado || estado.titulos.size > 0;
      mudou();
    },
    aoFalhar,
    aoMudarNuvem(nuvem) {
      estado.nuvem = nuvem;
      mudou();
    },
  });
}

/** A fonte dos dados, ou null quando não há (sem a chave do TMDB, sem o Claude). */
export function ligarFonte(fonte) {
  estado.fonte = fonte;
  estado.procurandoFonte = false;
  mudou();
}

export const lista = () => [...estado.titulos.values()];

/** Se o streaming é da pessoa: quem não disse quais assina pode ter qualquer um. */
export const assina = (s) => !estado.ajustes.meus.length || estado.ajustes.meus.includes(s);

/** O título da lista que é o mesmo deste, venha de onde vier: pelo id ou pelo nome, o tipo e o ano (com um de folga). */
export function naLista(t) {
  const direto = estado.titulos.get(t.id);
  if (direto) return direto;
  if (!porNome) {
    porNome = new Map();
    for (const item of estado.titulos.values())
      for (const nome of new Set([item.titulo, item.original].filter(Boolean).map(normalizar))) {
        const chave = `${item.tipo}|${nome}`;
        porNome.set(chave, [...(porNome.get(chave) || []), item]);
      }
  }
  for (const nome of [t.titulo, t.original]) {
    for (const item of (nome && porNome.get(`${t.tipo}|${normalizar(nome)}`)) || []) {
      const outraObra = t.tmdb && item.tmdb && t.tmdb !== item.tmdb;
      if (!outraObra && (!t.ano || !item.ano || Math.abs(t.ano - item.ano) <= 1)) return item;
    }
  }
  return null;
}

/** Guarda um título da lista. O que o app soube `sozinho` não vale mais que uma mudança que ele ainda não viu (guarda.js). */
function guardar(t, { sozinho = false } = {}) {
  const conferido = tituloConferido(t);
  estado.titulos.set(conferido.id, conferido);
  estado.guarda.salvar(conferido, { sozinho });
  mudou();
  return conferido;
}

function tirar(id) {
  estado.titulos.delete(id);
  estado.guarda.apagar(id);
  mudou();
}

/** Onde a pessoa estava em cada série que mandou para Já vi nesta abertura do app, para quem tocou nele sem querer. */
const paradas = new Map();

/** O título na lista, ou de volta a "Para ver", com o que já se sabe dele: {item, desfazer}. */
function entrar(t, agora = Date.now()) {
  const antes = naLista(t);
  const { vistoEm, ...ficha } = antes || t;
  // A série que a pessoa já tinha visto toda é para ver de novo, do começo.
  if (antes?.estado === "visto" || (antes && emDia(antes))) Object.assign(ficha, { vistos: null, soltos: null, ...paradas.get(antes.id) });
  const item = guardar({ ...comPaginas(ficha), estado: "quero", adicionado: antes?.adicionado || agora });
  if (pulou(item)) pularNaOrdem(item, false);
  return { item, desfazer: () => (antes ? guardar(antes) : tirar(item.id)) };
}

/** Põe na lista (ou devolve para "Para ver" o que já foi visto) e completa a ficha. Devolve a função que desfaz. */
export function adicionar(t) {
  const { item, desfazer } = entrar(t);
  if (estado.fonte?.automatica && item.tmdb) Promise.resolve(item.completo || completar(item.id)).then(saberMaisDaLista).catch(() => {});
  agendarProcura();
  return desfazer;
}

/**
 * Põe vários na lista de uma vez, como uma saga inteira, e devolve a função que desfaz todos. As fichas vêm depois, uma de cada vez: o
 * TMDB recusa quem pede dezenas delas no mesmo instante. Entre os mais recentes da lista, o primeiro deles fica na frente.
 */
export function adicionarTodos(titulos) {
  const agora = Date.now();
  const desfazer = titulos.map((t, i) => entrar(t, agora - i).desfazer);
  // A conferência que já corria não sabe destes.
  Promise.resolve(conferindo).then(() => conferirOnde()).then(procurarOQueFalta).then(saberMaisDaLista).catch(() => {});
  return () => desfazer.forEach((volta) => volta());
}

/** O onde assistir que só chegou depois de a pessoa pôr o título na lista: ela não espera a pesquisa acabar para escolher. */
export function saberOnde(t) {
  const item = naLista(t);
  if (!item || item.onde || !t.onde) return;
  guardar(comPaginas(juntarFicha(item, t, estado.ajustes.meus)), { sozinho: true });
  agendarProcura();
}

export function remover(id) {
  const antes = estado.titulos.get(id);
  if (!antes) return () => {};
  tirar(id);
  return () => guardar(antes);
}

/** Marca como visto e devolve a função que desfaz. A série que ainda pode ter outro episódio fica na lista, em dia. */
export function marcarVisto(t) {
  const antes = naLista(t);
  const ficha = antes || t;
  if (ficha.estado === "quero") paradas.set(ficha.id, { vistos: ficha.vistos, soltos: ficha.soltos });
  const item = guardar(comoVisto(ficha));
  if (!antes && !item.completo && estado.fonte?.automatica && item.tmdb) completar(item.id).catch(() => {});
  return () => (antes ? guardar(antes) : tirar(item.id));
}

/**
 * Marca episódios de uma série como vistos ou, com `viu` falso, como por ver. Quem marca um episódio está vendo a série:
 * ela entra na lista, se não estava, e vai para Já vi quando acaba. Devolve {entrou, acabou, voltou, desfazer}.
 */
export function marcarEpisodios(t, quais, viu = true) {
  const antes = naLista(t);
  const item = guardar(comEpisodios(antes || comPaginas(t), quais, viu));
  if (!antes) agendarProcura();
  const [era, ficou] = [antes?.estado === "visto", item.estado === "visto"];
  return { entrou: !antes, acabou: ficou && !era, voltou: era && !ficou, desfazer: () => (antes ? guardar(antes) : tirar(item.id)) };
}

/** As temporadas pedidas nesta abertura do app: {em, lista}, a lista só depois que chega. */
const temporadas = new Map();

/**
 * Os episódios de uma temporada, [{nome, minutos, estreia}, ...], na ordem; null enquanto não se sabe. Quem pergunta não
 * espera: a primeira pergunta faz o pedido, e as telas são avisadas quando ele chega. Com episódio novo no ar, pede de novo.
 */
export function temporadaDe(t, qual) {
  if (!estado.fonte?.temporada || !t.tmdb) return null;
  const chave = [t.id, qual, daTemporada(t, qual).length].join("|");
  const antes = temporadas.get(chave);
  if (antes?.lista || Date.now() - (antes?.em || 0) < ESPERA_DA_TEMPORADA) return antes.lista || null;
  const pedida = { em: Date.now(), lista: null };
  temporadas.set(chave, pedida);
  estado.fonte.temporada(t, qual).then((lista) => {
    pedida.lista = lista;
    mudou();
  }, () => {});
  return null;
}

export function editar(id, campos, opcoes) {
  return guardar({ ...estado.titulos.get(id), ...campos }, opcoes);
}

/** O cadastro à mão, para o que a busca não acha. */
export function adicionarAMao({ titulo, tipo, ano, duracao, servico }) {
  const ficha = {
    id: idDoNome("manual", `${titulo} ${tipo === "serie" ? "serie" : ""}`, ano),
    tipo, titulo, ano, duracao,
    onde: servico ? { assinatura: [{ s: servico.id, nome: servico.nome }] } : null,
  };
  return adicionar(ficha);
}

/** Junta a ficha nova com o que é da pessoa (estado, datas) e nota o streaming dela em que o título acabou de chegar. */
export function juntarFicha(antes, ficha, meus, agora = Date.now()) {
  // O que o título pede no Claro não vem na ficha: vale o que já se sabia.
  const onde = comOClaro(ficha.onde, pedeNoClaro(antes));
  const doAntes = new Set(ondeVer(antes).map((s) => s.s));
  // Entre duas respostas do Claude, o streaming a mais quase nunca é novidade: a segunda pesquisa só achou mais.
  const chegou = antes.ondeEm && !estado.noClaude ? ondeVer({ ...ficha, onde }, meus).find((s) => eDela(s, meus) && !doAntes.has(s.s)) : null;
  const { parecidos, ...campos } = ficha;
  const juntos = {
    ...antes,
    ...Object.fromEntries(Object.entries(campos).filter(([, v]) => v != null && v !== "" && !(Array.isArray(v) && !v.length))),
    // O onde assistir troca inteiro, porque o streaming de que o título saiu não pode ficar; as páginas já achadas ficam.
    ...comOsDosLinks(comLinks(onde, (s) => s.link || linksDe(antes)[quemAbre(s)]), antes),
    sinopseEmIngles: ficha.sinopse ? ficha.sinopseEmIngles : antes.sinopseEmIngles,
    // Quando a do TMDB chega, ela vale mais que a que o app tinha achado.
    sinopseEmPortugues: ficha.sinopse && !ficha.sinopseEmIngles ? null : antes.sinopseEmPortugues,
    id: antes.id,
    estado: antes.estado,
    adicionado: antes.adicionado,
    vistoEm: antes.vistoEm,
    // Sem data marcada, a de antes já passou ou foi desmarcada.
    proximoEm: "proximoEm" in ficha ? ficha.proximoEm : antes.proximoEm,
    chegou: chegou ? { s: chegou.s, em: agora } : antes.chegou,
  };
  // A série que foi para Já vi antes de se saber os episódios: os que saíram até agora foram vistos, e os seguintes serão novos.
  if (juntos.estado === "visto" && !juntos.vistos) juntos.vistos = anotar(juntos, episodiosDe(juntos));
  // Saiu episódio novo, ou a série acabou: a começada muda de lugar sozinha.
  return juntos.vistos && episodiosDe(juntos).length ? noLugar(juntos, agora) : juntos;
}

/** Busca a ficha inteira de um título da lista e guarda. Devolve a ficha da fonte, que traz também os parecidos. */
export async function completar(id, opcoes) {
  const antes = estado.titulos.get(id);
  const { fonte } = estado;
  if (!antes || !fonte?.detalhar) throw new ErroDaFonte("sumiu");
  const ficha = await fonte.detalhar(antes, opcoes);
  const agora = estado.titulos.get(id);
  if (agora) guardar(juntarFicha(agora, ficha, estado.ajustes.meus), { sozinho: true });
  return ficha;
}

let conferindo = null;

/**
 * Confere de novo onde estão os títulos da lista e que episódios as séries já têm. Todos, uma vez por dia; a série com
 * episódio marcado para hoje, ou para antes, sempre, e na frente dos outros. Chamada no meio de uma conferência, espera essa.
 */
export function conferirOnde(agora = Date.now()) {
  return (conferindo ??= conferirVencidos(agora).finally(() => (conferindo = null)));
}

async function conferirVencidos(agora) {
  if (!estado.fonte?.automatica) return 0;
  const dia = hoje(new Date(agora));
  const temEpisodioNovo = (t) => t.tipo === "serie" && (!t.porTemporada || (t.proximoEm && t.proximoEm <= dia));
  const venceu = (t) => t.ondeEm < estado.fonte.fichasDesde || hoje(new Date(t.ondeEm)) !== dia || ((semLugar(t) || t.onde?.pelaEstreia) && agora - t.ondeEm > VALIDADE_DE_NENHUM);
  /** Quem vai primeiro: o que tem episódio novo, o que ainda não tem ficha e, dos outros, o de conferência mais antiga. */
  const ordem = (t) => (temEpisodioNovo(t) ? -2 : t.completo && t.ondeEm ? t.ondeEm : -1);
  const vencidos = lista()
    .filter((t) => t.tmdb && (ordem(t) < 0 || venceu(t)))
    .sort((a, b) => ordem(a) - ordem(b))
    .slice(0, FICHAS_POR_VEZ);
  let conferidos = 0;
  for (const t of vencidos) {
    try {
      await completar(t.id);
      conferidos++;
    } catch (erro) {
      if (erro.motivo !== "sumiu") break;
    }
  }
  return conferidos;
}

/** Se a pessoa pulou este na ordem da saga: os que vêm depois não esperam mais por ele. Quem o põe na lista quer vê-lo, e ele volta a contar. */
export const pulou = (t) => Boolean(estado.ajustes.pulados?.includes(t.id));

export function pularNaOrdem(t, sim = true) {
  const outros = estado.ajustes.pulados.filter((id) => id !== t.id);
  salvarAjustes({ pulados: sim ? osPulados([...outros, t.id]) : outros });
}

/** Falta saber o que vem antes deste título, ou o que se sabia já venceu. O Claude só é perguntado uma vez, e só dos filmes: ele gasta do limite da pessoa. */
export function faltaASequencia(t, agora = Date.now()) {
  const { fonte } = estado;
  if (!fonte?.sequencias) return false;
  if (!fonte.automatica) return t.tipo === "filme" && !t.sequencia;
  return Boolean(t.tmdb) && !(t.sequencia?.em > Math.max(agora - VALIDADE_DA_SEQUENCIA, fonte.sequenciasDesde));
}

/**
 * O que vem antes deste, quando ele veio sem essa resposta: devolve um Map de id para {antes, deNovo, inteiras}, vazio quando ninguém
 * respondeu. Na pergunta ao Claude vão junto os outros da lista que também estão sem ela.
 */
async function sequenciaDe(t, sinal = AbortSignal.timeout(ESPERA_DA_SEQUENCIA)) {
  const outros = estado.fonte.automatica ? [] : lista().filter((outro) => outro.id !== t.id && outro.estado === "quero" && faltaASequencia(outro));
  return estado.fonte.sequencias([t, ...outros], { sinal }).catch(() => new Map());
}

/** Aprende e guarda o que vem antes deste título da lista: no sorteio seguinte, ninguém espera. Devolve se alguém respondeu. */
export async function aprenderSequencias(t) {
  if (!faltaASequencia(t)) return true;
  const achadas = await sequenciaDe(t);
  for (const [id, sequencia] of achadas) if (estado.titulos.has(id)) editar(id, { sequencia: { ...sequencia, em: Date.now() } }, { sozinho: true });
  return achadas.has(t.id);
}

/** Um título de fora da lista com o que vem antes dele. */
export async function comSequencia(t) {
  if (!faltaASequencia(t)) return t;
  const sequencia = (await sequenciaDe(t)).get(t.id);
  return sequencia ? { ...t, sequencia: { ...sequencia, em: Date.now() } } : t;
}

let aprendendo = null;

/** Aprende, de um em um, o que vem antes de cada título que a pessoa quer ver, para o sorteio já saber. Chamada no meio, espera a de antes. */
export function aprenderAsDaLista() {
  return (aprendendo ??= aprenderUmPorUm().finally(() => (aprendendo = null)));
}

async function aprenderUmPorUm() {
  if (!estado.fonte?.automatica) return;
  for (const { id } of lista().filter((t) => t.estado === "quero" && faltaASequencia(t)))
    // Sem internet, os outros também não viriam: ficam para a próxima abertura do app.
    if (estado.titulos.has(id) && !(await aprenderSequencias(estado.titulos.get(id)))) return;
}

/* A sinopse em português do título que o TMDB só tem em outra língua, ou em nenhuma. */

/** Como vai a procura de cada uma nesta abertura do app, pelo id do título: "procurando", "falhou" ou "acabou". */
const sinopses = new Map();
export const comoVaiASinopse = (t) => sinopses.get(t.id);

/** Se o TMDB já tem a sinopse em português, que é a melhor de todas. */
export const temSinopse = (t) => Boolean(t.sinopse && !t.sinopseEmIngles);
export const faltaASinopse = (t, agora = Date.now()) => Boolean(estado.fonte?.sinopse && t.completo) && !temSinopse(t) && !t.sinopseEmPortugues
  && !sinopses.has(t.id) && !(agora - t.semSinopseEm < VALIDADE_SEM_SINOPSE);

/** Procura a de um título e a guarda, se ele está na lista. Devolve {texto, artigo}, ou null, se ninguém a tem ou se faltou resposta. */
export async function procurarSinopse(t) {
  const { fonte } = estado;
  sinopses.set(t.id, "procurando");
  let achada = null;
  try {
    achada = await fonte.sinopse(t, { sinal: AbortSignal.timeout(ESPERA_DA_SINOPSE) });
    sinopses.set(t.id, "acabou");
    if (estado.titulos.has(t.id)) editar(t.id, achada ? { sinopseEmPortugues: achada, semSinopseEm: null } : { semSinopseEm: Date.now() }, { sozinho: true });
  } catch {
    sinopses.set(t.id, "falhou");
  }
  mudou();
  return achada;
}

/** A que ficou sem resposta pode ser procurada de novo. */
export function esquecerAQueda(id) {
  if (sinopses.get(id) === "falhou") sinopses.delete(id);
}

let escrevendo = null;

/**
 * Procura, de uma em uma, as que faltam na lista, primeiro as do que a pessoa quer ver: quando ela abre a ficha, a sinopse já está lá.
 * O que entra na lista com a procura andando também conta.
 */
export function procurarSinopsesDaLista(pausa = PAUSA_DAS_SINOPSES) {
  return (escrevendo ??= procurarUmaPorUma(pausa).finally(() => (escrevendo = null)));
}

async function procurarUmaPorUma(pausa) {
  // As que ficaram sem resposta têm outra chance a cada volta ao app.
  for (const id of [...sinopses.keys()]) esquecerAQueda(id);
  for (let quedas = 0; quedas < QUEDAS_DAS_SINOPSES;) {
    const faltam = lista().filter((t) => faltaASinopse(t));
    const t = faltam.find((outro) => outro.estado === "quero") || faltam[0];
    if (!t) return;
    await procurarSinopse(t);
    quedas = sinopses.get(t.id) === "falhou" ? quedas + 1 : 0;
    await new Promise((seguir) => setTimeout(seguir, pausa));
  }
}

/** O que vem antes de cada título da lista e as sinopses que faltam: ao mesmo tempo, porque vêm de lugares diferentes. */
export const saberMaisDaLista = () => Promise.all([aprenderAsDaLista(), procurarSinopsesDaLista()]);

/* O que falta saber dos títulos da lista. */

/** As buscas da lupa em andamento, cada uma com os títulos de que ela ainda vê o onde. */
const naLupa = new Map();
/** Os da lista de que o app está perguntando o onde por conta própria. */
const perguntando = new Set();

/** A lupa conta de que títulos está vendo o onde; `titulos` null é que a busca acabou. */
export function procurarNaLupa(busca, titulos) {
  if (titulos) naLupa.set(busca, new Set(titulos.filter((t) => !t.onde).map((t) => t.id)));
  else naLupa.delete(busca);
  mudou();
}

/** Alguém está vendo agora onde este título está. */
export const vendoOnde = (t) => perguntando.has(t.id) || [...naLupa.values()].some((ids) => ids.has(t.id));

/**
 * Onde estão os títulos que entraram na lista sem essa resposta, todos numa pergunta só: na busca do Claude o nome vem
 * antes do onde, e a pessoa pode pôr o título na lista e fechar a busca, ou o app, sem esperar.
 */
export async function acharOndeDaLista(agora = Date.now()) {
  const { fonte } = estado;
  if (!fonte?.ondeEstao || perguntando.size) return;
  const quais = lista()
    .filter((t) => t.estado === "quero" && !t.onde && !t.id.startsWith("manual-") && agora - (t.perguntadoEm || 0) > VALIDADE_DO_CLAUDE)
    .slice(0, ONDE_POR_VEZ);
  if (!quais.length) return;
  for (const t of quais) perguntando.add(t.id);
  mudou();
  const lugares = await fonte.ondeEstao(quais).catch(() => null);
  perguntando.clear();
  mudou();
  // O limite do Claude ou a internet acabou: fica para quando a pessoa puser outro título ou abrir o app de novo.
  if (!lugares) return;
  for (const { id } of quais) {
    const item = estado.titulos.get(id);
    if (!item || item.onde) continue;
    if (lugares.has(id)) saberOnde({ ...item, ...lugares.get(id) });
    if (!estado.titulos.get(id).onde) guardar({ ...item, perguntadoEm: agora }, { sozinho: true });
  }
  // Os que entraram enquanto a resposta não vinha.
  await acharOndeDaLista();
}

export async function procurarOQueFalta() {
  await acharOndeDaLista();
  await acharPaginasDaLista();
}

let esperaDaProcura = null;

/** Quem põe um título costuma pôr outros: a procura espera para levar todos de uma vez, e nunca corre junto com a da lupa. */
function agendarProcura() {
  clearTimeout(esperaDaProcura);
  esperaDaProcura = setTimeout(() => (naLupa.size ? agendarProcura() : procurarOQueFalta()), ESPERA_DE_QUEM_ESCOLHE);
}

/* A página de cada título dentro dos streamings, para o Abrir cair nela, e não na entrada do site. */

const GRUPOS_DO_ONDE = ["assinatura", "gratis", "aluguel", "compra"];

/** Os endereços que o título já tem, por quem o abre: {streaming: endereço}. */
const linksDe = ({ onde, deGraca = [], naAssinatura = [] }) => Object.fromEntries([...deGraca, ...naAssinatura, ...GRUPOS_DO_ONDE.flatMap((g) => onde?.[g] || [])].filter((s) => s.link).map((s) => [quemAbre(s), s.link]));

/**
 * O onde assistir com o que a API dos links sabe e o TMDB não: os lugares grátis que ele não diz e, do título que ele não acha
 * no Brasil, os de assinatura, no lugar do que se supunha pela estreia. Do que ele conhece vale a palavra dele, que é
 * conferida todo dia.
 */
function comOsDosLinks(onde, { deGraca = [], naAssinatura = [] }) {
  const daAssinatura = noTmdb(onde) ? [] : naAssinatura;
  return {
    onde: daAssinatura.length && onde?.pelaEstreia ? { ...onde, assinatura: [], pelaEstreia: undefined } : onde,
    deGraca: deGraca.filter(({ s }) => !ondeVer({ onde }).some((outro) => outro.s === s)),
    naAssinatura: daAssinatura,
  };
}

/** O que o título pede à parte no Claro tv+, o nome do canal ou "loja". */
export const pedeNoClaro = (t) => t.onde?.assinatura?.find(({ pede }) => pede)?.pede;
/** O onde assistir com isso no lugar do Claro. */
const comOClaro = (onde, pede) => (onde?.assinatura ? { ...onde, assinatura: onde.assinatura.map(({ pede: _, ...s }) => (s.s === "claro" && pede ? { ...s, pede } : s)) } : onde);

/** O onde assistir com o endereço que `achar` der a cada streaming. */
function comLinks(onde, achar) {
  if (!onde) return onde;
  const comLink = (s) => {
    const link = achar(s);
    return link ? { ...s, link } : s;
  };
  return { ...onde, ...Object.fromEntries(GRUPOS_DO_ONDE.filter((g) => onde[g]).map((g) => [g, onde[g].map(comLink)])) };
}

/** O que foi achado nesta abertura do app, também dos de fora da lista: id para {links, pede, em, deGraca, naAssinatura, deGracaAte}. */
const paginas = new Map();
const procurando = new Set();
/** Cada onde assistir é procurado uma vez só por abertura do app, com ou sem sucesso. */
const jaProcurados = new Set();

/** O título com as páginas e os lugares que o app sabe dele: a página conferida vale mais que a que ele achou. */
export function comPaginas(t) {
  const { links = {}, pede = pedeNoClaro(t), em = t.paginasEm, deGraca = t.deGraca, naAssinatura = t.naAssinatura, deGracaAte = t.deGracaAte } = paginas.get(t.id) || {};
  const onde = comOClaro(comLinks(t.onde, (s) => paginaConferida(s, t) || s.link || links[quemAbre(s)]), pede);
  return { ...t, ...comOsDosLinks(onde, { deGraca, naAssinatura }), deGracaAte, paginasEm: em };
}

/** Os títulos de que a página do Claro tv+ está sendo pedida, e os de que ela já foi, nesta abertura do app. */
const pedindoNoClaro = new Set();
const jaPedidosNoClaro = new Set();

export const procurandoPagina = (t) => procurando.has(t.id) || pedindoNoClaro.has(t.id);

/** O que o servidor diz dos links diretos. Com uma chave nova, o que foi procurado antes dela é procurado de novo. */
export function ligarLinks(links) {
  if (links?.desde !== estado.links?.desde) jaProcurados.clear();
  estado.links = links;
  mudou();
}

/** Os streamings em que falta achar a página do título, os da pessoa primeiro; sem assinatura nenhuma, os do aluguel. */
export function ondeFaltaPagina(t) {
  if (t.paginasEm && t.paginasEm >= Math.max(t.ondeEm || 0, estado.links?.desde || 0)) return [];
  const daAssinatura = ondeVer(t, estado.ajustes.meus);
  // Fora do Claude, uma pergunta só traz todos os streamings do título.
  return (daAssinatura.length ? daAssinatura : ondeAlugar(t)).slice(0, estado.fonte?.automatica ? Infinity : STREAMINGS_POR_TITULO).filter((s) => !s.link && exemploDaPagina(s));
}

/** Falta perguntar à API dos links em que lugares o título, já lançado, está, ou o que ela disse já venceu. */
const faltaOGratis = (t) => Boolean(estado.links && !estado.links.parados && t.tmdb && !(t.estreia > hoje()) && !(t.deGracaAte > Date.now()));

/**
 * Procura as páginas que faltam e, com os links ligados, os lugares que só eles sabem. O dos títulos da lista fica guardado com eles;
 * sem resposta, o Abrir segue pela busca.
 */
export async function acharPaginas(titulos) {
  const { fonte } = estado;
  if (!fonte?.paginas) return;
  const vez = (t) => `${t.id}|${t.ondeEm || 0}`;
  const quais = titulos.map(comPaginas).filter((t) => !jaProcurados.has(vez(t)) && (ondeFaltaPagina(t).length || faltaOGratis(t)));
  for (let i = 0; i < quais.length; i += PAGINAS_POR_VEZ) {
    const leva = quais.slice(i, i + PAGINAS_POR_VEZ);
    for (const t of leva) procurando.add(t.id) && jaProcurados.add(vez(t));
    mudou();
    const achadas = await fonte.paginas(leva.map((t) => ({ ...t, em: ondeFaltaPagina(t), semGratis: faltaOGratis(t) })), { links: Boolean(estado.links) }).catch(() => null);
    for (const t of leva) {
      procurando.delete(t.id);
      if (!achadas) continue;
      const { links = {}, faltou, deGraca, naAssinatura, deGracaAte } = achadas.get(t.id) || {};
      const deAntes = paginas.get(t.id);
      paginas.set(t.id, { links: { ...deAntes?.links, ...linksDe(t), ...links }, pede: deAntes?.pede, em: faltou ? undefined : Date.now(), deGraca, naAssinatura, deGracaAte });
      if (estado.titulos.has(t.id) && !(faltou && !Object.keys(links).length)) guardar(comPaginas(estado.titulos.get(t.id)), { sozinho: true });
    }
    mudou();
    // O limite do Claude ou a internet acabou: o resto fica para a próxima abertura do app.
    if (!achadas) return;
  }
}

/** Pede ao servidor a página do Claro tv+ de um título que ainda está sem ela. */
async function pedirNoClaro(titulo) {
  const t = comPaginas(titulo);
  const falta = [...ondeVer(t), ...ondeAlugar(t)].some((s) => quemAbre(s) === "claro" && !s.link);
  if (!estado.fonte?.noClaro || !t.tmdb || !falta || pedindoNoClaro.has(t.id) || jaPedidosNoClaro.has(t.id)) return;
  pedindoNoClaro.add(t.id);
  mudou();
  const { link: claro, pede } = await estado.fonte.noClaro(t).then((achada) => (jaPedidosNoClaro.add(t.id), achada), () => ({}));
  pedindoNoClaro.delete(t.id);
  if (claro) {
    const deAntes = paginas.get(t.id);
    paginas.set(t.id, { ...deAntes, links: { ...deAntes?.links, claro }, pede });
    if (estado.titulos.has(t.id)) guardar(comPaginas(estado.titulos.get(t.id)), { sozinho: true });
  }
  mudou();
}

/** O título com o que o Claro diz dele, que o servidor pergunta agora se ainda não se sabe. */
export const saberDoClaro = (t) => pedirNoClaro(t).then(() => comPaginas(t));

const paginaDoClaro = (t) => comPaginas(t).onde?.assinatura?.find(({ s, link }) => s === "claro" && link);
/** Se ainda falta perguntar ao Claro sobre o título; e se ele já respondeu, mas a busca de lá não acha o que o TMDB diz que está lá. */
export const faltaPerguntarAoClaro = (t) => !paginaDoClaro(t) && !jaPedidosNoClaro.has(t.id);
export const sumiuDoClaro = (t) => !paginaDoClaro(t) && jaPedidosNoClaro.has(t.id);

/** As páginas do título que está na tela. A do Claro é só dele: da lista, quem cuida dela é o servidor (servidor/claro.js). */
export const acharPaginasDeste = (t) => Promise.all([acharPaginas([t]), pedirNoClaro(t)]);

/** As páginas do que a pessoa quer ver, para já estarem prontas quando ela escolher. */
export const acharPaginasDaLista = () => acharPaginas(lista().filter((t) => t.estado === "quero"));

/** O streaming da pessoa a que o título chegou há pouco, {s, em}. No Claro, o que pede mais alguma coisa não chegou a ela. */
export const novidadeDe = (t, agora = Date.now()) =>
  (!estado.noClaude && t.chegou && agora - t.chegou.em < DIAS_DA_NOVIDADE * UM_DIA && !(t.chegou.s === "claro" && pedeNoClaro(t)) ? t.chegou : null);

export function salvarAjustes(campos) {
  estado.ajustes = { ...estado.ajustes, ...campos };
  estado.guarda.salvarAjustes(estado.ajustes);
  mudou();
}

/** A cópia de segurança: a lista, os streamings, os tópicos, os pulados e o nome na placa, nunca senha nem chave. */
export function exportar() {
  const { meus, nomes, placa, topicos, pulados } = estado.ajustes;
  return JSON.stringify({ app: "quero-ver", versao: 1, em: new Date().toISOString(), titulos: lista(), ajustes: { meus, nomes, placa, topicos, pulados } });
}

/** Junta uma cópia à lista: o que já está aqui fica como está, e o visto continua visto. Devolve quantos entraram. */
export function importar(texto) {
  let copia;
  try {
    copia = JSON.parse(texto);
  } catch {
    throw new ErroDaFonte("copia");
  }
  if (copia?.app !== "quero-ver" || !Array.isArray(copia.titulos)) throw new ErroDaFonte("copia");
  let novos = 0;
  for (const bruto of copia.titulos) {
    const t = tituloConferido(bruto);
    if (!t || naLista(t)) continue;
    guardar({ ...t, adicionado: t.adicionado || Date.now() });
    novos++;
  }
  const { meus, nomes, placa, topicos, pulados } = copia.ajustes || {};
  if (!estado.ajustes.meus.length && Array.isArray(meus)) salvarAjustes({ meus, nomes: nomes || {}, comecou: true });
  if (!estado.ajustes.placa && umaLinha(placa, MAIOR_PLACA)) salvarAjustes({ placa: umaLinha(placa, MAIOR_PLACA) });
  if (topicosConferidos(topicos).length) salvarAjustes({ topicos: topicosConferidos([...estado.ajustes.topicos, ...topicos]) });
  if (osPulados(pulados).length) salvarAjustes({ pulados: osPulados([...estado.ajustes.pulados, ...pulados]) });
  return novos;
}

/** Troca os títulos que não vieram do TMDB (os trazidos do Claude) pelos de lá, para ganharem pôster e catálogo. */
export async function casarComTmdb() {
  if (estado.fonte?.nome !== "tmdb") return 0;
  let casados = 0;
  for (const t of lista().filter((x) => !x.tmdb)) {
    const achado = (await estado.fonte.buscar(t.titulo)).itens.find((a) => mesmaObra(t, a));
    if (!achado) continue;
    const daPessoa = { estado: t.estado, adicionado: t.adicionado, vistoEm: t.vistoEm, topicos: t.topicos, foraDeOrdem: t.foraDeOrdem };
    tirar(t.id);
    if (!estado.titulos.has(achado.id)) guardar({ ...achado, ...daPessoa });
    await completar(achado.id).catch(() => {});
    casados++;
  }
  return casados;
}
