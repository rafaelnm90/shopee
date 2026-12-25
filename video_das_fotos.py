"""
O vídeo feito com a foto do anúncio, para o produto que paga bem e não tem vídeo pronto nos grupos.

As lojas das Ofertas Exclusivas pagam uma comissão maior ao Rafael, e quase nenhum produto delas aparece em vídeo nos grupos
dele. Aqui, o servidor junta a foto do anúncio de cada um num caso (casos_robo), que o Claude abre para fazer o vídeo dele.

No registro e no log, só contagens. Uso: python3 video_das_fotos.py fotos (pelo video_ia.yml).
Pedido do Rafael (25/12/2026): DECISOES.md, Shopee Vídeo.
"""
import asyncio
import json
import logging
import os
import sys

import casos_robo
import ofertas_exclusivas
import postador_shopee_video as ps

logger = logging.getLogger("Video_das_Fotos")


def _foto(endereco):
    try:
        return ps.baixar_foto(endereco)
    except Exception as erro:
        logger.warning(f"⚠️ [Vídeo das Fotos] A foto de um anúncio não baixou: {type(erro).__name__}")
        return None


def fotos_para_o_claude():
    """
    Guarda num caso os produtos das Ofertas Exclusivas (produtos.json) e a foto do anúncio de cada um (foto_NN.jpg, na mesma
    ordem). Devolve (quantos produtos, quantas fotos).
    """
    produtos = asyncio.run(ofertas_exclusivas.produtos_para_a_busca())
    if not produtos:
        return 0, 0
    pasta = casos_robo.guardar(None, "fotos dos anuncios", "amostra", "as fotos dos produtos sem vídeo, para o Claude")
    if not pasta:
        return len(produtos), 0
    fotos = 0
    for numero, produto in enumerate(produtos, 1):
        foto = _foto(produto["imagem"])
        if foto:
            fotos += 1
            with open(os.path.join(pasta, f"foto_{numero:02d}.jpg"), "wb") as arquivo:
                arquivo.write(foto)
    with open(os.path.join(pasta, "produtos.json"), "w", encoding="utf-8") as arquivo:
        json.dump(produtos, arquivo, ensure_ascii=False, indent=1)
    return len(produtos), fotos


def main(argumentos):
    if argumentos != ["fotos"]:
        print(__doc__)
        return 2
    logging.disable(logging.CRITICAL)
    try:
        produtos, fotos = fotos_para_o_claude()
        print(f"Vídeo das fotos: {produtos} produto(s) das Ofertas Exclusivas, {fotos} foto(s) nos casos, para o Claude")
        return 0
    except Exception as erro:
        print(f"Vídeo das fotos: erro inesperado ({type(erro).__name__})")
        return 1
    finally:
        logging.disable(logging.NOTSET)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
