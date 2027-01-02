"""
A geladeira da cena da frase do começo (desenho_da_cena.GELADEIRA), só no que vai nela: o pote, a marmita, a garrafa de água, a jarra, a
forma de gelo e o organizador de geladeira. A frase fica na porta de uma geladeira antiga, esmaltada na cor do produto, com o puxador
cromado e o desenho de uma criança preso com um ímã. A borracha desgruda, a porta se abre para quem olha, a luz de dentro acende, a névoa
fria escorre, e a câmera entra: o vídeo está lá dentro.

É uma cena em três dimensões feita de planos (desenho_em_planos.py). No fundo da geladeira, o vídeo tem o lugar inteiro dele, e, no fim,
ele é a tela. Pedido do Rafael (01/01/2027, aberturas novas, à vontade): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base
from desenho_da_porta import _com_o_relevo
from desenho_em_planos import DA_TELA, FOCO, MEIO_X, MEIO_Y, na_camera, por

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.24                        # s, como em desenho_da_cena
MEIO_DA_FRASE, LARGA_DO_TEXTO = 560, 464                # a frase na porta, embaixo do desenho da criança e antes do puxador
# As medidas são as da tela menor, 720x1280; no mundo da cena, a origem fica no meio da tela, na frente do corpo da geladeira.
PORTA = (48, 250, 672, 1316)            # x0, y0, x1, y1 da porta fechada, na tela: o pé dela fica fora
CONGELADOR = (48, -420, 672, 232)       # a de cima
CANTO = 40.0                            # o raio dos cantos dela
GROSSA = 46.0                           # a grossura da porta
PAREDE = 36.0                           # da beirada da geladeira ao vão de dentro
FUNDURA = 250.0                         # do vão ao fundo
ANTES, DESCOLA = 0.16, 2.2              # quantos s antes da revelação a borracha desgruda, e quantos graus a porta anda nessa hora
ABERTA, ABRE_ATE = 112.0, 0.72          # graus em que ela para, e em que parte da revelação
PUXADOR = (641.0, 500.0, 300.0, 9.5, 30.0)      # o x do meio dele, o alto, o comprimento, a meia grossura e quanto sai da porta
ESMALTE, FUNDO_DA_COR = (28, 58, 98), 98.0      # a da porta sem a cor do produto, e quanto a dele escurece para o ouro aparecer
BRANCO = (226, 233, 238)                # o de dentro, na luz fria da lâmpada
COZINHA = (196, 186, 170)               # a parede atrás
NEVOA = (232, 240, 247)


def esmalte(cor):
    """A cor do produto como o esmalte fundo de uma geladeira antiga; sem cor (branco, preto), o azul."""
    if not cor or max(cor) - min(cor) < 0.22 * max(cor):
        return ESMALTE
    cor = np.array(cor, np.float32)
    cor = cor * (FUNDO_DA_COR / float(cor.max()))
    return tuple(np.round(cor + (float(cor.mean()) - cor) * 0.10))


def abriu(desde):
    """Quantos graus a porta já girou, `desde` s depois da revelação: a borracha segura, desgruda com um tranco, e ela vai."""
    solta = DESCOLA * float(base.curva(-ANTES, -ANTES + 0.07, desde))
    q = min(1.0, max(0.0, (desde + 0.05) / (ABRE_ATE * REVELACAO + 0.05)))
    return solta + (ABERTA - DESCOLA) * (1 - (1 - q ** 1.8) ** 2.2)


def _redonda(x, y, caixa, raio):
    """A distância de cada ponto à beirada da caixa de cantos redondos (px da tela menor): positiva dentro."""
    x0, y0, x1, y1 = caixa
    dx = np.abs(x - (x0 + x1) / 2) - ((x1 - x0) / 2 - raio)
    dy = np.abs(y - (y0 + y1) / 2) - ((y1 - y0) / 2 - raio)
    return raio - np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) - np.minimum(np.maximum(dx, dy), 0)


def _chapa(x, y, caixa, tom):
    """A chapa esmaltada de uma porta, abaulada, com os reflexos da janela da cozinha (float)."""
    x0, y0, x1, y1 = caixa
    d = _redonda(x, y, caixa, CANTO)
    luz, lustro = _com_o_relevo(15.0 * base.curva(0, 34, d) ** 0.6)
    u, v = (x - x0) / (x1 - x0), (y - y0) / (y1 - y0)
    # Abaulada: mais clara onde vira para a janela, à esquerda, e mais escura na beirada da direita.
    cheia = 0.86 + 0.34 * np.exp(-((u - 0.20) / 0.20) ** 2) - 0.30 * base.curva(0.62, 1.0, u) - 0.10 * v
    cor = np.float32(tom) * (luz * cheia)[..., None] + (lustro * 46)[..., None]
    # O risco claro e comprido que só o esmalte liso tem, e a janela refletida, torta, no alto.
    risco = np.exp(-((u - 0.075 - 0.012 * np.sin(v * 5)) / 0.013) ** 2) * base.curva(0.03, 0.12, v) * base.curva(1.02, 0.80, v)
    janela = base.curva(0, 0.012, u - 0.16 - 0.05 * v) * base.curva(0, 0.012, 0.47 - 0.05 * v - u) * (1 - 0.72 * v) * 0.5
    return cor + np.float32((255, 255, 255)) * (0.34 * risco + 0.055 * janela)[..., None], d


def _o_desenho_da_crianca():
    """O papel com a casa, o sol e a flor de giz de cera, preso com um ímã: (RGB, quanto cobre, a sombra), num quadro de 190x150."""
    alta, larga = round(150 * E), round(190 * E)
    papel, dentro = np.full((alta, larga, 3), 250, np.uint8), np.zeros((alta, larga), np.uint8)
    p = lambda *pontos: [np.round(np.float32(pontos) * E * 8).astype(np.int32)]
    cv2.fillPoly(dentro, p((30, 34), (160, 34), (160, 130), (30, 130)), 255, cv2.LINE_AA, 3)
    papel[...] = (250, 247, 238)
    giz = lambda cor, grossa, fecha, *pontos: cv2.polylines(papel, p(*pontos), fecha, cor, round(grossa * E), cv2.LINE_AA, 3)
    for k in range(7):                                                  # o telhado, riscado de giz
        giz((214, 78, 62), 2.6, False, (66 + 4.6 * k, 76 - 3.0 * k), (70 + 4.6 * k, 76), (94 + 0.5 * k, 76 - 3.0 * max(0, 6 - k) * 0.4))
    giz((206, 66, 54), 2.8, True, (62, 78), (88, 56), (114, 78))
    giz((72, 104, 176), 2.8, True, (68, 79), (108, 79), (107, 112), (69, 112))
    giz((150, 98, 52), 2.6, True, (83, 112), (83, 94), (94, 94), (94, 112))
    cv2.circle(papel, (round(138 * E), round(56 * E)), round(8.5 * E), (246, 190, 52), -1, cv2.LINE_AA)
    for k in range(9):
        a = 2 * math.pi * k / 9
        giz((244, 182, 44), 2.0, False, (138 + 11.5 * math.cos(a), 56 + 11.5 * math.sin(a)), (138 + 17 * math.cos(a), 56 + 17 * math.sin(a)))
    giz((92, 158, 78), 3.2, False, (38, 114), (58, 112), (86, 115), (118, 112), (152, 114))
    giz((92, 158, 78), 2.4, False, (134, 113), (134, 96))
    for k in range(5):
        a = 2 * math.pi * k / 5 - 0.3
        cv2.circle(papel, (round((134 + 5 * math.cos(a)) * E), round((92 + 5 * math.sin(a)) * E)), round(3.4 * E), (226, 104, 150), -1, cv2.LINE_AA)
    cv2.circle(papel, (round(134 * E), round(92 * E)), round(2.8 * E), (250, 206, 80), -1, cv2.LINE_AA)
    # O ímã redondo, com a luz da janela nele.
    y, x = np.mgrid[0:alta, 0:larga].astype(np.float32) / E
    longe = np.hypot(x - 95, y - 38)
    ima, claro = np.clip((9.5 - longe) * E + 0.5, 0, 1), np.exp(-(np.hypot(x - 92, y - 35) / 3.6) ** 2)
    cor = papel.astype(np.float32) * (0.90 + 0.10 * base.curva(30, 130, y))[..., None]
    cor = cor + (np.float32((232, 186, 70)) * (0.72 + 0.5 * claro)[..., None] + (claro * 60)[..., None] - cor) * ima[..., None]
    cobre = np.maximum(dentro.astype(np.float32) / 255, ima)
    return np.clip(cor, 0, 255), cobre


class Geladeira:
    """A geladeira que se abre no segundo `revela`; cor: a do produto (RGB)."""

    def __init__(self, revela, cor=None):
        self.revela, self.tom = revela, np.float32(esmalte(cor))
        x0, y0, x1, y1 = PORTA
        self.larga, self.alta = x1 - x0, y1 - y0
        self.da_dobradica = np.array([x0 - MEIO_X, MEIO_Y, 0.0])        # no alto do desenho, e não da porta: o desenho é o da tela
        # O vão de dentro, com o lugar do vídeo inteiro no fundo.
        self.meia = self.larga / 2 - PAREDE
        self.teto = MEIO_Y - y0 - PAREDE
        self.chao = self.teto - 2 * self.meia * ALTURA / LARGURA
        self.meio = (self.teto + self.chao) / 2
        self.longe = FOCO * 2 * self.meia / (LARGURA / E)               # a câmera lá dentro: o vídeo enche a tela
        self.corpo, self.frente, self.de_frente = self._as_chapas()
        self.puxador, self.do_puxador = self._o_puxador()
        self.lado, self.cima, self.baixo = self._por_dentro()
        self.fumaca = base.nuvens(23, 130 * E, LARGURA // 4, ALTURA // 2, 1.0)

    # --- As peças ---

    def _as_chapas(self):
        """(o corpo com a parede da cozinha e a porta do congelador; a frente da porta; a parte do desenho que ela cobre)."""
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) / E
        # A parede de azulejos, fora de foco, com a sombra da geladeira.
        junta = np.minimum(np.abs((y + 30) % 86 - 43), np.abs((x + 20) % 150 - 75) * 1.6)
        corpo = np.float32(COZINHA) * (0.90 + 0.10 * base.curva(0, 7, 43 - junta) - 0.22 * base.curva(60, 0, np.minimum(x, 720 - x)))[..., None]
        # O corpo, entre as duas portas e em volta do vão: a chapa clara, escura na fresta.
        d = _redonda(x, y, (42, -430, 678, 1330), CANTO + 4)
        quanto = np.clip(d * E + 0.5, 0, 1)[..., None]
        corpo += (np.float32((176, 180, 184)) * (0.42 + 0.58 * base.curva(0, 16, d))[..., None] - corpo) * quanto
        chapa, d = _chapa(x, y, CONGELADOR, self.tom)
        corpo *= (1 - 0.62 * np.exp(-np.clip(-d, 0, 200) / 7))[..., None]
        corpo += (chapa - corpo) * np.clip(d * E + 0.5, 0, 1)[..., None]
        frente, d = _chapa(x, y, PORTA, self.tom)
        cobre = np.clip(d * E + 0.5, 0, 1)
        # O desenho da criança, um pouco torto.
        cor, dele = _o_desenho_da_crianca()
        vira = cv2.getRotationMatrix2D((95 * E, 38 * E), 5.0, 1.0)
        vira[:, 2] += np.float32((88, 276)) * E
        leva = lambda o: cv2.warpAffine(o, vira, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR)
        dele = leva(dele)
        sombra = cv2.warpAffine(cv2.GaussianBlur(dele, (0, 0), 5 * E), np.float32([[1, 0, 4 * E], [0, 1, 8 * E]]), (LARGURA, ALTURA))
        frente *= (1 - 0.46 * sombra)[..., None]
        frente += (leva(cor) - frente) * dele[..., None]
        # A sombra do puxador na porta.
        cx, alto, comprido, meia, _sai = PUXADOR
        longe = np.hypot(x - cx + 12, np.maximum(np.abs(y - alto - comprido / 2 - 10) - comprido / 2 + 10, 0))
        frente *= (1 - 0.50 * np.exp(-np.maximum(longe - meia * 0.6, 0) / 8.0))[..., None]
        return tuple(np.clip(o, 0, 255).astype(np.uint8) for o in (corpo, frente)) + (cobre.astype(np.float32),)

    def _o_puxador(self):
        """A barra cromada do puxador, em pé, num desenho só dela, com 4 px de folga, e a parte dele que ela cobre."""
        _cx, _alto, comprido, meia, _sai = PUXADOR
        y, x = np.mgrid[0:round((comprido + 8) * E), 0:round((2 * meia + 8) * E)].astype(np.float32) / E
        x, y = x - meia - 4, y - 4
        longe = np.hypot(x, np.maximum(np.abs(y - comprido / 2) - comprido / 2 + meia, 0))
        u = x / meia
        # O cromado: a linha clara da janela, o escuro da cozinha no meio e o brilho da outra beirada.
        brilho = 150 + 105 * np.exp(-((u + 0.45) / 0.22) ** 2) - 96 * np.exp(-((u - 0.16) / 0.24) ** 2) + 50 * np.exp(-((u - 0.74) / 0.16) ** 2)
        barra = brilho[..., None] * np.float32((0.97, 1.0, 1.03))
        return np.clip(barra, 0, 255).astype(np.uint8), np.clip((meia - longe) * E + 0.5, 0, 1).astype(np.float32)

    def _por_dentro(self):
        """(a parede do lado, com os trilhos das prateleiras; o teto, com a lâmpada; o chão), do vão (coluna 0) ao fundo."""
        alta = round(self.teto - self.chao)
        y, z = np.mgrid[0:alta, 0:round(FUNDURA)].astype(np.float32)
        luz = 0.70 + 0.30 * base.curva(0, FUNDURA, z) - 0.20 * base.curva(0.2 * alta, alta, y)
        for onde in (0.20, 0.40, 0.60, 0.80):
            d = y - onde * alta
            luz += 0.16 * np.exp(-((d + 4) / 3.0) ** 2) - 0.24 * np.exp(-((d - 4) / 4.5) ** 2)
        luz *= 0.80 + 0.20 * base.curva(0, 16, z)
        lado = np.float32(BRANCO) * luz[..., None]
        x, z = np.meshgrid(np.arange(round(2 * self.meia), dtype=np.float32), np.arange(round(FUNDURA), dtype=np.float32))
        fora = np.maximum(np.abs(x - self.meia) - 120, np.abs(z - 120) - 34)
        teto = np.float32(BRANCO) * (0.72 + 0.20 * np.exp(-np.maximum(fora, 0) / 40))[..., None] + 120 * np.clip(0.5 - fora, 0, 1)[..., None]
        chao = np.float32(BRANCO) * (0.56 + 0.24 * base.curva(0, FUNDURA, z))[..., None]
        return tuple(np.clip(o, 0, 255).astype(np.uint8) for o in (lado, teto, chao))

    # --- O movimento ---

    def _a_camera(self, t):
        quanto = float(base.curva(0.10, 1.0, (t - self.revela) / REVELACAO))
        onde = np.array([0.0, 0.0, FOCO + GROSSA]) * (1 - quanto) + np.array([0.0, self.meio, self.longe - FUNDURA]) * quanto
        return onde, np.array([0.0, 0.0, -1.0]), np.array([0.0, 1.0, 0.0])

    def _dentro_dela(self, tela, camera, imagem):
        m, c, b = self.meia, self.teto, self.chao
        medida = np.array([[2 * m / LARGURA, 0, 0], [0, (c - b) / ALTURA, 0], [0, 0, 1.0]])
        por(tela, camera, imagem, medida, (-m, c, -FUNDURA), (1, 0, 0), (0, -1, 0),
            [(-m, c, -FUNDURA), (m, c, -FUNDURA), (m, b, -FUNDURA), (-m, b, -FUNDURA)])
        for lado in (-m, m):
            por(tela, camera, self.lado, np.eye(3), (lado, c, 0), (0, 0, -1), (0, -1, 0),
                [(lado, c, 0), (lado, c, -FUNDURA), (lado, b, -FUNDURA), (lado, b, 0)])
        for desenho, y in ((self.cima, c), (self.baixo, b)):
            por(tela, camera, desenho, np.eye(3), (-m, y, 0), (1, 0, 0), (0, 0, -1),
                [(-m, y, 0), (m, y, 0), (m, y, -FUNDURA), (-m, y, -FUNDURA)])

    def _a_porta(self, tela, camera, frente, graus, luz):
        """A porta aberta em tantos graus: a frente, a beirada com a borracha, o avesso branco e o puxador."""
        a = math.radians(graus)
        ao_longo, para_fora = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        x0, y0, _x1, y1 = PORTA
        onde = lambda u, y, w: self.da_dobradica + ao_longo * u + para_fora * w + np.array([0, -y, 0])
        ve = lambda ponto, normal: float((camera[0] - ponto) @ normal) > 1
        larga, para_baixo = self.larga, (0, -1, 0)
        quadrado = lambda u0, u1, w0, w1: [onde(u0, y0, w0), onde(u1, y0, w1), onde(u1, y1, w1), onde(u0, y1, w0)]
        if ve(onde(0, 0, 0), -para_fora):
            avesso = np.full((4, 4, 3), np.uint8(np.float32(BRANCO) * 0.90), np.uint8)
            por(tela, camera, avesso, np.eye(3), onde(0, 0, 0), ao_longo, para_baixo, quadrado(0, larga, 0, 0))
        if ve(onde(larga, 0, 0), ao_longo):
            # Da frente para trás: o esmalte que dobra, o plástico branco e a borracha cinza.
            w = np.arange(round(GROSSA), dtype=np.float32)
            faixa = np.where((w < 15)[:, None], self.tom * 1.15, np.where((w < 37)[:, None], np.float32(BRANCO) * 0.94, np.float32((120, 124, 130))))
            faixa = faixa * (1 - 0.5 * np.exp(-((w - 15) / 1.3) ** 2) - 0.4 * np.exp(-((w - 37) / 1.3) ** 2))[:, None]
            beirada = np.clip(np.repeat(faixa[None], 4, 0), 0, 255).astype(np.uint8)
            por(tela, camera, beirada, np.eye(3), onde(larga, 0, GROSSA), -para_fora, para_baixo,
                [onde(larga, y0 + CANTO * 0.3, GROSSA), onde(larga, y0 + CANTO * 0.3, 0), onde(larga, y1, 0), onde(larga, y1, GROSSA)])
        if ve(onde(0, 0, GROSSA), para_fora):
            # Ela dá as costas para a janela e escurece; a ponta pega a luz de dentro.
            chapa = np.clip(frente.astype(np.float32) * luz, 0, 255).astype(np.uint8)
            por(tela, camera, chapa, DA_TELA, onde(-x0, 0, GROSSA), ao_longo, para_baixo, quadrado(0, larga, GROSSA, GROSSA), self.de_frente)
            cx, alto, comprido, meia, sai = PUXADOR
            fora = GROSSA + sai
            pe = np.repeat(np.uint8([[(232, 237, 242)], [(176, 182, 188)], [(104, 110, 118)]]), 3, 1)       # o cromo, claro em cima
            if ve(onde(0, 0, fora), para_fora):
                for y in (alto + 26, alto + comprido - 26):             # os dois pés, da porta à barra
                    u = cx - x0
                    por(tela, camera, pe, np.diag([15.0, 6.0, 1.0]), onde(u, y - 6, GROSSA), para_fora, para_baixo,
                        [onde(u, y - 6, GROSSA), onde(u, y - 6, fora), onde(u, y + 6, fora), onde(u, y + 6, GROSSA)])
                u, y = cx - x0 - meia - 4, alto - 4
                por(tela, camera, self.puxador, DA_TELA, onde(u, y, fora), ao_longo, para_baixo,
                    [onde(u, y, fora), onde(u + 2 * meia + 8, y, fora), onde(u + 2 * meia + 8, y + comprido + 8, fora),
                     onde(u, y + comprido + 8, fora)], self.do_puxador)

    def _a_nevoa(self, tela, camera, p):
        """O ar frio que sai do vão e escorre para baixo, e some antes de o vídeo encher a tela."""
        forca = 0.86 * float(base.curva(0.08, 0.30, p) * base.curva(1.0, 0.56, p))
        if forca < 0.01:
            return
        desce = round(p * 190)
        pedaco = self.fumaca[ALTURA // 4 - desce:ALTURA // 2 - desce]
        alto, pe = (MEIO_Y + FOCO * v[1] / v[2] for v in (na_camera((0, y, 0), camera) for y in (self.teto, self.chao)))
        y = np.arange(ALTURA // 4, dtype=np.float32) * 4 / E
        cai = np.exp(-np.abs(np.minimum(y - pe + 170, 0)) / 260) * base.curva(alto - 40, alto + 260, y)
        x = np.abs(np.arange(LARGURA // 4, dtype=np.float32) * 4 / E - MEIO_X)
        quanto = forca * np.clip(0.55 + 0.75 * pedaco, 0, 1) * cai[:, None] * base.curva(470, 250, x)[None]
        quanto = cv2.resize(quanto.astype(np.float32), (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)[..., None]
        tela += (np.float32(NEVOA) - tela) * quanto

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo; escrever(quadro): põe a frase no quadro (uint8)."""
        p = (t - self.revela) / REVELACAO
        if p >= 1:
            return imagem.astype(np.float32)
        graus, camera = abriu(t - self.revela), self._a_camera(t)
        tela = np.zeros((ALTURA, LARGURA, 3), np.float32)
        # O corpo fica atrás da porta: de longe, ele ocupa o mesmo lugar do desenho.
        k = (FOCO + GROSSA) / FOCO
        medida = np.diag([k / E, k / E, 1.0])
        por(tela, camera, self.corpo, medida, (-MEIO_X * k, MEIO_Y * k, 0), (1, 0, 0), (0, -1, 0),
            [(-900, 1500, 0), (900, 1500, 0), (900, -1700, 0), (-900, -1700, 0)], borda=cv2.BORDER_REFLECT_101)
        frente = self.frente.copy()
        escrever(frente)
        if graus > 0.05:
            acaba = float(base.curva(0.40, 0.95, p))
            # A lâmpada acende com a porta: fria, um pouco mais escura nos cantos do fundo.
            acende = (0.74 + 0.26 * acaba) * (0.35 + 0.65 * float(base.curva(2, 14, graus)))
            dentro = imagem.astype(np.float32) * (np.float32((0.93, 0.98, 1.05)) * (1 - acaba) + acaba) * acende
            self._dentro_dela(tela, camera, np.clip(dentro, 0, 255).astype(np.uint8))
            self._a_nevoa(tela, camera, p)
        escurece = 1 - 0.50 * float(base.curva(6, 74, graus))
        self._a_porta(tela, camera, frente, graus, escurece)
        return tela
