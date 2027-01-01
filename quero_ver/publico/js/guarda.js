/**
 * Onde a lista fica guardada. São duas guardas com os mesmos comandos, e o resto do app não sabe qual está usando:
 *
 * - guardaDaNuvem, no app instalado: grava no celular na hora (funciona sem internet) e manda ao servidor do app logo em
 *   seguida, sozinha. No celular novo ou resetado, a lista volta de lá.
 * - guardaDoClaude, na versão que abre dentro do Claude: o banco do próprio artifact, na conta da pessoa.
 *
 * Comandos: abrir({aoChegar, aoFalhar, aoMudarNuvem}), salvar(titulo, {sozinho}), apagar(id), salvarAjustes(ajustes) e, para o
 * que dá para buscar de novo (os catálogos do Claude, as sugestões do dia), lerCatalogos() e salvarCatalogo(chave, dados).
 * O aoChegar recebe {titulos, ajustes, confirmado}: sem a confirmação, uma lista vazia pode ser só a internet demorando. O
 * `sozinho` é o que o app soube sem a pessoa mexer em nada, como a ficha nova.
 */

import { lugaresDe, semLugar } from "./filtros.js";
import { nomeNoBrasil } from "./originais.js";
import { pedirAoServidor } from "./servidor.js";

const NO_CELULAR = "quero-ver:";
/** O servidor não aceita mais que isto de uma vez (RECEBE_POR_VEZ, no servidor/index.js); o resto vai na volta seguinte. */
const POR_VEZ = 100;
/** Nem mais letras que isto: no plano grátis, ele tem poucos milésimos de segundo para cada pedido. */
const LETRAS_POR_VEZ = 200_000;
const AJUSTES = "ajustes/geral";

const emListas = (pares, confirmado) => {
  const titulos = [];
  let ajustes = {};
  for (const [id, dados] of pares) {
    if (!dados) continue;
    if (id === AJUSTES) ajustes = dados;
    else if (id.startsWith("titulos/")) titulos.push({ ...dados, id: id.slice(8) });
  }
  return { titulos, ajustes, confirmado };
};

/**
 * O título como ele fica na guarda da nuvem: na ordem dele, quem também está na lista é só um número. O resto a lista já sabe, e numa
 * franquia de setenta cada um repetiria todos os que vêm antes.
 */
function semRepetirALista(t, daLista) {
  if (!t?.sequencia) return t;
  return { ...t, sequencia: { ...t.sequencia, antes: t.sequencia.antes.map((f) => (daLista(f.id) ? { id: f.id, ...(f.ate && { ate: f.ate }) } : f)) } };
}

/**
 * O título de volta, com a ordem inteira. Quem saiu da lista leva junto o que se sabia dele: a ordem vem sem ele e sem a hora em que foi
 * aprendida, e o app a pergunta de novo.
 */
function comALista(t, daLista) {
  if (!t.sequencia) return t;
  const antes = t.sequencia.antes.map((f) => {
    const outro = f.titulo ? null : daLista(f.id);
    return outro ? { ...outro, ...f, em: lugaresDe(outro), semOnde: semLugar(outro) } : f;
  });
  const sabidos = antes.filter((f) => f.titulo);
  return { ...t, sequencia: { ...t.sequencia, antes: sabidos, em: sabidos.length === antes.length ? t.sequencia.em : null } };
}

