"""Espião e canal Viral: retentativa da IA, trava de silêncio, intercalação e alerta."""
import os
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from conftest import consultar, rodar

FMT = "%Y-%m-%d %H:%M:%S"


@pytest.fixture
def espiao(bm, monkeypatch):
    """Destino configurado, janela de 24 h e Telegram/IA falsos."""
    d = bm.ler_alvos_espiao()
    d.update({"canal_destino": "-100999", "inicio": 0, "fim": 24})
    bm.salvar_alvos_espiao(d)
    estado = SimpleNamespace(enviados=[], chamadas_ia=0, tocaram=[])

    async def send_video(chat_id=None, video=None, caption=None, parse_mode=None, disable_notification=None):
        estado.enviados.append(caption)
        estado.tocaram.append(not disable_notification)
        return SimpleNamespace(message_id=9)

    async def sem_produto(link):
        return [], link

    async def ia(*a, **k):
        estado.chamadas_ia += 1
        return None

    async def converter(link, *a, **k):
        return link + "?afiliado"

    async def sem_espera(*a, **k):
        pass
    monkeypatch.setattr(bm.bot, "send_video", send_video)
    monkeypatch.setattr(bm, "analisar_video_gemini", ia)
    monkeypatch.setattr(bm, "converter_link_shopee", converter)
    monkeypatch.setattr(bm.asyncio, "sleep", sem_espera)
    monkeypatch.setattr(bm.conferencia_espiao.assistente_shopee_video, "produtos_do_link", sem_produto)
    return estado


def item_da_fila(bm, id_):
    return next(x for x in bm.ler_fila_clonagem()["fila"] if x["id"] == id_)


def test_retentativa_da_ia_marca_o_clone_certo(bm, espiao):
    agora = datetime.now(bm.fuso_horario)
    vencido = (agora - timedelta(minutes=5)).strftime(FMT)
    open("temp/b.mp4", "wb").write(b"v")
    # A saiu hoje: postado num dia anterior, a faxina da fila o tiraria (à 00:00 "5 min atrás" é ontem).
    bm.salvar_fila_clonagem({"fila": [
        {"id": "A", "processado": True, "data_postagem": agora.strftime("%Y-%m-%d"), "horario_disparo": vencido,
         "caminho_video": "x", "link_original": "l", "data_captura": vencido},
        {"id": "B", "processado": False, "horario_disparo": vencido, "caminho_video": "temp/b.mp4",
         "link_original": "https://s.shopee.com.br/b", "data_captura": vencido},
    ]})
    for _ in range(4):
        rodar(bm.processar_fila_espiao())
    assert espiao.chamadas_ia == 1
    assert item_da_fila(bm, "B")["tentativas_ia"] == 1 and "tentativas_ia" not in item_da_fila(bm, "A")

    for _ in range(3):                                    # três janelas de 30 min
        dados = bm.ler_fila_clonagem()
        for x in dados["fila"]:
            if x["id"] == "B" and not x.get("processado"):
                x["horario_disparo"] = vencido
        bm.salvar_fila_clonagem(dados)
        rodar(bm.processar_fila_espiao())
    assert item_da_fila(bm, "B")["processado"] is True
    assert espiao.enviados[-1] == "https://s.shopee.com.br/b?afiliado"


