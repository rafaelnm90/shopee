/** Os ajustes: os streamings da pessoa, o nome na placa, os avisos, a lista guardada na internet, as chaves, a cópia de segurança e os créditos. */

import { abrirAjudante, ajudantes, desligarAjudante, ligarAjudante } from "./ajudante.js";
import { avisosAgora, desligarAvisos, lembrarDesteCelular, testarAvisos } from "./avisos.js";
import { asHoras, avisar, h, icone, plural, quando } from "./base.js";
import { MAIOR_PLACA, casarComTmdb, estado, exportar, importar, lista, salvarAjustes } from "./nucleo.js";
import { temOriginais } from "./originais.js";
import { eloDeFora, explicar } from "./pecas.js";
import { pedirAoServidor } from "./servidor.js";
import { escolhaDeStreamings } from "./streamings.js";
import { conferirNaTv, perguntarPeloCelular } from "./vendo.js";

const secao = (titulo, ...conteudo) => h("section", null, h("h2", null, titulo), ...conteudo.filter(Boolean));

/**
 * O passo a passo e o campo de uma chave. O servidor confere com `quem` a deu e guarda no `caminho`; aceita, `aoGuardar`
 * recebe a resposta dele.
 */
function formularioDeChave({ id, rotulo, quem, caminho, passos, aoGuardar }) {
  const campo = h("input", { type: "text", id, autocomplete: "off", autocapitalize: "off", spellcheck: "false", required: true });
  const resposta = h("p", { class: "resposta", role: "status" });
  const botao = h("button", { type: "submit", class: "botao forte" }, "Conferir e guardar");
  return h("div", { class: "chave" },
    h("ol", { class: "passos" }, passos.map((passo) => h("li", null, passo))),
    h("form", {
      class: "formulario",
      onsubmit: async (evento) => {
        evento.preventDefault();
        botao.disabled = true;
        resposta.textContent = `Conferindo com o ${quem}…`;
        try {
          const guardada = await pedirAoServidor("PUT", caminho, { corpo: { chave: campo.value.trim() } });
          campo.value = "";
          resposta.textContent = "";
          aoGuardar(guardada);
        } catch (erro) {
          const recados = {
            chave: `O ${quem} não reconheceu essa chave. Copie de novo, inteira.`,
            // O número não ajuda quem lê, mas diz a quem conserta o app o que aconteceu.
            fora: `O ${quem} não respondeu como devia${erro.veio ? ` (erro ${erro.veio})` : ""}. A chave não foi guardada: tente de novo daqui a pouco.`,
          };
          resposta.textContent = recados[erro.motivo] || explicar(erro);
        } finally {
          botao.disabled = false;
        }
      },
    }, h("label", { for: id }, rotulo), campo, botao, resposta));
}

/** A chave do TMDB, que a primeira vez e os ajustes pedem do mesmo jeito. */
export const formularioDaChave = (aoGuardar) => formularioDeChave({
  id: "chave-tmdb", rotulo: "Chave da API", quem: "TMDB", caminho: "chave", aoGuardar,
  passos: [
    [eloDeFora("https://www.themoviedb.org/signup", "elo", "Crie a conta grátis no TMDB"), " e confirme pelo e-mail que eles mandam. Se já tem conta, vá para o 2."],
    ["Entre na ", eloDeFora("https://www.themoviedb.org/settings/api", "elo", "página da chave"), ". Se ainda não tem uma, peça a de uso pessoal."],
    "Copie a \"Chave da API\", a mais curta da página, e cole aqui.",
  ],
});

/** A chave dos links diretos, com que o Abrir cai na página de quase todo título. */
const formularioDosLinks = (aoGuardar) => formularioDeChave({
  id: "chave-links", rotulo: "API Key", quem: "Movie of the Night", caminho: "links/chave", aoGuardar,
  passos: [
    [eloDeFora("https://developers.movieofthenight.com/", "elo", "Crie a conta grátis no Movie of the Night"), ", ou entre na que já tem. Não pede cartão."],
    "Na página da conta, ache \"API Key\" e toque em \"Copy\". O plano grátis já vem ligado: não mexa nos outros.",
    "Cole aqui.",
  ],
});

