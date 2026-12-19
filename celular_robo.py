"""
O celular de verdade do Rafael, onde o robô da Shopee Vídeo vai postar (plano do
celular no roteiro_robo_shopee_video.md). O servidor fala com ele pelo adb, pela
rede privada (Tailscale): o celular fica em casa, com a "Depuração por Wi-Fi" ligada.

Quem usa:
- painel_shopee_video (botão Celular do Robô 📱): acha o celular na rede privada,
  pareia com o código que o Rafael manda no privado do bot e conecta;
- postador_shopee_video (--celular): explora o app da Shopee no celular;
- robo_shopee_video: o robô automático, que prepara os rascunhos e posta.
O explorar e o robô automático pegam a trava() antes de tocar no celular: os dois
juntos tocariam em cima um do outro.

A porta da Depuração por Wi-Fi muda cada vez que ela é ligada (o celular reiniciou,
trocou de Wi-Fi). Com ela ligada, reconectar_sozinho() acha a porta nova pela rede
privada, sem o Rafael mandar nada; só a depuração desligada pede a mão dele, e o adb
do celular travado (a porta abre e nada responde), que só volta reiniciando o celular.
Conectado por ela, o servidor deixa o adb do celular também numa porta fixa, que a troca
de ponto de Wi-Fi não fecha (fixar_a_porta, P382 1): a depuração desligada só pede a mão
dele depois de o celular reiniciar.

O Android corta o pareamento 7 dias depois de feito, a não ser que a opção OPCAO_DO_PRAZO
(Opções do desenvolvedor) esteja ligada: aí o celular abre a ligação, mas não reconhece
mais o servidor, e só parear de novo resolve. A opção fica sempre ligada (pedido do
Rafael); o robô a lê de hora em hora (anotar_prazo) e o alertas.py avisa se ela desligar.

No celular novo ou restaurado de fábrica, o Rafael faz só as 3 partes que o Android e as
contas exigem; a cada conexão, o servidor confere e liga sozinho o resto, pelo adb e sem
tocar na tela (preparar_o_celular, P386 1): o Manter ativado, a opção do prazo, a bateria
sem restrição da Shopee e do Tailscale, a porta fixa e o ajudante.

O código de pareamento vale só enquanto a janela dele está aberta no celular e passa
só pelo bot: nunca vai para o log nem para o banco. No banco (chave CHAVE) ficam o
nome do celular na rede, o endereço e a porta da conexão, o modelo e as datas.
Decisão do Rafael: DECISOES.md, Shopee Vídeo.
"""
import asyncio
import contextlib
import fcntl
import io
import json
import os
import re
import secrets
import shutil
import socket
import string
import struct
import time
from datetime import datetime, timedelta

import android_virtual as av
import db
import registro_processos
from fuso import fuso_horario

CHAVE = "celular_robo"
ARQUIVO_TRAVA = os.path.join(av.PASTA_TRABALHO, "celular.trava")
# A opção que impede o Android de cortar o pareamento (nome como aparece no Motorola). Ligada,
# a configuração CONFIG_DO_PRAZO vale 0; sem ela, vale o padrão de PRAZO_PADRAO_DIAS.
OPCAO_DO_PRAZO = "Desativar o tempo limite da autorização adb"
CONFIG_DO_PRAZO = "adb_allowed_connection_time"
PRAZO_PADRAO_DIAS = 7
LER_O_PRAZO_A_CADA = timedelta(hours=1)
# O celular abre a ligação e não reconhece mais o servidor: o pareamento venceu, e nem a
# porta nem o Reconectar resolvem. O botão é o BOTAO_PAREAR do painel_shopee_video.
MOTIVO_DO_PAREAMENTO = "o celular não reconhece mais este servidor (o pareamento venceu)"
COMO_PAREAR = ("pareie de novo em Celular do Robô 📱 → Parear Celular 🔗 e deixe ligada, nas Opções do "
               f"desenvolvedor do Motorola, a opção {OPCAO_DO_PRAZO}")
# Onde o Android abre a porta da Depuração por Wi-Fi: as portas "efêmeras" do Linux,
# sorteadas cada vez que a depuração é ligada.
PORTAS_DA_DEPURACAO = range(32768, 61000)
# Segundos para a porta guardada responder quando conferida sozinha (a varredura usa 0,5 s).
PRAZO_DA_PORTA_GUARDADA = 3
# A porta fixa do adb (P382 1). O Android desliga a Depuração por Wi-Fi sozinho a cada troca de
# ponto de Wi-Fi (na casa do Rafael, 3 pontos com o mesmo nome), e a porta dela muda cada vez que
# ela liga. Conectado por ela, o servidor põe o adb do celular também na porta de sempre do adb
# pela rede (o "adb tcpip"), e essa fica aberta com a Depuração por Wi-Fi desligada pela troca de
# ponto, até o celular reiniciar: o servidor volta por ela sozinho. Vale para qualquer celular,
# também o novo ou o resetado, depois do 1º pareamento; depois de reiniciar, o Rafael liga a
# Depuração por Wi-Fi uma vez, e o servidor fixa a porta de novo. A Depuração USB fica ligada
# (DEPURACAO_USB): com ela desligada, o Android para o adb inteiro quando a Depuração por Wi-Fi
# desliga, e a porta fixa fecharia junto. O adb do celular só reinicia (o tcpip) com a porta fixa
# fechada, numa reconexão, quando ninguém está usando o celular; com ela aberta, só conecta.
# Decisão do Rafael: DECISOES.md, Trabalho com o Claude.
PORTA_FIXA = 5555
DEPURACAO_USB = "adb_enabled"
# Segundos esperando o adb do celular aceitar a conexão na porta fixa (ele reinicia no tcpip e pode
# reiniciar quando a Depuração USB liga), com a pausa entre as tentativas.
ESPERA_DA_PORTA_FIXA = 30
PAUSA_DA_PORTA_FIXA = 3
# A porta fixa que não abre só é pedida de novo depois disto: cada pedido reinicia o adb do celular
# e muda a porta da Depuração por Wi-Fi.
NOVO_PEDIDO_DA_PORTA_FIXA = timedelta(hours=24)
PROCESSO_DA_PORTA_FIXA = "celular: porta fixa"
# O ajudante do celular (P383 1): um app pequeno nosso (a pasta ajudante_celular, construído pelo android.yml) que
# liga a Depuração por Wi-Fi sozinho quando o Wi-Fi conecta, também depois de o celular reiniciar: a porta fixa cobre
# a troca de ponto de Wi-Fi, e o ajudante, o reinício. O servidor o instala pelo adb (no aviso do Play Protect, se
# ele vier, o explorar toca só nos BOTOES_DO_PLAY_PROTECT), dá a ele a permissão de mudar a configuração e o arma
# (ACAO_DE_ARMAR). O teste desliga a depuração pela porta fixa e confere que o ajudante a liga de novo. Sem tela e
# sem internet; os nomes são os do AndroidManifest.xml do ajudante.
# Decisão do Rafael: DECISOES.md, Trabalho com o Claude.
PACOTE_DO_AJUDANTE = "robo.depuracao"
ACAO_DE_ARMAR = "robo.depuracao.ARMAR"
RECEPTOR_DO_AJUDANTE = PACOTE_DO_AJUDANTE + "/.AoLigar"
PERMISSAO_DO_AJUDANTE = "android.permission.WRITE_SECURE_SETTINGS"
DEPURACAO_POR_WIFI = "adb_wifi_enabled"
ARQUIVO_DO_AJUDANTE = os.path.join(os.path.expanduser("~"), "shopee_video", "ajudante_celular.apk")
# Os únicos botões tocados na instalação: o "Mais detalhes" que mostra o "Instalar mesmo assim" do aviso do Play
# Protect, e esse (P383 1). Outra janela fica sem toque, e a instalação termina no prazo, sem o ajudante.
BOTOES_DO_PLAY_PROTECT = ("Instalar mesmo assim", "Instalar assim mesmo", "Install anyway", "Mais detalhes",
                          "More details")
TOQUES_NO_PLAY_PROTECT = 4
ESPERA_DA_INSTALACAO = 120
# Segundos para o ajudante ligar a depuração no teste, e quanto o servidor espera o resultado do teste. Antes de
# desligá-la, o teste espera a conferência do próprio ajudante, 5 s depois de cada aviso do Wi-Fi (NoWifi.ESPERA_MS),
# acabar: armado logo antes, na instalação, ele a ligaria de volta no meio do teste (12/12, 04:07).
ESPERA_DO_AJUDANTE = 20
ESPERA_ANTES_DO_TESTE = 10
ESPERA_DO_TESTE = ESPERA_ANTES_DO_TESTE + ESPERA_DO_AJUDANTE + 40
# O teste roda no próprio celular, solto da ligação do adb: se ela cair quando a Depuração por Wi-Fi desliga, o celular
# a liga de volta sozinho (o ajudante ou, sem ele no prazo, o próprio teste), e nunca fica sem ela. O resultado fica
# neste arquivo, na pasta do adb no celular, que o servidor lê e apaga.
ARQUIVO_DO_TESTE_NO_CELULAR = "/data/local/tmp/teste_do_ajudante"
RESULTADOS_DO_TESTE = {
    "ajudante": (True, "teste ok", "o ajudante ligou a Depuração por Wi-Fi sozinho"),
    "celular": (False, "teste falhou", "o ajudante não ligou a depuração no prazo; o celular a ligou de volta"),
    "nao_desligou": (False, "não testado", "a Depuração por Wi-Fi não desligou para o teste"),
}
PROCESSO_DO_AJUDANTE = "celular: ajudante da depuração"
# A porta pode aceitar a ligação e o adb do celular não responder nada: travou, e nem o adb do
# servidor reiniciado nem parear de novo resolvem, só reiniciar o celular (04/11/2026: a porta
# abria, também a nova depois de desligar e ligar a depuração, e a conexão não se completava).
# Para saber, o servidor manda à porta o começo da ligação do adb (CNXN) e espera a resposta:
# a Depuração por Wi-Fi pede a ligação cifrada (STLS); sem ela, o adb responde AUTH ou CNXN
# (adb_do_celular_responde).
RESPOSTAS_DO_ADB = (b"STLS", b"AUTH", b"CNXN")
PRAZO_DO_ADB_DO_CELULAR = 5
ADB_DO_CELULAR_TRAVADO = ("o adb do celular não responde na porta aberta (travou, ou a Depuração por Wi-Fi está "
                          "desligada): reinicie o Motorola e ligue de novo a Depuração por Wi-Fi")
# O adb do celular pode responder ao começo da ligação (pacotes pequenos) e a parte cifrada não
# se completar: ela troca os certificados, em pacotes maiores, e o pareamento usa a mesma parte
# (04/11/2026: a conexão e o pareamento pelo QR paravam, com o adb do servidor reiniciado).
# Sem o celular conectado, o estado testa o caminho até ele (rede_ate_o_celular): direto ou pelo
# relay do Tailscale, o ping pequeno e o grande sem fragmentar, e se o certificado do celular
# chega ao servidor. Só estados e números: nunca o endereço.
TAMANHOS_DO_PING = (56, 1200)
PINGS = 3
PRAZO_DO_CERTIFICADO = 8
SEM_RESPOSTA_DO_ADB = "o adb não respondeu"

# Por que o celular saiu: o Android desliga a Depuração por Wi-Fi sozinho quando o Wi-Fi cai,
# quando o celular troca de ponto de Wi-Fi (outro roteador, um repetidor ou a outra frequência do
# mesmo roteador) e quando o celular reinicia. Na volta, o servidor lê no próprio celular qual
# foi (motivo_da_queda): reiniciou, se ele está ligado há menos tempo que desde a última vez em
# que o servidor o viu (visto_em); senão, a última linha do AdbDebuggingManager no registro do
# Android (logcat) que desliga a depuração. Só o motivo fixo vai ao registro e ao banco, nunca a
# linha crua. Pergunta do Rafael (31/10): por que desconectou. DECISOES.md, Trabalho com o Claude.
PROCESSO_DA_QUEDA = "celular: motivo da queda"
# Quando nem o kill-server derruba o adb do servidor (travado de 03/11 a 05/11/2026, sem saber por
# quê), o registro anota há quanto tempo ele rodava e quem o iniciou, pelo grupo do systemd do
# processo (adb_do_servidor): um deploy que reinicia o bot, uma rodada do robô ou um workflow.
# Só estados e números. Pergunta do Rafael (05/11): por que desconectou sozinho.
PROCESSO_DO_ADB_TRAVADO = "celular: adb do servidor derrubado à força"
DONOS_DO_ADB = (("bot_mestre_bot.service", "o bot"), ("robo-shopee-video", "uma rodada do robô"),
                ("session-", "uma conexão SSH (workflow ou teste)"))
# Antes de cada reconexão, o servidor do adb é conferido com uma pergunta simples (a lista de
# aparelhos): sem resposta no prazo, ele travou e é derrubado à força na hora (destravar_servidor_do_adb),
# sem esperar as tentativas de conexão. Derrubado (aqui ou na reconexão), a reconexão insiste até
# RECONEXOES_DEPOIS_DE_DERRUBAR vezes na mesma rodada, com uma pausa entre elas. Pedido do Rafael
# (05/11): evitar que a queda de 03/11 se repita e reconectar à força depois de derrubar.
PRAZO_DO_SERVIDOR_DO_ADB = 8
RECONEXOES_DEPOIS_DE_DERRUBAR = 3
PAUSA_ENTRE_RECONEXOES = 20
TAG_DA_DEPURACAO = "AdbDebuggingManager"
MOTIVOS_DA_QUEDA = (
    ("network disconnected", "o Wi-Fi caiu"),
    ("network change", "o celular trocou de ponto de Wi-Fi (outro roteador, repetidor ou a outra frequência)"),
    ("wifi disabled", "o Wi-Fi foi desligado"),
    ("bssid", "o Wi-Fi ficou sem o ponto de acesso"),
    ("not connected to any", "o celular ficou sem rede Wi-Fi"),
)
REINICIOU = "o celular reiniciou"
LIGACAO_PRESA = "a ligação do adb travou (a Depuração por Wi-Fi ficou ligada)"
LIGACAO_PRESA_NA_PORTA_FIXA = "a ligação do adb travou (a porta fixa ficou aberta)"
SEM_O_MOTIVO = "o Android não guardou o motivo (desligada à mão, ou o registro dele já foi renovado)"
# O registro do Android se renova em poucas horas, e numa queda longa o motivo some. Para ainda dar
# uma pista, a volta e o estado contam quantos pontos de Wi-Fi o celular enxerga com o mesmo nome
# da rede dele (ler_wifi, pelo "dumpsys wifi"): com mais de um (repetidor, roteador em malha, ou
# o 2,4 GHz e o 5 GHz com o mesmo nome), ele pode trocar de ponto. Só a faixa e os números saem
# daqui, nunca o nome da rede nem o endereço do ponto. Pedido do Rafael (01/11): DECISOES.md,
# Trabalho com o Claude.
FAIXAS_DO_WIFI = ((3000, "2,4 GHz"), (5925, "5 GHz"), (7200, "6 GHz"))
CONEXAO_DO_WIFI = re.compile(r'mWifiInfo SSID: "(?P<nome>[^"\n]*)"[^\n]*?Frequency: (?P<mhz>\d+) ?MHz')
# A força do sinal da conexão de agora (dBm: perto de -50 é forte; abaixo de uns -75, fraco).
SINAL_DO_WIFI = re.compile(r'mWifiInfo SSID: "[^"\n]*"[^\n]*?RSSI: (?P<rssi>-?\d+)')
PONTO = re.compile(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}")
# O ponto de Wi-Fi da conexão de agora (o endereço dele, só comparado aqui dentro).
PONTO_DA_CONEXAO = re.compile(r'mWifiInfo SSID: "[^"\n]*", BSSID: ((?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2})')
# Os pontos de Wi-Fi com o "Sempre permitir nesta rede" da Depuração por Wi-Fi (P383 1): o Android os guarda no keystore
# do adb, pelo endereço de cada ponto, e o "dumpsys adb" mostra o keystore por último, em texto ou no XML binário dos
# Androids novos. Só o endereço sozinho conta (a impressão digital da chave, antes dele, também tem dois-pontos): nem
# depois nem antes de outro par com dois-pontos. No XML binário, o byte logo depois do endereço pode ser um "3".
MARCA_DO_KEYSTORE = "keystore="
PONTO_SOZINHO = re.compile(r"(?<![0-9A-Fa-f])(?<![0-9A-Fa-f]{2}:)(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?!:[0-9A-Fa-f]{2})")
# A porta fixa que o adb do celular abre sozinho ao ligar (a propriedade do Android que o adbd lê no começo), e o
# contexto dela no SELinux, que diz quem pode mudá-la: só lidos, para saber se a porta fixa poderia voltar depois de
# reiniciar sem o ajudante.
PROPRIEDADE_DA_PORTA = "persist.adb.tcp.port"
CONTEXTO_DA_PROPRIEDADE = re.compile(r"u:object_r:([a-z0-9_]+):s0")
FREQUENCIA = re.compile(r"(?<![\d.:])(2[4-9]\d\d|[3-6]\d{3}|7[01]\d\d)(?![\d.])")
# A forma de uma linha da busca de redes quando nenhum ponto é achado (o formato do Android pode
# mudar): só o tipo de cada pedaço, nunca o nome da rede, o endereço ou os números.
TIPOS_DA_FORMA = ((re.compile(r"^(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2},?$"), "MAC"),
                  (re.compile(r"^-?\d+,?$"), "NUM"), (re.compile(r"^-?\d+\.\d+,?$"), "DEC"),
                  (re.compile(r"^-?\d+\("), "NUM(..)"), (re.compile(r"^-?\d+[A-Za-z]+,?$"), "NUM+unid"),
                  (re.compile(r"^\["), "[..]"))
