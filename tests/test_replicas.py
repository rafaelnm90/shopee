"""A réplica: o logo de uma marca famosa num anúncio que não diz a marca (replicas, DECISOES.md, Shopee Vídeo)."""
import json

import pytest

import api_shopee
import postador_shopee_video as ps
import registro_privado
import replicas
from conftest import consultar, inserir, rodar
from test_assistente_shopee_video import CONFERIR_DE_VERDADE

FOTO = b"\xff\xd8foto"


@pytest.fixture(autouse=True)
def lojas(monkeypatch):
    """O tipo da loja de cada item na API de mentira, e quem foi consultado."""
    tipos, vistos = {}, []

    async def quem_vende(item):
        vistos.append(item)
        return {"itemId": item, "shopType": tipos[item]} if item in tipos else None
    monkeypatch.setattr(api_shopee, "quem_vende", quem_vende)
    return tipos, vistos


@pytest.mark.parametrize("marca, nome, diz", [
    ("Marca Tal", "Chinelo Adulto Masculino Confortável Leve", False), ("Marca Tal", "Chinelo Marca Tal Masculino", True),
    ("Ray-Ban", "Óculos RayBan Aviador", True), ("AirPods", "Fone Air Pods Bluetooth", True), ("All Star", "Tênis Allstar cano alto", True),
    ("All Star", "Tênis star light", False), ("Tommy Hilfiger", "Camisa Tommy Masculina", True), ("Nike Air Force", "Tênis Nike branco", True),
    ("Homem-Aranha (Marvel)", "Mochila Infantil Homem Aranha", True), ("Puma", "Colchão de espuma", False),
    ("Marcas Tais", "Chinelo Marca Tai Top", True), ("Apple e Beats", "Fone Beats Studio", True), ("JBL", "Caixa de som jbl go", True),
    ("Stanley", "Copo térmico 1,2L", False), ("", "Copo", False)])
def test_o_nome_do_anuncio_diz_a_marca(marca, nome, diz):
    assert replicas.diz_a_marca(marca, nome) is diz


def test_a_marca_que_o_anuncio_nao_diz_so_passa_na_loja_oficial(lojas):
    tipos, vistos = lojas
    tipos.update({"1": [replicas.LOJA_OFICIAL], "2": [2], "3": []})
    parece = lambda marca, item, nome="Chinelo Leve": rodar(replicas.suspeita({"marca": marca}, nome, item, "vídeo da fonte"))
    # Sem marca no produto, com ela no nome ou sem o nome, ninguém é consultado.
    assert not parece("", "3") and not parece(None, "3") and not parece("Tal", "3", "Chinelo Tal") and not parece("Tal", "3", "")
    assert vistos == []
    assert not parece("Tal", "1") and parece("Tal", "2") and parece("Tal", "3")
    # O nome da loja escrito na foto do anúncio, que quase ninguém conhece (a conferência das 5h de 28/12/2026): não é réplica.
    antes = len(vistos)
    assert not rodar(replicas.suspeita({"marca": "Lojinha", "marca_famosa": False}, "Jogo de Tabuleiro", "3", "vídeo da fonte"))
    assert len(vistos) == antes
    assert rodar(replicas.suspeita({"marca": "Tal", "marca_famosa": True}, "Chinelo Leve", "3", "vídeo da fonte"))
    # A loja que a API não diz qual é não passa.
    assert parece("Tal", "4") and parece("Tal", "")
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE processo = ? AND resultado = ?", replicas.PROCESSO,
                     replicas.PARECE_REPLICA) == (5,)


@pytest.fixture
def ia(monkeypatch):
    """A conferência do produto com a IA de mentira: a resposta, o nome do anúncio e a foto dele."""
    dito = {"resposta": {"confere": True, "motivo": "o mesmo", "marca": "Marca Tal"}, "nome": "Chinelo Adulto Leve", "foto": FOTO, "pedidos": []}

    async def analisar(_arquivo, prompt, **_k):
        dito["pedidos"].append(prompt)
        return json.dumps(dito["resposta"])
    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: dito["nome"])
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: dito["foto"])
    monkeypatch.setattr(ps, "item_do_link", lambda link: link.rsplit("/", 1)[-1])
    return dito


def test_a_conferencia_do_video_para_no_que_parece_replica(ia, lojas):
    tipos, _vistos = lojas
    video, vistos = {"arquivo": "v.mp4", "link": "https://exemplo.com/77"}, []
    assert ps.ia_confere_produto(video, vistos, avisar=False) == (False, ps.MOTIVO_DE_REPLICA)
    assert vistos == ["no produto, a marca Marca Tal, que o anúncio não diz"] and len(ia["pedidos"]) == 1
    assert replicas.NO_PEDIDO in ia["pedidos"][0] and '"marca"' in ia["pedidos"][0]
    # A loja oficial, o nome que diz a marca e o produto sem marca nenhuma seguem.
    tipos["77"] = [replicas.LOJA_OFICIAL]
    assert ps.ia_confere_produto(video, [], avisar=False)[0]
    tipos.clear()
    ia["nome"] = "Chinelo Tal Adulto"
    assert ps.ia_confere_produto(video, [], avisar=False)[0]
    ia.update(nome="Chinelo Adulto Leve", resposta={"confere": True, "motivo": "o mesmo", "marca": ""})
    assert ps.ia_confere_produto(video, [], avisar=False)[0]
    # O outro produto continua com o motivo dele, e sem a foto do anúncio a marca não é pedida.
    ia["resposta"] = {"confere": False, "motivo": "outro", "marca": "Marca Tal"}
    assert ps.ia_confere_produto(video, [], avisar=False)[1].startswith(ps.MOTIVO_OUTRO_PRODUTO)
    ia.update(foto=None, resposta={"confere": True, "motivo": "o mesmo", "marca": "Marca Tal"})
    assert ps.ia_confere_produto(video, [], avisar=False)[0] and "marca famosa" not in ia["pedidos"][-1]


