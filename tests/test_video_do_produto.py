"""O vídeo de um produto que o Rafael escolhe pelo link (video_do_produto e painel_video_do_produto): a fila, o trabalho e o painel."""
import asyncio
import json
import os
from datetime import datetime, timedelta
from types import SimpleNamespace as N

import pytest

import assistente_shopee_video as asv
import comercial_da_foto
import painel_shopee_video as painel
import painel_video_do_produto as tela
import video_do_produto as vp
import videos_dos_campeoes
from conftest import consultar, rodar

AGORA = datetime(2026, 12, 25, 15, 0, tzinfo=vp.fuso_horario)
TENIS = {"item": "77", "nome": "Tênis de corrida", "link": "https://shopee.com.br/product/9/77", "imagem": "https://fotos/77.jpg",
         "valor": 12.5, "vendas": 1400, "nota": 4.9}
LINK = "https://s.shopee.com.br/abc"


@pytest.fixture
def base(bm, monkeypatch, tmp_path):
    """A busca nos grupos, o comercial, a API e o bot de mentira."""
    feito = N(achado=None, comercial=({"id": "pedido_comercial_1", "comercial": True}, comercial_da_foto.FEITO), procurados=[], feitos=[],
              mensagens=[], enviados=[], resultado=asv.MANDADO_NO_PRIVADO, produto=dict(TENIS, preco=125.0, comissao=10.0),
              destino=TENIS["link"])

    async def procurar(_client, produto, _agora):
        feito.procurados.append(produto["item"])
        if isinstance(feito.achado, Exception):
            raise feito.achado
        return feito.achado

    async def fazer(pedido, _agora):
        feito.feitos.append((pedido["item"], pedido["foto"]))
        return feito.comercial

    async def destino(_link):
        return feito.destino

    async def produtos(link):
        return ([feito.produto] if feito.produto else []), link

    async def enviar(_bot, admin, guardado, pedido, fonte=None):
        feito.enviados.append((admin, guardado["id"], pedido["item"], fonte))
        if isinstance(feito.resultado, Exception):
            raise feito.resultado
        return feito.resultado

    class Bot:
        async def send_message(self, quem, texto, **mais):
            feito.mensagens.append((quem, texto, mais.get("reply_markup")))

        async def download(self, _imagem, destination):
            with open(destination, "wb") as arquivo:
                arquivo.write(b"foto")
    monkeypatch.setattr(videos_dos_campeoes, "procurar_um", procurar)
    monkeypatch.setattr(videos_dos_campeoes, "guardados", lambda: [{"id": "pedido_1", "nome": "x"}, {"id": "pedido_comercial_1"}])
    monkeypatch.setattr(comercial_da_foto, "fazer_o_pedido", fazer)
    monkeypatch.setattr(comercial_da_foto, "minutos_do_ultimo", lambda: 7)
    monkeypatch.setattr(tela.api_shopee, "link_para_converter", destino)
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    monkeypatch.setattr(asv, "enviar_este", enviar)
    monkeypatch.setattr(tela, "bot_instance", Bot())
    monkeypatch.setattr(painel, "ADMIN_ID", bm.ADMIN_ID)
    monkeypatch.setattr(vp, "PASTA", str(tmp_path / "fotos"))
    return feito


def _registro():
    return consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid DESC", vp.PROCESSO)


# --- A fila e o trabalho ---

def test_primeiro_um_video_pronto_e_sem_nenhum_o_comercial(base):
    base.achado = {"id": "pedido_1"}
    vp.pedir(TENIS, agora=AGORA)
    assert rodar(vp.atender(None, AGORA)) is True and base.feitos == []
    (pedido,) = vp.pedidos(vp.PRONTO)
    assert pedido["video"] == "pedido_1" and pedido["jeito"] == vp.NOS_GRUPOS and _registro()[0] == vp.NOS_GRUPOS
    base.achado = None
    vp.pedir(dict(TENIS, item="78"), agora=AGORA)
    assert rodar(vp.atender(None, AGORA)) is True and base.procurados == ["77", "78"] and base.feitos == [("78", "")]
    assert vp.pedidos(vp.PRONTO)[1]["jeito"] == vp.COM_A_DO_ANUNCIO
    assert rodar(vp.atender(None, AGORA)) is False


