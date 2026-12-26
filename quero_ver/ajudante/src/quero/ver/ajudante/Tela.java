package quero.ver.ajudante;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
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
import android.text.format.DateUtils;
import android.text.method.DigitsKeyListener;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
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
 * A tela do ajudante: liga o celular ao Quero Ver e às TVs, uma vez só, e depois diz como estão e deixa escolher para quais ele
 * olha e com que nome. O Quero Ver a abre em quero-ver-ajudante://ligar, com o endereço dele e um convite; pelo ícone, ela
 * continua do ponto em que parou. Aberta, procura também uma versão nova do ajudante e já se troca por ela.
 */
public final class Tela extends Activity {
    private static final int AVISOS = 1;
    private static final int BATERIA = 2;
    private static final int OLHAR_DE_NOVO = 5000;
    /** O tempo que a chave de uma TV leva para correr de um lado ao outro. */
    private static final int CHAVE_CORRENDO = 250;
    private static final int MAIOR_NOME = 30;
    /** O roteador é um aparelho da rede, e está em todas. */
    private static final int SO_O_ROTEADOR = 1;
    private static final String DESISTIU = "";
    /** O bastante para a pessoa ler por que ele vai se fechar e, depois, para o Android o trocar. */
    private static final int TEMPO_DE_LER = 2500;
    private static final int TEMPO_DE_TROCAR = 12_000;

    /** A que a pessoa está vendo, ou null. */
    private static volatile Tela naFrente;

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
    /** Aonde o voltar do celular leva na tela de agora. Null é para fora do aplicativo. */
    private Runnable paraTras;
    /** Se foi o Quero Ver que a abriu, e a pessoa não saiu dela desde então: para voltar a ele, basta sair da frente. */
    private boolean chamada;
    private boolean nasConfiguracoes;
    /** A versão nova do ajudante, quando há uma. */
    private Atualizacao nova;
    /** Se a tela de agora é a de sempre, com tudo ligado, em que ele pode se trocar sem atrapalhar a pessoa. */
    private boolean naDeSempre;
    /** A vez da tela em que ele estava se trocando. */
    private int naTroca;

    static boolean aberta() {
        return naFrente != null;
    }

