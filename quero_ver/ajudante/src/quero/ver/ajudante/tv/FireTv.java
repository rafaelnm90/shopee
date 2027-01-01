package quero.ver.ajudante.tv;

import java.io.IOException;
import java.net.ConnectException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * A Fire TV, da Amazon: um Android que só conta o que mostra a quem entra pela depuração. As que vêm com o sistema novo da Amazon, o
 * Vega, não são Android, e não respondem.
 */
final class FireTv extends Android {
    private static final String QUEM_E = "getprop ro.serialno; settings get global device_name";

    /**
     * O nome do Wi-Fi em todos os lugares em que o Android o escreve, um por linha: a Amazon o esconde em alguns. Das redes guardadas na
     * TV, só vale a de agora, que se acha pelo número dela.
     */
    private static final String EM_QUE_REDE = "w=$(dumpsys wifi | grep -E 'mWifiInfo SSID: |mNetworkInfo |ID: [0-9]+ SSID: '); n=$(echo \"$w\" | grep -m1 -oE 'Net ID: [0-9]+'); "
            + "(echo \"$w\" | grep -E 'mWifiInfo|mNetworkInfo'; [ \"$n\" ] && echo \"$w\" | grep -m1 \"${n#Net } SSID: \"; dumpsys netstats | grep -m1 'iface=wlan'; "
            + "dumpsys connectivity | grep -m1 'NetworkAgentInfo.*WIFI') 2>/dev/null | grep -oE '( SSID: | extra: |networkId=)(\"[^\"]*\"|[^\",][^,]*)'";
    /** O nome vem entre aspas. Sem elas, só vale o do primeiro lugar, que, na TV fora de um Wi-Fi, é um aviso entre < e >. */
    private static final List<Pattern> NOME_DO_WIFI = List.of(Pattern.compile("[:=] ?\"(.+)\"$", Pattern.MULTILINE), Pattern.compile("^ SSID: ([^<\"].*)$", Pattern.MULTILINE));

    /** As telas de aplicativo que abrem um endereço, "pacote/tela", cada uma numa linha, no meio de outras. */
    private static final String QUEM_ABRE = "cmd package query-activities --brief -a android.intent.action.VIEW -d '%s'";
    private static final Pattern TELA = Pattern.compile("^ *([\\w.]+/[\\w.$]+)$", Pattern.MULTILINE);
    /** Este não é de streaming nenhum: quem o abre é navegador, que abre qualquer um. */
    private static final String DE_NINGUEM = "https://quero-ver.invalid/";
    private static final String ABRIR = "am start -a android.intent.action.VIEW -d '%s' -n '%s'";
    private static final String ACORDAR = "input keyevent KEYCODE_WAKEUP";
    /** Esta também desliga: só vai à que não atendeu à de acordar. */
    private static final String LIGAR = "input keyevent KEYCODE_POWER";
    /** É com esta que o Fire TV Stick acende a TV em que está encaixado e a passa para ele. */
    private static final String INICIO = "input keyevent KEYCODE_HOME";
    /** Os endereços que um aplicativo diz que abre. */
    private static final String O_QUE_ABRE = "dumpsys package -f %s | grep -E '^ +(Scheme|Authority|Path): '";

    FireTv(Rede rede, Identidade identidade, JSONObject ficha) {
        super(rede, identidade, ficha);
    }

    /** O nome e o número dela, que ela só diz a quem já conhece: das outras, o número fica para quando a pessoa a ligar. */
    static String[] nomeEId(Rede rede, Identidade identidade, String endereco) throws IOException, JSONException {
        try {
            return new FireTv(rede, identidade, new JSONObject().put("endereco", endereco)).quemE();
        } catch (NaoConhece | ConnectException e) {
            return new String[] {"Fire TV", ""};
        }
    }

    private String[] quemE() throws IOException {
        try (Adb adb = entrar(null)) {
            String[] linhas = (adb.rodar(QUEM_E) + "\n\n").split("\n", -1);
            String nome = linhas[1].trim();
            return new String[] {nome.isEmpty() || nome.equals("null") ? "Fire TV" : nome, linhas[0].trim()};
        }
    }

