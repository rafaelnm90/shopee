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
import android.view.View;
import android.widget.RemoteViews;
import android.widget.Toast;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Tecla;

/**
 * Os avisos no celular. Os dizeres e os botões vêm prontos do servidor: {id, titulo, texto, botoes: [[rótulo, ação]], abrir}. O que fica à
 * vista pode trazer também o controle da TV, {tv, teclas: [{tecla, rotulo}]}, com um desenho para cada tecla.
 */
final class Avisos {
    /** O que fica à vista enquanto ele olha a TV. */
    static final int FIXO = 1;
    private static final int SOLTO = 2;
    private static final String OLHANDO = "olhando";
    private static final String MARCOU = "marcou";
    private static final String SAIU = "saiu";
    private static final String TROCOU = "trocou";
    private static final String VERSAO = "versao";
    private static final String PARADO = "parado";
    /** O lugar de cada tecla no aviso: a que toca, a que pausa e a que troca são a mesma, a do meio. */
    private static final Map<Tecla, Integer> LUGARES = Map.of(Tecla.VOLTAR, R.id.voltar, Tecla.TOCAR, R.id.meio, Tecla.PAUSAR, R.id.meio, Tecla.TROCAR, R.id.meio,
            Tecla.ADIANTAR, R.id.adiantar);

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
        JSONObject controle = aviso.optJSONObject("controle");
        if (controle != null) {
            fixo.setStyle(new Notification.DecoratedCustomViewStyle())
                    .setCustomContentView(comControle(contexto, R.layout.aviso_fechado, aviso, controle))
                    .setCustomBigContentView(comControle(contexto, R.layout.aviso_aberto, aviso, controle));
        }
        return fixo.build();
    }

    /**
     * Os dizeres e as teclas num destes dois desenhos do aviso. Os botões comuns de um aviso só têm letras, e só com ele aberto: as teclas
     * ficam à vista também com ele fechado.
     */
    private static RemoteViews comControle(Context contexto, int desenho, JSONObject aviso, JSONObject controle) {
        RemoteViews vista = new RemoteViews(contexto.getPackageName(), desenho);
        vista.setTextViewText(R.id.titulo, Pecas.semPartir(aviso.optString("titulo")));
        vista.setTextViewText(R.id.texto, Pecas.semPartir(aviso.optString("texto")));
        JSONArray teclas = controle.optJSONArray("teclas");
        for (int i = 0; teclas != null && i < teclas.length(); i++) {
            Tecla tecla = Tecla.de(teclas.optJSONObject(i).optString("tecla"));
            if (tecla == null) continue;
            int lugar = LUGARES.get(tecla);
            vista.setViewVisibility(lugar, View.VISIBLE);
            vista.setImageViewResource(lugar, Pecas.desenhoDa(tecla));
            vista.setContentDescription(lugar, teclas.optJSONObject(i).optString("rotulo"));
            vista.setOnClickPendingIntent(lugar, toque(contexto, Despertar.TECLA, controle.optString("tv"), tecla.nome()));
        }
        return vista;
    }

    static void mudarFixo(Context contexto, JSONObject aviso) {
        gerente(contexto).notify(FIXO, fixo(contexto, aviso));
    }

    static void mostrar(Context contexto, JSONArray avisos) {
        for (int i = 0; avisos != null && i < avisos.length(); i++) {
            JSONObject aviso = avisos.optJSONObject(i);
            String id = aviso.optString("id");
            gerente(contexto).notify(id, SOLTO, montar(contexto, MARCOU, id, aviso).setAutoCancel(true).build());
        }
    }

    /* Os que não vêm do servidor. */

    /** Ele não atende mais este ajudante. */
    static void desligado(Context contexto) {
        mostrar(contexto, new JSONArray().put(dizeres("desligado", "O ajudante foi desligado", "Para ligar de novo, abra o Quero Ver, vá em Ajustes e toque em Ligar o ajudante.")));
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
        PendingIntent abrir = PendingIntent.getActivity(contexto, 0, new Intent(contexto, Tela.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE);
        gerente(contexto).notify(id, SOLTO, montar(contexto, canal, id, dizeres(id, titulo, texto)).setContentIntent(abrir).setAutoCancel(true).build());
    }

    /** Com ele aberto, a tela já diz o que esses diziam. */
    static void tirarOsDoAjudante(Context contexto) {
        tirar(contexto, VERSAO);
        tirar(contexto, PARADO);
    }

    static void tirar(Context contexto, String id) {
        gerente(contexto).cancel(id, SOLTO);
    }

    private static JSONObject dizeres(String id, String titulo, String texto) {
        try {
            return new JSONObject().put("id", id).put("titulo", titulo).put("texto", texto);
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
                .setContentIntent(abrir(contexto, aviso.optString("abrir")));
        JSONArray botoes = aviso.optJSONArray("botoes");
        for (int i = 0; botoes != null && i < botoes.length(); i++) {
            JSONArray botao = botoes.optJSONArray(i);
            montado.addAction(new Notification.Action.Builder((Icon) null, botao.optString(0), toque(contexto, Despertar.BOTAO, id, botao.optString(1))).build());
        }
        return montado;
    }

    /** Abre o Quero Ver, na ficha do título quando o aviso é sobre um. */
    private static PendingIntent abrir(Context contexto, String onde) {
        Intent quero = new Intent(Intent.ACTION_VIEW, Uri.parse(new Guardado(contexto).casa() + "/" + onde)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        return PendingIntent.getActivity(contexto, 0, quero, PendingIntent.FLAG_IMMUTABLE);
    }

    /**
     * O toque no botão vai para o Despertar, com o `onde`, o aviso ou a TV. É pelo endereço que o Android sabe que cada botão é um pedido
     * diferente.
     */
    private static PendingIntent toque(Context contexto, String oQue, String onde, String acao) {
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
