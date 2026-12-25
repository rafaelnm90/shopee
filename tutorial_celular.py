"""
O celular do robô fazendo o passo a passo de um vídeo tutorial para quem tem dificuldade com o celular (pedido do
Rafael, 24/12/2026: DECISOES.md, Tutoriais do celular no YouTube). O Claude escreve os passos, o celular guardado os
faz devagar, com a tela filmada, e cada toque fica anotado com o tempo, o lugar e a caixa do botão, para a edição pôr
o círculo, o zoom e a pausa no lugar certo. A voz do vídeo também sai daqui, pela chave grátis do Google.

Quem usa: só o Claude, pelo android.yml ("tutorial", "tutorial-vozes" e "tutorial-apagar"). Nada disto roda sozinho no
servidor.

O que ele nunca faz:
- tocar fora do app de Configurações e da tela inicial (APPS_DO_TUTORIAL e o app de início do celular);
- cortar uma aula do curso ou uma rodada do robô: ele pede o celular entre uma aula e outra, como o explorar, e cede
  o celular ao robô no passo seguinte;
- deixar o celular diferente: o tamanho da letra, o tema (claro ou escuro) e o tempo que a tela espera antes de apagar
  voltam aos de antes no fim, também na falha (o_que_volta), e um relógio solto no próprio celular (script_da_volta) os
  devolve sozinho se a ligação cair no meio. A tela só ganha um tempo curto no carregador e com o Manter ativado ligado:
  apagada, ela cai na tela de bloqueio, que o robô não desbloqueia.

A filmagem, os prints e as vozes ficam num caso do casos_robo ("-tutorial" no nome), que o casos_robo.yml leva cifrado ao
Claude, como as outras telas do celular; lidos, o "apagar" tira do servidor os deste módulo que ele disser pelo nome. O
log do Actions é público: nele só entram o nome de cada passo e números.

Uso, no servidor: python3 tutorial_celular.py passos < PASSOS        (os passos separados por ";")
                  python3 tutorial_celular.py vozes < FALAS_CIFRADAS (narracao_shopee_video.py cifrar-falas)
                  python3 tutorial_celular.py apagar < NOMES_DOS_CASOS_LIDOS
"""
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from collections import namedtuple
from datetime import datetime, timedelta

import android_virtual as av
import casos_robo
import celular_robo
import cursos_robo
import postador_shopee_video as ps
from fuso import fuso_horario

PASTA = os.path.join(av.PASTA_TRABALHO, "tutorial")
# Uma pasta para cada vez: as vozes podem sair enquanto o celular é gravado.
PASTA_DA_VEZ = os.path.join(PASTA, f"vez_{os.getpid()}")
DIAS_DA_SOBRA = 1
ACAO_DO_CASO = "tutorial"
# O tamanho da letra, o tema e o tempo da tela de antes, guardados enquanto o tutorial mexe neles: a vez que morre sem
# devolver deixa os arquivos, e a seguinte os devolve antes de tudo.
LETRA_DE_ANTES = os.path.join(PASTA, "letra_de_antes.txt")
TEMA_DE_ANTES = os.path.join(PASTA, "tema_de_antes.txt")
TEMPO_DE_ANTES = os.path.join(PASTA, "tempo_de_antes.txt")

PACOTE_DAS_CONFIGURACOES = "com.android.settings"
# A busca das Configurações (a lupa do alto da lista) é um app à parte do Android, com um destes nomes.
BUSCA_DAS_CONFIGURACOES = {"com.android.settings.intelligence", "com.google.android.settings.intelligence"}
APPS_DO_TUTORIAL = {PACOTE_DAS_CONFIGURACOES} | BUSCA_DAS_CONFIGURACOES
# As páginas do app de Configurações que o passo config:PÁGINA abre direto, só para o Claude olhar.
PAGINAS = {"": "android.settings.SETTINGS", "tela": "android.settings.DISPLAY_SETTINGS",
           "acessibilidade": "android.settings.ACCESSIBILITY_SETTINGS",
           "texto": "android.settings.TEXT_READING_SETTINGS", "som": "android.settings.SOUND_SETTINGS",
           "nao perturbe": "android.settings.ZEN_MODE_SETTINGS"}

CONHECIDOS = {"inicio", "voltar", "apps", "config", "fechar", "tocar", "achar", "rolar", "regua", "escrever", "esperar",
              "foto", "gravar", "parar", "letra", "tema", "apaga"}
# O passo com "?" no nome (tocar?:Tela) que não acha o botão não para a vez: serve para mapear.
OPCIONAL = "?"

# A letra do Android, em vezes o tamanho normal: fora disto, nada é posto no celular.
MENOR_LETRA, MAIOR_LETRA = 0.8, 2.0
LETRA_NORMAL = "1.0"
CONFIG_DA_LETRA = "font_scale"
# O tema do Android ("cmd uimode night"): o vídeo é no claro, que quase todo celular traz; o deste escurece à noite.
TEMAS = {"claro": "no", "escuro": "yes"}
# Quanto a tela espera antes de apagar, em milésimos de segundo: só os tempos que a própria lista do celular oferece.
CONFIG_DO_TEMPO = "screen_off_timeout"
TEMPOS = {"30s": "30000", "1m": "60000", "2m": "120000", "5m": "300000", "10m": "600000", "30m": "1800000"}
# O que o passo escrever põe num campo das Configurações: letra sem acento, número e espaço, e pouco.
LETRAS_DO_ESCREVER = re.compile(r"[A-Za-z0-9 ]{1,30}")

