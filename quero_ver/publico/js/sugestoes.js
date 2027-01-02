/**
 * A prateleira "Você também pode gostar": o que combina com a lista da pessoa e ainda não está nela. Com o TMDB, são os
 * recomendados a partir do que ela gostou e dos últimos que guardou, buscados uma vez por dia e a cada vez que ela diz do que
 * gostou. Com o Claude, aparecem na hora os títulos que ele já achou nos catálogos, os do gosto dela primeiro, e um toque pede
 * uma leva escolhida para ela.
 * Com a lista ainda vazia, a prateleira mostra o que os streamings da pessoa têm.
 */

import { ErroDaFonte, h, juntos, plural, trocarFilhos } from "./base.js";
import { jaAchados, ordenar, porGosto } from "./filtros.js";
import { NAO_GOSTOU, palpiteiros, peso, queGostou } from "./gosto.js";
import { estado, lista, naLista } from "./nucleo.js";
import { caixinhasVazias, cartaoDoCatalogo, convite, explicar, prateleira } from "./pecas.js";
import { dadosDoServico } from "./servicos.js";
import { semRepetirObra } from "./titulo.js";

const NA_PRATELEIRA = 20;
/** De quantos dos que ela gostou o pé da prateleira diz o nome. */
const NOMES_NO_PE = 3;
const UM_DIA = 24 * 60 * 60 * 1000;
/** Onde a guarda deixa as sugestões, ao lado dos catálogos do Claude. */
const GAVETA = "sugestoes";

