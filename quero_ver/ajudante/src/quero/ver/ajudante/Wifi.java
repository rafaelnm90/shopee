package quero.ver.ajudante;

import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.location.LocationManager;
import android.net.ConnectivityManager;
import android.net.LinkAddress;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.wifi.WifiInfo;
import android.net.wifi.WifiManager;
import android.os.Build;
import java.io.IOException;
import java.net.DatagramSocket;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.Socket;
import java.net.UnknownHostException;
import java.nio.ByteBuffer;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Rede;

/**
 * O Wi-Fi em que o celular está agora, por onde se chega à TV mesmo com uma VPN ligada ou com a internet vindo do chip. O nome dele, o
 * Android só conta com o ajudante na frente, com a permissão de ver a localização e com ela ligada.
 */
final class Wifi implements Rede {
    static final String[] PERMISSOES = {Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION};

    /** O último de que o Android contou o nome, que não muda enquanto o celular está nele: cada pergunta é mais um uso da localização. */
    private static Network conhecido;
    private static String nomeDele;

    private final Context contexto;
    private final Network rede;
    /** O endereço do celular nele. */
    final String endereco;
    /** Quantos bits do endereço são os da rede, iguais em todos os aparelhos dela. */
    private final int daRede;

    private Wifi(Context contexto, Network rede, String endereco, int daRede) {
        this.contexto = contexto.getApplicationContext();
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
            for (LinkAddress meu : enderecos.getLinkAddresses()) if (meu.getAddress() instanceof Inet4Address) return new Wifi(contexto, rede, meu.getAddress().getHostAddress(), meu.getPrefixLength());
        }
        return null;
    }

    /** Se a pessoa já deixou o Android contar a ele o nome do Wi-Fi. */
    static boolean permitido(Context contexto) {
        return contexto.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    /** Se ela só o deixou ver a localização aproximada, que para o nome não basta. */
    static boolean soPorPerto(Context contexto) {
        return !permitido(contexto) && contexto.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    /** Se o Android conta o nome, com a permissão e a localização do celular ligada. */
    static boolean contaONome(Context contexto) {
        return permitido(contexto) && (Build.VERSION.SDK_INT < 28 || contexto.getSystemService(LocationManager.class).isLocationEnabled());
    }

    /** O nome dele, como nos ajustes do celular, ou vazio se o Android não conta. */
    @SuppressWarnings("deprecation") // O jeito novo é por avisos, só a partir do Android 12, e aqui basta a resposta de agora.
    String nome() {
        synchronized (Wifi.class) {
            if (rede.equals(conhecido)) return nomeDele;
            WifiInfo deAgora = contaONome(contexto) ? contexto.getSystemService(WifiManager.class).getConnectionInfo() : null;
            String nome = deAgora == null ? null : deAgora.getSSID();
            // O nome vem entre aspas. Sem elas, é o aviso de que não dá para contar, ou um que não se lê.
            if (nome == null || !nome.startsWith("\"")) return "";
            conhecido = rede;
            nomeDele = nome.substring(1, nome.length() - 1);
            return nomeDele;
        }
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
