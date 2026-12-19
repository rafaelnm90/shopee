"""A conta nova do Rafael se a principal for banida (P412 e P413): o preparo, a marca do banimento e os convites."""
from types import SimpleNamespace

import pytest
from telethon import errors
from telethon.tl import functions

import conta_reserva
import db
from conftest import inserir, rodar


class ChannelParticipantCreator:
    def __init__(self):
        self.rank, self.admin_rights = None, None


class ChannelParticipantAdmin:
    def __init__(self, rank=None, **poderes):
        self.rank = rank
        self.admin_rights = SimpleNamespace(**poderes)


class ChannelParticipant:
    pass


PRINCIPAL, BOT, ESPIAO = 1226920464, 777000111, 555000222


@pytest.fixture(autouse=True)
def tabela_de_configuracoes():
    # No servidor, a tabela existe desde a 1ª subida do bot_mestre; aqui, o banco é novo a cada teste.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


def canal(chat_id, broadcast=True, forum=False):
    return SimpleNamespace(id=chat_id, broadcast=broadcast, megagroup=not broadcast, forum=forum, creator=True,
                           left=False, deactivated=False, title="Conversa de teste")


class ContaPrincipal:
    """
    O cliente do Telethon de mentira da conta principal: as conversas dela e quem está em cada uma
    ({chat_id: {user_id: participante}}). recusas: {(chat_id, user_id): [erros do EditAdmin, um por tentativa]}.
    """

    def __init__(self, conversas, participantes, recusas=None, conhecidos=(BOT, ESPIAO)):
        self.conversas, self.participantes = conversas, participantes
        self.recusas = {chave: list(lista) for chave, lista in (recusas or {}).items()}
        self.conhecidos = set(conhecidos)
        self.edicoes, self.convites, self.lidos = [], [], []

    async def __call__(self, pedido):
        if isinstance(pedido, functions.users.GetUsersRequest):
            return [SimpleNamespace(id=PRINCIPAL)]
        if isinstance(pedido, functions.channels.GetParticipantRequest):
            chat_id, user_id = pedido.channel.id, pedido.participant
            self.lidos.append((chat_id, user_id))
            participante = self.participantes.get(chat_id, {}).get(user_id)
            if participante is None:
                raise errors.UserNotParticipantError(request=None)
            return SimpleNamespace(participant=participante)
        if isinstance(pedido, functions.channels.EditAdminRequest):
            chave = (pedido.channel.id, pedido.user_id)
            lista = self.recusas.get(chave)
            if lista:
                raise lista.pop(0)
            poderes = {campo: getattr(pedido.admin_rights, campo) for campo in conta_reserva.campos_dos_poderes()}
            self.edicoes.append((pedido.channel.id, pedido.user_id, poderes, pedido.rank))
            return None
        if isinstance(pedido, functions.messages.ExportChatInviteRequest):
            self.convites.append((pedido.peer.id, pedido.usage_limit, pedido.title))
            return SimpleNamespace(link=f"https://t.me/+convite{pedido.peer.id}")
        raise AssertionError(f"pedido inesperado: {type(pedido).__name__}")

    async def iter_dialogs(self):
        for conversa in self.conversas:
            yield SimpleNamespace(entity=conversa, is_group=not conversa.broadcast, is_channel=conversa.broadcast)

    async def iter_participants(self, conversa, filter=None):
        for _ in ():
            yield _

    async def get_input_entity(self, alvo):
        if alvo in self.conhecidos:
            return alvo
        raise ValueError("desconhecida")


@pytest.fixture
def contas(monkeypatch):
    monkeypatch.setenv("TELEGRAM_TOKEN", f"{BOT}:chave-de-mentira")
    conta_reserva.anotar_a_conta_do_espiao(ESPIAO, "espiao_de_teste")


