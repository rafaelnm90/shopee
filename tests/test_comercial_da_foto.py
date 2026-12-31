"""O comercial feito com a foto do anúncio (comercial_da_foto): os candidatos, a foto que serve, o plano, a prova e a vez do dia."""
import asyncio
import json
import math
import os
import random
from datetime import datetime, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

import casos_robo
import comercial_da_foto as comercial
import db
import desenho_do_comercial as desenho
import edicao_video
import estilos_da_edicao
import recorte_da_foto as recorte
import replicas
import robo_shopee_video as robo
import videos
import videos_da_epoca
import videos_dos_campeoes as campeoes
from conftest import consultar, rodar

AGORA = datetime(2026, 12, 26, 4, 10, tzinfo=comercial.fuso_horario)
# Um tênis (largo) e uma garrafa (alta e estreita), como o recorte_da_foto.recortar mede.
TENIS = {"area": 0.25, "largura": 0.93, "altura": 0.41, "esquerda": 0.03, "alto": 0.29, "cortado": False, "pedacos": 1,
         "foto": [1000, 1000], "cores": [[211, 200, 178, 0.6], [133, 112, 88, 0.4]]}
GARRAFA = dict(TENIS, largura=0.26, altura=0.90, esquerda=0.37, alto=0.05, cores=[[30, 60, 140, 1.0]])
BOA = {"so_o_produto": True, "da_para_tirar": True, "por_cima": False, "em_volta": False, "caixa": [280, 20, 720, 970],
       "transparente": False, "fica_de_pe": True, "deitado": False, "no_chao": False, "graus": 10, "personagem": False,
       "detalhes": [[600, 200], [450, 800]], "cenario": "madeira", "segundo": "cimento"}
# Um par de chinelos fotografado de cima.
CHINELO = {"area": 0.44, "largura": 0.66, "altura": 0.81, "esquerda": 0.17, "alto": 0.085, "cortado": False, "pedacos": 1,
           "foto": [800, 800], "cores": [[28, 29, 30, 0.6], [9, 9, 11, 0.4]]}
PROVA = {"inteiro": True, "sobra": False, "apoiado": True, "de_verdade": True}


def _produto(item, **campos):
    return dict({"id": item, "item": item, "nome": f"Produto {item}", "imagem": f"https://fotos/{item}.jpg", "valor": 10.0, "vendas": 900,
                 "nota": 4.8, "link": f"https://shopee.com.br/product/9/{item}"}, **campos)


@pytest.fixture
def base(bm, monkeypatch, tmp_path):
    """Dois produtos das Ofertas Exclusivas e dois em alta, com a foto, a IA, o recorte e o desenho de mentira."""
    feito = {"lojas": [_produto("20", loja="Calçados da Serra"), _produto("21", loja="Calçados da Serra")],
             "em_alta": [_produto("30"), _produto("31")], "da_epoca": [], "das_datas": [], "foto": {}, "recorte": {}, "ia": {},
             "prova": {}, "pedidos": [], "desenhos": [], "textos": []}

    async def das_lojas(_agora=None, _por_loja=0, _quantos=0):
        return feito["lojas"]

    async def da_epoca(epoca, fora, ja_foram=(), agora=None):
        feito["das_datas"].append((epoca[1], tuple(ja_foram)))
        for produto in feito["da_epoca"]:
            if produto["item"] not in fora:
                yield produto

    async def escreve(pedido, imagens=None):
        item = imagens[0][0].decode()
        da_prova = len(imagens) > 1
        feito["pedidos"].append(("prova" if da_prova else "foto", item))
        feito["textos"].append(pedido)
        return json.dumps(feito["prova"].get(item, PROVA) if da_prova else feito["ia"].get(item, BOA))

    def recortar(foto, saida, qualquer_fundo=False):
        with open(foto, "rb") as arquivo:
            return feito["recorte"].get(arquivo.read().decode(), TENIS)

    def desenhar(plano, destino, *segundos, espera=0):
        feito["desenhos"].append((plano, segundos))
        if segundos:
            os.makedirs(destino)
            for segundo in segundos:
                with open(os.path.join(destino, f"q_{segundo:05.2f}.png"), "wb") as arquivo:
                    arquivo.write(b"\x89PNG quadro")
        else:
            with open(destino, "wb") as arquivo:
                arquivo.write(b"video")
        return True
    monkeypatch.setattr(comercial, "roteiro_da_vez", lambda ultimos: comercial.DETALHES)       # o sorteio tem os testes dele
    monkeypatch.setattr(comercial.ofertas_exclusivas, "anuncios_bons", das_lojas)
    monkeypatch.setattr(videos_da_epoca, "para_o_comercial", da_epoca)
    monkeypatch.setattr(comercial, "_em_alta", lambda agora, fora: [p for p in feito["em_alta"] if p["item"] not in fora])
    monkeypatch.setattr(robo, "produtos_que_nao_voltam", lambda agora=None: {"21"})
    monkeypatch.setattr(comercial, "_foto", lambda endereco: feito["foto"].get(endereco, os.path.basename(endereco)[:2].encode()))
    monkeypatch.setattr("api_gemini.gerar_texto_gemini", escreve)
    monkeypatch.setattr(comercial, "recortar", recortar)
    monkeypatch.setattr(comercial, "_desenhar", desenhar)
    monkeypatch.setattr(comercial, "tem_o_modelo", lambda: True)
    monkeypatch.setattr(comercial.videos, "duracao", lambda caminho: 13.1)
    monkeypatch.setattr(comercial.videos, "com_a_marca_do_comercial", lambda origem, destino: False)
    monkeypatch.setattr("assistente_shopee_video._assinatura_do", lambda video: "assinatura")
    monkeypatch.setattr(comercial, "PASTA", str(tmp_path / "comerciais"))
    monkeypatch.setattr(comercial, "RECORTES", str(tmp_path / "do_claude"))
    monkeypatch.setattr(casos_robo, "PASTA", str(tmp_path / "casos"))
    return feito


def _registro():
    return consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ? ORDER BY rowid DESC", comercial.PROCESSO)


# --- A vez do dia ---

def test_o_comercial_cortado_por_um_reinicio_volta_no_mesmo_dia(base, monkeypatch):
    de_verdade, vezes = comercial.fazer_um, []

    async def cortado(*args, **outros):
        vezes.append(1)
        if len(vezes) == 1:
            raise asyncio.CancelledError
        return await de_verdade(*args, **outros)
    monkeypatch.setattr(comercial, "fazer_um", cortado)
    with pytest.raises(asyncio.CancelledError):
        rodar(comercial.do_dia(AGORA))
    assert campeoes.por_usar() == []
    assert rodar(comercial.do_dia(AGORA + timedelta(minutes=30))) is True and len(campeoes.por_usar()) == 1
    assert rodar(comercial.do_dia(AGORA + timedelta(hours=1))) is False and len(vezes) == 2


def test_o_comercial_que_cai_com_um_erro_espera_o_dia_seguinte(base, monkeypatch):
    async def cai(*_a, **_k):
        raise OSError("o disco")
    monkeypatch.setattr(comercial, "fazer_um", cai)
    with pytest.raises(OSError):
        rodar(comercial.do_dia(AGORA))
    assert rodar(comercial.do_dia(AGORA + timedelta(minutes=30))) is False


def test_o_comercial_do_dia_entra_na_fila_dos_videos_do_rafael(base):
    # Pedido do Rafael de 25/12/2026: "às vezes podemos fazer um vídeo para poder postar um produto específico no qual não temos
    # vídeos prontos".
    assert rodar(comercial.do_dia(AGORA)) is True
    (video,) = campeoes.por_usar()
    assert video["item"] == "20" and video["loja"] == "Calçados da Serra" and video["comercial"] is True
    assert video["link_original"] == "https://shopee.com.br/product/9/20" and os.path.exists(video["caminho_video"])
    assert campeoes.eh_comercial(f"viral:{video['id']}") and campeoes.das_exclusivas(video["id"]) and campeoes.so_do_rafael(video["id"])
    assert base["pedidos"] == [("foto", "20"), ("prova", "20")]
    resultado, detalhe, certo = _registro()
    assert (resultado, certo) == ("feito", 1) and detalhe.startswith("das Ofertas Exclusivas; roteiro detalhes; a 1ª foto; em ")
    assert comercial.ler()["feitos"][0]["cenarios"] == ["madeira", "cimento"]
    # Uma vez por dia; no dia seguinte, o mesmo produto não: ele já tem o vídeo por usar.
    assert rodar(comercial.do_dia(AGORA + timedelta(hours=3))) is False
    assert rodar(comercial.do_dia(AGORA + timedelta(days=1))) is True
    assert {v["item"] for v in campeoes.por_usar()} == {"20", "30"} and len(base["desenhos"]) == 4
    # Com dois por usar, o servidor não faz mais.
    assert rodar(comercial.do_dia(AGORA + timedelta(days=2))) is False
    assert _registro()[0] == "já há comerciais na fila" and len(base["desenhos"]) == 4


