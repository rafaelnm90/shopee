"""downloader_bot: vídeo da Shopee Vídeo que a Shopee não deixa baixar explica e ensina a salvar pelo app; a conferência semanal do bloqueio."""

import asyncio
from datetime import datetime

import aiohttp
import pytest

import downloader_bot as dl
from conftest import inserir, rodar

UNIVERSAL = ("https://shopee.com.br/universal-link?redir=https%3A%2F%2Fsv.shopee.com.br%2Fshare-video%2FAAAAcopos"
             "%3D%3D%3FfromSource%3Dcopy_link&fromShareLink=share-marker")
# A página da Shopee Vídeo como ela vem hoje: só o postId e o perfil, sem o vídeo.
PAGINA_SEM_VIDEO = ('<html><script id="__NEXT_DATA__" type="application/json">'
                    '{"props": {"pageProps": {"userDetail": {"nome": "x"}}}, "query": {"postId": "AAAAcopos"}}'
                    '</script></html>')


class Resposta:
    def __init__(self, url, html):
        self.url, self.html, self.status = url, html, 200

    async def text(self):
        return self.html

    async def __aenter__(self):
        return self

    async def __aexit__(self, *erro):
        return False


class Sessao:
    """O aiohttp de mentira: o link curto leva ao destino dado; toda página vem sem vídeo."""
    destino = UNIVERSAL

    def __init__(self, *args, **kwargs):
        pass

    def get(self, url, **kwargs):
        return Resposta(self.destino if "shp.ee" in url else url, PAGINA_SEM_VIDEO)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *erro):
        return False


@pytest.fixture
def shopee(monkeypatch):
    monkeypatch.setattr(aiohttp, "ClientSession", Sessao)
    return Sessao


@pytest.mark.parametrize("destino", [UNIVERSAL, "https://sv.shopee.com.br/share-video/AAAAcopos"])
def test_video_da_shopee_sem_o_arquivo_diz_que_a_shopee_bloqueou(shopee, destino, tmp_path):
    # Vídeo do Rafael (23/10): o link curto dos copos dizia "não achei nenhum arquivo ...
    # talvez o link seja de produto", e a Shopee é que não deixa mais baixar.
    shopee.destino = destino
    caminho, erro = rodar(dl.baixar_video_shopee("https://br.shp.ee/abc123", str(tmp_path)))
    assert caminho is None and erro == dl.ERRO_SHOPEE_BLOQUEOU


def test_pagina_de_produto_sem_video_continua_com_a_mensagem_de_antes(shopee, tmp_path):
    shopee.destino = "https://shopee.com.br/Copo-Termico-i.123.456"
    caminho, erro = rodar(dl.baixar_video_shopee("https://br.shp.ee/abc123", str(tmp_path)))
    assert caminho is None and "Talvez o link seja de produto" in erro


def test_mensagem_ensina_a_salvar_pelo_app_so_no_bloqueio_da_shopee():
    texto = dl.texto_do_erro("@ana", dl.ERRO_SHOPEE_BLOQUEOU)
    assert texto.startswith("❌ @ana, não deu certo: <b>a Shopee está bloqueando downloads automáticos")
    assert "Compartilhar" in texto and "Salvar" in texto and "Confira se o link" not in texto
    outro = dl.texto_do_erro("@ana", "o vídeo passa de 48 MB")
    assert "Confira se o link está certo" in outro and "Compartilhar" not in outro


def test_eh_video_da_shopee():
    assert dl.eh_video_da_shopee("https://sv.shopee.com.br/share-video/AAAA")
    assert dl.eh_video_da_shopee("https://shopee.com.br/share-video/AAAA?x=1")
    assert not dl.eh_video_da_shopee("https://shopee.com.br/produto-i.1.2")
    assert not dl.eh_video_da_shopee(None)


