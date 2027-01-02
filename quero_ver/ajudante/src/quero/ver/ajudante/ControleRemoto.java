package quero.ver.ajudante;

import android.content.Context;
import android.util.Log;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.KeyEvent;
import android.view.View;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.List;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Tecla;
import quero.ver.ajudante.tv.Toques;
import quero.ver.ajudante.tv.Tv;

/**
 * O controle remoto inteiro de uma TV, para quando o dela some: ligar e desligar, as setas em volta do OK, voltar, início, o volume e o que
 * anda no vídeo. Cada toque vai do celular direto à TV, por uma conversa que dura enquanto ele está à vista (tv/Toques.java), e com o dedo
 * parado numa tecla ela se repete. O volume da TV em que um Fire TV está encaixado vai por outro caminho (Volume.java).
 */
final class ControleRemoto extends LinearLayout {
    /** De quanto em quanto tempo vai de novo a tecla em que o dedo continua, em milésimos de segundo. */
    private static final int DE_NOVO = 160;
    /** Por quanto tempo, sem nenhum toque, a tela do celular continua acesa. */
    private static final int ACESA = 5 * 60_000;
    /** As TVs que são um Android têm uma tecla só para o play e a pausa. */
    private static final List<String> COM_UMA_SO = List.of("google", "fire");
    private static final String NAO_RESPONDE = "A TV não está respondendo. Se ela estiver desligada, ligue no botão dela: este controle volta a valer sozinho.";

    private final Pecas pecas;
    private final Guardado guardado;
    private final JSONObject tv;
    private final TextView como;
    private final TextView doVolume;
    private final Runnable apagar = () -> setKeepScreenOn(false);
    private Toques toques;
    /** O da outra TV, ou null quando as teclas do volume vão com as outras. */
    private Volume volume;
    private boolean perguntouDoVolume;

    /** O `titulo` é o nome da TV, já vestido, e o `aoEscolherOVolume` mostra os jeitos de mexer no volume da que não tem o dela. */
    ControleRemoto(Context contexto, Pecas pecas, JSONObject tv, TextView titulo, Runnable aoEscolherOVolume) {
        super(contexto);
        this.pecas = pecas;
        this.tv = tv;
        guardado = new Guardado(contexto);
        setOrientation(VERTICAL);

        LinearLayout alto = linha();
        alto.addView(titulo, new LayoutParams(0, LayoutParams.WRAP_CONTENT, 1));
        redonda(alto, Tecla.LIGAR, "Ligar ou desligar a TV", 0);
        pecas.por(this, alto, 0);
        como = pecas.letras("", 16, 500, R.color.ciano);
        pecas.por(this, como, 4);

        LayoutParams doMeio = new LayoutParams(LayoutParams.WRAP_CONTENT, LayoutParams.WRAP_CONTENT);
        doMeio.gravity = Gravity.CENTER_HORIZONTAL;
        doMeio.topMargin = pecas.dp(14);
        addView(roda(), doMeio);

        LinearLayout daTela = linha();
        comNome(daTela, Tecla.SAIR, "Voltar", 0);
        comNome(daTela, Tecla.INICIO, "Início", 12);
        pecas.por(this, daTela, 18);

        LinearLayout som = linha();
        LinearLayout barra = linha();
        barra.setBackgroundResource(R.drawable.comprida);
        TextView rotulo = pecas.letras("Volume", 16, 600, R.color.apoio);
        rotulo.setGravity(Gravity.CENTER);
        rotulo.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        solta(barra, Tecla.MENOS, "Abaixar o volume");
        barra.addView(rotulo, new LayoutParams(0, LayoutParams.WRAP_CONTENT, 1));
        solta(barra, Tecla.MAIS, "Aumentar o volume");
        som.addView(barra, new LayoutParams(0, LayoutParams.WRAP_CONTENT, 1));
        redonda(som, Tecla.MUDO, "Tirar ou pôr o som", 12);
        pecas.por(this, som, 12);
        doVolume = pecas.letras("", 15, 500, R.color.apoio);
        doVolume.setGravity(Gravity.CENTER_VERTICAL);
        doVolume.setMinHeight(pecas.dp(48));
        doVolume.setBackgroundResource(R.drawable.toque);
        doVolume.setVisibility(GONE);
        doVolume.setOnClickListener(ela -> aoEscolherOVolume.run());
        pecas.por(this, doVolume, 4);

        LinearLayout doVideo = linha();
        doVideo.setGravity(Gravity.CENTER);
        redonda(doVideo, Tecla.VOLTAR, "Voltar o vídeo um pouco", 0);
        if (COM_UMA_SO.contains(tv.optString("tipo"))) {
            redonda(doVideo, Tecla.TROCAR, "Pausar ou dar play", 20);
        } else {
            redonda(doVideo, Tecla.PAUSAR, "Pausar", 12);
            redonda(doVideo, Tecla.TOCAR, "Dar play", 12);
        }
        redonda(doVideo, Tecla.ADIANTAR, "Avançar o vídeo um pouco", COM_UMA_SO.contains(tv.optString("tipo")) ? 20 : 12);
        pecas.por(this, doVideo, 14);
    }

