package quero.ver.ajudante.tv;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.util.Map;
import javax.net.ssl.SSLSocket;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * O Google Cast, que a TV tem para receber vídeo do celular. Ele responde a quem estiver na rede de casa, sem código, e conta o
 * que está tocando nos aplicativos que deixam: o título, o episódio, se está em pausa e em que ponto.
 *
 * O protocolo é o da biblioteca PyChromecast (https://pypi.org/project/PyChromecast/).
 */
final class Cast {
    static final int PORTA = 8009;

    private static final String LIGACAO = "urn:x-cast:com.google.cast.tp.connection";
    private static final String TV = "urn:x-cast:com.google.cast.receiver";
    private static final String MIDIA = "urn:x-cast:com.google.cast.media";
    private static final int MAIOR = 1 << 20;
    /** Entre o pedido e a resposta, a TV pode mandar outros recados. */
    private static final int MAIS_RECADOS = 20;

    private final DataInputStream entrada;
    private final DataOutputStream saida;

    private Cast(SSLSocket tv) throws IOException {
        entrada = new DataInputStream(new BufferedInputStream(tv.getInputStream()));
        saida = new DataOutputStream(tv.getOutputStream());
    }

    /** Junta à `vista` o que o Cast souber e, ao `cru`, o que ele respondeu. */
    static void olhar(Rede rede, Identidade identidade, String endereco, Map<String, Object> vista, JSONObject cru) throws IOException, JSONException {
        try (SSLSocket tv = identidade.ligar(rede, endereco, PORTA)) {
            Cast cast = new Cast(tv);
            JSONObject app = naFrente(cast.perguntar("receiver-0", TV, "RECEIVER_STATUS"));
            if (app == null) return;
            app.remove("iconUrl");
            cru.put("aplicativo", app);
            vista.put("nome", app.optString("displayName"));
            if (!String.valueOf(app.optJSONArray("namespaces")).contains(MIDIA)) return;
            JSONObject midia = primeiro(cast.perguntar(app.getString("transportId"), MIDIA, "MEDIA_STATUS").optJSONArray("status"));
            if (midia == null) return;
            JSONObject video = midia.optJSONObject("media");
            JSONObject sobre = video == null ? null : video.optJSONObject("metadata");
            if (sobre != null) sobre.remove("images");
            cru.put("tocando", midia);
            contar(midia, video == null ? new JSONObject() : video, sobre == null ? new JSONObject() : sobre, vista);
        }
    }

    /** O aplicativo que recebe o Cast, fora a tela de descanso. */
    private static JSONObject naFrente(JSONObject resposta) throws JSONException {
        JSONArray apps = resposta.getJSONObject("status").optJSONArray("applications");
        for (int i = 0; apps != null && i < apps.length(); i++) if (!apps.getJSONObject(i).optBoolean("isIdleScreen")) return apps.getJSONObject(i);
        return null;
    }

    private static JSONObject primeiro(JSONArray lista) {
        return lista == null ? null : lista.optJSONObject(0);
    }

    private static void contar(JSONObject midia, JSONObject video, JSONObject sobre, Map<String, Object> vista) {
        switch (midia.optString("playerState")) {
            case "PLAYING", "BUFFERING" -> vista.put("tocando", true);
            case "PAUSED" -> vista.put("tocando", false);
            default -> {}
        }
        String serie = sobre.optString("seriesTitle");
        vista.put("titulo", serie.isEmpty() ? sobre.optString("title") : serie);
        vista.put("mais", serie.isEmpty() ? sobre.optString("subtitle") : sobre.optString("title"));
        if (sobre.optInt("season") > 0 && sobre.optInt("episode") > 0) {
            vista.put("temporada", sobre.optInt("season"));
            vista.put("episodio", sobre.optInt("episode"));
        }
        if (video.optDouble("duration", 0) > 0) {
            vista.put("posicao", Math.round(midia.optDouble("currentTime", 0) * 1000));
            vista.put("duracao", Math.round(video.optDouble("duration") * 1000));
        }
    }

    /** Pergunta como está a TV (`receiver-0`) ou o aplicativo aberto nela, e espera a resposta do tipo pedido. */
    private JSONObject perguntar(String aQuem, String assunto, String resposta) throws IOException, JSONException {
        mandar(aQuem, LIGACAO, new JSONObject().put("type", "CONNECT"));
        mandar(aQuem, assunto, new JSONObject().put("type", "GET_STATUS").put("requestId", 1));
        for (int i = 0; i < MAIS_RECADOS; i++) {
            int tamanho = entrada.readInt();
            if (tamanho < 0 || tamanho > MAIOR) throw new IOException("mensagem grande demais");
            byte[] corpo = new byte[tamanho];
            entrada.readFully(corpo);
            JSONObject veio = new JSONObject(Mensagem.ler(corpo).texto(6));
            if (veio.optString("type").equals(resposta)) return veio;
        }
        throw new IOException("sem " + resposta);
    }

    private void mandar(String aQuem, String assunto, JSONObject recado) throws IOException {
        byte[] corpo = new Mensagem().com(1, 0).com(2, "sender-0").com(3, aQuem).com(4, assunto).com(5, 0).com(6, recado.toString()).bytes();
        saida.writeInt(corpo.length);
        saida.write(corpo);
        saida.flush();
    }
}
