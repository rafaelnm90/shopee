/**
 * O arranque do Quero Ver. O mesmo app abre de dois jeitos:
 *
 * - instalado pelo Chrome, servido pelo servidor dele (servidor/index.js): dados do TMDB, lista guardada na internet;
 * - dentro do Claude, como artifact: quem busca é o próprio Claude, e a lista fica no banco do artifact.
 *
 * Aqui ficam só a escolha entre os dois, as rotas (#lista, #estante, #catalogos, #sorteio, #ajustes, #t-<id> e #na-tv, por onde o
 * ajudante traz a pessoa para dizer o que está vendo) e a barra de baixo.
 */

import { ajudanteFaltou } from "./js/ajudante.js";
import { aoResponderNoAviso, desligarAvisos, lembrarDesteCelular, respostasDosAvisos } from "./js/avisos.js";
import { ErroDaFonte, avisar, h, icone } from "./js/base.js";
import { fonteClaude } from "./js/claude.js";
import { criarFicha } from "./js/ficha.js";
import { guardaDaNuvem, guardaDoClaude } from "./js/guarda.js";
import { esperarAVez } from "./js/instalar.js";
import { acharPaginasDaLista, conferirOnde, estado, ligarFonte, ligarGuarda, ligarLinks, ouvir, procurarOQueFalta, saberMaisDaLista } from "./js/nucleo.js";
import { dizerOQueVe, marcarOQueViu } from "./js/o_que_viu.js";
import { lerCapas } from "./js/originais.js";
import { explicar } from "./js/pecas.js";
import { criarPergunta } from "./js/pergunta.js";
import { criarPorta } from "./js/porta.js";
import { pedirAoServidor } from "./js/servidor.js";
import { criarTelaAjustes } from "./js/tela_ajustes.js";
import { criarTelaCatalogos } from "./js/tela_catalogos.js";
import { criarTelaEstante } from "./js/tela_estante.js";
import { criarTelaLista } from "./js/tela_lista.js";
import { criarTelaSorteio } from "./js/tela_sorteio.js";
import { fonteTmdb } from "./js/tmdb.js";
import { conferirNaTv, esquecer, respondeuNoAviso } from "./js/vendo.js";
import { seguirAVersao } from "./js/versao_nova.js";

const VERSAO = "2.0";
/** Se a chave do TMDB já foi posta, para o app abrir sem internet do mesmo jeito que abre com ela. */
const TEM_CHAVE = "quero-ver:tem-chave";

estado.noClaude = typeof window.claude?.use === "function";

const casca = document.getElementById("casca");
const porta = criarPorta(document.getElementById("porta"));
const aoVoltar = () => voltar("#lista");
const telas = {
  lista: criarTelaLista({ aoVerTudo }),
  estante: criarTelaEstante({ aoVoltar, aoSortear }),
  catalogos: criarTelaCatalogos(),
  sorteio: criarTelaSorteio(),
  ajustes: criarTelaAjustes({ aoVoltar, aoSair: sair, aoMudarChave: () => ligarTmdb(true), aoMudarLinks, versao: VERSAO }),
};
const ficha = criarFicha(document.getElementById("ficha"), { aoFechar: () => voltar(`#${atual}`) });
const pergunta = criarPergunta(document.getElementById("pergunta"));

for (const tela of Object.values(telas)) {
  tela.el.hidden = true;
  document.getElementById("telas").append(tela.el);
}

/* As rotas. */

let atual = null;
/** Quantos passos a pessoa deu por dentro do app: sem nenhum, o voltar não pode sair dele. */
let passos = 0;
/** O passo de antes foi a lista: voltar para ela desfaz esse passo, em vez de empilhar outro. */
let veioDaLista = false;
let onde = null;
const rolagens = {};
/** A tela que não tem botão próprio na barra acende o de quem a abriu. */
const NA_BARRA = { estante: "lista" };

