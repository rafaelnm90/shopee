"""
O teclado da cena da frase do começo (desenho_da_cena.TECLADO), para o que é de computador: no escuro, a frase vai sendo digitada, letra
por letra, com o cursor na frente, e cada letra é uma tecla que afunda e acende no teclado embaixo dela; no fim, o Enter, de onde a luz
corre numa roda e deixa o vídeo.

O teclado é desenhado uma vez, de frente, com as teclas em cima e afundadas, e deita na mesa pela perspectiva; a cada quadro, só muda a luz
que sai das frestas: a do LED em repouso, bem baixa, e a onda de cada tecla. As contas da luz são lineares, e viram a da tela no fim. As
teclas caem nas batidas do som (cena_da_frase.teclas_da_frase). Do vídeo do kit de teclado feito pelo Claude, no estoque do Rafael
(28/12/2026): DECISOES.md, Shopee Vídeo.
"""
import math
import os
import unicodedata

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import cena_da_frase
import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 0.85                        # s, como em desenho_da_cena
# O teclado de frente, em px dele: o lado de uma tecla, a moldura em volta, o vão entre elas e quanto a de baixo do dedo desce.
LADO, MOLDURA, VAO, AFUNDA = 80, 25, 6, 6
APAGA, TAB, ENTER, SOBE = "apaga", "tab", "enter", "sobe"
FILEIRAS = (((TAB, 1.0), *((c, 1.0) for c in "QWERTYUIOP"), (APAGA, 1.5)),
            (("Caps", 1.25), *((c, 1.0) for c in "ASDFGHJKLÇ"), (ENTER, 1.25)),
            ((SOBE, 1.75), *((c, 1.0) for c in "ZXCVBNM,."), (SOBE, 1.75)),
            (("Ctrl", 1.25), ("Fn", 1.25), ("Alt", 1.25), (" ", 5.0), ("Alt", 1.25), ("Fn", 1.25), ("Ctrl", 1.25)))
DE_FRENTE = (round(12.5 * LADO) + 2 * MOLDURA, len(FILEIRAS) * LADO + 2 * MOLDURA)
# Na tela de 720x1280: a largura dele em cima e embaixo, a altura, a folga embaixo da frase e até onde ele desce, longe do cartão do app.
DE_CIMA, DE_BAIXO, ALTO, FOLGA, NAO_PASSA_DE = 560, 616, 224, 44, 850
SOBE_ATE = 470
REPOUSO = 0.045                         # quanto da luz sai das frestas sem ninguém digitar
AR, MESA = (0.0062, 0.0074, 0.0100), 0.42         # a pouca luz do quarto, e quanto a mesa reflete dela e do LED
BRANCA = (1.0, 0.93, 0.80)              # a da tecla apertada
LETRA = "Montserrat-SemiBold.ttf"


def _sem_acento(letra):
    """A tecla da letra: a cedilha tem a dela; as outras, a letra sem o acento, em maiúscula; o número, a da fileira de cima."""
    if letra in "çÇ":
        return "Ç"
    if letra.isdigit():
        return "PQWERTYUIO"[int(letra)]
    return {"!": ".", "?": ",", ":": ".", ";": ",", "…": "."}.get(letra) or unicodedata.normalize("NFD", letra)[0].upper()


def onde_ficam():
    """{a tecla: (x0, y0, x1, y1)} no teclado de frente; das que aparecem duas vezes, a da direita."""
    lugares = {}
    for n, fileira in enumerate(FILEIRAS):
        x = float(MOLDURA)
        for nome, larga in fileira:
            lugares[nome] = tuple(round(k) for k in (x, MOLDURA + n * LADO, x + larga * LADO, MOLDURA + (n + 1) * LADO))
            x += larga * LADO
    return lugares


def neon(volta):
    """A cor (linear) de cada volta da roda, de 0 a 1: as do LED, do vermelho ao rosa."""
    volta = (volta % 1.0) * 6
    canais = [np.clip(np.abs((volta + k) % 6 - 3) - 1, 0, 1) for k in (0, 4, 2)]
    return np.power(0.06 + 0.94 * np.stack(canais, -1).astype(np.float32), 2.2)


