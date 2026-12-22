"""O post do Achadinhos: o nome do anúncio limpo e a legenda que o Telegram aceita."""
import pytest


@pytest.mark.parametrize("anuncio, limpo", [
    # Visto no canal em 20 e 21/12/2026: o título já vem cortado do anúncio, no meio de uma palavra.
    ("Organizador Porta Joias  Acrílico (Sem Ca", "Organizador Porta Joias Acrílico"),
    ("Kit 5 Ganchos Adesivos [Pronta Entr", "Kit 5 Ganchos Adesivos"),
    ("Chinelo Bebê Chinelo Infantil Baby Chinelo Baby Chinelo Bebe", "Chinelo Bebê Infantil Baby"),
    ("Fone De Ouvido Bluetooth Com -", "Fone De Ouvido Bluetooth"),
    ("Tênis De Corrida , Palma Completa , Placa De Carbono", "Tênis De Corrida, Palma Completa, Placa De Carbono"),
    ("Garrafa Térmica (500 ml) Inox", "Garrafa Térmica (500 ml) Inox"),
    ("Copo Térmico (Preto)", "Copo Térmico (Preto)"), ("", ""), (None, "")])
def test_o_nome_do_anuncio_sai_sem_a_sobra(bm, anuncio, limpo):
    assert bm.limpar_nome_produto(anuncio) == limpo


def test_a_legenda_do_achadinho_nao_quebra_com_um_sinal_de_menor_no_nome(bm):
    legenda = bm.montar_legenda_achadinho("Caneca Amo Café <3 & Leite", "20", 20, "⭐ 4,8 · 350 vendidos",
                                          "https://s.shopee.com.br/a", "☕ Café com amor <3")
    assert "📦 <b>Caneca Amo Café &lt;3 &amp; Leite</b>" in legenda and legenda.startswith("☕ Café com amor &lt;3")
    assert "R$ 25,00" in legenda and "R$ 20,00" in legenda and "-20% OFF" in legenda
    assert "⭐ 4,8 · 350 vendidos" in legenda and legenda.endswith("Preço e estoque podem mudar.</i>")


def test_com_varios_precos_o_post_diz_a_partir_de(bm):
    # O preço que muda com a cor ou o tamanho não ganha o "De ... por": o de antes seria de outra opção.
    legenda = bm.montar_legenda_achadinho("Meia", 10.5, 30, "", "link", "🧦 Oi", varios_precos=True)
    assert "🏷️ A partir de <b>R$ 10,50</b>  ·  🔥 <b>-30% OFF</b>" in legenda
    assert "💸 De" not in legenda and "⭐" not in legenda


ANUNCIO = "Conjunto De Relógios Femininos De 6 Peças , De Quartzo Com Pulseira De Liga Unissex Da Moda Strass"
CORTADO = "Conjunto De Relógios Femininos De 6 Peças, De Quartzo"


@pytest.mark.parametrize("curto, nome", [
    ("Kit com 6 Relógios Femininos de Quartzo", "Kit com 6 Relógios Femininos de Quartzo"),
    ("\"Relógios Femininos 6 Peças\"", "Relógios Femininos 6 Peças"),
    ("Relógio Feminino", "Relógio Feminino"),
    # O que não é do anúncio, tem um número que ele não diz ou passa do tamanho dá lugar ao nome dele, cortado.
    ("Pulseira de couro com 12 peças", CORTADO), ("Bolsa térmica grande", CORTADO), ("Colares 6", CORTADO),
    ("Conjunto de relógios femininos lindos para toda ocasião especial", CORTADO), ("", CORTADO), (None, CORTADO)])
def test_o_nome_curto_so_vale_se_fala_do_mesmo_produto(bm, curto, nome):
    assert bm.nome_do_achadinho(curto, ANUNCIO) == nome and len(nome) <= bm.MAXIMO_DO_NOME_DO_ACHADINHO


def test_a_ia_da_a_chamada_e_o_nome_no_mesmo_pedido(bm, monkeypatch):
    from conftest import rodar
    pedidos = []

    async def ia(pedido):
        pedidos.append(pedido)
        return "Linha 1: ⌚ O kit perfeito pra cada look do dia\n\nLinha 2: Kit com 6 Relógios Femininos de Quartzo\n"
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    assert rodar(bm.textos_do_achadinho(ANUNCIO)) == ("⌚ O kit perfeito pra cada look do dia",
                                                      "Kit com 6 Relógios Femininos de Quartzo")
    assert len(pedidos) == 1 and ANUNCIO in pedidos[0]

    async def sem_ia(_pedido):
        return None
    monkeypatch.setattr(bm, "gerar_texto_gemini", sem_ia)
    gancho, nome = rodar(bm.textos_do_achadinho(ANUNCIO))
    assert gancho in bm.ABERTURAS_ACHADINHO and nome.startswith("Conjunto De Relógios Femininos")


