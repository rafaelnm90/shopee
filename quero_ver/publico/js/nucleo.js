/**
 * O coração do app: a lista e os ajustes na memória, o que acontece quando a pessoa mexe neles e quem quer saber das
 * mudanças. As telas leem o `estado` e chamam as funções daqui. A guarda (onde a lista fica) e a fonte (de onde vêm os
 * dados) são ligadas no começo pelo app.js, e nada mais no app precisa saber quais são.
 */

import { ErroDaFonte, idDoNome, normalizar } from "./base.js";
import { ondeVer } from "./filtros.js";
import { tituloConferido } from "./titulo.js";

const UM_DIA = 24 * 60 * 60 * 1000;
/** O TMDB atualiza o onde assistir todo dia; de 3 em 3 dias basta para uma lista de casa. */
const VALIDADE_DO_ONDE = 3 * UM_DIA;
const FICHAS_POR_ABERTURA = 40;
/** Por quantos dias o "Chegou na Netflix" fica no cartaz. */
const DIAS_DA_NOVIDADE = 14;
/** O maior nome que cabe embaixo do letreiro. */
export const MAIOR_PLACA = 24;

export const estado = {
  /** A lista já apareceu, nem que seja a cópia do celular. */
  pronto: false,
  /** A guarda respondeu: uma lista vazia é vazia mesmo. */
  confirmado: false,
  titulos: new Map(),
  ajustes: { meus: [], placa: "", comecou: false },
  guarda: null,
  fonte: null,
  nuvem: null,
  /** O app está aberto dentro do Claude, e não instalado pelo Chrome. */
  noClaude: false,
  /** Ainda não se sabe se há de onde buscar. */
  procurandoFonte: true,
};

const placaConferida = (v) => (typeof v === "string" ? v.replace(/\s+/g, " ").trim().slice(0, MAIOR_PLACA) : "");

const ouvintes = new Set();
let avisando = false;
let porNome = null;

export function ouvir(funcao) {
  ouvintes.add(funcao);
  return () => ouvintes.delete(funcao);
}

