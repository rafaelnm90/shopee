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
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Acha as TVs da casa: pergunta na rede quem é uma e, se ninguém responder, porque há roteador que não passa a pergunta adiante,
 * bate na porta delas em cada endereço da casa.
 */
public final class Procura {
    private static final String GOOGLE_TV = "_androidtvremote2._tcp.local";
    /** O endereço em que os aparelhos da rede ouvem as perguntas do mDNS, o serviço de nomes sem servidor. */
    private static final InetSocketAddress TODOS = new InetSocketAddress("224.0.0.251", 5353);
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
        Map<String, String> nomes = quemResponde(rede, GOOGLE_TV);
        if (nomes.isEmpty() && meuEndereco != null) nomes = comPortaAberta(rede, meuEndereco, GoogleTv.COMANDOS);
        List<JSONObject> tvs = new ArrayList<>();
        for (Map.Entry<String, String> achada : nomes.entrySet()) {
            try {
                String[] nomeEId = GoogleTv.nomeEId(rede, identidade, achada.getKey());
                String nome = achada.getValue().isEmpty() ? nomeEId[0] : achada.getValue();
                tvs.add(new JSONObject().put("tipo", "google").put("nome", nome).put("id", nomeEId[1]).put("endereco", achada.getKey()));
            } catch (IOException | JSONException e) {
                // Respondeu e não atende, ou a porta aberta era de outra coisa: não é uma TV que dê para ligar.
            }
        }
        return tvs;
    }

    /** O endereço e o nome de cada aparelho da rede que oferece o serviço. */
    static Map<String, String> quemResponde(Rede rede, String servico) throws IOException {
        Map<String, String> achados = new TreeMap<>();
        byte[] pergunta = pergunta(servico);
        try (DatagramSocket ouvido = rede.recado()) {
            for (int vez = 0; vez < VEZES; vez++) {
                ouvido.send(new DatagramPacket(pergunta, pergunta.length, TODOS));
                long ate = System.nanoTime() + ESPERA * 1_000_000L;
                for (long falta = ESPERA; falta > 0; falta = (ate - System.nanoTime()) / 1_000_000) {
                    DatagramPacket veio = new DatagramPacket(new byte[9000], 9000);
                    ouvido.setSoTimeout((int) falta);
                    try {
                        ouvido.receive(veio);
                    } catch (SocketTimeoutException e) {
                        break;
                    }
                    String nome = nomeDe(veio.getData(), veio.getLength(), servico);
                    if (nome != null) achados.put(veio.getAddress().getHostAddress(), nome);
                }
            }
        }
        return achados;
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

    /** Os endereços da casa com esta porta aberta, sem nome. */
    static Map<String, String> comPortaAberta(Rede rede, String meuEndereco, int porta) throws InterruptedException {
        Map<String, String> achados = new ConcurrentSkipListMap<>();
        String casa = meuEndereco.substring(0, meuEndereco.lastIndexOf('.') + 1);
        ExecutorService turma = Executors.newFixedThreadPool(PORTAS_AO_MESMO_TEMPO);
        for (int fim = 1; fim < 255; fim++) {
            String endereco = casa + fim;
            turma.execute(() -> {
                try (Socket ligacao = rede.ligacao()) {
                    ligacao.connect(new InetSocketAddress(InetAddress.getByName(endereco), porta), ESPERA_DA_PORTA);
                    achados.put(endereco, "");
                } catch (IOException e) {
                    // Ninguém nesse endereço, ou não é uma TV.
                }
            });
        }
        turma.shutdown();
        turma.awaitTermination(20, TimeUnit.SECONDS);
        return achados;
    }
}
