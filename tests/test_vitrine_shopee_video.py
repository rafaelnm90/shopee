"""
A vitrine do afiliado (P406 1): o que entra e o que sai, a categoria pela IA, a leitura das telas mapeadas no Motorola
(17/12/2026) e a vez inteira num celular de mentira que responde aos toques como o app.
"""
import asyncio
from datetime import datetime
from xml.sax.saxutils import escape

import pytest

import robo_shopee_video as robo
import vitrine_shopee_video as vv
from conftest import consultar, inserir
from fuso import fuso_horario

PACOTE = robo.ps.PACOTE


def momento(texto):
    """"2026-12-18 09:00" em Brasília."""
    return datetime.strptime(texto, "%Y-%m-%d %H:%M").replace(tzinfo=fuso_horario)


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    monkeypatch.setattr(robo.time, "sleep", lambda s: None)
    monkeypatch.setattr(robo.ps.time, "sleep", lambda s: None)
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


@pytest.fixture
def casos(monkeypatch):
    """Os casos que o robô guardou (motivo), sem o celular de verdade."""
    guardados = []
    monkeypatch.setattr(robo.casos_robo, "guardar", lambda d, acao, resultado, motivo, **k: guardados.append(motivo))
    return guardados


# --- O que entra e o que sai ---

def test_postados_entram_uma_vez_na_ordem_do_post_sem_os_de_antes_nem_os_desistidos():
    vv.anotar_entrada({"item": "5", "origem": vv.DO_ROBO}, [])
    for _ in range(vv.TENTATIVAS):
        vv.anotar_falha("4")
    postados = [{"item": "2", "postado_em": "2026-12-18 10:00:00", "origem": vv.DO_ROBO},
                {"item": "1", "postado_em": "2026-12-17 09:00:00", "origem": vv.DO_ASSISTENTE},
                {"item": "2", "postado_em": "2026-12-18 12:00:00", "origem": vv.DO_ROBO},
                {"item": "3", "postado_em": "2026-12-16 23:00:00", "origem": vv.DO_ROBO},   # antes da P406
                {"item": "abc", "postado_em": "2026-12-18 10:00:00", "origem": vv.DO_ROBO},
                {"item": "4", "postado_em": "2026-12-18 11:00:00", "origem": vv.DO_ROBO},   # 3 vezes sem entrar
                {"item": "5", "postado_em": "2026-12-18 11:30:00", "origem": vv.DO_ROBO}]   # já na vitrine
    assert [p["item"] for p in vv.para_entrar(postados)] == ["1", "2"]
    # A falha que não chega às 3 vezes não tira o produto.
    vv.anotar_falha("1")
    assert [p["item"] for p in vv.para_entrar(postados)] == ["1", "2"]


def _oferta(item, nota="4.8", vendidos=500, link=True):
    return {"itemId": item, "productName": f"Produto {item}", "ratingStar": nota, "sales": vendidos,
            "productLink": f"https://shopee.com.br/product/1/{item}" if link else ""}


def test_mais_vendidos_ate_3_por_dia_com_a_nota_e_os_vendidos_minimos():
    ofertas = [_oferta(10), _oferta(11, nota="4.4"), _oferta(12, vendidos=99), _oferta(13, link=False),
               _oferta(14), _oferta(15), _oferta(16)]
    hoje = momento("2026-12-18 09:00")
    assert [p["item"] for p in vv.mais_vendidos_que_servem(ofertas, hoje)] == ["10", "14", "15"]
    for item in ("10", "14"):
        vv.anotar_entrada({"item": item, "origem": vv.DOS_MAIS_VENDIDOS}, [], hoje)
    # Hoje, só falta 1; os que já estão na vitrine ficam de fora.
    assert vv.mais_vendidos_de_hoje(hoje) == 2
    assert [p["item"] for p in vv.mais_vendidos_que_servem(ofertas, hoje)] == ["15"]
    # No dia seguinte, o limite volta.
    amanha = momento("2026-12-19 09:00")
    assert [p["item"] for p in vv.mais_vendidos_que_servem(ofertas, amanha)] == ["15", "16"]
    # O post do robô não conta no limite dos mais vendidos.
    vv.anotar_entrada({"item": "15", "origem": vv.DO_ROBO}, [], amanha)
    assert vv.mais_vendidos_de_hoje(amanha) == 0


def test_o_sumido_da_shopee_sai_so_se_estiver_na_vitrine():
    vv.anotar_entrada({"item": "7", "nome": "Luminária de Mesa 💡", "origem": vv.DO_ROBO}, [".. Casa"])
    assert vv.para_sair(["7", "8"]) == [{"item": "7", "nome": "Luminária de Mesa 💡", "anuncio": "",
                                          "categorias": [".. Casa"], "origem": vv.DO_ROBO,
                                          "em": vv.na_vitrine()["7"]["em"]}]
    vv.anotar_saida("7")
    assert vv.para_sair(["7"]) == []


def test_a_vez_e_uma_por_dia():
    assert vv.vitrine_pendente(momento("2026-12-18 09:00"))
    vv.anotar_a_vez(momento("2026-12-18 09:00"))
    assert not vv.vitrine_pendente(momento("2026-12-18 21:00"))
    assert vv.vitrine_pendente(momento("2026-12-19 08:00"))


# --- A categoria pela IA ---

def test_categoria_nova_so_com_emoji_e_no_contador_do_app():
    assert vv.categoria_valida("💡 Iluminação") == "💡 Iluminação"
    assert vv.categoria_valida("  🍳   Cozinha ") == "🍳 Cozinha"
    assert vv.categoria_valida("Iluminação") == ""            # sem emoji
    assert vv.categoria_valida("💡") == ""                    # sem nome
    assert vv.categoria_valida("Casa 🏠") == ""               # o emoji vem antes
    # O contador do app conta o emoji como 2: 19 letras e o emoji passam dos 20.
    assert vv.letras_no_app("💡 Luz") == 6
    assert vv.categoria_valida("🏠 Casa e Decoração ok") == ""


def test_a_ia_escolhe_entre_as_categorias_da_tela_pelo_nome_sem_o_emoji():
    # A leitura da tela devolve o emoji como "..": a IA vê o nome sem ele, e a escolha volta ao nome da tela.
    existentes = [".. Pet Shop", ".. Livros", ".. Fechadura Digital"]
    pedido = vv.pedido_da_categoria("Coleira Peitoral para Cachorro", existentes)
    assert "Pet Shop\nLivros\nFechadura Digital" in pedido and ".. " not in pedido
    assert vv.ler_a_categoria('{"categorias": ["🐶 Pet Shop", "livros"], "nova": ""}', existentes) == (
        [".. Pet Shop", ".. Livros"], "")
    # A nova só quando nenhuma serve.
    assert vv.ler_a_categoria('{"categorias": [], "nova": "🍳 Cozinha"}', existentes) == ([], "🍳 Cozinha")
    assert vv.ler_a_categoria('{"categorias": ["Pet Shop"], "nova": "🍳 Cozinha"}', existentes) == (
        [".. Pet Shop"], "")
    # A nova que já existe é a existente; a de nome inventado que não existe fica de fora.
    assert vv.ler_a_categoria('{"categorias": ["Jardim"], "nova": "📚 Livros"}', existentes) == ([".. Livros"], "")
    assert vv.ler_a_categoria('{"categorias": [], "nova": "Vestido azul"}', existentes) == ([], "")
    assert vv.ler_a_categoria("não sei", existentes) == ([], "")


def test_sem_a_resposta_da_ia_o_produto_vai_sem_categoria(monkeypatch):
    async def falha(texto):
        raise RuntimeError("sem cota")
    monkeypatch.setattr(robo.api_shopee, "SHOPEE_APP_ID", "", raising=False)
    import api_gemini
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", falha)
    assert asyncio.run(vv.categorias_pela_ia("Coleira", [".. Pet Shop"])) == ([], "", "a IA não respondeu (RuntimeError)")


