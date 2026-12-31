/** O Vamos assistir, pelo lado do servidor: qual TV abre o que a pessoa escolheu, quando ele começa a contar e o que ela lê até lá. */

import assert from "node:assert/strict";
import { test } from "node:test";
import { DARK, DESLIGADA, DUNA, NA_HBO, NA_NETFLIX, NO_INICIO, PELO_RELOGIO, QUARTO, SALA, acompanhar, ajudante, ambiente, as, daLista, dono, episodios, foiVer, olhar, porNaLista, relogio, tocando, tocar } from "./sala_da_tv.mjs";

const LINK = "https://play.hbomax.com/video/watch/duna";
const NA_REDE = { abrir: { s: "hbomax", link: LINK } };
const O_CONTROLE = "Entre na HBO Max com o controle e ponha o filme: eu conto e marco sozinho.";
const LG = { tv: "TV da varanda", tipo: "lg" };
/** A TV de outra casa, que daqui não responde. */
const LONGE = { ...QUARTO, erro: "outro-wifi" };
const MUDA = { aFundo: { som: "4321\n" } };

const naTv = async (minuto, tv, opcoes) => (({ fixo, espera, abrirNaTv }) => [fixo?.texto, espera, abrirNaTv])(await olhar(minuto, tv, { sessao: 0, versao: 10, ...opcoes }));
const abrir = (tv, link = LINK) => ({ tv, link, aplicativos: ["com.wbd.stream", "com.hbo.hbonow"] });
const gaveta = async (nome) => JSON.parse((await ambiente.BANCO.prepare("SELECT valor FROM segredos WHERE nome = ?1").bind(nome).first())?.valor ?? "null");

test("abre na TV que respondeu, conta desde que ele começa e marca sozinho no fim", async () => {
  await porNaLista(DUNA);
  await foiVer(DUNA, NA_REDE);
  assert.deepEqual(await naTv(0, [LONGE, { ...SALA, ...tocando(NA_NETFLIX, "Um jornal", 10, 60) }]), ["TV da sala está abrindo o filme na HBO Max.", 10, abrir(1)]);
  assert.deepEqual(await naTv(0.2, [LONGE, { ...SALA, ...NO_INICIO }]), ["TV da sala está abrindo o filme na HBO Max.", 10, null], "vai uma vez só");
  const naHbo = (minuto) => [LONGE, { ...SALA, ...(minuto > 156 ? NO_INICIO : tocando(NA_HBO, "Duna", minuto - 1, 155)) }];
  assert.deepEqual(await naTv(1, naHbo(1)), ["Começou agora. Marco sozinho quando acabar.", 60, null]);
  assert.deepEqual((await acompanhar(2, 160, naHbo, { versao: 10 })).avisos.map(([, titulo]) => titulo), ["Duna foi para Já vi"]);
  assert.equal((await daLista(DUNA)).estado, "visto");
});

test("a TV que recebeu e ainda mostra o de antes não conta como se fosse ele", async () => {
  await foiVer(DUNA, NA_REDE);
  const deAntes = (minuto) => ({ ...SALA, ...tocando(NA_HBO, "Friends", 5 + minuto, 22) });
  await naTv(0, [deAntes(0)]);
  assert.deepEqual(await naTv(0.5, [deAntes(0.5)]), ["TV da sala está abrindo o filme na HBO Max.", 10, null]);
  assert.equal((await dono("GET", "ajudante")).naTv.comecou, false);
  // A que não diz o que toca começa a contar logo que recebe; a que está calada ainda escolhe o perfil.
  await foiVer(DUNA, { em: 10, ...NA_REDE });
  await naTv(10, [{ ...QUARTO, ...NO_INICIO }], { sessao: 10 });
  assert.equal((await naTv(10.5, [{ ...QUARTO, ...NA_HBO, ...MUDA }], { sessao: 10 }))[0], "TV do quarto está abrindo o filme na HBO Max.");
  assert.equal((await naTv(11, [{ ...QUARTO, ...NA_HBO }], { sessao: 10 }))[0], `Começou agora. ${PELO_RELOGIO}`);
});