    /* As peças. */

    private LinearLayout linha() {
        LinearLayout linha = new LinearLayout(getContext());
        linha.setGravity(Gravity.CENTER_VERTICAL);
        return linha;
    }

    /** As quatro setas, que são uma só, virada, em volta do OK. */
    private View roda() {
        FrameLayout roda = new FrameLayout(getContext());
        roda.setBackgroundResource(R.drawable.roda);
        roda.setMinimumWidth(pecas.dp(248));
        roda.setMinimumHeight(pecas.dp(248));
        List<Tecla> setas = List.of(Tecla.CIMA, Tecla.DIREITA, Tecla.BAIXO, Tecla.ESQUERDA);
        List<String> rotulos = List.of("Para cima", "Para a direita", "Para baixo", "Para a esquerda");
        List<Integer> lados = List.of(Gravity.TOP | Gravity.CENTER_HORIZONTAL, Gravity.RIGHT | Gravity.CENTER_VERTICAL, Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL,
                Gravity.LEFT | Gravity.CENTER_VERTICAL);
        for (int i = 0; i < setas.size(); i++) {
            View seta = valer(pecas.tecla(setas.get(i), rotulos.get(i), R.color.texto, R.drawable.na_roda, 22), setas.get(i));
            seta.setRotation(90 * i);
            roda.addView(seta, new FrameLayout.LayoutParams(pecas.dp(80), pecas.dp(80), lados.get(i)));
        }
        Button ok = valer(pecas.botao("OK", 22, R.color.tinta, R.drawable.ok, () -> {}), Tecla.OK);
        roda.addView(ok, new FrameLayout.LayoutParams(pecas.dp(88), pecas.dp(88), Gravity.CENTER));
        return roda;
    }

    private void redonda(LinearLayout onde, Tecla tecla, String rotulo, int aoLado) {
        boolean acesa = tecla == Tecla.TROCAR;
        por(onde, valer(pecas.tecla(tecla, rotulo, acesa ? R.color.tinta : R.color.texto, acesa ? R.drawable.controle_aceso : R.drawable.controle, acesa ? 18 : 15), tecla), acesa ? 72 : 56, aoLado);
    }

    /** Dentro de uma barra, que já faz as vezes de fundo. */
    private void solta(LinearLayout onde, Tecla tecla, String rotulo) {
        por(onde, valer(pecas.tecla(tecla, rotulo, R.color.texto, R.drawable.na_roda, 15), tecla), 56, 0);
    }

    private void por(LinearLayout onde, View tecla, int lado, int aoLado) {
        LayoutParams lugar = new LayoutParams(pecas.dp(lado), pecas.dp(lado));
        lugar.setMarginStart(pecas.dp(onde.getChildCount() == 0 ? 0 : aoLado));
        onde.addView(tecla, lugar);
    }

    /** Uma tecla com o desenho e o nome, que divide a linha com a outra. */
    private void comNome(LinearLayout onde, Tecla tecla, String nome, int aoLado) {
        LinearLayout botao = valer(linha(), tecla);
        botao.setGravity(Gravity.CENTER);
        botao.setBackgroundResource(R.drawable.comprida);
        botao.setContentDescription(nome);
        ImageView desenho = new ImageView(getContext());
        desenho.setImageResource(Pecas.desenhoDa(tecla));
        botao.addView(desenho, new LayoutParams(pecas.dp(24), pecas.dp(24)));
        TextView rotulo = pecas.letras(nome, 17, 600, R.color.texto);
        rotulo.setPadding(pecas.dp(10), 0, 0, 0);
        botao.addView(rotulo);
        LayoutParams lugar = new LayoutParams(0, pecas.dp(56), 1);
        lugar.setMarginStart(pecas.dp(aoLado));
        onde.addView(botao, lugar);
    }

    /** Faz o botão valer por esta tecla, e por ela de novo e de novo enquanto o dedo não sair dele. */
    private <T extends View> T valer(T botao, Tecla tecla) {
        botao.setOnClickListener(ele -> {
            ele.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
            tocar(tecla, false);
        });
        if (tecla.repete()) botao.setOnLongClickListener(ele -> {
            repetir(ele, tecla);
            return true;
        });
        return botao;
    }

    private void repetir(View botao, Tecla tecla) {
        if (!botao.isPressed()) return;
        botao.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
        tocar(tecla, true);
        botao.postDelayed(() -> repetir(botao, tecla), DE_NOVO);
    }

