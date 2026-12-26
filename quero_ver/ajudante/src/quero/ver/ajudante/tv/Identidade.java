package quero.ver.ajudante.tv;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.math.BigInteger;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.KeyStore;
import java.security.Principal;
import java.security.PrivateKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.cert.Certificate;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.security.interfaces.RSAPublicKey;
import java.util.Base64;
import javax.net.ssl.KeyManager;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509ExtendedKeyManager;
import javax.net.ssl.X509TrustManager;

/**
 * Quem é este celular para as TVs: uma chave e um certificado que ele mesmo assina, feitos uma vez e guardados. A TV aprende a
 * reconhecê-los quando a pessoa digita o código dela ou, na Fire TV, diz que sim. O Android não tem como pedir um certificado
 * desses pronto, então ele é montado aqui, byte a byte, no formato X.509.
 */
public final class Identidade {
    private static final char[] SENHA = "quero-ver".toCharArray();
    private static final String NOME = "ajudante";
    private static final byte[] RSA_COM_SHA256 = {0x30, 0x0D, 0x06, 0x09, 0x2A, (byte) 0x86, 0x48, (byte) 0x86, (byte) 0xF7, 0x0D, 0x01, 0x01, 0x0B, 0x05, 0x00};
    private static final byte[] NOME_COMUM = {0x06, 0x03, 0x55, 0x04, 0x03};
    /** "Este certificado assina a si mesmo", que algumas TVs conferem. */
    private static final byte[] ASSINA_A_SI = {0x06, 0x03, 0x55, 0x1D, 0x13, 0x04, 0x05, 0x30, 0x03, 0x01, 0x01, (byte) 0xFF};
    /** O que vem antes de uma mistura SHA-1 quando ela é assinada: é assim que o adb trata os 20 bytes que sorteia. */
    private static final byte[] SHA1 = {0x30, 0x21, 0x30, 0x09, 0x06, 0x05, 0x2B, 0x0E, 0x03, 0x02, 0x1A, 0x05, 0x00, 0x04, 0x14};
    private static final int BITS = 2048;
    private static final int ESPERA = 5000;

    private final PrivateKey chave;
    private final X509Certificate certificado;
    private final SSLContext tls;

    private Identidade(KeyStore cofre) throws GeneralSecurityException {
        chave = (PrivateKey) cofre.getKey(NOME, SENHA);
        certificado = (X509Certificate) cofre.getCertificate(NOME);
        tls = SSLContext.getInstance("TLS");
        tls.init(new KeyManager[] {new SempreEste()}, new TrustManager[] {new QualquerTv()}, null);
    }

    /** Lê a deste celular ou, na primeira vez, faz uma. */
    public static Identidade em(File arquivo) throws GeneralSecurityException, IOException {
        KeyStore cofre = KeyStore.getInstance("PKCS12");
        if (arquivo.exists()) {
            try (InputStream entrada = new FileInputStream(arquivo)) {
                cofre.load(entrada, SENHA);
                return new Identidade(cofre);
            }
        }
        KeyPairGenerator gerador = KeyPairGenerator.getInstance("RSA");
        gerador.initialize(BITS);
        KeyPair par = gerador.generateKeyPair();
        cofre.load(null, null);
        cofre.setKeyEntry(NOME, par.getPrivate(), SENHA, new Certificate[] {assinar(par)});
        try (OutputStream saida = new FileOutputStream(arquivo)) {
            cofre.store(saida, SENHA);
        }
        return new Identidade(cofre);
    }

    X509Certificate certificado() {
        return certificado;
    }

    /** O sorteio do adb, assinado: a prova de que este celular tem a chave que a TV conhece. */
    byte[] assinarSorteio(byte[] sorteio) throws GeneralSecurityException {
        Signature assinatura = Signature.getInstance("NONEwithRSA");
        assinatura.initSign(chave);
        assinatura.update(SHA1);
        assinatura.update(sorteio);
        return assinatura.sign();
    }

    /** A parte pública da chave, escrita como o adb quer: o tamanho, duas contas que poupam trabalho à TV e os dois números, de trás para a frente. */
    String chaveDoAdb() {
        RSAPublicKey publica = (RSAPublicKey) certificado.getPublicKey();
        BigInteger n = publica.getModulus();
        BigInteger palavra = BigInteger.ONE.shiftLeft(32);
        ByteBuffer escrita = ByteBuffer.allocate(12 + BITS / 4).order(ByteOrder.LITTLE_ENDIAN);
        escrita.putInt(BITS / 32).putInt(palavra.subtract(n.modInverse(palavra)).intValue());
        escrita.put(deTras(n)).put(deTras(BigInteger.ONE.shiftLeft(2 * BITS).mod(n)));
        escrita.putInt(publica.getPublicExponent().intValue());
        return Base64.getEncoder().encodeToString(escrita.array());
    }

