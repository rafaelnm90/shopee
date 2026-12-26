package quero.ver.ajudante;

import android.content.Context;
import android.util.Log;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Identidade;
import quero.ver.ajudante.tv.Procura;
import quero.ver.ajudante.tv.Tv;

/**
 * Uma olhada na TV: pergunta a ela, conta ao servidor e mostra o que ele mandar. Uma de cada vez, porque o serviço e a hora
 * marcada podem querer olhar juntos.
 */
final class Vigia {
    static final String REGISTRO = "QueroVer";
    private static final long UM_MINUTO = 60_000;
    /** De quanto em quanto tempo ele procura a TV que sumiu do endereço dela: enquanto a pessoa vê algo e no resto do dia. */
    private static final long PROCURAR_VENDO = 10 * UM_MINUTO;
    private static final long PROCURAR_SOZINHO = 6 * 60 * UM_MINUTO;
    private static final int MAIS_OLHADAS = 500;

    /** As olhadas que ficaram sem internet para chegar ao servidor. */
    private static final List<JSONObject> porMandar = new ArrayList<>();

    private Vigia() {}

    /**
     * Olha a TV e devolve a resposta do servidor, ou null se ela não chegou. `sozinho` é a hora marcada, sem ninguém ter
     * avisado que ia ver nada: com a TV desligada ou longe, não há o que contar.
     */
    static synchronized JSONObject olhar(Context contexto, boolean sozinho) {
        Guardado guardado = new Guardado(contexto);
        if (!guardado.pronto()) return null;
        try {
            JSONObject vista = daTv(contexto, guardado, sozinho);
            if (sozinho && (vista.has("erro") || !vista.optBoolean("ligada", true))) return null;
            if (porMandar.size() >= MAIS_OLHADAS) porMandar.remove(0);
            porMandar.add(vista);
            JSONObject corpo = new JSONObject()
                    .put("versao", guardado.versao())
                    .put("sessao", guardado.sessao() == null ? JSONObject.NULL : guardado.sessao())
                    .put("tv", guardado.tv().optString("nome"))
                    .put("tipo", guardado.tv().optString("tipo"))
                    .put("olhadas", new JSONArray(porMandar));
            JSONObject resposta = Casa.pedir(guardado.casa(), guardado.passe(), "olhou", corpo);
            porMandar.clear();
            // Sem o aviso fixo, acabou o que ele acompanhava: dali em diante, só o que a TV contar sozinha.
            if (resposta.isNull("fixo")) guardado.guardarSessao(null);
            Avisos.mostrar(contexto, resposta.optJSONArray("avisos"));
            if (!resposta.isNull("abrirNaTv")) abrir(contexto, guardado, resposta.optString("abrirNaTv"));
            return resposta;
        } catch (Casa.Recusou e) {
            Log.w(REGISTRO, e.getMessage());
            // O pedido que o servidor não entende não vale a pena repetir; o que chegou na hora errada, sim.
            if (e.porque < 500 && e.porque != 429) porMandar.clear();
            if (e.porque == 401) {
                guardado.desligar();
                Avisos.desligado(contexto);
            }
        } catch (IOException | GeneralSecurityException | JSONException e) {
            Log.w(REGISTRO, "sem servidor: " + e);
        }
        return null;
    }

    /** O que a TV mostra agora, com a hora, ou o erro de quem não a achou. */
    private static JSONObject daTv(Context contexto, Guardado guardado, boolean sozinho) throws GeneralSecurityException, IOException {
        Map<String, Object> vista = new LinkedHashMap<>();
        Identidade identidade = guardado.identidade();
        Wifi wifi = Wifi.agora(contexto);
        if (wifi == null) {
            vista.put("erro", "sem-wifi");
        } else {
            JSONObject ficha = guardado.tv();
            String antes = ficha.toString();
            try {
                vista = Tv.de(ficha, wifi, identidade).olhar();
                if (!ficha.toString().equals(antes)) guardado.aprender(ficha);
            } catch (IOException e) {
                Log.w(REGISTRO, "sem TV: " + e);
                vista.put("erro", e instanceof Tv.NaoConhece ? "nao-conhece" : e.toString());
                if (!(e instanceof Tv.NaoConhece)) procurarAMesma(guardado, wifi, identidade, sozinho);
            }
        }
        vista.put("em", System.currentTimeMillis());
        return new JSONObject(vista);
    }

    /** Abre o título na TV. Se ela não quiser, a pessoa o abre com o controle: a olhada que trouxe o pedido vale do mesmo jeito. */
    private static void abrir(Context contexto, Guardado guardado, String link) {
        try {
            Wifi wifi = Wifi.agora(contexto);
            if (wifi != null) Tv.de(guardado.tv(), wifi, guardado.identidade()).abrir(link);
        } catch (IOException | GeneralSecurityException e) {
            Log.w(REGISTRO, "não abriu na TV: " + e);
        }
    }

    /** O roteador pode ter dado outro endereço à TV: ela continua com o mesmo número, e a próxima olhada já vai ao lugar certo. */
    private static void procurarAMesma(Guardado guardado, Wifi wifi, Identidade identidade, boolean sozinho) {
        if (System.currentTimeMillis() - guardado.procurouEm() < (sozinho ? PROCURAR_SOZINHO : PROCURAR_VENDO)) return;
        guardado.procurou();
        try {
            // Sozinho, ele pode estar no Wi-Fi de outro lugar: só pergunta, sem bater na porta de ninguém.
            JSONObject tv = guardado.tv();
            for (JSONObject achada : Procura.procurar(wifi, identidade, sozinho ? null : wifi.endereco)) {
                if (!achada.optString("tipo").equals(tv.optString("tipo")) || !achada.optString("id").equals(tv.optString("id"))) continue;
                guardado.aprender(tv.put("endereco", achada.optString("endereco")));
            }
        } catch (IOException | JSONException e) {
            Log.w(REGISTRO, "sem procura: " + e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
