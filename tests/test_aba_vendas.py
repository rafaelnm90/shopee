"""A aba Vendas do Telegram do Rafael, lida todo dia pela conta dele, e a resposta nos grupos dela (02/01/2027 e P488 2)."""
import json
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest
from cryptography.fernet import Fernet
from telethon import errors, functions, types
from telethon.tl.custom import Dialog

import aba_vendas as av
import avisar_rafael
import db
import grupos_dos_cursos
import olhar_canais as oc
import registro_admins
from conftest import RAIZ, rodar
from test_olhar_canais import _foto

RAFAEL, DONA, ANA, BIA = 77, 500, 901, 902
CONVERSA, CANAL, FORUM, DELE, DO_CURSO = 11, 22, 33, 44, 55
CHAVE = Fernet.generate_key().decode()


@pytest.fixture(autouse=True)
def pasta(tmp_path, monkeypatch):
    monkeypatch.setattr(oc, "PASTA", str(tmp_path / "olhar"))
    monkeypatch.setattr(oc.time, "sleep", lambda _s: None)
    monkeypatch.setattr(av, "ESPERA_ENTRE_CONVERSAS", 0)
    registro_admins.inicializar_tabelas()
    return tmp_path


@pytest.fixture
def privado(monkeypatch):
    """O que foi ao privado do Rafael, em HTML."""
    idas = []
    monkeypatch.setattr(avisar_rafael, "mandar_texto", lambda texto, html=False: idas.append((texto, html)) or True)
    return idas


def _canal(ident, titulo, **mais):
    return types.Channel(id=ident, title=titulo, photo=types.ChatPhotoEmpty(), date=datetime.now(timezone.utc), access_hash=1, **mais)


def _grupo(ident, titulo, **mais):
    return _canal(ident, titulo, megagroup=True, **mais)


def _id(ident):
    return int(f"-100{ident:010d}")


def _msg(ident, texto="", de=ANA, horas=1.0, responde=None, topico=None, **mais):
    resposta = None
    if topico or responde:
        # Como o Telegram: dentro de um tópico, a que responde a outra traz o tópico à parte.
        resposta = types.MessageReplyHeader(forum_topic=bool(topico), reply_to_msg_id=responde or topico,
                                            reply_to_top_id=topico if responde else None)
    return N(**{**dict(id=ident, message=texto, date=datetime.now(timezone.utc) - timedelta(hours=horas), sender_id=de,
                       sender=N(id=de, bot=False, first_name="Fulana", last_name="de Tal", title=None), video=None, photo=None, sticker=None,
                       voice=None, audio=None, document=None, poll=None, action=None, file=None, views=None, reactions=None, reply_markup=None,
                       reply_to=resposta, entities=None, edit_date=None), **mais})


class Conta:
    """A conta principal: as conversas dela, a aba (um DialogFilter de verdade), as mensagens de cada uma e o que ela mandou."""

    def __init__(self, conversas=(), mensagens=None, lidas=None, aba=None, topicos=(), recusa=None, outras_abas=()):
        self.conversas, self.mensagens, self.lidas = list(conversas), mensagens or {}, lidas or {}
        self.topicos, self.por_pagina, self.recusa, self.mandadas, self.pedidos = topicos, 100, recusa, [], []
        postas = [types.InputPeerChannel(c.id, 1) for c in self.conversas if isinstance(c, types.Channel)]
        self.abas = [types.DialogFilterDefault(), *outras_abas,
                     aba or types.DialogFilter(id=3, title=types.TextWithEntities("💰 Vendas", []), pinned_peers=postas[:1],
                                               include_peers=postas[1:], exclude_peers=[])]

    async def __call__(self, pedido):
        self.pedidos.append(pedido)
        if isinstance(pedido, functions.messages.GetDialogFiltersRequest):
            return types.messages.DialogFilters(filters=self.abas)
        if isinstance(pedido, functions.messages.GetForumTopicsRequest):
            todos = list(self.topicos)
            desde = next((n + 1 for n, topico in enumerate(todos) if topico.id == pedido.offset_topic), 0)
            pagina = todos[desde:desde + self.por_pagina]
            return types.messages.ForumTopics(count=len(todos), topics=pagina, messages=self.mensagens.get(pedido.peer.id, []), chats=[],
                                              users=[], pts=0)
        raise ValueError("não é canal")

    async def get_me(self):
        return N(id=RAFAEL)

    async def iter_dialogs(self, ignore_migrated=False):
        for c in self.conversas:
            dela = self.mensagens.get(c.id, [])
            peer = types.PeerUser(c.id) if isinstance(c, types.User) else types.PeerChannel(c.id)
            lida = self.lidas.get(c.id, 0)
            bruto = types.Dialog(peer=peer, top_message=max([m.id for m in dela], default=0), read_inbox_max_id=lida, read_outbox_max_id=0,
                                 unread_count=sum(m.id > lida for m in dela), unread_mentions_count=0, unread_reactions_count=0,
                                 unread_poll_votes_count=0, notify_settings=types.PeerNotifySettings())
            yield Dialog(self, bruto, {c.id if isinstance(c, types.User) else _id(c.id): c}, dela[0] if dela else None)

    async def get_messages(self, conversa, limit=None, ids=None):
        return next((m for m in self.mensagens.get(conversa.id, []) if m.id == ids), None)

    async def iter_messages(self, conversa, limit=None, min_id=0, filter=None):
        if conversa.id not in self.mensagens:
            raise ValueError("sem acesso")
        for m in [m for m in sorted(self.mensagens[conversa.id], key=lambda m: -m.id) if m.id > min_id][:limit]:
            yield m

    async def get_participants(self, conversa, filter=None):
        return [N(id=DONA)]

    async def download_media(self, mensagem, file=None, thumb=None):
        if file is bytes:
            return _foto()
        with open(file, "wb") as arquivo:
            arquivo.write(b"o audio")
        return file

    async def send_message(self, conversa, texto, **como):
        if self.recusa:
            raise self.recusa(None)
        self.mandadas.append((conversa.id, texto, como))
        return N(id=9000 + len(self.mandadas))


