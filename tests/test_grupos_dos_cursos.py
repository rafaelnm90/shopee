"""Os grupos do Telegram dos cursos, em que a conta do Rafael entra só para o Claude ler (P486 2, 01/01/2027)."""
import json
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest
from cryptography.fernet import Fernet
from telethon import errors, functions, types

import avisar_rafael
import db
import grupos_dos_cursos as gc
import olhar_canais as oc
import registro_admins
from conftest import rodar
from test_olhar_canais import _foto

RAFAEL, PROFESSORA, ALUNA, OUTRA = 77, 500, 901, 902
COMUNIDADE, AVISOS = "https://t.me/+comunidade_1234", "https://t.me/+avisos_12345678"


@pytest.fixture(autouse=True)
def pasta(tmp_path, monkeypatch):
    monkeypatch.setattr(oc, "PASTA", str(tmp_path / "olhar"))
    monkeypatch.setattr(oc.time, "sleep", lambda _s: None)
    monkeypatch.setattr(gc, "ESPERA_ENTRE_GRUPOS", 0)
    registro_admins.inicializar_tabelas()
    return tmp_path


@pytest.fixture
def privado(monkeypatch):
    """O que foi ao privado do Rafael: [(o arquivo da capa ou None, a legenda)]."""
    idas = []
    monkeypatch.setattr(avisar_rafael, "mandar_foto", lambda caminho, legenda="": idas.append((caminho, legenda)) or True)
    monkeypatch.setattr(avisar_rafael, "mandar_texto", lambda texto: idas.append((None, texto)) or True)
    return idas


def _canal(ident, titulo, **mais):
    return types.Channel(id=ident, title=titulo, photo=types.ChatPhotoEmpty(), date=datetime.now(timezone.utc), **mais)


def _msg(ident, texto="", dias=1, de=ALUNA, **mais):
    return N(**{**dict(id=ident, message=texto, date=datetime.now(timezone.utc) - timedelta(days=dias), sender_id=de, sender=None,
                       video=None, photo=None, sticker=None, voice=None, audio=None, document=None, poll=None, action=None, file=None,
                       views=None, reactions=None, reply_markup=None, reply_to=None, entities=None, edit_date=None), **mais})


class Conta:
    """A conta principal: os convites {marca: conversa ou o erro}, em quais ela já está, e as mensagens de cada conversa."""

    def __init__(self, convites=None, mensagens=None, ja_esta=(), com_capa=True, cobra=()):
        self.convites, self.mensagens, self.ja_esta = convites or {}, mensagens or {}, set(ja_esta)
        self.com_capa, self.cobra, self.pedidos, self.baixados = com_capa, set(cobra), [], []

    async def __call__(self, pedido):
        self.pedidos.append(pedido)
        if isinstance(pedido, functions.messages.CheckChatInviteRequest):
            conversa = self.convites.get(pedido.hash)
            if conversa is None:
                raise errors.InviteHashExpiredError(pedido)
            if pedido.hash in self.ja_esta:
                return types.ChatInviteAlready(chat=conversa)
            preco = types.StarsSubscriptionPricing(period=30, amount=50) if pedido.hash in self.cobra else None
            return types.ChatInvite(title="Grupo", photo=types.PhotoEmpty(id=1), participants_count=3, color=1,
                                    subscription_pricing=preco)
        if isinstance(pedido, functions.messages.ImportChatInviteRequest):
            if pedido.hash == "precisa_do_ok":
                raise errors.InviteRequestSentError(pedido)
            if pedido.hash != "pede_outro_passo":
                self.ja_esta.add(pedido.hash)
            return types.messages.ChatInviteJoinResultOk(updates=types.UpdatesTooLong())
        if isinstance(pedido, functions.account.UpdateNotifySettingsRequest):
            return True
        raise ValueError("não é canal")

    async def get_me(self):
        return N(id=RAFAEL)

    async def get_entity(self, chat_id):
        for conversa in self.convites.values():
            if str(chat_id).endswith(str(conversa.id)):
                return conversa
        raise ValueError("sem acesso")

    async def get_input_entity(self, conversa):
        return types.InputPeerChannel(conversa.id, 1)

    async def get_messages(self, conversa, limit=None, ids=None):
        dela = self.mensagens.get(conversa.id, [])
        # Como no Telethon: pelos números, uma por número, None na que não existe mais.
        return dela[:limit] if ids is None else [next((m for m in dela if m.id == ident), None) for ident in ids]

    async def iter_messages(self, conversa, limit=None, filter=None):
        for m in ([] if filter else self.mensagens.get(conversa.id, [])[:limit]):
            yield m

    async def get_participants(self, conversa, filter=None):
        return [N(id=PROFESSORA)]

    async def download_profile_photo(self, conversa, file=None):
        if not self.com_capa:
            return None
        with open(file, "wb") as arquivo:
            arquivo.write(_foto())
        return file

    async def download_media(self, mensagem, file=None, thumb=None):
        if file is bytes:
            return _foto()
        self.baixados.append(mensagem.id)
        with open(file, "wb") as arquivo:
            arquivo.write(b"o arquivo")
        return file

    def feitos(self, tipo):
        return [pedido for pedido in self.pedidos if isinstance(pedido, tipo)]


