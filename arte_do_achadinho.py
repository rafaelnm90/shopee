"""
A foto do Achadinho com o preço: a foto do anúncio inteira e, embaixo dela, sem cobrir nada, uma faixa escura com o preço
de agora, o de antes riscado e o desconto. Quem passa pela conversa vê o preço antes de ler o texto, e a faixa, sempre igual,
faz a oferta ser reconhecida de longe.

Usado pelo bot_mestre no garimpo dos Achadinhos (por_o_preco_na_foto). Os números vêm prontos dele, da API da Shopee:
nada aqui é calculado nem escrito por IA. Decisão do Claude pela P449 1: DECISOES.md, Grupo Público e Achadinhos.
"""

import io
import os

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

import edicao_video

PASTA = os.path.dirname(os.path.abspath(__file__))
FONTES = {"forte": "Inter-ExtraBold.ttf", "media": "Inter-SemiBold.ttf"}
LADO, FAIXA, MARGEM = 1080, 236, 44             # px: a foto é um quadrado, e a faixa fica embaixo dela
FUNDO_DA_FAIXA, COR_DO_PRECO, COR_DE_ANTES = (24, 24, 27), (255, 214, 10), (200, 200, 205)
MAIOR_PRECO, MENOR_PRECO = 128, 72              # o tamanho da letra do preço, que diminui para o de muitos números caber
QUASE_QUADRADA = 0.12                           # a foto até 12% fora do quadrado enche ele, perdendo um fio
BORDA_LISA = 14                                 # o quanto as bordas da foto variam (0 a 255) quando o fundo dela é liso
DESCONTO_NA_FAIXA = 5                           # %: abaixo disso, o desconto não aparece, como no texto do post
QUALIDADE = 90


def _fonte(peso, tamanho):
    return ImageFont.truetype(os.path.join(PASTA, "midia", FONTES[peso]), tamanho)


def _fundo(foto):
    """O que enche o quadrado em volta da foto que não é quadrada: a cor do fundo liso dela ou ela mesma, desfocada."""
    fio = max(1, min(foto.size) // 50)
    lados = [(0, 0, foto.width, fio), (0, foto.height - fio, foto.width, foto.height), (0, 0, fio, foto.height),
             (foto.width - fio, 0, foto.width, foto.height)]
    medidas = [ImageStat.Stat(foto.crop(lado)) for lado in lados]
    cores = [tuple(round(canal) for canal in medida.mean) for medida in medidas]
    if (max(max(medida.stddev) for medida in medidas) <= BORDA_LISA
            and max(max(canal) - min(canal) for canal in zip(*cores)) <= BORDA_LISA):
        return Image.new("RGB", (LADO, LADO), tuple(round(sum(canal) / len(canal)) for canal in zip(*cores)))
    pequena = ImageOps.fit(foto, (LADO // 8, LADO // 8), Image.LANCZOS).filter(ImageFilter.GaussianBlur(6))
    return ImageEnhance.Brightness(pequena.resize((LADO, LADO), Image.BICUBIC)).enhance(0.82)


def _quadrado(foto):
    if abs(foto.width / foto.height - 1) <= QUASE_QUADRADA:
        return ImageOps.fit(foto, (LADO, LADO), Image.LANCZOS)
    quadro, inteira = _fundo(foto), ImageOps.contain(foto, (LADO, LADO), Image.LANCZOS)
    quadro.paste(inteira, ((LADO - inteira.width) // 2, (LADO - inteira.height) // 2))
    return quadro


def montar(foto, preco, antes="", desconto=0, varios_precos=False):
    """
    A foto do anúncio (bytes) com a faixa do preço, em JPEG (bytes). preco e antes: já escritos ("R$ 29,90"); sem o
    antes, a linha de cima da faixa não aparece; varios_precos: o preço muda com a cor ou o tamanho, e a linha de cima diz
    "a partir de". Levanta o erro da foto que não abre: quem chama manda a foto como veio.
    """
    aberta = ImageOps.exif_transpose(Image.open(io.BytesIO(edicao_video.sem_faixas_brancas(foto)))).convert("RGB")
    arte = Image.new("RGB", (LADO, LADO + FAIXA), FUNDO_DA_FAIXA)
    arte.paste(_quadrado(aberta), (0, 0))
    desenho = ImageDraw.Draw(arte)
    livre = LADO - MARGEM
    if int(desconto or 0) >= DESCONTO_NA_FAIXA:
        texto, fonte = f"-{int(desconto)}%", _fonte("forte", 84)
        esquerda = livre - fonte.getlength(texto) - 68
        desenho.rounded_rectangle((esquerda, LADO + 54, livre, LADO + FAIXA - 54), radius=28, fill=COR_DO_PRECO)
        desenho.text(((esquerda + livre) / 2, LADO + FAIXA / 2), texto, font=fonte, fill=FUNDO_DA_FAIXA, anchor="mm")
        livre = esquerda - 24
    media = _fonte("media", 40)
    if varios_precos or antes:
        inicio = "a partir de" if varios_precos else "de "
        desenho.text((MARGEM, LADO + 22), inicio, font=media, fill=COR_DE_ANTES)
        if not varios_precos:
            x = MARGEM + media.getlength(inicio)
            desenho.text((x, LADO + 22), antes, font=media, fill=COR_DE_ANTES)
            desenho.line((x - 3, LADO + 49, x + media.getlength(antes) + 3, LADO + 49), fill=COR_DE_ANTES, width=4)
    cifrao, numero, embaixo = _fonte("forte", 58), preco.replace("R$", "").strip(), LADO + FAIXA - 46
    x = MARGEM + cifrao.getlength("R$") + 16
    tamanho = next((t for t in range(MAIOR_PRECO, MENOR_PRECO, -4) if x + _fonte("forte", t).getlength(numero) <= livre),
                   MENOR_PRECO)
    desenho.text((MARGEM, embaixo), "R$", font=cifrao, fill=COR_DO_PRECO, anchor="ls")
    desenho.text((x, embaixo), numero, font=_fonte("forte", tamanho), fill=COR_DO_PRECO, anchor="ls")
    saida = io.BytesIO()
    arte.save(saida, "JPEG", quality=QUALIDADE, optimize=True)
    return saida.getvalue()
