"""painel_vendas: a tela Vendas por Grupo 🧭, com os pedidos e a comissão de cada grupo pela etiqueta do link."""
from datetime import datetime
from types import SimpleNamespace

import painel_vendas as pv
import vendas
from conftest import rodar
from fuso import fuso_horario

AGORA = datetime(2026, 12, 31, 16, 0, tzinfo=fuso_horario)


def _pedido(data, etiqueta="", comissao=2.0, status="PENDING", tipo="Social Medias"):
    return {"data": data, "status": status, "comissao_total": comissao, "etiqueta": etiqueta, "itens": [{"tipo": tipo}]}


PEDIDOS = {
    "a": _pedido("2026-12-31", tipo=vendas.ORIGEM_DO_VIDEO, comissao=10.0), "b": _pedido("2026-12-30", tipo=vendas.ORIGEM_DO_VIDEO, comissao=5.5),
    "c": _pedido("2026-12-25", "viral"), "d": _pedido("2026-12-26", "viral-video", 1.25), "e": _pedido("2026-12-27", "isca-viral", 0.5),
    "f": _pedido("2026-12-28", "achadinhos-foto-casa", 3.0), "g": _pedido("2026-12-28", "geral", 0.4), "h": _pedido("2026-12-28", "", 0.6),
    "cancelado": _pedido("2026-12-29", "viral-video", 99.0, status="CANCELLED"), "velho": _pedido("2026-12-24", "espelhador", 7.0)}


def test_cada_venda_vai_ao_grupo_do_link_e_a_da_shopee_video_fica_a_parte():
    contas = vendas.por_grupo(PEDIDOS, "2026-12-25")
    assert contas[vendas.PELO_VIDEO] == {"pedidos": 2, "comissao": 15.5, "tipos": {"": 2}}
    assert contas["viral"] == {"pedidos": 3, "comissao": 3.75, "tipos": {"video": 2, "cupons": 1}}
    assert contas["achadinhos"]["tipos"] == {"foto": 1} and "espelhador" not in contas
    assert vendas.por_grupo(PEDIDOS, "2026-12-01", "2026-12-24") == {"espelhador": {"pedidos": 1, "comissao": 7.0, "tipos": {"video": 1}}}


def test_a_tela_mostra_todos_os_grupos_e_onde_ver_na_shopee():
    texto = pv.texto_da_tela(PEDIDOS, "7", AGORA)
    assert "de 25/12 até agora" in texto
    assert "• <b>Shopee Vídeo</b>: 2 pedidos, R$ 15,50\n" in texto
    assert "• <b>Vídeos Virais</b>: 3 pedidos, R$ 3,75 (vídeo 2, cupons 1)\n" in texto
    assert "• <b>Central de Achadinhos</b>: 1 pedido, R$ 3,00 (foto)\n" in texto
    # O grupo sem venda aparece, para ele ver que não vendeu; os que ainda não postam, só com venda.
    assert "• <b>Vídeos Prontos (Canal Afiliados)</b>: nenhuma\n" in texto and "• <b>Grupo Público</b>: nenhuma\n" in texto
    assert "Instagram" not in texto and "WhatsApp" not in texto
    assert "• <b>Links sem etiqueta</b>: 2 pedidos, R$ 1,00\n" in texto
    assert "Total: <b>8 pedido(s), R$ 23,25</b>" in texto
    assert "Relatório de Vendas" in texto and "Sub_id1" in texto and "Sub_id2" in texto
    assert "Espelhador de Canais</b>: nenhuma" in texto and "Espelhador de Canais</b>: 1 pedido, R$ 7,00" in pv.texto_da_tela(PEDIDOS, "mes", AGORA)
    assert len(texto) < 4096 and "nenhuma" in pv.texto_da_tela({}, "30", AGORA)


def test_os_periodos_contam_o_dia_de_hoje():
    assert [pv.desde_quando(periodo, AGORA) for periodo in pv.PERIODOS] == ["2026-12-25", "2026-12-02", "2026-12-01"]


def test_o_botao_abre_a_tela_e_os_periodos_a_trocam_so_para_o_rafael(bm, monkeypatch):
    import teclados
    assert pv.BOTAO in [botao.text for linha in teclados.teclado_relatorios.keyboard for botao in linha]
    bm.db.salvar_config("banco_pedidos", PEDIDOS)
    telas = []

    async def mostrar(texto, reply_markup=None, **_mais):
        telas.append((texto, [botao.text for linha in reply_markup.inline_keyboard for botao in linha]))

    async def responder(*_a, **_k):
        return None

    def toque(dado, quem):
        return SimpleNamespace(data=dado, from_user=SimpleNamespace(id=quem), answer=responder, message=SimpleNamespace(edit_text=mostrar))
    outro = SimpleNamespace(from_user=SimpleNamespace(id=7), answer=mostrar)
    rodar(pv.abrir(outro))
    rodar(pv.trocar_o_periodo(toque(pv.TOQUE + "30", 7)))
    assert telas == []
    rodar(pv.abrir(SimpleNamespace(from_user=SimpleNamespace(id=bm.ADMIN_ID), answer=mostrar)))
    rodar(pv.trocar_o_periodo(toque(pv.TOQUE + "mes", bm.ADMIN_ID)))
    rodar(pv.trocar_o_periodo(toque(pv.TOQUE + "nada", bm.ADMIN_ID)))
    assert [botoes for _texto, botoes in telas] == [["● 7 dias", "30 dias", "Este mês"], ["7 dias", "30 dias", "● Este mês"]]
    assert all("Vendas por Grupo" in texto for texto, _botoes in telas)
