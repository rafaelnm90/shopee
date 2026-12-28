/**
 * Pôr o app na tela do celular sem passar pelo menu do navegador. O Chrome avisa quando dá e guarda a vez até o toque no botão. O iPhone
 * não avisa nem instala por um botão: nele, a tela só diz onde tocar.
 */

import { estado, mudou } from "./nucleo.js";

/** Se a pessoa já disse que não quer: "nao". */
const NO_CELULAR = "quero-ver:instalar";
/** O pedido que o Chrome deixou guardar. Cada um serve uma vez. */
let vez = null;

export function esperarAVez() {
  addEventListener("beforeinstallprompt", (evento) => {
    // Sem isto, ele mostraria a faixa dele por cima da nossa.
    evento.preventDefault();
    vez = evento;
    mudou();
  });
  addEventListener("appinstalled", () => {
    vez = null;
    mudou();
  });
}

const naTelaDoCelular = () => matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;

/** Como se instala aqui: "botao" ou "iphone". Null é não ter o que oferecer: já está instalado, a pessoa não quis ou o navegador não deixa. */
export function comoInstalar() {
  if (estado.noClaude || naTelaDoCelular() || localStorage.getItem(NO_CELULAR)) return null;
  return vez ? "botao" : /iPhone|iPad|iPod/.test(navigator.userAgent) ? "iphone" : null;
}

/** Abre a janela do próprio celular, que pergunta se é para instalar. Só no toque de um botão. */
export function instalar() {
  vez?.prompt();
  vez = null;
  mudou();
}

export function recusarInstalar() {
  localStorage.setItem(NO_CELULAR, "nao");
  mudou();
}
