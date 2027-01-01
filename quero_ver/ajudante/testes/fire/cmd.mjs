/**
 * O cmd da TV de mentira: quem abre um endereço, escrito como num Android 9, e como está o Wi-Fi, que só se sabe dizer do Android 11 em
 * diante. O ABRE é {começo do endereço: [telas]}, e o `estado` do WIFI, o que ela diz dele.
 */
const { estado } = JSON.parse(process.env.WIFI);
if (process.argv.slice(2).join(" ") === "wifi status") {
  const ligado = ["Wifi is enabled", "Wifi scanning is always available", "==== Primary ClientModeManager instance ====", `Wifi is ${estado}`];
  if (estado) console.log((estado === "disabled" ? ["Wifi is disabled", "Wifi scanning is only available when wifi is enabled"] : ligado).join("\n"));
  process.exit(estado ? 0 : 255);
}
const telas = Object.entries(JSON.parse(process.env.ABRE || "{}")).flatMap(([comeco, delas]) => (process.argv.at(-1).startsWith(comeco) ? delas : []));
const linhas = telas.map((tela, i) => `  Activity #${i}:\n    priority=0 preferredOrder=0 match=0x208000 specificIndex=-1 isDefault=true\n    ${tela}`);
console.log(process.argv[2] !== "package" || !linhas.length ? "No activities found" : [`${linhas.length} activities found:`, ...linhas].join("\n"));
