"""
O vidro embaçado da cena da frase do começo (desenho_da_cena.VAPOR): o box do banheiro cheio de vapor, com as gotas paradas e as que
escorrem, a frase nele e o vídeo só como uma mancha atrás. Quando ela acaba, a mão passa três vezes, de um lado ao outro, e limpa o vidro
no vídeo; o resto do vapor some sozinho.

Só no que é do banheiro, do banho e do vidro (cena_da_frase.de_banheiro). Nasceu num vídeo que o Claude editou em 25/12/2026 e veio para o
robô com o pedido do Rafael de 27/12: DECISOES.md, Trabalho com o Claude.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.25                        # s, como em desenho_da_cena
LIMPA = 0.95                            # s em que a mão faz as três passadas (o som tem uma a cada PASSADA)
PASSADA = 0.35
TOM = (70, 88, 99)                      # o vapor
CENA, FORCA = 0.34, 0.74                # quanto da mancha do vídeo e quanto do vapor
# O caminho da mão, em px do vídeo: três idas largas.
IDAS = ((-260, 520), (1290, 330), (1340, 930), (-250, 1090), (-250, 1560), (1330, 1650))
GROSSA = 184                            # a largura da mão, num quarto do tamanho
GOTAS_MIUDAS, GOTAS, ESCORREM = 2600, 46, 11


def _nuvens(semente, tamanho):
    """Manchas largas e macias (-1 a 1), na tela inteira."""
    sorte = np.random.default_rng(semente).standard_normal((ALTURA // tamanho + 3, LARGURA // tamanho + 3)).astype(np.float32)
    manchas = cv2.resize(sorte, (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC)
    return manchas / (np.abs(manchas).max() + 1e-6)


def _as_gotas():
    """(o desvio em x, em y, o brilho, onde há gota) das gotas paradas no vidro: a luz de dentro de cada uma vem do outro lado."""
    r = np.random.default_rng(11)
    dx, dy, brilho, cobre = (np.zeros((ALTURA, LARGURA), np.float32) for _ in range(4))

    def gota(cx, cy, rx, ry, forca):
        x0, x1 = max(0, int(cx - rx - 2)), min(LARGURA, int(cx + rx + 3))
        y0, y1 = max(0, int(cy - ry - 2)), min(ALTURA, int(cy + ry + 3))
        if x1 <= x0 or y1 <= y0:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        u, v = (xx - cx) / rx, (yy - cy) / ry
        d = u * u + v * v
        a = np.clip((1 - d) * min(rx, ry) * 0.5, 0, 1) * forca
        dentro = a > cobre[y0:y1, x0:x1]
        alto = np.sqrt(np.clip(1 - d, 0, 1))
        luz = np.exp(-(((u + 0.38) / 0.24) ** 2 + ((v + 0.42) / 0.22) ** 2)) * 0.95
        luz += np.exp(-((d - 0.80) / 0.16) ** 2) * np.clip(v, 0, 1) * 0.42 - np.exp(-((d - 0.86) / 0.13) ** 2) * np.clip(-v, 0, 1) * 0.46
        for alvo, valor in ((dx, -u * rx * 2.4 * alto), (dy, -v * ry * 2.4 * alto), (brilho, luz), (cobre, a)):
            alvo[y0:y1, x0:x1] = np.where(dentro, valor, alvo[y0:y1, x0:x1])
    for _ in range(GOTAS_MIUDAS):
        raio = 1.3 + r.exponential(1.5)
        gota(r.uniform(0, LARGURA), r.uniform(0, ALTURA), raio, raio * r.uniform(1.0, 1.25), 0.75)
    for _ in range(GOTAS):
        raio = r.uniform(6, 15)
        gota(r.uniform(0, LARGURA), r.uniform(0, ALTURA), raio, raio * r.uniform(1.05, 1.35), 1.0)
    return dx, dy, brilho, cobre


class Vapor:
    """A abertura inteira."""

    def __init__(self, revela):
        self.revela = revela
        self.yy, self.xx = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
        dx, dy, brilho, gota = _as_gotas()
        # As gotas cobrem uma parte pequena do vidro: a conta delas é só nos pontos em que há gota.
        self.na_gota = np.nonzero(gota > 0)
        y, x = self.na_gota
        de_onde = np.clip(np.round(y + dy[y, x]), 0, ALTURA - 1), np.clip(np.round(x + dx[y, x]), 0, LARGURA - 1)
        self.da_gota = tuple(lado.astype(np.int64) for lado in de_onde)
        self.brilho, self.forca = brilho[y, x][:, None] * 150, gota[y, x][:, None] * 0.85
        self.nuvem = 0.6 * _nuvens(21, 330) + 0.4 * _nuvens(22, 120)
        # Os riscos finos que a mão deixa.
        riscos = np.random.default_rng(4).standard_normal((ALTURA, LARGURA)).astype(np.float32)
        riscos = cv2.GaussianBlur(riscos, (0, 0), sigmaX=52, sigmaY=2.2)
        self.riscos = riscos / np.abs(riscos).max()
        self.claro = (1.0 + 0.10 * self.nuvem - 0.20 * np.clip((self.yy - ALTURA * 0.30) / ALTURA, 0, 1)
                      - 0.10 * np.abs(self.xx / LARGURA - 0.5))[..., None]
        r = np.random.default_rng(12)
        # As que escorrem: (x, de onde sai, onde para, a largura, quando sai, a pressa).
        self.escorrem = [(r.uniform(40, LARGURA - 40), r.uniform(-300, 900), r.uniform(700, 1900), r.uniform(9, 17), r.uniform(-3.0, 0.9),
                          r.uniform(260, 640)) for _ in range(ESCORREM)]

    def _as_trilhas(self, t):
        """(o quanto o vidro está limpo nas trilhas das gotas, a ponta de cada uma)"""
        limpo, pontas = np.zeros((ALTURA // 2, LARGURA // 2), np.float32), []
        for x, de, ate, larga, sai, pressa in self.escorrem:
            y = min(de + max(0.0, t - sai) * pressa * (0.62 + 0.38 * math.sin(t * 2.3 + x)), ate)
            if y > de + 8:
                pontos = [(int((x + 5 * math.sin(k / 61 + x)) / 2), int(k / 2)) for k in np.arange(max(de, 0), y, 12)]
                if len(pontos) > 1:
                    cv2.polylines(limpo, [np.int32(pontos)], False, 1.0, max(2, int(larga / 2)), cv2.LINE_AA)
                    pontas.append((x + 5 * math.sin(y / 61 + x), y, larga))
        return cv2.resize(cv2.GaussianBlur(limpo, (0, 0), 1.1), (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR), pontas

    def _a_mao(self, p):
        """O vidro que a mão já limpou (0 a 1), com a parte p do caminho feita: cada ida é um arco leve, como o do braço."""
        idas = [np.float32(ponto) for ponto in IDAS]
        trechos = [float(np.linalg.norm(b - a)) for a, b in zip(idas, idas[1:])]
        falta, feito = p * sum(trechos), [idas[0]]
        for a, b, comprido in zip(idas, idas[1:], trechos):
            if falta <= 0:
                break
            feito.append(a + (b - a) * min(1.0, falta / comprido))
            falta -= comprido
        limpo = np.zeros((ALTURA // 4, LARGURA // 4), np.float32)
        for a, b in zip(feito, feito[1:]):
            meio = (a + b) / 2 + np.float32([0, -70 if a[0] < b[0] else 60])
            arco = [(1 - u) ** 2 * a + 2 * (1 - u) * u * meio + u * u * b for u in np.linspace(0, 1, 18)]
            cv2.polylines(limpo, [np.int32(np.float32(arco) / 4)], False, 1.0, GROSSA, cv2.LINE_AA)
        return cv2.resize(cv2.GaussianBlur(limpo, (0, 0), 5), (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC)

    def _o_vidro(self, imagem, escrever, t):
        """O vidro inteiro embaçado, com as gotas, as trilhas e a frase."""
        menor = cv2.resize(imagem, (LARGURA // 8, ALTURA // 8), interpolation=cv2.INTER_AREA)
        atras = cv2.resize(cv2.GaussianBlur(menor, (0, 0), 5.2), (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC).astype(np.float32)
        tom = np.array(TOM, np.float32)
        vidro = (atras * CENA + tom * FORCA) * self.claro
        trilha, pontas = self._as_trilhas(t)
        # Na trilha e dentro das gotas, o vidro deixa ver um pouco do vídeo.
        onde = np.nonzero(trilha > 0.004)
        if len(onde[0]):
            nitida = cv2.GaussianBlur(imagem, (0, 0), 3)[onde].astype(np.float32) * 0.62
            vidro[onde] += (nitida - vidro[onde]) * (trilha[onde] * 0.62)[:, None]
        dentro = vidro[self.na_gota]
        vidro[self.na_gota] += (imagem[self.da_gota].astype(np.float32) * 0.20 - dentro * 0.20 + self.brilho) * self.forca
        vidro = np.clip(vidro, 0, 255).astype(np.uint8)
        for x, y, larga in pontas:
            cv2.ellipse(vidro, (int(x), int(y)), (int(larga * 0.72), int(larga * 0.95)), 0, 0, 360, tuple(int(v) for v in tom * 0.72), -1,
                        cv2.LINE_AA)
            cv2.ellipse(vidro, (int(x), int(y + larga * 0.5)), (int(larga * 0.42), int(larga * 0.24)), 0, 0, 360,
                        tuple(int(min(255, v * 1.9)) for v in tom), -1, cv2.LINE_AA)
            cv2.circle(vidro, (int(x - larga * 0.24), int(y - larga * 0.35)), max(1, int(larga * 0.17)), (238, 244, 248), -1, cv2.LINE_AA)
        escrever(vidro)
        return vidro

    def no_tempo(self, imagem, escrever, t):
        """O quadro de t: imagem é o 1º quadro do vídeo, e escrever põe a frase num quadro."""
        q = t - self.revela
        vidro = self._o_vidro(imagem, escrever, t).astype(np.float32)
        if q <= 0:
            return vidro
        limpo = self._a_mao(0.02 + 0.98 * min(1.0, q / LIMPA))
        limpo = np.clip((limpo + 0.10 * self.riscos + 0.05 * self.nuvem - 0.42) / 0.20, 0, 1)
        some = base.suave((q - LIMPA * 0.72) / (REVELACAO - LIMPA * 0.72 - 0.02))       # o que a mão não pegou
        embacado = ((1 - limpo) * (1 - some))[..., None]
        beira = 4 * limpo * (1 - limpo) * (1 - some)
        tela = imagem.astype(np.float32) * (1 - embacado) + vidro * embacado
        return tela + (beira * (26 + 34 * np.clip(self.riscos * 3, -1, 1)))[..., None]
