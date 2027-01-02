"""O post do Achadinhos: o nome do anúncio limpo e a legenda que o Telegram aceita."""
import io

import pytest

from conftest import consultar, rodar


@pytest.mark.parametrize("anuncio, limpo", [
    # Visto no canal em 20 e 21/12/2026: o título já vem cortado do anúncio, no meio de uma palavra.
    ("Organizador Porta Joias  Acrílico (Sem Ca", "Organizador Porta Joias Acrílico"),
    ("Kit 5 Ganchos Adesivos [Pronta Entr", "Kit 5 Ganchos Adesivos"),
    ("Chinelo Bebê Chinelo Infantil Baby Chinelo Baby Chinelo Bebe", "Chinelo Bebê Infantil Baby"),
    ("Fone De Ouvido Bluetooth Com -", "Fone De Ouvido Bluetooth"),
    ("Tênis De Corrida , Palma Completa , Placa De Carbono", "Tênis De Corrida, Palma Completa, Placa De Carbono"),
    ("Garrafa Térmica (500 ml) Inox", "Garrafa Térmica (500 ml) Inox"),
    ("Copo Térmico (Preto)", "Copo Térmico (Preto)"), ("", ""), (None, ""),
    # Visto na Central em 27/12/2026: o vendedor escreve sem o acento, e a mesma palavra às vezes vem com ele mais adiante.
    ("Relogio Feminino Cobra Dourado", "Relógio Feminino Cobra Dourado"), ("MAQUINA De Café Eletrica", "MÁQUINA De Café Elétrica"),
    ("Pufe Baú Pufe Redondo Bau Sala", "Pufe Baú Redondo Sala")])
def test_o_nome_do_anuncio_sai_sem_a_sobra(bm, anuncio, limpo):
    assert bm.limpar_nome_produto(anuncio) == limpo


def test_o_produto_com_o_preco_vem_na_1a_linha_do_achadinho(bm):
    # 22/12/2026: a notificação do celular só mostra o começo do post, que era a frase da IA, sem o produto nem o preço.
    # O sinal de menor no nome ou na frase não pode quebrar o HTML.
    legenda = bm.montar_legenda_achadinho("Caneca Amo Café <3 & Leite", "20", 20, "⭐ 4,8 · 350 vendidos",
                                          "https://s.shopee.com.br/a", "☕ Café com amor <3")
    assert legenda.split("\n") == [
        "📦 <b>Caneca Amo Café &lt;3 &amp; Leite</b> por <b>R$\u00a020,00</b>", "☕ Café com amor &lt;3", "",
        "💸 De <s>R$ 25,00</s>  ·  🔥 <b>-20% OFF</b>", "⭐ 4,8 · 350 vendidos", "",
        "🔗 <b>Confira a oferta aqui</b> 👇", "https://s.shopee.com.br/a", "", "<i>⏳ Preço e estoque podem mudar.</i>"]


def test_com_varios_precos_o_post_diz_a_partir_de(bm):
    # O preço que muda com a cor ou o tamanho não ganha o "De", que seria de outra opção, nem o preço de cada peça.
    legenda = bm.montar_legenda_achadinho("Kit 3 Meias", 10.5, 30, "", "link", "🧦 Oi", varios_precos=True)
    assert legenda.startswith("📦 <b>Kit 3 Meias</b> a partir de <b>R$\u00a010,50</b>\n🧦 Oi\n\n🔥 <b>-30% OFF</b>\n\n🔗")
    assert "💸 De" not in legenda and "⭐" not in legenda and "cada" not in legenda


def test_sem_desconto_nem_prova_o_post_nao_ganha_linha_vazia_a_mais(bm, monkeypatch):
    legenda = bm.montar_legenda_achadinho("Meia", 10.5, 0, "", "link", "🧦 Oi")
    assert legenda.startswith("📦 <b>Meia</b> por <b>R$\u00a010,50</b>\n🧦 Oi\n\n🔗 ")
    monkeypatch.setattr(bm.random, "choice", lambda lista: lista[0])
    sem_preco = bm.montar_legenda_achadinho("Meia", "Consultar na Loja", 0, "", "link")
    assert sem_preco == f"📦 <b>Meia</b>\n{bm.ABERTURAS_ACHADINHO[0]}\n\n🔗 <b>Confira a oferta aqui</b> 👇\nlink"


@pytest.mark.parametrize("nome, preco, cada", [
    ("Kit com 6 Relógios Femininos de Quartzo", 37.99, "R$ 6,34"),      # 6,3316: o centavo sobe
    ("Kit 3 Sutiãs Sem Costura", 30.0, "R$ 10,00"), ("Kit 12 Pares de Meias", 24.0, "R$ 2,00"),
    ("Jogo de Panelas 5 Peças", 199.9, "R$ 39,98"), ("Conjunto 4 Copos 300ml", 40.0, "R$ 10,00"),
    # Sem a quantidade, com outra medida, com duas quantidades ou com um "mais", o post não diz quanto sai cada peça.
    ("Caneca Térmica 500 ml", 40.0, ""), ("Kit 2 em 1 Escova Secadora", 90.0, ""), ("Kit 110V Furadeira", 90.0, ""),
    ("Kit 2 Lençóis Casal 4 Peças", 80.0, ""), ("Kit 3 Camisetas + 2 Bermudas", 80.0, ""),
    ("Kit 100 Parafusos", 20.0, ""), ("Kit 1 Tapete", 20.0, ""), ("Kit 1.5 Litros", 20.0, ""), ("Kit 3 Meias", None, "")])