# A lista que o Android recusa (permissão, comando desconhecido) só aparece como "deu erro".
ERRO_DA_LISTA = re.compile(r"exception|permission|denied|unknown command", re.IGNORECASE)
# Só estes rótulos aparecem na forma como são ("SSID:", "level=…"): outro pedaço com ":" ou "="
# pode ser parte do nome da rede e vira TXT.
ROTULOS_DA_FORMA = {"ssid", "bssid", "freq", "frequency", "level", "rssi", "flags", "capabilities", "age",
                    "timestamp", "ts", "dist", "distsd", "channelwidth", "centerfreq0", "centerfreq1",
                    "standard", "wifistandard", "band", "security", "type"}


def ler():
    return db.ler_config(CHAVE, {}) or {}


def _gravar(**campos):
    with db.conexao() as conexao:
        conexao.execute("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.atualizar_config(CHAVE, lambda dados: dados.update(campos))


def _agora():
    return datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")


def celulares_na_rede():
    """Os aparelhos Android da rede privada: [{"nome", "ip", "online"}]; [] se a rede não responde."""
    if shutil.which("tailscale") is None:
        return []
    r = av._rodar("tailscale", "status", "--json", timeout=30)
    if not av._ok(r):
        return []
    try:
        pares = (json.loads(r[1]).get("Peer") or {}).values()
    except ValueError:
        return []
    celulares = []
    for par in pares:
        if (par.get("OS") or "").lower() != "android":
            continue
        ip = next((ip for ip in par.get("TailscaleIPs") or [] if ":" not in ip), None)
        if ip:
            celulares.append({"nome": par.get("HostName") or ip, "ip": ip, "online": bool(par.get("Online"))})
    return sorted(celulares, key=lambda c: (not c["online"], c["nome"].lower()))


def interpretar_pareamento(texto):
    """
    O código (6 dígitos) e a porta (4 ou 5) que o Rafael copia da janela de
    pareamento, em qualquer ordem e com o IP junto ou não: (codigo, porta) ou None.
    """
    texto = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}", " ", texto or "")
    numeros = re.findall(r"\d+", texto)
    codigos = [n for n in numeros if len(n) == 6]
    portas = [n for n in numeros if 4 <= len(n) <= 5 and 1024 <= int(n) <= 65535]
    if len(codigos) != 1 or len(portas) != 1 or len(numeros) != 2:
        return None
    return codigos[0], int(portas[0])


def interpretar_porta(texto):
    """A porta da conexão ("41235" ou "192.168.0.5:41235"); None se não serve."""
    texto = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}", " ", texto or "")
    numeros = re.findall(r"\d+", texto)
    if len(numeros) != 1 or not 1024 <= int(numeros[0]) <= 65535:
        return None
    return int(numeros[0])


def _motivo(resultado):
    """Por que o adb falhou, em palavras simples (sem a saída crua, que traz o endereço)."""
    if resultado is None:
        return SEM_RESPOSTA_DO_ADB
    saida = resultado[1].lower()
    for trecho, motivo in (("wrong password", "o código não confere (ou a janela já fechou)"),
                           ("protocol fault", "o código não confere (ou a janela já fechou)"),
                           ("connection refused", "o celular recusou: a porta mudou ou a depuração está desligada"),
                           # Com a depuração ligada e a porta aberta, o celular não aceita mais o
                           # servidor: o pareamento venceu.
                           ("failed to authenticate", f"{MOTIVO_DO_PAREAMENTO}: {COMO_PAREAR}"),
                           ("timed out", "o celular não respondeu: confira o Tailscale e o Wi-Fi dele"),
                           ("no route", "o celular não respondeu: confira o Tailscale e o Wi-Fi dele"),
                           ("unreachable", "o celular não respondeu: confira o Tailscale e o Wi-Fi dele"),
                           ("unauthorized", "o celular ainda não autorizou este servidor"),
                           # A porta da depuração responde e o adb vê o celular "offline": o servidor
                           # do adb pode ter ficado preso (reconectar_sozinho o reinicia).
                           ("offline", "o adb vê o celular desligado (offline)"),
                           ("daemon", "o adb do servidor não respondeu")):
        if trecho in saida:
            return motivo
    if _ligacao_sem_aceite(resultado[1]):
        return f"{MOTIVO_DO_PAREAMENTO}: {COMO_PAREAR}"
    resumo = _resumo_do_adb(resultado[1])
    return f"o adb não conseguiu (tente de novo; o adb disse: {resumo})" if resumo else "o adb não conseguiu (tente de novo)"


def _ligacao_sem_aceite(saida):
    """
    O adb abriu a ligação, mas o celular não aceitou o servidor: "failed to connect to
    ENDEREÇO", sem o motivo do sistema. A ligação recusada ou sem resposta vem com ele (o
    endereço entre aspas e o motivo depois dos dois-pontos). Na Depuração por Wi-Fi é o
    pareamento vencido: o celular corta a ligação sem dizer por quê.
    """
    return any(re.fullmatch(r"failed to connect to [^'\s]+", linha.strip())
               for linha in str(saida or "").lower().splitlines())


def pede_pareamento(motivo):
    """O motivo de uma falha diz que só parear de novo resolve (nem a porta nem o Reconectar)?"""
    return MOTIVO_DO_PAREAMENTO in (motivo or "")


def _resumo_do_adb(saida):
    """
    A 1ª linha da saída do adb sem o endereço, a porta, os números e os nomes de serviço
    (adb-...): o motivo vai para o registro e o aviso, e o log do checkup é público.
    """
    linha = next((l.strip() for l in str(saida or "").splitlines() if l.strip()), "")
    linha = re.sub(r"\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?", "…", linha)
    linha = re.sub(r"adb-[\w.-]+", "…", linha)
    linha = re.sub(r"\d+", "#", linha)
    return re.sub(r"['\"`]", "", linha)[:80].strip()


def parear(ip, porta, codigo):
    """Pareia o servidor com o celular. (True, "") ou (False, motivo)."""
    if shutil.which("adb") is None:
        return False, "o adb não está instalado no servidor"
    r = av._rodar("adb", "pair", f"{ip}:{porta}", codigo, timeout=40)
    if av._ok(r) and "successfully paired" in r[1].lower():
        _gravar(ip=ip, pareado_em=_agora())
        return True, ""
    return False, _motivo(r)


# O pareamento pelo código QR (P149 2): o bot manda o QR, no formato que o Android lê na
# Depuração por Wi-Fi → Parear o dispositivo com um código QR, e o celular abre uma porta de
# pareamento. O QR foi feito para o celular achar o computador no mesmo Wi-Fi (mDNS), o que não
# passa pela rede privada: o servidor procura a porta nova pela rede privada, como no
# reconectar_sozinho, e pareia nela com a senha do QR. O código de 6 dígitos continua de reserva.
# A senha vale só para esse pareamento e nunca vai para o log nem para o banco.
# Decisão do Rafael: DECISOES.md, Shopee Vídeo.
ESPERA_DO_QR = 300
TENTATIVAS_POR_PORTA_DO_QR = 2
# Enquanto o pareamento pelo QR corre, a reconexão espera (reconectar_sozinho): o kill-server dela
# derrubaria o pareamento no meio. A marca (pareando_ate) vence sozinha, com folga além da espera,
# se o bot reiniciar no meio do pareamento.
FOLGA_DO_PAREAMENTO = 60
PAREANDO_PELO_QR = "o celular está sendo pareado pelo QR agora (a reconexão espera o fim do pareamento)"
LETRAS_DO_QR = string.ascii_letters + string.digits


def novo_qr():
    """O nome e a senha de um pareamento pelo QR e o texto do QR: (nome, senha, texto)."""
    nome = "robo-" + "".join(secrets.choice(LETRAS_DO_QR) for _ in range(8))
    senha = "".join(secrets.choice(LETRAS_DO_QR) for _ in range(12))
    return nome, senha, f"WIFI:T:ADB;S:{nome};P:{senha};;"


def imagem_do_qr(texto):
    """O QR em PNG (bytes), grande o bastante para a câmera do Motorola ler de outra tela."""
    import qrcode
    saida = io.BytesIO()
    qrcode.make(texto, box_size=12, border=4).save(saida, format="PNG")
    return saida.getvalue()


def parear_pelo_qr(ip, senha, ja_abertas=(), espera=ESPERA_DO_QR, relogio=time.monotonic, pausa=time.sleep,
                   avisar=lambda etapa, detalhe="": None):
    """
    Procura pela rede privada, por até `espera` segundos, a porta de pareamento que o celular abre
    depois de ler o QR (uma que não estava aberta antes, ja_abertas) e pareia nela com a senha do
    QR. Cada porta nova é tentada até TENTATIVAS_POR_PORTA_DO_QR vezes (a varredura às vezes a
    acha antes de ela aceitar). (True, "") ou (False, motivo). avisar(etapa, detalhe) conta o
    andamento ao painel: "procurando" (o celular ainda não abriu o pareamento), "pareando" (achou
    a porta nova; detalhe = o número da tentativa) e "falhou" (a tentativa não completou; detalhe
    = o motivo). Enquanto isso, a reconexão espera (pareando_ate).
    """
    if shutil.which("adb") is None:
        return False, "o adb não está instalado no servidor"
    ate = datetime.now(fuso_horario) + timedelta(seconds=espera + FOLGA_DO_PAREAMENTO)
    _gravar(pareando_ate=ate.strftime("%Y-%m-%d %H:%M:%S"))
    try:
        avisar("procurando")
        fim, tentadas, ultimo = relogio() + espera, {}, ""
        while relogio() < fim:
            for porta in portas_abertas(ip):
                if porta in ja_abertas or tentadas.get(porta, 0) >= TENTATIVAS_POR_PORTA_DO_QR:
                    continue
                tentadas[porta] = tentadas.get(porta, 0) + 1
                avisar("pareando", str(tentadas[porta]))
                ok, motivo = parear(ip, porta, senha)
                if ok:
                    return True, ""
                ultimo = motivo
                avisar("falhou", motivo)
            pausa(5)
    finally:
        _gravar(pareando_ate="")
    if ultimo:
        return False, f"o celular abriu a porta do pareamento, mas não pareou ({ultimo})"
    return False, ("não achei a porta do pareamento pela rede privada: o QR não foi lido a tempo, ou a porta não "
                   "respondeu")


def conectar(ip, porta):
    """
    Conecta o adb ao celular já pareado. (True, modelo) ou (False, motivo). Conectado pela porta
    da Depuração por Wi-Fi, passa à porta fixa (fixar_a_porta, P382 1).
    """
    ok, resultado = _conectar(ip, porta)
    if not ok or porta == PORTA_FIXA:
        return ok, resultado
    return fixar_a_porta(ip, porta, resultado)


def _conectar(ip, porta):
    """O conectar numa porta só, sem a porta fixa. (True, modelo) ou (False, motivo)."""
    if shutil.which("adb") is None:
        return False, "o adb não está instalado no servidor"
    endereco = f"{ip}:{porta}"
    r = av._rodar("adb", "connect", endereco, timeout=40)
    if not (av._ok(r) and "connected to" in r[1].lower()):
        return False, _motivo(r)
    estado = av._rodar("adb", "-s", endereco, "get-state", timeout=20)
    if not (av._ok(estado) and estado[1].strip() == "device"):
        return False, _motivo(estado)
    marca = av._rodar("adb", "-s", endereco, "shell", "getprop", "ro.product.manufacturer", timeout=20)
    modelo = av._rodar("adb", "-s", endereco, "shell", "getprop", "ro.product.model", timeout=20)
    versao = av._rodar("adb", "-s", endereco, "shell", "getprop", "ro.build.version.release", timeout=20)
    nome = " ".join(r[1].strip() for r in (marca, modelo) if av._ok(r)).strip() or "celular"
    if av._ok(versao):
        nome += f", Android {versao[1].strip()}"
    _gravar(ip=ip, porta=porta, modelo=nome, conectado_em=_agora())
    return True, nome


def pode_pedir_a_porta_fixa(agora=None):
    """A porta fixa pode ser pedida (o tcpip)? Não até NOVO_PEDIDO_DA_PORTA_FIXA depois da que não abriu."""
    try:
        falhou = datetime.strptime(ler().get("porta_fixa_falhou_em") or "", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return True
    return (agora or datetime.now(fuso_horario)).replace(tzinfo=None) - falhou >= NOVO_PEDIDO_DA_PORTA_FIXA


def fixar_a_porta(ip, porta, nome="celular", pausa=time.sleep, relogio=time.monotonic):
    """
    O adb conectado pela porta da Depuração por Wi-Fi (`porta`) passa à PORTA_FIXA (P382 1). Com a
    porta fixa já aberta (o adb do celular responde nela), só conecta: nada reinicia. Fechada, pede
    ao adb do celular que abra a porta fixa (o tcpip, que o reinicia e muda a porta da depuração) e
    conecta nela, se a última que não abriu já passou de NOVO_PEDIDO_DA_PORTA_FIXA. Na porta fixa, a
    Depuração USB fica ligada (ligar_a_depuracao_usb). Sem a porta fixa, volta à porta da depuração
    (a nova, se ela mudou: _de_volta_a_depuracao). (True, nome do celular) ou (False, motivo); o
    registro anota cada vez, só com palavras fixas.
    """
    sonda = adb_do_celular_responde(ip, PORTA_FIXA)
    if sonda is False:
        # Algo aceita a ligação na porta fixa e não responde como o adb: nada é pedido ao celular.
        registro_processos.registrar("shopee_video", PROCESSO_DA_PORTA_FIXA, "não usada",
                                     "a porta fixa aceita a ligação e não responde como o adb", ok=False)
        return True, nome
    if sonda is None:
        if not pode_pedir_a_porta_fixa():
            return True, nome
        r = av._rodar("adb", "-s", f"{ip}:{porta}", "tcpip", str(PORTA_FIXA), timeout=20)
        if not av._ok(r):
            return _sem_a_porta_fixa(ip, porta, nome, "o celular não aceitou o pedido da porta fixa", pausa)
        av._rodar("adb", "disconnect", f"{ip}:{porta}", timeout=10)
    ok, resultado = _esperar_a_porta_fixa(ip, pausa, relogio)
    if not ok:
        motivo = f"a porta fixa não conectou ({resultado})"
        if sonda:
            # Nada reiniciou: a conexão pela porta da depuração continua, e a porta fixa fica para a
            # próxima reconexão, sem esperar o prazo de um novo pedido.
            registro_processos.registrar("shopee_video", PROCESSO_DA_PORTA_FIXA, "não conectou", motivo, ok=False)
            return _de_volta_a_depuracao(ip, porta, nome)
        return _sem_a_porta_fixa(ip, porta, nome, motivo, pausa)
    usb = ligar_a_depuracao_usb(ip, pausa, relogio)
    _gravar(porta_fixa_em=_agora(), porta_fixa_falhou_em="")
    registro_processos.registrar("shopee_video", PROCESSO_DA_PORTA_FIXA, "ligada",
                                 f"{'já estava aberta' if sonda else 'aberta agora'}; depuração USB: {usb}", ok=True)
    return True, resultado


def _esperar_a_porta_fixa(ip, pausa=time.sleep, relogio=time.monotonic):
    """
    Conecta na porta fixa, tentando de novo até ESPERA_DA_PORTA_FIXA enquanto o adb do celular
    reinicia. Para na hora quando o celular não aceita o servidor: cada nova tentativa sem a chave
    aceita mostraria de novo, no celular, o pedido de permissão. (ok, nome ou motivo).
    """
    fim = relogio() + ESPERA_DA_PORTA_FIXA
    while True:
        ok, resultado = _conectar(ip, PORTA_FIXA)
        if ok or relogio() >= fim or pede_pareamento(resultado) or "não autorizou" in resultado:
            return ok, resultado
        av._rodar("adb", "disconnect", f"{ip}:{PORTA_FIXA}", timeout=10)
        pausa(PAUSA_DA_PORTA_FIXA)


def ligar_a_depuracao_usb(ip, pausa=time.sleep, relogio=time.monotonic):
    """
    A Depuração USB ligada no celular, pela porta fixa (P382 1): com ela desligada, o Android para o
    adb inteiro quando a Depuração por Wi-Fi desliga, e a porta fixa fecha junto. Ligá-la pode
    reiniciar o adb do celular, que volta na porta fixa. Devolve "já ligada", "ligada agora",
    "não ligou" ou "não lida".
    """
    alvo = f"{ip}:{PORTA_FIXA}"
    r = av._rodar("adb", "-s", alvo, "shell", "settings", "get", "global", DEPURACAO_USB, timeout=15)
    if not av._ok(r):
        return "não lida"
    if r[1].strip() == "1":
        return "já ligada"
    av._rodar("adb", "-s", alvo, "shell", "settings", "put", "global", DEPURACAO_USB, "1", timeout=15)
    pausa(PAUSA_DA_PORTA_FIXA)
    ok, _resultado = _esperar_a_porta_fixa(ip, pausa, relogio)
    confere = av._rodar("adb", "-s", alvo, "shell", "settings", "get", "global", DEPURACAO_USB, timeout=15) \
        if ok else None
    return "ligada agora" if av._ok(confere) and confere[1].strip() == "1" else "não ligou"


def _sem_a_porta_fixa(ip, porta, nome, motivo, pausa=time.sleep):
    """
    A porta fixa pedida não abriu: o pedido espera NOVO_PEDIDO_DA_PORTA_FIXA, o registro anota o
    motivo, e a conexão volta à porta da depuração (_de_volta_a_depuracao).
    """
    _gravar(porta_fixa_falhou_em=_agora())
    registro_processos.registrar("shopee_video", PROCESSO_DA_PORTA_FIXA, "não abriu", motivo, ok=False)
    return _de_volta_a_depuracao(ip, porta, nome)


def _de_volta_a_depuracao(ip, porta, nome):
    """
    A conexão pela porta da Depuração por Wi-Fi depois da porta fixa que não deu: a mesma porta, ou,
    com o adb do celular reiniciado pelo pedido da porta fixa, a nova que a depuração abriu.
    (True, nome do celular) ou (False, motivo).
    """
    estado = av._rodar("adb", "-s", f"{ip}:{porta}", "get-state", timeout=10)
    if av._ok(estado) and estado[1].strip() == "device":
        _gravar(ip=ip, porta=porta, conectado_em=_agora())
        return True, nome
    ok, resultado = _conectar(ip, porta)
    if ok:
        return True, resultado
    for nova in portas_abertas(ip):
        if nova == porta:
            continue
        ok, resultado = _conectar(ip, nova)
        if ok:
            return True, resultado
    return False, resultado


def _configuracao(alvo, chave):
    """Uma configuração global do Android lida pelo adb ("1", "0"...), ou None sem resposta. Só lê."""
    r = av._rodar("adb", "-s", alvo, "shell", "settings", "get", "global", chave, timeout=15)
    return r[1].strip() if av._ok(r) else None


def ajudante_com_a_permissao(alvo):
    """O ajudante está instalado e com a permissão de mudar a configuração (P383 1)? Só lê."""
    r = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "package", PACOTE_DO_AJUDANTE, timeout=30)
    return av._ok(r) and f"{PERMISSAO_DO_AJUDANTE}: granted=true" in r[1]


