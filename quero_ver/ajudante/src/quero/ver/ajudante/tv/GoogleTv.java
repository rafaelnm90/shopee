package quero.ver.ajudante.tv;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.math.BigInteger;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.security.interfaces.RSAPublicKey;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.net.ssl.SSLException;
import javax.net.ssl.SSLSocket;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * A Google TV e a Android TV. Ela abre duas portas na rede de casa: a do controle remoto pelo celular, que diz se está ligada e
 * qual aplicativo está na frente, e a do Google Cast, que conta o que está tocando nos aplicativos que deixam. A do controle só
 * atende o celular que digitou o código dela.
 *
 * O protocolo do controle é o da biblioteca androidtvremote2 (https://pypi.org/project/androidtvremote2/).
 */
final class GoogleTv extends Tv {
    static final int COMANDOS = 6466;
    static final int CODIGO = 6467;

    /** A página em que o Google Cast dela conta em que rede está. Há a que não diz o nome, e a que não separa o que se pede do resto. */
    private static final int PAGINAS = 8008;
    private static final String EM_QUE_REDE = "/setup/eureka_info?params=wifi";

    /** Os números dos campos da conversa do controle. */
    private static final int CONFIGURAR = 1;
    private static final int ATIVAR = 2;
    private static final int PING = 8;
    private static final int PONG = 9;
    private static final int TECLA = 10;
    private static final int NA_FRENTE = 20;
    private static final int LIGADA = 40;
    private static final int ABRIR = 90;
    /** O que este controle diz saber fazer: ping, botões, texto, ligar, volume e links. É o "texto" que faz a TV dizer o aplicativo da frente. */
    private static final int RECURSOS = 1 | 2 | 4 | 32 | 64 | 512;
    /**
     * A tecla de ligar e desligar, num toque só: a que só acorda, a TV ignora. Vai apenas à que acabou de dizer que está desligada, como
     * faz o Home Assistant (https://pypi.org/project/homeassistant/, androidtv_remote).
     */
    private static final Mensagem LIGAR = new Mensagem().com(1, 26).com(2, 3);

    /** E os da conversa do código. */
    private static final int PEDIDO = 10;
    private static final int PEDIDO_ACEITO = 11;
    private static final int OPCOES = 20;
    private static final int ESCOLHA = 30;
    private static final int ESCOLHA_ACEITA = 31;
    private static final int SEGREDO = 40;
    private static final int SEGREDO_ACEITO = 41;
    private static final long CERTO = 200;
    /** Quem digita o código é o celular, e o código tem seis letras ou números de 0 a F. */
    private static final int QUEM_DIGITA = 1;
    private static final Mensagem SEIS_HEXA = new Mensagem().com(1, 3).com(2, 6);

    private static final int ESPERA_DA_TV = 10_000;
    /** Quanto o controle continua ligado depois de um pedido, para ela o atender antes de ele sumir. */
    private static final int ESPERA_DO_PEDIDO = 2000;
    private static final Pattern NOME_DA_TV = Pattern.compile("CN=((?:[^,\\\\]|\\\\.)+)");

    GoogleTv(Rede rede, Identidade identidade, JSONObject ficha) {
        super(rede, identidade, ficha);
    }

    /**
     * O nome e o número dela, que estão no certificado com que se apresenta: "atvremote/modelo/modelo/Nome da TV/número" ou, nas
     * antigas, o nome num campo e o número no outro.
     */
    static String[] nomeEId(Rede rede, Identidade identidade, String endereco) throws IOException {
        try (SSLSocket tv = identidade.ligar(rede, endereco, CODIGO)) {
            String quem = ((X509Certificate) tv.getSession().getPeerCertificates()[0]).getSubjectX500Principal().getName();
            Matcher nome = NOME_DA_TV.matcher(quem);
            String[] partes = nome.find() ? nome.group(1).split("/") : new String[] {quem};
            return new String[] {partes.length > 2 ? partes[partes.length - 2] : "Google TV", partes[partes.length - 1]};
        }
    }

    @Override public boolean ligar(Pessoa pessoa) throws IOException, InterruptedException {
        try (SSLSocket tv = identidade.ligar(rede, endereco, CODIGO)) {
            tv.setSoTimeout(ESPERA_DA_TV);
            DataInputStream entrada = new DataInputStream(new BufferedInputStream(tv.getInputStream()));
            pedir(tv, entrada, PEDIDO, new Mensagem().com(1, "atvremote").com(2, "Quero Ver"), PEDIDO_ACEITO);
            pedir(tv, entrada, OPCOES, new Mensagem().com(1, SEIS_HEXA).com(3, QUEM_DIGITA), OPCOES);
            pedir(tv, entrada, ESCOLHA, new Mensagem().com(1, SEIS_HEXA).com(2, QUEM_DIGITA), ESCOLHA_ACEITA);
            byte[] segredo = null;
            for (boolean errado = false; segredo == null; errado = true) {
                String codigo = pessoa.codigo(errado);
                if (codigo == null) return false;
                segredo = segredo(codigo, identidade.certificado(), tv.getSession().getPeerCertificates()[0]);
            }
            pedir(tv, entrada, SEGREDO, new Mensagem().com(1, segredo), SEGREDO_ACEITO);
            return true;
        } catch (GeneralSecurityException e) {
            throw new IOException(e);
        }
    }

    private static void pedir(SSLSocket tv, DataInputStream entrada, int campo, Mensagem corpo, int resposta) throws IOException {
        tv.getOutputStream().write(new Mensagem().com(1, 2).com(2, CERTO).com(campo, corpo).comTamanho());
        Mensagem veio;
        do {
            veio = Mensagem.receber(entrada);
            if (veio.inteiro(2) != CERTO) throw new IOException("a TV recusou: " + veio.inteiro(2));
        } while (!veio.tem(resposta));
    }

    /**
     * O que prova à TV que a pessoa viu o código dela: a mistura dos dois certificados com o fim do código. O começo do código
     * confere a mistura aqui mesmo, e o digitado errado dá null.
     */
    static byte[] segredo(String codigo, Certificate meu, Certificate daTv) throws GeneralSecurityException {
        if (!codigo.matches("[0-9A-Fa-f]{6}")) return null;
        int digitado = Integer.parseInt(codigo, 16);
        MessageDigest mistura = MessageDigest.getInstance("SHA-256");
        for (Certificate certificado : new Certificate[] {meu, daTv}) {
            RSAPublicKey chave = (RSAPublicKey) certificado.getPublicKey();
            mistura.update(semSinal(chave.getModulus()));
            mistura.update(semSinal(chave.getPublicExponent()));
        }
        mistura.update(new byte[] {(byte) (digitado >> 8), (byte) digitado});
        byte[] segredo = mistura.digest();
        return (segredo[0] & 0xFF) == digitado >> 16 ? segredo : null;
    }

    private static byte[] semSinal(BigInteger numero) {
        byte[] bytes = numero.toByteArray();
        return bytes[0] == 0 ? java.util.Arrays.copyOfRange(bytes, 1, bytes.length) : bytes;
    }

    @Override public Map<String, Object> olhar() throws IOException {
        Map<String, Object> vista = new LinkedHashMap<>();
        JSONObject cru = new JSONObject();
        peloControle(vista, null);
        String semCast = "";
        if (Boolean.TRUE.equals(vista.get("ligada"))) {
            try {
                Cast.olhar(rede, identidade, endereco, vista, cru);
            } catch (IOException | JSONException e) {
                // Fica o que o controle disse: o aplicativo da frente.
                semCast = " " + e;
            }
        }
        vista.put("cru", cru + semCast);
        aprenderWifi(this::wifiDela);
        return vista;
    }

    private String wifiDela() throws IOException, JSONException {
        byte[] pagina = pagina(ligacaoAberta(PAGINAS), EM_QUE_REDE);
        if (pagina == null) return "";
        JSONObject rede = new JSONObject(new String(pagina, StandardCharsets.UTF_8));
        return (rede.has("wifi") ? rede.getJSONObject("wifi") : rede).optString("ssid");
    }

    @Override public String abrir(JSONObject pedido) throws IOException {
        Map<String, Object> vista = new LinkedHashMap<>();
        peloControle(vista, pedido);
        return Boolean.TRUE.equals(vista.get("ligada")) ? "pedi para abrir" : "continua desligada";
    }

    /**
     * O controle conta as duas coisas assim que é ligado: se a TV está ligada e o aplicativo da frente. O `pedido` é o que ela tem para
     * abrir (Tv.java), e para isso basta ela estar ligada.
     */
    private void peloControle(Map<String, Object> vista, JSONObject pedido) throws IOException {
        boolean acordou = false;
        try (SSLSocket tv = identidade.ligar(rede, endereco, COMANDOS)) {
            DataInputStream entrada = new DataInputStream(new BufferedInputStream(tv.getInputStream()));
            long recursos = RECURSOS;
            while (!vista.containsKey("ligada") || (pedido == null && Boolean.TRUE.equals(vista.get("ligada")) && !vista.containsKey("app"))) {
                Mensagem veio = Mensagem.receber(entrada);
                Mensagem resposta = new Mensagem();
                if (veio.tem(CONFIGURAR)) {
                    recursos &= veio.dentro(CONFIGURAR).inteiro(1);
                    Mensagem quem = new Mensagem().com(3, 1).com(4, "1").com(5, "atvremote").com(6, "1.0.0");
                    resposta.com(CONFIGURAR, new Mensagem().com(1, recursos).com(2, quem));
                } else if (veio.tem(ATIVAR)) {
                    resposta.com(ATIVAR, new Mensagem().com(1, recursos));
                } else if (veio.tem(PING)) {
                    resposta.com(PONG, new Mensagem().com(1, veio.dentro(PING).inteiro(1)));
                } else if (veio.tem(LIGADA)) {
                    boolean ligada = veio.dentro(LIGADA).inteiro(1) != 0;
                    boolean acordar = !ligada && !acordou && pedido != null && pedido.optBoolean("acordar");
                    if (acordar) {
                        resposta.com(TECLA, LIGAR);
                        tv.setSoTimeout(ESPERA_DA_TV);
                        acordou = true;
                    } else vista.put("ligada", ligada);
                } else if (veio.tem(NA_FRENTE)) {
                    vista.put("app", veio.dentro(NA_FRENTE).dentro(1).texto(12));
                }
                byte[] volta = resposta.comTamanho();
                if (volta.length > 1) tv.getOutputStream().write(volta);
            }
            if (pedido == null || !Boolean.TRUE.equals(vista.get("ligada"))) return;
            if (acordou) esperar(ACORDANDO);
            tv.getOutputStream().write(new Mensagem().com(ABRIR, new Mensagem().com(1, pedido.optString("link"))).comTamanho());
            tv.setSoTimeout(ESPERA_DO_PEDIDO);
            while (true) Mensagem.receber(entrada);
        } catch (SocketTimeoutException e) {
            // A que não acordou com a tecla se cala, e há a que só diz o aplicativo quando ele muda: o que ela contou até aqui já serve.
            if (acordou) vista.putIfAbsent("ligada", false);
            if (!vista.containsKey("ligada")) throw e;
        } catch (SSLException e) {
            // Outra TV também recusa este celular, e não é esta que o esqueceu.
            conferirQuemE(nomeEId(rede, identidade, endereco)[1]);
            throw new NaoConhece(e);
        }
    }
}
