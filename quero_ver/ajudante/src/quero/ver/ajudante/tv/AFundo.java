package quero.ver.ajudante.tv;

import java.io.IOException;
import java.io.StringReader;
import java.util.Map;
import java.util.StringJoiner;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;

/**
 * O que se lê num aplicativo da TV que não conta ao Android tudo o que está tocando. O servidor pede, pelo nome, as leituras que quer:
 * o `som`, se ele toca alguma coisa; as `partes`, as telas de que ele é feito, com o que cada uma recebeu para mostrar; a `tela`, o que
 * está escrito nela, com o que ela tem dentro em `feita`; e as `sessoes`, o que todos os aplicativos contam do que tocam. Quem as
 * entende é o servidor (servidor/a_fundo.js): assim ele aprende a ler outro aplicativo sem ninguém instalar este de novo. Os comandos
 * são só estes: nenhum vem de fora.
 */
final class AFundo {
    private static final String ESCRITO = "/data/local/tmp/quero-ver.xml";
    private static final Map<String, String> COMANDOS = Map.of(
            "som", "echo $(pidof %s); dumpsys audio | grep u/pid:",
            "partes", "dumpsys activity %s",
            "sessoes", "dumpsys media_session",
            "tela", "rm -f " + ESCRITO + "; uiautomator dump " + ESCRITO + " 2>&1; cat " + ESCRITO + "; rm -f " + ESCRITO);
    /** No meio do pedido, quer dizer que ele vale também no aplicativo que conta o título: a duração, só a tela dele diz. */
    private static final String SEMPRE = "sempre";
    /** Para ler a tela, ela espera até 10 segundos por um momento em que nada se mexa. */
    private static final int ESPERA = 20_000;
    private static final int MAIOR_LEITURA = 30_000;

    /** O nome de cada parte, "#0: Tocador{1a2b3c …", e o que ela recebeu. */
    private static final Pattern PARTE = Pattern.compile("mArguments=.*|(?:#\\d+: )?[\\w.$]+\\{[0-9a-f]+[ }].*");
    /** Uma coisa da tela, "classe{1a2b3c V.E… … 0,0-1920,1080 #7f0a001 app:id/nome}", com o V na que aparece. */
    private static final Pattern COISA = Pattern.compile("( *)[\\w.$]+\\{[0-9a-f]+ (\\S)\\S* \\S+ -?\\d+,-?\\d+--?\\d+,-?\\d+(?: #[0-9a-f]+ \\w+:id/(\\w+))?.*");
    /** O nome da classe de cada coisa da tela, sem o pacote. */
    private static final Pattern CLASSE = Pattern.compile(" class=\"(?:[\\w$]+\\.)*([\\w$]+)\"");
    /** Uma página da internet sem nada dentro: ela só diz o que tem a quem já a leu uma vez. */
    private static final Pattern PAGINA_CALADA = Pattern.compile(" class=\"[\\w.]*WebView\"[^>]*/>");
    /** Os códigos compridos, que podem ser a chave da conta da pessoa: esses não vão adiante. */
    private static final String CODIGOS = "[\\w+/.%-]{40,}=*|\\b[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\\b";

    private AFundo() {}

    static boolean sempre(JSONArray pedidas) {
        for (int i = 0; i < pedidas.length(); i++) if (pedidas.optString(i).equals(SEMPRE)) return true;
        return false;
    }

    /** As leituras pedidas deste aplicativo, as que ela conseguir fazer. */
    static JSONObject ler(Adb adb, String app, JSONArray pedidas) throws JSONException {
        JSONObject lido = new JSONObject();
        try {
            for (int i = 0; i < pedidas.length(); i++) {
                String qual = pedidas.optString(i);
                if (!COMANDOS.containsKey(qual)) continue;
                String comando = String.format(COMANDOS.get(qual), app);
                String resposta = adb.rodar(comando, ESPERA);
                if (qual.equals("partes")) resposta = partes(resposta);
                if (qual.equals("tela")) {
                    if (PAGINA_CALADA.matcher(resposta).find()) resposta = adb.rodar(comando, ESPERA);
                    lido.put("feita", feita(resposta));
                    resposta = escrito(resposta);
                }
                resposta = resposta.trim().replaceAll(CODIGOS, "…");
                lido.put(qual, resposta.substring(0, Math.min(resposta.length(), MAIOR_LEITURA)));
            }
        } catch (IOException e) {
            // Uma leitura que falhou não vale perder a olhada.
            lido.put("erro", e.toString());
        }
        return lido;
    }

    /** O que cada parte recebeu e, na última linha, os nomes das coisas à vista. */
    private static String partes(String resposta) {
        StringBuilder partes = new StringBuilder();
        StringJoiner aVista = new StringJoiner(" ");
        int escondida = Integer.MAX_VALUE;
        for (String linha : resposta.split("\n")) {
            Matcher coisa = COISA.matcher(linha);
            if (!coisa.matches()) {
                if (PARTE.matcher(linha.trim()).matches()) partes.append(linha.trim()).append('\n');
                continue;
            }
            int margem = coisa.group(1).length();
            // O que está dentro de uma coisa escondida também não aparece.
            if (margem > escondida) continue;
            escondida = coisa.group(2).equals("V") ? Integer.MAX_VALUE : margem;
            if (escondida == Integer.MAX_VALUE && coisa.group(3) != null) aVista.add(coisa.group(3));
        }
        return partes.append(aVista).toString();
    }

    /** De que coisas a tela é feita, os nomes das classes. */
    private static String feita(String resposta) {
        TreeSet<String> classes = new TreeSet<>();
        for (Matcher classe = CLASSE.matcher(resposta); classe.find();) classes.add(classe.group(1));
        return String.join(" ", classes);
    }

    /** O que está escrito na tela, uma linha para cada coisa: "x,y,x,y", o nome dela e o que diz, separados por um tab. Sem conseguir ler, o porquê. */
    private static String escrito(String resposta) throws IOException {
        int comeco = resposta.indexOf("<?xml");
        if (comeco < 0) return resposta;
        StringJoiner linhas = new StringJoiner("\n");
        try {
            NodeList coisas = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(new InputSource(new StringReader(resposta.substring(comeco)))).getElementsByTagName("node");
            for (int i = 0; i < coisas.getLength(); i++) {
                Element coisa = (Element) coisas.item(i);
                String onde = coisa.getAttribute("bounds").replace("][", ",").replaceAll("[\\[\\]]", "");
                Stream.of("text", "content-desc").map(campo -> coisa.getAttribute(campo).trim().replaceAll("\\s+", " ")).filter(dizeres -> !dizeres.isEmpty()).distinct()
                        .forEach(dizeres -> linhas.add(onde + "\t" + coisa.getAttribute("resource-id").replaceFirst(".*/", "") + "\t" + dizeres));
            }
        } catch (ParserConfigurationException | SAXException e) {
            throw new IOException(e);
        }
        return linhas.toString();
    }
}
