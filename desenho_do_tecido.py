"""
O pano da cena da frase do começo: o tecido ao vento (desenho_da_cena.TECIDO), para as roupas leves, e o lençol que cobre um móvel
(LENCOL).

O pano cobre a tela, franzido em cima como o decote de um vestido e com as ondas do vento, a frase bordada nele e a luz do sol por trás.
Quando ela acaba, uma rajada o solta, e ele voa para o alto, à direita, com a frase, mostrando o vídeo. Na roupa clara, o pano é claro, e
o bordado, no ouro fundo; na de cor, o pano é da cor dela. Nasceu do vestido que o Rafael aprovou em 26/12/2026.
O lençol quase não se mexe enquanto a frase é lida: alguém o belisca, em cima da frase, e o puxa para o alto, e o móvel aparece embaixo
dele. É a abertura do vídeo das cadeiras que o Claude fez em 28/12/2026.
Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.

O movimento de cada um vem pronto em midia/estilos, no tecido.npz e no lencol.npz (.claude/scripts/gerar_tecido.py): a posição de cada
ponto de uma malha, em px do vídeo.
Aqui ela só é desenhada. Na brisa, cada ponto da tela acha o seu lugar no pano, numa conta que não custa nada; no voo, o pano se dobra
por cima dele mesmo, e são os pontos dele que vão à tela, do mais longe ao mais perto, na tela menor, porque ali tudo sai borrado.
"""
import os
from functools import lru_cache

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
VENTO, PUXADO = "tecido", "lencol"      # os dois movimentos, com o nome do arquivo de cada um
# A malha guardada, os instantes dela por segundo na brisa e no voo, o segundo em que ele se solta e quanto dura o voo de cada um.
COLUNAS, LINHAS, NA_BRISA, NO_VOO, SOLTA, VOO = 66, 52, 30, 60, 2.10, {VENTO: 0.95, PUXADO: 0.80}
LARGO, ALTO = 1660.0, 2500.0            # o pano esticado, em px do vídeo
X0, X1, Y0 = -170.0, 1250.0, -150.0     # onde ele está preso
OLHO = 2700.0                           # do olho até o pano: a perspectiva
FINO = 1.18                             # px entre os pontos do desenho dele
DE_LADO, VEZES = 8, 8                   # px de cada ponto da conta da brisa, e quantos pontos ela lê em cada casa da malha
AINDA_PRESO = 0.10                      # s depois de solto em que ele ainda cobre a tela sem se dobrar: a letra segue nítida
OBTURADOR, BORROES = 1 / 38, 13         # o tempo que cada quadro do voo guarda, e em quantos passos
A_TRAMA_SOME = 0.30                     # s: no ar, os fios somem aos poucos no borrado
CLARA, TOM_CLARO = (200, 118), 247      # a roupa clara: a cor mais forte e a mais fraca dela, a partir daqui; o tom do pano dela
LINHO = np.array([246, 241, 232], np.float32)
DO_LENCOL, TRAMA_DO_LENCOL = (250, 247, 240), 0.55      # a cor dele, sempre claro, e quanto do canelado do vestido ele tem


def e_clara(cor):
    """A roupa é clara (branca, creme, rosa-bebê)? O pano dela é claro, e a frase, no ouro fundo."""
    return bool(cor) and max(cor) >= CLARA[0] and min(cor) >= CLARA[1]


def tom_claro(cor):
    """A cor da roupa clara como tecido na luz: a dela, puxada para o linho."""
    cor = np.array(cor, np.float32)
    return np.clip(0.55 * cor * (TOM_CLARO / cor.max()) + 0.45 * LINHO, 0, TOM_CLARO)


def arquivo(movimento):
    return os.path.join(base.PASTA, f"{movimento}.npz")


@lru_cache(None)
def malha(movimento=VENTO):
    """As posições guardadas do movimento: (instante, linha, coluna, x y z), em px do vídeo."""
    with np.load(arquivo(movimento)) as dados:
        planos, forma = dados["planos"].astype(np.uint16), tuple(dados["forma"])
    d = (planos[0] | planos[1] << 8).astype(np.uint16).view(np.int16).reshape((3,) + forma[:3])
    return np.moveaxis(np.cumsum(np.cumsum(d, axis=3, dtype=np.int32), axis=1), 0, -1).astype(np.float32)


def _no_instante(t, revela, movimento=VENTO):
    """A malha no segundo t da cena, em que a imagem se revela em `revela`."""
    todos, k = malha(movimento), NA_BRISA * SOLTA
    onde = k + (t - revela) * (NO_VOO if t >= revela else NA_BRISA)
    onde = min(max(onde, 0.0), len(todos) - 1.001)
    return todos[int(onde)] * (1 - onde % 1) + todos[int(onde) + 1] * (onde % 1)


