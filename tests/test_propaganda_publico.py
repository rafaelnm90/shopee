"""propaganda_publico.py: a propaganda dos outros sai do Grupo Público na hora, e o Rafael pode devolver (P450 1)."""
from datetime import timedelta
from types import SimpleNamespace

import db
import moderacao_publico as mp
import propaganda_publico as pp
import pytest
from conftest import inserir, rodar

GRUPO, ADMIN, ENVIO = -1001234567890, 99, 321
INSTAGRAM = "https://www.instagram.com/reel/abc"


class Bot:
    """O bot de mentira: anota o que foi apagado, mandado, copiado e editado."""

    def __init__(self):
        self.apagadas, self.mandadas, self.copiadas, self.editadas = [], [], [], []
        self.canais, self.admins, self.recusa = {"canaldefora"}, [7], False

    async def delete_message(self, chat_id, mensagem):
        if self.recusa:
            raise RuntimeError("sem permissão")
        self.apagadas.append((chat_id, mensagem))
        return True

    async def send_message(self, chat_id, texto, **k):
        self.mandadas.append((chat_id, texto, k))
        return SimpleNamespace(message_id=900 + len(self.mandadas))

    async def copy_message(self, chat_id, de, mensagem, **k):
        self.copiadas.append((chat_id, de, mensagem, k))
        return SimpleNamespace(message_id=800 + len(self.copiadas))

    async def edit_message_text(self, texto, **k):
        self.editadas.append((texto, k))

    async def get_chat(self, nome):
        if nome.lstrip("@").lower() not in self.canais:
            raise RuntimeError("chat not found")
        return SimpleNamespace(type="channel")

    async def get_chat_administrators(self, _chat_id):
        return [SimpleNamespace(user=SimpleNamespace(id=ident)) for ident in self.admins]


