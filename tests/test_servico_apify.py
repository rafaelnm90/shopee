"""servico_apify e a Chave do Baixador 🔑 (Acessos do Servidor): a chave da Apify que o Rafael manda pelo bot (P452 3)."""
import json
from datetime import datetime, timedelta

import pytest

from conftest import consultar, inserir, rodar

import servico_apify

# Montada em pedaços: chave inteira num teste parece segredo de verdade para o GitGuardian.
CHAVE = "apify_" + "api_" + "a1B2" * 9
OUTRA = "apify_" + "api_" + "c3D4" * 9


class Resposta:
    def __init__(self, status, dados):
        self.status, self._dados = status, dados

    async def __aenter__(self): return self

    async def __aexit__(self, *_): return False

    async def json(self): return {"data": self._dados}


class Limites:
    """O aiohttp de mentira: a conta da Apify responde com este status e este crédito."""
    status, usado, pedidos = 200, 0.0, []

    def __init__(self, *_a, **_k): pass

    async def __aenter__(self): return self

    async def __aexit__(self, *_): return False

    def get(self, url, headers=None, timeout=None):
        Limites.pedidos.append((url, headers))
        if Limites.status is None:
            raise OSError("sem rede")
        return Resposta(Limites.status, {"current": {"monthlyUsageUsd": Limites.usado},
                                         "limits": {"maxMonthlyUsageUsd": 5}})


@pytest.fixture
def conta(monkeypatch):
    import aiohttp
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.delenv("APIFY_TOKEN", raising=False)
    monkeypatch.setattr(aiohttp, "ClientSession", Limites)
    Limites.status, Limites.usado, Limites.pedidos = 200, 0.0, []
    return Limites


def test_a_chave_do_bot_vale_antes_da_do_servidor(conta, monkeypatch):
    assert servico_apify.chave_apify() is None and servico_apify.guardada_em() == ""
    monkeypatch.setenv("APIFY_TOKEN", OUTRA)
    assert servico_apify.chave_apify() == OUTRA
    servico_apify.guardar_a_chave(CHAVE, datetime(2026, 12, 22, 21, 40))
    assert servico_apify.chave_apify() == CHAVE and servico_apify.guardada_em() == "2026-12-22 21:40"
    servico_apify.tirar_a_chave()
    assert servico_apify.chave_apify() == OUTRA and servico_apify.guardada_em() == ""


def test_a_chave_nova_tira_as_recusas_da_de_antes(conta):
    import db
    db.salvar_config(servico_apify.CHAVE_CONFERENCIA, {
        "situacao": "bloqueado", "apify_sem_credito_em": "2026-12-22 19:00:00", "apify_aviso_em": "2026-12-22 19:00:00",
        "apify_recusada_em": "2026-12-22 20:00:00", "apify_aviso_da_chave_em": "2026-12-22 20:00:00"})
    servico_apify.guardar_a_chave(CHAVE)
    assert db.ler_config(servico_apify.CHAVE_CONFERENCIA) == {"situacao": "bloqueado"}


def test_a_volta_do_baixador_e_noticia_por_uma_semana(conta):
    import db
    agora = datetime(2026, 12, 23, 9, 0)
    db.salvar_config(servico_apify.CHAVE_CONFERENCIA, {"situacao": "bloqueado"})
    servico_apify.anotar_a_volta(agora)                     # sem a chave do bot, não há volta
    assert not servico_apify.voltou_ha_pouco(agora)
    servico_apify.guardar_a_chave(CHAVE, agora)
    servico_apify.anotar_a_volta(agora)
    servico_apify.anotar_a_volta(agora + timedelta(days=5))         # só o 1º vídeo conta
    assert servico_apify.voltou_ha_pouco(agora + timedelta(days=6, hours=23))
    assert not servico_apify.voltou_ha_pouco(agora + timedelta(days=7))
    # Sem o crédito do mês, o Baixador não entrega: a notícia deixaria de ser verdade.
    db.atualizar_config(servico_apify.CHAVE_CONFERENCIA, lambda e: e.update(apify_sem_credito_em="2026-12-24 09:00:00"))
    assert not servico_apify.voltou_ha_pouco(agora + timedelta(days=1, hours=1))


def test_acha_a_chave_no_meio_do_texto():
    assert servico_apify.chave_no_texto(f"Token: {CHAVE}\nrobo") == CHAVE
    assert servico_apify.chave_no_texto("apify_api_curta") == servico_apify.chave_no_texto(None) == ""


def test_confere_a_chave_pela_conta_dela(conta):
    assert rodar(servico_apify.conferir_a_chave(CHAVE)) == servico_apify.VALE
    assert conta.pedidos == [(servico_apify.LIMITES, {"Authorization": f"Bearer {CHAVE}"})]
    for status, situacao in ((401, servico_apify.RECUSADA), (403, servico_apify.SEM_PERMISSAO),
                             (500, servico_apify.SEM_RESPOSTA), (None, servico_apify.SEM_RESPOSTA)):
        conta.status = status
        assert rodar(servico_apify.conferir_a_chave(CHAVE)) == situacao


