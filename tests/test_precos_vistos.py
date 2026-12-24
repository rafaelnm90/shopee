"""
O histórico de preços (precos_vistos) e o que ele muda nos posts: a frase "o menor preço em N dias" só quando é verdade, a
oferta de verdade na frente na escolha dos Achadinhos e a frase também no Buscador.
"""
from datetime import datetime, timedelta

import pytest

HOJE = datetime(2026, 12, 29, 15, 0)


def _oferta(item=7, preco="20", **campos):
    return {"itemId": item, "priceMin": preco, **campos}


def _dias(pv, precos, item=7):
    """Os preços {dias atrás: preço} guardados como o robô os vê."""
    for atras, preco in precos.items():
        pv.anotar([_oferta(item, preco)], agora=HOJE - timedelta(days=atras))


@pytest.fixture
def pv(monkeypatch):
    import precos_vistos
    monkeypatch.setattr(precos_vistos, "_limpo_no_dia", None)
    return precos_vistos


@pytest.mark.parametrize("precos, agora, dias", [
    ({14: "30", 9: "28.50", 2: "29"}, "25", 14),
    ({14: "30", 9: "28.50", 2: "29"}, "28", 0),          # uns centavos não são queda
    ({14: "30", 9: "24", 2: "29"}, "25", 0),             # já esteve mais barato
    ({5: "30", 3: "30", 1: "30"}, "20", 0),              # só 5 dias de história
    ({14: "30", 2: "30"}, "20", 0),                      # visto em 2 dias só
    ({}, "20", 0)])                                      # nunca visto
def test_so_diz_o_menor_preco_com_a_historia_que_prova(pv, precos, agora, dias):
    _dias(pv, precos)
    assert pv.frase(_oferta(preco=agora), agora=HOJE) == (
        f"📉 <b>O menor preço que vi em {dias} dias</b>" if dias else "")


def test_o_preco_de_hoje_nao_conta_como_historia_e_o_de_outro_produto_tambem_nao(pv):
    _dias(pv, {14: "30", 9: "30", 2: "30"})
    _dias(pv, {10: "10"}, item=8)
    pv.anotar([_oferta(preco="19")], agora=HOJE)
    assert pv.dias_no_menor(_oferta(preco="20"), pv.dos_dias_antes([7], HOJE)["7"], HOJE) == 14


def test_guarda_o_menor_do_dia_e_so_trinta_dias(pv):
    _dias(pv, {40: "5", 20: "30"})
    pv.anotar([_oferta(preco="28"), _oferta(preco="31"), _oferta(8, None), {"itemId": None, "price": "3"}],
              agora=HOJE - timedelta(days=1))
    pv.anotar([_oferta(preco="33")], agora=HOJE - timedelta(days=1))
    # O de 40 dias atrás já saiu; o produto sem preço e o preço sem produto não entram.
    assert pv.dos_dias_antes([7, 8, None], HOJE) == {"7": (28.0, "2026-12-09", 2)}


def test_a_falha_do_banco_nao_derruba_a_busca(pv, monkeypatch):
    def quebrado():
        raise OSError("disco")
    monkeypatch.setattr(pv.db, "conexao", quebrado)
    pv.anotar([_oferta()], agora=HOJE)
    assert pv.dos_dias_antes([7], HOJE) == {} and pv.frase(_oferta(), agora=HOJE) == ""


def test_toda_busca_de_ofertas_guarda_os_precos(monkeypatch):
    # O preço entra por onde toda busca passa: nenhum robô precisa lembrar de guardar.
    import api_shopee
    import precos_vistos
    from conftest import rodar
    guardados = []

    class Resposta:
        status = 200

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return False

        async def json(self):
            return {"data": {"productOfferV2": {"nodes": [_oferta()]}}}

    class Sessao(Resposta):
        def post(self, *_, **__):
            return Resposta()
    monkeypatch.setattr(api_shopee.aiohttp, "ClientSession", Sessao)
    monkeypatch.setattr(precos_vistos, "anotar", guardados.append)
    assert rodar(api_shopee.buscar_ofertas_shopee("tapete", app_id="1", app_secret="2")) == [_oferta()]
    assert guardados == [[_oferta()]]
    # O de capacidade falsa sai ali também: nenhum robô o recomenda (o pen drive de 2 TB da Central, em 23/12/2026).
    falso = _oferta(productName="Pen Drive 2TB", priceMax="70")
    monkeypatch.setattr(Resposta, "json", lambda self: _resposta([falso, _oferta()]))

    async def _resposta(nodes):
        return {"data": {"productOfferV2": {"nodes": nodes}}}
    assert rodar(api_shopee.buscar_ofertas_shopee("pen drive", app_id="1", app_secret="2")) == [_oferta()]


