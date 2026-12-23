"""investigar_robo: por que o robô não acha o produto, só com tipos de página e contagens (o log é público)."""

import pytest

import investigar_robo as ir
from conftest import inserir, rodar

LINK = "https://s.shopee.com.br/abc"
PRODUTO = "https://shopee.com.br/Copo-Termico-i.123.456"


def _rede(monkeypatch, destino, oferta=True):
    async def seguir_link(link, saltos=10):
        return [link, destino]

    async def link_para_converter(link):
        return destino

    async def consultar(loja, item):
        return {"nome": "Copo Térmico", "preco": 10.0, "comissao": 5.0} if oferta else None

    monkeypatch.setattr(ir.api_shopee, "seguir_link", seguir_link)
    monkeypatch.setattr(ir.api_shopee, "link_para_converter", link_para_converter)
    monkeypatch.setattr(ir.assistente, "_consultar_produto", consultar)


def test_classifica_produto_com_e_sem_oferta(monkeypatch):
    _rede(monkeypatch, PRODUTO)
    assert rodar(ir.classificar(LINK)) == ("produto com oferta na API de afiliado", ["link curto", "produto"])
    _rede(monkeypatch, PRODUTO, oferta=False)
    assert rodar(ir.classificar(LINK))[0] == "produto SEM oferta na API de afiliado"


def test_classifica_link_de_video_e_pagina_sem_produto(monkeypatch):
    _rede(monkeypatch, "https://sv.shopee.com.br/share-video/AAAA")
    assert rodar(ir.classificar(LINK))[0] == "link de vídeo (Ver Produtos)"
    _rede(monkeypatch, "https://shopee.com.br/search?keyword=copo")
    assert rodar(ir.classificar(LINK))[0] == "não chega a um produto (parou em: busca)"


def test_relatorio_nunca_mostra_link_nome_ou_motivo(monkeypatch, capsys):
    _rede(monkeypatch, PRODUTO, oferta=False)
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    ir.db.salvar_config("fila_clonagem", {"fila": [
        {"id": 1, "caminho_video": "archive/a.mp4", "link_original": LINK, "data_captura": "2026-10-23 05:00"}]})
    ir.db.salvar_config("shopee_video", {"fonte": "viral"})
    inserir("CREATE TABLE shopee_video_rascunhos (id INTEGER PRIMARY KEY, id_video TEXT, estado TEXT, motivo TEXT)")
    inserir("INSERT INTO shopee_video_rascunhos (id_video, estado, motivo) VALUES (?, ?, ?)",
            "viral:1", "pulado", "o link não diz o produto do vídeo")
    inserir("INSERT INTO shopee_video_rascunhos (id_video, estado, motivo) VALUES (?, ?, ?)",
            "viral:9", "pulado", "a IA viu o Copo Térmico")
    inserir("INSERT INTO shopee_video_rascunhos (id_video, estado, motivo) VALUES (?, ?, ?)",
            "viral:8", "pulado", "o link de vídeo não mostrou o Ver Produtos")
    assert ir.main(["5"]) == 0
    saida = capsys.readouterr().out
    # O passo em que parou, pelo rótulo fixo do histórico do robô; o motivo só quando é
    # um texto fixo do código, nunca o que leva o nome do produto.
    assert "1. motivo: parou em Ver Produtos (o link de vídeo não mostrou o Ver Produtos) |" in saida
    assert "Copo" not in saida
    assert "3. motivo: parou em achar o produto do link (o link não diz o produto do vídeo) | caminho: link curto → produto | produto SEM oferta" in saida
    assert "2. motivo: parou em conferência da IA | o vídeo já saiu da fonte" in saida
    assert "1 × pulado (parou em achar o produto do link (o link não diz o produto do vídeo)): produto SEM oferta na API de afiliado" in saida
    assert "shopee.com.br" not in saida and "Copo" not in saida
    assert ir.main(["x"]) == 2


