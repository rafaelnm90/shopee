package quero.ver.ajudante;

import android.content.Context;
import android.os.SystemClock;
import android.util.Log;
import java.io.IOException;
import java.security.GeneralSecurityException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Identidade;
import quero.ver.ajudante.tv.Procura;
import quero.ver.ajudante.tv.Tecla;
import quero.ver.ajudante.tv.Tv;

/**
 * Uma olhada nas TVs da pessoa: pergunta a todas ao mesmo tempo, conta ao servidor, que sabe qual delas vale, e mostra o que ele
 * mandar. Uma olhada de cada vez, porque o serviço e a hora marcada podem querer olhar juntos.
 */
final class Vigia {
    static final String REGISTRO = "QueroVer";
    private static final long UM_MINUTO = 60_000;
    /** De quanto em quanto tempo ele procura as TVs que sumiram do endereço delas: enquanto a pessoa vê algo e no resto do dia. */
    private static final long PROCURAR_VENDO = 10 * UM_MINUTO;
    private static final long PROCURAR_SOZINHO = 6 * 60 * UM_MINUTO;
    /** E de quanto em quanto tenta, do mesmo Wi-Fi, as que parecem estar em outro. */
    private static final long TENTAR_AS_DE_LONGE = 2 * UM_MINUTO;
    /** Com uma TV que pode estar nesta casa, a hora marcada volta logo, em segundos: ligada, o controle dela não demora a aparecer. */
    private static final int PERTO = 5 * 60;
    private static final int MAIS_OLHADAS = 500;
    /** Os erros que o servidor conhece pelo nome (SEM_TV, no servidor/ajudante.js). */
    private static final String SEM_WIFI = "sem-wifi";
    private static final String OUTRO_WIFI = "outro-wifi";
    private static final String NAO_CONHECE = "nao-conhece";
    /** Quem lê a foto é uma IA, e a espera do servidor por ela é de 25 segundos. */
    private static final int ESPERA_DA_LEITURA = 35_000;

    /** As olhadas que ficaram sem internet para chegar ao servidor. */
    private static final List<JSONObject> porMandar = new ArrayList<>();
    /** O tocar e o pausar que a pessoa apertou numa TV pelo ajudante, {tv, acao, em}, e o servidor ainda não sabe. */
    private static final List<JSONObject> teclas = new CopyOnWriteArrayList<>();
    /** As TVs que não dizem se tocam e que a pessoa pausou por aqui, pelo nome. */
    private static final Set<String> pausadas = ConcurrentHashMap.newKeySet();
    /** Quantos toques de cada tecla de cada TV ainda não foram a ela. */
    private static final Map<String, Integer> porApertar = new ConcurrentHashMap<>();
    /** As TVs de que ele está tirando uma foto porque o servidor pediu, pela chave delas: uma de cada vez. */
    private static final Set<String> fotografando = ConcurrentHashMap.newKeySet();
    /** Quando ele tentou as TVs que parecem estar em outro Wi-Fi e o endereço que o celular tinha. */
    private static volatile long tentouEm;
    private static volatile String tentouDe = "";

    private Vigia() {}

