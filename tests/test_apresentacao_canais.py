"""A apresentação dos canais (a descrição que a pessoa lê antes de entrar): entra uma vez, e o que o Rafael muda à mão fica."""
from types import SimpleNamespace

import pytest

import apresentacao_canais as ap
import db
from conftest import rodar

LUGARES = {"canal": -100111, "viral": -100222, "publico": -100333}
DELE = "👇 Link de Convite para esse grupo: https://t.me/canal_de_teste"


class _Bot:
    """O bot com a descrição de cada canal; recusa os de "recusados"."""

    def __init__(self, recusados=()):
        self.no_ar, self.recusados, self.postas = {chat: DELE for chat in LUGARES.values()}, set(recusados), []

    async def get_chat(self, chat):
        return SimpleNamespace(description=self.no_ar.get(chat))

    async def set_chat_description(self, chat, texto):
        if chat in self.recusados:
            raise RuntimeError("not enough rights")
        self.no_ar[chat] = texto
        self.postas.append(chat)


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
    assert bot.no_ar[LUGARES["viral"]] == "Escrito pelo Rafael" and len(bot.postas) == 3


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
    assert rodar(ap.aplicar(bot, LUGARES)) == {"canal": ap.RECUSADA, "viral": ap.POSTA, "publico": ap.POSTA}
    assert "canal" not in db.ler_config(ap.CHAVE, {}) and (ap.RECUSADA, "canal", 0) in _anotado()
    bot.recusados.clear()
    assert rodar(ap.aplicar(bot, LUGARES)) == {"canal": ap.POSTA}


@pytest.mark.parametrize("grupo, esperado", [(-1009, -1009), ("Não definido", None), (None, None)])
def test_o_bot_poe_nos_tres_lugares_ao_ligar(bm, monkeypatch, grupo, esperado):
    sub = bm.ler_submissao_config()
    sub["grupo_id"] = grupo
    bm.salvar_submissao_config(sub)
    pedidos = []

    async def aplicar(bot, lugares):
        pedidos.append(lugares)
    monkeypatch.setattr(ap, "aplicar", aplicar)
    rodar(bm.por_a_apresentacao_dos_canais())
    assert pedidos == [{"canal": bm.GRUPO_ID, "viral": bm.GRUPO_VIRAL_ID, "publico": esperado}]


def test_sem_o_grupo_publico_os_outros_dois_entram():
    bot = _Bot()
    assert rodar(ap.aplicar(bot, dict(LUGARES, publico=None))) == {"canal": ap.POSTA, "viral": ap.POSTA}