def test_com_a_foto_dele_vai_direto_ao_comercial(base, tmp_path):
    foto = tmp_path / "dele.jpg"
    foto.write_bytes(b"x")
    vp.pedir(TENIS, str(foto), AGORA)
    rodar(vp.atender(None, AGORA))
    assert base.procurados == [] and base.feitos == [("77", str(foto))] and vp.pedidos()[0]["jeito"] == vp.COM_A_FOTO_DELE
    vp.tirar(vp.pedidos()[0]["id"])
    assert vp.pedidos() == [] and not foto.exists()


def test_o_que_nao_deu_diz_por_que_e_a_busca_que_cai_nao_segura_o_comercial(base, monkeypatch):
    base.achado, base.comercial = ConnectionError("caiu"), (None, comercial_da_foto.POR_CIMA)
    vp.pedir(TENIS, agora=AGORA)
    rodar(vp.atender(None, AGORA))
    (pedido,) = vp.pedidos(vp.NAO_DEU)
    assert pedido["porque"] == comercial_da_foto.POR_CIMA and base.feitos == [("77", "")]
    assert _registro() == (vp.NAO_DEU, f"{comercial_da_foto.POR_CIMA}; em 0 min")

    async def demora(*_a):
        await asyncio.sleep(5)
    monkeypatch.setattr(videos_dos_campeoes, "procurar_um", demora)
    monkeypatch.setattr(vp, "LIMITE_DA_BUSCA", 0.01)
    vp.pedir(dict(TENIS, item="78"), agora=AGORA)
    rodar(vp.atender(None, AGORA))
    assert consultar("SELECT detalhe FROM registro_processos WHERE processo = ? AND resultado = ? ORDER BY rowid DESC", vp.PROCESSO,
                     "a busca não terminou") == (vp.DEMOROU,)

    async def quebra(_pedido, _agora):
        raise OSError("disco")
    monkeypatch.setattr(comercial_da_foto, "fazer_o_pedido", quebra)
    vp.pedir(dict(TENIS, item="79"), agora=AGORA)
    rodar(vp.atender(None, AGORA))
    assert vp.pedidos(vp.NAO_DEU)[-1]["porque"] == "erro (OSError)"


def test_o_mesmo_produto_nao_fica_duas_vezes_e_o_reinicio_retoma(base, tmp_path):
    foto = tmp_path / "velha.jpg"
    foto.write_bytes(b"x")
    vp.pedir(TENIS, str(foto), AGORA)
    novo = vp.pedir(TENIS, agora=AGORA)
    assert [p["id"] for p in vp.pedidos()] == [novo["id"]] and not foto.exists()
    # O robô que reinicia no meio recomeça o pedido, e, na segunda queda, desiste e diz.
    vp.mudar(novo["id"], estado=vp.FAZENDO, vezes=1)
    vp.retomar(AGORA)
    assert vp.pedidos()[0]["estado"] == vp.NA_FILA
    vp.mudar(novo["id"], estado=vp.FAZENDO, vezes=vp.VEZES)
    vp.retomar(AGORA)
    assert (vp.pedidos()[0]["estado"], vp.pedidos()[0]["porque"]) == (vp.NAO_DEU, vp.REINICIOU)
    # O que não deu e ficou sem a outra foto sai depois da validade.
    vp.mudar(novo["id"], estado=vp.AVISADO)
    vp.retomar(AGORA + vp.VALIDADE - timedelta(minutes=1))
    assert len(vp.pedidos()) == 1
    vp.retomar(AGORA + vp.VALIDADE + timedelta(minutes=1))
    assert vp.pedidos() == [] and vp.mudar(novo["id"], estado=vp.NA_FILA) is None and vp.com_outra_foto(novo["id"], "x") is None