ESPERA_ENTRE_AULAS = 28 * 60
PAUSA_DA_ESPERA = 10
# Quanto a vez inteira pode levar com o celular, e quanto o relógio solto nele espera antes de devolver a letra sozinho
# (sempre mais que a vez, para nunca mexer no meio dela).
PRAZO_DA_VEZ = 10 * 60
RELOGIO_DO_CELULAR = 15 * 60
VOLTA_DO_RELOGIO = 10
MARCAS_DO_RELOGIO = "/data/local/tmp/tutorial_letra_"

# A filmagem do tutorial: a tela inteira, com mais quadros que a das aulas (a rolagem tem de sair lisa).
TAXA_DO_VIDEO = "10M"
QUADROS_POR_SEGUNDO = 60
ESPERA_DO_GRAVADOR = 4
# A parte da tela em que o botão achado fica à vontade, longe das bordas.
FAIXA_DO_MEIO = (0.18, 0.80)
# De onde até onde o dedo rola a tela, em partes da altura, e quanto ele sai do lugar para não começar em cima de uma
# régua: a do volume, arrastada, muda o som do celular e o toca no quarto do Rafael.
ROLAGEM = {"baixo": (0.70, 0.40), "cima": (0.35, 0.65)}
DESVIOS_DA_REGUA = (0, 0.05, -0.05, 0.10, -0.10, 0.15, -0.15)
FOLGA_DA_REGUA = 24
ROLAGENS_NO_MAXIMO = 10
SEGUNDOS_DEPOIS = {"tocar": 2.0, "achar": 1.0, "rolar": 1.2, "voltar": 1.5, "inicio": 1.5, "apps": 1.8,
                   "config": 2.0, "regua": 2.0, "escrever": 2.0, "letra": 2.0, "tema": 3.0}


def dizer(texto):
    """Uma linha no log público (só passos e números). A ligação com o GitHub que caiu não para a volta da letra."""
    try:
        print(texto, flush=True)
    except (OSError, ValueError):
        pass


def separar(texto):
    """[(nome, argumento, opcional)] dos passos; o desconhecido vira ValueError antes de qualquer toque."""
    passos = []
    for pedaco in re.split(r"[;\n]", texto or ""):
        pedaco = pedaco.strip()
        if not pedaco:
            continue
        nome, _, argumento = pedaco.partition(":")
        nome = nome.strip().lower()
        opcional = nome.endswith(OPCIONAL)
        nome = nome.rstrip(OPCIONAL)
        if nome not in CONHECIDOS:
            raise ValueError(f"passo desconhecido: {nome}")
        passos.append((nome, argumento.strip(), opcional))
    return passos


# --- O tamanho da letra do celular ---

def letra_valida(valor):
    """O tamanho da letra em texto, se é um número da faixa; o vazio e o "null" do Android são o normal; None no resto."""
    texto = (valor or "").strip()
    if texto in ("", "null"):
        return LETRA_NORMAL
    try:
        numero = float(texto)
    except ValueError:
        return None
    return texto if MENOR_LETRA <= numero <= MAIOR_LETRA else None


def ler_letra(d):
    """O tamanho da letra de agora no celular; None sem a resposta do Android."""
    saida = celular_robo._no_celular(d, ["settings", "get", "system", CONFIG_DA_LETRA])
    return None if saida is None else letra_valida(saida)


def por_letra(d, valor):
    """Põe o tamanho da letra e confere pela leitura de novo."""
    valor = letra_valida(valor)
    if valor is None:
        return False
    celular_robo._no_celular(d, ["settings", "put", "system", CONFIG_DA_LETRA, valor])
    agora = ler_letra(d)
    return agora is not None and abs(float(agora) - float(valor)) < 0.001


def ler_tema(d):
    """O tema de agora, como o Android o chama (auto, yes, no ou custom...); "" sem a resposta."""
    saida = celular_robo._no_celular(d, ["cmd", "uimode", "night"]) or ""
    achado = re.search(r"Night mode:\s*(auto|yes|no|custom\w*)\b", saida)
    return achado.group(1) if achado else ""


def por_tema(d, valor):
    """Põe o tema e confere pela leitura de novo."""
    if not re.fullmatch(r"auto|yes|no|custom\w*", valor or ""):
        return False
    celular_robo._no_celular(d, ["cmd", "uimode", "night", valor])
    return ler_tema(d) == valor


def ler_tempo(d):
    """O tempo da tela de agora, em milésimos de segundo; "" sem a resposta do Android."""
    saida = (celular_robo._no_celular(d, ["settings", "get", "system", CONFIG_DO_TEMPO]) or "").strip()
    return saida if saida.isdigit() else ""


def por_tempo(d, valor):
    """Põe o tempo da tela e confere pela leitura de novo."""
    if not (valor or "").isdigit():
        return False
    celular_robo._no_celular(d, ["settings", "put", "system", CONFIG_DO_TEMPO, valor])
    return ler_tempo(d) == valor


# Uma coisa que a vez pode mudar no celular: o nome no log, o arquivo do valor de antes, como ler e como pôr, e o comando
# com que o próprio celular a devolve.
Coisa = namedtuple("Coisa", "nome arquivo ler por comando")


def o_que_volta():
    return (Coisa("letra", LETRA_DE_ANTES, ler_letra, por_letra, "settings put system " + CONFIG_DA_LETRA + " {}"),
            Coisa("tema", TEMA_DE_ANTES, ler_tema, por_tema, "cmd uimode night {}"),
            Coisa("tempo da tela", TEMPO_DE_ANTES, ler_tempo, por_tempo,
                  "settings put system " + CONFIG_DO_TEMPO + " {}"))