def _na_tela(g):
    """Onde cada ponto da malha aparece, em px do vídeo."""
    perto = OLHO / np.maximum(OLHO - g[..., 2], 300)
    return LARGURA / 2 + (g[..., 0] - LARGURA / 2) * perto, ALTURA / 2 + (g[..., 1] - ALTURA / 2) * perto


def _fina(campo):
    """O campo da malha com VEZES pontos em cada casa: o cv2.remap só anda de 1/32 em 1/32 de casa, e a letra saía serrilhada."""
    return cv2.resize(campo.astype(np.float32), None, fx=VEZES, fy=VEZES, interpolation=cv2.INTER_CUBIC)


def _da_malha(fino, u, v):
    """O valor do campo (_fina) em cada lugar (u, v) do pano, em casas da malha."""
    return cv2.remap(fino, (u + 0.5) * VEZES - 0.5, (v + 0.5) * VEZES - 0.5, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def _luz(g):
    """(a inclinação para o lado, para baixo, a fundura da dobra) de cada ponto da malha (_fina): o que a luz precisa."""
    normal = np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0))
    normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-6)
    normal = np.where(normal[..., 2:] < 0, -normal, normal)
    fundura = g[..., 2] - cv2.GaussianBlur(g[..., 2], (0, 0), sigmaX=2.6, sigmaY=1.3)
    return [_fina(campo) for campo in (normal[..., 0], normal[..., 1], fundura)]


def _iluminado(nx, ny, fundo, x, y, claro):
    """Quanto da luz chega a cada ponto: a dobra virada para o sol acende, e o fundo dela escurece."""
    lado = np.clip(-0.62 * nx - 0.42 * ny, -1, 1)
    sol = np.exp(-(((x - 800) / 780) ** 2 + ((y - 620) / 980) ** 2))
    if claro:
        return (0.925 + 0.205 * lado - 0.125 * np.clip(-fundo / 17, 0, 1.25) + 0.03 * np.clip(fundo / 17, 0, 1.2)) * (0.86 + 0.20 * sol)
    return (0.92 + 0.46 * lado - 0.26 * np.clip(-fundo / 17, 0, 1.25) + 0.10 * np.clip(fundo / 17, 0, 1.2)) * (0.80 + 0.34 * sol)


