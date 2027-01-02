package quero.ver.ajudante;

import static java.util.Map.entry;

import android.content.Context;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.Switch;
import android.widget.TextView;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import quero.ver.ajudante.tv.Tecla;

/** As peças de que a tela do ajudante é feita, com as cores e a letra do Quero Ver. */
final class Pecas {
    /** O das quatro setas é um só, que se vira. */
    private static final Map<Tecla, Integer> DESENHOS = Map.ofEntries(entry(Tecla.VOLTAR, R.drawable.voltar), entry(Tecla.TOCAR, R.drawable.tocar), entry(Tecla.PAUSAR, R.drawable.pausar),
            entry(Tecla.TROCAR, R.drawable.trocar), entry(Tecla.ADIANTAR, R.drawable.adiantar), entry(Tecla.CIMA, R.drawable.cima), entry(Tecla.BAIXO, R.drawable.cima),
            entry(Tecla.ESQUERDA, R.drawable.cima), entry(Tecla.DIREITA, R.drawable.cima), entry(Tecla.SAIR, R.drawable.sair), entry(Tecla.INICIO, R.drawable.inicio),
            entry(Tecla.MAIS, R.drawable.mais), entry(Tecla.MENOS, R.drawable.menos), entry(Tecla.MUDO, R.drawable.mudo), entry(Tecla.LIGAR, R.drawable.ligar));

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

    /** Uma chave de ligar e desligar com o nome dela ao lado, de uma ponta à outra da linha. */
    Switch chave(String rotulo, boolean ligada, Consumer<Boolean> acao) {
        Switch chave = new Switch(contexto);
        vestir(chave, rotulo, 18, 650, R.color.texto);
        chave.setMinHeight(dp(48));
        chave.setSwitchPadding(dp(14));
        chave.setChecked(ligada);
        chave.setOnCheckedChangeListener((ela, agora) -> acao.accept(agora));
        return chave;
    }

    /** Uma tecla do controle da TV, só com o desenho, a tantos dp da beirada do fundo. O rótulo é para quem não vê a tela. */
    ImageButton tecla(Tecla qual, String rotulo, int cor, int fundo, int folga) {
        ImageButton tecla = new ImageButton(contexto);
        tecla.setImageResource(desenhoDa(qual));
        tecla.setImageTintList(contexto.getColorStateList(cor));
        tecla.setBackgroundResource(fundo);
        tecla.setScaleType(ImageView.ScaleType.FIT_CENTER);
        tecla.setPadding(dp(folga), dp(folga), dp(folga), dp(folga));
        tecla.setContentDescription(rotulo);
        return tecla;
    }

    private void vestir(TextView peca, CharSequence dizeres, int tamanho, int peso, int cor) {
        peca.setText(dizeres instanceof String ? semPartir((String) dizeres) : dizeres);
        peca.setTextSize(tamanho);
        peca.setTextColor(contexto.getColor(cor));
        peca.setTypeface(contexto.getResources().getFont(R.font.archivo));
        peca.setFontVariationSettings("'wght' " + peso);
        peca.setLineSpacing(0, 1.15f);
    }

    /** Um passo a passo num cartão, com o número de cada passo em destaque. Entre asteriscos vêm os nomes que a pessoa procura na TV. */
    LinearLayout passos(List<String> quais) {
        LinearLayout cartao = cartao();
        for (String qual : quais) {
            TextView numero = letras(String.valueOf(cartao.getChildCount() + 1), 16, 800, R.color.tinta);
            numero.setGravity(Gravity.CENTER);
            numero.setMinWidth(dp(30));
            numero.setMinHeight(dp(30));
            numero.setBackgroundResource(R.drawable.numero);
            LinearLayout passo = new LinearLayout(contexto);
            passo.addView(numero);
            passo.addView(letras(comOsNomes(qual), 18, 500, R.color.apoio), aoLado());
            por(cartao, passo, cartao.getChildCount() == 0 ? 0 : 18);
        }
        return cartao;
    }

    /** O que ele espera, com a roda que gira ao lado. */
    LinearLayout espera(String dizeres) {
        LinearLayout espera = new LinearLayout(contexto);
        espera.setGravity(Gravity.CENTER_VERTICAL);
        espera.addView(new ProgressBar(contexto), new LinearLayout.LayoutParams(dp(30), dp(30)));
        espera.addView(letras(dizeres, 17, 600, R.color.ciano), aoLado());
        return espera;
    }

    /** O lugar das letras ao lado de um sinal: o resto da linha. */
    private LinearLayout.LayoutParams aoLado() {
        LinearLayout.LayoutParams lugar = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1);
        lugar.setMarginStart(dp(14));
        return lugar;
    }

    private CharSequence comOsNomes(String passo) {
        SpannableStringBuilder frase = new SpannableStringBuilder();
        boolean nome = false;
        for (String pedaco : passo.split("\\*")) {
            int onde = frase.length();
            frase.append(pedaco);
            if (nome) frase.setSpan(new ForegroundColorSpan(contexto.getColor(R.color.texto)), onde, frase.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            nome = !nome;
        }
        return frase;
    }

    /** Uma lista de opções num cartão só, uma por linha. */
    LinearLayout lista() {
        LinearLayout lista = coluna();
        lista.setBackgroundResource(R.drawable.cartao);
        lista.setPadding(dp(16), dp(4), dp(16), dp(4));
        lista.setDividerDrawable(contexto.getDrawable(R.drawable.risca));
        lista.setShowDividers(LinearLayout.SHOW_DIVIDER_MIDDLE);
        return lista;
    }

    /** Uma linha da lista, com a seta de que se pode tocar nela. */
    TextView opcao(String rotulo, Runnable acao) {
        TextView opcao = letras(rotulo, 18, 600, R.color.texto);
        opcao.setCompoundDrawablesRelativeWithIntrinsicBounds(0, 0, R.drawable.seta, 0);
        opcao.setGravity(Gravity.CENTER_VERTICAL);
        opcao.setMinHeight(dp(52));
        opcao.setBackgroundResource(R.drawable.toque);
        opcao.setOnClickListener(ela -> acao.run());
        return opcao;
    }

    /** Uma coluna com o fundo de cartão. */
    LinearLayout cartao() {
        LinearLayout cartao = coluna();
        cartao.setBackgroundResource(R.drawable.cartao);
        cartao.setPadding(dp(16), dp(18), dp(16), dp(18));
        return cartao;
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
