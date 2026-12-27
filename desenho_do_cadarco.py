"""
O laço do tênis da cena da frase do começo (desenho_da_cena.CADARCO): o cadarço branco atravessa a tela, amarrado num laço embaixo da
frase, com o vídeo no escuro atrás. Quando ela acaba, as pontas são puxadas, as voltas encolhem, o nó cede, e as duas metades do cadarço
fogem para os lados enquanto a luz acende.

Só no calçado de amarrar (cena_da_frase.de_amarrar). Nasceu num vídeo que o Claude editou em 24/12/2026 e veio para o robô com o pedido do
Rafael de 27/12: DECISOES.md, Trabalho com o Claude.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 0.95                        # s, como em desenho_da_cena
PUXA = 0.44                             # s da revelação em que as pontas são puxadas, até o nó ceder
FOGE = 0.42                             # s em que as metades saem da tela
CLARO = 0.17                            # a luz que fica no vídeo atrás do laço
# Em px do vídeo (1080x1920):
NO = (552, 858)                         # o nó: embaixo da frase, e as pontas acabam acima da seta vermelha e ao lado dela
FAIXA = (560, 1380)                     # as linhas da tela em que o cadarço vive
GROSSO = 46.0                           # a largura do cadarço
TOM, PONTEIRA = (246, 243, 236), (214, 206, 196)


def _curva(p, pontos=160):
    p = np.asarray(p, np.float32)
    t = np.linspace(0, 1, pontos, dtype=np.float32)[:, None]
    return (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t ** 2 * p[2] + t ** 3 * p[3]


def _juntas(*partes):
    return np.concatenate([partes[0]] + [parte[1:] for parte in partes[1:]])


def _fita(tela, caminho, larga=GROSSO, comeca=0.0, ponta=False):
    """Um pedaço do cadarço (a trama e, na ponta, a ponteira) pelo caminho, com a sombra no que está embaixo. tela: cor x alfa e alfa."""
    c = np.asarray(caminho, np.float32)
    s = np.concatenate([[0], np.cumsum(np.hypot(*(np.diff(c, axis=0).T)))])
    u = np.linspace(0, s[-1], max(int(s[-1]), 2)).astype(np.float32)          # pontos à mesma distância: a trama não estica
    c = np.stack([np.interp(u, s, c[:, 0]), np.interp(u, s, c[:, 1]) - FAIXA[0]], 1).astype(np.float32)
    h, w = tela.shape[:2]
    meia = larga / 2
    x0, y0 = np.floor(c.min(0) - meia - 32).astype(int)
    x1, y1 = np.ceil(c.max(0) + meia + 32).astype(int)
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    reta = np.gradient(c, axis=0)
    reta /= np.maximum(np.hypot(reta[:, 0], reta[:, 1]), 1e-6)[:, None]
    # O ponto do caminho mais perto de cada ponto da tela.
    fundo = np.full((y1 - y0, x1 - x0), 255, np.uint8)
    ix, iy = np.round(c[:, 0] - x0).astype(int), np.round(c[:, 1] - y0).astype(int)
    dentro = (ix >= 0) & (iy >= 0) & (ix < x1 - x0) & (iy < y1 - y0)
    if not dentro.any():
        return
    fundo[iy[dentro], ix[dentro]] = 0
    _longe, rotulo = cv2.distanceTransformWithLabels(fundo, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    de_qual = np.zeros(rotulo.max() + 1, np.int32)
    de_qual[rotulo[iy[dentro], ix[dentro]]] = np.nonzero(dentro)[0]
    i = de_qual[rotulo]
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy, rx, ry = xx - c[i, 0], yy - c[i, 1], reta[i, 0], reta[i, 1]
    ao_longo, ao_lado = dx * rx + dy * ry, dy * rx - dx * ry
    no_comprido = u[i] + ao_longo + comeca
    v = np.clip(ao_lado / meia, -1, 1)
    # Fora das pontas, a distância é até a reta do caminho: o ponto mais perto dele é um pixel inteiro, e a beira sairia serrilhada.
    longe = np.where(np.abs(ao_longo) < 2.5, np.abs(ao_lado), np.hypot(dx, dy))
    cobre = np.clip(meia - longe + 0.5, 0, 1)
    beira = np.abs(v)
    trama = 0.5 + 0.5 * np.cos(2 * np.pi * (no_comprido / 13.0 + beira * 1.15 * np.sign(v) + 0.25 * np.sign(v)))
    fios = 0.5 + 0.5 * np.cos(2 * np.pi * (v * 5.5))
    rolo = np.sqrt(np.clip(1 - (beira * 0.94) ** 2, 0, 1))
    luz = (0.50 + 0.42 * rolo - 0.07 * v) * (0.80 + 0.20 * trama ** 0.8) * (0.95 + 0.05 * fios)
    luz *= 1 - 0.35 * np.clip((beira - 0.86) / 0.14, 0, 1)
    cor = np.clip(np.array(TOM, np.float32) * luz[..., None] * 1.05, 0, 255)
    if ponta:
        p = np.clip((46 - np.abs(no_comprido - comeca - u[-1])) / 3, 0, 1)[..., None]
        lisa = np.array(PONTEIRA, np.float32) * (0.55 + 0.5 * rolo)[..., None] + 150 * np.exp(-((v + 0.42) / 0.12) ** 2)[..., None]
        cor = cor * (1 - p) + np.clip(lisa, 0, 255) * p
    alvo = tela[y0:y1, x0:x1]
    desce = np.float32([[1, 0, 6], [0, 1, 13]])
    sombra = cv2.GaussianBlur(cv2.warpAffine(cobre.astype(np.float32), desce, (x1 - x0, y1 - y0)), (0, 0), 7) * 0.55
    alvo[..., :3] *= (1 - sombra)[..., None]
    alvo[..., 3] = np.maximum(alvo[..., 3], sombra)
    alvo[..., :3] = alvo[..., :3] * (1 - cobre[..., None]) + cor * cobre[..., None]
    alvo[..., 3] = alvo[..., 3] * (1 - cobre) + cobre


class Cadarco:
    """A abertura inteira."""

    def __init__(self, revela):
        self.revela = revela

    def _laco(self, t):
        """O cadarço no segundo t, na FAIXA: a cor já vezes o alfa, e o alfa."""
        tela = np.zeros((FAIXA[1] - FAIXA[0], LARGURA, 4), np.float32)
        q = t - self.revela
        p = base.suave(q / PUXA)                                    # as pontas puxadas: as voltas encolhem
        foge = min(max((q - PUXA) / FOGE, 0.0), 1.0)
        vivo = math.sin(t * 2.6) * 5 * (1 - p)                      # ele respira antes do puxão
        x, y = NO[0], NO[1] + 6 * p
        no = lambda ao_lado, abaixo: (x + ao_lado, y + abaixo)
        if foge <= 0:
            volta, pe = 1 - p, 1 + 0.55 * p
            _fita(tela, _curva([(-90, y - 42 - 6 * p), (150, y + 4 - 26 * p + vivo), (360, y - 4), no(-8, 0)]))
            _fita(tela, _curva([(1170, y - 50 - 6 * p), (930, y + 4 - 30 * p - vivo), (740, y - 6), no(8, 0)])[::-1], comeca=7)
            _fita(tela, _curva([no(-6, 8), no(-46 * pe, 110), no(-66 * pe - 6 * p, 190 + 20 * p),
                                no(-128 - 30 * p, 262 + 40 * p + vivo)]), comeca=3, ponta=True)
            _fita(tela, _curva([no(6, 8), no(58 * pe, 104), no(88 * pe + 60 * p, 206 + 20 * p),
                                no(178 + 230 * p, 278 + 40 * p - vivo)]), comeca=9, ponta=True)
            if volta > 0.04:
                a, b = 236 * volta + 14, 128 * volta + 8            # as duas voltas do laço: a largura e a altura
                fim = no(-a * 1.16, -b * 0.06 + vivo)
                _fita(tela, _juntas(_curva([no(-4, -4), no(-a * 0.62, -b * 1.35 + vivo), no(-a * 1.18, -b * 0.92), fim]),
                                    _curva([fim, no(-a * 1.12, b * 0.86), no(-a * 0.52, b * 0.70), no(-4, 8)])), comeca=5)
                fim = no(a * 1.20, -b * 0.10 - vivo)
                _fita(tela, _juntas(_curva([no(4, -4), no(a * 0.60, -b * 1.45 - vivo), no(a * 1.24, -b * 1.06), fim]),
                                    _curva([fim, no(a * 1.14, b * 0.80), no(a * 0.54, b * 0.66), no(4, 8)])), comeca=1)
            _fita(tela, _curva([no(-9, -21), no(14, -14), no(16, 14), no(-7, 23)]), larga=60, comeca=2)
        else:
            onda, anda = math.sin(foge * 5.2) * 70 * (1 - foge), 1330 * foge ** 1.55
            dobra = no(8 - anda * 0.94, 20 + 40 * foge)
            _fita(tela, _juntas(
                _curva([(-90 - anda, y - 54 - 40 * foge), (170 - anda, y - 22 - onda * 0.6), (430 - anda * 0.98, y + 2 + onda), dobra]),
                _curva([dobra, no(60 - anda * 0.93, 32 + 50 * foge), (520 - anda * 0.88, y + 242 - 120 * foge),
                        no(-158 - anda * 0.70, 302 - 230 * foge)])), ponta=True)
            dobra = no(-8 + anda * 0.94, 24 + 36 * foge)
            _fita(tela, _juntas(
                _curva([(1170 + anda, y - 62 - 30 * foge), (930 + anda, y - 32 + onda * 0.6), (680 + anda * 0.98, y - 2 - onda), dobra]),
                _curva([dobra, no(-58 + anda * 0.93, 40 + 46 * foge), (640 + anda * 0.88, y + 248 - 130 * foge),
                        no(408 + anda * 0.62, 318 - 265 * foge)])), comeca=7, ponta=True)
        return tela

    def no_tempo(self, imagem, escuro, escrever, t):
        """O quadro de t: imagem e escuro são o 1º quadro do vídeo, claro e no escuro, e escrever põe a frase num quadro."""
        q = t - self.revela
        acende = base.suave((q - PUXA + 0.04) / 0.34)               # a luz vem quando o nó cede
        tela = imagem.astype(np.float32)
        if acende < 1:
            tela = escuro * (1 - acende) + tela * acende
        some = base.suave((q - 0.10) / (PUXA - 0.04))
        if some < 1:
            sem = np.clip(tela, 0, 255).astype(np.uint8)
            com = sem.copy()
            escrever(com)
            tela = (com if some <= 0 else cv2.addWeighted(com, 1 - some, sem, some, 0)).astype(np.float32)
        if q < PUXA + FOGE:
            laco = self._laco(t)
            faixa = tela[FAIXA[0]:FAIXA[1]]
            faixa[:] = faixa * (1 - laco[..., 3:]) + laco[..., :3]
        return tela