function trocarDeTela(nome) {
  if (atual) {
    rolagens[atual] = scrollY;
    telas[atual].el.hidden = true;
  }
  atual = nome;
  const tela = telas[nome];
  tela.el.hidden = false;
  tela.aoEntrar();
  scrollTo(0, rolagens[nome] || 0);
  document.title = nome === "lista" ? "Quero Ver" : `${tela.nome} · Quero Ver`;
  for (const elo of document.querySelectorAll(".barra a")) {
    if (elo.hash === `#${NA_BARRA[nome] || nome}`) elo.setAttribute("aria-current", "page");
    else elo.removeAttribute("aria-current");
  }
}

function seguirRota() {
  // A lista que estivesse aberta por cima da tela de antes deixaria esta sem responder ao toque.
  document.querySelector("dialog[open]")?.close();
  const nome = location.hash.slice(1);
  const id = nome.match(/^t-([a-z0-9-]+)$/)?.[1];
  if (!id) {
    const tela = telas[nome] ? nome : "lista";
    if (tela !== atual) trocarDeTela(tela);
    if (tela === "lista") veioDaLista = false;
  } else if (!atual) trocarDeTela("lista");
  casca.inert = Boolean(id);
  document.documentElement.classList.toggle("com-ficha", Boolean(id));
  if (id) {
    if (!ficha.aberta()) onde = document.activeElement;
    ficha.abrir(id);
  } else if (ficha.aberta()) {
    ficha.fechar();
    if (onde?.isConnected) onde.focus({ preventScroll: true });
  }
}

/** Volta um passo; se o voltar não levar a lugar nenhum (o app abriu direto numa ficha), vai para `destino`. */
function voltar(destino) {
  if (!passos) return location.replace(destino);
  passos -= 2; // O hashchange do voltar soma um.
  history.back();
  const naoVoltou = setTimeout(() => location.replace(destino), 300);
  addEventListener("hashchange", () => clearTimeout(naoVoltou), { once: true });
}

addEventListener("hashchange", () => {
  passos = Math.max(0, passos + 1);
  seguirRota();
  if (sabeAsRespostas) verNaTv();
});
history.scrollRestoration = "manual";

/** Entre as telas de baixo, o voltar do celular leva à lista, e dela para fora, em vez de refazer cada toque. */
function irPara(nome) {
  if (nome === atual) return scrollTo({ top: 0, behavior: "smooth" });
  if (atual === "lista") {
    veioDaLista = true;
    location.hash = nome;
  } else if (nome === "lista" && veioDaLista) voltar("#lista");
  else location.replace(`#${nome}`);
}

/** Vai ao sorteio e já sorteia, só do tópico. */
function aoSortear(topico) {
  telas.sorteio.sortearDe(topico);
  irPara("sorteio");
}

/** Abre a estante do começo, em "quero" ou "visto", com a lista inteira ou só um tópico dela. */
function aoVerTudo(qual, topico) {
  telas.estante.mostrar(qual, topico);
  delete rolagens.estante;
  irPara("estante");
}

const barra = document.querySelector(".barra");
barra.replaceChildren(...[["lista", "lista", "Minha lista"], ["sorteio", "dado", "Sortear"], ["catalogos", "catalogos", "Catálogos"]].map(([nome, desenho, rotulo]) =>
  h("a", {
    href: `#${nome}`, class: nome === "sorteio" ? "sortear" : null,
    onclick: (evento) => {
      evento.preventDefault();
      irPara(nome);
    },
  }, h("span", null, icone(desenho)), rotulo)));

/** Se as respostas dadas nos avisos já foram lidas: antes disso, a pergunta na tela podia ser uma que a pessoa já respondeu. */
let sabeAsRespostas = false;

async function perguntar() {
  if (!estado.pronto) return;
  for (const resposta of await respostasDosAvisos()) {
    const visto = respondeuNoAviso(resposta);
    if (visto) marcarOQueViu(visto);
    if (resposta.acao !== "abrir") continue;
    // Quem tocou no próprio aviso veio à ficha do título: responder aqui, ou ver o episódio novo, que o servidor pôs na lista.
    location.hash = `t-${resposta.id}`;
    conferirALista();
  }
  sabeAsRespostas = true;
  pergunta.desenhar();
  verNaTv();
}

