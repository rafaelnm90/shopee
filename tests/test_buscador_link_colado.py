"""
O link da Shopee colado no tópico do Buscador do Grupo Público (P375 1): volta o mesmo produto com o link de
afiliado da busca, e nunca o link que o membro colou.
"""
from conftest import rodar

LINK_COLADO = "https://s.shopee.com.br/AbCdEf1"
PRODUTO = "https://shopee.com.br/product/111/222"
CONVERTIDO = "https://s.shopee.com.br/Rafa123"
MEMBRO = 4242


def _preparar(bm, monkeypatch, Msg, convertido=CONVERTIDO, dados=None, destino=PRODUTO):
    """O handler do Buscador com a API falsa: devolve a mensagem do membro e o que foi pedido à API."""
    pedidos = {"converter": [], "busca": [], "dados": []}

    async def link_para_converter(link):
        return destino

    async def converter(link, etiqueta):
        pedidos["converter"].append((link, etiqueta))
        return convertido

    async def dados_do_produto(link):
        pedidos["dados"].append(link)
        return dados

    async def buscar(termo, **kwargs):
        pedidos["busca"].append(termo)
        return []

    monkeypatch.setattr(bm.api_shopee, "link_para_converter", link_para_converter)
    monkeypatch.setattr(bm.api_shopee, "dados_do_produto", dados_do_produto)
    monkeypatch.setattr(bm, "converter_link_shopee", converter)
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(bm, "agendar_painel_busca", lambda *a, **k: None)
    monkeypatch.setattr(bm, "criar_task", lambda coro: coro.close())
    bm._iniciar_tabela_buscas()

    class MsgDoGrupo(Msg):
        async def reply(self, texto, **kwargs):
            self.saidas.append(texto)
            return Msg(texto, saidas=self.saidas)

    return MsgDoGrupo, pedidos


def test_link_de_produto_volta_com_o_link_de_afiliado_e_o_nome(bm, monkeypatch, Msg):
    dados = {"productName": "Air Fryer Air Fryer 4L Digital", "priceMin": "399.90", "priceMax": "399.90",
             "ratingStar": "4.8", "sales": 1234}
    MsgDoGrupo, pedidos = _preparar(bm, monkeypatch, Msg, dados=dados)
    msg = MsgDoGrupo(f"quero essa {LINK_COLADO}", user_id=MEMBRO)

    rodar(bm.buscador_produtos(msg))

    assert pedidos["converter"] == [(PRODUTO, bm.api_shopee.ETIQUETA_BUSCA)]
    assert pedidos["busca"] == []
    final = msg.saidas[-1]
    assert CONVERTIDO in final and LINK_COLADO not in final
    assert "Air Fryer 4L Digital" in final and "⭐ 4.8" in final and "1.234 vendidos" in final
    assert bm.contar_buscas_hoje(MEMBRO) == 1


def test_sem_conversao_nunca_devolve_o_link_do_membro(bm, monkeypatch, Msg):
    # converter_link_shopee devolve o próprio link quando a API não converte.
    MsgDoGrupo, pedidos = _preparar(bm, monkeypatch, Msg, convertido=PRODUTO)
    msg = MsgDoGrupo(LINK_COLADO, user_id=MEMBRO)

    rodar(bm.buscador_produtos(msg))

    assert all(LINK_COLADO not in s and PRODUTO not in s for s in msg.saidas)
    assert "Não consegui gerar o link" in msg.saidas[-1]
    assert pedidos["dados"] == []
    assert bm.contar_buscas_hoje(MEMBRO) == 0


def test_pagina_que_nao_e_produto_volta_com_o_link_da_pagina(bm, monkeypatch, Msg):
    loja = "https://shopee.com.br/minhaloja"
    MsgDoGrupo, pedidos = _preparar(bm, monkeypatch, Msg, dados=None, destino=loja)
    msg = MsgDoGrupo("shopee.com.br/minhaloja", user_id=MEMBRO)

    rodar(bm.buscador_produtos(msg))

    assert pedidos["converter"] == [(loja, bm.api_shopee.ETIQUETA_BUSCA)]
    assert CONVERTIDO in msg.saidas[-1] and "Link que você mandou" in msg.saidas[-1]


def test_texto_sem_link_continua_sendo_busca(bm, monkeypatch, Msg):
    MsgDoGrupo, pedidos = _preparar(bm, monkeypatch, Msg)
    msg = MsgDoGrupo("fone bluetooth com cancelamento de ruido", user_id=MEMBRO)

    rodar(bm.buscador_produtos(msg))

    assert pedidos["busca"] == ["fone bluetooth com cancelamento de ruido"]
    assert pedidos["converter"] == []


def test_dados_do_produto_pede_a_api_so_para_produto(monkeypatch):
    import api_shopee
    pedidos = []

    async def consultar(loja, item, campos):
        pedidos.append((loja, item))
        return True, {"productName": "X", "priceMin": "10"}

    monkeypatch.setattr(api_shopee, "_consultar_um_produto", consultar)
    assert rodar(api_shopee.dados_do_produto(PRODUTO)) == {"productName": "X", "priceMin": "10"}
    assert rodar(api_shopee.dados_do_produto("https://shopee.com.br/minhaloja")) is None
    assert pedidos == [("111", "222")]