    /**
     * Olha as TVs que a pessoa quer que ele olhe e devolve a resposta do servidor, ou null se ela não chegou. Sem nenhuma, só conta
     * isso a ele. `sozinho` é a hora marcada, sem ninguém ter avisado que ia ver nada: com todas desligadas ou longe, não há o que
     * contar. A resposta leva também a hora em que ele `olhou`, a do SystemClock.elapsedRealtime.
     */
    static synchronized JSONObject olhar(Context contexto, boolean sozinho) {
        Guardado guardado = new Guardado(contexto);
        List<JSONObject> tvs = guardado.asQueOlha();
        if (!guardado.ligado()) return null;
        try {
            long olhou = SystemClock.elapsedRealtime();
            Long sessao = guardado.sessao();
            List<JSONObject> rodada = asTvs(contexto, guardado, tvs, sozinho);
            if (sozinho && rodada.stream().noneMatch(Vigia::ligada)) return rodada.stream().anyMatch(Vigia::podeSerDaqui) ? new JSONObject().put("dormir", PERTO) : null;
            porMandar.addAll(rodada);
            while (porMandar.size() > MAIS_OLHADAS) porMandar.remove(0);
            List<JSONObject> apertadas = List.copyOf(teclas);
            JSONObject corpo = new JSONObject()
                    .put("versao", guardado.versao())
                    .put("celular", guardado.celular())
                    .put("sessao", sessao == null ? JSONObject.NULL : sessao)
                    .put("parado", guardado.parado())
                    .put("tvs", quais(tvs))
                    .put("teclas", new JSONArray(apertadas))
                    .put("noAlto", Olheiro.oDoAlto())
                    .put("olhadas", new JSONArray(porMandar));
            JSONObject resposta = Casa.pedir(guardado.casa(), guardado.passe(), "olhou", corpo).put("olhou", olhou);
            porMandar.clear();
            teclas.removeAll(apertadas);
            if (resposta.has("aFundo")) guardado.guardarLeituras(resposta.getJSONObject("aFundo"));
            // Acabou o que ele acompanhava: dali em diante, só o que a TV contar sozinha. O toque dado enquanto ele olhava ainda vale.
            if (!Despertar.acompanha(resposta) && Objects.equals(sessao, guardado.sessao())) guardado.guardarSessao(null);
            Avisos.mostrar(contexto, resposta.optJSONArray("avisos"));
            esquecerAsPausas(tvs, resposta.getJSONArray("cartoes"));
            Olheiro.chegou(resposta);
            JSONObject paraAbrir = resposta.optJSONObject("abrirNaTv");
            if (paraAbrir != null && paraAbrir.optInt("tv") < tvs.size()) abrir(contexto, guardado, tvs.get(paraAbrir.optInt("tv")), paraAbrir);
            JSONObject paraDesligar = resposta.optJSONObject("desligarTv");
            if (paraDesligar != null && paraDesligar.optInt("tv") < tvs.size()) desligar(contexto, guardado, tvs.get(paraDesligar.optInt("tv")));
            JSONObject paraVer = resposta.optJSONObject("fotografar");
            // Da hora marcada, sem o serviço de pé, o Android poderia parar tudo no meio da foto: ela vem na olhada seguinte.
            if (paraVer != null && !sozinho && paraVer.optInt("tv") < tvs.size()) fotografar(contexto, tvs.get(paraVer.optInt("tv")), paraVer.optInt("daqui"));
            return resposta;
        } catch (Casa.Recusou e) {
            Log.w(REGISTRO, e.getMessage());
            // O pedido que o servidor não entende não vale a pena repetir; o que chegou na hora errada, sim.
            if (e.porque < 500 && e.porque != 429) {
                porMandar.clear();
                teclas.clear();
            }
            if (e.porque == 401) {
                guardado.desligar();
                Avisos.desligado(contexto);
            }
        } catch (IOException | GeneralSecurityException | JSONException e) {
            Log.w(REGISTRO, "sem servidor: " + e);
        }
        // O que ficou para a próxima vez pode ser muito: das leituras, compridas, só a mais nova interessa.
        for (JSONObject vista : porMandar) vista.remove("aFundo");
        return null;
    }

