"""
A palmilha da cena da frase do começo (desenho_da_cena.PALMILHA), para o calçado aberto (chinelo, slide, papete, sandália, rasteirinha,
tamanco): ele visto de cima, como quem vai calçar, na cor do produto, com a frase gravada na palmilha, no lugar da marca. Ele bate o pé três
vezes e sai andando da tela em dois passos, e o vídeo está no chão onde ele estava.

A folha do calçado (a sola, a palmilha e a tira, com o relevo e a luz do sol de cada uma) é desenhada uma vez, mais alta que a tela: a ponta
do pé só aparece quando ele anda. A cada quadro ela gira em volta do calcanhar, sobe e desce, com a sombra que se abre quando ela levanta.
Com a tira larga ou, no chinelo de dedo, com a tira em V. Nasceu num vídeo de papete do Claude, da pergunta do Rafael de 01/01/2027 ("Oq tem
haver essa abertura do terno abrindo com o chinelo?"): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.08                        # s, como em desenho_da_cena
# As medidas daqui para baixo são as da tela menor, 720x1280, com o zero DESCE px abaixo do alto dela na pose parada: assim a tira fica à
# vista embaixo da busca do app desde o começo.
DESCE = 112
ACIMA, ALTA = 588, 1990                 # a folha do calçado: o que fica acima da tela, e a altura toda
MEIO_DA_FRASE = 524                     # o meio da PLACA, na tela
LARGA_DO_TEXTO, MENORES = 404, (44, 36)                 # a frase cabe na PLACA, com a letra da parte forte e a do meio menores, se preciso
SOLA = ((337, -513), (460, -488), (567, -403), (637, -256), (657, -80), (650, 100), (627, 287), (603, 467), (593, 633), (595, 800), (587, 953),
        (547, 1087), (467, 1167), (363, 1193), (260, 1168), (181, 1090), (141, 960), (131, 800), (115, 633), (90, 467), (72, 287), (65, 100),
        (73, -80), (100, -256), (160, -403), (240, -488))
BEIRADA, VINCO = 30.0, 5.0              # a da sola em volta da palmilha, e o vinco entre as duas
PLACA = (363.0, 418.0, 250.0, 222.0)    # o meio e as metades do lugar da frase, sem o relevo da palmilha: x, y, largura, altura
CALCANHAR = (363.0, 1133.0)             # onde ele se apoia quando bate o pé
BATE = (-1.27, -0.87, -0.47)            # s, desde a revelação: as batidas do pé
LEVANTA = 0.20                          # s que a ponta leva para subir antes de cada uma
PASSO, PARADA = 0.42, 0.10              # s: quando o 1º passo acaba e quanto ele fica no chão
ANDA = (561.0, 1788.0)                  # quanto ele já desceu no fim de cada passo
SOL = np.array((-0.46, -0.52, 0.72), np.float32) / math.sqrt(0.46 ** 2 + 0.52 ** 2 + 0.72 ** 2)
SEM_COR = ((58, 62, 74), (186, 152, 124))               # a tira e a palmilha do produto sem cor que se diga


def tons(cor):
    """(a cor da tira, a da palmilha) pela cor do produto: escura na escura, clara na clara."""
    if not cor:
        return SEM_COR
    clara, cor = claro(cor), np.clip(np.array(cor, np.float32), 34, 232)
    if clara:
        return tuple(cor), tuple(cor * 0.72 + 255 * 0.28)
    return tuple(cor), tuple(cor * 0.62 + np.array((112, 110, 116), np.float32) * 0.38)


def claro(cor):
    """A palmilha do produto desta cor é clara a ponto de a frase ir no ouro fundo? A do sem cor é bege."""
    return not cor or float(np.dot(np.array(cor, np.float32), (0.299, 0.587, 0.114))) > 128


def _curva(pontos, trechos=40):
    """A curva fechada que passa pelos pontos."""
    p, t, saida = np.float32(pontos), np.linspace(0, 1, trechos, endpoint=False, dtype=np.float32)[:, None], []
    for k in range(len(p)):
        a, b, c, d = p[k - 1], p[k], p[(k + 1) % len(p)], p[(k + 2) % len(p)]
        saida.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.concatenate(saida)


def _linear(cor):
    return np.power(np.array(cor, np.float32) / 255, 2.2)


def _luz(altura):
    """A luz do sol no relevo (px do vídeo): 1 no plano."""
    para_baixo, para_o_lado = np.gradient(altura.astype(np.float32))
    return np.clip((SOL[2] - para_o_lado * SOL[0] - para_baixo * SOL[1]) / np.sqrt(para_o_lado ** 2 + para_baixo ** 2 + 1), 0, None) / SOL[2]


class Palmilha:
    """
    O calçado de uma cena que se revela em `revela`; cor: a do produto; dedo: a tira em V do chinelo de dedo. Num vídeo do Claude, as batidas
    do pé e o 1º passo caem na música dele (bate e passo, em segundos desde a revelação), e as cores são as da foto (pintura: tons).
    """

    def __init__(self, revela, cor=None, dedo=False, pintura=None, bate=BATE, passo=PASSO):
        self.revela, self.bate, self.passo = revela, tuple(bate), passo
        self.larga, self.alta, self.acima = LARGURA, round(ALTA * E), round(ACIMA * E)
        y, x = np.mgrid[0:self.alta, 0:self.larga].astype(np.float32)
        self.x, self.y = x / E, (y - self.acima) / E - DESCE
        tira, dentro = pintura or tons(cor)
        sola = self._cheia(_curva(SOLA))
        self.grao = base.nuvens(7, 2.0, self.larga, self.alta)
        corpo = self._palmilha(sola, _linear(tira), _linear(dentro), dedo)
        da_tira, tira = self._as_tiras(dedo), _linear(tira)
        corpo = self._com_a_tira(corpo, da_tira, tira)
        self.corpo = np.maximum(sola, da_tira)
        # O sol mais forte no alto, à esquerda.
        corpo = corpo * (1.26 - 0.40 * np.clip(np.hypot(self.x - 190, self.y - 180) / 1150, 0, 1))[..., None]
        self.cor = np.clip(255 * np.power(np.clip(corpo, 0, 1), 1 / 2.2), 0, 255).astype(np.float32)
        # As sombras dele no chão, na quarta parte do tamanho: a de perto, a de longe e a de quando ele está no ar.
        self.folga = 80
        pequeno = cv2.copyMakeBorder(cv2.resize(self.corpo, (round(self.larga / 4), round(self.alta / 4)), interpolation=cv2.INTER_AREA),
                                     *[self.folga // 4] * 4, cv2.BORDER_CONSTANT, value=0)
        self.sombras = [cv2.GaussianBlur(pequeno, (0, 0), raio * E / 4) for raio in (11, 23, 41)]
        self.com_a_frase = None                  # a folha com a frase já inteira
        del self.x, self.y, self.grao

    def _cheia(self, pontos):
        """O desenho fechado, cheio, de 0 a 1, no tamanho do vídeo."""
        mascara = np.zeros((self.alta * 2, self.larga * 2), np.uint8)
        cv2.fillPoly(mascara, [np.int32(np.round((pontos + (0, ACIMA + DESCE)) * E * 2 * 16))], 255, cv2.LINE_AA, 4)
        return cv2.resize(mascara, (self.larga, self.alta), interpolation=cv2.INTER_AREA).astype(np.float32) / 255

    def _palmilha(self, sola, da_tira, de_dentro, gominhos):
        """A sola e a palmilha, em luz linear, com o relevo de cada uma."""
        x, y = self.x, self.y
        da_beira = cv2.distanceTransform((sola > 0.5).astype(np.uint8), cv2.DIST_L2, 5) / E
        manchas = base.nuvens(9, 60 * E, self.larga, self.alta)
        # A beirada da sola: um cordão arredondado, na cor da tira.
        cordao = 20 * np.sqrt(np.clip(1 - (2 * np.clip(da_beira / BEIRADA, 0, 1) - 1) ** 2, 0, 1)) * (da_beira < BEIRADA)
        cor = da_tira * (0.16 + 0.92 * _luz(cv2.GaussianBlur(cordao * E, (0, 0), 1.5 * E) + self.grao * 0.5) * (1 + manchas * 0.015))[..., None]
        # A palmilha: fofa, mais alta perto da beirada, com o relevo dela menos onde vai a frase.
        longe = np.clip(da_beira - BEIRADA - VINCO, 0, None)
        placa = np.clip(1.5 - 1.5 * np.hypot((x - PLACA[0]) / PLACA[2], (y - PLACA[1]) / PLACA[3]) ** 5, 0, 1)
        relevo = self._gominhos(longe) if gominhos else self._ondas(longe)
        fofa = 50 * np.exp(-longe / 70) - 10 * np.exp(-longe / 6)
        altura = cv2.GaussianBlur(fofa * E, (0, 0), 1.4 * E) + relevo * (1 - placa) * E + self.grao * 0.22
        luz = _luz(altura) * (1 + manchas * 0.018) * (0.86 + 0.14 * base.curva(0, 86, longe))
        if gominhos:
            # O lugar da marca, no calcanhar: uma placa lisa, um pouco mais clara, com o vinco em volta. É nela que a frase vai.
            na_placa = np.hypot((x - PLACA[0]) / (PLACA[2] - 26), (y - PLACA[1]) / (PLACA[3] - 26)) ** 3
            luz = luz * (1 + 0.30 * np.clip((1 - na_placa) * 14, 0, 1)) * (1 - 0.42 * np.exp(-((na_placa - 1) / 0.055) ** 2))
        cor_de_dentro = de_dentro * (0.14 + 0.90 * luz)[..., None]
        e_dentro = base.curva(BEIRADA + VINCO - 0.8, BEIRADA + VINCO + 0.8, da_beira)[..., None]
        vinco = 1 - 0.72 * np.exp(-((da_beira - BEIRADA - VINCO / 2) / 3.6) ** 2)
        return (cor * (1 - e_dentro) + cor_de_dentro * e_dentro) * vinco[..., None]

    def _ondas(self, longe):
        """O relevo fino, em ondas, da palmilha de borracha macia."""
        vai = 7.4 * np.sin(2 * np.pi * self.x / 52 + 0.9 * np.sin(self.y / 140))
        return cv2.GaussianBlur(np.sin(2 * np.pi * (self.y + vai) / 15.7) * base.curva(14, 54, longe), (0, 0), 0.8 * E)

    def _gominhos(self, longe):
        """Os gomos fofos do chinelo de dedo: um desenho de colmeia, cada gomo alto no meio."""
        lado = 96.0
        x, y = self.x / lado, self.y / (lado * 0.866)
        perto = np.full(x.shape, 9.0, np.float32)
        segundo = perto.copy()
        linha = np.floor(y)
        for dy in (-1, 0, 1, 2):
            da_linha = linha + dy
            desvio = (da_linha % 2) * 0.5
            coluna = np.round(x - desvio)
            for dx in (-1, 0, 1):
                longe_dele = np.hypot(x - (coluna + dx + desvio), (y - da_linha) * 0.866)
                segundo = np.minimum(segundo, np.maximum(perto, longe_dele))
                perto = np.minimum(perto, longe_dele)
        do_vale = np.clip((segundo - perto) / 0.62, 0, 1)
        return cv2.GaussianBlur((9.5 * np.sqrt(do_vale) * base.curva(0, 46, longe)).astype(np.float32), (0, 0), 1.6 * E)

    def _as_tiras(self, dedo):
        """O desenho da tira por cima do pé, de 0 a 1: a larga ou a em V."""
        if dedo:
            mascara = np.zeros((self.alta, self.larga), np.uint8)
            t = np.linspace(0, 1, 90)[:, None]
            for ponta, meio in (((-6, 196), (150, -160)), ((738, 208), (598, -130))):
                # Do meio dos dedos para o lado do pé, cada vez mais larga.
                caminho = (1 - t) ** 2 * np.float32((322, -330)) + 2 * t * (1 - t) * np.float32(meio) + t ** 2 * np.float32(ponta)
                for (cx, cy), q in zip(caminho, t[:, 0]):
                    raio = round(float((26 + 42 * q ** 0.8) * E))
                    cv2.circle(mascara, (round(float(cx * E)), round(float((cy + ACIMA + DESCE) * E))), raio, 255, -1)
            dentro = cv2.dilate((self._cheia(_curva(SOLA)) > 0.5).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=round(5 * E))
            return cv2.GaussianBlur((mascara * dentro).astype(np.float32) / 255, (0, 0), 0.75 * E)
        u = (self.x - 361) / 298
        tras, frente = 137 + 100 * u * u, -287 + 70 * u * u
        larga = cv2.dilate((self._cheia(_curva(SOLA)) > 0.5).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=round(6 * E))
        faixa = ((self.y < tras) & (self.y > frente) & (larga > 0)).astype(np.uint8)
        # Os cantos arredondados, como a borracha moldada.
        raio = round(60 * E) | 1
        faixa = cv2.morphologyEx(faixa, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (raio, raio)))
        return cv2.GaussianBlur(faixa.astype(np.float32), (0, 0), 0.75 * E)

    def _com_a_tira(self, cor, tira, da_tira):
        """A tira por cima da palmilha: o arco dela, com o lábio nas beiradas, a costura e a sombra que ela deixa embaixo."""
        def sombra(dx, dy, borrao):
            anda = cv2.warpAffine(tira, np.float32([[1, 0, dx * E], [0, 1, dy * E]]), (self.larga, self.alta))
            return cv2.GaussianBlur(anda, (0, 0), borrao * E)
        cor = cor * ((1 - 0.80 * sombra(3, 9, 10)) * (1 - 0.42 * sombra(9, 31, 31)) * (1 - 0.45 * sombra(0, 0, 6)))[..., None]
        da_beira = cv2.distanceTransform((tira > 0.5).astype(np.uint8), cv2.DIST_L2, 5) / E
        u = (self.x - 361) / 298
        arco = np.minimum(200 * np.sqrt(np.clip(1 - (u * 0.955) ** 2, 0.02, 1)), 46 * np.sqrt(np.clip(da_beira, 0, 80) / 80) + 150)
        labio = 10 * np.sqrt(np.clip(1 - (1 - np.clip(da_beira / 17, 0, 1)) ** 2, 0, 1))
        manchas = base.nuvens(12, 40 * E, self.larga, self.alta)
        luz = _luz(cv2.GaussianBlur(arco * E, (0, 0), 7 * E) * 0.72 + cv2.GaussianBlur(labio * E, (0, 0), 1.1 * E) + self.grao * 0.55)
        brilho = np.exp(-((u + 0.30) / 0.34) ** 2) * 0.016 * base.curva(7, 110, da_beira) * np.clip(luz, 0, 1.2)
        costura = 1 - 0.34 * np.exp(-((da_beira - 11) / 1.5) ** 2) * (np.sin((self.x + self.y) / 2.6) > -0.35)
        pintada = da_tira * (0.15 + 0.95 * luz * (1 + manchas * 0.012))[..., None] + np.array((0.80, 0.88, 1.0), np.float32) * brilho[..., None]
        return cor * (1 - tira[..., None]) + pintada * costura[..., None] * tira[..., None]

    # ------------------------------------------------------------------ o movimento
    def onde(self, t):
        """(quanto desceu na tela, o quanto está no ar, o giro em graus, se o calcanhar está no chão) no segundo t."""
        depois = t - self.revela
        if depois < 0:
            alto = 0.0
            for bate in self.bate:               # a ponta sobe devagar e bate de uma vez
                if bate - LEVANTA < depois < bate:
                    p = (depois - bate + LEVANTA) / LEVANTA
                    alto = base.suave(p / 0.72) if p < 0.72 else 1 - ((p - 0.72) / 0.28) ** 2.2
            return 0.0, alto, -0.7 * alto, True
        if depois < self.passo:
            p = depois / self.passo
            return ANDA[0] * base.suave(p), math.sin(math.pi * p) * 1.5, 2.2 * math.sin(math.pi * p), False
        if depois < self.passo + PARADA:
            return ANDA[0], 0.0, 0.0, False
        p = min(1.0, (depois - self.passo - PARADA) / (REVELACAO - 0.06 - PASSO - PARADA))
        return ANDA[0] + (ANDA[1] - ANDA[0]) * p ** 1.75, math.sin(math.pi * min(1, p * 0.8)) * 1.8, -2.6 * math.sin(math.pi * p * 0.7), False

    def _camada(self, folha, t, menor):
        """
        O calçado do segundo t, na tela `menor` vezes menor: (o que passa do chão por ele e pela sombra dele, o que ele põe por cima), ou None
        quando ele já saiu dela.
        """
        desceu, alto, giro, apoiado = self.onde(t)
        if desceu > ALTURA / E + 560:
            return None
        tamanho = (LARGURA // menor, ALTURA // menor)
        vezes = 1 + 0.030 * alto
        c, s = math.cos(math.radians(giro)) * vezes, math.sin(math.radians(giro)) * vezes
        px, py = (v * E for v in (CALCANHAR if apoiado else (363.0, 333.0)))
        py += self.acima + DESCE * E
        matriz = np.float32([[c, s, px - c * px - s * py], [-s, c, py + s * px - c * py - self.acima + (desceu - 7 * alto) * E]])
        folha_dela = matriz / menor
        corpo = cv2.warpAffine(self.corpo, folha_dela, tamanho, flags=cv2.INTER_LINEAR)
        cor = cv2.warpAffine(folha, folha_dela, tamanho, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        passa = np.ones(tamanho[::-1], np.float32)
        no_chao = min(1.0, alto)
        for sombra, dx, dy, forca in ((self.sombras[0], 7 + 5 * alto, 11 + 9 * alto, 0.55 * (1 - 0.55 * no_chao)),
                                      (self.sombras[1 if alto < 0.8 else 2], 17 + 23 * alto, 27 + 35 * alto, 0.46)):
            da_sombra = np.float32([[4 * matriz[0, 0], 4 * matriz[0, 1], matriz[0, 2] - self.folga * (matriz[0, 0] + matriz[0, 1]) + dx * E],
                                    [4 * matriz[1, 0], 4 * matriz[1, 1], matriz[1, 2] - self.folga * (matriz[1, 0] + matriz[1, 1]) + dy * E]]) / menor
            passa *= 1 - forca * cv2.warpAffine(sombra, da_sombra, tamanho, flags=cv2.INTER_LINEAR)
        return passa * (1 - corpo), cor * corpo[..., None]

    def _a_folha(self, escrever, t):
        """A folha do calçado com a frase gravada na palmilha: a letra um pouco funda, com a luz na beirada dela."""
        if self.com_a_frase is not None:
            return self.com_a_frase
        folha = self.cor.copy()
        janela = slice(self.acima, self.acima + ALTURA)
        lisa = np.clip(folha[janela], 0, 255).astype(np.uint8)
        escrita = lisa.copy()
        escrever(escrita)
        diferente = np.abs(escrita.astype(np.float32) - lisa).max(2)
        tinta = cv2.GaussianBlur(np.clip(diferente / 70, 0, 1), (0, 0), 0.9 * E)
        para_baixo, para_o_lado = np.gradient(tinta)
        relevo = 1 + 1.5 * E * (para_o_lado * SOL[0] + para_baixo * SOL[1])
        folha[janela] = escrita * np.clip(relevo, 0.6, 1.35)[..., None]
        if t >= self.revela - 0.02:
            self.com_a_frase = folha
        return folha

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo; escrever(quadro): põe a frase no quadro (uint8)."""
        depois = t - self.revela
        chao = self._o_chao(imagem, depois)
        folha = self._a_folha(escrever, t)
        depressa = 0 < depois < self.passo or depois > self.passo + PARADA
        if depressa:
            # Andando, o borrão do movimento: várias poses dentro do quadro, na metade do tamanho.
            poses = [self._camada(folha, t + (k / 6 - 0.5) * (0.55 / base.QUADROS), 2) for k in range(7)]
            poses = [pose for pose in poses if pose]
            if not poses:
                return chao
            fora = 7 - len(poses)
            passa = (sum(pose[0] for pose in poses) + fora) / 7
            soma = sum(pose[1] for pose in poses) / 7
            passa, soma = (cv2.resize(campo, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR) for campo in (passa, soma))
        else:
            passa, soma = self._camada(folha, t, 1)
        tela = chao * passa[..., None] + soma
        # O chão sente a batida.
        treme = sum(3.6 * math.exp(-(depois - bate) * 22) * math.cos((depois - bate) * 120) for bate in (*self.bate, self.passo) if depois >= bate)
        if abs(treme) > 0.2:
            tela = cv2.warpAffine(tela, np.float32([[1, 0, 0], [0, 1, treme * E]]), (LARGURA, ALTURA), borderMode=cv2.BORDER_REPLICATE)
        return tela

    @staticmethod
    def _o_chao(imagem, depois):
        """O vídeo onde o calçado pisa: escuro e sem foco nas beiras enquanto ele está parado, e nítido quando ele anda."""
        quanto = float(1 - base.suave((depois + 0.05) / 0.45))
        if quanto < 0.01:
            return imagem.astype(np.float32)
        pequena = cv2.GaussianBlur(cv2.resize(imagem, (LARGURA // 4, ALTURA // 4), interpolation=cv2.INTER_AREA), (0, 0), 1 + 4.5 * quanto)
        mole = cv2.resize(pequena, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR).astype(np.float32)
        mistura = min(1.0, quanto * 2.5)
        return (imagem * (1 - mistura) + mole * mistura) * (1 - 0.42 * quanto)
