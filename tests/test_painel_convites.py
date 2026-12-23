"""painel_convites: a tela Convites nos Grupos 📣, em que o Rafael marca onde a conta dele convida (P452 3)."""
from datetime import datetime, timedelta
from types import SimpleNamespace as N

import pytest

import convites_nos_grupos as cg
from conftest import rodar

ADMIN = 1226920464


@pytest.fixture
def tela(bm):
    return bm.painel_convites


class Toque:
    """O toque num botão da tela; .avisos são os que aparecem por cima, .textos, a tela depois de cada mudança."""

    def __init__(self, data, quem=ADMIN):
        self.data, self.from_user = data, N(id=quem)
        self.avisos, self.textos, self.teclados = [], [], []
        self.message = self

    async def answer(self, texto="", show_alert=False):
        self.avisos.append(texto)

    async def edit_text(self, texto, **campos):
        self.textos.append(texto)
        self.teclados.append(campos["reply_markup"])


def _grupo(ident, nome, situacao=cg.DEIXA, membros=100):
    return {"id": ident, "nome": nome, "membros": membros, "escreve": situacao != cg.NAO_ESCREVE, "intervalo": 0,
            "regras": "", "proibe": situacao == cg.PROIBIDO, "fonte": situacao == cg.E_FONTE, "topicos": False, "mensagens": 9,
            "pessoas": 5, "convites": 4, "divulgam": 0 if situacao == cg.NINGUEM_DIVULGA else 4, "minhas": 0}


def _lidos():
    cg.guardar_a_leitura([_grupo("-1001", "Pequeno que deixa"), _grupo("-1002", "Grande que deixa", membros=5000),
                          _grupo("-1003", "Quieto <b>", cg.NINGUEM_DIVULGA, 9000), _grupo("-1004", "Proíbe", cg.PROIBIDO),
                          _grupo("-1005", "Proíbe também", cg.PROIBIDO)], datetime(2026, 12, 22, 22, 10))


def _botoes(teclado):
    return [(b.text, b.callback_data) for linha in teclado.inline_keyboard for b in linha]


def test_o_botao_fica_em_outros_canais(bm, tela):
    textos = [b.text for linha in bm.obter_teclado_outros_canais().keyboard for b in linha]
    assert tela.BOTAO in textos


def test_sem_leitura_a_tela_so_oferece_ler(tela, Msg, Est):
    msg = Msg(tela.BOTAO)
    rodar(tela.abrir_a_tela(msg, Est()))
    assert "Ainda não li os grupos" in msg.saidas[-1] and "1 convite por dia em cada grupo" in msg.saidas[-1]
    assert _botoes(tela.teclado_da_tela(cg.ler())) == [("Ler os Grupos 🔎", tela.LER)]


def test_a_tela_mostra_os_que_deixam_primeiro_e_diz_o_que_ficou_de_fora(tela):
    _lidos()
    texto = tela.texto_da_tela(cg.ler())
    assert texto.index("Grande que deixa") < texto.index("Pequeno que deixa") < texto.index("Quieto &lt;b&gt;")
    assert "Quase ninguém divulga lá (mais risco)" in texto and "(5000 membros)" in texto
    assert f"2 em que {cg.PROIBIDO}" in texto and "Proíbe também" not in texto and "22/12 às 22:10" in texto
    assert _botoes(tela.teclado_da_tela(cg.ler()))[:3] == [("⬜ 1", "convite:marcar:-1002"), ("⬜ 2", "convite:marcar:-1001"),
                                                             ("⬜ 3", "convite:marcar:-1003")]


