"""
Onde aparece um rosto na tela do vídeo, em cada instante, medido no próprio servidor com os detectores que já vêm no OpenCV, sem a IA.
Só diz que ali há um rosto, nunca de quem é.

A IA que confere o lugar dos nossos textos às vezes não vê que eles ficam em cima da boca de quem aparece (um vestido longo, em
26/12/2026). Com a medida, o texto que cobriria um rosto não aparece (P220 1: DECISOES.md, Shopee Vídeo). Usado pelo edicao_video (os
textos do alto) e pelo estilos_da_edicao (a altura dos textos dos estilos).

Conta só o rosto em que os dois detectores de frente concordam, no mesmo lugar, na cor da pele e em mais de um quadro seguido: cada um
sozinho vê rosto em folha, dobra de pano e estampa. Programa à parte, com prioridade baixa, para o OpenCV ficar fora da memória dos robôs:

    python3 rostos.py VIDEO FILTRO      imprime, em JSON, [[segundo, x1, y1, x2, y2], ...] em px da tela de 720x1280 (o filtro)
"""
import json
import logging
import os
import subprocess
import sys
import threading
from collections import OrderedDict

import videos

logger = logging.getLogger("rostos")

TELA, VEZES = (720, 1280), 2            # o quadro é olhado na metade do tamanho
MENOR_ROSTO = 24                        # px do quadro olhado: menor que isso, um texto por cima nem se nota
# (detector do OpenCV, quantas janelas vizinhas confirmam cada rosto)
DETECTORES = (("haarcascade_frontalface_alt2.xml", 4), ("haarcascade_frontalface_default.xml", 5))
MESMO_LUGAR = 0.45                      # quanto as caixas dos dois têm em comum (interseção sobre união)
# A pele de qualquer tom fica nesta faixa do Cr e do Cb, e muda quase só no claro e no escuro; quanto do miolo da caixa tem de estar nela.
PELE_CR, PELE_CB, PARTE_DA_PELE = (132, 185), (75, 128), 0.35
# O rosto que só aparece num quadro sozinho é engano do detector: outro, perto dele, até este tempo depois ou antes, o confirma.
CONFIRMA_EM = 1.3
# O texto cobre o rosto quando passa por cima de mais que esta parte dele: a caixa do detector já traz um pouco da testa e do queixo.
PARTE_COBERTA = 0.06
POR_SEGUNDO = 2.0                       # quadros olhados a cada segundo do vídeo
ESPERA = 90
LIGADO = True                           # desligado nos testes, menos nos daqui
VIDEOS_LEMBRADOS = 8
_medidos, _trava = OrderedDict(), threading.Lock()


def _em_comum(a, b):
    """A área em comum de duas caixas (x1, y1, x2, y2)."""
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def _area(caixa):
    return (caixa[2] - caixa[0]) * (caixa[3] - caixa[1])


def _medir(video):
    try:
        feito = subprocess.run(["nice", "-n", "5", sys.executable, os.path.abspath(__file__), video, videos.tela_720p(video)],
                               capture_output=True, text=True, timeout=ESPERA)
        return [tuple(rosto) for rosto in json.loads(feito.stdout)]
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as e:
        logger.warning(f"⚠️ [Rostos] A medida não saiu: {type(e).__name__}")
        return []


def do_video(video):
    """
    [(segundo, x1, y1, x2, y2)] dos rostos do vídeo, em px da tela de 720x1280; [] sem nenhum ou sem a medida. O mesmo arquivo é medido
    uma vez só: quem pede enquanto ele é medido espera o fim.
    """
    marca = videos.marca_do_arquivo(video) if LIGADO else None
    if marca is None:
        return []
    with _trava:
        if marca not in _medidos:
            _medidos[marca] = _medir(video)
            while len(_medidos) > VIDEOS_LEMBRADOS:
                _medidos.popitem(last=False)
        return _medidos[marca]