def test_o_kit_diz_quanto_sai_cada_peca(bm, nome, preco, cada):
    assert bm.preco_de_cada_peca(nome, preco) == (f"🧮 Sai a <b>{cada}</b> cada" if cada else "")


def test_o_preco_de_cada_peca_vai_embaixo_do_desconto(bm):
    legenda = bm.montar_legenda_achadinho("Kit 3 Sutiãs", 37.99, 37, "⭐ 4,8 · 350 vendidos", "link", "👙 Conforto")
    assert "-37% OFF</b>\n🧮 Sai a <b>R$ 12,67</b> cada\n⭐ 4,8" in legenda


ANUNCIO = "Conjunto De Relógios Femininos De 6 Peças , De Quartzo Com Pulseira De Liga Unissex Da Moda Strass"
CORTADO = "Conjunto De Relógios Femininos De 6 Peças, De Quartzo"


@pytest.mark.parametrize("curto, nome", [
    ("Kit com 6 Relógios Femininos de Quartzo", "Kit com 6 Relógios Femininos de Quartzo"),
    ("\"Relógios Femininos 6 Peças\"", "Relógios Femininos 6 Peças"),
    ("Relógio Feminino", "Relógio Feminino"), ("Relogio Feminino de Pecas", "Relógio Feminino de Peças"),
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
                                                      "Kit com 6 Relógios Femininos de Quartzo", None)
    assert len(pedidos) == 1 and ANUNCIO in pedidos[0] and "Linha 3" not in pedidos[0]
    # 23/12/2026: a chamada de um tênis infantil dizia "prontos pra aula" nas férias da escola.
    assert f"Hoje é {bm.rotinas.epoca_do_ano(bm.datetime.now(bm.fuso_horario))}: nada de outra época do ano" in pedidos[0]
    # 24/12/2026: com a data no pedido, o jogo de cama e o relógio saíram "nas férias"; a época só no produto dela.
    assert "não cite as férias nem a estação, a não ser que o produto seja mesmo dela" in pedidos[0]

    async def sem_ia(_pedido):
        return None
    monkeypatch.setattr(bm, "gerar_texto_gemini", sem_ia)
    gancho, nome, topico = rodar(bm.textos_do_achadinho(ANUNCIO, ["Relógios", "Casa"]))
    assert gancho in bm.ABERTURAS_ACHADINHO and nome.startswith("Conjunto De Relógios Femininos") and topico is None


@pytest.mark.parametrize("chamada, anuncio, curto", [
    # 24/12/2026: o rímel saiu com esta chamada; em 25/12, às 12h21, o sérum, com a de baixo.
    ("👁️ Cílios de boneca que duram o dia todo", "Rimel Preto A Prova D'agua Volume 7D", "Rímel Preto à Prova d'Água"),
    ("🌙 Acorde com o cabelo mais forte e cheio", "Sérum Noturno Crescimento Capilar 100ml", "Sérum Noturno Capilar 100 ml")])
def test_a_chamada_que_promete_da_lugar_a_uma_abertura_pronta(bm, monkeypatch, chamada, anuncio, curto):
    from conftest import rodar
    pedidos = []

    async def ia(pedido):
        pedidos.append(pedido)
        return f"{chamada}\n{curto}"
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    gancho, nome, _topico = rodar(bm.textos_do_achadinho(anuncio))
    assert gancho in bm.ABERTURAS_ACHADINHO and nome == curto       # o nome curto da IA continua valendo
    assert "fale do momento de usar" in pedidos[0]


def test_a_chamada_nao_fala_da_festa_que_ja_passou(bm, monkeypatch):
    from datetime import date

    from conftest import rodar
    chamada = "🎄 Deixe sua casa com a cara do Natal"

    async def ia(_pedido):
        return f"{chamada}\nLuz de Cortina LED RGB com USB"
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    # 01/01/2027, 21h46: o achadinho saiu com ela uma semana depois do Natal. Antes dele, ela vale.
    for dia, sai in ((date(2027, 1, 1), False), (date(2026, 12, 10), True)):
        monkeypatch.setattr(bm.epocas, "_hoje", lambda _agora=None, dia=dia: dia)
        gancho, nome, _topico = rodar(bm.textos_do_achadinho("Luz de Cortina Inteligente LED RGB com USB"))
        assert (gancho == chamada) is sai and (gancho in bm.ABERTURAS_ACHADINHO) is not sai and nome == "Luz de Cortina LED RGB com USB"


@pytest.mark.parametrize("terceira, numero", [("2", 2), ("Linha 3: 1", 1), ("1.", 1), ("0", 0), ("3 = Pets", 3), ("Pets", None)])
def test_a_ia_diz_no_mesmo_pedido_o_topico_do_produto(bm, monkeypatch, terceira, numero):
    from conftest import rodar
    pedidos = []

    async def ia(pedido):
        pedidos.append(pedido)
        return f"🚗 Ilumine a estrada\nFarol de Milha Redondo\n{terceira}"
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    assert rodar(bm.textos_do_achadinho("Kit Farol Milha Auxiliar Led Redondo Par", ["Celular", "Casa", "Pets"], 1)) == (
        "🚗 Ilumine a estrada", "Farol de Milha Redondo", numero)
    assert "exatamente 3 linhas" in pedidos[0] and "1 = Celular; 2 = Casa; 3 = Pets; ou 0" in pedidos[0]


def test_o_produto_fora_do_nicho_vai_ao_topico_certo_ou_so_as_ofertas_do_dia(bm):
    # 22/12/2026: a busca por palavra levou um farol de carro ao tópico Celular e Acessórios.
    celular, casa = {"nome": "Celular", "thread_id": "9"}, {"nome": "Casa", "thread_id": "4"}
    assert bm.nicho_do_produto(2, celular, [celular, casa]) is casa
    assert bm.nicho_do_produto(1, celular, [celular, casa]) is celular
    for sem_resposta in (None, 7, -1):
        assert bm.nicho_do_produto(sem_resposta, celular, [celular, casa]) is celular
    ofertas = bm.nicho_do_produto(0, celular, [celular, casa])
    assert (ofertas["destino"], ofertas["thread_id"]) == (bm.ESPELHO_ACHADINHOS_DESTINO, bm.ESPELHO_ACHADINHOS_TOPICO)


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


def test_o_preco_de_um_acessorio_nao_vira_achadinho_nem_o_mais_barato_do_buscador(bm, monkeypatch):
    # Aula 309 do curso 25: há anúncio cujo menor preço é o da meia, e a foto é a do sapato. O post "a partir de" engana.
    from conftest import rodar
    sapato = dict(_oferta(1, 80), productName="Sapato", priceMin="9.90", priceMax="189.90")
    tenis = dict(_oferta(2, 20), productName="Tênis", priceMin="59.90", priceMax="79.90")

    async def buscar(palavra, limite=40):
        return [sapato, tenis]
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(bm, "achadinho_ja_enviado", lambda item: False)
    assert rodar(bm.escolher_achadinho(["calçado"])) == (tenis, "calçado")
    escolhas, menor, maior = bm.escolher_destaques([sapato, tenis])
    assert "MAIS BARATO" in escolhas[0][0] and escolhas[0][1] is tenis and (menor, maior) == (59.9, 59.9)
    # Só ele na busca: a resposta não fica vazia, e a linha dele mostra a faixa inteira do preço.
    escolhas, menor, _maior = bm.escolher_destaques([sapato])
    assert escolhas[0][1] is sapato and menor == 9.9 and "R$ 9,90 a R$ 189,90" in bm.detalhes_da_oferta(sapato)


async def _sem_foto(_endereco):
    return None


def _foto_do_produto(cor=(200, 40, 40), lado=900):
    from PIL import Image
    saida = io.BytesIO()
    Image.new("RGB", (lado, lado), cor).save(saida, "PNG")
    return saida.getvalue()


@pytest.mark.parametrize("topicos, resposta, marca", [
    (["Celular", "Casa"], "🎧 Som\nFone sem fio\n1\nLinha 4: Marca Famosa", "Marca Famosa"),
    (["Celular"], "🎧 Som\nFone sem fio\nMarca Famosa", "Marca Famosa"),
    (["Celular", "Casa"], "🎧 Som\nFone sem fio\n1\nnenhuma", None), (["Celular"], "🎧 Som\nFone sem fio\nNão há marca", None),
    (["Celular", "Casa"], "🎧 Som\nFone sem fio\n1", None), (["Celular"], None, None)])
def test_a_foto_do_anuncio_vai_no_mesmo_pedido_e_a_ia_diz_a_marca(bm, monkeypatch, topicos, resposta, marca):
    from conftest import rodar
    pedidos, visto = [], {}

    async def ia(pedido, imagens=None):
        pedidos.append((pedido, imagens))
        return resposta
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    _chamada, _nome, topico = rodar(bm.textos_do_achadinho("Fone de Ouvido Sem Fio", topicos, 1, _foto_do_produto(), visto))
    assert visto == ({"marca": marca} if marca else {}) and topico == (1 if resposta and len(topicos) > 1 else None)
    ((pedido, ((dados, tipo),)),) = pedidos
    linhas = 2 + (len(topicos) > 1) + 1
    assert f"exatamente {linhas} linhas" in pedido and f"Linha {linhas}: só o nome da marca famosa" in pedido
    from PIL import Image
    assert tipo == "image/jpeg" and max(Image.open(io.BytesIO(dados)).size) == bm.LADO_DA_FOTO_NA_IA
    # A foto que não abre vai sem a pergunta da marca, como antes.
    rodar(bm.textos_do_achadinho("Fone de Ouvido Sem Fio", topicos, 1, b"foto", visto))
    assert pedidos[1][1] is None and "marca famosa" not in pedidos[1][0]


def test_o_achadinho_que_parece_replica_da_lugar_ao_proximo_e_nao_volta(bm, monkeypatch):
    # Em 26/12/2026, 19h53: um fone de R$ 21 com o logo de uma marca na caixa, num anúncio que não dizia a marca.
    from conftest import rodar
    fones = [{"itemId": item, "productName": nome, "price": "21", "priceDiscountRate": desconto, "ratingStar": "4.8", "sales": 4300,
              "imageUrl": f"https://exemplo/{item}", "productLink": "https://exemplo"}
             for item, nome, desconto in ((1, "Fone de Ouvido Sem Fio", 61), (2, "Fone MarcaBoa Original", 50), (3, "Fone Simples", 40))]
    marcas, tipos = {1: "MarcaBoa", 2: "MarcaBoa", 3: "nenhuma"}, {1: [2], 2: [2], 3: []}

    async def ofertas(palavra, limite=40):
        return list(fones)

    async def ia(pedido, imagens=None):
        item = next(f["itemId"] for f in fones if f["productName"] in pedido)
        return f"🎧 Som\nFone de ouvido\n{marcas[item]}"

    async def quem_vende(item):
        return {"itemId": item, "shopType": tipos[int(item)]}

    async def foto(_endereco):
        return _foto_do_produto()

    async def nenhum():
        return None
    for nome in ("achadinho_do_que_vendeu", "achadinho_da_exclusiva", "achadinho_da_epoca", "achadinho_do_clima"):
        monkeypatch.setattr(bm, nome, nenhum)
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", ofertas)
    monkeypatch.setattr(bm, "achadinho_ja_enviado", lambda item: False)
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm, "_foto_do_anuncio", foto)
    monkeypatch.setattr(bm.replicas.api_shopee, "quem_vende", quem_vende)
    nicho = {"nome": "Celular", "destino": -1, "keywords": ["fone"]}
    oferta, de_fora, da_foto, textos = rodar(bm._achadinho_do_nicho(nicho, [nicho]))
    # O 1º não diz a marca que a foto mostra; o 2º diz, e pode ir.
    assert oferta["itemId"] == 2 and not de_fora and da_foto == _foto_do_produto() and textos[1] == "Fone de ouvido"
    assert set(bm.replicas.fora()) == {"1"}
    # Ele não volta, nem quando os outros acabam, e o nicho sem nenhum que sirva fica sem o post.
    marcas[2] = marcas[3] = "OutraMarca"
    assert rodar(bm._achadinho_do_nicho(nicho, [nicho])) is None and set(bm.replicas.fora()) == {"1", "2", "3"}