    /**
     * O servidor quer ver a tela desta TV, que não conta o que passa nela: fotografa-a daqui a uns segundos, sem ninguém tocar em nada.
     * O que ele descobrir na foto muda o que se acompanha, e vale olhar de novo na hora.
     */
    private static void fotografar(Context contexto, JSONObject tv, int daqui) {
        if (!fotografando.add(Guardado.chave(tv))) return;
        new Thread(() -> {
            try {
                Thread.sleep(daqui * 1000L);
                // Enquanto isso, a pessoa pode ter desligado a chave dela, tirado a TV ou desligado o ajudante.
                Guardado guardado = new Guardado(contexto);
                JSONObject agora = guardado.ligado() ? guardado.guardada(tv) : null;
                if (agora == null || !Guardado.olha(agora)) return;
                JSONObject resposta = lerNaTela(contexto, tv, 1, true);
                Avisos.mostrar(contexto, resposta.optJSONArray("avisos"));
                if (resposta.optBoolean("olhar")) Olheiro.acordar(contexto);
            } catch (IOException | GeneralSecurityException | JSONException e) {
                Log.w(REGISTRO, "a foto não foi lida: " + e);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } finally {
                fotografando.remove(Guardado.chave(tv));
            }
        }, "foto").start();
    }

    /**
     * Fotografa a tela de uma TV e devolve o que o servidor leu nela (servidor/foto.js). Vai junto o que ela conta na mesma hora, que é
     * como ele sabe em que streaming ela está. A `quantas` está é a conta das fotos desde o toque da pessoa, e a `sozinha` é a que ela
     * não pediu.
     */
    static JSONObject lerNaTela(Context contexto, JSONObject tv, int quantas, boolean sozinha) throws IOException, GeneralSecurityException, JSONException {
        Guardado guardado = new Guardado(contexto);
        JSONObject olhada = asTvs(contexto, guardado, List.of(tv), false).get(0);
        JSONObject corpo = new JSONObject().put("vez", quantas).put("sozinha", sozinha).put("olhada", olhada);
        Wifi wifi = Wifi.agora(contexto);
        if (wifi != null && ligada(olhada)) {
            try {
                String foto = Foto.paraLer(Tv.de(tv, wifi, guardado.identidade()).foto());
                if (foto == null) corpo.put("preta", true);
                else corpo.put("foto", foto);
            } catch (IOException e) {
                Log.w(REGISTRO, "sem foto da TV: " + e);
                corpo.put("erro", String.valueOf(e.getMessage()));
            }
        }
        return Casa.pedir(guardado.casa(), guardado.passe(), "foto", corpo, ESPERA_DA_LEITURA);
    }

    /**
     * As TVs, como o servidor as recebe: o nome na rede, por que ele as reconhece, o que a pessoa lhes deu, o do Wi-Fi delas, se é para
     * perguntar antes de marcar o que passa nelas e, das que o contam, os aplicativos que têm, {código: nome}, para ele saber qual abrir.
     */
    private static JSONArray quais(List<JSONObject> tvs) throws JSONException {
        JSONArray quais = new JSONArray();
        for (JSONObject tv : tvs) {
            JSONObject esta = new JSONObject().put("tv", tv.optString("nome")).put("tipo", tv.optString("tipo")).put("apelido", tv.optString("apelido"));
            quais.put(esta.put("wifi", Guardado.wifi(tv)).put("perguntar", tv.optBoolean("perguntar")).put("aplicativos", tv.optJSONObject("aplicativos")));
        }
        return quais;
    }

    private static boolean ligada(JSONObject vista) {
        return !vista.has("erro") && vista.optBoolean("ligada", true);
    }

    /** Se ela pode estar nesta casa. A que não responde, quase sempre, está só desligada: muitas saem da rede junto. */
    private static boolean podeSerDaqui(JSONObject vista) {
        return !List.of(SEM_WIFI, OUTRO_WIFI, NAO_CONHECE).contains(vista.optString("erro"));
    }