def test_as_lojas_que_mais_pagam_vem_antes_dos_produtos_em_alta(base, monkeypatch):
    # 26/12/2026: sem vídeo nos grupos, o produto que paga R$ 30 por venda ganha o comercial antes do que paga R$ 5.
    base["lojas"] = []
    db.salvar_config(comercial.lojas_pela_comissao.CHAVE, {"produtos": [
        _produto(item, valor=33.19, pela_comissao=True) for item in ("21", "40", "41")]})
    servem = {"41": True}

    async def ainda_serve(item):
        return servem.get(item, False)
    monkeypatch.setattr(campeoes, "anuncio_ainda_serve", ainda_serve)

    async def todos():
        return [produto async for produto in comercial.candidatos(AGORA)]
    # O 21 foi postado há pouco, e o anúncio do 40 saiu do ar.
    assert [produto["item"] for produto in rodar(todos())] == ["41", "30", "31"]
    assert rodar(comercial.do_dia(AGORA)) is True
    (video,) = campeoes.por_usar()
    assert video["item"] == "41" and video["pela_comissao"] is True and video["id"].startswith("comissao_comercial_")
    assert _registro()[1].startswith("das lojas que mais pagam; ") and campeoes.das_que_mais_pagam(video["id"])


def test_os_irmaos_dos_campeoes_ganham_o_comercial_antes_das_lojas(base, monkeypatch):
    # 26/12/2026: o produto do mesmo tipo do que já vendeu pelos vídeos dele vem logo depois dos campeões.
    db.salvar_config(comercial.irmaos_dos_campeoes.CHAVE, {"produtos": [_produto(item, valor=12.23, irmao=304) for item in ("21", "60", "61")]})

    async def ainda_serve(item):
        return item != "60"
    monkeypatch.setattr(campeoes, "anuncio_ainda_serve", ainda_serve)

    async def todos():
        return [produto["item"] async for produto in comercial.candidatos(AGORA)]
    # O 21 foi postado há pouco, e o anúncio do 60 saiu do ar.
    assert rodar(todos())[:2] == ["61", "20"]
    assert rodar(comercial.do_dia(AGORA)) is True
    (video,) = campeoes.por_usar()
    assert video["item"] == "61" and video["irmao"] == 304 and video["id"].startswith("irmao_comercial_")
    assert _registro()[1].startswith("de um irmão dos campeões; ") and campeoes.irmao_de(f"viral:{video['id']}") == 304


def _campeoes(monkeypatch, *lista):
    """Os campeões (o item, as unidades e a comissão), com o anúncio de cada um na API; o item sem a nota boa está em ruins."""
    ruins = set()

    async def oferta(item):
        return {"itemId": item, "productLink": f"https://shopee.com.br/product/9/{item}", "priceMin": "400", "sales": "1200",
                "ratingStar": "3.9" if item in ruins else "4.9", "imageUrl": f"https://fotos/{item}.jpg", "commissionRate": "0.13",
                "sellerCommissionRate": "0.10"}
    monkeypatch.setattr(campeoes, "campeoes", lambda agora=None: [
        {"id": item, "nome": f"Campeão {item}", "unidades": unidades, "comissao": comissao} for item, unidades, comissao in lista])
    monkeypatch.setattr(campeoes.api_shopee, "oferta_do_item", oferta)
    return ruins


def test_o_campeao_sem_video_novo_ganha_o_comercial_antes_dos_outros(base, monkeypatch):
    # Em 25/12/2026, dois produtos tinham rendido quase 70% da comissão de 90 dias, e a busca nos grupos não achava vídeo novo deles.
    ruins = _campeoes(monkeypatch, ("11", 304, 1000.0), ("12", 20, 800.0), ("13", 5, 100.0), ("14", 4, 90.0))
    ruins.add("14")
    base["ia"] = {"12": dict(BOA, por_cima=True)}
    for dia in range(4):
        assert rodar(comercial.do_dia(AGORA + timedelta(days=dia))) is True
    na_ordem = list(reversed(campeoes.por_usar()))
    assert [video["item"] for video in na_ordem] == ["11", "13", "20", "30"]        # a foto do 12 não serve; o anúncio do 14, também não
    do_campeao = na_ordem[0]
    assert do_campeao["id"].startswith("campeao_comercial_") and do_campeao["comercial"] and do_campeao["campeao"]
    assert (do_campeao["unidades"], do_campeao["comissao"]) == (304, 1000.0)         # a comissão dos 90 dias, que dá a ordem da fila
    assert campeoes.eh_de_campeao(f"viral:{do_campeao['id']}") and campeoes.eh_comercial(do_campeao["id"])
    assert campeoes.so_do_rafael(do_campeao["id"]) and campeoes.ja_vendeu(f"viral:{do_campeao['id']}") == 304
    with db.conexao() as con:
        detalhes = [linha[0].split(";")[0] for linha in con.execute(
            "SELECT detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid", (comercial.PROCESSO,))]
    assert detalhes == ["de um campeão", "de um campeão", "das Ofertas Exclusivas", "dos produtos em alta"]


def _a_mao(**visto):
    """As duas partes de um recorte feito à mão pelo Claude: o capacete, de pé, com três cenários que combinam."""
    dados = {"medidas": dict(TENIS, largura=0.8, altura=0.75, esquerda=0.1, alto=0.12),
             "visto": dict({"deitado": False, "fica_de_pe": True, "no_chao": False, "graus": 12, "detalhes": [[330, 640], [640, 720]],
                            "cenarios": ["cimento", "pedra", "marmore"]}, **visto)}
    return {"png": b"\x89PNG o capacete", "json": json.dumps(dados).encode()}


def test_o_campeao_que_o_claude_recortou_a_mao_vai_direto_ao_desenho(base, monkeypatch):
    # Em 25/12/2026, a foto dos dois campeões que mais rendem era recusada: a marca na caixa ao lado do chinelo e a viseira transparente.
    # O recorte feito à mão fica no servidor, que passa a fazer os comerciais deles sozinho. A prova pela IA recusou os dois na 1ª amostra
    # ("falta um pedaço": o anúncio vende o par, e o recorte tem um pé), e o Claude já tinha visto cada um nos seis roteiros.
    _campeoes(monkeypatch, ("11", 304, 1000.0))
    base["ia"] = {"11": dict(BOA, transparente=True)}
    base["lojas"] = base["em_alta"] = []
    assert rodar(comercial.do_dia(AGORA)) is True and campeoes.por_usar() == []
    assert comercial.ler()["recusados"].keys() == {"11"} and base["pedidos"] == [("foto", "11")]
    assert comercial.guardar_o_recorte("11", _a_mao()) is True and comercial.ler()["recusados"] == {}
    base["pedidos"].clear()
    base["desenhos"].clear()
    assert rodar(comercial.do_dia(AGORA + timedelta(days=1))) is True
    (video,) = campeoes.por_usar()
    assert video["item"] == "11" and video["campeao"] is True and base["pedidos"] == [] and len(base["desenhos"]) == 1
    assert base["desenhos"][-1][0]["foto"] == os.path.join(comercial.RECORTES, "11.png")
    resultado, detalhe, _certo = _registro()
    assert resultado == "feito" and detalhe.startswith("de um campeão, recortado à mão; roteiro detalhes; a 1ª foto")
    assert comercial.ler()["feitos"][0]["a_mao"] is True


