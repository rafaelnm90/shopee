"""Painel da Shopee Vídeo (Outros Canais): o assistente (pausa, vídeos por dia, horário e Enviar 1 Agora) e o robô automático (pausa, rascunhos por dia, horário, rascunhos para aprovar e treino)."""
import asyncio
from datetime import timedelta
import os

from conftest import consultar, rodar


def _textos(teclado):
    return [b.text for linha in teclado.keyboard for b in linha]


def _painel(bm):
    return bm.painel_shopee_video


def test_botao_fica_em_outros_canais_e_o_android_saiu_das_opcoes_do_servidor(bm):
    assert "Shopee Vídeo 🎬" in _textos(bm.obter_teclado_outros_canais())
    opcoes = _textos(bm.obter_teclado_opcoes_servidor())
    assert "Tutorial do Android 📖" not in opcoes and "Tela do Android 📱" not in opcoes


def test_painel_comeca_pausado_com_5_a_10_das_13h_as_22h(bm, Msg, Est):
    sv = _painel(bm)
    msg, est = Msg("Shopee Vídeo 🎬"), Est()
    rodar(sv.painel_handler(msg, est))
    texto = msg.saidas[-1]
    # A tela inicial diz quem posta agora e o que cada botão faz.
    assert "Quem posta agora" in texto and "ninguém" in texto and "O que cada botão faz" in texto
    assert "Fonte dos vídeos: <b>Autorais 🎥</b>" in texto
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.menu.state
    assert _textos(sv.teclado_painel(sv.ler_config())) == [
        "Rascunhos do Robô 📝", "Aprovados para Postar ⏳", "Robô Automático 🤖", "Modo Assistente 📲",
        "Fonte dos Vídeos 🎞️", "Grupo dos Amigos 👥", "Como Funciona ❓", "Voltar aos Canais 🔙"]
    msg = Msg("Modo Assistente 📲")
    rodar(sv.menu_assistente_handler(msg, est))
    texto = msg.saidas[-1]
    assert "Pausado" in texto and "5 a 10" in texto and "das 13h às 22h" in texto and "hoje:" in texto
    assert "Mandados hoje: <b>0</b>" in texto and "O que cada botão faz" in texto
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.menu_assistente.state
    teclado = _textos(sv.teclado_assistente(sv.ler_config()))
    for botao in ("Vídeos por Dia 📦", "Horário de Postagem ⏰", "Retomar Assistente ▶️", "Enviar 1 Agora 📤",
                  "Voltar à Shopee Vídeo 🔙"):
        assert botao in teclado
    assert "Tela do Android 📱" not in teclado and "Tutorial do Android 📖" not in teclado


def test_menu_do_robo_e_como_funciona(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    msg = Msg("Robô Automático 🤖")
    rodar(sv.menu_robo_handler(msg, est))
    texto = msg.saidas[-1]
    assert "Robô Automático" in texto and "Pausado" in texto and "Celular: ⚠️" in texto
    assert "O que cada botão faz" in texto and "Testar Caminho 🧭" in texto and "Fila de Rascunhos 🗂️" in texto
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.menu_robo.state
    assert _textos(sv.teclado_robo(sv.ler_config())) == [
        "Retomar Postagem ▶️", "Rascunhos do Robô 📝", "Aprovados para Postar ⏳", "Fila de Rascunhos 🗂️",
        "Preparar 1 Agora ⚡",
        "Histórico do Robô 📋", "Edição dos Vídeos ✂️",
        "Rascunhos por Dia 📦", "Horário do Robô 🕗", "Fazer Agora ⏩", "Produtos a Mais 🛍️",
        "Testar Caminho 🧭", "Celular do Robô 📱", "Vídeo de IA ✨", "Aprovação 👍", "Comentários 💬",
        "Voltar à Shopee Vídeo 🔙"]
    msg = Msg("Como Funciona ❓")
    rodar(sv.como_funciona_handler(msg, est))
    for trecho in ("Um cobre o outro", "Depuração por Wi-Fi", "Retomar Postagem ▶️", "Passo a Passo 📖"):
        assert trecho in msg.saidas[-1]
    assert len(msg.saidas[-1]) < 4096


def test_faixa_de_videos_por_dia_pede_confirmacao_e_grava(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    rodar(sv.pedir_faixa(Msg("Vídeos por Dia 📦"), est))
    rodar(sv.confirmar_faixa(Msg("3 - 7"), est))
    assert sv.ler_config()["limite_min"] == 5                             # só grava depois de aprovar
    msg = Msg("Aprovar ✅")
    rodar(sv.salvar_faixa(msg, est))
    config = sv.ler_config()
    assert (config["limite_min"], config["limite_max"]) == (3, 7)
    assert "3 a 7" in msg.saidas[0] and config["pausado"] is True           # o resto não muda


def test_faixa_invalida_pede_de_novo(bm, Msg, Est):
    sv = _painel(bm)
    for texto in ("dez", "0", "8-4", "10-90"):
        est = Est(estado=sv.ShopeeVideoFluxo.aguardando_faixa)
        msg = Msg(texto)
        rodar(sv.confirmar_faixa(msg, est))
        assert "⚠️" in msg.saidas[0], texto
        assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.aguardando_faixa.state
    assert sv.interpretar_faixa("6") == (6, 6) and sv.interpretar_faixa("5-10") == (5, 10)


def test_horario_de_postagem_e_dia_todo(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    rodar(sv.pedir_janela(Msg("Horário de Postagem ⏰"), est))
    rodar(sv.confirmar_janela(Msg("9-18"), est))
    rodar(sv.salvar_janela(Msg("Aprovar ✅"), est))
    config = sv.ler_config()
    assert (config["inicio"], config["fim"]) == (9, 18)
    assert sv.interpretar_janela("Dia Todo (24h) 🕛") == (0, 24)
    for errado in ("22-13", "8-25", "meio-dia"):
        assert sv.interpretar_janela(errado) is None, errado


def test_pausar_e_retomar_com_confirmacao(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    msg = Msg("Retomar Assistente ▶️")
    rodar(sv.pedir_pausa(msg, est))
    assert "Retomar" in msg.saidas[0] and "assistente" in msg.saidas[0] and sv.ler_config()["pausado"] is True
    rodar(sv.salvar_pausa(Msg("Confirmar Retomada ✅"), est))
    assert sv.ler_config()["pausado"] is False and sv.ler_config()["robo_pausado"] is True
    assert "Pausar Assistente ⏸️" in _textos(sv.teclado_assistente(sv.ler_config()))
    rodar(sv.pedir_pausa(Msg("Pausar Assistente ⏸️"), est))
    rodar(sv.salvar_pausa(Msg("Confirmar Pausa ✅"), est))
    assert sv.ler_config()["pausado"] is True


def test_botao_antigo_do_teclado_ainda_pausa_o_assistente(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    rodar(sv.pedir_pausa(Msg("Retomar Robô ▶️"), est))
    rodar(sv.salvar_pausa(Msg("Confirmar Retomada ✅"), est))
    assert sv.ler_config()["pausado"] is False and sv.ler_config()["robo_pausado"] is True


def test_pausa_do_robo_automatico_e_separada_e_o_botao_troca(bm, Msg, Est, monkeypatch):
    sv, est = _painel(bm), Est()
    monkeypatch.setattr(sv.celular_robo, "reconectar_sozinho", lambda **_k: (True, "moto g(100)"))
    config = sv.ler_config()
    assert "Retomar Postagem ▶️" in _textos(sv.teclado_robo(config))           # os dois começam pausados
    assert "Retomar Assistente ▶️" in _textos(sv.teclado_assistente(config))
    msg = Msg("Retomar Postagem ▶️")
    rodar(sv.pedir_pausa_robo(msg, est))
    assert "robô automático" in msg.saidas[0]
    rodar(sv.salvar_pausa_robo(Msg("Confirmar Retomada ✅"), est))
    config = sv.ler_config()
    assert config["robo_pausado"] is False and config["pausado"] is True
    assert config["robo_retomado_em"]               # o alerta de robô sem rodar conta daqui
    assert "Pausar Postagem ⏸️" in _textos(sv.teclado_robo(config))
    assert "Retomar Assistente ▶️" in _textos(sv.teclado_assistente(config))
    rodar(sv.pedir_pausa_robo(Msg("Pausar Postagem ⏸️"), est))
    rodar(sv.salvar_pausa_robo(Msg("Confirmar Pausa ✅"), est))
    assert sv.ler_config()["robo_pausado"] is True


def test_retomar_postagem_sem_o_celular_continua_pausado_e_diz_o_que_fazer(bm, Msg, Est, monkeypatch):
    sv, est = _painel(bm), Est()
    monkeypatch.setattr(sv.celular_robo, "reconectar_sozinho",
                        lambda: (False, "a Depuração por Wi-Fi está desligada no celular"))
    msg = Msg("Confirmar Retomada ✅")
    rodar(sv.salvar_pausa_robo(msg, est))
    assert sv.ler_config()["robo_pausado"] is True
    assert "Não retomei" in msg.saidas[1] and "Depuração por Wi-Fi" in msg.saidas[1]
    assert "Retomar Postagem ▶️" in _textos(sv.teclado_robo(sv.ler_config()))


def test_um_cobre_o_outro_robo_ativo_deixa_o_assistente_em_espera(bm, monkeypatch):
    sv = _painel(bm)
    pedidos = []

    async def preparar(bot, admin_id, agora=None, fonte=None, cobrindo=False, na_hora=False, horario=None):
        pedidos.append(fonte)
        return "postagem mandada no seu privado"

    monkeypatch.setattr(sv.assistente, "preparar_e_enviar", preparar)
    monkeypatch.setattr(sv.assistente, "decidir_envio", lambda config, adianto: not config["pausado"])
    sv.alterar_config(pausado=False, robo_pausado=False)
    rodar(sv.verificar_envio())
    assert pedidos == []
    assert "Em espera" in sv.texto_assistente(sv.ler_config())
    assert "o Robô Automático" in sv.texto_painel(sv.ler_config())
    # O celular desconectou: o robô pausou sozinho, e o assistente volta a mandar.
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="celular desconectado")
    rodar(sv.verificar_envio())
    assert pedidos == ["autorais"]
    assert "o Motorola desconectou" in sv.texto_painel(sv.ler_config())
    assert "o Motorola desconectou" in sv.texto_robo(sv.ler_config())


def test_o_video_da_1a_hora_depois_da_suspensao_e_preparado_ainda_dentro_dela(bm, monkeypatch, relogio):
    # O vídeo do horário é preparado 1 h antes: no dia em que a suspensão acaba (13h20, mais a folga), o das 13h50 era pulado
    # às 12h50, porque a conta ainda estava suspensa no preparo. O das 13h10, que chegaria dentro dela, continua pulado.
    from datetime import datetime
    import db
    from fuso import fuso_horario
    sv = _painel(bm)
    pedidos = []

    async def preparar(bot, admin_id, agora=None, fonte=None, cobrindo=False, na_hora=False, horario=None):
        pedidos.append(horario.strftime("%H:%M"))
        return "postagem mandada no seu privado"

    monkeypatch.setattr(sv.assistente, "preparar_e_enviar", preparar)
    monkeypatch.setattr(sv.assistente, "adianto_do_claude", lambda fonte: timedelta(hours=1))
    relogio("12:15")
    dia = datetime.now(fuso_horario)
    sv.alterar_config(pausado=False, robo_pausado=True, robo_suspenso_ate=f"{dia:%Y-%m-%d} 13:20:28")
    db.salvar_config(sv.assistente.CHAVE_DIA, {"data": f"{dia:%Y-%m-%d}", "horarios": ["11:40", "13:10", "13:50", "15:00"], "feitos": 1})
    rodar(sv.verificar_envio())
    assert pedidos == [] and db.ler_config(sv.assistente.CHAVE_DIA, {})["feitos"] == 2
    relogio("12:50")
    rodar(sv.verificar_envio())
    rodar(sv.verificar_envio())
    assert pedidos == ["13:50"]


def test_limpeza_das_4h_com_o_robo_pausado_fica_no_registro(bm, monkeypatch, relogio):
    # Checkup de 01/11: "descurtir tudo (4h): 0 de 1", sem dizer que o celular estava fora desde
    # 22:05 da véspera (o robô pausado sozinho nem roda). O registro guarda o porquê, uma vez por dia.
    relogio("04:10")
    sv = _painel(bm)

    async def rodar_robo(*argumentos):
        raise AssertionError("o robô pausado não roda")

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)

    def anotados():
        return consultar("SELECT COUNT(*), MIN(resultado), MAX(ok) FROM registro_processos "
                         "WHERE processo = 'descurtir tudo (4h)'")
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="celular desconectado")
    rodar(sv.verificar_robo())
    rodar(sv.verificar_robo())
    assert anotados() == (1, "celular fora (robô pausado)", None)
    # Pausado pelo Rafael (no outro dia), o motivo é a pausa.
    sv.robo.gravar_estado(descurtir_sem_celular="")
    sv.alterar_config(robo_pausa_motivo="")
    rodar(sv.verificar_robo())
    assert consultar("SELECT resultado FROM registro_processos WHERE processo = 'descurtir tudo (4h)' "
                     "ORDER BY rowid DESC") == ("robô pausado",)


def test_na_hora_do_descurtir_a_rodada_que_nao_sai_fica_no_registro(bm, monkeypatch, relogio):
    # A limpeza das 4h que não roda tem de dizer por quê: a rodada que o painel não põe no
    # celular nessa hora (a anterior ainda nele, outro processo com a trava) fica no registro.
    relogio("04:10")
    sv = _painel(bm)

    async def rodar_robo(*argumentos):
        raise AssertionError("com o celular ocupado, a rodada não sai")

    class Trava:
        def __init__(self, presa):
            self.presa = presa

        def locked(self):
            return self.presa

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "robo_ocupado", lambda: True)
    sv.alterar_config(robo_pausado=False, robo_inicio=8, robo_fim=22)
    monkeypatch.setattr(sv, "_rodada", Trava(True))
    rodar(sv.verificar_robo())
    monkeypatch.setattr(sv, "_rodada", Trava(False))
    rodar(sv.verificar_robo())
    anotados = [linha[2] for linha in sv.robo.registro_processos.sequencia(
        "shopee_video", sv.robo.PROCESSO_SEM_LIMPEZA, "2000-01-01 00:00:00")]
    assert anotados == ["a rodada anterior ainda no celular",
                        "o celular com outro processo (o explorar ou uma rodada de antes do reinício do bot)"]


def test_pausa_sem_o_celular_guarda_os_horarios_e_a_do_rafael_pula(bm, monkeypatch):
    # 28/10: o celular caiu às 15:05 e, na volta, nenhum rascunho saiu pelos horários da tarde:
    # o painel pulava os horários em qualquer pausa. Na pausa sozinha, sem o celular, eles ficam,
    # e na volta voltam ao resto do dia (pedido do Rafael de 01/11, no lugar da P16).
    from datetime import datetime
    from fuso import fuso_horario
    sv = _painel(bm)
    rodadas = []

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="celular desconectado", robo_inicio=0, robo_fim=24)
    hoje = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    sv.robo.db.salvar_config(sv.robo.CHAVE_DIA, {"data": hoje, "horarios": ["00:00"], "feitos": 0})
    rodar(sv.verificar_robo())
    assert sv.robo.estado_do_dia(sv.robo.ler_config())["feitos"] == 0 and rodadas == []
    # Pausado pelo Rafael, o horário passa sem rascunho (e sem cobrança no checkup).
    sv.alterar_config(robo_pausa_motivo="")
    rodar(sv.verificar_robo())
    estado = sv.robo.estado_do_dia(sv.robo.ler_config())
    assert (estado["feitos"], estado["sem_tentar"]) == (1, 1) and rodadas == []



def test_retomar_diz_o_que_ficou_para_tras_e_como_volta(bm, Msg, Est, monkeypatch):
    # Pedido do Rafael (01/11): o que ficou para trás no dia (horários de rascunho e aprovados
    # atrasados) volta sozinho, espalhado no resto do dia; a resposta do Retomar diz isso.
    from datetime import datetime
    from fuso import fuso_horario
    sv = _painel(bm)
    monkeypatch.setattr(sv.celular_robo, "reconectar_sozinho", lambda **_k: (True, "moto g(100)"))
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="celular desconectado", robo_inicio=0, robo_fim=24)
    hoje = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    sv.robo.db.salvar_config(sv.robo.CHAVE_DIA, {"data": hoje, "horarios": ["00:00"] * 3, "feitos": 0})
    for _ in range(2):
        sv.robo.atualizar(sv.robo.criar("video:1", None), estado="aprovado", postar_em="2026-01-01 10:00:00")
    msg = Msg("Confirmar Retomada ✅")
    rodar(sv.salvar_pausa_robo(msg, Est()))
    texto = next(t for t in msg.saidas if "retomado" in t)
    assert "Ficou para trás hoje: 3 horário(s) de rascunho e 2 aprovado(s) atrasado(s)" in texto
    assert "pelo menos 30 min entre um e outro" in texto and "sai amanhã cedo" in texto

def test_retomar_depois_do_celular_desconectado_diz_celular_de_volta(bm, Msg, Est, monkeypatch):
    # P205 1: os alertas do 🚨 CELULAR DESCONECTADO param no Retomar Postagem ▶️, com o ✅ CELULAR DE VOLTA.
    sv = _painel(bm)
    monkeypatch.setattr(sv.celular_robo, "reconectar_sozinho", lambda **_k: (True, "moto g(100)"))
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="celular desconectado", robo_inicio=0, robo_fim=24)
    sv.robo.gravar_estado(alerta_desconectado={"motivo": "x", "em": "2026-10-22 09:00:00", "id": 7})
    msg = Msg("Confirmar Retomada ✅")
    rodar(sv.salvar_pausa_robo(msg, Est()))
    texto = next(t for t in msg.saidas if "retomado" in t)
    assert texto.startswith(sv.robo.CELULAR_DE_VOLTA) and sv.robo.ler_estado()["alerta_desconectado"] == {}
    # Sem alerta de antes, o Retomar responde como sempre.
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="")
    msg = Msg("Confirmar Retomada ✅")
    rodar(sv.salvar_pausa_robo(msg, Est()))
    assert next(t for t in msg.saidas if "retomado" in t).startswith("▶️")


def test_agendador_confere_o_celular_desconectado_so_com_a_pausa_sem_o_celular(bm, monkeypatch):
    # P205 1: com a Postagem pausada sem o celular, a cada 15 min o painel confere (o robô manda o alerta
    # de novo de hora em hora, ou o CELULAR DE VOLTA); pausada pelo Rafael, não.
    sv = _painel(bm)
    conferidos = []
    monkeypatch.setattr(sv.robo, "lembrar_celular_desconectado", lambda agora=None: conferidos.append(1))
    monkeypatch.setattr(sv.robo, "pedidos_de_agora", lambda agora=None: [])
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="", robo_inicio=0, robo_fim=24)
    rodar(sv.verificar_robo())
    assert conferidos == []
    sv.alterar_config(robo_pausa_motivo="celular desconectado")
    rodar(sv.verificar_robo())
    assert conferidos == [1]
    # Um erro na conferência não derruba o agendador.
    monkeypatch.setattr(sv.robo, "lembrar_celular_desconectado", lambda agora=None: 1 / 0)
    rodar(sv.verificar_robo())


def test_agendador_confere_o_celular_no_curso_com_a_postagem_pausada(bm, monkeypatch):
    # Pedido do Rafael (07/12/2026): pausado pelo curso (ou por ele no meio do curso), o celular fora avisa de hora em
    # hora (robo.lembrar_celular_no_curso); sem o curso, a pausa dele não confere nada.
    sv = _painel(bm)
    conferidos = []
    monkeypatch.setattr(sv.robo, "lembrar_celular_no_curso", lambda agora=None: conferidos.append(1))
    monkeypatch.setattr(sv.robo, "pedidos_de_agora", lambda agora=None: [])
    monkeypatch.setattr(sv, "pausa_do_curso", lambda agora=None: "")
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", False)
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="", robo_inicio=0, robo_fim=24)
    rodar(sv.verificar_robo())
    assert conferidos == []
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", True)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_O_DIA_TODO", True)
    sv.alterar_config(robo_pausa_motivo=sv.cursos_robo.MOTIVO_DA_PAUSA)
    rodar(sv.verificar_robo())
    assert conferidos == [1]
    # Um erro na conferência não derruba o agendador.
    monkeypatch.setattr(sv.robo, "lembrar_celular_no_curso", lambda agora=None: 1 / 0)
    rodar(sv.verificar_robo())


def test_o_curso_que_acaba_na_suspensao_diz_que_os_videos_esperam_a_conta(bm, monkeypatch, relogio):
    # Os cursos acabam em 28/12/2026, e a conta fica suspensa até 02/01: o aviso da volta não promete os vídeos antes dela.
    from datetime import datetime
    from fuso import fuso_horario
    relogio("09:00")
    sv = _painel(bm)
    fim = datetime.now(fuso_horario) + timedelta(days=5)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", False)
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo=sv.cursos_robo.MOTIVO_DA_PAUSA, pausado_pelo_curso_em="2026-12-04 10:00:00",
                      robo_suspenso_ate=fim.strftime("%Y-%m-%d %H:%M:%S"))
    aviso = sv.pausa_do_curso()
    assert f"suspensa pela Shopee até <b>{fim:%d/%m às %H:%M}</b>" in aviso and "não prepara nem posta vídeo" in aviso
    assert not sv.ler_config()["robo_pausado"] and sv.robo.ler_estado()["treino_depois_da_suspensao"]


def test_com_as_aulas_todas_gravadas_o_robo_volta_sozinho_e_o_aviso_diz_isso(bm, monkeypatch):
    sv = _painel(bm)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", True)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_O_DIA_TODO", True)
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo=sv.cursos_robo.MOTIVO_DA_PAUSA, pausado_pelo_curso_em="2026-12-04 10:00:00")
    assert sv.pausa_do_curso() == "" and sv.ler_config()["robo_pausado"]
    sv.cursos_robo._anotar(aulas_acabaram_em="2027-01-03 05:10:00")
    aviso = sv.pausa_do_curso()
    assert "As aulas dos cursos estão todas gravadas" in aviso and "Curso terminado" not in aviso
    assert not sv.ler_config()["robo_pausado"] and sv.pausa_do_curso() == ""


def test_a_pausa_no_meio_do_curso_volta_sozinha_no_fim(bm, Msg, Est, monkeypatch):
    # Pedido do Rafael (07/12/2026): retomado no meio do curso e pausado de novo por ele, o robô volta a postar sozinho
    # quando o curso termina (a pausa dele de antes do curso continua valendo no fim).
    sv = _painel(bm)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", True)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_O_DIA_TODO", True)
    # A pausa de 07/12, feita antes desta mudança: o motivo vazio vira o do curso na conferência seguinte.
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="", pausado_pelo_curso_em="2026-12-04 10:00:00",
                      robo_retomado_em="2026-12-07 00:43:00")
    assert sv.pausa_do_curso() == ""
    assert sv.ler_config()["robo_pausa_motivo"] == sv.cursos_robo.MOTIVO_DA_PAUSA
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", False)
    assert sv.pausa_do_curso() == sv.AVISO_DA_VOLTA_DO_CURSO and not sv.ler_config()["robo_pausado"]
    # Pelo botão, no meio do curso: a pausa já sai como a do curso, e a mensagem diz que ele volta sozinho.
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", True)
    sv.alterar_config(robo_pausado=False, robo_pausa_motivo="", pausado_pelo_curso_em="2026-12-08 10:00:00",
                      robo_retomado_em="2026-12-08 11:00:00")
    msg = Msg("Confirmar Pausa ✅")
    rodar(sv.salvar_pausa_robo(msg, Est()))
    assert "volta a postar sozinho" in msg.saidas[0]
    assert sv.ler_config()["robo_pausa_motivo"] == sv.cursos_robo.MOTIVO_DA_PAUSA
    # Fora do curso, a pausa do botão é a de sempre.
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", False)
    sv.alterar_config(robo_pausado=False, robo_pausa_motivo="", pausado_pelo_curso_em="")
    msg = Msg("Confirmar Pausa ✅")
    rodar(sv.salvar_pausa_robo(msg, Est()))
    assert "volta a postar sozinho" not in msg.saidas[0] and sv.ler_config()["robo_pausa_motivo"] == ""


def test_reconectar_acha_a_porta_sozinho_antes_de_pedir(bm, Msg, Est, monkeypatch):
    sv = _painel(bm)
    monkeypatch.setattr(sv.celular_robo, "ler", lambda: {"pareado_em": "2026-10-17 10:00:00", "ip": "100.1.2.3"})
    monkeypatch.setattr(sv.celular_robo, "reconectar_sozinho", lambda **_k: (True, "motorola moto g(100), Android 12"))

    async def texto_celular():
        return "📱 Celular do Robô"

    monkeypatch.setattr(sv, "texto_celular", texto_celular)
    msg = Msg("Reconectar Celular 🔄")
    rodar(sv.pedir_reconexao(msg, Est()))
    assert "Celular conectado" in msg.saidas[1] and "porta" not in msg.saidas[1]


