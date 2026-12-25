/**
 * O app instalado sempre na versão mais nova. Quando sai uma, o sw.js troca os arquivos guardados no celular, mas a página
 * que já está aberta segue com os de antes. Daqui ela recarrega sozinha, no mesmo lugar: na hora, se a pessoa ainda não tocou
 * em nada ou não está no app; senão, quando ela muda de tela ou sai. Quem está no meio de um texto não perde o que escreveu.
 */

/** De quanto em quanto tempo, no máximo, o app que volta à frente procura uma versão nova. */
const ENTRE_BUSCAS = 10 * 60 * 1000;
/** Logo depois de uma publicação, o servidor responde ora com uma versão, ora com a outra: a página não pode ir e voltar. */
const ENTRE_TROCAS = 60 * 1000;
const TROCOU = "quero-ver:trocou";

const CAMPOS_DE_TEXTO = "input:not([type=checkbox], [type=file], [readonly]), textarea";
const noMeioDeUmTexto = () => [...document.querySelectorAll(CAMPOS_DE_TEXTO)].some((campo) => campo.value !== campo.defaultValue);

export function seguirAVersao() {
  const { serviceWorker } = navigator;
  if (!serviceWorker) return;
  const registro = serviceWorker.register("sw.js");
  let temArquivos = Boolean(serviceWorker.controller);
  let saiu = false;
  let mexeu = false;
  let procurada = 0;

  function procurar() {
    if (Date.now() - procurada < ENTRE_BUSCAS) return;
    procurada = Date.now();
    // Sem internet, fica para a próxima.
    registro.then((r) => r.update()).catch(() => {});
  }

  function trocar() {
    if (!saiu || noMeioDeUmTexto()) return;
    sessionStorage.setItem(TROCOU, Date.now());
    location.reload();
  }

  for (const toque of ["pointerdown", "keydown"]) addEventListener(toque, () => (mexeu = true), { capture: true, once: true });
  serviceWorker.addEventListener("controllerchange", () => {
    // Na primeira vez, os arquivos que acabam de ser guardados são os desta página mesmo.
    saiu = temArquivos;
    temArquivos = true;
    if ((document.hidden || !mexeu) && Date.now() - sessionStorage.getItem(TROCOU) > ENTRE_TROCAS) trocar();
  });
  addEventListener("hashchange", trocar);
  document.addEventListener("visibilitychange", () => (document.hidden ? trocar() : procurar()));
  procurar();
}