@pytest.mark.parametrize("erro", ["TelegramNetworkError", "TelegramServerError"])
def test_clone_que_falha_por_rede_volta_para_a_fila(bm, espiao, monkeypatch, erro):
    # 28/10, deploy das 20:12: o aiogram fecha a conexão do bot ao desligar, o envio do clone
    # caiu com TelegramNetworkError, e o clone ficou como processado sem ter saído. Em 31/12, às
    # 22:13, foi igual com o erro do próprio servidor do Telegram (5xx).
    from aiogram import exceptions
    agora = datetime.now(bm.fuso_horario)
    vencido = (agora - timedelta(minutes=5)).strftime(FMT)
    open("temp/d.mp4", "wb").write(b"v")
    bm.salvar_fila_clonagem({"fila": [
        {"id": "D", "processado": False, "horario_disparo": vencido, "caminho_video": "temp/d.mp4",
         "link_original": "https://s.shopee.com.br/d", "legenda_ia": "Produto\n#Casa", "data_captura": vencido}]})

    async def sem_rede(**k):
        raise getattr(exceptions, erro)(method=None, message="Connector is closed.")

    monkeypatch.setattr(bm.bot, "send_video", sem_rede)
    rodar(bm.processar_fila_espiao())
    item = item_da_fila(bm, "D")
    assert not item["processado"] and item["falhas_de_rede"] == 1 and item["horario_disparo"] > vencido
    assert os.path.exists("temp/d.mp4")

    def de_novo():
        dados = bm.ler_fila_clonagem()
        dados["fila"][0]["horario_disparo"] = vencido
        bm.salvar_fila_clonagem(dados)
        rodar(bm.processar_fila_espiao())

    # 20/11, de madrugada: a rede até o Telegram ficou fora mais de meia hora, e 2 clones se
    # perderam na 3ª falha. O clone espera a rede por até 1 h, de 10 em 10 min.
    for _ in range(2):
        de_novo()
    item = item_da_fila(bm, "D")
    assert not item["processado"] and item["falhas_de_rede"] == 3
    assert (bm.MAX_FALHAS_DE_REDE_DO_CLONE - 1) * bm.ESPERA_DA_REDE_DO_CLONE_MIN >= 60
    # Na última falha de rede, fica de lado como as outras falhas.
    for _ in range(bm.MAX_FALHAS_DE_REDE_DO_CLONE - 3):
        de_novo()
    assert item_da_fila(bm, "D")["processado"] is True


@pytest.mark.parametrize("a_conta_demora, erro", [(False, "TelegramNetworkError"), (True, "TelegramNetworkError"),
                                                  (False, "TelegramServerError"), (True, "TelegramServerError")])
def test_clone_que_chegou_ao_canal_quando_a_rede_caiu_nao_sai_duas_vezes(bm, espiao, monkeypatch, a_conta_demora, erro):
    # 16, 18 e 25/12/2026: a rede caiu depois de o Telegram receber o vídeo, e a nova tentativa o mandava outra vez.
    from aiogram import exceptions
    vencido = (datetime.now(bm.fuso_horario) - timedelta(minutes=5)).strftime(FMT)
    open("temp/d.mp4", "wb").write(b"v")
    bm.salvar_fila_clonagem({"fila": [
        {"id": "D", "processado": False, "horario_disparo": vencido, "caminho_video": "temp/d.mp4",
         "link_original": "https://s.shopee.com.br/d", "legenda_ia": "Produto\n#Casa", "data_captura": vencido}]})
    envios, procurados = [], []

    async def cai_no_fim(caption=None, **_k):
        envios.append(caption)
        raise getattr(exceptions, erro)(method=None, message="Request timeout error")

    async def procurar(chat, texto, desde, topico=None, na_faxina=False, limite=None):
        procurados.append((chat, texto, topico, na_faxina))
        return None if a_conta_demora and len(procurados) == 1 else 555
    monkeypatch.setattr(bm.bot, "send_video", cai_no_fim)
    monkeypatch.setattr(bm.chegou_ao_canal, "procurar", procurar)
    rodar(bm.processar_fila_espiao())
    if a_conta_demora:
        # A conta não respondeu a tempo: o clone volta para a fila, e, antes de o mandar de novo, o bot pergunta outra vez.
        item = item_da_fila(bm, "D")
        assert not item["processado"] and item["mandado"]["texto"] == envios[0]
        dados = bm.ler_fila_clonagem()
        dados["fila"][0]["horario_disparo"] = vencido
        bm.salvar_fila_clonagem(dados)
        rodar(bm.processar_fila_espiao())
    item = item_da_fila(bm, "D")
    assert len(envios) == 1 and item["processado"] is True and item["msg_postada_id"] == 555 and "mandado" not in item
    assert set(procurados) == {("-100999", envios[0], None, False)}
    assert not os.path.exists("temp/d.mp4")


