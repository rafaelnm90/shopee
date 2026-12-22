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
    legenda = bm.montar_legenda_achadinho("Caneca Amo Café <3 & Leite", "20", 20, "4.8", "https://s.shopee.com.br/a",
                                          "☕ Café com amor <3")
    assert "📦 <b>Caneca Amo Café &lt;3 &amp; Leite</b>" in legenda and legenda.startswith("☕ Café com amor &lt;3")
    assert "R$ 25,00" in legenda and "R$ 20,00" in legenda and "-20% OFF" in legenda


def test_o_garimpo_posta_com_o_nome_limpo(bm, monkeypatch):
    # O nome vai limpo à IA e à legenda; o do anúncio inteiro só serve à busca.
    from conftest import rodar
    vistos = {}

    async def ofertas(palavra, limite=40):
        return [{"itemId": 7, "productName": "Organizador  Porta Joias (Sem Ca", "price": "30", "priceDiscountRate": 40,
                 "ratingStar": "4.9", "imageUrl": "https://cf.shopee.com.br/x", "productLink": "https://shopee.com.br/x"}]

    async def ia(nome, *_resto):
        vistos["ia"] = nome
        return None

    async def converter(link, etiquetas):
        return link

    def legenda(nome, *resto):
        vistos["legenda"] = nome
        raise KeyboardInterrupt         # daqui em diante é a foto e o envio

    monkeypatch.setattr(bm, "ler_achadinhos_config", lambda: {
        "nichos": [{"nome": "Casa", "destino": -1, "keywords": ["porta joias"]}]})
    monkeypatch.setattr(bm, "sortear_nichos_organico", lambda nichos, config: nichos)
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", ofertas)
    monkeypatch.setattr(bm, "achadinho_ja_enviado", lambda item: False)
    monkeypatch.setattr(bm, "gerar_copy_achadinho_ia", ia)
    monkeypatch.setattr(bm, "converter_link_shopee", converter)
    monkeypatch.setattr(bm, "montar_legenda_achadinho", legenda)
    with pytest.raises(KeyboardInterrupt):
        rodar(bm.processar_garimpo_automatico(forcado=True))
    assert vistos == {"ia": "Organizador Porta Joias", "legenda": "Organizador Porta Joias"}
