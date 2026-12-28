"""
O desenho dos estilos da edição do servidor (Zoeira e Dinâmico), quadro a quadro, pelo plano do estilos_da_edicao.

Roda sempre num processo à parte, com prioridade baixa (estilos_da_edicao.desenhar): o OpenCV e os quadros ficam fora
da memória dos robôs, um erro aqui não derruba nenhum deles, e o vídeo é desenhado em PARTES pedaços ao mesmo tempo,
juntados sem refazer. Cada pedaço lê só os quadros dele, um por vez, e a memória não cresce com o vídeo. O vídeo sai
em 1080x1920, sem som: o som é do estilos_da_edicao (juntar_o_som).

O plano é um JSON só com números, palavras e nomes de peças (as letras, os emojis e as cores): o que entra, onde e
quando. Aqui não se decide nada sobre o vídeo. As medidas dele e as daqui são as da tela de 720x1280 e viram px do vídeo
na hora de desenhar (E, a escala da edição: videos.ESCALA).

    python3 desenho_dos_estilos.py PLANO.json DESTINO.mp4            o vídeo inteiro
    python3 desenho_dos_estilos.py PLANO.json PASTA T1 [T2 ...]      só os quadros desses segundos, em PNG
"""
import json
import math
import multiprocessing
import os
import subprocess
import sys
import tempfile
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import videos

LARGURA, ALTURA = videos.TELA_DO_ARQUIVO
E = videos.ESCALA
MEIO = (LARGURA / E / 2, ALTURA / E / 2)        # o da tela de 720x1280
QUADROS = videos.QUADROS_POR_SEGUNDO
PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "midia", "estilos")
# Três pedaços ao mesmo tempo: o servidor tem 4 núcleos, e um fica para os robôs.
PARTES = 3
MINIMO_POR_PARTE = 15               # quadros: o bem curto vai em menos pedaços
# Qualidade alta: por cima deste vídeo ainda passa a edição do robô (a capa, a seta e a miniatura).
GRAVACAO = [*videos.GRAVACAO_NO_MEIO, "-pix_fmt", "yuv420p", *videos.ETIQUETA_DAS_CORES]
# A luz de cinema do Dinâmico, bem de leve: um pouco mais de contraste, as sombras um pouco frias e as altas um pouco
# quentes. Vai na leitura do vídeo, pelo ffmpeg, porque no quadro inteiro em Python custaria mais que o resto.
LUZ_DE_CINEMA = "eq=contrast=1.06,colorbalance=rs=-0.02:bs=0.03:rh=0.03:bh=-0.03"


# --- As curvas do tempo ---

def suave(p):
    p = min(max(p, 0.0), 1.0)
    return p * p * (3 - 2 * p)


def curva(de, ate, valor):
    """De 0, em `de`, a 1, em `ate`, como a suave, num número ou num quadro inteiro (numpy)."""
    p = np.clip((valor - de) / (ate - de), 0, 1)
    return p * p * (3 - 2 * p)


def mais_claro(quadro, ganho):
    """O quadro (float, de 0 a 255) com mais luz, sem estourar: o escuro ganha a luz inteira, e o branco guarda o desenho dele."""
    return 255 - 255 * cv2.pow(np.clip(1 - quadro / 255, 0, 1).astype(np.float32), ganho)


