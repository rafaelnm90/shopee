/**
 * O cmd da TV de mentira: quem abre um endereço, escrito como num Android 9, como está o Wi-Fi, que só se sabe dizer do Android 11 em
 * diante, e os ajustes dela. O ABRE é {começo do endereço: [telas]}, o `estado` do WIFI, o que ela diz dele, e o CEC, o ajuste do HDMI-CEC.
 */
const { estado } = JSON.parse(process.env.WIFI);
const pedido = process.argv.slice(2).join(" ");
const ajustes = { adb_enabled: "1", hdmi_control_auto_device_off_enabled: "0", hdmi_control_enabled: process.env.CEC, wifi_on: "1" };
if (pedido === "settings list global") console.log(Object.entries(ajustes).map(([nome, valor]) => `${nome}=${valor}`).join("\n"));
if (pedido.startsWith("settings get global ")) console.log(ajustes[process.argv.at(-1)] ?? "null");
if (pedido.startsWith("settings ")) process.exit();
if (pedido === "wifi status") {
  const ligado = ["Wifi is enabled", "Wifi scanning is always available", "==== Primary ClientModeManager instance ====", `Wifi is ${estado}`];
  if (estado) console.log((estado === "disabled" ? ["Wifi is disabled", "Wifi scanning is only available when wifi is enabled"] : ligado).join("\n"));
  process.exit(estado ? 0 : 255);
}
const telas = Object.entries(JSON.parse(process.env.ABRE || "{}")).flatMap(([comeco, delas]) => (process.argv.at(-1).startsWith(comeco) ? delas : []));
const linhas = telas.map((tela, i) => `  Activity #${i}:\n    priority=0 preferredOrder=0 match=0x208000 specificIndex=-1 isDefault=true\n    ${tela}`);
console.log(process.argv[2] !== "package" || !linhas.length ? "No activities found" : [`${linhas.length} activities found:`, ...linhas].join("\n"));