def test_link_curto_da_shopee_video_que_nao_redireciona_tambem_ensina_a_salvar(monkeypatch, tmp_path):
    # Vídeo do Rafael (23/10, 09:00): no servidor, br.shp.ee responde 200 com uma página que
    # só redireciona por script; o Baixador nunca chegava ao vídeo e dizia "talvez o link
    # seja de produto".
    class SemRedirecionar(Sessao):
        def get(self, url, **kwargs):
            return Resposta(url, "<html><script>var ULS = {};</script></html>")

    monkeypatch.setattr(aiohttp, "ClientSession", SemRedirecionar)
    caminho, erro = rodar(dl.baixar_video_shopee("https://br.shp.ee/03xe6k5k?fromSource=copy_link", str(tmp_path)))
    assert caminho is None and erro == dl.ERRO_SHOPEE_BLOQUEOU
    assert dl.eh_link_curto_de_video("https://br.shp.ee/x") and not dl.eh_link_curto_de_video("https://s.shopee.com.br/x")


# --- Conferência semanal do bloqueio (pedido do Rafael em 23/10) ---

VIDEO = "https://sv.shopee.com.br/share-video/AAAAcopos"


@pytest.fixture
def avisos(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    enviados = []
    import avisar_rafael
    monkeypatch.setattr(avisar_rafael, "mandar_texto", lambda texto: enviados.append(texto) or True)
    return enviados


def test_cada_tentativa_anota_a_situacao_e_so_a_mudanca_vira_aviso(avisos):
    manha, tarde = datetime(2026, 10, 23, 9, 0), datetime(2026, 10, 23, 15, 0)
    assert dl.registrar_tentativa_shopee(VIDEO, dl.ERRO_SHOPEE_BLOQUEOU, manha) is None   # 1ª anotação
    assert dl.registrar_tentativa_shopee(VIDEO, dl.ERRO_SHOPEE_BLOQUEOU, manha) is None
    # Link de produto e os outros erros não dizem nada sobre o bloqueio.
    assert dl.registrar_tentativa_shopee("https://shopee.com.br/x-i.1.2", None, tarde) is None
    assert dl.registrar_tentativa_shopee(VIDEO, "a Shopee demorou demais para responder", tarde) is None
    assert dl.registrar_tentativa_shopee(VIDEO, None, tarde) == "liberado"
    estado = dl.db.ler_config(dl.CHAVE_CONFERENCIA)
    assert estado["situacao"] == "liberado" and estado["desde"] == "2026-10-23 15:00:00"
    assert (estado["bloqueados_hoje"], estado["baixados_hoje"]) == (2, 1) and estado["ultimo_link"] == VIDEO
    # Dia novo zera as contagens do dia.
    dl.registrar_tentativa_shopee(VIDEO, None, datetime(2026, 10, 24, 8, 0))
    assert (dl.db.ler_config(dl.CHAVE_CONFERENCIA)["bloqueados_hoje"],
            dl.db.ler_config(dl.CHAVE_CONFERENCIA)["baixados_hoje"]) == (0, 1)


def test_conferencia_semanal_baixa_o_ultimo_video_do_jeito_normal_e_avisa_quando_libera(monkeypatch, avisos):
    assert rodar(dl.conferir_shopee_video()) == "nenhum vídeo da Shopee Vídeo pedido ainda"
    dl.registrar_tentativa_shopee(VIDEO, dl.ERRO_SHOPEE_BLOQUEOU, datetime(2026, 10, 23, 9, 0))
    monkeypatch.setattr(dl, "PASTA_TEMP_DOWNLOAD", ".")
    pedidos = []

    async def baixar(link, pasta):
        pedidos.append(link)
        return "video.mp4", None

    monkeypatch.setattr(dl, "baixar_video_shopee", baixar)
    assert rodar(dl.conferir_shopee_video(datetime(2026, 10, 24, 7, 17))) == "baixou"
    assert pedidos == [VIDEO] and avisos == [dl.AVISO_DA_MUDANCA["liberado"]]
    estado = dl.db.ler_config(dl.CHAVE_CONFERENCIA)
    assert estado["ultima_conferencia_em"] == "2026-10-24 07:17:00" and estado["ultima_conferencia"] == "baixou"

    async def bloqueado(link, pasta):
        return None, dl.ERRO_SHOPEE_BLOQUEOU

    monkeypatch.setattr(dl, "baixar_video_shopee", bloqueado)
    assert rodar(dl.conferir_shopee_video(datetime(2026, 10, 25, 7, 17))) == "bloqueado"
    assert avisos[-1] == dl.AVISO_DA_MUDANCA["bloqueado"]


def test_conferencia_roda_toda_segunda_as_7h17_e_nao_todo_dia():
    # O Rafael pediu (23/10) a conferência toda semana, não todo dia. 23/10/2026 é sexta.
    assert dl.segundos_ate_a_conferencia(datetime(2026, 10, 23, 7, 0)) == 3 * 86400 + 17 * 60
    assert dl.segundos_ate_a_conferencia(datetime(2026, 10, 26, 7, 0)) == 17 * 60
    assert dl.segundos_ate_a_conferencia(datetime(2026, 10, 26, 7, 17)) == 7 * 86400


def test_o_painel_so_diz_que_a_shopee_funciona_quando_ela_funciona(monkeypatch):
    # 22/12/2026: dois meses depois do bloqueio, o painel do tópico ainda punha a Shopee entre as que funcionam.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.delenv("APIFY_TOKEN", raising=False)
    agora = datetime(2026, 12, 22, 20, 0)
    funcionam = lambda: dl.texto_do_painel(agora).split("Plataformas que funcionam:")[1].split("\n\n")[0]
    assert "Shopee" in funcionam() and "bloqueou" not in dl.texto_do_painel(agora)      # ainda sem nenhuma situação
    dl.db.salvar_config(dl.CHAVE_CONFERENCIA, {"situacao": "bloqueado"})
    assert "Shopee" not in funcionam() and "TikTok" in funcionam()
    assert "a Shopee bloqueou o download" in dl.texto_do_painel(agora) and "{" not in dl.texto_do_painel(agora)
    # Pela Apify, com a chave e o crédito do mês, volta a funcionar; sem o crédito, não.
    monkeypatch.setattr(dl.servico_apify, "chave_apify", lambda: "chave")
    assert "Shopee" in funcionam()
    dl.db.salvar_config(dl.CHAVE_CONFERENCIA, {"situacao": "bloqueado", "apify_sem_credito_em": "2026-12-22 19:00:00"})
    assert "Shopee" not in funcionam()
    dl.db.salvar_config(dl.CHAVE_CONFERENCIA, {"situacao": "liberado"})
    assert "Shopee" in funcionam()


def test_quando_o_bloqueio_muda_o_painel_desce_com_o_texto_certo(monkeypatch):
    import avisar_rafael
    descidas, avisos = [], []
    monkeypatch.setattr(dl, "agendar_painel", lambda: descidas.append(1))
    monkeypatch.setattr(avisar_rafael, "mandar_texto", lambda texto: avisos.append(texto))
    rodar(dl.avisar_mudanca_shopee("liberado"))
    assert descidas == [1] and avisos == [dl.AVISO_DA_MUDANCA["liberado"]]


def test_o_painel_muda_sozinho_com_a_chave_que_chega_pelo_bot(monkeypatch):
    # A chave da Apify é guardada pelo bot_mestre, em outro processo: o Baixador percebe pela conferência do painel.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.delenv("APIFY_TOKEN", raising=False)
    dl.db.salvar_config(dl.CHAVE_CONFERENCIA, {"situacao": "bloqueado"})
    descidas, voltas = [], []
    monkeypatch.setattr(dl, "agendar_painel", lambda: descidas.append(len(voltas)))

    async def dormir(segundos):
        voltas.append(segundos)
        if len(voltas) == 3:
            import servico_apify
            servico_apify.guardar_a_chave("chave-nova")
        if len(voltas) == 5:
            raise asyncio.CancelledError
    monkeypatch.setattr(dl.asyncio, "sleep", dormir)
    monkeypatch.setattr(dl, "_painel_no_ar", dl.texto_do_painel())
    with pytest.raises(asyncio.CancelledError):
        rodar(dl.painel_certo_loop())
    # Nas duas primeiras voltas, o painel está certo; com a chave, ele desce com o texto novo.
    assert descidas == [3, 4] and voltas[0] == dl.CONFERIR_O_PAINEL_SEG