def test_sem_nenhum_modelo_respondendo_a_ia_nao_respondeu(monkeypatch):
    # Com a chave do Google sem crédito (17/12/2026), a cascata não levanta: devolve None. Não é "sem o JSON", para a
    # vez seguinte não gastar as tentativas dos produtos sem categoria enquanto a IA está parada.
    import api_gemini

    async def nenhum(texto):
        return None
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", nenhum)
    assert asyncio.run(vv.categorias_pela_ia("Coleira", [".. Pet Shop"])) == (
        [], "", "a IA não respondeu (nenhum modelo)")


def test_a_categoria_nova_fora_da_regra_volta_a_ia_uma_vez_com_o_motivo(monkeypatch):
    import api_gemini
    pedidos = []
    respostas = iter(['{"categorias": [], "nova": "👓 Óculos e Acessórios Femininos"}',
                      '{"categorias": [], "nova": "👓 Óculos"}'])

    async def gemini(texto):
        pedidos.append(texto)
        return next(respostas)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gemini)
    assert asyncio.run(vv.categorias_pela_ia("Óculos de Leitura", [".. Pet Shop"])) == ([], "👓 Óculos", "")
    assert len(pedidos) == 2 and "passa de 20 letras no contador do app" in pedidos[1]
    assert "no máximo 17 letras" in pedidos[0]
    # Fora da regra nas duas vezes: sem categoria, com o motivo.
    respostas = iter(['{"categorias": [], "nova": "Óculos"}'] * 2)
    assert asyncio.run(vv.categorias_pela_ia("Óculos de Leitura", [])) == (
        [], "", "a nova da IA falta o emoji e o nome")


# --- As telas (no lugar das do Motorola de 17/12/2026, com a tela do app 53 px abaixo) ---

def _no(texto="", caixa=(0, 0, 10, 10), classe="TextView", clicavel=False, filhos="", desc="", ident=""):
    x1, y1, x2, y2 = caixa
    return (f'<node text="{escape(texto)}" content-desc="{escape(desc)}" resource-id="{ident}" '
            f'class="android.widget.{classe}" package="{PACOTE}" clickable="{str(clicavel).lower()}" '
            f'visible-to-user="true" bounds="[{x1},{y1}][{x2},{y2}]">{filhos}</node>')


def _tela(*nos):
    return f'<hierarchy rotation="0">{_no(classe="FrameLayout", caixa=(0, 0, 1080, 2400), filhos="".join(nos))}' \
           f'</hierarchy>'


TECLADO = _no(caixa=(965, 1637, 1075, 1753), classe="Button", clicavel=True, ident="key_pos_header_power_key")


def _cabecalho_da_gestao():
    return (_no("Gerenciamento de Produtos", (126, 158, 789, 221))
            + _no(caixa=(0, 263, 538, 389), classe="ViewGroup", clicavel=True,
                  filhos=_no("Produtos", (197, 302, 341, 344)))
            + _no(caixa=(538, 263, 1076, 389), classe="ViewGroup", clicavel=True,
                  filhos=_no("Categoria", (732, 304, 882, 346))))


def _cartoes(produtos):
    nos = []
    for i, produto in enumerate(produtos):
        topo = 583 + i * 344
        nos.append(_no(caixa=(53, topo, 194, topo + 142), classe="ViewGroup", clicavel=True))
        nos.append(_no(produto["nome"], (216, topo, 995, topo + 37)))
        nos.append(_no("R$25,90", (219, topo + 53, 337, topo + 96)))
        nos.append(_no("4.9", (392, topo + 54, 432, topo + 95)))
        for x1, x2 in ((554, 656), (677, 780), (801, 903), (924, 1026)):
            nos.append(_no(caixa=(x1, topo + 175, x2, topo + 248), classe="ViewGroup", clicavel=True))
    fim = 583 + len(produtos) * 344
    nos.append(_no("Sem mais", (464, fim, 615, fim + 47)))
    return "".join(nos)


def _categorias(nomes):
    nos = []
    for i, nome in enumerate(nomes):
        topo = 583 + i * 404
        nos.append(_no(nome, (53, topo, 995, topo + 42)))
        nos.append(_no(caixa=(53, topo + 66, 1026, topo + 192), classe="ViewGroup", clicavel=True))
        nos.append(_no(f"{i + 3} Itens", (53, topo + 249, 173, topo + 296)))
    fim = 583 + len(nomes) * 404
    nos.append(_no("Sem mais", (464, fim, 615, fim + 47)))
    return "".join(nos)


def _botao(texto, caixa_do_botao, caixa_do_texto):
    return _no(caixa=caixa_do_botao, classe="ViewGroup", clicavel=True, filhos=_no(texto, caixa_do_texto))


def test_as_categorias_saem_do_texto_acima_de_cada_n_itens():
    lista = robo.ps.elementos(_tela(_cabecalho_da_gestao(), _no("Criar Categoria", (453, 450, 685, 492)),
                                    _categorias([".. Pet Shop", ".. Livros", ".. Fechadura Digital"])))
    assert vv.categorias_na_tela(lista) == [".. Pet Shop", ".. Livros", ".. Fechadura Digital"]
    assert vv.na_gestao(lista, vv.ABA_DAS_CATEGORIAS) and not vv.na_gestao(lista, vv.ABA_DOS_PRODUTOS)
    assert vv.fim_da_lista(lista)


def test_os_botoes_do_cartao_saem_da_leitura_da_tela():
    produtos = [{"nome": "0Regata Pet em Malha com Estampas Divertidas"}, {"nome": "Coleira com Mochila para Pets"}]
    lista = robo.ps.elementos(_tela(_cabecalho_da_gestao(), _no("Adicionar Produto", (427, 450, 710, 492)),
                                    _cartoes(produtos)))
    cartoes = vv.cartoes_na_tela(lista)
    # O "0" do selo da loja sai do nome; a lixeira é o 1º botão e o lápis, o 3º.
    assert cartoes == [{"nome": "Regata Pet em Malha com Estampas Divertidas", "lixeira": (605, 794),
                        "lapis": (852, 794)},
                       {"nome": "Coleira com Mochila para Pets", "lixeira": (605, 1138), "lapis": (852, 1138)}]
    assert vv.cartao_do_produto(cartoes, {"nome": "", "anuncio": "Coleira com Mochila para Pets Passeio"}) == \
        cartoes[1]
    assert vv.cartao_do_produto(cartoes, {"nome": "Garrafa Térmica 1 Litro", "anuncio": ""}) is None
    # O cartão com os botões fora da tela fica para depois de rolar.
    cortada = _tela(_no("Regata Pet", (216, 2200, 995, 2237)), _no("R$25,90", (219, 2253, 337, 2296)))
    assert vv.cartoes_na_tela(robo.ps.elementos(cortada)) == []


def _linhas_do_grupo(categorias, marcadas):
    linhas = []
    for i, nome in enumerate(categorias):
        topo = 286 + i * 184
        dentro = (_no(caixa=(37, topo + 65, 89, topo + 118), classe="ImageView") if nome in marcadas
                  else _no(caixa=(37, topo + 65, 89, topo + 118), classe="ViewGroup", clicavel=True))
        linhas.append(_no(caixa=(0, topo, 1080, topo + 184), classe="ViewGroup", filhos=(
            _no(caixa=(0, topo, 126, topo + 183), classe="ViewGroup", clicavel=True, filhos=dentro)
            + _no(nome, (126, topo + 65, 1080, topo + 118)))))
    return _no(caixa=(0, 286, 1080, 2223), classe="RecyclerView", filhos="".join(linhas))


