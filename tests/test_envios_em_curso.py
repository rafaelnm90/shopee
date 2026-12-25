"""envios_em_curso: na parada do robô, o vídeo que está subindo termina de ir antes de a conexão fechar."""
import asyncio
import inspect

import downloader_bot as dl
import envios_em_curso as ec
from conftest import consultar, rodar


class SendVideo:
    pass


class CopyMessage:
    pass


class GetUpdates:
    pass


def test_so_o_que_manda_mensagem_conta_e_o_erro_tambem_sai_da_conta():
    envios, vistos = ec.EnviosEmCurso(), []

    async def ir(_bot, metodo):
        vistos.append((type(metodo).__name__, envios.quantos))
        if isinstance(metodo, CopyMessage):
            raise RuntimeError("rede")
        return "foi"

    async def tudo():
        assert await envios(ir, None, SendVideo()) == "foi" and await envios(ir, None, GetUpdates()) == "foi"
        try:
            await envios(ir, None, CopyMessage())
        except RuntimeError:
            pass
    rodar(tudo())
    # O GetUpdates é o polling: contado, a parada esperaria por ele.
    assert vistos == [("SendVideo", 1), ("GetUpdates", 0), ("CopyMessage", 1)] and envios.quantos == 0


def test_a_parada_espera_o_video_que_sobe_e_o_que_o_codigo_grava_depois():
    # Em 25/12/2026, às 06:26, o deploy fechou a conexão com um vídeo do Viral subindo: o Telegram já o tinha recebido, o robô viu um
    # erro de rede, e a fila mandou o mesmo vídeo de novo às 06:36.
    envios, passos = ec.EnviosEmCurso(), []

    async def subir(_bot, _metodo):
        await asyncio.sleep(0.05)
        passos.append("chegou")

    async def a_fila():
        await envios(subir, None, SendVideo())
        passos.append("marcado na fila")

    async def tudo():
        tarefa = asyncio.create_task(a_fila())
        await asyncio.sleep(0)
        resposta = await envios.esperar(maximo=5, sossego=0.05)
        passos.append("conexão fechada")
        await tarefa
        return resposta
    havia, segundos, ficaram = rodar(tudo())
    assert passos == ["chegou", "marcado na fila", "conexão fechada"] and (havia, ficaram) == (1, 0) and segundos < 5
    assert rodar(envios.esperar()) == (0, 0, 0)                 # sem nenhum a caminho, sai na hora
    assert ec.em_palavras(1, 12.4, 0) == ("esperou os envios", "1 envio(s), 12 s")


def test_o_envio_que_nao_acaba_nao_segura_a_parada_alem_do_limite():
    # O systemd mata o robô aos 90 s: a espera acaba antes, e o registro diz que ficou envio a caminho.
    envios, agora = ec.EnviosEmCurso(), [0.0]
    envios.quantos = 2

    async def dormir(segundos):
        agora[0] += segundos
    havia, segundos, ficaram = rodar(envios.esperar(relogio=lambda: agora[0], dormir=dormir))
    assert havia == ficaram == 2 and ec.ESPERA_MAXIMA <= segundos < 90
    assert ec.em_palavras(havia, segundos, ficaram)[0] == "saiu com envio a caminho"


def test_os_dois_robos_esperam_na_parada_e_o_bot_mestre_nao_comeca_outro_job(bm, monkeypatch):
    chamadas = []

    class Agenda:
        running = True

        def pause(self):
            chamadas.append("agenda parada")

    async def esperar():
        chamadas.append("espera")
        return 1, 7.0, 0
    monkeypatch.setattr(bm, "scheduler", Agenda())
    monkeypatch.setattr(bm.envios_a_caminho, "esperar", esperar)
    monkeypatch.setattr(dl.envios_a_caminho, "esperar", esperar)
    rodar(bm.esperar_os_envios_em_curso())
    rodar(dl.esperar_os_envios_em_curso())
    assert chamadas == ["agenda parada", "espera", "espera"]
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE processo = 'parada do robô' AND resultado = 'esperou os envios' "
                     "AND detalhe = '1 envio(s), 7 s' AND ok = 1") == (2,)
    # O aiogram chama o shutdown antes de fechar a conexão, e a contagem está na sessão dos dois bots.
    for robo, modulo in ((bm, bm.dp), (dl, dl.dp)):
        assert robo.esperar_os_envios_em_curso in [h.callback for h in modulo.shutdown.handlers]
        assert robo.envios_a_caminho in list(robo.bot.session.middleware)
    from aiogram import Dispatcher
    fonte = inspect.getsource(Dispatcher.start_polling)
    assert fonte.index("emit_shutdown") < fonte.index("session.close()")
