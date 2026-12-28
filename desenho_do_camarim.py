"""
O espelho de camarim da cena da frase do começo (desenho_da_cena.CAMARIM), para o que é de beleza (maquiagem, pele, cabelo e unhas) e para
o próprio espelho: um espelho escuro com a moldura cheia de lâmpadas, que acendem de baixo para cima, uma fileira de cada vez. Com todas
acesas, a imagem aparece nele, no lugar da frase, e a câmera entra no espelho.

A moldura, o vidro e as lâmpadas apagadas são desenhados uma vez; a luz de cada fileira, também uma vez e na tela menor, e a cada quadro só
entra a parte dela que já acendeu. No fim, o espelho inteiro cresce, com a imagem dentro dele, até o vidro passar da tela (28/12/2026):
DECISOES.md, Shopee Vídeo.
"""
import cv2
import numpy as np

import desenho_da_busca
import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.10                        # s, como em desenho_da_cena
# As medidas daqui para baixo são as da tela menor, 720x1280. O vidro tem a proporção da tela, no meio dela, e a moldura cabe no que o app
# mostra (edicao_video.VISIVEL_NO_APP).
VIDRO, MEIO, RAIO = 0.70, (360.0, 640.0), 26.0
MOLDURA = 58.0                          # a grossura dela, com as lâmpadas no meio
LAMPADA, ENTRE_ELAS = 15.0, 128.0       # o raio e a distância entre duas, na altura
# As fileiras acendem de baixo para cima, as duas pontas ao mesmo tempo, e as do alto por último, dos cantos para o meio: a 1ª, ANTES s
# antes da revelação, e uma a cada PASSO, nas batidas do som (cena_da_frase.SONS).
ANTES, PASSO, ACENDE = 1.42, 0.105, 0.14
CRESCE = 1.49                           # quantas vezes o espelho cresce: os cantos redondos do vidro também saem da tela
ENTRA = (0.10, 0.94)                    # a parte da revelação em que a câmera entra nele
TROCA = 0.40                            # e a em que a imagem aparece no lugar da frase
QUENTE, CLARO, NUCLEO = (255, 196, 118), (255, 226, 172), (255, 250, 236)
OURO, OURO_ESCURO = (226, 180, 104), (96, 66, 34)
SEM_COR = (92, 58, 74)                  # a da moldura no produto sem cor: um vinho rosado


def _cor(tom):
    return np.array(tom, np.float32)


def tom_da_moldura(cor):
    """A cor do produto escurecida, para o ouro e a luz aparecerem; o vinho no que não tem cor."""
    if not cor:
        return SEM_COR
    maior, menor = float(max(cor)), float(min(cor))
    if maior < 40 or (maior - menor) / maior < 0.18:
        return SEM_COR
    return tuple(round(96 * (0.22 + 0.78 * (canal - menor) / (maior - menor))) for canal in cor)


def as_lampadas():
    """[(x, y, a fileira em que acende)], na tela menor: as duas colunas e o alto, das pontas para o meio."""
    lado = 360 * VIDRO + MOLDURA / 2
    alto = MEIO[1] - 640 * VIDRO - MOLDURA / 2
    linhas = [alto + ENTRE_ELAS * k for k in range(8)]
    todas = [(MEIO[0] + lado * de, y, len(linhas) - 1 - k) for k, y in enumerate(linhas) for de in (-1, 1)]
    return todas + [(MEIO[0] + lado * de * longe, alto, len(linhas) + ordem) for ordem, longe in enumerate((0.60, 0.20)) for de in (-1, 1)]


FILEIRAS = 1 + max(fileira for _x, _y, fileira in as_lampadas())


