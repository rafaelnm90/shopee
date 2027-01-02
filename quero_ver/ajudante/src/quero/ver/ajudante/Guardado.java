package quero.ver.ajudante;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.SystemClock;
import android.provider.Settings;
import java.io.File;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Identidade;
import quero.ver.ajudante.tv.Tv;

/** O que o ajudante guarda no celular: a que Quero Ver está ligado, com que passe, as TVs da pessoa e o que está acompanhando. */
final class Guardado {
    private static final long SEM_SESSAO = -1;
    /**
     * O que está na ficha de uma TV porque a pessoa quis, e nenhuma olhada muda: o nome dela, o do Wi-Fi, o jeito de mexer no volume
     * (Volume.java), se é para perguntar antes de marcar o que passa nela e se é para deixá-la de lado.
     */
    private static final List<String> DA_PESSOA = List.of("apelido", "meuWifi", "volume", "perguntar", "ignorada");
    /** As marcas que contam em que Wi-Fi estão. A Google TV às vezes conta. */
    private static final List<String> CONTAM_O_WIFI = List.of("lg", "fire");

    private final Context contexto;
    private final SharedPreferences gaveta;

    Guardado(Context contexto) {
        this.contexto = contexto.getApplicationContext();
        gaveta = this.contexto.getSharedPreferences("ajudante", Context.MODE_PRIVATE);
    }

    /** O endereço do Quero Ver, "https://…", sem barra no fim. */
    String casa() {
        return gaveta.getString("casa", "");
    }

    String passe() {
        return gaveta.getString("passe", "");
    }

    void ligar(String casa, String passe) {
        gaveta.edit().putString("casa", casa).putString("passe", passe).apply();
    }

    /** O Quero Ver desligou o ajudante, ou a pessoa. As TVs continuam guardadas, para quando ele for ligado de novo. */
    void desligar() {
        gaveta.edit().remove("passe").remove("sessao").remove("hora").apply();
    }

    boolean ligado() {
        return !passe().isEmpty();
    }

    /**
     * As TVs ligadas a este celular, a última primeiro: {tipo, nome, id, endereco, deOnde}, o que a pessoa quis (DA_PESSOA) e o que
     * mais cada uma tiver ensinado (tv/Tv.java). O `deOnde` é o endereço do celular quando se ligou a ela: há casa com duas redes,
     * em que a TV fica na outra.
     */
    List<JSONObject> tvs() {
        List<JSONObject> tvs = new ArrayList<>();
        try {
            // Quem ligou a TV antes da versão 4 tem uma só, na chave `tv`.
            JSONArray guardadas = new JSONArray(gaveta.getString("tvs", "[" + gaveta.getString("tv", "") + "]"));
            for (int i = 0; i < guardadas.length(); i++) tvs.add(Tv.semOEscondido(guardadas.getJSONObject(i)));
        } catch (JSONException e) {
            // O que não se consegue ler não é uma TV.
        }
        return tvs;
    }

    /** O que distingue uma TV das outras. A que não diz o número dela só se reconhece pelo endereço. */
    static String chave(JSONObject tv) {
        String id = tv.optString("id");
        return tv.optString("tipo") + " " + (id.isEmpty() ? tv.optString("endereco") : id);
    }

    /** O nome que a pessoa deu à TV ou, sem ele, o que ela tem na rede: este não muda, e é por ele que o servidor a reconhece. */
    static String nome(JSONObject tv) {
        String apelido = tv.optString("apelido");
        return apelido.isEmpty() ? tv.optString("nome") : apelido;
    }

    /**
     * O nome do Wi-Fi em que a TV está: o que ela contou, o que a pessoa escreveu ou, sem nenhum dos dois, o daquele em que o celular
     * estava quando ela lhe respondeu. Vazio é não saber.
     */
    static String wifi(JSONObject tv) {
        for (String campo : new String[] {"wifi", "meuWifi", "wifiDoCelular"}) if (!tv.optString(campo).isEmpty()) return tv.optString(campo);
        return "";
    }

    /** Se ela vai contar o nome do Wi-Fi quando ele a encontrar: a que já ouviu a pergunta e não contou não conta mais. */
    static boolean vaiContarOWifi(JSONObject tv) {
        return CONTAM_O_WIFI.contains(tv.optString("tipo")) && tv.optLong("wifiEm") == 0;
    }

    /** Se é para olhar para ela: a pessoa pode deixar uma de lado sem a tirar daqui. */
    static boolean olha(JSONObject tv) {
        return !tv.optBoolean("ignorada");
    }

