"""As lojas das Ofertas Exclusivas (ofertas_exclusivas): a tela lida pelo robô, os produtos pela API e a vez deles na busca."""
from datetime import datetime, timedelta

import pytest

import db
import ofertas_exclusivas as exclusivas
import postador_shopee_video as ps
import robo_shopee_video as robo
import videos_dos_campeoes as campeoes
from conftest import consultar, inserir, rodar

AGORA = datetime(2026, 12, 24, 16, 0, tzinfo=exclusivas.fuso_horario)
SAPATOS = ("Loja  dos Sapatos ", ["15,5%"] * 4, "Válido de: 23/12/2026 - Sem horário de término", "Ativa")
CALCADOS = ("Calçados da Serra", ["16,5%"] * 4, "Válido de: 25/11/2026 - 28/02/2027", "Ativa")
CASA = ("Tudo da Casa", ["13,5%", "9,5%"], "Válido de: 11/11/2026 - Sem horário de término", "Ativa")
ACABADA = ("Loja que Acabou", ["20%"], "Válido de: 01/11/2026 - 30/11/2026", "Expirada")


def _no(texto, caixa, ident=""):
    x1, y1, x2, y2 = caixa
    return (f'<node text="{texto}" resource-id="{ident}" class="android.widget.TextView" clickable="false" '
            f'package="com.shopee.br" bounds="[{x1},{y1}][{x2},{y2}]" />')


def _cartao(topo, loja):
    """Um cartão como no Motorola (24/12/2026): a foto da loja, o nome ao lado, as comissões dos produtos, o Salvar e a validade."""
    nome, taxas, validade, situacao = loja
    return ([_no("", (55, topo, 147, topo + 91), "AN_ShopHeader_Image_Img"), _no(nome, (168, topo, 475, topo + 42)),
             _no("4.8", (207, topo + 47, 252, topo + 90)), _no("Comissão Extra", (101, topo + 143, 272, topo + 175))]
            + [_no(f"Comissão {taxa}", (55 + 273 * n, topo + 478, 307 + 273 * n, topo + 510)) for n, taxa in enumerate(taxas)]
            + [_no("Salvar", (891, topo + 562, 988, topo + 604)), _no(situacao, (56, topo + 681, 128, topo + 724)),
               _no(validade, (165, topo + 682, 790, topo + 723))])


class Celular:
    """A página que rola: só os nós dentro da tela aparecem, como na leitura da tela do Motorola."""

    def __init__(self, *lojas, titulo="Ofertas Exclusivas"):
        self.titulo, self.rolou, self.toques = titulo, 0, []
        self.nos = [(494 + 813 * n, loja) for n, loja in enumerate(lojas)]

    def dump_hierarchy(self):
        nos = [_no("", (126, 105, 961, 168), "labelActionBarTitle"), _no(self.titulo, (126, 105, 563, 168))]
        for topo, loja in self.nos:
            for no in _cartao(topo - self.rolou, loja):
                alto = int(no.split('bounds="[')[1].split(",")[1].split("]")[0])
                nos += [no] if 428 <= alto <= 2380 else []
        return "<hierarchy>" + "".join(nos) + "</hierarchy>"

    def window_size(self):
        return 1080, 2400

    def swipe(self, _x, de, _x2, ate, _segundos):
        fim = max(0, 494 + 813 * len(self.nos) - 2380)
        self.rolou = min(fim, max(0, self.rolou + de - ate + 120))

    def click(self, x, y):
        self.toques.append((x, y))


@pytest.fixture(autouse=True)
def sem_caminho(monkeypatch):
    """O caminho até a página e a volta ao Eu têm os testes deles; e, no servidor, a tabela já existe (o bot_mestre cria)."""
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(robo.time, "sleep", lambda s: None)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    monkeypatch.setattr(robo, "ir_ao_inicio", lambda d: None)
    monkeypatch.setattr(robo, "seguir", lambda d, caminho: None)
    monkeypatch.setattr(robo, "tocar", lambda d, alvo, espera=0: None)
    monkeypatch.setattr(robo, "voltar", lambda d, ate, vezes=15: None)


def _ler(*lojas):
    celular = Celular(*lojas)
    quantas = robo.ler_as_exclusivas(celular, AGORA)
    assert celular.toques == []                 # só lendo: nem o Salvar, nem um produto
    return quantas


