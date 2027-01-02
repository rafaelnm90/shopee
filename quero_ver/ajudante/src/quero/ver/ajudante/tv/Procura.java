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
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Uma procura pelas TVs da casa: pergunta na rede quem é uma e, ao mesmo tempo, bate nas portas delas em cada endereço da casa. Há
 * roteador que não passa a pergunta adiante, e o Fire TV com a depuração desligada só atende na porta do DIAL (FireTv.java).
 */
public final class Procura {
    private interface Apresentacao {
        /** O nome e o número da TV que está neste endereço. */
        String[] nomeEId(Rede rede, Identidade identidade, String endereco) throws IOException, JSONException;
    }

    /** O que fazer com a ligação que um aparelho aceitou. */
    private interface Atendeu {
        void em(String endereco, Socket ligacao) throws IOException;
    }

    /** O nome com que cada marca responde na rede e as portas em que atende. */
    private enum Marca {
        GOOGLE("google", "_androidtvremote2._tcp.local", GoogleTv::nomeEId, GoogleTv.COMANDOS),
        LG("lg", "urn:lge-com:service:webos-second-screen:1", Lg::nomeEId, Lg.CIFRADA, Lg.SIMPLES),
        SAMSUNG("samsung", "urn:samsung.com:device:RemoteControlReceiver:1", Samsung::nomeEId, Samsung.PORTA),
        FIRE("fire", "_amzn-wplay._tcp.local", FireTv::nomeEId, Android.PORTA);

        final String tipo;
        final String servico;
        final Apresentacao apresentacao;
        final int[] portas;

