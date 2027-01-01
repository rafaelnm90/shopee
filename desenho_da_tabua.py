"""
A tábua de corte da cena da frase do começo (desenho_da_cena.TABUA), só no que é de cortar e de cozinhar: a tábua vista de cima, em cima de
um pano xadrez na cor do produto, com a frase gravada nela. As rodelas dos legumes caem em volta da frase, uma a uma, e a faca deitada
desce a tábua, empurra tudo para fora, como quem raspa o picado para a panela, e deixa o vídeo atrás dela.

Tudo é desenhado aqui, do zero. O pano e a tábua são feitos uma vez; as rodelas e a faca são figurinhas, postas no lugar a cada quadro.
Pedido do Rafael (01/01/2027, aberturas novas, à vontade): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base
from desenho_da_gaveta import _madeira
from desenho_da_porta import _com_o_relevo

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 0.94                        # s, como em desenho_da_cena
MEIO_DA_FRASE, LARGA_DO_TEXTO = 566, 500
# As medidas são as da tela menor, 720x1280.
TABUA = (44, 62, 676, 1226)             # x0, y0, x1, y1
NOGUEIRA = (104, 66, 40)
SEM_COR = (168, 44, 40)                 # o pano do produto branco, preto ou sem cor: o vermelho de cantina
CAI, CADA = -1.38, 0.066                # quando a 1ª rodela cai, desde a revelação, e quanto depois cada uma
QUEDA = 0.20                            # s no ar
ANTES, RASPA = 0.10, 0.98               # quanto antes da revelação a faca aparece, e a parte dela em que a faca passa
LAMINA = (-52.0, 50.0)                  # do lombo ao fio, a partir do meio da faca
# (o que é, x, y, o raio, o giro): longe da frase e da seta vermelha do app.
RODELAS = (("tomate", 156, 250, 74, 0.3), ("pepino", 596, 232, 48, 1.1), ("manjericao", 252, 190, 62, -0.5), ("cenoura", 506, 312, 32, 0.0),
           ("cebola", 424, 214, 66, 0.4), ("cenoura", 90, 372, 31, 1.9), ("pimentao", 604, 800, 70, 0.7), ("tomate", 520, 926, 76, 1.5),
           ("pepino", 330, 900, 47, 0.2), ("manjericao", 618, 1010, 64, 2.2), ("cebola", 190, 980, 68, 1.0), ("pepino", 418, 1068, 49, 2.0),
           ("cenoura", 300, 1062, 33, 0.8), ("cenoura", 560, 1118, 31, 2.6), ("tomate", 132, 1136, 72, 2.9))


def do_pano(cor):
    """A cor do xadrez do pano: a do produto, nem clara nem apagada demais; sem cor, o vermelho."""
    if not cor or max(cor) - min(cor) < 0.22 * max(cor):
        return SEM_COR
    cor = np.array(cor, np.float32)
    return tuple(np.round(cor * (176.0 / float(cor.max()))))


def faca_em(desde):
    """O y do meio da faca (px da tela menor), `desde` s depois da revelação: ela entra devagar, corre e sai pelo pé da tela."""
    q = min(1.0, max(0.0, (desde + ANTES) / (RASPA * REVELACAO + ANTES)))
    return -140.0 + (ALTURA / E + 225.0) * (0.35 * q + 0.65 * (1 - (1 - q ** 2.0) ** 1.7))


def _disco(raio):
    """(o raio de cada ponto, de 0 no meio a 1 na beirada, e o ângulo), numa figurinha com folga em volta."""
    lado = int(math.ceil(raio * 1.16 * E))
    y, x = np.mgrid[-lado:lado + 1, -lado:lado + 1].astype(np.float32) / (raio * E)
    return np.hypot(x, y), np.arctan2(y, x), x, y


def _entre(cor, outra, quanto):
    return cor + (np.float32(outra) - cor) * np.clip(quanto, 0, 1)[..., None]


def _molhada(cor, semente, forca=1.0):
    """A luz de cima, à esquerda, e o brilho molhado da rodela."""
    alta, larga = cor.shape[:2]
    y, x = np.mgrid[-1:1:alta * 1j, -1:1:larga * 1j].astype(np.float32)
    mancha = base.nuvens(semente, max(8, larga / 7), larga, alta)
    brilho = np.clip(mancha - 0.34, 0, 1) ** 1.3 * np.exp(-((x + 0.25) ** 2 + (y + 0.35) ** 2) / 0.55) * forca
    return np.clip(cor * (1.05 - 0.13 * x - 0.11 * y)[..., None] + (brilho * 150)[..., None], 0, 255)


def _tomate(raio):
    r, a, _x, _y = _disco(raio)
    beira = 1 + 0.018 * np.cos(5 * a + 0.6) + 0.012 * np.cos(3 * a)
    r = r / beira
    cor = np.broadcast_to(np.float32((224, 74, 50)), (*r.shape, 3)).copy()
    cor *= (1 + 0.06 * np.cos(34 * a) * base.curva(0.55, 0.95, r))[..., None]
    gomo = np.abs(((a / (2 * math.pi) * 5 + 0.13) % 1.0) - 0.5) * 2             # 0 no meio do gomo, 1 na parede
    dentro = np.minimum(np.minimum((0.82 - r) / 0.09, (r - 0.20) / 0.10), (0.84 - gomo) * r / 0.10)
    cor = _entre(cor, (240, 120, 92), base.curva(-0.9, 0.2, dentro) * 0.55)
    cor = _entre(cor, (198, 62, 26), base.curva(0.0, 1.0, dentro))
    sorte = np.random.default_rng(5)
    for k in range(5):
        for _ in range(6):
            onde, lado = sorte.uniform(0.36, 0.72), (k + 0.37 + sorte.uniform(-0.27, 0.27)) / 5 * 2 * math.pi
            d = a - lado
            d = np.arctan2(np.sin(d), np.cos(d)) * onde
            longe = np.hypot((r - onde) / 0.062, d / 0.036)
            cor = _entre(cor, (226, 128, 56), base.curva(1.75, 1.0, longe) * 0.7)
            cor = _entre(cor, (248, 218, 150), base.curva(1.05, 0.75, longe))
    cor = _entre(cor, (168, 26, 20), base.curva(0.945, 0.975, r))
    return _molhada(cor, 3, 1.1), np.clip((1 - r) * raio * E + 0.5, 0, 1)


def _pepino(raio):
    r, a, _x, _y = _disco(raio)
    r = r / (1 + 0.012 * np.cos(4 * a))
    cor = np.broadcast_to(np.float32((214, 232, 176)), (*r.shape, 3)).copy()
    cor = _entre(cor, (196, 220, 150), base.curva(0.60, 0.50, r) * 0.9)
    cor = _entre(cor, (226, 238, 196), base.curva(0.06, 0.0, np.abs(((a / (2 * math.pi) * 3) % 1.0) - 0.5) * r) * base.curva(0.62, 0.5, r))
    sorte = np.random.default_rng(8)
    for k in range(3):
        for j in range(7):
            onde, lado = 0.20 + 0.060 * j + sorte.uniform(-0.01, 0.01), (k + 0.5 + (-1) ** j * (0.10 + 0.018 * j)) / 3 * 2 * math.pi
            d = a - lado + math.pi
            d = np.arctan2(np.sin(d), np.cos(d)) * onde
            longe = np.hypot((r - onde) / 0.058, d / 0.030)
            cor = _entre(cor, (168, 196, 112), base.curva(1.6, 1.0, longe) * 0.8)
            cor = _entre(cor, (242, 246, 214), base.curva(1.0, 0.7, longe))
    cor = _entre(cor, (150, 192, 92), base.curva(0.84, 0.90, r))
    casca = np.float32((36, 82, 34)) * (1 + 0.35 * np.clip(np.cos(17 * a + 1) * np.cos(6 * a), 0, 1))[..., None]
    cor += (casca - cor) * base.curva(0.915, 0.945, r)[..., None]
    return _molhada(cor, 9, 0.9), np.clip((1 - r) * raio * E + 0.5, 0, 1)


def _cenoura(raio):
    r, a, _x, _y = _disco(raio)
    r = r / (1 + 0.02 * np.cos(3 * a + 1) + 0.012 * np.cos(7 * a))
    cor = np.broadcast_to(np.float32((244, 134, 38)), (*r.shape, 3)).copy()
    cor = _entre(cor, (252, 176, 84), base.curva(0.56, 0.48, r + 0.05 * np.cos(6 * a)))
    cor *= (1 + 0.07 * np.cos(26 * a) * base.curva(0.12, 0.5, r))[..., None]
    cor = _entre(cor, (226, 104, 20), np.exp(-((r - 0.56) / 0.035) ** 2) * 0.55)
    cor = _entre(cor, (198, 88, 18), base.curva(0.93, 0.98, r))
    return _molhada(cor, 12, 0.7), np.clip((1 - r) * raio * E + 0.5, 0, 1)


def _cebola(raio):
    """Três anéis da cebola roxa, soltos um dentro do outro, com a tábua à vista entre eles."""
    _r, _a, x, y = _disco(raio)
    cor, tapa = np.zeros((*x.shape, 3), np.float32), np.zeros(x.shape, np.float32)
    for fora, grossa, dx, dy, achata in ((0.99, 0.15, 0.0, 0.0, 0.97), (0.73, 0.12, 0.05, -0.03, 1.05), (0.48, 0.11, -0.03, 0.05, 0.96)):
        r = np.hypot((x - dx) * achata, (y - dy) / achata)
        fundo = (fora - r) / grossa                                 # 0 na casca, 1 na beirada de dentro
        anel = np.clip(np.minimum(fora - r, r - fora + grossa) * raio * E + 0.5, 0, 1)
        dela = np.broadcast_to(np.float32((246, 232, 240)), cor.shape).copy()
        dela = _entre(dela, (198, 120, 176), base.curva(0.62, 0.20, fundo))
        dela = _entre(dela, (132, 36, 98), base.curva(0.24, 0.06, fundo))
        dela = _entre(dela, (206, 150, 190), base.curva(0.86, 1.0, fundo) * 0.7)
        cor += (dela - cor) * anel[..., None]
        tapa = np.maximum(tapa, anel)
    return _molhada(cor, 15, 0.9), tapa


def _pimentao(raio):
    r, a, _x, _y = _disco(raio)
    r = r / (0.93 + 0.085 * np.cos(3 * a + 0.5))
    grossa = 0.17 + 0.16 * np.clip(-np.cos(3 * a + 0.5), 0, 1) ** 5          # as três paredes que entram nas dobras
    fundo = (1 - r) / grossa
    cor = np.broadcast_to(np.float32((255, 214, 74)), (*r.shape, 3)).copy()
    cor = _entre(cor, (255, 236, 150), base.curva(0.55, 1.0, fundo) * 0.9)
    cor = _entre(cor, (232, 158, 10), base.curva(0.26, 0.05, fundo))
    return _molhada(cor, 21, 1.0), np.clip(np.minimum(1 - r, r - 1 + grossa) * raio * E + 0.5, 0, 1)


def _manjericao(raio):
    _r, _a, x, y = _disco(raio)
    v = y - 0.10 * x * x + 0.03
    meia = 0.50 * np.sqrt(np.clip(1 - x * x, 0, 1)) * (1 - 0.28 * x) * (1 + 0.03 * np.cos(16 * x))
    nervura = np.cos(2 * math.pi * (3.1 * x - 2.3 * np.abs(v) + 0.25))
    luz = 0.90 + 0.17 * nervura * base.curva(0.02, 0.12, np.abs(v)) - 0.22 * np.sign(v) * np.exp(-np.abs(v) / 0.10) - 0.25 * (np.abs(v) / 0.5) ** 2
    cor = np.float32((74, 146, 50)) * luz[..., None]
    cor = _entre(cor, (166, 206, 120), base.curva(0.030, 0.008, np.abs(v)) * 0.85)
    cor = _entre(cor, (130, 186, 92), np.clip(nervura - 0.90, 0, 1) * 7 * 0.5)
    return _molhada(cor, 27, 0.8), np.clip((meia - np.abs(v)) * raio * E + 0.5, 0, 1)


_FAZ = {"tomate": _tomate, "pepino": _pepino, "cenoura": _cenoura, "cebola": _cebola, "pimentao": _pimentao, "manjericao": _manjericao}


def _a_faca():
    """(a cor, o quanto tapa) da faca deitada, com o fio para baixo: a lâmina, que sai pela esquerda, o colar e o cabo preto com os pinos."""
    alta, larga = round(190 * E), round(980 * E)
    y, x = np.mgrid[0:alta, 0:larga].astype(np.float32) / E
    x, y = x - 490, y - 95
    lombo, fio = LAMINA
    colar, cabo = 156.0, 190.0
    risco = np.random.default_rng(3).standard_normal((alta, larga // 90)).astype(np.float32)
    risco = cv2.resize(risco, (larga, alta), interpolation=cv2.INTER_LINEAR)
    p = (y - lombo) / (fio - lombo)
    aco = 158 + 52 * np.exp(-((p - 0.30) / 0.16) ** 2) - 34 * base.curva(0.42, 0.80, p) + 5 * risco + 12 * np.sin(x / 130 + p * 2.2)
    aco = aco + (206 - aco) * base.curva(0.875, 0.895, p) * 0.8 - 34 * np.exp(-((p - 0.885) / 0.010) ** 2) + 46 * base.curva(0.975, 0.995, p)
    cor = aco[..., None] * np.float32((0.975, 0.99, 1.015))
    lamina = np.minimum(np.minimum(y - lombo, fio - y), colar + 4 - x)
    tapa = np.clip(lamina * E + 0.5, 0, 1)
    # O colar e o cabo, roliços.
    meia = 33 + 3.5 * np.cos((x - cabo) / 62)
    roda = np.clip((y + 6) / meia, -1, 1)
    bojo = np.sqrt(np.clip(1 - roda * roda, 0, 1))
    do_cabo = np.float32((38, 36, 38)) * (0.55 + 0.75 * bojo)[..., None] + (70 * np.exp(-((roda + 0.52) / 0.16) ** 2) * bojo)[..., None]
    do_colar = (96 + 120 * bojo * np.exp(-((roda + 0.35) / 0.55) ** 2))[..., None] * np.float32((0.98, 0.99, 1.01))
    for px in (262, 342, 422):
        longe = np.hypot(x - px, y + 6)
        do_cabo = _entre(do_cabo, (206, 208, 212), base.curva(9.0, 7.6, longe))
        do_cabo = _entre(do_cabo, (120, 122, 128), np.exp(-((longe - 8.6) / 0.9) ** 2) * 0.8)
    for de, tom in ((colar, do_colar), (cabo, do_cabo)):
        peca = np.clip(np.minimum(x - de, meia - np.abs(y + 6)) * E + 0.5, 0, 1)
        cor += (tom - cor) * peca[..., None]
        tapa = np.maximum(tapa, peca)
    return np.clip(cor, 0, 255).astype(np.float32), tapa.astype(np.float32)


class Tabua:
    """A tábua com os legumes que a faca raspa a partir do segundo `revela`; cor: a do produto (RGB), que vai no pano."""

    def __init__(self, revela, cor=None):
        self.revela = revela
        self.fundo = self._o_fundo(do_pano(cor))
        figuras = {(nome, raio): _FAZ[nome](raio) for nome, _x, _y, raio, _g in RODELAS}
        self.figuras = {k: (np.dstack([cor, tapa * 255]).astype(np.uint8), cv2.GaussianBlur(tapa, (0, 0), 5 * E))
                        for k, (cor, tapa) in figuras.items()}
        cor, tapa = _a_faca()
        self.faca = np.dstack([cor, tapa * 255]).astype(np.uint8)
        self.sombra_da_faca = cv2.GaussianBlur(tapa, (0, 0), 9 * E)

    @staticmethod
    def _o_fundo(pano):
        """O pano xadrez, com a tábua de nogueira em cima: o sulco em volta, o furo do cabo e os risquinhos da faca."""
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) / E
        lado = 46.0
        faixa = lambda u: base.curva(-0.6, 0.6, (np.abs((u / lado) % 2 - 1) - 0.5) * lado)
        quanto = 0.5 * (faixa(x + 0.10 * y) + faixa(y - 0.10 * x + 20))
        trama = 0.035 * (np.sin(x * 2.1) * np.sin(y * 2.1)) + 0.03 * np.random.default_rng(6).standard_normal(x.shape).astype(np.float32)
        dobras = 0.10 * base.nuvens(31, 300, LARGURA, ALTURA)
        cor = (np.float32((240, 234, 222)) * (1 - quanto)[..., None] + np.float32(pano) * quanto[..., None]) * (0.80 + trama + dobras)[..., None]
        x0, y0, x1, y1 = TABUA
        raio = 52.0
        dx, dy = np.abs(x - (x0 + x1) / 2) - ((x1 - x0) / 2 - raio), np.abs(y - (y0 + y1) / 2) - ((y1 - y0) / 2 - raio)
        d = raio - np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) - np.minimum(np.maximum(dx, dy), 0)
        cor *= (1 - 0.62 * np.exp(-np.clip(-d, 0, 400) / 15) * (d < 0))[..., None]
        madeira = cv2.rotate(_madeira(LARGURA, ALTURA, 23, NOGUEIRA), cv2.ROTATE_90_CLOCKWISE).astype(np.float32)
        furo = 17.0 - np.hypot(x - 360, y - 108)
        sulco = np.exp(-((d - 30) / 5.2) ** 2)
        riscos = np.zeros(x.shape, np.float32)
        sorte = np.random.default_rng(14)
        for _ in range(26):
            cx, cy, comprido, giro = sorte.uniform(120, 600), sorte.uniform(180, 1140), sorte.uniform(40, 130), sorte.uniform(-0.5, 0.5)
            u, v = (x - cx) * math.cos(giro) + (y - cy) * math.sin(giro), (y - cy) * math.cos(giro) - (x - cx) * math.sin(giro)
            riscos = np.maximum(riscos, np.exp(-(v / 0.7) ** 2) * base.curva(comprido / 2, comprido / 2 - 16, np.abs(u)) * sorte.uniform(0.4, 1))
        luz, lustro = _com_o_relevo(7 * base.curva(0, 12, d) ** 0.6 - 7 * sulco - 9 * base.curva(-4, 2, furo) - 0.5 * riscos)
        cheia = 1.10 - 0.30 * np.clip(np.hypot((x - 250) / 560, (y - 470) / 900), 0, 1)
        madeira = madeira * (luz * cheia * (1 - 0.30 * sulco) * (1 - 0.10 * riscos))[..., None] + (lustro * 30)[..., None]
        madeira *= (1 - 0.80 * base.curva(-1, 3, furo))[..., None]
        cor += (madeira - cor) * np.clip(d * E + 0.5, 0, 1)[..., None]
        return np.clip(cor, 0, 255).astype(np.uint8)

    # --- O movimento ---

    def _linha(self, desde):
        """(o y do meio da faca, o giro dela): o giro balança um pouco, como na mão de alguém."""
        return faca_em(desde), math.radians(-3.5 + 5.5 * float(base.curva(-ANTES, RASPA * REVELACAO, desde)))

    @staticmethod
    def _por(tela, figura, sombra, x, y, giro, tamanho, some, cai):
        """Uma figurinha na tela (uint8), com a sombra, que se afasta dela enquanto ela cai (cai, px)."""
        alta, larga = figura.shape[:2]
        meio, c, s = (larga / 2, alta / 2), abs(math.cos(giro)), abs(math.sin(giro))
        para_x, para_y = (round(um * tamanho / 2 + (14 + cai) * E) for um in (larga * c + alta * s, larga * s + alta * c))
        x0, x1 = max(0, int(x * E) - para_x), min(LARGURA, int(x * E) + para_x)
        y0, y1 = max(0, int(y * E) - para_y), min(ALTURA, int(y * E) + para_y)
        if x1 <= x0 or y1 <= y0:
            return
        muda = cv2.getRotationMatrix2D(meio, math.degrees(giro), tamanho)
        muda[:, 2] += (x * E - meio[0] - x0, y * E - meio[1] - y0)
        caixa = (x1 - x0, y1 - y0)
        lugar = tela[y0:y1, x0:x1].astype(np.float32)
        da_sombra = muda.copy()
        da_sombra[:, 2] += ((4 + 0.5 * cai) * E, (7 + 0.8 * cai) * E)
        lugar *= (1 - 0.46 * some / (1 + cai / 26) * cv2.warpAffine(sombra, da_sombra, caixa))[..., None]
        figura = cv2.warpAffine(figura, muda, caixa, flags=cv2.INTER_LINEAR).astype(np.float32)
        lugar += (figura[..., :3] - lugar) * (figura[..., 3:] * (some / 255))
        tela[y0:y1, x0:x1] = np.clip(lugar, 0, 255).astype(np.uint8)

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo; escrever(quadro): põe a frase no quadro (uint8)."""
        desde = t - self.revela
        if desde >= REVELACAO:
            return imagem.astype(np.float32)
        tela = self.fundo.copy()
        escrever(tela)
        meio, giro = self._linha(desde)
        fio = lambda px: meio + LAMINA[1] + (px - 360) * math.tan(giro)
        for k, (nome, x, y, raio, gira) in enumerate(RODELAS):
            no_ar = 1 - min(1.0, max(0.0, (desde - CAI - CADA * k) / QUEDA))
            if no_ar >= 1:
                continue
            # A faca chega nela e a empurra: ela anda junto do fio, rodando, e um pouco para o lado.
            empurrada = max(0.0, fio(x) + raio * 0.80 - y) if desde > -ANTES else 0.0
            x, y = x + 16 * math.sin(empurrada / 90 + k), y + empurrada
            figura, sombra = self.figuras[nome, raio]
            self._por(tela, figura, sombra, x, y, gira + empurrada / (2.6 * raio) * (1 if k % 2 else -1), 1 + 0.55 * no_ar ** 2,
                      float(base.curva(1.0, 0.45, no_ar)), 60 * no_ar ** 2)
        if desde <= -ANTES:
            return tela
        # Atrás da faca, o vídeo; ela tapa a emenda.
        emenda = (meio - 20 + (np.arange(LARGURA) / E - 360) * math.tan(giro)) * E
        de, ate = (int(np.clip(v, 0, ALTURA)) for v in (emenda.min() - 1, emenda.max() + 2))
        tela[:de] = np.clip(imagem[:de], 0, 255)
        if ate > de:
            ja = np.clip(emenda[None] - np.arange(de, ate)[:, None] + 0.5, 0, 1)[..., None]
            tela[de:ate] = tela[de:ate] + (np.clip(imagem[de:ate], 0, 255) - tela[de:ate]) * ja
        self._por(tela, self.faca, self.sombra_da_faca, 360, meio, -giro, 1.0, 1.0, 10)
        return tela
