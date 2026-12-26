package quero.ver.ajudante;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import java.io.File;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Identidade;

/** O que o ajudante guarda no celular: a que Quero Ver está ligado, com que passe, as TVs da pessoa e o que está acompanhando. */
final class Guardado {
    private static final long SEM_SESSAO = -1;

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
        gaveta.edit().remove("passe").remove("sessao").apply();
    }

    boolean ligado() {
        return !passe().isEmpty();
    }

    /**
     * As TVs ligadas a este celular, a última primeiro: {tipo, nome, id, endereco, deOnde} e o que mais cada uma tiver ensinado
     * (tv/Tv.java). O `deOnde` é o endereço do celular quando se ligou a ela: há casa com duas redes, em que a TV fica na outra.
     */
    List<JSONObject> tvs() {
        List<JSONObject> tvs = new ArrayList<>();
        try {
            // Quem ligou a TV antes da versão 4 tem uma só, na chave `tv`.
            JSONArray guardadas = new JSONArray(gaveta.getString("tvs", "[" + gaveta.getString("tv", "") + "]"));
            for (int i = 0; i < guardadas.length(); i++) tvs.add(guardadas.getJSONObject(i));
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

    boolean tem(JSONObject tv) {
        return tvs().stream().anyMatch(outra -> chave(outra).equals(chave(tv)));
    }

    private void guardarTvs(List<JSONObject> tvs) {
        gaveta.edit().putString("tvs", new JSONArray(tvs).toString()).remove("tv").apply();
    }

    /** Guarda a TV na frente das outras, no lugar da ficha que já houvesse dela. Duas com o mesmo nome não daria para distinguir. */
    void guardarTv(JSONObject tv) throws JSONException {
        // A tela e quem olha as TVs mexem na lista ao mesmo tempo.
        synchronized (Guardado.class) {
            List<JSONObject> tvs = tvs();
            tvs.removeIf(outra -> chave(outra).equals(chave(tv)));
            List<String> nomes = tvs.stream().map(outra -> outra.optString("nome")).collect(Collectors.toList());
            String nome = tv.optString("nome");
            for (int n = 2; nomes.contains(tv.optString("nome")); n++) tv.put("nome", nome + " " + n);
            tvs.add(0, tv);
            guardarTvs(tvs);
        }
    }

    /** Guarda o que mudou na ficha da TV depois de uma olhada, se a pessoa não a tirou enquanto isso. */
    void aprender(JSONObject tv) {
        synchronized (Guardado.class) {
            List<JSONObject> tvs = tvs();
            tvs.replaceAll(outra -> chave(outra).equals(chave(tv)) ? tv : outra);
            guardarTvs(tvs);
        }
    }

    void tirarTv(JSONObject tv) {
        synchronized (Guardado.class) {
            List<JSONObject> tvs = tvs();
            tvs.removeIf(outra -> chave(outra).equals(chave(tv)));
            guardarTvs(tvs);
        }
    }

    boolean pronto() {
        return ligado() && !tvs().isEmpty();
    }

    /** A hora do Vou ver na TV que ele está acompanhando, a mesma que o Quero Ver mandou ao servidor. Null é nenhuma. */
    Long sessao() {
        long em = gaveta.getLong("sessao", SEM_SESSAO);
        return em == SEM_SESSAO ? null : em;
    }

    void guardarSessao(Long em) {
        gaveta.edit().putLong("sessao", em == null ? SEM_SESSAO : em).apply();
    }

    /** Quando o ajudante procurou pela última vez uma TV que mudou de endereço. */
    long procurouEm() {
        return gaveta.getLong("procurouEm", 0);
    }

    void procurou() {
        gaveta.edit().putLong("procurouEm", System.currentTimeMillis()).apply();
    }

    Identidade identidade() throws GeneralSecurityException, IOException {
        return Identidade.em(new File(contexto.getFilesDir(), "identidade.p12"));
    }

    /** Se este é o aplicativo dos testes, que fala com um servidor de mentira sem https (montar.sh). */
    boolean deTeste() {
        return (contexto.getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0;
    }

    int versao() {
        try {
            return (int) contexto.getPackageManager().getPackageInfo(contexto.getPackageName(), 0).getLongVersionCode();
        } catch (PackageManager.NameNotFoundException e) {
            return 0;
        }
    }
}
