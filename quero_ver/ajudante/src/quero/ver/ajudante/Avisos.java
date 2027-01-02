package quero.ver.ajudante;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.graphics.drawable.Icon;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.widget.Toast;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Os avisos no celular. Os dizeres e os botões vêm prontos do servidor: {id, titulo, texto, botoes: [[rótulo, ação]], abrir, mudo}. O
 * controle da TV é do Controle.
 */
final class Avisos {
    /** O que fica à vista enquanto ele olha a TV: o controle dela ou o aviso comum. Com os dois, o segundo vai ao lado. */
    static final int FIXO = 1;
    private static final int SOLTO = 2;
    private static final int AO_LADO = 3;
    private static final String OLHANDO = "olhando";
    private static final String MARCOU = "marcou";
    private static final String SAIU = "saiu";
    private static final String TROCOU = "trocou";
    private static final String VERSAO = "versao";
    private static final String PARADO = "parado";

    /** A última frase de relance, que dá lugar à seguinte. */
    private static Toast relance;

    private Avisos() {}

    private static NotificationManager gerente(Context contexto) {
        return contexto.getSystemService(NotificationManager.class);
    }

    static Notification fixo(Context contexto, JSONObject aviso) {
        Notification.Builder fixo = montar(contexto, OLHANDO, "fixo", aviso).setOngoing(true).setOnlyAlertOnce(true);
        // Sem isto, o Android 12 em diante espera uns segundos para o mostrar.
        if (Build.VERSION.SDK_INT >= 31) fixo.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        return fixo.build();
    }

    /** O aviso comum com o controle no lugar dele. Null é não haver nenhum. */
    static void aoLado(Context contexto, JSONObject aviso) {
        if (aviso == null) gerente(contexto).cancel(AO_LADO);
        else gerente(contexto).notify(AO_LADO, fixo(contexto, aviso));
    }

    static void mostrar(Context contexto, JSONArray avisos) {
        for (int i = 0; avisos != null && i < avisos.length(); i++) {
            JSONObject aviso = avisos.optJSONObject(i);
            String id = aviso.optString("id");
            gerente(contexto).notify(id, SOLTO, montar(contexto, aviso.optBoolean("mudo") ? OLHANDO : MARCOU, id, aviso).setAutoCancel(true).build());
        }
    }

    /* Os que não vêm do servidor. */

    /** Ele não atende mais este ajudante. */
    static void desligado(Context contexto) {
        mostrar(contexto, new JSONArray().put(dizeres("desligado", "O ajudante foi desligado", "Para ligar de novo, abra o Quero Ver, vá em Ajustes e toque em Ligar o ajudante.", "#ajustes")));
    }

    /** Há uma versão nova, e a troca precisa da pessoa. Não toca: pode ser de madrugada. */
    static void saiuVersao(Context contexto) {
        doAjudante(contexto, VERSAO, SAIU, "Saiu uma versão nova do ajudante", "Toque para atualizar.");
    }

    /** O ajudante, que se fechou na frente da pessoa para se trocar, já pode ser aberto. */
    static void trocouDeVersao(Context contexto) {
        doAjudante(contexto, VERSAO, TROCOU, "Ajudante atualizado", "Toque para abrir de novo.");
    }

    /** O celular não o deixou acordar. Também não toca. */
    static void ficouParado(Context contexto) {
        doAjudante(contexto, PARADO, PARADO, "O celular me deixou parado", "Nesse tempo, não olhei a TV. Toque para ver como resolver.");
    }

    /** O toque abre o próprio ajudante, que diz o resto. */
    private static void doAjudante(Context contexto, String id, String canal, String titulo, String texto) {
        gerente(contexto).notify(id, SOLTO, montar(contexto, canal, id, dizeres(id, titulo, texto, "")).setAutoCancel(true).build());
    }

    /** Com ele aberto, a tela já diz o que esses diziam. */
    static void tirarOsDoAjudante(Context contexto) {
        tirar(contexto, VERSAO);
        tirar(contexto, PARADO);
    }

    static void tirar(Context contexto, String id) {
        gerente(contexto).cancel(id, SOLTO);
    }

    private static JSONObject dizeres(String id, String titulo, String texto, String abrir) {
        try {
            return new JSONObject().put("id", id).put("titulo", titulo).put("texto", texto).put("abrir", abrir);
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }

    private static Notification.Builder montar(Context contexto, String canal, String id, JSONObject aviso) {
        gerente(contexto).createNotificationChannel(new NotificationChannel(OLHANDO, "Enquanto olha a TV", NotificationManager.IMPORTANCE_LOW));
        gerente(contexto).createNotificationChannel(new NotificationChannel(MARCOU, "O que foi marcado", NotificationManager.IMPORTANCE_DEFAULT));
        gerente(contexto).createNotificationChannel(new NotificationChannel(SAIU, "Versão nova do ajudante", NotificationManager.IMPORTANCE_LOW));
        gerente(contexto).createNotificationChannel(new NotificationChannel(TROCOU, "Ajudante atualizado", NotificationManager.IMPORTANCE_HIGH));
        gerente(contexto).createNotificationChannel(new NotificationChannel(PARADO, "Quando o celular o deixa parado", NotificationManager.IMPORTANCE_LOW));
        String texto = aviso.optString("texto");
        Notification.Builder montado = new Notification.Builder(contexto, canal)
                .setSmallIcon(R.drawable.aviso)
                .setColor(contexto.getColor(R.color.parede))
                .setContentTitle(aviso.optString("titulo"))
                .setContentText(texto)
                .setStyle(new Notification.BigTextStyle().bigText(texto))
                .setContentIntent(abrir(contexto, aviso));
        JSONArray botoes = aviso.optJSONArray("botoes");
        for (int i = 0; botoes != null && i < botoes.length(); i++) {
            JSONArray botao = botoes.optJSONArray(i);
            montado.addAction(new Notification.Action.Builder((Icon) null, botao.optString(0), toque(contexto, Despertar.BOTAO, id, botao.optString(1))).build());
        }
        return montado;
    }

    /** O que o toque no aviso abre: o lugar do Quero Ver que está no `abrir`, como a ficha de um título, ou, vazio, a tela do ajudante. */
    static PendingIntent abrir(Context contexto, JSONObject aviso) {
        String onde = aviso.optString("abrir");
        boolean aqui = aviso.has("abrir") && onde.isEmpty();
        Intent quero = aqui ? new Intent(contexto, Tela.class) : new Intent(Intent.ACTION_VIEW, Uri.parse(new Guardado(contexto).casa() + "/" + onde));
        return PendingIntent.getActivity(contexto, 0, quero.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE);
    }

    /**
     * O toque no botão vai para o Despertar, com o `onde`, o aviso ou a TV. É pelo endereço que o Android sabe que cada botão é um pedido
     * diferente.
     */
    static PendingIntent toque(Context contexto, String oQue, String onde, String acao) {
        Intent quero = new Intent(contexto, Despertar.class).setAction(oQue).setData(Uri.fromParts("botao", onde, acao));
        return PendingIntent.getBroadcast(contexto, 0, quero, PendingIntent.FLAG_IMMUTABLE);
    }

    /** Uma frase por cima do que estiver na tela, que some sozinha ou com a seguinte: quem toca várias vezes não espera uma fila delas. */
    static void deRelance(Context contexto, String frase) {
        new Handler(Looper.getMainLooper()).post(() -> {
            if (relance != null) relance.cancel();
            relance = Toast.makeText(contexto.getApplicationContext(), frase, Toast.LENGTH_LONG);
            relance.show();
        });
    }
}
