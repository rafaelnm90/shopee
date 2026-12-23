"""convites_nos_grupos: em quais grupos dos outros as pessoas podem divulgar, para o Rafael escolher onde convidar (P452 3)."""
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest

import convites_nos_grupos as cg
import db
import olhar_canais as oc
import registro_admins
from conftest import inserir, rodar

EU = 7


@pytest.fixture(autouse=True)
def sem_espera(tmp_path, monkeypatch):
    monkeypatch.setattr(oc, "PASTA", str(tmp_path / "olhar"))
    monkeypatch.setattr(cg, "RESPIRO_S", 0)
    monkeypatch.setattr(oc.time, "sleep", lambda _s: None)
    registro_admins.inicializar_tabelas()


def _msg(texto, quem, dias=0.1, bot=False, acao=None, titulo=None):
    return N(message=texto, date=datetime.now(timezone.utc) - timedelta(days=dias), action=acao,
             sender=N(id=quem, bot=bot, title=titulo) if quem else None)


class Conta:
    """A conta principal com os grupos numa tabela: {id: (nome, mensagens, o que muda no grupo)}."""

    def __init__(self, grupos, administradores=(99,)):
        self.grupos, self.administradores = grupos, administradores

    async def get_me(self):
        return N(id=EU)

    async def iter_dialogs(self):
        for ident, (nome, _mensagens, mais) in self.grupos.items():
            yield N(id=ident, name=nome, is_group=mais.get("grupo", True), pinned=False,
                    date=datetime.now(timezone.utc) - timedelta(days=mais.get("parado", 0)),
                    entity=N(id=ident, participants_count=mais.get("membros"), username=mais.get("arroba"),
                             default_banned_rights=N(send_messages=mais.get("fechado", False)), banned_rights=None))

    async def iter_messages(self, entidade, limit=None):
        for m in self.grupos[entidade.id][1][:limit]:
            yield m

    async def get_messages(self, entidade, ids=None):
        return N(message=self.grupos[entidade.id][2].get("fixada", ""))

    async def get_participants(self, entidade, filter=None):
        if self.grupos[entidade.id][2].get("sem_admins"):
            raise ValueError("lista escondida")
        return [N(id=ident) for ident in self.administradores]

    async def __call__(self, pedido):
        mais = self.grupos[pedido.channel.id][2]
        if mais.get("quebrado"):
            raise ValueError("não é canal")
        return N(full_chat=N(participants_count=mais.get("membros"), slowmode_seconds=mais.get("intervalo"),
                             about=mais.get("sobre", "")))


@pytest.fixture
def pedido_do_grupo(monkeypatch):
    from telethon.tl import functions
    monkeypatch.setattr(functions.channels, "GetFullChannelRequest", lambda entidade: N(channel=entidade))


def _convites(*pessoas):
    return [_msg("entre no meu grupo https://t.me/ofertas", quem) for quem in pessoas]


def test_separa_os_grupos_em_que_as_pessoas_divulgam(pedido_do_grupo):
    conta = Conta({
        -1001: ("Dele", _convites(1, 2, 3), {}),
        -1002: ("Deixa", _convites(1, 2, 3) + [_msg("oi", 4), _msg("meu convite https://t.me/x", EU)],
                {"membros": 900, "intervalo": 30}),
        -1003: ("Grande que deixa", _convites(1, 2, 3, 4), {"membros": 5000}),
        -1004: ("Só o dono divulga", _convites(99, 99) + [_msg("https://t.me/x", 5, bot=True), _msg("t.me/y", 6)], {}),
        -1005: ("Proíbe", _convites(1, 2, 3), {"sobre": "Grupo de afiliados. Proibido divulgação de grupos."}),
        -1006: ("Proíbe na fixada", _convites(1, 2, 3), {"fixada": "Quem mandar link de outro grupo será removido"}),
        -1007: ("Fechado", _convites(1, 2, 3), {"fechado": True}),
        -1008: ("Fonte", _convites(1, 2, 3), {"arroba": "FonteDeVideos"}),
        -1009: ("Um canal", _convites(1, 2, 3), {"grupo": False}),
        -1010: ("Sem conversa", [], {}),
        -1011: ("Só conversa velha", [_msg("oi", 1, dias=9)], {}),
        -1012: ("Parado há um mês", _convites(1, 2, 3), {"parado": 30}),
        -1013: ("Depois do parado", _convites(1, 2, 3), {}),
    })
    db.salvar_config("alvos_espiao", {"alvos": ["https://t.me/FonteDeVideos/12"]})
    grupos, sem_abrir = rodar(cg.ler_os_grupos(conta, {"-1001"}))
    assert sem_abrir == 0
    assert [(g["nome"], cg.situacao(g)) for g in grupos] == [
        ("Grande que deixa", cg.DEIXA), ("Deixa", cg.DEIXA), ("Só o dono divulga", cg.NINGUEM_DIVULGA),
        ("Proíbe", cg.PROIBIDO), ("Proíbe na fixada", cg.PROIBIDO), ("Fonte", cg.E_FONTE), ("Fechado", cg.NAO_ESCREVE)]
    deixa = grupos[1]
    # O convite da própria conta não conta como prova de que o grupo deixa.
    assert (deixa["mensagens"], deixa["pessoas"], deixa["convites"], deixa["divulgam"], deixa["minhas"]) == (5, 5, 3, 3, 1)
    texto = cg.em_texto(grupos)
    assert texto.startswith(f"## {cg.DEIXA}") and "intervalo de 30 s" in texto and "1 mensagem(ns) da conta" in texto
    assert "regras: Grupo de afiliados. Proibido divulgação de grupos." in texto


