"""vendas.py e a etiqueta de cada robô nos links: a comissão por canal e por produto."""
import json
import string
from datetime import datetime, timedelta

import api_shopee
import vendas
from conftest import inserir, rodar
from fuso import fuso_horario

CONSULTAR = api_shopee._consultar      # a de verdade: o conftest a troca pela API sem resposta

AGORA = datetime(2026, 11, 2, 9, 13, tzinfo=fuso_horario)   # segunda


def test_etiquetas_limpas_ate_5_e_juntas_no_registro():
    assert api_shopee.etiquetas("viral") == ["viral"]
    assert api_shopee.etiquetas(["achadinhos", "Casa & Cozinha", "", "a", "b", "c", "d"]) == \
        ["achadinhos", "CasaCozinha", "a", "b", "c"]
    assert api_shopee.etiquetas(None) == ["geral"]


def test_link_sai_com_as_etiquetas_pedidas(monkeypatch):
    pedidos = []

    class Resposta:
        status = 200

        async def json(self):
            return {"data": {"generateShortLink": {"shortLink": "https://s.shopee.com.br/x"}}}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    class Sessao:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        def post(self, url, headers=None, data=None):
            pedidos.append(json.loads(data)["variables"]["subIds"])
            return Resposta()

    async def mesmo(link):
        return link

    monkeypatch.setattr(api_shopee.aiohttp, "ClientSession", Sessao)
    monkeypatch.setattr(api_shopee, "link_para_converter", mesmo)
    monkeypatch.setattr(api_shopee, "SHOPEE_APP_ID", "1")
    monkeypatch.setattr(api_shopee, "SHOPEE_APP_SECRET", "2")
    rodar(api_shopee.converter_link_shopee("https://shopee.com.br/p-i.1.2", [api_shopee.ETIQUETA_ACHADINHOS, "casa"]))
    rodar(api_shopee.converter_link_shopee("https://shopee.com.br/p-i.1.2", api_shopee.ETIQUETA_VIRAL))
    assert pedidos == [["achadinhos", "casa"], ["viral"]]


def test_etiqueta_e_produtos_do_relatorio():
    assert vendas.etiqueta_do_utm("achadinhos-casa---") == "achadinhos-casa"
    assert vendas.etiqueta_do_utm("") == "" and vendas.etiqueta_do_utm(None) == ""
    assert vendas.canal("achadinhos-casa") == "achadinhos"
    itens = vendas.itens_do_pedido({"items": [{"itemId": 9, "itemName": "Copo Térmico", "qty": 2,
                                               "itemTotalCommission": "3.5", "channelType": "x"}]})
    assert itens == [{"id": "9", "nome": "Copo Térmico", "qtd": 2, "comissao": 3.5, "tipo": "x"}]
    consulta = vendas.consulta_de_conversoes()
    assert "utmContent" in consulta and "itemName" in consulta and consulta.count("{") == consulta.count("}")
    antiga = vendas.consulta_de_conversoes(completa=False)
    assert "utmContent" not in antiga and antiga.count("{") == antiga.count("}")


def test_preco_de_cada_produto_e_as_vendas_por_faixa_de_preco_no_relatorio_privado():
    # Para a pergunta da compra por impulso (a 7 da I89, curso 7), o relatório cifrado mostra as vendas por faixa do
    # preço de uma unidade: o preço vem da API em cada produto do pedido e fica guardado; o produto de antes, sem ele,
    # fica à parte.
    itens = vendas.itens_do_pedido({"items": [
        {"itemId": 9, "itemName": "Copo", "qty": 2, "itemTotalCommission": "3.5", "channelType": "x",
         "itemPrice": "19.90"},
        {"itemId": 8, "itemName": "Mop", "qty": 1, "itemTotalCommission": "1", "itemPrice": "abc"}]})
    assert itens[0] == {"id": "9", "nome": "Copo", "qtd": 2, "comissao": 3.5, "tipo": "x", "preco": 19.9}
    assert "preco" not in itens[1]
    assert [vendas.faixa_de_preco(p) for p in (None, 0, 5, 20, 20.01, 50, 99.9, 100, 150, 200, 200.5)] == [
        vendas.SEM_O_PRECO, vendas.SEM_O_PRECO, "até R$ 20", "até R$ 20", "de R$ 20 a 50", "de R$ 20 a 50",
        "de R$ 50 a 100", "de R$ 50 a 100", "de R$ 100 a 200", "de R$ 100 a 200", "acima de R$ 200"]
    pedidos = {
        "1": {"data": "2026-10-27", "status": "COMPLETED", "comissao_total": 4.0, "etiqueta": "viral",
              "itens": [{"nome": "Copo", "comissao": 3.0, "qtd": 3, "preco": 15.0},
                        {"nome": "Panela", "comissao": 1.0, "qtd": 1, "preco": 250.0}]},
        "2": {"data": "2026-10-28", "status": "PENDING", "comissao_total": 6.0, "etiqueta": "achadinhos-casa",
              "itens": [{"nome": "Mop", "comissao": 6.0, "qtd": 1}]},
        "3": {"data": "2026-10-29", "status": "CANCELLED", "comissao_total": 9.0, "etiqueta": "viral",
              "itens": [{"nome": "Cancelado", "comissao": 9.0, "qtd": 1, "preco": 10.0}]},
    }
    texto = vendas.relatorio_privado(pedidos, datetime(2026, 11, 2, 9, 0))
    secao = texto.split("## Por faixa do preço de uma unidade (a compra por impulso)")[1].split("## ")[0]
    linhas = [linha for linha in secao.splitlines() if linha.startswith("| ") and "faixa" not in linha]
    assert [linha.split("|")[1].strip() for linha in linhas if not set(linha) <= set("|- ")] == [
        "até R$ 20", "acima de R$ 200", vendas.SEM_O_PRECO]
    assert "| até R$ 20 | 3 | R$ 3,00 | 30% | R$ 1,00 |" in secao
    assert "Cancelado" not in texto


def test_faixas_de_preco_semana_a_semana_desde_a_p405():
    # P405 1: a escolha segue como está, e o relatório cifrado acompanha as faixas de preço semana a semana, desde
    # 14/12/2026, com a comissão sem o produto que mais rendeu na faixa (a faixa que vende por um só que viralizou).
    pedidos = {
        "antes": {"data": "2026-12-12", "status": "COMPLETED", "comissao_total": 5.0, "etiqueta": "viral",
                  "itens": [{"id": "1", "nome": "Velho", "comissao": 5.0, "qtd": 1, "preco": 10.0}]},
        "a": {"data": "2026-12-14", "status": "COMPLETED", "comissao_total": 7.0, "etiqueta": "viral",
              "itens": [{"id": "2", "nome": "Chinelo", "comissao": 6.0, "qtd": 2, "preco": 30.0},
                        {"id": "3", "nome": "Copo", "comissao": 1.0, "qtd": 1, "preco": 25.0}]},
        "b": {"data": "2026-12-16", "status": "PENDING", "comissao_total": 3.0, "etiqueta": "achadinhos-casa",
              "itens": [{"id": "2", "nome": "Chinelo", "comissao": 3.0, "qtd": 1, "preco": 30.0}]},
        "c": {"data": "2026-12-22", "status": "COMPLETED", "comissao_total": 40.0, "etiqueta": "viral",
              "itens": [{"id": "4", "nome": "Capacete", "comissao": 40.0, "qtd": 1, "preco": 250.0}]},
        "x": {"data": "2026-12-23", "status": "CANCELLED", "comissao_total": 9.0, "etiqueta": "viral",
              "itens": [{"id": "5", "nome": "Cancelado", "comissao": 9.0, "qtd": 1, "preco": 30.0}]},
    }
    texto = vendas.relatorio_privado(pedidos, datetime(2026, 12, 29, 9, 0))
    secao = texto.split("## Por faixa do preço, semana a semana, desde 14/12 (P405 1)")[1].split("## ")[0]
    linhas = [linha for linha in secao.splitlines() if linha.startswith("| ") and "semana" not in linha]
    assert linhas == ["| 14/12 | de R$ 20 a 50 | 4 | R$ 10,00 | 2 | R$ 1,00 |",
                      "| 21/12 | acima de R$ 200 | 1 | R$ 40,00 | 1 | R$ 0,00 |"]
    # Sem pedido desde 14/12, a seção diz que não há nenhum.
    vazio = vendas.relatorio_privado({"antes": pedidos["antes"]}, datetime(2026, 12, 15, 9, 0))
    assert "## Por faixa do preço, semana a semana, desde 14/12 (P405 1)\n\n(nenhum)" in vazio


