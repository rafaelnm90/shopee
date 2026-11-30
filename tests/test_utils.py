"""O registro de erros do utils (tabela erros_logs): quanto tempo e quantas linhas ficam."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from conftest import consultar, inserir


def _momento(dias_atras):
    agora = datetime.now(ZoneInfo("America/Sao_Paulo"))
    return (agora - timedelta(days=dias_atras)).strftime("%Y-%m-%d %H:%M:%S")


def test_os_erros_ficam_os_dias_que_o_checkup_le():
    # Checkup de 29/11/2026: a rota do Espelhador sem permissão no destino desistiu 57 vezes em 24 h, mas a tabela
    # guardava só as 50 linhas mais novas. O checkup contou 50 (e não ligou o erro à rota, que conta 57) e deu o
    # erro como novo, porque os 7 dias antes das 24 h já tinham saído da tabela.
    import checkup
    import utils
    assert utils.DIAS_DOS_ERROS >= checkup.DIAS_PARA_NOVO + 1
    for i in range(57):
        utils.registrar_erro_json(f"Espelhador desistiu após 3 tentativas na rota 'r' (enviar ao destino): {i}",
                                  origem="motor_userbot.py")
    assert consultar("SELECT COUNT(*) FROM erros_logs")[0] == 57
    erros = [e for e in checkup.erros_registrados() if e["origem"] == "motor_userbot.py"]
    assert [e["qtd"] for e in erros] == [57]


def test_o_erro_mais_velho_que_os_dias_sai_no_registro_seguinte():
    import utils
    utils.registrar_erro_json("cria a tabela", origem="teste")
    inserir("INSERT INTO erros_logs (timestamp, origem, erro, rastro_codigo, contexto) VALUES (?, ?, ?, '', '{}')",
            _momento(utils.DIAS_DOS_ERROS + 1), "teste", "velho")
    inserir("INSERT INTO erros_logs (timestamp, origem, erro, rastro_codigo, contexto) VALUES (?, ?, ?, '', '{}')",
            _momento(utils.DIAS_DOS_ERROS - 1), "teste", "dentro dos dias")
    utils.registrar_erro_json("novo", origem="teste")
    assert consultar("SELECT COUNT(*) FROM erros_logs WHERE erro = 'velho'")[0] == 0
    assert consultar("SELECT COUNT(*) FROM erros_logs WHERE erro = 'dentro dos dias'")[0] == 1
    assert consultar("SELECT COUNT(*) FROM erros_logs")[0] == 3


def test_o_teto_de_linhas_tira_os_mais_antigos(monkeypatch):
    import utils
    monkeypatch.setattr(utils, "MAX_ERRORS", 10)
    for i in range(15):
        utils.registrar_erro_json(f"erro {i}", origem="teste")
    assert consultar("SELECT COUNT(*) FROM erros_logs")[0] == 10
    assert consultar("SELECT MIN(erro) FROM erros_logs WHERE erro LIKE 'erro _'")[0] == "erro 5"