def script_da_volta(antes, marca):
    """
    O relógio solto no celular: enquanto a marca existe, espera até RELOGIO_DO_CELULAR s; com ela ainda lá no fim, a vez
    morreu sem devolver o que mudou, e o próprio celular devolve. Sem aspas simples: vai dentro delas.
    """
    voltas = RELOGIO_DO_CELULAR // VOLTA_DO_RELOGIO
    comandos = "".join(c.comando.format(antes[c.nome]) + "; " for c in o_que_volta() if antes.get(c.nome))
    return (f"i=0; while [ $i -lt {voltas} ] && [ -f {marca} ]; do sleep {VOLTA_DO_RELOGIO}; i=$((i+1)); done; "
            f"if [ -f {marca} ]; then {comandos}rm -f {marca}; fi")


def ligar_o_relogio(alvo, antes, marca):
    """
    Liga no celular o relógio que devolve tudo sozinho, e desliga o de uma vez anterior, que mexeria no meio desta.
    O adb pode ficar preso ao programa solto: quem diz se ele ligou é o celular, e não a resposta do comando.
    """
    av._rodar("adb", "-s", alvo, "shell",
              f"rm -f {MARCAS_DO_RELOGIO}*; touch {marca}; "
              f"nohup sh -c '{script_da_volta(antes, marca)}' > /dev/null 2>&1 < /dev/null &", timeout=15)
    # Com a última letra da marca entre colchetes, o pgrep não conta o próprio comando da conferência.
    r = av._rodar("adb", "-s", alvo, "shell", f"[ -f {marca} ] && pgrep -f '{marca[:-1]}[{marca[-1]}]' | wc -l", timeout=15)
    return av._ok(r) and r[1].strip().isdigit() and int(r[1]) > 0


def guardar_o_de_antes(d, alvo, marca):
    """
    Antes de tudo: devolve o que uma vez anterior deixou mudado, guarda o de agora no servidor e liga o relógio do
    celular. {nome: valor de antes}, ou None (e nada é feito) sem a leitura da letra; o que não foi lido fica de fora, e o
    passo que o muda não é feito.
    """
    os.makedirs(PASTA, exist_ok=True)
    for coisa in o_que_volta():
        if os.path.exists(coisa.arquivo):
            with open(coisa.arquivo, encoding="utf-8") as arquivo:
                if not coisa.por(d, arquivo.read().strip()):
                    dizer(f"{coisa.nome}: o de uma vez anterior não voltou")
                    return None
            os.remove(coisa.arquivo)
            dizer(f"{coisa.nome}: o de uma vez anterior voltou")
    antes = {coisa.nome: coisa.ler(d) for coisa in o_que_volta()}
    antes = {nome: valor for nome, valor in antes.items() if valor}
    if "letra" not in antes:
        dizer("letra: o tamanho de agora não foi lido")
        return None
    for coisa in o_que_volta():
        if coisa.nome in antes:
            with open(coisa.arquivo, "w", encoding="utf-8") as arquivo:
                arquivo.write(antes[coisa.nome])
    if not ligar_o_relogio(alvo, antes, marca):
        dizer("letra: o relógio do celular não ligou")
        return None
    return antes


def devolver_o_de_antes(d, antes, marca, tentativas=6, pausa=time.sleep):
    """
    Tudo de volta ao de antes, com novas tentativas se a ligação caiu. Só com tudo conferido o relógio do celular é
    desligado e os arquivos do servidor saem; sem isso, eles ficam, e um deles devolve depois.
    """
    mudadas = [coisa for coisa in o_que_volta() if coisa.nome in antes]
    for tentativa in range(tentativas):
        if tentativa:
            pausa(5)
            celular_robo.conectado()
        try:
            # uma lista, e não um gerador: a que não volta não deixa as outras sem a tentativa
            if all([coisa.por(d, antes[coisa.nome]) for coisa in mudadas]):
                celular_robo._no_celular(d, ["rm", "-f", marca])
                for coisa in mudadas:
                    if os.path.exists(coisa.arquivo):
                        os.remove(coisa.arquivo)
                return True
        except Exception:
            continue
    return False


# --- A filmagem ---

def comando_do_gravador(alvo, segundos, destino):
    """O scrcpy da tela inteira, sem som, sem janela e sem tocar no celular."""
    return ["scrcpy", "-s", alvo, "--no-window", "--no-playback", "--no-control", "--no-audio",
            f"--record={destino}", "--record-format=mkv", f"--time-limit={int(segundos)}",
            f"--max-fps={QUADROS_POR_SEGUNDO}", f"--video-bit-rate={TAXA_DO_VIDEO}"]


class Filmagem:
    """O scrcpy gravando enquanto os passos são feitos. Para com o Ctrl+C dele, que fecha o arquivo direito."""

    def __init__(self, alvo, destino, segundos=PRAZO_DA_VEZ, abrir=subprocess.Popen, relogio=time.monotonic):
        ambiente = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        self.destino = destino
        self.comeco = relogio()
        self.processo = abrir(comando_do_gravador(alvo, segundos, destino), stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, env=ambiente)

    def rodando(self):
        return self.processo.poll() is None

    def parar(self, espera=30):
        """Fecha a gravação. True com o arquivo guardado."""
        if self.rodando():
            self.processo.send_signal(signal.SIGINT)
            try:
                self.processo.wait(timeout=espera)
            except subprocess.TimeoutExpired:
                self.processo.kill()
                self.processo.wait(timeout=10)
        return os.path.exists(self.destino) and os.path.getsize(self.destino) > 0


