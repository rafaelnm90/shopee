/**
 * O controle da TV no alto das notificações do celular, pelo lado do servidor (no_alto.js): quando ele está lá, o que mostra de cada TV e de
 * quanto em quanto tempo o celular olha só por causa dele.
 */

import assert from "node:assert/strict";
import { test } from "node:test";
import {
  DARK, DESLIGADA, DUNA, NA_HBO, NA_NETFLIX, NO_INICIO, QUARTO, SALA, SO_O_CONTROLE, UM_MINUTO, acaoDe, acompanhar, as, dono, episodios, foiVer, olhar, porNaLista, relogio, tocando, tocar,
} from "./sala_da_tv.mjs";

const NO_ALTO = 21;
/** O ajudante que põe o controle no alto olha estas TVs: a sozinha é a da sala. */
const ver = (minuto, tv, opcoes) => olhar(minuto, Array.isArray(tv) ? tv : [{ ...SALA, ...tv }], { versao: NO_ALTO, ...opcoes });
/** O que o celular diz do controle que já está no alto dele. */
const jaEstava = ({ tv }, calou = false) => ({ noAlto: { tv, calou } });

const NO_YOUTUBE = { ligada: true, app: "com.google.android.youtube.tv" };
const comFoto = (t) => ({ ...t, fundo: "/deitada.jpg", poster: "/capa.jpg" });
const teclas = (daVez, rotulo) => [{ tecla: "voltar", rotulo: "Voltar" }, { tecla: daVez, rotulo }, { tecla: "adiantar", rotulo: "Avançar" }];
const [PAUSAR, TOCAR, TROCAR] = [teclas("pausar", "Pausar"), teclas("tocar", "Dar play"), teclas("trocar", "Pausar ou dar play")];
const TIRAR = { desenho: "tirar", rotulo: "Tirar daqui", acao: `tirar-${SALA.tv}` };
const rotulosDe = (botoes) => botoes.map(({ rotulo }) => rotulo);
const noCartao = ({ cartoes: [{ botoes }] }, rotulo) => botoes.find((botao) => botao.rotulo === rotulo)?.toque;

/* Decisão do Rafael: README.md, o controle da TV sempre no alto das notificações. */
test("com a TV em uso, o controle fica no alto também com o que não é da lista: o nome do que passa, a TV, as teclas e o ponto", async () => {
  const bolo = (minuto, resto) => tocando(NO_YOUTUBE, "Receita de bolo", minuto, 12, resto);
  const veio = await ver(0, bolo(3));
  assert.deepEqual(veio.controle, {
    tv: SALA.tv, titulo: "Receita de bolo", texto: "YouTube · TV da sala", teclas: PAUSAR, posicao: 3 * UM_MINUTO, duracao: 12 * UM_MINUTO, capa: null, abrir: "", outros: [TIRAR],
  });
  // Nada é contado, e não há outro aviso. Com a tela do celular apagada, ninguém vê o controle.
  assert.deepEqual([veio.fixo, veio.espera, veio.apagada], [null, 20, 300]);

  const pausado = await ver(4, bolo(3, { tocando: false }));
  assert.deepEqual([pausado.controle.teclas, pausado.controle.posicao, pausado.espera], [TOCAR, 3 * UM_MINUTO, 60]);
  const noMenu = await ver(5, NO_YOUTUBE);
  assert.deepEqual([noMenu.controle.titulo, noMenu.controle.texto, noMenu.controle.posicao, noMenu.controle.duracao], ["TV da sala", "No YouTube", null, null]);
  // O canal ao vivo conta as horas do jeito dele, e o ponto não quer dizer nada.
  const aoVivo = await ver(6, { ...NA_HBO, tocando: true, titulo: "Jornal", posicao: as(0), duracao: null });
  assert.deepEqual([aoVivo.controle.titulo, aoVivo.controle.posicao, aoVivo.controle.duracao], ["Jornal", null, null]);
  const desconhecido = await ver(7, { ligada: true, app: "com.exemplo.tocador", tocando: true });
  assert.deepEqual([desconhecido.controle.titulo, desconhecido.controle.texto], ["TV da sala", "Em uso"]);
  // A que só diz que está ligada pode estar em qualquer coisa: uma tecla só pausa e toca.
  const calada = await ver(8, SO_O_CONTROLE);
  assert.deepEqual([calada.controle.titulo, calada.controle.texto, calada.controle.teclas, calada.espera], ["TV da sala", "Ligada agora", TROCAR, 60]);
  // Nos ajustes dela não há o que pausar.
  assert.equal((await ver(9, { ligada: true, app: "com.android.tv.settings" })).controle, null);
});

