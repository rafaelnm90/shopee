"""
A nitidez refeita do vídeo que já vem fraco da fonte (pouca resolução ou muito comprimido): o contorno do produto volta a ficar
definido, no próprio servidor, sem a IA do Google e sem custo.

O pedido veio do vídeo da piscina (Rafael, 27/12/2026, 21h15: "vc conseguiria melhorar a nitidez e resolução do vídeo?"). Só passa por
aqui o vídeo que pede (pede: as beiradas da imagem largas demais) e que tem tempo: o da gaveta dos amigos, o que é preparado antes da
hora e o do próximo rascunho do robô, que o servidor adianta numa unidade própria (adiantar). O pedido na hora vai como veio.
DECISOES.md, Shopee Vídeo.

Como é feito:
1. medir diz a largura das beiradas fortes da imagem, em px da tela do arquivo (1080 de largura): uns 2 num vídeo bom, 4 ou mais num
   fraco.
2. A rede pequena do Real-ESRGAN (a mesma do comercial da foto: midia/comercial, LICENCAS.md) refaz o contorno. Ela só acerta a
   beirada que chega fina: o quadro entra reduzido, tanto mais quanto mais borrado ele é, e sai quatro vezes maior.
3. O que ela refaz só vale onde, borrado de novo, ele volta a ser o quadro de antes. Na trama do tecido, na letra miúda e na água, ela
   alisaria ou inventaria um risco, e ali fica o quadro de antes, só um pouco mais firme.
4. Ela passa por um quadro a cada tantos, e o que ela acrescentou anda com a imagem até os do meio (o movimento medido pelo OpenCV):
   os quadros saem sem tremer, e o servidor leva minutos, não horas. Quanto mais o movimento explica os do meio, mais longe fica o
   quadro seguinte dela (PASSOS). Onde ele não explica, como na textura que gira rápido, fica a firmeza do próprio quadro, que custa
   pouco, e nos quadros dela também, para a imagem não pulsar. Só o quadro que nada explica, o de outra cena, passa por ela também.

O som é o mesmo. Programa à parte, com prioridade baixa, para o OpenCV e a rede ficarem fora da memória dos robôs:

    python3 nitidez_do_video.py medir VIDEO          imprime, em JSON, a largura das beiradas e se o vídeo pede a nitidez
    python3 nitidez_do_video.py VIDEO SAIDA.mp4      grava o vídeo mais nítido e imprime as contagens, em JSON
    python3 nitidez_do_video.py adiantar VIDEO NOME  o do próximo rascunho do robô, na unidade própria: fica pronto na PASTA
    python3 nitidez_do_video.py contar [QUANTOS]     a largura das beiradas dos próximos vídeos da fonte, só os números
    python3 nitidez_do_video.py amostras [QUANTAS]   os próximos fracos, com o antes e o depois lado a lado, nos casos do Claude
"""
import collections
import glob
import json
import logging
import os
import subprocess
import sys
import time

import registro_processos
import tira_do_alto
import videos

logger = logging.getLogger("nitidez")

LIGADO = True                           # desligado nos testes, menos nos daqui
REDE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "midia", "comercial", "nitidez.onnx")
PROCESSO = "edição do vídeo: nitidez refeita"
FEITA, NAO_PEDE, SEM_BEIRADAS = "refeita", "o vídeo já é nítido", "sem beiradas para medir"
NAO_SAIU, DEMORADA = "não saiu", "passaria do tempo"

