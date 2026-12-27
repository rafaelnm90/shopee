"""
As nuvens da cena da frase do começo (desenho_da_cena.NUVENS), para o que é macio ou de dormir (travesseiro, manta, pantufa, chinelo tipo
nuvem, coisas de bebê): o mar de nuvens visto de cima, no amanhecer, com a frase dourada no céu; a câmera entra na nuvem, a tela fica
branca, e o vídeo aparece quando a névoa se abre.

Cada nuvem é um relevo de gomos de vários tamanhos, com a borda comida pelo ruído, aceso pelo sol baixo: o lado do sol fica dourado, e o de
baixo, lilás. São seis bancos, cada um numa distância, que andam em passos diferentes. As nuvens são macias: saem na metade do tamanho da
tela e são aumentadas, sem diferença e em um terço do tempo; o céu, a frase e o vídeo ficam no tamanho dele. Decisão do Claude pela P449 1
(27/12/2026): DECISOES.md, Shopee Vídeo.
"""
import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
METADE = 2
LARGA, ALTA, R = LARGURA // METADE, ALTURA // METADE, E / METADE     # a tela em que as nuvens são desenhadas
REVELACAO = 1.20                        # s, como em desenho_da_cena
BRANCO = (0.40, 0.44)                   # as partes dela em que a névoa acaba de tampar a tela e em que começa a se abrir
SOBRA = 1.35                            # a largura de cada banco, em telas: ele anda para o lado
# O céu, de cima para baixo (a parte da altura e a cor): escuro onde fica a frase, quente no horizonte.
CEU = ((0.0, (34, 42, 86)), (0.26, (66, 66, 122)), (0.46, (146, 104, 142)), (0.60, (226, 152, 142)), (0.70, (252, 202, 158)))
SOL = (0.70, 0.665)                     # onde ele nasce, em partes da tela
CLARA, SOMBRA, DOURADA = (255, 246, 243), (138, 122, 176), (255, 214, 168)
NEVOA, HORIZONTE = (232, 206, 220), (252, 200, 172)
# Os bancos, do fundo para a frente: (a altura do alto dele na tela, o tamanho dos gomos em px de 720x1280, o quanto a crista sobe e
# desce, a distância, quanto anda por segundo, quanto da luz do horizonte entra na cor dele).
BANCOS = ((0.640, 54, 26, 14.0, 2.0, 0.62), (0.668, 78, 40, 9.0, 3.2, 0.46), (0.704, 112, 58, 6.0, 5.0, 0.30),
          (0.752, 160, 84, 4.0, 8.0, 0.17), (0.818, 230, 118, 2.7, 12.0, 0.08), (0.905, 330, 150, 1.8, 18.0, 0.0))
FOLGA = 0.95                            # em gomos: o que sobra em cima de cada banco, para a crista não ser cortada


def _algodao(altura, largura, tamanho, semente):
    """O relevo do algodão, de 0 a 1: gomos redondos com vincos entre eles, cada um com gomos menores por cima."""
    soma, peso, total = np.zeros((altura, largura), np.float32), 1.0, 0.0
    for n in range(5):
        lado = tamanho / 1.95 ** n
        if lado < 3 * R:
            break
        manchas = base.nuvens(semente + 31 * n, lado, largura, altura, 1.12)
        # O vinco entre dois gomos é macio: a conta redonda perto do zero, e não o bico do módulo.
        gomo = manchas / max(1e-6, float(np.percentile(np.abs(manchas), 96)))
        soma += peso * np.sqrt(np.sqrt(gomo * gomo + 0.012))
        total, peso = total + peso, peso * 0.40
    return np.clip(soma / total, 0, 1.15)