def _aba_md():
    with open(os.path.join(oc.PASTA, "aba.md"), encoding="utf-8") as arquivo:
        return arquivo.read()


def _ler(conta, horas=0):
    oc.pedir(oc.ABA, desde_horas=horas)
    return rodar(oc.atender(conta))


# --- A aba ---

def test_a_primeira_leitura_comeca_na_marca_de_nao_lidas_e_a_seguinte_onde_a_outra_parou():
    conversa = _grupo(CONVERSA, "Conversa dos afiliados")
    mensagens = {CONVERSA: [_msg(12, "aqui já posso postar"), _msg(11, "o vídeo caiu"), _msg(10, "já li essa")]}
    conta = Conta([conversa], mensagens, lidas={CONVERSA: 10})
    assert _ler(conta) == oc.PRONTO
    texto = _aba_md()
    assert "o vídeo caiu" in texto and "aqui já posso postar" in texto and "já li essa" not in texto
    conta.mensagens[CONVERSA].insert(0, _msg(13, "chegou depois"))
    assert _ler(conta) == oc.PRONTO
    assert "chegou depois" in _aba_md() and "o vídeo caiu" not in _aba_md()
    assert not [p for p in conta.pedidos if "Read" in type(p).__name__], "a leitura marcou as mensagens dele como lidas"


def test_a_mesma_janela_de_novo_nao_volta_a_marca():
    conta = Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: [_msg(12, "de hoje"), _msg(9, "de três dias", horas=72)]}, lidas={CONVERSA: 10})
    _ler(conta)
    assert _ler(conta, horas=24) == oc.PRONTO
    assert "de hoje" in _aba_md() and "de três dias" not in _aba_md()
    conta.mensagens[CONVERSA] = conta.mensagens[CONVERSA][1:]
    _ler(conta, horas=48)
    assert db.ler_config(av.CHAVE)["lida_ate"] == {str(_id(CONVERSA)): 12}


def _topico(ident, nome, lida, por_ler, ultima=30):
    return types.ForumTopic(id=ident, date=datetime.now(timezone.utc), peer=types.PeerChannel(FORUM), title=nome, icon_color=1,
                            top_message=ultima, read_inbox_max_id=lida, read_outbox_max_id=0, unread_count=por_ler, unread_mentions_count=0,
                            unread_reactions_count=0, unread_poll_votes_count=0, from_id=types.PeerUser(DONA),
                            notify_settings=types.PeerNotifySettings())


def test_no_grupo_de_topicos_cada_topico_tem_a_sua_marca():
    mensagens = {FORUM: [_msg(30, "dúvida nova", topico=7), _msg(29, "geral nova"), _msg(21, "dúvida já lida", topico=7),
                         _msg(20, "do tópico todo lido", topico=8), _msg(15, "geral já lida")]}
    conta = Conta([_grupo(FORUM, "Comunidade", forum=True)], mensagens, lidas={FORUM: 0},
                  topicos=[_topico(1, "General", 20, 1), _topico(7, "Dúvidas", 21, 1), _topico(8, "Avisos", 30, 0),
                           types.ForumTopicDeleted(id=9)])
    _ler(conta)
    texto = _aba_md()
    assert "dúvida nova" in texto and "| Dúvidas" in texto and "geral nova" in texto
    assert "já lida" not in texto and "todo lido" not in texto
    conta.topicos = [_topico(7, "Dúvidas", 30, 0)]
    db.salvar_config(av.CHAVE, {})
    _ler(conta)
    assert "dúvida nova" not in _aba_md(), "o grupo todo lido foi lido de novo"


