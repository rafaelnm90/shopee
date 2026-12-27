"""
O calendário da cena da frase do começo (desenho_da_cena.FOLHINHA), para o que é da folga (chinelo, bermuda, cooler, churrasqueira, rede,
cadeira de praia): na parede, embaixo da frase dourada, a folhinha de arrancar; os dias da semana saem um a um até o sábado, a folha dele se
levanta, e atrás dela está o vídeo, em que a câmera entra.

Tudo é desenhado aqui: a parede de reboco, o bloco, o papel e as letras. A folha que voa é somada em passos bem juntos, para o borrão
de quem passa depressa não virar folhas fantasmas. No lugar da folha, o vídeo cobre a janela inteira o tempo todo, e o último quadro é o 1º
dele. Decisão do Claude pela P449 1 (27/12/2026): DECISOES.md, Shopee Vídeo.
"""
import math
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.05                        # s, como em desenho_da_cena
SEMANA, SABADO = ("SEG", "TER", "QUA", "QUI", "SEX"), "SÁB"
PASSO, DO_SABADO = 0.25, 0.42           # s entre uma folha arrancada e a outra; quanto o sábado fica na tela antes de se abrir
VOO, BORRAO, PASSOS = 0.42, 0.020, 7    # s de cada folha no ar; quanto do voo cada quadro junta, e em quantos passos
# O bloco, em px de 720x1280: a folha (a largura sai da altura), a cabeça vermelha em cima dela, o vão até a frase e até onde ele desce.
ALTA_DA_FOLHA, LARGA_POR_ALTA, CABECA, VAO, ATE = 340, 0.935, 44, 26, 874
MEIO = base.MEIO[0]
PAPEL, TINTA, VERMELHO, DO_SOL = (250, 246, 237), (36, 36, 42), (182, 44, 36), (250, 186, 62)
PAREDE = (38, 62, 88)                   # o azul da parede, no produto sem cor
CLARIDADE = 88.0                        # a da parede na cor do produto: escura, para o dourado da frase aparecer
LONGE = 900.0                           # px: a distância do olho à folha que se levanta


def tom_da_parede(cor):
    """A cor do produto como a tinta escura de uma parede; sem cor (branco, cinza, preto), o azul."""
    if not cor or max(cor) - min(cor) < 0.22 * max(cor):
        return PAREDE
    cor = np.array(cor, np.float32)
    cor = cor * (CLARIDADE / float(cor.max()))
    return tuple(np.round(cor + (float(cor.mean()) - cor) * 0.25))


def _letra(tamanho):
    pasta = os.path.join(os.path.dirname(os.path.abspath(base.__file__)), "midia", "estilos", "letras")
    return ImageFont.truetype(os.path.join(pasta, "Anton-Regular.ttf"), tamanho)


def _a_parede(cor):
    """A parede de reboco na cor dada, com a luz que vem do alto, à esquerda."""
    y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
    y, x = y / ALTURA, x / LARGURA
    massa = 0.6 * base.nuvens(61, 90 * E, LARGURA, ALTURA) + 0.4 * base.nuvens(62, 22 * E, LARGURA, ALTURA)
    dy, dx = np.gradient(cv2.GaussianBlur(massa, (0, 0), 2.0 * E))
    relevo = np.clip((-dx * 0.7 - dy) * 26, -1, 1)
    luz = 1.42 - 0.92 * np.clip(np.hypot(x - 0.24, (y - 0.12) * 1.25) / 1.15, 0, 1) + 0.045 * massa + 0.075 * relevo
    return np.clip(np.float32(cor)[None, None] * luz[..., None], 0, 255)