def _banco(altura, largura, tamanho, sobe, do_horizonte, semente):
    """Um banco de nuvens pronto (RGB já multiplicado pelo quanto cobre, float32) e o quanto ele cobre, de 0 a 1."""
    tamanho, sobe = tamanho * R, sobe * R
    gomos = _algodao(altura, largura, tamanho, semente)
    y = np.arange(altura, dtype=np.float32)[:, None]
    # A crista: morros largos, com os gomos comendo e passando da linha dela.
    largos, miudos = (np.abs(base.nuvens(semente + n, lado, largura, 9)[4]) for n, lado in ((5, tamanho * 2.4), (6, tamanho)))
    crista = sobe * (1.55 - 1.5 * np.clip(1.5 * largos + 0.5 * miudos, 0, 1))[None] + FOLGA * tamanho
    fundo = (y - crista) / tamanho                              # quantos gomos abaixo da crista
    cobre = base.curva(0.02, 0.46, fundo * 1.5 + 0.95 * (gomos - 0.55))
    # A luz: o alto de cada gomo e o alto do banco acendem; os vincos e o pé ficam na sombra.
    relevo = cv2.GaussianBlur(gomos, (0, 0), max(1.2 / METADE, tamanho * 0.026)) * tamanho * 0.40
    para_baixo, para_o_lado = np.gradient(relevo)
    tamanho_da_normal = np.sqrt(para_baixo ** 2 + para_o_lado ** 2 + 1)
    de_cima, do_sol = para_baixo / tamanho_da_normal, (0.72 * para_baixo - 0.55 * para_o_lado) / tamanho_da_normal
    alto = 1 - base.curva(0.0, 1.35, fundo)
    macio = cv2.GaussianBlur(gomos, (0, 0), max(1.0 / METADE, tamanho * 0.030))
    luz = np.clip(0.30 + 0.42 * macio + 0.26 * de_cima + 0.32 * alto, 0, 1)[..., None]
    quente = (np.clip(0.25 + do_sol, 0, 1) ** 1.6 * (0.30 + 0.70 * alto))[..., None]
    cor = np.float32(SOMBRA) * (1 - luz) + np.float32(CLARA) * luz
    cor = cor * (1 - 0.62 * quente) + np.float32(DOURADA) * 0.62 * quente + 30 * quente
    # O pé some na névoa clara, de onde sai o banco da frente; o de longe pega a cor do horizonte.
    pe = (base.curva(0.55, 1.9, fundo) * 0.72)[..., None]
    cor = cor * (1 - pe) + np.float32(NEVOA) * pe
    cor = np.clip(cor * (1 - do_horizonte) + np.float32(HORIZONTE) * do_horizonte, 0, 255)
    return np.dstack([cor * cobre[..., None], cobre]).astype(np.float32)


def _o_ceu():
    """O céu do amanhecer, com o clarão do sol no horizonte e uns fiapos de nuvem no alto."""
    y, x = np.arange(ALTURA, dtype=np.float32)[:, None] / ALTURA, np.arange(LARGURA, dtype=np.float32)[None] / LARGURA
    partes, cores = [parte for parte, _cor in CEU], np.float32([cor for _parte, cor in CEU])
    ceu = np.stack([np.interp(y[:, 0], partes, cores[:, n]) for n in range(3)], 1).astype(np.float32)[:, None].repeat(LARGURA, 1)
    fiapos = np.clip(base.nuvens(71, 210 * E, LARGURA, ALTURA, 3.4) + 0.35 * base.nuvens(72, 60 * E, LARGURA, ALTURA, 4.2) - 0.18, 0, 1)
    ceu += (fiapos * base.curva(0.02, 0.45, y))[..., None] * np.float32((70, 44, 52))
    longe = np.hypot((x - SOL[0]) * LARGURA / ALTURA, y - SOL[1])
    ceu += np.exp(-(longe / 0.11) ** 1.2)[..., None] * np.float32((96, 92, 92))
    ceu += np.exp(-(longe / 0.34) ** 1.3)[..., None] * np.float32((58, 26, 0))
    return np.clip(ceu, 0, 255).astype(np.uint8)


def _aumentada(imagem):
    return cv2.resize(imagem, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)