def test_clone_acima_do_limite_do_telegram_fica_de_lado_na_hora(bm, espiao, monkeypatch):
    # Checkup de 27/11: um clone acima do limite da Bot API (TelegramEntityTooLarge, que o aiogram põe entre os
    # erros de rede) foi mandado 7 vezes, de 10 em 10 min, como se a rede tivesse caído. Ele nunca passa: fica de
    # lado na 1ª vez, como as outras falhas.
    from aiogram.exceptions import TelegramEntityTooLarge
    agora = datetime.now(bm.fuso_horario)
    vencido = (agora - timedelta(minutes=5)).strftime(FMT)
    open("temp/g.mp4", "wb").write(b"v")
    bm.salvar_fila_clonagem({"fila": [
        {"id": "G", "processado": False, "horario_disparo": vencido, "caminho_video": "temp/g.mp4",
         "link_original": "https://s.shopee.com.br/g", "legenda_ia": "Produto\n#Casa", "data_captura": vencido}]})
    envios = []

    async def grande_demais(**k):
        envios.append(1)
        raise TelegramEntityTooLarge(method=None, message="Request Entity Too Large")

    monkeypatch.setattr(bm.bot, "send_video", grande_demais)
    rodar(bm.processar_fila_espiao())
    item = item_da_fila(bm, "G")
    assert item["processado"] is True and not item.get("falhas_de_rede") and len(envios) == 1
    assert bm.falha_de_rede(TelegramEntityTooLarge(method=None, message="x")) is False
    # Não é erro do código: fica no registro como de fora, sem o "falhou".
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = 'postagem Viral'") == (
        "de fora - acima do limite do Telegram", None)


def test_clone_acima_de_50_mb_fica_de_fora_antes_da_ia(bm, espiao, monkeypatch):
    # Checkup de 27/11: o clone acima do teto da Bot API foi analisado pela IA e mandado ao Telegram, que o recusou
    # ("Falha ao postar clone"). O arquivo acima dos LIMITE_UPLOAD_BOT_MB fica de fora antes da IA e do envio, como
    # na fila do Público.
    agora = datetime.now(bm.fuso_horario)
    vencido = (agora - timedelta(minutes=5)).strftime(FMT)
    open("temp/h.mp4", "wb").write(b"v" * 2048)
    bm.salvar_fila_clonagem({"fila": [
        {"id": "H", "processado": False, "horario_disparo": vencido, "caminho_video": "temp/h.mp4",
         "link_original": "https://s.shopee.com.br/h", "data_captura": vencido}]})
    monkeypatch.setattr(bm, "LIMITE_UPLOAD_BOT_MB", 0.001)          # 1 KB: o arquivo de 2 KB passa do teto
    rodar(bm.processar_fila_espiao())
    assert item_da_fila(bm, "H")["processado"] is True
    assert espiao.chamadas_ia == 0 and espiao.enviados == []
    assert not os.path.exists("temp/h.mp4") and os.path.exists("temp/h.mp4.pendente")
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = 'postagem Viral'") == (
        "de fora - acima de 0.001 MB", None)


@pytest.mark.parametrize("rotina, segura", [
    ("promo_achadinhos_viral", True),
    ("promo_publico_viral", True),
    ("promo_principal", True),
    ("promo_principal_publico", False),               # rotina do Grupo Público
])
def test_trava_de_silencio_so_nas_rotinas_do_viral(bm, espiao, rotina, segura):
    async def noop():
        pass

    async def cenario():
        bm.scheduler.start()
        agora = datetime.now(bm.fuso_horario)
        open("temp/c.mp4", "wb").write(b"v")
        bm.salvar_fila_clonagem({"fila": [{
            "id": "C", "processado": False, "horario_disparo": (agora - timedelta(minutes=1)).strftime(FMT),
            "caminho_video": "temp/c.mp4", "link_original": "l", "legenda_ia": "Produto\n#Casa",
            "data_captura": (agora - timedelta(days=1)).strftime(FMT)}]})
        bm.scheduler.add_job(noop, 'date', run_date=agora + timedelta(minutes=1), id=f"job_rotina_{rotina}_0")
        await bm.processar_fila_espiao()
        bm.scheduler.shutdown(wait=False)
    rodar(cenario())
    assert (not espiao.enviados) == segura


def test_intercalacao_do_viral_conta_so_os_clones_de_hoje(bm):
    d = bm.ler_alvos_espiao()
    d["canal_destino"] = str(bm.GRUPO_VIRAL_ID)
    bm.salvar_alvos_espiao(d)
    agora = datetime.now(bm.fuso_horario)
    amanha = (agora + timedelta(days=1)).strftime(FMT)
    bm.salvar_fila_clonagem({"fila": [{"id": "a", "processado": False, "horario_disparo": amanha},
                                      {"id": "b", "processado": False, "horario_disparo": ""}]})
    assert bm.contar_videos_pendentes(bm.GRUPO_VIRAL_ID) == 0
    # Ainda hoje, mais tarde: "daqui a 20 min" às 23:59 já é amanhã.
    bm.salvar_fila_clonagem({"fila": [{"id": "c", "processado": False,
                                       "horario_disparo": agora.replace(hour=23, minute=59, second=59).strftime(FMT)}]})
    assert bm.contar_videos_pendentes(bm.GRUPO_VIRAL_ID) == 1