def test_tentativas_que_nao_deram_certo_com_a_hora_o_passo_e_so_a_forma_do_motivo(capsys):
    # Pedido do Rafael (25/10): corrigir o que impediu de postar. A lista diz a hora (antes ou
    # depois de uma correção) e a forma do motivo, nunca o nome do produto (o log é público).
    import robo_shopee_video as robo
    from datetime import timedelta
    agora = robo.agora_br()
    robo.registrar_tentativa("rascunho", "pulado", "o produto do vídeo não está na lista, nem pela foto do 1º "
                             "(a foto do 1º da lista não é o produto do vídeo (1ª vez)): nada adicionado (aviso no privado)",
                             "Copo Térmico",
                             agora=agora - timedelta(hours=2))
    robo.registrar_tentativa("rascunho", "parou", "não achei Editar na tela", agora=agora - timedelta(hours=1))
    robo.registrar_tentativa("rascunho", "salvo", produto="Copo Térmico", agora=agora - timedelta(minutes=30))
    robo.registrar_tentativa("rascunho", "parou", "Copo Térmico sumiu", agora=agora - timedelta(minutes=10))
    robo.registrar_tentativa("rascunho", "pulado", "o link não diz o produto do vídeo", agora=agora - timedelta(hours=30))
    linhas = ir.tentativas_que_nao_deram_certo()
    assert [linha[1:4] for linha in linhas] == [("rascunho", "pulado", "anexar o produto"),
                                               ("rascunho", "parou", "navegar no app"),
                                               ("rascunho", "parou", "outro")]
    assert linhas[0][4] == "o produto do vídeo não está na lista, nem pela foto do 1º (…): nada adicionado (aviso no privado)"
    assert linhas[1][4] == "não achei … na tela" and linhas[2][4] == ""
    assert linhas[0][0] == (agora - timedelta(hours=2)).strftime("%m-%d %H:%M")
    assert "Copo" not in str(linhas)


def test_comissao_mostra_so_numeros(monkeypatch):
    # P33 e P58: a investigação diz se a busca acha o mesmo produto pagando mais por venda e,
    # pela faixa do mais barato (P284 1), quantos parecidos custam menos, sem nome, link nem valor
    # em reais (o log é público).
    precos = {"preco": 10.0}

    async def produtos_do_link(link):
        return [{"nome": "Copo Térmico Inox 500ml Tampa", "preco": precos["preco"], "comissao": 5.0}], link

    async def buscar(termo, limite=10, sort_type=2):
        assert sort_type == 5
        # Com a nota e os vendidos que entram na troca (P309 1).
        return [{"productName": "Copo Térmico Inox 500ml Tampa Rosa", "commissionRate": "0.085", "priceMin": "10.0",
                 "productLink": "https://shopee.com.br/product/1/2", "sales": 300, "ratingStar": "4.7"},
                {"productName": "Garrafa de Vidro", "commissionRate": "0.2", "priceMin": "10.0",
                 "productLink": "https://shopee.com.br/product/1/3", "sales": 300, "ratingStar": "4.7"},
                {"productName": "Copo Térmico Inox 500ml", "priceMin": "8.0",
                 "productLink": "https://shopee.com.br/product/1/4", "sales": 300, "ratingStar": "4.7"}]

    monkeypatch.setattr(ir.assistente, "produtos_do_link", produtos_do_link)
    monkeypatch.setattr(ir.api_shopee, "buscar_ofertas_shopee", buscar)
    texto, achou = rodar(ir.comissao(LINK))
    # Pela comissão do vídeo, como o robô (P297 1): os 8,5% da API são 7% no vídeo, 40% a mais que os 5% do do link.
    assert achou and texto == ("comissão: 3 na busca (1 sem a taxa), 1 parecido(s) mais barato(s), 1 parecido(s) "
                               "pagando mais por venda (o melhor: +40% por venda)")
    assert "Copo" not in texto and "shopee.com" not in texto and "R$" not in texto
    # Sem o preço do produto do link, não há com o que comparar.
    precos["preco"] = 0.0
    assert rodar(ir.comissao(LINK)) == ("comissão: a API não diz o preço do produto", False)