def test_a_estimativa_conta_os_da_frente(base):
    assert vp.minutos_estimados() == (7, 14) and vp.minutos_estimados(com_foto=True) == (None, 11)
    assert vp.minutos_estimados(na_frente=1) == (21, 28)


# --- O painel ---

def _pedir(Msg, est, texto, **campos):
    mensagem = Msg(texto)
    mensagem.caption = mensagem.photo = mensagem.document = mensagem.entities = mensagem.caption_entities = None
    for campo, valor in campos.items():
        setattr(mensagem, campo, valor)
    rodar(tela.receber_o_produto(mensagem, est))
    return mensagem.saidas


def test_o_rafael_manda_o_link_e_o_pedido_entra_na_fila(base, Msg, Est):
    est, aberta = Est(), Msg(painel.BOTAO_VIDEO_DE_UM_PRODUTO)
    rodar(tela.pedir_o_link(aberta, est))
    assert rodar(est.get_state()) == painel.ShopeeVideoFluxo.aguardando_produto_do_video.state
    assert "link do produto" in aberta.saidas[-1] and "comercial" in aberta.saidas[-1]
    assert painel.BOTAO_VIDEO_DE_UM_PRODUTO in [b.text for linha in painel.teclado_assistente(painel.ler_config()).keyboard for b in linha]
    assert "Vídeo de um Produto" in painel.texto_assistente(painel.ler_config())
    # Sem o link, ele é pedido; com ele, o que o anúncio paga e em quanto tempo o vídeo chega.
    assert _pedir(Msg, est, "tênis")[-1] == tela.SEM_O_LINK
    saidas = _pedir(Msg, est, f"faz deste {LINK} por favor")
    assert "Pedido anotado:</b> Tênis de corrida" in saidas[0] and "R$ 12,50 por venda, 1.400 vendidos, nota 4,9." in saidas[0]
    assert "em uns 7 min" in saidas[0] and "uns 14 min" in saidas[0] and "fraco" not in saidas[0] and "Modo Assistente" in saidas[1]
    (pedido,) = vp.pedidos(vp.NA_FILA)
    assert pedido["link"] == TENIS["link"] and pedido["valor"] == 12.5 and pedido["foto"] == ""
    assert rodar(est.get_state()) == painel.ShopeeVideoFluxo.menu_assistente.state


def test_a_foto_e_o_link_podem_vir_juntos_ou_separados(base, Msg, Est):
    est, foto = Est(estado=painel.ShopeeVideoFluxo.aguardando_produto_do_video), [N(file_id="a"), N(file_id="b")]
    assert _pedir(Msg, est, None, photo=foto)[-1] == "📷 Guardei a foto. " + tela.SEM_O_LINK
    saidas = _pedir(Msg, est, LINK)
    assert "comercial com a foto que você mandou, e ele chega em uns 11 min" in saidas[0]
    (pedido,) = vp.pedidos()
    assert os.path.exists(pedido["foto"])
    # Na legenda, também com o link escondido num texto; a imagem mandada como arquivo vale, e outro arquivo, não.
    escondido = [N(type="text_link", url=LINK)]
    _pedir(Msg, est, None, photo=foto, caption="este", caption_entities=escondido)
    assert vp.pedidos()[0]["foto"] != "" and len(vp.pedidos()) == 1
    _pedir(Msg, est, None, document=N(mime_type="image/png"), caption=LINK)
    assert vp.pedidos()[0]["foto"].endswith(".jpg")
    est.dados.clear()
    _pedir(Msg, est, None, document=N(mime_type="application/pdf"), caption=LINK)
    assert vp.pedidos()[0]["foto"] == ""