def test_relatorio_semanal_por_canal_e_produto_sem_os_cancelados():
    pedidos = {
        "1": {"data": "2026-10-27", "status": "COMPLETED", "comissao_total": 4.0, "etiqueta": "viral",
              "itens": [{"nome": "Copo Térmico", "comissao": 4.0}]},
        "2": {"data": "2026-10-28", "status": "PENDING", "comissao_total": 2.0, "etiqueta": "achadinhos-casa",
              "itens": [{"nome": "Panela", "comissao": 2.0}]},
        "3": {"data": "2026-10-29", "status": "CANCELLED", "comissao_total": 9.0, "etiqueta": "viral", "itens": []},
        "4": {"data": "2026-10-29", "status": "PENDING", "comissao_total": 1.0, "etiqueta": "", "itens": []},
        "5": {"data": "2026-10-30", "status": "COMPLETED", "comissao_total": 5.0},      # de antes das etiquetas
        "6": {"data": "2026-11-02", "status": "COMPLETED", "comissao_total": 7.0, "etiqueta": "viral"},  # hoje
    }
    r = vendas.resumo(pedidos, "2026-10-26", "2026-11-01")
    assert r["canais"] == {"viral": {"pedidos": 1, "comissao": 4.0, "confirmada": 4.0},
                           "achadinhos": {"pedidos": 1, "comissao": 2.0, "confirmada": 0.0},
                           "": {"pedidos": 1, "comissao": 1.0, "confirmada": 0.0}}
    assert r["produtos"][0] == ("Copo Térmico", 1, 4.0) and r["sem_dados"] == 1
    texto = vendas.texto_semanal(pedidos, AGORA)
    assert "26/10 a 01/11" in texto and "Viral (Espião)" in texto and "R$ 4,00 (57%)" in texto
    assert "Total: <b>R$ 7,00</b>" in texto and "Copo Térmico" in texto and "+1 pedido(s) de antes" in texto
    assert "ainda sem vendas" in vendas.texto_semanal({}, AGORA).casefold()


def test_pedido_novo_guarda_a_etiqueta_e_os_produtos(bm):
    conversoes = [{"purchaseTime": 1761300000, "totalCommission": "4", "shopeeCommissionCapped": "3",
                   "sellerCommission": "1", "utmContent": "viral----",
                   "orders": [{"orderId": "A1", "orderStatus": "PENDING",
                               "items": [{"itemId": 5, "itemName": "Copo", "qty": 1, "itemTotalCommission": "4"}]}]}]
    bm.processar_e_salvar_pedidos_api(conversoes)
    pedido = bm.ler_banco_pedidos()["A1"]
    assert pedido["etiqueta"] == "viral" and pedido["itens"][0]["nome"] == "Copo"
    # O relatório antigo (sem utmContent) não apaga a etiqueta já guardada.
    sem = [dict(conversoes[0], orders=[{"orderId": "A1", "orderStatus": "COMPLETED"}])]
    del sem[0]["utmContent"]
    bm.processar_e_salvar_pedidos_api(sem)
    pedido = bm.ler_banco_pedidos()["A1"]
    assert pedido["etiqueta"] == "viral" and pedido["status"] == "COMPLETED"


def test_relatorio_recusado_volta_ao_de_antes_sem_parar_o_financeiro(bm, monkeypatch):
    consultas = []

    class Resposta:
        status = 200

        def __init__(self, corpo):
            self.corpo = corpo

        async def text(self):
            return json.dumps(self.corpo)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    class Sessao:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        def post(self, url, headers=None, data=None):
            consulta = json.loads(data)["query"]
            consultas.append("utmContent" in consulta)
            if "utmContent" in consulta:
                return Resposta({"errors": [{"message": "Cannot query field utmContent"}]})
            return Resposta({"data": {"conversionReport": {"nodes": [{"purchaseTime": 1, "orders": []}]}}})

    async def sem_espera(s):
        return None

    monkeypatch.setattr(bm, "SHOPEE_APP_ID", "1")
    monkeypatch.setattr(bm, "SHOPEE_APP_SECRET", "2")
    monkeypatch.setattr(bm.aiohttp, "ClientSession", Sessao)
    monkeypatch.setattr(bm.asyncio, "sleep", sem_espera)
    monkeypatch.setattr(bm, "_relatorio_completo", True)
    nos = rodar(bm.buscar_dados_financeiros_shopee(3))
    assert consultas == [True, False] and len(nos) == 1


def _pedido(data, *itens, status="COMPLETED"):
    return {"data": data, "status": status, "etiqueta": "", "comissao_total": 0,
            "itens": [{"id": item, "nome": "Produto", "qtd": 1, "comissao": comissao} for item, comissao in itens]}


def _pedidos_no_preco(dia, preco, ficam, caem, letra):
    """ficam pedidos que valeram e caem cancelados ou sem pagar, de um produto deste preço."""
    return {f"{letra}{n}": {"data": dia, "status": "COMPLETED" if n < ficam else ("CANCELLED", "UNPAID")[n % 2],
                            "itens": [{"id": letra, "preco": preco}]} for n in range(ficam + caem)}


def test_a_parte_dos_pedidos_que_fica_e_medida_por_dia_nos_pedidos_dele(monkeypatch):
    # P473 1 (26/12/2026): acima de R$ 200, 6 de cada 10 pedidos caem; até R$ 200, de 2 a 3. A conta é dos últimos 90 dias, até ontem.
    pedidos = {**_pedidos_no_preco("2026-11-01", 320.0, 20, 30, "a"), **_pedidos_no_preco("2026-10-10", 200.0, 45, 15, "b"),
               **_pedidos_no_preco("2026-07-01", 500.0, 90, 0, "velho"), **_pedidos_no_preco("2026-11-02", 500.0, 90, 0, "hoje"),
               "sem_preco": _pedido("2026-11-01", ("9", 5.0))}
    assert vendas.medir_a_parte_que_fica(pedidos, AGORA) == {vendas.CAROS: 0.4, vendas.BARATOS: 0.75}
    # Com poucos pedidos, a de quando ele respondeu.
    assert vendas.medir_a_parte_que_fica(_pedidos_no_preco("2026-11-01", 320.0, 39, 0, "a"), AGORA) == vendas.QUANDO_ELE_RESPONDEU
    # Uma medida por dia, guardada: o pedido novo entra na do dia seguinte.
    import db
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("banco_pedidos", _pedidos_no_preco("2026-11-01", 320.0, 10, 40, "a"))
    assert (vendas.parte_que_fica(200.01, AGORA), vendas.parte_que_fica(200, AGORA), vendas.parte_que_fica(None, AGORA)) == (0.2, 0.75, 0.75)
    db.salvar_config("banco_pedidos", _pedidos_no_preco("2026-11-01", 320.0, 40, 10, "a"))
    assert vendas.parte_que_fica(320.0, AGORA) == 0.2 and vendas.parte_que_fica(320.0, AGORA + timedelta(days=1)) == 0.8


def test_a_mensagem_do_video_diz_quando_muitos_pedidos_caem(monkeypatch):
    monkeypatch.setattr(vendas, "parte_que_fica", lambda preco: 0.34 if preco > 200 else 0.76)
    assert vendas.frase_do_que_fica(320.0).startswith(" Nesse preço, uns 7 de cada 10 pedidos são cancelados")
    assert vendas.frase_do_que_fica(120.0) == "" and vendas.frase_do_que_fica(None) == ""
    caro, barato = {"preco": 320.0}, {"preco": 30.0}
    assert vendas.contagem_dos_caros([caro, barato, barato], barato) == "; acima de R$ 200: 1 de 3, o escolhido não"
    assert vendas.contagem_dos_caros([barato, {"preco": None}], barato) == ""


def test_vendas_dos_produtos_a_mais_contam_do_dia_do_post_em_diante():
    # A medição da P73: as vendas do produto do vídeo e dos produtos a mais (o mesmo item de
    # outras lojas), cada um só a partir do dia do post dele, sem os cancelados.
    postados = [("2026-10-30", [{"item": "1", "a_mais": False}, {"item": "2", "a_mais": True}]),
                ("2026-10-31", [{"item": "3", "a_mais": False}, {"item": "2", "a_mais": True}])]
    pedidos = {"a": _pedido("2026-10-29", ("2", 5.0)),            # antes do post: não conta
               "b": _pedido("2026-10-30", ("1", 2.0)),
               "c": _pedido("2026-10-31", ("2", 3.0), ("9", 7.0)),  # o 9 não é de vídeo do robô
               "d": _pedido("2026-11-01", ("2", 4.0), status="CANCELLED"),
               "e": _pedido("2026-11-01", ("3", 1.5))}
    contas = vendas.vendas_dos_produtos_a_mais(pedidos, postados, "2026-10-29")
    assert contas == {"do_video": [2, 3.5], "a_mais": [1, 3.0]}
    assert vendas.vendas_dos_produtos_a_mais(pedidos, postados, "2026-10-29", "2026-10-30") == \
        {"do_video": [1, 2.0], "a_mais": [0, 0.0]}


def test_relatorio_da_semana_mostra_os_produtos_a_mais_so_quando_ha():
    pedidos = {"b": dict(_pedido("2026-10-30", ("1", 2.0)), comissao_total=2.0, etiqueta="canalafiliados"),
               "c": dict(_pedido("2026-10-31", ("2", 3.0)), comissao_total=3.0)}
    com = [("2026-10-30", [{"item": "1", "a_mais": False}, {"item": "2", "a_mais": True}])]
    texto = vendas.texto_semanal(pedidos, AGORA, com)
    assert "Produtos a mais da Shopee Vídeo" in texto
    assert "Dos produtos a mais: 1 venda(s), R$ 3,00" in texto and "Do produto do vídeo: 1 venda(s), R$ 2,00" in texto
    sem = [("2026-10-30", [{"item": "1", "a_mais": False}])]
    assert "Produtos a mais" not in vendas.texto_semanal(pedidos, AGORA, sem)
    assert "Produtos a mais" not in vendas.texto_semanal(pedidos, AGORA)