LARGURA = videos.TELA_DO_ARQUIVO[0]     # px: as medidas daqui são nela, seja qual for o tamanho do vídeo
# --- A medida ---
QUADROS_MEDIDOS, FORTE, ALCANCE = 10, 60, 9     # quantos quadros, a diferença (0 a 255) de uma beirada forte e até onde ela vai (px)
POUCOS_PONTOS = 300                     # de beirada, num quadro: com menos, ele não conta
FRACA = 3.5                             # px: a beirada do vídeo bom tem uns 2, e a de um fraco, 4 ou mais
# --- A rede ---
BEIRADA_NA_REDE = 1.3                   # px que a beirada tem no quadro que entra nela
MENOR, MAIOR = 200, 420                 # px de largura do quadro que entra nela: menor, o desenho some; maior, demora demais
# Ela passa por um quadro a cada tantos, por quanto o movimento explicou os do bloco de antes, no pior deles (de 0 a 1): o vídeo sai
# com um quinto a um terço do tempo a menos, com o mesmo desenho e sem tremer (medido em 28/12/2026).
PASSOS = ((8, 0.93), (6, 0.75), (4, 0.0))
SEM_EXPLICACAO = 0.35                   # de 0 a 1: abaixo disso, em média, o quadro é de outra cena, e ela passa por ele
# 0 a 255: quanto o refeito, borrado de novo, pode fugir do de antes, e mais esta parte do contraste dali (na beirada forte, a menor
# diferença de lugar já pesa); e em volta de quantos px.
TOLERANCIA, DO_CONTRASTE, EM_VOLTA = 3.0, 0.05, 6.0
BORROES = (0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2)      # vezes o borrão da medida: o que mais aproxima o refeito do quadro de antes
DO_DE_ANTES = 0.08                      # a parte do quadro de antes que fica no refeito: a textura e o grão dele
FIRMEZA, RAIO_DA_FIRMEZA = 0.6, 1.6     # a do quadro de antes, onde o refeito não vale
LARGURA_DO_MOVIMENTO = 360              # px em que o movimento é medido
NUCLEOS = 3                             # o servidor tem 4, e um fica para os robôs
# O arquivo do meio: quase sem perda, porque a edição ainda o comprime de novo.
GRAVACAO = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p"]
CONTAS_CERTAS = "accurate_rnd+full_chroma_int+full_chroma_inp"      # sem isso, a ida e volta das cores escurece o vídeo um pouco
ESPERA_DA_MEDIDA, ESPERA = 60, 45 * 60
# --- O do próximo rascunho, adiantado ---
# A rodada do robô segura o celular e acaba em 30 min: os minutos da nitidez não cabem nela. O vídeo do próximo horário é separado 1 h
# antes (robo_shopee_video.separar_para_o_claude), e nessa hora a nitidez dele sai fora da rodada.
PASTA = os.path.expanduser("~/shopee_video/nitidez")
UNIDADE, NO_LOG, ENSAIO = "robo-nitidez", "robo_nitidez", "ensaio"
ATRASADA, USADA = "não ficou pronta a tempo", "no rascunho do robô"


def _programa(argumentos, espera):
    """O que o programa à parte imprimiu (JSON); {} quando ele não respondeu."""
    try:
        feito = subprocess.run(["nice", "-n", "15", sys.executable, os.path.abspath(__file__), *argumentos], capture_output=True,
                               text=True, timeout=espera)
        return json.loads(feito.stdout) if feito.returncode == 0 else {}
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        logger.warning(f"⚠️ [Nitidez] O programa não respondeu: {type(e).__name__}")
        return {}


def pede(beirada):
    """A largura das beiradas (medir) é a de um vídeo fraco?"""
    return bool(beirada) and beirada >= FRACA


def beirada_do(video):
    """A largura das beiradas do vídeo, em px da tela de 1080 (medir), medida uma vez por arquivo; 0 sem a medida."""
    return videos.medida_uma_vez(videos.BEIRADA, video, lambda: float(_programa(["medir", video], ESPERA_DA_MEDIDA).get("beirada") or 0))


def _na_tela(beirada, video):
    return beirada / (1 - tira_do_alto.corte_do_alto(video)) if beirada else 0.0


def beirada_na_tela(video):
    """A largura das beiradas como elas vão ao ar: a imagem que vai ser aproximada (tira_do_alto) fica mais fraca de perto."""
    return _na_tela(beirada_do(video), video)