test("o endereço que o app ainda procura vai assim que chega; sem ele, segue só contando", async () => {
  const [T1E1] = episodios([1, 1]);
  const procurando = { servicos: [{ s: "hbomax", nome: "HBO Max" }], partes: [T1E1], abrir: { s: "hbomax" } };
  await foiVer(DARK, procurando);
  assert.deepEqual(await naTv(0, [{ ...SALA, ...NO_INICIO }]), ["Procurando o T1 E1 na HBO Max…", 5, null]);
  await dono("PUT", "vendo/endereco", { em: as(-5), abrir: { s: "hbomax", link: "https://play.hbomax.com/video/watch/de-outro-toque" } });
  assert.deepEqual(await naTv(0.1, [{ ...SALA, ...NO_INICIO }]), ["Procurando o T1 E1 na HBO Max…", 5, null]);
  await dono("PUT", "vendo/endereco", { em: as(0), ...NA_REDE });
  assert.deepEqual(await naTv(0.2, [{ ...SALA, ...NO_INICIO }]), ["TV da sala está abrindo o T1 E1 na HBO Max.", 10, abrir(0)]);

  // O app viu que não há, ou sumiu antes de responder.
  const comOControle = "TV da sala está ligada. Entre na HBO Max com o controle e ponha o T1 E1: eu conto e marco sozinho.";
  await foiVer(DARK, { em: 10, ...procurando });
  await dono("PUT", "vendo/endereco", { em: as(10), abrir: null });
  assert.deepEqual(await naTv(10, [{ ...SALA, ...NO_INICIO }], { sessao: 10 }), [comOControle, 10, null]);
  await foiVer(DARK, { em: 20, ...procurando });
  await naTv(20, [{ ...SALA, ...NO_INICIO }], { sessao: 20 });
  assert.deepEqual(await naTv(21, [{ ...SALA, ...NO_INICIO }], { sessao: 20 }), [comOControle, 10, null]);
  await dono("PUT", "vendo/endereco", { em: as(20), ...NA_REDE });
  assert.equal((await naTv(22, [{ ...SALA, ...NO_INICIO }], { sessao: 20 }))[2], null, "tarde demais para tomar a TV");
});

test("quando só se sabe a página do título, a TV a abre, e a pessoa fica sabendo que falta o play", async () => {
  await foiVer(DUNA, { abrir: { ...NA_REDE.abrir, pagina: true } });
  assert.deepEqual(await naTv(0, [{ ...SALA, ...NO_INICIO }]), ["TV da sala está abrindo a página do filme na HBO Max. Dê o play: eu conto e marco sozinho.", 10, abrir(0)]);
  await foiVer(DARK, { em: 10, servicos: [{ s: "hbomax", nome: "HBO Max" }], partes: episodios([1, 1]), abrir: { s: "hbomax" } });
  await dono("PUT", "vendo/endereco", { em: as(10), abrir: { ...NA_REDE.abrir, pagina: true } });
  assert.equal((await naTv(10, [{ ...SALA, ...NO_INICIO }], { sessao: 10 }))[0], "TV da sala está abrindo a página da série na HBO Max. Dê o play no T1 E1: eu conto e marco sozinho.");
});

test("o endereço torto, ou de um streaming que nenhuma TV diz que tem, não vai a TV nenhuma", async () => {
  for (const [minuto, errado] of [{ s: "hbomax", link: "javascript:alert(1)" }, { s: "x-netmovies", link: LINK }, { link: LINK }, 5, "hbomax"].entries()) {
    await foiVer(DUNA, { em: minuto, abrir: errado });
    assert.equal((await naTv(minuto, [{ ...SALA, ...NO_INICIO }], { sessao: minuto }))[2], null, JSON.stringify(errado));
  }
});

