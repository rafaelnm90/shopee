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
    # A leitura do Claude também enche a tela do Rafael, sem marcar nada.
    assert {ident: g["escolhido"] for ident, g in cg.ler()["grupos"].items()} == {"-1002": False, "-1004": False}
    monkeypatch.setattr(oc, "_pedir_e_esperar", lambda tipo, horas: (tipo, horas))
    assert oc.main(["grupos"]) == ("grupos", oc.HORAS_PADRAO)


# --- Os envios (P452 3): 1 convite leve por dia em cada grupo marcado ---

DIA = datetime(2026, 12, 23, 10, 0)


@pytest.fixture
def avisos(monkeypatch):
    lista = []
    import avisar_rafael
    monkeypatch.setattr(avisar_rafael, "mandar_texto", lambda texto, html=False: lista.append(texto) or True)
    monkeypatch.setattr(cg.servico_apify, "chave_apify", lambda: None)
    return lista


def _lido(ident, nome, situacao=cg.DEIXA, membros=100):
    extras = {cg.PROIBIDO: {"proibe": True}, cg.NAO_ESCREVE: {"escreve": False}, cg.NINGUEM_DIVULGA: {"divulgam": 0}}
    return {"id": ident, "nome": nome, "membros": membros, "escreve": True, "intervalo": 0, "regras": "", "proibe": False,
            "fonte": False, "topicos": False, "mensagens": 50, "pessoas": 9, "convites": 5, "divulgam": 4, "minhas": 0,
            **extras.get(situacao, {})}


def _ligados(*idents, agora=DIA):
    cg.guardar_a_leitura([_lido(ident, f"Grupo {ident}") for ident in idents], agora)
    cg.marcar_os_que_deixam()
    cg.ligar(agora)


class Telegram:
    """A conta que manda: guarda os envios; .apagados são os convites que o grupo tirou; .erro, o que o Telegram diz."""

    def __init__(self, erro=None):
        self.enviados, self.apagados, self.erro = [], set(), erro

    async def get_entity(self, ident):
        return ident

    async def get_messages(self, entidade, ids=None):
        return None if ids in self.apagados else N(id=ids)

    async def send_message(self, entidade, texto):
        if self.erro:
            raise self.erro
        self.enviados.append((entidade, texto))
        return N(id=len(self.enviados))


class Sorte:
    def randint(self, a, b): return a


async def _ia(pedido):
    return "Montei um grupo com um robô que baixa vídeos sem marca d'água 😉"


def _convidar(telegram, ident, agora=DIA, gerar=_ia):
    import asyncio
    return rodar(cg.convidar(telegram, asyncio.Lock(), ident, agora, Sorte(), gerar))


def test_so_convida_nos_marcados_ligado_e_na_hora(avisos):
    cg.guardar_a_leitura([_lido("-1", "A"), _lido("-2", "B", cg.NINGUEM_DIVULGA), _lido("-3", "C", cg.PROIBIDO)], DIA)
    assert cg.da_vez(cg.ler(), DIA) is None                     # desligado e sem nenhum marcado
    assert cg.marcar_os_que_deixam() == 1
    assert cg.da_vez(cg.ler(), DIA) is None
    cg.ligar(DIA)
    assert cg.da_vez(cg.ler(), DIA) == "-1"
    assert cg.da_vez(cg.ler(), DIA.replace(hour=8, minute=59)) is None and cg.da_vez(cg.ler(), DIA.replace(hour=21)) is None
    cg.marcar("-1", False)
    assert cg.da_vez(cg.ler(), DIA) is None
    cg.marcar("-2", True)                                       # o Rafael pode marcar um em que ninguém divulga
    assert cg.da_vez(cg.ler(), DIA) == "-2"
    cg.parar()
    assert cg.da_vez(cg.ler(), DIA) is None


def test_um_convite_por_dia_em_cada_grupo_com_folga_entre_eles(avisos):
    _ligados("-1", "-2")
    telegram = Telegram()
    assert _convidar(telegram, "-1") == "enviado"
    estado = cg.ler()
    assert estado["proximo_em"] == "2026-12-23 10:50:00" and estado["enviados"] == 1
    assert cg.da_vez(estado, DIA + timedelta(minutes=49)) is None
    assert cg.da_vez(estado, DIA + timedelta(minutes=50)) == "-2"
    assert _convidar(telegram, "-2", DIA + timedelta(minutes=50)) == "enviado"
    assert cg.da_vez(cg.ler(), DIA + timedelta(hours=9)) is None               # os dois já tiveram o de hoje
    assert cg.da_vez(cg.ler(), DIA + timedelta(hours=23)) == "-1"


def test_o_primeiro_convite_do_dia_sai_numa_hora_sorteada(avisos):
    _ligados("-1")
    nove = DIA.replace(hour=9)

    class Meia:
        def randint(self, a, b): return 30
    cg.sortear_o_comeco(nove, Meia())
    assert cg.da_vez(cg.ler(), nove) is None and cg.da_vez(cg.ler(), nove + timedelta(minutes=30)) == "-1"
    # A espera que já valia (o Telegram pediu, ou a folga do convite de ontem) não encurta.
    cg._mudar(lambda estado: estado.update(proximo_em="2026-12-23 15:00:00"))
    cg.sortear_o_comeco(nove, Meia())
    assert cg.ler()["proximo_em"] == "2026-12-23 15:00:00" and cg.ler()["dia_sorteado"] == "2026-12-23"