@lru_cache(None)
def _trama():
    """O canelado fino, os fios e a bainha do pano esticado (1,0: a cor dele)."""
    w, h, sorte = int(LARGO / FINO), int(ALTO / FINO), np.random.default_rng(3)
    soma = np.zeros((h, w), np.float32)
    for sx, sy, forca in ((1.1, 34, 0.55), (2.6, 80, 0.9), (6.0, 160, 0.8)):
        riscos = cv2.GaussianBlur(sorte.standard_normal((h // 4, w)).astype(np.float32), (0, 0), sigmaX=sx, sigmaY=sy / 4)
        soma += cv2.resize(riscos / riscos.std(), (w, h)) * forca
    relevo = cv2.Sobel(soma, cv2.CV_32F, 1, 0, ksize=3)
    fio = sorte.standard_normal((h, w)).astype(np.float32)
    fio = cv2.GaussianBlur(fio, (0, 0), sigmaX=0.6, sigmaY=1.6) + cv2.GaussianBlur(fio[::-1], (0, 0), sigmaX=1.6, sigmaY=0.6)
    trama = 1 + 0.024 * np.clip(relevo / relevo.std(), -2.6, 2.6) + 0.011 * fio / fio.std()
    x, y = np.arange(w, dtype=np.float32)[None, :], np.arange(h, dtype=np.float32)[:, None]
    beira = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)) * FINO
    trama *= 1 - 0.10 * np.exp(-((beira - 34) / 2.6) ** 2) + 0.05 * np.exp(-((beira - 26) / 7) ** 2)
    return trama


def _da_trama(u, v):
    trama = _trama()
    return cv2.remap(trama, u * ((trama.shape[1] - 1) / (COLUNAS - 1)), v * ((trama.shape[0] - 1) / (LINHAS - 1)), cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_REPLICATE)


class Tecido:
    """O pano de uma cena: na_brisa e no_voo o desenham, com a estampa (o tom dele já com a frase, em px do vídeo) por cima."""

    def __init__(self, revela, claro, movimento=VENTO):
        self.revela, self.claro, self.movimento = revela, claro, movimento
        self.trama = TRAMA_DO_LENCOL if movimento == PUXADO else 1.0
        # Onde cada ponto do pano fica, em média, enquanto a frase é lida: por aí ela é bordada.
        lidos = [_na_tela(self._no_instante(t)) for t in np.arange(0.0, revela - 0.05, 0.1)]
        self.parado = [_fina(np.mean([lido[k] for lido in lidos], axis=0)) for k in range(2)]
        colunas, linhas = LARGURA // DE_LADO, ALTURA // DE_LADO
        self.x, self.y = np.meshgrid((np.arange(colunas, dtype=np.float32) + 0.5) * DE_LADO - 0.5,
                                     (np.arange(linhas, dtype=np.float32) + 0.5) * DE_LADO - 0.5)
        _trama()

    def _no_instante(self, t):
        return _no_instante(t, self.revela, self.movimento)

    def _cor(self, estampa, luz):
        cor = estampa * luz[..., None]
        if self.claro:
            # A sombra das dobras puxa para o bege quente.
            cor *= 1 - np.clip((0.98 - luz) / 0.45, 0, 1)[..., None] * np.array([0.0, 0.035, 0.10], np.float32)
        return cor

    def _fios(self, t):
        return self.trama * min(max(1 - (t - self.revela) / A_TRAMA_SOME, 0.0), 1.0)

    def _junto(self, t):
        """Quanto a frase anda com o pano: na brisa, a metade do que ele balança; na rajada, inteira, sem nenhum pulo."""
        return 0.45 + 0.55 * base.suave(min(max((t - self.revela) / 0.16, 0.0), 1.0))

    def na_brisa(self, estampa, t):
        """O quadro inteiro coberto pelo pano, com a frase nele: enquanto ela é lida e até AINDA_PRESO depois de ele se soltar."""
        g = self._no_instante(t)
        px, py = map(_fina, _na_tela(g))
        por_x, por_y = (COLUNAS - 1) / (X1 - X0), (LINHAS - 1) / (ALTO * 0.985)
        u, v = (self.x - X0) * por_x, (self.y - Y0) * por_y
        for _ in range(6):
            u, v = u + (self.x - _da_malha(px, u, v)) * por_x, v + (self.y - _da_malha(py, u, v)) * por_y
        para_o_lado, para_baixo, fundura = (_da_malha(campo, u, v) for campo in _luz(g))
        luz = _iluminado(para_o_lado, para_baixo, fundura, self.x, self.y, self.claro)
        dx, dy = (self._junto(t) * (_da_malha(self.parado[k], u, v) - eixo) for k, eixo in enumerate((self.x, self.y)))
        u, v, luz, dx, dy = (cv2.resize(campo, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR) for campo in (u, v, luz, dx, dy))
        luz = luz * (1 + (_da_trama(u, v) - 1) * self._fios(t))
        xx, yy = np.meshgrid(np.arange(LARGURA, dtype=np.float32), np.arange(ALTURA, dtype=np.float32))
        bordada = cv2.remap(estampa, xx + dx, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        return self._cor(bordada, luz)

    def _solto(self, estampa, t):
        """
        O pano no ar, na tela menor, com os pontos dele do mais longe ao mais perto: (a cor, onde ele cobre, quanto cada ponto anda
        para o lado e para baixo enquanto o quadro é feito, em px dela). None fora da tela.
        """
        g, antes, depois = (self._no_instante(t + parte * OBTURADOR) for parte in (0, -0.5, 0.5))
        largura, altura = round(LARGURA / E), round(ALTURA / E)
        w, h = int(LARGO / E / FINO), int(ALTO / E / FINO)
        gx, gy = _na_tela(g)
        dentro = (gx > -90) & (gx < LARGURA + 90) & (gy > -90) & (gy < ALTURA + 90)
        if not dentro.any():
            return None
        # Só o pedaço da malha que cai na tela.
        linhas, colunas = np.where(dentro.any(1))[0], np.where(dentro.any(0))[0]
        a0, a1 = max(linhas[0] - 1, 0) * (h - 1) // (LINHAS - 1), min(linhas[-1] + 1, LINHAS - 1) * (h - 1) // (LINHAS - 1) + 1
        b0, b1 = max(colunas[0] - 1, 0) * (w - 1) // (COLUNAS - 1), min(colunas[-1] + 1, COLUNAS - 1) * (w - 1) // (COLUNAS - 1) + 1
        u, v = np.meshgrid(np.arange(b0, b1, dtype=np.float32) * ((COLUNAS - 1) / (w - 1)),
                           np.arange(a0, a1, dtype=np.float32) * ((LINHAS - 1) / (h - 1)))
        ponto = np.dstack([_da_malha(_fina(g[..., k]), u, v) for k in range(3)])
        x, y = _na_tela(ponto)
        ix, iy = np.rint(x / E - 0.17).astype(np.int32), np.rint(y / E - 0.17).astype(np.int32)
        qual = np.flatnonzero(((ix >= 0) & (ix < largura) & (iy >= 0) & (iy < altura)).ravel())
        if not len(qual):
            return None
        qual = qual[np.argsort(np.clip(ponto[..., 2].ravel()[qual] * 8 + 16000, 0, 32000).astype(np.int16), kind="stable")]
        tela = np.full(largura * altura, -1, np.int32)
        tela[iy.ravel()[qual] * largura + ix.ravel()[qual]] = qual
        tela = tela.reshape(altura, largura)
        # Os furinhos, onde o pano está mais perto do olho: o ponto vizinho, sem engordar a beirada dele.
        cobre = cv2.morphologyEx((tela >= 0).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        for eixo, passo in ((1, 1), (1, -1), (0, 1), (0, -1)) * 2:
            falta = (tela < 0) & (cobre > 0)
            if not falta.any():
                break
            tela = np.where(falta, np.roll(tela, passo, eixo), tela)
        tem = (tela >= 0) & (cobre > 0)
        onde = np.where(tem, tela, 0)
        u, v, x, y = (campo.ravel()[onde] for campo in (u, v, x, y))
        xx, yy = np.meshgrid((np.arange(largura, dtype=np.float32) + 0.5) * E, (np.arange(altura, dtype=np.float32) + 0.5) * E)
        para_o_lado, para_baixo, fundura = (_da_malha(campo, u, v) for campo in _luz(g))
        luz = _iluminado(para_o_lado, para_baixo, fundura, xx, yy, self.claro)
        if self._fios(t) > 0:
            luz = luz * (1 + (_da_trama(u, v) - 1) * self._fios(t))
        # A frase vai com ele, no lugar exato: o ponto do pano que a tela guardou cai um pouco ao lado do meio do ponto dela.
        junto = self._junto(t)
        mx, my = (eixo + junto * (_da_malha(self.parado[k], u, v) - do_pano) for k, (eixo, do_pano) in enumerate(((xx, x), (yy, y))))
        bordada = cv2.remap(estampa, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        anda = [_da_malha(_fina((fim - comeco) / E), u, v) for comeco, fim in zip(_na_tela(antes), _na_tela(depois))]
        return self._cor(bordada, luz), tem.astype(np.float32), anda

    def no_voo(self, imagem, estampa, t):
        """O vídeo por baixo do pano que vai embora, com o borrado do voo e a sombra dele."""
        if t < self.revela + AINDA_PRESO:
            return self.na_brisa(estampa, t)
        feito = self._solto(estampa, t)
        if feito is None:
            return imagem.astype(np.float32)
        cor, tem, anda = feito
        # Cada ponto borra no rumo em que o pano passa por ele; o que está fora dele, no do pedaço mais perto.
        perto = cv2.GaussianBlur(tem, (0, 0), 24) + 1e-4
        rumos = [np.where(tem > 0, eixo, (cv2.GaussianBlur(eixo * tem, (0, 0), 24) + 1e-4 * (eixo * tem).sum() / tem.sum()) / perto)
                 for eixo in anda]
        rumos = [cv2.GaussianBlur(eixo.astype(np.float32), (0, 0), 3) for eixo in rumos]
        camada = np.dstack([cor * tem[..., None], tem])
        xx, yy = np.meshgrid(np.arange(tem.shape[1], dtype=np.float32), np.arange(tem.shape[0], dtype=np.float32))
        soma = np.zeros_like(camada)
        for k in range(BORROES):
            parte = k / (BORROES - 1) - 0.5
            soma += cv2.remap(camada, xx - parte * rumos[0], yy - parte * rumos[1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        soma, tapa = soma[..., :3] / BORROES, soma[..., 3] / BORROES
        pequena = cv2.GaussianBlur(cv2.resize(tapa, (tem.shape[1] // 4, tem.shape[0] // 4), interpolation=cv2.INTER_AREA), (0, 0), 9)
        sombra = cv2.warpAffine(pequena, np.float32([[1, 0, -9], [0, 1, 12]]), pequena.shape[::-1], borderMode=cv2.BORDER_REPLICATE)
        soma, tapa, sombra = (cv2.resize(campo, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR) for campo in (soma, tapa, sombra))
        return imagem * (1 - 0.34 * np.clip(sombra, 0, 1))[..., None] * (1 - tapa[..., None]) + soma
