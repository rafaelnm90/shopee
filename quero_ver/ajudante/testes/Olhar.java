package quero.ver.ajudante.tv;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.DatagramSocket;
import java.net.Socket;
import org.json.JSONObject;

/**
 * As TVs do ajudante fora do celular, para os testes: `ligar TIPO ENDERECO` pede o código no teclado, e `olhar TIPO ENDERECO`
 * mostra o que a TV conta. A identidade do celular fica no arquivo identidade.p12 desta pasta.
 */
public final class Olhar {
    private static final Rede REDE = new Rede() {
        @Override public Socket ligacao() {
            return new Socket();
        }

        @Override public DatagramSocket recado() throws IOException {
            return new DatagramSocket();
        }
    };

    public static void main(String[] args) throws Exception {
        Tv tv = Tv.de(new JSONObject().put("tipo", args[1]).put("endereco", args[2]), REDE, Identidade.em(new File("identidade.p12")));
        if (args[0].equals("olhar")) {
            System.out.println(new JSONObject(tv.olhar()));
            return;
        }
        BufferedReader teclado = new BufferedReader(new InputStreamReader(System.in));
        boolean ligou = tv.ligar(errado -> {
            System.out.println(errado ? "código errado" : "código?");
            try {
                return teclado.readLine();
            } catch (IOException e) {
                return null;
            }
        });
        System.out.println(ligou ? "ligada" : "desistiu");
    }
}