def test_o_garimpo_posta_com_o_nome_curto_a_prova_e_o_preco_de_entrada(bm, monkeypatch):
    from conftest import rodar
    monkeypatch.setattr(bm, "_foto_do_anuncio", _sem_foto)
    vistos = {}

    async def ofertas(palavra, limite=40):
        return [{"itemId": 7, "productName": "Organizador  Porta Joias (Sem Ca", "price": "30", "priceDiscountRate": 40,
                 "priceMin": "30", "priceMax": "42", "ratingStar": "4.9", "sales": 1530,
                 "imageUrl": "https://cf.shopee.com.br/x", "productLink": "https://shopee.com.br/x"}]

    async def ia(pedido):
        vistos["pedido"] = pedido
        return "💍 Cada joia no seu lugar\nPorta Joias Organizador"

    async def converter(link, etiquetas, avisar_falha=True):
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
    # Aula 310 do curso 25: "um de cada cor" vendeu de 2 a 5 por pessoa. O frete, a IA não sabe.
    assert "levar mais de um" in vistos["pedido"] and "desconto, frete ou prazo" in vistos["pedido"]
    assert vistos["legenda"] == ("Porta Joias Organizador", 30.0, 40, "⭐ 4,9 · 1,5 mil vendidos", "https://shopee.com.br/x",
                                 "💍 Cada joia no seu lugar", True, "", "")


