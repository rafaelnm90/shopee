package quero.ver.ajudante;

import android.content.Context;
import android.graphics.Color;
import android.text.Layout;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;
import android.text.style.LeadingMarginSpan;
import android.text.style.RelativeSizeSpan;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.View;
import android.widget.Button;
import android.widget.ImageButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.Switch;
import android.widget.TextView;
import java.util.function.Consumer;
import org.json.JSONArray;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Tecla;

/**
 * Uma TV na tela do ajudante: o nome dela e o do Wi-Fi em que está, que se tocam para mudar, a chave de olhar ou não para ela e, como o
 * servidor conta (servidor/como_esta.js), se está em uso, o que está passando, quanto já foi, o controle remoto dela e o que mais a pessoa
 * pode fazer.
 */
final class Cartao extends LinearLayout {
    private static final String SINAL = "\u25CF";
    private static final String VAO_DO_SINAL = "  ";
    private static final String VENDO = "Vendo: ";
    /** A cor do sinal da TV que ele não acha, até o servidor mandar outra. */
    private static final String APAGADO = "#bdb8f0";
    /** Quanto se vê da tecla que espera a TV. */
    private static final float ESPERANDO = 0.45f;

    /** A da TV dele (Guardado.java). */
    final String chave;
    private final Pecas pecas;
    private final Consumer<Tecla> aoApertar;
    private final Consumer<JSONObject> aoTocar;
    private final TextView wifi;
    private final LinearLayout dizeres;
    private final LinearLayout controle;
    private final LinearLayout botoes;
    private JSONObject tv;
    /** Se ele não a achou, ou nem a procura: ela fica à parte, só com o nome e o Wi-Fi. */
    private boolean longe;
    /** Se ela já respondeu nesta tela: é então que o celular conta em qual Wi-Fi os dois estão. */
    private boolean respondeu;
    /** A do sinal dela, que vem do servidor: assim, trocar uma não pede outra versão daqui. */
    private String cor = APAGADO;

    /** O `aoApertar` recebe a tecla do controle em que a pessoa tocou, e o `aoTocar`, o botão do servidor. */
    Cartao(Context contexto, Pecas pecas, JSONObject tv, Runnable aoMudarONome, Consumer<Boolean> aoMexerNaChave, Consumer<Tecla> aoApertar, Consumer<JSONObject> aoTocar) {
        super(contexto);
        chave = Guardado.chave(tv);
        this.tv = tv;
        this.pecas = pecas;
        this.aoApertar = aoApertar;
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
        controle = new LinearLayout(contexto);
        controle.setGravity(Gravity.CENTER);
        botoes = pecas.coluna();
        for (View parte : new View[] {alto, dizeres, controle, botoes}) pecas.por(this, parte, 0);
        aprendeu(tv);
        dizer("Vendo como ela está…");
    }

    /** A ficha dela como ficou depois de uma olhada, que pode ter descoberto o nome do Wi-Fi. */
    void aprendeu(JSONObject ficha) {
        tv = ficha;
        porOWifi();
    }

    /** Se ele a procura e não acha. Dela só se mostra em que Wi-Fi está, e é ali que fica o sinal. */
    private boolean procurada() {
        return longe && olhada();
    }

    private void porOWifi() {
        String qual = Guardado.wifi(tv);
        String oQue = qual.isEmpty() ? "Toque para pôr o nome do Wi-Fi" : "Wi-Fi " + qual;
        if (procurada()) comOSinal(wifi, oQue);
        else wifi.setText(oQue);
        // O que ele ainda vai saber sozinho, por ela ou pelo celular, a pessoa não precisa escrever.
        boolean vaiSaber = Guardado.vaiContarOWifi(tv) || (!respondeu && Wifi.contaONome(getContext()));
        wifi.setVisibility(qual.isEmpty() && vaiSaber ? GONE : VISIBLE);
    }

    boolean respondeu() {
        return respondeu;
    }

