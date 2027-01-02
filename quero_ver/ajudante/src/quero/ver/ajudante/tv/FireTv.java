package quero.ver.ajudante.tv;

import java.io.IOException;
import java.net.ConnectException;
import java.net.Socket;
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
    /** O da que não disse o dela. */
    static final String NOME = "Fire TV";
    /**
     * A porta do DIAL, por onde um celular abre um aplicativo na TV. O Fire TV atende nela também dormindo e com a depuração desligada, e
     * só ele tem ali o aplicativo que recebe o controle do celular. Perguntar se a TV o tem não abre nada nela
     * (https://developer.amazon.com/docs/fire-tv/dial-integration.html e https://pypi.org/project/pyfiretvremote/).
     */
    static final int DIAL = 8009;
    private static final String DO_CONTROLE = "/apps/FireTVRemote";

    private static final String QUEM_E = "getprop ro.serialno; settings get global device_name";

    /** As telas de aplicativo que abrem um endereço, "pacote/tela", cada uma numa linha, no meio de outras. */
    private static final String QUEM_ABRE = "cmd package query-activities --brief -a android.intent.action.VIEW -d '%s'";
    private static final Pattern TELA = Pattern.compile("^ *([\\w.]+/[\\w.$]+)$", Pattern.MULTILINE);
    /** Este não é de streaming nenhum: quem o abre é navegador, que abre qualquer um. */
    private static final String DE_NINGUEM = "https://quero-ver.invalid/";
    private static final String ABRIR = "am start -a android.intent.action.VIEW -d '%s' -n '%s'";
    private static final String ACORDAR = "input keyevent KEYCODE_WAKEUP";
    private static final String DORMIR = "input keyevent KEYCODE_SLEEP";
    /** Esta tanto liga quanto desliga: só vai à que não atendeu à de acordar ou à de dormir. */
    private static final String LIGAR = "input keyevent KEYCODE_POWER";
    /** É com esta que o Fire TV Stick acende a TV em que está encaixado e a passa para ele. */
    private static final String INICIO = "input keyevent KEYCODE_HOME";
    /** O que há nos ajustes do HDMI-CEC dela: é por eles que se descobre por que a TV continuou acesa. */
    private static final String AJUSTES_DO_CEC = "cmd settings list global | grep -i -E 'hdmi|cec'";
    /**
     * Por onde sai o som do que ela toca: pelo alto-falante, na TV que já vem com o Fire TV dentro, e pelo cabo, no aparelho encaixado em
     * outra TV, que é quem tem o volume.
     */
    private static final String POR_ONDE_SAI_O_SOM = "dumpsys audio | grep -A 15 -F -e '- STREAM_MUSIC:' | grep -m1 'Devices: '";
    private static final Pattern PELO_CABO = Pattern.compile("\\bhdmi\\b");
    /**
     * O que a TV do outro lado do cabo disse de si, nos três lugares em que um Android pode ter guardado: no que manda na imagem, no da
     * tela e no do HDMI-CEC. Cada versão tem uns, e nenhuma tem todos.
     */
    private static final String EM_QUAL_TV = "dumpsys SurfaceFlinger | grep -m3 -i -E 'pnpId|displayName'; echo '#'; dumpsys display | grep -m1 -o -E 'DeviceProductInfo\\{[^}]*\\}'; echo '#'; "
            + "dumpsys hdmi_control | grep -i -E 'vendor|display_name|osd' | head -12";
    /** Os endereços que um aplicativo diz que abre. */
    private static final String O_QUE_ABRE = "dumpsys package -f %s | grep -E '^ +(Scheme|Authority|Path): '";

    FireTv(Rede rede, Identidade identidade, JSONObject ficha) {
        super(rede, identidade, ficha);
    }

    /** Se quem atendeu nesta ligação, com a porta do DIAL, é um Fire TV. */
    static boolean ehUm(Socket ligacao) throws IOException {
        return tem(ligacao, DO_CONTROLE);
    }

    /**
     * O nome e o número dela, que ela só diz a quem já conhece: das outras, o número fica para quando a pessoa a ligar. O da que está com a
     * depuração desligada é null.
     */
    static String[] nomeEId(Rede rede, Identidade identidade, String endereco) throws IOException, JSONException {
        try {
            return new FireTv(rede, identidade, new JSONObject().put("endereco", endereco)).quemE();
        } catch (NaoConhece e) {
            return new String[] {NOME, ""};
        } catch (ConnectException e) {
            return new String[] {NOME, null};
        }
    }

    private String[] quemE() throws IOException {
        try (Adb adb = entrar(null)) {
            String[] linhas = (adb.rodar(QUEM_E) + "\n\n").split("\n", -1);
            String nome = linhas[1].trim();
            return new String[] {nome.isEmpty() || nome.equals("null") ? NOME : nome, linhas[0].trim()};
        }
    }

    @Override public boolean ligar(Pessoa pessoa) throws IOException, InterruptedException {
        try {
            if (!serAceito(pessoa)) return false;
            String[] nomeEId = quemE();
            ficha.put("nome", nomeEId[0]).put("id", nomeEId[1]);
            return true;
        } catch (ConnectException e) {
            throw new FaltaPreparar(e.toString());
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    @Override public Map<String, Object> olhar(JSONObject leituras) throws IOException {
        try (Adb adb = entrar(null)) {
            Map<String, Object> vista = mostrar(adb, leituras);
            aprenderWifi(adb, vista);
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

    @Override Remoto remoto() throws IOException {
        Adb adb = entrar(null);
        try {
            String porOnde = adb.rodar(POR_ONDE_SAI_O_SOM);
            return new Controle(adb, !porOnde.isEmpty() && !PELO_CABO.matcher(porOnde).find());
        } catch (IOException e) {
            adb.close();
            throw e;
        }
    }

    @Override public String emQualTv() throws IOException {
        try (Adb adb = entrar(null)) {
            return adb.rodar(EM_QUAL_TV);
        }
    }

    private static final class Controle extends Remoto {
        private final Adb adb;
        private final boolean temVolume;

        Controle(Adb adb, boolean temVolume) {
            this.adb = adb;
            this.temVolume = temVolume;
        }

        @Override boolean temVolume() {
            return temVolume;
        }

        @Override void apertar(List<Tecla> teclas) throws IOException {
            List<Tecla> juntas = new ArrayList<>(teclas);
            // Esta não se junta às outras: a que liga e desliga ao mesmo tempo só vai depois de se ver como ela está.
            int ligar = juntas.indexOf(Tecla.LIGAR);
            if (ligar < 0) {
                Android.apertar(adb, juntas);
                return;
            }
            if (ligar > 0) Android.apertar(adb, juntas.subList(0, ligar));
            if (DORMINDO.contains(forca(adb.rodar(QUE_FORCA)))) acordar(adb, true);
            else dormir(adb);
            if (ligar < juntas.size() - 1) apertar(juntas.subList(ligar + 1, juntas.size()));
        }

        @Override public void close() throws IOException {
            adb.close();
        }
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
        if (dormia && dorme(adb)) {
            adb.rodar(LIGAR);
            if (dorme(adb)) return false;
        }
        if (noToque) adb.rodar(INICIO);
        if (dormia) esperar(ACORDANDO);
        return true;
    }

    /** Se ela dorme, passado o tempo de atender à última tecla. */
    private static boolean dorme(Adb adb) throws IOException {
        esperar(ATENDER);
        return DORMINDO.contains(forca(adb.rodar(QUE_FORCA)));
    }

    @Override public String desligar() throws IOException {
        try (Adb adb = entrar(null)) {
            if (DORMINDO.contains(forca(adb.rodar(QUE_FORCA)))) return JA_DESLIGADA;
            return adb.rodar(AJUSTES_DO_CEC) + dormir(adb);
        }
    }

    /** Manda-a dormir e diz no que deu. */
    private static String dormir(Adb adb) {
        try {
            adb.rodar(DORMIR);
            for (int vez = 0; vez < CONFERIDAS; vez++) if (dorme(adb)) return "dormiu";
            adb.rodar(LIGAR);
            return "a tecla de dormir não valeu, e foi a de ligar";
        } catch (IOException e) {
            // Dormindo, ela pode sair da rede.
            return e.toString();
        }
    }

    private static List<String> quemAbre(Adb adb, String link) throws IOException {
        List<String> telas = new ArrayList<>();
        for (Matcher tela = TELA.matcher(adb.rodar(String.format(QUEM_ABRE, link))); tela.find();) telas.add(tela.group(1));
        return telas;
    }
}