def test_o_link_que_nao_e_de_um_produto_e_o_anuncio_fraco(base, Msg, Est):
    est = Est(estado=painel.ShopeeVideoFluxo.aguardando_produto_do_video)
    base.destino = "https://sv.shopee.com.br/share-video/abc"
    assert _pedir(Msg, est, LINK)[-1] == tela.LINK_DE_VIDEO and vp.pedidos() == []
    base.destino, base.produto = TENIS["link"], None
    assert _pedir(Msg, est, LINK)[-1] == tela.SEM_OS_DADOS and vp.pedidos() == []
    # O anúncio fraco é avisado, e o pedido entra assim mesmo: quem escolheu foi ele.
    base.produto = dict(TENIS, preco=15.0, comissao=10.0, vendas=12, nota=4.1)
    saida = _pedir(Msg, est, LINK)[0]
    assert "anúncio é fraco (nota 4,1, 12 vendidos, só R$ 1,50 por venda)" in saida and len(vp.pedidos()) == 1


def test_o_que_ficou_pronto_vai_ao_privado_um_de_cada_vez(base, monkeypatch):
    base.achado = {"id": "pedido_1"}
    vp.pedir(TENIS, agora=AGORA)
    rodar(vp.atender(None, AGORA))

    async def com_outro_no_meio():
        async with painel._envio:
            await tela.tarefa()
    rodar(com_outro_no_meio())
    assert base.enviados == [] and len(vp.pedidos(vp.PRONTO)) == 1
    rodar(tela.tarefa())
    assert base.enviados == [(painel.ADMIN_ID, "pedido_1", "77", painel.ler_config()["fonte"])]
    assert vp.pedidos() == [] and base.mensagens == []
    # O que não foi, o erro e o arquivo que sumiu são ditos a ele.
    for base.resultado, trecho in ((asv.SEM_EDICAO, asv.SEM_EDICAO), (RuntimeError("x"), "deu erro ao preparar (RuntimeError)")):
        vp.pedir(TENIS, agora=AGORA)
        rodar(vp.atender(None, AGORA))
        rodar(tela.tarefa())
        assert trecho in base.mensagens[-1][1] and vp.pedidos() == []
    monkeypatch.setattr(videos_dos_campeoes, "guardados", lambda: [])
    vp.pedir(TENIS, agora=AGORA)
    rodar(vp.atender(None, AGORA))
    rodar(tela.tarefa())
    assert "não está mais no servidor" in base.mensagens[-1][1]


def test_o_pedido_que_nao_deu_aceita_outra_foto(base, Msg, Est):
    base.comercial = (None, comercial_da_foto.NAO_SO_O_PRODUTO)
    vp.pedir(TENIS, agora=AGORA)
    rodar(vp.atender(None, AGORA))
    rodar(tela.tarefa())
    quem, texto, botoes = base.mensagens[0]
    assert quem == painel.ADMIN_ID and "Não achei um vídeo dele nos grupos" in texto and comercial_da_foto.NAO_SO_O_PRODUTO in texto
    rodar(tela.tarefa())
    assert len(base.mensagens) == 1                     # dito uma vez só
    botao, est, respondidos = botoes.inline_keyboard[0][0], Est(), []

    async def responder():
        respondidos.append(1)
    toque = N(from_user=N(id=5), data=botao.callback_data, answer=responder, message=Msg(""))
    rodar(tela.pedir_outra_foto(toque, est))
    assert est.estado is None                           # outra pessoa tocando não muda nada
    toque.from_user.id = painel.ADMIN_ID
    rodar(tela.pedir_outra_foto(toque, est))
    assert rodar(est.get_state()) == painel.ShopeeVideoFluxo.aguardando_foto_do_video.state

    def mandar(**campos):
        mensagem = Msg(None)
        mensagem.photo = mensagem.document = mensagem.caption = None
        for campo, valor in campos.items():
            setattr(mensagem, campo, valor)
        rodar(tela.receber_a_foto(mensagem, est))
        return mensagem.saidas
    assert "Preciso da foto" in mandar()[-1]
    assert "chega em uns 11 min" in mandar(photo=[N(file_id="a")])[0]
    (pedido,) = vp.pedidos(vp.NA_FILA)
    assert os.path.exists(pedido["foto"]) and pedido["vezes"] == 0
    # O pedido que já saiu da lista guarda a foto e pede o link.
    vp.tirar(pedido["id"])
    assert "já saiu da lista" in mandar(photo=[N(file_id="a")])[-1]
    assert rodar(est.get_state()) == painel.ShopeeVideoFluxo.aguardando_produto_do_video.state and est.dados["foto_do_pedido"]


