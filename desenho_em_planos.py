"""
As cenas em três dimensões feitas de planos, para as aberturas que se abrem de verdade (desenho_da_gaveta.py e desenho_da_geladeira.py):
cada peça é um desenho plano posto num lugar do mundo e visto por uma câmera que anda.

No mundo, a medida é o px da tela menor (720x1280), com a origem no meio da tela: o x para a direita, o y para cima e o z para a câmera.
A câmera é (onde ela está, para onde olha, para cima).
"""
import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
FOCO, MEIO_X, MEIO_Y = 1150.0, 360.0, 640.0             # a distância da câmera em que a medida do mundo é a da tela, e o meio dela
PERTO = 30.0                            # nada é desenhado a menos disto da câmera
DA_TELA = np.array([[1 / E, 0, 0], [0, 1 / E, 0], [0, 0, 1.0]])         # o px de um desenho do tamanho do vídeo, na medida do mundo


def na_camera(ponto, camera):
    """O ponto do mundo visto pela câmera: (para a direita, para baixo, para longe dela)."""
    onde, frente, cima = camera
    d = np.asarray(ponto, float) - onde
    return np.array([float(d @ np.cross(frente, cima)), -float(d @ cima), float(d @ frente)])


def _leva(camera, origem, para_u, para_v):
    """A matriz que leva o ponto (u, v) do plano, na medida do mundo, ao px do vídeo."""
    onde = np.asarray(camera[0], float)
    coluna = lambda v: na_camera(onde + np.asarray(v, float), camera)
    k = np.array([[FOCO * E, 0, MEIO_X * E], [0, FOCO * E, MEIO_Y * E], [0, 0, 1.0]])
    return k @ np.stack([coluna(para_u), coluna(para_v), na_camera(origem, camera)], 1)


def recorte(camera, cantos):
    """(a parte da tela que o polígono cobre, de 0 a 255, e a caixa dela: y0, y1, x0, x1), sem o que passa por trás da câmera; None fora."""
    pontos, dentro = [na_camera(c, camera) for c in cantos], []
    for a, b in zip(pontos, pontos[1:] + pontos[:1]):
        if a[2] >= PERTO:
            dentro.append(a)
        if (a[2] >= PERTO) != (b[2] >= PERTO):
            dentro.append(a + (b - a) * ((PERTO - a[2]) / (b[2] - a[2])))
    if len(dentro) < 3:
        return None
    na_tela = np.array([(MEIO_X + FOCO * p[0] / p[2], MEIO_Y + FOCO * p[1] / p[2]) for p in dentro]) * E
    mascara = np.zeros((ALTURA, LARGURA), np.uint8)
    cv2.fillPoly(mascara, [np.round(np.clip(na_tela, -60000, 60000) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    linhas = np.flatnonzero(mascara.any(1))
    if not len(linhas):
        return None
    y0, y1 = linhas[0], linhas[-1] + 1
    colunas = np.flatnonzero(mascara[y0:y1].any(0))
    x0, x1 = colunas[0], colunas[-1] + 1
    return mascara[y0:y1, x0:x1], y0, y1, x0, x1


def por(tela, camera, desenho, da_medida, origem, para_u, para_v, cantos, tapa=None, borda=cv2.BORDER_REPLICATE):
    """
    Põe o desenho na tela (float), no plano que passa por `origem` com os lados para_u e para_v, só dentro dos cantos. da_medida leva o px
    do desenho à medida do mundo; tapa: quanto cada px do desenho cobre, de 0 a 1.
    """
    achado = recorte(camera, cantos)
    if achado is None:
        return
    mascara, y0, y1, x0, x1 = achado
    muda = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1.0]]) @ _leva(camera, origem, para_u, para_v) @ da_medida
    cor = cv2.warpPerspective(desenho, muda, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=borda)
    quanto = mascara.astype(np.float32) * (1 / 255)
    if tapa is not None:
        quanto *= cv2.warpPerspective(tapa, muda, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    lugar = tela[y0:y1, x0:x1]
    lugar += (cor.astype(np.float32) - lugar) * quanto[..., None]