@pytest.fixture(autouse=True)
def bot(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    inserir("CREATE TABLE IF NOT EXISTS parceiros (id INTEGER PRIMARY KEY, arroba TEXT)")
    inserir("INSERT INTO parceiros (arroba) VALUES ('@Parceira')")
    inserir("CREATE TABLE IF NOT EXISTS contas_telegram (id INTEGER PRIMARY KEY, user_id INTEGER)")
    inserir("INSERT INTO contas_telegram (user_id) VALUES (77), (NULL)")
    db.salvar_config("submissao_config", {"grupo_id": GRUPO, "topico_envio": ENVIO})
    falso = Bot()
    monkeypatch.setattr(pp, "bot_instance", falso)
    monkeypatch.setattr(pp, "ADMIN_ID", ADMIN)
    for memoria in (pp._admins, pp._arrobas, pp._albuns):
        memoria.clear()
    return falso


def _entidade(texto, trecho, tipo, url=None):
    antes = texto[:texto.index(trecho)].encode("utf-16-le")
    return SimpleNamespace(type=tipo, offset=len(antes) // 2, length=len(trecho.encode("utf-16-le")) // 2, url=url)


def _mensagem(texto="", ident=10, autor=5, usuario="ana", topico=None, legenda=None, entidades=(), album=None,
              chat=GRUPO, sender_chat=None, encaminhada=False, bot=False, botoes=None):
    pessoa = SimpleNamespace(id=autor, username=usuario, first_name="Ana <x>", last_name=None, is_bot=bot)
    return SimpleNamespace(
        message_id=ident, text=texto or None, caption=legenda, entities=list(entidades) if texto else None,
        caption_entities=list(entidades) if legenda else None, reply_markup=botoes, media_group_id=album,
        chat=SimpleNamespace(id=chat, type="private" if chat > 0 else "supergroup"), from_user=pessoa,
        sender_chat=sender_chat, is_automatic_forward=encaminhada, is_topic_message=topico is not None,
        message_thread_id=topico, reply_to_message=SimpleNamespace(
            forum_topic_created=SimpleNamespace(name="Vídeos da Comunidade")) if topico else None)


def test_o_convite_de_outro_grupo_sai_na_hora_com_o_aviso(bot):
    # O exemplo da P450: um membro deixa no chat o convite de outro grupo de ofertas.
    assert rodar(pp.tirar(_mensagem("entra no meu grupo t.me/ofertasdela", topico=44))) is True
    assert bot.apagadas == [(GRUPO, 10)] and bot.copiadas == []               # só texto: vai escrito no aviso
    chat, texto, extras = bot.mandadas[0]
    assert chat == ADMIN and "Propaganda apagada no Grupo Público" in texto
    assert "Ana &lt;x&gt; (@ana)" in texto and "Vídeos da Comunidade" in texto
    assert "convite de outro grupo ou canal" in texto and "entra no meu grupo t.me/ofertasdela" in texto
    assert extras["reply_markup"].inline_keyboard[0][0].callback_data == "propaganda:devolver:1"
    assert pp.caso(1)["aviso"] == 901 and pp.caso(1)["estado"] == "apagada"


@pytest.mark.parametrize("mensagem", [
    dict(texto="olha https://s.shopee.com.br/AbC1 e https://shopee.com.br/x-i.1.2 e shopee.com.br"),
    dict(texto="convida a amiga: https://t.me/GrupoPublicoAfiliados"),        # o grupo dele não é o dos outros
    dict(texto="gostei.se alguém quiser"),                                    # sem o espaço, o Telegram inventa um link
    dict(texto="bom dia, gente!"),
    dict(texto="t.me/ofertasdela", autor=7),                                  # administrador
    dict(texto="t.me/ofertasdela", autor=ADMIN),
    dict(texto="t.me/ofertasdela", usuario="parceira"),
    dict(texto="https://www.tiktok.com/@a/video/1", autor=77),                # uma conta dele, das repostagens
    dict(texto="t.me/ofertasdela", bot=True),
    dict(texto="t.me/ofertasdela", chat=-1005),                               # outro grupo do bot
    dict(texto="t.me/ofertasdela", chat=5),                                   # privado
    dict(texto=INSTAGRAM, topico=1054),                                       # o tópico do Baixador
    dict(texto="https://www.tiktok.com/@a/video/1", topico=ENVIO),
    dict(texto="https://s.shopee.com.br/AbC1 t.me/ofertasdela", topico=ENVIO),  # o painel do envio cuida dela
    dict(texto="oi", sender_chat=SimpleNamespace(id=GRUPO, username=None, title="Grupo")),
    dict(texto="t.me/ofertasdela", sender_chat=SimpleNamespace(id=GRUPO, username=None, title="Grupo")),
    dict(texto="t.me/ofertasdela", sender_chat=SimpleNamespace(id=-1, username="Shopee_Video_Afiliado", title="Canal")),
])
def test_o_que_nunca_sai(bot, mensagem):
    texto = mensagem["texto"]
    entidades = [_entidade(texto, "gostei.se", "url")] if "gostei.se" in texto else []
    if "e shopee.com.br" in texto:
        entidades = [_entidade(texto, "e shopee.com.br", "url")]
    assert rodar(pp.tirar(_mensagem(entidades=entidades, **mensagem))) is False
    assert bot.apagadas == [] and bot.mandadas == []


@pytest.mark.parametrize("mensagem, motivo", [
    (dict(texto="mais barato em https://mercadolivre.com.br/x"), "link que não é da Shopee"),
    (dict(texto=INSTAGRAM), "link que não é da Shopee"),
    (dict(texto="chama https://chat.whatsapp.com/abc", topico=1054), "convite de outro grupo ou canal"),
    (dict(texto="t.me/ofertasdela", topico=ENVIO), "convite de outro grupo ou canal"),
    (dict(texto="t.me/x1234", sender_chat=SimpleNamespace(id=-8, username="outro", title="Outro")),
     "convite de outro grupo ou canal"),
])
def test_o_que_sai(bot, mensagem, motivo):
    assert rodar(pp.tirar(_mensagem(**mensagem))) is True
    assert bot.apagadas == [(GRUPO, 10)] and motivo in bot.mandadas[0][1]


def test_o_link_escondido_o_do_botao_e_o_arroba_de_um_canal(bot):
    texto = "🎁 Promoção aqui, com o @canaldefora e a @ana_maria"
    escondido = _entidade(texto, "aqui", "text_link", "https://t.me/+CodigoDele")
    assert pp.links_da_mensagem(_mensagem(texto, entidades=[escondido]))[0] == ["https://t.me/+CodigoDele"]
    citados = [_entidade(texto, "@canaldefora", "mention"), _entidade(texto, "@ana_maria", "mention")]
    assert pp.links_da_mensagem(_mensagem(texto, entidades=citados)) == ([], ["canaldefora", "ana_maria"])
    assert rodar(pp.propaganda(_mensagem(texto, entidades=citados))) == ("cita outro grupo ou canal", ["@canaldefora"], False)
    assert rodar(pp.propaganda(_mensagem(texto, entidades=citados[1:]))) is None          # uma pessoa
    botoes = SimpleNamespace(inline_keyboard=[[SimpleNamespace(url="https://t.me/ofertasdela"), SimpleNamespace(url=None)]])
    assert rodar(pp.propaganda(_mensagem("veja", botoes=botoes)))[0] == "convite de outro grupo ou canal"


def test_com_link_da_shopee_junto_ele_decide(bot):
    # A P450 prometeu: link da Shopee nunca é apagado. Com um convite junto, a mensagem fica até o toque dele.
    mensagem = _mensagem("Vestido https://s.shopee.com.br/AbC1 e mais ofertas em t.me/ofertasdela")
    assert rodar(pp.tirar(mensagem)) is False
    assert bot.apagadas == [] and "Não apaguei, porque a mensagem tem link da Shopee" in bot.mandadas[0][1]
    botoes = [b.callback_data for b in bot.mandadas[0][2]["reply_markup"].inline_keyboard[0]]
    assert botoes == ["propaganda:apagar:1", "propaganda:deixar:1"]
    _tocar(bot, "propaganda:apagar:1")
    assert bot.apagadas == [(GRUPO, 10)] and pp.caso(1)["estado"] == "apagada por você"
    rodar(pp.tirar(_mensagem("Blusa https://s.shopee.com.br/AbC2 t.me/ofertasdela", ident=11)))
    _tocar(bot, "propaganda:deixar:2")
    assert len(bot.apagadas) == 1 and "t.me/ofertasdela" in mp.liberados()


def _tocar(bot, dados, de=ADMIN):
    respostas = []

    async def answer(texto, **k):
        respostas.append((texto, k.get("show_alert")))
    rodar(pp.botao_da_propaganda(SimpleNamespace(data=dados, from_user=SimpleNamespace(id=de), answer=answer)))
    return respostas


def test_o_devolver_poe_de_volta_com_o_nome_e_o_link_nao_sai_mais(bot):
    rodar(pp.tirar(_mensagem("dica: https://receitas.com.br/bolo", topico=44)))
    assert _tocar(bot, "propaganda:devolver:1", de=5) == []                   # só o Rafael
    assert _tocar(bot, "propaganda:devolver:1") == [("Devolvida ao grupo ↩️", None)]
    chat, texto, extras = bot.mandadas[-1]
    assert chat == GRUPO and extras["message_thread_id"] == 44
    assert texto.startswith("💬 <b>Ana &lt;x&gt; (@ana)</b> escreveu:") and "receitas.com.br/bolo" in texto
    assert "devolvida" in bot.editadas[-1][0] and bot.editadas[-1][1]["reply_markup"] is None
    assert rodar(pp.tirar(_mensagem("de novo https://receitas.com.br/bolo", ident=12))) is False
    assert _tocar(bot, "propaganda:devolver:1") == [("Este aviso já foi resolvido.", None)]
    assert _tocar(bot, "propaganda:devolver:77") == [("Este aviso já foi resolvido.", None)]


def test_a_foto_vai_ao_privado_antes_de_sair_e_volta_no_devolver(bot):
    assert rodar(pp.tirar(_mensagem(legenda="t.me/ofertasdela"))) is True
    assert bot.copiadas == [(ADMIN, GRUPO, 10, {})] and pp.caso(1)["copia"] == 801
    _tocar(bot, "propaganda:devolver:1")
    chat, de, copia, extras = bot.copiadas[-1]
    assert (chat, de, copia) == (GRUPO, ADMIN, 801) and "t.me/ofertasdela" in extras["caption"]


def test_o_album_sai_inteiro(bot):
    assert rodar(pp.tirar(_mensagem(ident=20, album="a1"))) is False          # sem a legenda, ainda não se sabe
    assert rodar(pp.tirar(_mensagem(ident=21, album="a1", legenda="t.me/ofertasdela"))) is True
    assert rodar(pp.tirar(_mensagem(ident=22, album="a1"))) is True
    assert sorted(m for _g, m in bot.apagadas) == [20, 21, 22] and len(bot.mandadas) == 1


def test_a_mesma_mensagem_de_novo_so_conta_no_aviso(bot):
    for ident in (30, 31, 32):
        assert rodar(pp.tirar(_mensagem("t.me/ofertasdela", ident=ident))) is True
    assert len(bot.mandadas) == 1 and len(bot.apagadas) == 3
    assert "apagada 3 vezes" in bot.editadas[-1][0]
    rodar(pp.tirar(_mensagem("t.me/ofertasdela", ident=33, autor=6, usuario="bia")))
    assert len(bot.mandadas) == 2                                             # outra pessoa: outro aviso


def test_o_que_o_telegram_recusa_apagar_e_dito_a_ele(bot):
    bot.recusa = True
    assert rodar(pp.tirar(_mensagem("t.me/ofertasdela"))) is False
    assert "não consegui apagar" in bot.mandadas[0][1] and bot.mandadas[0][2]["reply_markup"] is None


def test_sem_a_lista_dos_administradores_nada_sai(bot, monkeypatch):
    async def caiu(_chat_id):
        raise RuntimeError("fora do ar")
    monkeypatch.setattr(bot, "get_chat_administrators", caiu)
    assert rodar(pp.tirar(_mensagem("t.me/ofertasdela"))) is False and bot.apagadas == []


def test_o_middleware_para_a_propaganda_e_deixa_o_resto(bot, monkeypatch):
    vistas = []

    async def handler(event, _data):
        vistas.append(event)
        return "seguiu"
    monkeypatch.setattr(pp.types, "Message", SimpleNamespace)
    camada = pp.PropagandaMiddleware()
    assert rodar(camada(handler, _mensagem("t.me/ofertasdela"), {})) is None and vistas == []
    assert rodar(camada(handler, _mensagem("bom dia"), {})) == "seguiu"

    async def quebra(_mensagem):
        raise RuntimeError("bug")
    monkeypatch.setattr(pp, "tirar", quebra)
    assert rodar(camada(handler, _mensagem("t.me/ofertasdela"), {})) == "seguiu"   # a falha não segura o grupo


def test_os_casos_velhos_saem_do_banco(bot):
    from datetime import datetime

    from fuso import fuso_horario
    agora = datetime(2026, 12, 22, 15, 0, tzinfo=fuso_horario)
    rodar(pp.tirar(_mensagem("t.me/ofertasdela"), agora - timedelta(days=31)))
    rodar(pp.tirar(_mensagem("t.me/outradela", ident=11), agora))
    assert pp.caso(1) is None and pp.caso(2)["texto"] == "t.me/outradela"


def test_o_bot_olha_a_propaganda_antes_de_todos_os_fluxos(bm):
    # O BloqueioAdminMiddleware barra os membros depois do filtro; a propaganda é vista antes, por fora de tudo.
    assert any(isinstance(m, pp.PropagandaMiddleware) for m in bm.dp.message.outer_middleware)
    assert any(isinstance(m, pp.PropagandaMiddleware) for m in bm.dp.edited_message.outer_middleware)
    assert "edited_message" in bm.dp.resolve_used_update_types()


def test_a_verificacao_semanal_usa_a_mesma_regra(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS admins_grupos (chat_id TEXT)")
    inserir("INSERT INTO admins_grupos (chat_id) VALUES ('-1005')")
    monkeypatch.setattr(mp.links_grupos, "ler_todos", lambda: {"-1005": {"usuario": "MeuCanal", "convite": "https://t.me/+Abc"}})
    meus = mp.meus_enderecos()
    assert {"meucanal", "abc", "grupopublicoafiliados"} <= meus
    assert mp.regra_sem_ia("t.me/MeuCanal/12 e t.me/+Abc", meus) is None
    assert mp.regra_sem_ia("t.me/c/123/4") is None                            # só abre para quem já está nele
    mensagens = [{"id": 1, "autor_id": 1, "texto": INSTAGRAM, "topico": 1054}, {"id": 2, "autor_id": 1, "texto": INSTAGRAM}]
    assert set(mp.suspeitas_sem_ia(mensagens, meus, set(), mp.topicos_de_links())) == {2}
    assert mp.suspeitas_sem_ia(mensagens, meus, {"instagram.com/reel/abc"}, set()) == {}
