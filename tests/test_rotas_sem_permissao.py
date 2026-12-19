"""
Espelhador: a rota sem permissão de postar no destino segue tentando por 7 dias, pausa depois e volta sozinha
quando a permissão volta (P384 1, DECISOES.md, Espelhador de canais).
"""
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from telethon.errors import ChannelPrivateError, ChatWriteForbiddenError

import db
import fila_espelhador
import registro_processos as rp
import rotas_espelhador
import rotas_sem_permissao as rsp
from conftest import inserir, rodar

DESTINO = "-1009"
OUTRO_DESTINO = "-1008"
ORIGEM = "-1001"
INICIO = datetime(2026, 12, 12, 10, 0, 0)


@pytest.fixture(autouse=True)
def tabela():
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


def _rotas():
    return [{"nome": "R", "destino": DESTINO, "origens": [ORIGEM]},
            {"nome": "R2", "destino": DESTINO, "origens": ["-1002"]},
            {"nome": "S", "destino": OUTRO_DESTINO, "origens": [ORIGEM]}]


def _registro(processo):
    return {(r[2], r[4]): r[5] for r in rp.contagem("2000-01-01 00:00:00")
            if r[0] == "espelhador" and r[1] == processo}


def test_recusa_marca_o_destino_segue_e_pausa_com_7_dias():
    assert rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO) == rsp.MARCADA
    assert rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO + timedelta(days=3)) == rsp.SEGUINDO
    assert rsp.pausadas(_rotas()) == set() and rsp.pendentes_de_aviso() == {}
    assert rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO + timedelta(days=6, hours=23)) == rsp.SEGUINDO
    assert rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO + timedelta(days=7)) == rsp.PAUSOU
    assert rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO + timedelta(days=8)) == rsp.JA_PAUSADA
    # As duas rotas do destino pausam juntas; a do outro destino, não.
    assert rsp.pausadas(_rotas()) == {"R", "R2"}
    assert list(rsp.pendentes_de_aviso()) == [DESTINO]
    rsp.marcar_avisados([DESTINO])
    assert rsp.pendentes_de_aviso() == {}


def test_envio_bom_zera_a_contagem():
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO)
    assert rsp.postou(DESTINO) is True and rsp.ler() == {}
    assert rsp.postou(DESTINO) is False
    # Recusado de novo 8 dias depois da 1ª recusa: a contagem começa de novo, sem pausar.
    assert rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO + timedelta(days=8)) == rsp.MARCADA
    assert rsp.pausadas(_rotas()) == set()


def test_so_conta_a_recusa_no_destino():
    sem = ChatWriteForbiddenError(request=None)
    assert rsp.sem_permissao(sem, "enviar ao destino") and rsp.sem_permissao(sem, "achar o destino")
    # A conta fora do canal vigiado (a origem) não diz nada da permissão no destino.
    assert not rsp.sem_permissao(ChannelPrivateError(request=None), "ler a origem")
    assert not rsp.sem_permissao(ValueError("x"), "enviar ao destino")


def test_conferencia_do_dia_e_a_volta_sozinha():
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO)
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO + timedelta(days=7))
    dia_da_pausa = (INICIO + timedelta(days=7)).strftime("%Y-%m-%d")
    dia_seguinte = (INICIO + timedelta(days=8)).strftime("%Y-%m-%d")
    # No dia da pausa, nada a conferir; no seguinte, uma vez só.
    assert rsp.para_conferir(dia_da_pausa) == [] and rsp.para_conferir(dia_seguinte) == [DESTINO]
    assert rsp.conferida(DESTINO, False, dia_seguinte) is False
    assert rsp.para_conferir(dia_seguinte) == [] and rsp.pausadas(_rotas()) == {"R", "R2"}
    assert rsp.conferida(DESTINO, True, "2026-12-21") is True
    assert rsp.ler() == {} and rsp.pausadas(_rotas()) == set()


def test_permissoes_que_deixam_postar():
    canal, grupo = SimpleNamespace(broadcast=True), SimpleNamespace(broadcast=False, default_banned_rights=None)

    def perm(**k):
        participante = SimpleNamespace(admin_rights=k.pop("direitos", None), banned_rights=k.pop("proibidos", None))
        return SimpleNamespace(**{"is_creator": False, "has_left": False, "is_admin": False, **k},
                               participant=participante)

    assert rsp.permissoes_deixam_postar(canal, perm(is_creator=True))
    assert rsp.permissoes_deixam_postar(canal, perm(is_admin=True, direitos=SimpleNamespace(post_messages=True)))
    assert not rsp.permissoes_deixam_postar(canal, perm(is_admin=True, direitos=SimpleNamespace(post_messages=False)))
    assert not rsp.permissoes_deixam_postar(canal, perm())
    assert rsp.permissoes_deixam_postar(grupo, perm())
    assert rsp.permissoes_deixam_postar(grupo, perm(is_admin=True))
    assert not rsp.permissoes_deixam_postar(grupo, perm(has_left=True))
    assert not rsp.permissoes_deixam_postar(grupo, perm(proibidos=SimpleNamespace(send_messages=True)))
    fechado = SimpleNamespace(broadcast=False, default_banned_rights=SimpleNamespace(send_media=True))
    assert not rsp.permissoes_deixam_postar(fechado, perm())


