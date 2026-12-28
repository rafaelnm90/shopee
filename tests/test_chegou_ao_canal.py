"""
chegou_ao_canal: o post que o Telegram recebeu quando a rede caiu no meio do envio do bot, achado pela conta principal, e a faxina das
3h que não perde a mensagem que não saiu (a pergunta do Rafael de 27/12/2026, sobre o texto de 10/12 que ficou no Canal Afiliados).
"""
import asyncio
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError, TelegramRetryAfter
from cryptography.fernet import Fernet
from telethon.tl.types import MessageMediaPhoto, MessageMediaWebPage, WebPageEmpty

import chegou_ao_canal as cc
import db
from conftest import RAIZ, consultar, rodar

CANAL = -1003909405581
CONVITE = "Conheçam o canal do meu parceiro! Ele tem um Acervo Viral incrível, vale conferir. 🚀"


def _mensagem(numero, texto, quando=None, media=None, topico=None, fixada=False):
    resposta = SimpleNamespace(forum_topic=True, reply_to_top_id=None, reply_to_msg_id=topico) if topico else None
    return SimpleNamespace(id=numero, raw_text=texto, date=datetime.fromtimestamp(quando or time.time(), timezone.utc), media=media,
                           reply_to=resposta, pinned=fixada)


class Conta:
    """A conta principal: os canais dele, da mensagem mais nova para a mais velha, como o Telethon dá."""

    def __init__(self, **canais):
        self.canais = {int(nome.strip("c")) * -1: mensagens for nome, mensagens in canais.items()}
        self.fora, self.apagadas, self.recusa = 0, [], False

    async def get_entity(self, chat):
        if self.fora:
            self.fora -= 1
            raise ConnectionError("sem rede")
        return chat

    async def iter_messages(self, chat, limit=None, offset_date=None):
        mensagens = sorted(self.canais.get(chat, []), key=lambda m: m.date, reverse=True)
        for mensagem in [m for m in mensagens if offset_date is None or m.date < offset_date][:limit]:
            yield mensagem

    async def delete_messages(self, chat, numeros):
        if self.recusa:
            raise PermissionError("sem o poder de apagar")
        self.apagadas += numeros
        self.canais[chat] = [m for m in self.canais.get(chat, []) if m.id not in numeros]


@pytest.fixture
def sem_esperar(monkeypatch):
    """Os segundos de espera passam na hora, com a vez passada a quem mais espera, e o bot espera a conta principal."""
    monkeypatch.setattr(cc, "ESPERA_DO_BOT", 45)
    dormir = asyncio.sleep

    async def rapido(_segundos):
        await dormir(0)
    monkeypatch.setattr(asyncio, "sleep", rapido)


async def _com_a_conta(conta, tarefa):
    """A tarefa do bot e o laço da conta principal ao mesmo tempo, como nos dois robôs."""
    laco = asyncio.create_task(cc.loop_da_conta(conta))
    try:
        return await tarefa
    finally:
        laco.cancel()


def _na_faxina():
    return consultar("SELECT GROUP_CONCAT(msg_id) FROM lixeira_mensagens")[0]


def _rotina(bm, monkeypatch, conta, chega):
    """O promo_viral, em que a rede cai antes de o Telegram responder ao 1º envio; chega: o texto chegou ao canal mesmo assim."""
    enviados = []

    async def ia(_pedido):
        return CONVITE

    async def enviar(chat, texto, **_k):
        enviados.append(texto)
        if len(enviados) == 1:
            if chega:
                conta.canais.setdefault(chat, []).append(_mensagem(871, CONVITE))
            raise TelegramNetworkError(method=None, message="Request timeout error")
        return SimpleNamespace(message_id=900 + len(enviados))
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm.random, "random", lambda: 0.99)
    monkeypatch.setattr(bm.bot, "send_message", enviar, raising=False)
    rodar(_com_a_conta(conta, bm._disparar_mensagem("promo_viral", forcar=True)))
    return enviados


def test_o_texto_que_chegou_quando_a_rede_caiu_sai_na_faxina_como_os_outros(bm, monkeypatch, sem_esperar):
    # 10/12/2026, 15h11: o convite chegou ao canal, o bot viu o erro de rede às 15h12, e ele ficou lá até o Rafael ver, em 27/12.
    conta = Conta(c1003909405581=[_mensagem(870, "outro post do canal, de antes")])
    enviados = _rotina(bm, monkeypatch, conta, chega=True)
    # O link de baixo saiu, e os dois estão na faxina das 3h.
    assert len(enviados) == 2 and "Acesse o canal" in enviados[1]
    assert sorted(str(_na_faxina()).split(",")) == ["871", "902"]
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[1] == "rotina canal principal" and l[2] == "enviada" for l in linhas)
    assert any(l[1] == cc.PROCESSO and l[2] == cc.CHEGOU for l in linhas) and not any(l[2] == "falhou" for l in linhas)


