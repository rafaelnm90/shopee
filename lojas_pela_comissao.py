"""
Os produtos das lojas que mais pagam de comissão entre todas as da Shopee, pela lista que a API de afiliado dá (no site do afiliado,
Oferta → Oferta de loja, em ordem da comissão).

Num vídeo da Shopee Vídeo, a comissão é 1,5% mais a extra do vendedor: a loja que dá uma extra grande paga, numa venda, várias vezes o
que as outras pagam, e o vídeo é o mesmo trabalho. De DIAS_ENTRE_LEITURAS em DIAS_ENTRE_LEITURAS dias, na busca da madrugada, a API diz
quais são essas lojas e os anúncios bons delas (produtos_para_a_busca); os que pagam PAGA_BEM ou mais ficam guardados, e o
videos_dos_campeoes procura vídeos deles nos grupos, como faz com os das Ofertas Exclusivas. O que não tem vídeo pode virar um comercial
com a foto do anúncio (comercial_da_foto).

No banco (chave lojas_pela_comissao), os produtos. No registro e no log, só contagens.

    python3 lojas_pela_comissao.py sonda     mede agora: as contagens no log, e a lista num caso cifrado, para o Claude ver

Usado por: videos_dos_campeoes, comercial_da_foto e video_ia (a sonda). Decisão do Claude pela P449 1 (26/12/2026):
DECISOES.md, Shopee Vídeo.
"""
import asyncio
import json
import os
import sys
from datetime import datetime, timedelta

import api_shopee
import db
import ofertas_exclusivas
from fuso import fuso_horario

CHAVE = "lojas_pela_comissao"
LIGADO = True
FORMATO = "%Y-%m-%d %H:%M:%S"
# A leitura faz umas 120 consultas, e a API erra muitas: leva uns 10 min, só de madrugada. As comissões mudam pouco de um dia para o outro.
DIAS_ENTRE_LEITURAS = 3
PAGINAS, LOJAS_OLHADAS = 4, 120
POR_LOJA, PRODUTOS = 2, 24
PAGA_BEM = 8.0                    # R$ por venda: menos do que isso, a fonte de sempre já traz
FAIXAS = ((5, "de R$ 2 a R$ 5"), (10, "de R$ 5 a R$ 10"), (20, "de R$ 10 a R$ 20"), (float("inf"), "acima de R$ 20"))


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def ler():
    return db.ler_config(CHAVE, {}) or {}


def guardados():
    """Os produtos da última leitura, do que mais vale para o que menos."""
    return (ler().get("produtos") or []) if LIGADO else []


async def anuncios_bons(por_loja=POR_LOJA, minimo=PAGA_BEM):
    """
    (as lojas da lista, quantas das LOJAS_OLHADAS têm anúncio bom, os anúncios): os bons de cada loja (ofertas_exclusivas.bons_da_loja) que
    pagam o mínimo ou mais por venda, sem repetir, do que mais vale para o que menos, com "pela_comissao" no lugar do nome da loja, que é
    a marca dos das Ofertas Exclusivas.
    """
    lojas, todos, com_algum = await api_shopee.lojas_pela_comissao(PAGINAS), {}, 0
    for loja in lojas[:LOJAS_OLHADAS]:
        bons = await ofertas_exclusivas.bons_da_loja(loja["shopId"], "", por_loja)
        com_algum += bool(bons)
        for peso, produto in bons:
            if produto["valor"] >= minimo:
                todos.setdefault(produto["id"], (peso, {
                    **{campo: valor for campo, valor in produto.items() if campo != "loja"}, "pela_comissao": True}))
    return lojas, com_algum, [produto for _peso, produto in sorted(todos.values(), key=lambda par: -par[0])]


async def produtos_para_a_busca(agora=None):
    """
    Os PRODUTOS que mais valem, lidos de novo quando os guardados têm DIAS_ENTRE_LEITURAS dias; sem a resposta da API, ficam os de antes.
    """
    agora, de_antes = _agora(agora), guardados()
    if not LIGADO or de_antes and ler()["lido_em"][:10] > (agora - timedelta(days=DIAS_ENTRE_LEITURAS)).strftime("%Y-%m-%d"):
        return de_antes
    lojas, _com_algum, produtos = await anuncios_bons()
    if not produtos:
        return de_antes
    db.atualizar_config(CHAVE, lambda dados: dados.update(lojas=min(len(lojas), LOJAS_OLHADAS), produtos=produtos[:PRODUTOS],
                                                          lido_em=agora.strftime(FORMATO)))
    return produtos[:PRODUTOS]


def _em_faixas(achados):
    partes, piso = [], 0
    for teto, nome in FAIXAS:
        partes.append(f"{sum(piso <= produto['valor'] < teto for produto in achados)} {nome}")
        piso = teto
    return ", ".join(partes)


def sonda():
    """A medição, com as contagens no log e a lista dos anúncios num caso cifrado (casos_robo)."""
    import casos_robo
    import robo_shopee_video as robo
    lojas, com_algum, achados = asyncio.run(anuncios_bons(por_loja=3, minimo=robo.MINIMO_POR_VENDA))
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
