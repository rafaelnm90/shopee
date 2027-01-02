package quero.ver.ajudante.tv;

import static java.util.Map.entry;

import java.io.EOFException;
import java.io.IOException;
import java.net.Socket;
import java.net.SocketException;
import java.net.SocketTimeoutException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * A TV da LG (webOS). Conta se está ligada, o aplicativo da frente e se ele está tocando ou em pausa, mas não o que toca: isso, só
 * numa foto da tela dela. Na primeira vez, ela pergunta na tela se aceita este celular e, com o sim, dá a ele uma chave, que fica na
 * ficha dela.
 *
 * O protocolo é o das bibliotecas aiowebostv (https://pypi.org/project/aiowebostv/) e, no pedido da foto, bscpylgtv
 * (https://pypi.org/project/bscpylgtv/).
 */
final class Lg extends Tv {
    /** As mais novas só atendem na porta cifrada, e as mais antigas, só na outra. */
    static final int CIFRADA = 3001;
    static final int SIMPLES = 3000;

    private static final String NA_FRENTE = "com.webos.applicationManager/getForegroundAppInfo";
    private static final String TOCANDO = "com.webos.media/getForegroundAppInfo";
    private static final String LIGADA = "com.webos.service.tvpower/power/getPowerState";
    private static final String APLICATIVOS = "com.webos.applicationManager/listLaunchPoints";
    private static final String FOTO = "tv/executeOneShot";
    private static final String DESLIGAR = "system/turnOff";
    private static final String TOCAR = "media.controls/play";
    private static final Map<Tecla, String> TECLAS = Map.of(Tecla.TOCAR, TOCAR, Tecla.PAUSAR, "media.controls/pause",
            Tecla.VOLTAR, "media.controls/rewind", Tecla.ADIANTAR, "media.controls/fastForward");
    /** O controle remoto inteiro dela, com o ponteiro, é outra conversa, no endereço que ela responde a isto. */
    private static final String DO_CONTROLE = "com.webos.service.networkinput/getPointerInputSocket";
    private static final String BOTAO = "type:button\nname:%s\n\n";
    private static final Map<Tecla, String> BOTOES = Map.ofEntries(entry(Tecla.CIMA, "UP"), entry(Tecla.BAIXO, "DOWN"), entry(Tecla.ESQUERDA, "LEFT"), entry(Tecla.DIREITA, "RIGHT"),
            entry(Tecla.OK, "ENTER"), entry(Tecla.SAIR, "BACK"), entry(Tecla.INICIO, "HOME"), entry(Tecla.MAIS, "VOLUMEUP"), entry(Tecla.MENOS, "VOLUMEDOWN"), entry(Tecla.MUDO, "MUTE"),
            entry(Tecla.TOCAR, "PLAY"), entry(Tecla.PAUSAR, "PAUSE"), entry(Tecla.VOLTAR, "REWIND"), entry(Tecla.ADIANTAR, "FASTFORWARD"));
    /** A segunda é a das mais antigas. */
    private static final List<String> EM_QUE_REDE = List.of("com.webos.service.connectionmanager/getStatus", "com.webos.service.connectionmanager/getstatus");
    /**
     * Para abrir algo nela, é o servidor que escreve os pedidos: cada streaming quer o endereço de um jeito, e é lá que se aprende qual.
     * Daqui só saem estes, os que abrem e fecham um aplicativo e os que contam como ele e a TV são.
     */
    private static final List<String> PARA_ABRIR = List.of("system.launcher/launch", "system.launcher/open", "system.launcher/close", "system.launcher/getAppState",
            "com.webos.applicationManager/launch", "com.webos.applicationManager/listApps", "com.webos.applicationManager/getAppInfo", APLICATIVOS, NA_FRENTE,
            "com.webos.service.update/getCurrentSWInformation", "system/getSystemInfo", TOCAR);

    private static final int ESPERA_DA_TV = 10_000;
    /** A que se desliga quase nunca chega a responder. */
    private static final int ESPERA_DO_DESLIGAR = 2000;
    /** A pergunta fica dois minutos na tela da TV. */
    private static final int ESPERA_DO_SIM = 130_000;
    private static final int MAIS_RECADOS = 20;
    /** Em segundos: o mais que se espera entre um pedido do servidor e o seguinte. */
    private static final int MAIOR_PAUSA = 15;

    /**
     * O que o celular pede para ver. A LG não diz qual permissão cada pergunta usa, e a lista é a da biblioteca; daqui só saem
     * os pedidos lá de cima.
     */
    private static final List<String> PERMISSOES = List.of("LAUNCH", "LAUNCH_WEBAPP", "APP_TO_APP", "CLOSE", "TEST_OPEN", "TEST_PROTECTED", "CONTROL_AUDIO", "CONTROL_DISPLAY",
            "CONTROL_INPUT_JOYSTICK", "CONTROL_INPUT_MEDIA_RECORDING", "CONTROL_INPUT_MEDIA_PLAYBACK", "CONTROL_INPUT_TV", "CONTROL_POWER", "CONTROL_TV_SCREEN", "READ_APP_STATUS",
            "READ_CURRENT_CHANNEL", "READ_INPUT_DEVICE_LIST", "READ_NETWORK_STATE", "READ_RUNNING_APPS", "READ_TV_CHANNEL_LIST", "WRITE_NOTIFICATION_TOAST", "READ_POWER_STATE",
            "READ_COUNTRY_INFO", "CONTROL_INPUT_TEXT", "CONTROL_MOUSE_AND_KEYBOARD", "READ_INSTALLED_APPS", "READ_SETTINGS");
    private static final List<String> PERMISSOES_ASSINADAS = List.of("TEST_SECURE", "CONTROL_INPUT_TEXT", "CONTROL_MOUSE_AND_KEYBOARD", "READ_INSTALLED_APPS", "READ_LGE_SDX",
            "READ_NOTIFICATIONS", "SEARCH", "WRITE_SETTINGS", "WRITE_NOTIFICATION_ALERT", "CONTROL_POWER", "READ_CURRENT_CHANNEL", "READ_RUNNING_APPS", "READ_UPDATE_INFO",
            "UPDATE_FROM_REMOTE_APP", "READ_LGE_TV_INPUT_EVENTS", "READ_TV_CURRENT_TIME");
    /** A apresentação que a própria LG assinou para o kit aberto dela, igual em todo programa que o usa: as TVs mais antigas a pedem, e as mais novas a recusam. */
    private static final String ASSINATURA = Base64.getEncoder().encodeToString("{\"algorithm\":\"RSA-SHA256\",\"keyId\":\"test-signing-cert\",\"signatureVersion\":1}".getBytes(StandardCharsets.UTF_8))
            + ".hrVRgjCwXVvE2OOSpDZ58hR+59aFNwYDyjQgKk3auukd7pcegmE2CzPCa0bJ0ZsRAcKkCTJrWo5iDzNhMBWRyaMOv5zWSrthlf7G128qvIlpMT0YNY+n/FaOHE73uLrS/g7swl3/qH/BGFG2Hu4RlL48eb3lLKqTt2xKHdCs6Cd4RMfJ"
            + "PYnzgvI4BNrFUKsjkcu+WD4OO2A27Pq1n50cMchmcaXadJhGrOqH5YmHdOCj5NSHzJYrsW0HPlpuAx/ECMeIZYDh6RMqaFM2DXzdKX9NmmyqzJ3o/0lkk/N97gfVRLW5hA29yeAwaCViZNCP8iC9aO0q9fQojoa7NQnAtw==";

    private int pedidos;

    Lg(Rede rede, Identidade identidade, JSONObject ficha) {
        super(rede, identidade, ficha);
    }

    /** O nome e o número dela, que ela diz a quem perguntar. */
    static String[] nomeEId(Rede rede, Identidade identidade, String endereco) throws IOException, JSONException {
        Lg tv = new Lg(rede, identidade, new JSONObject().put("endereco", endereco));
        try (Conversa conversa = tv.conversar()) {
            return new String[] {"TV LG", tv.apresentar(conversa).optString("deviceUUID")};
        }
    }

    private Conversa conversar() throws IOException {
        try {
            return new Conversa(identidade.ligar(rede, endereco, CIFRADA), "/");
        } catch (IOException e) {
            return new Conversa(ligacaoAberta(SIMPLES), "/");
        }
    }

    /** Ela só conversa com quem a cumprimenta, e responde com o número dela. */
    private JSONObject apresentar(Conversa conversa) throws IOException, JSONException {
        conversa.esperar(ESPERA_DA_TV);
        conversa.mandar(new JSONObject().put("id", "hello").put("type", "hello").put("payload", new JSONObject()));
        JSONObject ola = conversa.receber();
        if (!ola.optString("type").equals("hello")) throw new IOException("a TV respondeu outra coisa: " + ola.optString("type"));
        // As mais novas querem esta pergunta antes do pedido para entrar, e a resposta dela não importa.
        conversa.mandar(new JSONObject().put("id", "sistema").put("type", "request").put("uri", "ssap://system/getSystemInfo").put("payload", new JSONObject()));
        conversa.receber();
        return ola.getJSONObject("payload");
    }

    /** Pede para entrar, com a chave que ela deu ou, com alguém na frente dela, sem chave nenhuma. Devolve false para quem ouviu um não. */
    private boolean entrar(Conversa conversa, Pessoa pessoa) throws IOException, JSONException {
        // Antes do pedido: ele faria a pergunta aparecer na tela de outra pessoa.
        conferirQuemE(apresentar(conversa).optString("deviceUUID"));
        String chave = pessoa == null ? ficha.optString("chave") : "";
        JSONObject resposta = pedirParaEntrar(conversa, chave, true);
        if (resposta.optString("type").equals("error")) resposta = pedirParaEntrar(conversa, chave, false);
        if (resposta.optString("type").equals("response")) {
            // Ela pergunta na tela: sem ninguém para responder, é que não conhece mais este celular.
            if (pessoa == null) throw new NaoConhece(null);
            pessoa.olharParaATv("Ela está perguntando se aceita este celular. Responda que sim com o controle da TV.");
            conversa.esperar(ESPERA_DO_SIM);
            try {
                resposta = conversa.receber();
            } catch (SocketTimeoutException e) {
                return false;
            }
            conversa.esperar(ESPERA_DA_TV);
        }
        if (!resposta.optString("type").equals("registered")) {
            if (pessoa != null) return false;
            throw new IOException("a TV recusou: " + resposta.optString("error"));
        }
        String nova = resposta.optJSONObject("payload") == null ? "" : resposta.getJSONObject("payload").optString("client-key");
        if (!nova.isEmpty()) ficha.put("chave", nova);
        return true;
    }

    private static JSONObject pedirParaEntrar(Conversa conversa, String chave, boolean assinado) throws IOException, JSONException {
        JSONObject quem = new JSONObject().put("appVersion", "1.1").put("manifestVersion", 1);
        JSONArray permissoes = new JSONArray(PERMISSOES);
        if (assinado) {
            quem.put("signatures", new JSONArray().put(new JSONObject().put("signature", ASSINATURA).put("signatureVersion", 1)));
            quem.put("signed", new JSONObject().put("appId", "com.lge.test").put("created", "20140509")
                    .put("localizedAppNames", new JSONObject().put("", "LG Remote App").put("ko-KR", "리모컨 앱").put("zxx-XX", "ЛГ Rэмotэ AПП"))
                    .put("localizedVendorNames", new JSONObject().put("", "LG Electronics"))
                    .put("permissions", new JSONArray(PERMISSOES_ASSINADAS)).put("serial", "2f930e2d2cfe083771f68e4fe7bb07").put("vendorId", "com.lge"));
        } else {
            for (String permissao : PERMISSOES_ASSINADAS) if (!PERMISSOES.contains(permissao)) permissoes.put(permissao);
        }
        quem.put("permissions", permissoes);
        JSONObject pedido = new JSONObject().put("forcePairing", false).put("pairingType", "PROMPT").put("manifest", quem);
        if (!chave.isEmpty()) pedido.put("client-key", chave);
        conversa.mandar(new JSONObject().put("type", "register").put("id", "register_0").put("payload", pedido));
        return conversa.receber();
    }

    private JSONObject pedir(Conversa conversa, String oQue) throws IOException, JSONException {
        return pedir(conversa, oQue, new JSONObject());
    }

    /** A resposta dela a um pedido, como veio. */
    private JSONObject pedir(Conversa conversa, String oQue, JSONObject dados) throws IOException, JSONException {
        int id = mandarOPedido(conversa, oQue, dados);
        for (int i = 0; i < MAIS_RECADOS; i++) {
            JSONObject veio = conversa.receber();
            if (veio.optInt("id") == id) return veio;
        }
        throw new IOException("sem resposta para " + oQue);
    }

    /** Manda um pedido a ela e devolve o número dele, com que a resposta vem. */
    private int mandarOPedido(Conversa conversa, String oQue, JSONObject dados) throws IOException, JSONException {
        int id = ++pedidos;
        conversa.mandar(new JSONObject().put("id", id).put("type", "request").put("uri", "ssap://" + oQue).put("payload", dados));
        return id;
    }

    /** O que ela responde a uma pergunta. Null é a que esta TV não sabe responder. */
    private JSONObject perguntar(Conversa conversa, String qual) throws IOException, JSONException {
        JSONObject veio = pedir(conversa, qual);
        JSONObject resposta = veio.optJSONObject("payload");
        return veio.optString("type").equals("error") || resposta == null || !resposta.optBoolean("returnValue", true) ? null : resposta;
    }

    @Override public boolean ligar(Pessoa pessoa) throws IOException, InterruptedException {
        try (Conversa conversa = conversar()) {
            if (!entrar(conversa, pessoa)) return false;
            aprenderNomes(conversa);
            return true;
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    @Override public Map<String, Object> olhar(JSONObject leituras) throws IOException {
        Map<String, Object> vista = new LinkedHashMap<>();
        try (Conversa conversa = conversar()) {
            entrar(conversa, null);
            JSONObject naFrente = perguntar(conversa, NA_FRENTE);
            JSONObject forca = perguntar(conversa, LIGADA);
            JSONObject tocando = perguntar(conversa, TOCANDO);
            String app = naFrente == null ? "" : naFrente.optString("appId");
            vista.put("ligada", ligada(forca, app));
            vista.put("app", app);
            vista.put("cru", new JSONObject().put("frente", naFrente).put("forca", forca).put("tocando", tocando).toString());
            if (!app.isEmpty()) {
                JSONObject nomes = ficha.optJSONObject("aplicativos");
                if (nomes == null || !nomes.has(app)) nomes = aprenderNomes(conversa);
                vista.put("nome", nomes.optString(app));
                contarSeToca(tocando, app, vista);
            }
            aprenderWifi(() -> wifiDela(conversa, vista));
            return vista;
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    /** O da que não o diz, ou que está no cabo, é vazio, e o que ela respondeu vai na `vista`: é por ele que se descobre como perguntar. */
    private String wifiDela(Conversa conversa, Map<String, Object> vista) throws IOException, JSONException {
        JSONArray disse = new JSONArray();
        for (String qual : EM_QUE_REDE) {
            JSONObject veio = pedir(conversa, qual);
            JSONObject wifi = veio.optJSONObject("payload") == null ? null : veio.getJSONObject("payload").optJSONObject("wifi");
            if (wifi != null && wifi.optString("state").equals("connected") && !wifi.optString("ssid").isEmpty()) return wifi.getString("ssid");
            disse.put(veio);
        }
        vista.put("rede", disse.toString());
        return "";
    }

    /**
     * Faz os `pedidos` do servidor, {uri, payload, so, espera}, um depois do outro, com a `espera` em segundos depois de cada um. Devolve
     * as respostas, uma por linha. Da que é uma lista de aplicativos, comprida demais, com o `so` fica só o que é dele.
     */
    @Override public String abrir(JSONObject pedido) throws IOException {
        JSONArray todos = pedido.optJSONArray("pedidos");
        if (todos == null) return null;
        StringBuilder disse = new StringBuilder();
        try (Conversa conversa = conversar()) {
            entrar(conversa, null);
            for (int i = 0; i < todos.length(); i++) {
                JSONObject este = todos.getJSONObject(i);
                String qual = este.optString("uri");
                if (!PARA_ABRIR.contains(qual)) throw new IOException("este pedido não é de abrir: " + qual);
                JSONObject dados = este.optJSONObject("payload");
                JSONObject veio = pedir(conversa, qual, dados == null ? new JSONObject() : dados);
                disse.append(qual).append(": ").append(soDele(veio, este.optString("so"))).append('\n');
                esperar(1000L * Math.min(este.optInt("espera"), MAIOR_PAUSA));
            }
        } catch (JSONException e) {
            throw new IOException(e);
        }
        return disse.toString();
    }

    private static String soDele(JSONObject veio, String app) throws JSONException {
        JSONObject resposta = veio.optJSONObject("payload");
        if (app.isEmpty() || resposta == null) return veio.toString();
        JSONArray dele = new JSONArray();
        for (Iterator<String> campos = resposta.keys(); campos.hasNext(); ) {
            JSONArray lista = resposta.optJSONArray(campos.next());
            for (int i = 0; lista != null && i < lista.length(); i++) if (lista.optJSONObject(i) != null && lista.getJSONObject(i).optString("id").equals(app)) dele.put(lista.getJSONObject(i));
        }
        return dele.toString();
    }

    @Override public void apertar(Tecla tecla, int vezes) throws IOException {
        try (Conversa conversa = conversar()) {
            entrar(conversa, null);
            for (int vez = 0; vez < vezes; vez++) mandar(conversa, TECLAS.get(tecla));
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    @Override Remoto remoto() throws IOException {
        Conversa conversa = conversar();
        try {
            entrar(conversa, null);
            JSONObject onde = perguntar(conversa, DO_CONTROLE);
            if (onde == null) throw new IOException("a TV não tem controle pela rede");
            return new Controle(conversa, outraConversa(URI.create(onde.getString("socketPath"))));
        } catch (JSONException | IllegalArgumentException e) {
            conversa.close();
            throw new IOException(e);
        } catch (IOException e) {
            conversa.close();
            throw e;
        }
    }

    /** As duas conversas do controle dela: a das teclas só dura enquanto dura a outra, que também é por onde ela se liga e desliga. */
    private final class Controle extends Remoto {
        private final Conversa principal;
        private final Conversa dasTeclas;

        Controle(Conversa principal, Conversa dasTeclas) throws IOException {
            this.principal = principal;
            this.dasTeclas = dasTeclas;
            for (Conversa qual : new Conversa[] {principal, dasTeclas}) {
                qual.esperar(0);
                ouvir(qual::ouvir);
            }
        }

        @Override void apertar(List<Tecla> teclas) throws IOException {
            for (int i = 0; i < teclas.size(); i++) {
                if (i > 0) esperar(ENTRE_TOQUES);
                Tecla tecla = teclas.get(i);
                if (BOTOES.containsKey(tecla)) dasTeclas.mandar(String.format(BOTAO, BOTOES.get(tecla)));
                else if (tecla == Tecla.LIGAR) desligarOuLigar();
            }
        }

        private void desligarOuLigar() throws IOException {
            try {
                mandarOPedido(principal, DESLIGAR, new JSONObject());
            } catch (JSONException e) {
                throw new IOException(e);
            }
        }

        @Override public void close() throws IOException {
            dasTeclas.close();
            principal.close();
        }
    }

    @Override public String desligar() throws IOException {
        try (Conversa conversa = conversar()) {
            entrar(conversa, null);
            JSONObject naFrente = perguntar(conversa, NA_FRENTE);
            if (!ligada(perguntar(conversa, LIGADA), naFrente == null ? "" : naFrente.optString("appId"))) return JA_DESLIGADA;
            conversa.esperar(ESPERA_DO_DESLIGAR);
            try {
                return mandar(conversa, DESLIGAR);
            } catch (EOFException | SocketException | SocketTimeoutException e) {
                return e.toString();
            }
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    /** Um pedido que ela tem de atender, e a resposta. */
    private String mandar(Conversa conversa, String oQue) throws IOException, JSONException {
        JSONObject veio = pedir(conversa, oQue);
        if (veio.optString("type").equals("error")) throw new IOException(veio.toString());
        return veio.toString();
    }

    /** Ela guarda a foto numa página dela mesma e diz o endereço. */
    @Override public byte[] foto() throws IOException {
        try (Conversa conversa = conversar()) {
            entrar(conversa, null);
            JSONObject veio = pedir(conversa, FOTO);
            String onde = veio.optJSONObject("payload") == null ? "" : veio.getJSONObject("payload").optString("imageUri");
            if (onde.isEmpty()) throw new IOException(veio.toString());
            byte[] foto = paginaDela(URI.create(onde));
            if (foto == null) throw new IOException("a TV não tem a foto que disse ter: " + onde);
            return foto;
        } catch (JSONException | IllegalArgumentException e) {
            throw new IOException(e);
        }
    }

    private byte[] paginaDela(URI qual) throws IOException {
        return peloEndereco(qual, Tv::pagina);
    }

    private Conversa outraConversa(URI qual) throws IOException {
        return peloEndereco(qual, Conversa::new);
    }

    /** O que se faz com quem atendeu num endereço que ela deu. */
    private interface Atendeu<T> {
        T em(Socket ligacao, String caminho) throws IOException;
    }

    /** Do endereço que ela dá, só valem a porta e o caminho: em que lugar da rede ela está, o celular já sabe. */
    private <T> T peloEndereco(URI qual, Atendeu<T> atendeu) throws IOException {
        String caminho = qual.getRawPath() + (qual.getRawQuery() == null ? "" : "?" + qual.getRawQuery());
        boolean cifrada = List.of("https", "wss").contains(qual.getScheme());
        int porta = qual.getPort() > 0 ? qual.getPort() : cifrada ? CIFRADA : SIMPLES;
        try {
            return atendeu.em(cifrada ? identidade.ligar(rede, endereco, porta) : ligacaoAberta(porta), caminho);
        } catch (IOException e) {
            // A que só atende numa das portas pode dar o endereço da outra.
            return atendeu.em(cifrada ? ligacaoAberta(SIMPLES) : identidade.ligar(rede, endereco, CIFRADA), caminho);
        }
    }

    /**
     * Se ela está ligada, pelo que respondeu disso e pelo `app` que está na frente: as mais antigas não respondem, e a desligada não tem
     * nenhum. "Active" também é o estado de quem já começou a se desligar, e aí o andamento diz para onde vai.
     */
    private static boolean ligada(JSONObject forca, String app) {
        if (forca == null) return !app.isEmpty();
        String andamento = forca.optString("processing").toLowerCase(Locale.ROOT);
        return !List.of("", "Power Off", "Suspend", "Active Standby").contains(forca.optString("state"))
                && !andamento.contains("power off") && !andamento.contains("active standby") && !andamento.contains("suspend");
    }

    /** O que ela diz do vídeo do aplicativo da frente, nas que dizem: "playing", "paused" ou "unloaded", quando não há nenhum. */
    private static void contarSeToca(JSONObject tocando, String app, Map<String, Object> vista) {
        JSONArray videos = tocando == null ? null : tocando.optJSONArray("foregroundAppInfo");
        for (int i = 0; videos != null && i < videos.length(); i++) {
            JSONObject video = videos.optJSONObject(i);
            if (video == null || !video.optString("appId", app).equals(app)) continue;
            String como = video.optString("playState");
            if (como.equals("playing") || como.equals("paused")) vista.put("tocando", como.equals("playing"));
        }
    }

    /** Guarda na ficha o nome de cada aplicativo da TV, que no resto da conversa só aparece pelo código. */
    private JSONObject aprenderNomes(Conversa conversa) throws IOException, JSONException {
        JSONObject nomes = new JSONObject();
        JSONObject resposta = perguntar(conversa, APLICATIVOS);
        JSONArray todos = resposta == null ? null : resposta.optJSONArray("launchPoints");
        for (int i = 0; todos != null && i < todos.length(); i++) {
            JSONObject app = todos.optJSONObject(i);
            if (app != null) nomes.put(app.optString("id"), app.optString("title"));
        }
        ficha.put("aplicativos", nomes);
        return nomes;
    }
}
