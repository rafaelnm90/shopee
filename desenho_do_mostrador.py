"""
O mostrador da cena da frase do começo (desenho_da_cena.MOSTRADOR), para o relógio, o smartwatch e o despertador: um mostrador escuro de aço
escovado, no tom do produto, com o anel dourado dos minutos e a frase no meio. O ponto dos segundos anda a cada tique; quando a frase
acaba, o ponteiro dá uma volta inteira e mostra o vídeo por onde passa. No fim, o anel encolhe até a borda do relógio do 1º quadro, quando
ele aparece de frente (achar_o_relogio), ou cresce até passar da tela.

O fundo e o anel ficam prontos uma vez; a cada quadro, só o ponto, o ponteiro e a parte já mostrada do vídeo mudam. Nasceu no vídeo de um
relógio, do Claude, de que o Rafael gostou ("gostei dessa animação no começo achei legal e bem diferente", 27/12/2026, 12h53): DECISOES.md,
Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.15                        # s, como em desenho_da_cena
# As medidas daqui para baixo são as da tela menor, 720x1280. O anel inteiro fica dentro do que o app mostra (edicao_video.VISIVEL_NO_APP).
CENTRO, RAIO = (360.0, 553.0), 301.0
TIQUE = 0.267                           # s entre um tique e outro, contados para trás a partir da hora em que o ponteiro sai
FUNDO = (34, 46, 74)                    # o azul da noite, no produto sem cor (preto, prata, branco)
CLARIDADE = 74                          # a do tom do produto no fundo: escuro, para o dourado aparecer
OURO, CLARO, PONTO = (222, 178, 98), (255, 236, 184), (255, 246, 214)
VOLTA = 0.80                            # a parte da revelação em que o ponteiro dá a volta
ENCOLHE = (0.62, 0.96)                  # e a em que o anel vai até o relógio do vídeo
CRESCE = 2.7                            # quantas vezes ele cresce quando não há relógio de frente
# O relógio de frente no 1º quadro: o raio da borda dele, a distância do lugar que a IA disse e quanto da volta tem de estar à vista.
RAIOS, LONGE, A_VISTA = (62.0, 262.0), 190.0, 0.62


def _cor(tom):
    return np.array(tom, np.float32)


def tom_do_mostrador(cor):
    """O fundo no tom do produto, bem escuro; o azul da noite no que não tem cor."""
    if not cor:
        return FUNDO
    maior, menor = float(max(cor)), float(min(cor))
    if maior < 40 or (maior - menor) / maior < 0.30:
        return FUNDO
    # A cor inteira, um pouco mais apagada, na claridade do fundo.
    return tuple(round(CLARIDADE * (0.30 + 0.70 * (canal - menor) / (maior - menor))) for canal in cor)


def achar_o_relogio(quadro, centro=None):
    """
    (x, y, raio) da borda redonda do relógio no quadro (RGB do vídeo), em px da tela menor; None sem nenhuma que se veja quase inteira.
    centro: o lugar do produto que a IA disse, também na tela menor.
    """
    alto, largo = 640, 360
    k = 720 / largo
    cinza = cv2.medianBlur(cv2.cvtColor(cv2.resize(quadro, (largo, alto), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY), 5)
    circulos = cv2.HoughCircles(cinza, cv2.HOUGH_GRADIENT, 1.2, 24, param1=110, param2=26, minRadius=round(RAIOS[0] / k),
                                maxRadius=round(RAIOS[1] / k))
    if circulos is None:
        return None
    bordas = cv2.dilate(cv2.Canny(cinza, 45, 120), np.ones((3, 3), np.uint8))
    voltas = np.radians(np.arange(0, 360, 3))
    achados = []
    for x, y, raio in circulos[0][:12]:
        em_x, em_y = np.round(x + raio * np.cos(voltas)).astype(int), np.round(y + raio * np.sin(voltas)).astype(int)
        dentro = (em_x >= 0) & (em_x < largo) & (em_y >= 0) & (em_y < alto)
        a_vista = float(np.count_nonzero(bordas[em_y[dentro], em_x[dentro]])) / len(voltas)
        longe = math.hypot(x * k - centro[0], y * k - centro[1]) if centro else 0.0
        if a_vista >= A_VISTA and longe <= LONGE:
            achados.append((a_vista - 0.25 * longe / LONGE, (float(x * k), float(y * k), float(raio * k))))
    return max(achados)[1] if achados else None


class Mostrador:
    """O mostrador de uma cena que se revela em `revela`; quadro: o 1º do vídeo; cor e centro: os do produto."""

    def __init__(self, revela, quadro, cor=None, centro=None):
        self.revela = revela
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
        dx, dy = x / E - CENTRO[0], y / E - CENTRO[1]
        self.angulo = (np.degrees(np.arctan2(dy, dx)) + 90) % 360       # 0 no alto, no sentido do ponteiro
        self.fundo = self._o_fundo(dx, dy, tom_do_mostrador(cor))
        self.anel = self._o_anel()
        self.relogio = achar_o_relogio(quadro, centro)

    @staticmethod
    def _o_fundo(dx, dy, tom):
        """O aço escovado: os raios que saem do centro, os riscos finos dele e o degrau mais escuro fora do anel."""
        longe, giro = np.hypot(dx, dy), np.arctan2(dy, dx)
        riscos = cv2.GaussianBlur(np.random.default_rng(5).standard_normal((1, 1440)).astype(np.float32), (0, 0), 1.4)[0]
        riscos = np.interp((giro + math.pi) / (2 * math.pi) * 1440, np.arange(1441), np.r_[riscos, riscos[:1]] / np.abs(riscos).max())
        raios = 0.55 * np.cos(2 * (giro - 0.9)) ** 2 + 0.25 * np.cos(3 * (giro + 0.4)) + 0.20 * riscos
        luz = (0.72 + 0.42 * raios) * (1.25 - 0.95 * np.clip(longe / 767, 0, 1)) * (1 - 0.30 * np.clip((longe - RAIO) / 9.3, 0, 1))
        return np.clip(_cor(tom)[None, None] * luz[..., None], 0, 255).astype(np.uint8)

    @staticmethod
    def _o_anel():
        """O anel com os 60 minutos e a luz que corre por ele: RGBA (float, já multiplicado pelo alfa), num quadrado com ele no meio."""
        k, lado = 3, round((2 * RAIO + 40) * E)
        meio, vezes = lado * k / 2, E * k
        risco = np.zeros((lado * k, lado * k), np.uint8)
        cv2.circle(risco, (int(meio), int(meio)), int(RAIO * vezes), 255, int(3.3 * vezes), cv2.LINE_AA)
        cv2.circle(risco, (int(meio), int(meio)), int((RAIO - 8.7) * vezes), 150, int(1.1 * vezes), cv2.LINE_AA)
        for minuto in range(60):
            giro, hora = math.radians(6 * minuto - 90), minuto % 5 == 0
            pontas = [tuple(int(meio + r * vezes * eixo(giro)) for eixo in (math.cos, math.sin))
                      for r in (RAIO - (36 if hora else 22.7), RAIO - 13.3)]
            cv2.line(risco, *pontas, 255 if hora else 165, int((5.3 if hora else 2) * vezes), cv2.LINE_AA)
        alfa = cv2.resize(risco, (lado, lado), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        y, x = np.mgrid[0:lado, 0:lado].astype(np.float32) - lado / 2
        brilho = (0.5 + 0.5 * np.cos(2 * (np.arctan2(y, x) + 0.8)))[..., None] * 0.75
        return np.dstack([(_cor(OURO) * (1 - brilho) + _cor(CLARO) * brilho) * alfa[..., None], alfa]).astype(np.float32)

    def dos_segundos(self, t):
        """O ângulo do ponto dos segundos: pula 6 graus a cada TIQUE, passa um pouco e volta, e chega ao alto quando o ponteiro sai."""
        batidas = (t - self.revela) / TIQUE
        resto = (batidas - math.floor(batidas)) * TIQUE
        return 6 * (math.floor(batidas) + 1.18 * min(1.0, resto / 0.07) - 0.18 * base.suave((resto - 0.05) / 0.09))

    def _com_o_ponto(self, tela, giro):
        """O ponto aceso dos segundos, com o brilho em volta."""
        an, folga = math.radians(giro - 90), round(60 * E)
        x, y = (E * (c + (RAIO - 24.7) * eixo(an)) for c, eixo in zip(CENTRO, (math.cos, math.sin)))
        x0, y0 = max(0, int(x) - folga), max(0, int(y) - folga)
        parte = tela[y0:int(y) + folga, x0:int(x) + folga]
        bola = np.zeros(parte.shape[:2], np.uint8)
        cv2.circle(bola, (round((x - x0) * 16), round((y - y0) * 16)), round(5.7 * E * 16), 255, -1, cv2.LINE_AA, 4)
        bola = bola.astype(np.float32) / 255
        luz = cv2.GaussianBlur(bola, (0, 0), 10 * E)[..., None]
        bola = bola[..., None]
        parte[:] = np.minimum(255, parte + luz * _cor(CLARO) * 1.5) * (1 - bola) + _cor(PONTO) * bola

    def _com_o_ponteiro(self, tela, giro, alfa):
        """O ponteiro do centro ao anel, com a sombra embaixo dele."""
        raio, an, folga = RAIO - 16, math.radians(giro - 90), RAIO + 30
        x0, y0 = max(0, int((CENTRO[0] - folga) * E)), max(0, int((CENTRO[1] - folga) * E))
        parte = tela[y0:int((CENTRO[1] + folga) * E), x0:int((CENTRO[0] + folga) * E)]
        mascara = np.zeros(parte.shape[:2], np.uint8)

        def ponto(longe, lado=0.0):
            return (((CENTRO[0] + longe * math.cos(an) - lado * math.sin(an)) * E - x0) * 16,
                    ((CENTRO[1] + longe * math.sin(an) + lado * math.cos(an)) * E - y0) * 16)
        formato = [ponto(-40, -3), ponto(raio * 0.72, -3.7), ponto(raio), ponto(raio * 0.72, 3.7), ponto(-40, 3)]
        cv2.fillPoly(mascara, [np.round(formato).astype(np.int32)], 255, cv2.LINE_AA, 4)
        cv2.circle(mascara, tuple(int(round(c)) for c in ponto(0)), round(11.3 * E * 16), 255, -1, cv2.LINE_AA, 4)
        mascara = mascara.astype(np.float32) / 255 * alfa
        sombra = cv2.warpAffine(mascara, np.float32([[1, 0, 2.7 * E], [0, 1, 4.7 * E]]), mascara.shape[::-1])
        sombra = cv2.GaussianBlur(sombra, (0, 0), 5.3 * E)
        parte[:] = parte * (1 - 0.55 * sombra[..., None]) * (1 - mascara[..., None]) + _cor(CLARO) * mascara[..., None]

    def _com_o_anel(self, tela, p, alfa):
        """O anel parado e, no fim, encolhendo até o relógio do vídeo ou crescendo até sair da tela."""
        anda = float(base.curva(*ENCOLHE, p))
        para = self.relogio or (*CENTRO, RAIO * CRESCE)
        vezes = 1 + (para[2] / RAIO - 1) * anda
        x, y = (E * (de + (ate - de) * anda) for de, ate in zip(CENTRO, para))
        some = base.curva(0.90, 1.0, p) if self.relogio else base.curva(0.70, 0.96, p)
        meio = self.anel.shape[0] / 2
        anel = cv2.warpAffine(self.anel, np.float32([[vezes, 0, x - meio * vezes], [0, vezes, y - meio * vezes]]), (LARGURA, ALTURA),
                              flags=cv2.INTER_AREA if vezes < 1 else cv2.INTER_LINEAR) * (alfa * (1 - float(some)))
        return tela * (1 - anel[..., 3:]) + anel[..., :3]

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo; escrever(quadro): põe a frase no quadro (uint8)."""
        tela = self.fundo.copy()
        escrever(tela)
        tela = tela.astype(np.float32)
        p = min(1.0, max(0.0, (t - self.revela) / REVELACAO))
        if p <= 0:
            self._com_o_ponto(tela, self.dos_segundos(t))
            return self._com_o_anel(tela, 0.0, base.suave(t / 0.25))
        giro = 360 * base.suave(p / VOLTA)
        passou = np.clip((giro - self.angulo) / 1.6, 0, 1) if giro < 359.9 else np.ones_like(self.angulo)
        # Logo atrás do ponteiro, o vídeo aparece com a luz dele, que se apaga em poucos graus.
        rastro = np.clip(1 - (giro - self.angulo) / 46, 0, 1) * passou * (1 - base.suave((p - 0.66) / 0.2))
        rastro = (rastro ** 2)[..., None]
        video = np.minimum(255, imagem.astype(np.float32) * (1 + 0.55 * rastro) + _cor((70, 52, 18)) * rastro)
        tela = tela * (1 - passou[..., None]) + video * passou[..., None]
        tela = self._com_o_anel(tela, p, 1.0)
        if p < 0.86:
            self._com_o_ponteiro(tela, giro, min(1.0, p / 0.05) * (1 - base.suave((p - 0.76) / 0.09)))
        return tela