def test_os_cenarios_do_recortado_a_mao_sao_sorteados_entre_os_que_combinam(base):
    comercial.guardar_o_recorte("11", _a_mao())
    pares = {(visto["cenario"], visto["segundo"]) for _png, _medidas, visto in (comercial.recorte_do_claude("11") for _ in range(120))}
    assert len(pares) == 6 and not [par for par in pares if "madeira" in par] and comercial.recorte_do_claude("12") is None
    comercial.guardar_o_recorte("12", _a_mao(cenarios=[], cenario="pedra", segundo="madeira"))
    assert comercial.recorte_do_claude("12")[2]["cenario"] == "pedra"


@pytest.mark.parametrize("muda", [{"png": b"JFIF"}, {"json": b"{"}, {"json": b'{"medidas": {}, "visto": {}}'}])
def test_o_recorte_que_nao_serve_nao_toma_o_lugar_do_de_antes(base, muda):
    comercial.guardar_o_recorte("11", _a_mao())
    antes = comercial.recorte_do_claude("11")[1]
    assert comercial.guardar_o_recorte("11", {**_a_mao(graus=20), **muda}) is False
    assert comercial.guardar_o_recorte("12", {parte: valor for parte, valor in _a_mao().items() if parte not in muda}) is False
    assert comercial.recorte_do_claude("11")[1] == antes and comercial.recorte_do_claude("12") is None


def _da_epoca(item, busca="mochila escolar", epoca="Volta às Aulas"):
    return _produto(item, epoca=epoca, ate="2027-01-29", busca=busca, comissao=16.0)


@pytest.fixture
def so_a_data(monkeypatch):
    """As noites da data do comércio, sem as da estação."""
    monkeypatch.setattr(videos_da_epoca, "datas_do_comercial", lambda agora: [(datetime(2027, 2, 1).date(), "Volta às Aulas")])


def test_a_data_e_o_clima_se_revezam_nas_noites_deles(base, monkeypatch):
    # Pedido do Rafael (30/12/2026): o clima entra, e a estratégia das datas continua.
    _campeoes(monkeypatch, ("11", 304, 1000.0), ("12", 20, 800.0))

    async def da_vez(epoca, fora, ja_foram=(), agora=None):
        base["das_datas"].append(epoca[1])
        yield _da_epoca(f"5{len(base['das_datas'])}", epoca=epoca[1])
    monkeypatch.setattr(videos_da_epoca, "para_o_comercial", da_vez)
    for dia in range(4):
        assert rodar(comercial.do_dia(AGORA + timedelta(days=dia))) is True
    assert base["das_datas"] == ["Volta às Aulas", "Verão"]
    assert [video["item"] for video in reversed(campeoes.por_usar())] == ["51", "11", "52", "12"]
    with db.conexao() as con:
        detalhes = [linha[0].split(";")[0] for linha in con.execute(
            "SELECT detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid", (comercial.PROCESSO,))]
    assert detalhes == ["da próxima data", "de um campeão", "do clima", "de um campeão"]


def test_uma_noite_e_da_proxima_data_do_comercio_e_a_outra_dos_campeoes(base, monkeypatch, so_a_data):
    # Em 27/12/2026 havia 110 anúncios bons de Volta às Aulas na Shopee, e só dois vídeos deles nos grupos.
    _campeoes(monkeypatch, ("11", 304, 1000.0), ("12", 20, 800.0))
    base["da_epoca"] = [_da_epoca("50"), _da_epoca("51", "estojo escolar")]
    for dia in range(4):
        assert rodar(comercial.do_dia(AGORA + timedelta(days=dia))) is True
    na_ordem = list(reversed(campeoes.por_usar()))
    assert [video["item"] for video in na_ordem] == ["50", "11", "51", "12"]
    da_data = na_ordem[0]
    assert da_data["id"].startswith("epoca_comercial_") and (da_data["epoca"], da_data["ate"]) == ("Volta às Aulas", "2027-01-29")
    assert da_data["comissao"] == 16.0 and campeoes.so_do_rafael(f"viral:{da_data['id']}") and not campeoes._do_campeao(da_data)
    assert base["das_datas"] == [("Volta às Aulas", ()), ("Volta às Aulas", ("mochila escolar",))]     # a busca reveza as palavras
    with db.conexao() as con:
        detalhes = [linha[0].split(";")[0] for linha in con.execute(
            "SELECT detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid", (comercial.PROCESSO,))]
    assert detalhes == ["da próxima data", "de um campeão"] * 2


def test_o_produto_fora_de_vez_dos_videos_nao_ganha_o_comercial(bm):
    # A imitação de uma marca famosa que o Claude tira (replicas.fora) não volta por esta porta, nem na noite da data.
    assert "50" not in comercial._fora(AGORA)
    replicas.tirar(["50"], AGORA)
    assert "50" in comercial._fora(AGORA)


def test_sem_foto_que_sirva_a_noite_da_data_vai_para_os_outros(base, monkeypatch):
    base["da_epoca"], base["ia"] = [_da_epoca("50")], {"50": dict(BOA, personagem=True)}
    assert rodar(comercial.do_dia(AGORA)) is True
    assert [video["item"] for video in campeoes.por_usar()] == ["20"]
    # A noite não foi dela: a seguinte ainda é.
    base["da_epoca"] = [_da_epoca("52")]
    assert rodar(comercial.do_dia(AGORA + timedelta(days=1))) is True and campeoes.por_usar()[0]["item"] == "52"


def test_os_da_data_tem_o_limite_deles_e_nao_seguram_os_dos_outros(base, monkeypatch, so_a_data):
    for vez in range(comercial.DA_EPOCA_GUARDADOS):
        campeoes.guardar({"id": f"epoca_comercial_{vez}", "item": f"6{vez}", "comercial": True, "epoca": "Volta às Aulas",
                          "caminho_video": __file__}, AGORA - timedelta(days=1))
    base["da_epoca"] = [_da_epoca("50")]
    assert rodar(comercial.do_dia(AGORA)) is True
    assert not base["das_datas"] and campeoes.por_usar()[0]["item"] == "20"


def test_com_a_fila_dos_outros_cheia_a_data_ainda_ganha_a_noite_dela(base):
    base["lojas"] = [_produto("20", loja="Calçados da Serra"), _produto("22", loja="Calçados da Serra")]
    for vez in range(2):
        campeoes.guardar({"id": f"exclusiva_comercial_{vez}", "item": f"7{vez}", "comercial": True, "loja": "Serra",
                          "caminho_video": __file__}, AGORA - timedelta(days=1))
    base["da_epoca"] = [_da_epoca("50")]
    assert rodar(comercial.do_dia(AGORA)) is True and campeoes.por_usar()[0]["item"] == "50"
    assert rodar(comercial.do_dia(AGORA + timedelta(days=1))) is False       # a noite dos outros, com a fila deles cheia e sem campeão


def test_o_da_data_so_vai_na_frente_da_fila_quando_a_preferencia_dela_comeca(base, monkeypatch):
    base["da_epoca"] = [_da_epoca("50")]
    assert rodar(comercial.do_dia(AGORA)) is True
    monkeypatch.setattr("assistente_shopee_video.itens_mandados", lambda desde: set())
    monkeypatch.setattr("assistente_shopee_video.produtos_ja_postados", lambda agora=None: set())
    assert campeoes._na_frente(AGORA) == []                                  # faltam 37 dias: ele espera na fila
    em_janeiro = datetime(2027, 1, 2, 13, 35, tzinfo=comercial.fuso_horario)
    assert [video["item"] for video in campeoes._na_frente(em_janeiro)] == ["50"]


def test_com_a_fila_dos_outros_cheia_so_o_campeao_ganha_mais_um(base, monkeypatch):
    _campeoes(monkeypatch, ("11", 304, 1000.0))
    for dia in range(3):
        assert rodar(comercial.do_dia(AGORA + timedelta(days=dia))) is True
    assert rodar(comercial.do_dia(AGORA + timedelta(days=3))) is False and _registro()[0] == "já há comerciais na fila"
    # Usado o dele, o campeão ganha outro depois de uma semana do primeiro, com os dois dos outros ainda na fila.
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(videos=[v for v in dados["videos"] if v["item"] != "11"]))
    assert rodar(comercial.do_dia(AGORA + timedelta(days=5))) is False
    assert rodar(comercial.do_dia(AGORA + timedelta(days=comercial.DIAS_DO_CAMPEAO, minutes=1))) is True
    assert sorted(video["item"] for video in campeoes.por_usar()) == ["11", "20", "30"]


