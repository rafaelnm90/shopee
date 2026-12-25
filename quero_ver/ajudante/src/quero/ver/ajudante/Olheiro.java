package quero.ver.ajudante;

import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.util.Log;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Olha a TV de tempo em tempo enquanto a pessoa vê algo, também com o celular bloqueado, com um aviso à vista. De quanto em
 * quanto tempo, e até quando, quem diz é o servidor.
 */
public final class Olheiro extends Service {
    /** O servidor não respondeu: olha de novo daqui a tantos segundos, e desiste depois de tantas vezes. */
    private static final int SEM_RESPOSTA = 60;
    private static final int DESISTE = 180;
    /** O limite de cada volta, para o celular nunca ficar acordado à toa se algo der errado no meio. */
    private static final long ACORDADO = 10 * 60_000;

    /** Se há um turno agora. */
    static volatile boolean olhando;

    private Thread turno;
    private int ultimoPedido;
    private boolean olharJa;

    /**
     * Começa a olhar ou, se já está olhando, olha agora. Devolve false se o Android não deixou começar, o que acontece fora da
     * tela quando a pessoa não liberou a bateria: aí fica para as horas marcadas do Despertar.
     */
    static boolean acordar(Context contexto) {
        try {
            contexto.startForegroundService(new Intent(contexto, Olheiro.class));
            return true;
        } catch (IllegalStateException e) {
            Log.w(Vigia.REGISTRO, "sem serviço: " + e);
            return false;
        }
    }

    @Override public synchronized int onStartCommand(Intent pedido, int marcas, int numero) {
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(Avisos.FIXO, Avisos.fixo(this, comecando()), ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE);
            else startForeground(Avisos.FIXO, Avisos.fixo(this, comecando()));
        } catch (IllegalStateException e) {
            // O Android o trouxe de volta fora da tela e não o deixa ficar: a hora marcada continua valendo.
            Log.w(Vigia.REGISTRO, "sem serviço: " + e);
            stopSelf();
            return START_NOT_STICKY;
        }
        ultimoPedido = numero;
        olharJa = true;
        notifyAll();
        if (turno == null) {
            olhando = true;
            turno = new Thread(this::olharSempre, "olheiro");
            turno.start();
        }
        return START_STICKY;
    }

    private static JSONObject comecando() {
        try {
            return new JSONObject().put("titulo", "Quero Ver na TV").put("texto", "Começando…");
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }

    private void olharSempre() {
        PowerManager.WakeLock acordado = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "quero-ver:olheiro");
        acordado.setReferenceCounted(false);
        int semResposta = 0;
        int espera = 0;
        do {
            acordado.acquire(ACORDADO);
            esperar(espera);
            // Se o Android derrubar o aplicativo no meio, a hora marcada o traz de volta.
            Despertar.marcar(this, Despertar.SOZINHO);
            JSONObject resposta = Vigia.olhar(this, false);
            semResposta = resposta == null ? semResposta + 1 : 0;
            espera = resposta == null ? SEM_RESPOSTA : resposta.optInt("espera");
            if (semResposta > DESISTE || !new Guardado(this).pronto()) espera = 0;
            if (resposta != null && !resposta.isNull("fixo")) Avisos.mudarFixo(this, resposta.optJSONObject("fixo"));
            if (resposta != null && espera <= 0) Despertar.marcar(this, resposta.optInt("dormir", Despertar.SOZINHO));
        } while (espera > 0 || !acabar());
        acordado.release();
    }

    /** Espera tantos segundos, ou até alguém pedir para olhar já. */
    private synchronized void esperar(int segundos) {
        long ate = System.nanoTime() + segundos * 1_000_000_000L;
        try {
            for (long falta = segundos * 1000L; !olharJa && falta > 0; falta = (ate - System.nanoTime()) / 1_000_000) wait(falta);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        olharJa = false;
    }

    /** Termina o turno, a não ser que alguém tenha acabado de pedir outro. */
    private synchronized boolean acabar() {
        if (olharJa || !stopSelfResult(ultimoPedido)) return false;
        turno = null;
        olhando = false;
        stopForeground(STOP_FOREGROUND_REMOVE);
        return true;
    }

    @Override public IBinder onBind(Intent pedido) {
        return null;
    }
}