function secaoDaPlaca() {
  const campo = h("input", { type: "text", id: "placa", maxlength: MAIOR_PLACA, value: estado.ajustes.placa, placeholder: "da Ana", autocomplete: "off", enterkeyhint: "done" });
  return secao("Nome na placa",
    h("form", {
      class: "formulario",
      onsubmit: (evento) => {
        evento.preventDefault();
        campo.blur();
        salvarAjustes({ placa: campo.value.trim() });
        avisar(campo.value.trim() ? "O letreiro da tela inicial já está com o nome." : "O letreiro voltou a dizer Quero Ver.");
      },
    }, h("label", { for: "placa" }, "Locadora…"), campo, h("p", { class: "apoio" }, "Aparece no letreiro da tela inicial, embaixo de Locadora."), h("button", { type: "submit", class: "botao" }, "Pôr na placa")));
}

/** Os que chegam sem a pessoa ter ido ver nada. */
const DOS_QUE_VEM_SOZINHOS = [
  "Quando sai episódio novo de uma série que você viu até onde vai, ele avisa no mesmo dia: a partir das 10h ou, na série da HBO, às 22h, a hora em que ela solta o episódio.",
  "E, quando um título da sua lista chega a um streaming que você assina, ele avisa de manhã, a partir das 10h.",
];

/** Os avisos no celular, que ele mesmo pode ter bloqueado. */
function secaoDosAvisos() {
  const corpo = h("div", { class: "avisos" });
  const teste = h("p", { class: "apoio", role: "status" });
  const botao = (rotulo, acao, classe = "botao") => h("button", { type: "button", class: classe, onclick: acao }, rotulo);
  let desenhada = null;

  async function testar() {
    teste.textContent = "Mandando…";
    teste.textContent = (await testarAvisos().catch(() => false))
      ? "Chegou. Está tudo certo."
      : "O aviso não apareceu em 20 segundos. Confira se o celular está com internet e se as notificações do Quero Ver e do Chrome estão ligadas nas configurações dele.";
  }

  function atualizar() {
    const agora = avisosAgora();
    if (agora === desenhada) return;
    desenhada = agora;
    teste.textContent = "";
    corpo.replaceChildren(...({
      desligados: [
        h("p", { class: "apoio" }, "Na hora em que acaba o filme ou o episódio que você foi ver, o celular pergunta se você viu até o fim. O Vi e o Ainda não vêm no próprio aviso."),
        ...DOS_QUE_VEM_SOZINHOS.map((frase) => h("p", { class: "apoio" }, frase)),
        botao("Ligar os avisos", perguntarPeloCelular),
      ],
      ligados: [
        h("p", { class: "apoio" }, "Ligados neste celular: na hora em que acaba o filme ou o episódio que você foi ver, ele pergunta se você viu até o fim."),
        ...DOS_QUE_VEM_SOZINHOS.map((frase) => h("p", { class: "apoio" }, frase)),
        h("div", { class: "botoes" }, botao("Mandar um de teste", testar), botao("Desligar", desligarAvisos)),
        teste,
      ],
      bloqueados: [
        h("p", { class: "apoio" }, `O celular está bloqueando os avisos do Quero Ver. Para liberar, ${matchMedia("(display-mode: standalone)").matches ? "segure o dedo no ícone do app, toque em Informações do app e em Notificações, e ligue" : "toque no ícone que fica à esquerda do endereço, no alto do Chrome, e em Permissões, e ligue as Notificações"}. Depois, feche e abra o app.`),
      ],
    })[agora]);
  }

  return { el: secao("Avisos no celular", corpo), atualizar };
}

/** A primeira versão do ajudante que se troca sozinha pela seguinte. */
const TROCA_SOZINHO = 5;

