package quero.ver.ajudante;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.drawable.Icon;
import android.media.MediaMetadata;
import android.media.session.MediaSession;
import android.media.session.PlaybackState;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Tecla;

/**
 * O controle da TV no alto das notificações do celular, no lugar do tocador de música do Android: fica acima das outras e aparece também na
 * tela bloqueada, e quem o esconde com o dedo o tem de volta quando acende a tela. O que ele mostra vem pronto do servidor
 * (servidor/no_alto.js), {tv, titulo, texto, teclas, outros, posicao, duracao, capa, abrir}, e quem o põe à vista é o Olheiro.
 *
 * Do Android 13 em diante, os botões são os da sessão de mídia; antes dele, e no celular que os desenha de outro jeito, os do próprio aviso.
 * Uns e outros fazem o mesmo. As horas daqui são as do SystemClock.elapsedRealtime.
 */
final class Controle {
    private static final String CANAL = "controle";
    private static final Map<String, Integer> DESENHOS = Map.of("pular", R.drawable.pular, "nao-sou-eu", R.drawable.nao_sou_eu, "tirar", R.drawable.tirar);
    /** O lugar, entre as teclas, da que pausa, toca ou troca uma coisa pela outra. */
    private static final int DO_MEIO = 1;
    private static final long O_QUE_ATENDE = PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_PLAY_PAUSE | PlaybackState.ACTION_REWIND
            | PlaybackState.ACTION_FAST_FORWARD;
    private static final long DE_TROCAR_DE_MUSICA = PlaybackState.ACTION_SKIP_TO_PREVIOUS | PlaybackState.ACTION_SKIP_TO_NEXT;
    /**
     * O Android tira do alto o tocador que passa dez minutos em pausa, e o esconde de quem passa o dedo nele para o lado. Volta a mostrá-lo
     * quando ele muda entre tocar e a pausa: em pausa, ele se renova de tanto em tanto tempo, dizendo por um instante que toca.
     */
    private static final long RENOVAR = 4 * 60_000;
    private static final long RENOVANDO = 150;
    private static final String IMAGENS = "https://image.tmdb.org/";
    private static final int ESPERA_DA_IMAGEM = 8000;

    private interface Lugar {
        /** O botão que não é uma tecla da TV vem sem a `tecla`, e quem sabe o que a `acao` dele faz é o servidor. */
        void por(int desenho, String rotulo, String acao, Tecla tecla);
    }

    private final Context contexto;
    private final Handler principal = new Handler(Looper.getMainLooper());
    /**
     * As setas vão como botões próprios dele, com o desenho das do controle. Nos celulares da Xiaomi, que são também os Redmi e os POCO, só
     * aparecem ao lado do play, pelo que contam os donos deles, os do Android, de trocar de música: as setas são esses.
     */
    private final boolean setasDoAndroid = "Xiaomi".equalsIgnoreCase(Build.MANUFACTURER);
    /** Null é ele não estar à vista. */
    private MediaSession sessao;
    private JSONObject este;
    private boolean tocando;
    /** O ponto do que passa, em milésimos de segundo, e a hora em que era esse. */
    private long ponto;
    private long pontoEm;
    /** Quando a pessoa tocou na tecla do meio por último e quando começou a pausa que o Android está contando. */
    private long tocouEm;
    private long pausaDesde;
    private Bitmap capa;
    private String capaDe = "";

    Controle(Context contexto) {
        this.contexto = contexto;
    }

    /** Passa a mostrar isto, que veio da olhada começada a esta hora, e devolve o aviso em que ele fica. */
    synchronized Notification mostrar(JSONObject novo, long olhou) {
        if (sessao == null) comecar();
        este = novo;
        // A olhada de antes do último toque ainda não sabe dele.
        if (olhou >= tocouEm) {
            tocando = doMeio() == Tecla.PAUSAR || (doMeio() == Tecla.TROCAR && !Vigia.pausou(novo.optString("tv")));
            ponto = novo.isNull("posicao") ? PlaybackState.PLAYBACK_POSITION_UNKNOWN : novo.optLong("posicao");
            pontoEm = olhou;
        }
        String imagem = novo.isNull("capa") ? "" : novo.optString("capa");
        if (!imagem.equals(capaDe)) {
            capa = null;
            capaDe = imagem;
            if (imagem.startsWith(IMAGENS) || new Guardado(contexto).deTeste()) new Thread(() -> buscar(imagem), "capa").start();
        }
        contar();
        return aviso();
    }

