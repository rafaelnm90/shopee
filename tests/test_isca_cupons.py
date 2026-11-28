"""A isca de cupons (P327 2 e P334 1): 1 post por dia em cada canal com o link da página dos cupons convertido."""
from datetime import datetime
from types import SimpleNamespace

import pytest

import api_shopee
import rotinas
import vendas
from conftest import rodar

PAGINA = "https://s.shopee.com.br/cupons-teste"
CONVERTIDO = "https://s.shopee.com.br/isca-convertida"


def _canal_aberto(bm, hoje):
    r = bm.ler_config_rotina()
    r.update({"pausado": False, "pausado_viral": False, "pausado_publico": False, "ultimo_bom_dia": hoje,
              "hora_ultimo_bom_dia": "06:00", "historico_diario": {"data": hoje, "contagem": {}}})
    bm.salvar_config_rotina(r)


@pytest.fixture
def envio(bm, monkeypatch):
    """O que o bot mandou ao Telegram, sem as pausas entre os envios; a IA não pode ser chamada."""
    enviados = []

    async def send_message(chat, texto, **k):
        enviados.append((chat, texto))
        return SimpleNamespace(message_id=len(enviados))

    async def sem_espera(_segundos):
        return None

    async def ia(prompt):
        pytest.fail("a isca não passa pela IA")
    monkeypatch.setattr(bm.bot, "send_message", send_message)
    monkeypatch.setattr(bm.asyncio, "sleep", sem_espera)
    monkeypatch.setattr(bm, "gerar_mensagem_gemini", ia)
    monkeypatch.setattr(bm, "contar_videos_pendentes", lambda chat: 0)
    return enviados


def _conversao(monkeypatch, resposta=CONVERTIDO):
    pedidos = []

    async def converter(link, sub_ids="geral", **k):
        pedidos.append((link, list(sub_ids)))
        return resposta if resposta is not None else link
    monkeypatch.setattr(api_shopee, "converter_link_shopee", converter)
    return pedidos


def _linhas(bm):
    return bm.registro_processos.contagem("2000-01-01 00:00:00")


def test_cada_canal_tem_a_sua_isca_com_o_lugar():
    assert {rotinas.canal_da_rotina(t) for t in rotinas.LUGAR_DA_ISCA} == set(rotinas.CANAIS)
    assert set(rotinas.LUGAR_DA_ISCA.values()) == {"canalafiliados", "viral", "grupopublico"}
    assert all(rotinas.conhecida(t) and rotinas.eh_isca(t) for t in rotinas.LUGAR_DA_ISCA)
    assert not rotinas.eh_isca("promo_achadinhos")


