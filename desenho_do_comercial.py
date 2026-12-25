"""
O desenho do comercial feito com a foto do anúncio (comercial_da_foto.py), quadro a quadro, num processo à parte, com o OpenCV.

O produto é a própria foto, recortada, de pé numa cena em três dimensões: a parede, a bancada, o sol, a sombra do que está entre
o sol e a cena (as folhas de uma palmeira, uma janela, uma persiana, um ramo) e a do próprio produto. A câmera anda, o produto tem
um pouco de volume e o fundo desfoca pela distância. Nada do produto é redesenhado: só a luz da cena passa por cima dele.

A medida da cena é o produto: 1 é a largura dele (no alto e estreito, a altura vale ALTURA_DO_PRODUTO). O x vai para a direita, o y
para cima e o z para a câmera; o produto fica em z = 0, com o pé em y = 0. As contas da luz são em luz linear, na ordem de cores
do OpenCV (BGR).

O produto que não fica de pé (o chinelo, a roupa dobrada) vai deitado numa mesa e visto de cima (CenarioDeCima): a mesma conta, com a
mesa no lugar da parede, logo atrás dele. O móvel vai no chão, que vem até a câmera, no lugar da bancada: em cima dela, uma cadeira
parecia de brinquedo (25/12/2026).

O plano (JSON): {"foto": o PNG do produto recortado, com transparência, "inclinacao": de quantos graus acima a foto o vê, "deitado" e
"no_chao": true ou false, "duracao": s, "escala": 1 (menor nos testes), "tomadas": [{"cenario": um de CENARIOS, "parede": "#rrggbb",
"lado": 1 ou -1 (para onde o sol vai), "semente": número, "comeca", "fim": s, "de", "ate": [x, y, z] da câmera, "olha", "olha_ate":
[x, y] para onde ela olha, "giro", "giro_ate": graus, "macia": true para a câmera sair e chegar devagar, "luz": {"chega": [s, duração]}
ou {"vai": [s, duração]}, para o sol que entra ou sai da cena}]}.
Pedido do Rafael (25/12/2026): DECISOES.md, Shopee Vídeo.

    python3 desenho_do_comercial.py PLANO.json SAIDA.mp4             o vídeo, sem som
    python3 desenho_do_comercial.py PLANO.json PASTA t1 t2 ...       só os quadros desses segundos, em PNG
"""
import json
import math
import os
import sys

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, QUADROS = base.LARGURA, base.ALTURA, base.QUADROS
# Os pedaços ao mesmo tempo e em quantos o vídeo é dividido: as tomadas de perto custam mais que as de longe.
PARTES, PEDACOS = 3, 12
ALTURA_DO_PRODUTO = 0.68                # a do produto alto e estreito: sobra o alto da tela para a frase
FOCO = 2700                             # px: a lente longa das fotos de produto
ATE_A_PAREDE, ATE_A_BEIRA = 0.62, 0.30  # do produto à parede, atrás dele, e à beira da bancada, na frente
# No chão, a parede fica mais longe (os pés de trás do móvel apareciam em cima dela), ele passa por baixo da câmera, e as tábuas são mais
# estreitas que as da bancada.
PAREDE_DO_CHAO, CHAO_NA_FRENTE, TABUAS_DO_CHAO = 1.10, 2.70, 21
# O volume do produto: quanto o meio dele vem para a frente. Mais que isso entortava a perna que passa na frente do assento da cadeira.
VOLUME, VOLUME_DEITADO, VOLUME_NO_CHAO = 0.10, 0.045, 0.02
ABERTURA = 0.045                        # da lente: quanto o que está longe do produto desfoca
FUNDURA, FATIAS = 0.34, 36              # do produto, para a sombra dele: a foto só mostra a frente; com 8, a da perna virava um pente
ESPESSURA = 0.055                       # do produto deitado na mesa e visto de cima


# --- As contas pequenas ---

def suave(x, de=0.0, ate=1.0):
    p = np.clip((np.asarray(x, np.float32) - de) / (ate - de), 0, 1)
    return p * p * (3 - 2 * p)


def linear(cor):
    """A cor "#rrggbb" em luz linear, em BGR."""
    return np.float32([(int(cor[i:i + 2], 16) / 255) ** 2.2 for i in (5, 3, 1)])


def unidade(vetor):
    vetor = np.asarray(vetor, np.float64)
    return vetor / np.linalg.norm(vetor)


def entre(uma, outra, p):
    return np.asarray(uma, np.float64) * (1 - p) + np.asarray(outra, np.float64) * p


