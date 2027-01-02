package quero.ver.ajudante;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.Service;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.os.SystemClock;
import android.util.Log;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Olha a TV de tempo em tempo enquanto a pessoa vê algo, ou só para o controle dela ficar no alto das notificações (Controle.java), também
 * com o celular bloqueado. De quanto em quanto tempo, e até quando, quem diz é o servidor.
 */
public final class Olheiro extends Service {
    /** O servidor não respondeu: olha de novo daqui a tantos segundos, e desiste depois de tantas vezes. */
    private static final int SEM_RESPOSTA = 60;
    private static final int DESISTE = 180;
    /** O limite de cada volta, para o celular nunca ficar acordado à toa se algo der errado no meio. */
    private static final long ACORDADO = 10 * 60_000;

    /** O que está de turno, ou null. */
    private static volatile Olheiro deTurno;
    /** O que trouxe a olhada que o fez começar, se foi uma. */
    private static volatile JSONObject deAntes;

    private final BroadcastReceiver daTela = new BroadcastReceiver() {
        @Override public void onReceive(Context contexto, Intent pedido) {
            // Com ela apagada, ninguém o vê mudar.
            if (Intent.ACTION_SCREEN_OFF.equals(pedido.getAction())) controle.reaparecer();
            else ja();
        }
    };
    private Controle controle;
    private PowerManager.WakeLock acordado;
    private int ultimoPedido;
    /** Se o Android já o deixou ficar. */
    private boolean dePe;
    private boolean olharJa;
    /** Quando é a próxima olhada, no relógio do SystemClock.elapsedRealtime. */
    private long proxima;
    /** Em segundos, a espera com a tela do celular apagada, quando é só pelo controle que ele olha. Zero é haver o que acompanhar. */
    private volatile int apagada;
    /** O controle que está no alto, ou null, e se a TV dele não respondeu da última vez. */
    private JSONObject noAlto;
    private boolean calou;

    /**
     * Começa a olhar ou, se já está olhando, olha agora. Devolve false se o Android não deixou começar, o que acontece fora da
     * tela quando a pessoa não liberou a bateria: aí fica para as horas marcadas do Despertar.
     */
    static boolean acordar(Context contexto) {
        return ja() || comecar(contexto, null);
    }

    /** Começa depois de uma olhada: o que ela trouxe já fica à vista, e a seguinte é quando ela disse. */
    static boolean comecar(Context contexto, JSONObject resposta) {
        deAntes = resposta;
        try {
            contexto.startForegroundService(new Intent(contexto, Olheiro.class));
            return true;
        } catch (IllegalStateException e) {
            Log.w(Vigia.REGISTRO, "sem serviço: " + e);
            deAntes = null;
            return false;
        }
    }

    /** Se está de turno, olha agora, sem esperar a hora. */
    static boolean ja() {
        Olheiro este = deTurno;
        return este != null && este.olharAgora();
    }

    private synchronized boolean olharAgora() {
        if (deTurno != this) return false;
        // O celular podia estar dormindo, e quem o acordou já vai soltá-lo.
        acordado.acquire(ACORDADO);
        olharJa = true;
        notifyAll();
        return true;
    }

    static boolean olhando() {
        return deTurno != null;
    }

    /** Se ele acompanha algo, e não está de pé só pelo controle. */
    static boolean acompanhando() {
        Olheiro este = deTurno;
        return este != null && este.apagada == 0;
    }

    /** O controle que está no alto, como o servidor o quer saber (servidor/no_alto.js): {tv, calou}, ou null. */
    static JSONObject oDoAlto() throws JSONException {
        Olheiro este = deTurno;
        if (este == null) return null;
        synchronized (este) {
            return este.noAlto == null ? null : new JSONObject().put("tv", este.noAlto.optString("tv")).put("calou", este.calou);
        }
    }

    /** Uma olhada, dele ou da tela do ajudante, trouxe isto: muda o que está à vista e a hora da próxima. */
    static void chegou(JSONObject resposta) {
        Olheiro este = deTurno;
        if (este == null) return;
        synchronized (este) {
            if (deTurno == este) este.receber(resposta);
        }
    }

