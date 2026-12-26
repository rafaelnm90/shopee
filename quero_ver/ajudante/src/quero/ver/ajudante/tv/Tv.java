package quero.ver.ajudante.tv;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.Map;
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

    /** Antes de ligar o celular a ela, a pessoa tem de mexer nos ajustes da TV. A mensagem é para ela ler. */
    public static final class FaltaPreparar extends IOException {
        FaltaPreparar(String oQueFazer) {
            super(oQueFazer);
        }
    }

    private static final int ESPERA = 5000;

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

    /** Outra casa pode ter outra TV neste mesmo endereço: a que diz um número diferente do desta não é ela. */
    protected final void conferirQuemE(String id) throws IOException {
        String meu = ficha.optString("id");
        if (!meu.isEmpty() && !id.isEmpty() && !meu.equals(id)) throw new IOException("quem atende neste endereço é outra TV");
    }

    /** Liga o celular a ela, com a ajuda da pessoa. Devolve false se ela desistiu. */
    public abstract boolean ligar(Pessoa pessoa) throws IOException, InterruptedException;

    /** O que a TV está mostrando agora. */
    public abstract Map<String, Object> olhar() throws IOException;

    /** O mesmo e, no aplicativo que não conta o que toca, em `aFundo`, o que o servidor pediu para ler nele: {código: [leituras]}. As que não sabem ler só olham. */
    public Map<String, Object> olhar(JSONObject leituras) throws IOException {
        return olhar();
    }

    /** Abre na TV o endereço de um título, que ela entrega ao aplicativo do streaming dele. As que não sabem fazer isso não fazem nada. */
    public void abrir(String link) throws IOException {}
}
