package quero.ver.ajudante;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.os.SystemClock;
import android.util.Log;
import java.io.IOException;
import org.json.JSONException;
import org.json.JSONObject;
import quero.ver.ajudante.tv.Tecla;

/**
 * O que acorda o ajudante fora da tela: a hora marcada, o celular que acabou de ligar, o toque num botão dos avisos e a versão nova
 * dele, na hora em que entra no lugar da antiga.
 */
public final class Despertar extends BroadcastReceiver {
    static final String BOTAO = "quero.ver.ajudante.BOTAO";
    static final String TECLA = "quero.ver.ajudante.TECLA";
    private static final String HORA = "quero.ver.ajudante.HORA";
    /** Como foi a troca pela versão nova, que vem junto, em VERSAO. */
    static final String TROCOU = "quero.ver.ajudante.TROCOU";
    static final String VERSAO = "quero.ver.ajudante.VERSAO";
    /** De quanto em quanto tempo ele dá uma olhada sozinho, em segundos, se o servidor não disser outra coisa. */
    static final int SOZINHO = 15 * 60;
    /** O celular que acabou de ligar ainda vai entrar no Wi-Fi. */
    private static final int DEPOIS_DE_LIGAR = 60;
    /** O atraso que já não é do Android: foi o celular que não o deixou acordar. */
    private static final long PARADO = 45 * 60_000;

    /**
     * Marca a próxima olhada, no lugar da que estivesse marcada. O Android pode atrasá-la uns minutos com o celular quieto. Há
     * celulares que a apagam quando fecham o aplicativo: a que passou faz tempo sem o acordar fica anotada, e a pessoa fica sabendo.
     */
    static void marcar(Context contexto, int segundos) {
        if (segundos <= 0) return;
        Guardado guardado = new Guardado(contexto);
        if (guardado.atraso() > PARADO) {
            // Um aviso só, até ela mexer nos ajustes.
            if (guardado.parado() == null && !Tela.aberta()) Avisos.ficouParado(contexto);
            guardado.ficouParado();
        }
        long em = SystemClock.elapsedRealtime() + segundos * 1000L;
        guardado.guardarHora(em);
        PendingIntent hora = PendingIntent.getBroadcast(contexto, 0, new Intent(contexto, Despertar.class).setAction(HORA), PendingIntent.FLAG_IMMUTABLE);
        contexto.getSystemService(AlarmManager.class).setAndAllowWhileIdle(AlarmManager.ELAPSED_REALTIME_WAKEUP, em, hora);
    }

    @Override public void onReceive(Context contexto, Intent pedido) {
        String oQue = String.valueOf(pedido.getAction());
        // O Android só entrega um pedido quando o de antes acaba, e quem avança um bom pedaço toca várias vezes: a tecla não o segura. Quem
        // mantém o ajudante de pé enquanto ela vai à TV é o Olheiro, o dono do aviso em que ela está.
        PendingResult ainda = oQue.equals(TECLA) ? null : goAsync();
        new Thread(() -> {
            try {
                switch (oQue) {
                    case BOTAO: tocou(contexto, pedido.getData().getSchemeSpecificPart(), pedido.getData().getFragment()); Olheiro.ja(); break;
                    case TECLA: apertou(contexto, pedido.getData().getSchemeSpecificPart(), Tecla.de(pedido.getData().getFragment())); break;
                    case TROCOU: comoFoiATroca(contexto, pedido); break;
                    case Intent.ACTION_BOOT_COMPLETED: ligou(contexto); break;
                    case Intent.ACTION_MY_PACKAGE_REPLACED: estreou(contexto); break;
                    default: naHora(contexto);
                }
            } finally {
                if (ainda != null) ainda.finish();
            }
        }, "despertar").start();
    }