    /** A tela do celular apagou: se a pessoa o escondeu com o dedo, ele está lá quando ela a acender. */
    synchronized void reaparecer() {
        if (sessao != null) renovar();
    }

    /** Ele sai do alto. */
    synchronized void soltar() {
        if (sessao == null) return;
        sessao.release();
        sessao = null;
        capa = null;
        capaDe = "";
    }

    private void comecar() {
        NotificationChannel canal = new NotificationChannel(CANAL, "Controle da TV", NotificationManager.IMPORTANCE_DEFAULT);
        canal.setSound(null, null);
        canal.enableVibration(false);
        contexto.getSystemService(NotificationManager.class).createNotificationChannel(canal);
        sessao = new MediaSession(contexto, "controle da TV");
        sessao.setCallback(new Toques(), principal);
        sessao.setActive(true);
        pausaDesde = SystemClock.elapsedRealtime();
    }

    /** Passa por cada botão, na ordem em que aparecem. O que esta versão não sabe desenhar fica de fora. */
    private void cadaBotao(Lugar lugar) {
        JSONArray teclas = este.optJSONArray("teclas");
        for (int i = 0; i < teclas.length(); i++) {
            Tecla tecla = Tecla.de(teclas.optJSONObject(i).optString("tecla"));
            lugar.por(Pecas.desenhoDa(tecla), teclas.optJSONObject(i).optString("rotulo"), tecla.nome(), tecla);
        }
        JSONArray outros = este.optJSONArray("outros");
        for (int i = 0; i < outros.length(); i++) {
            JSONObject outro = outros.optJSONObject(i);
            Integer desenho = DESENHOS.get(outro.optString("desenho"));
            if (desenho != null) lugar.por(desenho, outro.optString("rotulo"), outro.optString("acao"), null);
        }
    }

    private Tecla doMeio() {
        return Tecla.de(este.optJSONArray("teclas").optJSONObject(DO_MEIO).optString("tecla"));
    }