def test_antes_da_hora_ou_sem_o_modelo_o_dia_nao_e_gasto(base, monkeypatch):
    assert rodar(comercial.do_dia(AGORA.replace(hour=3))) is False and "dia" not in comercial.ler()
    monkeypatch.setattr(comercial, "tem_o_modelo", lambda: False)
    assert rodar(comercial.do_dia(AGORA)) is False and "dia" not in comercial.ler()


def test_a_foto_que_nao_serve_passa_a_vez_e_nao_e_olhada_de_novo(base):
    base["recorte"] = {"20": {"motivo": recorte.FUNDO}, "31": {}}
    base["ia"] = {"30": dict(BOA, por_cima=True)}
    assert rodar(comercial.do_dia(AGORA)) is True
    assert not campeoes.por_usar() and base["pedidos"] == [("foto", "30")]          # a do fundo cheio não gastou a IA
    resultado, detalhe, certo = _registro()
    assert resultado == "nenhum" and certo == 0         # o recorte que não saiu é falha do servidor
    assert detalhe == f"1 {recorte.FUNDO}, 1 {comercial.POR_CIMA}, 1 {comercial.SEM_RECORTE}"
    # Só a que não saiu do recorte volta amanhã; as outras, um mês depois.
    assert set(comercial.ler()["recusados"]) == {"20", "30"}
    base["recorte"], base["ia"] = {}, {}

    async def os_de(agora):
        return [produto["item"] async for produto in comercial.candidatos(agora)]
    assert rodar(os_de(AGORA + timedelta(days=1))) == ["31"]
    assert rodar(os_de(AGORA + timedelta(days=31))) == ["20", "30", "31"]


@pytest.mark.parametrize("prova, porque", [(dict(PROVA, inteiro=False), "falta um pedaço"), (dict(PROVA, sobra=True), "sobrou fundo"),
                                           (dict(PROVA, apoiado=False), "parece solto no ar"),
                                           (dict(PROVA, de_verdade=False), "não parece de verdade")])
def test_a_prova_que_nao_fica_boa_nao_vira_video(base, prova, porque):
    base["prova"] = {"20": prova}
    produto, _cenarios, olhados = rodar(comercial.fazer_um("v.mp4", AGORA))
    assert produto["item"] == "30" and olhados[0][1] == f"{comercial.PROVA_RUIM}: {porque}" and olhados[0][1] in comercial.DA_IA
    provas = [segundos for _plano, segundos in base["desenhos"]]
    assert len(provas[0]) == 4 and provas[2] == ()      # a do 1º produto, a do 2º e o vídeo inteiro dele, só depois das duas
    assert base["desenhos"][0][0]["escala"] == comercial.ESCALA_DA_PROVA and "escala" not in base["desenhos"][2][0]


def test_a_prova_do_campeao_que_nao_passa_e_refeita_noutro_lugar(base, monkeypatch):
    # A cadeira, um dos nove campeões, foi recusada na prova, sem dizer por quê (25/12/2026, 13h).
    _campeoes(monkeypatch, ("11", 304, 1000.0))
    respostas = [dict(PROVA, apoiado=False), PROVA]

    async def perguntar(pergunta, imagens, campos):
        return respostas.pop(0) if "apoiado" in campos else dict(BOA)
    monkeypatch.setattr(comercial, "_perguntar", perguntar)
    monkeypatch.setattr(comercial, "ver_a_foto", lambda foto, nome: perguntar("", [], ("so_o_produto",)))
    roteiros = iter(["luz", "passeio"])
    monkeypatch.setattr(comercial, "roteiro_da_vez", lambda ultimos: next(roteiros))
    produto, feito, olhados = rodar(comercial.fazer_um("v.mp4", AGORA))
    assert produto["item"] == "11" and [resultado for _produto, resultado in olhados] == [comercial.FEITO] and not respostas
    # Duas provas e o vídeo inteiro, este com o cenário e o roteiro da 2ª.
    (primeira, _q), (segunda, _q), (inteiro, sem_segundos) = base["desenhos"]
    assert primeira["tomadas"][0]["cenario"] != segunda["tomadas"][0]["cenario"] == inteiro["tomadas"][0]["cenario"]
    assert sem_segundos == () and feito == {"cenarios": [segunda["tomadas"][0]["cenario"]], "roteiro": "passeio"}


def test_sem_a_resposta_da_ia_a_vez_para_e_o_produto_volta_amanha(base):
    base["ia"] = {"20": {"so_o_produto": True}}
    produto, _cenarios, olhados = rodar(comercial.fazer_um("v.mp4", AGORA))
    assert produto is None and [resultado for _p, resultado in olhados] == [comercial.SEM_RESPOSTA]
    comercial._anotar_os_recusados(olhados, AGORA)
    assert not comercial.ler().get("recusados")


def test_a_vez_tem_um_limite_de_fotos_e_de_pedidos_a_ia(base, monkeypatch):
    base["lojas"], base["em_alta"] = [], [_produto(str(n)) for n in range(40, 60)]
    base["recorte"] = {str(n): {"motivo": recorte.CORTADO} for n in range(40, 50)}
    base["ia"] = {str(n): dict(BOA, fica_de_pe=False) for n in range(50, 60)}
    monkeypatch.setattr(comercial, "PELA_IA", 3)
    assert len(rodar(comercial.fazer_um("v.mp4", AGORA))[2]) == 13 and len(base["pedidos"]) == 3
    monkeypatch.setattr(comercial, "FOTOS_POR_DIA", 5)
    assert len(rodar(comercial.fazer_um("v.mp4", AGORA))[2]) == 5


# --- A foto e a IA ---

@pytest.mark.parametrize("campos, motivo", [
    ({}, ""), ({"so_o_produto": False}, comercial.NAO_SO_O_PRODUTO), ({"por_cima": True}, comercial.POR_CIMA),
    ({"personagem": True}, comercial.PERSONAGEM), ({"transparente": True}, comercial.TRANSPARENTE),
    ({"graus": 45}, comercial.DE_CIMA), ({"fica_de_pe": False}, comercial.NAO_FICA_DE_PE),
    # O que não fica de pé, mas parece de verdade deitado na mesa, vai visto de cima; as letras em volta saem no corte.
    ({"graus": 90, "fica_de_pe": False, "deitado": True}, ""), ({"graus": 45, "deitado": True}, ""), ({"em_volta": True}, "")])
def test_por_que_a_foto_nao_serve(campos, motivo):
    assert comercial.por_que_a_foto_nao_serve(dict(BOA, **campos)) == motivo


def test_o_produto_que_ele_pediu_serve_tambem_no_meio_de_um_cenario():
    no_cenario = dict(BOA, so_o_produto=False)
    assert comercial.por_que_a_foto_nao_serve(no_cenario) == comercial.NAO_SO_O_PRODUTO
    assert comercial.por_que_a_foto_nao_serve(no_cenario, insistir=True) == ""
    com_alguem = dict(no_cenario, da_para_tirar=False)
    assert comercial.por_que_a_foto_nao_serve(com_alguem, insistir=True) == comercial.NAO_SO_O_PRODUTO
    # O que fica de pé, na altura dos olhos, segue na bancada.
    assert not comercial.vai_deitado(dict(BOA, deitado=True)) and comercial.vai_deitado(dict(BOA, deitado=True, fica_de_pe=False))


@pytest.mark.parametrize("resposta", ["", "não sei", '{"so_o_produto": true}', json.dumps(dict(BOA, graus="de frente")),
                                      json.dumps(dict(BOA, fica_de_pe="sim"))])
def test_a_resposta_pela_metade_nao_vale(monkeypatch, resposta):
    async def escreve(_pedido, imagens=None):
        return resposta
    monkeypatch.setattr("api_gemini.gerar_texto_gemini", escreve)
    assert rodar(comercial.ver_a_foto(b"foto", "Tênis")) is None


def test_o_pedido_a_ia_leva_o_nome_e_os_cenarios(monkeypatch):
    pedidos = []

    async def escreve(pedido, imagens=None):
        pedidos.append(pedido)
        return json.dumps(dict(BOA, graus="12"))
    monkeypatch.setattr("api_gemini.gerar_texto_gemini", escreve)
    assert rodar(comercial.ver_a_foto(b"foto", "Tênis Bege"))["graus"] == 12.0
    assert '"Tênis Bege"' in pedidos[0] and all(f'"{cenario}"' in pedidos[0] for cenario in comercial.CENARIOS)


