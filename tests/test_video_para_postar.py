"""O vídeo que o Claude fez e manda pronto para postar (video_para_postar.py): o link, os textos, os botões e o registro."""
import json
from datetime import datetime
from types import SimpleNamespace as N

import pytest
from cryptography.fernet import Fernet

import assistente_shopee_video as asv
import mudancas_rafael
import painel_video_do_produto
import video_para_postar as vpp
from conftest import consultar, rodar

AGORA = datetime(2026, 12, 26, 1, 5, tzinfo=vpp.fuso_horario)
VESTIDO = {"item": "77", "nome": "Vestido Feminino Longo Soltinho", "link": "https://shopee.com.br/product/9/77", "preco": 95.0,
           "comissao": 15.0, "valor": 14.25, "vendas": 1400, "nota": 4.7}
DADOS = {"video": "mudanca_vestido.mp4", "link": "https://shopee.com.br/product/9/77", "titulo": "Vestido longo soltinho #vestido",
         "comentario": "Da praia pro jantar!", "nome": "👗 Vestido longo com fenda", "porque": "ele paga bem.", "feito_por_ia": True}


@pytest.fixture
def base(monkeypatch, tmp_path):
    """A pasta dos vídeos com um dentro, a API e o bot de mentira."""
    feito = N(videos=[], mensagens=[], produto=dict(VESTIDO), arquivo=tmp_path / DADOS["video"], pedidos=[])
    feito.arquivo.write_bytes(b"video")

    async def pediu(dados):
        feito.pedidos.append(dados["link"] or (None, dados["nome"]))
        return feito.produto, "" if feito.produto else "aviso"

    async def medidas(_arquivo):
        return {"width": 1080, "height": 1920}

    class Bot:
        async def send_video(self, quem, video, **mais):
            feito.videos.append((quem, mais))
            return N(video=N(file_id="arquivo-do-telegram"))

        async def send_message(self, quem, texto, **mais):
            feito.mensagens.append((quem, texto, mais.get("reply_markup")))
    monkeypatch.setattr(mudancas_rafael, "PASTA_DOS_VIDEOS", str(tmp_path))
    monkeypatch.setattr(painel_video_do_produto, "o_que_o_claude_pediu", pediu)
    monkeypatch.setattr(vpp.videos, "para_o_telegram", medidas)
    monkeypatch.setattr(vpp.videos, "assinatura_do_video", lambda _arquivo: "11.7;a;b;c;d")
    monkeypatch.setattr(asv.visualizacoes, "marca_do_video", lambda _arquivo: "marca")
    feito.bot = Bot()
    return feito


def test_o_video_do_claude_vai_com_o_link_os_textos_e_os_botoes(base):
    """
    O Rafael teve de pedir o link e os textos de um vídeo que o Claude tinha mandado só para mostrar (25/12, 20h54, e 26/12, 0h34):
    ele chega como os do modo assistente, com o Postei ✅, e entra nas mesmas contas.
    """
    assert rodar(vpp.mandar(base.bot, 7, DADOS, agora=AGORA)) == vpp.MANDADO
    assert base.pedidos == [DADOS["link"]] and [quem for quem, _ in base.videos] == [7]
    (_, texto, teclado), = base.mensagens
    for trecho in (VESTIDO["link"], "R$ 95,00", "<code>Vestido longo soltinho #vestido</code>", "<code>👗 Vestido longo com fenda</code>",
                   "Da praia pro jantar!", "ligue o Rótulo de conteúdo gerado por IA", "Permitir a reutilização",
                   "Escolhi este produto: ele paga bem. Uns R$ 14,25 por venda", "feito pelo Claude para este produto"):
        assert trecho in texto
    rotulos = [botao.text for linha in teclado.inline_keyboard for botao in linha]
    assert "📋 Copiar o título" in rotulos and "💬 Copiar o comentário" in rotulos and asv.BOTAO_POSTEI in rotulos
    ident, item, estilo, assinatura, capa, arquivo_tg, passos = consultar(
        "SELECT id_unico, item, estilo, assinatura, capa, arquivo_tg, passos FROM shopee_video_enviados")
    assert (ident, item, estilo, assinatura, capa, arquivo_tg) == (
        "claude:20261226010500", "77", asv.EDICAO_DO_CLAUDE, "11.7;a;b;c;d", "marca", "arquivo-do-telegram")
    assert json.loads(passos)["titulo"] == DADOS["titulo"] and not base.arquivo.exists()


def test_o_video_com_meme_conta_num_estilo_a_parte(base):
    """Os memes do pack são medidos contra a edição do Claude sem eles (pedido do Rafael, 26/12, 0h49: "que com isso reverta em vendas")."""
    assert rodar(vpp.mandar(base.bot, 7, dict(DADOS, com_memes=True, abertura="palmilha", nota="É a amostra do Flow."), agora=AGORA)) == vpp.MANDADO
    assert consultar("SELECT estilo, cena FROM shopee_video_enviados") == (asv.EDICAO_DO_CLAUDE_COM_MEMES, "palmilha")
    assert "É a amostra do Flow." in base.mensagens[0][1]
    chave = asv.chave_do_envio("claude:20261226010500")
    assert asv.marcar_postado(chave, AGORA) == (asv.MARCADO, False)
    assert asv.postados_pelo_estilo() == [("2026-12-26", asv.EDICAO_DO_CLAUDE_COM_MEMES, ["77"])]