def test_os_poderes_queridos_somam_sem_tirar_nada_e_nunca_ligam_o_anonimo():
    no_canal = conta_reserva.poderes_queridos(None, canal(1))
    assert no_canal["post_messages"] and no_canal["add_admins"] and no_canal["edit_messages"]
    assert not no_canal["ban_users"] and not no_canal["anonymous"] and not no_canal["pin_messages"]
    no_grupo = conta_reserva.poderes_queridos(None, canal(2, broadcast=False))
    assert no_grupo["ban_users"] and no_grupo["pin_messages"] and no_grupo["add_admins"]
    assert not no_grupo["post_messages"] and not no_grupo["manage_topics"]
    assert conta_reserva.poderes_queridos(None, canal(3, broadcast=False, forum=True))["manage_topics"]
    # O que a conta já tem fica, também o anônimo ligado e um poder fora da lista.
    atuais = SimpleNamespace(anonymous=True, other=True, delete_messages=True)
    somados = conta_reserva.poderes_queridos(atuais, canal(4, broadcast=False))
    assert somados["anonymous"] and somados["other"] and somados["delete_messages"] and somados["add_admins"]
    so = conta_reserva.so_o_de_por(SimpleNamespace(post_messages=True))
    assert so["add_admins"] and so["post_messages"] and not so["delete_messages"]


def test_o_preparo_da_os_poderes_a_quem_falta_e_nao_mexe_em_quem_ja_tem(contas):
    canal_a, grupo_b, canal_c = canal(10), canal(20, broadcast=False), canal(30)
    participantes = {
        10: {BOT: ChannelParticipantAdmin(post_messages=True, edit_messages=True, add_admins=True),
             ESPIAO: ChannelParticipantAdmin(rank="Equipe", post_messages=True)},
        20: {BOT: ChannelParticipantAdmin(delete_messages=True, ban_users=True), ESPIAO: ChannelParticipant()},
        30: {ESPIAO: ChannelParticipantAdmin(post_messages=True, add_admins=True)},
    }
    client = ContaPrincipal([canal_a, grupo_b, canal_c], participantes)
    estados = rodar(conta_reserva.preparar(client))
    # O bot com o poder no canal A fica como está; no grupo B ganha os poderes; no canal C vira administrador.
    assert estados["bot"] == {conta_reserva.JA_TINHA: 1, conta_reserva.GANHOU: 1, conta_reserva.VIROU: 1}
    assert estados["espiao"] == {conta_reserva.GANHOU: 1, conta_reserva.VIROU: 1, conta_reserva.JA_TINHA: 1}
    editados = {(chat_id, user_id): (poderes, titulo) for chat_id, user_id, poderes, titulo in client.edicoes}
    assert (10, BOT) not in editados and (30, ESPIAO) not in editados
    poderes, titulo = editados[(20, BOT)]
    assert poderes["add_admins"] and poderes["ban_users"] and poderes["delete_messages"] and not poderes["anonymous"]
    poderes, titulo = editados[(10, ESPIAO)]
    assert poderes["add_admins"] and poderes["post_messages"] and titulo == "Equipe"
    preparo = db.ler_config(conta_reserva.CHAVE_PREPARO)
    assert preparo["conversas"] == 3 and preparo["pendente"] is False
    assert conta_reserva.resumo_do_preparo()[1] == ""
    # O preparo seguinte só lê: com os poderes dados, nada muda.
    for chat_id, user_id, poderes, _titulo in client.edicoes:
        participantes[chat_id][user_id] = ChannelParticipantAdmin(**poderes)
    client.edicoes = []
    rodar(conta_reserva.preparar(client))
    assert client.edicoes == []


def test_o_conjunto_recusado_vira_so_o_poder_de_por_e_a_conta_fora_do_grupo_recebe_o_convite(contas, caplog):
    grupo = canal(40, broadcast=False)
    participantes = {40: {BOT: ChannelParticipantAdmin(delete_messages=True)}}
    recusas = {(40, BOT): [errors.RightForbiddenError(request=None)],
               (40, ESPIAO): [errors.UserNotMutualContactError(request=None)]}
    client = ContaPrincipal([grupo], participantes, recusas)
    estados = rodar(conta_reserva.preparar(client))
    assert estados["bot"] == {conta_reserva.GANHOU_SO_O_DE_POR: 1}
    ((_chat, _user, poderes, _titulo),) = client.edicoes
    assert poderes["add_admins"] and poderes["delete_messages"] and not poderes["ban_users"]
    # A conta do Espião, fora do grupo e sem poder ser posta direto, recebe um convite de uso único.
    assert estados["espiao"] == {conta_reserva.CONVIDADA: 1}
    assert client.convites == [(40, 1, conta_reserva.TITULO_DO_CONVITE)]
    assert db.ler_config(conta_reserva.CHAVE_CONVITES)["40"]["link"] == "https://t.me/+convite40"
    assert db.ler_config(conta_reserva.CHAVE_PREPARO)["pendente"] is True
    linha, problema = conta_reserva.resumo_do_preparo()
    assert "conta do Espião com o poder em 0 de 1" in linha and "convidada 1" in problema
    # O link do convite fica só no banco: nada dele vai ao log.
    assert "convite40" not in caplog.text


