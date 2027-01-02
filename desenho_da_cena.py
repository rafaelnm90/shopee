"""
O desenho da cena da frase do começo (cena_da_frase.py), quadro a quadro, num processo à parte, com o OpenCV.

A frase vai sozinha, em letra com serifa: "Achei na Shopee" pequeno e espaçado, um fio dourado, o meio inclinado e branco e
a parte forte grande, dourada, com um brilho que passa por ela. Atrás dela, o 1º quadro do vídeo escondido de um destes
jeitos, que se revela quando ela acaba: a luz que acende, a cortina na cor do produto que abre, a imagem embaçada que fica
nítida, o holofote que acha o produto e se abre, a lâmina de luz que corta a tela, e a frase junto, em duas, a caixa de
presente com o lacre dourado, que se parte, e as abas se abrem, ou, nos livros e cadernos, a capa dura que vira com as folhas
atrás dela, e, nas mochilas, bolsas e estojos, o tecido na cor do produto com o zíper dourado que corre e abre a tela; no que é da
casa, a persiana que vira as lâminas e sobe ou a porta de entrada, com a frase nela, que se abre (desenho_da_porta.py); na cozinha, no
banheiro e na limpeza, os azulejos que viram um a um; na roupa leve, o pano dela ao vento, com a frase bordada, que a rajada leva
(desenho_do_tecido.py), e, no móvel, o lençol branco que o cobre, puxado para cima; e, no produto de festa, o céu da noite com os fogos,
em que o último abre a imagem (desenho_dos_fogos.py); e, no que é de praia, a areia com a frase escrita, e a onda que a leva e, ao recuar,
deixa a imagem (desenho_da_onda.py); e, no que é de moto, a viseira escura do capacete, com a estrada da noite, que sobe com a frase
(desenho_da_viseira.py); e, no que é de escola, a lousa com a frase escrita a giz, que o apagador vai trocando pela imagem
(desenho_da_lousa.py); e, no que é macio ou de dormir, o mar de nuvens do amanhecer, em que a câmera entra, e a névoa se abre na imagem
(desenho_das_nuvens.py); e, no que é da folga, o calendário de arrancar, em que os dias da semana saem um a um, e a imagem está atrás do
sábado (desenho_da_folhinha.py); e, no relógio, o mostrador dourado, em que o ponteiro dá a volta e troca a frase pela imagem
(desenho_do_mostrador.py); e, em qualquer produto, a câmera do celular fora de foco, com os cantos do leitor em volta da frase, que
correm até ele quando ela acha o foco (desenho_do_foco.py); e, no que é do banheiro, o vidro embaçado, que a mão limpa
(desenho_do_vapor.py); no calçado de amarrar, o laço do cadarço, que se desfaz (desenho_do_cadarco.py); no terno, o paletó, que se
desabotoa e se abre (desenho_do_paleto.py); no que vem na caixa, a caixa com o papel de seda dentro (desenho_da_seda.py); e, no que
embala, o plástico esticado, que uma lâmina corta (desenho_do_plastico.py); e, no que é de carro ou de moto, o farol na garagem, que
acende, e a luz dele cresce até encher a tela (desenho_do_farol.py); e, no que é de computador, a frase digitada num teclado com luz, no
escuro, e o Enter, de onde a luz corre e deixa a imagem (desenho_do_teclado.py); e, no que é de escola, também a capa de um caderno, que
vira na espiral, com a imagem no lugar da folha (desenho_do_caderno.py); e, na frase de quem procurou e achou, a barra de busca em que ela
é digitada, e que se abre na imagem (desenho_da_busca.py); e, na frase em duas falas, uma conversa: o balão de quem ainda não tem o
produto e os três pontinhos da resposta, que é a imagem (desenho_da_conversa.py); e, no que é de beleza, o espelho de camarim, em que as
lâmpadas acendem, e a câmera entra nele (desenho_do_camarim.py); e, no que é de piscina ou de água, a água vista de cima, em que cai uma
gota, e a imagem aparece nos anéis dela (desenho_da_agua.py); e, no calçado aberto, a palmilha dele, que bate no chão e sai andando
(desenho_da_palmilha.py); no ventilador, ele liga, o vento leva as letras, e a câmera passa pela grade (desenho_do_ventilador.py); no que
guarda em gaveta, ela se abre, e o vídeo está dentro dela (desenho_da_gaveta.py); no que vai na geladeira, a porta dela se abre, e a
câmera entra (desenho_da_geladeira.py); no climatizador, as aletas viram com a frase, e a câmera passa por elas
(desenho_do_climatizador.py); e, no que corta ou cozinha, a faca raspa a tábua com os legumes e deixa a imagem atrás dela
(desenho_da_tabua.py). O último quadro é o 1º do vídeo, para um emendar no outro.

O plano (JSON): {"quadro": o PNG do 1º quadro, no tamanho do vídeo, "cena": uma de CENAS, "cor": [r, g, b], "centro": [x, y] do produto,
"frase": {"cima", "linhas", "forte"}, "revela": s, "duracao": s e, do que é cada produto, "carro": true (o farol do que é de carro),
"piscina": true (a água com os azulejos dela), "dedo": true (a palmilha com a tira em V) e "so_de_ar": true (o ar-condicionado, sem o
tanque de água do climatizador)}. Os tempos e os tamanhos são os do molde que o
Rafael aprovou (24/12/2026, P463 1): DECISOES.md, Trabalho com o Claude. As medidas são as da tela de 720x1280 e viram px do vídeo na hora
de desenhar (E): a frase sai nítida no tamanho do vídeo, e o que é macio (as dobras da cortina, a luz do holofote, o escuro) é feito na tela
menor e aumentado, sem diferença e em menos da metade do tempo.

    python3 desenho_da_cena.py PLANO.json SAIDA.mp4             a cena, sem som
    python3 desenho_da_cena.py PLANO.json PASTA t1 t2 ...       só os quadros desses segundos, em PNG
"""
import json
import math
import os
import sys
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import cena_da_frase
import desenho_do_tecido
import desenho_dos_estilos as base
import desenho_dos_fogos
import desenho_da_agua
import desenho_da_busca
import desenho_da_conversa
import desenho_da_folhinha
import desenho_da_gaveta
import desenho_da_geladeira
import desenho_do_climatizador
import desenho_da_lousa
import desenho_da_onda
import desenho_da_palmilha
import desenho_da_porta
import desenho_da_seda
import desenho_da_tabua
import desenho_da_viseira
import desenho_das_nuvens
import desenho_do_cadarco
import desenho_do_caderno
import desenho_do_camarim
import desenho_do_farol
import desenho_do_foco
import desenho_do_mostrador
import desenho_do_paleto
import desenho_do_plastico
import desenho_do_teclado
import desenho_do_vapor
import desenho_do_ventilador
import videos

LARGURA, ALTURA, QUADROS, E = base.LARGURA, base.ALTURA, base.QUADROS, base.E
MEIO = base.MEIO
MENOR = (round(2 * MEIO[0]), round(2 * MEIO[1]))        # a tela menor, 720x1280 (largura, altura)
LUZ, CORTINA, EMBACADO, HOLOFOTE, CORTE, CAIXA, LIVRO = "luz", "cortina", "embacado", "holofote", "corte", "caixa", "livro"
ZIPER, PERSIANA, AZULEJO, TECIDO, FOGOS, ONDA, VISEIRA = "ziper", "persiana", "azulejo", "tecido", "fogos", "onda", "viseira"
GIZ, PORTA, NUVENS, FOLHINHA, MOSTRADOR, FOCO = "lousa", "porta", "nuvens", "folhinha", "mostrador", "foco"
VAPOR, CADARCO, PALETO, SEDA, PLASTICO, FAROL = "vapor", "cadarco", "paleto", "seda", "plastico", "farois"
TECLADO, CADERNO, LENCOL, BUSCA, CONVERSA, CAMARIM = "teclado", "caderno", "lencol", "busca", "conversa", "camarim"
AGUA, PALMILHA, VENTILADOR, GAVETA = "agua", "palmilha", "ventilador", "gaveta"
GELADEIRA = "geladeira"
CLIMATIZADOR = "climatizador"
TABUA = "tabua"
CENAS = (LUZ, CORTINA, EMBACADO, HOLOFOTE, CORTE, CAIXA, LIVRO, ZIPER, PERSIANA, AZULEJO, TECIDO, FOGOS, ONDA, VISEIRA, GIZ, PORTA, NUVENS,
         FOLHINHA, MOSTRADOR, FOCO, VAPOR, CADARCO, PALETO, SEDA, PLASTICO, FAROL, TECLADO, CADERNO, LENCOL, BUSCA, CONVERSA, CAMARIM,
         AGUA, PALMILHA, VENTILADOR, GAVETA, GELADEIRA, CLIMATIZADOR, TABUA)
# Quanto dura a revelação de cada uma, em segundos.
REVELACAO = {LUZ: 0.30, CORTINA: 0.62, EMBACADO: 0.50, HOLOFOTE: 0.50, CORTE: 0.66, CAIXA: 0.90, LIVRO: 1.10, ZIPER: 1.00,
             PERSIANA: 1.05, AZULEJO: 1.05, TECIDO: desenho_do_tecido.VOO[desenho_do_tecido.VENTO],
             FOGOS: desenho_dos_fogos.REVELACAO, ONDA: desenho_da_onda.REVELACAO,
             VISEIRA: desenho_da_viseira.REVELACAO, GIZ: desenho_da_lousa.REVELACAO, PORTA: desenho_da_porta.REVELACAO,
             NUVENS: desenho_das_nuvens.REVELACAO, FOLHINHA: desenho_da_folhinha.REVELACAO,
             MOSTRADOR: desenho_do_mostrador.REVELACAO, FOCO: desenho_do_foco.REVELACAO, VAPOR: desenho_do_vapor.REVELACAO,
             CADARCO: desenho_do_cadarco.REVELACAO, PALETO: desenho_do_paleto.REVELACAO, SEDA: desenho_da_seda.REVELACAO,
             PLASTICO: desenho_do_plastico.REVELACAO, FAROL: desenho_do_farol.REVELACAO, TECLADO: desenho_do_teclado.REVELACAO,
             CADERNO: desenho_do_caderno.REVELACAO, LENCOL: desenho_do_tecido.VOO[desenho_do_tecido.PUXADO],
             BUSCA: desenho_da_busca.REVELACAO, CONVERSA: desenho_da_conversa.REVELACAO, CAMARIM: desenho_do_camarim.REVELACAO,
             AGUA: desenho_da_agua.REVELACAO, PALMILHA: desenho_da_palmilha.REVELACAO, VENTILADOR: desenho_do_ventilador.REVELACAO,
             GAVETA: desenho_da_gaveta.REVELACAO, GELADEIRA: desenho_da_geladeira.REVELACAO,
             CLIMATIZADOR: desenho_do_climatizador.REVELACAO, TABUA: desenho_da_tabua.REVELACAO}
# A câmera chega um pouco mais perto e volta ao lugar no fim, sem nenhum pulo na emenda com o vídeo.
CAMERA_LONGE = {LUZ: 1.05, CORTINA: 1.05, EMBACADO: 1.10, HOLOFOTE: 1.05, CORTE: 1.05, CAIXA: 1.05, LIVRO: 1.05, ZIPER: 1.05,
                PERSIANA: 1.05, AZULEJO: 1.05, TECIDO: 1.05, FOGOS: 1.05, ONDA: 1.05, VISEIRA: 1.05,
                GIZ: 1.05, PORTA: 1.05, NUVENS: 1.05, FOLHINHA: 1.05, MOSTRADOR: 1.03, FOCO: 1.04, VAPOR: 1.05, CADARCO: 1.05,
                PALETO: 1.05, SEDA: 1.05, PLASTICO: 1.05, FAROL: 1.05, TECLADO: 1.05, CADERNO: 1.05, LENCOL: 1.05,
                BUSCA: 1.03, CONVERSA: 1.03, CAMARIM: 1.03, AGUA: 1.04, PALMILHA: 1.04, VENTILADOR: 1.04, GAVETA: 1.04, GELADEIRA: 1.04,
                CLIMATIZADOR: 1.04, TABUA: 1.04}

# --- A frase ---