# --- O plano ---

def test_os_numeros_do_plano_sao_os_dos_programas_do_desenho():
    assert (comercial.FOCO, comercial.ALTURA_DO_PRODUTO) == (desenho.FOCO, desenho.ALTURA_DO_PRODUTO)
    assert comercial.VEZES_DA_FOTO == recorte.VEZES and comercial.MODELO_DO_RECORTE == recorte.caminho_do_modelo()
    assert set(comercial.CENARIOS) == set(comercial.PAREDES) == set(desenho.CENARIOS)


# Os textos da edição do comercial e a miniatura vão no alto, lado a lado, e nada do produto entra ali (25/12/2026, o vídeo do
# chinelo: a legenda e a miniatura iam por cima dele).
PE_DOS_TEXTOS = max(estilos_da_edicao.PE_NO_COMERCIAL,
                    edicao_video.CANTO_DA_MINIATURA[1] + edicao_video.LARGURA_DA_MINIATURA) * videos.ESCALA


def _na_tela(tomada, ponto, quando):
    """Onde o ponto (x, y) do produto aparece na tela, em px, no começo ou no fim da tomada."""
    de, olha = (tomada["de"], tomada["olha"]) if quando == "de" else (tomada["ate"], tomada["olha_ate"])
    camera = desenho.Camera(de, [*olha, 0], 0, 1)
    x, y, fundo = camera.lente @ camera.giro @ ([*ponto, 0] - camera.lugar)
    return x / fundo, y / fundo


@pytest.mark.parametrize("medidas", [TENIS, GARRAFA])
@pytest.mark.parametrize("detalhes", [[], BOA["detalhes"]])
def test_o_plano_tem_o_produto_inteiro_acima_da_seta_e_dois_detalhes_de_perto(medidas, detalhes):
    if detalhes and medidas is GARRAFA:
        detalhes = [[120, 500], [700, 480]]
    plano = comercial.montar_o_plano("p.png", medidas, dict(BOA, detalhes=detalhes), sorteio=random.Random(3))
    tomadas = plano["tomadas"]
    assert len(tomadas) == 5 and tomadas[0]["comeca"] == 0 and 12.5 < plano["duracao"] == tomadas[-1]["fim"] < 14
    assert all(antes["fim"] == depois["comeca"] for antes, depois in zip(tomadas, tomadas[1:]))
    assert [tomada["cenario"] for tomada in tomadas] == ["madeira"] * 3 + ["cimento", "madeira"]
    unidade = max(medidas["largura"], medidas["altura"] / desenho.ALTURA_DO_PRODUTO)
    alto = medidas["altura"] / unidade
    for numero in (0, 3, 4):                # o produto inteiro: o pé logo acima da seta (54% da tela) ou, com ele alto, mais embaixo,
        for quando in ("de", "ate"):        # e o alto sempre abaixo dos textos da edição
            _x, pe = _na_tela(tomadas[numero], (0, 0), quando)
            _x, topo = _na_tela(tomadas[numero], (0, alto), quando)
            assert 1000 < pe < 1240 and topo > PE_DOS_TEXTOS and (pe < 1060 or topo < PE_DOS_TEXTOS + 60)
    assert all(tomada["ate"][2] < tomadas[0]["ate"][2] * 0.75 for tomada in tomadas[1:3])


# --- Os roteiros da câmera (o Rafael, 25/12/2026, 12h45: os vídeos de IA saíam todos no mesmo padrão) ---

DEITADO = dict(BOA, graus=90, fica_de_pe=False, deitado=True, detalhes=[[330, 370], [620, 620]])


def _plano(roteiro, medidas=TENIS, visto=BOA, semente=3):
    return comercial.montar_o_plano("p.png", medidas, visto, sorteio=random.Random(semente), roteiro=roteiro)


def test_o_roteiro_de_sempre_fica_e_os_outros_entram_no_sorteio_sem_repetir():
    feitos, sorteio = [{"cenarios": ["pedra"]}], random.Random(5)       # o de antes do sorteio, sem o roteiro anotado, foi o de sempre
    assert comercial.DETALHES in comercial.ROTEIROS and len(comercial.ROTEIROS) == 6
    for _ in range(60):
        roteiro = comercial.roteiro_da_vez(feitos, sorteio)
        assert roteiro not in [feito.get("roteiro", comercial.DETALHES) for feito in feitos[-comercial.SEM_REPETIR:]]
        feitos.append({"roteiro": roteiro})
    assert {feito["roteiro"] for feito in feitos[1:]} == set(comercial.ROTEIROS)
    assert comercial.roteiro_da_vez([]) in comercial.ROTEIROS


@pytest.mark.parametrize("roteiro", comercial.ROTEIROS)
@pytest.mark.parametrize("medidas, visto", [(TENIS, BOA), (GARRAFA, dict(BOA, detalhes=[])), (CHINELO, DEITADO),
                                            (TENIS, dict(DEITADO, detalhes=[]))])
def test_em_todo_roteiro_o_produto_aparece_inteiro_e_de_perto_sem_entrar_no_lugar_dos_textos(roteiro, medidas, visto):
    plano = _plano(roteiro, medidas, visto)
    tomadas, deitado = plano["tomadas"], plano["deitado"]
    assert plano["roteiro"] == roteiro and tomadas[0]["comeca"] == 0 and 12.5 < plano["duracao"] == tomadas[-1]["fim"] < 14
    assert all(antes["fim"] == depois["comeca"] for antes, depois in zip(tomadas, tomadas[1:]))
    unidade = max(medidas["largura"], medidas["altura"] / desenho.ALTURA_DO_PRODUTO)
    alto, meia, inteiros, de_perto = medidas["altura"] / unidade, medidas["largura"] / unidade / 2, 0, 0
    for tomada in tomadas:
        for quando in ("de", "ate"):
            if tomada[quando][2] < 2.4:                  # de perto, nos detalhes
                de_perto += 1
                continue
            inteiros += 1
            esquerda, pe = _na_tela(tomada, (-meia, 0), quando)
            direita, topo = _na_tela(tomada, (meia, alto), quando)
            assert topo > PE_DOS_TEXTOS and 1000 < pe < (1260 if deitado else 1240) and esquerda > 40 and direita < 1040
    assert inteiros >= 3 and de_perto >= 4
    # O filme acaba no produto inteiro, e a IA vê, antes do desenho, ele inteiro em cada lugar e os dois detalhes.
    assert tomadas[-1]["ate"][2] > 2.4
    provas = comercial.segundos_da_prova(tomadas)
    assert len(provas) == len({tomada["cenario"] for tomada in tomadas}) + 2 == len(set(provas))
    assert provas == sorted(provas) and 0 <= provas[0] and provas[-1] < plano["duracao"]


def _cobre(plano, camera, x, y):
    """O pixel (x, y) da tela cai dentro da superfície?"""
    u, v, fundo = np.linalg.inv(camera.ve(plano.origem, plano.u, plano.v)) @ (x, y, 1)
    if fundo <= 0:
        return False
    coluna, linha, _um = plano.na_textura @ (u / fundo, v / fundo, 1)
    altura, largura = plano.ceu.shape[:2]
    return 0 <= coluna < largura and 0 <= linha < altura


@pytest.mark.parametrize("no_chao", [False, True])
@pytest.mark.parametrize("graus", [6, 24])
def test_nenhum_canto_da_tela_fica_sem_cenario(tmp_path, monkeypatch, graus, no_chao):
    # No chinelo fotografado de 24 graus acima, a frente da bancada acabava antes do pé da tela, e sobrava uma lasca preta no canto.
    foto = np.zeros((300, 700, 4), np.uint8)
    foto[150:250, 60:640] = (90, 120, 180, 255)
    desenho.cv2.imwrite(str(tmp_path / "p.png"), foto)
    monkeypatch.setattr(desenho.Cenario, "_sombras", lambda self, produto: None)
    for roteiro in comercial.ROTEIROS:
        for medidas in (TENIS, GARRAFA):
            plano = _plano(roteiro, medidas, dict(BOA, graus=graus, no_chao=no_chao, detalhes=[]))
            filme = desenho.Filme(dict(plano, foto=str(tmp_path / "p.png"), escala=0.1))
            for tomada in plano["tomadas"]:
                for quando in (tomada["comeca"], tomada["fim"] - 1e-4):
                    camera, superficies = filme.camera(tomada, quando), filme.cenario(tomada).planos
                    for x, y in ((0, 0), (filme.largura - 1, 0), (0, filme.altura - 1), (filme.largura - 1, filme.altura - 1)):
                        assert any(_cobre(superficie, camera, x, y) for superficie in superficies), (roteiro, quando, x, y)