export function guardaDaNuvem({ loja = window.localStorage, trocar = (corpo) => pedirAoServidor("POST", "trocar", { corpo }), agora = Date.now, espera = 700 } = {}) {
  const ler = (nome, vazio) => {
    try {
      return JSON.parse(loja.getItem(NO_CELULAR + nome)) ?? vazio;
    } catch {
      return vazio;
    }
  };
  /** Cada item com a hora em que mudou: {"titulos/filme-603": {dados, mudou}}. O tirado fica com dados null até ser mandado. */
  let itens = ler("itens", {});
  /** Os ids que ainda não chegaram ao servidor. */
  let saida = new Set(ler("saida", []));
  /** Até onde este aparelho já leu as mudanças do servidor. */
  let ate = ler("ate", 0);
  /** A lista já veio inteira para cá: se está vazia, é vazia mesmo. */
  let inteira = ate > 0;
  let ouvir = {};
  let trocando = null;
  let deNovo = false;
  let relogio = null;
  let situacao = "salvo";

  const daLista = (id) => itens[`titulos/${id}`]?.dados;

  function contar() {
    const { titulos, ajustes } = emListas(Object.entries(itens).map(([id, i]) => [id, i.dados]));
    ouvir.aoChegar?.({ titulos: titulos.map((t) => comALista(t, daLista)), ajustes, confirmado: inteira });
  }

  function dizer(nova) {
    situacao = nova;
    ouvir.aoMudarNuvem?.({ situacao, faltam: saida.size });
  }

  function gravar() {
    for (const id of Object.keys(itens)) if (itens[id].dados === null && !saida.has(id)) delete itens[id];
    try {
      loja.setItem(NO_CELULAR + "itens", JSON.stringify(itens));
      loja.setItem(NO_CELULAR + "saida", JSON.stringify([...saida]));
      loja.setItem(NO_CELULAR + "ate", JSON.stringify(ate));
    } catch {
      ouvir.aoFalhar?.("cheio");
    }
  }

  /**
   * Entre dois aparelhos vale a mudança mais nova. O que o app soube `sozinho` só passa à frente do que ele já tinha: este celular pode
   * ainda não saber do episódio que o ajudante marcou, e a ficha nova, guardada por cima da cópia velha, o desmarcaria.
   */
  function mudar(id, dados, sozinho = false) {
    const antes = itens[id]?.mudou || 0;
    itens[id] = { dados, mudou: sozinho && antes ? antes + 1 : Math.max(agora(), antes + 1) };
    saida.add(id);
    gravar();
    // Várias mudanças seguidas vão juntas.
    clearTimeout(relogio);
    relogio = setTimeout(sincronizar, espera);
  }

  function receber(chegados) {
    let novidade = false;
    for (const { id, dados, mudou } of chegados) {
      if (itens[id] && itens[id].mudou >= mudou) continue;
      if (dados || itens[id]) novidade = true;
      itens[id] = { dados, mudou };
      saida.delete(id);
    }
    return novidade;
  }

  /** Os próximos que vão ao servidor, até onde ele dá conta de uma vez. O que passa disso sozinho vai sozinho. */
  function daVez() {
    const mudancas = [...saida].slice(0, POR_VEZ).map((id) => ({ id, ...itens[id] }));
    let letras = 0;
    const passou = mudancas.findIndex((m, i) => (letras += JSON.stringify(m).length) > LETRAS_POR_VEZ && i > 0);
    return passou < 0 ? mudancas : mudancas.slice(0, passou);
  }

  /** Manda o que falta e busca o que mudou nos outros aparelhos. Chamado de novo no meio, faz mais uma volta no fim. */
  function sincronizar() {
    clearTimeout(relogio);
    if (trocando) {
      deNovo = true;
      return trocando;
    }
    if (saida.size) dizer("salvando");
    trocando = (async () => {
      try {
        do {
          deNovo = false;
          const primeira = ate === 0;
          const mudancas = daVez();
          const resposta = await trocar({ desde: ate, mudancas });
          for (const m of mudancas) if (itens[m.id]?.mudou === m.mudou) saida.delete(m.id);
          const novidade = receber(resposta.itens);
          ate = resposta.ate;
          gravar();
          // A última remessa pode vir vazia, e é ela que diz que a lista acabou.
          const acabou = !inteira && !resposta.temMais;
          inteira ||= acabou;
          if (novidade || primeira || acabou) contar();
          if (saida.size || resposta.temMais) deNovo = true;
        } while (deNovo);
        dizer("salvo");
      } catch (erro) {
        dizer(erro.motivo || "fora");
      } finally {
        trocando = null;
      }
    })();
    return trocando;
  }

  return {
    nome: "nuvem",

    /** Já entrou alguma vez neste aparelho? Então o app abre com o que está no celular, mesmo sem internet. */
    temDados: () => ate > 0 || Object.keys(itens).length > 0,

    abrir(ouvintes) {
      ouvir = ouvintes;
      if (this.temDados()) contar();
      window.addEventListener("online", sincronizar);
      document.addEventListener("visibilitychange", () => {
        // Ao sair do app, o que falta vai logo; ao voltar, chega o que mudou em outro aparelho.
        if (saida.size || document.visibilityState === "visible") sincronizar();
      });
      window.addEventListener("storage", (evento) => {
        if (evento.key !== NO_CELULAR + "itens" || !evento.newValue) return;
        itens = ler("itens", {});
        saida = new Set(ler("saida", []));
        ate = ler("ate", 0);
        inteira ||= ate > 0;
        contar();
      });
    },

    /** Depois de entrar com a senha: tudo o que está neste celular vai, e tudo o que está no servidor vem. */
    recomecar() {
      ate = 0;
      saida = new Set(Object.keys(itens));
      gravar();
      return sincronizar();
    },

    sincronizar,
    nuvem: () => ({ situacao, faltam: saida.size }),
    salvar: (t, { sozinho } = {}) => mudar(`titulos/${t.id}`, semRepetirALista(t, daLista), sozinho),
    apagar: (id) => mudar(`titulos/${id}`, null),
    salvarAjustes: (ajustes) => mudar(AJUSTES, ajustes),

    /** Só neste aparelho: não precisa ir ao servidor. */
    lerCatalogos: async () => new Map(Object.entries(ler("catalogos", {}))),
    salvarCatalogo(chave, dados) {
      try {
        loja.setItem(NO_CELULAR + "catalogos", JSON.stringify({ ...ler("catalogos", {}), [chave]: dados }));
      } catch {
        // Sem espaço no celular: da próxima vez o app busca de novo.
      }
    },

    /** Tira tudo deste aparelho (o servidor continua com a lista). */
    esquecer() {
      clearTimeout(relogio);
      itens = {};
      saida = new Set();
      ate = 0;
      inteira = false;
      for (const nome of ["itens", "saida", "ate", "catalogos"]) loja.removeItem(NO_CELULAR + nome);
    },
  };
}

