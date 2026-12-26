"""As estatísticas que o Telegram dá ao dono de cada canal, em texto, para o Claude (estatisticas_dos_canais)."""
import json
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest

import estatisticas_dos_canais as ec
import olhar_canais
from conftest import rodar

types = pytest.importorskip("telethon.tl.types")
DIAS = [datetime(2026, 12, 1, 12, tzinfo=timezone.utc) + timedelta(days=dia) for dia in range(20)]


def _grafico(nomes, eixo=None):
    """O gráfico como o Telegram manda: as colunas y0, y1... com os nomes à parte e o dia em milésimos de segundo."""
    eixo = [int(dia.timestamp() * 1000) for dia in DIAS] if eixo is None else eixo
    dados = {"columns": [["x"] + eixo] + [[f"y{k}"] + valores for k, valores in enumerate(nomes.values())],
             "names": {f"y{k}": nome for k, nome in enumerate(nomes)}, "types": {"x": "x"}, "xTickFormatter": "statsFormat('day')"}
    return types.StatsGraph(json=types.DataJSON(data=json.dumps(dados)))


def _numeros(antes, agora):
    return types.StatsAbsValueAndPrev(current=agora, previous=antes)


class Conta:
    """A conta principal: o canal grande guarda as estatísticas noutro servidor do Telegram."""

    def __init__(self, pode=True, servidor=4, dados=None):
        self.session, self.pode, self.servidor, self.dados = N(dc_id=1), pode, servidor, dados
        self.pedidos, self.ligacoes = [], []

    async def get_input_entity(self, entidade):
        return types.InputPeerChannel(channel_id=entidade.id, access_hash=1)

    async def _responder(self, pedido, por):
        self.pedidos.append((type(pedido).__name__, por))
        if type(pedido).__name__ == "GetFullChannelRequest":
            return N(full_chat=N(can_view_stats=self.pode, stats_dc=self.servidor, participants_count=566))
        if type(pedido).__name__ == "LoadAsyncGraphRequest":
            assert pedido.token == "senha"
            return _grafico({"Search": [1] * 19 + [3], "URL": [2] * 20})
        return self.dados

    async def __call__(self, pedido):
        return await self._responder(pedido, "conta")

    async def _borrow_exported_sender(self, servidor):
        self.ligacoes.append(servidor)
        return N(send=lambda pedido: self._responder(pedido, "servidor"))

    async def _return_exported_sender(self, _ligacao):
        self.ligacoes.append("devolvida")


def _dados():
    vazio = types.StatsGraphError(error="sem dados")
    return N(enabled_notifications=types.StatsPercentValue(part=85, total=566), followers=_numeros(560, 566),
             views_per_post=_numeros(41, 38.5), shares_per_post=_numeros(0.2, 0.1), reactions_per_post=None,
             followers_graph=_grafico({"Joined": [2] * 20, "Left": [-1] * 20}),
             new_followers_by_source_graph=types.StatsGraphAsync(token="senha"), mute_graph=vazio,
             views_by_source_graph=_grafico({"Followers": [0] * 20}), interactions_graph=None,
             top_hours_graph=_grafico({"Dec 19 - Dec 25": [5, 0, 7]}, eixo=[0, 1, 22]))


CANAL = N(id=100500, broadcast=True, access_hash=1)


def test_as_estatisticas_dizem_a_notificacao_ligada_e_de_onde_veio_quem_entrou(monkeypatch):
    from telethon import utils
    monkeypatch.setattr(utils, "get_input_channel", lambda entidade: entidade)
    conta = Conta(dados=_dados())
    texto = rodar(ec.de_um_canal(conta, CANAL))
    assert "- notificação ligada: 85 de 566 (15%)" in texto and "- membros: 566 (no período de antes, 560)" in texto
    assert "- visualizações por post: 38.5 (no período de antes, 41)" in texto and "reações" not in texto
    # A soma do período inteiro e só os últimos dias, um por linha; o que o Telegram não mandou, ou veio em zero, fica de fora.
    assert "| | Joined | Left |" in texto and "| soma de 20 dias | 40 | -20 |" in texto and "| 20/12 | 2 | -1 |" in texto
    assert "| 06/12 |" not in texto and "| 07/12 | 2 | -1 |" in texto
    assert "| | URL | Search |" in texto and "| 20/12 | 2 | 3 |" in texto
    assert "Calaram" not in texto and "De onde vieram as visualizações" not in texto and "compartilhamentos, por dia" not in texto
    assert "| 00h | 5 |" in texto and "| 22h | 7 |" in texto and "soma de 3 dias" not in texto
    # Os números do canal vêm do servidor em que o Telegram os guarda, e a ligação com ele é devolvida.
    assert conta.pedidos == [("GetFullChannelRequest", "conta"), ("GetBroadcastStatsRequest", "servidor"),
                             ("LoadAsyncGraphRequest", "servidor")] and conta.ligacoes == [4, "devolvida"]
    # No mesmo servidor da conta, ela pede direto.
    daqui = Conta(servidor=1, dados=_dados())
    assert rodar(ec.de_um_canal(daqui, CANAL)) == texto and not daqui.ligacoes


def test_o_canal_pequeno_e_o_grupo_ficam_sem_as_estatisticas():
    pequeno = Conta(pode=False)
    assert rodar(ec.de_um_canal(pequeno, CANAL)) == ec.SEM_ESTATISTICAS and len(pequeno.pedidos) == 1
    grupo = Conta()
    assert rodar(ec.de_um_canal(grupo, N(id=5, broadcast=False))) == "" and not grupo.pedidos


@pytest.mark.parametrize("resposta, no_texto", [("- notificação ligada: 85 de 566 (15%)", "85 de 566"),
                                                (ValueError("x"), "não vieram (ValueError)"), ("", "")])
def test_as_vistas_levam_as_estatisticas_e_nao_param_sem_elas(monkeypatch, tmp_path, resposta, no_texto):
    async def de_um_canal(_client, _entidade):
        if isinstance(resposta, Exception):
            raise resposta
        return resposta

    async def mensagens(*_a):
        return [N(message="📦 Copo", video=True, photo=None, views=9, date=datetime.now(timezone.utc) - timedelta(days=2))]

    async def membros(*_a):
        return 566

    async def entidade(chat_id):
        return N(id=chat_id)
    monkeypatch.setattr(ec, "de_um_canal", de_um_canal)
    monkeypatch.setattr(olhar_canais, "conversas_do_rafael", lambda: [("-1001", "Canal")])
    monkeypatch.setattr(olhar_canais, "_mensagens", mensagens)
    monkeypatch.setattr(olhar_canais, "_membros", membros)
    assert rodar(olhar_canais.vistas(N(get_entity=entidade), 0, str(tmp_path)))["posts"] == 1
    texto = open(os.path.join(tmp_path, "vistas.md"), encoding="utf-8").read()
    assert "| vídeo | 1 | 9 | 1,6% |" in texto and no_texto in texto and ("estat" in texto.casefold()) == isinstance(resposta, Exception)