def test_relatorio_privado_por_canal_etiqueta_semana_dia_hora_e_produto():
    # P13: o Claude propõe o que cada robô prioriza com a comissão por canal, etiqueta, semana,
    # dia da semana, hora e produto, desde as etiquetas e até ontem, sem os cancelados (contados
    # à parte). O relatório tem nomes e valores: só sai cifrado.
    pedidos = {
        "1": {"data": "2026-10-27", "hora": "20:15", "status": "COMPLETED", "comissao_total": 4.0, "etiqueta": "viral",
              "itens": [{"id": "9", "nome": "Copo Térmico", "qtd": 2, "comissao": 4.0}]},
        "2": {"data": "2026-10-28", "status": "PENDING", "comissao_total": 2.0, "etiqueta": "achadinhos-casa",
              "itens": [{"id": "8", "nome": "Panela", "qtd": 1, "comissao": 2.0}]},
        "3": {"data": "2026-10-29", "status": "CANCELLED", "comissao_total": 9.0, "etiqueta": "viral", "itens": []},
        "4": {"data": "2026-11-01", "hora": "20:50", "status": "PENDING", "comissao_total": 1.0, "etiqueta": "viral",
              "itens": [{"id": "9", "nome": "Copo Térmico", "qtd": 1, "comissao": 1.0}]},
        "5": {"data": "2026-10-30", "status": "COMPLETED", "comissao_total": 5.0},      # de antes das etiquetas
        "6": {"data": "2026-11-02", "status": "COMPLETED", "comissao_total": 7.0, "etiqueta": "viral"},  # hoje
    }
    texto = vendas.relatorio_privado(pedidos, AGORA)
    assert "até 01/11 (sem os de hoje). Pedidos de antes das etiquetas, fora da conta: 1." in texto
    assert "De 27/10 a 01/11: 3 pedido(s) valendo, R$ 7,00 de comissão (R$ 4,00 confirmada); 1 cancelado(s)" in texto
    assert "| Viral (Espião) | 2 | R$ 5,00 | 71% | R$ 4,00 | 1 |" in texto
    assert "| Achadinhos (garimpo de ofertas) | 1 | R$ 2,00 | 29% | R$ 0,00 | 0 |" in texto
    assert "| achadinhos-casa | 1 | R$ 2,00 |" in texto
    assert "| 26/10 | 3 | R$ 7,00 | Viral (Espião) R$ 5,00, Achadinhos (garimpo de ofertas) R$ 2,00 |" in texto
    assert "| terça | 1 | R$ 4,00 |" in texto and "| domingo | 1 | R$ 1,00 |" in texto
    assert "## Por hora da compra (2 de 3 pedido(s) com a hora guardada)" in texto and "| 20h | 2 | R$ 5,00 |" in texto
    assert "| Copo Térmico | 2 | 3 | R$ 5,00 | Viral (Espião) |" in texto
    assert "| 29/10 | 0 | R$ 0,00 | 1 |" in texto
    assert "Nenhum pedido com etiqueta ainda." in vendas.relatorio_privado({}, AGORA)


def test_relatorio_privado_separa_as_vendas_pela_origem_que_a_shopee_informa():
    # P223 (13/11): para saber se o que vende vem da Shopee Vídeo e de quais produtos, o relatório
    # privado soma cada produto vendido pela origem (o channelType de cada item), sem os cancelados; o
    # pedido guardado antes de o bot ler o campo fica como não informada.
    pedidos = {
        "1": {"data": "2026-10-27", "status": "COMPLETED", "comissao_total": 6.0, "etiqueta": "",
              "itens": [{"id": "1", "nome": "Copo Térmico", "qtd": 2, "comissao": 4.0, "tipo": "Shopee Video"},
                        {"id": "2", "nome": "Panela", "qtd": 1, "comissao": 2.0, "tipo": "Social Media"}]},
        "2": {"data": "2026-10-28", "status": "PENDING", "comissao_total": 3.0, "etiqueta": "viral",
              "itens": [{"id": "3", "nome": "Garrafa", "qtd": 1, "comissao": 3.0, "tipo": "Shopee Video"}]},
        "3": {"data": "2026-10-29", "status": "CANCELLED", "comissao_total": 9.0, "etiqueta": "",
              "itens": [{"id": "1", "nome": "Copo Térmico", "qtd": 1, "comissao": 9.0, "tipo": "Shopee Video"}]},
        "4": {"data": "2026-10-30", "status": "COMPLETED", "comissao_total": 1.0, "etiqueta": "",
              "itens": [{"id": "4", "nome": "Toalha", "qtd": 1, "comissao": 1.0}]},
    }
    texto = vendas.relatorio_privado(pedidos, AGORA)
    assert "## Por origem da venda (o tipo de canal que a Shopee informa em cada produto)" in texto
    assert "| Shopee Video | 3 | R$ 7,00 | Copo Térmico R$ 4,00; Garrafa R$ 3,00 |" in texto
    assert "| Social Media | 1 | R$ 2,00 | Panela R$ 2,00 |" in texto
    assert f"| {vendas.SEM_ORIGEM} | 1 | R$ 1,00 | Toalha R$ 1,00 |" in texto
    assert texto.index("| Shopee Video |") < texto.index("| Social Media |") < texto.index(f"| {vendas.SEM_ORIGEM} |")


def test_relatorio_privado_diz_o_produto_novo_e_o_que_parou_na_semana():
    # P195 (análise de segunda, 30/11/2026): a comissão da semana caiu com mais pedidos, e o total por produto não
    # dizia qual começou a vender e qual parou. Cada produto da semana de ontem e da anterior vem com os pedidos e a
    # comissão de cada uma e a situação; o cancelado e o pedido de hoje não contam.
    def pedido(data, nome, comissao, tipo="Shopee Video", status="COMPLETED"):
        return {"data": data, "status": status, "comissao_total": comissao, "etiqueta": "",
                "itens": [{"id": nome, "nome": nome, "qtd": 1, "comissao": comissao, "tipo": tipo}]}
    pedidos = {"1": pedido("2026-10-20", "Capacete", 40.0), "2": pedido("2026-10-21", "Chinelo", 3.0),
               "3": pedido("2026-10-28", "Chinelo", 3.0), "4": pedido("2026-10-27", "Placa", 1.0),
               "5": pedido("2026-10-10", "Copo", 2.0, tipo=None), "6": pedido("2026-10-30", "Copo", 2.0, tipo=None),
               "7": pedido("2026-10-05", "Antigo", 5.0),
               "8": pedido("2026-10-29", "Capacete", 40.0, status="CANCELLED"),
               "9": pedido("2026-11-02", "Capacete", 40.0)}
    texto = vendas.relatorio_privado(pedidos, AGORA)
    assert "## Produtos da semana de 26/10 (até 01/11) e da anterior (4 de 4)" in texto
    assert "Na última: 3 produto(s) com venda, 1 novo(s) (R$ 1,00). Da anterior, 1 pararam (R$ 40,00 nela)." in texto
    linhas = ["| Chinelo | Shopee Video | 1 pedido(s), R$ 3,00 | 1 pedido(s), R$ 3,00 | continua |",
              f"| Copo | {vendas.SEM_ORIGEM} | - | 1 pedido(s), R$ 2,00 | voltou |",
              "| Placa | Shopee Video | - | 1 pedido(s), R$ 1,00 | novo |",
              "| Capacete | Shopee Video | 1 pedido(s), R$ 40,00 | - | parou |"]
    assert [texto.index(linha) for linha in linhas] == sorted(texto.index(linha) for linha in linhas)
    assert "| Antigo |" not in texto.split("## Produtos da semana")[1].split("## Por dia")[0]


def test_pedido_guarda_a_hora_da_compra(bm):
    # P13: a conta por hora precisa da hora da compra, que a API manda (purchaseTime). O pedido
    # novo a guarda, e o que já estava no banco sem ela ganha a hora quando a Shopee o manda de novo.
    quando = int(datetime(2026, 11, 3, 21, 7, tzinfo=fuso_horario).timestamp())
    conversoes = [{"purchaseTime": quando, "totalCommission": "4", "shopeeCommissionCapped": "3",
                   "sellerCommission": "1", "utmContent": "viral----",
                   "orders": [{"orderId": "H1", "orderStatus": "PENDING", "items": []}]}]
    bm.processar_e_salvar_pedidos_api(conversoes)
    assert bm.ler_banco_pedidos()["H1"]["hora"] == "21:07"
    banco = bm.ler_banco_pedidos()
    del banco["H1"]["hora"]
    bm.salvar_banco_pedidos(banco)
    bm.processar_e_salvar_pedidos_api(conversoes)
    assert bm.ler_banco_pedidos()["H1"]["hora"] == "21:07"


