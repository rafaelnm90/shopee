"""A apresentação dos canais (o nome e a descrição que a pessoa lê antes de entrar): entra uma vez, e o que o Rafael muda à
mão fica."""
import base64
import io
import json
import os
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

import apresentacao_canais as ap
import db
from conftest import rodar

LUGARES = {"canal": -100111, "viral": -100222, "publico": -100333, "central": -100444}
OS_DOIS = {lugar: LUGARES[lugar] for lugar in ("canal", "viral")}
DELE = "👇 Link de Convite para esse grupo: https://t.me/canal_de_teste"


class _Bot:
    """O bot com a descrição e o nome de cada canal; recusa os de "recusados"."""

    def __init__(self, recusados=()):
        self.no_ar, self.recusados, self.postas = {chat: DELE for chat in LUGARES.values()}, set(recusados), []
        self.nomes = {chat: f"Acervo {lugar}" for lugar, chat in LUGARES.items()}

    async def get_chat(self, chat):
        return SimpleNamespace(description=self.no_ar.get(chat), title=self.nomes[chat])

    async def set_chat_description(self, chat, texto):
        if chat in self.recusados:
            raise RuntimeError("not enough rights")
        self.no_ar[chat] = texto
        self.postas.append(chat)

    async def set_chat_title(self, chat, nome):
        if chat in self.recusados:
            raise RuntimeError("not enough rights")
        self.nomes[chat] = nome
        self.postas.append((chat, "nome"))


@pytest.fixture(autouse=True)
def _so_as_descricoes(request, monkeypatch):
    """Os testes das descrições rodam sem os nomes, que têm os deles."""
    if "nome" not in request.node.name:
        monkeypatch.setattr(ap, "NOMES", {})


def _anotado():
    with db.conexao() as con:
        return con.execute("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ? ORDER BY rowid",
                           (ap.PROCESSO,)).fetchall()


@pytest.mark.parametrize("lugar", sorted(ap.TEXTOS))
def test_o_texto_cabe_no_telegram_e_nao_traz_o_nome_da_shopee(lugar):
    texto = ap.TEXTOS[lugar]
    assert len(texto.encode("utf-16-le")) // 2 <= ap.MAXIMO
    fora_dos_enderecos = " ".join(p for p in texto.split() if "t.me/" not in p)
    assert "shopee" not in fora_dos_enderecos.lower()


@pytest.fixture(autouse=True)
def _banco(bm):
    """O banco do teste com as tabelas de sempre (a das configurações é o bot que cria)."""


def test_poe_o_texto_uma_vez_e_guarda_o_de_antes():
    bot = _Bot()
    assert rodar(ap.aplicar(bot, LUGARES)) == {lugar: ap.POSTA for lugar in LUGARES}
    assert bot.no_ar == {LUGARES[lugar]: ap.TEXTOS[lugar] for lugar in LUGARES}
    assert {lugar: g["antes"] for lugar, g in db.ler_config(ap.CHAVE, {}).items()} == {lugar: DELE for lugar in LUGARES}
    assert _anotado() == [(ap.POSTA, lugar, 1) for lugar in LUGARES]
    # O bot que liga de novo (cada deploy) não mexe mais nele, nem no que o Rafael escreveu por cima.
    bot.no_ar[LUGARES["viral"]] = "Escrito pelo Rafael"
    assert rodar(ap.aplicar(bot, LUGARES)) == {}
    assert bot.no_ar[LUGARES["viral"]] == "Escrito pelo Rafael" and len(bot.postas) == len(LUGARES)