def test_marcar_desmarcar_ligar_e_parar(tela):
    _lidos()
    toque = Toque("convite:ligar")
    rodar(tela.mudar_os_convites(toque))
    assert "Marque pelo menos um" in toque.avisos[0] and not cg.ler()["ligado"]
    toque = Toque("convite:marcar:-1001")
    rodar(tela.marcar_o_grupo(toque))
    assert cg.ler()["grupos"]["-1001"]["escolhido"] and "✅" in toque.textos[0]
    rodar(tela.mudar_os_convites(Toque("convite:ligar")))
    toque = Toque("convite:todos")
    rodar(tela.mudar_os_convites(toque))
    assert toque.avisos == ["2 grupo(s) marcado(s) ✅"] and "Ligado" in toque.textos[0]
    assert ("Parar ⏸️", tela.PARAR) in _botoes(toque.teclados[0])
    rodar(tela.marcar_o_grupo(Toque("convite:marcar:-1001")))
    assert not cg.ler()["grupos"]["-1001"]["escolhido"]
    rodar(tela.mudar_os_convites(Toque("convite:parar")))
    assert not cg.ler()["ligado"]


def test_o_grupo_que_saiu_aparece_com_o_motivo_e_volta_com_um_toque(tela):
    _lidos()
    cg.marcar("-1001", True)
    cg._mudar_o_grupo("-1001", lambda grupo: grupo.update(fora="o grupo apagou os últimos 2 convites"))
    assert "🚫" in tela.texto_da_tela(cg.ler()) and "apagou os últimos 2 convites" in tela.texto_da_tela(cg.ler())
    rodar(tela.marcar_o_grupo(Toque("convite:marcar:-1001")))
    assert cg.ler()["grupos"]["-1001"] | {"fora": "", "escolhido": True} == cg.ler()["grupos"]["-1001"]


def test_parado_pelo_telegram_a_tela_diz_ate_quando(tela):
    _lidos()
    cg.marcar_os_que_deixam()
    agora = datetime(2026, 12, 23, 10, 0)
    cg.ligar(agora)
    cg._mudar(lambda estado: estado.update(parado_ate="2026-12-30 10:00:00"))
    assert "Parado até 30/12 às 10:00" in tela.texto_da_tela(cg.ler(), agora)
    assert "Ligado" in tela.texto_da_tela(cg.ler(), agora + timedelta(days=8))


def test_ler_de_novo_pede_a_conta_e_a_tela_muda_quando_chega(tela, monkeypatch):
    toque, voltas = Toque("convite:ler"), []

    async def dormir(_segundos):
        voltas.append(1)
        if len(voltas) == 2:
            _lidos()

    async def ler_e_esperar():
        await tela.ler_os_grupos(toque)
        await tela._mostrar_quando_ler(toque.message, "")
    monkeypatch.setattr(tela.asyncio, "sleep", dormir)
    monkeypatch.setattr(tela.asyncio, "create_task", lambda tarefa: tarefa.close())
    rodar(ler_e_esperar())
    assert "muda sozinha" in toque.avisos[0] and "Grande que deixa" in toque.textos[-1] and len(voltas) == 2


def test_so_o_rafael_mexe(tela):
    _lidos()
    for toque, handler in ((Toque("convite:marcar:-1001", 5), tela.marcar_o_grupo), (Toque("convite:todos", 5), tela.mudar_os_convites),
                           (Toque("convite:ler", 5), tela.ler_os_grupos)):
        rodar(handler(toque))
        assert toque.avisos == [] and toque.textos == []
    assert not any(grupo["escolhido"] for grupo in cg.ler()["grupos"].values()) and not cg.ler()["pedir_leitura"]


def test_a_tela_cheia_cabe_na_mensagem(tela):
    cg.guardar_a_leitura([_grupo(f"-100{i}", "Nome de grupo bem comprido, do tamanho máximo que o Telegram deixa pôr nele", membros=99999)
                          for i in range(cg.GRUPOS_POR_LEITURA)])
    import re
    visivel = re.sub(r"<[^>]+>", "", tela.texto_da_tela(cg.ler()))
    assert len(visivel) < 4096 and len(_botoes(tela.teclado_da_tela(cg.ler()))) <= 100
