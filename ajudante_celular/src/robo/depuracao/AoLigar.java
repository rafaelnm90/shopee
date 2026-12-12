package robo.depuracao;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** O celular ligou, o app foi atualizado ou o servidor pediu (ARMAR): arma o aviso do Wi-Fi e liga a depuração. */
public final class AoLigar extends BroadcastReceiver {
    @Override
    public void onReceive(Context contexto, Intent intencao) {
        Depuracao.armar(contexto);
        Depuracao.ligar(contexto);
    }
}
