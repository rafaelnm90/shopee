"""
O climatizador da cena da frase do começo (desenho_da_cena.CLIMATIZADOR), só no que refresca o ar sem pás à vista: o climatizador e o
ar-condicionado. A frase está escrita nas aletas fechadas da frente dele. O botão acende, as luzes da velocidade sobem uma a uma, as aletas
viram, de cima para baixo, e levam a frase, o vento sai, e a câmera passa entre elas: o vídeo está do outro lado.

É uma cena em três dimensões feita de planos (desenho_em_planos.py): cada aleta gira em volta do próprio eixo. Nada de gelo nem de
termômetro: o climatizador refresca, e não gela. Pedido do Rafael (01/01/2027, aberturas novas, à vontade): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base
from desenho_da_porta import _com_o_relevo
from desenho_em_planos import DA_TELA, FOCO, MEIO_X, MEIO_Y, por

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.14                        # s, como em desenho_da_cena
MEIO_DA_FRASE, LARGA_DO_TEXTO = 566, 520                # a frase no meio das aletas
# As medidas são as da tela menor, 720x1280; no mundo da cena, a frente do aparelho é o plano z = 0.
CORPO = (18, 96, 702, 1500)             # x0, y0, x1, y1 da frente, com os cantos redondos do alto
PAINEL = (62, 168, 658, 268)            # a faixa preta dos botões
BOCA = (62, 292, 658, 988)              # por onde o ar sai, com as aletas: a folga do meio fica no meio da tela
ALETAS = 6
TANQUE = (62, 1018, 658, 1420)          # a janela da água
LIGA, LUZ = -0.46, 0.11                 # quando o botão acende, e quanto depois cada luz da velocidade
VIRA, ESCADA, ANDA = -0.06, 0.045, 0.40                 # quando a 1ª aleta começa a virar, quanto depois cada uma, e quanto ela leva
ABERTA = 84.0                           # graus
PERTO_DO_FIM = 33.0                     # a distância da câmera à frente no fim: a beirada de trás das aletas do meio já saiu da tela
BRANCO = (232, 234, 236)
GRAFITE = (34, 37, 42)
ACESA = (120, 236, 255)
VENTO = (226, 240, 250)


def plastico(cor):
    """A cor do corpo: a do produto, clara e lavada como a de um plástico; sem cor (branco, preto), o branco."""
    if not cor or max(cor) - min(cor) < 0.22 * max(cor):
        return BRANCO
    cor = np.array(cor, np.float32)
    cor = cor * (214.0 / float(cor.max()))
    return tuple(np.round(cor + (214.0 - cor) * 0.34))


def virou(qual, desde):
    """De 0 (fechada) a 1 (aberta): quanto a aleta `qual` (0 é a de cima) virou, `desde` s depois da revelação."""
    q = min(1.0, max(0.0, (desde - VIRA - ESCADA * qual) / ANDA))
    return 1 - (1 - q ** 1.5) ** 2.4


def _redonda(x, y, caixa, raio):
    """A distância de cada ponto à beirada da caixa de cantos redondos (px da tela menor): positiva dentro."""
    x0, y0, x1, y1 = caixa
    dx = np.abs(x - (x0 + x1) / 2) - ((x1 - x0) / 2 - raio)
    dy = np.abs(y - (y0 + y1) / 2) - ((y1 - y0) / 2 - raio)
    return raio - np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) - np.minimum(np.maximum(dx, dy), 0)


class Climatizador:
    """O climatizador que liga no segundo `revela` + LIGA; cor: a do produto (RGB); com_agua: sem ela, é um ar-condicionado, sem o tanque."""

    def __init__(self, revela, cor=None, com_agua=True):
        self.revela, self.tom, self.com_agua = revela, np.float32(plastico(cor)), com_agua
        x0, y0, x1, y1 = BOCA
        self.alta = (y1 - y0) / ALETAS
        self.meia = (x1 - x0) / 2
        self.corpo, self.da_boca = self._o_corpo()
        self.aleta = self._as_aletas()
        y, x = np.mgrid[0:ALTURA // 4, 0:LARGURA // 4].astype(np.float32) * 4 / E
        self.longe = np.hypot(x - MEIO_X, y - MEIO_Y)
        volta = np.arctan2(y - MEIO_Y, x - MEIO_X)
        # Os fios do vento: o ruído esticado para fora, a partir do meio.
        fios = base.nuvens(41, 9, 512, 64, 1.0)
        self.fios = [cv2.remap(np.roll(fios, 128 * k, 0), ((np.log1p(self.longe / 60) * 22 - passo) % 63).astype(np.float32),
                               ((volta / (2 * math.pi) + 0.5) * 511).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
                     for k, passo in ((0, 0.0), (1, 21.0), (2, 42.0))]

    # --- As peças ---

    def _o_corpo(self):
        """(a frente do aparelho, com o painel e a janela da água; onde ela tapa o vídeo: 0 na boca)."""
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) / E
        sala = np.float32((188, 196, 204)) * (1.0 - 0.34 * np.clip(np.hypot((x - 300) / 700, (y - 300) / 1200), 0, 1))[..., None]
        d = _redonda(x, y, CORPO, 54)
        fundo = np.minimum(_redonda(x, y, BOCA, 16), 9999)
        painel = _redonda(x, y, PAINEL, 20)
        # No ar-condicionado, no lugar da janela da água, a emenda da tampa do corpo.
        tanque = _redonda(x, y, TANQUE, 24) if self.com_agua else 1.4 - np.abs(y - 1050)
        relevo = 9 * base.curva(0, 22, d) ** 0.6 - 5 * base.curva(-9, 0, fundo) - 2.2 * base.curva(-3, 1, painel) - 2.6 * base.curva(-5, 1, tanque)
        luz, lustro = _com_o_relevo(relevo)
        cheia = 1.02 - 0.16 * base.curva(420, 720, x) + 0.05 * np.exp(-((x - 120) / 90) ** 2)
        cor = self.tom * (luz * cheia)[..., None] + (lustro * 34)[..., None]
        # O painel preto, de vidro, com o risco da janela.
        vidro = np.float32((16, 18, 22)) + np.float32((70, 76, 84)) * (0.55 * base.curva(40, 0, y - PAINEL[1]) * base.curva(700, 60, x))[..., None]
        cor += (vidro - cor) * np.clip(painel * E + 0.5, 0, 1)[..., None]
        if self.com_agua:
            self._a_agua(cor, x, y, tanque)
        # A borda escura da boca, para dentro.
        cor *= (1 - 0.72 * np.exp(-np.clip(-fundo, 0, 200) / 5) * (fundo < 0))[..., None]
        inteiro = sala + (cor - sala) * np.clip(d * E + 0.5, 0, 1)[..., None]
        inteiro *= (1 - 0.42 * np.exp(-np.clip(-d, 0, 300) / 20) * (d < 0))[..., None]
        return np.clip(inteiro, 0, 255).astype(np.uint8), (1 - np.clip(fundo * E + 0.5, 0, 1)).astype(np.float32)

    @staticmethod
    def _a_agua(cor, x, y, tanque):
        """A janela da água, no lugar: o azul, a linha de cima ondulada e as bolhas."""
        nivel = 1108 + 3.2 * np.sin(x / 26) + 1.6 * np.sin(x / 11 + 1)
        agua = base.curva(-1, 1, y - nivel)
        dentro = np.float32((206, 216, 222)) * (1 - 0.18 * base.curva(1018, 1108, y))[..., None]
        azul = np.float32((112, 190, 222)) * (1.10 - 0.42 * base.curva(1108, 1400, y) + 0.10 * np.sin(x / 47 + y / 60))[..., None]
        dentro += (azul - dentro) * agua[..., None] + 46 * np.exp(-((y - nivel) / 2.0) ** 2)[..., None]
        for bx, by, br in ((140, 1190, 7), (170, 1152, 4), (512, 1218, 8), (548, 1166, 5), (330, 1246, 6), (420, 1140, 4)):
            longe = np.hypot(x - bx, y - by)
            dentro += (70 * np.exp(-((longe - br) / 1.5) ** 2))[..., None]
        cor += (dentro - cor) * np.clip(tanque * E + 0.5, 0, 1)[..., None]

    def _as_aletas(self):
        """O desenho das aletas fechadas, num quadro do tamanho do vídeo (uint8): o grafite fosco, com a luz de cima em cada uma."""
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) / E
        v = ((y - BOCA[1]) / self.alta) % 1.0
        cada = 1.0 + 0.44 * np.exp(-((v - 0.07) / 0.06) ** 2) - 0.34 * base.curva(0.90, 1.0, v) + 0.10 * (0.5 - v)
        cheia = 1.10 - 0.34 * np.clip(np.hypot((x - 260) / 520, (y - 520) / 620), 0, 1)
        pontos = base.nuvens(17, 2.2, LARGURA // 2, ALTURA // 2, 1.0)
        fosco = cv2.resize(pontos, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)
        cor = np.float32(GRAFITE) * (cada * cheia * (1 + 0.035 * fosco))[..., None]
        return np.clip(cor, 0, 255).astype(np.uint8)

    def _as_luzes(self, corpo, t):
        """O botão de ligar e as três luzes da velocidade, acesos conforme a hora."""
        desde = t - self.revela - LIGA
        meio = (PAINEL[1] + PAINEL[3]) / 2

        def ponto(px, acesa, desenhar):
            lado = 46
            a, b = round((meio - lado) * E), round((px - lado) * E)
            fim = round(2 * lado * E)
            y, x = np.mgrid[0:fim, 0:fim].astype(np.float32) / E
            x, y = x - lado, y - lado
            forma = np.clip(desenhar(x, y) * E + 0.5, 0, 1)
            halo = np.exp(-np.hypot(x, y) / 15) * 0.55 * acesa
            lugar = corpo[a:a + fim, b:b + fim].astype(np.float32)
            tinta = np.float32((84, 90, 96)) * (1 - acesa) + np.float32(ACESA) * acesa
            lugar += (tinta - lugar) * forma[..., None] + np.float32(ACESA) * (halo * (1 - forma))[..., None] * 0.5
            corpo[a:a + fim, b:b + fim] = np.clip(lugar, 0, 255).astype(np.uint8)

        # O botão: o anel aberto em cima, com o risco.
        def ligar(x, y):
            anel = 2.0 - np.abs(np.hypot(x, y) - 14)
            anel = np.where((np.abs(x) < 6.5) & (y < 0), -9, anel)
            return np.maximum(anel, np.minimum(2.0 - np.abs(x), np.minimum(17 + y, 1 - y)))
        ponto(118, float(base.curva(0, 0.07, desde)), ligar)
        for k in range(3):
            alta = 11 + 7 * k
            ponto(540 + 36 * k, float(base.curva(0.10 + LUZ * k, 0.16 + LUZ * k, desde)),
                  lambda x, y, alta=alta: np.minimum(5.5 - np.abs(x), alta / 2 + 4 - np.abs(y + alta / 2 - 13)))
        return corpo

    # --- O movimento ---

    def _a_camera(self, t):
        """Da frente do aparelho até quase encostar na folga do meio das aletas."""
        quanto = float(base.curva(0.10, 1.0, (t - self.revela) / REVELACAO))
        longe = FOCO * (PERTO_DO_FIM / FOCO) ** (quanto ** 1.5)
        return np.array([0.0, 0.0, longe]), np.array([0.0, 0.0, -1.0]), np.array([0.0, 1.0, 0.0])

    def _as_aletas_viradas(self, tela, camera, desenho, desde):
        x0, y0, _x1, _y1 = BOCA
        m = self.meia
        beirada = np.full((4, 4, 3), np.uint8(np.float32(GRAFITE) * 1.9), np.uint8)
        for qual in range(ALETAS):
            a = math.radians(ABERTA * virou(qual, desde))
            meio = MEIO_Y - (y0 + (qual + 0.5) * self.alta)
            # A beirada de cima vai para trás, e a de baixo vem para quem olha: o ar sai para cima.
            desce, h = np.array([0.0, -math.cos(a), math.sin(a)]), self.alta / 2 - 0.8
            centro = np.array([0.0, meio, 0.0])
            canto = lambda x, v: centro + np.array([x, 0, 0]) + desce * v
            escura = 1 - 0.55 * math.sin(a)
            faixa = np.clip(desenho.astype(np.float32) * escura, 0, 255).astype(np.uint8) if escura < 0.999 else desenho
            do_alto = y0 + (qual + 0.5) * self.alta             # o y do meio dela no desenho
            por(tela, camera, faixa, DA_TELA, centro + np.array([-MEIO_X, 0, 0]) - desce * do_alto, (1, 0, 0), desce,
                [canto(-m, -h), canto(m, -h), canto(m, h), canto(-m, h)])
            if a > 0.05:                                        # a grossura dela, na beirada que vem para a frente
                fora = np.array([0.0, math.sin(a), math.cos(a)]) * 5
                por(tela, camera, beirada, np.eye(3), canto(0, h), (1, 0, 0), (0, 0, 1),
                    [canto(-m, h), canto(m, h), canto(m, h) - fora, canto(-m, h) - fora])

    def _o_vento(self, tela, t):
        """Os fios claros do vento, que saem do meio para fora, só com o aparelho ligado, e somem antes do fim."""
        p = (t - self.revela) / REVELACAO
        forca = 0.55 * float(base.curva(-0.02, 0.26, p) * base.curva(1.0, 0.55, p))
        if forca < 0.01:
            return
        hora = (t - self.revela) * 5.2
        fio = np.zeros_like(self.longe)
        for k, desenho in enumerate(self.fios):
            onda = (self.longe / 620 - hora + k / 3) % 1.0
            fio += np.clip(desenho - 0.35, 0, 1.4) * np.sin(math.pi * onda) ** 2
        quanto = forca * np.clip(fio, 0, 1) * base.curva(60, 260, self.longe)
        quanto = cv2.resize(quanto.astype(np.float32), (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)[..., None]
        tela += (np.float32(VENTO) - tela) * quanto

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo; escrever(quadro): põe a frase no quadro (uint8)."""
        desde = t - self.revela
        p = desde / REVELACAO
        if p >= 1:
            return imagem.astype(np.float32)
        camera = self._a_camera(t)
        # O vídeo, atrás das aletas: escuro como o lado de dentro do aparelho, e cada vez mais claro.
        acaba = float(base.curva(0.12, 0.80, p))
        tela = imagem.astype(np.float32) * (0.34 + 0.66 * acaba)
        # A frase some com a luz que as deixa: de perto, ela passaria gigante e deitada pela câmera.
        escrita, aletas = float(base.curva(0.52, 0.20, p)), self.aleta
        if escrita > 0:
            aletas = aletas.copy()
            escrever(aletas)
            if escrita < 1:
                aletas = cv2.addWeighted(aletas, escrita, self.aleta, 1 - escrita, 0)
        self._as_aletas_viradas(tela, camera, aletas, desde)
        corpo = self._as_luzes(self.corpo.copy(), t)
        por(tela, camera, corpo, DA_TELA, (-MEIO_X, MEIO_Y, 0), (1, 0, 0), (0, -1, 0),
            [(-900, 1500, 0), (900, 1500, 0), (900, -1500, 0), (-900, -1500, 0)], self.da_boca)
        self._o_vento(tela, t)
        return tela
