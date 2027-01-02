"""Os vídeos mandados que o Rafael ainda não postou, de volta ao privado (nao_postados e painel_nao_postados)."""
import json
import os
from datetime import datetime, timedelta
from types import SimpleNamespace as N

import pytest
from telethon.extensions import html as html_do_telethon

import apelacoes_shopee_video as apelacoes
import assistente_shopee_video as asv
import nao_postados as np
import painel_nao_postados as tela
import painel_shopee_video as painel
import robo_shopee_video as robo
import visualizacoes_shopee_video as visualizacoes
from conftest import consultar, rodar

AGORA = datetime(2026, 12, 25, 18, 0, tzinfo=np.fuso_horario)
ANUNCIOS = {"11": ("Tênis Casual Masculino", 197.94, 16.5, 127, 4.9), "22": ("Porta-joias de Veludo", 39.9, 10.0, 3000, 4.8),
            "33": ("Pisca-pisca de Natal", 25.0, 9.0, 900, 4.9), "44": ("Mochila de Viagem", 99.0, 12.0, 50, 4.7)}


def _link(item):
    return f"https://shopee.com.br/product/9/{item}"


def _passos(ident, item, titulo="Tênis Casual 👟 #tenis #moda", comentario="Que tênis bom! Clica no carrinho", **mais):
    """(o HTML dos passos, os botões), como o assistente manda."""
    nome, preco, comissao, *_resto = ANUNCIOS[item]
    produto = {"nome": nome, "preco": preco, "comissao": comissao, "item": item}
    textos = {"titulo": titulo, "comentario": comentario, "feito_por_ia": mais.pop("feito_por_ia", False)}
    nomes = {nome: "Tênis Macio 👟"}
    return (asv.montar_mensagem(textos, [produto], _link(item), nomes=nomes, **mais),
            asv.botoes_da_postagem(asv.o_que_os_botoes_levam(textos, [produto], _link(item), nomes), ident))


def _mensagem(numero, quando, html="", botoes=None, video=False, dele=False):
    """A mensagem como a conta (Telethon) a lê."""
    texto, partes = html_do_telethon.parse(html)
    linhas = [N(buttons=[N(url=botao.url, data=(botao.callback_data or "").encode() or None) for botao in linha])
              for linha in botoes.inline_keyboard] if botoes else []
    return N(id=numero, date=quando, message=texto, entities=partes, reply_markup=N(rows=linhas) if linhas else None,
             video=video or None, out=dele)


class Conta:
    """A conta principal: a conversa com o bot, do mais novo para o mais velho."""

    def __init__(self, mensagens):
        self.mensagens, self.baixados = sorted(mensagens, key=lambda m: m.id, reverse=True), []

    async def get_input_entity(self, _quem):
        return "conversa"

    async def iter_messages(self, _conversa):
        for mensagem in self.mensagens:
            yield mensagem

    async def get_messages(self, _conversa, ids):
        return next((m for m in self.mensagens if m.id == ids), None)

    async def download_media(self, mensagem, file):
        self.baixados.append(mensagem.id)
        with open(file, "w", encoding="utf-8") as arquivo:
            arquivo.write(f"video {mensagem.id}")


class Bot:
    def __init__(self):
        self.videos, self.textos = [], []

    async def send_video(self, _quem, video, caption, **mais):
        if isinstance(video, str):              # o arquivo que o Telegram já tem
            self.videos.append((video, caption, mais.get("disable_notification")))
            return N(video=N(file_id=video))
        with open(video.path, encoding="utf-8") as arquivo:
            self.videos.append((arquivo.read(), caption, mais.get("disable_notification")))
        return N(video=N(file_id=f"tg{len(self.videos)}"))

    async def send_message(self, _quem, texto, **mais):
        self.textos.append((texto, mais.get("reply_markup"), mais.get("disable_notification")))


@pytest.fixture
def base(bm, monkeypatch, tmp_path):
    """A API, a IA, a capa e o bot de mentira."""
    feito = N(bot=Bot(), sumidos=set(), capas={}, presos=set())

    async def produtos(link):
        item = link.rsplit("/", 1)[-1]
        if item in feito.sumidos or item not in ANUNCIOS:
            return [], link
        nome, preco, comissao, vendas, nota = ANUNCIOS[item]
        return [{"nome": nome, "preco": preco, "comissao": comissao, "vendas": vendas, "nota": nota, "item": item, "imagem": ""}], link

    async def para_o_telegram(_arquivo):
        return {}

    def bonus(opcoes, _agora=None):
        return [dict(opcao, passou="Natal" in opcao["nome"], destaques=None) for opcao in opcoes], None

    def marca(arquivo):
        with open(arquivo, encoding="utf-8") as aberto:
            return feito.capas.get(int(aberto.read().split()[-1]), "")
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    monkeypatch.setattr(asv, "produtos_ja_postados", lambda _agora=None: feito.presos)
    monkeypatch.setattr(tela.reposicao, "anuncio_sumiu", lambda item: item in feito.sumidos)
    monkeypatch.setattr(robo, "com_os_bonus", bonus)
    monkeypatch.setattr(tela.videos, "para_o_telegram", para_o_telegram)
    monkeypatch.setattr(visualizacoes, "marca_do_video", marca)
    monkeypatch.setattr(tela, "bot_instance", feito.bot)
    monkeypatch.setattr(painel, "ADMIN_ID", bm.ADMIN_ID)
    monkeypatch.setattr(np, "PASTA", str(tmp_path / "volta"))
    np._falhas.clear()
    return feito