@pytest.mark.parametrize("resposta, topicos, etiqueta", [
    ("2", [4, 247], "Casa"),            # o tópico certo e o feed central
    ("1", [9, 247], "Celular"),
    ("0", [247], "ofertas")])           # nenhum combina: só o feed central, uma vez
def test_o_garimpo_posta_no_topico_que_a_ia_disse(bm, monkeypatch, resposta, topicos, etiqueta):
    from conftest import rodar
    envios, etiquetas_do_link, botoes, tocaram = [], [], [], []

    class Foto:
        file_id = "foto"

    class Enviada:
        photo = [Foto()]
        reply_markup = "o botão do post"

    async def ofertas(palavra, limite=40):
        return [{"itemId": 7, "productName": "Kit Farol Milha", "price": "30", "priceDiscountRate": 40, "ratingStar": "4.9",
                 "sales": 887, "imageUrl": "https://cf.shopee.com.br/x", "productLink": "https://shopee.com.br/x"}]

    async def ia(pedido):
        return f"🚗 Ilumine a estrada\nKit Farol Milha\n{resposta}"

    async def converter(link, etiquetas, avisar_falha=True):
        etiquetas_do_link.append(etiquetas)
        return f"https://s.shopee.com.br/{len(etiquetas)}"

    async def enviar(chat_id, photo, caption, parse_mode, message_thread_id, reply_markup, disable_notification=None):
        envios.append((str(chat_id), message_thread_id))
        botoes.append(reply_markup)
        tocaram.append(not disable_notification)
        return Enviada()

    async def sem_esperar(_s):
        return None

    class Resposta:
        status = 200

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        async def read(self):
            return b"foto"

    class Sessao(Resposta):
        def get(self, _url):
            return Resposta()

    grupo = bm.ESPELHO_ACHADINHOS_DESTINO
    monkeypatch.setattr(bm, "ler_achadinhos_config", lambda: {"nichos": [
        {"nome": "Celular", "destino": grupo, "thread_id": "9", "keywords": ["led"]},
        {"nome": "Casa", "destino": grupo, "thread_id": "4", "keywords": ["pote"]}]})
    monkeypatch.setattr(bm, "sortear_nichos_organico", lambda nichos, config: nichos[:1])
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", ofertas)
    monkeypatch.setattr(bm, "achadinho_ja_enviado", lambda item: False)
    monkeypatch.setattr(bm, "registrar_achadinho_enviado", lambda item, nicho: None)
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm, "converter_link_shopee", converter)
    monkeypatch.setattr(bm.aiohttp, "ClientSession", Sessao)
    monkeypatch.setattr(type(bm.bot), "send_photo", lambda _bot, **dados: enviar(**dados))
    monkeypatch.setattr(bm.asyncio, "sleep", sem_esperar)
    rodar(bm.processar_garimpo_automatico(forcado=True))
    assert envios == [(grupo, topico) for topico in topicos]
    # O link do post e o do Mandar no WhatsApp, que diz quem veio por um amigo; a cópia nas ofertas do dia leva o mesmo botão.
    do_post = [bm.api_shopee.ETIQUETA_ACHADINHOS, "foto", etiqueta]
    assert etiquetas_do_link == [do_post, do_post + [bm.rotinas.ETIQUETA_DO_AMIGO]]
    from urllib.parse import unquote
    # O de abrir em cima, com o link do post, como nos cupons (25/12/2026).
    (abrir,), (para_o_amigo,) = botoes[0].inline_keyboard
    assert (abrir.text, abrir.url) == (bm.rotinas.BOTAO_DA_OFERTA, "https://s.shopee.com.br/3")
    pronto = unquote(para_o_amigo.url)
    # O amigo que recebe a oferta recebe também o convite do grupo das ofertas (23/12/2026).
    assert pronto == ("https://wa.me/?text=Lembrei de você 😄 Kit Farol Milha por R$ 30,00 na Shopee:\nhttps://s.shopee.com.br/4\n\n"
                      f"Todo dia tem mais ofertas garimpadas aqui:\n{bm.LINK_CANAL_ACHADINHOS}")
    assert botoes[1:] == ["o botão do post"] * (len(topicos) - 1)
    # A oferta toca no celular uma vez só, no tópico dela: a cópia chega sem barulho.
    assert tocaram == [True] + [False] * (len(topicos) - 1)


