/**
 * Os menus de uma TV emulada, andados com as setas e o OK do controle dela: o passo a passo do Ver em tempo real (servidor/controle.js)
 * tem de dizer os nomes que a pessoa vai ler neles, e cada Android dá os seus. Quem não acha o nome não liga a leitura.
 *
 * Uso: node menus.mjs TV, pelo nome que o adb lhe dá. Quem a liga é o quero_ver_menus_da_tv.yml.
 */

import { VER_EM_TEMPO_REAL } from "../../servidor/controle.js";
import { aparelho, dizer, esperar } from "./aparelho.mjs";

const tv = aparelho(process.argv[2]);
const { texto: passos } = VER_EM_TEMPO_REAL.depurar;
let falhas = 0;
function conferir(oQue, certo) {
  if (!certo) falhas++;
  dizer(certo ? "certo:" : "ERRADO:", oQue);
}

/** As configurações da TV, na primeira tela delas. A Google TV sem conta nenhuma às vezes põe a escolha da conta por cima. */
async function abrir() {
  for (let vez = 0; vez < 4; vez++) {
    tv.shell("am start --activity-clear-task -a android.settings.SETTINGS");
    await esperar(6000);
    if (/Configurações|Settings/.test(tv.escrito())) return;
    dizer("no lugar das configurações:", tv.escrito());
  }
}

/**
 * O que está escrito na tela, em `nomes`, e, desses, o que está no item em que o controle parou, em `escolhido`. A tela que ainda muda não
 * se deixa ler.
 */
async function ler() {
  for (let vez = 0; vez < 8; vez++, await esperar(700)) {
    const agora = tv.tela();
    const { esquerda, direita, alto, embaixo } = agora.find((no) => no.focado) || {};
    const escritos = agora.filter((no) => no.texto);
    const escolhido = escritos.filter((no) => no.x >= esquerda && no.x <= direita && no.y >= alto && no.y <= embaixo).map((no) => no.texto);
    if (escolhido.length) return { nomes: escritos.map((no) => no.texto), escolhido };
  }
  return { nomes: [], escolhido: [] };
}

/**
 * Desce pela lista da tela, e depois sobe, até um item que `serve`, e aperta OK nele tantas `vezes`. Devolve o nome que ela lhe dá. Com ele
 * ainda fora da vista, anda de quatro em quatro: um por um, a lista dos idiomas levaria minutos.
 */
async function entrar(serve, vezes = 1) {
  const passou = new Set();
  for (const tecla of [" DPAD_DOWN", " DPAD_UP"]) {
    // Quem continua no mesmo item chegou ao fim da lista.
    for (let iguais = 0, antes = ""; iguais < 2; ) {
      const { nomes, escolhido } = await ler();
      nomes.forEach((nome) => passou.add(nome));
      const nome = escolhido.find(serve);
      if (nome) {
        dizer("no menu:", [...passou].join(" | "));
        tv.foto(nome);
        if (vezes) tv.shell(`input keyevent${" DPAD_CENTER".repeat(vezes)}`);
        await esperar(2500);
        return nome;
      }
      iguais = escolhido.join() === antes ? iguais + 1 : 0;
      antes = escolhido.join();
      tv.shell(`input keyevent${tecla.repeat(nomes.some(serve) ? 1 : 4)}`);
      await esperar(300);
    }
  }
  tv.foto("onde parou");
  throw new Error(`o menu não tem o que se procura: ${[...passou].join(" | ")}`);
}

/**
 * Os aplicativos da própria TV passam a falar português, como na de quem vai usar isto. Trocar o idioma dela inteira, daqui, não se pode, e
 * a que não troca o do aplicativo vai pelos menus.
 */
async function falarPortugues() {
  const dosMenus = tv.shell("cmd package resolve-activity --brief -a android.settings.SETTINGS | tail -1").split("/")[0];
  dizer("o idioma dos menus:", tv.shell(`cmd locale set-app-locales ${dosMenus} --user 0 --locales pt-BR 2>&1; cmd locale get-app-locales ${dosMenus} --user 0 2>&1; true`));
  await abrir();
  if (/Configurações/.test(tv.escrito())) return;
  dizer("a TV segue noutro idioma:", tv.escrito());
  await entrar((nome) => /^(System|Device Preferences)$/.test(nome));
  await entrar((nome) => /^Languages?$/.test(nome));
  // Há TV que põe o país noutra lista, depois do idioma.
  if (/^Português$/i.test(await entrar((nome) => /^Português( \(Brasil\))?$/i.test(nome)))) await entrar((nome) => nome === "Brasil");
  await esperar(10_000);
  await abrir();
}

const seguir = async (serve, vezes) => {
  const nome = await entrar(serve, vezes);
  conferir(`os passos dizem "${nome}"`, passos.includes(nome));
};
const desenvolvedor = () => tv.shell("settings get global development_settings_enabled") === "1";

dizer("Android", tv.shell("getprop ro.build.version.release"));
await falarPortugues();
tv.shell("settings put global development_settings_enabled 0");
await seguir((nome) => /^(Sistema|Preferências do dispositivo)$/.test(nome));
await seguir((nome) => /^Sobre$/.test(nome));
// O da versão, que fica perto dele, abre uma brincadeira do Android.
await seguir((nome) => /build|compila/i.test(nome), 7);
tv.foto("depois dos sete toques");
conferir(`os 7 toques ligaram as opções: ${tv.escrito()}`, desenvolvedor());
tv.shell("input keyevent BACK");
await esperar(2000);
await seguir((nome) => /^Opções do desenvolvedor$/i.test(nome));
// Ela já está ligada: é por ela que este roteiro mexe na TV.
await seguir((nome) => /^Depuração (por |de |do )?USB$/i.test(nome), 0);
tv.shell("input keyevent HOME");
dizer(falhas ? `${falhas} falhas` : "tudo certo");
process.exit(falhas ? 1 : 0);
