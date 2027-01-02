package quero.ver.tocador;

import android.app.Activity;
import android.content.Intent;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioTrack;
import android.media.MediaMetadata;
import android.media.session.MediaSession;
import android.media.session.PlaybackState;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.KeyEvent;
import android.webkit.WebView;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * Toca o que vier no pedido, com o `titulo` e o `mais` escritos na tela, e diz ao Android o que é, com a `posicao` e a `duracao` em
 * segundos e a `pausa`. Como o tocador de um streaming, atende às teclas de pausar, de tocar, de voltar e de avançar e, no fim do vídeo,
 * para nele. O `calado`, como o aplicativo de alguns, não diz nada, nem atende a elas, e o que é uma `pagina` da internet por dentro, como
 * o de outros, escreve nela. Aberto por um endereço, https://tocador.example/ver?titulo=…&duracao=…, toca desde o começo. As teclas do
 * controle que chegam a ele ficam no registro da TV.
 */
public final class Tocador extends Activity {
    /** Quanto ele anda a cada toque no voltar ou no avançar. */
    private static final long PULO = 30_000;

    /** Null é o calado. */
    private MediaSession sessao;
    private AudioTrack som;
    private final Handler relogio = new Handler(Looper.getMainLooper());
    /** Em que ponto do vídeo ele estava na hora `desde`, a do aparelho, e de quanto o vídeo é, em milissegundos. */
    private long ponto;
    private long desde;
    private long duracao;
    private boolean tocando;

    @Override protected void onCreate(Bundle antes) {
        super.onCreate(antes);
        LinearLayout tela = new LinearLayout(this);
        tela.setOrientation(LinearLayout.VERTICAL);
        for (int nome : new int[] {android.R.id.title, android.R.id.summary}) {
            TextView escrito = new TextView(this);
            escrito.setId(nome);
            tela.addView(escrito);
        }
        setContentView(tela);
        if (!getIntent().getBooleanExtra("calado", false)) {
            sessao = new MediaSession(this, "tocador");
            sessao.setCallback(new MediaSession.Callback() {
                @Override public void onPlay() {
                    ficar(PlaybackState.STATE_PLAYING);
                }

                @Override public void onPause() {
                    ficar(PlaybackState.STATE_PAUSED);
                }

                @Override public void onFastForward() {
                    pular(PULO);
                }

                @Override public void onRewind() {
                    pular(-PULO);
                }
            });
        }
        som = new AudioTrack.Builder()
                .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build())
                .setAudioFormat(new AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT).setSampleRate(8000).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
                .setTransferMode(AudioTrack.MODE_STATIC).setBufferSizeInBytes(16000).build();
        som.write(new byte[16000], 0, 16000);
        som.setLoopPoints(0, 8000, -1);
        onNewIntent(getIntent());
    }

    @Override protected void onNewIntent(Intent pedido) {
        super.onNewIntent(pedido);
        Uri endereco = pedido.getData();
        if (endereco != null) pedido.putExtra("titulo", endereco.getQueryParameter("titulo")).putExtra("duracao", Integer.parseInt(endereco.getQueryParameter("duracao"))).putExtra("posicao", 0);
        if (pedido.getBooleanExtra("pagina", false)) {
            WebView pagina = new WebView(this);
            setContentView(pagina);
            pagina.loadDataWithBaseURL(null, "<h1>" + pedido.getStringExtra("titulo") + "</h1><p>" + pedido.getStringExtra("mais") + "</p>", "text/html", "utf-8", null);
        } else {
            this.<TextView>findViewById(android.R.id.title).setText(pedido.getStringExtra("titulo"));
            this.<TextView>findViewById(android.R.id.summary).setText(pedido.getStringExtra("mais"));
        }
        duracao = pedido.getIntExtra("duracao", 3000) * 1000L;
        if (sessao != null) sessao.setMetadata(new MediaMetadata.Builder()
                .putString(MediaMetadata.METADATA_KEY_TITLE, pedido.getStringExtra("titulo"))
                .putString(MediaMetadata.METADATA_KEY_DISPLAY_TITLE, pedido.getStringExtra("titulo"))
                .putString(MediaMetadata.METADATA_KEY_DISPLAY_SUBTITLE, pedido.getStringExtra("mais"))
                .putLong(MediaMetadata.METADATA_KEY_DURATION, duracao)
                .build());
        tocando = false;
        ponto = pedido.getIntExtra("posicao", 60) * 1000L;
        ficar(pedido.getBooleanExtra("pausa", false) ? PlaybackState.STATE_PAUSED : PlaybackState.STATE_PLAYING);
    }

    @Override public boolean dispatchKeyEvent(KeyEvent tecla) {
        if (tecla.getAction() == KeyEvent.ACTION_DOWN) Log.i("tocador", KeyEvent.keyCodeToString(tecla.getKeyCode()));
        return super.dispatchKeyEvent(tecla);
    }

    /** Anda este tanto no vídeo, e continua tocando ou em pausa, como estava. */
    private void pular(long quanto) {
        int estado = tocando ? PlaybackState.STATE_PLAYING : PlaybackState.STATE_PAUSED;
        ficar(estado);
        ponto = Math.max(0, Math.min(duracao, ponto + quanto));
        ficar(estado);
    }

    /** Toca, pausa ou para no ponto em que está, e o diz ao Android. O que toca chega ao fim sozinho. */
    private void ficar(int estado) {
        long agora = SystemClock.elapsedRealtime();
        if (tocando) ponto = Math.min(duracao, ponto + agora - desde);
        desde = agora;
        tocando = estado == PlaybackState.STATE_PLAYING;
        if (tocando) som.play();
        else som.pause();
        relogio.removeCallbacksAndMessages(null);
        if (tocando) relogio.postDelayed(() -> ficar(PlaybackState.STATE_STOPPED), duracao - ponto);
        if (sessao == null) return;
        sessao.setPlaybackState(new PlaybackState.Builder()
                .setState(estado, ponto, tocando ? 1 : 0)
                .setActions(PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_PLAY_PAUSE | PlaybackState.ACTION_SEEK_TO
                        | PlaybackState.ACTION_REWIND | PlaybackState.ACTION_FAST_FORWARD)
                .build());
        sessao.setActive(true);
    }

    @Override protected void onDestroy() {
        relogio.removeCallbacksAndMessages(null);
        som.release();
        if (sessao != null) sessao.release();
        super.onDestroy();
    }
}