def _mandado(ident, item, dias, base_da_conversa, numero, segunda=0, **mais):
    """Um vídeo mandado há tantos dias: no banco e na conversa (o vídeo, os passos e, com segunda, a 2ª versão)."""
    quando = AGORA - timedelta(days=dias)
    asv.registrar(ident, "enviado", agora=quando, item=item)
    html, botoes = _passos(ident, item, **mais)
    base_da_conversa += [_mensagem(numero, quando, "🎬 Vídeo para a Shopee Vídeo: siga os passos.", video=True),
                         _mensagem(numero + 1, quando + timedelta(seconds=4), html, botoes)]
    if segunda:
        base_da_conversa.append(_mensagem(segunda, quando + timedelta(hours=1), np.COMECO_DA_SEGUNDA + ", com a edição", video=True))


def _ate_o_fim(conta, voltas=30):
    """A conta e a tarefa do painel se revezando, até o pedido fechar."""
    for _ in range(voltas):
        rodar(np.achar_na_conversa(conta))
        rodar(np.baixar(conta))
        rodar(tela.tarefa(AGORA))
        if not np.pedido():
            return
    raise AssertionError("o pedido não fechou")


def test_o_que_marca_cada_mensagem_e_o_mesmo_do_assistente():
    assert np.DO_POSTEI == asv.CALLBACK_POSTEI
    assert asv.LEGENDA_DA_SEGUNDA_VERSAO_DO_RAFAEL.startswith(np.COMECO_DA_SEGUNDA)


def test_os_passos_da_conversa_voltam_inteiros():
    html, botoes = _passos("viral:1", "11", titulo="Tênis 👟👟 Casual & leve <novo> #tenis", narrado=True, mudo=True)
    mensagem = _mensagem(5, AGORA, html, botoes)
    assert np.chave_dos_passos(mensagem) == asv.chave_do_envio("viral:1")
    passos = np.dos_passos(mensagem)
    assert passos["titulo"] == "Tênis 👟👟 Casual & leve <novo> #tenis" and passos["comentario"] == "Que tênis bom! Clica no carrinho"
    assert passos["nomes"] == ["Tênis Macio 👟"] and passos["link"] == _link("11")
    assert passos["produtos"] == [{"nome": "Tênis Casual Masculino", "preco": 197.94, "comissao": 16.5}]
    assert passos["narrado"] and passos["mudo"] and not passos["feito_por_ia"]
    # Os de antes dos botões de copiar (22/12/2026) dizem o link só no texto.
    sem_botoes = np.dos_passos(_mensagem(6, AGORA, html))
    assert sem_botoes["link"] == _link("11") and np.chave_dos_passos(_mensagem(6, AGORA, html)) == ""


def test_voltam_os_que_ele_nao_postou_do_que_paga_mais_para_o_que_menos(base):
    conversa = []
    _mandado("viral:joias", "22", 20, conversa, 10, titulo="Porta-joias 💍 Use o cupom do vídeo! #joias #natal")
    _mandado("viral:tenis", "11", 9, conversa, 20, segunda=29)
    _mandado("viral:natal", "33", 8, conversa, 30)
    _mandado("viral:tenis_velho", "11", 15, conversa, 40)
    _mandado("viral:postado", "44", 7, conversa, 50)
    _mandado("viral:sumido", "44", 6, conversa, 60)
    asv.marcar_postado(asv.chave_do_envio("viral:postado"), AGORA)
    asv.registrar("viral:sem_mensagem", "enviado", agora=AGORA - timedelta(days=5), item="22")
    asv.registrar("viral:do_amigo", "enviado", agora=AGORA - timedelta(days=5), item="22", amigo="7")
    base.sumidos, base.capas = {"44"}, {20: "00000000000000ff", 29: "00000000000000fe", 10: "ff00000000000000"}
    conta = Conta(conversa)
    assert np.pedir(tela.os_mandados(AGORA), agora=AGORA) == 6 and np.pedir([], agora=AGORA) is None
    _ate_o_fim(conta)
    # O tênis paga mais e vai antes, na 2ª versão, que tem a mesma capa; e só um vídeo dele.
    assert [video for video, _legenda, _silencio in base.bot.videos] == ["video 29", "video 10"]
    assert [silencio for *_resto, silencio in base.bot.videos] == [True, True]
    comeco, do_tenis, das_joias, fim = base.bot.textos
    assert "Vão uns <b>2</b>" in comeco[0] and comeco[2] is None
    assert "🔁 Te mandei este vídeo em 16/12" in do_tenis[0] and "R$ 32,66 por venda" in do_tenis[0]
    rotulos = [botao.text for linha in do_tenis[1].inline_keyboard for botao in linha]
    assert tela.BOTAO_DE_LADO in rotulos and asv.BOTAO_OUTRO not in rotulos + [do_tenis[0]] and asv.BOTAO_POSTEI in rotulos
    assert asv.BOTAO_OUTRO not in do_tenis[0]
    # O cupom daquele dia e o Natal saem do título.
    assert "Porta-joias 💍 #joias" in das_joias[0] and "cupom" not in das_joias[0].lower() and "#natal" not in das_joias[0]
    assert "Foram 2 vídeos." in fim[0] and "Ficaram de fora 4" in fim[0]
    assert "1 é de um anúncio que saiu da Shopee" in fim[0] and "1 só servia para a festa que passou" in fim[0]
    assert "1 é do mesmo produto de outro" in fim[0] and "1 não está mais na nossa conversa" in fim[0]
    # A capa fica guardada, para a leitura do Perfil achar o que ele postar sem o Postei ✅, e o disco fica limpo.
    assert consultar("SELECT capa, reenviado_em FROM shopee_video_enviados WHERE id_unico = 'viral:tenis'") == (
        "00000000000000fe", "2026-12-25 18:00:00")
    assert not os.path.exists(np.PASTA)
    assert ("viral:tenis", "00000000000000fe") in asv.para_achar_na_grade(AGORA + timedelta(days=25))
    # O que voltou agora não volta de novo na mesma semana.
    assert np.pedir([m for m in tela.os_mandados(AGORA) if m[0] in ("viral:tenis", "viral:joias")], agora=AGORA) == 0
    assert np.pedido() is None


