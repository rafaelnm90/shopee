"""
O paletó da cena da frase do começo (desenho_da_cena.PALETO): ele fechado, bem de perto, na cor do produto, com a frase no forro de cetim
que aparece dentro da gola. Quando ela acaba, o botão passa pela casa, e as duas abas giram pelos ombros para fora da tela, com o avesso
de cetim na beira, e deixam o vídeo.

Só no terno, no blazer e no que vai com eles (cena_da_frase.de_terno). Nasceu num vídeo que o Claude editou em 25/12/2026 e veio para o
robô com o pedido do Rafael de 27/12: DECISOES.md, Trabalho com o Claude.
"""
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.10                        # s, como em desenho_da_cena
DESABOTOA, SOLTA = 0.115, 0.17          # em que parte dela o botão passa pela casa, e em que parte as abas se soltam
BOTAO_NO_TOPO = 1185                    # a altura do botão, em px do vídeo: as medidas daqui para baixo também
FOLGA, SOBRA_EMBAIXO = (60, 320), 40    # a sobra do desenho dos lados e em cima da tela, para as abas girarem inteiras, e embaixo dela
GIRA, CHEGA_PERTO = 31, 0.10            # quantos graus as abas viram, e quanto chegam perto da câmera
# O tecido sem a cor do produto, os extremos da claridade dele, e o forro: o azul e, no terno azul, o vinho.
TECIDO, CLARIDADE = (58, 62, 78), (62.0, 216.0)
FORRO, FORRO_NO_AZUL = (30, 44, 92), (92, 26, 44)


def tom_do_tecido(cor):
    """A cor do produto como pano de terno: nem quase preta (os cortes somem) nem branca demais; sem cor, o grafite."""
    cor = np.array(cor if cor else TECIDO, np.float32)
    claro = max(float(cor.max()), 1.0)
    return cor * (min(max(claro, CLARIDADE[0]), CLARIDADE[1]) / claro)


def tom_do_forro(tecido):
    r, _g, b = (float(v) for v in tecido)
    return np.array(FORRO_NO_AZUL if b > 1.25 * r else FORRO, np.float32)


def _gola(y):
    """O quanto a beira da gola se afasta do meio na altura y (0 no botão)."""
    q = np.clip((BOTAO_NO_TOPO - y) / BOTAO_NO_TOPO, 0, 1)
    return 0.55 * np.clip(BOTAO_NO_TOPO - y, 0, None) + 30 * np.sin(np.pi * q)


def _frente(y):
    """A beira da aba de cima (a da direita da tela): passa pelo botão e arredonda embaixo."""
    p = base.curva(BOTAO_NO_TOPO - 46, BOTAO_NO_TOPO + 46, y)
    embaixo = 506 + 150 * np.clip((y - (BOTAO_NO_TOPO + 210)) / 620, 0, None) ** 2
    return (540 + _gola(y)) * (1 - p) + embaixo * p


def _frente_de_baixo(y):
    """A beira da aba de baixo (a da esquerda da tela): sai da gola no botão e segue por baixo da outra."""
    p = base.curva(BOTAO_NO_TOPO - 50, BOTAO_NO_TOPO + 80, y)
    return (540 - _gola(y)) * (1 - p) + 646 * p