def test_isca_sem_o_link_nao_sai_nem_entra_no_historico(bm, relogio, envio, monkeypatch):
    relogio("15:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)
    pedidos = _conversao(monkeypatch)
    rodar(bm.disparar_mensagem("isca_cupons"))
    assert envio == [] and pedidos == []
    assert "isca_cupons" not in bm.ler_config_rotina()["historico_diario"]["contagem"]
    assert any(l[1] == "rotina canal principal" and l[2] == "não saiu (sem o link da página dos cupons)" and l[4] == 0
               for l in _linhas(bm))


def test_isca_com_o_link_converte_com_a_marca_e_o_lugar_e_posta_o_texto_fixo(bm, relogio, envio, monkeypatch):
    relogio("15:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})
    pedidos = _conversao(monkeypatch)
    rodar(bm.disparar_mensagem("isca_cupons_viral"))
    assert pedidos == [(PAGINA, ["isca", "viral"])]
    assert len(envio) == 1
    chat, texto = envio[0]
    assert chat == bm.GRUPO_VIRAL_ID
    assert texto == f"{rotinas.TEXTO_DA_ISCA}\n{CONVERTIDO}" and PAGINA not in texto
    assert bm.ler_config_rotina()["historico_diario"]["contagem"]["isca_cupons_viral"] == ["15:00"]


def test_isca_cujo_link_nao_converte_nao_sai(bm, relogio, envio, monkeypatch):
    # A conversão que falha devolve o link de antes: a isca não vai sem a marcação.
    relogio("15:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})
    _conversao(monkeypatch, resposta=None)
    rodar(bm.disparar_mensagem("isca_cupons"))
    assert envio == []
    assert "isca_cupons" not in bm.ler_config_rotina()["historico_diario"]["contagem"]
    assert any(l[2] == "não saiu (o link da página dos cupons não converteu)" for l in _linhas(bm))


def test_isca_so_ganha_horario_com_o_link_guardado(bm, relogio):
    relogio("10:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)

    def iscas_na_grade():
        bm.scheduler.start()
        try:
            for escopo in ("principal", "viral", "publico"):
                bm.agendar_tarefas_diarias(escopo)
            return sorted(j.id for j in bm.scheduler.get_jobs() if "_isca_cupons" in j.id)
        finally:
            bm.scheduler.shutdown(wait=False)

    async def sem_link():
        return iscas_na_grade()
    assert rodar(sem_link()) == []

    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})

    async def com_link():
        return iscas_na_grade()
    ids = rodar(com_link())
    assert any(i.startswith("job_rotina_isca_cupons_0") for i in ids)
    assert any(i.startswith("job_rotina_isca_cupons_viral_") for i in ids)
    assert any(i.startswith("job_rotina_isca_cupons_publico_") for i in ids)


def test_o_link_guardado_no_painel_vem_convertido_para_conferir(bm, Msg, Est, monkeypatch):
    pedidos = _conversao(monkeypatch)
    agendados = []
    monkeypatch.setattr(bm, "agendar_tarefas_diarias", lambda escopo="todos", manter_horarios=False:
                        agendados.append((escopo, manter_horarios)))
    estado = Est({"menu_origem": "espiao"}, bm.ConfigRotina.aguardando_link_da_isca)
    msg = Msg(f"olha o link: {PAGINA}")
    rodar(bm.salvar_link_da_isca(msg, estado))
    assert bm.link_da_isca() == PAGINA
    assert pedidos == [(PAGINA, ["isca", "canalafiliados"])]
    assert any(CONVERTIDO in s for s in msg.saidas)
    # As outras rotinas de hoje ficam no horário já marcado; só a isca ganha o dela.
    assert agendados == [("principal", True), ("viral", True), ("publico", True)]
    assert estado.estado == bm.ConfigRotina.menu_principal


def test_o_link_que_nao_converte_nao_e_guardado(bm, Msg, Est, monkeypatch):
    _conversao(monkeypatch, resposta=None)
    estado = Est({"menu_origem": "principal"}, bm.ConfigRotina.aguardando_link_da_isca)
    msg = Msg(PAGINA)
    rodar(bm.salvar_link_da_isca(msg, estado))
    assert bm.link_da_isca() == ""
    assert estado.estado == bm.ConfigRotina.aguardando_link_da_isca
    msg = Msg("sem link nenhum")
    rodar(bm.salvar_link_da_isca(msg, estado))
    assert bm.link_da_isca() == "" and "Não achei um link" in msg.saidas[-1]


def test_cada_isca_vem_a_parte_no_relatorio_de_vendas():
    assert vendas.MARCA_DA_ISCA == api_shopee.ETIQUETA_ISCA
    assert vendas.canal("isca-viral") == "isca-viral"
    assert vendas.canal("isca-canalafiliados") == "isca-canalafiliados"
    assert vendas.canal("achadinhos-casa") == "achadinhos"
    assert vendas.canal("isca") == "isca"
    for lugar in rotinas.LUGAR_DA_ISCA.values():
        assert f"isca-{lugar}" in vendas.NOMES_DOS_CANAIS


def test_checkup_nao_cobra_a_isca_sem_o_link(bm, relogio):
    import checkup
    relogio("21:30")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)

    def a_menos():
        resultado = checkup.rotinas_do_dia()
        return sorted(tipo for canal in resultado.values() for tipo, _f, _e, como in canal["fora_do_previsto"]
                      if como == "a menos" and rotinas.eh_isca(tipo))
    assert a_menos() == []
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})
    assert a_menos() == sorted(rotinas.LUGAR_DA_ISCA)
