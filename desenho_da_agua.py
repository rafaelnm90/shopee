"""
A água da cena da frase do começo (desenho_da_cena.AGUA), para o que é de piscina ou de água (torneira, filtro, garrafa, aquário): a piscina
vista de cima num dia de sol, com a frase boiando nela e a teia de luz andando nos azulejos do fundo. Uma gota cai no meio da frase, e a
onda redonda que ela abre leva a frase e deixa o vídeo no lugar da água, que ainda balança um pouco e para.

A superfície é uma altura só (a marola de sempre mais as ondas da gota), e dela sai tudo: o quanto o fundo, a frase e o vídeo entortam, a
teia de luz (cada raio de sol cai um pouco para o lado, e onde vários caem juntos fica claro) e os brilhos do sol. A água é feita na metade
do tamanho do vídeo e aumentada; a frase, as gotas e o vídeo ficam no tamanho dele. Pedido do Rafael de 01/01/2027 (aberturas novas à vontade,
e cada uma também no robô): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.20                        # s, como em desenho_da_cena
# As medidas daqui para baixo são as da tela menor, 720x1280.
GOTA = (360.0, 520.0)                   # onde ela cai: no meio da frase
CAI_EM = 0.30                           # s da queda da gota: acaba na revelação
DE_PERTO = 0.79                         # o quanto ela vem de perto: no começo da queda, umas 5 vezes o tamanho com que bate na água
MAROLAS = 18                            # quantas ondas fazem a marola de sempre
DOBRA, FOCO_DA_LUZ = 74.0, 300.0        # px: o quanto a inclinação da água entorta o que está embaixo dela e o quanto ela junta a luz
NO_VIDEO = 1.9                          # quantas vezes mais ela entorta o vídeo que chega
ANEL, ENTRE_ANEIS = 860.0, 92.0         # px/s e px: a onda da gota, e a distância entre uma crista e a outra
LADRILHO, REJUNTE = 74.0, 3.4
BEIRA = 40                              # na metade do tamanho: a água de fora da tela, que também joga luz para dentro dela
SOSSEGO = 34.0                          # px em volta da frase em que a luz da água é mais fraca
SOL = (-0.085, -0.110)                  # a inclinação da água que joga o sol no olho de quem vê
DO_FUNDO, DO_REJUNTE, LISO = (104, 216, 236), (214, 247, 250), (122, 216, 238)
FUNDA = (6, 132, 184)                   # a água onde a luz não chega


class Agua:
    """A água de uma cena que se revela em `revela`; azulejos: o fundo de piscina; sem eles, a água limpa, do filtro e da garrafa."""

    def __init__(self, revela, azulejos=True):
        self.revela = revela
        # A metade do tamanho do vídeo, com a BEIRA em volta. x e y: o lugar de cada ponto na tela menor.
        self.alta, self.larga, self.ponto = ALTURA // 2 + 2 * BEIRA, LARGURA // 2 + 2 * BEIRA, 2 / E
        self.y = ((np.arange(self.alta, dtype=np.float32) - BEIRA + 0.5) * self.ponto)[:, None]
        self.x = ((np.arange(self.larga, dtype=np.float32) - BEIRA + 0.5) * self.ponto)[None]
        self.longe = np.hypot(self.x - GOTA[0], self.y - GOTA[1]).astype(np.float32)
        sorte = np.random.default_rng(23)
        comprimento = np.geomspace(84, 420, MAROLAS)
        para_onde = np.linspace(0, 2 * math.pi, MAROLAS, endpoint=False) * 5 + sorte.uniform(-0.25, 0.25, MAROLAS)
        vezes = 2 * math.pi / comprimento
        # (quantas voltas para o lado e para baixo, a altura, a pressa, de onde começa)
        self.marola = [(v * math.cos(a), v * math.sin(a), (0.013 + 0.013 * (c - 84) / 336) / v, 2.05 * math.sqrt(v * 60), f)
                       for v, a, c, f in zip(vezes, para_onde, comprimento, sorte.uniform(0, 6.28, MAROLAS))]
        self.fundo, self.funda = self._o_fundo(azulejos), self._onde_e_funda()
        # De onde cada ponto é lido: a água, na metade do tamanho, e a frase e o vídeo, no tamanho dele.
        linha, coluna = np.mgrid[0:self.alta, 0:self.larga].astype(np.float32)
        self.da_agua = coluna, linha
        linha, coluna = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
        self.do_video = coluna, linha
        self.folha = None                        # a frase já inteira, como uma folha que boia (_a_folha)
        # As gotas que a primeira levanta: (para onde, a pressa, o raio, quanto dura).
        self.gotas = [(giro + sorte.uniform(-0.16, 0.16), sorte.uniform(300, 760), sorte.uniform(3.5, 11), sorte.uniform(0.28, 0.50))
                      for giro in np.linspace(0, 2 * math.pi, 19, endpoint=False)]

    def _o_fundo(self, azulejos):
        """O fundo, de 0 a 255."""
        y, x = np.broadcast_arrays(self.y, self.x)
        if not azulejos:
            claro = 1 + 0.10 * np.exp(-((x - 300) / 420) ** 2 - ((y - 420) / 640) ** 2)
            return np.array(LISO, np.float32) * claro[..., None]
        sorte = np.random.default_rng(31)
        coluna, linha = np.floor(x / LADRILHO + 2.36).astype(int), np.floor(y / LADRILHO + 2.22).astype(int)
        tons = 1 + 0.055 * sorte.standard_normal((int(linha.max()) + 1, int(coluna.max()) + 1, 1)).astype(np.float32)
        frios = 1 + 0.022 * sorte.standard_normal((int(linha.max()) + 1, int(coluna.max()) + 1, 3)).astype(np.float32)
        do_meio = np.maximum(np.abs((x / LADRILHO + 2.36) % 1 - 0.5), np.abs((y / LADRILHO + 2.22) % 1 - 0.5)) * LADRILHO
        rejunte = np.clip((do_meio - (LADRILHO / 2 - REJUNTE / 2)) / self.ponto + 0.5, 0, 1)[..., None]
        quina = np.clip(1 - (LADRILHO / 2 - do_meio) / 9, 0, 1)[..., None] * (1 - rejunte)
        peca = np.array(DO_FUNDO, np.float32) * (tons * frios)[linha, coluna] * (1 - 0.10 * quina)
        return (peca * (1 - rejunte) + np.array(DO_REJUNTE, np.float32) * rejunte).astype(np.float32)

    def _onde_e_funda(self):
        """O quanto a água fica mais escura em cada ponto: mais embaixo e longe da frase."""
        quanto = 0.05 + 0.26 * self.y / 1280 + 0.18 * np.hypot(self.x / 720 - 0.42, self.y / 1280 - 0.36)
        return np.clip(quanto, 0, 1).astype(np.float32)[..., None]

    # ------------------------------------------------------------------ a superfície
    def _altura(self, t):
        """A altura da água em cada ponto, no segundo t: a marola de sempre e, depois da gota, os anéis dela."""
        alta = np.zeros((self.alta, self.larga), np.float32)
        for para_o_lado, para_baixo, quanto, pressa, comeca in self.marola:
            do_lado, de_baixo = para_o_lado * self.x + comeca - pressa * t, para_baixo * self.y
            alta += ((quanto * np.sin(do_lado)).astype(np.float32) * np.cos(de_baixo)
                     + (quanto * np.cos(do_lado)).astype(np.float32) * np.sin(de_baixo))
        depois = t - self.revela
        if depois > 0:
            # O anel da frente, forte, e dois atrás dele, mais devagar e mais fracos; todos se espalham e somem.
            for pressa, forca, atraso in ((1.0, 2.5, 0.0), (0.66, 1.5, 0.02), (0.40, 1.0, 0.05)):
                if depois > atraso:
                    passou = self.longe - ANEL * pressa * (depois - atraso)
                    larga = 62 + 92 * (depois - atraso)
                    some = math.exp(-(depois - atraso) / 0.62) * (1 - base.suave((depois - 0.72) / (REVELACAO - 0.72)))
                    alta += forca * some * np.exp(-(passou / larga) ** 2) * np.cos(passou * (2 * math.pi / ENTRE_ANEIS))
        return alta.astype(np.float32)

    def _inclinacao(self, t):
        """(para o lado, para baixo): quanto a água se inclina em cada ponto."""
        alta, passo = self._altura(t), 2 * self.ponto
        return (cv2.filter2D(alta, -1, np.float32([[-1, 0, 1]]) / passo, borderType=cv2.BORDER_REPLICATE),
                cv2.filter2D(alta, -1, np.float32([[-1], [0], [1]]) / passo, borderType=cv2.BORDER_REPLICATE))

    def _teia(self, lado, baixo):
        """
        A luz que chega ao fundo, perto de 1: cada raio cai um pouco para o lado, e onde vários se juntam fica claro. São dois raios por
        ponto, o segundo no meio de quatro: com um só, a grade deles aparece na água como uma trama fina.
        """
        foco, soma = FOCO_DA_LUZ / self.ponto, 0.0
        x, y = self.da_agua[0] - lado * foco, self.da_agua[1] - baixo * foco
        for x, y in ((x, y), (cv2.boxFilter(x, -1, (2, 2), anchor=(0, 0)), cv2.boxFilter(y, -1, (2, 2), anchor=(0, 0)))):
            coluna, linha = np.clip(x.astype(np.int32), 0, self.larga - 2), np.clip(y.astype(np.int32), 0, self.alta - 2)
            resto_x, resto_y = np.clip(x - coluna, 0, 1).ravel(), np.clip(y - linha, 0, 1).ravel()
            onde = (linha * self.larga + coluna).ravel()
            soma = soma + sum(np.bincount(onde + dy * self.larga + dx, peso, self.alta * self.larga) for dx, dy, peso in (
                (0, 0, (1 - resto_x) * (1 - resto_y)), (1, 0, resto_x * (1 - resto_y)), (0, 1, (1 - resto_x) * resto_y), (1, 1, resto_x * resto_y)))
        return cv2.GaussianBlur((soma / 2).reshape(self.alta, self.larga).astype(np.float32), (0, 0), 1.3)

    @staticmethod
    def _grande(campo):
        """O campo sem a BEIRA, no tamanho do vídeo."""
        return cv2.resize(campo[BEIRA:-BEIRA, BEIRA:-BEIRA], (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)

    @staticmethod
    def _os_brilhos(lado, baixo):
        """O sol nas cristas: onde a água se inclina do jeito certo."""
        return np.exp(-((lado - SOL[0]) ** 2 + (baixo - SOL[1]) ** 2) / (2 * 0.018 ** 2))

    # ------------------------------------------------------------------ a frase que boia
    def _a_folha(self, escrever, pronta):
        """
        A frase sozinha, tirada dela escrita no preto e no branco: (a faixa da tela em que ela está, a cor, o quanto ela tapa e, na metade do
        tamanho, a sombra dela no fundo e o sossego em volta dela, onde a luz é mais fraca, para ela ser lida), ou None sem frase nenhuma.
        """
        if self.folha is not None:
            return self.folha
        no_preto, no_branco = np.zeros((ALTURA, LARGURA, 3), np.uint8), np.full((ALTURA, LARGURA, 3), 255, np.uint8)
        escrever(no_preto)
        escrever(no_branco)
        linhas = np.flatnonzero((no_branco != 255).any(axis=(1, 2)))
        if not len(linhas):
            return None
        folga = round(30 * E)
        faixa = slice(max(0, linhas[0] - folga), min(ALTURA, linhas[-1] + folga))
        cor = no_preto[faixa].astype(np.float32)
        tapa = np.clip(1 - (no_branco[faixa].astype(np.float32) - cor).mean(2) / 255, 0, 1)
        sombra = np.zeros((self.alta, self.larga), np.float32)
        inteira = np.zeros((ALTURA, LARGURA), np.float32)
        inteira[faixa] = tapa
        sombra[BEIRA:-BEIRA, BEIRA:-BEIRA] = cv2.resize(inteira, (LARGURA // 2, ALTURA // 2), interpolation=cv2.INTER_AREA)
        # O sossego é um bloco só, igual na linha miúda e na parte forte: o quanto de tinta cada letra tem não conta.
        bloco = cv2.dilate(cv2.resize(sombra, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA) ** 0.5,
                           cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * round(SOSSEGO / self.ponto / 4) + 1,) * 2))
        sossego = cv2.resize(cv2.GaussianBlur(bloco, (0, 0), SOSSEGO * 0.42 / self.ponto / 4), (self.larga, self.alta),
                             interpolation=cv2.INTER_LINEAR)
        folha = faixa, cor, tapa, cv2.GaussianBlur(sombra, (0, 0), 4.6 / self.ponto), np.clip(sossego * 1.5, 0, 1)
        if pronta:
            self.folha = folha
        return folha

    def _a_agua(self, lado, baixo, teia, escrever, t):
        """A água com a frase, sem o vídeo, no tamanho dele, em float."""
        coluna, linha = self.da_agua
        dobra = DOBRA / self.ponto
        onde = coluna + dobra * lado, linha + dobra * baixo
        tela = cv2.remap(self.fundo, *onde, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        folha = self._a_folha(escrever, t >= self.revela)
        if folha:
            # Atrás da frase, os fios de luz ficam finos e fracos: o branco dela não some em cima deles.
            teia = teia - folha[4] * np.clip(teia - 1.05, 0, None) * 0.86
        luz = 0.58 + 0.42 * np.clip(teia, 0.15, 3.4) ** 1.18
        luz *= 1 + 0.8 * (lado * SOL[0] + baixo * SOL[1]) / 0.11
        if folha:
            longe = 13 / self.ponto, 22 / self.ponto           # a sombra cai para o lado do sol, torta como o fundo
            luz = luz * (1 - 0.28 * folha[4]) * (1 - 0.44 * cv2.remap(folha[3], onde[0] - longe[0], onde[1] - longe[1], cv2.INTER_LINEAR))
        tela = tela * (luz[..., None] * (1 - self.funda)) + np.array(FUNDA, np.float32) * (self.funda * (0.70 + 0.30 * teia)[..., None])
        tela = self._grande(tela)
        brilhos = self._grande(self._os_brilhos(lado, baixo))
        if folha:
            # A frase boia: entorta pouco, a luz da água passa por ela, e os brilhos quase não.
            faixa, cor, tapa = folha[:3]
            dobra = DOBRA * E * 0.20
            x = self.do_video[0][:len(tapa)] + dobra * self._grande(lado)[faixa]
            y = self.do_video[1][:len(tapa)] + dobra * self._grande(baixo)[faixa]
            cor, tapa = cv2.remap(cor, x, y, cv2.INTER_LINEAR), cv2.remap(tapa, x, y, cv2.INTER_LINEAR)
            tela[faixa] = tela[faixa] * (1 - tapa)[..., None] + cor
            brilhos[faixa] *= 1 - 0.8 * tapa
        return tela + (brilhos * 235)[..., None]

    # ------------------------------------------------------------------ o quadro
    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo; escrever(quadro): põe a frase no quadro (uint8)."""
        depois = t - self.revela
        lado, baixo = self._inclinacao(t)
        teia = self._teia(lado, baixo)
        if depois < 0:
            return self._as_gotas(self._a_agua(lado, baixo, teia, escrever, t), t)
        # O que o anel da frente já levou: a água dá lugar ao vídeo um pouco atrás da crista.
        frente = ANEL * depois * 1.02 - 26
        levou = self._grande(base.curva(frente, frente - 92, self.longe + 90 * lado).astype(np.float32))[..., None]
        tela = self._no_video(imagem, lado, baixo, teia, depois / REVELACAO)
        if levou.min() < 1:
            tela = tela * levou + self._a_agua(lado, baixo, teia, escrever, t) * (1 - levou)
        return self._as_gotas(tela, t)

    def _no_video(self, imagem, lado, baixo, teia, p):
        """O vídeo embaixo da água, na parte p (de 0 a 1) da revelação: entorta e ganha a luz e um pouco da cor dela, cada vez menos."""
        resta = float(1 - base.suave((p - 0.10) / 0.86))
        if resta < 0.004:
            return imagem.astype(np.float32)
        dobra = DOBRA * E * NO_VIDEO * resta
        video = cv2.remap(imagem, self.do_video[0] + dobra * self._grande(lado), self.do_video[1] + dobra * self._grande(baixo),
                          cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
        luz = self._grande(1 + 0.42 * resta * (np.clip(teia, 0, 2.6) - 1))[..., None]
        brilhos = self._grande(self._os_brilhos(lado, baixo))[..., None]
        return video * (luz * (1 - np.array((0.30, 0.05, 0.0), np.float32) * (resta * 0.8))) + brilhos * (210 * resta)

    # ------------------------------------------------------------------ as gotas
    def _as_gotas(self, tela, t):
        """A gota que cai, cada vez mais longe de quem olha, e as que ela levanta."""
        antes, depois = self.revela - t, t - self.revela
        if 0 < antes <= CAI_EM:
            q = (1 - antes / CAI_EM) ** 2
            raio = 20 / (1 - DE_PERTO * (1 - q))
            _uma_gota(tela, GOTA[0] + 70 * (1 - q), GOTA[1] - 150 * (1 - q), raio, 1.0, fora_de_foco=max(0.0, raio - 30) * 0.16)
        elif 0.02 <= depois < 0.52:
            for giro, pressa, raio, dura in self.gotas:
                q = depois / dura
                if q < 1:
                    anda = 34 + pressa * depois * (1 - 0.25 * q)
                    _uma_gota(tela, GOTA[0] + math.cos(giro) * anda, GOTA[1] + math.sin(giro) * anda,
                              raio * (1 + 1.1 * math.sin(math.pi * q)) * (1 - 0.35 * q), 1 - q ** 3)
        return tela


def _uma_gota(tela, x, y, raio, quanto, fora_de_foco=0.0):
    """Uma gota redonda em (x, y) da tela (float): uma lente, com o que está atrás dela de cabeça para baixo e o brilho do sol."""
    folga = raio + 3 * fora_de_foco + 3
    x0, x1 = max(0, int((x - folga) * E)), min(LARGURA, int((x + folga) * E))
    y0, y1 = max(0, int((y - folga) * E)), min(ALTURA, int((y + folga) * E))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dx, dy = xx / E - x, yy / E - y
    longe = np.hypot(dx, dy) / raio
    dentro = np.clip((1 - longe) * raio * E / (1 + 1.6 * fora_de_foco * E) + 0.5, 0, 1)[..., None] * quanto
    fundura = np.sqrt(np.clip(1 - longe ** 2, 0, 1))
    vira = -1.5 * (1.15 + 0.9 * (1 - fundura))
    # O que se vê na lente fica perto dela: só esse pedaço da tela é lido.
    de_x, ate_x = max(0, int((x - 3.2 * raio) * E)), min(LARGURA, int((x + 3.2 * raio) * E) + 1)
    de_y, ate_y = max(0, int((y - 3.2 * raio) * E)), min(ALTURA, int((y + 3.2 * raio) * E) + 1)
    atras = cv2.remap(np.clip(tela[de_y:ate_y, de_x:ate_x], 0, 255).astype(np.float32), ((x + dx * vira) * E - de_x).astype(np.float32),
                      ((y + dy * vira) * E - de_y).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    cor = atras * (0.62 + 0.52 * fundura)[..., None] + 26 * np.clip((dx + dy) / raio, 0, 1)[..., None]
    brilho = np.exp(-((dx / raio + 0.34) ** 2 + (dy / raio + 0.40) ** 2) / 0.020)
    brilho += 0.45 * np.exp(-((longe - 0.86) / 0.07) ** 2) * np.clip((dx + dy) / raio - 0.5, 0, 1)
    cor = cor + 255 * np.clip(brilho, 0, 1)[..., None]
    tela[y0:y1, x0:x1] = tela[y0:y1, x0:x1] * (1 - dentro) + np.clip(cor, 0, 255) * dentro
