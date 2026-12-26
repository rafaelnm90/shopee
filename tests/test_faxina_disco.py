"""Faxina do disco do bot_mestre (a cada 6 h): os logs do sistema guardam só os últimos dias."""
import subprocess

from conftest import rodar


def test_faxina_do_disco_apara_o_journal_em_7_dias(bm, monkeypatch):
    # Escolha do Rafael (P42): o journal crescia até o limite do Ubuntu (uns 4 GB).
    chamados = []

    def run(comando, **kw):
        chamados.append(comando)
        return subprocess.CompletedProcess(comando, 0, b"", b"")
    monkeypatch.setattr(bm.subprocess, "run", run)
    monkeypatch.setattr(bm, "limpar_arquivos_orfaos", lambda: (0, 0))
    rodar(bm.faxina_disco_periodica())
    assert chamados == [["sudo", "-n", "journalctl", "--vacuum-time=7d"]]


def test_journal_que_nao_apara_avisa_sem_parar_a_faxina(bm, monkeypatch):
    monkeypatch.setattr(bm.subprocess, "run", lambda comando, **kw: subprocess.CompletedProcess(comando, 1, b"", b""))
    assert bm.aparar_journal() is False

    def sem_sudo(comando, **kw):
        raise FileNotFoundError("sudo")
    monkeypatch.setattr(bm.subprocess, "run", sem_sudo)
    assert bm.aparar_journal() is False


def test_a_faxina_das_3h_que_um_deploy_cortou_roda_na_subida(bm, relogio):
    # 26/12/2026: o deploy das 2h59 às 3h12 reiniciou o bot bem na hora dela, e o dia ficou sem a faxina da lixeira.
    import registro_processos
    relogio("02:50")
    bm.agendar_faxina_atrasada()
    assert bm.scheduler.get_job("lixeira_atrasada") is None         # a das 3h ainda vem
    relogio("03:12")
    bm.agendar_faxina_atrasada()
    assert bm.scheduler.get_job("lixeira_atrasada") is not None
    bm.scheduler.remove_job("lixeira_atrasada")
    registro_processos.registrar("bot_mestre", "faxina da lixeira", "ok", ok=True)
    bm.agendar_faxina_atrasada()
    assert bm.scheduler.get_job("lixeira_atrasada") is None