def test_a_caixa_marcada_do_escolher_o_grupo_e_a_do_visto():
    # O "checked" do Android não muda: a marcada tem a imagem do visto dentro da caixa; a vazia, um quadrado de toque.
    xml = _tela(_no(caixa=(11, 137, 116, 242), classe="ViewGroup", clicavel=True,
                    filhos=_no(caixa=(30, 160, 90, 220), classe="ImageView")),
                _no("Escolher o Grupo", (130, 150, 1017, 245)),
                _botao("Adicionar Novo", (813, 151, 1049, 253), (813, 155, 1049, 250)),
                _linhas_do_grupo([".. Pet Shop", ".. Livros"], {".. Pet Shop"}),
                _botao("Confirmar", (0, 2221, 1080, 2394), (451, 2280, 629, 2333)))
    assert vv.linhas_do_grupo(xml) == [{"nome": ".. Pet Shop", "marcada": True, "ponto": (63, 377)},
                                       {"nome": ".. Livros", "marcada": False, "ponto": (63, 561)}]
    assert vv.linha_da_categoria_no_grupo(vv.linhas_do_grupo(xml), "📚 Livros")["ponto"] == (63, 561)
    assert vv.na_escolha_do_grupo(robo.ps.elementos(xml))


def test_a_lixeira_so_confirma_com_o_cancelar_junto():
    sem = robo.ps.elementos(_tela(_no("Excluir", (945, 169, 1049, 211))))
    com = robo.ps.elementos(_tela(_no("Excluir este produto?", (100, 1000, 900, 1050)),
                                  _no("Cancelar", (250, 1459, 405, 1512)), _no("Excluir", (663, 1459, 841, 1512))))
    assert vv.botao_de_excluir(sem) is None
    assert vv.botao_de_excluir(com)["caixa"] == (663, 1459, 841, 1512)


def test_o_salvar_da_janela_de_confirmacao_e_o_da_linha_do_cancelar_nunca_o_da_barra():
    barra = _botao("Salvar", (0, 2221, 1080, 2394), (485, 2280, 595, 2333))
    sem = robo.ps.elementos(_tela(_no("Nome do Produto", (34, 634, 310, 676)), barra))
    com = robo.ps.elementos(_tela(_no("Nome do Produto", (34, 634, 310, 676)), barra,
                                  _no("Salvar Informações do Produto", (148, 1024, 934, 1077)),
                                  _no("Cancelar", (240, 1334, 395, 1387)), _no("Salvar", (709, 1334, 819, 1387))))
    assert vv.salvar_da_janela(sem) is None
    assert vv.salvar_da_janela(com)["caixa"] == (709, 1334, 819, 1387)
    # Sem o título, não é a janela (o Cancelar e o Salvar de outra tela não contam).
    outra = robo.ps.elementos(_tela(_no("Cancelar", (240, 1334, 395, 1387)), _no("Salvar", (709, 1334, 819, 1387))))
    assert vv.salvar_da_janela(outra) is None


# --- A vez inteira, num celular de mentira ---

ANUNCIOS = {"https://shopee.com.br/product/9/101": "Luminária de Mesa LED Recarregável Touch 3 Cores",
            "https://shopee.com.br/product/9/102": "Garrafa Térmica Inox 1 Litro Café Água"}


class Campo:
    def __init__(self, app):
        self.app = app

    @property
    def exists(self):
        return self.app.foco is not None

    def set_text(self, texto):
        self.app.escrito[self.app.foco] = texto
        self.app.mudou = self.app.mudou or self.app.foco == "nome"


