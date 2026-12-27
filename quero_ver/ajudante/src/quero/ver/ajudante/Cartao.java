package quero.ver.ajudante;

import android.content.Context;
import android.text.Layout;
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
 * Uma TV na tela do ajudante: o nome dela e o do Wi-Fi em que está, que se tocam para mudar, a chave de olhar ou não para ela e, como o
 * servidor conta (servidor/como_esta.js), se está em uso, o que está passando, quanto já foi e o que a pessoa pode fazer.
 */
final class Cartao extends LinearLayout {
    private static final String SINAL = "\u25CF";
    private static final String VAO_DO_SINAL = "  ";
    private static final String VENDO = "Vendo: ";

    /** A da TV dele (Guardado.java). */
    final String chave;
    private final Pecas pecas;
    private final Consumer<JSONObject> aoTocar;
    private final TextView wifi;
    private final LinearLayout dizeres;
    private final LinearLayout botoes;
    private JSONObject tv;
    /** Se ele não a achou, ou nem a procura: ela fica à parte, só com o nome e o Wi-Fi. */
    private boolean longe;

    /** O `aoTocar` recebe o botão do servidor em que a pessoa tocou. */
    Cartao(Context contexto, Pecas pecas, JSONObject tv, Runnable aoMudarONome, Consumer<Boolean> aoMexerNaChave, Consumer<JSONObject> aoTocar) {
        super(contexto);
        chave = Guardado.chave(tv);
        this.tv = tv;
        this.pecas = pecas;
        this.aoTocar = aoTocar;
        setOrientation(VERTICAL);
        setBackgroundResource(R.drawable.cartao);
        setPadding(pecas.dp(16), pecas.dp(8), pecas.dp(16), pecas.dp(16));

        TextView nome = pecas.letras(Guardado.nome(tv), 18, 700, R.color.texto);
        nome.setCompoundDrawablesRelativeWithIntrinsicBounds(0, 0, R.drawable.lapis, 0);
        nome.setCompoundDrawablePadding(pecas.dp(8));
        nome.setGravity(Gravity.CENTER_VERTICAL);
        wifi = pecas.letras("", 15, 500, R.color.apoio);
        LinearLayout nomes = pecas.coluna();
        nomes.setGravity(Gravity.CENTER_VERTICAL);
        nomes.setMinimumHeight(pecas.dp(48));
        nomes.setBackgroundResource(R.drawable.toque);
        nomes.setOnClickListener(eles -> aoMudarONome.run());
        // Cada um só da largura dele: o lápis fica junto do nome, e não na outra ponta da linha.
        for (TextView qual : new TextView[] {nome, wifi}) nomes.addView(qual, new LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT));
        LinearLayout lugarDosNomes = new LinearLayout(contexto);
        lugarDosNomes.addView(nomes);

        Switch olha = new Switch(contexto);
        olha.setChecked(Guardado.olha(tv));
        olha.setContentDescription("Olhar para " + Guardado.nome(tv));
        olha.setMinWidth(pecas.dp(48));
        olha.setMinHeight(pecas.dp(48));
        olha.setOnCheckedChangeListener((ele, ligado) -> aoMexerNaChave.accept(ligado));

        LinearLayout alto = new LinearLayout(contexto);
        alto.setGravity(Gravity.CENTER_VERTICAL);
        alto.addView(lugarDosNomes, new LayoutParams(0, LayoutParams.WRAP_CONTENT, 1));
        alto.addView(olha);
        dizeres = pecas.coluna();
        botoes = pecas.coluna();
        pecas.por(this, alto, 0);
        pecas.por(this, dizeres, 0);
        pecas.por(this, botoes, 0);
        aprendeu(tv);
        dizer("Vendo como ela está…");
    }

    /** A ficha dela como ficou depois de uma olhada, que pode ter descoberto o nome do Wi-Fi. Da que não o conta, só a pessoa sabe. */
    void aprendeu(JSONObject ficha) {
        tv = ficha;
        String qual = Guardado.wifi(tv);
        wifi.setText(qual.isEmpty() ? "Toque para pôr o nome do Wi-Fi" : "Wi-Fi " + qual);
        wifi.setVisibility(qual.isEmpty() && Guardado.vaiContarOWifi(tv) ? GONE : VISIBLE);
    }

    boolean longe() {
        return longe;
    }

    /** Se é uma das que ele olha. */
    boolean olhada() {
        return Guardado.olha(tv);
    }

    /** Uma frase no lugar de tudo o que ela mostra, para quando não se sabe como está. Vazia é nada a dizer. */
    void dizer(String frase) {
        trocar(dizeres, frase, () -> {
            if (!frase.isEmpty()) pecas.por(dizeres, pecas.letras(frase, 16, 500, R.color.apoio), 4);
        });
        trocar(botoes, "", () -> {});
    }

    /** Ele não a achou, ou nem a procura. Do que ela mostra, não há o que dizer. */
    void porLonge() {
        longe = true;
        dizer(!olhada() ? "Não olho para ela." : wifi.getVisibility() == GONE ? "Ainda não sei o nome do Wi-Fi dela. Anoto sozinho quando a encontrar." : "");
    }

    /** Como ela está agora: {ativa, emEspera, estado, vendo, foi, texto, botoes, longe}. */
    void mostrar(JSONObject agora) {
        if (agora.optBoolean("longe")) {
            porLonge();
            return;
        }
        longe = false;
        trocar(dizeres, agora.toString(), () -> {
            pecas.por(dizeres, comOSinal(agora), 4);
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

    /** Como a TV está, com o sinal na frente: verde na que está em uso, amarelo na que espera, conectada, e apagado na outra. */
    private TextView comOSinal(JSONObject agora) {
        boolean ativa = agora.optBoolean("ativa");
        int cor = agora.optBoolean("emEspera") ? R.color.amarelo : ativa ? R.color.ligada : R.color.apoio;
        SpannableString frase = colorir(SINAL, cor, VAO_DO_SINAL + agora.optString("estado"));
        frase.setSpan(new RelativeSizeSpan(1.4f), 0, SINAL.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        TextView letras = pecas.letras(frase, 16, 600, ativa ? R.color.texto : R.color.apoio);
        // A segunda linha começa debaixo da primeira letra, e não do sinal, com a letra do tamanho que a pessoa quiser.
        float recuo = Layout.getDesiredWidth(frase, 0, SINAL.length() + VAO_DO_SINAL.length(), letras.getPaint());
        frase.setSpan(new LeadingMarginSpan.Standard(0, Math.round(recuo)), 0, frase.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        letras.setText(frase);
        return letras;
    }

    /** A frase com o começo de outra cor. */
    private SpannableString colorir(String comeco, int cor, String resto) {
        SpannableString frase = new SpannableString(Pecas.semPartir(comeco + resto));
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