def _na_tela(luz):
    """A luz linear nos tons da tela (0 a 255), com o que estoura voltando devagar ao branco."""
    return 255 * cv2.pow(np.clip(luz / (1 + 0.35 * luz), 0, 1), 1 / 2.2)


def _desenhado(desenha):
    """Uma máscara (0 a 1) no tamanho do teclado de frente, com as beiras lisas: desenha(o desenho, vezes) a faz `vezes` maior."""
    vezes = 3
    imagem = Image.new("L", (DE_FRENTE[0] * vezes, DE_FRENTE[1] * vezes), 0)
    desenha(ImageDraw.Draw(imagem), vezes)
    return cv2.resize(np.asarray(imagem), DE_FRENTE, interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def _todas_as_teclas():
    for n, fileira in enumerate(FILEIRAS):
        x = float(MOLDURA)
        for nome, larga in fileira:
            yield nome, x, MOLDURA + n * LADO, x + larga * LADO, MOLDURA + (n + 1) * LADO
            x += larga * LADO


def _simbolo(desenho, vezes, nome, x, y):
    """O risco do que não é letra: as setas do tab, do apagar, do enter e do shift."""
    riscos = {TAB: (((-12, 0), (11, 0)), ((3, -8), (11, 0), (3, 8)), ((15, -8), (15, 8))),
              APAGA: (((-15, 0), (15, 0)), ((-7, -8), (-15, 0), (-7, 8))),
              ENTER: (((14, -11), (14, 4), (-14, 4)), ((-6, -4), (-14, 4), (-6, 12))),
              SOBE: (((0, -12), (12, 1), (6, 1), (6, 11), (-6, 11), (-6, 1), (-12, 1), (0, -12)),)}[nome]
    for risco in riscos:
        desenho.line([((x + a) * vezes, (y + b) * vezes) for a, b in risco], fill=255, width=round(3.4 * vezes), joint="curve")


def _as_teclas(desce):
    """(a luz que a tecla devolve, só o tampo dela, as letras) de todas, com o tampo `desce` px abaixo do lugar."""
    def pes(desenho, vezes):
        for _nome, x0, y0, x1, y1 in _todas_as_teclas():
            desenho.rounded_rectangle([(k * vezes) for k in (x0 + VAO, y0 + VAO, x1 - VAO, y1 - VAO)], 12 * vezes, fill=255)

    def tampos(desenho, vezes):
        for _nome, x0, y0, x1, y1 in _todas_as_teclas():
            desenho.rounded_rectangle([(k * vezes) for k in (x0 + VAO + 7, y0 + VAO + 3 + desce, x1 - VAO - 7, y1 - VAO - 12 + desce)],
                                      10 * vezes, fill=255)

    def letras(desenho, vezes):
        grande, miuda = (ImageFont.truetype(os.path.join(base.PASTA, "letras", LETRA), tamanho * vezes) for tamanho in (34, 18))
        for nome, x0, y0, x1, y1 in _todas_as_teclas():
            x, y = (x0 + x1) / 2, (y0 + y1) / 2 - 4 + desce
            if nome in (TAB, APAGA, ENTER, SOBE):
                _simbolo(desenho, vezes, nome, x, y)
            elif nome != " ":
                desenho.text((x * vezes, y * vezes), nome, font=grande if len(nome) == 1 else miuda, fill=255, anchor="mm")
    pe, tampo, letra = _desenhado(pes), _desenhado(tampos), _desenhado(letras)
    linha = (np.arange(DE_FRENTE[1], dtype=np.float32) - MOLDURA) % LADO / LADO             # o alto da tecla pega mais luz
    beira = np.clip(tampo - np.roll(tampo, 3, 0), 0, 1)
    return pe * 0.55 * (1 - tampo) + tampo * (1.25 - 0.45 * linha[:, None]) + beira * 1.5, tampo, letra


class Digitada:
    """
    A frase de uma cena digitada letra por letra, com o cursor na frente (a do teclado e a da barra de busca, desenho_da_busca). frase: a
    desenho_da_cena.Frase dela, com o lugar de cada linha digitada; partes: a frase em partes; inteira(quadro): a põe inteira no quadro
    (uint8). teclas: [(a hora, a tecla, a linha, quantas letras dela já ficam escritas)].
    """

    def __init__(self, revela, frase, partes, inteira):
        self.frase, self.teclas = frase, []
        horas = iter(cena_da_frase.teclas_da_frase(partes))
        for n, linha in enumerate(frase.digitadas):
            self.teclas += [(revela - next(horas), _sem_acento(letra), n, k + 1) for k, letra in enumerate(linha["texto"])]
        self._guardar(inteira)

    def _guardar(self, inteira):
        """A frase inteira, com quanto do fundo passa por ela e a tinta, e as faixas da tela de cada linha digitada."""
        no_preto, no_branco = (np.full((ALTURA, LARGURA, 3), tom, np.uint8) for tom in (0, 255))
        inteira(no_preto)
        inteira(no_branco)
        self.tinta = no_preto.astype(np.float32)
        self.passa = np.clip((no_branco.astype(np.float32) - self.tinta) / 255, 0, 1)
        self.linhas, de = [], round(self.frase.y_do_fio + 7 * E)
        for linha in self.frase.digitadas:
            ate = round(linha["base"] + 0.32 * linha["alta"])
            self.linhas.append(dict(linha, de=de, ate=ate))
            de = ate
        self.linhas[-1]["ate"] = min(ALTURA, self.linhas[-1]["ate"] + round(30 * E))

    def _ate_a_letra(self, linha, k):
        """Onde estão as k primeiras letras da linha (0 a 1), com a sombra perto delas, sem pegar a ponta da seguinte."""
        imagem = Image.new("L", (LARGURA, linha["ate"] - linha["de"]), 0)
        if k:
            ImageDraw.Draw(imagem).text((linha["x"], linha["base"] - linha["de"]), linha["texto"][:k], font=linha["letra"], fill=255,
                                        anchor="ls")
        return np.clip(cv2.GaussianBlur(np.asarray(imagem, np.float32) / 255, (0, 0), 2.5 * E) * 6, 0, 1)[..., None]

    def escrever(self, quadro, t):
        """A frase até a letra já digitada, com o cursor na frente, no quadro (float, 0 a 255)."""
        ja_foram = [tecla for tecla in self.teclas if tecla[0] <= t + 1e-6]
        n, k = ja_foram[-1][2:] if ja_foram else (0, 0)
        de, ate = round((self.frase.de - 14) * E), self.linhas[0]["de"]
        entra = base.suave(t / 0.34)
        quadro[de:ate] = quadro[de:ate] * (1 - (1 - self.passa[de:ate]) * entra) + self.tinta[de:ate] * entra
        x = np.arange(LARGURA, dtype=np.float32)[None]
        for i, linha in enumerate(self.linhas[:n + 1]):
            de, ate = linha["de"], linha["ate"]
            ja = 1.0 if i < n or k == len(linha["texto"]) else self._ate_a_letra(linha, k)
            tinta, passa = self.tinta[de:ate], self.passa[de:ate]
            # A letra que acabou de sair ainda está quente.
            quente = np.zeros_like(x)
            for hora, _tecla, dela, quantas in ja_foram[-6:]:
                if dela == i:
                    da, a = (linha["x"] + linha["letra"].getlength(linha["texto"][:q]) for q in (quantas - 1, quantas))
                    quente += ((x >= da) & (x < a)) * math.exp(-(t - hora) / 0.09)
            if quente.any():
                quente = cv2.GaussianBlur(quente, (0, 0), 4)[..., None]
                tinta = np.minimum(tinta * (1 + 0.35 * quente) + 46 * quente * (1 - passa), 255)
            quadro[de:ate] = quadro[de:ate] * (1 - (1 - passa) * ja) + tinta * ja
        self._o_cursor(quadro, self.linhas[n], k, t - (ja_foram[-1][0] if ja_foram else -1.0))

    def _o_cursor(self, quadro, linha, k, parado):
        """O cursor fica aceso enquanto alguém digita e, parado, pisca."""
        if parado > 0.20 and int((parado - 0.20) / 0.13) % 2 == 0:
            return
        x = round(linha["x"] + linha["letra"].getlength(linha["texto"][:k]) + 8 * E)
        de, ate, larga = round(linha["base"] - 0.80 * linha["alta"]), round(linha["base"] + 0.14 * linha["alta"]), round(3 * E)
        quadro[de:ate, x:x + larga] = np.float32(self.frase.tinta["fio"])


class Teclado:
    """
    O teclado de uma cena que se revela em `revela`; frase, partes e inteira: os da Digitada.
    """

    def __init__(self, revela, frase, partes, inteira):
        self.revela, self.frase, self.digitada = revela, frase, Digitada(revela, frase, partes, inteira)
        self.teclas = self.digitada.teclas
        self.lugares = onde_ficam()
        self._desenhar_o_teclado()
        self._deitar_na_mesa()

    # --- O teclado ---

    def _desenhar_o_teclado(self):
        """Quanto cada ponto do teclado de frente devolve da luz do quarto e da do LED, com a tecla em cima e com ela afundada."""
        larga, alta = DE_FRENTE

        def retangulo(entra, raio):
            return _desenhado(lambda desenho, vezes: desenho.rounded_rectangle(
                [entra * vezes, entra * vezes, (larga - entra) * vezes - 1, (alta - entra) * vezes - 1], raio * vezes, fill=255))
        self.corpo, dentro = retangulo(0, 25), retangulo(MOLDURA - 7, 15)
        aro = np.clip(self.corpo - np.roll(self.corpo, 3, 0), 0, 1) + 0.5 * np.clip(self.corpo - np.roll(self.corpo, -3, 0), 0, 1)
        do_corpo = self.corpo * (1 - dentro) * 0.55 + aro * 1.8
        self.em_cima, self.embaixo = [], []
        for desce, guarda in ((0, self.em_cima), (AFUNDA, self.embaixo)):
            teclas, tampo, letras = _as_teclas(desce)
            if not desce:
                fresta = dentro * (1 - cv2.GaussianBlur((teclas > 0.02).astype(np.float32), (0, 0), 1.0))
                # A luz da fresta que entra pela beira da tecla, meio clara, e a que ainda chega ao tampo.
                sangra = cv2.GaussianBlur(fresta, (0, 0), 6) * 1.25 + cv2.GaussianBlur(fresta, (0, 0), 18) * 0.55
                sangra = np.clip(sangra, 0, 1.3) * self.corpo * (1 - fresta)
            guarda += [1.6 * do_corpo + 1.9 * teclas + 3.8 * letras,
                       0.10 * do_corpo + 0.16 * sangra * teclas + 1.45 * fresta + 0.80 * letras, 0.34 * tampo + 1.6 * letras]
        # A tela pequena das contas da luz: 1 ponto a cada 4 px do teclado de frente.
        y, x = np.mgrid[0:alta // 4, 0:larga // 4].astype(np.float32) * 4 + 2
        self.pequena = x, y

    def _deitar_na_mesa(self):
        """O jeito (a perspectiva) do teclado na tela, abaixo da frase, a mesa e o lugar do Enter."""
        cima = min(max(SOBE_ATE, self.frase.ate + FOLGA), NAO_PASSA_DE - ALTO)
        meio, larga, alta = LARGURA / E / 2, *DE_FRENTE
        cantos = [(meio - DE_CIMA / 2, cima), (meio + DE_CIMA / 2, cima),
                  (meio + DE_BAIXO / 2, cima + ALTO), (meio - DE_BAIXO / 2, cima + ALTO)]
        self.de, self.ate = math.floor(cima * E) - 2, math.ceil((cima + ALTO) * E) + 3
        self.jeito = cv2.getPerspectiveTransform(np.float32([(0, 0), (larga, 0), (larga, alta), (0, alta)]),
                                                 np.float32([(x * E, y * E - self.de) for x, y in cantos]))
        x0, y0, x1, y1 = self.lugares[ENTER]
        onde = cv2.perspectiveTransform(np.float32([[((x0 + x1) / 2, (y0 + y1) / 2)]]), self.jeito)[0, 0]
        self.do_enter = float(onde[0]), float(onde[1]) + self.de
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
        self.longe = np.rint(np.hypot(x - self.do_enter[0], y - self.do_enter[1])).astype(np.int32)
        # A mesa: escura, mais ainda nas pontas, e o grão, que também não deixa o escuro virar degraus.
        y, x = np.mgrid[0:ALTURA // 8, 0:LARGURA // 8].astype(np.float32) * 8 + 4
        some = 1 - 0.5 * np.hypot((x / LARGURA - 0.5) * 1.1, y / ALTURA - 0.45)
        self.mesa = (MESA * some * (1 + 0.18 * base.nuvens(12, 300 * E / 8, LARGURA // 8, ALTURA // 8)))[..., None]
        self.volta = np.arctan2(y - self.do_enter[1], x - self.do_enter[0]) / (2 * math.pi)
        grao = np.random.default_rng(5).standard_normal((ALTURA, LARGURA)).astype(np.float32)
        self.grao = (1.5 * cv2.GaussianBlur(grao, (0, 0), 0.8))[..., None]
        # A partir deste raio, a roda já cobriu o teclado e a frase, e fora dela só há a mesa escura.
        self.escura, pontas = self._o_fundo(np.zeros((ALTURA // 8, LARGURA // 8, 3), np.float32)), [(0, self.frase.de * E), (0, self.ate)]
        self.cobre_tudo = max(math.hypot(x - self.do_enter[0], y - self.do_enter[1]) for x, y in pontas) + 70 * E

    def _o_fundo(self, clarao):
        """A mesa com o clarão do teclado (na tela pequena) em cima dela e no ar, no tamanho do vídeo."""
        fundo = _na_tela(self.mesa * (np.float32(AR) + 0.95 * clarao) + 0.05 * clarao)
        return cv2.resize(fundo, (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC) + self.grao

    def _luz_das_teclas(self, t):
        """(a luz que corre pelas frestas, na tela pequena; [(o lugar, a força, há quanto tempo)] das teclas ainda acesas) no segundo t."""
        x, y = self.pequena
        corre, acesas = np.full_like(x, REPOUSO), []
        for hora, tecla, forca in [(hora, tecla, 1.0) for hora, tecla, _n, _k in self.teclas] + [(self.revela - 0.02, ENTER, 1.7)]:
            dt = t - hora
            if not -1e-6 <= dt < 0.55 or tecla not in self.lugares:
                continue
            x0, y0, x1, y1 = self.lugares[tecla]
            acesas.append((self.lugares[tecla], forca * math.exp(-dt / 0.12), dt))
            chega = np.hypot(np.maximum(np.abs(x - (x0 + x1) / 2) - (x1 - x0) / 2 + 25, 0), y - (y0 + y1) / 2)
            anda = 38 + 630 * dt
            corre += forca * (0.50 * np.exp(-((chega - anda) / 28) ** 2) * math.exp(-dt / 0.16)
                              + 1.05 * np.exp(-(chega / 50) ** 2) * math.exp(-dt / 0.13))
        return corre, acesas

    def _de_frente(self, t, raio):
        """O teclado de frente no segundo t, em luz linear (altura, largura, 4: a cor e o quanto tapa)."""
        x, y = self.pequena
        corre, acesas = self._luz_das_teclas(t)
        if raio is not None:                                    # a luz do Enter, logo à frente da roda que cresce
            meio = [(a + b) / 2 for a, b in zip(self.lugares[ENTER][:2], self.lugares[ENTER][2:])]
            frente = np.hypot(x - meio[0], y - meio[1]) - raio * DE_FRENTE[0] / ((DE_CIMA + DE_BAIXO) / 2 * E)
            corre = corre + 1.5 * np.exp(-np.maximum(frente, 0) / 140)
        cor = neon(0.62 * x / DE_FRENTE[0] + 0.25 * y / DE_FRENTE[1] - 0.32 * t + 0.10)
        cor, luz = (cv2.resize(campo, DE_FRENTE, interpolation=cv2.INTER_LINEAR) for campo in (cor, cor * corre[..., None]))
        no_ar, no_led, brilha = self.em_cima[0].copy(), self.em_cima[1].copy(), np.zeros_like(self.corpo)
        for (x0, y0, x1, y1), forca, dt in acesas:
            onde = slice(y0, y1), slice(x0, x1)
            estado = self.em_cima
            if dt < 0.10:
                estado = self.embaixo
                no_ar[onde], no_led[onde] = estado[0][onde], estado[1][onde]
            brilha[onde] = np.maximum(brilha[onde], forca * estado[2][onde])
        tela = no_ar[..., None] * np.float32(AR) + no_led[..., None] * luz + brilha[..., None] * (0.55 * np.float32(BRANCA) + 0.45 * cor)
        return np.dstack([tela, self.corpo]).astype(np.float32)

    # --- O quadro ---

    def no_tempo(self, imagem, t):
        """O quadro do segundo t; imagem: o do vídeo."""
        p = min(max((t - self.revela) / REVELACAO, 0.0), 1.0)
        raio = (float(self.longe.max()) + 110 * E) * (0.10 * p + 0.90 * p ** 1.7) if p > 0 else None
        if raio is not None and raio > self.cobre_tudo:
            return self._com_a_roda(self.escura, imagem, t, p, raio)
        faixa = cv2.warpPerspective(self._de_frente(t, raio), self.jeito, (LARGURA, self.ate - self.de), flags=cv2.INTER_LINEAR)
        # O clarão do teclado na mesa e no ar, feito numa tela pequena.
        clarao, de = np.zeros((ALTURA // 8, LARGURA // 8, 3), np.float32), round(self.de / 8)
        menor = cv2.resize(faixa[..., :3], (LARGURA // 8, round((self.ate - self.de) / 8)), interpolation=cv2.INTER_AREA)
        clarao[de:de + len(menor)] = menor
        clarao = cv2.GaussianBlur(clarao, (0, 0), 2.2) * 0.42 + cv2.GaussianBlur(clarao, (0, 0), 13) * 1.15
        tela = self._o_fundo(clarao)
        no_ar = cv2.resize(clarao, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)[self.de:self.ate]
        tapa = faixa[..., 3:]
        tela[self.de:self.ate] = tela[self.de:self.ate] * (1 - tapa) + _na_tela(faixa[..., :3] + 0.40 * no_ar * tapa)
        self.digitada.escrever(tela, t)
        return tela if raio is None else self._com_a_roda(tela, imagem, t, p, raio)

    def _com_a_roda(self, tela, imagem, t, p, raio):
        """A roda de luz que sai do Enter: dentro dela, o vídeo, mais claro perto da beira; na beira, o anel com as cores do LED."""
        # Tudo depende só de quanto falta para a beira: uma conta para cada px de distância, e cada ponto pega a dele.
        falta = raio - np.arange(int(self.longe.max()) + 1, dtype=np.float32)
        some = 1 - 0.6 * base.suave((p - 0.55) / 0.45)
        dentro = np.clip(falta / (10 * E) + 0.5, 0, 1)
        clareia = dentro * (1 + 0.75 * np.exp(-np.maximum(falta, 0) / (62 * E)) * (1 - p))
        fio, halo = np.exp(-(falta / (9 * E)) ** 2) * some, 0.5 * np.exp(-np.abs(falta) / (34 * E)) * some
        dentro, clareia, fio, halo = (np.take(conta, self.longe)[..., None] for conta in (dentro, clareia, fio, halo))
        cor = np.sqrt(neon(self.volta - 0.4 * t))
        do_fio, do_halo = (cv2.resize(campo, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR) for campo in (0.35 + 0.65 * cor, cor ** 3))
        pronta = np.minimum(tela * (1 - dentro) + imagem.astype(np.float32) * clareia, 255)
        return 255 - (255 - pronta) * (1 - np.minimum(fio * do_fio + halo * do_halo, 1))