def test_os_topicos_vem_de_todas_as_paginas():
    """O Telegram manda menos do que se pede e diz o total à parte (02/01/2027: do grupo com 440 por ler, vieram 42)."""
    numeros = range(1, 8)
    mensagens = {FORUM: [_msg(30 + n, f"novidade {'abcdefgh'[n] * 3}", topico=n, horas=n) for n in numeros]}
    conta = Conta([_grupo(FORUM, "Comunidade", forum=True)], mensagens, lidas={FORUM: 0},
                  topicos=[_topico(n, f"Assunto {n}", 20, 1, ultima=30 + n) for n in numeros])
    conta.por_pagina = 2
    _ler(conta)
    texto = _aba_md()
    for n in numeros:
        assert f"novidade {'abcdefgh'[n] * 3}" in texto and f"| Assunto {n}" in texto, n
    assert ", em 7 tópico(s)" in texto
    pedidos = [p for p in conta.pedidos if isinstance(p, functions.messages.GetForumTopicsRequest)]
    assert pedidos[1].offset_topic == 2 and pedidos[1].offset_id == 32 and pedidos[1].offset_date == mensagens[FORUM][1].date


def test_o_topico_que_nao_acaba_nao_prende_a_leitura(monkeypatch):
    """O total que o Telegram diz pode contar um tópico que ele não mostra: a página sem nada novo encerra."""
    conta = Conta([_grupo(FORUM, "Comunidade", forum=True)], {FORUM: [_msg(30, "novidade", topico=7)]}, topicos=[_topico(7, "Dúvidas", 20, 1)])

    async def com_total_maior(pedido):
        conta.pedidos.append(pedido)
        return types.messages.ForumTopics(count=9, topics=conta.topicos, messages=[], chats=[], users=[], pts=0)
    assert [topico.id for topico in rodar(grupos_dos_cursos.os_topicos(com_total_maior, conta.conversas[0]))] == [7]
    assert len(conta.pedidos) == 2


def test_a_leitura_seguinte_a_de_0201_recomeca_so_os_grupos_de_topicos():
    mensagens = {FORUM: [_msg(30, "do tópico que faltou", topico=7)], CONVERSA: [_msg(12, "já trazida na primeira")]}
    conta = Conta([_grupo(FORUM, "Comunidade", forum=True), _grupo(CONVERSA, "Conversa")], mensagens, topicos=[_topico(7, "Dúvidas", 20, 1)])
    db.salvar_config(av.CHAVE, {"lida_ate": {str(_id(FORUM)): 30, str(_id(CONVERSA)): 12}})
    _ler(conta, horas=1)
    assert "topicos_inteiros" not in db.ler_config(av.CHAVE), "a janela pedida não é a leitura desde a marca"
    _ler(conta)
    assert "do tópico que faltou" in _aba_md() and "já trazida" not in _aba_md()
    _ler(conta)
    assert "do tópico que faltou" not in _aba_md(), "o grupo de tópicos recomeçou outra vez"


def test_so_entram_os_grupos_e_canais_da_aba_sem_os_que_o_claude_ja_le():
    registro_admins_linha(DELE, "Canal dele")
    grupos_dos_cursos._anotar(_id(DO_CURSO), nome="Turma", entrou_em="2027-01-01T12:00:00+00:00")
    bot, amiga = types.User(id=5, bot=True, first_name="Robô", access_hash=1), types.User(id=6, first_name="Uma amiga", access_hash=1)
    dentro = [_grupo(CONVERSA, "Conversa"), _canal(CANAL, "Vídeos grátis", broadcast=True), _canal(DELE, "Canal dele", broadcast=True),
              _grupo(DO_CURSO, "Turma")]
    aba = types.DialogFilter(id=3, title=types.TextWithEntities("VENDAS", []), pinned_peers=[types.InputPeerUser(5, 1)],
                             include_peers=[*(types.InputPeerChannel(c.id, 1) for c in dentro), types.InputPeerUser(6, 1),
                                            types.InputPeerSelf()], exclude_peers=[])
    todas = [*dentro, bot, amiga, _grupo(99, "Cripto")]
    conta = Conta(todas, {c.id: [_msg(5, f"escrito em {c.id}")] for c in todas}, aba=aba)
    assert _ler(conta) == oc.PRONTO
    texto = _aba_md()
    assert "escrito em 11" in texto and "escrito em 22" in texto
    assert not [ident for ident in (DELE, DO_CURSO, 5, 6, 99) if f"escrito em {ident}\n" in texto]
    contas = db.ler_config(oc.CHAVE)["contas"]
    assert (contas["conversas"], contas["de_outro"], contas["pessoas"]) == (2, 2, 1)


