package quero.ver.ajudante;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.os.Build;
import android.util.Log;
import java.io.IOException;
import java.io.OutputStream;
import java.util.concurrent.TimeUnit;

/**
 * Uma versão nova do ajudante, que está no Quero Ver, e como ele se troca por ela sem a pessoa baixar nada. O Android só aceita, no
 * lugar de um aplicativo, outro com a mesma assinatura. Do 12 em diante, a troca não pergunta nada, se a pessoa já deixou o ajudante
 * instalar; nos outros, e no celular que fizer questão, o Android mostra a pergunta dele, e ela só confirma.
 */
final class Atualizacao {
    /** De quanto em quanto tempo ele procura uma com a tela fechada. */
    private static final long PROCURAR = TimeUnit.HOURS.toMillis(6);
    private static final long PROCURAR_NOS_TESTES = TimeUnit.SECONDS.toMillis(30);

    final int versao;
    private final byte[] aplicativo;

    Atualizacao(int versao, byte[] aplicativo) {
        this.versao = versao;
        this.aplicativo = aplicativo;
    }

    /** Pergunta ao Quero Ver se há uma. Null é que esta é a última. */
    static Atualizacao procurar(Guardado guardado) throws IOException {
        Atualizacao nova = Casa.versaoNova(guardado.casa(), guardado.passe(), guardado.versao());
        // A que ainda não teve a vez dela, porque a pessoa está vendo algo, não espera as horas todas.
        if (nova == null || nova.versao <= guardado.versaoTentada()) guardado.procurouVersao();
        return nova;
    }

    /** Se a pessoa já deixou o ajudante instalar. */
    static boolean pode(Context contexto) {
        return contexto.getPackageManager().canRequestPackageInstalls();
    }

    /** De tempo em tempo, com a tela fechada e ninguém vendo nada. Cada versão, uma vez só: a que não entra assim espera a pessoa abrir o ajudante. */
    static void porTras(Context contexto) {
        Guardado guardado = new Guardado(contexto);
        long intervalo = guardado.deTeste() ? PROCURAR_NOS_TESTES : PROCURAR;
        if (Tela.aberta() || Olheiro.acompanhando() || System.currentTimeMillis() - guardado.procurouVersaoEm() < intervalo) return;
        try {
            Atualizacao nova = procurar(guardado);
            if (nova == null || nova.versao <= guardado.versaoTentada()) return;
            if (Build.VERSION.SDK_INT >= 31 && pode(contexto)) nova.instalar(contexto, false);
            else esperarPorEla(contexto, nova.versao);
        } catch (IOException e) {
            Log.w(Vigia.REGISTRO, "sem versão nova: " + e);
        }
    }

    /** A troca precisa da pessoa: um aviso conta a ela, e o ajudante tenta de novo quando ela o abrir. */
    static void esperarPorEla(Context contexto, int versao) {
        new Guardado(contexto).tentouVersao(versao, false);
        Avisos.saiuVersao(contexto);
    }

    /** Pede a troca ao Android, que conta como foi ao Despertar. Quando dá certo, este processo acaba no meio dela. */
    void instalar(Context contexto, boolean naFrente) throws IOException {
        new Guardado(contexto).tentouVersao(versao, naFrente);
        PackageInstaller instalador = contexto.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams pedido = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        pedido.setAppPackageName(contexto.getPackageName());
        if (Build.VERSION.SDK_INT >= 31) pedido.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);
        // O Android escreve nela como foi: a que não pudesse ser mudada chegaria vazia.
        Intent resposta = new Intent(contexto, Despertar.class).setAction(Despertar.TROCOU).putExtra(Despertar.VERSAO, versao);
        PendingIntent aoAcabar = PendingIntent.getBroadcast(contexto, 0, resposta, PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0));
        try (PackageInstaller.Session troca = instalador.openSession(instalador.createSession(pedido))) {
            try (OutputStream saida = troca.openWrite("ajudante", 0, aplicativo.length)) {
                saida.write(aplicativo);
                troca.fsync(saida);
            }
            troca.commit(aoAcabar.getIntentSender());
        } catch (SecurityException e) {
            // Há celular em que instalar é proibido, como o de uma criança.
            throw new IOException(e);
        }
    }
}