class AppDaVitrine:
    """
    A vitrine como o app responde (mapeada no Motorola em 17/12/2026): o Gerenciamento de Produtos com as abas, a folha
    do Adicionar Produto, a do link (o Adicionar à Vitrine embaixo do teclado), o formulário do produto, o Escolher o
    Grupo e a janela Novo Nome do Grupo, que não fecha com a tecla voltar. depois: o que o Adicionar à Vitrine abre
    ("lista" ou "formulario"); novo_marcado: a categoria criada já vem marcada; confirmar_o_salvar: o Salvar do
    formulário abre a janela Salvar Informações do Produto (Motorola, 19/12/2026), e só o Salvar dela salva;
    descer_depois_do_salvar: a volta do formulário deixa a lista descida no cartão editado, sem o Adicionar Produto do
    alto (Motorola, 20/12/2026), até um arrasto para cima. A lista puxada para baixo já no alto se atualiza: a rodinha
    fica por cima do Adicionar Produto por algumas leituras, e o toque cai nela (Motorola, 22/12/2026).
    """

    def __init__(self, produtos=(), categorias=(".. Pet Shop", ".. Livros"), depois="lista", novo_marcado=False,
                 folha=True, confirmar_o_salvar=False, descer_depois_do_salvar=False, total="1261 Shopee Vídeo"):
        self.produtos = [dict(p, categorias=set(p.get("categorias") or ())) for p in produtos]
        self.categorias = list(categorias)
        self.estado, self.depois, self.novo_marcado, self.folha = "vitrine", depois, novo_marcado, folha
        self.teclado, self.foco, self.escrito, self.editando = False, None, {}, None
        self.marcadas, self.toques, self.voltas, self.mudou = set(), [], 0, False
        self.confirmar_o_salvar = confirmar_o_salvar
        self.descer_depois_do_salvar, self.descida = descer_depois_do_salvar, False
        self.rodinha, self.total = 0, total

    # O que o robô vê.
    def dump_hierarchy(self):
        estado, teclado = self.estado, TECLADO if self.teclado else ""
        if estado == "vitrine":
            return _tela(_no("Vitrine do Afiliado", (276, 200, 600, 250)), _no(self.total, (294, 372, 547, 409)),
                         _no("Gerenciamento de Produtos", (294, 2290, 787, 2342)))
        if estado == "produtos":
            alto = "" if self.descida else _no("Adicionar Produto", (427, 450, 710, 492))
            rodinha = _no(caixa=(487, 452, 591, 557), classe="ImageView") if self.rodinha else ""
            self.rodinha = max(0, self.rodinha - 1)
            return _tela(_cabecalho_da_gestao(), alto, _cartoes(self.produtos), rodinha)
        if estado == "categorias":
            return _tela(_cabecalho_da_gestao(), _no("Criar Categoria", (453, 450, 685, 492)),
                         _categorias(self.categorias))
        if estado == "folha":
            return _tela(_cabecalho_da_gestao(), _no("Selecionar Produto", (371, 1989, 709, 2042)),
                         _no("Adicionar por Link de Importação", (249, 2127, 831, 2180)),
                         _no("Cancelar", (463, 2299, 618, 2352)))
        if estado == "link":
            botao = "" if self.teclado else _botao("Adicionar à Vitrine", (34, 2239, 1046, 2370),
                                                   (81, 2278, 999, 2331))
            return _tela(_cabecalho_da_gestao(), _no("Adicionar por Link de Importação", (226, 869, 855, 939)),
                         _no("URL dos Produtos", (34, 1028, 929, 1075)),
                         _no(self.escrito.get("link") or "Apenas links de produtos podem ser importados com sucesso",
                             (34, 1112, 991, 1637), classe="EditText", clicavel=True), botao, teclado)
        if estado == "nome":
            botao = "" if self.teclado else _botao("Adicionar à Vitrine", (21, 2250, 1059, 2380),
                                                   (381, 2290, 700, 2342))
            return _tela(_cabecalho_da_gestao(), _no("Adicionar Produto", (427, 450, 710, 492)),
                         _cartoes(self.produtos), _no("Editar Nome do Produto", (314, 1819, 767, 1889)),
                         _no(self.escrito.get("folha", ANUNCIOS.get(self.escrito.get("link"), "?")),
                             (53, 1959, 1028, 2049), classe="EditText", clicavel=True),
                         _no("R$18,99", (179, 2090, 297, 2133)), botao, teclado)
        if estado in ("formulario", "confirmar"):
            produto = self.produtos[self.editando]
            nomes = ", ".join(c for c in self.categorias if c in produto["categorias"]) or "Selecionar o(s) Grupo(s)"
            # A janela por cima do formulário, como no print de 19/12/2026 (o formulário segue na leitura da tela).
            janela = (_no(caixa=(0, 0, 1080, 2400), classe="View", clicavel=True)
                      + _no("Salvar Informações do Produto", (148, 1024, 934, 1077))
                      + _no("Deseja salvar as alterações? Suas mudanças serão aplicadas globalmente a todos os "
                            "produtos relacionados.", (148, 1119, 934, 1245))
                      + _botao("Cancelar", (95, 1296, 540, 1422), (240, 1334, 395, 1387))
                      + _botao("Salvar", (540, 1296, 985, 1422), (709, 1334, 819, 1387))) if estado == "confirmar" else ""
            return _tela(_no("Editar Informações do Produto", (126, 158, 847, 221)),
                         _no("Nome do Produto", (34, 634, 310, 676)),
                         _no(self.escrito.get("nome", produto["nome"]), (34, 697, 1046, 789), classe="EditText",
                             clicavel=True),
                         _no(caixa=(0, 851, 1080, 987), classe="ViewGroup", clicavel=True,
                             filhos=_no("Categoria", (34, 898, 184, 940)) + _no(nomes, (184, 898, 1014, 940))),
                         _no("URL do Link", (34, 1035, 217, 1077)), _no("Exibir", (34, 1171, 121, 1213)),
                         _botao("Salvar", (0, 2221, 1080, 2394), (485, 2280, 595, 2333)), teclado, janela)
        grupo = _tela(_no("Escolher o Grupo", (130, 150, 1017, 245)),
                      _botao("Adicionar Novo", (813, 151, 1049, 253), (813, 155, 1049, 250)),
                      _linhas_do_grupo(self.categorias, self.marcadas),
                      _botao("Confirmar", (0, 2221, 1080, 2394), (451, 2280, 629, 2333)))
        if estado == "grupo":
            return grupo
        if estado == "janela":
            return _tela(_no(caixa=(0, 120, 1080, 2394), classe="ViewGroup", clicavel=True),
                         _no("Novo Nome do Grupo", (337, 1017, 742, 1070)),
                         _no(self.escrito.get("grupo") or "Insira o nome do grupo", (199, 1136, 883, 1326),
                             classe="EditText", clicavel=True),
                         _botao("Cancelar", (115, 1416, 541, 1554), (250, 1459, 405, 1512)),
                         _botao("Confirmar", (540, 1416, 964, 1554), (663, 1459, 841, 1512)), teclado)
        if estado == "excluir":
            return _tela(_cabecalho_da_gestao(), _cartoes(self.produtos),
                         _no("Excluir este produto da vitrine?", (100, 1000, 980, 1050)),
                         _no("Cancelar", (250, 1459, 405, 1512)), _no("Excluir", (663, 1459, 841, 1512)))
        return _tela(_no("Uma tela que o robô não conhece", (100, 1000, 980, 1050)))

    def __call__(self, **filtro):
        return Campo(self)

    def window_size(self):
        return 1080, 2400

    def swipe(self, *pontos):
        # O arrasto de cima para baixo (o rolar para cima) leva a lista ao alto; já nele, a atualiza.
        if self.estado == "produtos" and len(pontos) >= 4 and pontos[3] > pontos[1]:
            self.rodinha = 0 if self.descida else 6
            self.descida = False

    def press(self, tecla):
        self.voltas += 1
        if self.teclado:
            self.teclado = False
        elif self.estado in ("grupo", "confirmar"):
            self.estado = "formulario"
        elif self.estado == "formulario":
            # Sai sem salvar.
            self.estado, self.foco, self.escrito = "produtos", None, {}
        elif self.estado in ("folha", "link", "nome"):
            self.estado, self.foco = "produtos", None

    # Os toques.
    def click(self, x, y):
        self.toques.append((self.estado, x, y))
        dentro = lambda x1, y1, x2, y2: x1 <= x <= x2 and y1 <= y <= y2
        estado = self.estado
        if estado in ("produtos", "categorias") and dentro(0, 263, 538, 389):
            self.estado = "produtos"
        elif estado in ("produtos", "categorias") and dentro(538, 263, 1076, 389):
            self.estado = "categorias"
        elif estado == "vitrine" and dentro(294, 2290, 787, 2342):
            self.estado = "categorias"   # a gestão abre na última aba usada
        elif estado == "produtos" and dentro(21, 423, 1058, 517):
            self.estado = "produtos" if self.rodinha else "folha"
        elif estado == "produtos":
            for i in range(len(self.produtos)):
                topo = 583 + i * 344 + 175
                if dentro(801, topo, 903, topo + 73):
                    self.estado, self.editando, self.escrito, self.mudou = "formulario", i, {}, False
                elif dentro(554, topo, 656, topo + 73):
                    self.estado, self.editando = "excluir", i
        elif estado == "folha" and dentro(249, 2127, 831, 2180):
            self.estado, self.escrito = "link", {}
        elif estado == "link" and dentro(34, 1112, 991, 1637):
            self.teclado, self.foco = True, "link"
        elif estado == "link" and not self.teclado and dentro(34, 2239, 1046, 2370) and self.folha:
            self.estado, self.foco = "nome", None
        elif estado == "nome" and dentro(53, 1959, 1028, 2049):
            self.teclado, self.foco = True, "folha"
        elif (estado == "nome" and not self.teclado and dentro(21, 2250, 1059, 2380)) or (
                estado == "link" and not self.teclado and dentro(34, 2239, 1046, 2370)):
            self.produtos.insert(0, {"nome": self.escrito.get("folha", ANUNCIOS.get(self.escrito.get("link"), "?")),
                                     "categorias": set()})
            self.foco = None
            if self.depois == "formulario":
                self.estado, self.editando, self.mudou = "formulario", 0, False
            else:
                self.estado = "produtos" if self.depois == "lista" else self.depois
        elif estado == "formulario" and dentro(34, 697, 1046, 789):
            self.teclado, self.foco = True, "nome"
        elif estado == "formulario" and not self.teclado and dentro(0, 851, 1080, 987):
            self.estado, self.marcadas = "grupo", set(self.produtos[self.editando]["categorias"])
        elif estado == "formulario" and not self.teclado and dentro(0, 2221, 1080, 2394) and self.mudou \
                and self.confirmar_o_salvar:
            self.estado = "confirmar"
        elif estado == "confirmar" and dentro(95, 1296, 540, 1422):
            self.estado = "formulario"
        elif (estado == "formulario" and not self.teclado and dentro(0, 2221, 1080, 2394) and self.mudou) or (
                estado == "confirmar" and dentro(540, 1296, 985, 1422)):
            # O Salvar fica cinza, sem resposta, até uma mudança no formulário (Motorola, 17/12/2026, 19:20).
            produto = self.produtos[self.editando]
            produto["nome"] = self.escrito.get("nome", produto["nome"])
            self.estado, self.foco = "produtos", None
            self.descida = self.descer_depois_do_salvar
        elif estado == "grupo" and dentro(813, 151, 1049, 253):
            self.estado, self.escrito["grupo"] = "janela", ""
        elif estado == "grupo" and dentro(0, 2221, 1080, 2394):
            self.mudou = self.mudou or self.produtos[self.editando]["categorias"] != self.marcadas
            self.produtos[self.editando]["categorias"] = set(self.marcadas)
            self.estado = "formulario"
        elif estado == "grupo":
            for i, nome in enumerate(self.categorias):
                topo = 286 + i * 184
                if dentro(0, topo, 126, topo + 183):
                    self.marcadas ^= {nome}
        elif estado == "janela" and dentro(199, 1136, 883, 1326):
            self.teclado, self.foco = True, "grupo"
        elif estado == "janela" and not self.teclado and dentro(540, 1416, 964, 1554):
            novo = robo.ps.como_o_android_le(self.escrito.get("grupo") or "")
            self.categorias.append(novo)
            if self.novo_marcado:
                self.marcadas.add(novo)
            self.estado, self.foco = "grupo", None
        elif estado == "janela" and not self.teclado and dentro(115, 1416, 541, 1554):
            self.estado, self.foco = "grupo", None
        elif estado == "excluir" and dentro(663, 1459, 841, 1512):
            self.produtos.pop(self.editando)
            self.estado = "produtos"


