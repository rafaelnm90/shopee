"""
A viseira da cena da frase do começo (desenho_da_cena.VISEIRA), para o que é de moto: a viseira escura do capacete vista por dentro, com a
estrada da noite passando (os postes, as faixas do asfalto e a lanterna do carro da frente) e a frase em dourado nela. Ela sobe, prendendo
um pouco em cada dente da trava, leva a frase e deixa o vídeo.

A viseira é um pedaço de cilindro que gira para cima: a beirada de baixo faz um arco quando sobe, e a frase se achata com ela. O vídeo, do
outro lado, aparece bem escuro, como numa fumê. O vidro fica pronto uma vez; a cada quadro, só as luzes da estrada andam, feitas num terço
do tamanho e aumentadas. Nasceu no vídeo de um capacete, do Claude. Decisão dele pela P449 1 (26/12/2026): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.0                         # s, como em desenho_da_cena
DENTES = 6                              # os da trava, em que ela prende um pouco
# As medidas daqui para baixo são as da tela menor, 720x1280.
RAIO, EIXO = 1147.0, 660.0              # o do cilindro e a altura do eixo dele
FECHADA, ABERTA = 1383.0, -287.0        # o y da beirada de baixo, com ela parada e lá em cima
ARCO, ARCO_ABERTA = 47.0, 220.0         # quanto o meio da beirada desce, com ela fechada, e quanto sobe, com ela aberta
HORIZONTE = (371.0, 657.0)              # para onde a estrada vai
VIDRO, CEU, CHAO = (19, 23, 28), (42, 52, 64), (7, 7, 8)
ATRAVESSA = (0.085, 0.092, 0.104)       # quanto do vídeo passa pelo vidro
POSTE, FAIXA, LANTERNA = (255, 190, 112), (206, 204, 190), (255, 44, 30)
# Os brilhos compridos da curva: (o x, a largura, a força, quanto entorta, de que y até que y).
BRILHOS = ((603, 20, 0.62, -0.00020, 40, 833), (638, 5.3, 0.80, -0.00020, 80, 753), (80, 10.7, 0.26, 0.00024, 120, 1000))
VELOCIDADE, ENTRE_POSTES, ENTRE_FAIXAS = 5.6, 2.35, 1.25


def _cor(tom):
    return np.array(tom, np.float32)


def _angulo(y):
    return np.arcsin(np.clip((EIXO - y) / RAIO, -0.999, 0.999))


class Viseira:
    """A viseira de uma cena que se revela em `revela`; quadro: o 1º do vídeo, que se vê escuro por ela."""

    def __init__(self, revela, quadro):
        self.revela = revela
        self.y, self.x = (np.arange(n, dtype=np.float32) / E for n in (ALTURA, LARGURA))
        self.vidro = self._o_vidro(quadro)
        self.fechado = self._quanto_subiu(FECHADA)
        self.anda = self._quanto_subiu(ABERTA) - self.fechado

    @staticmethod
    def _quanto_subiu(y):
        return float(_angulo(y))

    def _o_vidro(self, quadro):
        """O que não muda: o vidro com o céu e o chão da noite, as casas do horizonte, os brilhos da curva, os riscos do uso e o vídeo."""
        x, y = self.x[None], self.y[:, None]
        casas = 6 * np.sin(x / 41 + 1.2) + 4 * np.sin(x / 15) + 8.7 * np.sign(np.sin(x / 65 + 0.4))
        casas = cv2.GaussianBlur(casas.astype(np.float32), (0, 0), 2 * E)
        linha = HORIZONTE[1] - 15 + 35 * ((x - HORIZONTE[0]) / 360) ** 2 - np.maximum(casas, 0)
        cor = _cor(VIDRO) + (base.curva(720, -173, y) * (1 - 0.80 * base.curva(-6.7, 10.7, y - linha)))[..., None] * _cor(CEU)
        cor = cor + base.curva(673, 1000, y)[..., None] * _cor(CHAO)
        cor = cor * (1 + 0.55 * np.clip(np.abs(x / 360 - 1), 0, 1) ** 2.4)[..., None]
        pequeno = cv2.GaussianBlur(cv2.resize(quadro, (LARGURA // 6, ALTURA // 6), interpolation=cv2.INTER_AREA), (0, 0), 1.0)
        cor = cor + cv2.resize(pequeno, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR).astype(np.float32) * _cor(ATRAVESSA)
        brilho = np.zeros((ALTURA, LARGURA), np.float32)
        for onde, larga, forca, entorta, alto, baixo in BRILHOS:
            pontas = base.curva(alto - 107, alto + 173, y) * base.curva(baixo + 220, baixo - 173, y)
            brilho += np.exp(-((x - onde - entorta * (y - 427) ** 2) / larga) ** 2) * pontas * forca
        sorte, riscos = np.random.default_rng(3), np.zeros((ALTURA, LARGURA), np.float32)
        for _ in range(46):
            a, b, vira, longo = sorte.uniform(333, 720) * E, sorte.uniform(80, 867) * E, sorte.normal(0.25, 0.5), sorte.uniform(11, 40) * E
            cv2.line(riscos, (int(a), int(b)), (int(a + longo * math.cos(vira)), int(b + longo * math.sin(vira))),
                     float(sorte.uniform(0.25, 0.9)), 1, cv2.LINE_AA)
        return (cor + brilho[..., None] * _cor((93, 103, 114)) + (riscos * (0.10 + brilho))[..., None] * 120).astype(np.float32)

    @staticmethod
    def _a_estrada(t):
        """As luzes que passam: os postes que vêm do fundo para os lados, as faixas do asfalto e a lanterna do carro da frente."""
        alta, larga, k = round(ALTURA / 3), round(LARGURA / 3), 3 / E
        luz = np.zeros((alta, larga, 3), np.float32)

        def ponto(x, y, raio, cor, forca, comprido=1.0):
            x, y, raio = x / k, y / k, max(raio / k, 0.6)
            longe = int(raio * 3.2 * max(comprido, 1)) + 2
            a, b, c, d = max(0, int(x) - longe), min(larga, int(x) + longe + 1), max(0, int(y) - longe), min(alta, int(y) + longe + 1)
            if b > a and d > c:
                em_y, em_x = np.mgrid[c:d, a:b].astype(np.float32)
                quanto = ((em_x - x) / raio) ** 2 + ((em_y - y) / (raio * comprido)) ** 2
                luz[c:d, a:b] += ((np.exp(-quanto) + 0.24 * np.clip(np.exp(-quanto / 6.5) - 0.20, 0, None)) * forca)[..., None] * _cor(cor)

        fundo_x, fundo_y = HORIZONTE
        for lado in (-1, 1):
            for i in range(9):
                longe = (i * ENTRE_POSTES + (0.9 if lado > 0 else 0.0) - VELOCIDADE * t) % (9 * ENTRE_POSTES) + 0.42
                ponto(fundo_x + lado * 220 / longe, fundo_y - 20 - 373 / longe, 17.3 / longe + 2, POSTE,
                      1.05 * float(base.curva(9 * ENTRE_POSTES, 6 * ENTRE_POSTES, longe)), 1 + 0.5 / longe)
            ponto(fundo_x + 41 + lado * (8.7 + math.sin(t * 1.7)), fundo_y + 17, 3.3, LANTERNA, 0.9)
        for i in range(8):
            longe = (i * ENTRE_FAIXAS - VELOCIDADE * t) % (8 * ENTRE_FAIXAS) + 0.40
            for mais in np.linspace(0, 0.34, 7):
                y = fundo_y + 9 + 143 / (longe + mais)
                if y < ALTURA / E + 40:
                    ponto(fundo_x - 6.7 / (longe + mais), y, 8 / (longe + mais) + 1, FAIXA, 0.16, 0.8)
        return cv2.resize(luz * 0.84, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)

    def quanto_abriu(self, t):
        """0 fechada, 1 aberta: sai rápido, prende um pouco em cada dente da trava e chega macia."""
        p = min(1.0, max(0.0, (t - self.revela) / REVELACAO))
        if p <= 0 or p >= 1:
            return float(p >= 1)
        abriu = 1 - (1 - p) ** 2.2 if p > 0.12 else (1 - 0.88 ** 2.2) * (p / 0.12) ** 1.6
        return abriu + 0.011 * math.sin(abriu * 2 * math.pi * DENTES)

    def beirada(self, t):
        """O y da beirada de baixo em cada x do vídeo: quase reta com ela fechada, em arco, com o meio mais alto, quando sobe."""
        abriu = self.quanto_abriu(t)
        no_meio = EIXO - RAIO * math.sin(self.fechado + self.anda * abriu)
        return no_meio + (ARCO - ARCO_ABERTA * float(base.curva(0.05, 0.75, abriu))) * (1 - ((self.x - 360) / 413) ** 2)

    def _com_a_frase(self, vidro, escrever, abriu):
        """O vidro (float) com a frase colada nele, que sobe e se achata com ele. escrever(quadro): põe a frase no quadro (uint8)."""
        if abriu <= 0:
            pronto = np.clip(vidro, 0, 255).astype(np.uint8)
            escrever(pronto)
            return pronto.astype(np.float32)
        # Escrita no preto e no branco: a diferença diz quanto do vidro passa por ela.
        no_preto, no_branco = (np.full((ALTURA, LARGURA, 3), tom, np.uint8) for tom in (0, 255))
        escrever(no_preto)
        escrever(no_branco)
        de_y = E * (EIXO - RAIO * np.sin(_angulo(self.y) - self.anda * abriu))
        de_y = np.repeat(de_y.astype(np.float32)[:, None], LARGURA, 1)
        de_x = np.repeat(np.arange(LARGURA, dtype=np.float32)[None], ALTURA, 0)
        no_preto, no_branco = (cv2.remap(quadro, de_x, de_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(tom,) * 3)
                               .astype(np.float32) for quadro, tom in ((no_preto, 0), (no_branco, 255)))
        return vidro * ((no_branco - no_preto) / 255) + no_preto

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo."""
        abriu = self.quanto_abriu(t)
        vidro = self._com_a_frase(self.vidro + self._a_estrada(t) * (1 - 0.35 * float(base.curva(0.2, 1.0, abriu))), escrever, abriu)
        if abriu <= 0:
            return vidro
        # Os olhos vinham do escuro: o vídeo chega um pouco claro e assenta, sem apagar o detalhe do produto branco.
        video = base.mais_claro(imagem.astype(np.float32), 1 + 0.36 * (1 - float(base.curva(0.25, 1.0, (t - self.revela) / REVELACAO))))
        acima = E * (self.beirada(t)[None] - self.y[:, None])            # px do vídeo, da beirada para cima
        # A grossura da beirada pega a luz, com um fio escuro em cima, e a viseira deixa uma sombra no vídeo logo embaixo dela.
        luz = np.exp(-((acima - 5) / 4.2) ** 2) * (96 + 60 * np.exp(-((self.x[None] - 467) / 173) ** 2))
        vidro = (vidro + luz[..., None] * _cor((0.86, 0.96, 1.06))) * (1 - 0.55 * np.exp(-((acima - 17) / 6) ** 2))[..., None]
        sombra = 1 - 0.34 * np.exp(np.minimum(acima, 0) / 46) * (acima < 0) * min(1.0, abriu * 6)
        cobre = np.clip(acima / 1.6 + 0.5, 0, 1)[..., None]
        return video * sombra[..., None] * (1 - cobre) + vidro * cobre