def _uma_folha(dia, larga, alta, do_sol=False):
    """A folha de um dia (RGB e o quanto cobre, float32): o papel com o nome grande; a do sábado, na cor do sol."""
    fibra = base.nuvens(71, 9 * E, larga, alta) * 1.6 + base.nuvens(72, 120 * E, larga, alta) * 3.0
    papel = np.float32(DO_SOL if do_sol else PAPEL)[None, None] + fibra[..., None]
    letra = Image.new("L", (larga, alta), 0)
    desenho, fonte = ImageDraw.Draw(letra), _letra(round(alta * 0.518))
    # O acento do sábado fica fora da conta da altura: as três letras no mesmo lugar em todas as folhas.
    caixa, sem = desenho.textbbox((0, 0), dia, font=fonte), desenho.textbbox((0, 0), dia.replace("Á", "A"), font=fonte)
    desenho.text((larga / 2 - (caixa[0] + caixa[2]) / 2, alta * 0.52 - (sem[1] + sem[3]) / 2), dia, font=fonte, fill=255)
    tinta = np.asarray(letra, np.float32)[..., None] / 255 * 0.965
    papel = papel * (1 - tinta) + np.float32(TINTA) * tinta
    de_lado, de_baixo = np.arange(larga, dtype=np.float32), np.arange(alta, dtype=np.float32)[::-1, None]
    beira = np.minimum(np.minimum(de_lado, de_lado[::-1])[None], de_baixo)
    papel = np.clip(papel * (1 - 0.10 * np.exp(-beira / (1.6 * E)))[..., None], 0, 255)
    return np.dstack([papel, np.ones((alta, larga), np.float32)]).astype(np.float32)


def _onde(matrizes, larga, alta, folga):
    """O pedaço da tela (y0, y1, x0, x1) em que a folha cai com essas matrizes, com a folga em volta."""
    cantos = np.float64([(0, 0, 1), (larga, 0, 1), (larga, alta, 1), (0, alta, 1)]).T
    pontos = np.hstack([(p := m @ cantos)[:2] / p[2] for m in matrizes])
    (x0, y0), (x1, y1) = pontos.min(1) - folga, pontos.max(1) + folga
    return max(0, int(y0)), min(ALTURA, int(y1) + 1), max(0, int(x0)), min(LARGURA, int(x1) + 1)


def _na_tela(folha, matriz, onde):
    """A folha no pedaço da tela: RGB já multiplicado e o quanto cobre."""
    y0, y1, x0, x1 = onde
    para_o_pedaco = np.float64([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]]) @ matriz
    return cv2.warpPerspective(folha, para_o_pedaco, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)