def test_o_que_ja_esta_no_perfil_fica_de_fora_e_conta_como_postado(base, monkeypatch):
    conversa = []
    _mandado("viral:tenis", "11", 9, conversa, 20)
    base.capas = {20: "00000000000000ff"}
    momento = "2026-12-24 22:04:00"
    visualizacoes.guardar_a_grade([("00000000000000fb", 40, False), ("0f0f0f0f0f0f0f0f", 90, False)], [], momento)
    monkeypatch.setattr(robo, "marcas_dos_posts", lambda: [("2026-11-20 10:00:00", "0f0f0f0f0f0f0f0f")])
    np.pedir(tela.os_mandados(AGORA), agora=AGORA)
    _ate_o_fim(Conta(conversa))
    assert base.bot.videos == [] and "1 já está no seu Perfil" in base.bot.textos[-1][0]
    assert tela.os_mandados(AGORA) == [] and consultar("SELECT enviado FROM shopee_video_grade WHERE id = 1") == ("viral:tenis",)


def test_o_video_mais_velho_que_os_posts_do_robo_nao_e_o_dele():
    marca = "00000000000000ff"
    do_robo = [(f"2026-11-{dia} 10:00:00", f"{'f' * dia:0<16}") for dia in (10, 11, 12)]
    visualizacoes.guardar_a_grade([(outra, 10 + i, False) for i, (_q, outra) in enumerate(reversed(do_robo))] + [(marca, 50, False)], [],
                                  "2026-12-24 22:04:00")
    assert visualizacoes.achar_o_postado("viral:1", marca, "2026-12-01 10:00:00", do_robo) is None
    assert visualizacoes.achar_o_postado("viral:1", marca, "2026-11-01 10:00:00", do_robo)["vistas"] == 50
    assert visualizacoes.achar_o_postado("viral:2", marca, "2026-11-01 10:00:00", do_robo) is None      # já é do outro
    assert visualizacoes.achar_o_postado("viral:3", "", "2026-11-01 10:00:00", do_robo) is None


def test_so_a_quantidade_pedida_e_o_de_lado_nao_volta(base):
    conversa = []
    _mandado("viral:joias", "22", 20, conversa, 10)
    _mandado("viral:tenis", "11", 9, conversa, 20)
    conta = Conta(conversa)
    np.pedir(tela.os_mandados(AGORA), 1, agora=AGORA)
    _ate_o_fim(conta)
    assert [video for video, *_ in base.bot.videos] == ["video 20"] and conta.baixados == [20]
    toques = []

    async def responder(texto):
        toques.append(texto)

    async def editar(reply_markup):
        toques.append(reply_markup)
    toque = N(from_user=N(id=painel.ADMIN_ID), data=tela.CALLBACK_DE_LADO + asv.chave_do_envio("viral:joias"), answer=responder,
              message=N(edit_reply_markup=editar))
    rodar(tela.deixar_de_lado(toque))
    assert toques == ["Ficou de lado: este não volta mais.", None]
    assert [mandado[0] for mandado in tela.os_mandados(AGORA)] == ["viral:tenis"]


