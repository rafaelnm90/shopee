"""motor_userbot.py: mensagem de canal a que a conta perdeu o acesso não vira erro no Espião nem no Espelhador."""
from datetime import datetime, timedelta

import pytest
from telethon.errors import ChannelPrivateError

import motor_userbot as mu
from conftest import rodar


class EventoSemAcesso:
    async def get_chat(self):
        raise ChannelPrivateError(request=None)


def test_canal_sem_acesso_e_ignorado_sem_erro():
    # Checkup de 23/10: o ChannelPrivateError no get_chat virava rastro de erro no log,
    # 12 vezes num dia.
    assert rodar(mu.interceptar_mensagem(EventoSemAcesso())) is None
    assert rodar(mu.motor_espelhador_userbot(EventoSemAcesso())) is None


def test_falha_no_disparo_do_espelhador_diz_em_que_passo_aconteceu():
    # Checkup de 26/10: "desistiu após 3 tentativas - ValueError" não dizia onde. Cada passo
    # do disparo tem um rótulo fixo, que vai ao registro junto com o tipo do erro.
    import inspect
    import re
    fonte = inspect.getsource(mu.processar_fila_espelhador_loop)
    assert re.findall(r'etapa = "([^"]+)"', fonte) == [
        "ler a origem", "baixar o vídeo", "renovar o link", "legenda da IA", "achar o destino", "enviar ao destino"]
    assert fonte.count('f"{type(erro_disparo).__name__} em {etapa}"') == 2


def test_ultima_mensagem_de_cada_grupo_vigiado_vai_ao_banco(monkeypatch):
    # Checkup de 06/11/2026: do grupo que parou de mandar vídeo, o checkup diz se ainda chega
    # mensagem dele. O motor anota na memória a última mensagem de cada grupo (pelo apelido do
    # registro) e grava no banco de tempos em tempos, juntando com o que já estava.
    import db
    import registro_processos as rp
    from conftest import inserir
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    mu._ultimas_mensagens["espiao"].clear()
    mu._ultimas_mensagens["espelhador"].clear()
    mu.anotar_mensagem_da_origem("espiao", "@GrupoA")
    mu.anotar_mensagem_da_origem("espelhador", "-1009:5")
    mu.gravar_ultimas_mensagens()
    dados = db.ler_config(mu.CHAVE_DAS_ULTIMAS_MENSAGENS, {})
    assert set(dados["espiao"]) == {rp.apelido("@grupoa")} and set(dados["espelhador"]) == {rp.apelido("-1009:5")}
    assert dados["desde"] and mu._ultimas_mensagens == {"espiao": {}, "espelhador": {}}
    mu.anotar_mensagem_da_origem("espiao", "@GrupoB")
    mu.gravar_ultimas_mensagens()
    dados_depois = db.ler_config(mu.CHAVE_DAS_ULTIMAS_MENSAGENS, {})
    assert set(dados_depois["espiao"]) == {rp.apelido("@grupoa"), rp.apelido("@grupob")}
    assert dados_depois["desde"] == dados["desde"]
    # Sem nada novo, nada muda; com o banco falhando, o anotado fica para a próxima.
    mu.gravar_ultimas_mensagens()
    mu.anotar_mensagem_da_origem("espiao", "@GrupoC")
    monkeypatch.setattr(mu.db, "atualizar_config", lambda chave, alterar, padrao=None: None)
    mu.gravar_ultimas_mensagens()
    assert set(mu._ultimas_mensagens["espiao"]) == {rp.apelido("@grupoc")}
    mu._ultimas_mensagens["espiao"].clear()


