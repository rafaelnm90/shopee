package quero.ver.ajudante;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.os.SystemClock;
import android.provider.Settings;
import android.text.InputFilter;
import android.text.InputType;
import android.text.format.DateUtils;
import android.text.method.DigitsKeyListener;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.function.Consumer;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Procura;
import quero.ver.ajudante.tv.Tecla;
import quero.ver.ajudante.tv.Tv;

/**
 * A tela do ajudante: liga o celular ao Quero Ver e às TVs, uma vez só, e depois diz o que está passando nelas, deixa escolher para
 * quais ele olha e com que nome, e mostra os ajustes do celular de que ele precisa. O Quero Ver a abre em quero-ver-ajudante://ligar,
 * com o endereço dele e um convite; pelo ícone, ela continua do ponto em que parou. Aberta, procura também uma versão nova do ajudante
 * e já se troca por ela.
 */
public final class Tela extends Activity {
    private static final int AVISOS = 1;
    private static final int BATERIA = 2;
    private static final int LOCALIZACAO = 3;
    /** O não do Android que chega antes disso é dele mesmo: ninguém chegou a ler a pergunta. */
    private static final int NEM_PERGUNTOU = 2000;
    private static final int OLHAR_DE_NOVO = 5000;
    /** De quanto em quanto tempo ele olha se a pessoa já ligou a depuração da TV. */
    private static final int JA_LIGOU = 2500;
    /** Por quanto tempo o que uma TV contou serve de começo para a tela refeita, até a resposta de agora chegar. */
    private static final int AINDA_VALE = 5 * 60_000;
    /** O tempo que a chave de uma TV leva para correr de um lado ao outro. */
    private static final int CHAVE_CORRENDO = 250;
    private static final int MAIOR_NOME = 30;
    /** Nenhum Wi-Fi pode ter um nome maior. */
    private static final int MAIOR_WIFI = 32;
    /** O roteador é um aparelho da rede, e está em todas. */
    private static final int SO_O_ROTEADOR = 1;
    private static final String DESISTIU = "";
    /** Com os nomes dos menus dele em português. */
    private static final List<String> NO_FIRE_TV = List.of(
            "Abra *Configurações*, a engrenagem no fim da fila de aplicativos.",
            "Entre em *Meu Fire TV*. Nas TVs que já vêm com ele, é *Dispositivo e software*.",
            "Entre em *Sobre* e aperte *7 vezes* o botão do meio do controle em cima do nome dele, o primeiro da lista.",
            "Volte uma tela e entre em *Opções para desenvolvimento*.",
            "Aperte em *Depuração ADB*. Embaixo dela, tem de ficar escrito *Ativado*.");
    /** Onde o convite que ainda não foi aceito fica, para a tela que é refeita. */
    private static final String CONVITE = "convite";
    private static final String SEM_INTERNET = "Sem internet para falar com o Quero Ver.";
    /** Como a Xiaomi responde que o Início automático está ligado: é o número de permitido das outras permissões do Android. */
    private static final int LIGADO = 0;
    /** O bastante para a pessoa ler por que ele vai se fechar e, depois, para o Android o trocar. */
    private static final int TEMPO_DE_LER = 2500;
    private static final int TEMPO_DE_TROCAR = 12_000;

    /** A que a pessoa está vendo, ou null. */
    private static volatile Tela naFrente;

