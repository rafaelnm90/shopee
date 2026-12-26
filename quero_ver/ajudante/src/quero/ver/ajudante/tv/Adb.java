package quero.ver.ajudante.tv;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.Closeable;
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;

/**
 * Uma conversa com a depuração do Android, por onde a Fire TV responde: cada comando abre um canal, e o que ele escreve volta
 * por ali. Ela só atende quem a pessoa aceitou na tela, e o reconhece pela chave da Identidade.
 *
 * O protocolo é o da biblioteca adb-shell (https://pypi.org/project/adb-shell/).
 */
final class Adb implements Closeable {
    private static final int APRESENTAR = letras("CNXN");
    private static final int PROVAR = letras("AUTH");
    private static final int ABRIR = letras("OPEN");
    private static final int CERTO = letras("OKAY");
    private static final int ESCREVER = letras("WRTE");
    private static final int FECHAR = letras("CLSE");

    private static final int ASSINATURA = 2;
    private static final int CHAVE = 3;
    private static final int VERSAO = 0x01000000;
    private static final int MAIOR_RECADO = 256 * 1024;
    private static final int MAIOR_RESPOSTA = 4 << 20;
    private static final int CABECA = 24;
    private static final int ESPERA = 10_000;
    /** A pergunta fica na tela da TV até a pessoa responder. */
    private static final int ESPERA_DO_SIM = 120_000;

    private final Socket tv;
    private final DataInputStream entrada;
    private int canais;

    private Adb(Socket tv) throws IOException {
        this.tv = tv;
        entrada = new DataInputStream(new BufferedInputStream(tv.getInputStream()));
        tv.setSoTimeout(ESPERA);
    }

    /**
     * Começa a conversa numa ligação já feita. Sem o `perguntou`, só com a TV que já conhece este celular; com ele, que é chamado
     * quando a pergunta aparece na tela dela, null é o não.
     */
    static Adb comecar(Socket tv, Identidade identidade, Runnable perguntou) throws IOException {
        Adb adb = new Adb(tv);
        try {
            if (adb.entrar(identidade, perguntou)) return adb;
            adb.close();
            return null;
        } catch (IOException e) {
            adb.close();
            throw e;
        } catch (GeneralSecurityException e) {
            adb.close();
            throw new IOException(e);
        }
    }

    private boolean entrar(Identidade identidade, Runnable perguntou) throws IOException, GeneralSecurityException {
        mandar(APRESENTAR, VERSAO, MAIOR_RECADO, "host::\0".getBytes(StandardCharsets.US_ASCII));
        Recado veio = receber();
        if (veio.tipo == PROVAR) {
            mandar(PROVAR, ASSINATURA, 0, identidade.assinarSorteio(veio.corpo));
            veio = receber();
        }
        // Um segundo sorteio é o jeito de ela dizer que não conhece quem assinou. A chave é o que a faz perguntar à pessoa.
        if (veio.tipo == PROVAR) {
            if (perguntou == null) throw new Tv.NaoConhece(null);
            mandar(PROVAR, CHAVE, 0, (identidade.chaveDoAdb() + " Quero Ver\0").getBytes(StandardCharsets.UTF_8));
            perguntou.run();
            tv.setSoTimeout(ESPERA_DO_SIM);
            try {
                veio = receber();
            } catch (SocketTimeoutException | EOFException e) {
                return false;
            }
            tv.setSoTimeout(ESPERA);
        }
        if (veio.tipo != APRESENTAR) throw new IOException("a TV respondeu outra coisa");
        return true;
    }

    /** O que o comando escreve na TV, com um "\n" no fim de cada linha. */
    String rodar(String comando) throws IOException {
        return rodar(comando, ESPERA);
    }

    /** O mesmo, com o comando que pode ficar calado mais tempo, em milésimos de segundo. */
    String rodar(String comando, int espera) throws IOException {
        tv.setSoTimeout(espera);
        int canal = ++canais;
        ByteArrayOutputStream escrito = new ByteArrayOutputStream();
        mandar(ABRIR, canal, 0, ("shell:" + comando + "\0").getBytes(StandardCharsets.UTF_8));
        while (true) {
            Recado veio = receber();
            if (veio.para != canal) continue;
            if (veio.tipo == FECHAR) return new String(escrito.toByteArray(), StandardCharsets.UTF_8).replace("\r", "");
            if (veio.tipo != ESCREVER) continue;
            if (escrito.size() + veio.corpo.length > MAIOR_RESPOSTA) throw new IOException("resposta grande demais");
            escrito.write(veio.corpo);
            mandar(CERTO, canal, veio.de, new byte[0]);
        }
    }

    private static final class Recado {
        int tipo;
        int de;
        int para;
        byte[] corpo;
    }

    private void mandar(int tipo, int de, int para, byte[] corpo) throws IOException {
        int soma = 0;
        for (byte b : corpo) soma += b & 0xFF;
        ByteBuffer recado = ByteBuffer.allocate(CABECA + corpo.length).order(ByteOrder.LITTLE_ENDIAN);
        recado.putInt(tipo).putInt(de).putInt(para).putInt(corpo.length).putInt(soma).putInt(~tipo).put(corpo);
        tv.getOutputStream().write(recado.array());
    }

    private Recado receber() throws IOException {
        byte[] bytes = new byte[CABECA];
        entrada.readFully(bytes);
        ByteBuffer cabeca = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
        Recado veio = new Recado();
        veio.tipo = cabeca.getInt();
        veio.de = cabeca.getInt();
        veio.para = cabeca.getInt();
        int tamanho = cabeca.getInt();
        cabeca.getInt();
        if (cabeca.getInt() != ~veio.tipo || tamanho < 0 || tamanho > MAIOR_RECADO) throw new IOException("não é a depuração de um Android");
        veio.corpo = new byte[tamanho];
        entrada.readFully(veio.corpo);
        return veio;
    }

    /** O nome de um tipo de recado no número com que ele viaja. */
    private static int letras(String quatro) {
        return ByteBuffer.wrap(quatro.getBytes(StandardCharsets.US_ASCII)).order(ByteOrder.LITTLE_ENDIAN).getInt();
    }

    @Override public void close() throws IOException {
        tv.close();
    }
}
