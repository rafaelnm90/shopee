"""O comercial do Google Flow a partir de um storyboard (storyboard_do_flow.py); a amostra inteira está no test_flow_shopee_video.py."""
import io
import json

import pytest
from PIL import Image

import comercial_da_foto
import flow_shopee_video as flow
import ofertas_exclusivas
import storyboard_do_flow as st

PESSOA = {"sexo": "mulher", "descricao": "mulher de uns 30 anos, de pele parda", "ingles": "a 30-year-old Brazilian woman with light brown skin"}
CENAS = {"luz": "a sunny stone terrace by the sea, warm afternoon light", "cena": "Uma mulher usa o vestido num terraço",
         "quadros": [f"shot number {n} of the dress, seen from close" for n in range(1, 7)],
         "planos": [f"slow push-in number {n}" for n in range(1, 7)], "fala": "Vestido leve, com as costas trançadas. Garante o seu!"}


def _jpeg():
    saida = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 30, 30)).save(saida, "JPEG")
    return saida.getvalue()


@pytest.fixture
def ia(monkeypatch):
    """As respostas da IA, na ordem, e o que foi pedido a ela."""
    respostas, pedidos = [], []

    async def gerar(prompt, imagens=None):
        pedidos.append((prompt, len(imagens or [])))
        return respostas.pop(0) if respostas else None
    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    return respostas, pedidos


def test_as_cenas_sao_as_do_ensaio_com_quem_usa_o_produto(ia):
    # Pedido do Rafael (25/12/2026, 3h36): o storyboard do Reel misturado ao nosso roteiro; e, às 4h56, o vestido é de mulher.
    respostas, pedidos = ia
    respostas += [json.dumps(CENAS)] * 2
    assert st.escrever_as_cenas("Vestido Longo", b"foto", PESSOA, no_corpo=True) == CENAS
    pedido, imagens = pedidos[0]
    assert imagens == 1 and '"Vestido Longo"' in pedido and PESSOA["descricao"] in pedido
    assert "com ele no corpo" in pedido and "sozinho, na cena mais bonita" not in pedido
    # O que não se veste: o produto sozinho, os detalhes e as mãos.
    st.escrever_as_cenas("Luminária", b"foto")
    assert "Ninguém aparece, só as mãos" in pedidos[1][0] and "as mãos de alguém usando o produto" in pedidos[1][0]


@pytest.mark.parametrize("dados", [None, "não sei", dict(CENAS, quadros=CENAS["quadros"][:5]), dict(CENAS, planos=[]),
                                   dict(CENAS, luz=""), dict(CENAS, fala=" ")])
def test_cenas_pela_metade_nao_valem(ia, dados):
    ia[0].append(dados if dados is None or isinstance(dados, str) else json.dumps(dados))
    assert st.escrever_as_cenas("Vestido", b"foto", PESSOA, True) is None


def test_a_fala_de_comercial_qualquer_e_pedida_de_novo(ia):
    respostas, pedidos = ia
    respostas += [json.dumps(dict(CENAS, fala="Sinta a leveza de cada momento. Descubra a nova coleção!")), json.dumps(CENAS)]
    assert st.escrever_as_cenas("Vestido", b"foto", PESSOA, True)["fala"] == CENAS["fala"]
    assert len(pedidos) == 2 and flow.DE_NOVO_SEM_FRASE_VAZIA in pedidos[1][0]


def test_o_pedido_da_imagem_prende_o_produto_e_a_pessoa_em_todos_os_quadros():
    pedido = st.pedido_da_imagem(CENAS, PESSOA, no_corpo=True)
    assert "exactly 6 photorealistic panels" in pedido and all(f"{n}) {quadro}" in pedido for n, quadro in enumerate(CENAS["quadros"], 1))
    assert f"The same person in every panel that shows someone: {PESSOA['ingles']}" in pedido
    assert "never on a hanger" in pedido and "No text" in pedido
    sozinho = st.pedido_da_imagem(CENAS)
    assert "same person" not in sozinho and "hanger" not in sozinho


def test_o_pedido_do_video_cabe_no_flow_e_a_fala_vai_inteira():
    pedido = st.pedido_do_video(CENAS, PESSOA, no_corpo=True)
    assert f'"{CENAS["fala"]}"' in pedido and "never speaking" in pedido and "Never show the grid" in pedido
    longas = dict(CENAS, planos=["slow push-in over the woven back of the dress with the sea behind it " * 3] * 6)
    apertado = st.pedido_do_video(longas, PESSOA, no_corpo=True)
    assert len(apertado) <= flow.LETRAS_DO_PROMPT and f'"{CENAS["fala"]}"' in apertado and "6) slow" in apertado
    assert apertado.endswith(flow.DICCAO_CLARA)