def test_nenhuma_abertura_promete_o_que_o_robo_nao_conferiu(bm):
    # "Baixou de novo" e "oferta relâmpago" saíam sorteadas, sem o robô ter visto o preço de antes nem o prazo.
    juntas = " ".join(bm.ABERTURAS_ACHADINHO).lower()
    assert not any(p in juntas for p in ("baixou", "relâmpago", "acaba", "último", "voltou"))


def _oferta(item, desconto, nota="4.8", vendas=500):
    return {"itemId": item, "priceDiscountRate": desconto, "ratingStar": nota, "sales": vendas}


def test_so_o_anuncio_bom_entra_e_sem_ele_outra_palavra_do_nicho_e_tentada(bm, monkeypatch):
    # 22/12/2026: os Achadinhos escolhiam só pelo maior desconto e não venderam nada em 3 meses. Agora, a mesma régua
    # da Shopee Vídeo (nota 4,5 e 100 vendidos) vem antes do desconto.
    from conftest import rodar
    prateleira = {"ruim": [_oferta(1, 80, nota="4.2"), _oferta(2, 70, vendas=12), _oferta(3, 10), _oferta(4, 60)],
                  "boa": [_oferta(5, 30), _oferta(6, 45, nota="4.5", vendas=100), _oferta(7, 90, nota=None)]}
    buscas = []

    async def buscar(palavra, limite=40):
        buscas.append(palavra)
        return list(prateleira.get(palavra, []))
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(bm, "achadinho_ja_enviado", lambda item: item == "4")
    monkeypatch.setattr(bm.random, "sample", lambda lista, quantos: list(lista)[:quantos])
    oferta, palavra = rodar(bm.escolher_achadinho(["ruim", "boa", "outra"]))
    assert (oferta["itemId"], palavra, buscas) == (6, "boa", ["ruim", "boa"])
    buscas.clear()
    assert rodar(bm.escolher_achadinho(["ruim", "vazia", "nada", "boa"])) == (None, "nada")
    assert len(buscas) == bm.PALAVRAS_POR_GARIMPO


def test_o_garimpo_posta_com_o_nome_curto_a_prova_e_o_preco_de_entrada(bm, monkeypatch):
    from conftest import rodar
    vistos = {}

    async def ofertas(palavra, limite=40):
        return [{"itemId": 7, "productName": "Organizador  Porta Joias (Sem Ca", "price": "30", "priceDiscountRate": 40,
                 "priceMin": "30", "priceMax": "42", "ratingStar": "4.9", "sales": 1530,
                 "imageUrl": "https://cf.shopee.com.br/x", "productLink": "https://shopee.com.br/x"}]

    async def ia(pedido):
        vistos["pedido"] = pedido
        return "💍 Cada joia no seu lugar\nPorta Joias Organizador"

    async def converter(link, etiquetas):
        return link

    def legenda(*partes):
        vistos["legenda"] = partes
        raise KeyboardInterrupt         # daqui em diante é a foto e o envio

    monkeypatch.setattr(bm, "ler_achadinhos_config", lambda: {
        "nichos": [{"nome": "Casa", "destino": -1, "keywords": ["porta joias"]}]})
    monkeypatch.setattr(bm, "sortear_nichos_organico", lambda nichos, config: nichos)
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", ofertas)
    monkeypatch.setattr(bm, "achadinho_ja_enviado", lambda item: False)
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm, "converter_link_shopee", converter)
    monkeypatch.setattr(bm, "montar_legenda_achadinho", legenda)
    with pytest.raises(KeyboardInterrupt):
        rodar(bm.processar_garimpo_automatico(forcado=True))
    # O nome vai limpo à IA; o do anúncio inteiro só serve à busca.
    assert "este nome: Organizador Porta Joias\n" in vistos["pedido"]
    assert vistos["legenda"] == ("Porta Joias Organizador", 30.0, 40, "⭐ 4,9 · 1,5 mil vendidos", "https://shopee.com.br/x",
                                 "💍 Cada joia no seu lugar", True)