# --- O que está na tela ---

def _igual(a, b):
    return " ".join((a or "").split()).casefold() == " ".join((b or "").split()).casefold()


def achar_na_tela(xml, rotulos):
    """
    O 1º elemento da tela com um destes nomes, pelo texto ou pela descrição exatos, ou pelo id ("@seek_bar"), na ordem
    em que vêm; None sem nenhum. Nunca por pedaço do nome: "Tela" não pode cair em "Tela de bloqueio".
    """
    lista = ps.elementos(xml)
    for rotulo in rotulos:
        for el in lista:
            if rotulo.startswith("@"):
                if el["id"] == rotulo[1:]:
                    return el
            elif _igual(el["texto"], rotulo) or _igual(el["descricao"], rotulo):
                return el
    return None


def linha_do_elemento(xml, el):
    """A caixa da linha inteira que recebe o toque: a menor área de toque que contém o elemento; sem ela, a dele."""
    x1, y1, x2, y2 = el["caixa"]
    de_toque = [outro["caixa"] for outro in ps.elementos(xml) if outro["clicavel"]
                and outro["caixa"][0] <= x1 and outro["caixa"][1] <= y1
                and outro["caixa"][2] >= x2 and outro["caixa"][3] >= y2]
    return min(de_toque, key=lambda c: (c[2] - c[0]) * (c[3] - c[1])) if de_toque else el["caixa"]


def reguas_na_tela(xml):
    """As caixas das réguas (as SeekBar) da tela. Elas podem vir sem nome e sem id, que o elementos deixa de fora."""
    try:
        raiz = ET.fromstring(xml)
    except ET.ParseError:
        return []
    return [ps._limites(no) for no in raiz.iter("node") if no.get("class", "").endswith("SeekBar") and ps._limites(no)]


def regua_na_tela(xml):
    """A 1ª régua da tela (a da letra, que é uma só); None sem nenhuma."""
    return next(iter(reguas_na_tela(xml)), None)


def rolagem_longe_das_reguas(xml, sentido, altura):
    """(de, até) da rolagem, em pontos, com o dedo começando fora de toda régua; None quando não sobra lugar."""
    de, ate = ROLAGEM[sentido]
    reguas = reguas_na_tela(xml)
    for desvio in DESVIOS_DA_REGUA:
        y = int(altura * (de + desvio))
        if not any(cima - FOLGA_DA_REGUA <= y <= baixo + FOLGA_DA_REGUA for _, cima, _, baixo in reguas):
            return y, int(altura * (ate + desvio))
    return None


def campo_com_o_cursor(xml):
    """Se a tela tem um campo de escrever com o cursor nele."""
    try:
        raiz = ET.fromstring(xml)
    except ET.ParseError:
        return False
    return any(no.get("class", "").endswith("EditText") and no.get("focused") == "true" for no in raiz.iter("node"))


def app_de_inicio(d):
    """O pacote da tela inicial do celular; "" sem a leitura."""
    saida = celular_robo._no_celular(d, ["cmd", "package", "resolve-activity", "--brief", "-a",
                                         "android.intent.action.MAIN", "-c", "android.intent.category.HOME"]) or ""
    achados = re.findall(r"^([\w.]+)/[\w.$]+\s*$", saida, re.MULTILINE)
    return achados[-1] if achados else ""