    /* Os toques. */

    private void tocar(Tecla tecla, boolean deNovo) {
        manterAcesa();
        if (tecla.doVolume() && volume != null) volume.mandar(tecla, deNovo);
        else if (toques == null) return;
        else if (deNovo) toques.repetir(tecla);
        else toques.tocar(tecla);
    }

    /** Os botões de volume do celular mexem no da TV. Devolve se esta tecla dele é uma das duas. */
    boolean doCelular(int qual, boolean deNovo) {
        if (!ehDoVolume(qual)) return false;
        tocar(qual == KeyEvent.KEYCODE_VOLUME_UP ? Tecla.MAIS : Tecla.MENOS, deNovo);
        return true;
    }

    static boolean ehDoVolume(int qual) {
        return qual == KeyEvent.KEYCODE_VOLUME_UP || qual == KeyEvent.KEYCODE_VOLUME_DOWN;
    }

    /** Quem está com o controle na mão olha para a TV, e não pode achar o celular apagado a cada toque. */
    private void manterAcesa() {
        setKeepScreenOn(true);
        removeCallbacks(apagar);
        postDelayed(apagar, ACESA);
    }

    /* A conversa com a TV dura enquanto ele está à vista. */

    @Override protected void onWindowVisibilityChanged(int visivel) {
        super.onWindowVisibilityChanged(visivel);
        if (visivel == VISIBLE) pegar();
        else largar();
    }

    private void pegar() {
        if (toques != null) return;
        dizer("Ligando à TV…", R.color.ciano);
        manterAcesa();
        toques = new Toques(this::tvDeAgora, new Toques.Ouvinte() {
            @Override public void atende(boolean temVolume) {
                post(() -> {
                    if (!temVolume) volumeDeFora();
                    podeUsar(temVolume || volume != null);
                });
            }

            @Override public void foram(List<Tecla> teclas) {
                for (Tecla tecla : teclas) Vigia.apertou(tv.optString("nome"), tecla);
            }

            @Override public void naoAtende(Exception porque) {
                Log.w(Vigia.REGISTRO, "o controle não chegou à TV: " + porque);
                post(() -> dizer(porque(porque), R.color.amarelo));
            }
        });
    }

    private void largar() {
        if (toques != null) toques.close();
        toques = null;
        removeCallbacks(apagar);
        setKeepScreenOn(false);
    }

    private Tv tvDeAgora() throws IOException, GeneralSecurityException {
        JSONObject ficha = guardado.guardada(tv);
        Wifi wifi = Wifi.agora(getContext());
        if (ficha == null || wifi == null) throw new SemWifi();
        return Tv.de(ficha, wifi, guardado.identidade());
    }

    private static final class SemWifi extends IOException {}

    private static String porque(Exception falhou) {
        if (falhou instanceof SemWifi) return "O celular está sem Wi-Fi, e a TV só atende quem está no mesmo Wi-Fi que ela.";
        if (falhou instanceof Tv.NaoConhece) return "A TV esqueceu este celular. Para ligá-lo a ela de novo, volte e toque em Pôr outra TV.";
        return NAO_RESPONDE;
    }

    private void podeUsar(boolean comVolume) {
        dizer(comVolume ? "Pode usar. Os botões de volume do celular também mexem no da TV." : "Pode usar.", R.color.apoio);
    }

    private void dizer(String frase, int cor) {
        como.setText(frase);
        como.setTextColor(getContext().getColor(cor));
    }

    /* O volume que não é desta TV. */

    private void volumeDeFora() {
        JSONObject ficha = guardado.guardada(tv);
        JSONObject jeito = ficha == null ? null : ficha.optJSONObject("volume");
        volume = Volume.de(getContext(), jeito);
        doVolume.setText(volume == null ? "O volume não mexe? Toque aqui." : "Para o volume, aponte o celular para a TV. Não mexe? Toque aqui.");
        doVolume.setVisibility(VISIBLE);
        if (jeito == null && Volume.temRaio(getContext()) && !perguntouDoVolume) descobrir();
    }

    /** Se o Fire TV souber de que marca é a TV em que está, o jeito dela passa a valer sem a pessoa escolher nada. */
    private void descobrir() {
        perguntouDoVolume = true;
        new Thread(() -> {
            try {
                JSONObject veio = Volume.jeitos(getContext(), tv);
                if (veio.isNull("parece")) return;
                guardado.guardarVolume(tv, veio.getJSONArray("jeitos").getJSONObject(veio.getInt("parece")));
                post(() -> {
                    volumeDeFora();
                    podeUsar(volume != null);
                });
            } catch (IOException | GeneralSecurityException | JSONException e) {
                Log.w(Vigia.REGISTRO, "não descobri o volume: " + e);
            }
        }, "volume").start();
    }
}