def test_rascunhos_por_dia_e_horario_do_robo(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    rodar(sv.pedir_faixa_robo(Msg("Rascunhos por Dia 📦"), est))
    rodar(sv.confirmar_faixa_robo(Msg("2-4"), est))
    assert sv.ler_config()["robo_limite_max"] == 2                         # só grava depois de aprovar
    rodar(sv.salvar_faixa_robo(Msg("Aprovar ✅"), est))
    rodar(sv.pedir_janela_robo(Msg("Horário do Robô 🕗"), est))
    rodar(sv.confirmar_janela_robo(Msg("9-21"), est))
    rodar(sv.salvar_janela_robo(Msg("Aprovar ✅"), est))
    config = sv.ler_config()
    assert (config["robo_limite_min"], config["robo_limite_max"], config["robo_inicio"], config["robo_fim"]) == (2, 4, 9, 21)
    assert (config["limite_min"], config["inicio"]) == (5, 13)                # o assistente não muda
    texto = sv.texto_robo(config)
    assert "Rascunhos por dia: <b>2 a 4</b>" in texto and "Horário do robô: <b>das 9h às 21h</b>" in texto
    # O explorar no celular segue o mesmo horário.
    assert sv.robo.ps.horario_das_rodadas() == (9, 21)
    msg = Msg("30")
    rodar(sv.confirmar_faixa_robo(msg, Est(estado=sv.ShopeeVideoFluxo.aguardando_faixa_robo)))
    assert "⚠️" in msg.saidas[0]


def test_mudar_rascunhos_por_dia_ou_o_horario_do_robo_refaz_o_plano_de_hoje(bm, Msg, Est, relogio):
    # Escolha do Rafael (06/11, P157 1): a faixa e o Horário do Robô mudados valem já hoje. E o que
    # já saiu hoje entra na conta (pedido dele logo depois): só sai o que falta, e a resposta diz.
    from datetime import datetime
    from fuso import fuso_horario
    relogio("10:00")
    sv = _painel(bm)
    hoje = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    sv.db.salvar_config(sv.robo.CHAVE_DIA, {"data": hoje, "horarios": ["09:03", "21:03"], "feitos": 1})
    sv.robo.atualizar(sv.robo.criar("video:1", None), estado="postado", criado_em=f"{hoje} 09:03:00")
    msg = Msg("Aprovar ✅")
    rodar(sv.salvar_faixa_robo(msg, Est({"faixa": [8, 8]})))
    plano = sv.db.ler_config(sv.robo.CHAVE_DIA)
    futuros = [h for h in plano["horarios"] if h > "10:00"]
    assert (len(plano["horarios"]), plano["feitos"], len(futuros)) == (8, 1, 7)
    assert plano["feito_com"]["faixa"] == [8, 8]
    assert (f"O plano de hoje foi refeito: <b>8</b> rascunho(s) no dia; já saíram <b>1</b> hoje; falta(m) <b>7</b>, "
            f"o próximo às <b>{futuros[0]}</b>.") in msg.saidas[0]
    msg = Msg("Aprovar ✅")
    rodar(sv.salvar_janela_robo(msg, Est({"janela": [10, 14]})))
    plano = sv.db.ler_config(sv.robo.CHAVE_DIA)
    futuros = [h for h in plano["horarios"] if h > "10:00"]
    assert futuros and all("10:30" <= h < "14:00" for h in futuros) and plano["feitos"] + len(futuros) == 8
    assert "O plano de hoje foi refeito" in msg.saidas[0]
    # Com mais saídos que o número novo, a resposta diz que nenhum a mais sai hoje.
    msg = Msg("Aprovar ✅")
    rodar(sv.salvar_faixa_robo(msg, Est({"faixa": [1, 1]})))
    assert "O plano de hoje foi refeito: <b>1</b> rascunho(s) no dia; já saíram <b>1</b> hoje; nenhum a mais hoje." \
        in msg.saidas[0]


def test_rascunhos_por_dia_com_os_botoes_faixa_e_fixo(bm, Msg, Est):
    # Pedido do Rafael (vídeo de 22/10): escolher Faixa ou Fixo num botão e só depois
    # digitar os números.
    sv, est = _painel(bm), Est()
    rodar(sv.pedir_faixa_robo(Msg("Rascunhos por Dia 📦"), est))
    assert _textos(sv.teclado_faixa_ou_fixo) == ["Faixa 🎲", "Fixo 📌", "Cancelar ❌"]
    assert est.estado == sv.ShopeeVideoFluxo.aguardando_tipo_faixa_robo
    rodar(sv.escolher_tipo_faixa(Msg("Faixa 🎲"), est))
    for errado in ("2", "3-3"):                                          # faixa pede mínimo < máximo
        msg = Msg(errado)
        rodar(sv.confirmar_faixa_robo(msg, est))
        assert "⚠️" in msg.saidas[0] and est.estado == sv.ShopeeVideoFluxo.aguardando_faixa_robo
    rodar(sv.confirmar_faixa_robo(Msg("1-3"), est))
    rodar(sv.salvar_faixa_robo(Msg("Aprovar ✅"), est))
    assert (sv.ler_config()["robo_limite_min"], sv.ler_config()["robo_limite_max"]) == (1, 3)

    est = Est()
    rodar(sv.pedir_faixa_robo(Msg("Rascunhos por Dia 📦"), est))
    rodar(sv.escolher_tipo_faixa(Msg("Fixo 📌"), est))
    msg = Msg("1-3")                                                     # fixo pede um número só
    rodar(sv.confirmar_faixa_robo(msg, est))
    assert "⚠️" in msg.saidas[0]
    msg = Msg("4")
    rodar(sv.confirmar_faixa_robo(msg, est))
    assert "<b>4 (fixo)</b>" in msg.saidas[0]
    rodar(sv.salvar_faixa_robo(Msg("Aprovar ✅"), est))
    assert (sv.ler_config()["robo_limite_min"], sv.ler_config()["robo_limite_max"]) == (4, 4)


def test_videos_por_dia_do_assistente_com_os_botoes_faixa_e_fixo(bm, Msg, Est):
    # Escolha do Rafael (22/10): o assistente igual ao robô.
    sv, est = _painel(bm), Est()
    msg = Msg("Vídeos por Dia 📦")
    rodar(sv.pedir_faixa(msg, est))
    assert "Faixa 🎲" in msg.saidas[0] and "Fixo 📌" in msg.saidas[0]
    assert est.estado == sv.ShopeeVideoFluxo.aguardando_tipo_faixa
    msg = Msg("Fixo 📌")
    rodar(sv.escolher_tipo_faixa(msg, est))
    assert "vídeos por dia" in msg.saidas[0] and est.estado == sv.ShopeeVideoFluxo.aguardando_faixa
    msg = Msg("5-10")
    rodar(sv.confirmar_faixa(msg, est))
    assert "⚠️" in msg.saidas[0]
    rodar(sv.confirmar_faixa(Msg("6"), est))
    rodar(sv.salvar_faixa(Msg("Aprovar ✅"), est))
    assert (sv.ler_config()["limite_min"], sv.ler_config()["limite_max"]) == (6, 6)
    assert (sv.ler_config()["robo_limite_min"], sv.ler_config()["robo_limite_max"]) == (1, 2)   # o robô não muda


def test_cancelar_na_escolha_de_faixa_ou_fixo_volta_a_tela_de_origem(bm, Msg, Est):
    sv = _painel(bm)
    for estado, tela in (("aguardando_tipo_faixa_robo", sv.ShopeeVideoFluxo.menu_robo),
                         ("aguardando_tipo_faixa", sv.ShopeeVideoFluxo.menu_assistente)):
        est = Est()
        rodar(sv.voltar_depois_de_cancelar(Msg("Cancelar ❌"), est, f"ShopeeVideoFluxo:{estado}"))
        assert est.estado == tela


def test_numeros_do_segundo_nivel_do_video_de_ia_mudam_no_painel(bm, Msg, Est):
    # Escolha do Rafael (18/11, P252 1): "Os números mudam no painel": vendidos mínimos, preço mínimo (sem máximo) e
    # canais do Espião, um botão para cada, na tela do Vídeo de IA ✨.
    sv, est = _painel(bm), Est()
    msg = Msg("Vendidos Mínimos 📦")
    rodar(sv.filtro_video_ia_handler(msg, est))
    assert est.estado == sv.ShopeeVideoFluxo.aguardando_filtro_video_ia
    assert "Agora: <b>1.000</b>" in msg.saidas[-1] and "(ex.: <code>1000</code>)" in msg.saidas[-1]
    assert "<code>0</code> tira este corte" in msg.saidas[-1]
    # O que não é número não muda nada e pergunta de novo.
    msg = Msg("muitos")
    rodar(sv.receber_filtro_video_ia(msg, est))
    assert "Mande só o número" in msg.saidas[-1] and est.estado == sv.ShopeeVideoFluxo.aguardando_filtro_video_ia
    assert sv.robo.filtros_do_video_de_ia()["video_ia_vendidos_minimos"] == 1000
    msg = Msg("2.500")
    rodar(sv.receber_filtro_video_ia(msg, est))
    assert sv.robo.ler_config()["video_ia_vendidos_minimos"] == 2500
    assert "vendidos mínimos agora é <b>2.500</b>" in msg.saidas[-2]
    assert "já venderam 2.500 ou mais" in msg.saidas[-1] and est.estado == sv.ShopeeVideoFluxo.menu_robo
    # O preço aceita vírgula e o R$; o exemplo da próxima pergunta é o de agora.
    rodar(sv.filtro_video_ia_handler(Msg("Preço Mínimo 💲"), est))
    msg = Msg("R$ 19,90")
    rodar(sv.receber_filtro_video_ia(msg, est))
    assert sv.robo.ler_config()["video_ia_preco_minimo"] == 19.9 and "custam a partir de R$ 19,90" in msg.saidas[-1]
    msg = Msg("Preço Mínimo 💲")
    rodar(sv.filtro_video_ia_handler(msg, est))
    assert "Agora: <b>R$ 19,90</b>" in msg.saidas[-1] and "(ex.: <code>19,90</code>)" in msg.saidas[-1]
    # Canais: 0 deixa só os que o Espião não viu.
    rodar(sv.filtro_video_ia_handler(Msg("Canais do Espião 🕵️"), est))
    msg = Msg("0")
    rodar(sv.receber_filtro_video_ia(msg, est))
    assert sv.robo.ler_config()["video_ia_canais_maximos"] == 0
    assert "não apareceram em nenhum canal do Espião" in msg.saidas[-1]
    assert sv.interpretar_filtro("video_ia_canais_maximos", "1000") is None
    assert sv.interpretar_filtro("video_ia_preco_minimo", "1.200") == 1200.0
    assert sv.interpretar_filtro("video_ia_preco_minimo", "20.5") == 20.5
    # No registro (o checkup é público), só qual número mudou, nunca o valor.
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ? ORDER BY id DESC LIMIT 1",
                     sv.PROCESSO_DO_VIDEO_DE_IA) == ("filtro do produto mudado no painel", "canais do Espião")
    # O Cancelar ❌ volta à tela do Vídeo de IA ✨, sem mudar nada.
    est, msg = Est(), Msg("Cancelar ❌")
    rodar(sv.voltar_depois_de_cancelar(msg, est, "ShopeeVideoFluxo:aguardando_filtro_video_ia"))
    assert "✨ <b>Vídeo de IA</b>" in msg.saidas[-1] and est.estado == sv.ShopeeVideoFluxo.menu_robo


def test_aprovacao_liga_e_desliga_no_painel_e_decide_os_que_esperam(bm, Msg, Est, monkeypatch):
    # Pedido do Rafael (18/11): um botão para ligar ou desligar a validação dele, ligada de começo (P227); desligada,
    # o robô posta sozinho. Desligar pede confirmação e pergunta o que fazer com os rascunhos que já esperam.
    sv, est = _painel(bm), Est()
    assert sv.PROCESSO_DA_APROVACAO == sv.robo.PROCESSO_DA_APROVACAO
    assert "👍 Aprovação: ✅ <b>ligada</b>" in sv.texto_robo(sv.ler_config())
    assert "só posta o que você aprovar" in sv.texto_robo(sv.ler_config())
    msg = Msg("Aprovação 👍")
    rodar(sv.aprovacao_handler(msg, est))
    for trecho in ("Agora: ✅ <b>ligada</b>", "Desligada, o robô aprova sozinho cada rascunho novo",
                   "ponto(s) de penalidade", "O que cada botão faz", "é recusado sozinho: sai do celular",
                   "o que você aprovou volta para você"):
        assert trecho in msg.saidas[-1], trecho
    assert _textos(sv.teclado_aprovacao(sv.ler_config())) == ["Desligar Aprovação ⏸️", "Voltar ao Robô 🔙"]
    # Sem rascunho esperando: só a confirmação.
    msg = Msg("Desligar Aprovação ⏸️")
    rodar(sv.pedir_desligar_aprovacao(msg, est))
    assert "<b>Desligar a aprovação?</b>" in msg.saidas[-1] and "já espera" not in msg.saidas[-1]
    # A confirmação diz o que acontece com o que não consegue ir ao ar (P254 3).
    assert "O que não conseguir ir ao ar em 3 tentativas, o robô recusa sozinho" in msg.saidas[-1]
    assert est.estado == sv.ShopeeVideoFluxo.aguardando_confirmacao_aprovacao
    # O Cancelar ❌ volta à tela, sem mudar nada.
    msg = Msg("Cancelar ❌")
    rodar(sv.voltar_depois_de_cancelar(msg, est, "ShopeeVideoFluxo:aguardando_confirmacao_aprovacao"))
    assert "👍 <b>Aprovação dos rascunhos</b>" in msg.saidas[-1] and sv.robo.aprovacao_ligada()
    rodar(sv.pedir_desligar_aprovacao(Msg("Desligar Aprovação ⏸️"), est))
    msg = Msg(sv.BOTAO_CONFIRMAR_DESLIGAR)
    rodar(sv.desligar_aprovacao(msg, est))
    assert sv.robo.aprovacao_ligada() is False and "Aprovação <b>desligada</b>" in msg.saidas[-2]
    assert "Agora: ⏸️ <b>desligada</b>" in msg.saidas[-1]
    assert "posta sozinho cada rascunho novo" in sv.texto_robo(sv.ler_config())
    # Ligar vale na hora.
    msg = Msg("Ligar Aprovação ✅")
    rodar(sv.ligar_aprovacao_handler(msg, est))
    assert sv.robo.aprovacao_ligada() is True and "Aprovação <b>ligada</b>" in msg.saidas[-2]
    # Com rascunhos esperando: ele escolhe se eles vão também ou só os novos. A versão de antes de um rascunho
    # editado, que só se recusa, nunca é aprovada.
    um, dois = _rascunho(sv, "Um 👗"), _rascunho(sv, "Dois 👗")
    antes = _rascunho(sv, "Antes 👗")
    sv.robo.atualizar(antes, versao_de=dois)
    msg = MsgComMidia(Msg, "Desligar Aprovação ⏸️")
    rodar(sv.pedir_desligar_aprovacao(msg, est))
    assert "os <b>2</b> rascunhos que já esperam" in msg.saidas[-1]
    assert _textos(msg.teclados[-1]) == ["Aprovar Também os que Esperam ✅", "Só os Rascunhos Novos ⏭️", "Cancelar ❌"]
    msg = Msg(sv.BOTAO_DESLIGAR_SO_NOVOS)
    rodar(sv.desligar_aprovacao(msg, est))
    assert [r["id"] for r in sv.robo.esperando_aprovacao()] == [um, dois, antes]
    rodar(sv.ligar_aprovacao_handler(Msg("Ligar Aprovação ✅"), est))
    rodar(sv.pedir_desligar_aprovacao(Msg("Desligar Aprovação ⏸️"), est))
    msg = Msg(sv.BOTAO_DESLIGAR_E_APROVAR)
    rodar(sv.desligar_aprovacao(msg, est))
    assert [r["id"] for r in sv.robo.esperando_aprovacao()] == [antes]
    assert sorted(r["id"] for r in sv.robo.listar("aprovado")) == sorted([um, dois])
    # Os que o robô aprovou no Aprovar Também os que Esperam contam como aprovados sozinhos (P254 3).
    assert {sv.robo.pegar(i)["aprovado_por"] for i in (um, dois)} == {sv.robo.APROVADO_PELO_ROBO}
    assert "Os 2 que esperavam foram aprovados: o 1º vai ao ar por volta de" in msg.saidas[-2]
    # No registro (o checkup é público), só o que mudou e quantos.
    with sv.robo.db.conexao() as con:
        linhas = con.execute("SELECT resultado, detalhe FROM registro_processos WHERE processo = ? ORDER BY id",
                             (sv.PROCESSO_DA_APROVACAO,)).fetchall()
    assert [tuple(linha) for linha in linhas] == [
        ("desligada no painel", "nenhum esperando"), ("ligada no painel", ""),
        ("desligada no painel", "os que esperavam continuam esperando"), ("ligada no painel", ""),
        ("desligada no painel", "2 que esperavam aprovados")]


class MsgComMidia:
    """Mensagem que também guarda os vídeos e as fotos mandados."""

    def __init__(self, Msg, texto):
        self.msg, self.midias, self.teclados = Msg(texto), [], []

    def __getattr__(self, nome):
        return getattr(self.msg, nome)

    async def answer(self, texto, **kwargs):
        self.teclados.append(kwargs.get("reply_markup"))
        return await self.msg.answer(texto, **kwargs)

    async def answer_video(self, video, **kwargs):
        self.midias.append(("video", video.path, kwargs.get("caption", "")))

    async def answer_photo(self, foto, **kwargs):
        self.midias.append(("foto", foto.path, kwargs.get("caption", "")))

    async def answer_media_group(self, fotos, **kwargs):
        self.midias.append(("album", [foto.media.path for foto in fotos], fotos[0].caption or ""))


def test_edicao_dos_videos_comeca_desligada_e_liga_pelo_painel(bm, Msg, Est):
    # Escolha do Rafael (P37): a edição só vale nos vídeos dele (Autorais) e começa desligada,
    # até ele ver o exemplo e ligar.
    sv, est = _painel(bm), Est()
    assert not sv.ler_config()["edicao_ligada"] and "Edição dos vídeos: ⏸️" in sv.texto_robo(sv.ler_config())
    msg = Msg("Edição dos Vídeos ✂️")
    rodar(sv.edicao_handler(msg, est))
    texto = msg.saidas[-1]
    assert "todos os vídeos que o robô usa" in texto and "Viral" in texto and "Grupo Público" in texto
    assert "desligada" in texto and "O que cada botão faz" in texto
    # Pedido do Rafael (27/10): dois botões só, o Editor 1 sem legendas e o Editor 2 com legendas,
    # cada um com o vídeo completo e as versões. Escolha dele (28/10, P50 e P51): vai ao ar o
    # completo do Editor 2, nos rascunhos e no modo assistente; sem ele, o Editor 1.
    assert _textos(sv.teclado_edicao(sv.ler_config())) == [
        "Editor 1 sem Legendas 👀", "Editor 2 com Legendas ✨", "Ligar Edição ✅", "Capa com Chamada 🏷️",
        "Itens do Vídeo 🧩", "Voltar ao Robô 🔙"]
    assert "Editor 2 com legendas</b> (o que vai ao ar)" in texto
    assert "o vídeo original do Editor 2, nos rascunhos do robô e no modo assistente" in texto
    assert "ele vai com o Editor 1, sem legendas" in texto and "nada delas vai ao ar" in texto
    assert "(Editor 2, só o vídeo original, sem cortes)" in texto and "em teste" not in texto
    # Pedido do Rafael (vídeo de 28/10): o 1º vídeo é o original, sem cortes; as versões são modificadas.
    assert "vídeo original, sem cortar nada nem mudar a velocidade" in texto
    # Escolhas do Rafael (29/10, P81 e P82): a nossa miniatura não cobre o que o criador já pôs no canto
    # dela, e os quadros dele com a foto do produto não tiram as nossas legendas.
    assert "ou se o vídeo já tem legenda própria (os quadros do criador com a foto do produto não contam)" in texto
    # P212 1 (12/11): cada texto vai ao lugar livre do que o criador pôs por cima na hora em que aparece.
    assert ("cada um vai ao lugar que, na hora em que ele aparece, está livre do que o criador pôs por cima (o "
            "texto, a foto ou o quadro dele), e o que não tem lugar livre na hora dele sai, sem tirar os outros") in texto
    # P213 1 (12/11): com o canto ocupado, a miniatura vai inteira para o outro canto de cima, se ele estiver livre;
    # com os dois ocupados, fica de fora ou, com a coisa dele logo abaixo do canto, diminui (P97).
    assert "a nossa miniatura vai inteira para o outro canto de cima, se ele estiver livre" in texto
    assert ("com os dois ocupados, ela fica de fora ou, se a coisa dele fica logo abaixo do canto, diminui (até 2/3 "
            "do tamanho)") in texto
    assert ("O exemplo de cada editor</b>: primeiro o vídeo original, inteiro e sem cortes, só com as edições do "
            "editor, como vai ao ar; depois até 2 versões modificadas dele") in texto
    assert "segue dali (o que vinha antes vai para o fim)" in texto
    assert "a 1ª tem até uns 3/4 do vídeo original e a 2ª é a mais curta (pelo menos 8 s" in texto
    assert "Editor 3" not in texto and "Editor 4" not in texto
    rodar(sv.ligar_edicao_handler(Msg("Ligar Edição ✅"), est))
    assert sv.ler_config()["edicao_ligada"] and sv.edicao_video.vale_para("autorais")
    assert "Desligar Edição ⏸️" in _textos(sv.teclado_edicao(sv.ler_config()))
    rodar(sv.ligar_edicao_handler(Msg("Desligar Edição ⏸️"), est))
    assert not sv.edicao_video.vale_para("autorais")


def test_capa_com_chamada_comeca_desligada_mostra_a_medicao_e_liga_pelo_painel(bm, Msg, Est):
    # Escolha do Rafael (29/10, P76): a capa com chamada começa desligada; ele vê o exemplo e liga
    # em Edição dos Vídeos ✂️ → Capa com Chamada 🏷️. Pedido dele: sem atrapalhar os números.
    sv, est = _painel(bm), Est()
    assert "Capa com chamada: ⏸️ <b>desligada</b>" in sv.texto_robo(sv.ler_config())
    msg = Msg(sv.BOTAO_CAPA)
    rodar(sv.capa_handler(msg, est))
    texto = msg.saidas[-1]
    assert "<b>O número de visualizações</b>" in texto and "O que cada botão faz" in texto
    # Escolha do Rafael (30/10, P107): a frase numa faixa, na cor principal do produto (P159 2); a
    # foto aumenta até tampar a largura toda da capa (06/11, P168).
    assert "aumenta até tampar a largura toda da capa" in texto and "faixa na cor principal do produto" in texto
    # P169 1 e P196 1: com só o fio fino embaixo, a quadrada (a maioria) perde só uns 1% de cada lado; a de
    # outro formato estica até 15%, e o resto fica com a foto desfocada.
    assert "a foto quadrada, a maioria, perde só uns 1% de cada lado" in texto and "a própria foto desfocada" in texto
    assert "estica até 15% na largura" not in texto
    assert "um pouco menor" not in texto
    # Escolhas do Rafael (10/11, P188 2, P189 B e P196 1): a frase numa faixa no alto da capa, antes
    # da sacolinha, num tamanho harmônico (print de 07/11, 02:49), e embaixo só um fio fino, como no
    # vídeo aberto, com o número em cima da foto, longe da frase; no vídeo aberto, a mesma faixa, com a
    # frase parada. Nada no preto.
    assert "o robô escreve no alto da capa" in texto and "fica à esquerda da sacolinha" not in texto
    # P198 1 (10/11): a frase no meio da faixa, nas duas capas.
    assert "fica no meio da faixa, antes da sacolinha da Shopee (escolha sua, P198)" in texto
    assert "só um fio fino na mesma cor, como no vídeo aberto (escolha sua, P196)" in texto
    assert "num tamanho harmônico, em duas linhas" in texto
    assert "fica embaixo, em cima da foto, como nos outros posts do perfil, longe da frase" in texto
    assert "outra faixa na mesma cor" not in texto and "faixa de baixo" not in texto
    assert "a mesma faixa, com a frase parada no alto (escolha sua, P189)" in texto
    assert "o selo Fixado cobre o começo da frase" in texto and "Nada da capa fica no preto do fundo" in texto
    assert "com um fio em cima" not in texto and "pode passar por cima do começo da frase" not in texto
    # P173 (print de 07/11, 04:15): as faixas nunca ficam na cor do fundo da foto; a cor do produto
    # que sumiria nele dá lugar à 2ª cor do produto ou, sem ela, ao laranja.
    assert "A faixa e o fio nunca ficam na cor do fundo da foto (escolha sua)" in texto
    assert "vão na 2ª cor que mais se destaca no produto (no vermelho, no laranja da Shopee) ou, sem ela, num tom" in texto
    # P174 3: sem a 2ª cor, um tom mais escuro da cor do produto; no fundo escuro, um mais claro.
    assert "num tom mais escuro da cor do produto (no branco, um cinza-claro; no fundo escuro, um tom mais claro)" in texto
    assert "embaixo da frase fica o preto" not in texto
    assert "Até agora: 0 vídeo(s) sem a chamada e 0 com a chamada medidos na grade." in texto
    assert _textos(sv.teclado_capa(sv.ler_config())) == [
        "Ver Exemplo da Capa 👀", "Ligar Capa com Chamada ✅", "Voltar à Edição 🔙", "Voltar ao Robô 🔙"]
    rodar(sv.ligar_capa_handler(Msg(sv.BOTAO_LIGAR_CAPA), est))
    config = sv.ler_config()
    assert sv.edicao_video.capa_ligada() and config["capa_com_chamada_desde"]
    assert "Desligar Capa com Chamada ⏸️" in _textos(sv.teclado_capa(config))
    assert "Capa com chamada: ✅ <b>ligada</b> desde " in sv.texto_robo(config)
    # Escolha do Rafael (30/10, P100): ligada, a chamada vai em todos os vídeos.
    assert "(em todos os vídeos)" in sv.texto_robo(config)
    assert "vai em todos os vídeos" in sv.texto_capa(config, sv.robo.medicao_da_capa())
    rodar(sv.ligar_capa_handler(Msg(sv.BOTAO_DESLIGAR_CAPA), est))
    assert not sv.edicao_video.capa_ligada()
    assert consultar("SELECT resultado FROM registro_processos WHERE processo = ? ORDER BY rowid DESC",
                     "edição do vídeo: capa com chamada") == ("desligada",)
    # Com vídeos medidos na grade, a tela mostra o que a medição já tem (o painel é só do Rafael).
    for postado, chamada, vistas in (("2026-10-20 10:00:00", "", [["2026-10-21 10:00:00", 120]]),
                                     ("2026-10-27 10:00:00", "1", [["2026-10-28 09:00:00", 190]])):
        sv.robo.atualizar(sv.robo.criar("v", None), estado="postado", postado_em=postado, chamada=chamada,
                          marca="0f" * 8, vistas=vistas)
    medicao = sv.robo.visualizacoes.comparar(sv.robo.listar("postado"))
    texto = sv.texto_capa(sv.ler_config(), medicao)
    assert "Até agora: 1 vídeo(s) sem a chamada e 1 com a chamada medidos na grade." in texto
    assert ("Com 1 dia(s) de postado: sem a chamada, mediana de 120 visualizações; com a chamada, mediana de 190 "
            "visualizações.") in texto
    # A volta leva à Edição dos Vídeos.
    msg = Msg(sv.BOTAO_VOLTAR_EDICAO)
    rodar(sv.edicao_handler(msg, est))
    assert msg.saidas[-1].startswith("✂️ <b>Edição dos Vídeos</b>")