test("a TV que já está no que ela escolheu não abre de novo, e a que a pessoa pôs com o controle também não", async () => {
  const doisEpisodios = { partes: episodios([1, 1]), servicos: DARK.onde.assinatura, abrir: { s: "netflix", link: LINK } };
  const noEpisodio = (episodio) => [{ ...SALA, ...tocando(NA_NETFLIX, "Dark", 20, 50, { temporada: 1, episodio }) }];
  await foiVer(DARK, doisEpisodios);
  assert.deepEqual(await naTv(0, noEpisodio(1)), ["20 min de 50 min. Marco sozinho quando acabar.", 20, null]);
  await foiVer(DARK, { em: 100, ...doisEpisodios });
  assert.equal((await naTv(100, noEpisodio(2), { sessao: 100 }))[2].link, LINK, "noutro episódio, abre o que ela escolheu");
  // Com a TV que abre desligada, ela foi à outra e pôs o filme.
  await foiVer(DUNA, { em: 200, ...NA_REDE });
  await naTv(200, [{ ...SALA, ...DESLIGADA }, { ...LG, ...NO_INICIO }], { sessao: 200 });
  assert.equal((await naTv(201, [{ ...SALA, ...DESLIGADA }, { ...LG, ...NA_HBO, nome: "HBO Max" }], { sessao: 200 }))[0], "Começou agora. Marco sozinho quando acabar.");
  assert.equal((await naTv(202, [{ ...SALA, ...NO_INICIO }, { ...LG, ...NA_HBO, nome: "HBO Max" }], { sessao: 200 }))[2], null);
});

test("na TV que o celular não consegue abrir, diz o que fazer e conta quando ela entrar no streaming", async () => {
  await foiVer(DUNA, NA_REDE);
  assert.deepEqual(await naTv(0, [LONGE, { ...LG, ...NO_INICIO }]), [`TV da varanda está ligada. ${O_CONTROLE}`, 10, null]);
  assert.deepEqual((await dono("GET", "ajudante")).naTv.texto, `TV da varanda está ligada. ${O_CONTROLE}`);
  const naHbo = { ...LG, ligada: true, app: "com.wbd.stream", nome: "HBO Max" };
  assert.equal((await naTv(1, [LONGE, naHbo]))[0], "Começou agora. Marco sozinho quando acabar.");
  assert.equal((await naTv(11, [LONGE, naHbo]))[0], "10 min de 2h35. Marco sozinho quando acabar.");

  // Ela já estava aberta em outra coisa quando a pessoa tocou.
  await foiVer(DUNA, { em: 30, ...NA_REDE });
  assert.equal((await naTv(30, [{ ...LG, ...NA_NETFLIX, nome: "Netflix" }], { sessao: 30 }))[0], `TV da varanda está ligada. ${O_CONTROLE}`);
  await foiVer(DUNA, { em: 40 });
  assert.equal((await naTv(40, [{ ...SALA, ...tocando(NA_HBO, "Friends", 5, 22) }], { sessao: 40 }))[0], "TV da sala já está na HBO Max. Ponha o filme: eu conto e marco sozinho.");
});

test("com a TV desligada, espera ela ligar para abrir, por uns vinte minutos", async () => {
  await foiVer(DUNA, NA_REDE);
  assert.deepEqual(await naTv(0, [{ ...SALA, ...DESLIGADA }]), ["TV da sala está desligada. Ligue, e eu abro o filme nela.", 10, null]);
  assert.deepEqual(await naTv(12, [{ ...SALA, ...NO_INICIO }]), ["TV da sala está abrindo o filme na HBO Max.", 10, abrir(0)]);

  await foiVer(DUNA, { em: 100, ...NA_REDE });
  await naTv(100, [{ ...SALA, ...DESLIGADA }], { sessao: 100 });
  assert.deepEqual(await naTv(121, [{ ...SALA, ...NO_INICIO }], { sessao: 100 }), [`TV da sala está ligada. ${O_CONTROLE}`, 60, null], "depois disso, ninguém toma a TV de quem a ligou");
  assert.deepEqual(await naTv(122, [{ ...SALA, ...DESLIGADA }], { sessao: 100 }), ["TV da sala está desligada. Ligue, e eu começo a contar.", 60, null]);
});