@pytest.fixture
def vez(monkeypatch, casos):
    """A vez da vitrine sem o caminho até ela (o app começa na página da vitrine), com os produtos pedidos."""
    monkeypatch.setattr(robo, "ir_ao_inicio", lambda d: None)
    monkeypatch.setattr(robo, "seguir", lambda d, caminho: None)
    monkeypatch.setattr(robo, "voltar", lambda d, ate, vezes=15: None)
    monkeypatch.setattr(robo, "sumidos_da_shopee", lambda: [])
    escolhas = {}

    async def pela_ia(produto, existentes):
        escolhidas, nova = escolhas.get(produto, ([], ""))
        return escolhidas, nova, "" if escolhidas or nova else "a IA não escolheu nenhuma"
    monkeypatch.setattr(robo.vv, "categorias_pela_ia", pela_ia)

    def com(produtos, categorias=None):
        async def produtos_da_vez(agora=None, limite=vv.POR_VEZ):
            return [dict(p) for p in produtos][:limite], {"postados": len(produtos), "sem_anuncio": 0, "buscas": 0,
                                                          "nomes_pedidos": 0, "nomes_da_ia": 0, "nomes_porque": ""}
        monkeypatch.setattr(robo, "_produtos_para_a_vitrine", produtos_da_vez)
        escolhas.update(categorias or {})
    return com


LUMINARIA = {"item": "101", "link": "https://shopee.com.br/product/9/101", "origem": vv.DO_ROBO,
             "anuncio": ANUNCIOS["https://shopee.com.br/product/9/101"], "nome": "Luminária de Mesa Recarregável 💡"}
GARRAFA = {"item": "102", "link": "https://shopee.com.br/product/9/102", "origem": vv.DOS_MAIS_VENDIDOS,
           "anuncio": ANUNCIOS["https://shopee.com.br/product/9/102"], "nome": "Garrafa Térmica de Inox ☕"}


def test_o_produto_postado_entra_pelo_link_com_o_nome_curto_e_a_categoria_da_ia(vez, casos):
    vez([LUMINARIA, GARRAFA], {LUMINARIA["anuncio"]: ([".. Livros"], ""),
                               GARRAFA["anuncio"]: ([".. Pet Shop", ".. Livros"], "")})
    app = AppDaVitrine(produtos=[{"nome": "0Regata Pet em Malha com Estampas Divertidas", "categorias": {".. Pet Shop"}}])
    agora = momento("2026-12-18 09:00")
    assert robo.atualizar_a_vitrine(app, agora) == (2, 0)
    # Na vitrine, cada um com o nome curto do cartão do vídeo e as categorias da IA; o de antes, como estava.
    nomes = {p["nome"]: p["categorias"] for p in app.produtos}
    assert nomes == {"Garrafa Térmica de Inox ☕": {".. Pet Shop", ".. Livros"},
                     "Luminária de Mesa Recarregável 💡": {".. Livros"},
                     "0Regata Pet em Malha com Estampas Divertidas": {".. Pet Shop"}}
    # Nenhum toque fora do mapa: o Adicionar à Vitrine só com o teclado fechado, e nunca o Selecionar Produto.
    assert not any(estado == "folha" and y < 2100 for estado, x, y in app.toques)
    guardado = vv.na_vitrine()
    assert guardado["101"]["categorias"] == [".. Livros"] and guardado["101"]["nome"] == LUMINARIA["nome"]
    assert guardado["102"]["origem"] == vv.DOS_MAIS_VENDIDOS and vv.mais_vendidos_de_hoje(agora) == 1
    assert not vv.vitrine_pendente(agora)
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = ?",
                     robo.PROCESSO_DA_VITRINE) == ("atualizada", 1)
    detalhe = consultar("SELECT detalhe FROM registro_processos WHERE processo = ?", robo.PROCESSO_DA_VITRINE)[0]
    assert detalhe.startswith("2 entrou(aram) (1 de post do robô, 1 de mais vendidos); 0 saiu(íram)")
    # As primeiras vezes guardam as telas para o Claude conferir o caminho.
    assert casos and all(motivo.startswith("vitrine: ") for motivo in casos)


def test_a_janela_de_confirmacao_do_salvar_e_confirmada_e_a_vez_segue(vez, casos):
    # Motorola, 19/12/2026, 08:07: depois do Salvar do formulário, a janela Salvar Informações do Produto; sem o Salvar
    # dela, a vez parava com "depois do Salvar, a lista dos produtos não voltou".
    vez([LUMINARIA], {LUMINARIA["anuncio"]: ([".. Pet Shop"], "")})
    app = AppDaVitrine(depois="formulario", confirmar_o_salvar=True)
    assert robo.atualizar_a_vitrine(app, momento("2026-12-19 08:00")) == (1, 0)
    assert app.produtos == [{"nome": LUMINARIA["nome"], "categorias": {".. Pet Shop"}}]
    assert app.estado == "produtos" and robo.MOTIVO_DO_SALVAR not in casos


def test_a_lista_descida_depois_do_salvar_sobe_ate_o_adicionar_produto(vez, casos):
    # Motorola, 20/12/2026, 08:19: depois do Salvar da janela de confirmação, a lista voltou descida no cartão editado,
    # sem o Adicionar Produto do alto; o toque na aba Produtos, já aberta, não a subia, e a vez parava com "o
    # Gerenciamento de Produtos da vitrine não abriu na aba pedida".
    vez([LUMINARIA], {LUMINARIA["anuncio"]: ([".. Pet Shop"], "")})
    app = AppDaVitrine(depois="formulario", confirmar_o_salvar=True, descer_depois_do_salvar=True)
    assert robo.atualizar_a_vitrine(app, momento("2026-12-20 08:00")) == (1, 0)
    assert app.produtos == [{"nome": LUMINARIA["nome"], "categorias": {".. Pet Shop"}}]
    assert app.estado == "produtos" and not app.descida
    assert robo.MOTIVO_SEM_A_GESTAO not in casos
    # O Salvar tocado na janela foi o dela, na linha do Cancelar, nunca o Cancelar.
    assert any(estado == "confirmar" and 540 <= x <= 985 and 1296 <= y <= 1422 for estado, x, y in app.toques)
    assert not any(estado == "confirmar" and x < 540 for estado, x, y in app.toques)


def test_a_lista_no_alto_nao_e_puxada_e_a_rodinha_do_atualizar_e_esperada(vez, casos, monkeypatch):
    # Motorola, 22/12/2026, 08:26: com a lista já no alto, os arrastos para conferir que ela não andava mais a
    # atualizavam; a rodinha ficou por cima do Adicionar Produto, o toque caiu nela, e a vez parou com "não achei
    # Adicionar por Link de Importação na tela".
    vez([LUMINARIA], {LUMINARIA["anuncio"]: ([".. Pet Shop"], "")})
    app = AppDaVitrine(produtos=[{"nome": "0Regata Pet em Malha com Estampas Divertidas"}])
    arrastos, puxar = [], app.swipe
    app.swipe = lambda *pontos: (arrastos.append((app.estado, app.descida, pontos)), puxar(*pontos))
    assert robo.atualizar_a_vitrine(app, momento("2026-12-22 08:20")) == (1, 0)
    assert not any(estado == "produtos" and not descida and pontos[3] > pontos[1]
                   for estado, descida, pontos in arrastos)
    # E a rodinha que aparece mesmo assim (o app se atualizou sozinho) é esperada antes do toque.
    vez([GARRAFA], {GARRAFA["anuncio"]: ([".. Livros"], "")})
    abrir = robo.abrir_a_gestao_da_vitrine

    def com_a_rodinha(d):
        abrir(d)
        d.rodinha = 6
    monkeypatch.setattr(robo, "abrir_a_gestao_da_vitrine", com_a_rodinha)
    assert robo.atualizar_a_vitrine(app, momento("2026-12-23 08:20")) == (1, 0)
    assert not [motivo for motivo in casos if "não achei" in motivo]