export function guardaDoClaude(db, { sorte = Math.random, pausa = (ms) => new Promise((p) => setTimeout(p, ms)) } = {}) {
  /** O que ainda não chegou ao banco: caminho → documento, ou null para apagar. Uma escrita por vez em cada caminho. */
  const esperando = new Map();
  const escrevendo = new Set();
  let ouvir = {};
  let titulos = null;
  let ajustes = null;
  /** A promessa do Map com os catálogos que o Claude já montou: lidos uma vez, abrem na hora em qualquer filtro. */
  let catalogos = null;

  function contar() {
    if (!titulos || !ajustes) return;
    // O que a pessoa acabou de mudar vale mais que a cópia do banco, que pode ter saído de lá antes.
    const pares = new Map([...titulos.pares, [AJUSTES, ajustes.dados]]);
    for (const [caminho, dados] of esperando) if (!caminho.startsWith("catalogos/")) pares.set(caminho, dados);
    ouvir.aoChegar?.(emListas(pares, titulos.confirmado && ajustes.confirmado));
  }

  async function escrever(caminho) {
    if (escrevendo.has(caminho)) return;
    escrevendo.add(caminho);
    let tentativas = 0;
    while (esperando.has(caminho)) {
      const dados = esperando.get(caminho);
      try {
        await (dados ? db.doc(caminho).set(JSON.parse(JSON.stringify(dados))) : db.doc(caminho).delete());
        if (esperando.get(caminho) === dados) esperando.delete(caminho);
        tentativas = 0;
      } catch (erro) {
        if (erro?.code === "unavailable" && ++tentativas < 3) {
          await pausa(600 + sorte() * 900);
          continue;
        }
        esperando.delete(caminho);
        ouvir.aoFalhar?.(erro?.code === "quota_exceeded" ? "cheio" : "guardar");
      }
    }
    escrevendo.delete(caminho);
  }

  function mudar(caminho, dados) {
    esperando.set(caminho, dados);
    escrever(caminho);
  }

  return {
    nome: "claude",

    abrir(ouvintes) {
      ouvir = ouvintes;
      const falhou = () => ouvir.aoFalhar?.("abrir");
      db.collection("titulos").onSnapshot((s) => {
        titulos = { pares: s.docs.map((d) => [`titulos/${d.id}`, d.data()]), confirmado: !s.metadata?.fromCache };
        contar();
      }, falhou);
      db.doc(AJUSTES).onSnapshot((s) => {
        ajustes = { dados: s.exists ? s.data() : null, confirmado: !s.metadata?.fromCache };
        contar();
      }, falhou);
    },

    salvar: (t) => mudar(`titulos/${t.id}`, t),
    apagar: (id) => mudar(`titulos/${id}`, null),
    salvarAjustes: (novos) => mudar(AJUSTES, novos),

    async lerCatalogos() {
      const comNomes = (catalogo) => ({ ...catalogo, itens: (catalogo.itens || []).filter((t) => t?.titulo).map((t) => ({ ...t, titulo: nomeNoBrasil(t) })) });
      catalogos ??= db.collection("catalogos").get().then((s) => new Map(s.docs.map((d) => [d.id, comNomes(d.data())])));
      try {
        return await catalogos;
      } catch (erro) {
        catalogos = null;
        throw erro;
      }
    },
    salvarCatalogo(chave, dados) {
      mudar(`catalogos/${chave}`, dados);
      this.lerCatalogos().then((todos) => todos.set(chave, dados)).catch(() => {});
    },
  };
}