def test_o_claude_olha_antes_e_so_libera_o_que_presta(base, monkeypatch, tmp_path):
    conversa, caso = [], tmp_path / "caso"
    caso.mkdir()
    _mandado("viral:joias", "22", 20, conversa, 10)
    _mandado("viral:tenis", "11", 9, conversa, 20, narrado=True)
    _mandado("viral:mochila", "44", 8, conversa, 30)
    monkeypatch.setattr(tela.casos_robo, "guardar", lambda *_a, **_k: str(caso))
    monkeypatch.setattr(tela.videos, "duracao", lambda _arquivo: 20)
    tapado = []
    monkeypatch.setattr(tela.videos, "folhas_do_video_inteiro",
                        lambda _arquivo, prefixo, por_cima, **_k: tapado.append(por_cima) or [prefixo + "_1.jpg"])
    conta = Conta(conversa)
    np.pedir(tela.os_mandados(AGORA), segurar=True, agora=AGORA)
    for _ in range(8):
        rodar(np.achar_na_conversa(conta))
        rodar(np.baixar(conta))
        rodar(tela.tarefa(AGORA))
    lista = json.loads((caso / "lista.json").read_text(encoding="utf-8"))
    assert [video["id"] for video in lista] == ["viral:tenis", "viral:joias", "viral:mochila"] and base.bot.videos == []
    assert np.pedido()["caso"] and "🔁 Te mandei" in lista[0]["mensagem"] and lista[0]["folhas"]
    # As folhas mostram o que o app tapa: no narrado, que vai com o Rótulo de IA, o cartão do produto fica mais alto.
    assert tapado == [tela.edicao_video.o_que_o_app_tapa(200, rotulo) for rotulo in (True, False, False)]
    tenis, _joias, mochila = (video["chave"] for video in lista)
    assert tela.do_claude({"mandar": [tenis], "de_lado": {mochila: "texto cortado"}, "textos": {tenis: {"titulo": "Tênis novo 👟"}}}
                          ) == (1, 1, 1, 0)
    rodar(tela.tarefa(AGORA))
    rodar(tela.tarefa(AGORA))
    assert [video for video, *_ in base.bot.videos] == ["video 20"] and "Tênis novo 👟" in base.bot.textos[1][0] and np.pedido()
    # O que ele refez vai no lugar do que estava na conversa.
    monkeypatch.setattr(tela.mudancas_rafael, "PASTA_DOS_VIDEOS", str(tmp_path))
    (tmp_path / "mudanca_joias.mp4").write_text("video 77", encoding="utf-8")
    joias = lista[1]["chave"]
    assert tela.do_claude({"mandar": "todos", "refeitos": {joias: "mudanca_joias.mp4", tenis: "mudanca_joias.mp4"}}) == (1, 0, 0, 1)
    _ate_o_fim(conta)
    assert [video for video, *_ in base.bot.videos] == ["video 20", "video 77"]
    assert "Foram 2 vídeos." in base.bot.textos[-1][0]


def test_a_conta_que_nao_le_e_a_queda_que_se_repete_nao_seguram_o_pedido(base, monkeypatch):
    conversa = []
    _mandado("viral:tenis", "11", 9, conversa, 20)
    np.pedir(tela.os_mandados(AGORA), agora=AGORA)
    rodar(tela.tarefa(AGORA + timedelta(minutes=5)))
    assert np.pedido() and base.bot.textos == []
    rodar(tela.tarefa(AGORA + tela.ESPERA_DA_CONTA + timedelta(minutes=1)))
    assert np.pedido() is None and "Não consegui buscar" in base.bot.textos[0][0]
    np.pedir(tela.os_mandados(AGORA), agora=AGORA)
    rodar(np.achar_na_conversa(Conta(conversa)))

    async def cai(*_a):
        raise OSError("rede")
    monkeypatch.setattr(tela, "conferir", cai)
    for _ in range(tela.QUEDAS):
        rodar(tela.tarefa(AGORA))
    assert np.pedido() is None and len(base.bot.textos) == 2


def test_o_download_que_cai_tenta_de_novo_e_depois_fica_de_fora(base):
    conversa = []
    _mandado("viral:tenis", "11", 9, conversa, 20)
    conta = Conta(conversa)

    async def cai(_mensagem, file):
        raise ConnectionError(file)
    conta.download_media = cai
    np.pedir(tela.os_mandados(AGORA), agora=AGORA)
    _ate_o_fim(conta)
    assert "1 não baixou da nossa conversa" in base.bot.textos[-1][0] and np._falhas == {"viral:tenis": np.VEZES_DO_DOWNLOAD}


def test_a_tela_diz_quantos_sao_e_o_cuidado_com_os_pontos(base, Msg, Est, monkeypatch):
    est = Est()
    aberta = Msg(painel.BOTAO_NAO_POSTADOS)
    rodar(tela.mostrar(aberta, est))
    assert "Não há nenhum vídeo" in aberta.saidas[-1]
    monkeypatch.setattr(tela, "os_mandados", lambda _agora=None: [("viral:1", "a", "2026-12-20 10:00:00", "11")])
    monkeypatch.setattr(apelacoes, "pontos_de_agora", lambda *_a, **_k: 8)
    rodar(tela.mostrar(aberta, est))
    texto = aberta.saidas[-1]
    assert "<b>1 vídeo</b>" in texto and "<b>8 pontos</b>, e com 9 a Shopee para a conta por 7 dias" in texto and "por dia" in texto
    toque = Msg("Mandar Todos 📼")
    rodar(tela.mandar_de_novo(toque, est))
    assert "Pedido anotado" in toque.saidas[0] and np.pedido()["quantos"] == 0
    rodar(tela.mandar_de_novo(toque, est))
    assert any("já estão vindo" in resposta for resposta in toque.saidas)
    assert painel.BOTAO_NAO_POSTADOS in [b.text for linha in painel.teclado_assistente(painel.ler_config()).keyboard for b in linha]