def test_a_rodinha_e_so_a_imagem_quadrada_do_meio_da_tela():
    rodinha = _no(caixa=(487, 452, 591, 557), classe="ImageView")
    assert vv.atualizando(_tela(_cabecalho_da_gestao(), rodinha))
    # A foto do produto, o ícone dos botões e a imagem do meio de outro tamanho não são ela.
    for caixa in ((53, 583, 194, 725), (584, 774, 626, 816), (511, 25, 569, 120), (340, 900, 740, 1300)):
        assert not vv.atualizando(_tela(_cabecalho_da_gestao(), _no(caixa=caixa, classe="ImageView")))
    assert not vv.atualizando("")


def test_o_formulario_que_abre_direto_do_adicionar_e_preenchido_sem_o_lapis(vez):
    vez([LUMINARIA], {LUMINARIA["anuncio"]: ([".. Pet Shop"], "")})
    app = AppDaVitrine(depois="formulario")
    assert robo.atualizar_a_vitrine(app, momento("2026-12-18 09:00")) == (1, 0)
    assert app.produtos == [{"nome": LUMINARIA["nome"], "categorias": {".. Pet Shop"}}]
    # Nenhum toque nos lápis dos cartões (a aba Categoria, no alto, fica no mesmo x).
    assert not any(estado == "produtos" and 801 <= x <= 903 and y > 583 for estado, x, y in app.toques)


@pytest.mark.parametrize("novo_marcado", [False, True])
def test_a_categoria_nova_e_criada_pelo_adicionar_novo_e_fica_marcada(vez, novo_marcado):
    vez([LUMINARIA], {LUMINARIA["anuncio"]: ([], "💡 Iluminação")})
    app = AppDaVitrine(novo_marcado=novo_marcado)
    assert robo.atualizar_a_vitrine(app, momento("2026-12-18 09:00")) == (1, 0)
    assert app.categorias == [".. Pet Shop", ".. Livros", ".. Iluminação"]
    assert app.produtos[0]["categorias"] == {".. Iluminação"}
    assert vv.na_vitrine()["101"]["categorias"] == ["💡 Iluminação"]
    assert vv.ler()["categorias"] == [".. Pet Shop", ".. Livros", "💡 Iluminação"]


def test_a_janela_do_grupo_novo_sai_pelo_cancelar_quando_o_nome_nao_fica(vez, monkeypatch):
    vez([LUMINARIA], {LUMINARIA["anuncio"]: ([], "💡 Iluminação")})
    app = AppDaVitrine()
    escrever = Campo.set_text
    # Os campos do nome (o da folha e o do formulário) e o do grupo novo não aceitam o texto; o do link, sim.
    monkeypatch.setattr(Campo, "set_text",
                        lambda self, texto: escrever(self, texto) if self.app.foco == "link" else None)
    robo.atualizar_a_vitrine(app, momento("2026-12-18 09:00"))
    # Nada criado; o produto entra sem categoria e sem o nome curto (o campo do nome também não aceitou).
    assert app.categorias == [".. Pet Shop", ".. Livros"] and app.estado == "produtos"
    assert app.produtos[0]["categorias"] == set()
    detalhe = consultar("SELECT detalhe FROM registro_processos WHERE processo = ?", robo.PROCESSO_DA_VITRINE)[0]
    assert "1 sem o nome curto (" in detalhe and "1 sem categoria (por quê: 1 a categoria da IA não ficou" in detalhe


def test_a_tela_que_o_robo_nao_conhece_para_a_vez_e_o_produto_volta_ate_3_vezes(vez, casos):
    vez([LUMINARIA, GARRAFA])
    app = AppDaVitrine(depois="desconhecida")
    with pytest.raises(robo.Parada) as parada:
        robo.atualizar_a_vitrine(app, momento("2026-12-18 09:00"))
    assert parada.value.motivo == robo.MOTIVO_DEPOIS_DE_IMPORTAR
    # O 2º nem começa; o 1º conta uma vez sem entrar.
    assert vv.ler()["falhas"] == {"101": 1} and vv.na_vitrine() == {}
    for _ in range(vv.TENTATIVAS - 1):
        vv.anotar_falha("101")
    assert vv.para_entrar([{"item": "101", "postado_em": "2026-12-18 08:00:00"}]) == []


def test_o_produto_so_entra_com_o_2o_adicionar_a_vitrine_da_folha_do_nome(vez):
    # Mapeado em 17/12/2026, às 18:35: o 1º Adicionar à Vitrine abre a folha Editar Nome do Produto por cima da lista,
    # e o produto só entra com o 2º. Sem a folha, a vez para, sem tomar a lista de baixo pela lista de depois.
    vez([LUMINARIA])
    app = AppDaVitrine(folha=False, depois="desconhecida")
    with pytest.raises(robo.Parada) as parada:
        robo.atualizar_a_vitrine(app, momento("2026-12-18 09:00"))
    assert parada.value.motivo == robo.MOTIVO_SEM_A_FOLHA_DO_NOME
    lista = robo.ps.elementos(AppDaVitrine(produtos=[{"nome": "Regata Pet"}]).dump_hierarchy())
    assert not vv.folha_do_nome(lista)
    app = AppDaVitrine(produtos=[{"nome": "0Regata Pet em Malha com Estampas Divertidas"}])
    app.estado, app.escrito = "nome", {"link": LUMINARIA["link"]}
    lista = robo.ps.elementos(app.dump_hierarchy())
    # A lista de baixo da folha não é a lista: o campo é o da folha.
    assert vv.folha_do_nome(lista) and not vv.na_gestao(lista, vv.ABA_DOS_PRODUTOS)
    assert vv.campo_da_folha_do_nome(lista)["texto"] == LUMINARIA["anuncio"]


def test_a_vez_que_para_fica_no_registro_e_nos_casos_sem_derrubar_a_rodada(vez, casos, monkeypatch):
    vez([LUMINARIA])
    app = AppDaVitrine(depois="desconhecida")
    agora = momento("2026-12-18 09:00")
    robo._atualizar_a_vitrine_junto(app, agora)
    assert consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ? AND resultado = ?",
                     robo.PROCESSO_DA_VITRINE, "parou") == ("parou", robo.MOTIVO_DEPOIS_DE_IMPORTAR, 0)
    assert robo.MOTIVO_DEPOIS_DE_IMPORTAR in casos
    # A tentativa conta como a do dia.
    assert not robo.vitrine_pendente(agora)


def test_sem_nada_para_entrar_ou_sair_o_celular_nem_e_tocado(vez):
    vez([])
    app = AppDaVitrine()
    assert robo.atualizar_a_vitrine(app, momento("2026-12-18 09:00")) == (0, 0)
    assert app.toques == [] and consultar("SELECT resultado FROM registro_processos WHERE processo = ?",
                                          robo.PROCESSO_DA_VITRINE) == ("nada a fazer",)