    private Guardado guardado;
    private Pecas pecas;
    private ScrollView rolagem;
    private LinearLayout coluna;
    /** Muda a cada tela nova: o que foi pedido numa e só chegou depois dela não vale mais. */
    private int vez;
    /** O convite que veio do Quero Ver e a pessoa ainda não aceitou. */
    private Uri convite;
    private boolean pediuPermissoes;
    /** Quando ele pediu o nome do Wi-Fi ao Android, e se este ainda perguntaria de novo a quem dissesse não. */
    private long pediuOWifi;
    private boolean aindaPergunta;
    private boolean saiu;
    /** O que a tela de agora faz quando a pessoa volta a ela. Null é a que fica como estava. */
    private Runnable aoVoltar;
    /** Aonde o voltar do celular leva na tela de agora. Null é para fora do aplicativo. */
    private Runnable paraTras;
    /** Se foi o Quero Ver que a abriu, e a pessoa não saiu dela desde então: para voltar a ele, basta sair da frente. */
    private boolean chamada;
    private boolean nasConfiguracoes;
    /** O controle remoto que está na tela, ou null. */
    private ControleRemoto naMao;
    /** A versão nova do ajudante, quando há uma. */
    private Atualizacao nova;
    /** Se a tela de agora é a de sempre, com tudo ligado, em que ele pode se trocar sem atrapalhar a pessoa. */
    private boolean naDeSempre;
    /** A vez da tela em que ele estava se trocando. */
    private int naTroca;
    /**
     * O que cada TV contou por último, pela chave dela, o que ele disse sem achar nenhuma e quando foi. Sem isso, a tela refeita encolheria
     * e cresceria debaixo do dedo.
     */
    private final Map<String, JSONObject> contaram = new HashMap<>();
    private String semNenhuma = "";
    private long contaramEm;
    /** Quantas olhadas seguidas ficaram sem a resposta do servidor. */
    private int semResposta;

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
        pecas = new Pecas(this);
        rolagem = new ScrollView(this);
        rolagem.setFillViewport(true);
        coluna = pecas.coluna();
        folgar(48, 32);
        rolagem.addView(coluna);
        setContentView(rolagem);
        chegou(getIntent(), antes);
    }

    @Override protected void onNewIntent(Intent pedido) {
        super.onNewIntent(pedido);
        chegou(pedido, null);
    }

    @Override protected void onSaveInstanceState(Bundle agora) {
        super.onSaveInstanceState(agora);
        if (convite != null) agora.putString(CONVITE, convite.toString());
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

    @Override public boolean onKeyDown(int qual, KeyEvent toque) {
        return (naMao != null && naMao.doCelular(qual, toque.getRepeatCount() > 0)) || super.onKeyDown(qual, toque);
    }

    /** O soltar do botão que já foi à TV também não é do volume do celular. */
    @Override public boolean onKeyUp(int qual, KeyEvent toque) {
        return (naMao != null && ControleRemoto.ehDoVolume(qual)) || super.onKeyUp(qual, toque);
    }

    /** O `antes` é o que a tela guardou, quando ela é refeita: o Android faz isso ao trocar as cores do celular ou fechar o aplicativo. */
    private void chegou(Intent pedido, Bundle antes) {
        // Reaberta pelos aplicativos recentes, ou refeita, ela traz de novo o pedido antigo, que já pode ter sido usado.
        boolean deNovo = antes != null || (pedido.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0;
        chamada = pedido.getData() != null && !deNovo;
        String pendente = antes == null ? null : antes.getString(CONVITE);
        Uri endereco = pendente != null ? Uri.parse(pendente) : chamada ? pedido.getData() : null;
        convite = endereco != null && casaDe(endereco) != null ? endereco : null;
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
        limpar("Eu marco sozinho o que você vê na TV", "Pela rede de casa, sem instalar nada na TV, vejo que aplicativo está aberto nela e, nos que contam, o que está tocando. No Fire TV e na Google TV com a depuração ligada, leio também o que está escrito na tela dos streamings. Na LG, com um streaming aberto, leio o nome numa foto da tela. Do seu celular, só o nome do Wi-Fi, se você deixar.");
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
            String doWifi = wifi.nome();
            naTela(desta, () -> achadas(tvs, () -> naoAchei(tvs, doWifi, procura.aparelhos() <= SO_O_ROTEADOR)));
        }, falhou -> naTela(desta, () -> naoAchei(List.of(), "", false)));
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

    /** As TVs que uma procura achou, as novas primeiro. Sem nenhuma nova, a tela é a do `semNova`. */
    private void achadas(List<JSONObject> tvs, Runnable semNova) {
        List<JSONObject> novas = new ArrayList<>(tvs);
        novas.removeIf(tv -> guardado.guardada(tv) != null);
        if (novas.isEmpty()) {
            semNova.run();
            return;
        }
        if (novas.stream().allMatch(Tela::fechada)) {
            preparar(novas, null);
            return;
        }
        limpar(novas.size() == 1 ? "Achei a sua TV" : "Qual é a sua TV?", "Toque nela e olhe para a tela da TV: " + (daGoogle(novas) ? "vai aparecer um código." : "ela pode perguntar se aceita este celular."));
        for (JSONObject tv : novas) {
            if (fechada(tv)) botao(tv.optString("nome"), () -> preparar(List.of(tv), () -> achadas(tvs, semNova)));
            else botao(tv.optString("nome"), () -> ligar(tv));
        }
        porAsLigadas(tvs);
        leve("Procurar de novo", this::procurar);
        leve("Digitar o endereço da TV", this::pedirEndereco);
        deixarVoltar();
    }

    /** As que o celular já tem: a que o esqueceu precisa ser ligada de novo. */
    private void porAsLigadas(List<JSONObject> tvs) {
        for (JSONObject tv : tvs) {
            JSONObject guardada = guardado.guardada(tv);
            if (guardada != null) leve(Guardado.nome(guardada) + " (já ligada)", () -> ligar(tv));
        }
    }

    private void naoAchei(List<JSONObject> ligadas, String doWifi, boolean redeVazia) {
        limpar(ligadas.isEmpty() ? "Não achei a TV" : "Não achei outra TV", "Confira se ela está ligada e no mesmo Wi-Fi que o celular" + (doWifi.isEmpty() ? "." : ", o " + doWifi + "."));
        if (redeVazia) texto("Neste Wi-Fi, não vejo nenhum aparelho além do roteador. A TV pode estar desligada ou em outra rede, como a de visitantes.");
        botao("Procurar de novo", this::procurar);
        eUmFireTv(List.of(), () -> naoAchei(ligadas, doWifi, redeVazia));
        porAsLigadas(ligadas);
        leve("Digitar o endereço da TV", this::pedirEndereco);
        deixarVoltar();
        texto("Conheço as TVs com Google TV ou Android TV, o Fire TV, as LG de 2014 em diante e as Samsung de 2016 em diante.");
    }

    /** O Fire TV com a depuração desligada pode não aparecer na procura, e a pessoa precisa saber o que falta. */
    private void eUmFireTv(List<JSONObject> onde, Runnable volta) {
        LinearLayout cartao = pecas.cartao();
        pecas.por(cartao, pecas.letras("É um Fire TV?", 20, 700, R.color.texto), 0);
        pecas.por(cartao, pecas.letras("Ele só me responde com a Depuração ADB ligada, uma opção dele que se liga uma vez só.", 17, 450, R.color.apoio), 6);
        pecas.por(cartao, pecas.botao("Mostrar como ligar", 17, R.color.texto, R.drawable.botao_do_cartao, () -> preparar(onde, volta)), 14);
        por(cartao, 26);
    }

    private static boolean fechada(JSONObject tv) {
        return tv.optBoolean("fechada");
    }

    /**
     * Como ligar a opção sem a qual o Fire TV não atende. Com algum achado, ele percebe quando a pessoa liga; sem nenhum, é ela quem diz. O
     * Voltar leva à `volta`, e null é aonde ele leva quem procura uma TV.
     */
    private void preparar(List<JSONObject> fireTvs, Runnable volta) {
        boolean achei = !fireTvs.isEmpty();
        String titulo = !achei ? "Ligue uma opção no Fire TV" : fireTvs.size() == 1 ? "Achei um Fire TV" : "Achei " + fireTvs.size() + " Fire TV";
        limpar(titulo, (achei ? "Falta ligar uma opção nele, a Depuração ADB." : "Sem a Depuração ADB, ele não me responde.") + " É uma vez só, com o controle da TV:");
        por(pecas.passos(NO_FIRE_TV), 18);
        // A pessoa segue os passos com o controle na mão, e a tela com eles não pode apagar.
        coluna.setKeepScreenOn(true);
        if (achei) esperarADepuracao(fireTvs, false, this::ligar);
        else botao("Já liguei", this::procurar);
        texto("Se em Sobre está escrito Vega OS, essa opção não existe, e não consigo ver o que passa nele.");
        if (achei) leve("Procurar de novo", this::procurar);
        if (volta == null) deixarVoltar();
        else voltarPara(volta);
        if (achei) aoVoltar = () -> preparar(fireTvs, volta);
    }

    /**
     * Diz que espera a pessoa ligar a depuração numa destas TVs e olha de tempo em tempo se ela já ligou, para seguir com a que for. Com a
     * que `falhou` agora há pouco, só segue depois de a ver fechada: a porta dela pode estar aberta sem que ninguém atenda ali.
     */
    private void esperarADepuracao(List<JSONObject> tvs, boolean falhou, Consumer<JSONObject> seguir) {
        por(pecas.espera("Quando você ligar, eu percebo e sigo sozinho."), 22);
        verSeLigou(vez, tvs, falhou, seguir);
    }

    private void verSeLigou(int desta, List<JSONObject> tvs, boolean soSeFechar, Consumer<JSONObject> seguir) {
        trabalhar(() -> {
            Wifi wifi = Wifi.agora(this);
            JSONObject aberta = null;
            for (JSONObject tv : tvs) if (aberta == null && wifi != null && new Procura(wifi, guardado.identidade()).comDepuracao(tv)) aberta = tv;
            JSONObject qual = aberta;
            naTela(desta, () -> {
                if (qual != null && !soSeFechar) seguir.accept(qual);
                else depois(desta, JA_LIGOU, () -> verSeLigou(desta, tvs, soSeFechar && (qual != null || wifi == null), seguir));
            });
        }, falhou -> naTela(desta, () -> depois(desta, JA_LIGOU, () -> verSeLigou(desta, tvs, soSeFechar, seguir))));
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
                naTela(desta, () -> achadas(tvs, () -> semTvEm(endereco, tvs, procura.aparelhos() > 0)));
            }, falhou -> naTela(desta, () -> semTvEm(endereco, List.of(), false)));
        });
        campo.setKeyListener(DigitsKeyListener.getInstance("0123456789.,"));
        campo.setRawInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        campo.setText(wifi.endereco.substring(0, wifi.endereco.lastIndexOf('.') + 1));
        campo.setSelection(campo.length());
        leve("Procurar de novo", this::procurar);
        deixarVoltar();
    }

    private void semTvEm(String endereco, List<JSONObject> ligadas, boolean temAlguem) {
        if (!ligadas.isEmpty()) limpar("Esta já está ligada", "É a TV que atende nesse endereço.");
        else if (temAlguem) limpar("Há um aparelho aí, mas ele não atende como TV", "Confira se o endereço é mesmo o da TV. Na LG, o LG Connect Apps tem de estar ligado, nos ajustes de rede.");
        else limpar("Ninguém respondeu nesse endereço", "Confira o endereço na tela da TV e se ela está ligada, no mesmo Wi-Fi que o celular.");
        botao("Digitar de novo", this::pedirEndereco);
        if (ligadas.isEmpty() && temAlguem) eUmFireTv(List.of(new JSONObject(Map.of("tipo", "fire", "nome", "Fire TV", "endereco", endereco))), () -> semTvEm(endereco, ligadas, temAlguem));
        porAsLigadas(ligadas);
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
            boolean ligou = Tv.de(tv, wifi, guardado.identidade()).ligar(pessoa(desta, digitado));
            if (ligou) {
                tv.remove("fechada");
                guardado.guardarTv(tv.put("deOnde", wifi.endereco));
                Despertar.marcar(this, Despertar.SOZINHO);
            }
            // Quem desistiu de digitar o código volta à procura; o não na tela da TV pode ter sido sem querer.
            naTela(desta, ligou || google ? this::continuar : () -> naoLigou(tv, "A TV não aceitou", "Quando ela perguntar, escolha com o controle dela a resposta que permite.", "Tentar de novo"));
        }, falhou -> naTela(desta, () -> {
            if (falhou instanceof Tv.FaltaPreparar) preparar(List.of(tv), null);
            else if (google) naoLigou(tv, "A TV não aceitou", "O código pode ter saído da tela dela. Vamos pedir outro.", "Pedir outro código");
            else naoLigou(tv, "A TV não respondeu", "Confira se ela está ligada e se o celular está no mesmo Wi-Fi que ela.", "Tentar de novo");
        }));
    }

    /** Quem responde à TV por esta tela: digita aqui o código dela, que chega pelo `digitado`, ou responde lá, com o controle. */
    private Tv.Pessoa pessoa(int desta, LinkedBlockingQueue<String> digitado) {
        return new Tv.Pessoa() {
            @Override public String codigo(boolean errado) throws InterruptedException {
                naTela(desta, () -> Tela.this.codigo(desta, errado, digitado));
                String codigo = digitado.take();
                return codigo.equals(DESISTIU) ? null : codigo;
            }

            @Override public void olharParaATv(String dizeres) {
                naTela(desta, () -> {
                    ocupar("Olhe para a TV", dizeres);
                    coluna.setKeepScreenOn(true);
                    vez = desta;
                });
            }
        };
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

    /** Um lugar para digitar um código, com o teclado já aberto, e o botão Pronto, que o entrega. */
    private EditText campo(String oQue, int tamanho, Consumer<String> aoAcabar) {
        EditText campo = lugar(oQue, tamanho);
        pronto(campo, () -> aoAcabar.accept(campo.getText().toString()));
        campo.requestFocus();
        campo.post(() -> getSystemService(InputMethodManager.class).showSoftInput(campo, 0));
        return campo;
    }

    /** Um lugar para digitar um nome de até tantas letras. */
    private EditText lugar(String oQue, int tamanho, int letras) {
        EditText lugar = lugar(oQue, tamanho);
        lugar.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        lugar.setFilters(new InputFilter[] {new InputFilter.LengthFilter(letras)});
        return lugar;
    }

    private EditText lugar(String oQue, int tamanho) {
        EditText lugar = new EditText(this);
        lugar.setImeOptions(EditorInfo.IME_ACTION_DONE);
        lugar.setTextSize(tamanho);
        lugar.setGravity(Gravity.CENTER);
        lugar.setContentDescription(oQue);
        por(lugar, 8);
        return lugar;
    }

    /** O botão Pronto. O do teclado, no `ultimo` lugar de digitar, faz o mesmo. */
    private void pronto(EditText ultimo, Runnable acao) {
        ultimo.setOnEditorActionListener((lugar, qual, tecla) -> {
            acao.run();
            return true;
        });
        botao("Pronto", acao);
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
        if (qual != LOCALIZACAO) {
            pedirBateria();
            return;
        }
        // Depois do segundo não, o Android recusa sem perguntar: só nas informações do ajudante dá para mudar de ideia. Quem fechou a
        // pergunta sem responder demorou mais, e o toque a mais, com ela já aberta, vem sem resposta nenhuma.
        boolean recusou = respostas.length > 0 && !Wifi.permitido(this) && !aindaPergunta && !perguntaDeNovo();
        if (recusou && SystemClock.elapsedRealtime() - pediuOWifi < NEM_PERGUNTOU) informacoes();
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
        if (nova != null && podeTrocar && !tentouANova() && !Olheiro.acompanhando()) {
            trocarPelaNova();
            return;
        }
        // O celular que o fechou à força apagou a hora marcada. É aqui que ela volta e que ele descobre quanto tempo ficou parado.
        Despertar.marcar(this, Despertar.SOZINHO);
        if (guardado.pronto()) limpar("Tudo ligado", "No Quero Ver, sorteie ou escolha um filme ou série e toque em Vamos assistir. Eu conto o tempo na TV e marco sozinho quando acabar.");
        else limpar("Não estou olhando nenhuma TV", "Ligue a chave de uma delas para eu voltar a marcar sozinho o que você vê.");
        if (SystemClock.elapsedRealtime() - contaramEm > AINDA_VALE) esquecer();
        Cartoes cartoes = new Cartoes(this, pecas);
        Wifi wifi = Wifi.agora(this);
        for (JSONObject tv : guardado.tvs()) {
            Cartao cartao = new Cartao(this, pecas, tv, () -> mudar(tv), olha -> olhar(tv, olha), tecla -> apertar(tv, tecla, cartoes), botao -> {
                if (botao.has("toque")) tocar(botao, cartoes);
                else fazer(tv, botao);
            });
            cartoes.por(cartao);
            JSONObject contou = contaram.get(cartao.chave);
            if (cartao.olhada() && contou != null) cartao.mostrar(contou);
            else if (!cartao.olhada() || wifi == null || !wifi.podeTer(tv)) cartao.porLonge();
        }
        cartoes.dizer(guardado.pronto() ? semNenhuma : "");
        cartoes.arrumar();
        por(cartoes, 0);
        contarAsTvs(vez, cartoes);
        texto("Só procuro as TVs com a chave ligada. Toque no nome de uma para trocá-lo e ver os ajustes dela.");
        ajustes(podeTrocar);
        if (podeTrocar && tentouANova()) {
            texto("Saiu uma versão nova, mas ela não foi instalada. Se o celular não deixar, baixe-a no Quero Ver, em Ajustes.");
            leve("Atualizar", this::trocarPelaNova);
        } else if (podeTrocar && nova != null) {
            texto("Saiu uma versão nova. Eu me atualizo quando acabar o que você está vendo.");
        }
        botao("Voltar ao Quero Ver", () -> {
            if (!chamada || !moveTaskToBack(true)) abrir(guardado.casa());
        });
        leve("Pôr outra TV", this::procurar);
        leve("Desligar o ajudante", this::desligar);
        texto("Versão " + guardado.versao() + "." + (podeTrocar ? " Quando sair outra, eu me atualizo." : ""));
        // Na volta das configurações do celular ou do Quero Ver, o que ela diz pode ter mudado.
        aoVoltar = this::deNovo;
        naDeSempre = true;
    }

    /**
     * Os ajustes do celular de que ele precisa, com um toque que leva ao lugar de cada um. O que já está feito continua à vista: se
     * sumisse, a pessoa não saberia se ainda vale.
     */
    private void ajustes(boolean podeTrocar) {
        JSONObject parado = guardado.parado();
        LinearLayout cartao = pecas.coluna();
        cartao.setBackgroundResource(R.drawable.cartao);
        cartao.setPadding(pecas.dp(16), pecas.dp(14), pecas.dp(16), pecas.dp(10));
        por(cartao, 20);
        TextView alto = pecas.letras("Ajustes do celular", 18, 700, R.color.texto);
        TextView conta = pecas.letras("", 16, 450, R.color.apoio);
        pecas.por(cartao, alto, 0);
        if (parado != null) {
            String quanto = horas(parado.optLong("ate") - parado.optLong("de")) + ", até " + quando(parado.optLong("ate"));
            pecas.por(cartao, pecas.letras("O celular me deixou parado por " + quanto + ". Nesse tempo, não olhei a TV.", 16, 450, R.color.texto), 6);
        }
        pecas.por(cartao, conta, 6);

        int faltam = ajuste(cartao, !semAvisos(), "Notificações permitidas", "Notificações", "É por elas que eu conto o que marquei, com um botão para desfazer.", this::avisos);
        if (semBateria()) faltam += ajuste(cartao, false, "", "Bateria", "Sem essa permissão, posso parar no meio do filme.", this::pedirBateria);
        // Há celular que o deixa usar a bateria e o fecha do mesmo jeito, por um ajuste da marca.
        else faltam += ajuste(cartao, parado == null, "Bateria sem restrição", "Bateria", "Na tela que abrir, procure a parte da bateria e escolha Sem restrições.", this::informacoes);
        boolean daXiaomi = Build.MANUFACTURER.toLowerCase(Locale.ROOT).matches("xiaomi|redmi|poco");
        boolean comInicio = !daXiaomi || comInicioAutomatico(parado);
        if (daXiaomi)
            faltam += ajuste(cartao, comInicio, "Início automático ligado", "Início automático", "Os celulares " + Build.BRAND + " fecham os aplicativos que não conhecem. Na lista que abrir, ligue a chave do ajudante.", this::inicioAutomatico);
        faltam += ajuste(cartao, podeTrocar, "Atualização automática permitida", "Atualização automática",
                (nova == null ? "" : "Saiu uma versão nova. ") + "Na tela que abrir, ligue a chave. É uma vez só.", () -> configurar(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES));
        // Com o nome de todos já escrito, ou contado pelas TVs, não falta nada.
        boolean contaOWifi = Wifi.contaONome(this);
        if (contaOWifi || guardado.asQueOlha().stream().anyMatch(tv -> Guardado.wifi(tv).isEmpty() && !Guardado.vaiContarOWifi(tv)))
            faltam += ajuste(cartao, contaOWifi, "Nome do Wi-Fi permitido", "Nome do Wi-Fi", oQueFaltaAoWifi(), this::nomeDoWifi);

        conta.setText(faltam == 0 ? "Tudo certo. Para conferir um deles no celular, toque nele." : faltam == 1 ? "Falta um. Toque nele para abrir no celular." : "Faltam " + faltam + ". Toque em cada um para abrir no celular.");
        if (parado == null && comInicio) return;
        pecas.por(cartao, pecas.botao("Já ajustei", 16, R.color.texto, R.drawable.botao_do_cartao, () -> {
            guardado.jaAjustou();
            deNovo();
        }), 8);
    }

    /** Uma linha dos ajustes: o que está feito, ou o que falta e para quê. Devolve quantos faltam nela, nenhum ou um. */
    private int ajuste(LinearLayout cartao, boolean feito, String comoEsta, String qual, String paraQue, Runnable abrir) {
        LinearLayout linha = pecas.coluna();
        linha.setBackgroundResource(R.drawable.toque);
        linha.setGravity(Gravity.CENTER_VERTICAL);
        linha.setMinimumHeight(pecas.dp(48));
        linha.setPadding(0, pecas.dp(8), 0, pecas.dp(8));
        linha.setOnClickListener(ela -> abrir.run());
        TextView nome = pecas.letras(feito ? comoEsta : qual, 17, 600, feito ? R.color.texto : R.color.amarelo);
        nome.setCompoundDrawablesRelativeWithIntrinsicBounds(feito ? R.drawable.feito : R.drawable.falta, 0, 0, 0);
        nome.setCompoundDrawablePadding(pecas.dp(10));
        pecas.por(linha, nome, 0);
        if (!feito) {
            TextView explica = pecas.letras(paraQue, 16, 450, R.color.apoio);
            explica.setPaddingRelative(pecas.dp(30), 0, 0, 0);
            pecas.por(linha, explica, 2);
        }
        pecas.por(cartao, linha, 0);
        return feito ? 0 : 1;
    }

    /** O pedido do Android ou, para quem já disse não a ele, a tela das notificações, que é onde dá para mudar de ideia. */
    private void avisos() {
        if (semAvisos() && shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS)) {
            pedirPermissoes();
            return;
        }
        nasConfiguracoes = true;
        startActivity(new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName()));
    }

    private boolean perguntaDeNovo() {
        return shouldShowRequestPermissionRationale(Manifest.permission.ACCESS_FINE_LOCATION);
    }

    private String oQueFaltaAoWifi() {
        if (Wifi.permitido(this)) return "Ligue a localização do celular: sem ela, o Android não me conta o nome.";
        if (Wifi.soPorPerto(this)) return "Você deixou só a localização aproximada, e o Android só conta o nome com a exata. Toque para mudar.";
        return "Para eu anotar sozinho em qual Wi-Fi cada TV fica. O Android trata isso como localização: quando ele perguntar, permita durante o uso do app. Só leio o nome.";
    }

    /** O que falta para o Android contar o nome do Wi-Fi: a permissão ou a localização do celular ligada. */
    private void nomeDoWifi() {
        if (!Wifi.permitido(this)) {
            aindaPergunta = perguntaDeNovo();
            pediuOWifi = SystemClock.elapsedRealtime();
            requestPermissions(Wifi.PERMISSOES, LOCALIZACAO);
        } else if (Wifi.contaONome(this)) {
            informacoes();
        } else {
            nasConfiguracoes = true;
            startActivity(new Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS));
        }
    }

    /**
     * Se a chave do Início automático da Xiaomi está ligada para ele. Só ela sabe, e por um caminho que não promete a ninguém: onde ele
     * não responde, ou diz outra coisa, vale o que a pessoa disse, até o celular o deixar parado.
     */
    private boolean comInicioAutomatico(JSONObject parado) {
        try {
            Object resposta = Class.forName("android.miui.AppOpsUtils").getMethod("getApplicationAutoStart", Context.class, String.class).invoke(null, this, getPackageName());
            if (Integer.valueOf(LIGADO).equals(resposta)) return true;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError e) {
            android.util.Log.i(Vigia.REGISTRO, "o celular não diz se o início automático está ligado: " + e);
        }
        return guardado.ajustado() && parado == null;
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
        continuar();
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
        Olheiro.ja();
    }

    /**
     * Os ajustes de uma TV: o nome que a pessoa quer para ela, o do Wi-Fi, da que não conta em qual está, e a chave de quem a divide com
     * mais gente. Quem não a quer mais a tira por aqui. O teclado só abre no toque num nome: aberto de saída, ele taparia o resto.
     */
    private void mudar(JSONObject tv) {
        JSONObject agora = guardado.guardada(tv);
        // O nome que a pessoa mesma escreveu, ela troca aqui. O que a TV ou o celular contaram, não.
        boolean escreveu = !tv.optString("meuWifi").isEmpty();
        String doWifi = agora == null || (escreveu && agora.optString("wifi").isEmpty()) ? "" : Guardado.wifi(agora);
        limpar("Ajustes desta TV", "O nome que você quer para ela:");
        EditText nome = lugar("Nome da TV", 24, MAIOR_NOME);
        // O dela na rede, que volta a valer se a pessoa apagar o seu.
        nome.setHint(tv.optString("nome"));
        nome.setText(Guardado.nome(tv));
        nome.setSelectAllOnFocus(true);
        EditText wifi = null;
        boolean vaiSaber = Guardado.vaiContarOWifi(tv) || Wifi.contaONome(this);
        if (doWifi.isEmpty()) {
            texto("Em qual Wi-Fi ela fica? " + (vaiSaber ? "Anoto sozinho quando a encontrar, ou escreva aqui." : "Escreva o nome como aparece no celular" + (escreveu ? "." : ", ou deixe que eu anote sozinho.")));
            wifi = lugar("Nome do Wi-Fi", 20, MAIOR_WIFI);
            wifi.setHint("Nome do Wi-Fi");
            wifi.setText(tv.optString("meuWifi"));
            wifi.setSelectAllOnFocus(true);
            nome.setImeOptions(EditorInfo.IME_ACTION_NEXT);
        } else {
            texto("Ela está no Wi-Fi " + doWifi + ".");
        }
        LinearLayout perguntar = pecas.cartao();
        pecas.por(perguntar, pecas.chave("Perguntar antes de marcar", agora != null && agora.optBoolean("perguntar"), ligada -> guardado.perguntarAntes(tv, ligada)), 0);
        pecas.por(perguntar, pecas.letras("Para a TV que mais gente usa: o que passar nela só vai para Já vi depois que você disser que era você. O que você puser pelo Vamos assistir, eu marco sozinho.",
                16, 450, R.color.apoio), 6);
        por(perguntar, 24);
        EditText doLugar = wifi;
        pronto(wifi == null ? nome : wifi, () -> chamar(tv, nome, doLugar == null ? tv.optString("meuWifi") : doLugar.getText().toString()));
        if (wifi != null && !vaiSaber && !escreveu) leve("Anotar o Wi-Fi sozinho", () -> {
            chamar(tv, nome, "");
            nomeDoWifi();
        });
        leve("Tirar esta TV", () -> tirar(tv));
        voltarPara(this::continuar);
    }

    private void chamar(JSONObject tv, EditText nome, String wifi) {
        guardado.chamar(tv, nome.getText().toString().trim(), wifi.trim());
        continuar();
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
        Olheiro.ja();
        trabalhar(() -> Casa.pedir(casa, passe, "sair", new JSONObject()), falhou -> {});
        continuar();
    }

    /**
     * Mostra em cada cartão o que a TV dele está contando agora, e de novo de tempo em tempo, enquanto a pessoa está nesta tela. Sem
     * nenhuma para olhar, o servidor só fica sabendo disso.
     */
    private void contarAsTvs(int desta, Cartoes cartoes) {
        trabalhar(() -> {
            olharAgora(desta, cartoes);
            naTela(desta, () -> {
                if (!cartoes.olhadas().isEmpty()) depois(desta, OLHAR_DE_NOVO, () -> contarAsTvs(desta, cartoes));
            });
        }, falhou -> {});
    }

    /** Olha as TVs uma vez e põe em cada cartão o que a dele contou. */
    private void olharAgora(int desta, Cartoes cartoes) {
        JSONObject resposta = Despertar.olhar(this, false);
        Map<String, JSONObject> fichas = new HashMap<>();
        for (JSONObject tv : guardado.tvs()) fichas.put(Guardado.chave(tv), tv);
        naTela(desta, () -> {
            if (!guardado.ligado()) {
                continuar();
                return;
            }
            JSONArray agora = resposta == null ? null : resposta.optJSONArray("cartoes");
            List<Cartao> olhadas = cartoes.olhadas();
            // Uma resposta que falta pode ser só um soluço da internet: os cartões ficam como estavam, com as teclas, que vão direto à TV.
            semResposta = agora == null ? semResposta + 1 : 0;
            if (semResposta == 1 && olhadas.stream().anyMatch(Cartao::respondeu)) {
                olhadas.forEach(Cartao::soltar);
                return;
            }
            contaram.clear();
            contaramEm = SystemClock.elapsedRealtime();
            for (int i = 0; i < olhadas.size(); i++) {
                Cartao cartao = olhadas.get(i);
                JSONObject este = agora == null ? null : agora.optJSONObject(i);
                if (fichas.containsKey(cartao.chave)) cartao.aprendeu(fichas.get(cartao.chave));
                if (este != null) {
                    contaram.put(cartao.chave, este);
                    cartao.mostrar(este);
                } else if (!cartao.longe()) {
                    cartao.dizer(SEM_INTERNET);
                }
            }
            semNenhuma = agora != null ? resposta.optString("nenhuma") : olhadas.stream().allMatch(Cartao::longe) ? SEM_INTERNET : "";
            cartoes.dizer(olhadas.isEmpty() ? "" : semNenhuma);
            cartoes.arrumar();
        });
    }

    /* O que a pessoa manda pelo cartão, que muda com a olhada de logo depois: ela já diz como a TV ficou. */

    private void apertar(JSONObject tv, Tecla tecla, Cartoes cartoes) {
        int desta = vez;
        trabalhar(() -> {
            if (Vigia.apertar(this, tv.optString("nome"), tecla)) olharAgora(desta, cartoes);
        }, falhou -> {});
    }

    /** O botão que faz o mesmo que o de um aviso. */
    private void tocar(JSONObject botao, Cartoes cartoes) {
        int desta = vez;
        trabalhar(() -> {
            Despertar.tocou(this, botao.optString("aviso"), botao.optString("toque"));
            olharAgora(desta, cartoes);
        }, falhou -> {});
    }

    private void esquecer() {
        contaram.clear();
        semNenhuma = "";
    }

    /**
     * O que faz um botão do servidor: mostrar o controle remoto desta TV, ler o nome na tela dela, ligar a depuração dela, mostrar uma
     * página de opções ou abrir um lugar do Quero Ver.
     */
    private void fazer(JSONObject tv, JSONObject botao) {
        // Na volta, o que os cartões diziam já não vale.
        esquecer();
        JSONObject leitura = botao.optJSONObject("ler");
        JSONObject ajuste = botao.optJSONObject("depurar");
        JSONObject pagina = botao.optJSONObject("escolher");
        if (botao.optBoolean("remoto")) controle(tv);
        else if (leitura != null) lerNaTela(tv, leitura);
        else if (ajuste != null) ajustar(tv, ajuste, ajuste);
        else if (pagina != null) escolher(pagina, this::continuar);
        else abrir(guardado.casa() + "/" + botao.optString("abrir"));
    }

    /** O controle remoto inteiro de uma TV. Sem o letreiro em cima, ele cabe todo na tela, e ninguém a rola para achar uma tecla. */
    private void controle(JSONObject tv) {
        esvaziar();
        folgar(16, 20);
        naMao = new ControleRemoto(this, pecas, tv, titulo(Guardado.nome(tv)), () -> volume(tv));
        por(naMao, 0);
        paraTras = this::continuar;
        leve("Fechar o controle", this::continuar);
    }

    /** Os jeitos de mexer no volume da TV em que este Fire TV está encaixado, que só o servidor sabe. */
    private void volume(JSONObject tv) {
        int desta = ocupar("Um instante…", null);
        voltarPara(() -> controle(tv));
        trabalhar(() -> {
            JSONArray jeitos = Volume.jeitos(this, tv).getJSONArray("jeitos");
            naTela(desta, () -> escolherOVolume(tv, jeitos));
        }, falhou -> naTela(desta, () -> {
            limpar("Sem internet", "Não consegui falar com o Quero Ver. Confira a internet do celular.");
            botao("Tentar de novo", () -> volume(tv));
            voltarPara(() -> controle(tv));
        }));
    }

    /** Cada toque já mexe no volume pelo jeito tocado, e o que fica valendo é o último: a pessoa para quando ele subir. */
    private void escolherOVolume(JSONObject tv, JSONArray jeitos) {
        boolean temRaio = Volume.temRaio(this);
        limpar("O volume da TV", temRaio ? "O volume é da TV em que o Fire TV está, e não dele. Aponte o celular para ela e toque na marca: se o volume subir, pronto. Se não subir, tente as outras."
                : "O volume é da TV em que o Fire TV está, e não dele, e este celular não tem infravermelho para falar com ela. Toque abaixo para ver se ela deixa o Fire TV mexer. Se não subir, o volume fica no controle dela.");
        JSONObject ficha = guardado.guardada(tv);
        JSONObject escolhido = ficha == null ? null : ficha.optJSONObject("volume");
        String qual = escolhido == null ? "" : escolhido.optString("nome");
        LinearLayout lista = pecas.lista();
        List<TextView> linhas = new ArrayList<>();
        for (int i = 0; i < jeitos.length(); i++) {
            JSONObject jeito = jeitos.optJSONObject(i);
            TextView linha = pecas.opcao(jeito.optString("nome"), () -> {});
            linha.setOnClickListener(ela -> {
                linhas.forEach(outra -> marcar(outra, outra == ela));
                guardado.guardarVolume(tv, jeito);
                testarOVolume(tv, jeito);
            });
            marcar(linha, jeito.optString("nome").equals(qual));
            linhas.add(linha);
            pecas.por(lista, linha, 0);
        }
        por(lista, 18);
        botao("Voltar ao controle", () -> controle(tv));
        paraTras = () -> controle(tv);
    }

    private static void marcar(TextView linha, boolean escolhida) {
        linha.setCompoundDrawablesRelativeWithIntrinsicBounds(0, 0, escolhida ? R.drawable.feito : 0, 0);
        linha.setSelected(escolhida);
    }

    /** Um toque para cima no volume, por este jeito. O servidor fica sabendo qual foi: é como se descobre o que vale para cada TV. */
    private void testarOVolume(JSONObject tv, JSONObject jeito) {
        Volume peloRaio = Volume.de(this, jeito);
        if (peloRaio != null) peloRaio.mandar(Tecla.MAIS, false);
        else trabalhar(() -> {
            Wifi wifi = Wifi.agora(this);
            if (wifi != null) Tv.de(guardado.guardada(tv), wifi, guardado.identidade()).apertar(Tecla.MAIS, 1);
        }, falhou -> {});
        trabalhar(() -> Casa.pedir(guardado.casa(), guardado.passe(), "volume", new JSONObject().put("tv", tv.optString("nome")).put("escolheu", jeito.optString("nome"))), falhou -> {});
    }

    /**
     * Uma página de opções, {titulo, texto, opcoes}. Cada opção é um botão do servidor: as que têm um `toque` ficam numa lista, e a
     * escolhida faz isso e volta às TVs; a que tem o que `escolher` leva a outra página, de que se volta a esta. O Voltar leva à `volta`.
     */
    private void escolher(JSONObject pagina, Runnable volta) {
        limpar(pagina.optString("titulo"), null);
        paragrafos(pagina.optString("texto"));
        JSONArray opcoes = pagina.optJSONArray("opcoes");
        LinearLayout lista = pecas.lista();
        if (opcoes.length() > 0) por(lista, 18);
        for (int i = 0; i < opcoes.length(); i++) {
            JSONObject opcao = opcoes.optJSONObject(i);
            JSONObject outra = opcao.optJSONObject("escolher");
            if (outra == null) pecas.por(lista, pecas.opcao(opcao.optString("rotulo"), () -> escolheu(opcao)), 0);
            else leve(opcao.optString("rotulo"), () -> escolher(outra, () -> escolher(pagina, volta)));
        }
        voltarPara(volta);
    }

    private void escolheu(JSONObject opcao) {
        int desta = ocupar(opcao.optString("fazendo"), null);
        trabalhar(() -> {
            Despertar.tocou(this, opcao.optString("aviso"), opcao.optString("toque"));
            naTela(desta, this::continuar);
        }, falhou -> {});
    }

    /**
     * O ajuste que a pessoa faz uma vez na TV, para ela contar tudo o que mostra. O que fazer e o que dizer de cada jeito como pode acabar
     * vêm do servidor, no `ajuste`: {titulo, texto, rotulo, aceitou, recusou, fechada, sumiu}, os quatro também {titulo, texto, rotulo}. O
     * `agora` é o que esta tela mostra dele.
     */
    private void ajustar(JSONObject tv, JSONObject ajuste, JSONObject agora) {
        limpar(agora.optString("titulo"), null);
        paragrafos(agora.optString("texto"));
        coluna.setKeepScreenOn(true);
        boolean fechada = agora == ajuste.optJSONObject("fechada");
        // Da TV que disse não, a porta está aberta: quando tentar de novo, é a pessoa quem diz.
        if (agora == ajuste || fechada) {
            esperarADepuracao(List.of(tv), fechada, ela -> depurar(ela, ajuste));
            aoVoltar = () -> ajustar(tv, ajuste, agora);
        }
        boolean deu = agora == ajuste.optJSONObject("aceitou");
        botao(agora.optString("rotulo"), deu ? this::continuar : () -> depurar(tv, ajuste));
        // Quando deu certo, o próprio botão já volta.
        if (deu) paraTras = this::continuar;
        else voltarPara(this::continuar);
    }

    private void depurar(JSONObject tv, JSONObject ajuste) {
        int desta = ocupar("Chamando a TV…", null);
        JSONObject ficha = guardado.guardada(tv);
        Consumer<String> acabou = como -> naTela(desta, () -> ajustar(tv, ajuste, ajuste.optJSONObject(como)));
        trabalhar(() -> {
            Wifi wifi = Wifi.agora(this);
            if (wifi == null || ficha == null) throw new IOException("sem Wi-Fi ou sem TV");
            String disse = Tv.de(ficha, wifi, guardado.identidade()).depurar(pessoa(desta, null));
            if (disse != null) guardado.aprender(ficha);
            acabou.accept(disse == null ? "recusou" : "aceitou");
            contarDaDepuracao(tv, String.valueOf(disse));
        }, falhou -> {
            acabou.accept(falhou instanceof Tv.FaltaPreparar ? "fechada" : "sumiu");
            contarDaDepuracao(tv, falhou.toString());
        });
    }

    /** Conta ao servidor o que ela disse de si, ou por que não deu: é o que ensina a ler os aplicativos dela, ou a acertar os passos. */
    private void contarDaDepuracao(JSONObject tv, String disse) {
        trabalhar(() -> Casa.pedir(guardado.casa(), guardado.passe(), "depurou", new JSONObject().put("tv", tv.optString("nome")).put("disse", disse)), falhou -> {});
    }

    /**
     * Lê na tela da TV o nome do que está passando, uma foto depois da outra, até o servidor achar ou desistir. Quem sai no meio, como
     * para pausar a TV pelo celular, recomeça na volta.
     */
    private void lerNaTela(JSONObject tv, JSONObject leitura) {
        int desta = ocupar(leitura.optString("titulo"), leitura.optString("texto"));
        // A pessoa está com o controle na mão e os olhos na TV: a tela do celular não pode apagar no meio.
        coluna.setKeepScreenOn(true);
        TextView como = pecas.letras("Tirando a primeira foto…", 17, 500, R.color.ciano);
        como.setGravity(Gravity.CENTER_HORIZONTAL);
        por(como, 16);
        voltarPara(this::continuar);
        aoVoltar = () -> lerNaTela(tv, leitura);
        tirarFoto(desta, tv, leitura, 1, como);
    }

    private void tirarFoto(int desta, JSONObject tv, JSONObject leitura, int quantas, TextView como) {
        trabalhar(() -> {
            JSONObject resposta = Vigia.lerNaTela(this, tv, quantas, false);
            boolean acabou = resposta.isNull("deNovo");
            naTela(desta, () -> {
                if (acabou) {
                    lida(tv, resposta);
                    return;
                }
                como.setText(resposta.optString("texto"));
                depois(desta, resposta.optInt("deNovo") * 1000, () -> tirarFoto(desta, tv, leitura, quantas + 1, como));
            });
            // O que ele achou passa a ser acompanhado já, mesmo que a pessoa guarde o celular agora.
            if (acabou) Despertar.olhar(this, false);
        }, falhou -> naTela(desta, () -> {
            limpar("Não consegui ler a tela da TV", "Não consegui falar com o Quero Ver. Confira a internet do celular.");
            botao("Tentar de novo", () -> lerNaTela(tv, leitura));
            voltarPara(this::continuar);
        }));
    }

    /** O que a leitura deu: o que está passando, que ele já acompanha, ou por que não deu para saber. */
    private void lida(JSONObject tv, JSONObject resposta) {
        limpar(resposta.optString("titulo"), resposta.optString("texto"));
        JSONArray botoes = resposta.optJSONArray("botoes");
        for (int i = 0; botoes != null && i < botoes.length(); i++) {
            JSONObject qual = botoes.optJSONObject(i);
            leve(qual.optString("rotulo"), () -> fazer(tv, qual));
        }
        voltarPara(this::continuar);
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

    /** Acaba com a tela de agora. O que vem depois começa do zero. */
    private void esvaziar() {
        folgar(48, 32);
        vez++;
        aoVoltar = null;
        paraTras = null;
        naDeSempre = false;
        naMao = null;
        if (coluna.hasFocus()) getSystemService(InputMethodManager.class).hideSoftInputFromWindow(coluna.getWindowToken(), 0);
        rolagem.scrollTo(0, 0);
        coluna.removeAllViews();
        coluna.setKeepScreenOn(false);
    }

    private void limpar(String titulo, String dizeres) {
        esvaziar();
        TextView marca = pecas.letras("Quero Ver", 24, 400, R.color.aceso);
        marca.setTypeface(getResources().getFont(R.font.neon));
        marca.setShadowLayer(pecas.dp(9), 0, 0, 0xCC00B7FF);
        por(marca, 0);
        por(titulo(titulo), 36);
        if (dizeres != null) texto(dizeres);
    }

    /** O espaço vazio no alto e no pé da tela. */
    private void folgar(int acima, int embaixo) {
        coluna.setPadding(pecas.dp(24), pecas.dp(acima), pecas.dp(24), pecas.dp(embaixo));
    }

    private TextView titulo(String qual) {
        TextView titulo = pecas.letras(qual, 27, 750, R.color.texto);
        titulo.setFontVariationSettings("'wght' 750, 'wdth' 88");
        if (Build.VERSION.SDK_INT >= 28) titulo.setAccessibilityHeading(true);
        return titulo;
    }

    /** Uma tela de espera. Devolve a vez dela. */
    private int ocupar(String titulo, String dizeres) {
        limpar(titulo, dizeres);
        ProgressBar roda = new ProgressBar(this);
        por(roda, 28);
        return vez;
    }

    private void texto(String dizeres) {
        TextView texto = pecas.letras(dizeres, 17, 450, R.color.apoio);
        texto.setLineSpacing(0, 1.25f);
        por(texto, 12);
    }

    /** Um texto do servidor de vários parágrafos. Os numerados, "1. …", são um passo a passo. */
    private void paragrafos(String dizeres) {
        List<String> passos = new ArrayList<>();
        for (String paragrafo : dizeres.split("\n\n")) {
            if (paragrafo.matches("\\d\\. .*")) {
                passos.add(paragrafo.substring(3));
                continue;
            }
            acabarOsPassos(passos);
            texto(paragrafo);
        }
        acabarOsPassos(passos);
    }

    private void acabarOsPassos(List<String> passos) {
        if (!passos.isEmpty()) por(pecas.passos(passos), 18);
        passos.clear();
    }

    private void botao(String rotulo, Runnable acao) {
        porBotao(pecas.botao(rotulo, 17, R.color.tinta, R.drawable.botao, acao), 26);
    }

    private void leve(String rotulo, Runnable acao) {
        porBotao(pecas.botao(rotulo, 17, R.color.texto, R.drawable.botao_leve, acao), 12);
    }

    private void porBotao(TextView botao, int acima) {
        botao.setMinHeight(pecas.dp(54));
        por(botao, acima);
    }

    /** O botão Voltar. O do celular faz o mesmo. */
    private void voltarPara(Runnable tela) {
        paraTras = tela;
        leve("Voltar", tela);
    }

    private void por(View peca, int acima) {
        pecas.por(coluna, peca, acima);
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