def test_a_pagina_e_lida_inteira_so_rolando():
    assert _ler(SAPATOS, CALCADOS, CASA, ACABADA) == 4
    assert exclusivas.ler()["lojas"] == [
        {"nome": "Loja dos Sapatos", "comissao": 15.5, "ate": "", "ativa": True, "numero": None},
        {"nome": "Calçados da Serra", "comissao": 16.5, "ate": "2027-02-28", "ativa": True, "numero": None},
        {"nome": "Tudo da Casa", "comissao": 13.5, "ate": "", "ativa": True, "numero": None},
        {"nome": "Loja que Acabou", "comissao": 20.0, "ate": "2026-11-30", "ativa": False, "numero": None}]
    # Valem as ativas e dentro do prazo, a que paga mais primeiro.
    assert [loja["nome"] for loja in exclusivas.lojas(AGORA)] == ["Calçados da Serra", "Loja dos Sapatos", "Tudo da Casa"]
    assert "Calçados da Serra" not in [loja["nome"] for loja in exclusivas.lojas(AGORA + timedelta(days=90))]
    # O registro é lido num log público: só contagens.
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?", robo.PROCESSO_DAS_EXCLUSIVAS) == (
        "lida", "4 loja(s), 3 com o convite valendo")


def test_o_cartao_cortado_embaixo_e_completado_pela_tela_seguinte():
    celular = Celular(SAPATOS, CALCADOS, CASA)
    lidas = {}
    assert exclusivas.juntar(lidas, exclusivas.lojas_na_tela(ps.elementos(celular.dump_hierarchy())))
    assert lidas["Tudo da Casa"] == {"nome": "Tudo da Casa", "comissao": 0.0, "ate": "", "ativa": False}
    ps.rolar(celular)
    assert exclusivas.juntar(lidas, exclusivas.lojas_na_tela(ps.elementos(celular.dump_hierarchy())))
    assert lidas["Tudo da Casa"]["comissao"] == 13.5 and lidas["Tudo da Casa"]["ativa"]
    assert not exclusivas.juntar(lidas, exclusivas.lojas_na_tela(ps.elementos(celular.dump_hierarchy())))


def test_o_atalho_da_aba_oferta_nao_e_a_pagina():
    def pagina(*nos):
        return exclusivas.na_pagina(ps.elementos("<hierarchy>" + "".join(nos) + "</hierarchy>"))
    barra = _no("", (126, 105, 961, 168), "labelActionBarTitle")
    assert pagina(barra, _no("Ofertas Exclusivas", (126, 105, 563, 168)))
    assert not pagina(barra, _no("Criadores", (126, 105, 563, 168)), _no("Ofertas Exclusivas", (443, 654, 638, 718)))
    assert not pagina(_no("Ofertas Exclusivas", (443, 654, 638, 718)))
    with pytest.raises(robo.Parada) as parada:
        robo.ler_as_exclusivas(Celular(SAPATOS, titulo="Oferta"), AGORA)
    assert parada.value.motivo == robo.MOTIVO_SEM_AS_EXCLUSIVAS


def test_a_leitura_e_de_3_em_3_dias_com_uma_tentativa_por_dia(monkeypatch):
    assert exclusivas.pendente(AGORA)
    lidas = []
    monkeypatch.setattr(robo, "ler_as_exclusivas", lambda d, agora: (lidas.append(agora), exclusivas.anotar_a_tentativa(agora)))
    robo._ler_as_exclusivas_junto(None, AGORA)
    robo._ler_as_exclusivas_junto(None, AGORA + timedelta(hours=2))
    assert len(lidas) == 1 and exclusivas.pendente(AGORA + timedelta(days=1))          # a que parou volta no dia seguinte
    exclusivas.guardar({}, AGORA)
    assert not exclusivas.pendente(AGORA + timedelta(days=2)) and exclusivas.pendente(AGORA + timedelta(days=3))


def test_a_leitura_que_para_nao_derruba_a_rodada_nem_apaga_as_lojas(monkeypatch):
    _ler(SAPATOS)
    monkeypatch.setattr(robo, "abrir_as_exclusivas", lambda d: (_ for _ in ()).throw(robo.Parada(robo.MOTIVO_SEM_AS_EXCLUSIVAS)))
    robo._ler_as_exclusivas_junto(None, AGORA + timedelta(days=5))
    assert consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ? ORDER BY rowid DESC",
                     robo.PROCESSO_DAS_EXCLUSIVAS) == ("parou", robo.MOTIVO_SEM_AS_EXCLUSIVAS, 0)
    assert len(exclusivas.ler()["lojas"]) == 1
    # A página que abre sem loja nenhuma também deixa as de antes.
    monkeypatch.setattr(robo, "abrir_as_exclusivas", lambda d: None)
    assert robo.ler_as_exclusivas(Celular(), AGORA) == 0 and len(exclusivas.ler()["lojas"]) == 1


def _oferta(item, preco, taxa_do_vendedor, vendas=500, nota="4.8", link=True):
    return {"itemId": item, "productName": f"Produto {item}", "priceMin": str(preco), "ratingStar": nota, "sales": vendas,
            "productLink": f"https://shopee.com.br/product/9/{item}" if link else "", "imageUrl": f"https://fotos/{item}.jpg",
            "commissionRate": str(taxa_do_vendedor + 0.03),
            "sellerCommissionRate": str(taxa_do_vendedor), "shopeeCommissionRate": "0.03"}