def registro_admins_linha(ident, nome):
    with db.conexao() as conexao:
        conexao.execute("INSERT INTO admins_grupos (chat_id, chat_nome, user_id, nome, papel, permissoes) VALUES (?, ?, ?, ?, ?, ?)",
                        (str(_id(ident)), nome, str(RAFAEL), "Rafael", "dono", "[]"))


def test_a_pasta_que_pede_todos_os_grupos_entra_menos_os_tirados():
    aba = types.DialogFilter(id=3, title=types.TextWithEntities("vendas", []), pinned_peers=[], include_peers=[],
                             exclude_peers=[types.InputPeerChannel(99, 1)], groups=True)
    conta = Conta([_grupo(CONVERSA, "Conversa"), _grupo(99, "Tirado"), _canal(CANAL, "Canal", broadcast=True)], {}, aba=aba)
    assert [d.name for d in rodar(av.conversas_da_aba(conta))[0]] == ["Conversa"]


def test_sem_a_aba_o_pedido_falha_e_diz_por_que(capsys):
    conta = Conta([_grupo(CONVERSA, "Conversa")], aba=types.DialogFilter(id=3, title=types.TextWithEntities("Cripto", []), pinned_peers=[],
                                                                         include_peers=[], exclude_peers=[]))
    assert _ler(conta) == oc.FALHOU
    assert db.ler_config(oc.CHAVE)["motivo"] == "SemAAba"


def test_a_conversa_que_nao_abre_nao_derruba_as_outras_nem_perde_a_marca():
    conta = Conta([_grupo(CONVERSA, "Conversa"), _grupo(12, "Fechado")], {CONVERSA: [_msg(5, "oi, gente")]})
    assert _ler(conta) == oc.PRONTO
    assert "oi, gente" in _aba_md() and "Não abriram: Fechado" in _aba_md()
    assert db.ler_config(av.CHAVE)["lida_ate"] == {str(_id(CONVERSA)): 5}


def test_a_conversa_que_para_no_meio_fica_para_a_proxima_leitura(monkeypatch):
    # A foto que não baixa, ou a espera que o Telegram pede no meio: as outras 30 conversas não se perdem por ela.
    conta = Conta([_grupo(CONVERSA, "Conversa"), _grupo(12, "Com a foto ruim")],
                  {CONVERSA: [_msg(5, "oi, gente")], 12: [_msg(8, "olha isso", photo=object()), _msg(7, "e isso")]})

    async def sem_a_foto(client, com_foto, pasta, apelido):
        if com_foto:
            raise TimeoutError
        return []
    monkeypatch.setattr(grupos_dos_cursos, "_fotos", sem_a_foto)
    assert _ler(conta) == oc.PRONTO
    assert "oi, gente" in _aba_md() and "Não abriram: Com a foto ruim" in _aba_md()
    assert db.ler_config(av.CHAVE)["lida_ate"] == {str(_id(CONVERSA)): 5}


# --- O que fica e o que sai ---

def test_a_propaganda_e_a_oferta_saem_e_a_conversa_fica():
    robo = N(id=3, bot=True, first_name="Robô das listas", last_name=None, title=None)
    anuncio = "⚡ Adicione seu canal na maior lista"
    conversa = [_msg(1, anuncio, sender=robo, de=3), _msg(2, "Divulgo seu link barato, por 10 reais", de=ANA), _msg(9, "bom dia", de=BIA),
                _msg(3, "entra no meu grupo https://t.me/+outro", de=BIA), _msg(4, "Regras novas: https://t.me/regras", de=DONA),
                _msg(5, "Panela linda https://s.shopee.com.br/abc", de=ANA), _msg(6, "alguém tem vídeo desse? https://s.shopee.com.br/xyz", de=ANA),
                _msg(7, "Cafeteira por R$ 99 https://loja.com/x", de=BIA), _msg(8, "aula às 14h: https://meet.exemplo.com/x", de=DONA)]
    canal = [_msg(1, "Divulgo seu link barato, por 15 reais", de=None), _msg(4, "Bom dia!", de=None),
             _msg(2, "Mochila 🎒", de=None, video=True, views=120, file=N(duration=9, width=720, height=1280, size=10, name=None)),
             _msg(3, "Estojo ✏️", de=None, video=True, views=300, file=N(duration=9, width=720, height=1280, size=10, name=None))]
    conta = Conta([_grupo(CONVERSA, "Conversa"), _canal(CANAL, "Vídeos grátis", broadcast=True)], {CONVERSA: conversa, CANAL: canal})
    _ler(conta)
    texto = _aba_md()
    for fica in ("Regras novas", "alguém tem vídeo desse?", "aula às 14h", "bom dia", "Bom dia!"):
        assert fica in texto, fica
    for sai in ("Adicione seu canal", "Divulgo seu link", "entra no meu grupo", "Panela linda", "Cafeteira"):
        assert sai not in texto, sai
    assert "9 mensagem(ns): 4 de gente ou aviso, 2 de oferta, 3 de propaganda" in texto
    assert "4 mensagem(ns): 1 de gente ou aviso, 2 de oferta (cada uma vista por 210, na mediana), 1 de propaganda" in texto
    assert texto.index("oferta vista por 300: Estojo") < texto.index("oferta vista por 120: Mochila")