def _venda(item, qtd, dias=2, tipo="Shopee Video", status="PENDING"):
    from datetime import datetime, timedelta

    from fuso import fuso_horario
    return {"data": (datetime.now(fuso_horario) - timedelta(days=dias)).strftime("%Y-%m-%d"), "status": status,
            "itens": [{"id": str(item), "nome": "Produto", "qtd": qtd, "comissao": 1.0, "tipo": tipo}]}


def test_uma_vez_por_dia_o_achadinho_e_o_que_ja_vendeu_pelos_videos(bm, monkeypatch):
    # Aula 309 do curso 25: olhar o que vendeu e postar esse produto no grupo.
    bm.salvar_banco_pedidos({"a": _venda(1, 9), "b": _venda(2, 7), "c": _venda(3, 5), "d": _venda(4, 3), "e": _venda(5, 2),
                             "de outro link": _venda(6, 50, tipo="Social Media"), "velho": _venda(7, 50, dias=45),
                             "cancelado": _venda(8, 50, status="CANCELLED")})
    na_api = {"2": dict(_oferta(2, 0), nota="ruim", ratingStar="4.1"), "3": None,
              "4": dict(_oferta(4, 0), priceMin="5", priceMax="90"), "5": _oferta(5, 0)}
    pedidos = []

    async def da_api(item):
        pedidos.append(item)
        return na_api[item]
    monkeypatch.setattr(bm.api_shopee, "oferta_do_item", da_api)
    monkeypatch.setattr(bm, "achadinho_ja_enviado", lambda item: item == "1")
    # O já postado, o sem a nota, o que saiu do ar e o do preço de um acessório ficam de fora.
    assert rodar(bm.achadinho_do_que_vendeu())["itemId"] == 5 and pedidos == ["2", "3", "4", "5"]
    # No mesmo dia, os outros ciclos seguem pela busca; no dia seguinte, ele volta a olhar.
    assert rodar(bm.achadinho_do_que_vendeu()) is None and len(pedidos) == 4
    from datetime import datetime, timedelta
    assert rodar(bm.achadinho_do_que_vendeu(datetime.now(bm.fuso_horario) + timedelta(days=1)))["itemId"] == 5
    # O que está fora de vez por parecer réplica não vira achadinho.
    import replicas
    replicas.tirar(["5"])
    assert rodar(bm.achadinho_do_que_vendeu(datetime.now(bm.fuso_horario) + timedelta(days=2))) is None


