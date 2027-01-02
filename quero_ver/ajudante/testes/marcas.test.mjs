/**
 * O ajudante contra as TVs de mentira da LG, da Samsung, da Fire TV e da Google TV: ligar, ouvir um não, ser esquecido, contar o que
 * mostram, abrir algo nelas, pausar, tocar e desligar. O código é o do aplicativo, compilado para fora do Android.
 *
 * Pede um javac e, no JSON_JAR, a org.json (https://repo1.maven.org/maven2/org/json/json/).
 */

import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, describe, test } from "node:test";
import { compilar } from "./compilar.mjs";
import { abrirCalado, abrirDial, abrirFire, abrirFireFechado, abrirGoogle, abrirGoogleComDepuracao, abrirGoogleConhecida, abrirLg, abrirSamsung } from "./tvs_de_mentira.mjs";

describe("as outras marcas", { concurrency: 4 }, () => {
  let classes;
  let caminho;
  let ultimo = 1;
  before(() => {
    classes = mkdtempSync(join(tmpdir(), "marcas-"));
    caminho = compilar(classes);
  });
  after(() => rmSync(classes, { recursive: true }));

  /**
   * Uma TV num endereço só dela e um celular que fala com ela. A `funcao` recebe a TV e o celular: {ligar, olhar, abrir, apertar,
   * controlar, emQualTv, desligar, depurar, foto, ficha, mudarFicha, wifi, atende, comDepuracao, procurar, em}. A `rede` é o começo do
   * endereço: quem procura bate na porta de todos os da mesma. O `relato` do celular é o da última procura, e o `cru`, o da última
   * olhada.
   */
  const com = (tipo, abrir, { rede = "127.0.0", ...opcoes }, funcao) => async () => {
    const endereco = `${rede}.${++ultimo}`;
    const pasta = mkdtempSync(join(classes, "celular-"));
    const rodar = (...args) => new Promise((pronto) => {
      execFile("java", ["-cp", caminho, "quero.ver.ajudante.tv.Olhar", ...args], { cwd: pasta, timeout: 60_000, env: { ...process.env, LC_ALL: "C.UTF-8" } }, (_, escrito, erro) => pronto({ escrito, erro: erro.split("\n").filter((linha) => !linha.startsWith("Picked up")).join("\n") }));
    });
    /** As TVs que uma procura escreveu, uma por linha, e o relato dela na última. */
    const daProcura = async (...args) => {
      const linhas = (await rodar(...args)).escrito.split("\n").filter(Boolean).map((linha) => JSON.parse(linha));
      celular.relato = linhas.pop();
      return linhas;
    };
    const tv = abrir && (await abrir(endereco, opcoes));
    const guardada = join(pasta, `${tipo}-${endereco}.json`);
    const celular = {
      ligar: async () => {
        const { escrito, erro } = await rodar("ligar", tipo, endereco);
        return escrito + erro;
      },
      olhar: async (leituras = {}) => {
        const { escrito, erro } = await rodar("olhar", tipo, endereco, JSON.stringify(leituras));
        if (!escrito) return { erro };
        const { cru, ...vista } = JSON.parse(escrito);
        assert.ok(cru, "a resposta como veio vai junto");
        celular.cru = JSON.parse(cru);
        return vista;
      },
      /** Abre na TV o que o servidor mandaria, {link, aplicativos, acordar, pedidos}, e devolve o que ela respondeu. */
      abrir: async (pedido) => {
        const { escrito, erro } = await rodar("abrir", tipo, endereco, JSON.stringify(pedido));
        return escrito.trim() || erro;
      },
      /** Aperta uma tecla do controle na TV (Tecla.java), tantas `vezes`, e devolve o erro da que não atendeu. */
      apertar: async (tecla, vezes = 1) => (await rodar("apertar", tipo, endereco, tecla, String(vezes))).erro,
      /** Usa o controle inteiro da TV, com os passos do Olhar.java, e devolve o que ele disse dela. O que foi entregue fica no `foram`. */
      controlar: async (...passos) => {
        const { escrito, erro } = await rodar("remoto", tipo, endereco, ...passos);
        assert.equal(erro, "");
        const linhas = escrito.split("\n").filter(Boolean);
        celular.foram = linhas.filter((linha) => linha.startsWith("foi ")).map((linha) => linha.slice(4));
        return linhas.filter((linha) => !linha.startsWith("foi "));
      },
      /** O que ela sabe da TV em que está encaixada. */
      emQualTv: async () => (await rodar("em-qual-tv", tipo, endereco)).escrito,
      /** Desliga a TV e devolve o que ela respondeu, ou o erro. */
      desligar: async () => {
        const { escrito, erro } = await rodar("desligar", tipo, endereco);
        return escrito.trim() + erro;
      },
      depurar: async () => {
        const { escrito, erro } = await rodar("depurar", tipo, endereco);
        return escrito.trim() + erro;
      },
      /** A foto da tela da TV, em bytes, ou o erro de quem não a deu. */
      foto: async () => {
        const { erro } = await rodar("foto", tipo, endereco, "foto.jpg");
        return erro || readFileSync(join(pasta, "foto.jpg"));
      },
      ficha: () => (existsSync(guardada) ? JSON.parse(readFileSync(guardada, "utf8")) : { tipo, endereco }),
      mudarFicha: (campos) => writeFileSync(guardada, JSON.stringify({ ...celular.ficha(), ...campos })),
      /** Pergunta de novo em que Wi-Fi ela está, o que ele só faz de hora em hora, e devolve o que ficou sabendo. */
      wifi: async () => {
        celular.mudarFicha({ wifiEm: Date.now() - 61 * 60_000 });
        const { rede: disse } = await celular.olhar();
        return [celular.ficha().wifi, disse];
      },
      atende: async (qual = tipo, onde = endereco) => (await rodar("atende", qual, onde)).escrito.trim(),
      comDepuracao: async () => (await rodar("com-depuracao", endereco)).escrito.trim(),
      procurar: () => daProcura("procurar", `${rede}.1`),
      em: (onde = endereco) => daProcura("em", onde),
      endereco,
    };
    try {
      await funcao(tv, celular);
      assert.equal(tv?.erro, undefined);
    } finally {
      tv?.fechar();
    }
  };

  test("a LG: aceita na tela, conta o aplicativo da frente e se ele toca", com("lg", abrirLg, {}, async (tv, celular) => {
    assert.match(await celular.ligar(), /^na TV: Ela está perguntando se aceita este celular\..*\nligada /);
    assert.deepEqual(await celular.olhar(), { ligada: true, app: "netflix", nome: "Netflix", tocando: true });
    assert.equal(tv.perguntou, 1, "depois do sim, ela não pergunta mais");
    tv.tocando = "paused";
    assert.equal((await celular.olhar()).tocando, false);
    // Um aplicativo que ela ganhou depois: o nome dele é aprendido na hora.
    tv.aplicativos.push(["com.globo.novo", "Globoplay"], ...Array.from({ length: 9 }, (_, i) => [`outro${i}`, "Outro"]));
    Object.assign(tv, { app: "com.globo.novo", tocando: "" });
    assert.deepEqual(await celular.olhar(), { ligada: true, app: "com.globo.novo", nome: "Globoplay" });
    assert.equal(tv.conversa.pongs, 1);
    for (const [ligada, andamento, certo] of [["Active Standby", undefined, false], ["Suspend", undefined, false], ["Active", "Request Power Off", false], ["Screen Off", undefined, true], ["Active", "Screen On", true]]) {
      Object.assign(tv, { ligada, andamento });
      assert.equal((await celular.olhar()).ligada, certo, `${ligada} ${andamento}`);
    }
  }));

  // Do tamanho de uma foto de verdade, e com todos os bytes que há.
  const FOTO = Buffer.from(Array.from({ length: 200_000 }, (_, i) => (i * 7 + (i >> 8)) % 256));

  test("a LG: a foto da tela vem inteira, da própria TV, por mais que o endereço diga outro lugar", com("lg", abrirLg, {}, async (tv, celular) => {
    await celular.ligar();
    assert.match(await celular.foto(), /"error":"404 no such service or method"/, "a que não tira fotos diz por quê");
    tv.foto = FOTO;
    assert.deepEqual(await celular.foto(), FOTO);
    // O nome que ela tem na rede da casa o celular não conhece, e na porta simples esta já não atende.
    for (const fotoEm of ["https://lgsmarttv.lan:3001", "http://lgsmarttv.lan:3000", "https://lgsmarttv.lan"]) {
      tv.fotoEm = fotoEm;
      assert.deepEqual(await celular.foto(), FOTO, fotoEm);
    }
    assert.equal(tv.fotos, 4);
    tv.mais["tv/executeOneShot"] = { imageUri: "https://lgsmarttv.lan:3001/resources/outra.jpg" };
    tv.foto = null;
    assert.match(await celular.foto(), /a TV não tem a foto que disse ter/);
    tv.chaves.clear();
    assert.match(await celular.foto(), /NaoConhece/);
  }));

  test("a LG antiga: a foto vem pela porta simples", com("lg", abrirLg, { nova: false }, async (tv, celular) => {
    await celular.ligar();
    tv.foto = FOTO;
    assert.deepEqual(await celular.foto(), FOTO);
    tv.fotoEm = "https://lgsmarttv.lan:3001";
    assert.deepEqual(await celular.foto(), FOTO, "pela porta em que esta atende");
  }));

  test("a LG abre o streaming com os pedidos que o servidor escreve, e nenhum outro sai do celular", com("lg", abrirLg, {}, async (tv, celular) => {
    await celular.ligar();
    const link = "https://play.hbomax.com/video/watch/76331102";
    const disse = (await celular.abrir({ link, pedidos: [
      { uri: "com.webos.applicationManager/listApps", so: "com.wbd.stream" },
      { uri: "system.launcher/close", payload: { id: "com.wbd.stream" }, espera: 1 },
      { uri: "system.launcher/launch", payload: { id: "com.wbd.stream", contentId: link, params: { contentTarget: link } } },
    ] })).split("\n");
    assert.equal(disse.length, 3, "uma resposta por linha");
    assert.deepEqual(JSON.parse(disse[0].replace("com.webos.applicationManager/listApps: ", "")), [{ id: "com.wbd.stream", title: "HBO Max", deeplinkingParams: '{"contentTarget":"$CONTENTID"}' }]);
    assert.deepEqual(JSON.parse(disse[2].replace("system.launcher/launch: ", "")).payload, { returnValue: true, id: "com.wbd.stream", sessionId: "1" });
    assert.deepEqual(tv.mandou, [["close", { id: "com.wbd.stream" }], ["launch", { id: "com.wbd.stream", contentId: link, params: { contentTarget: link } }]]);
    assert.equal(tv.app, "com.wbd.stream");
    // O aplicativo que ela não tem: a resposta diz que não abriu.
    assert.match(await celular.abrir({ link, pedidos: [{ uri: "system.launcher/launch", payload: { id: "globoplaywebos" } }] }), /"type":"error"/);
    for (const uri of ["system/turnOff", "audio/setVolume", "system.launcher/launch?x", ""]) {
      assert.match(await celular.abrir({ link, pedidos: [{ uri }] }), /este pedido não é de abrir/, uri);
    }
    assert.equal(await celular.abrir({ link }), "null", "sem pedidos, nada");
    tv.chaves.clear();
    assert.match(await celular.abrir({ link, pedidos: [] }), /NaoConhece/);
  }));

  test("a LG conta em qual Wi-Fi está, uma vez por hora, e a que não conta diz o que respondeu", com("lg", abrirLg, {}, async (tv, celular) => {
    await celular.ligar();
    await celular.olhar();
    assert.equal(celular.ficha().wifi, "Casa 2G");
    tv.wifi = "Casa 5G";
    await celular.olhar();
    assert.equal(celular.ficha().wifi, "Casa 2G", "ele perguntou agora mesmo");
    assert.deepEqual(await celular.wifi(), ["Casa 5G", undefined]);
    // No cabo ou sem saber dizer, vale o que ela já contou.
    tv.wifi = "";
    const [noCabo, disse] = await celular.wifi();
    assert.equal(noCabo, "Casa 5G");
    assert.match(disse, /"wired":\{"state":"connected"\}/);
    tv.wifi = null;
    assert.match((await celular.wifi())[1], /404 no such service or method/);
    // Também desligada, sem nenhum aplicativo na frente.
    Object.assign(tv, { app: "", ligada: "Active Standby", wifi: "Casa 2G" });
    assert.deepEqual(await celular.wifi(), ["Casa 2G", undefined]);
  }));

  test("quem atende no endereço de uma TV: só a da marca dela", com("lg", abrirLg, {}, async (tv, celular) => {
    assert.deepEqual([await celular.atende(), await celular.atende("fire"), await celular.atende("lg", "127.0.7.7")], ["true", "false", "false"]);
  }));

  test("a LG que diz não, e a que esqueceu o celular", com("lg", abrirLg, {}, async (tv, celular) => {
    tv.aceita = false;
    assert.match(await celular.ligar(), /desistiu/);
    tv.aceita = true;
    assert.match(await celular.ligar(), /ligada/);
    tv.chaves.clear();
    assert.match((await celular.olhar()).erro, /NaoConhece/);
    tv.fechar();
    assert.match((await celular.olhar()).erro, /ConnectException/);
  }));

  test("a LG antiga: outra porta, o pedido assinado, e desligada é a que não tem aplicativo na frente", com("lg", abrirLg, { nova: false }, async (tv, celular) => {
    assert.match(await celular.ligar(), /ligada/);
    tv.app = "com.wbd.stream";
    assert.deepEqual(await celular.olhar(), { ligada: true, app: "com.wbd.stream", nome: "HBO Max" });
    tv.app = "";
    assert.deepEqual(await celular.olhar(), { ligada: false, app: "" });
  }));

  test("a LG antiga que não responde na rede é achada pela porta dela, também com o endereço digitado", com("lg", abrirLg, { nova: false, rede: "127.0.8" }, async (tv, celular) => {
    const achada = [{ tipo: "lg", nome: "TV LG", id: "lg-de-mentira", endereco: celular.endereco }];
    assert.deepEqual(await celular.procurar(), achada);
    // Aqui, todo endereço que não é o da TV diz que não há ninguém: numa casa, seria um aparelho em cada um, sem contar o próprio celular.
    assert.deepEqual([celular.relato.responderam, celular.relato.portas.lg, celular.relato.aparelhos], [{}, 1, 253]);
    assert.deepEqual(await celular.em(), achada);
    assert.equal(tv.perguntou, 0, "procurar não faz pergunta nenhuma na tela");
  }));

  test("a Samsung: com o sim, dá a lista dos aplicativos, e diz qual está na tela", com("samsung", abrirSamsung, {}, async (tv, celular) => {
    assert.match(await celular.ligar(), /^na TV: Se ela perguntar sobre o Quero Ver, permita.*\nligada /);
    assert.deepEqual(celular.ficha().aplicativos, ["3201907018807", "3202301029760", "111299001912"], "só os que a pessoa instala");
    tv.app = "3202301029760";
    assert.deepEqual(await celular.olhar(), { ligada: true, app: "3202301029760", nome: "HBO Max" });
    // O da última vez é o primeiro a ser perguntado, e com ele na tela não falta perguntar mais nada.
    tv.perguntas.length = 0;
    await celular.olhar();
    assert.deepEqual(tv.perguntas, ["/api/v2/", "/api/v2/applications/3202301029760"]);
    tv.app = "";
    assert.deepEqual(await celular.olhar(), { ligada: true, app: "", nome: "" });
    tv.ligada = "standby";
    assert.deepEqual(await celular.olhar(), { ligada: false, app: "", nome: "" });
  }));

  test("a Samsung que diz não serve do mesmo jeito, só que para os streamings de código conhecido", com("samsung", abrirSamsung, {}, async (tv, celular) => {
    tv.aceita = false;
    assert.match(await celular.ligar(), /ligada/);
    assert.equal(celular.ficha().aplicativos, undefined);
    assert.equal((await celular.olhar()).nome, "Netflix");
    tv.app = "3202301029760";
    assert.equal((await celular.olhar()).app, "");
  }));

  test("a Samsung antiga: conversa na porta aberta, não dá lista nem diz se está ligada", com("samsung", abrirSamsung, { nova: false }, async (tv, celular) => {
    assert.match(await celular.ligar(), /ligada/);
    assert.deepEqual(await celular.olhar(), { ligada: true, app: "3201907018807", nome: "Netflix" });
  }));

  // Os roteadores dão os mesmos endereços em todas as casas: no da TV dele, pode estar a de outra pessoa.
  test("no endereço da LG está a de outra casa: nada aparece na tela dela", com("lg", abrirLg, {}, async (tv, celular) => {
    await celular.ligar();
    tv.chaves.clear();
    celular.mudarFicha({ id: "a de casa" });
    assert.match((await celular.olhar()).erro, /quem atende neste endereço é outra TV/);
    assert.equal(tv.perguntou, 1);
    celular.mudarFicha({ id: "lg-de-mentira" });
    assert.match((await celular.olhar()).erro, /NaoConhece/);
  }));

  test("no endereço da Samsung está a de outra casa: o que ela mostra não vale", com("samsung", abrirSamsung, {}, async (tv, celular) => {
    await celular.ligar();
    celular.mudarFicha({ id: "a de casa" });
    tv.perguntas.length = 0;
    assert.match((await celular.olhar()).erro, /quem atende neste endereço é outra TV/);
    assert.deepEqual(tv.perguntas, ["/api/v2/"]);
    celular.mudarFicha({ id: "uuid:samsung-de-mentira" });
    assert.equal((await celular.olhar()).nome, "Netflix");
  }));

  test("a Google TV que recusa o celular o esqueceu ou, com outro número, é a de outra casa", com("google", abrirGoogle, {}, async (tv, celular) => {
    const [achada] = await celular.em();
    assert.deepEqual(achada, { tipo: "google", nome: "TV da sala", id: "AA:BB:CC:DD:EE:FF", endereco: celular.endereco });
    celular.mudarFicha(achada);
    assert.match((await celular.olhar()).erro, /NaoConhece/);
    celular.mudarFicha({ id: "a de casa" });
    assert.match((await celular.olhar()).erro, /quem atende neste endereço é outra TV/);
  }));

  test("a Fire TV: aceita na tela, conta o aplicativo, o título e o ponto", com("fire", abrirFire, {}, async (tv, celular) => {
    assert.match(await celular.ligar(), /^na TV: Ela está perguntando se permite a depuração\. .*marque primeiro a caixinha Sempre permitir.*\nligada /);
    assert.deepEqual([celular.ficha().nome, celular.ficha().id, tv.donos], ["Fire TV do quarto", "FIRE123", ["Quero Ver"]]);
    tv.sessao = { app: "com.amazon.firebat", tocando: true, posicao: 60_000, ha: 5000, titulo: "Duna, Parte 2, Filme, null" };
    const { posicao, ...vista } = await celular.olhar();
    assert.deepEqual(vista, { ligada: true, app: "com.amazon.firebat", tocando: true, titulo: "Duna, Parte 2", mais: "Filme" });
    assert.ok(posicao >= 65_000 && posicao < 75_000, `o ponto anda desde que o aplicativo o contou: ${posicao}`);
    assert.equal(tv.perguntou, 1);
    tv.sessao = { ...tv.sessao, tocando: false, titulo: "null, null, null" };
    assert.deepEqual(await celular.olhar(), { ligada: true, app: "com.amazon.firebat", tocando: false, posicao: 60_000 });
    // Correndo para a frente ou para trás, o vídeo também toca, e o ponto anda na velocidade dele.
    const correndo = async (estado, velocidade) => {
      tv.sessao = { ...tv.sessao, estado, velocidade };
      return celular.olhar();
    };
    const paraAFrente = await correndo(4, "8.0");
    assert.equal(paraAFrente.tocando, true);
    assert.ok(paraAFrente.posicao >= 100_000 && paraAFrente.posicao < 180_000, `${paraAFrente.posicao}`);
    assert.deepEqual(await correndo(5, "-16.0"), { ligada: true, app: "com.amazon.firebat", tocando: true, posicao: 0 }, "no começo do vídeo, ele para");
    // A sessão é a do aplicativo da frente, e não a de outro que ficou para trás.
    tv.app = "com.netflix.ninja";
    assert.deepEqual(await celular.olhar(), { ligada: true, app: "com.netflix.ninja" });
    tv.forca = "Asleep";
    assert.equal((await celular.olhar()).ligada, false);
  }));

  test("a Fire TV conta em qual Wi-Fi está, por qualquer lugar em que não esconda o nome", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    /** O que fica guardado com estes `lugares` à vista, e o que ela disse, se o nome não veio. */
    const com = async (lugares) => {
      Object.assign(tv, { wifi: "", mostra: lugares });
      return celular.wifi();
    };
    assert.deepEqual(await com({ info: "Vó <3" }), ["Vó <3", undefined], "o Android 9, sem aspas no primeiro lugar");
    assert.deepEqual(await com({ info: '"Casa, 5G"' }), ["Casa, 5G", undefined], "os mais novos, com elas");
    for (const lugar of ["rede", "salvo", "trafego", "agente", "sinal"]) {
      assert.deepEqual(await com({ info: "XXX", agente: '"XXX"', sinal: "***", [lugar]: `"Casa ${lugar}"` }), [`Casa ${lugar}`, undefined]);
    }
    // Escondido em todos, ou no cabo, vale o que ela já contou, e o servidor fica sabendo o que ela escreveu.
    assert.deepEqual(await com({ info: "XXX", rede: '"XXX"', trafego: '"x"', agente: '"XXX"', sinal: '"XXX"' }), ["Casa sinal", [" SSID: XXX", ' extra: "XXX"', 'networkId="x"', ' extra: "XXX"', ' SSID: "XXX"'].join("\n").trim()]);
    assert.deepEqual(await com({}), ["Casa sinal", "SSID: <unknown ssid>\n extra: (none)"]);
    // Do Android 11 em diante, ela responde numa linha só. Só é vasculhada a que ainda esconde o nome.
    const nosOutros = { info: '"Outro"' };
    assert.deepEqual(await com({ ...nosOutros, estado: 'connected to "Casa "da" vó"' }), ['Casa "da" vó', undefined]);
    assert.deepEqual(await com({ ...nosOutros, estado: 'connected to "XXX"' }), ["Outro", undefined]);
    assert.deepEqual(await com({ info: '"Casa 5G"', estado: "connected to <unknown ssid>" }), ["Casa 5G", undefined]);
    for (const estado of ["not connected", "disabled"]) assert.deepEqual(await com({ ...nosOutros, estado }), ["Casa 5G", `Wifi is ${estado}`]);
    assert.deepEqual(await com({ info: "XXX", estado: 'connected to "XXX"' }), ["Casa 5G", 'Wifi is connected to "XXX"\n SSID: XXX\n extra: (none)']);
    // O nome escondido que a versão de antes guardou sai, e a pergunta não espera a hora.
    celular.mudarFicha({ wifi: "XXX", wifiEm: Date.now() });
    Object.assign(tv, { wifi: "Casa 2G", mostra: { info: "XXX" } });
    await celular.olhar();
    assert.equal(celular.ficha().wifi, "Casa 2G");
  }));

  test("a Fire TV num aplicativo que não conta o que toca: o celular lê o som, as partes dele e o que está escrito", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    Object.assign(tv, { app: "br.com.claro.now.smarttvclient", som: "started", escrito: [["nome", 'Dark & "Cia"'], ["episodio", "T1 E2\nMentiras", "Episódio 2"], ["vazio", " "], ["", "12:34", "12:34"]] });
    const pedidas = { [tv.app]: ["som", "partes", "tela", "reboot"], "com.netflix.ninja": ["som"] };
    assert.deepEqual(await celular.olhar(pedidas), {
      ligada: true,
      app: tv.app,
      aFundo: {
        som: [
          "4242",
          "AudioPlaybackConfiguration piid:15 type:android.media.SoundPool u/pid:1000/1480 state:idle attr:AudioAttributes: usage=USAGE_ASSISTANCE_SONIFICATION content=CONTENT_TYPE_SONIFICATION flags=0x0 tags= bundle=null",
          "AudioPlaybackConfiguration piid:127 type:android.media.AudioTrack u/pid:10057/4242 state:started attr:AudioAttributes: usage=USAGE_MEDIA content=CONTENT_TYPE_MOVIE flags=0x0 tags= bundle=null",
        ].join("\n  "),
        partes: "Tocador{1b2c3d} (… id=0x7f0a0123)\nmArguments=Bundle[{titulo=Dark, chave=…, episodio=2}]\ntela video aviso",
        tela: '60,0,600,40\tnome\tDark & "Cia"\n60,40,600,80\tepisodio\tT1 E2 Mentiras\n60,40,600,80\tepisodio\tEpisódio 2\n60,120,600,160\t\t12:34',
        feita: "FrameLayout TextView",
      },
    });
    // A página da internet acorda com a primeira leitura, e a segunda já vem na mesma olhada.
    tv.pagina = "calada";
    const daPagina = (await celular.olhar(pedidas)).aFundo;
    assert.deepEqual([daPagina.tela.split("\n").length, daPagina.feita], [4, "FrameLayout TextView WebView"]);
    tv.pagina = "";
    // A tela que não para quieta não se deixa ler, e o resto vale do mesmo jeito.
    Object.assign(tv, { som: "", escrito: null });
    const { aFundo } = await celular.olhar({ [tv.app]: ["som", "tela"] });
    assert.deepEqual([aFundo.som.split("\n").length, aFundo.tela, aFundo.feita, aFundo.partes], [2, "ERROR: could not get idle state.", "", undefined]);
    // Só o que foi pedido, no aplicativo pedido, com a TV ligada e sem o título na sessão dele.
    assert.equal((await celular.olhar({ "com.netflix.ninja": ["som"] })).aFundo, undefined);
    tv.sessao = { app: tv.app, tocando: true, posicao: 60_000, ha: 0, titulo: "Dark, null, null" };
    assert.equal((await celular.olhar(pedidas)).aFundo, undefined);
    Object.assign(tv, { sessao: { ...tv.sessao, titulo: "null, null, null" }, som: "paused" });
    assert.match((await celular.olhar(pedidas)).aFundo.som, /state:paused/);
    tv.forca = "Asleep";
    assert.equal((await celular.olhar(pedidas)).aFundo, undefined);
  }));

  test("a Fire TV abre o episódio no aplicativo do streaming, e nunca no navegador", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    const NAVEGADOR = "com.amazon.cloud9/.Navegador";
    tv.abre = { "https://": [NAVEGADOR], "https://play.hbomax.com/video": ["com.hbo.hbonow/com.wbd.beam.Tela$Inicial"], "hbomax://abrir": ["com.hbo.hbonow/.Outra"] };
    const episodio = "https://play.hbomax.com/video/watch/76331102?de=lista&para=tv";
    assert.equal(await celular.abrir({ link: episodio }), `Starting: Intent { act=android.intent.action.VIEW dat=${episodio} cmp=com.hbo.hbonow/com.wbd.beam.Tela$Inicial }`);
    // O que viesse no endereço como um comando continua sendo só o endereço.
    assert.equal(await celular.abrir({ link: `${episodio}'; echo entrei; '` }), `Starting: Intent { act=android.intent.action.VIEW dat=${episodio}%27; echo entrei; %27 cmp=com.hbo.hbonow/com.wbd.beam.Tela$Inicial }`);
    // Este, só o navegador abre: ela fica como está, e conta os endereços que os aplicativos daquele streaming abrem.
    assert.equal(await celular.abrir({ link: "https://play.hbomax.com/show/1", aplicativos: ["com.wbd.stream", "com.hbo.hbonow", "x; echo entrei"] }), [
      "nenhum aplicativo abre https://play.hbomax.com/show/1",
      "com.wbd.stream:",
      "com.hbo.hbonow:",
      '          Scheme: "https"',
      '          Authority: "play.hbomax.com": -1',
      '          Path: "PatternMatcher{PREFIX: /video}"',
      '          Scheme: "hbomax"',
      '          Authority: "abrir": -1',
      '          Path: "PatternMatcher{PREFIX: }"',
    ].join("\n"));
    assert.deepEqual([tv.teclas, tv.abriu.length], [[], 2]);
    tv.chaves.length = 0;
    assert.match(await celular.abrir({ link: episodio }), /NaoConhece/);
  }));

  test("a Google TV cujo Cast conta em qual Wi-Fi está, e a que não conta", com("google", abrirGoogleConhecida, {}, async (tv, celular) => {
    assert.equal((await celular.olhar()).ligada, true, "a que não conta não estraga a olhada");
    assert.equal(celular.ficha().wifi, undefined);
    tv.rede = { wifi: { bssid: "", ssid: "", wpa_state: 0 } };
    assert.deepEqual(await celular.wifi(), [undefined, undefined]);
    tv.rede = { wifi: { ssid: "Apto 5G" } };
    assert.deepEqual(await celular.wifi(), ["Apto 5G", undefined]);
    // As mais antigas mandam tudo de uma vez, com o nome solto no meio.
    tv.rede = { name: "Sala", ssid: "Apto 2G", ip_address: "10.0.0.9" };
    assert.deepEqual(await celular.wifi(), ["Apto 2G", undefined]);
  }));

  test("a Google TV abre o endereço e, desligada, só quando é para a acordar", com("google", abrirGoogleConhecida, {}, async (tv, celular) => {
    const link = "https://play.hbomax.com/video/watch/76331102";
    assert.deepEqual(await celular.olhar(), { ligada: true, app: "com.google.android.apps.tv.launcherx" });
    assert.equal(await celular.abrir({ link }), "pedi para abrir");
    // Há a que só diz o aplicativo da frente quando ele muda.
    tv.quieta = true;
    assert.equal(await celular.abrir({ link }), "pedi para abrir");
    tv.ligada = false;
    assert.equal(await celular.abrir({ link }), "continua desligada");
    assert.deepEqual(tv.mandou.splice(0), [link, link]);
    assert.equal(await celular.abrir({ link, acordar: true }), "pedi para abrir");
    assert.deepEqual(tv.mandou.splice(0), ["tecla 26", link]);
    // A tecla que liga também desliga: a que já está ligada não a recebe.
    assert.equal(await celular.abrir({ link, acordar: true }), "pedi para abrir");
    assert.deepEqual(tv.mandou.splice(0), [link]);
    for (const tecla of ["teima", "muda"]) {
      Object.assign(tv, { ligada: false, tecla });
      assert.equal(await celular.abrir({ link, acordar: true }), "continua desligada", tecla);
      assert.deepEqual(tv.mandou.splice(0), ["tecla 26"], tecla);
    }
  }));

  test("o controle da LG, só com um vídeo aberto", com("lg", abrirLg, {}, async (tv, celular) => {
    await celular.ligar();
    assert.equal(await celular.apertar("pausar"), "");
    assert.equal(tv.tocando, "paused");
    assert.equal(await celular.apertar("tocar"), "");
    assert.equal(tv.tocando, "playing");
    assert.equal(await celular.apertar("adiantar", 3), "");
    assert.equal(await celular.apertar("voltar"), "");
    assert.deepEqual([tv.pulos, tv.tocando], [["avançou", "avançou", "avançou", "voltou"], "playing"]);
    tv.tocando = "";
    assert.match(await celular.apertar("pausar"), /"type":"error"/);
    tv.chaves.clear();
    assert.match(await celular.apertar("pausar"), /NaoConhece/);
  }));

  for (const nova of [true, false]) {
    test(`o controle da Samsung${nova ? "" : " antiga"}`, com("samsung", abrirSamsung, { nova }, async (tv, celular) => {
      await celular.ligar();
      for (const [tecla, vezes] of [["pausar"], ["tocar"], ["adiantar", 2], ["voltar"]]) assert.equal(await celular.apertar(tecla, vezes), "");
      assert.deepEqual(tv.teclas.splice(0), ["KEY_PAUSE", "KEY_PLAY", "KEY_FF", "KEY_FF", "KEY_REWIND"]);
      if (nova) {
        Object.assign(tv, { aceita: false, chave: "outra" });
        assert.match(await celular.apertar("pausar"), /NaoConhece/);
      }
      // No endereço dela está a de outra casa: a tecla não é para ela.
      celular.mudarFicha({ id: "a de casa" });
      assert.match(await celular.apertar("pausar"), /quem atende neste endereço é outra TV/);
      assert.deepEqual(tv.teclas, []);
    }));
  }

  test("pausar e tocar na Fire TV: confere se o aplicativo atendeu, e a tecla que troca só vai ao que não atendeu", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    const tocando = { app: tv.app, tocando: true, posicao: 60_000, ha: 0, titulo: "Duna, null, null" };
    /** As teclas que saem com o aplicativo assim, atendendo a estas, e como ele fica. */
    const apertar = async (qual, sessao, atende, vezes) => {
      Object.assign(tv, { sessao: sessao && { ...sessao }, teclas: [], atende: atende.map((tecla) => `KEYCODE_MEDIA_${tecla}`) });
      assert.equal(await celular.apertar(qual, vezes), "");
      return [tv.teclas.map((teclas) => teclas.replaceAll("KEYCODE_MEDIA_", "")), tv.sessao?.tocando];
    };
    assert.deepEqual(await apertar("pausar", tocando, ["PLAY", "PAUSE", "PLAY_PAUSE"]), [["PAUSE"], false]);
    assert.deepEqual(await apertar("tocar", { ...tocando, tocando: false }, ["PLAY", "PAUSE", "PLAY_PAUSE"]), [["PLAY"], true]);
    assert.deepEqual(await apertar("pausar", { ...tocando, tocando: false }, ["PLAY", "PAUSE", "PLAY_PAUSE"]), [["PAUSE"], false], "a que já está em pausa não volta a tocar");
    assert.deepEqual(await apertar("pausar", tocando, ["PLAY_PAUSE"]), [["PAUSE", "PLAY_PAUSE"], false]);
    assert.deepEqual(await apertar("tocar", { ...tocando, tocando: false }, ["PLAY_PAUSE"]), [["PLAY", "PLAY_PAUSE"], true]);
    assert.deepEqual(await apertar("pausar", null, ["PLAY_PAUSE"]), [["PAUSE"], undefined], "sem saber se toca, a que troca poderia desfazer");
    // Os toques seguidos vão num comando só: cada um deles leva quase um segundo para começar na TV.
    assert.deepEqual(await apertar("adiantar", tocando, ["FAST_FORWARD", "PLAY_PAUSE"], 3), [[["FAST_FORWARD", "FAST_FORWARD", "FAST_FORWARD"].join(" ")], true]);
    assert.equal(tv.sessao.posicao, 90_000);
    assert.deepEqual(await apertar("voltar", { ...tocando, tocando: false }, ["REWIND", "PLAY_PAUSE"]), [["REWIND"], false], "e nenhum deles troca a pausa pelo play");
    assert.deepEqual(await apertar("trocar", tocando, ["PLAY_PAUSE"]), [["PLAY_PAUSE"], false], "a que troca vai uma vez só");
    tv.chaves.length = 0;
    assert.match(await celular.apertar("pausar"), /NaoConhece/);
  }));

  /** As do controle inteiro, na ordem em que cada TV as recebe aqui. */
  const TODAS = ["cima", "baixo", "esquerda", "direita", "ok", "sair", "inicio", "mais", "menos", "mudo", "voltar", "adiantar"];
  const ANDROID = [19, 20, 21, 22, 23, 4, 3, 24, 25, 164, 89, 90];

  for (const nova of [true, false]) {
    test(`o controle inteiro da LG${nova ? "" : " antiga"}, que continua depois de a conversa cair`, com("lg", abrirLg, { nova }, async (tv, celular) => {
      await celular.ligar();
      assert.deepEqual(await celular.controlar(...TODAS, "tocar", "pausar", "esperar:4000"), ["atende"]);
      assert.deepEqual(tv.botoes.splice(0), ["UP", "DOWN", "LEFT", "RIGHT", "ENTER", "BACK", "HOME", "VOLUMEUP", "VOLUMEDOWN", "MUTE", "REWIND", "FASTFORWARD", "PLAY", "PAUSE"]);
      tv.aoTocar = (tecla) => tecla === "UP" && tv.cortar();
      assert.deepEqual(await celular.controlar("cima", "esperar:800", "baixo", "esperar:1500"), ["atende", "atende"]);
      assert.deepEqual(tv.botoes.splice(0), ["UP", "DOWN"]);
      assert.deepEqual(await celular.controlar("ligar", "esperar:800"), ["atende"]);
      assert.equal(tv.ligada, "Active Standby");
      tv.semControle = true;
      assert.deepEqual(await celular.controlar("cima", "esperar:800"), Array(2).fill("não atende: java.io.IOException: a TV não tem controle pela rede"));
      tv.chaves.clear();
      assert.match((await celular.controlar("esperar:800"))[0], /^não atende: .*NaoConhece/);
      assert.deepEqual(tv.botoes, []);
    }));

    test(`o controle inteiro da Samsung${nova ? "" : " antiga"}`, com("samsung", abrirSamsung, { nova }, async (tv, celular) => {
      await celular.ligar();
      assert.deepEqual(await celular.controlar(...TODAS, "tocar", "pausar", "esperar:4000"), ["atende"]);
      assert.deepEqual(tv.teclas.splice(0), ["KEY_UP", "KEY_DOWN", "KEY_LEFT", "KEY_RIGHT", "KEY_ENTER", "KEY_RETURN", "KEY_HOME", "KEY_VOLUP", "KEY_VOLDOWN", "KEY_MUTE", "KEY_REWIND",
        "KEY_FF", "KEY_PLAY", "KEY_PAUSE"]);
      tv.aoTocar = (tecla) => tecla === "KEY_UP" && tv.cortar();
      assert.deepEqual(await celular.controlar("cima", "esperar:800", "baixo", "esperar:1500"), ["atende", "atende"]);
      assert.deepEqual(tv.teclas.splice(0), ["KEY_UP", "KEY_DOWN"]);
      if (nova) {
        assert.deepEqual(await celular.controlar("ligar", "esperar:800", "ligar", "esperar:800"), ["atende"]);
        assert.deepEqual([tv.teclas.splice(0), tv.ligada], [["KEY_POWER", "KEY_POWER"], "on"]);
        // A que vira um quadro só se desliga com a tecla segurada, e com um toque se liga.
        tv.quadro = true;
        assert.deepEqual(await celular.controlar("ligar", "esperar:4000", "ligar", "esperar:800"), ["atende"]);
        assert.deepEqual([tv.teclas.splice(0), tv.ligada], [["KEY_POWER segurada", "KEY_POWER"], "on"]);
      }
      celular.mudarFicha({ id: "a de casa" });
      assert.match((await celular.controlar("cima", "esperar:800"))[0], /quem atende neste endereço é outra TV/);
      assert.deepEqual(tv.teclas, []);
    }));
  }

  test("o controle inteiro da Google TV vai pelo controle dela, também com a depuração ligada", com("google", abrirGoogleComDepuracao, {}, async (tv, celular) => {
    await celular.depurar();
    assert.deepEqual(await celular.controlar(...TODAS, "trocar", "esperar:4000"), ["atende"]);
    assert.deepEqual([tv.mandou.splice(0), tv.depuracao.teclas], [[...ANDROID, 85].map((n) => `tecla ${n}`), []]);
    tv.aoTocar = (tecla) => tecla === 19 && tv.cortar();
    assert.deepEqual(await celular.controlar("cima", "esperar:800", "baixo", "esperar:1500"), ["atende", "atende"]);
    assert.deepEqual(tv.mandou.splice(0), ["tecla 19", "tecla 20"]);
    // A desligada que ainda responde se liga, e a que fecha a conversa ao se desligar não recebe a mesma tecla outra vez.
    tv.ligada = false;
    assert.deepEqual(await celular.controlar("ligar", "esperar:1200"), ["atende"]);
    assert.deepEqual([tv.mandou.splice(0), tv.ligada], [["tecla 26"], true]);
    tv.tecla = "some";
    assert.deepEqual((await celular.controlar("ligar", "esperar:800", "cima", "esperar:1500")), ["atende", "atende"]);
    assert.deepEqual([tv.mandou.splice(0), tv.ligada], [["tecla 26", "tecla 19"], false]);
  }));

  test("o controle inteiro da Fire TV: os toques que chegam enquanto um vai seguem num comando só", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    const teclas = () => tv.teclas.splice(0).map((juntas) => juntas.replaceAll("KEYCODE_", ""));
    assert.deepEqual(await celular.controlar(...TODAS, "trocar", "esperar:1500"), ["atende, sem o volume"]);
    assert.deepEqual(teclas(), ["DPAD_UP DPAD_DOWN DPAD_LEFT DPAD_RIGHT DPAD_CENTER BACK HOME VOLUME_UP VOLUME_DOWN VOLUME_MUTE MEDIA_REWIND MEDIA_FAST_FORWARD MEDIA_PLAY_PAUSE"]);
    // Com o dedo na tecla, a seguinte só vai depois de a TV atender à de antes, e nenhuma se junta.
    await celular.controlar("esperar:800", "cima", "repetir:cima", "repetir:cima", "esperar:800", "repetir:cima", "esperar:800");
    assert.deepEqual(teclas(), ["DPAD_UP", "DPAD_UP"]);
    tv.aoTocar = (tecla) => tecla === "KEYCODE_DPAD_UP" && tv.cortar();
    assert.deepEqual(await celular.controlar("esperar:800", "baixo", "esperar:800", "cima", "esperar:2500"), ["atende, sem o volume", "atende, sem o volume", "não atende: java.io.EOFException"]);
    assert.deepEqual(teclas(), ["DPAD_DOWN", "DPAD_UP", "DPAD_UP"], "a que derruba a conversa duas vezes não vai uma terceira");
    assert.deepEqual(celular.foram, ["baixo"]);
    tv.aoTocar = null;
    // A de ligar e desligar vê antes como ela está, e não se mistura às que foram dadas antes e depois dela.
    await celular.controlar("cima", "ligar", "baixo", "esperar:3500");
    assert.deepEqual([teclas(), tv.forca], [["DPAD_UP", "SLEEP", "DPAD_DOWN"], "Asleep"]);
    await celular.controlar("ligar", "esperar:7000");
    assert.deepEqual([teclas(), tv.forca], [["WAKEUP", "HOME"], "Awake"]);
    // Quem toca e já sai do controle não perde o toque.
    await celular.controlar("esperar:800", "inicio");
    assert.deepEqual(teclas(), ["HOME"]);
  }));

  test("o volume é da Fire TV quando o som sai dela mesma, e da outra TV quando sai pelo cabo ou ela não diz", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    for (const [saida, disse] of [["speaker", "atende"], ["hdmi_arc", "atende"], ["bt_a2dp", "atende"], ["hdmi", "atende, sem o volume"], ["hdmi(400)", "atende, sem o volume"], ["", "atende, sem o volume"]]) {
      tv.saida = saida;
      assert.deepEqual(await celular.controlar("esperar:800"), [disse], saida);
    }
  }));

  test("o que a Fire TV sabe da TV em que está encaixada, nos lugares que a versão dela tem", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    assert.equal(await celular.emQualTv(), "#\n#\n");
    tv.encaixada = { imagem: "SAM", tela: "SAM", cec: 240 };
    const disse = (await celular.emQualTv()).split("#\n");
    assert.match(disse[0], /^Display 1 \(HWC display 0\): port=0 pnpId=SAM displayName="TV"\n$/);
    assert.match(disse[1], /^DeviceProductInfo\{name=TV, manufacturerPnpId=SAM, productId=1, modelYear=null, manufactureDate=ManufactureDate\{week=1, year=2020\}\n$/);
    assert.match(disse[2], /^ +CEC: logical_address: 0x00 device_type: 0 vendor_id: 240 display_name: TV /);
  }));

  test("a LG, que é a própria TV, não está encaixada em nenhuma", com("lg", abrirLg, {}, async (tv, celular) => {
    assert.equal(await celular.emQualTv(), "");
  }));

  test("o controle da TV que não atende espera por ela, e volta a valer quando ela atende", com("google", abrirGoogleConhecida, {}, async (tv, celular) => {
    celular.mudarFicha({ endereco: "127.0.0.250" });
    const disse = await celular.controlar("cima", "esperar:5000");
    assert.ok(disse.length >= 2 && disse.length <= 4, disse.join("\n"));
    for (const linha of disse) assert.match(linha, /^não atende: java\.net\.ConnectException/);
    celular.mudarFicha({ endereco: celular.endereco });
    assert.deepEqual([await celular.controlar("baixo", "esperar:1000"), tv.mandou], [["atende"], ["tecla 20"]], "o que se tocou antes não sobra para depois");
  }));

  // O mesmo pedido que desliga quase todas também as liga: a que já está desligada não pode receber nenhum.
  for (const nova of [true, false]) {
    test(`desligar a LG${nova ? "" : " antiga"}, que nem sempre responde`, com("lg", abrirLg, { nova }, async (tv, celular) => {
      await celular.ligar();
      assert.match(await celular.desligar(), /"type":"response"/);
      assert.equal(tv.ligada, "Active Standby");
      assert.equal(await celular.desligar(), "já estava desligada");
      assert.equal(tv.ligada, "Active Standby");
      for (const [aoDesligar, disse] of [["some", /^java\.(io\.EOF|net\.Socket)Exception/], ["muda", /^java\.net\.SocketTimeoutException/]]) {
        Object.assign(tv, { ligada: "Active", app: "netflix", aoDesligar });
        assert.match(await celular.desligar(), disse);
        assert.equal(tv.ligada, "Active Standby", aoDesligar);
      }
      Object.assign(tv, { ligada: "Active", app: "netflix", aoDesligar: "recusa" });
      assert.match(await celular.desligar(), /IOException: .*"type":"error"/);
      tv.chaves.clear();
      assert.match(await celular.desligar(), /NaoConhece/);
      assert.equal(tv.ligada, "Active");
    }));

    test(`desligar a Samsung${nova ? "" : " antiga"}`, com("samsung", abrirSamsung, { nova }, async (tv, celular) => {
      await celular.ligar();
      assert.equal(await celular.desligar(), "mandei desligar");
      assert.deepEqual([tv.teclas.splice(0), tv.ligada], [["KEY_POWER"], "standby"]);
      if (nova) {
        assert.equal(await celular.desligar(), "já estava desligada");
        // A que vira um quadro na parede: um toque só a põe nele.
        Object.assign(tv, { ligada: "on", quadro: true });
        assert.equal(await celular.desligar(), "mandei desligar");
        assert.deepEqual([tv.teclas.splice(0), tv.ligada, tv.arte], [["KEY_POWER segurada"], "standby", false]);
        Object.assign(tv, { ligada: "on", aceita: false, chave: "outra" });
        assert.match(await celular.desligar(), /NaoConhece/);
      }
      celular.mudarFicha({ id: "a de casa" });
      assert.match(await celular.desligar(), /quem atende neste endereço é outra TV/);
      assert.deepEqual(tv.teclas, []);
    }));
  }

  test("desligar a Google TV pelo controle dela, também a que fecha a conversa ao se apagar", com("google", abrirGoogleConhecida, {}, async (tv, celular) => {
    for (const tecla of ["liga", "some"]) {
      Object.assign(tv, { ligada: true, tecla });
      assert.equal(await celular.desligar(), "mandei desligar", tecla);
      assert.deepEqual([tv.mandou.splice(0), tv.ligada], [["tecla 26"], false]);
      assert.equal(await celular.desligar(), "já estava desligada");
      assert.deepEqual([tv.mandou, tv.ligada], [[], false]);
    }
  }));

  test("desligar a Fire TV: dorme com a tecla que só faz isso, e a de ligar fica para a que não atendeu", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    const AJUSTES = "hdmi_control_auto_device_off_enabled=0\nhdmi_control_enabled=1\n";
    /** Com a TV assim, as teclas que saem e o que ela responde, sem os ajustes do HDMI-CEC, que vão junto. */
    const pedir = async (estado) => {
      Object.assign(tv, { forca: "Awake", atende: ["KEYCODE_SLEEP", "KEYCODE_POWER"], some: false, teclas: [], ...estado });
      const disse = await celular.desligar();
      assert.equal(disse.startsWith(AJUSTES), tv.teclas.length > 0);
      assert.ok(["Asleep", "Dozing"].includes(tv.forca));
      return [tv.teclas.map((tecla) => tecla.replace("KEYCODE_", "")), disse.replace(AJUSTES, "")];
    };
    assert.deepEqual(await pedir({}), [["SLEEP"], "dormiu"]);
    assert.deepEqual(await pedir({ forca: "Dreaming" }), [["SLEEP"], "dormiu"]);
    for (const forca of ["Asleep", "Dozing"]) assert.deepEqual(await pedir({ forca }), [[], "já estava desligada"]);
    assert.deepEqual(await pedir({ atende: ["KEYCODE_POWER"] }), [["SLEEP", "POWER"], "a tecla de dormir não valeu, e foi a de ligar"]);
    const [teclas, disse] = await pedir({ some: true });
    assert.deepEqual(teclas, ["SLEEP"]);
    assert.match(disse, /^java\.(io|net)\.\w+Exception/);
    Object.assign(tv, { some: false, chaves: [] });
    assert.match(await celular.desligar(), /NaoConhece/);
  }));

  test("a Fire TV conta se o HDMI-CEC dela está ligado", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    for (const cec of ["1", "0"]) {
      tv.cec = cec;
      await celular.olhar();
      assert.equal(celular.cru.cec, cec);
    }
  }));

  test("a Google TV pelo controle dela", com("google", abrirGoogleConhecida, {}, async (tv, celular) => {
    for (const [tecla, vezes] of [["pausar"], ["tocar"], ["trocar"], ["adiantar", 3], ["voltar"]]) assert.equal(await celular.apertar(tecla, vezes), "");
    assert.deepEqual(tv.mandou.splice(0), ["tecla 127", "tecla 126", "tecla 85", "tecla 90", "tecla 90", "tecla 90", "tecla 89"]);
    tv.ligada = false;
    assert.match(await celular.apertar("tocar"), /continua desligada/);
    assert.deepEqual(tv.mandou, [], "a desligada não acorda");
  }));

  // O serviço de controle das mais novas diz o nome dele mesmo no lugar do aplicativo da frente.
  const O_PROPRIO = "com.google.android.tv.remote.service";
  const PLUTO = "tv.pluto.android";

  test("a Google TV com a depuração ligada conta o aplicativo de verdade, o ponto e a pausa", com("google", abrirGoogleComDepuracao, {}, async (tv, celular) => {
    const { depuracao } = tv;
    tv.app = O_PROPRIO;
    Object.assign(depuracao, { app: PLUTO, sessao: { app: PLUTO, tocando: false, posicao: 42_000, ha: 9000, titulo: "Pingu, T1:E1, null" } });
    // Enquanto a pessoa não a liga por aqui, ninguém bate naquela porta: ela perguntaria na tela da TV.
    assert.deepEqual(await celular.olhar(), { ligada: true, app: O_PROPRIO });
    assert.deepEqual(celular.cru, { modelo: "Marca Modelo 55 7.1.10351" });
    assert.equal(depuracao.perguntou, 0);

    assert.match(await celular.depurar(), /^na TV: Ela está perguntando se permite a depuração\. .*\nMarca\nModelo 55\n14\npackage:tv\.pluto\.android\npackage:br\.com\.claro\.now\.smarttvclient$/);
    assert.deepEqual(depuracao.ajustou, ["global adb_allowed_connection_time 0"], "ela não esquece o celular que passa uns dias longe");
    assert.deepEqual(await celular.olhar(), { ligada: true, depurou: true, app: PLUTO, tocando: false, posicao: 42_000, titulo: "Pingu", mais: "T1:E1" });
    assert.equal(celular.cru.depuracao.forca, "Awake");
    depuracao.sessao.tocando = true;
    const { posicao } = await celular.olhar();
    assert.ok(posicao >= 51_000 && posicao < 60_000, `tocando, o ponto anda: ${posicao}`);
    assert.equal(depuracao.perguntou, 1);

    // Na troca de uma tela por outra, ninguém está na frente.
    Object.assign(depuracao, { app: "", sessao: null });
    assert.deepEqual(await celular.olhar(), { ligada: true, depurou: true, app: O_PROPRIO });
    depuracao.forca = "Dozing";
    assert.equal((await celular.olhar()).ligada, false, "apagada, com o controle ainda a dizer que não");
    tv.ligada = false;
    assert.deepEqual(await celular.olhar(), { ligada: false });
  }));

  test("a Google TV que não conta pelo Cast em qual Wi-Fi está conta pela depuração, já na olhada seguinte a ela ser ligada", com("google", abrirGoogleComDepuracao, {}, async (tv, celular) => {
    await celular.olhar();
    assert.equal(celular.ficha().wifi, undefined);
    tv.depuracao.mostra = { estado: 'connected to "Casa 5G"' };
    await celular.depurar();
    await celular.olhar();
    assert.equal(celular.ficha().wifi, "Casa 5G");
    // Passada para o cabo, fica o que ela já tinha dito, e o servidor recebe o que ela diz agora.
    tv.depuracao.mostra = { estado: "not connected" };
    assert.deepEqual(await celular.wifi(), ["Casa 5G", "Wifi is not connected"]);
  }));

  test("na Google TV com a depuração, o Cast só completa o que é do mesmo título", com("google", abrirGoogleComDepuracao, {}, async (tv, celular) => {
    const { depuracao } = tv;
    await celular.depurar();
    const YOUTUBE = "com.google.android.youtube.tv";
    tv.cast = { nome: "YouTube", titulo: "Pingu", mais: "Canal", tocando: true, posicao: 30, duracao: 300 };
    Object.assign(depuracao, { app: YOUTUBE, sessao: { app: YOUTUBE, tocando: false, posicao: 42_000, ha: 0, titulo: "Pingu, Outro canal, null" } });
    const daDepuracao = { ligada: true, depurou: true, app: YOUTUBE, tocando: false, posicao: 42_000 };
    assert.deepEqual(await celular.olhar(), { ...daDepuracao, titulo: "Pingu", mais: "Outro canal", nome: "YouTube", duracao: 300_000 });
    // O vídeo que ficou no Cast enquanto a pessoa abriu outra coisa.
    depuracao.sessao.titulo = "Dark, null, null";
    assert.deepEqual(await celular.olhar(), { ...daDepuracao, titulo: "Dark" });
    depuracao.sessao.titulo = "null, null, null";
    assert.deepEqual(await celular.olhar(), daDepuracao, "sem o título, não se sabe se é o mesmo");
    depuracao.sessao = null;
    assert.deepEqual(await celular.olhar(), { ligada: true, depurou: true, app: YOUTUBE, nome: "YouTube", tocando: true, titulo: "Pingu", mais: "Canal", posicao: 30_000, duracao: 300_000 });
    tv.cast = { nome: "YouTube" };
    assert.deepEqual(await celular.olhar(), { ligada: true, depurou: true, app: YOUTUBE, nome: "YouTube" });
  }));

  test("na Google TV com a depuração, a tecla vai por ela, que confere; sem ela responder, pelo controle", com("google", abrirGoogleComDepuracao, {}, async (tv, celular) => {
    const { depuracao } = tv;
    await celular.depurar();
    Object.assign(depuracao, { app: PLUTO, sessao: { app: PLUTO, tocando: true, posicao: 42_000, ha: 0, titulo: "null, null, null" }, atende: ["KEYCODE_MEDIA_PLAY_PAUSE"] });
    assert.equal(await celular.apertar("pausar"), "");
    assert.deepEqual([depuracao.sessao.tocando, tv.mandou], [false, []]);
    assert.equal(await celular.apertar("adiantar", 2), "");
    assert.deepEqual([depuracao.teclas.at(-1), tv.mandou], ["KEYCODE_MEDIA_FAST_FORWARD KEYCODE_MEDIA_FAST_FORWARD", []]);
    // A depuração desligada nos ajustes da TV: o que o controle conta continua valendo, e ele a tenta de novo na olhada seguinte.
    depuracao.fechar();
    tv.app = O_PROPRIO;
    assert.deepEqual(await celular.olhar(), { ligada: true, depurou: false, app: O_PROPRIO });
    assert.match(celular.cru.semDepuracao, /ConnectException/);
    assert.equal(celular.ficha().depura, true);
    assert.equal(await celular.apertar("tocar"), "");
    assert.deepEqual(tv.mandou, ["tecla 126"]);
    assert.match(await celular.depurar(), /FaltaPreparar: java\.net\.ConnectException/);
  }));

  test("a Google TV que esquece o celular da depuração volta a ser como antes, sem perguntar nada na tela dela", com("google", abrirGoogleComDepuracao, {}, async (tv, celular) => {
    const { depuracao } = tv;
    depuracao.aceita = false;
    assert.match(await celular.depurar(), /\ndesistiu$/);
    assert.equal(celular.ficha().depura, undefined);
    depuracao.aceita = true;
    await celular.depurar();
    const perguntou = depuracao.perguntou;
    depuracao.chaves.length = 0;
    assert.equal((await celular.olhar()).depurou, false);
    assert.equal((await celular.olhar()).depurou, undefined);
    assert.equal(depuracao.perguntou, perguntou);
    // A de outra casa no mesmo endereço nem chega a ouvir a batida.
    celular.mudarFicha({ depura: undefined });
    tv.fechar();
    assert.match(await celular.depurar(), /ConnectException/);
    assert.doesNotMatch(await celular.depurar(), /FaltaPreparar/);
  }));

  test("a Google TV com a porta da depuração aberta é uma TV só", com("google", abrirGoogleComDepuracao, { rede: "127.0.10" }, async (tv, celular) => {
    const achada = [{ tipo: "google", nome: "TV da sala", id: "AA:BB:CC:DD:EE:FF", endereco: celular.endereco }];
    assert.deepEqual(await celular.em(), achada);
    assert.deepEqual(await celular.procurar(), achada);
    assert.deepEqual([celular.relato.portas.fire, celular.relato.dial, celular.relato.fireTvs], [1, 1, 0], "o Cast dela atende na porta do DIAL");
    assert.equal(tv.depuracao.perguntou, 0);
  }));

  test("o aplicativo que conta o título também se deixa ler a fundo quando o servidor pede", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    Object.assign(tv, { sessao: { app: tv.app, tocando: false, posicao: 42_000, ha: 0, titulo: "Pingu, null, null" }, escrito: [["resta", "-23:47"]] });
    assert.equal((await celular.olhar({ [tv.app]: ["tela"] })).aFundo, undefined);
    const { aFundo, titulo } = await celular.olhar({ [tv.app]: ["sempre", "tela", "sessoes"] });
    assert.deepEqual([titulo, aFundo.tela, Object.keys(aFundo).sort()], ["Pingu", "60,0,600,40\tresta\t-23:47", ["feita", "sessoes", "tela"]]);
    assert.match(aFundo.sessoes, /package=com\.outra\.musica[^]*package=com\.amazon\.firebat/, "as de todos os aplicativos");
  }));

  test("a Fire TV só acorda para abrir no toque da pessoa, que também traz a TV para ela", com("fire", abrirFire, {}, async (tv, celular) => {
    await celular.ligar();
    tv.abre = { "https://play.hbomax.com/video": ["com.hbo.hbonow/.Tela"] };
    /** Com a TV assim, o que o pedido faz: se abriu, as teclas apertadas e como ela ficou. */
    const pedir = async (forca, acordar, atende = ["KEYCODE_WAKEUP", "KEYCODE_POWER"]) => {
      Object.assign(tv, { forca, atende, teclas: [], abriu: [] });
      const disse = await celular.abrir({ link: "https://play.hbomax.com/video/1", ...(acordar && { acordar }) });
      assert.match(disse, tv.abriu.length ? /^Starting: / : /^continua desligada$/);
      return [tv.abriu.length, tv.teclas.map((tecla) => tecla.replace("KEYCODE_", "")), tv.forca];
    };
    assert.deepEqual(await pedir("Awake", false), [1, [], "Awake"]);
    assert.deepEqual(await pedir("Awake", true), [1, ["HOME"], "Awake"]);
    assert.deepEqual(await pedir("Dreaming", false), [1, ["WAKEUP"], "Awake"], "a tela de descanso fica por cima do que se abre");
    assert.deepEqual(await pedir("Dreaming", true), [1, ["WAKEUP", "HOME"], "Awake"]);
    for (const forca of ["Asleep", "Dozing"]) {
      assert.deepEqual(await pedir(forca, false), [0, [], forca]);
      assert.deepEqual(await pedir(forca, true), [1, ["WAKEUP", "HOME"], "Awake"]);
    }
    assert.deepEqual(await pedir("Asleep", true, ["KEYCODE_POWER"]), [1, ["WAKEUP", "POWER", "HOME"], "Awake"]);
    assert.deepEqual(await pedir("Asleep", true, []), [0, ["WAKEUP", "POWER"], "Asleep"]);
  }));

  test("a Fire TV que não responde na rede é achada pela porta da depuração, ou pelo endereço digitado", com("fire", abrirFire, { rede: "127.0.9" }, async (tv, celular) => {
    const { endereco } = celular;
    // Pode ser um celular com a depuração ligada: quem escolhe tem de saber disso.
    assert.deepEqual(await celular.procurar(), [{ tipo: "fire", nome: `Fire TV ou outro Android (${endereco})`, id: "", endereco }]);
    assert.deepEqual(await celular.em(), [{ tipo: "fire", nome: "Fire TV", id: "", endereco }]);
    assert.deepEqual([await celular.em("127.0.9.250"), celular.relato.aparelhos], [[], 1], "há um aparelho, que não é TV");
    assert.deepEqual([await celular.em("255.255.255.255"), celular.relato.aparelhos], [[], 0], "não há ninguém");
    assert.equal(tv.perguntou, 0, "procurar não faz pergunta nenhuma na tela");
    assert.match(await celular.ligar(), /ligada/);
    assert.deepEqual(await celular.procurar(), [{ tipo: "fire", nome: "Fire TV do quarto", id: "FIRE123", endereco }]);
  }));

  test("a Fire TV que diz não, e a que esqueceu o celular", com("fire", abrirFire, {}, async (tv, celular) => {
    tv.aceita = false;
    assert.match(await celular.ligar(), /desistiu/);
    tv.aceita = true;
    assert.match(await celular.ligar(), /ligada/);
    tv.chaves.length = 0;
    assert.match((await celular.olhar()).erro, /NaoConhece/);
  }));

  test("a Fire TV aceita sem a caixinha de lembrar pergunta de novo, até a pessoa marcar", com("fire", abrirFire, {}, async (tv, celular) => {
    tv.marcada = (vez) => vez === 2;
    assert.match(await celular.ligar(), /^na TV: Ela está perguntando .*\nna TV: Ela aceitou só por esta vez, .*marque a caixinha Sempre permitir antes de aceitar\.\nligada /);
    assert.equal(tv.perguntou, 2);
    assert.equal((await celular.olhar()).ligada, true);
  }));

  test("a Fire TV que nunca lembra do celular não fica perguntando para sempre", com("fire", abrirFire, {}, async (tv, celular) => {
    tv.marcada = () => false;
    assert.match(await celular.ligar(), /desistiu/);
    assert.equal(tv.perguntou, 3);
  }));

  test("o Fire TV com a depuração desligada é reconhecido na rede, sem nada mudar na tela dele, e ligado quando ela é ligada", com("fire", abrirFireFechado, { rede: "127.0.11" }, async (tv, celular) => {
    const fechada = { tipo: "fire", nome: "Fire TV", id: "", endereco: celular.endereco, fechada: true };
    assert.deepEqual(await celular.procurar(), [fechada]);
    assert.deepEqual([celular.relato.portas.fire, celular.relato.dial, celular.relato.fireTvs], [0, 1, 1]);
    assert.deepEqual(await celular.em(), [fechada]);
    assert.deepEqual([...new Set(tv.pedidos)], ["GET /apps/FireTVRemote"], "um POST abriria algo nele");
    assert.match(await celular.ligar(), /FaltaPreparar/);
    assert.equal(await celular.comDepuracao(), "false");
    const aberta = await tv.ligarADepuracao();
    assert.equal(await celular.comDepuracao(), "true");
    assert.equal(aberta.perguntou, 0, "olhar se ela já foi ligada não faz pergunta nenhuma na tela");
    // Já não há dúvida de que é um Fire TV, e não um celular.
    assert.deepEqual(await celular.procurar(), [{ tipo: "fire", nome: "Fire TV", id: "", endereco: celular.endereco }]);
    assert.match(await celular.ligar(), /ligada/);
    assert.deepEqual(await celular.procurar(), [{ tipo: "fire", nome: "Fire TV do quarto", id: "FIRE123", endereco: celular.endereco }]);
  }));

  test("quem atende na porta do Fire TV e não é um não conta, nem o que se cala faz esperar", com("fire", abrirCalado, { rede: "127.0.12", porta: 8009 }, async (calado, celular) => {
    const outro = await abrirDial("127.0.12.200", { aplicativo: "YouTube" });
    try {
      const em = Date.now();
      assert.deepEqual(await celular.procurar(), []);
      assert.ok(Date.now() - em < 15_000);
      assert.deepEqual([celular.relato.dial, celular.relato.fireTvs], [2, 0]);
      assert.equal(outro.pedidos.length, 1);
    } finally {
      outro.fechar();
    }
  }));
});