def test_a_oferta_com_o_preco_sem_o_cifrao_tambem_sai():
    """O maior grupo da aba escreve o preço sem o R$: 292 ofertas vieram como conversa e tomaram o lugar dela (02/01/2027)."""
    conversa = [_msg(1, "TÊNIS DE PRINCESA\n\nde 399,99 por 147,14 no pix\nhttps://loja.com/x", de=DONA),
                _msg(2, "GELADEIRA NOVA\n\na partir de 2.499,00 à vista\nhttps://loja.com/y", de=DONA),
                _msg(3, "paguei 12,50 de taxa, é normal?", de=ANA), _msg(4, "Aula 3, às 20h: https://meet.exemplo.com/x", de=DONA),
                _msg(5, "AR CONDICIONADO\n\nde 6.149 por 3.844 no pix\nhttps://loja.com/z", de=DONA),
                _msg(6, "SUOU DEMAIS? TROCA E SEGUE\n\nKit de camisetas por R$ 90\nhttps://loja.com/k", de=DONA)]
    _ler(Conta([_grupo(CONVERSA, "Ofertas")], {CONVERSA: conversa}))
    texto = _aba_md()
    for sai in ("PRINCESA", "GELADEIRA", "AR CONDICIONADO", "SUOU DEMAIS"):
        assert sai not in texto, sai
    assert "paguei 12,50" in texto and "Aula 3" in texto
    assert ": 2 de gente ou aviso, 4 de oferta, 0 de propaganda" in texto


def test_a_foto_sem_nada_escrito_de_quem_manda_sai_e_a_do_membro_fica():
    conversa = [_msg(1, "", photo=object(), de=DONA), _msg(2, "", photo=object(), de=DONA), _msg(3, "essa arte serve?", de=ANA, responde=2),
                _msg(4, "", photo=object(), de=ANA), _msg(5, "", action=types.MessageActionChatAddUser([ANA]))]
    _ler(Conta([_grupo(CONVERSA, "Pacote de artes")], {CONVERSA: conversa}))
    texto = _aba_md()
    assert "#1 " not in texto and "#2 " in texto and "#3 " in texto and "#4 " in texto
    assert "4 mensagem(ns), de 5 não lidas: 3 de gente ou aviso, 0 de oferta, 1 de propaganda, 1 aviso(s) do Telegram" in texto


def test_a_pergunta_mostra_quem_respondeu_sem_o_nome_de_ninguem():
    conversa = [_msg(1, "perco o vídeo com produto irrelevante?", horas=5), _msg(2, "perde não, é só recorrer", de=DONA, horas=4, responde=1),
                _msg(3, "como vejo os pontos?", de=BIA, horas=3), _msg(4, "na Saúde da Conta", de=ANA, horas=2.9),
                _msg(5, "qual o melhor horário?", de=BIA, horas=2)]
    _ler(Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: conversa}))
    texto = _aba_md()
    assert "| administrador | responde a #1\nperde não, é só recorrer" in texto
    assert "membro 1\nperco o vídeo" in texto and "membro 2\ncomo vejo" in texto and "membro 1\nna Saúde" in texto
    assert texto.count("(pergunta sem resposta)") == 1 and "qual o melhor horário?\n(pergunta sem resposta)" in texto
    assert "Fulana" not in texto and "de Tal" not in texto
    assert db.ler_config(oc.CHAVE)["contas"]["perguntas"] == 1