def test_o_texto_seguinte_respeita_o_que_o_rafael_mudou_a_mao(monkeypatch):
    bot = _Bot()
    rodar(ap.aplicar(bot, LUGARES))
    bot.no_ar[LUGARES["viral"]] = "Escrito pelo Rafael"
    # O Telegram devolve o texto com os espaços arrumados: não é mudança dele.
    bot.no_ar[LUGARES["canal"]] = ap.TEXTOS["canal"].replace("\n\n", "\n")
    monkeypatch.setattr(ap, "TEXTOS", {"canal": "Texto 2 do canal", "viral": "Texto 2 do Viral"})
    assert rodar(ap.aplicar(bot, LUGARES)) == {"canal": ap.POSTA, "viral": ap.MUDADA_A_MAO}
    assert bot.no_ar[LUGARES["canal"]] == "Texto 2 do canal" and bot.no_ar[LUGARES["viral"]] == "Escrito pelo Rafael"
    assert db.ler_config(ap.CHAVE, {})["canal"]["antes"] == DELE   # o de antes do 1º texto, o que volta
    assert _anotado()[-1] == (ap.MUDADA_A_MAO, "viral", None)
    assert rodar(ap.aplicar(bot, LUGARES)) == {}


def test_o_recusado_tenta_de_novo_e_nao_segura_os_outros():
    bot = _Bot(recusados={LUGARES["canal"]})
    assert rodar(ap.aplicar(bot, LUGARES)) == {"canal": ap.RECUSADA, "viral": ap.POSTA, "publico": ap.POSTA, "central": ap.POSTA}
    assert "canal" not in db.ler_config(ap.CHAVE, {}) and (ap.RECUSADA, "canal", 0) in _anotado()
    bot.recusados.clear()
    assert rodar(ap.aplicar(bot, LUGARES)) == {"canal": ap.POSTA}


@pytest.mark.parametrize("grupo, esperado", [(-1009, -1009), ("Não definido", None), (None, None)])
def test_o_bot_poe_nos_tres_lugares_ao_ligar(bm, monkeypatch, grupo, esperado):
    sub = bm.ler_submissao_config()
    sub["grupo_id"] = grupo
    bm.salvar_submissao_config(sub)
    db.salvar_config("autorais_config", {"destino": "-1007"})
    db.salvar_config(bm.amigos_shopee_video.CHAVE, {"grupo": -1008})
    pedidos = []

    async def aplicar(bot, lugares):
        pedidos.append(lugares)
    monkeypatch.setattr(ap, "aplicar", aplicar)
    monkeypatch.setattr(ap, "por_as_fotos", aplicar)
    rodar(bm.por_a_apresentacao_dos_canais())
    assert pedidos == [{"canal": bm.GRUPO_ID, "viral": bm.GRUPO_VIRAL_ID, "central": bm.BUSCA_GRUPO_ID, "publico": esperado},
                       {"canal": bm.GRUPO_ID, "viral": bm.GRUPO_VIRAL_ID, "central": bm.BUSCA_GRUPO_ID, "publico": esperado,
                        "autorais": -1007, "amigos": -1008}]


def test_a_foto_nova_entra_no_mesmo_dia_sem_reiniciar_o_bot(bm):
    # 25/12/2026: o deploy não reinicia ninguém por uma imagem, e o bot só conferia as fotos ao ligar.
    import inspect
    agenda = " ".join(inspect.getsource(bm.main).split())
    assert "scheduler.add_job(por_a_apresentacao_dos_canais, 'cron', hour=10, minute=16" in agenda
    assert "scheduler.add_job(por_a_apresentacao_dos_canais, 'date'" in agenda


class _ComFotos:
    """O bot com a foto de cada canal; cada foto nova ganha um id novo, como no Telegram."""

    def __init__(self, recusa=False):
        self.fotos, self.recusa, self.postas = {LUGARES["canal"]: b"dele 1", LUGARES["viral"]: b"dele 2"}, recusa, 0

    async def get_chat(self, chat):
        foto = self.fotos.get(chat)
        return SimpleNamespace(photo=foto and SimpleNamespace(big_file_id=foto, big_file_unique_id=f"id de {foto!r}"))

    async def download(self, ident):
        return io.BytesIO(ident)

    async def set_chat_photo(self, chat, foto):
        if self.recusa:
            raise RuntimeError("not enough rights")
        self.fotos[chat], self.postas = foto.data, self.postas + 1