def _o_botao(tecido):
    """O botão de quatro furos, com a linha cruzada, num tom do tecido: RGBA de 140x140, o meio no botão."""
    dobro, lado = 4, 140
    claro = float(np.max(tecido))
    cor = np.clip(np.array(tecido) * (0.45 if claro > 120 else 1.7), 0, 255)
    c = lado * dobro // 2
    imagem = Image.new("RGBA", (lado * dobro, lado * dobro), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(imagem)
    tom = lambda quanto: tuple(int(min(255, max(0, v * quanto))) for v in cor) + (255,)
    for raio, desce, quanto in ((37, 0, 0.62), (35, -1, 1.18), (27, 0, 0.70), (26, 1, 0.98)):
        desenho.ellipse([c - raio * dobro, c - (raio - desce) * dobro, c + raio * dobro, c + (raio + desce) * dobro], fill=tom(quanto))
    desenho.arc([c - 33 * dobro, c - 33 * dobro, c + 33 * dobro, c + 33 * dobro], 195, 300, fill=tom(1.9), width=2 * dobro)
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        x, y = c + sx * 8 * dobro, c + sy * 8 * dobro
        desenho.ellipse([x - 4 * dobro, y - 4 * dobro, x + 4 * dobro, y + 4 * dobro], fill=tom(0.32))
    for sinal in (-1, 1):
        desenho.line([c - 8 * dobro, c - 8 * dobro * sinal, c + 8 * dobro, c + 8 * dobro * sinal], fill=(214, 216, 224, 255), width=14)
    imagem = imagem.resize((lado, lado), Image.LANCZOS)
    sombra = Image.new("RGBA", imagem.size, (18, 20, 34, 0))
    sombra.putalpha(imagem.getchannel("A").filter(ImageFilter.GaussianBlur(7)).point(lambda v: int(v * 0.6)))
    pronta = Image.fromarray(np.roll(np.asarray(sombra), (9, 5), (0, 1)).copy())
    pronta.alpha_composite(imagem)
    return np.asarray(pronta)


def _as_abas(tecido, forro):
    """As abas da esquerda e da direita (RGBA, com a FOLGA em volta), com as pregas do botão, a lapela, o pesponto e o bolso, e o forro."""
    larga, alta = LARGURA + 2 * FOLGA[0], ALTURA + FOLGA[1] + SOBRA_EMBAIXO
    sorte = np.random.default_rng(11)
    yy, xx = np.mgrid[0:alta, 0:larga].astype(np.float32)
    yy -= FOLGA[1]
    xx -= FOLGA[0]

    def ruido(sx, sy):
        r = cv2.GaussianBlur(sorte.standard_normal((alta // 2, larga // 2)).astype(np.float32), (0, 0), sigmaX=sx / 2, sigmaY=sy / 2)
        return cv2.resize(r / (r.std() + 1e-6), (larga, alta), interpolation=cv2.INTER_LINEAR)
    # A trama: o fio cruzado bem fino, o que varia de coluna em coluna e as ondas largas do pano.
    fio = cv2.GaussianBlur(sorte.standard_normal((alta, larga)).astype(np.float32), (0, 0), 0.8)
    coluna = cv2.GaussianBlur(sorte.standard_normal((1, larga)).astype(np.float32), (0, 0), 1.2)
    trama = 1 + 0.030 * np.sin(xx * 1.35) * np.sin(yy * 1.35) + 0.030 * fio / fio.std() + 0.012 * coluna / coluna.std()
    onda = 0.045 * ruido(120, 260) + 0.020 * ruido(34, 90)
    dx, dy = xx - 540, yy - BOTAO_NO_TOPO
    # As pregas que saem do botão, o pano puxado: macias, a conta é feita na metade do tamanho.
    dx2, dy2 = (cv2.resize(lado, (larga // 2, alta // 2), interpolation=cv2.INTER_AREA) for lado in (dx, dy))
    r = np.hypot(dx2, dy2) + 1
    longe = np.exp(-r / 430) * np.clip((r - 36) / 60, 0, 1)
    pregas = np.zeros_like(r)
    for lado in (-1, 1):
        angulo, deste = np.arctan2(dy2, dx2 * lado), longe * (dx2 * lado > 0)
        for onde, forca in ((-0.30, 0.10), (-0.10, 0.13), (0.13, 0.12), (0.36, 0.08)):
            a = (angulo - onde) / 0.055
            pregas += forca * (np.exp(-a * a) - 0.75 * np.exp(-(a - 1.7) ** 2)) * deste
    pregas = cv2.resize(pregas, (larga, alta), interpolation=cv2.INTER_LINEAR)
    chave = 1.06 - 0.42 * np.clip(np.hypot((xx - 250) / 1180, (yy - 520) / 1500), 0, 1.2)
    pano = tecido * ((chave + onda + pregas) * trama)[..., None]
    lapela = 252 * np.clip((BOTAO_NO_TOPO - yy) / BOTAO_NO_TOPO, 0, 1.35) ** 0.75       # a largura dela, que nasce no botão
    em_cima, frente = yy < BOTAO_NO_TOPO + 4, _frente(yy)
    abas = []
    for direita in (False, True):
        c = pano.copy()
        d = (xx - frente) if direita else (_frente_de_baixo(yy) - xx)       # até a beira da gola, para dentro da aba
        mascara = np.clip(d + 0.5, 0, 1)
        dentro = np.where(em_cima, np.clip(lapela - d + 0.5, 0, 1), 0) * mascara
        # A sombra da lapela no pano de baixo, e ela por cima, com a beira virada pegando a luz.
        sombra = np.roll(cv2.GaussianBlur(dentro.astype(np.float32), (0, 0), 13), (16, 6 if direita else -6), (0, 1))
        c *= (1 - 0.40 * np.clip(sombra, 0, 1) * (1 - dentro))[..., None]
        tom = (1.03 if direita else 1.09) + 0.13 * np.exp(-np.clip(d, 0, None) / 24) - 0.05 * np.clip(d / np.maximum(lapela, 1), 0, 1)
        c = c * (1 - dentro[..., None]) + tecido * (chave * (1 + 0.5 * onda) * trama * tom)[..., None] * dentro[..., None]
        c[(np.abs(d - lapela) < 2.0) & em_cima & (lapela > 14)] *= 0.62
        c[(np.abs(lapela - d - 15) < 1.5) & em_cima & (((yy * 1.12) % 21) < 11) & (lapela > 46)] *= 0.80
        # Do botão para baixo: a beira que pega a luz, a dobra e o pesponto.
        abaixo = yy > BOTAO_NO_TOPO + (-30 if direita else 30)
        claro, escuro = (0.16, 0.10) if direita else (0.12, 0.08)
        c *= (1 + (claro * np.exp(-np.abs(d - 3) / 3.0) - escuro * np.exp(-((d - 26) / 11) ** 2)) * abaixo)[..., None]
        c[(np.abs(d - 17) < 1.4) & (yy > BOTAO_NO_TOPO + (26 if direita else 70)) & ((yy % 21) < 11)] *= 0.83
        if direita:                                                         # a outra casa, embaixo
            c[(np.abs(yy - (BOTAO_NO_TOPO + 322) - 0.06 * (xx - 552)) < 3.4) & (np.abs(xx - 560) < 30)] *= 0.55
        # O bolso com aba, inclinado: a costura em cima, a aba e a sombra dela.
        lado = 1 if direita else -1
        do_bolso = 540 + lado * 372
        by = BOTAO_NO_TOPO + 356 - 0.10 * lado * (xx - do_bolso)
        ex, ey = np.abs(xx - do_bolso) - 168, np.abs(yy - by) - 44
        fora = np.maximum(ex, ey)
        bolso = np.clip(-fora + 0.5, 0, 1).astype(np.float32)
        c *= (1 - 0.34 * np.roll(cv2.GaussianBlur(bolso, (0, 0), 9), 12, 0) * (1 - bolso) + 0.05 * bolso)[..., None]
        c[np.abs(fora) < 1.6] *= 0.72
        c[(np.abs(yy - by + 44) < 3.0) & (ex < 0)] *= 0.66
        c[(np.abs(fora + 11) < 1.2) & (((xx + yy) % 21) < 11)] *= 0.86
        abas.append(np.dstack([np.clip(c, 0, 255), mascara * 255]).astype(np.uint8))
    # O forro de cetim, no escuro de dentro.
    vinco = ruido(46, 520)
    brilho = np.exp(-((vinco - 0.75) * 1.7) ** 2) * 0.62 + np.exp(-((ruido(16, 380) - 1.1) * 2.2) ** 2) * 0.20
    cetim = forro * (0.50 + 0.16 * vinco)[..., None] + np.clip(forro * 1.6 + 60, 0, 220) * (brilho * 0.42)[..., None]
    cetim *= (1.05 - 0.62 * np.clip(np.hypot(dx / 760, (yy - 420) / 980), 0, 1.1))[..., None]
    return abas[0], abas[1], np.clip(cetim, 0, 255).astype(np.uint8)[FOLGA[1]:FOLGA[1] + ALTURA, FOLGA[0]:FOLGA[0] + LARGURA]


class Paleto:
    """A abertura inteira. cor: a do produto (RGB ou None)."""

    def __init__(self, revela, cor=None):
        self.revela = revela
        tecido = tom_do_tecido(cor)
        self.forro = tom_do_forro(tecido)
        self.esquerda, self.direita, self.cetim = _as_abas(tecido, self.forro)
        self.botao = _o_botao(tecido)
        # Fechado, só a frase muda: o quadro é o forro com ela vezes `passa` mais `soma`, feitos uma vez.
        preto, branco = (self._por_cima(np.full((ALTURA, LARGURA, 3), tom, np.float32), 0.0) for tom in (0.0, 255.0))
        self.passa, self.soma = (branco - preto) / 255, preto

    def _giro(self, lado, abre, solta=0.0):
        """O giro da aba (lado: -1 a da esquerda, 1 a da direita) pelo ombro, para fora."""
        matriz = cv2.getRotationMatrix2D((540 + lado * 700, -220), lado * GIRA * abre, 1 + CHEGA_PERTO * abre + 0.004 * solta)
        matriz[0, 2] += lado * 640 * abre ** 1.12
        matriz[1, 2] -= 30 * abre
        return matriz

    def _na_tela(self, lado, abre, solta, desvio=0.0, so_onde=False):
        """A aba no lugar dela em RGBA ou, com so_onde, só o alfa (0 a 1)."""
        aba = self.esquerda if lado < 0 else self.direita
        if so_onde:
            aba = aba[..., 3]
        matriz = self._giro(lado, abre, solta) @ np.vstack([np.float64([[1, 0, -FOLGA[0]], [0, 1, -FOLGA[1]]]), [0, 0, 1]])
        matriz[0, 2] += lado * desvio
        pronta = cv2.warpAffine(aba, matriz, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                                borderValue=(0, 0, 0, 0)).astype(np.float32)
        return pronta / 255 if so_onde else pronta

    def _por_o_botao(self, tela, abre, luz, tamanho=1.0):
        """O botão preso na aba da esquerda, onde ela estiver."""
        x, y = self._giro(-1, abre) @ np.array([544.0, BOTAO_NO_TOPO + 12.0, 1.0])
        escala = tamanho * (1 + CHEGA_PERTO * abre)
        matriz = np.float32([[escala, 0, x - 70 * escala], [0, escala, y - 70 * escala]])
        r = cv2.warpAffine(self.botao, matriz, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                           borderValue=(0, 0, 0, 0)).astype(np.float32)
        a = r[..., 3:] / 255
        return tela * (1 - a) + r[..., :3] * min(luz * 1.12, 1.0) * a

    def no_tempo(self, imagem, escrever, t):
        """O quadro de t: imagem é o 1º quadro do vídeo, e escrever põe a frase num quadro."""
        p = min(max((t - self.revela) / REVELACAO, 0.0), 1.0)
        # De dentro: o cetim no escuro, com a frase, que dá lugar ao vídeo assim que as abas se soltam.
        some = 1 - base.suave((p - SOLTA) / 0.26)
        if some > 0.003:
            dentro = (self.cetim * 0.92).astype(np.uint8)
            escrever(dentro)
            if p <= 0:
                return dentro * self.passa + self.soma
        tela = imagem.astype(np.float32) * (0.30 + 0.70 * base.suave((p - SOLTA) / 0.45))
        if some > 0.003:
            tela = tela * (1 - some) + dentro.astype(np.float32) * some
        return self._por_cima(tela, p)

    def _por_cima(self, tela, p):
        """O paletó por cima da tela, com a parte p da revelação feita."""
        def macia(cobre, raio):
            """A sombra de uma aba, borrada num quarto do tamanho."""
            menor = cv2.resize(cobre, (LARGURA // 4, ALTURA // 4), interpolation=cv2.INTER_AREA)
            return cv2.resize(cv2.GaussianBlur(menor, (0, 0), raio / 4), (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)
        abre = base.suave((p - SOLTA) / (1 - SOLTA)) ** 1.25
        luz = 0.60 + 0.40 * base.suave(p / 0.55)
        solta = min(max((p - 0.10) / 0.07, 0.0), 1.0)
        puxa = 9 * math.sin(math.pi * p / 0.12) if p < 0.12 else 0.0
        vira = 86 * math.sin(math.pi * min(abre * 1.05, 1.0))
        abas = [(self._na_tela(-1, abre, solta, -puxa * 0.4), -1), (self._na_tela(1, abre, solta, -puxa), 1)]
        for aba, _lado in abas:                             # a sombra das abas no que está atrás
            tela *= (1 - 0.60 * np.clip(macia(aba[..., 3] / 255, 44) * 1.3, 0, 1))[..., None]
        for aba, lado in abas:
            cobre = aba[..., 3] / 255
            if lado == 1 and abre < 0.5:                    # a de cima faz sombra na de baixo
                sombra = cv2.warpAffine(macia(cobre, 12), np.float32([[1, 0, -12], [0, 1, 10]]), (LARGURA, ALTURA),
                                        borderMode=cv2.BORDER_REPLICATE)
                tela *= (1 - 0.42 * np.clip(sombra, 0, 1))[..., None]
            if vira > 1:                                    # o avesso da beira, de cetim, com um brilho estreito no meio da dobra
                faixa = np.clip(self._na_tela(lado, abre, solta, -vira, so_onde=True) - cobre, 0, 1)
                perto = macia(cobre, max(vira / 2.6, 1.6))
                brilha = 0.42 + 0.60 * np.clip(0.5 - perto, 0, 0.5) + 0.62 * np.exp(-((perto - 0.24) / 0.10) ** 2)
                tela = tela * (1 - faixa[..., None]) + self.forro * (brilha * (0.55 + 0.45 * luz) * faixa)[..., None]
            if lado == 1 and p >= DESABOTOA:                # o botão já passou pela casa: fica na aba de baixo
                tela = self._por_o_botao(tela, abre, luz)
            tela = tela * (1 - cobre[..., None]) + aba[..., :3] * luz * cobre[..., None]
        if p < DESABOTOA:
            tela = self._por_o_botao(tela, 0.0, luz, 1 - 0.10 * math.sin(math.pi * p / DESABOTOA))
        return tela
