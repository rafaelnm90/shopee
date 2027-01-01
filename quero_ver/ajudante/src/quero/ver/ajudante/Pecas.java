package quero.ver.ajudante;

import android.content.Context;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.util.Map;
import quero.ver.ajudante.tv.Tecla;

/** As peças de que a tela do ajudante é feita, com as cores e a letra do Quero Ver. */
final class Pecas {
    private static final Map<Tecla, Integer> DESENHOS = Map.of(Tecla.VOLTAR, R.drawable.voltar, Tecla.TOCAR, R.drawable.tocar, Tecla.PAUSAR, R.drawable.pausar,
            Tecla.TROCAR, R.drawable.trocar, Tecla.ADIANTAR, R.drawable.adiantar);

    private final Context contexto;

    Pecas(Context contexto) {
        this.contexto = contexto;
    }

    int dp(int medida) {
        return Math.round(medida * contexto.getResources().getDisplayMetrics().density);
    }

    /** A frase em que "T1 E3" não se parte entre duas linhas. */
    static String semPartir(String frase) {
        return frase.replaceAll("\\bT(\\d+) E(?=\\d)", "T$1\u00A0E");
    }

    /** O desenho desta tecla, como no controle remoto. */
    static int desenhoDa(Tecla tecla) {
        return DESENHOS.get(tecla);
    }

    /** O `peso` é o da letra: 400 é a comum, e 700, a grossa. */
    TextView letras(CharSequence dizeres, int tamanho, int peso, int cor) {
        TextView letras = new TextView(contexto);
        vestir(letras, dizeres, tamanho, peso, cor);
        return letras;
    }

    Button botao(String rotulo, int tamanho, int cor, int fundo, Runnable acao) {
        Button botao = new Button(contexto);
        vestir(botao, rotulo, tamanho, 700, cor);
        botao.setAllCaps(false);
        botao.setBackgroundResource(fundo);
        botao.setStateListAnimator(null);
        botao.setOnClickListener(ela -> acao.run());
        return botao;
    }

    private void vestir(TextView peca, CharSequence dizeres, int tamanho, int peso, int cor) {
        peca.setText(dizeres instanceof String ? semPartir((String) dizeres) : dizeres);
        peca.setTextSize(tamanho);
        peca.setTextColor(contexto.getColor(cor));
        peca.setTypeface(contexto.getResources().getFont(R.font.archivo));
        peca.setFontVariationSettings("'wght' " + peso);
        peca.setLineSpacing(0, 1.15f);
    }

    /** Uma coluna: o que entra nela fica embaixo do que já está. */
    LinearLayout coluna() {
        LinearLayout coluna = new LinearLayout(contexto);
        coluna.setOrientation(LinearLayout.VERTICAL);
        return coluna;
    }

    /** Põe a peça no fim da coluna, de um lado ao outro, a tantos dp da de cima. */
    void por(LinearLayout coluna, View peca, int acima) {
        LinearLayout.LayoutParams lugar = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lugar.topMargin = dp(acima);
        coluna.addView(peca, lugar);
    }
}
