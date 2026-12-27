package quero.ver.ajudante;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.util.Base64;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Arrays;

/** A foto da tela da TV (tv/Tv.java) como o servidor a recebe (servidor/foto.js): leve, em letras, e só quando há algo para ler nela. */
final class Foto {
    /** Em pontos. É a que a LG já dá, e nela se leem até as letras miúdas. */
    private static final int LARGURA = 960;
    private static final int QUALIDADE = 80;
    /** Os nomes e os tempos são claros. Menos pontos claros que os de uma palavra, e a foto não tem o que ler. */
    private static final int CLARO = 70;
    private static final int UMA_PALAVRA = 60;

    private Foto() {}

    /** A foto em base64. Null é a que veio preta: é como a TV mostra o vídeo que o streaming protege, sem os controles por cima. */
    static String paraLer(byte[] bytes) throws IOException {
        Bitmap foto = BitmapFactory.decodeByteArray(bytes, 0, bytes.length);
        if (foto == null) throw new IOException("o que a TV mandou não é uma foto: " + bytes.length + " bytes");
        if (foto.getWidth() > LARGURA) foto = Bitmap.createScaledBitmap(foto, LARGURA, foto.getHeight() * LARGURA / foto.getWidth(), true);
        if (preta(foto)) return null;
        ByteArrayOutputStream jpg = new ByteArrayOutputStream();
        foto.compress(Bitmap.CompressFormat.JPEG, QUALIDADE, jpg);
        return Base64.encodeToString(jpg.toByteArray(), Base64.NO_WRAP);
    }

    private static boolean preta(Bitmap foto) {
        int[] pontos = new int[foto.getWidth() * foto.getHeight()];
        foto.getPixels(pontos, 0, foto.getWidth(), 0, 0, foto.getWidth(), foto.getHeight());
        return Arrays.stream(pontos).filter(Foto::claro).limit(UMA_PALAVRA).count() < UMA_PALAVRA;
    }

    private static boolean claro(int ponto) {
        return Math.max(Color.red(ponto), Math.max(Color.green(ponto), Color.blue(ponto))) > CLARO;
    }
}
