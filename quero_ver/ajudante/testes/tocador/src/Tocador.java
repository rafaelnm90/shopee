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

/**
 * Diz ao Android que está tocando o que vier no pedido: `titulo`, `mais`, `posicao` e `duracao` em segundos, e `pausa`. Aberto por
 * um endereço, https://tocador.example/ver?titulo=…&duracao=…, toca desde o começo.
 */
public final class Tocador extends Activity {
    private MediaSession sessao;
    private AudioTrack som;

    @Override protected void onCreate(Bundle antes) {
        super.onCreate(antes);
        sessao = new MediaSession(this, "tocador");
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
        boolean pausa = pedido.getBooleanExtra("pausa", false);
        sessao.setMetadata(new MediaMetadata.Builder()
                .putString(MediaMetadata.METADATA_KEY_TITLE, pedido.getStringExtra("titulo"))
                .putString(MediaMetadata.METADATA_KEY_DISPLAY_TITLE, pedido.getStringExtra("titulo"))
                .putString(MediaMetadata.METADATA_KEY_DISPLAY_SUBTITLE, pedido.getStringExtra("mais"))
                .putLong(MediaMetadata.METADATA_KEY_DURATION, pedido.getIntExtra("duracao", 3000) * 1000L)
                .build());
        sessao.setPlaybackState(new PlaybackState.Builder()
                .setState(pausa ? PlaybackState.STATE_PAUSED : PlaybackState.STATE_PLAYING, pedido.getIntExtra("posicao", 60) * 1000L, pausa ? 0 : 1)
                .setActions(PlaybackState.ACTION_PLAY | PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_PLAY_PAUSE | PlaybackState.ACTION_SEEK_TO)
                .build());
        sessao.setActive(true);
        if (pausa) som.pause();
        else som.play();
    }

    @Override protected void onDestroy() {
        som.release();
        sessao.release();
        super.onDestroy();
    }
}