def test_anexar_e_erros_da_api_por_hora_so_com_numeros():
    # 09/11, das 13:08 às 13:37: 4 produtos seguidos não ficaram depois do Feito, na mesma hora em que
    # a busca da API deu o erro de sistema da Shopee. Por hora dos 3 dias do registro: os anexados,
    # os que não ficaram e os erros da API (os salvos pela nova tentativa e os negados com o código
    # dele; outro código não conta), só nas horas com algum.
    import robo_shopee_video as robo
    from datetime import timedelta
    api, registrar = ir.api_shopee, robo.registro_processos.registrar
    agora = robo.agora_br().replace(minute=30)
    hora = agora - timedelta(hours=2)
    for minutos, resultado in ((8, "anexado"), (9, "não ficou depois do Feito"), (10, "anexado"),
                               (11, "não ficou depois do Feito"), (12, "anexado na 2ª vez")):
        registrar("shopee_video", "anexar o produto", resultado, "no topo, pelo nome", ok=None,
                  agora=hora.replace(minute=minutos))
    registrar("shopee_video", "anexar o produto", "anexado", "no topo, pelo nome", ok=True, agora=agora)
    registrar(api.ROBO_DO_REGISTRO, api.PROCESSO_DO_ERRO_DE_SISTEMA, "deu certo na 2ª tentativa", "robo_shopee_video",
              ok=True, agora=hora.replace(minute=4))
    registrar(api.ROBO_DO_REGISTRO, api.PROCESSO_DA_BUSCA_NEGADA, api.RESULTADO_DO_ERRO_DE_SISTEMA, "robo_shopee_video",
              ok=False, agora=hora.replace(minute=30))
    registrar(api.ROBO_DO_REGISTRO, api.PROCESSO_DA_BUSCA_NEGADA, api.rotulo_do_codigo("10030"), "bot_mestre",
              ok=False, agora=hora.replace(minute=40))                       # outro código
    registrar("shopee_video", "anexar o produto", "não ficou depois do Feito", "", ok=False,
              agora=agora - timedelta(days=4))                                # fora dos 3 dias
    rotulo = lambda momento: momento.strftime("%d/%m %Hh")
    assert ir.anexar_e_erros_da_api() == [(rotulo(hora), 2, 2, 2), (rotulo(agora), 1, 0, 0)]


@pytest.mark.parametrize("medidas, forma", [
    (None, "sem dar para ler"),
    ((720, 1280, 0, 0, 720, 1280), "enche a tela"),
    ((720, 1280, 6, 0, 714, 1280), "enche a tela"),                              # a borda fina sai na edição
    ((720, 1280, 0, 280, 720, 1000), "faixas pretas que já vêm no vídeo"),
    ((720, 720, 0, 0, 720, 720), "faixas pretas da edição: quadrado ou deitado"),
    ((1280, 720, 0, 0, 1280, 720), "faixas pretas da edição: quadrado ou deitado"),
    ((720, 960, 0, 0, 720, 960), "faixas pretas da edição: em pé, fora do 9:16")])
def test_como_o_video_aparece_na_tela_do_celular(monkeypatch, medidas, forma):
    monkeypatch.setattr(ir.videos, "imagem_sem_as_bordas", lambda caminho, timeout=0: medidas)
    assert ir.forma_da_tela("v.mp4") == forma


def test_conta_a_tela_dos_proximos_que_ainda_estao_no_disco(monkeypatch, tmp_path):
    for nome in ("a.mp4", "b.mp4", "c.mp4"):
        (tmp_path / nome).write_bytes(b"x")
    candidatos = [(i, str(tmp_path / nome) if nome else None, link, None) for i, (nome, link) in enumerate(
        [("a.mp4", "l"), ("b.mp4", "l"), (None, "l"), ("c.mp4", None), ("sumiu.mp4", "l")])]
    monkeypatch.setattr(ir.assistente, "candidatos_nao_usados", lambda fonte: candidatos)
    monkeypatch.setattr(ir, "forma_da_tela", lambda caminho: "enche a tela" if caminho.endswith("a.mp4") else "quadrado")
    assert ir.telas_dos_proximos() == {"enche a tela": 1, "quadrado": 1}
    assert sum(ir.telas_dos_proximos(1).values()) == 1


def test_conta_o_lado_menor_dos_videos_dos_grupos_e_do_pack(monkeypatch, tmp_path):
    # A edição sai em 720 (P369 1): só o vídeo que vem maior ganharia nitidez em 1080.
    medidas = {"a.mp4": (720, 1280), "b.mp4": (1080, 1920), "c.mp4": (1280, 720), "d.mp4": (None, None)}
    for nome in medidas:
        (tmp_path / nome).write_bytes(b"x")
    candidatos = [("viral:clone_1", "a.mp4"), ("viral:pack_2_3", "b.mp4"), ("viral:clone_4", "c.mp4"), ("viral:pack_5_6", "d.mp4")]
    monkeypatch.setattr(ir.assistente, "candidatos_nao_usados",
                        lambda fonte: [(ident, str(tmp_path / nome), "l", None) for ident, nome in candidatos])

    async def dimensoes(caminho, timeout=None):
        return medidas[caminho.rsplit("/", 1)[1]]
    monkeypatch.setattr(ir.videos, "dimensoes", dimensoes)
    assert rodar(ir.tamanhos_dos_proximos()) == {("dos grupos", 720): 2, ("do pack", 1080): 1, ("do pack", 0): 1}