def test_as_punicoes_vao_ao_relatorio_uma_por_linha_da_mais_velha_a_mais_nova():
    # 22/12/2026: as visualizações dos posts do robô caíram a um terço no começo de novembro; com a data de cada punição
    # ao lado, dá para ver se foi por elas.
    import apelacoes_shopee_video as apelacoes
    apelacoes.guardar("Produto Irrelevante", "03/11/2026 09:10:00", "Recusado", titulo="Copo; térmico",
                      postado_em="02/11/2026 10:00:00", rascunho=7, texto="O vídeo mostra o copo; ele é azul")
    apelacoes.guardar("Conteúdo repetido", "31/10/2026 18:00:00", "Apelo em Progresso")
    linhas = vendas.texto_das_punicoes(apelacoes.todas()).splitlines()
    assert linhas[0] == vendas.TITULO_DAS_PUNICOES and linhas[2].startswith("data;tipo;")
    # Com o texto do recurso de cada uma, para o Claude aprender o que a Shopee aceita (pedido do Rafael de 26/12/2026).
    assert linhas[3:] == ["2026-10-31;Conteúdo repetido;;não;Apelo em Progresso;;recorrida;;;;",
                          "2026-11-03;Produto Irrelevante;02/11/2026 10:00:00;sim;Recusado;;recusada;;;Copo, térmico;O vídeo mostra o "
                          "copo, ele é azul"]


def test_relatorio_cifrado_so_abre_com_a_chave_do_registro_privado(monkeypatch, tmp_path):
    # O relatório privado sai do servidor só cifrado (vendas.yml), com a chave que o Claude tem.
    import db
    import registro_privado
    from conftest import inserir
    monkeypatch.setattr(registro_privado, "CHAVE_ARQUIVO", str(tmp_path / "chave"))
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    inserir("CREATE TABLE IF NOT EXISTS historico_metricas (data TEXT, chave TEXT, valor INTEGER, "
            "PRIMARY KEY (data, chave))")
    inserir("INSERT INTO historico_metricas (data, chave, valor) VALUES ('2026-10-27', 'membros_viral', 400)")
    db.salvar_config("banco_pedidos", {"1": {"data": "2026-10-27", "status": "COMPLETED", "comissao_total": 4.0,
                                             "etiqueta": "viral", "itens": [{"nome": "Copo Térmico", "comissao": 4.0}]}})
    texto = vendas.cifrado()
    # O cifrado tem só as letras do base64, sorteadas a cada vez: um pedaço curto do nome pode aparecer
    # nele por acaso. O nome inteiro, com o espaço e o acento que o base64 não tem, nunca.
    assert texto.startswith("gAAAAA") and set(texto) <= set(string.ascii_letters + string.digits + "-_=")
    assert "Copo Térmico" not in texto
    aberto = registro_privado.abrir(texto, registro_privado.chave().decode("ascii"))
    assert "# Vendas por canal (P13)" in aberto and "Copo Térmico" in aberto
    assert "# Tendência dos vídeos da fonte (P135)" in aberto
    # A comparação dos vídeos em uso e parados (P374 1) vem depois, também sem nenhum post anotado, e o tamanho dos
    # canais no fim.
    partes = aberto.split(vendas.TITULO_DO_EM_USO)
    assert len(partes) == 2 and "Nenhum post anotado ainda." in partes[1]
    em_uso, tamanho = partes[1].split(vendas.TITULO_DO_TAMANHO)
    # Os posts do robô em números e as punições fecham o relatório, também sem nenhum.
    numeros, punicoes = tamanho.split(vendas.TITULO_DOS_NUMEROS)[1].split(vendas.TITULO_DAS_PUNICOES)
    assert numeros.rstrip().endswith(";letras;destaques;produto") and punicoes.rstrip().endswith(";titulo_do_video;texto_do_recurso")
    # Os posts de cada semana ao lado das vendas vêm logo antes do tamanho, também sem nenhum post.
    em_uso, posts = em_uso.split(vendas.TITULO_DOS_POSTS)
    assert "| 0 | 0 | 0 | 0 | R$ 0,00 |" in posts and "Não entrou" not in posts
    assert "| Viral | 400 | 400 | 0 | 0 | 0,0 |" in tamanho
    # A comparação da voz (P443 1) vem entre a do em uso e o tamanho dos canais, também sem nenhum post.
    em_uso, narracao = em_uso.split(vendas.TITULO_DA_NARRACAO)
    narracao, rosto = narracao.split(vendas.TITULO_DO_ROSTO)
    assert "# " not in em_uso and "# " not in narracao and "Nenhum post na medição ainda." in narracao
    rosto, estilo = rosto.split(vendas.TITULO_DO_ESTILO)
    assert "# " not in rosto and "Nenhum post anotado ainda." in rosto
    assert "# " not in estilo and "Nenhum post com o estilo anotado ainda." in estilo


def test_vendas_dos_videos_em_uso_e_parados_contam_os_7_dias_de_cada_post():
    # Escolha do Rafael (11/12/2026, P374 1): a análise de segunda compara as vendas pelos vídeos dos posts com o produto
    # em uso e dos com ele parado: cada post conta os produtos dele vendidos pela Shopee Vídeo do dia do post até 6 dias
    # depois, até ontem, sem os cancelados, as vendas das redes e o post sem a marca da IA.
    video = vendas.ORIGEM_DO_VIDEO
    pedidos = {
        "a": {"data": "2026-12-02", "status": "COMPLETED", "itens": [{"id": "1", "qtd": 2, "comissao": 3.0,
                                                                     "tipo": video}]},
        "b": {"data": "2026-12-08", "status": "COMPLETED", "itens": [{"id": "1", "qtd": 1, "comissao": 1.5,
                                                                     "tipo": video}]},
        "c": {"data": "2026-12-03", "status": "COMPLETED", "itens": [{"id": "2", "qtd": 1, "comissao": 2.0,
                                                                     "tipo": "Social Medias"}]},
        "d": {"data": "2026-12-03", "status": "CANCELLED", "itens": [{"id": "1", "qtd": 5, "comissao": 9.0,
                                                                     "tipo": video}]},
        "e": {"data": "2026-12-10", "status": "PENDING", "itens": [{"id": "3", "qtd": 1, "comissao": 4.0,
                                                                   "tipo": video}]},
        "f": {"data": "2026-12-11", "status": "PENDING", "itens": [{"id": "3", "qtd": 7, "comissao": 9.0,
                                                                   "tipo": video}]},
    }
    posts = [("2026-12-01", "1", ["1"], "robo"), ("2026-12-01", "0", ["2"], "assistente"),
             ("2026-12-09", "0", ["3"], "robo"), ("2026-12-09", "1", ["9"], "assistente"),
             ("2026-12-09", "", ["3"], "robo")]
    contas = vendas.vendas_pelo_em_uso(pedidos, posts, "2026-12-10")
    assert contas["1"] == {"posts": 2, "robo": 1, "assistente": 1, "com_venda": 1, "unidades": 2, "comissao": 3.0,
                           "abertos": 1}
    assert contas["0"] == {"posts": 2, "robo": 1, "assistente": 1, "com_venda": 1, "unidades": 1, "comissao": 4.0,
                           "abertos": 1}
    agora = datetime(2026, 12, 11, 9, 0, tzinfo=fuso_horario)
    texto = vendas.texto_do_em_uso(pedidos, posts, agora)
    assert texto.startswith(vendas.TITULO_DO_EM_USO) and "até ontem (10/12)" in texto
    assert "| em uso | 2 (1 + 1) | 1 | 2 | R$ 3,00 | R$ 1,50 | 1 |" in texto
    assert "| parado | 2 (1 + 1) | 1 | 1 | R$ 4,00 | R$ 2,00 | 1 |" in texto
    assert "Nenhum post anotado ainda." in vendas.texto_do_em_uso(pedidos, posts[-1:], agora)


def test_a_comparacao_do_em_uso_nunca_escreve_na_saida_nem_derruba_o_relatorio(monkeypatch, capsys):
    # A saída padrão do "vendas.py cifrado" leva só o texto cifrado (vendas.yml): o que os módulos escrevem ao montar
    # a comparação da P374 1 vai para a de erros, e a falha vira uma linha com o tipo do erro.
    import robo_shopee_video
    agora = datetime(2026, 12, 11, 9, 0, tzinfo=fuso_horario)

    def escreve():
        print("conversa do módulo")
        return [("2026-12-09", "1", ["1"])]

    monkeypatch.setattr(robo_shopee_video, "posts_pelo_em_uso", escreve)
    assert "| em uso | 1 (1 + 0) |" in vendas._parte_do_em_uso({}, agora)
    saida = capsys.readouterr()
    assert saida.out == "" and "conversa do módulo" in saida.err

    def falha():
        raise RuntimeError("sem o banco")

    monkeypatch.setattr(robo_shopee_video, "posts_pelo_em_uso", falha)
    assert vendas._parte_do_em_uso({}, agora) == f"{vendas.TITULO_DO_EM_USO}\n\nNão entrou: RuntimeError.\n"


