/** O uiautomator da Fire TV de mentira: o que está no ESCRITO, [[nome, dizeres], ...], um embaixo do outro. Sem ele, a tela não para quieta. Com a PAGINA, é uma página da internet: "calada" ou "acordada". */
const { ESCRITO, NA_FRENTE, PAGINA } = process.env;
const seguro = (dizeres) => dizeres.replaceAll("&", "&amp;").replaceAll('"', "&quot;").replaceAll("<", "&lt;").replaceAll("\n", "&#10;");
const coisa = ([nome, dizeres, descricao = ""], i) => `<node index="${i}" text="${seguro(dizeres)}" resource-id="${NA_FRENTE}:id/${nome}" class="android.widget.TextView" package="${NA_FRENTE}" content-desc="${seguro(descricao)}" checkable="false" bounds="[60,${40 * i}][600,${40 * i + 40}]" />`;
const caixa = (classe, dentro) => `<node index="0" text="" resource-id="" class="${classe}" package="${NA_FRENTE}" content-desc="" checkable="false" bounds="[0,0][1920,1080]"${dentro ? `>${dentro}</node>` : " />"}`;
const pagina = (dentro) => (PAGINA ? caixa("android.webkit.WebView", PAGINA === "calada" ? "" : dentro) : dentro);
if (!ESCRITO) console.log("ERROR: could not get idle state.");
else console.log(`UI hierchary dumped to: ${process.argv[3]}\n<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><hierarchy rotation="0">${caixa("android.widget.FrameLayout", pagina(JSON.parse(ESCRITO).map(coisa).join("")))}</hierarchy>`);