/** Pergunta como vai na TV e, a quem veio pelo #na-tv, o que está vendo nela. Dentro do Claude não há ajudante. */
async function verNaTv() {
  if (estado.noClaude) return;
  const veioDizer = location.hash === "#na-tv";
  if (veioDizer) history.replaceState(null, "", "#lista");
  await conferirNaTv();
  if (veioDizer) dizerOQueVe();
}

let jaEstavaPronto = false;
ouvir(() => {
  // A lista acabou de chegar: a tela que abriu sem ela começa de novo.
  if (estado.pronto && !jaEstavaPronto && atual) telas[atual].aoEntrar();
  else if (atual) telas[atual].aoMudar();
  if (estado.pronto && !jaEstavaPronto) perguntar();
  jaEstavaPronto = estado.pronto;
  ficha.aoMudar();
  if (sabeAsRespostas) pergunta.desenhar();
});
// Quem volta do streaming encontra a pergunta na tela em que estava.
document.addEventListener("visibilitychange", () => {
  if (document.hidden) return;
  perguntar();
  conferirALista();
});
// Os avisos do celular abrem por cima do app sem tirá-lo da tela: quem os fecha já encontra o que acabou de desfazer neles.
window.addEventListener("focus", () => estado.noClaude || conferirNaTv());

/* Instalado pelo Chrome. */

const guarda = estado.noClaude ? null : guardaDaNuvem();
let abrindo = false;

function ligarTmdb(tem) {
  if (tem) localStorage.setItem(TEM_CHAVE, "sim");
  else localStorage.removeItem(TEM_CHAVE);
  if (tem !== (estado.fonte !== null) || estado.procurandoFonte) ligarFonte(tem ? fonteTmdb() : null);
}

/** A chave dos links entrou ou mudou: os títulos da lista que ficaram sem página são procurados já. */
function aoMudarLinks(links) {
  ligarLinks(links);
  acharPaginasDaLista();
}

/**
 * Confere os títulos da lista com o TMDB: ao abrir, a cada volta ao app e quando a internet volta. Antes vem o que mudou nos
 * outros aparelhos e o que o ajudante marcou: a ficha nova, guardada por cima, desfaria o Já vi que este celular ainda não sabe.
 */
async function conferirALista() {
  if (!guarda?.temDados() || porta.aberta()) return;
  await guarda.sincronizar();
  if (guarda.nuvem().situacao !== "salvo") return;
  await conferirOnde();
  await acharPaginasDaLista();
  await saberMaisDaLista();
}