def test_a_comparacao_do_rosto_conta_como_a_do_em_uso_e_nunca_derruba_o_relatorio(monkeypatch, capsys):
    # 22/12/2026 (P449 1): só mede; os vídeos com o rosto de alguém e os outros, com as vendas pelos vídeos em 7 dias.
    import robo_shopee_video
    agora = datetime(2026, 12, 30, 9, 0, tzinfo=fuso_horario)
    pedidos = {"1": {"data": "2026-12-24", "status": "COMPLETED",
                     "itens": [{"id": "10", "qtd": 2, "comissao": 3.5, "tipo": vendas.ORIGEM_DO_VIDEO}]}}

    def postados():
        print("conversa do módulo")
        return [("2026-12-23", "1", ["10"]), ("2026-12-23", "0", ["11"])]

    monkeypatch.setattr(robo_shopee_video, "posts_pelo_rosto", postados)
    texto = vendas._parte_do_rosto(pedidos, agora)
    assert "| com o rosto de alguém | 1 (1 + 0) | 1 | 2 | R$ 3,50 |" in texto
    assert "| sem rosto | 1 (1 + 0) | 0 | 0 | R$ 0,00 |" in texto and capsys.readouterr().out == ""

    def falha():
        raise RuntimeError("sem o banco")

    monkeypatch.setattr(robo_shopee_video, "posts_pelo_rosto", falha)
    assert vendas._parte_do_rosto({}, agora) == f"{vendas.TITULO_DO_ROSTO}\n\nNão entrou: RuntimeError.\n"


def test_a_comparacao_dos_estilos_mostra_cada_edicao_e_nunca_derruba_o_relatorio(monkeypatch, capsys):
    # 22/12/2026 (P449 1): qual edição vende mais entre os vídeos que o Rafael posta.
    import assistente_shopee_video
    agora = datetime(2026, 12, 30, 9, 0, tzinfo=fuso_horario)
    pedidos = {"1": {"data": "2026-12-24", "status": "COMPLETED",
                     "itens": [{"id": "10", "qtd": 2, "comissao": 3.5, "tipo": vendas.ORIGEM_DO_VIDEO}]}}

    def postados():
        print("conversa do módulo")
        return [("2026-12-23", "zoeira", ["10"]), ("2026-12-23", "claude", ["11"]), ("2026-12-24", "zoeira", ["12"])]

    monkeypatch.setattr(assistente_shopee_video, "postados_pelo_estilo", postados)
    texto = vendas._parte_do_estilo(pedidos, agora)
    assert "| Zoeira | 2 (0 + 2) | 1 | 2 | R$ 3,50 | R$ 1,75 |" in texto and "| Normal | 0 (0 + 0) |" in texto
    assert "| a edição do Claude | 1 (0 + 1) | 0 |" in texto and capsys.readouterr().out == ""

    def falha():
        raise RuntimeError("sem o banco")

    monkeypatch.setattr(assistente_shopee_video, "postados_pelo_estilo", falha)
    assert vendas._parte_do_estilo({}, agora) == f"{vendas.TITULO_DO_ESTILO}\n\nNão entrou: RuntimeError.\n"


def test_vendidos_pelos_videos_contam_so_a_shopee_video_sem_os_cancelados():
    # Resposta do Rafael (27/11/2026, P317 1): a escolha dos fixados do Perfil pesa as unidades vendidas pelos vídeos
    # dele (a origem que a Shopee informa em cada produto), sem os pedidos cancelados ou sem pagamento.
    video, redes = vendas.ORIGEM_DO_VIDEO, "Social Medias"
    pedidos = {
        "1": {"data": "2026-11-25", "status": "COMPLETED",
              "itens": [{"id": "10", "qtd": 2, "tipo": video}, {"id": "11", "qtd": 1, "tipo": redes}]},
        "2": {"data": "2026-11-26", "status": "PENDING", "itens": [{"id": "10", "qtd": 1, "tipo": video}]},
        "3": {"data": "2026-11-26", "status": "CANCELLED", "itens": [{"id": "10", "qtd": 5, "tipo": video}]},
        "4": {"data": "2026-11-26", "status": "UNPAID", "itens": [{"id": "12", "qtd": 1, "tipo": video}]},
        "5": {"data": "2026-11-19", "status": "COMPLETED", "itens": [{"id": "10", "qtd": 7, "tipo": video}]},
        # Sem a quantidade, 1; o pedido de antes de o bot guardar a origem não conta.
        "6": {"data": "2026-11-27", "status": "PENDING", "itens": [{"id": "13", "tipo": video}, {"id": "14"}]},
    }
    assert vendas.vendidos_pelos_videos(pedidos, "2026-11-21") == {"10": 3, "13": 1}
    assert vendas.vendidos_pelos_videos(pedidos, "2026-11-19", ate="2026-11-25") == {"10": 9}
    assert vendas.vendidos_pelos_videos({}, "2026-11-21") == {}


def test_o_produto_e_achado_pelo_nome_do_cartao_do_video():
    # 25/12/2026: do vídeo que o Rafael postou à mão, o robô só tem o nome no cartão do produto, que o app pode cortar.
    video, redes = vendas.ORIGEM_DO_VIDEO, "Social Medias"

    def pedido(item, nome, qtd=1, tipo=video, data="2026-12-20"):
        return {"data": data, "status": "COMPLETED", "itens": [{"id": item, "nome": nome, "qtd": qtd, "tipo": tipo}]}
    pedidos = {
        "1": pedido("10", "Placa Pix Acrílico Personalizada Para Balcão Loja E Comércio", 2),
        "2": pedido("11", "Placa Pix Acrílico Personalizada Para Mesa Restaurante", 9),
        "3": pedido("12", "Chinelo Nuvem Slide Ortopédico", 3),
        "4": pedido("13", "Chinelo Nuvem Slide Ortopédico", 7, tipo=redes),
        "5": pedido("14", "Boné Liso Aba Curva", data="2026-09-01"),
    }

    def achar(nome):
        return vendas.item_pelo_nome(pedidos, nome, "2026-10-01")
    assert achar("placa pix acrilico personalizada para balcão loja e comércio 🔥") == "10"
    # Cortado antes da diferença, os dois servem: fica o que mais vendeu. Cortado depois dela, o certo.
    assert achar("Placa Pix Acrílico Personalizada Para…") == "11" and achar("Placa Pix Acrílico Personalizada Para Bal…") == "10"
    # Escrito um pouco diferente, com quase todas as palavras; e só o que os vídeos venderam desde o dia pedido.
    assert achar("Placa Pix Acrílico Personalizada Balcão Loja E Comércio") == "10"
    assert achar("Chinelo Nuvem Slide Ortopédico") == "12" and achar("Boné Liso Aba Curva") == ""
    assert achar("Chinelo Slide") == achar("Placa") == achar("") == achar("🔥") == ""


def test_pedido_sem_o_preco_volta_na_varredura_da_madrugada(bm, monkeypatch):
    agora = datetime.now(fuso_horario)

    def dia(n):
        return (agora - timedelta(days=n)).strftime("%Y-%m-%d")

    com_preco = [{"id": "1", "nome": "Copo", "qtd": 1, "comissao": 1.0, "preco": 19.9}]
    sem_preco = [{"id": "2", "nome": "Copo", "qtd": 1, "comissao": 1.0}]
    pedidos = {
        "A": {"data": dia(40), "status": "COMPLETED", "itens": sem_preco},      # volta: sem o preço, há 40 dias
        "B": {"data": dia(60), "status": "COMPLETED", "itens": com_preco},      # já tem o preço
        "C": {"data": dia(70), "status": "CANCELLED", "itens": sem_preco},      # cancelado não conta
        "D": {"data": dia(95), "status": "COMPLETED", "itens": sem_preco},      # fora dos 3 meses da API
        "E": {"data": dia(80), "status": "COMPLETED"},                          # de antes dos produtos no pedido
    }
    assert [sn for sn, p in pedidos.items() if vendas.falta_o_preco(p, agora)] == ["A"]

    pedidas = []

    async def api(dias):
        pedidas.append(dias)
        return []
    monkeypatch.setattr(bm, "buscar_dados_financeiros_shopee", api)
    bm.salvar_banco_pedidos(pedidos)
    rodar(bm.varredura_retroativa_pendentes())
    assert pedidas == [41]

    # Com o preço de todos, sem pendente, a varredura não pede nada à API.
    bm.salvar_banco_pedidos({"A": dict(pedidos["A"], itens=com_preco), "B": pedidos["B"]})
    rodar(bm.varredura_retroativa_pendentes())
    assert pedidas == [41]


