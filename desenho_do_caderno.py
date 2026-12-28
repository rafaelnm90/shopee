"""
O caderno da cena da frase do começo (desenho_da_cena.CADERNO), para o que é de escola: a capa dura de um caderno de espiral, na cor do
produto, com desenhos de escola em relevo e a frase nela. A capa vira na espiral, e a folha de baixo é o vídeo; enquanto ela vira, a
câmera anda para o lado, e a espiral e a mesa saem da tela.

A capa gira de verdade: um plano preso na espiral, visto de cima, com a frase impressa nele. A capa, o avesso dela, a espiral e a mesa
ficam prontos uma vez; a cada quadro, só mudam o lugar deles e a luz. Nasceu no vídeo que o Claude fez para um kit de volta às aulas
(28/12/2026): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.05                        # s, como em desenho_da_cena
# As medidas daqui para baixo são as da tela menor, 720x1280.
ESPIRAL, MARGEM = 74.0, 32.0            # onde ela prende a capa, com o caderno fechado, e dela até onde o vídeo começa na folha
DESVIO = 26                             # o meio da capa à vista fica à direita do meio da tela, por causa da espiral
ANEL, ENTRE_OS_ANEIS, FURO = (22.0, 9.6), 34.0, 21.0        # a metade de cada anel, a distância entre eles e a do furo até a espiral
OLHO, ALTO_DO_OLHO = 1900.0, 540.0      # do olho até a mesa, e a altura da tela em que ele está
VIRA, ANDA = (-0.05, 0.88), (0.26, 1.0)         # em que parte da revelação a capa vira e a câmera anda
AZUL, FUNDO_DA_COR = (27, 49, 92), 98.0         # a capa do produto sem cor, e quanto a cor dele escurece para o ouro aparecer
MADEIRA, PAPEL, QUADRICULADO = (176, 134, 96), (243, 238, 228), (150, 178, 208)


def _roda(x, y, rx, ry=None, de=0, ate=360):
    """Os pontos de uma volta (graus) de raio rx, ry."""
    return [(x + rx * math.cos(math.radians(a)), y + (ry or rx) * math.sin(math.radians(a))) for a in range(de, ate + 1, 6)]


def _maca():
    """O contorno de uma maçã, com a cova em cima."""
    pontos = []
    for a in np.linspace(0, 2 * math.pi, 60):
        cova = 14 * math.exp(-(a / 0.5) ** 2) + 14 * math.exp(-((a - 2 * math.pi) / 0.5) ** 2)
        pontos.append((100 + (62 + 5 * math.cos(2 * a)) * math.sin(a) * (1 - 0.10 * math.cos(a)), 116 - 58 * math.cos(a) + cova))
    return pontos


# Os desenhos em relevo da capa: as linhas de cada um, numa folha de 200x200.
DESENHOS = {
    "lapis": [[(30, 150), (130, 50), (152, 72), (52, 172), (24, 178), (30, 150), (52, 172)], [(114, 66), (136, 88)],
              [(130, 50), (142, 40), (162, 60), (152, 72)]],
    "regua": [[(18, 80), (182, 80), (182, 126), (18, 126), (18, 80)]]
    + [[(18 + 15 * k, 80), (18 + 15 * k, 94 + 10 * (k % 2 == 0))] for k in range(1, 11)],
    "estrela": [[(100 + raio * math.sin(k * math.pi / 5), 104 - raio * math.cos(k * math.pi / 5))
                 for k, raio in enumerate([76, 32] * 5 + [76])]],
    "aviao": [[(18, 92), (184, 30), (120, 172), (84, 118), (18, 92)], [(184, 30), (84, 118), (86, 164), (106, 146)]],
    "livro": [[(100, 62), (76, 46), (22, 46), (22, 150), (76, 150), (100, 164), (124, 150), (178, 150), (178, 46), (124, 46), (100, 62),
               (100, 164)]] + [[(a, y), (a + 40, y + 3 - 6 * (a > 100))] for y in (76, 98, 120) for a in (40, 120)],
    "maca": [_maca(), [(100, 70), (106, 34)], [(106, 48), (128, 28), (150, 34), (134, 52), (106, 48)]],
    "lampada": [_roda(100, 82, 56, de=130, ate=410), [(64, 125), (76, 146), (124, 146), (136, 125)], [(78, 160), (122, 160)],
                [(86, 174), (114, 174)], [(80, 88), (92, 104), (100, 84), (108, 104), (120, 88)]],
    "esquadro": [[(28, 28), (28, 170), (170, 170), (28, 28)], [(56, 96), (56, 142), (102, 142), (56, 96)]],
    "globo": [_roda(100, 84, 60), _roda(100, 84, 26, 60), [(40, 84), (160, 84)], [(50, 56), (150, 56)], [(50, 112), (150, 112)],
              [(100, 144), (100, 168)], [(66, 176), (134, 176)]],
    "mochila": [[(44, 176), (44, 84), (62, 50), (138, 50), (156, 84), (156, 176), (44, 176)], [(78, 50), (80, 28), (120, 28), (122, 50)],
                [(62, 120), (138, 120), (138, 160), (62, 160), (62, 120)], [(62, 86), (138, 86)]],
    "tesoura": [_roda(54, 152, 24), _roda(128, 158, 24), [(68, 132), (140, 26)], [(114, 138), (62, 26)]],
}
# Onde fica cada um: (o desenho, o meio dele, o tamanho, o giro). O meio da capa, de 340 a 690, é da frase.
LUGARES = (("lapis", 176, 86, 0.74, 0), ("estrela", 318, 58, 0.46, 12), ("livro", 474, 112, 0.74, -8), ("aviao", 650, 70, 0.74, 4),
           ("maca", 178, 262, 0.68, -10), ("regua", 354, 236, 0.74, 14), ("lampada", 544, 264, 0.70, 10), ("globo", 690, 236, 0.66, 0),
           ("mochila", 196, 772, 0.72, -6), ("estrela", 356, 760, 0.38, -14), ("tesoura", 506, 790, 0.68, 18),
           ("lapis", 668, 764, 0.72, 20), ("esquadro", 232, 972, 0.70, -12), ("aviao", 420, 988, 0.68, -20), ("maca", 590, 984, 0.60, 12),
           ("livro", 706, 950, 0.66, 8), ("lampada", 170, 1172, 0.66, -8), ("globo", 336, 1196, 0.70, 6), ("estrela", 494, 1176, 0.46, 0),
           ("regua", 640, 1190, 0.74, -10))


def tom_da_capa(cor):
    """A cor do produto no tom fundo de uma capa de caderno; sem cor (branco, preto), o azul-marinho."""
    if not cor or max(cor) - min(cor) < 0.22 * max(cor):
        return AZUL
    cor = np.array(cor, np.float32) * (FUNDO_DA_COR / float(max(cor)))
    return tuple(np.round(cor + (float(cor.mean()) - cor) * 0.12))


def _grao(sorte, raio):
    """Um relevo do tamanho do vídeo, com média 0 e desvio 1 (raio em px da tela menor; o grande sai pequeno e é aumentado)."""
    vezes = 1 if raio < 4 else 6
    pontos = cv2.GaussianBlur(sorte.standard_normal((ALTURA // vezes, LARGURA // vezes)).astype(np.float32), (0, 0), raio * E / vezes)
    return cv2.resize(pontos / pontos.std(), (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC)


def _os_desenhos():
    """As linhas de todos os desenhos da capa, de 0 a 1, no tamanho do vídeo."""
    linhas = np.zeros((ALTURA, LARGURA), np.uint8)
    for nome, x, y, tamanho, giro in LUGARES:
        a = math.radians(giro)
        for linha in DESENHOS[nome]:
            pontos = (np.float32(linha) - 100) * tamanho
            pontos = np.stack([pontos[:, 0] * math.cos(a) - pontos[:, 1] * math.sin(a) + x,
                               pontos[:, 0] * math.sin(a) + pontos[:, 1] * math.cos(a) + y], -1) * E
            cv2.polylines(linhas, [np.round(pontos * 16).astype(np.int32)], False, 255, round(3.4 * E), cv2.LINE_AA, 4)
    return linhas.astype(np.float32) / 255


def _a_capa(tom):
    """A capa fechada, no tamanho do vídeo (uint8): o tecido da encadernação, os desenhos em relevo, os furos e o vinco da espiral."""
    sorte = np.random.default_rng(4)
    x, y = np.arange(LARGURA, dtype=np.float32)[None, :], np.arange(ALTURA, dtype=np.float32)[:, None]
    trama = 0.022 * np.sin(x * 2 * math.pi / (3.5 * E)) * np.sin(y * 2 * math.pi / (3.5 * E))
    luz = 1.12 + trama + 0.018 * _grao(sorte, 0.55) + 0.030 * _grao(sorte, 17)
    luz -= 0.26 * np.clip(np.hypot((x / E - 330) / 1000, (y / E - 480) / 1270), 0, 1)
    relevo = _os_desenhos()
    alto = cv2.GaussianBlur(relevo, (0, 0), 0.9 * E)
    beirada = cv2.Sobel(alto, cv2.CV_32F, 1, 0, ksize=3) + cv2.Sobel(alto, cv2.CV_32F, 0, 1, ksize=3)
    capa = np.float32(tom) * (luz * (1 + 0.13 * relevo - 0.11 * beirada))[..., None]
    vinco = x / E - ESPIRAL - 37                                        # a dobra em que a capa abre, com a luz que sobe ao lado dela
    capa *= (1 - 0.42 * np.exp(-(vinco / 2.2) ** 2) + 0.20 * np.exp(-((vinco - 4) / 2.3) ** 2))[..., None]
    capa = np.clip(capa, 0, 255).astype(np.uint8)
    for meio in _os_aneis():
        cv2.circle(capa, (round((ESPIRAL + FURO) * E), meio), round(6.8 * E), tuple(int(c * 0.34) for c in tom), -1, cv2.LINE_AA)
    return capa


def _os_aneis():
    """A altura (px do vídeo) do furo de cada anel, do alto ao pé da tela."""
    return [round((k + 0.5) * ENTRE_OS_ANEIS * E) for k in range(int(ALTURA / E / ENTRE_OS_ANEIS) + 2)]


def _o_avesso():
    """O lado de dentro da capa, forrado com papel quadriculado (uint8)."""
    avesso = np.full((ALTURA, LARGURA, 3), PAPEL, np.uint8)
    passo = round(29 * E)
    avesso[::passo], avesso[:, ::passo] = QUADRICULADO, QUADRICULADO
    return cv2.GaussianBlur(avesso, (0, 0), 0.7)


def _a_mesa():
    """O que fica à esquerda do vídeo, com o caderno aberto (uint8): a mesa, com a sombra dele, e a margem da folha, com os furos."""
    larga, eixo = round((ESPIRAL + MARGEM) * E), round(ESPIRAL * E)
    sorte = np.random.default_rng(9)
    veio = cv2.GaussianBlur(sorte.standard_normal((ALTURA, larga)).astype(np.float32), (0, 0), sigmaX=1.4, sigmaY=70)
    x = np.arange(larga, dtype=np.float32)
    luz = 1 + 0.05 * veio / veio.std()
    luz *= 1 - 0.50 * np.exp(-((x - eixo) / (11 * E)) ** 2)[None, :]
    mesa = np.float32(MADEIRA) * luz[..., None]
    mesa[:, eixo:] = np.float32(PAPEL) * (1 - 0.16 * np.exp(-(x[eixo:] - eixo) / (9 * E)))[None, :, None]
    mesa = np.clip(mesa, 0, 255).astype(np.uint8)
    for meio in _os_aneis():
        cv2.circle(mesa, (round((ESPIRAL + FURO) * E), meio), round(6.8 * E), (108, 100, 92), -1, cv2.LINE_AA)
    return mesa


def _a_espiral():
    """Os anéis de arame, num recorte com a espiral no meio: (a cor já multiplicada, quanto cobre), pelo desenho no preto e no branco."""
    meia = round((ANEL[0] + 12) * E)
    fundos = [np.full((ALTURA, 2 * meia, 3), claro, np.uint8) for claro in (0, 255)]
    for fundo in fundos:
        for furo in _os_aneis():
            for cor, grossura, desce in (((80, 74, 70), 8.3, 2.3), ((158, 154, 150), 6.0, 0.0), ((232, 230, 228), 2.3, -1.5)):
                cv2.ellipse(fundo, (meia, furo - round((5.2 - desce) * E)), (round(ANEL[0] * E), round(ANEL[1] * E)), 0, 175, 372, cor,
                            round(grossura * E), cv2.LINE_AA)
    preto, branco = (fundo.astype(np.float32) for fundo in fundos)
    return preto, np.clip(1 - (branco - preto).mean(-1, keepdims=True) / 255, 0, 1)


class Caderno:
    """O caderno de uma cena que se revela em `revela`; tom: a cor da capa (RGB)."""

    def __init__(self, revela, tom):
        self.revela = revela
        # A frase é escrita no meio da tela: a capa espera já andada para o lado, e volta ao lugar com ela.
        self.capa = np.roll(_a_capa(tom), -round(DESVIO * E), axis=1)
        self.avesso, self.mesa = _o_avesso(), _a_mesa()
        self.arame, self.cobre = _a_espiral()
        self.pronta = None              # a capa com a frase, feita quando ela começa a virar

    def _fechada(self, escrever):
        """A capa com a frase, no lugar dela na tela. escrever(quadro): põe a frase no quadro (uint8)."""
        capa = self.capa.copy()
        escrever(capa)
        return np.roll(capa, round(DESVIO * E), axis=1)

    def como_esta(self, t):
        """(quanto a capa virou, em graus, e quanto a câmera andou, de 0 a 1)."""
        p = min(1.0, max(0.0, (t - self.revela) / REVELACAO))
        virou, parada = (float(base.curva(*VIRA, q)) for q in (p, 0.0))
        return 180.0 * (virou - parada) / (1 - parada), float(base.curva(*ANDA, p))

    def _com_a_espiral(self, quadro, eixo):
        """Os anéis por cima de tudo, com o meio deles em `eixo` (px do vídeo)."""
        meia = self.arame.shape[1] // 2
        de = round(eixo) - meia
        a, b = max(0, -de), min(self.arame.shape[1], LARGURA - de)
        if a < b:
            lugar = quadro[:, de + a:de + b]
            lugar[...] = lugar * (1 - self.cobre[:, a:b]) + self.arame[:, a:b]
        return quadro

    def _virando(self, quadro, eixo, giro):
        """A capa girada, com a sombra que ela deixa no que está embaixo, por cima do quadro (float)."""
        a, de_dentro = math.radians(giro), giro > 90
        if abs(math.cos(a)) < 0.012:                    # de perfil, ela não aparece
            return quadro
        presa = round(ESPIRAL * E)
        larga, olho, alto = LARGURA - presa, OLHO * E, ALTO_DO_OLHO * E

        def na_tela(x, y):
            """O ponto da capa a x da espiral, com ela já virada deste tanto."""
            perto = olho / (olho - x * math.sin(a))
            return LARGURA / 2 + (eixo + x * math.cos(a) - LARGURA / 2) * perto, alto + (y - alto) * perto
        face = self.avesso[:, :larga] if de_dentro else self.pronta[:, presa:]
        de = np.float32([(0, 0), (larga, 0), (larga, ALTURA), (0, ALTURA)])
        para = np.float32([na_tela(x, y) for x, y in de])
        if de_dentro:                                   # vista por trás, a beirada solta dela é a do outro lado
            de[:, 0] = larga - de[:, 0]
        face = cv2.warpPerspective(np.dstack([face, np.full(face.shape[:2], 255, np.uint8)]), cv2.getPerspectiveTransform(de, para),
                                   (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        alta = math.sin(a)
        sombra = cv2.resize(face[..., 3], (LARGURA // 6, ALTURA // 6), interpolation=cv2.INTER_AREA)
        sombra = cv2.warpAffine(sombra, np.float32([[1, 0, 14 * alta * E / 6], [0, 1, 17 * alta * E / 6]]), sombra.shape[::-1])
        sombra = cv2.resize(cv2.GaussianBlur(sombra, (0, 0), (2 + 18 * alta) * E / 6), (LARGURA, ALTURA)).astype(np.float32) / 255
        quadro *= (1 - 0.46 * min(1.0, 0.35 + alta) * sombra)[..., None]
        cobre, claro = face[..., 3:].astype(np.float32) / 255, 1 - (0.38 if de_dentro else 0.50) * alta
        return quadro * (1 - cobre) + face[..., :3].astype(np.float32) * (cobre * claro)

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo."""
        presa = round(ESPIRAL * E)
        if t <= self.revela:
            quadro = self._fechada(escrever).astype(np.float32)
            quadro[:, :presa] = self.mesa[:, :presa]
            return self._com_a_espiral(quadro, presa)
        if self.pronta is None:
            self.pronta = self._fechada(escrever)
        giro, andou = self.como_esta(t)
        # A folha é o vídeo: a câmera começa na espiral e anda até ele encher a tela.
        saiu = self.mesa.shape[1] * andou
        quadro = cv2.warpAffine(np.hstack([self.mesa, imagem]), np.float32([[1, 0, -saiu], [0, 1, 0]]), (LARGURA, ALTURA),
                                flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        return self._com_a_espiral(self._virando(quadro, presa - saiu, giro), presa - saiu)