def test_na_primeira_semana_cabem_menos_convites_no_dia(avisos):
    _ligados(*[f"-{i}" for i in range(1, 13)])
    estado = cg.ler()
    estado.update(dia="2026-12-23", enviados=cg.POR_DIA_NO_COMECO)
    assert cg.da_vez(estado, DIA) is None and cg.da_vez(estado, DIA + timedelta(days=1)) is not None
    estado.update(dia="2026-12-31", enviados=cg.POR_DIA - 1)
    assert cg.da_vez(estado, DIA + timedelta(days=8)) is not None
    estado["enviados"] = cg.POR_DIA
    assert cg.da_vez(estado, DIA + timedelta(days=8)) is None


def test_os_assuntos_se_revezam_e_levam_o_link(avisos):
    _ligados("-1")
    telegram = Telegram()
    for dia in range(4):
        assert _convidar(telegram, "-1", DIA + timedelta(days=dia)) == "enviado"
    links = [texto.split("👉 ")[1] for _quem, texto in telegram.enviados]
    assert links == ["https://t.me/GrupoPublicoAfiliados/1054", cg.CANAL_AFILIADOS, cg.BUSCADOR,
                     "https://t.me/GrupoPublicoAfiliados/1054"]
    assert telegram.enviados[0][1].startswith("Montei um grupo com um robô")


def test_o_baixador_so_promete_a_shopee_quando_entrega(avisos, monkeypatch):
    db.salvar_config(cg.servico_apify.CHAVE_CONFERENCIA, {"situacao": "bloqueado"})
    assert "Shopee Vídeo" not in " ".join(cg.ASSUNTOS["baixador"]())
    monkeypatch.setattr(cg.servico_apify, "chave_apify", lambda: "chave")
    assert "da Shopee Vídeo, do TikTok" in cg.ASSUNTOS["baixador"]()[0]


@pytest.mark.parametrize("da_ia", ["Você vai lucrar muito com isso!", "Pede o link nos comentários", "x" * 400,
                                   "Entra aqui: https://t.me/outro", None])
def test_o_texto_errado_da_ia_da_lugar_ao_de_reserva(avisos, da_ia):
    pedidos = []

    async def ia(pedido):
        pedidos.append(pedido)
        return da_ia
    texto = rodar(cg.texto_do_convite("vídeos", ia))
    assert texto == f"{cg.ASSUNTOS['vídeos']()[1]}\n\n👉 {cg.CANAL_AFILIADOS}" and len(pedidos) == 2
    assert "Não prometa vendas" in pedidos[0] and "nenhuma palavra inteira em maiúsculas" in pedidos[0]


def test_nenhuma_reserva_promete_nada():
    for assunto in cg.ASSUNTOS.values():
        assert not cg._erra(assunto()[1])


def test_o_grupo_que_apaga_dois_convites_seguidos_sai_com_aviso(avisos):
    _ligados("-1")
    telegram = Telegram()
    _convidar(telegram, "-1")
    telegram.apagados.add(1)
    assert _convidar(telegram, "-1", DIA + timedelta(days=1)) == "enviado"
    telegram.apagados.add(2)
    assert _convidar(telegram, "-1", DIA + timedelta(days=2)) == "o grupo apaga"
    assert len(telegram.enviados) == 2 and cg.da_vez(cg.ler(), DIA + timedelta(days=3)) is None
    assert len(avisos) == 1 and "Grupo -1" in avisos[0] and "apagou os últimos 2 convites" in avisos[0]
    cg.marcar("-1", True)                                       # marcado de novo, ele volta do zero
    assert cg.da_vez(cg.ler(), DIA + timedelta(days=3)) == "-1"


def test_o_convite_que_ficou_no_ar_zera_a_conta_dos_apagados(avisos):
    _ligados("-1")
    telegram = Telegram()
    for dia, apagado in enumerate((1, None, 3, None)):
        assert _convidar(telegram, "-1", DIA + timedelta(days=dia)) == "enviado"
        if apagado:
            telegram.apagados.add(apagado)
    assert avisos == []


def test_no_sinal_de_spam_tudo_para_por_7_dias_e_na_segunda_vez_desliga(avisos):
    from telethon import errors
    _ligados("-1", "-2")
    telegram = Telegram(errors.PeerFloodError(None))
    assert _convidar(telegram, "-1") == "sinal de spam"
    assert cg.ler()["ligado"] and cg.da_vez(cg.ler(), DIA + timedelta(days=6)) is None
    assert cg.da_vez(cg.ler(), DIA + timedelta(days=7)) is not None and "até 30/12" in avisos[0]
    assert _convidar(telegram, "-1", DIA + timedelta(days=8)) == "sinal de spam"
    assert not cg.ler()["ligado"] and "2ª vez" in avisos[1]
    cg.ligar(DIA + timedelta(days=9))
    assert cg.ler()["paradas"] == 0 and cg.da_vez(cg.ler(), DIA + timedelta(days=9)) is not None


