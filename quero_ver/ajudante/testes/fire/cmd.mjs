/** O cmd da Fire TV de mentira: quem abre um endereço, escrito como num Android 9. O ABRE é {começo do endereço: [telas]}. */
const telas = Object.entries(JSON.parse(process.env.ABRE || "{}")).flatMap(([comeco, delas]) => (process.argv.at(-1).startsWith(comeco) ? delas : []));
const linhas = telas.map((tela, i) => `  Activity #${i}:\n    priority=0 preferredOrder=0 match=0x208000 specificIndex=-1 isDefault=true\n    ${tela}`);
console.log(process.argv[2] !== "package" || !linhas.length ? "No activities found" : [`${linhas.length} activities found:`, ...linhas].join("\n"));