test("as versões até a 20 continuam como eram: nada do controle do alto, e o celular dorme com o que não é da lista", async () => {
  await porNaLista(DUNA);
  const dormindo = await olhar(0, tocando(NO_YOUTUBE, "Receita de bolo", 3, 12), { versao: 20 });
  assert.deepEqual([Object.hasOwn(dormindo, "controle"), Object.hasOwn(dormindo, "apagada"), dormindo.fixo, dormindo.espera], [false, false, null, null]);
  const { fixo, controle } = await olhar(1, tocando(NA_HBO, "Duna", 10, 155), { versao: 20 });
  assert.deepEqual([fixo.titulo, fixo.controle, controle], ["Duna na TV", { tv: SALA.tv, teclas: PAUSAR }, undefined]);
});

test("do título que se acompanha, ele tem a imagem, o ponto e a ficha, e o aviso comum sai: um não repete o outro", async () => {
  await porNaLista(comFoto(DUNA), { ...DARK, poster: "/dark.jpg" });
  const naTv = await ver(0, tocando(NA_HBO, "Duna", 10, 155));
  assert.deepEqual(naTv.controle, {
    tv: SALA.tv, titulo: "Duna", texto: "HBO Max · TV da sala", teclas: PAUSAR, posicao: 10 * UM_MINUTO, duracao: 155 * UM_MINUTO, capa: "https://image.tmdb.org/t/p/w780/deitada.jpg", abrir: `#t-${DUNA.id}`,
    outros: [{ desenho: "nao-sou-eu", rotulo: "Não sou eu", acao: `nao-${as(0)}` }, TIRAR],
  });
  // O que se acompanha pede a própria espera, que vale também com a tela apagada.
  assert.deepEqual([naTv.fixo, naTv.espera, naTv.apagada], [null, 20, undefined]);
  const emPausa = await ver(1, tocando(NA_HBO, "Duna", 11, 155, { tocando: false }));
  assert.deepEqual([emPausa.controle.teclas, emPausa.controle.posicao, emPausa.fixo], [TOCAR, 11 * UM_MINUTO, null]);

  // Sem a imagem deitada, a capa.
  const noutro = await ver(2, tocando(NA_NETFLIX, "Dark: T1 E2", 5, 50));
  assert.deepEqual([noutro.controle.titulo, noutro.controle.capa], ["Dark T1 E2", "https://image.tmdb.org/t/p/w500/dark.jpg"]);
});

test("o aviso comum só vem quando diz o que o controle não diz: uma pergunta ou o que falta para começar", async () => {
  await porNaLista(DUNA);
  const duvida = await ver(0, tocando(NA_HBO, "Duna", 10, 120));
  assert.deepEqual([duvida.fixo.titulo, duvida.fixo.botoes.map(([rotulo]) => rotulo), duvida.fixo.controle], ["Duna na TV?", ["Sou eu", "Não sou eu"], undefined]);
  assert.deepEqual([duvida.controle.titulo, duvida.controle.teclas], ["Duna", PAUSAR]);
  await tocar(1, acaoDe(duvida.fixo, "Não sou eu"));

  await foiVer(DUNA, { em: 60 });
  const esperando = await ver(60, NO_INICIO, { sessao: 60 });
  assert.deepEqual([esperando.controle, esperando.fixo.titulo], [null, "Duna"]);
  // Com a TV em outra coisa, o controle é do que passa nela, e o aviso, do que se espera.
  const noutra = await ver(61, tocando(NO_YOUTUBE, "Receita de bolo", 3, 12), { sessao: 60 });
  assert.deepEqual([noutra.controle.titulo, noutra.controle.abrir, noutra.fixo.titulo], ["Receita de bolo", "", "Duna"]);
});