@pytest.mark.parametrize("antes, depois", [
    ("Tênis Casual 👟 Use o cupom de vídeo! #tenis", "Tênis Casual 👟 #tenis"),
    ("Que presente lindo de Natal! Clica no carrinho.", "Clica no carrinho."),
    ("Porta-joias 💍 #joias #presentedenatal #casa", "Porta-joias 💍 #joias #casa"),
    ("Pisca-pisca de Natal 🎄 #natal", "Pisca-pisca de Natal 🎄 #natal"),
    ("Natural e leve. Serve em tudo", "Natural e leve. Serve em tudo"),
    ("", "")])
def test_o_que_ja_passou_sai_do_texto(antes, depois):
    assert tela.sem_o_que_passou(antes) == depois


# --- O que saiu da conversa (25/12/2026, 17h26: 57 dos 64 já não estavam lá), de volta do grupo de onde veio ---

PEGADO = datetime(2026, 12, 10, 15, 0, 30, tzinfo=np.fuso_horario)


def _do_clone(item, quando=PEGADO):
    return f"viral:clone_{int(quando.timestamp())}_{item}{item}"


class Espiao:
    """A conta do Espião: os grupos vigiados, cada um com os posts do mais novo para o mais velho."""

    def __init__(self, grupos):
        self.grupos, self.lidos, self.baixados = grupos, [], []

    async def iter_dialogs(self):
        for nome in self.grupos:
            yield N(id=nome, entity=N(username=None), input_entity=nome)

    async def iter_messages(self, grupo, offset_date, limit):
        self.lidos.append(grupo)
        for post in [post for post in self.grupos[grupo] if post.date < offset_date][:limit]:
            yield post

    async def download_media(self, post, file):
        self.baixados.append(post.id)
        with open(file, "w", encoding="utf-8") as arquivo:
            arquivo.write(f"cru {post.id}")


def _post(numero, segundos_antes, item, video=True):
    return N(id=numero, date=PEGADO - timedelta(seconds=segundos_antes), item=item, video=video or None, file=N(size=1000))


@pytest.fixture
def grupos(base, monkeypatch):
    """Dois grupos vigiados e um que não é, a API pelo número do produto e a edição do servidor de mentira."""
    import videos_dos_campeoes
    conta = Espiao({-1001: [_post(1, 5, "44")], -1002: [_post(2, 1, "22"), _post(3, 2, "11", video=False), _post(4, 3, "11"),
                                                          _post(5, 3000, "11")], -1009: [_post(6, 1, "11")]})
    editados = []

    async def item_do_post(post):
        return post.item

    async def anuncio(item):
        return {"link": _link(item), "nome": ANUNCIOS[item][0]} if item in ANUNCIOS and item not in base.sumidos else None

    async def refazer(_bot, _admin, video, cru, destino, _agora):
        with open(cru, encoding="utf-8") as arquivo:
            editados.append(arquivo.read())
        resultado = base.recusas.pop(0) if base.recusas else asv.DE_VOLTA
        if resultado != asv.DE_VOLTA:
            return resultado, {}
        with open(destino, "w", encoding="utf-8") as arquivo:
            arquivo.write("video 900")
        return resultado, {"titulo": "Tênis Novo 👟 #tenis", "comentario": "Novo comentário", "nomes": ["Tênis 👟"], "produtos": [],
                           "link": video["passos"]["link"], "narrado": False, "feito_por_ia": False, "mudo": False,
                           "estilo": "zoeira", "narracao": "musica", "cena": "luz"}
    monkeypatch.setattr(videos_dos_campeoes, "_liberados", lambda: {"-1001", "-1002"})
    monkeypatch.setattr(videos_dos_campeoes, "_item_do_post", item_do_post)
    monkeypatch.setattr(tela.api_shopee, "anuncio_do_item", anuncio)
    monkeypatch.setattr(asv, "refazer_este", refazer)
    monkeypatch.setattr(np, "ENTRE_OS_GRUPOS", 0)
    base.recusas = []
    tela._sem_a_ia.clear()
    return N(conta=conta, editados=editados)


def _com_os_grupos(conta, espiao, voltas=30, ate=lambda: not np.pedido()):
    for _ in range(voltas):
        rodar(np.achar_na_conversa(conta))
        rodar(np.baixar(conta))
        rodar(np.achar_nos_grupos(espiao))
        rodar(tela.tarefa(AGORA))
        if ate():
            return
    raise AssertionError("não chegou ao fim")


