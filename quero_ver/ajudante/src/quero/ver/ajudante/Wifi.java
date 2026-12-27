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
import java.net.InetAddress;
import java.net.Socket;
import java.net.UnknownHostException;
import java.nio.ByteBuffer;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Rede;

/** O Wi-Fi em que o celular está agora, por onde se chega à TV mesmo com uma VPN ligada ou com a internet vindo do chip. */
final class Wifi implements Rede {
    private final Network rede;
    /** O endereço do celular nele. */
    final String endereco;
    /** Quantos bits do endereço são os da rede, iguais em todos os aparelhos dela. */
    private final int daRede;

    private Wifi(Network rede, String endereco, int daRede) {
        this.rede = rede;
        this.endereco = endereco;
        this.daRede = daRede;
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
            for (LinkAddress meu : enderecos.getLinkAddresses()) if (meu.getAddress() instanceof Inet4Address) return new Wifi(rede, meu.getAddress().getHostAddress(), meu.getPrefixLength());
        }
        return null;
    }

    /** Se o endereço pode ser de um aparelho desta rede. O da TV de outra casa quase nunca pode. */
    boolean alcanca(String outro) {
        try {
            return (numero(endereco) ^ numero(outro)) >>> (32 - daRede) == 0;
        } catch (UnknownHostException e) {
            return false;
        }
    }

    /** Se esta TV pode estar aqui: o endereço dela, ou o que o celular tinha quando chegou a ela, é desta rede. */
    boolean podeTer(JSONObject tv) {
        return alcanca(tv.optString("endereco")) || alcanca(tv.optString("deOnde"));
    }

    private static long numero(String endereco) throws UnknownHostException {
        return ByteBuffer.wrap(InetAddress.getByName(endereco).getAddress()).getInt() & 0xFFFFFFFFL;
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
