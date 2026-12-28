"""
O plástico esticado da cena da frase do começo (desenho_da_cena.PLASTICO): o filme de cozinha cobre a tela, com os vincos que pegam a luz, a
frase impressa nele e o vídeo no escuro atrás. Quando ela acaba, uma lâmina de luz corre em diagonal, corta o filme junto com a frase, e as
duas metades fogem.

Só no que é de embalar ou de cortar o filme (cena_da_frase.de_embalar). Nasceu no vídeo de um cortador de filme que o Claude editou em
24/12/2026, um dos três em que o Rafael aprovou este padrão, e veio para o robô com o pedido dele de 27/12:
DECISOES.md, Trabalho com o Claude.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 0.72                        # s, como em desenho_da_cena
CORTA, ABRE = 0.30, 0.50                # s que a lâmina leva, e s em que as metades fogem (elas se soltam um pouco antes do fim do corte)
LINHA = ((-60, 1395), (1140, 406))      # o corte, em px do vídeo: passa pela frase
CLARO, BORRAO, BRILHO = 0.30, 2.2, 0.95  # o vídeo atrás do filme, e a força dos vincos
FRIO = (0.92, 0.98, 1.10)
DOBRAS = 46


def _os_vincos():
    """O brilho do filme esticado (0 a 1), na tela inteira: as dobras amassadas, com as facetas que pegam a luz e os vincos finos."""
    def ruido(semente, tamanho):
        sorte = np.random.default_rng(semente).standard_normal((ALTURA // tamanho + 3, LARGURA // tamanho + 3)).astype(np.float32)
        sorte = cv2.resize(sorte, (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC)
        return sorte / (np.abs(sorte).max() + 1e-6)
    r = np.random.default_rng(5)
    yy, xx = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
    x, y = xx + 70 * ruido(1, 300) + 16 * ruido(2, 90), yy + 70 * ruido(3, 300) + 16 * ruido(4, 90)
    altura = np.zeros((ALTURA, LARGURA), np.float32)
    for k in range(DOBRAS):
        # O filme é esticado em diagonal: as dobras seguem mais ou menos o corte.
        angulo = math.radians(-39 + r.normal(0, 26 if k < 26 else 60)) + math.pi / 2
        px, py = r.uniform(-100, LARGURA + 100), r.uniform(-100, ALTURA + 100)
        d = (x - px) * math.cos(angulo) + (y - py) * math.sin(angulo)
        ao_longo = (x - px) * -math.sin(angulo) + (y - py) * math.cos(angulo)
        perto = np.exp(-(ao_longo / r.uniform(260, 900)) ** 2)
        altura += r.uniform(0.35, 1.0) * np.minimum(np.abs(d), r.uniform(60, 240)) * perto
    gx, gy = cv2.Sobel(altura, cv2.CV_32F, 1, 0, ksize=3) / 8, cv2.Sobel(altura, cv2.CV_32F, 0, 1, ksize=3) / 8
    brilho = np.zeros_like(altura)
    for lx, ly, largura, forca in ((0.9, 0.7, 0.42, 0.75), (-0.7, 0.9, 0.34, 0.55), (0.2, -1.1, 0.30, 0.45)):
        brilho += forca * np.exp(-((gx - lx) ** 2 + (gy - ly) ** 2) / (2 * largura ** 2))
    vinco = np.abs(cv2.Laplacian(cv2.GaussianBlur(altura, (0, 0), 1.0), cv2.CV_32F))
    vinco = np.clip(vinco / np.percentile(vinco[::4, ::4], 99.6), 0, 1) ** 1.3 * np.clip(0.55 + 0.9 * ruido(6, 160), 0.05, 1)
    return np.clip(cv2.GaussianBlur(brilho, (0, 0), 1.2) * np.clip(0.55 + 0.8 * ruido(7, 420), 0.1, 1) + vinco * 0.9, 0, 1)


class Plastico:
    """A abertura inteira."""

    def __init__(self, revela):
        self.revela, self.vincos = revela, _os_vincos()
        self.yy, self.xx = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
        (x0, y0), (x1, y1) = LINHA
        self.comprido = math.hypot(x1 - x0, y1 - y0)
        self.vai = ((x1 - x0) / self.comprido, (y1 - y0) / self.comprido)
        self.para_cima = nx, ny = self.vai[1], -self.vai[0]
        self.lado = (self.xx - x0) * nx + (self.yy - y0) * ny               # até a linha do corte (positivo em cima)
        self.ao_longo = (self.xx - x0) * self.vai[0] + (self.yy - y0) * self.vai[1]

    def _o_filme(self, imagem, escrever, t):
        """O filme inteiro, com o vídeo escuro e borrado atrás, a luz que corre devagar por ele e a frase."""
        menor = cv2.resize(imagem, (LARGURA // 4, ALTURA // 4), interpolation=cv2.INTER_AREA)
        atras = cv2.resize(cv2.GaussianBlur(menor, (0, 0), BORRAO), (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)
        filme = atras.astype(np.float32) * CLARO * np.array(FRIO, np.float32)
        corre = 0.55 + 0.45 * np.cos((self.xx * 0.75 + self.yy * 0.65) / 520 - t * 2.1 + 0.6)
        esticado = cv2.warpAffine(self.vincos, np.float32([[1 + 0.012 * t, 0, -6 * t], [0, 1 + 0.012 * t, -9 * t]]), (LARGURA, ALTURA),
                                  flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        luz = np.clip(esticado * corre * BRILHO, 0, 0.95)[..., None]
        filme = np.clip(255 - (255 - filme) * (1 - luz * np.array([0.94, 0.98, 1.0], np.float32)), 0, 255).astype(np.uint8)
        escrever(filme)
        return filme

    def no_tempo(self, imagem, escrever, t):
        """O quadro de t: imagem é o 1º quadro do vídeo, e escrever põe a frase num quadro."""
        q = t - self.revela
        filme = self._o_filme(imagem, escrever, t)
        if q <= 0:
            return filme.astype(np.float32)
        lamina = base.suave(q / CORTA)
        abre = min(max((q - CORTA * 0.62) / ABRE, 0.0), 1.0) ** 1.7
        (x0, y0), (x1, y1) = LINHA
        (nx, ny), lado, ao_longo = self.para_cima, self.lado, self.ao_longo
        if abre > 0:
            tela = imagem.astype(np.float32)
            pedacos = np.zeros_like(tela)
            cobre, beira, sombra = (np.zeros((ALTURA, LARGURA), np.float32) for _ in range(3))
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            for sinal in (1, -1):
                gira = math.radians(-7 * sinal * abre)
                c, s = math.cos(gira), math.sin(gira)
                # De que ponto do filme vem cada ponto da tela (x' = c x + s y + ...): ele passa das bordas dela, sem mostrar a beirada.
                foge_x, foge_y = mx + nx * 1500 * abre * sinal, my + ny * 1500 * abre * sinal
                volta = np.float64([[c, s, mx - c * foge_x - s * foge_y], [-s, c, my + s * foge_x - c * foge_y]])
                de_x, de_y, longe = (float(v) * sinal for v in volta[0] * nx + volta[1] * ny)
                do_corte = self.xx * de_x + self.yy * de_y + (longe - (x0 * nx + y0 * ny) * sinal)
                a = np.clip(do_corte - 6.5, 0, 1)
                metade = cv2.warpAffine(filme, volta, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                        borderMode=cv2.BORDER_REFLECT)
                pedacos += metade.astype(np.float32) * a[..., None]
                cobre = np.maximum(cobre, a)
                # A beira do plástico cortado pega a luz e faz uma sombra fina no vídeo.
                fio = np.exp(-((do_corte - 9) / 5.0) ** 2) + 0.35 * np.exp(-np.clip(do_corte, 0, None) / 46) * (do_corte > 0)
                beira = np.maximum(beira, fio * a)
                sombra = np.maximum(sombra, np.exp(-np.clip(-do_corte, 0, None) / 40) * (do_corte <= 0) * min(1.0, (1 - abre) * 3))
            tela *= (1 - 0.5 * sombra)[..., None]
            tela = tela * (1 - cobre[..., None]) + pedacos + (beira * 150 * min(1.0, (1 - abre) * 2.5))[..., None]
        else:
            tela = filme.astype(np.float32)
        if abre < 0.34:
            # A ponta de luz que corre pela linha e o risco dourado que ela deixa.
            ponta = -60 + (self.comprido + 160) * lamina
            onde = np.nonzero(np.abs(lado) < 250)                           # longe da linha, a luz dela não chega
            lado, ao_longo = lado[onde], ao_longo[onde]
            atras, passou = np.clip(ponta - ao_longo, 0, None), ao_longo <= ponta
            risco = np.exp(-(lado / 2.6) ** 2 - atras / 900) * passou
            halo = np.exp(-(lado / 20) ** 2 - atras / 420) * passou * 0.5
            ate_a_ponta = (ao_longo - ponta) ** 2
            faisca = np.exp(-(ate_a_ponta + (lado * 1.6) ** 2) / 900) + 0.45 * np.exp(-(ate_a_ponta + lado ** 2) / 11025)
            tela[onde] += (risco[:, None] * np.float32([255, 240, 205]) + halo[:, None] * np.float32([255, 196, 96])
                           + faisca[:, None] * np.float32([255, 236, 190])) * (1 - abre * 3)
        return tela