def test_o_texto_que_nao_chegou_conta_como_falha(bm, monkeypatch, sem_esperar):
    monkeypatch.setattr(cc, "OLHAR_DE_NOVO", 0)
    conta = Conta(c1003909405581=[_mensagem(870, "outro post do canal, de antes")])
    assert len(_rotina(bm, monkeypatch, conta, chega=False)) == 1 and _na_faxina() is None
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[2] == "falhou" and l[3] == "promo_viral: TelegramNetworkError" for l in linhas)
    assert any(l[1] == cc.PROCESSO and l[2] == cc.NAO_CHEGOU for l in linhas)


def test_o_texto_achado_depois_que_o_bot_parou_de_esperar_tambem_sai(bm, sem_esperar):
    # A rede fora para a conta também: o bot desiste, e ela acha a mensagem quando a rede volta.
    conta = Conta(c1003909405581=[_mensagem(871, CONVITE)])
    conta.fora = 2
    assert rodar(cc.procurar(CANAL, CONVITE, time.time(), na_faxina=True, limite=0)) is None
    assert [rodar(cc.atender(conta)) for _ in range(4)] == [0, 0, 1, 0]
    assert str(_na_faxina()) == "871"
    # O pedido que passa do prazo sem ninguém conseguir olhar fecha, e a conta para de tentar.
    cc.pedir(CANAL, CONVITE, time.time(), validade=-1)
    conta.fora = 1
    assert rodar(cc.atender(conta)) == 1 and cc._o_pedido(2)["estado"] == cc.SEM_OLHAR


def test_so_a_mensagem_do_envio_vale():
    agora = time.time()
    pedido = {"chat": str(CANAL), "texto": "<b>Achei</b> a mochila &amp; o cantil 🎒\nhttps://s.shopee.com.br/x", "desde": agora,
              "topico": None, "na_faxina": True}
    texto = "Achei a mochila & o cantil 🎒\nhttps://s.shopee.com.br/x"
    assert cc.e_a_mensagem(_mensagem(1, texto, agora + 5), pedido)
    # A prévia do link é mídia para o Telegram, e o texto com ela continua sendo só texto.
    previa = MessageMediaWebPage(webpage=WebPageEmpty(id=1))
    assert cc.e_a_mensagem(_mensagem(1, texto, agora + 5, media=previa), pedido)
    for outra in (_mensagem(1, "Achei a bolsa", agora + 5), _mensagem(1, texto, agora - 3600), _mensagem(1, texto, agora + 5, topico=7),
                  _mensagem(1, texto, agora + 5, fixada=True), _mensagem(1, texto, agora + 5, media=MessageMediaPhoto()),
                  _mensagem(1, texto, agora + 3600), _mensagem(1, None, agora + 5)):
        assert not cc.e_a_mensagem(outra, pedido), outra
    # Fora da faxina (um vídeo, uma oferta com foto), a mídia vale, e o tópico tem de ser o mesmo.
    assert cc.e_a_mensagem(_mensagem(1, texto, agora + 5, media=MessageMediaPhoto(), topico=7), dict(pedido, topico=7, na_faxina=False))
    # Um texto curto demais não diz qual é a mensagem.
    assert cc.pedir(CANAL, "Bom dia! ☀️", agora) is None


def test_a_faxina_das_3h_guarda_a_que_nao_saiu_para_a_noite_seguinte(bm, monkeypatch, sem_esperar):
    tentativas = []

    async def apagar(chat_id, message_id):
        tentativas.append(message_id)
        if message_id == 2:
            raise TelegramNetworkError(method=None, message="ClientConnectorError")
        if message_id == 3:
            raise TelegramBadRequest(method=None, message="Bad Request: message to delete not found")
        if message_id == 4:
            raise TelegramBadRequest(method=None, message="Bad Request: message can't be deleted for everyone")
        if message_id == 5 and tentativas.count(5) == 1:
            raise TelegramRetryAfter(method=None, message="Flood", retry_after=3)
    monkeypatch.setattr(bm.bot, "delete_message", apagar, raising=False)
    monkeypatch.setattr(bm, "limpar_arquivos_orfaos", lambda: None)
    for numero in range(1, 6):
        bm.registrar_lixeira(numero, CANAL)
    rodar(bm.varredor_de_lixeira())
    # A 2 (a rede) e a 4 (o Telegram não deixou) ficam na lista; a que já não existia e a que o Telegram pediu para esperar saem.
    assert str(_na_faxina()) == "2,4" and tentativas.count(5) == 2
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[1] == bm.PROCESSO_DOS_QUE_FICARAM and l[2] == "2 de 5" for l in linhas)