# A Playfair Display inclinada, com os números na altura das maiúsculas: nos dela, baixos, o 40 parecia "4o", e o 10, letras.
SERIFA = "SerifaDaFrase-Italic.ttf"
MIUDA = "Montserrat-SemiBold.ttf"
TOPO_DA_FRASE = 146                     # nada dela embaixo da busca do app
MEIO_DA_FRASE = 522                     # o centro dela na altura: 41% da tela, longe da seta e do que o app cobre
MEIO_NO_ALTO = 292                      # o dela no holofote, para o produto ficar com a luz: onde a capa pôs o título
MEIO_NA_CAIXA = 330                     # o dela na caixa: no meio da aba de cima, longe do lacre
MEIO_NO_LIVRO = 455                     # o dela na capa do livro: em cima do selo dourado
MEIO_NO_ZIPER = 328                     # o dela no tecido: em cima do zíper
MEIO_NA_VISEIRA = 360                   # o dela na viseira: em cima do ponto de onde as luzes da estrada vêm
MEIO_NA_PORTA = 442                     # o dela na porta: no painel de cima, longe da maçaneta
MEIO_NA_FOLHINHA = 300                  # o dela no calendário: em cima dele
MEIO_NO_MOSTRADOR = 541                 # o dela no mostrador do relógio: no meio do anel
MEIO_NO_FOCO = 430                      # o dela na câmera sem foco: os cantos do leitor em volta dela acabam acima da seta
MEIO_NO_CADARCO = 300                   # o dela no cadarço: em cima do laço
MEIO_NO_PALETO = 300                    # o dela no paletó: dentro da gola
MEIO_NO_FAROL = 300                     # o dela na garagem: em cima do guidão da moto
MEIO_NO_TECLADO = 300                   # o dela no escuro: em cima do teclado
MEIO_NA_BUSCA, RESPIRO_NA_BUSCA = 462, 40       # o dela na barra de busca, acima da seta, e o que a linha miúda fica acima da barra
MEIO_NA_CONVERSA = 340                  # o dela no balão: o da resposta fica embaixo dele, com um vão até a seta
# De 70 a 650 px dos 720: o app corta 47 px de cada lado (edicao_video.VISIVEL_NO_APP), e a letra não encosta na beira da tela.
# A do livro e a da porta são as de dentro da moldura (a do caderno, igual à do livro, a da capa sem a espiral); a do mostrador, a de
# dentro dos riscos dos minutos; e a do paletó, a de dentro da gola.
LARGURA_DA_FRASE, LARGURA_NO_LIVRO, LARGURA_NA_PORTA, LARGURA_NO_MOSTRADOR, LARGURA_NO_PALETO = 580, 528, 482, 474, 440
LARGURA_NO_CAMARIM = 452                # dentro do vidro do espelho
# A frase nunca encosta na seta vermelha do app, que entra com ela ainda na tela: a parte forte que desceria até ela sobe, com esta folga
# (px). Com o Rótulo de IA, a seta fica mais alta, e a frase de três linhas encostava nela, conforme a cena, em até 22 de 43 frases de
# verdade (medido em 01/01/2027).
FOLGA_DA_SETA = 8
LETRA_DA_FORTE, MENOR_DA_FORTE = 100, 58
LETRA_DO_MEIO, MENOR_DO_MEIO = 55, 42
LETRA_DE_CIMA = 21
LETRA_DA_RESPOSTA, FOLGA_DA_RESPOSTA = 50, 22           # a 2ª fala (cena_da_frase.A_RESPOSTA), embaixo da parte forte
OURO = ((0.0, (255, 217, 140)), (0.34, (255, 227, 166)), (0.5, (255, 253, 246)), (0.66, (255, 227, 166)), (1.0, (255, 217, 140)))
OURO_FUNDO = ((0.0, (117, 71, 10)), (0.34, (158, 100, 18)), (0.5, (246, 220, 152)), (0.66, (158, 100, 18)), (1.0, (117, 71, 10)))
# As cores da frase: a de sempre, com a sombra preta, e a bordada no tecido claro, com um halo da cor do linho no lugar da sombra.
DE_SEMPRE = {"letra": (255, 255, 255), "fio": (246, 214, 146), "ouro": OURO, "sombra": (0, 0, 0)}
NO_CLARO = {"letra": (120, 74, 13), "fio": (154, 101, 22), "ouro": OURO_FUNDO, "sombra": (255, 252, 243)}
# Quando cada parte entra, e em quanto tempo.
ENTRADAS = {"cima": (0.04, 0.34), "fio": (0.12, 0.40), "meio": (0.20, 0.40), "forte": (0.40, 0.42)}
A_RESPOSTA_ENTRA = (0.62, 0.24)         # a 2ª fala: quanto antes de a imagem se revelar, e em quanto tempo
BRILHO = 0.62                           # s que o brilho leva para atravessar a parte forte
SAIDA_DA_FRASE = 0.20
FOLGA_DA_MASCARA = 40                   # em volta do texto de cada máscara, para as sombras dele


@lru_cache(None)
def _fonte(arquivo, tamanho, peso=0):
    letra = ImageFont.truetype(os.path.join(base.PASTA, "letras", arquivo), int(tamanho))
    if peso:
        letra.set_variation_by_axes([peso])
    return letra


def _que_cabe(texto, arquivo, peso, tamanho, menor, larga=LARGURA_DA_FRASE):
    """O maior tamanho, até `tamanho`, em que o texto cabe em `larga`."""
    while tamanho > menor and _fonte(arquivo, tamanho, peso).getlength(texto) > larga:
        tamanho -= 2
    return tamanho


def _mascara(texto, letra, espaco=0.0):
    """(máscara L do texto, com uma folga em volta para as sombras, a linha de base dele, a largura do texto), em px do vídeo."""
    folga = videos.px(FOLGA_DA_MASCARA)
    sobe, desce = letra.getmetrics()
    larguras = [letra.getlength(c) + espaco for c in texto] if espaco else []
    largura = sum(larguras) - espaco if espaco else letra.getlength(texto)
    imagem = Image.new("L", (int(math.ceil(largura)) + 2 * folga, sobe + desce + 2 * folga), 0)
    desenho = ImageDraw.Draw(imagem)
    if espaco:
        x = float(folga)
        for c, passo in zip(texto, larguras):
            desenho.text((x, folga), c, font=letra, fill=255)
            x += passo
    else:
        desenho.text((folga, folga), texto, font=letra, fill=255)
    return imagem, folga + sobe, largura


def _com_as_sombras(mascara, cor, sombras, da_sombra=(0, 0, 0)):
    """RGBA (uint8) da máscara na cor (um RGB), com as sombras [(raio, desce, força)] embaixo (as medidas, da tela menor)."""
    dentro = np.asarray(mascara, np.float32)[..., None] / 255
    escuro = np.zeros_like(dentro)
    for raio, desce, forca in sombras:
        sombra = np.asarray(mascara.filter(ImageFilter.GaussianBlur(raio * E)), np.float32)
        sombra = np.roll(sombra, videos.px(desce), axis=0)[..., None] / 255
        escuro = 1 - (1 - escuro) * (1 - np.clip(sombra * forca, 0, 1))
    opaco = dentro + escuro * (1 - dentro)
    rgb = np.broadcast_to(np.asarray(cor, np.float32), dentro.shape[:2] + (3,)) * dentro / np.maximum(opaco, 1e-4)
    if any(da_sombra):
        rgb = rgb + np.asarray(da_sombra, np.float32) * (escuro * (1 - dentro) / np.maximum(opaco, 1e-4))
    return np.dstack([np.clip(rgb, 0, 255), opaco * 255]).astype(np.uint8)


def _ouro(largura, altura, p, ouro=OURO):
    """O dourado da parte forte, com o brilho claro a caminho: p vai de 0 (antes) a 1 (já passou)."""
    yy, xx = np.mgrid[0:altura, 0:largura].astype(np.float32)
    onde = ((xx + yy * 0.176) / max(1, largura) + 2 * (1 - p)) / 3      # o degradê tem 3 vezes a largura do texto
    pontos = [a for a, _cor in ouro]
    return np.dstack([np.interp(onde, pontos, [cor[k] for _a, cor in ouro]) for k in range(3)]).astype(np.float32)


class Frase:
    """
    As partes da frase, já desenhadas no tamanho do vídeo, com o lugar de cada uma; no_quadro as põe no quadro, no tempo t. As
    contas do lugar são na tela menor, e de e ate (a faixa que ela ocupa) também. tinta: as cores dela (DE_SEMPRE ou NO_CLARO).
    A frase em duas falas (cena_da_frase.em_duas_falas) tem a "resposta" embaixo, que entra pouco antes de a imagem se revelar.
    esquerda: onde as linhas começam, no lugar do meio da tela; sem o fio, e a linha miúda `respiro` px mais longe delas; menores: a menor
    letra da parte forte e a das linhas do meio.
    """

    def __init__(self, frase, revela, meio=MEIO_DA_FRASE, larga=LARGURA_DA_FRASE, tinta=None, esquerda=None, respiro=0,
                 menores=(MENOR_DA_FORTE, MENOR_DO_MEIO)):
        self.revela, self.tinta, self.esquerda = revela, tinta or DE_SEMPRE, esquerda
        self.entradas = dict(ENTRADAS, resposta=(max(0.0, revela - A_RESPOSTA_ENTRA[0]), A_RESPOSTA_ENTRA[1]))
        letra_dela, sombra = self.tinta["letra"], self.tinta["sombra"]
        # Onde cada linha é escrita, para quem a digita (desenho_do_teclado): o texto, a letra, o x em que ele começa e a linha de base.
        self.digitadas = []
        linhas = [linha for linha in frase.get("linhas") or () if linha]
        forte = frase["forte"]
        tamanho = _que_cabe(forte, SERIFA, 700, LETRA_DA_FORTE, menores[0], larga)
        do_meio = min([LETRA_DO_MEIO] + [_que_cabe(linha, SERIFA, 500, LETRA_DO_MEIO, menores[1], larga) for linha in linhas])
        # As alturas, de cima para baixo: a linha miúda, o fio, o meio e a parte forte.
        altura_de_cima = (LETRA_DE_CIMA + 14) if frase.get("cima") else 0
        da_resposta = FOLGA_DA_RESPOSTA + LETRA_DA_RESPOSTA * 1.12 if frase.get("resposta") else 0
        altura = altura_de_cima + 12 + respiro + len(linhas) * do_meio * 1.12 + tamanho * 1.10 + da_resposta
        y = max(TOPO_DA_FRASE, meio - altura / 2)
        self.de, self.ate = y, y + altura           # a faixa da tela que ela ocupa
        self.partes = []
        suaves = ((1.6, 1, 0.6), (9, 3, 0.65))
        if frase.get("cima"):
            letra = _fonte(MIUDA, videos.px(LETRA_DE_CIMA))
            mascara, linha_de_base, _largura = _mascara(frase["cima"].upper(), letra, E * LETRA_DE_CIMA * 0.30)
            self._por("cima", _com_as_sombras(mascara, letra_dela, suaves, sombra), E * (y + LETRA_DE_CIMA) - linha_de_base)
        y += altura_de_cima
        self.y_do_fio = E * y
        y += 12 + respiro
        self.do_texto = y                           # o alto das linhas, embaixo da miúda
        for n, linha in enumerate(linhas):
            mascara, linha_de_base, larga_dela = _mascara(linha, _fonte(SERIFA, videos.px(do_meio), 500))
            y += do_meio * 1.12
            self._digitada(linha, _fonte(SERIFA, videos.px(do_meio), 500), larga_dela, E * (y - do_meio * 0.26), E * do_meio)
            self._por("meio", _com_as_sombras(mascara, letra_dela, ((2.4, 2, 0.6), (13, 3, 0.7)), sombra),
                      E * (y - do_meio * 0.26) - linha_de_base, atraso=0.08 * n)
        mascara, linha_de_base, larga_dela = _mascara(forte, _fonte(SERIFA, videos.px(tamanho), 700))
        self.mascara_forte = mascara
        self.y_da_forte = E * (y + tamanho * 1.02 - tamanho * 0.12) - linha_de_base
        self._digitada(forte, _fonte(SERIFA, videos.px(tamanho), 700), larga_dela, E * (y + tamanho * 0.90), E * tamanho)
        self.sombra_da_forte = _com_as_sombras(mascara, sombra, ((1.8, 2, 0.75), (11, 3, 0.75)), sombra)
        if da_resposta:
            letra = _fonte(SERIFA, videos.px(LETRA_DA_RESPOSTA), 700)
            mascara, linha_de_base, larga_dela = _mascara(frase["resposta"], letra)
            self._por("resposta", _com_as_sombras(mascara, letra_dela, ((2.4, 2, 0.6), (13, 3, 0.7)), sombra),
                      E * (self.ate - LETRA_DA_RESPOSTA * 0.26) - linha_de_base)
            self._digitada(frase["resposta"], letra, larga_dela, E * (self.ate - LETRA_DA_RESPOSTA * 0.26), E * LETRA_DA_RESPOSTA)

    def sobre_a_seta(self, seta):
        """Quantos px a frase tem de subir para a parte forte não encostar na seta do app (x1, y1, x2, y2, na tela menor); 0 sem encostar."""
        if not seta:
            return 0
        x1, y1, x2, y2 = seta
        letras = np.asarray(self.mascara_forte) > 90
        x = self._x_de(letras.shape[1])
        na_coluna = letras[:, max(0, round(E * (x1 - FOLGA_DA_SETA) - x)):max(0, round(E * (x2 + FOLGA_DA_SETA) - x))]
        linhas = np.flatnonzero(na_coluna.any(axis=1))
        if not len(linhas) or (self.y_da_forte + linhas[0]) / E >= y2:
            return 0
        return max(0, math.ceil((self.y_da_forte + linhas[-1]) / E - (y1 - FOLGA_DA_SETA)))

    def _digitada(self, texto, letra, largura, linha_de_base, alta):
        x = (LARGURA - math.ceil(largura)) / 2 if self.esquerda is None else E * self.esquerda
        self.digitadas.append({"texto": texto, "letra": letra, "x": x, "base": linha_de_base, "alta": alta, "larga": largura / E})

    def _x_de(self, largura):
        """O x de uma máscara dessa largura: no meio da tela ou, com a esquerda marcada, com o texto, sem a folga dela, começando ali."""
        return (LARGURA - largura) / 2 if self.esquerda is None else E * self.esquerda - videos.px(FOLGA_DA_MASCARA)

    def _por(self, nome, imagem, y, atraso=0.0):
        x = (LARGURA - imagem.shape[1]) / 2 if nome == "cima" else self._x_de(imagem.shape[1])
        self.partes.append((nome, imagem, x, y, atraso))

    def _entrada(self, nome, t, atraso=0.0):
        """De 0 a 1: rápida no começo e bem devagar no fim, como a do molde."""
        inicio, dura = self.entradas[nome]
        p = min(max((t - inicio - atraso) / dura, 0.0), 1.0)
        return 1 - (1 - p) ** 3.2

    def _some(self, t):
        """De 1 a 0: a frase vai embora logo depois de a imagem começar a se revelar."""
        return 1.0 if t < self.revela + 0.12 else max(0.0, 1 - (t - self.revela - 0.12) / SAIDA_DA_FRASE)

    def a_vista(self, t):
        """De 0 a 1: quanto dela está na tela (o fio da cortina se apaga atrás das letras)."""
        return self._entrada("meio", t) * self._some(t)

    def no_quadro(self, quadro, t, fica=False, inteira=False):
        """fica: a frase não some sozinha (no corte, ela vai embora com as duas metades da tela); inteira: já com todas as partes."""
        some = 1.0 if fica else self._some(t)
        if some <= 0:
            return
        sobe = -15 * E * (1 - some)
        for nome, imagem, x, y, atraso in self.partes:
            p = 1.0 if inteira else self._entrada(nome, t, atraso)
            if p > 0:
                base.colar(quadro, imagem, x, y + 17 * E * (1 - p) + sobe, alfa=p * some, borrao=4 * E * (1 - p))
        p = self._entrada("fio", t) if self.esquerda is None else 0
        if p > 0:
            meia = 70 * E * p
            xx = np.abs(np.arange(LARGURA, dtype=np.float32) - LARGURA / 2) / max(meia, 1)
            alfa = np.clip((1 - xx) / 0.5, 0, 1) * some
            y = int(round(self.y_do_fio + sobe))
            for passo in range(videos.px(2)):
                linha = quadro[y + passo].astype(np.float32)
                quadro[y + passo] = (linha * (1 - alfa[:, None]) + np.array(self.tinta["fio"], np.float32) * alfa[:, None]).astype(np.uint8)
        p = self._entrada("forte", t)
        if p > 0:
            largura, altura = self.mascara_forte.size
            brilho = base.suave((t - (self.revela - BRILHO * 0.72)) / BRILHO)
            cor = _ouro(largura, altura, brilho, self.tinta["ouro"])
            x, y = self._x_de(largura), self.y_da_forte + 23 * E * (1 - p) + sobe
            base.colar(quadro, self.sombra_da_forte, x, y, alfa=p * some)
            base.colar(quadro, np.dstack([cor, np.asarray(self.mascara_forte, np.float32)]).astype(np.uint8), x, y, alfa=p * some)