    @Override public boolean ligar(Pessoa pessoa) throws IOException, InterruptedException {
        try {
            if (!serAceito(pessoa)) return false;
            String[] nomeEId = quemE();
            ficha.put("nome", nomeEId[0]).put("id", nomeEId[1]);
            return true;
        } catch (ConnectException e) {
            throw new FaltaPreparar("Com o controle do Fire TV:\n"
                    + "1. Abra Configurações e entre em Meu Fire TV. Nas TVs que já vêm com ele, é Dispositivo e software.\n"
                    + "2. Entre em Sobre e aperte 7 vezes o botão do meio em cima do nome dele, o primeiro da lista.\n"
                    + "3. Volte uma tela, entre em Opções para desenvolvimento e ligue a Depuração ADB.\n"
                    + "Se em Sobre está escrito Vega OS, essa opção não existe, e não consigo ver o que passa nela.");
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    @Override public Map<String, Object> olhar(JSONObject leituras) throws IOException {
        try (Adb adb = entrar(null)) {
            Map<String, Object> vista = mostrar(adb, leituras);
            aprenderWifi(() -> {
                String disse = adb.rodar(EM_QUE_REDE);
                String nome = nomeDoWifi(disse);
                // O que ela escreveu em cada lugar conta ao servidor onde o nome está escondido.
                if (nome.isEmpty()) vista.put("rede", disse.trim());
                return nome;
            });
            return vista;
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    @Override public void apertar(Tecla tecla, int vezes) throws IOException {
        try (Adb adb = entrar(null)) {
            teclar(adb, tecla, vezes);
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    /** O nome do Wi-Fi no que ela escreveu, do primeiro lugar em que não o escondeu, ou vazio. */
    private static String nomeDoWifi(String disse) {
        for (Pattern como : NOME_DO_WIFI) {
            for (Matcher nome = como.matcher(disse); nome.find();) if (!escondido(nome.group(1))) return nome.group(1);
        }
        return "";
    }

    /**
     * Quem abre é o aplicativo do streaming. Sem nenhum que abra este endereço, ela não faz nada, e a resposta diz quais os
     * `aplicativos` dele abrem: é assim que o servidor aprende o que mandar da próxima vez.
     */
    @Override public String abrir(JSONObject pedido) throws IOException {
        // Entre aspas simples, nada do que está no endereço vira comando.
        String endereco = pedido.optString("link").replace("'", "%27");
        JSONArray aplicativos = pedido.optJSONArray("aplicativos");
        try (Adb adb = entrar(null)) {
            if (!acordar(adb, pedido.optBoolean("acordar"))) return CONTINUA_DESLIGADA;
            List<String> telas = quemAbre(adb, endereco);
            telas.removeAll(quemAbre(adb, DE_NINGUEM));
            if (!telas.isEmpty()) return adb.rodar(String.format(ABRIR, endereco, telas.get(0)));
            StringBuilder resposta = new StringBuilder("nenhum aplicativo abre " + endereco + "\n");
            for (int i = 0; aplicativos != null && i < aplicativos.length(); i++) {
                String app = aplicativos.optString(i);
                if (app.matches("[\\w.]+")) resposta.append(app).append(":\n").append(adb.rodar(String.format(O_QUE_ABRE, app)));
            }
            return resposta.toString();
        }
    }

    /**
     * Tira a TV da tela de descanso, que fica por cima do que se abre, e, no toque da pessoa, também a liga. Devolve false se ela dorme e
     * vai continuar dormindo.
     */
    private static boolean acordar(Adb adb, boolean noToque) throws IOException {
        String como = forca(adb.rodar(QUE_FORCA));
        boolean dormia = DORMINDO.contains(como);
        if (dormia && !noToque) return false;
        if (!como.equals("Awake")) adb.rodar(ACORDAR);
        if (dormia && aindaDorme(adb)) {
            adb.rodar(LIGAR);
            if (aindaDorme(adb)) return false;
        }
        if (noToque) adb.rodar(INICIO);
        if (dormia) esperar(ACORDANDO);
        return true;
    }

    private static boolean aindaDorme(Adb adb) throws IOException {
        esperar(ATENDER);
        return DORMINDO.contains(forca(adb.rodar(QUE_FORCA)));
    }

    private static List<String> quemAbre(Adb adb, String link) throws IOException {
        List<String> telas = new ArrayList<>();
        for (Matcher tela = TELA.matcher(adb.rodar(String.format(QUEM_ABRE, link))); tela.find();) telas.add(tela.group(1));
        return telas;
    }
}