/** O aplicativo que olha a TV: como pôr no celular, e como estão os que já foram ligados. */
function secaoDoAjudante() {
  const corpo = h("div", { class: "avisos" });
  const el = secao("Marcar sozinho pela TV", corpo);
  const botao = (rotulo, acao, classe = "botao") => h("button", { type: "button", class: classe, onclick: () => Promise.resolve(acao()).catch((erro) => avisar(explicar(erro))) }, rotulo);
  const baixar = (rotulo, classe) => h("a", { class: classe, href: "/api/ajudante/aplicativo" }, icone("baixar"), rotulo);
  let desenhada = "";

  // Uma peça só, para continuar aberta quando o resto se redesenha.
  const asTvs = h("details", { class: "dobra" },
    h("summary", null, "O que cada TV conta a ele"),
    h("ul", { class: "por-tv" }, [
      ["Google TV e Android TV", "Contam o que está tocando, em que minuto está e se está em pausa. Para isso, você liga uma opção nela uma vez só: no ajudante, toque em Ver em tempo real, e ele mostra os passos."],
      ["Fire TV", "Conta o que está tocando. Antes, você liga uma opção nele uma vez só, a Depuração ADB: no ajudante, toque em Pôr outra TV, e ele mostra os passos. Alguns streamings, como o Claro tv+, escondem o que passa, e o ajudante lê o que está escrito na tela. Se ele não reconhecer o filme ou o episódio, pause por uns segundos, para o nome aparecer, e abra o ajudante."],
      ["LG, de 2014 em diante", "Só conta que streaming está aberto. Com ele aberto, o ajudante fotografa a tela de tempo em tempo e, quando aparece o nome de algo da sua lista, conta e marca sozinho. As fotos não ficam guardadas. Se não for você vendo, toque em Não sou eu, nas notificações."],
      ["Samsung, de 2016 em diante", "Só conta que streaming está aberto. Toque em Vamos assistir antes de começar."],
      ["Sorteio automático na TV", "É na Google TV e no Fire TV: acaba um episódio, e ele abre sozinho o de outra série. A chave fica no Sortear e nos seus tópicos."],
      ["O controle da TV", "Voltar, pausar, dar o play e avançar, em qualquer uma delas. Com a TV em uso, as teclas ficam no alto das notificações do celular, e o X as tira dali. No ajudante, estão no cartão de cada TV."],
      ["Timer para desligar", "No ajudante, no cartão da TV: ela desliga na hora que você escolher ou quando acabar o que está vendo. Quem a desliga é o celular: até lá, deixe-o ligado e no Wi-Fi dela."],
      ["Mais de uma", "No ajudante, você dá um nome a cada TV e escolhe quais ele olha."],
    ].map(([qual, conta]) => h("li", null, h("strong", null, qual), h("span", { class: "apoio" }, conta)))));

  const comoPor = () => /Android/.test(navigator.userAgent)
    ? h("ol", { class: "passos" },
      h("li", null, "Baixe o aplicativo. O Chrome avisa que ele pode ser nocivo, como avisa de todo aplicativo de fora da loja: siga em frente e, no fim, toque em Abrir.", baixar("Baixar o ajudante", "botao forte")),
      h("li", null, "Na primeira vez, o celular pede para você permitir que o Chrome instale aplicativos. Permita e toque em Instalar. É normal o Quero Ver se fechar nessa hora."),
      h("li", null, "Com a TV ligada e o celular no mesmo Wi-Fi que ela, volte aqui e ligue o ajudante. Ele mostra o resto.", botao("Ligar o ajudante", ligarAjudante, "botao forte")))
    : h("p", { class: "apoio" }, "Ele só existe para Android: abra o Quero Ver num celular Android para pôr o ajudante nele.");

  const linha = (a, daqui) => h("div", { class: "ajudante" },
    h("p", null, h("strong", null, daqui ? `${a.nome} (este celular)` : a.nome),
      h("span", { class: "apoio" }, a.tv ? `Olhando: ${a.tv}. Última olhada: ${quando(a.noticia)}, ${asHoras(a.noticia)}.`
        : a.noticia ? "Não está olhando nenhuma TV. Abra o ajudante para ligar a sua." : "Ainda não achou a TV. Abra o ajudante para escolher a sua.")),
    h("div", { class: "botoes" }, daqui && botao("Abrir o ajudante", abrirAjudante), botao("Desligar", () => desligarAjudante(a).then(conferirNaTv))));

  function atualizar() {
    const agora = ajudantes();
    const chave = JSON.stringify(agora);
    if (chave === desenhada) return;
    desenhada = chave;
    const { ligados, versao, daqui } = agora;
    el.hidden = !versao && !ligados.length;
    // Quem já o ligou vem aqui para abri-lo ou atualizá-lo: o que ele é fica embaixo.
    corpo.replaceChildren(...[
      ...ligados.map((a) => linha(a, a === daqui)),
      daqui && versao > daqui.versao && h("div", { class: "avisos" },
        // O ajudante só conta que versão ele é quando olha uma TV: antes da primeira, não dá para saber se é a de agora.
        h("p", null, !daqui.versao ? "Ele não acha a sua TV? A versão de agora pode conhecer mais marcas. É só instalar por cima."
          : daqui.versao >= TROCA_SOZINHO ? "Saiu uma versão nova do ajudante. Para ele se atualizar já, é só abri-lo. Se não der certo, instale por cima."
            : "Saiu uma versão nova do ajudante. É só instalar por cima. Dela em diante, ele se atualiza sozinho."),
        baixar("Atualizar o ajudante", daqui.versao && daqui.versao < TROCA_SOZINHO ? "botao forte" : "botao")),
      h("p", { class: "apoio" }, "O ajudante é um aplicativo pequeno, só para o celular: na TV não se instala nada. Ele vê, pela rede de casa, o que está aberto nela e, quando acaba um filme ou um episódio da sua lista, marca sozinho, sem você avisar. Se era outra pessoa vendo, toque em Não sou eu, nas notificações ou aqui. Só pergunta quando a TV não diz o nome do que passa. O que ela mostra fica só no seu Quero Ver."),
      asTvs,
      !daqui && versao && ligados.length > 0 && h("p", null, "Para pôr o ajudante também neste celular:"),
      !daqui && versao && comoPor(),
    ].filter(Boolean));
  }

  conferirNaTv();
  return { el, atualizar };
}