# --- A imagem que se revela ---

@lru_cache(None)
def _grade():
    yy, xx = np.mgrid[0:MENOR[1], 0:MENOR[0]].astype(np.float32)
    return xx, yy


def _na_menor(imagem):
    return cv2.resize(imagem, MENOR, interpolation=cv2.INTER_AREA)


def _aumentada(imagem, perto=1.0, na_menor=False):
    """
    Da tela menor para o tamanho do vídeo (na_menor: nela mesma), com a câmera `perto` do meio dela (base.aproximar), numa
    conta só.
    """
    para = MENOR if na_menor else (LARGURA, ALTURA)
    if perto == 1.0:
        return imagem if na_menor else cv2.resize(imagem, para, interpolation=cv2.INTER_LINEAR)
    vezes = perto * para[0] / MENOR[0]
    # O meio de cada ponto da tela menor vai ao meio dos pontos dele no vídeo.
    desvio = [para[k] / 2 - vezes * MENOR[k] / 2 + (vezes - 1) / 2 for k in range(2)]
    return cv2.warpAffine(imagem, np.float32([[vezes, 0, desvio[0]], [0, vezes, desvio[1]]]), para, flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT)


FRIO = np.array([0.80, 0.90, 1.10], np.float32)
# Quanto da luz fica na imagem ainda escondida, em cada cena que apaga a tela.
ESCURIDAO = {LUZ: 0.17, HOLOFOTE: 0.12, CORTE: 0.20, CADARCO: 0.17}


def _luz_no_tempo(p):
    """A lâmpada que acende: chega, passa um pouco do ponto e volta."""
    if p >= 1:
        return 1.0
    return base.suave(p / 0.72) * (1 + 0.10 * math.sin(math.pi * min(1.0, max(0.0, (p - 0.45) / 0.55))))


def _no_escuro(quadro, quanto):
    """O quadro (na tela menor) no escuro, um pouco frio, com o que nele brilha com cor (um visor, um led) ainda aceso."""
    f = quadro.astype(np.float32)
    maior, menor = f.max(axis=2), f.min(axis=2)
    # Só a cor viva: a pele e a madeira, mais apagadas, ficam no escuro com o resto.
    aceso = np.clip((maior - 170) / 60, 0, 1) * np.clip(((maior - menor) / np.maximum(maior, 1) - 0.62) / 0.18, 0, 1)
    aceso = cv2.GaussianBlur(aceso, (0, 0), 1.6)[..., None]
    xx, yy = _grade()
    borda = 1 - 0.45 * np.clip(np.hypot((xx - MEIO[0]) / 560, (yy - MEIO[1]) / 900) - 0.35, 0, 1)
    return np.maximum(f * quanto * FRIO * borda[..., None], f * aceso * 0.80)


def _tom_da_cortina(cor):
    """A cor do produto como veludo: nem clara demais (a frase some) nem quase preta; sem cor (branco, preto), o vinho."""
    cor = np.array(cor if cor else (150, 26, 54), np.float32)
    if (cor.max() - cor.min()) / max(cor.max(), 1) < 0.22:
        cor = np.array((140, 24, 50), np.float32)
    return cor * (min(max(float(cor.max()), 118.0), 158.0) / max(float(cor.max()), 1.0))


def _o_pano(larguras, t, lado, tom):
    """
    (a cor do pano de uma das metades, sem o galão, e a luz do foco nele), na tela menor. As dobras são largas e macias: a
    conta é feita de 2 em 2 pontos e aumentada, em um quarto do tempo.
    """
    meio = MENOR[0] // 2
    yy, xx = np.mgrid[0:MENOR[1]:2, 0:meio + 60:2].astype(np.float32) + 0.5
    w = np.maximum((larguras[::2, None] + larguras[1::2, None]) / 2, 1.0)
    u = xx / w
    fase = 0.0 if lado == 1 else 1.7
    # Dobras de larguras diferentes, macias e com um pouco de balanço no pé: iguais e finas, o marrom parecia ripa de madeira.
    balanco = 0.16 * np.sin(yy / 173 + t * 1.4 + fase) * (yy / MENOR[1])
    torto = u + 0.035 * np.sin(10.68 * u + fase) + 0.018 * np.sin(19.48 * u + 0.6 + fase)
    a = 2 * np.pi * (5.0 * torto + balanco) + 0.75 * np.sin(yy / 347 + 3.1 * u + fase)
    altura = np.sin(a) + 0.34 * np.sin(2.0 * a + 0.9 + 0.5 * np.sin(yy / 467)) + 0.05 * np.sin(5.3 * a + yy / 600)
    luz = np.clip(0.5 + altura / 2.7, 0, 1)
    aperto = np.clip(1.25 - 0.45 * (w / meio), 0.8, 1.25)
    brilho = np.minimum(tom * 1.5, 255) * 0.5 + np.array([255, 205, 190], np.float32) * 0.5
    cor = (tom * (0.12 + 0.92 * luz ** (1.55 * aperto))[..., None]
           + brilho * (0.34 * (np.clip(luz - 0.66, 0, 1) / 0.34) ** 2.2)[..., None])
    # O foco de teatro no meio, e o alto e o pé mais escuros.
    x_na_tela = xx if lado == 1 else MENOR[0] - 1 - xx
    foco = 0.42 + 0.78 * np.exp(-(((x_na_tela - MEIO[0]) / 373) ** 2 + ((yy - 553) / 507) ** 2))
    inteira = (meio + 60, MENOR[1])
    return cv2.resize(cor * foco[..., None], inteira), cv2.resize(foco, inteira)


def _meia_cortina(larguras, t, lado, tom, atras_da_frase=None):
    """
    A metade da esquerda (lado 1) ou da direita (-1), com as dobras apertadas quando ela se abre: (cor, alfa, sombra), na
    tela menor. atras_da_frase: por linha, quanto do galão se apaga atrás das letras (de 0 a 1).
    """
    cor, foco = _o_pano(larguras, t, lado, tom)
    beira = np.maximum(larguras[:, None], 1.0) - np.arange(cor.shape[1], dtype=np.float32)[None, :]
    # O galão dourado na beirada de dentro, só nas colunas por onde ele passa.
    faixa = slice(max(0, int(larguras.min()) - 17), max(1, int(math.ceil(max(larguras.max(), 1.0))) - 3))
    galao = np.clip(1 - np.abs(beira[:, faixa] - 10) / 5.7, 0, 1)
    if atras_da_frase is not None:
        galao = galao * (1 - atras_da_frase[:, None])
    galao = galao[..., None]
    fios = 0.62 + 0.38 * np.sin(np.arange(MENOR[1], dtype=np.float32) / 3.7)
    ouro = np.array([246, 204, 122], np.float32) * (fios[:, None] * np.clip(foco[:, faixa] + 0.25, 0, 1.1))[..., None]
    cor[:, faixa] = cor[:, faixa] * (1 - galao) + ouro * galao
    return np.clip(cor, 0, 255), np.clip(beira + 0.5, 0, 1), np.where(beira < 0, 0.62 * np.exp(np.minimum(beira, 0) / 23), 0.0)


def _com_a_cortina(imagem, t, p, tom, atras_da_frase=None):
    y = np.linspace(0, 1, MENOR[1], dtype=np.float32)
    # O pé vem um pouco atrás do alto, como pano de verdade.
    aberta = np.clip(p - 0.16 * math.sin(math.pi * p) * y ** 1.4, 0, 1)
    larguras = (MEIO[0] + 9) * (1 - aberta * 1.06)
    # Quanto se vê da imagem em cada ponto, e o pano por cima.
    a_vista, pano = np.ones(MENOR[::-1], np.float32), np.zeros(MENOR[::-1] + (3,), np.float32)
    for lado in (1, -1):
        cor, alfa, sombra = _meia_cortina(larguras, t, lado, tom, atras_da_frase)
        # A sombra some junto com a largura dela: sem isso, ela cortava seco no último quadro.
        alfa, sombra = alfa * (larguras[:, None] > 0), sombra * np.clip(larguras[:, None] / 60, 0, 1)
        quantas = cor.shape[1]
        if lado == -1:
            cor, alfa, sombra = cor[:, ::-1], alfa[:, ::-1], sombra[:, ::-1]
        fatia = slice(0, quantas) if lado == 1 else slice(MENOR[0] - quantas, MENOR[0])
        passa = (1 - sombra) * (1 - alfa)
        a_vista[:, fatia] *= passa
        pano[:, fatia] = pano[:, fatia] * passa[..., None] + cor * alfa[..., None]
    pano = _aumentada(pano)
    # Fechada, ela cobre a imagem toda.
    return pano if p <= 0 else imagem.astype(np.float32) * _aumentada(a_vista)[..., None] + pano


