package quero.ver.ajudante.tv;

import static java.util.Map.entry;

import java.io.IOException;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Uma TV com Android por dentro, vista pela depuração, que vem desligada e que a pessoa liga uma vez nos ajustes dela. Por ali ela diz
 * se está ligada, o aplicativo da frente e, da sessão de mídia dele, se toca, o ponto e, nos que contam, o título; a duração, não. Nos
 * que não contam o título, o AFundo lê o que der. É o único caminho até a Fire TV e, na Google TV, o que conta o que o controle dela
 * não diz.
 *
 * As perguntas são as da biblioteca androidtv (https://pypi.org/project/androidtv/).
 */
abstract class Android extends Tv {
    static final int PORTA = 5555;

    protected static final String QUE_FORCA = "dumpsys power | grep mWakefulness=";
    protected static final List<String> DORMINDO = List.of("Asleep", "Dozing");
    /** Quanto a TV leva para atender a uma tecla. */
    protected static final int ATENDER = 1000;
    /** Cada Android diz de um jeito quem está na frente, e a resposta vem com uma linha para cada um dos que esta versão tem. */
    private static final String O_QUE_MOSTRA = QUE_FORCA + "; echo '#'; "
            + "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp|mInputMethodTarget|mInputMethodInputTarget|imeLayeringTarget|imeInputTarget'; echo '#'; "
            + "dumpsys media_session; echo '#'; cat /proc/uptime; echo '#'; cmd settings get global hdmi_control_enabled 2>/dev/null";

    private static final Pattern FORCA = Pattern.compile("mWakefulness=(\\w+)");
    /** "u0 pacote/tela": o usuário da TV, o aplicativo e a tela dele. */
    private static final Pattern NA_FRENTE = Pattern.compile("(mCurrentFocus|mFocusedApp|\\w*Target)\\b.*? u\\d+ ([\\w.]+)/");
    private static final Pattern DE_QUEM = Pattern.compile("^\\s*package=(\\S+)$", Pattern.MULTILINE);
    private static final Pattern COMO_ESTA = Pattern.compile("state=PlaybackState \\{state=(?:\\w+\\()?(\\d+)\\)?, position=(-?\\d+), .*?speed=(-?[\\d.]+), updated=(\\d+)");
    private static final Pattern O_QUE_TOCA = Pattern.compile("metadata: ?size=\\d+, description=(.*)");
    private static final int PAUSADA = 2;
    /** Tocando ou correndo, para a frente ou para trás: nos três, o ponto anda sozinho, na velocidade que ela diz. */
    private static final Set<Integer> TOCANDO = Set.of(3, 4, 5);

    /** Como está o Wi-Fi dela, numa linha só: ligado a um, pelo nome, ou a nenhum. Só o Android 11 em diante sabe responder. */
    private static final String COMO_ESTA_O_WIFI = "cmd wifi status 2>/dev/null | grep -m1 -E '^Wifi is (.*connected|disabled)'";
    private static final String LIGADO_A = "connected to ";
    /**
     * O nome do Wi-Fi em todos os lugares em que o Android o escreve, um por linha: a Fire TV o esconde em alguns. Das redes guardadas na
     * TV, só vale a de agora, que se acha pelo número dela. O dumpsys tem linhas enormes, em que o grep do Android 14 quebra ao procurar
     * uma expressão: dele, só se procura o que é fixo.
     */
    private static final String EM_QUE_REDE = "w=$(dumpsys wifi | grep -F -e 'mWifiInfo SSID: ' -e 'mNetworkInfo ' -e ' SSID: '); "
            + "n=$(echo \"$w\" | grep -m1 'mWifiInfo SSID: ' | grep -oE 'Net ID: [0-9]+'); "
            + "(echo \"$w\" | grep -E 'mWifiInfo|mNetworkInfo'; [ \"$n\" ] && echo \"$w\" | grep -m1 \"${n#Net } SSID: \"; dumpsys netstats | grep -m1 'iface=wlan'; "
            + "dumpsys connectivity | grep -m1 'NetworkAgentInfo.*WIFI') 2>/dev/null | grep -oE '( SSID: | extra: |networkId=)(\"[^\"]*\"|[^\",][^,]*)'";
    /** O nome vem entre aspas. Sem elas, só vale o do primeiro lugar, que, na TV fora de um Wi-Fi, é um aviso entre < e >. */
    private static final List<Pattern> NOME_DO_WIFI = List.of(Pattern.compile("(?:[:=] ?|" + LIGADO_A + ")\"(.+)\"$", Pattern.MULTILINE),
            Pattern.compile("^ SSID: ([^<\"].*)$", Pattern.MULTILINE));

    private static final String APERTAR = "input keyevent ";
    /**
     * As teclas do controle, pelo número que o Android dá a cada uma, que é o mesmo pela depuração e pelo controle da Google TV. A de ligar
     * também desliga.
     */
    protected static final Map<Tecla, Integer> TECLAS = Map.ofEntries(entry(Tecla.TOCAR, 126), entry(Tecla.PAUSAR, 127), entry(Tecla.TROCAR, 85), entry(Tecla.VOLTAR, 89),
            entry(Tecla.ADIANTAR, 90), entry(Tecla.CIMA, 19), entry(Tecla.BAIXO, 20), entry(Tecla.ESQUERDA, 21), entry(Tecla.DIREITA, 22), entry(Tecla.OK, 23), entry(Tecla.SAIR, 4),
            entry(Tecla.INICIO, 3), entry(Tecla.MAIS, 24), entry(Tecla.MENOS, 25), entry(Tecla.MUDO, 164), entry(Tecla.LIGAR, 26));
    /** Quantas vezes se confere se ela atendeu a uma tecla, antes de tentar a que troca uma coisa pela outra. */
    protected static final int CONFERIDAS = 3;

    private static final String MARQUE = "Ela está perguntando se permite a depuração. Com o controle dela, marque primeiro a caixinha Sempre permitir e só depois escolha OK ou Permitir.";
    private static final String FALTOU_MARCAR = "Ela aceitou só por esta vez, e está perguntando de novo. Desta vez, marque a caixinha Sempre permitir antes de aceitar.";
    /** Quantas vezes a pergunta aparece na TV, para quem escolhe OK sem marcar a caixinha, e quanto tempo a marca leva para valer. */
    private static final int PERGUNTAS = 3;
    private static final int ESPERA_DA_MARCA = 700;

    protected Android(Rede rede, Identidade identidade, JSONObject ficha) {
        super(rede, identidade, ficha);
    }

    /** Entra pela depuração dela. Sem o `perguntou`, nada aparece na tela da que não conhece este celular (Adb.java). */
    protected final Adb entrar(Runnable perguntou) throws IOException {
        return Adb.comecar(ligacaoAberta(PORTA), identidade, perguntou);
    }

    /**
     * Faz ela perguntar, na tela, se aceita este celular, de novo enquanto a pessoa aceitar sem marcar que é para sempre. Devolve false se
     * não for.
     */
    protected final boolean serAceito(Pessoa pessoa) throws IOException, InterruptedException {
        for (int vez = 0; vez < PERGUNTAS; vez++) {
            String dizeres = vez == 0 ? MARQUE : FALTOU_MARCAR;
            try (Adb adb = entrar(() -> pessoa.olharParaATv(dizeres))) {
                if (adb == null) return false;
            }
            if (lembra()) return true;
        }
        return false;
    }

    /** Se ela reconhece o celular sem perguntar outra vez, o que só faz quando a pessoa marcou a caixinha. */
    private boolean lembra() throws IOException, InterruptedException {
        for (int vez = 0; vez < 3; vez++) {
            try {
                entrar(null).close();
                return true;
            } catch (NaoConhece e) {
                Thread.sleep(ESPERA_DA_MARCA);
            }
        }
        return false;
    }

    /**
     * O que ela mostra agora e, no aplicativo que não conta o título, o que o servidor pediu para ler nele. Há pedido que vale também no
     * que conta.
     */
    protected static Map<String, Object> mostrar(Adb adb, JSONObject leituras) throws IOException, JSONException {
        Map<String, Object> vista = contar(adb.rodar(O_QUE_MOSTRA));
        String app = (String) vista.get("app");
        JSONArray pedidas = leituras.optJSONArray(app);
        if (pedidas == null || !Boolean.TRUE.equals(vista.get("ligada"))) return vista;
        if (!vista.containsKey("titulo") || AFundo.sempre(pedidas)) vista.put("aFundo", AFundo.ler(adb, app, pedidas));
        return vista;
    }

    /**
     * Pergunta em qual Wi-Fi ela está. A que não soube responder, ou escondeu o nome, é vasculhada; a que não está em nenhum, como a que
     * fica no cabo, não. Sem achar o nome, o que ela escreveu em cada lugar conta ao servidor onde ele está escondido.
     */
    protected final void aprenderWifi(Adb adb, Map<String, Object> vista) {
        aprenderWifi(() -> {
            String disse = adb.rodar(COMO_ESTA_O_WIFI);
            String nome = nomeDoWifi(disse);
            if (nome.isEmpty() && (disse.trim().isEmpty() || disse.contains(LIGADO_A))) nome = nomeDoWifi(disse += adb.rodar(EM_QUE_REDE));
            if (nome.isEmpty()) vista.put("rede", disse.trim());
            return nome;
        });
    }

    /** O nome do Wi-Fi no que ela escreveu, do primeiro lugar em que não o escondeu, ou vazio. */
    private static String nomeDoWifi(String disse) {
        for (Pattern como : NOME_DO_WIFI) {
            for (Matcher nome = como.matcher(disse); nome.find();) if (!escondido(nome.group(1))) return nome.group(1);
        }
        return "";
    }

    /**
     * Aperta a tecla do controle tantas vezes. Com o tocar e o pausar, o aplicativo que só atende à tecla que troca um pelo outro continua
     * como estava, e ela vai em seguida. No que não diz se toca, a que troca poderia desfazer o pedido, e não vai.
     */
    protected static void teclar(Adb adb, Tecla tecla, int vezes) throws IOException, JSONException {
        apertar(adb, Collections.nCopies(vezes, tecla));
        for (int vez = 0; vez < CONFERIDAS; vez++) {
            esperar(ATENDER);
            if (!tecla.daPausa()) return;
            Object tocando = contar(adb.rodar(O_QUE_MOSTRA)).get("tocando");
            if (tocando == null || tocando.equals(tecla == Tecla.TOCAR)) return;
        }
        apertar(adb, List.of(Tecla.TROCAR));
    }

    /** Aperta estas teclas, uma depois da outra, num comando só: nos Android antigos, cada comando destes demora a começar. */
    protected static void apertar(Adb adb, List<Tecla> teclas) throws IOException {
        adb.rodar(APERTAR + teclas.stream().map(tecla -> String.valueOf(TECLAS.get(tecla))).collect(Collectors.joining(" ")));
    }

    /** "Awake", acordada; "Dreaming", na tela de descanso; "Asleep" e "Dozing", dormindo. Vazio é não ter dito. */
    protected static String forca(String disse) {
        Matcher forca = FORCA.matcher(disse);
        return forca.find() ? forca.group(1) : "";
    }

    /**
     * O que ela mostra, tirado das cinco partes da resposta: a força, a frente, as sessões de mídia, há quanto tempo está ligada na tomada
     * e se o HDMI-CEC dela está ligado, "1" ou "0": é com ele que a TV em que um Fire TV Stick está encaixado se apaga junto.
     */
    private static Map<String, Object> contar(String resposta) throws IOException, JSONException {
        String[] partes = resposta.split("(?m)^#$\n?", -1);
        if (partes.length < 5) throw new IOException("a TV não respondeu tudo");
        Map<String, Object> vista = new LinkedHashMap<>();
        String como = forca(partes[0]);
        Matcher frente = NA_FRENTE.matcher(partes[1]);
        String app = frente.find() ? frente.group(2) : "";
        String sessao = sessaoDe(app, partes[2]);
        vista.put("ligada", !DORMINDO.contains(como));
        vista.put("app", app);
        vista.put("cru", new JSONObject().put("forca", como).put("frente", partes[1].trim()).put("sessao", sessao).put("cec", partes[4].trim()).toString());
        if (sessao == null) return vista;
        Matcher estado = COMO_ESTA.matcher(sessao);
        if (estado.find()) {
            int qual = Integer.parseInt(estado.group(1));
            boolean anda = TOCANDO.contains(qual);
            if (anda || qual == PAUSADA) vista.put("tocando", anda);
            long posicao = Long.parseLong(estado.group(2));
            // O ponto é o de quando o aplicativo falou dele pela última vez, e dali em diante anda sozinho.
            if (anda) posicao += (long) ((ligadaHa(partes[3]) - Long.parseLong(estado.group(4))) * Double.parseDouble(estado.group(3)));
            if (Long.parseLong(estado.group(2)) >= 0) vista.put("posicao", Math.max(0, posicao));
        }
        Matcher toca = O_QUE_TOCA.matcher(sessao);
        if (toca.find()) contarOTitulo(toca.group(1), vista);
        return vista;
    }

    /** O pedaço da resposta com a sessão deste aplicativo, ou null se ele não tem nenhuma. Das que tem, vale a primeira, a mais recente. */
    private static String sessaoDe(String app, String sessoes) {
        int comeco = sessoes.indexOf("Sessions Stack");
        if (app.isEmpty() || comeco < 0) return null;
        Matcher dono = DE_QUEM.matcher(sessoes);
        for (boolean ha = dono.find(comeco); ha; ha = dono.find()) {
            if (!dono.group(1).equals(app)) continue;
            int doComeco = dono.start();
            return sessoes.substring(doComeco, dono.find() ? dono.start() : sessoes.length());
        }
        return null;
    }

    /** "Título, subtítulo, descrição", com null no que não há. O título pode ter vírgula, e por isso a separação é pelo fim. */
    private static void contarOTitulo(String dizeres, Map<String, Object> vista) {
        int descricao = dizeres.lastIndexOf(", ");
        int subtitulo = descricao < 0 ? -1 : dizeres.lastIndexOf(", ", descricao - 1);
        if (subtitulo < 0) return;
        String titulo = dizeres.substring(0, subtitulo);
        String mais = dizeres.substring(subtitulo + 2, descricao);
        if (!titulo.equals("null")) vista.put("titulo", titulo);
        if (!mais.equals("null")) vista.put("mais", mais);
    }

    private static long ligadaHa(String uptime) {
        return (long) (Double.parseDouble(uptime.trim().split(" ")[0]) * 1000);
    }
}