    /** O que cada TV mostra agora, todas com a mesma hora: é por ela que o servidor sabe que são da mesma rodada. */
    private static List<JSONObject> asTvs(Context contexto, Guardado guardado, List<JSONObject> tvs, boolean sozinho) throws GeneralSecurityException, IOException, JSONException {
        if (tvs.isEmpty()) return List.of();
        long em = System.currentTimeMillis();
        Identidade identidade = guardado.identidade();
        Wifi wifi = Wifi.agora(contexto);
        List<JSONObject> rodada = aCadaUma(tvs, em, tv -> daTv(guardado, tv, wifi, identidade, false));
        if (!sozinho && wifi != null && rodada.stream().allMatch(vista -> vista.has("erro"))) tentarAsDeLonge(guardado, tvs, rodada, wifi, identidade);
        boolean alguma = rodada.stream().anyMatch(Vigia::ligada);
        if (wifi != null && rodada.stream().anyMatch(vista -> podeTerMudado(vista.optString("erro"), alguma))) procurarAsMesmas(guardado, wifi, identidade, sozinho, alguma);
        return rodada;
    }

    private interface Pergunta {
        Map<String, Object> a(JSONObject tv) throws IOException, JSONException, InterruptedException;
    }

    /** Pergunta a todas ao mesmo tempo: a que não está em casa demora a não responder, e, uma de cada vez, ela atrasaria as outras. */
    private static List<JSONObject> aCadaUma(List<JSONObject> tvs, long em, Pergunta pergunta) throws JSONException {
        List<JSONObject> rodada = new ArrayList<>();
        ExecutorService turma = Executors.newFixedThreadPool(tvs.size());
        try {
            List<Future<Map<String, Object>>> respostas = new ArrayList<>();
            for (JSONObject tv : tvs) respostas.add(turma.submit(() -> pergunta.a(tv)));
            for (int i = 0; i < tvs.size(); i++) rodada.add(new JSONObject(comErro(respostas.get(i))).put("em", em).put("tv", tvs.get(i).optString("nome")).put("tipo", tvs.get(i).optString("tipo")));
        } finally {
            turma.shutdown();
        }
        return rodada;
    }

    /**
     * Uma casa pode ter mais de um Wi-Fi, e o celular, de um deles, chegar à TV que está no outro. Quando nenhuma respondeu, vale tentar as
     * que parecem estar em outra rede: a que atender e for mesmo ela entra na `rodada`, e dali em diante ele sabe que deste também a vê.
     */
    private static void tentarAsDeLonge(Guardado guardado, List<JSONObject> tvs, List<JSONObject> rodada, Wifi wifi, Identidade identidade) throws JSONException {
        List<JSONObject> deLonge = new ArrayList<>();
        for (int i = 0; i < tvs.size(); i++) if (rodada.get(i).optString("erro").equals(OUTRO_WIFI)) deLonge.add(tvs.get(i));
        long agora = System.currentTimeMillis();
        if (deLonge.isEmpty() || (wifi.endereco.equals(tentouDe) && agora - tentouEm < TENTAR_AS_DE_LONGE)) return;
        tentouDe = wifi.endereco;
        tentouEm = agora;
        List<JSONObject> tentadas = aCadaUma(deLonge, rodada.get(0).getLong("em"), tv -> {
            if (!new Procura(wifi, identidade).atende(tv)) throw new IOException("daqui, ninguém atende por ela");
            return daTv(guardado, tv, wifi, identidade, true);
        });
        for (JSONObject vista : tentadas) if (!vista.has("erro")) rodada.replaceAll(antes -> antes.optString("tv").equals(vista.optString("tv")) ? vista : antes);
    }

    /** O que uma TV mostra agora. Lança o erro de quem não a achou. A `deLonge` parece estar em outro Wi-Fi, e se tenta mesmo assim. */
    private static Map<String, Object> daTv(Guardado guardado, JSONObject ficha, Wifi wifi, Identidade identidade, boolean deLonge) throws IOException, JSONException {
        if (wifi == null) return Map.of("erro", SEM_WIFI);
        // Em outra casa, o endereço pode ser o de outro aparelho qualquer: nem se pergunta.
        if (!deLonge && !wifi.podeTer(ficha)) return Map.of("erro", OUTRO_WIFI);
        String antes = ficha.toString();
        Map<String, Object> vista = Tv.de(ficha, wifi, identidade).olhar(guardado.leituras());
        if (deLonge) ficha.put("deOnde", wifi.endereco);
        // Da que não conta em qual Wi-Fi está, vale o do celular, que é o que a pessoa conhece pelo nome.
        String nome = ficha.optString("wifi").isEmpty() ? wifi.nome() : "";
        if (!nome.isEmpty()) ficha.put("wifiDoCelular", nome);
        if (!ficha.toString().equals(antes)) guardado.aprender(ficha);
        return vista;
    }

