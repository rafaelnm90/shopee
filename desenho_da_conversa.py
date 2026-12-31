"""
A conversa da cena da frase do começo (desenho_da_cena.CONVERSA), na frase em duas falas ("Eu: ..." e "A Shopee:"): o balão de quem ainda
não tem o produto, do lado direito, os três pontinhos de quem digita a resposta, do esquerdo, e o balão dela, que cresce e é o vídeo.

O fundo é o da barra de busca, na cor do produto (desenho_da_busca), e os balões são desenhados uma vez, com o rabicho, o vidro e a sombra:
o que cada um muda no fundo é guardado, e a entrada dele, com um pulinho, é essa diferença crescendo do rabicho. A cada quadro, só entram a
luz que corre no aro, os dois risquinhos de lido e os pontinhos. É uma conversa qualquer, sem o desenho de nenhum aplicativo. Tirada de um
dos efeitos do curso de edição, com o nosso desenho (28/12/2026): DECISOES.md, Shopee Vídeo.
"""
import math
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import desenho_da_busca
import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 0.62                        # s, como em desenho_da_cena
# Na tela de 720x1280: até onde vai o balão de quem fala, a folga dele em volta do texto e a maior largura do texto.
DIREITA, FOLGA_DOS_LADOS, FOLGA_ALTO, FOLGA_BAIXO, RAIO = 652, 34, 24, 40, 46
LARGA_DO_TEXTO = 470
MENORES = (42, 34)                      # a letra da parte forte e a do meio podem ser menores que nas outras cenas: o balão as segura
# O balão da resposta: onde começa, o tamanho, e quanto fica embaixo do outro, com o nome de quem responde no meio.
ESQUERDA, DA_RESPOSTA, ENTRE_OS_DOIS = 66, (156, 82), 66
QUEM_FALA, QUEM_RESPONDE = "EU", "A SHOPEE"
LETRA, TAMANHO_DO_NOME, ENTRE_LETRAS = "Montserrat-SemiBold.ttf", 21, 0.22
EM_VOLTA = 46                           # px em volta do balão que a sombra e o aro alcançam
# Quando cada coisa acontece, em segundos antes da resposta, como no som (cena_da_frase.SONS): o balão entra, a frase é lida e os pontinhos
# aparecem. O balão nunca entra antes de ENTRA_DEPOIS_DE, com a cena já na tela.
ENTRA, LIDO, DIGITA = 1.94, 1.02, 0.80
ENTRA_DEPOIS_DE, PULINHO = 0.06, 0.34
OURO_CLARO = desenho_da_busca.OURO_CLARO


def _curva(de, por, ate, pontos=12):
    """Os pontos de uma curva de `de` a `ate`, puxada para `por`."""
    s = np.linspace(0, 1, pontos)[:, None]
    return (1 - s) ** 2 * np.float32(de) + 2 * s * (1 - s) * np.float32(por) + s ** 2 * np.float32(ate)


def _dentro_do_balao(formato, caixa, raio, lado):
    """Quantos px cada ponto está para dentro do balão (negativo do lado de fora), com o rabicho no pé, do lado 1 (o direito) ou -1."""
    vezes = 2
    x0, y0, x1, y1 = (k * vezes for k in caixa)
    grande = (formato[0] * vezes, formato[1] * vezes)
    cheio = np.uint8(desenho_da_busca.caixa_redonda(grande, x0, y0, x1, y1, raio * vezes) > 0)
    canto, r, e = (x1 if lado > 0 else x0), raio * vezes, E * vezes
    ponta = (canto + lado * 12 * e, y1 + 3 * e)
    embaixo = _curva((canto - lado * 0.95 * r, y1), (canto - lado * 3 * e, y1 + 2 * e), ponta)
    de_lado = _curva(ponta, (canto + lado * 0.5 * e, y1 - 9 * e), (canto, y1 - 0.85 * r))
    cv2.fillPoly(cheio, [np.int32(np.round(np.vstack([embaixo, de_lado, [(canto - lado * r, y1 - r)]])))], 1)
    perto = cv2.distanceTransform(cheio, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - cheio, cv2.DIST_L2, 5)
    return cv2.resize(perto / vezes, formato[::-1], interpolation=cv2.INTER_AREA)


def _nome(quem):
    """A máscara (0 a 1) do nome em cima do balão, miúdo e espaçado."""
    letra = ImageFont.truetype(os.path.join(base.PASTA, "letras", LETRA), round(TAMANHO_DO_NOME * E))
    passo = TAMANHO_DO_NOME * E * ENTRE_LETRAS
    larguras = [letra.getlength(c) + passo for c in quem]
    imagem = Image.new("L", (math.ceil(sum(larguras)), round(TAMANHO_DO_NOME * E * 1.3)), 0)
    desenho, x = ImageDraw.Draw(imagem), 0.0
    for c, larga in zip(quem, larguras):
        desenho.text((x, 0), c, font=letra, fill=255)
        x += larga
    return np.asarray(imagem, np.float32) / 255


