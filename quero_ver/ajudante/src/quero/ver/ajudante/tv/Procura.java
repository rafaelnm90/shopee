package quero.ver.ajudante.tv;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Acha as TVs da casa: pergunta na rede quem é uma e, se ninguém responder, porque há roteador que não passa a pergunta adiante,
 * bate na porta delas em cada endereço da casa.
 */
public final class Procura {
    private interface Apresentacao {
        /** O nome e o número da TV que está neste endereço. */
        String[] nomeEId(Rede rede, Identidade identidade, String endereco) throws IOException, JSONException;
    }

    /** O nome com que cada marca responde na rede e a porta em que atende. */
    private enum Marca {
        GOOGLE("google", "_androidtvremote2._tcp.local", GoogleTv.COMANDOS, GoogleTv::nomeEId),
        LG("lg", "urn:lge-com:service:webos-second-screen:1", Lg.CIFRADA, Lg::nomeEId),
        SAMSUNG("samsung", "urn:samsung.com:device:RemoteControlReceiver:1", Samsung.PORTA, Samsung::nomeEId),
        FIRE("fire", "_amzn-wplay._tcp.local", FireTv.PORTA, FireTv::nomeEId);

        final String tipo;
        final String servico;
        final int porta;
        final Apresentacao apresentacao;

        Marca(String tipo, String servico, int porta, Apresentacao apresentacao) {
            this.tipo = tipo;
            this.servico = servico;
            this.porta = porta;
            this.apresentacao = apresentacao;
        }

        /** As que se anunciam pelo mDNS dão o serviço com um nome de domínio; as outras, pelo SSDP, com um URN. */
        boolean peloMdns() {
            return servico.endsWith(".local");
        }
    }

    /** Os dois endereços em que os aparelhos da rede ouvem quem os procura: o do mDNS, o serviço de nomes sem servidor, e o do SSDP. */
    private static final InetSocketAddress MDNS = new InetSocketAddress("224.0.0.251", 5353);
    private static final InetSocketAddress SSDP = new InetSocketAddress("239.255.255.250", 1900);
    private static final Pattern SERVICO_DO_SSDP = Pattern.compile("^ST: *(\\S+)\\s*$", Pattern.MULTILINE | Pattern.CASE_INSENSITIVE);
    private static final int APELIDO = 12;
    private static final int INTERNET = 1;
    /** Vezes que a pergunta sai (um recado de rede pode se perder) e quanto se espera por respostas depois de cada uma. */
    private static final int VEZES = 3;
    private static final int ESPERA = 1200;
    private static final int ESPERA_DA_PORTA = 500;
    private static final int PORTAS_AO_MESMO_TEMPO = 64;

    private Procura() {}

    /** As TVs achadas, {tipo, nome, id, endereco} cada uma. O `meuEndereco` é o do celular no Wi-Fi de casa; sem ele, só pergunta, sem bater em porta nenhuma. */
    public static List<JSONObject> procurar(Rede rede, Identidade identidade, String meuEndereco) throws IOException, InterruptedException {
        Map<Marca, Map<String, String>> achadas = quemResponde(rede);
        if (achadas.isEmpty() && meuEndereco != null) achadas = comPortaAberta(rede, meuEndereco);
        List<JSONObject> tvs = new ArrayList<>();
        for (Marca marca : achadas.keySet()) {
            for (Map.Entry<String, String> achada : achadas.get(marca).entrySet()) {
                try {
                    String[] nomeEId = marca.apresentacao.nomeEId(rede, identidade, achada.getKey());
                    String nome = achada.getValue().isEmpty() ? nomeEId[0] : achada.getValue();
                    tvs.add(new JSONObject().put("tipo", marca.tipo).put("nome", nome).put("id", nomeEId[1]).put("endereco", achada.getKey()));
                } catch (IOException | JSONException e) {
                    // Respondeu e não atende, ou a porta aberta era de outra coisa: não é uma TV que dê para ligar.
                }
            }
        }
        return tvs;
    }

    /** O endereço e o nome, quando ele vem na resposta, de cada aparelho da rede que é uma TV destas marcas. */
    private static Map<Marca, Map<String, String>> quemResponde(Rede rede) throws IOException {
        Map<Marca, Map<String, String>> achadas = new EnumMap<>(Marca.class);
        try (DatagramSocket ouvido = rede.recado()) {
            for (int vez = 0; vez < VEZES; vez++) {
                for (Marca marca : Marca.values()) {
                    byte[] pergunta = marca.peloMdns() ? pergunta(marca.servico) : perguntaDoSsdp(marca.servico);
                    ouvido.send(new DatagramPacket(pergunta, pergunta.length, marca.peloMdns() ? MDNS : SSDP));
                }
                long ate = System.nanoTime() + ESPERA * 1_000_000L;
                for (long falta = ESPERA; falta > 0; falta = (ate - System.nanoTime()) / 1_000_000) {
                    DatagramPacket veio = new DatagramPacket(new byte[9000], 9000);
                    ouvido.setSoTimeout((int) falta);
                    try {
                        ouvido.receive(veio);
                    } catch (SocketTimeoutException e) {
                        break;
                    }
                    for (Marca marca : Marca.values()) {
                        String nome = marca.peloMdns() ? nomeDe(veio.getData(), veio.getLength(), marca.servico) : respondeuPor(veio, marca.servico) ? "" : null;
                        if (nome != null) achadas.computeIfAbsent(marca, nova -> new TreeMap<>()).put(veio.getAddress().getHostAddress(), marca == Marca.GOOGLE ? nome : "");
                    }
                }
            }
        }
        return achadas;
    }