function secaoDaCopia() {
  const campo = h("textarea", { id: "copia", rows: 3, spellcheck: "false", autocomplete: "off" });
  const arquivo = h("input", { type: "file", id: "copia-arquivo", accept: ".json,application/json", class: "so-leitor" });
  const trazer = async (texto) => {
    try {
      const novos = importar(texto);
      campo.value = "";
      avisar(novos ? `${plural(novos, "título entrou", "títulos entraram")} na lista.` : "Tudo dessa cópia já estava na lista.");
      const casados = await casarComTmdb().catch(() => 0);
      if (casados) avisar(`${plural(casados, "título ganhou", "títulos ganharam")} o pôster e a ficha do TMDB.`);
    } catch (erro) {
      avisar(explicar(erro));
    }
  };
  arquivo.addEventListener("change", async () => {
    if (arquivo.files[0]) await trazer(await arquivo.files[0].text());
    arquivo.value = "";
  });
  const copiar = h("button", {
    type: "button", class: "botao", onclick: async () => {
      try {
        await navigator.clipboard.writeText(exportar());
        avisar("Lista copiada. Cole numa conversa ou nota sua para guardar.");
      } catch {
        campo.value = exportar();
        campo.focus();
        campo.select();
        avisar("Copie o texto que apareceu no campo.");
      }
    },
  }, icone("copiar"), "Copiar a lista");
  const baixar = !estado.noClaude && h("button", {
    type: "button", class: "botao", onclick: () => {
      const elo = h("a", { href: URL.createObjectURL(new Blob([exportar()], { type: "application/json" })), download: "quero-ver.json" });
      elo.click();
      setTimeout(() => URL.revokeObjectURL(elo.href), 60_000);
    },
  }, icone("baixar"), "Baixar o arquivo");
  return secao("Cópia da lista",
    h("p", { class: "apoio" }, estado.noClaude
      ? "Serve para levar a lista ao app instalado: copie aqui e cole lá, nos ajustes."
      : "A lista já fica guardada na internet. A cópia serve para trazer a lista de outro lugar ou guardar uma com você."),
    h("div", { class: "botoes" }, copiar, baixar),
    h("form", { class: "formulario", onsubmit: (evento) => {
      evento.preventDefault();
      if (campo.value.trim()) trazer(campo.value);
    } },
      h("label", { for: "copia" }, "Trazer uma cópia"), campo,
      h("div", { class: "botoes" }, h("button", { type: "submit", class: "botao" }, "Trazer o texto"), h("label", { for: "copia-arquivo", class: "botao" }, "Escolher um arquivo"), arquivo)));
}