def test_alerta_sem_publicacao_ignora_clones_de_amanha(bm, monkeypatch):
    agora = datetime.now(bm.fuso_horario)
    amanha = (agora + timedelta(days=1)).replace(hour=11).strftime(FMT)
    bm.salvar_fila_clonagem({"fila": [{"id": f"c{i}", "processado": False, "horario_disparo": amanha}
                                      for i in range(8)]})
    alertas = []

    async def send_message(chat, texto, **k):
        alertas.append(texto)
    monkeypatch.setattr(bm.bot, "send_message", send_message)

    class Relogio(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.now(tz).replace(hour=15)
    monkeypatch.setattr(bm, "datetime", Relogio)
    rodar(bm.monitor_saude())
    assert not any("Nenhuma publicação" in a for a in alertas)



def _um_clone(bm, id_, agora):
    vencido = (agora - timedelta(minutes=5)).strftime(FMT)
    open(f"temp/{id_}.mp4", "wb").write(b"v")
    bm.salvar_fila_clonagem({"fila": [
        {"id": id_, "processado": False, "horario_disparo": vencido, "caminho_video": f"temp/{id_}.mp4",
         "link_original": "https://s.shopee.com.br/d", "legenda_ia": "Copo Térmico 🥤\n#CasaEDecoracao", "data_captura": vencido}]})
    rodar(bm.processar_fila_espiao())


def test_no_viral_so_um_video_a_cada_tres_horas_e_meia_toca_e_nunca_de_madrugada(bm, espiao):
    import time_machine
    tocou = []
    for dia, hora in ((12, "05:00"), (12, "07:59"), (12, "08:10"), (12, "08:50"), (12, "11:30"), (12, "11:41"), (12, "15:12"), (12, "18:43"),
                      (12, "21:59"), (12, "22:15"), (12, "23:40"), (13, "03:00"), (13, "08:01")):
        quando = datetime.strptime(f"2027-01-{dia} {hora}", "%Y-%m-%d %H:%M").replace(tzinfo=bm.fuso_horario)
        with time_machine.travel(quando, tick=True):
            _um_clone(bm, f"v{dia}{hora[:2]}{hora[3:]}", quando)
        if espiao.tocaram[-1]:
            tocou.append((dia, hora))
    assert len(espiao.enviados) == 13
    # Quatro toques no dia, e o 1º da manhã seguinte.
    assert tocou == [(12, "08:10"), (12, "11:41"), (12, "15:12"), (12, "18:43"), (13, "08:01")]


def test_o_video_que_nao_saiu_nao_gasta_o_toque(bm, espiao, monkeypatch):
    import time_machine
    from aiogram.exceptions import TelegramNetworkError

    async def sem_rede(**_k):
        raise TelegramNetworkError(method=None, message="ClientConnectionError: Connector is closed.")
    certo = bm.bot.send_video
    quando = datetime(2027, 1, 12, 9, 0, tzinfo=bm.fuso_horario)
    with time_machine.travel(quando, tick=True):
        monkeypatch.setattr(bm.bot, "send_video", sem_rede)
        _um_clone(bm, "caiu", quando)
        monkeypatch.setattr(bm.bot, "send_video", certo)
        _um_clone(bm, "saiu", quando)
    assert espiao.tocaram == [True]
    # O relógio que voltou não cala o canal.
    assert bm.video_do_viral_toca(quando - timedelta(minutes=30)) is True


def test_o_post_do_viral_diz_quanto_o_produto_paga(bm, espiao, monkeypatch):
    async def da_api(link):
        return [{"nome": "Copo Termico Inox", "preco": 40.0, "comissao": 10.0, "nota": 4.8, "vendas": 350, "loja": "x"}], link
    monkeypatch.setattr(bm.conferencia_espiao.assistente_shopee_video, "produtos_do_link", da_api)
    _um_clone(bm, "n", datetime.now(bm.fuso_horario))
    assert espiao.enviados[-1].startswith(
        "<b>Copo Térmico 🥤</b>\n💰 Paga uns R$ 4,00 por venda na Shopee Vídeo (10%)\n⭐ 4,8 · 350 vendidos\n\n🔗 <b>Link do Produto:</b>")
    assert bm.legendas.nome_da_legenda(item_da_fila(bm, "n")["legenda"]) == "Copo Térmico 🥤"
