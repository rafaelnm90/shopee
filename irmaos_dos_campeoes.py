"""
Os irmãos dos campeões: os produtos do mesmo tipo dos que já venderam pelos vídeos do Rafael, da mesma loja ou de outra que paga bem.

    python3 irmaos_dos_campeoes.py sonda     mede agora: as contagens no log, e a lista num caso cifrado, para o Claude ver
"""
import asyncio
import json
import os
import sys

import api_shopee
import videos_dos_campeoes


async def _medir(quantos=8):
    lidos = []
    for campeao in videos_dos_campeoes.campeoes()[:quantos]:
        oferta = await api_shopee.oferta_do_item(campeao["id"])
        onde = None
        for vez in range(4):
            onde = await api_shopee.loja_e_categorias(campeao["id"])
            if onde:
                break
            await asyncio.sleep(3 * (vez + 1))
        um = {"campeao": campeao, "valor": None, "loja": None, "categorias": [], "da_loja": [], "da_categoria": []}
        if oferta:
            import robo_shopee_video as robo
            um["valor"] = robo.valor_por_venda(float(oferta.get("priceMin") or 0), api_shopee.porcento_no_video(oferta))
        if onde:
            um["loja"], um["categorias"] = onde
            da_loja = await api_shopee.ofertas_da_loja(onde[0])
            um["da_loja"] = await _bons(da_loja, campeao, onde[1])
            if onde[1]:
                um["da_categoria"] = await _bons(await api_shopee.ofertas_da_categoria(onde[1][-1]), campeao, onde[1])
        lidos.append(um)
    return lidos


async def _bons(ofertas, campeao, categorias):
    import robo_shopee_video as robo
    servem = []
    for oferta in ofertas:
        porcento, (nota, vendas) = api_shopee.porcento_no_video(oferta), robo.nota_e_vendas(oferta)
        valor = robo.valor_por_venda(float(oferta.get("priceMin") or 0), porcento)
        em_comum = len(set(categorias) & {int(n) for n in oferta.get("productCatIds") or []})
        servem.append({"id": str(oferta.get("itemId")), "nome": oferta.get("productName") or "", "loja": oferta.get("shopName") or "",
                       "porcento": porcento, "valor": round(valor, 2), "preco": float(oferta.get("priceMin") or 0), "nota": nota,
                       "vendas": vendas, "bom": bool(robo.anuncio_bom(nota, vendas)), "em_comum": em_comum,
                       "imagem": oferta.get("imageUrl") or "", "ele": str(oferta.get("itemId")) == campeao["id"]})
    return servem


def sonda():
    import casos_robo
    import robo_shopee_video as robo
    lidos = asyncio.run(_medir())
    for i, um in enumerate(lidos, 1):
        def conta(lista):
            tipo = [p for p in lista if not p["ele"] and p["em_comum"] >= max(1, len(um["categorias"]))]
            bons = [p for p in tipo if p["bom"] and p["valor"] >= robo.MINIMO_POR_VENDA]
            tanto = [p for p in bons if um["valor"] and p["valor"] >= 0.7 * um["valor"]]
            return f"{len(lista)} anúncio(s), {len(tipo)} do mesmo tipo, {len(bons)} bom(ns), {len(tanto)} paga(m) quase tanto"
        print(f"Campeão {i}: {len(um['categorias'])} categoria(s) | da loja dele: {conta(um['da_loja'])} | da categoria: {conta(um['da_categoria'])}")
    pasta = casos_robo.guardar(None, "irmaos", "sonda", "os irmãos dos campeões, para o Claude ver os produtos")
    if pasta:
        with open(os.path.join(pasta, "irmaos.json"), "w", encoding="utf-8") as arquivo:
            json.dump(lidos, arquivo, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    if sys.argv[1:] != ["sonda"]:
        print(__doc__)
        sys.exit(2)
    sys.exit(sonda())