/** Como está a lista na internet, em uma frase. */
function fraseDaNuvem({ situacao, faltam } = {}) {
  if (situacao === "salvando") return "Salvando…";
  if (situacao === "salvo") return faltam ? "Salvando…" : "Tudo salvo.";
  const quantas = faltam ? `${plural(faltam, "mudança espera", "mudanças esperam")} para ser${faltam === 1 ? "" : "em"} salva${faltam === 1 ? "" : "s"}. ` : "";
  if (situacao === "rede") return `${quantas}Sem internet agora; o app salva sozinho quando ela voltar.`;
  if (situacao === "entrar") return `${quantas}Entre de novo com a senha.`;
  return `${quantas}O servidor não respondeu; o app tenta de novo sozinho.`;
}

function secaoDaNuvem({ aoSair }) {
  const frase = h("p", { role: "status" });
  const atual = h("input", { type: "password", id: "senha-atual", autocomplete: "current-password", required: true });
  const nova = h("input", { type: "password", id: "senha-nova", autocomplete: "new-password", minlength: 6, required: true });
  const troca = h("form", {
    class: "formulario", hidden: true,
    onsubmit: async (evento) => {
      evento.preventDefault();
      try {
        await pedirAoServidor("POST", "senha", { corpo: { atual: atual.value, nova: nova.value } });
        // A senha nova tira os avisos de todos os celulares; os deste continuam.
        lembrarDesteCelular().catch(() => {});
        atual.value = nova.value = "";
        troca.hidden = true;
        avisar("Senha trocada. Os outros aparelhos vão pedir a nova.");
      } catch (erro) {
        avisar(erro.motivo === "senha" ? "A senha atual não confere." : explicar(erro));
      }
    },
  }, h("input", { type: "text", autocomplete: "username", value: "quero-ver", class: "so-leitor", tabindex: "-1", "aria-hidden": "true", readonly: true }),
    h("label", { for: "senha-atual" }, "Senha atual"), atual, h("label", { for: "senha-nova" }, "Senha nova"), nova,
    h("button", { type: "submit", class: "botao forte" }, "Trocar a senha"));
  const el = secao("Sua lista na internet",
    frase,
    // Cada pessoa tem o próprio endereço: no celular novo, é por ele que a lista volta.
    h("p", { class: "apoio" }, "Trocou ou resetou o celular? Abra no navegador ", h("strong", null, location.host), ", ponha a senha e a lista volta inteira."),
    h("div", { class: "botoes" },
      h("button", { type: "button", class: "botao", onclick: () => (troca.hidden = !troca.hidden) }, "Trocar a senha"),
      h("button", { type: "button", class: "botao", onclick: aoSair }, "Sair deste celular")),
    troca);
  return { el, atualizar: () => (frase.textContent = fraseDaNuvem(estado.nuvem || estado.guarda?.nuvem?.())) };
}

/**
 * Uma chave que já está guardada mostra só o botão de trocar; a que falta, o passo a passo aberto. O `como()` diz como ela está agora,
 * {tem, frase}, ou null quando ainda não serve. A de quem foi convidado por outra pessoa não se troca aqui, e a seção nem aparece.
 */
function secaoDaChave(titulo, { como, formulario, aoGuardar }) {
  const frase = h("p", { class: "apoio" });
  const chave = h("div", null, formulario((resposta) => {
    chave.hidden = true;
    aoGuardar(resposta);
  }));
  const trocar = h("button", { type: "button", class: "botao", onclick: () => (chave.hidden = !chave.hidden) }, "Trocar a chave");
  const el = secao(titulo, frase, trocar, chave);
  let tinha = null;
  function atualizar() {
    const agora = estado.chavesDaqui ? como() : null;
    el.hidden = !agora;
    if (!agora) return;
    frase.textContent = agora.frase;
    // Só quando ela chega ou falta: quem abriu o passo a passo para trocar não o perde na mudança seguinte da lista.
    if (agora.tem !== tinha) chave.hidden = agora.tem;
    trocar.hidden = !agora.tem;
    tinha = agora.tem;
  }
  return { el, atualizar };
}

