"""
A onda da cena da frase do começo (desenho_da_cena.ONDA), para o que é de praia, piscina e verão: a frase escrita na areia molhada, em
dourado, a primeira onda que chega até a metade e volta, e a segunda, que cobre a tela de espuma, leva a frase e, ao recuar, deixa o vídeo.

Tudo é visto de cima, com o sol baixo, do alto e da esquerda. A areia tem o grão, as marcas da maré e o fundo de cada letra; a água anda com
a espuma dela, que é uma renda de bolhas de três tamanhos, cheia na frente da onda e rala para trás; e o chão que ela molhou fica mais
escuro. A areia, a frase e o vídeo ficam no tamanho do vídeo pronto; a água, que nunca para, é feita na tela menor e aumentada, para a
cena não demorar mais que as outras. Nasceu num vídeo de chinelo do Claude. Decisão dele pela P449 1 (26/12/2026):
DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
LARGA, ALTA = round(LARGURA / E), round(ALTURA / E)     # a tela menor, 720x1280
REVELACAO = 1.35                        # s, como em desenho_da_cena
COBRE, FERVE = 0.40, 0.47               # as partes dela em que a onda acaba de cobrir a tela e em que começa a recuar
AREIA = (128, 99, 72)
RASA, MAR, FUNDO, LEITE, ESPUMA = (150, 200, 192), (58, 150, 156), (30, 112, 128), (176, 220, 212), (250, 252, 250)
SOL = (0.72, 1.0)                       # de onde a luz vem: quanto da esquerda e quanto do alto
SOBRA_DO_MAR = 600                      # px da tela menor: o mar é mais alto que a tela, para andar


def _curva(de, ate, valor):
    q = np.clip((valor - de) / (ate - de), 0, 1)
    return q * q * (3 - 2 * q)


def _nuvens(semente, tamanho, largura, altura, estica=1.0):
    """Manchas lisas de -1 a 1, com `tamanho` px cada uma; estica: para o lado."""
    passo = max(1, int(tamanho / 6))
    pontos = np.random.default_rng(semente).standard_normal((altura // passo + 24, largura // passo + 24)).astype(np.float32)
    borrao = max(0.7, tamanho / passo / 2.6)
    pontos = cv2.GaussianBlur(pontos, (0, 0), sigmaX=borrao * estica, sigmaY=borrao)[8:-8, 8:-8]
    pontos = cv2.resize(pontos, (largura, altura), interpolation=cv2.INTER_CUBIC)
    return pontos / max(1e-6, float(np.abs(pontos).max()))


def _do_sol(relevo):
    """Quanto cada ponto do relevo se vira para o sol."""
    para_baixo, para_o_lado = np.gradient(relevo)
    return para_o_lado * SOL[0] + para_baixo * SOL[1]


def _a_areia():
    """A areia molhada, no tamanho do vídeo, com o grão, a ondulação, as marcas finas da maré e um pouco do céu refletido nela."""
    y, x = np.arange(ALTURA, dtype=np.float32)[:, None], np.arange(LARGURA, dtype=np.float32)[None]

    def nuvens(semente, tamanho, estica=1.0):
        return _nuvens(semente, tamanho * E, LARGURA, ALTURA, estica)

    dobra = E * (40 * nuvens(5, 347, 1.6) + 11 * nuvens(6, 100, 1.8))
    mare = np.sin((y + dobra * 1.5) / (18 * E)) * (0.55 + 0.45 * nuvens(7, 253))
    relevo = 15 * nuvens(8, 200, 1.5) + 4.6 * nuvens(9, 47, 1.3) + 1.5 * mare + 1.6 * nuvens(10, 12)
    sorte = np.random.default_rng(11)
    grao = sorte.standard_normal((ALTURA, LARGURA)).astype(np.float32)
    grao = 0.55 * grao + 1.25 * cv2.GaussianBlur(grao, (0, 0), 0.9)
    cor = np.array(AREIA, np.float32) * ((1 + 0.42 * _do_sol(relevo)) * (1 + 0.06 * grao))[..., None]
    for quantos, valor, raio in ((5200, -46, 0.7), (2600, 58, 0.6), (260, -58, 1.6), (120, 66, 1.5)):        # os grãos soltos
        soltos = np.zeros((ALTURA, LARGURA), np.float32)
        soltos[sorte.integers(0, ALTURA, quantos), sorte.integers(0, LARGURA, quantos)] = 1
        soltos = cv2.GaussianBlur(soltos, (0, 0), raio)
        cor += (soltos / float(soltos.max()) * valor)[..., None]
    ceu = np.clip(nuvens(12, 427, 2.0) * 1.2 + 0.15, 0, 1) * _curva(0, 1, 0.35 + y / ALTURA)
    cor += ceu[..., None] * np.array([15, 21, 27], np.float32)
    return cor * (1.07 - 0.16 * np.hypot(x / LARGURA - 0.25, y / ALTURA - 0.15))[..., None]


def _a_renda(altura):
    """A renda da espuma, na tela menor, de 0 (o meio de uma bolha) a 1 (onde várias se juntam)."""
    renda = np.zeros((altura, LARGA), np.float32)
    for k, (bolha, peso) in enumerate(((61, 0.50), (27, 0.33), (11, 0.17))):
        sorte, pontos = np.random.default_rng(155 + k), np.ones((altura, LARGA), np.uint8)
        quantas = int(altura * LARGA / bolha ** 2 * 1.3)
        pontos[sorte.integers(0, altura, quantas), sorte.integers(0, LARGA, quantas)] = 0
        renda += peso * np.clip(cv2.distanceTransform(pontos, cv2.DIST_L2, 5) / bolha * 1.55, 0, 1)
    # A água torce as linhas dela.
    y, x = np.mgrid[0:altura, 0:LARGA].astype(np.float32)
    renda = cv2.remap(renda, x + 13 * _nuvens(45, 87, LARGA, altura), y + 17 * _nuvens(46, 107, LARGA, altura), cv2.INTER_LINEAR,
                      borderMode=cv2.BORDER_REFLECT)
    renda += 0.17 * _nuvens(47, 173, LARGA, altura, 1.5) + 0.07 * _nuvens(48, 40, LARGA, altura)
    return (renda - renda.min()) / (renda.max() - renda.min())


def _a_beirada():
    """O desenho da frente da onda, em px da tela menor: as línguas redondas para cima, com os bicos para baixo."""
    x, fase = np.arange(LARGA, dtype=np.float32), np.random.default_rng(55).uniform(0, 6.28, 4)
    linguas = 64 * np.abs(np.sin(x / 220 + fase[0])) ** 0.72 + 29 * np.abs(np.sin(x / 101 + fase[1])) ** 0.8 + 9 * np.sin(x / 31 + fase[2])
    return (linguas.mean() - linguas).astype(np.float32), fase


class Onda:
    """A areia com as duas ondas de uma cena que se revela em `revela`. As medidas da água são as da tela menor."""

    def __init__(self, revela):
        self.revela, mar = revela, ALTA + SOBRA_DO_MAR
        self.areia, self.renda = _a_areia(), _a_renda(mar)
        self.manchas = 0.62 * _nuvens(65, 280, LARGA, mar, 1.7) + 0.38 * _nuvens(66, 113, LARGA, mar, 1.9)
        self.marola = _do_sol(6.0 * _nuvens(67, 79, LARGA, mar, 2.4) + 2.9 * _nuvens(68, 35, LARGA, mar, 2.2)
                              + 1.1 * _nuvens(69, 15, LARGA, mar, 1.8))
        self.beirada, self.fase = _a_beirada()

    def frente(self, t):
        """O y da frente da água: a 1ª onda já vem subindo no quadro 0, para embaixo da frase e volta; a 2ª cobre tudo e recua."""
        p = (t - self.revela) / REVELACAO
        if p < 0:
            u = min(1.0, max(0.0, t) / self.revela)
            return 1073 - 167 * math.sin(math.pi * min(1.0, u * 1.18 + 0.02)) + 287 * float(_curva(0.55, 1.0, u))
        if p < COBRE:
            return 1400 - 1653 * (1 - (1 - p / COBRE) ** 1.9)
        if p < FERVE:
            return -253.0
        return -253 + 1800 * min(1.0, (p - FERVE) / (1 - FERVE)) ** 1.75

    def _molhada(self, t):
        """A areia sem a água de agora: a que a 1ª onda já molhou, mais escura."""
        alto = min(self.frente(k / 30) for k in range(int(min(t, self.revela) * 30) + 1))
        de = max(0, int((alto + self.beirada.min()) * E) - 2)
        if de >= ALTURA:
            return self.areia.copy()
        beirada = np.interp(np.arange(LARGURA) / E, np.arange(LARGA), self.beirada).astype(np.float32)
        molhou = np.clip((np.arange(de, ALTURA, dtype=np.float32)[:, None] / E - alto - beirada[None]) / 17, 0, 1)
        chao = self.areia.copy()
        chao[de:] *= (1 - 0.13 * molhou)[..., None]
        return chao

    def _escrita(self, chao, escrever):
        """O chão com a frase no fundo da areia: a beirada das letras levantada e a sombra dentro delas (escrever: na_areia)."""
        lisa = np.clip(chao, 0, 255).astype(np.uint8)
        escrita = lisa.copy()
        escrever(escrita)
        linhas = np.flatnonzero((escrita != lisa).any(axis=(1, 2)))
        if not len(linhas):
            return chao
        folga = round(12 * E)
        faixa = slice(max(0, linhas[0] - folga), linhas[-1] + folga)
        com = escrita[faixa].astype(np.float32)
        tinta = np.clip((com.mean(2) - chao[faixa].mean(2)) / 45, 0, 1)
        luz = 1 - 2.0 * E * _do_sol(cv2.GaussianBlur(tinta, (0, 0), 1.7 * E)) * (1 - tinta)
        dentro = cv2.warpAffine(1 - tinta, np.float32([[1, 0, 2.1 * E], [0, 1, 2.9 * E]]), (LARGURA, len(tinta)), borderValue=1)
        dentro = cv2.GaussianBlur(dentro, (0, 0), 1.1 * E) * tinta
        chao[faixa] = com * (np.clip(luz, 0.5, 1.5) * (1 - 0.30 * dentro))[..., None]
        return chao

    def _a_agua(self, t, voltando, sumindo=None):
        """
        A água do segundo t, na tela menor: (o y em que ela começa, quanto passa do que está embaixo dela, o que ela põe por cima), com a
        sombra da beirada, a água rasa e transparente na frente e funda atrás, as marolas e a espuma. voltando: de 0, na onda que sobe, a
        1, na que recua, com a espuma mais fina; sumindo: na que recua por cima do vídeo, quanto a renda que ela deixa já sumiu, de 0 a 1.
        """
        frente = self.frente(t)
        de = 2 * int(max(0.0, frente + float(self.beirada.min()) - (56 if sumindo is None else 480)) // 2)
        if de >= ALTA - 2:
            return None
        x, y = np.arange(LARGA, dtype=np.float32), np.arange(de, ALTA, dtype=np.float32)[:, None]
        borda = frente + self.beirada * (1 - 0.35 * voltando) + 6 * np.sin(x / 55 + t * 3.1 + self.fase[3]).astype(np.float32)
        dentro = y - borda.astype(np.float32)[None]
        # O mar anda com a frente da onda.
        no_mar = SOBRA_DO_MAR - int((frente * 0.93 + 253) % SOBRA_DO_MAR) + de
        renda, manchas, marola = (campo[no_mar:no_mar + ALTA - de] for campo in (self.renda, self.manchas, self.marola))
        molhado, fundo = dentro > 0, np.maximum(dentro, 0)
        ferve = float(np.clip((200 - frente) / 467, 0, 1))                              # com a tela coberta, a espuma ferve
        grossa = np.exp(-fundo / (80 - 35 * voltando)) * (1 - 0.30 * voltando) + 0.42 * np.exp(-fundo / 373) + 0.17 + 0.40 * ferve
        grossa = np.clip(grossa, 0, 1) * (dentro >= 0)
        espuma = np.clip((renda - 0.93 + 0.80 * grossa) / (0.13 + 0.10 * (1 - grossa)), 0, 1)
        espuma = espuma * espuma * (3 - 2 * espuma) * np.clip(dentro / 3.3 + 0.5, 0, 1)
        largo = (6 + 3.3 * np.sin(x / 25 + self.fase[1])).astype(np.float32)[None]
        fio = np.exp(-((dentro - 7.3) / largo) ** 2) * np.clip(dentro / 2 + 0.5, 0, 1)
        espuma = np.maximum(espuma, fio * (0.96 - 0.25 * voltando))
        # O ar que a espuma deixa na água, em volta dela.
        alta = len(espuma)
        leite = cv2.GaussianBlur(cv2.resize(espuma, (LARGA // 4, max(1, alta // 4)), interpolation=cv2.INTER_AREA), (0, 0), 5.5 / E)
        leite = np.clip(cv2.resize(leite, (LARGA, alta), interpolation=cv2.INTER_LINEAR) * 1.35, 0, 0.78)
        funda = np.clip(dentro / (427 - 220 * ferve), 0, 1) ** 0.8 * np.clip(dentro / 2.7 + 0.5, 0, 1)
        rasa = np.clip(dentro / 17 + 0.2, 0, 1) * (dentro > -2.7)
        clara, azul, escura, branca, leitosa = (np.array(cor, np.float32) for cor in (RASA, MAR, FUNDO, ESPUMA, LEITE))
        lado = np.clip(0.5 + 0.62 * manchas, 0, 1)[..., None]
        mar = clara + (azul * lado + escura * (1 - lado) - clara) * funda[..., None]
        mar += (leitosa - mar) * leite[..., None]
        opaca = rasa * (0.20 + 0.76 * funda)
        mar *= ((1 + 0.62 * marola * (0.35 + 0.65 * funda)) * opaca)[..., None]
        passa = (1 - 0.20 * rasa) * (1 - opaca) * (1 - np.exp(np.minimum(dentro, 0) / 8.7) * ~molhado * 0.30)
        teias = np.clip((renda[:, ::-1] - 0.60) / 0.18, 0, 1) ** 2                      # as teias de luz do fundo raso
        mar += (teias * rasa * (1 - funda) * 34)[..., None]
        sombra = 1 - 0.26 * cv2.warpAffine(espuma, np.float32([[1, 0, 4.7], [0, 1, 7.3]]), (LARGA, alta)) * (1 - espuma) * molhado
        relevo = 0.6 * cv2.GaussianBlur(espuma, (0, 0), 1.7) + 1.7 * cv2.GaussianBlur(espuma * renda, (0, 0), 4)
        luz = np.clip(0.95 + 0.83 * _do_sol(relevo), 0.76, 1.05)
        cobre = espuma * np.clip(0.40 + 1.5 * leite, 0, 0.97)
        fica = sombra * (1 - cobre)
        passa, mar = passa * fica, mar * fica[..., None] + branca * (luz * cobre)[..., None]
        if sumindo is not None:
            resta = np.exp(np.minimum(dentro, 0) / 140) * ~molhado * (1 - float(_curva(0.72, 1.0, sumindo)))
            fina = np.clip((self.renda[287 + de:287 + ALTA] - 0.90 + 0.36 * resta) / 0.10, 0, 1) * np.clip(resta * 2.2, 0, 1) * 0.86
            seca = 1 - 0.10 * resta
            passa, mar = passa * (1 - fina) * seca, (mar * (1 - fina)[..., None] + branca * fina[..., None]) * seca[..., None]
        return de, passa.astype(np.float32), mar.astype(np.float32)

    @staticmethod
    def _por_cima(chao, agua):
        """O chão (float), no tamanho do vídeo, com a água (_a_agua) por cima dele."""
        if agua is None:
            return chao
        de, passa, soma = agua
        alto = round(de * E)
        tamanho = (LARGURA, ALTURA - alto)
        chao[alto:] *= cv2.resize(passa, tamanho, interpolation=cv2.INTER_CUBIC)[..., None]
        chao[alto:] += cv2.resize(soma, tamanho, interpolation=cv2.INTER_CUBIC)
        return chao

    def na_areia(self, escrever, t):
        """A areia com a frase, no segundo t, antes de a onda recuar. escrever(quadro): põe a frase no quadro (uint8)."""
        voltando = float(_curva(0.52, 0.72, t / self.revela)) if t < self.revela else 0.0
        return self._por_cima(self._escrita(self._molhada(t), escrever), self._a_agua(t, voltando))

    def no_video(self, imagem, t):
        """A onda recuando por cima do vídeo, com a renda que ela deixa para trás sumindo logo."""
        quanto = float(np.clip(((t - self.revela) / REVELACAO - FERVE) / (1 - FERVE), 0, 1))
        return self._por_cima(imagem.astype(np.float32), self._a_agua(t, float(_curva(0, 0.25, quanto)), quanto))

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo."""
        return self.na_areia(escrever, t) if (t - self.revela) / REVELACAO < FERVE else self.no_video(imagem, t)