    private static byte[] perguntaDoSsdp(String servico) {
        return ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 1\r\nST: " + servico + "\r\n\r\n").getBytes(StandardCharsets.US_ASCII);
    }

    private static boolean respondeuPor(DatagramPacket veio, String servico) {
        String resposta = new String(veio.getData(), 0, veio.getLength(), StandardCharsets.UTF_8);
        Matcher qual = SERVICO_DO_SSDP.matcher(resposta);
        return resposta.startsWith("HTTP/1.1 200") && qual.find() && qual.group(1).equalsIgnoreCase(servico);
    }

    private static byte[] pergunta(String servico) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream saida = new DataOutputStream(bytes);
        for (int n : new int[] {0, 0, 1, 0, 0, 0}) saida.writeShort(n);
        for (String parte : servico.split("\\.")) {
            saida.writeByte(parte.length());
            saida.writeBytes(parte);
        }
        saida.writeByte(0);
        saida.writeShort(APELIDO);
        saida.writeShort(INTERNET);
        return bytes.toByteArray();
    }

    /** O nome que o aparelho deu ao serviço dele ("TV da sala"), ou null se a resposta é de outra coisa. */
    private static String nomeDe(byte[] resposta, int tamanho, String servico) {
        try {
            DataInputStream entrada = new DataInputStream(new ByteArrayInputStream(resposta, 0, tamanho));
            entrada.readInt();
            int perguntas = entrada.readUnsignedShort();
            int respostas = entrada.readUnsignedShort();
            entrada.readInt();
            for (; perguntas > 0; perguntas--) {
                nome(entrada, resposta);
                entrada.readInt();
            }
            for (; respostas > 0; respostas--) {
                String deQuem = nome(entrada, resposta);
                int tipo = entrada.readUnsignedShort();
                entrada.skipBytes(6);
                byte[] corpo = new byte[entrada.readUnsignedShort()];
                entrada.readFully(corpo);
                if (tipo == APELIDO && deQuem.equalsIgnoreCase(servico)) return new String(corpo, 1, corpo[0] & 0xFF, StandardCharsets.UTF_8);
            }
        } catch (IOException | IndexOutOfBoundsException e) {
            // Uma resposta torta é de quem não fala direito: fica de fora.
        }
        return null;
    }

    /** Um nome escrito na resposta. As partes que já apareceram antes nela vêm como o lugar em que estão. */
    private static String nome(DataInputStream entrada, byte[] resposta) throws IOException {
        StringBuilder nome = new StringBuilder();
        for (int tamanho = entrada.readUnsignedByte(); tamanho != 0; tamanho = entrada.readUnsignedByte()) {
            if (nome.length() > 0) nome.append('.');
            if (tamanho >= 0xC0) {
                int lugar = (tamanho & 0x3F) << 8 | entrada.readUnsignedByte();
                // Só para trás: uma resposta não pode mandar ler a si mesma para sempre.
                if (nome.length() > 255) throw new IOException("nome torto");
                return nome.append(nome(new DataInputStream(new ByteArrayInputStream(resposta, lugar, lugar < resposta.length ? resposta.length - lugar : 0)), resposta)).toString();
            }
            byte[] parte = new byte[tamanho];
            entrada.readFully(parte);
            nome.append(new String(parte, StandardCharsets.UTF_8));
        }
        return nome.toString();
    }

    /**
     * Os endereços da casa com a porta de alguma destas marcas aberta, sem nome. A do Fire TV Stick é a da depuração de qualquer
     * Android: um celular da casa com ela aberta perguntaria na tela dele se deixa o ajudante mandar nele.
     */
    private static Map<Marca, Map<String, String>> comPortaAberta(Rede rede, String meuEndereco) throws InterruptedException {
        Map<Marca, Map<String, String>> achadas = new EnumMap<>(Marca.class);
        for (Marca marca : Marca.values()) achadas.put(marca, new ConcurrentSkipListMap<>());
        String casa = meuEndereco.substring(0, meuEndereco.lastIndexOf('.') + 1);
        ExecutorService turma = Executors.newFixedThreadPool(PORTAS_AO_MESMO_TEMPO);
        for (int fim = 1; fim < 255; fim++) {
            String endereco = casa + fim;
            for (Marca marca : EnumSet.complementOf(EnumSet.of(Marca.FIRE))) turma.execute(() -> {
                try (Socket ligacao = rede.ligacao()) {
                    ligacao.connect(new InetSocketAddress(InetAddress.getByName(endereco), marca.porta), ESPERA_DA_PORTA);
                    achadas.get(marca).put(endereco, "");
                } catch (IOException e) {
                    // Ninguém nesse endereço, ou não é uma TV.
                }
            });
        }
        turma.shutdown();
        turma.awaitTermination(20, TimeUnit.SECONDS);
        return achadas;
    }
}
