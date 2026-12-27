package quero.ver.ajudante.tv;

import java.io.IOException;
import java.net.ConnectException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * A Fire TV, da Amazon: um Android que só conta o que mostra a quem entra pela depuração, que vem desligada. Diz se está
 * ligada, o aplicativo da frente e, da sessão de mídia dele, se toca, o ponto e, nos que contam, o título; a duração, não. Nos
 * que não contam o título, o AFundo lê o que der. As que vêm com o sistema novo da Amazon, o Vega, não são Android, e não
 * respondem.
 *
 * As perguntas são as da biblioteca androidtv (https://pypi.org/project/androidtv/).
 */
final class FireTv extends Tv {
    static final int PORTA = 5555;

    private static final String QUEM_E = "getprop ro.serialno; settings get global device_name";
    /** Cada Android diz de um jeito quem está na frente, e a resposta vem com uma linha para cada um dos que esta versão tem. */
    private static final String O_QUE_MOSTRA = "dumpsys power | grep mWakefulness=; echo '#'; "
            + "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp|mInputMethodTarget|mInputMethodInputTarget|imeLayeringTarget|imeInputTarget'; echo '#'; "
            + "dumpsys media_session; echo '#'; cat /proc/uptime";

    private static final Pattern FORCA = Pattern.compile("mWakefulness=(\\w+)");
    /** "u0 pacote/tela": o usuário da TV, o aplicativo e a tela dele. */
    private static final Pattern NA_FRENTE = Pattern.compile("(mCurrentFocus|mFocusedApp|\\w*Target)\\b.*? u\\d+ ([\\w.]+)/");
    private static final Pattern DE_QUEM = Pattern.compile("^\\s*package=(\\S+)$", Pattern.MULTILINE);
    private static final Pattern COMO_ESTA = Pattern.compile("state=PlaybackState \\{state=(?:\\w+\\()?(\\d+)\\)?, position=(-?\\d+), .*?speed=(-?[\\d.]+), updated=(\\d+)");
    private static final Pattern O_QUE_TOCA = Pattern.compile("metadata: ?size=\\d+, description=(.*)");
    private static final int PAUSADA = 2;
    private static final int TOCANDO = 3;

    /**
     * O nome do Wi-Fi em todos os lugares em que o Android o escreve, um por linha: a Amazon o esconde em alguns. Das redes guardadas na
     * TV, só vale a de agora, que se acha pelo número dela.
     */
    private static final String EM_QUE_REDE = "w=$(dumpsys wifi | grep -E 'mWifiInfo SSID: |mNetworkInfo |ID: [0-9]+ SSID: '); n=$(echo \"$w\" | grep -m1 -oE 'Net ID: [0-9]+'); "
            + "(echo \"$w\" | grep -E 'mWifiInfo|mNetworkInfo'; [ \"$n\" ] && echo \"$w\" | grep -m1 \"${n#Net } SSID: \"; dumpsys netstats | grep -m1 'iface=wlan'; "
            + "dumpsys connectivity | grep -m1 'NetworkAgentInfo.*WIFI') 2>/dev/null | grep -oE '( SSID: | extra: |networkId=)(\"[^\"]*\"|[^\",][^,]*)'";
    /** O nome vem entre aspas. Sem elas, só vale o do primeiro lugar, que, na TV fora de um Wi-Fi, é um aviso entre < e >. */
    private static final List<Pattern> NOME_DO_WIFI = List.of(Pattern.compile("[:=] ?\"(.+)\"$", Pattern.MULTILINE), Pattern.compile("^ SSID: ([^<\"].*)$", Pattern.MULTILINE));

    /** As telas de aplicativo que abrem um endereço, "pacote/tela", cada uma numa linha, no meio de outras. */
    private static final String QUEM_ABRE = "cmd package query-activities --brief -a android.intent.action.VIEW -d '%s'";
    private static final Pattern TELA = Pattern.compile("^ *([\\w.]+/[\\w.$]+)$", Pattern.MULTILINE);
    /** Este não é de streaming nenhum: quem o abre é navegador, que abre qualquer um. */
    private static final String DE_NINGUEM = "https://quero-ver.invalid/";
    private static final String ABRIR = "am start -a android.intent.action.VIEW -d '%s' -n '%s'";
    private static final String QUE_FORCA = "dumpsys power | grep mWakefulness=";
    private static final List<String> DORMINDO = List.of("Asleep", "Dozing");
    private static final String ACORDAR = "input keyevent KEYCODE_WAKEUP";
    /** Esta também desliga: só vai à que não atendeu à de acordar. */
    private static final String LIGAR = "input keyevent KEYCODE_POWER";
    /** É com esta que o Fire TV Stick acende a TV em que está encaixado e a passa para ele. */
    private static final String INICIO = "input keyevent KEYCODE_HOME";
    /** Quanto a TV leva para atender a uma tecla. */
    private static final int ATENDER = 1000;
    /** Os endereços que um aplicativo diz que abre. */
    private static final String O_QUE_ABRE = "dumpsys package -f %s | grep -E '^ +(Scheme|Authority|Path): '";

    private static final String MARQUE = "Ela está perguntando se permite a depuração. Com o controle dela, marque primeiro a caixinha Sempre permitir e só depois escolha OK ou Permitir.";
    private static final String FALTOU_MARCAR = "Ela aceitou só por esta vez, e está perguntando de novo. Desta vez, marque a caixinha Sempre permitir antes de aceitar.";
    /** Quantas vezes a pergunta aparece na TV, para quem escolhe OK sem marcar a caixinha, e quanto tempo a marca leva para valer. */
    private static final int PERGUNTAS = 3;
    private static final int ESPERA_DA_MARCA = 700;

    FireTv(Rede rede, Identidade identidade, JSONObject ficha) {
        super(rede, identidade, ficha);
    }

    /** O nome e o número dela, que ela só diz a quem já conhece: das outras, o número fica para quando a pessoa a ligar. */
    static String[] nomeEId(Rede rede, Identidade identidade, String endereco) throws IOException, JSONException {
        FireTv tv = new FireTv(rede, identidade, new JSONObject().put("endereco", endereco));
        try {
            return tv.quemE(null);
        } catch (NaoConhece | ConnectException e) {
            return new String[] {"Fire TV", ""};
        }
    }

    /** Null é a pessoa que não aceitou o celular. */
    private String[] quemE(Runnable perguntou) throws IOException {
        try (Adb adb = Adb.comecar(ligacaoAberta(PORTA), identidade, perguntou)) {
            if (adb == null) return null;
            String[] linhas = (adb.rodar(QUEM_E) + "\n\n").split("\n", -1);
            String nome = linhas[1].trim();
            return new String[] {nome.isEmpty() || nome.equals("null") ? "Fire TV" : nome, linhas[0].trim()};
        }
    }

    /** Se ela reconhece o celular sem perguntar outra vez, o que só faz quando a pessoa marcou a caixinha. */
    private boolean lembra() throws IOException, InterruptedException {
        for (int vez = 0; vez < 3; vez++) {
            try {
                Adb.comecar(ligacaoAberta(PORTA), identidade, null).close();
                return true;
            } catch (NaoConhece e) {
                Thread.sleep(ESPERA_DA_MARCA);
            }
        }
        return false;
    }

    @Override public boolean ligar(Pessoa pessoa) throws IOException, InterruptedException {
        try {
            String[] nomeEId = quemE(() -> pessoa.olharParaATv(MARQUE));
            for (int perguntas = 1; nomeEId != null && !lembra(); perguntas++) {
                nomeEId = perguntas < PERGUNTAS ? quemE(() -> pessoa.olharParaATv(FALTOU_MARCAR)) : null;
            }
            if (nomeEId == null) return false;
            ficha.put("nome", nomeEId[0]).put("id", nomeEId[1]);
            return true;
        } catch (ConnectException e) {
            throw new FaltaPreparar("Com o controle do Fire TV:\n"
                    + "1. Abra Configurações e entre em Meu Fire TV. Nas TVs que já vêm com ele, é Dispositivo e software.\n"
                    + "2. Entre em Sobre e aperte 7 vezes o botão do meio em cima do nome dele, o primeiro da lista.\n"
                    + "3. Volte uma tela, entre em Opções para desenvolvimento e ligue a Depuração ADB.\n"
                    + "Se em Sobre está escrito Vega OS, essa opção não existe, e não consigo ver o que passa nela.");
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    @Override public Map<String, Object> olhar() throws IOException {
        return olhar(new JSONObject());
    }

    @Override public Map<String, Object> olhar(JSONObject leituras) throws IOException {
        try (Adb adb = Adb.comecar(ligacaoAberta(PORTA), identidade, null)) {
            Map<String, Object> vista = contar(adb.rodar(O_QUE_MOSTRA));
            String app = (String) vista.get("app");
            if (leituras.has(app) && Boolean.TRUE.equals(vista.get("ligada")) && !vista.containsKey("titulo")) vista.put("aFundo", AFundo.ler(adb, app, leituras.getJSONArray(app)));
            aprenderWifi(() -> {
                String disse = adb.rodar(EM_QUE_REDE);
                String nome = nomeDoWifi(disse);
                // O que ela escreveu em cada lugar conta ao servidor onde o nome está escondido.
                if (nome.isEmpty()) vista.put("rede", disse.trim());
                return nome;
            });
            return vista;
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    /** O nome do Wi-Fi no que ela escreveu, do primeiro lugar em que não o escondeu, ou vazio. */
    private static String nomeDoWifi(String disse) {
        for (Pattern como : NOME_DO_WIFI) {
            for (Matcher nome = como.matcher(disse); nome.find();) if (!escondido(nome.group(1))) return nome.group(1);
        }
        return "";
    }

    /**
     * Quem abre é o aplicativo do streaming. Sem nenhum que abra este endereço, ela não faz nada, e a resposta diz quais os
     * `aplicativos` dele abrem: é assim que o servidor aprende o que mandar da próxima vez.
     */
    @Override public String abrir(JSONObject pedido) throws IOException {
        // Entre aspas simples, nada do que está no endereço vira comando.
        String endereco = pedido.optString("link").replace("'", "%27");
        JSONArray aplicativos = pedido.optJSONArray("aplicativos");
        try (Adb adb = Adb.comecar(ligacaoAberta(PORTA), identidade, null)) {
            if (!acordar(adb, pedido.optBoolean("acordar"))) return CONTINUA_DESLIGADA;
            List<String> telas = quemAbre(adb, endereco);
            telas.removeAll(quemAbre(adb, DE_NINGUEM));
            if (!telas.isEmpty()) return adb.rodar(String.format(ABRIR, endereco, telas.get(0)));
            StringBuilder resposta = new StringBuilder("nenhum aplicativo abre " + endereco + "\n");
            for (int i = 0; aplicativos != null && i < aplicativos.length(); i++) {
                String app = aplicativos.optString(i);
                if (app.matches("[\\w.]+")) resposta.append(app).append(":\n").append(adb.rodar(String.format(O_QUE_ABRE, app)));
            }
            return resposta.toString();
        }
    }

    /**
     * Tira a TV da tela de descanso, que fica por cima do que se abre, e, no toque da pessoa, também a liga. Devolve false se ela dorme e
     * vai continuar dormindo.
     */
    private static boolean acordar(Adb adb, boolean noToque) throws IOException {
        String como = forca(adb.rodar(QUE_FORCA));
        boolean dormia = DORMINDO.contains(como);
        if (dormia && !noToque) return false;
        if (!como.equals("Awake")) adb.rodar(ACORDAR);
        if (dormia && aindaDorme(adb)) {
            adb.rodar(LIGAR);
            if (aindaDorme(adb)) return false;
        }
        if (noToque) adb.rodar(INICIO);
        if (dormia) esperar(ACORDANDO);
        return true;
    }

    private static boolean aindaDorme(Adb adb) throws IOException {
        esperar(ATENDER);
        return DORMINDO.contains(forca(adb.rodar(QUE_FORCA)));
    }

    /** "Awake", acordada; "Dreaming", na tela de descanso; "Asleep" e "Dozing", dormindo. Vazio é não ter dito. */
    private static String forca(String disse) {
        Matcher forca = FORCA.matcher(disse);
        return forca.find() ? forca.group(1) : "";
    }

    private static List<String> quemAbre(Adb adb, String link) throws IOException {
        List<String> telas = new ArrayList<>();
        for (Matcher tela = TELA.matcher(adb.rodar(String.format(QUEM_ABRE, link))); tela.find();) telas.add(tela.group(1));
        return telas;
    }

    /** O que ela mostra, tirado das quatro partes da resposta: a força, a frente, as sessões de mídia e há quanto tempo está ligada na tomada. */
    static Map<String, Object> contar(String resposta) throws IOException, JSONException {
        String[] partes = resposta.split("(?m)^#$\n?", -1);
        if (partes.length < 4) throw new IOException("a TV não respondeu tudo");
        Map<String, Object> vista = new LinkedHashMap<>();
        String como = forca(partes[0]);
        Matcher frente = NA_FRENTE.matcher(partes[1]);
        String app = frente.find() ? frente.group(2) : "";
        String sessao = sessaoDe(app, partes[2]);
        vista.put("ligada", !DORMINDO.contains(como));
        vista.put("app", app);
        vista.put("cru", new JSONObject().put("forca", como).put("frente", partes[1].trim()).put("sessao", sessao).toString());
        if (sessao == null) return vista;
        Matcher estado = COMO_ESTA.matcher(sessao);
        if (estado.find()) {
            int qual = Integer.parseInt(estado.group(1));
            if (qual == TOCANDO || qual == PAUSADA) vista.put("tocando", qual == TOCANDO);
            long posicao = Long.parseLong(estado.group(2));
            // O ponto é o de quando o aplicativo falou dele pela última vez, e dali em diante anda sozinho.
            if (qual == TOCANDO) posicao += (long) ((ligadaHa(partes[3]) - Long.parseLong(estado.group(4))) * Double.parseDouble(estado.group(3)));
            if (Long.parseLong(estado.group(2)) >= 0 && posicao >= 0) vista.put("posicao", posicao);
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