def _da_pasta(lugar):
    with open(os.path.join(ap.PASTA_DAS_FOTOS, ap.FOTOS[lugar]), "rb") as arquivo:
        return arquivo.read()


@pytest.mark.parametrize("lugar", sorted(ap.FOTOS))
def test_a_foto_do_canal_e_quadrada_e_serve_ao_telegram(lugar):
    from PIL import Image
    foto = Image.open(os.path.join(ap.PASTA_DAS_FOTOS, ap.FOTOS[lugar]))
    assert foto.format == "JPEG" and foto.width == foto.height >= 640


def test_a_foto_nova_entra_uma_vez_guarda_a_de_antes_e_respeita_a_do_rafael(monkeypatch, tmp_path):
    bot = _ComFotos()
    assert rodar(ap.por_as_fotos(bot, OS_DOIS)) == {"canal": ap.POSTA, "viral": ap.POSTA}
    assert bot.fotos == {LUGARES[lugar]: _da_pasta(lugar) for lugar in ("canal", "viral")}
    assert rodar(ap.por_as_fotos(bot, OS_DOIS)) == {} and bot.postas == 2       # o próximo restart não mexe
    # Uma foto nossa nova não tira a que o Rafael pôs por cima, e a de antes guardada continua a dele.
    bot.fotos[LUGARES["viral"]] = b"a que o Rafael trocou"
    for lugar in ap.FOTOS:
        (tmp_path / ap.FOTOS[lugar]).write_bytes(f"nova do {lugar}".encode())
    monkeypatch.setattr(ap, "PASTA_DAS_FOTOS", str(tmp_path))
    assert rodar(ap.por_as_fotos(bot, OS_DOIS)) == {"canal": ap.POSTA, "viral": ap.MUDADA_A_MAO}
    assert bot.fotos == {LUGARES["canal"]: b"nova do canal", LUGARES["viral"]: b"a que o Rafael trocou"}
    # "Volta": a foto que estava lá antes da 1ª nossa.
    monkeypatch.setattr(ap, "FOTOS", {"canal": ap.ANTES})
    assert rodar(ap.por_as_fotos(bot, OS_DOIS)) == {"canal": ap.POSTA} and bot.fotos[LUGARES["canal"]] == b"dele 1"
    assert rodar(ap.por_as_fotos(bot, OS_DOIS)) == {}
    assert _anotado() == [(ap.POSTA, "canal:foto", 1), (ap.POSTA, "viral:foto", 1), (ap.POSTA, "canal:foto", 1),
                          (ap.MUDADA_A_MAO, "viral:foto", None), (ap.POSTA, "canal:foto", 1)]


def test_cada_canal_e_grupo_do_rafael_tem_a_foto_dele_e_a_de_antes_guardada():
    # "Se caso você optar por mudar a foto dos outros grupos também, [...] pode mudar" e "não é para deletar nenhuma logo" (26/12/2026).
    lugares, bot = {lugar: -(100 + n) for n, lugar in enumerate(ap.FOTOS)}, _ComFotos()
    bot.fotos = {chat: f"dele {lugar}".encode() for lugar, chat in lugares.items() if lugar != "autorais"}
    assert rodar(ap.por_as_fotos(bot, lugares)) == dict.fromkeys(ap.FOTOS, ap.POSTA)
    assert bot.fotos == {chat: _da_pasta(lugar) for lugar, chat in lugares.items()} and len(set(bot.fotos.values())) == 6
    antes = db.ler_config(ap.CHAVE_DAS_FOTOS, {})
    assert {lugar: base64.b64decode(foto).decode() for lugar, foto in antes.items()} == {
        lugar: f"dele {lugar}" for lugar in ap.FOTOS if lugar != "autorais"}