class Nuvens:
    """O amanhecer de uma cena que se revela em `revela`."""

    def __init__(self, revela):
        self.revela, self.ceu = revela, _o_ceu()
        self.bancos = []
        for n, (alto, tamanho, sobe, distancia, anda, do_horizonte) in enumerate(BANCOS):
            altura = round(ALTA * (1.12 - alto) + R * (sobe + FOLGA * tamanho))
            banco = _banco(altura, round(LARGA * SOBRA), tamanho, sobe, do_horizonte, 100 + 17 * n)
            self.bancos.append((banco, ALTA * alto - R * (sobe * 0.5 + FOLGA * tamanho), distancia, anda * R))
        # A névoa que tampa a tela: a nuvem por dentro.
        self.nevoa = 0.62 * base.nuvens(201, 260 * R, LARGA, ALTA, 1.2) + 0.28 * base.nuvens(202, 95 * R, LARGA, ALTA) \
            + 0.10 * base.nuvens(203, 34 * R, LARGA, ALTA)
        y, x = np.arange(ALTA, dtype=np.float32)[:, None] / ALTA - 0.5, np.arange(LARGA, dtype=np.float32)[None] / LARGA - 0.5
        self.do_meio = np.hypot(x * 0.80, y * 1.05)     # a distância do meio da tela, de 0 a uns 0,7

    def _com_os_bancos(self, quadro, t, andou):
        """O quadro com as nuvens: cada banco no lugar dele, mais perto quanto mais a câmera andou (px de distância)."""
        nuvens = np.zeros((ALTA, LARGA, 4), np.float32)
        for banco, alto, distancia, anda in self.bancos:
            falta = distancia - andou
            if falta <= 0.12 * distancia:
                continue
            perto = distancia / falta
            some = float(base.curva(0.12, 0.42, falta / distancia))
            x = LARGA / 2 - perto * (banco.shape[1] / 2 + anda * (t - self.revela * 0.5))
            y = ALTA * SOL[1] + perto * (alto - ALTA * SOL[1])
            de = min(max(int(y), 0), ALTA)                  # em cima dela, só o céu
            if de >= ALTA:
                continue
            sobre = cv2.warpAffine(banco, np.float32([[perto, 0, x], [0, perto, y - de]]), (LARGA, ALTA - de), flags=cv2.INTER_LINEAR)
            nuvens[de:] = nuvens[de:] * (1 - some * sobre[..., 3:]) + some * sobre
        com = nuvens[..., 3].max(1) > 0
        de = max(0, int(np.argmax(com)) - 1) * METADE if com.any() else ALTURA
        grandes = cv2.resize(nuvens[de // METADE:], (LARGURA, ALTURA - de), interpolation=cv2.INTER_LINEAR) if de < ALTURA else None
        quadro = quadro.astype(np.float32)
        if grandes is not None:
            quadro[de:] = quadro[de:] * (1 - grandes[..., 3:]) + grandes[..., :3]
        return quadro

    def _nevoa_em(self, vezes):
        """A névoa vista mais de perto (vezes), para ela passar pela câmera."""
        muda = np.float32([[vezes, 0, (1 - vezes) * LARGA / 2], [0, vezes, (1 - vezes) * ALTA / 2]])
        return cv2.warpAffine(self.nevoa, muda, (LARGA, ALTA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    def _com_a_nevoa(self, quadro, nevoa, cobre):
        """O quadro com a nuvem por dentro por cima, no tanto que ela cobre (de 0 a 1, na tela menor)."""
        branca = np.float32((250, 244, 244)) + nevoa[..., None] * np.float32((16, 20, 18))
        por_cima = _aumentada(np.dstack([branca * cobre[..., None], cobre]))
        return quadro * (1 - por_cima[..., 3:]) + por_cima[..., :3]

    def no_ceu(self, escrever, t):
        """O amanhecer com a frase, antes de a câmera entrar na nuvem. escrever(quadro): põe a frase no quadro (uint8)."""
        ceu = self.ceu.copy()
        escrever(ceu)
        return self._com_os_bancos(ceu, t, 0.10 * base.suave(t / self.revela))

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo."""
        if t <= self.revela:
            return self.no_ceu(escrever, t)
        p = (t - self.revela) / REVELACAO
        if p < BRANCO[0]:
            # A câmera mergulha: as nuvens crescem, passam por ela, e a névoa toma a tela, primeiro de baixo.
            q = p / BRANCO[0]
            ceu = base.aproximar(self.ceu, 1 + 0.10 * q * q, SOL[0] * LARGURA / E, SOL[1] * ALTURA / E).copy()
            escrever(ceu)
            nevoa = self._nevoa_em(1 + 0.9 * q)
            de_baixo = np.arange(ALTA, dtype=np.float32)[:, None] / ALTA
            cobre = base.curva(0.0, 0.55, 1.95 * q ** 1.5 - 1.05 + 0.75 * de_baixo + 0.35 * nevoa)
            return self._com_a_nevoa(self._com_os_bancos(ceu, t, 0.10 + 2.6 * q ** 1.8), nevoa, cobre)
        q = max(0.0, (p - BRANCO[1]) / (1 - BRANCO[1]))
        nevoa = self._nevoa_em(1.9 + 1.7 * max(0.0, p - BRANCO[0]) + 1.2 * q)
        # A névoa se abre do meio para as beiradas, em fiapos, e a imagem chega clara e assenta.
        aberta = base.curva(-0.16, 0.22, 1.16 * q ** 1.10 - 0.06 - self.do_meio * 0.95 - 0.30 * nevoa)
        limpa = base.mais_claro(imagem.astype(np.float32), 1 + 0.55 * (1 - float(base.curva(0.35, 1.0, q))))
        return self._com_a_nevoa(limpa, nevoa, 1 - aberta)