    List<JSONObject> asQueOlha() {
        return tvs().stream().filter(Guardado::olha).collect(Collectors.toList());
    }

    /** Esta mesma TV, como está guardada, ou null. */
    JSONObject guardada(JSONObject tv) {
        return tvs().stream().filter(outra -> chave(outra).equals(chave(tv))).findFirst().orElse(null);
    }

    private void guardarTvs(List<JSONObject> tvs) {
        gaveta.edit().putString("tvs", new JSONArray(tvs).toString()).remove("tv").apply();
    }

    /**
     * Guarda a TV na frente das outras, no lugar da ficha que já houvesse dela, com o que a pessoa quis para ela, menos o deixar de lado.
     * Duas com o mesmo nome na rede não daria para distinguir.
     */
    void guardarTv(JSONObject tv) throws JSONException {
        // A tela e quem olha as TVs mexem na lista ao mesmo tempo.
        synchronized (Guardado.class) {
            JSONObject antiga = guardada(tv);
            if (antiga != null) for (String campo : DA_PESSOA) if (!campo.equals("ignorada")) tv.put(campo, antiga.opt(campo));
            List<JSONObject> tvs = tvs();
            tvs.removeIf(outra -> chave(outra).equals(chave(tv)));
            List<String> nomes = tvs.stream().map(outra -> outra.optString("nome")).collect(Collectors.toList());
            String nome = tv.optString("nome");
            for (int n = 2; nomes.contains(tv.optString("nome")); n++) tv.put("nome", nome + " " + n);
            tvs.add(0, tv);
            guardarTvs(tvs);
        }
    }

    private interface Mudanca {
        void em(JSONObject guardada) throws JSONException;
    }

    /** Muda a ficha de uma TV, se a pessoa ainda não a tirou. */
    private void mudar(JSONObject tv, Mudanca mudanca) {
        synchronized (Guardado.class) {
            List<JSONObject> tvs = tvs();
            try {
                for (JSONObject guardada : tvs) if (chave(guardada).equals(chave(tv))) mudanca.em(guardada);
            } catch (JSONException e) {
                throw new IllegalStateException(e);
            }
            guardarTvs(tvs);
        }
    }

    /** Guarda o que uma olhada ensinou da TV. A pessoa pode ter mexido na ficha enquanto isso. */
    void aprender(JSONObject tv) {
        mudar(tv, guardada -> {
            for (Iterator<String> campos = tv.keys(); campos.hasNext(); ) {
                String campo = campos.next();
                if (!DA_PESSOA.contains(campo)) guardada.put(campo, tv.get(campo));
            }
        });
    }

    /** O nome que a pessoa quer para a TV e o do Wi-Fi dela. O da TV, vazio, volta ao que ela tem na rede. */
    void chamar(JSONObject tv, String nome, String wifi) {
        mudar(tv, guardada -> guardada.put("apelido", nome.equals(guardada.optString("nome")) ? "" : nome).put("meuWifi", wifi));
    }

    /** O jeito de mexer no volume desta TV. */
    void guardarVolume(JSONObject tv, JSONObject jeito) {
        mudar(tv, guardada -> guardada.put("volume", jeito));
    }

    /** Se o que passar nesta TV só se marca depois de a pessoa dizer que era ela. */
    void perguntarAntes(JSONObject tv, boolean perguntar) {
        mudar(tv, guardada -> guardada.put("perguntar", perguntar));
    }

    /** Se a pessoa quer que ele olhe para a TV. */
    void olhar(JSONObject tv, boolean olha) {
        mudar(tv, guardada -> guardada.put("ignorada", !olha));
    }

    void tirarTv(JSONObject tv) {
        synchronized (Guardado.class) {
            List<JSONObject> tvs = tvs();
            tvs.removeIf(outra -> chave(outra).equals(chave(tv)));
            guardarTvs(tvs);
        }
    }

    /** Se há o que olhar. */
    boolean pronto() {
        return ligado() && !asQueOlha().isEmpty();
    }

    /** Se a pessoa já fez os ajustes que a marca do celular pede. */
    boolean ajustado() {
        return gaveta.getBoolean("ajustado", false);
    }

    void jaAjustou() {
        gaveta.edit().putBoolean("ajustado", true).remove("parado").apply();
    }

    /** A hora marcada para ele acordar, no relógio do SystemClock.elapsedRealtime. Sem uma TV para olhar, tanto faz se ele acorda. */
    void guardarHora(long em) {
        if (pronto()) gaveta.edit().putLong("hora", em).putInt("ligadas", vezesQueLigou()).apply();
        else esquecerHora();
    }