def para_postar(video, destino, ate=ESPERA):
    """
    O vídeo mais nítido em destino, quando ele pede e fica pronto em até `ate` segundos: devolve o caminho dele, ou "" quando o vídeo
    segue como veio. Anota no registro como foi (só números).
    """
    if not LIGADO or not os.path.exists(REDE):
        return ""
    beirada, feito, inicio = beirada_do(video), {}, time.monotonic()
    if not pede(_na_tela(beirada, video)):
        registro_processos.registrar("shopee_video", PROCESSO, NAO_PEDE if beirada else SEM_BEIRADAS,
                                     f"beirada de {beirada:.1f} px" if beirada else "", ok=None)
        return ""
    feito = _programa([video, destino, "--beirada", f"{beirada:.2f}", "--ate", str(round(ate))], ate + 60)
    if not feito.get("quadros") or not os.path.exists(destino):
        registro_processos.registrar("shopee_video", PROCESSO, NAO_SAIU, str(feito.get("motivo") or ""), ok=False)
        return ""
    videos.mesmo_som(video, destino)
    registro_processos.registrar("shopee_video", PROCESSO, FEITA,
                                 f"beirada de {beirada:.1f} px; {feito['quadros']} quadros, {feito['pela_rede']} pela rede, em "
                                 f"{round((time.monotonic() - inicio) / 60)} min", ok=True)
    return destino


def _pronto(nome):
    return os.path.join(PASTA, f"{nome}.mp4")


def _pedida(nome):
    return os.path.join(PASTA, f"{nome}.pedida")


def _rodar(argumentos):
    try:
        return subprocess.run(argumentos, capture_output=True, timeout=60).returncode
    except (OSError, subprocess.SubprocessError):
        return 1


def largar(rodar=None):
    """O rascunho saiu, ou o vídeo não serve mais: a unidade que ainda roda para, e a PASTA fica vazia (há um separado de cada vez)."""
    if glob.glob(_pedida("*")):
        (rodar or _rodar)(["sudo", "-n", "systemctl", "stop", UNIDADE])
    for caminho in glob.glob(os.path.join(PASTA, "*")):
        try:
            os.remove(caminho)
        except OSError:
            pass


def adiantar(video, nome, rodar=None):
    """
    Liga, numa unidade própria do systemd e com prioridade baixa, a nitidez do vídeo fraco do próximo rascunho; nome é o do separado
    (adiantado o devolve pronto). O que sobrou do rascunho anterior sai. Devolve True quando a unidade ligou; o vídeo nítido não a liga.
    """
    if not LIGADO or not os.path.exists(REDE):
        return False
    rodar = rodar or _rodar
    largar(rodar)
    if not pede(beirada_na_tela(video)):
        return False
    pasta = os.path.dirname(os.path.abspath(__file__))
    ligou = rodar(["sudo", "-n", "systemd-run", f"--unit={UNIDADE}", "--collect", "--quiet", f"--uid={os.getuid()}",
                   f"--working-directory={pasta}", f"--property=RuntimeMaxSec={ESPERA + 5 * 60}", "--property=Nice=10",
                   f"--property=SyslogIdentifier={NO_LOG}", "--setenv=PYTHONUNBUFFERED=1", sys.executable,
                   os.path.abspath(__file__), "adiantar", video, nome]) == 0
    if not ligou:
        registro_processos.registrar("shopee_video", PROCESSO, NAO_SAIU, "a unidade não ligou", ok=False)
        return False
    os.makedirs(PASTA, exist_ok=True)
    with open(_pedida(nome), "w", encoding="utf-8"):
        pass
    return True


def adiantado(video, nome):
    """O vídeo mais nítido que o adiantar deixou pronto para o rascunho (o caminho), ou "" sem ele; o som é o mesmo do original."""
    pronto = _pronto(nome)
    if nome and os.path.exists(pronto):
        videos.mesmo_som(video, pronto)
        registro_processos.registrar("shopee_video", PROCESSO, USADA, ok=True)
        return pronto
    if nome and os.path.exists(_pedida(nome)):
        registro_processos.registrar("shopee_video", PROCESSO, ATRASADA, ok=None)
    return ""


def _adiantar_aqui(video, nome):
    """O trabalho da unidade: só o vídeo inteiro ganha o nome que o rascunho procura."""
    os.makedirs(PASTA, exist_ok=True)
    meio = os.path.join(PASTA, f"{nome}.meio.mp4")
    if para_postar(video, meio):
        os.replace(meio, _pronto(nome))
        return 0
    if os.path.exists(meio):
        os.remove(meio)
    return 1


# --- O programa à parte ---

