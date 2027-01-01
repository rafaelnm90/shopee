package quero.ver.ajudante.tv;

import java.util.Locale;

/**
 * As teclas do controle remoto que o ajudante aperta numa TV, com o nome que o servidor dá a cada uma (servidor/controle.js). A TROCAR é a
 * que pausa o que toca e toca o que está em pausa, e só as que são um Android a têm.
 */
public enum Tecla {
    PAUSAR("Pausando…"), TOCAR("Dando play…"), TROCAR("Um instante…"), VOLTAR("Voltando…"), ADIANTAR("Avançando…");

    /** O que se diz à pessoa enquanto a TV não atende. */
    public final String fazendo;

    Tecla(String fazendo) {
        this.fazendo = fazendo;
    }

    public String nome() {
        return name().toLowerCase(Locale.ROOT);
    }

    /** A que tem este nome, ou null: o servidor de amanhã pode ter uma que esta versão não conhece. */
    public static Tecla de(String nome) {
        for (Tecla tecla : values()) if (tecla.nome().equals(nome)) return tecla;
        return null;
    }

    /** Se ela diz como a TV deve ficar, tocando ou em pausa. */
    public boolean daPausa() {
        return this == PAUSAR || this == TOCAR;
    }

    /** Se ela anda no que está passando, um tanto a cada toque. */
    public boolean anda() {
        return this == VOLTAR || this == ADIANTAR;
    }
}
