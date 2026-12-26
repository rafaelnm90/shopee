package quero.ver.ajudante;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.provider.Settings;
import android.text.InputFilter;
import android.text.InputType;
import android.text.method.DigitsKeyListener;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.function.Consumer;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Procura;
import quero.ver.ajudante.tv.Tv;

/**
 * A tela do ajudante: liga o celular ao Quero Ver e às TVs, uma vez só, e depois diz como estão. O Quero Ver a abre em
 * quero-ver-ajudante://ligar, com o endereço dele e um convite; pelo ícone, ela continua do ponto em que parou.
 */
public final class Tela extends Activity {
    private static final int AVISOS = 1;
    private static final int BATERIA = 2;
    private static final int OLHAR_DE_NOVO = 5000;
    private static final String DESISTIU = "";

    private Guardado guardado;
    private ScrollView rolagem;
    private LinearLayout coluna;
    /** Muda a cada tela nova: o que foi pedido numa e só chegou depois dela não vale mais. */
    private int vez;
    /** O convite que veio do Quero Ver e a pessoa ainda não aceitou. */
    private Uri convite;
    private boolean pediuPermissoes;
    private boolean saiu;
    /** O que a tela de agora faz quando a pessoa volta a ela. Null é a que fica como estava. */
    private Runnable aoVoltar;
    /** Se foi o Quero Ver que a abriu, e a pessoa não saiu dela desde então: para voltar a ele, basta sair da frente. */
    private boolean chamada;
    private boolean nasInformacoes;

    @Override protected void onCreate(Bundle antes) {
        super.onCreate(antes);
        guardado = new Guardado(this);
        rolagem = new ScrollView(this);
        rolagem.setFillViewport(true);
        coluna = new LinearLayout(this);
        coluna.setOrientation(LinearLayout.VERTICAL);
        coluna.setPadding(dp(24), dp(48), dp(24), dp(32));
        rolagem.addView(coluna);
        setContentView(rolagem);
        chegou(getIntent());
    }

    @Override protected void onNewIntent(Intent pedido) {
        super.onNewIntent(pedido);
        chegou(pedido);
    }

    @Override protected void onResume() {
        super.onResume();
        if (saiu && aoVoltar != null) aoVoltar.run();
        saiu = false;
    }

    @Override protected void onPause() {
        saiu = true;
        super.onPause();
    }

    @Override protected void onStop() {
        chamada &= nasInformacoes;
        nasInformacoes = false;
        super.onStop();
    }