def test_sem_a_lista_dos_administradores_e_sem_a_ficha_do_grupo_a_leitura_segue(pedido_do_grupo):
    conta = Conta({-1002: ("Deixa", _convites(1, 2, 3), {"sem_admins": True, "quebrado": True, "membros": 40})})
    grupos, _sem = rodar(cg.ler_os_grupos(conta, set()))
    assert grupos[0]["membros"] == 40 and cg.situacao(grupos[0]) == cg.DEIXA


def test_o_grupo_que_nao_abre_e_contado_e_nao_derruba_os_outros(pedido_do_grupo, monkeypatch):
    conta = Conta({-1002: ("Quebrado", _convites(1), {}), -1003: ("Bom", _convites(1, 2, 3), {})})
    ler = cg.ler_um_grupo

    async def ler_um_grupo(client, dialogo, *resto):
        if dialogo.name == "Quebrado":
            raise ValueError("sem acesso")
        return await ler(client, dialogo, *resto)
    monkeypatch.setattr(cg, "ler_um_grupo", ler_um_grupo)
    grupos, sem_abrir = rodar(cg.ler_os_grupos(conta, set()))
    assert [g["nome"] for g in grupos] == ["Bom"] and sem_abrir == 1


@pytest.mark.parametrize("texto", [
    "Proibido divulgação de grupos", "Não é permitido propaganda", "não poste links de outros grupos", "SEM SPAM",
    "Links de outros grupos serão removidos", "Banimento para quem fizer divulgação", "evite propaganda aqui",
    "Propaganda = ban"])
def test_reconhece_a_regra_que_proibe(texto):
    assert cg.PROIBE.search(texto)


@pytest.mark.parametrize("texto", [
    "Grupo de divulgação de links da Shopee", "Divulgue aqui o seu canal", "Achadinhos todos os dias, sem parar",
    "Links liberados", ""])
def test_a_regra_que_deixa_nao_vira_proibicao(texto):
    assert not cg.PROIBE.search(texto)


def test_as_fontes_vem_de_todos_os_robos():
    inserir("CREATE TABLE parceiros (id INTEGER, canal_origem TEXT)")
    inserir("INSERT INTO parceiros VALUES (1, 'https://t.me/Parceira'), (2, NULL)")
    db.salvar_config("alvos_espiao", {"alvos": ["-100123", "@Outro_Grupo"]})
    db.salvar_config("autorais_config", {"origem": "-100456/7"})
    db.salvar_config("espelhador_rotas", {"rotas": [{"origens": ["-100789"], "destino": "-1"}]})
    assert cg.fontes() == {"-100123", "@outro_grupo", "-100456", "-100789", "@parceira"}


def test_o_claude_pede_a_leitura_pelo_olhar_dos_canais(pedido_do_grupo, monkeypatch):
    conta = Conta({-1002: ("Deixa", _convites(1, 2, 3), {"membros": 900}), -1004: ("Quieto", [_msg("oi", 1)], {})})
    oc.pedir(oc.GRUPOS)
    assert rodar(oc.atender(conta)) == oc.PRONTO
    with open(os.path.join(oc.PASTA, "grupos.md"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert "2 com conversa, 1 em que as pessoas divulgam" in texto and "- Deixa (-1002), 900 membros" in texto
    contas = db.ler_config(oc.CHAVE, {})["contas"]
    assert oc.contagens(contas) == "2 conversa(s), 1 em que as pessoas divulgam, 0 sem abrir"
    monkeypatch.setattr(oc, "_pedir_e_esperar", lambda tipo, horas: (tipo, horas))
    assert oc.main(["grupos"]) == ("grupos", oc.HORAS_PADRAO)