def cobertos(rostos, lugares):
    """[cobre?] de cada lugar [(início, fim, (x1, y1, x2, y2))]: nesse tempo, ele fica em cima de algum dos rostos (do_video)?"""
    return [any(inicio - 0.3 <= segundo <= fim + 0.3 and _em_comum(caixa, rosto) > PARTE_COBERTA * _area(rosto)
                for segundo, *rosto in rostos) for inicio, fim, caixa in lugares]


def _confirmados(rostos):
    """Só os rostos que outro quadro perto, no tempo e no lugar, confirma (CONFIRMA_EM)."""
    def perto(a, b):
        lado = max(a[3] - a[1], b[3] - b[1])
        return 0 < abs(a[0] - b[0]) <= CONFIRMA_EM and max(abs(a[1] + a[3] - b[1] - b[3]), abs(a[2] + a[4] - b[2] - b[4])) / 2 < 0.8 * lado
    return [a for a in rostos if any(perto(a, b) for b in rostos)]


def alturas(rostos, duracao):
    """[(início, fim, topo, base)] de cada rosto medido, para os textos dos estilos (marcas["rostos"])."""
    meio = 1 / POR_SEGUNDO
    return [(max(0.0, round(segundo - meio, 2)), min(duracao, round(segundo + meio, 2)), y1, y2) for segundo, _x1, y1, _x2, y2 in rostos]


# --- O programa à parte ---

def _tem_pele(quadro, caixa):
    """O miolo da caixa está na cor da pele? quadro: em RGB."""
    import cv2
    x1, y1, x2, y2 = caixa
    folga = (x2 - x1) // 5
    miolo = cv2.cvtColor(quadro[y1 + folga:y2 - folga, x1 + folga:x2 - folga], cv2.COLOR_RGB2YCrCb).reshape(-1, 3)
    cr, cb = miolo[:, 1], miolo[:, 2]
    return ((cr >= PELE_CR[0]) & (cr <= PELE_CR[1]) & (cb >= PELE_CB[0]) & (cb <= PELE_CB[1])).mean() >= PARTE_DA_PELE


def _os_dois_viram(colorido, detectores):
    """[(x1, y1, x2, y2)], em px do quadro (RGB), dos rostos que os dois detectores viram no mesmo lugar, na cor da pele."""
    import cv2
    quadro = cv2.equalizeHist(cv2.cvtColor(colorido, cv2.COLOR_RGB2GRAY))
    vistos = [[(int(x), int(y), int(x + w), int(y + h)) for x, y, w, h in detector.detectMultiScale(
        quadro, scaleFactor=1.08, minNeighbors=vizinhas, minSize=(MENOR_ROSTO, MENOR_ROSTO))] for detector, vizinhas in detectores]
    primeiros, segundos = vistos
    return [a for a in primeiros if any(_em_comum(a, b) >= MESMO_LUGAR * (_area(a) + _area(b) - _em_comum(a, b)) for b in segundos)
            and _tem_pele(colorido, a)]


def _quadros(video, filtro):
    """(segundo, quadro em RGB) do vídeo, um de cada vez, como ele fica na tela, na metade do tamanho."""
    import numpy as np
    largura, altura = TELA[0] // VEZES, TELA[1] // VEZES
    tamanho = largura * altura * 3
    with subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-an", "-vf",
                           f"fps={POR_SEGUNDO}:round=near,{filtro},scale={largura}:{altura}:flags=area,format=rgb24",
                           "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as leitor:
        numero = 0
        while len(bruto := leitor.stdout.read(tamanho)) == tamanho:
            yield round((numero + 0.5) / POR_SEGUNDO, 2), np.frombuffer(bruto, np.uint8).reshape(altura, largura, 3)
            numero += 1


def main(argumentos):
    import cv2
    video, filtro = argumentos
    cv2.setNumThreads(2)
    detectores = [(cv2.CascadeClassifier(cv2.data.haarcascades + arquivo), vizinhas) for arquivo, vizinhas in DETECTORES]
    achados = [[segundo, *(valor * VEZES for valor in rosto)] for segundo, quadro in _quadros(video, filtro)
               for rosto in _os_dois_viram(quadro, detectores)]
    print(json.dumps(_confirmados(achados)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
