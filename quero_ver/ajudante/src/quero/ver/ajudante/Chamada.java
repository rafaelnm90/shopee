package quero.ver.ajudante;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;

/**
 * O toque no Vamos assistir do Quero Ver, em quero-ver-ajudante://acompanhar?em=…, com a hora dele: põe o ajudante para olhar e
 * some, sem mostrar nada. Sem uma TV ligada, abre a tela dele. Qualquer página pode chamar este endereço, e por isso ele não
 * traz nada além da hora: o que a pessoa foi ver, o Quero Ver conta ao servidor.
 */
public final class Chamada extends Activity {
    @Override protected void onCreate(Bundle antes) {
        super.onCreate(antes);
        Guardado guardado = new Guardado(this);
        Uri endereco = getIntent().getData();
        String em = endereco == null ? null : endereco.getQueryParameter("em");
        if (!guardado.pronto()) {
            startActivity(new Intent(this, Tela.class));
        } else if (em != null && em.matches("\\d{1,15}")) {
            guardado.guardarSessao(Long.parseLong(em));
            Olheiro.acordar(this);
        }
        finish();
    }
}