    /** A resposta de uma TV ou o erro dela. O que uma responder de torto não pode derrubar o ajudante. */
    private static Map<String, Object> comErro(Future<Map<String, Object>> resposta) {
        try {
            return resposta.get();
        } catch (ExecutionException e) {
            Log.w(REGISTRO, "sem TV: " + e.getCause());
            return Map.of("erro", e.getCause() instanceof Tv.NaoConhece ? NAO_CONHECE : String.valueOf(e.getCause()));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return Map.of("erro", e.toString());
        }
    }

    /**
     * Abre o título na TV e conta ao servidor o que ela respondeu ou por que não deu, com o `volta` que ele tenha posto no `pedido`. Se
     * ela não quiser, a pessoa o abre com o controle: a olhada que trouxe o pedido vale do mesmo jeito.
     */
    private static void abrir(Context contexto, Guardado guardado, JSONObject tv, JSONObject pedido) {
        String disse = null;
        try {
            Wifi wifi = Wifi.agora(contexto);
            if (wifi != null) disse = Tv.de(tv, wifi, guardado.identidade()).abrir(pedido);
        } catch (IOException | GeneralSecurityException e) {
            disse = e.toString();
        }
        if (disse == null) return;
        Log.i(REGISTRO, "ao abrir, a TV disse: " + disse);
        try {
            Casa.pedir(guardado.casa(), guardado.passe(), "abriu", new JSONObject().put("link", pedido.optString("link")).put("disse", disse).put("volta", pedido.opt("volta")));
        } catch (IOException | JSONException e) {
            Log.w(REGISTRO, "não contei o que ela disse: " + e);
        }
    }

    /**
     * Chegou a hora do timer: desliga a TV e conta ao servidor o que ela disse ou, no `erro`, por que não deu. Se ela se apagou mesmo, quem
     * vê é a olhada seguinte.
     */
    private static void desligar(Context contexto, Guardado guardado, JSONObject tv) throws JSONException {
        JSONObject como = new JSONObject().put("tv", tv.optString("nome"));
        try {
            Wifi wifi = Wifi.agora(contexto);
            if (wifi == null) throw new IOException("sem Wi-Fi");
            como.put("disse", Tv.de(tv, wifi, guardado.identidade()).desligar());
        } catch (IOException | GeneralSecurityException e) {
            como.put("erro", e.toString());
        }
        Log.i(REGISTRO, "ao desligar a TV: " + como);
        try {
            Casa.pedir(guardado.casa(), guardado.passe(), "desligou", como);
        } catch (IOException e) {
            Log.w(REGISTRO, "não contei como foi: " + e);
        }
    }

    /**
     * O toque da pessoa numa tecla desta TV, pelo nome dela na rede. Os que chegam enquanto um vai à TV, como os de quem avança um bom
     * pedaço, vão juntos em seguida. Devolve se foi este que falou com ela: o que já foi com os outros não tem mais o que fazer.
     */
    static boolean apertar(Context contexto, String nome, Tecla tecla) {
        String qual = nome + " " + tecla;
        porApertar.merge(qual, 1, Integer::sum);
        synchronized (porApertar) {
            Integer vezes = porApertar.remove(qual);
            if (vezes == null) return false;
            if (!mandar(contexto, nome, tecla, tecla.anda() ? vezes : 1)) Avisos.deRelance(contexto, "A TV não atendeu. Use o controle dela.");
            return true;
        }
    }

