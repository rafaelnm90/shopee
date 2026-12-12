package robo.depuracao;

import android.app.PendingIntent;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.NetworkCapabilities;
import android.net.NetworkRequest;
import android.os.Build;
import android.provider.Settings;

/**
 * O que o ajudante faz (P383 1): liga a Depuração por Wi-Fi do Android e pede o aviso de cada Wi-Fi que conecta.
 * Com a depuração ligada, o servidor acha a porta dela pela rede privada e volta a deixar o adb na porta fixa
 * (celular_robo.reconectar_sozinho e fixar_a_porta).
 */
final class Depuracao {
    /** A configuração do Android que liga a Depuração por Wi-Fi (a mesma da chave nas Opções do desenvolvedor). */
    static final String CHAVE = "adb_wifi_enabled";

    private Depuracao() {
    }

    /**
     * Liga a depuração, se estiver desligada. Sem o Wi-Fi conectado, o próprio Android a desliga de novo; numa rede
     * em que a depuração nunca foi permitida, ele mostra o pedido de permissão no celular. Devolve se ficou ligada.
     */
    static boolean ligar(Context contexto) {
        ContentResolver configuracoes = contexto.getContentResolver();
        if (Settings.Global.getInt(configuracoes, CHAVE, 0) == 1) {
            return true;
        }
        try {
            return Settings.Global.putInt(configuracoes, CHAVE, 1);
        } catch (SecurityException e) {
            // Sem a permissão que o servidor dá pelo adb: nada a fazer até ele dar.
            return false;
        }
    }

    /**
     * Pede ao Android que avise o NoWifi a cada Wi-Fi que conecta, também com o app fechado (o pedido vale até o
     * celular reiniciar, e o AoLigar o refaz na volta). O mesmo pedido de novo troca o de antes: nunca fica dobrado.
     */
    static void armar(Context contexto) {
        ConnectivityManager conexoes = contexto.getSystemService(ConnectivityManager.class);
        if (conexoes == null) {
            return;
        }
        NetworkRequest pedido = new NetworkRequest.Builder()
                .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
                .build();
        int jeito = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= 31) {
            // O Android põe no aviso qual rede conectou: o aviso precisa poder ser completado por ele.
            jeito |= PendingIntent.FLAG_MUTABLE;
        }
        PendingIntent aviso = PendingIntent.getBroadcast(contexto, 0, new Intent(contexto, NoWifi.class), jeito);
        conexoes.registerNetworkCallback(pedido, aviso);
    }
}
