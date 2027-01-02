package quero.ver.ajudante.tv;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.Closeable;
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Base64;
import org.json.JSONException;
import org.json.JSONObject;

/** Uma conversa por WebSocket (RFC 6455), o jeito de a LG e a Samsung falarem na rede: recados em JSON, que vão e vêm na mesma ligação. */
final class Conversa implements Closeable {
    private static final int CONTINUA = 0;
    private static final int TEXTO = 1;
    private static final int FIM = 8;
    private static final int PING = 9;
    private static final int PONG = 10;
    /** A lista dos aplicativos da TV é o maior recado, e não chega perto disto. */
    private static final int MAIOR = 8 << 20;
    private static final int LINHAS_DO_COMECO = 60;

    private final SecureRandom sorte = new SecureRandom();
    private final Socket tv;
    private final DataInputStream entrada;

    /** Começa a conversa numa ligação já feita com a TV, que é fechada se ela não quiser conversar. */
    Conversa(Socket tv, String caminho) throws IOException {
        this.tv = tv;
        entrada = new DataInputStream(new BufferedInputStream(tv.getInputStream()));
        try {
            comecar(caminho);
        } catch (IOException e) {
            tv.close();
            throw e;
        }
    }

    private void comecar(String caminho) throws IOException {
        byte[] chave = new byte[16];
        sorte.nextBytes(chave);
        String pedido = "GET " + caminho + " HTTP/1.1\r\n"
                + "Host: " + tv.getInetAddress().getHostAddress() + ":" + tv.getPort() + "\r\n"
                + "Upgrade: websocket\r\nConnection: Upgrade\r\n"
                + "Sec-WebSocket-Key: " + Base64.getEncoder().encodeToString(chave) + "\r\nSec-WebSocket-Version: 13\r\n\r\n";
        tv.getOutputStream().write(pedido.getBytes(StandardCharsets.US_ASCII));
        String comeco = linha(entrada);
        if (!comeco.matches("HTTP/1\\.\\d 101\\b.*")) throw new IOException("a TV não quis conversar: " + comeco);
        for (int i = 0; !linha(entrada).isEmpty(); i++) if (i > LINHAS_DO_COMECO) throw new IOException("a TV não para de se apresentar");
    }

    /** Uma linha do começo de uma resposta, sem o fim dela. */
    static String linha(DataInputStream entrada) throws IOException {
        StringBuilder linha = new StringBuilder();
        for (int letra = entrada.readUnsignedByte(); letra != '\n'; letra = entrada.readUnsignedByte()) {
            if (linha.length() > 4096) throw new IOException("linha grande demais");
            if (letra != '\r') linha.append((char) letra);
        }
        return linha.toString();
    }

    void mandar(JSONObject recado) throws IOException {
        mandar(recado.toString());
    }

    void mandar(String texto) throws IOException {
        mandar(TEXTO, texto.getBytes(StandardCharsets.UTF_8));
    }

    /**
     * O que vai para a TV vai embaralhado com quatro bytes sorteados, como a regra do WebSocket pede de quem liga. Um de cada vez: quem
     * lê o que ela manda também responde aos sinais dela.
     */
    private synchronized void mandar(int tipo, byte[] corpo) throws IOException {
        ByteArrayOutputStream quadro = new ByteArrayOutputStream();
        quadro.write(0x80 | tipo);
        if (corpo.length < 126) {
            quadro.write(0x80 | corpo.length);
        } else if (corpo.length <= 0xFFFF) {
            quadro.write(0x80 | 126);
            quadro.write(corpo.length >> 8);
            quadro.write(corpo.length);
        } else {
            quadro.write(0x80 | 127);
            for (int casa = 56; casa >= 0; casa -= 8) quadro.write((int) ((long) corpo.length >> casa));
        }
        byte[] mistura = new byte[4];
        sorte.nextBytes(mistura);
        quadro.write(mistura);
        for (int i = 0; i < corpo.length; i++) quadro.write(corpo[i] ^ mistura[i % 4]);
        tv.getOutputStream().write(quadro.toByteArray());
    }

    /** O próximo recado da TV. */
    JSONObject receber() throws IOException, JSONException {
        return new JSONObject(ouvir());
    }

    /** O mesmo, sem entendê-lo. */
    String ouvir() throws IOException {
        ByteArrayOutputStream recado = new ByteArrayOutputStream();
        while (true) {
            int cabeca = entrada.readUnsignedByte();
            long tamanho = entrada.readUnsignedByte() & 0x7F;
            if (tamanho == 126) tamanho = entrada.readUnsignedShort();
            else if (tamanho == 127) tamanho = entrada.readLong();
            if (tamanho < 0 || tamanho + recado.size() > MAIOR) throw new IOException("recado grande demais");
            byte[] corpo = new byte[(int) tamanho];
            entrada.readFully(corpo);
            int tipo = cabeca & 0x0F;
            if (tipo == FIM) throw new EOFException("a TV encerrou a conversa");
            if (tipo == PING) mandar(PONG, corpo);
            if (tipo != TEXTO && tipo != CONTINUA) continue;
            recado.write(corpo);
            if ((cabeca & 0x80) != 0) return new String(recado.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    /** Quanto esperar pelo próximo recado, ou 0 para esperar sem fim: a pergunta que ela faz na tela leva o tempo da pessoa. */
    void esperar(int milesimos) throws IOException {
        tv.setSoTimeout(milesimos);
    }

    @Override public void close() throws IOException {
        tv.close();
    }
}
