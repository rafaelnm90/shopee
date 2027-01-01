"""
O ventilador da cena da frase do começo (desenho_da_cena.VENTILADOR), para o ventilador, o climatizador e o circulador de ar: ele visto de
frente, com as pás na cor do produto e a frase na frente da grade. Ele liga, as pás pegam velocidade até ficarem transparentes, o vento leva
as letras para cima de quem olha, e a câmera passa por dentro da grade até o vídeo.

A frente (a grade, o aro, a tampa do meio e o pé) e o fundo dela são desenhados uma vez, e a cada quadro só mudam de tamanho. As pás são uma
tabela em volta do eixo (o raio e o ângulo): girar é ler a tabela noutro ângulo, e a velocidade é a média dela no arco que a pá anda enquanto
o quadro é exposto. Cada letra da frase voa sozinha, a partir do lugar em que ela estava.
"""
import math

import cv2
import numpy as np

import desenho_dos_estilos as base

LARGURA, ALTURA, E = base.LARGURA, base.ALTURA, base.E
REVELACAO = 1.05                        # s, como em desenho_da_cena
MEIO_DA_FRASE, LARGA_DO_TEXTO = 508, 486                # a frase fica na metade de cima da grade, acima da tampa do meio
EIXO = (360.0, 676.0)                   # o meio dele na tela menor, 720x1280
ARO, GROSSO_DO_ARO = 326.0, 13.0        # o raio do aro e a metade da grossura dele
TAMPA = 60.0                            # o raio da tampa do meio
PAS, ABERTURA, VIRADA = 5, 0.78, 0.62   # quantas pás, quanto de cada uma das partes ela ocupa na ponta e quanto ela vira até lá
DO_EIXO, ATE_A_PONTA = 62.0, 296.0      # onde a pá começa e acaba
FIOS, TORCE = 54, 0.55                  # os fios da grade e o quanto eles entortam até o aro
LIGA = -0.66                            # s, desde a revelação: o clique
DEPRESSA = 62.0                         # rad/s, com ele ligado
ATE_LA = 0.74                           # s até essa velocidade
ALVO = (360.0, 452.0)                   # por onde a câmera passa: entre a tampa e o aro
PERTO = 12.0                            # quanto ele cresce até sair da tela
SEM_COR = (226, 231, 236)
SOL = np.array((-0.46, -0.58, 0.67), np.float32)
FINO = 2.0                              # px do desenho guardado por px da tela menor