def test_tela_da_capa_cabe_numa_mensagem_com_a_medicao_mais_longa(bm):
    # A tela da Capa com Chamada vai numa mensagem só, e o Telegram recusa a que passa de 4096
    # letras (sem as marcas de HTML). Com a explicação das faixas brancas (P206 1 e P207 1), a tela
    # passaria do limite: ela tem de caber com a medição mais longa (números grandes nas duas idades),
    # ligada e desligada, com folga.
    import re
    sv = _painel(bm)
    grupo = {"videos": 9999, "lidos": 9999,
             "idades": {dias: (9999, 1234567.5) for dias in sv.robo.visualizacoes.IDADES_DA_COMPARACAO}}
    medicao = {"com": grupo, "sem": grupo, "sem_marca": 9999}
    for config in (sv.ler_config(), {**sv.ler_config(), "capa_com_chamada": True,
                                     "capa_com_chamada_desde": "2026-10-29 10:00:00"}):
        texto = sv.texto_capa(config, medicao)
        assert "Com 1 dia(s) de postado" in texto and "faixas brancas" in texto
        visivel = re.sub(r"<[^>]+>", "", texto)
        assert len(visivel.encode("utf-16-le")) // 2 <= sv.TAMANHO_DA_MENSAGEM - 200, len(visivel)


def test_exemplo_da_capa_manda_a_capa_e_o_pedaco_da_grade(bm, Msg, Est, monkeypatch):
    sv, est = _painel(bm), Est()
    monkeypatch.setattr(sv.edicao_video, "exemplo_capa", lambda: (
        "Copo Térmico", "", {"capa": b"capa", "grade": b"grade", "chamada": "Gelado por 12 horas"}))
    msg = MsgComMidia(Msg, sv.BOTAO_EXEMPLO_DA_CAPA)
    rodar(sv.exemplo_capa_handler(msg, est))
    tipo, caminhos, legenda = msg.midias[-1]
    assert tipo == "album" and [os.path.basename(c) for c in caminhos] == ["capa.png", "grade.png"]
    assert "Copo Térmico" in legenda and "“Gelado por 12 horas”" in legenda and "não foi postado" in legenda
    assert "O número de visualizações fica embaixo, em cima da foto, longe da frase (embaixo, só o fio fino)" in legenda
    assert "faixa de baixo" not in legenda
    assert consultar("SELECT resultado FROM registro_processos WHERE processo = ?",
                     "edição do vídeo: exemplo da capa") == ("mandado",)
    # Com a capa do vídeo aberto (P129), ela vai como 3ª foto.
    monkeypatch.setattr(sv.edicao_video, "exemplo_capa", lambda: (
        "Copo Térmico", "", {"capa": b"capa", "grade": b"grade", "video": b"video", "chamada": "Gelado"}))
    msg = MsgComMidia(Msg, sv.BOTAO_EXEMPLO_DA_CAPA)
    rodar(sv.exemplo_capa_handler(msg, est))
    tipo, caminhos, legenda = msg.midias[-1]
    assert [os.path.basename(c) for c in caminhos] == ["capa.png", "grade.png", "video.png"]
    assert "3ª foto: o que aparece com o vídeo aberto" in legenda
    # Com o começo do vídeo (P175 1), ele vai depois das fotos, com a passagem de uma capa para a outra.
    monkeypatch.setattr(sv.edicao_video, "exemplo_capa", lambda: (
        "Copo Térmico", "", {"capa": b"capa", "grade": b"grade", "video": b"video", "abertura": b"mp4",
                             "chamada": "Gelado"}))
    msg = MsgComMidia(Msg, sv.BOTAO_EXEMPLO_DA_CAPA)
    rodar(sv.exemplo_capa_handler(msg, est))
    assert [m[0] for m in msg.midias] == ["album", "video"]
    tipo, caminho, legenda = msg.midias[-1]
    assert os.path.basename(caminho) == "abertura.mp4" and legenda == sv.LEGENDA_DA_ABERTURA
    assert "em 0,3 s, ela se desfaz na capa do vídeo aberto" in legenda
    # Sem o exemplo, o motivo.
    monkeypatch.setattr(sv.edicao_video, "exemplo_capa", lambda: (
        None, "a IA não escreveu a vantagem do produto deste vídeo", None))
    msg = MsgComMidia(Msg, sv.BOTAO_EXEMPLO_DA_CAPA)
    rodar(sv.exemplo_capa_handler(msg, est))
    assert "não saiu: a IA não escreveu a vantagem do produto deste vídeo" in msg.saidas[-1] and not msg.midias



def test_exemplo_da_edicao_nao_tira_o_rafael_do_passo_em_que_ele_entrou(bm, Msg, Est, monkeypatch):
    # Pergunta do Rafael (16/11): pedir um exemplo e tocar em outro botão no meio não suspende nada, e o exemplo
    # chega quando fica pronto. Ao terminar, a conversa só volta ao menu do robô se ele continua no mesmo passo:
    # o passo em que ele entrou enquanto o exemplo era montado (aqui, a porta do pareamento) continua esperando.
    sv = _painel(bm)
    outro_passo = sv.ShopeeVideoFluxo.aguardando_porta
    capa = ("Copo Térmico", "", {"capa": b"capa", "grade": b"grade", "chamada": "Gelado por 12 horas"})
    sem_exemplo = (None, "a IA não escreveu a vantagem do produto deste vídeo", None)
    for nome, handler, botao, resultado in (
            ("exemplo_capa", sv.exemplo_capa_handler, sv.BOTAO_EXEMPLO_DA_CAPA, capa),
            ("exemplo_editor_2", sv.exemplo_editor_2_handler, "Editor 2 com Legendas ✨", sem_exemplo)):
        for foi_a_outro_passo in (True, False):
            est = Est(estado=sv.ShopeeVideoFluxo.menu_robo)

            def montar(*_args, est=est, foi=foi_a_outro_passo, resultado=resultado):
                if foi:
                    est.estado = outro_passo
                return resultado
            monkeypatch.setattr(sv.edicao_video, nome, montar)
            msg = MsgComMidia(Msg, botao)
            rodar(handler(msg, est))
            assert msg.midias if resultado[0] else "não saiu" in msg.saidas[-1]
            esperado = outro_passo if foi_a_outro_passo else sv.ShopeeVideoFluxo.menu_robo
            assert rodar(est.get_state()) == esperado.state, (nome, foi_a_outro_passo)

def test_produtos_a_mais_ligam_e_desligam_pelo_painel(bm, Msg, Est):
    # Escolha do Rafael (29/10, P73): os produtos a mais ficam ligados para a medição de 7 dias;
    # a punição de produto os para sozinha, e eles voltam pelo painel.
    sv, est = _painel(bm), Est()
    assert sv.BOTAO_PRODUTOS_A_MAIS in _textos(sv.teclado_robo(sv.ler_config()))
    assert sv.BOTAO_PRODUTOS_A_MAIS in sv.robo.CAMINHO_DOS_PRODUTOS_A_MAIS
    assert sv.PROCESSO_DOS_ESPACOS == sv.robo.PROCESSO_DOS_ESPACOS
    assert "Produtos a mais: ✅ <b>ligados</b>" in sv.texto_robo(sv.ler_config())
    msg = Msg(sv.BOTAO_PRODUTOS_A_MAIS)
    rodar(sv.produtos_a_mais_handler(msg, est))
    assert "Pontos de penalidade" in msg.saidas[-1] and "Produto Irrelevante" in msg.saidas[-1]
    assert "O que cada botão faz" in msg.saidas[-1]
    assert _textos(sv.teclado_produtos_a_mais(sv.ler_config())) == ["Desligar Produtos a Mais ⏸️", "Voltar ao Robô 🔙"]
    rodar(sv.ligar_produtos_a_mais_handler(Msg("Desligar Produtos a Mais ⏸️"), est))
    assert sv.robo.ler_config()["robo_produtos_a_mais"] is False
    assert "Produtos a mais: ⏸️ <b>desligados</b>" in sv.texto_robo(sv.ler_config())
    # Parados pela punição: a tela diz por quê, e o Ligar tira o motivo.
    sv.alterar_config(robo_produtos_a_mais_parados="punição de Produto Irrelevante (30/10/2026 10:00:00)")
    assert "parados sozinhos: punição de Produto Irrelevante" in sv.texto_produtos_a_mais(sv.ler_config())
    rodar(sv.ligar_produtos_a_mais_handler(Msg("Ligar Produtos a Mais ✅"), est))
    config = sv.robo.ler_config()
    assert config["robo_produtos_a_mais"] is True and not config.get("robo_produtos_a_mais_parados")
    assert not config.get("robo_produtos_a_mais_parados_em")
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE processo = ?", sv.robo.PROCESSO_DOS_ESPACOS) == (2,)


def test_produtos_a_mais_ligados_dizem_que_os_pontos_seguram_so_o_produto_do_video(bm):
    # Escolhas do Rafael (03/11, P145; 05/11, P153 3): ligados, com 4 pontos ou mais só vai o
    # produto do vídeo, e eles voltam sozinhos quando os pontos baixam ou zeram; o painel diz isso.
    from datetime import datetime
    sv = _painel(bm)
    agora = datetime(2026, 11, 5, 15, 0, tzinfo=sv.robo.fuso_horario)
    sv.robo.gravar_estado(saude_pontos=8, saude_lida_em="2026-11-05 10:00:00")
    rotulo = sv.rotulo_produtos_a_mais(sv.ler_config(), agora)
    assert "ligados" in rotulo and "<b>8</b> pontos" in rotulo and "só vai o produto do vídeo" in rotulo
    assert "zerarem em <b>01/01</b>" in rotulo
    sv.robo.gravar_estado(saude_pontos=3)
    assert sv.rotulo_produtos_a_mais(sv.ler_config(), agora) == "✅ <b>ligados</b> (até 6 por vídeo)"


def _rascunho(sv, titulo="Vestido Infantil 👗 #vestido", criado="2026-10-22 10:00:00"):
    robo = sv.robo
    ident = robo.criar("video:%s" % titulo, None)
    os.makedirs(robo.PASTA_RASCUNHOS, exist_ok=True)
    arquivo, print_tela = (os.path.join(robo.PASTA_RASCUNHOS, f"{ident}.{ext}") for ext in ("mp4", "png"))
    for caminho in (arquivo, print_tela):
        with open(caminho, "wb") as f:
            f.write(b"x")
    robo.atualizar(ident, estado="rascunho", criado_em=criado, titulo=titulo, link="https://s.shopee.com.br/x",
                   produtos=["Vestido Infantil"], comentario="Amei!", arquivo=arquivo, print=print_tela)
    return ident


def test_rascunho_com_produtos_a_mais_chega_com_o_album_das_capas(bm, Msg, Est):
    # Escolha do Rafael (29/10, P75): a tela final mostra só os 2 primeiros produtos; o álbum
    # das fotos de capa de todos, na ordem do post, vem entre o print e o texto do rascunho.
    sv, est = _painel(bm), Est()
    ident = _rascunho(sv)
    capas = []
    for n in (1, 2, 3):
        caminho = os.path.join(sv.robo.PASTA_RASCUNHOS, f"{ident}_capa_{n}.jpg")
        with open(caminho, "wb") as f:
            f.write(b"\xff\xd8\xff")
        capas.append(caminho)
    sv.robo.atualizar(ident, capas=capas + [os.path.join(sv.robo.PASTA_RASCUNHOS, "sumiu.jpg")])
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert [m[0] for m in msg.midias] == ["video", "foto", "album"]
    assert msg.midias[2][1] == capas and "as fotos de capa dos 3 produtos, na ordem do post" in msg.midias[2][2]
    # Com um produto só, o print já mostra tudo: sem álbum.
    sv.robo.atualizar(ident, capas=capas[:1])
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert [m[0] for m in msg.midias] == ["video", "foto"]


def test_rascunho_mostra_a_parte_os_anuncios_que_a_ia_recusou(bm, Msg, Est):
    # Pedido do Rafael (01/11, provisório): para ele conferir se a IA está acertando nos produtos a
    # mais, o rascunho mostra também, num álbum à parte, a foto de capa de cada anúncio que ela
    # recusou, mesmo sem nenhum aprovado. Nenhum vai no post.
    sv, est = _painel(bm), Est()
    ident = _rascunho(sv)
    recusadas = []
    for n in (1, 2, 3):
        caminho = os.path.join(sv.robo.PASTA_RASCUNHOS, f"{ident}_recusado_{n}.jpg")
        with open(caminho, "wb") as f:
            f.write(b"\xff\xd8\xff")
        recusadas.append(caminho)
    sv.robo.atualizar(ident, recusadas=recusadas + [os.path.join(sv.robo.PASTA_RASCUNHOS, "sumiu.jpg")])
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert [m[0] for m in msg.midias] == ["video", "foto", "album"]
    assert msg.midias[2][1] == recusadas and "recusados pela IA" in msg.midias[2][2]
    assert "Nenhum vai no post" in msg.midias[2][2]
    # Um só: vai como foto (o álbum do Telegram pede pelo menos 2).
    sv.robo.atualizar(ident, recusadas=recusadas[:1])
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert [m[0] for m in msg.midias] == ["video", "foto", "foto"] and "recusado pela IA" in msg.midias[2][2]
    # Sem recusados, nada a mais.
    sv.robo.atualizar(ident, recusadas=[])
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert [m[0] for m in msg.midias] == ["video", "foto"]


def test_album_e_texto_do_rascunho_marcam_os_produtos_com_outra_foto_de_capa(bm, Msg, Est):
    # Escolha do Rafael (30/10, P102): basta ser o mesmo produto; a foto de capa pode ser outra, e
    # o álbum e o texto do rascunho dizem quais produtos têm outra foto que a do anúncio do post.
    sv, est = _painel(bm), Est()
    ident = _rascunho(sv)
    capas = []
    for n in (1, 2, 3):
        caminho = os.path.join(sv.robo.PASTA_RASCUNHOS, f"{ident}_capa_{n}.jpg")
        with open(caminho, "wb") as f:
            f.write(b"\xff\xd8\xff")
        capas.append(caminho)
    sv.robo.atualizar(ident, capas=capas, produtos=["Cubo A", "Cubo B", "Cubo C"], outras_capas=[2, 3],
                      mais_produtos=[{"nome": "Cubo B", "link": "https://s.shopee.com.br/b", "endereco": ""},
                                     {"nome": "Cubo C", "link": "https://s.shopee.com.br/c", "endereco": ""}])
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    legenda = msg.midias[2][2]
    assert "Confira que são o mesmo item e o mesmo modelo." in legenda and "a mesma foto" not in legenda
    assert "⚠️ Com outra foto de capa que a do anúncio do post: o 2º e o 3º." in legenda
    texto = msg.saidas[-1]
    assert "• Cubo A\n🔗 https://s.shopee.com.br/x" in texto
    assert "• Cubo B ⚠️ outra foto de capa\n🔗 https://s.shopee.com.br/b" in texto
    assert "• Cubo C ⚠️ outra foto de capa\n🔗 https://s.shopee.com.br/c" in texto
    # Todas com a mesma foto: nada marcado.
    sv.robo.atualizar(ident, outras_capas=[])
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert "outra foto" not in msg.midias[2][2] and "outra foto" not in msg.saidas[-1]
    # O mesmo modelo em outra cor (pedido do Rafael de 02/11) vem marcado no álbum e no texto: a
    # foto dele vai na miniatura que troca.
    sv.robo.atualizar(ident, outra_cor=[3])
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert "🎨 O mesmo modelo em outra cor (a foto vai na miniatura que troca): o 3º." in msg.midias[2][2]
    assert "• Cubo C 🎨 outra cor (a foto vai na miniatura)\n🔗 https://s.shopee.com.br/c" in msg.saidas[-1]
    assert "• Cubo B\n🔗" in msg.saidas[-1]


def test_rascunhos_um_por_um_com_video_print_titulo_e_link(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    primeiro = _rascunho(sv, "Primeiro título #a")
    segundo = _rascunho(sv, "Segundo título #b", "2026-10-22 11:00:00")
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert [m[0] for m in msg.midias] == ["video", "foto"]
    texto = msg.saidas[-1]
    assert "Rascunho 1 de 2" in texto and "Primeiro título #a" in texto and "https://s.shopee.com.br/x" in texto
    assert "Vestido Infantil" in texto
    msg = MsgComMidia(Msg, "Aprovar Rascunho ✅")
    rodar(sv.aprovar_handler(msg, est))
    assert sv.robo.pegar(primeiro)["estado"] == "aprovado" and sv.robo.pegar(primeiro)["postar_em"]
    assert "Aprovado" in msg.saidas[0] and "Segundo título #b" in msg.saidas[-1]
    msg = MsgComMidia(Msg, "Recusar Rascunho ❌")
    rodar(sv.pedir_recusa(msg, est))
    assert sv.robo.pegar(segundo)["estado"] == "rascunho"                    # pede confirmação antes
    msg = MsgComMidia(Msg, "Confirmar Recusa ✅")
    rodar(sv.salvar_recusa(msg, est))
    assert sv.robo.pegar(segundo)["estado"] == "recusado"
    # Pedido do Rafael (24/10): no fim, só a frase, sem o texto do painel inteiro. O rascunho é de outro dia: não
    # ganha outro no lugar (P235 1).
    assert msg.saidas[-2:] == ["❌ Recusado. O robô apaga o rascunho do celular na próxima rodada.\n\n🔁 Ele foi "
                               "feito em outro dia: só o rascunho feito hoje ganha outro no lugar.",
                               "📝 Nenhum rascunho esperando a sua aprovação."]
    assert not any("Quem posta agora" in s for s in msg.saidas)


def test_recusar_o_rascunho_de_hoje_diz_quando_vem_o_outro_no_lugar(bm, Msg, Est, relogio):
    # Escolha do Rafael (16/11, P235 1): o rascunho de hoje recusado ganha outro no lugar ainda hoje, no maior
    # vão livre do Horário do Robô; o número do dia continua o do plano, com o horário a mais à parte.
    relogio("15:00")
    sv, est = _painel(bm), Est()
    robo = sv.robo
    robo.db.salvar_config(robo.CHAVE_CONFIG, {**robo.PADRAO, "robo_inicio": 8, "robo_fim": 22,
                                              "robo_limite_min": 2, "robo_limite_max": 2})
    hoje = robo.agora_br().strftime("%Y-%m-%d")
    robo.db.salvar_config(robo.CHAVE_DIA, {"data": hoje, "horarios": ["09:00", "14:30"], "feitos": 2})
    ident = _rascunho(sv, criado=f"{hoje} 14:40:00")
    rodar(sv.rascunhos_handler(MsgComMidia(Msg, "Rascunhos do Robô 📝"), est))
    rodar(sv.pedir_recusa(MsgComMidia(Msg, "Recusar Rascunho ❌"), est))
    msg = MsgComMidia(Msg, "Confirmar Recusa ✅")
    rodar(sv.salvar_recusa(msg, est))
    assert robo.pegar(ident)["estado"] == "recusado"
    # Das 15:30 (meia hora depois de agora) às 22:00, o maior vão: no meio dele.
    assert ("🔁 No lugar dele, o robô faz outro rascunho hoje, com outro vídeo, a partir das <b>18:44</b>."
            in msg.saidas[-2])
    config = sv.ler_config()
    assert sv.rascunhos_hoje(config) == 2
    assert ("Rascunhos por dia: <b>2 (fixo)</b> (hoje: <b>2</b> + <b>1</b> no lugar de recusado(s))"
            in sv.texto_robo(config))
    assert "O recusado que foi feito hoje ganha outro no lugar ainda hoje" in sv.COMO_FUNCIONA


def test_aprovar_o_ultimo_mostra_so_as_duas_frases(bm, Msg, Est):
    # Pedido do Rafael (24/10): depois de aprovar, só o "Aprovado" e o "Nenhum rascunho",
    # com o teclado do painel, sem o texto do painel inteiro.
    sv, est = _painel(bm), Est()
    _rascunho(sv, "Único título #a")
    rodar(sv.rascunhos_handler(MsgComMidia(Msg, "Rascunhos do Robô 📝"), est))
    msg = MsgComMidia(Msg, "Aprovar Rascunho ✅")
    rodar(sv.aprovar_handler(msg, est))
    assert len(msg.saidas) == 2 and msg.saidas[0].startswith("✅ Aprovado.")
    assert msg.saidas[1] == "📝 Nenhum rascunho esperando a sua aprovação."
    assert est.estado == sv.ShopeeVideoFluxo.menu


def _botoes(teclado):
    return [botao.text for linha in teclado.keyboard for botao in linha] if teclado else []


def test_anterior_e_proximo_so_quando_ha_e_nenhum_com_um_rascunho_so(bm, Msg, Est):
    # Pedido do Rafael (30/10, print): com 1 rascunho só, o Próximo Rascunho voltava ao mesmo, num
    # laço. O Próximo só aparece quando há um depois, o Rascunho Anterior quando há um antes, e com
    # um rascunho só, nenhum dos dois.
    sv, est = _painel(bm), Est()
    _rascunho(sv, "Primeiro #a")
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert _botoes(msg.teclados[-1]) == [sv.BOTAO_APROVAR, sv.BOTAO_RECUSAR, sv.BOTAO_VOLTAR]
    # O Próximo de um teclado antigo só avisa: o mesmo rascunho não volta.
    msg = MsgComMidia(Msg, "Próximo Rascunho ⏭️")
    rodar(sv.proximo_handler(msg, est))
    assert msg.midias == [] and msg.saidas == ["📝 Este é o último rascunho: não há próximo."]
    _rascunho(sv, "Segundo #b", "2026-10-22 11:00:00")
    _rascunho(sv, "Terceiro #c", "2026-10-22 12:00:00")
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert "Primeiro #a" in msg.saidas[-1] and _botoes(msg.teclados[-1])[2:4] == [sv.BOTAO_PROXIMO, sv.BOTAO_VOLTAR]
    msg = MsgComMidia(Msg, "Próximo Rascunho ⏭️")
    rodar(sv.proximo_handler(msg, est))
    assert "Segundo #b" in msg.saidas[-1] and _botoes(msg.teclados[-1])[2:4] == [sv.BOTAO_ANTERIOR, sv.BOTAO_PROXIMO]
    msg = MsgComMidia(Msg, "Próximo Rascunho ⏭️")
    rodar(sv.proximo_handler(msg, est))
    assert "Terceiro #c" in msg.saidas[-1] and _botoes(msg.teclados[-1])[2:4] == [sv.BOTAO_ANTERIOR, sv.BOTAO_VOLTAR]
    msg = MsgComMidia(Msg, "Rascunho Anterior ⏮️")
    rodar(sv.anterior_handler(msg, est))
    assert "Segundo #b" in msg.saidas[-1]
    msg = MsgComMidia(Msg, "Rascunho Anterior ⏮️")
    rodar(sv.anterior_handler(msg, est))
    assert "Primeiro #a" in msg.saidas[-1] and sv.BOTAO_ANTERIOR not in _botoes(msg.teclados[-1])
    msg = MsgComMidia(Msg, "Rascunho Anterior ⏮️")
    rodar(sv.anterior_handler(msg, est))
    assert msg.midias == [] and msg.saidas == ["📝 Este é o primeiro rascunho: não há anterior."]


def test_aprovados_ficam_num_botao_proprio_com_o_postar_agora(bm, Msg, Est, monkeypatch):
    # Escolha do Rafael (03/11, P138, print das 23:45 de 02/11): o post do aprovado que deu problema
    # sai na hora pelo Postar Agora 🚀. Vídeo dele de 07/11 (00:59): os aprovados ficam num botão
    # separado dos que esperam a aprovação, para não confundir.
    sv, est = _painel(bm), Est()
    rodadas = []

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "robo_ocupado", lambda: False)
    esperando = _rascunho(sv, "Esperando #a")
    aprovado = _rascunho(sv, "Aprovado #b", "2026-10-22 09:00:00")
    sv.robo.atualizar(aprovado, estado="aprovado", postar_em="2026-10-22 23:13:00")
    # Rascunhos do Robô 📝: só o que espera a aprovação, sem navegar para os aprovados.
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert "Esperando #a" in msg.saidas[-1] and "Rascunho 1 de 1" in msg.saidas[-1]
    assert _botoes(msg.teclados[-1]) == [sv.BOTAO_APROVAR, sv.BOTAO_RECUSAR, sv.BOTAO_VOLTAR]
    assert [r["id"] for r in sv.rascunhos_da_tela()] == [esperando]
    # Aprovados para Postar ⏳: o aprovado, com a hora prevista e o Postar Agora no lugar de aprovar e recusar.
    msg = MsgComMidia(Msg, sv.BOTAO_APROVADOS)
    rodar(sv.aprovados_handler(msg, est))
    texto = msg.saidas[-1]
    assert "Aprovado #b" in texto and "Aprovado 1 de 1" in texto and "✅ <b>Aprovado</b>: vai ao ar por volta de" in texto
    assert sv.BOTAO_APROVAR not in texto and sv.BOTAO_POSTAR_AGORA in texto
    assert _botoes(msg.teclados[-1]) == [sv.BOTAO_POSTAR_AGORA, sv.BOTAO_VOLTAR]
    assert [(m[0], m[2]) for m in msg.midias] == [("video", "🎬 Aprovado 1: o vídeo."),
                                                 ("foto", "📱 Aprovado 1: a tela final no celular, como vai ao ar.")]
    # O toque posta aquele rascunho na hora.
    msg = MsgComMidia(Msg, sv.BOTAO_POSTAR_AGORA)
    rodar(sv.postar_agora_handler(msg, est))
    rodar(asyncio.sleep(0))
    assert rodadas == [("--postar", str(aprovado))] and "Postando agora" in msg.saidas[-1]
    # Com o robô no celular, não manda outra rodada.
    monkeypatch.setattr(sv, "robo_ocupado", lambda: True)
    msg = MsgComMidia(Msg, sv.BOTAO_POSTAR_AGORA)
    rodar(sv.postar_agora_handler(msg, Est(dados={"rascunho_id": aprovado, "lista": sv.LISTA_DOS_APROVADOS})))
    assert len(rodadas) == 1 and "no meio de uma rodada" in msg.saidas[-1]
    # O que já foi ao ar (ou voltou a esperar a aprovação) não é postado pelo botão.
    monkeypatch.setattr(sv, "robo_ocupado", lambda: False)
    sv.robo.atualizar(aprovado, estado="postado")
    msg = MsgComMidia(Msg, sv.BOTAO_POSTAR_AGORA)
    rodar(sv.postar_agora_handler(msg, Est(dados={"rascunho_id": aprovado, "lista": sv.LISTA_DOS_APROVADOS})))
    assert len(rodadas) == 1 and "não está mais esperando a hora de ir ao ar" in msg.saidas[0]
    assert msg.saidas[-1] == "⏳ Nenhum aprovado esperando a hora de ir ao ar."
    assert esperando in [r["id"] for r in sv.rascunhos_da_tela()]


