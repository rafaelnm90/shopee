package quero.ver.ajudante;

import android.content.Context;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;
import android.text.style.LeadingMarginSpan;
import android.text.style.RelativeSizeSpan;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.Switch;
import android.widget.TextView;
import java.util.function.Consumer;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Uma TV na tela do ajudante: o nome dela, que se toca para mudar, a chave de olhar ou não para ela e, como o servidor conta
 * (servidor/como_esta.js), se está ativa, o que está passando, quanto já foi e o que a pessoa pode fazer.
 */
final class Cartao extends LinearLayout {
    private static final String SINAL = "\u25CF";
    private static final String VENDO = "Vendo: ";

    /** A da TV dele (Guardado.java). */
    final String chave;
    private final Pecas pecas;
    private final Consumer<JSONObject> aoTocar;
    private final LinearLayout dizeres;
    private final LinearLayout botoes;

    /** O `aoTocar` recebe o botão do servidor em que a pessoa tocou. */
    Cartao(Context contexto, Pecas pecas, JSONObject tv, Runnable aoMudarONome, Consumer<Boolean> aoMexerNaChave, Consumer<JSONObject> aoTocar) {
        super(contexto);
        chave = Guardado.chave(tv);
        this.pecas = pecas;
        this.aoTocar = aoTocar;
        setOrientation(VERTICAL);
        setBackgroundResource(R.drawable.cartao);
        setPadding(pecas.dp(16), pecas.dp(8), pecas.dp(16), pecas.dp(16));

        TextView nome = pecas.letras(Guardado.nome(tv), 18, 700, R.color.texto);
        nome.setCompoundDrawablesRelativeWithIntrinsicBounds(0, 0, R.drawable.lapis, 0);
        nome.setCompoundDrawablePadding(pecas.dp(8));
        nome.setGravity(Gravity.CENTER_VERTICAL);
        nome.setMinHeight(pecas.dp(48));
        nome.setBackgroundResource(R.drawable.toque);
        nome.setOnClickListener(ele -> aoMudarONome.run());
        // O lápis fica junto do nome, e não na outra ponta da linha.
        LinearLayout lugarDoNome = new LinearLayout(contexto);
        lugarDoNome.addView(nome);

        Switch olha = new Switch(contexto);
        olha.setChecked(Guardado.olha(tv));
        olha.setContentDescription("Olhar para " + Guardado.nome(tv));
        olha.setMinWidth(pecas.dp(48));
        olha.setMinHeight(pecas.dp(48));
        olha.setOnCheckedChangeListener((ele, ligado) -> aoMexerNaChave.accept(ligado));

        LinearLayout alto = new LinearLayout(contexto);
        alto.setGravity(Gravity.CENTER_VERTICAL);
        alto.addView(lugarDoNome, new LayoutParams(0, LayoutParams.WRAP_CONTENT, 1));
        alto.addView(olha);
        dizeres = pecas.coluna();
        botoes = pecas.coluna();
        pecas.por(this, alto, 0);
        pecas.por(this, dizeres, 0);
        pecas.por(this, botoes, 0);
        dizer(Guardado.olha(tv) ? "Vendo como ela está…" : "Não olho para ela.");
    }

    /** Uma frase no lugar de tudo o que ela mostra, para quando não se sabe como está. */
    void dizer(String frase) {
        trocar(dizeres, frase, () -> pecas.por(dizeres, pecas.letras(frase, 16, 500, R.color.apoio), 0));
        trocar(botoes, "", () -> {});
    }

    /** Como ela está agora: {ativa, estado, vendo, foi, texto, botoes}. */
    void mostrar(JSONObject agora) {
        trocar(dizeres, agora.toString(), () -> {
            boolean ativa = agora.optBoolean("ativa");
            SpannableString estado = colorir(SINAL, ativa ? R.color.ligada : R.color.apoio, "  " + agora.optString("estado"));
            estado.setSpan(new RelativeSizeSpan(1.4f), 0, SINAL.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            // A segunda linha começa debaixo da primeira letra, e não do sinal.
            estado.setSpan(new LeadingMarginSpan.Standard(0, pecas.dp(20)), 0, estado.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            pecas.por(dizeres, pecas.letras(estado, 16, 600, ativa ? R.color.texto : R.color.apoio), 0);
            if (!agora.optString("vendo").isEmpty()) pecas.por(dizeres, pecas.letras(colorir(VENDO, R.color.apoio, agora.optString("vendo")), 20, 700, R.color.texto), 10);
            if (!agora.isNull("foi")) porABarra(agora.optInt("foi"));
            if (!agora.optString("texto").isEmpty()) pecas.por(dizeres, pecas.letras(agora.optString("texto"), 16, 450, R.color.apoio), 8);
        });
        JSONArray quais = agora.optJSONArray("botoes");
        trocar(botoes, String.valueOf(quais), () -> {
            for (int i = 0; quais != null && i < quais.length(); i++) {
                JSONObject qual = quais.optJSONObject(i);
                pecas.por(botoes, pecas.botao(qual.optString("rotulo"), 16, R.color.texto, R.drawable.botao_do_cartao, () -> aoTocar.accept(qual)), i == 0 ? 14 : 8);
            }
        });
    }

    /** Enche o lugar de novo, só se mudou: a cada olhada, o botão que se refizesse à toa perderia o dedo que já está nele. */
    private static void trocar(LinearLayout lugar, String oQue, Runnable encher) {
        if (oQue.equals(lugar.getTag())) return;
        lugar.setTag(oQue);
        lugar.removeAllViews();
        encher.run();
    }

    /** A frase com o começo de outra cor. */
    private SpannableString colorir(String comeco, int cor, String resto) {
        SpannableString frase = new SpannableString(comeco + resto);
        frase.setSpan(new ForegroundColorSpan(getContext().getColor(cor)), 0, comeco.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        return frase;
    }

    /** Quanto do que está passando já foi, de 0 a 100. */
    private void porABarra(int foi) {
        ProgressBar barra = new ProgressBar(getContext(), null, android.R.attr.progressBarStyleHorizontal);
        barra.setProgressDrawable(getContext().getDrawable(R.drawable.barra));
        barra.setProgress(foi);
        LayoutParams lugar = new LayoutParams(LayoutParams.MATCH_PARENT, pecas.dp(6));
        lugar.topMargin = pecas.dp(10);
        dizeres.addView(barra, lugar);
    }
}