def test_o_que_saiu_da_conversa_volta_do_grupo_com_a_edicao_de_hoje(base, grupos):
    conversa, velho = [], _do_clone("11")
    _mandado("viral:novo", "44", 1, conversa, 10)
    asv.registrar(velho, "enviado", agora=AGORA - timedelta(days=15), item="11")
    asv.registrar("autorais:9", "enviado", agora=AGORA - timedelta(days=20), item="22")      # não veio do Espião: não há como achar
    assert np.pedir(tela.os_mandados(AGORA), agora=AGORA) == 3
    _com_os_grupos(Conta(conversa), grupos.conta)
    # O post certo: o de vídeo daquela hora, com o mesmo anúncio, num grupo vigiado; nem a foto, nem o de antes, nem o grupo de fora.
    assert grupos.conta.baixados == [4] and grupos.editados == ["cru 4"] and set(grupos.conta.lidos) == {-1001, -1002}
    # O que já está pronto vai antes do que ainda passa pela edição, com os textos de hoje.
    assert [video for video, *_resto in base.bot.videos] == ["video 10", "video 900"]
    [passos] = [texto for texto, *_resto in base.bot.textos if "Tênis Novo 👟 #tenis" in texto]
    assert "Te mandei este vídeo em 10/12" in passos
    assert "1 não está mais na nossa conversa" in base.bot.textos[-1][0] and not os.path.exists(np.PASTA)
    assert consultar("SELECT estilo, narracao, capa FROM shopee_video_enviados WHERE id_unico = ?", velho)[:2] == ("zoeira", "musica")


def test_o_que_nao_esta_nos_grupos_e_o_que_nao_sai_editado_ficam_de_fora(base, grupos):
    asv.registrar(_do_clone("33"), "enviado", agora=AGORA - timedelta(days=15), item="33")                    # a festa passou
    asv.registrar(_do_clone("44", PEGADO - timedelta(days=9)), "enviado", agora=AGORA - timedelta(days=24), item="44")
    asv.registrar(_do_clone("11"), "enviado", agora=AGORA - timedelta(days=15), item="11")
    base.recusas = [asv.SEM_TEXTO_DA_IA, asv.COM_LOGO]
    assert np.pedir(tela.os_mandados(AGORA), agora=AGORA) == 3
    _com_os_grupos(Conta([]), grupos.conta)
    # A IA que não respondeu é pedida de novo com o mesmo vídeo cru; o do logo sai.
    assert grupos.editados == ["cru 4", "cru 4"] and not base.bot.videos
    assert {video["item"]: video["porque"] for video in np.na_lista(np.FORA)} == {
        "33": tela.DA_FESTA, "44": np.SEM_NOS_GRUPOS, "11": asv.COM_LOGO}
    assert "1 já saiu da nossa conversa e do grupo de onde veio" in base.bot.textos[-1][0]


def test_o_claude_pede_mais_no_mesmo_pedido(base, grupos, monkeypatch):
    casos = []
    monkeypatch.setattr(tela, "_guardar_o_caso", lambda atual: (casos.append([v["item"] for v in np.na_lista(np.BAIXADO)]),
                                                                np.mudar_o_pedido(caso=True)))
    for item in ("11", "44", "22"):
        asv.registrar(_do_clone(item), "enviado", agora=AGORA - timedelta(days=15), item=item)
    assert tela.main(["claude", "mais:2"]) == 1                                 # sem um pedido aberto
    np.pedir(tela.os_mandados(AGORA), segurar=True, agora=AGORA)
    # Como estava em 25/12/2026, às 17h26: tudo de fora por não estar na conversa.
    for video in np.na_lista():
        np.mudar(video["id_unico"], estado=np.FORA, porque=np.SEM_NA_CONVERSA)
    assert tela.main(["claude", "mais:2"]) == 0
    _com_os_grupos(Conta([]), grupos.conta, ate=lambda: len(casos) == 1)
    assert casos == [["11", "22"]] and [video["item"] for video in np.na_lista(np.NA_FILA)] == ["44"]
    # O que saiu com um defeito da edição, já consertada, passa por ela de novo, num caso novo (25/12/2026, 19h: a miniatura).
    quantos = len(grupos.editados)
    de_novo = np.na_lista(np.BAIXADO)[0]["chave"]
    frase = "Achei na Shopee o tênis com detalhe rosa"
    assert tela.do_claude({"de_novo": [de_novo, "outra"], "textos": {de_novo: {"feito_por_ia": True, "frase": frase}}}) == (0, 0, 1, 0)
    # O que é feito por IA vai com essa marca à edição, que sobe a legenda para o rótulo, e a frase do começo é a que o Claude escolheu.
    assert [(video["passos"].get("feito_por_ia"), video["passos"].get("frase")) for video in np.na_lista(np.NOS_GRUPOS)] == [(True, frase)]
    _com_os_grupos(Conta([]), grupos.conta, ate=lambda: len(casos) == 2)
    assert casos.pop() == ["11", "22"] and grupos.editados[quantos:] == ["cru 4"]
    assert tela.do_claude({"mandar": [np.na_lista(np.BAIXADO)[0]["chave"]]})[0] == 1
    rodar(tela.tarefa(AGORA))
    assert len(base.bot.videos) == 1 and np.pedido()                            # o seguro continua esperando o Claude
    assert tela.main(["claude", "mais:5"]) == 0
    _com_os_grupos(Conta([]), grupos.conta, ate=lambda: len(casos) == 2)
    assert casos[1] == ["22", "44"]