def test_o_aviso_da_foto_trocada_pelo_bot_sai_do_grupo(bm, monkeypatch):
    """O "alterou a foto do grupo" do próprio bot passa pela trava só para ser apagado; o de outra pessoa continua barrado."""
    from aiogram import types
    apagadas = []

    async def apagar(self, *a, **kw):
        apagadas.append(self.message_id)
    monkeypatch.setattr(types.Message, "delete", apagar)
    grupo = types.Chat(id=-100777, type="supergroup", title="Amigos")
    foto = [types.PhotoSize(file_id="f", file_unique_id="u", width=640, height=640)]

    def aviso(numero, quem, **campos):
        return types.Update(update_id=numero, message=types.Message(
            message_id=numero, date=datetime.now(), chat=grupo, from_user=types.User(id=quem, is_bot=quem == bm.bot.id, first_name="B"),
            **campos))
    fixada = types.Message(message_id=5, date=datetime.now(), chat=grupo, text="🎬")
    rodar(bm.dp.feed_update(bm.bot, aviso(1, bm.bot.id, new_chat_photo=foto)))
    rodar(bm.dp.feed_update(bm.bot, aviso(2, bm.bot.id, pinned_message=fixada)))
    rodar(bm.dp.feed_update(bm.bot, aviso(3, 7, new_chat_photo=foto)))
    rodar(bm.dp.feed_update(bm.bot, aviso(4, bm.bot.id, text="outra coisa")))
    assert apagadas == [1, 2]


def test_a_foto_recusada_tenta_de_novo_e_a_de_antes_continua_guardada():
    bot = _ComFotos(recusa=True)
    assert rodar(ap.por_as_fotos(bot, OS_DOIS)) == {"canal": ap.RECUSADA, "viral": ap.RECUSADA}
    assert bot.fotos[LUGARES["canal"]] == b"dele 1" and (ap.RECUSADA, "canal:foto", 0) in _anotado()
    bot.recusa = False
    # A que entrou e não foi confirmada (a resposta do Telegram se perdeu) não vira a "de antes".
    bot.fotos[LUGARES["canal"]] = b"a nossa, sem a confirmacao"
    assert rodar(ap.por_as_fotos(bot, OS_DOIS)) == {"canal": ap.POSTA, "viral": ap.POSTA}
    antes = db.ler_config(ap.CHAVE_DAS_FOTOS, {})
    assert {lugar: base64.b64decode(foto) for lugar, foto in antes.items()} == {"canal": b"dele 1", "viral": b"dele 2"}


def test_o_canal_sem_foto_ganha_a_nossa_e_o_sem_endereco_fica_de_fora():
    bot = _ComFotos()
    bot.fotos.pop(LUGARES["canal"])
    assert rodar(ap.por_as_fotos(bot, {"canal": LUGARES["canal"], "viral": None})) == {"canal": ap.POSTA}
    assert db.ler_config(ap.CHAVE_DAS_FOTOS, {}) == {} and bot.fotos[LUGARES["viral"]] == b"dele 2"


@pytest.mark.parametrize("lugar", sorted(ap.NOMES))
def test_o_nome_tem_a_palavra_da_busca_e_nao_o_da_shopee(lugar):
    # Escolha do Rafael (P454): em 15 buscas do Telegram, nenhum canal dele aparecia, porque os nomes não tinham "vídeos".
    assert ap.NOMES[lugar].lower().startswith("vídeos ") and "shopee" not in ap.NOMES[lugar].lower()
    assert len(ap.NOMES[lugar]) <= 128


def test_o_nome_novo_entra_uma_vez_guarda_o_de_antes_e_respeita_o_do_rafael():
    bot = _Bot()
    estados = rodar(ap.aplicar(bot, LUGARES))
    assert {item for item in estados if item.endswith(":nome")} == {"canal:nome", "viral:nome"}
    assert bot.nomes == {LUGARES["canal"]: ap.NOMES["canal"], LUGARES["viral"]: ap.NOMES["viral"],
                         LUGARES["publico"]: "Acervo publico", LUGARES["central"]: "Acervo central"}
    guardado = db.ler_config(ap.CHAVE, {})
    assert (guardado["viral:nome"]["antes"], guardado["viral"]["antes"]) == ("Acervo viral", DELE)
    bot.nomes[LUGARES["viral"]] = "O nome que o Rafael pôs"
    assert rodar(ap.aplicar(bot, LUGARES)) == {} and bot.nomes[LUGARES["viral"]] == "O nome que o Rafael pôs"