def test_o_preparo_sem_a_conta_do_espiao_ou_com_ela_igual_a_principal(monkeypatch):
    monkeypatch.setenv("TELEGRAM_TOKEN", f"{BOT}:chave-de-mentira")
    client = ContaPrincipal([canal(50)], {50: {BOT: ChannelParticipantAdmin(add_admins=True)}})
    estados = rodar(conta_reserva.preparar(client))
    assert estados["espiao"] == {conta_reserva.SEM_A_CONTA: 1}
    conta_reserva.anotar_a_conta_do_espiao(PRINCIPAL)
    estados = rodar(conta_reserva.preparar(client))
    assert estados["espiao"] == {conta_reserva.MESMA_CONTA: 1}
    # A dona nunca é mexida, e a conta que a principal não conhece fica anotada.
    conta_reserva.anotar_a_conta_do_espiao(ESPIAO)
    client = ContaPrincipal([canal(60)], {60: {BOT: ChannelParticipantCreator()}}, conhecidos=(BOT,))
    estados = rodar(conta_reserva.preparar(client))
    assert estados == {"bot": {conta_reserva.DONA: 1}, "espiao": {"conta desconhecida": 1}}
    assert client.edicoes == []


def test_a_conta_do_espiao_igual_a_principal_nao_deixa_o_preparo_pendente_nem_vira_problema(monkeypatch):
    # A conta do Espião é a própria conta principal (P416: fica como está). O preparo não espera nada dela
    # (sem o pendente, roda de 6 em 6 h, não de 30 em 30 min), e o checkup não a conta como problema.
    monkeypatch.setenv("TELEGRAM_TOKEN", f"{BOT}:chave-de-mentira")
    conta_reserva.anotar_a_conta_do_espiao(PRINCIPAL)
    client = ContaPrincipal([canal(70), canal(80)], {70: {BOT: ChannelParticipantAdmin(add_admins=True)},
                                                     80: {BOT: ChannelParticipantCreator()}})
    estados = rodar(conta_reserva.preparar(client))
    assert estados["espiao"] == {conta_reserva.MESMA_CONTA: 2}
    assert db.ler_config(conta_reserva.CHAVE_PREPARO)["pendente"] is False
    linha, problema = conta_reserva.resumo_do_preparo()
    assert problema == ""
    assert "bot com o poder em 2 de 2" in linha and "conta do Espião: a mesma da conta principal" in linha


def test_a_marca_do_banimento_por_quem_viu_e_a_volta(caplog):
    assert conta_reserva.banida() == {}
    assert conta_reserva.marcar_banida("bot") is True
    assert conta_reserva.marcar_banida("sessão") is False
    assert set(conta_reserva.banida()) == {"bot", "sessão"}
    assert conta_reserva.desmarcar("bot") and not conta_reserva.desmarcar("bot")
    assert set(conta_reserva.banida()) == {"sessão"}
    assert conta_reserva.erro_de_conta_desativada(Exception("Telegram server says - Forbidden: user is deactivated"))
    assert not conta_reserva.erro_de_conta_desativada(Exception("Forbidden: bot was blocked by the user"))


class Sessao:
    def __init__(self, erro=None):
        self.erro = erro

    async def __call__(self, pedido):
        if self.erro:
            raise self.erro
        return [SimpleNamespace(id=PRINCIPAL)]


def test_a_sessao_banida_marca_e_a_que_so_caiu_nao():
    assert rodar(conta_reserva.conferir_a_sessao(Sessao(errors.UserDeactivatedBanError(request=None)))) is False
    assert "sessão" in conta_reserva.banida()
    assert rodar(conta_reserva.conferir_a_sessao(Sessao(errors.AuthKeyUnregisteredError(request=None)))) is None
    assert "sessão" in conta_reserva.banida()
    assert rodar(conta_reserva.conferir_a_sessao(Sessao())) is True
    assert conta_reserva.banida() == {}


