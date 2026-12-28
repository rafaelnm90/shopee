"""
A câmera do celular da cena da frase do começo (desenho_da_cena.FOCO): o 1º quadro fora de foco e mais escuro, com os quatro cantos do
leitor em volta da frase e a linha de luz que sobe e desce, procurando. Quando a frase acaba, os cantos correm até o produto, ou até o QR
code que aparece no quadro (achar_o_qr), a câmera acha o foco, e eles ficam verdes, com o bipe, crescem um pouco e somem.

Serve a qualquer produto: a imagem que ninguém consegue ver direito segura quem está passando. Nasceu no vídeo de uma placa de Pix, do
Claude (27/12/2026): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 0.90                        # s, como em desenho_da_cena
ACHOU = 0.40                            # s da revelação em que o foco trava: os cantos ficam verdes, na hora do bipe
# As medidas daqui para baixo são as da tela menor, 720x1280.
FORA_DE_FOCO, FALTA_POUCO = 18.0, 7.5   # o borrão, e quanto dele a câmera tira cada vez que quase acha
QUASE = (0.36, 0.76)                    # em que parte da frase ela quase acha
CLARO = 0.38                            # a luz que fica na imagem fora de foco, para a frase aparecer
DOS_LADOS, EM_CIMA, EMBAIXO = (62, 658), 44, 38         # os cantos em volta da frase: os lados e a folga
LADO_NO_PRODUTO, FOLGA_NO_QR = 330, 18  # o quadrado deles no produto e a folga em volta do QR
ONDE_CABE = ((56, 664), (170, 1010))    # os cantos no produto nunca saem do que o app mostra
A_SETA = (65, 651, 228, 783)            # a seta vermelha da edição, que entra 1 s depois do começo da cena
DESVIO_DA_SETA = 80                     # até quanto os cantos saem do meio do produto para não encostar nela
BRANCO, VERDE, LINHA = (252, 250, 243), (64, 224, 178), (120, 226, 200)


def _passo(p, de=0.0, ate=1.0):
    return base.suave((p - de) / (ate - de))


def achar_o_qr(quadro):
    """A caixa [x0, y0, x1, y1] do QR code no quadro (RGB do vídeo), em px da tela menor; None sem nenhum."""
    try:
        achou, pontos = cv2.QRCodeDetector().detect(cv2.resize(quadro, (720, 1280), interpolation=cv2.INTER_AREA))
    except cv2.error:
        return None
    if not achou or pontos is None:
        return None
    x, y = pontos.reshape(-1, 2).T
    lados = float(x.max() - x.min()), float(y.max() - y.min())
    # Uma estampa quadriculada às vezes passa por QR: ele é quase quadrado e nem miúdo nem do tamanho da tela.
    if min(lados) < 60 or max(lados) > 520 or max(lados) > 1.6 * min(lados):
        return None
    return [float(x.min()), float(y.min()), float(x.max()), float(y.max())]


def _no_que_o_app_mostra(caixa):
    x0, y0, x1, y1 = caixa
    (de_x, ate_x), (de_y, ate_y) = ONDE_CABE
    anda_x = max(0.0, de_x - x0) - max(0.0, x1 - ate_x)
    anda_y = max(0.0, de_y - y0) - max(0.0, y1 - ate_y)
    return [x0 + anda_x, y0 + anda_y, x1 + anda_x, y1 + anda_y]


def _longe_da_seta(caixa):
    """A caixa um pouco para a direita ou para cima, quando isso basta para ela não passar por cima da seta vermelha."""
    x0, y0, x1, y1 = caixa
    if x0 >= A_SETA[2] or x1 <= A_SETA[0] or y0 >= A_SETA[3] or y1 <= A_SETA[1]:
        return caixa
    direita, sobe = A_SETA[2] - x0, y1 - A_SETA[1]
    if direita <= min(DESVIO_DA_SETA, ONDE_CABE[0][1] - x1):
        return [x0 + direita, y0, x1 + direita, y1]
    if sobe <= min(DESVIO_DA_SETA, y0 - ONDE_CABE[1][0]):
        return [x0, y0 - sobe, x1, y1 - sobe]
    return caixa


class Foco:
    """A abertura inteira. de, ate: a faixa da tela que a frase ocupa; centro: o produto no 1º quadro, que a IA disse."""

    def __init__(self, revela, quadro, de, ate, centro=None):
        self.revela = revela
        self.na_frase = [DOS_LADOS[0], de - EM_CIMA, DOS_LADOS[1], ate + EMBAIXO]
        qr = achar_o_qr(quadro)
        if qr:
            self.no_produto = _no_que_o_app_mostra([qr[0] - FOLGA_NO_QR, qr[1] - FOLGA_NO_QR, qr[2] + FOLGA_NO_QR,
                                                    qr[3] + FOLGA_NO_QR])
        else:
            (x, y), meio = centro or (360, 640), LADO_NO_PRODUTO / 2
            self.no_produto = _longe_da_seta(_no_que_o_app_mostra([x - meio, y - meio, x + meio, y + meio]))
        yy, xx = np.mgrid[0:1280:8, 0:720:8].astype(np.float32)
        longe = np.clip(np.hypot((xx - 360) / 600, (yy - 507) / 867), 0, 1) ** 2
        self.beira = cv2.resize(longe, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)[..., None]

    # --- As peças ---

    def _borrao(self, t):
        q = t - self.revela
        if q > 0:
            # Acha o foco, passa um pouco do ponto e volta.
            return FORA_DE_FOCO * (1 - _passo(q, 0, 0.27)) + 3.4 * math.exp(-((q - 0.32) / 0.04) ** 2)
        raio = FORA_DE_FOCO + 3 * math.sin(t * 2.3)
        return raio - sum(FALTA_POUCO * math.exp(-((t - self.revela * parte) / 0.12) ** 2) for parte in QUASE)

    def _fora_de_foco(self, imagem, raio):
        if raio < 0.5:
            return imagem.astype(np.float32)
        vezes = 8 if raio > 9 else 4 if raio > 3.5 else 1
        menor = cv2.resize(imagem, (LARGURA // vezes, ALTURA // vezes), interpolation=cv2.INTER_AREA) if vezes > 1 else imagem
        menor = cv2.GaussianBlur(menor.astype(np.float32), (0, 0), max(0.4, raio * E / vezes))
        return cv2.resize(menor, (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC) if vezes > 1 else menor

    def _os_cantos(self, tela, caixa, cor, alfa, grosso):
        """Os quatro cantos do leitor, arredondados, com a sombra macia embaixo."""
        x0, y0, x1, y1 = (E * lado for lado in caixa)
        if alfa <= 0.01:
            return
        braco = min(0.17 * min(x1 - x0, y1 - y0) + 17 * E, 80 * E)
        redondo = min(23 * E, braco * 0.62)
        folga = round(22 * E)
        cima, esquerda = max(0, int(y0) - folga), max(0, int(x0) - folga)
        baixo, direita = min(ALTURA, int(y1) + folga), min(LARGURA, int(x1) + folga)
        if baixo - cima < 2 or direita - esquerda < 2:
            return
        molde = np.zeros((baixo - cima, direita - esquerda), np.uint8)
        for cx, cy, para_x, para_y in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x1, y1, -1, -1), (x0, y1, 1, -1)):
            arco = [(cx + para_x * redondo * (1 - math.sin(a)), cy + para_y * redondo * (1 - math.cos(a)))
                    for a in np.linspace(0, math.pi / 2, 14)]
            pontos = [(cx + para_x * braco, cy), *arco, (cx, cy + para_y * braco)]
            cv2.polylines(molde, [np.int32([((x - esquerda) * 16, (y - cima) * 16) for x, y in pontos])], False, 255,
                          max(2, round(grosso * E)), cv2.LINE_AA, 4)
        molde = molde.astype(np.float32)[..., None] / 255 * alfa
        sombra = cv2.GaussianBlur(np.roll(molde, round(3.4 * E), 0), (0, 0), 6 * E)[..., None]
        pedaco = tela[cima:baixo, esquerda:direita]
        pedaco *= 1 - 0.42 * sombra
        pedaco[:] = pedaco * (1 - molde) + np.array(cor, np.float32) * molde

    def _a_linha(self, tela, x0, x1, y, cor, alfa, grosso=1.8, halo=17):
        """A linha de luz que procura: um fio claro com o brilho em volta, e as pontas que somem."""
        if alfa <= 0.01:
            return
        x0, x1, y, grosso, halo = x0 * E, x1 * E, y * E, grosso * E, halo * E
        cima, baixo = max(0, int(y - 4 * halo)), min(ALTURA, int(y + 4 * halo))
        if baixo <= cima:
            return
        xx = np.arange(LARGURA, dtype=np.float32)
        pontas = (np.clip((xx - x0) / (47 * E), 0, 1) * np.clip((x1 - xx) / (47 * E), 0, 1))[None]
        longe = (np.arange(cima, baixo, dtype=np.float32) - y)[:, None]
        fio = (np.exp(-(longe / grosso) ** 2) * pontas * alfa)[..., None]
        luz = (np.exp(-np.abs(longe) / halo) * pontas * alfa * 0.42)[..., None]
        pedaco = tela[cima:baixo]
        pedaco += luz * np.array(cor, np.float32)
        pedaco[:] = pedaco * (1 - fio) + np.float32([255, 255, 250]) * fio

    # --- O quadro ---

    def no_tempo(self, imagem, escrever, t):
        """O quadro de t (float): imagem é o 1º quadro do vídeo, e escrever põe a frase num quadro."""
        q = t - self.revela
        clareou = _passo(q, 0, 0.30)
        tela = self._fora_de_foco(imagem, self._borrao(t))
        if clareou < 1:
            claro = CLARO + (1 - CLARO) * clareou
            tela = tela * (claro * (1 - 0.55 * self.beira * (1 - claro))) + np.float32([3, 9, 12]) * (1 - clareou)
        x0, y0, x1, y1 = self.na_frase
        if q < 0.06:
            vai = 0.5 - 0.5 * math.cos(t * 2 * math.pi / 1.55)
            self._a_linha(tela, x0 + 17, x1 - 17, y0 + 27 + (y1 - y0 - 54) * vai, LINHA,
                          0.62 * min(1, t / 0.18) * (1 - _passo(q, 0, 0.06)))
        some = _passo(q, 0, 0.16)
        if some < 1:
            sem = np.clip(tela, 0, 255).astype(np.uint8)
            com = sem.copy()
            escrever(com)
            tela = (com if some <= 0 else cv2.addWeighted(com, 1 - some, sem, some, 0)).astype(np.float32)
        # Os cantos: em volta da frase, correm até o produto, ficam verdes, crescem um pouco e somem.
        chega = 1 - (1 - min(1.0, max(0.0, q / 0.32))) ** 3 * math.cos(min(1.0, max(0.0, q / 0.32)) * 5.2)
        respira = 3.4 * math.sin(t * 4.1) * (1 - _passo(q, 0, 0.2))
        caixa = [de + (ate - de) * chega for de, ate in zip((x0 - respira, y0 - respira, x1 + respira, y1 + respira), self.no_produto)]
        achou = q - ACHOU
        cresce = 22 * _passo(achou, 0, 0.16) + 30 * _passo(achou, 0.16, 0.46)
        caixa = [caixa[0] - cresce, caixa[1] - cresce, caixa[2] + cresce, caixa[3] + cresce]
        verde = _passo(achou, 0, 0.05)
        if 0.12 < q < ACHOU + 0.06:
            desce = _passo(q, 0.12, ACHOU)
            self._a_linha(tela, caixa[0] + 7, caixa[2] - 7, caixa[1] + 10 + (caixa[3] - caixa[1] - 20) * desce, VERDE,
                          1 - _passo(achou, 0, 0.06), 2.2, 13)
        cor = [branco + (dele - branco) * verde for branco, dele in zip(BRANCO, VERDE)]
        self._os_cantos(tela, caixa, cor, min(1, t / 0.15) * (1 - _passo(achou, 0.14, REVELACAO - ACHOU - 0.03)),
                        6 + 2 * _passo(achou, 0, 0.06))
        return tela