def test_destino_que_nenhuma_rota_usa_perde_a_marca():
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO)
    rsp.recusou(OUTRO_DESTINO, "ChatWriteForbiddenError", INICIO)
    assert rsp.esquecer_fora_da_lista(_rotas()) == 0
    assert rsp.esquecer_fora_da_lista([r for r in _rotas() if r["destino"] == OUTRO_DESTINO]) == 1
    assert list(rsp.ler()) == [OUTRO_DESTINO]


# --- O motor_userbot ---

class ParaOLaco(BaseException):
    """Fora do except Exception do laço: termina a volta do teste."""


@pytest.fixture
def motor(monkeypatch):
    import motor_userbot as mu
    rotas_espelhador.salvar({"rotas": _rotas()})
    enviados = []

    async def get_messages(chat, ids=None):
        async def baixar(file=None):
            return None
        return SimpleNamespace(video=object(), media="midia", download_media=baixar)

    async def get_entity(destino):
        return destino

    async def send_message(entidade, texto, **k):
        enviados.append(entidade)
        raise ChatWriteForbiddenError(request=None)

    async def renovar(item, texto):
        return texto

    async def dormir(segundos):
        if segundos >= 60:
            raise ParaOLaco

    monkeypatch.setattr(mu, "client", SimpleNamespace(get_messages=get_messages, get_entity=get_entity,
                                                      send_message=send_message))
    monkeypatch.setattr(mu, "renovar_link_no_disparo", renovar)
    monkeypatch.setattr(mu.asyncio, "sleep", dormir)
    mu.enviados = enviados
    return mu


def _item(id_, msg_id, horario):
    return {"id": id_, "nome_rota": "R", "destino": DESTINO, "chat_origem": ORIGEM, "msg_id": msg_id,
            "texto_processado": "texto", "data_captura": "2026-12-01 10:00:00", "horario_disparo": horario,
            "processado": False}


def _uma_volta(mu):
    with pytest.raises(ParaOLaco):
        rodar(mu.processar_fila_espelhador_loop())
    return {i["id"]: i for i in fila_espelhador.ler()["fila"]}


def test_motor_segue_tentando_e_pausa_a_rota_depois_de_7_dias(motor):
    fila_espelhador.atualizar(lambda d: d["fila"].extend([_item("a", 5, "2026-12-01 10:00:00"),
                                                          _item("b", 6, "2099-12-01 10:00:00")]))
    itens = _uma_volta(motor)
    # 1ª recusa: o destino fica marcado, e o vídeo volta para as 3 tentativas de sempre.
    assert motor.enviados == [DESTINO] and not itens["a"]["processado"] and itens["a"]["tentativas_disparo"] == 1
    marca = rsp.ler()[DESTINO]
    assert marca["motivo"] == "ChatWriteForbiddenError" and not marca.get("pausada_em")
    assert _registro("rota sem permissão no destino") == {("1ª recusa, conta os 7 dias", None): 1}

    # 7 dias depois da 1ª recusa, a recusa seguinte pausa: os vídeos da rota saem sem ir ao ar.
    oito_dias = (datetime.now() - timedelta(days=8)).strftime(rsp.FORMATO)
    db.atualizar_config(rsp.CHAVE, lambda d: d[DESTINO].update(desde=oito_dias))
    itens = _uma_volta(motor)
    assert motor.enviados == [DESTINO, DESTINO]
    assert all(itens[i]["processado"] and itens[i]["descartado_sem_permissao"] for i in ("a", "b"))
    assert rsp.ler()[DESTINO]["pausada_em"] and list(rsp.pendentes_de_aviso()) == [DESTINO]
    assert _registro("rota sem permissão no destino")[("pausada depois de 7 dias", None)] == 1
    # O descarte é a regra funcionando: não conta como falha no checkup.
    assert _registro("envio da rota")[("descartado: rota pausada sem permissão", None)] == 2

    # Pausada, a rota não tenta mais enviar.
    fila_espelhador.atualizar(lambda d: d["fila"].append(_item("c", 7, "2026-12-01 10:00:00")))
    itens = _uma_volta(motor)
    assert motor.enviados == [DESTINO, DESTINO] and itens["c"]["descartado_sem_permissao"]