def test_uma_vez_por_dia_o_achadinho_e_de_uma_loja_das_ofertas_exclusivas(bm, monkeypatch):
    # Pedido do Rafael de 24/12/2026: as ofertas que pagam mais à conta dele. O que já tem vídeo dele vem antes, com o link dele.
    produtos = [{"id": "2"}, {"id": "3"}, {"id": "4"}]
    na_api, pedidos = {"2": _oferta(2, 0), "3": dict(_oferta(3, 0), ratingStar="4.1"), "4": _oferta(4, 0)}, []

    async def da_api(item):
        pedidos.append(item)
        return na_api[item]
    monkeypatch.setattr(bm.api_shopee, "oferta_do_item", da_api)
    monkeypatch.setattr(bm.ofertas_exclusivas, "ler", lambda: {"produtos": produtos})
    monkeypatch.setattr(bm.robo_shopee_video, "video_do_produto", lambda item: "https://sv/3" if item == "3" else "")
    monkeypatch.setattr(bm, "achadinho_ja_enviado", lambda item: item == "2")
    from datetime import datetime, timedelta
    hoje = datetime.now(bm.fuso_horario)
    assert rodar(bm.achadinho_da_exclusiva(hoje))["itemId"] == 4 and pedidos == ["3", "4"]
    assert rodar(bm.achadinho_da_exclusiva(hoje)) is None and len(pedidos) == 2      # um por dia
    produtos.clear()
    assert rodar(bm.achadinho_da_exclusiva(hoje + timedelta(days=1))) is None and len(pedidos) == 2
    assert consultar("SELECT GROUP_CONCAT(resultado) FROM registro_processos WHERE processo = ?", bm.PROCESSO_DA_EXCLUSIVA) == (
        "oferta achada,nenhum novo",)


def test_uma_vez_por_dia_o_achadinho_e_de_um_produto_da_proxima_data(bm, monkeypatch):
    # De 30 a 3 dias antes da data, como na escolha dos vídeos: em janeiro, a mochila e o estojo da Volta às Aulas.
    from datetime import datetime
    buscas = []

    async def buscar(palavra, limite):
        buscas.append(palavra)
        return [_oferta(5, 30)] if palavra == "estojo escolar" else []
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(bm.random, "sample", lambda lista, quantos: list(lista)[:quantos])

    def dia(texto):
        return rodar(bm.achadinho_da_epoca(datetime.strptime(texto, "%Y-%m-%d %H").replace(tzinfo=bm.fuso_horario)))
    assert dia("2026-12-31 10") is None and buscas == []                 # a Volta às Aulas ainda a 32 dias
    assert dia("2027-01-05 10")["itemId"] == 5 and buscas == ["mochila escolar", "estojo escolar"]
    assert dia("2027-01-05 15") is None and len(buscas) == 2             # os outros do dia seguem pela busca do nicho
    assert dia("2027-01-06 10")["itemId"] == 5
    assert dia("2027-02-05 10") is None and "fantasia carnaval" in buscas


def test_dois_achadinhos_por_dia_sao_do_clima_de_agora_ou_do_que_vem_ai(bm, monkeypatch):
    # Pedido do Rafael (30/12/2026): o ventilador no verão, e o cobertor já no outono.
    from datetime import datetime
    buscas = []

    async def buscar(palavra, limite):
        buscas.append(palavra)
        return [_oferta(5, 30)]
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(bm.random, "sample", lambda lista, quantos: list(lista)[-quantos:])

    def dia(texto):
        return rodar(bm.achadinho_do_clima(datetime.strptime(texto, "%Y-%m-%d %H").replace(tzinfo=bm.fuso_horario)))
    assert dia("2027-01-05 09")["itemId"] == 5 and set(buscas) <= set(bm.epocas.na_shopee("Verão"))
    assert dia("2027-01-05 14") is None and dia("2027-01-05 15")["itemId"] == 5 and dia("2027-01-05 21") is None and len(buscas) == 2
    assert dia("2027-04-20 09")["itemId"] == 5 and buscas[-1] in bm.epocas.na_shopee("Outono")
    assert consultar("SELECT GROUP_CONCAT(resultado || ' ' || detalhe) FROM registro_processos WHERE processo = ?",
                     bm.PROCESSO_DO_CLIMA) == ("oferta achada Verão,oferta achada Verão,oferta achada Outono",)


@pytest.mark.parametrize("resposta, topicos", [("2", [4, 247]), ("", [247])])
@pytest.mark.parametrize("da_epoca", [False, True])
def test_o_que_ja_vendeu_e_o_da_epoca_vao_ao_topico_da_ia_ou_so_as_ofertas_do_dia(bm, monkeypatch, resposta, topicos, da_epoca):
    envios, pedidos = [], []

    async def do_que_vendeu():
        return {"itemId": 7, "productName": "Kit Farol Milha", "price": "30", "priceDiscountRate": 0, "ratingStar": "4.9",
                "sales": 887, "imageUrl": "https://cf.shopee.com.br/x", "productLink": "https://shopee.com.br/x"}

    async def nenhum():
        return None

    async def ia(pedido):
        pedidos.append(pedido)
        return f"🚗 Ilumine a estrada\nKit Farol Milha\n{resposta}"

    async def converter(link, etiquetas, avisar_falha=True):
        return "https://s.shopee.com.br/1"

    async def enviar(chat_id, message_thread_id, caption, **_dados):
        envios.append((message_thread_id, caption))
        return type("Enviada", (), {"photo": [type("Foto", (), {"file_id": "f"})()], "reply_markup": None})()

    async def sem_esperar(_s):
        return None

    class Resposta:
        status = 200

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        async def read(self):
            return b"foto"

        def get(self, _url):
            return Resposta()
    grupo = bm.ESPELHO_ACHADINHOS_DESTINO
    monkeypatch.setattr(bm, "ler_achadinhos_config", lambda: {"nichos": [
        {"nome": "Celular", "destino": grupo, "thread_id": "9", "keywords": ["led"]},
        {"nome": "Casa", "destino": grupo, "thread_id": "4", "keywords": ["pote"]}]})
    monkeypatch.setattr(bm, "sortear_nichos_organico", lambda nichos, config: nichos[:1])
    monkeypatch.setattr(bm, "achadinho_do_que_vendeu", nenhum if da_epoca else do_que_vendeu)
    monkeypatch.setattr(bm, "achadinho_da_epoca", do_que_vendeu if da_epoca else nenhum)
    monkeypatch.setattr(bm, "registrar_achadinho_enviado", lambda item, nicho: None)
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm, "converter_link_shopee", converter)
    monkeypatch.setattr(bm.aiohttp, "ClientSession", Resposta)
    monkeypatch.setattr(type(bm.bot), "send_photo", lambda _bot, **dados: enviar(**dados))
    monkeypatch.setattr(bm.asyncio, "sleep", sem_esperar)
    rodar(bm.processar_garimpo_automatico(forcado=True))
    # O tópico da busca (9) não é palpite, porque não houve busca, e o post não diz que ele já vendeu.
    assert [topico for topico, _legenda in envios] == topicos and "A busca o achou" not in pedidos[0]
    assert "vendeu" not in envios[0][1] and "OFF" not in envios[0][1] and "por <b>R$" in envios[0][1]