def test_a_pergunta_repetida_e_a_resposta_com_o_endereco_ficam():
    """Medido em 1.793 mensagens de verdade (02/01/2027): quem não é respondido pergunta de novo, e a resposta leva ao lugar certo."""
    duvida, anuncio = "Alguém usou a IA para fazer carrossel com as fotos?", "Resgate o meu código nas configurações em 48 horas"
    conversa = [_msg(1, duvida), _msg(2, duvida, horas=0.9), _msg(3, "Está no grupo de avisos: https://t.me/+avisos", de=BIA, responde=2),
                _msg(4, "Já garantiu o seu presente de Natal?", de=DONA), _msg(5, "Entra no meu? https://t.me/+meu", de=BIA),
                *(_msg(n, anuncio, de=n) for n in range(10, 14)), *(_msg(n, "Quer ganhar dinheiro dormindo? Pergunte-me como", de=7)
                                                                    for n in range(20, 24))]
    _ler(Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: conversa}))
    texto = _aba_md()
    assert texto.count(duvida) == 2 and "Está no grupo de avisos" in texto and "presente de Natal?" in texto
    assert "Resgate o meu código" not in texto and "dormindo" not in texto and "Entra no meu?" not in texto
    assert "(pergunta sem resposta)" not in texto, "a repetida foi respondida logo depois, e a de quem manda é anúncio"


def test_dentro_de_um_topico_a_resposta_aponta_a_pergunta():
    """No fórum, o número da mensagem respondida e o do tópico vêm no mesmo lugar: o tópico nunca conta como resposta."""
    assert grupos_dos_cursos.responde(_msg(5, "oi", topico=7)) is None
    assert grupos_dos_cursos.responde(_msg(6, "oi", topico=7, responde=5)) == 5
    assert grupos_dos_cursos.responde(_msg(6, "oi", responde=5)) == 5


def test_o_que_nao_cabe_no_pacote_sai_pelas_mais_velhas(monkeypatch):
    monkeypatch.setattr(av, "LETRAS_POR_CONVERSA", 200)
    _ler(Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: [_msg(n, f"{'abcdefgh'[n] * 3} {'x' * 50}") for n in range(1, 8)]}))
    texto = _aba_md()
    assert "hhh" in texto and "bbb" not in texto and "mais velhas não couberam" in texto


def test_do_grupo_gigante_vem_so_as_mais_novas_e_o_pacote_diz_quantas_havia(monkeypatch):
    monkeypatch.setattr(av, "MENSAGENS_POR_CONVERSA", 3)
    _ler(Conta([_grupo(CONVERSA, "Divulgação")], {CONVERSA: [_msg(n, f"texto {'abcdefgh'[n]}x") for n in range(1, 8)]}))
    assert "3 mensagem(ns), de 7 não lidas" in _aba_md() and "texto hx" in _aba_md() and "texto bx" not in _aba_md()


def test_as_fotos_e_os_audios_da_conversa_vem_menos_no_grupo_protegido():
    def com_midia():
        return [_msg(1, "olha isso", photo=object()), _msg(2, "", voice=object(), file=N(size=900, ext=".ogg", name=None, mime_type="audio/ogg"))]
    _ler(Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: com_midia()}))
    assert "Imagens: aba_1_fotos_01.jpg" in _aba_md() and "veio em aba_1_2.ogg" in _aba_md()
    assert {"aba_1_fotos_01.jpg", "aba_1_2.ogg"} <= set(os.listdir(oc.PASTA))
    db.salvar_config(av.CHAVE, {})
    _ler(Conta([_grupo(CONVERSA, "Conversa", noforwards=True)], {CONVERSA: com_midia()}))
    assert os.listdir(oc.PASTA) == ["aba.md"]


def test_o_log_publico_so_tem_contagens(capsys, monkeypatch):
    conta = Conta([_grupo(CONVERSA, "Nome secreto")], {CONVERSA: [_msg(1, "texto secreto?")]})
    monkeypatch.setattr(oc, "esperar", lambda *_a: rodar(oc.atender(conta)) and db.ler_config(oc.CHAVE))
    assert oc.main(["aba"]) == 0
    saida = capsys.readouterr().out
    assert "1 conversa(s), 1 mensagem(ns)" in saida and "1 pergunta(s) sem resposta" in saida and "secreto" not in saida


# --- A resposta pela conta dele (P488 2) ---

def _responder(conta, *respostas):
    oc.pedir(oc.RESPONDER, respostas=[{"conversa": _id(conversa), "mensagem": mensagem, "texto": texto}
                                      for conversa, mensagem, texto in respostas])
    assert rodar(oc.atender(conta)) == oc.PRONTO
    return db.ler_config(oc.CHAVE)["contas"]


BOA = "Não perde, não. Dá para recorrer em Saúde da Conta, e o vídeo continua no ar enquanto a Shopee analisa."