def test_postar_agora_tira_o_video_da_lista_ate_ir_ao_ar(bm, Msg, Est, monkeypatch):
    # Vídeo do Rafael de 07/11 (00:59): depois do Postar Agora 🚀, o mesmo vídeo aparecia de novo
    # nos rascunhos, e ele quase tocou de novo. Enquanto o robô posta, o vídeo sai de Aprovados para
    # Postar ⏳ e o 2º toque não pede outra rodada; o que não sai volta para a lista.
    sv, est = _painel(bm), Est()
    rodadas, solta = [], asyncio.Event()

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)
        await solta.wait()

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "robo_ocupado", lambda: False)
    primeiro = _rascunho(sv, "Primeiro aprovado #a")
    segundo = _rascunho(sv, "Segundo aprovado #b")
    sv.robo.atualizar(primeiro, estado="aprovado", postar_em="2026-10-22 23:13:00")
    sv.robo.atualizar(segundo, estado="aprovado", postar_em="2026-10-22 23:50:00")

    async def cenario():
        msg = MsgComMidia(Msg, sv.BOTAO_APROVADOS)
        await sv.aprovados_handler(msg, est)
        assert "Primeiro aprovado #a" in msg.saidas[-1] and "Aprovado 1 de 2" in msg.saidas[-1]
        msg = MsgComMidia(Msg, sv.BOTAO_POSTAR_AGORA)
        await sv.postar_agora_handler(msg, est)
        await asyncio.sleep(0)
        assert rodadas == [("--postar", str(primeiro))]
        assert sv.robo.postando_agora(sv.robo.pegar(primeiro))
        # Ao abrir a lista de novo, o que está sendo postado não aparece.
        msg = MsgComMidia(Msg, sv.BOTAO_APROVADOS)
        await sv.aprovados_handler(msg, est)
        assert "Segundo aprovado #b" in msg.saidas[-1] and "Aprovado 1 de 1" in msg.saidas[-1]
        assert "Primeiro aprovado #a" not in msg.saidas[-1]
        assert "postando agora" in sv.robo.texto_da_fila()
        # O 2º toque no mesmo vídeo (um teclado antigo) não pede outra rodada.
        msg = MsgComMidia(Msg, sv.BOTAO_POSTAR_AGORA)
        await sv.postar_agora_handler(msg, Est(dados={"rascunho_id": primeiro, "lista": sv.LISTA_DOS_APROVADOS}))
        assert len(rodadas) == 1 and "já está sendo postado agora" in msg.saidas[-1]
        # A rodada acaba sem o post: o vídeo volta, aprovado.
        solta.set()
        for _ in range(5):
            await asyncio.sleep(0)
        assert not sv.robo.pegar(primeiro)["postar_agora_em"]
        assert [r["id"] for r in sv.rascunhos_da_tela(sv.LISTA_DOS_APROVADOS)] == [primeiro, segundo]

    rodar(cenario())
    # A marca de uma rodada que morreu não esconde o vídeo para sempre.
    velho = sv.robo._momento(sv.robo.agora_br() - sv.robo.ESPERA_DO_POSTAR_AGORA - timedelta(minutes=1))
    sv.robo.atualizar(primeiro, postar_agora_em=velho)
    assert not sv.robo.postando_agora(sv.robo.pegar(primeiro))
    assert primeiro in [r["id"] for r in sv.rascunhos_da_tela(sv.LISTA_DOS_APROVADOS)]


def test_rascunhos_sem_nenhum_esperando_diz_onde_estao_os_aprovados(bm, Msg, Est):
    # Vídeo do Rafael de 07/11 (00:59): "cliquei em rascunho, é como não tinha rascunho, mas tinha
    # vídeo na fila". Sem rascunho esperando a aprovação, a tela diz quantos aprovados esperam e onde.
    sv, est = _painel(bm), Est()
    aprovado = _rascunho(sv, "Aprovado #b")
    sv.robo.atualizar(aprovado, estado="aprovado", postar_em="2026-10-22 23:13:00")
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert msg.saidas[-1] == ("📝 Nenhum rascunho esperando a sua aprovação.\n⏳ 1 aprovado(s) esperando a hora de "
                              "ir ao ar: toque em Aprovados para Postar ⏳.")
    assert msg.midias == [] and est.estado == sv.ShopeeVideoFluxo.menu
    # A Fila de Rascunhos diz onde postar já um aprovado (o nome do botão é o mesmo).
    assert f"Para postar já um aprovado: {sv.BOTAO_APROVADOS}." in sv.robo.texto_da_fila()
    assert sv.BOTAO_APROVADOS in sv.texto_painel(sv.ler_config()) and sv.BOTAO_APROVADOS in sv.COMO_FUNCIONA


def test_aprovar_rascunho_ja_resolvido_mostra_o_proximo(bm, Msg, Est):
    sv = _painel(bm)
    ident = _rascunho(sv)
    sv.robo.recusar(ident)
    msg = MsgComMidia(Msg, "Aprovar Rascunho ✅")
    rodar(sv.aprovar_handler(msg, Est(dados={"rascunho_id": ident})))
    assert sv.robo.pegar(ident)["estado"] == "recusado" and "já foi resolvido" in msg.saidas[0]


def _rascunho_com_tres(sv):
    ident = _rascunho(sv)
    sv.robo.atualizar(ident, produtos=["Cubo A", "Cubo B", "Cubo C"],
                      mais_produtos=[{"nome": "Cubo B", "link": "https://s.shopee.com.br/b", "endereco": ""},
                                     {"nome": "Cubo C", "link": "https://s.shopee.com.br/c", "endereco": ""}])
    return ident


def test_tirar_produto_marca_os_que_saem_do_post_e_pelo_menos_1_fica(bm, Msg, Est):
    # Escolha do Rafael (02/11, P123): em vez de recusar o rascunho inteiro por um produto, ele
    # marca os que saem do post e aprova; o robô os tira no celular na hora de postar. Sempre fica
    # pelo menos 1, e as marcas só são guardadas no Pronto.
    sv, est = _painel(bm), Est()
    ident = _rascunho_com_tres(sv)
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert _botoes(msg.teclados[-1]) == [sv.BOTAO_APROVAR, sv.BOTAO_RECUSAR, sv.BOTAO_TIRAR, sv.BOTAO_VOLTAR]
    assert "<b>Tirar Produto ➖</b>: marque os produtos que saem do post" in msg.saidas[-1]
    msg = MsgComMidia(Msg, sv.BOTAO_TIRAR)
    rodar(sv.pedir_produtos_a_tirar(msg, est))
    assert est.estado == sv.ShopeeVideoFluxo.aguardando_produtos_a_tirar
    assert "1. Cubo A\n2. Cubo B\n3. Cubo C\n" in msg.saidas[-1]
    assert _botoes(msg.teclados[-1]) == ["Produto 1", "Produto 2", "Produto 3", "Pronto ✅", "Cancelar ❌"]
    for texto in ("Produto 2", "Produto 1"):
        msg = MsgComMidia(Msg, texto)
        rodar(sv.marcar_produto_a_tirar(msg, est))
    assert "1. Cubo A ➖ sai do post\n2. Cubo B ➖ sai do post\n3. Cubo C\n" in msg.saidas[-1]
    assert _botoes(msg.teclados[-1])[:3] == ["Produto 1 ➖", "Produto 2 ➖", "Produto 3"]
    # O último que fica não sai; tocando de novo num marcado, ele volta.
    msg = MsgComMidia(Msg, "Produto 3")
    rodar(sv.marcar_produto_a_tirar(msg, est))
    assert "Pelo menos 1 produto fica no post" in msg.saidas[-1]
    msg = MsgComMidia(Msg, "Produto 1 ➖")
    rodar(sv.marcar_produto_a_tirar(msg, est))
    assert _botoes(msg.teclados[-1])[:3] == ["Produto 1", "Produto 2 ➖", "Produto 3"]
    msg = MsgComMidia(Msg, "Produto 9")
    rodar(sv.marcar_produto_a_tirar(msg, est))
    assert msg.saidas[-1].startswith("Toque no número de um produto")
    assert sv.robo.pegar(ident)["tirar"] == []
    msg = MsgComMidia(Msg, "Pronto ✅")
    rodar(sv.salvar_produtos_a_tirar(msg, est))
    assert sv.robo.pegar(ident)["tirar"] == [2]
    assert msg.saidas[0] == "➖ Guardado: o 2º sai do post na hora de postar."
    # Volta ao rascunho só com o texto (sem mandar o vídeo de novo), com a marca.
    assert "• Cubo B ➖ sai do post\n🔗 https://s.shopee.com.br/b" in msg.saidas[-1] and msg.midias == []
    assert est.estado == sv.ShopeeVideoFluxo.rascunho
    msg = MsgComMidia(Msg, "Aprovar Rascunho ✅")
    rodar(sv.aprovar_handler(msg, est))
    assert "Na hora de postar, ele tira o 2º produto, como você marcou." in msg.saidas[0]
    assert sv.robo.pegar(ident)["estado"] == "aprovado" and sv.robo.pegar(ident)["tirar"] == [2]


def test_tirar_produto_so_com_dois_produtos_ou_mais(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    _rascunho(sv)
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert sv.BOTAO_TIRAR not in _botoes(msg.teclados[-1]) and "Tirar Produto" not in msg.saidas[-1]
    msg = MsgComMidia(Msg, sv.BOTAO_TIRAR)
    rodar(sv.pedir_produtos_a_tirar(msg, est))
    assert msg.saidas == ["🛍️ Este rascunho tem um produto só, e ele fica no post."]
    assert est.estado == sv.ShopeeVideoFluxo.rascunho


def test_cancelar_o_tirar_produto_volta_ao_rascunho_sem_mudar_nada(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    ident = _rascunho_com_tres(sv)
    sv.robo.atualizar(ident, tirar=[3])
    rodar(sv.rascunhos_handler(MsgComMidia(Msg, "Rascunhos do Robô 📝"), est))
    rodar(sv.pedir_produtos_a_tirar(MsgComMidia(Msg, sv.BOTAO_TIRAR), est))
    rodar(sv.marcar_produto_a_tirar(MsgComMidia(Msg, "Produto 1"), est))
    msg = MsgComMidia(Msg, "Cancelar ❌")
    rodar(bm.cancelar_fluxo_global(msg, est))
    assert sv.robo.pegar(ident)["tirar"] == [3]
    assert "cancelada" in msg.saidas[0] and "• Cubo C ➖ sai do post" in msg.saidas[-1]
    assert "• Cubo A\n" in msg.saidas[-1] and msg.midias == []
    assert est.estado == sv.ShopeeVideoFluxo.rascunho and sv.BOTAO_TIRAR in _botoes(msg.teclados[-1])


def test_robo_roda_a_cada_15_min_so_ativo_e_no_horario(bm, monkeypatch):
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    sv = _painel(bm)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", False)  # o Dia Todo de depois do curso (P296 1)
    agendador = AsyncIOScheduler(timezone=bm.FUSO_STR)
    sv.configurar_dependencias(sv.bot_instance, agendador, sv.ADMIN_ID)
    from datetime import datetime
    from fuso import fuso_horario
    job = agendador.get_job("shopee_video_robo")
    assert job.trigger.interval.total_seconds() == 900
    # Depois de um reinício, a primeira volta sai em 2 min, não em 15 (23/10: os deploys
    # seguidos atrasaram o post aprovado).
    falta = (job.next_run_time - datetime.now(fuso_horario)).total_seconds()
    assert 60 < falta <= 120
    rodadas = []

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    rodar(sv.verificar_robo())
    assert rodadas == []                                                     # começa pausado
    sv.alterar_config(robo_pausado=False, robo_inicio=0, robo_fim=24)
    rodar(sv.verificar_robo())
    assert rodadas == [("--rodada",)]


def test_testar_caminho_roda_o_treino_na_hora(bm, Msg, Est, monkeypatch):
    sv = _painel(bm)
    rodadas = []

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)

    async def tocar():
        msg = Msg("Testar Caminho 🧭")
        await sv.treino_handler(msg, Est())
        await __import__("asyncio").sleep(0)
        return msg

    msg = rodar(tocar())
    assert rodadas == [("--treino",)] and "Treino começando" in msg.saidas[0]


def test_cancelar_volta_ao_painel_sem_mudar_nada(bm, Msg, Est):
    sv = _painel(bm)
    est = Est(estado=sv.ShopeeVideoFluxo.aguardando_faixa)
    msg = Msg("Cancelar ❌")
    rodar(bm.cancelar_fluxo_global(msg, est))
    # Volta à tela de onde o ajuste saiu: o Modo Assistente.
    assert "cancelada" in msg.saidas[0] and "Modo Assistente" in msg.saidas[-1]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.menu_assistente.state
    assert sv.ler_config()["limite_min"] == 5


def test_ajuste_grava_sem_apagar_o_que_o_motor_guardou(bm):
    sv = _painel(bm)
    bm.db.salvar_config("shopee_video", {"ultimo_post": "2026-10-04 13:10"})
    sv.alterar_config(pausado=False)
    assert bm.db.ler_config("shopee_video")["ultimo_post"] == "2026-10-04 13:10"


def test_botoes_vem_antes_das_respostas_de_texto(bm):
    # No aiogram ganha o primeiro handler que casar: um botão tocado no meio de um ajuste
    # tem de abrir o botão, e não ser lido como resposta.
    sv = _painel(bm)
    ordem = [h.callback.__name__ for h in sv.router.message.handlers]
    botoes = ("painel_handler", "menu_robo_handler", "menu_assistente_handler", "como_funciona_handler",
              "voltar_ao_robo", "pedir_faixa", "pedir_janela", "pedir_pausa", "enviar_agora_handler",
              "pedir_fonte", "pedir_pausa_robo", "pedir_faixa_robo", "escolher_tipo_faixa", "pedir_janela_robo",
              "botao_antigo_das_interacoes", "treino_handler", "preparar_handler", "fazer_agora_handler",
              "rascunhos_handler", "aprovar_handler", "pedir_recusa", "proximo_handler")
    respostas = ("confirmar_faixa", "confirmar_janela", "salvar_fonte", "confirmar_com_os_botoes",
                 "confirmar_faixa_robo", "confirmar_janela_robo", "pedir_atividade_agora", "salvar_recusa",
                 "preparar_de_onde_handler")
    assert max(ordem.index(b) for b in botoes) < min(ordem.index(r) for r in respostas)


def test_so_o_admin_usa_o_painel(bm, Msg, Est):
    sv = _painel(bm)
    for handler, texto in ((sv.painel_handler, "Shopee Vídeo 🎬"), (sv.pedir_faixa, "Vídeos por Dia 📦"),
                           (sv.pedir_pausa, "Retomar Robô ▶️"), (sv.enviar_agora_handler, "Enviar 1 Agora 📤"),
                           (sv.pedir_pausa_robo, "Retomar Postagem ▶️"), (sv.rascunhos_handler, "Rascunhos do Robô 📝"),
                           (sv.treino_handler, "Testar Caminho 🧭"), (sv.preparar_handler, "Preparar 1 Agora ⚡"), (sv.aprovar_handler, "Aprovar Rascunho ✅")):
        msg = Msg(texto, user_id=123)
        rodar(handler(msg, Est()))
        assert msg.saidas == [], texto


def test_enviar_agora_manda_mesmo_pausado(bm, Msg, Est, monkeypatch):
    sv = _painel(bm)
    pedidos = []

    async def preparar(bot, admin_id, agora=None, fonte=None, cobrindo=False, na_hora=False, horario=None):
        pedidos.append((admin_id, fonte, na_hora))
        return "postagem mandada no seu privado"

    monkeypatch.setattr(sv.assistente, "preparar_e_enviar", preparar)
    msg = Msg("Enviar 1 Agora 📤")
    rodar(sv.enviar_agora_handler(msg, Est()))
    # Na hora, com a edição do servidor, sem esperar a do Claude (P447 1).
    assert pedidos == [(sv.ADMIN_ID, "autorais", True)] and sv.ler_config()["pausado"] is True
    assert "Preparando o vídeo na hora" in msg.saidas[0] and len(msg.saidas) == 1


def test_enviar_agora_diz_por_que_nao_mandou(bm, Msg, Est, monkeypatch):
    sv = _painel(bm)

    async def sem_video(bot, admin_id, agora=None, fonte=None, cobrindo=False, na_hora=False, horario=None):
        return "não há vídeo em Autorais 🎥 para mandar (a fila está vazia ou sem arquivos)"

    async def quebra(bot, admin_id, agora=None, fonte=None, cobrindo=False, na_hora=False, horario=None):
        raise RuntimeError("segredo")

    monkeypatch.setattr(sv.assistente, "preparar_e_enviar", sem_video)
    msg = Msg("Enviar 1 Agora 📤")
    rodar(sv.enviar_agora_handler(msg, Est()))
    assert "Não mandei: não há vídeo em Autorais 🎥" in msg.saidas[-1]
    monkeypatch.setattr(sv.assistente, "preparar_e_enviar", quebra)
    msg = Msg("Enviar 1 Agora 📤")
    rodar(sv.enviar_agora_handler(msg, Est()))
    assert "deu erro ao preparar (RuntimeError)" in msg.saidas[-1] and "segredo" not in msg.saidas[-1]


def test_agendador_so_manda_quando_chega_a_hora_e_nao_pausado(bm, monkeypatch):
    sv = _painel(bm)
    pedidos = []

    async def preparar(bot, admin_id, agora=None, fonte=None, cobrindo=False, na_hora=False, horario=None):
        pedidos.append((fonte, na_hora))
        return "postagem mandada no seu privado"

    monkeypatch.setattr(sv.assistente, "preparar_e_enviar", preparar)
    monkeypatch.setattr(sv.assistente, "decidir_envio", lambda config, adianto: not config["pausado"])
    rodar(sv.verificar_envio())
    assert pedidos == []                                                   # começa pausado
    sv.alterar_config(pausado=False, fonte="viral")
    rodar(sv.verificar_envio())
    # O envio do horário espera a edição do Claude (P445 1), preparado antes da hora marcada.
    assert pedidos == [("viral", False)]


def test_envio_fica_no_agendador_a_cada_5_min(bm):
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    sv = _painel(bm)
    agendador = AsyncIOScheduler(timezone=bm.FUSO_STR)
    sv.configurar_dependencias(sv.bot_instance, agendador, sv.ADMIN_ID)
    job = agendador.get_job("shopee_video_assistente")
    assert job is not None and job.trigger.interval.total_seconds() == 300


def test_fonte_dos_videos_muda_pelos_botoes(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    msg = Msg("Fonte dos Vídeos 🎞️")
    rodar(sv.pedir_fonte(msg, est))
    assert "Hoje: <b>Autorais 🎥</b>" in msg.saidas[0] and "7.2.1" in msg.saidas[0]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.aguardando_fonte.state
    msg = Msg("Canal Afiliados 📺")
    rodar(sv.salvar_fonte(msg, est))
    assert sv.ler_config()["fonte"] == "principal" and "Canal Afiliados 📺" in msg.saidas[0]
    assert "Fonte dos vídeos: <b>Canal Afiliados 📺</b>" in msg.saidas[-1]


def test_fonte_cancelada_nao_muda_nada(bm, Msg, Est):
    sv = _painel(bm)
    est = Est(estado=sv.ShopeeVideoFluxo.aguardando_fonte)
    rodar(bm.cancelar_fluxo_global(Msg("Cancelar ❌"), est))
    assert sv.ler_config()["fonte"] == "autorais"


def test_rascunho_mostra_a_origem_e_o_que_a_ia_conferiu(bm):
    # Escolha do Rafael (23/10): validar cada rascunho também pela origem do vídeo (com o
    # alerta de vídeo copiado) e pelo que a IA viu nas duas conferências.
    sv = _painel(bm)
    rascunho = {"criado_em": "2026-10-23 10:00:00", "titulo": "Lustre", "produtos": ["Lustre Escandinavo"],
                "link": "https://s.shopee.com.br/x", "motivo": "", "fonte": "viral",
                "conferencia": '["o vídeo mostra um lustre de 3 cores", "lustre igual ao do link"]'}
    texto = sv.texto_rascunho(rascunho, 1, 1)
    assert "Origem do vídeo:</b> Viral (Espião)" in texto and "propriedade intelectual" in texto
    assert "(2 vezes)" in texto and "1ª: o vídeo mostra um lustre de 3 cores" in texto and "2ª: lustre igual" in texto
    texto = sv.texto_rascunho(dict(rascunho, fonte="autorais"), 1, 1)
    assert "Autorais" in texto and "propriedade intelectual" not in texto
    # Rascunho de antes desta mudança: sem origem nem conferência, o texto continua certo.
    texto = sv.texto_rascunho(dict(rascunho, fonte=None, conferencia=None), 1, 1)
    assert "Origem" not in texto and "A IA conferiu" not in texto and "Lustre Escandinavo" in texto


def test_rascunho_mostra_o_link_de_cada_produto_a_mais(bm):
    # Os espaços livres (P59): o mesmo item de outras lojas, com o link de cada um, na ordem do post.
    sv = _painel(bm)
    rascunho = {"criado_em": "2026-10-29 10:00:00", "titulo": "Garrafa", "produtos": ["Garrafa A", "Garrafa B"],
                "link": "https://s.shopee.com.br/a", "motivo": "", "fonte": "viral", "conferencia": None,
                "mais_produtos": [{"nome": "Garrafa B", "link": "https://s.shopee.com.br/b", "endereco": ""}]}
    texto = sv.texto_rascunho(rascunho, 1, 1)
    # Cada produto com o link dele logo embaixo, para o Rafael conferir um a um (P83).
    assert ("Produtos anexados:</b>\n• Garrafa A\n🔗 https://s.shopee.com.br/a\n• Garrafa B\n"
            "🔗 https://s.shopee.com.br/b\n") in texto
    # O rascunho de antes, sem os produtos a mais, continua com o link dele.
    assert "🔗 https://s.shopee.com.br/a" in sv.texto_rascunho(dict(rascunho, mais_produtos=None), 1, 1)


def test_rascunho_mostra_o_nome_do_anuncio_embaixo_do_nome_da_ia(bm):
    # P265 1: o produto com o nome da IA no cartão do vídeo mostra também o nome do anúncio, para o Rafael comparar
    # antes de aprovar; o que ficou com o nome do anúncio não repete a linha.
    sv = _painel(bm)
    rascunho = {"criado_em": "2026-11-21 18:00:00", "titulo": "Garrafa", "link": "https://s.shopee.com.br/a",
                "produtos": ["Garrafa Térmica que Mantém Gelado 🧊", "Garrafa B"], "motivo": "", "fonte": "viral",
                "anuncios": ["Garrafa Térmica Marca X 1L Inox Original", "Garrafa B"], "conferencia": None,
                "mais_produtos": [{"nome": "Garrafa B", "link": "https://s.shopee.com.br/b", "endereco": ""}]}
    texto = sv.texto_rascunho(rascunho, 1, 1)
    assert ("• Garrafa Térmica que Mantém Gelado 🧊\n" + sv.NOME_DO_ANUNCIO_NO_TEXTO
            + "Garrafa Térmica Marca X 1L Inox Original\n🔗 https://s.shopee.com.br/a\n• Garrafa B\n"
            "🔗 https://s.shopee.com.br/b\n") in texto
    # O rascunho de antes, sem os anúncios, fica como era.
    antes = sv.texto_rascunho(dict(rascunho, anuncios=[]), 1, 1)
    assert sv.NOME_DO_ANUNCIO_NO_TEXTO not in antes


def test_rascunho_de_ver_produtos_mostra_o_link_de_cada_produto(bm):
    # Pedido do Rafael (29/10, P83): no rascunho de Ver Produtos ele via os nomes e só o link do
    # vídeo original, e não dava para validar cada produto. Agora cada um vem com o link dele (o
    # que a API não achou diz isso), e o link do vídeo original fica no fim.
    sv = _painel(bm)
    rascunho = {"criado_em": "2026-10-29 15:15:00", "titulo": "Cortina", "produtos": ["Cortina A", "Cortina B"],
                "link": "https://s.shopee.com.br/video", "motivo": "", "fonte": "viral", "conferencia": None,
                "links_dos_produtos": ["https://s.shopee.com.br/a", ""]}
    texto = sv.texto_rascunho(rascunho, 1, 1)
    assert ("• Cortina A\n🔗 https://s.shopee.com.br/a\n• Cortina B\n" + sv.SEM_O_LINK_DO_PRODUTO + "\n") in texto
    assert "🎬 Vídeo original, com o Ver Produtos do criador:\n🔗 https://s.shopee.com.br/video" in texto
    # O rascunho de antes, sem o link de cada produto, mostra os nomes e o link do vídeo.
    antigo = sv.texto_rascunho(dict(rascunho, links_dos_produtos=[]), 1, 1)
    assert "• Cortina A\n• Cortina B\n🔗 https://s.shopee.com.br/video" in antigo and "🎬" not in antigo


def _tocar_a_origem(sv, msg, est):
    async def tocar():
        await sv.preparar_de_onde_handler(msg, est)
        for _ in range(10):
            await sv.asyncio.sleep(0)

    rodar(tocar())


def test_preparar_1_agora_pergunta_de_onde_vem_o_video_e_roda_o_robo_com_ela(bm, Msg, Est, monkeypatch):
    # Pedido do Rafael (16/11; P243): o Preparar 1 Agora ⚡ pergunta de onde vem o vídeo, nesta ordem: o sorteio, o
    # próximo vídeo do grupo (como sempre foi) e o vídeo de IA.
    sv = _painel(bm)
    chamadas = []

    async def rodar_robo(*argumentos):
        chamadas.append(argumentos)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "robo_ocupado", lambda: False)
    msg, est = Msg("Preparar 1 Agora ⚡"), Est()
    rodar(sv.preparar_handler(msg, est))
    assert chamadas == [] and est.estado == sv.ShopeeVideoFluxo.preparar_de_onde
    assert _textos(sv.teclado_preparar()) == ["Aleatório 🎲", "Do Grupo 📥", "De IA ✨", "Voltar ao Robô 🔙"]
    tela = msg.saidas[0]
    assert tela.index("Aleatório 🎲") < tela.index("Do Grupo 📥") < tela.index("De IA ✨")
    # Escolha do Rafael (P243, "até 5 por dia"): 5 contando o do robô. Com os 48 créditos do vídeo de 16 s (P247 1),
    # só o 1º do dia cabe nos grátis.
    assert "Vídeos de IA hoje: <b>0</b> de 5" in tela
    # Desde a P269 3, cada vídeo de IA é a propaganda de TV de 8 s (24 créditos): os 2 primeiros cabem nos grátis.
    assert "Os 2 primeiros do dia cabem nos 50 créditos grátis; os outros gastam 24 créditos do plano cada." in tela
    for botao, de, texto in (("Aleatório 🎲", "aleatorio", "o robô sorteia entre um vídeo do grupo e um de IA"),
                             ("Do Grupo 📥", "fonte", "Preparando 1 rascunho agora no Motorola, com o próximo vídeo "
                                                     "do grupo"),
                             ("De IA ✨", "ia", "faz o vídeo no Google Flow")):
        chamadas.clear()
        msg, est = Msg(botao), Est(estado=sv.ShopeeVideoFluxo.preparar_de_onde)
        _tocar_a_origem(sv, msg, est)
        assert chamadas == [("--preparar", "--de", de)] and texto in msg.saidas[0], botao
        assert est.estado == sv.ShopeeVideoFluxo.menu_robo


def test_de_ia_no_limite_do_dia_nao_roda_o_robo_e_o_aleatorio_avisa(bm, Msg, Est, monkeypatch):
    # O limite de vídeos de IA do dia (P243): o De IA só explica; o Aleatório roda e vai com um vídeo do grupo.
    sv = _painel(bm)
    chamadas = []

    async def rodar_robo(*argumentos):
        chamadas.append(argumentos)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "robo_ocupado", lambda: False)
    monkeypatch.setattr(sv.robo, "o_de_ia_pode",
                        lambda agora=None: (False, "hoje já saíram 2 vídeos de IA, o limite do dia"))
    msg, est = Msg("De IA ✨"), Est(estado=sv.ShopeeVideoFluxo.preparar_de_onde)
    _tocar_a_origem(sv, msg, est)
    assert chamadas == [] and est.estado == sv.ShopeeVideoFluxo.preparar_de_onde
    assert msg.saidas == ["✨ Hoje já saíram 2 vídeos de IA, o limite do dia. Toque em Do Grupo 📥 para um vídeo do "
                          "grupo."]
    msg = Msg("Aleatório 🎲")
    _tocar_a_origem(sv, msg, Est(estado=sv.ShopeeVideoFluxo.preparar_de_onde))
    assert chamadas == [("--preparar", "--de", "aleatorio")]
    assert "Hoje o De IA já chegou ao limite: vai um vídeo do grupo." in msg.saidas[0]