def _quadros(video, largura, altura, filtro, faixa):
    """Os quadros do vídeo (BGR), um de cada vez, nos valores que vieram: a volta ao arquivo usa a mesma tabela (_gravador)."""
    import numpy as np
    tamanho = largura * altura * 3
    with subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-an", "-vf",
                           f"{filtro}scale={largura}:{altura}:flags=lanczos+{CONTAS_CERTAS}:in_color_matrix=bt709:in_range={faixa}:"
                           "out_range=pc,"
                           "format=bgr24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as leitor:
        while len(bruto := leitor.stdout.read(tamanho)) == tamanho:
            yield np.frombuffer(bruto, np.uint8).reshape(altura, largura, 3)


def _faixa(video):
    """"pc" no vídeo que usa a faixa inteira das cores (0 a 255), como o de alguns celulares; "tv" nos outros."""
    return "pc" if "pc" in videos.etiqueta_do_video(video) else "tv"


def _gravador(video, destino, largura, altura):
    faixa = _faixa(video)
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{largura}x{altura}",
                             "-r", str(videos.QUADROS_POR_SEGUNDO), "-i", "-", "-i", video, "-map", "0:v:0", "-map", "1:a:0?",
                             "-vf", f"scale=flags={CONTAS_CERTAS}:in_range=pc:out_color_matrix=bt709:out_range={faixa},format=yuv420p,"
                             "setsar=1", *GRAVACAO,
                             *videos.etiqueta_do_video(video), "-c:a", "copy", "-movflags", "+faststart", destino], stdin=subprocess.PIPE)


def _larguras(quadro):
    """A largura (px) de cada beirada forte do quadro (tons de cinza): a diferença dela dividida pela maior inclinação."""
    import cv2
    import numpy as np
    larguras = []
    for imagem in (quadro, quadro.T):
        inclina = np.abs(imagem[:, 1:] - imagem[:, :-1])
        vizinhos = np.ones((1, 2 * ALCANCE + 1), np.uint8)
        diferenca = (cv2.dilate(imagem, vizinhos) - cv2.erode(imagem, vizinhos))[:, :-1]
        fortes = (diferenca > FORTE) & (inclina >= cv2.dilate(inclina, vizinhos) - 1e-6)
        larguras.append(diferenca[fortes] / np.maximum(inclina[fortes], 0.5))
    return np.concatenate(larguras)


def medir(video):
    """
    A largura das beiradas fortes do vídeo, em px da tela de 1080: a de um quarto delas é menor que isso (o meio dos quadros medidos);
    0 sem beirada para medir. As de cima e as de baixo da tela ficam de fora: ali vão os textos e as marcas de quem fez o vídeo.
    """
    import cv2
    import numpy as np
    duracao, (largura, altura) = videos.duracao(video), videos.medidas_na_tela(video) or (0, 0)
    if duracao <= 0 or not largura or not altura:
        return 0.0
    alta, medidas = round(altura * LARGURA / largura / 2) * 2, []
    for quadro in _quadros(video, LARGURA, alta, f"fps={QUADROS_MEDIDOS / duracao:.5f},", "tv"):
        cinza = cv2.cvtColor(quadro, cv2.COLOR_BGR2GRAY).astype(np.float32)
        larguras = _larguras(cinza[round(alta * 0.15):round(alta * 0.88), 60:-60])
        if larguras.size >= POUCOS_PONTOS:
            medidas.append(float(np.percentile(larguras, 25)))
    return float(np.median(medidas)) if medidas else 0.0


