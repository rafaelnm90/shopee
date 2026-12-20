"""alertas.py: os erros graves avisados na hora, uma vez, e o voltou ao normal."""
from datetime import datetime, timedelta

import pytest

import alertas
import db
from conftest import inserir
from fuso import fuso_horario

AGORA = datetime(2026, 10, 24, 15, 0, tzinfo=fuso_horario)
IA_PARADA_DE_VERDADE = alertas._ia_parada    # o fixture base a troca em todos os testes


@pytest.fixture(autouse=True)
def base(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(alertas, "_disco_em_uso", lambda: 40)
    monkeypatch.setattr(alertas.backup_dados, "ultimo_backup", lambda: ("x", 10.0, 1))
    monkeypatch.setattr(alertas, "_ia_parada", lambda: "")     # a IA responde (o teste dela troca isto)


def test_ia_sem_credito_avisa_o_que_fazer_e_o_voltou_ao_normal(monkeypatch):
    # Em 17/12/2026, a chave do Google ficou sem o crédito pré-pago e os robôs passaram horas sem a IA, sem
    # aviso: agora o bot avisa na hora, com o que o Rafael faz, e o "voltou ao normal" quando a IA volta.
    mandados = []

    def mandar(texto):
        mandados.append(texto)
        return True

    motivo = {"agora": "cota (sem crédito pré-pago, sem crédito, faturamento, do projeto)"}
    monkeypatch.setattr(alertas, "_ia_parada", lambda: motivo["agora"])
    assert alertas.verificar([], AGORA, mandar, alertas.GRAVES_DO_SERVIDOR) == [alertas.CHAVE_DA_IA]
    assert "sem crédito" in mandados[0] and "aistudio.google.com" in mandados[0] and "Billing" in mandados[0]
    motivo["agora"] = None                                     # não deu para conferir: fica como está
    alertas.verificar([], AGORA + timedelta(hours=1), mandar, alertas.GRAVES_DO_SERVIDOR)
    assert len(mandados) == 1 and alertas.CHAVE_DA_IA in db.ler_config(alertas.CHAVE, {})
    motivo["agora"] = ""                                       # um modelo respondeu
    alertas.verificar([], AGORA + timedelta(hours=2), mandar, alertas.GRAVES_DO_SERVIDOR)
    assert mandados[-1] == "✅ Voltou ao normal: IA dos robôs sem resposta."
    # Outro motivo (o modelo fora do ar no Google): o aviso diz só o motivo, sem o passo a passo do crédito.
    monkeypatch.setattr(alertas, "_ia_parada", lambda: "erro ServerError")
    assert "erro ServerError" in alertas.graves([], AGORA)[alertas.CHAVE_DA_IA]
    assert "aistudio" not in alertas.graves([], AGORA)[alertas.CHAVE_DA_IA]


def test_a_ia_e_conferida_nos_modelos_mais_baratos_ate_um_responder(monkeypatch):
    import api_gemini
    chamados = []

    def testar(modelo, com_limite=False, chave="paga"):
        chamados.append((modelo, com_limite))
        return respostas.pop(0)

    monkeypatch.setattr(api_gemini, "testar_modelo", testar)
    baratos = list(reversed(api_gemini.MODELOS_CASCATA_GEMINI))[:alertas.MODELOS_DA_CONFERENCIA]
    respostas = ["responde"]
    assert IA_PARADA_DE_VERDADE() == "" and chamados == [(baratos[0], True)]    # o 1º respondeu: para nele
    chamados.clear()
    respostas = ["cota (sem crédito pré-pago)", "cota (sem crédito pré-pago)"]
    assert IA_PARADA_DE_VERDADE() == "cota (sem crédito pré-pago)"
    assert [m for m, _ in chamados] == baratos


def test_com_a_chave_gratis_o_limite_do_dia_dela_nao_e_grave(monkeypatch):
    # P415 2: os robôs usam a grátis primeiro e a paga só com crédito. A grátis só no limite do dia, com a paga sem
    # crédito, é o combinado ("senão aí não usa"): os robôs esperam o limite voltar, de madrugada, sem aviso grave.
    import api_gemini
    api_gemini.guardar_chave_gratis("chave-gratis-de-teste")
    baratos = list(reversed(api_gemini.MODELOS_CASCATA_GEMINI))[:alertas.MODELOS_DA_CONFERENCIA]
    respostas = {"gratis": "cota do dia", "paga": "cota (sem crédito pré-pago, faturamento)"}
    chamados = []

    def testar(modelo, com_limite=False, chave="paga"):
        chamados.append((chave, modelo))
        return respostas[chave]
    monkeypatch.setattr(api_gemini, "testar_modelo", testar)
    assert IA_PARADA_DE_VERDADE() == ""
    assert chamados == [("gratis", m) for m in baratos] + [("paga", m) for m in baratos]
    # A grátis com outro erro (apagada no AI Studio) e a paga sem crédito: é grave, com o motivo de cada uma.
    respostas["gratis"] = "erro ClientError"
    motivo = IA_PARADA_DE_VERDADE()
    assert motivo == "chave grátis: erro ClientError; chave paga: cota (sem crédito pré-pago, faturamento)"
    texto = alertas._texto_da_ia(motivo)
    assert "nenhuma das duas chaves" in texto and "IA 🤖" in texto and "Billing" in texto
    # A grátis respondendo basta: a paga nem é chamada.
    respostas["gratis"] = "responde"
    chamados.clear()
    assert IA_PARADA_DE_VERDADE() == "" and chamados == [("gratis", baratos[0])]


def test_o_modelo_que_o_projeto_da_chave_nao_enxerga_nao_conta(monkeypatch):
    # O projeto da grátis criado em 20/12 não enxerga o mais barato da cascata ("modelo não encontrado"): ele
    # passa a vez ao seguinte, sem contar, e a grátis no limite do dia continua não sendo grave.
    import api_gemini
    api_gemini.guardar_chave_gratis("chave-gratis-de-teste")
    cascata = list(reversed(api_gemini.MODELOS_CASCATA_GEMINI))
    chamados = []

    def testar(modelo, com_limite=False, chave="paga"):
        chamados.append((chave, modelo))
        if chave == "gratis" and modelo == cascata[0]:
            return "modelo não encontrado"
        return "cota do dia"
    monkeypatch.setattr(api_gemini, "testar_modelo", testar)
    assert IA_PARADA_DE_VERDADE() == ""
    assert chamados == [("gratis", m) for m in cascata[:3]] + [("paga", m) for m in cascata[:2]]
    # Com outro erro depois do pulo, é grave, e o motivo não traz o modelo que o projeto não enxerga.
    monkeypatch.setattr(api_gemini, "testar_modelo",
                        lambda modelo, com_limite=False, chave="paga": (
                            "modelo não encontrado" if (chave, modelo) == ("gratis", cascata[0])
                            else "erro ClientError" if chave == "gratis" else "cota do dia"))
    assert IA_PARADA_DE_VERDADE() == "chave grátis: erro ClientError; chave paga: cota do dia"


def test_chaves_do_robo_sao_as_mesmas():
    import celular_robo
    import robo_shopee_video as robo
    assert alertas.CHAVE_CONFIG_SV == robo.CHAVE_CONFIG and alertas.CHAVE_ESTADO_SV == robo.CHAVE_ESTADO
    assert alertas.CHAVE_CELULAR == celular_robo.CHAVE and alertas.OPCAO_DO_PRAZO == celular_robo.OPCAO_DO_PRAZO
    assert alertas.DEPURACAO_RESPONDE == celular_robo.DEPURACAO_RESPONDE


def test_grave_avisado_uma_vez_de_novo_em_6_h_e_o_voltou_ao_normal(monkeypatch):
    mandados = []

    def mandar(texto):
        mandados.append(texto)
        return True

    assert alertas.verificar(["downloader_bot"], AGORA, mandar) == ["fora:downloader_bot"]
    assert len(mandados) == 1 and "Baixador está fora do ar" in mandados[0]
    alertas.verificar(["downloader_bot"], AGORA + timedelta(hours=1), mandar)
    assert len(mandados) == 1                                  # não repete na hora seguinte
    alertas.verificar(["downloader_bot"], AGORA + timedelta(hours=6), mandar)
    assert len(mandados) == 2                                  # continua: lembra depois de 6 h
    alertas.verificar([], AGORA + timedelta(hours=7), mandar)
    assert mandados[-1] == "✅ Voltou ao normal: downloader_bot fora do ar."
    assert db.ler_config(alertas.CHAVE, {}) == {}


def test_disco_backup_erros_e_robo_da_shopee_video_parado(monkeypatch):
    monkeypatch.setattr(alertas, "_disco_em_uso", lambda: 93)
    monkeypatch.setattr(alertas.backup_dados, "ultimo_backup", lambda: ("x", 30.0, 1))
    from utils import registrar_erro_json
    for _ in range(10):
        registrar_erro_json("falhou", origem="teste")
    inserir("UPDATE erros_logs SET timestamp = ?", (AGORA - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S"))
    db.salvar_config("shopee_video", {"robo_pausado": False, "robo_inicio": 9, "robo_fim": 21})
    db.salvar_config("shopee_video_robo", {"ultima_rodada_em": "2026-10-24 13:30:00"})
    graves = alertas.graves([], AGORA)
    assert sorted(c for c, texto in graves.items() if texto) == ["backup", "disco", "erros", "robo_sv"]
    assert "93%" in graves["disco"] and "30 h" in graves["backup"] and "90 min" in graves["robo_sv"]
    # Pausado ou fora do horário, o robô parado não é grave.
    db.salvar_config("shopee_video", {"robo_pausado": True, "robo_inicio": 9, "robo_fim": 21})
    assert "robo_sv" not in alertas.graves([], AGORA)
    db.salvar_config("shopee_video", {"robo_pausado": False, "robo_inicio": 9, "robo_fim": 21})
    assert "robo_sv" not in alertas.graves([], AGORA.replace(hour=22))
    # Retomado há pouco depois de uma pausa longa: conta da retomada, não da rodada de antes.
    db.salvar_config("shopee_video", {"robo_pausado": False, "robo_inicio": 9, "robo_fim": 21,
                                      "robo_retomado_em": "2026-10-24 14:50:00"})
    assert "robo_sv" not in alertas.graves([], AGORA)
    assert "70 min" in alertas.graves([], AGORA + timedelta(minutes=60))["robo_sv"]


def test_a_madrugada_do_curso_nao_conta_como_robo_parado(monkeypatch):
    # P296 1: com o Dia Todo, da 0h às 4h o robô não roda enquanto o curso não termina, e isso não é grave.
    monkeypatch.setattr(alertas.cursos_robo, "CURSO_EM_ANDAMENTO", True)
    db.salvar_config("shopee_video", {"robo_pausado": False, "robo_inicio": 0, "robo_fim": 24})
    db.salvar_config("shopee_video_robo", {"ultima_rodada_em": "2026-10-24 23:50:00"})
    madrugada = datetime(2026, 10, 25, 3, 0, tzinfo=fuso_horario)
    assert "robo_sv" not in alertas.graves([], madrugada)
    # Às 4h ele volta a rodar: parado desde a véspera, às 5h30 é grave.
    assert "robo_sv" in alertas.graves([], madrugada.replace(hour=5, minute=30))
    monkeypatch.setattr(alertas.cursos_robo, "CURSO_EM_ANDAMENTO", False)
    assert "robo_sv" in alertas.graves([], madrugada)


def test_saida_so_com_rotulos(monkeypatch, capsys):
    monkeypatch.setattr(alertas.avisar_rafael, "mandar_texto", lambda texto: True)
    alertas.main(["verificar", "motor_userbot_bot"])
    assert capsys.readouterr().out.strip() == "Graves agora: 1 | motor_userbot_bot fora do ar"


def test_o_bot_confere_so_os_graves_do_servidor_sem_mexer_nos_outros():
    # O GitHub pula boa parte das rodadas do diagnóstico: o bot_mestre confere de hora em hora
    # os robôs fora do ar e o robô da Shopee Vídeo, sem apagar os outros graves já avisados.
    mandados = []

    def mandar(texto):
        mandados.append(texto)
        return True

    db.salvar_config(alertas.CHAVE, {"disco": "2026-10-24 14:00:00"})
    assert alertas.verificar(["downloader_bot"], AGORA, mandar, alertas.GRAVES_DO_SERVIDOR) == ["fora:downloader_bot"]
    assert set(db.ler_config(alertas.CHAVE, {})) == {"disco", "fora:downloader_bot"}
    alertas.verificar([], AGORA + timedelta(hours=1), mandar, alertas.GRAVES_DO_SERVIDOR)
    # O Baixador voltou; o disco, que esta conferência não olha, continua como estava.
    assert mandados[-1] == "✅ Voltou ao normal: downloader_bot fora do ar."
    assert db.ler_config(alertas.CHAVE, {}) == {"disco": "2026-10-24 14:00:00"}


def test_servicos_fora_confere_duas_vezes_e_sem_systemctl_nao_sabe(monkeypatch):
    from types import SimpleNamespace
    parados, esperas = [{"downloader_bot", "motor_userbot_bot"}, {"motor_userbot_bot"}], []

    def run(comando, timeout=30):
        servico = comando[-1].removesuffix(".service")
        return SimpleNamespace(returncode=3 if servico in parados[0] else 0)

    def sleep(segundos):
        esperas.append(segundos)
        parados.pop(0)

    monkeypatch.setattr(alertas.subprocess, "run", run)
    monkeypatch.setattr(alertas.time, "sleep", sleep)
    # O Baixador voltou sozinho na 2ª conferência (o systemd o religou): só o outro está fora.
    assert alertas.servicos_fora() == ["motor_userbot_bot"] and esperas == [alertas.ESPERA_PARA_CONFIRMAR]

    def sem_systemctl(comando, timeout=30):
        raise FileNotFoundError("systemctl")
    monkeypatch.setattr(alertas.subprocess, "run", sem_systemctl)
    assert alertas.servicos_fora() is None


def test_bot_mestre_confere_os_graves_do_servidor_de_hora_em_hora(bm, monkeypatch):
    from conftest import rodar
    chamadas = []
    monkeypatch.setattr(bm.alertas, "servicos_fora", lambda: ["downloader_bot"])
    monkeypatch.setattr(bm.alertas, "verificar", lambda caidos, agora, mandar, so: chamadas.append((caidos, so)) or [])
    rodar(bm.conferir_graves_do_servidor())
    assert chamadas == [(["downloader_bot"], alertas.GRAVES_DO_SERVIDOR)]
    # Sem resposta do systemctl, confere só o robô da Shopee Vídeo: os robôs fora do ar ficam
    # para o diagnóstico (nada de "voltou ao normal" falso).
    monkeypatch.setattr(bm.alertas, "servicos_fora", lambda: None)
    rodar(bm.conferir_graves_do_servidor())
    assert chamadas[-1] == ([], ("robo_sv", "prazo_adb", alertas.CELULAR_DO_SERVIDOR, alertas.CHAVE_DA_IA))
    # Entre as conferências de hora em hora, só o celular do robô, de 15 em 15 min (P155 1).
    rodar(bm.conferir_o_celular_do_robo())
    assert chamadas[-1] == ([], (alertas.CELULAR_DO_SERVIDOR,))


def test_opcao_do_prazo_desligada_no_celular_avisa_e_volta_ao_normal():
    # Sem a opção, o Android corta o pareamento em 7 dias e o robô perde o celular: o bot
    # avisa na hora, de novo depois de 6 h, e o voltou ao normal quando ela é ligada.
    # Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    mandados = []

    def mandar(texto):
        mandados.append(texto)
        return True

    def lido(prazo, quando):
        db.salvar_config(alertas.CHAVE_CELULAR, {"prazo_da_autorizacao": prazo,
                                                 "prazo_lido_em": quando.strftime("%Y-%m-%d %H:%M:%S")})

    lido(7, AGORA - timedelta(minutes=30))
    assert alertas.verificar([], AGORA, mandar, alertas.GRAVES_DO_SERVIDOR) == ["prazo_adb"]
    assert len(mandados) == 1 and alertas.OPCAO_DO_PRAZO in mandados[0] and "7 dia(s)" in mandados[0]
    alertas.verificar([], AGORA + timedelta(hours=1), mandar, alertas.GRAVES_DO_SERVIDOR)
    assert len(mandados) == 1
    # Sem leitura recente (robô pausado, celular fora): não lembra nem dá o voltou ao normal.
    assert alertas.verificar([], AGORA + timedelta(hours=7), mandar, alertas.GRAVES_DO_SERVIDOR) == []
    assert len(mandados) == 1 and "prazo_adb" in db.ler_config(alertas.CHAVE, {})
    lido(0, AGORA + timedelta(hours=8))
    alertas.verificar([], AGORA + timedelta(hours=8), mandar, alertas.GRAVES_DO_SERVIDOR)
    assert mandados[-1] == "✅ Voltou ao normal: prazo do pareamento ligado no celular do robô."
    assert db.ler_config(alertas.CHAVE, {}) == {}


def _momento(quando):
    return quando.strftime("%Y-%m-%d %H:%M:%S")


def _celular(visto, falha_em, falha, suspensa_ate=AGORA + timedelta(hours=12)):
    """O que o robô guardou do celular (a última vez visto e a última reconexão que falhou) e a suspensão."""
    db.salvar_config(alertas.CHAVE_CELULAR, {"pareado_em": "2026-10-20 10:00:00", "visto_em": _momento(visto),
                                             "falha_em": _momento(falha_em) if falha_em else "", "falha": falha})
    db.salvar_config(alertas.CHAVE_CONFIG_SV, {"robo_pausado": False,
                                               "robo_suspenso_ate": _momento(suspensa_ate) if suspensa_ate else ""})


def test_celular_sem_ligacao_por_falha_do_servidor_na_suspensao_avisa_e_volta_ao_normal():
    # Escolha do Rafael (05/11, P155 1): na suspensão, a queda do celular só vira aviso quando a falha
    # é do servidor (o Motorola na rede e a Depuração por Wi-Fi respondendo) e a ligação não volta
    # sozinha em 30 min; de 03/11 a 05/11 ele ficou fora assim por 38 h, e o Rafael não soube.
    import celular_robo
    mandados = []

    def mandar(texto):
        mandados.append(texto)
        return True

    do_servidor = f"{celular_robo.DEPURACAO_RESPONDE} no celular, mas o adb não conecta (sem resposta do adb)"
    _celular(AGORA - timedelta(minutes=40), AGORA - timedelta(minutes=5), do_servidor)
    assert alertas.verificar([], AGORA, mandar, alertas.GRAVES_DO_SERVIDOR) == [alertas.CELULAR_DO_SERVIDOR]
    assert len(mandados) == 1 and "há 40 min" in mandados[0] and "a falha é do servidor" in mandados[0]
    assert do_servidor in mandados[0]
    # Continua fora: não repete antes de 6 h.
    _celular(AGORA - timedelta(minutes=40), AGORA + timedelta(minutes=55), do_servidor)
    alertas.verificar([], AGORA + timedelta(hours=1), mandar, (alertas.CELULAR_DO_SERVIDOR,))
    assert len(mandados) == 1
    # Agora sem a depuração (o Rafael levou o celular): nem aviso nem o voltou ao normal.
    _celular(AGORA - timedelta(minutes=40), AGORA + timedelta(hours=2),
             "a Depuração por Wi-Fi está desligada no celular (nenhuma porta dela aberta)")
    assert alertas.verificar([], AGORA + timedelta(hours=2), mandar, (alertas.CELULAR_DO_SERVIDOR,)) == []
    assert len(mandados) == 1 and alertas.CELULAR_DO_SERVIDOR in db.ler_config(alertas.CHAVE, {})
    # Ligado de novo (visto depois da última falha): o voltou ao normal.
    _celular(AGORA + timedelta(hours=3), AGORA + timedelta(hours=2), do_servidor)
    alertas.verificar([], AGORA + timedelta(hours=3), mandar, (alertas.CELULAR_DO_SERVIDOR,))
    assert mandados[-1] == "✅ Voltou ao normal: celular do robô sem ligação por falha do servidor."
    assert db.ler_config(alertas.CHAVE, {}) == {}


@pytest.mark.parametrize("caso", ["fora da suspensão", "há pouco", "fora da rede", "falha velha", "ligado"])
def test_celular_fora_sem_falha_do_servidor_na_suspensao_nao_avisa(caso):
    # Fora da suspensão o robô já pausa e avisa sozinho; o celular fora da rede (o Rafael o levou),
    # há menos de 30 min ou com a última tentativa velha (o robô parou de tentar) não vira aviso.
    import celular_robo
    do_servidor = f"{celular_robo.DEPURACAO_RESPONDE}, mas o pareamento venceu"
    visto, falha_em, falha, ate = (AGORA - timedelta(minutes=50), AGORA - timedelta(minutes=5), do_servidor,
                                   AGORA + timedelta(hours=12))
    if caso == "fora da suspensão":
        ate = AGORA - timedelta(hours=1)
    elif caso == "há pouco":
        visto = AGORA - timedelta(minutes=20)
    elif caso == "fora da rede":
        falha = "o celular não está na rede privada (Tailscale desligado ou celular sem internet)"
    elif caso == "falha velha":
        visto, falha_em = AGORA - timedelta(hours=3), AGORA - timedelta(hours=1)
    else:
        falha_em = None
    _celular(visto, falha_em, falha, ate)
    mandados = []
    assert alertas.verificar([], AGORA, lambda texto: mandados.append(texto) or True,
                             (alertas.CELULAR_DO_SERVIDOR,)) == []
    assert mandados == []
