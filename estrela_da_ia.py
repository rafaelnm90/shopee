"""
A estrela de quatro pontas, meio transparente, que a ferramenta de IA do Google (o Gemini) desenha no canto de baixo do vídeo que ela faz,
achada no próprio servidor, sem a IA.

Com ela, o vídeo pede o Rótulo de IA (P8) e tem cada detalhe comparado com a foto do anúncio, como com a marca que a ferramenta grava
dentro do arquivo (videos.marca_de_ia): essa some quando o vídeo passa por um editor, e a estrela continua na imagem. A IA que olha o
vídeo não a viu num colar de 28/12/2026. Usado pelo assistente_shopee_video, também nos rascunhos do robô: DECISOES.md, Shopee Vídeo.

Como acha: em vários quadros, o canto sem o que muda devagar (o fundo borrado sai), comparado com o desenho da estrela em cada tamanho.
Ela está sempre no mesmo lugar e clareia o que há embaixo; o brilho e a estampa do produto andam com a câmera. Nos 59 vídeos de origem
medidos em 28/12/2026, a única nota alta (0,95) foi a de uma estrela de verdade, e a maior das outras, 0,71; desenhada por cima deles,
ela foi achada em 53, e nos outros o fundo claro ou parado a escondia. No ponto e no tamanho em que a ferramenta a desenha, uma
nota menor já basta (LUGAR_DELA, NOTA_NO_LUGAR).

Programa à parte, com prioridade baixa, para o OpenCV ficar fora da memória dos robôs:

    python3 estrela_da_ia.py VIDEO      imprime, em JSON, {"tem": ..., "nota": ..., "no_meio": ..., "lugar": [x, y, lado]} (0 a 1 da tela)
"""
import json
import logging
import os
import subprocess
import sys
import threading
from collections import OrderedDict

import videos

logger = logging.getLogger("estrela_da_ia")

QUADROS = 14                            # olhados, espalhados pelo vídeo inteiro
LADO = 360                              # px do lado menor do quadro olhado
CANTO_X, CANTO_Y = 0.62, 0.76           # daqui para a direita e para baixo; as duas vistas estavam em (0,93 0,96) e (0,83 0,91)
TAMANHOS = (13, 15, 17, 19, 21, 23, 25, 27, 30, 33, 36)     # px da estrela no quadro olhado: de 4% a 10% do lado menor
BORDA = 3                               # a volta dela no desenho comparado
FUNDO = 9                               # o borrado que leva o fundo embora
# O quanto a imagem bate com o desenho (1 é igual): na média dos quadros e na metade deles, para o que passa por ali não contar. Um
# losango parado no canto fica em 0,81 na média, e uma estrela de cinco pontas, em 0,73.
NOTA_MINIMA, NOTA_DE_CADA_UM = 0.84, 0.45
CLAREIA = 3                             # quanto ela fica mais clara do que a volta, de 0 a 255
# Onde a ferramenta costuma desenhá-la: o meio dela, de 0 a 1 da tela, e o tamanho, em px do quadro olhado. Ali, parada em todos os quadros,
# a nota menor já basta: em 01/01/2027, um ralador com a estrela à vista ficou em 0,80 no ponto exato, e em nenhum dos outros 28 vídeos
# medidos a melhor nota caiu ali. Nos outros lugares, um losango passaria com ela.
LUGAR_DELA, PERTO_DO_LUGAR, TAMANHOS_ALI, NOTA_NO_LUGAR = (0.932, 0.962), 0.012, (13, 15), 0.75
ESPERA = 60
LIGADO = True                           # desligado nos testes, menos nos daqui
VIDEOS_LEMBRADOS = 8
_medidos, _trava = OrderedDict(), threading.Lock()


def _medir(video):
    try:
        feito = subprocess.run(["nice", "-n", "5", sys.executable, os.path.abspath(__file__), video], capture_output=True, text=True,
                               timeout=ESPERA)
        return json.loads(feito.stdout)["tem"] is True
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
        logger.warning(f"⚠️ [Estrela da IA] A medida não saiu: {type(e).__name__}")
        return False