def test_rota_pausada_nao_captura(motor, monkeypatch):
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO)
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO + timedelta(days=7))
    procurados = []

    class Evento:
        sender_id, out, id, text, video = 999, False, 56, "olha o achado", object()
        message = SimpleNamespace(reply_to=None)

    async def chat(_evento):
        return SimpleNamespace(id=int(ORIGEM), username=None, title="Origem")

    async def eu():
        return SimpleNamespace(id=1)

    def extrair(_evento):
        procurados.append(1)

    motor.client.get_me = eu
    monkeypatch.setattr(motor, "ler_excecao_ponte", lambda: "")
    monkeypatch.setattr(motor, "chat_do_evento", chat)
    monkeypatch.setattr(motor, "extrair_link_shopee", extrair)
    motor._ultimas_mensagens["espelhador"].clear()
    # R (pausada) e S (outro destino) vigiam a mesma origem: só S segue para a captura.
    rodar(motor.motor_espelhador_userbot(Evento()))
    assert procurados == [1]
    # Só a pausada vigiando a origem: nada é capturado, e a última mensagem da origem é anotada.
    rotas_espelhador.salvar({"rotas": _rotas()[:2]})
    rodar(motor.motor_espelhador_userbot(Evento()))
    assert procurados == [1] and motor._ultimas_mensagens["espelhador"]
    motor._ultimas_mensagens["espelhador"].clear()


def test_conferencia_do_dia_volta_a_rota_so_lendo(motor):
    # A pausa conta de 10 dias antes de hoje, e não do INICIO fixo: no próprio dia da pausa a conferência pula o
    # destino (a recusa acabou de acontecer), e o teste não pode depender de hoje ser esse dia.
    inicio = datetime.now() - timedelta(days=10)
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", inicio)
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", inicio + timedelta(days=7))
    lidos = []

    async def get_permissions(entidade, usuario):
        lidos.append((entidade, usuario))
        return SimpleNamespace(is_creator=False, has_left=False, is_admin=False,
                               participant=SimpleNamespace(banned_rights=None))
    motor.client.get_permissions = get_permissions
    grupo = SimpleNamespace(broadcast=False, default_banned_rights=None)

    async def get_entity(destino):
        return grupo
    motor.client.get_entity = get_entity

    async def dormir(segundos):
        if segundos >= 1800:
            raise ParaOLaco
    motor.asyncio.sleep = dormir
    with pytest.raises(ParaOLaco):
        rodar(motor.conferir_rotas_pausadas_loop())
    # Só leu as permissões da conta (nada enviado), e a rota voltou sozinha.
    assert lidos == [(grupo, "me")] and motor.enviados == [] and rsp.ler() == {}
    assert _registro("rota sem permissão no destino")[("permissão de volta, rota voltou", 1)] == 1


# --- O aviso no privado, o painel e o checkup ---

@pytest.fixture
def privado(bm, monkeypatch):
    enviados = []

    async def send_message(chat, texto, **k):
        enviados.append((chat, texto))
    monkeypatch.setattr(bm.bot, "send_message", send_message)
    return enviados


def test_avisa_uma_vez_quando_a_rota_pausa(bm, privado):
    rotas_espelhador.salvar({"rotas": _rotas()})
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO)
    rodar(bm.avisar_rotas_sem_permissao())
    assert privado == []   # contando os 7 dias, nada vai ao privado
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO + timedelta(days=7))
    rodar(bm.avisar_rotas_sem_permissao())
    rodar(bm.avisar_rotas_sem_permissao())
    assert len(privado) == 1 and privado[0][0] == bm.ADMIN_ID
    texto = privado[0][1]
    assert "rota pausada sem permissão" in texto and "1. R | 2. R2" in texto and "desde 12/12" in texto
    assert "volta sozinha" in texto


def test_painel_mostra_a_rota_sem_permissao():
    import painel_espelhos
    assert painel_espelhos.linha_sem_permissao(None) == ""
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO)
    assert "desde 12/12: segue tentando e pausa com 7 dias" in painel_espelhos.linha_sem_permissao(rsp.ler()[DESTINO])
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO + timedelta(days=7))
    assert "pausada (volta sozinha" in painel_espelhos.linha_sem_permissao(rsp.ler()[DESTINO])


def test_checkup_mostra_as_rotas_sem_permissao_so_pela_posicao():
    import checkup
    rotas_espelhador.salvar({"rotas": _rotas()})
    assert checkup.linha_das_rotas_sem_permissao() == ""
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO)
    linha = checkup.linha_das_rotas_sem_permissao()
    assert linha == ("   rotas sem permissão no destino (P384 1, pela posição na lista de rotas do painel): "
                     "nº 1 sem permissão desde 2026-12-12 (pausa com 7 dias) | "
                     "nº 2 sem permissão desde 2026-12-12 (pausa com 7 dias)")
    rsp.recusou(DESTINO, "ChatWriteForbiddenError", INICIO + timedelta(days=7))
    assert "nº 1 pausada desde 2026-12-19 (sem permissão desde 2026-12-12)" in checkup.linha_das_rotas_sem_permissao()
    assert "R2" not in checkup.linha_das_rotas_sem_permissao()
