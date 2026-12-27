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
        return pedir(casa, passe, oQue, corpo, ESPERA);
    }

    /** O mesmo, com quanto esperar pela resposta, em milissegundos: há pedidos em que o servidor demora de propósito. */
    static JSONObject pedir(String casa, String passe, String oQue, JSONObject corpo, int espera) throws IOException, JSONException {
        HttpURLConnection ligacao = chamar(casa, passe, oQue);
        ligacao.setReadTimeout(espera);
        try {
            ligacao.setRequestProperty("Content-Type", "application/json");
            ligacao.setDoOutput(true);
            ligacao.getOutputStream().write(corpo.toString().getBytes(StandardCharsets.UTF_8));
            return new JSONObject(new String(resposta(ligacao), StandardCharsets.UTF_8));
        } finally {
            ligacao.disconnect();
        }
    }

    /** O ajudante numa versão depois da `tem`, se houver, ou null. */
    static Atualizacao versaoNova(String casa, String passe, int tem) throws IOException {
        HttpURLConnection ligacao = chamar(casa, passe, "novo?tem=" + tem);
        try {
            if (ligacao.getResponseCode() == HttpURLConnection.HTTP_NO_CONTENT) return null;
            return new Atualizacao(ligacao.getHeaderFieldInt("x-versao", 0), resposta(ligacao));
        } finally {
            ligacao.disconnect();
        }
    }

    private static HttpURLConnection chamar(String casa, String passe, String oQue) throws IOException {
        HttpURLConnection ligacao = (HttpURLConnection) new URL(casa + "/api/ajudante/" + oQue).openConnection();
        ligacao.setConnectTimeout(ESPERA);
        ligacao.setReadTimeout(ESPERA);
        ligacao.setInstanceFollowRedirects(false);
        ligacao.setRequestProperty("User-Agent", "quero-ver-ajudante");
        if (!passe.isEmpty()) ligacao.setRequestProperty("Authorization", "Bearer " + passe);
        return ligacao;
    }

    private static byte[] resposta(HttpURLConnection ligacao) throws IOException {
        int resposta = ligacao.getResponseCode();
        if (resposta != HttpURLConnection.HTTP_OK) throw new Recusou(resposta);
        InputStream entrada = ligacao.getInputStream();
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        byte[] pedaco = new byte[8192];
        for (int n = entrada.read(pedaco); n >= 0; n = entrada.read(pedaco)) bytes.write(pedaco, 0, n);
        return bytes.toByteArray();
    }
}
