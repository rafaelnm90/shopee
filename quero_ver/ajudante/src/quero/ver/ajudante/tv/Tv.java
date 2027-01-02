package quero.ver.ajudante.tv;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InterruptedIOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Map;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Uma TV da casa, de qualquer marca: como o celular se liga a ela, uma vez, e como pergunta o que ela está mostrando.
 *
 * O que ela conta vai para o servidor do Quero Ver com os nomes que ele espera (servidor/ajudante.js), e só o que ela souber:
 * `ligada`, `app` (o código do aplicativo), `nome` (o do aplicativo), `titulo`, `mais`, `temporada`, `episodio`, `tocando`,
 * `posicao` e `duracao`, em milésimos de segundo, e `cru`, a resposta dela como veio.
 */
public abstract class Tv {
    /** Quem está com o celular na mão enquanto a TV é ligada a ele. */
    public interface Pessoa {
        /** O código que apareceu na TV. `errado` é o pedido depois de um que não era o dela. Null é a desistência. */
        String codigo(boolean errado) throws InterruptedException;

        /** A TV vai perguntar algo na tela dela, e a resposta é pelo controle remoto. Os `dizeres` contam o que escolher. */
        void olharParaATv(String dizeres);
    }

    /** A TV não conhece este celular, ou o esqueceu: falta ligá-lo a ela de novo. */
    public static final class NaoConhece extends IOException {
        NaoConhece(Throwable porque) {
            super("a TV não conhece este celular", porque);
        }
    }

    /** Antes de ligar o celular a ela, a pessoa tem de mexer nos ajustes da TV. A mensagem é o que ela respondeu. */
    public static final class FaltaPreparar extends IOException {
        FaltaPreparar(String oQueDisse) {
            super(oQueDisse);
        }
    }

    /** Quem pergunta a ela o nome do Wi-Fi em que está. Vazio é a que não o sabe dizer. */
    protected interface QualWifi {
        String nome() throws IOException, JSONException;
    }

    private static final int ESPERA = 5000;
    /** O Wi-Fi de uma TV quase nunca muda, e uma pergunta por hora basta. */
    private static final long VALE_O_WIFI = 60 * 60_000;
    /** Quanto a TV que acaba de acordar leva para mostrar a tela inicial dela: o que se abre antes disso fica atrás dela. */
    protected static final int ACORDANDO = 3000;
    /** O vão entre um toque e o seguinte da mesma tecla, como o do dedo no controle. */
    protected static final int ENTRE_TOQUES = 200;
    /** O que se responde ao servidor da que não acordou para abrir o que ele pediu. */
    protected static final String CONTINUA_DESLIGADA = "continua desligada";
    /** E, ao desligar, da que já estava apagada e da que recebe o pedido sem dizer nada. */
    protected static final String JA_DESLIGADA = "já estava desligada";
    protected static final String MANDEI_DESLIGAR = "mandei desligar";
    /** Em bytes. A foto da tela, a maior página que se pede a uma TV, não chega perto disto. */
    private static final int MAIOR_PAGINA = 8 << 20;

    protected final Rede rede;
    protected final Identidade identidade;
    /** {tipo, nome, id, endereco} e o que mais a marca precise lembrar da TV, como a chave que ela deu. */
    protected final JSONObject ficha;
    protected final String endereco;

    protected Tv(Rede rede, Identidade identidade, JSONObject ficha) {
        this.rede = rede;
        this.identidade = identidade;
        this.ficha = ficha;
        endereco = ficha.optString("endereco");
    }

    /** A TV guardada no celular, ou achada pela Procura. O que ela ensinar pelo caminho entra na própria `ficha`. */
    public static Tv de(JSONObject ficha, Rede rede, Identidade identidade) {
        return switch (ficha.optString("tipo")) {
            case "lg" -> new Lg(rede, identidade, ficha);
            case "samsung" -> new Samsung(rede, identidade, ficha);
            case "fire" -> new FireTv(rede, identidade, ficha);
            default -> new GoogleTv(rede, identidade, ficha);
        };
    }

    /** Uma ligação com ela sem cifra, para as portas que só atendem assim. */
    protected final Socket ligacaoAberta(int porta) throws IOException {
        Socket aberta = rede.ligacao();
        try {
            aberta.connect(new InetSocketAddress(endereco, porta), ESPERA);
            aberta.setSoTimeout(ESPERA);
            return aberta;
        } catch (IOException e) {
            aberta.close();
            throw e;
        }
    }

    /** Pede uma página a quem atendeu nesta ligação. A `versao` é a da regra: pela 1.0, a resposta vem inteira, e não aos pedaços. */
    private static DataInputStream pedir(Socket ligacao, String caminho, String versao) throws IOException {
        String pedido = "GET " + caminho + " HTTP/" + versao + "\r\nHost: " + ligacao.getInetAddress().getHostAddress() + ":" + ligacao.getPort() + "\r\nConnection: close\r\n\r\n";
        ligacao.getOutputStream().write(pedido.getBytes(StandardCharsets.US_ASCII));
        return new DataInputStream(new BufferedInputStream(ligacao.getInputStream()));
    }

    private static boolean achou(DataInputStream resposta) throws IOException {
        return Conversa.linha(resposta).matches("HTTP/1\\.\\d 200\\b.*");
    }

    /** Se quem atendeu nesta ligação tem esta página. */
    protected static boolean tem(Socket ligacao, String caminho) throws IOException {
        return achou(pedir(ligacao, caminho, "1.1"));
    }