def test_conversas_da_conta_dizem_a_ultima_mensagem_de_cada_grupo_vigiado():
    # Checkup de 03/12/2026: dois grupos vigiados sem mensagem havia 27 h, e os números não diziam se ficaram quietos,
    # se a conta perdeu o acesso ou se as mensagens não chegavam ao robô. O motor lê as conversas da conta e anota a
    # hora da última mensagem de cada grupo vigiado (pelo id, com o -100, ou pelo @), ou None, fora das conversas.
    from datetime import datetime, timezone
    from types import SimpleNamespace
    import db
    import registro_processos as rp
    import rotas_espelhador
    from conftest import inserir
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("alvos_espiao", {"alvos": ["@GrupoA", "-1007:3", "@Sumiu"]})
    rotas_espelhador.salvar({"rotas": [{"nome": "r1", "origens": ["7"], "origem": "@grupoa"}]})
    mu._ultimas_mensagens["espiao"]["x"] = "2026-12-03 10:00:00"
    mu.gravar_ultimas_mensagens()

    def dialogo(id_, usuario, hora_utc):
        return SimpleNamespace(entity=SimpleNamespace(id=id_, username=usuario, title="t"),
                               date=datetime(2026, 12, 3, hora_utc, 0, tzinfo=timezone.utc))
    agora = datetime(2026, 12, 3, 22, 0, tzinfo=mu.fuso_horario)
    conferidas = mu.anotar_pelas_conversas([dialogo(5, "GrupoA", 20), dialogo(7, None, 12),
                                            SimpleNamespace(entity=SimpleNamespace(id=9, username=None), date=None)],
                                           agora=agora)
    assert conferidas == {"em": "2026-12-03 22:00:00",
                          "espiao": {rp.apelido("@grupoa"): "2026-12-03 17:00:00",
                                     rp.apelido("-1007:3"): "2026-12-03 09:00:00",
                                     rp.apelido("@sumiu"): None},
                          "espelhador": {rp.apelido("7"): "2026-12-03 09:00:00",
                                         rp.apelido("@grupoa"): "2026-12-03 17:00:00"}}
    dados = db.ler_config(mu.CHAVE_DAS_ULTIMAS_MENSAGENS, {})
    # Junto do que já estava (as anotadas pelo robô), sem apagá-las.
    assert dados[mu.PELAS_CONVERSAS] == conferidas and dados["espiao"] == {"x": "2026-12-03 10:00:00"}
    assert mu.PELAS_CONVERSAS == __import__("checkup").PELAS_CONVERSAS


def test_cada_clone_baixa_num_arquivo_com_o_proprio_id(monkeypatch):
    # 07/11 (15:57 e 16:11): com o prefixo "temp/temp_clone_", o Telethon dava o primeiro nome livre
    # ("temp_clone_ (N)"), que volta a ficar livre quando o vídeo de um clone já postado no Viral sai
    # do disco: o item antigo, que fica na fila até o fim do dia, passava a apontar para o vídeo novo,
    # e o robô da Shopee Vídeo juntava o link de um vídeo com o arquivo de outro. Cada clone baixa no
    # arquivo com o próprio id.
    import os
    from types import SimpleNamespace
    from conftest import inserir
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    os.makedirs("temp", exist_ok=True)
    pedidos = []

    class Evento:
        sender_id, out, id, text, video = 999, False, 55, "olha o achado", object()
        message = SimpleNamespace(reply_to=None)

        async def download_media(self, file):
            pedidos.append(file)
            with open(file + ".mp4", "wb") as f:
                f.write(b"video")
            return file + ".mp4"

    async def chat(_evento):
        return SimpleNamespace(id=123, username="GrupoA", title="Grupo A")

    async def eu():
        return SimpleNamespace(id=1)

    async def otimizar(caminho, *_a):
        return caminho

    monkeypatch.setattr(mu, "carregar_alvos", lambda: ["@grupoa"])
    monkeypatch.setattr(mu, "ler_excecao_ponte", lambda: "")
    monkeypatch.setattr(mu, "chat_do_evento", chat)
    monkeypatch.setattr(mu.client, "get_me", eu)
    monkeypatch.setattr(mu, "extrair_link_shopee", lambda _evento: "https://s.shopee.com.br/achado")
    monkeypatch.setattr(mu, "verificar_e_registrar_espelho", lambda _link, contexto=None: False)
    monkeypatch.setattr(mu, "verificar_e_otimizar_video", otimizar)
    monkeypatch.setattr(mu, "verificar_e_registrar_hash", lambda _h, contexto=None: False)
    monkeypatch.setattr(mu, "registrar_historico_espiao", lambda _nome: None)
    for _ in range(2):
        rodar(mu.interceptar_mensagem(Evento()))
    mu._ultimas_mensagens["espiao"].clear()
    fila = mu.ler_fila_clonagem()["fila"]
    assert pedidos == [f"temp/temp_clone_{item['id']}" for item in fila] and len(set(pedidos)) == 2
    assert [item["caminho_video"] for item in fila] == [f"temp/temp_clone_{item['id']}.mp4" for item in fila]


@pytest.mark.parametrize("horas, repetido", [(0, True), (22, True), (23.9, True), (24.1, False)])
def test_o_link_repetido_fica_de_fora_por_24_horas(horas, repetido):
    # CI do PR #909 (22/12/2026), às 00:00:30: o corte saía do 'now' do SQLite, a hora de Londres, contra a gravação na hora
    # de Brasília, e o link voltava depois de 21 h.
    import time_machine
    mu.garantir_tabela_registros_unicos()
    comeco = datetime(2026, 12, 22, 9, 0, tzinfo=mu.fuso_horario)
    with time_machine.travel(comeco, tick=False):
        assert mu.verificar_e_registrar_espelho("https://s.shopee.com.br/um", contexto="espiao") is False
    with time_machine.travel(comeco + timedelta(hours=horas), tick=False):
        assert mu.verificar_e_registrar_espelho("https://s.shopee.com.br/um", contexto="espiao") is repetido


