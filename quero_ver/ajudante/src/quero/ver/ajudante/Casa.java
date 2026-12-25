package quero.ver.ajudante;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import org.json.JSONException;
import org.json.JSONObject;

/** A conversa com o servidor do Quero Ver (servidor/ajudante.js). */
final class Casa {
    /** O servidor não quis: o convite venceu ou o ajudante foi desligado por lá. */
    static final class Recusou extends IOException {
        final int porque;

        Recusou(int porque) {
            super("o servidor recusou: " + porque);
            this.porque = porque;
        }
    }

    /** Curta: o toque num aviso tem poucos segundos para terminar, e uma olhada perdida vai junto com a seguinte. */
    private static final int ESPERA = 8_000;

    private Casa() {}

    /** Troca o convite pelo passe do ajudante. O `antigo` é o de quem já estava ligado, que deixa de valer; vazio é ninguém. */
    static String ligar(String casa, String antigo, String convite, String nome) throws IOException, JSONException {
        return pedir(casa, antigo, "ligar", new JSONObject().put("convite", convite).put("nome", nome)).getString("passe");
    }

    static JSONObject pedir(String casa, String passe, String oQue, JSONObject corpo) throws IOException, JSONException {
        HttpURLConnection ligacao = (HttpURLConnection) new URL(casa + "/api/ajudante/" + oQue).openConnection();
        try {
            ligacao.setConnectTimeout(ESPERA);
            ligacao.setReadTimeout(ESPERA);
            ligacao.setInstanceFollowRedirects(false);
            ligacao.setRequestProperty("Content-Type", "application/json");
            ligacao.setRequestProperty("User-Agent", "quero-ver-ajudante");
            if (!passe.isEmpty()) ligacao.setRequestProperty("Authorization", "Bearer " + passe);
            ligacao.setDoOutput(true);
            ligacao.getOutputStream().write(corpo.toString().getBytes(StandardCharsets.UTF_8));
            int resposta = ligacao.getResponseCode();
            if (resposta != HttpURLConnection.HTTP_OK) throw new Recusou(resposta);
            return new JSONObject(tudo(ligacao.getInputStream()));
        } finally {
            ligacao.disconnect();
        }
    }

    private static String tudo(InputStream entrada) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        byte[] pedaco = new byte[8192];
        for (int n = entrada.read(pedaco); n >= 0; n = entrada.read(pedaco)) bytes.write(pedaco, 0, n);
        return bytes.toString("UTF-8");
    }
}
