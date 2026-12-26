"""Os produtos das lojas que mais pagam de comissão (lojas_pela_comissao): a lista pela API de afiliado, a leitura de 3 em 3 dias e o que
o Rafael lê. A busca nos grupos e a fila ficam no test_videos_dos_campeoes, e o comercial da foto, no test_comercial_da_foto."""
import json
import os
from datetime import datetime, timedelta

import casos_robo
import lojas_pela_comissao as lojas
import pytest
import robo_shopee_video as robo
import videos_dos_campeoes as campeoes
from conftest import inserir, rodar

AGORA = datetime(2026, 12, 27, 3, 20, tzinfo=lojas.fuso_horario)


@pytest.fixture(autouse=True)
def _tabela():
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


def _loja(numero, taxa=0.5):
    return {"shopId": numero, "shopName": f"Loja {numero}", "commissionRate": str(taxa)}


def _oferta(item, preco, taxa_do_vendedor, vendas=500, nota="4.8"):
    return {"itemId": item, "productName": f"Produto {item}", "priceMin": str(preco), "ratingStar": nota, "sales": vendas,
            "productLink": f"https://shopee.com.br/product/9/{item}", "imageUrl": f"https://fotos/{item}.jpg",
            "commissionRate": str(taxa_do_vendedor + 0.03), "sellerCommissionRate": str(taxa_do_vendedor), "shopeeCommissionRate": "0.03"}


@pytest.fixture
def api(monkeypatch):
    """A API de afiliado de mentira: a lista das lojas e os produtos de cada uma."""
    feito = {"lojas": [_loja(1, 0.83), _loja(2), _loja(3, 0.35)], "leituras": 0, "ofertas": {
        1: [_oferta(11, 57.72, 0.56, vendas=773), _oferta(12, 20, 0.56, vendas=5000), _oferta(13, 30, 0.56),
            _oferta(14, 60, 0.56, nota="4.2")],
        2: [_oferta(21, 59.99, 0.45, vendas=1179), _oferta(22, 9, 0.45)],
        3: [_oferta(31, 300, 0.33, vendas=40)]}}

    async def da_lista(paginas):
        feito["leituras"] += 1
        return feito["lojas"]

    async def da_loja(numero):
        return feito["ofertas"].get(numero, [])
    monkeypatch.setattr(lojas.api_shopee, "lojas_pela_comissao", da_lista)
    monkeypatch.setattr(lojas.api_shopee, "ofertas_da_loja", da_loja)
    return feito


def test_a_lista_das_lojas_vem_da_que_mais_paga_para_a_que_menos(monkeypatch):
    pedidos, respostas = [], []

    async def consultar(pergunta):
        pedidos.append(pergunta)
        return respostas.pop(0)

    async def sem_esperar(_s):
        return None
    monkeypatch.setattr(lojas.api_shopee, "_consultar", consultar)
    monkeypatch.setattr(lojas.api_shopee.asyncio, "sleep", sem_esperar)
    cheia = {"shopOfferV2": {"nodes": [_loja(n) for n in range(lojas.api_shopee.LOJAS_POR_PAGINA)]}}
    # O erro de sistema da API é tentado de novo, e a página que vem incompleta é a última.
    respostas[:] = [cheia, None, None, {"shopOfferV2": {"nodes": [_loja(99)]}}]
    achadas = rodar(lojas.api_shopee.lojas_pela_comissao(4))
    assert len(achadas) == lojas.api_shopee.LOJAS_POR_PAGINA + 1 and achadas[-1]["shopId"] == 99 and not respostas
    assert "shopOfferV2(sortType: 2, limit: 50, page: 1)" in pedidos[0] and all("page: 2" in pedido for pedido in pedidos[1:])
    respostas[:] = [None] * lojas.api_shopee.TENTATIVAS_NO_ERRO_DE_SISTEMA
    assert rodar(lojas.api_shopee.lojas_pela_comissao()) == [] and not respostas