test("depois do Não sou eu, o controle sai do alto: a TV está com outra pessoa", async () => {
  await porNaLista(DUNA);
  const naTv = (minuto) => tocando(NA_HBO, "Duna", 10 + minuto, 155);
  const conta = await ver(0, naTv(0));
  assert.equal(conta.controle.titulo, "Duna");
  const [{ rotulo, acao }] = conta.controle.outros;
  assert.deepEqual([rotulo, acao], ["Não sou eu", noCartao(conta, "Não sou eu")], "o mesmo botão no controle e no cartão");
  await tocar(1, acao);
  const calada = await ver(1.1, naTv(1.1), jaEstava(SALA));
  assert.deepEqual([calada.controle, calada.fixo], [null, null]);
  // Ligada de novo logo depois, no mesmo filme, ela ainda é de quem está vendo.
  await ver(1.3, DESLIGADA);
  assert.equal((await ver(1.5, naTv(1.5))).controle, null);
  await tocar(2, noCartao(calada, "Sou eu"));
  assert.equal((await ver(2.1, naTv(2.1))).controle.titulo, "Duna");
});

test("o botão de tirar tira só o controle, até a TV desligar, a pessoa o pôr de volta pelo cartão ou ir ver algo", async () => {
  const bolo = tocando(NO_YOUTUBE, "Receita de bolo", 3, 200);
  await tocar(1, (await ver(0, bolo)).controle.outros[0].acao);
  const sem = await ver(1, bolo, jaEstava(SALA));
  assert.deepEqual([sem.controle, sem.fixo, sem.espera, sem.dormir], [null, null, null, 300]);
  for (let minuto = 6; minuto <= 96; minuto += 5) assert.equal((await ver(minuto, bolo)).controle, null, `${minuto} minutos depois`);
  // No menu dela não há controle para pôr de volta.
  assert.equal(noCartao(await ver(97, NO_INICIO), "Pôr os botões nas notificações"), undefined);
  await tocar(98, noCartao(await ver(98, bolo), "Pôr os botões nas notificações"));
  const devolvido = await ver(98.1, bolo);
  assert.deepEqual([devolvido.controle.titulo, rotulosDe(devolvido.cartoes[0].botoes).includes("Pôr os botões nas notificações")], ["Receita de bolo", false]);

  await tocar(99, TIRAR.acao);
  await ver(99.1, DESLIGADA);
  assert.ok((await ver(100, bolo)).controle, "a TV desligou, e quem a ligou de novo pode ser ela");

  await tocar(101, TIRAR.acao);
  await foiVer(DUNA, { em: 102 });
  assert.equal((await ver(102, tocando(NA_HBO, "Duna", 1, 155), { sessao: 102 })).controle.titulo, "Duna");
  // Do que se acompanha, sem o controle, fica o aviso comum, com o que ela pode fazer: a conta segue.
  await tocar(103, TIRAR.acao);
  const contando = await ver(103, tocando(NA_HBO, "Duna", 2, 155), { sessao: 102, ...jaEstava(SALA) });
  assert.deepEqual([contando.controle, contando.fixo.titulo, contando.fixo.controle, contando.fixo.botoes, contando.espera], [null, "Duna na TV", undefined, [["Encerrar", "parar"]], 20]);
});

test("tirado o controle, quem diz que não é ela não tem o que pôr de volta: o Sou eu traz os dois", async () => {
  await porNaLista(DUNA);
  const naTv = (minuto) => tocando(NA_HBO, "Duna", 20 + minuto, 155);
  const [naoSouEu] = (await ver(0, naTv(0))).controle.outros;
  await tocar(1, TIRAR.acao);
  const botoes = (resposta) => rotulosDe(resposta.cartoes[0].botoes).filter((rotulo) => /sou eu|^Pôr/i.test(rotulo));
  assert.deepEqual(botoes(await ver(1, naTv(1))), ["Não sou eu", "Pôr os botões nas notificações"]);
  await tocar(2, naoSouEu.acao);
  const calada = await ver(2, naTv(2));
  assert.deepEqual(botoes(calada), ["Sou eu"]);
  await tocar(3, noCartao(calada, "Sou eu"));
  assert.equal((await ver(3, naTv(3))).controle.titulo, "Duna");
});