/** Junta as mudanças do mesmo instante num aviso só. */
function mudou() {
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
      estado.titulos = new Map(titulos.map(tituloConferido).filter(Boolean).map((t) => [t.id, t]));
      estado.ajustes = {
        meus: Array.isArray(ajustes.meus) ? ajustes.meus.filter((s) => typeof s === "string") : [],
        nomes: ajustes.nomes && typeof ajustes.nomes === "object" ? ajustes.nomes : {},
        placa: placaConferida(ajustes.placa),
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

function guardar(t) {
  const conferido = tituloConferido(t);
  estado.titulos.set(conferido.id, conferido);
  estado.guarda.salvar(conferido);
  mudou();
  return conferido;
}

function tirar(id) {
  estado.titulos.delete(id);
  estado.guarda.apagar(id);
  mudou();
}

/** Põe na lista (ou devolve para "Para ver" o que já foi visto) e completa a ficha. Devolve a função que desfaz. */
export function adicionar(t) {
  const antes = naLista(t);
  const { vistoEm, ...ficha } = antes || t;
  const item = guardar({ ...ficha, estado: "quero", adicionado: antes?.adicionado || Date.now() });
  if (!item.completo && estado.fonte?.automatica && item.tmdb) completar(item.id).catch(() => {});
  return () => (antes ? guardar(antes) : tirar(item.id));
}

export function remover(id) {
  const antes = estado.titulos.get(id);
  if (!antes) return () => {};
  tirar(id);
  return () => guardar(antes);
}

export function marcarVisto(t) {
  const antes = naLista(t);
  const item = guardar({ ...(antes || t), estado: "visto", adicionado: antes?.adicionado || Date.now(), vistoEm: Date.now() });
  if (!antes && !item.completo && estado.fonte?.automatica && item.tmdb) completar(item.id).catch(() => {});
  return () => (antes ? guardar(antes) : tirar(item.id));
}

export function editar(id, campos) {
  return guardar({ ...estado.titulos.get(id), ...campos });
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
  const doAntes = new Set(ondeVer(antes).map((s) => s.s));
  const chegou = antes.ondeEm ? ondeVer(ficha, meus).find((s) => meus.includes(s.s) && !doAntes.has(s.s)) : null;
  const { parecidos, ...campos } = ficha;
  return {
    ...antes,
    ...Object.fromEntries(Object.entries(campos).filter(([, v]) => v != null && v !== "" && !(Array.isArray(v) && !v.length))),
    // O onde assistir troca inteiro: o streaming de que o título saiu não pode ficar.
    onde: ficha.onde,
    sinopseEmIngles: ficha.sinopse ? ficha.sinopseEmIngles : antes.sinopseEmIngles,
    id: antes.id,
    estado: antes.estado,
    adicionado: antes.adicionado,
    vistoEm: antes.vistoEm,
    chegou: chegou ? { s: chegou.s, em: agora } : antes.chegou,
  };
}

/** Busca a ficha inteira de um título da lista e guarda. Devolve a ficha da fonte, que traz também os parecidos. */
export async function completar(id, opcoes) {
  const antes = estado.titulos.get(id);
  const { fonte } = estado;
  if (!antes || !fonte?.detalhar) throw new ErroDaFonte("sumiu");
  const ficha = await fonte.detalhar(antes, opcoes);
  const agora = estado.titulos.get(id);
  if (agora) guardar(juntarFicha(agora, ficha, estado.ajustes.meus));
  return ficha;
}

/** Ao abrir o app, confere de novo onde estão os títulos: primeiro os sem ficha, depois os de conferência mais antiga. */
export async function conferirOnde(agora = Date.now()) {
  if (!estado.fonte?.automatica) return 0;
  const vencidos = lista()
    .filter((t) => t.tmdb && (!t.completo || !t.ondeEm || agora - t.ondeEm > VALIDADE_DO_ONDE))
    .sort((a, b) => Number(Boolean(a.completo)) - Number(Boolean(b.completo)) || (a.ondeEm || 0) - (b.ondeEm || 0))
    .slice(0, FICHAS_POR_ABERTURA);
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

export const novidadeDe = (t, agora = Date.now()) => (t.chegou && agora - t.chegou.em < DIAS_DA_NOVIDADE * UM_DIA ? t.chegou : null);

export function salvarAjustes(campos) {
  estado.ajustes = { ...estado.ajustes, ...campos };
  estado.guarda.salvarAjustes(estado.ajustes);
  mudou();
}

/** A cópia de segurança: a lista, os streamings e o nome na placa, nunca senha nem chave. */
export function exportar() {
  const { meus, nomes, placa } = estado.ajustes;
  return JSON.stringify({ app: "quero-ver", versao: 1, em: new Date().toISOString(), titulos: lista(), ajustes: { meus, nomes, placa } });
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
  const { meus, nomes, placa } = copia.ajustes || {};
  if (!estado.ajustes.meus.length && Array.isArray(meus)) salvarAjustes({ meus, nomes: nomes || {}, comecou: true });
  if (!estado.ajustes.placa && placaConferida(placa)) salvarAjustes({ placa: placaConferida(placa) });
  return novos;
}

/** O título do TMDB que é o mesmo de um cadastrado à mão ou pelo Claude; null quando nenhum combina. */
function mesmaObra(t, achados) {
  const nomes = new Set([t.titulo, t.original].filter(Boolean).map(normalizar));
  return achados.find((a) => a.tipo === t.tipo
    && [a.titulo, a.original].some((n) => n && nomes.has(normalizar(n)))
    && (!t.ano || !a.ano || Math.abs(t.ano - a.ano) <= 1)) || null;
}

/** Troca os títulos que não vieram do TMDB (os trazidos do Claude) pelos de lá, para ganharem pôster e catálogo. */
export async function casarComTmdb() {
  if (estado.fonte?.nome !== "tmdb") return 0;
  let casados = 0;
  for (const t of lista().filter((x) => !x.tmdb)) {
    const achado = mesmaObra(t, await estado.fonte.buscar(t.titulo));
    if (!achado) continue;
    const daPessoa = { estado: t.estado, adicionado: t.adicionado, vistoEm: t.vistoEm };
    tirar(t.id);
    if (!estado.titulos.has(achado.id)) guardar({ ...achado, ...daPessoa });
    await completar(achado.id).catch(() => {});
    casados++;
  }
  return casados;
}
