"""Os irmãos dos campeões (irmaos_dos_campeoes): os anúncios do mesmo tipo dos que já venderam pelos vídeos do Rafael, a leitura de 3 em 3
dias e o que ele lê. A busca nos grupos e a fila ficam no test_videos_dos_campeoes, e o comercial da foto, no test_comercial_da_foto."""
import json
import os
from datetime import datetime, timedelta

import api_gemini
import casos_robo
import irmaos_dos_campeoes as irmaos
import pytest
import robo_shopee_video as robo
import videos_dos_campeoes as campeoes
from conftest import inserir, rodar

AGORA = datetime(2026, 12, 27, 3, 5, tzinfo=irmaos.fuso_horario)
CALCADO, CASA, INFANTIL = [100, 110, 111], [200, 210, 211], [100, 110, 119]


@pytest.fixture(autouse=True)
def _tabela():
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


def _oferta(item, preco, extra, vendas=1500, nota="4.8", categorias=CALCADO, loja="Loja A", nome=None):
    """Um anúncio da API: extra é a comissão do vendedor (0.12 para 12%); num vídeo, ela mais 1,5%."""
    return {"itemId": item, "productName": nome or f"Produto {item}", "priceMin": str(preco), "ratingStar": nota, "sales": vendas,
            "productLink": f"https://shopee.com.br/product/9/{item}", "imageUrl": f"https://fotos/{item}.jpg", "shopName": loja,
            "commissionRate": str(extra + 0.03), "sellerCommissionRate": str(extra), "shopeeCommissionRate": "0.03",
            "shopId": 9, "productCatIds": categorias}


@pytest.fixture
def api(monkeypatch):
    """A API de afiliado e a IA de mentira: dois campeões, o que há na loja e na categoria de cada um, e o que é do mesmo tipo."""
    feito = {
        "campeoes": [{"id": "1", "nome": "Chinelo Adulto", "unidades": 304, "comissao": 1000.0},
                     {"id": "2", "nome": "Cadeira de Jantar", "unidades": 6, "comissao": 100.0}],
        "anuncios": {"1": _oferta(1, 30, 0.12), "2": _oferta(2, 390, 0.03, categorias=CASA)},
        "da_loja": {}, "da_categoria": {}, "de_outro_tipo": set(), "ia": True, "pedidos": [], "leituras": 0}

    async def anuncio(item):
        feito["leituras"] += 1
        return feito["anuncios"].get(item)

    async def da_loja(_numero):
        return feito["da_loja"].get("todas", [])

    async def da_categoria(numero):
        return feito["da_categoria"].get(numero, [])

    async def ia(prompt, imagens=None):
        feito["pedidos"].append(prompt)
        if not feito["ia"]:
            return None
        linhas = [linha.split(". ", 1) for linha in prompt.splitlines() if linha[:1].isdigit()]
        return json.dumps({"do_mesmo_tipo": [int(numero) for numero, nome in linhas if nome not in feito["de_outro_tipo"]]})

    async def sem_esperar(_s):
        return None
    monkeypatch.setattr(campeoes, "campeoes", lambda agora=None: feito["campeoes"])
    monkeypatch.setattr(irmaos.api_shopee, "oferta_com_a_loja", anuncio)
    monkeypatch.setattr(irmaos.api_shopee, "ofertas_da_loja", da_loja)
    monkeypatch.setattr(irmaos.api_shopee, "ofertas_da_categoria", da_categoria)
    monkeypatch.setattr(irmaos.asyncio, "sleep", sem_esperar)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    return feito


def _ids(produtos):
    return [produto["id"] for produto in produtos]


def test_ficam_os_do_mesmo_tipo_que_pagam_quase_tanto_e_nao_custam_muito_mais(api):
    # 26/12/2026: na categoria do que mais vendeu pelos vídeos dele havia 33 anúncios bons, e 25 pagavam quase tanto ou mais por venda.
    api["da_loja"]["todas"] = [_oferta(10, 30, 0.12, vendas=106), _oferta(1, 30, 0.12), _oferta(20, 60, 0.12, categorias=INFANTIL)]
    api["da_categoria"][111] = [
        _oferta(11, 60, 0.16, loja="Loja B"), _oferta(12, 35, 0.20, loja="Loja C"),
        _oferta(13, 95, 0.10, loja="Loja D"),                       # custa mais de 3 vezes o que o campeão custa
        _oferta(14, 40, 0.02, loja="Loja D"),                       # paga bem menos do que ele
        _oferta(15, 60, 0.16, nota="4.2", loja="Loja D"), _oferta(16, 60, 0.16, vendas=20, loja="Loja D"),
        _oferta(17, 45, 0.15, loja="Loja D", nome="Meia de Chinelo"), _oferta(18, 50, 0.15, loja="Loja B"),
        _oferta(19, 48, 0.15, loja="Loja B")]                       # o 3º da mesma loja
    api["de_outro_tipo"] = {"Meia de Chinelo"}
    lidos = rodar(irmaos.os_de_cada_campeao(AGORA))
    assert _ids(produto for _promete, produto in lidos["1"]) == ["11", "18", "12", "10"] and lidos["2"] == []
    do_11 = lidos["1"][0][1]
    assert do_11 == {"id": "11", "nome": "Produto 11", "porcento": 17.5, "valor": 10.5, "preco": 60.0, "nota": 4.8, "vendas": 1500,
                     "imagem": "https://fotos/11.jpg", "link": "https://shopee.com.br/product/9/11", "irmao": 304, "do_campeao": "1",
                     "vendedor": "Loja B"}
    (pedido,) = api["pedidos"]
    assert '"Chinelo Adulto"' in pedido and "Meia de Chinelo" in pedido and "Produto 13" not in pedido and "Produto 20" not in pedido