def _suave(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def _mistura(a, b, quanto):
    return np.array(a, np.float32) * (1 - quanto) + np.array(b, np.float32) * quanto


def _por_cima(tela, cor, tapa):
    """Uma camada (a cor já vezes o quanto ela tapa) por cima da tela, no lugar."""
    tela *= (1 - tapa)[..., None]
    tela += cor


class Ventilador:
    def __init__(self, revela, cor=None):
        self.revela, self.folha, self.parado = revela, None, {}
        cor = np.clip(np.array(cor or SEM_COR, np.float32), 26, 240)
        clara = float(np.dot(cor, (0.299, 0.587, 0.114))) > 128
        # A grade e o aro: grafite com as pás claras, prata com as escuras, e sempre com um pouco da cor dele.
        self.da_grade = _mistura((74, 78, 86) if clara else (176, 182, 190), cor, 0.22)
        self.da_pa, self.clara = cor, clara
        self.frente, self.atras = self._a_frente(), self._o_fundo_dele()
        self.tabela = self._as_pas()
        y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
        self.x, self.y = x / E, y / E

    # ------------------------------------------------------------------ o que é desenhado uma vez
    @staticmethod
    def _malha():
        """Os pontos do desenho guardado, em px da tela menor a partir do eixo."""
        alta, larga = round(1280 * FINO), round(860 * FINO)
        y, x = np.mgrid[0:alta, 0:larga].astype(np.float32)
        return (x + 0.5) / FINO - 430, (y + 0.5) / FINO - 640

    def _tubo(self, fora, meia, lado_x, lado_y, cor, brilho=0.9):
        """(a cor, o quanto tapa) de um tubo: fora é a distância, com sinal, até o meio dele, e lado, a direção em que ela cresce."""
        tapa = np.clip((meia - np.abs(fora)) * FINO + 0.5, 0, 1)
        o = np.clip(fora / meia, -1, 1)
        fundo = np.sqrt(1 - o * o)
        luz = np.clip(o * (lado_x * SOL[0] + lado_y * SOL[1]) + fundo * SOL[2], 0, 1)
        return np.array(cor, np.float32) * (0.22 + 0.92 * luz)[..., None] + (255 * brilho) * (np.clip(luz - 0.90, 0, 1) / 0.10)[..., None] ** 2, tapa

    def _a_frente(self):
        x, y = self._malha()
        r, giro = np.hypot(x, y), np.arctan2(y, x)
        para_x, para_y = x / np.maximum(r, 1), y / np.maximum(r, 1)
        cor, tapa = np.zeros(x.shape + (3,), np.float32), np.zeros(x.shape, np.float32)

        def por(nova, quanto):
            nonlocal cor, tapa
            cor = cor * (1 - quanto)[..., None] + nova * quanto[..., None]
            tapa = tapa * (1 - quanto) + quanto
        # O pé, atrás do aro.
        pe = np.clip((34 - np.abs(x)) * FINO + 0.5, 0, 1) * (y > ARO - 4)
        o = np.clip(x / 34, -1, 1)
        por(self.da_grade * (0.30 + 0.72 * np.clip(-0.52 * o + 0.80 * np.sqrt(1 - o * o), 0, 1))[..., None] + 60 * np.exp(-((o + 0.42) / 0.10) ** 2)[..., None], pe)
        # Os fios, torcidos, do meio até o aro, e os dois anéis que os seguram.
        do_aro = np.clip((r - TAMPA) / (ARO - TAMPA), 0, 1)
        passo = (giro + TORCE * do_aro ** 1.3) * FIOS / (2 * math.pi)
        fora = ((passo + 0.5) % 1 - 0.5) * 2 * math.pi * np.maximum(r, 1) / FIOS
        dentro = (r > TAMPA - 8) & (r < ARO)
        nova, quanto = self._tubo(fora, 1.5, -para_y, para_x, self.da_grade)
        por(nova, quanto * dentro)
        for raio, meia in ((TAMPA + 92, 2.0), (TAMPA + 186, 2.0)):
            nova, quanto = self._tubo(r - raio, meia, para_x, para_y, self.da_grade)
            por(nova, quanto)
        nova, quanto = self._tubo(r - ARO, GROSSO_DO_ARO, para_x, para_y, self.da_grade, 0.55)
        por(nova, quanto)
        # A tampa do meio: um disco abaulado com um friso na cor das pás.
        for raio, tinta, abaula in ((TAMPA + 7, self.da_grade * 0.72, 0.9), (TAMPA, self.da_pa, 0.5), (TAMPA - 9, self.da_grade, 0.55)):
            o = np.clip(r / raio, 0, 1)
            nx, ny = para_x * o * abaula, para_y * o * abaula
            luz = np.clip(nx * SOL[0] + ny * SOL[1] + np.sqrt(1 - nx * nx - ny * ny) * SOL[2], 0, 1)
            nova = tinta * (0.20 + 0.95 * luz)[..., None] + 150 * np.exp(-((x + raio * 0.36) ** 2 + (y + raio * 0.44) ** 2) / (raio * 0.24) ** 2)[..., None]
            por(nova, np.clip((raio - r) * FINO + 0.5, 0, 1))
        return np.dstack([np.clip(cor, 0, 255) * 1.0, tapa * 255]).astype(np.float32)

    def _o_fundo_dele(self):
        """Atrás das pás: o escuro de dentro dele, a grade de trás e o motor."""
        x, y = self._malha()
        r, giro = np.hypot(x, y), np.arctan2(y, x)
        tapa = np.clip((ARO - r) * FINO + 0.5, 0, 1) * (0.50 + 0.18 * np.clip(r / ARO, 0, 1))
        # A pá escura aparece contra um fundo claro, e a clara, contra um escuro.
        cor = np.zeros(x.shape + (3,), np.float32) + np.array((20, 22, 27) if self.clara else (122, 128, 138), np.float32)
        passo = (giro - TORCE * np.clip(r / ARO, 0, 1)) * 40 / (2 * math.pi)
        fora = np.abs(((passo + 0.5) % 1 - 0.5) * 2 * math.pi * np.maximum(r, 1) / 40)
        fio = np.clip((1.6 - fora) * FINO * 0.6 + 0.5, 0, 1) * (r < ARO) * (r > 90)
        cor = cor * (1 - fio)[..., None] + self.da_grade * 0.40 * fio[..., None]
        tapa = np.maximum(tapa, 0.75 * fio)
        motor = np.clip((104 - r) * FINO * 0.5 + 0.5, 0, 1)
        cor = cor * (1 - motor)[..., None] + self.da_grade * 0.34 * motor[..., None]
        tapa = np.maximum(tapa, 0.94 * motor)
        return np.dstack([cor * tapa[..., None], tapa * 255]).astype(np.float32)

    def _as_pas(self):
        """A tabela das pás: uma linha por px do raio e uma coluna por pedaço do ângulo, com a cor vezes o quanto tapa e, no fim, o quanto tapa."""
        raios, angulos = np.arange(0, 340, 1.0, np.float32), np.linspace(0, 2 * math.pi, 2160, endpoint=False, dtype=np.float32)
        r, giro = np.meshgrid(raios, angulos, indexing="ij")
        parte = np.clip((r - DO_EIXO) / (ATE_A_PONTA - DO_EIXO), 0, 1)
        cada = 2 * math.pi / PAS
        # Onde o ponto está na pá dele: -1 na beirada de trás, 1 na da frente.
        meia = cada / 2 * ABERTURA * (0.44 + 0.56 * np.sin(math.pi / 2 * np.clip(parte * 1.25, 0, 1)) ** 0.8)
        meio = VIRADA * parte ** 1.15
        na_pa = ((giro - meio + cada / 2) % cada - cada / 2) / meia
        # A ponta é redonda.
        ponta = ATE_A_PONTA - 46 * np.clip(np.abs(na_pa), 0, 1) ** 2.6
        dentro = np.clip((1 - np.abs(na_pa)) * meia * np.maximum(r, 1) * 1.2 + 0.5, 0, 1) * np.clip((ponta - r) * 0.9 + 0.5, 0, 1) * (r > DO_EIXO - 14)
        # A pá é torta: a beirada da frente pega a luz, a de trás fica na sombra, e um brilho corre no comprimento dela.
        luz = 0.74 + 0.30 * na_pa - 0.16 * parte
        luz = luz + 0.34 * np.exp(-((na_pa - 0.46) / 0.13) ** 2) * (0.35 + 0.65 * parte) + 0.22 * np.exp(-((np.abs(na_pa) - 0.97) / 0.03) ** 2)
        luz = luz * (0.72 + 0.28 * np.clip((r - DO_EIXO) / 60, 0, 1))
        cor = self.da_pa * np.clip(luz, 0.12, 1.5)[..., None] + (255 - self.da_pa) * (0.42 * np.clip(luz - 0.80, 0, 1))[..., None]
        cor = np.clip(cor, 0, 255)
        return np.dstack([cor * dentro[..., None], dentro * 255]).astype(np.float32)

    # ------------------------------------------------------------------ o que anda
    def _giro(self, t):
        """(o ângulo das pás, quanto elas andam enquanto o quadro é exposto)"""
        desde = t - self.revela - LIGA
        if desde <= 0:
            return 0.35, 0.0
        q = min(desde / ATE_LA, 1.0)
        # A velocidade cresce com o quadrado do tempo até ATE_LA; o ângulo é a conta dela.
        anda = DEPRESSA * ATE_LA * q ** 3 / 3 + DEPRESSA * max(0.0, desde - ATE_LA)
        return 0.35 + anda, DEPRESSA * q * q / 30 * 0.62

    def _no_lugar(self, qual, s, meio, extra=0.0):
        """O desenho guardado (qual: "frente" ou "atras") no tamanho s, com o eixo em `meio` (tela menor); parado, é posto uma vez só."""
        chave = (round(s, 5), round(meio[0], 3), round(meio[1], 3), round(extra, 3))
        if self.parado.get(qual, (None,))[0] == chave:
            return self.parado[qual][1]
        folha, k = getattr(self, qual), s * E / FINO
        m = np.float32([[k, 0, meio[0] * E - 430 * FINO * k], [0, k, meio[1] * E - 640 * FINO * k]])
        posta = cv2.warpAffine(folha, m, (LARGURA, ALTURA), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        if extra > 0.6:
            posta = cv2.GaussianBlur(posta, (0, 0), extra)
        self.parado[qual] = chave, posta
        return posta

    def _girando(self, t, s, meio):
        giro, arco = self._giro(t)
        tabela = self.tabela
        colunas = tabela.shape[1]
        n = int(round(arco / (2 * math.pi) * colunas))
        if n > 2:
            n = min(n, colunas // PAS) | 1
            em_volta = np.concatenate([tabela[:, -n:], tabela, tabela[:, :n]], axis=1)
            tabela = cv2.blur(em_volta, (n, 1))[:, n:-n]
        dx, dy = (self.x - meio[0]) / s, (self.y - meio[1]) / s
        r, angulo = cv2.cartToPolar(dx, dy)
        coluna = ((angulo - giro) % (2 * math.pi)) * (colunas / (2 * math.pi))
        tabela = np.concatenate([tabela, tabela[:, :1]], axis=1)
        return cv2.remap(tabela, coluna.astype(np.float32), r, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)

    # ------------------------------------------------------------------ a frase
    def _a_folha(self, escrever, pronta):
        if self.folha is not None:
            return self.folha
        no_preto, no_branco = np.zeros((ALTURA, LARGURA, 3), np.uint8), np.full((ALTURA, LARGURA, 3), 255, np.uint8)
        escrever(no_preto)
        escrever(no_branco)
        if not (no_branco != 255).any():
            return None
        cor = no_preto.astype(np.float32)
        tapa = np.clip(1 - (no_branco.astype(np.float32) - cor).mean(2) / 255, 0, 1)
        pequena = cv2.resize(tapa, (LARGURA // 8, ALTURA // 8), interpolation=cv2.INTER_AREA) ** 0.5
        bloco = cv2.dilate(pequena, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))
        sossego = np.clip(cv2.resize(cv2.GaussianBlur(bloco, (0, 0), 4.2), (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR) * 1.5, 0, 1)
        folha = cor, tapa, sossego, (self._as_letras(cor, tapa) if pronta else None)
        if pronta:
            self.folha = folha
        return folha

    @staticmethod
    def _as_letras(cor, tapa):
        """A frase em pedaços, um por letra, com a sombra dela: [(a cor, o quanto tapa, o canto, o meio)]."""
        letra = (cor.max(2) > 70).astype(np.uint8)
        # O pingo e o acento ficam com a letra deles.
        junta = cv2.morphologyEx(letra, cv2.MORPH_CLOSE, np.ones((27, 1), np.uint8))
        quantas, rotulo, conta, _meios = cv2.connectedComponentsWithStats(junta, connectivity=8)
        if quantas < 2:
            return []
        _longe, perto = cv2.distanceTransformWithLabels(1 - junta, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        # O rótulo do ponto mais perto, para a sombra em volta ir com a letra dela.
        de_quem = np.zeros(int(perto.max()) + 1, np.int32)
        de_quem[perto[junta > 0]] = rotulo[junta > 0]
        dono, saida = de_quem[perto], []
        for k in range(1, quantas):
            x, y, w, h, _area = conta[k]
            x0, y0, x1, y1 = max(0, x - 34), max(0, y - 34), min(LARGURA, x + w + 34), min(ALTURA, y + h + 34)
            dela = (dono[y0:y1, x0:x1] == k).astype(np.float32)
            dela = cv2.GaussianBlur(dela, (0, 0), 1.2)
            alfa = tapa[y0:y1, x0:x1] * dela
            if alfa.max() > 0.05:
                saida.append((cor[y0:y1, x0:x1] * dela[..., None], alfa, (x0, y0), (x + w / 2, y + h / 2)))
        return saida

    def _a_frase(self, tela, escrever, t):
        depois = t - self.revela
        folha = self._a_folha(escrever, depois >= 0 or t >= self.revela - 0.45)
        if not folha:
            return
        cor, tapa, _sossego, letras = folha
        if not letras or depois < -0.42:
            _por_cima(tela, cor, tapa)
            return
        sorte = np.random.default_rng(17)
        for cor_dela, alfa, (x0, y0), (mx, my) in letras:
            a, b, c, d = sorte.uniform(-1, 1, 4)
            espera = 0.05 + 0.05 * a + 0.00010 * (my - 700)
            voa = max(0.0, depois - espera) / 0.62
            treme = _suave((depois + 0.42) / 0.40)
            dx = treme * 3.2 * math.sin(31 * t + 9 * b)
            dy = -treme * 2.6 * abs(math.sin(27 * t + 7 * c))
            torce = treme * 2.2 * math.sin(36 * t + 8 * d)
            s, some = 1.0, 1.0
            if voa > 0:
                # O vento sai do eixo: a letra vem para perto de quem olha e se afasta dele, rodando.
                s = 1 / max(0.10, 1 - 0.88 * voa ** 1.5)
                dx += (mx - EIXO[0] * E) * (s - 1) * 0.72 + (120 * b + 60) * E * voa ** 1.6
                dy += (my - EIXO[1] * E) * (s - 1) * 0.72 - (90 + 90 * c) * E * voa ** 1.5
                torce += 150 * d * voa ** 1.4
                some = float(1 - _suave((voa - 0.45) / 0.5))
            if some <= 0.01:
                continue
            tam = min(s, 4.0)
            rad = math.radians(torce)
            co, se = math.cos(rad) * tam, math.sin(rad) * tam
            h, w = alfa.shape
            cx, cy = mx - x0, my - y0
            raio = 0.5 * math.hypot(w, h) * tam + 4
            px, py = mx + dx, my + dy
            X0, Y0, X1, Y1 = int(max(0, px - raio)), int(max(0, py - raio)), int(min(LARGURA, px + raio)), int(min(ALTURA, py + raio))
            if X1 - X0 < 2 or Y1 - Y0 < 2:
                continue
            m = np.float32([[co, -se, px - X0 - co * cx + se * cy], [se, co, py - Y0 - se * cx - co * cy]])
            quatro = cv2.warpAffine(np.dstack([cor_dela, alfa * 255]), m, (X1 - X0, Y1 - Y0), flags=cv2.INTER_LINEAR)
            if voa > 0.15:
                quatro = cv2.GaussianBlur(quatro, (0, 0), 0.6 + 7 * voa)
            quatro *= some
            pedaco = tela[Y0:Y1, X0:X1]
            pedaco *= (1 - quatro[..., 3] / 255)[..., None]
            pedaco += quatro[..., :3]

    # ------------------------------------------------------------------ o quadro
    def _o_video_atras(self, imagem, depois):
        """O vídeo atrás dele: fora de foco e escuro, e cada vez mais nítido."""
        limpa = float(_suave((depois - 0.02) / 0.66))
        if limpa >= 0.995:
            return imagem.astype(np.float32)
        pequena = cv2.resize(imagem, (LARGURA // 6, ALTURA // 6), interpolation=cv2.INTER_AREA)
        embaca = cv2.resize(cv2.GaussianBlur(pequena, (0, 0), 7.0 * (1 - limpa) ** 1.3 + 0.01), (LARGURA, ALTURA), interpolation=cv2.INTER_CUBIC).astype(np.float32)
        quanto = _suave(limpa / 0.9)
        return (embaca * (1 - quanto) + imagem.astype(np.float32) * quanto) * (0.42 + 0.58 * limpa)

    def no_tempo(self, imagem, escrever, t):
        """O quadro do segundo t; imagem: o do vídeo; escrever(quadro): põe a frase no quadro (uint8)."""
        depois = t - self.revela
        tela = self._o_video_atras(imagem, depois)
        p = max(0.0, (depois - 0.10) / (REVELACAO - 0.12))
        if p < 1:
            # A câmera entra devagar e passa pela grade: o tamanho cresce como o de quem chega perto. As pás já giram depressa, e o vídeo
            # aparece entre elas antes de a grade sair.
            s = math.exp(math.log(PERTO) * p ** 1.7)
            meio = ALVO[0] + (EIXO[0] - ALVO[0]) * s, ALVO[1] + (EIXO[1] - ALVO[1]) * s
            de_dentro = float(1 - _suave((depois + 0.10) / 0.52))
            some = float(1 - _suave((p - 0.66) / 0.32))
            longe_do_foco = max(0.0, s - 1.3) * 2.2
            if de_dentro > 0:
                atras = self._no_lugar("atras", s * 0.96, meio, longe_do_foco * 0.7)
                _por_cima(tela, atras[..., :3] * de_dentro, atras[..., 3] / 255 * de_dentro)
                pas = self._girando(t, s * 0.98, meio)
                _por_cima(tela, pas[..., :3] * de_dentro, pas[..., 3] / 255 * de_dentro)
            frente = self._no_lugar("frente", s, meio, longe_do_foco)
            _por_cima(tela, frente[..., :3] * some, frente[..., 3] / 255 * some)
        folha = self._a_folha(escrever, depois >= -0.45)
        if folha:
            tela *= (1 - 0.50 * folha[2] * float(1 - _suave((depois - 0.02) / 0.30)))[..., None]
        self._a_frase(tela, escrever, t)
        return tela