test("o toque dela acorda a TV desligada, se nenhuma outra pode estar ali; a que não acorda espera ser ligada", async () => {
  const desligada = { ...SALA, ...DESLIGADA };
  const naDaVersao = (minuto, tvs, versao = 11) => naTv(minuto, tvs, { sessao: minuto - (minuto % 10), versao });
  await foiVer(DUNA, NA_REDE);
  assert.deepEqual(await naDaVersao(0, [LONGE, desligada]), ["TV da sala está ligando, para abrir o filme na HBO Max.", 10, { ...abrir(1), acordar: true }]);
  assert.deepEqual(await naDaVersao(0.2, [LONGE, { ...SALA, ...NO_INICIO }]), ["TV da sala está abrindo o filme na HBO Max.", 10, null]);
  assert.equal((await naDaVersao(1, [LONGE, { ...SALA, ...NA_HBO }]))[0], `Começou agora. ${PELO_RELOGIO}`);

  await foiVer(DUNA, { em: 10, ...NA_REDE });
  await naDaVersao(10, [desligada]);
  await ajudante("abriu", { link: LINK, disse: "continua desligada" });
  assert.deepEqual(await naDaVersao(10.2, [desligada]), ["TV da sala está desligada. Ligue, e eu abro o filme nela.", 10, null], "ninguém insiste");
  assert.deepEqual((await naDaVersao(12, [{ ...SALA, ...NO_INICIO }]))[2], abrir(0));

  // A ligada também sai da tela inicial ou da entrada em que está. A que toca algo tem alguém vendo, e só recebe o endereço.
  await foiVer(DUNA, { em: 14, ...NA_REDE });
  assert.deepEqual(await naTv(14, [{ ...SALA, ...NO_INICIO }], { sessao: 14, versao: 11 }), ["TV da sala está abrindo o filme na HBO Max.", 10, { ...abrir(0), acordar: true }]);
  assert.equal((await naTv(14.2, [desligada], { sessao: 14, versao: 11 }))[0], "TV da sala está desligada. Ligue, e eu começo a contar.", "só diz que está ligando a TV que ele acordou");
  await foiVer(DUNA, { em: 17, ...NA_REDE });
  assert.deepEqual((await naTv(17, [{ ...SALA, ...tocando(NA_NETFLIX, "Dark", 5, 50) }], { sessao: 17, versao: 11 }))[2], abrir(0));

  // Quem está no quarto, com a TV dele desligada, não acende a da sala.
  const noQuarto = "TV da sala está desligada. Ligue, e eu abro o filme nela.";
  await foiVer(DUNA, { em: 20, ...NA_REDE });
  for (const outra of [{ ...LG, erro: "sem resposta" }, { ...QUARTO, ...DESLIGADA }]) assert.deepEqual(await naDaVersao(20, [desligada, outra]), [noQuarto, 10, null], outra.tv);
  await foiVer(DUNA, { em: 30, ...NA_REDE });
  assert.deepEqual(await naDaVersao(30, [desligada], 10), [noQuarto, 10, null], "o ajudante de antes não a acorda");
});

test("quem desiste antes de a TV responder deixa na gaveta quanto esperou por ela", async () => {
  await foiVer(DUNA);
  relogio(0.5);
  await dono("PUT", "vendo", { t: null, id: DUNA.id });
  const { em, noticia, fim, paradoEm } = await gaveta("vendo");
  assert.deepEqual([noticia, fim, paradoEm - em], [undefined, "acabou", 30_000]);
});

test("a TV de outra casa, com o Wi-Fi nos mesmos endereços, não impede o toque de acordar a daqui", async () => {
  const [desligada, muda] = [{ ...SALA, ...DESLIGADA }, { erro: "sem resposta" }];
  const varanda = { ...LG, ...NO_INICIO };
  /** Se o toque, neste minuto, acorda a da sala, com a da varanda sem responder. */
  const acorda = async (minuto) => {
    await foiVer(DUNA, { em: minuto, ...NA_REDE });
    return (await naTv(minuto, [desligada, { ...LG, ...muda }], { sessao: minuto, versao: 11 }))[2]?.acordar ?? false;
  };
  const olhou = (minuto, ...tvs) => olhar(minuto, tvs, { versao: 11 });
  const esquecer = () => ambiente.BANCO.prepare("DELETE FROM segredos WHERE nome = 'vizinhas'").run();

  assert.equal(await acorda(0), false, "ninguém sabe ainda onde fica a outra");
  await olhou(20, varanda, { ...SALA, erro: "sem-wifi" });
  assert.equal(await acorda(25), false, "do celular sem Wi-Fi, nada se aprende");
  // Desligada, a da sala responderia: se ela se calou com a da varanda respondendo, as duas não estão na mesma casa.
  await olhou(30, varanda, { ...SALA, ...muda });
  assert.equal(await acorda(50), true);
  // Quem já usava o ajudante não espera voltar à outra casa: o que as duas contaram antes já diz.
  await esquecer();
  assert.equal(await acorda(80), true);
  assert.deepEqual(await gaveta("vizinhas"), { [LG.tv]: { [SALA.tv]: false } });
  // As que já responderam juntas ficam na mesma casa, mesmo que depois uma se cale. A que esqueceu o celular também está ali.
  await olhou(110, varanda, { ...SALA, erro: "nao-conhece" });
  await olhou(115, varanda, { ...SALA, ...muda });
  assert.equal(await acorda(120), false);
  await esquecer();
  assert.equal(await acorda(150), false);
});