test("na tela inicial ele só fica se já estava, e por uns minutos: pode ser só a troca de um aplicativo por outro", async () => {
  const semNada = await ver(0, NO_INICIO);
  assert.deepEqual([semNada.controle, semNada.dormir], [null, 300], "com uma TV por perto, ele logo olha de novo");
  await ver(1, tocando(NO_YOUTUBE, "Receita de bolo", 3, 12));
  const voltou = await ver(2, NO_INICIO, jaEstava(SALA));
  assert.deepEqual([voltou.controle.titulo, voltou.controle.texto, voltou.controle.teclas], ["TV da sala", "Na tela inicial", TOCAR]);
  assert.ok((await ver(6, NO_INICIO, jaEstava(SALA))).controle);
  assert.equal((await ver(8, NO_INICIO, jaEstava(SALA))).controle, null);

  // A tela de descanso que a TV põe por cima do vídeo em pausa não é o fim dele.
  const descanso = { ...QUARTO, ligada: true, app: "com.netflix.ninja", tocando: false, titulo: "Farol", cru: '{"forca":"Dreaming"}' };
  await ver(20, [descanso]);
  const parada = await ver(50, [descanso], jaEstava(QUARTO));
  assert.deepEqual([parada.controle?.tv, parada.controle?.teclas, parada.controle?.texto], [QUARTO.tv, TOCAR, "TV do quarto, na tela de descanso"]);
  assert.equal((await ver(61, [descanso], jaEstava(QUARTO))).controle, null, "quarenta minutos depois, ninguém volta a ela");
});

test("a TV desligada o tira na hora, e a que não respondeu, só na segunda vez seguida", async () => {
  await ver(0, tocando(NO_YOUTUBE, "Receita de bolo", 3, 12));
  const falhou = await ver(1, { erro: "sem resposta" }, jaEstava(SALA));
  assert.deepEqual([falhou.controle, falhou.fixo, falhou.espera], [undefined, undefined, 15], "fica tudo como está, e o celular pergunta de novo logo");
  const sumiu = await ver(1.25, { erro: "sem resposta" }, jaEstava(SALA, true));
  assert.deepEqual([sumiu.controle, sumiu.dormir], [null, 300], "a que saiu da rede, quase sempre, está só desligada: ele logo olha de novo");
  for (const erro of ["outro-wifi", "sem-wifi"]) assert.equal((await ver(1.5, { erro })).dormir, 900, "longe de todas, ele dorme o de sempre");
  await ver(2, tocando(NO_YOUTUBE, "Receita de bolo", 5, 12));
  const apagada = await ver(3, DESLIGADA, jaEstava(SALA));
  assert.deepEqual([apagada.controle, apagada.fixo, apagada.dormir], [null, null, 300]);

  // Do que se acompanhava, a TV que se apagou diz onde a pessoa parou, no aviso comum.
  await porNaLista(DUNA);
  await acompanhar(60, 64, (minuto) => [{ ...SALA, ...tocando(NA_HBO, "Duna", minuto - 59, 155) }], { versao: NO_ALTO });
  await ver(65, { erro: "sem resposta" }, jaEstava(SALA));
  const { controle, fixo } = await ver(65.25, { erro: "sem resposta" }, jaEstava(SALA, true));
  assert.equal(controle, null);
  assert.match(fixo.texto, /Você parou em 5 min/);
});

