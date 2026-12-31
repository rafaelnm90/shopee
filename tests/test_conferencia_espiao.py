"""conferencia_espiao.py: o nome que a IA do Espião deu confere com o produto do link?"""
import conferencia_espiao as ce
import registro_processos as rp
from conftest import consultar, inserir, rodar


def test_palavra_de_verdade_em_comum_confere():
    assert ce.confere("Garrafa Térmica 🧴", ["Garrafa Termica Inox 1L com Tampa"])
    assert ce.confere("Fone Bluetooth 🎧", ["Kit Fone de Ouvido Bluetooth TWS"])
    assert not ce.confere("Vestido Floral 👗", ["Kit 3 Panelas Antiaderentes"])
    # Palavra vazia ("kit", "para") ou curta não conta como produto em comum.
    assert not ce.confere("Kit para Casa", ["Kit para Carro Aspirador"])


def test_anota_o_resultado_no_registro(monkeypatch):
    respostas = iter([
        ([{"nome": "Garrafa Termica Inox"}], "x"),
        ([{"nome": "Panela de Pressao"}], "x"),
        ([], "x"),
    ])

    async def produtos(link):
        return next(respostas)

    monkeypatch.setattr(ce.assistente_shopee_video, "produtos_do_link", produtos)
    for _ in range(3):
        rodar(ce.anotar("Garrafa Térmica 🧴", "https://s.shopee.com.br/abc"))

    async def quebrada(link):
        raise TimeoutError("api")
    monkeypatch.setattr(ce.assistente_shopee_video, "produtos_do_link", quebrada)
    rodar(ce.anotar("Garrafa", "https://s.shopee.com.br/abc"))

    linhas = {(r[2], r[3], r[4]) for r in rp.contagem("2000-01-01 00:00:00")}
    assert linhas == {("confere", "", 1), ("não confere", "", 0), ("sem produto na API", "", None),
                      ("API não respondeu", "TimeoutError", None)}
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE detalhe LIKE '%Garrafa%'")[0] == 0


def test_os_numeros_do_post_vem_da_api_e_a_conferencia_nao_pergunta_de_novo(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    pedidos = []

    async def produtos(link):
        pedidos.append(link)
        return [{"nome": "Garrafa Termica Inox", "preco": 50.0, "comissao": 10.0, "nota": 4.9, "vendas": 900, "loja": "Loja Boa"}], link
    monkeypatch.setattr(ce.assistente_shopee_video, "produtos_do_link", produtos)
    linhas, achados = rodar(ce.numeros_do_post("https://s.shopee.com.br/abc"))
    assert linhas == "💰 Paga uns R$ 5,00 por venda na Shopee Vídeo (10%)\n⭐ 4,9 · 900 vendidos"
    rodar(ce.anotar("Garrafa Térmica 🧴", "https://s.shopee.com.br/abc", achados))
    assert len(pedidos) == 1 and consultar("SELECT resultado FROM registro_processos WHERE processo = ?", "IA: nome do produto")[0] == "confere"


def test_a_comissao_que_so_a_conta_dele_recebe_nao_vai_ao_post(monkeypatch):
    # As ofertas exclusivas pagam a mais só à conta convidada: outro afiliado leria um valor que não é o dele.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")

    async def produtos(link):
        return [{"nome": "Garrafa", "preco": 50.0, "comissao": 20.0, "nota": 4.9, "vendas": 900, "loja": " loja boa "}], link
    monkeypatch.setattr(ce.assistente_shopee_video, "produtos_do_link", produtos)
    monkeypatch.setattr(ce.ofertas_exclusivas, "lojas", lambda: [{"nome": "Loja Boa", "comissao": 20}])
    assert rodar(ce.numeros_do_post("https://s.shopee.com.br/abc"))[0] == "⭐ 4,9 · 900 vendidos"


def test_sem_a_api_o_post_sai_sem_os_numeros(monkeypatch):
    import asyncio

    async def demora(link):
        await asyncio.sleep(5)

    async def de_video(link):
        return [], link
    monkeypatch.setattr(ce, "ESPERA_DOS_NUMEROS_S", 0.01)
    monkeypatch.setattr(ce.assistente_shopee_video, "produtos_do_link", demora)
    assert rodar(ce.numeros_do_post("https://s.shopee.com.br/abc")) == ("", None)
    monkeypatch.setattr(ce.assistente_shopee_video, "produtos_do_link", de_video)
    assert rodar(ce.numeros_do_post("https://s.shopee.com.br/video")) == ("", [])
