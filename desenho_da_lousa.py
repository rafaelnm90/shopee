"""
A lousa da cena da frase do começo (desenho_da_cena.GIZ), para o que é de escola: a frase escrita a giz na lousa verde, letra por letra,
com os desenhos de criança em volta, e o apagador, que passa três vezes, de um lado ao outro, e vai deixando o vídeo.

A lousa e os riscos de giz ficam prontos uma vez, no tamanho do vídeo. O giz falha onde a lousa é áspera (o grão), e o apagador deixa atrás
dele uma névoa de pó que some logo. Decisão do Claude pela P449 1 (26/12/2026), para a Volta às Aulas: DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
LARGA, ALTA = round(LARGURA / E), round(ALTURA / E)     # a tela menor, 720x1280: as medidas daqui para baixo são as dela
REVELACAO = 1.15                        # s, como em desenho_da_cena
LOUSA, GIZ = (37, 68, 55), (238, 240, 232)
AMARELO, ROSA, AZUL = (250, 219, 120), (244, 160, 172), (150, 205, 232)
# A frase escrita a giz: branca, com a parte forte no giz amarelo. A sombra é a própria lousa.
NA_LOUSA = {"letra": GIZ, "fio": AMARELO, "sombra": (28, 53, 43),
            "ouro": ((0.0, (250, 214, 112)), (0.34, (252, 226, 138)), (0.50, (255, 240, 184)), (0.66, (252, 226, 138)),
                     (1.0, (250, 214, 112)))}
COMECA, ANTES_DE_APAGAR = 0.04, 0.45    # s: quando o giz começa, e com quanto de folga a frase fica pronta
# As passadas do apagador: (de que y até que y, para que lado).
PASSADAS = ((-20, 452, 1), (424, 872, -1), (846, 1300, 1))
APAGADOR, FELTRO = (132, 470), 20       # a largura e a altura dele, e a beirada de feltro de cada lado
MADEIRA, PANO = (186, 134, 84), (58, 62, 74)


def _do_giz(sorte):
    """O grão da lousa, no tamanho do vídeo: quanto do giz pega em cada ponto (0 a 1)."""
    fino = cv2.GaussianBlur(sorte.standard_normal((ALTURA, LARGURA)).astype(np.float32), (0, 0), 0.9)
    medio = cv2.GaussianBlur(sorte.standard_normal((ALTURA, LARGURA)).astype(np.float32), (0, 0), 2.6)
    return np.clip(0.92 + 0.13 * fino / fino.std() + 0.09 * medio / medio.std(), 0.2, 1)


def _os_desenhos():
    """[(a cor do giz, o risco de 0 a 255)] do que a criança desenhou em volta da frase, no tamanho do vídeo."""
    camadas = {cor: np.zeros((ALTURA, LARGURA), np.uint8) for cor in (AMARELO, GIZ, ROSA, AZUL)}

    def risco(cor, pontos, grosso=3.4, fecha=False):
        pontos = np.round(np.float32(pontos) * E * 8).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(camadas[cor], [pontos], fecha, 255, max(1, round(grosso * E)), cv2.LINE_AA, 3)

    def roda(x, y, raio, de=0.0, ate=360.0, torta=0.05):
        voltas = np.radians(np.linspace(de, ate, 40))
        return np.stack([x + raio * (1 + torta * np.sin(3 * voltas + x)) * np.cos(voltas),
                         y + raio * (1 + torta * np.cos(2 * voltas + y)) * np.sin(voltas)], 1)

    # O sol no canto, as estrelas, o lápis, a maçã, o avião de papel com o caminho dele e a flor, embaixo.
    risco(AMARELO, roda(128, 232, 34), fecha=True)
    for volta in range(0, 360, 45):
        a = math.radians(volta + 12)
        risco(AMARELO, [(128 + 46 * math.cos(a), 232 + 46 * math.sin(a)), (128 + 64 * math.cos(a), 232 + 64 * math.sin(a))])
    for x, y, raio, cor in ((604, 316, 25, ROSA), (92, 352, 15, AZUL), (438, 690, 15, AMARELO), (190, 1096, 20, ROSA)):
        pontas = [(x + (raio if k % 2 == 0 else raio * 0.42) * math.sin(math.pi * k / 5 + 0.15),
                   y - (raio if k % 2 == 0 else raio * 0.42) * math.cos(math.pi * k / 5 + 0.15)) for k in range(10)]
        risco(cor, pontas, 3.0, True)
    u, v = np.float32((math.cos(-0.72), math.sin(-0.72))), np.float32((-math.sin(-0.72), math.cos(-0.72)))
    lapis = [[tuple(np.float32((556, 236)) + a * u + b * v) for a, b in onde] for onde in (
        ((-54, -12), (26, -12), (56, 0), (26, 12), (-54, 12), (-54, -12)), ((26, -12), (26, 12)), ((-40, -12), (-40, 12)))]
    for parte in lapis:
        risco(AZUL, parte)
    voltas = np.radians(np.arange(0, 361, 8))
    longe = 35 * (1 - 0.30 * np.exp(-((np.degrees(voltas) - 270) / 24) ** 2) - 0.10 * np.exp(-((np.degrees(voltas) - 90) / 20) ** 2))
    risco(ROSA, np.stack([318 + longe * np.cos(voltas), 768 + longe * 0.96 * np.sin(voltas)], 1), 3.6)
    risco(GIZ, [(318, 744), (320, 728), (328, 716)])
    risco(GIZ, [(326, 726), (342, 714), (354, 720), (342, 732), (326, 726)], 2.6)
    risco(GIZ, [(498, 722), (566, 696), (524, 752), (516, 734), (498, 722)])
    risco(GIZ, [(516, 734), (566, 696)])
    caminho = np.stack([np.linspace(384, 490, 11), 776 + 18 * np.sin(np.linspace(0, 4.4, 11)) - np.linspace(0, 26, 11)], 1)
    for k in range(0, 10, 2):
        risco(GIZ, caminho[k:k + 2], 2.6)
    for volta in range(0, 360, 72):
        a = math.radians(volta - 90)
        risco(AMARELO, roda(430 + 25 * math.cos(a), 1008 + 25 * math.sin(a), 16, torta=0.02), 3.0, True)
    risco(ROSA, roda(430, 1008, 10, torta=0.0), 3.0, True)
    risco(GIZ, [(430, 1050), (426, 1088), (432, 1130)])
    risco(GIZ, [(428, 1100), (452, 1086), (460, 1066), (440, 1074), (428, 1100)], 2.8)
    return [(cor, risco_dela.astype(np.float32) / 255) for cor, risco_dela in camadas.items()]


def _a_lousa(giz):
    """A lousa verde, com o que já foi apagado nela, a névoa de pó e os desenhos."""
    y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) / E

    def nuvens(semente, tamanho, estica=1.0):
        return base.nuvens(semente, tamanho * E, LARGURA, ALTURA, estica)

    cor = np.float32(LOUSA) * (1 + 0.10 * nuvens(3, 330) + 0.05 * nuvens(4, 70))[..., None]
    # As passadas de antes: faixas largas de pó, um pouco tortas, com os fios do feltro.
    faixas = np.clip(0.5 + 1.1 * nuvens(5, 150, 4.2), 0, 1) * np.clip(0.55 + 0.8 * nuvens(6, 420), 0, 1)
    fios = 0.5 + 0.5 * nuvens(9, 9, 16.0)
    po = faixas * (0.55 + 0.45 * fios) + 0.30 * np.clip(nuvens(7, 260), 0, 1) + 0.12 * giz
    cor += (np.float32(GIZ) - cor) * (0.13 * po)[..., None]
    for tinta, risco in _os_desenhos():
        cor += (np.float32(tinta) - cor) * (risco * giz * 0.80)[..., None]
    return cor * (1.04 - 0.13 * np.hypot(x / LARGA - 0.5, y / ALTA - 0.42))[..., None]


def _o_apagador():
    """O apagador visto de frente, RGBA (float, 0 a 255) no tamanho do vídeo: a madeira, o feltro dos dois lados e a sombra."""
    folga = round(34 * E)
    larga, alta = (round(lado * E) for lado in APAGADOR)
    inteiro = np.zeros((alta + 2 * folga, larga + 2 * folga), np.uint8)
    cv2.rectangle(inteiro, (folga, folga), (folga + larga, folga + alta), 255, -1)
    corpo = cv2.GaussianBlur(inteiro, (0, 0), 5 * E).astype(np.float32) / 255
    corpo = np.clip((corpo - 0.5) * 9 + 0.5, 0, 1)                                       # os cantos redondos
    x = (np.arange(inteiro.shape[1], dtype=np.float32)[None] - folga) / E
    y = (np.arange(inteiro.shape[0], dtype=np.float32)[:, None] - folga) / E
    veio = 0.5 + 0.5 * np.sin(x * 0.42 + 2.2 * np.sin(y * 0.011 + 1) + 0.6 * np.sin(y * 0.05))
    volume = 0.80 + 0.34 * np.clip(1 - ((x - 46) / 64) ** 2, 0, 1)
    cor = np.float32(MADEIRA) * (volume * (0.92 + 0.10 * veio))[..., None]
    no_pano = ((x < FELTRO) | (x > APAGADOR[0] - FELTRO)).astype(np.float32)
    no_pano = cv2.GaussianBlur(np.repeat(no_pano, len(y), 0), (0, 0), 0.8 * E)[..., None]
    sorte = cv2.GaussianBlur(np.random.default_rng(8).standard_normal(corpo.shape).astype(np.float32), (0, 0), 1.2)[..., None]
    cor = cor * (1 - no_pano) + (np.float32(PANO) * (1 + 0.5 * sorte) + 26 * (sorte > 0.45)) * no_pano
    sombra = cv2.warpAffine(cv2.GaussianBlur(corpo, (0, 0), 9 * E), np.float32([[1, 0, 7 * E], [0, 1, 11 * E]]), corpo.shape[::-1])
    opaco = corpo + (1 - corpo) * sombra * 0.42
    return np.dstack([cor * (corpo / np.maximum(opaco, 1e-4))[..., None], opaco * 255]).astype(np.float32)


class Lousa:
    """A lousa de uma cena que se revela em `revela`; escrever(quadro): põe a frase inteira, com as cores NA_LOUSA, no quadro (uint8)."""

    def __init__(self, revela, escrever):
        self.revela, giz = revela, _do_giz(np.random.default_rng(2))
        self.limpa, self.apagador = _a_lousa(giz), _o_apagador()
        # Escrita no preto e no branco: a diferença diz quanto da lousa passa por ela.
        no_preto, no_branco = (np.full((ALTURA, LARGURA, 3), tom, np.uint8) for tom in (0, 255))
        escrever(no_preto)
        escrever(no_branco)
        no_preto, no_branco = no_preto.astype(np.float32), no_branco.astype(np.float32)
        self.passa, self.tinta = 1 - (1 - (no_branco - no_preto) / 255) * giz[..., None], no_preto * giz[..., None]
        self.linhas = self._as_linhas((255 - (no_branco - no_preto)).max(2))
        self.torta = 9 * base.nuvens(21, 60, LARGA, ALTA) + 3.5 * base.nuvens(22, 14, LARGA, ALTA)
        self.fios = np.clip(0.42 + 0.75 * base.nuvens(23, 13, LARGA, ALTA, 14.0) + 0.5 * base.nuvens(24, 90, LARGA, ALTA, 2.0), 0, 1)

    def _as_linhas(self, cobre):
        """[(de que linha até que linha, de que x até que x, quando começa, quando acaba)] do que está escrito, de cima para baixo."""
        cheias = np.flatnonzero((cobre > 110).any(1))
        if not len(cheias):
            return []
        grupos = np.split(cheias, np.flatnonzero(np.diff(cheias) > round(3 * E)) + 1)
        lugares = []
        for grupo in grupos:
            colunas = np.flatnonzero((cobre[grupo[0]:grupo[-1] + 1] > 110).any(0))
            lugares.append((grupo[0], grupo[-1] + 1, colunas[0], colunas[-1] + 1))
        tempo, t, linhas = max(0.7, self.revela - ANTES_DE_APAGAR - COMECA), COMECA, []
        pesos = [(d - c) + 90 * E for _a, _b, c, d in lugares]
        for (a, b, c, d), peso in zip(lugares, pesos):
            dura = tempo * peso / sum(pesos)
            linhas.append((a, b, c, d, t, t + dura * 0.92))
            t += dura
        return linhas

    def escrita(self, t):
        """A lousa no segundo t, com o que o giz já escreveu."""
        lousa = self.limpa.copy()
        for a, b, c, d, comeca, acaba in self.linhas:
            if t <= comeca:
                continue
            folga = round(9 * E)
            a, b = max(0, a - folga), min(ALTURA, b + folga)
            ate = c + (d - c + 2 * folga) * min(1.0, (t - comeca) / (acaba - comeca))
            x, y = np.arange(LARGURA, dtype=np.float32)[None], np.arange(a, b, dtype=np.float32)[:, None]
            ja = np.clip((ate - x - 0.22 * (y - a)) / (5 * E), 0, 1)[..., None]
            lousa[a:b] = lousa[a:b] * (1 - (1 - self.passa[a:b]) * ja) + self.tinta[a:b] * ja
        return lousa

    def _onde_vai(self, p):
        """[(o x da frente do apagador na tela menor, a passada, quanto dela já foi)] das passadas que já começaram."""
        dele, feitas = APAGADOR[0], []
        for k, passada in enumerate(PASSADAS):
            quanto = (p * len(PASSADAS) * 1.02 - k) / 1.0
            if quanto > 0:
                quanto = min(1.0, quanto)
                vai = 0.5 * (quanto + float(base.curva(0, 1, quanto)))                  # arranca e chega macio
                feitas.append((-dele + (LARGA + 2 * dele) * vai, passada, quanto))
        return feitas

    def no_tempo(self, imagem, t):
        """O quadro do segundo t; imagem: o do vídeo."""
        p = (t - self.revela) / REVELACAO
        lousa = self.escrita(t)
        if p <= 0:
            return lousa
        y, x = np.mgrid[0:ALTA, 0:LARGA].astype(np.float32)
        limpo, po = np.zeros((ALTA, LARGA), np.float32), np.zeros((ALTA, LARGA), np.float32)
        passadas = self._onde_vai(p)
        for frente, (de, ate, lado), _quanto in passadas:
            atras = frente - (x if lado > 0 else LARGA - x) + 0.5 * self.torta               # px atrás da frente do apagador
            na_faixa = np.clip((y - de + self.torta) / 5, 0, 1) * np.clip((ate - y + self.torta) / 5, 0, 1)
            limpo = np.maximum(limpo, np.clip(atras / 6, 0, 1) * na_faixa)
            po = np.maximum(po, np.exp(-np.clip(atras, 0, None) / 260) * (atras > 0) * na_faixa * (0.35 + 0.65 * self.fios))
        limpo, po = (cv2.resize(campo, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)[..., None] for campo in (limpo, po))
        pronta = lousa * (1 - limpo) + imagem.astype(np.float32) * limpo
        pronta += (np.float32(GIZ) - pronta) * (po * 0.46 * limpo * (1 - float(base.curva(0.86, 1.0, p))))
        frente, (de, ate, lado), quanto = passadas[-1]
        return self._com_o_apagador(pronta, frente if lado > 0 else LARGA - frente, (de + ate) / 2, lado, quanto)

    def _com_o_apagador(self, quadro, x, y, lado, quanto):
        """O apagador no quadro, um pouco inclinado para trás do movimento, com a frente em x."""
        gira = lado * (5.5 + 2.5 * math.sin(quanto * math.pi))
        alta, larga = self.apagador.shape[:2]
        jeito = cv2.getRotationMatrix2D((larga / 2, alta / 2), -gira, 1.0)
        meio = x - lado * APAGADOR[0] / 2
        jeito[:, 2] += (meio * E - larga / 2, y * E - alta / 2)
        com = cv2.warpAffine(self.apagador, jeito, (LARGURA, ALTURA), borderMode=cv2.BORDER_CONSTANT, borderValue=(0,) * 4)
        cobre = com[..., 3:] / 255
        return quadro * (1 - cobre) + com[..., :3] * cobre