def _grupos_md():
    with open(os.path.join(oc.PASTA, "grupos.md"), encoding="utf-8") as arquivo:
        return arquivo.read()


def _atender(conta, **mais):
    oc.pedir(oc.CURSOS, **mais)
    return rodar(oc.atender(conta))


def _dois_grupos():
    return {"comunidade_1234": _canal(11, "Comunidade", megagroup=True), "avisos_12345678": _canal(22, "Avisos", broadcast=True)}


def test_entra_pelos_convites_tira_o_som_e_manda_a_capa_de_cada_grupo_ao_rafael(privado):
    conta = Conta(_dois_grupos(), {11: [_msg(40, "oi")], 22: [_msg(7, "aula hoje às 14h", de=None)]})
    assert _atender(conta, convites=[COMUNIDADE, AVISOS], desde="2026-12-07") == oc.PRONTO
    assert [p.hash for p in conta.feitos(functions.messages.ImportChatInviteRequest)] == ["comunidade_1234", "avisos_12345678"]
    sem_som = conta.feitos(functions.account.UpdateNotifySettingsRequest)
    assert [p.peer.peer.channel_id for p in sem_som] == [11, 22]
    assert all(p.settings.mute_until == gc.SEM_SOM_PARA_SEMPRE for p in sem_som)
    assert len(bytes(sem_som[0])) > 20                                  # o pedido sai de verdade, com a data que o Telegram aceita
    assert [os.path.basename(capa) for capa, _legenda in privado] == ["grupo_1_capa.jpg", "grupo_2_capa.jpg"]
    assert "Comunidade" in privado[0][1] and "pasta Vendas" in privado[0][1] and "https://t.me/c/11/40" in privado[0][1]
    assert "Entrei com a sua conta" in privado[0][1] and "Avisos" in privado[1][1]
    assert {grupo["nome"] for grupo in gc.conhecidos().values()} == {"Comunidade", "Avisos"}
    guardado = db.ler_config(oc.CHAVE)
    assert "convites" not in guardado and guardado["contas"]["entrou"] == 2 and guardado["contas"]["capas"] == 2


def test_na_segunda_vez_nao_entra_de_novo_nem_repete_a_capa_e_le_so_o_que_chegou_depois(privado):
    conta = Conta(_dois_grupos(), {11: [_msg(40, "a mensagem velha")]})
    _atender(conta, convites=[COMUNIDADE], desde="2026-12-07")
    assert "a mensagem velha" in _grupos_md()
    conta.mensagens[11].insert(0, _msg(41, "a mensagem nova", dias=-1))
    assert _atender(conta) == oc.PRONTO
    assert "a mensagem nova" in _grupos_md() and "a mensagem velha" not in _grupos_md()
    assert len(conta.feitos(functions.messages.ImportChatInviteRequest)) == 1 and len(privado) == 1


def test_o_convite_que_cobra_que_venceu_ou_que_espera_o_ok_nunca_vira_entrada(privado):
    conta = Conta({"cobra_para_entrar": _canal(5, "Pago"), "precisa_do_ok": _canal(6, "Com aprovação"),
                   "pede_outro_passo": _canal(7, "Com página")}, cobra=["cobra_para_entrar"])
    convites = [f"https://t.me/+{marca}" for marca in ("cobra_para_entrar", "precisa_do_ok", "pede_outro_passo", "ja_venceu_este")]
    assert _atender(conta, convites=convites) == oc.PRONTO
    assert [p.hash for p in conta.feitos(functions.messages.ImportChatInviteRequest)] == ["precisa_do_ok", "pede_outro_passo"]
    assert not gc.conhecidos() and not privado and db.ler_config(oc.CHAVE)["contas"]["sem_entrar"] == 4
    assert all(porque in _grupos_md() for porque in (gc.PAGO, gc.ESPERA_O_OK, gc.NAO_ENTROU, gc.VENCIDO))


