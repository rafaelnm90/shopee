"""Carrosséis de casa no Instagram e no TikTok, a 1ª parte: o plano (tema, produtos, textos e links)."""
import json
import logging
from datetime import datetime

import pytest

import api_gemini
import api_shopee
import carrosseis
import registro_processos
from conftest import rodar, consultar
from fuso import fuso_horario

AGORA = datetime(2026, 12, 13, 15, 0, tzinfo=fuso_horario)


def _oferta(item, nome="Luminária de mesa", preco="50.00", nota=4.8, vendidos=500, comissao="0.08", loja=7):
    return {"itemId": item, "productName": nome, "priceMin": preco, "price": preco, "ratingStar": str(nota),
            "sales": vendidos, "commissionRate": comissao, "imageUrl": f"https://img.exemplo.com/{item}.jpg",
            "productLink": f"https://shopee.com.br/product/{loja}/{item}"}


def _ia(monkeypatch, *respostas):
    fila = list(respostas)
    pedidos = []

    async def gerar(prompt, imagens=None):
        pedidos.append(prompt)
        return fila.pop(0) if fila else None

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    return pedidos


TEMA = json.dumps({"tema": "Luminárias para um quarto aconchegante",
                   "buscas": ["luminária de mesa", "abajur", "fita de led", "luminária de parede", "luz noturna",
                              "cordão de luz", "abajur", "vela de led"]})


def _conjunto(numeros=(1, 2, 3, 4, 5, 6), legenda="Qual você levaria? Comenta QUERO que te mando os links no "
                                                   "direct! #decoração #quarto #achadinhos"):
    return json.dumps({"titulo": "6 luzes para um quarto aconchegante", "legenda": legenda,
                       "produtos": [{"numero": n, "nome": f"Luminária {n}", "frase": "Luz quente para relaxar"}
                                    for n in numeros]})


def _buscar(por_busca):
    async def buscar(busca, limite=10, sort_type=2, **_):
        return por_busca.get(busca, [])
    return buscar


def _converter(falha=False):
    async def converter(link, sub_id_nicho="geral", **_):
        if falha:
            return link
        return f"https://s.shopee.com.br/{'-'.join(sub_id_nicho)}-{link.rsplit('/', 1)[-1]}"
    return converter


def _por_busca():
    return {"luminária de mesa": [_oferta(1), _oferta(2, vendidos=50)], "abajur": [_oferta(3, preco="120.00")],
            "fita de led": [_oferta(4), _oferta(1)], "luminária de parede": [_oferta(5, vendidos=1500)],
            "luz noturna": [_oferta(6, nota=4.2), _oferta(7)], "cordão de luz": [_oferta(8)],
            "vela de led": [_oferta(9, comissao="0")]}


def test_candidato_so_aceita_o_anuncio_bom_e_soma_o_valor():
    assert carrosseis.candidato(_oferta(1, nota=4.4)) is None
    assert carrosseis.candidato(_oferta(1, vendidos=99)) is None
    assert carrosseis.candidato(_oferta(1, comissao="0")) is None
    assert carrosseis.candidato(dict(_oferta(1), productLink="")) is None
    item = carrosseis.candidato(_oferta(1, preco="50.00", vendidos=1200, comissao="0.08"))
    assert item["chave"] == "prod_7_1" and item["por_venda"] == 4.0 and item["valor"] == 12.0   # peso 3
    assert carrosseis.candidato(_oferta(1, preco="50.00", vendidos=300, comissao="0.08"))["valor"] == 8.0


def test_ofertas_do_tema_sem_repetir_sem_os_recentes_e_do_maior_valor_para_o_menor():
    achados = rodar(carrosseis.ofertas_do_tema(list(_por_busca()), fora={"prod_7_8"}, buscar=_buscar(_por_busca())))
    chaves = [c["chave"] for c in achados]
    # O 2 (50 vendidos), o 6 (nota 4,2) e o 9 (sem comissão) ficam de fora; o 8 é de um carrossel recente;
    # o 1 aparece em duas buscas e entra uma vez, com a busca em que apareceu primeiro.
    assert sorted(chaves) == ["prod_7_1", "prod_7_3", "prod_7_4", "prod_7_5", "prod_7_7"]
    assert chaves[0] in ("prod_7_3", "prod_7_5")                     # 9,60 x 2 e 4,00 x 3: os de maior valor
    assert next(c for c in achados if c["chave"] == "prod_7_1")["busca"] == "luminária de mesa"


def test_escolher_o_tema_tira_as_buscas_repetidas_e_recusa_o_tema_ja_usado(monkeypatch):
    pedidos = _ia(monkeypatch, TEMA)
    tema = rodar(carrosseis.escolher_o_tema(recentes=["Organização da pia"], agora=AGORA))
    assert tema["tema"] == "Luminárias para um quarto aconchegante"
    assert tema["buscas"].count("abajur") == 1 and len(tema["buscas"]) == 7
    assert "Organização da pia" in pedidos[0] and "13/12/2026" in pedidos[0]
    _ia(monkeypatch, TEMA)
    assert rodar(carrosseis.escolher_o_tema(recentes=["luminárias para um quarto aconchegante"])) is None
    _ia(monkeypatch, json.dumps({"tema": "Cozinha", "buscas": ["panela", "faca"]}))
    assert rodar(carrosseis.escolher_o_tema(recentes=[])) is None   # poucas buscas
    _ia(monkeypatch, "sem json")
    assert rodar(carrosseis.escolher_o_tema(recentes=[])) is None