    /** Olha uma vez, deixa o Olheiro olhando se há o que acompanhar e marca a próxima. O `sozinho` e o que ela devolve são os do Vigia. */
    static JSONObject olhar(Context contexto, boolean sozinho) {
        // Antes de olhar: aconteça o que acontecer, há uma próxima vez.
        marcar(contexto, SOZINHO);
        JSONObject resposta = Vigia.olhar(contexto, sozinho);
        if (segue(resposta)) {
            // Sem o Olheiro de pé, não há onde pôr o controle da TV, e só por ele não vale voltar antes.
            if (!Olheiro.olhando() && !Olheiro.comecar(contexto, resposta) && acompanha(resposta)) marcar(contexto, resposta.optInt("espera"));
        } else if (resposta != null) {
            marcar(contexto, resposta.optInt("dormir", SOZINHO));
        }
        return resposta;
    }

    /** Se é para seguir olhando: a pessoa vê algo ou uma TV está em uso, e o controle dela fica no alto. */
    static boolean segue(JSONObject resposta) {
        return resposta != null && resposta.optInt("espera") > 0;
    }

    /** Se é porque há algo que ele acompanha, e não só pelo controle. */
    static boolean acompanha(JSONObject resposta) {
        return segue(resposta) && !resposta.has("apagada");
    }

    /** A hora marcada. Com o Olheiro de turno, quem olha é ele, que dormia com a tela do celular apagada. */
    private static void naHora(Context contexto) {
        if (!new Guardado(contexto).pronto()) return;
        boolean acompanha = Olheiro.ja() ? Olheiro.acompanhando() : acompanha(olhar(contexto, true));
        if (!acompanha) Atualizacao.porTras(contexto);
    }

    /** O celular ligou. O que se reinicia de madrugada só o diz quando a pessoa o desbloqueia: as horas até ali não são de ninguém. */
    private static void ligou(Context contexto) {
        new Guardado(contexto).esquecerHora();
        marcar(contexto, DEPOIS_DE_LIGAR);
    }

    /** Esta versão acabou de entrar no lugar da antiga. */
    private static void estreou(Context contexto) {
        Guardado guardado = new Guardado(contexto);
        if (guardado.tentouNaFrente() && guardado.versaoTentada() == guardado.versao()) Avisos.trocouDeVersao(contexto);
        // Também com as TVs apagadas: o Quero Ver, que mostra a versão que está em cada celular, já fica sabendo desta.
        olhar(contexto, false);
    }

    /** O que o Android fez com o pedido de troca. Do que deu certo cuida o `estreou`, já na versão nova. */
    @SuppressWarnings("deprecation") // O jeito novo de ler a pergunta só existe a partir do Android 13.
    private static void comoFoiATroca(Context contexto, Intent resposta) {
        int como = resposta.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (como == PackageInstaller.STATUS_SUCCESS) return;
        if (como == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent pergunta = resposta.getParcelableExtra(Intent.EXTRA_INTENT);
            if (Tela.aberta()) contexto.startActivity(pergunta.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            else Atualizacao.esperarPorEla(contexto, resposta.getIntExtra(VERSAO, 0));
            return;
        }
        Log.w(Vigia.REGISTRO, "a versão nova não entrou: " + como + " " + resposta.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE));
        Tela.naoTrocou();
    }

    /**
     * O toque num botão de um aviso ou do controle da TV, ou no do cartão dela que faz o mesmo: quem sabe o que fazer com ele é o servidor.
     * O aviso só sai da tela quando o toque chega lá, e o que ele muda aparece na olhada de depois.
     */
    static void tocou(Context contexto, String id, String acao) {
        Guardado guardado = new Guardado(contexto);
        try {
            JSONObject resposta = Casa.pedir(guardado.casa(), guardado.passe(), "tocou", new JSONObject().put("acao", acao));
            Avisos.tirar(contexto, id);
            Avisos.mostrar(contexto, resposta.optJSONArray("avisos"));
        } catch (IOException | JSONException e) {
            Log.w(Vigia.REGISTRO, "o toque não chegou: " + e);
            Avisos.deRelance(contexto, "Sem internet. Toque de novo daqui a pouco.");
        }
    }

    /** O toque numa tecla da TV. A olhada de depois já diz como ela ficou. */
    static void apertou(Context contexto, String tv, Tecla tecla) {
        Avisos.deRelance(contexto, tecla.fazendo);
        if (Vigia.apertar(contexto, tv, tecla)) Olheiro.ja();
    }
}