def armar_o_ajudante(alvo):
    """
    Manda ao ajudante o ARMAR (o mesmo do celular ligado): ele pede o aviso de cada Wi-Fi e liga a depuração. O aviso
    vai também ao app ainda parado (o -f 32 do Android): depois dele, o ajudante recebe o aviso do celular ligado.
    """
    r = av._rodar("adb", "-s", alvo, "shell", "am", "broadcast", "-f", "32", "-a", ACAO_DE_ARMAR, "-n",
                  RECEPTOR_DO_AJUDANTE, timeout=30)
    return av._ok(r) and "Broadcast completed" in r[1]


def _anotar_o_ajudante(ok, resultado, detalhe, chave="ajudante"):
    """Anota no registro e no banco o que aconteceu com o ajudante, só com palavras fixas. Devolve (ok, frase)."""
    registro_processos.registrar("shopee_video", PROCESSO_DO_AJUDANTE, resultado, detalhe, ok=ok)
    _gravar(**{chave: {"resultado": resultado, "detalhe": detalhe, "em": _agora()}})
    return ok, f"{resultado}: {detalhe}" if detalhe else resultado


def _motivo_da_instalacao(saida):
    """Por que o adb não instalou, em palavras fixas e com o código do Android (nunca a saída crua)."""
    if "INSTALL_FAILED_VERIFICATION_FAILURE" in saida:
        return "o Play Protect não deixou instalar"
    if "INSTALL_FAILED_ABORTED" in saida or "INSTALL_FAILED_USER_RESTRICTED" in saida:
        return "a instalação foi recusada no celular"
    codigo = re.search(r"INSTALL_[A-Z_]+", saida or "")
    return f"o adb não instalou ({codigo.group(0)})" if codigo else "o adb não instalou"


def _instalar_vigiando(alvo, apk, vigia=None, relogio=time.monotonic, pausa=time.sleep):
    """
    O adb install do ajudante, chamando vigia() de tempos em tempos enquanto ele roda (o explorar toca só nos
    BOTOES_DO_PLAY_PROTECT e devolve quantos toques deu). (instalou?, saída do adb, toques).
    """
    import subprocess
    processo = subprocess.Popen(["adb", "-s", alvo, "install", "-r", apk], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
    fim, toques = relogio() + ESPERA_DA_INSTALACAO, 0
    while processo.poll() is None and relogio() < fim:
        if vigia is not None and toques < TOQUES_NO_PLAY_PROTECT:
            toques += vigia() or 0
        pausa(2)
    if processo.poll() is None:
        processo.kill()
        return False, "a instalação não terminou no prazo", toques
    saida = processo.stdout.read() if processo.stdout else ""
    return processo.returncode == 0 and "Success" in saida, saida, toques


def ponto_de_agora_permitido(alvo):
    """
    O ponto de Wi-Fi da conexão de agora já permite a Depuração por Wi-Fi (o "Sempre permitir nesta rede", pelo
    keystore do dumpsys adb)? None sem a leitura. Só lê, e os endereços só são comparados aqui dentro.
    """
    wifi = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "wifi", timeout=30)
    adb = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "adb", timeout=30)
    agora = PONTO_DA_CONEXAO.search(wifi[1]) if av._ok(wifi) else None
    permitidos = interpretar_pontos_permitidos(adb[1]) if av._ok(adb) else None
    if not agora or permitidos is None:
        return None
    return agora.group(1).lower() in permitidos


def instalar_o_ajudante(vigia=None, apk=None, relogio=time.monotonic, pausa=time.sleep):
    """
    Instala o ajudante (P383 1) no celular conectado, dá a ele a permissão de mudar a configuração e o arma; só com a
    Depuração por Wi-Fi ligada ou o ponto de Wi-Fi de agora com ela permitida (ponto_de_agora_permitido). A versão
    assinada com outra chave (cada construção tem a sua) sai antes. (ok, frase só com palavras fixas)
    """
    apk = apk or ARQUIVO_DO_AJUDANTE
    alvo = endereco()
    if not alvo or shutil.which("adb") is None or not conectado():
        return _anotar_o_ajudante(False, "não instalado", "o celular não está conectado")
    if not os.path.exists(apk):
        return _anotar_o_ajudante(False, "não instalado", "o arquivo do ajudante não está no servidor")
    if _configuracao(alvo, DEPURACAO_POR_WIFI) != "1" and not ponto_de_agora_permitido(alvo):
        # Armado com ela desligada, o ajudante a ligaria na hora: num ponto de Wi-Fi que não a permite, o Android
        # mostraria o pedido de permissão no celular, por cima do que estiver na tela; num ponto que já a permite (o
        # "Sempre permitir nesta rede"), ela liga sem pedido.
        return _anotar_o_ajudante(False, "não instalado", "a instalação espera a Depuração por Wi-Fi ligada ou o "
                                  "ponto de Wi-Fi de agora com ela permitida")
    ok, saida, toques = _instalar_vigiando(alvo, apk, vigia, relogio, pausa)
    if not ok and "INSTALL_FAILED_UPDATE_INCOMPATIBLE" in saida:
        av._rodar("adb", "-s", alvo, "uninstall", PACOTE_DO_AJUDANTE, timeout=60)
        ok, saida, mais = _instalar_vigiando(alvo, apk, vigia, relogio, pausa)
        toques += mais
    if not ok:
        return _anotar_o_ajudante(False, "não instalado", _motivo_da_instalacao(saida))
    av._rodar("adb", "-s", alvo, "shell", "pm", "grant", PACOTE_DO_AJUDANTE, PERMISSAO_DO_AJUDANTE, timeout=30)
    if not ajudante_com_a_permissao(alvo):
        return _anotar_o_ajudante(False, "sem a permissão", "o Android não deu a permissão de mudar a configuração")
    armado = armar_o_ajudante(alvo)
    detalhe = ("com a permissão" + ("" if armado else "; o ARMAR não respondeu")
               + (f"; {toques} toque(s) no aviso do Play Protect" if toques else ""))
    return _anotar_o_ajudante(True, "instalado", detalhe)


def script_do_teste(arquivo=ARQUIVO_DO_TESTE_NO_CELULAR):
    """
    O teste do ajudante, para o shell do celular (P383 1): espera a conferência de antes do ajudante acabar
    (ESPERA_ANTES_DO_TESTE), desliga a Depuração por Wi-Fi, manda o ARMAR, espera o ajudante ligá-la de novo e, sem
    ele no prazo, a liga de volta; o resultado (uma das RESULTADOS_DO_TESTE) vai ao arquivo. Sem aspas simples: vai
    dentro delas.
    """
    ler = f"settings get global {DEPURACAO_POR_WIFI}"
    voltas = ESPERA_DO_AJUDANTE // 2
    return (
        f"sleep {ESPERA_ANTES_DO_TESTE}; rm -f {arquivo}; settings put global {DEPURACAO_POR_WIFI} 0; "
        f"sleep {PAUSA_DA_PORTA_FIXA}; "
        f'if [ "$({ler})" != 0 ]; then echo nao_desligou > {arquivo}; exit 0; fi; '
        f"am broadcast -f 32 -a {ACAO_DE_ARMAR} -n {RECEPTOR_DO_AJUDANTE} > /dev/null 2>&1; "
        f'i=0; while [ $i -lt {voltas} ] && [ "$({ler})" != 1 ]; do sleep 2; i=$((i+1)); done; '
        f'if [ "$({ler})" = 1 ]; then echo ajudante > {arquivo}; '
        f"else settings put global {DEPURACAO_POR_WIFI} 1; echo celular > {arquivo}; fi"
    )


def _resultado_do_teste(alvo):
    """O que o teste deixou no arquivo do celular ("" sem ele ou sem resposta). Só lê."""
    r = av._rodar("adb", "-s", alvo, "shell", "cat", ARQUIVO_DO_TESTE_NO_CELULAR, timeout=15)
    return r[1].strip() if av._ok(r) else ""


def testar_o_ajudante(relogio=time.monotonic, pausa=time.sleep):
    """
    Confere o ajudante sem reiniciar o celular (P383 1): o script_do_teste desliga a Depuração por Wi-Fi e confere que
    o ajudante a liga de novo. Só roda com a porta fixa, a Depuração USB e a Depuração por Wi-Fi ligadas: sem a USB,
    desligar a de Wi-Fi pararia o adb inteiro; e, ligada antes, a rede é uma que já permite a depuração (numa que não
    permite, o Android mostraria o pedido de permissão no celular). O script roda solto no celular (nohup), e o
    servidor só lê o resultado, reconectando pela porta fixa se a ligação cair. (ok, frase só com palavras fixas)
    """
    def anotar(ok, resultado, detalhe=""):
        return _anotar_o_ajudante(ok, resultado, detalhe, "ajudante_teste")

    alvo = endereco()
    if not alvo or ler().get("porta") != PORTA_FIXA or not conectado():
        return anotar(False, "não testado", "o teste só roda com o celular conectado pela porta fixa")
    if _configuracao(alvo, DEPURACAO_USB) != "1":
        return anotar(False, "não testado", "o teste só roda com a Depuração USB ligada")
    if _configuracao(alvo, DEPURACAO_POR_WIFI) != "1":
        return anotar(False, "não testado", "o teste só roda com a Depuração por Wi-Fi ligada nesta rede")
    if not ajudante_com_a_permissao(alvo):
        return anotar(False, "não testado", "o ajudante não está instalado com a permissão")
    av._rodar("adb", "-s", alvo, "shell", f"nohup sh -c '{script_do_teste()}' > /dev/null 2>&1 &", timeout=15)
    fim, resultado = relogio() + ESPERA_DO_TESTE, ""
    while resultado not in RESULTADOS_DO_TESTE and relogio() < fim:
        pausa(3)
        resultado = _resultado_do_teste(alvo) if conectado() else ""
    if resultado not in RESULTADOS_DO_TESTE:
        return anotar(False, "não testado", "o celular não deu o resultado do teste no prazo")
    av._rodar("adb", "-s", alvo, "shell", "rm", "-f", ARQUIVO_DO_TESTE_NO_CELULAR, timeout=15)
    ok, rotulo, detalhe = RESULTADOS_DO_TESTE[resultado]
    return anotar(ok, rotulo, detalhe)


def ajudante_agora(alvo):
    """O ajudante no celular conectado, em palavras fixas, para o estado do android.yml. Só lê."""
    r = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "package", PACOTE_DO_AJUDANTE, timeout=30)
    if not av._ok(r):
        return "não lido"
    if f"Package [{PACOTE_DO_AJUDANTE}]" not in r[1]:
        return "não instalado"
    return "com a permissão" if f"{PERMISSAO_DO_AJUDANTE}: granted=true" in r[1] else "sem a permissão"


# O celular novo ou restaurado de fábrica (P386 1, 12/12/2026): o Rafael faz só as 3 partes que o Android e as contas
# exigem (configurar o celular e o Wi-Fi; instalar e entrar na Shopee e no Tailscale; ligar o modo desenvolvedor e a
# Depuração por Wi-Fi e parear pelo QR do bot). O resto o servidor confere e liga sozinho a cada conexão, pelo adb e sem
# tocar na tela (preparar_o_celular): o Manter ativado, a opção do prazo do pareamento, a bateria sem restrição da
# Shopee e do Tailscale, a porta fixa com a Depuração USB (que o conectar já liga: fixar_a_porta) e o ajudante (o que
# falta instalar sai pelo explorar, que tem o vigia do aviso do Play Protect: AJUDANTE_PELO_EXPLORAR). O que ele fez e o
# que ficou com o Rafael vão ao privado (texto_do_preparo; fora do painel, avisar_o_preparo).
# Decisão do Rafael: DECISOES.md, Shopee Vídeo.
OPCAO_DO_MANTER_ATIVADO = "Manter ativado"
MANTER_ATIVADO = "7"
APPS_SEM_RESTRICAO = ((av.PACOTE_SHOPEE, "Shopee", "da Shopee"), ("com.tailscale.ipn", "Tailscale", "do Tailscale"))
LISTA_DE_EXCECAO = re.compile(r"^(?:user|system),(?P<pacote>[\w.]+),\d+\s*$", re.MULTILINE)
PROCESSO_DO_PREPARO = "celular: preparo"
AJUDANTE_PELO_EXPLORAR = "ajudante:instalar; ajudante:testar"
ITEM_DO_AJUDANTE = "Ajudante da depuração"
# Onde o Rafael liga à mão o que o servidor não conseguiu (o caminho no Motorola).
CAMINHOS_DO_PREPARO = {
    OPCAO_DO_MANTER_ATIVADO: "Opções do desenvolvedor → Manter ativado",
    OPCAO_DO_PRAZO: f"Opções do desenvolvedor → {OPCAO_DO_PRAZO}",
    "Depuração USB": "Opções do desenvolvedor → Depuração USB",
}
# Fora do painel (onde o Rafael está), o aviso do preparo sai só quando algo foi ligado agora ou falta, das 8h às 22h, e
# o mesmo aviso (os mesmos itens) só de novo depois de AVISO_DO_PREPARO_REPETE. O ajudante que falta é instalado pelo
# bot no Horário do Robô, uma tentativa a cada TENTATIVA_DO_AJUDANTE_REPETE (ajudante_por_instalar).
AVISO_DO_PREPARO_REPETE = timedelta(hours=24)
HORAS_DO_AVISO_DO_PREPARO = (8, 22)
TENTATIVA_DO_AJUDANTE_REPETE = timedelta(hours=24)


def _item(nome, estado, detalhe=""):
    """Um item do preparo: o nome, o estado ("ok" já estava, "agora" o servidor ligou agora, "falta") e o porquê."""
    return {"item": nome, "estado": estado, "detalhe": detalhe}


def _conferir_e_ligar(alvo, chave, valor, ligada):
    """
    Uma configuração global do Android conferida e, fora do jeito certo, ligada pelo adb e conferida de novo: "ok",
    "agora" ou "falta" (não ligou, ou não deu para ler). ligada(texto lido) diz se ela está como deve.
    """
    antes = _configuracao(alvo, chave)
    if antes is not None and ligada(antes):
        return "ok"
    av._rodar("adb", "-s", alvo, "shell", "settings", "put", "global", chave, valor, timeout=15)
    depois = _configuracao(alvo, chave)
    return "agora" if depois is not None and ligada(depois) else "falta"


def _manter_ativado_ligado(valor):
    """O Manter ativado está ligado? 0 ou vazio é desligado; os outros números, os carregadores em que a tela fica."""
    return valor.isdigit() and int(valor) > 0


def _sem_prazo(valor):
    """A opção do prazo do pareamento está ligada (o prazo 0 ou menos, sem corte)? Vazio é o prazo de 7 dias."""
    return bool(re.fullmatch(r"-?\d+", valor)) and int(valor) <= 0


def _app_instalado(alvo, pacote):
    """O app está instalado no celular? None sem a resposta do adb. Só lê."""
    r = av._rodar("adb", "-s", alvo, "shell", "pm", "path", pacote, timeout=20)
    if r is None:
        return None
    if "package:" in (r[1] or ""):
        return True
    return False if r[0] in (0, 1) and not (r[1] or "").strip() else None