def test_o_que_promete_mais_vem_antes_e_o_campeao_nunca_e_irmao_do_outro(api):
    api["da_categoria"][111] = [_oferta(11, 40, 0.12, vendas=150), _oferta(12, 30, 0.12)]
    api["da_categoria"][211] = [_oferta(21, 700, 0.10, categorias=CASA), _oferta(1, 390, 0.10, categorias=CASA)]
    produtos = rodar(irmaos.produtos_para_a_busca(AGORA))
    # O 12 vende 10 vezes mais do que o 11, que paga um pouco mais; a cadeira paga muito, mas o campeão dela rendeu pouco.
    assert _ids(produtos) == ["12", "11", "21"] and irmaos.guardados() == produtos and irmaos.ler()["campeoes"] == 2
    assert [produto["promete"] for produto in produtos] == sorted((produto["promete"] for produto in produtos), reverse=True)


def test_o_mesmo_produto_em_duas_lojas_conta_uma_vez(api):
    api["da_categoria"][111] = [
        _oferta(11, 50, 0.12, vendas=370, loja="Loja B", nome="Chinelo Trilha Hit Preto Fosco Masculino"),
        _oferta(12, 50, 0.12, vendas=301, loja="Loja C", nome="Chinelo Trilha Hit Fosco Preto Brilhante Masculino"),
        _oferta(13, 50, 0.12, vendas=300, loja="Loja D", nome="Papete Nuvem"),            # paga igual, e é outro
        _oferta(14, 55, 0.12, vendas=300, loja="Loja E", nome="Chinelo Trilha Volt Preto Fosco Masculino")]
    lidos = rodar(irmaos.os_de_cada_campeao(AGORA))
    assert _ids(produto for _promete, produto in lidos["1"]) == ["14", "11", "13"]


def test_a_lista_e_lida_de_3_em_3_dias_e_o_campeao_que_nao_deu_para_ler_fica_com_os_de_antes(api):
    api["da_categoria"][111], api["da_categoria"][211] = [_oferta(11, 40, 0.12)], [_oferta(21, 400, 0.05, categorias=CASA)]
    primeiros = rodar(irmaos.produtos_para_a_busca(AGORA))
    assert _ids(primeiros) == ["11", "21"] and api["leituras"] == 2
    assert rodar(irmaos.produtos_para_a_busca(AGORA + timedelta(days=2))) == primeiros and api["leituras"] == 2
    # Sem o anúncio do 1º na API, a leitura traz os do 2º e guarda os do 1º.
    api["anuncios"].pop("1")
    api["da_categoria"][211] = [_oferta(22, 400, 0.05, categorias=CASA)]
    assert _ids(rodar(irmaos.produtos_para_a_busca(AGORA + timedelta(days=3)))) == ["11", "22"]
    assert api["leituras"] == 2 + irmaos.VEZES_DO_ANUNCIO + 1 and irmaos.ler()["campeoes"] == 1
    # Sem a resposta da IA, nada muda, e a noite seguinte tenta de novo.
    api["ia"] = False
    seis = AGORA + timedelta(days=6)
    assert _ids(rodar(irmaos.produtos_para_a_busca(seis))) == ["11", "22"] and irmaos.ler()["lido_em"][:10] == "2026-12-30"


def test_desligado_nada_e_lido(api, monkeypatch):
    api["da_categoria"][111] = [_oferta(11, 40, 0.12)]
    rodar(irmaos.produtos_para_a_busca(AGORA))
    monkeypatch.setattr(irmaos, "LIGADO", False)
    assert rodar(irmaos.produtos_para_a_busca(AGORA + timedelta(days=9))) == irmaos.guardados() == [] and api["leituras"] == 2


def test_a_mensagem_e_o_aviso_do_rascunho_dizem_de_que_campeao_ele_e_irmao():
    import assistente_shopee_video as asv
    import db
    escolha = {"entre": 10, "valor": 12.23, "vendas": 1234, "nota": 4.8, "irmao": 304}
    assert asv.linha_da_escolha(escolha) == (
        "💰 Escolhido entre os próximos 10 vídeos por pagar e vender mais: uns R$ 12,23 por venda, 1.234 vendidos, nota 4,8. "
        "Também é do mesmo tipo de um produto que já vendeu 304 unidades pelos seus vídeos.\n")
    db.salvar_config(campeoes.CHAVE, {"videos": [{"id": "irmao_1_2", "irmao": 1304}]})
    video = {"id": "viral:irmao_1_2", "valor": 12.23, "vendas": 1234, "nota": 4.8}
    assert "É do mesmo tipo de um produto que já vendeu 1.304 unidades pelos seus vídeos." in robo.de_onde_veio_o_video(video, "viral")
    assert "mesmo tipo" not in robo.de_onde_veio_o_video(dict(video, id="viral:55"), "viral")


def test_a_sonda_mostra_so_numeros_e_guarda_a_lista_no_caso(api, monkeypatch, tmp_path, capsys):
    api["da_categoria"][111] = [_oferta(11, 40, 0.12, nome="Chinelo Secreto"), _oferta(12, 60, 0.12, nome="Chinelo Secreto Dois")]
    monkeypatch.setattr(casos_robo, "guardar", lambda *a, **k: str(tmp_path))
    assert irmaos.sonda() == 0
    dito = capsys.readouterr().out
    assert "Campeão 1: 2 irmão(s), de R$ 5 a R$ 8 por venda" in dito and "Campeões lidos: 2; irmãos: 2" in dito
    assert "Secreto" not in dito and "Chinelo Secreto" in open(os.path.join(tmp_path, "irmaos.json"), encoding="utf-8").read()
    assert irmaos.ler() == {}