    private static byte[] deTras(BigInteger numero) {
        byte[] bytes = new byte[BITS / 8];
        for (int i = 0; i < bytes.length; i++) bytes[i] = numero.shiftRight(8 * i).byteValue();
        return bytes;
    }

    /** Uma ligação cifrada com a TV, com a apresentação já feita. */
    SSLSocket ligar(Rede rede, String endereco, int porta) throws IOException {
        Socket simples = rede.ligacao();
        try {
            simples.connect(new InetSocketAddress(endereco, porta), ESPERA);
            simples.setSoTimeout(ESPERA);
            SSLSocket cifrada = (SSLSocket) tls.getSocketFactory().createSocket(simples, endereco, porta, true);
            cifrada.startHandshake();
            return cifrada;
        } catch (IOException e) {
            simples.close();
            throw e;
        }
    }

    private static X509Certificate assinar(KeyPair par) throws GeneralSecurityException, IOException {
        byte[] nome = bloco(0x30, bloco(0x31, bloco(0x30, NOME_COMUM, bloco(0x0C, "atvremote".getBytes(StandardCharsets.UTF_8)))));
        byte[] validade = bloco(0x30, bloco(0x17, "200101000000Z".getBytes(StandardCharsets.US_ASCII)), bloco(0x17, "491231235959Z".getBytes(StandardCharsets.US_ASCII)));
        byte[] dados = bloco(0x30,
                bloco(0xA0, bloco(0x02, new byte[] {2})),
                bloco(0x02, new BigInteger(64, new SecureRandom()).add(BigInteger.ONE).toByteArray()),
                RSA_COM_SHA256, nome, validade, nome, par.getPublic().getEncoded(),
                bloco(0xA3, bloco(0x30, bloco(0x30, ASSINA_A_SI))));
        Signature assinatura = Signature.getInstance("SHA256withRSA");
        assinatura.initSign(par.getPrivate());
        assinatura.update(dados);
        byte[] inteiro = bloco(0x30, dados, RSA_COM_SHA256, bloco(0x03, new byte[] {0}, assinatura.sign()));
        return (X509Certificate) CertificateFactory.getInstance("X.509").generateCertificate(new ByteArrayInputStream(inteiro));
    }

    /** Um pedaço do certificado no formato dele: o tipo, o tamanho e o conteúdo. */
    private static byte[] bloco(int tipo, byte[]... partes) throws IOException {
        int tamanho = 0;
        for (byte[] parte : partes) tamanho += parte.length;
        ByteArrayOutputStream saida = new ByteArrayOutputStream();
        saida.write(tipo);
        if (tamanho > 0xFF) saida.write(new byte[] {(byte) 0x82, (byte) (tamanho >> 8)});
        else if (tamanho > 0x7F) saida.write(0x81);
        saida.write(tamanho);
        for (byte[] parte : partes) saida.write(parte);
        return saida.toByteArray();
    }

    /** Mostra este certificado a qualquer TV que peça um. O de fábrica só o mostra a quem diz conhecer quem o assinou, e ninguém conhece. */
    private final class SempreEste extends X509ExtendedKeyManager {
        @Override public String chooseClientAlias(String[] tipos, Principal[] quemAssina, Socket ligacao) {
            return NOME;
        }

        @Override public X509Certificate[] getCertificateChain(String nome) {
            return new X509Certificate[] {certificado};
        }

        @Override public PrivateKey getPrivateKey(String nome) {
            return chave;
        }

        @Override public String[] getClientAliases(String tipo, Principal[] quemAssina) {
            return new String[] {NOME};
        }

        @Override public String[] getServerAliases(String tipo, Principal[] quemAssina) {
            return null;
        }

        @Override public String chooseServerAlias(String tipo, Principal[] quemAssina, Socket ligacao) {
            return null;
        }
    }

    /**
     * As TVs se apresentam com um certificado feito por elas mesmas, que ninguém confirma. O que passa por aqui é só o que está
     * na tela dela, dentro da rede de casa; e, na Google TV, o código digitado confere os dois lados.
     */
    private static final class QualquerTv implements X509TrustManager {
        @Override public void checkClientTrusted(X509Certificate[] cadeia, String tipo) {}
        @Override public void checkServerTrusted(X509Certificate[] cadeia, String tipo) {}
        @Override public X509Certificate[] getAcceptedIssuers() {
            return new X509Certificate[0];
        }
    }
}
