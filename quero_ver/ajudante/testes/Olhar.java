package quero.ver.ajudante.tv;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.DatagramSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONObject;

/**
 * As TVs do ajudante fora do celular, para os testes: `procurar MEU_ENDERECO` acha as da rede, `em ENDERECO`, a que atende nele, os dois
 * com o relato do que viram na última linha, `atende TIPO ENDERECO` diz se alguém atende nele por ela, `com-depuracao ENDERECO`, se a
 * depuração de quem está nele já foi ligada, `ligar TIPO ENDERECO` pede o código no teclado, `olhar TIPO ENDERECO [LEITURAS]` mostra o
 * que a TV conta, com as leituras a fundo que o servidor pediria, `abrir TIPO ENDERECO PEDIDO` abre nela o que o servidor mandaria
 * (Tv.java) e mostra o que ela respondeu, `apertar TIPO ENDERECO TECLA [VEZES]` aperta uma tecla do controle, com o nome da Tecla.java,
 * `remoto TIPO ENDERECO PASSO...` fica com o controle inteiro dela na mão, em que cada passo é uma tecla, `repetir:TECLA`, a do dedo que
 * continua nela, ou `esperar:MILÉSIMOS`, e escreve se ela atende e o que foi até ela, `em-qual-tv TIPO ENDERECO` mostra o que ela sabe da
 * TV em que está encaixada, `desligar TIPO ENDERECO` a desliga e mostra o que ela respondeu, `depurar TIPO ENDERECO` liga o celular à
 * depuração dela, `foto TIPO ENDERECO ARQUIVO` guarda a foto da tela dela, e `cast ENDERECO` mostra só o que o Google Cast dela conta. A
 * identidade do celular fica no arquivo identidade.p12 da pasta em que ele roda.
 */
public final class Olhar {
    private static final Rede REDE = new Rede() {
        @Override public Socket ligacao() {
            return new Socket();
        }

        @Override public DatagramSocket recado() throws IOException {
            return new DatagramSocket();
        }
    };

    public static void main(String[] args) throws Exception {
        Identidade identidade = Identidade.em(new File("identidade.p12"));
        if (args[0].equals("procurar") || args[0].equals("em")) {
            Procura procura = new Procura(REDE, identidade);
            (args[0].equals("em") ? procura.em(args[1]) : procura.procurar(args[1])).forEach(System.out::println);
            System.out.println(procura.relato());
            return;
        }
        if (args[0].equals("atende")) {
            System.out.println(new Procura(REDE, identidade).atende(new JSONObject().put("tipo", args[1]).put("endereco", args[2])));
            return;
        }
        if (args[0].equals("com-depuracao")) {
            System.out.println(new Procura(REDE, identidade).comDepuracao(new JSONObject().put("endereco", args[1])));
            return;
        }
        if (args[0].equals("cast")) {
            Map<String, Object> vista = new LinkedHashMap<>();
            JSONObject cru = new JSONObject();
            Cast.olhar(REDE, identidade, args[1], vista, cru);
            System.out.println(new JSONObject(vista) + " " + cru);
            return;
        }
        // A ficha guarda o que a TV ensinou, como a do celular: um arquivo por TV.
        File guardada = new File(args[1] + "-" + args[2] + ".json");
        JSONObject ficha = guardada.exists() ? Tv.semOEscondido(new JSONObject(new String(Files.readAllBytes(guardada.toPath()), StandardCharsets.UTF_8))) : new JSONObject().put("tipo", args[1]).put("endereco", args[2]);
        Tv tv = Tv.de(ficha, REDE, identidade);
        if (args[0].equals("abrir")) {
            System.out.println(tv.abrir(new JSONObject(args[3])));
            return;
        }
        if (args[0].equals("apertar")) {
            tv.apertar(Tecla.de(args[3]), args.length > 4 ? Integer.parseInt(args[4]) : 1);
            return;
        }
        if (args[0].equals("remoto")) {
            usarOControle(tv, List.of(args).subList(3, args.length));
            return;
        }
        if (args[0].equals("em-qual-tv")) {
            System.out.print(tv.emQualTv());
            return;
        }
        if (args[0].equals("desligar")) {
            System.out.println(tv.desligar());
            return;
        }
        if (args[0].equals("foto")) {
            Files.write(new File(args[3]).toPath(), tv.foto());
            return;
        }
        if (args[0].equals("olhar")) {
            System.out.println(new JSONObject(tv.olhar(new JSONObject(args.length > 3 ? args[3] : "{}"))));
            Files.write(guardada.toPath(), ficha.toString().getBytes(StandardCharsets.UTF_8));
            return;
        }
        BufferedReader teclado = new BufferedReader(new InputStreamReader(System.in));
        Tv.Pessoa pessoa = new Tv.Pessoa() {
            @Override public String codigo(boolean errado) {
                System.out.println(errado ? "código errado" : "código?");
                try {
                    return teclado.readLine();
                } catch (IOException e) {
                    return null;
                }
            }

            @Override public void olharParaATv(String dizeres) {
                System.out.println("na TV: " + dizeres);
            }
        };
        if (args[0].equals("depurar")) {
            String disse = tv.depurar(pessoa);
            Files.write(guardada.toPath(), ficha.toString().getBytes(StandardCharsets.UTF_8));
            System.out.println(disse == null ? "desistiu" : disse);
            return;
        }
        boolean ligou = tv.ligar(pessoa);
        if (ligou) Files.write(guardada.toPath(), ficha.toString().getBytes(StandardCharsets.UTF_8));
        System.out.println(ligou ? "ligada " + ficha : "desistiu");
    }

    private static void usarOControle(Tv tv, List<String> passos) throws InterruptedException {
        Toques toques = new Toques(() -> tv, new Toques.Ouvinte() {
            @Override public void atende(boolean temVolume) {
                System.out.println(temVolume ? "atende" : "atende, sem o volume");
            }

            @Override public void foram(List<Tecla> teclas) {
                for (Tecla tecla : teclas) System.out.println("foi " + tecla.nome());
            }

            @Override public void naoAtende(Exception porque) {
                System.out.println("não atende: " + porque);
            }
        });
        for (String passo : passos) {
            String[] partes = passo.split(":");
            if (partes[0].equals("esperar")) Thread.sleep(Long.parseLong(partes[1]));
            else if (partes[0].equals("repetir")) toques.repetir(Tecla.de(partes[1]));
            else toques.tocar(Tecla.de(passo));
        }
        toques.close();
        // O que já estava a caminho ainda vai.
        Thread.sleep(1500);
    }
}