class Camarim:
    """O espelho de uma cena que se revela em `revela`; cor: a do produto."""

    def __init__(self, revela, cor=None):
        self.revela, self.lampadas = revela, as_lampadas()
        meia_largura, meia_altura = 360 * VIDRO, 640 * VIDRO
        dentro = desenho_da_busca.caixa_redonda((ALTURA, LARGURA), *(E * v for v in (
            MEIO[0] - meia_largura, MEIO[1] - meia_altura, MEIO[0] + meia_largura, MEIO[1] + meia_altura, RAIO))) / E
        na_moldura = desenho_da_busca.caixa_redonda((ALTURA, LARGURA), *(E * v for v in (
            MEIO[0] - meia_largura - MOLDURA, MEIO[1] - meia_altura - MOLDURA, MEIO[0] + meia_largura + MOLDURA,
            MEIO[1] + meia_altura + MOLDURA, RAIO + 18))) / E
        self.vidro = np.clip(dentro * E + 0.5, 0, 1).astype(np.float32)
        self.apagado = self._apagado(dentro, na_moldura, _cor(tom_da_moldura(cor)))
        self.luzes = self._as_luzes()
        self.pronto = None                       # o espelho com todas acesas
        self.inteiro = None                      # e ele com a frase, para a câmera entrar nele

    def _apagado(self, dentro, na_moldura, tom):
        """A parede, a moldura laqueada com os dois fios de ouro, o vidro escuro e as lâmpadas ainda apagadas, em float."""
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) / E
        parede = tom * (0.16 + 0.16 * np.exp(-((y - 420) / 420) ** 2))[..., None]
        # A sombra que a moldura deixa na parede.
        parede = parede * (1 - 0.55 * np.clip(1 + na_moldura / 26, 0, 1))[..., None]
        brilho = 0.62 + 0.30 * np.exp(-((x * 0.55 + y - 330) / 210) ** 2) + 0.16 * np.exp(-((x * 0.55 + y - 1010) / 150) ** 2)
        relevo = 0.26 * np.clip(1 - np.abs(na_moldura - 5) / 7, 0, 1) - 0.20 * np.clip(1 - np.abs(-dentro - 6) / 9, 0, 1)
        laca = tom * (brilho + relevo)[..., None]
        fundo_do_vidro = (tom * 0.34 + _cor((9, 8, 13))) * (0.55 + 0.45 * np.clip(1 - (y - 190) / 900, 0, 1))[..., None]
        # Junto da beira, o vidro escurece: a moldura fica na frente dele.
        fundo_do_vidro = fundo_do_vidro * (0.45 + 0.55 * np.clip(dentro / 34, 0, 1))[..., None]
        moldura, vidro = np.clip(na_moldura * E + 0.5, 0, 1)[..., None], self.vidro[..., None]
        tela = parede * (1 - moldura) + laca * moldura
        tela = tela * (1 - vidro) + fundo_do_vidro * vidro
        luz_do_fio = (0.55 + 0.45 * np.cos((x * 0.8 + y) / 74))[..., None]
        ouro = _cor(OURO_ESCURO) * (1 - luz_do_fio) + _cor(OURO) * luz_do_fio
        for longe, grossura in ((na_moldura, 2.6), (dentro + 1.6, 3.0)):
            fio = np.clip((grossura / 2 - np.abs(longe - grossura / 2)) * E + 0.5, 0, 1)[..., None]
            tela = tela * (1 - fio) + ouro * fio
        for cx, cy, _fileira in self.lampadas:
            self._uma_lampada(tela, cx, cy, None)
        return tela.astype(np.float32)

    @staticmethod
    def _uma_lampada(tela, cx, cy, acesa):
        """A lâmpada redonda em (cx, cy): apagada (acesa None), com o soquete de ouro, ou o quanto ela já acendeu."""
        folga = LAMPADA + 12
        x0, y0 = max(0, int((cx - folga) * E)), max(0, int((cy - folga) * E))
        parte = tela[y0:int((cy + folga) * E), x0:int((cx + folga) * E)]
        y, x = np.mgrid[0:parte.shape[0], 0:parte.shape[1]].astype(np.float32)
        dx, dy = (x + x0) / E - cx, (y + y0) / E - cy
        longe = np.hypot(dx, dy)
        bola = np.clip((LAMPADA - longe) * E + 0.5, 0, 1)[..., None]
        if acesa is None:
            soquete = np.clip((LAMPADA + 5 - longe) * E + 0.5, 0, 1)[..., None]
            sombra = np.clip(1 - np.hypot(dx - 2, dy - 4) / (LAMPADA + 11), 0, 1)[..., None]
            parte[:] = parte * (1 - 0.6 * sombra)
            metal = _cor(OURO) * (0.55 + 0.35 * (-(dx + dy) / (LAMPADA + 5)))[..., None]
            parte[:] = parte * (1 - soquete) + np.clip(metal, 24, 255) * soquete
            vidro = _cor((74, 66, 64)) * (0.60 + 0.75 * np.clip(1 - np.hypot(dx + 5, dy + 6) / LAMPADA, 0, 1))[..., None]
            parte[:] = parte * (1 - bola) + vidro * bola
            return
        perto = np.clip(longe / LAMPADA, 0, 1)[..., None]
        cheia = _cor(NUCLEO) * (1 - perto ** 3) + _cor(CLARO) * perto ** 3
        parte[:] = parte * (1 - bola * acesa) + cheia * bola * acesa

    def _as_luzes(self):
        """A luz que cada fileira joga em volta dela, na tela quatro vezes menor: [fileira](ALTURA/4, LARGURA/4)."""
        alto, largo = ALTURA // 4, LARGURA // 4
        y, x = np.mgrid[0:alto, 0:largo].astype(np.float32)
        x, y = (x + 0.5) * 4 / E, (y + 0.5) * 4 / E
        luzes = np.zeros((FILEIRAS, alto, largo), np.float32)
        for cx, cy, fileira in self.lampadas:
            longe = (x - cx) ** 2 + (y - cy) ** 2
            luzes[fileira] += sum(forca * np.exp(-longe / (2 * raio ** 2)) for forca, raio in ((0.85, 19.0), (0.34, 62.0), (0.10, 170.0)))
        return luzes

    def acesas(self, t):
        """O quanto cada fileira já acendeu no segundo t: passa um pouco do normal e assenta, como a lâmpada que liga."""
        q = np.clip((t - self.revela + ANTES - PASSO * np.arange(FILEIRAS, dtype=np.float32)) / ACENDE, 0, 1)
        return q * q * (3 - 2 * q) * (1 + 0.55 * np.sin(np.pi * q))

    def _aceso(self, t):
        """O espelho com as lâmpadas que já acenderam no segundo t, em float."""
        todas = t >= self.revela - ANTES + PASSO * (FILEIRAS - 1) + ACENDE
        if todas and self.pronto is not None:
            return self.pronto
        quanto = self.acesas(t)
        if quanto.max() <= 0:
            return self.apagado
        luz = cv2.resize(np.tensordot(quanto, self.luzes, 1), (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)[..., None]
        # A cor da moldura clareia pouco, e a luz quente vai por cima dela: ela não fica neon.
        tela = self.apagado * (1 + 0.42 * np.minimum(luz, 1.3)) + luz * _cor(QUENTE) * 0.60
        for cx, cy, fileira in self.lampadas:
            if quanto[fileira] > 0:
                self._uma_lampada(tela, cx, cy, min(1.0, float(quanto[fileira])))
        if todas:
            self.pronto = tela
        return tela

    def _com_o_reflexo(self, tela, t):
        """As duas faixas de luz que correm no vidro, de leve, e que só se veem com as lâmpadas acesas."""
        anda = 46 * base.suave(t / self.revela)
        y, x = np.mgrid[0:ALTURA // 4, 0:LARGURA // 4].astype(np.float32) * 4 / E
        ao_longo = x + 0.62 * y - 560 - anda
        faixa = np.exp(-(ao_longo / 46) ** 2) + 0.55 * np.exp(-((ao_longo - 128) / 17) ** 2)
        faixa = cv2.resize(faixa, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR) * self.vidro * float(min(1.0, self.acesas(t).mean()))
        return tela + faixa[..., None] * 15

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo; escrever(quadro): põe a frase no quadro (uint8)."""
        if t < self.revela:
            tela = np.clip(self._com_o_reflexo(self._aceso(t), t), 0, 255).astype(np.uint8)
            escrever(tela)
            return tela
        p = min(1.0, (t - self.revela) / REVELACAO)
        if self.inteiro is None:
            self.inteiro = np.clip(self._com_o_reflexo(self._aceso(self.revela), self.revela), 0, 255).astype(np.uint8)
            escrever(self.inteiro)
            self.inteiro = np.dstack([self.inteiro, np.round(self.vidro * 255).astype(np.uint8)])
        # A luz cresce de uma vez quando a imagem aparece e se apaga enquanto a câmera entra.
        clarao = float(base.suave(p / 0.16) * (1 - base.suave((p - 0.16) / 0.42)))
        vezes = 1 + (CRESCE - 1) * float(base.curva(*ENTRA, p))
        espelho = self._crescido(self.inteiro, vezes).astype(np.float32)
        vidro = espelho[..., 3:] / 255
        espelho = espelho[..., :3] * (1 + 0.28 * clarao)
        da_imagem = min(1.0, VIDRO * vezes)
        dentro = imagem if da_imagem >= 1 else self._crescido(imagem, da_imagem)
        dentro = dentro.astype(np.float32) * (1 + 0.38 * clarao)
        aparece = vidro * float(base.suave(p / TROCA))
        return espelho * (1 - aparece) + dentro * aparece

    @staticmethod
    def _crescido(imagem, vezes):
        """A imagem aumentada (ou reduzida) em volta do meio da tela."""
        meio_x, meio_y = MEIO[0] * E, MEIO[1] * E
        return cv2.warpAffine(imagem, np.float32([[vezes, 0, meio_x * (1 - vezes)], [0, vezes, meio_y * (1 - vezes)]]), (LARGURA, ALTURA),
                              flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
