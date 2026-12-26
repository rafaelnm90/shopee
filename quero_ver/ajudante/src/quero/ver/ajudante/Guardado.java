package quero.ver.ajudante;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import java.io.File;
import java.io.IOException;
import java.security.GeneralSecurityException;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Identidade;

/** O que o ajudante guarda no celular: a que Quero Ver está ligado, com que passe, a TV da casa e o que está acompanhando. */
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

    /** O Quero Ver desligou o ajudante, ou a pessoa. A TV continua guardada, para quando ele for ligado de novo. */
    void desligar() {
        gaveta.edit().remove("passe").remove("sessao").apply();
    }

    boolean ligado() {
        return !passe().isEmpty();
    }

    /** A TV da casa: {tipo, nome, id, endereco} e o que mais ela tiver ensinado (tv/Tv.java). Null é nenhuma ainda. */
    JSONObject tv() {
        try {
            return new JSONObject(gaveta.getString("tv", ""));
        } catch (JSONException e) {
            return null;
        }
    }

    void guardarTv(JSONObject tv) {
        gaveta.edit().putString("tv", tv.toString()).apply();
    }

    /** Guarda o que mudou na ficha da TV depois de uma olhada, se a pessoa não a trocou por outra enquanto isso. */
    void aprender(JSONObject tv) {
        JSONObject atual = tv();
        if (atual != null && atual.optString("tipo").equals(tv.optString("tipo")) && atual.optString("id").equals(tv.optString("id"))) guardarTv(tv);
    }

    void esquecerTv() {
        gaveta.edit().remove("tv").apply();
    }

    boolean pronto() {
        return ligado() && tv() != null;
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
