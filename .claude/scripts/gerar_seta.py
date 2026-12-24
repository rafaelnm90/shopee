"""
A seta vermelha dos vídeos da Shopee Vídeo (midia/seta_vermelha.apng), no lugar da mãozinha amarela (escolha
do Rafael, 05/12/2026, P365 1: DECISOES.md, Shopee Vídeo): o cartão do produto é desenhado pelo app por cima
do vídeo, no tamanho e no lugar de cada celular, e a mãozinha que tocava a borda dele ficava atrás do cartão
em outros celulares. A seta não encosta no cartão: fica num lugar seguro, acima de onde ele aparece em
qualquer tela, e pulsa para baixo, apontando para ele, com "TOQUE NO PRODUTO" numa caixa vermelha em cima.
Vermelho bem chamativo (o pedido do Rafael), com o contorno branco e a sombra leve (P127). O quadro tem o
TAMANHO_DA_SETA do edicao_video.py, com a margem transparente (MARGEM_DA_SETA) para o contorno e a sombra.
Ferramenta do Claude, fora dos robôs: roda só para refazer ou mudar a seta.

    python3 .claude/scripts/gerar_seta.py midia
"""
import math
import os
import sys

import matplotlib
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTE = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf")
QUADRO = (202, 160)              # o TAMANHO_DA_SETA do edicao_video.py
MARGEM = 10                      # o MARGEM_DA_SETA do edicao_video.py
VERMELHO = (232, 12, 20, 255)    # o vermelho bem chamativo do pedido do Rafael
BRANCO = (255, 255, 255, 255)
TEXTO = ("TOQUE NO", "PRODUTO")
LETRA = 23
CAIXA = (26, 14, 176, 76)        # a caixa do texto no quadro (x1, y1, x2, y2), com o CONTORNO dentro da MARGEM
RAIO = 12
CONTORNO = 3                     # o branco em volta da caixa e da seta
TOPO_DA_SETA = 83                # a seta parada, logo abaixo da caixa
LARGURA_DA_HASTE, ALTURA_DA_HASTE = 22, 22
LARGURA_DA_PONTA, ALTURA_DA_PONTA = 56, 28
DESCIDA = 12                     # quanto a seta desce a cada volta
QUADROS_POR_SEGUNDO = 25
QUADROS_POR_VOLTA = 25           # uma volta por segundo


def seta(descida):
    """A seta para baixo (a haste e a ponta), com o topo em TOPO_DA_SETA + descida, no meio do quadro."""
    meio, topo = QUADRO[0] / 2, TOPO_DA_SETA + descida
    haste = LARGURA_DA_HASTE / 2
    return [(meio - haste, topo), (meio + haste, topo), (meio + haste, topo + ALTURA_DA_HASTE),
            (meio + LARGURA_DA_PONTA / 2, topo + ALTURA_DA_HASTE),
            (meio, topo + ALTURA_DA_HASTE + ALTURA_DA_PONTA),
            (meio - LARGURA_DA_PONTA / 2, topo + ALTURA_DA_HASTE), (meio - haste, topo + ALTURA_DA_HASTE)]


def desenho(descida, cor_da_caixa, cor_da_seta, grossura=0):
    """A caixa e a seta numa camada, cheias da cor dada, crescidas de `grossura` px (o contorno)."""
    camada = Image.new("RGBA", QUADRO, (0, 0, 0, 0))
    pincel = ImageDraw.Draw(camada)
    x1, y1, x2, y2 = CAIXA
    pincel.rounded_rectangle((x1 - grossura, y1 - grossura, x2 + grossura, y2 + grossura), RAIO + grossura,
                             fill=cor_da_caixa)
    pincel.polygon(seta(descida), fill=cor_da_seta)
    if grossura:
        alfa = camada.getchannel("A").filter(ImageFilter.MaxFilter(grossura * 2 + 1))
        camada = Image.new("RGBA", QUADRO, cor_da_seta[:3] + (0,))
        camada.putalpha(alfa)
    return camada


def quadro(n):
    """Um quadro da volta: a seta desce DESCIDA px e volta, devagar nas pontas (o cosseno)."""
    descida = round(DESCIDA * (1 - math.cos(2 * math.pi * n / QUADROS_POR_VOLTA)) / 2)
    tela = Image.new("RGBA", QUADRO, (0, 0, 0, 0))
    sombra = desenho(descida, (0, 0, 0, 255), (0, 0, 0, 255), CONTORNO)
    sombra.putalpha(sombra.getchannel("A").point(lambda v: v * 90 // 255))
    tela.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(2.5)), (2, 3))
    tela.alpha_composite(desenho(descida, BRANCO, BRANCO, CONTORNO))
    tela.alpha_composite(desenho(descida, VERMELHO, VERMELHO))
    pincel = ImageDraw.Draw(tela)
    fonte = ImageFont.truetype(FONTE, LETRA)
    x1, y1, x2, y2 = CAIXA
    altura_da_linha = (y2 - y1) / len(TEXTO)
    for i, linha in enumerate(TEXTO):
        meio = ((x1 + x2) / 2, y1 + altura_da_linha * (i + 0.5))
        pincel.text(meio, linha, font=fonte, fill=BRANCO, anchor="mm")
    # A margem fica transparente: o contorno e a sombra cabem dentro dela.
    limpa = Image.new("L", QUADRO, 0)
    ImageDraw.Draw(limpa).rectangle((MARGEM, MARGEM, QUADRO[0] - MARGEM - 1, QUADRO[1] - MARGEM - 1), fill=255)
    tela.putalpha(Image.composite(tela.getchannel("A"), Image.new("L", QUADRO, 0), limpa))
    return tela


def main(pasta):
    lista = [quadro(n) for n in range(QUADROS_POR_VOLTA)]
    destino = os.path.join(pasta, "seta_vermelha.apng")
    lista[0].save(destino, format="PNG", save_all=True, append_images=lista[1:],
                  duration=1000 // QUADROS_POR_SEGUNDO, loop=0, disposal=1, blend=0, optimize=True)
    print(destino, os.path.getsize(destino))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "midia")
