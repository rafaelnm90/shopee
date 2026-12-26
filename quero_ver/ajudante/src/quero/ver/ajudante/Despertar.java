package quero.ver.ajudante;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.widget.Toast;
import java.io.IOException;
import org.json.JSONException;
import org.json.JSONObject;

/** O que acorda o ajudante fora da tela: a hora marcada, o celular que acabou de ligar e o toque num botão dos avisos. */
public final class Despertar extends BroadcastReceiver {
    static final String BOTAO = "quero.ver.ajudante.BOTAO";
    private static final String HORA = "quero.ver.ajudante.HORA";
    /** De quanto em quanto tempo ele dá uma olhada sozinho, em segundos, se o servidor não disser outra coisa. */
    static final int SOZINHO = 15 * 60;
    /** O celular que acabou de ligar ainda vai entrar no Wi-Fi. */
    private static final int DEPOIS_DE_LIGAR = 60;

    /** Marca a próxima olhada, no lugar da que estivesse marcada. O Android pode atrasá-la uns minutos com o celular parado. */
    static void marcar(Context contexto, int segundos) {
        if (segundos <= 0) return;
        PendingIntent hora = PendingIntent.getBroadcast(contexto, 0, new Intent(contexto, Despertar.class).setAction(HORA), PendingIntent.FLAG_IMMUTABLE);
        contexto.getSystemService(AlarmManager.class).setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, SystemClock.elapsedRealtime() + segundos * 1000L, hora);
    }

    @Override public void onReceive(Context contexto, Intent pedido) {
        PendingResult ainda = goAsync();
        new Thread(() -> {
            try {
                if (BOTAO.equals(pedido.getAction())) tocou(contexto, pedido.getData().getSchemeSpecificPart(), pedido.getData().getFragment());
                else if (Intent.ACTION_BOOT_COMPLETED.equals(pedido.getAction())) marcar(contexto, DEPOIS_DE_LIGAR);
                else olharSozinho(contexto);
            } finally {
                ainda.finish();
            }
        }, "despertar").start();
    }

    private static void olharSozinho(Context contexto) {
        if (!new Guardado(contexto).pronto()) return;
        // Antes de olhar: aconteça o que acontecer, há uma próxima vez.
        marcar(contexto, SOZINHO);
        JSONObject resposta = Vigia.olhar(contexto, true);
        if (resposta == null) return;
        int espera = resposta.optInt("espera");
        if (espera > 0 && !Olheiro.acordar(contexto)) marcar(contexto, espera);
        if (espera <= 0) marcar(contexto, resposta.optInt("dormir", SOZINHO));
    }

    /** O toque num botão de um aviso: quem sabe o que fazer com ele é o servidor. O aviso só sai da tela quando o toque chega lá. */
    private static void tocou(Context contexto, String id, String acao) {
        Guardado guardado = new Guardado(contexto);
        JSONObject resposta;
        try {
            resposta = Casa.pedir(guardado.casa(), guardado.passe(), "tocou", new JSONObject().put("acao", acao));
        } catch (IOException | JSONException e) {
            Log.w(Vigia.REGISTRO, "o toque não chegou: " + e);
            new Handler(Looper.getMainLooper()).post(() -> Toast.makeText(contexto, "Sem internet. Toque de novo daqui a pouco.", Toast.LENGTH_LONG).show());
            return;
        }
        Avisos.tirar(contexto, id);
        Avisos.mostrar(contexto, resposta.optJSONArray("avisos"));
        // O aviso que fica enquanto ele olha muda com a olhada, que já sabe do toque: a próxima podia demorar um minuto.
        if (Olheiro.olhando) Olheiro.acordar(contexto);
    }
}
