/**
 * O título da lista quando chega a ficha nova dele: ela vale por cima da que já se conhecia, menos no que é da pessoa (o que ela viu, os
 * tópicos, as datas) e no que só se soube por outro caminho, como as páginas nos streamings e o que o Claro pede. O app usa ao conferir a
 * lista (nucleo.js), e o servidor, de madrugada (servidor/conferencia.js). Funções puras.
 */

import { anotar, episodiosDe, noLugar } from "./episodios.js";
import { eDela, noTmdb, ondeVer } from "./filtros.js";
import { quemAbre } from "./servicos.js";

const GRUPOS_DO_ONDE = ["assinatura", "gratis", "aluguel", "compra"];

/** Os endereços que o título já tem, por quem o abre: {streaming: endereço}. */
export const linksDe = ({ onde, deGraca = [], naAssinatura = [] }) => Object.fromEntries([...deGraca, ...naAssinatura, ...GRUPOS_DO_ONDE.flatMap((g) => onde?.[g] || [])].filter((s) => s.link).map((s) => [quemAbre(s), s.link]));

/**
 * O onde assistir com o que a API dos links sabe e o TMDB não: os lugares grátis que ele não diz e, do título que ele não acha
 * no Brasil, os de assinatura, no lugar do que se supunha pela estreia. Do que ele conhece vale a palavra dele, que é
 * conferida todo dia.
 */
export function comOsDosLinks(onde, { deGraca = [], naAssinatura = [] }) {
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
export const comOClaro = (onde, pede) => (onde?.assinatura ? { ...onde, assinatura: onde.assinatura.map(({ pede: _, ...s }) => (s.s === "claro" && pede ? { ...s, pede } : s)) } : onde);

/** O onde assistir com o endereço que `achar` der a cada streaming. */
export function comLinks(onde, achar) {
  if (!onde) return onde;
  const comLink = (s) => {
    const link = achar(s);
    return link ? { ...s, link } : s;
  };
  return { ...onde, ...Object.fromEntries(GRUPOS_DO_ONDE.filter((g) => onde[g]).map((g) => [g, onde[g].map(comLink)])) };
}

/** O título com a ficha nova e, em `chegou`, o streaming da pessoa (`meus`) em que ele não estava na conferência de antes. */
export function comAFichaNova(antes, ficha, meus, agora) {
  // O que o título pede no Claro não vem na ficha: vale o que já se sabia.
  const onde = comOClaro(ficha.onde, pedeNoClaro(antes));
  const deAntes = new Set(ondeVer(antes).map(({ s }) => s));
  const chegou = antes.ondeEm && ondeVer({ ...ficha, onde }, meus).find((s) => eDela(s, meus) && !deAntes.has(s.s));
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