def test_a_resposta_sai_embaixo_da_pergunta_e_e_contada_ao_rafael(privado):
    conta = Conta([_grupo(CONVERSA, "Conversa <dos> afiliados")], {CONVERSA: [_msg(5, "perco o vídeo?", horas=2)]})
    assert _responder(conta, (CONVERSA, 5, BOA)) == {"respondidas": 1}
    assert conta.mandadas == [(CONVERSA, BOA, {"reply_to": 5, "parse_mode": None, "link_preview": False})]
    (texto, em_html), = privado
    assert em_html and "Conversa &lt;dos&gt; afiliados" in texto and "perco o vídeo?" in texto and BOA in texto
    assert f'href="https://t.me/c/{CONVERSA}/9001"' in texto
    assert "respostas" not in db.ler_config(oc.CHAVE), "o texto da resposta ficou guardado no pedido"


def test_no_maximo_duas_respostas_por_dia(privado):
    conta = Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: [_msg(n, "e agora?") for n in (5, 6, 7)]})
    assert _responder(conta, (CONVERSA, 5, BOA), (CONVERSA, 6, BOA)) == {"respondidas": 2}
    assert _responder(conta, (CONVERSA, 7, BOA)) == {"do_dia": 1}
    guardado = db.ler_config(av.CHAVE)
    for uma in guardado["respostas"]:
        uma["em"] = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    db.salvar_config(av.CHAVE, guardado)
    assert _responder(conta, (CONVERSA, 7, BOA)) == {"respondidas": 1}
    assert len(conta.mandadas) == len(privado) == 3


def test_a_pergunta_respondida_velha_ou_apagada_nao_ganha_resposta(privado):
    """P411 2: só as de hoje ou, no máximo, de ontem, e só a que ninguém respondeu."""
    mensagens = [_msg(5, "alguém sabe?", horas=3), _msg(6, "sei, é na Central", de=BIA, horas=2, responde=5), _msg(3, "e o cupom?", horas=60)]
    conta = Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: mensagens})
    assert _responder(conta, (CONVERSA, 5, BOA), (CONVERSA, 3, BOA)) == {"ja_responderam": 1, "velhas": 1}
    assert _responder(conta, (CONVERSA, 4, BOA)) == {"sumidas": 1}
    mensagens[1].sender_id = ANA        # quem perguntou completou a própria pergunta: ninguém respondeu ainda
    assert _responder(conta, (CONVERSA, 5, BOA)) == {"respondidas": 1}


def test_a_resposta_so_sai_em_grupo_da_aba(privado):
    registro_admins_linha(DELE, "Grupo dele")
    fora, do_rafael, canal = _grupo(99, "Cripto"), _grupo(DELE, "Grupo dele"), _canal(CANAL, "Canal", broadcast=True)
    aba = types.DialogFilter(id=3, title=types.TextWithEntities("Vendas", []), pinned_peers=[], exclude_peers=[],
                             include_peers=[types.InputPeerChannel(DELE, 1), types.InputPeerChannel(CANAL, 1)])
    conta = Conta([fora, do_rafael, canal], {c: [_msg(5, "alguém?")] for c in (99, DELE, CANAL)}, aba=aba)
    assert _responder(conta, (99, 5, BOA), (DELE, 5, BOA)) == {"fora_da_aba": 2}
    assert _responder(conta, (CANAL, 5, BOA)) == {"fora_da_aba": 1}
    assert not conta.mandadas and not privado


@pytest.mark.parametrize("texto", ["", "x" * 601, "olha em https://ajuda.com", "veja www.site.com", "está em t.me/canal",
                                   "https://s.shopee.com.br/abc", "me chama que eu explico", "fala com @alguem", "no meu canal tem vídeo",
                                   "entra no nosso grupo", "te explico no privado"])
def test_o_link_e_a_propaganda_nunca_vao_numa_resposta(texto, privado):
    assert av.nao_serve(texto)
    conta = Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: [_msg(5, "alguém?")]})
    assert _responder(conta, (CONVERSA, 5, texto)) == {"nao_servem": 1}
    assert not conta.mandadas


def test_a_resposta_que_ensina_serve():
    for texto in (BOA, "O cupom do vídeo aparece em Meus Cupons, e ele vale para quem compra pelo seu vídeo.",
                  "A venda só conta depois de 7 dias da entrega. Até lá ela fica como pendente."):
        assert not av.nao_serve(texto), texto


def test_com_o_sinal_de_spam_do_telegram_nada_sai_por_uma_semana(privado):
    conta = Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: [_msg(n, "alguém?") for n in (5, 6)]}, recusa=errors.PeerFloodError)
    assert _responder(conta, (CONVERSA, 5, BOA), (CONVERSA, 6, BOA)) == {"paradas": 2}
    conta.recusa = None
    assert _responder(conta, (CONVERSA, 5, BOA)) == {"paradas": 1}
    db.salvar_config(av.CHAVE, {**db.ler_config(av.CHAVE), "parado_ate": "2020-01-01T00:00:00+00:00"})
    assert _responder(conta, (CONVERSA, 5, BOA)) == {"respondidas": 1}