test("a TV que não abriu: ele diz na hora, ou dois minutos depois, e continua pronto para contar", async () => {
  await foiVer(DUNA, NA_REDE);
  await naTv(0, [{ ...SALA, ...NO_INICIO }]);
  await ajudante("abriu", { link: LINK, disse: "nenhum aplicativo abre" });
  assert.deepEqual(await naTv(0.2, [{ ...SALA, ...NO_INICIO }]), [`TV da sala não abriu sozinha. ${O_CONTROLE}`, 10, null]);
  await foiVer(DUNA, { em: 10, ...NA_REDE });
  await naTv(10, [{ ...SALA, ...NO_INICIO }], { sessao: 10 });
  assert.equal((await naTv(11.9, [{ ...SALA, ...NO_INICIO }], { sessao: 10 }))[0], "TV da sala está abrindo o filme na HBO Max.");
  assert.equal((await naTv(12.1, [{ ...SALA, ...NO_INICIO }], { sessao: 10 }))[0], `TV da sala não abriu sozinha. ${O_CONTROLE}`);
  assert.equal((await naTv(13, [{ ...SALA, ...NA_HBO }], { sessao: 10 }))[0], `Começou agora. ${PELO_RELOGIO}`);
});

test("a resposta que se perdeu no caminho leva o endereço de novo", async () => {
  await foiVer(DUNA, NA_REDE);
  const olhadas = [{ em: as(0), ...SALA, ...NO_INICIO }];
  assert.deepEqual((await olhar(0, [{ ...SALA, ...NO_INICIO }], { sessao: 0 })).abrirNaTv, abrir(0));
  relogio(0.3);
  const { dados } = await ajudante("olhou", { versao: 10, sessao: as(0), olhadas: [...olhadas, { ...olhadas[0], em: as(0.3) }] });
  assert.deepEqual(dados.abrirNaTv, abrir(0));
});

test("o que ela viu enquanto o ajudante estava sem internet conta, e a TV não é tomada dela na volta", async () => {
  await foiVer(DUNA, NA_REDE);
  const olhadas = (ate) => Array.from({ length: ate + 1 }, (_, minuto) => ({ em: as(minuto), ...SALA, ...(minuto ? NA_HBO : NO_INICIO) }));
  relogio(70);
  const { dados } = await ajudante("olhou", { versao: 10, sessao: as(0), olhadas: olhadas(70) });
  assert.deepEqual([dados.fixo.texto, dados.abrirNaTv], [`1h09 de 2h35. ${PELO_RELOGIO}`, null]);
  // Do que ele acabou de guardar, nada diz que foi ela: a TV podia já estar ali.
  await foiVer(DUNA, { em: 100, ...NA_REDE });
  relogio(101);
  const deAgora = await ajudante("olhou", { versao: 10, sessao: as(100), olhadas: [{ em: as(100), ...SALA, ...NA_HBO }, { em: as(101), ...SALA, ...NA_HBO }] });
  assert.deepEqual(deAgora.dados.abrirNaTv, abrir(0));
});

test("a TV que só é achada minutos depois do toque, já num streaming, foi a pessoa quem pôs: ninguém a toma dela", async () => {
  await foiVer(DUNA, NA_REDE);
  assert.deepEqual(await naTv(14, [{ ...SALA, ...NA_HBO }]), [`Começou agora. ${PELO_RELOGIO}`, 60, null]);
  await foiVer(DUNA, { em: 20, ...NA_REDE });
  assert.deepEqual(await naTv(34, [{ ...SALA, ...tocando(NA_HBO, "Friends", 5, 22) }], { sessao: null }), ["TV da sala já está na HBO Max. Ponha o filme: eu conto e marco sozinho.", 60, null]);
  // Fora dos streamings, ela ainda espera.
  await foiVer(DUNA, { em: 40, ...NA_REDE });
  assert.deepEqual((await naTv(54, [{ ...SALA, ...NO_INICIO }], { sessao: null }))[2], abrir(0));
  // E a que estava desligada, também, onde quer que ela ligue.
  await foiVer(DUNA, { em: 60, ...NA_REDE });
  await naTv(60, [{ ...SALA, ...DESLIGADA }], { sessao: 60 });
  assert.deepEqual((await naTv(66, [{ ...SALA, ...NA_NETFLIX }], { sessao: 60 }))[2], abrir(0));
});

