package quero.ver.ajudante;

import android.content.Context;
import android.hardware.ConsumerIrManager;
import android.util.Log;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Tecla;
import quero.ver.ajudante.tv.Tv;

/**
 * O volume da TV em que um Fire TV está encaixado, que não é dele: mexe-se nele pelo infravermelho do celular que o tem, como faz o controle
 * do próprio Fire TV. Os pulsos de cada marca vêm do servidor (servidor/infravermelho.js), e o jeito que vale para a TV fica na ficha dela,
 * no `volume`: {nome, hz, mais, menos, mudo}. Cada tecla tem uma ou mais formas do mesmo toque, que se revezam: há marca em que dois toques
 * iguais seguidos são um só, comprido. O jeito sem o `hz` é o das teclas do próprio Fire TV, que algumas TVs aceitam pelo cabo.
 */
final class Volume {
    /** Um toque só começa depois de o anterior acabar. */
    private static final ExecutorService FILA = Executors.newSingleThreadExecutor();

    private final ConsumerIrManager raio;
    private final JSONObject jeito;
    private final AtomicInteger indo = new AtomicInteger();
    private int vez;

    private Volume(ConsumerIrManager raio, JSONObject jeito) {
        this.raio = raio;
        this.jeito = jeito;
    }

    /** O deste jeito, ou null se ele não é pelo infravermelho ou se o celular não o tem. */
    static Volume de(Context contexto, JSONObject jeito) {
        return jeito != null && jeito.has("hz") && temRaio(contexto) ? new Volume(contexto.getSystemService(ConsumerIrManager.class), jeito) : null;
    }

    static boolean temRaio(Context contexto) {
        ConsumerIrManager raio = contexto.getSystemService(ConsumerIrManager.class);
        return raio != null && raio.hasIrEmitter();
    }

    /**
     * Pergunta ao servidor os jeitos que ele conhece e, pelo que o Fire TV sabe da TV em que está, qual deles parece o dela: {jeitos,
     * parece}. Este é o lugar dele na lista, e falta quando não dá para saber.
     */
    static JSONObject jeitos(Context contexto, JSONObject tv) throws IOException, GeneralSecurityException, JSONException {
        Guardado guardado = new Guardado(contexto);
        JSONObject corpo = new JSONObject().put("tv", tv.optString("nome")).put("raio", temRaio(contexto));
        JSONObject ficha = guardado.guardada(tv);
        Wifi wifi = Wifi.agora(contexto);
        try {
            if (ficha != null && wifi != null) corpo.put("disse", Tv.de(ficha, wifi, guardado.identidade()).emQualTv());
        } catch (IOException e) {
            Log.w(Vigia.REGISTRO, "ela não disse em que TV está: " + e);
        }
        return Casa.pedir(guardado.casa(), guardado.passe(), "volume", corpo);
    }

    /** Manda um toque nesta tecla. O `deNovo` é o do dedo que continua nela, e só vai se o anterior já foi. */
    void mandar(Tecla tecla, boolean deNovo) {
        JSONArray formas = jeito.optJSONArray(tecla.nome());
        if (formas == null || formas.length() == 0 || (deNovo && indo.get() > 0)) return;
        JSONArray forma = formas.optJSONArray(vez++ % formas.length());
        int[] pulsos = new int[forma.length()];
        for (int i = 0; i < pulsos.length; i++) pulsos[i] = forma.optInt(i);
        indo.incrementAndGet();
        FILA.execute(() -> {
            try {
                raio.transmit(jeito.optInt("hz"), pulsos);
            } catch (RuntimeException e) {
                Log.w(Vigia.REGISTRO, "o infravermelho não foi: " + e);
            } finally {
                indo.decrementAndGet();
            }
        });
    }
}
