package quero.ver.leitor;

import android.app.UiAutomation;
import android.graphics.Rect;
import android.view.accessibility.AccessibilityNodeInfo;
import java.io.File;

/**
 * Escreve num arquivo o que está na tela do celular emulado, com as peças do `uiautomator dump` do Android. Ele só lê a tela parada, e a da
 * gaveta de avisos não para quando há um tocador nela, com a barra que anda: este lê a tela como está. Quem o chama é o aparelho.mjs.
 */
public final class Leitor {
    private static final String PECAS = "com.android.uiautomator.core.";

    private Leitor() {}

    public static void main(String[] args) {
        try {
            ler(new File(args[0]));
            System.exit(0);
        } catch (ReflectiveOperationException | InterruptedException | RuntimeException e) {
            e.printStackTrace();
            System.exit(1);
        }
    }

    private static void ler(File onde) throws ReflectiveOperationException, InterruptedException {
        Class<?> deLigar = Class.forName(PECAS + "UiAutomationShellWrapper");
        Object ligacao = deLigar.getConstructor().newInstance();
        deLigar.getMethod("connect").invoke(ligacao);
        deLigar.getMethod("setCompressedLayoutHierarchy", boolean.class).invoke(ligacao, false);
        UiAutomation tela = (UiAutomation) deLigar.getMethod("getUiAutomation").invoke(ligacao);
        AccessibilityNodeInfo raiz = null;
        // Recém-ligada, ela ainda não sabe que janela está na frente.
        for (int vez = 0; raiz == null && vez < 10; vez++) {
            Thread.sleep(300);
            raiz = tela.getRootInActiveWindow();
        }
        if (raiz == null) throw new IllegalStateException("nenhuma janela na frente");
        Rect inteira = new Rect();
        raiz.getBoundsInScreen(inteira);
        Class.forName(PECAS + "AccessibilityNodeInfoDumper").getMethod("dumpWindowToFile", AccessibilityNodeInfo.class, File.class, int.class, int.class, int.class)
                .invoke(null, raiz, onde, 0, inteira.right, inteira.bottom);
        deLigar.getMethod("disconnect").invoke(ligacao);
    }
}