class ContaDoEspiao:
    def __init__(self, respostas):
        self.respostas, self.entradas = dict(respostas), []

    async def __call__(self, pedido):
        assert isinstance(pedido, functions.messages.ImportChatInviteRequest)
        self.entradas.append(pedido.hash)
        erro = self.respostas.get(pedido.hash)
        if erro:
            raise erro
        return None


def test_a_conta_do_espiao_entra_pelos_convites_e_cada_um_sai_do_banco():
    db.salvar_config(conta_reserva.CHAVE_CONVITES, {
        "1": {"link": "https://t.me/+abcde", "ate": "2026-12-20 10:00:00"},
        "2": {"link": "https://t.me/+fghij", "ate": "2026-12-20 10:00:00"},
        "3": {"link": "https://t.me/joinchat/klmno", "ate": "2026-12-20 10:00:00"}})
    client = ContaDoEspiao({"fghij": errors.UserAlreadyParticipantError(request=None),
                            "klmno": errors.InviteHashExpiredError(request=None)})
    estados = rodar(conta_reserva.entrar_pelos_convites(client))
    assert client.entradas == ["abcde", "fghij", "klmno"]
    assert estados == {"entrou": 1, "já estava": 1, "convite vencido": 1}
    assert db.ler_config(conta_reserva.CHAVE_CONVITES) == {}
    assert db.ler_config(conta_reserva.CHAVE_ENTRADAS)["estados"] == estados


def test_o_grave_da_conta_banida_no_alertas_e_no_checkup(monkeypatch):
    import alertas
    import checkup
    monkeypatch.setattr(alertas, "_disco_em_uso", lambda: 40)
    monkeypatch.setattr(alertas.backup_dados, "ultimo_backup", lambda: ("x", 10.0, 1))
    monkeypatch.setattr(alertas, "_ia_parada", lambda: "")
    assert alertas.CHAVE_DA_CONTA not in alertas.graves()
    _linhas, pontos = checkup.pontos_da_conta_nova()
    assert "conta principal do Rafael banida" not in " ".join(pontos)
    conta_reserva.marcar_banida("sessão")
    assert alertas.graves()[alertas.CHAVE_DA_CONTA].startswith("🚨")
    assert alertas.rotulo(alertas.CHAVE_DA_CONTA) == "conta principal do Rafael banida"
    linhas, pontos = checkup.pontos_da_conta_nova()
    assert "banida (marcada por sessão desde" in linhas[1]
    assert "conta principal do Rafael banida (marcada por sessão)" in pontos


def test_o_bot_marca_o_banimento_pelo_privado_recusado_e_tira_quando_passa(bm):
    from aiogram.exceptions import TelegramForbiddenError
    middleware = bm.ContaPrincipalBanidaMiddleware()
    para_o_rafael, para_outro = SimpleNamespace(chat_id=bm.ADMIN_ID), SimpleNamespace(chat_id=-100123)

    async def recusa(_bot, metodo):
        raise TelegramForbiddenError(method=metodo, message="Forbidden: user is deactivated")

    async def passa(_bot, metodo):
        return "ok"

    with pytest.raises(TelegramForbiddenError):
        rodar(middleware(recusa, None, para_o_rafael))
    assert "bot" in conta_reserva.banida()
    # O envio a outra conversa não muda a marca; o que passa ao privado dele, sim.
    assert rodar(middleware(passa, None, para_outro)) == "ok" and "bot" in conta_reserva.banida()
    assert rodar(middleware(passa, None, para_o_rafael)) == "ok" and conta_reserva.banida() == {}


def test_o_bot_bloqueado_pelo_rafael_nao_e_banimento(bm):
    from aiogram.exceptions import TelegramForbiddenError
    middleware = bm.ContaPrincipalBanidaMiddleware()

    async def bloqueado(_bot, metodo):
        raise TelegramForbiddenError(method=metodo, message="Forbidden: bot was blocked by the user")

    with pytest.raises(TelegramForbiddenError):
        rodar(middleware(bloqueado, None, SimpleNamespace(chat_id=bm.ADMIN_ID)))
    assert conta_reserva.banida() == {}