def bateria_sem_restricao(alvo, pacote):
    """
    O app com a bateria "Sem restrições" (Configurações → Apps → o app → Bateria): na lista de exceção da economia de
    bateria do Android (o deviceidle) e sem o bloqueio do uso em segundo plano (o RUN_ANY_IN_BACKGROUND do appops). None
    sem a leitura. Só lê.
    """
    lista = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "deviceidle", "whitelist", timeout=20)
    uso = av._rodar("adb", "-s", alvo, "shell", "cmd", "appops", "get", pacote, "RUN_ANY_IN_BACKGROUND", timeout=20)
    if not av._ok(lista) or not av._ok(uso):
        return None
    na_lista = pacote in {achado.group("pacote") for achado in LISTA_DE_EXCECAO.finditer(lista[1])}
    bloqueado = any(palavra in uso[1].lower() for palavra in ("ignore", "deny"))
    return na_lista and not bloqueado


def _ligar_a_bateria(alvo, pacote):
    """A bateria sem restrição do app, ligada pelo adb e conferida: "ok", "agora" ou "falta"."""
    if bateria_sem_restricao(alvo, pacote):
        return "ok"
    av._rodar("adb", "-s", alvo, "shell", "cmd", "deviceidle", "whitelist", f"+{pacote}", timeout=20)
    av._rodar("adb", "-s", alvo, "shell", "cmd", "appops", "set", pacote, "RUN_ANY_IN_BACKGROUND", "allow",
              timeout=20)
    return "agora" if bateria_sem_restricao(alvo, pacote) else "falta"


def _itens_da_porta_fixa(dados, alvo):
    """A porta fixa e a Depuração USB (P382 1): o conectar já as liga; aqui a USB desligada é ligada de novo."""
    if dados.get("porta") != PORTA_FIXA:
        detalhe = ("não abriu; o servidor tenta de novo numa reconexão depois de 24 h"
                   if dados.get("porta_fixa_falhou_em") else "o servidor a abre na próxima conexão")
        return [_item("Porta fixa", "falta", detalhe)]
    if _configuracao(alvo, DEPURACAO_USB) == "1":
        usb = "ok"
    else:
        usb = {"ligada agora": "agora", "já ligada": "ok"}.get(ligar_a_depuracao_usb(dados.get("ip")), "falta")
    return [_item("Porta fixa", "ok"), _item("Depuração USB", usb)]


def _item_do_ajudante(alvo):
    """O ajudante (P383 1): o instalado sem a permissão ganha a permissão e é armado aqui; o que falta, o explorar instala."""
    estado = ajudante_agora(alvo)
    if estado == "sem a permissão":
        av._rodar("adb", "-s", alvo, "shell", "pm", "grant", PACOTE_DO_AJUDANTE, PERMISSAO_DO_AJUDANTE, timeout=30)
        if ajudante_com_a_permissao(alvo):
            armar_o_ajudante(alvo)
            return _item(ITEM_DO_AJUDANTE, "agora", "a permissão dada agora")
        return _item(ITEM_DO_AJUDANTE, "falta", "o Android não deu a permissão de mudar a configuração")
    if estado == "com a permissão":
        return _item(ITEM_DO_AJUDANTE, "ok")
    if estado == "não instalado":
        if os.path.exists(ARQUIVO_DO_AJUDANTE):
            return _item(ITEM_DO_AJUDANTE, "falta", "não instalado; o servidor o instala pelo explorar")
        return _item(ITEM_DO_AJUDANTE, "falta", "não instalado, e o arquivo dele não está no servidor")
    return _item(ITEM_DO_AJUDANTE, "falta", "não lido")


def preparar_o_celular(alvo=None):
    """
    O preparo do celular a cada conexão (P386 1): confere e liga pelo adb, sem tocar na tela, o Manter ativado, a opção
    do prazo do pareamento, a bateria sem restrição da Shopee e do Tailscale, a Depuração USB e a permissão do ajudante
    instalado, e diz como estão a porta fixa e o ajudante. O ajudante que falta instalar não é instalado aqui: a
    instalação precisa do vigia do aviso do Play Protect, que só o explorar tem (AJUDANTE_PELO_EXPLORAR). Guarda o
    resultado no banco (preparo, com ajudante_falta) e anota no registro, só com palavras fixas. None sem o celular.
    """
    alvo = alvo or endereco()
    if not alvo or shutil.which("adb") is None or not conectado():
        return None
    itens = [_item(OPCAO_DO_MANTER_ATIVADO, _conferir_e_ligar(alvo, CONFIG_DA_TELA_ACESA, MANTER_ATIVADO,
                                                              _manter_ativado_ligado)),
             _item(OPCAO_DO_PRAZO, _conferir_e_ligar(alvo, CONFIG_DO_PRAZO, "0", _sem_prazo))]
    for pacote, nome, de in APPS_SEM_RESTRICAO:
        rotulo = f"Bateria sem restrição {de}"
        if _app_instalado(alvo, pacote) is False:
            itens.append(_item(rotulo, "falta", f"o app {de.split()[-1]} não está instalado"))
        else:
            itens.append(_item(rotulo, _ligar_a_bateria(alvo, pacote)))
    itens += _itens_da_porta_fixa(ler(), alvo)
    ajudante = _item_do_ajudante(alvo)
    itens.append(ajudante)
    relatorio = {"em": _agora(), "itens": itens,
                 "ajudante_falta": ajudante["detalhe"].endswith("o servidor o instala pelo explorar")}
    _gravar(preparo=relatorio)
    agora_ligados = [i["item"] for i in itens if i["estado"] == "agora"]
    faltando = [i["item"] for i in itens if i["estado"] == "falta"]
    detalhe = f"{len(agora_ligados)} ligado(s) agora; faltando: {', '.join(faltando) or 'nada'}"
    registro_processos.registrar("shopee_video", PROCESSO_DO_PREPARO, "falta algo" if faltando else "tudo pronto",
                                 detalhe, ok=not faltando)
    return relatorio


def _o_que_fica_com_ele(item):
    """O que o Rafael faz no item que ficou faltando, em palavras simples; "" quando o servidor resolve sozinho."""
    nome, detalhe = item["item"], item["detalhe"]
    if nome.startswith("Bateria sem restrição"):
        app = nome.split()[-1]
        if "não está instalado" in detalhe:
            return f"instalar o {app} e entrar nele"
        return f"ligar à mão: Configurações → Apps → {app} → Bateria → Sem restrições"
    if nome in CAMINHOS_DO_PREPARO:
        return f"ligar à mão: {CAMINHOS_DO_PREPARO[nome]}"
    if nome == ITEM_DO_AJUDANTE and "arquivo" in detalhe:
        return "nada: o Claude refaz o arquivo do ajudante pelo android.yml"
    return ""


def texto_do_preparo(relatorio, cabecalho="🧰 <b>Celular do robô: o preparo da conexão</b> (P386 1)"):
    """
    O aviso do preparo (P386 1), em HTML: um ✅ em cada item pronto (o que o servidor ligou agora diz isso), um ⚠️ no
    que falta, com o porquê, e, no fim, o que fica com o Rafael (ou que está tudo pronto).
    """
    from html import escape
    linhas = [cabecalho, ""]
    for item in relatorio.get("itens") or []:
        marca = "⚠️" if item["estado"] == "falta" else "✅"
        agora = " (liguei agora)" if item["estado"] == "agora" and not item["detalhe"] else ""
        detalhe = f": {escape(item['detalhe'])}" if item["detalhe"] else ""
        linhas.append(f"{marca} {escape(item['item'])}{agora}{detalhe}")
    com_ele = [f"• {escape(acao)}" for acao in (_o_que_fica_com_ele(i) for i in relatorio.get("itens") or []
                                                 if i["estado"] == "falta") if acao]
    if com_ele:
        linhas += ["", "<b>Fica com você:</b>", *com_ele]
    elif any(i["estado"] == "falta" for i in relatorio.get("itens") or []):
        linhas += ["", "O que falta o servidor resolve sozinho; nada fica com você."]
    else:
        linhas += ["", "Tudo pronto: o robô consegue usar o celular."]
    return "\n".join(linhas)


