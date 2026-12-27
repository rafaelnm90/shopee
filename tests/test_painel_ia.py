"""IA (Opções do Servidor): o Claude IA manda o link da conversa com o Claude."""
import pytest

from conftest import rodar


def _textos(teclado):
    return [b.text for linha in teclado.keyboard for b in linha]


def test_botao_ia_fica_nas_opcoes_do_servidor_e_mostra_o_claude_ia(bm, Msg, Est):
    # Pedido do Rafael (vídeo de 25/10): Opções do Servidor → IA → Claude IA.
    ia = bm.painel_ia
    assert ia.BOTAO in _textos(bm.obter_teclado_opcoes_servidor())
    msg, est = Msg(ia.BOTAO), Est(estado="AcessosFluxo:menu")
    rodar(ia.painel_handler(msg, est))
    assert ia.BOTAO_CLAUDE in msg.saidas[0] and rodar(est.get_state()) is None
    assert _textos(ia.teclado_painel()) == [ia.BOTAO_CLAUDE, ia.BOTAO_CHAVE, ia.VOLTAR]
    assert "Nenhuma chave principal guardada" in msg.saidas[0]
    # O Voltar é tratado pelo handler das Opções do Servidor, no bot_mestre.
    assert ia.VOLTAR == bm.painel_acessos.VOLTAR


def test_claude_ia_manda_o_link_da_conversa(bm, Msg, Est):
    ia = bm.painel_ia
    msg = Msg(ia.BOTAO_CLAUDE)
    rodar(ia.claude_handler(msg, Est()))
    assert len(msg.saidas) == 1 and ia.LINK_CLAUDE in msg.saidas[0]
    assert ia.LINK_CLAUDE.startswith("https://claude.ai/code/session_")


def test_so_o_rafael_ve_o_link(bm, Msg, Est):
    ia = bm.painel_ia
    for handler, texto in ((ia.painel_handler, ia.BOTAO), (ia.claude_handler, ia.BOTAO_CLAUDE)):
        msg = Msg(texto, user_id=bm.ADMIN_ID + 1)
        rodar(handler(msg, Est()))
        assert msg.saidas == []


# --- A chave grátis da IA (P415 2) ---

CHAVE_DE_TESTE = "chave" + "-de-teste-" + "x" * 24


def _conferencia(monkeypatch, resposta):
    """A chamada curta com a chave nova devolve `resposta`; guarda o que foi pedido."""
    import api_gemini
    pedidos = []

    def testar(modelo, com_limite=False, chave=None, cliente=None):
        pedidos.append((modelo, com_limite, cliente))
        return resposta
    monkeypatch.setattr(api_gemini, "testar_modelo", testar)
    return pedidos


def test_a_chave_gratis_conferida_e_guardada_e_a_mensagem_sai_da_conversa(bm, Msg, Est, monkeypatch):
    import api_gemini
    ia = bm.painel_ia
    msg, est = Msg(ia.BOTAO_CHAVE), Est()
    rodar(ia.chave_handler(msg, est))
    assert "sem faturamento" in msg.saidas[0] and rodar(est.get_state()) == ia.ChaveFluxo.aguardando_chave.state
    pedidos = _conferencia(monkeypatch, "responde")
    msg = Msg(CHAVE_DE_TESTE)
    rodar(ia.receber_chave(msg, est))
    assert msg.apagada and len(pedidos) == 1 and pedidos[0][0] == api_gemini.MODELOS_CASCATA_GEMINI[-1]
    assert api_gemini.chave_gratis() == CHAVE_DE_TESTE and "guardada" in msg.saidas[0]
    assert CHAVE_DE_TESTE not in "".join(msg.saidas) and rodar(est.get_state()) is None
    # O Tirar devolve os robôs à paga só.
    msg, est = Msg(ia.TIRAR_A_CHAVE), Est(estado=ia.ChaveFluxo.aguardando_chave.state)
    rodar(ia.receber_chave(msg, est))
    assert api_gemini.chave_gratis() is None and "tirada" in msg.saidas[0]


def test_a_chave_do_formato_novo_com_ponto_e_aceita(bm, Msg, Est, monkeypatch):
    # A chave do formato novo do AI Studio, "AQ." + texto, com um ponto (vídeo do Rafael de 20/12,
    # 17:37), vai à conferência, é guardada e sai da conversa.
    import api_gemini
    chave = "AQ" + "." + "chave-de-teste-" + "x" * 34
    pedidos = _conferencia(monkeypatch, "responde")
    msg = Msg(chave)
    rodar(bm.painel_ia.receber_chave(msg, Est(estado=bm.painel_ia.ChaveFluxo.aguardando_chave.state)))
    assert len(pedidos) == 1 and msg.apagada and api_gemini.chave_gratis() == chave
    assert "guardada" in msg.saidas[0] and chave not in "".join(msg.saidas)


def test_a_chave_no_limite_do_dia_tambem_e_guardada(bm, Msg, Est, monkeypatch):
    import api_gemini
    _conferencia(monkeypatch, "cota do dia")
    msg = Msg(CHAVE_DE_TESTE)
    rodar(bm.painel_ia.receber_chave(msg, Est(estado=bm.painel_ia.ChaveFluxo.aguardando_chave.state)))
    assert api_gemini.chave_gratis() == CHAVE_DE_TESTE and "volta sozinha" in msg.saidas[0]