def test_o_grupo_que_nao_deixa_escrever_so_conta_como_recusada(privado):
    conta = Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: [_msg(5, "alguém?")]}, recusa=errors.ChatWriteForbiddenError)
    assert _responder(conta, (CONVERSA, 5, BOA)) == {"recusadas": 1}
    assert not privado and not (db.ler_config(av.CHAVE, {}) or {}).get("respostas")


def _cifrar(dados):
    return Fernet(CHAVE).encrypt(json.dumps(dados).encode()).decode()


def test_o_pedido_de_resposta_so_passa_inteiro():
    uma = {"conversa": str(_id(CONVERSA)), "mensagem": 5, "texto": f" {BOA} "}
    assert av.abrir_as_respostas(_cifrar({"respostas": [uma]}), CHAVE) == [{"conversa": _id(CONVERSA), "mensagem": 5, "texto": BOA}]
    for ruim in ({"respostas": []}, {"respostas": [uma] * 3}, {"respostas": [{"conversa": 1}]}, [], {"respostas": "oi"}):
        with pytest.raises(av.PedidoRecusado):
            av.abrir_as_respostas(_cifrar(ruim), CHAVE)
    with pytest.raises(av.PedidoRecusado):
        av.abrir_as_respostas("gAAAAA", CHAVE)


def test_o_log_da_resposta_so_diz_quantas(capsys, monkeypatch, privado):
    import registro_privado
    conta = Conta([_grupo(CONVERSA, "Nome secreto")], {CONVERSA: [_msg(5, "pergunta secreta?")]})
    monkeypatch.setattr(registro_privado, "chave", lambda: CHAVE)
    monkeypatch.setattr(oc, "esperar", lambda *_a: rodar(oc.atender(conta)) and db.ler_config(oc.CHAVE))
    assert oc.main(["responder", _cifrar({"respostas": [{"conversa": _id(CONVERSA), "mensagem": 5, "texto": BOA}]})]) == 0
    assert capsys.readouterr().out == "Pronto: 1 resposta(s) no grupo\n"
    assert oc.main(["responder", "lixo"]) == 1
    assert "❌ Recusado" in capsys.readouterr().out


def test_responder_nao_apaga_o_ultimo_pacote(privado):
    conta = Conta([_grupo(CONVERSA, "Conversa")], {CONVERSA: [_msg(5, "alguém?")]})
    _ler(conta)
    _responder(conta, (CONVERSA, 5, BOA))
    assert "alguém?" in _aba_md()


# --- O relatório do dia ---

def test_o_relatorio_vai_ao_privado_em_partes_que_cabem(capsys, monkeypatch, privado):
    import registro_privado
    monkeypatch.setattr(registro_privado, "chave", lambda: CHAVE)
    texto = "**Aba Vendas**, 02/01\n\n" + "\n\n".join(f"{n}. a < b " + "x" * 900 for n in range(1, 7)) + "\n\n[Ver no grupo](https://t.me/c/1/2)"
    assert av.main(["relatorio", _cifrar({"relatorio": texto})]) == 0
    assert capsys.readouterr().out == "✅ Relatório da aba no privado do Rafael: 2 mensagem(ns).\n"
    assert all(em_html and len(parte) < 4096 for parte, em_html in privado) and len(privado) == 2
    assert privado[0][0].startswith("<b>Aba Vendas</b>, 02/01") and "1. a &lt; b" in privado[0][0]
    assert privado[1][0].endswith('<a href="https://t.me/c/1/2">Ver no grupo</a>')


def test_o_relatorio_que_nao_abre_deixa_o_workflow_vermelho(capsys, monkeypatch, privado):
    import registro_privado
    monkeypatch.setattr(registro_privado, "chave", lambda: CHAVE)
    assert av.main(["relatorio", "lixo"]) == 1 and av.main(["relatorio", _cifrar({"relatorio": ""})]) == 1 and av.main([]) == 2
    assert not privado


def test_os_workflows_chamam_o_que_existe():
    with open(os.path.join(RAIZ, ".github/workflows/olhar_canais.yml"), encoding="utf-8") as arquivo:
        olhar = arquivo.read()
    with open(os.path.join(RAIZ, ".github/workflows/avisar.yml"), encoding="utf-8") as arquivo:
        avisar = arquivo.read()
    assert f", {oc.ABA}, {oc.RESPONDER}, apagar]" in olhar and f"cursos|{oc.RESPONDER})" in olhar
    assert "relatorio-da-aba]" in avisar and 'relatorio-da-aba) venv/bin/python3 aba_vendas.py relatorio "$DADOS"' in avisar
