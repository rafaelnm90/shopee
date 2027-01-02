package quero.ver.ajudante.tv;

import java.io.Closeable;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

/**
 * Os toques da pessoa no controle remoto, a caminho da TV: na ordem em que foram dados, e os que chegam enquanto um vai seguem juntos. A
 * conversa com ela se abre com o controle, fica aberta até o fim dele e, se cair, é aberta de novo.
 */
public final class Toques implements Closeable {
    /** A TV como está guardada agora: entre uma conversa e outra, o endereço dela e o Wi-Fi do celular podem ter mudado. */
    public interface QualTv {
        Tv agora() throws IOException, GeneralSecurityException;
    }

    /** Quem está com o controle na tela. Recebe tudo fora da linha principal do celular. */
    public interface Ouvinte {
        /** A TV atende. O `temVolume` diz se o volume é o dela (Remoto.java). */
        void atende(boolean temVolume);

        /** Estas teclas foram até ela. */
        void foram(List<Tecla> teclas);

        /** Ela não atende, e o que se tocou não chegou a ela. */
        void naoAtende(Exception porque);
    }

    /** De quanto em quanto tempo se procura, sem nenhum toque, a TV que não atendeu, e se confere a que atendia. */
    private static final long CONFERIR = 4000;

    private final QualTv qual;
    private final Ouvinte ouvinte;
    /** Os toques que ainda não foram. Uma lista vazia só acorda quem espera por eles. */
    private final LinkedBlockingQueue<List<Tecla>> fila = new LinkedBlockingQueue<>();
    private volatile boolean indo;
    private volatile boolean fechada;

    public Toques(QualTv qual, Ouvinte ouvinte) {
        this.qual = qual;
        this.ouvinte = ouvinte;
        Thread quem = new Thread(this::atender, "toques");
        quem.setDaemon(true);
        quem.start();
    }

    public void tocar(Tecla tecla) {
        fila.add(List.of(tecla));
    }

    /** O dedo continua na tecla. Só vai depois de a TV atender à anterior: as que se juntassem a fariam andar depois de ele sair dela. */
    public void repetir(Tecla tecla) {
        if (!indo && fila.isEmpty()) tocar(tecla);
    }

    /** A pessoa largou o controle. O que ela já tocou ainda vai, se a TV estava atendendo. */
    @Override public void close() {
        fechada = true;
        fila.add(List.of());
    }

    private void atender() {
        Remoto remoto = abrir();
        while (!fechada || !fila.isEmpty()) {
            List<Tecla> juntas = new ArrayList<>();
            try {
                for (List<Tecla> veio = fila.poll(CONFERIR, TimeUnit.MILLISECONDS); veio != null; veio = fila.poll()) juntas.addAll(veio);
            } catch (InterruptedException e) {
                break;
            }
            if (remoto == null || remoto.caiu()) {
                fechar(remoto);
                remoto = abrir();
            }
            indo = true;
            if (!juntas.isEmpty()) remoto = mandar(remoto, juntas);
            indo = false;
        }
        fechar(remoto);
    }

    /** Aperta estas e devolve a conversa em que isso se fez. Se a que havia caiu, elas vão por outra, uma vez. */
    private Remoto mandar(Remoto remoto, List<Tecla> teclas) {
        for (boolean outraVez = false; remoto != null; outraVez = true) {
            try {
                remoto.apertar(teclas);
                ouvinte.foram(teclas);
                return remoto;
            } catch (IOException e) {
                fechar(remoto);
                // A de ligar também desliga: se ela foi e a conversa caiu por isso, outra vez desfaria o pedido.
                teclas.remove(Tecla.LIGAR);
                if (outraVez) ouvinte.naoAtende(e);
                if (outraVez || teclas.isEmpty()) return null;
                remoto = abrir();
            }
        }
        return null;
    }

    /** Abre a conversa, ou diz que a TV não atende e devolve null. */
    private Remoto abrir() {
        if (fechada) return null;
        try {
            Remoto remoto = qual.agora().remoto();
            ouvinte.atende(remoto.temVolume());
            return remoto;
        } catch (IOException | GeneralSecurityException e) {
            if (!fechada) ouvinte.naoAtende(e);
            return null;
        }
    }

    private static void fechar(Remoto remoto) {
        try {
            if (remoto != null) remoto.close();
        } catch (IOException e) {
            // Já estava fechada.
        }
    }
}
