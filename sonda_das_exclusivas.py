"""Sonda temporária: as ofertas exclusivas da conta pela API de afiliado (só números no log; o resto, num caso cifrado)."""
import asyncio
import json
import logging
import os
import sys


def main(cifrado):
    from cryptography.fernet import Fernet

    import casos_robo
    import registro_privado
    logging.disable(logging.CRITICAL)
    pedido = json.loads(Fernet(registro_privado.chave()).decrypt(cifrado.encode("ascii")).decode("utf-8"))
    fora = {"lojas": [], "consultas": None}
    esquema = ("query { __schema { queryType { fields { name args { name type { name kind ofType { name kind } } } "
               "type { name kind ofType { name } } } } } }")

    async def pedir(consulta):
        import aiohttp

        import api_shopee
        import assistente_shopee_video as assistente
        for tentativa in range(1, 5):
            headers, corpo = api_shopee.gerar_headers_e_payload({"query": consulta})
            async with aiohttp.ClientSession() as sessao:
                async with sessao.post(assistente.URL_API, headers=headers, data=corpo) as resposta:
                    dados = await resposta.json(content_type=None)
            if (dados or {}).get("errors") and tentativa < 4:
                await asyncio.sleep(2 * tentativa)
                continue
            return dados
    fora["consultas"] = asyncio.run(pedir(esquema))
    tipos = "query { %s }" % " ".join(
        f'{apelido}: __type(name: "{nome}") {{ name fields {{ name description type {{ name kind ofType {{ name }} }} }} }}'
        for apelido, nome in (("a", "ProductOfferV2"), ("b", "ShopOfferV2"), ("c", "ShopeeOfferV2")))
    fora["tipos"] = asyncio.run(pedir(tipos))
    for loja in pedido["lojas"]:
        nome = json.dumps(loja["nome"], ensure_ascii=False)
        achadas = asyncio.run(pedir("query { shopOfferV2(keyword: %s, limit: 10) { nodes { shopId shopName commissionRate "
                                    "ratingStar remainingBudget periodStartTime periodEndTime sellerCommCoveRatio offerLink } } }" % nome))
        nos = (((achadas or {}).get("data") or {}).get("shopOfferV2") or {}).get("nodes") or []
        certa = next((no for no in nos if str(no.get("shopName") or "").strip().lower() == loja["nome"].strip().lower()), None)
        produtos = {}
        if certa:
            for rotulo, args in (("todos", ""), ("ams", ", isAMSOffer: true")):
                produtos[rotulo] = asyncio.run(pedir(
                    "query { productOfferV2(shopId: %s, limit: 30%s) { nodes { itemId productName priceMin priceMax ratingStar sales "
                    "commissionRate sellerCommissionRate shopeeCommissionRate periodEndTime offerLink productLink } } }"
                    % (int(certa["shopId"]), args)))
        por_nome = asyncio.run(pedir(
            "query { productOfferV2(keyword: %s, limit: 20) { nodes { itemId productName shopName shopId priceMin ratingStar sales "
            "commissionRate sellerCommissionRate shopeeCommissionRate } } }" % nome))
        fora["lojas"].append({"loja": loja, "achadas": nos or achadas, "produtos": produtos, "por_nome": por_nome})
    pasta = casos_robo.guardar(None, "exclusivas", "sonda", "as ofertas exclusivas pela API")
    with open(os.path.join(pasta, "sonda.json"), "w", encoding="utf-8") as saida:
        json.dump(fora, saida, ensure_ascii=False, indent=1)
    print(f"Sonda: {len(fora['lojas'])} loja(s), {sum(bool(l['produtos']) for l in fora['lojas'])} achada(s) pelo nome")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