def test_o_achadinho_de_menor_preco_vem_antes_do_maior_desconto_e_o_que_encareceu_por_ultimo(bm, pv, monkeypatch):
    from conftest import rodar
    boa = {"ratingStar": "4.9", "sales": 500}
    ofertas = [_oferta(1, "50", priceDiscountRate=70, **boa),       # já esteve a 40: o desconto é de um preço que subiu
               _oferta(2, "20", priceDiscountRate=30, **boa),
               _oferta(3, "18", priceDiscountRate=20, **boa)]       # nunca esteve tão barato
    agora = datetime.now(pv.fuso_horario)
    for atras in (12, 8, 3):
        pv.anotar([_oferta(1, "40"), _oferta(3, "25")], agora=agora - timedelta(days=atras))

    async def buscar(palavra, limite=40):
        return list(ofertas)
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", buscar)
    enviados = set()
    monkeypatch.setattr(bm, "achadinho_ja_enviado", lambda item: item in enviados)
    ordem = []
    for _ in ofertas:
        ordem.append(rodar(bm.escolher_achadinho(["tapete"]))[0]["itemId"])
        enviados.add(str(ordem[-1]))
    assert ordem == [3, 2, 1]


def test_a_frase_vai_embaixo_do_preco_no_achadinho_e_no_buscador(bm, monkeypatch):
    frase = "📉 <b>O menor preço que vi em 14 dias</b>"
    legenda = bm.montar_legenda_achadinho("Meia", "10.5", 30, "⭐ 4,8 · 350 vendidos", "link", "🧦 Oi", True, frase)
    assert legenda.splitlines()[3:6] == ["🔥 <b>-30% OFF</b>", frase, "⭐ 4,8 · 350 vendidos"]
    oferta = _oferta(preco="18.98", ratingStar="4.9", sales=2000)
    assert bm.detalhes_da_oferta(oferta) == "R$ 18,98  ·  ⭐ 4.9  ·  2.000 vendidos"
    monkeypatch.setattr(bm.precos_vistos, "frase", lambda _oferta: frase)
    assert bm.detalhes_da_oferta(oferta).splitlines()[1] == frase


@pytest.mark.parametrize("minimo, maximo, esperado", [
    ("9.90", "89.90", True),                                  # a meia no anúncio do sapato
    ("30", "90", False), ("30", "90.01", True),               # até 3 vezes, é a cor ou o tamanho
    ("30", "30", False), ("30", None, False), (None, "90", False), ("30", "x", False)])
def test_o_menor_preco_que_e_de_um_acessorio(pv, minimo, maximo, esperado):
    assert pv.preco_de_acessorio({"priceMin": minimo, "priceMax": maximo}) is esperado


@pytest.mark.parametrize("nome, maximo, falsa", [
    # O da Central de Achadinhos, em 23/12/2026: 2 TB por, no máximo, uns R$ 70.
    ("flash pen drive 2tb 1tb 512gb 256g 128g 64g 32g 16g 8g 4g", "70.00", True),
    ("Cartão de Memória Micro SD 1TB Classe 10", "39.90", True), ("Pendrive 512GB USB 3.0", "45", True),
    ("HD Externo SSD 16TB Portátil USB 3.1", "129.90", True), ("Pen-Drive 1 TB Metal", "119.99", True),
    # Os de verdade, pelo preço de cada um.
    ("Pen Drive 64GB", "29.90", False), ("Pendrive 256GB USB 3.2", "89.90", False),
    ("Kit 5 Cartões de Memória 32g", "79.90", False), ("SSD 1TB NVMe", "389.00", False), ("HD Externo 4TB", "649.00", False),
    ("Pen Drive 1TB USB 3.2", "459.00", False),
    # O power bank de 50.000 mAh por R$ 40 também não existe; o de 20.000 de verdade passa de uns R$ 60.
    ("Power Bank 50000mAh Turbo", "39.90", True), ("Carregador Portátil 30.000mAh", "59.90", True),
    ("Power Bank 20000mah 22.5w", "99.90", False), ("Powerbank 10000mAh", "19.90", False),
    # A capacidade que o produto aceita, e não a que ele tem; e o que não guarda arquivo nenhum.
    ("Case para HD Externo 2.5 até 4TB", "34.90", False), ("Leitor de Cartão de Memória 1TB", "19.90", False),
    ("Capa Celular 512GB", "19.90", False), ("Porta Cartão de Memória 300g", "9.90", False)])
def test_o_pen_drive_de_capacidade_falsa(pv, nome, maximo, falsa):
    # Um pen drive de 2 TB por R$ 25 tem uns poucos GB, e os arquivos de quem comprou somem.
    assert pv.capacidade_falsa({"productName": nome, "priceMin": "9.90", "priceMax": maximo}) is falsa


def test_sem_o_preco_mais_alto_so_a_capacidade_unica_da_para_julgar(pv):
    assert pv.capacidade_falsa({"productName": "Pen Drive 1TB", "price": "35"}) is True
    assert pv.capacidade_falsa({"productName": "Pen Drive 32GB 64GB 512GB", "price": "35"}) is False
    assert pv.capacidade_falsa({"productName": "Pen Drive 1TB"}) is False and pv.capacidade_falsa(None) is False

