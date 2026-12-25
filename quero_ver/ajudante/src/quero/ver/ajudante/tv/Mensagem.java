package quero.ver.ajudante.tv;

import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** Uma mensagem no formato Protocol Buffers, que a Google TV fala: cada campo tem um número, e o valor é um inteiro ou bytes. */
final class Mensagem {
    private static final int INTEIRO = 0;
    private static final int BYTES = 2;
    /** Nenhuma mensagem da TV chega perto disto: o tamanho maior é de quem não fala este protocolo. */
    private static final int MAIOR = 1 << 20;

    private final List<Object[]> campos = new ArrayList<>();

    Mensagem com(int campo, long valor) {
        campos.add(new Object[] {campo, valor});
        return this;
    }

    Mensagem com(int campo, byte[] valor) {
        campos.add(new Object[] {campo, valor});
        return this;
    }

    Mensagem com(int campo, String valor) {
        return com(campo, valor.getBytes(StandardCharsets.UTF_8));
    }

    Mensagem com(int campo, Mensagem valor) {
        return com(campo, valor.bytes());
    }

    private Object valor(int campo) {
        for (Object[] c : campos) if ((int) c[0] == campo) return c[1];
        return null;
    }

    boolean tem(int campo) {
        return valor(campo) != null;
    }

    long inteiro(int campo) {
        return valor(campo) instanceof Long ? (Long) valor(campo) : 0;
    }

    String texto(int campo) {
        return valor(campo) instanceof byte[] ? new String((byte[]) valor(campo), StandardCharsets.UTF_8) : "";
    }

    /** A mensagem que está dentro do campo; sem ele, uma vazia. */
    Mensagem dentro(int campo) throws IOException {
        return valor(campo) instanceof byte[] ? ler((byte[]) valor(campo)) : new Mensagem();
    }

    byte[] bytes() {
        ByteArrayOutputStream saida = new ByteArrayOutputStream();
        for (Object[] c : campos) {
            boolean numero = c[1] instanceof Long;
            escreverInteiro(saida, (long) (int) c[0] << 3 | (numero ? INTEIRO : BYTES));
            if (numero) {
                escreverInteiro(saida, (Long) c[1]);
            } else {
                byte[] valor = (byte[]) c[1];
                escreverInteiro(saida, valor.length);
                saida.write(valor, 0, valor.length);
            }
        }
        return saida.toByteArray();
    }

    /** Com o tamanho na frente, como as mensagens passam na ligação com a TV. */
    byte[] comTamanho() {
        byte[] corpo = bytes();
        ByteArrayOutputStream saida = new ByteArrayOutputStream();
        escreverInteiro(saida, corpo.length);
        saida.write(corpo, 0, corpo.length);
        return saida.toByteArray();
    }

    private static void escreverInteiro(ByteArrayOutputStream saida, long valor) {
        while ((valor & ~0x7FL) != 0) {
            saida.write((int) (valor & 0x7F | 0x80));
            valor >>>= 7;
        }
        saida.write((int) valor);
    }

    /** A próxima mensagem da ligação, com o tamanho na frente. */
    static Mensagem receber(DataInputStream entrada) throws IOException {
        long tamanho = 0;
        for (int passo = 0, b = 0x80; (b & 0x80) != 0; passo += 7) {
            if (passo > 28) throw new IOException("tamanho torto");
            b = entrada.readUnsignedByte();
            tamanho |= (long) (b & 0x7F) << passo;
        }
        if (tamanho > MAIOR) throw new IOException("mensagem grande demais");
        byte[] corpo = new byte[(int) tamanho];
        entrada.readFully(corpo);
        return ler(corpo);
    }

    static Mensagem ler(byte[] corpo) throws IOException {
        Mensagem lida = new Mensagem();
        int[] onde = {0};
        while (onde[0] < corpo.length) {
            long chave = lerInteiro(corpo, onde);
            int campo = (int) (chave >>> 3);
            int tipo = (int) (chave & 7);
            if (tipo == INTEIRO) {
                lida.com(campo, lerInteiro(corpo, onde));
                continue;
            }
            // Os números de tamanho fixo não aparecem nestas mensagens, mas ocupam lugar se um dia vierem.
            long tamanho = tipo == BYTES ? lerInteiro(corpo, onde) : tipo == 1 ? 8 : tipo == 5 ? 4 : -1;
            if (tamanho < 0 || tamanho > corpo.length - onde[0]) throw new IOException("mensagem torta");
            byte[] valor = new byte[(int) tamanho];
            System.arraycopy(corpo, onde[0], valor, 0, valor.length);
            onde[0] += valor.length;
            lida.com(campo, valor);
        }
        return lida;
    }

    private static long lerInteiro(byte[] corpo, int[] onde) throws IOException {
        long valor = 0;
        for (int passo = 0; passo < 64; passo += 7) {
            if (onde[0] >= corpo.length) throw new IOException("mensagem cortada");
            int b = corpo[onde[0]++];
            valor |= (long) (b & 0x7F) << passo;
            if ((b & 0x80) == 0) return valor;
        }
        throw new IOException("número torto");
    }
}