class Nitidez:
    """O quadro refeito pela rede (detalhe) e o que ela acrescentou levado a outro quadro pelo movimento (levado)."""

    def __init__(self, largura, altura, beirada):
        import cv2
        import numpy as np
        import onnxruntime
        self.cv2, self.np = cv2, np
        self.tela = (largura, altura)
        entra = min(max(LARGURA * BEIRADA_NA_REDE / beirada, MENOR), MAIOR)
        self.entra = (round(entra), round(entra * altura / largura))
        # A beirada é a de um degrau borrado: a largura dela, medida assim, é 2,5 vezes o borrão (o sigma da curva).
        self.borrao = beirada / 2.507 * largura / LARGURA
        self.do_movimento = (LARGURA_DO_MOVIMENTO, round(LARGURA_DO_MOVIMENTO * altura / largura))
        jeito = onnxruntime.SessionOptions()
        jeito.intra_op_num_threads = NUCLEOS
        self.rede = onnxruntime.InferenceSession(REDE, jeito, providers=["CPUExecutionProvider"])
        self.movimento = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        self.x, self.y = np.meshgrid(np.arange(largura, dtype=np.float32), np.arange(altura, dtype=np.float32))
        self.px, self.py = np.meshgrid(np.arange(self.do_movimento[0], dtype=np.float32),
                                       np.arange(self.do_movimento[1], dtype=np.float32))
        self.passadas = 0
        self.explicou = None            # o pior quadro do bloco, de 0 a 1 (None: nenhum quadro do meio ainda)
        self.mapa = None                # quanto o movimento explicou cada ponto do último quadro do meio, de 0 a 1

    def _borrado(self, imagem, quanto):
        return self.cv2.GaussianBlur(imagem, (0, 0), quanto)

    def grande(self, quadro):
        """O quadro no tamanho da saída, só ampliado."""
        return self.cv2.resize(quadro, self.tela, interpolation=self.cv2.INTER_LANCZOS4).astype(self.np.float32)

    def pequeno(self, quadro):
        """O quadro em que o movimento é medido, em tons de cinza."""
        return self.cv2.cvtColor(self.cv2.resize(quadro, self.do_movimento, interpolation=self.cv2.INTER_AREA), self.cv2.COLOR_BGR2GRAY)

    def _o_borrao(self, antes, feito):
        """O borrão (px) que mais aproxima o refeito do quadro de antes, perto das beiradas: o da medida é o das mais finas."""
        cv2, np = self.cv2, self.np
        metade = (self.tela[0] // 2, self.tela[1] // 2)
        antes, feito = (cv2.resize(cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY), metade, interpolation=cv2.INTER_AREA)
                        for imagem in (antes, feito))
        vizinhos = np.ones((9, 9), np.uint8)
        beiradas = cv2.dilate(antes, vizinhos) - cv2.erode(antes, vizinhos) > FORTE / 2
        if not beiradas.any():
            return self.borrao
        return min((float(np.abs(antes - self._borrado(feito, self.borrao * vezes / 2))[beiradas].mean()), self.borrao * vezes)
                   for vezes in BORROES)[1]

    def firmeza(self, antes):
        """O que a firmeza acrescenta ao quadro (grande): barata, vai onde a rede não vale e onde o movimento não o explica."""
        firme = self.np.clip(antes + FIRMEZA * (antes - self._borrado(antes, RAIO_DA_FIRMEZA)), 0, 255)
        return ((firme - antes) * (1 - DO_DE_ANTES)).astype(self.np.float32)

    def detalhe(self, quadro, antes):
        """O que a rede acrescenta ao quadro (antes é ele ampliado: grande), só onde ela não alisa nem inventa."""
        cv2, np = self.cv2, self.np
        entrada = cv2.resize(quadro, self.entra, interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32) / 255
        saida = self.rede.run(None, {self.rede.get_inputs()[0].name: np.ascontiguousarray(entrada.transpose(2, 0, 1)[None])})[0][0]
        self.passadas += 1
        saida = np.ascontiguousarray(np.clip(saida, 0, 1).transpose(1, 2, 0)[:, :, ::-1] * 255).astype(np.float32)
        feito = cv2.resize(saida, self.tela, interpolation=cv2.INTER_AREA if saida.shape[1] >= self.tela[0] else cv2.INTER_CUBIC)
        # A cor é a do quadro de antes: a rede às vezes a muda um pouco, e o produto tem de sair igual ao do anúncio.
        cor = cv2.GaussianBlur(cv2.resize(antes - feito, self.do_movimento, interpolation=cv2.INTER_AREA), (0, 0), 8)
        feito = feito + cv2.resize(cor, self.tela, interpolation=cv2.INTER_LINEAR)
        foge = np.abs(self._borrado(antes, 0.8) - self._borrado(feito, self._o_borrao(antes, feito))).mean(2)
        cinza, vizinhos = self._borrado(cv2.cvtColor(antes, cv2.COLOR_BGR2GRAY), 1.0), np.ones((15, 15), np.uint8)
        contraste = self._borrado(cv2.dilate(cinza, vizinhos) - cv2.erode(cinza, vizinhos), EM_VOLTA)
        vale = np.exp(-(self._borrado(foge, EM_VOLTA) / (TOLERANCIA + DO_CONTRASTE * contraste)) ** 2)[..., None]
        return ((feito - antes) * vale * (1 - DO_DE_ANTES) + self.firmeza(antes) * (1 - vale)).astype(np.float32)

    def levado(self, detalhe, do_quadro, ao_quadro):
        """(o detalhe de um quadro na posição de outro, quanto o movimento explica cada ponto, de 0 a 1), pelos dois em pequeno."""
        cv2, np = self.cv2, self.np
        anda = self._borrado(self.movimento.calc(ao_quadro, do_quadro, None), 1.2)
        volta = cv2.remap(do_quadro, self.px + anda[..., 0], self.py + anda[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        foge = self._borrado(np.abs(volta.astype(np.float32) - ao_quadro.astype(np.float32)), 2.0)
        explica = cv2.resize(np.exp(-(foge / 9.0) ** 2), self.tela, interpolation=cv2.INTER_LINEAR)
        self.explicou = min(float(explica.mean()), 1.0 if self.explicou is None else self.explicou)
        anda = cv2.resize(anda, self.tela, interpolation=cv2.INTER_LINEAR)
        em_x = self.x + anda[..., 0] * (self.tela[0] / self.do_movimento[0])
        em_y = self.y + anda[..., 1] * (self.tela[1] / self.do_movimento[1])
        return cv2.remap(detalhe, em_x, em_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), explica

    def do_meio(self, quadro, antes, chaves):
        """O detalhe de um quadro entre duas chaves [(detalhe, pequeno, a que distância)]; None quando ele é de outra cena."""
        np, pequeno, self.mapa = self.np, self.pequeno(quadro), None
        vindos = [(*self.levado(detalhe, da_chave, pequeno), longe) for detalhe, da_chave, longe in chaves]
        explica = np.maximum.reduce([parte for _detalhe, parte, _longe in vindos])
        if float(explica.mean()) < SEM_EXPLICACAO:
            return None
        pesos = [parte / longe for _detalhe, parte, longe in vindos]
        soma = np.add.reduce(pesos) + 1e-6
        juntos = np.add.reduce([detalhe * (peso / soma)[..., None] for (detalhe, _parte, _longe), peso in zip(vindos, pesos)])
        self.mapa = explica[..., None]
        return juntos * self.mapa + self.firmeza(antes) * (1 - self.mapa)

    def da_chave(self, antes, detalhe):
        """O detalhe de um quadro que passou pela rede, com a firmeza onde o movimento não explicou o de logo antes: sem pulsar."""
        mapa, self.mapa = self.mapa, None
        return detalhe if mapa is None else detalhe * mapa + self.firmeza(antes) * (1 - mapa)


def passo_seguinte(explicou):
    """A quantos quadros a rede passa de novo, por quanto o movimento explicou o pior quadro do bloco de antes (None: não houve um)."""
    return next(tantos for tantos, minimo in PASSOS if (explicou or 0.0) >= minimo)


def refazer(video, destino, beirada, ate=ESPERA):
    """Grava em destino o vídeo mais nítido (o programa à parte). Devolve {"quadros", "pela_rede"} ou {"motivo"}."""
    import cv2
    import numpy as np
    largura, altura = videos.medidas_na_tela(video) or (0, 0)
    if not largura or not altura:
        return {"motivo": "sem as medidas do vídeo"}
    cv2.setNumThreads(NUCLEOS)
    alta = round(altura * LARGURA / largura / 2) * 2
    nitidez, inicio = Nitidez(LARGURA, alta, beirada), time.monotonic()
    esperados = max(1, round(videos.duracao(video) * videos.QUADROS_POR_SEGUNDO))
    gravador, escritos = _gravador(video, destino, LARGURA, alta), 0
    # (quadros, segundos) dos últimos blocos, para saber no começo se passaria do tempo: o passo muda no caminho.
    ritmo = collections.deque(maxlen=3)

    def escrever(antes, detalhe):
        nonlocal escritos
        gravador.stdin.write(np.clip(antes + detalhe, 0, 255).round().astype(np.uint8).tobytes())
        escritos += 1

    def fechar(bloco, chave):
        """Os quadros até o último do bloco, que vira a chave seguinte: devolve (detalhe, pequeno) dele."""
        *do_meio, ultimo = bloco
        nitidez.explicou, comecou = None, time.monotonic()
        antes = nitidez.grande(ultimo)
        detalhe, pequeno = nitidez.detalhe(ultimo, antes), nitidez.pequeno(ultimo)
        for n, quadro in enumerate(do_meio, 1):
            ampliado = nitidez.grande(quadro)
            novo = nitidez.do_meio(quadro, ampliado, [(*chave, n), (detalhe, pequeno, len(bloco) - n)]) if chave else None
            escrever(ampliado, nitidez.detalhe(quadro, ampliado) if novo is None else novo)
        escrever(antes, nitidez.da_chave(antes, detalhe))
        ritmo.append((len(bloco), time.monotonic() - comecou))
        return detalhe, pequeno

    try:
        chave, bloco, passo = None, [], 1
        for quadro in _quadros(video, min(largura, LARGURA), round(altura * min(largura, LARGURA) / largura / 2) * 2,
                               f"fps={videos.QUADROS_POR_SEGUNDO},", _faixa(video)):
            bloco.append(quadro)
            if len(bloco) == passo:
                chave, bloco = fechar(bloco, chave), []
                passo = passo_seguinte(nitidez.explicou)
                por_quadro = sum(segundos for _quantos, segundos in ritmo) / sum(quantos for quantos, _segundos in ritmo)
                if len(ritmo) == ritmo.maxlen and time.monotonic() - inicio + (esperados - escritos) * por_quadro > ate:
                    return {"motivo": DEMORADA}
        if bloco:
            fechar(bloco, chave)
    finally:
        gravador.stdin.close()
        saiu = gravador.wait()
    if saiu != 0 or not escritos:
        return {"motivo": "o ffmpeg não gravou"}
    return {"quadros": escritos, "pela_rede": nitidez.passadas, "segundos": round(time.monotonic() - inicio)}


# --- As amostras, para o Claude ver antes de um vídeo ir a alguém ---

def _da_fonte(quantos):
    """[(arquivo, largura das beiradas)] dos próximos vídeos da fonte."""
    import encurta_video
    arquivos = [arquivo for arquivo, _link in encurta_video._candidatos() if arquivo and arquivo.lower().endswith(".mp4")]
    return [(arquivo, beirada_do(arquivo)) for arquivo in [a for a in arquivos if os.path.exists(a)][:quantos]]


def contar(quantos=40):
    """No log, só os números: a largura das beiradas dos próximos vídeos da fonte e quantos pedem a nitidez."""
    larguras = sorted(beirada for _arquivo, beirada in _da_fonte(quantos))
    print(f"Vídeos medidos: {len(larguras)}; pedem a nitidez ({FRACA} px ou mais): {sum(map(pede, larguras))}; larguras: "
          + ", ".join(f"{beirada:.1f}" for beirada in larguras))
    return 0


def _lado_a_lado(antes, depois, destino):
    """
    Três instantes dos dois vídeos, com o miolo da tela no tamanho de verdade: em cima o de antes, embaixo o refeito. Pelo tempo, nunca pela
    conta dos quadros: a imagem do original pode começar um pouco depois do som, e o refeito já vem com esse pedaço.
    """
    duracao, linhas = videos.duracao(antes), []
    for video in (antes, depois):
        pedacos = [f"[0:v]fps={videos.QUADROS_POR_SEGUNDO},{videos.FILTRO_DA_EDICAO},crop=640:900:220:560,"
                   f"select='gte(t,{duracao * parte:.3f})',setpts=N/TB[p{n}]"
                   for n, parte in enumerate((0.2, 0.5, 0.8))]
        linhas.append(destino + f".{len(linhas)}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-filter_complex",
                        "[0:v]split=3[a][b][c];" + ";".join(p.replace("[0:v]", f"[{'abc'[n]}]", 1) for n, p in enumerate(pedacos))
                        + ";[p0][p1][p2]hstack=inputs=3[v]", "-map", "[v]", "-frames:v", "1", linhas[-1]],
                       capture_output=True, timeout=300)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", linhas[0], "-i", linhas[1], "-filter_complex", "vstack=inputs=2",
                    "-q:v", "3", destino], capture_output=True, timeout=120)
    for linha in linhas:
        if os.path.exists(linha):
            os.remove(linha)