def test_o_que_o_telegram_recusa_muda_a_lista_ou_faz_esperar(avisos):
    from telethon import errors
    _ligados("-1", "-2")
    assert _convidar(Telegram(errors.ChatWriteForbiddenError(None)), "-1") == "sem permissão"
    assert "não pode mais escrever" in avisos[0] and cg.da_vez(cg.ler(), DIA) == "-2"
    assert _convidar(Telegram(errors.FloodWaitError(None, 3600)), "-2") == "esperar"
    assert cg.ler()["proximo_em"] == "2026-12-23 11:50:00" and len(avisos) == 1
    for vez in range(3):
        assert _convidar(Telegram(ValueError("x")), "-2", DIA + timedelta(hours=3 + vez)) == "falhou"
    assert cg.ler()["grupos"]["-2"]["fora"] == "o envio falhou 3 vezes seguidas"


def test_a_leitura_nova_guarda_as_escolhas_e_tira_o_que_deixou_de_servir(avisos):
    _ligados("-1", "-2", "-3")
    cg.marcar("-3", False)
    sairam = cg.guardar_a_leitura([_lido("-1", "Nome novo", membros=300), _lido("-2", "Fechou", cg.PROIBIDO),
                                   _lido("-4", "Novo")], DIA + timedelta(days=7))
    grupos = cg.ler()["grupos"]
    assert sairam == [("Fechou", cg.PROIBIDO)] and set(grupos) == {"-1", "-2", "-4"}
    assert grupos["-1"]["escolhido"] and grupos["-1"]["membros"] == 300 and not grupos["-4"]["escolhido"]
    # O marcado que ficou uma semana sem conversa continua na lista.
    cg.guardar_a_leitura([], DIA + timedelta(days=14))
    assert set(cg.ler()["grupos"]) == {"-1", "-2"}


def test_a_leitura_vem_quando_pedida_e_uma_vez_por_semana(avisos, monkeypatch):
    estado = cg.ler()
    assert not cg.hora_de_ler(estado, DIA)
    cg.pedir_leitura()
    assert cg.hora_de_ler(cg.ler(), DIA.replace(hour=3))

    async def ler_os_grupos(client, dele):
        return [_lido("-1", "A")], 0
    monkeypatch.setattr(cg, "ler_os_grupos", ler_os_grupos)
    rodar(cg.ler_e_guardar(None))
    assert not cg.ler()["pedir_leitura"] and list(cg.ler()["grupos"]) == ["-1"]
    cg.ligar(DIA)
    db.atualizar_config(cg.CHAVE, lambda e: e.update(lido_em="2026-12-23 10:00:00"))
    assert not cg.hora_de_ler(cg.ler(), DIA + timedelta(days=6, hours=23))
    assert cg.hora_de_ler(cg.ler(), DIA + timedelta(days=7)) and not cg.hora_de_ler(cg.ler(), DIA + timedelta(days=7, hours=12))


def test_a_linha_de_comando_liga_so_com_grupos_lidos_e_nunca_mostra_nomes(avisos, capsys):
    assert cg.main(["ligar"]) == 1 and not cg.ler()["ligado"]
    cg.guardar_a_leitura([_lido("-1", "Nome do grupo"), _lido("-2", "Outro", cg.NINGUEM_DIVULGA)], DIA)
    assert cg.main(["ligar"]) == 0 and cg.ler()["ligado"]
    assert cg.main(["parar"]) == 0 and not cg.ler()["ligado"]
    saida = capsys.readouterr().out
    assert "1 grupo(s) marcado(s)" in saida and "Nome do grupo" not in saida
    assert cg.resumo() == {"ligado": False, "lidos": 2, "deixam": 1, "marcados": 1, "fora": 0, "hoje": 0, "parado_ate": ""}


def test_o_laco_da_conta_le_e_convida(avisos, monkeypatch):
    voltas, feitos = [], []

    async def dormir(segundos):
        voltas.append(segundos)
        if len(voltas) > 2:
            raise KeyboardInterrupt
    monkeypatch.setattr(cg.asyncio, "sleep", dormir)

    async def ler_e_guardar(client):
        feitos.append("leu")
        cg._mudar(lambda estado: estado.update(pedir_leitura=False))

    async def convidar(client, trava, ident):
        feitos.append(ident)
        raise ValueError("a vez que falha não derruba o laço")
    monkeypatch.setattr(cg, "ler_e_guardar", ler_e_guardar)
    monkeypatch.setattr(cg, "convidar", convidar)
    monkeypatch.setattr(cg, "da_vez", lambda estado, agora: "-1")
    cg.pedir_leitura()
    with pytest.raises(KeyboardInterrupt):
        rodar(cg.loop_dos_convites(None, None))
    assert feitos == ["leu", "-1", "-1"] and voltas[0] == cg.ESPERA_DO_LACO