    /** A olhada que diria como a TV ficou não teve resposta: a tecla que a esperava volta a valer. */
    void soltar() {
        for (int i = 0; i < controle.getChildCount(); i++) {
            controle.getChildAt(i).setEnabled(true);
            controle.getChildAt(i).setAlpha(1);
        }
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
            if (frase.isEmpty()) return;
            TextView letras = pecas.letras(frase, 16, 500, R.color.apoio);
            if (procurada()) comOSinal(letras, frase);
            pecas.por(dizeres, letras, 4);
        });
        for (LinearLayout lugar : new LinearLayout[] {controle, botoes}) trocar(lugar, "", () -> {});
    }

    /** Ele não a achou, ou nem a procura. Do que ela mostra, não há o que dizer. */
    void porLonge() {
        longe = true;
        porOWifi();
        dizer(!olhada() ? "Não olho para ela." : wifi.getVisibility() == GONE ? "Ainda não sei o nome do Wi-Fi dela. Anoto sozinho quando a encontrar." : "");
    }

    /** Como ela está agora: {ativa, cor, estado, vendo, foi, texto, destaque, controle, botoes, longe}. */
    void mostrar(JSONObject agora) {
        cor = agora.optString("cor", APAGADO);
        if (agora.optBoolean("longe")) {
            porLonge();
            return;
        }
        longe = false;
        respondeu = true;
        porOWifi();
        trocar(dizeres, agora.toString(), () -> {
            TextView estado = pecas.letras("", 16, 600, agora.optBoolean("ativa") ? R.color.texto : R.color.apoio);
            comOSinal(estado, agora.optString("estado"));
            pecas.por(dizeres, estado, 4);
            if (!agora.optString("vendo").isEmpty()) pecas.por(dizeres, pecas.letras(colorir(VENDO, getContext().getColor(R.color.apoio), agora.optString("vendo")), 20, 700, R.color.texto), 10);
            if (!agora.isNull("foi")) porABarra(agora.optInt("foi"));
            if (!agora.optString("texto").isEmpty()) pecas.por(dizeres, pecas.letras(agora.optString("texto"), 16, 450, R.color.apoio), 8);
            if (!agora.optString("destaque").isEmpty()) pecas.por(dizeres, pecas.letras(agora.optString("destaque"), 16, 600, R.color.amarelo), 8);
        });
        JSONArray teclas = agora.optJSONArray("controle");
        trocar(controle, String.valueOf(teclas), () -> {
            for (int i = 0; teclas != null && i < teclas.length(); i++) porATecla(teclas.optJSONObject(i));
        });
        JSONArray quais = agora.optJSONArray("botoes");
        trocar(botoes, String.valueOf(quais), () -> {
            for (int i = 0; quais != null && i < quais.length(); i++) {
                pecas.por(botoes, botao(quais.optJSONObject(i)), i == 0 ? 14 : 8);
            }
        });
    }

    /**
     * Uma tecla do controle da TV, {tecla, rotulo}, só com o desenho: o rótulo é para quem não vê a tela. As setas ficam prontas para o
     * toque seguinte; a do meio, que pausa ou toca, espera a olhada que vem depois dela, e que diz como a TV ficou, se ela contar.
     */
    private void porATecla(JSONObject qual) {
        Tecla tecla = Tecla.de(qual.optString("tecla"));
        if (tecla == null) return;
        boolean doMeio = !tecla.anda();
        ImageButton botao = new ImageButton(getContext());
        botao.setImageResource(Pecas.desenhoDa(tecla));
        botao.setImageTintList(getContext().getColorStateList(doMeio ? R.color.tinta : R.color.texto));
        botao.setBackgroundResource(doMeio ? R.drawable.controle_aceso : R.drawable.controle);
        botao.setScaleType(ImageView.ScaleType.FIT_CENTER);
        int folga = pecas.dp(doMeio ? 18 : 15);
        botao.setPadding(folga, folga, folga, folga);
        botao.setContentDescription(qual.optString("rotulo"));
        botao.setOnClickListener(ele -> {
            ele.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
            if (doMeio) {
                ele.setEnabled(false);
                ele.setAlpha(ESPERANDO);
                controle.setTag(null);
            }
            aoApertar.accept(tecla);
        });
        int lado = pecas.dp(doMeio ? 72 : 56);
        LayoutParams lugar = new LayoutParams(lado, lado);
        int doLado = pecas.dp(doMeio ? 20 : 0);
        // O mesmo tanto em cima e embaixo: a diferença entre os dois empurraria para fora da linha a que está no meio dela.
        int folgaDaLinha = pecas.dp(12);
        lugar.setMargins(doLado, folgaDaLinha, doLado, folgaDaLinha);
        controle.addView(botao, lugar);
    }

    /**
     * O que o servidor manda, {rotulo, fazendo} e o que ele faz. O que demora diz que está `fazendo`, até a olhada seguinte pôr os botões
     * de novo.
     */
    private Button botao(JSONObject qual) {
        Button botao = pecas.botao(qual.optString("rotulo"), 16, R.color.texto, R.drawable.botao_do_cartao, () -> aoTocar.accept(qual));
        if (qual.has("fazendo")) botao.setOnClickListener(ele -> {
            botao.setEnabled(false);
            botao.setText(qual.optString("fazendo"));
            botoes.setTag(null);
            aoTocar.accept(qual);
        });
        return botao;
    }

    /** Enche o lugar de novo, só se mudou: a cada olhada, o botão que se refizesse à toa perderia o dedo que já está nele. */
    private static void trocar(LinearLayout lugar, String oQue, Runnable encher) {
        if (oQue.equals(lugar.getTag())) return;
        lugar.setTag(oQue);
        lugar.removeAllViews();
        encher.run();
    }

    /** Escreve ali a frase com o sinal da TV na frente. */
    private void comOSinal(TextView ali, String oQue) {
        SpannableString frase = colorir(SINAL, Color.parseColor(cor), VAO_DO_SINAL + oQue);
        frase.setSpan(new RelativeSizeSpan(1.4f), 0, SINAL.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        // A segunda linha começa debaixo da primeira letra, e não do sinal, com a letra do tamanho que a pessoa quiser.
        float recuo = Layout.getDesiredWidth(frase, 0, SINAL.length() + VAO_DO_SINAL.length(), ali.getPaint());
        frase.setSpan(new LeadingMarginSpan.Standard(0, Math.round(recuo)), 0, frase.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        ali.setText(frase);
    }

    /** A frase com o começo de outra cor. */
    private static SpannableString colorir(String comeco, int qual, String resto) {
        SpannableString frase = new SpannableString(Pecas.semPartir(comeco + resto));
        frase.setSpan(new ForegroundColorSpan(qual), 0, comeco.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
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