def test_de_perto_a_sombra_nao_se_solta_do_pe_do_produto_visto_de_cima():
    # No chinelo de 25/12/2026, fotografado de uns 25 graus acima, a câmera de perto descia, e a sombra aparecia embaixo do calcanhar,
    # como se ele flutuasse. De perto, a câmera fica na altura da foto; na foto de frente, desce, como antes.
    def alturas(graus):
        tomadas = _plano(comercial.DETALHES, visto=dict(BOA, graus=graus))["tomadas"]
        return [(tomada["de"][1] - tomada["olha"][1]) / tomada["de"][2] for tomada in tomadas]
    for graus in (9, 14, 24):
        assert all(abs(altura - math.tan(math.radians(graus))) < 0.001 for altura in alturas(graus)), graus
    longe, um, outro, *_resto = alturas(6)
    assert outro < um < longe


def test_cada_roteiro_tem_o_jeito_dele():
    planos = {roteiro: _plano(roteiro)["tomadas"] for roteiro in comercial.ROTEIROS}
    cenarios = {roteiro: list(dict.fromkeys(tomada["cenario"] for tomada in tomadas)) for roteiro, tomadas in planos.items()}
    assert planos[comercial.DE_PERTO][0]["ate"][2] < 2.4 < planos[comercial.DETALHES][0]["ate"][2]
    # Nos três lugares, a câmera segue de onde estava: só o cenário troca em volta do produto.
    lugares = planos[comercial.LUGARES][:3]
    assert len({tomada["cenario"] for tomada in lugares}) == 3 == len(cenarios[comercial.CORTES])
    assert all(antes["ate"] == depois["de"] and antes["olha_ate"] == depois["olha"] for antes, depois in zip(lugares, lugares[1:]))
    # O passeio é um plano só: a mesma cena, a câmera sem pulo e parando macia em cada ponto.
    passeio = planos[comercial.PASSEIO]
    assert len({(tomada["cenario"], tomada["parede"], tomada["semente"], tomada["lado"]) for tomada in passeio}) == 1
    assert all(antes[um] == depois[outro] for antes, depois in zip(passeio, passeio[1:])
               for um, outro in (("ate", "de"), ("olha_ate", "olha"), ("giro_ate", "giro"))) and all(tomada["macia"] for tomada in passeio)
    # O sol entra já com o vídeo andando: o 1º quadro escuro tiraria a cena da frase.
    (com_luz,) = [tomada for tomada in planos[comercial.LUZ] if "luz" in tomada]
    chega, dura = com_luz["luz"]["chega"]
    assert com_luz is not planos[comercial.LUZ][0] and com_luz["comeca"] < chega and chega + dura < com_luz["fim"]
    assert not [prova for prova in comercial.segundos_da_prova(planos[comercial.LUZ]) if com_luz["comeca"] <= prova < chega + dura]
    assert len(planos[comercial.CORTES]) == 7 and max(t["fim"] - t["comeca"] for t in planos[comercial.CORTES][:-1]) < 1.8


@pytest.mark.parametrize("medidas", [CHINELO, TENIS])
def test_o_deitado_e_visto_de_cima_inteiro_e_com_a_camera_virando(medidas):
    # 25/12/2026: o chinelo das Ofertas Exclusivas não ganhava vídeo, porque ele não fica de pé.
    visto = dict(BOA, graus=90, fica_de_pe=False, deitado=True, detalhes=[[330, 370], [620, 620]] if medidas is CHINELO else [])
    plano = comercial.montar_o_plano("p.png", medidas, visto, sorteio=random.Random(3))
    tomadas = plano["tomadas"]
    assert plano["deitado"] is True and len(tomadas) == 5 and 12.5 < plano["duracao"] < 14
    # A câmera fica quase bem em cima do ponto para onde olha (a menos de 7 graus) e vira devagar em cada tomada.
    assert all(math.dist(lugar[:2], olha) < 0.12 * lugar[2] for tomada in tomadas
               for lugar, olha in ((tomada["de"], tomada["olha"]), (tomada["ate"], tomada["olha_ate"])))
    assert all(3 <= abs(tomada["giro"] - tomada["giro_ate"]) <= 8 for tomada in tomadas)
    unidade = max(medidas["largura"], medidas["altura"] / desenho.ALTURA_DO_PRODUTO)
    alto, meia = medidas["altura"] / unidade, medidas["largura"] / unidade / 2
    for numero in (0, 3, 4):                # o produto inteiro, entre os textos do alto e o cartão do produto do app
        for quando in ("de", "ate"):
            esquerda, pe = _na_tela(tomadas[numero], (-meia, 0), quando)
            direita, topo = _na_tela(tomadas[numero], (meia, alto), quando)
            assert pe < 1260 and topo > PE_DOS_TEXTOS and esquerda > 40 and direita < 1040


def test_a_mesa_nao_tem_a_cor_do_produto_deitado():
    branco = [[222, 220, 215, 1.0]]
    marmore = {"cenario": "marmore", "segundo": "pedra"}
    assert comercial._os_cenarios(marmore, []) == ["marmore", "pedra"]
    deitado = comercial._os_cenarios(marmore, [], branco)
    assert "marmore" not in deitado and len(deitado) == 2
    assert comercial._os_cenarios(marmore, [], [[28, 29, 30, 1.0]]) == ["marmore", "pedra"]
    assert comercial.MESAS == {nome: jeito["cor"] for nome, jeito in desenho.CENARIOS.items()}


def test_a_prova_diz_a_ia_se_ele_esta_de_pe_ou_deitado(base):
    base["ia"], base["recorte"] = {"77": dict(BOA, graus=90, fica_de_pe=False, deitado=True)}, {"77": CHINELO}
    video, resultado = rodar(comercial.fazer_o_pedido(_pedido(), AGORA))
    assert resultado == comercial.FEITO and video["item"] == "77"
    assert "deitado numa mesa e visto de cima" in base["textos"][-1] and base["desenhos"][-1][0]["deitado"] is True
    rodar(comercial.fazer_o_pedido(_pedido("30"), AGORA))
    assert "posto numa bancada" in base["textos"][-1] and base["desenhos"][-1][0]["deitado"] is False


def test_o_movel_vai_no_chao_e_nao_em_cima_de_uma_bancada(base):
    # Na 1ª amostra dos campeões (25/12/2026), a cadeira em cima da bancada parecia de brinquedo.
    base["ia"] = {"77": dict(BOA, no_chao=True), "30": dict(BOA, no_chao=True, fica_de_pe=False, deitado=True)}
    rodar(comercial.fazer_o_pedido(_pedido(), AGORA))
    assert "de pé no chão de uma sala" in base["textos"][-1] and base["desenhos"][-1][0]["no_chao"] is True
    rodar(comercial.fazer_o_pedido(_pedido("30"), AGORA))
    assert base["desenhos"][-1][0]["no_chao"] is False and "deitado numa mesa" in base["textos"][-1]       # o tapete, visto de cima


def test_a_foto_do_campeao_que_o_recorte_recusa_tambem_vai_a_ia(base, monkeypatch):
    # Dos nove campeões de 25/12/2026, só a foto de um tinha o fundo liso: os dois que mais rendem ficavam de fora.
    _campeoes(monkeypatch, ("11", 304, 1000.0))
    base["recorte"], base["ia"] = {"11": {"motivo": recorte.FUNDO}}, {"11": dict(BOA, so_o_produto=False)}
    monkeypatch.setattr(comercial, "so_ele", lambda foto, saida, visto: TENIS)
    assert rodar(comercial.do_dia(AGORA)) is True
    assert [video["item"] for video in campeoes.por_usar()] == ["11"] and base["pedidos"][0] == ("foto", "11")
    # O dos outros segue passando a vez: há muitos.
    monkeypatch.setattr(campeoes, "campeoes", lambda agora=None: [])
    base["recorte"] = {"20": {"motivo": recorte.FUNDO}}
    base["pedidos"].clear()
    assert rodar(comercial.do_dia(AGORA + timedelta(days=1))) is True and ("foto", "20") not in base["pedidos"]


