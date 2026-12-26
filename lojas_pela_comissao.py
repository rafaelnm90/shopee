"""
As lojas que mais pagam de comissão entre todas as da Shopee, pela lista que a API de afiliado dá (no site do afiliado, Oferta → Oferta
de loja, em ordem da comissão). Num vídeo da Shopee Vídeo, a comissão é 1,5% mais a extra do vendedor: a loja que dá uma extra grande
paga, numa venda, várias vezes o que as outras pagam.

Por enquanto, só a medição (sonda), pela aula que mostrou essa lista (26/12/2026): quantas dessas lojas têm anúncio bom, como na escolha
do robô (nota, vendidos e o mínimo por venda), e quanto cada um paga. No log, só contagens; a lista vai num caso cifrado (casos_robo),
para o Claude olhar os produtos antes de o robô os usar.

    python3 lojas_pela_comissao.py sonda
"""
import asyncio
import json
import os
import sys

import api_shopee

PAGINAS, LOJAS_OLHADAS, POR_LOJA = 4, 120, 3
FAIXAS = ((5, "de R$ 2 a R$ 5"), (10, "de R$ 5 a R$ 10"), (20, "de R$ 10 a R$ 20"), (float("inf"), "acima de R$ 20"))


async def anuncios_bons(loja, por_loja=POR_LOJA):
    """
    Os anúncios da loja que servem para um vídeo, até por_loja, do que mais vale para o que menos: [{"id", "nome", "loja", "porcento",
    "valor", "preco", "nota", "vendas", "imagem", "link"}].
    """
    import robo_shopee_video as robo    # ele importa o assistente, que importa meio projeto
    servem = []
    for oferta in await api_shopee.ofertas_da_loja(loja["shopId"]):
        porcento, (nota, vendas) = api_shopee.porcento_no_video(oferta), robo.nota_e_vendas(oferta)
        preco = float(oferta.get("priceMin") or 0)
        valor = robo.valor_por_venda(preco, porcento)
        if oferta.get("productLink") and robo.anuncio_bom(nota, vendas) and valor >= robo.MINIMO_POR_VENDA:
            servem.append((valor * robo.peso_dos_vendidos(vendas), {
                "id": str(oferta["itemId"]), "nome": oferta.get("productName") or "", "loja": loja.get("shopName") or "",
                "porcento": porcento, "valor": round(valor, 2), "preco": preco, "nota": nota, "vendas": vendas,
                "imagem": oferta.get("imageUrl") or "", "link": oferta["productLink"]}))
    return [produto for _peso, produto in sorted(servem, key=lambda par: -par[0])[:por_loja]]


async def _medir():
    lojas = await api_shopee.lojas_pela_comissao(PAGINAS)
    achados, com_algum = [], 0
    for loja in lojas[:LOJAS_OLHADAS]:
        bons = await anuncios_bons(loja)
        com_algum += bool(bons)
        achados += bons
    return lojas, achados, com_algum


def _em_faixas(achados):
    partes, piso = [], 0
    for teto, nome in FAIXAS:
        partes.append(f"{sum(piso <= produto['valor'] < teto for produto in achados)} {nome}")
        piso = teto
    return ", ".join(partes)


def sonda():
    """A medição, com as contagens no log e a lista dos anúncios num caso cifrado."""
    import casos_robo
    lojas, achados, com_algum = asyncio.run(_medir())
    taxas = sorted((float(loja.get("commissionRate") or 0) * 100 for loja in lojas), reverse=True)
    print(f"Lojas na lista: {len(lojas)}; comissão da 1ª, da do meio e da última: "
          + ", ".join(f"{taxa:.0f}%" for taxa in (taxas[:1] + taxas[len(taxas) // 2:len(taxas) // 2 + 1] + taxas[-1:])))
    print(f"Lojas olhadas: {min(len(lojas), LOJAS_OLHADAS)}; com anúncio bom: {com_algum}; anúncios bons: {len(achados)}")
    print(f"Quanto pagam numa venda pelo vídeo: {_em_faixas(achados)}")
    pasta = casos_robo.guardar(None, "lojas", "sonda", "as lojas que mais pagam, para o Claude ver os produtos")
    if pasta:
        with open(os.path.join(pasta, "produtos.json"), "w", encoding="utf-8") as arquivo:
            json.dump(sorted(achados, key=lambda produto: -produto["valor"]), arquivo, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    if sys.argv[1:] != ["sonda"]:
        print(__doc__)
        sys.exit(2)
    sys.exit(sonda())