# --- O produto que o Claude escolhe (avisar.yml) ---

def test_o_claude_poe_um_produto_na_fila_e_so_o_que_deu_certo_aparece(base, monkeypatch, capsys):
    from cryptography.fernet import Fernet

    import registro_privado
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)

    def pedir(**dados):
        saida = tela.main(["pedir", Fernet(chave).encrypt(json.dumps(dados).encode()).decode()])
        return saida, capsys.readouterr().out
    porque = "foi o que mais vendeu na semana, e não há vídeo <novo> dele."
    codigo, texto = pedir(link=LINK, porque=porque)
    # O registro do GitHub é público: nem o nome, nem o link, nem o porquê saem na tela.
    assert codigo == 0 and "Pedido na fila; antes dele, 0" in texto and "Tênis" not in texto and "mais vendeu" not in texto
    (pedido,) = vp.pedidos(vp.NA_FILA)
    assert pedido["item"] == "77" and pedido["valor"] == 12.5 and pedido["do_claude"] == porque.rstrip(".")
    rodar(vp.atender(None, AGORA))
    rodar(tela.tarefa())
    assert base.enviados == [(painel.ADMIN_ID, "pedido_comercial_1", "77", painel.ler_config()["fonte"])]
    # O que não deu sai da fila sem mensagem: ele não pediu. Nem o comercial que não saiu, nem o que ficou pronto e não foi.
    for base.comercial, base.resultado in ((base.comercial, asv.SEM_EDICAO), ((None, comercial_da_foto.NAO_SO_O_PRODUTO), "")):
        pedir(link=LINK)
        assert vp.pedidos(vp.NA_FILA)[0]["do_claude"] == "ele paga bem"
        rodar(vp.atender(None, AGORA))
        rodar(tela.tarefa())
        assert vp.pedidos() == [] and base.mensagens == []
    base.destino = "https://sv.shopee.com.br/share-video/abc"
    assert pedir(link=LINK) == (1, "❌ Falhou: o link é de um vídeo\n")
    # O produto das Ofertas Exclusivas e o que mais vendeu saem pelo começo do nome, o que o olhar do Claude mostra.
    base.destino, links = TENIS["link"], []
    monkeypatch.setattr(tela.ofertas_exclusivas, "ler", lambda: {"produtos": [{"id": "5", "nome": "Farol  de Bicicleta USB", "link": LINK}]})
    monkeypatch.setattr(videos_dos_campeoes, "campeoes", lambda: [{"id": "6", "nome": "Chinelo leve"}, {"id": "7", "nome": "Sumido"}])

    async def link_do_item(item):
        links.append(item)
        return LINK if item == "6" else None
    monkeypatch.setattr(tela.api_shopee, "link_do_item", link_do_item)
    assert pedir(nome="farol de bicicleta")[0] == pedir(nome="Chinelo")[0] == 0 and links == ["6"]
    assert pedir(nome="Sumido")[0] == 1 and "nenhum produto guardado" in pedir(nome="Outro")[1]
    vp.tirar(vp.pedidos()[0]["id"])
    base.produto = None
    assert pedir(link=LINK)[0] == 1 and pedir(porque="x")[0] == 1 and tela.main(["pedir", "abc"]) == 1 and tela.main([]) == 2
    assert vp.pedidos() == []