def test_sem_a_conversao_o_achadinho_vai_sem_o_botao_do_amigo(bm, monkeypatch):
    async def converter(link, etiquetas, avisar_falha=True):
        assert avisar_falha is False         # o link que não vai ao post não conta como link sem conversão
        return link
    monkeypatch.setattr(bm, "converter_link_shopee", converter)
    assert rodar(bm.botao_do_achadinho("https://shopee.com.br/x", "Casa", "Pote", 30)) is None


def _foto(tamanho=(800, 800), cor=(30, 120, 200)):
    import io

    from PIL import Image
    saida = io.BytesIO()
    Image.new("RGB", tamanho, cor).save(saida, "JPEG")
    return saida.getvalue()


def _abrir(dados):
    import io

    from PIL import Image
    return Image.open(io.BytesIO(dados)).convert("RGB")


def _amarelos(imagem):
    import numpy
    cores = numpy.asarray(imagem)
    return int(((cores[..., 0] > 200) & (cores[..., 1] > 160) & (cores[..., 2] < 90)).sum())


def test_a_foto_do_achadinho_ganha_a_faixa_do_preco_sem_cobrir_nada():
    import arte_do_achadinho as arte
    pronta = _abrir(arte.montar(_foto(), "R$ 29,90", "R$ 59,80", 50))
    assert pronta.size == (arte.LADO, arte.LADO + arte.FAIXA)
    # A foto inteira em cima; o preço (à esquerda) e o desconto (à direita), em amarelo, só na faixa de baixo.
    embaixo = arte.LADO + arte.FAIXA
    assert _amarelos(pronta.crop((0, 0, arte.LADO, arte.LADO))) == 0
    assert _amarelos(pronta.crop((0, arte.LADO, 540, embaixo))) > 3000
    assert _amarelos(pronta.crop((760, arte.LADO, arte.LADO, embaixo))) > 10000


def test_o_preco_de_muitos_numeros_nao_encosta_no_desconto():
    import arte_do_achadinho as arte
    pronta = _abrir(arte.montar(_foto(), "R$ 12.499,00", "R$ 18.899,00", 34))
    esquerda = round(arte.LADO - arte.MARGEM - arte._fonte("forte", 84).getlength("-34%") - 68)
    assert _amarelos(pronta.crop((esquerda - 20, arte.LADO, esquerda - 2, arte.LADO + arte.FAIXA))) == 0


@pytest.mark.parametrize("tamanho, cor", [((600, 900), (250, 250, 250)), ((900, 500), (20, 20, 20))])
def test_a_foto_que_nao_e_quadrada_entra_inteira_no_fundo_dela(tamanho, cor):
    import arte_do_achadinho as arte
    pronta = _abrir(arte.montar(_foto(tamanho, cor), "R$ 9,90"))
    assert all(abs(a - b) <= 6 for canto in ((3, 3), (arte.LADO - 4, arte.LADO - 4)) for a, b in zip(pronta.getpixel(canto), cor))


def test_a_foto_que_nao_abre_vai_como_veio(bm, tmp_path, monkeypatch):
    anotados = []
    monkeypatch.setattr(bm.registro_processos, "registrar", lambda *partes, **_n: anotados.append(partes[1:3]))
    caminho = tmp_path / "foto.jpg"
    caminho.write_bytes(b"nada")
    rodar(bm.por_o_preco_na_foto(str(caminho), 30, 40))
    assert caminho.read_bytes() == b"nada" and anotados == [(bm.PROCESSO_DA_ARTE, "como veio")]
    caminho.write_bytes(_foto())
    rodar(bm.por_o_preco_na_foto(str(caminho), "Consultar na Loja", 40))       # sem o preço, a foto do anúncio
    assert _abrir(caminho.read_bytes()).size == (800, 800)
    rodar(bm.por_o_preco_na_foto(str(caminho), 30, 40))
    assert _abrir(caminho.read_bytes()).size[1] > 1080 and anotados[-1] == (bm.PROCESSO_DA_ARTE, "com o preço")


@pytest.mark.parametrize("taxa, varios, esperado", [
    (40, False, ("R$ 30,00", "R$ 50,00", 40, False)), (40, True, ("R$ 30,00", "", 40, True)), (3, False, ("R$ 30,00", "", 3, False))])