def test_o_tamanho_dos_canais_poe_os_pedidos_de_cada_lugar_ao_lado_dos_membros_e_dos_posts():
    # A conferência de 14/12 (aula 30 do curso 7): os pedidos de cada canal pelo lugar do clique (o link do canal,
    # a isca e a segunda chance dele), ao lado dos membros e dos posts da foto das 23:50, para ver se um canal vende
    # bem menos do que o tamanho dele.
    agora = datetime(2026, 12, 14, 9, 0, tzinfo=fuso_horario)
    metricas = {("membros_principal", "2026-11-10"): 900, ("membros_principal", "2026-12-13"): 1000,
                ("membros_viral", "2026-12-13"): 400, ("posts_dia_viral", "2026-12-12"): 12,
                ("posts_dia_viral", "2026-12-13"): 10, ("posts_dia_viral", "2026-11-01"): 99,
                ("posts_dia_principal", "2026-12-13"): 5}
    pedidos = {"a": dict(_pedido("2026-12-10"), etiqueta="viral"),
               "b": dict(_pedido("2026-12-11"), etiqueta="isca-viral"),
               "c": dict(_pedido("2026-12-12"), etiqueta="chance-viral"),
               "d": dict(_pedido("2026-12-12", status="CANCELLED"), etiqueta="viral"),
               "e": dict(_pedido("2026-12-14"), etiqueta="viral"),              # hoje: fica para amanhã
               "f": dict(_pedido("2026-11-01"), etiqueta="viral"),              # antes do período
               "g": dict(_pedido("2026-12-05"), etiqueta="canalafiliados"),
               "h": _pedido("2026-12-05")}                                       # sem etiqueta: não conta
    texto = vendas.texto_do_tamanho(pedidos, metricas, agora)
    assert texto.startswith(vendas.TITULO_DO_TAMANHO)
    assert "| Canal Afiliados | 1000 | 900 | 5 | 1 | 1,0 |" in texto
    assert "| Viral | 400 | 400 | 22 | 3 | 7,5 |" in texto
    assert "| Grupo Público | - | - | 0 | 0 | - |" in texto
    # Os membros no fim de cada mês: quanto cada canal cresceu (os convites da divulgação pararam em outubro).
    assert "| 11/2026 | 900 | - | - |" in texto and "| 12/2026 | 1000 | 400 | - |" in texto
    # Os posts de cada semana, para ler ao lado dos cliques: a queda pode ser de vídeos ou de cliques por vídeo.
    assert "| 26/10 | - | 99 | - |" in texto and "| 07/12 | 5 | 22 | - |" in texto


def test_o_tamanho_dos_canais_sem_a_tabela_das_metricas_nao_derruba_o_relatorio():
    agora = datetime(2026, 12, 14, 9, 0, tzinfo=fuso_horario)
    assert "Não entrou: " in vendas._parte_do_tamanho({}, agora)


def test_os_posts_de_cada_semana_ficam_ao_lado_das_vendas_pelos_videos():
    # 22/12/2026: 94% da comissão vem dos vídeos, e, com o celular só no curso, quem posta é o Rafael. A tabela mostra
    # quantos vídeos foram ao ar em cada semana (do robô e à mão) e o que os vídeos venderam nela.
    agora = datetime(2026, 12, 22, 9, 0, tzinfo=fuso_horario)
    video = {"tipo": vendas.ORIGEM_DO_VIDEO, "qtd": 2, "comissao": 5.0}
    pedidos = {"a": {"data": "2026-12-15", "status": "COMPLETED", "itens": [video, {"tipo": "Social Medias", "qtd": 9}]},
               "b": {"data": "2026-12-21", "status": "COMPLETED", "itens": [video]},
               "c": {"data": "2026-12-22", "status": "COMPLETED", "itens": [video]},          # hoje: fica para amanhã
               "d": {"data": "2026-12-16", "status": "CANCELLED", "itens": [video]}}
    texto = vendas.texto_dos_posts(
        pedidos, ["2026-12-14 10:00:00", "2026-12-20 23:00:00", "2025-01-01 10:00:00"],
        ["2026-12-15 09:00:00", "2026-12-21 09:00:00", "2026-12-22 08:00:00"], [None, "2026-12-15 12:00:00"], agora,
        ["2026-12-16 20:00:00", None])
    assert texto.startswith(vendas.TITULO_DOS_POSTS) and "até ontem (21/12)" in texto
    assert "| 14/12 | 2 | 1 | 1 | 1 | 2 | R$ 5,00 |" in texto
    assert "| 21/12 | 0 | 1 | 0 | 0 | 2 | R$ 5,00 |" in texto
    assert texto.count("\n| ") == vendas.SEMANAS_DOS_POSTS + 1                                # o cabeçalho e as semanas


def test_os_posts_de_cada_semana_saem_do_banco_sem_os_videos_dos_amigos():
    from conftest import inserir
    agora = datetime(2026, 12, 22, 9, 0, tzinfo=fuso_horario)
    assert "Não entrou: " in vendas._parte_dos_posts({}, agora)       # sem as tabelas, uma linha, e o resto sai
    inserir("CREATE TABLE IF NOT EXISTS shopee_video_rascunhos (estado TEXT, postado_em TEXT)")
    inserir("CREATE TABLE IF NOT EXISTS shopee_video_enviados (status TEXT, enviado_em TEXT, postado_em TEXT, amigo TEXT, "
            "no_ar_em TEXT)")
    inserir("INSERT INTO shopee_video_rascunhos VALUES ('postado', '2026-12-15 10:00:00'), ('recusado', NULL)")
    # O marcado com o Postei ✅ que a leitura do Perfil também achou conta uma vez só (P457 1).
    inserir("INSERT INTO shopee_video_enviados VALUES "
            "('enviado', '2026-12-15 10:00:00', '2026-12-15 11:00:00', NULL, '2026-12-15 20:00:00'), "
            "('enviado', '2026-12-15 10:00:00', NULL, '42', NULL), ('sem_edicao', '2026-12-15 10:00:00', NULL, '', NULL)")
    parte = vendas._parte_dos_posts({}, agora)
    assert "| 14/12 | 1 | 1 | 1 | 0 | 0 | R$ 0,00 |" in parte
    # O vídeo de um amigo também fica fora da tabela das horas.
    assert vendas.TITULO_DAS_HORAS in parte and "| 8h às 11h | 1 | 1 | 100% | 60 min | 0 |" in parte


def test_as_visualizacoes_do_perfil_saem_por_semana_e_por_estilo_no_relatorio():
    # P457 1 (23/12/2026): se os vídeos voltam a aparecer para mais gente e que estilo as pessoas mais veem.
    assert vendas.texto_das_visualizacoes(None, [], []) == f"{vendas.TITULO_DAS_VISUALIZACOES}\n\nNenhuma leitura ainda.\n"
    ultima = {"em": "2026-12-28 08:10:00", "videos": 34, "novos": 2, "dele": 5}
    texto = vendas.texto_das_visualizacoes(ultima, [("2026-12-21", 4, {1: (3, 40.0), 3: (2, 100.5)})],
                                           [("zoeira", 2, {1: (2, 61), 3: (0, None)})])
    assert "34 vídeo(s) na grade, 2 novo(s), 5 dos mandados a ele" in texto
    assert "| 21/12 | 4 | 40 (3 lidos) | 100 (2 lidos) |" in texto and "| zoeira | 2 | 61 (2 lidos) | - |" in texto
    assert "abertura" not in texto
    # Que abertura da frase as pessoas mais veem, a do produto, a do lugar dele ou a da frase (01/01/2027).
    com_elas = vendas.texto_das_visualizacoes(ultima, [], [], [("onda", 3, {1: (3, 70), 3: (1, 80)})],
                                              [("o lugar onde ele é usado", 3, {1: (3, 70), 3: (1, 80)})])
    assert "| onda | 3 | 70 (3 lidos) | 80 (1 lidos) |" in com_elas and "| o lugar onde ele é usado | 3 | 70" in com_elas
    so_a_primeira = vendas.texto_das_visualizacoes(ultima, [], [])
    assert "Nenhum vídeo novo desde a 1ª leitura." in so_a_primeira and "Nenhum achado no Perfil ainda." in so_a_primeira
    assert vendas._parte_das_visualizacoes() == f"{vendas.TITULO_DAS_VISUALIZACOES}\n\nNenhuma leitura ainda.\n"


def test_a_grade_do_perfil_sai_na_ordem_no_relatorio():
    # 23/12/2026: os vídeos que o Rafael postou à mão, também os de antes do robô, ao lado dos do robô.
    assert vendas.texto_da_grade([]) == ""
    video = {"em": "2026-12-24 08:10:00", "fixado": False, "postado_em": ""}
    texto = vendas.texto_da_grade([
        dict(video, posicao=0, vistas=3400, fixado=True, de_quem="à mão", produto=False, sem_produto_desde="2026-12-20 08:10:00"),
        dict(video, posicao=1, vistas=35, de_quem="robô", postado_em="2026-11-25 10:00:00"),
        dict(video, posicao=2, vistas=45, de_quem="robô", postado_em="2026-11-24 10:00:00"),
        dict(video, posicao=3, vistas=None, de_quem="à mão")])
    assert "| fixado, à mão | 1 | 3400 | 3400 |" in texto and "| robô | 2 | 40 | 45 |" in texto
    assert "\n1;3400;à mão;1;;2026-12-24;0;2026-12-20\n2;35;robô;0;2026-11-25 10:00;2026-12-24;;\n" in texto
    assert "\n4;;à mão;0;;2026-12-24;;\n" in texto