    void esquecerHora() {
        gaveta.edit().remove("hora").apply();
    }

    /** Há quantos milissegundos ele já devia ter acordado. Zero ou menos é que não há atraso. */
    long atraso() {
        if (!gaveta.contains("hora")) return 0;
        // Aquele relógio recomeça quando o celular liga. Desligado, ele não acorda ninguém: aí, o atraso conta desde que ligou.
        long devia = gaveta.getInt("ligadas", 0) == vezesQueLigou() ? gaveta.getLong("hora", 0) : 0;
        return SystemClock.elapsedRealtime() - devia;
    }

    private int vezesQueLigou() {
        return Settings.Global.getInt(contexto.getContentResolver(), Settings.Global.BOOT_COUNT, 0);
    }

    /** O celular não o deixou acordar por todo esse atraso. */
    void ficouParado() {
        long agora = System.currentTimeMillis();
        gaveta.edit().putString("parado", "{\"de\":" + (agora - atraso()) + ",\"ate\":" + agora + "}").apply();
    }

    /** A última vez em que isso aconteceu, {de, ate}, ou null se não houve nenhuma desde que a pessoa fez os ajustes. */
    JSONObject parado() {
        try {
            return new JSONObject(gaveta.getString("parado", ""));
        } catch (JSONException e) {
            return null;
        }
    }

    /** A hora do Vamos assistir que ele está acompanhando, a mesma que o Quero Ver mandou ao servidor. Null é nenhuma. */
    Long sessao() {
        long em = gaveta.getLong("sessao", SEM_SESSAO);
        return em == SEM_SESSAO ? null : em;
    }

    void guardarSessao(Long em) {
        gaveta.edit().putLong("sessao", em == null ? SEM_SESSAO : em).apply();
    }

    /** O que o servidor quer que ele leia nos aplicativos que não contam o que toca (tv/AFundo.java): {código: [leituras]}. */
    JSONObject leituras() {
        try {
            return new JSONObject(gaveta.getString("leituras", "{}"));
        } catch (JSONException e) {
            return new JSONObject();
        }
    }

    void guardarLeituras(JSONObject leituras) {
        gaveta.edit().putString("leituras", String.valueOf(leituras)).apply();
    }

    /** Quando o ajudante procurou pela última vez uma TV que mudou de endereço. */
    long procurouEm() {
        return gaveta.getLong("procurouEm", 0);
    }

    void procurou() {
        gaveta.edit().putLong("procurouEm", System.currentTimeMillis()).apply();
    }

    /** Quando o Quero Ver disse pela última vez se há uma versão nova do ajudante. */
    long procurouVersaoEm() {
        return gaveta.getLong("procurouVersaoEm", 0);
    }

    void procurouVersao() {
        gaveta.edit().putLong("procurouVersaoEm", System.currentTimeMillis()).apply();
    }

    /** A última versão nova que ele tentou pôr no lugar desta, ou de que avisou a pessoa. */
    int versaoTentada() {
        return gaveta.getInt("versaoTentada", 0);
    }

    /** Se a tentativa foi com a pessoa olhando para ele. */
    boolean tentouNaFrente() {
        return gaveta.getBoolean("tentouNaFrente", false);
    }

    void tentouVersao(int versao, boolean naFrente) {
        // Quando dá certo, este processo acaba logo em seguida: isto tem de estar gravado antes.
        gaveta.edit().putInt("versaoTentada", versao).putBoolean("tentouNaFrente", naFrente).commit();
    }

    Identidade identidade() throws GeneralSecurityException, IOException {
        return Identidade.em(new File(contexto.getFilesDir(), "identidade.p12"));
    }

    /** Se este é o aplicativo dos testes, que fala com um servidor de mentira sem https (montar.sh). */
    boolean deTeste() {
        return (contexto.getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0;
    }

    /** O nome deste celular, como nos ajustes dele, para a pessoa saber no Quero Ver qual é. O que ninguém batizou só tem o código do modelo. */
    String celular() {
        String nome = Settings.Global.getString(contexto.getContentResolver(), Settings.Global.DEVICE_NAME);
        if (nome != null && !nome.isEmpty() && !nome.equals(Build.MODEL)) return nome;
        return Build.MANUFACTURER.substring(0, 1).toUpperCase(Locale.ROOT) + Build.MANUFACTURER.substring(1) + " " + Build.MODEL;
    }

    int versao() {
        try {
            return (int) contexto.getPackageManager().getPackageInfo(contexto.getPackageName(), 0).getLongVersionCode();
        } catch (PackageManager.NameNotFoundException e) {
            return 0;
        }
    }
}