def test_video_de_ia_que_nao_acaba_numa_rodada_segue_na_seguinte(bm, Msg, Est, monkeypatch):
    # O vídeo de IA gerado e por baixar, ou pronto sem tempo para o rascunho, segue em rodadas chamadas na hora
    # (rascunho_de_ia_pedido), até RODADAS_SEGUIDAS_DO_DE_IA; o pedido de um toque antigo não vale para o novo.
    sv = _painel(bm)
    chamadas, pedidos = [], [True, False]

    async def rodar_robo(*argumentos):
        chamadas.append(argumentos)
        sv.robo.gravar_estado(rascunho_de_ia_pedido=pedidos.pop(0) if pedidos else True)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    sv.robo.gravar_estado(rascunho_de_ia_pedido=True)
    rodar(sv.preparar_agora("fonte"))
    assert chamadas == [("--preparar", "--de", "fonte"), ("--preparar", "--de", "ia")]
    chamadas.clear()
    rodar(sv.preparar_agora("ia"))
    assert chamadas == [("--preparar", "--de", "ia")] * (1 + sv.RODADAS_SEGUIDAS_DO_DE_IA)


def test_treino_sem_resultado_depois_de_meia_hora_diz_que_nao_terminou(bm):
    # Painel do Rafael (23/10, 04:53): "Treino: ⚠️ rodando em 23/10 às 00:00", parado assim
    # desde a meia-noite, porque o treino não terminou e nada gravou o resultado.
    from datetime import datetime
    sv = _painel(bm)
    sv.robo.gravar_estado(treino_em="2026-10-23 00:00:00", treino_resultado="")
    assert sv._linha_treino(datetime(2026, 10, 23, 0, 10)) == "⏳ rodando desde 23/10 às 00:00"
    linha = sv._linha_treino(datetime(2026, 10, 23, 4, 53))
    assert linha.startswith("⚠️ o treino de 23/10 às 00:00 não terminou") and sv.BOTAO_TREINO in linha
    sv.robo.gravar_estado(treino_resultado="ok")
    assert sv._linha_treino(datetime(2026, 10, 23, 4, 53)) == "✅ caminho OK em 23/10 às 00:00"



def test_treino_adiado_pela_suspensao_aparece_no_painel(bm):
    # Escolha do Rafael (P41): o treino da segunda que caiu na suspensão roda logo depois dela.
    from datetime import datetime
    sv = _painel(bm)
    sv.robo.gravar_estado(treino_em="2026-10-19 10:00:00", treino_resultado="ok", treino_depois_da_suspensao=True)
    # Na volta do curso, sem suspensão nenhuma, ele é a próxima coisa do robô.
    assert sv._linha_treino() == "⏳ é a próxima coisa que o robô faz"
    sv.alterar_config(robo_suspenso_ate="2026-10-28 14:41:00")
    segunda = datetime(2026, 10, 26, 10, 0, tzinfo=sv.fuso_horario)
    assert sv._linha_treino(segunda) == "⏳ o desta semana roda logo que a suspensão acabar"
    sv.alterar_config(robo_suspenso_ate="")
    sv.robo.gravar_estado(treino_depois_da_suspensao=False)
    assert sv._linha_treino().startswith("✅ caminho OK")


def test_historico_do_robo_mostra_as_tentativas_e_o_resumo_das_22h(bm, Msg, Est, monkeypatch):
    # Escolha do Rafael (23/10): ver o que o robô já tentou, o que deu errado e onde parou.
    sv, est = _painel(bm), Est()
    msg = Msg("Histórico do Robô 📋")
    rodar(sv.historico_handler(msg, est))
    assert "Nenhuma tentativa" in msg.saidas[-1]
    sv.robo.registrar_tentativa("rascunho", "pulado", "o nome do produto do vídeo não está na página: nada tocado",
                                "Copo <Térmico>")
    rodar(sv.historico_handler(msg, est))
    texto = msg.saidas[-1]
    assert "⏭️ 1 pulado" in texto and "Copo &lt;Térmico&gt;" in texto and "curtir o produto" in texto
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.menu_robo.state
    enviados = []

    class Bot:
        async def send_message(self, chat, texto, **kwargs):
            enviados.append((chat, texto))

    monkeypatch.setattr(sv, "bot_instance", Bot())
    rodar(sv.mandar_resumo_do_robo())
    assert enviados and "Resumo do Robô" in enviados[0][1] and "curtir o produto: 1×" in enviados[0][1]


def test_o_resumo_das_22h_nao_vai_no_dia_em_que_o_robo_so_leu_a_saude(bm):
    # Pausado pelo curso, o robô só lê a Saúde do Vídeo de manhã: o resumo chegava toda noite sem nada para contar.
    robo = _painel(bm).robo
    assert robo.texto_resumo() is None
    robo.registrar_tentativa("saude", "saúde lida")
    assert robo.texto_resumo() is None
    robo.registrar_tentativa("rascunho", "pulado", "o nome do produto do vídeo não está na página: nada tocado", "Copo")
    assert "1 saúde lida" in robo.texto_resumo() and "1 pulado" in robo.texto_resumo()


def test_o_resumo_das_22h_diz_a_parada_que_ja_deu_certo_depois(bm):
    # 01/01/2027: a Saúde parou às 8h02 e foi lida às 8h47, e o resumo só dizia "1 parou". "Me explique melhor", o Rafael pediu.
    from datetime import datetime
    robo = _painel(bm).robo
    em = lambda hora: datetime.strptime(f"2027-01-01 {hora}", "%Y-%m-%d %H:%M")   # noqa: E731
    sem_os_pontos = robo.MOTIVO_SEM_OS_PONTOS
    robo.registrar_tentativa("saude", "parou", sem_os_pontos, agora=em("08:02"))
    assert "ler os pontos de penalidade: 1×" in robo.texto_resumo(em("22:00"))
    robo.registrar_tentativa("saude", "saúde lida", agora=em("08:47"))
    resumo = robo.texto_resumo(em("22:00"))
    assert "• ler os pontos de penalidade: parou às 08:02, deu certo às 08:47 ✅" in resumo and "1 saúde lida" in resumo
    # No rascunho, só vale o mesmo vídeo: o de outro não resolve a parada deste.
    nada_tocado = "o nome do produto do vídeo não está na página: nada tocado"
    robo.registrar_tentativa("rascunho", "parou", nada_tocado, "Copo", agora=em("09:00"), video="a")
    robo.registrar_tentativa("rascunho", "salvo", "", "Copo", agora=em("09:15"), video="b")
    assert "• curtir o produto: 1×\n" in robo.texto_resumo(em("22:00"))
    robo.registrar_tentativa("rascunho", "parou", nada_tocado, "Boné", agora=em("09:20"), video="c")
    robo.registrar_tentativa("rascunho", "salvo", "", "Copo de outra loja", agora=em("09:30"), video="a")
    assert "• curtir o produto: 2×, 1 deu certo depois ✅" in robo.texto_resumo(em("22:00"))
    robo.registrar_tentativa("rascunho", "salvo", "", "Boné", agora=em("09:45"), video="c")
    assert "• curtir o produto: 2×, 2 deram certo depois ✅" in robo.texto_resumo(em("22:00"))
    # A que deu certo antes da parada não conta.
    robo.registrar_tentativa("saude", "parou", sem_os_pontos, agora=em("21:00"))
    assert "• ler os pontos de penalidade: 2×, 1 deu certo depois ✅" in robo.texto_resumo(em("22:00"))


def test_fila_de_rascunhos_mostra_a_lista_no_menu_do_robo(bm, Msg, Est):
    # Pedido do Rafael (25/10): ver os rascunhos esperando aprovação e os aprovados.
    sv, est = _painel(bm), Est()
    msg = Msg("Fila de Rascunhos 🗂️")
    rodar(sv.fila_handler(msg, est))
    assert "Fila de Rascunhos" in msg.saidas[-1] and msg.saidas[-1].count("nenhum") == 2
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.menu_robo.state


def test_conta_suspensa_deixa_os_dois_em_espera_e_o_fim_avisa_no_privado(bm, monkeypatch):
    # Escolha do Rafael (23/10, P4): com a conta suspensa pela Shopee, o assistente espera e o
    # robô não posta; no fim, os dois voltam sozinhos e o privado recebe o aviso. Pedido de
    # 25/10: na suspensão a rodada do robô segue (ele só não prepara, não posta e não treina).
    from datetime import datetime, timedelta
    from fuso import fuso_horario
    sv = _painel(bm)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", False)  # o Dia Todo de depois do curso (P296 1)
    pedidos, rodadas, enviados = [], [], []

    async def preparar(bot, admin_id, agora=None, fonte=None, cobrindo=False, na_hora=False, horario=None):
        pedidos.append(fonte)
        return "postagem mandada no seu privado"

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)

    class Bot:
        async def send_message(self, chat, texto, **kwargs):
            enviados.append(texto)

    monkeypatch.setattr(sv.assistente, "preparar_e_enviar", preparar)
    monkeypatch.setattr(sv.assistente, "decidir_envio", lambda config, adianto: not config["pausado"])
    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "bot_instance", Bot())
    fim = datetime.now(fuso_horario) + timedelta(days=2)
    sv.alterar_config(pausado=False, robo_pausado=True, robo_inicio=0, robo_fim=24,
                      robo_suspenso_ate=fim.strftime("%Y-%m-%d %H:%M:%S"))
    # O Rafael pausou o robô no meio da suspensão: mesmo assim o assistente espera.
    rodar(sv.verificar_envio())
    assert pedidos == [] and "suspensa pela Shopee" in sv.texto_assistente(sv.ler_config())
    assert "suspendeu a conta" in sv.texto_painel(sv.ler_config())
    assert "Pausado" in sv.texto_robo(sv.ler_config()) and "suspensa" in sv.texto_robo(sv.ler_config())
    rodar(sv.verificar_robo())
    assert rodadas == []                                   # pausado pelo Rafael: nada roda
    sv.alterar_config(robo_pausado=False)
    rodar(sv.verificar_robo())
    assert rodadas == [("--rodada",)] and enviados == [] and "Sem postar" in sv.texto_robo(sv.ler_config())
    # Acabou (com a folga): o aviso chega, e o robô roda na mesma volta.
    sv.alterar_config(robo_suspenso_ate=(datetime.now(fuso_horario) - timedelta(minutes=20)).strftime(
        "%Y-%m-%d %H:%M:%S"))
    rodar(sv.verificar_robo())
    assert len(enviados) == 1 and "acabou" in enviados[0] and rodadas == [("--rodada",), ("--rodada",)]
    assert "robo_suspenso_ate" not in sv.ler_config()


def test_saude_em_relatorio_geral_lembra_as_punicoes_e_os_botoes_param(bm, Msg, Est, monkeypatch):
    # Pedidos do Rafael (23/10): a Saúde em Relatório Geral, o texto do recurso no privado e
    # o lembrete de hora em hora até Já recorri ou Não vou recorrer.
    from types import SimpleNamespace
    sv = _painel(bm)
    assert sv.BOTAO_SAUDE in _textos(bm.teclado_relatorios)
    ident = sv.apelacoes.guardar("Produto Irrelevante", "23/10/2026 19:04:25", "Não Recorrido",
                                 titulo="Botijão Térmico", texto="O vídeo mostra o produto do anúncio.")
    sv.robo.gravar_estado(saude_lida_em="2026-10-24 10:00:00", saude_pontos=6)
    msg = Msg(sv.BOTAO_SAUDE)
    rodar(sv.saude_handler(msg, Est()))
    assert "Pontos de penalidade: <b>6</b>" in msg.saidas[-1] and "Botijão Térmico" in msg.saidas[-1]
    assert sv.BOTAO_GERAR_APELACAO in _textos(sv.teclado_saude())
    rodadas = []

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)
    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    rodar(sv.gerar_apelacao_handler(Msg(sv.BOTAO_GERAR_APELACAO), Est()))
    rodar(__import__("asyncio").sleep(0))
    assert rodadas == [("--saude",)]

    enviados, apagadas, editadas = [], [], []

    class Bot:
        async def send_message(self, chat, texto, **kwargs):
            enviados.append((texto, kwargs.get("reply_markup")))
            return SimpleNamespace(message_id=900 + len(enviados))

        async def delete_message(self, chat, mensagem):
            if mensagem == 901:
                # O primeiro aviso passou das 48 h: o Telegram não deixa apagar.
                raise RuntimeError("message can't be deleted")
            apagadas.append(mensagem)

        async def edit_message_text(self, text, chat_id=None, message_id=None):
            editadas.append((message_id, text))
    monkeypatch.setattr(sv, "bot_instance", Bot())
    rodar(sv.lembrar_apelacoes())
    texto, teclado = enviados[0]
    assert "<code>O vídeo mostra o produto do anúncio.</code>" in texto
    # Mais dois lembretes, de hora em hora; os ids ficam guardados para apagar depois.
    for _ in range(2):
        with sv.db.conexao() as con:
            con.execute("UPDATE shopee_video_punicoes SET ultimo_aviso = '2000-01-01 00:00:00'")
        rodar(sv.lembrar_apelacoes())
    assert sv.apelacoes.mensagens_de(ident) == [901, 902, 903]
    botao_recorri = enviados[-1][1].inline_keyboard[0][0]
    respostas, teclados = [], []
    mensagem = Msg()
    mensagem.message_id = 903

    async def editar(reply_markup=None):
        teclados.append(reply_markup)
    mensagem.edit_reply_markup = editar

    async def responder(texto, **k):
        respostas.append(texto)
    clique = SimpleNamespace(data=botao_recorri.callback_data, from_user=SimpleNamespace(id=bm.ADMIN_ID),
                             message=mensagem, answer=responder)
    rodar(sv.decisao_da_apelacao(clique))
    assert "você recorreu" in respostas[0] and teclados == [None]
    assert sv.apelacoes.pegar(ident)["situacao"] == "recorrida"
    # Escolha do Rafael (24/10, P7): os lembretes de antes saem do privado; fica a tocada.
    assert apagadas == [902] and editadas == [(901, sv.LEMBRETE_RESOLVIDO)]
    assert sv.apelacoes.mensagens_de(ident) == []
    rodar(sv.lembrar_apelacoes())
    assert len(enviados) == 3 and apagadas == [902]


def test_o_recurso_ja_no_app_tira_do_privado_os_avisos_que_pediam_para_recorrer(bm, monkeypatch):
    # 26/12/2026: o robô mandou o recurso sem ver a confirmação, e às 16h18 o Rafael foi lembrado de recorrer com ele já "Em andamento".
    from types import SimpleNamespace
    sv = _painel(bm)
    enviados, apagadas = [], []

    class Bot:
        async def send_message(self, chat, texto, **kwargs):
            enviados.append(texto)
            return SimpleNamespace(message_id=900 + len(enviados))

        async def delete_message(self, chat, mensagem):
            apagadas.append(mensagem)
    monkeypatch.setattr(sv, "bot_instance", Bot())
    punicao = ("Produto Irrelevante", "26/12/2026 13:20:27")
    ident = sv.apelacoes.guardar(*punicao, "Não Recorrido", titulo="Tênis <Casual> ..✨ #tenis", texto="O vídeo mostra o tênis.")
    rodar(sv.lembrar_apelacoes())
    with sv.db.conexao() as con:
        con.execute("UPDATE shopee_video_punicoes SET ultimo_aviso = datetime(ultimo_aviso, '-1 hour')")
    rodar(sv.lembrar_apelacoes())
    assert len(enviados) == 2 and "Lembrete 2" in enviados[1] and not apagadas
    # A leitura seguinte da Saúde acha o recurso no app: os dois avisos saem, e uma linha diz que não falta nada.
    sv.apelacoes.guardar(*punicao, "Em andamento")
    rodar(sv.lembrar_apelacoes())
    assert apagadas == [901, 902] and len(enviados) == 3
    assert "<b>Tênis &lt;Casual&gt; ..✨</b> já está na Shopee (Em andamento)" in enviados[2] and "não precisa fazer nada" in enviados[2]
    assert sv.apelacoes.mensagens_de(ident) == [] and [p["id"] for p in sv.apelacoes.esperando_resultado()] == [ident]
    rodar(sv.lembrar_apelacoes())
    assert len(enviados) == 3 and apagadas == [901, 902]
    # Com o resultado, que já tem o aviso dele, os avisos só saem; e os de mais de 48 h, que o Telegram não deixa apagar, ficam.
    for data, horas in (("25/12/2026 10:00:00", 0), ("20/12/2026 10:00:00", 60)):
        outra = sv.apelacoes.guardar("Contrafeito", data, "Não Recorrido", titulo="Caneca")
        rodar(sv.lembrar_apelacoes())
        sv.apelacoes.guardar("Contrafeito", data, "Bem-sucedido")
        with sv.db.conexao() as con:
            con.execute("UPDATE shopee_video_punicoes SET ultimo_aviso = datetime(ultimo_aviso, ?) WHERE id = ?", (f"-{horas} hour", outra))
        ate_aqui, saem = len(enviados), [] if horas else [900 + len(enviados)]
        rodar(sv.lembrar_apelacoes())
        assert len(enviados) == ate_aqui and apagadas[2:] == ([904] if horas else saem)


def test_nao_vou_recorrer_no_produto_irrelevante_pede_para_apagar(bm, Msg, monkeypatch):
    # P185 1: sem recurso, o vídeo marcado como Produto Irrelevante pode ser apagado já. O robô o apaga sozinho na
    # leitura seguinte da Saúde, conferindo o título: o que ele postou (P183 2) e também o que ele não postou (P351 1,
    # 30/11/2026); sem o título na punição, o Rafael apaga à mão.
    from types import SimpleNamespace
    sv = _painel(bm)

    class Bot:
        async def delete_message(self, chat, mensagem):
            pass
    monkeypatch.setattr(sv, "bot_instance", Bot())

    def tocar(ident):
        avisos, mensagens = [], []
        mensagem = Msg()
        mensagem.message_id = 1

        async def editar(reply_markup=None):
            pass
        mensagem.edit_reply_markup = editar

        async def responder(texto, **k):
            mensagens.append(texto)
        mensagem.answer = responder

        async def avisar(texto, **k):
            avisos.append(texto)
        clique = SimpleNamespace(data=f"{sv.apelacoes.CALLBACK_NAO_VAI}{ident}", message=mensagem, answer=avisar,
                                 from_user=SimpleNamespace(id=bm.ADMIN_ID))
        rodar(sv.decisao_da_apelacao(clique))
        # O aviso do toque cabe nos 200 caracteres do Telegram; o pedido vai só na mensagem.
        assert len(avisos[0]) <= 200 and "não vai recorrer" in mensagens[0]
        return mensagens[0]
    irrelevante = sv.apelacoes.guardar("Produto Irrelevante", "23/10/2026 19:04:25", "Não Recorrido", titulo="Garrafa")
    texto = tocar(irrelevante)
    assert "apaga sozinho" in texto and "pode apagar agora" not in texto
    # O vídeo postado pelo robô também.
    do_robo = sv.apelacoes.guardar("Produto Irrelevante", "24/10/2026 09:00:00", "Não Recorrido", titulo="Vaso",
                                   rascunho=3)
    assert "apaga sozinho" in tocar(do_robo)
    # Sem o título na punição, não há como conferir o vídeo: o Rafael apaga à mão, pelo caminho.
    sem_titulo = sv.apelacoes.guardar("Produto Irrelevante", "25/10/2026 09:00:00", "Não Recorrido")
    texto = tocar(sem_titulo)
    assert "pode apagar agora" in texto and sv.apelacoes.CAMINHO_PARA_APAGAR in texto
    outra = sv.apelacoes.guardar("Contrafeito", "22/10/2026 10:00:00", "Não Recorrido", titulo="Caneca")
    assert "apagar" not in tocar(outra)


def _comandos(sv, monkeypatch, criada=0, voltas_ativa=1):
    """O systemd falso: o systemd-run devolve `criada`; a unidade fica ativa por `voltas_ativa` consultas."""
    pedidos = []

    async def comando(*partes, espera=30):
        pedidos.append(partes)
        if "systemd-run" in partes:
            return criada
        return 0 if sum("is-active" in p for p in pedidos) <= voltas_ativa else 3

    async def sem_espera(segundos):
        pass

    monkeypatch.setattr(sv, "_comando", comando)
    monkeypatch.setattr(sv.asyncio, "sleep", sem_espera)
    return pedidos


def test_rodada_roda_numa_unidade_propria_e_o_reinicio_do_bot_nao_a_mata(bm, monkeypatch):
    from conftest import consultar
    sv = _painel(bm)
    pedidos = _comandos(sv, monkeypatch, voltas_ativa=2)
    monkeypatch.setattr(sv.asyncio, "create_subprocess_exec",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("não devia rodar dentro do bot")))
    rodar(sv.rodar_robo("--rodada"))
    criar = pedidos[0]
    assert criar[:3] == ("sudo", "-n", "systemd-run") and criar[-2:] == (sv.ROBO, "--rodada")
    assert "--property=SyslogIdentifier=robo_shopee_video" in criar and any(p.startswith("--uid=") for p in criar)
    # O bot espera a unidade acabar (uma rodada de cada vez) e anota no registro.
    assert sum("is-active" in p for p in pedidos) == 3 and not sv._rodada.locked()
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = 'rodada fora do bot'") == (
        "unidade própria", 1)


