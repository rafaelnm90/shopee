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
        with open(video.path, encoding="utf-8") as arquivo:
            self.videos.append((arquivo.read(), caption, mais.get("disable_notification")))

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
    _mandado("viral:tenis", "11", 9, conversa, 20)
    _mandado("viral:mochila", "44", 8, conversa, 30)
    monkeypatch.setattr(tela.casos_robo, "guardar", lambda *_a, **_k: str(caso))
    monkeypatch.setattr(tela.videos, "duracao", lambda _arquivo: 20)
    monkeypatch.setattr(tela.videos, "folhas_do_video_inteiro", lambda _arquivo, prefixo, **_k: [prefixo + "_1.jpg"])
    conta = Conta(conversa)
    np.pedir(tela.os_mandados(AGORA), segurar=True, agora=AGORA)
    for _ in range(8):
        rodar(np.achar_na_conversa(conta))
        rodar(np.baixar(conta))
        rodar(tela.tarefa(AGORA))
    lista = json.loads((caso / "lista.json").read_text(encoding="utf-8"))
    assert [video["id"] for video in lista] == ["viral:tenis", "viral:joias", "viral:mochila"] and base.bot.videos == []
    assert np.pedido()["caso"] and "🔁 Te mandei" in lista[0]["mensagem"] and lista[0]["folhas"]
    tenis, _joias, mochila = (video["chave"] for video in lista)
    assert tela.do_claude({"mandar": [tenis], "de_lado": {mochila: "texto cortado"}, "textos": {tenis: {"titulo": "Tênis novo 👟"}}}
                          ) == (1, 1, 1)
    rodar(tela.tarefa(AGORA))
    rodar(tela.tarefa(AGORA))
    assert [video for video, *_ in base.bot.videos] == ["video 20"] and "Tênis novo 👟" in base.bot.textos[1][0] and np.pedido()
    # O que ele refez vai no lugar do que estava na conversa.
    monkeypatch.setattr(tela.mudancas_rafael, "PASTA_DOS_VIDEOS", str(tmp_path))
    (tmp_path / "mudanca_joias.mp4").write_text("video 77", encoding="utf-8")
    joias = lista[1]["chave"]
    assert tela.do_claude({"mandar": "todos", "refeitos": {joias: "mudanca_joias.mp4", tenis: "mudanca_joias.mp4"}}) == (1, 0, 0)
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