def _embacada(imagem, p):
    """A imagem atrás do vidro embaçado, que clareia e fica nítida."""
    raio = 24 * (1 - base.suave(p)) ** 1.4
    f = imagem.astype(np.float32)
    if raio > 0.4:
        # O borrão grande sai na imagem pequena, no mesmo tempo do pequeno.
        vezes = 4 if raio > 5 else 2 if raio > 2 else 1
        pequena = cv2.resize(f, (MENOR[0] // vezes, MENOR[1] // vezes), interpolation=cv2.INTER_AREA)
        borrada = _aumentada(cv2.GaussianBlur(pequena, (0, 0), raio / vezes))
        # No fim, a imagem de verdade entra aos poucos: a da tela menor não chega à nitidez dela.
        nitida = min(max(1 - raio / 2, 0.0), 1.0)
        f = borrada * (1 - nitida) + f * nitida
    luz = 0.40 + 0.60 * base.suave(p)
    return f * luz + np.array([26, 32, 38], np.float32) * (1 - base.suave(p)) * 0.55


def _no_holofote(imagem, no_escuro, t, revela, p, centro):
    """
    O escuro (a imagem no_escuro, na tela menor) com a roda de luz que anda até o produto e, na revelação, cresce até a tela
    inteira.
    """
    xx, yy = _grade()
    cx, cy = centro
    anda = base.suave((t - 0.15) / max(0.2, revela - 0.30))
    x = 150 + (cx - 150) * anda + 26 * math.sin(anda * math.pi) * (1 if cx > 360 else -1)
    y = 1010 + (cy - 1010) * anda
    raio = 124 + 56 * anda + 1500 * base.suave(p) ** 1.6
    dentro = np.clip((raio + 46 - np.hypot(xx - x, yy - y)) / 92, 0, 1)
    dentro = dentro * dentro * (3 - 2 * dentro)
    acesa = imagem.astype(np.float32) * _aumentada(dentro * (0.86 + 0.14 * base.suave(p)))[..., None]
    return _aumentada(no_escuro * (1 - dentro)[..., None]) + acesa


# O corte: a linha vai de baixo, à esquerda, ao alto, à direita, passando pelo meio da frase.
LINHA_DO_CORTE = ((-40.0, 940.0), (760.0, 266.0))
LAMINA = 0.28                           # s que ela leva para atravessar a tela; as metades começam a sair um pouco antes


def _reta(a, b, k):
    """a * x + b * y + k em cada ponto do vídeo, com x e y na tela menor: a borda do corte sai lisa no tamanho do vídeo."""
    x, y = (np.arange(lado, dtype=np.float32) / E for lado in (LARGURA, ALTURA))
    return (a * x)[None, :] + (b * y + k)[:, None]


def _cortada(imagem, tapa, t, revela):
    """A tela escura com a frase (tapa) cortada em duas pela lâmina, com as metades saindo e a cena acesa entre elas."""
    lamina = base.suave((t - revela) / LAMINA)
    abre = min(max((t - revela - LAMINA * 0.62) / (REVELACAO[CORTE] - LAMINA * 0.62), 0.0), 1.0) ** 1.7
    if lamina <= 0:
        return tapa.astype(np.float32)
    xx, yy = _grade()
    (x0, y0), (x1, y1) = LINHA_DO_CORTE
    comprimento = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / comprimento, (y1 - y0) / comprimento
    nx, ny = uy, -ux                                # para o lado de cima
    lado, ao_longo = (xx - x0) * nx + (yy - y0) * ny, (xx - x0) * ux + (yy - y0) * uy
    if abre <= 0:
        pronta = tapa.astype(np.float32)
    else:
        pedacos, cobre, sombra, beira = np.zeros((ALTURA, LARGURA, 3), np.float32), 0.0, 0.0, 0.0
        meio_x, meio_y = (x0 + x1) / 2, (y0 + y1) / 2
        for sinal in (1, -1):
            gira, vai = math.radians(-7 * sinal * abre), 1000 * abre * sinal
            c, s = math.cos(gira), math.sin(gira)
            # De que ponto da tela inteira vem cada ponto da metade que já andou e girou um pouco.
            de_x = meio_x - c * (meio_x + nx * vai) - s * (meio_y + ny * vai)
            de_y = meio_y + s * (meio_x + nx * vai) - c * (meio_y + ny * vai)
            sx, sy = c * xx + s * yy + de_x, -s * xx + c * yy + de_y
            do_corte = ((sx - x0) * nx + (sy - y0) * ny) * sinal
            # O mesmo, em cada ponto do vídeo: a borda e o fio dela não ficam com degraus.
            na_borda = _reta((c * nx - s * ny) * sinal, (s * nx + c * ny) * sinal,
                             ((de_x - x0) * nx + (de_y - y0) * ny) * sinal)
            alfa = np.clip((na_borda - 4) * E, 0, 1)
            metade = cv2.warpAffine(tapa, np.float32([[c, s, E * de_x], [-s, c, E * de_y]]), (LARGURA, ALTURA),
                                    flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
            pedacos += metade.astype(np.float32) * alfa[..., None]
            cobre = np.maximum(cobre, alfa)
            fio = np.exp(-((na_borda - 6) / 3.4) ** 2) + 0.30 * np.exp(-np.clip(na_borda, 0, None) / 30)
            beira = np.maximum(beira, fio * alfa)
            sombra = np.maximum(sombra, np.exp(-np.clip(-do_corte, 0, None) / 27) * (do_corte <= 0))
        atras = _aumentada(1 - 0.5 * sombra * min(1.0, (1 - abre) * 3)) * (1 - cobre)
        pronta = imagem.astype(np.float32) * atras[..., None] + pedacos
        pronta += (beira * min(1.0, (1 - abre) * 2.5))[..., None] * np.array([150, 132, 98], np.float32)
    if abre < 0.34:
        # A ponta de luz que corre pela linha e o risco dourado que ela deixa.
        ponta = -40 + (comprimento + 110) * lamina
        atras = np.clip(ponta - ao_longo, 0, None) * 1.0
        passou = ao_longo <= ponta
        risco = np.exp(-(lado / 1.9) ** 2) * passou * np.exp(-atras / 600)
        halo = np.exp(-(lado / 14) ** 2) * passou * np.exp(-atras / 280) * 0.5
        longe = np.hypot(ao_longo - ponta, lado)
        faisca = np.exp(-(np.hypot(ao_longo - ponta, lado * 1.6) / 20) ** 2) + 0.45 * np.exp(-(longe / 70) ** 2)
        luz = (risco[..., None] * np.array([255, 240, 205], np.float32) + halo[..., None] * np.array([255, 196, 96], np.float32)
               + faisca[..., None] * np.array([255, 236, 190], np.float32))
        pronta += _aumentada(luz) * (1 - abre * 3)
    return pronta


# --- A caixa de presente ---

JUNCAO = 706                            # onde as duas abas se encontram: embaixo da frase
RAIO_DO_LACRE = 70
OLHO_DA_CAIXA = 1733                    # do olho até a caixa: a perspectiva das abas
CEDE = 0.14                             # a parte da revelação em que o lacre se parte e a luz sai pela fresta
ABRE_ATE = math.radians(97)             # aí, as abas já saíram da tela


def _metal(brilho):
    """O dourado do fio e do lacre: do bronze (0) ao quase branco (1)."""
    b = np.clip(brilho, 0, 1)[..., None]
    bronze, ouro, claro = (np.array(cor, np.float32) for cor in ((116, 78, 26), (226, 178, 92), (255, 243, 208)))
    return np.where(b < 0.6, bronze + (ouro - bronze) * (b / 0.6), ouro + (claro - ouro) * ((b - 0.6) / 0.4))


def _estrela(xx, yy):
    """O relevo do lacre, de 0 a 1, nos pontos à volta do meio dele: uma estrela de 5 pontas."""
    lado = xx.shape[0]
    mascara = np.zeros((lado * 4, lado * 4), np.uint8)
    angulos = np.arange(10) * math.pi / 5 - math.pi / 2
    raios = E * np.where(np.arange(10) % 2 == 0, 35, 15)
    pontos = np.stack([raios * np.cos(angulos), raios * np.sin(angulos) + 2], 1) + lado / 2
    cv2.fillPoly(mascara, [np.round(pontos * 4).astype(np.int32)], 255, cv2.LINE_AA)
    return cv2.resize(mascara, (lado, lado), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def _por_o_selo(tela, x, y):
    """O selo dourado, com a estrela em relevo e a sombra dele, com o meio em x, y da tela (float32, px do vídeo). Devolve a parte dela."""
    lado = videos.px(RAIO_DO_LACRE) + 48
    parte = tela[y - lado:y + lado, x - lado:x + lado]
    yy, xx = np.mgrid[-lado:lado, -lado:lado].astype(np.float32)
    raio, angulo = np.hypot(xx, yy), np.arctan2(yy, xx)
    parte *= (1 - 0.62 * np.clip(1.6 * np.clip(1 - np.hypot(xx - 5, yy - 9) / (lado - 14), 0, 1) ** 0.8, 0, 1))[..., None]
    cheio = np.clip(E * RAIO_DO_LACRE + 4.5 * np.cos(angulo * 28) - raio, 0, 1)
    aro = E * (RAIO_DO_LACRE - 13)
    brilho = 0.56 + 0.20 * np.cos(2 * angulo + 0.9) + 0.10 * np.cos(5 * angulo - 0.6) - 0.13 * (xx + yy) / 150
    brilho += 0.20 * np.exp(-((raio - aro) / 2.6) ** 2) - 0.24 * np.exp(-((raio - aro + 6) / 2.6) ** 2)
    alto = cv2.GaussianBlur(_estrela(xx, yy), (0, 0), 2.2)
    brilho += 0.10 * alto + 0.34 * (cv2.Sobel(alto, cv2.CV_32F, 1, 0, ksize=3) + cv2.Sobel(alto, cv2.CV_32F, 0, 1, ksize=3))
    parte[:] = parte * (1 - cheio[..., None]) + _metal(brilho) * cheio[..., None]
    return parte, yy, raio


def _a_tampa(cor):
    """A caixa fechada, vista de cima, no tamanho do vídeo: escura, puxada para a cor do produto, com o fio e o lacre dourados."""
    base_ = np.array((21, 19, 23), np.float32) + np.array(cor or (96, 74, 84), np.float32) * 0.15
    sorte = np.random.default_rng(11)
    grao = cv2.GaussianBlur(sorte.standard_normal((ALTURA, LARGURA)).astype(np.float32), (0, 0), 0.8)
    fibra = cv2.GaussianBlur(sorte.standard_normal((ALTURA, LARGURA)).astype(np.float32), (0, 0), sigmaX=9, sigmaY=0.7)
    x, y = np.arange(LARGURA, dtype=np.float32)[None, :], np.arange(ALTURA, dtype=np.float32)[:, None]
    luz = 1 + 0.055 * grao / grao.std() + 0.045 * fibra / fibra.std()
    luz = luz * (1.42 - 0.80 * np.clip(np.hypot((x - 360) / 1500, (y - 420) / 2100), 0, 1))
    juncao = videos.px(JUNCAO)
    d = y - juncao
    # A sombra entre as duas abas e o fio claro da espessura do papelão na borda de cada uma.
    luz = luz * (1 - 0.72 * np.exp(-(d / 5.5) ** 2))
    tampa = base_ * luz[..., None] + (34 * (np.exp(-((d + 9) / 1.7) ** 2) + np.exp(-((d - 9) / 1.7) ** 2)))[..., None]
    margem = videos.px(31)
    for cima, baixo in ((margem, juncao - videos.px(39)), (juncao + videos.px(39), ALTURA - margem)):
        fora = np.maximum(np.maximum(margem - x, x - (LARGURA - margem)), np.maximum(cima - y, y - baixo))
        fio = 0.9 * np.exp(-(fora / 1.7) ** 2)[..., None]
        tampa = tampa * (1 - fio) + _metal(0.52 + 0.30 * np.sin(x / 210 + y / 330)) * fio
    parte, yy, raio = _por_o_selo(tampa, LARGURA // 2, juncao)
    parte *= (1 - 0.5 * np.exp(-(yy / 1.6) ** 2) * (raio < E * RAIO_DO_LACRE))[..., None]       # o picote dele, na junção
    return np.clip(tampa, 0, 255).astype(np.uint8)


@lru_cache(None)
def _fagulhas():
    """As que sobem da fresta: (x, atraso, vida, quanto sobe, quanto vai para o lado, tamanho), em px do vídeo e partes da revelação."""
    sorte = np.random.default_rng(3)
    return [(sorte.uniform(90, LARGURA - 90), sorte.uniform(0.10, 0.62), sorte.uniform(0.35, 0.6), sorte.uniform(180, 560),
             sorte.uniform(-60, 60), sorte.uniform(1.6, 3.8)) for _ in range(46)]


def _com_a_caixa(imagem, tampa, p):
    """O vídeo por baixo da caixa (tampa, já com a frase): o lacre cede, a luz sai pela fresta e as abas giram para fora."""
    if p <= 0:
        return tampa.astype(np.float32)
    juncao, gira = videos.px(JUNCAO), max(0.0, (p - CEDE) / (1 - CEDE))
    angulo = ABRE_ATE * (gira ** 1.5 * (1 - gira) + base.suave(gira) * gira) + math.radians(1.6) * min(p / CEDE, 1.0)
    pronta = imagem.astype(np.float32) * (0.42 + 0.58 * min(1.0, gira * 1.25) ** 0.8)
    olho, meio = E * OLHO_DA_CAIXA, ALTURA / 2
    abas, tapa = [], np.zeros((ALTURA, LARGURA), np.uint8)
    for cima in (True, False):
        comprida = juncao if cima else ALTURA - juncao

        def na_tela(x, da_dobra):
            """O ponto da aba a esta distância da dobra dela, visto de frente."""
            perto = olho / (olho - da_dobra * math.sin(angulo))
            y = da_dobra * math.cos(angulo) if cima else ALTURA - da_dobra * math.cos(angulo)
            return [LARGURA / 2 + (x - LARGURA / 2) * perto, meio + (y - meio) * perto]
        dobra, borda = (0, comprida) if cima else (comprida, 0)
        de = np.float32([[0, dobra], [LARGURA, dobra], [LARGURA, borda], [0, borda]])
        para = np.float32([na_tela(0, 0), na_tela(LARGURA, 0), na_tela(LARGURA, comprida), na_tela(0, comprida)])
        aba = tampa[:juncao] if cima else tampa[juncao:]
        aba = cv2.warpPerspective(np.dstack([aba, np.full(aba.shape[:2], 255, np.uint8)]), cv2.getPerspectiveTransform(de, para),
                                  (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        abas.append((aba, 1 - (0.50 if cima else 0.62) * math.sin(angulo)))
        tapa = np.maximum(tapa, aba[..., 3])
    sombra = cv2.GaussianBlur(cv2.resize(tapa, (LARGURA // 4, ALTURA // 4), interpolation=cv2.INTER_AREA), (0, 0), 14)
    pronta *= (1 - 0.58 * np.clip(cv2.resize(sombra, (LARGURA, ALTURA)).astype(np.float32) * (1.2 / 255), 0, 1))[..., None]
    for aba, claro in abas:
        alfa = aba[..., 3:].astype(np.float32) / 255
        pronta = pronta * (1 - alfa) + aba[..., :3].astype(np.float32) * (claro * alfa)
    brilha = min(p / 0.16, 1.0) * max(0.0, 1 - max(0.0, gira - 0.10) / 0.62)
    if brilha > 0.01:
        # A linha de luz é só da fresta; com a caixa aberta, fica o clarão largo, que some.
        longe = np.abs(np.arange(ALTURA, dtype=np.float32) - juncao)
        fresta = (np.exp(-(longe / (5 + 30 * gira)) ** 2) * max(0.0, 1 - gira / 0.30) + 0.46 * np.exp(-longe / (70 + 460 * gira)))
        ao_lado = 1 - 0.35 * np.abs(np.arange(LARGURA, dtype=np.float32) / (LARGURA / 2) - 1)
        pronta += (fresta[:, None] * ao_lado[None, :] * brilha)[..., None] * np.array([255, 214, 140], np.float32)
    ponto = np.arange(25, dtype=np.float32) - 12
    for x, atraso, vida, sobe, para_o_lado, tamanho in _fagulhas():
        q = (p - atraso) / vida
        if 0 < q < 1:
            x, y = x + para_o_lado * q, juncao + 30 - sobe * (1 - (1 - q) ** 2)
            de_x, de_y = int(x) - 12, int(y) - 12
            if 0 <= de_x < LARGURA - 25 and 0 <= de_y < ALTURA - 25:
                gota = np.exp(-((ponto[None, :] - x % 1) ** 2 + (ponto[:, None] - y % 1) ** 2) / (2 * tamanho ** 2))
                pronta[de_y:de_y + 25, de_x:de_x + 25] += (gota * 0.85 * math.sin(math.pi * q) ** 0.7)[..., None] * np.array(
                    [255, 222, 150], np.float32)
    return pronta


# --- O livro ---

LOMBADA = 49                            # a dobra da capa, à esquerda
SELO_DO_LIVRO = 790                     # a altura do meio do selo na capa
FOLHAS, ENTRE_AS_FOLHAS = 3, 0.13       # as folhas atrás da capa, e em que parte da revelação cada uma sai depois da outra
OLHO_DO_LIVRO = 1800                    # do olho até o livro: a perspectiva da capa e das folhas
VIRA_ATE = math.radians(100)            # aí, ela já passou da beirada da tela


def _textura(sorte, raio):
    """Um relevo macio do tamanho do vídeo, com média 0 e desvio 1; o de raio grande sai na tela menor."""
    menor = raio >= 6
    forma = MENOR[::-1] if menor else (ALTURA, LARGURA)
    pontos = cv2.GaussianBlur(sorte.standard_normal(forma).astype(np.float32), (0, 0), raio / E if menor else raio)
    pontos /= pontos.std()
    return cv2.resize(pontos, (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR) if menor else pontos


def _capa_dura(cor):
    """A capa fechada, no tamanho do vídeo: o couro na cor do produto, a lombada, a moldura dupla, os cantos e o selo dourados."""
    sorte = np.random.default_rng(5)
    x, y = np.arange(LARGURA, dtype=np.float32)[None, :], np.arange(ALTURA, dtype=np.float32)[:, None]
    lombada = E * LOMBADA
    luz = 1 + 0.10 * np.tanh(_textura(sorte, 2.1) * 1.3) + 0.035 * _textura(sorte, 0.8) + 0.045 * _textura(sorte, 24)
    luz *= 1.34 - 0.74 * np.clip(np.hypot((x - 430) / 1450, (y - 520) / 2000), 0, 1)
    # A lombada: o vinco fundo e a luz que sobe ao lado dele.
    luz *= ((1 - 0.55 * np.exp(-((x - lombada) / 9) ** 2) - 0.20 * np.exp(-((x - lombada - 6) / 26) ** 2))
            * (1 + 0.30 * np.exp(-((x - lombada - 34) / 15) ** 2))
            * np.where(x < lombada, 0.72 + 0.34 * np.sin(np.clip(x / lombada, 0, 1) * math.pi), 1.0))
    capa = (_tom_da_cortina(cor) * 0.62 + np.array((10, 6, 12), np.float32)) * luz[..., None]
    brilho = 0.52 + 0.30 * np.sin(x / 210 + y / 330)
    esquerda, direita, cima, baixo = lombada + 62, LARGURA - 48, 60, ALTURA - 60
    cantos = [(cx, cy) for cx in (esquerda, direita) for cy in (cima, baixo)]
    for recuo, grossura, forca in ((0, 2.6, 0.95), (17, 1.2, 0.85)):
        fora = np.maximum(np.maximum(esquerda + recuo - x, x - direita + recuo), np.maximum(cima + recuo - y, y - baixo + recuo))
        # Nos cantos, a moldura recua numa curva, como nas capas antigas.
        for cx, cy in cantos:
            dentro_x, dentro_y = (recuo if cx == esquerda else -recuo), (recuo if cy == cima else -recuo)
            fora = np.maximum(fora, 74 - np.hypot(x - cx - dentro_x, y - cy - dentro_y))
        fio = (np.exp(-(fora / grossura) ** 2) * forca)[..., None]
        capa = capa * (1 - fio) + _metal(brilho) * fio
    for cx, cy in cantos:
        px, py = round(cx + (8 if cx == esquerda else -8)), round(cy + (8 if cy == cima else -8))
        parte = capa[py - 18:py + 18, px - 18:px + 18]
        yy, xx = np.mgrid[-18:18, -18:18].astype(np.float32)
        ponto = 0.95 * np.clip(15 - np.hypot(xx, yy), 0, 1)[..., None]
        parte[:] = parte * (1 - ponto) + _metal(0.62 - (xx + yy) / 44) * ponto
    _por_o_selo(capa, round((esquerda + direita) / 2), videos.px(SELO_DO_LIVRO))
    return np.clip(capa, 0, 255).astype(np.uint8)


@lru_cache(None)
def _folha(k):
    """A folha k do livro, no tamanho do vídeo: o papel creme, com a sombra da dobra e as linhas de um texto que não dá para ler."""
    sorte = np.random.default_rng(20 + k)
    x = np.arange(LARGURA, dtype=np.float32)[None, :]
    luz = 1 + 0.012 * _textura(sorte, 1.2) - 0.30 * np.exp(-x / 120)
    tinta, y = np.zeros((ALTURA, LARGURA), np.float32), 250
    while y < ALTURA - 230:
        fim = 960 if sorte.random() > 0.16 else sorte.uniform(420, 820)
        onde = 150 + (60 if sorte.random() < 0.12 else 0)
        while onde < fim:
            palavra = min(sorte.uniform(28, 120), fim - onde)
            tinta[y:y + 13, int(onde):int(onde + palavra)] = sorte.uniform(0.55, 0.8)
            onde += palavra + 15
        y += 46 if fim > 900 else 82
    tinta = 0.72 * cv2.GaussianBlur(tinta, (0, 0), 1.7)[..., None]
    papel = np.array((244, 236, 219), np.float32) * luz[..., None]
    return np.clip(papel * (1 - tinta) + np.array((60, 52, 50), np.float32) * tinta, 0, 255).astype(np.uint8)


def _com_o_livro(imagem, capa, p):
    """O vídeo por baixo do livro (capa, já com a frase): ela vira, as folhas passam atrás dela, e ele aparece."""
    if p <= 0:
        return capa.astype(np.float32)

    def virada(k):
        """Quanto a folha k já virou, de 0 a 1: a capa (0) sai na frente."""
        return base.suave((p - ENTRE_AS_FOLHAS * k) / (1 - ENTRE_AS_FOLHAS * FOLHAS))
    pronta = imagem.astype(np.float32) * (0.55 + 0.45 * virada(FOLHAS))
    olho, meio = E * OLHO_DO_LIVRO, ALTURA / 2
    for k in range(FOLHAS, -1, -1):                 # da última folha à capa, que fica por cima
        virou = virada(k)
        if virou >= 1:
            continue
        angulo = VIRA_ATE * virou

        def na_tela(x, y):
            """O ponto da folha a x da lombada, com ela já virada deste tanto."""
            perto = olho / (olho - x * math.sin(angulo))
            return [LARGURA / 2 + (x * math.cos(angulo) - LARGURA / 2) * perto, meio + (y - meio) * perto]
        de = np.float32([[0, 0], [LARGURA, 0], [LARGURA, ALTURA], [0, ALTURA]])
        folha = capa if k == 0 else _folha(k)
        folha = cv2.warpPerspective(np.dstack([folha, np.full(folha.shape[:2], 255, np.uint8)]),
                                    cv2.getPerspectiveTransform(de, np.float32([na_tela(x, y) for x, y in de])),
                                    (LARGURA, ALTURA), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        # A sombra que ela deixa no que está embaixo, e a luz que cai nela conforme gira.
        sombra = cv2.GaussianBlur(cv2.resize(folha[..., 3], (LARGURA // 4, ALTURA // 4), interpolation=cv2.INTER_AREA), (0, 0), 16)
        sombra = np.clip(cv2.resize(sombra, (LARGURA, ALTURA)).astype(np.float32) * (1.2 / 255), 0, 1)
        pronta *= (1 - 0.42 * min(1.0, virou * 6) * sombra)[..., None]
        alfa = folha[..., 3:].astype(np.float32) / 255
        pronta = pronta * (1 - alfa) + folha[..., :3].astype(np.float32) * (alfa * (1 - (0.55 if k == 0 else 0.34) * math.sin(angulo)))
    return pronta


# --- O zíper ---

LINHA_DO_ZIPER = 575                    # a altura dele: embaixo da frase, e o puxador acaba acima da seta
CURSOR_PARADO = 100                     # onde o cursor espera, à esquerda
SEM_COR_NO_TECIDO = (60, 62, 70)        # o grafite do produto preto, branco ou cinza
PASSO_DOS_DENTES = 24                   # px do vídeo


def _tom_do_tecido(cor):
    """A cor do produto como tecido: a da cortina ou, no produto sem cor, o grafite."""
    return _tom_da_cortina(cor) if cor and max(cor) - min(cor) >= 0.22 * max(cor) else np.array(SEM_COR_NO_TECIDO, np.float32)


def _rugas(sorte, para_o_lado, para_baixo):
    """As dobrinhas do tecido, de 0 a 1, no tamanho do vídeo (o espalhar de cada lado, em px dele)."""
    pontos = cv2.GaussianBlur(sorte.standard_normal(MENOR[::-1]).astype(np.float32), (0, 0), sigmaX=para_o_lado / E,
                              sigmaY=para_baixo / E)
    return cv2.resize(np.exp(-(pontos / pontos.std() * 1.5) ** 2), (LARGURA, ALTURA), interpolation=cv2.INTER_LINEAR)


def _os_panos(cor):
    """
    As duas partes do tecido presas pelo zíper, a de cima e a de baixo: [(a cor, a parte que cada uma cobre)], no tamanho do
    vídeo, com a costura, a fita e os dentes dourados de cada lado.
    """
    tom, sorte = _tom_do_tecido(cor), np.random.default_rng(7)
    luz = (0.90 - 0.13 * _rugas(sorte, 26, 12) - 0.10 * _rugas(sorte, 12, 24) + 0.10 * _rugas(sorte, 44, 20)
           - 0.05 * _rugas(sorte, 6, 6))
    yy, xx = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
    linha = videos.px(LINHA_DO_ZIPER)
    luz *= 1 + 0.018 * np.sin(xx * 2.1) * np.sin(yy * 2.1)
    luz *= 1.16 - 0.34 * np.hypot((xx - LARGURA * 0.42) / LARGURA, (yy - linha * 0.62) / ALTURA * 1.2)
    pano = tom * luz[..., None] + (26 * np.clip(luz - 0.92, 0, 1))[..., None]
    d = yy - linha
    longe = np.abs(d)
    trama = 0.94 + 0.06 * np.sin(xx * 1.05) * np.sin(yy * 1.6)
    for onde, desvio in ((66, 0), (77, 14)):                # as duas costuras, em pontos dourados
        ponto = ((xx + desvio) % 28 < 18) & (np.abs(longe - onde) < 1.8)
        pano[ponto] = _metal(0.50 + 0.10 * np.sin(xx / 90))[ponto] * 0.92
    pano[(longe > 58) & (longe < 62)] *= 0.72
    vivo = (longe >= 28) & (longe < 52)                     # a beirada do tecido, dobrada em volta da fita
    pano[vivo] = (np.minimum(tom * 1.42 + 14, 255) * (trama * (1.04 - 0.30 * np.clip((longe - 42) / 10, 0, 1)))[..., None])[vivo]
    fita = longe < 28
    pano[fita] = (tom * (0.46 * trama * (0.62 + 0.38 * np.clip(longe / 22, 0, 1)))[..., None])[fita]
    panos = []
    for cima in (True, False):
        # Os dentes de uma parte passam um pouco da linha e se encaixam nos da outra.
        meio_x = (np.floor(xx / PASSO_DOS_DENTES) + (0.25 if cima else 0.75)) * PASSO_DOS_DENTES
        meio_y = -7.0 if cima else 7.0
        fora = np.hypot(np.maximum(np.abs(xx - meio_x) - 3.6, 0), np.maximum(np.abs(d - meio_y) - 9.0, 0))
        dente = np.clip(4.6 - fora, 0, 1)
        brilho = 0.46 + 0.42 * np.clip(1 - (d - meio_y + 12) / 14, 0, 1)
        sombra = np.clip(cv2.GaussianBlur(dente, (0, 0), 3) * 0.5, 0, 1) * (longe < 30)
        da_parte = pano * (1 - sombra[..., None])
        da_parte = da_parte * (1 - dente[..., None]) + _metal(brilho) * dente[..., None]
        cobre = np.maximum(((d < 0) if cima else (d >= 0)).astype(np.float32), dente)
        panos.append((np.clip(da_parte, 0, 255).astype(np.uint8), cobre))
    return panos


def _placa(x, y, meia_largura, meia_altura, raio):
    """A distância de cada ponto à beirada de um retângulo de cantos redondos, no meio de (0, 0): negativa dentro dele."""
    qx, qy = np.abs(x) - meia_largura + raio, np.abs(y) - meia_altura + raio
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - raio


@lru_cache(None)
def _o_cursor(graus):
    """O cursor dourado, com o puxador virado `graus` (0: pendurado reto): RGBA, com o meio do cursor no meio da imagem."""
    lado = 210
    yy, xx = np.mgrid[-lado:lado, -lado:lado].astype(np.float32) + 0.5
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    px, py = c * xx - s * (yy - 14), s * xx + c * (yy - 14)
    imagem, cobre = np.zeros((2 * lado, 2 * lado, 3), np.float32), np.zeros((2 * lado, 2 * lado), np.float32)
    # De trás para a frente: o puxador, com o furo na ponta, a argola que o prende, o corpo e a ponte do meio dele.
    puxador = np.maximum(_placa(px, py - 84, 20, 62, 19), -_placa(px, py - 116, 8.5, 21, 8))
    for peca, claro in ((puxador, 0.58), (_placa(px, py - 18, 13, 15, 9), 0.50), (_placa(xx, yy, 55, 41, 15), 0.56),
                        (_placa(xx - 2, yy, 30, 13, 11), 0.70)):
        dentro = np.clip(0.5 - peca, 0, 1)
        dy, dx = np.gradient(peca)
        # A luz vem do alto, à esquerda, e bate nas beiradas redondas de cada peça.
        beira = np.exp(-(np.minimum(peca, 0) / 7) ** 2)
        brilho = claro - 0.38 * (0.45 * dx + 0.89 * dy) * beira + 0.10 * np.sin((xx + 2 * yy) / 60) - 0.16 * np.exp(-(peca / 1.6) ** 2)
        imagem = imagem * (1 - dentro[..., None]) + _metal(brilho) * dentro[..., None]
        cobre = np.maximum(cobre, dentro)
    sombra = 0.55 * np.roll(cv2.GaussianBlur(cobre, (0, 0), 9), (12, 6), (0, 1))
    cobre = cobre + sombra * (1 - cobre)
    dentro = np.maximum(cobre, 1e-4)
    # A cor das peças por cima da sombra preta, com o tanto que cada ponto tapa.
    pecas = np.clip(imagem / dentro[..., None], 0, 255) * (cobre > 0.003)[..., None]
    return np.dstack([pecas, cobre * 255]).astype(np.uint8)


def _corrida(p):
    """(o x do cursor, em px do vídeo, e quanto as partes já se afastaram, de 0 a 1) nesta parte da revelação."""
    corre = base.suave(min(p / 0.62, 1.0))
    de = videos.px(CURSOR_PARADO)
    return de + (LARGURA + 130 - de) * corre, max(0.0, (p - 0.45) / 0.55) ** 2.2


def _o_tecido(cobres, p):
    """
    Com o cursor em p: de cada parte do tecido (cobres: onde a de cima e a de baixo cobrem), (de onde vem cada ponto dela, o
    quanto ela cobre, o escuro da dobra), e o quanto a sombra das duas escurece o vídeo.
    """
    x, longe = _corrida(p)
    colunas, linha = np.arange(LARGURA, dtype=np.float32), videos.px(LINHA_DO_ZIPER)
    atras = np.maximum(x - 26 - colunas, 0)
    atras = np.where(atras > 0, atras + 500 * longe, 0)
    abre = ((1 - np.exp(-(atras / 300) ** 1.25)) * (46 + 330 * min(max(0.0, x - 26) / LARGURA, 1.0))
            + (1 - np.exp(-(atras / 420) ** 1.1)) * longe * 1500).astype(np.float32)
    ladeira = np.clip(np.abs(np.gradient(abre)), 0, 1.4)
    yy, xx = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32)
    partes, tapa = [], np.zeros((ALTURA, LARGURA), np.float32)
    for cobre, lado in zip(cobres, (1, -1)):
        de = yy + lado * abre[None, :]
        cobre = cv2.remap(cobre, xx, de, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        # O tecido escurece na dobra, onde ele vira.
        escuro = 1 - 0.34 * ladeira[None, :] * np.exp(-np.abs(de - linha) / 210)
        partes.append(((xx, de), cobre[..., None], escuro[..., None]))
        tapa = np.maximum(tapa, cobre)
    sombra = cv2.GaussianBlur(cv2.resize(tapa, (LARGURA // 4, ALTURA // 4), interpolation=cv2.INTER_AREA), (0, 0), 9)
    return partes, (1 - 0.62 * np.clip(cv2.resize(sombra, (LARGURA, ALTURA)) * 1.25, 0, 1))[..., None]


def _com_o_ziper(imagem, panos, t, p, por_quadro, fechado=None):
    """
    O vídeo por baixo do tecido (panos, o de cima já com a frase): o cursor corre, e as duas partes se abrem atrás dele. fechado:
    o _o_tecido do zíper parado (p = 0), que é o mesmo em mais da metade dos quadros.
    """
    partes, sombra = fechado if fechado and p <= 0 else _o_tecido([cobre for _cor, cobre in panos], p)
    pronta = imagem.astype(np.float32) * sombra
    for (cor, _cobre), ((xx, de), cobre, escuro) in list(zip(panos, partes))[::-1]:
        cor = cv2.remap(cor, xx, de, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32) * escuro
        pronta = pronta * (1 - cobre) + cor * cobre
    pronta = np.clip(pronta, 0, 255).astype(np.uint8)
    x, linha = _corrida(p)[0], videos.px(LINHA_DO_ZIPER)
    if x < LARGURA + 120:
        # O puxador fica para trás na corrida e balança um pouco parado.
        anda = x - _corrida(max(0.0, p - por_quadro))[0]
        graus = -min(anda * 1.1, 52) if anda >= 1 else 6 * math.sin(t * 5)
        base.colar(pronta, _o_cursor(int(round(graus / 4)) * 4), x - 210, linha - 210)
    return pronta.astype(np.float32)


# --- A persiana ---

LAMINAS = 20                            # quantas, de cima a baixo da tela
FITAS = (112, 608)                      # as fitas que as prendem: o meio de cada uma
JUNTA = 9.0                             # a altura de cada lâmina recolhida


def _a_persiana(cor):
    """A persiana fechada, no tamanho do vídeo: as lâminas na cor do produto, com a luz de fora vazando entre elas, e as fitas."""
    tom, sorte = _tom_do_tecido(cor), np.random.default_rng(13)
    passo = ALTURA / LAMINAS
    x, y = np.arange(LARGURA, dtype=np.float32)[None, :], np.arange(ALTURA, dtype=np.float32)[:, None] + 0.5
    v = (y % passo) / passo                                 # de 0, no alto da lâmina, a 1
    # A lâmina é curva: a luz da sala bate na parte de cima dela e some na de baixo, que a seguinte cobre.
    luz = 0.60 + 0.52 * np.cos((v - 0.26) * 2.05)
    luz = luz + 0.30 * np.exp(-((v - 0.10) * passo / 5.0) ** 2) - 0.62 * np.exp(-((1 - v) * passo / 9.0) ** 2)
    risco = cv2.GaussianBlur(sorte.standard_normal((ALTURA, LARGURA)).astype(np.float32), (0, 0), sigmaX=70, sigmaY=0.9)
    luz = luz * (1 + 0.045 * risco / risco.std())
    da_lamina = sorte.uniform(0.95, 1.05, LAMINAS)[np.minimum((y / passo).astype(int), LAMINAS - 1)]
    foco = 0.62 + 0.52 * np.exp(-(((x / E - MEIO[0]) / 420) ** 2 + ((y / E - 520) / 560) ** 2))
    pano = tom * (luz * da_lamina * foco)[..., None] + (30 * np.clip(luz - 1.02, 0, 1) * foco)[..., None]
    # A luz de fora, um fio quente entre uma lâmina e a outra, mais forte no meio da janela.
    fio = np.exp(-(np.minimum(v, 1 - v) * passo / 1.5) ** 2) * (0.30 + 0.70 * np.exp(-((x / E - MEIO[0]) / 300) ** 2))
    pano = pano * (1 - 0.55 * fio[..., None]) + fio[..., None] * np.array([255, 214, 150], np.float32) * 0.78
    for meio in FITAS:
        longe = np.abs(x - E * meio)
        larga = 0.5 * videos.px(25)
        sombra = 0.40 * np.exp(-(np.clip(longe - larga, 0, None) / 10) ** 2)
        pano = pano * (1 - sombra[..., None])
        trama = 0.92 + 0.08 * np.sin(x * 1.3) * np.sin(y * 1.3)
        beira = 1 - 0.25 * np.exp(-((larga - longe) / 4) ** 2)
        fita = np.clip(larga - longe + 0.5, 0, 1)[..., None]
        da_fita = trama * beira * foco * (0.86 + 0.14 * np.cos((v - 0.3) * 4))
        pano = pano * (1 - fita) + np.minimum(tom * 0.60 + 10, 255) * da_fita[..., None] * fita
    return np.clip(pano, 0, 255).astype(np.uint8)


def _com_a_persiana(imagem, fechada, p):
    """O vídeo por trás da persiana (fechada, já com a frase): as lâminas viram, a luz entra entre elas, e ela sobe, juntando-as."""
    if p <= 0:
        return fechada.astype(np.float32)
    passo, junta = ALTURA / LAMINAS, E * JUNTA
    vira = base.suave(min(p / 0.46, 1.0))
    aberta = math.cos(math.radians(80) * vira)              # quanto se vê da altura de cada lâmina
    sobe = min(max((p - 0.34) / 0.62, 0.0), 1.0) ** 1.9
    pe = ALTURA + junta - (ALTURA + junta + 40) * sobe      # onde está a barra de baixo
    linhas = np.arange(ALTURA, dtype=np.float32) + 0.5
    de, cobre = np.zeros(ALTURA, np.float32), np.zeros(ALTURA, np.float32)
    for k in range(LAMINAS):
        no_lugar = (k + 0.5) * passo
        y = min(no_lugar, pe - (LAMINAS - k - 0.5) * junta)
        meia = max(0.5 * passo * aberta, 2.5)
        if y != no_lugar:
            meia = min(meia, max(junta * 0.62, 0.5 * passo * aberta * (1 - min(1.0, (no_lugar - y) / passo))))
        dentro = np.clip(meia - np.abs(linhas - y) + 0.5, 0, 1)
        ali = dentro > cobre
        de[ali] = ((k + 0.5) * passo + (linhas - y) / (2 * meia) * passo)[ali]
        cobre = np.maximum(cobre, dentro)
    de = np.clip(de, 0, ALTURA - 1.001)
    cima = de.astype(int)
    resto = (de - cima)[:, None, None]
    lamina = fechada[cima].astype(np.float32) * (1 - resto) + fechada[np.minimum(cima + 1, ALTURA - 1)].astype(np.float32) * resto
    # De lado, a lâmina escurece, e a luz de fora acende a beirada dela.
    quente = np.array([255, 216, 156], np.float32)
    lamina = lamina * (1 - 0.42 * vira) + quente * (0.16 * vira)
    sombra = cv2.GaussianBlur(cobre[:, None], (0, 0), 11)[:, 0]
    fora = imagem.astype(np.float32) * ((0.50 + 0.50 * base.suave(p * 1.35)) * (1 - 0.40 * sombra * (1 - 0.5 * sobe)))[:, None, None]
    # O clarão da janela, enquanto as lâminas viram.
    clarao = math.sin(math.pi * min(1.0, p / 0.62)) if p < 0.62 else 0.0
    fora = fora + quente * (0.13 * clarao)
    cobre = cobre[:, None, None]
    pronta = fora * (1 - cobre) + lamina * cobre
    # As fitas aparecem também nos vãos, até a barra de baixo.
    ate = int(min(max(pe, 0), ALTURA))
    for meio in FITAS:
        larga = videos.px(25)
        x0 = videos.px(meio) - larga // 2
        vao = (1 - cobre[:ate]) * 0.94
        pronta[:ate, x0:x0 + larga] = (pronta[:ate, x0:x0 + larga] * (1 - vao)
                                       + fechada[:ate, x0:x0 + larga].astype(np.float32) * (0.80 * vao))
    # A barra de baixo, na mesma cor.
    alta = videos.px(17)
    topo = int(round(pe))
    if topo < ALTURA and topo + alta > 0:
        v = (np.arange(alta, dtype=np.float32) + 0.5) / alta
        barra = fechada[int(passo * 0.35)][None].astype(np.float32) * (0.62 + 0.50 * np.cos((v - 0.25) * 2.4))[:, None, None]
        a, b = max(topo, 0), min(topo + alta, ALTURA)
        pronta[a:b] = barra[a - topo:b - topo]
        s0, s1 = b, min(b + 46, ALTURA)
        if s1 > s0:
            pronta[s0:s1] *= (1 - 0.45 * np.exp(-np.arange(s1 - s0, dtype=np.float32) / 15))[:, None, None]
    return pronta


# --- Os azulejos ---

LADO_DO_AZULEJO = 120                   # 6 colunas; as linhas, com a mesma sobra em cima e embaixo
A_VIRADA = 0.50                         # a parte da revelação que cada um leva para virar
DE_ONDE_VIRAM = (360, 560)              # os da frase viram primeiro, e a onda sai dali
FUNDURA_DO_AZULEJO = 0.22               # quanto a beirada que vem para a frente cresce


def _a_parede():
    """(o lado do azulejo, a altura em que a 1ª linha deles começa, quantas linhas), em px do vídeo."""
    lado = videos.px(LADO_DO_AZULEJO)
    alto = (ALTURA % lado - lado) / 2 if ALTURA % lado else 0.0
    return lado, alto, int(math.ceil((ALTURA - alto) / lado))


def _os_azulejos(cor):
    """A parede de azulejos, no tamanho do vídeo: o esmalte na cor do produto, com o desenho em ouro que quatro deles formam."""
    tom, sorte = _tom_do_tecido(cor), np.random.default_rng(17)
    lado, alto, _linhas = _a_parede()
    yy, xx = np.mgrid[0:ALTURA, 0:LARGURA].astype(np.float32) + 0.5
    i, j = np.floor(xx / lado).astype(int), np.floor((yy - alto) / lado).astype(int)
    u, v = xx - i * lado, yy - alto - j * lado              # px dentro do azulejo
    beira = np.minimum(np.minimum(u, lado - u), np.minimum(v, lado - v))
    de_cada = sorte.uniform(0.92, 1.07, (j.max() + 1, i.max() + 1)).astype(np.float32)[j, i]
    onda = _textura(sorte, 26)                              # o esmalte nunca é liso
    luz = de_cada * (0.86 + 0.05 * onda)
    luz = luz * (1.18 - 0.52 * np.hypot((xx / E - MEIO[0]) / 720, (yy / E - 470) / 1150))
    # O chanfro: claro em cima e à esquerda, escuro embaixo e à direita.
    chanfro = np.exp(-((beira - 7) / 5.0) ** 2)
    do_lado = np.where(np.minimum(u, v) <= np.minimum(lado - u, lado - v), 1.0, -1.0)
    luz = luz + 0.26 * chanfro * do_lado
    cor_ = tom * luz[..., None] + (46 * np.clip(luz - 0.98, 0, 1))[..., None]
    # O reflexo da janela no esmalte, atravessado.
    faixa = np.exp(-((((xx + 0.55 * yy) / E - 500) % 900 - 450) / 70) ** 2)
    cor_ = cor_ + (faixa * 13 * (beira > 9))[..., None]
    # O desenho: um quarto de volta em cada canto, que com os vizinhos fecha a roda, e a pinta no meio.
    raio = np.hypot(np.minimum(u, lado - u), np.minimum(v, lado - v))           # do canto mais perto
    traco = np.exp(-((raio - lado * 0.40) / 1.5) ** 2) + 0.7 * np.exp(-((raio - lado * 0.34) / 0.9) ** 2)
    pinta = np.clip(lado * 0.045 - (np.abs(u - lado / 2) + np.abs(v - lado / 2)) * 0.75, 0, 1)
    ouro = (np.clip(traco + pinta, 0, 1) * 0.50 * (beira > 5))[..., None]
    cor_ = cor_ * (1 - ouro) + _metal(0.56 + 0.22 * np.sin(xx / 190 + yy / 260)) * ouro
    rejunte = np.clip(3.4 - beira, 0, 1)[..., None]
    cor_ = cor_ * (1 - rejunte) + np.minimum(tom * 0.30 + 8, 255) * rejunte
    return np.clip(cor_, 0, 255).astype(np.uint8)


def _com_os_azulejos(imagem, parede, p):
    """O vídeo atrás dos azulejos (parede, já com a frase): cada um vira, em onda a partir da frase, e mostra o pedaço dele do vídeo."""
    if p <= 0:
        return parede.astype(np.float32)
    lado, alto, linhas = _a_parede()
    colunas = LARGURA // lado
    cx, cy = (np.arange(colunas) + 0.5) * lado, alto + (np.arange(linhas) + 0.5) * lado
    longe = np.hypot((cx[None, :] - E * DE_ONDE_VIRAM[0]) * 1.15, cy[:, None] - E * DE_ONDE_VIRAM[1])
    virou = np.clip((p - longe / longe.max() * (1 - A_VIRADA)) / A_VIRADA, 0, 1)
    pronta = np.empty((ALTURA, LARGURA, 3), np.float32)
    de_lado_a_lado = (np.arange(lado, dtype=np.float32) + 0.5 - lado / 2) / (lado / 2)
    grade_x, grade_y = np.meshgrid(de_lado_a_lado, de_lado_a_lado)
    fundo = parede[LARGURA // 2, LARGURA // 2].astype(np.float32) * 0.30            # a parede por trás deles
    for j in range(linhas):
        y0 = int(round(alto + j * lado))
        a, b = max(0, -y0), min(lado, ALTURA - y0)
        if b <= a:
            continue
        for i in range(colunas):
            x0, giro = i * lado, math.pi * base.suave(float(virou[j, i]))
            onde = (slice(y0 + a, y0 + b), slice(x0, x0 + lado))
            if giro <= 0:
                pronta[onde] = parede[onde]
                continue
            if giro >= math.pi - 1e-3:
                pronta[onde] = imagem[onde]
                continue
            c, s = math.cos(giro), math.sin(giro)
            # De que ponto do azulejo vem cada ponto da tela, com a beirada que vem para a frente um pouco maior. De perfil, nenhum.
            u = grade_x / (c + FUNDURA_DO_AZULEJO * grade_x * s) if abs(c) > 0.23 else np.full_like(grade_x, 9.0)
            v = grade_y * (1 - FUNDURA_DO_AZULEJO * u * s)
            cobre = np.clip((1 - np.abs(u)) * abs(c) * lado / 2 + 0.5, 0, 1) * np.clip((1 - np.abs(v)) * lado / 2 + 0.5, 0, 1)
            frente = c > 0
            de = parede if frente else imagem
            mx = (x0 + lado / 2 + (u if frente else -u) * lado / 2 - 0.5).astype(np.float32)
            my = (y0 + lado / 2 + v * lado / 2 - 0.5).astype(np.float32)
            face = cv2.remap(de, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            brilho = 0.42 * math.exp(-((giro - 2.25) / 0.30) ** 2) + 0.20 * math.exp(-((giro - 0.5) / 0.25) ** 2)
            face = face * (1 - 0.50 * s) + 255 * brilho * 0.35
            cobre = cobre[..., None]
            pronta[onde] = (fundo * (1 - cobre) + face * cobre)[a:b]
    return pronta


class Cena:
    def __init__(self, plano):
        self.cena, self.revela, self.duracao = plano["cena"], float(plano["revela"]), float(plano["duracao"])
        self.quadro = np.asarray(Image.open(plano["quadro"]).convert("RGB").resize((LARGURA, ALTURA)))
        self.tom, self.centro = _tom_da_cortina(plano.get("cor")), plano.get("centro") or (MEIO[0], 700)
        # A imagem no escuro, feita uma vez: a cada quadro, só a câmera chega perto dela.
        escura = ESCURIDAO.get(self.cena)
        self.no_escuro = _no_escuro(_na_menor(self.quadro), escura) if escura else None
        tampas = {CAIXA: _a_tampa, SEDA: _a_tampa, LIVRO: _capa_dura, ZIPER: _os_panos, PERSIANA: _a_persiana, AZULEJO: _os_azulejos}
        self.tampa = tampas[self.cena](plano.get("cor")) if self.cena in tampas else None
        self.fechado = _o_tecido([cobre for _cor, cobre in self.tampa], 0.0) if self.cena == ZIPER else None
        self.pano = tinta = None
        if self.cena in (TECIDO, LENCOL):
            # Na roupa clara, o pano claro e a frase no ouro fundo; na de cor, o pano na cor dela e a frase de sempre. O lençol que cobre o
            # móvel é sempre claro.
            puxado = self.cena == LENCOL
            cor = desenho_do_tecido.DO_LENCOL if puxado else plano.get("cor")
            claro = desenho_do_tecido.e_clara(cor)
            self.pano = desenho_do_tecido.Tecido(self.revela, claro, desenho_do_tecido.PUXADO if puxado else desenho_do_tecido.VENTO)
            tinta, tom = (NO_CLARO, desenho_do_tecido.tom_claro(cor)) if claro else (None, _tom_do_tecido(cor))
            self.tampa = np.full((ALTURA, LARGURA, 3), np.round(tom), np.uint8)
        if self.cena == GIZ:
            tinta = desenho_da_lousa.NA_LOUSA
        # No holofote, a frase sobe: o lugar dela no meio da tela é o do produto, que a luz vai achar. Na caixa e no livro, o do
        # selo dourado; no tecido, o do zíper; na viseira, o da estrada; na porta, o da maçaneta; na folhinha, o do calendário; no
        # cadarço, o do laço; no paletó, o do botão; na garagem, o do farol; no mostrador, ela vai no meio do anel; na câmera sem foco,
        # os cantos do leitor ficam em volta dela, acima da seta; na palmilha, ela vai na placa lisa; no ventilador, na frente da
        # grade, em cima da tampa do meio; na gaveta, acima do puxador; na geladeira, embaixo do desenho da
        # criança; no climatizador, nas aletas; e, na tábua, entre os legumes.
        meio = {HOLOFOTE: MEIO_NO_ALTO, CAIXA: MEIO_NA_CAIXA, SEDA: MEIO_NA_CAIXA, LIVRO: MEIO_NO_LIVRO, ZIPER: MEIO_NO_ZIPER,
                VISEIRA: MEIO_NA_VISEIRA, PORTA: MEIO_NA_PORTA, FOLHINHA: MEIO_NA_FOLHINHA, MOSTRADOR: MEIO_NO_MOSTRADOR,
                FOCO: MEIO_NO_FOCO, CADARCO: MEIO_NO_CADARCO, PALETO: MEIO_NO_PALETO,
                FAROL: MEIO_NO_FAROL, TECLADO: MEIO_NO_TECLADO, BUSCA: MEIO_NA_BUSCA,
                CONVERSA: MEIO_NA_CONVERSA, PALMILHA: desenho_da_palmilha.MEIO_DA_FRASE,
                VENTILADOR: desenho_do_ventilador.MEIO_DA_FRASE, GAVETA: desenho_da_gaveta.MEIO_DA_FRASE,
                GELADEIRA: desenho_da_geladeira.MEIO_DA_FRASE,
                CLIMATIZADOR: desenho_do_climatizador.MEIO_DA_FRASE, TABUA: desenho_da_tabua.MEIO_DA_FRASE}.get(self.cena, MEIO_DA_FRASE)
        larga = {LIVRO: LARGURA_NO_LIVRO, CADERNO: LARGURA_NO_LIVRO, PORTA: LARGURA_NA_PORTA, MOSTRADOR: LARGURA_NO_MOSTRADOR,
                 PALETO: LARGURA_NO_PALETO, CAMARIM: LARGURA_NO_CAMARIM, BUSCA: desenho_da_busca.LARGA_DO_TEXTO,
                 CONVERSA: desenho_da_conversa.LARGA_DO_TEXTO, PALMILHA: desenho_da_palmilha.LARGA_DO_TEXTO,
                 VENTILADOR: desenho_do_ventilador.LARGA_DO_TEXTO, GAVETA: desenho_da_gaveta.LARGA_DO_TEXTO,
                 GELADEIRA: desenho_da_geladeira.LARGA_DO_TEXTO,
                 CLIMATIZADOR: desenho_do_climatizador.LARGA_DO_TEXTO,
                 TABUA: desenho_da_tabua.LARGA_DO_TEXTO}.get(self.cena, LARGURA_DA_FRASE)
        # Na barra de busca, as linhas começam depois da lupa, com a miúda em cima da barra.
        na_barra = {"esquerda": desenho_da_busca.DO_TEXTO, "respiro": RESPIRO_NA_BUSCA,
                    "menores": desenho_da_busca.MENORES} if self.cena == BUSCA else {}
        partes = plano["frase"]
        if self.cena == PALMILHA:
            tinta, na_barra = NO_CLARO if desenho_da_palmilha.claro(plano.get("cor")) else None, {"menores": desenho_da_palmilha.MENORES}
        if self.cena == CONVERSA:
            # O balão abraça o texto e encosta na direita: a frase é medida antes de ir para o lugar dela.
            partes, na_barra = cena_da_frase.no_balao(partes), {"esquerda": 0, "menores": desenho_da_conversa.MENORES}
            medida = Frase(partes, self.revela, meio, larga, tinta, **na_barra)
            na_barra["esquerda"] = (desenho_da_conversa.DIREITA - desenho_da_conversa.FOLGA_DOS_LADOS
                                    - max(linha["larga"] for linha in medida.digitadas))
        self.frase = Frase(partes, self.revela, meio, larga, tinta, **na_barra)
        sobe = self.frase.sobre_a_seta(plano.get("seta"))
        if sobe:
            self.frase = Frase(partes, self.revela, meio - sobe, larga, tinta, **na_barra)
        self.fogos = desenho_dos_fogos.Fogos(self.revela, E * self.frase.de, E * self.frase.ate) if self.cena == FOGOS else None
        self.onda = desenho_da_onda.Onda(self.revela) if self.cena == ONDA else None
        self.viseira = desenho_da_viseira.Viseira(self.revela, self.quadro) if self.cena == VISEIRA else None
        self.porta = desenho_da_porta.Porta(self.revela, desenho_da_porta.tom_da_porta(plano.get("cor"))) if self.cena == PORTA else None
        self.nuvens = desenho_das_nuvens.Nuvens(self.revela) if self.cena == NUVENS else None
        self.folhinha = desenho_da_folhinha.Folhinha(self.revela, self.frase.ate, plano.get("cor")) if self.cena == FOLHINHA else None
        self.mostrador = desenho_do_mostrador.Mostrador(self.revela, self.quadro, plano.get("cor"), plano.get("centro")) \
            if self.cena == MOSTRADOR else None
        self.foco = desenho_do_foco.Foco(self.revela, self.quadro, self.frase.de, self.frase.ate, plano.get("centro")) \
            if self.cena == FOCO else None
        self.cadarco = desenho_do_cadarco.Cadarco(self.revela) if self.cena == CADARCO else None
        self.paleto = desenho_do_paleto.Paleto(self.revela, plano.get("cor")) if self.cena == PALETO else None
        self.seda = desenho_da_seda.Seda(self.revela) if self.cena == SEDA else None
        self.vapor = desenho_do_vapor.Vapor(self.revela) if self.cena == VAPOR else None
        self.plastico = desenho_do_plastico.Plastico(self.revela) if self.cena == PLASTICO else None
        self.farol = desenho_do_farol.Farol(self.revela, bool(plano.get("carro"))) if self.cena == FAROL else None
        self.camarim = desenho_do_camarim.Camarim(self.revela, plano.get("cor")) if self.cena == CAMARIM else None
        self.agua = desenho_da_agua.Agua(self.revela, bool(plano.get("piscina"))) if self.cena == AGUA else None
        self.palmilha = desenho_da_palmilha.Palmilha(self.revela, plano.get("cor"), bool(plano.get("dedo"))) \
            if self.cena == PALMILHA else None
        self.ventilador = desenho_do_ventilador.Ventilador(self.revela, plano.get("cor")) if self.cena == VENTILADOR else None
        self.gaveta = desenho_da_gaveta.Gaveta(self.revela, plano.get("cor")) if self.cena == GAVETA else None
        self.geladeira = desenho_da_geladeira.Geladeira(self.revela, plano.get("cor")) if self.cena == GELADEIRA else None
        self.climatizador = desenho_do_climatizador.Climatizador(self.revela, plano.get("cor"), not plano.get("so_de_ar")) \
            if self.cena == CLIMATIZADOR else None
        self.tabua = desenho_da_tabua.Tabua(self.revela, plano.get("cor")) if self.cena == TABUA else None
        self.caderno = desenho_do_caderno.Caderno(self.revela, desenho_do_caderno.tom_da_capa(plano.get("cor"))) \
            if self.cena == CADERNO else None
        # O giz, o teclado e a barra de busca escrevem a frase já pronta, antes do brilho que passa por ela nas outras.
        def inteira(quadro):
            self.frase.no_quadro(quadro, self.revela - 0.5, fica=True, inteira=True)
        self.lousa = desenho_da_lousa.Lousa(self.revela, inteira) if self.cena == GIZ else None
        self.teclado = desenho_do_teclado.Teclado(self.revela, self.frase, plano["frase"], inteira) if self.cena == TECLADO else None
        self.busca = (desenho_da_busca.Busca(self.revela, self.frase, plano["frase"], inteira, plano.get("cor"))
                      if self.cena == BUSCA else None)
        self.conversa = desenho_da_conversa.Conversa(self.revela, self.frase, inteira, plano.get("cor")) if self.cena == CONVERSA else None

    def _atras_da_frase(self, t):
        """Por linha da tela menor, quanto do galão da cortina se apaga atrás das letras, com as pontas macias."""
        y = np.arange(MENOR[1], dtype=np.float32)
        dentro = np.clip((y - self.frase.de + 34) / 40, 0, 1) * np.clip((self.frase.ate + 34 - y) / 40, 0, 1)
        return 0.92 * dentro * self.frase.a_vista(t)

    def no_tempo(self, t):
        p = min(max((t - self.revela) / REVELACAO[self.cena], 0.0), 1.0)
        # A câmera chega perto devagar e termina a volta junto com a revelação.
        longe = CAMERA_LONGE[self.cena] - 1
        perto = 1 + longe * (0.55 + 0.45 * base.suave(t / self.revela)) * (1 - base.suave((t - self.revela) / (self.duracao - self.revela)))
        imagem = base.aproximar(self.quadro, perto)
        if p >= 1:
            pronta = imagem.astype(np.float32)
        elif self.cena == LUZ:
            luz = _luz_no_tempo(p)
            pronta = _aumentada(self.no_escuro, perto) * max(0.0, 1 - luz) + imagem.astype(np.float32) * min(1.0, luz)
            if luz > 1:
                pronta = base.mais_claro(pronta, 1 + 1.5 * (luz - 1))
        elif self.cena == CORTINA:
            pronta = _com_a_cortina(imagem, t, base.suave(p), self.tom, self._atras_da_frase(t))
        elif self.cena == EMBACADO:
            pronta = _embacada(imagem, p)
        elif self.cena == HOLOFOTE:
            pronta = _no_holofote(imagem, _aumentada(self.no_escuro, perto, na_menor=True), t, self.revela, p, self.centro)
        elif self.cena == CAIXA:
            # A frase vai impressa na aba de cima e se abre com ela.
            tampa = self.tampa.copy()
            self.frase.no_quadro(tampa, t, fica=True)
            pronta = _com_a_caixa(imagem, tampa, p)
        elif self.cena == LIVRO:
            # A frase vai gravada na capa, no meio dela, que a lombada empurra para a direita.
            desvio = round(E * LOMBADA / 2)
            capa = np.roll(self.tampa, -desvio, axis=1)
            self.frase.no_quadro(capa, t, fica=True)
            pronta = _com_o_livro(imagem, np.roll(capa, desvio, axis=1), p)
        elif self.cena == ZIPER:
            # A frase vai bordada na parte de cima do tecido e sobe com ela.
            (cima, cobre), de_baixo = self.tampa
            cima = cima.copy()
            self.frase.no_quadro(cima, t, fica=True)
            pronta = _com_o_ziper(imagem, ((cima, cobre), de_baixo), t, p, 1 / QUADROS / REVELACAO[ZIPER], self.fechado)
        elif self.cena in (PERSIANA, AZULEJO):
            # A frase vai pintada nos azulejos e vira com eles; na persiana, some enquanto as lâminas viram.
            tampa = self.tampa.copy()
            self.frase.no_quadro(tampa, t, fica=self.cena == AZULEJO)
            pronta = (_com_a_persiana if self.cena == PERSIANA else _com_os_azulejos)(imagem, tampa, p)
        elif self.cena in (TECIDO, LENCOL):
            # A frase vai bordada no pano, balança com ele e vai embora na rajada; no lençol, ela franze na mão que o puxa.
            estampa = self.tampa.copy()
            self.frase.no_quadro(estampa, t, fica=True)
            pronta = self.pano.na_brisa(estampa, t) if p <= 0 else self.pano.no_voo(imagem, estampa, t)
        elif self.cena == FOGOS:
            pronta = self.fogos.no_ceu(t) if p <= 0 else self.fogos.no_video(imagem, t)
        elif self.cena == ONDA:
            # A frase vai escrita na areia, e a onda a leva.
            pronta = self.onda.no_tempo(imagem, lambda areia: self.frase.no_quadro(areia, t, fica=True), t)
        elif self.cena == VISEIRA:
            # A frase vai colada na viseira e sobe com ela.
            pronta = self.viseira.no_tempo(imagem, lambda vidro: self.frase.no_quadro(vidro, t, fica=True), t)
        elif self.cena in (GIZ, TECLADO, BUSCA, CONVERSA):
            pronta = (self.lousa or self.teclado or self.busca or self.conversa).no_tempo(imagem, t)
        elif self.cena == PORTA:
            # A frase vai pintada na porta e gira com ela.
            pronta = self.porta.no_tempo(imagem, lambda folha: self.frase.no_quadro(folha, min(t, self.revela), fica=True), t)
        elif self.cena == CADERNO:
            # A frase vai impressa na capa e gira com ela.
            pronta = self.caderno.no_tempo(imagem, lambda capa: self.frase.no_quadro(capa, min(t, self.revela), fica=True), t)
        elif self.cena == NUVENS:
            # A frase vai no céu, atrás das nuvens, e a névoa a cobre.
            pronta = self.nuvens.no_tempo(imagem, lambda ceu: self.frase.no_quadro(ceu, t, fica=True), t)
        elif self.cena == FOLHINHA:
            # A frase vai na parede, em cima do calendário, e passa da tela quando a câmera entra nele.
            pronta = self.folhinha.no_tempo(imagem, lambda parede: self.frase.no_quadro(parede, t, fica=True), t)
        elif self.cena == MOSTRADOR:
            # A frase vai no meio do mostrador, e o ponteiro a troca pelo vídeo.
            pronta = self.mostrador.no_tempo(imagem, lambda fundo: self.frase.no_quadro(fundo, min(t, self.revela), fica=True), t)
        elif self.cena == FOCO:
            # A frase vai entre os cantos do leitor e some quando a câmera acha o foco.
            pronta = self.foco.no_tempo(imagem, lambda fora: self.frase.no_quadro(fora, min(t, self.revela), fica=True), t)
        elif self.cena == CADARCO:
            # A frase vai em cima do laço e some enquanto as pontas são puxadas.
            escuro = _aumentada(self.no_escuro, perto)
            pronta = self.cadarco.no_tempo(imagem, escuro, lambda fundo: self.frase.no_quadro(fundo, min(t, self.revela), fica=True), t)
        elif self.cena == PALETO:
            # A frase vai no forro, dentro da gola, e some quando as abas se soltam.
            pronta = self.paleto.no_tempo(imagem, lambda forro: self.frase.no_quadro(forro, min(t, self.revela), fica=True), t)
        elif self.cena == SEDA:
            # A frase vai na tampa da caixa, e o papel de seda, por cima do vídeo, que só aparece com ela aberta.
            da_caixa = self.seda.da_caixa(t)
            pronta = self.seda.no_tempo(imagem, t) if da_caixa > 0 else imagem
            if da_caixa < 1:
                tampa = self.tampa.copy()
                self.frase.no_quadro(tampa, t, fica=True)
                pronta = _com_a_caixa(pronta, tampa, da_caixa)
        elif self.cena in (VAPOR, PLASTICO, FAROL, CAMARIM, AGUA, PALMILHA, VENTILADOR, GAVETA, GELADEIRA,
                           CLIMATIZADOR, TABUA):
            # A frase vai no vidro, e a mão a limpa junto com o vapor; no plástico, a lâmina a corta com ele; na garagem, a luz do farol
            # a cobre; no espelho, a imagem toma o lugar dela; na água, ela boia, e o anel da gota a leva; na palmilha, sai andando com ela;
            # no ventilador, o vento leva as letras, uma a uma; na gaveta, ela vai com a frente dela; na geladeira, com a porta; no
            # climatizador, com as aletas; e, na tábua, a faca passa por cima dela.
            por_cima = self.vapor or self.plastico or self.farol or self.camarim or self.agua or self.palmilha or self.ventilador \
                or self.gaveta or self.geladeira or self.climatizador or self.tabua
            pronta = por_cima.no_tempo(imagem, lambda onde: self.frase.no_quadro(onde, min(t, self.revela), fica=True), t)
        else:
            tapa = np.clip(_aumentada(self.no_escuro, perto), 0, 255).astype(np.uint8)
            self.frase.no_quadro(tapa, t, fica=True)
            pronta = _cortada(imagem, tapa, t, self.revela)
        quadro = np.clip(pronta, 0, 255).astype(np.uint8)
        if self.cena in (LUZ, CORTINA, EMBACADO, HOLOFOTE, FOGOS):          # nas outras, ela faz parte do que tampa o vídeo
            self.frase.no_quadro(quadro, t)
        return quadro


# Os quadros em que a tela se abre custam várias vezes os da tela parada: em pedaços curtos, os núcleos os dividem.
PARTES, PEDACOS = 4, 8
_prontas = {}


def _os_quadros(plano, de, ate):
    cena = _prontas.get("cena") or Cena(plano)
    for k in range(de, ate):
        yield cena.no_tempo(k / QUADROS)


def desenhar(plano, destino):
    """A cena inteira em destino, sem som, em pedaços ao mesmo tempo. Devolve quantos quadros."""
    # Um núcleo só no preparo: os pedaços nascem deste processo, e as threads do OpenCV não passam para eles.
    cv2.setNumThreads(1)
    _prontas["cena"] = Cena(plano)      # preparada uma vez, para todos os pedaços
    try:
        return base.em_pedacos(_os_quadros, plano, max(2, round(plano["duracao"] * QUADROS)), destino, PARTES, PEDACOS)
    finally:
        _prontas.clear()


def main(argumentos):
    if len(argumentos) < 2:
        print(__doc__)
        return 2
    with open(argumentos[0], encoding="utf-8") as arquivo:
        plano = json.load(arquivo)
    if len(argumentos) > 2:
        os.makedirs(argumentos[1], exist_ok=True)
        cena = Cena(plano)
        for t in map(float, argumentos[2:]):
            Image.fromarray(cena.no_tempo(t)).save(os.path.join(argumentos[1], f"q_{t:05.2f}.png"))
    else:
        desenhar(plano, argumentos[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