def test_a_aula_do_curso_nao_segura_os_botoes_e_a_rodada_dos_15_min_nao_a_para(bm, monkeypatch):
    # O robô da Shopee Vídeo nunca para por causa do curso (pedido do Rafael, 22/11/2026): com a gravação da
    # madrugada no celular, os botões não dizem que o robô está ocupado. Quem pede o celular à aula é a própria
    # rodada do robô, depois de ver que vai usá-lo: a rodada dos 15 min, fora do Horário do Robô, não a para.
    sv = _painel(bm)
    pedidos = _comandos(sv, monkeypatch, voltas_ativa=0)
    liberados = []
    monkeypatch.setattr(sv.cursos_robo, "liberar_para_o_robo",
                        lambda quem="robô", **_: liberados.append(quem) or True)
    with sv.celular_robo.trava() as livre:
        assert livre and sv.robo_ocupado()
        sv.cursos_robo.anotar_o_sinal()
        assert not sv.robo_ocupado()
        rodar(sv.rodar_robo("--rodada"))
    assert pedidos[0][-1] == "--rodada" and liberados == []


def test_o_painel_mostra_o_horario_do_robo_sem_a_madrugada_do_curso(bm, monkeypatch):
    # P296 1: com o Dia Todo, enquanto o curso não termina, o painel diz que o robô fica das 4h às 24h.
    sv = _painel(bm)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", True)
    assert "das 4h às 24h" in sv.nota_do_curso({"robo_inicio": 0, "robo_fim": 24})
    assert sv.nota_do_curso({"robo_inicio": 8, "robo_fim": 22}) == ""
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", False)
    assert sv.nota_do_curso({"robo_inicio": 0, "robo_fim": 24}) == ""


def test_a_gravacao_do_curso_liga_numa_unidade_propria_so_na_hora_dela(bm, monkeypatch):
    # P289 1: de madrugada, com aula por gravar, o agendador do robô liga a unidade curso-noite, com a prioridade baixa
    # e um nome fixo (nunca duas ao mesmo tempo).
    sv = _painel(bm)
    pedidos = _comandos(sv, monkeypatch, voltas_ativa=0)
    monkeypatch.setattr(sv.cursos_robo, "pode_comecar_a_noite", lambda agora=None: True)
    assert rodar(sv.ligar_a_noite_do_curso())
    criar = next(partes for partes in pedidos if "systemd-run" in partes)
    assert "--unit=curso-noite" in criar and "--property=Nice=10" in criar and criar[-2:] == (sv.CURSOS, "noite")
    # O nome no journal, pelo qual o checkup lê o log de cada vez (checkup.LOGS_POR_NOME).
    assert "--property=SyslogIdentifier=curso_noite" in criar
    # Já rodando, não liga outra; fora da hora dela, nem pergunta ao systemd.
    pedidos.clear()
    _comandos(sv, monkeypatch, voltas_ativa=1)
    assert not rodar(sv.ligar_a_noite_do_curso())
    monkeypatch.setattr(sv.cursos_robo, "pode_comecar_a_noite", lambda agora=None: False)
    pedidos = _comandos(sv, monkeypatch)
    assert not rodar(sv.ligar_a_noite_do_curso()) and pedidos == []


def test_a_vez_do_curso_que_acabou_porque_a_aula_nao_cabia_liga_a_seguinte_no_minuto(bm, monkeypatch):
    # Pedido do Rafael (29/11/2026): o celular ficava até 15 min parado na página do curso entre uma vez e outra. A
    # vez que acabou só porque a aula seguinte não cabia ganha a seguinte no vigia de 1 min; com outro fim, nem tenta.
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    sv = _painel(bm)
    agendador = AsyncIOScheduler(timezone=bm.FUSO_STR)
    sv.configurar_dependencias(sv.bot_instance, agendador, sv.ADMIN_ID)
    assert agendador.get_job("curso_vez_seguinte").trigger.interval.total_seconds() == 60
    ligadas = []

    async def ligar():
        ligadas.append(True)
        return True

    monkeypatch.setattr(sv, "ligar_a_noite_do_curso", ligar)
    monkeypatch.setattr(sv.cursos_robo, "vez_seguinte_logo", lambda agora=None: False)
    assert not rodar(sv.religar_a_vez_do_curso()) and ligadas == []
    monkeypatch.setattr(sv.cursos_robo, "vez_seguinte_logo", lambda agora=None: True)
    assert rodar(sv.religar_a_vez_do_curso()) and ligadas == [True]


def test_a_saude_do_dia_no_curso_espera_o_fim_da_aula_e_a_vez_seguinte_liga_depois(bm, monkeypatch):
    # P348 2 (30/11/2026): pausado pelo curso, o robô lê a Saúde do Vídeo do dia de manhã, entre uma aula e outra. Com
    # a vez gravando, o vigia de 1 min só pede o celular (nenhuma aula é cortada) e nenhuma vez nova começa; com a vez
    # parada, a leitura sai numa rodada própria, e a vez seguinte liga logo depois dela.
    from conftest import consultar
    sv = _painel(bm)
    monkeypatch.setattr(sv, "_saude_no_curso", None)
    monkeypatch.setattr(sv.robo, "saude_no_curso_pendente", lambda config, agora=None: True)
    rodadas, ligadas = [], []

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)
        sv.robo.gravar_estado(saude_lida_em="2026-11-30 08:05:00")

    async def ligar():
        ligadas.append(sv.cursos_robo.pedido_entre_as_aulas())
        return True

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "ligar_a_noite_do_curso", ligar)

    async def vigiar():
        saiu = await sv.saude_do_dia_no_curso()
        if sv._saude_no_curso is not None:
            await sv._saude_no_curso
        return saiu

    def ultimo_registro():
        return consultar("SELECT resultado FROM registro_processos WHERE processo = ? ORDER BY id DESC LIMIT 1",
                         sv.PROCESSO_DA_SAUDE_NO_CURSO)

    _comandos(sv, monkeypatch, voltas_ativa=1)
    assert not rodar(vigiar()) and rodadas == [] and sv.cursos_robo.pedido_entre_as_aulas()
    assert not sv.cursos_robo.pode_comecar_a_noite() and ultimo_registro() == ("pedida entre as aulas",)
    # Parada a vez (a unidade do curso não está mais ativa), a leitura sai; depois dela, o pedido sai e a vez liga.
    assert rodar(vigiar()) and rodadas == [("--saude-no-curso",)]
    assert ligadas == [False] and not sv.cursos_robo.pedido_entre_as_aulas() and ultimo_registro() == ("lida",)
    # Sem a leitura pendente (lida, ou fora da manhã), o pedido que sobrou sai e nada roda.
    monkeypatch.setattr(sv.robo, "saude_no_curso_pendente", lambda config, agora=None: False)
    sv.cursos_robo.pedir_entre_as_aulas()
    assert not rodar(vigiar()) and not sv.cursos_robo.pedido_entre_as_aulas() and len(rodadas) == 1
    # O pedido do explorar do Claude (entre-aulas) fica enquanto ele usa o celular, também com a Saúde pendente, e o que
    # passou do prazo sai (24/12/2026).
    agora = sv.cursos_robo._agora()
    sv.cursos_robo.pedir_entre_as_aulas(agora, quem=sv.cursos_robo.DO_EXPLORAR)
    assert not rodar(sv.saude_do_dia_no_curso(agora)) and sv.cursos_robo.pedido_entre_as_aulas()
    monkeypatch.setattr(sv.robo, "saude_no_curso_pendente", lambda config, agora=None: True)
    assert not rodar(sv.saude_do_dia_no_curso(agora)) and len(rodadas) == 1 and sv.cursos_robo.pedido_do_explorar(agora)
    monkeypatch.setattr(sv.robo, "saude_no_curso_pendente", lambda config, agora=None: False)
    depois = agora + sv.timedelta(seconds=sv.cursos_robo.PEDIDO_DO_EXPLORAR_VALE + 60)
    assert not rodar(sv.saude_do_dia_no_curso(depois)) and not sv.cursos_robo.pedido_entre_as_aulas()


def test_a_saude_do_dia_que_perde_o_celular_para_o_explorar_volta_na_folga_seguinte(bm, monkeypatch):
    # 25/12, 8h47: o explorar do Claude e a leitura da manhã saíram na mesma folga; a leitura ficou sem o celular, contou como falha,
    # só voltaria 1 h depois e ainda tirava o pedido do explorar.
    from conftest import consultar
    sv = _painel(bm)
    monkeypatch.setattr(sv, "_saude_no_curso", None)
    ligadas = []

    async def rodar_robo(*_argumentos):
        sv.cursos_robo.pedir_entre_as_aulas(quem=sv.cursos_robo.DO_EXPLORAR)

    async def ligar():
        ligadas.append(True)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "ligar_a_noite_do_curso", ligar)
    sv.robo.anotar_a_saude_no_curso()
    rodar(sv._ler_a_saude_e_voltar_ao_curso())
    assert sv.cursos_robo.pedido_do_explorar() and not ligadas and not sv.robo.ler_estado()["saude_no_curso_em"]
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = ? ORDER BY id DESC LIMIT 1",
                     sv.PROCESSO_DA_SAUDE_NO_CURSO) == ("o celular com o explorar", None)


def test_a_rodada_dos_15_min_liga_a_gravacao_do_curso(bm, monkeypatch):
    sv = _painel(bm)
    ligadas = []

    def ligar(quem):
        async def ligou():
            ligadas.append(quem)
            return True
        return ligou

    monkeypatch.setattr(sv, "ligar_o_ajudante_do_curso", ligar("ajudante"))
    monkeypatch.setattr(sv, "ligar_a_noite_do_curso", ligar("noite"))
    monkeypatch.setattr(sv.robo, "no_horario", lambda config, agora=None: False)
    rodar(sv.verificar_robo())
    assert ligadas == ["ajudante", "noite"]


def test_as_gravacoes_que_sobraram_ganham_o_ajudante_so_com_a_gravacao_parada(bm, monkeypatch, tmp_path):
    # A vez que grava liga o ajudante a cada aula; o painel liga para as que sobraram de uma vez que acabou antes de
    # o ajudante lê-las. Com a vez gravando, não: a de antes da unidade própria do ajudante ainda lê as dela.
    sv = _painel(bm)
    brutas = tmp_path / "brutas"
    brutas.mkdir()
    monkeypatch.setattr(sv.cursos_robo, "PASTA_DAS_GRAVACOES", str(brutas))
    ligados = []
    monkeypatch.setattr(sv.cursos_robo, "ligar_o_ajudante", lambda rodar=None: ligados.append(True) or True)
    pedidos = _comandos(sv, monkeypatch, voltas_ativa=0)
    # Sem gravação esperando, nem pergunta ao systemd.
    assert not rodar(sv.ligar_o_ajudante_do_curso()) and pedidos == [] and ligados == []
    (brutas / "20261129-134000.mkv").write_bytes(b"aula")
    (brutas / "20261129-134000.mkv.json").write_text('{"posicao": 1, "numero": 8, "fim": "o vídeo parou"}')
    _comandos(sv, monkeypatch, voltas_ativa=1)
    assert not rodar(sv.ligar_o_ajudante_do_curso()) and ligados == []
    pedidos = _comandos(sv, monkeypatch, voltas_ativa=0)
    assert rodar(sv.ligar_o_ajudante_do_curso()) and ligados == [True]
    assert pedidos == [("systemctl", "is-active", "--quiet", "curso-noite")]


def test_sem_o_systemd_run_a_rodada_vai_como_processo_do_bot(bm, monkeypatch):
    from conftest import consultar
    sv = _painel(bm)
    _comandos(sv, monkeypatch, criada=1)
    iniciados = []

    class Processo:
        async def wait(self):
            return 0

    async def iniciar(*partes, **opcoes):
        iniciados.append(partes)
        return Processo()

    monkeypatch.setattr(sv.asyncio, "create_subprocess_exec", iniciar)
    rodar(sv.rodar_robo("--preparar"))
    assert iniciados == [(sv.sys.executable, sv.ROBO, "--preparar")]
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = 'rodada fora do bot'") == (
        "sem systemd-run", 0)


def test_rodada_de_antes_do_reinicio_no_celular_segura_os_botoes_e_o_agendador(bm, Msg, Est, monkeypatch):
    sv = _painel(bm)
    rodadas = []

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv.celular_robo, "ocupado", lambda: True)
    sv.alterar_config(robo_pausado=False, robo_inicio=0, robo_fim=24)
    rodar(sv.verificar_robo())
    for botao, handler in (("Do Grupo 📥", sv.preparar_de_onde_handler), ("Testar Caminho 🧭", sv.treino_handler)):
        msg = Msg(botao)
        rodar(handler(msg, Est()))
        assert "no meio de uma rodada" in msg.saidas[0]
    assert rodadas == []


def test_horario_das_interacoes_saiu_do_painel_e_o_botao_antigo_explica(bm, Msg, Est):
    # Escolha do Rafael (06/11, P161 1): sem hora marcada, o Horário das Interações sai do painel. A
    # tela do robô diz quando saem as respostas e o post antigo, e o botão antigo, que ainda pode
    # estar no teclado dele, explica e volta ao Robô.
    sv, est = _painel(bm), Est()
    sv.alterar_config(robo_inicio=8, robo_fim=22, robo_interacoes_inicio=12, robo_interacoes_fim=15)
    texto = sv.texto_robo(sv.ler_config())
    assert "Horário das interações" not in texto and "Horário das Interações" not in texto
    assert "Respostas aos comentários: <b>3 vezes por dia</b>, das 8h às 22h, com pelo menos 3 h" in texto
    assert "a 1ª coisa do dia (acabada, o resto da hora fica livre" in texto
    msg = Msg("Horário das Interações 💬")
    rodar(sv.botao_antigo_das_interacoes(msg, est))
    assert "saiu do painel" in msg.saidas[0] and "3 vezes por dia, das 8h às 22h" in msg.saidas[0]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.menu_robo.state


def test_exemplo_cortado_por_um_reinicio_e_avisado_ao_ligar(bm, Msg, Est, monkeypatch):
    # 27/10: o Rafael tocou no Editor 2 às 23:05 e o deploy reiniciou o bot às 23:07; o
    # exemplo sumiu sem aviso. Ao ligar, o bot avisa e pede para tocar de novo.
    from datetime import datetime, timedelta
    sv, est = _painel(bm), Est()
    enviados = []

    class Bot:
        async def send_message(self, chat, texto, **kwargs):
            enviados.append((chat, texto))

    monkeypatch.setattr(sv, "bot_instance", Bot())
    agora = datetime.now(sv.fuso_horario)
    sv.db.salvar_config(sv.CHAVE_EXEMPLO_EM_ANDAMENTO, {"editor": 2, "desde": (agora - timedelta(minutes=2)).isoformat()})
    rodar(sv.avisar_exemplo_interrompido())
    assert len(enviados) == 1 and enviados[0][0] == sv.ADMIN_ID
    assert "Editor 2 (com legendas) foi interrompido" in enviados[0][1] and "Editor 2 com Legendas ✨" in enviados[0][1]
    assert not sv.db.ler_config(sv.CHAVE_EXEMPLO_EM_ANDAMENTO, {})
    # Ligar de novo não repete; anotação velha (de horas atrás) não avisa.
    rodar(sv.avisar_exemplo_interrompido())
    sv.db.salvar_config(sv.CHAVE_EXEMPLO_EM_ANDAMENTO, {"editor": 1, "desde": (agora - timedelta(hours=3)).isoformat()})
    rodar(sv.avisar_exemplo_interrompido())
    assert len(enviados) == 1
    # O exemplo que termina (saindo ou não) apaga a anotação.
    monkeypatch.setattr(sv.edicao_video, "exemplo_editor_1", lambda destino: (None, "nenhum vídeo dos Autorais", None))
    rodar(sv.exemplo_editor_1_handler(MsgComMidia(Msg, "Editor 1 sem Legendas 👀"), est))
    assert not sv.db.ler_config(sv.CHAVE_EXEMPLO_EM_ANDAMENTO, {})
    # A anotação de antes da junção dos editores (Editor 3) avisa com o botão do Editor 1.
    sv.db.salvar_config(sv.CHAVE_EXEMPLO_EM_ANDAMENTO, {"editor": 3, "desde": (agora - timedelta(minutes=5)).isoformat()})
    rodar(sv.avisar_exemplo_interrompido())
    assert "Editor 1 (sem legendas) foi interrompido" in enviados[-1][1] and "Editor 1 sem Legendas 👀" in enviados[-1][1]


def _exemplo_com_versoes(sv, destino, versoes):
    """Grava os arquivos do exemplo e devolve a lista de resumo["versoes"] com eles."""
    lista = []
    for numero, versao in enumerate(versoes, 1):
        arquivo = sv.edicao_video.arquivo_da_versao(destino, numero)
        with open(arquivo, "wb") as saida:
            saida.write(b"editado")
        lista.append(dict(versao, arquivo=arquivo))
    return lista


def test_exemplo_do_editor_1_manda_o_completo_e_as_versoes_sem_legendas(bm, Msg, Est, monkeypatch):
    # Pedidos do Rafael (27/10): o Editor 1 sem legendas manda o vídeo completo, como ele entrega,
    # e as versões, sem textos; nada fica no servidor.
    sv, est = _painel(bm), Est()

    def exemplo_editor_1(destino):
        versoes = _exemplo_com_versoes(sv, destino, [
            {"remontado": 12.0, "curta": False, "textos": [], "gancho": None, "vantagem": ""},
            {"remontado": 9.0, "curta": True, "textos": [], "gancho": (4.0, 6.0), "vantagem": "Fechamento com zíper",
             "musica": "calma"}])
        return "Bolsa", "", {"original": 12.0, "inteiro": 12.0, "com_fala": 0, "versoes_da_ia": 1, "lugar_da_ia": False,
                             "remontagem": {"cortado": 2.0, "acelerados": 1, "camera_lenta": 1, "com_fala": 0},
                             "versoes": versoes}

    monkeypatch.setattr(sv.edicao_video, "exemplo_editor_1", exemplo_editor_1)
    msg = MsgComMidia(Msg, "Editor 1 sem Legendas 👀")
    rodar(sv.exemplo_editor_1_handler(msg, est))
    assert any("Montando o exemplo do Editor 1 (sem legendas)" in t for t in msg.saidas)
    completo, versao = msg.midias[0][2], msg.midias[1][2]
    assert "Exemplo do Editor 1 (sem legendas), vídeo 1 de 2 (não foi postado): Bolsa." in completo
    # Pedidos do Rafael (vídeos de 28/10): fica claro qual é o original e qual é versão
    # modificada, com o título no alto da legenda e uma linha em branco antes do resto.
    assert completo.startswith("🎬 <b>VÍDEO ORIGINAL</b>\n\n👀 Exemplo do Editor 1")
    assert ("\nInteiro, na ordem e na velocidade dele, sem cortes; só com as edições que você "
            "pediu (a foto no começo, a miniatura e a seta).") in completo
    assert "vai ao ar" not in completo and "(mais os 1,5 s da foto): o vídeo inteiro" in completo
    assert versao.startswith("✂️ <b>VERSÃO MODIFICADA 1 de 1</b>\n\n👀 Exemplo do Editor 1 (sem legendas), vídeo 2 de 2")
    assert "\nSó no exemplo, não vai ao ar: abre com o trecho de 4,0 s a 6,0 s" in versao
    assert "do vídeo original (o que ele mostra: “Fechamento com zíper”) e segue dali; o que vinha antes vai para o fim" in versao
    assert "(mais os 1,5 s da foto): 75% do vídeo completo, a mais curta" in versao
    assert not any("Textos na tela" in legenda or "Lugar do texto" in legenda for legenda in (completo, versao))
    # Pedido do Rafael (vídeo de 28/10, 00:12): as versões do Editor 1 seguem o padrão do Editor 2
    # (remontadas), só sem legendas; a legenda diz o que cada uma mudou.
    assert "Partes paradas tiradas: 2 s" in versao and "Trechos acelerados: 1 | 🐢 Em câmera lenta: 1" in versao
    assert "Partes paradas" not in completo
    # Escolha do Rafael (P55): o vídeo sem som leva uma música de fundo, e a legenda diz qual.
    assert "🎵 Música de fundo: calma (o vídeo original não tem som)" in versao and "Música" not in completo
    assert "rendeu o vídeo original e mais 1 versão modificada, diferentes de verdade" in versao
    assert "compare com o Editor 2 com Legendas ✨" in versao
    assert not any(os.path.exists(m[1]) for m in msg.midias)
    assert consultar("SELECT processo, resultado FROM registro_processos ORDER BY rowid DESC") == (
        "edição do vídeo: exemplo do editor 1", "mandado")
    so_completo = {"inteiro": 12.0, "versoes_da_ia": 0,
                   "versoes": [{"remontado": 12.0, "curta": False, "gancho": None, "textos": []}]}
    assert "rendeu só o vídeo original, sem versões modificadas (a IA não sugeriu momentos diferentes)" in sv.legenda_das_versoes(
        "Bolsa", so_completo, 0, 1)
    # Os botões de antes, que ainda podem estar no teclado, valem como o Editor 1.
    monkeypatch.setattr(sv.edicao_video, "exemplo_editor_1", lambda destino: (None, "nenhum vídeo dos Autorais", None))
    for antigo in ("Ver Exemplo Editor 1 👀", "Ver Exemplo da Edição 👀", "Ver Exemplo Editor 3 🔀"):
        assert antigo in sv.BOTOES_ANTIGOS_EDITOR_1
        msg = MsgComMidia(Msg, antigo)
        rodar(sv.exemplo_editor_1_handler(msg, est))
        assert not msg.midias and any("O exemplo do Editor 1 (sem legendas) não saiu: nenhum vídeo dos Autorais" in t
                                      for t in msg.saidas)


