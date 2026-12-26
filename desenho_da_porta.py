"""
A porta da cena da frase do começo (desenho_da_cena.PORTA), para o que é da casa: a porta de entrada, pintada na cor do produto, com
as molduras, a maçaneta dourada e a frase nela. A maçaneta desce, a porta se abre para dentro, a luz da casa sai pela fresta, e a
câmera passa por ela e entra no vídeo.

A folha gira de verdade: um plano preso nas dobradiças da esquerda, visto por uma câmera que anda para a frente, com a frase pintada
nele. A folha, o batente e a parede ficam prontos uma vez; a cada quadro, só mudam o lugar deles e a luz. Decisão do Claude pela P449 1
(26/12/2026): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.10                        # s, como em desenho_da_cena
# As medidas daqui para baixo são as da tela menor, 720x1280.
FOLHA = (62, 84, 658, 1340)             # x0, y0, x1, y1 da porta fechada: o pé dela fica fora da tela
OLHO, FOCO = (360.0, 600.0), 1150.0     # o meio da vista e a distância da câmera à porta
VAO = 62.0                              # a grossura da parede, vista pelos lados do vão
ABERTA, ENTRA = 104.0, 560.0            # graus em que a porta para, e quanto a câmera anda até o fim
ALMOFADAS = ((106, 140, 612, 778), (106, 858, 612, 1262))       # os dois painéis da folha, dentro das molduras
MACANETA, ANTES, DESCE = (635.0, 664.0), 0.30, 26.0     # o eixo dela, quantos s antes ela começa a descer, e quantos graus
BATENTE = (229, 222, 208)
PINTURA, FUNDO_DA_COR = (31, 66, 74), 84.0              # a da porta sem a cor do produto, e quanto a dele escurece para o ouro aparecer
LUZ_DA_CASA = (255, 222, 172)
OURO = ((0.0, (92, 62, 24)), (0.20, (170, 124, 58)), (0.46, (226, 184, 106)), (0.60, (255, 240, 198)), (0.74, (214, 168, 90)),
        (1.0, (112, 76, 32)))


def tom_da_porta(cor):
    """A cor do produto como a pintura funda de uma porta de entrada; sem cor (branco, preto), o verde-petróleo."""
    if not cor or max(cor) - min(cor) < 0.22 * max(cor):
        return PINTURA
    cor = np.array(cor, np.float32)
    cor = cor * (FUNDO_DA_COR / float(cor.max()))
    return tuple(np.round(cor + (float(cor.mean()) - cor) * 0.12))


def _dentro(x, y, caixa):
    """A distância de cada ponto à beirada da caixa (px da tela menor): positiva dentro, com o canto em meia-esquadria."""
    x0, y0, x1, y1 = caixa
    return np.minimum(np.minimum(x - x0, x1 - x), np.minimum(y - y0, y1 - y))


def _com_o_relevo(altura):
    """A luz da rampa e do brilho num relevo (px da tela menor), com a lâmpada no alto, à esquerda."""
    em_y, em_x = np.gradient(altura, 1 / E)
    chapada = 1.0 - 0.62 * np.tanh(0.75 * (0.62 * -em_x + 0.80 * -em_y) * -1)
    lustro = np.exp(-((em_x * 0.62 + em_y * 0.80 - 0.42) / 0.20) ** 2)
    return chapada.astype(np.float32), lustro.astype(np.float32)


def _ouro(quanto):
    """A cor do latão polido, do escuro ao brilho, em cada ponto de 0 a 1."""
    pontos, cores = [p for p, _ in OURO], np.float32([cor for _, cor in OURO])
    return np.stack([np.interp(quanto, pontos, cores[:, c]) for c in range(3)], -1).astype(np.float32)


def _a_folha(tom):
    """A porta fechada, do alto ao pé (float, no tamanho do vídeo, com o que fica embaixo da tela): a pintura, as molduras e a luz."""
    alta = round(FOLHA[3] * E)
    y, x = np.mgrid[0:alta, 0:LARGURA].astype(np.float32) / E
    relevo = np.zeros((alta, LARGURA), np.float32)
    for caixa in ALMOFADAS:
        d = _dentro(x, y, caixa)
        # A moldura saltada em volta do painel, que fica mais fundo que a folha.
        relevo += 4.8 * base.curva(-9, -3, d) * base.curva(9, 1, d) - 3.4 * base.curva(1, 11, d)
    luz, lustro = _com_o_relevo(relevo)
    pincel = cv2.resize(base.nuvens(31, 5 * E, LARGURA, max(8, alta // 40), 1.0), (LARGURA, alta), interpolation=cv2.INTER_CUBIC)
    cor = np.float32(tom) * (luz * (1 + 0.018 * pincel))[..., None] + (lustro * 34)[..., None]
    # A folga escura em volta da folha e a luz da arandela, que cai do alto, à esquerda.
    folga = 0.34 + 0.66 * base.curva(0.5, 9, _dentro(x, y, FOLHA))
    arandela = 0.66 + 0.62 * np.exp(-(((x - 250) / 430) ** 2 + ((y - 210) / 640) ** 2))
    return np.clip(cor * (folga * arandela)[..., None] + (arandela - 0.66)[..., None] * np.float32((26, 20, 10)), 0, 255).astype(np.float32)


def _o_batente():
    """O batente de madeira clara em volta da porta (RGB já multiplicado, e quanto cobre), no tamanho do vídeo."""
    y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) / E
    fora = -_dentro(x, y, FOLHA)
    relevo = 4 * base.curva(0, 5, fora) - 3 * base.curva(13, 19, fora) + 5 * base.curva(30, 42, fora)
    luz, lustro = _com_o_relevo(relevo)
    arandela = 0.62 + 0.46 * np.exp(-(((x - 250) / 430) ** 2 + ((y - 210) / 640) ** 2))
    cor = (np.float32(BATENTE) * luz[..., None] + (lustro * 16)[..., None]) * arandela[..., None]
    cobre = np.clip(fora * E + 0.5, 0, 1)[..., None]
    return np.clip(cor, 0, 255) * cobre, cobre


def _a_macaneta(giro):
    """A maçaneta de latão com a chave embaixo, no giro pedido (graus): (a cor multiplicada, quanto cobre, a sombra), num recorte dela."""
    y, x = np.mgrid[0:round(230 * E), 0:round(190 * E)].astype(np.float32) / E
    x, y = x - 138, y - 62                                              # o eixo
    raio, volta = np.hypot(x, y), np.arctan2(y, x)
    escovado = 0.50 + 0.30 * np.cos(2 * volta + 0.9) + 0.06 * np.cos(5 * volta)

    def disco(r, quanto):
        beirada = np.exp(-((r - quanto + 3.0) / 1.7) ** 2)
        return np.clip((quanto - r) * E + 0.5, 0, 1), np.clip(escovado + 0.34 * beirada, 0, 1)

    cor, cobre = np.zeros((*x.shape, 3), np.float32), np.zeros(x.shape, np.float32)

    def por(quanto, tinta):
        nonlocal cor, cobre
        cor, cobre = cor * (1 - quanto[..., None]) + tinta * quanto[..., None], cobre + quanto * (1 - cobre)

    quanto, brilho = disco(raio, 19.0)
    por(quanto, _ouro(brilho))
    # A rosca da chave, com o buraco dela.
    da_chave = np.hypot(x, y - 78)
    quanto, brilho = disco(da_chave, 14.0)
    por(quanto, _ouro(brilho))
    buraco = np.maximum(np.clip((4.2 - np.hypot(x, y - 75)) * E + 0.5, 0, 1),
                        np.clip((2.0 - np.abs(x)) * E + 0.5, 0, 1) * np.clip((y - 75) * E, 0, 1) * np.clip((87 - y) * E, 0, 1))
    por(buraco, np.zeros((*x.shape, 3), np.float32) + np.float32((24, 16, 8)))
    # A alavanca, uma barra redonda que afina para a ponta, girada em volta do eixo.
    a = math.radians(giro)
    ao_longo, para_o_lado = -(x * math.cos(a) - y * math.sin(a)), x * math.sin(a) + y * math.cos(a)
    corre = np.clip(ao_longo, 0, 94)
    grossa = 9.4 - 2.4 * corre / 94
    longe = np.hypot(ao_longo - corre, para_o_lado)
    por(np.clip((grossa - longe) * E + 0.5, 0, 1), _ouro(np.clip(0.5 - 0.5 * para_o_lado / grossa, 0, 1)))
    sombra = cv2.warpAffine(cv2.GaussianBlur(cobre, (0, 0), 6 * E), np.float32([[1, 0, 6 * E], [0, 1, 11 * E]]), cobre.shape[::-1])
    return cor, cobre[..., None], sombra[..., None]


class Porta:
    """A porta de uma cena que se revela em `revela`; tom: a cor da pintura (RGB)."""

    def __init__(self, revela, tom):
        self.revela = revela
        self.folha = _a_folha(tom)
        self.batente, self.cobre = _o_batente()
        self.pronta = None              # a folha com a frase e a maçaneta já abaixada, feita quando ela começa a abrir

    def quanto_desceu(self, t):
        """A maçaneta, de 0 a 1: desce logo antes de a porta abrir."""
        return float(base.curva(self.revela - ANTES, self.revela - 0.04, t))

    def como_esta(self, t):
        """(quanto a porta girou, em graus, e quanto a câmera andou)."""
        p = min(1.0, max(0.0, (t - self.revela) / REVELACAO))
        girou, parada = (float(base.curva(-0.06, 0.97, q)) for q in (p, 0.0))
        return ABERTA * (girou - parada) / (1 - parada), ENTRA * float(base.curva(0.12, 1.0, p)) ** 1.5

    @staticmethod
    def _na_tela(x, y, fundo, andou):
        """O ponto (px da tela menor) a `fundo` da porta, visto pela câmera que andou, em px do vídeo."""
        perto = FOCO / max(40.0, FOCO + fundo - andou)
        return E * (OLHO[0] + (x - OLHO[0]) * perto), E * (OLHO[1] + (y - OLHO[1]) * perto)

    def _com_a_macaneta(self, folha, t):
        """Põe a maçaneta, do jeito que ela está em t, na folha (uint8)."""
        cor, cobre, sombra = _a_macaneta(DESCE * self.quanto_desceu(t))
        x0, y0 = round((MACANETA[0] - 138) * E), round((MACANETA[1] - 62) * E)
        alta, larga = min(cor.shape[0], folha.shape[0] - y0), min(cor.shape[1], LARGURA - x0)
        lugar = folha[y0:y0 + alta, x0:x0 + larga]
        fundo = lugar.astype(np.float32) * (1 - 0.50 * sombra[:alta, :larga])
        lugar[...] = np.clip(fundo * (1 - cobre[:alta, :larga]) + cor[:alta, :larga], 0, 255).astype(np.uint8)

    def _fechada(self, escrever, t):
        """A folha inteira (uint8) com a frase e a maçaneta de t. escrever(quadro): põe a frase no quadro (uint8)."""
        folha = self.folha.astype(np.uint8)
        escrever(folha[:ALTURA])
        self._com_a_macaneta(folha, t)
        return folha

    def _o_vao(self, quadro, andou):
        """Os lados do vão da parede, pintados na cor do batente e acesos pela luz de dentro."""
        x0, y0, x1, y1 = FOLHA
        frente = [self._na_tela(x, y, 0, andou) for x, y in ((x0, y1), (x0, y0), (x1, y0), (x1, y1))]
        fundo = [self._na_tela(x, y, VAO, andou) for x, y in ((x0, y1), (x0, y0), (x1, y0), (x1, y1))]
        for k, claro in ((0, 0.86), (1, 0.74), (2, 1.02)):
            mascara = np.zeros((ALTURA, LARGURA), np.uint8)
            pontos = np.float32([frente[k], frente[k + 1], fundo[k + 1], fundo[k]])
            cv2.fillPoly(mascara, [np.round(np.clip(pontos, -9000, 9000) * 8).astype(np.int32)], 255, cv2.LINE_AA, 3)
            onde = np.flatnonzero(mascara.any(1))
            if len(onde):
                a, b = onde[0], onde[-1] + 1
                quanto = (mascara[a:b, :, None] / 255).astype(np.float32)
                quadro[a:b] += (np.float32(BATENTE) * claro - quadro[a:b]) * quanto
        return quadro

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo."""
        if t <= self.revela:
            folha = self._fechada(escrever, t)[:ALTURA].astype(np.float32)
            return folha * (1 - self.cobre) + self.batente
        if self.pronta is None:
            self.pronta = self._fechada(escrever, self.revela).astype(np.float32)
        p, (giro, andou) = (t - self.revela) / REVELACAO, self.como_esta(t)
        acaba = float(base.curva(0.30, 1.0, p))
        # Os olhos vinham de fora, da noite: a casa chega clara e assenta, sem apagar o detalhe do produto branco.
        quadro = self._o_vao(base.mais_claro(imagem.astype(np.float32), 1 + 0.42 * (1 - acaba)), andou)
        x0, y0, x1, y1 = FOLHA
        larga, a = x1 - x0, math.radians(giro)
        ponta, fundo = x0 + larga * math.cos(a), larga * math.sin(a)
        de = np.float32([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]) * E
        ate = np.float32([self._na_tela(x0, y0, 0, andou), self._na_tela(ponta, y0, fundo, andou), self._na_tela(ponta, y1, fundo, andou),
                          self._na_tela(x0, y1, 0, andou)])
        aberto = np.ones((ALTURA, LARGURA, 1), np.float32)
        if ate[:, 0].max() > 0:
            # A folha escurece quando dá as costas para a arandela, e a ponta dela pega a luz de dentro.
            coluna = np.clip((np.arange(LARGURA, dtype=np.float32) / E - x0) / larga, 0, 1)
            acesa = (np.exp(-(1 - coluna) / 0.16) * float(base.curva(2, 22, giro)) * 0.55)[None, :, None]
            folha = self.pronta * (1 - 0.52 * float(base.curva(4, 80, giro)) + acesa) + np.float32(LUZ_DA_CASA) * (acesa * 0.42)
            so_ela = np.zeros(folha.shape[:2], np.float32)
            so_ela[round(y0 * E):, round(x0 * E):round(x1 * E)] = 1
            muda = cv2.getPerspectiveTransform(de, ate)
            cobre = cv2.warpPerspective(so_ela, muda, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR)[..., None]
            quadro = quadro * (1 - cobre) + cv2.warpPerspective(np.clip(folha, 0, 255) * so_ela[..., None], muda, (LARGURA, ALTURA),
                                                                flags=cv2.INTER_LINEAR)
            aberto = aberto * (1 - cobre)
        perto = FOCO / (FOCO - andou)
        if min(OLHO[0] - x0, x1 - OLHO[0]) * perto < LARGURA / E / 2 + 2 or (OLHO[1] - y0) * perto < OLHO[1] + 2:
            chega = np.float32([[perto, 0, E * OLHO[0] * (1 - perto)], [0, perto, E * OLHO[1] * (1 - perto)]])
            cobre = cv2.warpAffine(self.cobre, chega, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[..., None]
            quadro = quadro * (1 - cobre) + cv2.warpAffine(self.batente, chega, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR,
                                                           borderMode=cv2.BORDER_REPLICATE)
            aberto = aberto * (1 - cobre)
        # A luz de dentro, que sai pela fresta e se derrama em volta dela.
        pequeno = cv2.GaussianBlur(cv2.resize(aberto, (LARGURA // 12, ALTURA // 12), interpolation=cv2.INTER_AREA), (0, 0), 4.6)
        espalha = cv2.resize(pequeno, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)[..., None]
        return quadro + np.float32(LUZ_DA_CASA) * espalha * (0.46 * (1 - acaba) ** 1.4) * (1 - np.minimum(quadro, 255) / 255)