def test_ficam_os_anuncios_bons_que_pagam_bem_ate_dois_por_loja(api, monkeypatch):
    # 26/12/2026: num vídeo, a comissão é 1,5% mais a extra do vendedor, e das 120 lojas de maior comissão saíram vestidos de R$ 57 e
    # calças de R$ 60 que pagam perto de R$ 30 por venda.
    _todas, com_algum, produtos = rodar(lojas.anuncios_bons())
    # O 13 fica de fora por ser o 3º da loja; o 14, pela nota; o 22, pelo que paga; o 31, por vender pouco.
    assert com_algum == 2 and [produto["id"] for produto in produtos] == ["21", "11", "12"]
    assert produtos[1] == {"id": "11", "nome": "Produto 11", "porcento": 57.5, "valor": 33.19, "preco": 57.72, "nota": 4.8, "vendas": 773,
                           "imagem": "https://fotos/11.jpg", "link": "https://shopee.com.br/product/9/11", "pela_comissao": True}
    # Só as primeiras lojas da lista são olhadas.
    monkeypatch.setattr(lojas, "LOJAS_OLHADAS", 1)
    assert [produto["id"] for produto in rodar(lojas.anuncios_bons())[2]] == ["11", "12"]


def test_a_lista_e_lida_de_3_em_3_dias_e_sem_a_api_fica_a_de_antes(api):
    assert lojas.guardados() == []
    produtos = rodar(lojas.produtos_para_a_busca(AGORA))
    assert [produto["id"] for produto in produtos] == ["21", "11", "12"] and lojas.guardados() == produtos and api["leituras"] == 1
    assert rodar(lojas.produtos_para_a_busca(AGORA + timedelta(days=2))) == produtos and api["leituras"] == 1
    api["lojas"] = []
    assert rodar(lojas.produtos_para_a_busca(AGORA + timedelta(days=3))) == produtos and api["leituras"] == 2
    api["lojas"] = [_loja(2)]
    assert [produto["id"] for produto in rodar(lojas.produtos_para_a_busca(AGORA + timedelta(days=4)))] == ["21"] and api["leituras"] == 3
    assert lojas.ler()["lojas"] == 1


def test_desligada_nada_e_lido(api, monkeypatch):
    rodar(lojas.produtos_para_a_busca(AGORA))
    monkeypatch.setattr(lojas, "LIGADO", False)
    assert rodar(lojas.produtos_para_a_busca(AGORA + timedelta(days=9))) == lojas.guardados() == [] and api["leituras"] == 1


def test_a_mensagem_e_o_painel_dizem_que_o_produto_e_de_uma_das_lojas_que_mais_pagam(api):
    import assistente_shopee_video as asv
    escolha = {"entre": 10, "valor": 33.19, "vendas": 773, "nota": 4.8, "que_mais_paga": True}
    assert asv.linha_da_escolha(escolha) == (
        "💰 Escolhido entre os próximos 10 vídeos por pagar e vender mais: uns R$ 33,19 por venda, 773 vendidos, nota 4,8. "
        "Também é de uma das lojas que mais pagam comissão na Shopee.\n")
    video = {"id": "viral:comissao_1_2", "valor": 33.19, "vendas": 773, "nota": 4.8}
    assert "É de uma das lojas que mais pagam comissão na Shopee." in robo.de_onde_veio_o_video(video, "viral")
    assert "Lojas que mais pagam" not in campeoes.linha_do_painel()
    rodar(lojas.produtos_para_a_busca(AGORA))
    assert ("💸 <b>Lojas que mais pagam:</b> procuro também vídeos de 3 produtos das lojas de maior comissão da Shopee, que pagam de "
            "R$ 11,50 a R$ 33,19 por venda: 0 na fila.") in campeoes.linha_do_painel()


def test_a_sonda_mostra_so_contagens_e_guarda_a_lista_para_o_claude(api, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(casos_robo, "PASTA", str(tmp_path / "casos"))
    assert lojas.sonda() == 0
    saida = capsys.readouterr().out
    assert "Lojas na lista: 3; comissão da 1ª, da do meio e da última: 83%, 50%, 35%" in saida
    assert "Lojas olhadas: 3; com anúncio bom: 2; anúncios bons: 5" in saida
    assert "1 de R$ 2 a R$ 5, 0 de R$ 5 a R$ 10, 2 de R$ 10 a R$ 20, 2 acima de R$ 20" in saida
    assert "Loja 1" not in saida and "Produto" not in saida and "https" not in saida
    (caso,) = os.listdir(tmp_path / "casos")
    with open(tmp_path / "casos" / caso / "produtos.json", encoding="utf-8") as arquivo:
        assert [produto["id"] for produto in json.load(arquivo)] == ["11", "21", "13", "12", "22"]