def test_exemplo_do_editor_2_manda_o_completo_com_o_que_mudou_e_as_versoes(bm, Msg, Est, monkeypatch):
    # Pedidos do Rafael (27/10): o Editor 2 com legendas manda o vídeo completo e as versões; (vídeo
    # de 28/10) o 1º é o vídeo original, sem cortes, com as legendas, como vai ao ar, e as versões
    # modificadas dizem o que a remontagem mudou.
    sv, est = _painel(bm), Est()
    remontagem = {"cortado": 6.4, "acelerados": 3, "camera_lenta": 1, "com_fala": 0}
    resumo = {"original": 24.0, "inteiro": 24.0, "lugar": "alto", "lugar_da_ia": True, "com_fala": 0,
              "textos_da_ia": True, "versoes_da_ia": 3, "remontagem": remontagem}

    def exemplo_editor_2(destino):
        resumo["versoes"] = _exemplo_com_versoes(sv, destino, [
            {"remontado": 24.0, "curta": False, "gancho": None, "vantagem": "Mantém gelado",
             "textos": ["Copo Térmico", "Mantém gelado", "Garanta o seu aqui embaixo"]},
            {"remontado": 18.0, "curta": True, "gancho": (9.0, 10.5), "vantagem": "Tampa firme",
             "textos": ["Tampa firme", "Copo Térmico", "Chamada 2"]}])
        return "Copo Térmico <inox>", "", resumo

    monkeypatch.setattr(sv.edicao_video, "exemplo_editor_2", exemplo_editor_2)
    msg = MsgComMidia(Msg, "Editor 2 com Legendas ✨")
    rodar(sv.exemplo_editor_2_handler(msg, est))
    assert [m[0] for m in msg.midias] == ["video", "video"]
    # Pedido do Rafael (vídeo de 28/10, 00:30): depois dos vídeos, o texto da Edição dos Vídeos
    # não volta (ele escondia os vídeos); o teclado do painel continua embaixo.
    assert not any("O que cada botão faz" in t for t in msg.saidas)
    assert all(len(m[2]) <= 1024 for m in msg.midias)
    primeira, segunda = msg.midias[0][2], msg.midias[1][2]
    assert "Exemplo do Editor 2 (com legendas), vídeo 1 de 2 (não foi postado): Copo Térmico &lt;inox&gt;" in primeira
    assert primeira.startswith("🎬 <b>VÍDEO ORIGINAL</b>\n\n✨ Exemplo do Editor 2")
    assert ("\nInteiro, na ordem e na velocidade dele, sem cortes; só com as edições que você "
            "pediu (a foto no começo, a miniatura e a seta, e as legendas). É assim que ele vai ao ar.") in primeira
    assert "(mais os 1,5 s da foto): o vídeo inteiro" in primeira
    assert "“Mantém gelado”" in primeira and "Com fala" not in primeira and "A IA não escreveu" not in primeira
    # O original não tem partes paradas tiradas: isso é das versões modificadas.
    assert "Lugar do texto" not in primeira and "Partes paradas" not in primeira and "acelerados" not in primeira
    assert "Partes paradas tiradas: 6 s" in segunda and "Trechos acelerados: 3 | 🐢 Em câmera lenta: 1" in segunda
    assert segunda.startswith("✂️ <b>VERSÃO MODIFICADA 1 de 1</b>\n\n✨ Exemplo do Editor 2 (com legendas), vídeo 2 de 2")
    assert "\nSó no exemplo, não vai ao ar: abre" in segunda
    assert "abre com o trecho de 9,0 s a 10,5 s do vídeo original e segue dali" in segunda
    assert "(o que ele mostra" not in segunda and "“Tampa firme”" in segunda
    assert "(mais os 1,5 s da foto): 75% do vídeo completo, a mais curta" in segunda
    assert "rendeu o vídeo original e mais 1 versão modificada, diferentes de verdade" in segunda
    assert "Lugar do texto: no alto, ao lado da miniatura (fixo; a IA conferiu o produto e o rosto)" in segunda
    assert "compare com o Editor 1 sem Legendas 👀" in segunda
    assert not any(os.path.exists(m[1]) for m in msg.midias)
    assert consultar("SELECT processo, resultado FROM registro_processos ORDER BY rowid DESC") == (
        "edição do vídeo: exemplo do editor 2", "mandado")
    # Sem os textos da IA, o original sai sem eles e avisa; na versão, a fala mantida aparece (P45).
    remontagem.update(cortado=0, com_fala=7.5)
    resumo.update(textos_da_ia=False)
    msg = MsgComMidia(Msg, "Ver Exemplo Editor 4 🎬")
    rodar(sv.exemplo_editor_2_handler(msg, est))
    primeira, segunda = msg.midias[0][2], msg.midias[1][2]
    assert "A IA não escreveu o nome, a vantagem e a chamada" in primeira
    assert "Nenhuma parte parada para tirar" in segunda
    assert "Com fala, ficou inteiro e na velocidade normal: 8 s" in segunda
    # Escolha do Rafael (13/11, P220 1): os textos ficam sempre no alto; sem a lista da IA, ela não conferiu, e sem
    # nenhum texto (o alto ocupado na hora de cada um, P47), a legenda diz por quê.
    resumo.update(lugar_da_ia=False)
    assert ("Lugar do texto: no alto, ao lado da miniatura (fixo; a IA não disse onde estão o produto e o rosto)"
            in sv.legenda_das_versoes("Copo", resumo, 1, 2))
    for versao in resumo["versoes"]:
        versao["textos"] = []
    resumo.update(lugar_da_ia=True, nao_entraram={"pelo_criador": 0, "pelo_produto": 3})
    legenda = sv.legenda_das_versoes("Copo", resumo, 1, 2)
    assert ("📍 Sem texto na tela: na hora de cada texto, o lugar fixo dele (no alto, ao lado da miniatura) cobria o "
            "produto, um rosto ou o que o criador pôs por cima.") in legenda and "Textos na tela" not in legenda
    resumo.pop("nao_entraram")
    assert "📍" not in sv.legenda_das_versoes("Copo", resumo, 1, 2)
    # Escolha do Rafael (P52): o vídeo que já tem texto próprio na tela vai sem as nossas legendas.
    resumo.update(texto_no_video=True)
    assert "📍 Sem as nossas legendas: o vídeo já tem texto próprio na tela." in sv.legenda_das_versoes(
        "Copo", resumo, 1, 2)
    # Escolhas do Rafael (29/10, P81 e P97): o original diz quando a miniatura ficou de fora ou menor.
    sempre = sv.edicao_video.LARGURA_DA_MINIATURA
    for miniatura, frase in ((0, "🖼️ Sem a nossa miniatura (neste vídeo e nas versões)"),
                             (sempre * 3 // 4, "🖼️ Miniatura menor (75% do tamanho de sempre, neste vídeo e nas versões)"),
                             (sempre, None), (True, None)):
        resumo.update(miniatura=miniatura)
        legenda = sv.legenda_das_versoes("Copo", resumo, 0, 2)
        assert (frase in legenda) if frase else "🖼️" not in legenda
    # Escolhas do Rafael (13/11, P220 1, e 12/11, P213 1): o exemplo diz quantos textos não entraram por cobrir, na
    # hora deles, o que o criador pôs por cima, o produto ou um rosto, e quando a miniatura foi para o outro canto.
    for versao in resumo["versoes"]:
        versao["textos"] = ["Copo Térmico"]
    resumo.update(lugar="alto", texto_no_video=False, miniatura=sempre,
                  nao_entraram={"pelo_criador": 1, "pelo_produto": 1})
    assert ("Lugar do texto: no alto, ao lado da miniatura (fixo; a IA conferiu o produto e o rosto); não entraram: "
            "1 pelo que o criador pôs por cima, 1 pelo produto ou um rosto") in sv.legenda_das_versoes(
        "Copo", resumo, 1, 2)
    for versao in resumo["versoes"]:
        versao["textos"] = []
    assert ("📍 Sem texto na tela: na hora de cada texto, o lugar fixo dele (no alto, ao lado da miniatura) cobria o "
            "produto, um rosto ou o que o criador pôs por cima.") in sv.legenda_das_versoes("Copo", resumo, 1, 2)
    assert "outro canto" not in sv.legenda_das_versoes("Copo", resumo, 0, 2)
    resumo.update(lado="esquerda", lado_do_painel="direita")
    legenda = sv.legenda_das_versoes("Copo", resumo, 0, 2)
    assert "🖼️ A miniatura foi para o canto de cima à esquerda (neste vídeo e nas versões)" in legenda
    # Os botões de antes do Editor 2 e do 4 valem como o Editor 2.
    assert sv.BOTOES_ANTIGOS_EDITOR_2 == ["Ver Exemplo Editor 2 ✨", "Ver Exemplo Editor 4 🎬"]
    monkeypatch.setattr(sv.edicao_video, "exemplo_editor_2", lambda destino: (None, "o vídeo não abre", None))
    msg = MsgComMidia(Msg, "Ver Exemplo Editor 2 ✨")
    rodar(sv.exemplo_editor_2_handler(msg, est))
    assert not msg.midias and any("O exemplo do Editor 2 (com legendas) não saiu: o vídeo não abre" in t
                                  for t in msg.saidas)


def test_painel_mostra_o_teto_pelos_pontos_e_o_preparar_avisa_acima_dele(bm, Msg, Est, monkeypatch):
    # Escolha do Rafael (03/11, P145): o painel mostra o teto de hoje e o porquê, e o Preparar 1
    # Agora continua valendo acima do teto, com o aviso.
    from datetime import datetime
    from fuso import fuso_horario
    sv = _painel(bm)
    agora = datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")
    assert "Pelos pontos de penalidade" not in sv.texto_robo(sv.ler_config())
    sv.robo.gravar_estado(saude_pontos=7, saude_lida_em=agora)
    texto = sv.texto_robo(sv.ler_config())
    assert "Pelos pontos de penalidade (<b>7</b>): um quarto da sua faixa, até <b>6 por dia</b>" in texto
    assert "(hoje: <b>" in texto
    assert "Pelos pontos de penalidade (<b>7</b>)" in sv.texto_assistente(sv.ler_config())
    rodadas = []

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "robo_ocupado", lambda: False)
    msg = MsgComMidia(Msg, sv.BOTAO_PREPARAR_DO_GRUPO)
    rodar(sv.preparar_de_onde_handler(msg, Est()))
    assert "passa do teto" not in msg.saidas[-1]
    for n in range(sv.rascunhos_hoje(sv.ler_config())):
        _rascunho(sv, f"Hoje #{n}", agora)
    msg = MsgComMidia(Msg, sv.BOTAO_PREPARAR_DO_GRUPO)
    rodar(sv.preparar_de_onde_handler(msg, Est()))
    rodar(asyncio.sleep(0))
    assert rodadas == [("--preparar", "--de", "fonte")] * 2 and "este passa do teto" in msg.saidas[-1]


def test_painel_mostra_o_numero_do_plano_de_hoje_e_que_a_mudanca_vale_amanha(bm):
    # 06/11: o painel mostrava o sorteio com a faixa de agora, e o robô seguia o plano feito à
    # meia-noite com a faixa de antes.
    from datetime import datetime
    from fuso import fuso_horario
    sv = _painel(bm)
    hoje = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    sv.alterar_config(robo_limite_min=8, robo_limite_max=12, limite_min=8, limite_max=12)
    sv.db.salvar_config(sv.robo.CHAVE_DIA, {"data": hoje, "horarios": ["21:03"], "feitos": 0})
    texto = sv.texto_robo(sv.ler_config())
    assert "(hoje: <b>1</b>)" in texto
    assert ("ℹ️ O plano de hoje foi feito antes da última mudança, com <b>1</b> rascunho(s); a mudança vale "
            "a partir de amanhã.") in texto
    # Feito com o que vale agora, nenhuma linha a mais.
    sv.db.salvar_config(sv.robo.CHAVE_DIA, {"data": hoje, "horarios": sv.robo.planejar(sv.ler_config(), hoje),
                                            "feitos": 0})
    assert "antes da última mudança" not in sv.texto_robo(sv.ler_config())
    # O modo assistente também.
    sv.db.salvar_config(sv.assistente.CHAVE_DIA, {"data": hoje, "horarios": ["14:00"], "feitos": 0})
    texto = sv.texto_assistente(sv.ler_config())
    assert "hoje: <b>1</b>" in texto and "com <b>1</b> vídeo(s); a mudança vale a partir de amanhã" in texto


# --- Postei ✅ do modo assistente (P156 1) ---

def test_assistente_sabe_quando_cobre_o_robo_sem_o_celular(bm, monkeypatch):
    # Escolha do Rafael (05/11, P156 1): o vídeo mandado com o robô pausado sozinho, sem o celular,
    # conta no plano do dia dele quando o Rafael marca Postei ✅.
    sv = _painel(bm)
    pedidos = []

    async def preparar(bot, admin_id, agora=None, fonte=None, cobrindo=False, na_hora=False, horario=None):
        pedidos.append(cobrindo)
        return "postagem mandada no seu privado"

    monkeypatch.setattr(sv.assistente, "preparar_e_enviar", preparar)
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="celular desconectado")
    rodar(sv.enviar_um("autorais"))
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="")      # a pausa do Rafael
    rodar(sv.enviar_um("autorais"))
    sv.alterar_config(robo_pausado=False, robo_pausa_motivo="")     # Enviar 1 Agora com o robô no ar
    rodar(sv.enviar_um("autorais"))
    assert pedidos == [True, False, False]


def test_postei_anota_o_video_e_tira_o_botao(bm, Msg, monkeypatch):
    from types import SimpleNamespace
    sv = _painel(bm)
    sv.assistente.registrar("v1", "enviado", "", cobrindo=True)
    botao = sv.assistente.botoes_da_postagem({}, "v1").inline_keyboard[-1][0]
    respostas, teclados = [], []
    mensagem = Msg()

    async def editar(reply_markup=None):
        teclados.append(reply_markup)
    mensagem.edit_reply_markup = editar

    async def responder(texto, **k):
        respostas.append(texto)
    clique = SimpleNamespace(data=botao.callback_data, from_user=SimpleNamespace(id=bm.ADMIN_ID),
                             message=mensagem, answer=responder)
    rodar(sv.postei_no_assistente(clique))
    assert "conta no plano de hoje do robô" in respostas[0] and teclados == [None]
    assert "conta no plano de hoje do robô" in mensagem.saidas[-1]
    assert consultar("SELECT postado_em IS NOT NULL FROM shopee_video_enviados WHERE id_unico = 'v1'") == (1,)
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?",
                     sv.PROCESSO_DO_POSTEI) == ("marcado", "cobrindo o robô sem o celular")
    # Outro toque no mesmo vídeo não anota de novo.
    rodar(sv.postei_no_assistente(clique))
    assert respostas[-1] == "Este vídeo já estava marcado como postado."
    # Só o Rafael marca.
    estranho = SimpleNamespace(data=botao.callback_data, from_user=SimpleNamespace(id=1), message=mensagem,
                               answer=responder)
    rodar(sv.postei_no_assistente(estranho))
    assert len(respostas) == 2


def test_postei_deixa_os_botoes_de_copiar_na_mensagem(bm, Msg):
    # 22/12/2026: o comentário se cola depois de postar. Com o Postei ✅, só ele sai; os de copiar ficam.
    from types import SimpleNamespace
    sv = _painel(bm)
    sv.assistente.registrar("v1", "enviado", "")
    teclado = sv.assistente.botoes_da_postagem({"link": "https://s.shopee.com.br/x", "titulo": "Vaso de flores",
                                                "comentario": "Olha que lindo", "nome": "Vaso"}, "v1")
    teclados, mensagem = [], Msg()
    mensagem.reply_markup = teclado

    async def editar(reply_markup=None):
        teclados.append(reply_markup)
    mensagem.edit_reply_markup = editar

    async def responder(texto, **k):
        pass
    rodar(sv.postei_no_assistente(SimpleNamespace(
        data=teclado.inline_keyboard[-1][0].callback_data, from_user=SimpleNamespace(id=bm.ADMIN_ID), message=mensagem,
        answer=responder)))
    assert [linha[0].text for linha in teclados[0].inline_keyboard] == [
        "❤️ Abrir o produto", "📋 Copiar o título", "🏷️ Copiar o nome do produto", "💬 Copiar o comentário"]


def test_mandar_outro_deixa_o_video_de_lado_e_prepara_outro_na_hora(bm, Msg, monkeypatch):
    # A estratégia do vídeo que o Rafael mandou em 16/12: só vale postar em produto com até 5 Vídeos em Destaque.
    from types import SimpleNamespace
    sv = _painel(bm)
    pedidos, desistidos = [], []

    async def preparar(_bot, _admin, fonte=None, cobrindo=False, na_hora=False, horario=None):
        pedidos.append((fonte, na_hora))
        return sv.assistente.MANDADO_NO_PRIVADO if len(pedidos) == 1 else "nenhum vídeo novo na fonte"
    monkeypatch.setattr(sv.assistente, "preparar_e_enviar", preparar)
    monkeypatch.setattr(sv.assistente.espera, "desistir", desistidos.append)
    for ident in ("v1", "v2"):
        sv.assistente.registrar(ident, "enviado", "", cobrindo=True)
    teclado = sv.assistente.botoes_da_postagem({"link": "https://s.shopee.com.br/x", "titulo": "Vaso"}, "v1")
    outro = next(b for linha in teclado.inline_keyboard for b in linha if b.text == sv.assistente.BOTAO_OUTRO)
    respostas, teclados, mensagem = [], [], Msg()

    async def editar(reply_markup=None):
        teclados.append(reply_markup)
    mensagem.edit_reply_markup = editar

    async def responder(texto, **k):
        respostas.append(texto)

    def clique(dado, quem=bm.ADMIN_ID):
        return SimpleNamespace(data=dado, from_user=SimpleNamespace(id=quem), message=mensagem, answer=responder)
    rodar(sv.outro_no_assistente(clique(outro.callback_data, quem=1)))                 # só o Rafael troca
    assert not respostas and sv.assistente.enviados_hoje() == 2
    rodar(sv.outro_no_assistente(clique(outro.callback_data)))
    assert pedidos == [("autorais", True)] and desistidos == ["v1"] and teclados == [None]
    assert "ficou de lado" in mensagem.saidas[-1]
    # O trocado não conta no plano do dia nem como vídeo sem o Postei, e o 2º toque nele não pede mais nada.
    assert sv.assistente.enviados_hoje() == 1
    assert sv.assistente.sem_postei_cobrindo_o_robo(sv.assistente.hoje()) == 1
    rodar(sv.outro_no_assistente(clique(outro.callback_data)))
    assert respostas[-1] == "Este vídeo já foi trocado ou marcado como postado." and len(pedidos) == 1
    assert consultar("SELECT COUNT(*), MAX(resultado) FROM registro_processos WHERE processo = ?",
                     sv.PROCESSO_DO_OUTRO) == (1, "trocado")
    # O já postado não é trocado, e a falta de outro vídeo é dita.
    sv.assistente.registrar("v3", "enviado", "")
    sv.assistente.marcar_postado(sv.assistente.chave_do_envio("v3"))
    assert not sv.assistente.trocar(sv.assistente.chave_do_envio("v3"))
    rodar(sv.outro_no_assistente(clique(sv.assistente.CALLBACK_OUTRO + sv.assistente.chave_do_envio("v2"))))
    assert mensagem.saidas[-1] == "⚠️ Não mandei: nenhum vídeo novo na fonte."


def test_retomar_diz_os_horarios_fechados_pelo_assistente_e_os_sem_postei(bm, Msg, Est, monkeypatch):
    from datetime import datetime
    from fuso import fuso_horario
    sv = _painel(bm)
    monkeypatch.setattr(sv.celular_robo, "reconectar_sozinho", lambda **_k: (True, "moto g(100)"))
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="celular desconectado", robo_inicio=0, robo_fim=24)
    agora = datetime.now(fuso_horario)
    sv.robo.db.salvar_config(sv.robo.CHAVE_DIA, {"data": agora.strftime("%Y-%m-%d"), "horarios": ["00:00"] * 3,
                                                 "feitos": 0})
    sv.assistente.registrar("v1", "enviado", "", agora=agora, cobrindo=True)
    sv.assistente.marcar_postado(sv.assistente.chave_do_envio("v1"), agora)
    sv.assistente.registrar("v2", "enviado", "", agora=agora, cobrindo=True)
    msg = Msg("Confirmar Retomada ✅")
    rodar(sv.salvar_pausa_robo(msg, Est()))
    texto = next(t for t in msg.saidas if "retomado" in t)
    assert "Ficou para trás hoje: 2 horário(s) de rascunho" in texto
    assert "1 vídeo(s) que o assistente mandou sem o celular e você marcou com Postei ✅" in texto
    assert "1 vídeo(s) que o assistente mandou hoje sem o celular ainda estão sem o Postei ✅" in texto


def test_fazer_agora_mostra_o_que_saiu_hoje_e_pede_o_que_falta(bm, Msg, Est, monkeypatch):
    # Escolha do Rafael (06/11, P162 1): uma tecla para cada atividade do dia, dizendo se já saiu hoje;
    # a que não saiu, o robô faz na próxima folga do celular; a que já saiu, ele avisa e não repete.
    sv, est = _painel(bm), Est()
    rodadas = []

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "robo_ocupado", lambda: False)
    hoje = sv.datetime.now(sv.fuso_horario).strftime("%Y-%m-%d")
    sv.robo.gravar_estado(saude_lida_em=f"{hoje} 00:01:00", respostas_leituras={"dia": hoje, "vezes": 1})
    msg = Msg("Fazer Agora ⏩")
    rodar(sv.fazer_agora_handler(msg, est))
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.fazer_agora.state
    assert "<b>Saúde do Vídeo</b>: ✅ já saiu hoje" in msg.saidas[-1]
    assert "<b>Responder Comentários</b>: ⏳ 1 de 3 hoje" in msg.saidas[-1]
    assert _textos(sv.teclado_fazer_agora()) == [
        "Limpeza dos Favoritos ⏳", "Saúde do Vídeo ✅", "Responder Comentários 1/3 ⏳", "Comentário no Post Antigo ⏳",
        "Mensagem em Live ⏸️", "Feed 0/5 ⏳", "Voltar ao Robô 🔙"]
    # A live, sem a faixa do painel, está desligada (P266): a tecla diz, e o toque explica onde ligar.
    assert "<b>Mensagem em Live</b>: ⏸️ 0 por dia em Comentários 💬" in msg.saidas[-1]
    msg = Msg("Mensagem em Live ⏸️")
    rodar(sv.pedir_atividade_agora(msg, est))
    assert "0 por dia em Robô Automático 🤖 → Comentários 💬" in msg.saidas[-1] and sv.robo.pedidos_de_agora() == []
    # A que já saiu: avisa e não pede.
    msg = Msg("Saúde do Vídeo ✅")
    rodar(sv.pedir_atividade_agora(msg, est))
    assert "já saiu hoje. Não repito" in msg.saidas[-1] and sv.robo.pedidos_de_agora() == []
    # A que falta: fica pedida, e a rodada do pedido sai na hora.
    msg = Msg("Responder Comentários 1/3 ⏳")
    rodar(sv.pedir_atividade_agora(msg, est))
    rodar(sv.asyncio.sleep(0))
    assert "Pedido anotado" in msg.saidas[-1] and rodadas == [("--fazer",)]
    assert [p["atividade"] for p in sv.robo.pedidos_de_agora()] == ["respostas"]
    assert "Esperando a folga do celular: Responder Comentários." in sv.texto_fazer_agora()
    msg = Msg("qualquer coisa")
    rodar(sv.pedir_atividade_agora(msg, est))
    assert "Toque numa das atividades" in msg.saidas[-1]


def test_rodada_agendada_atende_o_pedido_do_fazer_agora_mesmo_pausada(bm, monkeypatch):
    sv = _painel(bm)
    rodadas = []

    async def rodar_robo(*argumentos):
        rodadas.append(argumentos)

    monkeypatch.setattr(sv, "rodar_robo", rodar_robo)
    monkeypatch.setattr(sv, "robo_ocupado", lambda: False)
    sv.alterar_config(robo_pausado=True)
    rodar(sv.verificar_robo())
    assert rodadas == []
    sv.robo.pedir_agora("feed")
    rodar(sv.verificar_robo())
    assert rodadas == [("--fazer",)]


def test_itens_do_video_no_painel(bm, Msg, Est):
    # Escolhas do Rafael (10/11, P191 1 e P192 1): na Edição dos Vídeos, os itens do vídeo: a miniatura (à
    # direita, à esquerda ou sem), a legenda da fala, a seta vermelha (P365 1) e a moldura do cartão (cada uma com ou
    # sem) e a cor da moldura. Tudo começa como era e vale para os próximos vídeos.
    sv, est = _painel(bm), Est()
    edicao_video = sv.edicao_video
    msg = Msg("Itens do Vídeo 🧩")
    rodar(sv.itens_handler(msg, est))
    texto = msg.saidas[-1]
    assert "Miniatura: <b>em cima à direita (a de sempre)</b>" in texto
    assert "Legenda da fala: <b>com</b>" in texto and "Seta vermelha: <b>com</b>" in texto
    assert "Moldura do cartão: <b>com</b>" in texto and "<b>vermelho (o de sempre)</b>" in texto
    assert "os rascunhos já salvos ficam como estão" in texto and "O que cada botão faz" in texto
    teclado = _textos(sv.teclado_itens(sv.ler_config()))
    assert teclado == ["Miniatura à Direita ➡️", "Miniatura à Esquerda ⬅️", "Sem Miniatura 🚫",
                       "Desligar Legenda da Fala ⏸️", "Desligar Seta Vermelha ⏸️", "Desligar Moldura do Cartão ⏸️",
                       "Cor da Moldura 🎨", "Voltar à Edição 🔙", "Voltar ao Robô 🔙"]
    # Cada botão do teclado aparece explicado na tela, como os das outras telas.
    for botao in teclado[:3] + ["Ligar Legenda da Fala ✅", "Desligar Seta Vermelha ⏸️", "Ligar Moldura do Cartão ✅",
                                "Cor da Moldura 🎨", "Voltar à Edição 🔙"]:
        assert botao in texto, botao
    # A miniatura à esquerda, sem a seta, com a moldura de volta e na cor do produto.
    sv.db.salvar_config(sv.CHAVE_CONFIG, {**sv.db.ler_config(sv.CHAVE_CONFIG, {}), "edicao_ligada": True})
    rodar(sv.lado_da_miniatura_handler(Msg("Miniatura à Esquerda ⬅️"), est))
    rodar(sv.ligar_item_handler(Msg("Desligar Seta Vermelha ⏸️"), est))
    rodar(sv.ligar_item_handler(Msg("Desligar Moldura do Cartão ⏸️"), est))
    rodar(sv.ligar_item_handler(Msg("Ligar Moldura do Cartão ✅"), est))
    cores = Msg("Cor da Moldura 🎨")
    rodar(sv.pedir_cor_do_destaque(cores, est))
    assert "Agora: <b>vermelho (o de sempre)</b>" in cores.saidas[-1]
    assert _textos(sv.teclado_cores()) == ["Vermelho 🔴", "Laranja da Shopee 🟠", "Amarelo 🟡", "Verde 🟢", "Azul 🔵",
                                           "Branco ⚪", "Cor do Produto 🎨", "Voltar aos Itens 🔙"]
    rodar(sv.salvar_cor_do_destaque(Msg("Cor do Produto 🎨"), est))
    config = sv.ler_config()
    assert config["edicao_ligada"] and edicao_video.escolhas_do_painel() == {
        "miniatura": "esquerda", "legenda": True, "setinhas": False, "moldura": True, "cor": "produto"}
    texto = sv.texto_itens(config)
    assert "Miniatura: <b>em cima à esquerda, com os textos do alto à direita</b>" in texto
    assert "Seta vermelha: <b>sem</b>" in texto and "<b>a cor do produto (no produto vermelho, o vermelho)</b>" in texto
    assert "Ligar Seta Vermelha ✅" in _textos(sv.teclado_itens(config))
    registro = consultar("SELECT group_concat(resultado, ' | ') FROM (SELECT resultado FROM registro_processos "
                         "WHERE processo = ? ORDER BY id)", sv.PROCESSO_DOS_ITENS)
    assert registro == ("miniatura: esquerda | setinhas: sem | moldura: sem | moldura: com | cor: produto",)
    # A Edição dos Vídeos diz onde ficam os itens.
    assert "Itens do Vídeo 🧩" in sv.texto_edicao(config) and "Itens do Vídeo 🧩" in sv.texto_robo(config)


def _rascunho_editavel(sv, legendas=([0.0, 1.5, "olha que lindo"],)):
    """
    Um rascunho de link de produto com o que o Editar ✏️ precisa guardado (P192 1); legendas: a fala que a IA
    escreveu ([] no vídeo em que ninguém fala em português).
    """
    robo = sv.robo
    ident = _rascunho(sv)
    base = os.path.join(robo.PASTA_RASCUNHOS, str(ident))
    for caminho in (base + "_original.mp4", base + "_foto.jpg"):
        with open(caminho, "wb") as f:
            f.write(b"x")
    robo.atualizar(ident, edicao={"original": base + "_original.mp4", "foto": base + "_foto.jpg", "outras": [],
                                  "versoes": 1, "escolhas": dict(sv.edicao_video.ESCOLHAS_PADRAO),
                                  "textos": {"legendas": [list(trecho) for trecho in legendas]}})
    return ident


def _reeditar_falso(sv, pedidos):
    """O robo.reeditar sem a edição de verdade: cada pedido grava uma nova versão ({id}_nova_{n}.mp4)."""
    def reeditar(ident_, lado, legenda, agora=None):
        pedidos.append((ident_, lado, legenda))
        versao = len(pedidos) + 1
        nova = os.path.join(sv.robo.PASTA_RASCUNHOS, f"{ident_}_nova_{versao}.mp4")
        with open(nova, "wb") as f:
            f.write(b"nova")
        sv.robo.atualizar(ident_, nova_versao={"arquivo": nova, "versao": versao, "miniatura": lado,
                                               "legenda": legenda})
        return True, "editado"
    return reeditar


