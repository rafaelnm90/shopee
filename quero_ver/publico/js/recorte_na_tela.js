/**
 * O que a lupa mostra quando a pessoa escreve um pedaço do catálogo, e não um nome (recorte.js): no alto, o que o app entendeu e a escolha
 * entre os filmes, as séries e os que têm aquilo no nome; embaixo, os da lista dela e os de cada lugar em que dá para ver, cada grupo com o
 * próprio botão de mais.
 */

import { avisar, h, normalizar, trocarFilhos } from "./base.js";
import { daParaVer, filtrar } from "./filtros.js";
import { estado, lista, procurarNaLupa } from "./nucleo.js";
import { explicar, grupoDeLinhas, jaViu, nomeDoRecorte, perguntarOnde, segmentos } from "./pecas.js";
import { dizerRecorte, lerRecorte } from "./recorte.js";
import { DO_CLARO, dadosDoServico, noServico } from "./servicos.js";

/** Quantos de cada lugar, e quantos da lista dela, aparecem antes do botão de mais. */
const DE_CADA_VEZ = 10;
const DA_LISTA = 6;
/** O título com o nome igual ao que ela escreveu, como "1917" e "Fantasia", só passa na frente do recorte quando muita gente votou nele. */
const VOTOS_DO_CONHECIDO = 1000;
/** Com esse nome, na lista dela, nos streamings dela, só no Claro e nos outros. */
const MAIS_GRUPOS = 5;

const minuscula = (frase) => frase.charAt(0).toLowerCase() + frase.slice(1);
const maiuscula = (frase) => frase.charAt(0).toUpperCase() + frase.slice(1);
const frase = (dita) => h("p", { class: "apoio" }, dita);