    /** Uma página que a TV serve nesta ligação, que se fecha no fim. Null é a que ela não tem. */
    protected static byte[] pagina(Socket ligacao, String caminho) throws IOException {
        try (Socket tv = ligacao) {
            DataInputStream entrada = pedir(tv, caminho, "1.0");
            boolean tem = achou(entrada);
            int tamanho = MAIOR_PAGINA;
            for (String linha = Conversa.linha(entrada); !linha.isEmpty(); linha = Conversa.linha(entrada))
                if (linha.toLowerCase(Locale.ROOT).matches("content-length: *\\d{1,7}")) tamanho = Math.min(tamanho, Integer.parseInt(linha.replaceAll("\\D", "")));
            if (!tem) return null;
            ByteArrayOutputStream corpo = new ByteArrayOutputStream();
            for (int letra; corpo.size() < tamanho && (letra = entrada.read()) >= 0; ) corpo.write(letra);
            return corpo.toByteArray();
        }
    }

    /**
     * Guarda na ficha, em `wifi`, o nome do Wi-Fi em que ela está, que é o que diz à pessoa para qual passar o celular. A pergunta vem
     * depois de ela contar o que mostra, que vale mais: a que não a responde não estraga a olhada.
     */
    protected final void aprenderWifi(QualWifi pergunta) {
        long agora = System.currentTimeMillis();
        if (agora - ficha.optLong("wifiEm") < VALE_O_WIFI) return;
        try {
            ficha.put("wifiEm", agora);
            String nome = pergunta.nome();
            if (!nome.isEmpty()) ficha.put("wifi", nome);
        } catch (IOException | JSONException e) {
            // Vale o que ela tiver dito antes.
        }
    }

    /** Se isto é o que uma TV põe no lugar do nome do Wi-Fi que esconde, como a Fire TV faz, e não o nome. */
    protected static boolean escondido(String nome) {
        return nome.matches("[Xx*]+");
    }

    /** A `ficha` de quando o ajudante tomava por nome o que a TV põe no lugar dele, sem isso: a pergunta é feita de novo. */
    public static JSONObject semOEscondido(JSONObject ficha) {
        if (escondido(ficha.optString("wifi"))) for (String campo : new String[] {"wifi", "wifiEm"}) ficha.remove(campo);
        return ficha;
    }

    /** Outra casa pode ter outra TV neste mesmo endereço: a que diz um número diferente do desta não é ela. */
    protected final void conferirQuemE(String id) throws IOException {
        String meu = ficha.optString("id");
        if (!meu.isEmpty() && !id.isEmpty() && !meu.equals(id)) throw new IOException("quem atende neste endereço é outra TV");
    }

    /** Liga o celular a ela, com a ajuda da pessoa. Devolve false se ela desistiu. */
    public abstract boolean ligar(Pessoa pessoa) throws IOException, InterruptedException;

    /**
     * O que a TV está mostrando agora. As `leituras` são o que o servidor pediu para ler no aplicativo que não conta o que toca, {código:
     * [leituras]}, e o que se leu nele vem em `aFundo`, da que se deixa ler.
     */
    public abstract Map<String, Object> olhar(JSONObject leituras) throws IOException;

    /** Aperta esta tecla do controle remoto dela, tantas vezes seguidas, e fica sabendo, da que conta, se o vídeo atendeu. */
    public abstract void apertar(Tecla tecla, int vezes) throws IOException;

    /** O controle remoto inteiro dela, com a conversa já aberta. */
    abstract Remoto remoto() throws IOException;

    /**
     * O que ela sabe da TV em que está encaixada, da que é só um aparelho: é por isso que o servidor descobre a marca da outra, que é quem
     * tem o volume (servidor/infravermelho.js). As que são uma TV não dizem nada.
     */
    public String emQualTv() throws IOException {
        return "";
    }

    /**
     * Desliga a TV, como a pessoa pediu no timer, e devolve o que ela respondeu. Em quase todas, o que desliga também liga: a que já está
     * desligada fica como está. Depois do pedido, ela pode sumir da rede sem responder, e isso não é um erro.
     */
    public abstract String desligar() throws IOException;

    /**
     * Liga o celular à depuração dela, com a ajuda da pessoa: é só por ali que a Google TV conta o ponto e a pausa. Devolve o que ela disse
     * de si, ou null se a pessoa não aceitou o celular. A que está com a depuração desligada é a FaltaPreparar.
     */
    public String depurar(Pessoa pessoa) throws IOException, InterruptedException {
        throw new IOException("esta TV não tem o que ligar");
    }

    /** Uma foto do que está na tela dela agora, em JPG. O erro de quem não a dá diz por quê. */
    public byte[] foto() throws IOException {
        throw new IOException("esta TV não tira fotos da tela");
    }

    /**
     * Abre na TV o que o servidor pediu: {link, aplicativos, acordar, pedidos}, o endereço do título, que ela entrega ao aplicativo do
     * streaming dele, os códigos que esse aplicativo pode ter nela, se é um toque da pessoa, que pode ligar a TV, e, na LG, os pedidos
     * dela (Lg.java). As que não sabem fazer isso não fazem nada. Devolve o que ela respondeu, ou null.
     */
    public String abrir(JSONObject pedido) throws IOException {
        return null;
    }

    /** Espera a TV atender ao que se pediu a ela. */
    protected static void esperar(long ms) throws IOException {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new InterruptedIOException();
        }
    }
}
