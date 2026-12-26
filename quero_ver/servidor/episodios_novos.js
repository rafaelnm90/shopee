/**
 * Os episódios novos (README.md, Decisões do Rafael). Todo dia, das dez da manhã em diante, o servidor pergunta ao TMDB por
 * cada série da lista que ainda pode ter episódio, uma a cada batida do relógio, e guarda o que saiu. Da que a pessoa tinha
 * visto até onde ia, os celulares recebem um aviso. A da HBO, que só solta o de hoje à noite, volta à fila na hora dele.
 *
 * O app faz a mesma conta ao abrir (conferirOnde, no nucleo.js). Esta é para quem não o abre, como quem vê pela TV: o ajudante
 * só reconhece lá o episódio que a lista já conhece.
 */

import { andamento, episodiosDe, noLugar, quemViu, sigla } from "../publico/js/episodios.js";
import { ondeVer } from "../publico/js/filtros.js";
import { noServico } from "../publico/js/servicos.js";
import { tituloConferido } from "../publico/js/titulo.js";
import { NOITE_DA_HBO, fonteTmdb } from "../publico/js/tmdb.js";
import { avisarCelulares } from "./avisos.js";
import { atualizarItem, lerItem } from "./lista.js";
import { lerJson } from "./segredos.js";

/** O relógio do Worker conta em UTC; o dia em que um episódio sai aqui é o de Brasília. */
const FUSO_DE_BRASILIA = -3 * 60 * 60_000;
const DEZ_DA_MANHA = 10;
/** As recusas do TMDB que serão as mesmas daqui a um minuto: a série que ele não tem mais e a chave que não vale. */
const SEM_VOLTA = ["sumiu", "chave"];

/** Os ids das séries da lista que ainda podem ter episódio, as de data mais próxima na frente. Da que está sem a ficha, nada se sabe. */
async function asDeHoje(banco) {
  const { results } = await banco.prepare(`
    SELECT id FROM itens
    WHERE id LIKE 'titulos/%' AND dados ->> 'tipo' = 'serie' AND dados ->> 'estado' = 'quero' AND dados ->> 'tmdb' IS NOT NULL
      AND dados ->> 'completo' = 1 AND dados ->> 'terminou' IS NULL
    ORDER BY dados ->> 'proximoEm' IS NULL, dados ->> 'proximoEm'`).all();
  return results.map(({ id }) => id);
}

/**
 * O aviso dos episódios `novos`, no formato do showNotification; o toque nele abre a ficha da série (sw.js). No dia em que saem,
 * ele diz hoje, e não que já estão lá: a hora certa ninguém conta. E só promete o streaming em que eles chegam `noMesmoDia`:
 * a série da TV de outro país pode demorar meses para chegar aqui.
 */
function avisoDe(t, novos, { hoje, meus, noMesmoDia }) {
  const [primeiro, ultimo] = [sigla(t, novos[0]), sigla(t, novos.at(-1))];
  const quais = novos.length > 2 ? `Do ${primeiro} ao ${ultimo}` : [...new Set([primeiro, ultimo])].join(" e ");
  const estreia = novos.length === episodiosDe(t).length;
  const saiu = novos.length > 1 ? `${hoje ? "Hoje tem" : "Saíram"} ${novos.length} episódios novos` : `${hoje ? "Hoje tem" : "Saiu"} episódio novo`;
  const lugares = ondeVer(t, meus);
  const certo = lugares.find(({ s }) => noMesmoDia.includes(s));
  const lugar = certo || lugares[0];
  const onde = lugar && noServico(lugar.s, lugar.nome);
  return {
    titulo: estreia ? `${hoje ? "Hoje estreia" : "Estreou"} ${t.titulo}` : `${saiu} de ${t.titulo}`,
    body: certo || !lugar ? `${[quais, onde].filter(Boolean).join(", ")}. Toque para abrir.` : `${quais}, lá fora. ${onde[0].toUpperCase()}${onde.slice(1)} pode demorar a chegar.`,
    ...(t.fundo && { image: `https://image.tmdb.org/t/p/w780${t.fundo}` }),
    // Um aviso por série: o desta semana toma o lugar do que ainda estiver na tela, e toca como o primeiro.
    tag: t.id,
    renotify: true,
    data: { id: t.id },
  };
}

/**
 * Pergunta por uma série e guarda o que saiu. Devolve como ela fica: "feita", "de noite", quando o episódio de hoje ainda vai
 * sair, ou "de novo", quando o aviso não chegou a nenhum celular e vale tentar outra vez.
 */
async function conferir(banco, gaveta, fonte, id, { dia, agora, insiste }) {
  const { dados } = await banco.prepare("SELECT dados FROM itens WHERE id = ?1").bind(id).first();
  const antes = tituloConferido(JSON.parse(dados));
  // A pessoa a tirou da lista depois das dez.
  if (!antes) return "feita";
  const { saiuEm, noMesmoDia, ...saiu } = await fonte.oQueSaiu(antes);
  const t = noLugar({ ...antes, ...saiu }, agora);
  const viu = quemViu(t);
  const novos = andamento(antes).proximo ? [] : episodiosDe(t).filter((e) => !viu(e));
  if (novos.length) {
    const { meus } = (await lerItem(banco, "ajustes/geral")) || {};
    // Enquanto o aviso não sai, a série fica como estava: é por aí que a batida seguinte sabe que ainda há o que avisar.
    if (!(await avisarCelulares(banco, gaveta, avisoDe(t, novos, { hoje: saiuEm === dia, meus, noMesmoDia }))) && insiste) return "de novo";
  }
  await atualizarItem(banco, id, dados, t);
  return t.proximoEm === dia ? "de noite" : "feita";
}

/**
 * A batida do relógio. `perguntar` é a pergunta ao TMDB (caminho, params). Na gaveta fica quem falta conferir no dia: agora
 * (`faltam`) e só à noite (`deNoite`).
 */
export async function conferirEpisodios(banco, gaveta, perguntar, agora) {
  const la = new Date(agora + FUSO_DE_BRASILIA);
  const hora = la.getUTCHours();
  if (hora < DEZ_DA_MANHA) return;
  const dia = la.toISOString().slice(0, 10);
  const guardado = await lerJson(gaveta, "episodios");
  const deHoje = guardado?.dia === dia;
  const deNoite = (deHoje && guardado.deNoite) || [];
  const [id, ...faltam] = [...(deHoje ? guardado.faltam : await asDeHoje(banco)), ...(hora < NOITE_DA_HBO ? [] : deNoite)];
  if (deHoje && !id) return;
  const guardar = (faltam, mais = []) => gaveta.guardar("episodios", JSON.stringify({ dia, faltam, deNoite: hora < NOITE_DA_HBO ? [...deNoite, ...mais] : [] }));
  if (!id) return guardar([]);
  // Antes da pergunta, ela vai para o fim da fila: a que falha, ou passa do tempo que o Worker dá a uma batida, não segura as outras.
  await guardar([...faltam, id]);
  const fonte = fonteTmdb({ perguntar, relogio: () => ({ dia, hora }) });
  const ficou = await conferir(banco, gaveta, fonte, id, { dia, agora, insiste: [DEZ_DA_MANHA, NOITE_DA_HBO].includes(hora) }).catch((erro) => {
    console.error("série não conferida:", erro.message);
    return SEM_VOLTA.includes(erro.motivo) ? "feita" : "de novo";
  });
  if (ficou !== "de novo") await guardar(faltam, ficou === "de noite" ? [id] : []);
}
