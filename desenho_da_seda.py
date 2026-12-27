"""
O papel de seda da cena da frase do começo (desenho_da_cena.SEDA): a caixa que chega em casa se abre (desenho_da_cena._com_a_caixa, com a
frase e o lacre dourado) e, dentro dela, duas folhas de papel de seda amassadas se afastam para os lados e mostram o vídeo.

Só no que vem na caixa com o papel: calçado, bolsa, perfume, joia (cena_da_frase.de_caixa_com_papel). Nasceu num vídeo de tênis que o
Claude fez em 25/12/2026 e veio para o robô com o pedido do Rafael de 27/12: DECISOES.md, Trabalho com o Claude.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.50                        # s, como em desenho_da_cena
DA_CAIXA = 0.95                         # s que a caixa leva para se abrir
PAPEL = (0.62, 0.86)                    # quando as folhas começam a se afastar, e em quanto tempo
TOM = (250, 244, 234)
FOLHAS = ((21, 1), (22, -1))            # (a semente dos vincos, o lado): a da esquerda embaixo, a da direita por cima
COBRE, VINCOS = 0.60, 130               # quanto da tela cada folha cobre, e quantos vincos ela tem


def _folha(semente):
    """Uma folha amassada (0 a 1, na tela inteira): os vincos curtos, cada um com um lado claro e outro escuro."""
    sorte = np.random.default_rng(semente)
    alta, larga = ALTURA // 2, LARGURA // 2
    yy, xx = np.mgrid[0:alta, 0:larga].astype(np.float32)
    luz = np.zeros((alta, larga), np.float32)
    for _ in range(VINCOS):
        angulo, cx, cy = sorte.uniform(0, math.pi), sorte.uniform(0, larga), sorte.uniform(0, alta)
        nx, ny, comprido, largo = math.cos(angulo), math.sin(angulo), sorte.uniform(60, 330), sorte.uniform(26, 120)
        do_lado = xx * nx + yy * ny - (cx * nx + cy * ny)
        ao_longo = yy * nx - xx * ny - (cy * nx - cx * ny)
        forca = sorte.gamma(1.6, 0.7) * (0.55 * nx + 0.83 * ny)
        luz += forca * np.clip(do_lado / 2.4, -1, 1) * np.exp(-np.abs(do_lado) / largo - (ao_longo / comprido) ** 2)
    luz = 0.5 + 0.5 * np.tanh(luz / (1.7 * luz.std()))
    fibra = cv2.GaussianBlur(sorte.standard_normal((alta, larga)).astype(np.float32), (0, 0), 1.1)
    return cv2.resize(luz + 0.035 * fibra / fibra.std(), (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC)


class Seda:
    """As duas folhas, por cima do vídeo e por baixo da caixa."""

    def __init__(self, revela):
        self.revela = revela
        self.folhas = [(_folha(semente), semente, lado) for semente, lado in FOLHAS]
        # Antes de se afastar, o papel não muda: o quadro é o vídeo vezes `passa` mais `soma`, feitos uma vez.
        preto, branco = (self._por_cima(np.full((ALTURA, LARGURA, 3), tom, np.float32), 0.0) for tom in (0.0, 255.0))
        self.passa, self.soma = (branco - preto) / 255, preto

    def da_caixa(self, t):
        """De 0 a 1: quanto a caixa já se abriu."""
        return min(max((t - self.revela) / DA_CAIXA, 0.0), 1.0)

    def no_tempo(self, imagem, t):
        """O vídeo (o 1º quadro) com as folhas por cima, como elas estão em t."""
        p = (t - self.revela - PAPEL[0]) / PAPEL[1]
        if p >= 1:
            return imagem.astype(np.float32)
        return imagem * self.passa + self.soma if p <= 0 else self._por_cima(imagem.astype(np.float32), p)

    def _por_cima(self, tela, p):
        """As folhas por cima da tela, com a parte p do caminho feita."""
        anda = base.suave(p) * 0.35 + p ** 1.7 * 0.65
        tela = tela * (0.62 + 0.38 * min(1.0, p * 1.5))
        yy, colunas = np.arange(ALTURA, dtype=np.float32), np.arange(LARGURA, dtype=np.float32)[None, :]
        linhas = np.repeat(yy[:, None], LARGURA, 1)
        inteira = LARGURA * COBRE
        for luz, semente, lado in self.folhas:
            onda = 20 * np.sin(yy / 210 + semente) + 11 * np.sin(yy / 77 + 2 * semente) + 5 * np.sin(yy / 23)
            beira = (inteira + onda) * (1 - anda * 1.12) - 60 * anda + 34 * math.sin(math.pi * p) * np.sin(yy / 640 + 0.6)
            x = colunas if lado == 1 else LARGURA - 1 - colunas
            dentro = np.clip(beira[:, None] - x, 0, 1)
            # O papel se junta para o lado: os vincos são os da folha inteira, apertados.
            da_folha = np.clip(x / np.maximum(beira / inteira, 0.18)[:, None], 0, LARGURA - 1).astype(np.float32)
            vincos = cv2.remap(luz, da_folha, linhas, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            fora = np.clip(x - beira[:, None], 0, None)
            tela *= (1 - 0.46 * np.exp(-fora / 44) * (dentro < 1) * min(1.0, 0.4 + 3 * p))[..., None]
            cor = np.array(TOM, np.float32) * (0.70 + 0.34 * vincos + 0.10 * np.exp(-np.abs(beira[:, None] - 5 - x) / 5.0))[..., None]
            alfa = (0.955 * dentro)[..., None]
            tela = tela * (1 - alfa) + cor * alfa
        return tela