def _pulinho(p):
    """O tamanho do balão que entra: de quase nada a um pouco mais que inteiro, e volta."""
    p = min(max(p, 0.0), 1.0) - 1
    return 0.42 + 0.58 * (1 + 2.5 * p ** 3 + 1.5 * p ** 2)


class Conversa:
    """
    A conversa de uma cena que se revela em `revela`. frase: a desenho_da_cena.Frase, já no lugar dela no balão; inteira(quadro): a põe
    inteira no quadro (uint8); cor: a do produto, ou None.
    """

    def __init__(self, revela, frase, inteira, cor=None):
        self.revela, self.entra = revela, max(ENTRA_DEPOIS_DE, revela - ENTRA)
        self.fundo = desenho_da_busca.fundo_na_cor(cor)
        embacado = cv2.GaussianBlur(cv2.resize(self.fundo, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA), (0, 0), 6 * E)
        embacado = cv2.resize(embacado, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)
        meu = [k * E for k in (frase.esquerda - FOLGA_DOS_LADOS, frase.do_texto - FOLGA_ALTO, DIREITA, frase.ate + FOLGA_BAIXO)]
        y = meu[3] + ENTRE_OS_DOIS * E
        self.resposta = [ESQUERDA * E, y, (ESQUERDA + DA_RESPOSTA[0]) * E, y + DA_RESPOSTA[1] * E]
        self.claro = embacado * 0.16 + 196      # o vidro da resposta, quase branco: dele sai o vídeo
        self.meu = self._o_balao(meu, 1, embacado * 1.12 + 26, QUEM_FALA, inteira)
        self.dela = self._o_balao(self.resposta, -1, self.claro, QUEM_RESPONDE)
        self.com_o_meu = self.fundo.copy()
        self._somar(self.com_o_meu, self.meu)
        self._os_riscos(meu)

    # --- O que não muda ---

    def _o_balao(self, caixa, lado, vidro, quem, por_cima=None):
        """{"faixa": onde ele está na tela, "muda": o que ele muda no fundo, "aro", "ponta": o pé do rabicho, de onde ele cresce}."""
        volta = round(EM_VOLTA * E)
        x0, x1 = max(0, round(caixa[0]) - volta), min(LARGURA, round(caixa[2]) + volta)
        y0, y1 = round(caixa[1]) - volta, round(caixa[3]) + volta
        faixa = np.s_[y0:y1, x0:x1]
        nela = [caixa[0] - x0, caixa[1] - y0, caixa[2] - x0, caixa[3] - y0]
        dentro = _dentro_do_balao((y1 - y0, x1 - x0), nela, min(RAIO * E, (caixa[3] - caixa[1]) / 2), lado)
        cobre = np.clip(dentro + 0.5, 0, 1)
        sombra = cv2.GaussianBlur(np.roll(cobre, round(10 * E), 0), (0, 0), 13 * E)
        fundo = self.fundo[faixa]
        desce = np.clip((np.arange(y0, y1, dtype=np.float32) - caixa[1]) / (caixa[3] - caixa[1]), 0, 1)[:, None, None]
        aro = (np.exp(-((dentro - 1.6 * E) / (1.15 * E)) ** 2) * (dentro > 0))[..., None]
        beira = (np.exp(-np.maximum(dentro, 0) / (11 * E)) * cobre * 0.14)[..., None]
        cobre = cobre[..., None]
        pronto = fundo * (1 - 0.5 * sombra[..., None] * (1 - cobre)) * (1 - cobre) + (vidro[faixa] - 12 * desce) * cobre
        pronto += 255 * beira * (1 - 0.6 * desce) + (190 - 110 * desce) * aro * 0.75
        nome = _nome(quem)
        no_alto = round(nela[1] - TAMANHO_DO_NOME * E * 1.75)
        x = round(nela[2] - nome.shape[1] - 14 * E) if lado > 0 else round(nela[0] + 16 * E)
        onde = np.s_[no_alto:no_alto + nome.shape[0], x:x + nome.shape[1]]
        pronto[onde] = pronto[onde] * (1 - 0.86 * nome[..., None]) + np.float32(OURO_CLARO) * (0.86 * nome[..., None])
        if por_cima:
            tela = np.zeros((ALTURA, LARGURA, 3), np.uint8)
            tela[faixa] = np.clip(np.round(pronto), 0, 255)
            por_cima(tela)
            pronto = tela[faixa].astype(np.float32)
        return {"faixa": faixa, "muda": pronto - fundo, "aro": aro, "cobre": cobre, "x0": x0,
                "ponta": (nela[2] if lado > 0 else nela[0], nela[3])}

    def _os_riscos(self, meu):
        """Os dois risquinhos de enviado, no pé do balão, que ficam dourados quando a frase é lida."""
        vezes, alto = 4, 13 * E
        largo, x, y = round(26 * E), meu[2] - 50 * E, meu[3] - 27 * E
        tela = np.zeros((round(1.5 * alto) * vezes, largo * vezes), np.uint8)
        for desvio in (0, 7.5 * E):
            pontos = np.float32([(0.10, 0.72), (0.42, 1.04), (1.10, 0.26)]) * alto + (desvio, 0)
            cv2.polylines(tela, [np.int32(np.round(pontos * vezes))], False, 255, round(1.9 * E * vezes), cv2.LINE_AA)
        riscos = cv2.resize(tela, (largo, round(1.5 * alto)), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        self.riscos = riscos[..., None], np.s_[round(y):round(y) + riscos.shape[0], round(x):round(x) + largo]

    # --- O quadro ---

    def _somar(self, tela, balao, p=1.0):
        """O balão na tela; p de 0 a 1: ele cresce da ponta do rabicho, com um pulinho."""
        muda = balao["muda"]
        if p < 1:
            maior, (x, y) = _pulinho(p), balao["ponta"]
            gira = np.float32([[maior, 0, x * (1 - maior)], [0, maior, y * (1 - maior)]])
            muda = cv2.warpAffine(muda, gira, muda.shape[1::-1], flags=cv2.INTER_LINEAR) * float(base.suave(p / 0.45))
        tela[balao["faixa"]] += muda

    def _os_pontinhos(self, tela, t):
        """Os três pontinhos de quem digita, que sobem um depois do outro."""
        x0, y0, x1, y1 = self.resposta
        faixa = np.s_[round(y0):round(y1), round(x0):round(x1)]
        y, x = np.mgrid[faixa].astype(np.float32)
        dela, chega = tela[faixa], float(base.suave((t - self.revela + DIGITA - 0.12) / 0.14))
        for k in range(3):
            sobe = max(0.0, math.sin(2 * math.pi * (t - self.revela + DIGITA) / 0.62 - 0.85 * k)) ** 2
            meio = (x0 + x1) / 2 + (k - 1) * 32 * E, (y0 + y1) / 2 + (3 - 11 * sobe) * E
            ponto = np.clip(9 * E - np.hypot(x - meio[0], y - meio[1]) + 0.5, 0, 1)[..., None] * chega
            dela *= 1 - ponto
            dela += ponto * (np.float32((96, 92, 100)) * (1 - 0.45 * sobe) + np.float32((150, 100, 22)) * (0.45 * sobe))

    def _a_luz(self, tela, t):
        """O brilho dourado que corre pelo aro do balão e os risquinhos, que se acendem quando a frase é lida."""
        x = np.arange(self.meu["aro"].shape[1], dtype=np.float32)[None, :, None] + self.meu["x0"]
        onde = LARGURA * (1.25 - 1.5 * t / max(self.revela, 0.1))
        tela[self.meu["faixa"]] += self.meu["aro"] * (0.6 * np.exp(-((x - onde) / (110 * E)) ** 2)) * np.float32(OURO_CLARO)
        riscos, onde = self.riscos
        riscos, lido = riscos * float(base.suave((t - self.entra - PULINHO) / 0.12)), float(base.suave((t - self.revela + LIDO) / 0.14))
        cor = np.float32((176, 180, 190)) * (1 - lido) + np.float32(desenho_da_busca.OURO_CLARO) * lido
        tela[onde] = tela[onde] * (1 - riscos) + cor * riscos

    def no_tempo(self, imagem, t):
        """O quadro do segundo t; imagem: o do vídeo."""
        p = min(max((t - self.revela) / REVELACAO, 0.0), 1.0)
        if p >= 1:
            return imagem.astype(np.float32)
        entra = (t - self.entra) / PULINHO
        if entra >= 1:
            tela = self.com_o_meu.copy()
        else:
            tela = self.fundo.copy()
            if entra > 0:
                self._somar(tela, self.meu, entra)
        self._a_luz(tela, t)
        digita = (t - self.revela + DIGITA) / PULINHO
        if digita > 0:
            self._somar(tela, self.dela, digita)
            self._os_pontinhos(tela, t)
        # O balão da resposta cresce: ela é o vídeo do produto.
        return desenho_da_busca.abrir(tela, imagem, p, self.resposta, lambda: self.claro) if p > 0 else tela
