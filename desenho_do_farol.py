"""
O farol da cena da frase do começo (desenho_da_cena.FAROL), para o que é de moto ou de carro: uma moto parada na garagem, à noite, ou a
frente de um carro antigo, com a frase em dourado em cima. No fim da frase, a lanterninha do farol acende; na revelação, o relé estala, o
farol liga, e a luz dele cresce até encher a tela, com o vídeo dentro dela.

O clarão é um só e começa do tamanho do farol, para a tela não piscar. A garagem e a luz ficam prontas uma vez; a cada quadro, só a força
e o tamanho dela mudam. Nasceu no vídeo dos dois capacetes, do Claude, e entrou aqui pelo pedido do Rafael de 27/12/2026: DECISOES.md,
Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 0.90                        # s, como em desenho_da_cena
# As medidas daqui para baixo são as da tela menor, 720x1280: o farol fica à direita da seta e acima do cartão do app.
CENTRO, VIDRO, ARO = (376.0, 640.0), 99.0, 118.0
CANTO, MACIO = 748.0, 150.0             # do farol até o canto mais longe da tela, e a beira macia da luz que cresce
PAREDE, CHAO, CHAO_EM = (46, 53, 64), (17, 19, 23), 930.0
CROMO, METAL = (206, 214, 226), (10, 11, 13)
QUENTE, AMBAR = (255, 238, 204), (255, 176, 84)
LANTERNINHA_EM = 0.50                   # s antes da revelação
CRESCE_EM, APROXIMA = 0.15, 0.55        # a parte da revelação em que a luz começa a crescer, e quanto a câmera chega perto dela


def _cor(tom):
    return np.array(tom, np.float32)


def acende(dt):
    """A força do farol dt segundos depois de o relé estalar: ele liga, falha um instante, como todo farol, e firma."""
    if dt <= 0:
        return 0.0
    if dt < 0.04:
        return 0.75 * dt / 0.04
    if dt < 0.09:
        return 0.75 - 0.40 * (dt - 0.04) / 0.05
    return 1.0 - 0.65 * math.exp(-(dt - 0.09) / 0.035)


class Farol:
    """O farol de uma cena que se revela em `revela`; carro: o da frente de um carro, no lugar do da moto."""

    def __init__(self, revela, carro=False):
        self.revela, self.carro = revela, carro
        self.y, self.x = (np.arange(n, dtype=np.float32) / E for n in (ALTURA, LARGURA))
        do_lado, de_cima = self.x[None] - CENTRO[0], self.y[:, None] - CENTRO[1]
        self.longe, self.vira = np.hypot(do_lado, de_cima), np.arctan2(de_cima, do_lado)
        self.vidro = base.curva(VIDRO + 0.7, VIDRO - 0.7, self.longe)
        self.garagem = self._o_farol_apagado(self._a_garagem())
        self.luz, self.fraca = self._a_luz(), self._a_lanterninha()

    def _para(self, lado, larga):
        """1 na direção deste ângulo (radianos) em volta do farol, com as beiras macias."""
        return np.exp(-(((self.vira - lado + math.pi) % (2 * math.pi) - math.pi) / larga) ** 2)

    def _a_garagem(self):
        """A parede de cimento, o chão e, na frente dela, a moto ou o carro."""
        x, y = self.x[None], self.y[:, None]
        claro = 0.34 + 0.66 * np.exp(-((x - 360) / 360) ** 2 - ((y - 400) / 430) ** 2)
        sorte = np.random.default_rng(5)
        manchas = cv2.resize(sorte.normal(0, 1, (32, 18)).astype(np.float32), (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC)
        cor = (claro * (1 + 0.07 * manchas))[..., None] * _cor(PAREDE)
        chao = base.curva(CHAO_EM - 5, CHAO_EM + 9, y)[..., None]
        cor = (cor * (1 - chao) + chao * _cor(CHAO) * (0.6 + 0.4 * claro[..., None])).astype(np.float32)
        return (self._o_carro if self.carro else self._a_moto)(cor, claro)

    def _a_moto(self, cor, claro):
        """O contorno da moto, só com o fio de luz em cima: o guidão, os punhos, os garfos, o para-lama e o pneu."""
        x, y = self.x[None], self.y[:, None]

        def tubo(pontos, grosso, sobe=0.30, luz=0.42):
            """Um tubo escuro, com o fio de luz da garagem no alto dele."""
            em_px = [np.round(np.array(pontos, np.float32) * E * 16).astype(np.int32)]
            mais_alto = [np.round((np.array(pontos, np.float32) - (0, grosso * sobe)) * E * 16).astype(np.int32)]
            escuro, fio = np.zeros((ALTURA, LARGURA), np.uint8), np.zeros((ALTURA, LARGURA), np.uint8)
            cv2.polylines(escuro, em_px, False, 255, round(grosso * E), cv2.LINE_AA, 4)
            cv2.polylines(fio, mais_alto, False, 255, max(1, round(grosso * E * 0.13)), cv2.LINE_AA, 4)
            cobre = escuro.astype(np.float32)[..., None] / 255
            brilho = cv2.GaussianBlur(fio, (0, 0), 1.1 * E).astype(np.float32)[..., None] / 255 * cobre * claro[..., None]
            cor[:] = cor * (1 - cobre) + _cor(METAL) * cobre + brilho * luz * _cor(CROMO)

        def em_pe(centro, larga, alto, baixo, forca):
            """Uma peça em pé (o garfo, o pneu, o para-lama), com a luz da garagem de um lado e do outro."""
            tubo([(centro, alto), (centro, baixo)], larga, 0.0, 0.0)
            dentro = base.curva(alto, alto + 40, y) * base.curva(baixo, baixo - 30, y)
            fio = np.exp(-((x - centro + 0.30 * larga) / 1.7) ** 2) + 0.35 * np.exp(-((x - centro - 0.34 * larga) / 1.5) ** 2)
            cor[:] = cor + (fio * dentro * forca * (0.4 + 0.6 * claro))[..., None] * _cor(CROMO)

        cx, cy = CENTRO
        cor[:] = cor * (1 - 0.7 * np.exp(-((x - cx) / 120) ** 2 - ((y - 1112) / 14) ** 2))[..., None]        # a sombra dela no chão
        em_pe(cx, 56, cy + 170, 1096, 0.05)
        tubo([(cx - 84, 1000), (cx + 84, 1000)], 16, 0.30, 0.10)
        em_pe(cx, 74, cy + 160, cy + 232, 0.10)
        for lado in (-1, 1):
            em_pe(cx + lado * 84, 27, cy - 90, 1012, 0.24)
        guidao = [(cx + a, cy - 146 - 34 * (abs(a) / 210) ** 2.4) for a in np.linspace(-214, 214, 41)]
        tubo(guidao, 14)
        for ponta in (guidao[:7], guidao[-7:]):
            tubo(ponta, 24, 0.33, 0.30)
        tubo([(cx - 62, cy - 104), (cx + 62, cy - 104)], 44, 0.42, 0.22)       # a mesa do guidão, atrás do farol
        return cor

    def _o_carro(self, cor, claro):
        """A frente de um carro antigo, de perto: o para-lama em volta do farol, a grade e o para-choque cromado."""
        x, y = self.x[None], self.y[:, None]
        alto = 470 + 92 * np.abs((x - 398) / 330) ** 2.2
        desce = y - alto
        no_meio = 0.25 + 0.75 * np.exp(-((x - 330) / 230) ** 2)
        tinta = 0.045 + (0.17 * np.exp(-((desce - 20) / 13) ** 2) + 0.30 * np.exp(-((desce - 1.6) / 1.5) ** 2)) * no_meio
        tinta = tinta + 0.05 * np.exp(-((desce - 88) / 52) ** 2) * no_meio
        lata = (base.curva(-0.8, 0.8, desce) * base.curva(CHAO_EM + 24, CHAO_EM - 6, y))[..., None]
        cor = cor * (1 - lata) + (1.30 * lata * tinta[..., None]) * _cor(CROMO)
        # A grade, à esquerda do farol, com as barras deitadas.
        grade = (base.curva(222, 219, x) * base.curva(588, 591, y) * base.curva(762, 759, y))[..., None]
        barras = 0.02 + 0.17 * (0.5 + 0.5 * np.cos((y - 600) * 2 * math.pi / 21)) ** 7 * (0.3 + 0.7 * no_meio)
        cor = cor * (1 - grade) + grade * barras[..., None] * _cor(CROMO)
        moldura = (np.exp(-((x - 222) / 1.8) ** 2) * base.curva(586, 592, y) * base.curva(764, 758, y)
                   + (np.exp(-((y - 588) / 1.8) ** 2) + np.exp(-((y - 762) / 1.8) ** 2)) * base.curva(224, 220, x))
        cor = cor + (moldura * 0.22 * no_meio)[..., None] * _cor(CROMO)
        v = (y - 800) / 62
        choque = (base.curva(-0.02, 0.02, v) * base.curva(1.02, 0.98, v))[..., None]
        cromado = 0.05 + sum(forca * np.exp(-((v - onde) / larga) ** 2) for onde, larga, forca in
                             ((0.20, 0.07, 0.46), (0.40, 0.12, 0.14), (0.90, 0.05, 0.12)))
        cor = cor * (1 - choque) + choque * (cromado * (0.35 + 0.65 * no_meio))[..., None] * _cor(CROMO)
        return cor.astype(np.float32)

    def _o_farol_apagado(self, cor):
        """O farol redondo na garagem: a sombra em volta, o aro cromado, o refletor com os frisos do vidro, a lâmpada e o reflexo dela."""
        do_lado, de_cima, longe = self.x[None] - CENTRO[0], self.y[:, None] - CENTRO[1], self.longe
        cor = cor * (1 - 0.62 * np.exp(-np.maximum(longe - ARO, 0) / 16))[..., None]
        no_aro = (longe - (ARO + VIDRO) / 2) / ((ARO - VIDRO) / 2)
        aro = base.curva(ARO + 0.7, ARO - 0.7, longe)
        cromado = 0.10 + 0.86 * self._para(-2.25, 0.42) + 0.40 * self._para(0.85, 0.34) + 0.30 * self._para(-0.70, 0.13)
        cromado = cromado * (1 - 0.75 * np.abs(no_aro) ** 2.4) + 0.10 * np.exp(-((no_aro + 0.55) / 0.16) ** 2)
        cor = cor * (1 - aro)[..., None] + (aro * cromado)[..., None] * _cor(CROMO)
        q = longe / VIDRO
        frisos = 1 + 0.20 * np.cos(do_lado * 2 * math.pi / 8.6) * base.curva(0.16, 0.34, q)
        fundo = (0.10 + 0.15 * q ** 2 + 0.10 * np.exp(-((de_cima + 46) / 20) ** 2)) * frisos
        fundo = fundo * (1 - 0.60 * np.exp(-((q - 0.20) / 0.05) ** 2)) + 0.13 * np.exp(-(q / 0.10) ** 2)
        janela = np.exp(-((longe - 0.80 * VIDRO) / 6.5) ** 2) * self._para(-2.30, 0.50)
        janela = janela + 0.35 * np.exp(-((longe - 0.86 * VIDRO) / 3) ** 2) * self._para(0.80, 0.40)
        apagado = (1.25 * fundo + 0.50 * janela)[..., None] * _cor(CROMO)
        return (cor * (1 - self.vidro[..., None]) + apagado * self.vidro[..., None]).astype(np.float32)

    def _a_luz(self):
        """O que o farol aceso soma à garagem: o vidro cheio de luz, os halos, os riscos da lente e a mancha dela no chão."""
        do_lado, de_cima, longe = self.x[None] - CENTRO[0], self.y[:, None] - CENTRO[1], self.longe
        frisos = 1 + 0.10 * np.cos(do_lado * 2 * math.pi / 8.6)
        luz = (self.vidro * frisos * (1.62 - 0.62 * (longe / VIDRO) ** 2))[..., None] * _cor(QUENTE)
        perto = 0.66 * np.exp(-np.maximum(longe - VIDRO * 0.9, 0) / 44) + 0.24 * np.exp(-longe / 210)
        luz += (perto * (1 - 0.6 * self.vidro))[..., None] * _cor(AMBAR) * 1.05
        riscos = np.exp(-(de_cima / 2.6) ** 2) * np.exp(-np.abs(do_lado) / 150) * 0.85
        for lado in (math.pi / 2, -math.pi / 2, 0.62, math.pi - 0.62, -0.62, 0.62 - math.pi):
            forca = 0.30 if abs(lado) == math.pi / 2 else 0.22
            riscos += self._para(lado, 0.016) * np.exp(-np.maximum(longe - ARO, 0) / 80) * forca * (longe > VIDRO)
        luz += riscos[..., None] * _cor(QUENTE)
        chao = base.curva(CHAO_EM - 5, CHAO_EM + 9, self.y[:, None]) * np.exp(-(do_lado / 250) ** 2 - ((self.y[:, None] - 1040) / 130) ** 2)
        return (luz + (0.42 * chao)[..., None] * _cor(AMBAR)).astype(np.float32)

    def _a_lanterninha(self):
        """A luz fraca que acende antes: a lâmpada pequena, embaixo da grande, e o refletor um pouco dourado."""
        do_lado, de_cima = self.x[None] - CENTRO[0], self.y[:, None] - CENTRO[1] - 48
        longe = np.hypot(do_lado, de_cima)
        luz = 1.15 * np.exp(-(longe / 9) ** 2) + self.vidro * (0.46 * np.exp(-longe / 26) + 0.10) + 0.10 * np.exp(-longe / 70)
        return (luz[..., None] * _cor(AMBAR)).astype(np.float32)

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo; escrever(quadro): põe a frase no quadro (uint8)."""
        dt = t - self.revela
        forca, p = acende(dt), min(1.0, max(0.0, dt / REVELACAO))
        fraca = float(base.curva(-LANTERNINHA_EM, -LANTERNINHA_EM + 0.10, dt)) * (1 - min(1.0, forca))
        garagem = self.garagem * (1 + 0.30 * forca) + self.fraca * fraca + self.luz * forca
        garagem = np.clip(garagem, 0, 255).astype(np.uint8)
        escrever(garagem)
        cresce = float(base.curva(CRESCE_EM, 1.0, p)) ** 1.25
        if cresce <= 0:
            return garagem.astype(np.float32)
        perto = 1 + APROXIMA * cresce
        anda = np.float32([[perto, 0, E * CENTRO[0] * (1 - perto)], [0, perto, E * CENTRO[1] * (1 - perto)]])
        garagem = cv2.warpAffine(garagem, anda, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        raio = VIDRO + (CANTO + MACIO - VIDRO) * cresce
        beira = min(MACIO, 24 + raio * 0.45)
        dentro = base.curva(raio, raio - beira, self.longe)[..., None]
        # A luz chega cheia no tamanho do farol e já é o vídeo quando passa dele: o clarão nunca ocupa a tela.
        claro = 1 - float(base.curva(CRESCE_EM, 0.82, p))
        video = base.mais_claro(imagem.astype(np.float32), 1 + 1.2 * claro)
        video = video + (_cor(QUENTE) * 1.06 - video) * claro ** 1.5
        em_volta = np.exp(-np.maximum(self.longe - raio + beira, 0) / 120) * 0.85 * (1 - cresce)
        return (garagem + em_volta[..., None] * _cor(AMBAR)) * (1 - dentro) + video * dentro
