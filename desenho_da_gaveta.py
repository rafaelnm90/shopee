"""
A gaveta da cena da frase do começo (desenho_da_cena.GAVETA), só no que guarda em gaveta: o organizador, a colmeia, o porta-talher, a
cômoda, o gaveteiro e o guarda-roupa. A frase fica na frente de uma gaveta de madeira, com o puxador dourado. Ela se abre, a câmera sobe
e olha para dentro, e o que está lá é o vídeo.

É uma cena em três dimensões feita de planos (o móvel, a frente da gaveta, os lados, o fundo dela e o puxador), vista por uma câmera que
vai da frente do móvel a cima da gaveta. O vídeo fica deitado no fundo dela, e, no fim, ele é a tela inteira. Os lados por dentro são
forrados na cor do produto. Pedido do Rafael (01/01/2027, aberturas novas, à vontade): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base
from desenho_da_porta import _com_o_relevo, _dentro, _ouro
from desenho_do_comercial import ruido
from desenho_em_planos import DA_TELA, FOCO, MEIO_X, MEIO_Y, por

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.22                        # s, como em desenho_da_cena
MEIO_DA_FRASE, LARGA_DO_TEXTO = 500, 488                # a frase na almofada, acima do puxador
# As medidas são as da tela menor, 720x1280; no mundo da cena (desenho_em_planos.py), a origem fica na frente da gaveta fechada.
FRENTE = (46, 262, 674, 902)            # x0, y0, x1, y1 da frente da gaveta fechada, na tela
DE_CIMA, DE_BAIXO = (46, -378, 674, 236), (46, 928, 674, 1568)          # as gavetas vizinhas, cortadas pela tela
MOLDURA = 46                            # a largura da moldura da frente, em volta da almofada, onde vai a frase
PUXADOR, SALTA = (360.0, 748.0, 214.0, 9.0), 26.0       # o meio, o comprimento e a meia grossura dele, e quanto ele sai da frente
GROSSA, LADO = 22.0, 14.0               # a grossura da frente e a dos lados
FUNDURA = 176.0                         # do alto da frente ao fundo da gaveta
LADO_MAIS_BAIXO = 34.0                  # quanto os lados são mais baixos que a frente
ANTES = 0.14                            # quantos s antes da revelação ela começa a andar
PARA = 0.88                             # em que parte da revelação ela para, toda aberta
NOGUEIRA = (112, 72, 46)
FORRO = (196, 186, 170)                 # o de dentro sem a cor do produto


def forro(cor):
    """A cor do produto como a de um tecido que forra a gaveta; sem cor (branco, preto), o linho."""
    if not cor or max(cor) - min(cor) < 0.20 * max(cor):
        return FORRO
    cor = np.array(cor, np.float32)
    cor = cor * (190.0 / float(cor.max()))
    return tuple(np.round(cor + (float(cor.mean()) - cor) * 0.25))


def _madeira(alta, larga, semente, tom):
    """A nogueira com os veios deitados, como na frente de uma gaveta (float): as fibras finas e os anéis largos, os do comercial da foto."""
    fibra = ruido(alta, larga, 1.9, semente, deitado=15)
    anel = np.sin(ruido(alta, larga, 3.2, semente + 60, deitado=6) * 4.2)
    luz = 1 + 0.085 * fibra + 0.085 * anel
    return np.float32(tom) * luz[..., None] + np.float32((9, 3, 0)) * np.clip(anel, 0, 1)[..., None]


class Gaveta:
    """A gaveta que se abre no segundo `revela`."""

    def __init__(self, revela, cor=None):
        self.revela, self.forro = revela, np.float32(forro(cor))
        x0, y0, x1, y1 = FRENTE
        self.meia, self.alto = (x1 - x0) / 2, MEIO_Y - y0               # metade da largura, e o alto da frente (y do mundo)
        self.pe, self.fundo = MEIO_Y - y1, self.alto - FUNDURA
        self.meio_de_dentro = self.meia - LADO
        # Deitado no fundo, o vídeo tem a largura de dentro dela; toda aberta, ele cabe inteiro para fora do móvel.
        self.comprida = 2 * self.meio_de_dentro * ALTURA / LARGURA
        self.sai = self.comprida + GROSSA + 8
        self.longe = FOCO * 2 * self.meio_de_dentro / (LARGURA / E)     # a câmera em cima: o vídeo enche a tela
        self.movel, self.frente = self._o_movel()
        # O topo da frente, com a grossura dela à vista: a mesma madeira, um pouco mais clara.
        self.topo = np.clip(_madeira(round(GROSSA * E) + 2, LARGURA, 9, np.float32(NOGUEIRA) * 1.22), 0, 255).astype(np.uint8)
        self.puxador, self.da_sombra = self._o_puxador()
        self.fechada = self._a_cena(None, 0.0, self._a_camera(0.0), self.frente)

    # --- A câmera ---

    def _a_camera(self, quanto):
        """(onde ela está, para a frente, para cima): de 0, na frente do móvel, a 1, em cima da gaveta aberta."""
        sobe = math.radians(90.0 * quanto)
        alvo = np.array([0.0, self.fundo * quanto, (self.sai - GROSSA - self.comprida / 2) * quanto])
        longe = FOCO + (self.longe - FOCO) * quanto
        return alvo + longe * np.array([0.0, math.sin(sobe), math.cos(sobe)]), \
            np.array([0.0, -math.sin(sobe), -math.cos(sobe)]), np.array([0.0, math.cos(sobe), -math.sin(sobe)])

    # --- As peças ---

    def _uma_frente(self, cor, relevo, x, y, caixa):
        """A frente de uma gaveta no desenho: a moldura saltada e a almofada lisa."""
        d = _dentro(x, y, caixa)
        relevo += 5.0 * base.curva(0, 6, d) - 4.4 * base.curva(MOLDURA - 9, MOLDURA + 5, d)
        # A folga escura em volta dela, e a sombra da moldura na almofada.
        cor *= (0.16 + 0.84 * base.curva(-1, 3.0, np.abs(d + 1.5)))[..., None]
        return d

    def _o_movel(self):
        """(o móvel sem a gaveta, com o vão escuro dela; a frente dela), os dois como na tela da gaveta fechada (uint8)."""
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) / E
        luz_da_sala = 1.10 - 0.34 * np.clip(np.hypot((x - 250) / 760, (y - 420) / 1150), 0, 1.3) ** 1.5
        prontas = []
        for semente, com_ela in ((40, False), (71, True)):
            cor, relevo = _madeira(ALTURA, LARGURA, semente, NOGUEIRA), np.zeros((ALTURA, LARGURA), np.float32)
            for caixa in ((FRENTE,) if com_ela else (DE_CIMA, DE_BAIXO)):
                d = self._uma_frente(cor, relevo, x, y, caixa)
                if com_ela:
                    # A almofada mais funda e mais escura, para o dourado da frase.
                    cor *= (1 - 0.46 * base.curva(MOLDURA - 2, MOLDURA + 8, d))[..., None]
                    cor *= (1 - 0.30 * np.exp(-np.clip(d - MOLDURA - 2, 0, 400) / 9) * base.curva(MOLDURA - 1, MOLDURA + 2, d))[..., None]
            luz, lustro = _com_o_relevo(relevo)
            cor = cor * (luz * luz_da_sala)[..., None] + (lustro * 20)[..., None]
            if not com_ela:
                cor *= (1 - 0.90 * base.curva(-1, 2, _dentro(x, y, FRENTE)))[..., None]
            prontas.append(np.clip(cor, 0, 255).astype(np.uint8))
        return prontas

    def _o_puxador(self):
        """(a barra dourada, a parte do desenho que ela tapa), e a sombra dela na madeira é pintada na frente."""
        cx, cy, comprido, meia = PUXADOR
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) / E
        fora = np.maximum(np.abs(x - cx) - (comprido / 2 - meia), 0)
        longe = np.hypot(fora, y - cy)
        tapa = np.clip((meia - longe) * E + 0.5, 0, 1)
        altura = (y - cy) / meia
        brilho = 0.52 + 0.42 * np.exp(-((altura + 0.42) / 0.26) ** 2) - 0.34 * np.clip(altura, 0, 1) + 0.10 * np.exp(-((altura - 0.72) / 0.16) ** 2)
        barra = np.clip(_ouro(np.clip(brilho, 0, 1)), 0, 255).astype(np.uint8)
        sombra = np.exp(-np.maximum(np.hypot(np.maximum(np.abs(x - cx - 7) - comprido / 2 + 12, 0), y - cy - 20) - 5, 0) / 9.0)
        pes = np.zeros_like(x)
        for lado in (-1, 1):
            pes = np.maximum(pes, np.clip((7.5 - np.hypot(x - cx - lado * (comprido / 2 - 26), y - cy)) * E, 0, 1))
        frente = self.frente.astype(np.float32) * (1 - 0.52 * sombra)[..., None]
        frente += (np.float32((150, 108, 50)) - frente) * pes[..., None]
        self.frente = np.clip(frente, 0, 255).astype(np.uint8)
        return barra, tapa

    # --- O movimento ---

    def _andou(self, t):
        """(quanto a gaveta saiu, de 0 a 1; quanto a câmera subiu, de 0 a 1)."""
        q = min(1.0, max(0.0, (t - self.revela + ANTES) / (PARA * REVELACAO + ANTES)))
        return 1 - (1 - q ** 1.7) ** 2.3, float(base.curva(0.02, 1.0, (t - self.revela) / REVELACAO))

    def _o_movel_com_a_sombra(self, saiu):
        """O móvel com a sombra da gaveta que saiu, na de baixo."""
        if saiu < 1:
            return self.movel
        desde = round(FRENTE[3] * E)
        y = np.arange(ALTURA - desde, dtype=np.float32) / E
        escura = 1 - 0.62 * min(1.0, saiu / 130) * (1 - base.curva(0, 40 + 0.55 * saiu, y))
        movel = self.movel.copy()
        movel[desde:] = (movel[desde:] * escura[:, None, None]).astype(np.uint8)
        return movel

    def _a_cena(self, imagem, saiu, camera, frente):
        """O móvel, a gaveta aberta em `saiu` (medida da cena) e o vídeo no fundo dela."""
        deitado, em_pe = (0, 0, 1), (0, -1, 0)
        tela = np.zeros((ALTURA, LARGURA, 3), np.float32)
        atras, costas = -GROSSA, saiu - GROSSA
        m, d = self.meia, self.meio_de_dentro
        por(tela, camera, self._o_movel_com_a_sombra(saiu), DA_TELA, (-MEIO_X, MEIO_Y, atras), (1, 0, 0), em_pe,
            [(-900, 1200, atras), (900, 1200, atras), (900, -2400, atras), (-900, -2400, atras)], borda=cv2.BORDER_REFLECT_101)
        alto_do_lado = self.alto - LADO_MAIS_BAIXO
        if costas > atras + 0.5:
            if imagem is not None:
                comeca = costas - self.comprida
                medida = np.array([[2 * d / LARGURA, 0, 0], [0, self.comprida / ALTURA, 0], [0, 0, 1.0]])
                por(tela, camera, imagem, medida, (-d, self.fundo, comeca), (1, 0, 0), deitado,
                    [(-d, self.fundo, max(atras, comeca)), (d, self.fundo, max(atras, comeca)), (d, self.fundo, costas),
                     (-d, self.fundo, costas)])
            # Os lados, forrados por dentro, escuros no fundo e perto do móvel; em cima deles, a madeira.
            fundo, perto = np.mgrid[0:64, 0:64].astype(np.float32) / 63
            pano = self.forro * (0.34 + 0.56 * (1 - fundo) ** 0.8 * (0.35 + 0.65 * base.curva(0, 0.5, perto)))[..., None]
            pano = np.clip(pano, 0, 255).astype(np.uint8)
            alta = alto_do_lado - self.fundo
            medida = np.array([[(costas - atras) / 63, 0, 0], [0, alta / 63, 0], [0, 0, 1.0]])
            madeira = np.full((4, 4, 3), np.clip(np.float32(NOGUEIRA) * 1.28, 0, 255).astype(np.uint8), np.uint8)
            for lado in (-1, 1):
                por(tela, camera, pano, medida, (lado * d, alto_do_lado, atras), deitado, em_pe,
                    [(lado * d, alto_do_lado, atras), (lado * d, alto_do_lado, costas), (lado * d, self.fundo, costas),
                     (lado * d, self.fundo, atras)])
                por(tela, camera, madeira, np.eye(3), (0, alto_do_lado, 0), (1, 0, 0), deitado,
                    [(lado * d, alto_do_lado, atras), (lado * m, alto_do_lado, atras), (lado * m, alto_do_lado, costas),
                     (lado * d, alto_do_lado, costas)])
            if camera[0][2] < costas:
                avesso = np.full((4, 4, 3), np.clip(np.float32(NOGUEIRA) * 0.72, 0, 255).astype(np.uint8), np.uint8)
                por(tela, camera, avesso, np.eye(3), (0, 0, costas), (1, 0, 0), em_pe,
                    [(-m, self.alto, costas), (m, self.alto, costas), (m, self.fundo, costas), (-m, self.fundo, costas)])
        por(tela, camera, self.topo, DA_TELA, (-MEIO_X, self.alto, costas), (1, 0, 0), deitado,
            [(-m, self.alto, costas), (m, self.alto, costas), (m, self.alto, saiu), (-m, self.alto, saiu)])
        if camera[0][2] > saiu:
            por(tela, camera, frente, DA_TELA, (-MEIO_X, MEIO_Y, saiu), (1, 0, 0), em_pe,
                [(-m, self.alto, saiu), (m, self.alto, saiu), (m, self.pe, saiu), (-m, self.pe, saiu)])
            if camera[0][2] > saiu + SALTA + 4:
                fora, (cx, cy, comprido, _) = saiu + SALTA, PUXADOR
                latao = np.full((4, 4, 3), np.uint8((206, 160, 84)), np.uint8)
                y = MEIO_Y - cy
                for onde in (cx - comprido / 2 + 26 - MEIO_X, cx + comprido / 2 - 26 - MEIO_X):     # os dois pés, da madeira à barra
                    por(tela, camera, latao, np.eye(3), (0, y, 0), (1, 0, 0), deitado,
                        [(onde - 5.5, y, saiu), (onde + 5.5, y, saiu), (onde + 5.5, y, fora), (onde - 5.5, y, fora)])
                por(tela, camera, self.puxador, DA_TELA, (-MEIO_X, MEIO_Y, fora), (1, 0, 0), em_pe,
                    [(-m, self.alto, fora), (m, self.alto, fora), (m, self.pe, fora), (-m, self.pe, fora)], self.da_sombra)
        return tela

    def _com_a_luz(self, imagem, saiu, acaba):
        """O vídeo no fundo da gaveta: escuro perto do móvel e nos cantos, e cada vez mais claro, até a luz dele."""
        z = saiu - GROSSA - self.comprida + np.arange(ALTURA, dtype=np.float32) * self.comprida / ALTURA
        para_fora = 0.24 + 0.76 * base.curva(-40, 430, z)
        para_fora *= 0.70 + 0.30 * base.curva(0, 110, saiu - GROSSA - z)
        x = np.arange(LARGURA, dtype=np.float32) * 2 * self.meio_de_dentro / LARGURA
        dos_lados = 0.72 + 0.28 * base.curva(0, 70, np.minimum(x, 2 * self.meio_de_dentro - x))
        luz = (para_fora + (1 - para_fora) * acaba)[:, None] * (dos_lados + (1 - dos_lados) * acaba)[None, :]
        return np.clip(imagem.astype(np.float32) * luz[..., None], 0, 255).astype(np.uint8)

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo; escrever(quadro): põe a frase no quadro (uint8)."""
        p = (t - self.revela) / REVELACAO
        if p >= 1:
            return imagem.astype(np.float32)
        if t <= self.revela - ANTES:
            quadro = np.clip(self.fechada, 0, 255).astype(np.uint8)
            escrever(quadro)
            return quadro.astype(np.float32)
        frente = self.frente.copy()
        escrever(frente)
        aberta, subiu = self._andou(t)
        saiu, acaba = aberta * self.sai, float(base.curva(0.35, 0.92, p))
        return self._a_cena(self._com_a_luz(imagem, saiu, acaba), saiu, self._a_camera(subiu), frente)