def test_uso_do_mes(conta):
    assert rodar(servico_apify.uso_da_apify()) is None and conta.pedidos == []
    servico_apify.guardar_a_chave(CHAVE)
    conta.usado = 0.25
    assert rodar(servico_apify.uso_da_apify()) == (0.25, 5)


def test_o_teste_roda_num_processo_a_parte_e_le_a_ultima_linha(tmp_path, monkeypatch):
    # O investigar_baixador.py de verdade abre o Baixador e a rede; aqui, um que só imprime.
    monkeypatch.chdir(tmp_path)
    (tmp_path / "investigar_baixador.py").write_text(
        "import sys\nprint('== A Apify')\nprint('chave: está no servidor')\n"
        "print('{\"baixou\": true, \"mb\": 3.2, \"args\": \"' + ' '.join(sys.argv[1:]) + '\"}')\n", encoding="utf-8")
    assert rodar(servico_apify.testar_com_um_video()) == {"baixou": True, "mb": 3.2, "args": "apify --resumo"}
    (tmp_path / "investigar_baixador.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
    assert rodar(servico_apify.testar_com_um_video()) == {}
    monkeypatch.setattr(servico_apify, "LIMITE_DO_TESTE_S", 0.2)
    (tmp_path / "investigar_baixador.py").write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
    assert rodar(servico_apify.testar_com_um_video()) == {}


# --- A tela no bot ---

@pytest.fixture
def tela(bm, conta, monkeypatch):
    """O painel dos acessos com o teste e a chamada do Claude de mentira; .resumo é o que o teste conta."""
    ac = bm.painel_acessos
    ac.chamadas, ac.resumo = [], {"baixou": True, "mb": 3.2, "segundos": 18, "usado": 0.0012, "limite": 5}

    async def testar():
        return ac.resumo
    monkeypatch.setattr(servico_apify, "testar_com_um_video", testar)
    monkeypatch.setattr(ac.edicao_claude, "chamar_o_claude", lambda acao: ac.chamadas.append(acao))
    return ac


def _registro():
    return consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = 'Baixador: chave da Apify'")


def test_a_tela_ensina_a_criar_a_chave(tela, Msg, Est):
    msg, est = Msg(tela.CHAVE_DO_BAIXADOR), Est()
    rodar(tela.pedir_chave_do_baixador(msg, est))
    texto = msg.saidas[-1]
    assert "não cadastrada" in texto and "sem cartão" in texto and "sem vencimento" in texto
    assert servico_apify.CRIAR_A_CONTA in texto and servico_apify.CRIAR_A_CHAVE in texto
    assert "Create a new token" in texto and tela.TIRAR_A_CHAVE_DO_BAIXADOR not in texto
    assert rodar(est.get_state()) == tela.AcessosFluxo.aguardando_chave_do_baixador.state


def test_a_chave_boa_e_guardada_testada_e_a_mensagem_apagada(tela, Msg, Est):
    msg, est = Msg(CHAVE), Est(estado=tela.AcessosFluxo.aguardando_chave_do_baixador)
    rodar(tela.salvar_chave_do_baixador(msg, est))
    assert servico_apify.chave_apify() == CHAVE and msg.apagada
    assert "Chave guardada" in msg.saidas[0] and "guardada em" in msg.saidas[1]
    assert "Funcionou" in msg.saidas[-1] and "18 s (3,2 MB)" in msg.saidas[-1]
    assert "US$ 0,00 usados de US$ 5,00" in msg.saidas[-1]
    assert not any(CHAVE in saida for saida in msg.saidas)
    assert _registro() == ("guardada e testada", "", 1) and tela.chamadas == ["resposta"]
    assert servico_apify.voltou_ha_pouco()


def test_o_video_do_teste_que_nao_vem_diz_o_motivo_e_chama_o_claude(tela, Msg, Est):
    tela.resumo = {"baixou": False, "motivo": "a Apify não achou o vídeo", "segundos": 9}
    msg = Msg(f"minha chave: {CHAVE}")
    rodar(tela.salvar_chave_do_baixador(msg, Est(estado=tela.AcessosFluxo.aguardando_chave_do_baixador)))
    assert servico_apify.chave_apify() == CHAVE
    assert "não veio (a Apify não achou o vídeo)" in msg.saidas[-1]
    assert _registro() == ("guardada, sem o vídeo do teste", "a Apify não achou o vídeo", 0)
    assert tela.chamadas == ["resposta"]


@pytest.mark.parametrize("status, trecho", [(401, "recusou"), (403, "permissões limitadas"), (None, "não respondeu")])
def test_a_chave_ruim_nao_e_guardada(tela, conta, Msg, Est, status, trecho):
    conta.status = status
    msg, est = Msg(CHAVE), Est(estado=tela.AcessosFluxo.aguardando_chave_do_baixador)
    rodar(tela.salvar_chave_do_baixador(msg, est))
    assert servico_apify.chave_apify() is None and trecho in msg.saidas[-1] and msg.apagada
    # Continua esperando a chave certa.
    assert rodar(est.get_state()) == tela.AcessosFluxo.aguardando_chave_do_baixador.state
    assert tela.chamadas == []


def test_o_que_nao_e_a_chave_nao_e_conferido(tela, conta, Msg, Est):
    msg = Msg("como faço?")
    rodar(tela.salvar_chave_do_baixador(msg, Est(estado=tela.AcessosFluxo.aguardando_chave_do_baixador)))
    assert "não parece a chave" in msg.saidas[-1] and conta.pedidos == [] and not msg.apagada


def test_tirar_a_chave(tela, Msg, Est):
    servico_apify.guardar_a_chave(CHAVE)
    msg, est = Msg(tela.CHAVE_DO_BAIXADOR), Est()
    rodar(tela.pedir_chave_do_baixador(msg, est))
    assert tela.TIRAR_A_CHAVE_DO_BAIXADOR in msg.saidas[-1]
    rodar(tela.salvar_chave_do_baixador(Msg(tela.TIRAR_A_CHAVE_DO_BAIXADOR), est))
    assert servico_apify.chave_apify() is None and _registro() == ("tirada", "", None)


def test_cancelar_volta_ao_painel_sem_guardar(bm, tela, Msg, Est):
    msg, est = Msg("Cancelar ❌"), Est(estado=tela.AcessosFluxo.aguardando_chave_do_baixador)
    rodar(bm.cancelar_fluxo_global(msg, est))
    assert "Nada foi alterado" in msg.saidas[0] and tela.CHAVE_DO_BAIXADOR in msg.saidas[-1]
    assert servico_apify.chave_apify() is None


def test_sem_nenhum_pedido_ainda_o_primeiro_e_o_teste(tela):
    texto = tela.texto_do_teste({"baixou": False, "motivo": "nenhum vídeo pedido ainda", "usado": 0, "limite": 5})
    assert "A chave vale" in texto and "o 1º pedido é o teste" in texto
    assert "o teste não terminou" in tela.texto_do_teste({})


# --- O teste com o vídeo de verdade (investigar_baixador.py) ---

def test_investigar_apify_resume_o_download_e_o_credito(conta, monkeypatch, capsys, tmp_path):
    import investigar_baixador as inv
    servico_apify.guardar_a_chave(CHAVE)
    inv.dl.db.salvar_config(inv.dl.CHAVE_CONFERENCIA, {"ultimo_link": "https://exemplo.com/video"})

    async def baixar(link, pasta):
        assert link == "https://exemplo.com/video"
        caminho = tmp_path / "video.mp4"
        caminho.write_bytes(b"0" * 3_200_000)
        conta.usado = 0.0012
        return str(caminho), None

    async def dimensoes(caminho, timeout=None):
        return 720, 1280
    monkeypatch.setattr(inv.dl, "baixar_pela_apify", baixar)
    monkeypatch.setattr(inv.videos, "dimensoes", dimensoes)
    monkeypatch.setattr(inv, "ESPERA_DO_CREDITO_S", 0)
    assert inv.main(["apify", "--resumo"]) == 0
    linhas = capsys.readouterr().out.splitlines()
    resumo = json.loads(linhas[-1])
    assert resumo["baixou"] and resumo["mb"] == 3.2 and resumo["usado"] == 0.0012 and resumo["limite"] == 5
    assert any("este vídeo: US$ 0.0012" in linha for linha in linhas)
    assert not any(CHAVE in linha or "exemplo.com" in linha for linha in linhas)


def test_investigar_apify_sem_a_chave_ou_sem_o_video(conta, monkeypatch, capsys):
    import investigar_baixador as inv
    assert inv.main(["apify"]) == 0
    saida = capsys.readouterr().out
    assert "não está no servidor" in saida and "{" not in saida
    servico_apify.guardar_a_chave(CHAVE)
    inv.main(["apify", "--resumo"])
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["motivo"] == "nenhum vídeo pedido ainda"
    inv.dl.db.salvar_config(inv.dl.CHAVE_CONFERENCIA, {"ultimo_link": "https://exemplo.com/video"})

    async def nao_veio(link, pasta):
        return None, "a Apify demorou demais"
    monkeypatch.setattr(inv.dl, "baixar_pela_apify", nao_veio)
    inv.main(["apify", "--resumo"])
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["motivo"] == "a Apify demorou demais"