    @Override public void onCreate() {
        super.onCreate();
        controle = new Controle(this);
        acordado = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "quero-ver:olheiro");
        acordado.setReferenceCounted(false);
        IntentFilter tela = new IntentFilter(Intent.ACTION_SCREEN_ON);
        tela.addAction(Intent.ACTION_SCREEN_OFF);
        registerReceiver(daTela, tela);
    }

    @Override public void onDestroy() {
        unregisterReceiver(daTela);
        controle.soltar();
        super.onDestroy();
    }

    @Override public synchronized int onStartCommand(Intent pedido, int marcas, int numero) {
        ultimoPedido = numero;
        JSONObject resposta = deAntes;
        deAntes = null;
        // No meio de um turno, o que está à vista continua como a última olhada disse, até a próxima.
        if (olharAgora()) return START_STICKY;
        try {
            if (resposta != null) receber(resposta);
            if (!dePe) porNaFrente(Avisos.fixo(this, comecando()));
        } catch (IllegalStateException e) {
            // O Android o trouxe de volta fora da tela e não o deixa ficar: a hora marcada continua valendo.
            Log.w(Vigia.REGISTRO, "sem serviço: " + e);
            stopSelf();
            return START_NOT_STICKY;
        }
        deTurno = this;
        new Thread(this::olharSempre, "olheiro").start();
        return START_STICKY;
    }

    private static JSONObject comecando() {
        try {
            return new JSONObject().put("titulo", "Quero Ver na TV").put("texto", "Começando…");
        } catch (JSONException e) {
            throw new IllegalStateException(e);
        }
    }

    private void receber(JSONObject resposta) {
        mostrar(resposta);
        apagada = resposta.optInt("apagada");
        programar(resposta.optInt("espera"));
    }

    /** Põe à vista o que a resposta trouxe: o controle, o aviso comum ou os dois. Sem dizer nada do controle, tudo fica como está. */
    private void mostrar(JSONObject resposta) {
        calou = !resposta.has("controle");
        if (calou) return;
        noAlto = resposta.optJSONObject("controle");
        JSONObject fixo = resposta.optJSONObject("fixo");
        if (noAlto == null) controle.soltar();
        if (noAlto != null) porNaFrente(controle.mostrar(noAlto, resposta.optLong("olhou")));
        else if (fixo != null) porNaFrente(Avisos.fixo(this, fixo));
        Avisos.aoLado(this, noAlto == null ? null : fixo);
    }

    /** O aviso que o deixa de pé: o Android só deixa olhar com a tela apagada quem tem um à vista. */
    private void porNaFrente(Notification aviso) {
        if (dePe) getSystemService(NotificationManager.class).notify(Avisos.FIXO, aviso);
        else if (Build.VERSION.SDK_INT >= 29) startForeground(Avisos.FIXO, aviso, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE);
        else startForeground(Avisos.FIXO, aviso);
        dePe = true;
    }

    /**
     * Marca a próxima olhada para daqui a tantos segundos. Com a tela apagada, ninguém vê o controle: se é só por ele, ela pode demorar
     * mais, e o celular dorme até a hora marcada do Despertar.
     */
    private synchronized void programar(int espera) {
        boolean dorme = apagada > 0 && !getSystemService(PowerManager.class).isInteractive();
        int daqui = dorme ? apagada : espera;
        proxima = SystemClock.elapsedRealtime() + daqui * 1000L;
        notifyAll();
        if (dorme) {
            Despertar.marcar(this, daqui);
            acordado.release();
        } else {
            acordado.acquire(ACORDADO);
        }
    }

    private void olharSempre() {
        int semResposta = 0;
        boolean acabou;
        do {
            esperar();
            // Se o Android derrubar o aplicativo no meio, a hora marcada o traz de volta.
            Despertar.marcar(this, Despertar.SOZINHO);
            JSONObject resposta = Vigia.olhar(this, false);
            semResposta = resposta == null ? semResposta + 1 : 0;
            if (resposta == null) programar(SEM_RESPOSTA);
            acabou = resposta == null ? semResposta > DESISTE || !new Guardado(this).pronto() : !Despertar.segue(resposta);
            if (acabou && resposta != null) Despertar.marcar(this, resposta.optInt("dormir", Despertar.SOZINHO));
        } while (!acabou || !acabar());
        acordado.release();
    }

    /** Espera a hora da próxima olhada, ou até alguém pedir para olhar já. */
    private synchronized void esperar() {
        try {
            for (long falta = proxima - SystemClock.elapsedRealtime(); !olharJa && falta > 0; falta = proxima - SystemClock.elapsedRealtime()) wait(falta);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        olharJa = false;
        acordado.acquire(ACORDADO);
    }

    /** Termina o turno, a não ser que alguém tenha acabado de pedir outra olhada. */
    private synchronized boolean acabar() {
        if (olharJa || !stopSelfResult(ultimoPedido)) return false;
        deTurno = null;
        controle.soltar();
        stopForeground(STOP_FOREGROUND_REMOVE);
        Avisos.aoLado(this, null);
        return true;
    }

    @Override public IBinder onBind(Intent pedido) {
        return null;
    }
}