def test_o_que_ja_foi_com_um_defeito_volta_com_a_versao_certa(base, grupos, monkeypatch):
    # 26/12/2026: dois vídeos narrados chegaram a ele com a 2ª linha da legenda embaixo do cartão do produto, e o Claude só viu depois.
    monkeypatch.setattr(tela, "_guardar_o_caso", lambda _atual: np.mudar_o_pedido(caso=True))
    for item in ("11", "44", "22"):
        asv.registrar(_do_clone(item), "enviado", agora=AGORA - timedelta(days=15), item=item)
    np.pedir(tela.os_mandados(AGORA), quantos=2, segurar=True, agora=AGORA)
    _com_os_grupos(Conta([]), grupos.conta, ate=lambda: np.pedido().get("caso"))
    chaves = [video["chave"] for video in np.na_lista(np.BAIXADO)]
    assert tela.do_claude({"mandar": chaves}) == (2, 0, 0, 0)
    for _ in chaves:
        rodar(tela.tarefa(AGORA))
    assert [video["chave"] for video in np.na_lista(np.MANDADO)] == chaves and len(base.bot.videos) == 2
    # O que ele já postou não volta; o outro passa de novo pela edição e vai com a nota.
    asv.marcar_postado(chaves[1], AGORA)
    tela.do_claude({"de_novo": [*chaves, "outra"]})
    assert [video["chave"] for video in np.na_lista(np.NOS_GRUPOS)] == [chaves[0]] and not np.pedido()["caso"]
    _com_os_grupos(Conta([]), grupos.conta, ate=lambda: np.pedido()["caso"])
    nota = "É a versão certa: na das 6h19, a legenda ficava embaixo do cartão."
    assert tela.do_claude({"mandar": [chaves[0]], "textos": {chaves[0]: {"nota": nota}}}) == (1, 0, 1, 0)
    rodar(tela.tarefa(AGORA))
    assert len(base.bot.videos) == 3 and f"<b>Nota do Claude:</b> {nota}" in base.bot.textos[-1][0]


def test_o_que_a_ia_disse_ser_de_outro_produto_chega_ao_claude_para_conferir(base, grupos, monkeypatch, tmp_path):
    # 26/12/2026: ela recusou 6 de 9 vídeos que ele já tinha recebido, e não havia como saber se estava certa.
    pastas, pedidos = [], []

    def guardar(*_a, **_k):
        pastas.append(tmp_path / f"caso{len(pastas)}")
        pastas[-1].mkdir()
        return str(pastas[-1])
    refazer = asv.refazer_este

    async def refazer_anotando(bot, admin, video, cru, destino, agora):
        pedidos.append((video["item"], video["passos"].get("confere")))
        resultado, textos = await refazer(bot, admin, video, cru, destino, agora)
        return resultado, dict(textos, **({"a_ia_viu": "a alça é outra"} if resultado == asv.OUTRO_PRODUTO else {}))
    monkeypatch.setattr(asv, "refazer_este", refazer_anotando)
    monkeypatch.setattr(tela.casos_robo, "guardar", guardar)
    monkeypatch.setattr(tela.videos, "duracao", lambda _arquivo: 20)
    monkeypatch.setattr(tela.videos, "folhas_do_video_inteiro", lambda _arquivo, prefixo, **_k: [prefixo + "_1.jpg"])
    monkeypatch.setattr(tela.videos, "folha_de_quadros", lambda _arquivo, destino: open(destino, "w", encoding="utf-8").close())
    monkeypatch.setattr(robo.ps, "foto_do_produto", lambda video: b"foto" if video["link"].endswith("/11") else None)
    for item in ("11", "44"):
        asv.registrar(_do_clone(item), "enviado", agora=AGORA - timedelta(days=15), item=item)
    base.recusas = [asv.OUTRO_PRODUTO, asv.COM_LOGO]
    np.pedir(tela.os_mandados(AGORA), segurar=True, agora=AGORA)
    _com_os_grupos(Conta([]), grupos.conta, ate=lambda: len(pastas) == 1)
    lista = {video["fora"]: video for video in json.loads((pastas[0] / "lista.json").read_text(encoding="utf-8"))}
    recusado = lista[asv.OUTRO_PRODUTO]
    assert recusado["a_ia_viu"] == "a alça é outra" and recusado["nome"] == ANUNCIOS["11"][0] and "a_ia_viu" not in lista[asv.COM_LOGO]
    assert {arquivo.name for arquivo in pastas[0].iterdir()} == {
        "lista.json", f"{recusado['chave']}_recusado.jpg", f"{recusado['chave']}_anuncio.jpg"}
    # É o mesmo produto: ele volta do grupo e não passa de novo pela IA; o do logo não volta por aqui.
    assert tela.do_claude({"e_o_mesmo": [recusado["chave"], lista[asv.COM_LOGO]["chave"], "outra"],
                           "textos": {recusado["chave"]: {"frase": "Achei a bolsa"}}}) == (0, 0, 1, 0)
    assert [video["passos"].get("frase") for video in np.na_lista(np.NOS_GRUPOS)] == ["Achei a bolsa"]
    _com_os_grupos(Conta([]), grupos.conta, ate=lambda: len(pastas) == 2)
    assert pedidos == [("11", None), ("44", None), ("11", True)]
    assert [video["item"] for video in np.na_lista(np.BAIXADO)] == ["11"]
    # O recusado de antes de haver os quadros passa de novo pela IA, para eles chegarem.
    np.mudar(np.na_lista(np.BAIXADO)[0]["id_unico"], estado=np.FORA, porque=asv.OUTRO_PRODUTO)
    tela.do_claude({"de_novo": [recusado["chave"]]})
    assert [video["passos"]["confere"] for video in np.na_lista(np.NOS_GRUPOS)] == [False] and not np.pedido()["caso"]