    /** Se a TV que não diz se toca está em pausa por uma tecla daqui. */
    static boolean pausou(String nome) {
        return pausadas.contains(nome);
    }

    /** Da TV que voltou a dizer se toca, ou que já não está em nada, não há mais o que lembrar. Os `cartoes` estão na ordem delas. */
    private static void esquecerAsPausas(List<JSONObject> tvs, JSONArray cartoes) {
        for (int i = 0; i < tvs.size(); i++) {
            JSONObject cartao = cartoes.optJSONObject(i);
            if (cartao == null || !cartao.optString("controle").contains(Tecla.TROCAR.nome())) pausadas.remove(tvs.get(i).optString("nome"));
        }
    }

    /**
     * A tecla vai do celular à TV, sem passar pelo servidor. Do tocar e do pausar ele fica sabendo com a olhada seguinte, porque há TV que
     * não conta como ficou. Devolve false se ela não atendeu.
     */
    private static boolean mandar(Context contexto, String nome, Tecla tecla, int vezes) {
        Guardado guardado = new Guardado(contexto);
        Wifi wifi = Wifi.agora(contexto);
        try {
            for (JSONObject tv : guardado.asQueOlha()) {
                if (wifi == null || !tv.optString("nome").equals(nome)) continue;
                Tv.de(tv, wifi, guardado.identidade()).apertar(tecla, vezes);
                apertou(nome, tecla);
                return true;
            }
        } catch (IOException | GeneralSecurityException e) {
            Log.w(REGISTRO, "a TV não atendeu à tecla: " + e);
        }
        return false;
    }

    /** Uma tecla que já foi à TV, pelo cartão, pelas notificações ou pelo controle inteiro. */
    static void apertou(String nome, Tecla tecla) {
        if (tecla == Tecla.TROCAR && !pausadas.remove(nome)) pausadas.add(nome);
        if (!tecla.daPausa()) return;
        try {
            teclas.add(new JSONObject().put("tv", nome).put("acao", tecla.nome()).put("em", System.currentTimeMillis()));
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Se a TV pode estar nesta casa com outro endereço: a que não respondeu no dela ou, sem nenhuma outra ligada, a que parece de outra rede, porque o roteador pode ser novo. */
    private static boolean podeTerMudado(String erro, boolean algumaLigada) {
        return !erro.isEmpty() && !erro.equals(NAO_CONHECE) && !(algumaLigada && erro.equals(OUTRO_WIFI));
    }

    /** O roteador pode ter dado outro endereço à TV: ela continua com o mesmo número, e a próxima olhada já vai ao lugar certo. */
    private static void procurarAsMesmas(Guardado guardado, Wifi wifi, Identidade identidade, boolean sozinho, boolean algumaLigada) {
        if (System.currentTimeMillis() - guardado.procurouEm() < (sozinho ? PROCURAR_SOZINHO : PROCURAR_VENDO)) return;
        guardado.procurou();
        try {
            // Sozinho, ele pode estar no Wi-Fi de outro lugar, e com uma TV ligada é provável que seja nela: só pergunta, sem bater na porta de ninguém.
            for (JSONObject achada : new Procura(wifi, identidade).procurar(sozinho || algumaLigada ? null : wifi.endereco)) {
                if (achada.optString("id").isEmpty()) continue;
                String endereco = achada.optString("endereco");
                for (JSONObject tv : guardado.tvs()) {
                    // Com outro endereço, ela pode ter mudado também de Wi-Fi: é hora de perguntar de novo.
                    if (Guardado.chave(tv).equals(Guardado.chave(achada)) && !tv.optString("endereco").equals(endereco)) guardado.aprender(tv.put("endereco", endereco).put("wifiEm", 0));
                }
            }
        } catch (JSONException e) {
            Log.w(REGISTRO, "sem procura: " + e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