def ruido(altura, largura, maciez, semente, deitado=1.0, de_pe=1.0, giro=0.0):
    """
    Manchas ao acaso, com média 0 e desvio 1: quanto maior a maciez, maiores. deitado e de_pe esticam as manchas nesse sentido (os
    veios da pedra e as fibras da madeira).
    """
    sorteio = np.random.default_rng(semente)
    fy = np.fft.fftfreq(altura)[:, None] * altura
    fx = np.fft.rfftfreq(largura)[None] * altura
    c, s = math.cos(giro), math.sin(giro)
    distancia = np.sqrt(((fx * c + fy * s) * deitado) ** 2 + ((fy * c - fx * s) * de_pe) ** 2)
    distancia[0, 0] = 1
    forma = (altura, largura // 2 + 1)
    ondas = (sorteio.standard_normal(forma) + 1j * sorteio.standard_normal(forma)) / distancia ** (maciez / 2)
    ondas[0, 0] = 0
    manchas = np.fft.irfft2(ondas, (altura, largura)).astype(np.float32)
    return manchas / (manchas.std() + 1e-9)


# --- As superfícies ---
# Cada uma devolve (o tom, que multiplica a cor; o relevo, para a luz do sol; e quanto do céu chega nos vãos dela).

def _reboco(altura, largura, semente):
    sorteio, relevo = np.random.default_rng(semente), ruido(altura, largura, 2.6, semente) * 0.5
    for k in range(5):                  # as passadas da desempenadeira, cada uma num pedaço e num sentido
        onde = suave(ruido(altura, largura, 3.4, semente + 20 + k), 0.1, 1.4)
        relevo += ruido(altura, largura, 2.7, semente + 40 + k, de_pe=4, giro=sorteio.uniform(-1.4, 1.4)) * onde * 0.8
    relevo = relevo * 3.1 + ruido(altura, largura, 1.2, semente + 7) * 0.08
    tom = 1 + ruido(altura, largura, 2.9, semente + 3) * 0.035 + ruido(altura, largura, 1.6, semente + 5) * 0.018
    return tom, relevo, 1 + cv2.GaussianBlur(relevo, (0, 0), 6) * 0.011


def _pedra(altura, largura, semente):
    veio = ruido(altura, largura, 2.3, semente, deitado=9)
    furos = cv2.GaussianBlur(suave(ruido(altura, largura, 1.5, semente + 3, deitado=5) + veio * 0.5, 2.3, 3.0), (0, 0), 1.1)
    grao = ruido(altura, largura, 1.0, semente + 2)
    tom = 1 + veio * 0.045 + ruido(altura, largura, 2.8, semente + 1) * 0.03 + grao * 0.015 - furos * 0.38
    return tom, veio * 0.42 + grao * 0.1 - furos * 3, 1 - furos * 0.35


def _madeira(altura, largura, semente, tabuas=7):
    sorteio, tom, relevo = np.random.default_rng(semente), np.ones((altura, largura), np.float32), np.zeros((altura, largura), np.float32)
    vaos = np.zeros((altura, largura), np.float32)
    for k in range(tabuas):
        a, b = round(k * largura / tabuas), round((k + 1) * largura / tabuas)
        fibra = ruido(altura, largura, 1.9, semente + k, de_pe=14)[:, a:b]
        anel = np.sin(ruido(altura, largura, 3.2, semente + 60 + k, de_pe=7)[:, a:b] * 5) * 0.5
        beira = np.minimum(np.arange(b - a), np.arange(b - a)[::-1]).astype(np.float32) * 3 * 950 / largura
        tom[:, a:b], relevo[:, a:b] = sorteio.uniform(0.82, 1.12) * (1 + fibra * 0.09 + anel * 0.07), fibra * 0.66
        vaos[:, a:b] = 1 - suave(beira, 2, 9)
    return tom * (1 - vaos * 0.75), relevo - vaos * 5.4, 1 - vaos * 0.6


def _marmore(altura, largura, semente):
    torto = ruido(altura, largura, 3.0, semente + 4)
    veios = np.zeros((altura, largura), np.float32)
    for k, (finura, forca) in enumerate(((0.030, 0.44), (0.055, 0.24), (0.018, 0.34))):
        linha = np.abs(ruido(altura, largura, 3.1, semente + 10 + k, deitado=1.6, giro=0.5) + torto * 0.12)
        veios += np.exp(-(linha / finura) ** 2) * suave(ruido(altura, largura, 3.0, semente + 30 + k), -0.3, 1.3) * forca
    nuvem = ruido(altura, largura, 2.9, semente + 1) * 0.03 + ruido(altura, largura, 1.4, semente + 2) * 0.006
    return 1 + nuvem - np.clip(veios, 0, 0.55), ruido(altura, largura, 2.8, semente + 5) * 0.10, np.ones((altura, largura), np.float32)


def _cimento(altura, largura, semente):
    manchas = ruido(altura, largura, 2.7, semente)
    poros = cv2.GaussianBlur(suave(ruido(altura, largura, 1.1, semente + 3), 3.0, 3.8), (0, 0), 1.3)
    grao = ruido(altura, largura, 0.9, semente + 2)
    tom = 1 + manchas * 0.055 + ruido(altura, largura, 2.0, semente + 1) * 0.03 + grao * 0.02 - poros * 0.35
    return tom, manchas * 0.5 + grao * 0.09 - poros * 3, 1 - poros * 0.3


def _assoalho(altura, largura, semente):
    return _madeira(altura, largura, semente, TABUAS_DO_CHAO)


SUPERFICIES = {"reboco": _reboco, "pedra": _pedra, "madeira": _madeira, "marmore": _marmore, "cimento": _cimento, "assoalho": _assoalho}


def com_o_sol(relevo, sol, forca=1.0):
    """Quanto do sol bate em cada ponto do relevo (1 = o plano liso). sol: a direção para ele, em (u, v, para fora)."""
    nu = -cv2.Sobel(relevo, cv2.CV_32F, 1, 0, ksize=3) / 8 * forca
    nv = -cv2.Sobel(relevo, cv2.CV_32F, 0, 1, ksize=3) / 8 * forca
    fora = 1 / np.sqrt(nu * nu + nv * nv + 1)
    return np.clip((nu * sol[0] + nv * sol[1] + sol[2]) * fora / max(sol[2], 0.12), 0, 2.2)


# --- O que faz sombra: moldes da luz, brancos onde o sol passa ---

def _folha_de_palmeira(molde, pe, angulo, tamanho, vento, fase, curva, foliolos=26):
    """vento: quanto ele verga a folha agora (_vento); fase: a do tremor de cada folíolo, que segue com o tempo."""
    pontos, (x, y) = [], pe
    for i in range(foliolos + 1):
        pontos.append((x, y, angulo))
        angulo += curva / foliolos + vento * 0.006 * i / foliolos
        x, y = x + math.cos(angulo) * tamanho / foliolos, y + math.sin(angulo) * tamanho / foliolos
    cv2.polylines(molde, [np.int32([[p[0] * 8, p[1] * 8] for p in pontos])], False, 0, max(1, round(len(molde) / 300)), cv2.LINE_AA, 3)
    for i, (x, y, angulo) in enumerate(pontos[2:], 2):
        parte = i / foliolos
        comprido = tamanho * 0.42 * math.sin(math.pi * min(1, 0.16 + parte * 0.86)) ** 0.8
        for lado in (-1, 1):
            para = angulo + lado * (1.05 - 0.55 * parte) + math.sin(fase + i * 0.55 + lado) * 0.035
            _folha(molde, (x, y), para, comprido, 0.054)


def _folha(molde, pe, angulo, comprido, gordura):
    """Uma folha pontuda, do pé à ponta, com a barriga antes do meio."""
    (x, y), c, s = pe, math.cos(angulo), math.sin(angulo)
    barriga = (x + c * comprido * 0.42, y + s * comprido * 0.42)
    largo = (-s * comprido * gordura, c * comprido * gordura)
    cantos = [(x, y), (barriga[0] + largo[0], barriga[1] + largo[1]), (x + c * comprido, y + s * comprido),
              (barriga[0] - largo[0], barriga[1] - largo[1])]
    cv2.fillPoly(molde, [np.int32(np.array(cantos) * 8)], 0, cv2.LINE_AA, 3)


def _ramo(molde, pe, angulo, tamanho, vento, fase, curva, folhas=15):
    """Um ramo fino, com pares de folhas arredondadas."""
    x, y = pe
    pontos = []
    for i in range(folhas * 2 + 1):
        pontos.append((x, y, angulo))
        angulo += curva / folhas / 2 + vento * 0.005 * i / folhas
        x, y = x + math.cos(angulo) * tamanho / folhas / 2, y + math.sin(angulo) * tamanho / folhas / 2
    cv2.polylines(molde, [np.int32([[p[0] * 8, p[1] * 8] for p in pontos])], False, 0, max(1, round(len(molde) / 400)), cv2.LINE_AA, 3)
    for i, (x, y, angulo) in enumerate(pontos[2::2]):
        for lado in (-1, 1):
            para = angulo + lado * 0.85 + math.sin(fase + i * 0.7 + lado) * 0.06
            comprido = tamanho * (0.165 - 0.07 * i / folhas)
            meio = (x + math.cos(para) * comprido / 2, y + math.sin(para) * comprido / 2)
            cv2.ellipse(molde, ((meio[0], meio[1]), (comprido, comprido * 0.33), math.degrees(para)), 0, -1, cv2.LINE_AA)


def _vento(t, k, pressa):
    return math.sin(t * pressa + k * 1.7) * 1.6 + math.sin(t * pressa * 2.3 + k) * 0.5


# As folhas de cada cena: (x e y do pé, para onde aponta, o tamanho, a curva, a pressa do vento), em partes do molde.
PALMEIRA = ((0.30, 0.10, 0.95, 0.46, 0.55, 0.9), (0.62, 0.02, 1.75, 0.44, 0.50, 1.15), (0.20, 0.42, 0.15, 0.36, 0.50, 1.0),
            (0.80, 0.57, 2.62, 0.34, 0.35, 0.85))
NA_JANELA = ((0.30, 0.30, 0.84, 0.26, -0.5, 0.8),)
RAMOS = ((0.18, 0.08, 0.72, 0.42, 0.45, 0.8), (0.66, 0.03, 2.05, 0.36, -0.40, 1.0), (0.78, 0.70, 3.45, 0.32, 0.5, 0.9))


def _palmeira(lado, t):
    molde = np.full((lado, lado), 255, np.uint8)
    for k, (x, y, angulo, tamanho, curva, pressa) in enumerate(PALMEIRA):
        vento = _vento(t, k, pressa)
        _folha_de_palmeira(molde, (x * lado, y * lado), angulo + vento * 0.022, tamanho * lado, vento, t * 1.6 + k, curva)
    return molde


def _ramos(lado, t):
    molde = np.full((lado, lado), 255, np.uint8)
    for k, (x, y, angulo, tamanho, curva, pressa) in enumerate(RAMOS):
        vento = _vento(t, k, pressa)
        _ramo(molde, (x * lado, y * lado), angulo + vento * 0.02, tamanho * lado, vento, t * 1.3 + k, curva)
    return molde


def _vidros(lado, linhas, colunas, vao):
    """A luz de uma janela de vidros quadrados, no meio do que a câmera vê."""
    molde = np.zeros((lado, lado), np.uint8)
    largo, alto, x0, y0 = 0.30 * lado, 0.44 * lado, 0.38 * lado, 0.18 * lado
    for i in range(colunas):
        for j in range(linhas):
            canto = (int(x0 + i * largo / colunas + vao * lado), int(y0 + j * alto / linhas + vao * lado))
            outro = (int(x0 + (i + 1) * largo / colunas - vao * lado), int(y0 + (j + 1) * alto / linhas - vao * lado))
            cv2.rectangle(molde, canto, outro, 255, -1, cv2.LINE_AA)
    return molde


def _janela(lado, t):
    molde = _vidros(lado, 3, 2, 0.012)
    for k, (x, y, angulo, tamanho, curva, pressa) in enumerate(NA_JANELA):
        vento = _vento(t, k, pressa)
        _folha_de_palmeira(molde, (x * lado, y * lado), angulo + vento * 0.03, tamanho * lado, vento, t * 1.6 + k, curva, 16)
    return molde


def _persiana(lado, t):
    """
    A luz de uma janela com a persiana aberta, que respira um pouco com o vento. Só o tamanho da janela: as frestas na tela inteira
    cobriam a parede, a bancada e o produto de listras, e o olho não achava o produto.
    """
    molde, abertas = np.zeros((lado, lado), np.uint8), 0.70 + 0.03 * math.sin(t * 0.7)
    passo, torta, esquerda, direita = 0.056 * lado, 0.02, 0.36 * lado, 0.68 * lado
    for k in range(8):
        y = 0.19 * lado + k * passo + math.sin(t * 0.8 + k * 0.4) * 0.0016 * lado
        faixa = [(esquerda, y), (direita, y + torta * lado), (direita, y + torta * lado + passo * abertas), (esquerda, y + passo * abertas)]
        cv2.fillPoly(molde, [np.int32(np.array(faixa) * 8)], 255, cv2.LINE_AA, 3)
    return molde


SOMBRAS = {"palmeira": _palmeira, "ramos": _ramos, "janela": _janela, "persiana": _persiana}

# --- Os cenários ---
# A parede e a bancada (a superfície, a cor da bancada), o que faz a sombra, para onde o sol vai (com o lado 1, para a direita, para
# baixo e para a parede), a cor do sol e a do céu, em luz linear e em BGR, quanto a beirada da sombra é macia (px do molde) e, com o
# produto deitado e visto de cima, quanto o molde anda (em partes dele) para o sol cair no produto, e não a sombra.
CENARIOS = {
    "pedra": {"parede": "reboco", "bancada": "pedra", "cor": "#cdbda4", "sombra": "palmeira", "vai": (0.62, -0.78, -0.52),
              "sol": (0.845, 1.10, 1.28), "ceu": (0.40, 0.344, 0.296), "macia": 4.5, "de_cima": (0.17, 0.06)},
    "madeira": {"parede": "reboco", "bancada": "madeira", "cor": "#a9784e", "sombra": "janela", "vai": (0.60, -0.70, -0.60),
                "sol": (0.74, 1.02, 1.34), "ceu": (0.36, 0.33, 0.29), "macia": 5.0, "de_cima": (0.0, 0.0)},
    "marmore": {"parede": "reboco", "bancada": "marmore", "cor": "#d9d6d1", "sombra": "ramos", "vai": (0.62, -0.78, -0.52),
                "sol": (0.95, 1.08, 1.18), "ceu": (0.45, 0.42, 0.39), "macia": 4.5, "de_cima": (0.02, 0.05)},
    "cimento": {"parede": "cimento", "bancada": "cimento", "cor": "#9b9a97", "sombra": "persiana", "vai": (0.60, -0.70, -0.60),
                "sol": (0.80, 1.05, 1.30), "ceu": (0.52, 0.47, 0.43), "macia": 5.0, "de_cima": (0.0, 0.0)},
}


class Camera:
    def __init__(self, lugar, olha, giro, escala):
        self.lugar = np.asarray(lugar, np.float64)
        para_tras = unidade(self.lugar - np.asarray(olha, np.float64))
        direita = unidade(np.cross([0, 1, 0], para_tras))
        cima = np.cross(para_tras, direita)
        c, s = math.cos(math.radians(giro)), math.sin(math.radians(giro))
        direita, cima = c * direita + s * cima, c * cima - s * direita
        self.giro, self.foco = np.stack([direita, -cima, -para_tras]), FOCO * escala
        self.lente = np.array([[self.foco, 0, LARGURA * escala / 2], [0, self.foco, ALTURA * escala / 2], [0, 0, 1.0]])

    def ve(self, origem, eixo_u, eixo_v):
        """Do ponto (u, v, 1) de um plano ao pixel da tela."""
        return self.lente @ self.giro @ np.stack([eixo_u, eixo_v, np.asarray(origem, np.float64) - self.lugar], 1)


class Plano:
    """Uma superfície da cena: a origem, os dois eixos e as duas texturas dela, a da luz do céu e a da luz do sol."""

    def __init__(self, origem, eixo_u, eixo_v, canto, por_unidade):
        self.origem, self.u, self.v = (np.asarray(v, np.float64) for v in (origem, eixo_u, eixo_v))
        self.na_textura = np.array([[por_unidade, 0, -canto[0] * por_unidade], [0, por_unidade, -canto[1] * por_unidade], [0, 0, 1.0]])
        self.ceu = self.sol = self.ocupa = None


class Sol:
    """A direção da luz e o molde da sombra, um quadrado de frente para ela, que cobre a cena inteira."""
    POR_UNIDADE, LADO = 420, 1500

    def __init__(self, vai, lado, escala, desvio=(0, 0)):
        self.vai = unidade((vai[0] * lado, vai[1], vai[2]))
        self.a = unidade(np.cross(self.vai, [0, 1, 0]))
        self.b = np.cross(self.a, self.vai)
        self.por_unidade, self.lado, self.para = self.POR_UNIDADE * escala, round(self.LADO * escala), lado
        self.meio = [(0.5 + anda) * self.lado for anda in desvio]

    def no_molde(self, plano):
        """Do ponto (u, v, 1) do plano ao pixel do molde."""
        k = self.por_unidade * self.para
        return np.array([[k * (plano.u @ self.a), k * (plano.v @ self.a), k * (plano.origem @ self.a) + self.meio[0]],
                         [-self.por_unidade * (plano.u @ self.b), -self.por_unidade * (plano.v @ self.b),
                          -self.por_unidade * (plano.origem @ self.b) + self.meio[1]], [0, 0, 1.0]])

    def de(self, x, y, z):
        """O pixel do molde de cada ponto (x, y, z)."""
        return ((x * self.a[0] + y * self.a[1] + z * self.a[2]) * self.por_unidade * self.para + self.meio[0],
                -(x * self.b[0] + y * self.b[1] + z * self.b[2]) * self.por_unidade + self.meio[1])


class Produto:
    """A foto recortada, de pé em z = 0: a cor em luz linear, o contorno e o volume (menos, no deitado na mesa)."""

    def __init__(self, caminho, inclinacao, volume=VOLUME):
        foto = cv2.imread(caminho, cv2.IMREAD_UNCHANGED)
        self.contorno = foto[:, :, 3].astype(np.float32) / 255
        self.cor = np.power(foto[:, :, :3].astype(np.float32) / 255, 2.2)
        self.altura, self.largura = self.contorno.shape
        dentro = self.contorno > 0.5
        linhas, colunas = np.where(dentro)
        self.esquerda, self.direita, self.alto = int(colunas.min()), int(colunas.max()), int(linhas.min())
        cheias = np.where(dentro.sum(1) > 0.03 * (self.direita - self.esquerda))[0]
        self.pe = float(cheias.max())
        self.por_unidade = max(self.direita - self.esquerda, (self.pe - self.alto) / ALTURA_DO_PRODUTO)
        self.meio, self.inclinacao = (self.esquerda + self.direita) / 2, inclinacao
        da_beira = cv2.distanceTransform(dentro.astype(np.uint8), cv2.DIST_L2, 5) / self.por_unidade
        self.volume = cv2.GaussianBlur(np.sqrt(np.clip(da_beira / 0.11, 0, 1)) * volume, (0, 0), 0.0026 * self.por_unidade + 0.3)
        self.na_foto = np.array([[self.por_unidade, 0, self.meio], [0, -self.por_unidade, self.pe], [0, 0, 1.0]])
        self.origem, self.u, self.v = np.zeros(3), np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
        self._menor = (cv2.resize(self.cor, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA),
                       cv2.resize(self.contorno, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))

    def pontos(self, camera, altura, largura):
        """O (x, y, z) do produto em cada pixel da tela: a parte mais perto da câmera anda mais, e ele deixa de parecer um papel."""
        volta = np.linalg.inv(camera.ve(self.origem, self.u, self.v))
        linha, coluna = np.mgrid[0:altura, 0:largura].astype(np.float32)
        x0, y0, fundo = (volta[i, 0] * coluna + volta[i, 1] * linha + volta[i, 2] for i in range(3))
        x0, y0 = (x0 / fundo).astype(np.float32), (y0 / fundo).astype(np.float32)
        x, y, z = x0, y0, None
        for _ in range(3):
            z = cv2.remap(self.volume, *self._px(x, y), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            x = (x0 + (camera.lugar[0] - x0) * z / camera.lugar[2]).astype(np.float32)
            y = (y0 + (camera.lugar[1] - y0) * z / camera.lugar[2]).astype(np.float32)
        return x, y, z

    def _px(self, x, y):
        return (x * self.por_unidade + self.meio).astype(np.float32), (self.pe - y * self.por_unidade).astype(np.float32)

    def na_tela(self, x, y, vezes):
        """(a cor, o contorno) em cada pixel da tela. vezes: quantos px da tela por px da foto (de longe, vai a foto menor)."""
        px, py = self._px(x, y)
        cor, contorno = self.cor, self.contorno
        if vezes < 0.62:
            (cor, contorno), px, py = self._menor, px / 2, py / 2
        cor = cv2.remap(cor, px, py, cv2.INTER_CUBIC if vezes > 0.9 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        contorno = cv2.remap(contorno, px, py, cv2.INTER_LINEAR, borderValue=0)
        return np.maximum(cor, 0), np.clip(contorno, 0, 1)[..., None]

    def _pegada(self, bancada, altura, largura):
        """Onde o produto encosta na bancada (0 a 1): embaixo dele e, o que sobe da bancada, cada vez menos."""
        colunas = np.arange(self.largura)
        dentro = self.contorno > 0.5
        ultimas = np.where(dentro.any(0), self.altura - 1 - np.argmax(dentro[::-1], 0), -1).astype(np.float32)
        vao = np.where(ultimas >= 0, (self.pe - ultimas) / self.por_unidade, 9).astype(np.float32)
        vao = cv2.GaussianBlur(vao[None], (0, 0), 0.0065 * self.por_unidade + 0.3)[0]
        # Na foto feita um pouco de cima, a beirada de baixo que sobe não está no ar: ela encosta na bancada mais atrás.
        inclinada = math.tan(math.radians(max(self.inclinacao, 1)))
        de_cima = float(suave(self.inclinacao, 6, 14))
        pegada, textura = np.zeros((altura, largura), np.float32), bancada.na_textura
        for i in range(largura):
            x = (i - textura[0, 2]) / textura[0, 0] * bancada.u[0] + bancada.origem[0]
            coluna = int(x * self.por_unidade + self.meio)
            if not 0 <= coluna < len(colunas) or vao[coluna] > 0.45:
                continue
            forca = de_cima + (1 - de_cima) * math.exp(-vao[coluna] / 0.035)
            frente = 0.034 - de_cima * vao[coluna] / inclinada
            de, ate = sorted((int(textura[1, 1] * z / bancada.v[2] + textura[1, 2]) for z in (min(-FUNDURA, frente - 0.1), frente)))
            pegada[max(0, de):max(0, ate), i] = forca
        return pegada

    def sombra(self, sol, bancada, altura, largura):
        """(quanto do sol chega na bancada com o produto no caminho, quanto do céu chega perto do pé dele), de 0 a 1."""
        livre, volta, vai = np.ones((altura, largura), np.float32), np.linalg.inv(bancada.na_textura), sol.vai
        chao_x = np.array([bancada.u[0], bancada.v[0], bancada.origem[0]])
        chao_z = np.array([bancada.u[2], bancada.v[2], bancada.origem[2]])
        for k in range(FATIAS + 1):         # o volume dele em fatias, mais finas na frente e no fundo
            z = -FUNDURA * k / FATIAS
            fina, atras = 1 - 0.10 * (2 * k / FATIAS - 1) ** 2, chao_z - np.array([0, 0, z])
            na_fatia = self.na_foto @ np.array([chao_x - atras * vai[0] / vai[2], -atras * vai[1] / vai[2] / fina, [0, 0, 1.0]])
            passa = 1 - cv2.warpPerspective(self.contorno, na_fatia @ volta, (largura, altura),
                                            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=0)
            livre = np.minimum(livre, passa)
        pegada, um = self._pegada(bancada, altura, largura), bancada.na_textura[0, 0]
        escuro = sum(cv2.GaussianBlur(pegada, (0, 0), raio * um) * forca for raio, forca in ((0.009, 0.72), (0.040, 0.45), (0.09, 0.25)))
        return cv2.GaussianBlur(livre, (0, 0), 0.0053 * um), 1 - np.clip(escuro, 0, 1) * 0.95

    def sombra_deitado(self, sol, mesa, altura, largura):
        """(quanto do sol, quanto do céu) chega na mesa em volta do produto deitado nela, de 0 a 1."""
        volta, vai, cobertos = np.linalg.inv(mesa.na_textura), sol.vai, []
        for k in range(7):                  # o volume dele em fatias, da mesa para cima
            anda = -ESPESSURA * k / 6 / vai[2]
            na_fatia = self.na_foto @ np.array([[1, 0, -anda * vai[0]], [0, -1, -anda * vai[1]], [0, 0, 1.0]])
            cobertos.append(cv2.warpPerspective(self.contorno, na_fatia @ volta, (largura, altura),
                                                flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=0))
        livre, um = 1 - np.max(cobertos, 0), mesa.na_textura[0, 0]
        escuro = sum(cv2.GaussianBlur(cobertos[0], (0, 0), raio * um) * forca
                     for raio, forca in ((0.008, 0.45), (0.030, 0.40), (0.085, 0.30)))
        return cv2.GaussianBlur(livre, (0, 0), 0.0062 * um), 1 - np.clip(escuro, 0, 1) * 0.92


class Cenario:
    """A parede, o tampo e a frente da bancada, com a sombra do produto já no lugar; no chão, a parede e o chão."""

    def __init__(self, tomada, produto, escala, no_chao=False):
        self.jeito, self.escala = CENARIOS[tomada["cenario"]], escala
        self.sol = Sol(self.jeito["vai"], tomada.get("lado", 1), escala)
        self.luz_do_sol, self.luz_do_ceu = np.float32(self.jeito["sol"]), np.float32(self.jeito["ceu"])
        semente, bancada, cor = tomada.get("semente", 5), self.jeito["bancada"], self.jeito["cor"]
        atras, na_frente = (PAREDE_DO_CHAO, CHAO_NA_FRENTE) if no_chao else (ATE_A_PAREDE, ATE_A_BEIRA)
        bancada, self.fundura = "assoalho" if no_chao and bancada == "madeira" else bancada, atras + na_frente
        self.parede = self._plano(self.jeito["parede"], tomada["parede"], (0, 0, -atras), (1, 0, 0), (0, -1, 0), (-1.5, -2.2),
                                  (3.0, 2.3), 760, semente)
        self.tampo = self._plano(bancada, cor, (0, 0, 0), (1, 0, 0), (0, 0, 1), (-1.5, -atras), (3.0, self.fundura),
                                 950, semente + 100)
        self.frente = None if no_chao else self._plano(bancada, cor, (0, 0, ATE_A_BEIRA), (1, 0, 0), (0, -1, 0), (-1.5, 0), (3.0, 1.7),
                                                       900, semente + 112)
        self.planos = tuple(plano for plano in (self.parede, self.tampo, self.frente) if plano)
        self._sombras(produto)

    def distancia(self, camera):
        """Da câmera ao produto, para a lente."""
        return math.hypot(camera.lugar[1] - 0.15, camera.lugar[2] - 0.03)

    def _plano(self, superficie, cor, origem, u, v, canto, tamanho, por_unidade, semente):
        por_unidade *= self.escala
        plano = Plano(origem, u, v, canto, por_unidade)
        altura, largura = int(tamanho[1] * por_unidade), int(tamanho[0] * por_unidade)
        para_o_sol, fora = -self.sol.vai, np.cross(plano.u, plano.v)
        fora = fora if fora @ para_o_sol > 0 else -fora
        de_frente = float(fora @ para_o_sol)
        tom, relevo, ceu = SUPERFICIES[superficie](altura, largura, semente)
        pintura = np.clip(linear(cor) * tom[..., None], 0, 1.5).astype(np.float32)
        bate = com_o_sol(relevo, (plano.u @ para_o_sol, plano.v @ para_o_sol, de_frente))
        plano.ceu = pintura * np.clip(ceu, 0.2, 1.4)[..., None] * self.luz_do_ceu
        plano.sol = pintura * bate[..., None] * self.luz_do_sol * (de_frente / 0.62)
        plano.ocupa = np.ones((altura, largura), np.float32)
        return plano

    def _sombras(self, produto):
        """A sombra do produto, o canto da parede e a beira da bancada, que pega mais luz."""
        livre, aberto = produto.sombra(self.sol, self.tampo, *self.tampo.sol.shape[:2])
        fundo = np.arange(len(self.tampo.sol), dtype=np.float32) / self.tampo.na_textura[1, 1]
        beira = 1 + 0.55 * np.exp(-((self.fundura - fundo) / 0.006) ** 2)[:, None, None]
        canto = (1 - 0.45 * np.exp(-fundo / 0.07))[:, None]
        self.tampo.sol *= (livre * aberto ** 0.85)[..., None] * beira
        self.tampo.ceu *= (aberto * canto)[..., None] * (beira * 0.5 + 0.5)
        alto = np.arange(len(self.parede.sol), dtype=np.float32) / self.parede.na_textura[1, 1] - 2.2
        self.parede.ceu *= (1 - 0.42 * np.exp(alto / 0.12))[:, None, None]
        if not self.frente:
            return
        desce = np.arange(len(self.frente.sol), dtype=np.float32) / self.frente.na_textura[1, 1]
        luz = (0.93 + 0.30 * np.exp(-(desce / 0.010) ** 2) - 0.38 * suave(desce, 0.15, 1.2))[:, None, None]
        self.frente.ceu, self.frente.sol = self.frente.ceu * luz, self.frente.sol * luz

    def molde(self, t, chegou=1.0):
        """Onde o sol passa em t (0 a 1). chegou: quanto dele já entrou na cena, de um lado ao outro, com a beirada macia."""
        lado = self.sol.lado
        molde = SOMBRAS[self.jeito["sombra"]](lado, t).astype(np.float32) / 255
        molde = cv2.GaussianBlur(molde, (0, 0), self.jeito["macia"] * self.escala)
        if chegou < 1:
            linha, coluna = np.mgrid[0:1:lado * 1j, 0:1:lado * 1j].astype(np.float32)
            onde = 0.12 + chegou * 0.88
            molde = molde * (1 - suave(coluna * 0.82 + (1 - linha) * 0.57, onde, onde + 0.26))
        return molde


class CenarioDeCima(Cenario):
    """O produto deitado numa mesa e visto de cima: uma superfície só, logo embaixo dele."""

    def __init__(self, tomada, produto, escala):
        self.jeito, self.escala = CENARIOS[tomada["cenario"]], escala
        self.sol = Sol(self.jeito["vai"], tomada.get("lado", 1), escala, self.jeito["de_cima"])
        self.luz_do_sol, self.luz_do_ceu = np.float32(self.jeito["sol"]), np.float32(self.jeito["ceu"])
        mesa = self._plano(self.jeito["bancada"], self.jeito["cor"], (0, 0, -ESPESSURA), (1, 0, 0), (0, -1, 0), (-1.35, -1.95),
                           (2.7, 3.3), 880, tomada.get("semente", 5) + 100)
        livre, aberto = produto.sombra_deitado(self.sol, mesa, *mesa.sol.shape[:2])
        mesa.sol *= (livre * aberto ** 0.6)[..., None]
        mesa.ceu *= aberto[..., None]
        self.planos = (mesa,)

    def distancia(self, camera):
        return camera.lugar[2]


class Filme:
    """O comercial: cada quadro dele, pelo plano."""
    DESFOQUES = ((1.6, 1), (4, 2), (9, 4), (20, 8))         # px da tela, e quanto a imagem encolhe para ir mais depressa
    NO_ESCURO = 0.34                                        # a luz do céu antes de o sol chegar

    def __init__(self, plano):
        self.plano, self.escala = plano, float(plano.get("escala", 1))
        self.largura, self.altura = round(LARGURA * self.escala), round(ALTURA * self.escala)
        self.produto = Produto(plano["foto"], float(plano.get("inclinacao", 0)),
                               VOLUME_DEITADO if plano.get("deitado") else VOLUME_NO_CHAO if plano.get("no_chao") else VOLUME)
        self._cenarios = {}
        for tomada in plano["tomadas"]:
            self.cenario(tomada)
        linha, coluna = np.mgrid[-1:1:self.altura * 1j, -1:1:self.largura * 1j].astype(np.float32)
        self.cantos = 1 - 0.20 * suave(np.sqrt(coluna ** 2 * 0.5 + linha ** 2 * 0.8), 0.55, 1.25)[..., None]
        sorteio = np.random.default_rng(9)
        self.poeira = sorteio.uniform([-0.8, -0.05, -0.45], [0.8, 1.25, 1.1], (60, 3))
        self.anda = sorteio.normal(0, 0.012, (60, 3)) + [0.012, 0.010, 0]
        self.fase = sorteio.uniform(0, 2 * math.pi, 60)

    def cenario(self, tomada):
        chave = tuple(str(tomada.get(campo)) for campo in ("cenario", "parede", "lado", "semente"))
        if chave not in self._cenarios:
            self._cenarios[chave] = CenarioDeCima(tomada, self.produto, self.escala) if self.plano.get("deitado") \
                else Cenario(tomada, self.produto, self.escala, bool(self.plano.get("no_chao")))
        return self._cenarios[chave]

    def tomada(self, t):
        return next((tomada for tomada in self.plano["tomadas"] if t < tomada["fim"] - 1e-6), self.plano["tomadas"][-1])

    def camera(self, tomada, t):
        p = min(1.0, max(0.0, (t - tomada["comeca"]) / (tomada["fim"] - tomada["comeca"])))
        p = p * p * (3 - 2 * p) if tomada.get("macia") else p
        # A respiração de quem segura a câmera: menos de 1% da tela.
        mao = np.array([math.sin(t * 1.3) + 0.5 * math.sin(t * 2.9 + 1), math.sin(t * 1.7 + 2) + 0.5 * math.sin(t * 3.1), 0]) * 0.0022
        olha = entre(tomada["olha"], tomada.get("olha_ate", tomada["olha"]), p)
        giro = float(entre(tomada.get("giro", 0), tomada.get("giro_ate", tomada.get("giro", 0)), p))
        return Camera(entre(tomada["de"], tomada["ate"], p) + mao, np.array([*olha, 0]) + mao * 0.4, giro, self.escala)

    def _luz(self, tomada, t):
        """(quanto do sol já está na cena, quanto da luz do céu)."""
        for campo, some in (("chega", False), ("vai", True)):
            if campo in (tomada.get("luz") or {}):
                comeca, dura = tomada["luz"][campo]
                p = min(1.0, max(0.0, (t - comeca) / dura))
                p = 1 - p if some else p
                return p, self.NO_ESCURO + (1 - self.NO_ESCURO) * float(suave(p, 0.05, 1.0))
        return 1.0, 1.0

    def quadro(self, t):
        """O quadro do segundo t, em RGB."""
        tomada = self.tomada(t)
        cenario, camera, (chegou, ceu) = self.cenario(tomada), self.camera(tomada, t), self._luz(tomada, t)
        molde = 0.10 * ceu + 0.90 * cenario.molde(t + tomada["comeca"], chegou)
        imagem, longe = self._cena(cenario, camera, molde, ceu)
        ate_o_produto = cenario.distancia(camera)
        imagem = self._desfocada(imagem, longe, camera, ate_o_produto)
        fora = 1 - self._com_o_produto(imagem, cenario, camera, molde, ceu)
        self._com_a_poeira(imagem, cenario.sol, camera, molde, t, ate_o_produto, fora)
        return self._revelada(imagem, t)

    def _cena(self, cenario, camera, molde, ceu):
        """(a parede e a bancada, ou a mesa, na tela, a que distância está cada pixel)."""
        tela, imagem, longe = (self.largura, self.altura), None, None
        linha, coluna = np.mgrid[0:self.altura, 0:self.largura].astype(np.float32)
        jeito = {"flags": cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP}
        for plano in cenario.planos:
            volta = np.linalg.inv(camera.ve(plano.origem, plano.u, plano.v))
            na_textura = plano.na_textura @ volta
            do_ceu, do_sol = (cv2.warpPerspective(luz, na_textura, tela, **jeito) for luz in (plano.ceu, plano.sol))
            ocupa = cv2.warpPerspective(plano.ocupa, na_textura, tela, **jeito)[..., None]
            passa = cv2.warpPerspective(molde, cenario.sol.no_molde(plano) @ volta, tela, borderMode=cv2.BORDER_REPLICATE, **jeito)
            cor = do_ceu * ceu + do_sol * passa[..., None]
            fundo = volta[2, 0] * coluna + volta[2, 1] * linha + volta[2, 2]
            ocupa = ocupa * (fundo > 0)[..., None]           # o que está atrás da câmera (o chão passa por baixo dela) não aparece
            distancia = np.abs(1 / np.where(np.abs(fundo) < 1e-6, 1e-6, fundo)).astype(np.float32)
            if imagem is None:
                imagem, longe = cor, distancia
            else:
                imagem, longe = imagem * (1 - ocupa) + cor * ocupa, np.where(ocupa[..., 0] > 0.5, distancia, longe)
        return imagem, longe

    def _desfocada(self, imagem, longe, camera, ate_o_produto):
        """O que está antes ou depois do produto perde a nitidez, como numa lente aberta."""
        borrao = ABERTURA * camera.foco * np.abs(1 / np.maximum(longe, 0.2) - 1 / ate_o_produto) / 2.6 / self.escala
        borrao = cv2.GaussianBlur(np.clip(borrao, 0, 20), (0, 0), 3 * self.escala)
        niveis, imagens = [0.0], [imagem]
        for raio, encolhe in self.DESFOQUES:
            menor = cv2.resize(imagem, None, fx=1 / encolhe, fy=1 / encolhe, interpolation=cv2.INTER_AREA) if encolhe > 1 else imagem
            menor = cv2.GaussianBlur(menor, (0, 0), max(0.3, raio * self.escala / encolhe))
            niveis.append(raio)
            imagens.append(cv2.resize(menor, (self.largura, self.altura), interpolation=cv2.INTER_LINEAR) if encolhe > 1 else menor)
        saida = np.zeros_like(imagem)
        for k in range(len(niveis) - 1):
            parte = np.clip((borrao - niveis[k]) / (niveis[k + 1] - niveis[k]), 0, 1)
            aqui = ((borrao >= niveis[k]) & ((borrao < niveis[k + 1]) | (k == len(niveis) - 2))).astype(np.float32)
            saida += imagens[k] * (aqui * (1 - parte))[..., None] + imagens[k + 1] * (aqui * parte)[..., None]
        return saida

    def _com_o_produto(self, imagem, cenario, camera, molde, ceu):
        x, y, z = self.produto.pontos(camera, self.altura, self.largura)
        cor, contorno = self.produto.na_tela(x, y, camera.foco / camera.lugar[2] / self.produto.por_unidade)
        px, py = (v.astype(np.float32) for v in cenario.sol.de(x, y, z))
        passa = cv2.remap(molde, px, py, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[..., None]
        luz = cenario.luz_do_ceu * 1.05 * ceu + cenario.luz_do_sol * 0.74 * passa
        imagem *= 1 - contorno
        imagem += cor * luz * contorno
        return contorno

    def _com_a_poeira(self, imagem, sol, camera, molde, t, ate_o_produto, fora):
        """
        Uns grãos de poeira que só aparecem onde o sol passa, e nunca na frente do produto: num chinelo preto, o grão claro parecia
        uma mancha (25/12/2026). fora: por pixel, quanto dele está fora do produto.
        """
        lugares = self.poeira + self.anda * t
        lugares = lugares + np.stack([np.sin(t * 0.7 + self.fase) * 0.01, np.cos(t * 0.5 + self.fase) * 0.012, 0 * self.fase], 1)
        for k, (a, b, longe) in enumerate((lugares - camera.lugar) @ camera.giro.T):
            if longe < 0.35:
                continue
            x, y = camera.foco * a / longe + self.largura / 2, camera.foco * b / longe + self.altura / 2
            raio = 1.1 * self.escala + min(16 * self.escala, 0.035 * camera.foco * abs(1 / longe - 1 / ate_o_produto))
            folga = int(raio * 2.2) + 2
            x0, y0, x1, y1 = int(x) - folga, int(y) - folga, int(x) + folga + 1, int(y) + folga + 1
            if x0 < 0 or y0 < 0 or x1 > self.largura or y1 > self.altura:
                continue
            u, v = (min(max(int(valor), 0), sol.lado - 1) for valor in sol.de(*lugares[k]))
            linha, coluna = np.mgrid[y0:y1, x0:x1]
            forca = molde[v, u] * 0.34 * min(0.7, 4.0 / (raio / self.escala) ** 1.6) * (0.6 + 0.4 * math.sin(t * 2 + self.fase[k]))
            ponto = (1 - suave(np.hypot(coluna - x, linha - y), raio * 0.35, raio * 1.3)) * forca
            imagem[y0:y1, x0:x1] += ponto[..., None] * fora[y0:y1, x0:x1] * np.float32([0.70, 0.88, 1.0])

    def _revelada(self, imagem, t):
        """Da luz à tela, como num filme: o claro dobra macio, sem estourar, com um brilho em volta e o grão da película."""
        claro = cv2.resize(np.maximum(imagem - 0.78, 0), None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
        brilho = cv2.GaussianBlur(claro, (0, 0), 6 * self.escala) + 0.6 * cv2.GaussianBlur(claro, (0, 0), 22 * self.escala)
        imagem = (imagem + cv2.resize(brilho, (self.largura, self.altura)) * 0.38) * self.cantos * 1.04
        joelho = 0.72
        dobra = joelho + (1 - joelho) * (1 - np.exp(-(np.maximum(imagem, joelho) - joelho) / (1 - joelho)))
        tela = np.power(np.where(imagem < joelho, np.maximum(imagem, 0), dobra), 1 / 2.2)
        cinza = tela.mean(2, keepdims=True)
        grao = np.random.default_rng(round(t * 1000)).standard_normal((self.altura, self.largura)).astype(np.float32)
        tela = cinza + (tela - cinza) * 1.06 + cv2.GaussianBlur(grao, (0, 0), 0.7)[..., None] * 0.010
        return (np.clip(tela, 0, 1) * 255 + 0.5).astype(np.uint8)[:, :, ::-1]


_prontas = {}


def _os_quadros(plano, de, ate):
    filme = _prontas.get("filme") or Filme(plano)
    for k in range(de, ate):
        yield filme.quadro(k / QUADROS)


def desenhar(plano, destino):
    """O vídeo inteiro em destino, sem som, em pedaços ao mesmo tempo. Devolve quantos quadros."""
    # Um núcleo só no preparo: os pedaços nascem deste processo, e as threads do OpenCV não passam para eles.
    cv2.setNumThreads(1)
    _prontas["filme"] = Filme(plano)        # preparado uma vez, para todos os pedaços
    try:
        return base.em_pedacos(_os_quadros, plano, max(2, round(plano["duracao"] * QUADROS)), destino, PARTES, PEDACOS)
    finally:
        _prontas.clear()


def main(argumentos):
    if len(argumentos) < 2:
        print(__doc__)
        return 2
    with open(argumentos[0], encoding="utf-8") as arquivo:
        plano = json.load(arquivo)
    if len(argumentos) > 2:
        os.makedirs(argumentos[1], exist_ok=True)
        filme = Filme(plano)
        for t in map(float, argumentos[2:]):
            cv2.imwrite(os.path.join(argumentos[1], f"q_{t:05.2f}.png"), filme.quadro(t)[:, :, ::-1])
    else:
        desenhar(plano, argumentos[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