test("com duas TVs em uso, vale a do que se acompanha, depois a que já estava no alto e a que está tocando", async () => {
  const noMenu = { ...SALA, ...NO_YOUTUBE };
  const passando = { ...QUARTO, ...tocando(NA_NETFLIX, "Farol", 10, 100) };
  assert.equal((await ver(0, [noMenu, passando])).controle.tv, QUARTO.tv);
  assert.equal((await ver(1, [noMenu, passando], jaEstava(SALA))).controle.tv, SALA.tv, "ele não pula de uma TV para a outra");
  await porNaLista(DUNA);
  await foiVer(DUNA, { em: 2 });
  const dela = { ...SALA, ...tocando(NA_HBO, "Duna", 1, 155) };
  assert.deepEqual((({ tv, titulo }) => [tv, titulo])((await ver(2, [passando, dela], { sessao: 2, ...jaEstava(QUARTO) })).controle), [SALA.tv, "Duna"]);
});

test("no sorteio automático, ele diz o que vem depois e passa ao seguinte; quando só o relógio sabe do fim, o aviso ainda pergunta", async () => {
  const item = (t, temporada, episodio, minutos) => ({
    id: t.id, temporada, episodio, ms: minutos * UM_MINUTO, nome: `${t.titulo} T${temporada} E${episodio}`, servico: t.onde.assinatura[0], link: `https://exemplo.invalid/${episodio}/pagina`, video: `https://exemplo.invalid/${episodio}`,
  });
  await porNaLista(DARK);
  relogio(0);
  await dono("PUT", "mistura", { em: as(0), topico: "", fila: [item(DARK, 1, 1, 50), item(DARK, 1, 2, 50)] });
  const naTv = (minuto) => tocando({ ...NA_NETFLIX, depurou: true }, "Dark", minuto, 50);
  await ver(0, { ...NO_INICIO, depurou: true }, { sessao: 0 });
  const { controle, fixo } = await ver(1, naTv(1), { sessao: 0 });
  assert.deepEqual([controle.titulo, controle.texto, controle.abrir, fixo], ["Dark T1 E1", "Netflix · Depois: Dark T1 E2", "#lista", null]);
  assert.deepEqual(controle.outros, [{ desenho: "pular", rotulo: "Pular", acao: "parar" }, TIRAR]);
  await tocar(2, controle.outros[0].acao);
  await ver(2, naTv(2), { sessao: 0 });
  const noUltimo = await ver(3, naTv(0.5), { sessao: 0 });
  assert.deepEqual([noUltimo.controle?.titulo, noUltimo.controle?.texto], ["Dark T1 E2", "Netflix · É o último da fila"]);

  await dono("PUT", "mistura", { em: as(100), topico: "", fila: [item(DARK, 1, 1, 50), item(DARK, 1, 2, 50)] });
  relogio(100);
  const noRelogio = await acompanhar(100, 155, [{ ...SALA, ...SO_O_CONTROLE }], { versao: NO_ALTO, sessao: 100 });
  assert.deepEqual([noRelogio.controle.titulo, noRelogio.fixo?.titulo, noRelogio.fixo?.controle], ["Dark T1 E1", "Dark T1 E1 acabou?", undefined]);
});

test("o que ela disse que vai ver e a TV não conta fica com o nome dela na ficha, o streaming mandado abrir, se houver, e a tecla do meio segue o que foi mandado por aqui", async () => {
  await foiVer(DARK, { partes: episodios([1, 1]) });
  await ver(0, SO_O_CONTROLE, { sessao: 0 });
  const naVez = await ver(1, SO_O_CONTROLE, { sessao: 0 });
  assert.deepEqual([naVez.controle.titulo, naVez.controle.texto, naVez.controle.teclas, naVez.fixo], ["Dark T1 E1", "TV da sala", PAUSAR, null]);
  const pausada = await ver(2, SO_O_CONTROLE, { sessao: 0, teclas: [[SALA.tv, "pausar", 1.5]] });
  assert.deepEqual(pausada.controle.teclas, TOCAR);

  await foiVer(DARK, { em: 60, partes: episodios([1, 1]), abrir: { s: "netflix", nome: "Netflix", link: "https://www.netflix.com/title/80100172", video: null } });
  await ver(60, SO_O_CONTROLE, { sessao: 60 });
  const mandado = await ver(61, SO_O_CONTROLE, { sessao: 60 });
  assert.deepEqual([mandado.controle.titulo, mandado.controle.texto], ["Dark T1 E1", "Netflix · TV da sala"]);
});
