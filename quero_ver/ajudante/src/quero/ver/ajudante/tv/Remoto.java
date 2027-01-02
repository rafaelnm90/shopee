package quero.ver.ajudante.tv;

import java.io.Closeable;
import java.io.IOException;
import java.util.List;
import org.json.JSONException;

/**
 * O controle remoto inteiro de uma TV, enquanto a pessoa está com ele na tela: a conversa fica aberta de um toque ao outro, para cada
 * um chegar na hora. Quem o usa é a fila dos Toques.
 */
abstract class Remoto implements Closeable {
    /** Lê o próximo recado da TV e responde ao que pede resposta. */
    protected interface Ouvido {
        void recado() throws IOException, JSONException;
    }

    private volatile boolean caiu;

    /**
     * Fica lendo o que a TV manda, à parte dos toques: há a que desliga quem não responde aos sinais dela, e é só lendo que se sabe que ela
     * fechou a conversa. Sem isso, o toque seguinte iria para ninguém, sem erro nenhum.
     */
    protected final void ouvir(Ouvido ouvido) {
        Thread quem = new Thread(() -> {
            try {
                while (true) ouvido.recado();
            } catch (IOException | JSONException e) {
                caiu = true;
            }
        }, "remoto");
        quem.setDaemon(true);
        quem.start();
    }

    /** Se a TV já fechou a conversa. */
    final boolean caiu() {
        return caiu;
    }

    /** Se o volume é o dela. O aparelho encaixado numa TV não mexe no volume da TV. */
    boolean temVolume() {
        return true;
    }

    /** Aperta estas teclas, uma depois da outra. */
    abstract void apertar(List<Tecla> teclas) throws IOException;
}
