package robo.depuracao;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Handler;
import android.os.Looper;

/**
 * Um Wi-Fi conectou: liga a depuração na hora e confere de novo uns segundos depois, porque o Android pode ainda não
 * ter o ponto de Wi-Fi no primeiro instante e desligá-la de novo.
 */
public final class NoWifi extends BroadcastReceiver {
    /** Quanto esperar para a segunda conferência (o aviso dura até uns 10 s). */
    static final long ESPERA_MS = 5000;

    @Override
    public void onReceive(Context contexto, Intent intencao) {
        Depuracao.ligar(contexto);
        final PendingResult resultado = goAsync();
        final Context app = contexto.getApplicationContext();
        new Handler(Looper.getMainLooper()).postDelayed(new Runnable() {
            @Override
            public void run() {
                try {
                    Depuracao.ligar(app);
                } finally {
                    resultado.finish();
                }
            }
        }, ESPERA_MS);
    }
}