    /** A versão nova não entrou, ou a pessoa não quis: quem espera por ela volta à tela de sempre. */
    static void naoTrocou() {
        Tela tela = naFrente;
        if (tela != null) tela.naTela(tela.naTroca, tela::continuar);
    }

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
        chegou(getIntent(), antes != null);
    }

    @Override protected void onNewIntent(Intent pedido) {
        super.onNewIntent(pedido);
        chegou(pedido, false);
    }

    @Override protected void onStart() {
        super.onStart();
        naFrente = this;
        Avisos.tirarOsDoAjudante(this);
    }

    @Override protected void onResume() {
        super.onResume();
        if (saiu && aoVoltar != null) aoVoltar.run();
        saiu = false;
        procurarVersao();
    }

    @Override protected void onPause() {
        saiu = true;
        super.onPause();
    }

    @Override protected void onStop() {
        chamada &= nasConfiguracoes;
        nasConfiguracoes = false;
        naFrente = null;
        super.onStop();
    }

    @SuppressWarnings("deprecation") // O que veio no lugar dele só existe a partir do Android 13.
    @Override public void onBackPressed() {
        if (paraTras == null) super.onBackPressed();
        else paraTras.run();
    }

    private void chegou(Intent pedido, boolean refeita) {
        Uri endereco = pedido.getData();
        // Reaberta pelos aplicativos recentes, ou refeita depois de o Android fechar o aplicativo por trás dela, como faz quando ele
        // ganha a permissão de instalar, ela traz de novo o pedido antigo: aquele convite já foi usado.
        boolean deNovo = refeita || (pedido.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0;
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
        limpar("Eu marco sozinho o que você vê na TV", "Pela rede de casa, sem instalar nada na TV, vejo que aplicativo está aberto nela e, nos que contam, o que está tocando. Na Fire TV, leio também o que está escrito na tela dos streamings. Não leio nada do seu celular.");
        texto("O que a TV mostra vai só para o seu Quero Ver: " + Uri.parse(casa).getHost() + ".");
        botao("Ligar", () -> {
            int desta = ocupar("Ligando ao Quero Ver…", null);
            String codigo = convite.getQueryParameter("convite");
            trabalhar(() -> {
                String passe = Casa.ligar(casa, casa.equals(guardado.casa()) ? guardado.passe() : "", codigo, guardado.celular());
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
        deixarVoltar();
        trabalhar(() -> {
            Wifi wifi = Wifi.agora(this);
            if (wifi == null) {
                naTela(desta, this::semWifi);
                return;
            }
            Procura procura = new Procura(wifi, guardado.identidade());
            List<JSONObject> tvs = procura.procurar(wifi.endereco);
            contar(procura);
            naTela(desta, () -> achadas(tvs, procura.aparelhos() <= SO_O_ROTEADOR));
        }, falhou -> naTela(desta, () -> achadas(List.of(), false)));
    }

    /** Conta ao servidor o que uma procura viu na rede, só em números: é por eles que se descobre por que uma TV não apareceu. */
    private void contar(Procura procura) {
        trabalhar(() -> Casa.pedir(guardado.casa(), guardado.passe(), "procurou", procura.relato()), falhou -> {});
    }

    private void semWifi() {
        limpar("O celular está sem Wi-Fi", "A TV só atende quem está no mesmo Wi-Fi que ela. Ligue o Wi-Fi do celular e tente de novo.");
        leve("Procurar de novo", this::procurar);
        deixarVoltar();
    }

    private void achadas(List<JSONObject> tvs, boolean redeVazia) {
        boolean nenhumaNova = tvs.stream().allMatch(tv -> guardado.guardada(tv) != null);
        if (nenhumaNova) limpar(tvs.isEmpty() ? "Não achei a TV" : "Não achei outra TV", "Confira se ela está ligada e se o celular está no mesmo Wi-Fi que ela. Conheço as TVs com Google TV e Android TV, as da LG de 2014 em diante, as da Samsung de 2016 em diante e a Fire TV.");
        else limpar(tvs.size() == 1 ? "Achei a sua TV" : "Qual é a sua TV?", "Toque nela e olhe para a tela da TV: " + (daGoogle(tvs) ? "vai aparecer um código." : "ela pode perguntar se aceita este celular."));
        if (nenhumaNova && redeVazia) texto("Neste Wi-Fi, não vejo nenhum aparelho além do roteador. A TV pode estar desligada ou em outra rede, como a de visitantes.");
        if (nenhumaNova) texto("Na Fire TV, ligue antes a Depuração ADB, em Configurações, Meu Fire TV, Opções para desenvolvimento.");
        for (JSONObject tv : tvs) {
            JSONObject guardada = guardado.guardada(tv);
            botao(guardada == null ? tv.optString("nome") : Guardado.nome(guardada) + " (já ligada)", () -> ligar(tv));
        }
        leve("Procurar de novo", this::procurar);
        leve("Digitar o endereço da TV", this::pedirEndereco);
        deixarVoltar();
    }

    /** Quem já tem uma TV pode desistir de pôr outra. */
    private void deixarVoltar() {
        if (!guardado.tvs().isEmpty()) voltarPara(this::continuar);
    }

    /** Para a TV que a procura não acha, e a pessoa sabe onde está. */
    private void pedirEndereco() {
        Wifi wifi = Wifi.agora(this);
        if (wifi == null) {
            semWifi();
            return;
        }
        limpar("Qual é o endereço da TV?", "É o Endereço IP, que está nos ajustes de rede dela. No Fire TV: Configurações, Meu Fire TV, Sobre, Rede.");
        texto("O celular está em " + wifi.endereco + ". O da TV começa igual, se os dois estão na mesma rede.");
        EditText campo = campo("Endereço da TV", 24, digitado -> {
            String endereco = digitado.replace(',', '.').trim();
            if (!endereco.matches("\\d{1,3}(\\.\\d{1,3}){3}")) return;
            int desta = ocupar("Chamando a TV…", null);
            trabalhar(() -> {
                Procura procura = new Procura(wifi, guardado.identidade());
                List<JSONObject> tvs = procura.em(endereco);
                contar(procura);
                naTela(desta, () -> respondeu(tvs, procura.aparelhos() > 0));
            }, falhou -> naTela(desta, () -> respondeu(List.of(), false)));
        });
        campo.setKeyListener(DigitsKeyListener.getInstance("0123456789.,"));
        campo.setRawInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        campo.setText(wifi.endereco.substring(0, wifi.endereco.lastIndexOf('.') + 1));
        campo.setSelection(campo.length());
        leve("Procurar de novo", this::procurar);
        deixarVoltar();
    }

    private void respondeu(List<JSONObject> tvs, boolean temAlguem) {
        if (!tvs.isEmpty()) {
            achadas(tvs, false);
            return;
        }
        if (temAlguem) limpar("Há um aparelho aí, mas ele não atende como TV", "Confira se o endereço é mesmo o da TV. Na Fire TV, a Depuração ADB tem de estar ligada; na LG, o LG Connect Apps, nos ajustes de rede.");
        else limpar("Ninguém respondeu nesse endereço", "Confira o endereço na tela da TV e se ela está ligada, no mesmo Wi-Fi que o celular.");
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
        paraTras = () -> digitado.add(DESISTIU);
        leve("Cancelar", paraTras);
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
        campo.post(() -> getSystemService(InputMethodManager.class).showSoftInput(campo, 0));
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
        boolean podeTrocar = Atualizacao.pode(this);
        if (nova != null && podeTrocar && !tentouANova() && !Olheiro.olhando) {
            trocarPelaNova();
            return;
        }
        List<JSONObject> tvs = guardado.tvs();
        // O celular que o fechou à força apagou a hora marcada. É aqui que ela volta e que ele descobre quanto tempo ficou parado.
        Despertar.marcar(this, Despertar.SOZINHO);
        if (guardado.pronto()) limpar("Tudo ligado", "No Quero Ver, toque em Vou ver na TV no que for assistir. Eu acompanho e marco sozinho quando acabar.");
        else limpar("Não estou olhando nenhuma TV", "Ligue a chave de uma delas para eu voltar a marcar sozinho o que você vê.");
        List<TextView> cartoes = new ArrayList<>();
        for (JSONObject tv : tvs) {
            TextView como = cartao(tv);
            if (Guardado.olha(tv)) cartoes.add(como);
        }
        contarAsTvs(vez, cartoes);
        texto("Só procuro as TVs com a chave ligada. Para trocar o nome de uma, toque nele.");
        if (!podeTrocar) {
            texto((nova == null ? "Quando sair uma versão nova, posso" : "Saiu uma versão nova, e posso") + " me atualizar sozinho. Só preciso da sua permissão, uma vez: na tela que abrir, ligue a chave.");
            leve("Permitir que eu me atualize", () -> configurar(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES));
        } else if (tentouANova()) {
            texto("Saiu uma versão nova, mas ela não foi instalada. Se o celular não deixar, baixe-a no Quero Ver, em Ajustes.");
            leve("Atualizar", this::trocarPelaNova);
        } else if (nova != null) {
            texto("Saiu uma versão nova. Eu me atualizo quando acabar o que você está vendo.");
        }
        if (faltaPermissao()) {
            texto("Falta permitir " + (semAvisos() ? semBateria() ? "as notificações e a bateria" : "as notificações" : "a bateria") + ": sem isso, posso parar no meio do filme.");
            leve("Permitir", semAvisos() && !shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS) ? this::informacoes : this::pedirPermissoes);
        }
        pedirAjustes();
        botao("Voltar ao Quero Ver", () -> {
            if (!chamada || !moveTaskToBack(true)) abrir(guardado.casa());
        });
        leve("Pôr outra TV", this::procurar);
        leve("Desligar o ajudante", this::desligar);
        texto("Versão " + guardado.versao() + "." + (podeTrocar ? " Quando sair outra, eu me atualizo." : ""));
        // Na volta das configurações do celular ou do Quero Ver, o que ela diz pode ter mudado.
        aoVoltar = this::continuar;
        naDeSempre = true;
    }

    /** O que a pessoa precisa mudar no celular para ele não ser fechado: na marca que faz isso com todos ou depois de ter ficado parado. */
    private void pedirAjustes() {
        boolean xiaomi = Build.MANUFACTURER.toLowerCase(Locale.ROOT).matches("xiaomi|redmi|poco");
        JSONObject parado = guardado.parado();
        if (parado == null && (!xiaomi || guardado.ajustado())) return;
        texto(parado == null ? "Os celulares " + Build.BRAND + " fecham os aplicativos que não conhecem."
                : "O celular me deixou parado por " + horas(parado.optLong("ate") - parado.optLong("de")) + ", até " + quando(parado.optLong("ate")) + ". Nesse tempo, não olhei a TV.");
        String bateria = "informações do ajudante, na parte da bateria, escolha Sem restrições.";
        texto(xiaomi ? "São dois ajustes: no Início automático, ligue a chave do ajudante; e, nas " + bateria : "Para não acontecer de novo, nas " + bateria);
        if (xiaomi) leve("Abrir o Início automático", this::inicioAutomatico);
        leve("Abrir as informações do ajudante", this::informacoes);
        leve("Já ajustei", () -> {
            guardado.jaAjustou();
            deNovo();
        });
    }

    private static String horas(long tempo) {
        long horas = Math.round(tempo / 3_600_000.0);
        return horas == 1 ? "1 hora" : horas + " horas";
    }

    private static String quando(long em) {
        return new SimpleDateFormat(DateUtils.isToday(em) ? "'hoje às' H'h'mm" : "d/M 'às' H'h'mm", Locale.ROOT).format(new Date(em));
    }

    /** A lista da Xiaomi com a chave de cada aplicativo. No celular que não a tiver nesse lugar, as informações do ajudante levam a ela. */
    private void inicioAutomatico() {
        try {
            nasConfiguracoes = true;
            startActivity(new Intent().setClassName("com.miui.securitycenter", "com.miui.permcenter.autostart.AutoStartManagementActivity"));
        } catch (ActivityNotFoundException | SecurityException e) {
            informacoes();
        }
    }

    /** Pergunta ao Quero Ver se há uma versão nova. Quem já foi fazer outra coisa a encontra ao voltar à tela de sempre. */
    private void procurarVersao() {
        if (!guardado.ligado()) return;
        trabalhar(() -> {
            Atualizacao achada = Atualizacao.procurar(guardado);
            runOnUiThread(() -> {
                nova = achada;
                if (nova != null && naDeSempre && !isDestroyed()) deNovo();
            });
        }, falhou -> {});
    }

    /** Se já tentou se trocar por ela com a pessoa olhando. */
    private boolean tentouANova() {
        return nova != null && guardado.tentouNaFrente() && nova.versao <= guardado.versaoTentada();
    }

    /** O Android fecha o aplicativo para o trocar. Quando quer perguntar antes, a pergunta dele vem por cima desta tela. */
    private void trocarPelaNova() {
        int desta = ocupar("Estou me atualizando", "Saiu uma versão nova. Se o celular perguntar, confirme. Vou me fechar por uns segundos: depois, é só me abrir de novo.");
        naTroca = desta;
        // Quem confirmou a pergunta volta para cá antes da troca. Quem saiu sem responder também, e para ela a troca não vem.
        aoVoltar = () -> depois(desta, tentouANova() ? TEMPO_DE_TROCAR : 0, this::continuar);
        depois(desta, TEMPO_DE_LER, () -> trabalhar(() -> nova.instalar(this, true), falhou -> naTela(desta, this::continuar)));
    }

    /** A mesma tela, com o que mudou nela, sem tirar a pessoa de onde está. */
    private void deNovo() {
        int onde = rolagem.getScrollY();
        pronto();
        rolagem.setScrollY(onde);
    }

    /** A pessoa liga ou desliga o olhar dele para uma TV. */
    private void olhar(JSONObject tv, boolean olha) {
        guardado.olhar(tv, olha);
        mudaramAsTvs();
        depois(vez, CHAVE_CORRENDO, this::deNovo);
    }

    /** Quem está olhando olha já, que a TV pode ser a que a pessoa via. E, sem nenhuma para olhar, ele tinha parado de acordar sozinho. */
    private void mudaramAsTvs() {
        Despertar.marcar(this, Despertar.SOZINHO);
        if (Olheiro.olhando) Olheiro.acordar(this);
    }

    /** O nome que a pessoa quer para uma TV. Quem não quer mais saber dela a tira por aqui. */
    private void mudar(JSONObject tv) {
        limpar("Que nome você quer para ela?", null);
        EditText campo = campo("Nome da TV", 24, nome -> {
            guardado.chamar(tv, nome.trim());
            continuar();
        });
        campo.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        campo.setFilters(new InputFilter[] {new InputFilter.LengthFilter(MAIOR_NOME)});
        // O dela na rede, que volta a valer se a pessoa apagar o seu.
        campo.setHint(tv.optString("nome"));
        campo.setText(Guardado.nome(tv));
        campo.selectAll();
        leve("Tirar esta TV", () -> tirar(tv));
        voltarPara(this::continuar);
    }

    private void tirar(JSONObject tv) {
        limpar("Tirar esta TV?", "Se mudar de ideia, vai ter de procurá-la e ligá-la de novo. Para eu só parar de olhar para ela por um tempo, basta desligar a chave ao lado do nome.");
        leve("Tirar " + Guardado.nome(tv), () -> {
            guardado.tirarTv(tv);
            mudaramAsTvs();
            // Com outra, a tela seguinte já conta ao servidor quais ficaram.
            if (guardado.tvs().isEmpty()) trabalhar(() -> Vigia.olhar(this, false), falhou -> {});
            continuar();
        });
        voltarPara(this::continuar);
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

    /** Mostra em cada cartão o que a TV dele está contando agora, e de novo de tempo em tempo, enquanto a pessoa está nesta tela. Sem nenhuma para olhar, o servidor só fica sabendo disso. */
    private void contarAsTvs(int desta, List<TextView> cartoes) {
        trabalhar(() -> {
            JSONObject resposta = Despertar.olhar(this, false);
            naTela(desta, () -> {
                if (!guardado.ligado()) {
                    continuar();
                    return;
                }
                JSONArray tvs = resposta == null ? null : resposta.optJSONArray("tvs");
                for (int i = 0; i < cartoes.size(); i++) cartoes.get(i).setText(tvs == null ? "Sem internet para falar com o Quero Ver." : tvs.optString(i));
                if (!cartoes.isEmpty()) depois(desta, OLHAR_DE_NOVO, () -> contarAsTvs(desta, cartoes));
            });
        }, falhou -> {});
    }

    private void informacoes() {
        configurar(Settings.ACTION_APPLICATION_DETAILS_SETTINGS);
    }

    /** Abre, nas configurações do celular, uma tela que é só deste aplicativo. */
    private void configurar(String tela) {
        nasConfiguracoes = true;
        startActivity(new Intent(tela, Uri.parse("package:" + getPackageName())));
    }

    private void abrir(String endereco) {
        startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(endereco)));
    }

    /* As peças. */

    private void limpar(String titulo, String dizeres) {
        vez++;
        aoVoltar = null;
        paraTras = null;
        naDeSempre = false;
        if (coluna.hasFocus()) getSystemService(InputMethodManager.class).hideSoftInputFromWindow(coluna.getWindowToken(), 0);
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

    /** Uma TV: o nome dela, que se toca para mudar, como ela está e a chave de olhar ou não para ela. Devolve o lugar de dizer como ela está. */
    private TextView cartao(JSONObject tv) {
        boolean olha = Guardado.olha(tv);
        TextView quem = letras(Guardado.nome(tv), 18, R.color.texto);
        quem.setFontVariationSettings("'wght' 700");
        quem.setCompoundDrawablesRelativeWithIntrinsicBounds(0, 0, R.drawable.lapis, 0);
        quem.setCompoundDrawablePadding(dp(8));
        TextView como = letras(olha ? "Vendo como ela está…" : "Não olho para ela.", 16, olha ? R.color.ciano : R.color.apoio);
        como.setFontVariationSettings("'wght' 500");
        LinearLayout dizeres = new LinearLayout(this);
        dizeres.setOrientation(LinearLayout.VERTICAL);
        dizeres.addView(quem, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        dizeres.addView(como);
        Switch chave = new Switch(this);
        chave.setChecked(olha);
        chave.setContentDescription("Olhar para " + Guardado.nome(tv));
        chave.setMinWidth(dp(48));
        chave.setMinHeight(dp(48));
        chave.setOnCheckedChangeListener((dela, ligada) -> olhar(tv, ligada));
        LinearLayout cartao = new LinearLayout(this);
        cartao.setGravity(Gravity.CENTER_VERTICAL);
        cartao.setBackgroundResource(R.drawable.botao_leve);
        cartao.setPadding(dp(16), dp(12), dp(8), dp(12));
        cartao.addView(dizeres, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1));
        cartao.addView(chave);
        cartao.setOnClickListener(ele -> mudar(tv));
        por(cartao, 16);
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

    /** O botão Voltar. O do celular faz o mesmo. */
    private void voltarPara(Runnable tela) {
        paraTras = tela;
        leve("Voltar", tela);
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

    /** Daqui a tantos milissegundos, se a pessoa ainda estiver vendo a mesma tela. */
    private void depois(int desta, int espera, Runnable acao) {
        coluna.postDelayed(() -> {
            if (vez == desta && !saiu) acao.run();
        }, espera);
    }

    /** Mostra o resultado, se a pessoa ainda está na tela que o pediu. */
    private void naTela(int desta, Runnable mostrar) {
        runOnUiThread(() -> {
            if (vez == desta && !isDestroyed()) mostrar.run();
        });
    }
}
