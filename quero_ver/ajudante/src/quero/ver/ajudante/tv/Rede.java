package quero.ver.ajudante.tv;

import java.io.IOException;
import java.net.DatagramSocket;
import java.net.Socket;

/** O caminho até as TVs: o Wi-Fi de casa, mesmo quando a internet do celular vem de outro lugar. */
public interface Rede {
    Socket ligacao() throws IOException;

    DatagramSocket recado() throws IOException;
}