def test_a_conta_que_ja_estava_no_grupo_nao_entra_outra_vez_e_a_mensagem_diz_isso(privado):
    conta = Conta(_dois_grupos(), {11: [_msg(1, "oi")]}, ja_esta=["comunidade_1234"], com_capa=False)
    _atender(conta, convites=[COMUNIDADE], desde="2026-12-07")
    assert not conta.feitos(functions.messages.ImportChatInviteRequest)
    assert privado[0][0] is None and "já estava" in privado[0][1]       # o grupo sem foto vai só com o nome


def test_a_leitura_traz_o_texto_inteiro_os_links_e_quem_ensina_sem_o_nome_de_ninguem(privado):
    comprido = "dica " * 500
    link = types.MessageEntityTextUrl(offset=0, length=4, url="https://exemplo.com/aula")
    botao = N(rows=[N(buttons=[N(text="Abrir", url="https://exemplo.com/botao")])])
    enquete = N(poll=N(question=N(text="Que horas?"), answers=[N(text=N(text="De manhã")), N(text=N(text="À noite"))]))
    conta = Conta(_dois_grupos(), {11: [
        _msg(9, "e o cupom?", de=OUTRA), _msg(8, "", de=PROFESSORA, poll=enquete), _msg(7, "tenho dúvida", de=ALUNA),
        _msg(6, comprido, de=PROFESSORA, entities=[link], reply_markup=botao),
        _msg(5, "voltei", de=ALUNA, reply_to=N(forum_topic=False, reply_to_msg_id=4)), _msg(3, "antes da data", dias=400)]})
    _atender(conta, convites=[COMUNIDADE], desde="2026-12-07" if datetime.now().year == 2026 else
             (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"))
    texto = _grupos_md()
    assert comprido.strip() in texto and "antes da data" not in texto
    assert "links: https://exemplo.com/aula https://exemplo.com/botao" in texto
    assert "enquete: Que horas? / De manhã / À noite" in texto and "responde a #4" in texto
    linhas = [linha for linha in texto.split("\n") if linha.startswith("#") and " | " in linha]
    assert [linha.split(" | ")[1] for linha in linhas] == ["aluna 1", "quem ensina", "aluna 1", "quem ensina", "aluna 2"]
    assert str(ALUNA) not in texto and str(PROFESSORA) not in texto


def _com_arquivos():
    return [_msg(6, "a foto", photo=True), _msg(5, "", document=True, file=N(size=900, mime_type="application/pdf", ext=".pdf", name="guia.pdf")),
            _msg(4, "", voice=True, file=N(size=800, mime_type="audio/ogg", ext=".oga", name=None)),
            _msg(3, "", video=True, file=N(size=5000, mime_type="video/mp4", ext=".mp4", name=None, duration=40, width=720, height=1280)),
            _msg(2, "", document=True, file=N(size=700, mime_type="application/zip", ext=".zip", name="pacote.zip"))]


def test_as_fotos_o_pdf_e_o_audio_vem_no_pacote_e_o_video_so_quando_o_pedido_o_nomeia(privado):
    conta = Conta(_dois_grupos(), {11: _com_arquivos()})
    _atender(conta, convites=[COMUNIDADE], desde=(datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"))
    assert sorted(conta.baixados) == [4, 5]
    assert {"grupo_1_fotos_01.jpg", "grupo_1_5.pdf", "grupo_1_4.oga", "grupo_1_capas_1.jpg"} <= set(os.listdir(oc.PASTA))
    assert "arquivo (guia.pdf) | veio em grupo_1_5.pdf" in _grupos_md() and "arquivo (pacote.zip)" in _grupos_md()
    conta.baixados.clear()
    _atender(conta, trazer={"1": [3]}, desde=(datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"))
    assert conta.baixados[0] == 3 and "grupo_1_3.mp4" in os.listdir(oc.PASTA)


def test_o_arquivo_de_uma_mensagem_de_antes_da_leitura_vem_pelo_numero(privado):
    # 01/01/2027, 12h09: os grupos lidos, o pedido dos vídeos de 07/12 pelo número voltou com zero arquivo.
    conta = Conta(_dois_grupos(), {11: _com_arquivos()})
    _atender(conta, convites=[COMUNIDADE], desde=(datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"))
    conta.baixados.clear()
    _atender(conta, trazer={"1": [3, 99]})
    assert conta.baixados == [3] and "grupo_1_3.mp4" in os.listdir(oc.PASTA)
    assert "0 mensagem(ns)" in _grupos_md() and "#3 " in _grupos_md() and "veio em grupo_1_3.mp4" in _grupos_md()


def test_o_pacote_nao_passa_do_tamanho(privado, monkeypatch):
    monkeypatch.setattr(gc, "TAMANHO_DO_PACOTE", 1000)
    conta = Conta(_dois_grupos(), {11: _com_arquivos()})
    _atender(conta, convites=[COMUNIDADE], desde=(datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"))
    assert conta.baixados == [5]                                        # o áudio não cabe junto do PDF


def test_o_grupo_que_o_dono_protege_traz_so_o_texto(privado):
    conta = Conta({"comunidade_1234": _canal(11, "Comunidade", noforwards=True)}, {11: _com_arquivos()})
    _atender(conta, convites=[COMUNIDADE], desde=(datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"))
    assert not conta.baixados and gc.PROTEGIDO in _grupos_md() and "a foto" in _grupos_md()
    assert sorted(os.listdir(oc.PASTA)) == ["grupo_1_capa.jpg", "grupos.md"]


def test_a_capa_que_nao_sai_nao_impede_a_leitura_e_vai_na_vez_seguinte(privado, monkeypatch):
    def caiu(*_a):
        raise OSError("sem rede")
    bom = avisar_rafael.mandar_foto
    monkeypatch.setattr(avisar_rafael, "mandar_foto", caiu)
    conta = Conta(_dois_grupos(), {11: [_msg(1, "oi")]})
    assert _atender(conta, convites=[COMUNIDADE], desde="2026-12-07") == oc.PRONTO
    assert "oi" in _grupos_md() and db.ler_config(oc.CHAVE)["contas"]["capas"] == 0
    monkeypatch.setattr(avisar_rafael, "mandar_foto", bom)
    _atender(conta)
    assert len(privado) == 1


def test_a_conversa_que_nao_abre_nao_derruba_as_outras(privado):
    conta = Conta(_dois_grupos(), {11: [_msg(1, "oi")], 22: [_msg(2, "aviso")]})
    _atender(conta, convites=[COMUNIDADE, AVISOS], desde="2026-12-07")
    del conta.convites["comunidade_1234"]
    assert _atender(conta, desde="2026-12-07") == oc.PRONTO
    assert "1. Comunidade: não abriu (ValueError)" in _grupos_md() and "aviso" in _grupos_md()


CHAVE = Fernet.generate_key()


def _cifrado(dados):
    return Fernet(CHAVE).encrypt(json.dumps(dados).encode()).decode()


def test_o_pedido_cifrado_so_leva_convite_de_grupo_do_telegram_data_e_numeros():
    assert gc.abrir_o_pedido(_cifrado({"convites": [COMUNIDADE], "desde": "2026-12-07", "trazer": {"1": [3, "4"]}}), CHAVE) == {
        "convites": [COMUNIDADE], "desde": "2026-12-07", "trazer": {"1": [3, 4]}}
    for ruim in ({"convites": ["https://exemplo.com/+abcdefghijk"]}, {"convites": ["https://t.me/canal_aberto"]}, {}, [1],
                 {"convites": [COMUNIDADE] * (gc.CONVITES_POR_PEDIDO + 1)}, {"desde": "7/12"}, {"trazer": {"1": ["x"]}}, {"trazer": [3]}):
        with pytest.raises(gc.PedidoRecusado):
            gc.abrir_o_pedido(_cifrado(ruim), CHAVE)
    with pytest.raises(gc.PedidoRecusado):
        gc.abrir_o_pedido("isto não é cifrado", CHAVE)


def test_o_log_publico_do_pedido_dos_cursos_so_tem_contagens(monkeypatch, capsys):
    import registro_privado
    monkeypatch.setattr(registro_privado, "chave", lambda caminho=None: CHAVE)
    pedidos = []
    monkeypatch.setattr(oc, "pedir", lambda tipo, horas, **mais: pedidos.append((tipo, mais)) or "1")
    monkeypatch.setattr(oc, "esperar", lambda numero, *_: {"estado": oc.PRONTO, "contas": {"conversas": 2, "entrou": 2, "capas": 2}})
    assert oc.main(["cursos", _cifrado({"convites": [COMUNIDADE]})]) == 0 and oc.main(["cursos"]) == 0
    assert pedidos == [(oc.CURSOS, {"convites": [COMUNIDADE]}), (oc.CURSOS, {})]
    assert oc.main(["cursos", "x"]) == 1
    dito = capsys.readouterr().out
    assert dito.count("Pronto: 2 conversa(s), 2 em que a conta entrou, 2 capa(s) no privado do Rafael\n") == 2
    assert "Recusado" in dito and "comunidade" not in dito and "t.me" not in dito


def test_o_workflow_so_leva_ao_servidor_as_letras_de_um_texto_cifrado():
    with open(os.path.join(os.path.dirname(oc.__file__), ".github/workflows/olhar_canais.yml"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert "vendidos, cursos, apagar]" in texto and "tr -dc 'A-Za-z0-9_=-'" in texto
    assert set(_cifrado({"desde": "2026-12-07"})) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_=-")
