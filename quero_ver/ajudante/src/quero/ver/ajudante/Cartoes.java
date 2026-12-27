package quero.ver.ajudante;

import android.content.Context;
import android.os.Build;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

/**
 * As TVs da pessoa na tela do ajudante, em dois grupos: as que ele achou, com o que passa em cada uma, e as outras, de que basta dizer em
 * que Wi-Fi estão. Quem tem uma TV em cada casa sempre tem alguma longe, e isso não é um erro.
 */
final class Cartoes extends LinearLayout {
    private final Pecas pecas;
    /** O que fazer quando ele não achou nenhuma. */
    private final TextView recado;
    private final LinearLayout perto;
    private final TextView titulo;
    private final LinearLayout outras;
    /** Na ordem em que a pessoa as ligou, a última primeiro. */
    private final List<Cartao> todos = new ArrayList<>();

    Cartoes(Context contexto, Pecas pecas) {
        super(contexto);
        this.pecas = pecas;
        setOrientation(VERTICAL);
        recado = pecas.letras("", 17, 600, R.color.texto);
        recado.setLineSpacing(0, 1.25f);
        perto = pecas.coluna();
        titulo = pecas.letras("", 20, 700, R.color.texto);
        if (Build.VERSION.SDK_INT >= 28) titulo.setAccessibilityHeading(true);
        outras = pecas.coluna();
        pecas.por(this, recado, 20);
        pecas.por(this, perto, 0);
        pecas.por(this, titulo, 28);
        pecas.por(this, outras, 0);
        dizer("");
    }

    void por(Cartao cartao) {
        todos.add(cartao);
    }

    /** As que ele olha, na mesma ordem em que o servidor as conta. */
    List<Cartao> olhadas() {
        return todos.stream().filter(Cartao::olhada).collect(Collectors.toList());
    }

    /** Vazio é não haver o que dizer. */
    void dizer(String oQueFazer) {
        recado.setText(oQueFazer);
        recado.setVisibility(oQueFazer.isEmpty() ? GONE : VISIBLE);
    }

    /** Põe cada cartão no grupo dele. Se nenhum mudou, não mexe em nada: o dedo da pessoa pode estar na chave de um. */
    void arrumar() {
        List<View> achadas = new ArrayList<>();
        List<View> longe = new ArrayList<>();
        for (Cartao cartao : todos) (cartao.longe() ? longe : achadas).add(cartao);
        if (!saoEstes(perto, achadas) || !saoEstes(outras, longe)) {
            perto.removeAllViews();
            outras.removeAllViews();
            for (View cartao : achadas) pecas.por(perto, cartao, 16);
            for (View cartao : longe) pecas.por(outras, cartao, 12);
        }
        titulo.setText(achadas.isEmpty() ? "Suas TVs" : "Suas outras TVs");
        titulo.setVisibility(longe.isEmpty() ? GONE : VISIBLE);
    }

    private static boolean saoEstes(LinearLayout lugar, List<View> cartoes) {
        if (lugar.getChildCount() != cartoes.size()) return false;
        for (int i = 0; i < cartoes.size(); i++) if (lugar.getChildAt(i) != cartoes.get(i)) return false;
        return true;
    }
}
