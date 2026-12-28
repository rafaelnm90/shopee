"""
A barra de busca da cena da frase do começo (desenho_da_cena.BUSCA): a frase é digitada, letra por letra, numa barra de vidro em cima de um
fundo na cor do produto, com a lupa dourada do lado; no fim, a barra se acende e se abre, e o resultado é o vídeo.

O fundo e a barra são desenhados uma vez: a luz que vem do alto, as bolhas de luz desfocadas e o vidro, que é o próprio fundo desfocado e
mais claro, com o aro que brilha em cima. A cada quadro, só entram as letras (desenho_do_teclado.Digitada), o cursor e a luz que corre no
aro. As letras caem nas batidas do som (cena_da_frase.teclas_da_frase). Tirada de uma aula do curso de edição (a barra de busca é um dos
efeitos dele), com o nosso desenho (28/12/2026): DECISOES.md, Shopee Vídeo.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base
import desenho_do_teclado

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 0.62                        # s, como em desenho_da_cena
# Na tela de 720x1280: a barra, de lado a lado do que o app mostra; a folga em volta do texto; o lugar da lupa e a grossura do aro.
ESQUERDA, DIREITA, FOLGA_ALTO, FOLGA_BAIXO, RAIO = 58, 662, 30, 34, 58
LUPA, DA_LUPA_AO_TEXTO, DO_TEXTO_AO_FIM = 58, 108, 40
MENORES = (42, 34)                      # a letra da parte forte e a do meio podem ser menores que nas outras cenas: a barra as segura
BRILHA_ATE = 68                         # px em volta da barra que o clarão do Enter alcança
DO_TEXTO = ESQUERDA + DA_LUPA_AO_TEXTO
LARGA_DO_TEXTO = DIREITA - DO_TEXTO - DO_TEXTO_AO_FIM
SEM_COR = (58, 70, 104)                 # a do fundo quando o produto não tem cor: um azul de noite
OURO, OURO_CLARO = (214, 168, 92), (255, 233, 178)


def _suave_mascara(formato, desenha):
    """Uma máscara (0 a 1) no tamanho pedido, com as beiras lisas."""
    vezes = 2
    tela = np.zeros((formato[0] * vezes, formato[1] * vezes), np.uint8)
    desenha(tela, vezes)
    return cv2.resize(tela, formato[::-1], interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def caixa_redonda(formato, x0, y0, x1, y1, raio):
    """Quantos px cada ponto está para dentro da beira do retângulo de cantos redondos (negativo do lado de fora)."""
    raio = min(raio, (x1 - x0) / 2, (y1 - y0) / 2)
    x, y = (np.abs(np.arange(tamanho, dtype=np.float32) + 0.5 - (a + b) / 2) - (b - a) / 2 + raio
            for tamanho, a, b in ((formato[1], x0, x1), (formato[0], y0, y1)))
    y = y[:, None]
    return raio - np.sqrt(np.maximum(x, 0) ** 2 + np.maximum(y, 0) ** 2) - np.minimum(np.maximum(x, y), 0)


def fundo_na_cor(cor):
    """O fundo de uma cena na cor do produto (ou SEM_COR), escurecida, com a luz do alto e as bolhas desfocadas; em float, sem limite."""
    cor = np.float32(cor or SEM_COR)
    pequena = (ALTURA // 4, LARGURA // 4)
    y, x = np.mgrid[0:pequena[0], 0:pequena[1]].astype(np.float32)
    y, x = y / pequena[0], x / pequena[1]
    forte = cor / max(float(cor.max()), 1.0)
    escura = 16 + 82 * forte ** 1.15
    luz = np.exp(-(((x - 0.30) / 0.55) ** 2 + ((y - 0.16) / 0.34) ** 2))
    chao = np.exp(-(((x - 0.75) / 0.60) ** 2 + ((y - 0.95) / 0.30) ** 2))
    fundo = escura[None, None] * (0.42 + 0.95 * luz[..., None] + 0.45 * chao[..., None])
    sorte = np.random.default_rng(11)
    for _ in range(17):
        cx, cy, r = sorte.uniform(-0.05, 1.05), sorte.uniform(0, 1), sorte.uniform(0.035, 0.115)
        bolha = np.clip((r - np.hypot((x - cx), (y - cy) * ALTURA / LARGURA)) / (r * 0.16), 0, 1)
        tom = np.float32(OURO_CLARO) if sorte.random() < 0.35 else 90 + 165 * forte
        fundo += (bolha * sorte.uniform(0.04, 0.12))[..., None] * tom
    fundo = cv2.GaussianBlur(fundo, (0, 0), 4.0)
    grao = np.random.default_rng(5).standard_normal((ALTURA, LARGURA)).astype(np.float32)
    grao = 1.6 * cv2.GaussianBlur(grao, (0, 0), 0.8)
    return cv2.resize(fundo, (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC) + grao[..., None]


def abrir(tela, imagem, p, caixa, vidro):
    """
    A caixa de vidro da tela (x0, y0, x1, y1, em px) cresce até as beiras, com p de 0 a 1, e dela sai o vídeo (imagem), um pouco mais perto
    e de volta ao lugar. vidro(): o que está nela enquanto o vídeo chega, do tamanho da tela.
    """
    anda = float(1 - (1 - p ** 1.2) ** 2.7)
    folga = 6 * E * anda
    x0, x1 = caixa[0] * (1 - anda) - folga, caixa[2] + (LARGURA - caixa[2]) * anda + folga
    y0, y1 = caixa[1] * (1 - anda) - folga, caixa[3] + (ALTURA - caixa[3]) * anda + folga
    dentro = caixa_redonda((ALTURA, LARGURA), x0, y0, x1, y1, RAIO * E * (1 - anda) + 2)[..., None]
    maior = 1 + 0.10 * (1 - anda)
    if maior > 1.001:
        gira = cv2.getRotationMatrix2D((LARGURA / 2, ALTURA / 2), 0, maior)
        imagem = cv2.warpAffine(imagem, gira, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    chega = float(base.suave((p - 0.03) / 0.24))
    janela = imagem.astype(np.float32) * chega
    if chega < 1:
        janela += vidro() * (1 - chega)
    cobre = np.clip(dentro + 0.5, 0, 1)
    pronta = tela * ((1 - 0.45 * anda) * (1 - cobre)) + janela * cobre
    aro = np.exp(-((dentro - 1.6 * E) / (1.7 * E)) ** 2) * (1 - float(base.suave((p - 0.35) / 0.5)))
    return np.minimum(pronta + aro * (0.9 * np.float32(OURO_CLARO)), 255)


class Busca:
    """A barra de busca de uma cena que se revela em `revela`; frase, partes e inteira: os da Digitada; cor: a do produto, ou None."""

    def __init__(self, revela, frase, partes, inteira, cor=None):
        self.revela, self.frase = revela, frase
        self.digitada = desenho_do_teclado.Digitada(revela, frase, partes, inteira)
        self.alto, self.pe = (frase.do_texto - FOLGA_ALTO) * E, (frase.ate + FOLGA_BAIXO) * E
        self.x0, self.x1 = ESQUERDA * E, DIREITA * E
        self.fundo = fundo_na_cor(cor)
        self._a_barra()

    # --- O que não muda ---

    def _a_barra(self):
        """O vidro da barra em cima do fundo, com a sombra, o aro e a lupa."""
        dentro = caixa_redonda((ALTURA, LARGURA), self.x0, self.alto, self.x1, self.pe, RAIO * E)
        cobre = np.clip(dentro + 0.5, 0, 1)[..., None]
        sombra = cv2.GaussianBlur(np.roll(cobre[..., 0], round(16 * E), 0), (0, 0), 20 * E)[..., None]
        vidro = cv2.GaussianBlur(self.fundo, (0, 0), 22 * E)
        y = np.arange(ALTURA, dtype=np.float32)[:, None, None]
        desce = np.clip((y - self.alto) / max(self.pe - self.alto, 1), 0, 1)
        vidro = vidro * 1.12 + 30 - 12 * desce
        aro = np.exp(-((dentro - 1.6 * E) / (1.15 * E)) ** 2)[..., None] * (dentro > 0)[..., None]
        self.vidro = vidro
        beira = np.exp(-np.maximum(dentro, 0) / (11 * E))[..., None] * cobre * 0.16
        tela = self.fundo * (1 - 0.55 * sombra * (1 - cobre))
        tela = tela * (1 - cobre) + vidro * cobre
        self.aro, self.dentro = aro, dentro
        self.tela = tela + 255 * beira * (1 - 0.6 * desce) + (205 - 120 * desce) * aro * 0.75
        self._a_lupa()

    def _a_lupa(self):
        x, y = self.x0 + (28 + LUPA / 2) * E, (self.alto + self.pe) / 2
        lado = LUPA * E

        def desenha(tela, vezes):
            meio, raio = (round((x - 0.10 * lado) * vezes), round((y - 0.10 * lado) * vezes)), round(0.34 * lado * vezes)
            cv2.circle(tela, meio, raio, 255, round(4.6 * E * vezes), cv2.LINE_AA)
            passo = 0.34 * lado * math.sqrt(0.5)
            de = (round((x - 0.10 * lado + passo + 1.4 * E) * vezes), round((y - 0.10 * lado + passo + 1.4 * E) * vezes))
            ate = (round((x + 0.42 * lado) * vezes), round((y + 0.42 * lado) * vezes))
            cv2.line(tela, de, ate, 255, round(6.4 * E * vezes), cv2.LINE_AA)
        self.lupa = _suave_mascara((ALTURA, LARGURA), desenha)[..., None]
        self.da_lupa = x - 0.10 * lado, y - 0.10 * lado, 0.34 * lado

    # --- O quadro ---

    def no_tempo(self, imagem, t):
        """O quadro do segundo t; imagem: o do vídeo."""
        p = min(max((t - self.revela) / REVELACAO, 0.0), 1.0)
        if p >= 1:
            return imagem.astype(np.float32)
        # A barra se acende no Enter, pouco antes de se abrir.
        aceso = float(base.suave((t - self.revela + 0.30) / 0.27))
        tela = self.tela.copy()
        self._a_luz(tela, t, aceso)
        if p <= 0:
            self.digitada.escrever(tela, t)
            return tela
        # A barra cresce: a frase se apaga logo no vidro aceso, e o resultado da busca é o vídeo.
        return abrir(tela, imagem, p, (self.x0, self.alto, self.x1, self.pe), lambda: self._sem_a_frase(t, p))

    def _a_luz(self, tela, t, aceso):
        """A lupa, o brilho dourado que corre pelo aro e, no Enter, o clarão da barra inteira (só na faixa da tela em que ela está)."""
        faixa = slice(max(0, round(self.alto - BRILHA_ATE * E)), min(ALTURA, round(self.pe + BRILHA_ATE * E)))
        dela, dentro, lupa = tela[faixa], self.dentro[faixa][..., None], self.lupa[faixa] * float(base.suave(t / 0.25))
        y = np.arange(faixa.start, faixa.stop, dtype=np.float32)[:, None, None]
        de_cima = np.clip((y - (self.alto + self.pe) / 2) / (LUPA * E) + 0.5, 0, 1)
        dela *= 1 - lupa
        ouro = np.float32(OURO_CLARO) * (1 - de_cima) + np.float32(OURO) * de_cima
        dela += lupa * (ouro + (255 - ouro) * (0.55 * aceso))
        x = np.arange(LARGURA, dtype=np.float32)[None, :, None]
        onde = self.x0 - 200 * E + (self.x1 - self.x0 + 400 * E) * (t / max(self.revela, 0.1))
        dela += self.aro[faixa] * (np.exp(-((x - onde) / (120 * E)) ** 2) * 0.55 + 1.5 * aceso) * np.float32(OURO_CLARO)
        if aceso > 0:
            fora = np.exp(np.minimum(dentro, 0) / (26 * E)) * np.clip(1 + dentro / (BRILHA_ATE * E), 0, 1) * (dentro <= 0)
            dela += (fora * 0.42 * aceso) * np.float32(OURO_CLARO) + np.clip(dentro + 0.5, 0, 1) * (26 * aceso)

    def _sem_a_frase(self, t, p):
        """O vidro da barra aceso, em que a frase se apaga."""
        vidro, some = self.vidro + 70 * float(base.suave(p / 0.10)), 1 - float(base.suave(p / 0.12))
        if some > 0:
            com_a_frase = vidro.copy()
            self.digitada.escrever(com_a_frase, t)
            vidro = vidro * (1 - some) + com_a_frase * some
        return vidro
