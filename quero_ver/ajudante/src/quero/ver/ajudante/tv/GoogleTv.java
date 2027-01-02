package quero.ver.ajudante.tv;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.math.BigInteger;
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.cert.Certificate;
import java.security.cert.X509Certificate;
import java.security.interfaces.RSAPublicKey;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import javax.net.ssl.SSLException;
import javax.net.ssl.SSLSocket;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * A Google TV e a Android TV. Ela abre duas portas na rede de casa: a do controle remoto pelo celular, que diz se está ligada e
 * qual aplicativo está na frente, e a do Google Cast, que conta o que está tocando nos aplicativos que deixam. A do controle só
 * atende o celular que digitou o código dela.
 *
 * O serviço de controle das mais novas, da versão 7.1 em diante, diz sempre o nome dele mesmo no lugar do aplicativo da frente, e
 * quase nenhum streaming conta algo ao Cast. Na que a pessoa liga também a depuração, é por ali que vêm o aplicativo, o ponto e a
 * pausa (Android.java).
 *
 * O protocolo do controle é o da biblioteca androidtvremote2 (https://pypi.org/project/androidtvremote2/).
 */
final class GoogleTv extends Android {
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
    /** O toque curto, com o começo e o fim num recado só. */
    private static final int UM_TOQUE = 3;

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
    /** A TV dá sinal de que continua ali de cinco em cinco segundos: a que fica calada por três vezes isto já não está. */
    private static final int ENTRE_SINAIS = 15_000;
    /** A TV monta um teclado para cada controle que se liga a ela, e a tecla que chega antes de ele ficar pronto se perde. */
    private static final int MONTANDO_O_TECLADO = 500;
    /** Quanto o controle continua ligado depois de um pedido, para ela o atender antes de ele sumir. */
    private static final int ESPERA_DO_PEDIDO = 2000;
    private static final Pattern NOME_DA_TV = Pattern.compile("CN=((?:[^,\\\\]|\\\\.)+)");

    /** O Android esquece o celular aceito que fica sete dias longe da TV, a não ser com este ajuste, que é o mesmo das opções dela. */
    private static final String NAO_ESQUECER = "settings put global adb_allowed_connection_time 0";
    /** De que marca, modelo e Android ela é, e os aplicativos que a pessoa instalou: é onde se aprende o código de cada streaming. */
    private static final String COMO_E = "getprop ro.product.manufacturer; getprop ro.product.model; getprop ro.build.version.release; pm list packages -3";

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

    @Override public Map<String, Object> olhar(JSONObject leituras) throws IOException {
        Map<String, Object> vista = new LinkedHashMap<>();
        try {
            peloControle(vista, List.of(), false);
            JSONObject cru = new JSONObject().put("modelo", vista.remove("modelo"));
            if (ligada(vista)) {
                if (ficha.optBoolean("depura")) pelaDepuracao(vista, leituras, cru);
                peloCast(vista, cru);
            }
            vista.put("cru", cru.toString());
        } catch (JSONException e) {
            throw new IOException(e);
        }
        aprenderWifi(this::wifiDela);
        return vista;
    }

    private static boolean ligada(Map<String, Object> vista) {
        return Boolean.TRUE.equals(vista.get("ligada"));
    }

    /** O que só a depuração conta: o aplicativo de verdade, o ponto e a pausa. O `depurou` diz se ela atendeu desta vez. */
    private void pelaDepuracao(Map<String, Object> vista, JSONObject leituras, JSONObject cru) throws JSONException {
        vista.put("depurou", false);
        try (Adb adb = entrar(null)) {
            Map<String, Object> dela = mostrar(adb, leituras);
            aprenderWifi(adb, dela);
            cru.put("depuracao", new JSONObject((String) dela.remove("cru")));
            // Sem ninguém na frente, como numa troca de tela, fica o que o controle disse.
            if (dela.get("app").equals("")) dela.remove("app");
            vista.putAll(dela);
            vista.put("depurou", true);
        } catch (NaoConhece e) {
            // A pessoa tirou a permissão dele: volta a ser como antes de ela ligar.
            ficha.put("depura", false);
        } catch (IOException e) {
            cru.put("semDepuracao", e.toString());
        }
    }

    /**
     * O que o Cast conta. Ele pode ainda estar com o que outro aplicativo tocou, e só completa a depuração, que não diz a duração, no mesmo
     * título.
     */
    private void peloCast(Map<String, Object> vista, JSONObject cru) throws JSONException {
        Map<String, Object> dele = new LinkedHashMap<>();
        try {
            Cast.olhar(rede, identidade, endereco, dele, cru);
        } catch (IOException | JSONException e) {
            cru.put("semCast", e.toString());
        }
        boolean contou = vista.containsKey("tocando") || vista.containsKey("titulo");
        if (!contou || (vista.containsKey("titulo") && vista.get("titulo").equals(dele.get("titulo")))) dele.forEach(vista::putIfAbsent);
    }

    /** Pela depuração, dá para conferir se o aplicativo atendeu. Sem ela, vai a tecla do controle, e fica por isso. */
    @Override public void apertar(Tecla tecla, int vezes) throws IOException {
        try {
            if (ficha.optBoolean("depura")) {
                try (Adb adb = entrar(null)) {
                    teclar(adb, tecla, vezes);
                    return;
                } catch (IOException e) {
                    // Não atendeu por ali.
                }
            }
            Map<String, Object> vista = new LinkedHashMap<>();
            peloControle(vista, Collections.nCopies(vezes, toque(tecla)), false);
            if (!ligada(vista)) throw new IOException(CONTINUA_DESLIGADA);
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    @Override public String depurar(Pessoa pessoa) throws IOException, InterruptedException {
        // A porta da depuração é igual em qualquer Android da casa: antes de bater nela, quem atende neste endereço prova que é esta TV.
        peloControle(new LinkedHashMap<>(), List.of(), false);
        try {
            if (!serAceito(pessoa)) return null;
        } catch (ConnectException | SocketTimeoutException e) {
            throw new FaltaPreparar(e.toString());
        }
        try (Adb adb = entrar(null)) {
            // O nome do Wi-Fi, que o Cast dela pode não contar, ela agora sabe dizer: a pergunta vai já na olhada seguinte.
            ficha.put("depura", true).put("wifiEm", 0);
            return adb.rodar(NAO_ESQUECER + "; " + COMO_E).trim();
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    private String wifiDela() throws IOException, JSONException {
        byte[] pagina = pagina(ligacaoAberta(PAGINAS), EM_QUE_REDE);
        if (pagina == null) return "";
        JSONObject rede = new JSONObject(new String(pagina, StandardCharsets.UTF_8));
        return (rede.has("wifi") ? rede.getJSONObject("wifi") : rede).optString("ssid");
    }

    @Override public String abrir(JSONObject pedido) throws IOException {
        Map<String, Object> vista = new LinkedHashMap<>();
        Mensagem link = new Mensagem().com(ABRIR, new Mensagem().com(1, pedido.optString("link")));
        peloControle(vista, List.of(link), pedido.optBoolean("acordar"));
        return ligada(vista) ? "pedi para abrir" : CONTINUA_DESLIGADA;
    }

    @Override public String desligar() throws IOException {
        Map<String, Object> vista = new LinkedHashMap<>();
        peloControle(vista, List.of(toque(Tecla.LIGAR)), false);
        return ligada(vista) ? MANDEI_DESLIGAR : JA_DESLIGADA;
    }

    /**
     * Um toque nesta tecla. Da TV desligada, a única que ela não ignora é a de ligar e desligar, e por isso esta só vai à que acabou de
     * dizer como está, como faz o Home Assistant (https://pypi.org/project/homeassistant/, androidtv_remote).
     */
    private static Mensagem toque(Tecla tecla) {
        return new Mensagem().com(TECLA, new Mensagem().com(1, TECLAS.get(tecla)).com(2, UM_TOQUE));
    }

    /** Pelo controle também na que tem a depuração ligada: cada toque chega na hora. */
    @Override Remoto remoto() throws IOException {
        Controle controle = null;
        try {
            controle = new Controle();
            while (!controle.receber().tem(LIGADA)) continue;
            controle.tv.setSoTimeout(ENTRE_SINAIS);
            controle.ouvir(controle::receber);
            return controle;
        } catch (IOException e) {
            if (controle != null) controle.close();
            throw porqueRecusou(e);
        }
    }

    /** A que não conhece este celular recusa o certificado dele. Outra TV também recusa, e não é esta que o esqueceu. */
    private IOException porqueRecusou(IOException erro) throws IOException {
        if (!(erro instanceof SSLException)) return erro;
        conferirQuemE(nomeEId(rede, identidade, endereco)[1]);
        return new NaoConhece(erro);
    }

    /** A ligação com o controle dela, que responde sozinha ao que ela pergunta a quem se liga. */
    private final class Controle extends Remoto {
        final SSLSocket tv = identidade.ligar(rede, endereco, COMANDOS);
        private final DataInputStream entrada = new DataInputStream(new BufferedInputStream(tv.getInputStream()));
        private long recursos = RECURSOS;
        /** Quando o teclado que ela monta para este controle fica pronto. */
        private volatile long teclado = agora();

        Controle() throws IOException {}

        /** O próximo recado dela, já respondido, se pedia resposta. */
        Mensagem receber() throws IOException {
            Mensagem veio = Mensagem.receber(entrada);
            if (veio.tem(CONFIGURAR)) {
                recursos &= veio.dentro(CONFIGURAR).inteiro(1);
                Mensagem quem = new Mensagem().com(3, 1).com(4, "1").com(5, "atvremote").com(6, "1.0.0");
                mandar(new Mensagem().com(CONFIGURAR, new Mensagem().com(1, recursos).com(2, quem)));
            } else if (veio.tem(ATIVAR)) {
                mandar(new Mensagem().com(ATIVAR, new Mensagem().com(1, recursos)));
                teclado = agora() + MONTANDO_O_TECLADO;
            } else if (veio.tem(PING)) {
                mandar(new Mensagem().com(PONG, new Mensagem().com(1, veio.dentro(PING).inteiro(1))));
            }
            return veio;
        }

        /** Um recado de cada vez: quem ouve a TV também responde a ela. */
        synchronized void mandar(Mensagem recado) throws IOException {
            tv.getOutputStream().write(recado.comTamanho());
        }

        /** Manda estes recados, com a espera do teclado antes da primeira tecla e, entre uma e a seguinte, o vão de um dedo. */
        void mandar(List<Mensagem> recados) throws IOException {
            if (recados.get(0).tem(TECLA)) esperar(Math.max(0, teclado - agora()));
            for (int i = 0; i < recados.size(); i++) {
                if (i > 0) esperar(ENTRE_TOQUES);
                mandar(recados.get(i));
            }
        }

        @Override void apertar(List<Tecla> teclas) throws IOException {
            mandar(teclas.stream().map(GoogleTv::toque).collect(Collectors.toList()));
        }

        @Override public void close() throws IOException {
            tv.close();
        }
    }

    private static long agora() {
        return System.nanoTime() / 1_000_000;
    }

    /**
     * O controle conta as duas coisas assim que é ligado: se a TV está ligada e o aplicativo da frente. Os `pedidos` são o que se manda a
     * ela em seguida, um endereço ou os toques de uma tecla, e para isso basta ela estar ligada; sem nenhum, é só olhar. Com o `acordar`, a
     * desligada é ligada antes.
     */
    private void peloControle(Map<String, Object> vista, List<Mensagem> pedidos, boolean acordar) throws IOException {
        boolean acordou = false;
        try (Controle controle = new Controle()) {
            while (!vista.containsKey("ligada") || (pedidos.isEmpty() && ligada(vista) && !vista.containsKey("app"))) {
                Mensagem veio = controle.receber();
                if (veio.tem(CONFIGURAR)) {
                    // A marca, o modelo e a versão do serviço dela.
                    Mensagem dela = veio.dentro(CONFIGURAR).dentro(2);
                    vista.put("modelo", String.join(" ", dela.texto(2), dela.texto(1), dela.texto(6)).trim());
                } else if (veio.tem(LIGADA)) {
                    boolean ligada = veio.dentro(LIGADA).inteiro(1) != 0;
                    if (!ligada && acordar && !acordou) {
                        controle.apertar(List.of(Tecla.LIGAR));
                        controle.tv.setSoTimeout(ESPERA_DA_TV);
                        acordou = true;
                    } else vista.put("ligada", ligada);
                } else if (veio.tem(NA_FRENTE)) {
                    vista.put("app", veio.dentro(NA_FRENTE).dentro(1).texto(12));
                }
            }
            if (pedidos.isEmpty() || !ligada(vista)) return;
            if (acordou) esperar(ACORDANDO);
            controle.mandar(pedidos);
            controle.tv.setSoTimeout(ESPERA_DO_PEDIDO);
            ouvirAteOFim(controle);
        } catch (SocketTimeoutException e) {
            // A que não acordou com a tecla se cala, e há a que só diz o aplicativo quando ele muda: o que ela contou até aqui já serve.
            if (acordou) vista.putIfAbsent("ligada", false);
            if (!vista.containsKey("ligada")) throw e;
        } catch (SSLException e) {
            throw porqueRecusou(e);
        }
    }

    /** Fica na conversa até ela se calar ou, se o pedido foi para se desligar, até fechar a ligação. */
    private static void ouvirAteOFim(Controle controle) {
        try {
            while (true) controle.receber();
        } catch (IOException e) {
            // O pedido já está com ela.
        }
    }
}