def test_o_sumido_da_shopee_sai_pela_lixeira(vez, monkeypatch):
    vez([])
    vv.anotar_entrada({"item": "7", "nome": "Garrafa Térmica de Inox ☕", "anuncio": GARRAFA["anuncio"],
                       "origem": vv.DO_ROBO}, [".. Livros"])
    monkeypatch.setattr(robo, "sumidos_da_shopee", lambda: ["7"])
    app = AppDaVitrine(produtos=[{"nome": "Garrafa Térmica de Inox ☕", "categorias": {".. Livros"}},
                                 {"nome": "0Regata Pet em Malha com Estampas Divertidas"}])
    assert robo.atualizar_a_vitrine(app, momento("2026-12-18 09:00")) == (0, 1)
    assert [p["nome"] for p in app.produtos] == ["0Regata Pet em Malha com Estampas Divertidas"]
    assert vv.na_vitrine() == {}


def test_a_janela_do_grupo_novo_que_ficou_aberta_sai_pelo_cancelar_no_voltar(monkeypatch):
    # A tecla voltar não fecha a janela Novo Nome do Grupo (Motorola, 17/12/2026): o voltar do robô toca no Cancelar.
    app = AppDaVitrine()
    app.estado, app.editando = "janela", None
    app.produtos = [{"nome": "Regata", "categorias": set()}]
    app.editando = 0
    alvos = []
    monkeypatch.setattr(robo, "tem_exato", lambda xml, ate: "Escolher o Grupo" in xml and ate == "Escolher o Grupo")
    robo.voltar(app, "Escolher o Grupo")
    assert app.estado == "grupo" and app.voltas == 0 and not alvos


# --- O que entra, pelos posts e pela lista dos mais vendidos ---