def nuvens(semente, tamanho, largura, altura, estica=1.0):
    """Manchas lisas de -1 a 1, com `tamanho` px cada uma; estica: para o lado."""
    passo = max(1, int(tamanho / 6))
    pontos = np.random.default_rng(semente).standard_normal((altura // passo + 24, largura // passo + 24)).astype(np.float32)
    borrao = max(0.7, tamanho / passo / 2.6)
    pontos = cv2.GaussianBlur(pontos, (0, 0), sigmaX=borrao * estica, sigmaY=borrao)[8:-8, 8:-8]
    pontos = cv2.resize(pontos, (largura, altura), interpolation=cv2.INTER_CUBIC)
    return pontos / max(1e-6, float(np.abs(pontos).max()))


def pulo(p, c=2.2):
    """A entrada que passa um pouco do tamanho e volta."""
    p = min(max(p, 0.0), 1.0)
    return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2


def saida(t, fim, duracao=0.12):
    """1 até perto do fim e depois cai até 0: nada some de repente."""
    return 1.0 if t < fim - duracao else max(0.0, (fim - t) / duracao)


# --- A câmera ---

def aproximar(imagem, vezes, x=None, y=None, dx=0.0, dy=0.0):
    """O quadro aproximado vezes em volta de (x, y), com o deslocamento; o que falta na borda é o espelho dela."""
    x, y, dx, dy = (E * medida for medida in (MEIO[0] if x is None else x, MEIO[1] if y is None else y, dx, dy))
    if abs(vezes - 1) < 1e-4 and not dx and not dy:
        return imagem
    matriz = np.float32([[vezes, 0, (1 - vezes) * x + dx], [0, vezes, (1 - vezes) * y + dy]])
    # No tamanho do vídeo, a ampliação cúbica leva 5 vezes o tempo da linear e, com a nitidez por cima, não muda o que se vê.
    return cv2.warpAffine(imagem, matriz, (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def com_nitidez(imagem, quanto=0.3):
    """Um realce leve, que devolve ao quadro aproximado o que a ampliação tira."""
    return cv2.addWeighted(imagem, 1 + quanto, cv2.GaussianBlur(imagem, (7, 7), 1.2 * E), -quanto, 0)


TREMOR = ((8, -6), (-7, 5), (4, -3), (-2, 1), (0, 0))
SEGUNDOS_DO_TREMOR = 0.14


def tremor(imagem, t, inicio, forca=1.0):
    """A tremida de 0,14 s na palavra mais forte."""
    if not inicio <= t < inicio + SEGUNDOS_DO_TREMOR:
        return imagem
    dx, dy = TREMOR[min(int(round((t - inicio) * QUADROS)), len(TREMOR) - 1)]
    return aproximar(imagem, 1.02, dx=dx * forca, dy=dy * forca)


def clarao(imagem, quanto):
    if quanto <= 0.01:
        return imagem
    return cv2.addWeighted(imagem, 1 - quanto, np.full_like(imagem, 255), quanto, 0)


def impacto(imagem, t, inicio):
    """A tremida com o clarão que se apaga: a palavra mais forte do Dinâmico."""
    if not inicio <= t < inicio + SEGUNDOS_DO_TREMOR:
        return imagem
    return clarao(tremor(imagem, t, inicio, 1.2), 0.6 - 0.18 * int(round((t - inicio) * QUADROS)))


@lru_cache(None)
def _grades():
    y, x = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) / E
    return x, y, x * 0.6 + y * 0.8


def faixa_de_luz(imagem, p, largura=80.0, forca=0.2):
    """A faixa de luz que atravessa o quadro na diagonal (p, de 0 a 1)."""
    diagonal = _grades()[2]
    mascara = np.exp(-((diagonal - (-200 + p * 1870)) / largura) ** 2) * forca
    quadro = imagem.astype(np.float32)
    quadro += (255 - quadro) * mascara[..., None]
    return quadro.astype(np.uint8)


def luz_quente(imagem, p):
    """A luz alaranjada que passa da direita para a esquerda numa troca suave."""
    x, y, _diagonal = _grades()
    largura, altura = 2 * MEIO[0], 2 * MEIO[1]
    longe = np.sqrt(((x - largura * (1.15 - p)) / (largura * 0.95)) ** 2 + ((y - altura * 0.38) / (altura * 0.65)) ** 2)
    mascara = np.clip(1 - longe, 0, 1) ** 1.4 * (0.85 * math.sin(math.pi * p))
    return np.clip(imagem.astype(np.float32) + np.array((255, 130, 45), np.float32) * mascara[..., None],
                   0, 255).astype(np.uint8)


def chicote(de, para, p, para_cima=False):
    """O chicote: a cena nova empurra a de antes, com o borrão na direção do movimento."""
    eixo, tamanho = (0, ALTURA) if para_cima else (1, LARGURA)
    faixa = np.concatenate([de, para], axis=eixo)
    andou = int(round(suave(p) * tamanho))
    vista = faixa[andou:andou + ALTURA] if para_cima else faixa[:, andou:andou + LARGURA]
    borrao = int(1 + (170 if para_cima else 120) * E * math.sin(math.pi * p))
    return cv2.blur(vista, (1, borrao) if para_cima else (borrao, 1)) if borrao > 1 else vista


def _zoom_borrado(imagem, vezes, forca, x, y):
    soma = np.zeros((ALTURA, LARGURA, 3), np.float32)
    for k in range(5):
        soma += aproximar(imagem, vezes * (1 + forca * k / 4), x, y)
    return (soma / 5).astype(np.uint8)


def zoom_que_atravessa(de, para, p, x, y):
    """O zoom que entra na cena de antes e sai na nova, com um clarão curto no meio."""
    if p < 0.5:
        q = p / 0.5
        quadro = _zoom_borrado(de, 1 + 0.9 * q * q, 0.10 * q, x, y)
    else:
        q = (p - 0.5) / 0.5
        quadro = _zoom_borrado(para, 1 + 0.5 * (1 - q) ** 2, 0.08 * (1 - q), x, y)
    return clarao(quadro, 0.5 * math.exp(-((p - 0.5) / 0.16) ** 2))


def passagem(tipo, de, para, p, x, y):
    if tipo == "chicote":
        return chicote(de, para, p)
    if tipo == "chicote_cima":
        return chicote(de, para, p, para_cima=True)
    if tipo == "zoom":
        return zoom_que_atravessa(de, para, p, x, y)
    if tipo == "luz":
        return luz_quente(cv2.addWeighted(de, 1 - suave(p), para, suave(p), 0), p)
    raise ValueError(f"passagem desconhecida: {tipo}")


# --- As letras e os emojis ---

def colar(fundo, imagem, x, y, escala=1.0, alfa=1.0, borrao=0.0):
    """Põe a imagem RGBA no quadro, com o canto de cima à esquerda em (x, y), já na escala (em px do vídeo)."""
    if abs(escala - 1) > 1e-3:
        imagem = cv2.resize(imagem, None, fx=escala, fy=escala, interpolation=cv2.INTER_LINEAR)
    if borrao > 0.6:
        imagem = cv2.GaussianBlur(imagem, (0, 0), borrao)
    altura, largura = imagem.shape[:2]
    x, y = int(round(x)), int(round(y))
    x1, y1, x2, y2 = max(0, x), max(0, y), min(LARGURA, x + largura), min(ALTURA, y + altura)
    if x1 >= x2 or y1 >= y2 or alfa <= 0.003:
        return
    pedaco = imagem[y1 - y:y2 - y, x1 - x:x2 - x].astype(np.float32)
    opaco = pedaco[..., 3:4] / 255 * alfa
    alvo = fundo[y1:y2, x1:x2].astype(np.float32)
    fundo[y1:y2, x1:x2] = (alvo * (1 - opaco) + pedaco[..., :3] * opaco).astype(np.uint8)


@lru_cache(None)
def fonte(arquivo, tamanho, variacao=""):
    letra = ImageFont.truetype(os.path.join(PASTA, "letras", arquivo), int(tamanho))
    if variacao:
        letra.set_variation_by_name(variacao)
    return letra


@lru_cache(None)
def palavra(texto, tamanho, arquivo, variacao, de_cima, de_baixo, contorno, grossura):
    """
    (imagem RGBA, largura da palavra, altura da letra, folga em volta): a palavra no degradê de de_cima a de_baixo (RGB;
    iguais, uma cor só), com o contorno escuro e a sombra macia embaixo dele. Tudo em px do vídeo.
    """
    letra = fonte(arquivo, tamanho, variacao)
    sobe, desce = letra.getmetrics()
    largura = int(math.ceil(letra.getlength(texto)))
    # Nas letras de quadrinho, o acento da maiúscula sobe acima do alto da fonte, e saía cortado (23/12/2026).
    _x1, alto, _x2, pe = letra.getbbox(texto)
    folga = videos.px(26) + int(math.ceil(max(0, -alto, pe - (sobe + desce))))
    w, h = largura + 2 * folga, sobe + desce + 2 * folga
    corpo = Image.new("L", (w, h), 0)
    ImageDraw.Draw(corpo).text((folga, folga), texto, font=letra, fill=255)
    borda = Image.new("L", (w, h), 0)
    ImageDraw.Draw(borda).text((folga, folga), texto, font=letra, fill=255, stroke_width=grossura, stroke_fill=255)
    sombra = borda.filter(ImageFilter.GaussianBlur(6 * E))
    dentro, com_borda = (np.asarray(m, np.float32)[..., None] / 255 for m in (corpo, borda))
    embaixo = np.roll(np.asarray(sombra, np.float32), videos.px(5), axis=0)[..., None] / 255 * 0.55
    degrade = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    cor = np.array(de_cima, np.float32) * (1 - degrade) + np.array(de_baixo, np.float32) * degrade
    rgb = np.array(contorno, np.float32) * (1 - dentro) + cor * dentro
    opaco = com_borda + embaixo * (1 - com_borda)
    rgb = rgb * com_borda / np.maximum(opaco, 1e-4)     # a sombra é preta: só a parte com borda tem cor
    imagem = np.dstack([np.clip(np.broadcast_to(rgb, (h, w, 3)), 0, 255), opaco * 255]).astype(np.uint8)
    return imagem, largura, sobe + desce, folga


@lru_cache(None)
def emoji(nome, tamanho):
    imagem = Image.open(os.path.join(PASTA, "emojis", f"{nome}.png")).convert("RGBA")
    return np.asarray(imagem.resize((int(tamanho), int(tamanho)), Image.LANCZOS))


# --- O quadro ---

# --- A caixinha no lugar do título do criador (caixinha_do_titulo) ---

FOLGA_DO_TITULO, REDUZ_O_FUNDO = 20, 8          # px de 720x1280 em volta do título; e quantas vezes menor a conta do fundo é feita
RAIO_DO_VIDRO, ESCURO_DO_VIDRO, COR_DO_VIDRO, ARO_DO_VIDRO = 22, 0.62, (14, 13, 18), 0.26


def sem_o_titulo(imagem, titulo):
    """
    O quadro sem o título que o criador escreveu nele (x1, y1, x2, y2, px de 720x1280): o lugar se enche com as cores de em volta, sem
    detalhe, porque o vidro vai por cima. Antes da câmera, que afasta o título do lugar dele.
    """
    folga = videos.px(FOLGA_DO_TITULO)
    x1, y1, x2, y2 = (videos.px(v) for v in titulo)
    xa, ya, xb, yb = max(0, x1 - 2 * folga), max(0, y1 - 2 * folga), min(LARGURA, x2 + 2 * folga), min(ALTURA, y2 + 2 * folga)
    trecho = imagem[ya:yb, xa:xb]
    altura, largura = trecho.shape[:2]
    pequeno = cv2.resize(trecho, (max(2, largura // REDUZ_O_FUNDO), max(2, altura // REDUZ_O_FUNDO)), interpolation=cv2.INTER_AREA)
    dentro = np.zeros((altura, largura), np.uint8)
    dentro[max(0, y1 - folga // 2 - ya):y2 + folga // 2 - ya, max(0, x1 - folga // 2 - xa):x2 + folga // 2 - xa] = 255
    menor = cv2.resize(dentro, pequeno.shape[1::-1], interpolation=cv2.INTER_AREA)
    cheio = cv2.GaussianBlur(cv2.inpaint(pequeno, (menor > 20).astype(np.uint8), 3, cv2.INPAINT_TELEA), (0, 0), 1.6)
    cheio = cv2.resize(cheio, (largura, altura), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    alfa = cv2.GaussianBlur(dentro, (0, 0), folga / 4).astype(np.float32)[..., None] / 255
    saida = imagem.copy()
    saida[ya:yb, xa:xb] = (trecho * (1 - alfa) + cheio * alfa).astype(np.uint8)
    return saida


def _vidro(caixa):
    """(x, y, a máscara do vidro, o aro, a sombra em volta) da caixinha, em px do vídeo, com as bordas lisas."""
    x, y, largura, altura = (videos.px(v) for v in caixa)
    lisa, raio, folga = 4, videos.px(RAIO_DO_VIDRO), videos.px(18)

    def caixa_redonda(margem=0):
        grande = np.zeros((altura * lisa, largura * lisa), np.uint8)
        a, b, c, d = margem, largura * lisa - 1 - margem, margem, altura * lisa - 1 - margem
        r = max(1, raio * lisa - margem)
        cv2.rectangle(grande, (a + r, c), (b - r, d), 255, -1)
        cv2.rectangle(grande, (a, c + r), (b, d - r), 255, -1)
        for centro in ((a + r, c + r), (b - r, c + r), (a + r, d - r), (b - r, d - r)):
            cv2.circle(grande, centro, r, 255, -1)
        return cv2.resize(grande, (largura, altura), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    mascara = caixa_redonda()
    aro = np.clip(mascara - caixa_redonda(round(2.2 * lisa)), 0, 1)
    sombra = np.zeros((altura + 2 * folga, largura + 2 * folga), np.float32)
    sombra[folga:-folga, folga:-folga] = mascara
    sombra = cv2.GaussianBlur(sombra, (0, 0), folga / 2.4) * 0.42
    sombra[folga:-folga, folga:-folga] *= 1 - mascara
    return x, y, mascara[..., None], aro[..., None], sombra[..., None], folga


def por_o_vidro(quadro, da_caixinha):
    """O vidro escuro (_vidro) no quadro: a imagem embaçada atrás dele, o aro claro e a sombra em volta."""
    x, y, mascara, aro, sombra, folga = da_caixinha
    altura, largura = mascara.shape[:2]
    em_volta = quadro[y - folga:y + altura + folga, x - folga:x + largura + folga]
    em_volta[:] = (em_volta * (1 - sombra)).astype(np.uint8)
    atras = quadro[y:y + altura, x:x + largura]
    pequeno = cv2.resize(atras, (largura // REDUZ_O_FUNDO, altura // REDUZ_O_FUNDO), interpolation=cv2.INTER_AREA)
    vidro = cv2.resize(cv2.GaussianBlur(pequeno, (0, 0), 3.2), (largura, altura), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    vidro = vidro * (1 - ESCURO_DO_VIDRO) + np.array(COR_DO_VIDRO, np.float32) * ESCURO_DO_VIDRO
    vidro = vidro * (1 - aro * ARO_DO_VIDRO) + 255 * aro * ARO_DO_VIDRO
    atras[:] = np.clip(atras * (1 - mascara) + vidro * mascara, 0, 255).astype(np.uint8)


class Desenho:
    """O plano pronto para desenhar: cada palavra já no lugar dela, para o quadro só colar."""

    def __init__(self, plano):
        self.plano = plano
        self.duracao = plano["duracao"]
        self.entrada = plano.get("entrada", "pulo")
        self.palavras = [self._no_lugar(texto) for texto in plano.get("textos", [])]
        self.vidro = _vidro(tuple(plano["caixinha"])) if plano.get("caixinha") else None

    def _no_lugar(self, texto):
        letra = self.plano["letra"]
        prontas = []
        for linha in texto["linhas"]:
            tamanho = videos.px(linha["tam"])
            espaco = fonte(letra["arquivo"], tamanho, letra.get("variacao", "")).getlength(" ") * letra.get("espaco", 1.0)
            grossura = max(videos.px(3), round(tamanho * letra.get("contorno_por_tamanho", 0.085)))
            imagens = []
            for item in linha["palavras"]:
                cores = letra["forte"] if item.get("forte") else letra["branca"]
                imagens.append(palavra(item["texto"], tamanho, letra["arquivo"], letra.get("variacao", ""),
                                       tuple(cores[0]), tuple(cores[1]), tuple(letra["contorno"]), grossura))
            x = linha.get("x", MEIO[0]) * E - (sum(i[1] for i in imagens) + espaco * (len(imagens) - 1)) / 2
            for item, (imagem, largura, altura, folga) in zip(linha["palavras"], imagens):
                prontas.append((item["t"], imagem, x - folga + imagem.shape[1] / 2, linha["y"] * E))
                x += largura + espaco
        return {"inicio": min(p[0] for p in prontas), "fim": texto["fim"], "palavras": prontas}

    def _camera_da_zoeira(self, quadro, t):
        camera = self.plano.get("camera") or {}
        vezes = 1.0 + (camera.get("ate", 1.0) - 1.0) * suave(t / max(self.duracao, 0.1))
        x, y = camera.get("x", MEIO[0]), camera.get("y", MEIO[1])
        for chegada in self.plano.get("aproximacoes", []):
            if chegada["t"] <= t < chegada["fim"]:
                p = suave((t - chegada["t"]) / 0.10) * suave((chegada["fim"] - t) / 0.16)
                x, y = x + (chegada["x"] - x) * p, y + (chegada["y"] - y) * p
                vezes *= 1 + (chegada["vezes"] - 1) * p
        for degrau in self.plano.get("degraus", []):
            # Um degrau de zoom em cada nota do "tan tan taaan", e a volta rápida.
            t0, notas, passo = degrau["t"], degrau["notas"], degrau["passo"]
            fim = t0 + notas[-1] + degrau["fica"]
            if t0 <= t < fim + 0.12:
                subiu = sum(passo * suave((t - t0 - nota) / 0.06) for nota in notas if t >= t0 + nota)
                x, y = degrau["x"], degrau["y"]
                vezes *= 1 + subiu * (1 - suave((t - fim) / 0.12) if t >= fim else 1)
        quadro = aproximar(quadro, vezes, x, y)
        for inicio in self.plano.get("tremores", []):
            quadro = tremor(quadro, t, inicio)
        return quadro

    def _na_cena(self, quadro, t, cena):
        vezes = cena["de"] + (cena["ate"] - cena["de"]) * suave((t - cena["t"]) / max(cena["fim"] - cena["t"], 0.1))
        return aproximar(quadro, vezes, cena["x"], cena["y"])

    def _camera_do_dinamico(self, quadro, t):
        cenas = self.plano["cenas"]
        for troca in self.plano.get("passagens", []):
            if troca["t"] <= t < troca["fim"]:
                p = (t - troca["t"]) / (troca["fim"] - troca["t"])
                para = cenas[troca["para"]]
                return passagem(troca["tipo"], self._na_cena(quadro, t, cenas[troca["para"] - 1]),
                                self._na_cena(quadro, t, para), p, para["x"], para["y"])
        cena = next((c for c in reversed(cenas) if c["t"] <= t), cenas[0])
        quadro = self._na_cena(quadro, t, cena)
        for inicio, fim in self.plano.get("faixas_de_luz", []):
            if inicio <= t < fim:
                quadro = faixa_de_luz(quadro, (t - inicio) / (fim - inicio))
        for inicio in self.plano.get("impactos", []):
            quadro = impacto(quadro, t, inicio)
        return quadro

    def _textos(self, quadro, t):
        for texto in self.palavras:
            if not texto["inicio"] <= t < texto["fim"]:
                continue
            some = saida(t, texto["fim"])
            for inicio, imagem, x, y in texto["palavras"]:
                if t < inicio:
                    continue
                if self.entrada == "foco":          # a palavra chega maior e desfocada, e assenta
                    p = min(1.0, (t - inicio) / 0.20)
                    fica = 1 - (1 - p) ** 3
                    escala, alfa, borrao = 1.30 - 0.30 * fica, min(1.0, p * 1.6), 5 * E * (1 - fica)
                else:                               # o pulinho do meme
                    p = (t - inicio) / 0.18
                    escala, alfa, borrao = 0.55 + 0.45 * pulo(p), min(1.0, p * 2.0 + 0.2), 0.0
                altura, largura = imagem.shape[:2]
                colar(quadro, imagem, x - largura * escala / 2, y - altura * escala / 2, escala, alfa * some, borrao)

    def _emojis(self, quadro, t):
        for item in self.plano.get("emojis", []):
            if not item["t"] <= t < item["fim"]:
                continue
            p, tamanho = (t - item["t"]) / 0.22, videos.px(item["tam"])
            escala = 0.3 + 0.7 * pulo(p)
            giro = cv2.getRotationMatrix2D((tamanho / 2, tamanho / 2), 7.0 * math.sin((t - item["t"]) * 9), 1.0)
            girado = cv2.warpAffine(emoji(item["nome"], tamanho), giro, (tamanho, tamanho), flags=cv2.INTER_LINEAR,
                                    borderValue=(0, 0, 0, 0))
            colar(quadro, girado, item["x"] * E - tamanho * escala / 2, item["y"] * E - tamanho * escala / 2, escala,
                  min(1.0, p * 2.5) * saida(t, item["fim"]))

    def quadro(self, imagem, t):
        """O quadro do segundo t, com a câmera, os textos e os emojis dele."""
        if self.vidro:
            imagem = sem_o_titulo(imagem, self.plano["titulo"])
        if self.plano.get("so_a_caixinha"):
            feito = np.ascontiguousarray(imagem)
        else:
            feito = self._camera_do_dinamico(imagem, t) if self.plano.get("cenas") else self._camera_da_zoeira(imagem, t)
            feito = com_nitidez(feito)
        if self.vidro:
            por_o_vidro(feito, self.vidro)
        self._textos(feito, t)
        self._emojis(feito, t)
        return feito


# --- O vídeo ---

def _filtro(plano, de, ate):
    """O filtro dos quadros de a até do vídeo (sem o último): só eles são ampliados, e a luz vai antes, no tamanho do arquivo dele."""
    # A imagem sem a borda preta fina enche a tela (videos.recorte_da_tela).
    tela = f"crop={plano['recorte']},{videos.ENCHE_A_TELA_DA_EDICAO}" if plano.get("recorte") else videos.FILTRO_DA_EDICAO
    # O setpts leva o pedaço ao tempo zero: sem ele, o ffmpeg enche o começo repetindo o 1º quadro, e a imagem congela. O start_time é do
    # vídeo inteiro: a imagem que começa um pouco depois do som, como nos baixados das redes, espera por ele no 1º quadro. Sem isso, a boca
    # corria na frente da fala.
    return (f"fps={QUADROS}:start_time=0,trim=start_frame={de}:end_frame={ate},setpts=PTS-STARTPTS,"
            + (f"{LUZ_DE_CINEMA}," if plano.get("cenas") else "") + f"{tela},setsar=1")


def quadros_do_video(plano, de, ate):
    """Os quadros de a até (sem o último) do vídeo a QUADROS por segundo, um por vez, em RGB."""
    comando = ["ffmpeg", "-v", "error", "-i", plano["video"], "-an", "-vf", _filtro(plano, de, ate),
               "-frames:v", str(ate - de), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    tamanho = LARGURA * ALTURA * 3
    leitor = subprocess.Popen(comando, stdout=subprocess.PIPE)
    ultimo = None
    try:
        for _ in range(de, ate):
            dados = leitor.stdout.read(tamanho)
            if len(dados) == tamanho:
                ultimo = np.frombuffer(dados, np.uint8).reshape(ALTURA, LARGURA, 3)
            if ultimo is None:
                raise RuntimeError("o vídeo não deu os quadros")
            yield ultimo                # o vídeo que acaba uns quadros antes da conta segura o último
    finally:
        leitor.stdout.close()
        leitor.wait()


def _os_quadros(plano, de, ate):
    desenho = Desenho(plano)
    for k, quadro in enumerate(quadros_do_video(plano, de, ate), de):
        yield desenho.quadro(quadro, k / QUADROS)


def _pedaco(tarefa):
    os_quadros, plano, de, ate, destino = tarefa
    cv2.setNumThreads(1)                # os pedaços já ocupam os núcleos
    gravador = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                                 f"{LARGURA}x{ALTURA}", "-r", str(QUADROS), "-i", "-", "-vf", videos.NA_TABELA_DO_HD,
                                 *GRAVACAO, "-threads", "1", destino], stdin=subprocess.PIPE)
    for quadro in os_quadros(plano, de, ate):
        gravador.stdin.write(np.ascontiguousarray(quadro).tobytes())
    gravador.stdin.close()
    return gravador.wait()


def em_pedacos(os_quadros, plano, total, destino, partes=PARTES, pedacos=0):
    """
    O vídeo de `total` quadros em destino, desenhado em `partes` pedaços ao mesmo tempo e juntado sem refazer: os_quadros(plano,
    de, até) dá os quadros de cada pedaço, em RGB. Com `pedacos`, ele vai em mais pedaços do que os que andam juntos: quando uns
    quadros custam muito mais que os outros, um pedaço pesado não segura o vídeo inteiro. Devolve quantos quadros.
    """
    partes = max(1, min(partes, total // MINIMO_POR_PARTE))
    quantos = max(partes, min(pedacos, total)) if partes > 1 else 1
    cortes = [round(total * i / quantos) for i in range(quantos + 1)]
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino))) as pasta:
        tarefas = [(os_quadros, plano, cortes[i], cortes[i + 1], os.path.join(pasta, f"p{i:02d}.mp4")) for i in range(quantos)]
        if partes == 1:
            codigos = [_pedaco(tarefas[0])]
        else:
            with multiprocessing.get_context("fork").Pool(partes) as grupo:
                codigos = grupo.map(_pedaco, tarefas, chunksize=1)
        if any(codigos):
            raise RuntimeError(f"a gravação falhou: {codigos}")
        lista = os.path.join(pasta, "lista.txt")
        with open(lista, "w", encoding="utf-8") as arquivo:
            arquivo.writelines(f"file '{tarefa[-1]}'\n" for tarefa in tarefas)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lista, "-c", "copy",
                        "-movflags", "+faststart", destino], check=True)
    return total


def desenhar(plano, destino, partes=PARTES):
    """O vídeo inteiro em destino. Devolve quantos quadros."""
    return em_pedacos(_os_quadros, plano, max(1, round(plano["duracao"] * QUADROS)), destino, partes)


def so_os_quadros(plano, pasta, tempos):
    """Os quadros desses segundos em PNG, para conferir o plano sem desenhar o vídeo inteiro."""
    os.makedirs(pasta, exist_ok=True)
    desenho, ultimo = Desenho(plano), max(0, round(plano["duracao"] * QUADROS) - 1)
    pedidos = {min(round(t * QUADROS), ultimo): t for t in tempos}
    for k, quadro in enumerate(quadros_do_video(plano, 0, max(pedidos) + 1)):
        if k in pedidos:
            Image.fromarray(desenho.quadro(quadro, pedidos[k])).save(os.path.join(pasta, f"q_{pedidos[k]:05.2f}.png"))
    return len(pedidos)


def main(argumentos):
    if len(argumentos) < 2:
        print(__doc__)
        return 2
    with open(argumentos[0], encoding="utf-8") as arquivo:
        plano = json.load(arquivo)
    if len(argumentos) > 2:
        so_os_quadros(plano, argumentos[1], [float(t) for t in argumentos[2:]])
    else:
        desenhar(plano, argumentos[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