/** `escopo()` e `linha` são os da lupa; `aoAndar` roda quando a busca daqui começa e acaba, e `aoEscolher`, quando a pessoa muda a escolha do alto. */
export function criarRecorteNaTela({ escopo, linha, aoAndar, aoEscolher }) {
  const entendido = h("h2", { class: "entendido" });
  const escolha = h("div");
  const situacao = h("div", { class: "situacao", role: "status" });
  const grupos = Array.from({ length: MAIS_GRUPOS }, () => grupoDeLinhas(linha));
  const el = h("div", { class: "achados", hidden: true }, entendido, escolha, situacao, grupos.map((g) => g.el));

  let texto = "";
  /** O recorte do texto de agora, ou null, quando ele é um nome; e o que está na tela, que fica enquanto ela ainda escreve. */
  let doTexto = null;
  let recorte = null;
  /** O que vale no alto, "filme", "serie" ou "nome", e o tipo que ela escolheu com o dedo, que segue valendo de um texto para o outro. */
  let lado = "";
  let tocado = "";
  let seletor = null;
  let pedido = null;
  let andamento = false;
  let falha = "";
  /** O que já foi pedido aos streamings: mudou, a busca é outra. */
  let procurado = "";
  let mesmoNome = [];
  let daLista = [];
  let comLista = false;
  let aVista = DA_LISTA;
  /** Um para cada lugar: {nome, em, ids, sem, nota, itens, aVista, pagina, temMais, total}. */
  let lugares = [];

  const valendo = () => !el.hidden && lado !== "nome";
  /** Os streamings em que ela procura: o que o texto diz ou os da tela. */
  const quais = () => (recorte.servico ? [recorte.servico] : escopo()?.ids || estado.ajustes.meus);
  const chave = () => JSON.stringify([recorte, lado, quais()]);

  /** Onde procurar, do que interessa mais ao que interessa menos. O que só o Claro tem, entre os dela, vem à parte: pode pedir um canal. */
  function ondeProcurar() {
    const ids = quais();
    const semClaro = ids.filter((id) => id !== "claro");
    const em = (estes) => (estes.length > 1 ? "nos seus streamings" : noServico(estes[0], dadosDoServico(estes[0], estado.ajustes.nomes?.[estes[0]]).nome));
    const onde = !ids.length ? [] : semClaro.length && semClaro.length < ids.length
      ? [{ em: em(semClaro), ids: semClaro }, { nome: "Só no Claro tv+", em: em(["claro"]), ids: ["claro"], sem: semClaro, nota: DO_CLARO }]
      : [{ em: em(ids), ids, nota: semClaro.length ? "" : DO_CLARO }];
    if (!recorte.servico) onde.push({ em: ids.length ? "em outros streamings" : "nos streamings", ids: [], sem: ids });
    return onde.map((lugar) => ({ ...lugar, itens: [], aVista: DE_CADA_VEZ, pagina: 0, temMais: true, total: 0 }));
  }

  /** Os da lista que entram no recorte, na tela que tem o grupo dela: na frente, os que faltam ver e que dão para ver. */
  function olharALista() {
    comLista = estado.pronto;
    const lugar = (t) => (jaViu(t) ? 2 : 0) + (daParaVer(t, estado.ajustes.meus) ? 0 : 1);
    daLista = escopo() ? [] : filtrar(lista(), { ...recorte, tipo: lado }).sort((a, b) => lugar(a) - lugar(b) || (recorte.ordem === "nota" ? (b.nota || 0) - (a.nota || 0) : 0));
  }

  function desenhar() {
    const oQue = lado === "nome" ? "" : dizerRecorte(recorte, lado);
    entendido.textContent = oQue;
    entendido.hidden = !oQue;
    const emCima = new Set(mesmoNome.map((t) => t.id));
    const semOsDeCima = (titulos) => titulos.filter((t) => !emCima.has(t.id));
    const naSua = semOsDeCima(daLista);
    const dosLugares = lugares.map((lugar) => ({ ...lugar, lugar, titulos: semOsDeCima(lugar.itens).slice(0, lugar.aVista) }));
    const nada = !mesmoNome.length && !naSua.length && !dosLugares.some(({ titulos }) => titulos.length);
    const aMostrar = oQue ? [
      { nome: "Com esse nome", titulos: mesmoNome },
      { nome: "Na sua lista", quantos: naSua.length, titulos: naSua.slice(0, aVista), mais: naSua.length > aVista && [`Mais ${naSua.length - aVista} da sua lista`, () => {
        aVista = Infinity;
        desenhar();
      }] },
      ...dosLugares.map(({ em, nome = maiuscula(em), nota, total, titulos, itens, aVista: cabem, temMais, lugar }, i) => ({
        nome, quantos: total, titulos,
        dizer: titulos.length ? [nota && frase(nota)].filter(Boolean) : i || nada ? [] : [frase(total ? "Todos os que há aqui já estão na sua lista." : `Não achei ${minuscula(oQue)}.`)],
        mais: titulos.length > 0 && (temMais || itens.length > cabem) && [`Mais ${em}`, () => trazerMais(lugar)],
      })),
    ] : [];
    grupos.forEach((grupo, i) => grupo.mostrar(aMostrar[i] || {}));
    trocarFilhos(situacao, !oQue ? [] : falha ? [frase(falha), h("button", { type: "button", class: "botao", onclick: carregar }, "Tentar de novo")]
      : andamento ? [frase("Procurando…")] : procurado && nada ? [frase(`Não achei ${minuscula(oQue)}.`)] : []);
  }

  /** O título que tem esse nome, sem mais nada: o da lista dela e o que muita gente conhece. Sem resposta, fica só o recorte. */
  async function procurarOMesmoNome(sinal) {
    const igual = (t) => [t.titulo, t.original].some((nome) => normalizar(nome) === normalizar(texto));
    const dela = lista().filter(igual).map((t) => ({ ...t }));
    const { itens } = await estado.fonte.buscar(texto, { sinal }).catch(() => ({ itens: [] }));
    return [...dela, ...itens.filter((t) => igual(t) && t.votos >= VOTOS_DO_CONHECIDO && !dela.some(({ id }) => id === t.id))];
  }

  /** Traz as páginas que faltam para encher o lugar. Os da lista aparecem no grupo dela, e uma página inteira pode ser deles. */
  async function encher(lugar, meu) {
    while (lugar.itens.length < lugar.aVista && lugar.temMais) {
      const pagina = lugar.pagina + 1;
      const { itens, temMais, total } = await estado.fonte.catalogo({ ...recorte, tipo: lado, ids: lugar.ids, sem: lugar.sem, pagina }, { sinal: meu.signal });
      if (meu !== pedido) return;
      const jaEsta = new Set([...daLista, ...lugar.itens].map((t) => t.id));
      Object.assign(lugar, { pagina, temMais, total, itens: [...lugar.itens, ...itens.filter((t) => !jaEsta.has(t.id))] });
    }
  }

  /** Em que streaming está cada um dos que estão à vista. */
  async function verOnde(meu) {
    const semOnde = [...mesmoNome, ...lugares.flatMap((lugar) => lugar.itens.slice(0, lugar.aVista))].filter((t) => !t.onde);
    procurarNaLupa(meu, semOnde);
    await Promise.all(semOnde.map(async (t) => {
      const achado = await perguntarOnde(t, meu.signal);
      if (!achado || meu !== pedido) return;
      Object.assign(t, { onde: achado.onde, ondeEm: achado.ondeEm });
      desenhar();
    }));
    procurarNaLupa(meu, null);
  }

  function parar() {
    pedido?.abort();
    pedido = null;
    procurado = falha = "";
    andamento = false;
    lugares = [];
    mesmoNome = [];
  }

  async function carregar() {
    if (chave() === procurado) return desenhar();
    parar();
    const meu = (pedido = new AbortController());
    procurado = chave();
    andamento = true;
    olharALista();
    desenhar();
    aoAndar();
    const novos = ondeProcurar();
    try {
      const [comEsse] = await Promise.all([recorte.podeSerNome ? procurarOMesmoNome(meu.signal) : [], ...novos.map((lugar) => encher(lugar, meu))]);
      if (meu !== pedido) return;
      [mesmoNome, lugares] = [comEsse, novos];
    } catch (erro) {
      if (meu !== pedido) return;
      falha = explicar(erro);
      procurado = "";
    }
    andamento = false;
    desenhar();
    aoAndar();
    verOnde(meu);
  }

  async function trazerMais(lugar) {
    const meu = pedido;
    lugar.aVista += DE_CADA_VEZ;
    desenhar();
    try {
      await encher(lugar, meu);
    } catch (erro) {
      if (meu !== pedido) return;
      lugar.aVista -= DE_CADA_VEZ;
      avisar(explicar(erro));
    }
    if (meu !== pedido) return;
    desenhar();
    verOnde(meu);
  }

  /** As escolhas do alto só mudam quando o gênero só existe num dos tipos: quem toca numa continua com o foco nela. */
  function arrumarAEscolha() {
    const opcoes = [...recorte.tipos.map((tipo) => [tipo, nomeDoRecorte(tipo)]), ["nome", "Com esse nome"]];
    if (seletor?.opcoes !== opcoes.join()) {
      seletor = { opcoes: opcoes.join(), ...segmentos({ rotulo: "O que mostrar", opcoes, aoMudar(qual) {
        lado = qual;
        if (qual !== "nome") tocado = qual;
        aoEscolher();
      } }) };
      escolha.replaceChildren(seletor.el);
    }
    seletor.marcar(lado);
  }

  return {
    el,
    valendo,
    andando: () => andamento,
    /** O texto mudou. Devolve se a tela é do recorte: a do que ela escreve agora ou, enquanto não se sabe o que é, a do que já estava. */
    ler(novo) {
      texto = novo;
      doTexto = estado.fonte?.automatica ? lerRecorte(novo) : null;
      if (!doTexto) return valendo();
      parar();
      recorte = doTexto;
      lado = recorte.tipo || (recorte.tipos.includes(tocado) ? tocado : recorte.tipos[0]);
      aVista = DA_LISTA;
      el.hidden = false;
      arrumarAEscolha();
      olharALista();
      desenhar();
      return true;
    },
    /** Procura o que o texto pede. False é que ele é um nome, ou que ela quer os que têm aquilo no nome: aí quem procura é a lupa. */
    procurar() {
      if (!doTexto) {
        parar();
        el.hidden = true;
      } else if (lado === "nome") desenhar();
      else carregar();
      return valendo();
    },
    /** Ela quer os que têm o texto no nome. */
    peloNome() {
      if (!doTexto) return;
      lado = "nome";
      seletor.marcar(lado);
    },
    fechar() {
      parar();
      doTexto = null;
      tocado = "";
      el.hidden = true;
    },
    /** Mudou a lista, ou os streamings em que ela procura. */
    aoMudar() {
      if (!valendo()) return;
      if (procurado && chave() !== procurado) return carregar();
      if (comLista !== estado.pronto) olharALista();
      daLista = daLista.map((t) => estado.titulos.get(t.id) || t);
      desenhar();
    },
  };
}