@pytest.mark.parametrize("resposta, trecho", [
    ("cota (sem crédito pré-pago, sem crédito, faturamento, do projeto)", "projeto com faturamento"),
    ("erro ClientError", "recusou essa chave"),
])
def test_a_chave_recusada_nao_e_guardada(bm, Msg, Est, monkeypatch, resposta, trecho):
    import api_gemini
    pedidos = _conferencia(monkeypatch, resposta)
    msg, est = Msg(CHAVE_DE_TESTE), Est(estado=bm.painel_ia.ChaveFluxo.aguardando_chave.state)
    rodar(bm.painel_ia.receber_chave(msg, est))
    assert api_gemini.chave_gratis() is None and msg.apagada and trecho in msg.saidas[0]
    assert rodar(est.get_state()) == bm.painel_ia.ChaveFluxo.aguardando_chave.state   # pode mandar outra
    assert len(pedidos) == 1   # a chave errada não tenta os outros modelos


def _conferencia_por_modelo(monkeypatch, respostas):
    """A chamada curta devolve, para cada modelo, a resposta de `respostas` (sem ele: "responde")."""
    import api_gemini
    pedidos = []

    def testar(modelo, com_limite=False, chave=None, cliente=None):
        pedidos.append(modelo)
        return respostas.get(modelo, "responde")
    monkeypatch.setattr(api_gemini, "testar_modelo", testar)
    return pedidos


def test_o_modelo_que_o_projeto_novo_nao_enxerga_passa_a_vez_ao_seguinte(bm, Msg, Est, monkeypatch):
    # O projeto criado agora não enxerga o modelo mais barato da cascata (o Google tira os antigos de
    # quem chega): a chave boa do Rafael era recusada por "modelo não encontrado" (20/12, 18:24). O
    # seguinte, do mais barato ao mais caro, responde, e a chave é guardada.
    import api_gemini
    cascata = api_gemini.MODELOS_CASCATA_GEMINI
    pedidos = _conferencia_por_modelo(monkeypatch, {cascata[-1]: "modelo não encontrado"})
    msg = Msg(CHAVE_DE_TESTE)
    rodar(bm.painel_ia.receber_chave(msg, Est(estado=bm.painel_ia.ChaveFluxo.aguardando_chave.state)))
    assert pedidos == [cascata[-1], cascata[-2]]
    assert api_gemini.chave_gratis() == CHAVE_DE_TESTE and "guardada" in msg.saidas[0] and msg.apagada


def test_a_chave_sem_nenhum_modelo_da_cascata_nao_e_guardada(bm, Msg, Est, monkeypatch):
    import api_gemini
    cascata = api_gemini.MODELOS_CASCATA_GEMINI
    pedidos = _conferencia_por_modelo(monkeypatch, {m: "modelo não encontrado" for m in cascata})
    msg = Msg(CHAVE_DE_TESTE)
    rodar(bm.painel_ia.receber_chave(msg, Est(estado=bm.painel_ia.ChaveFluxo.aguardando_chave.state)))
    assert pedidos == list(reversed(cascata))
    assert api_gemini.chave_gratis() is None and "modelo não encontrado" in msg.saidas[0]


def test_texto_que_nao_e_chave_nem_vai_ao_google_e_a_paga_nao_vira_gratis(bm, Msg, Est, monkeypatch):
    import api_gemini
    pedidos = _conferencia(monkeypatch, "responde")
    est = Est(estado=bm.painel_ia.ChaveFluxo.aguardando_chave.state)
    msg = Msg("minha chave é esta aqui")
    rodar(bm.painel_ia.receber_chave(msg, est))
    assert pedidos == [] and not msg.apagada and "não parece uma chave" in msg.saidas[0]
    monkeypatch.setattr(api_gemini, "GEMINI_API_KEY", CHAVE_DE_TESTE)
    msg = Msg(CHAVE_DE_TESTE)
    rodar(bm.painel_ia.receber_chave(msg, est))
    assert pedidos == [] and msg.apagada and "a reserva" in msg.saidas[0] and api_gemini.chave_gratis() is None


def test_so_o_rafael_mexe_na_chave(bm, Msg, Est, monkeypatch):
    import api_gemini
    pedidos = _conferencia(monkeypatch, "responde")
    for handler, texto in ((bm.painel_ia.chave_handler, bm.painel_ia.BOTAO_CHAVE),
                           (bm.painel_ia.receber_chave, CHAVE_DE_TESTE)):
        msg = Msg(texto, user_id=bm.ADMIN_ID + 1)
        rodar(handler(msg, Est()))
        assert msg.saidas == []
    assert pedidos == [] and api_gemini.chave_gratis() is None


def test_o_cancelar_na_chave_volta_ao_painel_da_ia_sem_gravar(bm, Msg, Est, monkeypatch):
    import api_gemini
    msg, est = Msg("Cancelar ❌"), Est(estado=bm.painel_ia.ChaveFluxo.aguardando_chave.state)
    rodar(bm.cancelar_fluxo_global(msg, est))
    assert "Nada foi alterado" in msg.saidas[0] and bm.painel_ia.BOTAO_CHAVE in msg.saidas[1]
    assert rodar(est.get_state()) is None and api_gemini.chave_gratis() is None