def test_o_nome_recusado_tenta_de_novo_sem_segurar_a_descricao():
    bot = _Bot()

    async def recusa(_chat, _nome):
        raise RuntimeError("not enough rights")
    certo, bot.set_chat_title = bot.set_chat_title, recusa
    assert rodar(ap.aplicar(bot, {"viral": LUGARES["viral"]})) == {"viral": ap.POSTA, "viral:nome": ap.RECUSADA}
    bot.set_chat_title = certo
    assert rodar(ap.aplicar(bot, {"viral": LUGARES["viral"]})) == {"viral:nome": ap.POSTA}


def test_sem_o_grupo_publico_os_outros_entram():
    bot = _Bot()
    assert rodar(ap.aplicar(bot, dict(LUGARES, publico=None))) == {"canal": ap.POSTA, "viral": ap.POSTA, "central": ap.POSTA}


# --- A mensagem fixada "Comece por aqui" ---

DIA = datetime(2026, 12, 23, 10, 19)
DOIS = {"canal": LUGARES["canal"], "viral": LUGARES["viral"]}


class _BotDoAlto:
    """O bot com as mensagens de cada canal e a fixada no alto; recusa a fixação nos de "recusados"."""

    def __init__(self, recusados=()):
        self.mensagens, self.no_alto, self.recusados, self.sem_som, self.numero = {}, {}, set(recusados), [], 100

    async def get_chat(self, chat):
        fixada = self.no_alto.get(chat)
        return SimpleNamespace(pinned_message=SimpleNamespace(message_id=fixada) if fixada else None)

    async def send_message(self, chat, texto, parse_mode, reply_markup, disable_web_page_preview, disable_notification):
        self.numero += 1
        self.mensagens[(chat, self.numero)] = (texto, reply_markup)
        self.sem_som.append(disable_notification)
        return SimpleNamespace(message_id=self.numero)

    async def pin_chat_message(self, chat_id, message_id, disable_notification):
        if chat_id in self.recusados:
            raise RuntimeError("not enough rights")
        self.no_alto[chat_id] = message_id
        self.sem_som.append(disable_notification)

    async def unpin_chat_message(self, chat_id, message_id):
        self.sem_som.append(("solta", message_id))

    async def delete_message(self, chat_id, message_id):
        del self.mensagens[(chat_id, message_id)]

    async def edit_message_text(self, texto, chat_id, message_id, parse_mode, reply_markup, disable_web_page_preview):
        self.mensagens[(chat_id, message_id)] = (texto, reply_markup)


async def _botoes(lugar):
    return f"botões do {lugar}"


def _fixar(bot, dias=0):
    return rodar(ap.fixar_o_comeco(bot, DOIS, _botoes, agora=DIA + timedelta(days=dias)))


@pytest.mark.parametrize("lugar", sorted(ap.COMECO))
def test_o_comeco_diz_como_usar_e_para_onde_ir(lugar):
    texto = ap.COMECO[lugar]
    assert texto.startswith("📌 <b>COMECE POR AQUI</b>") and texto.count("<b>") == texto.count("</b>")
    assert "t.me/GrupoPublicoAfiliados" in texto and len(texto) < 1200
    # Só o Viral apaga os vídeos com 7 dias, e só ele diz isso.
    assert ("7 dias" in texto) is (lugar == "viral")