def _hora_do_banco(texto):
    try:
        return datetime.strptime(texto or "", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def avisar_o_preparo(relatorio, agora=None, mandar=None):
    """
    O aviso do preparo numa conexão fora do painel (P386 1): só quando algo foi ligado agora ou falta, das 8h às 22h, e
    o mesmo aviso (os mesmos itens) só de novo depois de AVISO_DO_PREPARO_REPETE. mandar(texto) manda ao privado (o
    avisar_rafael). Devolve True se mandou.
    """
    mudou = sorted((i["item"], i["estado"]) for i in (relatorio or {}).get("itens") or [] if i["estado"] != "ok")
    agora = agora or datetime.now(fuso_horario)
    if not mudou or not HORAS_DO_AVISO_DO_PREPARO[0] <= agora.hour < HORAS_DO_AVISO_DO_PREPARO[1]:
        return False
    assinatura = json.dumps(mudou, ensure_ascii=False)
    ultimo = ler().get("preparo_avisado") or {}
    quando = _hora_do_banco(ultimo.get("em"))
    if ultimo.get("assinatura") == assinatura and quando and \
            agora.replace(tzinfo=None) - quando < AVISO_DO_PREPARO_REPETE:
        return False
    ok = (mandar or mandar_html)(texto_do_preparo(relatorio))
    if ok:
        _gravar(preparo_avisado={"assinatura": assinatura, "em": agora.strftime("%Y-%m-%d %H:%M:%S")})
    return ok


def mandar_html(texto):
    """Manda o texto em HTML ao privado do Rafael (o avisar_rafael). True se o Telegram aceitou; nunca levanta."""
    try:
        import avisar_rafael
        return bool(avisar_rafael.mandar_texto(texto, html=True))
    except Exception:
        return False


def marcar_o_ajudante_instalado(relatorio):
    """
    O relatório do preparo feito logo depois de o explorar instalar e testar o ajudante: o item dele diz "instalado
    agora", com o resultado do teste (P383 1); com o teste que falhou, fica como falta. Devolve o relatório.
    """
    teste = ler().get("ajudante_teste") or {}
    for item in relatorio.get("itens") or []:
        if item["item"] != ITEM_DO_AJUDANTE or item["estado"] == "falta":
            continue
        if teste.get("resultado") == "teste ok":
            item.update(estado="agora", detalhe="instalado e testado agora: ele liga a Depuração por Wi-Fi sozinho")
        else:
            resultado = teste.get("resultado") or "sem o resultado"
            item.update(estado="falta", detalhe=f"instalado, mas o teste não passou ({resultado}); o Claude vê o porquê")
    return relatorio


def preparar_depois_da_conexao(avisar=True):
    """
    O preparo (P386 1) depois de uma conexão que o reconectar_sozinho refez: um erro aqui nunca derruba a conexão. Com
    avisar, o aviso de fora do painel (avisar_o_preparo). Devolve o relatório, ou None.
    """
    try:
        relatorio = preparar_o_celular()
        if avisar and relatorio:
            avisar_o_preparo(relatorio)
        return relatorio
    except Exception as e:
        registro_processos.registrar("shopee_video", PROCESSO_DO_PREPARO, "não rodou", type(e).__name__, ok=False)
        return None


def ajudante_por_instalar(agora=None):
    """
    O ajudante falta (o último preparo o viu faltando, com o arquivo no servidor) e a última tentativa de instalá-lo
    pelo explorar passou de TENTATIVA_DO_AJUDANTE_REPETE? Só lê o banco.
    """
    dados = ler()
    if not (dados.get("preparo") or {}).get("ajudante_falta"):
        return False
    tentou = _hora_do_banco(dados.get("ajudante_tentado_em"))
    agora = (agora or datetime.now(fuso_horario)).replace(tzinfo=None)
    return tentou is None or agora - tentou >= TENTATIVA_DO_AJUDANTE_REPETE


def anotar_a_tentativa_do_ajudante(agora=None):
    """Guarda a hora da tentativa de instalar o ajudante pelo explorar (ajudante_por_instalar)."""
    _gravar(ajudante_tentado_em=(agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S"))

def endereco():
    """O "ip:porta" do adb do celular, se já conectou uma vez; None se não."""
    dados = ler()
    return f"{dados['ip']}:{dados['porta']}" if dados.get("ip") and dados.get("porta") else None


def conectado():
    """O adb fala com o celular agora? Quando fala, guarda a hora (visto_em, para o motivo_da_queda)."""
    alvo = endereco()
    if not alvo or shutil.which("adb") is None:
        return False
    # Prazo curto: a tela do celular no bot espera esta resposta.
    av._rodar("adb", "connect", alvo, timeout=10)
    r = av._rodar("adb", "-s", alvo, "get-state", timeout=10)
    ligado = av._ok(r) and r[1].strip() == "device"
    if ligado:
        _gravar(visto_em=_agora())
    return ligado


# Os painéis não fazem o Rafael esperar o adb do celular travado: cada pergunta a ele espera o
# prazo inteiro, e o Robô Automático 🤖 e o Celular do Robô 📱 demoravam a abrir (vídeo do Rafael
# de 04/11/2026). Com a ligação falhando há menos disto e o celular não visto depois, eles mostram
# "desconectado" sem perguntar; o robô tenta reconectar a cada rodada, e o Reconectar Celular 🔄
# sempre pergunta.
FALHA_RECENTE = timedelta(minutes=20)


def conectado_no_painel(agora=None):
    """O conectado() dos painéis, sem perguntar ao adb quando a ligação falhou há pouco (FALHA_RECENTE)."""
    dados = ler()
    momento = (agora or datetime.now(fuso_horario)).replace(tzinfo=None)
    limite = (momento - FALHA_RECENTE).strftime("%Y-%m-%d %H:%M:%S")
    visto = dados.get("visto_em") or ""
    if any(quando and quando > visto and quando >= limite
           for quando in (dados.get("falha_em"), dados.get("sem_resposta_em"))):
        return False
    ligado = conectado()
    if not ligado:
        _gravar(sem_resposta_em=momento.strftime("%Y-%m-%d %H:%M:%S"))
    return ligado


def portas_abertas(ip, portas=PORTAS_DA_DEPURACAO, prazo=0.5, juntas=400):
    """As portas TCP abertas do celular, testadas em paralelo pela rede privada (uns 30 s)."""
    async def testar(porta, limite):
        async with limite:
            try:
                _, escritor = await asyncio.wait_for(asyncio.open_connection(ip, porta), prazo)
            except (OSError, asyncio.TimeoutError):
                return None
            escritor.close()
            return porta

    async def todas():
        limite = asyncio.Semaphore(juntas)
        return [p for p in await asyncio.gather(*(testar(p, limite) for p in portas)) if p]

    return asyncio.run(todas())


def porta_responde(ip, porta):
    """A porta aceita conexão agora, conferida sozinha e com mais tempo que na varredura?"""
    return porta in portas_abertas(ip, [porta], prazo=PRAZO_DA_PORTA_GUARDADA)


def _pacote(comando, arg0, arg1, dados=b""):
    """Uma mensagem do adb: o comando (4 letras), os dois números, o tamanho, a soma dos bytes e a marca."""
    numero = int.from_bytes(comando, "little")
    return struct.pack("<6I", numero, arg0, arg1, len(dados), sum(dados), numero ^ 0xFFFFFFFF) + dados


def _pacote_de_conexao():
    """O CNXN com que o adb abre a ligação: versão, tamanho máximo e "host::"."""
    return _pacote(b"CNXN", 0x01000001, 256 * 1024, b"host::\x00")


def _ler(ligacao, tamanho):
    """Até `tamanho` bytes da ligação (menos, se ela fechar antes)."""
    lido = b""
    while len(lido) < tamanho:
        pedaco = ligacao.recv(tamanho - len(lido))
        if not pedaco:
            break
        lido += pedaco
    return lido


def adb_do_celular_responde(ip, porta, prazo=PRAZO_DO_ADB_DO_CELULAR):
    """
    O adb do celular responde na porta? True: respondeu como o adb (RESPOSTAS_DO_ADB);
    False: a porta aceitou a ligação e nada respondeu (ou respondeu outra coisa); None: a
    porta não aceitou. Só lê o começo da resposta e fecha: não conecta o adb nem pede nada.
    """
    try:
        ligacao = socket.create_connection((ip, porta), timeout=prazo)
    except OSError:
        return None
    with ligacao:
        try:
            ligacao.sendall(_pacote_de_conexao())
            resposta = _ler(ligacao, 4)
        except OSError:
            return False
    return resposta in RESPOSTAS_DO_ADB


def certificado_do_celular_chega(ip, porta, prazo=PRAZO_DO_CERTIFICADO):
    """
    Na parte cifrada do adb (depois do STLS), o certificado do celular chega ao servidor? True:
    chegou (e o servidor, que não o conhece, recusa: nada é conectado nem muda no celular); False:
    não chegou no prazo (os pacotes grandes se perdem no caminho); None: sem a parte cifrada (a
    porta não aceitou, o celular não pediu o STLS ou cortou a ligação). A conferência do
    certificado fica ligada: é a recusa dela que mostra que ele chegou.
    """
    import ssl
    try:
        ligacao = socket.create_connection((ip, porta), timeout=prazo)
    except OSError:
        return None
    with ligacao:
        try:
            ligacao.sendall(_pacote_de_conexao())
            if _ler(ligacao, 24)[:4] != b"STLS":
                return None
            ligacao.sendall(_pacote(b"STLS", 0x01000000, 0))
        except OSError:
            return None
        try:
            with ssl.create_default_context().wrap_socket(ligacao, server_hostname="celular-do-robo"):
                return True
        except ssl.SSLCertVerificationError:
            return True
        except TimeoutError:
            return False
        except OSError:
            return None


def caminho_ate_o_celular(ip):
    """Como o Tailscale chega ao celular: "direto, N ms", "pelo relay, N ms" ou "sem resposta"."""
    r = av._rodar("tailscale", "ping", "-c", "3", "--timeout", "5s", ip, timeout=30)
    pongs = [linha for linha in (r[1] if r else "").splitlines() if linha.startswith("pong")]
    if not pongs:
        return "sem resposta"
    tempo = re.search(r" in (\d+(?:\.\d+)?) ?ms", pongs[-1])
    caminho = "pelo relay" if "via DERP" in pongs[-1] else "direto"
    return f"{caminho}, {round(float(tempo.group(1)))} ms" if tempo else caminho


def ping_ao_celular(ip, tamanho):
    """Quantos dos PINGS pings de `tamanho` bytes, sem fragmentar, o celular respondeu; None sem o ping."""
    if shutil.which("ping") is None:
        return None
    r = av._rodar("ping", "-n", "-q", "-c", str(PINGS), "-W", "2", "-M", "do", "-s", str(tamanho), ip,
                  timeout=PINGS * 3 + 5)
    recebidos = re.search(r"(\d+) (?:packets )?received", r[1]) if r else None
    return int(recebidos.group(1)) if recebidos else None


def rede_ate_o_celular(ip, porta_do_adb):
    """O caminho da rede privada até o celular, em uma linha só com estados e números."""
    pings = [ping_ao_celular(ip, tamanho) for tamanho in TAMANHOS_DO_PING]
    ping = ("ping: sem o ping no servidor" if None in pings
            else f"ping pequeno: {pings[0]} de {PINGS}, grande: {pings[1]} de {PINGS}")
    chega = certificado_do_celular_chega(ip, porta_do_adb) if porta_do_adb else None
    certificado = {True: "chega", False: "não chega (os pacotes grandes se perdem no caminho)",
                   None: "não testado"}[chega]
    return f"caminho: {caminho_ate_o_celular(ip)} | {ping} | certificado do celular: {certificado}"


def _grupo_do_processo(pid):
    """O grupo do systemd (cgroup) do processo; "" se não deu para ler."""
    try:
        with open(f"/proc/{pid}/cgroup", encoding="utf-8") as arquivo:
            return arquivo.read()
    except OSError:
        return ""


def adb_do_servidor():
    """
    O servidor do adb rodando agora (o processo "fork-server"): (há quantos segundos ele roda,
    quem o iniciou, pelo grupo do systemd: DONOS_DO_ADB) ou None. Só estados e números.
    """
    r = av._rodar("ps", "-C", "adb", "-o", "pid=,etimes=,args=", timeout=10)
    for linha in (r[1] if av._ok(r) else "").splitlines():
        partes = linha.split(None, 2)
        if len(partes) == 3 and partes[0].isdigit() and partes[1].isdigit() and "fork-server" in partes[2]:
            grupo = _grupo_do_processo(partes[0])
            return int(partes[1]), next((dono for trecho, dono in DONOS_DO_ADB if trecho in grupo), "outro")
    return None


def anotar_adb_travado(travado, voltou, agora=None):
    """Anota no registro o adb do servidor derrubado à força (PROCESSO_DO_ADB_TRAVADO), e se o celular voltou."""
    detalhe = (f"rodava há {_duracao(travado[0])}, iniciado por {travado[1]}" if travado
               else "o processo do servidor do adb não foi achado")
    registro_processos.registrar("shopee_video", PROCESSO_DO_ADB_TRAVADO, "voltou" if voltou else "não voltou",
                                 detalhe, ok=voltou, agora=agora)
    _gravar(adb_derrubado_em=_agora())


def destravar_servidor_do_adb():
    """
    Confere o servidor do adb com uma pergunta simples (a lista de aparelhos); sem resposta em
    PRAZO_DO_SERVIDOR_DO_ADB, ele travou: é derrubado à força (as chaves do pareamento ficam), e o
    próximo comando do adb sobe um novo. (derrubou?, o que adb_do_servidor viu dele).
    """
    if shutil.which("adb") is None or av._rodar("adb", "devices", timeout=PRAZO_DO_SERVIDOR_DO_ADB) is not None:
        return False, None
    travado = adb_do_servidor()
    av._rodar("pkill", "-KILL", "-x", "adb", timeout=10)
    _gravar(adb_derrubado_em=_agora())
    return True, travado


def pareando_agora():
    """O pareamento pelo QR está correndo agora (pareando_ate)? Enquanto isso, ninguém mexe no adb."""
    return (ler().get("pareando_ate") or "") > _agora()


def reconectar_sozinho(preparar=True, avisar=True):
    """
    Reconecta sem o Rafael mandar a porta: primeiro a porta guardada, refazendo a conexão
    do adb (ela pode ficar presa com o celular e a depuração ligados); se não der, procura
    a porta nova da Depuração por Wi-Fi no celular, pela rede privada, e conecta nela.
    Só a depuração desligada, o celular fora da rede, o pareamento vencido ou o adb do
    celular travado (adb_do_celular_responde: aí só reiniciar o celular resolve) impedem.
    (True, modelo) ou (False, motivo em palavras simples, que diz se a porta da depuração
    respondia e se é preciso parear de novo: pede_pareamento). Na volta, anota por que o
    celular tinha saído (anotar_motivo_da_queda) e, com preparar, confere e liga o que faltar
    no celular (preparar_depois_da_conexao, P386 1; avisar: o aviso de fora do painel).
    O painel prepara do jeito dele (preparar=False), com o aviso na conversa.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    if conectado():
        return True, ler().get("modelo") or "celular"
    if pareando_agora():
        return False, PAREANDO_PELO_QR
    inicio = _agora()
    derrubou, travado = destravar_servidor_do_adb()
    visto_em, porta_antes = ler().get("visto_em"), ler().get("porta")
    ok, resultado, mesma_porta = _reconectar()
    # Com o adb do servidor derrubado à força (aqui ou dentro da reconexão), a reconexão insiste
    # na mesma rodada, sem esperar a próxima.
    tentativas = 1
    while not ok and tentativas < RECONEXOES_DEPOIS_DE_DERRUBAR and (ler().get("adb_derrubado_em") or "") >= inicio:
        time.sleep(PAUSA_ENTRE_RECONEXOES)
        tentativas += 1
        ok, resultado, mesma_porta = _reconectar()
    if derrubou:
        anotar_adb_travado(travado, ok)
    if ok:
        anotar_motivo_da_queda(visto_em, mesma_porta, na_porta_fixa=porta_antes == PORTA_FIXA)
        _gravar(falha="", falha_em="")
        if preparar:
            preparar_depois_da_conexao(avisar)
    else:
        # O porquê da última reconexão que falhou (o motivo em palavras simples, sem o endereço)
        # fica para o estado do android.yml e para o alertas.py: na suspensão o robô não pausa sem
        # o celular (pedido do Rafael), e só a falha do servidor vira aviso (P155 1).
        _gravar(falha=resultado, falha_em=_agora())
    return ok, resultado


# O começo do motivo da reconexão que falhou com o Motorola na rede privada e a Depuração por Wi-Fi
# dele respondendo: a falha é do servidor (ou do pareamento), não do celular. Na suspensão, ela é a
# única queda que vira aviso ao Rafael (alertas.py, que guarda o mesmo texto; P155 1).
DEPURACAO_RESPONDE = "a Depuração por Wi-Fi responde"
# O motivo da reconexão que falhou sem nenhuma porta do adb aberta no celular: nem a da depuração nem a fixa
# (P382 1). Só o Rafael resolve, ligando a Depuração por Wi-Fi (o checkup o põe em "Esperando o Rafael").
DEPURACAO_DESLIGADA = "a Depuração por Wi-Fi está desligada no celular (nenhuma porta dela aberta)"


def _reconectar():
    """Os passos do reconectar_sozinho: (ok, modelo ou motivo, voltou na mesma porta?)."""
    dados = ler()
    if not dados.get("pareado_em") or not dados.get("ip"):
        return False, "o celular ainda não foi pareado com o servidor", False
    if shutil.which("adb") is None:
        return False, "o adb não está instalado no servidor", False
    rede = {c["ip"]: c for c in celulares_na_rede()}
    if not rede.get(dados["ip"], {}).get("online"):
        return False, "o celular não está na rede privada (Tailscale desligado ou celular sem internet)", False
    motivos = []
    if dados.get("porta"):
        # A conexão sem fio do adb pode ficar presa ("offline") com a depuração ligada: o
        # "adb connect" diz que já está conectado e nada responde. Desfazer e refazer resolve.
        av._rodar("adb", "disconnect", endereco(), timeout=10)
        ok, resultado = conectar(dados["ip"], dados["porta"])
        if ok:
            return True, resultado, True
        motivos.append(resultado)
    if dados.get("porta") != PORTA_FIXA and adb_do_celular_responde(dados["ip"], PORTA_FIXA):
        # A porta fixa fica aberta com a Depuração por Wi-Fi desligada pela troca de ponto (P382 1):
        # mesmo com outra porta guardada, ela vem antes da procura, quando o adb do celular responde nela.
        ok, resultado = conectar(dados["ip"], PORTA_FIXA)
        if ok:
            return True, resultado, False
        motivos.append(resultado)
    abertas = portas_abertas(dados["ip"])
    if dados.get("porta") and dados["porta"] not in abertas and porta_responde(dados["ip"], dados["porta"]):
        # A varredura de todas as portas, com o prazo curto, pode perder a porta pela rede privada
        # (04/11/2026: a guardada respondia no estado e não na rodada, e o robô dizia "desligada"
        # sem tentar reiniciar o adb). A guardada é conferida sozinha, com mais tempo.
        abertas = [dados["porta"], *abertas]
    for porta in abertas:
        if porta == dados.get("porta"):
            continue
        ok, resultado = conectar(dados["ip"], porta)
        if ok:
            return True, resultado, False
        motivos.append(resultado)
    # A porta aceita a ligação e o adb não conecta: com o adb do celular calado em todas as
    # portas abertas, quem travou foi ele, e só reiniciar o celular resolve.
    sondas = {porta: adb_do_celular_responde(dados["ip"], porta) for porta in abertas}
    if sondas and all(sonda is False for sonda in sondas.values()):
        return False, ADB_DO_CELULAR_TRAVADO, False
    # A porta nova (a depuração foi desligada e ligada) também não aceita o servidor: não é a
    # porta, é o pareamento.
    vencido = next((m for m in motivos if pede_pareamento(m)), None)
    guardada = dados["porta"] if dados.get("porta") in abertas else None
    novas = [porta for porta, sonda in sondas.items() if sonda and porta != guardada]
    if guardada or (novas and not vencido):
        # A porta da depuração responde e o adb não conecta: o servidor do adb pode ter ficado
        # preso. Reiniciá-lo (as chaves do pareamento ficam) e tentar de novo uma vez, antes de
        # pedir o pareamento: na porta guardada e na nova em que o adb do celular responde.
        av._rodar("adb", "kill-server", timeout=20)
        alvos = ([guardada] if guardada else []) + novas
        for porta in alvos:
            ok, resultado = conectar(dados["ip"], porta)
            if ok:
                return True, resultado, porta == guardada
        if resultado == SEM_RESPOSTA_DO_ADB:
            # Nem assim o adb respondeu: o servidor dele pode ter travado de um jeito que o
            # kill-server não derruba. Derrubado à força (as chaves do pareamento ficam), mais
            # uma tentativa, e o registro anota quem o tinha iniciado (anotar_adb_travado).
            travado = adb_do_servidor()
            av._rodar("pkill", "-KILL", "-x", "adb", timeout=10)
            for porta in alvos:
                ok, resultado = conectar(dados["ip"], porta)
                if ok:
                    anotar_adb_travado(travado, True)
                    return True, resultado, porta == guardada
            anotar_adb_travado(travado, False)
        if pede_pareamento(resultado):
            return False, f"{DEPURACAO_RESPONDE}, mas {resultado}", False
        return False, (f"{DEPURACAO_RESPONDE} no celular, mas o adb não conecta ({resultado}); "
                       "se continuar, parear de novo pelo Celular do Robô"), False
    if vencido:
        return False, f"{DEPURACAO_RESPONDE}, mas {vencido}", False
    if abertas:
        return False, (f"o celular tem {len(abertas)} porta(s) aberta(s), mas nenhuma é a da Depuração por Wi-Fi; "
                       "se ela estiver ligada, parear de novo pelo Celular do Robô"), False
    return False, DEPURACAO_DESLIGADA, False


def ligado_ha():
    """Há quantos segundos o celular está ligado (desde que ligou pela última vez); None sem resposta."""
    alvo = endereco()
    r = av._rodar("adb", "-s", alvo, "shell", "cat", "/proc/uptime", timeout=15) if alvo else None
    if not av._ok(r):
        return None
    try:
        return float(r[1].split()[0])
    except (ValueError, IndexError):
        return None


def _faixa(mhz):
    return next((nome for limite, nome in FAIXAS_DO_WIFI if mhz < limite), "outra faixa")


def _linhas_da_busca(saida):
    """As linhas das buscas de redes do "dumpsys wifi": depois de "Latest scan results", até a linha em branco."""
    linhas, dentro = [], False
    for linha in (saida or "").splitlines():
        if "latest scan results" in linha.casefold():
            dentro = True
        elif dentro and not linha.strip():
            dentro = False
        elif dentro:
            linhas.append(linha)
    return linhas


def _forma(linha):
    """A forma de uma linha, pedaço por pedaço: o tipo (MAC, NUM...), o rótulo conhecido ("SSID:") ou TXT."""
    partes = []
    for pedaco in linha.split():
        tipo = next((nome for rx, nome in TIPOS_DA_FORMA if rx.match(pedaco)), None)
        if not tipo:
            rotulo = re.fullmatch(r"([A-Za-z_]+)([:=])(.*)", pedaco)
            conhecido = rotulo and rotulo.group(1).casefold() in ROTULOS_DA_FORMA
            tipo = (rotulo.group(1) + rotulo.group(2) + ("…" if rotulo.group(3) else "")) if conhecido else "TXT"
        partes.append(tipo)
    return " ".join(partes)


def interpretar_pontos_permitidos(saida):
    """
    Os endereços dos pontos de Wi-Fi em que a Depuração por Wi-Fi é permitida, do texto do "dumpsys adb" (o keystore,
    MARCA_DO_KEYSTORE); None sem o keystore. Os endereços só são comparados aqui dentro.
    """
    if not saida or MARCA_DO_KEYSTORE not in saida:
        return None
    return {ponto.lower() for ponto in PONTO_SOZINHO.findall(saida.split(MARCA_DO_KEYSTORE, 1)[1])}


def interpretar_wifi(saida, lista="", permitidos=None):
    """
    A rede do celular no texto do "dumpsys wifi": {"faixa", "pontos", "por_faixa"}, com a faixa
    da conexão de agora e os pontos (endereços diferentes) da última busca de redes que têm o
    mesmo nome da rede dele; None sem a conexão. A busca vem do próprio dumpsys ("Latest scan
    results") e de lista, a saída do "cmd wifi list-scan-results" (o Motorola não põe a busca
    no dumpsys). O nome da rede só é comparado aqui dentro. Sem nenhum ponto, "forma" diz como
    eram as linhas da busca, sem os valores. Com permitidos (interpretar_pontos_permitidos),
    "permitidos" conta os pontos da rede que já permitem a Depuração por Wi-Fi, e "agora_permitido"
    diz se o da conexão de agora permite (P383 1).
    """
    conexao = CONEXAO_DO_WIFI.search(saida or "")
    if not conexao or not conexao.group("nome"):
        return None
    # O nome aparece na coluna da busca, preenchida com espaços até o "[" das proteções, ou
    # depois de "SSID:" ou "SSID=", entre aspas: ele termina em dois espaços, num "[", numa
    # vírgula ou no fim da linha (assim "Casa" não conta "Casa 2").
    nome = re.compile(r'(?<=[\s=:])"?' + re.escape(conexao.group("nome")) + r'"?(?=\s{2,}|\s*\[|\s*$|,)')
    do_dumpsys = _linhas_da_busca(saida)
    da_lista = [linha for linha in (lista or "").splitlines() if linha.strip()]
    linhas = do_dumpsys + da_lista
    pontos = {}
    for linha in linhas:
        ponto = PONTO.search(linha)
        if not ponto or not nome.search(" " + linha):
            continue
        frequencia = FREQUENCIA.search(linha, ponto.end())
        pontos[ponto.group(0).lower()] = _faixa(int(frequencia.group(1))) if frequencia else "outra faixa"
    por_faixa = {}
    for faixa in pontos.values():
        por_faixa[faixa] = por_faixa.get(faixa, 0) + 1
    wifi = {"faixa": _faixa(int(conexao.group("mhz"))), "pontos": len(pontos),
            "por_faixa": dict(sorted(por_faixa.items()))}
    sinal = SINAL_DO_WIFI.search(saida or "")
    if sinal and -120 < int(sinal.group("rssi")) < 0:
        wifi["sinal"] = int(sinal.group("rssi"))
    if permitidos is not None:
        wifi["permitidos"], wifi["no_celular"] = len(set(pontos) & permitidos), len(permitidos)
        agora = PONTO_DA_CONEXAO.search(saida or "")
        if agora:
            wifi["agora_permitido"] = agora.group(1).lower() in permitidos
    if not pontos:
        com_ponto = [linha for linha in linhas if PONTO.search(linha)]
        erro = " (a lista deu erro)" if ERRO_DA_LISTA.search(lista or "") else ""
        wifi["forma"] = (f"busca de redes: {len(do_dumpsys)} linha(s) no dumpsys, {len(da_lista)} na lista{erro}, "
                         f"{len(com_ponto)} com ponto" + (f"; forma: {_forma(com_ponto[0])}" if com_ponto else ""))
    return wifi


def ler_wifi():
    """
    interpretar_wifi do "dumpsys wifi" e da lista da última busca de redes do celular (só lê,
    nunca pede uma busca nova), com os pontos que permitem a depuração pelo "dumpsys adb"; None
    sem resposta.
    """
    alvo = endereco()
    r = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "wifi", timeout=30) if alvo else None
    if not av._ok(r):
        return None
    lista = av._rodar("adb", "-s", alvo, "shell", "cmd", "wifi", "list-scan-results", timeout=30)
    adb = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "adb", timeout=30)
    permitidos = interpretar_pontos_permitidos(adb[1]) if av._ok(adb) else None
    return interpretar_wifi(r[1], lista[1] if lista else "", permitidos)


def descrever_wifi(wifi):
    """A rede do celular em palavras curtas, só com a faixa e os números."""
    if not wifi:
        return "Wi-Fi não lido"
    texto = (f"Wi-Fi em {wifi['faixa']}" + (f", sinal {wifi['sinal']} dBm" if wifi.get("sinal") is not None else "")
             + f", {wifi['pontos']} ponto(s) com o mesmo nome")
    if wifi["pontos"]:
        texto += " (" + ", ".join(f"{faixa}: {n}" for faixa, n in wifi["por_faixa"].items()) + ")"
    elif wifi.get("forma"):
        texto += f" ({wifi['forma']})"
    if "permitidos" in wifi:
        texto += f", {wifi['permitidos']} com a depuração permitida ("
        if "agora_permitido" in wifi:
            texto += "o de agora: " + ("sim" if wifi["agora_permitido"] else "não") + "; "
        texto += f"o celular permite em {wifi.get('no_celular', 0)} ponto(s) de qualquer rede)"
    return texto


def resumo_do_wifi(wifi):
    """A faixa e o sinal em poucas palavras ("5 GHz, -61 dBm"), para guardar e mostrar na volta."""
    if not wifi:
        return ""
    return wifi["faixa"] + (f", {wifi['sinal']} dBm" if wifi.get("sinal") is not None else "")


def _wifi_agora():
    """descrever_wifi(ler_wifi()) sem nunca derrubar quem chama (o motivo da queda, o estado)."""
    try:
        return descrever_wifi(ler_wifi())
    except Exception as e:
        return f"Wi-Fi não lido (erro {type(e).__name__})"


def _duracao(segundos):
    return f"{round(segundos / 60)} min" if segundos < 7200 else f"{round(segundos / 3600)} h"


def motivo_da_queda(visto_em, mesma_porta=False, agora=None, na_porta_fixa=False):
    """
    Por que o celular tinha saído, lido nele logo depois de voltar, em palavras fixas: a ligação
    do adb travou (voltou na mesma porta: a da depuração ou, na_porta_fixa, a fixa), o celular
    reiniciou, o motivo do Android para desligar a Depuração por Wi-Fi (MOTIVOS_DA_QUEDA) ou
    SEM_O_MOTIVO. (motivo, detalhe só com números:
    quanto tempo ficou fora, há quanto tempo está ligado e, quando não reiniciou, a faixa e o
    sinal do Wi-Fi na última leitura antes da queda (anotar_wifi, de hora em hora) e na volta,
    com os pontos de Wi-Fi com o mesmo nome da rede dele)
    """
    agora = agora or datetime.now(fuso_horario)
    fora = None
    try:
        fora = (agora.replace(tzinfo=None) - datetime.strptime(visto_em or "", "%Y-%m-%d %H:%M:%S")).total_seconds()
    except ValueError:
        pass
    detalhe = f"fora há {round(fora / 60)} min" if fora is not None else "sem a última vez em que foi visto"
    if mesma_porta:
        return (LIGACAO_PRESA_NA_PORTA_FIXA if na_porta_fixa else LIGACAO_PRESA), detalhe
    ligado = ligado_ha()
    if ligado is not None:
        detalhe += f"; ligado há {round(ligado / 60)} min"
        if fora is not None and ligado < fora:
            return REINICIOU, detalhe
    alvo = endereco()
    r = av._rodar("adb", "-s", alvo, "shell", "logcat", "-d", "-s", f"{TAG_DA_DEPURACAO}:*", timeout=20)
    linhas = [linha.casefold() for linha in (r[1] if av._ok(r) else "").splitlines()
              if "adbwifi" in linha.casefold() and ("disabl" in linha.casefold() or "not enabl" in linha.casefold())]
    antes = ler().get("ultimo_wifi") or {}
    if antes.get("resumo"):
        detalhe += f"; antes da queda ({str(antes.get('lido_em') or '')[11:16]}): {antes['resumo']}"
    detalhe += f"; na volta: {_wifi_agora()}"
    if linhas:
        return next((motivo for trecho, motivo in MOTIVOS_DA_QUEDA if trecho in linhas[-1]),
                    "o Android desligou a Depuração por Wi-Fi por outro motivo"), detalhe
    return SEM_O_MOTIVO, detalhe


def anotar_motivo_da_queda(visto_em, mesma_porta=False, agora=None, na_porta_fixa=False):
    """
    O motivo_da_queda no registro dos processos (o checkup mostra) e no banco (ultima_queda, que
    o estado e o painel mostram). Nada aqui segura a volta do celular. Devolve o motivo, ou None.
    """
    agora = agora or datetime.now(fuso_horario)
    try:
        motivo, detalhe = motivo_da_queda(visto_em, mesma_porta, agora, na_porta_fixa)
    except Exception as e:
        motivo, detalhe = f"não lido (erro {type(e).__name__})", ""
    registro_processos.registrar("shopee_video", PROCESSO_DA_QUEDA, motivo, detalhe, ok=None, agora=agora)
    _gravar(ultima_queda={"motivo": motivo, "detalhe": detalhe, "voltou_em": agora.strftime("%Y-%m-%d %H:%M:%S")})
    return motivo


def _estado_do_adb(resultado):
    """O estado do adb no endereço guardado, em uma palavra (sem a saída crua, que traz o endereço)."""
    if av._ok(resultado):
        return resultado[1].strip() or "?"
    saida = (resultado[1] if resultado else "").lower()
    for trecho, estado in (("offline", "offline"), ("unauthorized", "não autorizado"), ("not found", "sem conexão")):
        if trecho in saida:
            return estado
    return "sem resposta"


def ler_prazo_da_autorizacao():
    """
    Em quantos dias o Android corta o pareamento do servidor: 0 com a opção OPCAO_DO_PRAZO
    ligada (sem prazo), PRAZO_PADRAO_DIAS sem ela. None sem o celular conectado ou sem
    resposta. Só lê a configuração; não muda nada no celular.
    """
    alvo = endereco()
    if not alvo or shutil.which("adb") is None:
        return None
    r = av._rodar("adb", "-s", alvo, "shell", "settings", "get", "global", CONFIG_DO_PRAZO, timeout=15)
    if not av._ok(r):
        return None
    valor = r[1].strip().lower()
    if valor in ("", "null"):
        return PRAZO_PADRAO_DIAS
    try:
        milissegundos = int(valor)
    except ValueError:
        return None
    return 0 if milissegundos <= 0 else max(1, round(milissegundos / 86_400_000))


def anotar_prazo(forcar=False, agora=None):
    """
    Lê o prazo do pareamento no celular e guarda no banco (prazo_da_autorizacao e
    prazo_lido_em), no máximo uma vez por LER_O_PRAZO_A_CADA; forcar=True lê na hora (o
    painel). O alertas.py avisa o Rafael quando a leitura recente não é 0. Devolve o prazo
    (o lido agora ou o guardado), ou None.
    """
    agora = agora or datetime.now(fuso_horario)
    dados = ler()
    if not forcar:
        try:
            lido_em = datetime.strptime(dados.get("prazo_lido_em") or "", "%Y-%m-%d %H:%M:%S")
            if agora.replace(tzinfo=None) - lido_em < LER_O_PRAZO_A_CADA:
                return dados.get("prazo_da_autorizacao")
        except ValueError:
            pass
    prazo = ler_prazo_da_autorizacao()
    if prazo is not None:
        _gravar(prazo_da_autorizacao=prazo, prazo_lido_em=agora.strftime("%Y-%m-%d %H:%M:%S"))
    anotar_wifi(agora)
    return prazo


def anotar_wifi(agora=None):
    """
    Guarda a faixa e o sinal do Wi-Fi de agora (ultimo_wifi), para a volta de uma queda mostrar
    como estava a rede antes dela (sinal fraco, outra faixa). Só lê; um erro aqui não atrapalha.
    """
    agora = agora or datetime.now(fuso_horario)
    try:
        resumo = resumo_do_wifi(ler_wifi())
    except Exception:
        # Sem a leitura desta hora, fica a anterior; a volta mostra quando ela foi lida.
        return
    if resumo:
        _gravar(ultimo_wifi={"resumo": resumo, "lido_em": agora.strftime("%Y-%m-%d %H:%M:%S")})


def descrever_prazo(prazo):
    """O prazo do pareamento em palavras curtas, para o estado e o painel."""
    if prazo is None:
        return "não lido"
    return "sem prazo" if prazo == 0 else f"{prazo} dia(s)"


# A tela do celular acesa ou apagada, e a carga e o Manter ativado quando ela está apagada (11/11/2026:
# das 06:44 às 08:14 a leitura da tela trazia só o Moto Display): no carregador, o Manter ativado deixa
# a tela sempre acesa (DECISOES.md, Shopee Vídeo). Fora do carregador ela apaga sozinha; no carregador
# com ele ligado, alguém a apagou no botão. Tudo pelo adb, só lendo: não muda nada no celular e não
# passa pelo app (o robô confere antes de começar, sem tocar no celular).
ESTADO_DA_TELA = re.compile(r"^\s*mWakefulness=(\w+)", re.MULTILINE)
TELA_LIGADA = ("Awake", "Dreaming")
TELA_DESLIGADA = ("Asleep", "Dozing")
CONFIG_DA_TELA_ACESA = "stay_on_while_plugged_in"


def interpretar_tela(energia_do_android):
    """Do "dumpsys power": True com a tela acesa, False apagada (ou só o relógio do Motorola), None sem o estado."""
    estado = ESTADO_DA_TELA.search(energia_do_android or "")
    if not estado:
        return None
    return True if estado.group(1) in TELA_LIGADA else False if estado.group(1) in TELA_DESLIGADA else None


def tela_acesa():
    """interpretar_tela do celular conectado; None sem o celular ou sem resposta."""
    alvo = endereco()
    if not alvo or shutil.which("adb") is None:
        return None
    r = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "power", timeout=15)
    return interpretar_tela(r[1]) if av._ok(r) else None
LIGADO_NA_ENERGIA = re.compile(r"^\s*(?:AC|USB|Wireless|Dock) powered:\s*true\s*$", re.IGNORECASE | re.MULTILINE)
NIVEL_DA_BATERIA = re.compile(r"^\s*level:\s*(\d+)\s*$", re.MULTILINE)


def interpretar_energia(bateria, manter_ativado):
    """
    O que o "dumpsys battery" e a configuração do Manter ativado (CONFIG_DA_TELA_ACESA: 0 ou vazia
    é desligado; os outros números, os tipos de carregador em que a tela não apaga) dizem:
    {"carregador": no carregador?, "bateria": %, "manter_ativado": ligado?}, com None no que não veio.
    """
    texto = bateria or ""
    carregador = bool(LIGADO_NA_ENERGIA.search(texto)) if re.search(r"powered:", texto, re.IGNORECASE) else None
    nivel = NIVEL_DA_BATERIA.search(texto)
    valor = (manter_ativado or "").strip().lower()
    manter = int(valor) > 0 if valor.isdigit() else False if valor == "null" else None
    return {"carregador": carregador, "bateria": int(nivel.group(1)) if nivel else None, "manter_ativado": manter}


def ler_energia():
    """interpretar_energia do celular conectado; None sem o celular ou sem resposta."""
    alvo = endereco()
    if not alvo or shutil.which("adb") is None:
        return None
    r = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "battery", timeout=15)
    if not av._ok(r):
        return None
    manter = av._rodar("adb", "-s", alvo, "shell", "settings", "get", "global", CONFIG_DA_TELA_ACESA, timeout=15)
    return interpretar_energia(r[1], manter[1] if av._ok(manter) else "")


# No carregador, a tela apagada é acesa pelo robô como o botão de ligar, sem desbloquear nada
# (P203 1, 11/11/2026; DECISOES.md, Shopee Vídeo): o KEYCODE_WAKEUP só acende (com a tela acesa,
# não faz nada; não é o botão de ligar, que apagaria). Depois, a tela de bloqueio na frente é lida no
# "dumpsys activity activities" (a seção KeyguardController, a mesma que as ferramentas de teste do
# Android leem), só lendo.
TECLA_DE_ACENDER = "KEYCODE_WAKEUP"
ESPERA_DA_TELA = 2
BLOQUEIO_NA_FRENTE = re.compile(r"\bm?KeyguardShowing=(true|false)\b", re.IGNORECASE)


def interpretar_bloqueio(atividades):
    """Do "dumpsys activity activities": True com a tela de bloqueio na frente, False sem ela, None sem o estado."""
    achado = BLOQUEIO_NA_FRENTE.search(atividades or "")
    return None if not achado else achado.group(1).lower() == "true"


def tela_de_bloqueio():
    """interpretar_bloqueio do celular conectado; None sem o celular ou sem resposta."""
    alvo = endereco()
    if not alvo or shutil.which("adb") is None:
        return None
    r = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "activity", "activities", timeout=30)
    return interpretar_bloqueio(r[1]) if av._ok(r) else None


def acender_tela():
    """
    Acende a tela apagada como o botão de ligar, sem desbloquear nada, e lê de novo: True acesa, False
    ainda apagada, None sem o celular ou sem resposta. A tela de bloqueio é outra leitura
    (tela_de_bloqueio).
    """
    alvo = endereco()
    if not alvo or shutil.which("adb") is None:
        return None
    r = av._rodar("adb", "-s", alvo, "shell", "input", "keyevent", TECLA_DE_ACENDER, timeout=15)
    if not av._ok(r):
        return None
    time.sleep(ESPERA_DA_TELA)
    return tela_acesa()


# A tela do celular do robô sempre em pé (P301 2, 26/11/2026; DECISOES.md, Trabalho com o Claude): a rotação
# automática desligada de vez e a tela na posição em pé. O app da Shopee fica em pé sozinho, mas o Chrome gira com o
# celular: na madrugada de 26/11, com o celular de lado, a página da aula ficou deitada, sem a lista de aulas na tela.
# No Android, accelerometer_rotation 0 é a rotação automática desligada, e user_rotation 0, a tela em pé; a ordem
# importa, porque com a rotação automática ligada a posição escolhida não vale.
TELA_EM_PE = (("accelerometer_rotation", "0"), ("user_rotation", "0"))
JA_EM_PE = "já em pé"
POSTA_EM_PE = "posta em pé"
NAO_FICOU_EM_PE = "não ficou em pé"

# As notificações do celular do robô nunca descem por cima da tela, também depois do curso (P344, 30/11/2026;
# DECISOES.md, Trabalho com o Claude): nas gravações das aulas 16 e 19 do curso 1, a notificação que desceu no alto
# tampou o vídeo da aula por uns segundos, e o Rafael não usa as notificações neste celular. No Android, a configuração
# global heads_up_notifications_enabled 0 deixa a notificação só na barra do alto, sem descer por cima do que está na
# tela; o som e a vibração não mudam por ela (o celular já fica mudo no quarto dele).
SEM_NOTIFICACAO_POR_CIMA = ("heads_up_notifications_enabled", "0")
JA_ESCONDIDAS = "notificações já escondidas"
ESCONDIDAS = "notificações escondidas"
NAO_FICARAM_ESCONDIDAS = "notificações não ficaram escondidas"


# O Chrome 158 (atualizado no celular do robô em 28/11/2026, à tarde) deixou de montar o conteúdo da página para a
# leitura da tela da automação do Android (o UiAutomation do uiautomator2) quando nenhum serviço de acessibilidade
# está ligado: a "Visualização na Web" vem vazia, e a noite do curso não vê a aula. Com um serviço de acessibilidade
# do próprio Android ligado, o Chrome volta a montar a página. P333 1: o Menu de acessibilidade (não fala nem muda os
# toques) fica ligado pelo servidor só enquanto o curso grava (MENU_PARA_O_CURSO) e sai antes de o robô da Shopee
# usar o celular e no fim do curso; o que já estava ligado antes fica como estava (a chave guarda só o que o servidor
# ligou).
MENU_PARA_O_CURSO = True
MENUS_DE_ACESSIBILIDADE = (
    "com.android.systemui.accessibility.accessibilitymenu/"
    "com.android.systemui.accessibility.accessibilitymenu.AccessibilityMenuService",
    "com.google.android.marvin.talkback/"
    "com.google.android.accessibility.accessibilitymenu.AccessibilityMenuService",
)
CHAVE_DO_MENU = "celular_menu_de_acessibilidade"
MENU_LIGADO = "menu de acessibilidade ligado"
MENU_JA_LIGADO = "menu de acessibilidade já ligado"
MENU_DESLIGADO = "menu de acessibilidade desligado"
SEM_O_MENU = "sem o menu de acessibilidade no celular"


def _por_extenso(componente, pacote):
    """O componente com a classe inteira (o Android escreve "pacote/.Classe" quando a classe começa pelo pacote)."""
    return f"{pacote}/{pacote}{componente.split('/', 1)[1]}" if "/." in componente else componente


def servicos_ligados(d=None):
    """Os serviços de acessibilidade ligados no celular, com a classe inteira; None sem a leitura."""
    saida = _no_celular(d, ["settings", "get", "secure", "enabled_accessibility_services"])
    if saida is None:
        return None
    return [_por_extenso(s, s.split("/", 1)[0]) for s in saida.strip().split(":")
            if "/" in s and s.strip() != "null"]


def servicos_instalados(d=None):
    """Os serviços de acessibilidade instalados no celular, com a classe inteira; None sem a leitura."""
    saida = _no_celular(d, ["cmd", "package", "query-services", "--brief", "-a",
                            "android.accessibilityservice.AccessibilityService"])
    if saida is None:
        return None
    return [_por_extenso(linha.strip(), linha.strip().split("/", 1)[0]) for linha in saida.splitlines()
            if re.fullmatch(r"[\w.]+/[\w.$]+", linha.strip())]


def ligar_o_menu(d=None):
    """
    O Menu de acessibilidade ligado para o Chrome montar a página (P333 1), junto dos serviços que já estavam ligados.
    MENU_LIGADO quando o servidor ligou agora, MENU_JA_LIGADO, SEM_O_MENU sem nenhum dos menus instalado, ou None sem
    a leitura. A chave guarda o menu e se a acessibilidade estava desligada antes, para o desligar_o_menu devolver
    tudo como estava.
    """
    ligados, instalados = servicos_ligados(d), servicos_instalados(d)
    if ligados is None or instalados is None:
        return None
    if not instalados:
        # Sem a lista do Android (o query-services de versões antigas): o pacote do menu instalado vale.
        instalados = [m for m in MENUS_DE_ACESSIBILIDADE
                      if (_no_celular(d, ["pm", "path", m.split("/", 1)[0]]) or "").startswith("package:")]
    menu = next((m for m in MENUS_DE_ACESSIBILIDADE if m in instalados), "")
    if not menu:
        return SEM_O_MENU
    if menu in ligados:
        return MENU_JA_LIGADO
    antes = (_no_celular(d, ["settings", "get", "secure", "accessibility_enabled"]) or "").strip()
    db.salvar_config(CHAVE_DO_MENU, {"menu": menu, "acessibilidade_antes": antes or "0",
                                      "em": datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")})
    _no_celular(d, ["settings", "put", "secure", "enabled_accessibility_services", ":".join(ligados + [menu])])
    _no_celular(d, ["settings", "put", "secure", "accessibility_enabled", "1"])
    return MENU_LIGADO if menu in (servicos_ligados(d) or []) else None


def desligar_o_menu(d=None):
    """
    O Menu de acessibilidade que o servidor ligou para o curso sai (antes de o robô da Shopee usar o celular e no fim
    do curso), e os outros serviços ficam como estavam. MENU_DESLIGADO quando saiu agora, "" sem nada a fazer, ou None
    sem a leitura (a chave fica, e a próxima vez tenta de novo).
    """
    guardado = db.ler_config(CHAVE_DO_MENU, {}) or {}
    if not guardado.get("menu"):
        return ""
    ligados = servicos_ligados(d)
    if ligados is None:
        return None
    if guardado["menu"] in ligados:
        resto = [s for s in ligados if s != guardado["menu"]]
        if resto:
            _no_celular(d, ["settings", "put", "secure", "enabled_accessibility_services", ":".join(resto)])
        else:
            _no_celular(d, ["settings", "delete", "secure", "enabled_accessibility_services"])
        if not resto and guardado.get("acessibilidade_antes") == "0":
            _no_celular(d, ["settings", "put", "secure", "accessibility_enabled", "0"])
        depois = servicos_ligados(d)
        if depois is None or guardado["menu"] in depois:
            return None
    db.salvar_config(CHAVE_DO_MENU, {})
    return MENU_DESLIGADO


# A leitura da tela do uiautomator2 (o UiAutomation do servidor dele no celular) desliga por padrão os serviços de
# acessibilidade enquanto está conectada: o Menu do P333 1 fica ligado nas configurações, mas o Android não o roda,
# e o Chrome 158 só conta o serviço que roda (o log do Chrome de 28/11, às 17:55: o menu entre os ligados e nenhum
# rodando; a página seguiu vazia). Com a opção do Android que não desliga os serviços
# (UiAutomation.FLAG_DONT_SUPPRESS_ACCESSIBILITY_SERVICES, o uiAutomationFlags do Configurator do servidor do
# uiautomator2), a leitura seguinte reconecta e o menu roda junto. Sem nenhum serviço ligado, a opção não muda nada.
LEITURA_SEM_DESLIGAR = 1


def leitura_sem_desligar_os_servicos(d):
    """
    A leitura da tela do uiautomator2 passa a deixar rodando os serviços de acessibilidade ligados (vale a partir da
    próxima leitura, que reconecta). True quando mudou agora, False quando já estava assim, None sem a resposta do
    servidor do uiautomator2 no celular.
    """
    try:
        atual = dict(d.jsonrpc.getConfigurator() or {})
        bandeiras = int(atual.get("uiAutomationFlags") or 0)
        if bandeiras & LEITURA_SEM_DESLIGAR:
            return False
        atual["uiAutomationFlags"] = bandeiras | LEITURA_SEM_DESLIGAR
        d.jsonrpc.setConfigurator(atual)
        return True
    except Exception:
        return None


def servicos_rodando(d=None):
    """
    Quantos serviços de acessibilidade o Android tem rodando agora (os "Bound services" do dumpsys), para o registro
    do curso dizer se o menu roda de verdade; None sem a leitura.
    """
    saida = _no_celular(d, ["dumpsys", "accessibility"]) or ""
    inicio = saida.find("Bound services:")
    if inicio < 0:
        return None
    fim = saida.find("Enabled services:", inicio)
    return saida[inicio:fim if fim > inicio else len(saida)].count("Service[")


def _no_celular(d, partes):
    """O que um comando no celular escreveu, pelo d do uiautomator2 ou, sem ele, pelo adb; None sem resposta."""
    if d is not None:
        try:
            return getattr(d.shell(partes), "output", None)
        except Exception:
            return None
    alvo = endereco()
    if not alvo or shutil.which("adb") is None:
        return None
    r = av._rodar("adb", "-s", alvo, "shell", *partes, timeout=15)
    return r[1] if av._ok(r) else None


def _rotacao(d):
    """{configuração: valor} da rotação da tela, ou None sem a leitura."""
    valores = {}
    for nome, _ in TELA_EM_PE:
        saida = _no_celular(d, ["settings", "get", "system", nome])
        if saida is None or not saida.strip():
            return None
        valores[nome] = saida.strip()
    return valores


def deixar_a_tela_em_pe(d=None):
    """
    A rotação automática desligada e a tela em pé (P301 2): muda só o que está diferente e confere pela leitura de
    novo. JA_EM_PE quando nada precisou mudar, POSTA_EM_PE quando mudou e ficou, NAO_FICOU_EM_PE quando mudou e a
    leitura não confirmou, None sem a leitura. d: o celular do uiautomator2 (a noite do curso e o explorar); sem ele,
    o adb do servidor (a rodada do robô).
    """
    antes = _rotacao(d)
    if antes is None:
        return None
    if all(antes.get(nome) == valor for nome, valor in TELA_EM_PE):
        return JA_EM_PE
    for nome, valor in TELA_EM_PE:
        if antes.get(nome) != valor:
            _no_celular(d, ["settings", "put", "system", nome, valor])
    depois = _rotacao(d)
    ficou = bool(depois) and all(depois.get(nome) == valor for nome, valor in TELA_EM_PE)
    return POSTA_EM_PE if ficou else NAO_FICOU_EM_PE


def esconder_as_notificacoes(d=None):
    """
    As notificações sem descer por cima da tela (P344, a regra no alto de SEM_NOTIFICACAO_POR_CIMA): muda só quando
    está diferente e confere pela leitura de novo. JA_ESCONDIDAS quando nada precisou mudar, ESCONDIDAS quando mudou e
    ficou, NAO_FICARAM_ESCONDIDAS quando mudou e a leitura não confirmou, None sem a leitura. d: como em
    deixar_a_tela_em_pe (o uiautomator2 da noite e do explorar; sem ele, o adb do servidor).
    """
    nome, valor = SEM_NOTIFICACAO_POR_CIMA
    antes = _no_celular(d, ["settings", "get", "global", nome])
    if antes is None or not antes.strip():
        return None
    if antes.strip() == valor:
        return JA_ESCONDIDAS
    _no_celular(d, ["settings", "put", "global", nome, valor])
    depois = _no_celular(d, ["settings", "get", "global", nome])
    return ESCONDIDAS if (depois or "").strip() == valor else NAO_FICARAM_ESCONDIDAS


def descrever_energia(energia):
    """A carga e o Manter ativado em palavras fixas e números (o motivo da parada e o registro)."""
    if not energia:
        return "carga não lida"
    partes = [{True: "no carregador", False: "fora do carregador"}.get(energia.get("carregador"),
                                                                         "carregador não lido")]
    if energia.get("bateria") is not None:
        partes.append(f"bateria {energia['bateria']}%")
    partes.append({True: "Manter ativado ligado", False: "Manter ativado desligado"}.get(
        energia.get("manter_ativado"), "Manter ativado não lido"))
    return ", ".join(partes)


# O que aconteceu com a tela e com a tomada (11/11/2026: a tela apagou às 06:44 e, das 08:27 em diante,
# ficou na tela de bloqueio). O "dumpsys batterystats --history" do Android guarda, com a hora, quando
# o celular entrou e saiu da tomada, quando a carga mudou e quando a tela acendeu e apagou; o
# "dumpsys power" diz por que a tela apagou pela última vez. Só lendo. Do histórico saem só esses
# marcos, a hora e a carga: os nomes dos apps que ele também traz nunca saem daqui.
LINHA_DO_HISTORICO = re.compile(r"^\s*(0|\+[0-9dhms]+)\s+\(\d+\)\s+(.*)$")
TEMPO_DO_HISTORICO = re.compile(r"^\+(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m(?!s))?(?:(\d+)s)?(?:(\d+)ms)?$")
HORA_DO_HISTORICO = re.compile(r"(?:RESET:)?TIME:\s*(\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2})")
CARGA_DO_HISTORICO = re.compile(r"^(\d{3})\b")
TOMADAS = {"ac": "carregador", "usb": "USB", "wireless": "sem fio", "dock": "base"}
CARGAS = {"charging": "carregando", "not-charging": "carga em pausa", "full": "carga cheia",
          "discharging": "descarregando"}
MARCOS_DA_TELA = {"+screen": "tela acesa", "-screen": "tela apagada"}
MOTIVO_DA_TELA_APAGADA = re.compile(r"^\s*mLastSleepReason=(\S+)", re.MULTILINE)
MOTIVOS_DA_TELA_APAGADA = {"timeout": "tempo sem uso (ela apagou sozinha)", "power_button": "o botão de ligar",
                           "application": "um app pediu", "device_admin": "o bloqueio do aparelho",
                           "inattentive": "tempo sem uso (ela apagou sozinha)"}
HORAS_DO_HISTORICO = 24
# A tomada que sai e volta em segundos (em 11/11/2026, a cada meia hora, com a carga perto de 80%)
# encheria a linha e esconderia o resto do dia: ela vira uma contagem com as horas, e as mudanças da
# carga junto dela saem. A tela, que é o que importa, aparece toda, dizendo se a tomada mexeu junto.
PISCADA_DA_TOMADA = timedelta(minutes=2)
JUNTO_DA_TOMADA = timedelta(minutes=1)
MARCOS_MOSTRADOS = 60
# O celular apaga o próprio histórico sozinho (em 11/11/2026, às 15:53, ele começava às 11:16, e a
# manhã da tela apagada já não estava lá). A cada rodada, o robô junta os marcos novos aos guardados
# no servidor (guardar_marcos_do_celular), por DIAS_DOS_MARCOS dias, numa chave só deles (a do
# celular é lida a toda hora), e o estado mostra os guardados com os lidos na hora.
CHAVE_DOS_MARCOS = "celular_robo_marcos"
DIAS_DOS_MARCOS = 3
PRAZO_DO_HISTORICO = 30
TIPOS_DOS_MARCOS = {**{marco: "tela" for marco in MARCOS_DA_TELA.values()},
                    **{marco: "carga" for marco in CARGAS.values()}}


def _tempo_do_historico(texto):
    """Os milissegundos de um tempo do histórico ("0" ou "+1h02m03s456ms"); None quando não é um."""
    if texto == "0":
        return 0
    achado = TEMPO_DO_HISTORICO.match(texto)
    if not achado or not any(achado.groups()):
        return None
    dias, horas, minutos, segundos, milis = (int(parte or 0) for parte in achado.groups())
    return (((dias * 24 + horas) * 60 + minutos) * 60 + segundos) * 1000 + milis


def interpretar_historico(texto, agora=None, horas=HORAS_DO_HISTORICO):
    """
    Os marcos da tomada, da carga e da tela no "dumpsys batterystats --history", na ordem: [(hora,
    marco, carga)], hora em datetime (a do celular), marco em palavras fixas e carga em % (None sem
    ela), só das últimas `horas` e sem repetir o mesmo marco seguido. A hora sai da linha RESET:TIME (e
    das TIME: seguintes, quando o relógio do celular muda) somada ao tempo de cada linha.
    """
    agora = (agora or datetime.now(fuso_horario)).replace(tzinfo=None)
    marcos, ancora, ultimo = [], None, {}
    for linha in (texto or "").splitlines():
        achado = LINHA_DO_HISTORICO.match(linha)
        if not achado:
            continue
        tempo = _tempo_do_historico(achado.group(1))
        if tempo is None:
            continue
        resto = achado.group(2)
        hora_marcada = HORA_DO_HISTORICO.search(resto)
        if hora_marcada:
            try:
                ancora = (datetime.strptime(hora_marcada.group(1), "%Y-%m-%d-%H-%M-%S"), tempo)
            except ValueError:
                pass
            continue
        if ancora is None:
            continue
        quando = ancora[0] + timedelta(milliseconds=tempo - ancora[1])
        carga = CARGA_DO_HISTORICO.match(resto)
        carga = int(carga.group(1)) if carga else None
        partes = resto.split()
        tomada = next((p.split("=", 1)[1] for p in partes if p.startswith("plug=")), None)
        novos = []
        for parte in partes:
            if parte == "+plugged":
                novos.append(("tomada", f"na tomada ({TOMADAS.get(tomada, 'outro tipo')})"))
            elif parte == "-plugged":
                novos.append(("tomada", "fora da tomada"))
            elif parte.startswith("status=") and parte[7:] in CARGAS:
                novos.append(("carga", CARGAS[parte[7:]]))
            elif parte in MARCOS_DA_TELA:
                novos.append(("tela", MARCOS_DA_TELA[parte]))
        for tipo, marco in novos:
            if ultimo.get(tipo) == marco:
                continue
            ultimo[tipo] = marco
            if agora - quando <= timedelta(hours=horas):
                marcos.append((quando, marco, carga))
    return marcos


def inicio_do_historico(texto):
    """A 1ª hora do "dumpsys batterystats --history" (o histórico do celular não vai antes dela); None sem ela."""
    for linha in (texto or "").splitlines():
        achado = LINHA_DO_HISTORICO.match(linha)
        hora_marcada = HORA_DO_HISTORICO.search(achado.group(2)) if achado else None
        tempo = _tempo_do_historico(achado.group(1)) if hora_marcada else None
        if tempo is None:
            continue
        try:
            return datetime.strptime(hora_marcada.group(1), "%Y-%m-%d-%H-%M-%S") - timedelta(milliseconds=tempo)
        except ValueError:
            continue
    return None


def _tipo_do_marco(marco):
    """tela, carga ou tomada (os marcos da tomada levam o tipo do carregador no nome)."""
    return TIPOS_DOS_MARCOS.get(marco, "tomada")


def juntar_marcos(guardados, novos, agora=None, dias=DIAS_DOS_MARCOS):
    """
    Os marcos guardados com os novos (os dois como [(hora, marco, carga)]), na ordem da hora, sem
    repetir o que duas leituras do mesmo histórico trazem nem o estado do começo de um histórico novo
    que só repete o anterior (o mesmo marco do mesmo tipo seguido), só dos últimos `dias`.
    """
    limite = (agora or datetime.now(fuso_horario)).replace(tzinfo=None) - timedelta(days=dias)
    todos = sorted({item for item in set(guardados) | set(novos) if item[0] >= limite},
                   key=lambda item: (item[0], _tipo_do_marco(item[1]), item[1]))
    juntos, ultimo = [], {}
    for quando, marco, carga in todos:
        tipo = _tipo_do_marco(marco)
        if ultimo.get(tipo) != marco:
            ultimo[tipo] = marco
            juntos.append((quando, marco, carga))
    return juntos


def marcos_guardados():
    """Os marcos que o robô guardou no servidor (guardar_marcos_do_celular), como [(hora, marco, carga)]."""
    marcos = []
    for item in db.ler_config(CHAVE_DOS_MARCOS, []) or []:
        try:
            marcos.append((datetime.strptime(item[0], "%Y-%m-%d %H:%M:%S"), str(item[1]), item[2]))
        except (ValueError, TypeError, IndexError):
            continue
    return marcos


def _ler_o_historico():
    """O "dumpsys batterystats --history" do celular conectado; None sem o celular ou sem resposta."""
    alvo = endereco()
    if not alvo or shutil.which("adb") is None:
        return None
    r = av._rodar("adb", "-s", alvo, "shell", "dumpsys", "batterystats", "--history", timeout=PRAZO_DO_HISTORICO)
    return r[1] if av._ok(r) else None


def guardar_marcos_do_celular(agora=None):
    """
    Lê o histórico do celular e junta os marcos novos aos guardados no servidor (juntar_marcos). Só o
    robô grava, dentro da trava do celular. Devolve quantos marcos ficaram guardados, ou None sem o
    celular ou sem resposta (os guardados ficam como estavam).
    """
    historico = _ler_o_historico()
    if historico is None:
        return None
    agora = agora or datetime.now(fuso_horario)
    juntos = juntar_marcos(marcos_guardados(), interpretar_historico(historico, agora, DIAS_DOS_MARCOS * 24), agora)
    db.salvar_config(CHAVE_DOS_MARCOS, [[f"{quando:%Y-%m-%d %H:%M:%S}", marco, carga]
                                        for quando, marco, carga in juntos])
    return len(juntos)


# As versões dos apps que o robô usa no celular, lidas a cada rodada e anotadas no registro só quando mudam, com a de
# antes (pedido do Rafael de 19/12/2026: aprender com cada passo no celular, também com o app que se atualizou e mudou
# um botão de lugar): a falha que começa logo depois de uma atualização fica ligada a ela, e o Claude escreve a lição
# no licoes_celular.md. O Chrome tem a mesma anotação na vez do curso (cursos_robo.anotar_a_versao_do_chrome). O
# Flow é o pacote do flow_shopee_video (o teste confere). DECISOES.md, Trabalho com o Claude.
PROCESSO_DAS_VERSOES = "celular: versão dos apps"
APPS_ACOMPANHADOS = {"Shopee": av.PACOTE_SHOPEE, "Flow": "com.google.android.apps.labs.whisk"}
VERSAO_DO_APP = re.compile(r"[0-9][0-9A-Za-z._-]{0,39}")


def anotar_as_versoes_dos_apps(d, agora=None):
    """
    Lê no celular a versão de cada app de APPS_ACOMPANHADOS (o versionName, casos_robo.versao_do_app, só lendo) e a
    guarda na chave do celular; a 1ª lida e cada mudança vão ao registro, com a de antes. Devolve {app: versão} dos
    que mudaram ({} sem mudança ou sem a leitura).
    """
    import casos_robo   # aqui dentro: só esta leitura usa
    lidas = {}
    for nome, pacote in APPS_ACOMPANHADOS.items():
        versao = casos_robo.versao_do_app(d, pacote)
        if versao and VERSAO_DO_APP.fullmatch(versao):
            lidas[nome] = versao
    if not lidas:
        return {}

    def guardar(valor):
        guardadas = valor.setdefault("versoes_dos_apps", {})
        mudou = {nome: [guardadas.get(nome), versao] for nome, versao in lidas.items()
                 if guardadas.get(nome) != versao}
        guardadas.update(lidas)
        return mudou
    mudou = db.atualizar_config(CHAVE, guardar) or {}
    for nome, (antes, versao) in mudou.items():
        registro_processos.registrar("shopee_video", PROCESSO_DAS_VERSOES, "atualizado" if antes else "versão lida",
                                     f"{nome}: {antes} para {versao}" if antes else f"{nome}: {versao}", ok=True,
                                     agora=agora)
    return {nome: versao for nome, (_antes, versao) in mudou.items()}


def interpretar_motivo_da_tela_apagada(energia_do_android):
    """Do "dumpsys power": por que a tela apagou pela última vez, em palavras fixas; None sem o motivo."""
    achado = MOTIVO_DA_TELA_APAGADA.search(energia_do_android or "")
    if not achado:
        return None
    return MOTIVOS_DA_TELA_APAGADA.get(achado.group(1), achado.group(1)[:30])


def _horas(momentos):
    """As horas em sequência, com o dia só quando ele muda ("10/11 23:40, 23:58, 11/11 00:20")."""
    partes, dia = [], None
    for quando in momentos:
        partes.append(f"{quando:%H:%M}" if quando.date() == dia else f"{quando:%d/%m %H:%M}")
        dia = quando.date()
    return ", ".join(partes)


def _os_ultimos(itens, rotulo=""):
    """Os últimos MARCOS_MOSTRADOS itens, avisando quantos ficaram de fora antes deles."""
    if len(itens) <= MARCOS_MOSTRADOS:
        return itens
    return [f"(mais {len(itens) - MARCOS_MOSTRADOS}{rotulo} antes)"] + itens[-MARCOS_MOSTRADOS:]


def _piscadas_da_tomada(marcos):
    """
    As saídas da tomada nos marcos: (piscadas, saídas longas, índices já contados), a piscada é a
    saída que volta em até PISCADA_DA_TOMADA (a hora em que saiu), a longa é (saiu, voltou ou None),
    e os índices são os marcos da tomada e da carga que elas explicam (a carga junto da piscada).
    """
    piscadas, longas, contados = [], [], set()
    for i, (quando, marco, _carga) in enumerate(marcos):
        if marco != "fora da tomada":
            continue
        volta = next(((j, q) for j, (q, m, _c) in enumerate(marcos[i + 1:], i + 1) if m.startswith("na tomada")),
                     None)
        contados.add(i)
        if volta:
            contados.add(volta[0])
        if volta and volta[1] - quando <= PISCADA_DA_TOMADA:
            piscadas.append(quando)
            contados.update(j for j, (q, m, _c) in enumerate(marcos)
                            if m in CARGAS.values() and quando - JUNTO_DA_TOMADA <= q <= volta[1] + JUNTO_DA_TOMADA)
        else:
            longas.append((quando, volta[1] if volta else None))
    return piscadas, longas, contados


def descrever_tela_e_tomada(marcos, motivo, inicio=None, guardado_desde=None, horas=HORAS_DO_HISTORICO):
    """
    Os marcos (interpretar_historico ou juntar_marcos) e o motivo da última tela apagada em linhas curtas,
    só com horas, números e palavras fixas: desde quando o celular guarda o histórico (inicio) e o
    servidor (guardado_desde), cada vez que a tela acendeu ou apagou (com a carga e a tomada que mexeu
    junto), as piscadas da tomada contadas com as horas, as saídas mais longas, as mudanças da carga
    fora das piscadas e o motivo. horas: o tamanho da janela, só para dizer qual é.
    """
    piscadas, longas, contados = _piscadas_da_tomada(marcos)
    saidas = [momento for saida, volta in longas for momento in (saida, volta) if momento]

    def junto(quando):
        if any(abs(quando - piscada) <= JUNTO_DA_TOMADA for piscada in piscadas):
            return "; a tomada piscou junto"
        return "; a tomada mexeu junto" if any(abs(quando - momento) <= JUNTO_DA_TOMADA for momento in saidas) else ""

    def com_carga(carga, resto=""):
        return f" ({carga}%{resto})" if carga is not None else (f" ({resto[2:]})" if resto else "")

    linhas = []
    desde = ([f"o histórico do celular começa em {inicio:%d/%m %H:%M}"] if inicio else []) + (
        [f"o guardado no servidor, em {guardado_desde:%d/%m %H:%M}"] if guardado_desde else [])
    if desde:
        linhas.append("; ".join(desde) + f" (aqui, só as últimas {horas} h)")
    tela = [f"{q:%d/%m %H:%M} {m.split(' ', 1)[1]}{com_carga(c, junto(q))}"
            for q, m, c in marcos if m in MARCOS_DA_TELA.values()]
    linhas.append("tela: " + ("; ".join(_os_ultimos(tela)) if tela else "não acendeu nem apagou"))
    tomada = []
    if piscadas:
        tomada.append(f"saiu e voltou em até {PISCADA_DA_TOMADA.seconds // 60} min {len(piscadas)} vez(es), às "
                      + _horas(piscadas[-MARCOS_MOSTRADOS:])
                      + (f" (e mais {len(piscadas) - MARCOS_MOSTRADOS} antes)" if len(piscadas) > MARCOS_MOSTRADOS
                         else ""))
    for saida, volta in longas:
        if volta:
            minutos = round((volta - saida).total_seconds() / 60)
            tomada.append(f"fora das {saida:%d/%m %H:%M} às {volta:%d/%m %H:%M} ({minutos} min)")
        else:
            tomada.append(f"fora das {saida:%d/%m %H:%M} em diante")
    tomada += [f"{q:%d/%m %H:%M} {m}{com_carga(c)}" for i, (q, m, c) in enumerate(marcos)
               if m.startswith("na tomada") and i not in contados]
    linhas.append("tomada: " + ("; ".join(tomada) if tomada else "não mexeu"))
    carga = [f"{q:%d/%m %H:%M} {m}{com_carga(c)}" for i, (q, m, c) in enumerate(marcos)
             if m in CARGAS.values() and i not in contados]
    linhas.append("carga fora das piscadas: " + ("; ".join(_os_ultimos(carga)) if carga else "sem mudança"))
    linhas.append(f"a tela apagou pela última vez por: {motivo or 'motivo não lido'}")
    return linhas


def _agora_na_tela(acesa):
    """A tela (acesa: True, False ou None), a tela de bloqueio e a carga agora, em palavras fixas e números."""
    bloqueio = tela_de_bloqueio() if acesa else None
    tela = {True: "acesa", False: "apagada"}.get(acesa, "não lida")
    if acesa:
        tela += {True: ", com a tela de bloqueio na frente", False: ", sem a tela de bloqueio"}.get(
            bloqueio, ", tela de bloqueio não lida")
    return f"agora: tela {tela}; {descrever_energia(ler_energia())}"


def historico_da_tela_e_da_tomada(agora=None):
    """
    As linhas do estado sobre a tela e a tomada do celular conectado: como estão agora (_agora_na_tela)
    e o que aconteceu nos últimos DIAS_DOS_MARCOS dias (descrever_tela_e_tomada), com os marcos que o
    robô guardou e os do histórico lido agora, sem gravar nada. None sem o celular ou sem resposta.
    """
    historico = _ler_o_historico()
    if historico is None:
        return None
    agora = agora or datetime.now(fuso_horario)
    guardados = marcos_guardados()
    horas = DIAS_DOS_MARCOS * 24
    marcos = juntar_marcos(guardados, interpretar_historico(historico, agora, horas), agora)
    energia = av._rodar("adb", "-s", endereco(), "shell", "dumpsys", "power", timeout=15)
    energia = energia[1] if av._ok(energia) else None
    motivo = interpretar_motivo_da_tela_apagada(energia) if energia else None
    return [_agora_na_tela(interpretar_tela(energia) if energia else None)] + descrever_tela_e_tomada(
        marcos, motivo, inicio_do_historico(historico), min((q for q, _m, _c in guardados), default=None), horas)


def descrever_estado():
    """
    A ligação com o celular guardado em uma linha, para o android.yml (estado), só com
    estados e números (o log do Actions é público: nunca o endereço, a porta nem o nome):
    se está na rede privada, se a porta guardada (a fixa ou a da depuração) está aberta, o
    estado do adb nela, quantas portas abertas o celular tem, o prazo do pareamento, há quanto
    tempo ele está ligado, os pontos de Wi-Fi com o mesmo nome da rede dele e a Depuração USB
    (esses quatro com o celular conectado), em quantas portas abertas o adb do celular responde
    e o caminho da rede até ele (esses dois com ele desconectado: rede_ate_o_celular), quando
    a porta fixa não abriu e o motivo da última queda, com o detalhe (ultima_queda). Só lê:
    não conecta nem desconecta nada.
    """
    dados = ler()
    if not dados.get("pareado_em") or not dados.get("ip"):
        return "ainda não pareado"
    if shutil.which("adb") is None:
        return "sem o adb no servidor"
    falha = dados.get("falha_em") or ""
    falha = (f" | última reconexão que falhou: {dados['falha']} ({falha[8:10]}/{falha[5:7]} {falha[11:16]})"
             if dados.get("falha") and falha else "")
    online = {c["ip"]: c["online"] for c in celulares_na_rede()}.get(dados["ip"])
    if not online:
        return "na rede privada: não" + falha
    abertas = portas_abertas(dados["ip"])
    alvo = endereco()
    estado = _estado_do_adb(av._rodar("adb", "-s", alvo, "get-state", timeout=10)) if alvo else "sem porta guardada"
    prazo = ler_prazo_da_autorizacao() if estado == "device" else None
    # Sem o adb conectado: em quantas portas abertas o adb do celular responde (em nenhuma, ele
    # travou ou a porta não é a da depuração; adb_do_celular_responde).
    respondem = [porta for porta in abertas if adb_do_celular_responde(dados["ip"], porta)] \
        if estado != "device" else []
    sonda = (f" | adb do celular responde em {len(respondem)} de {len(abertas)}"
             if estado != "device" and abertas else "")
    if estado != "device":
        sonda += f" | {rede_ate_o_celular(dados['ip'], respondem[0] if respondem else None)}"
    conectado_agora = ""
    if estado == "device":
        ligado = ligado_ha()
        conectado_agora = (f" | ligado há {_duracao(ligado)}" if ligado is not None else "") + f" | {_wifi_agora()}"
        conectado_agora += (f" | depuração USB: {_depuracao_agora(alvo, DEPURACAO_USB)}"
                            f" | depuração por Wi-Fi: {_depuracao_agora(alvo, DEPURACAO_POR_WIFI)}"
                            f" | porta ao reiniciar: {_porta_ao_reiniciar(alvo)} | ajudante: {ajudante_agora(alvo)}")
    queda = dados.get("ultima_queda") or {}
    detalhe = f"; {queda['detalhe']}" if queda.get("detalhe") else ""
    # A porta fixa (P382 1) fica fora da procura das portas da depuração: é conferida sozinha.
    fixa = dados.get("porta") == PORTA_FIXA
    aberta = porta_responde(dados["ip"], PORTA_FIXA) if fixa else dados.get("porta") in abertas
    falhou = dados.get("porta_fixa_falhou_em") or ""
    falhou = f" | porta fixa: não abriu em {falhou[8:10]}/{falhou[5:7]} {falhou[11:16]}" if falhou else ""
    teste = dados.get("ajudante_teste") or {}
    if teste.get("resultado") and teste.get("em"):
        quando = f"{teste['em'][8:10]}/{teste['em'][5:7]} {teste['em'][11:16]}"
        falhou += f" | teste do ajudante: {teste['resultado']} ({quando})"
    return (f"na rede privada: sim | porta guardada: {'a fixa, ' if fixa else ''}{'aberta' if aberta else 'fechada'} | "
            f"adb: {estado} | portas abertas no celular: {len(abertas)}{sonda} | "
            f"prazo do pareamento: {descrever_prazo(prazo)}{conectado_agora}{falhou}"
            + (f" | última queda: {queda['motivo']}{detalhe} (voltou em {queda['voltou_em'][8:10]}/"
               f"{queda['voltou_em'][5:7]} {queda['voltou_em'][11:16]})"
               if queda.get("motivo") and queda.get("voltou_em") else "")
            + falha)


def _depuracao_agora(alvo, chave=DEPURACAO_USB):
    """
    A Depuração USB (ou a por Wi-Fi, com a chave DEPURACAO_POR_WIFI) no celular conectado, em uma palavra: "ligada",
    "desligada" ou "não lida". Só lê.
    """
    r = av._rodar("adb", "-s", alvo, "shell", "settings", "get", "global", chave, timeout=15)
    if not av._ok(r):
        return "não lida"
    return {"1": "ligada", "0": "desligada"}.get(r[1].strip(), "não lida")


def _porta_ao_reiniciar(alvo):
    """
    A porta que o adb do celular abre sozinho ao ligar (PROPRIEDADE_DA_PORTA; "nenhuma" sem ela) e o contexto dela no
    SELinux, só com a palavra do Android ("nenhuma (adbd_prop)"). Só lê.
    """
    valor = av._rodar("adb", "-s", alvo, "shell", "getprop", PROPRIEDADE_DA_PORTA, timeout=15)
    contexto = av._rodar("adb", "-s", alvo, "shell", "getprop", "-Z", PROPRIEDADE_DA_PORTA, timeout=15)
    if not av._ok(valor):
        return "não lida"
    porta = valor[1].strip()
    achado = CONTEXTO_DA_PROPRIEDADE.search(contexto[1]) if av._ok(contexto) else None
    return (porta if porta.isdigit() else "nenhuma") + f" ({achado.group(1) if achado else 'contexto não lido'})"


def ocupado():
    """Algum processo (o robô automático ou o explorar) está com a trava do celular agora?"""
    with trava() as livre:
        return not livre


@contextlib.contextmanager
def trava():
    """
    Um de cada vez no celular. Rende True com a trava na mão e False se outro processo
    (o robô automático ou o explorar) já está tocando nele. O sistema solta a trava
    sozinho se o processo cair no meio.
    """
    os.makedirs(os.path.dirname(ARQUIVO_TRAVA), exist_ok=True)
    with open(ARQUIVO_TRAVA, "w") as arquivo:
        try:
            fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(arquivo, fcntl.LOCK_UN)