def test_no_modo_assistente_o_que_parece_replica_fica_de_lado(ia):
    from assistente_shopee_video import PROCESSO_DA_CONFERENCIA
    assert rodar(CONFERIR_DE_VERDADE({"id": "v1", "arquivo": "v.mp4", "link": "https://exemplo.com/77"})) is False
    assert consultar("SELECT resultado FROM registro_processos WHERE processo = ?", PROCESSO_DA_CONFERENCIA) == ("parece réplica",)


def test_o_produto_que_a_criadora_vinculou_tambem_e_olhado(ia):
    video = {"arquivo": "v.mp4", "link": "x"}
    assert ps.ia_confere_do_criador(video, "Chinelo Adulto Leve", FOTO) == (False, False, ps.MOTIVO_DE_REPLICA)
    assert ps.ia_confere_do_criador(video, "Chinelo Marca Tal", FOTO)[0]
    assert replicas.NO_PEDIDO in ia["pedidos"][0]


def test_o_claude_tira_e_devolve_um_produto_pelo_pedido_cifrado(monkeypatch, capsys, tmp_path):
    from cryptography.fernet import Fernet
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(registro_privado, "CHAVE_ARQUIVO", str(tmp_path / "chave"))
    cifrar = lambda pedido: Fernet(registro_privado.chave()).encrypt(json.dumps(pedido).encode()).decode()
    assert replicas.main(["tirar", cifrar({"itens": ["77", 78, "77", ""]})]) == 0 and replicas.fora().keys() == {"77", "78"}
    assert replicas.main(["devolver", cifrar({"itens": ["77", "9"]})]) == 0 and replicas.fora().keys() == {"78"}
    # O log é público: só contagens.
    assert capsys.readouterr().out.splitlines() == ["Produtos fora dos vídeos: 2; fora ao todo: 2", "Produtos de volta: 1; fora ao todo: 1"]
    assert replicas.main([]) == 2 == replicas.main(["apagar", "x"])


def test_a_sonda_guarda_quem_vende_num_caso_e_diz_so_contagens(monkeypatch, capsys, tmp_path, lojas):
    import casos_robo
    lojas[0]["77"] = []
    monkeypatch.setattr(casos_robo, "guardar", lambda *_a, **_k: str(tmp_path))

    async def na_busca(busca):
        return [{"itemId": 1, "shopType": [1]}, {"itemId": 2, "shopType": [2]}]
    monkeypatch.setattr(api_shopee, "quem_vende_na_busca", na_busca)
    assert replicas.sonda({"itens": ["77", "78"], "buscas": ["chinelo tal"]}) == 0
    assert capsys.readouterr().out == "Anúncios: 1 de 2; nas buscas: 2, de loja oficial: 1\n"
    achado = json.loads((tmp_path / "achado.json").read_text(encoding="utf-8"))
    assert achado["itens"] == [{"itemId": "77", "shopType": []}, None] and list(achado["buscas"]) == ["chinelo tal"]


def test_a_sonda_tambem_diz_a_marca_que_a_ia_ve_na_foto(monkeypatch, capsys, tmp_path):
    # Antes de mudar o NO_PEDIDO, o Claude confere a pergunta nova com as fotos de produtos que ele já conhece.
    import casos_robo
    import edicao_video
    import postador_shopee_video as ps
    anuncios = {"1": {"productName": "Mochila Escolar", "imageUrl": "a", "shopType": []},
                "2": {"productName": "Tênis da Marca", "imageUrl": "b", "shopType": [1]},
                "3": {"productName": "Garrafa Térmica", "imageUrl": "c", "shopType": []},
                "4": {"productName": "Sem Foto", "imageUrl": "", "shopType": []},
                "6": {"productName": "Jogo de Tabuleiro", "imageUrl": "d", "shopType": []}}

    async def quem_vende(item):
        return anuncios.get(item)
    monkeypatch.setattr(api_shopee, "quem_vende", quem_vende)
    monkeypatch.setattr(casos_robo, "guardar", lambda *_a, **_k: str(tmp_path))
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: endereco.encode() if endereco else None)
    respostas, perguntas = {b"a": '{"marca": "Famosa", "marca_famosa": true}', b"b": '{"marca": "Outra"}', b"c": '{"marca": ""}',
                            b"d": '{"marca": "Lojinha", "marca_famosa": false}'}, []
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", lambda pergunta, imagens: perguntas.append(pergunta) or respostas[imagens[0][0]])
    assert replicas.sonda({"itens": ["1", "2", "3", "4", "5", "6"], "olhar": True}) == 0
    assert "Fotos olhadas: 4; com marca: 3; sairiam: 1" in capsys.readouterr().out
    marcas = json.loads((tmp_path / "achado.json").read_text(encoding="utf-8"))["marcas"]
    assert [m and (m["marca"], m["sairia"]) for m in marcas] == [("Famosa", True), ("Outra", False), ("", False), None, None,
                                                                 ("Lojinha", False)]
    assert "Mochila Escolar" in perguntas[0] and "imitação" in perguntas[0] and "no vídeo ou" not in perguntas[0]


@pytest.mark.parametrize("item", ["", None, "abc"])
def test_quem_vende_sem_o_numero_nao_chama_a_api(monkeypatch, item):
    monkeypatch.undo()
    assert rodar(api_shopee.quem_vende(item)) is None