    /** Conta ao Android como ele está: é isso que aparece. */
    private void contar() {
        MediaMetadata.Builder dizeres = new MediaMetadata.Builder()
                .putString(MediaMetadata.METADATA_KEY_TITLE, Pecas.semPartir(este.optString("titulo")))
                .putString(MediaMetadata.METADATA_KEY_ARTIST, Pecas.semPartir(este.optString("texto")))
                .putLong(MediaMetadata.METADATA_KEY_DURATION, este.isNull("duracao") ? -1 : este.optLong("duracao"));
        if (capa != null) dizeres.putBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART, capa);
        sessao.setMetadata(dizeres.build());
        sessao.setSessionActivity(Avisos.abrir(contexto, este));
        sessao.setPlaybackState(estado(tocando));
        long agora = SystemClock.elapsedRealtime();
        if (tocando) pausaDesde = agora;
        else if (agora - pausaDesde > RENOVAR) renovar();
    }

    private void renovar() {
        pausaDesde = SystemClock.elapsedRealtime();
        sessao.setPlaybackState(estado(!tocando));
        principal.postDelayed(this::renovou, RENOVANDO);
    }

    private synchronized void renovou() {
        if (sessao != null) sessao.setPlaybackState(estado(tocando));
    }

    private PlaybackState estado(boolean comoTocando) {
        PlaybackState.Builder estado = new PlaybackState.Builder().setActions(setasDoAndroid ? O_QUE_ATENDE | DE_TROCAR_DE_MUSICA : O_QUE_ATENDE)
                .setState(comoTocando ? PlaybackState.STATE_PLAYING : PlaybackState.STATE_PAUSED, ponto, tocando ? 1 : 0, pontoEm);
        cadaBotao((desenho, rotulo, acao, tecla) -> {
            if (tecla == null || (tecla.anda() && !setasDoAndroid)) estado.addCustomAction(acao, rotulo, desenho);
        });
        return estado.build();
    }

    private Notification aviso() {
        Notification.Builder aviso = new Notification.Builder(contexto, CANAL)
                .setSmallIcon(R.drawable.aviso)
                .setColor(contexto.getColor(R.color.parede))
                .setContentTitle(Pecas.semPartir(este.optString("titulo")))
                .setContentText(Pecas.semPartir(este.optString("texto")))
                .setLargeIcon(capa)
                .setContentIntent(Avisos.abrir(contexto, este))
                .setCategory(Notification.CATEGORY_TRANSPORT)
                .setVisibility(Notification.VISIBILITY_PUBLIC)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setShowWhen(false)
                .setStyle(new Notification.MediaStyle().setMediaSession(sessao.getSessionToken()).setShowActionsInCompactView(0, 1, 2));
        if (Build.VERSION.SDK_INT >= 31) aviso.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        String tv = este.optString("tv");
        cadaBotao((desenho, rotulo, acao, tecla) -> {
            Icon icone = Icon.createWithResource(contexto, desenho);
            aviso.addAction(new Notification.Action.Builder(icone, rotulo, Avisos.toque(contexto, tecla == null ? Despertar.BOTAO : Despertar.TECLA, tv, acao)).build());
        });
        return aviso.build();
    }

    /** Os toques nos botões da sessão, e nos de um fone ou relógio que a comande. */
    private final class Toques extends MediaSession.Callback {
        @Override public void onPlay() {
            trocar(true);
        }

        @Override public void onPause() {
            trocar(false);
        }

        @Override public void onRewind() {
            atender(Tecla.VOLTAR.nome());
        }

        @Override public void onFastForward() {
            atender(Tecla.ADIANTAR.nome());
        }

        @Override public void onSkipToPrevious() {
            onRewind();
        }

        @Override public void onSkipToNext() {
            onFastForward();
        }

        @Override public void onCustomAction(String acao, Bundle nada) {
            atender(acao);
        }
    }

    private synchronized void atender(String acao) {
        String tv = este.optString("tv");
        Tecla tecla = Tecla.de(acao);
        new Thread(() -> {
            if (tecla != null) {
                Despertar.apertou(contexto, tv, tecla);
            } else {
                Despertar.tocou(contexto, tv, acao);
                Olheiro.ja();
            }
        }, "toque").start();
    }

    /** O tocar e o pausar já aparecem aqui, sem esperar a TV. A olhada de depois diz como ela ficou. */
    private synchronized void trocar(boolean toca) {
        if (sessao == null) return;
        long agora = SystemClock.elapsedRealtime();
        if (tocando && ponto >= 0) ponto += agora - pontoEm;
        pontoEm = agora;
        tocouEm = agora;
        tocando = toca;
        contar();
        String tv = este.optString("tv");
        Tecla tecla = doMeio() == Tecla.TROCAR ? Tecla.TROCAR : toca ? Tecla.TOCAR : Tecla.PAUSAR;
        new Thread(() -> {
            if (Vigia.apertar(contexto, tv, tecla)) Olheiro.ja();
        }, "toque").start();
    }

    /** Traz a imagem do título, que entra quando chega. */
    private void buscar(String imagem) {
        Bitmap veio = null;
        boolean deNovo = false;
        try {
            HttpURLConnection ligacao = (HttpURLConnection) new URL(imagem).openConnection();
            ligacao.setConnectTimeout(ESPERA_DA_IMAGEM);
            ligacao.setReadTimeout(ESPERA_DA_IMAGEM);
            try (InputStream entrada = ligacao.getInputStream()) {
                veio = BitmapFactory.decodeStream(entrada);
            } finally {
                ligacao.disconnect();
            }
        } catch (FileNotFoundException e) {
            Log.w(Vigia.REGISTRO, "esta imagem não existe: " + e);
        } catch (IOException e) {
            // Sem internet: fica para a próxima olhada.
            Log.w(Vigia.REGISTRO, "sem a imagem do título: " + e);
            deNovo = true;
        }
        synchronized (this) {
            if (sessao == null || !imagem.equals(capaDe)) return;
            if (deNovo) capaDe = "";
            if (veio == null) return;
            capa = veio;
            contar();
            contexto.getSystemService(NotificationManager.class).notify(Avisos.FIXO, aviso());
        }
    }
}