def test_a_faixa_diz_o_mesmo_preco_do_texto(bm, tmp_path, monkeypatch, taxa, varios, esperado):
    vistos = []
    monkeypatch.setattr(bm.arte_do_achadinho, "montar", lambda foto, *partes: vistos.append(partes) or b"arte")
    caminho = tmp_path / "foto.jpg"
    caminho.write_bytes(b"foto")
    rodar(bm.por_o_preco_na_foto(str(caminho), 30, taxa, varios))
    assert vistos == [esperado] and caminho.read_bytes() == b"arte"


def _post_do_robo(robo, item, link, vistas=(), postado_em="2026-11-20 10:00:00", **campos):
    ident = robo.criar(f"v{link}")
    robo.atualizar(ident, estado="postado", postado_em=postado_em, link_post=link, itens_do_video=[item],
                   vistas=[["2026-11-23 10:00:00", numero] for numero in vistas], **campos)
    return ident


def test_o_achadinho_acha_o_video_mais_visto_do_mesmo_produto(bm):
    # 23/12/2026 (aula 313 do curso 25): o vídeo do produto junto da oferta é a prova que tira a desconfiança do preço.
    robo = bm.robo_shopee_video
    assert robo.video_do_produto("11") == ""
    _post_do_robo(robo, "11", "https://br.shp.ee/pouco", [5, 40])
    _post_do_robo(robo, "11", "https://br.shp.ee/muito", [10, 300])
    _post_do_robo(robo, "22", "https://br.shp.ee/outro", [900])
    _post_do_robo(robo, "11", "")                                        # sem o link do post
    robo.atualizar(robo.criar("rascunho"), itens_do_video=["11"], link_post="https://br.shp.ee/rascunho")
    # O produto a mais não é o do vídeo.
    _post_do_robo(robo, "33", "https://br.shp.ee/a-mais", [999], itens=[{"item": "11", "a_mais": True}])
    assert robo.video_do_produto("11") == robo.video_do_produto(11) == "https://br.shp.ee/muito"
    # O que levou punição e o que saiu do ar dão lugar ao outro.
    punido = _post_do_robo(robo, "11", "https://br.shp.ee/punido", [5000])
    robo.apelacoes.guardar("Produto Irrelevante", "20/11/2026", "", rascunho=punido)
    _post_do_robo(robo, "11", "https://br.shp.ee/removido", [7000])
    robo.interacoes.guardar(robo.interacoes.marca_do_post("https://br.shp.ee/removido"),
                            robo.interacoes.TIPO_DO_REMOVIDO, "removido")
    assert robo.video_do_produto("11") == "https://br.shp.ee/muito"


def test_o_video_so_vai_no_achadinho_com_o_link_de_afiliado(bm, monkeypatch):
    pedidos, resposta = [], {"link": "https://s.shopee.com.br/video"}

    async def converter(link, etiquetas, avisar_falha=True):
        pedidos.append((link, etiquetas, avisar_falha))
        return resposta["link"] or link
    monkeypatch.setattr(bm, "converter_link_shopee", converter)
    assert rodar(bm.video_do_achadinho("11", "casa")) == "" and not pedidos
    _post_do_robo(bm.robo_shopee_video, "11", "https://br.shp.ee/post")
    assert rodar(bm.video_do_achadinho("11", "casa")) == "https://s.shopee.com.br/video"
    assert pedidos == [("https://br.shp.ee/post", ["achadinhos", "video", "casa"], False)]
    resposta["link"] = ""                                                # a conversão que não sai devolve o de antes
    assert rodar(bm.video_do_achadinho("11", "casa")) == ""

    com = bm.montar_legenda_achadinho("Tapete", 20, 20, "⭐ 4,8 · 350 vendidos", "https://s.shopee.com.br/a", "🧺 Oi",
                                      video="https://s.shopee.com.br/video")
    assert ('⭐ 4,8 · 350 vendidos\n🎬 <a href="https://s.shopee.com.br/video">Veja o produto em vídeo</a>\n\n🔗' in com)
    sem = bm.montar_legenda_achadinho("Tapete", 20, 20, "⭐ 4,8 · 350 vendidos", "https://s.shopee.com.br/a", "🧺 Oi")
    assert "🎬" not in sem


def test_a_copia_da_oferta_chega_sem_barulho(bm, monkeypatch):
    # A mesma oferta sai no tópico dela, nas Ofertas do Dia e nas Bombas do Dia: só a primeira toca no celular.
    from types import SimpleNamespace
    copias = []

    async def enviar(**dados):
        copias.append((dados["message_thread_id"], dados.get("disable_notification")))

    async def sem_esperar(_s):
        return None
    monkeypatch.setattr(type(bm.bot), "send_photo", lambda _bot, **dados: enviar(**dados))
    monkeypatch.setattr(bm.asyncio, "sleep", sem_esperar)
    original = SimpleNamespace(photo=[SimpleNamespace(file_id="f")], reply_markup=None)
    rodar(bm.espelhar_no_feed_central(original, "oferta", bm.ESPELHO_ACHADINHOS_DESTINO, 4))
    rodar(bm.espelhar_achado_do_dia(original, "oferta", 71, bm.ACHADOS_DESTINO, 4))
    assert copias == [(int(bm.ESPELHO_ACHADINHOS_TOPICO), True), (int(bm.ACHADOS_TOPICO), True)]