def _por(tela, folha, onde, sombra=0.0):
    """A folha (de _na_tela) em cima da tela, com a sombra dela embaixo."""
    y0, y1, x0, x1 = onde
    pedaco = tela[y0:y1, x0:x1]
    if sombra > 0:
        menor = cv2.resize(folha[..., 3], None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
        menor = cv2.warpAffine(menor, np.float32([[1, 0, 2.5 * E], [0, 1, 4.5 * E]]), menor.shape[::-1])
        escuro = cv2.resize(cv2.GaussianBlur(menor, (0, 0), 3.5 * E), (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
        pedaco *= 1 - sombra * escuro[..., None]
    pedaco *= 1 - folha[..., 3:]
    pedaco += folha[..., :3]


def _suave(p):
    return base.suave(min(1.0, max(0.0, p)))


class Folhinha:
    """O calendário de uma cena que se revela em `revela`, embaixo da frase, que acaba em `ate` (px da tela menor)."""

    def __init__(self, revela, ate, cor=None):
        self.revela = revela
        alto = ate + VAO + CABECA
        alta = min(ALTA_DA_FOLHA, ATE - alto)
        self.alta, self.larga = round(alta * E), round(alta * LARGA_POR_ALTA * E)
        self.x0, self.y0, self.cabeca = round(MEIO * E - self.larga / 2), round(alto * E), round(CABECA * E)
        self.saem = [revela - DO_SABADO - PASSO * (len(SEMANA) - 1 - k) for k in range(len(SEMANA))]
        self.folhas = [_uma_folha(dia, self.larga, self.alta) for dia in SEMANA] + [_uma_folha(SABADO, self.larga, self.alta, True)]
        self.parede = np.clip(self._com_o_bloco(_a_parede(tom_da_parede(cor))), 0, 255).astype(np.uint8)
        # O lugar da folha, com a sombra de dentro dele, para o vídeo aparecer atrás.
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
        de_dentro = np.minimum(np.minimum(x - self.x0, self.x0 + self.larga - x), np.minimum((y - self.y0) * 0.6, self.y0 + self.alta - y))
        self.fora = (de_dentro < 0).astype(np.float32)
        self.escuro = (1 - self.fora) * 0.55 * np.exp(-np.clip(de_dentro, 0, None) / (9 * E))

    def _com_o_bloco(self, parede):
        """A parede com a sombra do bloco, a cabeça vermelha, os grampos e as folhas do resto do mês, embaixo."""
        x0, y0, x1, y1 = self.x0, self.y0, self.x0 + self.larga, self.y0 + self.alta
        bloco = np.zeros((ALTURA, LARGURA), np.float32)
        bloco[y0 - self.cabeca:y1 + round(7 * E), x0:x1] = 1
        for anda, raio, forca in ((26, 20, 0.50), (8, 6, 0.42)):
            sombra = cv2.GaussianBlur(np.roll(bloco, (round(anda * E * 0.7), round(anda * E * 0.5)), (0, 1)), (0, 0), raio * E)
            parede = parede * (1 - forca * sombra[..., None] * np.float32((1.0, 0.96, 0.90)))
        for k in range(6, 0, -1):
            parede[y1 - 4:y1 + round(k * 1.15 * E), x0 + k % 2:x1 - k % 3] = np.float32(PAPEL) * (0.94 - 0.05 * (k % 2) - 0.03 * k)
        clara = np.linspace(1.10, 0.86, self.cabeca, dtype=np.float32)[:, None, None]
        parede[y0 - self.cabeca:y0, x0:x1] = np.float32(VERMELHO) * clara
        parede[y0 - 2:y0 + 1, x0:x1] *= 0.55
        for lado in (0.24, 0.76):
            cx, cy, meia = round(x0 + self.larga * lado), round(y0 - self.cabeca * 0.52), round(19 * E)
            cv2.line(parede, (cx - meia, cy + 3), (cx + meia, cy + 3), (92, 16, 12), round(4.4 * E), cv2.LINE_AA)
            cv2.line(parede, (cx - meia, cy), (cx + meia, cy), (206, 208, 214), round(3.4 * E), cv2.LINE_AA)
        return parede

    def _voando(self, k, p):
        """A matriz da folha k, arrancada, com p de 0 a 1 do voo dela: solta do bloco, vem para perto, gira e cai."""
        lado, q = (-1, 1, -1, 1, 1)[k % 5], p * p
        giro, cresce = math.radians(lado * (3 * _suave(p / 0.25) + 26 * q)), 1 + 0.30 * p
        cx = self.x0 + self.larga / 2 + lado * E * (18 * p + 150 * q)
        cy = self.y0 + self.alta / 2 + E * (-26 * math.sin(min(1, p / 0.30) * math.pi) + 980 * q)
        c, s = math.cos(giro) * cresce, math.sin(giro) * cresce
        meia_larga, meia_alta = self.larga / 2, self.alta / 2
        return np.float64([[c, -s, cx - c * meia_larga + s * meia_alta], [s, c, cy - s * meia_larga - c * meia_alta], [0, 0, 1]])

    def _levantada(self, angulo):
        """A matriz da folha presa em cima e levantada pelo pé (graus): o pé vem para perto de quem olha e sobe."""
        a = math.radians(angulo)
        perto = LONGE / (LONGE - self.alta / E * math.sin(a))
        pe, meia, cx = self.y0 + self.alta * math.cos(a) * perto, self.larga / 2 * perto, self.x0 + self.larga / 2
        de = np.float32([(0, 0), (self.larga, 0), (self.larga, self.alta), (0, self.alta)])
        para = np.float32([(self.x0, self.y0), (self.x0 + self.larga, self.y0), (cx + meia, pe), (cx - meia, pe)])
        return cv2.getPerspectiveTransform(de, para)

    def na_parede(self, escrever, t, sem_a_folha=False):
        """A parede com a frase e o bloco no segundo t. sem_a_folha: o lugar dela fica para o vídeo."""
        tela = self.parede.copy()
        escrever(tela)
        tela, x0, y0 = tela.astype(np.float32), self.x0, self.y0
        arrancadas = sum(t >= sai for sai in self.saem)
        if not sem_a_folha:
            p = (t - self.saem[-1]) / 0.26
            if arrancadas == len(SEMANA) and p < 1:         # o sábado chega com um pulinho
                vezes, cx, cy = 1 + 0.075 * math.sin(math.pi * p), x0 + self.larga / 2, y0 + self.alta / 2
                pulo = np.float64([[vezes, 0, cx - vezes * self.larga / 2], [0, vezes, cy - vezes * self.alta / 2], [0, 0, 1]])
                onde = _onde([pulo], self.larga, self.alta, 2)
                _por(tela, _na_tela(self.folhas[-1], pulo, onde), onde)
            else:
                tela[y0:y0 + self.alta, x0:x0 + self.larga] = self.folhas[arrancadas][..., :3]
        for k, sai in enumerate(self.saem):
            p = (t - sai) / VOO
            if 0 <= p < 1:
                juntas = [self._voando(k, min(1, max(0, p + (n / (PASSOS - 1) - 0.5) * BORRAO / VOO))) for n in range(PASSOS)]
                onde = _onde(juntas, self.larga, self.alta, round(40 * E))
                if onde[0] < onde[1] and onde[2] < onde[3]:
                    _por(tela, sum(_na_tela(self.folhas[k], matriz, onde) for matriz in juntas) / PASSOS, onde, 0.34 * (1 - p))
        return tela

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo."""
        if t <= self.revela:
            return self.na_parede(escrever, t)
        p = min(1.0, (t - self.revela) / REVELACAO)
        entra = _suave((p - 0.10) / 0.90)
        entra *= entra * (1.6 - 0.6 * entra)
        if entra >= 1:
            return imagem.astype(np.float32)
        # A câmera entra no lugar da folha, que cresce até passar da tela inteira.
        vezes = math.exp(math.log(max(LARGURA / self.larga, ALTURA / self.alta) * 1.02) * entra)
        cx, cy = self.x0 + self.larga / 2, self.y0 + self.alta / 2
        para_x, para_y = cx + (LARGURA / 2 - cx) * entra, cy + (ALTURA / 2 - cy) * entra
        # O vídeo é do tamanho que cobre esse lugar (o que passa da tela não conta), até o dele mesmo.
        meia_larga = min(self.larga * vezes / 2 + 2, max(para_x, LARGURA - para_x))
        meia_alta = min(self.alta * vezes / 2 + 2, max(para_y, ALTURA - para_y))
        do_video = max(2 * meia_larga / LARGURA, 2 * meia_alta / ALTURA)
        m = np.float32([[do_video, 0, para_x - do_video * LARGURA / 2], [0, do_video, para_y - do_video * ALTURA / 2]])
        tela = cv2.warpAffine(imagem.astype(np.float32), m, (LARGURA, ALTURA), flags=cv2.INTER_AREA if do_video < 1 else cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_REPLICATE)
        parede = self.na_parede(escrever, self.revela, sem_a_folha=True)
        frente = np.dstack([parede * self.fora[..., None], self.fora])
        escuro, angulo = self.escuro, 104 * _suave(p / 0.52) ** 1.15
        if angulo < 97:
            tudo = (0, ALTURA, 0, LARGURA)
            folha = _na_tela(self.folhas[-1], self._levantada(angulo), tudo)
            clara = 1.0 + 0.16 * math.sin(math.radians(angulo) * 1.6) - 0.34 * angulo / 97
            frente = frente * (1 - folha[..., 3:]) + np.dstack([np.minimum(folha[..., :3] * clara, 255), folha[..., 3]])
            escuro = escuro * (1 - folha[..., 3])
        m = np.float32([[vezes, 0, para_x - vezes * cx], [0, vezes, para_y - vezes * cy]])
        frente = cv2.warpAffine(frente.astype(np.float32), m, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        escuro = cv2.warpAffine(escuro.astype(np.float32), m, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        tela *= 1 - escuro[..., None] * (1 - entra)
        return tela * (1 - frente[..., 3:]) + frente[..., :3]