def test_os_produtos_da_vez_vem_dos_posts_da_semana_e_dos_mais_vendidos(monkeypatch):
    agora = momento("2026-12-20 09:00")
    # Um post do robô com o produto do vídeo e um produto a mais, e um de Ver Produtos só com os links.
    com_itens = robo.criar("video:1", None)
    robo.atualizar(com_itens, estado="postado", postado_em="2026-12-19 10:00:00",
                   produtos=["Luminária de Mesa Recarregável 💡", "Luminária da Outra Loja"],
                   anuncios=[ANUNCIOS["https://shopee.com.br/product/9/101"], "Luminária LED Outra Loja"],
                   itens=[{"item": "101", "a_mais": False}, {"item": "201", "a_mais": True}])
    do_ver = robo.criar("video:2", None)
    robo.atualizar(do_ver, estado="postado", postado_em="2026-12-19 11:00:00", produtos=["Organizador de Gaveta"],
                   links_dos_produtos=["https://s.shopee.com.br/curto"])
    antigo = robo.criar("video:3", None)
    robo.atualizar(antigo, estado="postado", postado_em="2026-12-10 11:00:00", produtos=["Antigo"],
                   itens=[{"item": "300", "a_mais": False}])
    monkeypatch.setattr(robo.assistente, "postei_com_a_hora", lambda desde: [("102", "2026-12-19 12:00:00")])
    robo.db.salvar_config(robo.CHAVE_DOS_MAIS_VENDIDOS, {"lido_em": "2026-12-19 10:00:00", "itens": [
        {"posicao": 1, "nome": "Pano de Prato Kit 10 Unidades Algodão...", "vendidos": 52000, "preco": 19.9,
         "nota": 4.7},
        {"posicao": 2, "nome": "Organizador de Gaveta Plástico 6 Divisórias", "vendidos": 31000, "preco": 12.5,
         "nota": 4.2}]})

    async def seguir_link(link):
        return [link, "https://shopee.com.br/Organizador-i.7.103"]

    async def anuncio_do_item(item):
        return {"101": {"link": "https://shopee.com.br/product/9/101", "nome": "Luminária"},
                "102": {"link": "https://shopee.com.br/product/9/102", "nome": ANUNCIOS[
                    "https://shopee.com.br/product/9/102"]}}.get(str(item))

    buscas = []

    async def buscar(nome, limite=10, sort_type=2, **k):
        buscas.append(nome)
        return [{"itemId": 104, "productName": "Pano de Prato Kit 10 Unidades Algodão Cozinha", "priceMin": "19.90",
                 "ratingStar": "4.8", "sales": 9000, "productLink": "https://shopee.com.br/product/9/104"}]

    async def nomes_no_video(nomes):
        return {nome: f"{nome[:20]} ✨" for nome in nomes}
    monkeypatch.setattr(robo.api_shopee, "seguir_link", seguir_link)
    monkeypatch.setattr(robo.api_shopee, "anuncio_do_item", anuncio_do_item)
    monkeypatch.setattr(robo.api_shopee, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(robo.assistente, "nomes_no_video", nomes_no_video)
    produtos, contas = asyncio.run(robo._produtos_para_a_vitrine(agora))
    assert [(p["item"], p["origem"]) for p in produtos] == [
        ("101", vv.DO_ROBO), ("102", vv.DO_ASSISTENTE), ("104", vv.DOS_MAIS_VENDIDOS)]
    # O produto a mais (o mesmo item de outra loja) e o post de mais de 7 dias ficam de fora; o do Ver Produtos que a
    # API não acha conta uma vez sem entrar.
    assert vv.ler()["falhas"] == {"103": 1} and contas == {"postados": 3, "sem_anuncio": 1, "buscas": 1,
                                                            "nomes_pedidos": 2, "nomes_da_ia": 2, "nomes_porque": ""}
    # O nome curto do cartão do vídeo do robô fica; o do Postei ✅ e o dos mais vendidos vêm da IA.
    assert produtos[0]["nome"] == "Luminária de Mesa Recarregável 💡"
    assert produtos[1]["nome"].endswith(" ✨") and produtos[2]["nome"].endswith(" ✨")
    assert produtos[0]["link"] == "https://shopee.com.br/product/9/101"
    # A busca vai sem o "..." do nome cortado na tela, e o de nota baixa nem é buscado.
    assert buscas == ["Pano de Prato Kit 10 Unidades Algodão"]


def test_o_produto_que_ja_esta_no_alto_da_lista_nao_e_importado_de_novo(vez):
    # A vez que parou no meio (17/12/2026, 19:20) deixou o produto na vitrine, no alto da lista: na vez seguinte, ele
    # vai direto ao lápis, para as categorias.
    vez([LUMINARIA], {LUMINARIA["anuncio"]: ([".. Livros"], "")})
    app = AppDaVitrine(produtos=[{"nome": LUMINARIA["anuncio"], "categorias": set()},
                                 {"nome": "0Regata Pet em Malha com Estampas Divertidas"}])
    assert robo.atualizar_a_vitrine(app, momento("2026-12-18 09:00")) == (1, 0)
    assert not any(estado in ("folha", "link", "nome") for estado, x, y in app.toques)
    assert app.produtos[0] == {"nome": LUMINARIA["nome"], "categorias": {".. Livros"}}
    assert "1 já estava(m) no alto da lista" in vv.ler()["ultima_vez"]["resumo"]


def test_sem_nada_a_mudar_o_formulario_nem_abre_e_sem_mudanca_sai_pelo_voltar(vez):
    # Sem categoria da IA e com o nome curto já na folha, o produto entra sem o lápis.
    vez([LUMINARIA])
    app = AppDaVitrine()
    assert robo.atualizar_a_vitrine(app, momento("2026-12-18 09:00")) == (1, 0)
    assert not any(estado == "formulario" for estado, x, y in app.toques)
    assert app.produtos[0]["nome"] == LUMINARIA["nome"]
    resumo = vv.ler()["ultima_vez"]["resumo"]
    assert "1 sem categoria (por quê: 1 a IA não escolheu nenhuma)" in resumo
    # O formulário que abre direto, sem mudança: a tecla voltar, nunca o Salvar cinza.
    vv.anotar_a_vez(momento("2026-12-17 09:00"))
    vez([GARRAFA])
    app = AppDaVitrine(depois="formulario")
    assert robo.atualizar_a_vitrine(app, momento("2026-12-18 10:00")) == (1, 0)
    assert app.voltas >= 1 and app.estado == "produtos"


def test_o_produto_que_entrou_sem_categoria_ganha_a_da_ia_numa_vez_seguinte(vez):
    # Em 18/12/2026, com a IA sem resposta (o crédito da chave do Google acabou), os produtos do dia entraram na vitrine
    # sem categoria (relato do Rafael, às 10:43). Com a IA de volta, a vez seguinte abre o lápis de cada um e marca as
    # categorias dela, mesmo sem produto novo para entrar.
    vv.anotar_entrada(dict(LUMINARIA), [], momento("2026-12-18 08:10"))
    vv.anotar_a_vez(momento("2026-12-18 08:10"))
    vez([], {LUMINARIA["anuncio"]: ([".. Livros"], "")})
    app = AppDaVitrine(produtos=[{"nome": LUMINARIA["nome"], "categorias": set()},
                                 {"nome": "0Regata Pet em Malha com Estampas Divertidas", "categorias": {".. Pet Shop"}}])
    assert robo.atualizar_a_vitrine(app, momento("2026-12-19 08:10")) == (0, 0)
    assert app.produtos[0] == {"nome": LUMINARIA["nome"], "categorias": {".. Livros"}}
    assert vv.na_vitrine()["101"]["categorias"] == [".. Livros"] and vv.sem_categoria() == []
    assert "1 de antes, sem categoria, com ela agora" in vv.ler()["ultima_vez"]["resumo"]


def test_sem_a_resposta_da_ia_os_sem_categoria_ficam_para_a_vez_seguinte(vez, monkeypatch):
    for item, nome in (("101", LUMINARIA), ("102", GARRAFA)):
        vv.anotar_entrada(dict(nome), [], momento("2026-12-18 08:10"))
    vez([])
    pedidos = []

    async def ia_parada(produto, existentes):
        pedidos.append(produto)
        return [], "", "a IA não respondeu (ClientError)"
    monkeypatch.setattr(robo.vv, "categorias_pela_ia", ia_parada)
    app = AppDaVitrine(produtos=[{"nome": LUMINARIA["nome"]}, {"nome": GARRAFA["nome"]}])
    assert robo.atualizar_a_vitrine(app, momento("2026-12-19 08:10")) == (0, 0)
    # Uma pergunta só: sem a IA, o outro nem pergunta, e nenhum lápis é aberto nem conta como tentativa.
    assert len(pedidos) == 1 and not any(estado == "formulario" for estado, x, y in app.toques)
    assert len(vv.sem_categoria()) == 2
    assert "depois: a IA não respondeu (ClientError)" in vv.ler()["ultima_vez"]["resumo"]


def test_o_sem_categoria_que_a_ia_nao_encaixa_para_depois_de_3_vezes_e_o_que_saiu_da_lista_sai_da_conta(vez):
    vv.anotar_entrada(dict(LUMINARIA), [], momento("2026-12-18 08:10"))
    vv.anotar_entrada(dict(GARRAFA), [], momento("2026-12-18 08:11"))
    # A luminária não está mais na vitrine (o Rafael a tirou à mão); a garrafa, a IA não encaixa em nenhuma.
    vez([], {LUMINARIA["anuncio"]: ([".. Livros"], ""), GARRAFA["anuncio"]: ([], "")})
    for dia in range(19, 19 + vv.TENTATIVAS):
        app = AppDaVitrine(produtos=[{"nome": GARRAFA["nome"]}])
        robo.atualizar_a_vitrine(app, momento(f"2026-12-{dia} 08:10"))
        assert "101" not in vv.na_vitrine()
    assert vv.na_vitrine()["102"]["tentativas_da_categoria"] == vv.TENTATIVAS
    assert vv.sem_categoria() == []


# --- O total de vídeos do Perfil, na mesma página ---

@pytest.mark.parametrize("texto, total", [
    ("1261 Shopee Vídeo", 1261), ("1.261 Shopee Vídeo", 1261), ("  7  Shopee Vídeos ", 7), ("Shopee Vídeo", None),
    ("10mil Shopee Vídeo", None), ("1261 Shopee Vídeo grátis", None), ("1261", None)])
def test_o_total_de_videos_do_perfil_sai_do_texto_embaixo_do_nome(texto, total):
    # O Rafael mostrou onde o app diz o total (vídeo de 25/12/2026, às 22h29), e ele bateu com a grade contada um a um.
    assert vv.total_de_videos(robo.ps.elementos(AppDaVitrine(total=texto).dump_hierarchy())) == total


def _registro_do_total():
    return consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ? ORDER BY id DESC", robo.PROCESSO_DO_TOTAL)


def test_a_vez_da_vitrine_le_o_total_de_passagem_e_nao_volta_a_pagina_por_ele(vez, relogio):
    relogio("15:00")
    vez([LUMINARIA])
    robo.atualizar_a_vitrine(AppDaVitrine())
    (dia, total), = vv.totais_de_videos().items()
    assert total["videos"] == 1261
    # Já lido hoje: a rodada não abre a página de novo.
    app = AppDaVitrine(total="9 Shopee Vídeo")
    app.dump_hierarchy = lambda: pytest.fail("a página foi aberta de novo")
    robo._anotar_o_total_junto(app)
    assert vv.totais_de_videos()[dia]["videos"] == 1261


def test_no_dia_sem_nada_para_a_vitrine_o_total_e_lido_assim_mesmo(vez, monkeypatch):
    vez([])
    agora = momento("2026-12-26 10:20")
    robo.atualizar_a_vitrine(AppDaVitrine(), agora)
    assert vv.totais_de_videos() == {}
    # A página sem o número fica no registro, e nada é guardado; a que não abre não derruba a rodada.
    robo._anotar_o_total_junto(AppDaVitrine(total=""), agora)
    assert vv.totais_de_videos() == {} and _registro_do_total() == ("a página não disse o total", "")
    robo._anotar_o_total_junto(AppDaVitrine(), agora)
    assert vv.totais_de_videos()["2026-12-26"] == {"videos": 1261, "em": "2026-12-26 10:20:00"}

    def nao_abre(d, caminho):
        raise robo.Parada("depois de Conta, a tela não mostrou Vitrine do Afiliado")
    monkeypatch.setattr(robo, "seguir", nao_abre)
    robo._anotar_o_total_junto(AppDaVitrine(), momento("2026-12-27 10:20"))
    assert _registro_do_total() == ("parou", "depois de Conta, a tela não mostrou Vitrine do Afiliado")


def test_ficam_os_ultimos_60_dias_do_total():
    for dia in range(1, 31):
        for mes in (10, 11, 12):
            vv.guardar_o_total(mes * 100 + dia, momento(f"2026-{mes}-{dia:02d} 09:00"))
    dias = sorted(vv.totais_de_videos())
    assert len(dias) == vv.DIAS_DO_TOTAL and (dias[0], dias[-1]) == ("2026-11-01", "2026-12-30")


def test_o_passo_vitrine_total_do_explorar_so_le_o_total(vez, monkeypatch):
    monkeypatch.setattr(robo, "atualizar_a_vitrine", lambda *a, **k: pytest.fail("a vez da vitrine não é desse passo"))
    vez([])
    assert robo.ps.vitrine_no_explorar(AppDaVitrine(), "total") == (True, "1261 vídeo(s) no Perfil")
    assert robo.ps.vitrine_no_explorar(AppDaVitrine(total=""), "total") == (False, "a página da vitrine não disse o total")

    def parada(d, caminho):
        raise robo.Parada("a tela não abriu")
    monkeypatch.setattr(robo, "seguir", parada)
    assert robo.ps.vitrine_no_explorar(AppDaVitrine(), "total") == (False, "a tela não abriu")