test("fala só da TV que achou, e, quando não acha nenhuma, diz isso uma vez só, com o que fazer", async () => {
  const sala = { ...SALA, erro: "sem resposta" };
  const como = async (minuto, tvs) => (await olhar(minuto, tvs, { versao: 10, sessao: 0 })).cartoes.map(({ estado, texto }) => [estado, texto]);
  assert.deepEqual(await como(0, [LONGE, { ...LG, ...NO_INICIO }, sala]), [["Está em outro Wi-Fi.", ""], ["TV ligada, em espera.", ""], ["Desligada ou longe daqui.", ""]]);
  const nenhuma = "Não achei nenhuma TV neste Wi-Fi. Ligue a sua, com o celular no mesmo Wi-Fi dela";
  assert.deepEqual(await como(1, [LONGE, sala]), [["Está em outro Wi-Fi.", `${nenhuma}.`], ["Desligada ou longe daqui.", ""]]);
  await foiVer(DUNA, { em: 2, ...NA_REDE });
  assert.equal((await naTv(2, [LONGE, sala], { sessao: 2 }))[0], `${nenhuma}, e eu abro o filme nela.`);
  await foiVer(DUNA, { em: 3 });
  assert.equal((await naTv(3, [LONGE, sala], { sessao: 3 }))[0], `${nenhuma}, e eu começo a contar.`);
  assert.equal((await naTv(4, [{ ...SALA, erro: "sem-wifi" }], { sessao: 3 }))[0], "O celular está sem Wi-Fi. Ligue o Wi-Fi dele, e eu começo a contar.");
  assert.equal((await naTv(5, [{ ...SALA, erro: "nao-conhece" }], { sessao: 3 }))[0], "A TV esqueceu este celular. Toque em Pôr outra TV no ajudante e escolha esta de novo.");
});

test("a partir da versão 12, as TVs que não achou vêm marcadas, para ficarem à parte, e o que fazer sem nenhuma vem fora dos cartões", async () => {
  const como = async (minuto, tvs, opcoes) => {
    const { cartoes, nenhuma } = await olhar(minuto, tvs, { versao: 12, sessao: 0, ...opcoes });
    return [cartoes.map(({ longe, texto }) => (longe && !texto) || texto), nenhuma];
  };
  const calada = { ...SALA, erro: "sem resposta" };
  assert.deepEqual(await como(0, [LONGE, { ...LG, ...NO_INICIO }, calada]), [[true, "", true], ""]);
  assert.deepEqual(await como(1, [LONGE, calada]), [[true, true], "Não achei nenhuma TV neste Wi-Fi. Ligue a sua, com o celular no mesmo Wi-Fi dela."]);
  assert.deepEqual(await como(2, [{ ...LG, erro: "sem-wifi" }, { ...SALA, erro: "sem-wifi" }]), [[true, true], "O celular está sem Wi-Fi. Ligue o Wi-Fi dele."]);
  // A que esqueceu o celular está aqui, e a que ela via e acabou de desligar também.
  assert.deepEqual(await como(3, [LONGE, { ...SALA, erro: "nao-conhece" }]), [[true, ""], ""]);
  await foiVer(DUNA, { em: 10 });
  await acompanhar(10, 40, { ...LG, ...NA_HBO }, { sessao: 10 });
  for (const minuto of [41, 42, 43]) await olhar(minuto, [{ ...LG, erro: "sem resposta" }, LONGE], { versao: 12, sessao: null });
  assert.deepEqual(await como(44, [{ ...LG, erro: "sem resposta" }, LONGE], { sessao: null }), [["Você parou Duna em 30 min.", true], ""]);
});