def test_conferir_e_escrever_confere_a_resposta_da_ia(monkeypatch):
    candidatos = [carrosseis.candidato(_oferta(n)) for n in range(1, 9)]
    _ia(monkeypatch, _conjunto(numeros=(8, 1, 2, 3, 4, 5)))
    conjunto = rodar(carrosseis.conferir_e_escrever("Luminárias", candidatos))
    assert [p["chave"] for p in conjunto["produtos"]][:2] == ["prod_7_8", "prod_7_1"]
    assert conjunto["produtos"][0]["nome_curto"] == "Luminária 8" and conjunto["produtos"][0]["frase"]
    ruins = [_conjunto(numeros=(1, 2, 3, 4, 5)), _conjunto(numeros=(1, 1, 2, 3, 4, 5)),
             _conjunto(numeros=(1, 2, 3, 4, 5, 99)), _conjunto(legenda="Gostou? #casa #quarto #luz"),
             _conjunto(legenda="Comenta QUERO #a #b #c #d #e #f"), _conjunto(legenda="Comenta QUERO #a")]
    for resposta in ruins:
        _ia(monkeypatch, resposta)
        assert rodar(carrosseis.conferir_e_escrever("Luminárias", candidatos)) is None, resposta
    _ia(monkeypatch, _conjunto())
    assert rodar(carrosseis.conferir_e_escrever("Luminárias", candidatos[:5])) is None    # poucos candidatos


def test_planejar_guarda_o_plano_com_os_links_das_duas_redes_e_o_registro_so_tem_numeros(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    _ia(monkeypatch, TEMA, _conjunto(numeros=(1, 2, 3, 4, 5, 6)))
    por_busca = _por_busca()
    por_busca["luz noturna"].append(_oferta(10))
    plano = rodar(carrosseis.planejar(agora=AGORA, buscar=_buscar(por_busca), converter=_converter()))
    assert plano["id"] and len(plano["produtos"]) == 6 and set(plano["links"]) == {"instagram", "tiktok"}
    assert all(link.startswith("https://s.shopee.com.br/carrossel-instagram-") for link in plano["links"]["instagram"])
    assert all("-tiktok-" in link for link in plano["links"]["tiktok"])
    salvo = consultar("SELECT tema, estado, plano FROM carrosseis")
    assert salvo[0] == plano["tema"] and salvo[1] == "planejado"
    assert json.loads(salvo[2])["links"] == plano["links"]
    # Os produtos deste carrossel não voltam nos próximos DIAS_SEM_REPETIR dias, e o tema entra nos recentes.
    assert {p["chave"] for p in plano["produtos"]} <= carrosseis.produtos_recentes(agora=AGORA)
    assert carrosseis.temas_recentes() == [plano["tema"]]
    linha = consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE robo = 'carrosseis' "
                      "ORDER BY rowid DESC")
    assert linha[0] == "planejado" and linha[2] == 1 and "Luminária" not in linha[1]
    resumo = carrosseis.resumo_do_plano(plano)
    assert "6 produto(s)" in resumo and "Luminária" not in resumo and "shopee" not in resumo
    assert "Luminária" not in caplog.text


@pytest.mark.parametrize("parte", ["tema", "conjunto", "links"])
def test_planejar_sem_alguma_parte_nao_guarda_nada_e_diz_o_porque(monkeypatch, parte):
    respostas = {"tema": ("sem json",), "conjunto": (TEMA, "sem json"), "links": (TEMA, _conjunto())}[parte]
    _ia(monkeypatch, *respostas)
    plano = rodar(carrosseis.planejar(agora=AGORA, buscar=_buscar(_por_busca()),
                                      converter=_converter(falha=parte == "links")))
    assert plano is None and consultar("SELECT COUNT(*) FROM carrosseis")[0] == 0
    resultado = consultar("SELECT resultado, ok FROM registro_processos WHERE robo = 'carrosseis' ORDER BY rowid DESC")
    assert resultado == ({"tema": "sem tema", "conjunto": "sem conjunto", "links": "sem links"}[parte], 0)
    assert carrosseis.resumo_do_plano(plano).startswith("❌")


def test_produto_de_carrossel_antigo_volta_depois_dos_dias_sem_repetir():
    plano = {"tema": "Banheiro", "produtos": [{"chave": "prod_1_2"}]}
    carrosseis.guardar_o_plano(plano, agora=datetime(2026, 11, 1, 10, 0, tzinfo=fuso_horario))
    carrosseis.guardar_o_plano(dict(plano, produtos=[{"chave": "prod_3_4"}]), agora=AGORA)
    assert carrosseis.produtos_recentes(agora=AGORA) == {"prod_3_4"}
    assert carrosseis.temas_recentes() == ["Banheiro", "Banheiro"]


def test_fica_desligado_ate_o_ok_e_a_etiqueta_aparece_no_relatorio_de_vendas():
    import vendas
    assert carrosseis.ligado() is False
    assert api_shopee.ETIQUETA_CARROSSEL == "carrossel"
    assert vendas.canal("carrossel-instagram") == "carrossel"
    assert "Carrosséis" in vendas.NOMES_DOS_CANAIS["carrossel"]


def test_linha_de_comando(monkeypatch, capsys):
    assert carrosseis.main([]) == 2

    async def sem_plano(**_):
        return None

    monkeypatch.setattr(carrosseis, "planejar", sem_plano)
    assert carrosseis.main(["plano"]) == 1 and "❌" in capsys.readouterr().out
    assert registro_processos  # o módulo anota pelo registro_processos (o checkup conta)
