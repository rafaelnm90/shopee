package quero.ver.ajudante.tv;

import static java.util.Map.entry;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * A TV da Samsung (Tizen, de 2016 em diante). Diz a quem perguntar se está ligada e, um aplicativo de cada vez, se ele está na
 * tela; não conta o que toca. Quais aplicativos ela tem, só conta ao celular que a pessoa aceitar, na tela dela, e nem todas
 * contam: sem essa lista, a pergunta é pelos streamings de código conhecido.
 *
 * O protocolo é o da biblioteca samsungtvws (https://pypi.org/project/samsungtvws/).
 */
final class Samsung extends Tv {
    static final int PORTA = 8001;
    private static final int CIFRADA = 8002;

    /** Netflix (dois códigos), YouTube, Prime Video (dois), Disney+, Apple TV e Rakuten TV. O nome de cada um, é ela que diz. */
    private static final List<String> CONHECIDOS = List.of("3201907018807", "11101200001", "111299001912", "3201910019365", "3201512006785", "3201901017640", "3201807016597", "3201511006428");
    /** O tipo que ela dá aos aplicativos que a pessoa instala; os outros são partes dela. */
    private static final int INSTALADO = 2;

    private static final String CANAL = "/api/v2/channels/samsung.remote.control?name=" + Base64.getUrlEncoder().withoutPadding().encodeToString("Quero Ver".getBytes(StandardCharsets.UTF_8));
    /** A pergunta fica meio minuto na tela da TV. */
    private static final int ESPERA_DO_SIM = 45_000;
    private static final int ESPERA_DA_LISTA = 8000;
    /** Esta também liga. Na TV que vira um quadro na parede, um toque só a põe nele, e ela se desliga com a tecla segurada este tanto. */
    private static final String LIGAR = "KEY_POWER";
    private static final int SEGURAR = 3000;
    private static final Map<Tecla, String> TECLAS = Map.ofEntries(entry(Tecla.TOCAR, "KEY_PLAY"), entry(Tecla.PAUSAR, "KEY_PAUSE"), entry(Tecla.VOLTAR, "KEY_REWIND"),
            entry(Tecla.ADIANTAR, "KEY_FF"), entry(Tecla.CIMA, "KEY_UP"), entry(Tecla.BAIXO, "KEY_DOWN"), entry(Tecla.ESQUERDA, "KEY_LEFT"), entry(Tecla.DIREITA, "KEY_RIGHT"),
            entry(Tecla.OK, "KEY_ENTER"), entry(Tecla.SAIR, "KEY_RETURN"), entry(Tecla.INICIO, "KEY_HOME"), entry(Tecla.MAIS, "KEY_VOLUP"), entry(Tecla.MENOS, "KEY_VOLDOWN"),
            entry(Tecla.MUDO, "KEY_MUTE"));
    /** Quanto a conversa continua depois de uma tecla: fechada na mesma hora, ela leva a tecla junto. */
    private static final int ESPERA_DA_TECLA = 1000;
    private static final int MAIS_RECADOS = 20;
    private static final int AO_MESMO_TEMPO = 8;

    Samsung(Rede rede, Identidade identidade, JSONObject ficha) {
        super(rede, identidade, ficha);
    }

    /** O nome e o número dela, que ela diz a quem perguntar. */
    static String[] nomeEId(Rede rede, Identidade identidade, String endereco) throws IOException, JSONException {
        JSONObject quem = new Samsung(rede, identidade, new JSONObject().put("endereco", endereco)).aparelho();
        return new String[] {quem.optString("name", "TV Samsung").replaceFirst("^\\[TV\\]\\s*", ""), numero(quem)};
    }

    private static String numero(JSONObject aparelho) {
        return aparelho.optString("duid", aparelho.optString("id"));
    }

    private JSONObject aparelho() throws IOException, JSONException {
        JSONObject resposta = ler("");
        JSONObject aparelho = resposta == null ? null : resposta.optJSONObject("device");
        if (aparelho == null) throw new IOException("não é uma TV da Samsung");
        return aparelho;
    }

    /** Uma página dela, em JSON. Null é a que ela não tem, como a de um aplicativo que não está instalado. */
    private JSONObject ler(String caminho) throws IOException, JSONException {
        byte[] pagina = pagina(ligacaoAberta(PORTA), "/api/v2/" + caminho);
        return pagina == null ? null : new JSONObject(new String(pagina, StandardCharsets.UTF_8));
    }

    /**
     * Pede a ela que aceite este celular e, com o sim, a lista dos aplicativos, que vai para a ficha. Sem o sim, ou na TV que
     * não dá a lista, ela serve do mesmo jeito, só que para menos streamings.
     */
    @Override public boolean ligar(Pessoa pessoa) throws IOException {
        pessoa.olharParaATv("Se ela perguntar sobre o Quero Ver, permita com o controle da TV. Se não aparecer nada em um minuto, sigo sem isso.");
        try (Conversa conversa = conversar()) {
            conversa.esperar(ESPERA_DO_SIM);
            JSONObject veio = esperar(conversa, "ms.channel.connect");
            JSONObject dados = veio == null ? null : veio.optJSONObject("data");
            if (dados == null) return true;
            if (!dados.optString("token").isEmpty()) ficha.put("chave", dados.optString("token"));
            conversa.esperar(ESPERA_DA_LISTA);
            conversa.mandar(new JSONObject().put("method", "ms.channel.emit").put("params", new JSONObject().put("event", "ed.installedApp.get").put("to", "host")));
            veio = esperar(conversa, "ed.installedApp.get");
            JSONArray todos = veio == null || veio.optJSONObject("data") == null ? null : veio.getJSONObject("data").optJSONArray("data");
            JSONArray aplicativos = new JSONArray();
            for (int i = 0; todos != null && i < todos.length(); i++) {
                JSONObject app = todos.optJSONObject(i);
                if (app != null && app.optInt("app_type") == INSTALADO && !app.optString("appId").isEmpty()) aplicativos.put(app.optString("appId"));
            }
            if (aplicativos.length() > 0) ficha.put("aplicativos", aplicativos);
        } catch (IOException | JSONException e) {
            // Não quis conversar, ou não respondeu a tempo: vale a lista dos conhecidos.
        }
        return true;
    }

    @Override public void apertar(Tecla tecla, int vezes) throws IOException {
        try {
            conferirQuemE(numero(aparelho()));
            try (Conversa conversa = conversar()) {
                entrar(conversa);
                for (int vez = 0; vez < vezes; vez++) {
                    teclar(conversa, "Click", TECLAS.get(tecla));
                    esperar(ENTRE_TOQUES);
                }
                esperar(ESPERA_DA_TECLA);
            }
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    @Override public String desligar() throws IOException {
        try {
            JSONObject quem = aparelho();
            conferirQuemE(numero(quem));
            if (!ligada(quem)) return JA_DESLIGADA;
            try (Conversa conversa = conversar()) {
                entrar(conversa);
                ligarOuDesligar(conversa, quem);
                esperar(ESPERA_DA_TECLA);
            }
            return MANDEI_DESLIGAR;
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    /** Desliga a que está ligada e liga a outra, com a mesma tecla. */
    private static void ligarOuDesligar(Conversa conversa, JSONObject quem) throws IOException, JSONException {
        if (ligada(quem) && quem.optString("FrameTVSupport").equals("true")) {
            teclar(conversa, "Press", LIGAR);
            esperar(SEGURAR);
            teclar(conversa, "Release", LIGAR);
        } else {
            teclar(conversa, "Click", LIGAR);
        }
    }

    @Override Remoto remoto() throws IOException {
        try {
            conferirQuemE(numero(aparelho()));
            Conversa conversa = conversar();
            try {
                entrar(conversa);
                conversa.esperar(0);
                return new Controle(conversa);
            } catch (IOException | JSONException e) {
                conversa.close();
                throw e;
            }
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    private final class Controle extends Remoto {
        private final Conversa conversa;

        Controle(Conversa conversa) {
            this.conversa = conversa;
            ouvir(conversa::ouvir);
        }

        @Override void apertar(List<Tecla> teclas) throws IOException {
            try {
                for (int i = 0; i < teclas.size(); i++) {
                    if (i > 0) esperar(ENTRE_TOQUES);
                    if (teclas.get(i) == Tecla.LIGAR) ligarOuDesligar(conversa, aparelho());
                    else if (TECLAS.containsKey(teclas.get(i))) teclar(conversa, "Click", TECLAS.get(teclas.get(i)));
                }
            } catch (JSONException e) {
                throw new IOException(e);
            }
        }

        /** A última tecla pode ser de agora mesmo, e iria embora com a conversa. */
        @Override public void close() throws IOException {
            try {
                if (!caiu()) esperar(ESPERA_DA_TECLA);
            } finally {
                conversa.close();
            }
        }
    }

    /** O começo de uma conversa em que vão teclas. A que esqueceu este celular pergunta na tela dela, e ninguém está olhando para lá. */
    private static void entrar(Conversa conversa) throws IOException, JSONException {
        conversa.esperar(ESPERA_DA_LISTA);
        if (esperar(conversa, "ms.channel.connect") == null) throw new NaoConhece(null);
    }

    /** O `como` é "Click", um toque, ou "Press" e "Release", o começo e o fim de um. */
    private static void teclar(Conversa conversa, String como, String tecla) throws IOException, JSONException {
        JSONObject toque = new JSONObject().put("Cmd", como).put("DataOfCmd", tecla).put("Option", "false").put("TypeOfRemote", "SendRemoteKey");
        conversa.mandar(new JSONObject().put("method", "ms.remote.control").put("params", toque));
    }

    /** As de 2018 em diante só conversam na porta cifrada, e as mais antigas, só na outra. */
    private Conversa conversar() throws IOException {
        String chave = ficha.optString("chave");
        try {
            return new Conversa(identidade.ligar(rede, endereco, CIFRADA), CANAL + (chave.isEmpty() ? "" : "&token=" + chave));
        } catch (IOException e) {
            return new Conversa(ligacaoAberta(PORTA), CANAL);
        }
    }

    /** O recado deste assunto, no meio dos outros que ela manda. Null é o não da pessoa. */
    private static JSONObject esperar(Conversa conversa, String assunto) throws IOException, JSONException {
        for (int i = 0; i < MAIS_RECADOS; i++) {
            JSONObject veio = conversa.receber();
            String qual = veio.optString("event");
            if (qual.equals(assunto)) return veio;
            if (qual.equals("ms.channel.unauthorized") || qual.equals("ms.channel.timeOut") || qual.equals("ms.error")) return null;
        }
        return null;
    }

    @Override public Map<String, Object> olhar(JSONObject leituras) throws IOException {
        Map<String, Object> vista = new LinkedHashMap<>();
        try {
            JSONObject quem = aparelho();
            conferirQuemE(numero(quem));
            boolean ligada = ligada(quem);
            JSONObject app = ligada ? naTela() : null;
            vista.put("ligada", ligada);
            vista.put("app", app == null ? "" : app.optString("id"));
            vista.put("nome", app == null ? "" : app.optString("name"));
            vista.put("cru", new JSONObject().put("forca", quem.optString("PowerState")).put("aplicativo", app).put("perguntados", aplicativos().size()).toString());
            return vista;
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    /** As mais antigas não dizem como estão, e só respondem ligadas. */
    private static boolean ligada(JSONObject aparelho) {
        return List.of("", "on").contains(aparelho.optString("PowerState"));
    }

    private List<String> aplicativos() {
        List<String> todos = new ArrayList<>();
        JSONArray dela = ficha.optJSONArray("aplicativos");
        for (int i = 0; dela != null && i < dela.length(); i++) todos.add(dela.optString(i));
        for (String conhecido : CONHECIDOS) if (!todos.contains(conhecido)) todos.add(conhecido);
        return todos;
    }

    /** O aplicativo que está na tela, {id, name, running, visible}. O da última olhada é o primeiro a ser perguntado, porque costuma ser ele de novo. */
    private JSONObject naTela() throws IOException, JSONException {
        String ultimo = ficha.optString("naTela");
        if (!ultimo.isEmpty()) {
            JSONObject app = ler("applications/" + ultimo);
            if (app != null && app.optBoolean("visible")) return app;
        }
        ExecutorService turma = Executors.newFixedThreadPool(AO_MESMO_TEMPO);
        try {
            List<Future<JSONObject>> respostas = new ArrayList<>();
            for (String id : aplicativos()) respostas.add(turma.submit(() -> ler("applications/" + id)));
            for (Future<JSONObject> resposta : respostas) {
                JSONObject app = resposta.get();
                if (app == null || !app.optBoolean("visible")) continue;
                ficha.put("naTela", app.optString("id"));
                return app;
            }
            return null;
        } catch (ExecutionException e) {
            throw new IOException(e.getCause());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IOException(e);
        } finally {
            turma.shutdownNow();
        }
    }
}