def test_a_hora_em_que_o_rafael_mais_posta_os_videos_que_recebe():
    # 22/12/2026: com o celular só no curso (P448 3), quem posta é o Rafael, e só uma parte dos mandados vira post. A
    # tabela mostra em que horas eles viram, para o assistente mandar nelas.
    agora = datetime(2026, 12, 22, 9, 0, tzinfo=fuso_horario)
    envios = [("2026-12-20 09:00:00", "2026-12-20 09:30:00"), ("2026-12-20 10:00:00", "2026-12-20 18:00:00"),
              ("2026-12-20 10:30:00", None), ("2026-12-21 15:00:00", ""), ("2026-12-21 23:59:59", "2026-12-22 00:09:00"),
              ("2026-10-01 09:00:00", "2026-10-01 09:10:00"), (None, None)]
    texto = vendas.texto_das_horas_do_envio(envios, agora)
    assert "| 8h às 11h | 3 | 2 | 67% | 480 min | 1 |" in texto
    assert "| 14h às 17h | 1 | 0 | 0% | - | 0 |" in texto and "| 17h às 20h | 0 | 0 | - | - | 1 |" in texto
    assert "| 20h às 24h | 1 | 1 | 100% | 10 min | 0 |" in texto and "| 0h às 8h | 0 | 0 | - | - | 1 |" in texto
    # As faixas cobrem o dia inteiro, e a tabela sai junto da dos posts de cada semana.
    assert [hora for de, ate in vendas.FAIXAS_DA_HORA for hora in range(de, ate)] == list(range(24))


def test_vendas_dos_videos_com_a_voz_e_na_vez_da_musica_contam_os_7_dias_de_cada_post():
    # Escolha do Rafael (21/12/2026, P443 1): "se a voz vender mais aí vc pergunta novamente me mostrando os dados". A
    # análise de segunda compara as vendas pelos vídeos dos posts sem fala com a voz de IA e dos na vez da música,
    # como a da P374 1; o post fora da medição (com fala, a vez vazia) fica de fora.
    video = vendas.ORIGEM_DO_VIDEO
    pedidos = {
        "a": {"data": "2026-12-02", "status": "COMPLETED", "itens": [{"id": "1", "qtd": 2, "comissao": 3.0,
                                                                     "tipo": video}]},
        "b": {"data": "2026-12-03", "status": "COMPLETED", "itens": [{"id": "2", "qtd": 1, "comissao": 1.0,
                                                                     "tipo": video}]},
    }
    posts = [("2026-12-01", "voz", ["1"], "robo"), ("2026-12-01", "musica", ["2"], "assistente"),
             ("2026-12-01", "", ["1"], "robo")]
    agora = datetime(2026, 12, 11, 9, 0, tzinfo=fuso_horario)
    texto = vendas.texto_da_narracao(pedidos, posts, agora)
    assert texto.startswith(vendas.TITULO_DA_NARRACAO) and "até ontem (10/12)" in texto
    assert "| com a voz de IA | 1 (1 + 0) | 1 | 2 | R$ 3,00 | R$ 3,00 | 0 |" in texto
    assert "| na vez da música | 1 (0 + 1) | 1 | 1 | R$ 1,00 | R$ 1,00 | 0 |" in texto
    assert "Nenhum post na medição ainda." in vendas.texto_da_narracao(pedidos, posts[-1:], agora)


def test_a_comparacao_da_voz_entra_no_relatorio_sem_derrubar_nada(monkeypatch, capsys):
    import assistente_shopee_video
    import robo_shopee_video
    agora = datetime(2026, 12, 11, 9, 0, tzinfo=fuso_horario)

    def escreve():
        print("conversa do módulo")
        return [("2026-12-09", "voz", ["1"])]

    monkeypatch.setattr(robo_shopee_video, "posts_pela_narracao", escreve)
    monkeypatch.setattr(assistente_shopee_video, "postados_pela_narracao", lambda: [("2026-12-09", "musica", ["2"])])
    parte = vendas._parte_da_narracao({}, agora)
    assert "| com a voz de IA | 1 (1 + 0) |" in parte and "| na vez da música | 1 (0 + 1) |" in parte
    saida = capsys.readouterr()
    assert saida.out == "" and "conversa do módulo" in saida.err

    def falha():
        raise RuntimeError("sem o banco")

    monkeypatch.setattr(robo_shopee_video, "posts_pela_narracao", falha)
    assert vendas._parte_da_narracao({}, agora) == f"{vendas.TITULO_DA_NARRACAO}\n\nNão entrou: RuntimeError.\n"


def _venda(data, item, nome, comissao, qtd=1, status="COMPLETED"):
    return {"data": data, "status": status, "comissao_total": comissao,
            "itens": [{"id": item, "nome": nome, "qtd": qtd, "comissao": comissao}]}


def test_os_campeoes_trazem_a_ultima_venda_e_as_ultimas_semanas():
    agora = datetime(2026, 12, 22, 9, 0)
    pedidos = {"a": _venda("2026-12-01", "11", "Capacete", 39.0), "b": _venda("2026-11-20", "11", "Capacete", 39.0),
               "c": _venda("2026-12-20", "22", "Chinelo", 4.0, qtd=2), "d": _venda("2026-12-21", "22", "Chinelo", 4.0),
               "e": _venda("2026-12-22", "22", "Chinelo", 4.0),             # hoje ainda não conta
               "f": _venda("2026-12-19", "33", "Cancelado", 90.0, status="CANCELLED")}
    lista = vendas.campeoes(pedidos, agora)
    assert [(c["id"], c["unidades"], c["comissao"], c["ultima"]) for c in lista] == [
        ("11", 2, 78.0, "2026-12-01"), ("22", 3, 8.0, "2026-12-21")]
    assert lista[1]["semanas"] == {"2026-12-14": 2, "2026-12-21": 1}
    texto = vendas.texto_dos_campeoes(lista, {"11": {}, "22": {"preco": 29.9, "nota": 4.8, "vendidos": 9000,
                                                               "porcento": 13.5}}, agora)
    assert "| produto | unidades | comissão | última venda | 23/11 | 30/11 | 07/12 | 14/12 | 21/12 |" in texto
    assert "| Capacete | 2 | R$ 78,00 | 01/12 | 0 | 1 | 0 | 0 | 0 | NÃO ESTÁ MAIS À VENDA |" in texto
    assert "R$ 29,90, nota 4.8, 9000 vendidos, paga 13.5% no vídeo" in texto
    assert "a API não respondeu" in vendas.texto_dos_campeoes(lista, {}, agora)


def test_a_situacao_do_anuncio_separa_o_que_sumiu_do_que_nao_respondeu(monkeypatch):
    import api_shopee
    respostas = {"1": (True, {"itemId": 1, "priceMin": "29.9", "ratingStar": "4.8", "sales": 90,
                              "commissionRate": "0.15", "sellerCommissionRate": "0.12"}),
                 "2": (True, None), "3": (False, None), "4": (True, {"itemId": 99})}

    async def consultar(_loja, item, _campos):
        return respostas[item]
    monkeypatch.setattr(api_shopee, "_consultar_um_produto", consultar)
    assert rodar(api_shopee.situacao_do_anuncio("1")) == {"preco": 29.9, "nota": 4.8, "vendidos": 90, "porcento": 13.5}
    assert rodar(api_shopee.situacao_do_anuncio("2")) == {} and rodar(api_shopee.situacao_do_anuncio("4")) == {}
    assert rodar(api_shopee.situacao_do_anuncio("3")) is None and rodar(api_shopee.situacao_do_anuncio("x")) is None


# --- Por onde a compra chegou (22/12/2026) ---

def test_o_caminho_da_compra_por_lugar_do_clique():
    agora = 1_800_000_000

    def compra(utm, aparelho, antes):
        return {"utmContent": utm, "device": aparelho, "purchaseTime": agora, "clickTime": agora - antes}
    texto = vendas.texto_do_caminho(["device", "clickTime"], [
        compra("viral----", "APP", 60), compra("viral----", "WEB", 7200), compra("isca-viral---", "APP", 3 * 86400),
        compra("", "APP", 9 * 86400), {"utmContent": "viral----"}])
    assert "Os campos do relatório na API: device, clickTime" in texto
    assert ("| lugar | compras | APP | WEB | não informa | na mesma hora | no mesmo dia | em até 7 dias | "
            "depois de 7 dias |") in texto
    assert "| Viral (Espião) | 3 | 1 | 1 | 1 | 1 | 1 | 0 | 0 |" in texto
    assert "| Isca de cupons do Viral | 1 | 1 | 0 | 0 | 0 | 0 | 1 | 0 |" in texto
    assert "compras fora dos links dos robôs) | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |" in texto
    assert "A API não respondeu" in vendas.texto_do_caminho(None, None)


