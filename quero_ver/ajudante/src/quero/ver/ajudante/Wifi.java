package quero.ver.ajudante;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.LinkAddress;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import java.io.IOException;
import java.net.DatagramSocket;
import java.net.Inet4Address;
import java.net.Socket;
import quero.ver.ajudante.tv.Rede;

/** O Wi-Fi em que o celular está agora, por onde se chega à TV mesmo com uma VPN ligada ou com a internet vindo do chip. */
final class Wifi implements Rede {
    private final Network rede;
    /** O endereço do celular nele. */
    final String endereco;

    private Wifi(Network rede, String endereco) {
        this.rede = rede;
        this.endereco = endereco;
    }

    /** Null é o celular fora de um Wi-Fi. */
    @SuppressWarnings("deprecation") // O jeito novo de listar as redes é por avisos, e aqui basta a resposta de agora.
    static Wifi agora(Context contexto) {
        ConnectivityManager redes = contexto.getSystemService(ConnectivityManager.class);
        for (Network rede : redes.getAllNetworks()) {
            NetworkCapabilities qual = redes.getNetworkCapabilities(rede);
            LinkProperties enderecos = redes.getLinkProperties(rede);
            if (qual == null || enderecos == null || !qual.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)) continue;
            if (!qual.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) && !qual.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)) continue;
            for (LinkAddress meu : enderecos.getLinkAddresses()) if (meu.getAddress() instanceof Inet4Address) return new Wifi(rede, meu.getAddress().getHostAddress());
        }
        return null;
    }

    @Override public Socket ligacao() throws IOException {
        return rede.getSocketFactory().createSocket();
    }

    @Override public DatagramSocket recado() throws IOException {
        DatagramSocket recado = new DatagramSocket();
        rede.bindSocket(recado);
        return recado;
    }
}