/** O convite do link da primeira vez: sem ele, o servidor não deixa ninguém criar a senha. */
const convite = () => location.hash.match(/^#convite-([0-9a-f]{32})$/)?.[1];

/** Da primeira vez ou no celular novo: senha, chave e streamings. Com a lista já no celular, abre direto. */
async function abrirPorta() {
  if (abrindo) return;
  abrindo = true;
  try {
    let servidor = null;
    while (!servidor) {
      try {
        const resposta = await pedirAoServidor("GET", "estado");
        if (resposta.pedeConvite && !convite()) throw new ErroDaFonte("convite");
        servidor = resposta;
      } catch (erro) {
        if (guarda.temDados()) return;
        await porta.tentarDeNovo(explicar(erro));
      }
    }
    if (!guarda.temDados() || guarda.nuvem().situacao === "entrar") {
      await porta.senha({ nova: !servidor.temSenha, convite: convite() });
      navigator.storage?.persist?.();
      await guarda.recomecar();
      while (!estado.confirmado) {
        await porta.tentarDeNovo(explicar(guarda.nuvem().situacao));
        await guarda.sincronizar();
      }
    }
    if (convite()) history.replaceState(null, "", location.pathname + location.search);
    // A chave que falta e é de outra pessoa não se pede aqui: cada busca diz o que houve com ela.
    estado.chavesDaqui = !servidor.emprestadas;
    ligarTmdb(servidor.temChave || !estado.chavesDaqui);
    ligarLinks(servidor.links || null);
    if (!servidor.temChave && estado.chavesDaqui && !estado.ajustes.comecou && (await porta.chave())) ligarTmdb(true);
    if (!estado.ajustes.comecou) await porta.streamings();
    porta.fechar();
    conferirALista();
  } finally {
    abrindo = false;
  }
}

async function sair() {
  const { faltam } = guarda.nuvem();
  if (faltam) await guarda.sincronizar();
  if (guarda.nuvem().faltam) return avisar("Ainda há mudança por salvar. Saia quando a internet voltar.");
  await desligarAvisos().catch(() => {});
  await pedirAoServidor("POST", "sair").catch(() => {});
  guarda.esquecer();
  esquecer();
  localStorage.clear();
  location.replace(location.pathname);
}

/** O nome que veio do Compartilhar de outro aplicativo: sem o endereço, e só o que estiver entre aspas, quando houver. */
function nomeCompartilhado(busca) {
  const partes = new URLSearchParams(busca);
  const texto = [partes.get("titulo"), partes.get("texto")].filter(Boolean).join(" ").replace(/https?:\/\/\S+/g, " ").replace(/\s+/g, " ").trim();
  return (texto.match(/["“”']([^"“”']{2,80})["“”']/)?.[1] || texto).slice(0, 80).trim();
}

function iniciarNoCelular() {
  seguirAVersao();
  esperarAVez();
  ligarGuarda(guarda, { aoFalhar: (motivo) => avisar(explicar(motivo)) });
  if (guarda.temDados()) {
    ligarTmdb(localStorage.getItem(TEM_CHAVE) === "sim");
    guarda.sincronizar();
  }
  aoResponderNoAviso(perguntar);
  window.addEventListener("online", conferirALista);
  ouvir(() => estado.nuvem?.situacao === "entrar" && !porta.aberta() && abrirPorta());
  abrirPorta().then(() => {
    lembrarDesteCelular().catch(() => {});
    const nome = nomeCompartilhado(location.search);
    // O celular volta por este endereço quando o toque chama o ajudante e ele não está instalado.
    const semAjudante = new URLSearchParams(location.search).has("ajudante");
    if (!nome && !semAjudante) return;
    history.replaceState(null, "", location.pathname + location.hash);
    if (nome) return telas.lista.procurarPor(nome);
    ajudanteFaltou();
    avisar("Não achei o ajudante neste celular. Baixe-o de novo aqui nos ajustes.");
  });
}

/* Dentro do Claude. */

async function iniciarNoClaude() {
  // Uma versão nova do app recarrega a página de quem está com ele aberto: o que a pessoa digitava na busca volta.
  const comBusca = ["lista", "catalogos"];
  window.claude.hot?.snapshot?.(() => ({ buscas: comBusca.map((nome) => telas[nome].digitado()) }));
  window.claude.hot?.ready?.((antes) => comBusca.forEach((nome, i) => antes?.buscas?.[i] && telas[nome].procurarPor(antes.buscas[i])));
  const demora = setTimeout(() => avisar("Está demorando para abrir a sua lista. Confira a internet."), 10_000);
  const fonte = window.claude.use("sample").then((sample) => (sample ? fonteClaude(sample) : null)).catch(() => null);
  const [db] = await Promise.all([window.claude.use("db").catch(() => null), lerCapas()]);
  if (!db) {
    clearTimeout(demora);
    return porta.tentarDeNovo("O Claude não deixou abrir a sua lista aqui. Feche e abra o app de novo.").then(() => location.reload());
  }
  const parar = ouvir(() => {
    if (!estado.confirmado) return;
    parar();
    clearTimeout(demora);
    if (!estado.ajustes.comecou) porta.streamings().then(porta.fechar);
  });
  const pararDeEsperar = ouvir(() => {
    if (!estado.confirmado || !estado.fonte) return;
    pararDeEsperar();
    procurarOQueFalta();
  });
  ligarGuarda(guardaDoClaude(db), { aoFalhar: (motivo) => avisar(explicar(motivo)) });
  // Só depois da guarda: assim que a fonte chega, as telas leem o que ela já tinha achado.
  ligarFonte(await fonte);
}

seguirRota();
if (estado.noClaude) iniciarNoClaude();
else iniciarNoCelular();