def test_o_caminho_das_compras_so_pede_os_campos_que_a_api_tem(monkeypatch):
    consultas = []

    async def consultar(consulta):
        consultas.append(consulta)
        if "__type" in consulta:
            return {"__type": {"fields": [{"name": "purchaseTime"}, {"name": "device"}, {"name": "utmContent"}]}}
        return {"conversionReport": {"nodes": [{"device": "APP"}]}}
    monkeypatch.setattr(api_shopee, "_consultar", consultar)
    campos, compras = rodar(api_shopee.caminho_das_compras(100.7, 200.2))
    assert campos == ["purchaseTime", "device", "utmContent"] and compras == [{"device": "APP"}]
    assert "purchaseTimeStart: 100, purchaseTimeEnd: 200" in consultas[1]
    assert "{ purchaseTime device utmContent }" in consultas[1] and "clickTime" not in consultas[1]

    async def calada(_consulta):
        return None
    monkeypatch.setattr(api_shopee, "_consultar", calada)
    assert rodar(api_shopee.caminho_das_compras(1, 2)) == (None, None)


def test_as_vendas_diretas_e_indiretas_por_lugar():
    # Aula 25:147 (22/12/2026): a venda indireta (de outra loja, que não a do link) paga só 30% da comissão extra do
    # vendedor. O relatório do Claude diz quantas são e quanto ficou para trás, por lugar do clique.
    def item(utm, tipo, extra, canal="Social Medias", valor=100, situacao="Completed", **mais):
        return dict({"utmContent": utm, "attributionType": tipo, "itemSellerCommission": str(extra), "itemId": 7,
                     "channelType": canal, "actualAmount": valor, "displayItemStatus": situacao}, **mais)
    direta, indireta = "Ordered in same shop", "Ordered in different shop"
    texto = vendas.texto_da_atribuicao(["attributionType", "itemId"], [
        item("viral----", direta, 10), item("viral----", indireta, 3), item("viral----", indireta, 0),
        item("viral----", indireta, 30, situacao="Cancelled"),
        item("shopeevideo----", direta, 7, "Shopee Video", itemSellerCommissionRate="0.05"),
        item("shopeevideo----", direta, 9.5, "Shopee Video", itemSellerCommissionRate="0.05"), item("", None, "torto")])
    assert "Os campos de cada item na API: attributionType, itemId" in texto
    # 3 pagos são 30% de 10: ficaram 7 para trás. O cancelado não conta.
    assert "| Viral (Espião) | 3 | 2 | 1 | 0 | R$ 13,00 | R$ 7,00 |" in texto
    assert "| Shopee Vídeo (link aberto no celular do robô) | 2 | 0 | 2 | 0 | R$ 16,50 | R$ 0,00 |" in texto
    # As vendas do mesmo produto numa linha só, com a menor e a maior parte paga: a de descoberta pagaria mais.
    assert "| 7 | Shopee Video | Ordered in same shop | 0.05 | 2 | R$ 16,50 | 7.0 a 9.5 |" in texto
    assert "A API não respondeu" in vendas.texto_da_atribuicao(None, None)
    assert "Nenhuma venda pelos vídeos com comissão extra" in vendas.texto_da_atribuicao([], [item("viral----", direta, 1)])


def test_os_itens_das_compras_so_pedem_os_campos_que_a_api_tem(monkeypatch):
    consultas = []

    def lista_de(nome):
        return {"name": None, "ofType": {"name": None, "ofType": {"name": nome}}}

    async def consultar(consulta):
        consultas.append(consulta)
        if '"ConversionReport"' in consulta:
            return {"__type": {"fields": [{"name": "orders", "type": lista_de("PedidoDaApi")}]}}
        if '"PedidoDaApi"' in consulta:
            return {"__type": {"fields": [{"name": "items", "type": lista_de("ItemDaApi")}]}}
        if '"ItemDaApi"' in consulta:
            return {"__type": {"fields": [{"name": "itemId", "type": {"name": "Int64"}},
                                          {"name": "attributionType", "type": {"name": "String"}},
                                          {"name": "itemName", "type": {"name": "String"}}]}}
        return {"conversionReport": {"nodes": [
            {"utmContent": "viral----", "orders": [{"items": [{"itemId": 1}, {"itemId": 2}]}, {"items": None}]},
            {"utmContent": "", "orders": None}]}}
    monkeypatch.setattr(api_shopee, "_consultar", consultar)
    campos, itens = rodar(api_shopee.itens_das_compras(100.7, 200.2))
    assert campos == ["attributionType", "itemId", "itemName"]
    assert itens == [{"itemId": 1, "utmContent": "viral----"}, {"itemId": 2, "utmContent": "viral----"}]
    assert "items { itemId attributionType }" in consultas[-1] and "purchaseTimeStart: 100" in consultas[-1]

    async def calada(consulta):
        consultas.append(consulta)
        return None
    monkeypatch.setattr(api_shopee, "_consultar", calada)
    assert rodar(api_shopee.itens_das_compras(1, 2)) == ([], None)
    assert "itemSellerCommissionRate }" in consultas[-1]         # sem a lista dos campos, pede todos


def test_a_consulta_do_relatorio_so_vale_sem_erro(monkeypatch):
    monkeypatch.setattr(api_shopee, "_consultar", CONSULTAR)
    monkeypatch.setattr(api_shopee, "SHOPEE_APP_ID", "1")
    monkeypatch.setattr(api_shopee, "SHOPEE_APP_SECRET", "s")

    class Sessao:
        status, corpo, cai = 200, {"data": {"x": 1}}, False

        def __call__(self):
            return self

        async def __aenter__(self):
            if self.cai:
                raise OSError("sem rede")
            return self

        async def __aexit__(self, *_a):
            return False

        def post(self, *_a, **_k):
            return self

        async def json(self, content_type=None):
            return self.corpo
    sessao = Sessao()
    monkeypatch.setattr(api_shopee.aiohttp, "ClientSession", sessao)
    assert rodar(api_shopee._consultar("query { x }")) == {"x": 1}
    sessao.corpo = {"errors": [{"message": "campo que não existe"}]}
    assert rodar(api_shopee._consultar("query { y }")) is None
    sessao.corpo, sessao.status = {"data": {}}, 500
    assert rodar(api_shopee._consultar("query { x }")) is None
    sessao.cai = True
    assert rodar(api_shopee._consultar("query { x }")) is None
    monkeypatch.setattr(api_shopee, "SHOPEE_APP_SECRET", "")
    assert rodar(api_shopee._consultar("query { x }")) is None


def test_a_comissao_que_se_perde_por_mes_preco_hora_e_produto():
    # 26/12/2026: de um terço à metade da comissão de cada mês fica em pedido cancelado ou sem pagar, e o relatório só contava quantos.
    def pedido(data, hora, status, comissao, *itens, etiqueta=""):
        return {"data": data, "hora": hora, "status": status, "comissao_total": comissao, "etiqueta": etiqueta,
                "itens": [{"id": ident, "nome": nome, "qtd": 1, "comissao": 0.0, "tipo": "Shopee Video", "preco": preco}
                          for ident, nome, preco in itens]}
    capacete, chinelo = ("58", "Capacete Fechado", 319.9), ("23", "Chinelo Leve", 29.9)
    pedidos = {
        "a": pedido("2026-12-20", "02:10", "CANCELLED", 40.0, capacete),
        "b": pedido("2026-12-21", "13:00", "COMPLETED", 40.0, capacete),
        "c": pedido("2026-12-21", "14:30", "PENDING", 4.0, chinelo, etiqueta="viral"),
        "d": pedido("2026-12-21", "14:40", "UNPAID", 44.0, capacete, chinelo),       # sem a comissão de cada um, em partes iguais
        "e": pedido("2026-08-05", "10:00", "COMPLETED", 10.0, chinelo),              # antes dos 90 dias: só no mês
        "f": pedido("2026-12-24", "10:00", "CANCELLED", 99.0, capacete)}             # hoje: fica de fora
    agora = datetime(2026, 12, 24, 15, 0)
    por_produto = vendas.comissao_por_produto(pedidos, "2026-12-01", "2026-12-23")
    assert por_produto["58"] == {"nome": "Capacete Fechado", "preco": 319.9, "pedidos": 3, "perdidos": 2, "valeu": 40.0, "perdeu": 62.0}
    assert por_produto["23"]["pedidos"] == 2 and por_produto["23"]["perdeu"] == 22.0
    texto = vendas.texto_dos_perdidos(pedidos, agora)
    assert "| 08/2026 | 1 | 0 | 0% | R$ 10,00 | R$ 0,00 | 0% |" in texto
    assert "| 12/2026 | 4 | 2 | 50% | R$ 44,00 | R$ 84,00 | 66% |" in texto and texto.index("08/2026") < texto.index("12/2026")
    assert "por estado: CANCELLED 1, COMPLETED 1, PENDING 1, UNPAID 1" in texto
    assert "| acima de R$ 200 | 3 | 2 | 67% | R$ 40,00 | R$ 62,00 | 61% |" in texto
    assert "| 00h às 03h | 1 | 1 | 100% | R$ 0,00 | R$ 40,00 | 100% |" in texto
    assert "| viral | 1 | 0 | 0% | R$ 4,00 | R$ 0,00 | 0% |" in texto
    assert "| Capacete Fechado | R$ 319,90 | 3 | 2 | 67% | R$ 40,00 | R$ 62,00 | 61% |" in texto
    assert vendas.texto_dos_perdidos({}, agora).count("(nenhum)") == 7