def test_com_os_pontos_da_suspensao_a_duvida_da_ia_decide(base, monkeypatch):
    # 26/12/2026: com 8 pontos, o Claude trouxe de volta o tênis em que a IA viu a língua diferente da do anúncio. A Shopee o puniu 1 minuto
    # depois do post, e a conta ficou 7 dias sem postar.
    for item in ("11", "22", "44"):
        asv.registrar(_do_clone(item), "enviado", agora=AGORA - timedelta(days=15), item=item)
    np.pedir(tela.os_mandados(AGORA), segurar=True, agora=AGORA)
    chaves = {video["item"]: video for video in np.na_lista()}
    np.mudar(chaves["11"]["id_unico"], estado=np.FORA, porque=asv.OUTRO_PRODUTO, passos=dict(chaves["11"]["passos"], a_ia_viu="a seta"))
    # O 22 já tinha voltado pelo Claude; o 44, a IA conferiu sozinha, depois de recusar uma vez.
    np.mudar(chaves["22"]["id_unico"], estado=np.BAIXADO, passos=dict(chaves["22"]["passos"], a_ia_viu="a seta", confere=True))
    np.mudar(chaves["44"]["id_unico"], estado=np.BAIXADO, passos=dict(chaves["44"]["passos"], a_ia_viu="a cor", confere=False))
    monkeypatch.setattr(tela.apelacoes, "pontos_de_agora", lambda *_a, **_k: tela.apelacoes.PONTOS_DA_SUSPENSAO)
    todos = [chaves[item]["chave"] for item in ("11", "22", "44")]
    assert tela.do_claude({"e_o_mesmo": todos, "mandar": todos}) == (1, 0, 0, 0)
    assert [video["item"] for video in np.na_lista(np.LIBERADO)] == ["44"]
    assert {video["item"]: video["porque"] for video in np.na_lista(np.FORA)} == {"11": asv.OUTRO_PRODUTO, "22": asv.OUTRO_PRODUTO}
    # Com os pontos zerados, o Claude pode trazê-los de novo.
    monkeypatch.setattr(tela.apelacoes, "pontos_de_agora", lambda *_a, **_k: 0)
    tela.do_claude({"e_o_mesmo": todos})
    assert sorted(video["item"] for video in np.na_lista(np.NOS_GRUPOS)) == ["11", "22"]


def test_o_mandado_de_agora_em_diante_volta_sem_a_conversa(base, monkeypatch):
    # O banco guarda o arquivo do Telegram e os textos: nada é baixado, e a conta não precisa achar a mensagem.
    html, botoes = _passos("viral:clone_1", "11")
    produto = {"nome": ANUNCIOS["11"][0], "preco": 197.94, "comissao": 16.5, "item": "11", "imagem": "foto"}
    textos = asv.para_voltar({"titulo": "Tênis Casual 👟 #tenis", "comentario": "Que tênis bom!", "feito_por_ia": True}, [produto],
                             _link("11"), {produto["nome"]: "Tênis Macio 👟"}, narrado=True)
    assert textos["nomes"] == ["Tênis Macio 👟"] and "imagem" not in textos["produtos"][0]
    envio = {"tipo": asv.espera.DO_RAFAEL, "video_id": "viral:clone_1", "passos": html, "registro": {"item": "11"}, "para_voltar": textos}
    arquivo = os.path.join(os.path.dirname(np.PASTA), "pronto.mp4")
    with open(arquivo, "w", encoding="utf-8") as pronto:
        pronto.write("video 1")
    base.capas[1] = "a1"
    rodar(asv.entregar_o_envio(base.bot, 1, envio, arquivo, agora=AGORA - timedelta(days=9)))
    assert tela._pedir() == 1 and np.na_lista(np.ACHADO)[0]["passos"]["arquivo_tg"] == "tg1"
    rodar(tela.tarefa(AGORA))
    rodar(tela.tarefa(AGORA))
    assert [video for video, *_resto in base.bot.videos] == ["video 1", "tg1"]
    passos = base.bot.textos[-1][0]
    assert "Que tênis bom!" in passos and "Narração por voz de IA" in passos and "Te mandei este vídeo em 16/12" in passos
    # A 2ª versão troca o arquivo, e os textos ficam.
    rodar(asv.entregar_a_segunda_versao(base.bot, envio, arquivo, admin_id=1))
    guardado = asv.guardados_dos_mandados(["viral:clone_1", "outro"])
    assert guardado["viral:clone_1"]["arquivo_tg"] == "tg3" and guardado["viral:clone_1"]["titulo"] == "Tênis Casual 👟 #tenis"
