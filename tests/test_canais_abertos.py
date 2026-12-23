"""Os canais abertos que completam o dia fraco do Viral, lidos sem entrar em nenhum (canais_abertos)."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest

import canais_abertos as ca
import db
from conftest import rodar

LINK = "https://s.shopee.com.br/abc"
NOITE = datetime(2026, 12, 23, 21, 10, tzinfo=ca.fuso_horario)


@pytest.fixture(autouse=True)
def _base(bm, monkeypatch):
    async def sem_esperar(_s):
        return None
    monkeypatch.setattr(ca.asyncio, "sleep", sem_esperar)
    monkeypatch.setattr(ca.random, "shuffle", lambda lista: None)
    monkeypatch.setattr(ca, "conversas_do_rafael", lambda: [("-1007", "O dele")])


def _canal(ident, endereco, titulo="Vídeos", canal=True, noforwards=False):
    return N(id=ident, username=endereco, title=titulo, broadcast=canal, noforwards=noforwards)


def _post(ident, vistas=0, horas=1, video=True, texto=LINK):
    return N(id=ident, message=texto, text=texto, raw_text=texto, entities=None, reply_markup=None, media=None, buttons=None,
             video=object() if video else None, views=vistas, date=datetime.now(timezone.utc) - timedelta(hours=horas))


class _Conta:
    """A conta que só lê: a busca, as conversas dela e os posts de cada canal."""

    def __init__(self, posts, achados=(), conversas=()):
        self.posts, self.achados, self.conversas, self.pedidos = posts, list(achados), conversas, []

    async def __call__(self, pedido):
        self.pedidos.append(type(pedido).__name__)
        if isinstance(self.achados[0] if self.achados else None, Exception):
            raise self.achados[0]
        return N(chats=self.achados)

    async def iter_dialogs(self):
        for ident in self.conversas:
            yield N(id=ident)

    async def iter_messages(self, canal, limit=None):
        for post in self.posts.get(canal.username, [])[:limit]:
            yield post

    async def get_entity(self, endereco):
        if endereco == "fechou":
            raise ValueError("fechou")
        return _canal(abs(hash(endereco)) % 10**6, endereco)


def _na_fila(quantos, dia="2026-12-23"):
    db.salvar_config("fila_clonagem", {"fila": [{"id": str(i), "data_captura": f"{dia} 10:00:00"} for i in range(quantos)]})


def test_a_busca_fica_com_os_abertos_que_mandam_video_com_link(monkeypatch):
    db.salvar_config("alvos_espiao", {"alvos": ["https://t.me/NaLista"], "blacklist": ["@negado"]})
    cinco = [_post(i) for i in range(5)]
    achados = [_canal(1, "bom"), _canal(2, "melhor"), _canal(3, "parado"), _canal(4, "nalista"), _canal(5, "Negado"), _canal(6, "conta"),
               _canal(7, "dele"), _canal(8, None), _canal(9, "grupo", canal=False), _canal(10, "protegido", noforwards=True)]
    conta = _Conta({"bom": cinco, "melhor": cinco + [_post(9)], "parado": [_post(1), _post(2, horas=24 * 9)],
                    **{nome: cinco for nome in ("nalista", "Negado", "conta", "dele", "grupo", "protegido")}},
                   achados, conversas=(-1006,))
    canais = rodar(ca.procurar(conta, NOITE))
    assert [(c["endereco"], c["na_semana"]) for c in canais] == [("melhor", 6), ("bom", 5)] == [
        (c["endereco"], c["na_semana"]) for c in ca.ler()["canais"]]
    # Só a busca é pedida ao Telegram, além das leituras: a conta não entra em canal nenhum.
    assert set(conta.pedidos) == {"SearchRequest"} and len(conta.pedidos) == len(ca.BUSCAS)
    assert not ca.busca_devida(NOITE + timedelta(days=6)) and ca.busca_devida(NOITE + timedelta(days=7))


def test_o_dia_fraco_completa_com_o_mais_visto_de_cada_canal_so_ate_a_meta(monkeypatch):
    monkeypatch.setattr(ca, "META_DO_DIA", 4)
    _na_fila(1)
    ca._guardar(canais=[{"endereco": "a"}, {"endereco": "fechou"}, {"endereco": "b"}])
    conta = _Conta({"a": [_post(1, 10), _post(2, 900), _post(3, 50, video=False), _post(4, 5000, horas=30)],
                    "b": [_post(5, 7), _post(6, 3, texto="sem link")]})
    entraram = []

    async def capturar(mensagem, canal):
        entraram.append((canal.username, mensagem.id))
        return True
    assert rodar(ca.completar(conta, capturar, NOITE)) == 3
    assert entraram == [("a", 2), ("b", 5), ("a", 1)]    # o mais visto de cada um, e depois o 2º; o de ontem fica de fora
    assert ca.ler()["dias"] == {"2026-12-23": {"faltavam": 3, "entraram": 3, "canais": 2}}
    # O dia feito não volta, nem com a fila ainda abaixo da meta.
    assert rodar(ca.completar(conta, capturar, NOITE + timedelta(minutes=10))) == 0 and len(entraram) == 3


def test_o_repetido_da_a_vez_ao_seguinte_e_a_meta_e_o_teto(monkeypatch):
    monkeypatch.setattr(ca, "META_DO_DIA", 2)
    _na_fila(0)
    ca._guardar(canais=[{"endereco": "a"}])
    conta, vistos = _Conta({"a": [_post(i, 100 - i) for i in range(6)]}), []

    async def capturar(mensagem, _canal_dele):
        vistos.append(mensagem.id)
        return mensagem.id not in (0, 2)
    assert rodar(ca.completar(conta, capturar, NOITE)) == 2 and vistos == [0, 1, 2, 3]


@pytest.mark.parametrize("hora, na_fila", [(20, 0), (21, 30), (22, 45)])
def test_antes_da_hora_ou_com_o_dia_cheio_nada_entra(hora, na_fila):
    _na_fila(na_fila)
    ca._guardar(canais=[{"endereco": "a"}])
    assert ca.dia_por_completar(NOITE.replace(hour=hora)) == 0
    _na_fila(28)
    db.atualizar_config("fila_clonagem", lambda d: d["fila"].extend([{"id": "x", "data_captura": "2026-12-22 09:00:00"}] * 9))
    assert ca.dia_por_completar(NOITE) == 2     # os de ontem não contam no dia de hoje


def test_desligado_nada_e_lido_nem_capturado(monkeypatch):
    # O PR que traz o módulo sobe com ele desligado: ligar é uma mudança à parte, depois da conferência dos canais.
    # O Rafael ligou em 23/12/2026 ("P456 1"); o LIGADO em False continua sendo o jeito de parar tudo.
    assert ca.LIGADO
    monkeypatch.setattr(ca, "LIGADO", False)
    _na_fila(0)
    ca._guardar(canais=[{"endereco": "a"}])
    conta = _Conta({"a": [_post(1)]}, achados=[_canal(1, "a")])

    async def capturar(*_):
        pytest.fail("desligado, nada é capturado")
    rodar(ca.tarefa(conta, capturar, NOITE))
    assert conta.pedidos == [] and "dias" not in ca.ler() and "procurados_em" not in ca.ler()


def test_a_busca_que_falha_volta_em_horas_e_nao_segura_o_dia(monkeypatch):
    monkeypatch.setattr(ca, "LIGADO", True)
    monkeypatch.setattr(ca, "META_DO_DIA", 1)
    _na_fila(0)
    ca._guardar(canais=[{"endereco": "a"}])

    async def capturar(*_):
        return True
    conta = _Conta({"a": [_post(1)]}, achados=[RuntimeError("espera")])
    rodar(ca.tarefa(conta, capturar, NOITE))
    assert ca.ler()["dias"]["2026-12-23"]["entraram"] == 1
    assert not ca.busca_devida(NOITE + timedelta(hours=5)) and ca.busca_devida(NOITE + timedelta(hours=6))
    with db.conexao() as con:
        anotados = con.execute("SELECT processo, resultado, detalhe FROM registro_processos WHERE processo LIKE 'canais%' "
                               "ORDER BY rowid").fetchall()
    assert anotados == [(ca.PROCESSO_DA_BUSCA, "falhou", "RuntimeError"), (ca.PROCESSO_DO_DIA, "completado", "1 de 1, de 1 canal(is)")]


def test_o_painel_diz_quantos_sao_e_o_ultimo_dia():
    assert ca.linha_do_painel() == ""
    ca._guardar(canais=[{"endereco": "a"}, {"endereco": "b"}])
    assert "🌐 <b>Canais abertos:</b> 2, lidos sem entrar neles" in ca.linha_do_painel() and "O último" not in ca.linha_do_painel()
    ca._guardar(dias={"2026-12-22": {"entraram": 9}, "2026-12-23": {"entraram": 21}})
    assert "O último: 23/12, com 21 vídeo(s)." in ca.linha_do_painel()