@pytest.mark.parametrize("mudou, motivo", [
    ({"video": "mudanca_outro.mp4"}, vpp.SEM_O_VIDEO), ({"video": "../banco_dados.db"}, vpp.SEM_O_VIDEO), ({"titulo": " "}, vpp.SEM_OS_TEXTOS),
    ({"nome": ""}, vpp.SEM_OS_TEXTOS), ({"titulo": "a" * 151}, vpp.FORA_DO_TAMANHO), ({"nome": "a" * 41}, vpp.FORA_DO_TAMANHO)])
def test_faltando_alguma_coisa_nada_vai(base, mudou, motivo):
    assert rodar(vpp.mandar(base.bot, 7, dict(DADOS, **mudou), agora=AGORA)) == motivo
    assert not base.videos and not base.mensagens and not base.pedidos and base.arquivo.exists()


def test_o_video_de_um_campeao_vai_so_com_o_comeco_do_nome_do_anuncio(base, monkeypatch):
    """Os vídeos dos campeões ficam prontos dias antes, e o link é o do anúncio que vale na hora de mandar: o servidor acha pelo nome."""
    import videos_dos_campeoes
    monkeypatch.undo()
    monkeypatch.setattr(videos_dos_campeoes, "campeoes", lambda: [{"id": "77", "nome": "Vestido  Feminino Longo Soltinho"}])
    monkeypatch.setattr(painel_video_do_produto.ofertas_exclusivas, "ler", lambda: {})

    async def link_do_item(item):
        return f"https://shopee.com.br/product/9/{item}"

    async def o_produto(link):
        return dict(VESTIDO, link=link), ""
    monkeypatch.setattr(painel_video_do_produto.api_shopee, "link_do_item", link_do_item)
    monkeypatch.setattr(painel_video_do_produto, "_o_produto", o_produto)
    pediu = painel_video_do_produto.o_que_o_claude_pediu
    assert rodar(pediu({"link": None, "nome": "vestido feminino longo"}))[0]["link"].endswith("/77")
    # Sem o link e sem o nome do anúncio, nenhum produto: o nome vazio começa todos os nomes.
    assert rodar(pediu({"link": None, "nome": ""})) == (None, painel_video_do_produto.SEM_O_LINK)


def test_o_nome_do_cartao_nunca_vira_o_do_anuncio(base):
    dados = {campo: valor for campo, valor in DADOS.items() if campo != "link"}
    assert rodar(vpp.mandar(base.bot, 7, dict(dados, anuncio="Vestido Feminino Longo"), agora=AGORA)) == vpp.MANDADO
    assert base.pedidos == [(None, "Vestido Feminino Longo")]


def test_sem_o_anuncio_o_video_fica_para_outra_vez(base):
    base.produto = None
    assert rodar(vpp.mandar(base.bot, 7, DADOS, agora=AGORA)) == vpp.SEM_O_PRODUTO
    assert not base.videos and base.arquivo.exists()


def test_o_log_do_avisar_diz_so_se_foi(base, monkeypatch, capsys):
    """O repositório e os logs do Actions são públicos: nem o link nem os textos aparecem, também quando a rede falha."""
    import registro_privado
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)
    respostas = [vpp.MANDADO, vpp.SEM_O_PRODUTO, TimeoutError("shopee.com.br/product/9/77")]

    async def pelo_bot(dados):
        assert dados["titulo"] == DADOS["titulo"]
        resposta = respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta
    monkeypatch.setattr(vpp, "_pelo_bot", pelo_bot)
    cifrado = Fernet(chave).encrypt(json.dumps(DADOS).encode()).decode()
    assert [vpp.main(["mandar", cifrado]) for _ in range(3)] == [0, 1, 1]
    assert capsys.readouterr().out.splitlines() == [
        f"✅ {vpp.MANDADO}", f"❌ Falhou: {vpp.SEM_O_PRODUTO}", "❌ Falhou: TimeoutError"]
    assert vpp.main(["mandar", "nada"]) == 1 and vpp.main([]) == 2
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE processo = ?", vpp.PROCESSO) == (3,)


def test_no_servidor_o_bot_abre_com_a_chave_do_env(base, monkeypatch, capsys):
    """O 1º vídeo de verdade (26/12, 1h25) parou antes de ir: a chave do bot no .env do servidor é a TELEGRAM_TOKEN."""
    import aiogram

    import registro_privado
    chaves, fechados = [], []

    class NoServidor(type(base.bot)):
        def __init__(self, token):
            chaves.append(token)
            self.session = N(close=self.fechar)

        async def fechar(self):
            fechados.append(True)
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)
    monkeypatch.setattr(aiogram, "Bot", NoServidor)
    monkeypatch.setenv("TELEGRAM_TOKEN", "1:de-mentira")
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    assert vpp.main(["mandar", Fernet(chave).encrypt(json.dumps(DADOS).encode()).decode()]) == 0
    assert chaves == ["1:de-mentira"] and fechados == [True] and len(base.videos) == len(base.mensagens) == 1
    assert capsys.readouterr().out.splitlines() == [f"✅ {vpp.MANDADO}"]
