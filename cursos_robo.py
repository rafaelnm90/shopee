#!/usr/bin/env python3
"""
Aulas de um curso gravadas pelo celular do robô, para o Claude estudar (P288 3, 22/11/2026).

O Rafael escolheu que o Motorola do robô grave as aulas do curso: o celular toca a aula no
Chrome e o servidor grava a imagem e o som dele pela mesma ligação do adb, com o scrcpy, sem
arquivo no celular (a memória dele não enche) e sem tocar em nada nele (sem o controle do
scrcpy). Da gravação saem a fala, pelo reconhecimento de voz, e as folhas de quadros, que vão
cifradas ao Claude pelos casos (casos_robo); o vídeo é apagado logo depois. O conteúdo do curso
nunca vai ao log nem ao repositório: o log diz só números (duração, brilho, volume, palavras).
Gravação preta ou muda quer dizer que o player não deixa gravar, e aí a gravação para (P288 3).

Quem usa: o explorar (passo gravar:SEGUNDOS do postador_shopee_video, no celular) e o
android.yml (instalar-gravador, que roda o `instalar` daqui).
Decisão do Rafael: DECISOES.md, Trabalho com o Claude.
"""
import bz2
import hashlib
import io
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from PIL import Image, ImageChops, ImageStat

import codigo_do_email
import db
import registro_processos
import videos
from fuso import fuso_horario

# O scrcpy numa versão fixa, compilado no servidor: o do apt do Ubuntu é antigo e não grava o som.
# A parte que vai ao celular vem pronta da página da versão, conferida pelo SHA-256 que a própria
# versão publica (no install_release.sh dela).
VERSAO_DO_GRAVADOR = "3.1"
REPOSITORIO_DO_GRAVADOR = "https://github.com/Genymobile/scrcpy"
URL_DA_PARTE_DO_CELULAR = (f"{REPOSITORIO_DO_GRAVADOR}/releases/download/v{VERSAO_DO_GRAVADOR}/"
                           f"scrcpy-server-v{VERSAO_DO_GRAVADOR}")
SHA256_DA_PARTE_DO_CELULAR = "958f0944a62f23b1f33a16e9eb14844c1a04b882ca175a738c16d23cb22b86c0"
PASTA_DO_GRAVADOR = os.path.expanduser("~/scrcpy")
PACOTES_DO_GRAVADOR = (
    "ffmpeg", "libsdl2-2.0-0", "gcc", "git", "pkg-config", "meson", "ninja-build", "libsdl2-dev",
    "libavcodec-dev", "libavdevice-dev", "libavformat-dev", "libavutil-dev", "libswresample-dev",
    "libusb-1.0-0-dev")
# O leitor do texto das fotos da tela das aulas (o tesseract, de graça, com o português; P331 1).
PACOTES_DO_LEITOR = ("tesseract-ocr", "tesseract-ocr-por")

# A gravação: nítida o bastante para ler as letras dos slides no vídeo da aula, que no Chrome em pé ocupa só a largura
# da tela (P331 1), sem encher o disco do servidor (uns 1,8 GB por hora, que saem depois de lida; a noite só grava com o
# disco abaixo de LIMITE_DO_DISCO).
LADO_MAIOR = 1920
QUADROS_POR_SEGUNDO = 15
TAXA_DO_VIDEO = "4M"
TAXA_DO_SOM = "64K"
# Segundos a mais que a gravação, para o scrcpy abrir, fechar o arquivo e sair.
FOLGA_DO_GRAVADOR = 60
# O passo gravar do explorar é um teste curto, dentro do tempo do android.yml.
PADRAO_NO_EXPLORAR = 20
MAXIMO_NO_EXPLORAR = 180

# Para o Claude: até 40 quadros espalhados, em folhas de 5, como os vídeos do Rafael.
QUADROS_PARA_O_CLAUDE = 40
# Abaixo disto, na média de 0 a 255 de alguns quadros pequenos, a imagem saiu escura.
BRILHO_DO_PRETO = 8
# A escura não é a preta (P373 1, 10/12/2026): o encontro gravado com a tela compartilhada pequena no meio de um quadro
# preto (a aula 21 do curso 7) dá brilho 6 em toda gravação, com a fala inteira. A escura, de brilho 1 para cima, com a
# fala ouvida (pelo menos PALAVRAS_DA_ESCURA por minuto) serve; só o preto puro (0), do player que não deixa gravar a
# imagem, e a escura sem fala continuam sendo a imagem preta, que para a vez.
PALAVRAS_DA_ESCURA = 5
IMAGEM_PRETA = "a imagem saiu preta"
SOM_MUDO = "o som saiu mudo"
QUADROS_DO_BRILHO = 6
LARGURA_DO_BRILHO = 160
# A medida do volume (o loudnorm do videos.volume_do_som) lê o som inteiro: numa aula de 3h11 (27/11), ela passou
# do prazo de sempre e saiu vazia. O prazo cresce com a duração: PRAZO_DO_VOLUME mais PRAZO_DO_VOLUME_POR_HORA a
# cada hora gravada, perto do dobro do que a medida leva.
PRAZO_DO_VOLUME = 120
PRAZO_DO_VOLUME_POR_HORA = 120

# O curso abre no Chrome do celular, pelo link guardado no Acessos do Servidor 🔐, e o robô faz o login
# com o e-mail e a senha que o Rafael mandou ao Claude (pedido dele, 22/11). Nada disso vai ao log.
# O link abre sempre na mesma aba do Chrome (a marca do robô no pedido), sem juntar abas a cada vez.
PACOTE_DO_CHROME = "com.android.chrome"
ABA_DO_ROBO = "cursos_robo"
# O site leva alguns segundos para entrar: a página de login é conferida de 2 em 2 s, até 20 s.
ESPERA_DO_LOGIN = 20
ESPERA_DA_TELA_DO_CODIGO = 8        # s: a página do código abre um pouco depois da senha
PASSO_DA_ESPERA = 2

# O som chega ao servidor no volume de mídia do celular (P291 1): o robô o lê e o muda pelo adb, sem tocar
# na tela nem abrir o painel de volume, e o vídeo da aula é lido, pausado e tocado pela sessão de mídia do
# Chrome (o estado e o tempo; o título da aula, que a sessão também tem, nunca sai daqui).
FLUXO_DE_MIDIA = 3
ESTADOS_DA_MIDIA = {0: "sem vídeo", 1: "parado", 2: "pausado", 3: "tocando", 6: "carregando", 7: "com erro"}
TOCANDO = 3
CARREGANDO = 6
QUASE_NORMAL = 0.02         # a velocidade do vídeo a até este tanto de 1x é a normal
TECLAS_DA_MIDIA = {"pausar": "KEYCODE_MEDIA_PAUSE", "tocar": "KEYCODE_MEDIA_PLAY", "voltar": "KEYCODE_MEDIA_REWIND"}
# O que a sessão de mídia aceita, pelos números do Android (as ações do PlaybackState).
ACOES_DA_MIDIA = {8: "voltar uns segundos", 16: "a de antes", 32: "a seguinte", 64: "avançar uns segundos", 256: "ir a um ponto"}

# O que o scrcpy escreve no erro vira um motivo fixo: a saída dele traz o endereço do celular.
MOTIVOS_DO_GRAVADOR = (
    (re.compile(r"could not find|not found|offline|unauthorized|no devices", re.I),
     "o celular não respondeu ao gravador"),
    (re.compile(r"audio", re.I), "o som do celular não pôde ser gravado"),
    (re.compile(r"encod", re.I), "o celular não conseguiu codificar a imagem"),
)


def versao_instalada(rodar=subprocess.run):
    """A versão do scrcpy do servidor ("3.1"), ou "" sem ele."""
    caminho = shutil.which("scrcpy")
    if not caminho:
        return ""
    try:
        saida = rodar([caminho, "--version"], capture_output=True, text=True, timeout=30).stdout or ""
    except (OSError, subprocess.SubprocessError):
        return ""
    achado = re.search(r"scrcpy (\d+(?:\.\d+)+)", saida)
    return achado.group(1) if achado else ""


def _passo(nome, rodar, comando, timeout, pasta=None):
    """Um passo da instalação; o log diz se deu certo e, na falha, o código e o fim do erro da ferramenta."""
    try:
        feito = rodar(comando, capture_output=True, text=True, timeout=timeout, cwd=pasta)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"{nome}: falhou ({type(e).__name__})")
        return False
    if feito.returncode != 0:
        print(f"{nome}: falhou (código {feito.returncode})")
        for linha in (feito.stderr or "").strip().splitlines()[-5:]:
            print(f"  {linha[:200]}")
        return False
    print(f"{nome}: ok")
    return True


def baixar_a_parte_do_celular(destino, abrir=urllib.request.urlopen):
    """Baixa a parte do scrcpy que vai ao celular e confere o SHA-256 da versão. True se bateu."""
    try:
        with abrir(URL_DA_PARTE_DO_CELULAR, timeout=120) as resposta:
            dados = resposta.read()
    except Exception as e:
        print(f"parte do celular: não baixou ({type(e).__name__})")
        return False
    if hashlib.sha256(dados).hexdigest() != SHA256_DA_PARTE_DO_CELULAR:
        print("parte do celular: o SHA-256 não bate com o da versão; nada foi instalado")
        return False
    with open(destino, "wb") as arquivo:
        arquivo.write(dados)
    print("parte do celular: ok (SHA-256 conferido)")
    return True


def instalar(rodar=subprocess.run, abrir=urllib.request.urlopen):
    """
    Instala no servidor o scrcpy da VERSAO_DO_GRAVADOR, só se ainda não está: os pacotes do apt, o
    código da versão, a parte do celular conferida e o programa compilado. True se terminou instalado.
    """
    print("== Gravador das aulas (scrcpy)")
    if versao_instalada(rodar) == VERSAO_DO_GRAVADOR:
        print(f"gravador: já instalado (scrcpy {VERSAO_DO_GRAVADOR})")
        return instalar_o_leitor(rodar)
    if not _passo("lista de pacotes", rodar, ["sudo", "-n", "apt-get", "update", "-qq"], 600):
        return False
    if not _passo("pacotes do gravador", rodar, ["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get",
                                                 "install", "-y", "-qq", *PACOTES_DO_GRAVADOR, *PACOTES_DO_LEITOR],
                  1800):
        return False
    shutil.rmtree(PASTA_DO_GRAVADOR, ignore_errors=True)
    if not _passo("código da versão", rodar, ["git", "clone", "-q", "--depth", "1", "--branch",
                                              f"v{VERSAO_DO_GRAVADOR}", REPOSITORIO_DO_GRAVADOR,
                                              PASTA_DO_GRAVADOR], 600):
        return False
    if not baixar_a_parte_do_celular(os.path.join(PASTA_DO_GRAVADOR, "scrcpy-server"), abrir):
        return False
    if not _passo("preparar a compilação", rodar, ["meson", "setup", "build-auto", "--buildtype=release", "--strip",
                                                   "-Db_lto=true", "-Dprebuilt_server=scrcpy-server"],
                  600, pasta=PASTA_DO_GRAVADOR):
        return False
    if not _passo("compilar", rodar, ["ninja", "-C", "build-auto"], 1800, pasta=PASTA_DO_GRAVADOR):
        return False
    if not _passo("instalar", rodar, ["sudo", "-n", "ninja", "-C", "build-auto", "install"], 600,
                  pasta=PASTA_DO_GRAVADOR):
        return False
    versao = versao_instalada(rodar)
    print(f"gravador: instalado (scrcpy {versao})" if versao else "gravador: não respondeu depois de instalado")
    return versao == VERSAO_DO_GRAVADOR


def instalar_o_leitor(rodar=subprocess.run):
    """O leitor do texto das fotos da tela (PACOTES_DO_LEITOR), só se ainda não está. True se terminou instalado."""
    if shutil.which("tesseract"):
        print("leitor do texto: já instalado")
        return True
    if not _passo("lista de pacotes", rodar, ["sudo", "-n", "apt-get", "update", "-qq"], 600):
        return False
    if not _passo("pacotes do leitor do texto", rodar, ["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive",
                                                        "apt-get", "install", "-y", "-qq", *PACOTES_DO_LEITOR], 1800):
        return False
    instalado = bool(shutil.which("tesseract"))
    print("leitor do texto: instalado" if instalado else "leitor do texto: não apareceu depois de instalado")
    return instalado


def comando_do_gravador(alvo, segundos, destino):
    """O scrcpy que grava sem janela, sem tocar no celular e sem passar do tempo."""
    # --require-audio: sem o som da gravação, o gravador para. Gravando o som, o alto-falante do celular fica
    # mudo; sem ele, a aula tocaria alto no quarto do Rafael (pedido dele, 22/11/2026).
    return ["scrcpy", "-s", alvo, "--no-window", "--no-playback", "--no-control", "--require-audio",
            f"--record={destino}", "--record-format=mkv", f"--time-limit={int(segundos)}",
            f"--max-size={LADO_MAIOR}", f"--max-fps={QUADROS_POR_SEGUNDO}",
            f"--video-bit-rate={TAXA_DO_VIDEO}", f"--audio-bit-rate={TAXA_DO_SOM}"]


def motivo_da_falha(saida):
    """O motivo fixo de uma gravação que não saiu, pela saída do scrcpy (que nunca vai ao log)."""
    for padrao, motivo in MOTIVOS_DO_GRAVADOR:
        if padrao.search(saida or ""):
            return motivo
    return "a gravação não saiu"


def gravar(alvo, segundos, destino, rodar=subprocess.run):
    """
    Grava a tela e o som do celular (alvo, o "ip:porta" do adb) por esses segundos em destino (.mkv),
    sem janela e sem tocar em nada nele. Devolve (ok, motivo fixo, sem nada do celular).
    """
    # Sem tela no servidor: o scrcpy não abre janela nem som, e o SDL não procura nenhum dos dois.
    ambiente = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
    try:
        feito = rodar(comando_do_gravador(alvo, segundos, destino), capture_output=True, text=True,
                      timeout=segundos + FOLGA_DO_GRAVADOR, env=ambiente)
    except FileNotFoundError:
        return False, "o gravador não está instalado (android.yml, instalar-gravador)"
    except subprocess.TimeoutExpired:
        return False, "o gravador não terminou no prazo"
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"o gravador não abriu ({type(e).__name__})"
    if not os.path.exists(destino) or os.path.getsize(destino) == 0:
        return False, motivo_da_falha(getattr(feito, "stderr", ""))
    return True, "gravado"


def brilho(arquivo):
    """A média do brilho (0 a 255) de alguns quadros pequenos espalhados; None sem quadros."""
    medidas = []
    with tempfile.TemporaryDirectory() as pasta:
        for i in range(videos.quadros(arquivo, pasta, QUADROS_DO_BRILHO, LARGURA_DO_BRILHO)):
            caminho = os.path.join(pasta, f"quadro_{i + 1}.jpg")
            if os.path.exists(caminho):
                with Image.open(caminho) as imagem:
                    medidas.append(ImageStat.Stat(imagem.convert("L")).mean[0])
    return round(sum(medidas) / len(medidas)) if medidas else None


def prazo_do_volume(segundos):
    """O prazo (s) da medida do volume de uma gravação de `segundos`: PRAZO_DO_VOLUME e PRAZO_DO_VOLUME_POR_HORA."""
    return PRAZO_DO_VOLUME + round(max(0.0, segundos or 0) * PRAZO_DO_VOLUME_POR_HORA / 3600)


def numeros(arquivo):
    """Os números da gravação, nada do conteúdo: segundos, se tem a trilha de som, o volume (LUFS) e o brilho."""
    tem_som = videos.tem_audio(arquivo)
    segundos = videos.duracao(arquivo)
    volume = videos.volume_do_som(arquivo, timeout=prazo_do_volume(segundos)) if tem_som else None
    return {"segundos": round(segundos), "tem_som": tem_som,
            "som": None if volume is None else round(volume, 1), "brilho": brilho(arquivo)}


def escura_com_fala(medidos, palavras):
    """A imagem escura, mas não o preto puro, com a fala ouvida na gravação inteira (P373 1)?"""
    minutos = (medidos.get("segundos") or 0) / 60
    return bool(medidos.get("brilho")) and bool(palavras) and palavras >= PALAVRAS_DA_ESCURA * minutos


def problema(medidos, palavras=None):
    """
    O que impede usar a gravação; "" quando ela serve. Preta ou muda: o player não deixa gravar (P288 3); a escura com
    a fala ouvida serve (P373 1). O som baixo em que a fala foi reconhecida (palavras) serve: o player deixou gravar, e
    o que está baixo é o volume do celular (Motorola, 22/11/2026: uma aula a -61,5 LUFS, com 180 palavras reconhecidas
    em 60 s).
    """
    if not medidos.get("segundos"):
        return "a gravação saiu vazia"
    escura = medidos.get("brilho") is None or medidos["brilho"] < BRILHO_DO_PRETO
    if escura and not escura_com_fala(medidos, palavras):
        return IMAGEM_PRETA
    if not medidos.get("tem_som"):
        return "a gravação saiu sem o som"
    if (medidos.get("som") is None or medidos["som"] <= videos.VOLUME_DO_MUDO) and not palavras:
        return SOM_MUDO
    return ""


def sem_voz_na_pagina(curso, medidos, sem_som):
    """
    O vídeo que uma aula recomenda (CURSO_DO_YOUTUBE) tocou com o som da página do começo ao fim, mas sem voz nenhuma e baixo demais? Ele
    serve, e o Claude o lê pelas legendas da tela: em 1/01/2027, um tutorial do TikTok só com uma música bem baixa era recusado como mudo, e
    a vez parava nele de 15 em 15 min. sem_som: os trechos calados da gravação (trechos_sem_som), menos da metade dela.
    """
    segundos = medidos.get("segundos") or 0
    return (int(curso) == CURSO_DO_YOUTUBE and medidos.get("som") is not None and sem_som is not None
            and sum(fim - inicio for inicio, fim in sem_som) * 2 < segundos)


def para_o_claude(arquivo, pasta, quadros=QUADROS_PARA_O_CLAUDE):
    """
    Grava na pasta (a de um caso ou de uma aula, que vai cifrada ao Claude) as folhas de até `quadros`
    quadros e a fala (fala.txt, com o segundo de cada trecho). Devolve (folhas, palavras); palavras é None
    quando não deu para ouvir.
    """
    folhas = videos.folhas_de_quadros(arquivo, pasta, quadros)
    return folhas, _palavras(_fala_para_o_claude(arquivo, pasta))


def _fala_para_o_claude(arquivo, pasta):
    """A fala do vídeo no fala.txt da pasta, com o segundo de cada trecho: os trechos, ou None sem dar para ouvir."""
    trechos = videos.fala_em_trechos(arquivo)
    if trechos is None:
        return None
    with open(os.path.join(pasta, "fala.txt"), "w", encoding="utf-8") as saida:
        for inicio, texto in trechos:
            saida.write(f"[{inicio:7.1f}s] {texto}\n")
    return trechos


def _palavras(trechos):
    return None if trechos is None else sum(len(texto.split()) for _inicio, texto in trechos)


def aula_para_o_claude(arquivo, pasta, recorte=None, numeros=None):
    """A aula para o Claude (P331 1): a fala (fala.txt) e as fotos da tela com o texto de cada uma
    (telas_para_o_claude). Devolve (folhas, palavras, fotos); palavras é None quando não deu para ouvir. numeros: como
    no telas_para_o_claude."""
    trechos = _fala_para_o_claude(arquivo, pasta)
    folhas, fotos = telas_para_o_claude(arquivo, pasta, recorte, trechos, numeros=numeros)
    return folhas, _palavras(trechos), fotos


# O texto de cada foto da tela, lido pelo próprio servidor, de graça (PACOTES_DO_LEITOR, P331 1), para o Claude achar o
# que está escrito em cada tela junto da fala: a foto em cinza, AUMENTO_PARA_LER vezes maior (as letras pequenas do
# vídeo leem melhor assim). Sem PALAVRAS_DO_TEXTO palavras de 3 letras ou mais, a foto fica sem texto: o que o leitor
# acha numa imagem sem letras (um rosto, um produto) são riscos soltos.
LINGUA_DO_TEXTO = "por"
AUMENTO_PARA_LER = 2
PALAVRAS_DO_TEXTO = 3
LETRAS_DO_TEXTO = 600
# A frase falada de uma foto: o trecho da fala que começou até 1 s depois dela, há no máximo FALA_PERTO s.
FALA_PERTO = 30


def texto_que_vale(texto):
    """O texto do leitor numa linha só, até LETRAS_DO_TEXTO; "" sem PALAVRAS_DO_TEXTO palavras de verdade."""
    texto = " ".join((texto or "").split())
    if len(re.findall(r"[^\W\d_]{3,}", texto)) < PALAVRAS_DO_TEXTO:
        return ""
    return texto[:LETRAS_DO_TEXTO]


def texto_da_tela(foto, rodar=subprocess.run):
    """O texto que aparece numa foto da tela, pelo leitor; "" sem ele instalado, sem texto ou com o leitor calado."""
    if not shutil.which("tesseract"):
        return ""
    with tempfile.TemporaryDirectory() as pasta:
        maior = os.path.join(pasta, "maior.png")
        try:
            with Image.open(foto) as imagem:
                imagem.convert("L").resize((imagem.width * AUMENTO_PARA_LER, imagem.height * AUMENTO_PARA_LER),
                                           Image.Resampling.LANCZOS).save(maior)
            feito = rodar(["tesseract", maior, "stdout", "-l", LINGUA_DO_TEXTO], capture_output=True, text=True,
                          timeout=120, env={**os.environ, "OMP_THREAD_LIMIT": "1"})
        except (OSError, subprocess.SubprocessError):
            return ""
    return texto_que_vale(feito.stdout) if feito.returncode == 0 else ""


def frase_na_hora(trechos, segundo):
    """A frase falada no segundo de uma foto (FALA_PERTO); "" sem fala perto dele."""
    antes = [(inicio, texto) for inicio, texto in trechos or [] if inicio <= segundo + 1]
    if not antes or segundo - antes[-1][0] > FALA_PERTO:
        return ""
    return antes[-1][1]


# Na aula ao vivo, o rosto de quem fala se mexe e dá uma foto a cada 2 s: a 304 do curso 25 (1h48) deu 3.058 fotos e
# levou 2 h para ser lida, com o leitor numa foto por vez, mais que a gravação da aula seguinte. O leitor olha a 1ª foto,
# uma a cada PASSO_DA_CENA s, toda a que muda muito da última olhada (outra pessoa, um slide) e a de antes dela: a
# diferença média em MINIATURA_DA_CENA passa de MESMA_CENA (0 a 255; medida na 304, a mesma pessoa se mexendo dá de 4 a
# 47, e a troca de pessoa, de 59 a 88). As do meio só ficam quando apareceu algo escrito entre duas olhadas
# (PALAVRAS_NOVAS); as outras são a mesma cena e estão no vídeo de todos os segundos (P337 1). LEITORES leitores ao mesmo
# tempo, um núcleo cada. Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Trabalho com o Claude.
PASSO_DA_CENA = 10
MESMA_CENA = 50
MINIATURA_DA_CENA = (32, 18)
PALAVRAS_NOVAS = 2
LEITORES = 3


def _palavras_da_tela(texto):
    return set(re.findall(r"\w{3,}", (texto or "").casefold()))


def fotos_com_novidade(fotos, pasta, ler):
    """
    (as fotos [(segundo, nome)] que ficam, {segundo: o texto dela}): as olhadas (PASSO_DA_CENA e MESMA_CENA) e as do meio
    de duas olhadas com algo escrito de novo na segunda.
    """
    olhadas, ultima = [], None
    for posicao, (segundo, nome) in enumerate(fotos):
        with Image.open(os.path.join(pasta, nome)) as imagem:
            cena = imagem.convert("L").resize(MINIATURA_DA_CENA, Image.Resampling.BOX)
        mudou = ultima is not None and ImageStat.Stat(ImageChops.difference(cena, ultima[1])).mean[0] > MESMA_CENA
        if mudou and olhadas[-1] != posicao - 1:
            olhadas.append(posicao - 1)             # como a cena de antes ficou: o slide com todas as linhas
        if ultima is None or mudou or posicao == len(fotos) - 1 or segundo - ultima[0] >= PASSO_DA_CENA:
            olhadas.append(posicao)
            ultima = (segundo, cena)
    with ThreadPoolExecutor(LEITORES) as leitores:
        def lidas(posicoes):
            return dict(zip(posicoes, leitores.map(lambda i: ler(os.path.join(pasta, fotos[i][1])), posicoes)))
        textos = lidas(olhadas)
        textos.update(lidas([
            posicao for uma, outra in zip(olhadas, olhadas[1:])
            if len(_palavras_da_tela(textos[outra]) - _palavras_da_tela(textos[uma])) >= PALAVRAS_NOVAS
            for posicao in range(uma + 1, outra)]))
    return [fotos[i] for i in sorted(textos)], {fotos[i][0]: texto for i, texto in textos.items()}


def telas_para_o_claude(arquivo, pasta, recorte=None, trechos=None, ler=None, numeros=None):
    """
    As fotos da tela da aula (videos.fotos_da_tela, só no recorte do vídeo da aula quando ele vem) em folhas na pasta
    (telas_001.jpg...) e o telas.txt: o minuto de cada foto, a folha e o lugar dela, a frase falada nessa hora e o texto
    da tela. A da mesma cena sem nada escrito de novo fica de fora (fotos_com_novidade), e as soltas saem depois de lidas
    e postas nas folhas. Devolve (folhas, fotos). numeros (um dict), quando vem, ganha as candidatas e as repetidas do
    videos.fotos_da_tela e as "parecidas" que ficaram de fora.
    """
    todas = videos.fotos_da_tela(arquivo, pasta, recorte, numeros=numeros)
    fotos, textos = fotos_com_novidade(todas, pasta, ler or texto_da_tela)
    for _segundo, nome in set(todas) - set(fotos):
        os.remove(os.path.join(pasta, nome))
    parecidas = len(todas) - len(fotos)
    if numeros is not None:
        numeros["parecidas"] = parecidas
    folhas = videos.folhas_das_fotos(fotos, pasta)
    for _segundo, nome in fotos:
        os.remove(os.path.join(pasta, nome))
    with open(os.path.join(pasta, "telas.txt"), "w", encoding="utf-8") as saida:
        saida.write("As fotos da tela da aula, na ordem: o minuto, a folha e a foto nela (de cima para baixo), a frase "
                    "falada nessa hora e o texto da tela, lido pelo servidor.\n")
        if parecidas:
            saida.write(f"{parecidas} foto(s) da mesma cena, sem nada escrito de novo, ficaram de fora: fica uma a cada "
                        f"{PASSO_DA_CENA} s, e o resto está no vídeo de todos os segundos.\n")
        for nome_da_folha, segundos in folhas:
            for lugar, segundo in enumerate(segundos, 1):
                saida.write(f"\n[{videos.minuto_do_video(segundo)}] {nome_da_folha}, foto {lugar}\n")
                frase = frase_na_hora(trechos, segundo)
                if frase:
                    saida.write(f"  fala: {frase}\n")
                if textos.get(segundo):
                    saida.write(f"  tela: {textos[segundo]}\n")
        cortadas = (numeros or {}).get("cortadas") or []
        if cortadas:
            # P337 1: as fotos que passaram da trava, para o Claude puxar do vídeo de todos os segundos.
            saida.write("\nFotos que passaram da trava de fotos por minuto (puxar do vídeo de todos os segundos): "
                        + ", ".join(videos.minuto_do_video(segundo) for segundo in cortadas) + "\n")
    return len(folhas), len(fotos)


def linha_dos_numeros(medidos, folhas=None, palavras=None):
    """A linha do log de uma gravação: só números."""
    if medidos.get("som") is not None:
        som = f"som {medidos['som']} LUFS"
    else:
        som = "som mudo" if medidos.get("tem_som") else "sem a trilha de som"
    partes = [f"{medidos.get('segundos', 0)} s",
              f"brilho {medidos['brilho']}" if medidos.get("brilho") is not None else "sem quadros", som]
    if folhas is not None:
        partes.append(f"{folhas} folha(s) de quadros")
    if palavras is not None:
        partes.append(f"{palavras} palavra(s) na fala")
    return ", ".join(partes)


def _saida(d, partes):
    """O que um comando no celular escreveu; "" quando ele não respondeu."""
    try:
        return getattr(d.shell(partes), "output", "") or ""
    except Exception:
        return ""


def ler_o_volume(texto):
    """(atual, máximo) do volume na resposta do Android ("volume is 4 in range [0..15]"); None sem ela."""
    achado = re.search(r"volume is (\d+) in range \[(\d+)\.\.(\d+)\]", texto or "")
    return (int(achado.group(1)), int(achado.group(3))) if achado else None


def volume_de_midia(d):
    """(atual, máximo) do volume de mídia do celular, pelo adb; None quando o Android não disse."""
    return ler_o_volume(_saida(d, ["cmd", "media_session", "volume", "--stream", str(FLUXO_DE_MIDIA), "--get"]))


def mudar_o_volume(d, indice):
    """Põe o volume de mídia nesse ponto, sem o painel de volume na tela, e devolve o que ficou (atual, máximo)."""
    _saida(d, ["cmd", "media_session", "volume", "--stream", str(FLUXO_DE_MIDIA), "--set", str(int(indice))])
    return volume_de_midia(d)


def estado_da_midia(texto, agora_ms=None, pacote=PACOTE_DO_CHROME):
    """
    Na saída do dumpsys media_session, a sessão de mídia do Chrome: {"estado", "posicao"}; com mais de uma, a
    que está tocando. None sem sessão do Chrome. A posição, em segundos, é a que o Chrome anotou e, com o
    vídeo tocando e o relógio do celular (agora_ms, o tempo desde que ele ligou, o mesmo da sessão), a de
    agora. O "tocando" com a velocidade 0 está carregando, e a imagem não anda: em 27/12/2026, a aula 4 do curso 32 ficou
    quase 2 h assim, no 1º quadro. O vídeo que toca mais depressa ou mais devagar que o normal leva também a "velocidade".
    Só o estado e o tempo: o título da aula, que a sessão também tem, nunca sai daqui.
    """
    sessoes = []
    for linha in (texto or "").splitlines():
        achado = re.match(r"\s*package=(\S+)", linha)
        if achado:
            sessoes.append({"pacote": achado.group(1)})
            continue
        achado = re.search(r"state=PlaybackState \{state=(?:[A-Za-z_]+\()?(\d+)\)?, position=(-?\d+)", linha)
        if achado and sessoes and "codigo" not in sessoes[-1]:
            velocidade = re.search(r"speed=(-?[\d.]+)", linha)
            atualizado = re.search(r"updated=(\d+)", linha)
            sessoes[-1].update(codigo=int(achado.group(1)), posicao=max(0, int(achado.group(2))),
                               velocidade=float(velocidade.group(1)) if velocidade else None,
                               atualizado=int(atualizado.group(1)) if atualizado else 0)
    do_pacote = [s for s in sessoes if s["pacote"] == pacote and "codigo" in s]
    if not do_pacote:
        return None
    escolhida = next((s for s in do_pacote if s["codigo"] == TOCANDO), do_pacote[0])
    posicao, codigo = escolhida["posicao"], escolhida["codigo"]
    if codigo == TOCANDO and escolhida["velocidade"] == 0:
        codigo = CARREGANDO
    if agora_ms and codigo == TOCANDO and 0 < escolhida["atualizado"] < agora_ms:
        posicao += (agora_ms - escolhida["atualizado"]) * max(0.0, escolhida["velocidade"] or 0.0)
    midia = {"estado": ESTADOS_DA_MIDIA.get(codigo, "outro"), "posicao": int(posicao) // 1000}
    if codigo == TOCANDO and (escolhida["velocidade"] or 0) > 0 and abs(escolhida["velocidade"] - 1) > QUASE_NORMAL:
        midia["velocidade"] = escolhida["velocidade"]
    return midia


def acoes_da_midia(texto, pacote=PACOTE_DO_CHROME):
    """O que a sessão de mídia do Chrome aceita, na saída do dumpsys media_session: os nomes do ACOES_DA_MIDIA; [] sem nenhum."""
    do_pacote, todas = False, 0
    for linha in (texto or "").splitlines():
        achado = re.match(r"\s*package=(\S+)", linha)
        if achado:
            do_pacote = achado.group(1) == pacote
        achado = re.search(r"state=PlaybackState \{.*\bactions=(\d+)", linha)
        if achado and do_pacote:
            todas |= int(achado.group(1))
    return [nome for numero, nome in ACOES_DA_MIDIA.items() if todas & numero]


def relogio_do_celular(d):
    """O tempo desde que o celular ligou, em ms (o relógio que a sessão de mídia usa); None sem ele."""
    achado = re.match(r"\s*(\d+(?:\.\d+)?)\s", _saida(d, ["cat", "/proc/uptime"]))
    return int(float(achado.group(1)) * 1000) if achado else None


def midia_do_chrome(d):
    """
    O estado do vídeo no Chrome do celular agora (estado_da_midia); None sem vídeo nele. "sem_hora": tocando, e o celular não disse
    as horas nem na 2ª vez; a posição é então a de quando ele começou a tocar, como se o vídeo tivesse voltado ao começo.
    """
    texto = _saida(d, ["dumpsys", "media_session"])
    if not texto:
        return None
    relogio = relogio_do_celular(d)
    if relogio is None:
        relogio = relogio_do_celular(d)
    midia = estado_da_midia(texto, relogio)
    if midia and relogio is None and midia["estado"] == ESTADOS_DA_MIDIA[TOCANDO]:
        midia["sem_hora"] = True
    return midia


def volume_no_explorar(d, argumento):
    """
    O passo volume do explorar (P291 1): sem número, lê o volume de mídia; com um, muda para ele e
    confere. O log diz só os números.
    """
    antes = volume_de_midia(d)
    if antes is None:
        return False, "o Android não disse o volume de mídia"
    if not argumento:
        return True, f"volume de mídia: {antes[0]} de {antes[1]}"
    try:
        indice = int(argumento)
    except ValueError:
        return False, "volume pede o número (ex.: volume:8)"
    if not 0 <= indice <= antes[1]:
        return False, f"volume vai de 0 a {antes[1]}"
    depois = mudar_o_volume(d, indice)
    if not depois or depois[0] != indice:
        return False, f"o volume de mídia não mudou (estava em {antes[0]} de {antes[1]})"
    return True, f"volume de mídia: de {antes[0]} para {depois[0]} de {depois[1]}"


def midia_no_explorar(d, argumento, pausa=time.sleep):
    """
    O passo midia do explorar: o estado do vídeo no Chrome e o que a sessão dele aceita; com pausar, tocar ou voltar, a tecla de mídia
    antes.
    """
    if argumento:
        tecla = TECLAS_DA_MIDIA.get(argumento.lower())
        if not tecla:
            return False, "midia lê o vídeo do Chrome (midia), pausa (midia:pausar), toca (midia:tocar) ou volta (midia:voltar)"
        _saida(d, ["input", "keyevent", tecla])
        pausa(2)
    midia = midia_do_chrome(d)
    aceita = acoes_da_midia(_saida(d, ["dumpsys", "media_session"])) if midia else []
    return True, descrever_a_midia(midia) + (f"; a sessão aceita {', '.join(aceita)}" if aceita else "")


def descrever_a_midia(midia):
    """O estado do vídeo no Chrome em palavras fixas e números (o log do explorar e o registro da aula)."""
    if not midia:
        return "sem vídeo no Chrome"
    velocidade = f", a {midia['velocidade']:g}x" if midia.get("velocidade") else ""
    return f"vídeo do Chrome: {midia['estado']}, em {midia['posicao']} s{velocidade}"


def acesso_do_curso():
    """{"link", "email", "senha"} do curso, do Acessos do Servidor 🔐; {} enquanto o Rafael não mandou."""
    import painel_acessos
    return painel_acessos.ler_acessos()["curso"]


def curso_guardado(numero):
    """
    O curso N (de 1 em diante) da lista dos cursos guardados para depois (Acessos do Servidor 🔐), com o tamanho da
    lista: ({nome, link, login, senha}, total), com {} quando não há o curso N.
    """
    import painel_acessos
    cursos = painel_acessos.ler_cursos()
    return (cursos[numero - 1] if 1 <= numero <= len(cursos) else {}), len(cursos)


def resumo_dos_guardados(valor_chave=None):
    """
    A lista dos cursos guardados para depois, pelo cursos_robo.yml (guardados), sem o celular: (as linhas do log, só
    com números e sim ou não, e o texto cifrado com a chave do servidor, com o número, o nome e o site de cada curso,
    que só o Claude abre). O login e a senha nunca entram, nem cifrados. Com ele, o Claude responde ao Rafael se um
    curso está cadastrado e acha o número dele para o abrir:curso:N (pergunta dele de 13/12/2026, às 16:56).
    """
    import painel_acessos
    import registro_privado
    from cryptography.fernet import Fernet
    cursos = painel_acessos.ler_cursos()
    linhas = [f"{len(cursos)} curso(s) na lista dos guardados para depois"]
    for numero, curso in enumerate(cursos, 1):
        tem = {campo: "sim" if curso.get(campo) else "não" for campo in ("link", "login", "senha")}
        linhas.append(f"curso {numero}: link {tem['link']}, login {tem['login']}, senha {tem['senha']}")
    lista = [{"numero": numero, "nome": curso.get("nome", ""),
              "site": urllib.parse.urlparse(curso.get("link", "")).netloc}
             for numero, curso in enumerate(cursos, 1)]
    cifrado = Fernet(valor_chave or registro_privado.chave()).encrypt(
        json.dumps(lista, ensure_ascii=False).encode()).decode()
    return linhas, cifrado


def endereco_cifrado(qual, valor_chave=None):
    """
    O endereço da aula qual (CURSO:AULA, os números da lista, como "4:15"), cifrado com a chave do servidor e sem chave de acesso dentro,
    para o Claude mandar ao Rafael a página que ele pede (pedido de 01/01/2027, às 22h21); "" sem a aula no mapa ou sem o endereço dela.
    """
    import registro_privado
    from cryptography.fernet import Fernet
    curso, _, aula = (qual or "").partition(":")
    lista = ((mapa_das_aulas()["cursos"].get(curso) or {}).get("lista") or []) if aula.isdigit() else []
    endereco = sem_a_chave_de_acesso(lista[int(aula) - 1].get("endereco")) if lista and 0 < int(aula) <= len(lista) else ""
    return Fernet(valor_chave or registro_privado.chave()).encrypt(endereco.encode()).decode() if endereco else ""


def abrir_o_curso(d, numero=None):
    """
    Abre no Chrome do celular o link do curso que o robô grava ou, com o número, o do curso N da lista dos guardados
    para depois: o Claude conhece os cursos que o Rafael guardou antes de eles entrarem na fila (pedido de 13/12/2026,
    às 16:16; DECISOES.md, Trabalho com o Claude). (ok, o que dizer no log, sem o link nem o nome).
    """
    if numero is None:
        link = acesso_do_curso().get("link")
        if not link:
            return False, "sem o link do curso no Acessos do Servidor"
    else:
        curso, total = curso_guardado(numero)
        link = curso.get("link")
        if not link:
            return False, f"não há o curso {numero} na lista dos guardados ({total} guardado(s))"
    d.shell(["am", "start", "-a", "android.intent.action.VIEW", "-d", link, "-p", PACOTE_DO_CHROME,
             "--es", "com.android.browser.application_id", ABA_DO_ROBO])
    return True, "curso aberto no Chrome" if numero is None else f"curso {numero} de {total} da lista aberto no Chrome"


def campos_do_login(xml):
    """Os centros (e-mail, senha) dos campos da página de login; None quando a tela não é a de login."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return None
    email = senha = None
    for no in raiz.iter("node"):
        caixa = re.fullmatch(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", no.get("bounds", ""))
        if (not no.get("class", "").endswith("EditText") or not caixa
                or no.get("resource-id", "").startswith(ID_DO_CHROME)):
            continue
        x1, y1, x2, y2 = map(int, caixa.groups())
        centro = ((x1 + x2) // 2, (y1 + y2) // 2)
        if no.get("password") == "true":
            senha = senha or centro
        else:
            email = email or centro
    return (email, senha) if email and senha else None


def campo_em_foco(xml):
    """Se o campo com o cursor é o de senha (True) ou outro (False); None sem campo com o cursor."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return None
    for no in raiz.iter("node"):
        if no.get("class", "").endswith("EditText") and no.get("focused") == "true":
            return no.get("password") == "true"
    return None


# O login em etapas, como o do curso guardado 1 (13/12/2026, às 20:09): a 1ª tela pede a escolha de como entrar ("Continuar com
# e-mail", "Continuar com WhatsApp" ou "Continuar com SMS"), a 2ª só o campo do e-mail e o Continuar, e a senha vem
# numa tela seguinte. O robô só escolhe a entrada pelo e-mail, nunca o WhatsApp, o SMS, o Google ou outro login de
# fora, nem o "Crie sua conta"; escreve o e-mail guardado, segue pelo Enter ou pelo botão da etapa (o rótulo inteiro,
# nunca um "Continuar com ...") e escreve a senha guardada só no campo de senha.
ETAPAS_DO_LOGIN = 5
ESPERA_DA_ETAPA = 4
ESCOLHAS_DO_EMAIL = ("continuar com e-mail", "continuar com email", "entrar com e-mail", "entrar com email")
# A porta da área de membros (o curso guardado 2, em 27/12/2026, às 16h32): com a sessão vencida, o endereço da aula leva a uma página sem
# campo nenhum, só com o "Fazer login com" e o nome da própria plataforma, e o e-mail e a senha vêm depois dela. O robô só toca nesse
# botão quando o nome dele é o do site da barra de endereço: no do Google, no da Apple ou noutro login de fora, nunca.
LOGIN_COM = re.compile(r"\bfazer login com (?P<quem>[a-z0-9 ]{4,40})$")
LOGINS_DE_FORA = ("google", "apple", "facebook", "microsoft", "whatsapp", "instagram", "tiktok")
# A conta já aberta na plataforma: cada produto do curso guardado 2 é de uma área de membros, e, com o login já feito numa delas, a porta
# da seguinte leva a "Escolha uma conta", com a conta que já entrou e o "Usar outra conta" (o curso 37, em 28/12/2026, às 5h48). O robô só
# toca na conta do acesso guardado, que entra sem a senha; sem ela na lista, vai pelo "Usar outra conta", que leva ao e-mail. O Google
# também tem uma tela com esse nome: no endereço de um login de fora, ou sem a barra à vista, nunca.
TITULO_DAS_CONTAS = "escolha uma conta"
OUTRA_CONTA = "usar outra conta"
BOTOES_DA_ETAPA = ("continuar", "proximo", "avancar", "entrar", "acessar")
PISTAS_DO_EMAIL = ("mail", "login", "usuario", "username")
PALAVRAS_DO_CODIGO = ("codigo", "code", "token")
PEDIU_O_CODIGO = "o site pediu um código para entrar"
PISTAS_DO_ENVIO = ("enviamos", "enviado", "mail", "digitos")
# O botão da tela do código que manda outro e-mail, tocado uma vez quando o 1º não chega (o do curso guardado 2 diz "Clique aqui
# para receber novamente"; 25/12/2026, 19h58).
RECEBER_DE_NOVO = ("receber novamente", "receber de novo", "reenviar", "enviar novamente", "enviar de novo")
BOTOES_DO_CODIGO = ("verificar", "confirmar", "validar", "enviar codigo") + BOTOES_DA_ETAPA
# O código que o site manda por e-mail: o robô o lê no Gmail do próprio celular, só o e-mail dele, e o escreve no campo
# (codigo_do_email), como o Rafael liberou em 25/12/2026 ("vc mesmo ver o código q eles mandam"). O site que também deixa entrar
# com a senha, num botão embaixo do código (o do curso guardado 3), vai pela senha guardada ("Acho melhor pela senha tbm", ele,
# no mesmo dia). DECISOES.md, Trabalho com o Claude. O teclado, que o site abre no código, cobre o botão: fecha antes.
ROTULOS_DA_SENHA = ("entrar com senha", "entrar com a senha", "usar senha", "usar a senha", "usar minha senha")
PACOTE_DO_TECLADO = ".inputmethod."
ESPERA_DA_SENHA = 12
ID_DO_CHROME = "com.android.chrome:id/"
# O teclado aberto cobre a parte de baixo da página, e o campo escondido por ele sai da leitura da tela: no curso guardado
# 2, em 25/12/2026, às 15h17, a senha ficou embaixo do teclado, e o login parou logo depois do e-mail. O Tab leva o
# cursor ao campo seguinte, e o Chrome sobe a página até ele.
TECLA_TAB = 61


def _texto_normal(texto):
    """O texto sem acento, em minúsculas e com os espaços juntos, para comparar os rótulos da página."""
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii")
    return " ".join(sem_acento.lower().split())


def _centro_do_no(no):
    """O centro do nó da leitura da tela, ou None sem as bordas."""
    caixa = re.fullmatch(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", no.get("bounds", ""))
    if not caixa:
        return None
    x1, y1, x2, y2 = map(int, caixa.groups())
    return (x1 + x2) // 2, (y1 + y2) // 2


def _login_do_proprio_site(rotulo, xml):
    """O botão com esse rótulo (_texto_normal) é o do login da própria plataforma, a do endereço na barra (LOGIN_COM)?"""
    login = LOGIN_COM.search(rotulo)
    if not login or login["quem"].startswith(LOGINS_DE_FORA):
        return False
    site = re.sub(r"[^a-z0-9]", "", _texto_normal(_sem_o_https(texto_da_barra(xml)).split("/")[0]))
    return login["quem"].replace(" ", "") in site


def contas_na_tela(xml):
    """As contas da tela "Escolha uma conta" da própria plataforma (TITULO_DAS_CONTAS): [(o rótulo, o centro)]. [] nas outras telas."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return []
    site = _texto_normal(_sem_o_https(texto_da_barra(xml)).split("/")[0])
    nos = [(no, _texto_normal(no.get("text") or no.get("content-desc") or "")) for no in raiz.iter("node")
           if not no.get("resource-id", "").startswith(ID_DO_CHROME)]
    if not site or any(fora in site for fora in LOGINS_DE_FORA) or not any(rotulo == TITULO_DAS_CONTAS for _no, rotulo in nos):
        return []
    return [(rotulo, _centro_do_no(no)) for no, rotulo in nos
            if no.get("clickable") == "true" and _centro_do_no(no) and ("@" in rotulo or rotulo == OUTRA_CONTA)]


def conta_para_entrar(xml, email):
    """O centro da conta desse e-mail na tela "Escolha uma conta" ou, sem ela, o do "Usar outra conta". None nas outras telas."""
    contas = contas_na_tela(xml)
    da_conta = next((centro for rotulo, centro in contas if _texto_normal(email) in rotulo.split()), None)
    return da_conta or next((centro for rotulo, centro in contas if rotulo == OUTRA_CONTA), None)


def etapa_do_login(xml):
    """
    A etapa do login em etapas que a tela mostra: ("escolha", o centro do "Continuar com e-mail" ou, na porta da área de
    membros, o do login da própria plataforma), ("email", o centro do campo, o centro do botão da etapa ou None),
    ("senha", o centro do campo, o do botão ou None), ("codigo", None), ("conta", None), a escolha da conta já aberta na
    plataforma (contas_na_tela), ou None, quando a tela não é uma etapa do login
    (também com o e-mail e a senha juntos, o caminho de sempre). Os campos do próprio Chrome, como a barra de endereço,
    não contam.
    """
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return None
    emails, senhas, outros, palavras = [], [], [], set()
    escolha = botao = None
    for no in raiz.iter("node"):
        centro = _centro_do_no(no)
        if not centro or no.get("resource-id", "").startswith(ID_DO_CHROME):
            continue
        rotulo = _texto_normal(no.get("text") or no.get("content-desc") or "")
        palavras.update(re.findall(r"[a-z]+", rotulo + " " + _texto_normal(no.get("hint", ""))))
        if no.get("class", "").endswith("EditText"):
            pistas = _texto_normal(" ".join(no.get(campo, "") for campo in ("resource-id", "hint", "text",
                                                                              "content-desc")))
            if no.get("password") == "true":
                senhas.append(centro)
            elif any(pista in pistas for pista in PISTAS_DO_EMAIL):
                emails.append(centro)
            else:
                outros.append(centro)
            continue
        if no.get("clickable") != "true":
            continue
        if escolha is None and (rotulo in ESCOLHAS_DO_EMAIL or _login_do_proprio_site(rotulo, xml)):
            escolha = centro
        elif rotulo in BOTOES_DA_ETAPA and botao is None:
            botao = centro
    if senhas and emails:
        return None
    if senhas:
        return "senha", senhas[0], botao
    if emails:
        return "email", emails[0], botao
    if outros and palavras & set(PALAVRAS_DO_CODIGO):
        return "codigo", None
    if escolha:
        return "escolha", escolha
    return ("conta", None) if contas_na_tela(xml) else None


# As janelas que o próprio Chrome abre embaixo da página: a do gerenciador de senhas ("touch to fill"), que oferece a
# senha salva quando um campo do login é tocado, e a de salvar a senha depois do login. Elas cobrem a página (a leitura
# da tela não mostra os campos com ela aberta, no Motorola, em 23/11/2026) e saem pela tecla voltar, sem escolher nada.
# Também a janela que o Chrome abre no meio da guia (o modal): desde 30/11/2026, às 07:49, a "Abrir PDF?" depois de
# cada documento baixado pelo Baixar da aula, com o "Sempre abrir PDFs baixados", o Cancelar e o Continuar. Com ela, a
# leitura da tela não mostra nada da página, e a aula ficava pela metade. Ela é respondida como o Rafael escolheu
# (P346 2, 30/11/2026): o "Sempre abrir PDFs baixados" marcado e o Continuar, nunca o Cancelar; o Chrome abre o
# documento numa guia nova, por cima da aula, e o robô fecha essa guia (_fechar_o_documento_aberto). As outras janelas
# saem pela tecla voltar, sem escolher nada.
# E o menu que o Chrome abre quando o dedo fica parado num link ou numa imagem da página (o toque longo: Abrir em nova
# guia, Copiar endereço do link, Baixar link...): ele cobre a página inteira, e a leitura da tela não mostra a barra de
# endereço com ele aberto. Em 09/12/2026, das 09:21 às 16:21, ele ficou aberto por cima de uma aula com um carrossel de
# imagens, e cada vez da gravação parou sem a barra (29 vezes). Também sai pela tecla voltar, sem escolher nada, e o
# registro conta cada vez que ele foi achado (MENU_DO_LINK_FECHADO).
MENU_DO_LINK = "com.android.chrome:id/context_menu_layout"
MENU_DO_LINK_FECHADO = "menu do link fechado"
FOLHAS_DO_CHROME = ("com.android.chrome:id/touch_to_fill", "com.android.chrome:id/bottom_sheet",
                    "com.android.chrome:id/modal_dialog_view", MENU_DO_LINK)


def folha_do_chrome_na_tela(xml):
    """Uma janela do próprio Chrome (FOLHAS_DO_CHROME) está aberta por cima da página?"""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return False
    return any(no.get("resource-id", "").startswith(FOLHAS_DO_CHROME) for no in raiz.iter("node"))


# A janela que o próprio teclado abre por cima da página: em 31/12/2026, às 18h59, o toque no campo da senha, coberto pela faixa de cima do
# teclado, caiu no Traduzir dela, e o aviso do tradutor ("Cancelar" e "OK") tampou o login e as aulas de depois. Sai pela tecla voltar,
# sem escolher nada (nunca o OK, que manda o texto digitado ao tradutor).
BOTAO_DA_JANELA = "android:id/button1"


def janela_do_teclado(xml):
    """Um aviso do teclado do Android, com os botões dele, está aberto por cima da página?"""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return False
    return any(no.get("resource-id") == BOTAO_DA_JANELA and PACOTE_DO_TECLADO in no.get("package", "") for no in raiz.iter("node"))


def _fechar_a_folha_do_chrome(d, pausa):
    """
    Fecha a janela do Chrome ou a do teclado, só com ela na tela (sem ela, voltar mudaria a página): a "Abrir PDF?" respondida como o
    Rafael escolheu, com a guia do documento que ela abre fechada (P346 2); as outras, pela tecla voltar. A tela.
    """
    tela = d.dump_hierarchy()
    if janela_do_abrir_pdf(tela):
        return _fechar_o_documento_aberto(d, pausa)[0]
    if folha_do_chrome_na_tela(tela) or janela_do_teclado(tela):
        if MENU_DO_LINK in tela:
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, MENU_DO_LINK_FECHADO, "", ok=None)
        d.press("back")
        pausa(1)
        tela = d.dump_hierarchy()
    return tela


# A janela "Abrir PDF?" (P346 2): reconhecida pelo título, com a caixa de marcar e o Continuar pelo id e pelo texto; o
# Cancelar nunca é tocado. Depois da 1ª resposta com a caixa marcada, o Chrome não pergunta mais e abre sozinho cada PDF
# baixado, numa guia nova, que o robô também fecha. O arquivo baixado só sai do celular depois de a guia fechar
# (trazer_o_baixado, antes_de_apagar): o Chrome abre o documento de verdade.
TITULO_DO_ABRIR_PDF = "Abrir PDF?"
ROTULO_DO_SEMPRE_ABRIR = "Sempre abrir PDFs baixados"
ROTULO_DO_CONTINUAR = "Continuar"
ID_DO_SEMPRE_ABRIR = "modal_dialog_checkbox"
ID_DO_CONTINUAR = "positive_button"
TOQUES_NO_SEMPRE_ABRIR = 2
# A guia do documento: a barra com o endereço de um arquivo (o content:// do Android, o file://, a página de PDF do
# próprio Chrome) ou com o nome de um PDF. A tecla voltar só vai com ela, ou com outro app que o Chrome chamou para o
# arquivo, na frente: na guia da aula, voltar voltaria a página.
ENDERECOS_DE_ARQUIVO = ("content://", "file://", "chrome-native://pdf")
ESPERA_DO_PDF = 8
VOLTAS_DO_PDF = 2
# O que houve com o documento depois do Baixar, em palavras fixas (o registro da aula e o aula.json).
PDF_FECHADO = "aberto pelo Chrome e fechado"
PDF_NAO_ABRIU = "o Chrome não abriu o documento"
PDF_NAO_FECHOU = "a guia do documento não fechou"


def janela_do_abrir_pdf(xml):
    """
    A janela "Abrir PDF?" na tela: {"sempre": o centro da caixa do "Sempre abrir PDFs baixados" ou None, "marcada": True
    ou False, como a leitura da tela diz, ou None quando ela não diz, "continuar": o centro do Continuar ou None}; None
    sem a janela. A caixa é a do id dela; sem ele, o nó com o rótulo.
    """
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return None
    nos = [(no, _no(no)) for no in raiz.iter("node")]
    if not any(no.get("text") == TITULO_DO_ABRIR_PDF for no, _dados in nos):
        return None
    janela = {"sempre": None, "marcada": None, "continuar": None}
    caixas = ([(no, dados) for no, dados in nos if dados and dados["id"] == ID_DO_SEMPRE_ABRIR]
              or [(no, dados) for no, dados in nos if dados and dados["texto"] == ROTULO_DO_SEMPRE_ABRIR])
    if caixas:
        no, dados = caixas[0]
        estado = no.get("checked")
        janela["sempre"] = _centro(dados["caixa"])
        janela["marcada"] = None if estado is None else estado == "true"
    janela["continuar"] = next((_centro(dados["caixa"]) for _elemento, dados in nos if dados
                                and dados["id"] == ID_DO_CONTINUAR and dados["texto"] == ROTULO_DO_CONTINUAR), None)
    return janela


def _responder_o_abrir_pdf(d, tela, pausa):
    """
    A janela "Abrir PDF?" respondida como o Rafael escolheu (P346 2): o "Sempre abrir PDFs baixados" marcado, conferido
    na tela (até TOQUES_NO_SEMPRE_ABRIR toques, só com a caixa desmarcada; quando a leitura da tela não diz se ela está
    marcada, um toque só, para nunca a desmarcar), e o Continuar. Sem o Continuar, a janela sai pela tecla voltar, sem
    escolher nada; o Cancelar, nunca. True com o Continuar tocado.
    """
    janela = janela_do_abrir_pdf(tela)
    for toque in range(TOQUES_NO_SEMPRE_ABRIR):
        if not janela or not janela["sempre"] or janela["marcada"] or (toque and janela["marcada"] is None):
            break
        d.click(*janela["sempre"])
        pausa(1)
        janela = janela_do_abrir_pdf(d.dump_hierarchy())
    if not janela:
        return False
    if not janela["continuar"]:
        d.press("back")
        pausa(1)
        return False
    d.click(*janela["continuar"])
    pausa(ESPERA_DO_CHROME)
    return True


def documento_aberto_na_frente(xml):
    """A guia do documento que o Chrome abriu (P346 2) na frente: a barra com o endereço de um arquivo ou de um PDF?"""
    barra = (texto_da_barra(xml) or "").strip().lower()
    return bool(barra) and (barra.startswith(ENDERECOS_DE_ARQUIVO) or ".pdf" in barra)


def aula_na_frente(xml):
    """A guia da aula na frente: a página dela (as abas, o Baixar) ou o endereço de uma aula na barra?"""
    return bool(pagina_da_aula_pronta(xml) or botao_de_baixar(xml)
                or CAMINHO_DA_AULA.fullmatch(_sem_o_https(texto_da_barra(xml))))


def _fechar_o_documento_aberto(d, pausa, espera=ESPERA_DO_PDF):
    """
    Depois do documento baixado (P346 2): a janela "Abrir PDF?" respondida (_responder_o_abrir_pdf) e a guia do
    documento, que o Chrome abre por cima da aula, fechada pela tecla voltar, até VOLTAS_DO_PDF vezes e só com ela (ou
    o app que o Chrome chamou para o arquivo) na frente. Espera a janela ou a guia até espera s. (a tela, o que houve:
    PDF_FECHADO, PDF_NAO_ABRIU ou PDF_NAO_FECHOU).
    """
    tela = ""
    for _ in range(max(1, espera // PASSO_DA_ESPERA)):
        tela, frente = d.dump_hierarchy(), app_da_frente(d)
        if frente == PACOTE_DO_CHROME and janela_do_abrir_pdf(tela):
            _responder_o_abrir_pdf(d, tela, pausa)
            continue
        if (frente and frente != PACOTE_DO_CHROME) or documento_aberto_na_frente(tela):
            break
        pausa(PASSO_DA_ESPERA)
    else:
        return tela, PDF_NAO_ABRIU
    for _ in range(VOLTAS_DO_PDF):
        d.press("back")
        pausa(ESPERA_DO_CHROME)
        if app_da_frente(d) != PACOTE_DO_CHROME:
            trazer_o_chrome(d, pausa)
        tela = d.dump_hierarchy()
        if aula_na_frente(tela):
            return tela, PDF_FECHADO
        if not documento_aberto_na_frente(tela):
            break
    return tela, PDF_NAO_FECHOU


def _saiu_do_login(d, pausa, em_etapas=False):
    """
    Espera o site entrar, conferindo a página de 2 em 2 s. (saiu, a última tela lida). A tela só com a senha, com o
    e-mail escondido pelo teclado, ainda é o login. No login em etapas, a de qualquer etapa também, e a que pede um
    código encerra a espera na hora.
    """
    tela = ""
    for _ in range(ESPERA_DO_LOGIN // PASSO_DA_ESPERA):
        pausa(PASSO_DA_ESPERA)
        # A janela de salvar a senha cobre a página e esconde os campos: fechada antes, a leitura é a da página.
        tela = _fechar_a_folha_do_chrome(d, pausa)
        etapa = (etapa_do_login(tela) or ("",))[0]
        if em_etapas and etapa == "codigo":
            return False, tela
        if not campos_do_login(tela) and etapa != "senha" and not (em_etapas and etapa):
            return True, tela
    return False, tela


def _escrever_no_campo(d, escrever, pausa, onde, de_senha, valor):
    """
    Toca no campo (o lugar lido de novo antes de cada toque, porque o teclado sobe a página) e escreve o valor só com
    o cursor nele, conferido: a senha nunca num campo que não é o de senha. onde dá o centro do campo pela tela lida.
    (ok, o porquê).
    """
    # O toque no campo pode abrir a janela do gerenciador de senhas do Chrome, que cobre a página: ela é fechada, e o
    # campo é tocado de novo quando o cursor não ficou nele.
    for _ in range(2):
        tela = _fechar_a_folha_do_chrome(d, pausa)
        if _embaixo_do_teclado(tela, onde(tela)):
            d.press("back")
            pausa(1)
            tela = d.dump_hierarchy()
        centro = onde(tela)
        if not centro:
            return False, "a página de login mudou no meio"
        d.click(*centro)
        pausa(1)
        foco = campo_em_foco(_fechar_a_folha_do_chrome(d, pausa))
        if foco is not None and foco == de_senha:
            escrever(d, valor)
            return True, ""
    return False, "o cursor não ficou no campo certo do login"


def _campo_da_etapa(tipo):
    """O centro do campo da etapa (email ou senha) na tela lida, ou None."""
    def onde(tela):
        etapa = etapa_do_login(tela)
        return etapa[1] if etapa and etapa[0] == tipo else None
    return onde


def _teclado_aberto(xml):
    """O teclado do Android está na tela? A tecla voltar, com ele, só o fecha; sem ele, voltaria a página."""
    return any(PACOTE_DO_TECLADO in pacote for pacote in re.findall(r'package="([^"]*)"', xml or ""))


def _embaixo_do_teclado(xml, ponto):
    """O ponto fica embaixo do teclado aberto? O toque ali vai ao teclado (o Traduzir da faixa dele, no meio da tela), e não à página."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return False
    altos = [int(caixa.group(1)) for no in raiz.iter("node") if PACOTE_DO_TECLADO in no.get("package", "")
             for caixa in [re.match(r"\[-?\d+,(-?\d+)\]", no.get("bounds", ""))] if caixa]
    return bool(ponto and altos) and ponto[1] >= min(altos)


def botao_da_senha(xml):
    """O centro do botão que leva da tela do código à da senha (ROTULOS_DA_SENHA), ou None."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return None
    for no in raiz.iter("node"):
        if (no.get("clickable") == "true"
                and _texto_normal(no.get("text") or no.get("content-desc") or "") in ROTULOS_DA_SENHA):
            return _centro_do_no(no)
    return None


def _da_senha_no_lugar_do_codigo(d, pausa, tela):
    """
    Da tela do código à da senha, pelo botão dela: o aviso de cookies e o teclado, que o cobrem, saem antes. True com a
    página da senha na tela; False sem o botão (vai o código do e-mail).
    """
    if _teclado_aberto(tela):
        d.press("back")
        pausa(1)
        tela = d.dump_hierarchy()
    tela, _fechados = _fechar_os_avisos(d, tela, pausa)
    ponto = botao_da_senha(tela)
    if not ponto:
        return False
    d.click(*ponto)
    for _ in range(ESPERA_DA_SENHA // PASSO_DA_ESPERA):
        pausa(PASSO_DA_ESPERA)
        tela = _fechar_a_folha_do_chrome(d, pausa)
        if campos_do_login(tela) or (etapa_do_login(tela) or ("",))[0] in ("email", "senha"):
            return True
    return False


def _pede_o_codigo(tela):
    """A tela é a que pede um código para entrar?"""
    etapa = etapa_do_login(tela)
    return bool(etapa) and etapa[0] == "codigo"


def campo_do_codigo(xml):
    """(o centro do campo do código, o do botão que o confere ou None) na tela que pede o código; None nas outras."""
    if not _pede_o_codigo(xml):
        return None
    nos = [(no, _centro_do_no(no)) for no in ET.fromstring(xml).iter("node")
           if not no.get("resource-id", "").startswith(ID_DO_CHROME)]
    campo = next((centro for no, centro in nos if centro and no.get("class", "").endswith("EditText")), None)
    botao = next((centro for no, centro in nos if centro and no.get("clickable") == "true"
                  and _texto_normal(no.get("text") or no.get("content-desc") or "") in BOTOES_DO_CODIGO), None)
    return (campo, botao) if campo else None


def _pedir_outro_codigo(d, pausa):
    """Toca no botão da tela do código que manda outro e-mail (RECEBER_DE_NOVO). False sem ele."""
    tela = _fechar_a_folha_do_chrome(d, pausa)
    if not _pede_o_codigo(tela):
        return False
    for no in ET.fromstring(tela).iter("node"):
        dito, centro = _texto_normal(no.get("text") or no.get("content-desc") or ""), _centro_do_no(no)
        if centro and no.get("clickable") == "true" and any(rotulo in dito for rotulo in RECEBER_DE_NOVO):
            d.click(*centro)
            pausa(PASSO_DA_ESPERA)
            return True
    return False


def _com_o_codigo_do_email(d, escrever, pausa, desde, login):
    """
    A tela do código, com o que o site mandou por e-mail depois de desde (a hora do login), lido no Gmail do celular
    (codigo_do_email). Escrito só com o cursor no campo dele, e nunca no log nem no banco. (ok, o que dizer no log).
    """
    codigo, onde = codigo_do_email.ler(d, desde, pausa, login=login)
    trazer_o_chrome(d, pausa)
    if not codigo:
        pedido = datetime.now(fuso_horario)
        if _pedir_outro_codigo(d, pausa):
            codigo, de_novo = codigo_do_email.ler(d, pedido, pausa, login=login)
            onde = f"{de_novo}, no 2º envio" if codigo else f"{onde}; no 2º envio, {de_novo}"
            trazer_o_chrome(d, pausa)
    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, "código do e-mail" if codigo else "sem o código do e-mail",
                                 onde, ok=None)
    if not codigo:
        return False, f"{PEDIU_O_CODIGO}, e {onde}"
    lugares = campo_do_codigo(_fechar_a_folha_do_chrome(d, pausa))
    if not lugares:
        return False, "a tela do código saiu antes de o robô escrever"
    d.click(*lugares[0])
    pausa(1)
    if campo_em_foco(_fechar_a_folha_do_chrome(d, pausa)) is not False:
        return False, "o cursor não ficou no campo do código"
    escrever(d, codigo)
    d.press("enter")
    for volta in range(ESPERA_DO_LOGIN // PASSO_DA_ESPERA):
        pausa(PASSO_DA_ESPERA)
        tela = _fechar_a_folha_do_chrome(d, pausa)
        if not _pede_o_codigo(tela):
            return True, "login feito, com o código do e-mail"
        if volta == 1:
            # O Enter não bastou: o botão, com o teclado, que o cobre, fechado.
            if _teclado_aberto(tela):
                d.press("back")
                pausa(1)
                tela = d.dump_hierarchy()
            lugares = campo_do_codigo(tela)
            if lugares and lugares[1]:
                d.click(*lugares[1])
    return False, "o código do e-mail não passou"


def _pediu_o_codigo_depois(d, pausa):
    """
    O site pede o código logo depois da senha, numa página que demora a abrir? Só com a frase que diz para onde ele foi: a
    página do curso também pode ter um campo (a busca) e a palavra código no nome de uma aula.
    """
    for _ in range(ESPERA_DA_TELA_DO_CODIGO // PASSO_DA_ESPERA):
        tela = d.dump_hierarchy()
        frases = [_texto_normal(texto) for texto in re.findall(r'(?:text|content-desc)="([^"]*)"', tela or "")]
        if _pede_o_codigo(tela) and any("codigo" in frase and any(pista in frase for pista in PISTAS_DO_ENVIO) for frase in frases):
            return True
        pausa(PASSO_DA_ESPERA)
    return False


def _entrou(d, escrever, pausa, botao, desde, login):
    """
    Depois da senha: o Enter e, se a página continuar no login, o botão da etapa; e o código que o site pede depois da
    senha, pelo e-mail (_com_o_codigo_do_email). (ok, o que dizer no log).
    """
    d.press("enter")
    saiu, tela = _saiu_do_login(d, pausa, em_etapas=True)
    if not saiu and botao and not _pede_o_codigo(tela):
        d.click(*botao)
        saiu, tela = _saiu_do_login(d, pausa, em_etapas=True)
    if not saiu and _pede_o_codigo(tela):
        return _com_o_codigo_do_email(d, escrever, pausa, desde, login)
    if not saiu:
        return False, "o login não passou (a página de login continua)"
    # A janela de salvar a senha, que o Chrome abre depois do login, sai sem escolher nada.
    _fechar_a_folha_do_chrome(d, pausa)
    return True, "login feito em etapas"


def _entrar_em_etapas(d, escrever, achar, pausa, acesso, tela):
    """
    O login em etapas (ETAPAS_DO_LOGIN): a escolha do e-mail, o e-mail e o Continuar, e a senha. Na tela que pede um
    código, a entrada pela senha, quando o site a oferece (ROTULOS_DA_SENHA); sem ela, o código do e-mail. (ok, o que
    dizer no log). A tela em que o login parou fica nos casos, para o Claude ver o porquê (casos_robo, cifrada no
    exportar).
    """
    ok, porque = _as_etapas_do_login(d, escrever, achar, pausa, acesso, tela)
    if not ok:
        guardar_o_caso(d, porque, "login não feito", "entrar no curso")
    return ok, porque


def _as_etapas_do_login(d, escrever, achar, pausa, acesso, tela):
    """Cada etapa do login em etapas, uma tela por vez (_entrar_em_etapas). (ok, o que dizer no log)."""
    email_escrito, desde = False, datetime.now(fuso_horario)
    for _ in range(ETAPAS_DO_LOGIN):
        juntos = campos_do_login(tela)
        if email_escrito and juntos:
            # O e-mail ficou na tela, com a senha embaixo: só a senha.
            ok, porque = _escrever_no_campo(d, escrever, pausa, lambda t: (campos_do_login(t) or (None, None))[1],
                                            True, acesso["senha"])
            return _entrou(d, escrever, pausa, None, desde, acesso["email"]) if ok else (False, porque)
        if juntos:
            # A escolha (a porta da área de membros) levou à página com o e-mail e a senha juntos.
            return _entrar_com_os_dois_campos(d, escrever, achar, pausa, acesso)
        etapa = etapa_do_login(tela)
        if not etapa:
            return False, "o login em etapas parou numa tela que não é de login"
        if etapa[0] == "codigo":
            if not _da_senha_no_lugar_do_codigo(d, pausa, tela):
                return _com_o_codigo_do_email(d, escrever, pausa, desde, acesso["email"])
            # A página da senha pede os dois campos de novo, com o do e-mail vazio.
            return _entrar_com_os_dois_campos(d, escrever, achar, pausa, acesso)
        if etapa[0] == "senha":
            ok, porque = _escrever_no_campo(d, escrever, pausa, _campo_da_etapa("senha"), True, acesso["senha"])
            return _entrou(d, escrever, pausa, etapa[2], desde, acesso["email"]) if ok else (False, porque)
        if etapa[0] == "conta":
            ponto = conta_para_entrar(tela, acesso["email"])
            if not ponto:
                return False, "a conta do acesso guardado não está na escolha da conta"
            d.click(*ponto)
            saiu, tela = _saiu_do_login(d, pausa, em_etapas=True)
            if saiu:
                # A plataforma ainda leva a página até a área de membros: o endereço da aula só vai depois.
                pausa(ESPERA_DA_ETAPA)
                return True, "login feito pela conta já aberta na plataforma"
            continue
        if etapa[0] == "escolha":
            d.click(*etapa[1])
        else:
            if email_escrito:
                return False, "o site pediu o e-mail de novo"
            ok, porque = _escrever_no_campo(d, escrever, pausa, _campo_da_etapa("email"), False, acesso["email"])
            if not ok:
                return False, porque
            email_escrito = True
            d.press("enter")
            pausa(ESPERA_DA_ETAPA)
            ainda = etapa_do_login(_fechar_a_folha_do_chrome(d, pausa))
            if ainda and ainda[0] == "email" and ainda[2]:
                d.click(*ainda[2])
        pausa(ESPERA_DA_ETAPA)
        tela = _fechar_a_folha_do_chrome(d, pausa)
    return False, f"o login em etapas passou de {ETAPAS_DO_LOGIN} telas"


def entrar_no_curso(d, escrever, achar, pausa=time.sleep, numero=None):
    """
    Na página de login do curso, escreve o e-mail e a senha guardados e entra (o Enter do teclado e,
    se a página continuar, o botão Entrar). escrever e achar são os do explorar. (ok, o que dizer no log).
    Com o número, o login e a senha são os do curso N da lista dos guardados para depois (abrir_o_curso).
    O teclado aberto sobe a página: o lugar de cada campo é lido de novo antes do toque, e cada texto só
    vai ao campo dele, conferido pelo cursor (a senha nunca num campo que não é o de senha). O login em
    etapas, como o do curso guardado 1 (a escolha do e-mail, o e-mail e a senha em telas seguidas), vai pelo
    _entrar_em_etapas.
    """
    if numero is None:
        acesso = acesso_do_curso()
        if not acesso.get("email") or not acesso.get("senha"):
            return False, "sem o login do curso no Acessos do Servidor"
    else:
        curso, total = curso_guardado(numero)
        acesso = {"email": curso.get("login"), "senha": curso.get("senha")}
        if not acesso["email"] or not acesso["senha"]:
            return False, f"sem o login do curso {numero} na lista dos guardados ({total} guardado(s))"
    tela = _fechar_a_folha_do_chrome(d, pausa)
    if not campos_do_login(tela):
        if etapa_do_login(tela):
            return _entrar_em_etapas(d, escrever, achar, pausa, acesso, tela)
        return False, "a tela não é a de login do curso"
    ok, porque = _entrar_com_os_dois_campos(d, escrever, achar, pausa, acesso)
    if not ok:
        guardar_o_caso(d, porque, "login não feito", "entrar no curso")
    return ok, porque


def _entrar_com_os_dois_campos(d, escrever, achar, pausa, acesso):
    """
    O login com o e-mail e a senha na mesma tela (entrar_no_curso). A senha escondida pelo teclado é achada pelo Tab
    (TECLA_TAB), e só é escrita com o cursor conferido num campo de senha. O site que ainda pede um código o recebe do e-mail
    (_com_o_codigo_do_email). (ok, o que dizer no log).
    """
    desde = datetime.now(fuso_horario)
    for indice, valor in enumerate((acesso["email"], acesso["senha"])):
        # O toque no campo pode abrir a janela do gerenciador de senhas do Chrome, que cobre a página: ela é fechada,
        # e o campo é tocado de novo quando o cursor não ficou nele (o robô escreve o login guardado, conferido).
        for vez in range(2):
            tela = _fechar_a_folha_do_chrome(d, pausa)
            campos, etapa = campos_do_login(tela), etapa_do_login(tela)
            if indice and campo_em_foco(tela) is False and (vez or campos and _embaixo_do_teclado(tela, campos[indice])):
                # O toque na senha não pegou, porque a faixa de senhas do teclado cobre quase todo o campo (só uma beirada dele à
                # vista, no curso guardado 3, em 25/12/2026, às 17h08), ou cairia no teclado (31/12/2026, janela_do_teclado).
                d.press(TECLA_TAB)
            elif campos:
                d.click(*campos[indice])
            elif etapa and etapa[0] == ("email", "senha")[indice]:
                # Só o campo da vez à vista: o outro está embaixo do teclado.
                d.click(*etapa[1])
            elif indice and campo_em_foco(tela) is False:
                d.press(TECLA_TAB)
            else:
                return False, "a página de login mudou no meio"
            pausa(1)
            foco = campo_em_foco(_fechar_a_folha_do_chrome(d, pausa))
            if foco is not None and foco == (indice == 1):
                break
        else:
            return False, "o cursor não ficou no campo certo do login"
        escrever(d, valor)
    d.press("enter")
    saiu, tela = _saiu_do_login(d, pausa)
    if not saiu:
        ponto = achar(tela, "Entrar")
        if ponto:
            d.click(*ponto)
            saiu, tela = _saiu_do_login(d, pausa)
    if not saiu:
        return False, "o login não passou (a página de login continua)"
    # A janela de salvar a senha, que o Chrome abre depois do login, sai sem escolher nada.
    _fechar_a_folha_do_chrome(d, pausa)
    if _pediu_o_codigo_depois(d, pausa):
        return _com_o_codigo_do_email(d, escrever, pausa, desde, acesso["email"])
    return True, "login feito"


# --- As páginas do curso no Chrome (mapeadas em 22/11/2026, com o celular mudo) ---
# Na aula, o player tem os botões pelo nome ("Tocar vídeo" no meio dele e na barra; o nome vem no texto do botão no
# Chrome do Motorola, como na tela das 03:45 de 23/11/2026, e na descrição em outros) e os ids "plyr-..."; embaixo,
# as abas Módulos, Comentários e Anotações. Na aba Módulos, cada módulo é um botão e, aberto, mostra uma linha por aula
# com o nome e a duração ("Nome 4:54"), numa lista que rola por dentro. A barra "Próximo: Nome" leva à aula seguinte
# do curso, e o endereço da aula fica na barra do Chrome (".../m/lessons/<código>"). Trocando de aula pela lista, a
# página continua rolada, e o player some da tela e da leitura dela: a página sobe antes do play. Há aulas sem vídeo,
# um documento ou um texto (o vídeo do Rafael das 08:22 de 23/11/2026): a página dela tem as abas, sem player nenhum.
# Os nomes das aulas e os endereços ficam só no banco do servidor, nunca no log nem no repositório. Com o vídeo pausado,
# a barra do player mostra, da esquerda para a direita (24/11/2026): Reiniciar (volta o vídeo ao começo), Retroceder
# 10s, Tocar vídeo, Avançar 10s, a barra do tempo, Mutar (nunca tocado), o volume, Configurações (a Velocidade),
# picture-in-picture e tela cheia. O site guarda onde o vídeo de cada aula parou e o abre dali.
LINHA_DA_AULA = re.compile(r"(?P<nome>.*\S)\s+(?P<tempo>\d{1,2}(?::\d{2}){1,2})")
CAMINHO_DA_AULA = re.compile(r"[\w.-]+/m/lessons/[\w-]+")
ROTULO_DO_PROXIMO = "Próximo:"
ROTULO_DO_PLAY = "Tocar vídeo"
ROTULO_DO_REINICIAR = "Reiniciar"
ID_DO_PLAYER = "plyr-"
ID_DAS_ABAS = "trigger-modules"
CAIXA_DA_NOVA_GUIA = "search_box_text"


def segundos_do_tempo(texto):
    """A duração escrita na linha da aula em segundos: "4:54" dá 294; "1:02:03", 3723."""
    total = 0
    for parte in texto.split(":"):
        total = total * 60 + int(parte)
    return total


def _no(no):
    """Um nó da tela: texto, descrição, id, classe, caixa e se aceita toque; None sem tamanho."""
    caixa = re.fullmatch(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", no.get("bounds", ""))
    if not caixa:
        return None
    x1, y1, x2, y2 = map(int, caixa.groups())
    if x2 <= x1 or y2 <= y1:
        return None
    return {"texto": no.get("text", ""), "descricao": no.get("content-desc", ""),
            "id": no.get("resource-id", "").split(":id/")[-1], "classe": no.get("class", "").rsplit(".", 1)[-1],
            "caixa": (x1, y1, x2, y2), "clicavel": no.get("clickable") == "true", "foco": no.get("focused") == "true"}


def _nos(xml):
    """Os nós da tela com tamanho: texto, descrição, id, classe, caixa e se aceitam toque. [] sem a tela."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return []
    return [dados for dados in map(_no, raiz.iter("node")) if dados]


def _centro(caixa):
    x1, y1, x2, y2 = caixa
    return (x1 + x2) // 2, (y1 + y2) // 2


def linhas_das_aulas(xml):
    """As linhas das aulas da aba Módulos que estão na tela, de cima para baixo: [(nome, segundos, centro)]."""
    linhas = []
    for no in _nos(xml):
        achado = LINHA_DA_AULA.fullmatch(" ".join(no["texto"].split()))
        if no["clicavel"] and no["classe"] == "Button" and achado:
            linhas.append((achado["nome"], segundos_do_tempo(achado["tempo"]), _centro(no["caixa"])))
    return sorted(linhas, key=lambda linha: linha[2][1])


def endereco_da_aula(xml):
    """O endereço da aula aberta no Chrome, pela barra de endereço; None fora de uma aula."""
    for no in _nos(xml):
        if no["id"] == "url_bar":
            texto = no["texto"].strip().removeprefix("https://")
            if CAMINHO_DA_AULA.fullmatch(texto):
                return "https://" + texto
    return None


def botao_do_proximo(xml):
    """O centro da barra "Próximo: Nome", que leva à aula seguinte do curso; None na última aula."""
    for no in _nos(xml):
        if no["clicavel"] and no["texto"].startswith(ROTULO_DO_PROXIMO):
            return _centro(no["caixa"])
    return None


def nome_no_proximo(xml):
    """
    O nome da aula seguinte, escrito na barra "Próximo: Nome" (o site põe "Próxima aula:" no fim do texto do botão, que
    sai); "" sem ela.
    """
    for no in _nos(xml):
        if no["clicavel"] and no["texto"].startswith(ROTULO_DO_PROXIMO):
            return re.sub(r"\s*Próxima aula:?\s*$", "", no["texto"][len(ROTULO_DO_PROXIMO):]).strip()
    return ""


def botao_do_play(xml):
    """
    O centro do play do player (o maior dos "Tocar vídeo", pelo texto ou pela descrição do botão); None com o player
    fora da tela. Só o play: o mudo do player nunca é tocado (pedido do Rafael, 23/11/2026), e o som da aula é o volume
    de mídia do Android.
    """
    botoes = [no for no in _nos(xml) if no["clicavel"] and ROTULO_DO_PLAY in (no["texto"], no["descricao"])]
    if not botoes:
        return None
    maior = max(botoes, key=lambda no: (no["caixa"][2] - no["caixa"][0]) * (no["caixa"][3] - no["caixa"][1]))
    return _centro(maior["caixa"])


def botao_do_reiniciar(xml):
    """
    O centro do Reiniciar da barra do player, que volta o vídeo ao começo (a barra aparece com o vídeo pausado); None
    sem ele à vista. Só ele: o Mutar, na mesma barra, nunca é tocado (pedido do Rafael, 23/11/2026).
    """
    botoes = [no for no in _nos(xml) if no["clicavel"] and ROTULO_DO_REINICIAR in (no["texto"], no["descricao"])]
    return _centro(botoes[0]["caixa"]) if botoes else None


def tem_player(xml):
    """A página tem o player de vídeo (os ids "plyr-..." ou o "Tocar vídeo"), mesmo sem o play à vista?"""
    return any(no["id"].startswith(ID_DO_PLAYER) for no in _nos(xml)) or bool(botao_do_play(xml))


def pagina_da_aula_pronta(xml):
    """A página da aula já mostra as abas (Módulos, Comentários e Anotações), que vêm com ela, com vídeo ou sem?"""
    return any(no["id"].endswith(ID_DAS_ABAS) for no in _nos(xml))


def texto_da_barra(xml):
    """O que está escrito na barra de endereço do Chrome; None sem ela na tela."""
    return next((no["texto"] for no in _nos(xml) if no["id"] == "url_bar"), None)


def barra_na_tela(xml):
    """
    Onde escrever o endereço: a barra de endereço no alto do Chrome ou, na página de Nova guia (onde o Chrome abre
    depois de horas parado, como em 23/11/2026), a caixa de busca dela, que abre a barra. None sem nenhuma à vista (a
    barra some quando a página rola para baixo).
    """
    return next((no for no in _nos(xml) if no["id"] in ("url_bar", CAIXA_DA_NOVA_GUIA) and no["caixa"][1] >= 0),
                None)


def nova_guia_na_frente(xml):
    """A página de Nova guia do Chrome (a caixa de busca e as notícias) está na frente?"""
    return any(no["id"] == CAIXA_DA_NOVA_GUIA and no["caixa"][1] >= 0 for no in _nos(xml))


# As guias abertas no Chrome do celular, pelo número do botão das guias na barra dele (item 112 do lembrete de
# 30/11/2026): nas telas das aulas, o número subiu de 2 para 5 no dia, sempre quando a noite voltou à aula 7 do curso 5
# pela lista, e o passo que deixa a guia aberta não aparece nas telas. Cada subida vai ao registro com o passo em que
# aconteceu (ContaDasGuias), e a página de Nova guia na frente na hora de escrever o endereço também (a guia nova que
# o Chrome abre depois de horas parado ou um toque no botão de guia nova), só com números e palavras fixas.
ID_DO_BOTAO_DAS_GUIAS = "tab_switcher"
GUIA_A_MAIS = "guia a mais no Chrome"
NOVA_GUIA_NA_FRENTE = "a página de Nova guia na frente"
ENTRE_AS_AULAS_NO_CHROME = "entre as aulas"
NA_AULA_DE_ANTES = "ao abrir a aula de antes"
NA_AULA_DA_VEZ = "na aula da vez"


def guias_abertas(xml):
    """O número de guias abertas no Chrome, lido no botão das guias da barra dele; None sem o botão ou sem o número."""
    for no in _nos(xml):
        if ID_DO_BOTAO_DAS_GUIAS in no["id"]:
            numero = re.search(r"\d+", no["descricao"] or no["texto"])
            if numero:
                return int(numero.group())
    return None


class ContaDasGuias:
    """
    As guias do Chrome contadas entre os passos de cada aula (guias_abertas). O último número fica no estado da noite,
    para a vez seguinte comparar com ele; a subida vai ao registro com o passo e a aula, e a tela sem o botão das guias
    (a barra escondida pela página rolada, o vídeo em tela cheia) não conta.
    """

    def __init__(self):
        self.ultima = estado_da_noite().get("guias")

    def contar(self, d, passo, posicao, numero):
        try:
            agora = guias_abertas(d.dump_hierarchy())
        except Exception:
            return None
        if agora is None:
            return None
        if isinstance(self.ultima, int) and agora > self.ultima:
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, GUIA_A_MAIS,
                                         f"{self.ultima} para {agora}, {passo} (curso {posicao}, aula {numero})",
                                         ok=None)
        if agora != self.ultima:
            _anotar(guias=agora)
        self.ultima = agora
        return agora


def _sem_o_https(texto):
    return (texto or "").strip().removeprefix("https://").rstrip("/")


# A aula abre pela barra de endereço da guia que está na frente (o link por fora abre uma guia nova a cada vez: de 8
# para 11 guias no mapa de 22/11/2026), e a página nova vem do alto, com o player na tela. O endereço vai à barra
# tecla por tecla, pelo adb, como num teclado (escrever_na_barra), e só com ele conferido na barra vem o Enter. A página
# pode começar a tocar o vídeo sozinha, sem o play na tela: o vídeo tocando também diz que ela abriu. O play é
# conferido pela sessão de mídia do Chrome. A rodada do robô termina com a Shopee no Eu (deixar_sem_video), e a noite
# pode começar com ela na frente: o Chrome vem para a frente antes da barra.
ESPERA_DA_PAGINA = 20
ESPERA_SEM_O_PLAYER = 10
ESPERA_DO_PLAY = 30
ESPERA_DO_CHROME = 3
COM_VIDEO = "com vídeo"
SEM_VIDEO = "sem vídeo"
# Por que a aula não abriu, em palavras fixas (o registro de cada aula e o relatório da manhã).
SEM_O_CHROME = "o Chrome não veio para a frente"
SEM_A_BARRA = "sem a barra de endereço do Chrome"
SEM_A_ESCRITA = "o endereço não ficou escrito na barra"
SEM_A_EDICAO = "a barra de endereço não ficou em edição"
SEM_O_ENDERECO = "o endereço da aula não ficou na barra"
# Depois do toque na barra, o Chrome abre a edição dela (o foco nela, com o teclado) em até ESPERA_DA_EDICAO s. Fora da
# edição, o foco é da página, e as teclas iriam a ela: ao player, que tem teclas próprias (a do mudo, a de pular), ou a
# um campo da página (a caixa de comentário da aula, que nunca é tocada). A edição sai pela tecla voltar, uma vez para o
# teclado e outra para a edição (o teste de 25/11/2026, à 01:30), até VOLTAS_DA_EDICAO vezes e só com ela aberta: fora
# dela, voltar volta a página.
ESPERA_DA_EDICAO = 5
VOLTAS_DA_EDICAO = 2
SEM_O_PLAYER = "a página não mostrou o player"
EM_BRANCO = "a página da aula ficou em branco"
# Depois do Enter, a guia pode ficar sem nada da página, só com o quadro do Chrome, mesmo com o endereço da aula na
# barra: às 04:05, 04:16 e 04:25 de 24/11/2026, nos cursos 4, 6 e 7, por mais de 20 s, e a página só apareceu quando
# o Chrome saiu da frente e voltou (a rodada do robô no meio). Em branco, a espera vai até ESPERA_DA_PAGINA_EM_BRANCO,
# e o Chrome sai da frente e volta a cada ESPERA_DA_PAGINA, até VEZES_FORA_DA_FRENTE vezes, sem toque na página.
ESPERA_DA_PAGINA_EM_BRANCO = 90
VEZES_FORA_DA_FRENTE = 2


def app_da_frente(d):
    """O pacote do app que está na frente do celular; "" sem a leitura."""
    try:
        return (d.app_current() or {}).get("package") or ""
    except Exception:
        return ""


def trazer_o_chrome(d, pausa=None):
    """
    O Chrome na frente do celular (o robô deixa a Shopee no Eu no fim de cada rodada que mexe no celular), sempre com
    a tela em pé. Devolve o que o chrome_em_pe fez ("" com a tela já em pé).
    """
    pausa = pausa or time.sleep
    if app_da_frente(d) != PACOTE_DO_CHROME:
        d.app_start(PACOTE_DO_CHROME, wait=True)
        pausa(ESPERA_DO_CHROME)
    return chrome_em_pe(d, pausa)


# A tela em pé com o Chrome na frente (26/11/2026): a noite inteira e o teste da manhã tiveram o Chrome deitado (na
# horizontal), e a página da aula não mostrava a lista das aulas, mesmo com a rotação automática desligada e a tela
# posta em pé (P301 2). O registro do Android mostrou a tela girando a cada vez que o Chrome vinha para a frente: o
# pedido da tela deitada vinha do próprio Chrome (o app da Shopee sempre pede a tela em pé, por isso o robô de dia não
# sente). Deitada, a tela é travada em pé pelo comando do Android e, se o Chrome insistir, ele é fechado e aberto de
# novo: as guias voltam, e a aula é aberta pelo caminho de sempre. Cada vez vai ao registro com o que o Android diz (o
# que o app pede e as duas rotações), para o Claude achar quando e por que o Chrome pede a tela deitada.
TELA_DEITADA = (1, 3)
TRAVAR_EM_PE = ["cmd", "window", "user-rotation", "lock", "0"]
CHROME_POSTO_EM_PE = "chrome posto em pé"
CHROME_REABERTO = "chrome fechado e aberto de novo"
CHROME_DEITADO = "chrome continuou deitado"


def rotacao_da_tela(d):
    """A rotação da tela agora, pelo uiautomator2 (0 em pé; 1 e 3 deitada); None sem a leitura."""
    try:
        return int((d.info or {}).get("displayRotation"))
    except Exception:
        return None


def porque_deitada(d):
    """
    O que o Android diz da tela deitada, só em palavras fixas dele e números: a orientação que o app da frente pede
    (dumpsys window) e a rotação automática e a do usuário (as configurações da P301 2).
    """
    pedido = re.search(r"mCurrentAppOrientation=(?:SCREEN_ORIENTATION_)?([A-Z_]+|-?\d+)",
                       _saida(d, ["dumpsys", "window", "displays"]))
    rotacoes = [_saida(d, ["settings", "get", "system", nome]).strip()
                for nome in ("accelerometer_rotation", "user_rotation")]
    automatica, do_usuario = (valor if re.fullmatch(r"\d+", valor) else "?" for valor in rotacoes)
    return (f"o app pede {pedido.group(1).lower() if pedido else '? (sem a leitura)'}, "
            f"rotação automática {automatica}, rotação do usuário {do_usuario}")


ESPERA_DO_MENU = 3
LEITURA_SEM_DESLIGAR_O_MENU = "leitura da tela sem desligar o menu"
LEITURA_DESLIGANDO_O_MENU = "leitura da tela desligando o menu"
SERVICOS_RODANDO = "serviços de acessibilidade rodando"


def menu_do_curso(d, pausa=None):
    """
    O Menu de acessibilidade ligado enquanto o curso grava (P333 1, celular_robo.ligar_o_menu): sem ele, o Chrome 158
    não monta a página para a leitura da tela. A leitura da tela do uiautomator2 passa a não desligar o menu
    (celular_robo.leitura_sem_desligar_os_servicos): sem isso, o menu fica ligado nas configurações, mas não roda. O
    que mudou agora vai ao registro, com quantos serviços ficaram rodando; o que já estava como devia, não. Devolve o
    que o ligar_o_menu deu ("" com o curso terminado ou a chave MENU_PARA_O_CURSO desligada).
    """
    import celular_robo   # aqui dentro: o celular_robo traz o adb, que o explorar já carrega
    if not (celular_robo.MENU_PARA_O_CURSO and em_andamento()):
        return ""
    feito = celular_robo.ligar_o_menu(d)
    if feito not in (celular_robo.MENU_LIGADO, celular_robo.MENU_JA_LIGADO):
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, "menu de acessibilidade sem ligar",
                                     feito or "sem a leitura do celular", ok=False)
        return feito
    if feito == celular_robo.MENU_LIGADO:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, feito,
                                     "o Chrome 158 só mostra a página com ele (P333 1)", ok=True)
    leitura = celular_robo.leitura_sem_desligar_os_servicos(d)
    if leitura is None:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, LEITURA_DESLIGANDO_O_MENU,
                                     "sem a resposta do servidor do uiautomator2", ok=False)
    elif leitura:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, LEITURA_SEM_DESLIGAR_O_MENU,
                                     "a opção do uiautomator2 que deixa o menu rodando (P333 1)", ok=True)
    if feito == celular_robo.MENU_LIGADO or leitura:
        # A leitura seguinte reconecta com a opção nova, e o Android põe o menu para rodar; o registro diz se rodou.
        try:
            d.dump_hierarchy()
        except Exception:
            pass
        (pausa or time.sleep)(ESPERA_DO_MENU)
        rodando = celular_robo.servicos_rodando(d)
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, SERVICOS_RODANDO,
                                     "sem a leitura" if rodando is None else str(rodando),
                                     ok=None if rodando is None else rodando > 0)
    return feito


def reabrir_o_chrome(d, pausa):
    """O Chrome fechado e aberto de novo (as guias voltam): o que insiste na tela deitada e o da página vazia."""
    d.app_stop(PACOTE_DO_CHROME)
    pausa(ESPERA_DO_CHROME)
    d.app_start(PACOTE_DO_CHROME, wait=True)
    pausa(ESPERA_DO_CHROME)


def chrome_em_pe(d, pausa):
    """
    O Chrome da frente com a tela em pé. Em pé, sem a leitura da rotação ou com outro app na frente, nada muda e
    devolve "". Deitada, a tela é travada em pé (TRAVAR_EM_PE) e, ainda deitada, o Chrome é fechado e aberto de novo;
    devolve o que deu (CHROME_POSTO_EM_PE, CHROME_REABERTO ou CHROME_DEITADO), que também vai ao registro, e a tela do
    Chrome que continua deitado vai aos casos.
    """
    antes = rotacao_da_tela(d)
    if antes not in TELA_DEITADA or app_da_frente(d) != PACOTE_DO_CHROME:
        return ""
    porque = porque_deitada(d)
    _saida(d, TRAVAR_EM_PE)
    pausa(ESPERA_DA_TELA_EM_PE)
    if rotacao_da_tela(d) not in TELA_DEITADA:
        resultado = CHROME_POSTO_EM_PE
    else:
        reabrir_o_chrome(d, pausa)
        resultado = CHROME_REABERTO if rotacao_da_tela(d) not in TELA_DEITADA else CHROME_DEITADO
    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, resultado,
                                 f"a rotação da tela era {antes}; {porque}", ok=resultado != CHROME_DEITADO)
    if resultado == CHROME_DEITADO:
        guardar_o_caso(d, f"{CHROME_DEITADO} ({porque})", "tela deitada", passo="pôr o chrome em pé")
    return resultado


def barra_em_edicao(xml):
    """A barra de endereço do Chrome em edição (o foco nela, com o teclado): só nela o endereço pode ser escrito."""
    return any(no["id"] == "url_bar" and no["foco"] for no in _nos(xml))


def como_ficou_a_barra(texto, endereco):
    """
    O que a barra mostrava quando o endereço não ficou, só em números (o registro da noite é lido no checkup): as letras
    dela, o começo igual ao do endereço e as letras dele.
    """
    atual, alvo = _sem_o_https(texto), _sem_o_https(endereco)
    iguais = next((n for n, (a, b) in enumerate(zip(atual, alvo)) if a != b), min(len(atual), len(alvo)))
    return f"a barra com {len(atual)} letras, igual nas primeiras {iguais} de {len(alvo)}"


# Na noite de 25/11/2026, depois da 1ª aula, o endereço não ficou escrito na barra em 5 tentativas seguidas, com a barra
# lida uma vez só, 1 s depois da escrita: a barra é lida de novo, de segundo em segundo, por até ESPERA_DA_ESCRITA s, e
# o pedaço que o Chrome completa sozinho depois sai com a tecla de apagar à frente.
ESPERA_DA_ESCRITA = 5


def escrever_na_barra(d, endereco, pausa=None):
    """
    O endereço escrito na barra de endereço do Chrome (já tocada e em edição) tecla por tecla, pelo adb, como num
    teclado. O texto posto pela acessibilidade, o jeito dos campos da Shopee, aparecia na barra, mas o Chrome não o
    tomava como escrito, e o Enter abria outra página (a do Gemini, às 03:00, 03:15 e 03:30 de 23/11/2026). O pedaço
    que o Chrome completa sozinho depois do escrito fica marcado e sai com a tecla de apagar à frente. (True, "") com a
    barra mostrando o endereço; (False, como_ficou_a_barra) sem ele.
    """
    pausa = pausa or time.sleep
    _saida(d, ["input", "text", endereco])
    pausa(1)
    _saida(d, ["input", "keyevent", "KEYCODE_FORWARD_DEL"])
    texto = ""
    for _ in range(ESPERA_DA_ESCRITA):
        pausa(1)
        texto = texto_da_barra(d.dump_hierarchy()) or ""
        if _sem_o_https(texto) == _sem_o_https(endereco):
            return True, ""
        if _sem_o_https(texto).startswith(_sem_o_https(endereco)):
            _saida(d, ["input", "keyevent", "KEYCODE_FORWARD_DEL"])
    return False, como_ficou_a_barra(texto, endereco)


def _tocando_ou_carregando(midia):
    return bool(midia) and midia["estado"] in ("tocando", "carregando")


def pagina_em_branco(xml):
    """A guia do Chrome sem nada da página: a página (o WebView) fora da tela ou sem nenhum nó dentro dela."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return False
    pagina = next((no for no in raiz.iter("node") if no.get("class") == "android.webkit.WebView"), None)
    return pagina is None or len(_nos(ET.tostring(pagina, encoding="unicode"))) <= 1


def sair_da_edicao(d, pausa):
    """A barra de endereço fora da edição pela tecla voltar, só enquanto ela está em edição. True fora dela."""
    for _ in range(VOLTAS_DA_EDICAO):
        if not barra_em_edicao(d.dump_hierarchy()):
            return True
        d.press("back")
        pausa(1)
    return not barra_em_edicao(d.dump_hierarchy())


def _sair_e_voltar_ao_chrome(d, pausa):
    """O Chrome sai da frente (a tela inicial do Android) e volta, com a mesma guia: nada é tocado na página."""
    d.press("home")
    pausa(ESPERA_DO_CHROME)
    trazer_o_chrome(d, pausa)


def escrever_o_endereco(d, endereco, pausa, enter=True):
    """
    Uma vez: o endereço escrito na barra da guia da frente do Chrome, tecla por tecla, e o Enter, com o que tocava
    antes pausado. (True, "", a tela de antes do Enter) com o Enter dado; (False, o porquê, a tela) sem ele, com a
    página de antes como estava. A espera da página nova fica com quem chama: a aula deste site (_abrir_pela_barra) ou
    a página de um curso da plataforma nova (cursos_plataforma_nova). enter=False: só escrito, com a barra em edição, para
    a página abrir quando quem chama der o Enter (dar_o_enter).
    """
    if trazer_o_chrome(d, pausa) == CHROME_DEITADO:
        return False, CHROME_DEITADO, ""
    tela = _fechar_a_folha_do_chrome(d, pausa)
    barra = barra_na_tela(tela)
    if barra and barra["id"] == CAIXA_DA_NOVA_GUIA:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, NOVA_GUIA_NA_FRENTE,
                                     f"{guias_abertas(tela) or '?'} guia(s) abertas", ok=None)
    if not barra and app_da_frente(d) == PACOTE_DO_CHROME:
        # A barra some quando a página rola para baixo: rolando para cima, ela volta.
        d.swipe(540, 700, 540, 1500, 0.3)
        pausa(1)
        tela = d.dump_hierarchy()
        barra = barra_na_tela(tela)
    if not barra:
        return False, SEM_A_BARRA if app_da_frente(d) == PACOTE_DO_CHROME else SEM_O_CHROME, tela
    pausar_o_que_toca(d, pausa)
    if barra_em_edicao(tela):
        # A edição que ficou aberta (com o que já estava escrito) sai antes: o toque abre uma nova, vazia.
        if not sair_da_edicao(d, pausa):
            return False, SEM_A_EDICAO, tela
        tela = d.dump_hierarchy()
        barra = barra_na_tela(tela)
        if not barra:
            return False, SEM_A_BARRA, tela
    d.click(*_centro(barra["caixa"]))
    # Só com a barra em edição o endereço vai pelo adb (ESPERA_DA_EDICAO). Sem a edição, nada é escrito nem voltado.
    for _ in range(ESPERA_DA_EDICAO):
        pausa(1)
        if barra_em_edicao(d.dump_hierarchy()):
            break
    else:
        return False, SEM_A_EDICAO, tela
    escrito, como_ficou = escrever_na_barra(d, endereco, pausa)
    if not escrito:
        # Sem o Enter: a barra sai da edição, e a página de antes fica como estava.
        sair_da_edicao(d, pausa)
        return False, f"{SEM_A_ESCRITA} ({como_ficou})", tela
    if enter:
        dar_o_enter(d)
    return True, "", tela


def dar_o_enter(d):
    """O Enter na barra em que o endereço já está escrito (escrever_o_endereco): a página abre."""
    _saida(d, ["input", "keyevent", "KEYCODE_ENTER"])


def _abrir_pela_barra(d, endereco, pausa):
    """Uma vez: o endereço escrito na barra da guia da frente e a página nova esperada. (tipo, porque, a tela)."""
    escrito, porque, tela = escrever_o_endereco(d, endereco, pausa)
    if not escrito:
        return None, porque, tela
    tela, fora_da_frente = "", 0
    for volta in range(1, ESPERA_DA_PAGINA_EM_BRANCO // PASSO_DA_ESPERA + 1):
        pausa(PASSO_DA_ESPERA)
        tela = _fechar_a_folha_do_chrome(d, pausa)
        if endereco_da_aula(tela) == endereco and (botao_do_play(tela) or _tocando_ou_carregando(midia_do_chrome(d))):
            return COM_VIDEO, "", tela
        em_branco = endereco_da_aula(tela) == endereco and pagina_em_branco(tela)
        if volta * PASSO_DA_ESPERA >= ESPERA_DA_PAGINA and not em_branco:
            break
        if em_branco and volta % (ESPERA_DA_PAGINA // PASSO_DA_ESPERA) == 0 and fora_da_frente < VEZES_FORA_DA_FRENTE:
            fora_da_frente += 1
            _sair_e_voltar_ao_chrome(d, pausa)
    if endereco_da_aula(tela) == endereco and pagina_em_branco(tela):
        return None, EM_BRANCO, tela
    if endereco_da_aula(tela) != endereco:
        return None, SEM_O_ENDERECO, tela
    if pagina_da_aula_pronta(tela) and not tem_player(tela):
        # A página pronta sem player: mais um tempo para o player que demora, e então é a aula sem vídeo.
        pausa(ESPERA_SEM_O_PLAYER)
        tela = d.dump_hierarchy()
        if endereco_da_aula(tela) == endereco and pagina_da_aula_pronta(tela) and not tem_player(tela):
            return ((COM_VIDEO, "", tela) if _tocando_ou_carregando(midia_do_chrome(d)) else (SEM_VIDEO, "", tela))
        if endereco_da_aula(tela) == endereco and botao_do_play(tela):
            return COM_VIDEO, "", tela
    # A página da aula sem o play: o estado do vídeo vai junto.
    return None, f"{SEM_O_PLAYER}; {descrever_a_midia(midia_do_chrome(d))}", tela


# A sessão do site vence depois de algumas horas (às 09:53 de 23/11/2026, o endereço da aula levou à página de login),
# e a guia nova (a Nova guia, onde o Chrome abre depois de horas parado) leva o endereço à página inicial do curso: o
# endereço é escrito de novo, até VEZES_NA_BARRA vezes, com o login feito no meio quando o site pede.
VEZES_NA_BARRA = 4
SEM_O_LOGIN = "o site pediu o login, e o login não passou"


def _entrar(d, pausa):
    """O login do curso com o acesso guardado (entrar_no_curso), com o escrever e o achar do explorar."""
    import postador_shopee_video as ps   # aqui dentro: o postador importa este módulo
    return entrar_no_curso(d, ps.escrever, ps.achar, pausa)


def _mesmo_site(barra, endereco):
    """A barra mostra uma página do site do curso (o mesmo do endereço da aula)?"""
    return bool(barra) and _sem_o_https(barra).split("/", 1)[0] == _sem_o_https(endereco).split("/", 1)[0]


def ir_para_o_endereco(d, endereco, pausa=None, entrar=None):
    """
    Abre o endereço da aula na guia da frente do Chrome, escrito na barra de endereço, e espera a página nova:
    (COM_VIDEO, "") com o player na tela ou o vídeo tocando sozinho; (SEM_VIDEO, "") na aula sem vídeo (um documento
    ou um texto: a página pronta, sem player nenhum, nem depois de mais um tempo); (None, o porquê) quando não abriu.
    O que tocava antes é pausado, e o vídeo tocando depois do Enter é o da página nova. Na página de login (a sessão
    do site vencida), o robô entra com o acesso guardado (pedido do Rafael de 22/11/2026:
    DECISOES.md, Trabalho com o Claude) e escreve o endereço de novo; noutra página do site, de novo (_mesmo_site).
    """
    pausa = pausa or time.sleep
    entrar = entrar or _entrar
    logado, reaberto, porque = False, False, SEM_O_ENDERECO
    for _ in range(VEZES_NA_BARRA):
        tipo, porque, tela = _abrir_pela_barra(d, endereco, pausa)
        if tipo:
            return tipo, porque
        if porque == EM_BRANCO and not reaberto:
            # A página que o Chrome não mostra à leitura da tela (a "Visualização na Web" vazia, 28/11/2026): o
            # Chrome fechado e aberto de novo uma vez, com o Menu de acessibilidade (P333 1), e o endereço de novo.
            reaberto = True
            menu_do_curso(d, pausa)
            reabrir_o_chrome(d, pausa)
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, CHROME_REABERTO, EM_BRANCO, ok=True)
            continue
        if porque == SEM_A_EDICAO or porque.startswith(SEM_A_ESCRITA):
            # A barra não abriu a edição ou não mostrou o endereço: com a página de antes como estava, de novo.
            continue
        if porque != SEM_O_ENDERECO:
            return tipo, porque
        if campos_do_login(tela):
            if logado or not entrar(d, pausa)[0]:
                return None, SEM_O_LOGIN
            logado = True
        elif not _mesmo_site(texto_da_barra(tela), endereco):
            return None, SEM_O_ENDERECO
    return None, porque


# O "Próximo" do site troca a aula na mesma página, sem trocar o endereço da barra (o teste de 23/11/2026, às 10:49): a
# aula seguinte é conferida pelo nome no Próximo, que passa a ser o da aula depois dela (ou some na última), e o tipo
# dela pela página, como na aberta pela barra. Só a 1ª aula de cada curso abre pelo endereço; a aula N, pelos N - 1
# Próximos.
FIM_DO_CURSO = "o curso terminou"
SEM_A_SEGUINTE = "o Próximo não abriu a aula seguinte"
AVISO_EM_CIMA = "um aviso do Chrome ficou em cima do Próximo"
SEM_A_PAGINA = "a página da aula não está na tela"
VOLTOU = "a página voltou para uma aula de antes"
VEZES_SEM_O_PROXIMO = 3


def _tipo_da_pagina(d, tela, pausa):
    """
    O tipo da aula que o Próximo abriu (a página nova vem do alto): (COM_VIDEO, "") com o play na tela ou o vídeo
    tocando sozinho; (SEM_VIDEO, "") com a página pronta sem player nenhum, nem depois de mais um tempo; (None, o
    porquê). A página nunca é arrastada para baixo aqui: no alto dela, o Chrome toma o arrasto por "puxar para
    atualizar" e recarrega o endereço da barra, que é o da 1ª aula aberta pela barra (o teste de 23/11/2026, às 12:00).
    """
    for _ in range(ESPERA_DA_PAGINA // PASSO_DA_ESPERA):
        if botao_do_play(tela) or _tocando_ou_carregando(midia_do_chrome(d)):
            return COM_VIDEO, ""
        if pagina_da_aula_pronta(tela) and not tem_player(tela):
            break
        pausa(PASSO_DA_ESPERA)
        tela = d.dump_hierarchy()
    if pagina_da_aula_pronta(tela) and not tem_player(tela):
        pausa(ESPERA_SEM_O_PLAYER)
        tela = d.dump_hierarchy()
        if botao_do_play(tela) or _tocando_ou_carregando(midia_do_chrome(d)):
            return COM_VIDEO, ""
        if pagina_da_aula_pronta(tela) and not tem_player(tela):
            return SEM_VIDEO, ""
    return None, f"{SEM_O_PLAYER}; {descrever_a_midia(midia_do_chrome(d))}"


def proximo_na_tela(d, pausa):
    """
    (a tela, o centro do Próximo ou None). Sem ele, a tela é lida mais VEZES_SEM_O_PROXIMO vezes: a página que ainda
    carrega não pode passar por a última aula do curso.
    """
    tela = esperar_o_aviso_sair(d, pausa)
    for _ in range(VEZES_SEM_O_PROXIMO):
        if botao_do_proximo(tela):
            break
        pausa(PASSO_DA_ESPERA)
        tela = d.dump_hierarchy()
    return tela, botao_do_proximo(tela)


def passar_para_a_seguinte(d, pausa=None):
    """
    A aula seguinte pelo Próximo da aberta: (tipo, porque, nome da aula que abriu). Sem o Próximo na página da aula (a
    última do curso), (None, FIM_DO_CURSO, ""); sem a página, (None, SEM_A_PAGINA, ""). O Próximo que some depois do
    toque (a última aula abriu) é conferido em duas leituras seguidas.
    """
    pausa = pausa or time.sleep
    tela, ponto = proximo_na_tela(d, pausa)
    if not ponto:
        return None, FIM_DO_CURSO if pagina_da_aula_pronta(tela) else SEM_A_PAGINA, ""
    nome = nome_no_proximo(tela)
    if aviso_do_chrome(tela):
        # O aviso do Chrome (o do download, com o Abrir) pode estar em cima do Próximo: nada é tocado.
        return None, AVISO_EM_CIMA, nome
    d.click(*ponto)
    sem_o_proximo = 0
    for _ in range(ESPERA_DA_PAGINA // PASSO_DA_ESPERA):
        pausa(PASSO_DA_ESPERA)
        tela = d.dump_hierarchy()
        novo = nome_no_proximo(tela)
        if novo == nome or not pagina_da_aula_pronta(tela):
            sem_o_proximo = 0
            continue
        if not novo:
            sem_o_proximo += 1
            if sem_o_proximo < 2:
                continue
        tipo, porque = _tipo_da_pagina(d, tela, pausa)
        if tipo and nome_no_proximo(d.dump_hierarchy()) == nome:
            # A página que recarregou (ou voltou) mostra de novo o Próximo da aula de antes.
            return None, VOLTOU, nome
        return tipo, porque, nome
    return None, SEM_A_SEGUINTE, nome


# --- O mapa das aulas (P293 1), só no banco do servidor ---
# Os 7 cursos da turma do Rafael pela posição na lista de Turmas do site (Continuar aprendendo → Turmas): primeiro os
# dois de Shopee Vídeo, depois os outros na ordem da lista e, por último, o dos encontros ao vivo (P293 1). Os nomes dos
# cursos não vão ao repositório. De cada curso, o mapa guarda o endereço de uma aula (passo curso:primeira:N do
# explorar), por onde a noite chega ao curso, e a lista de todas as aulas, lida da aba Módulos (curso:lista:N), com o
# que a noite já guardou de cada uma e o check do Claude (pedidos do Rafael de 24/11/2026).
ORDEM_DOS_CURSOS = (4, 5, 1, 2, 6, 7, 3, 8, 9)
# Os dois que não estavam na lista de Turmas e só apareceram no carrossel do pé da página inicial (31/12/2026, no "olhar todos os cursos,
# mas todos mesmo" do Rafael): enquanto não têm a lista das aulas, a vez passa por eles, para o curso seguinte não parar.
CURSOS_ACHADOS_DEPOIS = (8, 9)
# O vídeo que um deles repete dos outros cursos do site: 65 dos 70 do curso 8 têm o mesmo nome e a mesma duração, segundo por segundo, de
# uma aula que o Claude já viu. Ele não é gravado de novo (a regra de 31/12/2026, 16h00: a repetida só fica de fora com a duração igual
# no segundo); a página dela é guardada, porque os comentários são de outras alunas (a de 16h24: ver tudo em todos os cursos).
# DECISOES.md, Trabalho com o Claude.
REPETIDA = "repetida"
SO_A_PAGINA = "só a página, vídeo já visto"
# Os cursos da plataforma nova (P403 1 e P418 2), depois destes, no mesmo mapa e com os números daqui, na ordem da P403 1:
# os 4 bônus (a mentoria em grupo, o canal de vídeos e os 2 e-books), a formação antiga e o curso guardado 1. Depois deles, os 5
# produtos da plataforma nova que repetem cursos daqui (P432: todos menos os 2 de criptomoedas), de 27 a 31
# (cursos_plataforma_nova.REPETEM_OS_DE_ANTES). Do que um curso daqui já tem, só fica de fora o vídeo igual no segundo
# (cursos_plataforma_nova.repetida_por_conferir). A abertura e a gravação de cada aula ficam no cursos_plataforma_nova.
# Decisão do Rafael (P403 1 e P418 2): DECISOES.md, Trabalho com o Claude.
# Decisão do Rafael (P432): DECISOES.md, Monitor, deploy e servidor.
CURSOS_DA_PLATAFORMA_NOVA = (21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31)
# E, depois deles, os produtos dos outros dois cursos guardados no bot, cada um num site (cursos_guardados): de 32 a 37, os 6 do
# guardado 2 que têm a ver com as vendas e a edição, 38 e 39, os 2 do guardado 3, e 40, o de inteligência artificial que o
# Rafael tinha no site do guardado 2 e não lembrava (31/12/2026). O que cada número é fica só no banco.
# Pedidos do Rafael (13/12, 16/12, 25/12 e 31/12/2026): DECISOES.md, Trabalho com o Claude.
CURSOS_GUARDADOS = (32, 33, 34, 35, 36, 37, 38, 39, 40)
TODOS_OS_CURSOS = ORDEM_DOS_CURSOS + CURSOS_DA_PLATAFORMA_NOVA + CURSOS_GUARDADOS
CHAVE_DO_MAPA = "curso_mapa"


def mapa_das_aulas():
    """
    {"cursos": {"posição": {"aulas": [{"endereco"}], "lista": [{"modulo", "nome", "segundos", "gravada_em"?,
    "sem_video"?, "vista_em"?}], "lista_em"}}} do banco: a aula N é a lista[N - 1]; gravada_em, guardada pela noite
    (sem_video, a aula sem vídeo); vista_em, conferida pelo Claude (o check).
    """
    mapa = db.ler_config(CHAVE_DO_MAPA, {}) or {}
    mapa.setdefault("cursos", {})
    return mapa


def _mudar_o_curso(posicao, mudar):
    """Muda o curso dessa posição no mapa, numa transação só; devolve o que mudar(curso) devolver."""
    def mudar_o_mapa(mapa):
        return mudar(mapa.setdefault("cursos", {}).setdefault(str(int(posicao)), {"aulas": []}))
    return db.atualizar_config(CHAVE_DO_MAPA, mudar_o_mapa)


def guardar_a_primeira_aula(posicao, endereco):
    """
    O endereço de uma aula do curso nessa posição da lista de Turmas, guardado pelo Claude (passo curso:primeira:N):
    é por ele que a noite chega ao curso (o site abre nele a aula em que parou), e dali a aula da vez vem pela lista
    (abrir_pela_lista). Troca o que estava. True se guardou.
    """
    if int(posicao) not in ORDEM_DOS_CURSOS or not CAMINHO_DA_AULA.fullmatch(endereco.removeprefix("https://")):
        return False

    def mudar(curso):
        curso["aulas"] = [{"endereco": endereco}]
        return True
    return bool(_mudar_o_curso(posicao, mudar))


def proxima_aula(mapa=None, pular=()):
    """
    A aula da vez, na ordem dos cursos e na ordem da lista de cada um (pedido do Rafael de 24/11/2026: aula por aula,
    da 1ª à última, curso por curso): (posição, número) da 1ª aula da lista que a noite ainda não guardou nem o Claude
    conferiu. A guardada espera a conferência do Claude, que a marca como vista (o check) ou manda refazer (inteira, do
    início: P295 1). As de `pular` ((posição, número), as que não foram guardadas nesta noite) ficam para a noite
    seguinte: nenhuma aula é pulada. A noite para no curso da vez que ainda não tem a lista (curso:lista:N), sem passar
    ao seguinte (curso por curso, na ordem), menos nos CURSOS_ACHADOS_DEPOIS. None sem nada a gravar.
    """
    mapa = mapa or mapa_das_aulas()
    for posicao in ORDEM_DOS_CURSOS:
        lista = lista_do_curso(posicao, mapa)
        if not lista and posicao in CURSOS_ACHADOS_DEPOIS:
            continue
        if not lista:
            return None
        for numero, aula in enumerate(lista, 1):
            if not aula.get("gravada_em") and not aula.get("vista_em") and (posicao, numero) not in pular:
                return posicao, numero
    return None


def _palavras_do_nome(nome):
    """As palavras do nome da aula em ordem alfabética, sem acento nem pontuação: a data no começo ou no fim dá no mesmo."""
    sem_acento = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode().lower()
    return sorted(re.findall(r"[a-z0-9]+", sem_acento))


def repetida_de(posicao, numero, mapa=None):
    """
    A aula de outro curso do site que é o mesmo vídeo desta, (curso, número), ou None: as mesmas palavras no nome, a mesma duração no
    segundo e o check do Claude. Só nos CURSOS_ACHADOS_DEPOIS, e nunca na que ele mandou gravar (MANDADA_REFAZER).
    """
    if posicao not in CURSOS_ACHADOS_DEPOIS:
        return None
    mapa = mapa or mapa_das_aulas()
    aula = lista_do_curso(posicao, mapa)[int(numero) - 1]
    if not aula.get("segundos") or aula.get(MANDADA_REFAZER):
        return None
    nome = _palavras_do_nome(aula["nome"])
    for curso in ORDEM_DOS_CURSOS:
        for outra, vista in enumerate(lista_do_curso(curso, mapa) if curso not in CURSOS_ACHADOS_DEPOIS else (), 1):
            if (vista.get("vista_em") and vista.get("segundos") == aula["segundos"]
                    and _palavras_do_nome(vista.get("nome")) == nome):
                return curso, outra
    return None


def curso_sem_a_lista(mapa=None):
    """O curso em que a noite para por não ter a lista das aulas (os de antes dele todos gravados), ou None."""
    mapa = mapa or mapa_das_aulas()
    for posicao in ORDEM_DOS_CURSOS:
        lista = lista_do_curso(posicao, mapa)
        if not lista and posicao in CURSOS_ACHADOS_DEPOIS:
            continue
        if not lista:
            return posicao
        if any(not aula.get("gravada_em") and not aula.get("vista_em") for aula in lista):
            return None
    return None


# As regravações depois do curso (P379 1, 11/12/2026): quando não sobra aula nova por gravar (todas guardadas pela noite
# ou com o check, e todo curso com a lista), as aulas daqui voltam à fila uma vez só, como no refazer do Claude, e a vez
# segue nelas, no dia todo, antes de o robô voltar. Na ordem dos cursos, primeiro vêm as 156 das notas perdidas (P354 1:
# os cursos 4, 5 e 1 inteiros e as aulas 1 a 70 e 75 a 78 do curso 2), depois as 163 de outras plataformas já vistas do
# curso 7 (P378 2 e P380 1: o perfil, a rede social de fotos, os grupos de ofertas, o conteúdo, as automações e as
# outras lojas; as do curso 2 não, porque o curso 7 ensina o mesmo, em versão mais nova). O robô volta quando o Claude
# as vir (CURSO_EM_ANDAMENTO = False).
# Decisão do Rafael: DECISOES.md, Trabalho com o Claude.
# O site põe aulas novas no meio da lista (os encontros ao vivo, toda semana), e a lista relida muda o número das aulas
# de depois delas: em 12/12/2026, às 21:25, a do curso 7 passou de 402 a 408 aulas, com as 6 novas nas posições 26 a
# 31, e as faixas de antes apontariam 6 aulas para trás. As faixas daqui contam na lista do tamanho de
# LISTAS_DAS_REGRAVACOES e viram, uma vez por curso, a marca MARCA_DA_REGRAVACAO em cada aula (marcar_as_regravacoes),
# que passa para a lista relida pelo módulo e pelo nome, como o check (guardar_a_lista): é a marca que volta à fila.
REGRAVAR_DEPOIS_DO_CURSO = {4: "1-19", 5: "1-35", 1: "1-28", 2: "1-70,75-78",
                            7: "86-95,98-137,140-170,173-222,225-256"}
LISTAS_DAS_REGRAVACOES = {4: 19, 5: 35, 1: 28, 2: 362, 7: 408}
MARCA_DA_REGRAVACAO = "regravar"
CHAVE_DAS_REGRAVACOES = "curso_regravacoes"
PROCESSO_DAS_REGRAVACOES = "regravações depois do curso"


def marcar_as_regravacoes(agora=None):
    """
    As faixas de REGRAVAR_DEPOIS_DO_CURSO viram a marca MARCA_DA_REGRAVACAO nas aulas da lista de cada curso, uma vez
    por curso, só com a lista do tamanho delas (LISTAS_DAS_REGRAVACOES): a lista de outro tamanho já não tem as aulas
    nos números das faixas. Os cursos marcados ficam na chave CHAVE_DAS_REGRAVACOES ("marcados"). Devolve os cursos
    marcados agora.
    """
    if not CURSO_EM_ANDAMENTO:
        return []
    feitos = set((db.ler_config(CHAVE_DAS_REGRAVACOES, {}) or {}).get("marcados") or [])
    faltam = [posicao for posicao in REGRAVAR_DEPOIS_DO_CURSO if posicao not in feitos]
    # Só grava o mapa com algum curso pronto para a marca: a vez e o agendador passam por aqui a cada aula.
    mapa = mapa_das_aulas()
    if not any(len(lista_do_curso(posicao, mapa)) == LISTAS_DAS_REGRAVACOES.get(posicao) for posicao in faltam):
        return []
    momento = _texto(_agora(agora))

    def marcar(mapa):
        marcados = []
        for posicao in faltam:
            lista = (mapa.get("cursos", {}).get(str(posicao)) or {}).get("lista") or []
            if len(lista) != LISTAS_DAS_REGRAVACOES.get(posicao):
                continue
            for numero in numeros_das_aulas(f"{posicao}:{REGRAVAR_DEPOIS_DO_CURSO[posicao]}")[posicao]:
                if numero <= len(lista):
                    lista[numero - 1][MARCA_DA_REGRAVACAO] = momento
            marcados.append(posicao)
        return marcados
    marcados = db.atualizar_config(CHAVE_DO_MAPA, marcar) or []
    if marcados:
        def anotar(valor):
            valor["marcados"] = sorted(set(valor.get("marcados") or []) | set(marcados))
        db.atualizar_config(CHAVE_DAS_REGRAVACOES, anotar)
    return marcados


def regravacoes_na_fila(agora=None):
    """
    As regravações da P379 1, uma vez só: sem aula nova por gravar (proxima_aula sem nada e curso_sem_a_lista também),
    as aulas com a marca MARCA_DA_REGRAVACAO voltam à fila como no refazer (conferir_as_aulas com vistas=False), e a
    chave CHAVE_DAS_REGRAVACOES guarda quando. Com um curso ainda sem a marca (a lista dele mudou de tamanho antes de
    ela ser posta), nada volta: as faixas pedem o Claude, e o registro diz qual curso, uma vez por dia. Devolve quantas
    voltaram: 0 com aula nova ainda por gravar, com elas já postas na fila ou com o curso terminado.
    """
    if not CURSO_EM_ANDAMENTO or (db.ler_config(CHAVE_DAS_REGRAVACOES, {}) or {}).get("na_fila_em"):
        return 0
    marcar_as_regravacoes(agora)
    mapa = mapa_das_aulas()
    if proxima_aula(mapa) is not None or curso_sem_a_lista(mapa) is not None:
        return 0
    chave = db.ler_config(CHAVE_DAS_REGRAVACOES, {}) or {}
    sem_a_marca = [posicao for posicao in REGRAVAR_DEPOIS_DO_CURSO if posicao not in (chave.get("marcados") or [])]
    if sem_a_marca:
        hoje = _texto(_agora(agora))[:10]
        if chave.get("sem_a_marca_em") != hoje:
            db.atualizar_config(CHAVE_DAS_REGRAVACOES, lambda valor: valor.update(sem_a_marca_em=hoje))
            for posicao in sem_a_marca:
                registro_processos.registrar(
                    REGISTRO_DO_CURSO, PROCESSO_DAS_REGRAVACOES, "sem a marca",
                    f"curso {posicao}: a lista tem {len(lista_do_curso(posicao, mapa))} aula(s), e as faixas contam "
                    f"na de {LISTAS_DAS_REGRAVACOES.get(posicao)}", ok=False)
        return 0
    voltaram = 0
    for posicao in REGRAVAR_DEPOIS_DO_CURSO:
        numeros = [numero for numero, aula in enumerate(lista_do_curso(posicao, mapa), 1)
                   if aula.get(MARCA_DA_REGRAVACAO)]
        voltaram += conferir_as_aulas(posicao, numeros, vistas=False, agora=agora)
    momento = _texto(_agora(agora))
    db.atualizar_config(CHAVE_DAS_REGRAVACOES, lambda valor: valor.update(na_fila_em=momento, aulas=voltaram))
    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DAS_REGRAVACOES, "na fila", f"{voltaram} aula(s)", ok=True)
    return voltaram


def aula_por_gravar(pular=()):
    """
    A aula da vez (proxima_aula) e, sem nenhuma aula nova, as regravações da P379 1 postas na fila, uma vez só. Antes,
    a marca das regravações, posta logo que a lista de cada curso tem o tamanho das faixas (marcar_as_regravacoes).
    """
    marcar_as_regravacoes()
    da_vez = proxima_aula(pular=pular)
    if da_vez is None and regravacoes_na_fila():
        da_vez = proxima_aula(pular=pular)
    return da_vez


def _a_aula(curso, numero, mudar):
    """Muda a aula `numero` da lista do curso (a lista[numero - 1]), se ela está na lista."""
    lista = curso.get("lista") or []
    if 1 <= int(numero) <= len(lista):
        mudar(lista[int(numero) - 1])


def anotar_a_aula_gravada(posicao, numero, agora=None, sem_video=False, repetida=None):
    """
    A aula da lista do curso guardada inteira (gravada ou, sem vídeo, com a página e o documento): espera a conferência
    do Claude, e a noite segue para a seguinte. repetida: a aula já vista que é o mesmo vídeo (repetida_de), que fica
    anotada nela.
    """
    if int(posicao) == CURSO_DO_YOUTUBE:
        anotar_o_video_gravado(numero, agora)
        return
    momento = _texto(_agora(agora))

    def marcar(aula):
        aula["gravada_em"] = momento
        if sem_video:
            aula["sem_video"] = momento
        if repetida:
            aula[REPETIDA] = "%d:%d" % repetida
    _mudar_o_curso(posicao, lambda curso: _a_aula(curso, numero, marcar))


def desmarcar_a_aula(posicao, numero):
    """A aula gravada que não serviu (preta ou muda) volta a ficar por gravar (o vídeo do YouTube, também)."""
    if int(posicao) == CURSO_DO_YOUTUBE:
        desmarcar_o_video(numero)
        return
    _mudar_o_curso(posicao, lambda curso: _a_aula(curso, numero, lambda aula: aula.pop("gravada_em", None)))


# A aula que o Claude mandou gravar de novo, até o check dela: o que faltar outra vez vai aos casos
# (cursos_plataforma_nova._texto_do_video_antes_do_play).
MANDADA_REFAZER = "refeita"


def conferir_as_aulas(posicao, numeros, vistas=True, agora=None):
    """
    A conferência do Claude (pedidos do Rafael de 24/11/2026: o check só depois de ver que a aula certa foi vista
    inteira e que algo foi aprendido): vistas=True marca as aulas como vistas (o check); vistas=False manda refazer
    (a noite grava de novo, inteira, do início). Os vídeos do YouTube das aulas vêm com CURSO_DO_YOUTUBE e o número
    deles na lista (conferir_os_videos). Devolve quantas mudaram.
    """
    if int(posicao) == CURSO_DO_YOUTUBE:
        mudados = conferir_os_videos(numeros, vistas, agora)
        for numero in numeros:
            tirar_os_segundos(posicao, numero)
        return mudados
    momento, numeros = _texto(_agora(agora)), {int(numero) for numero in numeros}

    def mudar(curso):
        mudadas = 0
        for numero, aula in enumerate(curso.get("lista") or [], 1):
            if numero not in numeros:
                continue
            if vistas:
                aula["vista_em"] = momento
                aula.pop(MANDADA_REFAZER, None)
            else:
                # A repetida de outro curso (cursos_plataforma_nova.FORA) também volta à fila quando é mandada gravar.
                for chave in ("gravada_em", "sem_video", "vista_em", "fora", REPETIDA):
                    aula.pop(chave, None)
                aula[MANDADA_REFAZER] = True
            mudadas += 1
        return mudadas
    mudadas = _mudar_o_curso(posicao, mudar) or 0
    # P337 1: com o check ou o refazer, o vídeo de todos os segundos da aula sai (o refazer grava outro).
    for numero in numeros:
        tirar_os_segundos(posicao, numero)
    if not vistas:
        # A aula refeita lê os links dela de novo (a memória dos links lidos).
        esquecer_os_links_lidos(posicao, numeros)
    return mudadas


def numeros_das_aulas(texto):
    """
    As aulas da conferência em números, por curso: "4:15,16;5:2-35" dá {4: {15, 16}, 5: {2, ..., 35}}; os vídeos do
    YouTube das aulas, com CURSO_DO_YOUTUBE ("99:1-4"). ValueError no texto fora desse formato (só números vão ao log
    público do cursos_robo.yml).
    """
    cursos = {}
    for parte in filter(None, (pedaco.strip() for pedaco in (texto or "").split(";"))):
        achado = re.fullmatch(r"(\d+):([\d,\-\s]+)", parte)
        if not achado or int(achado.group(1)) not in (*TODOS_OS_CURSOS, CURSO_DO_YOUTUBE):
            raise ValueError(parte)
        numeros = cursos.setdefault(int(achado.group(1)), set())
        for faixa in filter(None, (pedaco.strip() for pedaco in achado.group(2).split(","))):
            ponta = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", faixa)
            if not ponta:
                raise ValueError(faixa)
            inicio, fim = int(ponta.group(1)), int(ponta.group(2) or ponta.group(1))
            if inicio < 1 or fim < inicio:
                raise ValueError(faixa)
            numeros.update(range(inicio, fim + 1))
    return cursos


# --- Os vídeos do YouTube que as aulas recomendam (P349 1 e P350 1, respondidas em 30/11/2026) ---
# O vídeo do YouTube que uma aula recomenda é gravado inteiro pelo celular do robô, e o Claude o vê antes do check da
# aula; no YouTube do Chrome, o único toque é o aviso de som. A lista vem do Claude, cifrada com a chave do servidor
# (cursos_robo.yml, ação youtube), e fica só no banco: o endereço de cada vídeo e as aulas que o recomendam (o mesmo
# vídeo pode vir de várias aulas, e é gravado uma vez). Antes de a vez gravar, o Claude vê a página do vídeo pelo
# explorar (curso:youtube:K, com o celular mudo): o anúncio, o aviso de som e o fim.
# Decisão do Rafael: DECISOES.md, Trabalho com o Claude.
CHAVE_DOS_VIDEOS = "curso_videos_recomendados"
ENDERECO_DO_YOUTUBE = re.compile(r"https://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?v=|shorts/)|youtu\.be/)"
                                 r"[A-Za-z0-9_-]{11}(?:[?&][A-Za-z0-9_=&.%-]*)?")
# O tutorial do TikTok que uma aula indica entra na mesma lista, e a vez o grava do mesmo jeito, pelo caminho da página dele
# (gravar_o_video, "O tutorial do TikTok").
ENDERECO_DO_TIKTOK = re.compile(r"https://(?:www\.|m\.)?tiktok\.com/@[\w.-]+/video/\d{15,21}")
AULA_DO_VIDEO = re.compile(r"(\d+):(\d+)")
MAXIMO_DE_VIDEOS = 30
# A página do vídeo aberta pelo explorar espera este tanto antes do print: o anúncio ou o vídeo já começou.
ESPERA_DO_VIDEO = 10


class VideosRecusados(ValueError):
    """A lista que veio cifrada não vale (a mensagem é fixa, sem o endereço nem a aula)."""


def videos_recomendados():
    """[{"endereco", "aulas": ["C:N", ...]}] do banco, na ordem em que o Claude mandou; [] sem a lista."""
    return list((db.ler_config(CHAVE_DOS_VIDEOS, {}) or {}).get("videos") or [])


def _video_para_guardar(video, mapa):
    """O vídeo que veio na lista, limpo e conferido ({endereco, aulas}); VideosRecusados quando algo não vale."""
    if not isinstance(video, dict) or set(video) - {"endereco", "aulas"}:
        raise VideosRecusados("um vídeo com um campo desconhecido")
    endereco = video.get("endereco")
    if not isinstance(endereco, str) or not (ENDERECO_DO_YOUTUBE.fullmatch(endereco.strip())
                                             or ENDERECO_DO_TIKTOK.fullmatch(endereco.strip())):
        raise VideosRecusados("um endereço que não é o de um vídeo do YouTube nem do TikTok")
    aulas = video.get("aulas")
    if not isinstance(aulas, list) or not aulas:
        raise VideosRecusados("um vídeo sem a aula que o recomenda")
    limpas = []
    for aula in aulas:
        achado = AULA_DO_VIDEO.fullmatch(str(aula).strip())
        if not achado or int(achado.group(1)) not in TODOS_OS_CURSOS:
            raise VideosRecusados("uma aula fora do formato CURSO:AULA")
        posicao, numero = int(achado.group(1)), int(achado.group(2))
        if not 1 <= numero <= len(lista_do_curso(posicao, mapa)):
            raise VideosRecusados("uma aula que não está na lista do curso")
        limpas.append(f"{posicao}:{numero}")
    return {"endereco": endereco.strip(), "aulas": limpas}


def guardar_os_videos(texto_cifrado, valor_chave=None, agora=None):
    """
    A lista dos vídeos do YouTube que o Claude mandou cifrada ({"videos": [{"endereco", "aulas": ["3:23", ...]}]}),
    aberta com a chave do servidor e conferida antes de gravar: só endereços de vídeo do YouTube ou do TikTok, cada um uma vez, e
    aulas da lista de cada curso. A lista nova substitui a de antes; o mesmo endereço fica com o que a vez já anotou
    dele. Devolve quantos vídeos ficaram; VideosRecusados quando algo não vale.
    """
    from cryptography.fernet import Fernet, InvalidToken
    import registro_privado
    try:
        dados = json.loads(Fernet(valor_chave or registro_privado.chave()).decrypt(
            (texto_cifrado or "").strip().encode()))
    except (InvalidToken, ValueError):
        raise VideosRecusados("o texto não abre com a chave do servidor") from None
    videos = dados.get("videos") if isinstance(dados, dict) else None
    if not isinstance(videos, list) or not videos or len(videos) > MAXIMO_DE_VIDEOS:
        raise VideosRecusados(f"a lista precisa ter de 1 a {MAXIMO_DE_VIDEOS} vídeos")
    mapa = mapa_das_aulas()
    novos = [_video_para_guardar(video, mapa) for video in videos]
    if len({video["endereco"] for video in novos}) != len(novos):
        raise VideosRecusados("um endereço repetido na lista")
    momento = _texto(_agora(agora))

    def trocar(valor):
        antes = {video.get("endereco"): video for video in valor.get("videos") or []}
        for video in novos:
            for campo, dado in antes.get(video["endereco"], {}).items():
                video.setdefault(campo, dado)
        valor.update(videos=novos, posto_em=momento)
    db.atualizar_config(CHAVE_DOS_VIDEOS, trocar)
    return len(novos)


# A vez grava os vídeos da lista antes da aula seguinte (P349 1: logo depois da aula que o recomenda), um a um, na
# ordem da lista (gravar_o_video): a gravação vai ao ajudante como uma aula, com CURSO_DO_YOUTUBE no lugar do curso e
# o número do vídeo na lista no lugar da aula (a pasta ...-c99-aK, com a fala e as telas, no pacote do Claude). O
# vídeo que não fica gravado inteiro numa vez, ou que o ajudante recusa (preto ou mudo), volta na vez seguinte, até
# TENTATIVAS_DO_VIDEO vezes; depois fica de lado, e o registro diz qual, até o Claude mandá-lo gravar de novo
# (cursos_robo.yml, refazer com 99:K). O check do vídeo é o do Claude (conferir com 99:K), depois de vê-lo.
CURSO_DO_YOUTUBE = 99
TENTATIVAS_DO_VIDEO = 3
PROCESSO_DO_VIDEO = "vídeo do YouTube"


def video_por_gravar(pular=()):
    """
    (o número do vídeo na lista, de 1 em diante, o vídeo) do 1º ainda não gravado, fora dos pulados nesta vez, dos que
    ficaram de lado (TENTATIVAS_DO_VIDEO) e dos que o Claude já viu por outro caminho, com o check; None sem nenhum.
    """
    for numero, video in enumerate(videos_recomendados(), 1):
        if (video.get("gravado_em") or video.get("vista_em") or numero in pular
                or (video.get("tentativas") or 0) >= TENTATIVAS_DO_VIDEO):
            continue
        return numero, video
    return None


def _mudar_o_video(numero, mudar):
    """Muda o vídeo `numero` da lista (de 1 em diante), numa transação só; devolve o que mudar(vídeo) devolver."""
    def mudar_a_lista(valor):
        videos = valor.get("videos") or []
        return mudar(videos[int(numero) - 1]) if 1 <= int(numero) <= len(videos) else None
    return db.atualizar_config(CHAVE_DOS_VIDEOS, mudar_a_lista)


def anotar_o_video_gravado(numero, agora=None):
    """O vídeo gravado inteiro: espera o ajudante e a conferência do Claude, e a vez segue para o seguinte."""
    momento = _texto(_agora(agora))
    _mudar_o_video(numero, lambda video: video.update(gravado_em=momento))


def anotar_a_tentativa_do_video(numero):
    """
    Mais uma vez em que o vídeo não ficou gravado (pela metade, sem abrir ou recusado pelo ajudante). Na vez número
    TENTATIVAS_DO_VIDEO, ele fica de lado, e o registro diz qual. Devolve as tentativas.
    """
    def somar(video):
        video["tentativas"] = (video.get("tentativas") or 0) + 1
        return video["tentativas"]
    tentativas = _mudar_o_video(numero, somar) or 0
    if tentativas == TENTATIVAS_DO_VIDEO:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DO_VIDEO, "de lado",
                                     f"{qual_aula(CURSO_DO_YOUTUBE, numero)}: {tentativas} tentativa(s)", ok=False)
    return tentativas


def desmarcar_o_video(numero):
    """O vídeo gravado que o ajudante recusou (preto ou mudo) volta a ficar por gravar e conta como uma tentativa."""
    _mudar_o_video(numero, lambda video: video.pop("gravado_em", None))
    anotar_a_tentativa_do_video(numero)


def conferir_os_videos(numeros, vistas=True, agora=None):
    """
    A conferência do Claude nos vídeos (conferir_as_aulas com CURSO_DO_YOUTUBE): vistas=True marca como vistos (o
    check); vistas=False manda gravar de novo, do zero, também o que ficou de lado. Devolve quantos mudaram.
    """
    momento, numeros = _texto(_agora(agora)), {int(numero) for numero in numeros}

    def mudar(valor):
        mudados = 0
        for numero, video in enumerate(valor.get("videos") or [], 1):
            if numero not in numeros:
                continue
            if vistas:
                video["vista_em"] = momento
            else:
                for chave in ("gravado_em", "vista_em", "tentativas"):
                    video.pop(chave, None)
            mudados += 1
        return mudados
    return db.atualizar_config(CHAVE_DOS_VIDEOS, mudar) or 0


def resumo_dos_videos():
    """Os vídeos do YouTube em números: os da lista, os gravados, os vistos (check) e os que ficaram de lado."""
    videos = videos_recomendados()
    gravados = sum(1 for video in videos if video.get("gravado_em"))
    vistos = sum(1 for video in videos if video.get("vista_em"))
    de_lado = sum(1 for video in videos if not video.get("gravado_em")
                  and (video.get("tentativas") or 0) >= TENTATIVAS_DO_VIDEO)
    return (f"vídeos do YouTube: {gravados} de {len(videos)} gravado(s), {vistos} visto(s)"
            + (f", {de_lado} de lado" if de_lado else ""))


def resumo_do_mapa(mapa=None):
    """O mapa só em números, curso a curso na ordem: as aulas da lista, as guardadas pela noite e as vistas (check)."""
    mapa = mapa or mapa_das_aulas()
    partes = []
    for posicao in TODOS_OS_CURSOS:
        lista = lista_do_curso(posicao, mapa)
        if not lista and posicao in CURSOS_DA_PLATAFORMA_NOVA + CURSOS_GUARDADOS:
            # Estes entram no resumo só com a lista lida (curso:nova e curso:guardado dizem o preparo deles).
            continue
        if not lista:
            partes.append(f"curso {posicao}: sem a lista das aulas")
            continue
        vistas = sum(1 for aula in lista if aula.get("vista_em"))
        guardadas = sum(1 for aula in lista if aula.get("gravada_em") and not aula.get("vista_em"))
        partes.append(f"curso {posicao}: {vistas} de {len(lista)} aula(s) vista(s), "
                      f"{guardadas} esperando a conferência")
    if videos_recomendados():
        partes.append(resumo_dos_videos())
    return "; ".join(partes)


# --- A lista das aulas, pela aba Módulos (pedido do Rafael de 24/11/2026, às 00:17) ---
# O endereço guardado de cada curso abre a aula em que o site parou (a 1ª ainda não vista), e não a 1ª do curso: na
# noite de 24/11/2026, o curso 4 abriu na 15ª aula (as de antes o Rafael viu à mão) e o 5 na 2ª (a 1ª, o teste de dia
# viu). A lista inteira, na ordem, vem da aba Módulos: cada módulo é um botão ("N% Nome do módulo", às vezes sem o
# andamento), e o aberto mostra embaixo uma linha por aula, mais à direita ("Nome 7:28"; a aula sem vídeo pode vir sem a
# duração). O Claude a lê de dia, com o celular mudo, pelo passo curso:lista:N do explorar, e ela fica no mapa (só no
# banco do servidor), com os módulos na ordem e as aulas na ordem de cada um: é a lista das aulas com o check de cada
# uma que o Rafael pediu. Só os botões dos módulos são tocados, e a página só rola para baixo (o dedo para cima): no
# alto dela, o arrasto para baixo recarregaria a página.
ID_DA_LISTA = "-content-modules"
# O módulo é o botão do acordeão, com o identificador que começa assim, e a aula, o botão sem identificador. O nome do
# módulo pode vir sem o andamento na frente: o 1º módulo do curso 5 (em 24/11/2026) vem sem o "0%", e só o botão com
# o andamento contava como módulo: ele nunca era aberto, e a aula dele ficava fora da lista.
ID_DO_MODULO = "radix-"
MODULO_DA_LISTA = re.compile(r"(?:\d{1,3}%\s+)?(?P<nome>.*\S)")
# O botão baixo demais está cortado pela beira da tela (ou embaixo da barra do Próximo): não é tocado.
ALTURA_DO_BOTAO = 60
# Embaixo do módulo aberto vem a 1ª aula dele: sem esse espaço à vista, a lista rola antes de saber se ele está aberto.
ESPACO_DA_AULA = 160
# O curso mais longo da turma tem centenas de aulas (402 no curso 7, pelo progresso da página em 24/11/2026): a lista
# inteira leva centenas de leituras da tela, entre rolagens, toques nos módulos e voltas da caixa (cerca de 410 num
# curso de mentira do mesmo tamanho).
VOLTAS_DA_LISTA = 1000
ESPERA_DO_MODULO = 1.5
# O botão do módulo só é tocado parado: no mesmo lugar em duas leituras seguidas da tela, com ESPERA_DO_TOQUE_PARADO
# entre elas. Em 12/12/2026, às 15:00, a leitura da lista do curso 7 pelo explorar terminou numa aula do módulo de
# mentorias, aberta sem querer, e desistiu com a página trocando de aula três vezes (PAGINA_TROCADA): o site rola a
# caixa da lista sozinho depois de abrir um módulo, e o toque feito no lugar da leitura de antes caía em outra linha.
ESPERA_DO_TOQUE_PARADO = 1
# A duração da linha da aula só aparece com a linha dentro da caixa da lista: o site a põe quando a linha passa pela
# parte da caixa que se vê (às vezes um instante depois), e ela fica com o módulo aberto. A linha fora da caixa, por
# cima ou por baixo, vem sem a duração que tem (em 24/11/2026, aberto um módulo do curso 4, o site rolou a caixa até a
# aula aberta, e a 1ª aula do módulo, um vídeo, ficou por cima da caixa sem passar por dentro dela, e a lista a
# guardou sem a duração). Só a linha lida dentro da caixa diz que a aula não tem duração: a tela com uma dessas é lida
# de novo, com essas esperas (s), antes de a leitura seguir; nas primeiras aulas de um módulo que acabou de abrir, a
# duração demorou mais de 2 s (a 3ª leitura do mesmo dia, nos cursos 1, 3 e 4). A linha sem a duração por cima da
# caixa, que não passou por dentro dela, faz a caixa voltar, por dentro, até ela; sem avanço em VOLTAS_SEM_AVANCO
# voltas seguidas, a aula fica sem a duração conferida (sem_conferir), e o log do explorar diz quantas.
ESPERAS_DA_DURACAO = (1.0, 2.0, 3.0, 4.0)
RELEITURAS_DA_DURACAO = len(ESPERAS_DA_DURACAO)
VOLTAS_SEM_AVANCO = 3
POR_CIMA, POR_BAIXO = "por cima", "por baixo"
SEM_A_LISTA = "a aba Módulos não apareceu na tela"
LISTA_SEM_O_COMECO = "o começo da lista ficou fora da tela"
LISTA_PELA_METADE = "a lista das aulas não chegou ao fim"
MODULO_SEM_TOQUE = "o botão de um módulo ficou fora do alcance"
# A lista das aulas rola por dentro de uma caixa só dela (a altura tem limite). Na leitura da tela, as linhas que
# rolaram para fora da caixa continuam lá, com o lugar que teriam, por cima das abas e do player (o curso 4, em
# 24/11/2026): só a linha inteira dentro da caixa é tocada. Aberto um módulo, o site rola a caixa sozinho até a aula
# aberta na página, e o botão dele e as primeiras aulas saem por cima: a lista lia as aulas seguintes como do módulo de
# antes, sem as primeiras. A caixa volta arrastada para baixo por dentro dela (o dedo para baixo sem sair da caixa), só
# enquanto há linha escondida por cima dela, e a página não se mexe.
SUBIDA_NA_LISTA = 400
SUBIDAS_DA_LISTA = 200
MODULO_FORA_DA_TELA = "o módulo aberto saiu da lista e não voltou"
# A página que troca de aula no meio da leitura (o Próximo com outro nome): em 12/12/2026, curso 7, o endereço guardado
# abriu a aula em que o site parou e, uns 10 s depois, a do endereço; a página redesenhada perdia a leitura (o módulo
# tocado sumia da tela). A leitura recomeça do começo da lista, na página nova, depois de ESPERA_DA_PAGINA_NOVA; a que
# troca de aula de novo sem a lista avançar desiste depois de RECOMECOS_SEM_AVANCO recomeços.
ESPERA_DA_PAGINA_NOVA = 4
RECOMECOS_SEM_AVANCO = 2
# A página que troca de aula logo depois do toque no botão de um módulo (até LEITURAS_DEPOIS_DO_TOQUE leituras da tela
# depois dele) é o site levando à 1ª aula do módulo (desde 12/12/2026, PASSOS_PELO_PROXIMO): a leitura segue de onde
# estava, sem recomeçar, e o módulo é tocado de novo, já com a página nele (aí só abre). Cada módulo passa por isso no
# máximo VEZES_QUE_O_MODULO_LEVA vezes; depois, a troca conta como as outras (PAGINA_TROCADA).
LEITURAS_DEPOIS_DO_TOQUE = 3
VEZES_QUE_O_MODULO_LEVA = 2
PAGINA_TROCADA = "a página trocou de aula no meio da leitura, sem a lista avançar"


# O alto da página da aula diz o andamento do curso ("12% concluído · 3/28 aulas"): o total confere a lista lida.
TOTAL_DO_CURSO = re.compile(r"concluído\s*·\s*\d+\s*/\s*(?P<total>\d+)\s+aulas")


def total_de_aulas(xml):
    """O total de aulas do curso, pelo andamento no alto da página da aula; None sem ele na tela."""
    for no in _nos(xml):
        achado = TOTAL_DO_CURSO.search(" ".join(no["texto"].split()))
        if achado:
            return int(achado["total"])
    return None


def itens_da_lista(xml):
    """
    A aba Módulos à vista: (a caixa da lista na tela, [{"tipo": "módulo" ou "aula", "nome", "segundos", "caixa"}] de
    cima para baixo); None sem ela na tela. A aula sem a duração na linha tem segundos None.
    """
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return None
    lista = next((no for no in raiz.iter("node") if no.get("resource-id", "").endswith(ID_DA_LISTA)), None)
    caixa = re.fullmatch(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", lista.get("bounds", "")) if lista is not None \
        else None
    if not caixa:
        return None
    pais = {filho: pai for pai in lista.iter("node") for filho in pai}
    itens = []
    for elemento in lista.iter("node"):
        no = _no(elemento)
        texto = " ".join(no["texto"].split()) if no else ""
        if not texto or not no["clicavel"] or no["classe"] != "Button" or texto.startswith(ROTULO_DO_PROXIMO):
            continue
        if no["id"].startswith(ID_DO_MODULO):
            itens.append({"tipo": "módulo", "nome": MODULO_DA_LISTA.fullmatch(texto)["nome"], "segundos": None,
                          "caixa": no["caixa"]})
        elif not no["id"]:
            linha = LINHA_DA_AULA.fullmatch(texto)
            itens.append({"tipo": "aula", "nome": linha["nome"] if linha else texto,
                          "segundos": segundos_do_tempo(linha["tempo"]) if linha else None, "caixa": no["caixa"],
                          "aula": _numero_da_aula(elemento, pais)})
    return tuple(map(int, caixa.groups())), sorted(itens, key=lambda item: item["caixa"][1])


def _numero_da_aula(elemento, pais):
    """
    O número da aula no site, o do bloco em volta da linha dela na lista (o id só de algarismos, como "4981"); "" sem
    ele. É a identidade da linha em toda leitura, também quando o texto dela muda (a duração que aparece depois).
    """
    while elemento is not None:
        ident = elemento.get("resource-id", "").split(":id/")[-1]
        if ident.isdigit():
            return ident
        elemento = pais.get(elemento)
    return ""


def _tocavel(tela, caixa):
    """O botão está inteiro na tela, acima da barra do Próximo e longe da bolha do chat e da barra do Chrome?"""
    return (caixa[3] - caixa[1] >= ALTURA_DO_BOTAO and caixa[3] < _topo_do_proximo(tela)
            and _livre_para_tocar(tela, _centro(caixa)))


# O último módulo da lista meio escondido pela barra do Próximo (12/12/2026, às 18:39, o curso 7 pelo explorar): a
# caixa da lista desce por trás da barra no fim da página, e, com a caixa rolada até o fim, o botão do último módulo
# fica com só uns 30 px à vista acima dela; nem a página nem a caixa andam mais, e a lista parava ("o botão de um
# módulo ficou fora do alcance"). Com pelo menos BOTAO_A_VISTA à vista, o toque vai ao meio da parte à vista.
BOTAO_A_VISTA = 24


def _ponto_do_toque(tela, caixa):
    """
    O ponto do toque no botão de um módulo: o centro dele, inteiro na tela (_tocavel), ou, com o pé escondido pela
    barra do Próximo, o meio da parte à vista, com BOTAO_A_VISTA ou mais e longe da bolha do chat; None sem lugar.
    """
    if _tocavel(tela, caixa):
        return _centro(caixa)
    fim = min(caixa[3], _topo_do_proximo(tela))
    if fim - caixa[1] < BOTAO_A_VISTA:
        return None
    ponto = ((caixa[0] + caixa[2]) // 2, (caixa[1] + fim) // 2)
    return ponto if _livre_para_tocar(tela, ponto) else None


# O dedo que começa dentro da caixa da lista, já rolada até o fim, não anda a página (12/12/2026, às 20:04, o curso 7
# pelo explorar): a página parou uns 200 px antes do fim, com o botão do último módulo inteiro embaixo da barra do
# Próximo, e a lista parava como se fosse o fim. Sem nada andar, a página é arrastada uma vez com o dedo logo acima da
# caixa (DEDO_FORA_DA_LISTA), e só a que não anda assim é o fim dela.
DEDO_FORA_DA_LISTA = 20


def _rolar_a_pagina_fora_da_lista(d, tela, janela):
    """
    A página para baixo, sem o embalo, com o dedo fora da caixa da lista (logo acima dela ou, sem lugar ali, logo
    abaixo), longe da barra do Chrome e do Próximo. True se arrastou; False sem lugar fora da caixa.
    """
    topo = (300 if texto_da_barra(tela) is not None else 0) + MARGEM_DA_CAIXA
    baixo = _topo_do_proximo(tela) - MARGEM_DA_CAIXA
    for de in (janela[1] - DEDO_FORA_DA_LISTA, janela[3] + DEDO_FORA_DA_LISTA):
        if topo + ALTURA_MINIMA_DA_CAIXA <= de <= baixo:
            arrastar_sem_embalo(d, 540, de, max(topo, de - PASSO_DA_PAGINA), 0.4)
            return True
    return False


def _na_janela(janela, caixa):
    """A linha está inteira na parte da lista que se vê (janela: a caixa da lista na tela)?"""
    return janela[1] <= caixa[1] and caixa[3] <= janela[3]


def _escondida_por_cima(itens, janela):
    """Alguma linha rolou para fora da caixa da lista, por cima? Só então a caixa volta sem mexer na página."""
    return any(item["caixa"][1] < janela[1] for item in itens)


def _fora_da_caixa(itens, janela):
    """
    As linhas de aula à vista fora da caixa da lista (janela: a parte dela que se vê), pela chave de cada uma (o número
    da aula no site ou, sem ele, o nome, como em _chave_da_aula): POR_CIMA ou POR_BAIXO dela.
    """
    return {(item.get("aula") or item["nome"]): POR_CIMA if item["caixa"][1] < janela[1] else POR_BAIXO
            for item in itens if item["tipo"] == "aula" and not _na_janela(janela, item["caixa"])}


def _subir_na_lista(d, janela, xml=""):
    """A lista um pedaço para cima: o dedo para baixo por dentro da caixa dela, longe do Próximo e da bolha do chat."""
    inicio = janela[1] + 60
    fim = max(inicio + 100, min(inicio + SUBIDA_NA_LISTA, janela[3] - 20, _bolha_do_chat(xml)[1] - 20))
    d.swipe(540, inicio, 540, fim, 0.4)


# A caixa da lista baixa na tela, no fim da página, com o pé embaixo da barra do Próximo (03/12/2026, às 16:52, a aula
# 90 do curso 2 pelo explorar): a volta da caixa traz o botão do módulo da aula (ou a linha dela) para a parte de baixo
# da caixa, sem lugar embaixo para as aulas ou embaixo do Próximo, e a rolagem da página, que começa dentro da caixa,
# rolava a caixa e o levava para fora de novo, sem fim. A linha à vista sobe por dentro da caixa, num arrasto curto sem
# o embalo (o dedo para cima, de dentro dela e acima do Próximo), até perto do alto da caixa. O arrasto é um terço do
# que falta (e nunca menos que o mínimo): a caixa pode andar mais que o arrasto (a da descrição andou 2,7 vezes em
# 29/11/2026), e a linha não pode passar por cima da caixa; a que já está perto do alto não sobe mais.
ALTO_DA_LISTA = 80
ARRASTO_MINIMO_NA_LISTA = 60


def _caixa_rola(itens, janela):
    """A lista rola por dentro da caixa (alguma linha à vista fora dela, por cima ou por baixo)?"""
    return any(not _na_janela(janela, item["caixa"]) for item in itens)


def _levar_ao_alto_da_lista(d, tela, janela, caixa):
    """
    A linha (o botão do módulo ou a aula) à vista na caixa da lista levada para perto do alto dela, por dentro, sem
    mexer na página. True se arrastou; False com a linha já perto do alto ou sem lugar para o dedo.
    """
    falta = caixa[1] - (janela[1] + ALTO_DA_LISTA)
    if falta < ARRASTO_MINIMO_NA_LISTA:
        return False
    de = min(_topo_do_proximo(tela), janela[3]) - 30
    ate = max(janela[1] + 10, de - max(ARRASTO_MINIMO_NA_LISTA, falta // 3))
    if de - ate < ARRASTO_MINIMO_NA_LISTA:
        return False
    arrastar_sem_embalo(d, 540, de, ate, 0.4)
    return True


def _chave_da_aula(aula):
    """A identidade da linha lida, (nome, segundos[, número]): o número da aula no site, ou o nome sem ele."""
    return aula[2] if len(aula) > 2 and aula[2] else aula[0]


def _juntar_as_aulas(lidas, vistas):
    """
    As aulas do módulo vistas nesta tela depois das já lidas, sem repetir o pedaço que as duas leituras mostram,
    reconhecido pelo número da aula no site ou, sem ele, pelo nome: logo depois do toque no módulo, a linha da aula pode
    vir ainda sem a duração, que aparece na leitura seguinte (o curso 1, em 24/11/2026, ficou com 13 aulas repetidas).
    A linha nova vale quando traz a duração: o nome que termina como uma hora ("Mentoria 20:00"), sem a duração, é
    lido como "Mentoria" e 20 min. Sem ela, fica a de antes. Com a caixa da lista voltando atrás de uma aula sem a
    duração, a tela mostra um pedaço já lido (do meio, ou com linhas de antes das lidas): ele só traz a duração que
    faltava.
    """
    chaves, novas = [_chave_da_aula(aula) for aula in lidas], [_chave_da_aula(aula) for aula in vistas]

    def com_a_duracao(velhas, iguais):
        return [vista if vista[1] is not None else velha[:2] + vista[2:] for velha, vista in zip(velhas, iguais)]

    for tamanho in range(min(len(lidas), len(vistas)), 0, -1):
        if chaves[-tamanho:] == novas[:tamanho]:
            comeco = len(lidas) - tamanho
            return lidas[:comeco] + com_a_duracao(lidas[comeco:], vistas[:tamanho]) + vistas[tamanho:]
    for comeco in range(len(lidas) - len(vistas) + 1):
        if chaves[comeco:comeco + len(vistas)] == novas:
            fim = comeco + len(vistas)
            return lidas[:comeco] + com_a_duracao(lidas[comeco:fim], vistas) + lidas[fim:]
    for tamanho in range(min(len(lidas), len(vistas)), 0, -1):
        if novas[-tamanho:] == chaves[:tamanho]:
            antes = len(vistas) - tamanho
            return vistas[:antes] + com_a_duracao(lidas[:tamanho], vistas[antes:]) + lidas[tamanho:]
    return lidas + vistas


def _uma_olhada_na_lista(itens, modulos):
    """
    Uma tela da lista: as aulas do módulo que está sendo lido (o último de `modulos`) e o primeiro módulo novo depois
    dele, com o item logo abaixo deste. As aulas no alto da tela, antes de qualquer botão, são do módulo lido, se o
    botão dele já saiu da tela; as de um módulo já lido ficam de fora.
    """
    lido = modulos[-1] if modulos else None
    nomes = {modulo["nome"] for modulo in modulos}
    botao_do_lido = any(item["tipo"] == "módulo" and lido and item["nome"] == lido["nome"] for item in itens)
    dono, vistas = (lido if lido and not botao_do_lido else None), []
    for numero, item in enumerate(itens):
        if item["tipo"] == "aula":
            if dono is lido and lido is not None:
                vistas.append((item["nome"], item["segundos"], item.get("aula", "")))
            continue
        if lido and item["nome"] == lido["nome"]:
            dono = lido
        elif item["nome"] in nomes:
            dono = None
        else:
            abaixo = itens[numero + 1] if numero + 1 < len(itens) else None
            return vistas, item, abaixo
    return vistas, None, None


def _aula_da_lista(modulo, aula, conferida=True):
    """
    A aula lida (nome, segundos[, número]) como linha da lista: o número da aula no site só quando a linha o traz; a
    aula sem a duração cuja linha não foi lida dentro da caixa, marcada (sem_conferir).
    """
    entrada = {"modulo": modulo, "nome": aula[0], "segundos": aula[1]}
    if len(aula) > 2 and aula[2]:
        entrada["aula"] = aula[2]
    if not conferida:
        entrada["sem_conferir"] = True
    return entrada


def _parado(botao, parado):
    """O botão do módulo está no mesmo lugar da leitura de antes (parado: o nome e o lugar dele)? (ESPERA_DO_TOQUE_PARADO)"""
    return parado == (botao["nome"], tuple(botao["caixa"]))


def ler_a_lista(d, pausa=None, ao_comecar=None):
    """
    A lista das aulas do curso aberto no Chrome, pela aba Módulos: ([{"modulo", "nome", "segundos"}], "") com os
    módulos na ordem e as aulas na ordem de cada um, ou (None, o porquê). Cada módulo fechado é aberto pelo botão dele
    (um toque só: o que não mostra aula nenhuma fica vazio), e a página rola só para baixo, até o fim dela; só a caixa
    da lista volta para cima, por dentro, quando o site a rola sozinho (SUBIDA_NA_LISTA) e atrás da aula por cima dela
    sem a duração (RELEITURAS_DA_DURACAO): a falta da duração só vale lida com a linha dentro da caixa, e a aula sem ela
    cuja linha não passou por dentro vem marcada (sem_conferir). ao_comecar é chamado uma vez, com o começo da lista na
    tela (o explorar guarda essa tela para o Claude). A página que troca de aula no meio (o Próximo com outro nome)
    faz a leitura recomeçar do começo (PAGINA_TROCADA, quando troca sem a lista avançar).
    """
    pausa = pausa or time.sleep
    # pagina: o nome no Próximo da página lida; recomecos: os recomeços sem a lista avançar; lidos: o máximo de módulos
    # lidos antes de um recomeço.
    pagina, recomecos, lidos = None, 0, -1
    modulos, tocados, antes, sem_a_lista, abas_tocadas = [], set(), None, 0, 0
    # esperado: o módulo tocado por último, até o botão dele voltar à leitura da tela.
    esperado, subidas = None, 0
    # relidas: as aulas lidas sem a duração dentro da caixa, que já tiveram as releituras da tela (a aula sem vídeo não
    # tem duração nenhuma); desistidas: as por cima da caixa que as voltas dela não trouxeram para dentro.
    relidas, releituras, desistidas = set(), 0, set()
    # faltavam: as aulas por cima da caixa na última volta dela; sem_avanco: as voltas seguidas sem trazer nenhuma.
    faltavam, sem_avanco = None, 0
    # parado: o botão do módulo (o nome e o lugar) que esperava a leitura seguinte para o toque (ESPERA_DO_TOQUE_PARADO).
    parado = None
    # ultimo_toque: o módulo tocado por último e as leituras da tela desde o toque; levou: quantas vezes cada módulo
    # levou a página à 1ª aula dele (LEITURAS_DEPOIS_DO_TOQUE).
    ultimo_toque, desde_o_toque, levou = None, 0, {}
    # fora_em: a tela em que a página foi arrastada com o dedo fora da caixa da lista (DEDO_FORA_DA_LISTA).
    fora_em = None
    for _ in range(VOLTAS_DA_LISTA):
        tela = _fechar_a_folha_do_chrome(d, pausa)
        seguinte = nome_no_proximo(tela)
        desde_o_toque += 1
        if (pagina and seguinte != pagina and ultimo_toque and desde_o_toque <= LEITURAS_DEPOIS_DO_TOQUE
                and levou.get(ultimo_toque, 0) < VEZES_QUE_O_MODULO_LEVA):
            # O toque no módulo levou a página à 1ª aula dele (ou à última do curso, sem o Próximo): o que foi lido
            # continua valendo, e o módulo é tocado de novo, com a página já nele, e a aba Módulos também, se a lista
            # sumiu.
            levou[ultimo_toque] = levou.get(ultimo_toque, 0) + 1
            tocados.discard(ultimo_toque)
            pagina, ultimo_toque = seguinte, None
            antes, sem_a_lista, abas_tocadas, esperado, subidas, parado = None, 0, 0, None, 0, None
            faltavam, sem_avanco, releituras = None, 0, 0
            pausa(ESPERA_DA_PAGINA_NOVA)
            continue
        if seguinte and pagina and seguinte != pagina:
            # A página trocou de aula: o que foi lido e tocado era da página de antes, e a lista foi redesenhada.
            if len(modulos) > lidos:
                lidos, recomecos = len(modulos), 0
            else:
                recomecos += 1
            if recomecos > RECOMECOS_SEM_AVANCO:
                return None, PAGINA_TROCADA
            pagina = seguinte
            modulos, tocados, antes, sem_a_lista, abas_tocadas = [], set(), None, 0, 0
            esperado, subidas = None, 0
            relidas, releituras, desistidas = set(), 0, set()
            faltavam, sem_avanco, parado, ultimo_toque = None, 0, None, None
            pausa(ESPERA_DA_PAGINA_NOVA)
            continue
        pagina = pagina or seguinte
        achado = itens_da_lista(tela)
        if not achado or not achado[1]:
            if not achado and abas_tocadas < VEZES_DA_ABA and _tocar_na_aba_modulos(d, tela, pausa, abas_tocadas):
                abas_tocadas += 1
                continue
            sem_a_lista += 1
            if sem_a_lista > TELAS_DA_AULA:
                return None, SEM_A_LISTA
            rolar_a_pagina(d)
            pausa(ESPERA_DA_ROLAGEM)
            continue
        caixa, itens = achado
        if (not modulos or esperado) and subidas < SUBIDAS_DA_LISTA and _escondida_por_cima(itens, caixa) and not any(
                item["tipo"] == "módulo" and item["nome"] == esperado for item in itens):
            # O começo da lista, ou o botão do módulo que acabou de abrir, rolou por cima da caixa dela: o site rola a
            # caixa sozinho até a aula aberta na página. As linhas à vista não entram antes de o botão voltar.
            subidas += 1
            _subir_na_lista(d, caixa, tela)
            pausa(ESPERA_DA_ROLAGEM)
            antes = None
            continue
        if esperado and not any(item["tipo"] == "módulo" and item["nome"] == esperado for item in itens):
            return None, MODULO_FORA_DA_TELA
        esperado = None
        topo = next((no["caixa"][1] for no in _nos(tela) if no["classe"] == "WebView"), 0)
        if not modulos and (itens[0]["tipo"] != "módulo" or caixa[1] <= topo):
            # A lista que já começa cortada no alto da página: o começo dela passou, e a página não volta para cima.
            return None, LISTA_SEM_O_COMECO
        if ao_comecar:
            ao_comecar()
            ao_comecar = None
        vistas, novo, abaixo = _uma_olhada_na_lista(itens, modulos)
        if modulos:
            modulos[-1]["aulas"] = _juntar_as_aulas(modulos[-1]["aulas"], vistas)
            juntas = {_chave_da_aula(aula): aula[1] for aula in modulos[-1]["aulas"]}
            fora = _fora_da_caixa(itens, caixa)
            faltam = {_chave_da_aula(aula) for aula in vistas if juntas.get(_chave_da_aula(aula)) is None}
            sem_duracao = faltam - set(fora)
            if sem_duracao - relidas and releituras < RELEITURAS_DA_DURACAO:
                # A linha que acabou de entrar na caixa pode vir ainda sem a duração, que o site põe uns segundos
                # depois (sem ela, a noite não confere se gravou o vídeo inteiro): a mesma tela é lida de novo antes
                # de seguir. A linha fora da caixa vem sem ela de todo jeito, e ler de novo não muda nada.
                pausa(ESPERAS_DA_DURACAO[releituras])
                releituras += 1
                continue
            relidas |= sem_duracao
            por_cima = {chave for chave in faltam if fora.get(chave) == POR_CIMA} - relidas - desistidas
            if por_cima:
                # A linha sem a duração por cima da caixa, sem ter passado por dentro dela (o site rola a caixa
                # sozinho até a aula aberta, e a rolagem por dentro dela anda mais que o dedo): a caixa volta, por
                # dentro, até ela entrar, e a duração é lida.
                sem_avanco = 0 if faltavam is None or faltavam - por_cima else sem_avanco + 1
                if sem_avanco < VOLTAS_SEM_AVANCO:
                    faltavam, releituras, antes = por_cima, 0, None
                    _subir_na_lista(d, caixa, tela)
                    pausa(ESPERA_DA_ROLAGEM)
                    continue
                desistidas |= por_cima
            faltavam, sem_avanco = None, 0
        releituras = 0
        if (novo and novo["caixa"][1] < caixa[1] and novo["nome"] not in tocados
                and not (abaixo and abaixo["tipo"] == "aula") and subidas < SUBIDAS_DA_LISTA):
            # O botão do módulo seguinte passou por cima da caixa da lista: a rolagem por dentro dela anda mais que o
            # dedo, e o que estava meio escondido embaixo da caixa pula por cima dela (o curso 7, em 24/11/2026). A
            # caixa volta um pedaço, por dentro, até ele aparecer inteiro nela.
            subidas += 1
            _subir_na_lista(d, caixa, tela)
            pausa(ESPERA_DA_ROLAGEM)
            antes = None
            continue
        if novo:
            if abaixo and abaixo["tipo"] == "aula":
                # Aberto: as aulas dele estão logo embaixo (a próxima olhada, na mesma tela, as lê).
                modulos.append({"nome": novo["nome"], "aulas": []})
                continue
            espaco = abaixo is not None or novo["caixa"][3] + ESPACO_DA_AULA < _topo_do_proximo(tela)
            if espaco and novo["nome"] in tocados:
                # Tocado e sem aula nenhuma embaixo: um módulo vazio.
                modulos.append({"nome": novo["nome"], "aulas": []})
                continue
            if espaco and _tocavel(tela, novo["caixa"]) and _na_janela(caixa, novo["caixa"]):
                if not _parado(novo, parado):
                    # A tela é lida de novo antes do toque: o site pode estar rolando a caixa da lista.
                    parado = (novo["nome"], tuple(novo["caixa"]))
                    pausa(ESPERA_DO_TOQUE_PARADO)
                    continue
                d.click(*_centro(novo["caixa"]))
                tocados.add(novo["nome"])
                esperado, subidas, parado = novo["nome"], 0, None
                ultimo_toque, desde_o_toque = novo["nome"], 0
                pausa(ESPERA_DO_MODULO)
                continue
        marca = [(item["tipo"], item["nome"], item["caixa"]) for item in itens]
        if marca == antes and fora_em != marca and _rolar_a_pagina_fora_da_lista(d, tela, caixa):
            # Nada andou: a caixa da lista pode ter chegado ao fim dela sem a página (o dedo começou dentro da caixa).
            # A página é arrastada uma vez com o dedo fora da caixa; a tela igual depois disso é o fim.
            fora_em = marca
            pausa(ESPERA_DA_ROLAGEM)
            continue
        if marca == antes:
            # A página não rolou mais: o fim dela.
            if novo and novo["nome"] in tocados:
                # Tocado no fim da página e ainda sem aula embaixo: um módulo vazio.
                modulos.append({"nome": novo["nome"], "aulas": []})
                antes = None
                continue
            ponto = _ponto_do_toque(tela, novo["caixa"]) if novo and _na_janela(caixa, novo["caixa"]) else None
            if ponto:
                # O último módulo, no fim da página, sem lugar embaixo para as aulas (o curso 6, em 24/11/2026): sem
                # aula à vista, ele está fechado (aberto, as aulas dele alongariam a página) e é tocado uma vez,
                # parado (ESPERA_DO_TOQUE_PARADO); com o pé escondido pela barra do Próximo, na parte à vista
                # (BOTAO_A_VISTA).
                if not _parado(novo, parado):
                    parado = (novo["nome"], tuple(novo["caixa"]))
                    pausa(ESPERA_DO_TOQUE_PARADO)
                    continue
                d.click(*ponto)
                tocados.add(novo["nome"])
                esperado, subidas, parado = novo["nome"], 0, None
                ultimo_toque, desde_o_toque = novo["nome"], 0
                pausa(ESPERA_DO_MODULO)
                antes = None
                continue
            if novo:
                return None, MODULO_SEM_TOQUE
            aulas = [_aula_da_lista(modulo["nome"], aula, aula[1] is not None or _chave_da_aula(aula) in relidas)
                     for modulo in modulos for aula in modulo["aulas"]]
            return (aulas, "") if aulas else (None, LISTA_PELA_METADE)
        antes = marca
        rolar_a_pagina(d)
        pausa(ESPERA_DA_ROLAGEM)
    return None, LISTA_PELA_METADE


# A aba Módulos tocada logo que a página chega pode não pegar: o site desenha as abas antes de elas aceitarem o toque.
# Em 10/12/2026, curso 7, a página da aula em que o site parou veio com a aba Comentários (a última escolhida, na
# leitura dos comentários de uma aula), o toque único em Módulos não pegou, e a noite rolava a página, curta, sem a
# lista, até desistir ("a aba Módulos não apareceu na tela"). Sem a lista depois do toque, a aba é tocada de novo, até
# VEZES_DA_ABA, cada vez depois de ESPERA_DA_ABA a mais (o site acabando de chegar).
VEZES_DA_ABA = 3
ESPERA_DA_ABA = 3


def _tocar_na_aba_modulos(d, tela, pausa, vez=0):
    """
    A aba Módulos à vista, com lugar embaixo dela, e a lista nada: outra aba está aberta (o site lembra a última
    escolhida; na noite de 24/11/2026, a de Comentários). A aba Módulos é tocada; a partir da 2ª vez (o toque de antes
    não pegou), depois de ESPERA_DA_ABA. True se tocou.
    """
    aba = next((no for no in _nos(tela) if no["id"].endswith(ID_DAS_ABAS) and no["clicavel"]), None)
    if not aba or not _tocavel(tela, aba["caixa"]) or aba["caixa"][3] + ESPACO_DA_AULA >= _topo_do_proximo(tela):
        return False
    if vez:
        pausa(ESPERA_DA_ABA)
    d.click(*_centro(aba["caixa"]))
    pausa(ESPERA_DO_MODULO)
    return True


MARCAS_DA_AULA = ("gravada_em", "sem_video", "vista_em", MARCA_DA_REGRAVACAO, REPETIDA)


def guardar_a_lista(posicao, lista, agora=None):
    """
    A lista das aulas do curso dessa posição, lida da aba Módulos, no mapa (só no banco do servidor). As marcas de cada
    aula (gravada, guardada sem vídeo, conferida pelo Claude, a regravar depois do curso) passam para a lista nova pelo
    módulo e pelo nome: ler a lista de novo não faz a noite gravar outra vez o que já foi gravado, e a regravação segue
    a aula, mesmo com outro número. Antes, a marca das regravações vai à lista de agora, se ainda não foi
    (marcar_as_regravacoes). A aula lida sem a duração fica com a da leitura anterior da mesma aula, pelo número dela no
    site (sem ele, pelo módulo e pelo nome): a duração só aparece na linha da aula com vídeo, e a leitura que não a viu
    (a linha fora da caixa da lista, ou a duração que demorou a aparecer) não diz que o vídeo saiu. O número de aulas
    que ficaram com a duração de antes, que o log do explorar mostra.
    """
    marcar_as_regravacoes(agora)
    momento = _texto(_agora(agora))

    def mudar(curso):
        antigas, por_numero, de_antes = {}, {}, 0
        for aula in curso.get("lista") or []:
            antigas.setdefault((aula.get("modulo"), aula.get("nome")), []).append(aula)
            if aula.get("aula"):
                por_numero[aula["aula"]] = aula
        nova = []
        for aula in lista:
            entrada = {"modulo": aula["modulo"], "nome": aula["nome"], "segundos": aula["segundos"]}
            if aula.get("aula"):
                entrada["aula"] = aula["aula"]
            iguais = antigas.get((aula["modulo"], aula["nome"]))
            velha = iguais.pop(0) if iguais else None
            if velha:
                entrada.update({chave: velha[chave] for chave in MARCAS_DA_AULA if velha.get(chave)})
            anterior = por_numero.get(aula["aula"]) if aula.get("aula") else velha
            if entrada["segundos"] is None and anterior and anterior.get("segundos"):
                entrada["segundos"] = anterior["segundos"]
                de_antes += 1
            nova.append(entrada)
        curso["lista"] = nova
        curso["lista_em"] = momento
        curso.pop("lista_sem_bater", None)
        return de_antes
    return _mudar_o_curso(posicao, mudar) or 0


def guardar_a_lista_sem_bater(posicao, lista, total, agora=None):
    """
    A lista lida que não bate com o total do site fica à parte no mapa (só no banco), sem valer para a noite: vai ao
    Claude no pacote das aulas, para ele achar a linha que sobra ou falta (a do curso 7, em 24/11/2026, veio com 2
    aulas a mais). A lista que bate, guardada depois, a tira.
    """
    momento = _texto(_agora(agora))

    def mudar(curso):
        curso["lista_sem_bater"] = {"em": momento, "total": total, "lista": lista}
    _mudar_o_curso(posicao, mudar)


def descrever_a_lista(posicao, lista):
    """A lista lida, só em números (o log do explorar é público)."""
    modulos = len({aula["modulo"] for aula in lista})
    com = [aula["segundos"] for aula in lista if aula["segundos"]]
    sem_conferir = sum(1 for aula in lista if aula.get("sem_conferir"))
    return (f"lista do curso {posicao}: {modulos} módulo(s) com aula, {len(lista)} aula(s), {len(com)} com a duração "
            f"({sum(com) // 60} min de vídeo) e {len(lista) - len(com)} sem"
            + (f" ({sem_conferir} sem a linha lida dentro da caixa)" if sem_conferir else ""))


# A aula aberta pelo toque no nome dela na lista (o caminho que a noite vai seguir: pedido do Rafael de 24/11/2026, de
# ver as aulas em ordem, da 1ª à última de cada curso). O curso abre pelo endereço guardado (a aula em que o site
# parou), a página rola para baixo até a linha da aula, o módulo dela é aberto pelo botão, e a linha é tocada; a aula
# aberta é conferida pelo Próximo, que tem de mostrar a aula seguinte da lista (nenhuma, na última do curso).
SEM_A_AULA_NA_LISTA = "a aula não apareceu na lista"
FORA_DA_LISTA = "a aula não está na lista do curso"
OUTRA_AULA = "a página não é a da aula tocada na lista"
OUTRA_PAGINA = "a página não é a da aula da vez"


def lista_do_curso(posicao, mapa=None):
    """A lista das aulas do curso dessa posição, lida da aba Módulos ([] antes do curso:lista:N)."""
    return ((mapa or mapa_das_aulas())["cursos"].get(str(posicao)) or {}).get("lista") or []


def endereco_do_curso(posicao, mapa=None):
    """O endereço guardado do curso (curso:primeira:N), que abre a aula em que o site parou; "" sem ele."""
    aulas = ((mapa or mapa_das_aulas())["cursos"].get(str(posicao)) or {}).get("aulas") or []
    return aulas[0].get("endereco", "") if aulas else ""


def _linha_na_tela(itens, alvo, dentro):
    """
    Uma tela da lista: (a linha da aula alvo, se à vista; o botão do módulo dela, se à vista e fechado; se a tela
    termina dentro do módulo dela). As linhas no alto da tela, antes de qualquer botão, são do módulo em que a tela de
    antes terminou (dentro).
    """
    linha, fechado = None, None
    for numero, item in enumerate(itens):
        if item["tipo"] == "módulo":
            dentro = item["nome"] == alvo["modulo"]
            abaixo = itens[numero + 1] if numero + 1 < len(itens) else None
            if dentro and not (abaixo and abaixo["tipo"] == "aula"):
                fechado = item
        elif linha is None and (dentro or _pelo_numero(item, alvo)) and _a_mesma_aula(item, alvo):
            # Com o número da aula no site, a linha é dela também sem o botão do módulo à vista (o site rola a lista
            # sozinho quando o módulo abre, e o botão sai por cima).
            linha = item
    return linha, fechado, dentro


def _pelo_numero(item, alvo):
    """A linha da tela e a aula da lista trazem o número da aula no site (a identidade dela no curso)?"""
    return bool(item.get("aula") and alvo.get("aula"))


def _onde_esta_a_aula(itens, lista, numero, linha, janela):
    """
    Para que lado da caixa da lista está a aula `numero`: "acima", "abaixo" ou "" (à vista, ou sem como saber). A linha
    lida fora da caixa diz o lado; sem ela, as aulas à vista dizem, pela ordem da lista (pelo número da aula no site);
    sem aula à vista (todos os módulos fechados), os módulos dentro da caixa dizem, pela ordem deles na lista.
    """
    if linha:
        return "acima" if linha["caixa"][1] < janela[1] else "abaixo" if linha["caixa"][3] > janela[3] else ""
    lugares = {aula["aula"]: indice for indice, aula in enumerate(lista, 1) if aula.get("aula")}
    vistas = [lugares[item["aula"]] for item in itens if item["tipo"] == "aula" and item.get("aula") in lugares]
    if vistas and min(vistas) > numero:
        return "acima"
    if vistas and max(vistas) < numero:
        return "abaixo"
    if not vistas:
        # A página da aula em que o site parou com todos os módulos fechados e a caixa rolada até o fim, e o módulo da
        # aula da vez tão acima que nem vem na leitura da tela (o curso 7, em 10/12/2026): a noite rolava a página e
        # desistia. Cada módulo fica no lugar da 1ª aula dele na lista; o nome que se repete na lista não diz o lado.
        trechos = []
        for indice, aula in enumerate(lista, 1):
            if not trechos or trechos[-1][0] != aula.get("modulo"):
                trechos.append((aula.get("modulo"), indice))
        vezes = Counter(nome for nome, _indice in trechos)
        lugar = {nome: indice for nome, indice in trechos if vezes[nome] == 1}
        da_aula = max(indice for _nome, indice in trechos if indice <= numero)
        modulos = [lugar[item["nome"]] for item in itens
                   if item["tipo"] == "módulo" and item["nome"] in lugar and _na_janela(janela, item["caixa"])]
        if modulos and min(modulos) > da_aula:
            return "acima"
        if modulos and max(modulos) < da_aula:
            return "abaixo"
    return ""


def _a_mesma_aula(item, alvo):
    """A linha da tela é a aula da lista? Pelo número da aula no site, quando as duas o têm; senão, pelo nome."""
    if item.get("aula") and alvo.get("aula"):
        return item["aula"] == alvo["aula"]
    return item["nome"] == alvo["nome"]


def abrir_pela_lista(d, posicao, numero, pausa=None, no_curso=False, vigiar=None):
    """
    A aula `numero` da lista do curso aberta pelo toque no nome dela na aba Módulos: (True, "") com a aula conferida
    pelo Próximo, ou (False, o porquê). O curso abre antes pelo endereço guardado (a aula em que o site parou); com
    no_curso=True (a página já é de uma aula do mesmo curso), a lista é procurada antes na página como está e, sem a
    aula nela, pelo endereço. A página só rola para baixo, e o botão do módulo dela é tocado uma vez, se fechado.
    vigiar(), a cada tela da lista, renova o sinal ao robô e diz o porquê de parar ("" para seguir): a lista longa
    leva minutos, e o robô que pede o celular o tem logo.
    """
    pausa = pausa or time.sleep
    vigiar = vigiar or (lambda: "")
    lista = lista_do_curso(posicao)
    if not 1 <= int(numero) <= len(lista):
        return False, FORA_DA_LISTA
    if no_curso and chrome_em_pe(d, pausa) == CHROME_DEITADO:
        return False, CHROME_DEITADO
    ok, porque = False, SEM_A_AULA_NA_LISTA
    pausar_o_que_toca(d, pausa)
    for pelo_endereco in ((False, True) if no_curso else (True,)):
        if pelo_endereco:
            tipo, porque = ir_para_o_endereco(d, endereco_do_curso(posicao), pausa)
            if not tipo:
                return False, f"a aula não abriu ({porque})"
            pausar_o_que_toca(d, pausa)
        ok, porque = _tocar_na_lista(d, lista, int(numero), pausa, vigiar)
        if ok or porque not in (SEM_A_AULA_NA_LISTA, SEM_A_LISTA):
            break
    return ok, porque


def _tocar_na_lista(d, lista, numero, pausa, vigiar):
    """
    A linha da aula `numero` achada na aba Módulos, rolando a página para baixo, e tocada. (ok, porque). O toque no
    botão do módulo dela que leva a página até a 1ª aula do módulo (o site, desde 12/12/2026) faz a aula ser aberta
    daí pelo Próximo (_pela_primeira_do_modulo).
    """
    alvo = lista[numero - 1]
    dentro, tocado, antes, sem_a_lista, abas_tocadas, subidas = False, False, None, 0, 0, 0
    subiu_em, levou_em = None, None
    # pagina: o nome no Próximo da página antes do toque no botão do módulo; fora_em: a tela em que a página foi
    # arrastada com o dedo fora da caixa da lista (DEDO_FORA_DA_LISTA).
    pagina, fora_em = None, None
    for _ in range(VOLTAS_DA_LISTA):
        parar = vigiar()
        if parar:
            return False, parar
        tela = _fechar_a_folha_do_chrome(d, pausa)
        seguinte = nome_no_proximo(tela)
        if tocado and seguinte and pagina and seguinte != pagina:
            # A página trocou de aula depois do toque no módulo: o site a levou à 1ª aula dele.
            pelo_proximo = _pela_primeira_do_modulo(d, lista, numero, pausa)
            if pelo_proximo is not None:
                return pelo_proximo
            pagina = seguinte
        elif not tocado:
            pagina = seguinte or pagina
        achado = itens_da_lista(tela)
        if not achado or not achado[1]:
            if not achado and abas_tocadas < VEZES_DA_ABA and _tocar_na_aba_modulos(d, tela, pausa, abas_tocadas):
                abas_tocadas += 1
                continue
            sem_a_lista += 1
            if sem_a_lista > TELAS_DA_AULA:
                return False, SEM_A_LISTA
            rolar_a_pagina(d)
            pausa(ESPERA_DA_ROLAGEM)
            continue
        janela, itens = achado
        linha, fechado, fim_dentro = _linha_na_tela(itens, alvo, dentro)
        if linha and _tocavel(tela, linha["caixa"]) and _na_janela(janela, linha["caixa"]):
            d.click(*_centro(linha["caixa"]))
            return _conferir_a_aula_tocada(d, lista, numero, pausa)
        marca = [(item["tipo"], item["nome"], item["caixa"]) for item in itens]
        rola = _caixa_rola(itens, janela)
        if (linha and rola and _na_janela(janela, linha["caixa"]) and marca != levou_em
                and subidas < SUBIDAS_DA_LISTA and _levar_ao_alto_da_lista(d, tela, janela, linha["caixa"])):
            # A linha da aula na caixa da lista, mas embaixo do Próximo: sobe por dentro da caixa, sem a página.
            subidas, levou_em, antes = subidas + 1, marca, None
            pausa(ESPERA_DA_ROLAGEM)
            continue
        if not fechado and _onde_esta_a_aula(itens, lista, numero, linha, janela) == "acima":
            # A aula rolou por cima da caixa da lista (o site rola a caixa sozinho até a aula aberta na página): a
            # caixa volta, por dentro, só enquanto há linha escondida por cima dela. Com o botão do módulo dela, fechado,
            # na tela, é ele que diz o caminho (as aulas à vista do módulo aberto embaixo vêm depois dela na lista, e a
            # caixa voltava sem tocar nele até desistir: a noite de 03/12/2026, com a 283 aberta e a 282 no de cima).
            if subidas >= SUBIDAS_DA_LISTA or not _escondida_por_cima(itens, janela):
                return False, SEM_A_AULA_NA_LISTA
            subidas += 1
            _subir_na_lista(d, janela, tela)
            pausa(ESPERA_DA_ROLAGEM)
            antes = None
            continue
        if fechado and not tocado and fechado["caixa"][1] < janela[1] and marca != subiu_em:
            # O botão do módulo da aula, fechado, cortado no alto da caixa da lista ou por cima dela (29/11/2026, curso
            # 1: a página da aula em que o site parou veio com todos os módulos fechados e a caixa rolada até o módulo
            # dela, sem nenhuma aula à vista para dizer o lado): a caixa volta, por dentro, até o botão ficar inteiro,
            # e só enquanto ela anda.
            if subidas >= SUBIDAS_DA_LISTA:
                return False, SEM_A_AULA_NA_LISTA
            subidas, subiu_em, antes = subidas + 1, marca, None
            _subir_na_lista(d, janela, tela)
            pausa(ESPERA_DA_ROLAGEM)
            continue
        if fechado and not tocado:
            espaco = fechado["caixa"][3] + ESPACO_DA_AULA < _topo_do_proximo(tela)
            if espaco and _tocavel(tela, fechado["caixa"]) and _na_janela(janela, fechado["caixa"]):
                d.click(*_centro(fechado["caixa"]))
                tocado = True
                pausa(ESPERA_DO_MODULO)
                continue
            if rola and _na_janela(janela, fechado["caixa"]):
                # O botão na parte de baixo da caixa, sem lugar embaixo (a caixa baixa na tela): sobe por dentro dela;
                # perto do alto e ainda sem lugar, é tocado assim mesmo, e a linha da aula sobe depois, por dentro.
                if (marca != levou_em and subidas < SUBIDAS_DA_LISTA
                        and _levar_ao_alto_da_lista(d, tela, janela, fechado["caixa"])):
                    subidas, levou_em, antes = subidas + 1, marca, None
                    pausa(ESPERA_DA_ROLAGEM)
                    continue
                # A caixa que não sobe mais (rolada até o fim, com o pé dela embaixo do Próximo): o toque vai à parte
                # à vista do botão (BOTAO_A_VISTA).
                ponto = _ponto_do_toque(tela, fechado["caixa"])
                if ponto:
                    d.click(*ponto)
                    tocado, antes = True, None
                    pausa(ESPERA_DO_MODULO)
                    continue
        if marca == antes and fora_em != marca and _rolar_a_pagina_fora_da_lista(d, tela, janela):
            # Nada andou: a caixa da lista pode ter chegado ao fim dela sem a página (DEDO_FORA_DA_LISTA).
            fora_em = marca
            pausa(ESPERA_DA_ROLAGEM)
            continue
        ponto = (_ponto_do_toque(tela, fechado["caixa"])
                 if marca == antes and fechado and not tocado and _na_janela(janela, fechado["caixa"]) else None)
        if ponto:
            # O módulo da aula no fim da página, sem lugar embaixo para as aulas: fechado, é tocado uma vez (com o pé
            # escondido pela barra do Próximo, na parte à vista).
            d.click(*ponto)
            tocado, antes = True, None
            pausa(ESPERA_DO_MODULO)
            continue
        if marca == antes:
            return False, SEM_A_AULA_NA_LISTA
        antes, dentro = marca, fim_dentro
        rolar_a_pagina(d)
        pausa(ESPERA_DA_ROLAGEM)
    return False, SEM_A_AULA_NA_LISTA


# Desde 12/12/2026, o toque no botão de um módulo fechado do curso 7 leva a página também à 1ª aula dele: o Próximo
# passa a mostrar a 2ª aula do módulo, a aba Módulos some e a lista volta ao alto, redesenhada. Nesse dia, a noite
# parou duas vezes com "a aula não apareceu na lista" (as aulas 327 e 339) e a leitura da lista recomeçava sem fim
# (PAGINA_TROCADA). Com a página na 1ª aula do módulo da aula pedida, ela é aberta daí pelo Próximo, aula por aula,
# cada uma conferida pelo nome na lista guardada: no máximo PASSOS_PELO_PROXIMO (o maior módulo do curso 7 tem 54).
PASSOS_PELO_PROXIMO = 60


def _primeira_do_modulo(lista, numero):
    """O número, na lista do curso, da 1ª aula do módulo da aula `numero`."""
    modulo = lista[numero - 1].get("modulo")
    inicio = numero
    while inicio > 1 and lista[inicio - 2].get("modulo") == modulo:
        inicio -= 1
    return inicio


def _pela_primeira_do_modulo(d, lista, numero, pausa):
    """
    A aula `numero` aberta pelo Próximo a partir da 1ª aula do módulo dela, quando a página está nessa 1ª aula (o
    toque no botão do módulo a levou até lá): (ok, porque); None quando a página não está nela.
    """
    primeira = _primeira_do_modulo(lista, numero)
    if numero - primeira > PASSOS_PELO_PROXIMO:
        return None
    tela, _ponto = proximo_na_tela(d, pausa)
    if not _mostra_a_seguinte(tela, _seguinte_na_lista(lista, primeira)):
        return None
    for atual in range(primeira, numero):
        tipo, porque, _nome = passar_para_a_seguinte(d, pausa)
        if not tipo:
            return False, porque or OUTRA_AULA
        tela, _ponto = proximo_na_tela(d, pausa)
        if not _mostra_a_seguinte(tela, _seguinte_na_lista(lista, atual + 1)):
            return False, OUTRA_AULA
    return True, ""


def _seguinte_na_lista(lista, numero):
    """O nome que o Próximo da aula `numero` mostra: o da aula seguinte da lista ("" na última do curso)."""
    return lista[numero]["nome"] if numero < len(lista) else ""


def _conferir_a_aula_tocada(d, lista, numero, pausa):
    """A aula tocada na lista abriu? O Próximo mostra a seguinte da lista (ou nenhuma, na última). (ok, porque)."""
    seguinte = _seguinte_na_lista(lista, numero)
    for _ in range(ESPERA_DA_PAGINA // PASSO_DA_ESPERA):
        pausa(PASSO_DA_ESPERA)
        tela, _ponto = proximo_na_tela(d, pausa)
        if _mostra_a_seguinte(tela, seguinte):
            return True, ""
    return False, OUTRA_AULA


def _mostra_a_seguinte(tela, seguinte):
    """
    O Próximo da tela mostra a aula `seguinte`; na última do curso (""), uma página de aula sem o Próximo (as abas, o
    player ou, com a página rolada, a lista das aulas).
    """
    if nome_no_proximo(tela) != seguinte:
        return False
    lista = itens_da_lista(tela)
    return bool(seguinte) or pagina_da_aula_pronta(tela) or tem_player(tela) or bool(lista and lista[1])


def na_aula(d, posicao, numero, pausa):
    """A página é a da aula `numero` da lista do curso? O Próximo dela mostra a seguinte da lista (ou nenhuma)."""
    lista = lista_do_curso(posicao)
    if not 1 <= int(numero) <= len(lista):
        return False
    tela, _ponto = proximo_na_tela(d, pausa)
    return _mostra_a_seguinte(tela, _seguinte_na_lista(lista, int(numero)))


def _com_o_titulo(xml, nome):
    """A página mostra o nome da aula como texto solto (o título embaixo do player, fora do Próximo)?"""
    return bool(nome) and any(no["texto"] == nome and not no["clicavel"] for no in _nos(xml))


def a_de_antes_na_tela(d, posicao, numero, pausa):
    """
    A página na tela já é a da aula numero - 1, a de antes da da vez? Pelo título dela e pelo Próximo com a da vez: os
    dois nomes, para não passar por ela a aula de mesmo nome de outro módulo (a do fim de cada módulo, que se repete).
    """
    lista = lista_do_curso(posicao)
    if not 2 <= int(numero) <= len(lista):
        return False
    tela, _ponto = proximo_na_tela(d, pausa)
    return (_mostra_a_seguinte(tela, _seguinte_na_lista(lista, int(numero) - 1))
            and _com_o_titulo(tela, lista[int(numero) - 2]["nome"]))


def a_da_vez_na_tela(d, posicao, numero, pausa):
    """
    A página na tela já é a da própria aula da vez (o site passou sozinho para ela no fim da de antes, ou a vez parada
    pelo código novo a deixou aberta)? Pelo título dela e pelo Próximo com a seguinte, como em a_de_antes_na_tela; a
    última do curso, sem a seguinte para conferir, não.
    """
    lista = lista_do_curso(posicao)
    if not 1 <= int(numero) < len(lista):
        return False
    tela, _ponto = proximo_na_tela(d, pausa)
    return (_mostra_a_seguinte(tela, _seguinte_na_lista(lista, int(numero)))
            and _com_o_titulo(tela, lista[int(numero) - 1]["nome"]))


# A aula aberta pela lista fica com a página rolada lá embaixo, na lista, e o player sai da tela e da leitura dela. Ela
# sobe meia tela por vez, com o dedo para baixo, e para assim que o alto da aula aparece: na videoaula (a da lista com a
# duração), o player inteiro, pelo play do meio dele (o vídeo pausado antes), a meia altura do player abaixo do alto da
# página; na aula sem vídeo, o leitor do documento, o carrossel ou o nome dela. O arrasto nunca começa com o alto à
# vista, porque no alto da página o Chrome o toma por "puxar para atualizar" e recarrega a página (o teste de
# 23/11/2026, às 12:00): com o player à vista sem o play (o vídeo tocando), a subida para ali.
# A 1ª aula do curso, tocada na lista da aula em que o site parou (a que o endereço guardado abre), abre do alto da
# página, e o lugar do player ("video-player-container") chega antes do play (os testes de 25/11/2026, à 01:23 e às
# 04:08). O arrasto no alto recarrega o endereço da barra, que volta à aula em que o site parou, e não à tocada: na
# noite de 25/11/2026, cada arrasto no alto, com o player ainda sem o play, voltou a ela, com o player em branco, e a
# subida acabou sem o alto. Com a página vindo (a barra de andamento do Chrome), a subida espera em vez de arrastar, e,
# na videoaula, o lugar do player inteiro na tela já é o alto.
SUBIDA_DA_PAGINA = (540, 900, 540, 1400)
VEZES_DA_SUBIDA = 16
# O player ocupa a largura da tela, em 16:9: o play do meio fica a meia altura dele (1080 * 9 / 16 / 2).
METADE_DO_PLAYER = 300
TOPO_DA_PAGINA = 267
SEM_O_ALTO = "o alto da aula não apareceu"
ID_DO_LUGAR_DO_PLAYER = "video-player-container"
IDS_DO_ANDAMENTO = ("toolbar_progress_bar", "progress_bar_animating_view")


def _topo_da_pagina(tela):
    """Onde a página começa na tela: o alto do WebView (a barra do Chrome some com a página rolada)."""
    return next((no["caixa"][1] for no in _nos(tela) if no["classe"] == "WebView"), TOPO_DA_PAGINA)


def caixa_do_player(tela):
    """A caixa [x1, y1, x2, y2] do lugar do player inteiro na tela, abaixo do alto da página; None sem ele."""
    topo = _topo_da_pagina(tela)
    return next((list(no["caixa"]) for no in _nos(tela)
                 if no["id"] == ID_DO_LUGAR_DO_PLAYER and no["caixa"][1] >= topo and no["caixa"][3] <= BAIXO_DA_TELA
                 and no["caixa"][3] - no["caixa"][1] >= 2 * METADE_DO_PLAYER - 20), None)


def lugar_do_player_na_tela(tela):
    """O lugar do player inteiro na tela, abaixo do alto da página, mesmo antes de o player chegar a ele?"""
    return caixa_do_player(tela) is not None


# O lugar do vídeo da aula na tela, anotado ao lado da gravação quando o vídeo começa a tocar (P331 1): as fotos da tela
# saem recortadas só nele, na escala da gravação (a tela inteira diminuída até LADO_MAIOR).
PLAYER_DA_GRAVACAO = ".player.json"


def anotar_o_player(d, destino, deitada=False, caixa_do_video=None):
    """
    Ao lado da gravação, a caixa do vídeo da aula e a largura da tela; None (sem anotar) sem o player na tela. Com a
    tela deitada em tela cheia (P336 1), o vídeo no meio da tela cheia e a largura da tela deitada, pelo Android.
    caixa_do_video(tela): onde está o vídeo numa página de fora do curso (o player do YouTube, caixa_do_youtube).
    """
    try:
        tela = d.dump_hierarchy()
    except Exception:
        return None
    nos = _nos(tela)
    caixa = caixa_do_video_deitado(tela) if deitada else (caixa_do_video or caixa_do_player)(tela)
    if not caixa:
        return None
    largura = nos[0]["caixa"][2] or caixa[2]
    if deitada:
        tamanho = tamanho_da_tela(d)
        largura = max(tamanho) if tamanho else largura
    with open(destino + PLAYER_DA_GRAVACAO, "w", encoding="utf-8") as saida:
        json.dump({"caixa": caixa, "largura": largura, "deitada": bool(deitada)}, saida)
    return caixa


def video_deitado(arquivo):
    """A gravação foi feita com o vídeo deitado em tela cheia (P336 1), pelo lugar anotado ao lado dela?"""
    try:
        with open(arquivo + PLAYER_DA_GRAVACAO, encoding="utf-8") as entrada:
            return bool(json.load(entrada).get("deitada"))
    except (OSError, ValueError, AttributeError):
        return False


def recorte_do_player(arquivo):
    """O recorte (x, y, largura, altura) do vídeo da aula na gravação, pelo lugar anotado; None sem ele."""
    try:
        with open(arquivo + PLAYER_DA_GRAVACAO, encoding="utf-8") as entrada:
            dados = json.load(entrada)
        escala = videos.tamanho_do_quadro(arquivo)[0] / dados["largura"]
        x1, y1, x2, y2 = dados["caixa"]
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
        return None
    return round(x1 * escala), round(y1 * escala), round((x2 - x1) * escala), round((y2 - y1) * escala)


def apagar_a_gravacao(arquivo):
    """A gravação de uma aula e o que fica ao lado dela (a fila do ajudante e o lugar do player)."""
    for caminho in (arquivo, arquivo + ".json", arquivo + PLAYER_DA_GRAVACAO):
        if caminho and os.path.exists(caminho):
            os.remove(caminho)


def pagina_vindo(tela):
    """A página ainda vem: a barra de andamento do Chrome no alto ou a guia sem nada da página (pagina_em_branco)."""
    return any(no["id"] in IDS_DO_ANDAMENTO for no in _nos(tela)) or pagina_em_branco(tela)


def player_inteiro_na_tela(tela):
    """
    O player inteiro à vista, abaixo do alto da página: pelo play do meio dele (o vídeo pausado) ou pelo lugar dele
    (o "video-player-container", com o vídeo tocando ou ainda vindo). Um pedaço do player no alto da tela não basta.
    """
    play = botao_do_play(tela)
    if play and play[1] - METADE_DO_PLAYER >= _topo_da_pagina(tela):
        return True
    return lugar_do_player_na_tela(tela)


def alto_da_aula(tela, nome="", com_video=True):
    """
    O alto da página da aula está à vista? Com o play do player, só com o player inteiro na tela; sem o play, o player
    (o vídeo tocando: dali a subida não passa), o leitor do documento, o carrossel, na videoaula o lugar do player
    inteiro na tela ou, na aula sem vídeo, o nome dela.
    """
    play = botao_do_play(tela)
    if play:
        return play[1] - METADE_DO_PLAYER >= _topo_da_pagina(tela)
    if tem_player(tela) or botao_de_baixar(tela) or carrossel_na_tela(tela)[0]:
        return True
    if com_video:
        return lugar_do_player_na_tela(tela)
    return bool(nome) and any(" ".join(no["texto"].split()) == nome for no in _nos_da_aula(tela))


def subir_ate_o_alto(d, aula, pausa):
    """
    A página da aula aberta pela lista (aula: a da lista) de volta ao alto (alto_da_aula). True com ele à vista. Com a
    página vindo (pagina_vindo), a subida espera, sem arrasto.
    """
    com_video = bool(aula.get("segundos"))
    for _ in range(VEZES_DA_SUBIDA):
        tela = _fechar_a_folha_do_chrome(d, pausa)
        if alto_da_aula(tela, aula["nome"], com_video):
            return True
        if pagina_vindo(tela):
            pausa(PASSO_DA_ESPERA)
            continue
        d.swipe(*SUBIDA_DA_PAGINA, 0.3)
        pausa(ESPERA_DA_ROLAGEM)
    return alto_da_aula(d.dump_hierarchy(), aula["nome"], com_video)


# A aula sem vídeo aberta pelo Próximo vem com a página descida: o site guarda a rolagem da aula de antes (a página da
# videoaula lida até as abas), e a leitura (_ler_a_aula) só desce. Na aula 118 do curso 2, gravada em 02/12/2026, o
# link do alto da página ficou de fora. O alto da aula sem vídeo é o andamento do curso (TOTAL_DO_CURSO), a primeira
# coisa da página: o nome da aula, que alto_da_aula aceita, fica embaixo da caixa do conteúdo. A página sobe com o dedo
# fora das caixas que rolam por dentro (o dedo que começa dentro de uma rola a caixa, não a página), e o arrasto nunca
# começa com o andamento à vista: no alto, o Chrome recarregaria o endereço da barra.
SUBIDA_DA_AULA_SEM_VIDEO = SUBIDA_DA_PAGINA[3] - SUBIDA_DA_PAGINA[1]
SEM_O_ALTO_DA_PAGINA = "sem o alto da página"


def andamento_na_tela(tela):
    """O andamento do curso, a primeira coisa da página da aula, à vista (inteiro ou cortado no alto da página)?"""
    return total_de_aulas(tela) is not None


def _subir_a_pagina_da_aula(d, xml):
    """
    A página da aula uma subida para baixo (o dedo para baixo), com o dedo começando fora das caixas que rolam por
    dentro dela, longe da barra do Chrome e do Próximo, como rolar_a_pagina_da_aula; sem lugar fora delas, do lugar da
    subida de sempre.
    """
    topo = (300 if texto_da_barra(xml) is not None else 0) + MARGEM_DA_CAIXA
    baixo = _topo_do_proximo(xml) - MARGEM_DA_CAIXA
    partes = [caixa["visivel"] for caixa in caixas_da_aula(xml) if caixa["visivel"]]
    lugares = [SUBIDA_DA_PAGINA[1]] + [parte[3] + MARGEM_DA_CAIXA for parte in partes]
    lugares += [parte[1] - MARGEM_DA_CAIXA for parte in partes]
    for de in lugares:
        ate = de + SUBIDA_DA_AULA_SEM_VIDEO
        if topo <= de and ate <= baixo and not any(parte[1] <= de <= parte[3] for parte in partes):
            d.swipe(SUBIDA_DA_PAGINA[0], de, SUBIDA_DA_PAGINA[2], ate, 0.3)
            return
    d.swipe(*SUBIDA_DA_PAGINA, 0.3)


def subir_ao_andamento(d, pausa):
    """
    A página da aula sem vídeo de volta ao alto, com o andamento do curso à vista, antes da leitura (a regra no alto
    de SUBIDA_DA_AULA_SEM_VIDEO): (True, "") com ele à vista, (False, "") sem ele. Com a página vindo (pagina_vindo),
    a subida espera, sem arrasto. O Próximo que passa a mostrar outra aula (o Chrome recarregou o endereço da barra, que
    volta à aula em que o site parou) é (False, OUTRA_PAGINA): a página na tela já não é a da aula.
    """
    proximo = None
    for _ in range(VEZES_DA_SUBIDA):
        tela = _fechar_a_folha_do_chrome(d, pausa)
        nome = nome_no_proximo(tela)
        if proximo is None and nome:
            proximo = nome
        elif proximo and nome and nome != proximo:
            return False, OUTRA_PAGINA
        if andamento_na_tela(tela):
            return True, ""
        if pagina_vindo(tela):
            pausa(PASSO_DA_ESPERA)
            continue
        _subir_a_pagina_da_aula(d, tela)
        pausa(ESPERA_DA_ROLAGEM)
    tela = d.dump_hierarchy()
    if proximo and nome_no_proximo(tela) not in ("", proximo):
        return False, OUTRA_PAGINA
    return andamento_na_tela(tela), ""


def _tipo_no_alto(d, pausa, com_video=False):
    """
    O tipo da aula aberta pela lista, com a página no alto: (COM_VIDEO, "") com o play à vista ou o vídeo tocando; sem
    player nenhum, nem depois de mais um tempo, (SEM_VIDEO, ""); o player sem o play, (None, o porquê). Na videoaula
    (com_video: a da lista com a duração), o play é esperado por até ESPERA_DO_PLAY s, e ela nunca é tomada por uma
    aula sem vídeo: sem ele, (None, o porquê).
    """
    espera = ESPERA_DO_PLAY if com_video else ESPERA_SEM_O_PLAYER
    tela = d.dump_hierarchy()
    for _ in range(espera // PASSO_DA_ESPERA + 1):
        if botao_do_play(tela) or _tocando_ou_carregando(midia_do_chrome(d)):
            return COM_VIDEO, ""
        pausa(PASSO_DA_ESPERA)
        tela = d.dump_hierarchy()
    if com_video or tem_player(tela):
        return None, f"{SEM_O_PLAYER}; {descrever_a_midia(midia_do_chrome(d))}"
    return SEM_VIDEO, ""


def abrir_a_aula_da_vez(d, posicao, numero, pausa, vigiar=None, ja_aberta=False):
    """
    A aula da vez aberta já com o gravador gravando (o vídeo pode começar a tocar sozinho): da 2ª em diante, pelo
    Próximo da de antes, que tem de estar na tela, conferida pelo nome na lista; a 1ª do curso, sem aula antes dela,
    pelo toque no nome dela na lista, e a página sobe até o alto. A videoaula (a da lista com a duração) que o Próximo
    abre sem o player inteiro na tela também sobe até ele, e nunca é tomada por uma aula sem vídeo. ja_aberta: a da
    vez já estava na tela (_aula_de_antes_na_tela), e só a página sobe até o alto. (tipo, porque), como em
    _tipo_da_pagina; vigiar, como em abrir_pela_lista.
    """
    lista = lista_do_curso(posicao)
    aula = lista[int(numero) - 1]
    if ja_aberta:
        pausar_o_que_toca(d, pausa)
        if not subir_ate_o_alto(d, aula, pausa):
            return None, SEM_O_ALTO
        tipo, porque = _tipo_no_alto(d, pausa, com_video=bool(aula.get("segundos")))
        if tipo and not na_aula(d, posicao, numero, pausa):
            return None, OUTRA_PAGINA
        return tipo, porque
    if int(numero) == 1:
        # A página de antes é uma aula do curso (_aula_de_antes_na_tela): a lista dela, sem o endereço.
        ok, porque = abrir_pela_lista(d, posicao, 1, pausa, no_curso=True, vigiar=vigiar)
        if not ok:
            return None, porque
        # O vídeo que começou sozinho pausa enquanto a página sobe (o play o retoma de onde parou, e o começo dele
        # já ficou na gravação): pausado, o play do meio do player mostra onde fica o alto.
        pausar_o_que_toca(d, pausa)
        if not subir_ate_o_alto(d, aula, pausa):
            return None, SEM_O_ALTO
        return _tipo_no_alto(d, pausa, com_video=bool(aula.get("segundos")))
    tela, _ponto = proximo_na_tela(d, pausa)
    if nome_no_proximo(tela) != aula["nome"]:
        return None, OUTRA_PAGINA
    tipo, porque, _nome = passar_para_a_seguinte(d, pausa)
    if tipo and aula.get("segundos") and (tipo == SEM_VIDEO or not player_inteiro_na_tela(d.dump_hierarchy())):
        # A página nova pode vir rolada para baixo, com a descrição da aula aberta (a que tem um link) e as abas à
        # vista: na noite de 26/11/2026, as aulas 13 e 14 do curso 4 viraram aulas sem vídeo, e a 17 foi gravada com
        # o player fora da tela. Como na 1ª aula do curso, o vídeo que começou sozinho pausa, e a página sobe até o
        # player inteiro. Ou vir no alto com o player ainda preto: o lugar dele na tela, sem o player nem o play (as
        # aulas 246 e 247 do curso 2, em 03/12/2026, guardadas como aulas sem vídeo); o play é esperado, e ela nunca
        # vira aula sem vídeo.
        pausar_o_que_toca(d, pausa)
        if not subir_ate_o_alto(d, aula, pausa):
            return None, SEM_O_ALTO
        tipo, porque = _tipo_no_alto(d, pausa, com_video=True)
    if tipo and not na_aula(d, posicao, numero, pausa):
        return None, OUTRA_PAGINA
    return tipo, porque


def _aberta_no_explorar(d, tipo, porque):
    """O que o explorar diz da aula que tentou abrir: o tipo, o vídeo e o play, só em palavras fixas e números."""
    if not tipo:
        return False, f"a aula não abriu ({porque})"
    play = "o play na tela" if botao_do_play(d.dump_hierarchy()) else "sem o play na tela"
    return True, f"aula aberta, {tipo}: {descrever_a_midia(midia_do_chrome(d))}; {play}"


def _proxima_no_explorar(d, pausa):
    """O passo curso:proximo: a aula seguinte à aberta pelo Próximo, como a noite, sem mudar o mapa."""
    if not botao_do_proximo(d.dump_hierarchy()):
        return False, "a tela não é a de uma aula com o Próximo"
    tipo, porque, _nome = passar_para_a_seguinte(d, pausa)
    return _aberta_no_explorar(d, tipo, porque)


def _guardar_no_explorar(d, pausa):
    """
    O passo curso:guardar: a aula sem vídeo aberta no Chrome guardada como a noite guarda, na pasta das aulas, como a
    aula 0 do curso 0 (o teste de dia vai ao Claude pelo cursos_robo.yml); na videoaula, só a página dela, sem tocar no
    play. O log diz só números.
    """
    tela = d.dump_hierarchy()
    if not pagina_da_aula_pronta(tela):
        return False, "a tela não é a de uma aula do curso"
    if tem_player(tela):
        # A videoaula: só a página dela (o texto, os links e o documento), como a noite guarda depois da gravação.
        pasta, info = guardar_a_aula_sem_video(d, 0, 0, pausa, tipo=PAGINA_DA_VIDEOAULA)
        if not pasta:
            return False, f"a página da videoaula não foi guardada ({info['problema']})"
        return True, f"página da videoaula guardada: {descrever_a_aula_guardada(info)}"
    pasta, info = guardar_a_aula_sem_video(d, 0, 0, pausa)
    if not pasta:
        return False, f"a aula não foi guardada ({info['problema']})"
    return True, f"aula sem vídeo guardada: {descrever_a_aula_guardada(info)}"


GRAVACAO_DO_TESTE = 10 * 60


def _gravar_no_explorar(d, posicao, numero, pausa):
    """
    O passo curso:gravar:N[:K], o teste de dia da gravação da noite: a aula K da lista do curso N (sem o K, a 1ª) aberta
    como a noite abre (_aula_de_antes_na_tela e abrir_a_aula_da_vez: da 2ª em diante, a de antes vem pela lista, muda
    e sem o gravador, e a da vez pelo Próximo dela, com o gravador já gravando; a 1ª, pela lista de uma aula do curso
    aberta antes pelo endereço, muda e sem o gravador, já com o gravador gravando) e gravada até o fim, no máximo
    GRAVACAO_DO_TESTE s, com o começo e o fim conferidos pela duração da lista; guardada como a aula 0 do curso 0, com
    a fala e as folhas de quadros. O som da aula vai só ao servidor, e antes e depois o celular fica mudo; o robô que
    pede o celular para o teste, como para a noite, e a gravação sai sem ser lida. A tela do teste que não gravou vai
    ao Claude pelos casos. De madrugada, quem grava é a noite; com o curso o dia todo, só até as 3h45. O log diz só
    números e palavras fixas.
    """
    momento = _agora()
    if (momento.hour, momento.minute) < FIM_DA_NOITE if curso_o_dia_todo() else _madrugada_agora():
        return False, "de madrugada, quem grava as aulas é a noite"
    lista = lista_do_curso(posicao)
    if not lista:
        return False, f"o curso {posicao} ainda não tem a lista das aulas (curso:lista:{posicao})"
    if not 1 <= numero <= len(lista):
        return False, f"a lista do curso {posicao} tem {len(lista)} aula(s)"
    aberta, porque = _aula_de_antes_na_tela(d, posicao, numero, None, pausa)
    if not aberta:
        guardar_o_caso(d, porque, "teste da gravação", passo="abrir a aula de antes")
        return False, f"a aula de antes da {numero} do curso {posicao} não abriu ({porque})"
    os.makedirs(PASTA_DAS_GRAVACOES, exist_ok=True)
    destino = os.path.join(PASTA_DAS_GRAVACOES, f"{_agora():%Y%m%d-%H%M%S}.mkv")
    ja_aberta = aberta == (posicao, numero)
    aberta, inteira, fim = gravar_a_aula(
        d, getattr(d, "serial", ""), destino,
        lambda celular: abrir_a_aula_da_vez(celular, posicao, numero, pausa, ja_aberta=ja_aberta),
        lambda celular: tocar_pelo_play(celular, pausa), pausa=pausa, madrugada=lambda: True,
        maximo=GRAVACAO_DO_TESTE, duracao=lista[numero - 1].get("segundos"),
        na_aula_certa=lambda celular: na_aula(celular, posicao, numero, pausa),
        reiniciar=lambda celular: voltar_ao_comeco(celular, pausa), **tela_cheia(pausa))
    calar_o_celular(d)
    tocou = aberta and fim not in PARADAS_DA_AULA + (SEM_VIDEO, NAO_TOCOU, OUTRA_PAGINA)
    if not tocou or not os.path.exists(destino) or not os.path.getsize(destino):
        # O robô que pede o celular o tem na hora (a leitura da fala o seguraria), e a aula que não tocou não tem o
        # que ler: a gravação sai sem ser lida, e o teste fica para depois.
        apagar_a_gravacao(destino)
        if fim not in PARADAS_DA_AULA:
            guardar_o_caso(d, fim, "teste da gravação", passo="gravar a aula")
        if fim == SEM_VIDEO:
            return False, f"a aula {numero} do curso {posicao} não tem vídeo"
        return False, f"a gravação parou ({fim}) e saiu sem ser lida"
    _pasta, info = guardar_a_aula(destino, 0, 0, fim)
    return not info.get("problema"), (
        f"aula {numero} do curso {posicao} gravada {'inteira' if inteira else 'pela metade'} ({fim}): "
        f"{info.get('segundos')} s, som {info.get('som')} LUFS, {info.get('palavras')} palavra(s), "
        f"{info.get('fotos')} foto(s) da tela em {info.get('folhas')} folha(s), "
        f"{'recortadas no vídeo da aula' if info.get('recortada') else 'na tela inteira'}, "
        f"{'o vídeo deitado em tela cheia' if info.get('deitada') else 'o vídeo em pé'}, "
        f"{info.get('problema') or 'sem problema'}; "
        f"para ler: cursos_robo.yml exportar")


def _lista_no_explorar(d, posicao, pausa):
    """
    O passo curso:lista:N: o curso N aberto pelo endereço guardado (a aula em que o site parou), o que tocar pausado, e
    a lista das aulas lida da aba Módulos e guardada no mapa, só com ela inteira. O log diz só números. O caso da lista
    que não foi lida leva as últimas ações no celular, com a tela de antes de cada uma (casos_robo.com_historico): o
    toque que abriu uma aula sem querer (12/12/2026) aparece nele.
    """
    import casos_robo
    d = casos_robo.com_historico(d)
    aulas = (mapa_das_aulas()["cursos"].get(str(posicao)) or {}).get("aulas") or []
    if not aulas:
        return False, f"o curso {posicao} ainda não tem a 1ª aula no mapa"
    tipo, porque = ir_para_o_endereco(d, aulas[0]["endereco"], pausa)
    if not tipo:
        # A tela de onde o curso não abriu (a guia em branco de 24/11/2026, por exemplo) vai ao Claude pelos casos.
        guardar_o_caso(d, porque, "curso não abriu", passo="abrir o curso pelo endereço")
        return False, f"a aula não abriu ({porque})"
    pausar_o_que_toca(d, pausa)
    total = total_de_aulas(d.dump_hierarchy())
    lista, porque = ler_a_lista(d, pausa, ao_comecar=lambda: guardar_o_caso(
        d, "o começo da lista", "lista das aulas", passo="ler a lista das aulas"))
    pausar_o_que_toca(d, pausa)
    if not lista:
        # A tela de onde a lista não passou vai ao Claude pelos casos (o print e a forma dela, cifrados).
        guardar_o_caso(d, porque, "lista não lida", passo="ler a lista das aulas")
        return False, f"a lista do curso {posicao} não foi lida ({porque})"
    if total and len(lista) != total:
        # A lista que não bate com o total do site (aula repetida ou que faltou) não vale para a noite: fica à parte,
        # para o Claude conferir, com a contagem dos números de aula diferentes que ela tem.
        guardar_a_lista_sem_bater(posicao, lista, total)
        guardar_o_caso(d, "a lista não bate com o total do site", "lista não bate", passo="ler a lista das aulas")
        numeros = len({aula["aula"] for aula in lista if aula.get("aula")})
        return False, (f"a lista do curso {posicao} tem {len(lista)} aula(s), {numeros} com o número da aula, e o site "
                       f"diz {total}: a lista não foi guardada, só a cópia para o Claude conferir")
    de_antes = guardar_a_lista(posicao, lista)
    return True, (descrever_a_lista(posicao, lista) + (", o mesmo total do site" if total else ", sem o total do site")
                  + (f"; {de_antes} aula(s) com a duração da leitura anterior" if de_antes else ""))


def _tocar_no_explorar(d, posicao, numero, pausa):
    """
    O passo curso:tocar:N:K, o teste de dia da abertura pela lista (com o celular mudo): a aula K da lista do curso N
    tocada pelo nome, o que tocar pausado, e a tela de depois guardada para o Claude pelos casos (o print e a forma
    dela, cifrados), para ele ver onde a página ficou. O log diz só se abriu, o player e o vídeo, em palavras fixas.
    """
    if posicao not in ORDEM_DOS_CURSOS:
        return False, f"o curso vai de 1 a {len(ORDEM_DOS_CURSOS)} (a posição na lista de Turmas)"
    if not lista_do_curso(posicao):
        return False, f"o curso {posicao} ainda não tem a lista das aulas (curso:lista:{posicao})"
    ok, porque = abrir_pela_lista(d, posicao, numero, pausa)
    pausar_o_que_toca(d, pausa)
    guardar_o_caso(d, "aula aberta pela lista" if ok else porque, "aula pela lista", passo="abrir a aula pela lista")
    if not ok:
        return False, f"a aula {numero} do curso {posicao} não abriu pela lista ({porque})"
    player = "o player à vista" if tem_player(d.dump_hierarchy()) else "sem o player à vista"
    return True, (f"aula {numero} do curso {posicao} aberta pela lista: {player}; "
                  f"{descrever_a_midia(midia_do_chrome(d))}")


def _youtube_no_explorar(d, numero, pausa):
    """
    O passo curso:youtube:K, o mapa do vídeo K da lista dos recomendados (P349 1 e P350 1), com o celular mudo: o
    endereço escrito na barra do Chrome, como a vez escreve o da aula, ESPERA_DO_VIDEO s de espera e a tela guardada
    para o Claude pelos casos (o print e a forma dela, cifrados), para ele ver a página do vídeo, o anúncio e o aviso de
    som antes de a vez gravar. Nenhum toque na página. O log diz só se abriu e o estado do vídeo, em palavras fixas e
    números (o endereço fica no banco).
    """
    videos = videos_recomendados()
    if not videos:
        return False, "nenhum vídeo recomendado guardado (cursos_robo.yml, ação youtube)"
    if not 1 <= numero <= len(videos):
        return False, f"o vídeo vai de 1 a {len(videos)} (a ordem da lista)"
    escrito, porque, _tela = escrever_o_endereco(d, videos[numero - 1]["endereco"], pausa)
    if not escrito:
        return False, f"o endereço do vídeo {numero} não foi escrito ({porque})"
    pausa(ESPERA_DO_VIDEO)
    guardar_o_caso(d, "vídeo do YouTube aberto", "vídeo recomendado", passo="abrir o vídeo do YouTube")
    return True, f"vídeo {numero} aberto: {descrever_a_midia(midia_do_chrome(d))}"


def curso_no_explorar(d, argumento, pausa=time.sleep):
    """
    O passo curso do explorar: curso:primeira:N guarda o endereço da aula aberta no Chrome como o do curso na posição N
    da lista de Turmas (o Claude a abre com o mapa do site); curso:abrir:N abre o curso N por ele (a aula em que o site
    parou), e curso:proximo, a seguinte à aberta, pelo Próximo (os dois sem mudar o mapa, com o celular mudo);
    curso:guardar guarda a aula sem vídeo aberta (ou a página da videoaula), como a noite; curso:gravar:N[:K] grava de
    dia a aula K da lista do curso N (sem o K, a 1ª) como a noite grava (o teste); curso:lista:N lê da aba Módulos a
    lista das aulas do curso N, na ordem, e a guarda no mapa (com o celular mudo); curso:tocar:N:K abre a aula K dessa
    lista pelo toque no nome dela, como a noite abre, e guarda a tela para o Claude (casos); curso:youtube:K abre o
    vídeo K dos recomendados pelas aulas e guarda a tela (casos); curso:nova:... faz o preparo e o teste dos cursos da
    plataforma nova (cursos_plataforma_nova.passo_no_explorar); curso sozinho diz o mapa em números. O endereço e
    os nomes ficam no banco, e o log diz só números e palavras fixas. Antes de cada passo, o
    Chrome da frente fica em pé, como na noite (chrome_em_pe), e o que mudou vai no fim do log.
    """
    partes = [parte.strip() for parte in argumento.split(":")] if argumento else []
    if not partes:
        return True, resumo_do_mapa()
    em_pe = chrome_em_pe(d, pausa)
    if em_pe == CHROME_DEITADO:
        return False, CHROME_DEITADO
    ok, texto = _passo_do_curso(d, partes, pausa)
    return ok, (f"{texto} ({em_pe})" if em_pe else texto)


def com_a_ligacao_de_volta(ler, pausa):
    """
    ler() e, quando a ligação com a leitura da tela do celular cai no meio (ligacao_caiu), ler() mais uma vez, do começo, depois de
    ESPERA_DA_RELIGACAO segundos: em 25/12/2026, às 23:45, a queda na 1ª lista encerrou o explorar com outras cinco por ler. Só para o que
    lê ou abre uma página, que pode ser feito de novo.
    """
    try:
        return ler()
    except Exception as e:
        if not ligacao_caiu(e):
            raise
        print(f"a ligação com a leitura da tela caiu ({type(e).__name__}); de novo em {ESPERA_DA_RELIGACAO} s")
        pausa(ESPERA_DA_RELIGACAO)
        return ler()


def _passo_do_curso(d, partes, pausa):
    """O passo curso:... do explorar (curso_no_explorar), já com o Chrome da frente em pé."""
    if partes[0] in ("nova", "guardado"):
        # Os cursos da plataforma nova (P403 1) e os produtos dos outros dois cursos guardados: o preparo e o teste.
        import cursos_guardados
        import cursos_plataforma_nova
        modulo = cursos_plataforma_nova if partes[0] == "nova" else cursos_guardados
        if "gravar" in partes:
            return modulo.passo_no_explorar(d, partes[1:], pausa)
        return com_a_ligacao_de_volta(lambda: modulo.passo_no_explorar(d, partes[1:], pausa), pausa)
    if partes == ["proximo"]:
        return _proxima_no_explorar(d, pausa)
    if partes == ["guardar"]:
        return _guardar_no_explorar(d, pausa)
    if partes[0] == "tocar" and len(partes) == 3 and partes[1].isdigit() and partes[2].isdigit():
        return _tocar_no_explorar(d, int(partes[1]), int(partes[2]), pausa)
    if partes[0] == "youtube" and len(partes) == 2 and partes[1].isdigit():
        return _youtube_no_explorar(d, int(partes[1]), pausa)
    if partes[0] == "gravar" and len(partes) == 3 and partes[1].isdigit() and partes[2].isdigit():
        if int(partes[1]) not in ORDEM_DOS_CURSOS:
            return False, f"o curso vai de 1 a {len(ORDEM_DOS_CURSOS)} (a posição na lista de Turmas)"
        return _gravar_no_explorar(d, int(partes[1]), int(partes[2]), pausa)
    if partes[0] not in ("primeira", "abrir", "gravar", "lista") or len(partes) != 2 or not partes[1].isdigit():
        return False, ("curso:primeira:N guarda a aula aberta como a 1ª do curso N; curso:abrir:N abre a 1ª do curso "
                       "N; curso:proximo abre a seguinte; curso:guardar guarda a aula sem vídeo aberta (ou a página "
                       "da videoaula); curso:gravar:N[:K] grava a aula K (sem o K, a 1ª) do curso N como a noite; "
                       "curso:lista:N lê a lista das aulas do curso N; curso:tocar:N:K abre a aula K da lista pelo "
                       "nome; curso:youtube:K abre o vídeo K dos recomendados; curso:nova:... os cursos da plataforma "
                       "nova; curso diz o mapa")
    posicao = int(partes[1])
    if posicao not in ORDEM_DOS_CURSOS:
        return False, f"o curso vai de 1 a {len(ORDEM_DOS_CURSOS)} (a posição na lista de Turmas)"
    if partes[0] == "gravar":
        return _gravar_no_explorar(d, posicao, 1, pausa)
    if partes[0] == "lista":
        return _lista_no_explorar(d, posicao, pausa)
    if partes[0] == "abrir":
        aulas = (mapa_das_aulas()["cursos"].get(str(posicao)) or {}).get("aulas") or []
        if not aulas:
            return False, f"o curso {posicao} ainda não tem a 1ª aula no mapa"
        tipo, porque = ir_para_o_endereco(d, aulas[0]["endereco"], pausa)
        return _aberta_no_explorar(d, tipo, porque)
    endereco = endereco_da_aula(d.dump_hierarchy())
    if not endereco:
        return False, "a tela não é a de uma aula do curso"
    if not guardar_a_primeira_aula(posicao, endereco):
        return False, "o endereço da tela não é o de uma aula do curso"
    return True, f"endereço do curso {posicao} guardado"


def toca_aula(nome, argumento):
    """
    O passo do explorar pode fazer o vídeo de uma aula tocar (abrir uma aula, tocar o vídeo do Chrome ou abrir os
    links da página, no guardar)? Com ele, também de dia, o celular fica mudo: ele fica no quarto do Rafael (pedido
    dele, 22/11/2026).
    """
    acao = (argumento or "").split(":")[0].strip().lower()
    return ((nome == "curso" and acao in ("abrir", "proximo", "gravar", "lista", "tocar", "guardar", "youtube", "nova", "guardado"))
            or (nome == "midia" and acao == "tocar"))


def tocar_pelo_play(d, pausa=None):
    """
    A aula tocando, conferida pela sessão de mídia do Chrome: a que começou sozinha com a página segue sem toque (a
    que está carregando, também); a outra, pelo play do player, tocado uma vez só. True com a aula tocando.
    """
    pausa = pausa or time.sleep
    tocado = False
    for _ in range(ESPERA_DO_PLAY // PASSO_DA_ESPERA):
        midia = midia_do_chrome(d)
        if midia and midia["estado"] == "tocando":
            return True
        if not tocado and not _tocando_ou_carregando(midia):
            ponto = botao_do_play(d.dump_hierarchy())
            if not ponto:
                return False
            d.click(*ponto)
            tocado = True
        pausa(PASSO_DA_ESPERA)
    return False


# Depois do Reiniciar, o vídeo pausado está no começo: a sessão de mídia diz até este segundo.
COMECO_DO_REINICIAR = 2


def voltar_ao_comeco(d, pausa=None):
    """
    O vídeo da aula que o site abriu adiantado (ele guarda onde a aula parou: a das 3h45, a que o robô interrompeu, a
    que o Rafael viu à mão) volta ao começo: pausado, pelo Reiniciar da barra do player (o teste de 24/11/2026 o levou
    dos 12 s aos 0 s). True com a sessão de mídia do Chrome no começo e o vídeo parado.
    """
    pausa = pausa or time.sleep
    if not pausar_o_que_toca(d, pausa):
        return False
    xml = d.dump_hierarchy()
    ponto = botao_do_reiniciar(xml)
    if not ponto or not _livre_para_tocar(xml, ponto):
        return False
    d.click(*ponto)
    pausa(PASSO_DA_ESPERA)
    midia = midia_do_chrome(d)
    return bool(midia) and midia["estado"] != "tocando" and midia["posicao"] <= COMECO_DO_REINICIAR


# --- O vídeo da aula deitado, em tela cheia (P336 1, 28/11/2026) ---
# Em pé, o vídeo da aula ocupa só a largura da tela (cerca de 820 x 460 na gravação), e a letra pequena do que ele
# mostra (os slides, a tela do computador da aula) sai difícil de ler nas fotos. Só enquanto o vídeo toca, ele fica em
# tela cheia, pelo botão do player (mapeado em 28/11/2026: "Colocar em tela cheia" e, nela, "Sair da tela cheia"), e a
# tela deitada pelo comando do Android, porque o Chrome não deita sozinho (na tela cheia em pé, o vídeo continua da
# largura da tela): o vídeo ocupa a altura toda da gravação (cerca de 1460 x 820). A lista das aulas, a página, os
# links e a Shopee seguem em pé (P301 2), e a tela volta em pé antes de tudo, no fim do vídeo. A tela gira com o vídeo
# pausado e o celular mudo, e a gravação começa de novo, do começo do vídeo, já deitada: cada gravação tem um tamanho
# só. Sem a tela cheia deitada, a aula grava em pé, como antes, e o registro diz por quê. Na tela cheia, a tecla voltar
# do Android só sai dela; fora dela, sairia da página da aula: ela vai só com o botão de sair da tela cheia à vista.
VIDEO_DEITADO = True
ROTULO_DA_TELA_CHEIA = "Colocar em tela cheia"
ROTULO_DE_SAIR_DA_TELA_CHEIA = "Sair da tela cheia"
DEITAR_A_TELA = ["cmd", "window", "user-rotation", "lock", "1"]
ESPERA_DA_TELA_CHEIA = 2
VEZES_DA_TELA_CHEIA = 5
VIDEO_DA_AULA_EM_16_9 = 16 / 9
DEITADA = "vídeo deitado em tela cheia"
EM_PE_SEM_A_TELA_CHEIA = "vídeo em pé, sem a tela cheia"
TELA_CHEIA_SEM_SAIR = "a tela cheia não saiu"
SEM_O_BOTAO_DA_TELA_CHEIA = "sem o botão da tela cheia à vista"
BOTAO_FORA_DO_LUGAR = "o botão da tela cheia fora do lugar livre"
# O que deitar devolve sem ter tocado em nada: a gravação de antes segue, sem começar de novo.
SEM_MEXER_NA_TELA = (SEM_O_BOTAO_DA_TELA_CHEIA, BOTAO_FORA_DO_LUGAR)
# A aula da vez é uma videoaula: na subida até o player, o alto dela é o player inteiro na tela (alto_da_aula).
AULA_COM_VIDEO = {"nome": "", "segundos": 1}


def botao_da_tela_cheia(xml, sair=False):
    """O centro do botão do player que põe o vídeo em tela cheia (com sair, o que sai dela); None sem ele à vista."""
    rotulo = ROTULO_DE_SAIR_DA_TELA_CHEIA if sair else ROTULO_DA_TELA_CHEIA
    botoes = [no for no in _nos(xml) if no["clicavel"] and rotulo in (no["texto"], no["descricao"])]
    return _centro(botoes[0]["caixa"]) if botoes else None


def em_tela_cheia(xml):
    """O player em tela cheia: o botão de sair dela à vista (a barra do player aparece com o vídeo pausado)."""
    return botao_da_tela_cheia(xml, sair=True) is not None


def entrar_na_tela_cheia(d, pausa=None):
    """
    Com o vídeo da aula pausado na página em pé: o botão de tela cheia do player tocado e a tela deitada pelo comando
    do Android. "" com os dois conferidos (a tela deitada e o botão de sair da tela cheia à vista), ou o motivo fixo de
    não ter dado: SEM_MEXER_NA_TELA quando nada foi tocado; com os outros, quem chama põe a tela de volta em pé
    (sair_da_tela_cheia).
    """
    pausa = pausa or time.sleep
    xml = d.dump_hierarchy()
    if not player_inteiro_na_tela(xml):
        # A página pode descer sozinha depois do play: na noite de 28/11/2026, a da aula 5 do curso 4 desceu até os
        # comentários um segundo depois dele, e o player ficou fora da tela a aula toda. Com o vídeo pausado, ela sobe
        # até o player inteiro antes do botão.
        subir_ate_o_alto(d, AULA_COM_VIDEO, pausa)
        xml = d.dump_hierarchy()
    ponto = botao_da_tela_cheia(xml)
    if not ponto:
        return SEM_O_BOTAO_DA_TELA_CHEIA
    if not _livre_para_tocar(xml, ponto):
        return BOTAO_FORA_DO_LUGAR
    d.click(*ponto)
    pausa(ESPERA_DA_TELA_CHEIA)
    _saida(d, DEITAR_A_TELA)
    for _ in range(VEZES_DA_TELA_CHEIA):
        pausa(ESPERA_DA_TELA_CHEIA)
        if rotacao_da_tela(d) in TELA_DEITADA and em_tela_cheia(d.dump_hierarchy()):
            return ""
    return "a tela não deitou" if rotacao_da_tela(d) not in TELA_DEITADA else "o player não ficou em tela cheia"


def sair_da_tela_cheia(d, pausa=None):
    """
    O vídeo pausado, fora da tela cheia, e a tela de volta em pé (P301 2): o botão de sair da tela cheia tocado e, se
    ele continuar à vista, a tecla voltar uma vez (na tela cheia, ela só sai dela); depois, a rotação travada em pé e as
    configurações de sempre (celular_robo.deixar_a_tela_em_pe). True com a tela em pé e sem o botão de sair à vista; o
    que não voltou vai ao registro.
    """
    import celular_robo   # aqui dentro: o celular_robo traz o adb, que o explorar já carrega
    pausa = pausa or time.sleep
    pausar_o_que_toca(d, pausa)
    ponto = botao_da_tela_cheia(d.dump_hierarchy(), sair=True)
    if ponto:
        d.click(*ponto)
        pausa(ESPERA_DA_TELA_CHEIA)
        if em_tela_cheia(d.dump_hierarchy()):
            d.press("back")
            pausa(ESPERA_DA_TELA_CHEIA)
    _saida(d, TRAVAR_EM_PE)
    celular_robo.deixar_a_tela_em_pe(d)
    pausa(ESPERA_DA_TELA_EM_PE)
    deitada, cheia = rotacao_da_tela(d) in TELA_DEITADA, em_tela_cheia(d.dump_hierarchy())
    if deitada or cheia:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, TELA_CHEIA_SEM_SAIR,
                                     "a tela continuou deitada" if deitada else "o player continuou em tela cheia",
                                     ok=False)
    return not (deitada or cheia)


def tela_cheia(pausa):
    """O deitar e o endireitar da gravação da aula (P336 1), como a noite e o teste de dia gravam; {} sem a chave."""
    if not VIDEO_DEITADO:
        return {}
    return {"deitar": lambda celular: entrar_na_tela_cheia(celular, pausa),
            "endireitar": lambda celular: sair_da_tela_cheia(celular, pausa)}


def tamanho_da_tela(d):
    """(largura, altura) da tela em pé, pelo Android (a mudada na tela do celular, quando há); None sem a leitura."""
    texto = _saida(d, ["wm", "size"])
    achados = re.findall(r"(Physical|Override) size: (\d+)x(\d+)", texto)
    if not achados:
        return None
    por_tipo = {tipo: (int(largura), int(altura)) for tipo, largura, altura in achados}
    return por_tipo.get("Override") or por_tipo["Physical"]


def caixa_do_video_deitado(tela):
    """
    Na tela cheia deitada, a caixa [x1, y1, x2, y2] do vídeo da aula: o vídeo em 16:9 no meio da página da tela cheia
    (o player o deixa inteiro e no meio, com faixas pretas dos lados). None sem a página na tela.
    """
    conteudo = next((no["caixa"] for no in _nos(tela) if no["id"] == "content"), None)
    if not conteudo:
        return None
    x1, y1, x2, y2 = conteudo
    largura = min(x2 - x1, round((y2 - y1) * VIDEO_DA_AULA_EM_16_9))
    esquerda = x1 + (x2 - x1 - largura) // 2
    return [esquerda, y1, esquerda + largura, y2]


# --- O que a aula tem além do vídeo (pedidos do Rafael de 23/11/2026, às 08:44 e às 09:12) ---
# O Claude faz o papel de aluno do curso inteiro: além da videoaula, o texto da aula e os documentos, baixados pelo
# botão do próprio site (nunca por fora do player, P288 3). O Chrome guarda o baixado na pasta Download do celular; a
# marca, um arquivo vazio criado antes do toque, diz qual é o novo, e ele vem ao servidor quando para de crescer e sai
# do celular (a memória dele não enche). Tudo vai só à pasta da aula, cifrado ao Claude pelo cursos_robo.yml, nunca ao
# log nem ao repositório: o log diz só quantos. O documento maior que MAIOR_DOCUMENTO fica só anotado (o servidor não
# pode lotar: P290 1). A pasta sem folhas que passa do pacote vai sozinha nele (partes_do_pacote), e o arquivo cifrado
# cresce um terço: com 60 MB, ele fica abaixo dos 100 MB que o GitHub aceita (o e-book de 31 MB da aula 186 do curso 2
# ficou de fora com o limite de antes, 04/12/2026).
PASTA_DOS_BAIXADOS = "/sdcard/Download"
MARCA_DO_CURSO = PASTA_DOS_BAIXADOS + "/.curso_antes_do_baixar"
ESPERA_DO_DOCUMENTO = 90
MAIOR_DOCUMENTO = 60 * 1024 * 1024
GRANDE_DEMAIS = "o documento é grande demais para o pacote"


def textos_da_pagina(xml):
    """
    Os textos da página aberta no Chrome, na ordem da página (a do leitor de tela), sem a barra e os botões do
    próprio Chrome: o título da aula, a descrição, os nomes dos módulos... [] sem a página na tela.
    """
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return []
    pagina = next((no for no in raiz.iter("node") if no.get("class") == "android.webkit.WebView"), None)
    if pagina is None:
        return []
    textos = []
    for no in pagina.iter("node"):
        for chave in ("text", "content-desc"):
            valor = " ".join((no.get(chave) or "").split())
            if valor and (not textos or textos[-1] != valor):
                textos.append(valor)
    return textos


def marcar_antes_de_baixar(d):
    """A marca no celular logo antes do toque no botão de baixar do site; a hora do baixado tem de passar a dela."""
    _saida(d, ["touch", MARCA_DO_CURSO])


def _arquivos_depois_da_marca(d):
    """
    Os arquivos da pasta Download mais novos que a marca, inteiros ou ainda sendo gravados: [(hora, bytes, caminho)].
    A própria marca fica de fora: no celular, o find a dá como mais nova que ela mesma (o arquivo oculto, vazio e sem
    extensão das aulas 44, 51 e 55 do curso 2, em 18/12/2026), e a página do link que ainda carregava, sem o WebView,
    virava um download de 0 KB.
    """
    comando = ["find", PASTA_DOS_BAIXADOS, "-maxdepth", "1", "-type", "f", "-newer", MARCA_DO_CURSO,
               "-exec", "stat", "-c", "%Y %s %n", "{}", "+"]
    achados = []
    for linha in _saida(d, comando).splitlines():
        partes = linha.strip().split(" ", 2)
        if (len(partes) == 3 and partes[0].isdigit() and partes[1].isdigit()
                and os.path.basename(partes[2]) != os.path.basename(MARCA_DO_CURSO)):
            achados.append((int(partes[0]), int(partes[1]), partes[2]))
    return achados


def baixados_depois_da_marca(d):
    """
    Os arquivos que o Chrome baixou depois da marca, já inteiros: [(caminho no celular, bytes)], o mais novo primeiro.
    O que começa com ponto (o ".pending-…" do Android) e o ".crdownload" ainda estão sendo gravados.
    """
    achados = [(hora, tamanho, caminho) for hora, tamanho, caminho in _arquivos_depois_da_marca(d)
               if not os.path.basename(caminho).startswith(".") and not caminho.endswith(".crdownload")]
    return [(caminho, tamanho) for _, tamanho, caminho in sorted(achados, reverse=True)]


def baixando_depois_da_marca(d):
    """Algum arquivo chegou, ou está chegando, à pasta Download depois da marca: um download começou?"""
    return bool(_arquivos_depois_da_marca(d))


# O link que o robô tomou por um download sem que nada chegasse (o arquivo de 0 KB, com a página não lida: a aula 14
# do curso 3 e as aulas 13, 14 e 19 do curso 4, gravadas em 16/12/2026) guarda a forma do que estava na pasta Download
# e o que estava na frente, para a causa aparecer na próxima vez: só números e formas, nunca o nome do arquivo, que é
# do site e fica no celular.
ARQUIVOS_ANOTADOS = 5


def formas_dos_arquivos(achados):
    """
    A forma de cada (hora, bytes, caminho) de _arquivos_depois_da_marca, até ARQUIVOS_ANOTADOS:
    [{"bytes", "oculto", "parcial", "extensao"}]. oculto: o nome começa com ponto (o ".pending-…" do Android); parcial:
    o ".crdownload" do Chrome; extensao: a do arquivo (sem o ".crdownload"), só com letras e números, até 5, ou "".
    """
    formas = []
    for _hora, tamanho, caminho in achados[:ARQUIVOS_ANOTADOS]:
        nome = os.path.basename(caminho)
        parcial = nome.endswith(".crdownload")
        extensao = os.path.splitext(nome[:-len(".crdownload")] if parcial else nome)[1].lower()
        formas.append({"bytes": tamanho, "oculto": nome.startswith("."), "parcial": parcial,
                       "extensao": extensao if re.fullmatch(r"\.[a-z0-9]{1,5}", extensao) else ""})
    return formas


def formas_em_palavras(formas):
    """As formas de formas_dos_arquivos numa frase, para o texto.txt da aula: quantos, ocultos, parciais e vazios."""
    vazios = sum(1 for forma in formas if not forma.get("bytes"))
    ocultos = sum(1 for forma in formas if forma.get("oculto"))
    parciais = sum(1 for forma in formas if forma.get("parcial"))
    return (f"na pasta Download, {len(formas)} arquivo(s): {ocultos} oculto(s), {parciais} parcial(is), "
            f"{vazios} vazio(s)")


def nome_do_documento(caminho, numero):
    """O nome do documento na pasta da aula: documento_N com a extensão do baixado (o nome dele fica só no celular)."""
    extensao = os.path.splitext(caminho)[1].lower()
    if not re.fullmatch(r"\.[a-z0-9]{1,5}", extensao):
        extensao = ""
    return f"documento_{numero}{extensao}"


def trazer_o_baixado(d, pasta, numero=1, pausa=None, espera=ESPERA_DO_DOCUMENTO, antes_de_apagar=None):
    """
    O documento que o Chrome baixou depois da marca, trazido à pasta da aula quando para de crescer (duas leituras
    iguais seguidas) e tirado do celular. (nome na pasta, bytes, "") ou (None, bytes, o porquê em palavras fixas).
    antes_de_apagar: o que fazer com o arquivo ainda no celular, depois de trazido (a guia do documento que o Chrome
    abre, fechada antes de o arquivo sair: P346 2).
    """
    pausa = pausa or time.sleep
    anterior = None
    for _ in range(max(1, espera // PASSO_DA_ESPERA)):
        pausa(PASSO_DA_ESPERA)
        novos = baixados_depois_da_marca(d)
        atual = novos[0] if novos else None
        if atual and atual[1] > 0 and atual == anterior:
            break
        anterior = atual
    else:
        return None, 0, "o documento não apareceu no celular"
    remoto, tamanho = atual
    try:
        if tamanho > MAIOR_DOCUMENTO:
            return None, tamanho, GRANDE_DEMAIS
        os.makedirs(pasta, exist_ok=True)
        nome = nome_do_documento(remoto, numero)
        try:
            d.pull(remoto, os.path.join(pasta, nome))
        except Exception as e:
            return None, tamanho, f"o documento não veio do celular ({type(e).__name__})"
        if not os.path.exists(os.path.join(pasta, nome)) or not os.path.getsize(os.path.join(pasta, nome)):
            return None, tamanho, "o documento não veio do celular"
        return nome, tamanho, ""
    finally:
        try:
            if antes_de_apagar:
                antes_de_apagar()
        finally:
            _saida(d, ["rm", "-f", remoto, MARCA_DO_CURSO])
            _saida(d, ["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d",
                       "file://" + remoto])


# A aula sem vídeo guardada como as gravadas, na pasta das aulas (o Claude no papel de aluno: pedidos do Rafael de
# 23/11/2026, às 08:44 e às 09:12): as telas da página, do alto até as abas (tela_NN.jpg, para as imagens e a forma), o
# texto da aula até as abas (texto.txt, com o "Ver mais" aberto) e o documento pelo Baixar do leitor de PDF da própria
# página (documento_1.ext). Os links da aula são abertos e guardados (abrir_o_link), sem nada tocado nem escrito nas
# páginas deles. Nenhum toque cai no Próximo, na bolha do chat (BOLHA_DO_CHAT) ou na barra do Chrome
# (_livre_para_tocar), e o Próximo só é tocado sem um aviso do Chrome em cima dele (o do download, AVISOS_DO_CHROME).
ROTULO_DO_BAIXAR = "Baixar"
ROTULO_DO_VER_MAIS = "Ver mais"
TELAS_DA_AULA = 12
# As voltas da leitura da aula: cada tela nova, cada rolagem da caixa até um link ou pelo texto dela (caixa_por_ler)
# e cada rolagem da página.
VOLTAS_DA_LEITURA = 60
VEZES_DO_VER_MAIS = 3
LADO_DA_TELA = 1280
QUALIDADE_DA_TELA = 80
ESPERA_DA_ROLAGEM = 1.5
BAIXO_DA_TELA = 2394
BOLHA_DO_CHAT = (884, 1999, 1039, 2157)
# A barra de baixo do Chrome 158 (o início, a nova guia, as guias e o menu), que já aparecia nas gravações de 04/12/2026
# e foi desligada pelo explorar em 10/12/2026, em Configurações → Aparência → Barra de ferramentas: à vista, a página
# termina acima dela, e a bolha do chat e o Próximo do site sobem junto. Se ela voltar (uma atualização do Chrome),
# nenhum toque nem arrasto cai nela.
ID_DA_BARRA_DE_BAIXO = "bottom_app_bar_container"
AVISOS_DO_CHROME = ("message", "snackbar", "infobar")
ESPERA_DO_AVISO = 15


def _nos_da_aula(xml):
    """Os nós da página da aula no Chrome, do alto até as abas (Módulos, Comentários...), sem o resto do site."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return []
    pagina = next((no for no in raiz.iter("node") if no.get("class") == "android.webkit.WebView"), None)
    if pagina is None:
        return []
    nos = _nos(ET.tostring(pagina, encoding="unicode"))
    fim = next((numero for numero, no in enumerate(nos) if no["id"].endswith(ID_DAS_ABAS)), len(nos))
    return nos[:fim]


BOTOES_DA_PAGINA = ("Button", "ToggleButton", "Image")


def textos_da_aula(xml):
    """
    Os textos da aula, na ordem da página, do alto até as abas (sem os módulos, os comentários e o Próximo) e sem os
    nomes dos botões (o zoom, o Baixar e o Imprimir do leitor de PDF, o "Ver mais").
    """
    textos = []
    for no in _nos_da_aula(xml):
        if no["classe"] in BOTOES_DA_PAGINA:
            continue
        for valor in (no["texto"], no["descricao"]):
            valor = " ".join(valor.split())
            # O andamento do curso ("33% concluído · 120/362 aulas") é do site, não da aula.
            if valor and not TOTAL_DO_CURSO.search(valor) and (not textos or textos[-1] != valor):
                textos.append(valor)
    return textos


def _e_link(no):
    return no["clicavel"] and no["classe"] == "View" and bool(no["descricao"]) and not no["id"]


def links_da_aula(xml):
    """
    Os links da aula (o texto de cada um), como a página os mostra (o endereço fica no site), também os escondidos
    embaixo da caixa que rola por dentro: a lista do texto da aula.
    """
    return [no["descricao"] for no in _nos_da_aula(xml) if _e_link(no)]


LINHA_DO_LINK = 59                  # px de uma linha do texto da aula no Motorola
FOLGA_NA_LINHA = 12                 # px da ponta da linha: menos que a letra mais estreita


def pontos_do_link(caixa):
    """
    Onde o dedo segura o link, do melhor para o outro: o meio dele ou, no que quebra em duas linhas ou mais, o começo da última linha e o
    fim da primeira. A caixa desse cobre as linhas inteiras, e o meio dela cai no texto do lado: em 27/12/2026, no "(CLIQUE / AQUI)" do
    fim da frase, o dedo selecionava uma palavra da frase, e o link ficava sem o endereço.
    """
    x1, y1, x2, y2 = caixa
    linhas = round((y2 - y1) / LINHA_DO_LINK)
    if linhas < 2:
        return [_centro(caixa)]
    meia = (y2 - y1) // (2 * linhas)
    return [(min(x1 + FOLGA_NA_LINHA, x2), y2 - meia), (max(x2 - FOLGA_NA_LINHA, x1), y1 + meia)]


# O nome que não diz qual é o link: o mesmo "clique aqui" leva a outro endereço na linha de baixo, ou na tela seguinte.
NOME_DE_QUALQUER_LINK = re.compile(r"\W*(?:(?:clique|clica|toque|acesse|entre|veja|baixe)\W*)?"
                                   r"(?:(?:aqui|agora|neste|nesse|link|o|no)\W*)*", re.I)


def links_na_tela(xml):
    """
    Os links da aula à vista, [(texto, o ponto onde o dedo o segura)], na ordem da página (o mesmo nome pode levar a outros
    endereços): só os que aparecem na tela (_nos_da_aula_a_vista), os únicos que o dedo pode segurar.
    """
    return [(no["descricao"], pontos_do_link(no["caixa"])[0]) for no in _nos_da_aula_a_vista(xml) if _e_link(no)]


def _caixa_do_elemento(elemento):
    dados = _no(elemento)
    return dados["caixa"] if dados else None


def _cortar(caixa, recorte):
    """A parte da caixa dentro do recorte; None quando não sobra nada."""
    if recorte is None:
        return caixa
    x1, y1 = max(caixa[0], recorte[0]), max(caixa[1], recorte[1])
    x2, y2 = min(caixa[2], recorte[2]), min(caixa[3], recorte[3])
    return (x1, y1, x2, y2) if x2 > x1 and y2 > y1 else None


def _dentro_da_caixa(ponto, caixa):
    return caixa[0] <= ponto[0] <= caixa[2] and caixa[1] <= ponto[1] <= caixa[3]


def _com_recorte(elemento, recorte=None):
    """
    Os elementos da página, do alto para baixo (como a leitura da tela), cada um com o recorte das caixas que rolam em
    volta dele: a própria página e a caixa da descrição que rola por dentro dela. [(elemento, recorte ou None)]
    """
    pilha, saida = [(elemento, recorte)], []
    while pilha:
        atual, corte = pilha.pop()
        saida.append((atual, corte))
        caixa = _caixa_do_elemento(atual)
        if atual.get("scrollable") == "true" and caixa:
            corte = _cortar(caixa, corte) or (0, 0, 0, 0)
        pilha.extend((filho, corte) for filho in reversed(atual.findall("node")))
    return saida


def _pagina_com_recorte(xml):
    """Os elementos da página da aula até as abas, com o recorte de cada um (_com_recorte); [] fora da aula."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return []
    pagina = next((no for no in raiz.iter("node") if no.get("class") == "android.webkit.WebView"), None)
    if pagina is None:
        return []
    elementos = []
    for elemento, recorte in _com_recorte(pagina):
        if elemento.get("resource-id", "").endswith(ID_DAS_ABAS):
            break
        elementos.append((elemento, recorte))
    return elementos


def _nos_da_aula_a_vista(xml):
    """
    Os nós da página da aula (_nos_da_aula) que aparecem na tela: o centro dentro das caixas que rolam em volta deles.
    O Chrome dá a caixa do nó sem o corte da caixa da descrição que rola por dentro da página: o link escondido embaixo
    dela vem com a caixa fora dela, em cima de outra coisa (o título da aula), e o dedo segurado nele cairia nela
    (curso 1, aulas 1 e 5, noite de 27/11/2026: o título selecionado e o link sem o endereço).
    """
    vistos = []
    for elemento, recorte in _pagina_com_recorte(xml):
        dados = _no(elemento)
        if dados and (recorte is None or _dentro_da_caixa(_centro(dados["caixa"]), recorte)):
            vistos.append(dados)
    return vistos


# A caixa que rola por dentro da página da aula (a da descrição; a lista dos comentários também): rolada por dentro
# até cada link dela ficar à vista e livre para o dedo (fora da barra do Chrome, do Próximo e da bolha do chat), cada
# vez no máximo uns 3/5 da parte livre dela. O tanto que ela anda por arrasto é medido (RolagemPorDentro): na aula 1
# do curso 4, regravada às 04:25 de 29/11/2026, o texto da caixa andou 2,7 vezes o arrasto, também com o dedo parado
# no fim (arrastar_sem_embalo), e passou direto pelo 1º link; o 2º ficou atrás da barra do Próximo, que contava como à
# vista, e a rolagem da página, começada dentro da caixa, a andou até o fim sem o dedo nele. Cada arrasto é o que se
# quer que o texto ande dividido pelo tanto que ele andou por arrasto na vez anterior (a 1ª vez, RAZAO_DA_CAIXA); o
# link que passou direto volta, com a caixa arrastada para baixo por dentro dela (o dedo para baixo sem sair dela),
# só o tanto de texto que ela tem por cima, como a lista das aulas (SUBIDA_NA_LISTA); a página nunca. O link que não
# fica à vista em TENTATIVAS_POR_LINK rolagens fica de fora e marcado (LINK_FORA_DA_TELA).
ALTURA_MINIMA_DA_CAIXA = 300
PARTE_DA_ROLAGEM_DA_CAIXA = 0.6
TEMPO_DA_ROLAGEM_DA_CAIXA = 0.8
MARGEM_DA_CAIXA = 40
RAZAO_DA_CAIXA = 3.0
RAZAO_MAXIMA_DA_CAIXA = 6.0
ARRASTO_MINIMO = 60
# A caixa que vai até o pé da tela (a lista dos comentários) parece sempre no fim: o Chrome só dá o texto que está na
# tela, e o de baixo dela não aparece. A medida dela vale quando a seguinte dá quase o mesmo tanto (esta parte, para
# mais ou para menos), e vale a maior das duas, que rola menos (RolagemPorDentro.medir). Nas aulas 15 e 16 do curso 4,
# gravadas em 29/11/2026, a medida dos comentários ficou nos 3 da 1ª vez, a lista andou um terço do pedido por arrasto
# (69 arrastos para 30 comentários), e o limite de rolagens (ROLAGENS_DOS_COMENTARIOS) cortaria a lista longa.
MEDIDAS_PARECIDAS = 0.25
TENTATIVAS_POR_LINK = 6
# O texto da caixa que rola por dentro vem do Chrome só até um tanto abaixo da tela: na aula 57 do curso 2, gravada em
# 01/12/2026, a descrição veio até o meio, a barra de rolagem da caixa mostrava mais umas duas caixas de texto, e a
# caixa, sem link, nunca rolou. A caixa com texto embaixo do pé dela rola por dentro, uns 3/5 da parte dela que se vê
# de cada vez, lendo a cada rolagem, até o texto dela acabar dentro dela ou ela parar de andar, no máximo este tanto
# de vezes por caixa (caixa_por_ler).
ROLAGENS_DO_TEXTO_DA_CAIXA = 20
ROLOU_A_CAIXA, ROLOU_A_PAGINA = "caixa", "página"
# O dedo que rola a página da aula sobe este tanto (rolar_a_pagina, rolar_a_pagina_da_aula).
PASSO_DA_PAGINA = 900
# O passo devagar do fim do arrasto sem embalo (arrastar_sem_embalo), em px.
PASSO_DEVAGAR = 2


def arrastar_sem_embalo(d, x, de_y, ate_y, tempo):
    """
    O dedo de (x, de_y) até (x, ate_y) em `tempo` segundos, parado ali outro tanto, mais 2 px devagar no mesmo rumo e
    parado de novo antes de sair da tela. O dedo que sai da tela ainda andando deixa a rolagem seguir sozinha (o
    embalo), bem além do arrasto: na noite de 28/11/2026, a caixa da descrição da aula 1 do curso 4 andou mais que o
    dobro do arrasto e passou direto por um link do meio do texto. Na regravação de 29/11/2026, com o dedo parado no
    fim, ela ainda andou 2,7 vezes o arrasto: o embalo deve vir do último trecho em que o dedo andou, e o passo devagar
    do fim o deixa quase parado. O que ainda sobrar do embalo, a rolagem medida acerta (RolagemPorDentro).
    """
    passo = PASSO_DEVAGAR if ate_y < de_y else -PASSO_DEVAGAR
    d.swipe_points([(x, de_y), (x, ate_y), (x, ate_y), (x, ate_y - passo)], tempo)


def _alturas(nos):
    """Os textos dos nós com o alto e o pé de cada um: {(texto, a vez do mesmo texto): (y1, y2)}."""
    alturas, vezes = {}, {}
    for dados in nos:
        texto = " ".join((dados["texto"] or dados["descricao"]).split())
        if texto:
            alturas[(texto, vezes.get(texto, 0))] = (dados["caixa"][1], dados["caixa"][3])
            vezes[texto] = vezes.get(texto, 0) + 1
    return alturas


def _alturas_na_caixa(xml, limites):
    """
    Os textos da caixa que rola por dentro (a de `limites`, a caixa inteira), com o alto e o pé de cada um (_alturas):
    o Chrome dá os de até um tanto abaixo da tela (a regra no alto de ROLAGENS_DO_TEXTO_DA_CAIXA). {} sem ela na tela.
    """
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return {}
    caixa = next((no for no in raiz.iter("node")
                  if no.get("scrollable") == "true" and _caixa_do_elemento(no) == tuple(limites)), None)
    if caixa is None:
        return {}
    return _alturas(dados for dados in (_no(no) for no in caixa.iter("node") if no is not caixa) if dados)


def _alturas_da_aula(xml):
    """Os textos da página da aula, do alto até as abas, com o alto e o pé de cada um (_alturas)."""
    return _alturas(_nos_da_aula(xml))


def _em_comum(antes, depois):
    """
    Os textos que aparecem uma vez só em cada uma das duas leituras (_alturas). O texto repetido (a hora, o "Ver mais"
    de cada comentário) não reconhece o lugar: a vez dele muda quando outro igual entra ou sai da leitura.
    """
    return [chave for chave in antes if chave[1] == 0 and chave in depois
            and (chave[0], 1) not in antes and (chave[0], 1) not in depois]


def _quanto_andou(antes, depois):
    """Quanto o texto subiu entre as duas leituras (_alturas), pela mediana; None sem texto em comum."""
    diferencas = sorted(antes[chave][0] - depois[chave][0] for chave in _em_comum(antes, depois))
    return diferencas[len(diferencas) // 2] if diferencas else None


def _mexeu(antes, depois):
    """
    Algum texto da aula mudou de altura entre as duas leituras (_alturas): a página ou uma caixa dela andou. O texto que
    só muda (o tempo do player) não conta.
    """
    return any(abs(antes[chave][0] - depois[chave][0]) >= 3 for chave in _em_comum(antes, depois))


class RolagemPorDentro:
    """
    A caixa que rola por dentro da página, com o tanto que ela anda por arrasto medido (a regra no alto de
    ALTURA_MINIMA_DA_CAIXA): rolar() arrasta pelo tanto medido na vez anterior (a 1ª, RAZAO_DA_CAIXA), e medir(), na
    leitura seguinte da tela, vê quanto o texto andou e acerta a medida. As medidas, [arrasto, quanto o texto andou] em
    px (para baixo, negativos), vão ao aula.json.
    """

    def __init__(self):
        self.razao, self.medidas, self._antes, self._a_confirmar = RAZAO_DA_CAIXA, [], None, None

    def rolar(self, d, xml, limites, livre, quanto):
        """
        A caixa (limites: a caixa inteira) rolada por dentro, com o dedo na parte livre dela, para o texto andar
        `quanto` px (positivo: para cima, o dedo subindo; negativo: para baixo, o dedo descendo sem sair dela). False
        sem lugar para o dedo.
        """
        x1, y1, x2, y2 = livre
        alto, baixo = y1 + MARGEM_DA_CAIXA, y2 - MARGEM_DA_CAIXA
        if baixo - alto < ALTURA_MINIMA_DA_CAIXA // 2 or not quanto:
            return False
        arrasto = min(baixo - alto, max(ARRASTO_MINIMO, int(abs(quanto) / self.razao)))
        x = (x1 + x2) // 2
        bx1, by1, bx2, by2 = _bolha_do_chat(xml)
        if bx1 <= x <= bx2 and by1 <= baixo and alto <= by2:
            x = x1 + (bx1 - x1) // 2
        de, ate = (baixo, baixo - arrasto) if quanto > 0 else (alto, alto + arrasto)
        # O dedo anda o arrasto e o passo devagar do fim.
        andado = arrasto + PASSO_DEVAGAR
        self._antes = (tuple(limites), _alturas_na_caixa(xml, limites), andado if quanto > 0 else -andado)
        arrastar_sem_embalo(d, x, de, ate, TEMPO_DA_ROLAGEM_DA_CAIXA)
        return True

    def medir(self, xml):
        """
        Na leitura da tela depois de rolar(): quanto o texto da caixa andou, anotado com o arrasto (None sem a medida).
        A medida nova vale só com o texto andando para o lado do arrasto e sem chegar ao fim da caixa (no fim, ele anda
        menos que o arrasto pediria). O texto que parece no fim pode ser só o pé da tela cortando a caixa (a regra no
        alto de MEDIDAS_PARECIDAS): essa medida vale com a seguinte quase igual a ela, que mostra que a caixa ainda
        andava; a do fim de verdade, menor, nunca acha a parecida.
        """
        if self._antes is None:
            return None
        limites, antes, arrasto = self._antes
        self._antes = None
        a_confirmar, self._a_confirmar = self._a_confirmar, None
        depois = _alturas_na_caixa(xml, limites)
        andou = _quanto_andou(antes, depois)
        if andou is None:
            return None
        self.medidas.append([arrasto, andou])
        if abs(arrasto) < ARRASTO_MINIMO or andou * arrasto <= 0:
            return andou
        razao = andou / arrasto
        if arrasto > 0:
            no_fim = max(y2 for _y1, y2 in depois.values()) <= limites[3] + 2
        else:
            no_fim = min(y1 for y1, _y2 in depois.values()) >= limites[1] - 2
        if not no_fim:
            self.razao = min(RAZAO_MAXIMA_DA_CAIXA, max(1.0, razao))
            return andou
        if a_confirmar is not None and abs(razao - a_confirmar) <= MEDIDAS_PARECIDAS * max(razao, a_confirmar):
            self.razao = min(RAZAO_MAXIMA_DA_CAIXA, max(1.0, razao, a_confirmar))
        self._a_confirmar = razao
        return andou


def _nos_da_caixa(caixa):
    """Os elementos dentro da caixa que rola por dentro, na ordem, sem os de outra caixa que rola dentro dela."""
    pilha = list(reversed(caixa.findall("node")))
    while pilha:
        no = pilha.pop()
        yield no
        if no.get("scrollable") != "true":
            pilha.extend(reversed(no.findall("node")))


def caixas_da_aula(xml):
    """
    As caixas que rolam por dentro da página da aula, antes das abas (a da descrição), na ordem da página:
    [{"limites": a caixa inteira, "visivel": a parte dela na tela, "livre": a parte à vista e livre para o dedo, entre a
    barra do Chrome e o Próximo (None sem ela), "links": [{"chave", "texto", "centro"}] na ordem, a chave (a caixa, o
    texto e a vez dele nela) igual de uma leitura para a outra, "acima": quanto texto dela está por cima do alto dela,
    "no_fim": o pé do texto dela já está dentro dela}]. O Chrome dá os textos e links dela à vista e os de até um tanto
    abaixo da tela, não todos (a regra no alto de ROLAGENS_DO_TEXTO_DA_CAIXA).
    """
    topo = 300 if texto_da_barra(xml) is not None else 0
    proximo = _topo_do_proximo(xml)
    caixas = []
    for elemento, recorte in _pagina_com_recorte(xml)[1:]:
        limites = _caixa_do_elemento(elemento)
        if elemento.get("scrollable") != "true" or not limites:
            continue
        visivel = _cortar(limites, recorte)
        livre = None
        if visivel and min(visivel[3], proximo) > max(visivel[1], topo):
            livre = (visivel[0], max(visivel[1], topo), visivel[2], min(visivel[3], proximo))
        nos = [dados for dados in map(_no, _nos_da_caixa(elemento)) if dados]
        com_texto = [dados["caixa"] for dados in nos if dados["texto"] or dados["descricao"]]
        links, vezes = [], {}
        for dados in nos:
            if _e_link(dados):
                vez = vezes.get(dados["descricao"], 0)
                vezes[dados["descricao"]] = vez + 1
                links.append({"chave": (len(caixas), dados["descricao"], vez), "texto": dados["descricao"],
                              "centro": _centro(dados["caixa"])})
        caixas.append({"limites": limites, "visivel": visivel, "livre": livre, "links": links,
                       "acima": max(0, limites[1] - min((caixa[1] for caixa in com_texto), default=limites[1])),
                       "no_fim": max((caixa[3] for caixa in com_texto), default=0) <= limites[3] + 2})
    return caixas


def link_a_trazer(xml, caixas, segurados):
    """
    O 1º link de uma caixa que rola por dentro (caixas_da_aula) que não está em segurados (os que o dedo já segurou e
    os deixados de fora) nem à vista e livre para o dedo: (a caixa, o link) ou (None, None).
    """
    for caixa in caixas:
        for link in caixa["links"]:
            livre = caixa["livre"]
            if link["chave"] in segurados or (livre and _dentro_da_caixa(link["centro"], livre)
                                               and _livre_para_tocar(xml, link["centro"])):
                continue
            return caixa, link
    return None, None


def caixa_por_ler(caixas, lidas):
    """
    A 1ª caixa que rola por dentro (caixas_da_aula) com texto embaixo do pé dela, com a parte livre para o dedo e fora
    de lidas (as que já chegaram ao fim ou pararam de andar): (a vez dela na página, a caixa) ou (None, None). Ela
    rola por dentro, lendo a cada rolagem (a regra no alto de ROLAGENS_DO_TEXTO_DA_CAIXA).
    """
    for vez, caixa in enumerate(caixas):
        livre = caixa["livre"]
        if vez in lidas or caixa["no_fim"] or not livre or livre[3] - livre[1] < ALTURA_MINIMA_DA_CAIXA // 2:
            continue
        return vez, caixa
    return None, None


def trazer_o_link(d, xml, caixa, link, rolagem):
    """
    O link da caixa (link_a_trazer) para a parte livre dela: a caixa rolada por dentro até ele ficar no meio dessa
    parte (rolagem, a RolagemPorDentro), no máximo PARTE_DA_ROLAGEM_DA_CAIXA dela por vez; por cima da parte livre, a
    caixa volta só o texto que tem por cima dela. Embaixo, com a caixa no fim, a página (rolar_a_pagina_da_aula), que
    traz a caixa inteira para cima: o pé dela pode estar atrás da barra do Próximo. ROLOU_A_CAIXA, ROLOU_A_PAGINA ou ""
    sem como trazer.
    """
    livre, y = caixa["livre"], link["centro"][1]
    if livre and livre[3] - livre[1] >= ALTURA_MINIMA_DA_CAIXA // 2:
        passo = int((livre[3] - livre[1]) * PARTE_DA_ROLAGEM_DA_CAIXA)
        quanto = max(-passo, min(passo, y - (livre[1] + livre[3]) // 2))
        if quanto > 0 and not caixa["no_fim"] and rolagem.rolar(d, xml, caixa["limites"], livre, quanto):
            return ROLOU_A_CAIXA
        quanto = max(quanto, MARGEM_DA_CAIXA - caixa["acima"])
        if quanto < 0 and rolagem.rolar(d, xml, caixa["limites"], livre, quanto):
            return ROLOU_A_CAIXA
    if y > (livre[3] if livre else _topo_do_proximo(xml)):
        rolar_a_pagina_da_aula(d, xml)
        return ROLOU_A_PAGINA
    return ""


def rolar_a_pagina_da_aula(d, xml):
    """
    A página da aula uma tela para cima, sem o embalo (como rolar_a_pagina), com o dedo fora das caixas que rolam por
    dentro dela: o dedo que começa dentro de uma rola a caixa, não a página (na aula 1 do curso 4, regravada às 04:25
    de 29/11/2026, a rolagem da página, começada dentro da caixa da descrição, andou a caixa até o fim e passou direto
    pelo 2º link dela). O dedo sai do lugar de sempre ou, com ele dentro de uma caixa, de logo acima ou logo abaixo
    dela, longe da barra do Chrome e do Próximo; sem lugar fora delas, do de sempre.
    """
    topo = (300 if texto_da_barra(xml) is not None else 0) + MARGEM_DA_CAIXA
    baixo = _topo_do_proximo(xml) - MARGEM_DA_CAIXA
    partes = [caixa["visivel"] for caixa in caixas_da_aula(xml) if caixa["visivel"]]
    lugares = [1800] + [parte[1] - MARGEM_DA_CAIXA for parte in partes]
    lugares += [parte[3] + MARGEM_DA_CAIXA for parte in partes]
    for de in lugares:
        if topo + ALTURA_MINIMA_DA_CAIXA <= de <= baixo and not any(parte[1] <= de <= parte[3] for parte in partes):
            arrastar_sem_embalo(d, 540, de, max(topo, de - PASSO_DA_PAGINA), 0.4)
            return
    rolar_a_pagina(d, sem_embalo=True)


# Os links das aulas (pedidos do Rafael de 23/11/2026, às 08:44, e de 26/11/2026, de manhã: "sempre analisar os
# links"): todo link da aula é aberto e a página dele guardada para o Claude ler, também o de compra ou de cadastro, só
# para ver do que se trata. Nas páginas dos links nada é tocado nem escrito (nunca dados de cartão ou pessoais, nunca a
# compra): só a tela é guardada e rolada. O endereço vem antes, sem abrir: o dedo segurado no link abre o menu do
# Chrome, e o "Copiar endereço do link" o põe na área de transferência. A página abre numa guia nova, pelo Android (o
# endereço nunca é escrito na barra da aula), e sai pela tecla voltar, que fecha a guia e devolve a aula.
ROTULOS_DA_COPIA = ("Copiar endereço do link", "Copiar link")
ROTULOS_DO_MENU_DO_LINK = ROTULOS_DA_COPIA + ("Abrir em nova guia", "Abrir em uma nova guia", "Abrir em guia anônima",
                                              "Copiar texto do link", "Compartilhar link", "Fazer o download do link")
ROTULOS_DA_SELECAO = ("Selecionar tudo",)
# O dedo segurado por 2 s: o menu abre também com o toque longo mais lento que a acessibilidade do Android deixa
# escolher (1,5 s).
DEDO_SEGURADO = 2.0
TOQUES_LONGOS_POR_AULA = 40
LINKS_POR_AULA = 20
TELAS_DO_LINK = 6
# O guia que o professor escreveu para a aula, com o passo a passo e os pedidos prontos, é conteúdo dela, e é lido até o
# fim: nos do curso 37 (28/12/2026), as 6 telas acabavam na 2ª das cinco etapas. A página dos outros sites segue nas 6
# telas (há a que nunca acaba, como a dos bancos de fotos), e o resumo do link diz que ela pode continuar.
GUIA_DA_AULA = re.compile(r"^https?://(?:(?:www\.)?claude\.ai/(?:public/)?artifacts?/|(?:www\.)?notion\.so/"
                          r"|[^/]+\.notion\.(?:site|so)/)", re.I)
TELAS_DO_GUIA = 150
# O dedo de novo na página do link que parou de mudar: o guia dos 41 efeitos da aula 37:19 (28/12/2026) parou no 2º cartão,
# com a rolagem sem efeito em duas leituras seguidas, e a leitura tomou a tela parada pelo fim da página, sem nada no registro.
# Pela beirada da esquerda, fora das caixas que rolam por dentro, e por meia tela, que não pula nada se a página já tinha andado.
DEDO_DE_NOVO = (60, 1500, 1050)
# O documento do Google desenha o texto na página, e a leitura da tela não traz nenhum nó com ele (no pacote do curso
# de 29/11/2026, o link de dentro do documento da aula 6 do curso 5 ficou só com a propaganda do app por cima): cada
# tela dele é lida na foto (_texto_pela_foto), rolando sem o embalo, até o fim ou até TELAS_DO_DOCUMENTO telas. O que passa
# delas fica marcado no resumo do link (pelo_endereco): o Claude lê o documento inteiro, com todas as guias e os links de
# dentro, em segundos, pelo endereço que vai no pacote. Pelo celular, em 01/01/2027, um de cinco páginas levou 17 minutos:
# a dica das guias, por cima da página, se mexe sozinha, cada foto saía diferente da anterior, e a leitura foi às 200 telas
# de antes sem sair da 2ª.
DOCUMENTO_DESENHADO = re.compile(r"^https?://docs\.google\.com/(?:document|presentation|spreadsheets)/", re.I)
TELAS_DO_DOCUMENTO = 3
# O vídeo curto do YouTube troca de vídeo a cada rolagem: rolar a página dele abria os curtos de outros canais, sem
# nada a ver com a aula. Dele, só a 1ª tela.
CURTO_DO_YOUTUBE = re.compile(r"^https?://(?:www\.|m\.)?youtube\.com/shorts/", re.I)
ESPERA_DO_LINK = 20
ESPERA_MINIMA_DO_LINK = 6
VOLTAS_DO_LINK = 3
ESQUEMAS_ABERTOS = ("http://", "https://")
SEM_O_MENU = "o menu do link não abriu"
NAO_E_PAGINA = "não é uma página da internet"
# O endereço que a professora escreveu errado ("http://d/...", sem o nome de um site) abria a página de Nova guia do Chrome, e o robô lia
# as notícias dela como se fossem a página do link (as aulas 6 e 8 do curso 28, 01/01/2027).
LINK_QUEBRADO = "endereço quebrado: não leva a um site, nunca aberto"
SEM_A_PAGINA_DO_LINK = "a página do link não ficou aberta: a Nova guia do Chrome na frente"
# Os links que nunca são abertos, em curso nenhum, porque pedem algo à conta do Rafael: ficam só anotados, com o porquê
# (as regras dos sites dos cursos, 25/12/2026: DECISOES.md, Trabalho com o Claude). O convite de grupo abria o Telegram
# dele no celular, na janela de entrar, e a tela não mostrava nada da aula (a 1ª do curso 8, 31/12/2026). A página do
# cadastro de afiliado manda um código ao e-mail dele cada vez que abre (27/12/2026). O site do afiliado da Shopee abre já na
# conta dele, com o que é só dele à vista, como a chave da API (01/01/2027).
SITE_DO_AFILIADO_DELE = "a página da conta de afiliado dele: nunca aberta"
NUNCA_ABERTOS = (
    (re.compile(r"^https?://(?:t\.me|telegram\.me|chat\.whatsapp\.com)/", re.I), "convite de grupo: nunca aberto"),
    (re.compile(r"^https?://(?:wa\.me|(?:api|web)\.whatsapp\.com)/", re.I), "conversa do WhatsApp: nunca aberta"),
    (re.compile(r"^https?://(?:forms\.gle|docs\.google\.com/forms|help\.shopee\.[a-z.]+/portal/webform)/", re.I),
     "formulário: nunca aberto"),
    (re.compile(r"^https?://(?:[\w-]+\.)*affiliate\.shopee\.[a-z.]+(?:[/?#:]|$)", re.I), SITE_DO_AFILIADO_DELE),
    (re.compile(r"^https?://[^/]+/(?:\S*/)?join/affiliate(?:/|$)", re.I), "cadastro de afiliado: nunca aberto"))
NAO_VOLTOU = "a aula não voltou depois do link"
# O link que só baixa um arquivo (a imagem do checklist do dia, os prints de um fluxo, em 09/12/2026): o Chrome baixa e
# mostra a lista de Transferências dele, ou fica na aula, e não há página para ler; a leitura pela foto guardava só a
# lista dos baixados. O arquivo vem ao servidor, como o documento da aula, e o link_NN.txt diz que o link só baixou.
SO_BAIXOU = "o link só baixou um arquivo, sem página para ler"
# As janelas do próprio Chrome por cima da página do link (a do login com o Google, com o "Continuar como", tampava a
# página de um link e a rolagem parou na 2ª tela, em 08/12/2026): saem pela tecla voltar, sem escolher nada, só com
# elas na tela (FOLHAS_DO_CHROME), até FOLHAS_POR_LINK vezes.
FOLHAS_POR_LINK = 3
# A janela "Baixar o arquivo novamente?" do Chrome, no link de um arquivo que ele já baixou antes (a imagem do
# checklist do dia 7, numa aula refeita, em 08/12/2026): sem resposta, o arquivo não vinha. O robô toca só no Baixar
# dela (o botão positivo, pelo id e pelo rótulo), como no Continuar da "Abrir PDF?" (P346 2: o documento vem ao
# servidor); o Cancelar, nunca. Sem o Baixar, ela sai pela tecla voltar.
TITULO_DO_BAIXAR_DE_NOVO = re.compile(r"(?:baixar |fazer o download d)o arquivo novamente\?|download file again\?",
                                      re.I)
# No Chrome 158, o botão dela veio como "Fazer o download novamente" (o e-book da plataforma nova, 19/12/2026).
ROTULOS_DO_BAIXAR_DE_NOVO = ("Baixar", "Fazer download", "Fazer o download novamente", "Download")
PEDIU_DE_NOVO = "o Chrome pediu para baixar de novo"
# Em 18/12/2026, na mesma imagem (numa regravação), o Baixar foi tocado na 1ª leitura em que a janela apareceu, e o
# arquivo nunca chegou: o Chrome ficou com a lista de Transferências na frente, sem o download novo, e a leitura pela
# foto guardou a lista como a página do link. O Baixar só é tocado com a janela parada (o botão no mesmo lugar em duas
# leituras seguidas, ESPERA_DO_TOQUE_PARADO s uma da outra, até LEITURAS_DA_JANELA leituras), o arquivo é esperado até
# ESPERA_DO_ARQUIVO_DO_LINK s, e o link sem o arquivo é aberto de novo, até VEZES_DO_BAIXAR_DE_NOVO vezes. A lista de
# Transferências na frente nunca é lida como a página do link: sem o arquivo, o link_NN.txt diz NAO_VEIO, e a foto da
# janela (link_NN_de_novo.jpg) e a da frente (link_NN_frente.jpg) ficam para a causa.
LEITURAS_DA_JANELA = 5
ESPERA_DO_ARQUIVO_DO_LINK = 20
VEZES_DO_BAIXAR_DE_NOVO = 2
NAO_VEIO = "o arquivo do link não veio"
TITULOS_DAS_TRANSFERENCIAS = ("Transferências", "Downloads")
# A página do link que não dá nenhum texto à leitura da tela (a página de compra fora do ar de uma aula ficou 20 s sem
# nada dentro do WebView, e só a foto mostrava a frase): o texto vem da foto da tela, pelo leitor do texto das telas
# (o tesseract), só da parte da página, com esta marca na frente; a barra do próprio Chrome nunca é o texto dela.
MARCA_DA_FOTO = "[lido na foto da tela]"


def _rotulos_na_tela(xml):
    return {" ".join((no["texto"] or no["descricao"]).split()) for no in _nos(xml)}


def opcao_de_copiar(xml):
    """O centro do "Copiar endereço do link" do menu que o Chrome abre com o dedo segurado num link; None sem ele."""
    for no in _nos(xml):
        if " ".join((no["texto"] or no["descricao"]).split()) in ROTULOS_DA_COPIA:
            return _centro(no["caixa"])
    return None


def menu_do_link_aberto(xml):
    """O menu do link (ou a seleção de texto que o dedo segurado abre) está na tela? Só com ele a tecla voltar fecha
    algo; sem ele, ela voltaria a página."""
    rotulos = _rotulos_na_tela(xml)
    return any(rotulo in rotulos for rotulo in ROTULOS_DO_MENU_DO_LINK + ROTULOS_DA_SELECAO)


def endereco_do_link(d, ponto, pausa, ao_falhar=None):
    """
    O endereço do link no ponto, sem abrir a página: o dedo segurado nele, o "Copiar endereço do link" do menu do
    Chrome e a área de transferência, limpa antes. O menu que fica aberto sai pela tecla voltar, só com ele na tela.
    Sem a cópia no menu, ao_falhar() é chamado antes de o menu sair (para guardar a tela num caso). O endereço ou "".
    """
    try:
        d.set_clipboard("")
    except Exception:
        pass
    d.long_click(*ponto, DEDO_SEGURADO)
    pausa(1)
    tela = d.dump_hierarchy()
    copiar = opcao_de_copiar(tela)
    if not copiar:
        if ao_falhar:
            ao_falhar()
        if menu_do_link_aberto(tela):
            d.press("back")
            pausa(1)
        return ""
    d.click(*copiar)
    pausa(1)
    try:
        endereco = (d.clipboard or "").strip()
    except Exception:
        endereco = ""
    if menu_do_link_aberto(d.dump_hierarchy()):
        d.press("back")
        pausa(1)
    return endereco


# A barra de status e as notificações do Android vêm na leitura da tela junto do app da frente: não são do link e
# trazem o que chega no celular (a conta de e-mails, os avisos dos apps).
PACOTE_DO_SISTEMA = "com.android.systemui"


def textos_da_tela(xml):
    """
    Todos os textos da tela, na ordem (o app que o link abriu), sem repetir o vizinho igual e sem a barra de status nem
    as notificações do celular.
    """
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return []
    textos = []
    for no in raiz.iter("node"):
        dados = _no(no) if no.get("package") != PACOTE_DO_SISTEMA else None
        for valor in (dados["texto"], dados["descricao"]) if dados else ():
            valor = " ".join(valor.split())
            if valor and (not textos or textos[-1] != valor):
                textos.append(valor)
    return textos


# P305 1 (26/11/2026): na página do link, o robô fecha só o que tampa a página: a propaganda do app do site, pelo
# Fechar dela, e o aviso de cookies, pelo Aceitar (pedido do Rafael: "pode aceitar os cookies"). Só dentro da página,
# só esses rótulos e, o de aceitar, só com a palavra cookie na página; nada mais é tocado nem escrito.
ROTULOS_DO_FECHAR = ("Fechar", "Close", "×", "✕", "✖")
ROTULOS_DO_ACEITAR = ("Aceitar todos", "Aceitar tudo", "Aceitar cookies", "Aceitar todos os cookies", "Accept all",
                      "Accept all cookies", "Allow all", "Permitir todos", "OK")
# A propaganda do app sem o Fechar (a do documento do Google, por cima dele, em 29/11/2026) sai pelo "Agora não" dela,
# o fechar que ela tem (P305 1), em qualquer caixa de letra e só com a palavra app (ou aplicativo) na página; o botão
# de usar o app nunca é tocado.
ROTULOS_DO_AGORA_NAO = ("agora não", "not now")
PALAVRA_APP = re.compile(r"\b(?:apps?|aplicativos?)\b", re.I)
AVISOS_POR_LINK = 3
# A propaganda do app que a leitura da tela não vê, só a foto (a do site de mapas mentais da aula 325 do curso 7, em
# 12/12/2026: "É melhor com o aplicativo", com o Baixar e o Continuar, por cima do mapa que acabava de carregar): na
# foto da tela, a palavra app (ou aplicativo) e uma linha só com o botão de baixar ou abrir o app (BOTOES_DO_APP). Ela
# sai pela linha só com o Continuar dela, a volta ao site (ROTULOS_DO_CONTINUAR), tocada no meio da linha lida na
# foto: o fechar que ela tem (P305 1). O botão do app nunca é tocado, e, sem o Continuar, nada é tocado.
BOTOES_DO_APP = ("baixar", "baixar o app", "baixar o aplicativo", "instalar", "instalar o app", "download", "install",
                 "get the app", "abrir o app", "abrir no app", "usar o app", "open app", "open in app")
ROTULOS_DO_CONTINUAR = ("continuar", "continuar no navegador", "continuar no site", "continue", "continue in browser",
                        "agora não", "not now")
CONTINUAR_PELA_FOTO = "Continuar (lido na foto)"
PROPAGANDA_POR_CIMA = "a propaganda do app por cima do mapa mental, só na foto e sem o Continuar: nada tocado"


def avisos_que_tampam(xml):
    """
    Os avisos que tampam a página do link, com o ponto de fechar cada um (P305 1): [(rótulo, ponto)], só os botões de
    dentro da página do Chrome; o Aceitar só com a palavra cookie na página, e o "Agora não" só com a palavra app (ou
    aplicativo). [] sem a página na tela.
    """
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return []
    pagina = next((no for no in raiz.iter("node") if no.get("class") == "android.webkit.WebView"), None)
    if pagina is None:
        return []
    nos = [dados for dados in map(_no, pagina.iter("node")) if dados]
    com_cookie = any("cookie" in f"{no['texto']} {no['descricao']}".lower() for no in nos)
    com_app = any(PALAVRA_APP.search(f"{no['texto']} {no['descricao']}") for no in nos)
    avisos = []
    for no in nos:
        rotulo = " ".join((no["texto"] or no["descricao"]).split())
        if not (no["clicavel"] or no["classe"] == "Button"):
            continue
        if (rotulo in ROTULOS_DO_FECHAR or (com_cookie and rotulo in ROTULOS_DO_ACEITAR)
                or (com_app and rotulo.lower() in ROTULOS_DO_AGORA_NAO)):
            avisos.append((rotulo, _centro(no["caixa"])))
    return avisos


def _fechar_os_avisos(d, tela, pausa):
    """
    O Fechar e o Aceitar dos avisos que tampam a página do link, um por vez, até AVISOS_POR_LINK. (a tela, os rótulos
    tocados, na ordem).
    """
    fechados = []
    for _ in range(AVISOS_POR_LINK):
        avisos = avisos_que_tampam(tela)
        if not avisos:
            break
        d.click(*avisos[0][1])
        fechados.append(avisos[0][0])
        pausa(PASSO_DA_ESPERA)
        tela = d.dump_hierarchy()
    return tela, fechados


def linhas_do_tsv(tsv):
    """
    As linhas da saída em tsv do leitor (as palavras de cada linha juntas), com o meio de cada uma de volta no tamanho
    da foto (o leitor lê a foto AUMENTO_PARA_LER vezes maior): [(texto, (x, y))].
    """
    linhas = {}
    for registro in (tsv or "").splitlines()[1:]:
        campos = registro.split("\t")
        if len(campos) < 12 or campos[0] != "5" or not campos[11].strip():
            continue
        try:
            chave = tuple(int(campo) for campo in campos[1:5])
            x, y, largura, altura = (int(campo) for campo in campos[6:10])
        except ValueError:
            continue
        palavras, caixa = linhas.get(chave, ([], None))
        palavras.append(campos[11].strip())
        x2, y2 = x + largura, y + altura
        caixa = ((x, y, x2, y2) if caixa is None
                 else (min(caixa[0], x), min(caixa[1], y), max(caixa[2], x2), max(caixa[3], y2)))
        linhas[chave] = (palavras, caixa)
    return [(" ".join(palavras), ((caixa[0] + caixa[2]) // (2 * AUMENTO_PARA_LER),
                                  (caixa[1] + caixa[3]) // (2 * AUMENTO_PARA_LER)))
            for palavras, caixa in linhas.values()]


def linhas_da_foto(imagem, rodar=subprocess.run):
    """
    As linhas de texto de uma foto da tela, pelo leitor, com o meio de cada uma no tamanho da foto: [(texto, (x, y))];
    [] sem o leitor instalado, sem texto ou com o leitor calado.
    """
    if not shutil.which("tesseract"):
        return []
    with tempfile.TemporaryDirectory() as pasta:
        maior = os.path.join(pasta, "maior.png")
        try:
            imagem.convert("L").resize((imagem.width * AUMENTO_PARA_LER, imagem.height * AUMENTO_PARA_LER),
                                       Image.Resampling.LANCZOS).save(maior)
            feito = rodar(["tesseract", maior, "stdout", "-l", LINGUA_DO_TEXTO, "tsv"], capture_output=True,
                          text=True, timeout=120)
        except (OSError, subprocess.SubprocessError):
            return []
    return linhas_do_tsv(feito.stdout) if feito.returncode == 0 else []


def continuar_da_propaganda(linhas):
    """
    A propaganda do app na foto da tela (as linhas_da_foto): (True, o meio da linha só com o Continuar dela, ou None
    sem ele) com a palavra app (ou aplicativo) e uma linha só com um dos BOTOES_DO_APP; (False, None) sem ela.
    """
    limpas = [(" ".join(texto.lower().split()).strip(" .,:;!>›»"), ponto) for texto, ponto in linhas]
    if not (any(PALAVRA_APP.search(texto) for texto, _ in limpas)
            and any(texto in BOTOES_DO_APP for texto, _ in limpas)):
        return False, None
    return True, next((ponto for texto, ponto in limpas if texto in ROTULOS_DO_CONTINUAR), None)


def _tirar_a_propaganda_pela_foto(d, tela, pausa, info):
    """
    A propaganda do app que só a foto mostra (continuar_da_propaganda), antes do 1º toque no mapa mental: tirada pelo
    Continuar dela e conferida em outra foto. Sem o Continuar, ou com ela ainda na foto depois do toque, o link fica
    com propaganda_por_cima, e nada mais é tocado. (a tela)
    """
    por_cima, ponto = continuar_da_propaganda(linhas_da_foto(d.screenshot()))
    if por_cima and ponto:
        d.click(*ponto)
        info["fechados"].append(CONTINUAR_PELA_FOTO)
        info["avisos"] += 1
        pausa(PASSO_DA_ESPERA)
        tela = d.dump_hierarchy()
        por_cima, _ponto = continuar_da_propaganda(linhas_da_foto(d.screenshot()))
    if por_cima:
        info["propaganda_por_cima"] = True
    return tela


# P306 1 (26/11/2026): o mapa mental de um link é maior que a tela do celular (no da aula 4 do curso 4, só o título e
# os números dos tópicos apareciam). Só nas páginas de mapa mental, o robô usa os botões do próprio mapa: a Vista do
# mapa, para a vista em lista, com o texto dos tópicos na página; sem a lista, o menos do zoom e o arrasto do mapa, com
# um print de cada parte. Nada mais é tocado nem escrito.
ROTULOS_DA_VISTA_DO_MAPA = ("Vista do mapa", "Map view")
ROTULOS_DO_MENOS_ZOOM = ("Diminuir zoom", "Zoom out")
ROTULOS_DO_MAIS_ZOOM = ("Aumentar zoom", "Zoom in")
# As palavras da opção da vista em texto, na ordem de preferência: a de tópicos em texto antes da lista desenhada.
PALAVRAS_DA_LISTA = (("esboço", "esboco", "tópicos", "topicos", "estrutura", "texto", "outline"), ("lista", "list"))
LINHAS_DA_LISTA = 3
# Tantas linhas novas logo depois do toque na Vista do mapa já são os tópicos em texto (um menu não tem tantas opções):
# a leitura segue sem outro toque.
LINHAS_DA_LISTA_DIRETA = 8
TELAS_DO_MAPA = 15
ZOOM_DO_MAPA = 60
ZOOMS_DO_MAPA = 4
ZOOMS_SEM_O_NUMERO = 2
LADO_DO_MAPA = 2400
QUALIDADE_DO_MAPA = 90
SEGUNDOS_DO_ARRASTO_DO_MAPA = 1.5
# O arrasto pelo meio do mapa, longe do alto (o Conecte-se do site) e do pé (a Vista do mapa e o zoom): a parte da
# direita, a da esquerda, a de baixo e a de cima, um print de cada uma, depois do print do meio. Cada arrasto é
# (x1, y1, x2, y2), e o dedo anda devagar, para o mapa não seguir correndo depois de solto.
ARRASTOS_DO_MAPA = (
    ("direita", ((900, 1300, 200, 1300),)),
    ("esquerda", ((200, 1300, 900, 1300), (200, 1300, 900, 1300))),
    ("baixo", ((900, 1300, 200, 1300), (540, 1800, 540, 800))),
    ("cima", ((540, 800, 540, 1800), (540, 800, 540, 1800))),
)


def _rotulos_da_pagina(xml):
    """Os rótulos de dentro da página do Chrome, com o ponto de cada um: [(rótulo, ponto)], o texto ou a descrição."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return []
    pagina = next((no for no in raiz.iter("node") if no.get("class") == "android.webkit.WebView"), None)
    if pagina is None:
        return []
    rotulos = []
    for dados in filter(None, map(_no, pagina.iter("node"))):
        rotulo = " ".join((dados["texto"] or dados["descricao"]).split())
        if rotulo:
            rotulos.append((rotulo, _centro(dados["caixa"])))
    return rotulos


def _ponto_na_pagina(xml, rotulos):
    """O ponto do 1º rótulo da página igual, inteiro, a um dos rotulos; None sem ele."""
    return next((ponto for rotulo, ponto in _rotulos_da_pagina(xml) if rotulo in rotulos), None)


def mapa_mental_na_tela(xml):
    """A página de mapa mental (P306 1): a Vista do mapa e o menos do zoom do próprio mapa, dentro da página."""
    rotulos = {rotulo for rotulo, _ in _rotulos_da_pagina(xml)}
    return bool(rotulos & set(ROTULOS_DA_VISTA_DO_MAPA)) and bool(rotulos & set(ROTULOS_DO_MENOS_ZOOM))


def sem_os_botoes_do_mapa(textos):
    """
    Os textos da página do mapa sem os botões dele (a Vista do mapa, o zoom e o número do zoom), que ficam presos no
    pé de toda tela: sem tirá-los, a junção das telas (juntar_os_textos) tomaria os tópicos novos por repetidos.
    """
    botoes = set(ROTULOS_DA_VISTA_DO_MAPA + ROTULOS_DO_MENOS_ZOOM + ROTULOS_DO_MAIS_ZOOM)
    return [texto for texto in textos if texto not in botoes and not re.fullmatch(r"\d{1,3}\s*%", texto)]


def zoom_do_mapa(xml):
    """O zoom que o mapa mostra (o "100%" ao lado do menos), em número; None sem ele."""
    for rotulo, _ in _rotulos_da_pagina(xml):
        achado = re.fullmatch(r"(\d{1,3})\s*%", rotulo)
        if achado:
            return int(achado.group(1))
    return None


def opcao_da_lista(antes, depois):
    """
    A opção da vista em lista no menu da Vista do mapa: só entre os rótulos que o menu trouxe (os que não estavam na
    página antes do toque), pela ordem de PALAVRAS_DA_LISTA. (rótulo, ponto) ou None.
    """
    ja_havia = {rotulo for rotulo, _ in antes}
    novas = [(rotulo, ponto) for rotulo, ponto in depois
             if rotulo not in ja_havia and rotulo not in ROTULOS_DA_VISTA_DO_MAPA]
    for palavras in PALAVRAS_DA_LISTA:
        for rotulo, ponto in novas:
            if any(palavra in rotulo.lower() for palavra in palavras):
                return rotulo, ponto
    return None


def _guardar_a_parte_do_mapa(d, caminho):
    """A parte do mapa na tela em JPEG, no tamanho inteiro (as letras dos tópicos ficam pequenas com o zoom menor)."""
    imagem = d.screenshot().convert("RGB")
    imagem.thumbnail((LADO_DO_MAPA, LADO_DO_MAPA))
    imagem.save(caminho, "JPEG", quality=QUALIDADE_DO_MAPA)


def _ler_o_mapa_mental(d, tela, pasta, numero, pausa, vigiar):
    """
    O mapa mental maior que a tela (P306 1). O toque na Vista do mapa abre o menu dele (o print do menu fica em
    link_NN_menu.jpg) e, com a opção da vista em lista (opcao_da_lista), ela é escolhida: com o texto dos tópicos na
    página, a leitura segue rolando, como a de qualquer página. Sem a lista, o menu fecha pelo mesmo botão, o menos do
    zoom vai até ZOOM_DO_MAPA (até ZOOMS_DO_MAPA toques), e o mapa é arrastado pelas partes de ARRASTOS_DO_MAPA, com um
    print de cada parte no tamanho inteiro (link_NN_mapa_MM.jpg). (a tela, {"vista", "opcoes", "zoom", "partes"}):
    vista "lista" ou "zoom", e as opções do menu, para o Claude ver o que o site oferece.
    """
    mapa = {"vista": "", "opcoes": [], "zoom": "", "partes": 0}
    antes, linhas_antes = _rotulos_da_pagina(tela), set(textos_da_pagina(tela))
    ponto = _ponto_na_pagina(tela, ROTULOS_DA_VISTA_DO_MAPA)
    d.click(*ponto)
    pausa(PASSO_DA_ESPERA)
    tela = d.dump_hierarchy()
    guardar_a_tela(d, os.path.join(pasta, f"link_{numero:02d}_menu.jpg"))
    depois = _rotulos_da_pagina(tela)
    ja_havia = {rotulo for rotulo, _ in antes}
    mapa["opcoes"] = [rotulo for rotulo, _ in depois if rotulo not in ja_havia][:10]
    if len([linha for linha in textos_da_pagina(tela) if linha not in linhas_antes]) >= LINHAS_DA_LISTA_DIRETA:
        mapa["vista"], mapa["opcoes"] = "lista", []
        return tela, mapa
    escolha = opcao_da_lista(antes, depois)
    if escolha:
        d.click(*escolha[1])
        pausa(PASSO_DA_ESPERA * 2)
        tela = d.dump_hierarchy()
        # A vista em lista vale com os tópicos em texto: pelo menos LINHAS_DA_LISTA linhas que a página não tinha.
        if len([linha for linha in textos_da_pagina(tela) if linha not in linhas_antes]) >= LINHAS_DA_LISTA:
            mapa["vista"] = "lista"
            return tela, mapa
    elif mapa["opcoes"]:
        # O menu aberto sem a lista fecha pelo mesmo botão que o abriu.
        ponto = _ponto_na_pagina(tela, ROTULOS_DA_VISTA_DO_MAPA)
        if ponto:
            d.click(*ponto)
            pausa(PASSO_DA_ESPERA)
            tela = d.dump_hierarchy()
    mapa["vista"] = "zoom"
    zoom = inicio = zoom_do_mapa(tela)
    # Sem o número do zoom na tela, não dá para saber onde parar: só uns poucos toques no menos.
    for _ in range(ZOOMS_DO_MAPA if inicio is not None else ZOOMS_SEM_O_NUMERO):
        ponto = _ponto_na_pagina(tela, ROTULOS_DO_MENOS_ZOOM)
        if not ponto or (zoom is not None and zoom <= ZOOM_DO_MAPA):
            break
        d.click(*ponto)
        pausa(1)
        tela = d.dump_hierarchy()
        novo = zoom_do_mapa(tela)
        if novo is not None and zoom is not None and novo >= zoom:
            break
        zoom = novo
    mapa["zoom"] = f"{inicio}% → {zoom}%" if inicio is not None and zoom is not None else ""
    partes = [("meio", ())] + list(ARRASTOS_DO_MAPA)
    for parte, arrastos in partes:
        if vigiar():
            break
        for x1, y1, x2, y2 in arrastos:
            d.swipe(x1, y1, x2, y2, SEGUNDOS_DO_ARRASTO_DO_MAPA)
            pausa(1)
        mapa["partes"] += 1
        _guardar_a_parte_do_mapa(d, os.path.join(pasta, f"link_{numero:02d}_mapa_{mapa['partes']:02d}.jpg"))
    return d.dump_hierarchy(), mapa


def _mapa_por_ler(tela, info):
    """O mapa mental na tela ainda por ler (P306 1), sem a propaganda do app por cima já vista na foto."""
    return info["mapa"] is None and not info.get("propaganda_por_cima") and mapa_mental_na_tela(tela)


def _ler_o_mapa_que_chegou(d, tela, pasta, numero, pausa, vigiar, info):
    """
    O mapa mental da página do link (P306 1), conferido a cada tela até ser lido: o site dele pode terminar de carregar
    depois da 1ª leitura (a aula 325 do curso 7, em 12/12/2026, com a tela de espera do site parada mais que a espera
    da página). Antes do 1º toque nele, a propaganda do app que só a foto mostra sai pelo Continuar dela
    (_tirar_a_propaganda_pela_foto); com ela ainda por cima, nada é tocado. (a tela, as telas a ler a partir desta: a
    lista rolando, TELAS_DO_MAPA, ou só esta, com os prints das partes; None sem o mapa lido agora)
    """
    if not _mapa_por_ler(tela, info):
        return tela, None
    tela = _tirar_a_propaganda_pela_foto(d, tela, pausa, info)
    if info.get("propaganda_por_cima"):
        return tela, None
    tela, info["mapa"] = _ler_o_mapa_mental(d, tela, pasta, numero, pausa, vigiar)
    return tela, TELAS_DO_MAPA if info["mapa"]["vista"] == "lista" else 1


def _textos_do_link(tela, app):
    """
    No Chrome, só o que é da página, nunca a barra do próprio Chrome ([] com a página sem texto à leitura da tela); em
    outro app, a tela dele.
    """
    if app == PACOTE_DO_CHROME:
        return textos_da_pagina(tela)
    return textos_da_tela(tela)


def _texto_pela_foto(imagem, tela):
    """
    O texto da página do link lido na foto da tela (a imagem inteira, no tamanho da tela), só da caixa da página (o
    WebView) quando ela vem, numa linha com MARCA_DA_FOTO na frente; [] sem texto que valha.
    """
    caixa = next((no["caixa"] for no in _nos(tela) if no["classe"] == "WebView"), None)
    pagina = imagem.crop(tuple(caixa)) if caixa else imagem
    with tempfile.TemporaryDirectory() as pasta:
        caminho = os.path.join(pasta, "pagina.png")
        pagina.save(caminho)
        texto = texto_da_tela(caminho)
    return [f"{MARCA_DA_FOTO} {texto}"] if texto else []


def _ler_a_tela_do_link(d, tela, app, foto, mapa, desenhado=False):
    """
    Os textos de uma tela da página do link e se a foto dela já foi guardada: no Chrome, a página sem nenhum texto à
    leitura da tela, e a desenhada (o documento do Google, DOCUMENTO_DESENHADO), têm a foto guardada aqui, e o texto
    vem dela (_texto_pela_foto). (os textos, True com a foto)
    """
    atuais = _textos_do_link(tela, app)
    if mapa:
        atuais = sem_os_botoes_do_mapa(atuais)
    if app != PACOTE_DO_CHROME or (atuais and not desenhado):
        return atuais, False
    return _texto_pela_foto(guardar_a_tela(d, foto), tela), True


def _sem_a_pagina_web(xml):
    """A tela sem a página da internet (o WebView): uma tela do próprio Chrome, como a lista de Transferências."""
    return not any(no["classe"] == "WebView" for no in _nos(xml))


def janela_do_baixar_de_novo(xml):
    """
    A janela "Baixar o arquivo novamente?" do Chrome na tela: {"baixar": o centro do Baixar dela ou None}; None sem
    ela. O Baixar é o botão positivo (ID_DO_CONTINUAR) com um dos ROTULOS_DO_BAIXAR_DE_NOVO.
    """
    nos = _nos(xml)
    if not any(TITULO_DO_BAIXAR_DE_NOVO.fullmatch(" ".join(no["texto"].split())) for no in nos):
        return None
    return {"baixar": next((_centro(no["caixa"]) for no in nos
                            if no["id"] == ID_DO_CONTINUAR and no["texto"].strip() in ROTULOS_DO_BAIXAR_DE_NOVO), None)}


def lista_de_transferencias(xml):
    """A lista de Transferências do próprio Chrome na frente: sem a página da internet e com o título dela."""
    nos = _nos(xml)
    return (not any(no["classe"] == "WebView" for no in nos)
            and any(" ".join(no["texto"].split()) in TITULOS_DAS_TRANSFERENCIAS for no in nos))


def _responder_o_baixar_de_novo(d, tela, pausa):
    """
    A janela "Baixar o arquivo novamente?", só com ela na tela, respondida pelo Baixar, tocado só com ela parada: o
    botão no mesmo lugar em duas leituras seguidas, ESPERA_DO_TOQUE_PARADO s uma da outra, até LEITURAS_DA_JANELA
    leituras. Sem o Baixar, ou sem ela parar, ela sai pela tecla voltar, sem escolher nada. (a tela, a resposta:
    "baixar", "voltar", ou "" sem a janela).
    """
    janela = janela_do_baixar_de_novo(tela)
    if not janela:
        return tela, ""
    parado = None
    for _ in range(LEITURAS_DA_JANELA):
        pausa(ESPERA_DO_TOQUE_PARADO)
        tela = d.dump_hierarchy()
        agora = janela_do_baixar_de_novo(tela)
        if not agora:
            # A janela saiu sozinha: nada a responder.
            return tela, ""
        if agora["baixar"] and agora["baixar"] == janela["baixar"]:
            parado = agora["baixar"]
            break
        janela = agora
    if parado:
        d.click(*parado)
    else:
        d.press("back")
    pausa(ESPERA_DO_CHROME)
    return d.dump_hierarchy(), "baixar" if parado else "voltar"


def _esperar_o_arquivo(d, pausa):
    """Um download começou depois da marca, em até ESPERA_DO_ARQUIVO_DO_LINK s? True assim que ele aparece."""
    for _ in range(max(1, ESPERA_DO_ARQUIVO_DO_LINK // PASSO_DA_ESPERA)):
        if baixando_depois_da_marca(d):
            return True
        pausa(PASSO_DA_ESPERA)
    return baixando_depois_da_marca(d)


def _guardar_a_foto_da_causa(d, caminho):
    """A foto da tela para a causa de um link sem o arquivo; sem ela, o link segue como antes."""
    try:
        guardar_a_tela(d, caminho)
    except Exception:
        pass


def _baixar_de_novo(d, endereco, tela, pausa, info, foto_da_janela, e_a_aula=pagina_da_aula_pronta):
    """
    O link de um arquivo que o Chrome já baixou antes: a janela "Baixar o arquivo novamente?" respondida pelo Baixar
    (_responder_o_baixar_de_novo), com a foto dela em foto_da_janela, e o arquivo esperado até
    ESPERA_DO_ARQUIVO_DO_LINK s. Sem o arquivo, o link é aberto de novo, até VEZES_DO_BAIXAR_DE_NOVO vezes, e só a
    janela dele é respondida. info: "de_novo" (True com a janela) e "respostas_de_novo" (cada resposta, em ordem).
    (a tela, o app, True com o arquivo chegando, False sem ele, None com o link aberto de novo sem a janela: segue
    como um link comum).
    """
    app = PACOTE_DO_CHROME
    for vez in range(VEZES_DO_BAIXAR_DE_NOVO):
        if vez:
            _saida(d, ["am", "start", "-a", "android.intent.action.VIEW", "-d", endereco, "-p", PACOTE_DO_CHROME])
            tela, app = _pagina_do_link_pronta(d, pausa, e_a_aula)
            if app != PACOTE_DO_CHROME or not janela_do_baixar_de_novo(tela):
                return tela, app, None
        if not vez:
            _guardar_a_foto_da_causa(d, foto_da_janela)
        tela, resposta = _responder_o_baixar_de_novo(d, tela, pausa)
        if resposta:
            info["de_novo"] = True
            info["respostas_de_novo"].append(resposta)
        if resposta != "baixar":
            break
        if _esperar_o_arquivo(d, pausa):
            return d.dump_hierarchy(), app_da_frente(d), True
    return tela, app, False


def _link_virou_download(d, tela):
    """
    O link só baixou um arquivo (SO_BAIXOU)? Um download começou depois da marca, e na frente não há página do link:
    só uma tela do próprio Chrome (a lista de Transferências) ou a aula. O documento que o Chrome abre numa guia
    (P346 2) é a página lida do link, e não conta.
    """
    if documento_aberto_na_frente(tela) or not (_sem_a_pagina_web(tela) or aula_na_frente(tela)):
        return False
    return baixando_depois_da_marca(d)


def _tirar_as_folhas_do_link(d, tela, pausa, info):
    """
    As janelas do próprio Chrome por cima da página do link saem pela tecla voltar, sem escolher nada, só com elas na
    tela, até FOLHAS_POR_LINK por link (info["folhas"] conta); a "Abrir PDF?" e a "Baixar o arquivo novamente?" têm as
    respostas delas. A tela.
    """
    while (info["folhas"] < FOLHAS_POR_LINK and folha_do_chrome_na_tela(tela) and not janela_do_abrir_pdf(tela)
           and not janela_do_baixar_de_novo(tela)):
        d.press("back")
        pausa(1)
        info["folhas"] += 1
        tela = d.dump_hierarchy()
    return tela


def _pagina_do_link_pronta(d, pausa, e_a_aula=pagina_da_aula_pronta):
    """
    Espera a página do link: outro app na frente, ou o Chrome com uma página que não é a da aula (e_a_aula; sem as abas do
    curso) e que parou de mudar, o mesmo texto em duas leituras seguidas, depois de ESPERA_MINIMA_DO_LINK s. O site que
    abre com uma tela de carregamento troca de texto alguns segundos depois de aparecer; a página sem texto nenhum (um
    desenho) espera até ESPERA_DO_LINK s. Uma janela do Chrome por cima (respondida depois) e o link que só baixou um
    arquivo (_link_virou_download) não esperam. (a tela, o app).
    """
    tela, app, antes = "", PACOTE_DO_CHROME, None
    for passo in range(1, max(1, ESPERA_DO_LINK // PASSO_DA_ESPERA) + 1):
        pausa(PASSO_DA_ESPERA)
        tela, app = d.dump_hierarchy(), app_da_frente(d)
        if app and app != PACOTE_DO_CHROME:
            break
        if folha_do_chrome_na_tela(tela) or _link_virou_download(d, tela):
            break
        if e_a_aula(tela) or pagina_em_branco(tela):
            antes = None
            continue
        agora = textos_da_pagina(tela)
        if agora and agora == antes and passo * PASSO_DA_ESPERA >= ESPERA_MINIMA_DO_LINK:
            break
        antes = agora
    return tela, app


def _voltar_da_pagina_do_link(d, pausa, e_a_aula=pagina_da_aula_pronta):
    """
    A aula de volta na frente: a tecla voltar fecha a guia do link (ou sai do app que ele abriu), até VOLTAS_DO_LINK
    vezes, conferindo a tela a cada uma, e o Chrome volta à frente. True com a página da aula (e_a_aula; as abas do curso).
    """
    for _ in range(VOLTAS_DO_LINK):
        d.press("back")
        pausa(ESPERA_DO_CHROME)
        if app_da_frente(d) != PACOTE_DO_CHROME:
            trazer_o_chrome(d, pausa)
        if app_da_frente(d) == PACOTE_DO_CHROME and e_a_aula(d.dump_hierarchy()):
            return True
    return False


def abrir_o_link(d, endereco, pasta, numero, pausa, vigiar, e_a_aula=None):
    """
    A página do link aberta numa guia nova do Chrome, pelo Android (o endereço nunca é escrito na barra da aula), e
    guardada para o Claude: as telas (link_NN_tela_MM.jpg) e os textos (link_NN.txt), rolando até TELAS_DO_LINK telas;
    o guia da aula, até o fim ou TELAS_DO_GUIA (GUIA_DA_AULA); o documento do Google, lido na foto de cada tela, até
    TELAS_DO_DOCUMENTO (DOCUMENTO_DESENHADO), e o resto dele o Claude lê pelo endereço. Na página, só o
    Fechar (ou o "Agora não" da propaganda do app) e o Aceitar dos avisos que a tampam são tocados (P305 1) e, no mapa
    mental, conferido a cada tela, o Continuar da propaganda do app que só a foto mostra e os botões do próprio mapa
    (_ler_o_mapa_que_chegou, P306 1); nada é escrito (pedido do Rafael de 26/11/2026:
    nunca dados de cartão ou pessoais, nunca a compra). O link que abre outro app (o endereço curto que leva a ele) fica
    com uma tela dele, sem rolar e sem toque. O que tocar é pausado, e o arquivo que o link baixar vem ao servidor, como o
    documento da aula. e_a_aula diz se uma tela é a da aula, para onde o robô volta: sem ele, a da plataforma de antes.
    {"telas", "linhas", "pela_foto", "app", "avisos", "fechados", "mapa", "documento", "voltou", "problema"}:
    pela_foto, as telas sem texto à leitura da tela, lidas na foto (MARCA_DA_FOTO); fechados, os rótulos tocados nos
    avisos; mapa, o que o mapa mental deu (None sem ele); propaganda_por_cima, só com a propaganda do app por cima do
    mapa, sem o Continuar (PROPAGANDA_POR_CIMA).
    """
    pronta = e_a_aula or pagina_da_aula_pronta
    na_frente = e_a_aula or aula_na_frente
    info = {"telas": 0, "linhas": 0, "pela_foto": 0, "app": "", "avisos": 0, "fechados": [], "mapa": None,
            "documento": None, "voltou": False, "problema": "", "folhas": 0, "baixou": False, "de_novo": False,
            "respostas_de_novo": [], "nao_veio": False, "parou_no_meio": 0}
    foto_da_janela = os.path.join(pasta, f"link_{numero:02d}_de_novo.jpg")
    foto_da_frente = os.path.join(pasta, f"link_{numero:02d}_frente.jpg")
    marcar_antes_de_baixar(d)
    _saida(d, ["am", "start", "-a", "android.intent.action.VIEW", "-d", endereco, "-p", PACOTE_DO_CHROME])
    tela, app = _pagina_do_link_pronta(d, pausa, pronta)
    if app == PACOTE_DO_CHROME and janela_do_baixar_de_novo(tela):
        tela, app, chegando = _baixar_de_novo(d, endereco, tela, pausa, info, foto_da_janela, pronta)
        # Respondida a janela sem o arquivo chegar, a tela da frente não é a página do link (NAO_VEIO).
        info["nao_veio"] = info["de_novo"] and chegando is False
        if app == PACOTE_DO_CHROME:
            tela, app = _pagina_do_link_pronta(d, pausa, pronta)
    if app == PACOTE_DO_CHROME and janela_do_abrir_pdf(tela) and _responder_o_abrir_pdf(d, tela, pausa):
        # O link que baixa um PDF: a janela respondida como o Rafael escolheu (P346 2), e o documento que o Chrome abre
        # é a página lida; a volta à aula fecha a guia dele com a do link.
        tela, app = _pagina_do_link_pronta(d, pausa, pronta)
    if app == PACOTE_DO_CHROME:
        tela = _tirar_as_folhas_do_link(d, tela, pausa, info)
        if info["folhas"]:
            # Sem a janela por cima, a página do link ainda pode estar carregando.
            tela, app = _pagina_do_link_pronta(d, pausa, pronta)
        # O link curto que acaba num dos NUNCA_ABERTOS: nada da página dele é lido nem fotografado.
        info["problema"] = (SEM_A_PAGINA_DO_LINK if nova_guia_na_frente(tela)
                            else nunca_aberto("https://" + re.sub(r"^https?://", "", texto_da_barra(tela) or "")))
    if app == PACOTE_DO_CHROME:
        info["baixou"] = _link_virou_download(d, tela)
        if not info["baixou"] and not info["nao_veio"] and lista_de_transferencias(tela):
            # A lista de Transferências na frente: o Chrome tomou o link por um download, que pode chegar tarde, e a
            # lista nunca é a página do link.
            info["baixou"] = _esperar_o_arquivo(d, pausa)
            info["nao_veio"] = not info["baixou"]
        if info["baixou"]:
            info["nao_veio"] = False
        if info["baixou"] or info["nao_veio"]:
            # O que fez o link parecer um download: a forma do que estava na pasta e o que estava na frente, com a
            # foto da tela, que só fica se nada chegar (ARQUIVOS_ANOTADOS).
            info["arquivos_vistos"] = formas_dos_arquivos(_arquivos_depois_da_marca(d))
            info["pagina_web"], info["aula_na_frente"] = not _sem_a_pagina_web(tela), na_frente(tela)
            _guardar_a_foto_da_causa(d, foto_da_frente)
    info["app"] = "chrome" if app == PACOTE_DO_CHROME else "outro app"
    desenhado = app == PACOTE_DO_CHROME and bool(DOCUMENTO_DESENHADO.match(endereco))
    guia = app == PACOTE_DO_CHROME and bool(GUIA_DA_AULA.match(endereco))
    if info["baixou"] or info["nao_veio"] or info["problema"]:
        telas = 0
    elif desenhado:
        telas = TELAS_DO_DOCUMENTO
    elif guia:
        telas = TELAS_DO_GUIA
    elif app == PACOTE_DO_CHROME and not CURTO_DO_YOUTUBE.match(endereco):
        telas = TELAS_DO_LINK
    else:
        telas = 1
    if app == PACOTE_DO_CHROME and not info["baixou"] and not info["nao_veio"] and not info["problema"]:
        tela, info["fechados"] = _fechar_os_avisos(d, tela, pausa)
        info["avisos"] = len(info["fechados"])
    textos, anterior, chegou_ao_fim, tela_numero, mapa_esperado = [], None, False, 0, False
    while tela_numero < telas:
        tela_numero += 1
        porque = vigiar()
        if porque:
            info["problema"] = porque
            break
        if app == PACOTE_DO_CHROME:
            tela = _tirar_as_folhas_do_link(d, tela, pausa, info)
            # O mapa mental, conferido a cada tela (P306 1). Na lista, o texto dos tópicos é lido rolando, a partir
            # desta tela; com o zoom, os prints das partes já são o mapa, e esta é a última tela.
            tela, faltam = _ler_o_mapa_que_chegou(d, tela, pasta, numero, pausa, vigiar, info)
            if faltam:
                telas = tela_numero - 1 + faltam
        foto = os.path.join(pasta, f"link_{numero:02d}_tela_{tela_numero:02d}.jpg")
        atuais, pela_foto = _ler_a_tela_do_link(d, tela, app, foto, info["mapa"], desenhado)
        if atuais == anterior:
            # A rolagem não mudou nada: o fim da página ou o site ainda carregando; uma leitura a mais decide.
            pausa(PASSO_DA_ESPERA)
            tela = d.dump_hierarchy()
            if app == PACOTE_DO_CHROME and not mapa_esperado and _mapa_por_ler(tela, info):
                # O mapa mental que acabou de carregar (a aula 325 do curso 7, 12/12/2026): esta tela de novo, com
                # ele, uma vez só.
                mapa_esperado = True
                if pela_foto:
                    os.remove(foto)
                tela_numero -= 1
                continue
            atuais, pela_foto = _ler_a_tela_do_link(d, tela, app, foto, info["mapa"], desenhado)
            if atuais == anterior:
                # A tela parada só é o fim da página depois de o dedo tentar de novo, noutro lugar (DEDO_DE_NOVO).
                rolar_a_pagina(d, sem_embalo=desenhado, dedo=DEDO_DE_NOVO)
                pausa(PASSO_DA_ESPERA)
                tela = d.dump_hierarchy()
                atuais, pela_foto = _ler_a_tela_do_link(d, tela, app, foto, info["mapa"], desenhado)
                info["parou_no_meio"] += atuais != anterior
            if atuais == anterior:
                if pela_foto:
                    os.remove(foto)
                chegou_ao_fim = True
                break
        textos = juntar_os_textos(textos, atuais)
        if not pela_foto:
            guardar_a_tela(d, foto)
        info["telas"] += 1
        info["pela_foto"] += pela_foto
        anterior = atuais
        if app != PACOTE_DO_CHROME or tela_numero == telas:
            break
        # No documento, o dedo para antes de sair da tela: o embalo passaria direto por um pedaço do texto.
        rolar_a_pagina(d, sem_embalo=desenhado)
        pausa(ESPERA_DA_ROLAGEM)
        tela = d.dump_hierarchy()
    if not chegou_ao_fim and not info["problema"] and info["telas"] >= telas:
        if desenhado:
            info["pelo_endereco"] = True
        elif guia:
            info["no_limite"] = True
        elif telas == TELAS_DO_LINK and not info["mapa"]:
            info["continua"] = True
    pausar_o_que_toca(d, pausa)
    if info["baixou"] or baixados_depois_da_marca(d):
        # O link que só baixou espera o arquivo terminar de chegar (trazer_o_baixado), para nada ficar no celular.
        nome, tamanho, porque = trazer_o_baixado(d, pasta, f"link_{numero:02d}", pausa)
        info["documento"] = {"nome": nome or "", "bytes": tamanho}
        if porque == GRANDE_DEMAIS:
            info["documento"]["grande_demais"] = True
        elif porque:
            info["documento"]["porque"] = porque
    if (info.get("documento") or {}).get("nome"):
        # O arquivo chegou (também o que veio tarde, depois do NAO_VEIO: o link só baixou), e as fotos da janela e da
        # frente (a lista de Transferências do Chrome) não servem à causa.
        if info["nao_veio"]:
            info["nao_veio"], info["baixou"] = False, True
        for foto in (foto_da_janela, foto_da_frente):
            if os.path.exists(foto):
                os.remove(foto)
    with open(os.path.join(pasta, f"link_{numero:02d}.txt"), "w", encoding="utf-8") as saida:
        marca = SO_BAIXOU if info["baixou"] else NAO_VEIO if info["nao_veio"] else None
        saida.write(sem_a_chave_de_acesso(endereco) + "\n\n" + "\n".join([f"[{marca}]"] if marca else textos) + "\n")
    info["linhas"] = len(textos)
    if ((info["baixou"] or info["nao_veio"]) and app_da_frente(d) == PACOTE_DO_CHROME
            and na_frente(d.dump_hierarchy())):
        # O link que só baixou (ou cujo arquivo não veio) e deixou a aula na frente: a tecla voltar voltaria a página
        # da aula.
        info["voltou"] = True
    else:
        info["voltou"] = _voltar_da_pagina_do_link(d, pausa, pronta)
    if not info["voltou"] and not info["problema"]:
        info["problema"] = NAO_VOLTOU
    return info


def nunca_aberto(endereco):
    """O porquê de o link nunca ser aberto (NUNCA_ABERTOS), ou ""."""
    return next((porque for forma, porque in NUNCA_ABERTOS if forma.match(endereco or "")), "")


def resumo_do_link(item):
    """O que o link deu, em palavras fixas e números (o texto da aula e o registro)."""
    if item.get("problema") in (SEM_O_MENU, NAO_E_PAGINA, LINK_QUEBRADO, *(porque for _forma, porque in NUNCA_ABERTOS)):
        return item["problema"]
    if item.get("ja_lido"):
        return ja_lido_em_palavras(item["ja_lido"])
    partes = [f"{item.get('telas', 0)} tela(s)", f"{item.get('linhas', 0)} linha(s)"]
    if item.get("pela_foto"):
        partes.append(f"texto lido na foto em {item['pela_foto']} tela(s)")
    if item.get("no_limite"):
        partes.append(f"parou no limite de {item.get('telas', 0)} telas, sem chegar ao fim")
    if item.get("pelo_endereco"):
        partes.append("o documento inteiro, o Claude lê pelo endereço")
    if item.get("continua"):
        partes.append("a página pode continuar depois da última tela")
    if item.get("parou_no_meio"):
        partes.append(f"parou no meio {item['parou_no_meio']} vez(es), e o dedo noutro lugar a fez seguir")
    if item.get("app") == "outro app":
        partes.append("abriu outro app")
    if item.get("de_novo"):
        partes.append(PEDIU_DE_NOVO)
        respostas = item.get("respostas_de_novo") or []
        if respostas.count("baixar") > 1:
            partes.append(f"Baixar tocado {respostas.count('baixar')} vezes")
        if "voltar" in respostas:
            partes.append("a janela saiu pela tecla voltar, sem o Baixar parado")
    if item.get("baixou"):
        partes.append(SO_BAIXOU)
    if item.get("nao_veio"):
        partes.append(NAO_VEIO)
    if item.get("folhas"):
        partes.append(f"{item['folhas']} janela(s) do Chrome fechada(s) pela tecla voltar")
    if item.get("avisos"):
        partes.append(f"{item['avisos']} aviso(s) fechado(s)")
    mapa = item.get("mapa") or {}
    if mapa.get("vista") == "lista":
        partes.append("mapa mental na vista em lista")
    elif mapa.get("vista") == "zoom":
        partes.append(f"mapa mental em {mapa.get('partes', 0)} parte(s)"
                      + (f", zoom {mapa['zoom']}" if mapa.get("zoom") else ""))
    if item.get("propaganda_por_cima"):
        partes.append(PROPAGANDA_POR_CIMA)
    if item.get("documento"):
        partes.append(f"arquivo de {item['documento'].get('bytes', 0) // 1024} KB"
                      + (", grande demais, só anotado" if item["documento"].get("grande_demais") else "")
                      + (f" ({item['documento']['porque']})" if item["documento"].get("porque") else ""))
    if item.get("arquivos_vistos") is not None:
        partes.append(formas_em_palavras(item["arquivos_vistos"])
                      + ("" if item.get("pagina_web") else ", sem a página na frente")
                      + (", com a aula na frente" if item.get("aula_na_frente") else ""))
    if item.get("problema"):
        partes.append(item["problema"])
    return ", ".join(partes)


# O link já lido inteiro noutra aula não é lido de novo (30/11/2026): cada aula "Dia N" de um curso leva ao mesmo
# documento da semana, lido na foto em mais de uma hora, e a mesma leitura se repetia a cada dia. O banco guarda só a
# marca (SHA-1) do endereço, a aula que o leu, quando e quantas telas, nunca o endereço; o link_NN.txt da aula seguinte
# diz em que aula o texto está, e o Claude o acha no pacote dela. Só vale a leitura que chegou ao fim (_lido_inteiro),
# guardada depois da aula guardada inteira (a pasta pela metade sai, e a leitura dela junto), por até
# DIAS_DO_LINK_LIDO dias. A aula mandada refazer lê os links dela de novo (conferir_as_aulas), e a aula 0 do curso 0
# (os testes de dia) lê todos, sem a memória.
CHAVE_DOS_LINKS_LIDOS = "curso_links_lidos"
DIAS_DO_LINK_LIDO = 7
LINKS_LIDOS_GUARDADOS = 500
JA_LIDO = "já lido na aula {curso}:{aula}, em {quando} ({telas} tela(s)), não lido de novo"


# A chave de acesso que alguns sites põem no próprio endereço do arquivo (o anexo da aula 6 do curso 9, em 01/01/2027, veio com
# duas): ela é da conta do Rafael, muda a cada entrada e não diz nada da página. O Chrome abre o endereço inteiro, mas a chave não
# vai a nenhum arquivo da aula nem conta na marca do link.
PARAMETRO_COM_CHAVE = re.compile(r"(?:^|[_.-])(?:access|auth|credential|jwt|key|password|policy|secret|senha|sig|signature|token)s?$"
                                 r"|token|apikey", re.I)


def sem_a_chave_de_acesso(endereco):
    """O endereço como vai para os arquivos da aula: o valor de cada parâmetro que é uma chave de acesso vira "…"."""
    return re.sub(r"(?<=[?&#])([^=&#?\s]+)=([^&#\s]*)",
                  lambda achado: f"{achado.group(1)}=…" if PARAMETRO_COM_CHAVE.search(achado.group(1)) else achado.group(),
                  endereco or "")


def marca_do_link(endereco):
    """
    A marca (SHA-1) do endereço do link, sem o que não muda a página: os espaços em volta, a caixa do esquema e do
    site, o "usp" do compartilhar do Google, o /edit, /view ou /preview do documento do Google e, no documento de
    texto do Google, a aba ("tab"): no Chrome do celular, o documento abre inteiro com qualquer aba (as aulas "Dia N"
    do curso 5 levam ao mesmo documento, cada uma com a sua aba, e as leituras de 30/11/2026 deram o mesmo texto, com
    as mesmas 121 telas); e a chave de acesso (PARAMETRO_COM_CHAVE).
    """
    partes = urllib.parse.urlsplit((endereco or "").strip())
    site, caminho = partes.netloc.lower(), partes.path
    fora = {"usp"}
    if site == "docs.google.com":
        caminho = re.sub(r"(/d/[^/]+)/(?:edit|view|preview)/?$", r"\1", caminho)
        if caminho.startswith("/document/"):
            fora.add("tab")
    consulta = urllib.parse.urlencode([(chave, valor) for chave, valor in
                                       urllib.parse.parse_qsl(partes.query, keep_blank_values=True)
                                       if chave not in fora and not PARAMETRO_COM_CHAVE.search(chave)])
    normal = urllib.parse.urlunsplit((partes.scheme.lower(), site, caminho, consulta, partes.fragment))
    return hashlib.sha1(normal.encode("utf-8")).hexdigest()


def links_lidos(agora=None):
    """As leituras de link que ainda valem: {marca: {"curso", "aula", "em", "telas", "linhas", "ate_o_fim"}}."""
    limite = _texto(_agora(agora) - timedelta(days=DIAS_DO_LINK_LIDO))
    return {marca: lido for marca, lido in (db.ler_config(CHAVE_DOS_LINKS_LIDOS, {}) or {}).items()
            if isinstance(lido, dict) and str(lido.get("em", "")) >= limite}


def ja_lido_em_palavras(lido):
    """Onde está o texto do link já lido, em palavras fixas e números (o link_NN.txt, o texto da aula e o registro)."""
    try:
        quando = datetime.strptime(str(lido.get("em", "")), "%Y-%m-%d %H:%M:%S").strftime("%d/%m às %H:%M")
    except ValueError:
        quando = "?"
    return JA_LIDO.format(curso=lido.get("curso", "?"), aula=lido.get("aula", "?"), quando=quando,
                          telas=lido.get("telas", 0))


def _lido_inteiro(item):
    """
    A leitura do link chegou ao fim: abriu (ou só baixou um arquivo, que veio ao servidor), voltou à aula, sem problema,
    sem parar no limite das telas e sem a propaganda do app por cima do mapa mental (PROPAGANDA_POR_CIMA).
    """
    baixado = bool(item.get("baixou") and (item.get("documento") or {}).get("nome"))
    return bool(item.get("endereco") and (item.get("telas") or baixado) and item.get("voltou")
                and not item.get("problema") and not item.get("no_limite") and not item.get("ja_lido")
                and not item.get("propaganda_por_cima"))


def guardar_os_links_lidos(pasta, curso, numero, agora=None):
    """
    Os links que a aula guardada inteira leu até o fim (o links.json da pasta dela) entram na memória dos links lidos,
    com a hora da pasta, para as aulas seguintes não os lerem de novo. Saem os que passaram de DIAS_DO_LINK_LIDO dias
    e, acima de LINKS_LIDOS_GUARDADOS, os mais velhos. Devolve quantos entraram.
    """
    try:
        with open(os.path.join(pasta, "links.json"), encoding="utf-8") as entrada:
            itens = json.load(entrada)
    except (OSError, ValueError):
        return 0
    momento = _agora(agora)
    novos = {marca_do_link(item["endereco"]): {"curso": int(curso), "aula": int(numero), "em": _texto(momento),
                                                "telas": int(item.get("telas") or 0),
                                                "linhas": int(item.get("linhas") or 0),
                                                "ate_o_fim": not item.get("continua")}
             for item in itens if isinstance(item, dict) and _lido_inteiro(item)}
    if not novos:
        return 0
    limite = _texto(momento - timedelta(days=DIAS_DO_LINK_LIDO))

    def mudar(dados):
        for marca in [marca for marca, lido in dados.items()
                      if not isinstance(lido, dict) or str(lido.get("em", "")) < limite]:
            dados.pop(marca)
        dados.update(novos)
        for marca in sorted(dados, key=lambda marca: str(dados[marca].get("em", "")))[:-LINKS_LIDOS_GUARDADOS]:
            dados.pop(marca)
    db.atualizar_config(CHAVE_DOS_LINKS_LIDOS, mudar)
    return len(novos)


def esquecer_os_links_lidos(posicao, numeros):
    """As leituras das aulas mandadas refazer saem da memória: elas leem os links de novo. Devolve quantas saíram."""
    numeros = {int(numero) for numero in numeros}

    def mudar(dados):
        saem = [marca for marca, lido in dados.items() if isinstance(lido, dict)
                and lido.get("curso") == int(posicao) and lido.get("aula") in numeros]
        for marca in saem:
            dados.pop(marca)
        return len(saem)
    return db.atualizar_config(CHAVE_DOS_LINKS_LIDOS, mudar) or 0


def _anotar_o_link_ja_lido(pasta, numero, endereco, lido):
    """O link_NN.txt do link já lido inteiro noutra aula: o endereço e em que aula o texto dele está."""
    with open(os.path.join(pasta, f"link_{numero:02d}.txt"), "w", encoding="utf-8") as saida:
        saida.write(f"{sem_a_chave_de_acesso(endereco)}\n\nO mesmo link: {ja_lido_em_palavras(lido)}; o texto dele está no pacote daquela "
                    "aula.\n")


def _abrir_os_links(d, pasta, achados, pausa, vigiar, memoria=False, e_a_aula=None):
    """
    Cada endereço achado na aula aberto uma vez (abrir_o_link), na ordem da página, até LINKS_POR_AULA; o que não é
    uma página da internet (um e-mail, um telefone) e o que pede algo à conta do Rafael (nunca_aberto: o convite de
    grupo, a conversa, o formulário) só ficam anotados. A aula que não volta depois de um link não para os
    outros (cada um abre pelo endereço; a noite abre a aula de novo pela lista). Para quando vigiar() diz o porquê. Com
    memoria=True, o link já lido noutra aula (links_lidos) não abre: o link_NN.txt diz onde o texto está; o guia da
    aula só com a leitura que chegou ao fim. (os links com o que cada um deu, o porquê de parar ou "").
    """
    vistos, resultado = set(), []
    lidos = links_lidos() if memoria else {}

    def ja_lido(endereco):
        lido = lidos.get(marca_do_link(endereco))
        return lido if lido and (lido.get("ate_o_fim") or not GUIA_DA_AULA.match(endereco)) else None
    for texto, endereco in achados:
        if endereco in vistos or len(resultado) >= LINKS_POR_AULA:
            continue
        vistos.add(endereco)
        porque = vigiar()
        if porque:
            return resultado, porque
        item = {"texto": texto, "endereco": sem_a_chave_de_acesso(endereco)}
        if not endereco:
            item["problema"] = SEM_O_MENU
        elif not endereco.lower().startswith(ESQUEMAS_ABERTOS):
            item["problema"] = NAO_E_PAGINA
        elif not endereco_de_site(endereco):
            item["problema"] = LINK_QUEBRADO
        elif nunca_aberto(endereco):
            item["problema"] = nunca_aberto(endereco)
        elif ja_lido(endereco):
            item["ja_lido"] = ja_lido(endereco)
            _anotar_o_link_ja_lido(pasta, len(resultado) + 1, endereco, item["ja_lido"])
        else:
            item.update(abrir_o_link(d, endereco, pasta, len(resultado) + 1, pausa, vigiar, e_a_aula))
        resultado.append(item)
        if item.get("problema") in PARADAS_DA_AULA:
            return resultado, item["problema"]
    return resultado, ""


# Os links de dentro do documento da aula (o PDF que o Baixar do site trouxe ao servidor), abertos como os da página,
# só para ver (abrir_o_link; os pedidos do Rafael de 23/11/2026, "todo link ou qualquer outra coisa que estiver nas
# aulas", e de 28/11/2026, ver também os materiais escondidos): o documento de uma aula pode só levar a outro, e o
# link dele ficava só anotado (pacote de 29/11/2026, 10:13). O endereço sai do próprio arquivo, no servidor: a ação
# de link de cada um (/URI), também nos trechos comprimidos do PDF (até MAIOR_TRECHO_DO_PDF cada). O que o documento
# abre é lido e guardado como o link da página; nada nele é tocado. O endereço quebrado (um "http://d/..." que não
# leva a site nenhum, ao lado do link bom do mesmo documento) fica só anotado no texto, sem abrir uma página de erro.
ROTULO_DO_LINK_DO_DOCUMENTO = "link do documento"
ENDERECO_QUEBRADO = " [endereço quebrado no documento: não leva a um site, não foi aberto]"
URI_DO_PDF = re.compile(rb"/URI\s*(?:\(((?:\\.|[^\\)])*)\)|<([0-9A-Fa-f\s]*)>)")
TRECHO_DO_PDF = re.compile(rb"stream\r?\n(.*?)endstream", re.S)
MAIOR_TRECHO_DO_PDF = 8 * 1024 * 1024
ESCAPES_DO_PDF = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}


def _texto_do_pdf(cru, hexa=False):
    """O texto de uma cadeia do PDF: a escrita entre parênteses, com os escapes (\\n, \\( e o octal), ou a em
    hexadecimal (hexa); com a marca do UTF-16 no começo, em UTF-16."""
    if hexa:
        try:
            dados = bytes.fromhex(re.sub(rb"\s", b"", cru).decode("ascii"))
        except ValueError:
            return ""
    else:
        dados, vez = bytearray(), 0
        while vez < len(cru):
            letra = cru[vez:vez + 1]
            if letra != b"\\" or vez + 1 >= len(cru):
                dados += letra
                vez += 1
                continue
            octal = re.match(rb"[0-7]{1,3}", cru[vez + 1:vez + 4])
            if octal:
                dados.append(int(octal.group(), 8) & 0xFF)
                vez += 1 + len(octal.group())
                continue
            seguinte = cru[vez + 1:vez + 2]
            dados += b"" if seguinte in (b"\r", b"\n") else ESCAPES_DO_PDF.get(seguinte, seguinte)
            vez += 2
        dados = bytes(dados)
    if dados.startswith(b"\xfe\xff"):
        return dados[2:].decode("utf-16-be", "ignore").strip()
    return dados.decode("latin-1").strip()


def links_do_documento(caminho):
    """
    Os endereços dos links do documento da aula (o PDF baixado), na ordem do arquivo e sem repetir: a ação de link de
    cada um (/URI), também nos trechos comprimidos. [] sem eles, sem o arquivo ou com outro tipo de arquivo.
    """
    try:
        with open(caminho, "rb") as arquivo:
            dados = arquivo.read()
    except OSError:
        return []
    if not dados.startswith(b"%PDF"):
        return []
    trechos = [dados]
    for achado in TRECHO_DO_PDF.finditer(dados):
        try:
            trechos.append(zlib.decompressobj().decompress(achado.group(1), MAIOR_TRECHO_DO_PDF))
        except zlib.error:
            continue
    enderecos = []
    for trecho in trechos:
        for achado in URI_DO_PDF.finditer(trecho):
            endereco = (_texto_do_pdf(achado.group(2), hexa=True) if achado.group(2) is not None
                        else _texto_do_pdf(achado.group(1)))
            if endereco and endereco not in enderecos:
                enderecos.append(endereco)
    return enderecos


def endereco_de_site(endereco):
    """O endereço que abre uma página: http ou https e o nome do site com ponto (o quebrado, como "http://d/...", não
    leva a site nenhum)."""
    try:
        partes = urllib.parse.urlsplit(endereco)
        return partes.scheme in ("http", "https") and "." in (partes.hostname or "")
    except ValueError:
        return False


def _botao_da_aula(xml, rotulo):
    # Só o botão à vista: o escondido embaixo da caixa que rola por dentro vem com a caixa em cima de outra coisa.
    return next((_centro(no["caixa"]) for no in _nos_da_aula_a_vista(xml)
                 if no["clicavel"] and rotulo in (no["texto"], no["descricao"])), None)


def botao_de_baixar(xml):
    """O centro do Baixar do leitor de PDF da aula, o botão do próprio site (P288 3); None sem ele na tela."""
    return _botao_da_aula(xml, ROTULO_DO_BAIXAR)


def botao_do_ver_mais(xml):
    """O centro do "Ver mais" do texto da aula; None sem ele na tela."""
    return _botao_da_aula(xml, ROTULO_DO_VER_MAIS)


def _fim_da_pagina(xml):
    """O pé da página na tela: o alto da barra de baixo do Chrome, quando ela está à vista; sem ela, o pé da tela."""
    return min((no["caixa"][1] for no in _nos(xml) if no["id"] == ID_DA_BARRA_DE_BAIXO), default=BAIXO_DA_TELA)


def _bolha_do_chat(xml):
    """
    O lugar da bolha do chat do site na tela. Com a barra de baixo do Chrome à vista, a bolha sobe com o pé da página, e
    o lugar cresce para cima pela altura da barra (a bolha fica em algum ponto dele).
    """
    x1, y1, x2, y2 = BOLHA_DO_CHAT
    return x1, y1 - (BAIXO_DA_TELA - _fim_da_pagina(xml)), x2, y2


def _topo_do_proximo(xml):
    return next((no["caixa"][1] for no in _nos(xml) if no["clicavel"] and no["texto"].startswith(ROTULO_DO_PROXIMO)),
                _fim_da_pagina(xml))


def _livre_para_tocar(xml, ponto):
    """O ponto está na página, longe do Próximo, da bolha do chat e das barras do Chrome?"""
    x, y = ponto
    topo = 300 if texto_da_barra(xml) is not None else 0
    x1, y1, x2, y2 = _bolha_do_chat(xml)
    return topo < y < _topo_do_proximo(xml) and not (x1 <= x <= x2 and y1 <= y <= y2)


def abas_na_tela(xml):
    """As abas (Módulos...) à vista, acima do Próximo: o texto da aula, acima delas, já passou pela tela."""
    limite = _topo_do_proximo(xml)
    return any(no["id"].endswith(ID_DAS_ABAS) and no["caixa"][1] < limite for no in _nos(xml))


def aviso_do_chrome(xml):
    """Um aviso do próprio Chrome na tela (o do download, com o Abrir), que pode estar em cima do Próximo?"""
    for no in _nos(xml):
        if no["texto"] or no["descricao"] or no["clicavel"]:
            if any(parte in no["id"] for parte in AVISOS_DO_CHROME) and "webkit" not in no["classe"].lower():
                return True
    return False


def esperar_o_aviso_sair(d, pausa):
    """Espera o aviso do Chrome sair sozinho (até ESPERA_DO_AVISO s), sem tocar nele. A tela, com ou sem ele."""
    tela = _fechar_a_folha_do_chrome(d, pausa)
    for _ in range(ESPERA_DO_AVISO // PASSO_DA_ESPERA):
        if not aviso_do_chrome(tela):
            break
        pausa(PASSO_DA_ESPERA)
        tela = _fechar_a_folha_do_chrome(d, pausa)
    return tela


# A tela seguinte da página da aula pode começar com o título dela, preso no alto (o teste de dia de 23/11/2026), e a
# parte em comum com a tela anterior só vem depois dele: até LINHAS_PRESAS_NO_ALTO linhas do começo da tela nova são
# puladas na procura, e, com alguma pulada, a parte em comum precisa de MINIMO_EM_COMUM linhas (um "•" solto, igual em
# muitos lugares da página, não vale como a parte em comum e não engole o texto novo).
LINHAS_PRESAS_NO_ALTO = 2
MINIMO_EM_COMUM = 3


def juntar_os_textos(textos, novos):
    """
    Os textos da tela seguinte depois dos da anterior, sem repetir o pedaço que as duas mostram nem as linhas presas no
    alto da página que a tela nova repete antes dele.
    """
    for pulados in range(min(LINHAS_PRESAS_NO_ALTO, len(novos)) + 1):
        resto = novos[pulados:]
        minimo = MINIMO_EM_COMUM if pulados else 1
        for tamanho in range(min(len(textos), len(resto)), minimo - 1, -1):
            if textos[-tamanho:] == resto[:tamanho]:
                return textos + resto[tamanho:]
    return textos + novos


def juntar_depois_do_alto(textos, novos):
    """
    juntar_os_textos depois do começo que as duas leituras têm igual: o alto da página (o nome do curso, o andamento, o
    título da aula) continua na leitura enquanto a caixa da descrição rola por dentro, e o começo da caixa pode sair
    dela (o Chrome dá o texto só até um tanto longe da tela). Só o que vem depois desse começo é juntado: a leitura da
    caixa rolada não repete o alto nem o pedaço que as duas mostram.
    """
    comum = 0
    while comum < min(len(textos), len(novos)) and textos[comum] == novos[comum]:
        comum += 1
    if comum == len(novos):
        return textos
    return textos[:comum] + juntar_os_textos(textos[comum:], novos[comum:])


def guardar_a_tela(d, caminho):
    """
    A tela do celular em JPEG, com o lado maior em LADO_DA_TELA (o pacote ao Claude tem até 40 MB). Devolve a imagem
    inteira, no tamanho da tela, para quem ainda a lê (_texto_pela_foto).
    """
    imagem = d.screenshot().convert("RGB")
    menor = imagem.copy()
    menor.thumbnail((LADO_DA_TELA, LADO_DA_TELA))
    menor.save(caminho, "JPEG", quality=QUALIDADE_DA_TELA)
    return imagem


def rolar_a_pagina(d, sem_embalo=False, dedo=(540, 1800, 900)):
    """
    A página da aula uma tela para baixo, pelo meio, longe do Próximo e da bolha do chat. sem_embalo: o dedo para
    antes de sair da tela (arrastar_sem_embalo), e a página anda só o arrasto: na leitura da aula e dos comentários,
    nada passa direto pela tela (um link, um "Ver mais"). dedo: a coluna do arrasto, de onde e até onde.
    """
    x, de, ate = dedo
    if sem_embalo:
        arrastar_sem_embalo(d, x, de, ate, 0.4)
    else:
        d.swipe(x, de, x, ate, 0.4)


def _baixar_o_documento(d, ponto, pasta, pausa):
    """
    O documento pelo Baixar do site, trazido ao servidor: ({"nome", "bytes", "aberto"} ou None, o porquê de não vir).
    aberto: o que houve com o documento que o Chrome abre depois de baixado (P346 2), em palavras fixas; a guia dele
    fecha antes de o arquivo sair do celular, e a que não fecha fica nos casos, para o Claude ver a tela.
    """
    marcar_antes_de_baixar(d)
    d.click(*ponto)
    abertos = []
    nome, tamanho, porque = trazer_o_baixado(
        d, pasta, 1, pausa, antes_de_apagar=lambda: abertos.append(_fechar_o_documento_aberto(d, pausa)))
    tela, aberto = abertos[0] if abertos else ("", "")
    # A guia que não fechou, ou uma tela que não é a da aula sem a guia reconhecida: a tela vai aos casos.
    if aberto == PDF_NAO_FECHOU or (aberto == PDF_NAO_ABRIU and not aula_na_frente(tela)):
        guardar_o_caso(d, aberto, "documento aberto", "fechar a guia do documento")
    if nome:
        return {"nome": nome, "bytes": tamanho, "aberto": aberto}, ""
    if porque == GRANDE_DEMAIS:
        return {"nome": "", "bytes": tamanho, "grande_demais": True, "aberto": aberto}, ""
    return None, porque


PAGINA_VAZIA = "a página da aula não mostrou texto nem documento"
LINK_FORA_DA_TELA = " (não ficou à vista para o dedo: sem o endereço, não foi aberto)"

# A aula de slides (o teste de dia de 23/11/2026, a 3ª aula do curso 5): um carrossel de imagens, com o Anterior e o
# Próximo dele (sem os dois pontos, que são da barra da aula seguinte) e as miniaturas embaixo. Cada imagem vai
# inteira, recortada da tela, como um aluno passando os slides (pedidos do Rafael de 23/11/2026, às 08:44 e às 09:12).
ROTULO_DA_IMAGEM = "Imagem da aula"
ROTULO_DO_PROXIMO_DO_CARROSSEL = "Próximo"
SLIDES_DA_AULA = 80
ESPERA_DO_SLIDE = 2
QUALIDADE_DO_SLIDE = 85
# Numa cópia pequena em cinza, o ponto que muda mais que DIFERENCA_DO_PONTO (de 0 a 255) mudou; a imagem com menos
# de PONTOS_DIFERENTES pontos mudados é a mesma (o fim do carrossel, ou a volta ao 1º slide). Uma palavra nova num
# slide muda dezenas de pontos; o ruído entre dois prints da mesma imagem, nenhum.
TAMANHO_DA_COMPARACAO = (96, 54)
DIFERENCA_DO_PONTO = 24
PONTOS_DIFERENTES = 12


def carrossel_na_tela(xml):
    """
    A caixa da imagem da aula à vista (a maior) e o centro do Próximo do carrossel; (None, None) sem um carrossel na
    tela. O Próximo do carrossel é só "Próximo": o da barra da aula seguinte tem os dois pontos e nunca é tocado aqui.
    """
    nos = _nos_da_aula(xml)
    imagens = [no["caixa"] for no in nos if no["descricao"] == ROTULO_DA_IMAGEM]
    botao = next((_centro(no["caixa"]) for no in nos
                  if no["clicavel"] and ROTULO_DO_PROXIMO_DO_CARROSSEL in (no["texto"], no["descricao"])), None)
    if not imagens or not botao:
        return None, None
    return max(imagens, key=lambda caixa: (caixa[2] - caixa[0]) * (caixa[3] - caixa[1])), botao


def mesma_imagem(uma, outra):
    """As duas imagens são o mesmo slide? Pelos pontos que mudam, numa cópia pequena em cinza."""
    from PIL import ImageChops
    uma = uma.convert("L").resize(TAMANHO_DA_COMPARACAO)
    outra = outra.convert("L").resize(TAMANHO_DA_COMPARACAO)
    diferenca = ImageChops.difference(uma, outra)
    return sum(diferenca.histogram()[DIFERENCA_DO_PONTO + 1:]) < PONTOS_DIFERENTES


def _passar_os_slides(d, pasta, pausa, vigiar, caixa):
    """
    Os slides do carrossel da aula, um a um pelo Próximo dele, cada um recortado da tela (slide_NN.jpg) no tamanho
    em que aparece, até o último: o que não muda depois do toque (conferido duas vezes, para o slide que ainda
    desliza) ou o que volta ao 1º. (quantos, o porquê de parar ou "").
    """
    primeiro = anterior = None
    slides = 0
    for _ in range(SLIDES_DA_AULA):
        porque = vigiar()
        if porque:
            return slides, porque
        imagem = d.screenshot().convert("RGB").crop(caixa)
        if anterior is not None and mesma_imagem(imagem, anterior):
            pausa(ESPERA_DO_SLIDE)
            imagem = d.screenshot().convert("RGB").crop(caixa)
        if anterior is not None and (mesma_imagem(imagem, anterior) or mesma_imagem(imagem, primeiro)):
            break
        slides += 1
        imagem.save(os.path.join(pasta, f"slide_{slides:02d}.jpg"), "JPEG", quality=QUALIDADE_DO_SLIDE)
        if primeiro is None:
            primeiro = imagem
        anterior = imagem
        tela = d.dump_hierarchy()
        _caixa, botao = carrossel_na_tela(tela)
        if not botao or not _livre_para_tocar(tela, botao):
            break
        d.click(*botao)
        pausa(ESPERA_DO_SLIDE)
    return slides, ""


def _ler_a_aula(d, pasta, pausa, vigiar, rolagem=None, memoria=False):
    """
    As telas, os slides do carrossel, o texto e o documento da aula aberta, na pasta. (info só de números, o porquê de
    parar ou ""). rolagem: a da caixa que rola por dentro (RolagemPorDentro), que segue com a medida na leitura dos
    comentários. memoria: o link já lido inteiro noutra aula não abre de novo (_abrir_os_links).
    """
    rolagem = rolagem or RolagemPorDentro()
    textos, links, telas, ver_mais, documento, anterior, slides = [], [], 0, 0, None, None, None
    achados, toques, com_caso = [], 0, []
    # A caixa da descrição que rola por dentro (a regra no alto de ALTURA_MINIMA_DA_CAIXA): o Chrome dá os textos e
    # links dela à vista e os de até um tanto abaixo da tela, e a altura de cada um muda quando ela anda
    # (_alturas_da_aula). Cada link dela é trazido para a parte livre dela (trazer_o_link) e segurado uma vez, pela
    # chave (segurados, com os deixados de fora e os da página com o lugar deles); depois, a caixa com texto embaixo do
    # pé dela rola por dentro até ele acabar dentro dela (caixa_por_ler), e o texto de cada rolagem é juntado depois do
    # alto que as leituras repetem (juntar_depois_do_alto). A leitura segue enquanto a página ou a caixa andam e para
    # quando a página não anda mais ou as abas aparecem.
    alturas_anteriores, rolou, segurados, tentativas = None, "", set(), {}
    # A caixa rolada pelo texto (a vez dela na página), as que acabaram (lidas), quantas rolagens cada uma levou e as
    # que ficaram com texto embaixo do pé, sem como rolar mais (sem_o_fim, contadas no aula.json e no registro).
    caixa_rolada, lidas, rolagens_do_texto, sem_o_fim = None, set(), {}, set()

    def guardar_o_caso_do_menu():
        # Uma vez por aula: a tela com o que o dedo segurado abriu, para o Claude ver por que a cópia não veio.
        if not com_caso:
            com_caso.append(True)
            guardar_o_caso(d, SEM_O_MENU, "link sem o endereço", "ler o endereço do link")
    for _volta in range(VOLTAS_DA_LEITURA):
        porque = vigiar()
        if porque:
            return {}, porque
        tela = _fechar_a_folha_do_chrome(d, pausa)
        if not _nos_da_aula(tela):
            return {}, "a página da aula saiu da tela"
        andou = rolagem.medir(tela)
        caixa, _botao = carrossel_na_tela(tela) if slides is None else (None, None)
        if caixa:
            slides, porque = _passar_os_slides(d, pasta, pausa, vigiar, caixa)
            if porque:
                return {}, porque
            tela = d.dump_hierarchy()
        ponto = botao_do_ver_mais(tela)
        if ponto and ver_mais < VEZES_DO_VER_MAIS and _livre_para_tocar(tela, ponto):
            d.click(*ponto)
            ver_mais += 1
            pausa(1)
            tela = d.dump_hierarchy()
        ponto = botao_de_baixar(tela)
        if ponto and documento is None and _livre_para_tocar(tela, ponto):
            documento, porque = _baixar_o_documento(d, ponto, pasta, pausa)
            if porque:
                return {}, porque
            tela = esperar_o_aviso_sair(d, pausa)
            if not botao_de_baixar(tela) and not pagina_da_aula_pronta(tela):
                return {}, "a página da aula saiu da tela depois do Baixar"
        atuais, alturas = textos_da_aula(tela), _alturas_da_aula(tela)
        mexeu = alturas_anteriores is None or _mexeu(alturas_anteriores, alturas)
        if rolou == ROLOU_A_PAGINA and not mexeu:
            break
        if mexeu or atuais != anterior:
            textos = juntar_depois_do_alto(textos, atuais)
            links += [link for link in links_da_aula(tela) if link not in links]
            if telas < TELAS_DA_AULA:
                telas += 1
                guardar_a_tela(d, os.path.join(pasta, f"tela_{telas:02d}.jpg"))
        anterior, alturas_anteriores = atuais, alturas
        # O endereço de cada link à vista e livre, depois do print da tela (o menu do Chrome não fica nele): o da caixa
        # que rola por dentro, uma vez (pela chave); o da página, de novo só quando muda de lugar, com a página
        # andando (o mesmo link visto em duas telas seguidas sai depois, pelo endereço).
        caixas = caixas_da_aula(tela)
        if caixa_rolada is not None:
            # A caixa rolada pelo texto que não andou (nada mexeu na página, ou o texto dela parado) acabou: no fim
            # dela, ou com o texto embaixo do pé sem rolar (sem_o_fim).
            if not mexeu or (andou is not None and abs(andou) < 3):
                lidas.add(caixa_rolada)
                if caixa_rolada < len(caixas) and not caixas[caixa_rolada]["no_fim"]:
                    sem_o_fim.add(caixa_rolada)
            caixa_rolada = None
        chaves = {(link["texto"], link["centro"]): link["chave"] for caixa in caixas for link in caixa["links"]}
        for texto, ponto in links_na_tela(tela):
            chave = chaves.get((texto, ponto)) or (texto, ponto)
            if chave in segurados or toques >= TOQUES_LONGOS_POR_AULA or not _livre_para_tocar(tela, ponto):
                continue
            toques += 1
            segurados.add(chave)
            achados.append((texto, endereco_do_link(d, ponto, pausa, guardar_o_caso_do_menu)))
        caixa_do_link, link = link_a_trazer(tela, caixas, segurados)
        if link:
            tentativas[link["chave"]] = tentativas.get(link["chave"], 0) + 1
            rolou = ""
            if tentativas[link["chave"]] <= TENTATIVAS_POR_LINK:
                rolou = trazer_o_link(d, tela, caixa_do_link, link, rolagem)
            if rolou:
                pausa(ESPERA_DA_ROLAGEM)
            else:
                # Sem como trazê-lo: fica de fora (marcado no texto e contado), e a leitura segue.
                segurados.add(link["chave"])
            continue
        vez, caixa_do_texto = caixa_por_ler(caixas, lidas)
        if caixa_do_texto:
            rolagens_do_texto[vez] = rolagens_do_texto.get(vez, 0) + 1
            livre = caixa_do_texto["livre"]
            passo = int((livre[3] - livre[1]) * PARTE_DA_ROLAGEM_DA_CAIXA)
            if (rolagens_do_texto[vez] <= ROLAGENS_DO_TEXTO_DA_CAIXA
                    and rolagem.rolar(d, tela, caixa_do_texto["limites"], livre, passo)):
                caixa_rolada, rolou = vez, ROLOU_A_CAIXA
                pausa(ESPERA_DA_ROLAGEM)
                continue
            lidas.add(vez)
            sem_o_fim.add(vez)
        if abas_na_tela(tela):
            break
        rolar_a_pagina_da_aula(d, tela)
        rolou = ROLOU_A_PAGINA
        pausa(ESPERA_DA_ROLAGEM)
    if not textos and not documento and not slides:
        return {}, PAGINA_VAZIA
    # Os links de dentro do documento, depois dos da página (o mesmo endereço abre uma vez só); o quebrado, só anotado.
    do_documento = []
    if documento and documento.get("nome"):
        do_documento = [(f"{ROTULO_DO_LINK_DO_DOCUMENTO} {vez}", endereco) for vez, endereco in
                        enumerate(links_do_documento(os.path.join(pasta, documento["nome"])), 1)]
    quebrados = [item for item in do_documento if not endereco_de_site(item[1])]
    abertos, porque = _abrir_os_links(d, pasta, achados + [item for item in do_documento if item not in quebrados],
                                      pausa, vigiar, memoria=memoria)
    if porque:
        return {}, porque
    # O link da aula que nunca ficou à vista para o dedo (o Chrome o dá no texto, mas o endereço só vem do dedo
    # segurado nele) fica marcado no texto e contado, para o Claude ver na conferência e mandar a aula de novo.
    lidos = {texto for texto, _endereco in achados}
    fora_da_tela = [link for link in links if link not in lidos]
    with open(os.path.join(pasta, "texto.txt"), "w", encoding="utf-8") as saida:
        saida.write("\n".join(textos) + "\n")
        if links:
            saida.write("\nLinks da aula:\n" + "".join(
                f"- {link}{LINK_FORA_DA_TELA if link in fora_da_tela else ''}\n" for link in links))
        if do_documento:
            saida.write("\nLinks do documento da aula:\n" + "".join(
                f"- {texto}: {sem_a_chave_de_acesso(endereco)}{ENDERECO_QUEBRADO if (texto, endereco) in quebrados else ''}\n"
                for texto, endereco in do_documento))
        if abertos:
            saida.write("\nO que cada link abriu (as telas em link_NN_tela_MM.jpg, os textos em link_NN.txt):\n")
            saida.write("".join(f"- {item['texto']}: {item['endereco'] or '(sem o endereço)'}; {resumo_do_link(item)}\n"
                                for item in abertos))
    if abertos:
        with open(os.path.join(pasta, "links.json"), "w", encoding="utf-8") as saida:
            json.dump(abertos, saida, ensure_ascii=False, indent=1)
    return {"telas": telas, "slides": slides or 0, "linhas": len(textos), "links": len(links),
            "links_abertos": sum(1 for item in abertos if item.get("telas")),
            "links_ja_lidos": sum(1 for item in abertos if item.get("ja_lido")),
            "links_sem_endereco": sum(1 for item in abertos if item.get("problema") == SEM_O_MENU),
            "links_fora_da_tela": len(fora_da_tela), "links_do_documento": len(do_documento) - len(quebrados),
            "links_quebrados_do_documento": len(quebrados), "documento": documento,
            "rolagens_do_texto": sum(min(vezes, ROLAGENS_DO_TEXTO_DA_CAIXA) for vezes in rolagens_do_texto.values()),
            "caixas_sem_o_fim": len(sem_o_fim)}, ""


# Os comentários da aula (pedido do Rafael, 28/11/2026: ver tudo o que a aula tem, também o que os alunos perguntam e a
# equipe responde), só lendo, depois do texto da aula: a aba Comentários é tocada e, em cada comentário cortado, o
# "Ver mais" dele (pedido do Rafael, 28/11/2026, às 22:1x, vendo no celular a resposta que ficou cortada na tela), e
# nada mais (nunca a caixa de escrever, o anexo, o curtir, o responder, a ordem ou o menu de cada comentário). O Chrome
# já dava o texto inteiro de cada comentário, também a parte do "Ver mais" e os que estão fora da tela (mapeado em
# 28/11/2026); com o toque, o comentário fica aberto também na tela, e o texto não depende disso. O "Visualizar
# respostas" de cada comentário também é tocado, só para ler (P347 1, 30/11/2026: ROTULO_DAS_RESPOSTAS). Ficam no
# comentarios.txt só os textos, na ordem, com a resposta embaixo da pergunta; o nome de quem escreveu, as iniciais e a
# hora saem. O menu ⋮ embaixo do nome da aula (Favoritar, Avaliar e Concluído) e a aba Anotações (as notas do próprio
# aluno) não têm material do curso: nunca são tocados.
# A lista dos comentários rola por dentro de uma caixa só dela, embaixo da caixa de escrever e da ordem (Recentes), como
# a lista da aba Módulos (a tela guardada pelo explorar em 29/11/2026, às 00:39, depois de o Rafael ver no celular, às
# 00:3x, vários "Ver mais" sem o toque). Na leitura da tela, o comentário que rolou para cima da caixa continua lá, com
# o lugar que teria, por cima da ordem, da caixa de escrever e das abas: o "Ver mais" dele cairia numa delas. E a
# página rolada pelo meio, com o embalo, rolava a lista mais que a parte dela que se vê, e o "Ver mais" passava direto;
# a leitura parava quando o texto lido não mudava, logo na 2ª tela (o Chrome já dá o texto inteiro). Agora só o "Ver
# mais" inteiro dentro da parte da lista que se vê é tocado, e a lista anda por dentro dela, uns 3/5 dessa parte de
# cada vez, pelo tanto que ela anda por arrasto, medido (RolagemPorDentro: a caixa da descrição andou 2,7 vezes o
# arrasto em 29/11/2026, também com o dedo parado no fim), até parar de andar (PARADAS_DA_LISTA vezes seguidas), no
# máximo ROLAGENS_DOS_COMENTARIOS vezes. O "Ver mais" que ainda assim passar por cima da parte que se vê sem o toque
# volta, com a lista arrastada para baixo por dentro dela, só o texto que ela tem por cima (ver_mais_que_passou), até
# VOLTAS_POR_VER_MAIS vezes por comentário. O aula.json e o registro dizem quantos "Ver mais" foram abertos e quantos
# ficaram fechados, se a lista chegou ao fim (comentarios_sem_o_fim) e quantos botões da aba ficaram sem o toque: um
# "carregar mais" no fim da lista ou um "ver respostas" num comentário escondem comentários, e o rótulo de cada um vai
# ao comentarios.txt, para o Claude ver (botoes_sem_toque_dos_comentarios; nenhum deles é tocado).
ID_DA_ABA_DOS_COMENTARIOS = "trigger-coments"
ID_DOS_COMENTARIOS = "content-coments"
# A aula lida sem nenhum comentário diz por quê, no aula.json e no registro (sem_comentarios): sem ele, a aula com os
# comentários desativados pelo site e a aula em que a aba não foi tocada ficavam iguais (0 comentários e nenhum
# comentarios.txt), e o Claude não tinha como saber, pelas telas guardadas, se a aba foi aberta (aula 17 do curso 1,
# 30/11/2026). A aba que não apareceu, a que ficou fora do toque (atrás do Próximo, da bolha do chat ou da barra do
# Chrome), o aviso do site de comentários desativados ou a lista aberta e vazia.
SEM_COMENTARIO_SEM_A_ABA = "a aba não apareceu"
SEM_COMENTARIO_FORA_DO_TOQUE = "a aba fora do toque"
SEM_COMENTARIO_DESATIVADOS = "comentários desativados"
SEM_COMENTARIO_LISTA_VAZIA = "a lista vazia"
AVISO_DOS_DESATIVADOS = re.compile(r"coment[aá]rios\s+desativados", re.IGNORECASE)
ROLAGENS_DOS_COMENTARIOS = 400
PARADAS_DA_LISTA = 2
ROTULO_DO_VER_MENOS = "Ver menos"
ROLAGENS_ATE_A_ABA = 2
ESPERA_DOS_COMENTARIOS = 2
HORA_DO_COMENTARIO = re.compile(r"há (?:um|uma|\d+) \w+|agora(?: mesmo)?|ontem|\d{1,2}/\d{1,2}(?:/\d{2,4})?",
                                re.IGNORECASE)
INICIAIS_DE_QUEM_ESCREVEU = re.compile(r"[A-ZÀ-Ý]{1,3}")
RECUO_DA_RESPOSTA = 40
MARCA_DA_RESPOSTA = "↳ "
CLASSES_SEM_TEXTO_DO_COMENTARIO = ("Button", "Spinner", "EditText", "ToggleButton")
VER_MAIS_DOS_COMENTARIOS = 300
VOLTAS_POR_VER_MAIS = 2
# O rótulo do "Ver mais" de um comentário às vezes vem na leitura da tela como texto, numa linha só dele, no fim do
# comentário (na aula 6 do curso 5, em 29/11/2026, um "Ver menos" entrou no comentarios.txt): nunca é parte do texto.
ROTULOS_DO_VER = (ROTULO_DO_VER_MAIS, ROTULO_DO_VER_MENOS)
# O "Visualizar respostas" de um comentário (P347 1, 30/11/2026): as respostas de outros alunos e da equipe do curso
# ficam escondidas até o toque (na aula 7 do curso 5, gravada de novo em 30/11/2026, 3 botões assim ficaram sem o
# toque). O robô toca nele só para ler, como no "Ver mais": só o botão inteiro dentro da parte da lista que se vê e
# longe da bolha do chat, até TOQUES_POR_RESPOSTAS vezes por comentário e RESPOSTAS_DOS_COMENTARIOS na aula. O botão
# que fica no lugar dele depois do toque (o "Ocultar respostas") nunca é tocado, e o rótulo dos dois nunca é texto. O
# rótulo pode vir com reticências no fim: na aula 7 do curso 5, gravada de novo às 15:57 de 30/11/2026, o botão era
# "Visualizar respostas...", e, sem elas no rótulo, nenhum dos 3 foi tocado (RETICENCIAS_DO_ROTULO).
RETICENCIAS_DO_ROTULO = r"(?:\s*(?:\.{2,3}|…))?"
ROTULO_DAS_RESPOSTAS = re.compile(r"(?:visualizar|ver)(?:\s+(?:as|mais))?(?:\s+\d+)?\s+respostas?(?:\s*\(\d+\))?"
                                  + RETICENCIAS_DO_ROTULO, re.IGNORECASE)
ROTULO_DO_OCULTAR = re.compile(r"(?:ocultar|esconder)(?:\s+as)?(?:\s+\d+)?\s+respostas?(?:\s*\(\d+\))?"
                               + RETICENCIAS_DO_ROTULO, re.IGNORECASE)
RESPOSTAS_DOS_COMENTARIOS = 300
TOQUES_POR_RESPOSTAS = 2
ESPERA_DAS_RESPOSTAS = 2
ABRIR_AS_RESPOSTAS, OCULTAR_AS_RESPOSTAS = "abrir", "ocultar"
# Um texto dentro do outro é o mesmo comentário só com pelo menos estas letras (_mesmo_comentario): as respostas da
# equipe do curso seguem um modelo, com as mesmas frases curtas em várias.
TRECHO_DO_MESMO_COMENTARIO = 40


def _nos_em_botao(painel):
    """Os nós (pelo id do objeto) de dentro de um botão, da ordem ou da caixa de escrever: o texto deles não é de um
    comentário."""
    em_botao = set()
    for no in painel.iter("node"):
        if (no.get("class") or "").rsplit(".", 1)[-1] in CLASSES_SEM_TEXTO_DO_COMENTARIO:
            em_botao.update(id(filho) for filho in no.iter("node"))
    return em_botao


def _pecas_do_comentario(elemento, em_botao):
    """Os textos de um elemento da aba Comentários, na ordem da página: [(x, texto)], sem os de dentro de um botão
    (em_botao) e sem repetir o de antes."""
    pecas = []
    for no in elemento.iter("node"):
        dados = _no(no) if id(no) not in em_botao else None
        texto = "\n".join(linha.strip() for linha in (no.get("text") or "").strip().splitlines())
        if dados and texto and dados["classe"] in ("TextView", "View") and (not pecas or pecas[-1][1] != texto):
            pecas.append((dados["caixa"][0], texto))
    return pecas


def _rotulo_das_respostas(texto):
    """ABRIR_AS_RESPOSTAS no "Visualizar respostas", OCULTAR_AS_RESPOSTAS no "Ocultar respostas" e None no resto."""
    texto = " ".join(str(texto or "").split())
    if ROTULO_DAS_RESPOSTAS.fullmatch(texto):
        return ABRIR_AS_RESPOSTAS
    if ROTULO_DO_OCULTAR.fullmatch(texto):
        return OCULTAR_AS_RESPOSTAS
    return None


def _rotulo_de_botao(parte):
    """O texto é só o rótulo de um botão da aba (o "Ver mais", o "Ver menos" ou o das respostas)?"""
    return parte in ROTULOS_DO_VER or _rotulo_das_respostas(parte) is not None


def _texto_do_comentario(corpo):
    """(x do texto, o texto) das peças do texto de um comentário, sem as linhas do rótulo do "Ver mais"
    (ROTULOS_DO_VER) e do "Visualizar respostas"; None sem texto."""
    corpo = [(x, parte) for x, parte in corpo if not _rotulo_de_botao(parte)]
    texto = "\n".join(linha for _x, parte in corpo for linha in parte.split("\n") if not _rotulo_de_botao(linha))
    texto = texto.strip("\n")
    return (corpo[0][0], texto) if corpo and texto else None


def _texto_do_bloco(bloco, em_botao):
    """(x do texto, o texto) do comentário de um bloco da lista que rola por dentro: o que vem depois da hora; None sem
    a hora (o bloco cortado no alto da tela) ou sem texto."""
    pecas = _pecas_do_comentario(bloco, em_botao)
    hora = next((numero for numero, (_x, texto) in enumerate(pecas) if HORA_DO_COMENTARIO.fullmatch(texto)), None)
    return _texto_do_comentario(pecas[hora + 1:]) if hora is not None else None


def comentarios_da_tela(xml, esquerda=None):
    """
    Os comentários da aba Comentários, na ordem da página, também os fora da tela: ["texto", "↳ resposta"], sem o nome
    de quem escreveu, as iniciais, a hora, a ordem (Recentes), os botões e o rótulo do "Ver mais". [] sem a aba aberta.
    Na lista que rola por dentro de uma caixa, cada comentário (e cada resposta) é um bloco só dele, e o texto é o que
    vem depois da hora no bloco (_texto_do_bloco): o comentário cortado no alto da tela, sem a hora, fica para a leitura
    em que ele aparece inteiro, e as iniciais e o nome do comentário seguinte nunca entram no de cima (na aula 10 do
    curso 4, em 29/11/2026, as iniciais do seguinte, em letra minúscula e maiúscula, entraram no fim de uma resposta).
    esquerda: o x do texto dos comentários (não das respostas) nas telas já lidas (esquerda_dos_comentarios).
    """
    return _com_a_marca_da_resposta(_comentarios_e_o_x(xml), esquerda)


def esquerda_dos_comentarios(xml, antes=None):
    """
    O x do texto dos comentários (não das respostas): o mais à esquerda entre os da tela e o das telas já lidas (antes);
    None sem nenhum. A tela do meio da lista que só mostra respostas não tem, sozinha, como saber que são respostas: na
    aula 7 do curso 5, em 30/11/2026, a resposta mais à esquerda dela ficou sem a marca, e as respostas a ela, com a
    marca; o mesmo bloco não bateu com o já lido e entrou de novo no comentarios.txt, duas vezes.
    """
    xs = [x for x, _texto in _comentarios_e_o_x(xml)] + ([antes] if antes is not None else [])
    return min(xs) if xs else None


def _comentarios_e_o_x(xml):
    """Os comentários da aba Comentários (comentarios_da_tela) sem a marca da resposta: [(x do texto, texto)]."""
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return []
    painel = next((no for no in raiz.iter("node") if (no.get("resource-id") or "").endswith(ID_DOS_COMENTARIOS)), None)
    if painel is None:
        return []
    em_botao = _nos_em_botao(painel)
    caixa = next((no for no in painel.iter("node") if no is not painel and no.get("scrollable") == "true"), None)
    if caixa is not None:
        return [achado for achado in (_texto_do_bloco(bloco, em_botao) for bloco in caixa.findall("node")) if achado]
    pecas = _pecas_do_comentario(painel, em_botao)
    horas = [numero for numero, (_x, texto) in enumerate(pecas) if HORA_DO_COMENTARIO.fullmatch(texto)]
    comentarios = []
    for vez, numero in enumerate(horas):
        fim = len(pecas)
        if vez + 1 < len(horas):
            # Antes da hora do comentário seguinte, o nome de quem o escreveu e, antes do nome, as iniciais.
            fim = horas[vez + 1] - 1
            if fim - 1 > numero and INICIAIS_DE_QUEM_ESCREVEU.fullmatch(pecas[fim - 1][1]):
                fim -= 1
        achado = _texto_do_comentario(pecas[numero + 1:fim])
        if achado:
            comentarios.append(achado)
    return comentarios


def _com_a_marca_da_resposta(comentarios, esquerda=None):
    """
    [(x do texto, texto)] → ["texto", "↳ resposta"]: a resposta vem mais à direita que o comentário. esquerda: o x do
    texto dos comentários nas telas já lidas (esquerda_dos_comentarios), quando está mais à esquerda que os desta.
    """
    if not comentarios:
        return []
    esquerda = min([x for x, _texto in comentarios] + ([esquerda] if esquerda is not None else []))
    return [(MARCA_DA_RESPOSTA if x > esquerda + RECUO_DA_RESPOSTA else "") + texto for x, texto in comentarios]


def _o_mesmo_mais_longo(lido, novo):
    """
    Dos dois textos do mesmo comentário (juntar_os_comentarios), o mais longo, com a marca da resposta se um deles a
    tem: sem a esquerda dos comentários à vista, a resposta pode vir sem a marca, mas um comentário nunca vem com ela.
    """
    texto = max(lido.removeprefix(MARCA_DA_RESPOSTA), novo.removeprefix(MARCA_DA_RESPOSTA), key=len)
    resposta = lido.startswith(MARCA_DA_RESPOSTA) or novo.startswith(MARCA_DA_RESPOSTA)
    return (MARCA_DA_RESPOSTA if resposta else "") + texto


def _iguais_com_ou_sem_a_marca(lido, novo):
    """Os dois textos são do mesmo comentário (um começa o outro), com ou sem a marca da resposta?"""
    lido, novo = lido.removeprefix(MARCA_DA_RESPOSTA), novo.removeprefix(MARCA_DA_RESPOSTA)
    return lido.startswith(novo) or novo.startswith(lido)


def _com_as_respostas_no_meio(lidos, novos):
    """
    Os já lidos (do 1º que a tela nova mostra em diante) com os da tela nova, quando ela tem respostas novas entre eles
    (o "Visualizar respostas" tocado, P347 1): os lidos ficam na ordem, com o texto mais longo, e cada resposta nova
    entra no lugar dela. None quando um comentário que não é resposta aparece fora do lugar.
    """
    if not novos or not lidos or not _iguais_com_ou_sem_a_marca(lidos[0], novos[0]):
        return None
    juntos, vez = [], 0
    for novo in novos:
        if vez < len(lidos) and _iguais_com_ou_sem_a_marca(lidos[vez], novo):
            juntos.append(_o_mesmo_mais_longo(lidos[vez], novo))
            vez += 1
        elif vez >= len(lidos) or novo.startswith(MARCA_DA_RESPOSTA):
            juntos.append(novo)
        else:
            return None
    return juntos + lidos[vez:]


def juntar_os_comentarios(lidos, novos):
    """
    Os comentários da tela seguinte depois dos já lidos, sem repetir os que as duas mostram. O comentário que passava
    do pé da tela vem sem o pedaço de fora (o Chrome só dá o que está na tela) e, na tela seguinte, inteiro: os dois são
    o mesmo, e fica o mais longo. A parte em comum é a maior possível, com todos os comentários dela batendo, com ou
    sem a marca da resposta (_o_mesmo_mais_longo); a tela que só mostra comentários já lidos (a lista voltou) não
    acrescenta nada, e as respostas que o "Visualizar respostas" abriu entre comentários já lidos entram no lugar delas
    (_com_as_respostas_no_meio).
    """
    iguais = _iguais_com_ou_sem_a_marca
    for tamanho in range(min(len(lidos), len(novos)), 0, -1):
        pares = list(zip(lidos[len(lidos) - tamanho:], novos[:tamanho]))
        if all(iguais(lido, novo) for lido, novo in pares):
            juntos = [_o_mesmo_mais_longo(lido, novo) for lido, novo in pares]
            return lidos[:len(lidos) - tamanho] + juntos + novos[tamanho:]
    # A lista que voltou para um "Ver mais" que passou direto (ver_mais_que_passou) mostra de novo comentários já lidos,
    # do meio da lista: eles ficam onde estão, com o texto mais longo.
    for inicio in range(len(lidos) - len(novos) + 1):
        if novos and all(iguais(lidos[inicio + vez], novo) for vez, novo in enumerate(novos)):
            pares = zip(lidos[inicio:inicio + len(novos)], novos)
            juntos = [_o_mesmo_mais_longo(lido, novo) for lido, novo in pares]
            return lidos[:inicio] + juntos + lidos[inicio + len(novos):]
    for inicio in range(len(lidos)):
        juntos = _com_as_respostas_no_meio(lidos[inicio:], novos)
        if juntos is not None:
            return lidos[:inicio] + juntos
    return lidos + novos


def _lista_dos_comentarios(xml):
    """
    A aba Comentários aberta: (o painel dela, a caixa que rola por dentro dele com a lista, ou o próprio painel sem
    ela); (None, None) sem a aba aberta.
    """
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return None, None
    painel = next((no for no in raiz.iter("node") if (no.get("resource-id") or "").endswith(ID_DOS_COMENTARIOS)), None)
    if painel is None:
        return None, None
    caixa = next((no for no in painel.iter("node") if no is not painel and no.get("scrollable") == "true"), painel)
    return painel, caixa


def janela_dos_comentarios(xml):
    """
    A parte da lista dos comentários que se vê na tela (x1, y1, x2, y2): a caixa que rola por dentro da aba, cortada
    pela barra do Chrome e pelo Próximo; None sem a aba aberta ou sem nada da lista à vista.
    """
    _painel, caixa = _lista_dos_comentarios(xml)
    limites = _caixa_do_elemento(caixa) if caixa is not None else None
    if not limites:
        return None
    alto = max(limites[1], 300 if texto_da_barra(xml) is not None else 0)
    baixo = min(limites[3], _topo_do_proximo(xml))
    return (limites[0], alto, limites[2], baixo) if baixo > alto else None


def botoes_ver_dos_comentarios(xml):
    """
    Os botões "Ver mais" e "Ver menos" da aba Comentários, também os fora da parte da lista que se vê: [(rótulo, caixa,
    o texto do comentário dele)]. O texto reconhece o comentário de uma leitura para a outra: na lista que rola por
    dentro de uma caixa, é o texto inteiro do bloco do comentário, o mesmo de comentarios_da_tela ("" no bloco cortado
    no alto da tela, sem a hora, que fica para a leitura em que ele aparece inteiro); sem a caixa, o texto mais longo
    junto do botão. O texto mais longo junto do botão mudava de uma leitura para a outra (o comentário cortado no pé da
    tela vem só com o pedaço de dentro dela) e se repetia nas respostas da equipe, que seguem um modelo: nas aulas 2 e 6
    do curso 5, em 29/11/2026, "Ver mais" já abertos ficaram contados como fechados, e a marca de um caiu em dois.
    """
    painel, caixa = _lista_dos_comentarios(xml)
    if painel is None:
        return []
    pais = {filho: pai for pai in painel.iter("node") for filho in pai}
    em_botao = _nos_em_botao(painel)
    botoes = []
    for no in painel.iter("node"):
        dados = _no(no)
        rotulos = (dados["texto"].strip(), dados["descricao"].strip()) if dados and dados["clicavel"] else ()
        rotulo = next((rotulo for rotulo in ROTULOS_DO_VER if rotulo in rotulos), None)
        if not rotulo:
            continue
        bloco = no
        while bloco is not None and pais.get(bloco) is not caixa:
            bloco = pais.get(bloco)
        if caixa is not painel and bloco is not None:
            achado = _texto_do_bloco(bloco, em_botao)
            texto = achado[1] if achado else ""
        else:
            pai = pais.get(no)
            textos = [(filho.get("text") or "").strip() for filho in (pai.iter("node") if pai is not None else ())
                      if filho is not no]
            texto = max(textos, key=len, default="")
        botoes.append((rotulo, dados["caixa"], texto))
    return botoes


def ver_mais_dos_comentarios(xml):
    """
    Os centros dos "Ver mais" dos comentários cortados, só os inteiros dentro da parte da lista que se vê
    (janela_dos_comentarios) e longe da bolha do chat, de cima para baixo; [] sem a aba aberta.
    """
    janela = janela_dos_comentarios(xml)
    if not janela:
        return []
    pontos = []
    for rotulo, caixa, _texto in botoes_ver_dos_comentarios(xml):
        ponto = _centro(caixa)
        if (rotulo == ROTULO_DO_VER_MAIS and _na_janela(janela, caixa) and janela[0] <= caixa[0]
                and caixa[2] <= janela[2] and ponto not in pontos and _livre_para_tocar(xml, ponto)):
            pontos.append(ponto)
    return sorted(pontos, key=lambda ponto: ponto[1])


def _mesmo_comentario(um, outro):
    """
    Os dois textos são do mesmo comentário? Um começa o outro (o comentário cortado no pé da tela e o mesmo inteiro, na
    tela seguinte) ou, com pelo menos TRECHO_DO_MESMO_COMENTARIO letras, um está dentro do outro.
    """
    if not um or not outro:
        return False
    if um.startswith(outro) or outro.startswith(um):
        return True
    curto, longo = sorted((um, outro), key=len)
    return len(curto) >= TRECHO_DO_MESMO_COMENTARIO and curto in longo


def _o_mesmo_comentario(texto, outros):
    """
    Entre outros (textos de comentários, na ordem), o número do que é do mesmo comentário que o texto: o igual, senão o
    1º que começa o outro (_mesmo_comentario) e, sem ele, o único em que um está dentro do outro; None sem nenhum (dois
    com o mesmo trecho, como as respostas que seguem um modelo, não são o mesmo).
    """
    outros = list(outros)
    if not texto:
        return None
    if texto in outros:
        return outros.index(texto)
    vez = next((vez for vez, outro in enumerate(outros) if outro and (outro.startswith(texto)
                                                                     or texto.startswith(outro))), None)
    if vez is not None:
        return vez
    dentro = [vez for vez, outro in enumerate(outros) if _mesmo_comentario(texto, outro)]
    return dentro[0] if len(dentro) == 1 else None


def _somar_ao_rastro(rastro, chave, parte):
    """Soma as contagens de parte ({nome: quantos}) às do rastro da chave."""
    soma = rastro.setdefault(chave, {})
    for nome, quantos in parte.items():
        soma[nome] = soma.get(nome, 0) + quantos


def _marcar_o_ver_mais(estados, texto, rotulo, rastro=None):
    """
    Guarda em estados o "Ver mais" ou o "Ver menos" do comentário pelo texto dele; o aberto fica aberto. O comentário
    cortado no pé da tela (o começo do texto) e o mesmo inteiro, na tela seguinte, são um só, guardado pelo inteiro
    (_o_mesmo_comentario); o rastro dele (rastro, pelo mesmo texto) vai junto. O texto com que ficou guardado.
    """
    chaves = list(estados)
    vez = _o_mesmo_comentario(texto, chaves)
    chave = chaves[vez] if vez is not None else texto
    antes = estados.pop(chave, None)
    nova = max(chave, texto, key=len)
    estados[nova] = ROTULO_DO_VER_MENOS if ROTULO_DO_VER_MENOS in (antes, rotulo) else rotulo
    if rastro is not None and chave != nova and chave in rastro:
        _somar_ao_rastro(rastro, nova, rastro.pop(chave))
    return nova


def _lugar_do_ver_mais(caixa, janela, proximo):
    """Onde está o botão na tela (FECHADO_*): atrás do Próximo, acima da parte da lista que se vê ou dentro dela."""
    if caixa[3] > proximo:
        return FECHADO_ATRAS_DO_PROXIMO
    if janela and caixa[1] < janela[1]:
        return FECHADO_ACIMA_DA_LISTA
    return FECHADO_DENTRO_DA_LISTA


def _anotar_os_ver_mais(tela, estados, rastro=None):
    """
    Guarda em estados, pelo texto de cada comentário, o "Ver mais" ou o "Ver menos" dele (_marcar_o_ver_mais) e, em
    rastro, em quantas leituras da tela o botão dele apareceu e em que lugar (FECHADO_*), para o Claude ver por que um
    ficou fechado.
    """
    janela, proximo = janela_dos_comentarios(tela), _topo_do_proximo(tela)
    for rotulo, caixa, texto in botoes_ver_dos_comentarios(tela):
        if not texto:
            continue
        chave = _marcar_o_ver_mais(estados, texto, rotulo, rastro)
        if rastro is not None:
            _somar_ao_rastro(rastro, chave, {RASTRO_DAS_LEITURAS: 1, _lugar_do_ver_mais(caixa, janela, proximo): 1})


def _abrir_os_ver_mais(d, tela, pausa, ja_abertos, estados=None, rastro=None):
    """
    Toca, um a um, os "Ver mais" dos comentários dentro da parte da lista que se vê (cada lugar uma vez, até
    VER_MAIS_DOS_COMENTARIOS na aula; o texto abre e o resto da lista desce), e anota em estados (pelo texto do
    comentário) o que ficou aberto: o "Ver mais" que sai depois do toque conta como aberto. Em rastro, também os toques
    de cada um. (a tela depois dos toques, quantos foram tocados).
    """
    estados = {} if estados is None else estados
    _anotar_os_ver_mais(tela, estados, rastro)
    tocados, vistos = 0, set()
    while ja_abertos + tocados < VER_MAIS_DOS_COMENTARIOS:
        ponto = next((ponto for ponto in ver_mais_dos_comentarios(tela) if ponto not in vistos), None)
        if not ponto:
            break
        texto = next((texto for rotulo, caixa, texto in botoes_ver_dos_comentarios(tela)
                      if rotulo == ROTULO_DO_VER_MAIS and _centro(caixa) == ponto), "")
        vistos.add(ponto)
        d.click(*ponto)
        tocados += 1
        if texto and rastro is not None:
            chaves = list(estados)
            vez = _o_mesmo_comentario(texto, chaves)
            _somar_ao_rastro(rastro, chaves[vez] if vez is not None else texto, {RASTRO_DOS_TOQUES: 1})
        pausa(1)
        tela = d.dump_hierarchy()
        _anotar_os_ver_mais(tela, estados, rastro)
        if texto and not any(rotulo == ROTULO_DO_VER_MAIS and _mesmo_comentario(outro, texto)
                             for rotulo, _caixa, outro in botoes_ver_dos_comentarios(tela)):
            _marcar_o_ver_mais(estados, texto, ROTULO_DO_VER_MENOS, rastro)
    return tela, tocados


def botoes_sem_toque_dos_comentarios(xml):
    """
    Os rótulos dos botões da aba Comentários que o robô não toca, para o Claude ver se algum comentário fica atrás de um
    deles (um "carregar mais" no fim da lista): fora a caixa de escrever, a ordem, o "Ver mais" e o "Ver menos", o
    "Visualizar respostas" e o "Ocultar respostas" (contados à parte, respostas_por_comentario), o botão sem rótulo (o
    menu de cada comentário) e o nome e as iniciais de quem escreveu (o que vem antes da hora no bloco do comentário).
    set() sem a aba aberta.
    """
    painel, caixa = _lista_dos_comentarios(xml)
    if painel is None:
        return set()
    de_fora, nomes = set(), set()
    for no in painel.iter("node"):
        if (no.get("class") or "").rsplit(".", 1)[-1] in ("EditText", "Spinner"):
            de_fora.update(id(filho) for filho in no.iter("node"))
    for bloco in (caixa.findall("node") if caixa is not painel else ()):
        textos = [" ".join(texto.split()) for no in bloco.iter("node")
                  for texto in (no.get("text") or "", no.get("content-desc") or "") if texto.strip()]
        hora = next((vez for vez, texto in enumerate(textos) if HORA_DO_COMENTARIO.fullmatch(texto)), 0)
        nomes.update(textos[:hora])
    rotulos = set()
    for no in painel.iter("node"):
        dados = _no(no) if id(no) not in de_fora else None
        if not dados or not dados["clicavel"]:
            continue
        rotulo = " ".join((dados["texto"] or dados["descricao"]).split())
        if rotulo and not _rotulo_de_botao(rotulo) and rotulo not in nomes:
            rotulos.add(rotulo[:TAMANHO_DO_ROTULO])
    return rotulos


def botoes_das_respostas(xml):
    """
    Os botões "Visualizar respostas" e "Ocultar respostas" da aba Comentários, também os fora da parte da lista que se
    vê: [(ABRIR_AS_RESPOSTAS ou OCULTAR_AS_RESPOSTAS, caixa, o texto do comentário dele)]. O comentário é o do bloco
    do botão (o mesmo texto de comentarios_da_tela) e, com o botão num bloco só dele, o do bloco de cima mais perto;
    "" sem nenhum. [] sem a aba aberta.
    """
    painel, caixa = _lista_dos_comentarios(xml)
    if painel is None:
        return []
    pais = {filho: pai for pai in painel.iter("node") for filho in pai}
    em_botao = _nos_em_botao(painel)
    blocos = []
    for bloco in (caixa.findall("node") if caixa is not painel else ()):
        achado, limites = _texto_do_bloco(bloco, em_botao), _caixa_do_elemento(bloco)
        if achado and limites:
            blocos.append((limites[1], achado[1]))
    botoes = []
    for no in painel.iter("node"):
        dados = _no(no)
        tipo = _rotulo_das_respostas(dados["texto"] or dados["descricao"]) if dados and dados["clicavel"] else None
        if not tipo:
            continue
        bloco = no
        while bloco is not None and pais.get(bloco) is not caixa:
            bloco = pais.get(bloco)
        achado = _texto_do_bloco(bloco, em_botao) if caixa is not painel and bloco is not None else None
        acima = [texto for alto, texto in blocos if alto <= dados["caixa"][1]]
        botoes.append((tipo, dados["caixa"], achado[1] if achado else (acima[-1] if acima else "")))
    return botoes


def respostas_dos_comentarios(xml):
    """
    Os centros dos "Visualizar respostas" (só esse, nunca o "Ocultar respostas"), só os inteiros dentro da parte da
    lista que se vê (janela_dos_comentarios) e longe da bolha do chat, de cima para baixo; [] sem a aba aberta.
    """
    janela = janela_dos_comentarios(xml)
    if not janela:
        return []
    pontos = []
    for tipo, caixa, _texto in botoes_das_respostas(xml):
        ponto = _centro(caixa)
        if (tipo == ABRIR_AS_RESPOSTAS and _na_janela(janela, caixa) and janela[0] <= caixa[0]
                and caixa[2] <= janela[2] and ponto not in pontos and _livre_para_tocar(xml, ponto)):
            pontos.append(ponto)
    return sorted(pontos, key=lambda ponto: ponto[1])


def _anotar_as_respostas(tela, estados):
    """
    Guarda em estados, pelo texto de cada comentário, se as respostas dele estão abertas (OCULTAR_AS_RESPOSTAS, o
    botão que fica depois do toque) ou fechadas (ABRIR_AS_RESPOSTAS); a aberta fica aberta. O comentário cortado no pé
    da tela e o mesmo inteiro são um só, guardado pelo inteiro (_o_mesmo_comentario).
    """
    for tipo, _caixa, texto in botoes_das_respostas(tela):
        if not texto:
            continue
        chaves = list(estados)
        vez = _o_mesmo_comentario(texto, chaves)
        chave = chaves[vez] if vez is not None else texto
        antes = estados.pop(chave, None)
        estados[max(chave, texto, key=len)] = (OCULTAR_AS_RESPOSTAS if OCULTAR_AS_RESPOSTAS in (antes, tipo)
                                               else ABRIR_AS_RESPOSTAS)


def _abrir_as_respostas(d, tela, pausa, ja_tocados, estados, toques):
    """
    Toca, um a um, os "Visualizar respostas" dentro da parte da lista que se vê (P347 1: só para ler), cada lugar uma
    vez por tela, até TOQUES_POR_RESPOSTAS toques por comentário (toques: {texto: quantos}) e RESPOSTAS_DOS_COMENTARIOS
    na aula, e anota em estados o que ficou aberto: o "Visualizar respostas" que sai depois do toque conta como aberto.
    (a tela depois dos toques, quantos foram tocados).
    """
    _anotar_as_respostas(tela, estados)
    tocados, vistos = 0, set()
    while ja_tocados + tocados < RESPOSTAS_DOS_COMENTARIOS:
        donos = {_centro(caixa): texto for tipo, caixa, texto in botoes_das_respostas(tela)
                 if tipo == ABRIR_AS_RESPOSTAS}
        ponto = next((ponto for ponto in respostas_dos_comentarios(tela) if ponto not in vistos
                      and toques.get(donos.get(ponto) or ponto, 0) < TOQUES_POR_RESPOSTAS), None)
        if not ponto:
            break
        dono = donos.get(ponto) or ""
        vistos.add(ponto)
        d.click(*ponto)
        tocados += 1
        toques[dono or ponto] = toques.get(dono or ponto, 0) + 1
        pausa(ESPERA_DAS_RESPOSTAS)
        tela = d.dump_hierarchy()
        _anotar_as_respostas(tela, estados)
        if dono and not any(tipo == ABRIR_AS_RESPOSTAS and _mesmo_comentario(outro, dono)
                            for tipo, _caixa, outro in botoes_das_respostas(tela)):
            chaves = list(estados)
            vez = _o_mesmo_comentario(dono, chaves)
            estados[chaves[vez] if vez is not None else dono] = OCULTAR_AS_RESPOSTAS
    return tela, tocados


TAMANHO_DO_ROTULO = 60
# Onde ficou cada "Ver mais" fechado na última tela da leitura (onde_ficaram_os_fechados): a aula 18 do curso 4,
# gravada em 29/11/2026, veio com 2 fechados e sem como saber se o Próximo os tampava no fim da lista.
FECHADO_ATRAS_DO_PROXIMO, FECHADO_ACIMA_DA_LISTA = "atrás do Próximo", "acima da lista"
FECHADO_DENTRO_DA_LISTA, FECHADO_FORA_DA_TELA = "dentro da lista", "fora da tela"
MARCA_DO_FECHADO = " [Ver mais fechado]"
# O rastro de cada "Ver mais" fechado no cabeçalho do comentarios.txt (só números): em quantas leituras da tela ele
# apareceu, em cada lugar (FECHADO_*), e quantos toques levou. Os fechados das aulas 2 e 6 do curso 5, em 29/11/2026,
# vieram "fora da tela" sem como saber se o toque chegou a eles.
RASTRO_DAS_LEITURAS, RASTRO_DOS_TOQUES = "leituras", "toques"


def onde_ficaram_os_fechados(xml, fechados):
    """
    Onde estão, na última tela da leitura, os "Ver mais" que ficaram fechados (fechados: o texto de cada comentário):
    {lugar: quantos}, com os lugares FECHADO_*: atrás do Próximo, acima da parte da lista que se vê, dentro dela (o
    toque não abriu) ou fora da tela. Só para o Claude achar a causa na conferência.
    """
    janela, proximo = janela_dos_comentarios(xml), _topo_do_proximo(xml)
    na_tela = [(caixa, texto) for rotulo, caixa, texto in botoes_ver_dos_comentarios(xml)
               if rotulo == ROTULO_DO_VER_MAIS]
    textos = [texto for _caixa, texto in na_tela]
    lugares = {}
    for texto in fechados:
        vez = _o_mesmo_comentario(texto, textos)
        lugar = FECHADO_FORA_DA_TELA if vez is None else _lugar_do_ver_mais(na_tela[vez][0], janela, proximo)
        lugares[lugar] = lugares.get(lugar, 0) + 1
    return lugares


def ver_mais_por_comentario(estados, rastro, comentarios):
    """
    O "Ver mais" de cada comentário lido (comentarios, como no comentarios.txt), pelos textos com que ele foi guardado
    (estados e rastro, de _abrir_os_ver_mais): [{"numero": o do comentário, ou None sem ele na lista, "texto", "rotulo":
    aberto se algum dos textos dele abriu, "rastro": somado}], na ordem dos comentários e, depois, os sem comentário. O
    mesmo comentário guardado por dois textos (o pedaço do pé da tela e o inteiro) conta uma vez.
    """
    textos = [comentario.removeprefix(MARCA_DA_RESPOSTA) for comentario in comentarios]
    donos = {}
    for chave, rotulo in estados.items():
        vez = _o_mesmo_comentario(chave, textos)
        item = donos.setdefault(vez if vez is not None else chave, {
            "numero": vez, "texto": textos[vez] if vez is not None else chave, "rotulo": rotulo, "rastro": {}})
        if ROTULO_DO_VER_MENOS in (item["rotulo"], rotulo):
            item["rotulo"] = ROTULO_DO_VER_MENOS
        _somar_ao_rastro(item, "rastro", (rastro or {}).get(chave, {}))
    return sorted(donos.values(), key=lambda item: (item["numero"] is None, item["numero"] or 0))


def rastro_em_palavras(rastro):
    """O rastro de um "Ver mais" fechado em palavras fixas e números: "visto em 5 leituras da tela (2 dentro da lista,
    3 atrás do Próximo), 1 toque"."""
    lugares = [(lugar, rastro.get(lugar, 0)) for lugar in (FECHADO_DENTRO_DA_LISTA, FECHADO_ATRAS_DO_PROXIMO,
                                                            FECHADO_ACIMA_DA_LISTA)]
    onde = ", ".join(f"{quantos} {lugar}" for lugar, quantos in lugares if quantos)
    leituras, toques = rastro.get(RASTRO_DAS_LEITURAS, 0), rastro.get(RASTRO_DOS_TOQUES, 0)
    return (f"visto em {leituras} leitura{'s' if leituras != 1 else ''} da tela" + (f" ({onde})" if onde else "")
            + f", {toques} toque{'s' if toques != 1 else ''}")


def _retrato_dos_comentarios(xml):
    """
    Onde a lista dos comentários está: a altura da caixa dela na tela e cada texto dela com a altura dentro da caixa.
    Muda quando a página anda (a caixa sobe) ou quando a lista anda por dentro dela; None sem a aba aberta.
    """
    _painel, caixa = _lista_dos_comentarios(xml)
    limites = _caixa_do_elemento(caixa) if caixa is not None else None
    if not limites:
        return None
    textos = []
    for no in caixa.iter("node"):
        dados = _no(no)
        if dados and dados["texto"].strip():
            textos.append((dados["texto"].strip()[:40], dados["caixa"][1] - limites[1]))
    return limites[1], tuple(textos)


def rolar_os_comentarios(d, tela, rolagem=None, quanto=None):
    """
    A lista dos comentários por dentro da caixa dela, `quanto` px (sem ele, uns 3/5 da parte que se vê, para cima;
    negativo, para baixo), pelo tanto que ela anda por arrasto, medido (rolagem, a RolagemPorDentro); com pouco dela à
    vista, a página, sem o embalo, até a caixa aparecer.
    """
    rolagem = rolagem or RolagemPorDentro()
    janela = janela_dos_comentarios(tela)
    _painel, caixa = _lista_dos_comentarios(tela)
    limites = _caixa_do_elemento(caixa) if caixa is not None else None
    if janela and limites and janela[3] - janela[1] >= ALTURA_MINIMA_DA_CAIXA:
        if quanto is None:
            quanto = int((janela[3] - janela[1] - 2 * MARGEM_DA_CAIXA) * PARTE_DA_ROLAGEM_DA_CAIXA)
        if rolagem.rolar(d, tela, limites, janela, quanto):
            return
    rolar_a_pagina(d, sem_embalo=True)


def ver_mais_que_passou(xml, voltas):
    """
    Quanto a lista dos comentários volta (px, negativo) para o "Ver mais" de um comentário fechado que passou por cima
    da parte da lista que se vê sem o toque (o mais perto dela) ficar no meio dessa parte: só o texto que a lista tem
    por cima da caixa dela, e até VOLTAS_POR_VER_MAIS vezes por comentário (voltas, pelo texto dele). 0 sem ele.
    """
    janela = janela_dos_comentarios(xml)
    _painel, caixa = _lista_dos_comentarios(xml)
    limites = _caixa_do_elemento(caixa) if caixa is not None else None
    if not janela or not limites:
        return 0
    passados = [(botao, texto) for rotulo, botao, texto in botoes_ver_dos_comentarios(xml)
                if rotulo == ROTULO_DO_VER_MAIS and botao[1] < janela[1] and voltas.get(texto, 0) < VOLTAS_POR_VER_MAIS]
    if not passados:
        return 0
    botao, texto = max(passados, key=lambda item: item[0][1])
    acima = limites[1] - min((y1 for y1, _y2 in _alturas_na_caixa(xml, limites).values()), default=limites[1])
    quanto = max(_centro(botao)[1] - (janela[1] + janela[3]) // 2, MARGEM_DA_CAIXA - acima)
    if quanto >= 0:
        return 0
    voltas[texto] = voltas.get(texto, 0) + 1
    return quanto


def _aba_dos_comentarios(tela):
    """O centro da aba Comentários quando ela está à vista e livre para o toque; None sem ela."""
    aba = next((no for no in _nos(tela) if no["id"].endswith(ID_DA_ABA_DOS_COMENTARIOS) and no["clicavel"]), None)
    return _centro(aba["caixa"]) if aba and _livre_para_tocar(tela, _centro(aba["caixa"])) else None


def comentarios_desativados(tela):
    """A tela tem o aviso do site de que os comentários da aula estão desativados (no lugar da lista)?"""
    return any(AVISO_DOS_DESATIVADOS.search(f"{no['texto']} {no['descricao']}") for no in _nos(tela))


def _ler_os_comentarios(d, pasta, pausa, vigiar, rolagem=None):
    """
    Os comentários da aula aberta, só lendo (a regra no alto de ID_DA_ABA_DOS_COMENTARIOS), no comentarios.txt da
    pasta: (quantos, o porquê de parar no meio ou "", {"ver_mais_abertos", "ver_mais_fechados", "comentarios_sem_o_fim",
    "botoes_sem_toque", "respostas_abertas", "respostas_fechadas"}). As respostas escondidas atrás do "Visualizar
    respostas" são abertas e lidas como as outras (P347 1). Sem a aba à vista ou sem comentário, 0 e nada escrito, e os
    números levam o porquê em
    sem_comentarios (SEM_COMENTARIO_SEM_A_ABA e os outros). rolagem: a RolagemPorDentro da leitura da aula, com a medida
    dela. A lista que ainda anda depois de ROLAGENS_DOS_COMENTARIOS rolagens fica com
    comentarios_sem_o_fim 1, também no comentarios.txt.
    """
    rolagem = rolagem or RolagemPorDentro()
    sem_ver_mais = {"ver_mais_abertos": 0, "ver_mais_fechados": 0, "comentarios_sem_o_fim": 0, "botoes_sem_toque": 0,
                    "respostas_abertas": 0, "respostas_fechadas": 0}
    tela = d.dump_hierarchy()
    ponto = _aba_dos_comentarios(tela)
    for _ in range(ROLAGENS_ATE_A_ABA):
        if ponto or not any(no["id"].endswith(ID_DA_ABA_DOS_COMENTARIOS) for no in _nos(tela)):
            break
        rolar_a_pagina(d)
        pausa(ESPERA_DA_ROLAGEM)
        tela = d.dump_hierarchy()
        ponto = _aba_dos_comentarios(tela)
    if not ponto:
        com_a_aba = any(no["id"].endswith(ID_DA_ABA_DOS_COMENTARIOS) for no in _nos(tela))
        return 0, "", {**sem_ver_mais,
                       "sem_comentarios": SEM_COMENTARIO_FORA_DO_TOQUE if com_a_aba else SEM_COMENTARIO_SEM_A_ABA}
    d.click(*ponto)
    pausa(ESPERA_DOS_COMENTARIOS)
    comentarios, abertos, estados, paradas, voltas, botoes, sem_o_fim = [], 0, {}, 0, {}, set(), 1
    rastro, desativados, esquerda = {}, False, None
    respostas, toques_das_respostas, respostas_tocadas = {}, {}, 0
    tela = d.dump_hierarchy()
    for _ in range(ROLAGENS_DOS_COMENTARIOS + 1):
        porque = vigiar()
        if porque:
            return 0, porque, sem_ver_mais
        desativados = desativados or comentarios_desativados(tela)
        tela, tocados = _abrir_os_ver_mais(d, tela, pausa, abertos, estados, rastro)
        abertos += tocados
        tela, tocadas = _abrir_as_respostas(d, tela, pausa, respostas_tocadas, respostas, toques_das_respostas)
        respostas_tocadas += tocadas
        if tocadas:
            # As respostas que apareceram podem ter o "Ver mais" delas na mesma parte da lista.
            tela, tocados = _abrir_os_ver_mais(d, tela, pausa, abertos, estados, rastro)
            abertos += tocados
        esquerda = esquerda_dos_comentarios(tela, esquerda)
        comentarios = juntar_os_comentarios(comentarios, comentarios_da_tela(tela, esquerda))
        botoes |= botoes_sem_toque_dos_comentarios(tela)
        if paradas >= PARADAS_DA_LISTA:
            sem_o_fim = 0
            break
        antes = _retrato_dos_comentarios(tela)
        rolar_os_comentarios(d, tela, rolagem, ver_mais_que_passou(tela, voltas) or None)
        pausa(ESPERA_DA_ROLAGEM)
        tela = d.dump_hierarchy()
        rolagem.medir(tela)
        paradas = paradas + 1 if _retrato_dos_comentarios(tela) == antes else 0
    # Cada comentário conta uma vez, aberto se algum dos textos com que foi guardado abriu (ver_mais_por_comentario).
    por_comentario = ver_mais_por_comentario(estados, rastro, comentarios)
    fechados = [item for item in por_comentario if item["rotulo"] == ROTULO_DO_VER_MAIS]
    numeros = {"ver_mais_abertos": sum(1 for item in por_comentario if item["rotulo"] == ROTULO_DO_VER_MENOS),
               "ver_mais_fechados": len(fechados), "comentarios_sem_o_fim": sem_o_fim, "botoes_sem_toque": len(botoes),
               "respostas_abertas": sum(1 for estado in respostas.values() if estado == OCULTAR_AS_RESPOSTAS),
               "respostas_fechadas": sum(1 for estado in respostas.values() if estado == ABRIR_AS_RESPOSTAS)}
    if fechados:
        numeros["ver_mais_fechados_onde"] = onde_ficaram_os_fechados(tela, [item["texto"] for item in fechados])
    if not comentarios:
        numeros["sem_comentarios"] = SEM_COMENTARIO_DESATIVADOS if desativados else SEM_COMENTARIO_LISTA_VAZIA
    if comentarios:
        fim = (f" A lista ainda andava depois de {ROLAGENS_DOS_COMENTARIOS} rolagens: faltou o fim dela."
               if sem_o_fim else "")
        onde = "".join(f" {quantos} {lugar}," for lugar, quantos in numeros.get("ver_mais_fechados_onde", {}).items())
        onde = f" Os fechados, no fim da leitura:{onde[:-1]} (marcados no texto)." if onde else ""
        sem_dono = sum(1 for item in fechados if item["numero"] is None)
        rastros = "; ".join(f"o {vez}º, {rastro_em_palavras(item['rastro'])}" for vez, item in enumerate(fechados, 1))
        rastros = (f" Cada fechado, na ordem do texto: {rastros}." if rastros else "") + (
            f" {sem_dono} deles sem o comentário na lista." if sem_dono else "")
        outros = ("Botões da aba sem o toque: " + ", ".join(f'"{rotulo}"' for rotulo in sorted(botoes)) + "."
                  if botoes else "Nenhum outro botão na aba.")
        if numeros["respostas_abertas"] or numeros["respostas_fechadas"]:
            outros = (f"\"Visualizar respostas\" abertos: {numeros['respostas_abertas']}; fechados: "
                      f"{numeros['respostas_fechadas']}. " + outros)
        com_a_marca = {item["numero"] for item in fechados if item["numero"] is not None}
        marcados = [comentario + MARCA_DO_FECHADO if vez in com_a_marca else comentario
                    for vez, comentario in enumerate(comentarios)]
        with open(os.path.join(pasta, "comentarios.txt"), "w", encoding="utf-8") as saida:
            saida.write(f"Os comentários da aula, na ordem da página ({MARCA_DA_RESPOSTA.strip()} é a resposta ao de "
                        f"cima), sem o nome de quem escreveu. \"Ver mais\" abertos: {numeros['ver_mais_abertos']}; "
                        f"fechados: {numeros['ver_mais_fechados']}.{onde}{rastros}{fim} {outros}\n\n"
                        + "\n\n".join(marcados) + "\n")
    return len(comentarios), "", numeros


PAGINA_DA_VIDEOAULA = "página da videoaula"


def guardar_a_aula_sem_video(d, curso, numero, pausa=None, vigiar=None, agora=None, tipo=SEM_VIDEO):
    """
    A aula sem vídeo aberta no Chrome guardada na pasta das aulas, como as gravadas: as telas, o texto e o documento
    (_ler_a_aula), com o aula.json só de números. vigiar() renova o sinal ao robô e diz o porquê de parar no meio (""
    para seguir). Com tipo=PAGINA_DA_VIDEOAULA, é a página da aula em vídeo já gravada (o texto dela, com as instruções
    e os links, e o documento que ela tiver). (pasta, aula.json) ou (None, {"problema": o porquê}): a pasta pela metade
    sai.
    """
    pausa = pausa or time.sleep
    vigiar = vigiar or (lambda: "")
    momento = _agora(agora)
    pasta = os.path.join(PASTA_DAS_AULAS, f"{momento:%Y%m%d-%H%M%S}-c{int(curso):02d}-a{int(numero):03d}")
    os.makedirs(pasta, exist_ok=True)
    rolagem = RolagemPorDentro()
    # A memória dos links lidos vale nas aulas da lista; a aula 0 do curso 0 (os testes de dia) lê todos os links.
    memoria = int(curso) > 0
    try:
        # A aula sem vídeo pode vir com a página descida (a regra no alto de SUBIDA_DA_AULA_SEM_VIDEO): a leitura
        # começa no alto dela. A página da videoaula já vem do player.
        alto, problema = subir_ao_andamento(d, pausa) if tipo == SEM_VIDEO else (None, "")
        info = {}
        if not problema:
            info, problema = _ler_a_aula(d, pasta, pausa, vigiar, rolagem, memoria=memoria)
        if not problema:
            info["comentarios"], problema, numeros = _ler_os_comentarios(d, pasta, pausa, vigiar, rolagem)
            info.update(numeros)
            # O tanto que a caixa que rola por dentro andou por arrasto, para o Claude conferir (só números).
            info.update(rolagens_da_caixa=rolagem.medidas, razao_da_caixa=round(rolagem.razao, 2))
    except Exception:
        shutil.rmtree(pasta, ignore_errors=True)
        raise
    if problema:
        shutil.rmtree(pasta, ignore_errors=True)
        return None, {"problema": problema}
    info.update(curso=int(curso), aula=int(numero), gravada_em=_texto(momento), tipo=tipo, problema="")
    if alto is not None:
        info["alto_da_pagina"] = alto
    with open(os.path.join(pasta, "aula.json"), "w", encoding="utf-8") as saida:
        json.dump(info, saida, ensure_ascii=False, indent=1)
    if memoria:
        guardar_os_links_lidos(pasta, curso, numero, momento)
    return pasta, info


def descrever_a_aula_guardada(info):
    """
    A aula sem vídeo guardada em números, para o registro e o explorar: telas, slides (só na aula que tem), linhas,
    links, o documento, os comentários e, com a caixa que rola por dentro rolada, quantas vezes e quanto o texto dela
    andou por arrasto (a mediana das medidas da RolagemPorDentro), quantas rolagens foram pelo texto dela
    (caixa_por_ler) e quantas caixas ficaram sem o fim do texto.
    """
    documento = info.get("documento")
    if not documento:
        doc = "sem documento"
    elif documento.get("grande_demais"):
        doc = f"documento de {documento['bytes'] // 1024} KB, grande demais, só anotado"
    else:
        doc = f"documento de {documento['bytes'] // 1024} KB"
    # A guia que o Chrome abre com o documento (P346 2): o registro diz se ela abriu e fechou.
    if documento and documento.get("aberto") in (PDF_FECHADO, PDF_NAO_FECHOU):
        doc += f" ({documento['aberto']})"
    slides = f"{info['slides']} slide(s), " if info.get("slides") else ""
    do_documento = f" e {info['links_do_documento']} do documento" if info.get("links_do_documento") else ""
    quebrados = (f", {info['links_quebrados_do_documento']} quebrado(s) no documento"
                 if info.get("links_quebrados_do_documento") else "")
    abertos = f" ({info['links_abertos']} aberto(s))" if info.get("links") or do_documento else ""
    if info.get("links_ja_lidos") and abertos:
        abertos = abertos[:-1] + f", {info['links_ja_lidos']} já lido(s) noutra aula)"
    if info.get("links_fora_da_tela"):
        abertos = abertos[:-1] + f", {info['links_fora_da_tela']} fora da tela)"
    comentarios = f", {info['comentarios']} comentário(s)" if info.get("comentarios") else ""
    if info.get("sem_comentarios"):
        comentarios = f", sem comentário ({info['sem_comentarios']})"
    if info.get("ver_mais_abertos") or info.get("ver_mais_fechados"):
        comentarios += (f" ({info.get('ver_mais_abertos', 0)} Ver mais aberto(s), "
                        f"{info.get('ver_mais_fechados', 0)} fechado(s))")
    if info.get("respostas_abertas") or info.get("respostas_fechadas"):
        comentarios += (f" ({info.get('respostas_abertas', 0)} Visualizar respostas aberto(s), "
                        f"{info.get('respostas_fechadas', 0)} fechado(s))")
    if info.get("comentarios_sem_o_fim"):
        comentarios += ", a lista dos comentários sem o fim"
    if info.get("botoes_sem_toque"):
        comentarios += f", {info['botoes_sem_toque']} botão(ões) da aba sem o toque"
    medidas = info.get("rolagens_da_caixa") or []
    razoes = sorted(andou / arrasto for arrasto, andou in medidas if arrasto)
    caixa = ""
    if razoes:
        caixa = (f", caixa rolada {len(medidas)} vez(es) (o texto andou "
                 f"{razoes[len(razoes) // 2]:.1f}".replace(".", ",") + " vez(es) o arrasto)")
    if info.get("rolagens_do_texto"):
        caixa += f", {info['rolagens_do_texto']} rolagem(ns) pelo texto da caixa"
    if info.get("caixas_sem_o_fim"):
        caixa += f", {info['caixas_sem_o_fim']} caixa(s) sem o fim do texto"
    # A aula sem vídeo lida sem o andamento do curso à vista (subir_ao_andamento): o alto dela pode ter ficado de fora.
    if info.get("alto_da_pagina") is False:
        caixa += f", {SEM_O_ALTO_DA_PAGINA}"
    return (f"{info.get('telas', 0)} tela(s), {slides}{info.get('linhas', 0)} linha(s), {info.get('links', 0)} "
            f"link(s){do_documento}{abertos}{quebrados}, {doc}{comentarios}{caixa}")


# --- A gravação da madrugada (P289 1 a P293 1, 22/11/2026, e P296 1, 23/11/2026) ---
# Depois do Horário do Robô, de madrugada, as aulas são gravadas uma a uma até um pouco antes da limpeza
# das 4h (P289 1), na velocidade normal (P292 1), com o volume de mídia no meio só durante a aula (P291 1)
# e só com o disco do servidor abaixo de 70% (P290 1). O robô da Shopee Vídeo tem a preferência (pedido do
# Rafael, 22/11): o robô que precisa do celular (um botão do painel, a limpeza das 4h) pede, e a aula para e
# solta o celular em segundos. Com o Horário do Robô no Dia Todo, enquanto o curso não termina, o robô
# começa às 4h, e a madrugada da 0h às 3h45 é do curso (P296 1, horario_do_robo).
FIM_DA_NOITE = (3, 45)
HORA_DO_ROBO_NO_CURSO = 4
LIMITE_DO_DISCO = 70
VOLUME_NA_AULA = 0.5
CHAVE_DA_NOITE = "curso_gravacao"
# A gravação renova o sinal a cada olhada; sem ele há mais que isto, ela não está com o celular.
SINAL_VALE = 120
# Quanto o robô espera a gravação soltar o celular, olhando a cada PASSO_DA_ESPERA_DO_ROBO.
ESPERA_PELO_CELULAR = 120
PASSO_DA_ESPERA_DO_ROBO = 3
# Enquanto o curso não termina, a madrugada é dele: a gravação das aulas e o explorar que mexe só no Chrome do
# curso, para o Claude mapear o site (P294 1). Terminado o curso, volta a False e tudo volta ao normal (pedido do
# Rafael, 22/11/2026: DECISOES.md, Trabalho com o Claude).
CURSO_EM_ANDAMENTO = True
# O curso o dia todo (P332 1, 28/11/2026): enquanto ele não termina, o celular fica só nele, o dia inteiro, e o robô da
# Shopee Vídeo fica pausado (MOTIVO_DA_PAUSA), com o assistente mandando os vídeos para o Rafael postar à mão. A gravação
# vai em vezes de até TEMPO_DA_VEZ desde que a vez começou, abaixo do limite da unidade da noite (o painel liga a
# seguinte na volta do agendador), e a aula que não cabe no resto da vez espera a seguinte. Terminado o curso
# (CURSO_EM_ANDAMENTO = False), o robô volta sozinho, como antes; e, sem nada mais para gravar nem para ler, também, sem esperar o
# Claude (aulas_acabaram).
CURSO_O_DIA_TODO = True
MOTIVO_DA_PAUSA = "o celular só no curso"
TEMPO_DA_VEZ = 6 * 3600
_comeco_da_vez = None


def aulas_acabaram():
    """
    Uma vez acabou sem nada para gravar, conferir nem ler no celular ("aulas_acabaram_em", no estado da noite)? O dia volta ao robô ("Após
    finalizar o curso aí voltamos ao normal com o robo", P332 1), mesmo sem o Claude: ele vê as aulas guardadas no servidor, e a que
    ele mandar refazer é gravada de madrugada.
    """
    return bool(estado_da_noite().get("aulas_acabaram_em"))


def curso_o_dia_todo():
    """O celular está só no curso, o dia todo, com o robô pausado (P332 1), e ainda há aula por gravar (aulas_acabaram)?"""
    return CURSO_EM_ANDAMENTO and CURSO_O_DIA_TODO and not aulas_acabaram()


# As aulas que a plataforma só libera depois do fim do curso: as 12 do curso 30 que abrem em 23/01/2027, às 10h53. O Rafael, em 31/12/2026,
# às 16h00: "Automatize isso (...) vamos mudar para dia 24-1, pra ter certeza que abriu. No dia 24-1, você vai automaticamente" (DECISOES.md,
# Trabalho com o Claude). Mesmo com o curso terminado, a madrugada da 0h às 3h45 volta a ser dele enquanto faltar uma delas, sem parar as
# postagens do dia; a que não couber numa madrugada fica para a seguinte.
ABREM_DEPOIS_DO_CURSO = ("2027-01-24 00:00:00", "2027-02-01 00:00:00")


def aula_que_abriu(agora=None):
    """
    Nos dias de ABREM_DEPOIS_DO_CURSO, falta gravar alguma aula que a plataforma soltou depois (PRESA_ATE, dos cursos da plataforma nova)?
    A que repete o vídeo de outro curso falta só até ser conferida: a igual no segundo não é gravada, e a madrugada volta a ser do robô.
    """
    momento, (desde, ate) = _texto(_agora(agora)), ABREM_DEPOIS_DO_CURSO
    if not desde <= momento < ate:
        return False
    import cursos_plataforma_nova as nova   # aqui dentro: ela importa este módulo
    mapa = mapa_das_aulas()
    return any(aula.get(nova.PRESA_ATE) and not nova.presa(aula, agora) and not aula.get("gravada_em") and not aula.get("vista_em")
               and not (aula.get(nova.FORA) and aula.get("exata"))
               for numero in nova.ORDEM for aula in lista_do_curso(numero, mapa))


def em_andamento(agora=None):
    """A madrugada é do curso: ele não terminou (CURSO_EM_ANDAMENTO) ou falta gravar uma aula que só abriu depois (aula_que_abriu)."""
    return CURSO_EM_ANDAMENTO or aula_que_abriu(agora)


# A aula da vez só começa se cabe no resto da madrugada, com a duração da lista e a FOLGA_DA_AULA (abrir a aula antes e
# guardar a página dela depois, em segundos): a que para às 3h45 fica pela metade (P295 1), e o site guarda onde ela
# parou.
FOLGA_DA_AULA = 5 * 60
NAO_CABE = "a aula da vez não cabe no resto da madrugada"
MAIOR_QUE_A_MADRUGADA = "a aula da vez é mais longa que a madrugada inteira"


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def _texto(momento):
    return momento.strftime("%Y-%m-%d %H:%M:%S")


def horario_do_robo(inicio, fim, agora=None):
    """
    (início, fim) do Horário do Robô que vale agora, em horas: o do painel e, enquanto o curso não termina (em_andamento), sem a
    madrugada, que é do curso (o robô começa às HORA_DO_ROBO_NO_CURSO). Terminado o curso, volta o do painel, como o
    Dia Todo. Escolha do Rafael (P296 1, 23/11/2026): DECISOES.md, Trabalho com o Claude.
    """
    inicio, fim = int(inicio), int(fim)
    if inicio < HORA_DO_ROBO_NO_CURSO < fim and em_andamento(agora):
        return HORA_DO_ROBO_NO_CURSO, fim
    return inicio, fim


def na_madrugada(config, agora=None):
    """
    Agora é a madrugada da gravação: fora do Horário do Robô (config, a do painel, sem a madrugada do curso:
    horario_do_robo) e antes do FIM_DA_NOITE (P289 1)? Com o Horário do Robô no Dia Todo, da 0h às 3h45 enquanto o
    curso não termina (P296 1); terminado, nunca.
    """
    if curso_o_dia_todo():
        return True
    momento = _agora(agora)
    inicio, fim = horario_do_robo(config.get("robo_inicio", 8), config.get("robo_fim", 22), momento)
    if inicio <= 0 and fim >= 24:
        return False
    minutos = momento.hour * 60 + momento.minute
    if minutos >= fim * 60:
        return True
    return minutos < min(inicio * 60, FIM_DA_NOITE[0] * 60 + FIM_DA_NOITE[1])


def disco_usado(caminho=None):
    """O quanto do disco do servidor está em uso, em %, como o df mostra (arredondado para cima)."""
    uso = shutil.disk_usage(caminho or os.path.expanduser("~"))
    return math.ceil(uso.used * 100 / max(1, uso.used + uso.free))


def _fim_da_madrugada(inicio):
    """O fim da madrugada da gravação, em minutos depois da 0h: o FIM_DA_NOITE ou o começo do robô, o que vem antes."""
    return min(int(inicio) * 60, FIM_DA_NOITE[0] * 60 + FIM_DA_NOITE[1])


def janela_da_madrugada(config):
    """Os minutos da madrugada da gravação inteira (na_madrugada): do fim do Horário do Robô ao fim dela."""
    if curso_o_dia_todo():
        return TEMPO_DA_VEZ // 60
    inicio, fim = horario_do_robo(config.get("robo_inicio", 8), config.get("robo_fim", 22))
    if inicio <= 0 and fim >= 24:
        return 0
    return (24 * 60 - fim * 60 if fim < 24 else 0) + _fim_da_madrugada(inicio)


def resto_da_madrugada(config, agora=None):
    """Os segundos que faltam para a madrugada da gravação acabar (na_madrugada); 0 fora dela. No curso o dia todo, o
    resto da vez da gravação (TEMPO_DA_VEZ)."""
    momento = _agora(agora)
    if curso_o_dia_todo():
        if _comeco_da_vez is None:
            return TEMPO_DA_VEZ
        return max(0, TEMPO_DA_VEZ - int((momento - _comeco_da_vez).total_seconds()))
    if not na_madrugada(config, momento):
        return 0
    inicio, fim = horario_do_robo(config.get("robo_inicio", 8), config.get("robo_fim", 22), momento)
    segundos = momento.hour * 3600 + momento.minute * 60 + momento.second
    if segundos >= fim * 3600:
        return 24 * 3600 - segundos + _fim_da_madrugada(inicio) * 60
    return max(0, _fim_da_madrugada(inicio) * 60 - segundos)


def aula_fora_da_madrugada(duracao, config=None, agora=None):
    """
    Por que a aula da vez não começa agora ("" quando ela cabe): com a duração da lista (em segundos) e a FOLGA_DA_AULA,
    ela precisa caber no resto da madrugada (NAO_CABE; ela fica para a noite seguinte, a 1ª dela). A sem duração (um
    documento ou um texto) cabe sempre; a mais longa que a madrugada inteira para a noite com o porquê dela
    (MAIOR_QUE_A_MADRUGADA), para o Claude ver no relatório da manhã.
    """
    if not duracao:
        return ""
    config = config if config is not None else (db.ler_config("shopee_video", {}) or {})
    precisa = int(duracao) + FOLGA_DA_AULA
    if precisa > janela_da_madrugada(config) * 60:
        return MAIOR_QUE_A_MADRUGADA
    return "" if precisa <= resto_da_madrugada(config, agora) else NAO_CABE


def estado_da_noite():
    """O que a gravação da madrugada anotou no banco (o sinal, o pedido do robô, o volume de antes)."""
    return db.ler_config(CHAVE_DA_NOITE, {}) or {}


def _anotar(**campos):
    db.atualizar_config(CHAVE_DA_NOITE, lambda estado: estado.update(campos))


def anotar_o_sinal(agora=None):
    """A gravação está com o celular: o sinal dela, renovado a cada olhada, diz isso ao robô."""
    _anotar(sinal_em=_texto(_agora(agora)))


def soltar_o_sinal():
    _anotar(sinal_em="")


def gravando(agora=None):
    """A gravação da madrugada está com o celular agora (o sinal dela tem menos de SINAL_VALE s)?"""
    sinal = estado_da_noite().get("sinal_em") or ""
    return bool(sinal) and sinal >= _texto(_agora(agora) - timedelta(seconds=SINAL_VALE))


# No curso o dia todo, a vez que acaba só porque a aula seguinte não cabe no resto dela (NAO_CABE) deixa a seguinte
# começar logo: o painel confere a cada minuto (vez_seguinte_logo) e liga a nova vez sem esperar a volta do agendador
# do robô, com que o celular ficava até 15 min parado na página do curso (pedido do Rafael, 29/11/2026: DECISOES.md,
# Trabalho com o Claude). A vez que para por uma falha, ou que não gravou nada, espera a volta de sempre, para a
# parada não se repetir a cada minuto. O aviso vale VEZ_SEGUINTE_VALE s depois do fim da vez.
VEZ_SEGUINTE_VALE = 30 * 60
# O explorar do Claude entre duas aulas solta o celular e muitas vezes volta logo, com os passos seguintes: a vez do curso
# espera ESPERA_DEPOIS_DO_EXPLORAR s dele e começa sozinha. Em 24/12/2026, às 20h41, acabou o último de nove explorar
# seguidos, e o celular ficou 11 min parado, até a volta do agendador do robô.
ESPERA_DEPOIS_DO_EXPLORAR = 5 * 60


def anotar_o_fim_do_explorar(agora=None):
    """O explorar do Claude entre as aulas soltou o celular agora: a vez seguinte do curso conta o tempo daqui."""
    _anotar(explorar_acabou_em=_texto(_agora(agora)))


def explorar_ha_pouco(agora=None):
    """O explorar do Claude entre as aulas soltou o celular há menos de ESPERA_DEPOIS_DO_EXPLORAR s?"""
    fim = estado_da_noite().get("explorar_acabou_em") or ""
    return fim > _texto(_agora(agora) - timedelta(seconds=ESPERA_DEPOIS_DO_EXPLORAR))


def vez_seguinte_logo(agora=None):
    """
    A vez de antes acabou só porque a aula seguinte não cabia no resto dela, porque o código dela mudou no disco
    (CODIGO_NOVO) ou porque o robô pediu o celular entre as aulas (ENTRE_AS_AULAS), há menos de VEZ_SEGUINTE_VALE s, ou o
    explorar do Claude entre as aulas já soltou o celular e nenhuma vez começou depois dele?
    """
    if not curso_o_dia_todo() or explorar_ha_pouco(agora):
        return False
    estado = estado_da_noite()
    desde = _texto(_agora(agora) - timedelta(seconds=VEZ_SEGUINTE_VALE))
    return ((estado.get("explorar_acabou_em") or "") >= desde
            or bool(estado.get("seguinte_logo")) and (estado.get("fim_da_vez") or "") >= desde)


# A vez é um processo só, de até TEMPO_DA_VEZ, e segue com o código que carregou ao começar: o deploy troca os arquivos
# no disco, não a vez que roda. No pacote do curso de 29/11/2026, a aula 6 do curso 5 foi guardada às 21:54 por uma vez
# começada antes do deploy das 20:19, com o limite antigo de 40 telas do documento do link (o novo é 200). Antes de
# abrir cada aula, a vez confere se o código que ela carregou mudou no disco e, mudado, para (CODIGO_NOVO); a seguinte
# começa logo (vez_seguinte_logo), já com o código novo. Nenhuma aula é cortada no meio.
CODIGO_NOVO = "o código da gravação mudou no disco (deploy)"


def _codigo_carregado():
    """Os arquivos .py do projeto que este processo carregou (os módulos da pasta do cursos_robo)."""
    pasta = os.path.dirname(os.path.abspath(__file__))
    arquivos = set()
    for modulo in list(sys.modules.values()):
        arquivo = getattr(modulo, "__file__", None) or ""
        if arquivo.endswith(".py") and os.path.dirname(os.path.abspath(arquivo)) == pasta:
            arquivos.add(os.path.abspath(arquivo))
    return arquivos


class OlhoNoCodigo:
    """
    O código que a vez carregou, para ela saber, entre uma aula e outra, se o deploy o trocou no disco (mudou). O módulo
    que ela só carrega depois de começar (o postador, na 1ª aula) conta como trocado se o arquivo dele mudou depois do
    começo da vez: a cópia na memória pode ser a de antes.
    """

    def __init__(self, arquivos=None, comeco=None):
        self._arquivos = arquivos or _codigo_carregado
        self._comeco_ns = int((time.time() if comeco is None else comeco) * 1e9)
        self._marcas = {arquivo: self._marca(arquivo) for arquivo in self._arquivos()}
        self._ja_mudou = False

    @staticmethod
    def _marca(arquivo):
        try:
            return os.stat(arquivo).st_mtime_ns
        except OSError:
            return None

    def mudou(self):
        for arquivo in () if self._ja_mudou else sorted(self._arquivos()):
            marca = self._marca(arquivo)
            if arquivo not in self._marcas:
                self._marcas[arquivo] = marca
                self._ja_mudou = marca is None or marca > self._comeco_ns
            else:
                self._ja_mudou = marca != self._marcas[arquivo]
            if self._ja_mudou:
                break
        return self._ja_mudou


def pedir_o_celular(quem, agora=None):
    """O robô (ou o explorar) precisa do celular: a gravação para a aula e solta o celular na hora."""
    _anotar(pedido_em=_texto(_agora(agora)), pedido_por=quem)


def agora_em_texto(agora=None):
    """O momento no formato do sinal e do pedido: o começo de quem fica com o celular, para pediram_o_celular."""
    return _texto(_agora(agora))


def pediram_o_celular(desde, menos_de=""):
    """
    Alguém pediu o celular depois desse momento (o começo da aula, em texto)? menos_de: quem pediu e não conta (o
    explorar não cede o celular ao pedido de outro explorar, que espera a vez dele).
    """
    estado = estado_da_noite()
    return (estado.get("pedido_em") or "") >= desde and not (menos_de and estado.get("pedido_por") == menos_de)


def liberar_para_o_robo(quem="robô", espera=ESPERA_PELO_CELULAR, pausa=time.sleep, ocupado=None):
    """
    Com a gravação da madrugada no celular, pede o celular a ela e espera ela soltar (até espera s). True
    com o celular livre ou sem gravação nenhuma; False se ela não soltou a tempo.
    """
    if ocupado is None:
        import celular_robo   # aqui dentro: o celular_robo traz o adb, que o explorar já carrega
        ocupado = celular_robo.ocupado
    if not gravando():
        return True
    pedir_o_celular(quem)
    for _ in range(max(1, espera // PASSO_DA_ESPERA_DO_ROBO)):
        if not ocupado():
            return True
        pausa(PASSO_DA_ESPERA_DO_ROBO)
    return not ocupado()


# A Saúde do Vídeo do dia com o robô pausado pelo curso (P348 2, 30/11/2026: DECISOES.md, Shopee Vídeo): o painel pede o
# celular entre uma aula e outra (pedir_entre_as_aulas), e a vez para antes de abrir a aula seguinte (ENTRE_AS_AULAS):
# nenhuma aula é cortada. Com o pedido aberto, nenhuma vez começa (pode_comecar_a_noite); o painel o solta depois da
# leitura e liga a vez seguinte.
ENTRE_AS_AULAS = "o robô pediu o celular entre as aulas (a Saúde do Vídeo do dia)"


# O explorar do Claude pede do mesmo jeito (o passo entre-aulas, 24/12/2026): o vigia do painel, que solta o pedido sem a
# Saúde pendente, não solta o dele por PEDIDO_DO_EXPLORAR_VALE s, para nenhuma vez começar no meio do olhar.
DO_EXPLORAR, PEDIDO_DO_EXPLORAR_VALE = "explorar", 50 * 60


def pedir_entre_as_aulas(agora=None, quem=""):
    """
    O painel (ou o explorar, em quem) quer o celular para o robô entre uma aula e outra: a vez que grava para antes da
    aula seguinte.
    """
    if quem or not pedido_entre_as_aulas():
        _anotar(entre_as_aulas_em=_texto(_agora(agora)), entre_as_aulas_por=quem)


def pedido_do_explorar(agora=None):
    """O pedido entre as aulas de agora é o do explorar, e ainda vale?"""
    estado = estado_da_noite()
    return (estado.get("entre_as_aulas_por") == DO_EXPLORAR and (estado.get("entre_as_aulas_em") or "")
            >= _texto(_agora(agora) - timedelta(seconds=PEDIDO_DO_EXPLORAR_VALE)))


def pedido_entre_as_aulas():
    """O celular foi pedido entre as aulas e ainda não voltou ao curso?"""
    return bool(estado_da_noite().get("entre_as_aulas_em"))


def soltar_o_pedido_entre_as_aulas():
    """Lida a Saúde (ou sem a leitura pendente), ou acabado o explorar, o celular volta ao curso."""
    _anotar(entre_as_aulas_em="", entre_as_aulas_por="")


def entre_as_aulas(fazer, espera, passo):
    """
    fazer(), com a trava do celular na mão, na folga entre uma aula e outra, sem cortar nenhuma: a vez que grava para no fim da aula
    dela, e a seguinte só começa depois. None, sem fazer nada, quando a aula não acaba em espera s.
    """
    import celular_robo   # aqui dentro: o celular_robo traz o adb, que o explorar já carrega
    pedir_entre_as_aulas(quem=DO_EXPLORAR)
    usou = False
    try:
        for tentativa in range(espera // passo + 1):
            if not gravando():
                with celular_robo.trava() as livre:
                    if livre:
                        usou = True
                        return fazer()
            elif tentativa == 0:
                print(f"celular: esperando a aula acabar (até {espera // 60} min)")
            time.sleep(passo)
        print("celular: a aula não acabou a tempo; nada foi tocado")
        return None
    finally:
        soltar_o_pedido_entre_as_aulas()
        if usou:
            anotar_o_fim_do_explorar()


def subir_o_volume(d):
    """
    O volume de mídia no meio para a aula (P291 1), guardando o de antes no banco: ele volta no fim da aula
    ou, se a gravação cair no meio, na próxima vez que o robô usar o celular (devolver_o_volume). Já acima
    do meio, fica como está. O de antes que ainda não voltou (a gravação caiu e começou de novo) fica: o de
    agora já é o da aula. (atual, máximo) depois, ou None sem o volume.
    """
    antes = volume_de_midia(d)
    if not antes:
        return None
    if estado_da_noite().get("volume_antes") is None:
        _anotar(volume_antes=antes[0])
    alvo = round(antes[1] * VOLUME_NA_AULA)
    return antes if antes[0] >= alvo else mudar_o_volume(d, alvo)


def calar_o_celular(d):
    """
    O volume de mídia em 0 de madrugada, no explorar do curso (P294 1) e antes de cada aula abrir (o vídeo pode
    começar a tocar sozinho): o celular não faz barulho à noite. O de antes fica guardado como o da aula e volta no
    fim (devolver_o_volume). (atual, máximo) depois, ou None sem o volume.
    """
    antes = volume_de_midia(d)
    if not antes:
        return None
    if estado_da_noite().get("volume_antes") is None:
        _anotar(volume_antes=antes[0])
    return antes if antes[0] == 0 else mudar_o_volume(d, 0)


def tocando_agora(texto):
    """Na saída do dumpsys media_session: algum app está tocando (ou carregando para tocar) um vídeo ou um som?"""
    estados = re.findall(r"state=PlaybackState \{state=(?:[A-Za-z_]+\()?(\d+)", texto or "")
    return any(int(estado) in (TOCANDO, CARREGANDO) for estado in estados)


def pausar_o_que_toca(d, pausa=None):
    """
    O que toca no celular, pausado pela tecla de mídia e conferido. True quando nada toca; False sem a leitura do
    Android ou com algo ainda tocando.
    """
    pausa = pausa or time.sleep
    for _ in range(3):
        texto = _saida(d, ["dumpsys", "media_session"])
        if not texto:
            return False
        if not tocando_agora(texto):
            return True
        _saida(d, ["input", "keyevent", TECLAS_DA_MIDIA["pausar"]])
        pausa(1)
    texto = _saida(d, ["dumpsys", "media_session"])
    return bool(texto) and not tocando_agora(texto)


def devolver_o_volume(d, pausa=None):
    """
    O volume de mídia de antes da aula, de volta; sem um guardado, nada. True se voltou. O celular fica no quarto
    do Rafael (pedido dele, 22/11/2026): o que toca nele é pausado antes, e, sem a certeza de que nada toca, o
    celular fica mudo, nunca alto, e o de antes volta na próxima vez que o robô usar o celular.
    """
    antes = estado_da_noite().get("volume_antes")
    if antes is None:
        return False
    if not pausar_o_que_toca(d, pausa):
        mudar_o_volume(d, 0)
        return False
    depois = mudar_o_volume(d, antes)
    if not depois or depois[0] != antes:
        return False
    _anotar(volume_antes=None)
    return True


class GravacaoEmFundo:
    """
    O scrcpy gravando enquanto a aula toca, sem janela e sem tocar no celular (comando_do_gravador). Para com
    o Ctrl+C dele, que fecha o arquivo direito; a saída dele, que traz o endereço do celular, vira só o
    motivo fixo da falha.
    """

    def __init__(self, alvo, destino, segundos, abrir=subprocess.Popen):
        ambiente = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        self.destino = destino
        self._saida = open(destino + ".saida", "w+", encoding="utf-8", errors="replace")
        self.processo = abrir(comando_do_gravador(alvo, segundos, destino), stdout=subprocess.DEVNULL,
                              stderr=self._saida, env=ambiente)

    def rodando(self):
        return self.processo.poll() is None

    def parar(self, espera=30):
        """Para a gravação e fecha o arquivo. (ok, motivo fixo). Parada antes (a gravação começada de novo), nada."""
        if self._saida.closed:
            return False, "o gravador já tinha parado"
        if self.rodando():
            self.processo.send_signal(signal.SIGINT)
            try:
                self.processo.wait(timeout=espera)
            except subprocess.TimeoutExpired:
                self.processo.kill()
                self.processo.wait(timeout=10)
        self._saida.seek(0)
        saida = self._saida.read()
        self._saida.close()
        os.remove(self._saida.name)
        if not os.path.exists(self.destino) or os.path.getsize(self.destino) == 0:
            return False, motivo_da_falha(saida)
        return True, "gravado"


# O fim da aula, pela sessão de mídia do Chrome: o vídeo que tocava e ficou parado (pausado, parado ou
# sem sessão) por PARADO_NO_FIM s, carregando por CARREGANDO_DEMAIS s, ou que voltou mais que
# VOLTA_DE_OUTRO s (o site começou outro vídeo, a aula seguinte, sozinho).
PARADO_NO_FIM = 15
CARREGANDO_DEMAIS = 120
VOLTA_DE_OUTRO = 30
# A volta só vale em LEITURAS_DA_VOLTA olhadas seguidas, e a leitura sem as horas do celular (midia_do_chrome) não conta: em
# 25/12/2026, a aula 348 do curso 25 parou aos 42 min de 58 com o vídeo tocando e já 5 s adiante da maior posição lida, por uma
# leitura só fora do lugar, e a gravação voltou do zero.
LEITURAS_DA_VOLTA = 2
# A aula curta (mais curta que VOLTA_DE_OUTRO) que o site emenda na seguinte: com a duração da lista, o vídeo que, perto
# do fim dela (FOLGA_DO_FIM), volta mais que VOLTA_PERTO_DO_FIM s até o começo (até COMECO_DE_OUTRO s) também é outro.
# Em 18/12/2026, a aula 54 do curso 2 (24 s) gravou também a 55 inteira e o começo da 56 (457 s). A volta pequena da
# sessão de mídia no meio do vídeo (o carregamento) não chega ao começo e não conta.
VOLTA_PERTO_DO_FIM = 5
COMECO_DE_OUTRO = 10
# O fim que a sessão de mídia não mostra como pausa: a plataforma nova emenda o conteúdo seguinte ("Próximo em 1
# segundo") e, quando ele não carrega ("A conexão ficou instável"), o Chrome segue dizendo que o vídeo toca, parado no
# último segundo. Com a duração da lista, o vídeo "tocando" que não anda a menos de NO_FIM_DA_SESSAO s do fim dela, por
# PARADO_NO_FIM s, também parou. Em 21/12/2026, a aula 91 do curso 25 (64 s) gravou 678 s, até o limite da duração
# mais FOLGA_DA_DURACAO, com o vídeo "tocando" em 64 s.
NO_FIM_DA_SESSAO = 2
# A duração que a lista do site traz errada: em 27/12/2026, a aula 12 do curso 31 (2 h e 2 min) estava lá com 1 segundo, e a gravação
# parou aos 10 min (FOLGA_DA_DURACAO), dada como inteira, com o vídeo tocando. O vídeo que segue andando, sem pular, mais de FOLGA_DO_FIM s
# depois da duração mostra que ela não serve: dali em diante, vale o fim que a sessão de mídia mostra ou, com ela "tocando" parada no
# último segundo, PRESO_SEM_DURACAO s sem andar.
PRESO_SEM_DURACAO = 60
# O pedaço que o vídeo pula sozinho: uns segundos depois do play, o site pode levar o vídeo ao ponto em que a aula tinha parado, com a 1ª
# posição lida no começo e a última no fim. A posição que anda mais que o relógio (COMECO_TOLERADO) em LEITURAS_DA_VOLTA leituras seguidas
# é um pulo.


class OlhoNaAula:
    """O que a gravação vê do vídeo da aula, olhada a olhada: quanto já tocou e se ele acabou."""

    # O começo do vídeo (NAO_DO_INICIO) só é conferido com a duração da lista.
    confere_o_comeco = False

    def __init__(self, duracao=None):
        self.tocou, self.maior, self.parado_desde, self.primeira = False, 0, None, None
        self.duracao, self.sem_fim_certo = duracao, False
        self.preso_desde = None
        self.voltas = 0
        self.ultima, self.pulou = None, False
        self.maior_em, self.suspeita, self.buraco = None, None, None

    def _conferir_o_pulo(self, posicao, segundos):
        """
        O pedaço da aula que o vídeo pulou para a frente (buraco: de que segundo a que segundo), visto em LEITURAS_DA_VOLTA leituras
        seguidas. Perto do fim dela, o que vem é o vídeo seguinte, que o site abre do ponto em que ele parou, e não falta nada.
        """
        if self.suspeita:
            quando, de, ate = self.suspeita
            no_fim = bool(self.duracao) and de + FOLGA_DO_FIM >= self.duracao
            if posicao - de > segundos - quando + COMECO_TOLERADO and not no_fim:
                self.buraco = self.buraco or (de, ate)
            self.suspeita = None
        elif self.maior_em is not None and posicao - self.maior > segundos - self.maior_em + COMECO_TOLERADO:
            self.suspeita = (self.maior_em, self.maior, posicao)

    def duracao_errada(self):
        """
        O vídeo seguiu mais de FOLGA_DO_FIM s depois da duração da lista? A dele é maior. O que pulou para a frente não conta: na aula
        curta, o site emenda a seguinte do ponto em que ela parou.
        """
        return bool(self.duracao) and not self.pulou and self.maior > self.duracao + FOLGA_DO_FIM

    def sem_a_duracao(self):
        """Dali em diante, sem a duração: o fim é o que a sessão de mídia mostra, ou PRESO_SEM_DURACAO s sem andar."""
        self.duracao, self.sem_fim_certo, self.preso_desde = None, True, None

    def _preso_no_fim(self, posicao, andou, segundos):
        """O vídeo "tocando" que não anda no fim dele (NO_FIM_DA_SESSAO) por PARADO_NO_FIM s parou; None até lá."""
        no_fim = self.sem_fim_certo or (self.duracao and posicao >= self.duracao - NO_FIM_DA_SESSAO)
        if andou or not no_fim:
            self.preso_desde = None
            return None
        if self.preso_desde is None:
            self.preso_desde = segundos
        espera = PRESO_SEM_DURACAO if self.sem_fim_certo else PARADO_NO_FIM
        return "o vídeo parou" if segundos - self.preso_desde >= espera else None

    def _outro_video(self, posicao):
        """O vídeo voltou ao começo de outro: mais que VOLTA_DE_OUTRO s, ou, perto do fim da aula, até o começo."""
        volta = self.maior - posicao
        perto_do_fim = bool(self.duracao) and self.maior + FOLGA_DO_FIM >= self.duracao
        return volta > VOLTA_DE_OUTRO or (perto_do_fim and volta > VOLTA_PERTO_DO_FIM and posicao <= COMECO_DE_OUTRO)

    def olhar(self, midia, segundos):
        """
        Com o estado do vídeo (midia_do_chrome) e o relógio em segundos: None enquanto a aula segue, ou o
        motivo fixo do fim ("o vídeo parou", "carregando demais", "outro vídeo começou").
        """
        if midia and midia["estado"] == "tocando":
            if midia.get("sem_hora"):       # toca, e a posição desta leitura não vale
                self.parado_desde = None
                return None
            if self.tocou and self._outro_video(midia["posicao"]):
                self.voltas += 1
                return "outro vídeo começou" if self.voltas >= LEITURAS_DA_VOLTA else None
            self.voltas = 0
            if self.primeira is None:
                self.primeira = midia["posicao"]
            if self.ultima and midia["posicao"] - self.ultima[1] > segundos - self.ultima[0] + COMECO_TOLERADO:
                self.pulou = True
            self._conferir_o_pulo(midia["posicao"], segundos)
            self.ultima = (segundos, midia["posicao"])
            andou = not self.tocou or midia["posicao"] > self.maior
            self.tocou, self.parado_desde = True, None
            if andou:
                self.maior_em = segundos
            self.maior = max(self.maior, midia["posicao"])
            return self._preso_no_fim(midia["posicao"], andou, segundos)
        self.preso_desde = None
        if not self.tocou:
            return None
        if self.parado_desde is None:
            self.parado_desde = segundos
        carregando = bool(midia) and midia["estado"] == "carregando"
        if segundos - self.parado_desde >= (CARREGANDO_DEMAIS if carregando else PARADO_NO_FIM):
            return "carregando demais" if carregando else "o vídeo parou"
        return None

    def de_novo(self):
        """Depois de mandar tocar de novo o vídeo que parou: a espera do parado recomeça."""
        self.parado_desde = self.preso_desde = None


# A aula aberta no Chrome, gravada do começo ao fim. A cada OLHADA_DA_AULA s, a gravação renova o sinal ao robô e
# confere o gravador, o pedido do celular, a hora e o vídeo. O gravador grava até AULA_MAIS_LONGA de uma vez ou, com a
# duração da lista, até ela e mais a FOLGA_DO_LIMITE, o que for maior: em 24/12/2026, a aula 328 do curso 25 tinha 4 h e
# 8 s, o gravador parou nas 4 h, e a aula inteira foi embora por 10 s. O que não está gravando ESPERA_DO_GRAVADOR s depois
# de ligar não grava (sem o som, o --require-audio o para logo).
OLHADA_DA_AULA = 3
AULA_MAIS_LONGA = 4 * 60 * 60
FOLGA_DO_LIMITE = 30 * 60
ESPERA_DO_GRAVADOR = 5
NAO_TOCOU = "a aula não começou a tocar"
# O vídeo que diz que toca e não sai do 1º quadro, nem com a página aberta de novo (cursos_guardados.acertar_o_comeco).
NAO_ANDOU = "o vídeo não andou no player, nem com a página aberta de novo"
# Com a duração da lista das aulas: o vídeo que já começou adiantado (o site lembra onde a pessoa parou) ou que parou
# antes do fim não fica inteiro na gravação, e a aula volta numa noite seguinte. Do início, a 1ª posição lida não passa
# do tempo desde que a página começou a abrir (mais COMECO_TOLERADO s); no fim, a maior chega a FOLGA_DO_FIM s da
# duração.
COMECO_TOLERADO = 10
FOLGA_DO_FIM = 20
NAO_DO_INICIO = "o vídeo não começou do início"
PULOU_UM_PEDACO = "o vídeo pulou um pedaço da aula"
# As aulas são gravadas na velocidade normal (P298 3). Em 28/12/2026, o player do curso 38 abria cada aula em 1,5x: a aula 6 (1376 s) saiu
# com 938 s, e a 1 (95 s), com 87 s, dentro das folgas do começo e do fim, ficou como inteira.
OUTRA_VELOCIDADE = "o vídeo não toca na velocidade normal"
SEM_O_VOLUME = "sem o volume de mídia"
ANTES_DO_FIM = "o vídeo parou antes do fim"
# O fim que a sessão de mídia do Chrome não mostra (o vídeo segue "tocando" depois do fim, ou parado num segundo): a
# gravação para quando passa da duração da lista mais FOLGA_DA_DURACAO, inteira se o vídeo foi lido até o fim, e o
# motivo leva o estado do vídeo e os segundos, para achar a causa. Em 10/12/2026, a aula 21 do curso 7 (uns 20 min)
# ficou 1 h 26 min gravando, sem o fim visto, até o explorar pedir o celular; sem a duração, o limite seria o do
# gravador (AULA_MAIS_LONGA, 4 h), com a gravação parada nesse tempo todo.
FOLGA_DA_DURACAO = 10 * 60
PASSOU_DA_DURACAO = "a gravação passou da duração da aula"
# O vídeo que para sozinho no meio, sem ninguém o pausar (a rede do celular, o player do site): em 23/12/2026, a aula 317
# do curso 25 parou em 5932 s de 7422 s, e 1 h 39 de gravação voltou do zero. Com o gravador ligado, o vídeo é mandado
# tocar de novo do ponto em que parou, pela tecla de mídia e, na vez seguinte, pelo play do player, até este tanto de
# vezes na aula; o que está carregando ganha outra espera. Fica na gravação só o tempo parado, e a aula sai inteira.
RETOMADAS_DO_VIDEO = 6
VIDEO_RETOMADO = "vídeo parado no meio, mandado tocar de novo"
DURACAO_ERRADA = "a duração da lista era menor que a do vídeo"


def no_video_pela_metade(fim):
    """
    O vídeo da aula não tocou do início ao fim (NAO_DO_INICIO, PULOU_UM_PEDACO, ANTES_DO_FIM ou PASSOU_DA_DURACAO, com os
    segundos, OUTRA_VELOCIDADE ou NAO_ANDOU)? A noite segue para a aula seguinte, e esta volta numa noite seguinte.
    """
    return fim.startswith((NAO_DO_INICIO, PULOU_UM_PEDACO, ANTES_DO_FIM, PASSOU_DA_DURACAO, OUTRA_VELOCIDADE, NAO_ANDOU))


def falta_tempo(gravados, duracao):
    """
    A certeza é pelo tempo gravado (pedido do Rafael, 27/12/2026): a gravação mais curta que a aula, com as folgas do começo e do fim, não a
    tem inteira, diga o que disser a posição do vídeo. Sem a duração da lista, não dá para dizer.
    """
    return bool(duracao) and gravados + COMECO_TOLERADO + FOLGA_DO_FIM < duracao


def passou_da_duracao(midia, maior, duracao):
    """O motivo da gravação que passou da duração da aula, com o estado do vídeo e os segundos (só números)."""
    estado = f"{midia['estado']}, em {midia['posicao']} s" if midia else "sem a sessão de mídia"
    return f"{PASSOU_DA_DURACAO} (o vídeo {estado}; o maior lido {maior} s de {duracao} s)"


def _madrugada_agora():
    return na_madrugada(db.ler_config("shopee_video", {}) or {})


# O gravador que não fica gravando ESPERA_DO_GRAVADOR s depois de ligar é ligado de novo uma vez, PAUSA_DO_GRAVADOR s
# depois. Checkup de 29/11/2026: 4 aulas ficaram pela metade num dia assim, todas ao ligar o gravador de novo logo
# depois de parar o de antes (a gravação começada de novo). O motivo fixo da saída dele vai junto da parada.
PAUSA_DO_GRAVADOR = 3
GRAVADOR_NAO_GRAVOU = "o gravador não ficou gravando"
GRAVADOR_NA_2A_VEZ = "gravador ligado na 2ª vez"


def _ligar_o_gravador(alvo, destino, maximo, abrir, pausa):
    """
    Liga o gravador e confere que ele ficou gravando; o que não ficou é ligado de novo uma vez, e o registro anota a 2ª
    vez que deu certo, com o motivo da 1ª. O celular continua como estava (mudo) até a volta. (gravação, "" ou
    GRAVADOR_NAO_GRAVOU com o motivo fixo da saída do gravador).
    """
    motivo = ""
    for vez in (1, 2):
        if vez == 2:
            pausa(PAUSA_DO_GRAVADOR)
        gravacao = GravacaoEmFundo(alvo, destino, maximo, abrir=abrir)
        pausa(ESPERA_DO_GRAVADOR)
        if gravacao.rodando():
            if vez == 2:
                registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, GRAVADOR_NA_2A_VEZ,
                                             f"a 1ª: {motivo}", ok=None)
            return gravacao, ""
        gravou, motivo = gravacao.parar()
        if gravou:
            motivo = "o gravador parou sozinho"
        if os.path.exists(destino):
            os.remove(destino)
    return gravacao, f"{GRAVADOR_NAO_GRAVOU} ({motivo})"


def gravar_com_o_celular_mudo(d, segundos, destino, pausa=None, abrir=subprocess.Popen):
    """
    A gravação do explorar com o celular mudo (toca_aula), como a da aula: o gravador liga primeiro, o que cala o alto-falante, e só
    então o volume da aula sobe; antes de ele parar, o celular fica mudo de novo. Com o volume em 0, o tutorial do TikTok sairia sem som,
    e, com ele alto antes do gravador, o quarto do Rafael o ouviria (31/12/2026). (ok, motivo fixo), como gravar.
    """
    pausa = pausa or time.sleep
    gravacao, problema = _ligar_o_gravador(getattr(d, "serial", ""), destino, segundos + FOLGA_DO_GRAVADOR, abrir, pausa)
    if problema:
        return False, problema
    try:
        subir_o_volume(d)
        pausa(segundos)
    finally:
        calar_o_celular(d)
        ok, motivo = gravacao.parar()
    return ok, motivo


def _gravar_de_novo(d, gravacao, alvo, destino, maximo, abrir, pausa):
    """
    A gravação começada de novo, com o vídeo da aula pausado no começo (voltar_ao_comeco): o celular fica mudo enquanto
    o gravador para e liga (sem ele gravando, o alto-falante toca), e o volume da aula volta só com o novo gravando.
    (gravação, "" ou o motivo fixo de não ter dado).
    """
    calar_o_celular(d)
    gravacao.parar()
    if os.path.exists(destino):
        # Só o vídeo: o lugar do player anotado ao lado vale para a gravação de novo, da mesma página.
        os.remove(destino)
    gravacao, porque = _ligar_o_gravador(alvo, destino, maximo, abrir, pausa)
    if porque:
        return gravacao, porque
    if not subir_o_volume(d):
        return gravacao, SEM_O_VOLUME
    return gravacao, ""


def _anotar_a_tela_cheia(deitada, porque):
    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, DEITADA if deitada else EM_PE_SEM_A_TELA_CHEIA,
                                 porque or "o vídeo da aula em tela cheia, com a tela deitada (P336 1)", ok=deitada)


def _endireitar_no_fim(d, endireitar):
    """A tela de volta em pé no fim do vídeo deitado; o erro do adb no meio vai ao registro, sem esconder o de antes."""
    try:
        endireitar(d)
    except Exception as erro:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, TELA_CHEIA_SEM_SAIR,
                                     f"erro: {type(erro).__name__}", ok=False)


def _deitar_o_video(d, gravacao, alvo, destino, maximo, abrir, pausa, deitar, endireitar, reiniciar):
    """
    O vídeo da aula, já conferido na página em pé, deitado em tela cheia (P336 1): pausado e com o celular mudo, ele vai
    à tela cheia com a tela deitada (deitar) e volta ao começo pelo Reiniciar (reiniciar), e a gravação começa de novo,
    já deitada (_gravar_de_novo). Sem a tela cheia deitada, a tela volta em pé (endireitar), e o vídeo volta ao começo e
    a gravação começa de novo em pé; sem nada tocado na tela (SEM_MEXER_NA_TELA) ou sem o vídeo pausado, a gravação de
    antes segue, com o volume da aula de volta. (gravação, deitada, recomecou, "" ou o motivo fixo de parar a aula).
    """
    if not pausar_o_que_toca(d, pausa):
        _anotar_a_tela_cheia(False, "a aula não pausou para deitar")
        return gravacao, False, False, ""
    calar_o_celular(d)
    porque = deitar(d)
    if porque in SEM_MEXER_NA_TELA:
        _anotar_a_tela_cheia(False, porque)
        return gravacao, False, False, "" if subir_o_volume(d) else SEM_O_VOLUME
    if not porque and not reiniciar(d):
        porque = "o vídeo não voltou ao começo na tela cheia"
    deitada = not porque
    if not deitada:
        endireitar(d)
        reiniciar(d)
    _anotar_a_tela_cheia(deitada, porque)
    gravacao, motivo = _gravar_de_novo(d, gravacao, alvo, destino, maximo, abrir, pausa)
    return gravacao, deitada, True, motivo


def gravar_a_aula(d, alvo, destino, ir_para_a_aula, tocar, pausa=None, relogio=None, abrir=subprocess.Popen,
                  madrugada=None, maximo=AULA_MAIS_LONGA, duracao=None, na_aula_certa=None, reiniciar=None,
                  deitar=None, endireitar=None, olho_do_video=None, caixa_do_video=None, antes_do_gravador=None):
    """
    A aula aberta no Chrome do celular e gravada em destino, do começo ao fim. A ordem protege o quarto do Rafael
    (pedido dele, 22/11/2026): o gravador liga antes e, gravando o som, deixa o alto-falante mudo; o volume sobe só
    com ele gravando; a aula abre (ir_para_a_aula) já com o gravador ligado, porque o vídeo pode começar a tocar
    sozinho com a página (23/11/2026), e tocar(d) dá o play quando ele não começou; no fim, a aula pausa e o volume
    volta antes de o gravador parar. O robô que pede o celular, a madrugada que acaba (3h45) e o gravador que cai
    param a aula, que fica pela metade (P295 1: ela volta depois, do início). Devolve (aberta, inteira, motivo fixo):
    aberta diz se a página da aula abriu; na aula sem vídeo, (True, False, SEM_VIDEO). maximo: o tempo máximo da
    gravação, em segundos (o teste de dia grava menos que a noite; o da noite cresce com a aula, FOLGA_DO_LIMITE).
    duracao: a da lista das aulas, em segundos; com ela, o gravador que para nos últimos segundos fecha a aula inteira,
    o vídeo que parou antes do fim fica pela metade, e o que não começou do início (o site lembra onde a aula parou)
    volta ao começo por reiniciar(d) (voltar_ao_comeco), uma vez, com a gravação começada de novo (_gravar_de_novo);
    antes disso, o que para sozinho no meio é mandado tocar de novo, na mesma gravação (RETOMADAS_DO_VIDEO);
    sem reiniciar, ou se ele não voltou, a gravação para logo e a aula fica pela metade; o que pula um pedaço no meio
    (PULOU_UM_PEDACO) volta ao começo do mesmo jeito, e a gravação mais curta que a aula nunca fica como inteira; e a
    gravação que passa dela
    mais FOLGA_DA_DURACAO sem o fim visto para (PASSOU_DA_DURACAO), inteira se o vídeo foi lido até o fim. A duração que o
    próprio vídeo já passou, tocando (DURACAO_ERRADA), deixa de valer, e a gravação segue até o fim dele.
    na_aula_certa(d): com o vídeo tocando, a página ainda é a da aula da vez? Sem ela, a gravação para: o vídeo que
    toca é o de outra aula (pedido do Rafael de 24/11/2026: nunca achar que viu a aula sem tê-la visto). deitar(d) e
    endireitar(d), com reiniciar: o vídeo conferido vai à tela cheia com a tela deitada e a gravação começa de novo do
    começo dele (P336 1, _deitar_o_video), e a tela volta em pé no fim, depois de o gravador parar (sair_da_tela_cheia).
    olho_do_video(duracao): o que vê o fim do vídeo (OlhoNaAula, ou o OlhoNoYoutube dos vídeos que as aulas recomendam,
    que confere o começo também sem a duração); caixa_do_video(tela): o lugar do vídeo para o recorte das fotos
    (anotar_o_player). antes_do_gravador(d): o passo que mostraria na tela o que não é da aula (a barra de endereço com
    as sugestões do Chrome, o app que estava na frente), feito antes de o gravador ligar, com o celular mudo; devolve
    (feito, o porquê), e o começo do vídeo conta desde ele.
    """
    pausa = pausa or time.sleep
    relogio = relogio or time.monotonic
    madrugada = madrugada or _madrugada_agora
    olho_do_video = olho_do_video or OlhoNaAula
    if duracao and maximo >= AULA_MAIS_LONGA:
        maximo = max(maximo, int(duracao) + FOLGA_DO_LIMITE)
    inicio = _texto(_agora())
    anotar_o_sinal()
    deitada = False
    aberta_em = relogio()
    if antes_do_gravador:
        feito, porque = antes_do_gravador(d)
        if not feito:
            return False, False, porque if porque in PARADAS_DA_AULA else f"a aula não abriu ({porque})"
    gravacao, porque = _ligar_o_gravador(alvo, destino, maximo, abrir, pausa)
    try:
        if porque:
            return False, False, porque
        if not subir_o_volume(d):
            return False, False, SEM_O_VOLUME
        if not antes_do_gravador:
            aberta_em = relogio()
        tipo, porque = ir_para_a_aula(d)
        if not tipo:
            return False, False, porque if porque in PARADAS_DA_AULA else f"a aula não abriu ({porque})"
        if tipo == SEM_VIDEO:
            return True, False, SEM_VIDEO
        if not tocar(d):
            return True, False, NAO_TOCOU
        if na_aula_certa and not na_aula_certa(d):
            return True, False, OUTRA_PAGINA
        if deitar and endireitar and reiniciar:
            gravacao, deitada, recomecou, porque = _deitar_o_video(d, gravacao, alvo, destino, maximo, abrir, pausa,
                                                                   deitar, endireitar, reiniciar)
            if porque:
                return True, False, porque
            if recomecou:
                # Do começo do vídeo, com a gravação começada de novo: o tempo do início conta daqui.
                aberta_em = relogio()
            if not tocar(d):
                return True, False, NAO_TOCOU
        anotar_o_player(d, destino, deitada, caixa_do_video)
        olho, comeco, comeco_conferido, reiniciada = olho_do_video(duracao), relogio(), False, False
        retomadas = 0
        while True:
            pausa(OLHADA_DA_AULA)
            anotar_o_sinal()
            if not gravacao.rodando():
                no_fim = bool(duracao) and olho.maior + FOLGA_DO_FIM >= duracao and not falta_tempo(relogio() - comeco, duracao)
                return True, no_fim, "o gravador parou no fim da aula" if no_fim else "o gravador parou no meio"
            if parada_pedida():
                return True, False, PARADA_POR_SINAL
            if pediram_o_celular(inicio):
                return True, False, "o robô pediu o celular"
            if not madrugada():
                return True, False, "a madrugada acabou"
            midia = midia_do_chrome(d)
            if midia and midia.get("velocidade"):
                return True, False, f"{OUTRA_VELOCIDADE} ({midia['velocidade']:g}x)"
            fim = olho.olhar(midia, relogio() - comeco)
            if duracao and olho.duracao_errada():
                registro_processos.registrar("curso", PROCESSO_DA_AULA, DURACAO_ERRADA, f"o vídeo em {olho.maior} s de {duracao} s")
                olho.sem_a_duracao()
                duracao = None
            adiantada = ""
            if (duracao or olho.confere_o_comeco) and olho.primeira is not None and not comeco_conferido:
                # Do início, o vídeo não pode ter tocado mais que o tempo desde que a página da aula começou a abrir.
                comeco_conferido = True
                if olho.primeira > relogio() - aberta_em + COMECO_TOLERADO:
                    adiantada = (f"{NAO_DO_INICIO} (em {olho.primeira} s de {duracao} s)" if duracao
                                 else f"{NAO_DO_INICIO} (em {olho.primeira} s)")
            if duracao and olho.buraco and not adiantada:
                adiantada = f"{PULOU_UM_PEDACO} (de {olho.buraco[0]} s a {olho.buraco[1]} s, de {duracao} s)"
            if adiantada:
                if reiniciada or not reiniciar or not reiniciar(d):
                    return True, False, adiantada
                # O vídeo está pausado no começo: a gravação começa de novo, sem o pedaço adiantado.
                reiniciada = True
                gravacao, porque = _gravar_de_novo(d, gravacao, alvo, destino, maximo, abrir, pausa)
                if porque:
                    return True, False, porque
                aberta_em = relogio()
                if not tocar(d):
                    return True, False, NAO_TOCOU
                olho, comeco, comeco_conferido = olho_do_video(duracao), relogio(), False
                continue
            if fim in ("o vídeo parou", "carregando demais") and duracao and olho.maior + FOLGA_DO_FIM < duracao \
                    and retomadas < RETOMADAS_DO_VIDEO:
                retomadas += 1
                registro_processos.registrar("curso", PROCESSO_DA_AULA, VIDEO_RETOMADO,
                                             f"{fim}, em {olho.maior} s de {duracao} s; vez {retomadas}")
                if fim == "o vídeo parou" and retomadas % 2:
                    _saida(d, ["input", "keyevent", TECLAS_DA_MIDIA["tocar"]])
                elif fim == "o vídeo parou":
                    tocar(d)
                else:
                    # Carregando sem andar: a pausa e o play de novo, no ponto em que ele está.
                    for tecla in ("pausar", "tocar"):
                        _saida(d, ["input", "keyevent", TECLAS_DA_MIDIA[tecla]])
                        pausa(1)
                olho.de_novo()
                continue
            if not fim and duracao and relogio() - comeco > duracao + FOLGA_DA_DURACAO + retomadas * CARREGANDO_DEMAIS:
                # O fim que a sessão de mídia não mostrou: inteira com o vídeo lido até o fim, pela metade sem ele.
                return True, olho.maior + FOLGA_DO_FIM >= duracao, passou_da_duracao(midia, olho.maior, duracao)
            if fim and fim != "carregando demais" and duracao and olho.maior + FOLGA_DO_FIM < duracao:
                # O porquê e onde o vídeo está agora: em 25/12/2026, a aula 348 do curso 25 parou aos 42 min de 58 sem dizer se ele
                # parou mesmo ou voltou atrás (a página recarregada), e cada caso tem outro conserto.
                onde = f", e ele está em {midia['posicao']} s" if midia else ", e o Chrome está sem vídeo"
                return True, False, f"{ANTES_DO_FIM} (em {olho.maior} s de {duracao} s): {fim}{onde}"
            if fim and fim != "carregando demais" and falta_tempo(relogio() - comeco, duracao):
                return True, False, f"{PULOU_UM_PEDACO} ({round(relogio() - comeco)} s gravados de {duracao} s)"
            if fim:
                return True, fim != "carregando demais", fim
    finally:
        # Primeiro a aula pausa e o volume volta (ou fica mudo), e só depois o gravador para: parado o gravador, o
        # alto-falante volta a tocar.
        try:
            pausar_o_que_toca(d, pausa)
            devolver_o_volume(d, pausa)
        finally:
            try:
                gravacao.parar()
            finally:
                if deitada:
                    # A tela volta em pé antes de tudo o que vem depois do vídeo (a página, os links, a Shopee).
                    _endireitar_no_fim(d, endireitar)


# --- A gravação dos vídeos do YouTube que as aulas recomendam (P349 1 e P350 1) ---
# O mapa de 19/12/2026 (curso:youtube:K, os 4 vídeos da lista): no Chrome do celular, o vídeo começa sozinho e mudo, com
# o aviso de som no alto do player (o botão "TOQUE PARA ATIVAR SOM"), e, mudo, não tem a sessão de mídia do Chrome; a
# conta não mostra anúncio. O aviso de som é o único toque (P350 1): o som liga, e a sessão de mídia aparece; o vídeo
# que ficar pausado depois dele volta pela tecla de mídia, sem toque na tela. O vídeo longo que a conta já tocou (o mapa
# tocou uns 85 s do 1º) abriria no ponto em que parou: o endereço vai com o começo pedido (COMECO_DO_VIDEO), e o 1º
# segundo fica de fora. Sem a duração, o fim é o vídeo que parou ou que voltou mais que VOLTA_NO_YOUTUBE s até o começo
# (COMECO_DE_OUTRO): o Short, que recomeça sozinho em laço, e o vídeo seguinte, que a reprodução automática abre no fim
# do longo. O endereço é escrito antes de o gravador ligar (escrever_o_video): na barra em edição, o Chrome mostra as
# sugestões dele (as pesquisas recentes), e, antes dele, a tela é a do app que estava na frente (em 19/12, o Eu da
# Shopee); gravado, o começo levaria isso ao Claude. O vídeo começa mudo, e o celular fica mudo até o gravador ligar.
AVISO_DE_SOM = re.compile(r"toque para ativar (?:o )?som|tap to unmute", re.I)
ID_DO_PLAYER_DO_YOUTUBE = "movie_player"
COMECO_DO_VIDEO = "t=1s"
ESPERA_DO_PLAYER_DO_YOUTUBE = 30
ESPERA_DO_SOM = 20
VOLTA_NO_YOUTUBE = 5
SEM_O_PLAYER_DO_YOUTUBE = "o player do YouTube não apareceu"


def endereco_do_comeco(endereco):
    """
    O endereço do vídeo com o começo pedido (COMECO_DO_VIDEO). O Short e o do TikTok sempre começam do início, e o endereço
    que já pede um ponto fica como está.
    """
    if "/shorts/" in endereco or re.search(r"[?&]t=", endereco) or ENDERECO_DO_TIKTOK.fullmatch(endereco):
        return endereco
    return f"{endereco}{'&' if '?' in endereco else '?'}{COMECO_DO_VIDEO}"


def caixa_do_youtube(tela):
    """A caixa [x1, y1, x2, y2] do player do YouTube na tela (o lugar do vídeo, para o recorte das fotos), ou None."""
    return next((list(no["caixa"]) for no in _nos(tela) if no["id"] == ID_DO_PLAYER_DO_YOUTUBE), None)


def aviso_de_som(tela):
    """O centro do aviso de som do player do YouTube (o botão que liga o som do vídeo que começou mudo), ou None."""
    player = caixa_do_youtube(tela)
    if not player:
        return None
    for no in _nos(tela):
        x, y = _centro(no["caixa"])
        if (no["clicavel"] and AVISO_DE_SOM.search(f"{no['texto']} {no['descricao']}")
                and player[0] <= x <= player[2] and player[1] <= y <= player[3]):
            return x, y
    return None


def escrever_o_video(d, endereco, pausa, enter=True):
    """
    O endereço do vídeo, com o começo pedido (endereco_do_comeco), escrito na barra da guia da frente
    (escrever_o_endereco), com o celular mudo antes (o vídeo começa sozinho). (True, "") com o Enter dado, ou, com
    enter=False, só escrito; (False, o porquê) sem ele.
    """
    if not calar_o_celular(d):
        return False, SEM_O_VOLUME
    escrito, porque, _tela = escrever_o_endereco(d, endereco_do_comeco(endereco), pausa, enter=enter)
    return escrito, porque


def esperar_o_player(d, pausa):
    """
    O player do YouTube esperado na tela até ESPERA_DO_PLAYER_DO_YOUTUBE s, sem toque na página. (COM_VIDEO, "") com
    ele; (None, SEM_O_PLAYER_DO_YOUTUBE) sem ele.
    """
    for _ in range(ESPERA_DO_PLAYER_DO_YOUTUBE // PASSO_DA_ESPERA):
        pausa(PASSO_DA_ESPERA)
        if caixa_do_youtube(d.dump_hierarchy()):
            return COM_VIDEO, ""
    return None, SEM_O_PLAYER_DO_YOUTUBE


def abrir_o_video(d, endereco, pausa):
    """
    O vídeo do YouTube aberto pela barra de endereço da guia da frente (escrever_o_video) e o player dele esperado
    (esperar_o_player). (COM_VIDEO, "") com o player na tela; (None, o porquê) sem ele.
    """
    escrito, porque = escrever_o_video(d, endereco, pausa)
    if not escrito:
        return None, porque
    return esperar_o_player(d, pausa)


def ligar_o_som(d, pausa):
    """
    O vídeo do YouTube tocando com o som, conferido pela sessão de mídia do Chrome: o que já toca com o som segue sem
    toque; o que toca mudo leva um toque, uma vez só, no aviso de som (P350 1); o que ficou pausado depois dele, a
    tecla de mídia de tocar, uma vez. True com o vídeo tocando.
    """
    tocado = tecla = False
    for _ in range(ESPERA_DO_SOM // PASSO_DA_ESPERA):
        midia = midia_do_chrome(d)
        if midia and midia["estado"] == "tocando":
            return True
        if not tocado:
            ponto = aviso_de_som(d.dump_hierarchy())
            if ponto:
                d.click(*ponto)
                tocado = True
        elif midia and midia["estado"] != "carregando" and not tecla:
            _saida(d, ["input", "keyevent", TECLAS_DA_MIDIA["tocar"]])
            tecla = True
        pausa(PASSO_DA_ESPERA)
    midia = midia_do_chrome(d)
    return bool(midia) and midia["estado"] == "tocando"


class OlhoNoYoutube(OlhoNaAula):
    """
    O que a gravação vê do vídeo do YouTube: como o da aula, e o vídeo que voltou mais que VOLTA_NO_YOUTUBE s até o
    começo (COMECO_DE_OUTRO) já é outro (o Short em laço ou o seguinte, da reprodução automática). O começo é conferido
    também sem a duração: o vídeo que começou adiantado não fica inteiro.
    """

    confere_o_comeco = True

    def _outro_video(self, posicao):
        volta = self.maior - posicao
        return super()._outro_video(posicao) or (volta > VOLTA_NO_YOUTUBE and posicao <= COMECO_DE_OUTRO)


# --- O tutorial do TikTok que uma aula recomenda ---
# O mapa de 31/12/2026: no Chrome do celular, o vídeo começa sozinho e mudo, com o "Cancelar silenciamento" no alto dele,
# às vezes atrás do convite do aplicativo, que sai pelo "Continuar na web"; com o som ligado, aparece a sessão de mídia do
# Chrome, como no YouTube. Ele toca uma vez só e para, com o botão de repetir desenhado no meio, que a leitura da tela não
# mostra: gravado depois de aberto, já tinha acabado, e as três gravações do teste saíram mudas. Por isso o endereço fica
# só escrito na barra antes de o gravador ligar, e o Enter vem com ele gravando: do vídeo, só os segundos até o toque no
# aviso ficam sem o som. Os dois toques são pelo texto, nunca no aplicativo, no perfil, no coração ou no comentário.
ID_DO_VIDEO_DO_TIKTOK = "sharing-main-video-el"
CONTINUAR_NA_WEB = "Continuar na web"
SOM_DO_TIKTOK = "Cancelar silenciamento"
SEM_O_VIDEO_DO_TIKTOK = "o vídeo do TikTok não apareceu"
ESPERA_DO_SOM_DO_TIKTOK = 30
TOQUES_NO_TIKTOK = 3


def caixa_do_tiktok(tela):
    """A caixa [x1, y1, x2, y2] do vídeo do TikTok na tela (o recorte das fotos), ou None."""
    return next((list(no["caixa"]) for no in _nos(tela) if no["id"] == ID_DO_VIDEO_DO_TIKTOK), None)


def toque_do_tiktok(tela):
    """
    (o texto, o centro) do que se toca por cima do vídeo do TikTok: o "Continuar na web" do convite do aplicativo, que
    tampa a página, ou o "Cancelar silenciamento"; None sem nenhum dos dois. Só o texto inteiro, dentro do vídeo.
    """
    video = caixa_do_tiktok(tela)
    if not video:
        return None
    for texto in (CONTINUAR_NA_WEB, SOM_DO_TIKTOK):
        for no in _nos(tela):
            x, y = _centro(no["caixa"])
            if no["texto"].strip() == texto and video[0] <= x <= video[2] and video[1] <= y <= video[3]:
                return texto, (x, y)
    return None


def abrir_o_tiktok(d, pausa):
    """
    O Enter do endereço já escrito na barra e o vídeo do TikTok esperado na tela, de segundo em segundo, sem toque nenhum.
    (COM_VIDEO, "") com ele; (None, SEM_O_VIDEO_DO_TIKTOK) sem ele.
    """
    dar_o_enter(d)
    for _ in range(ESPERA_DO_PLAYER_DO_YOUTUBE):
        pausa(1)
        if caixa_do_tiktok(d.dump_hierarchy()):
            return COM_VIDEO, ""
    return None, SEM_O_VIDEO_DO_TIKTOK


def ligar_o_som_do_tiktok(d, pausa):
    """
    O vídeo do TikTok tocando com o som, conferido pela sessão de mídia do Chrome, que só aparece com ele ligado: de segundo
    em segundo, porque o começo do vídeo passa mudo até o toque (toque_do_tiktok, até TOQUES_NO_TIKTOK vezes cada um). O que
    ficou pausado volta pela tecla de mídia, uma vez. True com o vídeo tocando.
    """
    toques, tecla = {}, False
    for _ in range(ESPERA_DO_SOM_DO_TIKTOK):
        midia = midia_do_chrome(d)
        if midia and midia["estado"] == "tocando":
            return True
        achado = toque_do_tiktok(d.dump_hierarchy())
        if achado and toques.get(achado[0], 0) < TOQUES_NO_TIKTOK:
            d.click(*achado[1])
            toques[achado[0]] = toques.get(achado[0], 0) + 1
        elif midia and midia["estado"] != "carregando" and not tecla:
            _saida(d, ["input", "keyevent", TECLAS_DA_MIDIA["tocar"]])
            tecla = True
        pausa(1)
    midia = midia_do_chrome(d)
    return bool(midia) and midia["estado"] == "tocando"


def gravar_o_video(d, alvo, destino, endereco, pausa=None, duracao=None, **outros):
    """
    O vídeo do YouTube de uma aula gravado como uma aula (gravar_a_aula): o endereço com o começo pedido escrito antes
    de o gravador ligar (escrever_o_video), o player esperado já gravando (esperar_o_player), o som ligado pelo aviso de
    som (ligar_o_som), o recorte das fotos no player do YouTube (caixa_do_youtube) e o fim visto pelo OlhoNoYoutube.
    Sem tela cheia, sem o Reiniciar e sem a conferência da página: o único toque é o aviso de som (P350 1). O do TikTok
    segue o mesmo caminho com as peças da página dele, e o Enter vem só com o gravador ligado. Devolve
    (aberto, inteiro, motivo fixo), como gravar_a_aula.
    """
    pausa = pausa or time.sleep
    if ENDERECO_DO_TIKTOK.fullmatch(endereco):
        return gravar_a_aula(d, alvo, destino, lambda celular: abrir_o_tiktok(celular, pausa),
                             lambda celular: ligar_o_som_do_tiktok(celular, pausa), pausa=pausa, duracao=duracao,
                             antes_do_gravador=lambda celular: escrever_o_video(celular, endereco, pausa, enter=False),
                             olho_do_video=OlhoNoYoutube, caixa_do_video=caixa_do_tiktok, **outros)
    return gravar_a_aula(d, alvo, destino, lambda celular: esperar_o_player(celular, pausa),
                         lambda celular: ligar_o_som(celular, pausa), pausa=pausa, duracao=duracao,
                         antes_do_gravador=lambda celular: escrever_o_video(celular, endereco, pausa),
                         olho_do_video=OlhoNoYoutube, caixa_do_video=caixa_do_youtube, **outros)


# As aulas gravadas ficam no servidor só como a fala e as fotos da tela, em folhas, com o texto de cada uma (o vídeo sai
# logo depois), até o Claude ler: o cursos_robo.yml leva as mais velhas, cifradas, num pacote de até TAMANHO_DO_PACOTE
# (o GitHub não aceita arquivo de mais de 100 MB), e o apagar tira do servidor as que foram no pacote. A aula que
# sozinha passa do pacote (a de horas) vai em partes, uma por pacote (PARTE_DA_AULA: o nome dela e o número da última
# folha da parte): os textos dela em toda parte e as folhas que couberem, na ordem; o apagar de uma parte tira só as
# folhas dela, e a aula fica no servidor até a última parte, para o Claude ver a aula inteira (pedido do Rafael,
# 28/11/2026).
PASTA_DAS_AULAS = os.path.expanduser("~/shopee_video/aulas")
NOME_DA_AULA = re.compile(r"\d{8}-\d{6}-c\d{2}-a\d{3}")
PARTE_DA_AULA = re.compile(r"(\d{8}-\d{6}-c\d{2}-a\d{3})-(\d{4,5})")
FOLHA_DA_AULA = re.compile(r"telas_(\d+)\.jpg")
TAMANHO_DO_PACOTE = 40 * 1024 * 1024


# A pasta sem o aula.json, que é gravado por último, ainda está sendo escrita pelo ajudante: com o curso o dia todo
# (P332 1), a exportação roda no meio da gravação, e essa pasta não vai ao pacote nem sai no apagar (sairia pela
# metade). A que ficou assim por mais de PELA_METADE_ATE, de um processo que parou no meio, vai ao pacote como está
# (o Claude vê que veio pela metade) e sai no apagar: o disco não guarda pasta esquecida. A que já tem uma pasta mais
# nova da mesma aula, pronta, não espera as horas (_lida_de_novo): o processo que a escrevia parou, e a aula foi lida
# de novo. Em 13/12/2026, uma pasta assim, de uma leitura que parou no meio e foi feita de novo, segurou o pacote das
# 32 aulas seguintes por horas.
PELA_METADE_ATE = 6 * 3600


def _lida_de_novo(caminho):
    """
    Há uma pasta mais nova da mesma aula, pronta (com o aula.json), fora a dos segundos pedidos e a da página dela: esta, sem
    ele, sobrou de um processo que parou no meio. O ajudante lê uma gravação por vez, e a que caiu volta a ler a mesma
    gravação numa pasta nova. A página não diz nada do vídeo: o Claude a relê quando quer. Em 26/12/2026, a da aula 83 do
    curso 26, relida enquanto o ajudante lia o vídeo dela, fez a pasta dele sair no apagar, e a aula foi gravada de novo.
    """
    pai, nome = os.path.split(caminho)
    if not NOME_DA_AULA.fullmatch(nome):
        return False
    aula = nome.split("-", 2)[2]
    for outra in os.listdir(pai):
        if outra <= nome or not NOME_DA_AULA.fullmatch(outra) or outra.split("-", 2)[2] != aula:
            continue
        resumo = os.path.join(pai, outra, "aula.json")
        if not os.path.isfile(resumo):
            continue
        try:
            with open(resumo, encoding="utf-8") as entrada:
                tipo = json.load(entrada).get("tipo")
        except (OSError, ValueError, AttributeError):
            continue
        if tipo not in (SEGUNDOS_PEDIDOS, PAGINA_DA_VIDEOAULA):
            return True
    return False


def _sendo_escrita(caminho, agora=None):
    """
    A pasta da aula ainda está sendo escrita: sem o aula.json, mexida há menos de PELA_METADE_ATE e sem uma pasta mais
    nova da mesma aula já pronta (_lida_de_novo).
    """
    if os.path.isfile(os.path.join(caminho, "aula.json")):
        return False
    if _lida_de_novo(caminho):
        return False
    mexida = max((os.path.getmtime(os.path.join(raiz, nome)) for raiz, _, nomes in os.walk(caminho) for nome in nomes),
                 default=os.path.getmtime(caminho))
    return (time.time() if agora is None else agora) - mexida < PELA_METADE_ATE


# Todos os segundos de cada aula (P337 1, resposta do Rafael em 29/11/2026: "vou confiar q na 1 seria o suficiente"):
# o vídeo leve de um quadro por segundo (videos.video_dos_segundos) em PASTA_DOS_SEGUNDOS, um por aula (cCC-aAAA.mp4),
# guardado até o check ou o refazer da aula (conferir_as_aulas), nunca mais de DIAS_DOS_SEGUNDOS dias nem com o disco
# acima de LIMITE_DO_DISCO (pedido do Rafael: o servidor não pode lotar). O Claude puxa dele os segundos que quiser
# (puxar_os_segundos, até MAXIMO_DE_SEGUNDOS por pedido), que vão à pasta das aulas como uma aula do tipo
# SEGUNDOS_PEDIDOS e seguem no pacote seguinte, como as outras.
PASTA_DOS_SEGUNDOS = os.path.expanduser("~/shopee_video/segundos")
DIAS_DOS_SEGUNDOS = 7
SEGUNDOS_PEDIDOS = "segundos pedidos"
MAXIMO_DE_SEGUNDOS = 300
SEM_OS_SEGUNDOS = "sem o vídeo de todos os segundos (a aula já teve o check ou não gravou)"


def arquivo_dos_segundos(curso, aula):
    """O vídeo de todos os segundos de uma aula (o curso e a aula pelos números da lista)."""
    return os.path.join(PASTA_DOS_SEGUNDOS, f"c{int(curso):02d}-a{int(aula):03d}.mp4")


def limpar_os_segundos(agora=None):
    """Tira os vídeos de todos os segundos com mais de DIAS_DOS_SEGUNDOS dias. Devolve quantos saíram."""
    if not os.path.isdir(PASTA_DOS_SEGUNDOS):
        return 0
    limite, saem = _agora(agora).timestamp() - DIAS_DOS_SEGUNDOS * 86400, 0
    for nome in os.listdir(PASTA_DOS_SEGUNDOS):
        caminho = os.path.join(PASTA_DOS_SEGUNDOS, nome)
        if os.path.isfile(caminho) and os.path.getmtime(caminho) < limite:
            os.remove(caminho)
            saem += 1
    return saem


def tirar_os_segundos(curso, aula):
    """Tira o vídeo de todos os segundos de uma aula (o check ou o refazer dela). True quando havia."""
    caminho = arquivo_dos_segundos(curso, aula)
    if not os.path.isfile(caminho):
        return False
    os.remove(caminho)
    return True


def guardar_os_segundos(arquivo, curso, aula, recorte=None, agora=None):
    """
    Todos os segundos da aula gravada no vídeo leve (a regra no alto de PASTA_DOS_SEGUNDOS). Devolve os MB dele, ou
    None quando ficou sem (o disco acima do limite, o vídeo que não abre).
    """
    limpar_os_segundos(agora)
    if disco_usado() >= LIMITE_DO_DISCO:
        return None
    os.makedirs(PASTA_DOS_SEGUNDOS, exist_ok=True)
    destino = arquivo_dos_segundos(curso, aula)
    if not videos.video_dos_segundos(arquivo, destino, recorte):
        return None
    return round(os.path.getsize(destino) / (1024 * 1024), 1)


def segundos_pedidos(texto):
    """
    Os segundos que o Claude pede, por aula: "4:10:750-765,790;4:11:60" dá {(4, 10): [750, ..., 765, 790], (4, 11):
    [60]}. ValueError no texto fora desse formato ou no trecho de mais de MAXIMO_DE_SEGUNDOS (só números vão ao log
    público do cursos_robo.yml).
    """
    pedidos = {}
    for parte in filter(None, (pedaco.strip() for pedaco in (texto or "").split(";"))):
        achado = re.fullmatch(r"(\d+):(\d+):([\d,\-\s]+)", parte)
        if not achado:
            raise ValueError(parte)
        segundos = pedidos.setdefault((int(achado.group(1)), int(achado.group(2))), set())
        for trecho in filter(None, (pedaco.strip() for pedaco in achado.group(3).split(","))):
            de, _traco, ate = trecho.partition("-")
            de, ate = int(de), int(ate or de)
            if ate < de or ate - de >= MAXIMO_DE_SEGUNDOS:
                raise ValueError(trecho)
            segundos.update(range(de, ate + 1))
    return {chave: sorted(segundos) for chave, segundos in pedidos.items()}


def puxar_os_segundos(texto, agora=None, ler=None):
    """
    Os segundos que o Claude pede do vídeo de todos os segundos de cada aula (P337 1), na pasta das aulas como uma aula
    do tipo SEGUNDOS_PEDIDOS: as folhas dos quadros (telas_NNN.jpg, com o minuto em cima), o telas.txt com o texto da
    tela de cada um e o aula.json só de números; até MAXIMO_DE_SEGUNDOS no pedido. Devolve [(curso, aula, quantos,
    porque)], o porquê vazio quando saiu.
    """
    ler, momento = ler or texto_da_tela, _agora(agora)
    resultado, restam = [], MAXIMO_DE_SEGUNDOS
    for (curso, aula), segundos in sorted(segundos_pedidos(texto).items()):
        video = arquivo_dos_segundos(curso, aula)
        if not os.path.isfile(video):
            resultado.append((curso, aula, 0, SEM_OS_SEGUNDOS))
            continue
        segundos = segundos[:restam]
        if not segundos:
            resultado.append((curso, aula, 0, f"o pedido passou de {MAXIMO_DE_SEGUNDOS} segundos"))
            continue
        restam -= len(segundos)
        pasta = os.path.join(PASTA_DAS_AULAS, f"{momento:%Y%m%d-%H%M%S}-c{curso:02d}-a{aula:03d}")
        os.makedirs(pasta, exist_ok=True)
        quadros = videos.quadros_dos_segundos(video, segundos, pasta)
        if not quadros:
            shutil.rmtree(pasta, ignore_errors=True)
            resultado.append((curso, aula, 0, "nenhum dos segundos pedidos está no vídeo"))
            continue
        textos = {segundo: ler(os.path.join(pasta, nome)) for segundo, nome in quadros}
        folhas = videos.folhas_das_fotos(quadros, pasta)
        for _segundo, nome in quadros:
            os.remove(os.path.join(pasta, nome))
        with open(os.path.join(pasta, "telas.txt"), "w", encoding="utf-8") as saida:
            saida.write("Os segundos pedidos pelo Claude, do vídeo de todos os segundos da aula, na ordem: o minuto, a "
                        "folha e o quadro nela (de cima para baixo) e o texto da tela, lido pelo servidor.\n")
            for nome_da_folha, da_folha in folhas:
                for lugar, segundo in enumerate(da_folha, 1):
                    saida.write(f"\n[{videos.minuto_do_video(segundo)}] {nome_da_folha}, quadro {lugar}\n")
                    if textos.get(segundo):
                        saida.write(f"  tela: {textos[segundo]}\n")
        info = {"curso": curso, "aula": aula, "gravada_em": _texto(momento), "tipo": SEGUNDOS_PEDIDOS,
                "pedidos": len(segundos), "quadros": len(quadros), "folhas": len(folhas)}
        with open(os.path.join(pasta, "aula.json"), "w", encoding="utf-8") as saida:
            json.dump(info, saida, ensure_ascii=False, indent=1)
        resultado.append((curso, aula, len(quadros), ""))
    return resultado


def aulas_guardadas():
    """Os nomes das pastas das aulas guardadas, das mais velhas às mais novas, sem a que ainda está sendo escrita."""
    if not os.path.isdir(PASTA_DAS_AULAS):
        return []
    return sorted(nome for nome in os.listdir(PASTA_DAS_AULAS)
                  if NOME_DA_AULA.fullmatch(nome) and os.path.isdir(os.path.join(PASTA_DAS_AULAS, nome))
                  and not _sendo_escrita(os.path.join(PASTA_DAS_AULAS, nome)))


def trechos_sem_som(arquivo, segundos):
    """
    [[início, fim]], em segundos inteiros, de cada trecho sem som nenhum da gravação, do primeiro ao último segundo dela; [] sem nenhum e
    None quando não dá para medir. O que falta de som da aula sai deles (falta_de_som).
    """
    trechos = videos.trechos_sem_som(arquivo, minimo=5)
    if trechos is None:
        return None
    return [[round(inicio), round(fim if fim is not None else max(segundos or 0, inicio))] for inicio, fim in trechos]


def falta_de_som(info, segundos_da_aula=None):
    """
    (quantos segundos da aula ficaram sem som, [início, fim] do maior trecho) pelos números do aula.json dela (info). O gravador liga antes
    do play e para depois do fim: esses pedaços não contam (ANTES_DO_PLAY e DEPOIS_DO_FIM). O vídeo que para para carregar segue do mesmo
    ponto: com a duração certa da aula (segundos_da_aula), o que tem som ainda fecha com ela, e nada falta. (0, None) com o som inteiro.
    """
    gravados, calados = info.get("segundos") or 0, info.get("sem_som") or []
    faltas = []
    for inicio, fim in calados:
        perdoado = ANTES_DO_PLAY if inicio <= 1 else DEPOIS_DO_FIM if fim >= gravados - 1 else 0
        faltas.append((fim - inicio - perdoado, [inicio, fim]))
    faltas = [falta for falta in faltas if falta[0] > 0]
    falta = sum(segundos for segundos, _trecho in faltas)
    if segundos_da_aula:
        com_som = gravados - sum(fim - inicio for inicio, fim in calados)
        falta = min(falta, max(0, segundos_da_aula - com_som))
    return (falta, max(faltas)[1]) if falta else (0, None)


def guardar_a_aula(arquivo, curso, aula, fim, agora=None):
    """
    A aula gravada vira, na pasta das aulas, a fala (fala.txt) e as fotos da tela com o texto de cada uma (as folhas
    telas_NNN.jpg e o telas.txt, recortadas no vídeo da aula pelo lugar anotado na gravação, P331 1), com o aula.json só
    de números (o curso e a aula pela posição, nunca o nome), e todos os segundos no vídeo leve, até o check (P337 1);
    o vídeo gravado sai logo depois (P290 1: o disco não enche). Devolve (pasta, aula.json).
    """
    medidos = numeros(arquivo)
    momento = _agora(agora)
    os.makedirs(PASTA_DAS_AULAS, exist_ok=True)
    pasta = os.path.join(PASTA_DAS_AULAS, f"{momento:%Y%m%d-%H%M%S}-c{int(curso):02d}-a{int(aula):03d}")
    os.makedirs(pasta, exist_ok=True)
    recorte = recorte_do_player(arquivo)
    contagem = {}
    folhas, palavras, fotos = aula_para_o_claude(arquivo, pasta, recorte, numeros=contagem)
    # P337 1: todos os segundos ficam no vídeo leve até o check (os MB dele, ou None sem ele).
    todos = guardar_os_segundos(arquivo, curso, aula, recorte, agora)
    porque, sem_som = problema(medidos, palavras), trechos_sem_som(arquivo, medidos.get("segundos"))
    sem_voz = porque == SOM_MUDO and sem_voz_na_pagina(curso, medidos, sem_som)
    # As candidatas acima das fotos dizem que a aula chegou na trava do videos.FOTOS_POR_MINUTO.
    info = {"curso": int(curso), "aula": int(aula), "gravada_em": _texto(momento), "fim": fim,
            "segundos": medidos.get("segundos"), "som": medidos.get("som"), "brilho": medidos.get("brilho"),
            "folhas": folhas, "fotos": fotos, "fotos_candidatas": contagem.get("candidatas"),
            "fotos_repetidas": contagem.get("repetidas"), "fotos_parecidas": contagem.get("parecidas"),
            "recortada": bool(recorte),
            "deitada": video_deitado(arquivo), "palavras": palavras, "problema": "" if sem_voz else porque,
            "sem_som": sem_som, "todos_os_segundos": todos, **({"sem_voz": True} if sem_voz else {})}
    with open(os.path.join(pasta, "aula.json"), "w", encoding="utf-8") as saida:
        json.dump(info, saida, ensure_ascii=False, indent=1)
    apagar_a_gravacao(arquivo)
    return pasta, info


def _tamanho(pasta):
    return sum(os.path.getsize(os.path.join(raiz, nome)) for raiz, _, nomes in os.walk(pasta) for nome in nomes)


def _ate(ate):
    """(aula, última folha) de um nome do pacote: a parte de uma aula (PARTE_DA_AULA) ou a aula, com a folha None."""
    achado = PARTE_DA_AULA.fullmatch(ate or "")
    return (achado.group(1), int(achado.group(2))) if achado else (ate or None, None)


def _folhas_da_aula(nome):
    """As folhas das fotos que ainda estão na pasta da aula: [(número, arquivo)], na ordem."""
    caminho = os.path.join(PASTA_DAS_AULAS, nome)
    folhas = [(int(achado.group(1)), arquivo) for arquivo in os.listdir(caminho)
              if (achado := FOLHA_DA_AULA.fullmatch(arquivo)) and os.path.isfile(os.path.join(caminho, arquivo))]
    return sorted(folhas)


def _ate_a_folha_que_cabe(nome):
    """
    A última folha da 1ª parte da aula que não cabe inteira num pacote (os textos e as folhas, na ordem, até o tamanho,
    ao menos uma); None quando ela cabe inteira ou não tem folhas para dividir.
    """
    caminho = os.path.join(PASTA_DAS_AULAS, nome)
    folhas = _folhas_da_aula(nome)
    if len(folhas) < 2:
        return None
    tamanho = _tamanho(caminho) - sum(os.path.getsize(os.path.join(caminho, arquivo)) for _n, arquivo in folhas)
    ultima = folhas[0][0]
    for numero, arquivo in folhas:
        tamanho += os.path.getsize(os.path.join(caminho, arquivo))
        if tamanho > TAMANHO_DO_PACOTE:
            return ultima
        ultima = numero
    return None


def _primeira_sendo_escrita():
    """O nome da pasta de aula mais velha que o ajudante ainda está escrevendo (_sendo_escrita), ou None."""
    if not os.path.isdir(PASTA_DAS_AULAS):
        return None
    escrevendo = [nome for nome in os.listdir(PASTA_DAS_AULAS)
                  if NOME_DA_AULA.fullmatch(nome) and os.path.isdir(os.path.join(PASTA_DAS_AULAS, nome))
                  and _sendo_escrita(os.path.join(PASTA_DAS_AULAS, nome))]
    return min(escrevendo) if escrevendo else None


def partes_do_pacote(ate=None):
    """
    O próximo pacote para o Claude: [(aula, última folha)] das mais velhas, até TAMANHO_DO_PACOTE e `ate` (o nome que o
    `ultima` deu); a última folha é None para a aula inteira. A aula que sozinha passa do pacote vai em partes
    (PARTE_DA_AULA), cada uma sozinha num pacote; a sem folhas para dividir vai inteira, como antes. Com a parte em
    `ate`, vai também o que o apagar tira junto dela: as aulas mais velhas que ela, inteiras. O pacote para antes da
    aula mais velha que ainda está sendo escrita (_primeira_sendo_escrita).
    """
    ate_aula, ate_folha = _ate(ate)
    guardadas = aulas_guardadas()
    if ate_folha is not None:
        mais_velhas = [(nome, None) for nome in guardadas if nome < ate_aula]
        return mais_velhas + ([(ate_aula, ate_folha)] if ate_aula in guardadas else [])
    # A pasta leva a hora em que o ajudante começou a escrevê-la, e a que ele ainda escreve (o vídeo de uma aula longa)
    # pode ser mais velha que uma já guardada (a página da aula seguinte). Sem parar antes dela, o apagar, que tira
    # tudo até a mais nova do pacote, tirava a que ficasse pronta entre o exportar e o apagar, sem ela ter ido ao
    # Claude (o vídeo da aula 11 do curso 4, em 29/11/2026).
    escrevendo = _primeira_sendo_escrita()
    escolhidas, tamanho = [], 0
    for nome in guardadas:
        if (ate_aula and nome > ate_aula) or (escrevendo and nome > escrevendo):
            break
        do_nome = _tamanho(os.path.join(PASTA_DAS_AULAS, nome))
        if escolhidas and tamanho + do_nome > TAMANHO_DO_PACOTE:
            break
        if not escolhidas and ate_aula is None and do_nome > TAMANHO_DO_PACOTE:
            ultima = _ate_a_folha_que_cabe(nome)
            if ultima is not None:
                return [(nome, ultima)]
        escolhidas.append((nome, None))
        tamanho += do_nome
    return escolhidas


def nome_do_pacote(parte):
    """O nome da (aula, última folha) para o `ultima` e o apagar: a aula, ou ela e o número da folha (PARTE_DA_AULA)."""
    nome, folha = parte
    return nome if folha is None else f"{nome}-{folha:04d}"


def aulas_do_pacote(ate=None):
    """As aulas do próximo pacote para o Claude (partes_do_pacote), só os nomes das pastas."""
    return [nome for nome, _folha in partes_do_pacote(ate)]


def mapa_para_o_claude(mapa=None):
    """
    O mapa sem os endereços, para o pacote do Claude (mapa.json): os cursos na ordem, com a lista das aulas lida da aba
    Módulos (os módulos, os nomes e as durações), o que a noite já guardou de cada uma e o check do Claude. É de onde
    sai a lista das aulas com o check de cada uma, no relatório da manhã (pedido do Rafael de 24/11/2026).
    """
    mapa = mapa or mapa_das_aulas()
    cursos = {}
    for posicao in TODOS_OS_CURSOS:
        curso = mapa["cursos"].get(str(posicao)) or {}
        lista = [{chave: valor for chave, valor in aula.items() if chave != "endereco"} for aula in curso.get("lista") or []]
        cursos[str(posicao)] = {"lista": lista, "lista_em": curso.get("lista_em", "")}
        if curso.get("produto"):
            # O curso da plataforma nova: o produto dele na lista de compras (o pacote vai cifrado ao Claude).
            cursos[str(posicao)]["produto"] = curso["produto"]
        if curso.get("lista_sem_bater"):
            cursos[str(posicao)]["lista_sem_bater"] = curso["lista_sem_bater"]
    return {"ordem": list(TODOS_OS_CURSOS), "cursos": cursos}


def tem_lista(mapa=None):
    """
    Algum curso já tem a lista das aulas no mapa, ou a cópia da que não bateu com o site (o exportar leva o mapa ao
    Claude mesmo sem aula guardada)?
    """
    mapa = mapa or mapa_das_aulas()
    return any((curso or {}).get("lista") or (curso or {}).get("lista_sem_bater") for curso in mapa["cursos"].values())


# --- As anotações do Claude (P354 1) ---
# O material do PDF do fim do curso: o Claude cifra o lote (bz2 e a chave do servidor) e o manda pelo cursos_robo.yml, e
# ele fica no banco, que vai no backup de cada dia, porque a pasta do Claude some quando a máquina da sessão troca. Volta
# aberto em todo pacote das aulas. DECISOES.md, Trabalho com o Claude.
NOME_DAS_NOTAS = re.compile(r"[0-9a-z_]{1,40}")


def _criar_a_tabela_das_notas(con):
    con.execute("CREATE TABLE IF NOT EXISTS notas_do_claude (nome TEXT PRIMARY KEY, guardada_em TEXT, cifrado TEXT)")


def _abrir_as_notas(cifrado, valor_chave=None):
    """O texto de um lote; None quando ele não abre com a chave do servidor (chegou cortado ou é de outra chave)."""
    from cryptography.fernet import Fernet, InvalidToken
    import registro_privado
    try:
        return bz2.decompress(Fernet(valor_chave or registro_privado.chave()).decrypt(cifrado.encode())).decode()
    except (InvalidToken, ValueError, OSError):
        return None


def guardar_as_notas(nome, cifrado, valor_chave=None, agora=None):
    """
    Guarda um lote das anotações do Claude, ainda cifrado; o mesmo nome troca o que estava. Devolve quantas letras ele tem
    aberto, ou None quando o nome não serve ou o texto não abre: nada é gravado, e o Claude manda de novo.
    """
    cifrado = (cifrado or "").strip()
    texto = _abrir_as_notas(cifrado, valor_chave) if NOME_DAS_NOTAS.fullmatch(nome or "") else None
    if not texto:
        return None
    with db.conexao() as con:
        _criar_a_tabela_das_notas(con)
        con.execute("INSERT OR REPLACE INTO notas_do_claude (nome, guardada_em, cifrado) VALUES (?, ?, ?)",
                    (nome, _texto(_agora(agora)), cifrado))
    return len(texto)


def notas_guardadas(valor_chave=None):
    """{nome: o texto aberto} dos lotes guardados que abrem com a chave de agora."""
    with db.conexao() as con:
        _criar_a_tabela_das_notas(con)
        linhas = con.execute("SELECT nome, cifrado FROM notas_do_claude ORDER BY nome").fetchall()
    abertas = {nome: _abrir_as_notas(cifrado, valor_chave) for nome, cifrado in linhas}
    return {nome: texto for nome, texto in abertas.items() if texto}


def pacote_das_aulas(ate=None):
    """
    O zip das aulas do próximo pacote, em bytes, com o mapa sem os endereços (mapa.json) e as anotações do Claude
    guardadas (notas_<nome>.md). A parte de uma aula leva os textos dela, as folhas até a última da parte e o
    parte.json: as folhas que vieram e as que ficam para a próxima.
    """
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as arquivo_zip:
        arquivo_zip.writestr("mapa.json", json.dumps(mapa_para_o_claude(), ensure_ascii=False, indent=1))
        for nome, texto in notas_guardadas().items():
            arquivo_zip.writestr(f"notas_{nome}.md", texto)
        for nome, ultima in partes_do_pacote(ate):
            vieram = []
            for raiz, _, arquivos in os.walk(os.path.join(PASTA_DAS_AULAS, nome)):
                for arquivo in arquivos:
                    folha = FOLHA_DA_AULA.fullmatch(arquivo)
                    if ultima is not None and folha and int(folha.group(1)) > ultima:
                        continue
                    if folha:
                        vieram.append(int(folha.group(1)))
                    caminho = os.path.join(raiz, arquivo)
                    arquivo_zip.write(caminho, os.path.relpath(caminho, PASTA_DAS_AULAS))
            if ultima is not None:
                ficam = [numero for numero, _arquivo in _folhas_da_aula(nome) if numero > ultima]
                parte = {"folhas": [min(vieram), max(vieram)] if vieram else [], "ficam_para_a_proxima": len(ficam)}
                arquivo_zip.writestr(f"{nome}/parte.json", json.dumps(parte, ensure_ascii=False))
    return memoria.getvalue()


def cifrado_das_aulas(ate=None):
    """O pacote das aulas cifrado com a chave do servidor (a do registro_privado)."""
    from cryptography.fernet import Fernet
    import registro_privado   # aqui dentro: só a exportação precisa da chave
    return Fernet(registro_privado.chave()).encrypt(pacote_das_aulas(ate)).decode("ascii")


def apagar_aulas(ate):
    """
    Tira do servidor as aulas até `ate` (a mais nova do pacote exportado). Devolve quantas saíram inteiras. Com a parte
    de uma aula em `ate` (PARTE_DA_AULA), saem as mais velhas que ela e, dela, só as folhas da parte (apagar_a_parte).
    """
    ate_aula, ate_folha = _ate(ate)
    saem = [nome for nome in aulas_guardadas() if nome <= ate_aula and (ate_folha is None or nome < ate_aula)]
    for nome in saem:
        shutil.rmtree(os.path.join(PASTA_DAS_AULAS, nome), ignore_errors=True)
    if ate_folha is not None:
        apagar_a_parte(ate_aula, ate_folha)
    return len(saem)


def apagar_a_parte(nome, ultima):
    """Tira da aula as folhas até a `ultima` (a parte exportada); o resto dela fica para a próxima. Devolve quantas."""
    if nome not in aulas_guardadas():
        return 0
    saem = [arquivo for numero, arquivo in _folhas_da_aula(nome) if numero <= ultima]
    for arquivo in saem:
        os.remove(os.path.join(PASTA_DAS_AULAS, nome, arquivo))
    return len(saem)


# --- A noite da gravação (P289 1 a P295 1) ---
# A unidade do systemd que o painel liga de madrugada (cursos_robo.py noite) grava as aulas da vez, uma a uma, com o
# celular (a trava do robô) só para abrir e gravar a aula; a fala e as folhas de quadros saem num ajudante à parte, na
# unidade própria dele (UNIDADE_DO_AJUDANTE), com o celular livre, enquanto a aula seguinte grava. Para quando a
# madrugada acaba (3h45), o disco passa de 70%, o robô pede o celular ou a gravação sai preta ou muda (P288 3); a aula
# que fica pela metade é apagada e volta depois, inteira, do início (P295 1). Nada vai ao privado do Rafael de
# madrugada: o celular dele faria barulho.
REGISTRO_DO_CURSO = "curso"
PROCESSO_DA_AULA = "aula do curso"
PROCESSO_DA_NOITE = "noite do curso"
# A lista das aulas de um curso da plataforma nova lida pela própria vez (_ler_a_lista_da_plataforma_nova).
LISTA_LIDA = "lista lida"
LISTA_NAO_LIDA = "lista não lida"
# As aulas dos cursos novos já vistas noutro curso, remarcadas no começo da vez (P403 1, P427 1 e P432).
FORA_REMARCADAS = "aulas de fora remarcadas"
PROCESSO_DO_AJUDANTE = "ajudante do curso"
# A unidade do systemd de cada vez da gravação (o painel a liga: painel_shopee_video.ligar_a_noite_do_curso) e o nome
# dela e o do ajudante no journal, pelos quais o checkup lê o log de cada um.
UNIDADE_DA_NOITE = "curso-noite"
NOME_DA_NOITE_NO_LOG = "curso_noite"
NOME_DO_AJUDANTE_NO_LOG = "curso_ajudante"
# A vez (ou o ajudante) que cai com um erro que o código não esperava saía sem o registro do fim: a vez de 05:12 de
# 11/12/2026 parou no meio de uma aula, e nada no registro dizia por quê. Agora o registro anota o tipo do erro e o
# lugar do código (o arquivo e a linha, nunca a mensagem, que pode ter dados), e o rastro inteiro fica no journal.
CAIU = "caiu"
# O celular que a vez acha fora e volta pela rede (_reconectado).
PROCESSO_DO_CELULAR_NO_CURSO = "celular no curso"
PASTA_DAS_GRAVACOES = os.path.expanduser("~/shopee_video/aulas_brutas")
# A gravação que a vez deixou pela metade ao cair (sem o .json ao lado, que diz que ela está pronta para ler) ficava na
# pasta para sempre: em 11/12/2026, 24 arquivos e 872 MB, o mais antigo de 12 dias (o servidor não pode lotar, pedido
# do Rafael). A vez que começa apaga as que pararam de crescer há SOBRA_DA_GRAVACAO: a que grava agora (o explorar
# também grava ali, curso:gravar) cresce a cada segundo.
SOBRA_DA_GRAVACAO = 30 * 60
# As sobras apagadas, no registro da noite (só quantas e quantos MB).
SOBRAS_APAGADAS = "sobras da gravação apagadas"
# Quantas aulas que não abrem, seguidas, fazem a noite parar (o site fora, o login que caiu): a seguinte tenta de novo.
FALHAS_SEGUIDAS = 2
# Nos cursos dos outros sites, cada aula abre pelo endereço dela: a que não abre FALHAS_SEGUIDAS vezes fica para a vez seguinte,
# e a vez segue para a próxima. Só com AULAS_DEIXADAS assim, seguidas, ela para (o site fora, o login que caiu). Em 01/01/2027,
# uma página que o robô não conhecia prendeu o celular nela por uma hora, com 27 aulas esperando depois dela.
AULAS_DEIXADAS = 2
# A videoaula que abre e cujo player não chega (o player preto de 03/12/2026) fica para a noite seguinte, e a noite
# segue pelo Próximo dela; só SEM_O_PLAYER_SEGUIDAS delas, seguidas, fazem a vez parar (o site sem os vídeos).
SEM_O_PLAYER_SEGUIDAS = 3


def sem_o_player(aberta, fim):
    """A aula da vez não abriu só porque o player dela não chegou (a página veio, sem o play)?"""
    return not aberta and SEM_O_PLAYER in (fim or "")
VOLTAS_DA_NOITE = 200
# O que para a aula sem ser falha: ela volta depois, inteira (P295 1), e a noite acaba aqui.
PEDIRAM_O_CELULAR = "o robô pediu o celular"
# A vez parada de fora por um sinal (o TERM do systemd: em 11/12/2026, às 06:13, a unidade foi reiniciada de fora, e o
# processo novo começou sem o "ligada" do painel): sem cuidar dele, o Python morria na hora, sem os finally, e a aula
# seguia tocando no celular, já sem o gravador que deixa o alto-falante mudo, no quarto do Rafael (pedido dele,
# 22/11/2026). O sinal só anota o pedido (_pedir_a_parada), e a vez para na olhada seguinte, pelo caminho de sempre: a
# aula pausa e o celular fica mudo antes de o gravador parar, e o registro diz a parada e o sinal.
PARADA_POR_SINAL = "a vez foi parada por um sinal de fora"
PARADAS_DA_AULA = (PEDIRAM_O_CELULAR, "a madrugada acabou", PARADA_POR_SINAL)
SINAIS_DA_PARADA = (signal.SIGTERM, signal.SIGHUP)
_sinal_de_parada = ""


def _pedir_a_parada(numero, _quadro=None):
    """O sinal de fora (TERM ou HUP) para a vez na olhada seguinte (PARADA_POR_SINAL)."""
    global _sinal_de_parada
    _sinal_de_parada = signal.Signals(numero).name


def parada_pedida():
    """O nome do sinal que pediu a parada da vez; vazio sem nenhum."""
    return _sinal_de_parada
SEM_O_MUDO = "o celular não ficou mudo antes de abrir a aula"
# A ligação com o servidor da leitura da tela do celular que cai no meio da aula (ligacao_caiu): só a aula para, e a
# vez segue; a videoaula gravada inteira fica só com a página sem guardar.
LIGACAO_CAIU = "a ligação com a leitura da tela do celular caiu"
PAGINA_SEM_GUARDAR = "página sem guardar"
SEM_AULA_POR_GRAVAR = "nenhuma aula por gravar"
# Os vídeos que repetem os de outro curso, conferidos no segundo antes de ficarem de fora (cursos_plataforma_nova).
PROCESSO_DAS_REPETIDAS = "aulas repetidas conferidas"
# As páginas das aulas já vistas que o robô ainda não tinha lido inteiras (cursos_plataforma_nova.ler_as_paginas).
PROCESSO_DAS_PAGINAS = "páginas das aulas já vistas"
# A tela sempre em pé (P301 2, 26/11/2026; DECISOES.md, Trabalho com o Claude): deitada, a página da aula não mostra a
# lista de aulas. Posta em pé, o Chrome leva um instante para desenhar a página de novo.
PROCESSO_DA_TELA = "tela do celular"
SEM_A_TELA_EM_PE = "a tela do celular não ficou em pé"
ESPERA_DA_TELA_EM_PE = 2
# A versão do Chrome do celular vai ao registro quando muda, só os números: em 10/12/2026, com a gravação parada, a dúvida
# era se o Chrome tinha se atualizado e mudado a tela (não tinha: a versão era a mesma desde novembro), e nada no
# registro dizia. A próxima mudança de tela fica ligada logo a uma atualização, ou descartada como causa.
PROCESSO_DO_CHROME = "Chrome do celular"
VERSAO_DO_CHROME = re.compile(r"\d+(?:\.\d+){1,4}")


def anotar_a_versao_do_chrome(d, versao=None):
    """
    A versão do Chrome lida no celular, anotada na noite (chave da noite) e no registro só quando é nova: a 1ª lida e
    cada atualização, com a de antes. Devolve a versão lida, ou None sem a leitura.
    """
    if versao is None:
        import casos_robo
        versao = casos_robo.versao_do_app(d, PACOTE_DO_CHROME)
    if not versao or not VERSAO_DO_CHROME.fullmatch(versao):
        return None
    antes = estado_da_noite().get("versao_do_chrome")
    if versao != antes:
        _anotar(versao_do_chrome=versao)
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DO_CHROME, "atualizado" if antes else "versão lida",
                                     f"{antes} para {versao}" if antes else versao, ok=True)
    return versao


def guardar_o_caso(d, motivo, resultado="não abriu", passo="abrir a aula"):
    """
    A tela da 1ª aula da noite que não abriu (o print, a forma da tela e o log do Chrome), guardada para o Claude
    achar o porquê, e a da 1ª aula sem vídeo, para ele conferir que era mesmo um documento ou um texto (casos_robo:
    cifrada no exportar, nunca no repositório); também a da lista das aulas que não foi lida (curso:lista:N).
    """
    import casos_robo
    return casos_robo.guardar(d, "curso", resultado, motivo, passo=passo)


def qual_aula(posicao, numero):
    """
    "curso N, aula M", só números, para o registro de cada aula: o relatório da manhã diz qual aula deu certo e qual
    não deu, e por quê (pedido do Rafael, 23/11/2026). A aula fora do mapa sai só com o curso, e o vídeo do YouTube de
    uma aula, com o número dele na lista dos recomendados.
    """
    if posicao == CURSO_DO_YOUTUBE:
        return f"vídeo {numero} do YouTube"
    return f"curso {posicao}, aula {numero}" if numero else f"curso {posicao}"


def pode_comecar_a_noite(agora=None):
    """
    O painel liga a unidade da noite? Só com o curso em andamento, na madrugada, com o disco abaixo do limite e alguma
    aula por gravar, com as regravações da P379 1 postas na fila quando não sobra aula nova (a unidade confere tudo de
    novo), algum vídeo do YouTube das aulas por gravar (video_por_gravar) ou alguma aula dos cursos da plataforma nova
    (P403 1), e nunca com o celular pedido entre as aulas (P348 2): a vez seguinte espera a leitura do robô, e a do
    explorar do Claude, também uns minutos depois dela (explorar_ha_pouco).
    """
    return (em_andamento(agora) and not pedido_entre_as_aulas() and not explorar_ha_pouco(agora)
            and na_madrugada(db.ler_config("shopee_video", {}) or {}, agora)
            and disco_usado() < LIMITE_DO_DISCO
            and (video_por_gravar() is not None or aula_por_gravar() is not None
                 or _aula_da_plataforma_nova()))


def _aula_da_plataforma_nova():
    """
    Alguma aula dos cursos da plataforma nova por gravar, com o caminho da gravação, depois dos de antes, ou o curso
    novo da vez sem a lista, que a própria vez lê (cursos_plataforma_nova)? Ou um vídeo repetido de outro curso ainda por conferir
    (repetida_por_conferir)? E, depois deles, o mesmo nos outros dois cursos guardados (cursos_guardados) e, por último, as páginas
    que faltam ler (pagina_por_ler).
    """
    if curso_sem_a_lista():
        return False
    import cursos_guardados   # aqui dentro: os módulos novos importam este
    import cursos_plataforma_nova
    if cursos_plataforma_nova.repetida_por_conferir():
        return True
    for modulo in (cursos_plataforma_nova, cursos_guardados):
        da_vez = modulo.aula_por_gravar()
        if da_vez:
            # A aula sem o caminho da gravação (o documento) pararia a vez logo no começo: o painel espera o caminho.
            return modulo.tem_caminho(*da_vez)
        if modulo.curso_sem_a_lista() is not None:
            return True
        if modulo.curso_sem_preparo():
            return False
    return cursos_plataforma_nova.pagina_por_ler() is not None


# O ajudante lê as gravações na unidade própria dele, uma por vez, da mais velha à mais nova: a vez da gravação não
# espera a leitura acabar, e o celular fica livre para a vez seguinte. Na aula longa (a de 3 h 11 min de 29/11/2026), a
# leitura passou de 2 h depois do fim da gravação, e a vez seguinte esperava por ela com o celular parado. A fila é a
# pasta das gravações: o .json ao lado do vídeo, escrito no fim da gravação, diz que ele está pronto para ler. A
# unidade vive até TEMPO_DO_AJUDANTE e não começa outra leitura depois de LEITURAS_ATE (a aula lida pela metade
# voltaria do início); a seguinte continua de onde ela parou. Uma leitura por vez, com a prioridade baixa da gravação
# (Nice 10) e o PESO_DO_AJUDANTE: ela pode esperar, e o vídeo que alguém pediu na hora, não (24/12/2026: com uma leitura ao
# lado, a edição de um vídeo levou mais que o dobro do tempo). A gravação para com o disco acima de LIMITE_DO_DISCO.
UNIDADE_DO_AJUDANTE = "curso-ajudante"
TEMPO_DO_AJUDANTE = 24 * 3600
LEITURAS_ATE = 12 * 3600
PESO_DO_AJUDANTE = 10           # o dos robôs é 100: com os dois querendo os núcleos, uns 90% ficam com eles


def gravacoes_esperando():
    """As gravações prontas para ler, da mais velha à mais nova: [(o caminho do vídeo, o que o .json diz)]."""
    if not os.path.isdir(PASTA_DAS_GRAVACOES):
        return []
    prontas = []
    for nome in sorted(os.listdir(PASTA_DAS_GRAVACOES)):
        caminho = os.path.join(PASTA_DAS_GRAVACOES, nome)
        if not nome.endswith(".mkv") or not os.path.exists(caminho + ".json"):
            continue
        try:
            with open(caminho + ".json", encoding="utf-8") as entrada:
                dados = json.load(entrada)
        except (OSError, ValueError):
            continue
        prontas.append((caminho, dados))
    return prontas


def apagar_as_sobras_da_gravacao(agora=None):
    """
    Apaga da pasta das gravações o que nenhuma leitura vai pegar, parado há SOBRA_DA_GRAVACAO: o vídeo sem o .json ao
    lado (a vez que caiu no meio dele) e o que fica ao lado de um vídeo que já não está lá (o .json, o lugar do
    player). O vídeo com o .json espera o ajudante e fica. Devolve (quantos arquivos, quantos bytes).
    """
    if not os.path.isdir(PASTA_DAS_GRAVACOES):
        return 0, 0
    limite = (time.time() if agora is None else agora) - SOBRA_DA_GRAVACAO
    apagados = tamanho = 0
    # Na ordem do nome, o vídeo vem antes do que fica ao lado dele: apagado o vídeo, o lado dele sai na mesma volta.
    for nome in sorted(os.listdir(PASTA_DAS_GRAVACOES)):
        caminho = os.path.join(PASTA_DAS_GRAVACOES, nome)
        if nome.endswith(".mkv"):
            sobra = not os.path.exists(caminho + ".json")
        elif ".mkv." in nome:
            sobra = not os.path.exists(caminho[:caminho.rindex(".mkv.") + len(".mkv")])
        else:
            continue
        try:
            if not sobra or os.path.getmtime(caminho) > limite:
                continue
            bytes_dele = os.path.getsize(caminho)
            os.remove(caminho)
        except OSError:
            continue
        apagados, tamanho = apagados + 1, tamanho + bytes_dele
    return apagados, tamanho


# A aula com SEM_SOM_DEMAIS segundos ou mais sem som volta à fila e é gravada de novo, no máximo VEZES_PELO_SOM gravações ao todo. O mesmo
# trecho calado em duas gravações seguidas (as pontas a até MESMO_TRECHO segundos) é da própria aula, e ela serve.
# Decisão do Rafael: DECISOES.md, Monitor, deploy e servidor.
CHAVE_SEM_SOM, VEZES_PELO_SOM, MESMO_TRECHO = "curso_sem_som", 3, 10
DE_NOVO_PELO_SOM = "gravada de novo, sem som num pedaço"


def duracao_certa(posicao, aula):
    """A duração da aula da lista, em segundos, quando ela é a do player; None na da plataforma nova que ainda está em minutos cheios."""
    if int(posicao) in CURSOS_DA_PLATAFORMA_NOVA and not aula.get("exata"):
        return None
    return aula.get("segundos")


def _volta_pelo_som(posicao, numero, info, pasta):
    """
    O porquê de a gravação lida voltar à fila pela falta de som ("" quando ela serve). O trecho calado de cada uma fica guardado até a
    seguinte: igual nas duas, o aula.json da pasta ganha a marca "som_da_aula".
    """
    lista = videos_recomendados() if int(posicao) == CURSO_DO_YOUTUBE else lista_do_curso(posicao)
    aula = lista[int(numero) - 1] if 1 <= int(numero) <= len(lista) else {}
    falta, trecho = falta_de_som(info, duracao_certa(posicao, aula))
    nome = f"{int(posicao)}:{int(numero)}"
    antes = (db.ler_config(CHAVE_SEM_SOM, {}) or {}).get(nome) or {}
    demais, vezes = falta >= SEM_SOM_DEMAIS, (antes.get("vezes") or 0) + 1
    da_aula = demais and bool(antes.get("trecho")) and all(abs(a - b) <= MESMO_TRECHO for a, b in zip(trecho, antes["trecho"]))
    volta = demais and not da_aula and vezes < VEZES_PELO_SOM

    def anotar(dados):
        if volta:
            dados[nome] = {"vezes": vezes, "trecho": trecho}
        else:
            dados.pop(nome, None)
    if volta or antes:
        db.atualizar_config(CHAVE_SEM_SOM, anotar)
    if da_aula and pasta:
        info["som_da_aula"] = True
        with open(os.path.join(pasta, "aula.json"), "w", encoding="utf-8") as saida:
            json.dump(info, saida, ensure_ascii=False, indent=1)
    return f"{falta} s, de {trecho[0]} a {trecho[1]} s" if volta else ""


def ler_a_gravacao(arquivo, posicao, numero, fim, guardar=None):
    """
    A fala e as folhas de quadros de uma aula gravada (guardar_a_aula), e a gravação apagada; a que ficou sem som num pedaço volta à fila
    (_volta_pelo_som). Devolve o problema.
    """
    pasta = None
    try:
        pasta, info = (guardar or guardar_a_aula)(arquivo, posicao, numero, fim)
    except Exception as e:
        info = {"problema": f"a aula não foi lida ({type(e).__name__})"}
    apagar_a_gravacao(arquivo)
    if info.get("problema"):
        # Preta ou muda: o player não deixa gravar (P288 3); a aula volta a ficar por gravar, e a vez que grava para
        # (FilaDoAjudante.problema).
        desmarcar_a_aula(posicao, numero)
        _anotar(problema_da_leitura=info["problema"], problema_da_leitura_em=_texto(_agora()))
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "não serviu",
                                     f"{qual_aula(posicao, numero)}: {info['problema']}", ok=False)
        return info["problema"]
    porque = _volta_pelo_som(posicao, numero, info, pasta)
    if porque:
        if pasta:
            shutil.rmtree(pasta, ignore_errors=True)
        tirar_os_segundos(posicao, numero)
        desmarcar_a_aula(posicao, numero)
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, DE_NOVO_PELO_SOM, f"{qual_aula(posicao, numero)}: {porque}")
        return ""
    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "guardada", qual_aula(posicao, numero),
                                 ok=True)
    return ""


def ler_as_gravacoes(guardar=None, relogio=None, codigo=None):
    """
    O ajudante (cursos_robo.py ajudante, na UNIDADE_DO_AJUDANTE): lê as gravações que esperam, da mais velha à mais
    nova, até não sobrar nenhuma, também as que chegam enquanto ele lê. Com o código trocado no disco (codigo, um
    OlhoNoCodigo), para antes da seguinte. Devolve quantas leu.
    """
    relogio = relogio or time.monotonic
    comeco, lidas = relogio(), set()
    while relogio() - comeco < LEITURAS_ATE and not (codigo and codigo.mudou()):
        # A gravação que não saiu da pasta (o apagar que falhou) não é lida de novo: a seguinte segue.
        esperando = [(caminho, dados) for caminho, dados in gravacoes_esperando() if caminho not in lidas]
        if not esperando:
            break
        caminho, dados = esperando[0]
        lidas.add(caminho)
        ler_a_gravacao(caminho, dados["posicao"], dados["numero"], dados["fim"], guardar)
    return len(lidas)


def _rodar(argumentos):
    try:
        return subprocess.run(argumentos, capture_output=True, timeout=60).returncode
    except (OSError, subprocess.SubprocessError):
        return 1


def ligar_o_ajudante(rodar=None):
    """
    Liga a unidade do ajudante quando há gravação esperando e ela não roda (o nome da unidade não deixa duas juntas).
    A vez que grava chama a cada aula; o painel, com a gravação parada (as que sobraram de uma vez que acabou antes
    de ler as dela). Devolve True quando ligou.
    """
    if not gravacoes_esperando():
        return False
    rodar = rodar or _rodar
    if rodar(["systemctl", "is-active", "--quiet", UNIDADE_DO_AJUDANTE]) == 0:
        return False
    pasta = os.path.dirname(os.path.abspath(__file__))
    ligou = rodar([
        "sudo", "-n", "systemd-run", f"--unit={UNIDADE_DO_AJUDANTE}", "--collect", "--quiet", f"--uid={os.getuid()}",
        f"--working-directory={pasta}", f"--property=RuntimeMaxSec={TEMPO_DO_AJUDANTE}", "--property=Nice=10",
        f"--property=CPUWeight={PESO_DO_AJUDANTE}", f"--property=SyslogIdentifier={NOME_DO_AJUDANTE_NO_LOG}",
        "--setenv=PYTHONUNBUFFERED=1", sys.executable,
        os.path.join(pasta, "cursos_robo.py"), "ajudante"]) == 0
    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DO_AJUDANTE, "ligado" if ligou else "não ligou",
                                 ok=ligou)
    return ligou


def recomecar_o_ajudante(rodar=None):
    """
    Para o ajudante e liga outro, com o código de agora: "recomeçou", "sem gravação esperando" ou "não ligou". A leitura
    do meio volta do começo, porque a gravação só sai do disco depois de lida.
    """
    rodar = rodar or _rodar
    rodar(["sudo", "-n", "systemctl", "stop", UNIDADE_DO_AJUDANTE])
    if not gravacoes_esperando():
        return "sem gravação esperando"
    return "recomeçou" if ligar_o_ajudante(rodar) else "não ligou"


class FilaDoAjudante:
    """
    O lado da vez que grava: cada aula gravada fica na pasta, com o .json ao lado, e o ajudante a lê na unidade dele
    (ligar_o_ajudante); a vez nunca espera a leitura.
    """

    def __init__(self, ligar=None):
        self._ligar = ligar or ligar_o_ajudante
        self._comeco = _texto(_agora())

    def ligar(self):
        """As gravações que esperam (também as de uma vez de antes) ganham o ajudante, se ele não roda."""
        self._ligar()

    def mandar(self, arquivo, posicao, numero, fim):
        with open(arquivo + ".json", "w", encoding="utf-8") as saida:
            json.dump({"posicao": posicao, "numero": numero, "fim": fim}, saida)
        self._ligar()

    @property
    def problema(self):
        """A gravação preta ou muda que o ajudante leu desde o começo desta vez ("" sem nenhuma)."""
        estado = estado_da_noite()
        if (estado.get("problema_da_leitura_em") or "") >= self._comeco:
            return estado.get("problema_da_leitura") or ""
        return ""

    @property
    def guardadas(self):
        """As aulas que o ajudante guardou desde o começo desta vez (as desta vez e as que sobraram de antes)."""
        return len(registro_processos.sequencia(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, self._comeco,
                                                resultado="guardada"))

    def acabar(self):
        """A vez acaba sem esperar a leitura: o ajudante segue na unidade dele."""
        self._ligar()


# No fim do vídeo, o site pode passar sozinho para a aula seguinte (o teste de dia de 23/11/2026, às 23:06; na noite de
# 24/11/2026, em quase todas as videoaulas): a página da aula gravada só é guardada com ela na tela. Saída dela, a aula
# volta pela lista (o toque no nome dela, com a página subindo até o alto), muda e pausada, e a página é guardada.
SAIU_DA_AULA = "o site passou sozinho para outra aula no fim do vídeo"


def _voltar_para_a_aula(d, posicao, numero, pausa, vigiar=None):
    """A aula `numero`, que a página deixou, de novo na tela pela lista, no alto e pausada. (ok, porque)."""
    ok, porque = abrir_pela_lista(d, posicao, numero, pausa, no_curso=True, vigiar=vigiar)
    pausar_o_que_toca(d, pausa)
    if not ok:
        return False, porque
    if not subir_ate_o_alto(d, lista_do_curso(posicao)[int(numero) - 1], pausa):
        return False, SEM_O_ALTO
    pausar_o_que_toca(d, pausa)
    return True, ""


def _guardar_a_pagina_da_videoaula(d, posicao, numero, pausa, vigiar):
    """
    Depois da videoaula gravada inteira, a página dela também vai ao Claude: o texto com as instruções e os links, e o
    documento que ela tiver (pedidos do Rafael de 23/11/2026, às 08:44 e às 09:12). A página que o site deixou volta
    pela lista (_voltar_para_a_aula). Sem ela, a aula gravada vale do mesmo jeito, e o registro diz o porquê (a
    videoaula sem nada escrito embaixo do vídeo não vai ao registro). Devolve (o porquê de a noite parar, "o robô pediu
    o celular" ou "a madrugada acabou", ou "", a aula na tela agora ou None). O Chrome fica em pé antes (chrome_em_pe):
    o aberto de novo recarrega a guia, e a aula na tela é conferida do mesmo jeito.
    """
    chrome_em_pe(d, pausa)
    if not na_aula(d, posicao, numero, pausa):
        ok, porque = _voltar_para_a_aula(d, posicao, numero, pausa, vigiar)
        if porque in PARADAS_DA_AULA:
            return porque, None
        if not ok:
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "página não guardada",
                                         f"{qual_aula(posicao, numero)}: {SAIU_DA_AULA} ({porque})", ok=None)
            return "", None
    pasta, info = guardar_a_aula_sem_video(d, posicao, numero, pausa, vigiar, tipo=PAGINA_DA_VIDEOAULA)
    if pasta:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "página guardada",
                                     f"{qual_aula(posicao, numero)}: {descrever_a_aula_guardada(info)}", ok=True)
        return "", (posicao, numero)
    if info["problema"] in PARADAS_DA_AULA:
        return info["problema"], None
    if info["problema"] != PAGINA_VAZIA:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "página não guardada",
                                     f"{qual_aula(posicao, numero)}: {info['problema']}", ok=None)
    return "", (posicao, numero) if na_aula(d, posicao, numero, pausa) else None


def _guardar_so_a_pagina(d, posicao, numero, pausa, vigiar, ja_aberta=False):
    """
    A videoaula já vista noutro curso do site (repetida_de), sem gravar o vídeo: aberta como a da vez, com o celular mudo e sem o
    gravador, pausada, e a página dela guardada. (ficou guardada ou não tinha nada escrito?, os números dela, o porquê de não ter ficado).
    """
    tipo, porque = abrir_a_aula_da_vez(d, posicao, numero, pausa, vigiar, ja_aberta=ja_aberta)
    if not tipo:
        return False, {}, porque if porque in PARADAS_DA_AULA else f"a aula não abriu ({porque})"
    pausar_o_que_toca(d, pausa)
    pasta, info = guardar_a_aula_sem_video(d, posicao, numero, pausa, vigiar, tipo=PAGINA_DA_VIDEOAULA)
    pronta = bool(pasta) or info["problema"] == PAGINA_VAZIA
    return pronta, info, "" if pronta else info["problema"]


def _aula_de_antes_na_tela(d, posicao, numero, aberta, pausa, vigiar=None):
    """
    Antes da gravação, com o celular mudo e sem o gravador: a da vez (da 2ª em diante) abre pelo Próximo da de antes,
    que vem pela lista quando a página não é ela; a 1ª do curso, pela lista de uma aula do curso, que vem pelo endereço
    guardado (o login que a sessão vencida pede fica fora da gravação). aberta: a aula na tela, (posição, número), ou
    (posição, None) numa aula do curso de número que a noite não sabe. A vez que começa (aberta None) com a página da de
    antes já na tela, a que a vez anterior deixou, segue dela sem a lista (a_de_antes_na_tela): o site pode deixar a
    caixa da lista rolada abaixo do módulo da aula, de onde ela não volta (de 01/12 a 02/12/2026, 84 vezes seguidas na
    mesma aula, até o site mudar a página). A que começa com a própria da vez já na tela, também (a_da_vez_na_tela,
    e então a aula na tela é a da vez): na noite de 03/12/2026, a vez parada pelo código novo deixou a 283 do curso 2
    aberta, e cada vez seguinte foi à lista buscar a 282, de um módulo de cima, sem achá-la. Devolve (a aula na tela ou
    None, o porquê).
    """
    if numero == 1:
        if aberta and aberta[0] == posicao:
            return aberta, ""
        tipo, porque = ir_para_o_endereco(d, endereco_do_curso(posicao), pausa)
        pausar_o_que_toca(d, pausa)
        return ((posicao, None), "") if tipo else (None, porque)
    if aberta == (posicao, numero - 1) and na_aula(d, posicao, numero - 1, pausa):
        return aberta, ""
    if aberta != (posicao, numero - 1) and a_de_antes_na_tela(d, posicao, numero, pausa):
        pausar_o_que_toca(d, pausa)
        return (posicao, numero - 1), ""
    if aberta is None and a_da_vez_na_tela(d, posicao, numero, pausa):
        pausar_o_que_toca(d, pausa)
        return (posicao, numero), ""
    ok, porque = abrir_pela_lista(d, posicao, numero - 1, pausa, no_curso=bool(aberta) and aberta[0] == posicao,
                                  vigiar=vigiar)
    pausar_o_que_toca(d, pausa)
    return ((posicao, numero - 1), "") if ok else (None, porque)


def _reconectado(reconectar):
    """
    O celular que a vez acha fora tenta voltar pela rede antes de a vez parar (celular_robo.reconectar_sozinho, como a
    rodada do robô faz): com a Postagem pausada pelo curso, ninguém mais o reconecta, e a gravação ficava parada até o
    Retomar Postagem ▶️, mesmo com a Depuração por Wi-Fi ligada de novo (06/12/2026). O registro conta as voltas.
    """
    try:
        ok, _motivo = reconectar()
    except Exception as e:
        print(f"celular no curso: a reconexão falhou ({type(e).__name__})")
        return False
    if ok:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DO_CELULAR_NO_CURSO, "reconectado", "", ok=True)
    return bool(ok)


def noite(conectar=None, pausa=None, ajudante=None, trava=None, conectado=None, reconectar=None):
    """
    A gravação de uma madrugada (P289 1 a P295 1): as aulas da vez, uma a uma, na ordem da lista de cada curso, da 1ª à
    última, curso por curso (pedido do Rafael de 24/11/2026), até a madrugada acabar, o disco encher, o robô pedir o
    celular, a aula da vez não caber no resto da madrugada (aula_fora_da_madrugada: ela é a 1ª da noite seguinte) ou
    acabarem as aulas. A aula da vez abre já com o gravador gravando, para o vídeo que começa sozinho ficar
    inteiro (abrir_a_aula_da_vez): pelo Próximo da de antes, que vem antes pela lista, muda, quando não está na tela,
    ou, na 1ª do curso, pelo toque no nome dela na lista. A gravação que não chega ao fim da duração da lista fica pela
    metade. A aula sem vídeo (um documento ou um texto) é guardada com a página e o documento
    (guardar_a_aula_sem_video); da videoaula gravada inteira, a página também é guardada, com o celular mudo
    (_guardar_a_pagina_da_videoaula). A que não fica guardada volta na noite seguinte, e a noite segue para a próxima:
    nenhuma aula é pulada. No curso o dia todo (P332 1), a madrugada é o dia inteiro, em vezes de até TEMPO_DA_VEZ.
    O código trocado no disco pelo deploy faz a vez parar antes da aula seguinte (CODIGO_NOVO), e a seguinte começa
    logo, com ele. Devolve o que aconteceu numa frase só com números (vai ao log).
    """
    import celular_robo
    global _comeco_da_vez
    _comeco_da_vez = _agora()
    olho_no_codigo = OlhoNoCodigo()
    pausa = pausa or time.sleep
    if conectar is None:
        import postador_shopee_video as ps
        conectar = (lambda: ps.conectar(celular=True))
    trava = trava or celular_robo.trava
    conectado = conectado or celular_robo.conectado
    reconectar = reconectar or celular_robo.reconectar_sozinho
    if not em_andamento():
        return "sem curso por gravar"
    # Começada esta vez, o painel para de ligar outra (vez_seguinte_logo).
    _anotar(seguinte_logo=False, explorar_acabou_em="")
    os.makedirs(PASTA_DAS_GRAVACOES, exist_ok=True)
    # Só uma vez grava por vez: o vídeo sem o .json, parado, é de uma vez que caiu no meio da aula (a aula voltou a
    # ficar por gravar e sai inteira depois). A falha aqui não para a vez.
    try:
        sobras, tamanho = apagar_as_sobras_da_gravacao()
        if sobras:
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_NOITE, SOBRAS_APAGADAS,
                                         f"{sobras} arquivo(s), {tamanho // (1024 * 1024)} MB", ok=None)
    except Exception as e:
        print(f"sobras da gravação: não foram apagadas ({type(e).__name__})")
    # As recusadas como pretas que a regra da P373 1 aceita (escuras, com a fala) ficam como gravadas antes da aula da
    # vez; a que falha nisso não para a vez (a vez seguinte tenta de novo).
    try:
        aceitar_as_escuras()
    except Exception as e:
        print(f"aulas escuras com a fala: não foram aceitas ({type(e).__name__})")
    # As aulas dos cursos novos já vistas noutro curso (a formação antiga, P403 1 e P427 1, e os produtos que repetem um
    # curso de antes, P432) remarcadas na lista guardada, pela comparação de agora; a que falha nisso não para a vez.
    try:
        import cursos_plataforma_nova
        for numero in cursos_plataforma_nova.CURSOS_COM_AULAS_DE_FORA:
            antes, depois = cursos_plataforma_nova.remarcar_as_de_fora(numero)
            if depois is not None and depois != antes:
                registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, FORA_REMARCADAS,
                                             f"curso {numero}: {antes} → {depois} aula(s) de fora (já vistas noutro "
                                             f"curso)", ok=None)
    except Exception as e:
        print(f"aulas de fora dos cursos novos: não foram remarcadas ({type(e).__name__})")
    ajudante = ajudante or FilaDoAjudante()
    guias = ContaDasGuias()
    gravadas = metade = falhas = deixadas = sem_video = sem_player = videos_gravados = repetidas = 0
    motivo = SEM_AULA_POR_GRAVAR
    aberta, pular, com_caso, voltas, videos_pulados, listas_lidas = None, set(), False, 0, set(), set()
    try:
        while True:
            voltas += 1
            if voltas > VOLTAS_DA_NOITE:
                # Nenhuma noite grava tantas aulas: o site fez a noite girar sem sair do lugar.
                motivo = f"a noite passou de {VOLTAS_DA_NOITE} voltas"
                break
            if parada_pedida():
                motivo = PARADA_POR_SINAL
                break
            # A cada aula, as gravações que esperam (também as de uma vez de antes) ganham o ajudante, se ele não roda:
            # o que acabou de ler e saiu na mesma hora em que chegou outra não a deixa esperando.
            ajudante.ligar()
            if ajudante.problema:
                motivo = ajudante.problema
                break
            if olho_no_codigo.mudou():
                motivo = CODIGO_NOVO
                break
            if pedido_entre_as_aulas():
                # A Saúde do Vídeo do dia, entre uma aula e outra (P348 2): a aula seguinte espera a leitura do robô.
                motivo = ENTRE_AS_AULAS
                break
            if not _madrugada_agora():
                motivo = "a madrugada acabou"
                break
            if disco_usado() >= LIMITE_DO_DISCO:
                motivo = f"o disco passou de {LIMITE_DO_DISCO}%"
                break
            # O vídeo do YouTube que uma aula recomenda vem antes da aula seguinte (P349 1: logo depois da aula).
            video = video_por_gravar(pular=videos_pulados)
            da_vez = (CURSO_DO_YOUTUBE, video[0]) if video else aula_por_gravar(pular=pular)
            nova = None
            if not da_vez and not curso_sem_a_lista():
                # Depois dos cursos de antes, os da plataforma nova, na ordem da P403 1 (cursos_plataforma_nova). Antes deles, os vídeos
                # que repetem os de outro curso são conferidos no segundo: o que não bate entra na fila da gravação.
                import cursos_plataforma_nova as nova
                if nova.repetida_por_conferir():
                    parou = _volta_sem_gravar(nova, nova.conferir_as_repetidas, _anotar_as_repetidas, conectar, trava, pausa,
                                              conectado, reconectar)
                    if parou:
                        motivo = parou
                        break
                    continue
                da_vez = nova.aula_por_gravar(pular=pular)
                sem_lista = None if da_vez else nova.curso_sem_a_lista()
                if not da_vez and not sem_lista and not nova.curso_sem_preparo():
                    # E, depois deles, os produtos dos outros dois cursos guardados (cursos_guardados), com as mesmas funções.
                    import cursos_guardados as nova
                    da_vez = nova.aula_por_gravar(pular=pular)
                    sem_lista = None if da_vez else nova.curso_sem_a_lista()
                if sem_lista and sem_lista not in listas_lidas:
                    # O curso novo da vez ainda sem a lista: a própria vez a lê, uma vez por vez, e segue nele (o
                    # explorar pediria o celular e cortaria a aula no meio).
                    if not conectado() and not _reconectado(reconectar):
                        motivo = "o celular desconectado"
                        break
                    listas_lidas.add(sem_lista)
                    lida, detalhe = _ler_a_lista_da_plataforma_nova(nova, sem_lista, conectar, trava, pausa)
                    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA,
                                                 LISTA_LIDA if lida else LISTA_NAO_LIDA, detalhe, ok=lida)
                    if not lida:
                        nova.anotar_a_lista_nao_lida(sem_lista)
                    continue
                if not da_vez:
                    motivo = nova.curso_sem_preparo() or SEM_AULA_POR_GRAVAR
                    import cursos_plataforma_nova as nova
                    if motivo == SEM_AULA_POR_GRAVAR and nova.pagina_por_ler():
                        # Com tudo gravado, as páginas das aulas já vistas que o robô ainda não tinha lido inteiras.
                        parou = _volta_sem_gravar(nova, nova.ler_as_paginas, _anotar_as_paginas, conectar, trava, pausa, conectado,
                                                  reconectar)
                        if not parou:
                            continue
                        motivo = parou
                    break
            if not da_vez:
                sem_lista = curso_sem_a_lista()
                motivo = f"o curso {sem_lista} sem a lista das aulas" if sem_lista else SEM_AULA_POR_GRAVAR
                break
            if not conectado() and not _reconectado(reconectar):
                motivo = "o celular desconectado"
                break
            posicao, numero = da_vez
            segundos = video[1].get("segundos") if video else lista_do_curso(posicao)[numero - 1].get("segundos")
            repetida = repetida_de(posicao, numero)
            fora = aula_fora_da_madrugada(None if repetida else segundos)
            if fora:
                motivo = fora
                break
            guardada, inteira, aberta_na_gravacao, fim, destino, info = False, False, False, "", "", {}
            parar_depois = ""
            with trava() as livre:
                if not livre:
                    motivo = "o celular com o robô"
                    break
                d = None
                try:
                    anotar_o_sinal()
                    d = conectar()
                    em_pe = celular_robo.deixar_a_tela_em_pe(d)
                    if em_pe == celular_robo.NAO_FICOU_EM_PE:
                        motivo = SEM_A_TELA_EM_PE
                        break
                    if em_pe == celular_robo.POSTA_EM_PE:
                        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, "posta em pé",
                                                     "rotação automática desligada", ok=True)
                        pausa(ESPERA_DA_TELA_EM_PE)
                    # Nenhuma notificação desce por cima do vídeo da aula (P344); a que não fica escondida só vai ao
                    # registro, e a aula segue.
                    escondidas = celular_robo.esconder_as_notificacoes(d)
                    if escondidas in (celular_robo.ESCONDIDAS, celular_robo.NAO_FICARAM_ESCONDIDAS):
                        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, escondidas, "por cima da tela",
                                                     ok=escondidas == celular_robo.ESCONDIDAS)
                    menu_do_curso(d, pausa)
                    anotar_a_versao_do_chrome(d)
                    if VIDEO_DEITADO and pausar_o_que_toca(d, pausa) and em_tela_cheia(d.dump_hierarchy()):
                        # O vídeo de antes ficou em tela cheia (a noite que parou no meio dele): sem a barra do Chrome e a
                        # lista das aulas, a aula da vez não abriria (P336 1). Pausado, o player mostra o botão de sair.
                        sair_da_tela_cheia(d, pausa)
                    chrome = chrome_em_pe(d, pausa)
                    if chrome == CHROME_DEITADO:
                        motivo = CHROME_DEITADO
                        break
                    if chrome == CHROME_REABERTO:
                        # O Chrome aberto de novo recarrega a guia, e o site abre a aula em que parou: a aula na tela é
                        # conferida de novo, pelo caminho de sempre.
                        aberta = None
                    # O vídeo da aula pode começar a tocar sozinho quando a página abre: o celular fica mudo até o gravador
                    # ligar, e então o som vai só ao servidor (o celular fica no quarto do Rafael, pedido dele de
                    # 22/11/2026: DECISOES.md, Trabalho com o Claude).
                    if not calar_o_celular(d):
                        motivo = SEM_O_MUDO
                        break
                    inicio = _texto(_agora())

                    def vigiar():
                        anotar_o_sinal()
                        if parada_pedida():
                            return PARADA_POR_SINAL
                        if pediram_o_celular(inicio):
                            return "o robô pediu o celular"
                        return "" if _madrugada_agora() else "a madrugada acabou"
                    tipo_novo = nova.tipo_da(lista_do_curso(posicao)[numero - 1]) if nova else None
                    if nova and tipo_novo in (nova.PUBLICACAO, nova.DOCUMENTO):
                        # A publicação de texto e o documento (o e-book, com o PDF inteiro) da plataforma nova, guardados
                        # como as aulas sem vídeo.
                        guardar = nova.guardar_a_publicacao if tipo_novo == nova.PUBLICACAO else nova.guardar_o_documento
                        pasta, info = guardar(d, posicao, numero, pausa, vigiar=vigiar)
                        aberta_na_gravacao = bool(pasta)
                        guardada, fim = bool(pasta), (SEM_VIDEO if pasta else info["problema"])
                        aberta = None
                    elif nova:
                        # A aula da plataforma nova: aberta antes, muda e sem o gravador (o vídeo de lá não começa
                        # sozinho), e gravada como as outras; depois, o celular fica mudo de novo.
                        destino = os.path.join(PASTA_DAS_GRAVACOES, f"{_agora():%Y%m%d-%H%M%S}.mkv")
                        aberta_na_gravacao, inteira, fim = nova.gravar_a_aula_da_vez(d, posicao, numero, destino, pausa,
                                                                                     vigiar=vigiar)
                        calar_o_celular(d)
                        aberta = None
                    elif video:
                        # O vídeo do YouTube, gravado como uma aula; a guia fica nele, e a aula seguinte, quando houver,
                        # vem pelo caminho de sempre. Depois dele, o celular fica mudo, como depois da aula: a reprodução
                        # automática do YouTube pode começar outro vídeo sozinha (o quarto do Rafael).
                        destino = os.path.join(PASTA_DAS_GRAVACOES, f"{_agora():%Y%m%d-%H%M%S}.mkv")
                        aberta_na_gravacao, inteira, fim = gravar_o_video(
                            d, getattr(d, "serial", ""), destino, video[1]["endereco"], pausa=pausa, duracao=segundos)
                        calar_o_celular(d)
                        aberta = None
                    else:
                        guias.contar(d, ENTRE_AS_AULAS_NO_CHROME, posicao, numero)
                        aberta, porque = _aula_de_antes_na_tela(d, posicao, numero, aberta, pausa, vigiar)
                        guias.contar(d, NA_AULA_DE_ANTES, posicao, numero)
                        if not aberta:
                            fim = porque if porque in PARADAS_DA_AULA else f"a aula não abriu ({porque})"
                        elif repetida:
                            guardada, info, fim = _guardar_so_a_pagina(d, posicao, numero, pausa, vigiar,
                                                                       ja_aberta=aberta == (posicao, numero))
                            aberta_na_gravacao = bool(info)
                            aberta = (posicao, numero) if guardada and na_aula(d, posicao, numero, pausa) else None
                        else:
                            destino = os.path.join(PASTA_DAS_GRAVACOES, f"{_agora():%Y%m%d-%H%M%S}.mkv")
                            ja_aberta = aberta == (posicao, numero)
                            aberta_na_gravacao, inteira, fim = gravar_a_aula(
                                d, getattr(d, "serial", ""), destino,
                                lambda celular: abrir_a_aula_da_vez(celular, posicao, numero, pausa, vigiar,
                                                                    ja_aberta=ja_aberta),
                                lambda celular: tocar_pelo_play(celular, pausa), pausa=pausa,
                                duracao=lista_do_curso(posicao)[numero - 1].get("segundos"),
                                na_aula_certa=lambda celular: na_aula(celular, posicao, numero, pausa),
                                reiniciar=lambda celular: voltar_ao_comeco(celular, pausa), **tela_cheia(pausa))
                            aberta = (posicao, numero) if aberta_na_gravacao else None
                            if inteira and calar_o_celular(d):
                                # A página da videoaula (o texto, os links e o documento), com o vídeo pausado e mudo.
                                parar_depois, aberta = _guardar_a_pagina_da_videoaula(d, posicao, numero, pausa, vigiar)
                            if fim == SEM_VIDEO and not calar_o_celular(d):
                                fim = SEM_O_MUDO
                            elif fim == SEM_VIDEO:
                                pasta, info = guardar_a_aula_sem_video(d, posicao, numero, pausa, vigiar)
                                guardada, fim = bool(pasta), (SEM_VIDEO if pasta else info["problema"])
                                if not pasta:
                                    # A página pode ter saído da tela (o Baixar que abriu o documento): a próxima vez,
                                    # a noite volta pela lista.
                                    aberta = None
                            guias.contar(d, NA_AULA_DA_VEZ, posicao, numero)
                except Exception as e:
                    if not ligacao_caiu(e):
                        raise
                    # A ligação com o servidor da leitura da tela do celular caiu no meio da aula (12/12/2026, às 02:27:
                    # RemoteDisconnected num toque, e a vez inteira caiu). A videoaula já gravada inteira vale, e só a
                    # página dela fica sem guardar; a aula que não ficou é tentada de novo, do começo, pela ligação
                    # nova (conectar), que religa o servidor, e as quedas seguidas param a vez (FALHAS_SEGUIDAS).
                    caiu, aberta = f"{LIGACAO_CAIU} ({type(e).__name__} em {lugar_do_erro(e)})", None
                    if inteira:
                        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, PAGINA_SEM_GUARDAR,
                                                     f"{qual_aula(posicao, numero)}: {caiu}", ok=False)
                    elif not guardada:
                        fim = caiu
                if not inteira and not guardada and fim not in PARADAS_DA_AULA and not com_caso:
                    guardar_o_caso(d, fim, "não guardada" if aberta_na_gravacao else "não abriu")
                    com_caso = True
            if inteira:
                # Marcada já: a seguinte vem pelo Próximo dela, enquanto o ajudante lê esta.
                anotar_a_aula_gravada(posicao, numero)
                if video:
                    videos_gravados += 1
                else:
                    gravadas += 1
                falhas = sem_player = deixadas = 0
                ajudante.mandar(destino, posicao, numero, fim)
                if parar_depois:
                    motivo = parar_depois
                    break
                continue
            if destino:
                apagar_a_gravacao(destino)
            if video:
                # O vídeo que não ficou inteiro volta na vez seguinte, até TENTATIVAS_DO_VIDEO vezes, e esta segue para
                # o vídeo seguinte; a parada (o robô pediu o celular, a madrugada acabou) não conta como tentativa.
                parado = fim in PARADAS_DA_AULA
                registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA,
                                             "pela metade" if aberta_na_gravacao else "não abriu",
                                             f"{qual_aula(posicao, numero)}: {fim}", ok=None if parado else False)
                if parado:
                    motivo = fim
                    break
                metade += 1 if aberta_na_gravacao else 0
                videos_pulados.add(numero)
                anotar_a_tentativa_do_video(numero)
                continue
            if guardada and repetida:
                anotar_a_aula_gravada(posicao, numero, sem_video=True, repetida=repetida)
                sem_video, repetidas = sem_video + 1, repetidas + 1
                falhas = sem_player = deixadas = 0
                deu = "sem nada escrito embaixo" if info["problema"] else descrever_a_aula_guardada(info)
                registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, SO_A_PAGINA,
                                             f"{qual_aula(posicao, numero)}: o vídeo é o da aula {repetida[1]} do curso "
                                             f"{repetida[0]}; {deu}", ok=True)
                continue
            if guardada:
                # Um documento ou um texto, guardado com a página (pedidos do Rafael de 23/11/2026:
                # DECISOES.md, Trabalho com o Claude).
                anotar_a_aula_gravada(posicao, numero, sem_video=True)
                sem_video += 1
                falhas = sem_player = deixadas = 0
                registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "guardada sem vídeo",
                                             f"{qual_aula(posicao, numero)}: {descrever_a_aula_guardada(info)}",
                                             ok=True)
                continue
            if fim == SEM_O_MUDO or (nova and fim == nova.CONTEUDO_SEM_CAMINHO):
                # O conteúdo da plataforma nova que ainda não tem caminho (a publicação, o documento) para a vez nele:
                # nenhuma aula é pulada, e o Claude faz o caminho (o registro diz qual).
                if fim != SEM_O_MUDO:
                    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "não abriu",
                                                 f"{qual_aula(posicao, numero)}: {fim}", ok=False)
                motivo = fim
                break
            if aberta_na_gravacao and info:
                resultado = "não guardada"
                pular.add((posicao, numero))
            else:
                resultado = "pela metade" if aberta_na_gravacao else "não abriu"
                if (fim == OUTRA_PAGINA or no_video_pela_metade(fim) or sem_o_player(aberta_na_gravacao, fim)
                        or SEM_A_AULA_NA_LISTA in fim):
                    # O vídeo que não toca do início ao fim (ou que não é o da aula) fica para a noite seguinte, e a
                    # noite segue; a videoaula cujo player não chegou, também, e a aula que a lista não mostra: sem
                    # isso, a vez pararia sempre nela, e nenhuma aula depois dela seria gravada.
                    pular.add((posicao, numero))
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, resultado,
                                         f"{qual_aula(posicao, numero)}: {fim}",
                                         ok=None if fim in PARADAS_DA_AULA else False)
            if resultado == "pela metade":
                metade += 1
            if fim in PARADAS_DA_AULA:
                motivo = fim
                break
            if fim.startswith((NAO_DO_INICIO, PULOU_UM_PEDACO)):
                # O site guarda onde a aula parou, e o Reiniciar do player não a voltou ao começo: não é falha do
                # caminho, e a noite segue (o registro diz em que segundo o vídeo começou).
                continue
            if sem_o_player(aberta_na_gravacao, fim):
                # A página abriu, e só o player não chegou: a noite segue para a aula seguinte, pelo Próximo dela.
                # Uma série delas (o site sem os vídeos) para a vez.
                sem_player += 1
                if sem_player >= SEM_O_PLAYER_SEGUIDAS:
                    motivo = fim
                    break
                continue
            falhas += 1
            if falhas >= FALHAS_SEGUIDAS:
                deixadas += 1
                if not nova or fim.startswith(LIGACAO_CAIU) or deixadas >= AULAS_DEIXADAS:
                    motivo = fim
                    break
                pular.add((posicao, numero))
                falhas = 0
    finally:
        soltar_o_sinal()
        ajudante.acabar()
    parada = ajudante.problema or motivo
    if parada == PARADA_POR_SINAL:
        parada = f"{parada} ({parada_pedida()})"
    if parada == PEDIRAM_O_CELULAR:
        # Quem pediu (o robô, o explorar ou o Flow), para o checkup mostrar de onde vêm as vezes cortadas.
        parada = f"{parada} (quem pediu: {estado_da_noite().get('pedido_por') or '?'})"
    resumo = (f"{gravadas} aula(s) gravada(s), {ajudante.guardadas} guardada(s), {metade} pela metade, "
              f"{sem_video} sem vídeo guardada(s)"
              + (f", {repetidas} dela(s) com o vídeo já visto noutro curso" if repetidas else "")
              + (f", {videos_gravados} vídeo(s) do YouTube gravado(s)" if videos_gravados else "")
              + f"; parou: {parada}")
    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_NOITE, "concluída", resumo, ok=not ajudante.problema)
    if motivo == SEM_AULA_POR_GRAVAR and not pular and not videos_pulados and curso_o_dia_todo():
        # Nada ficou para a vez seguinte (a aula que não abriu hoje está em `pular`): o dia volta ao robô.
        _anotar(aulas_acabaram_em=_texto(_agora()))
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_NOITE, "as aulas acabaram", "o dia volta ao robô", ok=True)
    # A vez que não gravou nem guardou nada (a aula da vez não coube nem no começo dela) espera a volta de sempre:
    # ligada a cada minuto, ela pararia a cada minuto do mesmo jeito. A que parou pelo código novo, não: a seguinte já
    # começa com ele. A que parou para a Saúde do dia também não: a seguinte começa logo depois da leitura (P348 2).
    _anotar(fim_da_vez=_texto(_agora()),
            seguinte_logo=bool(curso_o_dia_todo() and not ajudante.problema
                               and (motivo in (CODIGO_NOVO, ENTRE_AS_AULAS)
                                    or (motivo == NAO_CABE and (gravadas or sem_video)))))
    return resumo


# A lista lida de novo, na hora, com a ligação nova, quando a ligação com a leitura da tela cai no meio dela: em
# 20/12/2026, às 05:45, a descida da formação antiga caiu com RemoteDisconnected 3 min depois do último dos 34 módulos,
# e a vez esperaria 1 h para começar tudo de novo. Antes da 2ª, ESPERA_DA_RELIGACAO segundos para o celular voltar.
TENTATIVAS_DA_LISTA = 2
ESPERA_DA_RELIGACAO = 30


def _ler_a_lista_da_plataforma_nova(nova, numero, conectar, trava, pausa):
    """
    A lista do curso novo lida pela vez (cursos_plataforma_nova.preparar_a_lista), com o celular preparado como para
    uma aula (mudo, o Menu de acessibilidade e o Chrome em pé), sem o explorar, que pediria o celular e cortaria a
    aula seguinte; a tela da lista que não foi lida vai aos casos, e o erro no meio não derruba a vez. A ligação com a
    leitura da tela que cai no meio (ligacao_caiu) é religada, e a lista lida de novo, até TENTATIVAS_DA_LISTA. (lida, o
    que dizer no registro, só números e palavras fixas).
    """
    import casos_robo
    with trava() as livre:
        if not livre:
            return False, f"a lista do curso {numero} não foi lida (o celular com o robô)"
        d = None
        for tentativa in range(1, TENTATIVAS_DA_LISTA + 1):
            try:
                anotar_o_sinal()
                d = casos_robo.com_historico(conectar())
                calar_o_celular(d)
                menu_do_curso(d, pausa)
                if chrome_em_pe(d, pausa) == CHROME_DEITADO:
                    return False, f"a lista do curso {numero} não foi lida ({CHROME_DEITADO})"
                lida, detalhe = nova.preparar_a_lista(d, numero, pausa)
            except Exception as e:
                lida, detalhe = False, f"a lista do curso {numero} não foi lida ({type(e).__name__})"
                if ligacao_caiu(e) and tentativa < TENTATIVAS_DA_LISTA:
                    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, LISTA_NAO_LIDA,
                                                 f"{detalhe}; de novo, com a ligação nova", ok=False)
                    pausa(ESPERA_DA_RELIGACAO)
                    continue
            break
        if not lida and d is not None:
            try:
                guardar_o_caso(d, detalhe, "lista não lida", passo="ler a lista da plataforma nova")
            except Exception as e:
                print(f"caso da lista: não foi guardado ({type(e).__name__})")
        return lida, detalhe


def _volta_sem_gravar(nova, fazer, anotar, conectar, trava, pausa, conectado, reconectar):
    """
    Uma volta da vez pelas aulas da plataforma nova sem gravar nada: a conferência das repetidas (nova.conferir_as_repetidas) ou a
    leitura das páginas que faltam (nova.ler_as_paginas), com o celular preparado como para uma aula: mudo, o Menu de acessibilidade e o
    Chrome em pé. A ligação com a leitura da tela que cai no meio é religada uma vez, e o que já foi feito fica guardado. anotar(nova, contas)
    vai ao registro. Devolve o porquê fixo de a vez parar, ou "" para seguir.
    """
    if not conectado() and not _reconectado(reconectar):
        return "o celular desconectado"
    with trava() as livre:
        if not livre:
            return "o celular com o robô"
        anotar_o_sinal()
        inicio = _texto(_agora())

        def vigiar():
            anotar_o_sinal()
            if parada_pedida():
                return PARADA_POR_SINAL
            if pediram_o_celular(inicio):
                return PEDIRAM_O_CELULAR
            if pedido_entre_as_aulas():
                return ENTRE_AS_AULAS
            return "" if _madrugada_agora() else "a madrugada acabou"
        for tentativa in range(1, TENTATIVAS_DA_LISTA + 1):
            try:
                d = conectar()
                if not calar_o_celular(d):
                    return SEM_O_MUDO
                menu_do_curso(d, pausa)
                if chrome_em_pe(d, pausa) == CHROME_DEITADO:
                    return CHROME_DEITADO
                contas, parou = fazer(d, pausa, vigiar)
                anotar(nova, contas)
                return parou
            except Exception as e:
                if not ligacao_caiu(e):
                    raise
                registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, LIGACAO_CAIU,
                                             f"{type(e).__name__} em {lugar_do_erro(e)}", ok=False)
                if tentativa < TENTATIVAS_DA_LISTA:
                    pausa(ESPERA_DA_RELIGACAO)
        return LIGACAO_CAIU


def _anotar_as_paginas(nova, contas):
    """O registro da volta das páginas, por curso: quantas tinham algo para ler, quantas não, as que não abriram e quantas faltam."""
    for numero, resultados in contas.items():
        lidas = resultados.get(nova.COM_ALGO_PARA_LER, 0) + resultados.get(nova.SEM_NADA_EMBAIXO, 0)
        registro_processos.registrar(
            REGISTRO_DO_CURSO, PROCESSO_DAS_PAGINAS, "lidas" if lidas else "não abriram",
            f"curso {numero}: " + ", ".join(f"{quantas} {o_que}" for o_que, quantas in resultados.items())
            + f"; faltam {nova.paginas_por_ler(numero)}", ok=bool(lidas) or (None if nova.PAGINA_CORTADA in resultados else False))


def _anotar_as_repetidas(nova, contas):
    """O registro da volta da conferência, por curso: quantas bateram no segundo, quantas vão ser gravadas e quantas faltam."""
    for numero, resultados in contas.items():
        iguais, diferentes = resultados.get(nova.IGUAL, 0), resultados.get(nova.DIFERENTE, 0)
        sem_abrir = "; ".join(f"{quantas} sem conferir ({porque})" for porque, quantas in resultados.items()
                              if porque not in (nova.IGUAL, nova.DIFERENTE))
        registro_processos.registrar(
            REGISTRO_DO_CURSO, PROCESSO_DAS_REPETIDAS, "conferidas" if iguais or diferentes else "não abriram",
            f"curso {numero}: {iguais} com a mesma duração, {diferentes} com outra (vão ser gravadas)"
            f"{'; ' + sem_abrir if sem_abrir else ''}; faltam {nova.repetidas_em_numeros(numero)[1]}",
            ok=bool(iguais or diferentes))


def abrir_aulas(texto_cifrado, valor_chave, destino):
    """Abre o pacote do ramo numa pasta (no scratchpad do Claude, nunca no repositório). Devolve as aulas."""
    from cryptography.fernet import Fernet
    dados = Fernet(valor_chave.strip().encode("ascii")).decrypt(texto_cifrado.strip().encode("ascii"))
    with zipfile.ZipFile(io.BytesIO(dados)) as arquivo_zip:
        arquivo_zip.extractall(destino)
    return sorted(nome for nome in os.listdir(destino) if os.path.isdir(os.path.join(destino, nome)))


def _ler_aulas(caminho, destino):
    """Abre no scratchpad do Claude o pacote baixado do ramo aulas-curso, com a chave do ambiente dele."""
    import registro_privado
    from cryptography.fernet import InvalidToken
    valor = os.environ.get(registro_privado.VARIAVEL_CHAVE, "")
    if not valor:
        print(f"Falta a variável {registro_privado.VARIAVEL_CHAVE} no ambiente do Claude.")
        return 1
    with open(caminho, encoding="ascii") as arquivo:
        texto_cifrado = arquivo.read()
    try:
        nomes = abrir_aulas(texto_cifrado, valor, destino)
    except (InvalidToken, ValueError):
        print("A chave do ambiente não abre este arquivo: o servidor pode ter gerado outra (o bot manda a nova).")
        return 1
    print(f"{len(nomes)} aula(s) em {destino}:")
    for nome in nomes:
        print(f"   {nome}")
    if os.path.exists(os.path.join(destino, "mapa.json")):
        print("   mapa.json (a lista das aulas de cada curso e o que a noite já guardou)")
    return 0


# --- A conferência das gravações (pedido do Rafael, 10/12/2026) ---
# Quando o Claude fica um tempo sem olhar as aulas (o crédito dele acabou), o celular continua gravando; na volta, as
# aulas gravadas nesse meio são conferidas pelos números, antes de o Claude chegar a cada uma (checar_as_gravacoes): a
# duração gravada contra a da lista, o problema da gravação, a fala reconhecida, as fotos da tela, as aulas que a noite
# passou sem gravar e a gravada sem a pasta no servidor. A que não serve volta para a noite gravar de novo (o refazer
# do cursos_robo.yml), e o check de cada aula continua só depois de o Claude ver a aula inteira. As regravações da
# P379 1 que a vez ainda não alcançou (a fila anda na ORDEM_DOS_CURSOS) ficam à parte, só contadas: a noite não
# passou delas (17/12/2026, 237 aulas dos cursos 2 e 7 davam como puladas com a vez ainda no curso 1).
# Pedido do Rafael (10/12/2026): DECISOES.md, Trabalho com o Claude.
COBERTURA_MINIMA, COBERTURA_MAXIMA = 0.9, 1.15
# O gravador liga antes do vídeo e para depois dele: toda aula sai uns 25 s mais longa que a lista (as 24 "mais longas"
# da 1ª conferência, em 10/12/2026, de 22 a 26 s a mais, nas aulas curtas). Mais longa não perde nada da aula: só a
# que passa da lista em mais de 15% e de SOBRA_DO_GRAVADOR segundos é olhada (o vídeo parado no meio ou recomeçado).
SOBRA_DO_GRAVADOR = 60
PALAVRAS_POR_MINUTO_MINIMAS = 5
# O som da aula inteira, do primeiro ao último segundo (pedido do Rafael, 31/12/2026: "tenha garantia de que teve áudio a aula inteira"; a
# aula que começa muda e só ganha o som na metade não serve): o que o gravador pega antes do play e depois do fim, e quantos segundos da
# aula sem som pedem o olhar e a gravação de novo.
ANTES_DO_PLAY, DEPOIS_DO_FIM, SEM_SOM_A_MAIS, SEM_SOM_DEMAIS = 15, 45, 10, 60
REFAZER, OLHAR = "refazer", "olhar"
PASTA_DE_AULA = re.compile(r"(\d{8}-\d{6})-c(\d{2})-a(\d{3})")


def suspeitas_da_gravacao(info, segundos_da_lista=None, exata=True):
    """
    [(o que fazer, porquê fixo)] da aula guardada, pelos números do aula.json dela (info); [] quando ela serve.
    REFAZER: o problema da gravação, a mais curta que a lista (segundos_da_lista) ou a página sem as telas. OLHAR: a
    mais longa que a lista além da sobra do gravador, a fala quase nenhuma (a aula pode ser só música ou tela) e o
    vídeo sem as fotos da tela. O pedaço da aula sem som (falta_de_som) é REFAZER a partir de SEM_SOM_DEMAIS segundos, e
    OLHAR abaixo disso; exata=False quando a duração da lista é arredondada.
    """
    suspeitas = [(REFAZER, info["problema"])] if info.get("problema") else []
    tipo = info.get("tipo")
    if tipo in (SEM_VIDEO, PAGINA_DA_VIDEOAULA):
        if not info.get("telas"):
            suspeitas.append((REFAZER, "sem as telas da página"))
        return suspeitas
    if tipo:
        # Os segundos pedidos pelo Claude (SEGUNDOS_PEDIDOS) não são uma gravação de aula.
        return suspeitas
    gravados = info.get("segundos") or 0
    if segundos_da_lista:
        cobertura = gravados / segundos_da_lista
        if cobertura < COBERTURA_MINIMA:
            suspeitas.append((REFAZER, f"mais curta que a lista ({cobertura:.0%})"))
        elif cobertura > COBERTURA_MAXIMA and gravados - segundos_da_lista > SOBRA_DO_GRAVADOR:
            suspeitas.append((OLHAR, f"mais longa que a lista ({cobertura:.0%})"))
    falta, trecho = falta_de_som(info, segundos_da_lista if exata else None)
    if falta > SEM_SOM_A_MAIS:
        # O trecho igual em duas gravações é da própria aula (_volta_pelo_som).
        suspeitas.append((REFAZER if falta >= SEM_SOM_DEMAIS and not info.get("som_da_aula") else OLHAR,
                          f"{falta} s da aula sem som, o maior trecho de {trecho[0]} a {trecho[1]} s"))
    minutos = gravados / 60
    if minutos >= 1 and (info.get("palavras") or 0) < PALAVRAS_POR_MINUTO_MINIMAS * minutos:
        suspeitas.append((OLHAR, f"quase sem fala ({info.get('palavras') or 0} palavra(s) em {minutos:.0f} min)"))
    if not info.get("folhas"):
        suspeitas.append((OLHAR, "sem as fotos da tela"))
    return suspeitas


def _pastas_das_aulas():
    """{(curso, aula): [nome da pasta]} de todas as pastas de aula no servidor, também a que ainda está sendo escrita."""
    pastas = {}
    if not os.path.isdir(PASTA_DAS_AULAS):
        return pastas
    for nome in sorted(os.listdir(PASTA_DAS_AULAS)):
        achado = PASTA_DE_AULA.fullmatch(nome)
        if achado and os.path.isdir(os.path.join(PASTA_DAS_AULAS, nome)):
            pastas.setdefault((int(achado.group(2)), int(achado.group(3))), []).append(nome)
    return pastas


def aceitar_as_escuras(agora=None, mapa=None):
    """
    As aulas recusadas como pretas que passam pela regra da P373 1 (escuras, com a fala ouvida) e não estão gravadas nem
    vistas: a gravação mais nova de cada uma fica como a da aula (o problema sai do aula.json, com a marca "escura"), as
    outras pastas recusadas como pretas da mesma aula saem do servidor, e a aula fica como gravada, na hora dessa
    gravação. Roda no começo de cada vez da gravação. Devolve [(curso, aula, quantas pastas saíram)].
    """
    mapa = mapa or mapa_das_aulas()
    aceitas = []
    for (posicao, numero), nomes in sorted(_pastas_das_aulas().items()):
        lista = lista_do_curso(posicao, mapa) if posicao else []
        if not 1 <= numero <= len(lista) or lista[numero - 1].get("gravada_em") or lista[numero - 1].get("vista_em"):
            continue
        recusadas = []
        for nome in nomes:
            caminho = os.path.join(PASTA_DAS_AULAS, nome, "aula.json")
            try:
                with open(caminho, encoding="utf-8") as arquivo:
                    info = json.load(arquivo)
            except (OSError, ValueError):
                continue
            if info.get("tipo") or info.get("problema") != IMAGEM_PRETA:
                continue
            medidos = {"segundos": info.get("segundos"), "brilho": info.get("brilho"), "som": info.get("som"),
                       "tem_som": info.get("som") is not None}
            recusadas.append((info.get("gravada_em") or "", nome, info, problema(medidos, info.get("palavras"))))
        servem = sorted((gravada_em, nome) for gravada_em, nome, _info, porque in recusadas if not porque)
        if not servem:
            continue
        gravada_em, guardada = servem[-1]
        info = next(info for _quando, nome, info, _porque in recusadas if nome == guardada)
        info.update(problema="", escura=True)
        with open(os.path.join(PASTA_DAS_AULAS, guardada, "aula.json"), "w", encoding="utf-8") as saida:
            json.dump(info, saida, ensure_ascii=False, indent=1)
        saidas = [nome for _quando, nome, _info, _porque in recusadas if nome != guardada]
        for nome in saidas:
            shutil.rmtree(os.path.join(PASTA_DAS_AULAS, nome), ignore_errors=True)
        try:
            quando = datetime.strptime(gravada_em, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
        except ValueError:
            quando = _agora(agora)
        anotar_a_aula_gravada(posicao, numero, quando)
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "aceita escura",
                                     f"{qual_aula(posicao, numero)}: escura com a fala ouvida (P373 1); "
                                     f"{len(saidas)} gravação(ões) recusada(s) apagada(s)", ok=True)
        aceitas.append((posicao, numero, len(saidas)))
    return aceitas


def _ultima_tentativa(posicao, numero, linhas):
    """O resultado e o porquê fixo da última tentativa da aula no registro (linhas da sequencia), ou ""."""
    comeco = f"{qual_aula(posicao, numero)}:"
    for _momento, _processo, resultado, detalhe, _origem in reversed(linhas):
        if (detalhe or "").startswith(comeco):
            return f"{resultado}: {detalhe[len(comeco):].strip()}"
    return ""


def _o_que_fazer(suspeitas):
    """REFAZER, OLHAR ou "" (serve), pelas suspeitas de uma gravação."""
    fazeres = {fazer for fazer, _porque in suspeitas}
    return REFAZER if REFAZER in fazeres else OLHAR if fazeres else ""


def checar_as_gravacoes(desde="", mapa=None, agora=None):
    """
    A conferência das gravações guardadas no servidor desde o momento (AAAA-MM-DD, ou tudo), só em números, por aula:
    {"cursos": {curso: {"aulas", "pastas", "ok", REFAZER, OLHAR}}, "suspeitas": [{"curso", "aula", "tipo",
    "gravada_em", "segundos", "da_lista", "suspeitas": [(o que fazer, porquê)], "vezes", "palavras", "som",
    "brilho"}],
    "buracos": [(curso, aula, a última tentativa)], "sem_pasta": [(curso, aula, gravada_em)], "no_ajudante": [(curso,
    aula, gravada_em)], "na_fila": {curso: quantas}}. A gravada sem a pasta que ainda espera a leitura do ajudante (a
    gravação com o .json na PASTA_DAS_GRAVACOES) vai em "no_ajudante", nunca no refazer: a pasta só nasce da leitura, e
    a vez grava a aula seguinte enquanto o ajudante lê as de antes, uma por vez. As pastas da mesma aula
    contam pelo tipo (o vídeo e a página dele): a gravação que serve vale pelas tentativas de antes que não serviram, e,
    sem nenhuma que sirva, vale a mais nova, com quantas foram (vezes). Os buracos: as aulas antes da última gravada de
    cada curso que não foram gravadas nem vistas, menos as regravações que a vez ainda não alcançou (na_fila).
    """
    mapa = mapa or mapa_das_aulas()
    resultado = {"cursos": {}, "suspeitas": [], "buracos": [], "sem_pasta": [], "no_ajudante": [], "na_fila": {}}
    pastas = _pastas_das_aulas()
    no_ajudante = {(dados.get("posicao"), dados.get("numero")) for _caminho, dados in gravacoes_esperando()}
    for (posicao, numero), nomes in sorted(pastas.items()):
        if not posicao:
            continue
        # O vídeo do YouTube de uma aula tem a duração só quando o Claude a manda com a lista dos vídeos.
        lista = videos_recomendados() if posicao == CURSO_DO_YOUTUBE else lista_do_curso(posicao, mapa)
        da_vez = lista[numero - 1] if 1 <= numero <= len(lista) else {}
        da_lista, exata = da_vez.get("segundos"), bool(duracao_certa(posicao, da_vez))
        por_tipo = {}
        for nome in nomes:
            try:
                with open(os.path.join(PASTA_DAS_AULAS, nome, "aula.json"), encoding="utf-8") as arquivo:
                    info = json.load(arquivo)
            except (OSError, ValueError):
                continue
            gravada_em = info.get("gravada_em") or ""
            if desde and gravada_em < desde or info.get("tipo") == SEGUNDOS_PEDIDOS:
                continue
            por_tipo.setdefault(info.get("tipo") or "vídeo", []).append((gravada_em, info))
        if not por_tipo:
            continue
        contas = resultado["cursos"].setdefault(posicao, {"aulas": 0, "pastas": 0, "ok": 0, REFAZER: 0, OLHAR: 0})
        contas["aulas"] += 1
        fazeres = set()
        for tipo, gravacoes in sorted(por_tipo.items()):
            contas["pastas"] += len(gravacoes)
            avaliadas = sorted(((gravada_em, info, suspeitas_da_gravacao(info, da_lista, exata))
                                for gravada_em, info in gravacoes), key=lambda gravacao: gravacao[0])
            servem = [gravacao for gravacao in avaliadas if _o_que_fazer(gravacao[2]) != REFAZER]
            gravada_em, info, suspeitas = (servem or avaliadas)[-1]
            fazeres.add(_o_que_fazer(suspeitas))
            if suspeitas:
                resultado["suspeitas"].append({
                    "curso": posicao, "aula": numero, "tipo": tipo, "gravada_em": gravada_em,
                    "segundos": info.get("segundos"), "da_lista": da_lista, "suspeitas": suspeitas,
                    "vezes": 1 if servem else len(avaliadas), "palavras": info.get("palavras"), "som": info.get("som"),
                    "brilho": info.get("brilho")})
        contas[REFAZER if REFAZER in fazeres else OLHAR if OLHAR in fazeres else "ok"] += 1
    linhas = registro_processos.sequencia(REGISTRO_DO_CURSO, PROCESSO_DA_AULA,
                                          _texto(_agora(agora) - timedelta(days=3)))
    fronteira = _fronteira_das_regravacoes(mapa)
    for indice, posicao in enumerate(TODOS_OS_CURSOS):
        lista = lista_do_curso(posicao, mapa)
        feitas = [i for i, aula in enumerate(lista, 1) if aula.get("gravada_em") or aula.get("vista_em")]
        for numero in range(1, max(feitas, default=0)):
            aula = lista[numero - 1]
            if aula.get("gravada_em") or aula.get("vista_em") or aula.get("fora"):
                # A de fora: a aula de um curso novo já vista noutro curso (P403 1, P427 1 e P432), que a vez não
                # grava.
                continue
            if aula.get(MARCA_DA_REGRAVACAO) and (fronteira is None or (indice, numero) > fronteira):
                resultado["na_fila"][posicao] = resultado["na_fila"].get(posicao, 0) + 1
            else:
                resultado["buracos"].append((posicao, numero, _ultima_tentativa(posicao, numero, linhas)))
        for numero, aula in enumerate(lista, 1):
            gravada_em = aula.get("gravada_em") or ""
            if gravada_em and not aula.get("vista_em") and gravada_em >= desde and (posicao, numero) not in pastas:
                resultado["no_ajudante" if (posicao, numero) in no_ajudante else "sem_pasta"].append(
                    (posicao, numero, gravada_em))
    return resultado


def _fronteira_das_regravacoes(mapa):
    """
    Até onde a vez chegou nas regravações da P379 1: (o lugar do curso em ORDEM_DOS_CURSOS, a aula) da última, na
    ordem da fila, gravada depois de elas irem à fila (na_fila_em da CHAVE_DAS_REGRAVACOES), ou None antes da 1ª. As
    marcadas depois dela ainda esperam a vez.
    """
    na_fila_em = (db.ler_config(CHAVE_DAS_REGRAVACOES, {}) or {}).get("na_fila_em") or ""
    fronteira = None
    if na_fila_em:
        for indice, posicao in enumerate(ORDEM_DOS_CURSOS):
            for numero, aula in enumerate(lista_do_curso(posicao, mapa), 1):
                if aula.get(MARCA_DA_REGRAVACAO) and (aula.get("gravada_em") or "") >= na_fila_em:
                    fronteira = (indice, numero)
    return fronteira


def _numeros_para_o_refazer(pares):
    """As aulas (curso, aula) no formato do refazer do cursos_robo.yml (ex.: 7:21,30;6:5)."""
    por_curso = {}
    for posicao, numero in pares:
        por_curso.setdefault(posicao, set()).add(numero)
    return ";".join(f"{posicao}:{','.join(str(n) for n in sorted(numeros))}"
                    for posicao, numeros in sorted(por_curso.items()))


def _quando(gravada_em):
    """AAAA-MM-DD HH:MM:SS em DD/MM HH:MM."""
    return f"{gravada_em[8:10]}/{gravada_em[5:7]} {gravada_em[11:16]}" if len(gravada_em) >= 16 else gravada_em


def _checar(desde):
    """A conferência das gravações pelo cursos_robo.yml (checar): o log diz só números e porquês fixos."""
    if desde and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", desde):
        print("A data vai como AAAA-MM-DD (ex.: 2026-12-05), ou nada para todas as aulas guardadas.")
        return 2
    feito = checar_as_gravacoes(desde)
    aulas = sum(contas["aulas"] for contas in feito["cursos"].values())
    pastas = sum(contas["pastas"] for contas in feito["cursos"].values())
    print(f"Gravações conferidas{' desde ' + desde if desde else ''}: {aulas} aula(s) em {pastas} pasta(s) no "
          "servidor")
    for posicao in (*TODOS_OS_CURSOS, CURSO_DO_YOUTUBE):
        contas = feito["cursos"].get(posicao)
        if contas:
            nome = "vídeos do YouTube" if posicao == CURSO_DO_YOUTUBE else f"curso {posicao}"
            print(f"{nome}: {contas['aulas']} aula(s) em {contas['pastas']} pasta(s): {contas['ok']} ok, "
                  f"{contas[REFAZER]} para refazer, {contas[OLHAR]} para olhar")
    refazer = []
    mapa = mapa_das_aulas()
    for achado in feito["suspeitas"]:
        posicao, numero, suspeitas = achado["curso"], achado["aula"], achado["suspeitas"]
        fazer = _o_que_fazer(suspeitas)
        youtube = posicao == CURSO_DO_YOUTUBE
        lista = videos_recomendados() if youtube else lista_do_curso(posicao, mapa)
        gravada = 1 <= numero <= len(lista) and lista[numero - 1].get("gravado_em" if youtube else "gravada_em")
        if fazer == REFAZER and gravada and not lista[numero - 1].get("vista_em"):
            # A que a noite não marcou como gravada já volta sozinha (os buracos, abaixo); a vista, não.
            refazer.append((posicao, numero))
        gravados, da_lista = achado["segundos"], achado["da_lista"]
        numeros_da_aula = [f"{gravados} s de {da_lista} s da lista"] if gravados and da_lista else []
        if achado["palavras"] is not None:
            numeros_da_aula.append(f"fala: {achado['palavras']} palavra(s)")
        if achado["som"] is not None:
            numeros_da_aula.append(f"som: {achado['som']} LUFS")
        if achado["brilho"] is not None:
            # O preto puro (0) é o do player que não deixa gravar a imagem; 1 a BRILHO_DO_PRETO, o vídeo escuro.
            numeros_da_aula.append(f"brilho: {achado['brilho']} de 255")
        vezes = f"{achado['vezes']} gravações, a última " if achado["vezes"] > 1 else "gravada "
        print(f"Para {fazer}: {qual_aula(posicao, numero)} ({achado['tipo']}, {vezes}"
              f"{_quando(achado['gravada_em'])}): {'; '.join(porque for _f, porque in suspeitas)}"
              + "".join(f"; {numero_da_aula}" for numero_da_aula in numeros_da_aula))
    for posicao, numero, tentativa in feito["buracos"]:
        print(f"A noite passou sem gravar: curso {posicao}, aula {numero}"
              + (f" (a última tentativa: {tentativa})" if tentativa else " (sem tentativa nos últimos 3 dias)"))
    if feito["na_fila"]:
        print("Na fila das regravações, ainda sem a vez: " + "; ".join(
            f"curso {posicao}: {feito['na_fila'][posicao]} aula(s)" for posicao in ORDEM_DOS_CURSOS
            if posicao in feito["na_fila"]))
    for posicao, numero, gravada_em in feito["sem_pasta"]:
        refazer.append((posicao, numero))
        print(f"Gravada sem a pasta no servidor: curso {posicao}, aula {numero} (gravada {_quando(gravada_em)})")
    for posicao, numero, gravada_em in feito["no_ajudante"]:
        print(f"Esperando a leitura do ajudante no servidor: curso {posicao}, aula {numero} "
              f"(gravada {_quando(gravada_em)})")
    if refazer:
        print(f"Para refazer pelo cursos_robo.yml: {_numeros_para_o_refazer(refazer)}")
    elif not feito["buracos"]:
        print("Nenhuma gravação para refazer.")
    return 0


def _aulas(argumentos):
    """O que o cursos_robo.yml pede das aulas guardadas (só contagens e nomes de pasta no log)."""
    if argumentos[:1] == ["checar"] and len(argumentos) <= 2:
        return _checar(argumentos[1] if len(argumentos) == 2 else "")
    if argumentos == ["contar"]:
        print(len(aulas_guardadas()))
        return 0
    if argumentos == ["ultima"]:
        partes = partes_do_pacote()
        print(nome_do_pacote(partes[-1]) if partes else "")
        return 0
    if argumentos == ["tem-lista"]:
        print(1 if tem_lista() else 0)
        return 0
    if argumentos == ["espiar"]:
        print("\n".join(espiar_a_gravacao()))
        return 0
    if argumentos == ["ajudante"]:
        resultado = recomecar_o_ajudante()
        print(f"Leitor das aulas: {resultado}")
        return int(resultado == "não ligou")
    if argumentos == ["guardados"]:
        linhas, cifrado = resumo_dos_guardados()
        print("\n".join(linhas))
        print(f"números, nomes e sites, cifrados para o Claude: {cifrado}")
        return 0
    if argumentos[:1] == ["endereco"] and len(argumentos) == 2:
        cifrado = endereco_cifrado(argumentos[1])
        print(f"endereço da aula, cifrado para o Claude: {cifrado}" if cifrado else "Sem essa aula no mapa, ou sem o endereço dela.")
        return 0 if cifrado else 2
    if argumentos[:1] == ["cifrado"] and len(argumentos) <= 2:
        print(cifrado_das_aulas(argumentos[1] if len(argumentos) == 2 else None))
        return 0
    if argumentos[:1] == ["apagar"] and len(argumentos) == 2 and (
            NOME_DA_AULA.fullmatch(argumentos[1]) or PARTE_DA_AULA.fullmatch(argumentos[1])):
        aula, ultima = _ate(argumentos[1])
        inteiras = apagar_aulas(argumentos[1])
        if ultima is None:
            print(f"{inteiras} aula(s) apagada(s) do servidor.")
        else:
            ficam = len(_folhas_da_aula(aula)) if aula in aulas_guardadas() else 0
            print(f"{inteiras} aula(s) apagada(s) do servidor e a parte da aula grande, até a folha {ultima}; "
                  f"{ficam} folha(s) dela ficam para a próxima parte.")
        return 0
    if argumentos[:1] == ["ler"] and len(argumentos) == 3:
        return _ler_aulas(argumentos[1], argumentos[2])
    if argumentos[:1] in (["vistas"], ["refazer"]) and len(argumentos) == 2:
        return _conferir(argumentos[1], vistas=argumentos[0] == "vistas")
    if argumentos[:1] == ["segundos"] and len(argumentos) == 2:
        return _puxar(argumentos[1])
    if argumentos[:1] == ["youtube"] and len(argumentos) == 2:
        return _guardar_os_videos(argumentos[1])
    if argumentos[:1] == ["entradas"] and len(argumentos) == 2:
        return _guardar_as_entradas(argumentos[1])
    if argumentos[:1] == ["notas"] and len(argumentos) == 3:
        letras = guardar_as_notas(argumentos[1], argumentos[2])
        if letras is None:
            print("As anotações não foram guardadas: o nome não serve ou o texto não abre com a chave do servidor.")
            return 2
        print(f"Anotações guardadas: {letras} letra(s); {len(notas_guardadas())} lote(s) no servidor.")
        return 0
    print("uso: cursos_robo.py aulas contar | ultima | tem-lista | cifrado [ATE] | apagar ATE | ler ARQUIVO PASTA | "
          "vistas AULAS | refazer AULAS (AULAS: 4:15,16;5:2-35) | segundos PEDIDO (PEDIDO: 4:10:750-765,790) | "
          "checar [AAAA-MM-DD] | guardados | endereco AULA | espiar | youtube CIFRADO | entradas CIFRADO | notas NOME CIFRADO")
    return 2


# --- A gravação em andamento, vista sem parar (cursos_robo.yml, ação espiar) ---
# Em 27/12/2026, a aula 4 do curso 32 tocou duas vezes por quase 2 h com a sessão de mídia parada em 0 s, e cada gravação foi embora sem
# o Claude poder ver se o vídeo andava na tela. Só lê, pelo adb, sem o servidor da leitura da tela, que é o da vez: nada é tocado, e a
# gravação segue. O log diz só números; os prints vão a um caso, cifrados.
PRINTS_DO_ESPIAR, ESPERA_DO_ESPIAR = 3, 6


def numeros_da_sessao(texto, pacote=PACOTE_DO_CHROME):
    """Os números crus da sessão do Chrome no dumpsys media_session: {"estado", "posicao", "velocidade", "anotada"} (ms); {} sem ela."""
    do_pacote = False
    for linha in (texto or "").splitlines():
        achado = re.match(r"\s*package=(\S+)", linha)
        if achado:
            do_pacote = achado.group(1) == pacote
        achado = re.search(r"state=PlaybackState \{state=(?:[A-Za-z_]+\()?(\d+)\)?, position=(-?\d+)", linha)
        if achado and do_pacote:
            velocidade, anotada = re.search(r"speed=(-?[\d.]+)", linha), re.search(r"updated=(\d+)", linha)
            return {"estado": int(achado.group(1)), "posicao": int(achado.group(2)),
                    "velocidade": float(velocidade.group(1)) if velocidade else None,
                    "anotada": int(anotada.group(1)) if anotada else None}
    return {}


def _a_gravacao_de_agora():
    """(o nome, o tamanho em MB, os minutos desde que começou) do vídeo sem o .json, o que o gravador escreve agora; None sem nenhum."""
    if not os.path.isdir(PASTA_DAS_GRAVACOES):
        return None
    nomes = [nome for nome in os.listdir(PASTA_DAS_GRAVACOES)
             if nome.endswith(".mkv") and not os.path.exists(os.path.join(PASTA_DAS_GRAVACOES, nome + ".json"))]
    if not nomes:
        return None
    nome = max(nomes)
    comeco = datetime.strptime(nome[:15], "%Y%m%d-%H%M%S").replace(tzinfo=fuso_horario)
    return nome, os.path.getsize(os.path.join(PASTA_DAS_GRAVACOES, nome)) / 1e6, (_agora() - comeco).total_seconds() / 60


def espiar_a_gravacao(pausa=time.sleep):
    """As linhas do log (só números) da gravação em andamento, com PRINTS_DO_ESPIAR prints da tela num caso."""
    import android_virtual as av
    import casos_robo
    import celular_robo
    alvo, gravacao, linhas, prints = celular_robo.endereco(), _a_gravacao_de_agora(), [], []
    linhas.append(f"gravação: {gravacao[0]}, {gravacao[1]:.0f} MB, começou há {gravacao[2]:.0f} min" if gravacao
                  else "gravação: nenhuma agora")
    for vez in range(PRINTS_DO_ESPIAR if alvo else 0):
        if vez:
            pausa(ESPERA_DO_ESPIAR)
        ligado, sessoes = (av._rodar("adb", "-s", alvo, "shell", *partes, timeout=20) for partes in (
            ("cat", "/proc/uptime"), ("dumpsys", "media_session")))
        relogio = re.match(r"(\d+(?:\.\d+)?)", ligado[1]) if av._ok(ligado) else None
        numeros = numeros_da_sessao(sessoes[1] if av._ok(sessoes) else "")
        ha = (float(relogio.group(1)) * 1000 - numeros["anotada"]) / 1000 if relogio and numeros.get("anotada") else None
        linhas.append(f"sessão do Chrome: estado {numeros['estado']}, posição {numeros['posicao']} ms, velocidade {numeros['velocidade']}, "
                      f"anotada há {'?' if ha is None else f'{ha:.0f}'} s" if numeros else "sessão do Chrome: nenhuma")
        print_da_tela = av._rodar_bytes("adb", "-s", alvo, "exec-out", "screencap", "-p", timeout=30)
        if print_da_tela and print_da_tela[1].startswith(b"\x89PNG"):
            prints.append(print_da_tela[1])
    pasta = casos_robo.guardar(None, "curso", "gravando", "; ".join(linhas), passo="espiar a gravação") if prints else None
    for n, dados in enumerate(prints if pasta else [], 1):
        with Image.open(io.BytesIO(dados)) as imagem:
            menor = imagem.convert("RGB")
            menor.thumbnail((1280, 1280))
            menor.save(os.path.join(pasta, f"agora_{n}.jpg"), quality=80)
    return linhas + [f"prints da tela no caso: {len(prints) if pasta else 0}"]


def _guardar_as_entradas(cifrado):
    """As entradas dos cursos guardados, cifradas pelo Claude (cursos_robo.yml, ação entradas): o log diz só quantas de cada curso."""
    import cursos_guardados
    try:
        guardadas = cursos_guardados.guardar_as_entradas(cifrado)
    except cursos_guardados.EntradasRecusadas as e:
        print(f"As entradas não foram guardadas: {e}.")
        return 2
    print("Entradas guardadas: " + ", ".join(f"curso {numero}: {quantas}" for numero, quantas in sorted(guardadas.items())) + ".")
    return 0


def _guardar_os_videos(cifrado):
    """
    A lista dos vídeos do YouTube que as aulas recomendam, cifrada pelo Claude (cursos_robo.yml, ação youtube): o log
    diz só quantos ficaram, ou o porquê fixo da recusa.
    """
    try:
        quantos = guardar_os_videos(cifrado)
    except VideosRecusados as e:
        print(f"A lista dos vídeos não foi guardada: {e}.")
        return 2
    print(f"{quantos} vídeo(s) recomendado(s) guardado(s).")
    return 0


def _puxar(texto):
    """Os segundos que o Claude pede pelo cursos_robo.yml (P337 1): o log diz só números."""
    try:
        feitos = puxar_os_segundos(texto)
    except ValueError:
        print(f"Os segundos vão como CURSO:AULA:SEGUNDOS, separados por ponto e vírgula, até {MAXIMO_DE_SEGUNDOS} "
              "por trecho (ex.: 4:10:750-765,790;4:11:60).")
        return 2
    if not feitos:
        print("Nenhum segundo pedido.")
        return 2
    for curso, aula, quantos, porque in feitos:
        print(f"curso {curso}, aula {aula}: {quantos} segundo(s) na pasta das aulas"
              + (f" ({porque})" if porque else ""))
    return 0 if any(quantos for _curso, _aula, quantos, _porque in feitos) else 1


def _conferir(texto, vistas):
    """
    A conferência do Claude pelo cursos_robo.yml (conferir ou refazer): as aulas pelos números da lista de cada curso
    (numeros_das_aulas), marcadas como vistas (o check) ou para a noite gravar de novo. O log diz só números.
    """
    try:
        cursos = numeros_das_aulas(texto)
    except ValueError:
        print("As aulas vão como CURSO:AULAS, separados por ponto e vírgula (ex.: 4:15,16;5:2-35).")
        return 2
    if not cursos:
        print("Nenhuma aula pedida.")
        return 2
    mapa = mapa_das_aulas()
    for posicao in sorted(cursos):
        youtube = posicao == CURSO_DO_YOUTUBE
        tamanho = len(videos_recomendados()) if youtube else len(lista_do_curso(posicao, mapa))
        fora = sorted(numero for numero in cursos[posicao] if numero > tamanho)
        if fora:
            print(f"A lista dos vídeos do YouTube tem {tamanho}: o {fora[0]} não existe. Nada mudou." if youtube
                  else f"O curso {posicao} tem {tamanho} aula(s) na lista: a {fora[0]} não existe. Nada mudou.")
            return 2
    for posicao in sorted(cursos):
        mudadas = conferir_as_aulas(posicao, cursos[posicao], vistas=vistas)
        if posicao == CURSO_DO_YOUTUBE:
            feito = "marcado(s) como visto(s)" if vistas else "para a vez gravar de novo"
            print(f"vídeos do YouTube: {mudadas} vídeo(s) {feito}")
            continue
        feito = "marcada(s) como vista(s)" if vistas else "para a noite gravar de novo"
        print(f"curso {posicao}: {mudadas} aula(s) {feito}")
    print(resumo_do_mapa())
    return 0


def ligacao_caiu(e):
    """
    O erro é a ligação com o servidor da leitura da tela do celular (o uiautomator2) caindo, e não um erro do código?
    A biblioteca só religa o servidor dela no erro de HTTP, e a conexão fechada sem resposta (RemoteDisconnected) passa
    direto (como no casos_robo, ESPERA_DA_RELEITURA). A resposta cortada ou vazia da leitura da tela também é a
    ligação caindo: em 16/12/2026, às 20:43, o dump_hierarchy de entrar_na_tela_cheia saiu com JSONDecodeError de
    dentro da biblioteca, e a vez do curso caiu inteira. O JSONDecodeError do código do projeto continua um erro.
    """
    import http.client
    if isinstance(e, json.JSONDecodeError) and _de_dentro_da_leitura_da_tela(e):
        return True
    try:
        from uiautomator2.exceptions import ConnectError, HTTPError
        da_biblioteca = (ConnectError, HTTPError)
    except Exception:
        da_biblioteca = ()
    return isinstance(e, (ConnectionError, http.client.HTTPException) + da_biblioteca)


def _de_dentro_da_leitura_da_tela(e):
    """O erro passou por dentro da biblioteca da leitura da tela do celular (o uiautomator2 ou o requests dela)."""
    import traceback
    return any("uiautomator2" in quadro.filename or "/requests/" in quadro.filename
               for quadro in traceback.extract_tb(e.__traceback__))


def lugar_do_erro(e):
    """
    O último lugar do código do projeto por onde o erro passou (arquivo:linha); sem nenhum, o último da biblioteca. A
    mensagem do erro, que pode ter dados, nunca sai.
    """
    import traceback
    quadros = traceback.extract_tb(e.__traceback__)
    do_projeto = [q for q in quadros if "site-packages" not in q.filename and not q.filename.startswith("/usr/")]
    quadro = (do_projeto or quadros or [None])[-1]
    return f"{os.path.basename(quadro.filename)}:{quadro.lineno}" if quadro else "?"


def anotar_a_queda(e, ajudante=False):
    """A vez (ou o ajudante) que caiu, no registro do curso, com o tipo e o lugar do erro (CAIU)."""
    detalhe = f"{type(e).__name__} em {lugar_do_erro(e)}"
    try:
        if ajudante:
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DO_AJUDANTE, CAIU, detalhe, ok=False)
        else:
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_NOITE, CAIU, detalhe, ok=False)
    except Exception as erro:
        print(f"a queda não foi anotada ({type(erro).__name__})")


def main(argumentos):
    if argumentos == ["instalar"]:
        return 0 if instalar() else 1
    if argumentos == ["estado"]:
        versao = versao_instalada()
        print(f"gravador: {'scrcpy ' + versao if versao else 'não instalado'}")
        return 0
    if argumentos[:1] == ["aulas"]:
        return _aulas(argumentos[1:])
    if argumentos == ["noite"]:
        for sinal in SINAIS_DA_PARADA:
            signal.signal(sinal, _pedir_a_parada)
        try:
            print(noite())
        except Exception as e:
            # O rastro inteiro vai ao journal (o raise), e o registro diz que a vez caiu.
            anotar_a_queda(e)
            raise
        return 0
    if argumentos == ["ajudante"]:
        try:
            codigo = OlhoNoCodigo()
            print(f"{ler_as_gravacoes(codigo=codigo)} gravação(ões) lida(s)")
        except Exception as e:
            anotar_a_queda(e, ajudante=True)
            raise
        if codigo.mudou() and gravacoes_esperando():
            # A fila pode levar horas para esvaziar, e a leitura seguinte já sai com o código que o deploy trouxe: o mesmo
            # processo recomeça com ele, na mesma unidade.
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DO_AJUDANTE, "recomeçou", CODIGO_NOVO, ok=None)
            sys.stdout.flush()
            os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "ajudante"])
        return 0
    print("uso: cursos_robo.py instalar | estado | aulas ... | noite | ajudante")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
