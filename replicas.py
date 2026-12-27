"""
A réplica: o produto que mostra o logo de uma marca conhecida num anúncio que não diz a marca.

Quem vende cópia tira a marca do nome do anúncio, para a busca da Shopee não achar, e deixa o logo no produto. A Shopee pune o vídeo do
produto falsificado (Contrafeito), e quem compra pelo vídeo do Rafael recebe a cópia: em 10/12/2026, uma compradora escreveu isso num vídeo
dele. Decisão do Claude (26/12/2026, P449 1): DECISOES.md, Shopee Vídeo.

A sonda (python3 replicas.py sonda TEXTO_CIFRADO, pelo video_ia.yml com replicas-sonda) procura, pela API de afiliado, quem vende um produto
e os anúncios da mesma busca, com o tipo de cada loja, e guarda a lista num caso cifrado; o log diz só contagens.
"""
import asyncio
import json
import os
import sys

import api_shopee
import registro_privado

# O tipo da loja na API de afiliado: a oficial da marca (Shopee Mall) e as indicadas pela Shopee.
OFICIAL, INDICADA, INDICADA_MAIS = 1, 2, 4
CAMPOS = f"{api_shopee.CAMPOS_DA_OFERTA} {api_shopee.CAMPOS_DA_LOJA} shopType"


def loja_oficial(oferta):
    """O anúncio é da loja oficial da marca?"""
    tipos = (oferta or {}).get("shopType")
    return OFICIAL in (tipos if isinstance(tipos, list) else [tipos])


async def _da_busca(busca, ordem):
    dados = await api_shopee._consultar(f"query {{ productOfferV2(keyword: {json.dumps(busca, ensure_ascii=False)}, sortType: {ordem}, "
                                        f"limit: {api_shopee.OFERTAS_POR_PAGINA}) {{ nodes {{ {CAMPOS} }} }} }}")
    return None if dados is None else (dados.get("productOfferV2") or {}).get("nodes") or []


async def _sondar(pedido):
    """O anúncio pedido, os da busca (por relevância e por vendidos) e as lojas com o nome da marca, com o que a API diz de cada um."""
    achado = {"campos": await api_shopee._consultar('query { __type(name: "ProductOfferV2") { fields { name } } }')}
    respondeu, achado["anuncio"] = await api_shopee._consultar_um_produto(None, pedido["item"], CAMPOS)
    achado["respondeu"] = respondeu
    for ordem in (1, 2):
        achado[f"busca_{ordem}"] = await _da_busca(pedido["busca"], ordem)
    achado["lojas"] = await api_shopee._consultar(f"query {{ shopOfferV2(keyword: {json.dumps(pedido['marca'], ensure_ascii=False)}, limit: 20) "
                                                  "{ nodes { shopId shopName shopType commissionRate ratingStar } } }")
    return achado


def sonda(cifrado):
    import casos_robo
    pedido = json.loads(registro_privado.abrir(cifrado, registro_privado.chave().decode("ascii")))
    achado = asyncio.run(_sondar(pedido))
    buscas = [oferta for ordem in (1, 2) for oferta in achado[f"busca_{ordem}"] or []]
    print(f"Anúncio: {'achado' if achado['anuncio'] else 'não achado'}; na busca: {len(buscas)}, de loja oficial: {sum(map(loja_oficial, buscas))}")
    pasta = casos_robo.guardar(None, "replicas", "sonda", "quem vende o produto, para o Claude ver")
    if pasta:
        with open(os.path.join(pasta, "achado.json"), "w", encoding="utf-8") as arquivo:
            json.dump(achado, arquivo, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "sonda":
        print(__doc__)
        sys.exit(2)
    sys.exit(sonda(sys.argv[2]))