test("com o celular em outro Wi-Fi da casa, diz para qual passar: o da TV em que ele estava", async () => {
  const olhou = async (minuto, tvs, sessao = null) => {
    const ligadas = tvs.map(({ tv, tipo, apelido = "", wifi }) => ({ tv, tipo, apelido, wifi }));
    const olhadas = tvs.map(({ apelido, wifi, ...uma }) => ({ em: as(minuto), ...uma }));
    const { fixo, nenhuma } = (await ajudante("olhou", { versao: 12, sessao: sessao === null ? null : as(sessao), tvs: ligadas, olhadas })).dados;
    return fixo?.texto ?? nenhuma;
  };
  const lg = { ...LG, apelido: "TV da vó", wifi: "Casa 2G" };
  const quarto = { ...QUARTO, wifi: "Loja" };
  const longe = (tv) => ({ ...tv, erro: "outro-wifi" });
  const geral = "Não achei nenhuma TV neste Wi-Fi. Ligue a sua, com o celular no mesmo Wi-Fi dela.";
  assert.equal(await olhou(0, [longe(quarto), longe(lg)]), geral, "nenhuma respondeu ainda");
  await olhou(1, [{ ...quarto, ...NO_INICIO }, longe(lg)]);
  await olhou(30, [longe(quarto), { ...lg, ...NO_INICIO }]);
  const passe = "Não achei nenhuma TV neste Wi-Fi. TV da vó fica no Wi-Fi Casa 2G: passe o celular para ele";
  assert.equal(await olhou(60, [longe(quarto), longe(lg)]), `${passe}.`);
  assert.equal(await olhou(61, [longe(quarto), { ...lg, erro: "sem resposta" }]), geral, "a que está neste Wi-Fi pode ser a dele, desligada");
  assert.equal(await olhou(62, [longe(quarto), { ...longe(lg), wifi: "" }]), geral, "sem o nome do Wi-Fi, não há o que dizer");
  await foiVer(DUNA, { em: 70 });
  assert.equal(await olhou(70, [longe(quarto), longe(lg)], 70), `${passe}, e eu começo a contar.`);
  // O que já contava espera o celular voltar.
  for (let minuto = 71; minuto <= 81; minuto++) await olhou(minuto, [longe(quarto), { ...lg, ...NA_HBO }], 70);
  await olhou(82, [longe(quarto), longe(lg)]);
  assert.equal(await olhou(88, [longe(quarto), longe(lg)]), "Parado em 9 min: o celular foi para outro Wi-Fi. Volto a contar quando ele voltar ao Wi-Fi Casa 2G.");
  // Depois de umas horas, ele pode estar em qualquer outra casa.
  assert.equal(await olhou(82 + 170, [longe(quarto), longe(lg)]), `${passe}.`);
  assert.equal(await olhou(82 + 190, [longe(quarto), longe(lg)]), geral);
});

test("usa o nome que a pessoa deu à TV; antes de começar, ninguém diz que o título está nela", async () => {
  await foiVer(DUNA);
  assert.deepEqual((({ titulo, texto, comecou, chamando }) => [titulo, texto, comecou, chamando])((await dono("GET", "ajudante")).naTv), ["Duna", "Procurando a sua TV…", false, true]);
  relogio(0);
  const { dados } = await ajudante("olhou", { versao: 10, sessao: as(0), tvs: [{ ...LG, apelido: "Televisão da Ana" }], olhadas: [{ em: as(0), ...LG, ...NO_INICIO }] });
  assert.deepEqual([dados.fixo.titulo, dados.fixo.texto], ["Duna", `Televisão da Ana está ligada. ${O_CONTROLE}`]);
  assert.equal(dados.cartoes[0].texto, "Para ver Duna, entre na HBO Max com o controle: eu conto e marco sozinho.");
  const { fixo } = await olhar(1, [{ ...LG, ...NA_HBO, nome: "HBO Max" }], { sessao: 0, versao: 10 });
  assert.equal(fixo.titulo, "Duna na TV");
  assert.deepEqual((({ comecou, chamando }) => [comecou, chamando])((await dono("GET", "ajudante")).naTv), [true, false]);
  await tocar(2, "parar");
  assert.equal((await dono("GET", "ajudante")).naTv, null);
});
