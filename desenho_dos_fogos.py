"""
Os fogos de artifício da cena da frase do começo (desenho_da_cena.FOGOS), para os produtos de festa e os do Ano Novo.

O céu da noite tapa a tela, com as luzes da festa embaixo, fora de foco, e a frase no meio dele; os fogos sobem e abrem em volta dela, e o
último, no meio da tela, abre o vídeo por dentro do clarão, com as faíscas caindo por cima dele. Cada fogo é uma casca de faíscas atirada
para todos os lados: o ar freia, o peso puxa, a cor vai do branco ao dourado e à brasa, e cada uma leva o rastro de onde acabou de passar.
Decisão do Claude pela P449 1 (26/12/2026): DECISOES.md, Shopee Vídeo.

As horas dos fogos são contadas da revelação para trás, para o som (midia/estilos/sons/fogos.flac) cair em cada um. A luz deles é feita
em metade do tamanho do vídeo, porque ela é macia, e só o céu e o vídeo ficam no tamanho inteiro.
"""
import math
from functools import lru_cache

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
METADE = (LARGURA // 2, ALTURA // 2)
REVELACAO = 1.15                        # s, como em desenho_da_cena
CORES = {"ouro": ((1.0, 0.80, 0.42), (0.95, 0.42, 0.10)), "prata": ((0.92, 0.95, 1.0), (0.62, 0.70, 0.95)),
         "rosa": ((1.0, 0.62, 0.66), (0.86, 0.20, 0.34))}
# (quanto antes da revelação, em s; onde abre e o tamanho, em px de 720x1280; a cor): longe da frase, e o último é o que revela.
FOGOS = ((1.32, 170, 262, 200, "ouro"), (0.98, 556, 218, 190, "prata"), (0.64, 580, 900, 180, "rosa"), (0.40, 132, 940, 190, "ouro"),
         (0.0, 360, 573, 590, "ouro"))
SOBE, FREIO, PESO, RASTRO = 0.55, 2.35, 79.0, 0.21      # s; por s; px/s2; s do caminho que fica aceso atrás
DE_LONGE = 3.6                          # px do vídeo entre os pontos do rastro: mais longe, ele vira uma fileira de bolinhas
FAISCAS = (230, 470)                    # de cada fogo e do último
ABRE = 0.62                             # a parte da revelação em que o clarão termina de abrir o vídeo


@lru_cache(None)
def _casca(k):
    """As faíscas do fogo k: a direção (numa esfera), a força, quanto cada uma dura e quando ela começa a piscar."""
    quantas, sorte = FAISCAS[k == len(FOGOS) - 1], np.random.default_rng(480 + k)
    i = np.arange(quantas) + 0.5
    para_baixo, volta = np.arccos(1 - 2 * i / quantas), math.pi * (1 + 5 ** 0.5) * i
    lados = np.stack([np.cos(volta) * np.sin(para_baixo), np.sin(volta) * np.sin(para_baixo), np.cos(para_baixo)], -1)
    return (lados + sorte.normal(0, 0.045, (quantas, 3)), sorte.uniform(0.86, 1.08, quantas), sorte.uniform(0.72, 1.10, quantas),
            sorte.uniform(0, 6.28, quantas))


def _somar(luz, x, y, cor, forca):
    """Pontos de luz (px do vídeo) somados à luz, com a posição mais fina que um px."""
    x, y = x / 2 - 0.25, y / 2 - 0.25
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - ix, y - iy
    for dx, dy, peso in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        px, py = ix + dx, iy + dy
        dentro = (px >= 0) & (px < METADE[0]) & (py >= 0) & (py < METADE[1])
        onde, quanto = py[dentro] * METADE[0] + px[dentro], (forca * peso)[dentro]
        for canal in range(3):
            luz[canal] += np.bincount(onde, quanto * cor[dentro, canal], luz.shape[1])


def _o_foguete(luz, s, x0, y0, cor, k):
    """O fogo que ainda sobe, já devagar perto do alto, com o rastro curto; s: os segundos até ele abrir (negativo)."""
    atras = np.linspace(0, 1, 220)
    q = np.clip((s - atras * 0.16 + SOBE) / SOBE, 0, 1)
    y = y0 + (ALTURA + 60 - y0) * (1 - q) ** 1.9
    x = x0 + 26 * np.sin(4.0 * (1 - q) + k) + np.sin(atras * 190 + k * 7) * 1.6 * atras
    # O mesmo tanto de luz por px, também onde ele corre mais.
    forca = 0.36 * np.minimum(np.abs(np.gradient(y)) + 0.05, 9) * (1 - atras) ** 1.5 * (0.35 + 0.65 * q[0])
    _somar(luz, x, y, np.repeat(cor[None], len(x), 0), forca)


def _o_fogo(luz, s, x0, y0, raio, quente, brasa, k):
    """O fogo aberto há s segundos."""
    ultimo = k == len(FOGOS) - 1
    lados, forca, vida, fase = _casca(k)
    dura = (0.98 if ultimo else 1.30) * vida
    de, ate = (1 - math.exp(-FREIO * max(0.0, q)) for q in (s - RASTRO * (1.4 if ultimo else 1.0), s))
    cheio = 1 - math.exp(-FREIO * 1.2)
    pontos = int(np.clip((ate - de) * raio / cheio / DE_LONGE, 9, 150))
    idade = np.clip(s / dura, 0, 1)
    vivas = idade < 1
    if not vivas.any():
        return
    lados, forca, fase, idade = lados[vivas], forca[vivas], fase[vivas], idade[vivas]
    esfria, branco = np.clip(idade * 1.7, 0, 1)[:, None], max(0.0, 1 - s / 0.16)
    cor = ((1 - esfria) * quente + esfria * brasa) * (1 - branco) + branco
    pisca = np.where(idade > 0.55, 0.45 + 0.75 * (np.sin(38 * s + fase * 5) > 0.1), 1.0)
    brilho = (1 - idade) ** 1.15 * pisca * (2.6 if ultimo else 2.1) * min(1.0, 14 / pontos)
    # A faísca que vem para a câmera anda mais na tela.
    perto = 1 + 0.22 * lados[:, 2]
    j = np.arange(pontos)
    q = -np.log(1 - (ate - (ate - de) * j / pontos)) / FREIO
    anda = raio * (1 - np.exp(-FREIO * q)) / cheio
    x = x0 + (lados[:, 0] * forca * perto)[:, None] * anda
    y = y0 + (lados[:, 1] * forca * perto)[:, None] * anda + 0.5 * PESO * E * q * q * (1.6 if ultimo else 1.0)
    _somar(luz, x.ravel(), y.ravel(), np.repeat(cor, pontos, 0), (brilho[:, None] * (1 - j / pontos) ** 1.7).ravel())


@lru_cache(1)
def _fumaca():
    """As manchas da fumaça que a luz dos fogos acende, de 0 a 1, em 1/8 do tamanho."""
    sorte, largo, alto = np.random.default_rng(9), LARGURA // 8, ALTURA // 8
    fumaca = np.zeros((alto, largo), np.float32)
    for manchas, peso in ((7, 1.0), (15, 0.6), (31, 0.35)):
        pequena = sorte.random((manchas * 16 // 9, manchas)).astype(np.float32)
        fumaca += peso * cv2.resize(pequena, (largo, alto), interpolation=cv2.INTER_CUBIC)
    return (fumaca - fumaca.min()) / (fumaca.max() - fumaca.min())


@lru_cache(None)
def _longe_de(x, y):
    """A distância de cada ponto a (x, y), em px do vídeo, em 1/8 do tamanho."""
    yy, xx = np.mgrid[0:ALTURA:8, 0:LARGURA:8].astype(np.float32) + 4
    return np.hypot(xx - x, yy - y)


def _o_ceu():
    """O céu da noite, do azul quase preto ao roxo, com as estrelas e, no pé, as luzes da festa fora de foco."""
    y = np.linspace(0, 1, ALTURA, dtype=np.float32)[:, None, None]
    alto, meio, pe = (np.array(cor, np.float32) for cor in ((5, 8, 26), (13, 14, 42), (34, 22, 56)))
    ceu = np.where(y < 0.55, alto + (meio - alto) * (y / 0.55), meio + (pe - meio) * ((y - 0.55) / 0.45))
    ceu = np.repeat(ceu, LARGURA, 1).copy()
    sorte = np.random.default_rng(3)
    for _ in range(95):
        onde = (int(sorte.uniform(0, LARGURA)), int(sorte.uniform(0.02, 0.6) * ALTURA))
        cor = np.array([150, 160, 205]) * sorte.uniform(0.35, 1.0)
        cv2.circle(ceu, onde, 1, tuple(float(c) for c in cor), -1, cv2.LINE_AA)
    luzes, tons = np.zeros((METADE[1], METADE[0], 3), np.float32), ((255, 186, 92), (255, 150, 72), (255, 214, 150))
    for _ in range(64):
        fundo = sorte.random() ** 0.6
        onde = (int(sorte.uniform(-20, METADE[0] + 20)), int(METADE[1] * (0.885 + 0.125 * fundo)))
        bola = np.zeros_like(luzes)
        cor = np.array(tons[sorte.integers(0, 3)]) * sorte.uniform(0.05, 0.20)
        cv2.circle(bola, onde, int(sorte.uniform(7, 15) + 7 * fundo), tuple(float(c) for c in cor), -1, cv2.LINE_AA)
        luzes += bola
    luzes = cv2.resize(cv2.GaussianBlur(luzes, (0, 0), 1.7), (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)
    return ceu + luzes + np.exp(-((1 - y) / 0.13) ** 2) * np.array([70, 40, 22], np.float32)


class Fogos:
    """O céu com os fogos de uma cena que se revela em `revela`; de, ate: a altura da frase, em px do vídeo."""

    def __init__(self, revela, de, ate):
        self.revela, self.ceu = revela, _o_ceu()
        # Um pouco mais escuro em volta da frase, sem beira à vista: as faíscas passam por trás dela sem atrapalhar.
        yy, xx = np.mgrid[0:ALTURA:8, 0:LARGURA:8].astype(np.float32)
        longe = np.sqrt(((yy - (de + ate) / 2) / ((ate - de) * 0.72 + 40)) ** 2 + ((xx - LARGURA / 2) / 760) ** 2)
        self.atras = self._no_tamanho(1 - 0.62 * np.exp(-longe ** 3.2))[..., None]

    @staticmethod
    def _no_tamanho(campo):
        return cv2.resize(campo, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)

    def _a_luz(self, t):
        """A luz das faíscas e do clarão de cada fogo no céu, em metade do tamanho: ((altura, largura, 3), a mesma, só do clarão)."""
        luz = np.zeros((3, METADE[0] * METADE[1]), np.float64)
        clarao = np.zeros((ALTURA // 8, LARGURA // 8, 3), np.float32)
        for k, (antes, x, y, raio, nome) in enumerate(FOGOS):
            s, x, y, raio = t - (self.revela - antes), x * E, y * E, raio * E
            quente, brasa = (np.array(cor, np.float32) for cor in CORES[nome])
            if -SOBE < s < 0:
                _o_foguete(luz, s, x, y, quente, k)
            elif s >= 0:
                _o_fogo(luz, max(s, 1e-3), x, y, raio, quente, brasa, k)
                forca = (1.0 if k == len(FOGOS) - 1 else 0.55) * math.exp(-s * 3.2) * min(1.0, s / 0.03)
                clarao += (forca * np.exp(-(_longe_de(x, y) / (raio * 1.25)) ** 1.35) * (0.55 + 0.9 * _fumaca()))[..., None] * quente * 120
        luz = luz.reshape(3, METADE[1], METADE[0]).transpose(1, 2, 0).astype(np.float32)
        pequena = cv2.resize(luz, (LARGURA // 8, ALTURA // 8), interpolation=cv2.INTER_AREA)
        longe = cv2.resize(cv2.GaussianBlur(pequena, (0, 0), 7), METADE, interpolation=cv2.INTER_LINEAR)
        faiscas = cv2.GaussianBlur(luz, (0, 0), 0.5) * 235 + cv2.GaussianBlur(luz, (0, 0), 5) * 250 + longe * 300
        return faiscas, cv2.resize(clarao, METADE, interpolation=cv2.INTER_LINEAR)

    def no_ceu(self, t):
        """O céu com os fogos no segundo t, sem a frase."""
        faiscas, clarao = self._a_luz(t)
        return (self.ceu + self._no_tamanho(faiscas + clarao)) * self.atras

    def no_video(self, imagem, t):
        """O último fogo abrindo o vídeo do meio para fora, com a beira acesa, e as faíscas caindo por cima dele."""
        p = (t - self.revela) / REVELACAO
        faiscas, clarao = self._a_luz(t)
        faiscas, imagem = self._no_tamanho(faiscas), imagem.astype(np.float32)
        apaga = 1 - base.suave((p - 0.45) / 0.50)         # no fim da cena, nenhuma: o quadro seguinte já é o do vídeo
        if p >= ABRE:
            return imagem + faiscas * (0.75 * apaga)
        q = 1 - (1 - p / ABRE) ** 2.2
        _antes, x, y, _raio, _cor = FOGOS[-1]
        longe = self._no_tamanho(_longe_de(x * E, y * E) * (1 + 0.10 * (_fumaca() - 0.5)))
        ate = q * 1420
        dentro = np.clip((ate - longe) / 150 + 0.5, 0, 1)[..., None]
        some = min(1.0, (t - self.revela) / 0.18)
        noite = (self.ceu + self._no_tamanho(clarao) + faiscas) * (self.atras + (1 - self.atras) * some)
        pronta = noite * (1 - dentro) + (base.mais_claro(imagem, 1 + 0.75 * (1 - q)) + faiscas * (0.8 * apaga)) * dentro
        pronta += np.exp(-((longe - ate) / 95) ** 2)[..., None] * (1 - q) ** 0.7 * np.array([242, 195, 114], np.float32)
        estouro = 215 * max(0.0, 1 - (t - self.revela) / 0.12)
        if estouro:
            pronta += estouro * np.exp(-(longe / 520) ** 2)[..., None] * np.array([1.0, 0.93, 0.78], np.float32)
        return pronta