        Marca(String tipo, String servico, Apresentacao apresentacao, int... portas) {
            this.tipo = tipo;
            this.servico = servico;
            this.apresentacao = apresentacao;
            this.portas = portas;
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
    /** A pergunta comum, e a de quem quer a resposta só para si (https://www.rfc-editor.org/rfc/rfc6762#section-5.4). */
    private static final int A_TODOS = 1;
    private static final int SO_A_MIM = A_TODOS | 0x8000;
    /** Vezes que a pergunta sai (um recado de rede pode se perder) e quanto se espera por respostas depois de cada uma. */
    private static final int VEZES = 3;
    private static final int ESPERA = 1200;
    /** A TV pelo Wi-Fi pode demorar quase um segundo para atender a primeira batida. */
    private static final int ESPERA_DA_PORTA = 1200;
    /** Quanto se espera pela resposta de quem já atendeu, que pode ser um aparelho que fala outra coisa. */
    private static final int ESPERA_DA_RESPOSTA = 3000;
    private static final int PORTAS_AO_MESMO_TEMPO = 256;

    private final Rede rede;
    private final Identidade identidade;
    /** Os endereços em que há um aparelho, seja ele o que for: o que atende na porta em que se bate ou diz que ali não há ninguém. */
    private final Set<String> aparelhos = ConcurrentHashMap.newKeySet();
    /** As TVs que já disseram quem são, "marca endereço" cada uma. */
    private final Set<String> conhecidas = new HashSet<>();
    /** Os que atendem na porta do DIAL e, deles, os que são um Fire TV, com a depuração ligada ou não. */
    private final Set<String> noDial = ConcurrentHashMap.newKeySet();
    private final Set<String> fireTvs = ConcurrentHashMap.newKeySet();
    private final JSONObject relato = new JSONObject();

    public Procura(Rede rede, Identidade identidade) {
        this.rede = rede;
        this.identidade = identidade;
    }

    /**
     * As TVs achadas, {tipo, nome, id, endereco} cada uma e, no Fire TV com a depuração desligada, `fechada`. O `meuEndereco` é o do
     * celular no Wi-Fi de casa; sem ele, só pergunta, sem bater em porta nenhuma.
     */
    public List<JSONObject> procurar(String meuEndereco) throws InterruptedException {
        if (meuEndereco == null) return quemSao(contar("responderam", quemResponde()), false);
        List<String> daCasa = new ArrayList<>();
        String comeco = meuEndereco.substring(0, meuEndereco.lastIndexOf('.') + 1);
        for (int fim = 1; fim < 255; fim++) if (!meuEndereco.equals(comeco + fim)) daCasa.add(comeco + fim);
        // Uma que responde não quer dizer que todas respondam: as portas são batidas sempre.
        CompletableFuture<Map<Marca, Map<String, String>>> perguntas = CompletableFuture.supplyAsync(this::quemResponde);
        Map<Marca, Map<String, String>> abertas = comPortaAberta(daCasa);
        List<JSONObject> tvs = quemSao(contar("responderam", perguntas.join()), false);
        tvs.addAll(quemSao(abertas, true));
        tvs.addAll(fechadas());
        return tvs;
    }

    /** A TV que atende neste endereço, que a pessoa leu nos ajustes dela, como as da `procurar`. Vazia é ninguém. */
    public List<JSONObject> em(String endereco) throws InterruptedException {
        List<JSONObject> tvs = quemSao(comPortaAberta(List.of(endereco)), false);
        tvs.addAll(fechadas());
        return tvs;
    }

    /** Se alguém atende no endereço desta TV, {tipo, endereco}, como as da marca dela: a que está longe demora a não responder. */
    public boolean atende(JSONObject tv) throws InterruptedException {
        for (Marca marca : Marca.values()) if (marca.tipo.equals(tv.optString("tipo"))) return atende(tv, marca.portas);
        return false;
    }

    /** Se a TV deste endereço, de qualquer marca que seja um Android, está com a depuração ligada, que é o que abre a porta dela. */
    public boolean comDepuracao(JSONObject tv) throws InterruptedException {
        return atende(tv, Android.PORTA);
    }

    private boolean atende(JSONObject tv, int... portas) throws InterruptedException {
        AtomicBoolean atendeu = new AtomicBoolean();
        Map<Integer, Atendeu> nelas = new HashMap<>();
        for (int porta : portas) nelas.put(porta, (endereco, ligacao) -> atendeu.set(true));
        bater(List.of(tv.optString("endereco")), nelas);
        return atendeu.get();
    }

    /** Em quantos dos endereços em que bateu há um aparelho. */
    public int aparelhos() {
        return aparelhos.size();
    }

    /**
     * O que esta procura viu, só em números, para se saber por que ela não achou uma TV: quantas de cada marca responderam, quantas portas
     * delas estão abertas, quantos aparelhos atendem na do DIAL, quantos deles são um Fire TV e quantos aparelhos há.
     */
    public JSONObject relato() throws JSONException {
        return relato.put("dial", noDial.size()).put("fireTvs", fireTvs.size()).put("aparelhos", aparelhos());
    }

    private Map<Marca, Map<String, String>> contar(String oQue, Map<Marca, Map<String, String>> achadas) {
        try {
            JSONObject quantas = new JSONObject();
            for (Marca marca : achadas.keySet()) quantas.put(marca.tipo, achadas.get(marca).size());
            relato.put(oQue, quantas);
            return achadas;
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Se ela já disse quem é. A porta do Fire TV é a da depuração de qualquer Android: a da Google TV que a tem aberta não é outra TV. */
    private boolean conhece(Marca marca, String endereco) {
        return conhecidas.stream().anyMatch(outra -> outra.endsWith(" " + endereco) && (marca == Marca.FIRE || outra.startsWith(marca.tipo)));
    }

    /**
     * Pergunta a cada uma quem ela é. Na porta da depuração, um celular da casa perguntaria na tela dele se deixa o ajudante mandar nele, e
     * por isso a achada só por ela leva a dúvida no nome.
     */
    private List<JSONObject> quemSao(Map<Marca, Map<String, String>> achadas, boolean soPelaPorta) {
        List<JSONObject> tvs = new ArrayList<>();
        for (Marca marca : achadas.keySet()) {
            for (Map.Entry<String, String> achada : achadas.get(marca).entrySet()) {
                String endereco = achada.getKey();
                if (conhece(marca, endereco)) continue;
                try {
                    String[] nomeEId = marca.apresentacao.nomeEId(rede, identidade, endereco);
                    String nome = achada.getValue().isEmpty() ? nomeEId[0] : achada.getValue();
                    boolean naDuvida = soPelaPorta && marca == Marca.FIRE && "".equals(nomeEId[1]) && !fireTvs.contains(endereco);
                    tvs.add(ficha(marca, naDuvida ? nome + " ou outro Android (" + endereco + ")" : nome, nomeEId[1], endereco));
                    conhecidas.add(marca.tipo + " " + endereco);
                } catch (IOException | JSONException e) {
                    // Respondeu e não atende, ou a porta aberta era de outra coisa: não é uma TV que dê para ligar.
                }
            }
        }
        return tvs;
    }

    /** O endereço e o nome, quando ele vem na resposta, de cada aparelho da rede que é uma TV destas marcas. */
    private Map<Marca, Map<String, String>> quemResponde() {
        Map<Marca, Map<String, String>> achadas = new EnumMap<>(Marca.class);
        try (DatagramSocket ouvido = rede.recado()) {
            for (int vez = 0; vez < VEZES; vez++) {
                for (Marca marca : Marca.values()) {
                    // À pergunta comum, o Android novo responde a todos, onde ele não ouve; e o antigo pode não entender a outra.
                    if (marca.peloMdns()) for (int resposta : new int[] {SO_A_MIM, A_TODOS}) mandar(ouvido, pergunta(marca.servico, resposta), MDNS);
                    else mandar(ouvido, perguntaDoSsdp(marca.servico), SSDP);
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
        } catch (IOException e) {
            // A rede não deixou perguntar a todos de uma vez: ainda há as portas.
        }
        return achadas;
    }

    private static void mandar(DatagramSocket ouvido, byte[] pergunta, InetSocketAddress aQuem) throws IOException {
        ouvido.send(new DatagramPacket(pergunta, pergunta.length, aQuem));
    }

    private static byte[] perguntaDoSsdp(String servico) {
        return ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 1\r\nST: " + servico + "\r\n\r\n").getBytes(StandardCharsets.US_ASCII);
    }

    private static boolean respondeuPor(DatagramPacket veio, String servico) {
        String resposta = new String(veio.getData(), 0, veio.getLength(), StandardCharsets.UTF_8);
        Matcher qual = SERVICO_DO_SSDP.matcher(resposta);
        return resposta.startsWith("HTTP/1.1 200") && qual.find() && qual.group(1).equalsIgnoreCase(servico);
    }

    private static byte[] pergunta(String servico, int resposta) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream saida = new DataOutputStream(bytes);
        for (int n : new int[] {0, 0, 1, 0, 0, 0}) saida.writeShort(n);
        for (String parte : servico.split("\\.")) {
            saida.writeByte(parte.length());
            saida.writeBytes(parte);
        }
        saida.writeByte(0);
        saida.writeShort(APELIDO);
        saida.writeShort(resposta);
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

    /** A ficha de uma TV achada. O número null é o do Fire TV que está com a depuração desligada. */
    private static JSONObject ficha(Marca marca, String nome, String id, String endereco) throws JSONException {
        JSONObject ficha = new JSONObject().put("tipo", marca.tipo).put("nome", nome).put("id", id == null ? "" : id).put("endereco", endereco);
        return id == null ? ficha.put("fechada", true) : ficha;
    }

    /** Os Fire TV da casa em que só a porta do DIAL atendeu: falta a pessoa ligar a depuração nos ajustes deles. */
    private List<JSONObject> fechadas() {
        List<JSONObject> tvs = new ArrayList<>();
        try {
            for (String endereco : fireTvs) if (!conhece(Marca.FIRE, endereco)) tvs.add(ficha(Marca.FIRE, FireTv.NOME, null, endereco));
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
        return tvs;
    }

    /** Quais destes endereços têm aberta uma das portas de cada marca, sem nome. De passagem, acha também os Fire TV pelo DIAL. */
    private Map<Marca, Map<String, String>> comPortaAberta(List<String> enderecos) throws InterruptedException {
        Map<Marca, Map<String, String>> achadas = new EnumMap<>(Marca.class);
        Map<Integer, Atendeu> portas = new HashMap<>();
        for (Marca marca : Marca.values()) {
            Map<String, String> dela = new ConcurrentSkipListMap<>();
            achadas.put(marca, dela);
            for (int porta : marca.portas) portas.put(porta, (endereco, ligacao) -> dela.put(endereco, ""));
        }
        portas.put(FireTv.DIAL, (endereco, ligacao) -> {
            noDial.add(endereco);
            ligacao.setSoTimeout(ESPERA_DA_RESPOSTA);
            if (FireTv.ehUm(ligacao)) fireTvs.add(endereco);
        });
        bater(enderecos, portas);
        return contar("portas", achadas);
    }

    /** Bate em cada uma destas portas de todos estes endereços, muitas ao mesmo tempo. */
    private void bater(List<String> enderecos, Map<Integer, Atendeu> portas) throws InterruptedException {
        ExecutorService turma = Executors.newFixedThreadPool(Math.min(PORTAS_AO_MESMO_TEMPO, enderecos.size() * portas.size()));
        for (String endereco : enderecos) {
            for (Map.Entry<Integer, Atendeu> porta : portas.entrySet()) turma.execute(() -> {
                try (Socket ligacao = rede.ligacao()) {
                    ligacao.connect(new InetSocketAddress(InetAddress.getByName(endereco), porta.getKey()), ESPERA_DA_PORTA);
                    aparelhos.add(endereco);
                    porta.getValue().em(endereco, ligacao);
                } catch (IOException e) {
                    // Quem recusa está lá, e não é uma TV desta marca; o silêncio é de um endereço sem ninguém.
                    if (String.valueOf(e.getMessage()).toLowerCase(Locale.ROOT).contains("refused")) aparelhos.add(endereco);
                }
            });
        }
        turma.shutdown();
        turma.awaitTermination(20, TimeUnit.SECONDS);
    }
}