export function criarSugestoes() {
  const pedir = h("button", { type: "button", class: "botao", onclick: pedirAoClaude }, "Pedir ao Claude");
  const caixas = prateleira(cartaoDoCatalogo, { nome: "Você também pode gostar", onde: "nas sugestões", acao: pedir });
  caixas.el.hidden = true;
  let itens = [];
  let andamento = "";
  let recado = "";
  let pedido = null;
  /** De que situação saiu o que está na tela: mudou a fonte, o que a pessoa assina ou do que ela gostou, a prateleira começa de novo. */
  let vista = "";
  let vez = 0;

  const meus = () => estado.ajustes.meus;
  /** Os da lista que o TMDB conhece, de que saem as sugestões dele. */
  const doTmdbNaLista = () => lista().filter((t) => t.tmdb);
  const comPeso = (titulos) => titulos.map((t) => `${t.id} ${peso(t)}`);
  const situacao = () => [estado.pronto, estado.procurandoFonte, estado.fonte?.nome, ...meus(), ...comPeso(lista().filter((t) => peso(t) !== 1)).sort()].join("|");
  const recentes = () => ordenar(lista(), "recentes");

  function desenhar() {
    const temLista = lista().length > 0;
    const doClaude = Boolean(estado.fonte && !estado.fonte.automatica);
    const vazia = itens.length ? null
      : andamento ? caixinhasVazias(6, "vagas")
      : doClaude && temLista ? convite("Quer uma sugestão?", "O Claude pesquisa títulos que combinam com a sua lista. Leva um ou dois minutos e usa o limite do seu plano.", ["Pedir ao Claude", pedirAoClaude])
      : null;
    caixas.el.hidden = !itens.length && !vazia;
    if (caixas.el.hidden) return;
    const titulo = temLista ? "Você também pode gostar" : meus().length ? "Nos seus streamings" : "Em alta nos streamings";
    caixas.mostrar(itens, { titulo, contagem: itens.length ? `— ${itens.length}` : "", vazia });
    pedir.hidden = !doClaude || !temLista || Boolean(andamento);
    const gostou = estado.fonte?.automatica && itens.length ? queGostou(doTmdbNaLista()).slice(0, NOMES_NO_PE).map((t) => t.titulo) : [];
    trocarFilhos(caixas.pe, andamento && doClaude ? [
      h("p", { class: "apoio pesquisando", role: "status" }, andamento),
      h("button", { type: "button", class: "botao", onclick: () => pedido?.abort() }, "Parar"),
    ] : recado ? [h("p", { class: "apoio", role: "status" }, recado)] : gostou.length ? [h("p", { class: "apoio" }, `Porque você gostou de ${juntos(gostou)}.`)] : []);
  }

  function mostrar(novos) {
    itens = novos.filter((t) => t?.id && t.titulo && !naLista(t)).slice(0, NA_PRATELEIRA);
    desenhar();
  }

  /** As de hoje, do TMDB. As de ontem ficam na tela até elas chegarem. */
  async function doTmdb(minha, guardada) {
    const titulos = palpiteiros(doTmdbNaLista());
    const chave = [...comPeso(titulos), ...meus()].join();
    if (guardada?.itens?.length) mostrar(guardada.itens);
    if (guardada?.chave === chave && Date.now() - guardada.em < UM_DIA) return;
    andamento = "Procurando";
    desenhar();
    try {
      pedido = new AbortController();
      const opcoes = { sinal: pedido.signal };
      const achados = titulos.some((t) => t.gostou !== NAO_GOSTOU)
        ? await estado.fonte.sugerir({ titulos, meus: meus(), jaTem: naLista }, opcoes)
        : (await estado.fonte.catalogo({ ids: meus() }, opcoes)).itens;
      if (minha !== vez) return;
      andamento = "";
      estado.guarda.salvarCatalogo(GAVETA, { chave, em: Date.now(), itens: achados.slice(0, NA_PRATELEIRA) });
      mostrar(achados);
    } catch {
      // Sem as de hoje, ficam as de ontem, ou nada: a prateleira é um extra, e não um erro para a pessoa resolver.
      if (minha !== vez) return;
      andamento = "";
      desenhar();
    }
  }

  async function aoEntrar() {
    vista = situacao();
    recado = "";
    // Uma pesquisa do Claude em andamento continua: sair e voltar para a tela não a perde.
    if (!estado.pronto || (andamento && !estado.fonte?.automatica)) return desenhar();
    const minha = ++vez;
    pedido?.abort();
    andamento = "";
    const guardados = await estado.guarda.lerCatalogos().catch(() => new Map());
    if (minha !== vez) return;
    if (estado.fonte?.automatica) return doTmdb(minha, guardados.get(GAVETA));
    const { daqui, deFora } = jaAchados(guardados, GAVETA, { ids: meus() });
    mostrar([...daqui, ...porGosto(deFora, lista())]);
  }

  /** Uma leva escolhida para a pessoa. Gasta do limite dela, por isso só sai do toque. */
  async function pedirAoClaude() {
    if (andamento) return;
    const minha = ++vez;
    const antes = itens;
    recado = "";
    andamento = "O Claude está pesquisando na internet. Pode levar um ou dois minutos.";
    pedido = new AbortController();
    desenhar();
    try {
      const juntar = (novos) => semRepetirObra([...novos, ...antes]);
      const novos = await estado.fonte.sugerir({ titulos: recentes(), servicos: meus().map((id) => dadosDoServico(id, estado.ajustes.nomes?.[id]).nome) }, {
        sinal: pedido.signal,
        aoChegar(parciais) {
          if (minha !== vez) return;
          andamento = `O Claude está escolhendo. ${plural(parciais.length, "título até agora", "títulos até agora")}.`;
          mostrar(juntar(parciais));
        },
      });
      if (minha !== vez) return;
      if (!novos.some((t) => !naLista(t))) throw new ErroDaFonte("nada-novo");
      andamento = "";
      estado.guarda.salvarCatalogo(GAVETA, { em: Date.now(), itens: novos });
      mostrar(juntar(novos));
    } catch (erro) {
      if (minha !== vez) return;
      andamento = "";
      recado = explicar(erro);
      itens = antes;
      desenhar();
    }
  }

  return {
    el: caixas.el,
    aoEntrar,
    /** Com a tela aberta, só o botão de cada caixinha muda: a que entrou na lista fica onde está até a pessoa voltar. */
    aoMudar: () => (situacao() === vista ? caixas.atualizar() : aoEntrar()),
  };
}