def fazer_as_amostras(quantas=2):
    """No servidor: `quantas` dos próximos vídeos fracos da fonte refeitos, com o antes e o depois nos casos. No log, só números."""
    import casos_robo
    pasta = casos_robo.guardar(None, "nitidez", "amostra", "o vídeo fraco com a nitidez refeita, para o Claude ver")
    if not pasta:
        print("O caso não abriu")
        return 1
    feitas = 0
    for arquivo, beirada in _da_fonte(60):
        if feitas >= quantas:
            break
        if not pede(beirada):
            continue
        destino = os.path.join(pasta, f"{feitas + 1}.mp4")
        feito = _programa([arquivo, destino, "--beirada", f"{beirada:.2f}"], ESPERA + 60)
        if not feito.get("quadros"):
            print(f"Amostra não saiu: {feito.get('motivo') or 'sem o porquê'}")
            continue
        feitas += 1
        _lado_a_lado(arquivo, destino, os.path.join(pasta, f"{feitas}_antes_e_depois.jpg"))
        depois = beirada_do(destino)
        # O vídeo inteiro pesaria no pacote dos casos: vai a cópia leve.
        videos.copia_leve(destino, destino[:-4] + "_leve.mp4")
        os.remove(destino)
        print(f"Amostra {feitas}: beirada de {beirada:.1f} px para {depois:.1f} px; {feito['quadros']} quadros, {feito['pela_rede']} pela "
              f"rede, em {feito['segundos']} s ({feito['segundos'] / feito['quadros']:.2f} s por quadro)")
    print(f"Amostras nos casos: {feitas} de {quantas}")
    return 0 if feitas else 1