def test_a_foto_com_letras_em_volta_e_cortada_no_produto_e_recortada_de_novo(base, monkeypatch):
    # O farol de bicicleta e a rasteirinha das Ofertas Exclusivas: as letras do anúncio ficam fora da caixa do produto.
    chamadas, recortes = [], []

    def rodar_programa(programa, argumentos, espera):
        chamadas.append(argumentos)
        with open(argumentos[2], "wb") as arquivo:
            arquivo.write(b"77")
        return SimpleNamespace(returncode=0, stdout='{"caixa": [250.0, 100.0, 750.0, 900.0]}')

    def recortar(foto, saida, qualquer_fundo=False):
        recortes.append(qualquer_fundo)
        return TENIS if qualquer_fundo else {"motivo": recorte.SOLTO}
    monkeypatch.setattr(comercial, "_rodar", rodar_programa)
    monkeypatch.setattr(comercial, "recortar", recortar)
    base["ia"] = {"77": dict(BOA, em_volta=True), "20": dict(BOA, em_volta=True)}
    assert rodar(comercial.fazer_o_pedido(_pedido(), AGORA))[1] == comercial.FEITO
    assert chamadas[0][0] == "cortar" and chamadas[0][3] == "280,20,720,970" and recortes == [False, True]
    # Os dois pontos vistos de perto passam para a medida do pedaço cortado.
    visto = dict(BOA)
    comercial.so_ele("f.jpg", "s.png", visto)
    assert visto["detalhes"] == [[700.0, 125.0], [400.0, 875.0]]
    # No comercial do dia, a foto que o recorte recusa nem vai à IA: há outros produtos.
    base["pedidos"].clear()
    produto, _cenarios, olhados = rodar(comercial.fazer_um("v.mp4", AGORA))
    assert produto is None and base["pedidos"] == [] and {motivo for _p, motivo in olhados} == {recorte.SOLTO}
    # Sem a caixa, não há o que cortar.
    assert comercial.so_ele("f.jpg", "s.png", dict(BOA, caixa=None)) == {"motivo": comercial.SEM_O_PRODUTO}


def test_a_camera_vai_aos_dois_pontos_que_a_ia_apontou():
    plano = comercial.montar_o_plano("p.png", TENIS, BOA, sorteio=random.Random(3))
    pontos = comercial.os_detalhes(BOA, TENIS, 930)
    # O (600, 200) da foto: 20% da largura dela e 60% da altura; o pé do tênis está a 70%.
    assert pontos[0] == pytest.approx(((0.20 - 0.495) * 1000 / 930, 100 / 930), abs=0.002)
    for tomada, ponto in zip(plano["tomadas"][1:3], pontos):
        for quando in ("de", "ate"):
            x, y = _na_tela(tomada, ponto, quando)
            assert 330 < x < 750 and 600 < y < 1040


@pytest.mark.parametrize("detalhes", [None, [], [[600, 200]], [[600, 200], [610, 210]], [[600, 200], [950, 800]], [["a", "b"], [1, 2]], [5, 6]])
def test_sem_dois_pontos_no_produto_a_camera_passeia_por_ele_inteiro(detalhes):
    assert comercial.os_detalhes({"detalhes": detalhes}, TENIS, 930) == []


def test_a_parede_se_separa_da_cor_do_produto_e_o_cenario_nao_repete_o_do_ultimo():
    bege, azul = TENIS["cores"], [[40, 60, 150, 1.0]]
    assert comercial.parede_que_combina("pedra", azul) in ("#b98a6c", "#c7ae8e")
    assert comercial.parede_que_combina("pedra", bege) == "#7f95a3"
    assert comercial.parede_que_combina("pedra", bege, ("#7f95a3",)) != "#7f95a3"
    assert comercial._os_cenarios(BOA, []) == ["madeira", "cimento"] == comercial._os_cenarios(BOA, ["pedra", "madeira"])
    assert comercial._os_cenarios(BOA, ["madeira", "cimento"]) == ["cimento", "madeira"]
    assert comercial._os_cenarios({"cenario": "praia", "segundo": "pedra"}, []) == ["pedra", "madeira"]


# --- Para o Claude ---

def test_as_fotos_vao_num_caso_com_o_numero_de_cada_produto(base, capsys):
    base["foto"] = {"https://fotos/30.jpg": None}
    assert comercial.main(["fotos"]) == 0
    dito = capsys.readouterr().out
    assert "3 candidato(s)" in dito and "2 foto(s)" in dito and "Produto" not in dito and "Serra" not in dito
    caso = os.path.join(casos_robo.PASTA, os.listdir(casos_robo.PASTA)[0])
    assert sorted(nome for nome in os.listdir(caso) if nome != "caso.json") == ["foto_01.jpg", "foto_03.jpg", "produtos.json"]
    with open(os.path.join(caso, "produtos.json"), encoding="utf-8") as arquivo:
        assert [produto["item"] for produto in json.load(arquivo)] == ["20", "30", "31"]


def test_a_amostra_vai_so_aos_casos_e_o_log_diz_so_os_numeros(base, capsys):
    base["recorte"] = {"20": {"motivo": recorte.SOLTO}}
    assert comercial.main(["amostra", "1"]) == 0
    dito = capsys.readouterr().out
    assert f"Comercial 1: 1 {recorte.SOLTO}, 1 feito; roteiro detalhes; em " in dito
    assert "Comerciais: 1 nos casos" in dito and "Produto" not in dito
    caso = os.path.join(casos_robo.PASTA, os.listdir(casos_robo.PASTA)[0])
    assert "comercial_01.mp4" in os.listdir(caso) and not campeoes.por_usar() and not db.ler_config(comercial.CHAVE, {})
    assert comercial.main([]) == 2


def test_cada_amostra_e_de_um_produto(base, capsys, monkeypatch):
    # Três amostras inteiras, de uns 37 MB cada, não couberam no pacote dos casos: vai a cópia leve de cada uma.
    leves = []
    monkeypatch.setattr(comercial, "_mais_leve", lambda video: leves.append(os.path.basename(video)))
    assert comercial.main(["amostra", "2"]) == 0 and "Comerciais: 2 nos casos" in capsys.readouterr().out
    assert leves == ["comercial_01.mp4", "comercial_02.mp4"]
    assert [item for tipo, item in base["pedidos"] if tipo == "foto"] == ["20", "30"]


@pytest.mark.parametrize("falha", ["sem o ffmpeg", "demorou", "erro", ""])
def test_sem_a_copia_leve_a_amostra_vai_inteira(monkeypatch, tmp_path, falha):
    # O CI não tem o ffmpeg: a amostra inteira se perdia com o erro dele (PR #977).
    video = tmp_path / "comercial_01.mp4"
    video.write_bytes(b"inteiro")

    def rodar_o_ffmpeg(comando, **_resto):
        if falha == "sem o ffmpeg":
            raise FileNotFoundError("ffmpeg")
        with open(comando[-1], "wb") as arquivo:
            arquivo.write(b"leve")
        if falha == "demorou":
            raise comercial.subprocess.TimeoutExpired("ffmpeg", 300)
        return SimpleNamespace(returncode=1 if falha else 0)
    monkeypatch.setattr(comercial.subprocess, "run", rodar_o_ffmpeg)
    comercial._mais_leve(str(video))
    assert video.read_bytes() == (b"inteiro" if falha else b"leve") and not list(tmp_path.glob("*.leve.mp4"))


def test_o_robo_segue_o_programa_que_nao_termina(monkeypatch):
    def trava(*_a, **_k):
        raise comercial.subprocess.TimeoutExpired("x", 1)
    monkeypatch.setattr(comercial.subprocess, "run", trava)
    assert comercial.recortar("foto", "saida.png") == {} and comercial._desenhar({"duracao": 1}, "v.mp4") is False