def test_o_video_do_canal_aberto_entra_na_fila_como_o_das_fontes(monkeypatch):
    # Os canais abertos completam o dia fraco do Viral (canais_abertos): a conta não está neles, e nenhum aviso de mensagem
    # chega; o post lido passa pela mesma captura, com o repetido de fora.
    import os
    from types import SimpleNamespace
    from conftest import inserir
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    os.makedirs("temp", exist_ok=True)
    mu.garantir_tabela_registros_unicos()
    baixados = []

    class Mensagem:
        id, video = 77, object()

        def __init__(self, link):
            self.text = f"olha o achado {link}"

        async def download_media(self, file):
            baixados.append(file)
            with open(file + ".mp4", "wb") as f:
                f.write(self.text.encode())
            return file + ".mp4"

    async def otimizar(caminho, *_a):
        return caminho

    monkeypatch.setattr(mu, "extrair_link_shopee", lambda m: next((p for p in m.text.split() if p.startswith("http")), None))
    monkeypatch.setattr(mu, "verificar_e_otimizar_video", otimizar)
    canal, link = SimpleNamespace(id=456, username="Abertos", title="Vídeos Abertos"), "https://s.shopee.com.br/um"
    assert rodar(mu.capturar_do_canal_aberto(Mensagem(link), canal)) is True
    assert rodar(mu.capturar_do_canal_aberto(Mensagem(link), canal)) is False      # o link das últimas 24 h
    assert rodar(mu.capturar_do_canal_aberto(Mensagem("sem link"), canal)) is False
    sem_video = Mensagem("https://s.shopee.com.br/dois")
    sem_video.video = None
    assert rodar(mu.capturar_do_canal_aberto(sem_video, canal)) is False
    fila = mu.ler_fila_clonagem()["fila"]
    assert [(i["chat_origem"], i["nome_origem"], i["msg_id"], i["link_original"]) for i in fila] == [
        ("-100456", "Vídeos Abertos", 77, link)] and len(baixados) == 1


def test_video_sem_link_de_um_grupo_vigiado_conta_no_registro(monkeypatch):
    # Checkup de 07/11/2026: o nº 5 do Espião e do Espelhador parou de mandar vídeo com link, mas a
    # última mensagem dele era de pouco antes; não dava para saber se ele ainda manda vídeo (com o
    # link num jeito que o robô não reconhece, ou em outra mensagem) ou se parou de mandar vídeo.
    # O vídeo sem link reconhecido conta por grupo (só o apelido), no Espião e no Espelhador.
    from types import SimpleNamespace
    import registro_processos as rp
    from conftest import inserir
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")

    class Evento:
        sender_id, out, id, text, video = 999, False, 56, "olha o achado", object()
        message = SimpleNamespace(reply_to=None)

    async def chat(_evento):
        return SimpleNamespace(id=123, username="GrupoA", title="Grupo A")

    async def eu():
        return SimpleNamespace(id=1)

    monkeypatch.setattr(mu, "carregar_alvos", lambda: ["@grupoa"])
    monkeypatch.setattr(mu, "ler_excecao_ponte", lambda: "")
    monkeypatch.setattr(mu, "chat_do_evento", chat)
    monkeypatch.setattr(mu.client, "get_me", eu)
    monkeypatch.setattr(mu, "extrair_link_shopee", lambda _evento: None)
    monkeypatch.setattr(mu, "ler_espelhos_config", lambda: {"rotas": [{"nome": "r1", "origens": ["@grupoa"]}]})
    rodar(mu.interceptar_mensagem(Evento()))
    rodar(mu.motor_espelhador_userbot(Evento()))
    # Mensagem só de texto, sem vídeo, não conta.
    Evento.video = None
    rodar(mu.interceptar_mensagem(Evento()))
    mu._ultimas_mensagens["espiao"].clear()
    mu._ultimas_mensagens["espelhador"].clear()
    linhas = [(robo, processo, origem) for robo, processo in (("espiao", mu.PROCESSO_DO_VIDEO_SEM_LINK_ESPIAO),
                                                              ("espelhador", mu.PROCESSO_DO_VIDEO_SEM_LINK_ESPELHADOR))
              for _m, _p, _r, _d, origem in rp.sequencia(robo, processo, "2000-01-01 00:00:00")]
    assert linhas == [("espiao", "vídeo sem link no grupo vigiado", rp.apelido("@grupoa")),
                      ("espelhador", "vídeo sem link na origem da rota", rp.apelido("@grupoa"))]