@pytest.fixture
def api(monkeypatch):
    """A API de afiliado de mentira: o número de cada loja (None = não respondeu) e os produtos dela."""
    feito = {"numeros": {"Loja dos Sapatos": [None, 71], "Calçados da Serra": [72], "Tudo da Casa": [0]}, "ofertas": {}, "pedidas": []}

    async def pelo_nome(nome):
        feito["pedidas"].append(nome)
        fila = feito["numeros"][nome]
        return fila.pop(0) if len(fila) > 1 else fila[0]

    async def da_loja(numero):
        return feito["ofertas"].get(numero, [])

    async def sem_esperar(_s):
        return None
    monkeypatch.setattr(exclusivas.api_shopee, "loja_pelo_nome", pelo_nome)
    monkeypatch.setattr(exclusivas.api_shopee, "ofertas_da_loja", da_loja)
    monkeypatch.setattr(exclusivas.asyncio, "sleep", sem_esperar)
    return feito


def test_os_produtos_sao_os_anuncios_bons_do_que_mais_vale_para_o_que_menos(api):
    _ler(SAPATOS, CALCADOS, CASA)
    api["ofertas"] = {
        71: [_oferta(n, 50 + n, 0.14, vendas=200) for n in range(1, 7)] + [_oferta(9, 99, 0.14, vendas=40), _oferta(10, 99, 0.14, nota="4.2"),
                                                                       _oferta(11, 9, 0.14), _oferta(12, 99, 0.14, link=False)],
        72: [_oferta(20, 197.94, 0.15, vendas=121), _oferta(21, 60, 0.15, vendas=5000)]}
    produtos = rodar(exclusivas.produtos_para_a_busca(AGORA))
    # 197,94 x 16,5% x 2 (121 vendidos) passa de 60 x 16,5% x 3 (5.000); de cada loja, só os POR_LOJA melhores.
    assert [p["id"] for p in produtos] == ["20", "21", "6", "5", "4", "3"]
    # A foto e o link do anúncio vão junto: o Claude faz o vídeo do que não tem vídeo nos grupos (comercial_da_foto).
    assert produtos[0] == {"id": "20", "nome": "Produto 20", "loja": "Calçados da Serra", "porcento": 16.5, "valor": 32.66,
                           "preco": 197.94, "nota": 4.8, "vendas": 121, "imagem": "https://fotos/20.jpg",
                           "link": "https://shopee.com.br/product/9/20"}
    assert exclusivas.ler()["produtos"] == produtos
    # O número achado fica guardado, também depois de outra leitura da tela; a loja que a API não acha é procurada de novo.
    assert api["pedidas"] == ["Calçados da Serra", "Loja dos Sapatos", "Loja dos Sapatos", "Tudo da Casa"]
    _ler(SAPATOS, CALCADOS, CASA)
    api["pedidas"].clear()
    rodar(exclusivas.produtos_para_a_busca(AGORA))
    assert api["pedidas"] == ["Tudo da Casa"]


def test_a_escolha_diz_que_o_video_e_das_ofertas_exclusivas():
    import assistente_shopee_video as asv
    escolha = {"entre": 10, "valor": 32.66, "vendas": 121, "nota": 4.9, "exclusiva": True}
    assert asv.linha_da_escolha(escolha) == (
        "💰 Escolhido entre os próximos 10 vídeos por pagar e vender mais: uns R$ 32,66 por venda, 121 vendidos, nota 4,9. "
        "Também é de uma loja das suas Ofertas Exclusivas, com a comissão maior.\n")
    video = {"id": "viral:exclusiva_1_2", "valor": 32.66, "vendas": 121, "nota": 4.9}
    assert "(P194 1 e P308 1). É de uma loja das suas Ofertas Exclusivas" in robo.de_onde_veio_o_video(video, "viral")
    assert "Exclusivas" not in robo.de_onde_veio_o_video(dict(video, id="viral:campeao_1_2"), "viral")


def test_o_painel_mostra_as_lojas_mesmo_antes_da_1a_busca():
    assert campeoes.linha_do_painel() == ""
    _ler(SAPATOS, CALCADOS)
    db.atualizar_config(exclusivas.CHAVE, lambda dados: [loja.update(ate="") for loja in dados["lojas"]])
    assert campeoes.linha_do_painel() == ("\n\n🤝 <b>Ofertas Exclusivas:</b> 2 lojas convidaram você, com até 16,5% de comissão. Procuro "
                                          "vídeos dos produtos delas todo dia: 0 na fila.")