def test_cada_lugar_diz_so_o_que_tem(bm):
    # Em 23/12/2026, três textos punham o buscador de produtos no Grupo Público; ele fica na Central de Achadinhos VIP.
    from downloader_bot import CANAIS_OBRIGATORIOS
    central = next(link for ident, _nome, link in CANAIS_OBRIGATORIOS if ident == bm.BUSCA_GRUPO_ID)
    # O da própria Central não leva o endereço dela, que o Telegram já mostra ao lado.
    textos = [texto for lugar, texto in ap.TEXTOS.items() if lugar != "central"]
    textos += [*ap.COMECO.values(), *bm.rotinas.PARA_UM_AMIGO.values()]
    linhas = [linha for texto in textos for linha in texto.split("\n") if "buscador" in linha.lower()]
    assert linhas and all(central.removeprefix("https://") in linha for linha in linhas)
    assert not any("produtos" in linha for texto in textos for linha in texto.split("\n") if "GrupoPublicoAfiliados" in linha)


def test_o_comeco_entra_fixado_sem_som_e_uma_vez():
    bot = _BotDoAlto()
    assert _fixar(bot) == {"canal": ap.FIXADA, "viral": ap.FIXADA}
    assert bot.mensagens == {(LUGARES["canal"], 101): (ap.COMECO["canal"], "botões do canal"),
                             (LUGARES["viral"], 102): (ap.COMECO["viral"], "botões do viral")}
    assert bot.no_alto == {LUGARES["canal"]: 101, LUGARES["viral"]: 102} and bot.sem_som == [True] * 4
    assert _fixar(bot) == {} and _fixar(bot, dias=5) == {} and len(bot.mensagens) == 2


def test_so_o_do_viral_e_trocado_antes_do_autoexcluir():
    bot = _BotDoAlto()
    _fixar(bot)
    assert _fixar(bot, dias=6) == {"viral": ap.RENOVADA}
    assert bot.no_alto == {LUGARES["canal"]: 101, LUGARES["viral"]: 103} and bot.sem_som[-1] == ("solta", 102)
    # O bot ficou desligado e o Telegram já apagou a dele: entra outra, sem achar que o Rafael a tirou.
    del bot.no_alto[LUGARES["viral"]]
    assert _fixar(bot, dias=14) == {"viral": ap.RENOVADA} and bot.no_alto[LUGARES["viral"]] == 104


def test_a_mensagem_fixada_do_rafael_fica_e_a_que_ele_tirou_nao_volta():
    bot = _BotDoAlto()
    bot.no_alto[LUGARES["canal"]] = 7
    assert _fixar(bot) == {"canal": ap.OUTRA_FIXADA, "viral": ap.FIXADA}
    assert _fixar(bot, dias=1) == {} and bot.no_alto[LUGARES["canal"]] == 7
    del bot.no_alto[LUGARES["canal"]]
    assert _fixar(bot, dias=2) == {"canal": ap.FIXADA}
    bot.no_alto.clear()
    assert _fixar(bot, dias=3) == {"canal": ap.TIRADA_A_MAO, "viral": ap.TIRADA_A_MAO}
    assert _fixar(bot, dias=30) == {} and bot.no_alto == {}


def test_o_texto_novo_entra_na_mesma_mensagem(monkeypatch):
    bot = _BotDoAlto()
    _fixar(bot)
    monkeypatch.setattr(ap, "COMECO", {"canal": "Texto 2", "viral": ap.COMECO["viral"]})
    assert _fixar(bot, dias=1) == {"canal": ap.ACERTADA}
    assert bot.mensagens[(LUGARES["canal"], 101)][0] == "Texto 2" and len(bot.mensagens) == 2
    assert _fixar(bot, dias=2) == {}


def test_a_que_nao_deu_para_fixar_sai_do_canal_e_tenta_de_novo_depois():
    bot = _BotDoAlto(recusados={LUGARES["canal"]})
    assert _fixar(bot) == {"canal": ap.RECUSADA, "viral": ap.FIXADA}
    assert [chat for chat, _id in bot.mensagens] == [LUGARES["viral"]]
    assert _fixar(bot, dias=1) == {}             # a mesma recusa não enche o registro
    bot.recusados.clear()
    assert _fixar(bot, dias=2) == {"canal": ap.FIXADA}


