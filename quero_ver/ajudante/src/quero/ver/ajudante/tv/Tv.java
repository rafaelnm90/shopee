package quero.ver.ajudante.tv;

import java.io.IOException;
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
    }

    /** A TV não conhece este celular, ou o esqueceu: falta ligá-lo a ela de novo. */
    public static final class NaoConhece extends IOException {
        NaoConhece(Throwable porque) {
            super("a TV não conhece este celular", porque);
        }
    }

    protected final Rede rede;
    protected final Identidade identidade;
    protected final String endereco;

    protected Tv(Rede rede, Identidade identidade, String endereco) {
        this.rede = rede;
        this.identidade = identidade;
        this.endereco = endereco;
    }

    /** A TV guardada no celular, ou achada pela Procura: {tipo, nome, id, endereco}. */
    public static Tv de(JSONObject ficha, Rede rede, Identidade identidade) {
        return new GoogleTv(rede, identidade, ficha.optString("endereco"));
    }

    /** Liga o celular a ela, com a ajuda da pessoa. Devolve false se ela desistiu. */
    public abstract boolean ligar(Pessoa pessoa) throws IOException, InterruptedException;

    /** O que a TV está mostrando agora. */
    public abstract Map<String, Object> olhar() throws IOException;

    /** Abre na TV o endereço de um título, que ela entrega ao aplicativo do streaming dele. */
    public abstract void abrir(String endereco) throws IOException;
}