def test_editar_no_rascunho_refaz_o_video_e_o_aprovar_refaz_no_celular(bm, Msg, Est, monkeypatch):
    # Escolhas do Rafael (10/11, P191 1 e P192 1): no rascunho, o Editar ✏️ muda a miniatura e a legenda
    # daquele vídeo; o servidor refaz o vídeo e manda a nova versão; com o Aprovar, o robô refaz o rascunho
    # no celular com ela, e o de antes só sai depois de o novo ficar salvo.
    sv, est = _painel(bm), Est()
    ident = _rascunho_editavel(sv)
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert _botoes(msg.teclados[-1]) == [sv.BOTAO_APROVAR, sv.BOTAO_RECUSAR, sv.BOTAO_EDITAR, sv.BOTAO_VOLTAR]
    assert f"<b>{sv.BOTAO_EDITAR}</b>: mude a miniatura" in msg.saidas[-1]
    msg = MsgComMidia(Msg, sv.BOTAO_EDITAR)
    rodar(sv.editar_handler(msg, est))
    assert est.estado == sv.ShopeeVideoFluxo.editando_rascunho
    assert "Agora ele está assim: <b>a miniatura à direita, com a legenda da fala</b>" in msg.saidas[-1]
    pedidos = []
    monkeypatch.setattr(sv.robo, "reeditar", _reeditar_falso(sv, pedidos))
    msg = MsgComMidia(Msg, "Esquerda ⬅️")
    rodar(sv.escolher_no_editar(msg, est))
    assert pedidos == [(ident, "esquerda", True)]
    # A nova versão chega no lugar do vídeo de antes, e o texto diz que ela ainda não está no celular.
    assert msg.midias[0][0] == "video" and msg.midias[0][1].endswith(f"{ident}_nova_2.mp4")
    assert "a nova versão do vídeo (a miniatura à esquerda, com a legenda da fala)" in msg.midias[0][2]
    assert _botoes(msg.teclados[-1]) == [sv.BOTAO_APROVAR, sv.BOTAO_RECUSAR, sv.BOTAO_EDITAR,
                                         sv.BOTAO_MANTER_O_DE_ANTES, sv.BOTAO_VOLTAR]
    # Editar de novo: os botões mostram a nova versão, e o outro toque já a refaz.
    msg = MsgComMidia(Msg, sv.BOTAO_EDITAR)
    rodar(sv.editar_handler(msg, est))
    assert _botoes(msg.teclados[-1]) == ["Direita ➡️", "✅ Esquerda ⬅️", "Sem Miniatura ✖️", "✅ Com Legenda 💬",
                                         "Sem Legenda 🔇", "Cancelar ❌"]
    msg = MsgComMidia(Msg, "Sem Legenda 🔇")
    rodar(sv.escolher_no_editar(msg, est))
    assert pedidos[-1] == (ident, "esquerda", False)
    assert "Nova versão do vídeo</b> (a miniatura à esquerda, sem a legenda da fala), ainda não está no celular" \
        in msg.saidas[-1]
    msg = MsgComMidia(Msg, "Aprovar Rascunho ✅")
    rodar(sv.aprovar_handler(msg, est))
    assert "o robô refaz o rascunho no celular com ela" in msg.saidas[0]
    assert sv.robo.pegar(ident)["estado"] == "refazer"


def test_editar_tem_botoes_dinamicos_e_o_toque_ja_refaz(bm, Msg, Est, monkeypatch):
    # Vídeo do Rafael das 17:51 de 10/11: ele tocou Com Legenda 💬 duas vezes num vídeo que já tinha a legenda,
    # a tela inteira voltou igual ("Não está fazendo nada"), e ele pediu botões que mostrem como está e
    # nenhum passo a mais para refazer. O ✅ marca como o vídeo está; o toque nele só diz isso, e o toque numa
    # opção sem o ✅ já refaz o vídeo.
    sv, est = _painel(bm), Est()
    ident = _rascunho_editavel(sv)
    rodar(sv.rascunhos_handler(MsgComMidia(Msg, "Rascunhos do Robô 📝"), est))
    msg = MsgComMidia(Msg, sv.BOTAO_EDITAR)
    rodar(sv.editar_handler(msg, est))
    assert _botoes(msg.teclados[-1]) == ["✅ Direita ➡️", "Esquerda ⬅️", "Sem Miniatura ✖️", "✅ Com Legenda 💬",
                                         "Sem Legenda 🔇", "Cancelar ❌"]
    assert "o ✅ nos botões de baixo" in msg.saidas[-1] and "Toque no que quer mudar" in msg.saidas[-1]
    pedidos = []
    monkeypatch.setattr(sv.robo, "reeditar", _reeditar_falso(sv, pedidos))
    for texto in ("✅ Com Legenda 💬", "Com Legenda 💬", "✅ Direita ➡️"):
        msg = MsgComMidia(Msg, texto)
        rodar(sv.escolher_no_editar(msg, est))
        assert msg.saidas[-1].startswith("Ele já está assim (a miniatura à direita, com a legenda da fala)")
        assert "Toque numa opção sem o ✅" in msg.saidas[-1]
    assert pedidos == [] and est.estado == sv.ShopeeVideoFluxo.editando_rascunho
    msg = MsgComMidia(Msg, "Sem Miniatura ✖️")
    rodar(sv.escolher_no_editar(msg, est))
    assert pedidos == [(ident, "sem", True)]
    assert msg.saidas[0].startswith("⏳ Refazendo o vídeo no servidor (sem a miniatura, com a legenda da fala)")


def test_editar_no_video_sem_a_fala_nao_oferece_a_legenda(bm, Msg, Est, monkeypatch):
    # Sem a fala que a IA escreveu (ninguém fala em português, a fala já escrita na tela ou a IA sem as
    # legendas), o servidor não tem legenda para pôr: os botões dela não aparecem, e o toque nela diz por quê.
    sv, est = _painel(bm), Est()
    robo, edicao = sv.robo, sv.edicao_video
    assert robo.sem_a_fala({"edicao": {"textos": {"legendas": [[0.0, 1.0, "oi"]]}}}) == ""
    assert robo.sem_a_fala({"edicao": {"textos": {"legendas": []}}}) == edicao.SEM_FALA
    assert robo.sem_a_fala({"edicao": {"textos": {}}}) == edicao.SEM_AS_LEGENDAS_DA_IA
    assert robo.sem_a_fala({"edicao": {"textos": {"legenda_no_video": True}}}) == edicao.LEGENDA_JA_NO_VIDEO
    ident = _rascunho_editavel(sv, legendas=())
    rodar(sv.rascunhos_handler(MsgComMidia(Msg, "Rascunhos do Robô 📝"), est))
    msg = MsgComMidia(Msg, sv.BOTAO_EDITAR)
    rodar(sv.editar_handler(msg, est))
    assert (f"Agora ele está assim: <b>a miniatura à direita, sem a legenda da fala ({edicao.SEM_FALA})</b>"
            in msg.saidas[-1])
    assert f"Legenda da fala: este vídeo não tem ({edicao.SEM_FALA})" in msg.saidas[-1]
    assert _botoes(msg.teclados[-1]) == ["✅ Direita ➡️", "Esquerda ⬅️", "Sem Miniatura ✖️", "Cancelar ❌"]
    pedidos = []
    monkeypatch.setattr(sv.robo, "reeditar", _reeditar_falso(sv, pedidos))
    msg = MsgComMidia(Msg, "Sem Legenda 🔇")
    rodar(sv.escolher_no_editar(msg, est))
    assert msg.saidas[-1].startswith(f"⚠️ Este vídeo não tem a legenda da fala ({edicao.SEM_FALA})")
    assert pedidos == []
    msg = MsgComMidia(Msg, "Esquerda ⬅️")
    rodar(sv.escolher_no_editar(msg, est))
    assert pedidos == [(ident, "esquerda", True)]
    assert msg.saidas[0].startswith("⏳ Refazendo o vídeo no servidor (a miniatura à esquerda, sem a legenda da fala (")


def test_manter_o_video_de_antes_e_a_versao_de_antes_so_se_recusa(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    ident = _rascunho_editavel(sv)
    nova = os.path.join(sv.robo.PASTA_RASCUNHOS, f"{ident}_nova_2.mp4")
    with open(nova, "wb") as f:
        f.write(b"nova")
    sv.robo.atualizar(ident, nova_versao={"arquivo": nova, "versao": 2, "miniatura": "sem", "legenda": True})
    rodar(sv.rascunhos_handler(MsgComMidia(Msg, "Rascunhos do Robô 📝"), est))
    msg = MsgComMidia(Msg, sv.BOTAO_MANTER_O_DE_ANTES)
    rodar(sv.manter_o_de_antes_handler(msg, est))
    assert msg.saidas[0].startswith("↩️ Fica o vídeo de antes") and sv.robo.pegar(ident)["nova_versao"] == {}
    assert not os.path.exists(nova) and sv.BOTAO_MANTER_O_DE_ANTES not in _botoes(msg.teclados[-1])
    # A versão de antes de um rascunho refeito que não saiu do celular: só o Recusar.
    sv.robo.atualizar(ident, versao_de="7", motivo="a lista não marcou só o rascunho")
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert _botoes(msg.teclados[-1]) == [sv.BOTAO_RECUSAR, sv.BOTAO_VOLTAR]
    assert "a versão de antes</b>" in msg.saidas[-1] and "a lista não marcou só o rascunho" in msg.saidas[-1]
    msg = MsgComMidia(Msg, "Aprovar Rascunho ✅")
    rodar(sv.aprovar_handler(msg, est))
    assert "ela só sai do celular" in msg.saidas[0] and sv.robo.pegar(ident)["estado"] == "rascunho"


def test_rascunho_sem_o_que_a_edicao_precisa_nao_tem_o_editar(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    _rascunho(sv)
    msg = MsgComMidia(Msg, "Rascunhos do Robô 📝")
    rodar(sv.rascunhos_handler(msg, est))
    assert sv.BOTAO_EDITAR not in _botoes(msg.teclados[-1])
    msg = MsgComMidia(Msg, sv.BOTAO_EDITAR)
    rodar(sv.editar_handler(msg, est))
    assert "não dá para editar" in msg.saidas[-1] and est.estado == sv.ShopeeVideoFluxo.rascunho


def test_rascunho_do_video_de_ia_de_16_s_mostra_a_fala_ouvida(bm, monkeypatch, tmp_path):
    # P247 1 com a P248 1 (D): em Rascunhos do Robô 📝, o rascunho do vídeo de IA de 16 s mostra a fala pedida e o que
    # o servidor ouviu, para o Rafael decidir na aprovação; o andamento "estendendo" tem a sua frase na tela.
    sv = _painel(bm)
    monkeypatch.setattr(sv.robo.flow, "PASTA", str(tmp_path))
    video_ia = {"modelo": "Omni 1.2 Flash", "custo": 48, "estilo": "vendedor", "cena": "Uma moça vende o copo.",
                "conferencia": {"mesmo": True, "diferencas": "", "defeitos": ""}, "longa": True, "duracao": 16,
                "fala": "Gelo o dia todo? Garanta o seu!",
                "fala_conferida": {"situacao": "cortada", "estranhas": [], "aos": None, "faltou": ["o", "seu"],
                                   "ouvidas": 6}}
    linha = sv.linha_do_video_de_ia(video_ia)
    for trecho in ("Omni 1.2 Flash, 16 s (48 créditos de IA: 24 dos 8 s gerados e 24 do Estender)",
                   "🗣️ Fala: Gelo o dia todo? Garanta o seu!",
                   "⚠️ Fala no vídeo: cortada no fim (faltou &quot;o seu&quot;)"):
        assert trecho in linha, trecho
    hoje = sv.robo.agora_br().strftime("%Y-%m-%d")
    sv.robo.flow.recomecar_producao(hoje, estado="estendendo")
    tela = sv.texto_video_ia(sv.ler_config())
    assert "hoje: os 8 s gerados e o Estender tocado no Flow; falta baixar os 16 s" in tela


def test_video_de_ia_liga_e_desliga_pelo_painel_e_diz_o_do_dia(bm, Msg, Est, monkeypatch, tmp_path):
    # Escolha do Rafael (15/11, P232 1): 1 vídeo de IA por dia no Google Flow, que vira um dos rascunhos do dia;
    # ligado até ele desligar no painel.
    sv, est = _painel(bm), Est()
    monkeypatch.setattr(sv.robo.flow, "PASTA", str(tmp_path))
    assert sv.BOTAO_VIDEO_IA in _textos(sv.teclado_robo(sv.ler_config()))
    assert sv.PROCESSO_DO_VIDEO_DE_IA == sv.robo.PROCESSO_DO_VIDEO_DE_IA
    assert "Vídeo de IA: ✅ <b>ligado</b> (ainda não fez nenhum)" in sv.texto_robo(sv.ler_config())
    msg = Msg(sv.BOTAO_VIDEO_IA)
    rodar(sv.video_ia_handler(msg, est))
    for trecho in ("Rótulo de IA ligado", "Rascunhos do Robô 📝", "O que cada botão faz", sv.limite_dos_videos_de_ia()):
        assert trecho in msg.saidas[-1]
    # Escolha do Rafael (21/11, P269 3): todo vídeo de IA é a propaganda de TV de 8 s, um Gerar só e inteira; o
    # rascunho avisa a fala do locutor embolada ou cortada (P248 1).
    for trecho in ("um vídeo de 8 s feito por IA com cara de propaganda de TV: o produto em planos de cinema",
                   "um locutor em off, sem ninguém falando para a câmera",
                   # O Rafael (25/12, 12h45): os vídeos de IA saíam todos no mesmo padrão; o de sempre fica, e outros entram.
                   "O roteiro é sorteado, sem repetir os últimos: o de sempre (o produto surge, alguém usa e ele sozinho no fim)",
                   "de perto para longe, um plano só, sem corte", "a luz, a voz e a trilha também mudam",
                   # Escolhas do Rafael (22/11, P278 1; 20/12, P433 1): com uma pessoa nova ou só com o produto.
                   "A IA escolhe pelo produto se o comercial mostra uma pessoa usando o produto, sem falar (uma nova a cada "
                   "vídeo, de quem usa aquele produto", "ou só o produto, pela foto do anúncio",
                   "É um Gerar só no Omni 1.2 Flash (24 créditos, dentro dos 50 grátis do dia)",
                   "escreve o pedido e a fala do locutor (até 10 palavras, para caber nos 8 s)",
                   "o rascunho avisa se ela saiu embolada ou cortada",
                   "A propaganda fica sempre inteira, sem cortar o silêncio"):
        assert trecho in msg.saidas[-1], trecho
    for fora in ("16 s", "unboxing", "comédia", "estilo que varia"):
        assert fora not in msg.saidas[-1], fora
    # O limite do dia conta o do robô e os do Preparar 1 Agora ⚡ → De IA ✨ (P243), com o custo da propaganda.
    assert sv.limite_dos_videos_de_ia() == (
        "No máximo 5 vídeos de IA por dia, contando o do robô e os que você pede em Preparar 1 Agora ⚡ → De IA ✨ "
        "(24 créditos cada; passando dos 50 grátis do dia, os outros saem do plano)")
    # Sem a P269 3 (a escolha do formato de antes, que continua no código), a tela explica os formatos e as durações.
    monkeypatch.setattr(sv.robo.flow, "SO_A_PROPAGANDA_NA_PRODUCAO", False)
    formatos = sv.texto_video_ia(sv.ler_config())
    for trecho in ("um vídeo feito por IA, de 8 ou 16 s", "uma pessoa vendendo o produto do começo ao fim",
                   "No Omni 1.2 Flash, o de 8 s é um Gerar só (24 créditos) e o de 16 s, os 8 s gerados e mais 8 s do "
                   "Estender (48 créditos)", "só as mãos usando o produto com uma voz contando",
                   "o unboxing (só as mãos abrindo a caixa, nunca dois seguidos)", "no máximo 1 a cada 3",
                   "ou a propaganda de TV (8 s com cara de comercial", "um dos personagens que você aprovou",
                   "O silêncio de mais de 1 s é cortado", "(48 créditos cada; passando dos 50 grátis do dia"):
        assert trecho in formatos, trecho
    monkeypatch.setattr(sv.robo.flow, "SO_A_PROPAGANDA_NA_PRODUCAO", True)
    # Escolha do Rafael (15/11, P234 1): o produto vem da API de afiliado da Shopee, sem depender da fonte.
    for trecho in ("sem depender dos vídeos da fonte", "ficam os de nota 4,5 ou mais, que pagam pelo menos R$ 2,00 por "
                   "venda, sem post nem vídeo de IA nos últimos 7 dias", "o que paga mais por venda",
                   "os mais vendidos dos nichos dos seus Achadinhos", "os do mesmo tipo dos que já venderam pelos seus vídeos"):
        assert trecho in msg.saidas[-1]
    # Escolha do Rafael (18/11, P252 1): o 2º nível, com os números de agora e os botões que os mudam.
    for trecho in ("em 2 níveis", "No 2º, desses, vêm primeiro os que já venderam 1.000 ou mais, custam a partir de "
                   "R$ 20,00 e apareceram em até 2 canais do Espião nos últimos 3 dias (os que poucos afiliados "
                   "divulgam)", "se nenhum deles servir, vale o 1º nível", "<b>Vendidos Mínimos 📦</b>",
                   "<b>Preço Mínimo 💲</b>", "<b>Canais do Espião 🕵️</b>"):
        assert trecho in msg.saidas[-1], trecho
    assert "próximos 10" not in msg.saidas[-1]
    assert _textos(sv.teclado_video_ia(sv.ler_config())) == [
        "Desligar Vídeo de IA ⏸️", "Vendidos Mínimos 📦", "Preço Mínimo 💲", "Canais do Espião 🕵️", "Voltar ao Robô 🔙"]
    rodar(sv.ligar_video_ia_handler(Msg("Desligar Vídeo de IA ⏸️"), est))
    assert sv.robo.ler_config()["robo_video_ia"] is False
    assert "Vídeo de IA: ⏸️ <b>desligado</b>" in sv.texto_robo(sv.ler_config())
    rodar(sv.ligar_video_ia_handler(Msg("Ligar Vídeo de IA ✅"), est))
    assert sv.robo.ler_config()["robo_video_ia"] is True
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE processo = ?", sv.PROCESSO_DO_VIDEO_DE_IA) == (2,)
    # O que aconteceu com o mais recente.
    hoje = sv.robo.agora_br().strftime("%Y-%m-%d")
    sv.robo.flow.recomecar_producao(hoje, estado="pronto")
    assert "hoje: pronto: vira o próximo rascunho" in sv.texto_video_ia(sv.ler_config())
    sv.robo.flow.recomecar_producao("2026-10-01", estado="descartado")
    assert "o de 01/10: não virou rascunho" in sv.texto_video_ia(sv.ler_config())
    # A foto que a IA não achou boa não gasta crédito, e o dia ainda tem outra tentativa; sem produto, não.
    sv.robo.flow.recomecar_producao(hoje, estado="sem foto")
    assert "hoje: a IA não achou boa a foto dos produtos que olhou (nenhum crédito gasto); tenta de novo hoje" in \
        sv.texto_video_ia(sv.ler_config())
    sv.robo.flow.recomecar_producao(hoje, estado="sem produto", origem=sv.robo.ORIGEM_EM_ALTA)
    assert "hoje: nenhum produto da lista da Shopee serviu" in sv.texto_video_ia(sv.ler_config())


def test_comentarios_por_dia_um_botao_com_a_faixa_de_cada_tipo(bm, Msg, Est):
    # Escolha do Rafael (21/11, P266): um botão em que ele diz a faixa de comentários por dia das lives, dos vídeos
    # antigos dele e dos vídeos de outros criadores; o robô comenta esse tanto. Sem faixa, o de antes.
    sv, est = _painel(bm), Est()
    assert "Comentários 💬" in _textos(sv.teclado_robo(sv.ler_config()))
    assert "💬 <b>Comentários 💬</b>" in sv.texto_robo(sv.ler_config())
    msg = Msg("Comentários 💬")
    rodar(sv.comentarios_handler(msg, est))
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.comentarios.state
    tela = msg.saidas[-1]
    assert "<b>Lives de outros criadores</b>: nenhuma, como antes (o robô pula as lives)" in tela
    assert "<b>Seus vídeos antigos (dos últimos 30 dias)</b>: 1 por dia, como antes (hoje: 0 de 1)" in tela
    assert "<b>Vídeos de outros criadores (Para você)</b>: como antes, até 5 vídeos por dia" in tela
    assert _textos(sv.teclado_comentarios()) == ["Lives 🔴", "Meus Vídeos Antigos 📼", "Vídeos de Outros 👥",
                                                 "Voltar ao Robô 🔙"]
    # A faixa das lives: o toque no tipo pede a faixa, o texto que não serve pede de novo, e o Aprovar grava.
    msg = Msg("Lives 🔴")
    rodar(sv.pedir_comentarios(msg, est))
    assert "Quantos comentários por dia em <b>Lives de outros criadores</b>?" in msg.saidas[-1]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.aguardando_comentarios.state
    msg = Msg("muitos")
    rodar(sv.receber_comentarios(msg, est))
    assert "⚠️ Mande a faixa" in msg.saidas[-1]
    msg = Msg("1-3")
    rodar(sv.receber_comentarios(msg, est))
    assert "Definir <b>1 a 3</b> comentário(s) por dia em <b>Lives de outros criadores</b>?" in msg.saidas[-1]
    msg = Msg("Aprovar ✅")
    rodar(sv.salvar_comentarios(msg, est))
    assert "✅ Lives de outros criadores: <b>1 a 3</b> por dia." in msg.saidas[0]
    assert sv.ler_config()[sv.interacoes.CHAVE_DOS_COMENTARIOS] == {"lives": [1, 3]}
    assert "<b>Lives de outros criadores</b>: 1 a 3 por dia (hoje: 0 de " in msg.saidas[-1]
    # O 0 desliga; o feed pela faixa diz o número de hoje e os feitos.
    for botao, texto in (("Meus Vídeos Antigos 📼", "0"), ("Vídeos de Outros 👥", "4")):
        rodar(sv.pedir_comentarios(Msg(botao), est))
        rodar(sv.receber_comentarios(Msg(texto), est))
        rodar(sv.salvar_comentarios(Msg("Aprovar ✅"), est))
    tela = sv.texto_comentarios()
    assert "<b>Seus vídeos antigos (dos últimos 30 dias)</b>: ⏸️ desligado (0 por dia)" in tela
    assert "<b>Vídeos de outros criadores (Para você)</b>: 4 por dia (hoje: 0 de 4)" in tela
    assert sv.ler_config()[sv.interacoes.CHAVE_DOS_COMENTARIOS] == {"lives": [1, 3], "antigos": [0, 0],
                                                                     "feed": [4, 4]}
    # O registro diz só o tipo mudado, nunca o número.
    linhas = sv.registro_processos.sequencia("shopee_video", sv.PROCESSO_DOS_COMENTARIOS, "2000-01-01 00:00:00")
    assert [(resultado, detalhe) for _m, _p, resultado, detalhe, _o in linhas] == [
        ("faixa mudada no painel", "lives"), ("faixa mudada no painel", "antigos"), ("faixa mudada no painel", "feed")]


def test_faixa_de_comentarios_aceita_numero_faixa_e_zero_ate_o_maximo(bm):
    sv = _painel(bm)
    assert sv.interpretar_comentarios("3") == (3, 3) and sv.interpretar_comentarios(" 2 - 4 ") == (2, 4)
    assert sv.interpretar_comentarios("0") == (0, 0) and sv.interpretar_comentarios("0-2") == (0, 2)
    for texto in ("4-2", "21", "1-21", "dois", "", None):
        assert sv.interpretar_comentarios(texto) is None


def test_cancelar_na_faixa_de_comentarios_volta_a_tela_dos_comentarios(bm, Msg, Est):
    sv, est = _painel(bm), Est()
    rodar(sv.pedir_comentarios(Msg("Lives 🔴"), est))
    msg = Msg("Cancelar ❌")
    rodar(sv.voltar_depois_de_cancelar(msg, est, "ShopeeVideoFluxo:aguardando_comentarios"))
    assert "Comentários por dia" in msg.saidas[-1]
    assert sv.interacoes.CHAVE_DOS_COMENTARIOS not in sv.ler_config()


def test_o_curso_o_dia_todo_pausa_o_robo_uma_vez_e_ele_volta_no_fim(bm, monkeypatch):
    # P332 1: com o celular só no curso, o robô pausa pelo curso e o assistente manda os vídeos; retomado pelo Rafael no
    # meio, não pausa de novo; no fim do curso, o pausado pelo curso volta sozinho, e a pausa do Rafael fica como está.
    sv = _painel(bm)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", True)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_O_DIA_TODO", True)
    sv.alterar_config(robo_pausado=False, robo_pausa_motivo="")
    assert sv.pausa_do_curso() == sv.AVISO_DA_PAUSA_DO_CURSO
    config = sv.ler_config()
    assert config["robo_pausado"] and config["robo_pausa_motivo"] == sv.cursos_robo.MOTIVO_DA_PAUSA
    assert not sv.assistente_em_espera(config) and not sv.cobrindo_o_robo(config)
    assert "pausado" in sv.nota_do_curso(config) and sv.pausa_do_curso() == ""
    sv.alterar_config(robo_pausado=False, robo_pausa_motivo="")
    assert sv.pausa_do_curso() == "" and not sv.ler_config()["robo_pausado"]
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo=sv.cursos_robo.MOTIVO_DA_PAUSA)
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", False)
    assert not sv.robo.ler_estado().get("treino_depois_da_suspensao")
    assert sv.pausa_do_curso() == sv.AVISO_DA_VOLTA_DO_CURSO
    config = sv.ler_config()
    assert not config["robo_pausado"] and not config["pausado_pelo_curso_em"] and sv.pausa_do_curso() == ""
    assert sv.robo.ler_estado()["treino_depois_da_suspensao"] is True      # a 1ª coisa dele, na volta, é o treino
    # Pausado pelo Rafael quando o curso começa: no fim, continua pausado.
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", True)
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo="")
    assert sv.pausa_do_curso() == ""
    monkeypatch.setattr(sv.cursos_robo, "CURSO_EM_ANDAMENTO", False)
    assert sv.pausa_do_curso() == "" and sv.ler_config()["robo_pausado"]