@pytest.mark.parametrize("resposta, esperado", [
    ({"quadros": 6, "mesmo_produto": True, "mesma_pessoa": True, "diferencas": "", "defeitos": ""}, (True, True, 6)),
    ({"quadros": 4, "mesmo_produto": True, "mesma_pessoa": False, "diferencas": "", "defeitos": ""}, (True, False, 4)),
    ({"quadros": "seis", "mesmo_produto": False, "diferencas": "a alça mudou", "defeitos": ""}, (False, None, None)), (None, (None, None, None))])
def test_a_ia_confere_quadro_a_quadro_ao_lado_da_foto(ia, tmp_path, resposta, esperado):
    respostas, pedidos = ia
    respostas.append(json.dumps(resposta) if resposta else None)
    for nome in ("storyboard.jpg", "foto.jpg"):
        (tmp_path / nome).write_bytes(_jpeg())
    visto = st.conferir(str(tmp_path / "storyboard.jpg"), str(tmp_path / "foto.jpg"), PESSOA, no_corpo=True)
    assert (visto["mesmo"], visto["pessoa"], visto["quadros"]) == esperado
    assert pedidos[0][1] == 2 and PESSOA["descricao"] in pedidos[0][0] and "nunca com ele na mão ou no cabide" in pedidos[0][0]
    # A mulher igual à do anúncio pode ficar (o Rafael, 25/12/2026, 20h14, da amostra nº 17).
    assert "ou é a da foto do anúncio" in pedidos[0][0]


def test_o_produto_vem_antes_das_ofertas_exclusivas_e_o_que_a_ia_muda_fica_de_fora(monkeypatch):
    import robo_shopee_video as robo
    olhados = []

    def produto(item, imagem="https://foto/x"):
        return {"id": item, "item": item, "nome": f"Produto {item}", "link": f"https://s.shopee.com.br/{item}", "imagem": imagem, "valor": 9.0}

    async def das_lojas(_agora, _por_loja, _ao_todo):
        return [produto("1"), produto("2", imagem=""), produto("3"), produto("4")]

    def pedido(link, nome, foto, propaganda=False):
        olhados.append(link.rsplit("/", 1)[1])
        assert propaganda and foto == b"foto"
        return ({"link": link, "nome": nome}, True) if olhados[-1] in serve else (None, flow.MUDA_NA_IA)
    serve = {"4", "9"}
    monkeypatch.setattr(ofertas_exclusivas, "anuncios_bons", das_lojas)
    monkeypatch.setattr(robo, "produtos_que_nao_voltam", lambda _agora: {"1"})
    monkeypatch.setattr(comercial_da_foto, "_em_alta", lambda _agora, fora: [produto("9")])
    monkeypatch.setattr(comercial_da_foto, "_foto", lambda _endereco: b"foto")
    monkeypatch.setattr(flow, "pedido_para_o_anuncio", pedido)
    escolhido = st.escolher()
    assert (escolhido["item"], escolhido["posicao"], escolhido["origem"]) == ("4", 2, "os das suas Ofertas Exclusivas")
    assert olhados == ["3", "4"]
    assert st.escolher(fora=["4"])["item"] == "9" and st.escolher(fora=["4"])["origem"] == "os em alta da Shopee"
    serve.clear()
    assert st.escolher() is None
    # Cada um olhado custa um pedido à IA: a escolha para no limite.
    monkeypatch.setattr(st, "PRODUTOS_OLHADOS", 1)
    olhados.clear()
    assert st.escolher() is None and olhados == ["3"]


def test_o_campeao_pedido_pela_posicao_e_os_irmaos_depois_deles(monkeypatch):
    import irmaos_dos_campeoes
    import videos_dos_campeoes
    pedidos = []

    async def campeoes(_agora, fora):
        assert fora == set()
        for item in ("1", "2"):
            yield {"item": item, "nome": f"Campeão {item}", "link": f"https://s.shopee.com.br/{item}", "imagem": "https://foto",
                   "valor": 4.0}

    def pedido(link, nome, foto, propaganda=False, variacao=None):
        pedidos.append(variacao)
        return ({"link": link, "nome": nome}, True)
    monkeypatch.setattr(videos_dos_campeoes, "para_o_comercial", campeoes)
    monkeypatch.setattr(irmaos_dos_campeoes, "guardados", lambda: [
        {"id": "7", "nome": "Irmão 7", "link": "https://s.shopee.com.br/7", "imagem": "https://foto", "valor": 3.0}])
    monkeypatch.setattr(comercial_da_foto, "_foto", lambda _endereco: b"foto")
    monkeypatch.setattr(flow, "pedido_para_o_anuncio", pedido)
    variacao = {"roteiro": "sem_corte"}
    achados = [st.escolher(campeao=posicao, variacao=variacao) for posicao in (1, 2, 3)]
    assert [(achado["item"], achado["posicao"], achado["origem"]) for achado in achados] == [
        ("1", 1, "os campeões dos vídeos"), ("2", 2, "os campeões dos vídeos"), ("7", 3, "os irmãos dos campeões")]
    assert pedidos == [variacao] * 3 and st.escolher(campeao=4) is None