def test_a_que_passou_de_48_horas_a_conta_principal_apaga(bm, monkeypatch):
    agora = datetime.now(cc.fuso_horario)
    conta = Conta()
    for numero, horas in ((1, 10), (2, 49), (3, 24 * 17)):
        cc.por_na_faxina(CANAL, numero, (agora - timedelta(hours=horas)).timestamp())
    conta.recusa = True
    assert rodar(cc.apagar_as_antigas(conta)) == 0 and str(_na_faxina()) == "1,2,3"
    # A que não saiu espera umas horas, sem uma tentativa a cada olhada.
    conta.recusa = False
    assert rodar(cc.apagar_as_antigas(conta)) == 0 and conta.apagadas == []
    monkeypatch.setattr(cc, "_falhou_em", {})
    assert rodar(cc.apagar_as_antigas(conta)) == 2 and conta.apagadas == [2, 3] and str(_na_faxina()) == "1"


def test_a_sobra_de_antes_sai_pelo_comeco_do_texto_e_pela_hora(bm, tmp_path, monkeypatch, capsys):
    chave = Fernet.generate_key().decode()
    monkeypatch.setenv("REGISTRO_ADMINS_CHAVE", chave)
    import registro_privado
    monkeypatch.setattr(registro_privado, "chave", lambda caminho=None: chave)
    quando = datetime(2026, 12, 10, 15, 11, 30, tzinfo=cc.fuso_horario).timestamp()
    conta = Conta(c1003909405581=[
        _mensagem(871, CONVITE, quando), _mensagem(872, CONVITE, quando + 86400), _mensagem(990, "um vídeo novo do canal hoje")])
    arquivo = tmp_path / "sobra.json"
    arquivo.write_text(json.dumps({"lugar": "canal", "texto": "Conheçam o canal do meu parceiro!", "quando": "2026-12-10 15:11"}))
    assert cc.main(["cifrar", str(arquivo)]) == 0
    cifrado = capsys.readouterr().out.strip()
    monkeypatch.setattr(cc, "ESPERA_DO_LACO", 0.05)
    parar = threading.Event()

    async def laco():
        tarefa = asyncio.create_task(cc.loop_da_conta(conta))
        while not parar.is_set():
            await asyncio.sleep(0.05)
        tarefa.cancel()
    robo = threading.Thread(target=lambda: asyncio.run(laco()))
    robo.start()
    try:
        assert cc.main(["sobra", cifrado]) == 0
    finally:
        parar.set()
        robo.join()
    # Só a daquele dia, e na hora: ela já passou das 48 h do bot.
    assert conta.apagadas == [871] and "apagada do canal" in capsys.readouterr().out and _na_faxina() is None
    # A que não está mais lá, e a que está fixada: o log diz qual das duas, só com contagens.
    assert cc._o_que_havia_la({"estado": cc.ESPERANDO}) == ""
    monkeypatch.setattr(cc, "OLHAR_DE_NOVO", 0)
    for la, dito in (([_mensagem(870, "outro texto do canal", quando)], "havia 1 mensagem(ns), 0 com esse começo"),
                     ([_mensagem(871, CONVITE, quando, fixada=True)], "havia 1 mensagem(ns), 1 com esse começo")):
        db.salvar_config(cc.CHAVE, {})
        numero = cc.pedir(cc.LUGARES["canal"], CONVITE, quando, na_faxina=True)
        assert rodar(cc.atender(Conta(c1003909405581=la))) == 1
        assert dito in cc._o_que_havia_la(cc._o_pedido(numero)) and cc._o_pedido(numero)["estado"] == cc.NAO_CHEGOU
    for dados, porque in (({"lugar": "grupo dos outros"}, "lugar"), ({"lugar": "canal", "texto": "Oi"}, "curto"),
                          ({"lugar": "canal", "texto": CONVITE, "quando": "ontem"}, "hora")):
        assert cc.main(["sobra", Fernet(chave).encrypt(json.dumps(dados).encode()).decode()]) == 1
        assert porque in capsys.readouterr().out


def test_os_canais_do_pedido_sao_os_do_bot_e_o_workflow_o_chama(bm):
    assert cc.LUGARES == {"canal": bm.GRUPO_ID, "viral": bm.GRUPO_VIRAL_ID, "central": bm.BUSCA_GRUPO_ID}
    with open(os.path.join(RAIZ, ".github", "workflows", "avisar.yml"), encoding="utf-8") as arquivo:
        assert 'sobra-no-canal) venv/bin/python3 chegou_ao_canal.py sobra "$DADOS" ;;' in arquivo.read()
    with open(os.path.join(RAIZ, "divulgacao_canal.py"), encoding="utf-8") as arquivo:
        assert "chegou_ao_canal.loop_da_conta(client)" in arquivo.read()