class Vez:
    """Uma vez do tutorial no celular: os passos, a filmagem e a anotação de cada um (passos.json)."""

    def __init__(self, d, alvo, pasta, pausa=time.sleep, relogio=time.monotonic, abrir=subprocess.Popen):
        self.d, self.alvo, self.pasta = d, alvo, pasta
        self.pausa, self.relogio, self.abrir = pausa, relogio, abrir
        self.comeco = relogio()
        self.filme, self.filmes, self.anotados, self.fotos = None, [], [], 0
        self.permitidos = APPS_DO_TUTORIAL | ({app_de_inicio(d)} - {""})
        self.tamanho = d.window_size()

    # O tempo de cada coisa, em segundos desde que o gravador ligou; sem ele, desde o começo da vez.
    def _tempo(self):
        return round(self.relogio() - (self.filme.comeco if self.filme else self.comeco), 3)

    def _na_frente(self):
        return cursos_robo.app_da_frente(self.d)

    def _pode_tocar(self):
        return self._na_frente() in self.permitidos

    def fazer(self, nome, argumento):
        """(deu certo, o que dizer no log, a anotação para a edição)"""
        feito = getattr(self, "_" + nome)(argumento)
        return feito if len(feito) == 3 else (*feito, {})

    def _inicio(self, _):
        self.d.press("home")
        return True, "tela inicial"

    def _voltar(self, _):
        if not self._pode_tocar():
            return False, "outro app na frente; nada foi tocado"
        self.d.press("back")
        return True, "voltar"

    def _fechar(self, _):
        self.d.app_stop(PACOTE_DAS_CONFIGURACOES)
        return True, "Configurações fechadas"

    def _config(self, argumento):
        acao = PAGINAS.get(argumento.lower())
        if not acao:
            return False, "página que o tutorial não conhece"
        saida = celular_robo._no_celular(self.d, ["am", "start", "-W", "-a", acao]) or ""
        return "Error" not in saida, "página das Configurações aberta" if "Error" not in saida else "a página não abriu"

    def _apps(self, _):
        if not self._pode_tocar():
            return False, "outro app na frente; nada foi tocado"
        largura, altura = self.tamanho
        t = self._tempo()
        self.d.swipe(largura // 2, int(altura * 0.80), largura // 2, int(altura * 0.30), 0.25)
        return True, "lista de aplicativos", {"t": t, "de": [largura // 2, int(altura * 0.80)],
                                              "ate": [largura // 2, int(altura * 0.30)]}

    def _tocar(self, argumento):
        if not self._pode_tocar():
            return False, "outro app na frente; nada foi tocado"
        xml = self.d.dump_hierarchy()
        el = achar_na_tela(xml, argumento.split("|"))
        if not el:
            return False, "não está na tela"
        x1, y1, x2, y2 = el["caixa"]
        x, y = (x1 + x2) // 2, (y1 + y2) // 2
        linha = linha_do_elemento(xml, el)
        t = self._tempo()
        self.d.click(x, y)
        return True, "tocado", {"t": t, "ponto": [x, y], "caixa": list(el["caixa"]), "linha": list(linha),
                                "rotulo": el["texto"] or el["descricao"] or el["id"]}

    def _rolar(self, argumento, xml=None):
        if not self._pode_tocar():
            return False, "outro app na frente; nada foi tocado"
        x, sentido = self.tamanho[0] // 2, "cima" if argumento.lower() == "cima" else "baixo"
        lugar = rolagem_longe_das_reguas(xml or self.d.dump_hierarchy(), sentido, self.tamanho[1])
        if not lugar:
            return False, "sem lugar para rolar longe das réguas; nada foi tocado"
        t = self._tempo()
        self.d.swipe(x, lugar[0], x, lugar[1], 0.8)
        return True, "rolado", {"t": t, "de": [x, lugar[0]], "ate": [x, lugar[1]]}

    def _achar(self, argumento):
        """Rola devagar até o botão ficar inteiro no meio da tela."""
        altura = self.tamanho[1]
        rolagens, anterior = [], None
        for _ in range(ROLAGENS_NO_MAXIMO + 1):
            xml = self.d.dump_hierarchy()
            el = achar_na_tela(xml, argumento.split("|"))
            if el:
                meio = (el["caixa"][1] + el["caixa"][3]) / 2 / altura
                if FAIXA_DO_MEIO[0] <= meio <= FAIXA_DO_MEIO[1] or xml == anterior:
                    return True, f"à vista depois de {len(rolagens)} rolagem(ns)", {
                        "rolagens": rolagens, "caixa": list(el["caixa"]), "linha": list(linha_do_elemento(xml, el))}
            if xml == anterior:
                return False, f"não apareceu até o fim da lista ({len(rolagens)} rolagem(ns))"
            anterior = xml
            sentido = "cima" if el and meio < FAIXA_DO_MEIO[0] else "baixo"
            ok, motivo, *anotado = self._rolar(sentido, xml)
            if not ok:
                return False, motivo
            rolagens.append(anotado[0])
            self.pausa(1.2)
        return False, f"não apareceu em {ROLAGENS_NO_MAXIMO} rolagens"

    def _regua(self, argumento):
        """
        A bolinha da régua da letra, arrastada até uma parte dela, em % (regua:100 é o fim), devagar, como um dedo faria.
        O começo do arrasto é o lugar da bolinha agora, pelo argumento "DE>ATE" (regua:33>100).
        """
        if not self._pode_tocar():
            return False, "outro app na frente; nada foi tocado"
        partes = re.fullmatch(r"(\d{1,3})>(\d{1,3})", argumento.replace(" ", ""))
        if not partes or not all(0 <= int(p) <= 100 for p in partes.groups()):
            return False, "regua pede DE>ATE em % (ex.: regua:33>100)"
        caixa = regua_na_tela(self.d.dump_hierarchy())
        if not caixa:
            return False, "sem a régua na tela"
        x1, y1, x2, y2 = caixa
        # A bolinha não chega às bordas da caixa: o Android deixa metade dela de folga de cada lado.
        folga = min((y2 - y1) // 2, (x2 - x1) // 10)
        de, ate = (x1 + folga + (x2 - x1 - 2 * folga) * int(p) // 100 for p in partes.groups())
        y, t = (y1 + y2) // 2, self._tempo()
        self.d.swipe(de, y, ate, y, 1.0)
        return True, "arrastada", {"t": t, "de": [de, y], "ate": [ate, y], "caixa": list(caixa)}

    def _escrever(self, argumento):
        """O texto curto no campo com o cursor, dentro das Configurações, com o teclado do celular à vista."""
        if self._na_frente() not in APPS_DO_TUTORIAL:
            return False, "outro app na frente; nada foi escrito"
        if not LETRAS_DO_ESCREVER.fullmatch(argumento):
            return False, "escrever pede até 30 letras sem acento, números e espaços"
        if not campo_com_o_cursor(self.d.dump_hierarchy()):
            return False, "sem um campo de escrever na tela"
        t = self._tempo()
        celular_robo._no_celular(self.d, ["input", "text", argumento.replace(" ", "%s")])
        return True, "escrito", {"t": t}

    def _letra(self, argumento):
        """O tamanho da letra posto direto, sem tocar na tela (para comparar o antes e o depois)."""
        return (True, "posta") if por_letra(self.d, argumento) else (False, "a letra não ficou no tamanho pedido")

    def _tema(self, argumento):
        """O tema claro ou escuro, só durante a vez; sem o de antes guardado, nada muda."""
        valor = TEMAS.get(argumento.lower())
        if not valor or not os.path.exists(TEMA_DE_ANTES):
            return False, "o tema não muda sem o de antes guardado" if valor else "tema pede claro ou escuro"
        return (True, "posto") if por_tema(self.d, valor) else (False, "o tema não ficou no pedido")

    def _apaga(self, argumento):
        """Quanto a tela espera antes de apagar, só durante a vez (apaga:30s), e só quando ela não apaga de verdade."""
        valor = TEMPOS.get(argumento.lower())
        if not valor or not os.path.exists(TEMPO_DE_ANTES):
            return False, "o tempo não muda sem o de antes guardado" if valor else f"apaga pede um destes: {', '.join(TEMPOS)}"
        energia = celular_robo.ler_energia() or {}
        if not energia.get("carregador") or not energia.get("manter_ativado"):
            return False, "fora do carregador ou sem o Manter ativado, a tela apagaria de verdade; o tempo não mudou"
        return (True, "posto") if por_tempo(self.d, valor) else (False, "o tempo não ficou no pedido")

    def _esperar(self, argumento):
        segundos = min(20.0, float(argumento or 1))
        self.pausa(segundos)
        return True, f"{segundos:g} s"

    def _foto(self, argumento):
        """O print no tamanho original e a tela em XML; só pelos arquivos do pacote cifrado."""
        self.fotos += 1
        nome = f"{self.fotos:02d}_" + (re.sub(r"[^a-z0-9-]", "", argumento.lower()) or "tela")
        r = av._rodar_bytes("adb", "-s", self.alvo, "exec-out", "screencap", "-p", timeout=30)
        if not r or r[0] != 0 or not r[1].startswith(b"\x89PNG"):
            return False, "o print não saiu"
        with open(os.path.join(self.pasta, nome + ".png"), "wb") as arquivo:
            arquivo.write(r[1])
        with open(os.path.join(self.pasta, nome + ".xml"), "w", encoding="utf-8") as arquivo:
            arquivo.write(self.d.dump_hierarchy())
        return True, "guardada", {"t": self._tempo(), "arquivo": nome}

    def _gravar(self, _):
        if self.filme and self.filme.rodando():
            return False, "já está filmando"
        nome = f"tela_{len(self.filmes) + 1}.mkv"
        self.filme = Filmagem(self.alvo, os.path.join(self.pasta, nome), abrir=self.abrir, relogio=self.relogio)
        self.filmes.append(nome)
        self.pausa(ESPERA_DO_GRAVADOR)
        return self.filme.rodando(), "filmando" if self.filme.rodando() else "o gravador não ficou ligado"

    def _parar(self, _):
        if not self.filme:
            return False, "nada estava sendo filmado"
        ok = self.filme.parar()
        self.filme = None
        return ok, "filmagem guardada" if ok else "a filmagem não saiu"

    def dados(self):
        """O que o Claude precisa saber do celular: o Android, o modelo, a tela e a letra."""
        def prop(nome):
            return (celular_robo._no_celular(self.d, ["getprop", nome]) or "").strip()
        return {"modelo": prop("ro.product.model"), "android": prop("ro.build.version.release"),
                "lingua": prop("persist.sys.locale") or prop("ro.product.locale"), "tela": list(self.tamanho),
                "densidade": (celular_robo._no_celular(self.d, ["wm", "density"]) or "").strip(),
                "letra": ler_letra(self.d)}

    def rodar(self, passos):
        """Faz os passos na ordem; para no que falhar (menos o opcional), no prazo e quando o robô pede o celular."""
        inicio = cursos_robo.agora_em_texto()
        fim = self.relogio() + PRAZO_DA_VEZ
        feitos, inteiro = 0, True
        dados = self.dados()
        dizer(f"celular: Android {re.sub(r'[^0-9.]', '', dados['android']) or '?'}, tela de "
              f"{self.tamanho[0]}x{self.tamanho[1]}")
        try:
            for numero, (nome, argumento, opcional) in enumerate(passos, 1):
                if cursos_robo.pediram_o_celular(inicio, menos_de=cursos_robo.DO_EXPLORAR):
                    dizer(f"passo {numero}: {nome} → o robô pediu o celular; parei aqui")
                    inteiro = False
                    break
                if self.relogio() > fim:
                    dizer(f"passo {numero}: {nome} → passou do prazo da vez; parei aqui")
                    inteiro = False
                    break
                cursos_robo.anotar_o_sinal()
                antes = self._tempo()
                try:
                    ok, frase, anotado = self.fazer(nome, argumento)
                except Exception as e:
                    ok, frase, anotado = False, f"erro ({type(e).__name__})", {}
                self.anotados.append({"passo": numero, "nome": nome, "argumento": argumento, "ok": ok, "frase": frase,
                                      "filme": self.filmes[-1] if self.filme else "", "antes": antes,
                                      "depois": self._tempo(), **anotado})
                dizer(f"passo {numero}: {nome} → {frase}")
                if not ok and not opcional:
                    inteiro = False
                    break
                feitos += 1
                self.pausa(SEGUNDOS_DEPOIS.get(nome, 0.3))
        finally:
            if self.filme:
                self.filme.parar()
                self.filme = None
            with open(os.path.join(self.pasta, "passos.json"), "w", encoding="utf-8") as arquivo:
                json.dump({"celular": dados, "filmes": self.filmes, "passos": self.anotados}, arquivo,
                          ensure_ascii=False, indent=1)
        dizer(f"passos feitos: {feitos} de {len(passos)}")
        return inteiro


def no_celular(passos, conectar=None, pausa=time.sleep):
    """Os passos no celular, com o que eles mudam guardado antes e devolvido no fim. True se todos deram certo."""
    if not celular_robo.conectado():
        dizer("celular: desconectado; nada foi tocado")
        return False
    if celular_robo.tela_acesa() is False:
        dizer("celular: a tela está apagada; nada foi tocado")
        return False
    d = conectar() if conectar else ps.conectar(celular=True)
    alvo = celular_robo.endereco()
    celular_robo.deixar_a_tela_em_pe(d)
    celular_robo.esconder_as_notificacoes(d)
    # O Menu de acessibilidade do curso põe um botão por cima da tela: sai antes, e a vez do curso o liga de novo.
    celular_robo.desligar_o_menu(d)
    marca = f"{MARCAS_DO_RELOGIO}{int(time.time())}"
    antes = guardar_o_de_antes(d, alvo, marca)
    if antes is None:
        dizer("letra, tema e tempo da tela: não deu para guardar os de antes; nada foi tocado")
        return False
    shutil.rmtree(PASTA_DA_VEZ, ignore_errors=True)
    os.makedirs(PASTA_DA_VEZ, exist_ok=True)
    try:
        return Vez(d, alvo, PASTA_DA_VEZ, pausa=pausa).rodar(passos)
    finally:
        voltou = devolver_o_de_antes(d, antes, marca, pausa=pausa)
        dizer("letra, tema e tempo da tela: como antes" if voltou else
              "letra, tema ou tempo da tela: NÃO voltou agora; o relógio do próprio celular devolve em até 15 min")
        try:
            d.app_stop(PACOTE_DAS_CONFIGURACOES)
            d.press("home")
        except Exception:
            pass


def cabe_no_horario(agora=None):
    """Se a vez inteira cabe no horário em que as Configurações podem ser abertas (a madrugada é só do curso)."""
    agora = agora or datetime.now(fuso_horario)
    fim = agora + timedelta(seconds=PRAZO_DA_VEZ)
    return ps.no_horario_das_rodadas(agora) and ps.no_horario_das_rodadas(fim)


def entre_as_aulas(a_vez, espera=ESPERA_ENTRE_AULAS, pausa=time.sleep):
    """
    Espera a aula que grava acabar inteira e faz, com a trava do celular na mão, como o explorar do Claude
    (postador_shopee_video._explorar_entre_as_aulas). None quando nem começou. O pedido só é solto se ainda é este: o
    explorar da outra conversa, que pediu depois, continua com o dele.
    """
    if not cabe_no_horario():
        inicio, fim = ps.horario_das_rodadas()
        dizer(f"celular: fora do horário ({inicio}h às {fim}h de Brasília); nada foi tocado")
        return None
    if av.tela_aberta():
        dizer("celular: a tela dele está aberta no privado do Rafael; nada foi tocado")
        return None
    cursos_robo.pedir_entre_as_aulas(quem=cursos_robo.DO_EXPLORAR)
    meu = cursos_robo.estado_da_noite().get("entre_as_aulas_em")
    usou = False
    try:
        for tentativa in range(espera // PAUSA_DA_ESPERA + 1):
            if not cabe_no_horario():
                dizer("celular: a madrugada do curso chegou antes da vez; nada foi tocado")
                return None
            if not cursos_robo.gravando():
                with celular_robo.trava() as livre:
                    if livre:
                        usou = True
                        try:
                            return a_vez()
                        finally:
                            cursos_robo.soltar_o_sinal()
            if tentativa == 0:
                dizer(f"celular: em uso; esperando a vez (até {espera // 60} min)")
            pausa(PAUSA_DA_ESPERA)
        dizer("celular: não ficou livre a tempo; nada foi tocado")
        return None
    finally:
        if cursos_robo.estado_da_noite().get("entre_as_aulas_em") == meu:
            cursos_robo.soltar_o_pedido_entre_as_aulas()
        if usou:
            cursos_robo.anotar_o_fim_do_explorar()


# --- As vozes ---

def modelos_de_voz(cliente):
    """Os modelos de voz da chave grátis, o de sempre (narracao_shopee_video) primeiro: cada um tem a cota do dia dele."""
    import narracao_shopee_video as narracao
    primeiro = narracao.modelo_de_voz(cliente)
    outros = sorted(m.name.split("/")[-1] for m in cliente.models.list() if "tts" in (m.name or "") and "flash" in m.name)
    return [primeiro, *(nome for nome in outros if nome != primeiro)] if primeiro else []


def gravar_vozes(texto_cifrado, valor_chave=None, pausa=time.sleep):
    """
    As falas cifradas do Claude na voz do Google, só pela chave grátis (narracao_shopee_video), cada uma num WAV, com o
    tempo de cada palavra ouvida de volta (videos.palavras_faladas), para a edição saber quando a voz diz o quê. Com a
    cota do dia de um modelo gasta, a mesma voz sai pelo seguinte.
    """
    from cryptography.fernet import Fernet

    import api_gemini
    import narracao_shopee_video as narracao
    import registro_privado
    import videos
    try:
        dados = json.loads(Fernet(valor_chave or registro_privado.chave()).decrypt(
            texto_cifrado.strip().encode("ascii")).decode("utf-8"))
    except Exception:
        dizer("vozes: o pedido não abriu")
        return False
    falas = narracao.falas_validas(dados)
    cliente = api_gemini.cliente_da_gratis() if falas else None
    if not falas or cliente is None:
        dizer("vozes: nenhuma fala válida" if not falas else "vozes: sem a chave grátis")
        return False
    modelos = modelos_de_voz(cliente)
    if not modelos:
        dizer("vozes: a chave grátis não tem modelo de voz")
        return False
    dizer(f"modelos de voz: {', '.join(modelos)}")
    shutil.rmtree(PASTA_DA_VEZ, ignore_errors=True)
    os.makedirs(PASTA_DA_VEZ, exist_ok=True)
    feitas = {}
    for numero, (nome, texto, voz, jeito) in enumerate(falas):
        if numero:
            pausa(narracao.ESPERA_ENTRE_AS_FALAS)
        destino = os.path.join(PASTA_DA_VEZ, f"{nome}.wav")
        esperou = False
        while True:
            try:
                segundos = narracao.falar_pelo_google(cliente, modelos[0], texto, voz, jeito, destino)
                feitas[nome] = {"voz": voz, "texto": texto, "modelo": modelos[0], "segundos": round(segundos, 3)}
                break
            except Exception as e:
                feitas[nome] = {"voz": voz, "texto": texto, "modelo": modelos[0], "erro": narracao._cota(e)}
                if feitas[nome]["erro"] == "cota" and not esperou:
                    esperou = True       # a cota do minuto volta logo; a do dia, não
                    pausa(narracao.ESPERA_DA_COTA)
                elif len(modelos) > 1:
                    modelos.pop(0)
                    esperou = False
                else:
                    break
        dizer(f"fala {numero + 1}: {feitas[nome].get('segundos', feitas[nome].get('erro'))} ({feitas[nome]['modelo']})")
    for nome, fala in feitas.items():
        if "segundos" in fala:
            fala["palavras"] = videos.palavras_faladas(os.path.join(PASTA_DA_VEZ, f"{nome}.wav")) or []
    with open(os.path.join(PASTA_DA_VEZ, "vozes.json"), "w", encoding="utf-8") as arquivo:
        json.dump({"falas": feitas}, arquivo, ensure_ascii=False, indent=1)
    gravadas = sum(1 for fala in feitas.values() if "segundos" in fala)
    dizer(f"vozes: {gravadas} de {len(falas)} fala(s)")
    return gravadas == len(falas)


# --- O que vai ao Claude ---

def limpar_as_sobras():
    """A pasta da vez que morreu no meio (o processo derrubado) sai depois de um dia."""
    for nome in os.listdir(PASTA) if os.path.isdir(PASTA) else []:
        caminho = os.path.join(PASTA, nome)
        if nome.startswith("vez_") and time.time() - os.path.getmtime(caminho) > DIAS_DA_SOBRA * 86400:
            shutil.rmtree(caminho, ignore_errors=True)


def guardar_no_caso(o_que, pasta=None):
    """A pasta da vez vira um caso do casos_robo, que o casos_robo.yml exporta cifrado. Quantos arquivos foram."""
    pasta = pasta or PASTA_DA_VEZ
    nomes = sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []
    if not nomes:
        return 0
    caso = casos_robo.guardar(None, ACAO_DO_CASO, o_que, "vídeo tutorial do celular, do Claude: não é uma falha")
    if not caso:
        dizer("caso: não foi guardado")
        return 0
    tamanho = 0
    for nome in nomes:
        shutil.move(os.path.join(pasta, nome), os.path.join(caso, nome))
        tamanho += os.path.getsize(os.path.join(caso, nome))
    shutil.rmtree(pasta, ignore_errors=True)
    dizer(f"caso guardado: {len(nomes)} arquivo(s), {tamanho / 1e6:.1f} MB")
    return len(nomes)


def apagar(pedido):
    """
    Tira do servidor os casos deste módulo que o Claude já leu, pelos nomes do pedido. O que ficou pronto depois da
    exportação (as vozes que saíam junto da gravação) não está nele e fica para a próxima. Quantos saíram.
    """
    lidos = set(pedido.split())
    meus = [nome for nome in casos_robo.casos() if nome in lidos and nome.rstrip("+").endswith("-" + ACAO_DO_CASO)]
    for nome in meus:
        shutil.rmtree(os.path.join(casos_robo.PASTA, nome), ignore_errors=True)
    dizer(f"casos do tutorial apagados: {len(meus)} (ficam {len(casos_robo.casos())})")
    return len(meus)


def _parar_direito(_sinal, _quadro):
    # Parado de fora (o prazo do GitHub, a ligação que caiu): a saída passa pelos finally, que devolvem a letra.
    raise SystemExit(3)


def main(argumentos):
    if argumentos not in (["passos"], ["vozes"], ["apagar"]):
        print(__doc__)
        return 2
    for sinal in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sinal, _parar_direito)
    # Os módulos que ele usa logam endereços e nomes, e o log do Actions é público.
    logging.disable(logging.CRITICAL)
    if argumentos == ["apagar"]:
        apagar(sys.stdin.read())
        return 0
    limpar_as_sobras()
    pedido, certo = sys.stdin.read(), False
    try:
        if argumentos == ["vozes"]:
            certo = gravar_vozes(pedido)
        else:
            try:
                passos = separar(pedido)
            except ValueError as e:
                dizer(str(e))
                return 1
            if not passos:
                dizer("nenhum passo")
                return 1
            certo = entre_as_aulas(lambda: no_celular(passos))
    finally:
        guardar_no_caso(argumentos[0])
        logging.disable(logging.NOTSET)
    return 0 if certo else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