@pytest.mark.parametrize("link, convertido, quantos", [
    ("https://s.shopee.com.br/cupons", "https://s.shopee.com.br/meu", 3),
    ("https://s.shopee.com.br/cupons", "https://s.shopee.com.br/cupons", 2),     # não converteu: vai sem o botão
    ("", "", 2)])
def test_os_botoes_do_comeco(bm, monkeypatch, link, convertido, quantos):
    pedidos = []

    async def converter(original, etiquetas, avisar_falha=True):
        pedidos.append((original, etiquetas))
        return convertido
    monkeypatch.setattr(bm.api_shopee, "converter_link_shopee", converter)
    monkeypatch.setattr(bm, "link_da_isca", lambda tipo: link)
    botoes = [linha[0] for linha in rodar(bm.teclado_do_comeco("viral")).inline_keyboard]
    assert len(botoes) == quantos and "WhatsApp" in botoes[0].text and "acervo_viral_shopee" in botoes[0].url
    if quantos == 3:
        assert botoes[-1].url == convertido and pedidos == [(link, [bm.api_shopee.ETIQUETA_ISCA, "viral"])]


def test_o_bot_fixa_o_comeco_nos_dois_canais(bm, monkeypatch):
    pedidos = []

    async def fixar(_bot, lugares, teclado_de):
        pedidos.append((lugares, teclado_de))
    monkeypatch.setattr(ap, "fixar_o_comeco", fixar)
    rodar(bm.por_o_comeco_dos_canais())
    assert pedidos == [({"canal": bm.GRUPO_ID, "viral": bm.GRUPO_VIRAL_ID}, bm.teclado_do_comeco)]


CONVITE = "https://s.shopee.com.br/CONVITE"


def _guardar_o_convite(dados):
    from cryptography.fernet import Fernet
    chave = Fernet.generate_key()
    return ap.guardar_a_indicacao(Fernet(chave).encrypt(json.dumps(dados).encode()).decode(), chave)


@pytest.mark.parametrize("dados, guarda", [
    ({"link": CONVITE}, True), ({"link": "https://outro.site/abc"}, False), ({}, False), ([CONVITE], False)])
def test_so_um_link_da_shopee_vira_o_convite(dados, guarda):
    assert (_guardar_o_convite(dados) == "") is guarda
    assert ap.link_da_indicacao() == (CONVITE if guarda else "")


@pytest.mark.parametrize("lugar", sorted(ap.COMECO))
def test_o_convite_para_ser_afiliado_diz_que_ele_ganha_e_so_aparece_com_o_link(lugar):
    assert ap.texto_do_comeco(lugar) == ap.COMECO[lugar]
    _guardar_o_convite({"link": CONVITE})
    texto = ap.texto_do_comeco(lugar)
    assert "me dá uma ajuda" in texto and texto.count("<b>") == texto.count("</b>") and len(texto) < 1200
    # O link vai só no botão, e a linha fica antes do pedido de mandar o canal a alguém.
    assert CONVITE not in texto and texto.index("Ainda não é afiliado") < texto.index("Conhece alguém que divulga?")


def test_o_convite_entra_na_mensagem_que_ja_esta_fixada_e_no_ultimo_botao(bm, monkeypatch):
    bot = _BotDoAlto()
    _fixar(bot)
    _guardar_o_convite({"link": CONVITE})
    assert _fixar(bot, dias=1) == {"canal": ap.ACERTADA, "viral": ap.ACERTADA} and len(bot.mensagens) == 2
    assert all("Ainda não é afiliado" in texto for texto, _teclado in bot.mensagens.values()) and _fixar(bot, dias=2) == {}
    monkeypatch.setattr(bm, "link_da_isca", lambda tipo: "")
    ultimo = rodar(bm.teclado_do_comeco("canal")).inline_keyboard[-1][0]
    assert (ultimo.text, ultimo.url) == (ap.BOTAO_DA_INDICACAO, CONVITE)