def test_o_video_leva_a_marca_que_lembra_do_rotulo_de_ia(tmp_path):
    if not comercial.shutil.which("ffmpeg"):
        pytest.skip("sem o ffmpeg")
    cru, marcado = str(tmp_path / "cru.mp4"), str(tmp_path / "marcado.mp4")
    comercial.subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=90x160:d=0.4", cru], check=True)
    assert not videos.marca_de_ia(cru)
    assert videos.com_a_marca_do_comercial(cru, marcado) and videos.marca_de_ia(marcado)
    assert not videos.com_a_marca_do_comercial(str(tmp_path / "nao_ha.mp4"), str(tmp_path / "x.mp4"))


# --- O produto que o Rafael escolhe (video_do_produto) ---

def _pedido(item="77", **campos):
    return dict({"id": "1_2", "item": item, "nome": "Tênis de corrida", "link": f"https://shopee.com.br/product/9/{item}",
                 "imagem": f"https://fotos/{item}.jpg", "valor": 12.5, "vendas": 400, "nota": 4.9, "foto": ""}, **campos)


def test_o_comercial_do_produto_que_ele_pediu_fica_fora_da_fila(base):
    # Pedido do Rafael de 25/12/2026, 3h40: o vídeo de um produto específico. Ele vai ao pedido, e não à fila dos horários.
    video, resultado = rodar(comercial.fazer_o_pedido(_pedido(), AGORA))
    assert resultado == comercial.FEITO and video["id"].startswith("pedido_comercial_") and os.path.exists(video["caminho_video"])
    (guardado,) = campeoes.por_usar()
    assert guardado["pedido"] is True and guardado["comercial"] is True and campeoes.na_frente(AGORA) == []
    assert campeoes.so_do_rafael(video["id"]) and not campeoes.eh_de_campeao(video["id"])
    # Ele não tira a vez do comercial do dia, que segue contando só os dele, e a medida do tempo fica para a estimativa.
    assert rodar(comercial.do_dia(AGORA)) is True and [v["item"] for v in campeoes.por_usar() if v.get("loja")] == ["20"]
    assert comercial.minutos_do_ultimo() >= 0 and len(comercial.ler()["feitos"]) == 2


def test_a_foto_que_nao_serve_no_pedido_nao_fica_anotada_como_ruim(base):
    base["ia"] = {"77": dict(BOA, por_cima=True)}
    assert rodar(comercial.fazer_o_pedido(_pedido(), AGORA)) == (None, comercial.POR_CIMA)
    assert not comercial.ler().get("recusados") and not campeoes.por_usar()
    assert comercial.minutos_do_ultimo() == comercial.MINUTOS_SEM_MEDIDA


def test_o_print_que_ele_manda_vira_so_o_produto(base, monkeypatch, tmp_path):
    # O print vem com a tela do celular em volta: a IA dá a caixa do produto, e só esse pedaço vai ao recorte.
    print_dele, chamadas = tmp_path / "print.jpg", []
    print_dele.write_bytes(b"88")

    async def escreve(pedido, imagens=None):
        if "print de um" in pedido or "print do" in pedido:
            return json.dumps(resposta)
        return json.dumps(PROVA if len(imagens) > 1 else BOA)

    def rodar_programa(programa, argumentos, espera):
        chamadas.append((programa, argumentos))
        with open(argumentos[2], "wb") as arquivo:
            arquivo.write(b"99")
        return SimpleNamespace(returncode=0, stdout='{"caixa": [170.0, 70.0, 830.0, 930.0]}')
    monkeypatch.setattr("api_gemini.gerar_texto_gemini", escreve)
    monkeypatch.setattr(comercial, "_rodar", rodar_programa)
    resposta = {"achei": True, "caixa": [200, 100, 800, 900]}
    video, resultado = rodar(comercial.fazer_o_pedido(_pedido(foto=str(print_dele)), AGORA))
    assert resultado == comercial.FEITO and video["item"] == "77"
    (programa, argumentos), = chamadas
    assert programa == "recorte_da_foto.py" and argumentos[0] == "cortar" and argumentos[3] == "200,100,800,900"
    assert print_dele.read_bytes() == b"88"             # a dele fica como veio, até o pedido sair da lista
    for resposta in ({"achei": False, "caixa": [0, 0, 1000, 1000]}, {"achei": True, "caixa": [1, 2]}, {"achei": True, "caixa": "x"},
                     {"achei": True, "caixa": [500, 500, 510, 520]}):
        assert rodar(comercial.fazer_o_pedido(_pedido(foto=str(print_dele)), AGORA)) == (None, comercial.SEM_O_PRODUTO)
    resposta = "x"
    assert rodar(comercial.fazer_o_pedido(_pedido(foto=str(print_dele)), AGORA)) == (None, comercial.SEM_RESPOSTA)


def test_o_pedaco_cortado_do_print_tem_uma_folga(tmp_path):
    cv2 = pytest.importorskip("cv2")
    import numpy as np
    tela, saida = np.full((1000, 500, 3), 255, np.uint8), str(tmp_path / "pedaco.jpg")
    tela[300:700, 100:400] = (30, 60, 200)
    cv2.imwrite(str(tmp_path / "print.png"), tela)
    assert recorte.main(["cortar", str(tmp_path / "print.png"), saida, "300,200,700,800"]) == 0
    pedaco = cv2.imread(saida)
    # O produto inteiro (400 x 300), com FOLGA_DO_PRINT em volta, e nada do resto da tela.
    assert 400 < pedaco.shape[0] < 480 and 300 < pedaco.shape[1] < 360 and tuple(pedaco[pedaco.shape[0] // 2, 5]) > (200, 200, 200)
    assert recorte.main(["cortar", str(tmp_path / "nao_existe.png"), saida, "0,0,1000,1000"]) == 1
    assert recorte.main(["cortar", str(tmp_path / "print.png"), saida, "500,500,510,510"]) == 1


def test_a_foto_que_ele_manda_pode_ter_qualquer_fundo(tmp_path, monkeypatch):
    cv2 = pytest.importorskip("cv2")
    import numpy as np
    sorte = np.random.default_rng(3)
    foto = sorte.integers(0, 255, (400, 400, 3), dtype=np.uint8)
    cv2.imwrite(str(tmp_path / "foto.png"), foto)
    alfa = np.zeros((400, 400), np.float32)
    alfa[80:320, 100:300] = 1.0
    monkeypatch.setattr(recorte, "contorno", lambda _foto: alfa)
    monkeypatch.setattr(recorte, "nitidez", lambda imagem: cv2.resize(imagem, None, fx=2, fy=2), raising=False)
    assert recorte.recortar(str(tmp_path / "foto.png"), str(tmp_path / "s.png")) == {"motivo": recorte.FUNDO}
    assert recorte.LADO_DO_PRINT <= 400 < recorte.LADO_MENOR
    feito = recorte.por_que_nao_serve(recorte.medidas(alfa), foto, recorte.LADO_DO_PRINT)
    assert feito == "" and recorte.por_que_nao_serve(recorte.medidas(alfa), foto) == recorte.PEQUENO


def test_o_produto_que_so_encosta_na_beira_da_foto_esta_inteiro():
    """Um círculo que encosta na beira, o mesmo cortado por ela, uma caixa que sai da foto e a ponta de um cabo que sai dela."""
    cv2 = pytest.importorskip("cv2")
    import numpy as np

    def visto(desenhar):
        alfa = np.zeros((800, 800), np.uint8)
        desenhar(alfa)
        return recorte.por_que_nao_serve(recorte.medidas(alfa.astype(np.float32)), np.zeros((800, 800, 3), np.uint8))

    assert visto(lambda alfa: cv2.circle(alfa, (400, 400), 300, 1, -1)) == ""
    for meio in ((300, 400), (499, 400), (400, 300), (400, 499)):
        assert visto(lambda alfa: cv2.circle(alfa, meio, 300, 1, -1)) == ""
    for meio in ((260, 400), (540, 400), (400, 260), (400, 540)):
        assert visto(lambda alfa: cv2.circle(alfa, meio, 300, 1, -1)) == recorte.CORTADO
    assert visto(lambda alfa: cv2.rectangle(alfa, (0, 200), (500, 600), 1, -1)) == recorte.CORTADO

    def com_o_cabo(alfa):
        cv2.circle(alfa, (400, 400), 200, 1, -1)
        cv2.line(alfa, (400, 400), (799, 420), 1, 12)
    assert visto(com_o_cabo) == recorte.CORTADO