/** Como estão os links diretos, em uma frase. */
function fraseDosLinks(links) {
  if (!links) return "Sem eles, o Abrir muitas vezes cai na tela inicial do streaming. Com esta chave, ele vai direto à página do título na HBO Max, Netflix, Prime Video, Disney+, Globoplay, Crunchyroll, Mercado Play, Pluto TV e outros, e a ficha mostra também onde ele está de graça. Você põe uma vez só, e ela vale para todos os celulares.";
  if (links.parados === "cota") return "As mil consultas grátis do mês acabaram. O que o app já achou continua abrindo direto, e o resto volta sozinho quando elas se renovarem.";
  if (links.parados === "chave") return "O Movie of the Night parou de aceitar a chave. Copie a de agora e troque aqui.";
  return "Ligados: o Abrir vai direto à página do título, e a ficha mostra também onde ele está de graça. A chave está guardada no servidor do app, e não no celular.";
}

export function criarTelaAjustes({ aoVoltar, aoSair, aoMudarChave, aoMudarLinks, versao }) {
  const el = h("section", { class: "tela ajustes", "aria-label": "Ajustes" });
  /** As seções que mudam com a tela aberta. */
  let vivas = [];

  function montar() {
    const partes = [
      h("header", { class: "barra-de-titulo" }, h("button", { type: "button", class: "botao-icone", "aria-label": "Voltar", onclick: aoVoltar }, icone("voltar")), h("h1", null, "Ajustes")),
      secao("Meus streamings", h("p", { class: "apoio" }, "Acenda os que você assina. Na prateleira, a etiqueta colorida é a do que dá para ver neles."), escolhaDeStreamings((meus, nomes) => salvarAjustes({ meus, nomes }))),
      secaoDaPlaca(),
    ];
    if (!estado.noClaude) {
      vivas = [
        avisosAgora() && secaoDosAvisos(),
        secaoDoAjudante(),
        secaoDaNuvem({ aoSair }),
        secaoDaChave("Links diretos", {
          // A API dos links conhece os títulos pelo número do TMDB: sem a chave dele, a dela não serve para nada.
          como: () => estado.fonte && { tem: Boolean(estado.links), frase: fraseDosLinks(estado.links) },
          formulario: formularioDosLinks,
          aoGuardar(links) {
            avisar("Chave guardada. O Abrir já procura a página de cada título.");
            aoMudarLinks(links);
          },
        }),
        secaoDaChave("Chave do TMDB", {
          como: () => ({
            tem: Boolean(estado.fonte),
            frase: estado.fonte ? "A chave está guardada no servidor do app, e não no celular." : "É ela que traz a busca, os pôsteres e os catálogos. Você põe uma vez só.",
          }),
          formulario: formularioDaChave,
          aoGuardar() {
            avisar("Chave guardada. A busca e os catálogos já funcionam.");
            aoMudarChave();
          },
        }),
      ].filter(Boolean);
      partes.push(...vivas.map((viva) => viva.el));
    }
    partes.push(secaoDaCopia());
    partes.push(secao("Sobre",
      h("p", { class: "apoio" }, estado.noClaude
        ? "Quem busca os títulos e os catálogos aqui é o Claude, pesquisando na internet, e só quando você pede. Confira no streaming antes de contar com um título."
        : ["Os dados e os pôsteres vêm do ", eloDeFora("https://www.themoviedb.org", "elo", "TMDB"), ". O onde assistir vem do ", eloDeFora("https://www.justwatch.com/br", "elo", "JustWatch"), estado.links ? ", e os links diretos, do " : ".", estado.links && eloDeFora("https://www.movieofthenight.com/about/api", "elo", "Movie of the Night"), estado.links && ".", " A sinopse que o TMDB só tem em inglês é escrita por uma IA a partir da ", eloDeFora("https://pt.wikipedia.org", "elo", "Wikipédia"), "."]),
      estado.noClaude && temOriginais() && h("p", { class: "apoio" }, "As capas originais vêm do ", eloDeFora("https://www.themoviedb.org", "elo", "TMDB"), ". O título que ainda não tem a dele aparece com uma capa desenhada."),
      !estado.noClaude && h("p", { class: "apoio menor", lang: "en" }, "This product uses the TMDB API but is not endorsed or certified by TMDB."),
      h("p", { class: "apoio menor" }, `Quero Ver ${versao}, com ${plural(lista().length, "título", "títulos")} na lista.`)));
    el.replaceChildren(...partes);
    atualizar();
  }

  const atualizar = () => vivas.forEach((viva) => viva.atualizar());

  return { el, nome: "Ajustes", aoEntrar: montar, aoMudar: atualizar };
}