def no_video(video):
    """O vídeo tem a estrela? Sem o arquivo ou sem a medida, não. O mesmo arquivo é medido uma vez só."""
    marca = videos.marca_do_arquivo(video) if LIGADO else None
    if marca is None:
        return False
    with _trava:
        if marca not in _medidos:
            _medidos[marca] = _medir(video)
            while len(_medidos) > VIDEOS_LEMBRADOS:
                _medidos.popitem(last=False)
        return _medidos[marca]


# --- O programa à parte ---

def desenho(lado):
    """A estrela num quadrado (0 a 1): ele sem os quatro quartos de círculo dos cantos."""
    import cv2
    import numpy as np
    fino = lado * 8
    y, x = np.mgrid[0:fino, 0:fino] + 0.5
    fora = np.zeros((fino, fino), bool)
    for canto_x in (0, fino):
        for canto_y in (0, fino):
            fora |= (x - canto_x) ** 2 + (y - canto_y) ** 2 < (fino / 2) ** 2
    return cv2.resize((~fora).astype(np.float32), (lado, lado), interpolation=cv2.INTER_AREA)


def achar(quadros):
    """A estrela nos quadros em cinza (número, altura, largura): o dicionário que o programa imprime."""
    import cv2
    import numpy as np
    altura, largura = quadros.shape[1:]
    topo, esquerda = int(altura * CANTO_Y), int(largura * CANTO_X)
    cantos = [quadro[topo:, esquerda:].astype(np.float32) for quadro in quadros]
    cantos = [canto - cv2.GaussianBlur(canto, (0, 0), FUNDO) for canto in cantos]
    media = np.mean(cantos, axis=0)
    melhor = None
    for tamanho in TAMANHOS:
        molde = cv2.copyMakeBorder(desenho(tamanho), BORDA, BORDA, BORDA, BORDA, cv2.BORDER_CONSTANT, value=0)
        if molde.shape[0] > media.shape[0] or molde.shape[1] > media.shape[1]:
            continue
        _, nota, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(media, molde, cv2.TM_CCOEFF_NORMED))
        if melhor is None or nota > melhor[0]:
            melhor = (nota, x, y, molde)
    if melhor is None:
        return {"tem": False, "nota": 0.0, "no_meio": 0.0, "lugar": None}
    nota, x, y, molde = melhor
    lado = molde.shape[0]
    no_meio = float(np.median([cv2.matchTemplate(canto[y:y + lado, x:x + lado], molde, cv2.TM_CCOEFF_NORMED)[0, 0] for canto in cantos]))
    ali = media[y:y + lado, x:x + lado]
    clareia = float(ali[molde > 0.9].mean() - ali[molde < 0.02].mean())
    meio = (x + esquerda + lado / 2) / largura, (y + topo + lado / 2) / altura
    no_lugar = lado - 2 * BORDA in TAMANHOS_ALI and all(abs(ali - dela) <= PERTO_DO_LUGAR for ali, dela in zip(meio, LUGAR_DELA))
    minima = NOTA_NO_LUGAR if no_lugar else NOTA_MINIMA
    return {"tem": bool(nota >= minima and no_meio >= NOTA_DE_CADA_UM and clareia >= CLAREIA), "nota": round(float(nota), 3),
            "no_meio": round(no_meio, 3), "clareia": round(clareia, 1),
            "lugar": [round(meio[0], 3), round(meio[1], 3), round((lado - 2 * BORDA) / min(largura, altura), 3)]}


def _quadros(video):
    """Os quadros do vídeo em cinza, com LADO px no lado menor; None quando ele não abre."""
    import numpy as np
    medidas, duracao = videos.medidas_na_tela(video), videos.duracao(video)
    if not medidas or not all(medidas) or not duracao:
        return None
    vezes = LADO / min(medidas)
    largura, altura = (max(2, round(medida * vezes / 2) * 2) for medida in medidas)
    bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-an", "-vf",
                            f"fps={min(4.0, QUADROS / duracao):.4f},scale={largura}:{altura}:flags=area,format=gray", "-f", "rawvideo", "-"],
                           capture_output=True, stdin=subprocess.DEVNULL).stdout
    quantos = len(bruto) // (largura * altura)
    return np.frombuffer(bruto[:quantos * largura * altura], np.uint8).reshape(quantos, altura, largura) if quantos else None


def main(argumentos):
    import cv2
    cv2.setNumThreads(2)
    quadros = _quadros(argumentos[0])
    print(json.dumps({"tem": False} if quadros is None else achar(quadros)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