def ensaiar(quantos=60, espera=40 * 60, passo=20):
    """
    No servidor: o caminho do próximo rascunho inteiro, com um vídeo fraco da fonte: a unidade liga, o vídeo fica pronto com o nome que o
    rascunho procura e a pasta fica limpa. Nada vai a ninguém, e o log só tem números.
    """
    if os.path.isdir(PASTA) and os.listdir(PASTA):
        print("O próximo rascunho já está usando a nitidez: o ensaio fica para depois")
        return 1
    video = next((arquivo for arquivo, beirada in _da_fonte(quantos) if pede(beirada)), None)
    if not video:
        print("Nenhum vídeo fraco nos próximos da fonte")
        return 1
    comeco = time.monotonic()
    ligou = adiantar(video, ENSAIO)
    while ligou and time.monotonic() - comeco < espera and not os.path.exists(_pronto(ENSAIO)):
        time.sleep(passo)
    pronto = _pronto(ENSAIO) if os.path.exists(_pronto(ENSAIO)) else ""
    if pronto:
        print(f"Vídeo de {videos.duracao(video):.0f} s pronto em {(time.monotonic() - comeco) / 60:.0f} min: beirada de "
              f"{beirada_na_tela(video):.1f} px para {beirada_do(pronto):.1f} px")
    else:
        print("A unidade não ligou" if not ligou else "Não ficou pronto a tempo")
    largar()
    print(f"Pasta limpa: {'sim' if not os.listdir(PASTA) else 'não'}")
    return 0 if pronto else 1


def main(argumentos):
    numero = int(argumentos[1]) if len(argumentos) > 1 and argumentos[1].isdigit() else 0
    if argumentos[:1] == ["contar"]:
        return contar(numero or 40)
    if argumentos[:1] == ["amostras"]:
        return fazer_as_amostras(numero or 2)
    if argumentos[:1] == ["ensaio"]:
        return ensaiar(numero or 60)
    if argumentos[:1] == ["adiantar"]:
        return _adiantar_aqui(argumentos[1], argumentos[2])
    if argumentos[:1] == ["medir"]:
        beirada = medir(argumentos[1])
        print(json.dumps({"beirada": round(beirada, 2), "pede": pede(beirada)}))
        return 0
    opcoes = dict(zip(argumentos[2::2], argumentos[3::2]))
    beirada = float(opcoes.get("--beirada") or 0) or medir(argumentos[0])
    if not beirada:
        print(json.dumps({"motivo": SEM_BEIRADAS}))
        return 0
    print(json.dumps(refazer(argumentos[0], argumentos[1], beirada, float(opcoes.get("--ate") or ESPERA)), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