    private void chegou(Intent pedido) {
        Uri endereco = pedido.getData();
        // Reaberta pelos aplicativos recentes, ela traz de novo o pedido antigo: aquele convite já foi usado.
        boolean deNovo = (pedido.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0;
        chamada = endereco != null && !deNovo;
        convite = chamada && casaDe(endereco) != null ? endereco : null;
        continuar();
    }

    /** O endereço do Quero Ver que está no convite. Null é o que não serve: só o do próprio site, e com https. */
    private String casaDe(Uri endereco) {
        Uri casa = Uri.parse(String.valueOf(endereco.getQueryParameter("casa")));
        boolean segura = "https".equals(casa.getScheme()) || (guardado.deTeste() && "http".equals(casa.getScheme()));
        return segura && casa.getAuthority() != null ? casa.getScheme() + "://" + casa.getAuthority() : null;
    }

    /** A tela do ponto em que a pessoa está. */
    private void continuar() {
        if (convite != null) apresentar();
        else if (!guardado.ligado()) semConvite();
        else if (guardado.tvs().isEmpty()) procurar();
        else if (!pediuPermissoes && faltaPermissao()) permissoes();
        else pronto();
    }

    /* As telas. */

    private void apresentar() {
        String casa = casaDe(convite);
        limpar("Eu marco sozinho o que você vê na TV", "Pela rede de casa, sem instalar nada na TV, vejo que aplicativo está aberto nela e, nos que contam, o que está tocando. Não leio nada do seu celular.");
        texto("O que a TV mostra vai só para o seu Quero Ver: " + Uri.parse(casa).getHost() + ".");
        botao("Ligar", () -> {
            int desta = ocupar("Ligando ao Quero Ver…", null);
            String codigo = convite.getQueryParameter("convite");
            trabalhar(() -> {
                String passe = Casa.ligar(casa, casa.equals(guardado.casa()) ? guardado.passe() : "", codigo, Build.MANUFACTURER.substring(0, 1).toUpperCase(Locale.ROOT) + Build.MANUFACTURER.substring(1) + " " + Build.MODEL);
                guardado.ligar(casa, passe);
                convite = null;
                naTela(desta, this::continuar);
            }, falhou -> naTela(desta, () -> {
                boolean venceu = falhou instanceof Casa.Recusou;
                limpar(venceu ? "O convite venceu" : "Sem internet", venceu ? "Volte ao Quero Ver e toque em Ligar o ajudante outra vez." : "Não consegui falar com o Quero Ver. Confira a internet do celular.");
                if (venceu) botao("Voltar ao Quero Ver", () -> abrir(casa));
                else botao("Tentar de novo", this::apresentar);
            }));
        });
    }

    private void semConvite() {
        limpar("Falta ligar ao Quero Ver", "Abra o Quero Ver neste celular, vá em Ajustes e toque em Ligar o ajudante. Ele me chama de volta.");
        if (!guardado.casa().isEmpty()) botao("Abrir o Quero Ver", () -> abrir(guardado.casa() + "/#ajustes"));
    }

    private void procurar() {
        int desta = ocupar("Procurando a sua TV…", "Deixe a TV ligada e o celular no mesmo Wi-Fi que ela.");
        trabalhar(() -> {
            Wifi wifi = Wifi.agora(this);
            List<JSONObject> tvs = wifi == null ? null : Procura.procurar(wifi, guardado.identidade(), wifi.endereco);
            naTela(desta, () -> achadas(tvs));
        }, falhou -> naTela(desta, () -> achadas(List.of())));
    }

    private void achadas(List<JSONObject> tvs) {
        boolean nenhumaNova = tvs != null && tvs.stream().allMatch(guardado::tem);
        if (tvs == null) limpar("O celular está sem Wi-Fi", "A TV só atende quem está no mesmo Wi-Fi que ela. Ligue o Wi-Fi do celular e tente de novo.");
        else if (nenhumaNova) limpar(tvs.isEmpty() ? "Não achei a TV" : "Não achei outra TV", "Confira se ela está ligada e se o celular está no mesmo Wi-Fi que ela. Conheço as TVs com Google TV e Android TV, as da LG de 2014 em diante, as da Samsung de 2016 em diante e a Fire TV.");
        else limpar(tvs.size() == 1 ? "Achei a sua TV" : "Qual é a sua TV?", "Toque nela e olhe para a tela da TV: " + (daGoogle(tvs) ? "vai aparecer um código." : "ela pode perguntar se aceita este celular."));
        if (nenhumaNova) texto("Na Fire TV, ligue antes a Depuração ADB, em Configurações, Meu Fire TV, Opções para desenvolvimento.");
        if (tvs != null) for (JSONObject tv : tvs) botao(tv.optString("nome") + (guardado.tem(tv) ? " (já ligada)" : ""), () -> ligar(tv));
        leve("Procurar de novo", this::procurar);
        if (tvs != null) leve("Digitar o endereço da TV", this::pedirEndereco);
        deixarVoltar();
    }

    /** Quem já tem uma TV ligada pode desistir de pôr outra. */
    private void deixarVoltar() {
        if (guardado.pronto()) leve("Voltar", this::continuar);
    }

    /** Para a TV que a procura não acha, e a pessoa sabe onde está. */
    private void pedirEndereco() {
        Wifi wifi = Wifi.agora(this);
        if (wifi == null) {
            achadas(null);
            return;
        }
        limpar("Qual é o endereço da TV?", "É o Endereço IP, que está nos ajustes de rede dela. No Fire TV: Configurações, Meu Fire TV, Sobre, Rede.");
        texto("O celular está em " + wifi.endereco + ". O da TV começa igual, se os dois estão na mesma rede.");
        EditText campo = campo("Endereço da TV", 24, digitado -> {
            String endereco = digitado.replace(',', '.').trim();
            if (!endereco.matches("\\d{1,3}(\\.\\d{1,3}){3}")) return;
            int desta = ocupar("Chamando a TV…", null);
            trabalhar(() -> {
                List<JSONObject> tvs = Procura.em(wifi, guardado.identidade(), endereco);
                naTela(desta, () -> respondeu(tvs));
            }, falhou -> naTela(desta, () -> respondeu(List.of())));
        });
        campo.setKeyListener(DigitsKeyListener.getInstance("0123456789.,"));
        campo.setRawInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        campo.setText(wifi.endereco.substring(0, wifi.endereco.lastIndexOf('.') + 1));
        campo.setSelection(campo.length());
        leve("Procurar de novo", this::procurar);
        deixarVoltar();
    }

    private void respondeu(List<JSONObject> tvs) {
        if (!tvs.isEmpty()) {
            achadas(tvs);
            return;
        }
        limpar("Ninguém respondeu nesse endereço", "Confira o endereço na tela da TV e se ela está ligada. Na Fire TV, a Depuração ADB também tem de estar ligada.");
        botao("Digitar de novo", this::pedirEndereco);
        leve("Procurar de novo", this::procurar);
        deixarVoltar();
    }

    /** As da Google dão um código para a pessoa digitar aqui; as outras perguntam na tela delas. */
    private static boolean daGoogle(List<JSONObject> tvs) {
        return tvs.stream().allMatch(tv -> tv.optString("tipo").equals("google"));
    }

    /** Liga o celular à TV, com a ajuda da pessoa, e a guarda. */
    private void ligar(JSONObject tv) {
        boolean google = daGoogle(List.of(tv));
        int desta = ocupar(google ? "Pedindo o código à TV…" : "Chamando a TV…", null);
        LinkedBlockingQueue<String> digitado = new LinkedBlockingQueue<>();
        trabalhar(() -> {
            Wifi wifi = Wifi.agora(this);
            if (wifi == null) throw new IOException("sem Wi-Fi");
            boolean ligou = Tv.de(tv, wifi, guardado.identidade()).ligar(new Tv.Pessoa() {
                @Override public String codigo(boolean errado) throws InterruptedException {
                    naTela(desta, () -> Tela.this.codigo(desta, errado, digitado));
                    String codigo = digitado.take();
                    return codigo.equals(DESISTIU) ? null : codigo;
                }

                @Override public void olharParaATv(String dizeres) {
                    naTela(desta, () -> {
                        ocupar("Olhe para a TV", dizeres);
                        vez = desta;
                    });
                }
            });
            if (ligou) {
                guardado.guardarTv(tv.put("deOnde", wifi.endereco));
                Despertar.marcar(this, Despertar.SOZINHO);
            }
            // Quem desistiu de digitar o código volta à procura; o não na tela da TV pode ter sido sem querer.
            naTela(desta, ligou || google ? this::continuar : () -> naoLigou(tv, "A TV não aceitou", "Quando ela perguntar, escolha com o controle dela a resposta que permite.", "Tentar de novo"));
        }, falhou -> naTela(desta, () -> {
            if (falhou instanceof Tv.FaltaPreparar) naoLigou(tv, "Falta um ajuste na TV", falhou.getMessage(), "Já liguei");
            else if (google) naoLigou(tv, "A TV não aceitou", "O código pode ter saído da tela dela. Vamos pedir outro.", "Pedir outro código");
            else naoLigou(tv, "A TV não respondeu", "Confira se ela está ligada e se o celular está no mesmo Wi-Fi que ela.", "Tentar de novo");
        }));
    }

    private void naoLigou(JSONObject tv, String titulo, String dizeres, String rotulo) {
        limpar(titulo, dizeres);
        botao(rotulo, () -> ligar(tv));
        leve("Procurar de novo", this::procurar);
        deixarVoltar();
    }

    /** Esta tela faz parte da vez da `ligar`, que espera por ela. */
    private void codigo(int desta, boolean errado, LinkedBlockingQueue<String> digitado) {
        limpar(errado ? "Não é esse código" : "Digite o código da TV", errado ? "Confira na tela da TV e digite de novo." : "São 6 letras e números, na tela da TV.");
        vez = desta;
        EditText campo = campo("Código da TV", 34, codigo -> {
            if (codigo.length() != 6) return;
            ocupar("Conferindo o código…", null);
            vez = desta;
            digitado.add(codigo);
        });
        campo.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        campo.setFilters(new InputFilter[] {new InputFilter.LengthFilter(6), new InputFilter.AllCaps()});
        campo.setLetterSpacing(0.3f);
        campo.setTypeface(Typeface.MONOSPACE);
        leve("Cancelar", () -> digitado.add(DESISTIU));
    }

    /** Um lugar para digitar e o botão Pronto, que entrega o que foi digitado. O do teclado faz o mesmo. */
    private EditText campo(String oQue, int tamanho, Consumer<String> aoAcabar) {
        EditText campo = new EditText(this);
        campo.setImeOptions(EditorInfo.IME_ACTION_DONE);
        campo.setTextSize(tamanho);
        campo.setGravity(Gravity.CENTER);
        campo.setContentDescription(oQue);
        por(campo, 8);
        Runnable pronto = () -> aoAcabar.accept(campo.getText().toString());
        campo.setOnEditorActionListener((campoDele, acao, tecla) -> {
            pronto.run();
            return true;
        });
        botao("Pronto", pronto);
        campo.requestFocus();
        return campo;
    }

    /* As permissões, uma depois da outra. */

    private boolean semAvisos() {
        return Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED;
    }

    private boolean semBateria() {
        return !getSystemService(PowerManager.class).isIgnoringBatteryOptimizations(getPackageName());
    }

    private boolean faltaPermissao() {
        return semAvisos() || semBateria();
    }

    private void permissoes() {
        limpar("Faltam duas permissões", "O celular vai perguntar. Toque em Permitir nas duas.");
        texto("Notificações: para eu contar o que marquei, com um botão para desfazer.");
        texto("Bateria: para eu continuar olhando a TV com o celular bloqueado.");
        botao("Permitir", this::pedirPermissoes);
        aoVoltar = this::continuar;
    }

    private void pedirPermissoes() {
        pediuPermissoes = true;
        if (semAvisos()) requestPermissions(new String[] {Manifest.permission.POST_NOTIFICATIONS}, AVISOS);
        else pedirBateria();
    }

    @Override public void onRequestPermissionsResult(int qual, String[] quais, int[] respostas) {
        pedirBateria();
    }

    @SuppressWarnings("BatteryLife") // Sem isso, o Android o faz dormir no meio do filme.
    private void pedirBateria() {
        if (semBateria()) startActivityForResult(new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + getPackageName())), BATERIA);
        else continuar();
    }

    @Override protected void onActivityResult(int qual, int resultado, Intent dados) {
        continuar();
    }

    /* Tudo ligado. */

    private void pronto() {
        limpar("Tudo ligado", "No Quero Ver, toque em Vou ver na TV no que for assistir. Eu acompanho e marco sozinho quando você tiver visto 80%.");
        List<TextView> cartoes = new ArrayList<>();
        for (JSONObject tv : guardado.tvs()) cartoes.add(cartao(tv.optString("nome"), "Vendo como ela está…"));
        contarAsTvs(vez, cartoes);
        if (faltaPermissao()) {
            texto("Falta permitir " + (semAvisos() ? semBateria() ? "as notificações e a bateria" : "as notificações" : "a bateria") + ": sem isso, posso parar no meio do filme.");
            leve("Permitir", semAvisos() && !shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS) ? this::informacoes : this::pedirPermissoes);
        }
        if (Build.MANUFACTURER.toLowerCase(Locale.ROOT).matches("xiaomi|redmi|poco")) {
            texto("Seu celular é um Xiaomi, que fecha os aplicativos que não conhece. Nas informações do ajudante, ligue o Início automático e, em Economia de bateria, escolha Sem restrições.");
            leve("Abrir as informações do ajudante", this::informacoes);
        }
        botao("Voltar ao Quero Ver", () -> {
            if (!chamada || !moveTaskToBack(true)) abrir(guardado.casa());
        });
        leve("Pôr outra TV", this::procurar);
        leve("Tirar uma TV", this::tirar);
        leve("Desligar o ajudante", this::desligar);
        // Na volta das informações do aplicativo ou do Quero Ver, o que ela diz pode ter mudado.
        aoVoltar = this::continuar;
    }

    private void tirar() {
        limpar("Qual TV você quer tirar?", "Paro de olhar para ela. Se mudar de ideia, é só ligá-la de novo.");
        for (JSONObject tv : guardado.tvs()) leve(tv.optString("nome"), () -> {
            guardado.tirarTv(tv);
            continuar();
        });
        botao("Voltar", this::continuar);
    }

    /** Desliga na hora, também sem internet; o Quero Ver fica sabendo se der. */
    private void desligar() {
        String casa = guardado.casa();
        String passe = guardado.passe();
        guardado.desligar();
        if (Olheiro.olhando) Olheiro.acordar(this);
        trabalhar(() -> Casa.pedir(casa, passe, "sair", new JSONObject()), falhou -> {});
        continuar();
    }

    /** Mostra em cada cartão o que a TV dele está contando agora, e de novo de tempo em tempo, enquanto a pessoa está nesta tela. */
    private void contarAsTvs(int desta, List<TextView> cartoes) {
        trabalhar(() -> {
            JSONObject resposta = Vigia.olhar(this, false);
            naTela(desta, () -> {
                if (!guardado.ligado()) {
                    continuar();
                    return;
                }
                JSONArray tvs = resposta == null ? null : resposta.optJSONArray("tvs");
                for (int i = 0; i < cartoes.size(); i++) cartoes.get(i).setText(tvs == null ? "Sem internet para falar com o Quero Ver." : tvs.optString(i));
                if (resposta != null && resposta.optInt("espera") > 0 && !Olheiro.olhando) Olheiro.acordar(this);
                coluna.postDelayed(() -> {
                    if (vez == desta && !saiu) contarAsTvs(desta, cartoes);
                }, OLHAR_DE_NOVO);
            });
        }, falhou -> {});
    }

    private void informacoes() {
        nasInformacoes = true;
        startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName())));
    }

    private void abrir(String endereco) {
        startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(endereco)));
    }

    /* As peças. */

    private void limpar(String titulo, String dizeres) {
        vez++;
        aoVoltar = null;
        rolagem.scrollTo(0, 0);
        coluna.removeAllViews();
        TextView marca = letras("Quero Ver", 24, R.color.aceso);
        marca.setTypeface(getResources().getFont(R.font.neon));
        marca.setShadowLayer(dp(9), 0, 0, 0xCC00B7FF);
        por(marca, 0);
        TextView topo = letras(titulo, 27, R.color.texto);
        topo.setFontVariationSettings("'wght' 750, 'wdth' 88");
        if (Build.VERSION.SDK_INT >= 28) topo.setAccessibilityHeading(true);
        por(topo, 36);
        if (dizeres != null) texto(dizeres);
    }

    /** Uma tela de espera. Devolve a vez dela. */
    private int ocupar(String titulo, String dizeres) {
        limpar(titulo, dizeres);
        ProgressBar roda = new ProgressBar(this);
        por(roda, 28);
        return vez;
    }

    private void texto(String dizeres) {
        TextView texto = letras(dizeres, 17, R.color.apoio);
        texto.setFontVariationSettings("'wght' 450");
        texto.setLineSpacing(0, 1.25f);
        por(texto, 12);
    }

    private TextView cartao(String nome, String dizeres) {
        LinearLayout cartao = new LinearLayout(this);
        cartao.setOrientation(LinearLayout.VERTICAL);
        cartao.setBackgroundResource(R.drawable.botao_leve);
        cartao.setPadding(dp(16), dp(14), dp(16), dp(14));
        TextView quem = letras(nome, 18, R.color.texto);
        quem.setFontVariationSettings("'wght' 700");
        TextView como = letras(dizeres, 16, R.color.ciano);
        como.setFontVariationSettings("'wght' 500");
        cartao.addView(quem);
        cartao.addView(como);
        por(cartao, 22);
        return como;
    }

    private TextView letras(String dizeres, int tamanho, int cor) {
        TextView letras = new TextView(this);
        letras.setText(dizeres);
        letras.setTextSize(tamanho);
        letras.setTextColor(getColor(cor));
        letras.setTypeface(getResources().getFont(R.font.archivo));
        return letras;
    }

    private void botao(String rotulo, Runnable acao) {
        por(botao(rotulo, R.drawable.botao, R.color.tinta, acao), 26);
    }

    private void leve(String rotulo, Runnable acao) {
        por(botao(rotulo, R.drawable.botao_leve, R.color.texto, acao), 12);
    }

    private Button botao(String rotulo, int fundo, int cor, Runnable acao) {
        Button botao = new Button(this);
        botao.setText(rotulo);
        botao.setAllCaps(false);
        botao.setTextSize(17);
        botao.setTextColor(getColor(cor));
        botao.setTypeface(getResources().getFont(R.font.archivo));
        botao.setFontVariationSettings("'wght' 700");
        botao.setBackgroundResource(fundo);
        botao.setStateListAnimator(null);
        botao.setMinHeight(dp(54));
        botao.setOnClickListener(ela -> acao.run());
        return botao;
    }

    private void por(View peca, int acima) {
        LinearLayout.LayoutParams lugar = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lugar.topMargin = dp(acima);
        coluna.addView(peca, lugar);
    }

    private int dp(int medida) {
        return Math.round(medida * getResources().getDisplayMetrics().density);
    }

    /* O trabalho fora da tela. */

    private interface Trabalho {
        void fazer() throws IOException, GeneralSecurityException, JSONException, InterruptedException;
    }

    private interface Falha {
        void contar(Exception porque);
    }

    private void trabalhar(Trabalho trabalho, Falha falha) {
        new Thread(() -> {
            try {
                trabalho.fazer();
            } catch (IOException | GeneralSecurityException | JSONException | InterruptedException e) {
                android.util.Log.w(Vigia.REGISTRO, "na tela: " + e);
                falha.contar(e);
            }
        }, "trabalho").start();
    }

    /** Mostra o resultado, se a pessoa ainda está na tela que o pediu. */
    private void naTela(int desta, Runnable mostrar) {
        runOnUiThread(() -> {
            if (vez == desta && !isDestroyed()) mostrar.run();
        });
    }
}
