"""
Painel da Shopee Vídeo: roteador do bot_mestre (Outros Canais → Shopee Vídeo 🎬).

Dois robôs, cada um com o seu botão de pausar e retomar:
- o modo assistente prepara cada postagem (vídeo, título pela IA, produtos e
  comentário) e manda no privado do Rafael, que posta pelo próprio celular
  (assistente_shopee_video.py);
- o robô automático prepara rascunhos sozinho no celular guardado e posta os que o
  Rafael aprova aqui, um por um, em "Rascunhos do Robô 📝" (robo_shopee_video.py).
Os dois puxam da mesma Fonte dos Vídeos, e o vídeo que um usou o outro não pega. Um
cobre o outro: com o robô ativo, o assistente fica em espera; com o robô pausado (pelo
Rafael ou sozinho, quando perde o celular), o assistente manda as postagens no privado.
Retomar Postagem ▶️ acha o celular sozinho antes de retomar (celular_robo).

Este painel guarda o que o Rafael controla, na chave "shopee_video" das configurações:
- assistente: pausa, quantos vídeos por dia (faixa sorteada a cada dia) e a janela de
  horário dos envios;
- robô automático (chaves robo_*): pausa, quantos rascunhos por dia (faixa) e o Horário
  do Robô, em que ele toca no celular e posta;
- de onde vêm os vídeos (Autorais, Viral, Canal Afiliados ou Grupo Público).
Também liga os dois no agendador: o assistente vê a cada 5 min se chegou a hora, e o
robô roda uma rodada a cada 15 min, num processo à parte. "Enviar 1 Agora 📤" manda uma
postagem do assistente na hora, mesmo pausado; "Testar Caminho 🧭" roda o treino do robô
na hora. O botão "Celular do Robô 📱" liga o servidor ao celular guardado do Rafael
(celular_robo.py): o código de pareamento chega só aqui, no privado. Lá, o "Passo a
Passo 📖" ensina a deixar o celular pronto de novo depois de um reset, e o "Ver Tela do
Celular 🖥️" manda no privado um link de 30 min para o Rafael ver e tocar na tela do
celular de longe (tela_android.py).
Decisão do Rafael: DECISOES.md, Shopee Vídeo.
"""
import asyncio
import json
import logging
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta
from html import escape as html_escape

from aiogram import Router, Bot, types, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import BufferedInputFile, FSInputFile, InputMediaPhoto, KeyboardButton
from teclados import (montar_teclado, teclado_com_cancelar, teclado_cancelar,
                      teclado_aprovar_cancelar, teclado_janela_dia_todo)

import android_virtual as av
import apelacoes_shopee_video as apelacoes
import assistente_shopee_video as assistente
import celular_robo
import cursos_robo
import db
import edicao_video
import exemplos
import interacoes_shopee_video as interacoes
import registro_processos
import robo_shopee_video as robo
import videos
import videos_dos_campeoes
from fuso import fuso_horario

logger = logging.getLogger("ShopeeVideo")

router = Router()
bot_instance = None
scheduler_instance = None
ADMIN_ID = None

CHAVE_CONFIG = "shopee_video"
# Os dois começam pausados: só trabalham quando o Rafael retomar no painel.
PADRAO = {"pausado": True, "limite_min": 5, "limite_max": 10, "inicio": 13, "fim": 22,
          "fonte": assistente.FONTE_PADRAO, "edicao_ligada": False, **robo.PADRAO}
MAXIMO_POR_DIA = 50
ROBO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "robo_shopee_video.py")
PRIMEIRA_VOLTA_DO_ROBO = timedelta(minutes=2)


def configurar_dependencias(bot: Bot, scheduler, admin_id):
    global bot_instance, scheduler_instance, ADMIN_ID
    bot_instance, scheduler_instance, ADMIN_ID = bot, scheduler, admin_id
    scheduler.add_job(verificar_envio, "interval", minutes=5, id="shopee_video_assistente",
                      replace_existing=True, max_instances=1, coalesce=True)
    # Depois de um reinício (deploy), a primeira volta sai em PRIMEIRA_VOLTA_DO_ROBO: esperar
    # os 15 min inteiros atrasava o aprovado que já estava na hora (23/10: 2 deploys seguidos
    # empurraram o post das 23:03 para depois das 23:26).
    scheduler.add_job(verificar_robo, "interval", minutes=15, id="shopee_video_robo",
                      replace_existing=True, max_instances=1, coalesce=True,
                      next_run_time=datetime.now(fuso_horario) + PRIMEIRA_VOLTA_DO_ROBO)
    scheduler.add_job(religar_a_vez_do_curso, "interval", minutes=1, id="curso_vez_seguinte",
                      replace_existing=True, max_instances=1, coalesce=True)
    scheduler.add_job(mandar_resumo_do_robo, "cron", hour=HORA_DO_RESUMO, minute=0, id="shopee_video_resumo",
                      replace_existing=True, max_instances=1, coalesce=True)
    scheduler.add_job(lembrar_apelacoes, "interval", minutes=5, id="shopee_video_apelacoes",
                      replace_existing=True, max_instances=1, coalesce=True)
    scheduler.add_job(avisar_exemplo_interrompido, "date", id="shopee_video_exemplo_interrompido",
                      replace_existing=True, run_date=datetime.now(fuso_horario) + timedelta(seconds=30))


# Um envio de cada vez: o agendador e o botão Enviar 1 Agora pegariam o mesmo vídeo.
_envio = asyncio.Lock()


def cobrindo_o_robo(config):
    """
    O robô está pausado sozinho, sem o celular: o vídeo que o assistente manda agora cobre o robô,
    e o que o Rafael marcar com Postei ✅ conta no plano do dia dele (P156 1: DECISOES.md, Shopee Vídeo).
    """
    return bool(config["robo_pausado"]) and config.get("robo_pausa_motivo") == robo.MOTIVO_DA_DESCONEXAO


async def enviar_um(fonte, na_hora=False, horario=None):
    """
    Prepara e manda uma postagem (vídeo da fonte) no privado; na_hora (o Enviar 1 Agora 📤), já com a edição do servidor,
    sem esperar a do Claude (P447 1); horario: a hora em que o vídeo automático chega, com a edição do Claude quando ela
    ficar pronta (espera_do_claude.ADIANTO). Devolve o que aconteceu, numa frase.
    """
    async with _envio:
        try:
            return await assistente.preparar_e_enviar(bot_instance, ADMIN_ID, fonte=fonte, horario=horario,
                                                      cobrindo=cobrindo_o_robo(ler_config()), na_hora=na_hora)
        except Exception as e:
            logger.error(f"❌ [Shopee Vídeo] Erro ao preparar a postagem: {type(e).__name__}: {e}")
            return f"deu erro ao preparar ({type(e).__name__})"


def assistente_em_espera(config, agora=None):
    """
    Com o robô automático ativo, o assistente não manda: um cobre o outro, nunca os dois
    juntos. Com a conta de Shopee Vídeo suspensa pela Shopee, espera também. Os horários
    que passam em espera são pulados, como pausado.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    return not config["robo_pausado"] or robo.suspensa(config, agora)


async def verificar_envio():
    """
    Volta do agendador: prepara um vídeo se um horário do plano de hoje já passou ou, com o Claude podendo editar, está a
    menos de espera_do_claude.ADIANTO.
    """
    config = ler_config()
    adianto = assistente.adianto_do_claude(config["fonte"])
    # Preparado antes da hora dele, o vídeo vale pela conta na hora em que ele chega: no dia em que a suspensão acaba, o da
    # 1ª hora depois dela era pulado, porque o preparo ainda caía dentro dela. DECISOES.md, Shopee Vídeo.
    na_chegada = datetime.now(fuso_horario) + adianto
    efetivo = {**config, "pausado": config["pausado"] or assistente_em_espera(config, na_chegada)}
    if _envio.locked():
        return
    horario = assistente.decidir_envio(efetivo, adianto=adianto)
    if horario:
        logger.info(f"🎬 [Shopee Vídeo] {await enviar_um(config['fonte'], horario=horario)}.")


# Uma rodada do robô de cada vez: o agendador e o Testar Caminho tocariam juntos no celular.
_rodada = asyncio.Lock()
# Cada rodada roda numa unidade própria do systemd (systemd-run), fora do bot_mestre: o
# deploy que reinicia o bot não mata mais a rodada no meio do celular (pedido do Rafael,
# P13: DECISOES.md, Shopee Vídeo). O log dela sai no journal com este nome.
UNIDADE_DA_RODADA = "robo-shopee-video"
NOME_NO_LOG = "robo_shopee_video"


def robo_ocupado():
    """
    Uma rodada (deste bot ou de antes de um reinício) ou o explorar está no celular agora? A gravação do curso
    de madrugada não conta: a rodada do robô pede o celular a ela, e ela solta na hora. O robô da Shopee Vídeo
    nunca para por causa do curso (pedido do Rafael, 22/11/2026: DECISOES.md, Trabalho com o Claude).
    """
    return _rodada.locked() or (celular_robo.ocupado() and not cursos_robo.gravando())


async def _comando(*partes, espera=30):
    """O código de saída de um comando curto do sistema; None se não rodou."""
    try:
        processo = await asyncio.create_subprocess_exec(*partes, stdout=asyncio.subprocess.DEVNULL,
                                                        stderr=asyncio.subprocess.DEVNULL)
        return await asyncio.wait_for(processo.wait(), espera)
    except (OSError, asyncio.TimeoutError):
        return None


async def _rodar_fora_do_bot(argumentos):
    """
    A rodada numa unidade própria do systemd, e espera ela acabar. False quando o
    servidor não deixa (sem o sudo do systemd-run): a rodada vai como processo do bot.
    """
    unidade = f"{UNIDADE_DA_RODADA}-{datetime.now(fuso_horario):%Y%m%d%H%M%S}"
    criada = await _comando(
        "sudo", "-n", "systemd-run", f"--unit={unidade}", "--collect", "--quiet",
        f"--uid={os.getuid()}", f"--working-directory={os.path.dirname(ROBO)}",
        f"--property=RuntimeMaxSec={robo.MAXIMO_DA_RODADA + 60}", f"--property=SyslogIdentifier={NOME_NO_LOG}",
        "--setenv=PYTHONUNBUFFERED=1", sys.executable, ROBO, *argumentos)
    if criada != 0:
        registro_processos.registrar("shopee_video", "rodada fora do bot", "sem systemd-run",
                                     "a rodada foi como processo do bot", ok=False)
        return False
    registro_processos.registrar("shopee_video", "rodada fora do bot", "unidade própria", ok=True)
    for _ in range((robo.MAXIMO_DA_RODADA + 120) // 10):
        await asyncio.sleep(10)
        if await _comando("systemctl", "is-active", "--quiet", unidade) != 0:
            return True
    return True


# A gravação do curso de madrugada (P289 1 a P295 1) roda numa unidade própria do systemd, ligada pelo agendador do
# robô: o nome fixo nunca deixa duas ao mesmo tempo, a prioridade baixa (Nice) não pesa no servidor, e ela acaba
# sozinha às 3h45 (o tempo máximo da unidade é a madrugada mais longa e a leitura da última aula). O nome dela e o do
# log ficam no cursos_robo, de onde o checkup lê o log de cada vez.
UNIDADE_DO_CURSO = cursos_robo.UNIDADE_DA_NOITE
CURSOS = os.path.join(os.path.dirname(ROBO), "cursos_robo.py")
MAXIMO_DA_NOITE = 7 * 60 * 60


async def ligar_a_noite_do_curso():
    """Liga a gravação do curso, se é a hora dela (cursos_robo.pode_comecar_a_noite) e ela ainda não roda."""
    if not cursos_robo.pode_comecar_a_noite():
        return False
    if await _comando("systemctl", "is-active", "--quiet", UNIDADE_DO_CURSO) == 0:
        return False
    criada = await _comando(
        "sudo", "-n", "systemd-run", f"--unit={UNIDADE_DO_CURSO}", "--collect", "--quiet",
        f"--uid={os.getuid()}", f"--working-directory={os.path.dirname(ROBO)}",
        f"--property=RuntimeMaxSec={MAXIMO_DA_NOITE}", "--property=Nice=10",
        f"--property=SyslogIdentifier={cursos_robo.NOME_DA_NOITE_NO_LOG}",
        "--setenv=PYTHONUNBUFFERED=1", sys.executable, CURSOS, "noite")
    registro_processos.registrar("curso", "noite do curso", "ligada" if criada == 0 else "não ligou", ok=criada == 0)
    return criada == 0


async def religar_a_vez_do_curso():
    """
    A cada minuto: a vez do curso que acabou só porque a aula seguinte não cabia no resto dela ganha a seguinte logo
    (cursos_robo.vez_seguinte_logo), sem esperar a volta do agendador do robô, com que o celular ficava até 15 min
    parado na página do curso (pedido do Rafael, 29/11/2026). Com qualquer outro fim, a vez espera a volta de sempre.
    Antes, a Saúde do Vídeo do dia com o robô pausado pelo curso (saude_do_dia_no_curso, P348 2).
    """
    try:
        await saude_do_dia_no_curso()
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A Saúde do dia no curso não saiu: {type(e).__name__}")
    if not cursos_robo.vez_seguinte_logo():
        return False
    try:
        return await ligar_a_noite_do_curso()
    except Exception as e:
        logger.warning(f"⚠️ [Curso] A vez seguinte da gravação não ligou: {type(e).__name__}")
        return False


# A Saúde do Vídeo do dia com o robô pausado pelo curso (P348 2, 30/11/2026: DECISOES.md, Shopee Vídeo): de manhã, o
# vigia de 1 min pede o celular à vez do curso entre uma aula e outra; parada a vez (nenhuma aula é cortada), o robô lê
# só a Saúde numa rodada própria, e a vez seguinte liga logo depois. A tarefa da leitura fica guardada aqui: o vigia não
# espera por ela.
_saude_no_curso = None
PROCESSO_DA_SAUDE_NO_CURSO = "saúde do dia no curso"


async def saude_do_dia_no_curso(agora=None):
    """
    Com a Saúde do dia pendente no curso (robo.saude_no_curso_pendente), pede o celular à vez que grava, que para antes
    da aula seguinte; com a vez parada, a leitura sai numa rodada do robô, e a vez seguinte liga depois dela. Sem a
    leitura pendente, o pedido que sobrou sai. True quando a leitura saiu agora.
    """
    global _saude_no_curso
    if _saude_no_curso is not None and not _saude_no_curso.done():
        return False
    if not robo.saude_no_curso_pendente(ler_config(), agora):
        if cursos_robo.pedido_entre_as_aulas() and not cursos_robo.pedido_do_explorar(agora):
            cursos_robo.soltar_o_pedido_entre_as_aulas()
        return False
    if cursos_robo.pedido_do_explorar(agora):
        # O Claude está com o celular ou na vez dele: a Saúde vem na folga seguinte.
        return False
    novo = not cursos_robo.pedido_entre_as_aulas()
    cursos_robo.pedir_entre_as_aulas(agora)
    if await _comando("systemctl", "is-active", "--quiet", UNIDADE_DO_CURSO) == 0:
        # A vez grava: a aula da vez acaba inteira, e a vez para antes da seguinte.
        if novo:
            registro_processos.registrar("shopee_video", PROCESSO_DA_SAUDE_NO_CURSO, "pedida entre as aulas",
                                         ok=None, agora=agora)
        return False
    if robo_ocupado():
        return False
    robo.anotar_a_saude_no_curso(agora)
    _saude_no_curso = asyncio.create_task(_ler_a_saude_e_voltar_ao_curso())
    return True


async def _ler_a_saude_e_voltar_ao_curso():
    """A rodada que lê só a Saúde (--saude-no-curso); depois, o celular volta ao curso, e a vez seguinte liga."""
    antes = robo.ler_estado().get("saude_lida_em") or ""
    try:
        await rodar_robo("--saude-no-curso")
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A rodada da Saúde do dia no curso falhou: {type(e).__name__}")
    finally:
        # O pedido do explorar do Claude, feito na mesma folga, fica até ele acabar.
        do_explorar = cursos_robo.pedido_do_explorar()
        if not do_explorar:
            cursos_robo.soltar_o_pedido_entre_as_aulas()
    lida = (robo.ler_estado().get("saude_lida_em") or "") > antes
    if do_explorar and not lida:
        # Ele pegou o celular antes: a leitura vem na folga seguinte, sem esperar a hora da que falhou.
        robo.soltar_a_saude_no_curso()
        registro_processos.registrar("shopee_video", PROCESSO_DA_SAUDE_NO_CURSO, "o celular com o explorar", ok=None)
        return
    registro_processos.registrar("shopee_video", PROCESSO_DA_SAUDE_NO_CURSO, "lida" if lida else "não lida",
                                 ok=lida)
    try:
        await ligar_a_noite_do_curso()
    except Exception as e:
        logger.warning(f"⚠️ [Curso] A vez seguinte da gravação não ligou: {type(e).__name__}")


async def ligar_o_ajudante_do_curso():
    """
    Com a gravação parada, as gravações que sobraram (a vez que acabou antes de o ajudante lê-las) ganham o ajudante
    na unidade dele (cursos_robo.ligar_o_ajudante). Durante a vez, a própria gravação o liga a cada aula.
    """
    if not cursos_robo.gravacoes_esperando():
        return False
    if await _comando("systemctl", "is-active", "--quiet", UNIDADE_DO_CURSO) == 0:
        return False
    return await asyncio.to_thread(cursos_robo.ligar_o_ajudante)


async def rodar_robo(*argumentos):
    """
    Uma rodada do robô automático num processo à parte: ele passa minutos tocando no
    celular, e a IA dele não pode dividir a conexão com a do bot. O resultado vai para
    o log; o que importa ao Rafael o próprio robô manda no privado.
    """
    async with _rodada:
        if await _rodar_fora_do_bot(argumentos):
            return
        processo = await asyncio.create_subprocess_exec(sys.executable, ROBO, *argumentos,
                                                        cwd=os.path.dirname(ROBO))
        try:
            await asyncio.wait_for(processo.wait(), robo.MAXIMO_DA_RODADA)
        except asyncio.TimeoutError:
            processo.kill()
            logger.warning("⚠️ [Robô Shopee Vídeo] A rodada passou de 30 min e foi interrompida.")


# O curso o dia todo (P332 1, 28/11/2026): o robô pausa pelo curso, o assistente manda os vídeos, e, terminado o curso,
# o robô pausado por ele volta sozinho. Os avisos vão uma vez ao privado do Rafael.
AVISO_DA_PAUSA_DO_CURSO = ("⏸️ <b>Robô da Shopee Vídeo pausado pelo curso.</b>\n\nO celular fica só no curso, o dia todo, "
                           "até ele acabar (P332 1). Enquanto isso, o modo assistente manda os vídeos aqui para você "
                           "postar à mão (se ele estiver pausado, ligue em <b>Modo Assistente 📲</b>). No fim do curso, o "
                           "robô volta sozinho.")
AVISO_DA_VOLTA_DO_CURSO = ("▶️ <b>Curso terminado.</b> O robô da Shopee Vídeo voltou ao normal, como antes do curso. A 1ª coisa que "
                           "ele faz é conferir se a Shopee mudou alguma tela nesse tempo, sem postar nada.")
# Os cursos acabam em 28/12/2026 com a conta suspensa até 02/01: o robô volta, mas o Postar vídeo está fechado, e o treino das
# telas passa por ele (robo.adiar_treino_da_suspensao). DECISOES.md, Shopee Vídeo.
AVISO_DA_VOLTA_NA_SUSPENSAO = ("▶️ <b>Curso terminado.</b> O robô da Shopee Vídeo voltou. A sua conta está suspensa pela Shopee até "
                               "<b>{quando}</b>: até lá, ele não prepara nem posta vídeo, só responde os comentários, lê a Saúde do "
                               "Vídeo e cuida do Perfil e da vitrine. Quando a conta voltar, a 1ª coisa que ele faz é conferir se a "
                               "Shopee mudou alguma tela nesse tempo, e depois os vídeos voltam.")


CURSO_TERMINADO = "<b>Curso terminado.</b>"
# O celular acabou de gravar tudo, e o Claude ainda vê as aulas que estão no servidor (cursos_robo.aulas_acabaram).
AULAS_GRAVADAS = "<b>As aulas dos cursos estão todas gravadas.</b>"


def pausa_no_meio_do_curso(config):
    """
    A pausa do Rafael (sem motivo) feita no meio do curso o dia todo: ele retomou o robô depois de o curso começar
    (robo_retomado_em depois de pausado_pelo_curso_em) e pausou de novo. Ela vale como a do curso: o robô volta
    sozinho quando o curso termina. Pedido do Rafael (07/12/2026): DECISOES.md, Shopee Vídeo.
    """
    comeco = config.get("pausado_pelo_curso_em") or ""
    return (cursos_robo.curso_o_dia_todo() and bool(config["robo_pausado"]) and not config.get("robo_pausa_motivo")
            and bool(comeco) and (config.get("robo_retomado_em") or "") > comeco)


def pausa_do_curso(agora=None):
    """
    O robô pausado pelo curso o dia todo (cursos_robo.MOTIVO_DA_PAUSA) uma vez, quando ele começa, e de volta, sozinho,
    quando ele termina. A pausa fica anotada (pausado_pelo_curso_em): retomado pelo Rafael no meio do curso, o robô não é
    pausado de novo; e a pausa dele de antes do curso, ou a de sem o celular, não é desfeita no fim. A pausa que o
    Rafael faz no meio do curso, depois de retomar o robô nele, vale como a do curso e volta sozinha no fim
    (pausa_no_meio_do_curso; pedido dele, 07/12/2026). Devolve o aviso ao Rafael ("" sem mudança).
    """
    config = ler_config()
    momento = (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")
    if pausa_no_meio_do_curso(config):
        alterar_config(robo_pausa_motivo=cursos_robo.MOTIVO_DA_PAUSA)
        config = ler_config()
    if cursos_robo.curso_o_dia_todo() and not config.get("pausado_pelo_curso_em"):
        if config["robo_pausado"]:
            alterar_config(pausado_pelo_curso_em=momento)
            return ""
        alterar_config(robo_pausado=True, robo_pausa_motivo=cursos_robo.MOTIVO_DA_PAUSA, pausado_pelo_curso_em=momento)
        logger.info("⏸️ [Robô Shopee Vídeo] Pausado pelo curso o dia todo (P332 1).")
        return AVISO_DA_PAUSA_DO_CURSO
    if not cursos_robo.curso_o_dia_todo() and config.get("pausado_pelo_curso_em"):
        if not (config["robo_pausado"] and config.get("robo_pausa_motivo") == cursos_robo.MOTIVO_DA_PAUSA):
            alterar_config(pausado_pelo_curso_em="")
            return ""
        alterar_config(robo_pausado=False, robo_pausa_motivo="", pausado_pelo_curso_em="", robo_retomado_em=momento)
        robo.treinar_na_volta()
        logger.info("▶️ [Robô Shopee Vídeo] O curso terminou: o robô voltou.")
        aviso = (AVISO_DA_VOLTA_NA_SUSPENSAO.format(quando=robo.quando_acaba(robo.suspenso_ate(config))) if robo.suspensa(config, agora)
                 else AVISO_DA_VOLTA_DO_CURSO)
        return aviso.replace(CURSO_TERMINADO, AULAS_GRAVADAS) if cursos_robo.CURSO_EM_ANDAMENTO else aviso
    return ""


async def verificar_robo():
    """
    Volta do agendador: uma rodada do robô, se ele está ativo e dentro do Horário do Robô
    (também com a conta suspensa: o robô sabe o que pode fazer nela). Acabada a suspensão
    da conta pela Shopee, avisa no privado que os dois voltaram.
    """
    aviso = robo.fim_da_suspensao()
    if aviso:
        logger.info("✅ [Robô Shopee Vídeo] A suspensão da conta acabou.")
        try:
            await bot_instance.send_message(ADMIN_ID, aviso)
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] Aviso do fim da suspensão não saiu: {type(e).__name__}")
    # A gravação do curso de madrugada liga sozinha fora do Horário do Robô; o robô tem a preferência no celular (pedido
    # do Rafael, 22/11/2026: DECISOES.md, Trabalho com o Claude).
    aviso = pausa_do_curso()
    if aviso:
        try:
            await bot_instance.send_message(ADMIN_ID, aviso, parse_mode="HTML")
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] Aviso da pausa pelo curso não saiu: {type(e).__name__}")
    try:
        await ligar_o_ajudante_do_curso()
    except Exception as e:
        logger.warning(f"⚠️ [Curso] O ajudante das gravações não ligou: {type(e).__name__}")
    try:
        await ligar_a_noite_do_curso()
    except Exception as e:
        logger.warning(f"⚠️ [Curso] A gravação da madrugada não ligou: {type(e).__name__}")
    config = ler_config()
    if not robo_ocupado() and robo.pedidos_de_agora():
        # O pedido do Fazer Agora ⏩ que ainda espera vale mesmo pausado ou fora do horário (P162 1).
        await rodar_robo("--fazer")
        return
    if robo_ocupado():
        # Na hora do descurtir, a rodada que não sai fica no registro com o porquê (o checkup
        # explica a limpeza que não rodou na hora).
        robo.anotar_rodada_sem_limpeza("a rodada anterior ainda no celular" if _rodada.locked()
                                       else "o celular com outro processo (o explorar ou uma rodada de antes "
                                            "do reinício do bot)")
        return
    if config["robo_pausado"]:
        # Pausado pelo Rafael, os horários de rascunho que passam são pulados, como no
        # assistente. Pausado sozinho, sem o celular, eles ficam: na volta contam como um só.
        # Escolha do Rafael (P16): DECISOES.md, Shopee Vídeo.
        sem_celular = config.get("robo_pausa_motivo") == robo.MOTIVO_DA_DESCONEXAO
        if not sem_celular:
            robo.consumir_horarios(config, pular=True)
            if cursos_robo.curso_o_dia_todo():
                # O curso usa o celular com a Postagem pausada: sem ele, o CELULAR DESCONECTADO de hora em hora, e o
                # CELULAR DE VOLTA (pedido do Rafael, 07/12/2026: DECISOES.md, Shopee Vídeo).
                try:
                    await asyncio.to_thread(robo.lembrar_celular_no_curso)
                except Exception as e:
                    logger.warning(f"⚠️ [Robô Shopee Vídeo] Alerta do celular no curso não saiu: {type(e).__name__}")
        else:
            # Sem o celular: o CELULAR DESCONECTADO de hora em hora, ou o CELULAR DE VOLTA quando o
            # servidor acha o celular de novo (P205 1: DECISOES.md, Shopee Vídeo).
            try:
                await asyncio.to_thread(robo.lembrar_celular_desconectado)
            except Exception as e:
                logger.warning(f"⚠️ [Robô Shopee Vídeo] Alerta do celular desconectado não saiu: {type(e).__name__}")
        # Pausado, a limpeza das 4h não roda: o registro diz o porquê ao checkup.
        robo.anotar_limpeza_sem_celular(resultado="celular fora (robô pausado)" if sem_celular else "robô pausado")
        return
    if robo.suspensa(config):
        # Na suspensão os horários de rascunho também são pulados, mas a rodada segue: o robô
        # só não prepara, não posta e não treina; a limpeza dos favoritos, apagar o recusado,
        # as respostas, o feed e a Saúde do Vídeo continuam. Pedido do Rafael: DECISOES.md.
        robo.consumir_horarios(config, pular=True)
    if robo.no_horario(config):
        await rodar_robo("--rodada")


# O resumo do dia do robô automático no privado (escolha do Rafael, 23/10/2026): o que ele
# fez nas últimas 24 h e onde parou. Sem nenhuma tentativa, não manda nada.
HORA_DO_RESUMO = 22


@registro_processos.anotar("shopee_video", "resumo das 22h")
async def mandar_resumo_do_robo():
    texto = robo.texto_resumo()
    if not texto:
        return
    try:
        await bot_instance.send_message(ADMIN_ID, texto, parse_mode="HTML")
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Resumo do dia não saiu: {type(e).__name__}")


def _admin(message):
    return message.from_user is not None and message.from_user.id == ADMIN_ID


# --- Apelação das punições (apelacoes_shopee_video.py) ---

BOTAO_SAUDE = "Saúde da Shopee Vídeo 🩺"
BOTAO_GERAR_APELACAO = "Gerar Apelação ⚖️"


async def lembrar_apelacoes():
    """
    Volta do agendador: o aviso de cada punição nova sem recurso e o lembrete de hora em
    hora, a qualquer hora, até o Rafael tocar em Já recorri ou Não vou recorrer, ou até a
    leitura da Saúde achar o recurso já no app (limpar_os_resolvidos).
    Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    """
    await limpar_os_resolvidos()

    async def enviar(texto, p):
        mensagem = await bot_instance.send_message(ADMIN_ID, texto, parse_mode="HTML",
                                                   reply_markup=apelacoes.botoes(p), disable_web_page_preview=True)
        # O id volta para apagar este lembrete quando o Rafael tocar num dos botões.
        return mensagem.message_id
    enviados = await apelacoes.lembrar(enviar)
    if enviados:
        logger.info(f"⚖️ [Apelação Shopee Vídeo] {enviados} aviso(s) de punição no privado.")
        registro_processos.registrar("shopee_video", "aviso de punição para recorrer", "enviado", str(enviados),
                                     ok=True)


LEMBRETE_RESOLVIDO = "✅ Punição resolvida: este lembrete não vale mais."
RECURSO_JA_NO_APP = ("✅ O recurso do vídeo <b>{titulo}</b> já está na Shopee ({status}). Você não precisa fazer nada: apaguei daqui os "
                     "avisos que pediam para recorrer, e eu te conto quando sair o resultado.")


# O Postei ✅ dos vídeos do modo assistente (assistente_shopee_video.botoes_da_postagem). Escolha do Rafael
# (05/11, P156 1): DECISOES.md, Shopee Vídeo.
PROCESSO_DO_POSTEI = "assistente: postei"
RESPOSTAS_DO_POSTEI = {
    (assistente.MARCADO, True): ("✅ Anotado: você postou este vídeo. Ele saiu enquanto o robô estava sem o celular, "
                                 "então conta no plano de hoje do robô: na volta, ele prepara só o que falta para "
                                 "fechar o dia."),
    (assistente.MARCADO, False): "✅ Anotado: você postou este vídeo.",
}


@router.callback_query(F.data.startswith(assistente.CALLBACK_POSTEI))
async def postei_no_assistente(callback: types.CallbackQuery):
    """Postei ✅ num vídeo do assistente: fica anotado, e o que cobriu o robô sem o celular fecha um horário dele."""
    if callback.from_user is None or callback.from_user.id != ADMIN_ID:
        return
    chave = callback.data[len(assistente.CALLBACK_POSTEI):]
    resultado, cobrindo = assistente.marcar_postado(chave)
    if resultado == assistente.MARCADO:
        registro_processos.registrar("shopee_video", PROCESSO_DO_POSTEI, "marcado",
                                     "cobrindo o robô sem o celular" if cobrindo else "", ok=True)
    resposta = RESPOSTAS_DO_POSTEI.get((resultado, cobrindo)) or (
        "Este vídeo já estava marcado como postado." if resultado == assistente.JA_MARCADO
        else "Não achei este vídeo entre os que o assistente mandou.")
    await callback.answer(resposta[:200])
    try:
        await callback.message.edit_reply_markup(
            reply_markup=assistente.sem_o_postei(getattr(callback.message, "reply_markup", None)))
    except Exception:
        pass
    if resultado == assistente.MARCADO:
        await callback.message.answer(resposta)


# O Mandar outro ⏭️ dos mesmos vídeos (assistente_shopee_video.trocar).
PROCESSO_DO_OUTRO = "assistente: mandar outro"


@router.callback_query(F.data.startswith(assistente.CALLBACK_OUTRO))
async def outro_no_assistente(callback: types.CallbackQuery):
    """Mandar outro ⏭️ num vídeo do assistente: ele fica de lado, e outro é preparado na hora, como no Enviar 1 Agora 📤."""
    if callback.from_user is None or callback.from_user.id != ADMIN_ID:
        return
    if _envio.locked():
        await callback.answer("Já estou preparando uma postagem. Ela chega em instantes.")
        return
    if not assistente.trocar(callback.data[len(assistente.CALLBACK_OUTRO):]):
        await callback.answer("Este vídeo já foi trocado ou marcado como postado.")
        return
    registro_processos.registrar("shopee_video", PROCESSO_DO_OUTRO, "trocado", ok=True)
    await callback.answer("Preparando outro vídeo.")
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    await callback.message.answer("⏭️ Este vídeo ficou de lado. Preparando outro, já editado (de 2 a 4 min).")
    resultado = await enviar_um(ler_config()["fonte"], na_hora=True)
    if resultado != assistente.MANDADO_NO_PRIVADO:
        await callback.message.answer(f"⚠️ Não mandei: {resultado}.")


@router.callback_query(F.data.startswith((apelacoes.CALLBACK_RECORRI, apelacoes.CALLBACK_NAO_VAI)))
async def decisao_da_apelacao(callback: types.CallbackQuery):
    """Já recorri ou Não vou recorrer: o lembrete daquela punição para."""
    if callback.from_user is None or callback.from_user.id != ADMIN_ID:
        return
    recorri = callback.data.startswith(apelacoes.CALLBACK_RECORRI)
    ident = callback.data.split(":", 1)[1]
    mudou = ident.isdigit() and apelacoes.marcar(int(ident), apelacoes.RECORRIDA if recorri else apelacoes.NAO_VAI)
    resposta = ("✅ Anotado: você recorreu. Parei de lembrar desta punição, e o robô olha a Saúde do Vídeo de "
                "hora em hora (no Horário do Robô) até sair o resultado do recurso; quando sair, eu aviso aqui."
                if recorri
                else "🚫 Anotado: você não vai recorrer. Parei de lembrar desta punição.")
    await callback.answer(resposta if mudou else "Esta punição já estava resolvida.")
    # O vídeo marcado como Produto Irrelevante pode ser apagado já (P185 1): o robô o apaga na leitura seguinte da
    # Saúde, conferindo o título, também o que ele não postou (P351 1); sem o título na punição, o Rafael
    # (DECISOES.md, Shopee Vídeo). Só na mensagem: o aviso do toque cabe 200 caracteres.
    punicao = apelacoes.pegar(int(ident)) if mudou and not recorri else None
    apagar = apelacoes.pedido_para_apagar(punicao) if punicao else ""
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass
    if ident.isdigit():
        await limpar_lembretes(int(ident), getattr(callback.message, "message_id", None))
    if mudou:
        await callback.message.answer(resposta + (f"\n\n{apagar}" if apagar else ""))


async def limpar_os_resolvidos():
    """
    A leitura da Saúde achou o recurso já no app (ou o resultado dele): os avisos que pediam para recorrer saem do privado, e uma
    linha diz que não falta nada. Em 26/12/2026, o robô mandou o recurso sem ver a confirmação, e o Rafael foi lembrado de recorrer
    com ele já "Em andamento". Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
    """
    for p in apelacoes.resolvidas_com_avisos():
        await limpar_lembretes(p["id"], None)
        if p["situacao"] != apelacoes.RECORRIDA:
            continue                    # o resultado do recurso já tem o aviso dele
        titulo = html_escape((p["titulo"] or "").split("#")[0][:60].strip(" .")) or "marcado com a punição"
        try:
            await bot_instance.send_message(ADMIN_ID, RECURSO_JA_NO_APP.format(titulo=titulo, status=html_escape(p["status_app"] or "")),
                                            parse_mode="HTML")
        except Exception as e:
            logger.warning(f"⚠️ [Apelação Shopee Vídeo] O aviso do recurso já no app não saiu: {type(e).__name__}")


async def limpar_lembretes(ident, tocada):
    """
    Tocou num dos botões: os outros avisos e lembretes da punição saem do privado, e fica
    só a mensagem tocada, sem os botões, e a confirmação. O Telegram só deixa apagar até
    48 h depois do envio: o mais velho fica com o texto trocado (e sem os botões).
    Escolha do Rafael (24/10, P7): DECISOES.md, Shopee Vídeo.
    """
    for mensagem in apelacoes.mensagens_de(ident):
        if mensagem == tocada:
            continue
        try:
            await bot_instance.delete_message(ADMIN_ID, mensagem)
        except Exception:
            try:
                await bot_instance.edit_message_text(text=LEMBRETE_RESOLVIDO, chat_id=ADMIN_ID, message_id=mensagem)
            except Exception:
                pass
    apelacoes.guardar_mensagens(ident, [])


def teclado_saude():
    return montar_teclado([[KeyboardButton(text=BOTAO_GERAR_APELACAO)],
                           [KeyboardButton(text="Relatório Geral 📊"), KeyboardButton(text="Voltar ao Início 🔙")]])


@router.message(F.text == BOTAO_SAUDE, StateFilter("*"))
async def saude_handler(message: types.Message, state: FSMContext):
    """
    Relatório Geral 📊 → Saúde da Shopee Vídeo 🩺 (ideia do Rafael, 23/10/2026): a
    suspensão, os pontos de penalidade e as punições, como o robô leu no Motorola.
    """
    if not _admin(message): return
    await state.clear()
    await message.answer(apelacoes.texto_saude(ler_config(), robo.ler_estado()), parse_mode="HTML",
                         reply_markup=teclado_saude())


@router.message(F.text == BOTAO_GERAR_APELACAO, StateFilter("*"))
async def gerar_apelacao_handler(message: types.Message, state: FSMContext):
    """O robô lê a Saúde do Vídeo na hora, mesmo pausado, e manda o texto de cada punição nova sem recurso."""
    if not _admin(message): return
    if robo_ocupado():
        await message.answer("⏳ O robô está no meio de uma rodada no celular. Tente de novo em alguns minutos.")
        return
    logger.info("⚖️ Shopee Vídeo: Gerar Apelação.")
    await message.answer("⚖️ O robô vai olhar a Saúde do Vídeo no Motorola agora. Em uns 3 a 5 min chega aqui o "
                         "resumo e, para cada punição nova sem recurso, o texto pronto para copiar.")
    asyncio.create_task(rodar_robo("--saude"))


class ShopeeVideoFluxo(StatesGroup):
    menu = State()
    menu_robo = State()
    menu_assistente = State()
    aguardando_tipo_faixa = State()
    aguardando_faixa = State()
    aguardando_confirmacao_faixa = State()
    aguardando_janela = State()
    aguardando_confirmacao_janela = State()
    aguardando_confirmacao_pausa = State()
    aguardando_fonte = State()
    aguardando_tipo_faixa_robo = State()
    aguardando_faixa_robo = State()
    aguardando_confirmacao_faixa_robo = State()
    aguardando_janela_robo = State()
    aguardando_confirmacao_janela_robo = State()
    aguardando_confirmacao_pausa_robo = State()
    fazer_agora = State()
    preparar_de_onde = State()
    rascunho = State()
    aguardando_confirmacao_recusa = State()
    aguardando_produtos_a_tirar = State()
    editando_rascunho = State()
    celular = State()
    aguardando_escolha_celular = State()
    aguardando_pareamento = State()
    aguardando_porta = State()
    aguardando_filtro_video_ia = State()
    aguardando_confirmacao_aprovacao = State()
    comentarios = State()
    aguardando_comentarios = State()
    aguardando_confirmacao_comentarios = State()
    aguardando_produto_do_video = State()       # Vídeo de um Produto 🎬 (painel_video_do_produto)
    aguardando_foto_do_video = State()
    escolhendo_os_nao_postados = State()       # Não Postados 📼 (painel_nao_postados)


# --- Configuração ---

BOTAO_FAIXA = "Faixa 🎲"
BOTAO_FIXO = "Fixo 📌"


def ler_config():
    """A configuração do robô, com os valores padrão no que faltar."""
    return {**PADRAO, **db.ler_config(CHAVE_CONFIG, {})}


def alterar_config(**mudancas):
    """Grava só as chaves mudadas, sem apagar o que o motor tiver gravado na mesma chave."""
    def alterar(dados):
        dados.update(mudancas)
    db.atualizar_config(CHAVE_CONFIG, alterar)


def interpretar_faixa(texto):
    """"6" (fixo) ou "5-10" (faixa) → (piso, topo); None se não serve."""
    casou = re.match(r"^(\d{1,3})(?:\s*-\s*(\d{1,3}))?$", (texto or "").strip())
    if not casou:
        return None
    piso = int(casou.group(1))
    topo = int(casou.group(2)) if casou.group(2) else piso
    if piso < 1 or topo < piso or topo > MAXIMO_POR_DIA:
        return None
    return piso, topo


def interpretar_janela(texto):
    """"13-22" ou "Dia Todo" → (inicio, fim) em horas; None se não serve."""
    texto = (texto or "").strip()
    if texto == "Dia Todo (24h) 🕛" or texto.lower() == "dia todo":
        return 0, 24
    casou = re.match(r"^(\d{1,2})\s*-\s*(\d{1,2})$", texto)
    if not casou:
        return None
    inicio, fim = map(int, casou.groups())
    if not 0 <= inicio < fim <= 24:
        return None
    return inicio, fim


# Rascunhos por Dia (robô) e Vídeos por Dia (assistente): primeiro o Rafael toca em Faixa
# ou Fixo, depois digita. Decisão do Rafael: DECISOES.md, Shopee Vídeo. Os exemplos são os
# de agora (exemplos.py); "faixa" e "fixo" aqui são só os de quem nunca mandou.
FAIXA_DO_ROBO = {"coisa": "rascunhos", "faixa": "1-3", "fixo": "2", "nome": "shopee_video_robo",
                 "chaves": ("robo_limite_min", "robo_limite_max")}
FAIXA_DO_ASSISTENTE = {"coisa": "vídeos", "faixa": "5-10", "fixo": "6", "nome": "shopee_video_assistente",
                       "chaves": ("limite_min", "limite_max")}


def com_exemplos_de_agora(jeito, config=None):
    """O jeito da pergunta com a faixa e o fixo de agora (ou os últimos que o Rafael mandou)."""
    config = config or ler_config()
    cota = tuple(config[chave] for chave in jeito["chaves"])
    faixa, fixo = exemplos.faixa_e_fixo(jeito["nome"], cota, jeito["faixa"], jeito["fixo"])
    return {**jeito, "faixa": faixa, "fixo": fixo}


def exemplo_do_horario(config, do_robo):
    """O "início-fim" de agora; em Dia Todo, o último que o Rafael mandou."""
    if do_robo:
        return exemplos.janela("shopee_video_robo", config["robo_inicio"], config["robo_fim"], "9-21")
    return exemplos.janela("shopee_video_assistente", config["inicio"], config["fim"], "13-22")


def texto_faixa_ou_fixo(pergunta, jeito, piso, topo, maximo):
    piso_ex, topo_ex = jeito["faixa"].split("-")
    return (f"{pergunta}\n\n"
            f"• <b>{BOTAO_FAIXA}</b>: você manda o mínimo e o máximo (ex.: <code>{jeito['faixa']}</code>), "
            f"e cada dia sorteia um número entre {piso_ex} e {topo_ex}\n"
            f"• <b>{BOTAO_FIXO}</b>: você manda um número (ex.: <code>{jeito['fixo']}</code>), "
            f"e são sempre {jeito['fixo']} por dia\n\n"
            f"<i>Hoje está em {rotulo_faixa(piso, topo)}. Máximo de {maximo} por dia. A faixa existe para a "
            "quantidade não ser sempre igual, que é o que denuncia robô.</i>")


def texto_pedir_numeros(tipo, jeito):
    if tipo == "faixa":
        return f"🎲 Envie o <b>mínimo e o máximo</b>, com um traço. Ex.: <code>{jeito['faixa']}</code>."
    return f"📌 Envie <b>quantos {jeito['coisa']} por dia</b>. Ex.: <code>{jeito['fixo']}</code>."


def ler_faixa_escolhida(texto, tipo, jeito, maximo):
    """
    (piso, topo) do que o Rafael digitou depois de tocar em Faixa (o máximo maior que o
    mínimo) ou em Fixo (um número só); sem tocar em nenhum, vale um ou outro. Devolve
    ((piso, topo), None) ou (None, o aviso).
    """
    faixa = interpretar_faixa(texto)
    if not faixa or faixa[1] > maximo:
        if tipo == "faixa":
            return None, f"⚠️ Envie dois números com um traço, de 1 a {maximo} (ex.: <code>{jeito['faixa']}</code>)."
        if tipo == "fixo":
            return None, f"⚠️ Envie um número de 1 a {maximo} (ex.: <code>{jeito['fixo']}</code>)."
        return None, (f"⚠️ Toque em {BOTAO_FAIXA} ou {BOTAO_FIXO}, ou envie um número "
                      f"(<code>{jeito['fixo']}</code>) ou uma faixa (<code>{jeito['faixa']}</code>), de 1 a {maximo}.")
    piso, topo = faixa
    if tipo == "faixa" and topo == piso:
        return None, (f"⚠️ Na faixa, o máximo tem de ser maior que o mínimo (ex.: <code>{jeito['faixa']}</code>). "
                      f"Para o mesmo número todo dia, toque em Cancelar e escolha {BOTAO_FIXO}.")
    if tipo == "fixo" and topo != piso:
        return None, (f"⚠️ No fixo, envie um número só (ex.: <code>{jeito['fixo']}</code>). "
                      f"Para sortear entre dois números, toque em Cancelar e escolha {BOTAO_FAIXA}.")
    return faixa, None


def rotulo_faixa(piso, topo):
    return f"{piso} a {topo}" if topo > piso else f"{piso} (fixo)"


def rotulo_janela(inicio, fim):
    return "o dia todo (24h)" if (inicio, fim) == (0, 24) else f"das {inicio}h às {fim}h"


def nota_do_curso(config):
    """
    Enquanto o curso não termina, o Horário do Robô que vale, sem a madrugada, que é do curso (P296 1); no curso o dia
    todo, o robô pausado por ele (P332 1).
    """
    if cursos_robo.curso_o_dia_todo():
        return " (até o curso acabar, o celular fica só nele, o dia todo, e o robô fica pausado: P332 1)"
    inicio, fim = cursos_robo.horario_do_robo(config["robo_inicio"], config["robo_fim"])
    if (inicio, fim) == (int(config["robo_inicio"]), int(config["robo_fim"])):
        return ""
    return f" (até o curso acabar, {rotulo_janela(inicio, fim)}: antes, o celular grava as aulas)"


def plano_de_hoje(chave, agora=None):
    """Os horários do plano de hoje guardado na chave (o do robô ou o do assistente); None sem o de hoje."""
    plano = db.ler_config(chave, {}) or {}
    if plano.get("data") != (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d"):
        return None
    return plano.get("horarios") or []


def videos_hoje(config, agora=None):
    """
    Quantos vídeos o assistente manda hoje: os do plano de hoje, que ele segue o dia inteiro; sem o
    plano ainda, o sorteio na faixa, com o teto pelos pontos de penalidade quando ele vale (P145).
    """
    horarios = plano_de_hoje(assistente.CHAVE_DIA, agora)
    if horarios is None:
        return assistente.quantos_hoje(config, (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d"))
    return len(horarios)


def replanejar_hoje():
    """
    Os Rascunhos por Dia ou o Horário do Robô mudaram: o plano de hoje do robô é refeito na hora com o
    que vale agora, e o que já saiu hoje entra na conta. Devolve a frase da resposta, com o número do
    dia, quantos já saíram, quantos faltam e a hora do próximo. Escolhas do Rafael (06/11, P157 1 e o
    pedido de logo depois): DECISOES.md, Shopee Vídeo.
    """
    refeito = robo.replanejar_hoje(ler_config())["refeito"]
    partes = [f"O plano de hoje foi refeito: <b>{refeito['no_dia']}</b> rascunho(s) no dia"]
    if refeito["saidos"]:
        partes.append(f"já saíram <b>{refeito['saidos']}</b> hoje")
    if refeito["faltam"]:
        proximo = f"às <b>{refeito['proximo']}</b>" if refeito["proximo"] else "na próxima rodada"
        partes.append(f"falta(m) <b>{refeito['faltam']}</b>, o próximo {proximo}")
    elif refeito["saidos"]:
        partes.append("nenhum a mais hoje")
    if refeito["de_fora"]:
        partes.append(f"<b>{refeito['de_fora']}</b> não cabe(m) mais hoje (1 h em média entre um e outro)")
    return " " + "; ".join(partes) + "."


def linha_do_plano(no_plano, pela_faixa, coisa):
    """
    O plano do dia é feito à meia-noite. A faixa e o Horário do Robô mudados o refazem na hora (P157 1), e os pontos de
    penalidade que mudam de degrau também (P145); no resto (os Vídeos por Dia do assistente), o número de hoje continua o
    do plano, e a linha diz isso ("" quando são o mesmo).
    """
    if no_plano == pela_faixa:
        return ""
    return (f"ℹ️ O plano de hoje foi feito antes da última mudança, com <b>{no_plano}</b> {coisa}; "
            "a mudança vale a partir de amanhã.\n")


def linha_dos_pontos(piso, topo, agora=None):
    """
    A linha do porquê da faixa menor pelos pontos de penalidade (P145), com a faixa que fica a partir
    da do painel (piso e topo), ou "" de 0 a 3 pontos.
    """
    rotulo = apelacoes.rotulo_dos_pontos(apelacoes.pontos_de_agora(robo.ler_estado(), agora), agora, piso, topo)
    return f"{rotulo}\n" if rotulo else ""


def rascunhos_hoje(config, agora=None):
    """
    Quantos rascunhos o robô faz hoje: os do plano de hoje, sem os horários a mais no lugar dos recusados
    (P235 1: o recusado não vai ao ar, e o número do dia continua o do plano); sem o plano ainda, o sorteio
    de hoje.
    """
    horarios = plano_de_hoje(robo.CHAVE_DIA, agora)
    if horarios is None:
        return robo.quantos_hoje(config, (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d"))
    return len(horarios) - len(robo.no_lugar_de_recusados(agora))


# --- Painel ---

BOTAO_CELULAR = "Celular do Robô 📱"
BOTAO_PAREAR = "Parear Celular 🔗"
BOTAO_PAREAR_QR = "Parear por QR 📷"
BOTAO_RECONECTAR = "Reconectar Celular 🔄"
BOTAO_VOLTAR = "Voltar à Shopee Vídeo 🔙"
BOTAO_PASSO_A_PASSO = "Passo a Passo 📖"
BOTAO_TELA = "Ver Tela do Celular 🖥️"

BOTAO_RASCUNHOS = "Rascunhos do Robô 📝"
# Os aprovados que esperam a hora de ir ao ar, com o Postar Agora 🚀, num botão à parte dos que
# esperam a aprovação. Pedido do Rafael (vídeo de 07/11, 00:59): DECISOES.md, Shopee Vídeo.
BOTAO_APROVADOS = "Aprovados para Postar ⏳"
BOTAO_FAIXA_ROBO = "Rascunhos por Dia 📦"
BOTAO_HORARIO_ROBO = "Horário do Robô 🕗"
# O Horário das Interações saiu do painel (P161 1), mas o botão ainda pode estar no teclado do Rafael.
BOTAO_ANTIGO_INTERACOES = "Horário das Interações 💬"
BOTAO_TREINO = "Testar Caminho 🧭"
BOTAO_PREPARAR = "Preparar 1 Agora ⚡"
# Depois do Preparar 1 Agora ⚡, de onde vem o vídeo, nesta ordem (pedido do Rafael, 16/11; P243): o sorteio meio a
# meio, o próximo vídeo da Fonte dos Vídeos (o "grupo", como sempre foi) e o vídeo de IA no Google Flow.
BOTAO_PREPARAR_ALEATORIO = "Aleatório 🎲"
BOTAO_PREPARAR_DO_GRUPO = "Do Grupo 📥"
BOTAO_PREPARAR_DE_IA = "De IA ✨"
ORIGEM_DO_BOTAO = {BOTAO_PREPARAR_ALEATORIO: "aleatorio", BOTAO_PREPARAR_DO_GRUPO: "fonte", BOTAO_PREPARAR_DE_IA: "ia"}
# O vídeo de IA que não acaba numa rodada (gerado e por baixar, ou pronto sem tempo para o rascunho) segue em
# tantas rodadas seguidas, chamadas na hora.
RODADAS_SEGUIDAS_DO_DE_IA = 3
BOTAO_FAZER_AGORA = "Fazer Agora ⏩"
BOTAO_HISTORICO = "Histórico do Robô 📋"
BOTAO_FILA = "Fila de Rascunhos 🗂️"
BOTAO_EDICAO = "Edição dos Vídeos ✂️"
# Dois editores, cada um com o vídeo completo e as versões (pedido do Rafael, 27/10). Os
# botões de antes ainda podem estar no teclado dele: os do Editor 1 e 3 valem como o Editor 1,
# os do 2 e 4 como o Editor 2.
BOTAO_EDITOR_1 = "Editor 1 sem Legendas 👀"
BOTAO_EDITOR_2 = "Editor 2 com Legendas ✨"
BOTOES_ANTIGOS_EDITOR_1 = ["Ver Exemplo Editor 1 👀", "Ver Exemplo da Edição 👀", "Ver Exemplo Editor 3 🔀"]
BOTOES_ANTIGOS_EDITOR_2 = ["Ver Exemplo Editor 2 ✨", "Ver Exemplo Editor 4 🎬"]
BOTAO_LIGAR_EDICAO = "Ligar Edição ✅"
BOTAO_DESLIGAR_EDICAO = "Desligar Edição ⏸️"
# A capa com chamada (P76), dentro da Edição dos Vídeos.
BOTAO_CAPA = "Capa com Chamada 🏷️"
BOTAO_EXEMPLO_DA_CAPA = "Ver Exemplo da Capa 👀"
BOTAO_LIGAR_CAPA = "Ligar Capa com Chamada ✅"
BOTAO_DESLIGAR_CAPA = "Desligar Capa com Chamada ⏸️"
BOTAO_VOLTAR_EDICAO = "Voltar à Edição 🔙"
# O Telegram recusa a mensagem com mais que isso de texto (contado sem as marcas de HTML): a tela da
# Capa com Chamada, a mais longa, tem de caber nela com a medição.
TAMANHO_DA_MENSAGEM = 4096
# Os itens do vídeo (P191 1 e P192 1), dentro da Edição dos Vídeos: o que vai por cima dos próximos vídeos
# editados. Cada botão de ligar mostra o contrário do que está valendo, como os outros do painel.
BOTAO_ITENS = "Itens do Vídeo 🧩"
BOTAO_VOLTAR_ITENS = "Voltar aos Itens 🔙"
BOTAO_MINIATURA_DIREITA = "Miniatura à Direita ➡️"
BOTAO_MINIATURA_ESQUERDA = "Miniatura à Esquerda ⬅️"
BOTAO_SEM_MINIATURA = "Sem Miniatura 🚫"
LADOS_DOS_BOTOES = {BOTAO_MINIATURA_DIREITA: edicao_video.MINIATURA_A_DIREITA,
                    BOTAO_MINIATURA_ESQUERDA: edicao_video.MINIATURA_A_ESQUERDA,
                    BOTAO_SEM_MINIATURA: edicao_video.SEM_MINIATURA}
# (chave das escolhas, nome na tela, botão de ligar, botão de desligar)
ITENS_DE_LIGAR = (("legenda", "Legenda da fala", "Ligar Legenda da Fala ✅", "Desligar Legenda da Fala ⏸️"),
                  ("setinhas", "Seta vermelha", "Ligar Seta Vermelha ✅", "Desligar Seta Vermelha ⏸️"),
                  ("moldura", "Moldura do cartão", "Ligar Moldura do Cartão ✅", "Desligar Moldura do Cartão ⏸️"))
BOTOES_DE_LIGAR = {botao: (chave, ligar) for chave, _nome, liga, desliga in ITENS_DE_LIGAR
                   for botao, ligar in ((liga, True), (desliga, False))}
# A seta é sempre vermelha (P365 1): a cor do painel vale só para a moldura do cartão.
BOTAO_COR_DO_DESTAQUE = "Cor da Moldura 🎨"
BOTOES_DAS_CORES = {"Vermelho 🔴": "vermelho", "Laranja da Shopee 🟠": "laranja", "Amarelo 🟡": "amarelo",
                    "Verde 🟢": "verde", "Azul 🔵": "azul", "Branco ⚪": "branco",
                    "Cor do Produto 🎨": edicao_video.DESTAQUE_NA_COR_DO_PRODUTO}
NOMES_DAS_CORES = {"vermelho": "vermelho (o de sempre)", "laranja": "laranja da Shopee", "amarelo": "amarelo",
                   "verde": "verde", "azul": "azul", "branco": "branco",
                   edicao_video.DESTAQUE_NA_COR_DO_PRODUTO: "a cor do produto (no produto vermelho, o vermelho)"}
NOMES_DOS_LADOS = {edicao_video.MINIATURA_A_DIREITA: "em cima à direita (a de sempre)",
                   edicao_video.MINIATURA_A_ESQUERDA: "em cima à esquerda, com os textos do alto à direita",
                   edicao_video.SEM_MINIATURA: "sem a miniatura"}
PROCESSO_DOS_ITENS = "edição do vídeo: itens do painel"
BOTAO_PRODUTOS_A_MAIS = "Produtos a Mais 🛍️"
# O processo dos produtos a mais no registro: o mesmo do robo_shopee_video (o teste confere).
PROCESSO_DOS_ESPACOS = "espaços livres: o mesmo item de outras lojas"
BOTAO_LIGAR_A_MAIS = "Ligar Produtos a Mais ✅"
BOTAO_DESLIGAR_A_MAIS = "Desligar Produtos a Mais ⏸️"
# O vídeo de IA do dia no Google Flow, que vira um dos rascunhos do dia (P232 1): ligado até o Rafael desligar.
BOTAO_VIDEO_IA = "Vídeo de IA ✨"
BOTAO_LIGAR_VIDEO_IA = "Ligar Vídeo de IA ✅"
BOTAO_DESLIGAR_VIDEO_IA = "Desligar Vídeo de IA ⏸️"
# Os números do 2º nível da escolha do produto do vídeo de IA (P252 1), um botão para cada: a chave em shopee_video,
# o nome do exemplo (exemplos.py) e o exemplo de começo.
BOTAO_VENDIDOS_VIDEO_IA = "Vendidos Mínimos 📦"
BOTAO_PRECO_VIDEO_IA = "Preço Mínimo 💲"
BOTAO_CANAIS_VIDEO_IA = "Canais do Espião 🕵️"
FILTROS_DO_PAINEL = {BOTAO_VENDIDOS_VIDEO_IA: ("video_ia_vendidos_minimos", "video_ia_vendidos", "1000"),
                     BOTAO_PRECO_VIDEO_IA: ("video_ia_preco_minimo", "video_ia_preco", "20"),
                     BOTAO_CANAIS_VIDEO_IA: ("video_ia_canais_maximos", "video_ia_canais", "2")}
# Só o nome do número no registro (o checkup é público): nunca o valor.
NOMES_DOS_FILTROS = {"video_ia_vendidos_minimos": "vendidos mínimos", "video_ia_preco_minimo": "preço mínimo",
                     "video_ia_canais_maximos": "canais do Espião"}
# O processo do vídeo de IA no registro: o mesmo do robo_shopee_video (o teste confere).
PROCESSO_DO_VIDEO_DE_IA = "vídeo de IA do dia"
# A aprovação dos rascunhos (pedido do Rafael, 18/11): ligada, o padrão, todo rascunho espera o Aprovar dele;
# desligada, o robô aprova sozinho cada rascunho novo. Desligar pede confirmação e pergunta o que fazer com os
# rascunhos que já esperam; ligar vale na hora.
BOTAO_APROVACAO = "Aprovação 👍"
# O processo da aprovação no registro: o mesmo do robo_shopee_video (o teste confere).
PROCESSO_DA_APROVACAO = "aprovação dos rascunhos"
BOTAO_LIGAR_APROVACAO = "Ligar Aprovação ✅"
BOTAO_DESLIGAR_APROVACAO = "Desligar Aprovação ⏸️"
BOTAO_DESLIGAR_E_APROVAR = "Aprovar Também os que Esperam ✅"
BOTAO_DESLIGAR_SO_NOVOS = "Só os Rascunhos Novos ⏭️"
BOTAO_CONFIRMAR_DESLIGAR = "Confirmar: Desligar Aprovação ✅"
# Quantos comentários por dia o robô faz em cada tipo (P266): a faixa de cada um, sorteada a cada dia (sem faixa, o de
# antes, interacoes.FAIXA_DE_ANTES; o 0 desliga). Escolha do Rafael (21/11/2026): DECISOES.md, Shopee Vídeo.
BOTAO_COMENTARIOS = "Comentários 💬"
BOTOES_DOS_COMENTARIOS = {"Lives 🔴": interacoes.LIVES, "Meus Vídeos Antigos 📼": interacoes.ANTIGOS,
                          "Vídeos de Outros 👥": interacoes.FEED}
NOMES_DOS_COMENTARIOS = {interacoes.LIVES: "Lives de outros criadores",
                         interacoes.ANTIGOS: "Seus vídeos antigos (dos últimos 30 dias)",
                         interacoes.FEED: "Vídeos de outros criadores (Para você)"}
# Os exemplos de quem nunca mandou a faixa do tipo: (faixa, fixo); exemplos.py mostra o de agora ou o último mandado.
EXEMPLOS_DOS_COMENTARIOS = {interacoes.LIVES: ("1-2", "1"), interacoes.ANTIGOS: ("1-3", "2"),
                            interacoes.FEED: ("3-5", "4")}
MARCA_DO_DESLIGADO = "⏸️"
# A faixa mudada no painel fica no registro só com o tipo (o checkup é público).
PROCESSO_DOS_COMENTARIOS = "comentários por dia"
BOTAO_APROVAR = "Aprovar Rascunho ✅"
BOTAO_RECUSAR = "Recusar Rascunho ❌"
BOTAO_PROXIMO = "Próximo Rascunho ⏭️"
BOTAO_ANTERIOR = "Rascunho Anterior ⏮️"
# Tirar Produto ➖ (P123): o Rafael marca os produtos que saem do post, e o robô os tira no
# celular na hora de postar. Cada produto vira um botão "Produto N", com o ➖ quando marcado.
BOTAO_TIRAR = "Tirar Produto ➖"
BOTAO_POSTAR_AGORA = "Postar Agora 🚀"
# O Editar ✏️ de cada rascunho (P191 1 e P192 1): a miniatura e a legenda da fala daquele vídeo. Os botões
# mostram com o ✅ como o vídeo está, e o toque numa opção sem ele refaz o vídeo na hora, no servidor; a nova
# versão espera o Aprovar ✅, e o Manter o Vídeo de Antes ↩️ fica com o de antes.
BOTAO_EDITAR = "Editar ✏️"
BOTAO_MANTER_O_DE_ANTES = "Manter o Vídeo de Antes ↩️"
LADOS_NO_EDITAR = {"Direita ➡️": edicao_video.MINIATURA_A_DIREITA, "Esquerda ⬅️": edicao_video.MINIATURA_A_ESQUERDA,
                   "Sem Miniatura ✖️": edicao_video.SEM_MINIATURA}
LEGENDA_NO_EDITAR = {"Com Legenda 💬": True, "Sem Legenda 🔇": False}
MARCA_DO_EDITAR = "✅ "
# Cada botão do Editar, com e sem o ✅: (o que ele muda, o valor).
OPCOES_DO_EDITAR = {f"{marca}{rotulo}": (tipo, valor)
                    for tipo, opcoes in (("lado", LADOS_NO_EDITAR), ("legenda", LEGENDA_NO_EDITAR))
                    for rotulo, valor in opcoes.items() for marca in ("", MARCA_DO_EDITAR)}
BOTAO_PRONTO_TIRAR = "Pronto ✅"
MARCA_DE_TIRAR = " ➖"
# Os botões de pausar e retomar de cada robô trocam conforme o estado (pausado mostra
# Retomar). Os antigos "Pausar Robô"/"Retomar Robô" ainda podem estar no teclado do
# Rafael e valem para o assistente.
PAUSA_ASSISTENTE = ["Pausar Assistente ⏸️", "Retomar Assistente ▶️", "Pausar Robô ⏸️", "Retomar Robô ▶️"]
PAUSA_ROBO = ["Pausar Postagem ⏸️", "Retomar Postagem ▶️"]


BOTAO_MENU_ROBO = "Robô Automático 🤖"
BOTAO_MENU_ASSISTENTE = "Modo Assistente 📲"
BOTAO_COMO_FUNCIONA = "Como Funciona ❓"
# A tela do grupo dos amigos fica no amigos_shopee_video, que importa este módulo (P277 1).
BOTAO_GRUPO_DOS_AMIGOS = "Grupo dos Amigos 👥"
BOTAO_VOLTAR_ROBO = "Voltar ao Robô 🔙"


# O menu é separado por robô, e cada tela diz em uma linha o que cada botão faz: o
# Rafael tem de entender tudo sozinho daqui a meses. Decisão do Rafael: DECISOES.md,
# Shopee Vídeo.

def teclado_painel(config):
    return montar_teclado([
        [KeyboardButton(text=BOTAO_RASCUNHOS), KeyboardButton(text=BOTAO_APROVADOS)],
        [KeyboardButton(text=BOTAO_MENU_ROBO), KeyboardButton(text=BOTAO_MENU_ASSISTENTE)],
        [KeyboardButton(text="Fonte dos Vídeos 🎞️"), KeyboardButton(text=BOTAO_GRUPO_DOS_AMIGOS)],
        [KeyboardButton(text=BOTAO_COMO_FUNCIONA)],
        [KeyboardButton(text="Voltar aos Canais 🔙")],
    ])


def teclado_robo(config):
    pausa_robo = "Retomar Postagem ▶️" if config["robo_pausado"] else "Pausar Postagem ⏸️"
    return montar_teclado([
        [KeyboardButton(text=pausa_robo)],
        [KeyboardButton(text=BOTAO_RASCUNHOS), KeyboardButton(text=BOTAO_APROVADOS)],
        [KeyboardButton(text=BOTAO_FILA), KeyboardButton(text=BOTAO_PREPARAR)],
        [KeyboardButton(text=BOTAO_HISTORICO), KeyboardButton(text=BOTAO_EDICAO)],
        [KeyboardButton(text=BOTAO_FAIXA_ROBO), KeyboardButton(text=BOTAO_HORARIO_ROBO)],
        [KeyboardButton(text=BOTAO_FAZER_AGORA), KeyboardButton(text=BOTAO_PRODUTOS_A_MAIS)],
        [KeyboardButton(text=BOTAO_TREINO), KeyboardButton(text=BOTAO_CELULAR)],
        [KeyboardButton(text=BOTAO_VIDEO_IA), KeyboardButton(text=BOTAO_APROVACAO)],
        [KeyboardButton(text=BOTAO_COMENTARIOS)],
        [KeyboardButton(text=BOTAO_VOLTAR)],
    ])


teclado_faixa_ou_fixo = montar_teclado([
    [KeyboardButton(text=BOTAO_FAIXA), KeyboardButton(text=BOTAO_FIXO)],
    [KeyboardButton(text="Cancelar ❌")],
])


def teclado_edicao(config):
    liga = BOTAO_DESLIGAR_EDICAO if config.get("edicao_ligada") else BOTAO_LIGAR_EDICAO
    return montar_teclado([
        [KeyboardButton(text=BOTAO_EDITOR_1), KeyboardButton(text=BOTAO_EDITOR_2)],
        [KeyboardButton(text=liga), KeyboardButton(text=BOTAO_CAPA)],
        [KeyboardButton(text=BOTAO_ITENS)],
        [KeyboardButton(text=BOTAO_VOLTAR_ROBO)],
    ])


def escolhas_da_edicao(config):
    """As escolhas dos itens do vídeo guardadas no painel, com o padrão no que falta (P192 1)."""
    return edicao_video.escolhas_certas(config.get(edicao_video.CHAVE_DAS_ESCOLHAS))


def teclado_itens(config):
    escolhas = escolhas_da_edicao(config)
    liga = [KeyboardButton(text=desliga if escolhas[chave] else liga)
            for chave, _nome, liga, desliga in ITENS_DE_LIGAR]
    return montar_teclado([
        [KeyboardButton(text=BOTAO_MINIATURA_DIREITA), KeyboardButton(text=BOTAO_MINIATURA_ESQUERDA)],
        [KeyboardButton(text=BOTAO_SEM_MINIATURA), liga[0]],
        liga[1:],
        [KeyboardButton(text=BOTAO_COR_DO_DESTAQUE)],
        [KeyboardButton(text=BOTAO_VOLTAR_EDICAO), KeyboardButton(text=BOTAO_VOLTAR_ROBO)],
    ])


def teclado_cores():
    botoes = [KeyboardButton(text=botao) for botao in BOTOES_DAS_CORES]
    return montar_teclado([botoes[0:3], botoes[3:6], botoes[6:], [KeyboardButton(text=BOTAO_VOLTAR_ITENS)]])


def teclado_capa(config):
    liga = BOTAO_DESLIGAR_CAPA if config.get(edicao_video.CHAVE_DA_CAPA) else BOTAO_LIGAR_CAPA
    return montar_teclado([
        [KeyboardButton(text=BOTAO_EXEMPLO_DA_CAPA)],
        [KeyboardButton(text=liga)],
        [KeyboardButton(text=BOTAO_VOLTAR_EDICAO), KeyboardButton(text=BOTAO_VOLTAR_ROBO)],
    ])


def teclado_produtos_a_mais(config):
    liga = BOTAO_DESLIGAR_A_MAIS if config.get("robo_produtos_a_mais", True) else BOTAO_LIGAR_A_MAIS
    return montar_teclado([[KeyboardButton(text=liga)], [KeyboardButton(text=BOTAO_VOLTAR_ROBO)]])


def teclado_preparar():
    return montar_teclado([[KeyboardButton(text=botao) for botao in ORIGEM_DO_BOTAO],
                           [KeyboardButton(text=BOTAO_VOLTAR_ROBO)]])


def teclado_video_ia(config):
    liga = BOTAO_DESLIGAR_VIDEO_IA if robo.video_de_ia_ligado(config) else BOTAO_LIGAR_VIDEO_IA
    return montar_teclado([[KeyboardButton(text=liga)],
                           [KeyboardButton(text=BOTAO_VENDIDOS_VIDEO_IA), KeyboardButton(text=BOTAO_PRECO_VIDEO_IA)],
                           [KeyboardButton(text=BOTAO_CANAIS_VIDEO_IA)],
                           [KeyboardButton(text=BOTAO_VOLTAR_ROBO)]])


def teclado_aprovacao(config):
    liga = BOTAO_DESLIGAR_APROVACAO if robo.aprovacao_ligada(config) else BOTAO_LIGAR_APROVACAO
    return montar_teclado([[KeyboardButton(text=liga)], [KeyboardButton(text=BOTAO_VOLTAR_ROBO)]])


BOTAO_VIDEO_DE_UM_PRODUTO = "Vídeo de um Produto 🎬"         # o painel_video_do_produto o atende
BOTAO_NAO_POSTADOS = "Não Postados 📼"                        # o painel_nao_postados o atende


def teclado_assistente(config):
    pausa = "Retomar Assistente ▶️" if config["pausado"] else "Pausar Assistente ⏸️"
    return montar_teclado([
        [KeyboardButton(text=pausa), KeyboardButton(text="Enviar 1 Agora 📤")],
        [KeyboardButton(text=BOTAO_VIDEO_DE_UM_PRODUTO), KeyboardButton(text=BOTAO_NAO_POSTADOS)],
        [KeyboardButton(text="Vídeos por Dia 📦"), KeyboardButton(text="Horário de Postagem ⏰")],
        [KeyboardButton(text=BOTAO_VOLTAR)],
    ])


# Um treino leva poucos minutos. Sem resultado depois disto, ele parou no meio (o processo
# caiu ou foi reiniciado junto com o bot), e o painel diz isso em vez de "rodando" para sempre.
MINUTOS_DO_TREINO = 30


def _linha_treino(agora=None):
    estado = robo.ler_estado()
    if estado.get("treino_depois_da_suspensao"):
        # A segunda caiu na suspensão: o treino roda logo que ela acaba (P41). Na volta do curso, na 1ª rodada.
        return ("⏳ o desta semana roda logo que a suspensão acabar" if robo.suspensa(robo.ler_config(), agora)
                else "⏳ é a próxima coisa que o robô faz")
    if not estado.get("treino_em"):
        return "ainda não rodou"
    resultado = estado.get("treino_resultado") or ""
    quando = _data_curta(estado["treino_em"])
    if resultado == "ok":
        return f"✅ caminho OK em {quando}"
    if not resultado:
        try:
            inicio = datetime.strptime(estado["treino_em"], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            inicio = None
        agora = (agora or datetime.now(fuso_horario)).replace(tzinfo=None)
        if inicio and (agora - inicio).total_seconds() < MINUTOS_DO_TREINO * 60:
            return f"⏳ rodando desde {quando}"
        return f"⚠️ o treino de {quando} não terminou; toque em {BOTAO_TREINO} para rodar de novo"
    return f"⚠️ {html_escape(resultado)} em {quando}"


def quem_posta(config):
    """Quem está postando agora, numa frase: o robô, o assistente ou ninguém."""
    if robo.suspensa(config):
        ate = robo.quando_acaba(robo.suspenso_ate(config))
        if config["robo_pausado"] and config["pausado"]:
            return f"⏸️ <b>ninguém</b> (os dois estão pausados, e a Shopee suspendeu a conta de Shopee Vídeo até {ate})"
        return (f"⛔ <b>ninguém</b> (a Shopee suspendeu a conta de Shopee Vídeo até {ate}; depois disso, volta "
                "sozinho quem estava postando)")
    if not config["robo_pausado"]:
        return "🤖 <b>o Robô Automático</b> (pelo Motorola; o assistente fica em espera)"
    if config["pausado"]:
        return "⏸️ <b>ninguém</b> (os dois estão pausados)"
    if config.get("robo_pausa_motivo") == "celular desconectado":
        return "📲 <b>o Assistente</b> (você posta à mão; o robô pausou porque o Motorola desconectou)"
    return "📲 <b>o Assistente</b> (você posta à mão)"


def texto_painel(config, agora=None):
    return (
        "🎬 <b>Shopee Vídeo</b>\n\n"
        f"Quem posta agora: {quem_posta(config)}\n"
        f"📝 Rascunhos esperando você: <b>{len(robo.esperando_aprovacao())}</b>\n"
        f"⏳ Aprovados esperando a hora de ir ao ar: <b>{len(robo.aprovados_na_fila())}</b>\n"
        f"🎞️ Fonte dos vídeos: <b>{assistente.FONTES.get(config['fonte'], config['fonte'])}</b>\n\n"
        "<b>O que cada botão faz</b>\n"
        f"📝 <b>{BOTAO_RASCUNHOS}</b>: os vídeos que o robô deixou prontos no Motorola, um por um, "
        "para você aprovar ou recusar.\n"
        f"⏳ <b>{BOTAO_APROVADOS}</b>: os que você aprovou e ainda não foram ao ar, um por um, com a hora "
        f"prevista e o {BOTAO_POSTAR_AGORA} para postar na hora; o que você mandou postar agora sai da lista "
        "até ir ao ar.\n"
        f"🤖 <b>{BOTAO_MENU_ROBO}</b>: ligar ou pausar o robô, quantos rascunhos por dia, o horário dele, "
        "o teste do caminho e o celular.\n"
        f"📲 <b>{BOTAO_MENU_ASSISTENTE}</b>: ligar ou pausar os envios no seu privado, quantos por dia, o "
        "horário e o Enviar 1 Agora.\n"
        "🎞️ <b>Fonte dos Vídeos</b>: de onde os dois puxam os vídeos.\n"
        f"👥 <b>{BOTAO_GRUPO_DOS_AMIGOS}</b>: os vídeos que os amigos que você libera pedem no grupo deles.\n"
        f"❓ <b>{BOTAO_COMO_FUNCIONA}</b>: o resumo de tudo, para quando você esquecer."
    )


def status_robo(config):
    if robo.suspensa(config):
        ate = robo.quando_acaba(robo.suspenso_ate(config))
        if config["robo_pausado"]:
            return f"⏸️ <b>Pausado</b> (e a conta de Shopee Vídeo está suspensa pela Shopee até {ate})"
        return (f"⛔ <b>Sem postar</b> (conta de Shopee Vídeo suspensa pela Shopee até {ate}: não prepara nem "
                "posta, e volta sozinho depois; a limpeza dos favoritos, as respostas, o feed e a Saúde do Vídeo "
                "continuam)")
    if not config["robo_pausado"]:
        return "▶️ <b>Ativo</b>"
    if config.get("robo_pausa_motivo") == "celular desconectado":
        return "⏸️ <b>Pausado</b> (o Motorola desconectou: toque em Retomar Postagem ▶️)"
    return "⏸️ <b>Pausado</b>"


def texto_robo(config, agora=None, celular=None):
    """A tela do Robô Automático. celular: o adb fala com o Motorola agora (None = não olhou)."""
    piso, topo = config["robo_limite_min"], config["robo_limite_max"]
    pontos = linha_dos_pontos(piso, topo, agora)
    no_plano = rascunhos_hoje(config, agora)
    # Os horários a mais no lugar dos recusados de hoje (P235 1) aparecem à parte do número do dia.
    a_mais = len(robo.no_lugar_de_recusados(agora))
    no_lugar = f" + <b>{a_mais}</b> no lugar de recusado(s)" if a_mais else ""
    hoje = f" (hoje: <b>{no_plano}</b>{no_lugar})" if topo > piso or pontos or a_mais else ""
    plano = linha_do_plano(no_plano, robo.quantos_hoje(config, (agora or datetime.now(fuso_horario)).strftime(
        "%Y-%m-%d")), "rascunho(s)")
    linha_celular = ""
    if celular is not None:
        linha_celular = ("📱 Celular: ✅ <b>conectado</b>\n" if celular
                         else f"📱 Celular: ⚠️ <b>desconectado</b> (veja em {BOTAO_CELULAR})\n")
    return (
        "🤖 <b>Robô Automático</b>\n"
        + ("Prepara os vídeos sozinho no Motorola e só posta o que você aprovar. " if robo.aprovacao_ligada(config)
           else "Prepara os vídeos sozinho no Motorola e, com a aprovação desligada, posta sozinho cada rascunho "
                "novo. ")
        + "Com ele ligado, o assistente fica em espera.\n\n"
        f"Status: {status_robo(config)}\n"
        f"{linha_celular}"
        f"📦 Rascunhos por dia: <b>{rotulo_faixa(piso, topo)}</b>{hoje}\n"
        f"{pontos}"
        f"{plano}"
        f"🕗 Horário do robô: <b>{rotulo_janela(config['robo_inicio'], config['robo_fim'])}</b>{nota_do_curso(config)}\n"
        f"💬 Respostas aos comentários: <b>{robo.LEITURAS_DAS_RESPOSTAS} vezes por dia</b>, das "
        f"{robo.DURANTE_O_DIA[0]}h às {robo.DURANTE_O_DIA[1]}h, com pelo menos "
        f"{int(robo.ESPACO_DAS_RESPOSTAS.total_seconds() // 3600)} h entre uma e outra; comentário num post antigo: "
        "1 por dia, no mesmo horário\n"
        f"💔 Descurtir tudo em Meus favoritos (Criadores & Afiliados): todo dia às <b>{robo.HORA_DO_DESCURTIR}h</b>, a "
        "1ª coisa do dia (acabada, o resto da hora fica livre; no fim de cada rascunho, ele já tira as curtidas "
        "que deu)\n"
        f"📝 Esperando a sua aprovação: <b>{len(robo.esperando_aprovacao())}</b> | "
        f"✅ Aprovados na fila: <b>{len(robo.listar('aprovado'))}</b>\n"
        f"✂️ Edição dos vídeos: {rotulo_edicao(config)}\n"
        f"🏷️ Capa com chamada: {rotulo_capa(config)}\n"
        f"🛍️ Produtos a mais: {rotulo_produtos_a_mais(config)}\n"
        f"✨ Vídeo de IA: {'✅ <b>ligado</b>' if robo.video_de_ia_ligado(config) else '⏸️ <b>desligado</b>'} "
        f"({html_escape(linha_do_video_de_ia_de_hoje(agora))})\n"
        f"👍 Aprovação: {rotulo_aprovacao(config)}\n"
        f"🧭 Treino: {_linha_treino()}\n\n"
        "<b>O que cada botão faz</b>\n"
        "▶️ <b>Retomar / Pausar Postagem</b>: liga ou pausa o robô. O Retomar acha o Motorola sozinho; "
        "pausado, o assistente volta a mandar no seu privado.\n"
        f"📝 <b>{BOTAO_RASCUNHOS}</b>: aprovar ou recusar os rascunhos, um por um.\n"
        f"⏳ <b>{BOTAO_APROVADOS}</b>: os aprovados que ainda não foram ao ar, com o {BOTAO_POSTAR_AGORA}, que "
        "posta na hora.\n"
        f"🗂️ <b>{BOTAO_FILA}</b>: a lista dos rascunhos esperando a sua aprovação e dos aprovados, com a hora "
        "prevista de cada post e, se algum passou da hora, por que ainda não saiu.\n"
        f"⚡ <b>{BOTAO_PREPARAR}</b>: o robô prepara um rascunho na hora, a mais do dia (mesmo pausado), com o vídeo "
        f"de onde você escolher: {BOTAO_PREPARAR_ALEATORIO}, {BOTAO_PREPARAR_DO_GRUPO} ou {BOTAO_PREPARAR_DE_IA}; se o "
        "vídeo do grupo tiver um problema próprio, ele passa sozinho ao próximo, até 3.\n"
        f"⏩ <b>{BOTAO_FAZER_AGORA}</b>: manda o robô fazer na próxima folga do celular a limpeza, a Saúde do Vídeo, as "
        "respostas, o post antigo, a live ou o feed, sem esperar a vez deles; o que já saiu hoje até o limite do dia "
        "ele não repete.\n"
        f"📋 <b>{BOTAO_HISTORICO}</b>: tudo o que o robô tentou nas últimas 24 h, com o produto e em que passo "
        f"parou. Às {HORA_DO_RESUMO}h chega o resumo do dia no seu privado.\n"
        f"✂️ <b>{BOTAO_EDICAO}</b>: o vídeo original com o Editor 2 (a foto do produto no começo, a miniatura no "
        "canto, a seta vermelha e as legendas); ver os exemplos do Editor 1 e do Editor 2, ligar ou desligar, e escolher "
        f"o que vai por cima dos vídeos em {BOTAO_ITENS}.\n"
        f"📦 <b>{BOTAO_FAIXA_ROBO}</b>: quantos rascunhos ele prepara por dia (uma faixa, sorteada a cada dia).\n"
        f"🕗 <b>{BOTAO_HORARIO_ROBO}</b>: em que horário ele prepara os rascunhos e posta, sem hora marcada: "
        "cada coisa sai assim que o celular fica livre. Nele também se espalham os comentários nos vídeos e nas lives "
        "de outros criadores.\n"
        f"🛍️ <b>{BOTAO_PRODUTOS_A_MAIS}</b>: nos vídeos de link de produto, o mesmo item de outras lojas nos "
        "espaços livres (até 6 produtos); ligar ou desligar.\n"
        f"✨ <b>{BOTAO_VIDEO_IA}</b>: 1 vídeo por dia feito por IA no Google Flow, com um produto da fonte; ele vira "
        "um dos rascunhos do dia, para você aprovar; ligar ou desligar.\n"
        f"👍 <b>{BOTAO_APROVACAO}</b>: ligar ou desligar a sua aprovação dos rascunhos; desligada, o robô posta "
        "sozinho cada rascunho novo.\n"
        f"💬 <b>{BOTAO_COMENTARIOS}</b>: quantos comentários por dia ele faz nas lives, nos seus vídeos antigos e nos "
        "vídeos de outros criadores (uma faixa para cada, sorteada a cada dia).\n"
        f"🧭 <b>{BOTAO_TREINO}</b>: confere agora se as telas do app da Shopee continuam iguais "
        "(ele faz isso sozinho toda segunda).\n"
        f"📱 <b>{BOTAO_CELULAR}</b>: a ligação com o Motorola (reconectar, ver a tela de longe)."
    )


def rotulo_produtos_a_mais(config, agora=None):
    """
    Ligados ou desligados e, ligados com apelacoes.PONTOS_SO_O_PRODUTO_DO_VIDEO pontos ou mais,
    que só vai o produto do vídeo até os pontos deixarem (P145 e P153 3).
    """
    if config.get("robo_produtos_a_mais", True):
        pontos = apelacoes.pontos_de_agora(robo.ler_estado(), agora)
        if pontos >= apelacoes.PONTOS_SO_O_PRODUTO_DO_VIDEO:
            return (f"✅ <b>ligados</b>, mas com <b>{pontos}</b> pontos de penalidade só vai o produto do vídeo, até "
                    f"os pontos baixarem (recurso aceito) ou zerarem em <b>{apelacoes.quando_zeram(agora)}</b>")
        return "✅ <b>ligados</b> (até 6 por vídeo)"
    parados = config.get("robo_produtos_a_mais_parados")
    return "⏸️ <b>desligados</b>" + (f" (parados sozinhos: {html_escape(parados)})" if parados else "")


def texto_produtos_a_mais(config):
    """
    A tela dos Produtos a Mais. Escolhas do Rafael (28/10, P59 e P66; 29/10, P73; 30/10, P102; 05/11,
    P153 3; 22/11, P284 1; 26/11, P309 1): DECISOES.md, Shopee Vídeo.
    """
    return (
        "🛍️ <b>Produtos a Mais</b>\n"
        "Nos vídeos de link de produto, o robô procura o mesmo item em outras lojas pela busca pela foto do "
        "app (Vendas Populares, os primeiros 20), fica com os anúncios de nota 4,5 ou mais e 100 vendidos ou mais "
        "que cobram até 25% acima do mais barato do mesmo item, e a IA confere com o vídeo quais são o mesmo item "
        "(a mesma marca, modelo e cor; a foto de capa pode ser outra, porque cada loja usa a sua). Vão até 6 "
        "produtos no total, do que paga mais por venda para o que "
        "paga menos. Sem itens iguais, o rascunho vai só com o produto do link. Nos vídeos de vários produtos (Ver "
        "Produtos), eles enchem os espaços que sobram depois dos produtos do criador, com o mesmo item do 1º produto "
        "do post. No rascunho, você vê as fotos de capa de todos antes de aprovar, com a de outra foto que a do "
        "anúncio do post marcada.\n\n"
        f"Agora: {rotulo_produtos_a_mais(config)}\n\n"
        "<b>Pontos de penalidade</b>: com 4 pontos ou mais, só vai o produto do vídeo; os produtos a mais voltam "
        "sozinhos quando os pontos baixarem (recurso aceito) ou zerarem no começo do trimestre. Se a Shopee der "
        "uma punição de Produto Irrelevante, eles param sozinhos, você recebe o aviso no privado e eles só voltam "
        "quando você ligar aqui.\n\n"
        "<b>O que cada botão faz</b>\n"
        f"✅ <b>{BOTAO_LIGAR_A_MAIS}</b> / ⏸️ <b>{BOTAO_DESLIGAR_A_MAIS}</b>: liga ou desliga os produtos a mais "
        "nos próximos rascunhos (os já salvos ficam como estão).\n"
        f"🔙 <b>{BOTAO_VOLTAR_ROBO}</b>: volta à tela do Robô Automático."
    )


def rotulo_edicao(config):
    return "✅ <b>ligada</b> (em todos os vídeos)" if config.get("edicao_ligada") else "⏸️ <b>desligada</b>"


def texto_edicao(config):
    """A tela da Edição dos Vídeos. Escolhas do Rafael (25, 27 e 28/10): DECISOES.md, Shopee Vídeo."""
    return (
        "✂️ <b>Edição dos Vídeos</b>\n"
        f"<b>Editor 1 sem legendas</b>: o robô edita o vídeo como você faz no LumaFusion: a foto do anúncio do "
        f"produto nos primeiros {_tempo_da_foto()} s e, até o fim do vídeo, uma miniatura dela "
        "no canto de cima à direita e a seta vermelha com TOQUE NO PRODUTO, pulsando para baixo acima do cartão do "
        "produto, embaixo à esquerda, num lugar que serve para qualquer celular. Se o criador do vídeo já pôs alguma coisa nesse canto "
        "(a foto do produto, um quadro ou um texto), a nossa miniatura vai inteira para o outro canto de cima, se "
        "ele estiver livre; com os dois ocupados, ela fica de fora ou, se a coisa dele fica logo abaixo do canto, "
        "diminui (até 2/3 do tamanho) para ficar acima dela. O lado da miniatura (ou sem ela), "
        f"a cor da moldura do cartão e o que vai ou não por cima do vídeo você escolhe em {BOTAO_ITENS}.\n\n"
        "<b>Editor 2 com legendas</b> (o que vai ao ar): o Editor 1 e os textos na tela, um de cada vez, no "
        "vídeo original, sem cortar nada nem mudar a velocidade: o nome do produto, uma vantagem que o vídeo "
        "mostra e, no fim, uma chamada para o produto anexado embaixo, numa caixa vermelha, em CAIXA ALTA (escritos pela IA, "
        "sem marca e sem preço: o preço e o desconto aparecem no cartão do produto, sempre atualizados), em letra "
        "média, no alto, logo abaixo da miniatura ou num dos lados, onde a IA vê que não cobrem o produto nem o "
        "rosto; cada um vai ao lugar que, na hora em que ele aparece, está livre do que o criador pôs por cima (o "
        "texto, a foto ou o quadro dele), e o que não tem lugar livre na hora dele sai, sem tirar os outros. Sem "
        "lugar livre do produto e do rosto, ou se o vídeo já tem legenda própria (os quadros do criador com a foto "
        "do produto não contam), ele vai sem os nossos textos.\n"
        "🎨 <b>A cor de cada vídeo</b>: a caixa do nome e da vantagem, a moldura da miniatura e o fio e a faixa "
        "da capa vão na cor principal do produto, que a IA diz vendo o vídeo (no produto de várias cores, a que "
        "mais aparece nele), com a letra branca ou preta, a de mais destaque; no produto vermelho, ficam as de "
        "sempre (a caixa preta e o laranja). A chamada final e a seta continuam vermelhas, e a "
        f"moldura do cartão vai na cor que você escolhe em {BOTAO_ITENS} (de começo, vermelha).\n\n"
        "<b>O que vai ao ar</b>: o vídeo original do Editor 2, nos rascunhos do robô e no modo assistente. Se o "
        "Editor 2 não sair num vídeo, ele vai com o Editor 1, sem legendas (o registro anota). Vale para todos os "
        "vídeos que o robô usa (Autorais, Viral, Canal Afiliados e Grupo Público): todos os seus grupos e vídeos "
        "são autorais. Nos vídeos de Ver Produtos (vários produtos), a foto é a do 1º produto que o robô "
        "anexou.\n\n"
        "<b>O exemplo de cada editor</b>: primeiro o vídeo original, inteiro e sem cortes, só com as edições "
        "do editor, como vai ao ar; depois até 2 versões modificadas dele. Cada versão abre com um momento "
        "diferente, que a IA escolhe vendo o vídeo, e segue dali (o que vinha antes vai para o fim); a 1ª tem "
        "até uns 3/4 do vídeo original e a 2ª é a mais curta (pelo menos "
        f"{edicao_video.MINIMO_DO_REMONTADO} s; sai o fim, nunca o meio de uma fala). Nos dois editores, as "
        "versões também ficam sem as partes paradas, com os trechos calmos mais rápidos e uma câmera lenta curta "
        "(onde alguém fala, nada muda); no Editor 2, cada uma mostra na tela a vantagem do seu momento e termina "
        "com uma chamada diferente para o produto, e no Editor 1 vai sem textos. Só sai versão com um momento a pelo menos "
        f"{edicao_video.ENTRE_VERSOES:.0f} s do começo "
        "do vídeo e dos das outras: vídeo curto, ou com fala do começo ao fim, rende menos versões. As versões "
        "ficam só no exemplo: nada delas vai ao ar.\n\n"
        f"Agora: {rotulo_edicao(config)} (Editor 2, só o vídeo original, sem cortes)\n\n"
        "<b>O que cada botão faz</b>\n"
        f"👀 <b>{BOTAO_EDITOR_1}</b>: manda no seu privado, já editados e sem postar, o vídeo original e as "
        "versões modificadas do próximo vídeo que o robô pegaria, sem legendas, e o que cada versão mudou; cada "
        "toque mostra um vídeo novo.\n"
        f"✨ <b>{BOTAO_EDITOR_2}</b>: o mesmo, com o Editor 2 e as legendas.\n"
        f"✅ <b>{BOTAO_LIGAR_EDICAO}</b> / ⏸️ <b>{BOTAO_DESLIGAR_EDICAO}</b>: liga ou desliga a edição nos "
        "próximos rascunhos e nos vídeos do modo assistente. Com a edição ligada, só vai vídeo editado: o vídeo "
        "que não sair editado fica de lado e o robô pega o próximo.\n"
        f"🏷️ <b>{BOTAO_CAPA}</b>: a vantagem do vídeo escrita em letras grandes na capa que aparece na grade do "
        "seu perfil, sem cobrir os números; ver o exemplo, ligar ou desligar.\n"
        f"🧩 <b>{BOTAO_ITENS}</b>: o que vai por cima dos próximos vídeos: a miniatura (à direita, à esquerda ou "
        "sem), a legenda da fala, a seta vermelha e a moldura do cartão (cada uma com ou sem) e a cor da moldura."
    )


def linhas_dos_itens(escolhas):
    """Como estão os itens do vídeo (P192 1), um por linha."""
    return "\n".join([f"🖼️ Miniatura: <b>{NOMES_DOS_LADOS[escolhas['miniatura']]}</b>"]
                     + [f"{'✅' if escolhas[chave] else '⏸️'} {nome}: <b>{'com' if escolhas[chave] else 'sem'}</b>"
                        for chave, nome, _liga, _desliga in ITENS_DE_LIGAR]
                     + [f"🎨 Cor da moldura: <b>{NOMES_DAS_CORES[escolhas['cor']]}</b>"])


def texto_itens(config):
    """A tela dos Itens do Vídeo. Escolhas do Rafael (10/11, P191 1 e P192 1): DECISOES.md, Shopee Vídeo."""
    liga = {chave: (liga, desliga) for chave, _nome, liga, desliga in ITENS_DE_LIGAR}
    return (
        "🧩 <b>Itens do Vídeo</b>\n"
        "O que vai por cima dos próximos vídeos editados (rascunhos do robô e modo assistente) e dos exemplos dos "
        "editores. Tudo começou como era antes, e os rascunhos já salvos ficam como estão.\n\n"
        f"<b>Agora</b>\n{linhas_dos_itens(escolhas_da_edicao(config))}\n\n"
        "<b>O que cada botão faz</b>\n"
        f"➡️ <b>{BOTAO_MINIATURA_DIREITA}</b>: a miniatura da foto do anúncio no canto de cima à direita, a de "
        "sempre (se o criador pôs coisa ali, ela vai para o canto da esquerda, se ele estiver livre).\n"
        f"⬅️ <b>{BOTAO_MINIATURA_ESQUERDA}</b>: a miniatura no canto de cima à esquerda. Os textos que iam no alto "
        "à esquerda (o nome, a vantagem e a chamada) passam para a direita, e a IA confere o canto da esquerda (se o "
        "criador pôs coisa ali, a miniatura vai para o da direita, se ele estiver livre; com os dois ocupados, ela "
        "diminui ou fica de fora).\n"
        f"🚫 <b>{BOTAO_SEM_MINIATURA}</b>: os vídeos vão sem a miniatura.\n"
        f"💬 <b>{liga['legenda'][0]}</b> / <b>{liga['legenda'][1]}</b>: as palavras faladas no vídeo, escritas "
        "embaixo, ao lado da seta, em CAIXA ALTA, com o contorno preto e a sombra.\n"
        f"👇 <b>{liga['setinhas'][0]}</b> / <b>{liga['setinhas'][1]}</b>: a seta vermelha com TOQUE NO PRODUTO, que "
        "pulsa para baixo acima do cartão do produto, num lugar que serve para qualquer celular (sempre vermelha).\n"
        f"🔲 <b>{liga['moldura'][0]}</b> / <b>{liga['moldura'][1]}</b>: a moldura em volta do cartão do produto "
        "que o app mostra embaixo.\n"
        f"🎨 <b>{BOTAO_COR_DO_DESTAQUE}</b>: a cor da moldura do cartão: vermelho (o de sempre), laranja da "
        "Shopee, amarelo, verde, azul, branco ou a cor do produto. A seta e a caixa da "
        "chamada do fim continuam vermelhas.\n"
        f"🔙 <b>{BOTAO_VOLTAR_EDICAO}</b>: volta à tela da Edição dos Vídeos."
    )


def texto_cores(config):
    """A escolha da cor da moldura do cartão (P192 1; a seta é sempre vermelha, P365 1)."""
    escolhida = escolhas_da_edicao(config)["cor"]
    return ("🎨 <b>Cor da moldura do cartão</b>\n"
            f"Agora: <b>{NOMES_DAS_CORES[escolhida]}</b>.\n\n"
            "Toque na cor que vale para os próximos vídeos. Com a cor do produto, ela vai na cor principal dele, "
            "a mesma da faixa da capa e da moldura da miniatura; no produto vermelho e no vídeo sem a cor da IA, "
            "fica vermelha. A seta e a caixa da chamada do fim continuam vermelhas.\n"
            f"🔙 <b>{BOTAO_VOLTAR_ITENS}</b>: volta sem mudar.")


def rotulo_capa(config):
    if not config.get(edicao_video.CHAVE_DA_CAPA):
        return "⏸️ <b>desligada</b>"
    desde = config.get("capa_com_chamada_desde") or ""
    return ("✅ <b>ligada</b>" + (f" desde {desde[8:10]}/{desde[5:7]}" if desde else "")
            + " (em todos os vídeos)")


def _mediana_das_visualizacoes(mediana):
    return "ainda sem leitura" if mediana is None else f"mediana de {mediana:.0f} visualizações"


def _linha_da_medicao(medicao):
    """O que a medição da capa já tem (P76), com os números: o painel é só do Rafael."""
    com, sem = medicao["com"], medicao["sem"]
    linhas = [f"Até agora: {sem['lidos']} vídeo(s) sem a chamada e {com['lidos']} com a chamada medidos na grade."]
    for dias in robo.visualizacoes.IDADES_DA_COMPARACAO:
        mediana_sem, mediana_com = sem["idades"][dias][1], com["idades"][dias][1]
        if mediana_sem is not None or mediana_com is not None:
            linhas.append(f"Com {dias} dia(s) de postado: sem a chamada, {_mediana_das_visualizacoes(mediana_sem)}; "
                          f"com a chamada, {_mediana_das_visualizacoes(mediana_com)}.")
    return " ".join(linhas)


def texto_capa(config, medicao):
    """
    A tela da Capa com Chamada. Escolhas do Rafael (29/10, P76; 02/11, P122 e P125; 06/11, P168; 07/11,
    P169 1, P171, o print das 02:49 e P175 1; 08/11, P181 2; 10/11, P188 2, P189 B e P196 1; 11/11, P206 1 e
    P207 1; 30/11, P345 1): DECISOES.md, Shopee Vídeo. O texto todo, com a medição, cabe numa mensagem do Telegram
    (TAMANHO_DA_MENSAGEM).
    """
    return (
        "🏷️ <b>Capa com Chamada</b>\n"
        "A capa é o que aparece na grade do seu perfil. Com ela, o robô escreve no alto da capa, numa faixa na cor "
        "principal do produto (no de várias cores, a que mais aparece; no vermelho, o laranja da Shopee), em letras "
        "grandes, brancas ou pretas (as que aparecem mais), o nome do produto como o comprador procura, o tipo e "
        "para que serve, em até 24 letras, com a vantagem só se couber (a frase que a IA escreve vendo o vídeo; "
        "escolha sua, P345), sem marca, preço ou desconto (as diretrizes punem promessa falsa, e o preço muda). "
        "A frase fica no meio da faixa, antes da sacolinha da Shopee (escolha sua, P198), num tamanho harmônico, em "
        "duas linhas. Logo abaixo vem a foto do anúncio, que aumenta até tampar a largura toda da capa (a foto "
        "quadrada, a maioria, perde só uns 1% de cada lado; a de outro formato estica até 15%, e o que ainda faltar "
        "fica com a própria foto desfocada, com a foto no meio, P206), e, embaixo dela, só um fio fino na mesma cor, "
        "como no vídeo aberto (escolha sua, P196). A foto colada num quadrado branco perde antes as faixas brancas "
        "(escolha sua, P206 e P207). Nada da capa fica no preto do fundo, e a faixa e o fio não cobrem nada da foto. "
        "A faixa e o fio nunca ficam na cor do fundo da foto (escolha sua): quando sumiriam nele, vão na 2ª cor que "
        "mais se destaca no produto (no vermelho, no laranja da Shopee) ou, sem ela, num tom mais escuro da cor do "
        "produto (no branco, um cinza-claro; no fundo escuro, um tom mais claro); a caixa do nome e a moldura da "
        "miniatura continuam na cor do produto.\n\n"
        "<b>O número de visualizações</b>: fica embaixo, em cima da foto, como nos outros posts do perfil, longe da "
        "frase (escolha sua, P196). Nos vídeos fixados, o selo Fixado cobre o começo da frase.\n\n"
        f"<b>Como ela entra</b>: no próprio vídeo, nos primeiros {_tempo_da_foto()} s, no lugar "
        "da foto do anúncio: o app usa o 1º quadro do vídeo como capa da grade, e todo post sai com a frase, mesmo "
        "com o app lento. Logo depois, ela dá lugar à capa do vídeo aberto: a mesma faixa, com a frase parada no "
        "alto (escolha sua, P189), e a foto inteira logo abaixo, acima do cartão do produto. A passagem suave "
        "(escolha sua, P175), em que uma capa se desfaz na outra em "
        f"{str(edicao_video.PASSAGEM_DA_CAPA).replace('.', ',')} s, sem o pulo, já aparece no exemplo; nos vídeos, "
        + ("ela já vale" if edicao_video.PASSAGEM_NOS_VIDEOS else "ela entra quando você aprovar o exemplo") + ".\n\n"
        "<b>A foto do anúncio</b>: vai inteira, com as letras que tiver, sem corte e sem print do vídeo (escolha "
        "sua, P181); a IA só confere se ela tem letras, para a medição das punições (Relatório Geral 📊 → Saúde da "
        "Shopee Vídeo 🩺).\n\n"
        "Vale nos vídeos editados (rascunhos do robô e modo assistente), com a Edição dos Vídeos ligada. Ligada, ela "
        "vai em todos os vídeos. Quando a frase da IA não serve nem na 2ª vez, a capa vai com o nome do produto. Na "
        "bebida alcoólica, a capa continua a dos três avisos, e o vídeo sem a frase, o nome e a vantagem da IA vai "
        "com a capa de sempre.\n\n"
        f"Agora: {rotulo_capa(config)} (edição dos vídeos: {rotulo_edicao(config)})\n\n"
        "<b>Medição</b>: uma vez por dia, o robô anota na grade do perfil as visualizações de cada vídeo que ele "
        f"postou. {_linha_da_medicao(medicao)}\n\n"
        "<b>O que cada botão faz</b>\n"
        f"👀 <b>{BOTAO_EXEMPLO_DA_CAPA}</b>: manda no seu privado, sem postar, a capa do próximo vídeo que o robô "
        "pegaria: a capa inteira, o pedaço da grade, a capa do vídeo aberto e o começo do vídeo, com a passagem. "
        "Cada toque mostra um vídeo novo.\n"
        f"✅ <b>{BOTAO_LIGAR_CAPA}</b> / ⏸️ <b>{BOTAO_DESLIGAR_CAPA}</b>: liga ou desliga a capa com chamada nos "
        "próximos vídeos editados (os rascunhos já salvos ficam como estão).\n"
        f"🔙 <b>{BOTAO_VOLTAR_EDICAO}</b>: volta à tela da Edição dos Vídeos."
    )


def texto_assistente(config, agora=None):
    if config["pausado"]:
        status = "⏸️ <b>Pausado</b>"
    elif robo.suspensa(config):
        status = (f"💤 <b>Em espera</b> (conta de Shopee Vídeo suspensa pela Shopee até "
                  f"{robo.quando_acaba(robo.suspenso_ate(config))})")
    elif assistente_em_espera(config):
        status = "💤 <b>Em espera</b> (o robô automático está postando)"
    else:
        status = "▶️ <b>Ativo</b>"
    piso, topo = config["limite_min"], config["limite_max"]
    pontos = linha_dos_pontos(piso, topo, agora)
    no_plano = videos_hoje(config, agora)
    hoje = f" (sorteado a cada dia; hoje: <b>{no_plano}</b>)" if topo > piso or pontos else ""
    plano = linha_do_plano(no_plano, assistente.quantos_hoje(config, (agora or datetime.now(fuso_horario)).strftime(
        "%Y-%m-%d")), "vídeo(s)")
    return (
        "📲 <b>Modo Assistente</b>\n"
        "Prepara cada postagem (vídeo, título, produtos e comentário) e manda aqui no seu privado, para "
        "você postar pelo seu celular. Trabalha quando o robô automático está pausado. Cada vídeo é preparado 1 hora "
        "antes do horário, para o Claude editar, e chega na hora; sem o Claude, vai com a edição do robô.\n\n"
        f"Status: {status}\n"
        f"📦 Vídeos por dia: <b>{rotulo_faixa(piso, topo)}</b>{hoje}\n"
        f"{pontos}"
        f"{plano}"
        f"⏰ Horário dos envios: <b>{rotulo_janela(config['inicio'], config['fim'])}</b>\n"
        f"📤 Mandados hoje: <b>{assistente.enviados_hoje(agora)}</b>\n\n"
        "<b>O que cada botão faz</b>\n"
        "⏸️ <b>Pausar / Retomar Assistente</b>: para ou volta a mandar as postagens no seu privado "
        "(pausado, ele não manda nem com o robô parado).\n"
        "📤 <b>Enviar 1 Agora</b>: manda uma postagem na hora, mesmo pausado, com a edição do servidor num estilo "
        "sorteado (o normal, com humor ou o dinâmico) e só o que falta no vídeo; a edição do Claude pode chegar "
        "depois, como a 2ª versão.\n"
        "🎬 <b>Vídeo de um Produto</b>: você manda o link de um produto, e eu procuro um vídeo dele nos grupos; sem nenhum, "
        "faço um comercial com a foto do anúncio (ou com a que você mandar).\n"
        "📼 <b>Não Postados</b>: os vídeos que eu já te mandei e você ainda não postou voltam para cá, com o preço de hoje.\n"
        "📦 <b>Vídeos por Dia</b>: quantas postagens por dia (uma faixa, sorteada a cada dia).\n"
        "⏰ <b>Horário de Postagem</b>: em que horário as postagens chegam."
    )


COMO_FUNCIONA = (
    "❓ <b>Como funciona a Shopee Vídeo</b>\n\n"
    "1️⃣ <b>Dois robôs.</b> O 🤖 Robô Automático prepara os vídeos sozinho no Motorola e só posta o que "
    "você aprovar (com a Aprovação 👍 desligada, ele posta sozinho). O 📲 Assistente manda tudo pronto aqui no "
    "privado para você postar à mão.\n\n"
    "2️⃣ <b>Um cobre o outro.</b> Com o robô ligado, o assistente fica em espera. Pausou o robô (ou o "
    "Motorola desconectou), o assistente volta a mandar. Nunca os dois juntos.\n\n"
    "3️⃣ <b>No dia a dia.</b> O robô avisa quando deixa um rascunho pronto. Toque em Rascunhos do Robô 📝 "
    "e aprove ✅ ou recuse ❌. O recusado que foi feito hoje ganha outro no lugar ainda hoje, com outro vídeo, "
    "quando cabe no horário do robô. Os aprovados ficam em Aprovados para Postar ⏳ (lá, o Postar Agora 🚀 posta na "
    "hora) e saem espalhados pelo horário do robô, com o maior espaço que couber entre um e outro, e você recebe o "
    "link do post. Depois de postar, o robô curte o vídeo, comenta nele (um texto curto chamando para comprar) e "
    "curte o comentário; 1 vez por dia, faz o mesmo num post dos últimos 30 dias.\n\n"
    "4️⃣ <b>Motorola desconectou?</b> Chega um aviso. No Motorola: Configurações → Sistema → Opções do "
    "desenvolvedor → ligue a <b>Depuração por Wi-Fi</b>. Depois: Robô Automático 🤖 → <b>Retomar "
    "Postagem ▶️</b>. O servidor acha o celular sozinho.\n\n"
    "5️⃣ <b>Verificação da Shopee (quebra-cabeça)?</b> O robô para e manda aqui um link para você "
    "resolver pela tela do celular, de onde estiver.\n\n"
    "6️⃣ <b>A Shopee mudou o app?</b> Toda segunda o robô treina o caminho e avisa se algo mudou "
    "(Testar Caminho 🧭 faz isso na hora). Aí o Claude ajusta.\n\n"
    "7️⃣ <b>Resetou ou trocou o Motorola?</b> Robô Automático 🤖 → Celular do Robô 📱 → Passo a Passo 📖.\n\n"
    "8️⃣ <b>A Shopee suspendeu a conta?</b> O robô lê o aviso nas Notificações do app e avisa aqui. Até o "
    "fim da suspensão, ele não prepara, não posta e não testa o caminho (a Shopee fecha o Postar vídeo), e o "
    "assistente espera; a limpeza dos favoritos, as respostas aos comentários, o feed e a Saúde do Vídeo "
    "continuam, e com o celular fora da tomada ele só pula. No fim, os dois voltam sozinhos (se você pausou o "
    "robô no meio, ele continua pausado), e o teste do caminho da segunda que caiu na suspensão roda logo "
    "no começo."
)


async def mostrar_painel(message: types.Message, state: FSMContext):
    await state.set_state(ShopeeVideoFluxo.menu)
    config = ler_config()
    await message.answer(texto_painel(config), parse_mode="HTML", reply_markup=teclado_painel(config))


async def mostrar_robo(message: types.Message, state: FSMContext):
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    config = ler_config()
    celular = await asyncio.to_thread(celular_robo.conectado_no_painel)
    await message.answer(texto_robo(config, celular=celular), parse_mode="HTML", reply_markup=teclado_robo(config))


async def mostrar_assistente(message: types.Message, state: FSMContext):
    await state.set_state(ShopeeVideoFluxo.menu_assistente)
    config = ler_config()
    await message.answer(texto_assistente(config), parse_mode="HTML", reply_markup=teclado_assistente(config))


# Depois de um Cancelar ❌ (bot_mestre), volta à tela de onde o ajuste saiu.
ESTADOS_DO_ROBO = ("aguardando_tipo_faixa_robo", "aguardando_faixa_robo", "aguardando_confirmacao_faixa_robo", "aguardando_janela_robo",
                   "aguardando_confirmacao_janela_robo", "aguardando_confirmacao_pausa_robo", "menu_robo",
                   "rascunho", "aguardando_confirmacao_recusa", "fazer_agora", "preparar_de_onde")
# Do Tirar Produto ➖ e do Editar ✏️, o Cancelar ❌ volta ao rascunho, sem mudar nada.
ESTADOS_DO_RASCUNHO = ("aguardando_produtos_a_tirar", "editando_rascunho")
ESTADOS_DO_ASSISTENTE = ("aguardando_tipo_faixa", "aguardando_faixa", "aguardando_confirmacao_faixa", "aguardando_janela",
                         "aguardando_confirmacao_janela", "aguardando_confirmacao_pausa", "menu_assistente",
                         "aguardando_produto_do_video", "aguardando_foto_do_video", "escolhendo_os_nao_postados")
ESTADOS_DO_CELULAR = ("celular", "aguardando_escolha_celular", "aguardando_pareamento", "aguardando_porta")
# Dos números do 2º nível (P252 1), o Cancelar ❌ volta à tela do Vídeo de IA ✨.
ESTADOS_DO_VIDEO_IA = ("aguardando_filtro_video_ia",)
# Da confirmação de desligar a aprovação (pedido de 18/11), o Cancelar ❌ volta à tela dela, sem mudar nada.
ESTADOS_DA_APROVACAO = ("aguardando_confirmacao_aprovacao",)
# Da faixa de comentários de um tipo (P266), o Cancelar ❌ volta à tela do Comentários 💬, sem mudar nada.
ESTADOS_DOS_COMENTARIOS = ("comentarios", "aguardando_comentarios", "aguardando_confirmacao_comentarios")


async def voltar_depois_de_cancelar(message: types.Message, state: FSMContext, estado_anterior, dados=None):
    nome = (estado_anterior or "").split(":")[-1]
    ident = (dados or {}).get("rascunho_id")
    rascunho = robo.pegar(ident) if ident else None
    if nome in ESTADOS_DO_RASCUNHO and rascunho and rascunho["estado"] == "rascunho":
        await mostrar_texto_do_rascunho(message, state, rascunho)
    elif nome in ESTADOS_DO_ROBO or nome in ESTADOS_DO_RASCUNHO:
        await mostrar_robo(message, state)
    elif nome in ESTADOS_DO_ASSISTENTE:
        await mostrar_assistente(message, state)
    elif nome in ESTADOS_DO_CELULAR:
        await mostrar_celular(message, state)
    elif nome in ESTADOS_DO_VIDEO_IA:
        await mostrar_video_ia(message, state)
    elif nome in ESTADOS_DA_APROVACAO:
        await mostrar_aprovacao(message, state)
    elif nome in ESTADOS_DOS_COMENTARIOS:
        await mostrar_comentarios(message, state)
    else:
        await mostrar_painel(message, state)


# Os botões do painel funcionam em qualquer estado (StateFilter("*")): depois de um
# reinício o estado do FSM some, mas o teclado continua na tela do Rafael.
@router.message(F.text == "Shopee Vídeo 🎬", StateFilter("*"))
async def painel_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    logger.info("🎬 Acessando o painel da Shopee Vídeo.")
    await mostrar_painel(message, state)


@router.message(F.text == BOTAO_MENU_ROBO, StateFilter("*"))
async def menu_robo_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_robo(message, state)


@router.message(F.text.in_([BOTAO_MENU_ASSISTENTE]), StateFilter("*"))
async def menu_assistente_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_assistente(message, state)


@router.message(F.text == BOTAO_COMO_FUNCIONA, StateFilter("*"))
async def como_funciona_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await state.set_state(ShopeeVideoFluxo.menu)
    await message.answer(COMO_FUNCIONA, parse_mode="HTML", reply_markup=teclado_painel(ler_config()))


@router.message(F.text == BOTAO_VOLTAR_ROBO, StateFilter("*"))
async def voltar_ao_robo(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_robo(message, state)


# --- Edição dos vídeos ---

# Um exemplo de cada vez (Editor 1 ou 2): cada um baixa a foto e passa o vídeo pelo ffmpeg.
_exemplo_da_edicao = asyncio.Lock()
# O exemplo leva minutos, e um deploy no meio reinicia o bot e o corta sem aviso (27/10: o
# Rafael tocou no Editor 2 às 23:05 e o bot reiniciou às 23:07). O exemplo em andamento fica
# anotado; ao ligar, o bot avisa que ele foi interrompido. Anotação velha não avisa.
CHAVE_EXEMPLO_EM_ANDAMENTO = "edicao_exemplo_em_andamento"
EXEMPLO_INTERROMPIDO_RECENTE = timedelta(minutes=30)
# O nome, o botão e uns minutos a mais que o exemplo de cada editor leva (até 3 vídeos).
NOME_DO_EDITOR = {1: "Editor 1 (sem legendas)", 2: "Editor 2 (com legendas)"}
BOTAO_DO_EDITOR = {1: BOTAO_EDITOR_1, 2: BOTAO_EDITOR_2}
MINUTOS_DO_EXEMPLO = {1: 8, 2: 8}
# A anotação de um exemplo de antes da junção dos editores (27/10) pode dizer 3 ou 4.
EDITOR_DE_ANTES = {3: 1, 4: 2}


async def avisar_exemplo_interrompido():
    """Ao ligar o bot: o exemplo que estava sendo montado foi cortado pelo reinício? Avisa no privado."""
    anotado = db.ler_config(CHAVE_EXEMPLO_EM_ANDAMENTO, {}) or {}
    if not anotado.get("editor"):
        return
    db.salvar_config(CHAVE_EXEMPLO_EM_ANDAMENTO, {})
    try:
        desde = datetime.fromisoformat(anotado.get("desde", ""))
    except ValueError:
        return
    if datetime.now(fuso_horario) - desde > EXEMPLO_INTERROMPIDO_RECENTE:
        return
    editor = EDITOR_DE_ANTES.get(anotado["editor"], anotado["editor"])
    editor = editor if editor in BOTAO_DO_EDITOR else 1
    try:
        await bot_instance.send_message(
            ADMIN_ID, f"⚠️ O exemplo do {NOME_DO_EDITOR[editor]} foi interrompido por uma atualização do bot "
                      f"e não chegou. Toque de novo em {BOTAO_DO_EDITOR[editor]}.")
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] Aviso do exemplo interrompido não saiu: {type(e).__name__}")


async def mostrar_edicao(message, state):
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    config = ler_config()
    await message.answer(texto_edicao(config), parse_mode="HTML", reply_markup=teclado_edicao(config))


@router.message(F.text.in_([BOTAO_EDICAO, BOTAO_VOLTAR_EDICAO]), StateFilter("*"))
async def edicao_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_edicao(message, state)


@router.message(F.text.in_([BOTAO_LIGAR_EDICAO, BOTAO_DESLIGAR_EDICAO]), StateFilter("*"))
async def ligar_edicao_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    ligar = message.text == BOTAO_LIGAR_EDICAO
    alterar_config(edicao_ligada=ligar)
    registro_processos.registrar("shopee_video", "edição do vídeo: painel", "ligada" if ligar else "desligada", ok=True)
    logger.info(f"✂️ [Shopee Vídeo] Edição dos vídeos {'ligada' if ligar else 'desligada'} pelo painel.")
    await mostrar_edicao(message, state)


async def mostrar_itens(message, state):
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    config = ler_config()
    await message.answer(texto_itens(config), parse_mode="HTML", reply_markup=teclado_itens(config))


@router.message(F.text.in_([BOTAO_ITENS, BOTAO_VOLTAR_ITENS]), StateFilter("*"))
async def itens_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_itens(message, state)


def alterar_itens(**mudancas):
    """
    Grava a escolha de um item do vídeo (P192 1) junto das outras, sem perder o que o robô gravar na mesma
    chave ao mesmo tempo.
    """
    def alterar(dados):
        escolhas = edicao_video.escolhas_certas(dados.get(edicao_video.CHAVE_DAS_ESCOLHAS))
        escolhas.update(mudancas)
        dados[edicao_video.CHAVE_DAS_ESCOLHAS] = escolhas
    db.atualizar_config(CHAVE_CONFIG, alterar)


@router.message(F.text.in_(list(LADOS_DOS_BOTOES)), StateFilter("*"))
async def lado_da_miniatura_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    lado = LADOS_DOS_BOTOES[message.text]
    alterar_itens(miniatura=lado)
    registro_processos.registrar("shopee_video", PROCESSO_DOS_ITENS, f"miniatura: {lado}", ok=True)
    logger.info(f"🧩 [Shopee Vídeo] Miniatura dos vídeos: {lado}.")
    await mostrar_itens(message, state)


@router.message(F.text.in_(list(BOTOES_DE_LIGAR)), StateFilter("*"))
async def ligar_item_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    chave, ligar = BOTOES_DE_LIGAR[message.text]
    alterar_itens(**{chave: ligar})
    registro_processos.registrar("shopee_video", PROCESSO_DOS_ITENS, f"{chave}: {'com' if ligar else 'sem'}",
                                 ok=True)
    logger.info(f"🧩 [Shopee Vídeo] Item dos vídeos ({chave}) {'ligado' if ligar else 'desligado'} pelo painel.")
    await mostrar_itens(message, state)


@router.message(F.text == BOTAO_COR_DO_DESTAQUE, StateFilter("*"))
async def pedir_cor_do_destaque(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    await message.answer(texto_cores(ler_config()), parse_mode="HTML", reply_markup=teclado_cores())


@router.message(F.text.in_(list(BOTOES_DAS_CORES)), StateFilter("*"))
async def salvar_cor_do_destaque(message: types.Message, state: FSMContext):
    if not _admin(message): return
    cor = BOTOES_DAS_CORES[message.text]
    alterar_itens(cor=cor)
    registro_processos.registrar("shopee_video", PROCESSO_DOS_ITENS, f"cor: {cor}", ok=True)
    logger.info(f"🎨 [Shopee Vídeo] Cor da moldura: {cor}.")
    await mostrar_itens(message, state)


async def mostrar_capa(message, state):
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    config = ler_config()
    await message.answer(texto_capa(config, robo.medicao_da_capa()), parse_mode="HTML",
                         reply_markup=teclado_capa(config))


@router.message(F.text == BOTAO_CAPA, StateFilter("*"))
async def capa_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_capa(message, state)


@router.message(F.text.in_([BOTAO_LIGAR_CAPA, BOTAO_DESLIGAR_CAPA]), StateFilter("*"))
async def ligar_capa_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    ligar = message.text == BOTAO_LIGAR_CAPA
    mudancas = {edicao_video.CHAVE_DA_CAPA: ligar}
    if ligar:
        # O começo da comparação de 7 dias (P76): o checkup e o Claude contam daqui.
        mudancas["capa_com_chamada_desde"] = datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")
    alterar_config(**mudancas)
    registro_processos.registrar("shopee_video", "edição do vídeo: capa com chamada",
                                 "ligada" if ligar else "desligada", ok=True)
    logger.info(f"🏷️ [Shopee Vídeo] Capa com chamada {'ligada' if ligar else 'desligada'} pelo painel.")
    await mostrar_capa(message, state)


LEGENDA_DA_ABERTURA = (
    "🎬 <b>O começo do vídeo</b> (os 2 primeiros segundos, sem o app por cima): o 1º quadro é a capa da grade "
    f"e, em {str(edicao_video.PASSAGEM_DA_CAPA).replace('.', ',')} s, ela se desfaz na capa do vídeo aberto, "
    "sem o pulo de uma para a outra (P175). O Giro, que o robô põe no app, continua.")


def legenda_do_exemplo_da_capa(nome, chamada):
    return (f"🏷️ <b>Exemplo da capa com chamada</b> (não foi postado): {html_escape(nome)}.\n"
            "1ª foto: a capa inteira, no 1º quadro do vídeo, que a grade usa. 2ª foto: o pedaço que a grade do "
            "seu perfil mostra. 3ª foto: o que aparece com o vídeo aberto, no resto dos 2 primeiros segundos.\n"
            f"✍️ Chamada (a vantagem que a IA viu no vídeo, em poucas palavras): “{html_escape(chamada)}”\n"
            "🔢 O número de visualizações fica embaixo, em cima da foto, longe da frase (embaixo, só o fio fino), e a "
            "sacolinha da Shopee, na faixa de cima, à direita da frase: nenhum deles cobre a chamada.\n"
            f"Toque de novo em {BOTAO_EXEMPLO_DA_CAPA} para ver outro vídeo.")


@router.message(F.text == BOTAO_EXEMPLO_DA_CAPA, StateFilter("*"))
async def exemplo_capa_handler(message: types.Message, state: FSMContext):
    """O exemplo da capa com chamada no privado, um exemplo da edição de cada vez."""
    if not _admin(message): return
    if _exemplo_da_edicao.locked():
        await message.answer("⏳ Um exemplo da edição já está sendo montado. Ele chega aqui em instantes.")
        return
    antes = await state.get_state()
    async with _exemplo_da_edicao:
        await message.answer("⏳ Montando o exemplo da capa com chamada com o próximo vídeo que o robô pegaria (a IA "
                             "vê o vídeo para escrever a vantagem). Leva até uns 2 minutos.")
        try:
            nome, motivo, exemplo = await asyncio.to_thread(edicao_video.exemplo_capa)
        except Exception as e:
            nome, motivo, exemplo = None, f"erro ({type(e).__name__})", None
        registro_processos.registrar("shopee_video", "edição do vídeo: exemplo da capa",
                                     "mandado" if nome else "não saiu", motivo, ok=bool(nome))
        if not nome:
            await message.answer(f"⚠️ O exemplo da capa com chamada não saiu: {html_escape(motivo)}.",
                                 parse_mode="HTML")
            return
        with tempfile.TemporaryDirectory() as pasta:
            caminhos = []
            # A do vídeo aberto (P129) vai por último, quando saiu.
            for parte in ("capa", "grade", "video"):
                if not exemplo.get(parte):
                    continue
                caminhos.append(os.path.join(pasta, f"{parte}.png"))
                with open(caminhos[-1], "wb") as arquivo:
                    arquivo.write(exemplo[parte])
            await message.answer_media_group([
                InputMediaPhoto(media=FSInputFile(caminhos[0]), parse_mode="HTML",
                                caption=legenda_do_exemplo_da_capa(nome, exemplo["chamada"]))]
                + [InputMediaPhoto(media=FSInputFile(caminho)) for caminho in caminhos[1:]])
            if exemplo.get("abertura"):
                # O começo do vídeo, com a passagem de uma capa para a outra (P175 1).
                caminho = os.path.join(pasta, "abertura.mp4")
                with open(caminho, "wb") as arquivo:
                    arquivo.write(exemplo["abertura"])
                await message.answer_video(FSInputFile(caminho), caption=LEGENDA_DA_ABERTURA, parse_mode="HTML",
                                           **await videos.para_o_telegram(caminho))
    await _de_volta_ao_menu_do_robo(state, antes)


async def _de_volta_ao_menu_do_robo(state, antes):
    """
    Depois de um exemplo da edição, a conversa volta ao menu do robô, mas só se o Rafael continua no passo em que
    pediu o exemplo: ele leva minutos, e os outros botões funcionam enquanto ele é montado (pergunta do Rafael,
    16/11). O passo em que ele entrou nesse meio tempo (o código do pareamento, a recusa de um rascunho) continua
    esperando a resposta dele.
    """
    if await state.get_state() == antes:
        await state.set_state(ShopeeVideoFluxo.menu_robo)


# Como está o vídeo de IA do dia, pelo andamento da produção (flow_shopee_video).
SITUACOES_DO_VIDEO_DE_IA = {
    "escolhido": "começou e não terminou (a rodada caiu no meio); tenta de novo",
    "parou": "parou antes do Gerar (nenhum crédito gasto); tenta de novo hoje",
    "sem foto": "a IA não achou boa a foto dos produtos que olhou (nenhum crédito gasto); tenta de novo hoje com os "
                "próximos da lista",
    "sem produto": "nenhum produto da lista da Shopee serviu (nota 4,5 ou mais, pagando o mínimo, sem post nem "
                   "vídeo de IA nos últimos 7 dias e com a foto boa para o vídeo)",
    "gerando": "gerado no Flow; falta terminar e baixar, na próxima rodada",
    "estendendo": "os 8 s gerados e o Estender tocado no Flow; falta baixar os 16 s, na próxima rodada",
    "baixado": "baixado; falta a conferência da IA",
    "pronto": "pronto: vira o próximo rascunho do plano do dia",
    "descartado": "não virou rascunho (a IA viu outro produto no vídeo, ou o vídeo não chegou do Flow)",
    "usado": "virou rascunho",
    "desistiu": "não virou rascunho (o celular ou o app falharam em todas as tentativas)",
    "sem créditos": "sem créditos do Google Flow para o vídeo (nada foi gasto): os rascunhos saem dos vídeos dos "
                    "grupos, e o robô confere o saldo de novo a cada 2 h, até o crédito voltar",
}


def linha_do_video_de_ia_de_hoje(agora=None):
    """O que aconteceu com o vídeo de IA mais recente (P232 1), numa linha."""
    atual = robo.flow.producao()
    if not atual.get("estado"):
        return "ainda não fez nenhum"
    dia = atual.get("data") or ""
    hoje = robo.agora_br(agora).strftime("%Y-%m-%d")
    quando = "hoje" if dia == hoje else f"o de {dia[8:10]}/{dia[5:7]}"
    return f"{quando}: {SITUACOES_DO_VIDEO_DE_IA.get(atual['estado'], atual['estado'])}"


def limite_dos_videos_de_ia():
    """
    A regra dos vídeos de IA por dia, na tela do Vídeo de IA ✨ (VIDEOS_DE_IA_POR_DIA; P232 1, P243 e P247 1), com o
    custo do vídeo de agora (a propaganda de TV de 8 s, P269 3).
    """
    limite, custo = robo.VIDEOS_DE_IA_POR_DIA, robo.flow.custo_do_video_de_ia()
    gratis = robo.flow.CREDITOS_GRATIS_DO_DIA
    pedido = f"{BOTAO_PREPARAR} → {BOTAO_PREPARAR_DE_IA}"
    if limite is None:
        return (f"Além do vídeo do robô, cada {pedido} faz mais um ({custo} créditos cada; passando dos {gratis} "
                "grátis do dia, saem do plano)")
    if limite == 1:
        return f"Nunca mais de um vídeo por dia (o {pedido} só adianta o de hoje)"
    texto = f"No máximo {limite} vídeos de IA por dia, contando o do robô e os que você pede em {pedido}"
    if limite * custo > gratis:
        texto += f" ({custo} créditos cada; passando dos {gratis} grátis do dia, os outros saem do plano)"
    return texto


def texto_video_ia(config, agora=None):
    """
    A tela do Vídeo de IA ✨. Escolhas do Rafael (15/11, P232 1 e P234 1; 17/11, P247 1; 18/11, P252 1; 19/11, P256 2 e
    P260 1; 20/11, P262; 21/11, P269 3; 22/11, P278 1): DECISOES.md, Shopee Vídeo.
    """
    (modelo, custo_curto), custo = robo.flow.MODELO_DA_PRODUCAO, robo.flow.CUSTO_DA_PRODUCAO
    gratis = robo.flow.CREDITOS_GRATIS_DO_DIA
    if robo.flow.SO_A_PROPAGANDA_NA_PRODUCAO:
        # Escolhas do Rafael (21/11, P269 3): todo vídeo de IA é a propaganda de TV de 8 s; (22/11, P278 1) com um dos
        # personagens ou só com o produto, que a IA escolhe pelo produto.
        # E, desde 25/12/2026, com um roteiro sorteado, o de sempre ou um dos outros.
        formato = (
            "um vídeo de 8 s feito por IA com cara de propaganda de TV: o produto em planos de cinema e um locutor em "
            "off, sem ninguém falando para a câmera. O roteiro é sorteado, sem repetir os últimos: o de sempre (o "
            "produto surge, alguém usa e ele sozinho no fim), "
            f"{', '.join(robo.flow.roteiros_do_flow.nomes())}; a luz, a voz e a trilha também mudam. A IA escolhe pelo "
            "produto se o comercial mostra uma pessoa usando o produto, sem falar (uma nova a cada vídeo, de quem usa "
            "aquele produto; o vídeo começa por uma imagem dela com ele, feita no modo Imagem do Flow, sem crédito, e "
            f"conferida pela IA), ou só o produto, pela foto do anúncio. É um Gerar só no {modelo} ({custo_curto} "
            f"créditos, dentro dos {gratis} grátis do dia).")
        roteiro = (f"escreve o pedido e a fala do locutor (até {robo.flow.PALAVRAS_DO_LOCUTOR_CURTO} palavras, para "
                   "caber nos 8 s)")
        silencio = "A propaganda fica sempre inteira, sem cortar o silêncio."
    else:
        formato = (
            "um vídeo feito por IA, de 8 ou 16 s: a IA escolhe pelo produto o formato e a duração (na dúvida, 8 s, que "
            "prendem mais). Pode ser uma pessoa vendendo o produto do começo ao fim (o gancho, as vantagens de perto e "
            "a chamada), só as mãos usando o produto com uma voz contando, o unboxing (só as mãos abrindo a caixa, "
            "nunca dois seguidos), a comédia (o personagem numa situação engraçada com o produto e depois vendendo, no "
            "máximo 1 a cada 3) ou a propaganda de TV (8 s com cara de comercial: o produto em planos de cinema e um "
            "locutor em off). Quem vende ou faz a comédia é um dos personagens que você aprovou: o vídeo começa por "
            "uma imagem dele com o produto, feita no modo Imagem do Flow, sem crédito, e conferida pela IA; sem ela, "
            f"sai pela foto do anúncio. No {modelo}, o de 8 s é um Gerar só ({custo_curto} créditos) e o de 16 s, os "
            f"8 s gerados e mais 8 s do Estender ({custo} créditos), dentro dos {gratis} grátis do dia.")
        roteiro = "escreve o pedido e a fala (a pessoa só segura, vira e aponta o produto, no mesmo lugar)"
        silencio = ("O silêncio de mais de 1 s é cortado, ou o vídeo fica inteiro, com o porquê no rascunho (a "
                    "propaganda de TV fica sempre inteira).")
    ligado = robo.video_de_ia_ligado(config)
    minimo = robo.assistente._reais(robo.MINIMO_POR_VENDA)
    segundo_nivel = robo.texto_dos_filtros(robo.filtros_do_video_de_ia(config))
    nota = f"{robo.NOTA_MINIMA_DO_VIDEO_DE_IA:.1f}".replace(".", ",")
    return (
        "✨ <b>Vídeo de IA</b>\n"
        f"Uma vez por dia, o robô faz no Google Flow (no Motorola, com a sua conta Pro) {formato} O produto vem "
        "da própria Shopee, sem depender dos "
        "vídeos da fonte, em 2 níveis. No 1º, entre os produtos em alta (sem essa lista, os mais vendidos dos nichos "
        "dos seus Achadinhos) e os do mesmo tipo dos que já venderam pelos seus vídeos (que contam como se pagassem 50% "
        f"a mais), ficam os de nota {nota} ou mais, que pagam pelo menos {minimo} por venda, "
        f"{robo.SEM_POST_NEM_VIDEO_DE_IA}. No 2º, desses, vêm primeiro os que {segundo_nivel} (os que poucos afiliados "
        "divulgam), e o robô pega o que paga mais por venda entre eles; se nenhum deles servir, vale o 1º nível: o "
        f"que paga mais por venda, já sem os pedidos que costumam ser cancelados no preço dele. A IA olha a foto do anúncio antes (se não servir, vai para o próximo), {roteiro} e "
        "confere o vídeo pronto com a foto; o servidor ouve a fala, e o rascunho avisa se ela saiu embolada ou "
        f"cortada. {silencio} Ele vira um dos rascunhos do dia, no lugar de um da fonte, com "
        f"a nossa edição, os produtos e o Rótulo de IA ligado, e chega em {BOTAO_RASCUNHOS} para você aprovar (com a "
        f"{BOTAO_APROVACAO} desligada, vai ao ar sozinho). Se a IA "
        f"vir outro produto no vídeo, ele não vira rascunho. {limite_dos_videos_de_ia()}.\n\n"
        f"Agora: {'✅ <b>ligado</b>' if ligado else '⏸️ <b>desligado</b> (o robô não faz nem usa o vídeo de IA)'}\n"
        f"Último: {html_escape(linha_do_video_de_ia_de_hoje(agora))}\n\n"
        "<b>O que cada botão faz</b>\n"
        f"✅ <b>{BOTAO_LIGAR_VIDEO_IA}</b> / ⏸️ <b>{BOTAO_DESLIGAR_VIDEO_IA}</b>: liga ou desliga o vídeo de IA dos "
        "próximos rascunhos (os já salvos ficam como estão).\n"
        f"📦 <b>{BOTAO_VENDIDOS_VIDEO_IA}</b>, 💲 <b>{BOTAO_PRECO_VIDEO_IA}</b> e 🕵️ <b>{BOTAO_CANAIS_VIDEO_IA}</b>: "
        "mudam os números do 2º nível, um de cada vez; o novo vale a partir da próxima escolha do produto.\n"
        f"🔙 <b>{BOTAO_VOLTAR_ROBO}</b>: volta à tela do Robô Automático."
    )


async def mostrar_video_ia(message, state):
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    config = ler_config()
    await message.answer(texto_video_ia(config), parse_mode="HTML", reply_markup=teclado_video_ia(config))


@router.message(F.text == BOTAO_VIDEO_IA, StateFilter("*"))
async def video_ia_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_video_ia(message, state)


@router.message(F.text.in_([BOTAO_LIGAR_VIDEO_IA, BOTAO_DESLIGAR_VIDEO_IA]), StateFilter("*"))
async def ligar_video_ia_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    ligar = message.text == BOTAO_LIGAR_VIDEO_IA
    alterar_config(robo_video_ia=ligar)
    registro_processos.registrar("shopee_video", PROCESSO_DO_VIDEO_DE_IA,
                                 "ligado no painel" if ligar else "desligado no painel", ok=True)
    logger.info(f"✨ [Shopee Vídeo] Vídeo de IA {'ligado' if ligar else 'desligado'} pelo painel.")
    await mostrar_video_ia(message, state)


def _milhar(numero):
    return f"{int(numero):,}".replace(",", ".")


def _preco_escrito(valor):
    """O preço como o Rafael escreve, sem o R$ (20 ou 19,90): o exemplo da pergunta."""
    return f"{float(valor):.2f}".replace(".", ",").removesuffix(",00")


def _valor_do_filtro(chave, valor):
    """O número de um filtro do 2º nível (P252 1) para mostrar."""
    if chave == "video_ia_preco_minimo":
        return robo.assistente._reais(float(valor))
    return _milhar(valor)


def pergunta_do_filtro(chave, atual, exemplo):
    """A pergunta de um número do 2º nível da escolha do produto do vídeo de IA (P252 1)."""
    agora = f"Agora: <b>{_valor_do_filtro(chave, atual)}</b>."
    if chave == "video_ia_vendidos_minimos":
        return ("📦 <b>Vendidos mínimos</b> (2º nível do vídeo de IA): ficam os produtos que já venderam pelo menos "
                f"este tanto, o total que a Shopee mostra no anúncio. {agora}\n\n"
                f"Mande o novo número (ex.: <code>{exemplo}</code>); <code>0</code> tira este corte.")
    if chave == "video_ia_preco_minimo":
        return ("💲 <b>Preço mínimo</b> (2º nível do vídeo de IA): ficam os produtos que custam a partir deste preço, "
                f"o \"a partir de\" do anúncio, sem preço máximo. {agora}\n\n"
                f"Mande o novo preço em reais (ex.: <code>{exemplo}</code>); <code>0</code> tira este corte.")
    return ("🕵️ <b>Canais do Espião</b> (2º nível do vídeo de IA): ficam os produtos que apareceram em até este "
            f"número de canais do Espião nos últimos {robo.tendencia.DIAS_DO_ESPIAO} dias, os que poucos afiliados "
            f"divulgam. {agora}\n\n"
            f"Mande o novo número (ex.: <code>{exemplo}</code>); <code>0</code> deixa só os que o Espião não viu.")


def interpretar_filtro(chave, texto):
    """O número mandado para um filtro do 2º nível (P252 1): 1000 ou 1.000; 20, 19,90 ou R$ 20. None se não serve."""
    texto = (texto or "").upper().replace("R$", "").strip()
    if chave == "video_ia_preco_minimo":
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        elif re.fullmatch(r"\d{1,3}(\.\d{3})+", texto):
            texto = texto.replace(".", "")
        return float(texto) if re.fullmatch(r"\d{1,6}(\.\d{1,2})?", texto) else None
    texto = texto.replace(".", "")
    digitos = 7 if chave == "video_ia_vendidos_minimos" else 3
    return int(texto) if re.fullmatch(rf"\d{{1,{digitos}}}", texto) else None


@router.message(F.text.in_(list(FILTROS_DO_PAINEL)), StateFilter("*"))
async def filtro_video_ia_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    chave, nome, padrao = FILTROS_DO_PAINEL[message.text]
    atual = robo.filtros_do_video_de_ia(ler_config())[chave]
    escrito = _preco_escrito(atual) if chave == "video_ia_preco_minimo" else str(int(atual))
    await state.set_state(ShopeeVideoFluxo.aguardando_filtro_video_ia)
    await state.update_data(filtro_video_ia=message.text)
    await message.answer(pergunta_do_filtro(chave, atual, exemplos.exemplo(nome, padrao, escrito)), parse_mode="HTML",
                         reply_markup=teclado_cancelar)


def rotulo_aprovacao(config):
    """A aprovação dos rascunhos na tela do robô (pedido de 18/11)."""
    if robo.aprovacao_ligada(config):
        return "✅ <b>ligada</b> (todo rascunho espera você)"
    return "⏸️ <b>desligada</b> (o robô posta sozinho cada rascunho novo)"


def linha_dos_pontos_e_do_bloqueio(agora=None):
    """Os pontos de penalidade de agora e com quantos a Shopee bloqueia os posts (apelacoes.BANIMENTOS)."""
    pontos = apelacoes.pontos_de_agora(robo.ler_estado(), agora)
    proximos = sorted((limite, dias) for limite, dias in apelacoes.BANIMENTOS if limite > pontos)
    texto = f"Hoje a conta tem <b>{pontos}</b> ponto(s) de penalidade"
    if proximos:
        limite, dias = proximos[0]
        texto += f" (com {limite}, a Shopee bloqueia os posts {'de vez' if dias is None else f'por {dias} dias'})"
    return texto + "."


def texto_aprovacao(config, agora=None):
    """A tela da Aprovação 👍. Pedido do Rafael (18/11): DECISOES.md, Shopee Vídeo."""
    return (
        "👍 <b>Aprovação dos rascunhos</b>\n"
        f"Ligada (o padrão), todo rascunho que o robô salva no celular espera você em {BOTAO_RASCUNHOS} (aprovar, "
        f"recusar, {BOTAO_TIRAR} ou {BOTAO_EDITAR}), e nada vai ao ar sem o seu Aprovar. Desligada, o robô aprova "
        "sozinho cada rascunho novo logo depois de salvar, e ele vai ao ar como depois do seu Aprovar: no Horário do "
        f"Robô, um de cada vez, com pelo menos {robo.ESPACO_MINIMO} min entre um post e outro. Você recebe aqui o "
        "aviso de cada um, com a hora, e depois o link do post. Vale para todos os rascunhos novos, também o do "
        f"vídeo de IA e os do {BOTAO_PREPARAR}. O que o robô aprovou sozinho e não consegue ir ao ar em "
        f"{robo.TENTATIVAS_DE_POSTAR} tentativas é recusado sozinho: sai do celular, e o de hoje dá lugar a outro "
        "vídeo, como no Recusar (P254 3); o que você aprovou volta para você. Para segurar os aprovados, o Pausar "
        "Postagem ⏸️ do robô.\n\n"
        f"Agora: {rotulo_aprovacao(config)}\n"
        f"📝 Esperando a sua aprovação: <b>{len(robo.esperando_aprovacao())}</b> | ✅ Aprovados na fila: "
        f"<b>{len(robo.listar('aprovado'))}</b>\n"
        f"{linha_dos_pontos_e_do_bloqueio(agora)}\n\n"
        "<b>O que cada botão faz</b>\n"
        f"⏸️ <b>{BOTAO_DESLIGAR_APROVACAO}</b>: depois de confirmar, os próximos rascunhos vão ao ar sozinhos; você "
        "escolhe também o que fazer com os que já esperam.\n"
        f"✅ <b>{BOTAO_LIGAR_APROVACAO}</b>: na hora, os próximos rascunhos voltam a esperar você (os já aprovados "
        f"continuam em {BOTAO_APROVADOS}).\n"
        f"🔙 <b>{BOTAO_VOLTAR_ROBO}</b>: volta à tela do Robô Automático."
    )


async def mostrar_aprovacao(message, state):
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    config = ler_config()
    await message.answer(texto_aprovacao(config), parse_mode="HTML", reply_markup=teclado_aprovacao(config))


@router.message(F.text == BOTAO_APROVACAO, StateFilter("*"))
async def aprovacao_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_aprovacao(message, state)


@router.message(F.text == BOTAO_LIGAR_APROVACAO, StateFilter("*"))
async def ligar_aprovacao_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    alterar_config(robo_aprovacao=True)
    registro_processos.registrar("shopee_video", PROCESSO_DA_APROVACAO, "ligada no painel", ok=True)
    logger.info("👍 [Shopee Vídeo] Aprovação dos rascunhos ligada pelo painel.")
    await message.answer(f"✅ Aprovação <b>ligada</b>: os próximos rascunhos esperam você em {BOTAO_RASCUNHOS}. Os já "
                         f"aprovados continuam em {BOTAO_APROVADOS}.", parse_mode="HTML")
    await mostrar_aprovacao(message, state)


@router.message(F.text == BOTAO_DESLIGAR_APROVACAO, StateFilter("*"))
async def pedir_desligar_aprovacao(message: types.Message, state: FSMContext):
    if not _admin(message): return
    esperando = [r for r in robo.esperando_aprovacao() if not r.get("versao_de")]
    pergunta = ("⚠️ <b>Desligar a aprovação?</b> Daqui em diante, cada rascunho novo vai ao ar sozinho, sem esperar "
                "você: o robô aprova logo depois de salvar no celular e posta no Horário do Robô, um de cada vez, com "
                f"pelo menos {robo.ESPACO_MINIMO} min entre um post e outro. O que não conseguir ir ao ar em "
                f"{robo.TENTATIVAS_DE_POSTAR} tentativas, o robô recusa sozinho, e ele sai do celular. "
                f"{linha_dos_pontos_e_do_bloqueio()}")
    if esperando:
        um = len(esperando) == 1
        quais = "o rascunho que já espera" if um else "os <b>" + str(len(esperando)) + "</b> rascunhos que já esperam"
        pergunta += (f"\n\nE {quais} você em {BOTAO_RASCUNHOS}? <b>{BOTAO_DESLIGAR_E_APROVAR}</b>: o robô aprova "
                     f"{'ele' if um else 'todos'} agora. <b>{BOTAO_DESLIGAR_SO_NOVOS}</b>: "
                     f"{'ele continua' if um else 'eles continuam'} esperando você, e só os novos vão sozinhos.")
        linhas = [[KeyboardButton(text=BOTAO_DESLIGAR_E_APROVAR)], [KeyboardButton(text=BOTAO_DESLIGAR_SO_NOVOS)]]
    else:
        linhas = [[KeyboardButton(text=BOTAO_CONFIRMAR_DESLIGAR)]]
    await message.answer(pergunta, parse_mode="HTML",
                         reply_markup=montar_teclado(linhas + [[KeyboardButton(text="Cancelar ❌")]]))
    await state.set_state(ShopeeVideoFluxo.aguardando_confirmacao_aprovacao)


@router.message(ShopeeVideoFluxo.aguardando_confirmacao_aprovacao,
                F.text.in_([BOTAO_DESLIGAR_E_APROVAR, BOTAO_DESLIGAR_SO_NOVOS, BOTAO_CONFIRMAR_DESLIGAR]))
async def desligar_aprovacao(message: types.Message, state: FSMContext):
    """
    Desliga a aprovação: os rascunhos novos vão ao ar sozinhos (robo.aprovar_sozinho). Com o Aprovar Também os
    que Esperam, o robô aprova agora os que já esperavam, como no Aprovar de cada um, e eles contam como aprovados
    sozinhos (P254 3); a versão de antes de um rascunho editado, que só se recusa, fica. Pedido do Rafael (18/11):
    DECISOES.md, Shopee Vídeo.
    """
    if not _admin(message): return
    alterar_config(robo_aprovacao=False)
    aprovados = []
    if message.text == BOTAO_DESLIGAR_E_APROVAR:
        for rascunho in robo.esperando_aprovacao():
            if not rascunho.get("versao_de"):
                aprovados.append(robo.aprovar(rascunho["id"], por=robo.APROVADO_PELO_ROBO))
    detalhe = (f"{len(aprovados)} que esperavam aprovados" if message.text == BOTAO_DESLIGAR_E_APROVAR
               else "os que esperavam continuam esperando" if message.text == BOTAO_DESLIGAR_SO_NOVOS
               else "nenhum esperando")
    registro_processos.registrar("shopee_video", PROCESSO_DA_APROVACAO, "desligada no painel", detalhe, ok=True)
    logger.info(f"👍 [Shopee Vídeo] Aprovação dos rascunhos desligada pelo painel ({detalhe}).")
    texto = ("⏸️ Aprovação <b>desligada</b>: daqui em diante, cada rascunho novo vai ao ar sozinho, e o aviso de "
             "cada um chega aqui, com a hora.")
    horas = sorted(hora for hora in aprovados if hora)
    if aprovados:
        texto += (" O rascunho que esperava foi aprovado" if len(aprovados) == 1
                  else " Os " + str(len(aprovados)) + " que esperavam foram aprovados")
        texto += (f": o 1º vai ao ar por volta de <b>{_data_curta(horas[0])}</b>, em {BOTAO_APROVADOS}." if horas
                  else ".")
    await message.answer(texto, parse_mode="HTML")
    await mostrar_aprovacao(message, state)


async def mostrar_produtos_a_mais(message, state):
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    config = ler_config()
    await message.answer(texto_produtos_a_mais(config), parse_mode="HTML", reply_markup=teclado_produtos_a_mais(config))


@router.message(F.text == BOTAO_PRODUTOS_A_MAIS, StateFilter("*"))
async def produtos_a_mais_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_produtos_a_mais(message, state)


@router.message(F.text.in_([BOTAO_LIGAR_A_MAIS, BOTAO_DESLIGAR_A_MAIS]), StateFilter("*"))
async def ligar_produtos_a_mais_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    ligar = message.text == BOTAO_LIGAR_A_MAIS
    alterar_config(robo_produtos_a_mais=ligar, robo_produtos_a_mais_parados=None, robo_produtos_a_mais_parados_em=None)
    registro_processos.registrar("shopee_video", PROCESSO_DOS_ESPACOS,
                                 "ligados no painel" if ligar else "desligados no painel", ok=True)
    logger.info(f"🛍️ [Shopee Vídeo] Produtos a mais {'ligados' if ligar else 'desligados'} pelo painel.")
    await mostrar_produtos_a_mais(message, state)


def _segundos(valor):
    return f"{valor:.0f} s".replace(".", ",")


def _tempo_da_foto():
    """Os segundos da foto do começo do vídeo editado como se escrevem (1,5; P221 1)."""
    return f"{edicao_video.SEGUNDOS_DA_FOTO:g}".replace(".", ",")


def _linha_dos_textos(textos):
    return "🔤 Textos na tela: " + ", ".join(f"“{html_escape(t)}”" for t in textos)


def _linha_do_lugar(resumo, com_textos):
    """
    [a linha do lugar dos textos na legenda do exemplo], ou [] sem nada a dizer: o lugar fixo, no alto, ao lado
    da miniatura (P220 1), e quantos textos não entraram por cobrir, na hora deles, o que o criador pôs por cima,
    o produto ou um rosto.
    """
    fora = resumo.get("nao_entraram") or {}
    if not com_textos:
        if resumo.get("texto_no_video"):
            return ["📍 Sem as nossas legendas: o vídeo já tem texto próprio na tela."]
        if fora:
            return ["📍 Sem texto na tela: na hora de cada texto, o lugar fixo dele (no alto, ao lado da miniatura) "
                    "cobria o produto, um rosto ou o que o criador pôs por cima."]
        return []
    if resumo.get("lugar") != edicao_video.LUGAR_PADRAO:
        return []
    de_fora = ""
    if fora:
        de_fora = (f"; não entraram: {fora.get('pelo_criador', 0)} pelo que o criador pôs por cima, "
                   f"{fora.get('pelo_produto', 0)} pelo produto ou um rosto")
    return ["📍 Lugar do texto: no alto, ao lado da miniatura (fixo"
            + ("; a IA conferiu o produto e o rosto)" if resumo.get("lugar_da_ia")
               else "; a IA não disse onde estão o produto e o rosto)") + de_fora]


def _momento(segundos):
    return f"{segundos:.1f} s".replace(".", ",")


def _tamanho_da_versao(versoes, indice, inteiro):
    """O fim da linha do tamanho na legenda: ": o vídeo inteiro" ou ": N% do vídeo completo" (e ", a mais curta")."""
    remontado = versoes[indice].get("remontado", 0)
    if not inteiro or not versoes[indice].get("curta"):
        return ": o vídeo inteiro" if inteiro else ""
    mais_curta = len(versoes) > 1 and remontado <= min(v.get("remontado", 0) for v in versoes)
    return f": {round(100 * remontado / inteiro)}% do vídeo completo" + (", a mais curta" if mais_curta else "")


def _linhas_da_remontagem(remontagem):
    """O que a remontagem das versões muda no vídeo original (números), para a legenda."""
    linhas = []
    cortado = remontagem.get("cortado", 0)
    linhas.append(f"✂️ Partes paradas tiradas: {_segundos(cortado)}" if cortado >= 0.5
                  else "✂️ Nenhuma parte parada para tirar")
    linhas.append(f"⏩ Trechos acelerados: {remontagem.get('acelerados', 0)} | "
                  f"🐢 Em câmera lenta: {remontagem.get('camera_lenta', 0)}")
    if remontagem.get("com_fala", 0) >= 0.5:
        linhas.append(f"🗣️ Com fala, ficou inteiro e na velocidade normal: {_segundos(remontagem['com_fala'])}")
    return linhas


def _linha_do_original(editor):
    """A linha que explica o 1º vídeo do exemplo: o original, sem cortes (pedido do Rafael, 28/10)."""
    edicoes = "a foto no começo, a miniatura e a seta" + (", e as legendas" if editor == 2 else "")
    return ("Inteiro, na ordem e na velocidade dele, sem cortes; só com as edições que você "
            f"pediu ({edicoes})." + (" É assim que ele vai ao ar." if editor == 2 else ""))


def _titulo_do_video(indice, total, gancho):
    """
    O título no alto da legenda, numa linha só e com uma linha em branco depois (pedido do
    Rafael, vídeo de 28/10, 00:30): o original ou a versão modificada N de M.
    """
    return f"✂️ <b>VERSÃO MODIFICADA {indice} de {total - 1}</b>" if gancho else "🎬 <b>VÍDEO ORIGINAL</b>"


def legenda_das_versoes(nome, resumo, indice, editor):
    """
    A legenda de um vídeo do exemplo do editor (1 ou 2): o completo ou uma versão; a última diz
    também o que vale para todos.
    """
    versoes = resumo["versoes"]
    versao, total = versoes[indice], len(versoes)
    gancho = versao.get("gancho")
    linhas = [_titulo_do_video(indice, total, gancho), "",
              f"{'👀' if editor == 1 else '✨'} Exemplo do {NOME_DO_EDITOR[editor]}, vídeo {indice + 1} de "
              f"{total} (não foi postado): {html_escape(nome)}."]
    if gancho:
        mostra = f" (o que ele mostra: “{html_escape(versao['vantagem'])}”)" if editor == 1 and versao.get("vantagem") else ""
        linhas.append(f"Só no exemplo, não vai ao ar: abre com o trecho de {_momento(gancho[0])} a "
                      f"{_momento(gancho[1])} do vídeo original{mostra}"
                      + (" e segue dali; o que vinha antes vai para o fim" if gancho[0] >= 0.5 else ""))
    else:
        linhas.append(_linha_do_original(editor))
    linhas.append(f"⏱️ {_segundos(versao.get('remontado', 0))} (mais os {_tempo_da_foto()} s da foto)"
                  + _tamanho_da_versao(versoes, indice, resumo.get("inteiro")))
    if gancho:
        linhas += _linhas_da_remontagem(resumo.get("remontagem") or {})
    if versao.get("textos"):
        linhas.append(_linha_dos_textos(versao["textos"]))
    if versao.get("musica"):
        linhas.append(f"🎵 Música de fundo: {versao['musica']} (o vídeo original não tem som)")
    if not gancho and editor == 2 and not resumo.get("textos_da_ia", True):
        linhas.append("⚠️ A IA não escreveu o nome, a vantagem e a chamada desta vez.")
    largura = edicao_video.largura_da_miniatura(resumo.get("miniatura", True))
    # O lado da miniatura é o do painel (Itens do Vídeo 🧩, P192 1), ou o outro canto de cima, quando o do painel
    # tem coisa do criador e o outro está livre (P213 1).
    lado = resumo.get("lado", edicao_video.MINIATURA_A_DIREITA)
    canto = "esquerda" if lado == edicao_video.MINIATURA_A_ESQUERDA else "direita"
    do_painel = resumo.get("lado_do_painel", lado)
    if not gancho and largura and do_painel not in (lado, edicao_video.SEM_MINIATURA):
        linhas.append(f"🖼️ A miniatura foi para o canto de cima à {canto} (neste vídeo e nas versões): o criador já "
                      "tinha posto coisa no canto do painel.")
    if not gancho and lado == edicao_video.SEM_MINIATURA:
        linhas.append(f"🖼️ Sem a nossa miniatura (neste vídeo e nas versões): ela está desligada em {BOTAO_ITENS}.")
    elif not gancho and not largura:
        # Escolha do Rafael (29/10, P81): DECISOES.md, Shopee Vídeo.
        linhas.append("🖼️ Sem a nossa miniatura (neste vídeo e nas versões): o criador já pôs coisa no canto de "
                      f"cima à {canto}.")
    elif not gancho and largura < edicao_video.LARGURA_DA_MINIATURA:
        # Escolha do Rafael (29/10, P97): DECISOES.md, Shopee Vídeo.
        linhas.append(f"🖼️ Miniatura menor ({round(largura * 100 / edicao_video.LARGURA_DA_MINIATURA)}% do tamanho "
                      "de sempre, neste vídeo e nas versões): o criador pôs coisa logo abaixo do canto de cima à "
                      f"{canto}, e a miniatura diminuiu para ficar acima.")
    if indice < total - 1:
        return "\n".join(linhas)
    if total < edicao_video.VERSOES_POR_VIDEO:
        porque = ("a IA não sugeriu momentos diferentes" if not resumo.get("versoes_da_ia")
                  else "onde alguém fala, o vídeo fica inteiro e na ordem" if resumo.get("com_fala", 0) >= 0.5
                  else "os outros momentos ficavam perto demais do começo do vídeo ou de outro momento, ou eram "
                  "curtos demais")
        extras = total - 1
        rendeu = (f"o vídeo original e mais {extras} {'versão modificada' if extras == 1 else 'versões modificadas'}, "
                  "diferentes de verdade" if extras else "só o vídeo original, sem versões modificadas")
        linhas.append(f"🔢 Este vídeo rendeu {rendeu} ({porque}).")
    linhas += _linha_do_lugar(resumo, any(v.get("textos") for v in versoes))
    outro = 2 if editor == 1 else 1
    linhas.append(f"Toque de novo em {BOTAO_DO_EDITOR[editor]} para ver outro vídeo; compare com o "
                  f"{BOTAO_DO_EDITOR[outro]}.")
    return "\n".join(linhas)


async def _mandar_exemplo(message, state, editor):
    """Monta e manda no privado o exemplo do editor (1 ou 2), um exemplo de cada vez."""
    if _exemplo_da_edicao.locked():
        await message.answer("⏳ Um exemplo da edição já está sendo montado. Ele chega aqui em instantes.")
        return
    antes = await state.get_state()
    async with _exemplo_da_edicao:
        await message.answer(f"⏳ Montando o exemplo do {NOME_DO_EDITOR[editor]} com o próximo vídeo que o robô "
                             f"pegaria: o vídeo completo e as versões. Leva até uns {MINUTOS_DO_EXEMPLO[editor]} "
                             "minutos.")
        db.salvar_config(CHAVE_EXEMPLO_EM_ANDAMENTO, {"editor": editor, "desde": datetime.now(fuso_horario).isoformat()})
        try:
            await _montar_e_mandar_exemplo(message, editor)
        finally:
            db.salvar_config(CHAVE_EXEMPLO_EM_ANDAMENTO, {})
    # O texto da Edição dos Vídeos não volta depois do exemplo: ele empurrava os vídeos para
    # cima, e o teclado do painel continua embaixo (pedido do Rafael, vídeo de 28/10, 00:30).
    await _de_volta_ao_menu_do_robo(state, antes)


async def _montar_e_mandar_exemplo(message, editor):
    """O exemplo do editor (1 ou 2) montado e mandado no privado; False quando não saiu (com o aviso)."""
    with tempfile.TemporaryDirectory() as pasta:
        destino = os.path.join(pasta, "exemplo.mp4")
        resumo = None
        try:
            if editor == 1:
                nome, motivo, resumo = await asyncio.to_thread(edicao_video.exemplo_editor_1, destino)
            else:
                nome, motivo, resumo = await asyncio.to_thread(edicao_video.exemplo_editor_2, destino)
        except Exception as e:
            nome, motivo = None, f"erro ({type(e).__name__})"
        if editor == 1:
            registro_processos.registrar("shopee_video", "edição do vídeo: exemplo do editor 1",
                                         "mandado" if nome else "não saiu", motivo, ok=bool(nome))
        else:
            registro_processos.registrar("shopee_video", "edição do vídeo: exemplo do editor 2",
                                         "mandado" if nome else "não saiu", motivo, ok=bool(nome))
        if not nome:
            await message.answer(f"⚠️ O exemplo do {NOME_DO_EDITOR[editor]} não saiu: {html_escape(motivo)}.",
                                 parse_mode="HTML")
            return False
        for indice, versao in enumerate(resumo["versoes"]):
            await message.answer_video(FSInputFile(versao["arquivo"]), supports_streaming=True, parse_mode="HTML",
                                       caption=legenda_das_versoes(nome, resumo, indice, editor),
                                       **await videos.para_o_telegram(versao["arquivo"]))
    return True


@router.message(F.text.in_([BOTAO_EDITOR_1, *BOTOES_ANTIGOS_EDITOR_1]), StateFilter("*"))
async def exemplo_editor_1_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await _mandar_exemplo(message, state, 1)


@router.message(F.text.in_([BOTAO_EDITOR_2, *BOTOES_ANTIGOS_EDITOR_2]), StateFilter("*"))
async def exemplo_editor_2_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await _mandar_exemplo(message, state, 2)


# --- Vídeos por dia ---

@router.message(F.text == "Vídeos por Dia 📦", StateFilter("*"))
async def pedir_faixa(message: types.Message, state: FSMContext):
    if not _admin(message): return
    config = ler_config()
    await message.answer(
        texto_faixa_ou_fixo("Quantos vídeos por dia?", com_exemplos_de_agora(FAIXA_DO_ASSISTENTE, config),
                            config["limite_min"], config["limite_max"], MAXIMO_POR_DIA),
        parse_mode="HTML", reply_markup=teclado_faixa_ou_fixo)
    await state.update_data(tipo_faixa=None)
    await state.set_state(ShopeeVideoFluxo.aguardando_tipo_faixa)



# --- Horário de postagem ---

@router.message(F.text == "Horário de Postagem ⏰", StateFilter("*"))
async def pedir_janela(message: types.Message, state: FSMContext):
    if not _admin(message): return
    config = ler_config()
    await message.answer(
        "Em que horário as postagens podem chegar? Elas se espalham dentro dessa faixa.\n\n"
        f"Envie <code>início-fim</code> (ex.: <code>{exemplo_do_horario(config, False)}</code>) ou toque em Dia Todo.\n"
        f"<i>Hoje está {rotulo_janela(config['inicio'], config['fim'])}.</i>",
        parse_mode="HTML", reply_markup=teclado_janela_dia_todo)
    await state.set_state(ShopeeVideoFluxo.aguardando_janela)



# --- Pausa ---

@router.message(F.text.in_(PAUSA_ASSISTENTE), StateFilter("*"))
async def pedir_pausa(message: types.Message, state: FSMContext):
    if not _admin(message): return
    pausar = message.text.startswith("Pausar")
    await state.update_data(pausar=pausar)
    pergunta = ("⚠️ <b>Pausar</b> o modo assistente? Ele para de mandar postagens até você retomar."
                if pausar else
                "▶️ <b>Retomar</b> o modo assistente? Ele volta a mandar as postagens aqui no seu "
                "privado, dentro do horário e da quantidade do painel.")
    botao = "Confirmar Pausa ✅" if pausar else "Confirmar Retomada ✅"
    teclado = teclado_com_cancelar(botao)
    await message.answer(pergunta, parse_mode="HTML", reply_markup=teclado)
    await state.set_state(ShopeeVideoFluxo.aguardando_confirmacao_pausa)



# --- Enviar 1 agora ---

@router.message(F.text == "Enviar 1 Agora 📤", StateFilter("*"))
async def enviar_agora_handler(message: types.Message, state: FSMContext):
    """Manda uma postagem na hora, mesmo pausado (para testar ou para postar mais uma)."""
    if not _admin(message): return
    if _envio.locked():
        await message.answer("⏳ Já estou preparando uma postagem. Ela chega em instantes.")
        return
    logger.info("📤 Shopee Vídeo: Enviar 1 Agora.")
    await message.answer("⏳ Preparando o vídeo na hora: a IA assiste a ele e escreve o texto, e o servidor edita num "
                         "estilo sorteado (de 2 a 4 min).")
    resultado = await enviar_um(ler_config()["fonte"], na_hora=True)
    if resultado != assistente.MANDADO_NO_PRIVADO:
        await message.answer(f"⚠️ Não mandei: {resultado}.")


# --- Fonte dos vídeos ---

# O que muda em cada fonte, para o Rafael escolher sabendo.
EXPLICACAO_FONTES = (
    "🎞️ <b>De onde o robô puxa os vídeos?</b>\n\n"
    "• <b>Autorais 🎥</b>: feitos para afiliados repostarem (recomendado).\n"
    "• <b>Viral (Espião) 🕵️</b>: vídeos de outros criadores, com os do pack que você comprou; a Shopee não recomenda conteúdo "
    "copiado (diretriz 7.2.1), e a IA pula os com marca d'água de outra plataforma.\n"
    "• <b>Canal Afiliados 📺</b>: os vídeos da fila do seu canal principal.\n"
    "• <b>Grupo Público 📬</b>: os vídeos enviados pelos membros.\n\n"
    "<i>Vale para os próximos envios, inclusive o Enviar 1 Agora.</i>"
)


def teclado_fontes():
    nomes = list(assistente.FONTES.values())
    linhas = [[KeyboardButton(text=nome) for nome in nomes[i:i + 2]] for i in range(0, len(nomes), 2)]
    return montar_teclado(linhas + [[KeyboardButton(text="Cancelar ❌")]])


@router.message(F.text == "Fonte dos Vídeos 🎞️", StateFilter("*"))
async def pedir_fonte(message: types.Message, state: FSMContext):
    if not _admin(message): return
    atual = assistente.FONTES.get(ler_config()["fonte"], "")
    await message.answer(f"{EXPLICACAO_FONTES}\n\nHoje: <b>{atual}</b>.{videos_dos_campeoes.linha_do_painel()}", parse_mode="HTML",
                         reply_markup=teclado_fontes())
    await state.set_state(ShopeeVideoFluxo.aguardando_fonte)


# --- Robô automático ---

@router.message(F.text.in_(PAUSA_ROBO), StateFilter("*"))
async def pedir_pausa_robo(message: types.Message, state: FSMContext):
    if not _admin(message): return
    pausar = message.text.startswith("Pausar")
    pergunta = ("⚠️ <b>Pausar</b> o robô automático? Ele para de preparar rascunhos e de postar os "
                "aprovados até você retomar, e o modo assistente volta a mandar as postagens aqui no "
                "privado. Os rascunhos ficam guardados."
                if pausar else
                "▶️ <b>Retomar</b> o robô automático? Eu acho o celular guardado sozinho e ele volta a "
                "preparar rascunhos e a postar os que você aprovar, dentro do Horário do Robô. O modo "
                "assistente fica em espera enquanto isso.")
    botao = "Confirmar Pausa ✅" if pausar else "Confirmar Retomada ✅"
    await message.answer(pergunta, parse_mode="HTML", reply_markup=teclado_com_cancelar(botao))
    await state.set_state(ShopeeVideoFluxo.aguardando_confirmacao_pausa_robo)


@router.message(F.text == BOTAO_FAIXA_ROBO, StateFilter("*"))
async def pedir_faixa_robo(message: types.Message, state: FSMContext):
    if not _admin(message): return
    config = ler_config()
    await message.answer(
        texto_faixa_ou_fixo("Quantos rascunhos novos o robô prepara por dia?",
                            com_exemplos_de_agora(FAIXA_DO_ROBO, config), config["robo_limite_min"], config["robo_limite_max"], robo.MAXIMO_POR_DIA),
        parse_mode="HTML", reply_markup=teclado_faixa_ou_fixo)
    await state.update_data(tipo_faixa=None)
    await state.set_state(ShopeeVideoFluxo.aguardando_tipo_faixa_robo)


@router.message(StateFilter(ShopeeVideoFluxo.aguardando_tipo_faixa, ShopeeVideoFluxo.aguardando_tipo_faixa_robo),
                F.text.in_([BOTAO_FAIXA, BOTAO_FIXO]))
async def escolher_tipo_faixa(message: types.Message, state: FSMContext):
    """Faixa 🎲 ou Fixo 📌, no Rascunhos por Dia (robô) ou no Vídeos por Dia (assistente)."""
    if not _admin(message): return
    do_robo = (await state.get_state() or "").endswith("_robo")
    tipo = "faixa" if message.text == BOTAO_FAIXA else "fixo"
    await message.answer(texto_pedir_numeros(tipo, com_exemplos_de_agora(FAIXA_DO_ROBO if do_robo else FAIXA_DO_ASSISTENTE)),
                         parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.update_data(tipo_faixa=tipo)
    await state.set_state(ShopeeVideoFluxo.aguardando_faixa_robo if do_robo else ShopeeVideoFluxo.aguardando_faixa)


@router.message(F.text == BOTAO_HORARIO_ROBO, StateFilter("*"))
async def pedir_janela_robo(message: types.Message, state: FSMContext):
    if not _admin(message): return
    config = ler_config()
    await message.answer(
        "Em que horário o robô pode tocar no celular? Os rascunhos e as postagens aprovadas se "
        "espalham dentro dessa faixa, em minutos sorteados.\n\n"
        f"Envie <code>início-fim</code> (ex.: <code>{exemplo_do_horario(config, True)}</code>) ou toque em Dia Todo.\n"
        f"<i>Hoje está {rotulo_janela(config['robo_inicio'], config['robo_fim'])}{nota_do_curso(config)}. Fora dele, "
        "se a Shopee "
        "pedir a verificação, ninguém resolve até você acordar.</i>",
        parse_mode="HTML", reply_markup=teclado_janela_dia_todo)
    await state.set_state(ShopeeVideoFluxo.aguardando_janela_robo)


@router.message(F.text == BOTAO_ANTIGO_INTERACOES, StateFilter("*"))
async def botao_antigo_das_interacoes(message: types.Message, state: FSMContext):
    """
    O Horário das Interações saiu do painel: as respostas e o post antigo saem durante o dia, sem
    hora marcada. O botão antigo, que ainda pode estar no teclado, explica e volta ao Robô.
    Escolha do Rafael (06/11, P161 1): DECISOES.md, Shopee Vídeo.
    """
    if not _admin(message): return
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    await message.answer(
        "O Horário das Interações saiu do painel: agora o robô não tem hora marcada. Ele responde os comentários "
        f"dos seus vídeos {robo.LEITURAS_DAS_RESPOSTAS} vezes por dia, das {robo.DURANTE_O_DIA[0]}h às "
        f"{robo.DURANTE_O_DIA[1]}h, com pelo menos {int(robo.ESPACO_DAS_RESPOSTAS.total_seconds() // 3600)} h entre "
        "uma e outra, e comenta num post antigo seu 1 vez por dia, no mesmo horário. Rascunhos e posts saem a "
        "qualquer hora do Horário do Robô.", reply_markup=teclado_robo(ler_config()))


def texto_preparar(agora=None):
    """A tela do Preparar 1 Agora ⚡: de onde vem o vídeo do rascunho (pedido do Rafael, 16/11; P243)."""
    hoje = robo.agora_br(agora).strftime("%Y-%m-%d")
    feitos, limite = robo.flow.gerados_no_dia(hoje), robo.VIDEOS_DE_IA_POR_DIA
    pode, motivo = robo.o_de_ia_pode(agora)
    fonte = assistente.FONTES.get(ler_config()["fonte"], ler_config()["fonte"])
    return (
        "⚡ <b>Preparar 1 Agora</b>\n"
        "Um rascunho a mais, agora (mesmo pausado ou fora do Horário do Robô). De onde vem o vídeo?\n\n"
        f"🎲 <b>{BOTAO_PREPARAR_ALEATORIO}</b>: sorteia meio a meio entre o Do Grupo e o De IA; quando o De IA não "
        "pode sair (o limite do dia), vai o Do Grupo.\n"
        f"📥 <b>{BOTAO_PREPARAR_DO_GRUPO}</b>: o próximo vídeo da Fonte dos Vídeos (hoje: {html_escape(fonte)}), como "
        "sempre foi; se ele tiver um problema próprio, o robô passa sozinho ao próximo, até 3. Uns 5 a 10 min.\n"
        f"✨ <b>{BOTAO_PREPARAR_DE_IA}</b>: o vídeo de IA pronto que espera vira o rascunho; sem ele, o robô faz um "
        "novo no Google Flow, com o produto escolhido como o do dia, e ele vira o rascunho. Uns 20 a 40 min.\n\n"
        f"Vídeos de IA hoje: <b>{feitos}</b>" + (f" de {limite}" if limite is not None else "")
        + ("" if pode else f" ({html_escape(motivo)})") + creditos_do_de_ia())


def creditos_do_de_ia():
    """
    Na tela do Preparar 1 Agora ⚡, quantos vídeos de IA do dia cabem nos créditos grátis, quando o limite passa, pelo
    custo do vídeo de agora (a propaganda de TV de 8 s, P269 3).
    """
    limite, custo = robo.VIDEOS_DE_IA_POR_DIA, robo.flow.custo_do_video_de_ia()
    gratis = robo.flow.CREDITOS_GRATIS_DO_DIA
    if limite is not None and limite * custo <= gratis:
        return ""
    cabem = gratis // custo
    if cabem == 1:
        # O vídeo de 16 s (P247 1): 48 créditos, e só o 1º do dia cabe nos grátis; o 2º usa a sobra e o plano.
        return f"\n<i>O 1º do dia cabe nos {gratis} créditos grátis; cada um dos outros gasta até {custo} créditos " \
               "do plano.</i>"
    return f"\n<i>Os {cabem} primeiros do dia cabem nos {gratis} créditos grátis; os outros gastam {custo} " \
           "créditos do plano cada.</i>"


@router.message(F.text == BOTAO_PREPARAR, StateFilter("*"))
async def preparar_handler(message: types.Message, state: FSMContext):
    """
    O Preparar 1 Agora ⚡ pergunta de onde vem o vídeo: Aleatório 🎲, Do Grupo 📥 ou De IA ✨ (pedido do Rafael,
    16/11; P243). Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    if not _admin(message): return
    await state.set_state(ShopeeVideoFluxo.preparar_de_onde)
    await message.answer(texto_preparar(), parse_mode="HTML", reply_markup=teclado_preparar())


async def preparar_agora(de):
    """
    A rodada do Preparar 1 Agora ⚡ com a origem escolhida (P243). O vídeo de IA que não acabou nela (gerado e por
    baixar, ou pronto sem tempo para o rascunho: rascunho_de_ia_pedido) segue em rodadas chamadas na hora, até
    RODADAS_SEGUIDAS_DO_DE_IA.
    """
    robo.gravar_estado(rascunho_de_ia_pedido=False)
    await rodar_robo("--preparar", "--de", de)
    for _ in range(RODADAS_SEGUIDAS_DO_DE_IA):
        if not robo.ler_estado().get("rascunho_de_ia_pedido"):
            return
        await rodar_robo("--preparar", "--de", "ia")


def rotulo_da_atividade(atividade, agora=None):
    """A tecla da atividade no Fazer Agora: o nome e se já saiu hoje (✅) ou não (⏳), com a conta quando é mais de 1."""
    nome = robo.ATIVIDADES_DO_FAZER_AGORA[atividade][0]
    feitas, limite = robo.feitas_hoje(atividade, agora)
    if not limite:
        return f"{nome} {MARCA_DO_DESLIGADO}"
    marca = "✅" if feitas >= limite else "⏳"
    return f"{nome} {marca}" if limite == 1 else f"{nome} {feitas}/{limite} {marca}"


def atividade_da_tecla(texto):
    """A atividade do Fazer Agora pela tecla tocada (o nome no começo dela), ou None."""
    return next((atividade for atividade, (nome, _acao) in robo.ATIVIDADES_DO_FAZER_AGORA.items()
                 if (texto or "").startswith(nome)), None)


def teclado_fazer_agora(agora=None):
    teclas = [KeyboardButton(text=rotulo_da_atividade(atividade, agora)) for atividade in robo.ATIVIDADES_DO_FAZER_AGORA]
    return montar_teclado([teclas[i:i + 2] for i in range(0, len(teclas), 2)] + [[KeyboardButton(text=BOTAO_VOLTAR_ROBO)]])


def texto_fazer_agora(agora=None):
    """A tela do Fazer Agora ⏩: o que cada tecla faz e o que já saiu hoje. Escolha do Rafael (P162 1)."""
    linhas = ["⏩ <b>Fazer Agora</b>",
              "Toque numa atividade e o robô faz na próxima folga do celular, sem esperar a vez dela no dia (mesmo "
              "pausado). O que já saiu hoje até o limite do dia ele não repete.", ""]
    for atividade, (nome, _acao) in robo.ATIVIDADES_DO_FAZER_AGORA.items():
        feitas, limite = robo.feitas_hoje(atividade, agora)
        if not limite:
            situacao = f"{MARCA_DO_DESLIGADO} 0 por dia em {BOTAO_COMENTARIOS}"
        elif limite == 1:
            situacao = "✅ já saiu hoje" if feitas else "⏳ ainda não saiu hoje"
        else:
            situacao = f"{'✅' if feitas >= limite else '⏳'} {feitas} de {limite} hoje"
        linhas.append(f"• <b>{nome}</b>: {situacao}")
    pedidos = robo.pedidos_de_agora(agora)
    if pedidos:
        linhas.append("\n⏳ Esperando a folga do celular: "
                      + ", ".join(robo.ATIVIDADES_DO_FAZER_AGORA[p["atividade"]][0] for p in pedidos) + ".")
    return "\n".join(linhas)


@router.message(F.text == BOTAO_FAZER_AGORA, StateFilter("*"))
async def fazer_agora_handler(message: types.Message, state: FSMContext):
    """
    A tela do Fazer Agora ⏩: uma tecla para cada atividade do dia, dizendo se já saiu hoje.
    Escolha do Rafael (06/11, P162 1): DECISOES.md, Shopee Vídeo.
    """
    if not _admin(message): return
    await state.set_state(ShopeeVideoFluxo.fazer_agora)
    await message.answer(texto_fazer_agora(), parse_mode="HTML", reply_markup=teclado_fazer_agora())


# --- Comentários por dia (P266) ---

def _faixa_escrita(piso, topo):
    """"2 a 4", "3" ou "0 (desligado)"."""
    if not topo:
        return f"0 ({MARCA_DO_DESLIGADO} desligado)"
    return f"{piso} a {topo}" if topo > piso else f"{piso}"


def linha_dos_comentarios(tipo, config, agora=None):
    """A linha de um tipo na tela do Comentários 💬: a faixa (ou o de antes), o número de hoje e os feitos."""
    nome = NOMES_DOS_COMENTARIOS[tipo]
    do_dia = robo.comentarios_do_dia(tipo, agora, config)
    feitos = {interacoes.LIVES: interacoes.lives_hoje, interacoes.ANTIGOS: interacoes.antigos_hoje}.get(
        tipo, lambda momento: interacoes.feitos_no_feed_hoje(config, momento))(agora)
    faixa = interacoes.faixa_do_painel(config, tipo)
    if faixa is None and tipo == interacoes.LIVES:
        return f"• <b>{nome}</b>: nenhuma, como antes (o robô pula as lives)"
    if faixa is None and tipo == interacoes.FEED:
        return (f"• <b>{nome}</b>: como antes, até {do_dia} vídeos por dia, contando os só curtidos "
                f"(hoje: {feitos} feitos)")
    jeito = "" if faixa else ", como antes"
    piso, topo = faixa or interacoes.FAIXA_DE_ANTES[tipo]
    if not topo:
        return f"• <b>{nome}</b>: {MARCA_DO_DESLIGADO} desligado (0 por dia)"
    return f"• <b>{nome}</b>: {_faixa_escrita(piso, topo)} por dia{jeito} (hoje: {feitos} de {do_dia})"


def texto_comentarios(config=None, agora=None):
    """A tela do Comentários 💬 (P266): os três tipos com a faixa e o que já saiu hoje, e o que cada botão faz."""
    config = config or ler_config()
    linhas = [f"💬 <b>{BOTAO_COMENTARIOS[:-2]} por dia</b>", "",
              "Para cada tipo, você diz a faixa de comentários por dia. Cada dia o robô sorteia um número nela e faz "
              "esses comentários, espalhados pelo dia, do mesmo jeito de hoje.", ""]
    linhas += [linha_dos_comentarios(tipo, config, agora) for tipo in interacoes.TIPOS_DE_COMENTARIO]
    linhas += ["",
               "Toque no tipo para mudar. Mande a faixa (ex.: <code>2-4</code>) ou um número só (ex.: <code>3</code>); "
               f"<code>0</code> desliga. Máximo de {interacoes.MAXIMO_DE_COMENTARIOS} por dia em cada um.", "",
               "<i>Nas lives, ele manda uma mensagem curta sobre o que aparece na tela, nunca toca em comprar nem em "
               "presente, e a mensagem chega aqui com o link da live. Nos vídeos de outros criadores, quando a IA não "
               "vê nada específico para dizer, ele só curte e procura outro vídeo para o comentário; essas curtidas "
               "sem comentário ficam no máximo no número do dia.</i>", "",
               "<i>A regra 9 da Shopee Vídeo pune comentário automático feito para aumentar números: quanto mais "
               "comentários por dia, maior o risco.</i>"]
    return "\n".join(linhas)


def teclado_comentarios():
    botoes = [KeyboardButton(text=botao) for botao in BOTOES_DOS_COMENTARIOS]
    return montar_teclado([botoes[:2], botoes[2:], [KeyboardButton(text=BOTAO_VOLTAR_ROBO)]])


async def mostrar_comentarios(message: types.Message, state: FSMContext):
    await state.set_state(ShopeeVideoFluxo.comentarios)
    await message.answer(texto_comentarios(), parse_mode="HTML", reply_markup=teclado_comentarios())


@router.message(F.text == BOTAO_COMENTARIOS, StateFilter("*"))
async def comentarios_handler(message: types.Message, state: FSMContext):
    """Quantos comentários por dia em cada tipo (P266). Escolha do Rafael: DECISOES.md, Shopee Vídeo."""
    if not _admin(message): return
    await mostrar_comentarios(message, state)


def exemplos_dos_comentarios(tipo, config=None):
    """(exemplo da faixa, exemplo do número só) do tipo: o de agora, o último mandado ou o de começo."""
    faixa = interacoes.faixa_de_comentarios(config or ler_config(), tipo)
    padrao_faixa, padrao_fixo = EXEMPLOS_DOS_COMENTARIOS[tipo]
    return exemplos.faixa_e_fixo(f"comentarios_{tipo}", faixa, padrao_faixa, padrao_fixo)


@router.message(F.text.in_(list(BOTOES_DOS_COMENTARIOS)), StateFilter("*"))
async def pedir_comentarios(message: types.Message, state: FSMContext):
    if not _admin(message): return
    tipo = BOTOES_DOS_COMENTARIOS[message.text]
    faixa, fixo = exemplos_dos_comentarios(tipo)
    agora = interacoes.faixa_do_painel(ler_config(), tipo)
    hoje = (f"Hoje está em <b>{_faixa_escrita(agora[0], agora[1])}</b> por dia." if agora
            else "Hoje está como antes, sem faixa.")
    await message.answer(
        f"💬 Quantos comentários por dia em <b>{NOMES_DOS_COMENTARIOS[tipo]}</b>?\n\n"
        f"• a faixa, com um traço (ex.: <code>{faixa}</code>): cada dia sorteia um número nela;\n"
        f"• um número só (ex.: <code>{fixo}</code>): sempre esse;\n"
        f"• <code>0</code>: desliga.\n\n<i>{hoje} Máximo de {interacoes.MAXIMO_DE_COMENTARIOS} por dia.</i>",
        parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.update_data(tipo_de_comentario=tipo)
    await state.set_state(ShopeeVideoFluxo.aguardando_comentarios)


def interpretar_comentarios(texto):
    """"3" (um número só), "2-4" (faixa) ou "0" (desligado) → (piso, topo); None se não serve."""
    casou = re.match(r"^(\d{1,2})(?:\s*-\s*(\d{1,2}))?$", (texto or "").strip())
    if not casou:
        return None
    piso = int(casou.group(1))
    topo = int(casou.group(2)) if casou.group(2) is not None else piso
    if topo < piso or topo > interacoes.MAXIMO_DE_COMENTARIOS:
        return None
    return piso, topo


@router.message(F.text == BOTAO_HISTORICO, StateFilter("*"))
async def historico_handler(message: types.Message, state: FSMContext):
    """
    Tudo o que o robô tentou nas últimas 24 h: o que deu certo, o que foi pulado e em que
    passo parou. Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    if not _admin(message): return
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    await message.answer(robo.texto_historico(), parse_mode="HTML", reply_markup=teclado_robo(ler_config()))


@router.message(F.text == BOTAO_FILA, StateFilter("*"))
async def fila_handler(message: types.Message, state: FSMContext):
    """
    Os rascunhos esperando aprovação e os aprovados, com a hora prevista de ir ao ar e o
    porquê de um aprovado atrasado. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    """
    if not _admin(message): return
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    await message.answer(robo.texto_da_fila(), parse_mode="HTML", reply_markup=teclado_robo(ler_config()))


@router.message(F.text == BOTAO_TREINO, StateFilter("*"))
async def treino_handler(message: types.Message, state: FSMContext):
    """
    O treino na hora: o robô percorre o caminho do app sem salvar nem postar e diz se
    alguma tela mudou. Roda mesmo pausado ou fora do Horário do Robô.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    if not _admin(message): return
    if robo_ocupado():
        await message.answer("⏳ O robô está no meio de uma rodada no celular. Tente de novo em alguns minutos.")
        return
    logger.info("🧭 Shopee Vídeo: Testar Caminho.")
    await message.answer("🧭 Treino começando: o robô percorre o caminho no celular sem salvar nem postar. "
                         "O resultado chega aqui em uns 5 min.")
    asyncio.create_task(rodar_robo("--treino"))


# --- Rascunhos do robô: aprovar um por um ---

def teclado_rascunho(anterior=False, proximo=False, tirar=False, editar=False, manter=False, so_recusar=False):
    """
    O teclado de um rascunho: o Rascunho Anterior só quando há um antes dele e o Próximo
    Rascunho só quando há um depois; com um rascunho só, nenhum dos dois (o Próximo não dá a
    volta). Pedido do Rafael (30/10): DECISOES.md, Shopee Vídeo. O Tirar Produto ➖ só no
    rascunho com 2 produtos ou mais (P123). O Editar ✏️ no que deixa (P192 1), e o Manter o Vídeo de Antes ↩️
    com a nova versão dele esperando. A versão de antes de um rascunho refeito que não saiu do app só se recusa.
    """
    navegar = ([KeyboardButton(text=BOTAO_ANTERIOR)] if anterior else []) + \
              ([KeyboardButton(text=BOTAO_PROXIMO)] if proximo else [])
    decidir = ([KeyboardButton(text=BOTAO_RECUSAR)] if so_recusar
               else [KeyboardButton(text=BOTAO_APROVAR), KeyboardButton(text=BOTAO_RECUSAR)])
    mexer = (([KeyboardButton(text=BOTAO_TIRAR)] if tirar else []) + ([KeyboardButton(text=BOTAO_EDITAR)] if editar else [])
             + ([KeyboardButton(text=BOTAO_MANTER_O_DE_ANTES)] if manter else []))
    return montar_teclado([decidir] + ([mexer] if mexer else []) + ([navegar] if navegar else [])
                          + [[KeyboardButton(text=BOTAO_VOLTAR)]])


def teclado_aprovado(anterior=False, proximo=False):
    """
    O teclado de um aprovado que ainda não foi ao ar: o Postar Agora 🚀, que posta na hora, e a
    navegação entre os rascunhos da tela. Escolha do Rafael (03/11, P138): DECISOES.md, Shopee Vídeo.
    """
    navegar = ([KeyboardButton(text=BOTAO_ANTERIOR)] if anterior else []) + \
              ([KeyboardButton(text=BOTAO_PROXIMO)] if proximo else [])
    return montar_teclado([[KeyboardButton(text=BOTAO_POSTAR_AGORA)]]
                          + ([navegar] if navegar else []) + [[KeyboardButton(text=BOTAO_VOLTAR)]])


def nova_versao(rascunho):
    """A nova versão do Editar ✏️ que espera o Aprovar ✅ ({arquivo, miniatura, legenda, ...}), ou {}."""
    nova = (rascunho or {}).get("nova_versao") or {}
    return nova if nova.get("arquivo") and os.path.exists(nova["arquivo"]) else {}


def teclado_do_rascunho(rascunho, anterior=False, proximo=False):
    """O teclado do rascunho da tela: o do aprovado (Postar Agora 🚀) ou o de aprovar ou recusar."""
    if rascunho.get("estado") == "aprovado":
        return teclado_aprovado(anterior, proximo)
    if rascunho.get("versao_de"):
        return teclado_rascunho(anterior, proximo, so_recusar=True)
    return teclado_rascunho(anterior, proximo, robo.pode_tirar(rascunho), robo.pode_editar(rascunho),
                            bool(nova_versao(rascunho)))


LISTA_DOS_RASCUNHOS, LISTA_DOS_APROVADOS = "rascunhos", "aprovados"


def rascunhos_da_tela(lista=LISTA_DOS_RASCUNHOS):
    """
    Os rascunhos de uma das duas telas, na ordem: em Rascunhos do Robô 📝, os que esperam a
    aprovação do Rafael; em Aprovados para Postar ⏳, os aprovados que ainda não foram ao ar, pela
    hora de postar, fora o que o Postar Agora 🚀 está postando (P138 e o pedido do Rafael de 07/11).
    """
    return robo.aprovados_na_fila() if lista == LISTA_DOS_APROVADOS else robo.esperando_aprovacao()


async def _lista_da_tela(state):
    """A lista que o Rafael está vendo (a dos rascunhos ou a dos aprovados), guardada no passo do fluxo."""
    return (await state.get_data()).get("lista") or LISTA_DOS_RASCUNHOS


def _nome_na_tela(rascunho):
    """Como o rascunho aparece na tela: "Aprovado" na lista dos aprovados, "Rascunho" na outra."""
    return "Aprovado" if rascunho.get("estado") == "aprovado" else "Rascunho"


def linhas_da_origem(fonte):
    """
    De onde veio o vídeo. Só os Autorais são vídeos próprios: os outros são copiados de
    outros canais e podem ser removidos por propriedade intelectual (o 1º post do robô,
    em 18/10/2026, foi). Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    if not fonte:
        return ""
    nome = assistente.FONTES.get(fonte, fonte)
    alerta = ("" if fonte == "autorais" else
              "\n⚠️ Vídeo copiado de outro canal: pode ser removido por propriedade intelectual.")
    return f"🎞️ <b>Origem do vídeo:</b> {html_escape(nome)}{alerta}\n\n"


def linhas_da_conferencia(conferencia):
    """O que a IA disse em cada conferência vídeo × produto, para o Rafael julgar também."""
    try:
        vistos = json.loads(conferencia or "[]")
    except ValueError:
        vistos = []
    if not vistos:
        return ""
    linhas = "\n".join(f"{vez}ª: {html_escape(visto or 'confere (sem motivo)')}" for vez, visto in enumerate(vistos, 1))
    return f"🤖 <b>A IA conferiu o vídeo com o produto ({len(vistos)} vezes):</b>\n{linhas}\n\n"


def linha_do_video_de_ia(video_ia):
    """O vídeo de IA do dia (P232 1): o modelo, o estilo, a cena e a conferência da IA; nada nos vídeos da fonte."""
    if not video_ia:
        return ""
    return f"🎞️ <b>Vídeo de IA do dia</b>\n{html_escape(robo.flow.legenda_da_producao(video_ia))}\n\n"


def linha_do_rotulo_de_ia(rotulo_ia):
    """O que a IA decidiu sobre o Rótulo de IA (rascunho de antes dessa conferência: nada)."""
    if rotulo_ia is None:
        return ""
    if rotulo_ia:
        return f"🤖 <b>Rótulo de IA:</b> ligado. A IA viu: {html_escape(rotulo_ia)}\n\n"
    return "🤖 <b>Rótulo de IA:</b> desligado (a IA não viu sinal claro de vídeo feito por IA).\n\n"


def linhas_dos_links(rascunho):
    """
    O link de cada produto anexado, na ordem do post: o do link (ou o da troca) e os dos
    produtos a mais, o mesmo item de outras lojas (P59).
    """
    links = [rascunho.get("link") or ""] + [p.get("link") or "" for p in rascunho.get("mais_produtos") or []]
    return "".join(f"🔗 {html_escape(link)}\n" for link in links if link) or "🔗 \n"


SEM_O_LINK_DO_PRODUTO = "🔗 (a API não achou o link deste: ele está no Ver Produtos do vídeo original, abaixo)"
# A marca do produto com outra foto de capa que a do anúncio do post: o mesmo produto basta, e o
# Rafael confere a foto diferente antes de aprovar. Escolha dele (30/10, P102): DECISOES.md,
# Shopee Vídeo.
OUTRA_FOTO_NO_TEXTO = " ⚠️ outra foto de capa"
# A marca do mesmo modelo em outra cor ou estampa: ele só vai no post com a foto dele na miniatura
# que troca, e o Rafael confere antes de aprovar. Pedidos dele (01/11 e 02/11): DECISOES.md,
# Shopee Vídeo.
OUTRA_COR_NO_TEXTO = " 🎨 outra cor (a foto vai na miniatura)"
# A marca do produto que o Rafael marcou no Tirar Produto ➖ (P123): o robô o tira na hora de postar.
TIRAR_NO_TEXTO = " ➖ sai do post"
# O nome do anúncio embaixo do nome da IA que o produto leva no cartão do vídeo (P265 1), cortado no tamanho de uma
# linha: o Rafael compara os dois antes de aprovar.
NOME_DO_ANUNCIO_NO_TEXTO = "🏷️ No anúncio: "
LETRAS_DO_ANUNCIO = 90


def numeros_por_extenso(posicoes):
    """As posições (1, 2, ...) como o texto as diz: "o 2º", "o 2º e o 3º", "o 2º, o 3º e o 5º"."""
    nomes = [f"o {n}º" for n in posicoes]
    if len(nomes) < 2:
        return "".join(nomes)
    return f"{', '.join(nomes[:-1])} e {nomes[-1]}"


def linhas_dos_produtos(rascunho):
    """
    Cada produto anexado com o link dele logo embaixo, na ordem do post, para o Rafael conferir
    um a um que o link é o do produto (pedido dele, 29/10, P83: DECISOES.md, Shopee Vídeo). No
    link de produto, o do link (ou o da troca) e os dos produtos a mais (P59); no Ver Produtos,
    o que a API achou pelo nome de cada um e, no fim, o link do vídeo original, que abre a lista
    do criador. O rascunho de antes, sem um link por produto, mostra os nomes e o link dele.
    """
    nomes = list(rascunho.get("produtos") or [])
    do_ver_produtos = rascunho.get("links_dos_produtos") or []
    fim = ""
    if do_ver_produtos and len(do_ver_produtos) == len(nomes):
        links = do_ver_produtos
        fim = f"🎬 Vídeo original, com o Ver Produtos do criador:\n🔗 {html_escape(rascunho.get('link') or '')}\n"
    else:
        links = [rascunho.get("link") or ""] + [p.get("link") or "" for p in rascunho.get("mais_produtos") or []]
        if len(links) != len(nomes):
            return ("\n".join(f"• {html_escape(nome)}" for nome in nomes) or "• ?") + "\n" + linhas_dos_links(rascunho)
    # O produto com outra foto de capa que a do anúncio do post vem marcado (P102), o de outra
    # cor também, e o que o Rafael marcou para sair do post (P123).
    outras, de_outra_cor = set(rascunho.get("outras_capas") or []), set(rascunho.get("outra_cor") or [])
    tirar = set(rascunho.get("tirar") or [])
    # O produto com o nome da IA no cartão do vídeo mostra também o nome do anúncio, para o Rafael comparar (P265 1).
    anuncios = robo.anuncios_do(rascunho)

    def do_anuncio(anuncio, nome):
        return f"{NOME_DO_ANUNCIO_NO_TEXTO}{html_escape(anuncio[:LETRAS_DO_ANUNCIO])}\n" if anuncio != nome else ""
    return "".join(f"• {html_escape(nome)}{OUTRA_FOTO_NO_TEXTO if n in outras else ''}"
                   f"{OUTRA_COR_NO_TEXTO if n in de_outra_cor else ''}{TIRAR_NO_TEXTO if n in tirar else ''}\n"
                   + do_anuncio(anuncio, nome)
                   + (f"🔗 {html_escape(link)}" if link else SEM_O_LINK_DO_PRODUTO) + "\n"
                   for n, (nome, link, anuncio) in enumerate(zip(nomes, links, anuncios), 1)) + fim


def texto_rascunho(rascunho, posicao, total):
    aviso = (f"⚠️ Da última vez não deu certo: {html_escape(rascunho['motivo'])}\n\n"
             if rascunho.get("motivo") else "")
    if rascunho.get("estado") == "aprovado":
        aviso = (f"✅ <b>Aprovado</b>: vai ao ar por volta de <b>{_data_curta(rascunho['postar_em'])}</b>. Para postar "
                 f"já, toque em <b>{BOTAO_POSTAR_AGORA}</b>.\n\n" + aviso)
    if rascunho.get("versao_de"):
        # A versão de antes de um rascunho refeito no app pelo Editar ✏️ que não saiu do celular (P192 1).
        return (f"↩️ <b>{_nome_na_tela(rascunho)} {posicao} de {total}: a versão de antes</b> de um rascunho que você "
                "editou e que o robô já refez no celular com a nova versão. Ela ainda está no celular: o robô não "
                f"conseguiu apagá-la ({html_escape(rascunho.get('motivo') or 'sem motivo')}).\n\n"
                f"<b>{BOTAO_RECUSAR}</b>: o robô tenta apagar de novo, conferindo antes o título e os produtos.")
    nova = nova_versao(rascunho)
    if nova:
        aviso = (f"✏️ <b>Nova versão do vídeo</b> ({linha_do_editar(nova.get('miniatura'), nova.get('legenda'))}), "
                 "ainda não está no celular. Com o Aprovar, o robô refaz o rascunho no celular com ela (o vídeo, os "
                 "produtos e o título; uns 10 min de celular, numa das próximas rodadas), e o de antes só sai depois "
                 "de o novo ficar salvo.\n\n" + aviso)
    return (f"📝 <b>{_nome_na_tela(rascunho)} {posicao} de {total}</b> (salvo em "
            f"{_data_curta(rascunho['criado_em'])})\n\n"
            "📝 <b>Título</b> (o que está na legenda):\n"
            f"<code>{html_escape(rascunho['titulo'] or '')}</code>\n\n"
            f"🛍️ <b>{'Produtos anexados' if len(rascunho['produtos'] or []) > 1 else 'Produto anexado'}:</b>\n"
            f"{linhas_dos_produtos(rascunho)}\n"
            f"{linhas_da_origem(rascunho.get('fonte'))}{linha_do_video_de_ia(rascunho.get('video_ia'))}"
            f"{linhas_da_conferencia(rascunho.get('conferencia'))}{linha_do_rotulo_de_ia(rascunho.get('rotulo_ia'))}"
            f"{aviso}" + (
                f"<b>{BOTAO_POSTAR_AGORA}</b>: o robô posta este vídeo agora, a qualquer hora. Ele sai desta lista "
                "até ir ao ar e, se algo impedir, o robô diz o quê e ele volta para ela."
                if rascunho.get("estado") == "aprovado" else
                f"<b>{BOTAO_APROVAR}</b>: o robô posta, um de cada vez, dentro do Horário do Robô.\n"
                f"<b>{BOTAO_RECUSAR}</b>: o robô apaga o rascunho do celular, e o vídeo não volta."
                + (f"\n<b>{BOTAO_TIRAR}</b>: marque os produtos que saem do post; o robô os tira no celular na hora "
                   "de postar." if robo.pode_tirar(rascunho) else "")
                + (f"\n<b>{BOTAO_EDITAR}</b>: mude a miniatura (à direita, à esquerda ou sem) e a legenda da fala "
                   "(com ou sem) deste vídeo; o servidor refaz o vídeo e manda a nova versão aqui, para você aprovar."
                   if robo.pode_editar(rascunho) else "")
                + (f"\n<b>{BOTAO_MANTER_O_DE_ANTES}</b>: fica com o vídeo de antes, e a nova versão sai."
                   if nova else "")))


# O Telegram manda até 10 fotos num álbum; o post tem até 6 produtos.
LIMITE_DO_ALBUM = 10


def legenda_do_album(rascunho, posicao, fotos):
    """
    A legenda do álbum das fotos de capa (P75): o mesmo item e o mesmo modelo basta, e os produtos
    com outra foto de capa que a do anúncio do post vêm ditos, para o Rafael conferir (P102), como
    os do mesmo modelo em outra cor, que vão com a foto na miniatura que troca.
    """
    outras = sorted(rascunho.get("outras_capas") or [])
    aviso = f"\n⚠️ Com outra foto de capa que a do anúncio do post: {numeros_por_extenso(outras)}." if outras else ""
    de_outra_cor = sorted(rascunho.get("outra_cor") or [])
    if de_outra_cor:
        aviso += (f"\n🎨 O mesmo modelo em outra cor (a foto vai na miniatura que troca): "
                  f"{numeros_por_extenso(de_outra_cor)}.")
    return (f"🛍️ Rascunho {posicao}: as fotos de capa dos {fotos} produtos, na ordem do post. Confira que são o "
            "mesmo item e o mesmo modelo." + aviso)


def legenda_dos_recusados(posicao, fotos):
    """A legenda do álbum dos anúncios de outras lojas que a IA recusou nos produtos a mais."""
    return (f"❌ Rascunho {posicao}: recusados pela IA. As fotos de capa dos {fotos} anúncio(s) de outras lojas "
            "que a IA achou diferentes do produto do vídeo. Nenhum vai no post: é só para você conferir se ela "
            "está acertando." if fotos > 1 else
            f"❌ Rascunho {posicao}: recusado pela IA. A foto de capa do anúncio de outra loja que a IA achou "
            "diferente do produto do vídeo. Ele não vai no post: é só para você conferir se ela está acertando.")


def _rascunho_a_mostrar(pendentes, depois_de=None, antes_de=None, este=None):
    """
    O rascunho da tela: este (o id), o anterior ao antes_de, o seguinte ao depois_de ou, sem eles, o 1º.
    O depois_de que já saiu da lista (aprovado ou recusado) dá o seguinte a ele, e depois do
    último, o 1º dos que sobraram.
    """
    ids = [r["id"] for r in pendentes]
    if este in ids:
        return pendentes[ids.index(este)]
    if antes_de in ids:
        return pendentes[max(ids.index(antes_de) - 1, 0)]
    if depois_de in ids:
        return pendentes[min(ids.index(depois_de) + 1, len(ids) - 1)]
    seguintes = [r for r in pendentes if depois_de is not None and r["id"] > depois_de]
    return (seguintes or pendentes)[0]


def _nenhum_na_lista(lista, depois_de_resolver=False):
    """
    A frase da lista vazia. Depois de aprovar ou recusar, só a frase (pedido do Rafael: o texto do
    painel inteiro repetia o que ele já sabe); ao abrir a lista, ela diz onde está o resto.
    """
    if lista == LISTA_DOS_APROVADOS:
        postando = sum(1 for r in robo.listar("aprovado") if robo.postando_agora(r))
        return ("⏳ Nenhum aprovado esperando a hora de ir ao ar." +
                (f"\n🚀 {postando} sendo postado(s) agora pelo {BOTAO_POSTAR_AGORA}: o robô manda aqui o link do post "
                 "quando sair." if postando else ""))
    aprovados = len(robo.aprovados_na_fila())
    return ("📝 Nenhum rascunho esperando a sua aprovação." +
            (f"\n⏳ {aprovados} aprovado(s) esperando a hora de ir ao ar: toque em {BOTAO_APROVADOS}."
             if aprovados and not depois_de_resolver else ""))


async def mostrar_rascunho(message, state, depois_de=None, antes_de=None, depois_de_resolver=False, lista=None,
                          este=None):
    """
    Um rascunho por vez, com o vídeo, o print da tela final, o título e o link do produto:
    o Rafael é o validador, e o print prova que o que ele aprova é o que vai ao ar.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo. Duas listas, cada uma no seu botão: a dos que
    esperam a aprovação e a dos aprovados que esperam a hora de ir ao ar (lista; sem ela, a que está
    na tela). Depois de aprovar ou recusar (depois_de_resolver), vem o próximo que espera a aprovação.
    """
    lista = lista or await _lista_da_tela(state)
    pendentes = rascunhos_da_tela(lista)
    if not pendentes:
        await state.set_state(ShopeeVideoFluxo.menu)
        await message.answer(_nenhum_na_lista(lista, depois_de_resolver), reply_markup=teclado_painel(ler_config()))
        return
    rascunho = _rascunho_a_mostrar(pendentes, depois_de, antes_de, este)
    posicao = [r["id"] for r in pendentes].index(rascunho["id"]) + 1
    nome = _nome_na_tela(rascunho)
    await state.set_state(ShopeeVideoFluxo.rascunho)
    await state.update_data(rascunho_id=rascunho["id"], lista=lista)
    nova = nova_versao(rascunho)
    if nova:
        # A nova versão do Editar ✏️ no lugar do vídeo de antes (P192 1).
        await message.answer_video(FSInputFile(nova["arquivo"]), supports_streaming=True,
                                   caption=f"✏️ {nome} {posicao}: a nova versão do vídeo "
                                           f"({linha_do_editar(nova.get('miniatura'), nova.get('legenda'))}). A tela "
                                           "final abaixo é a do rascunho de antes: os produtos e o título são os "
                                           "mesmos.", **await videos.para_o_telegram(nova["arquivo"]))
    elif rascunho["arquivo"] and os.path.exists(rascunho["arquivo"]):
        await message.answer_video(FSInputFile(rascunho["arquivo"]), supports_streaming=True,
                                   caption=f"🎬 {nome} {posicao}: o vídeo.",
                                   **await videos.para_o_telegram(rascunho["arquivo"]))
    if rascunho["print"] and os.path.exists(rascunho["print"]):
        await message.answer_photo(FSInputFile(rascunho["print"]),
                                   caption=f"📱 {nome} {posicao}: a tela final no celular, como vai ao ar.")
    # Com produtos a mais, a tela final mostra só os 2 primeiros: as fotos de capa de todos, na
    # ordem do post, para o Rafael conferir o mesmo item, modelo e foto. Escolha dele (29/10,
    # P75): DECISOES.md, Shopee Vídeo.
    capas = [capa for capa in rascunho.get("capas") or [] if os.path.exists(capa)]
    if len(capas) > 1:
        await message.answer_media_group([
            InputMediaPhoto(media=FSInputFile(capa), caption=legenda_do_album(rascunho, posicao, len(capas))
                            if n == 0 else None)
            for n, capa in enumerate(capas[:LIMITE_DO_ALBUM])])
    # Os anúncios de outras lojas que a IA recusou, só a foto de capa, para o Rafael conferir se ela
    # está acertando; nenhum vai no post. Provisório: sai quando ele pedir. Pedido dele (01/11):
    # DECISOES.md, Shopee Vídeo.
    recusadas = [foto for foto in rascunho.get("recusadas") or [] if os.path.exists(foto)][:LIMITE_DO_ALBUM]
    if len(recusadas) == 1:
        await message.answer_photo(FSInputFile(recusadas[0]), caption=legenda_dos_recusados(posicao, 1))
    elif recusadas:
        await message.answer_media_group([
            InputMediaPhoto(media=FSInputFile(foto), caption=legenda_dos_recusados(posicao, len(recusadas))
                            if n == 0 else None)
            for n, foto in enumerate(recusadas)])
    await message.answer(texto_rascunho(rascunho, posicao, len(pendentes)), parse_mode="HTML",
                         disable_web_page_preview=True,
                         reply_markup=teclado_do_rascunho(rascunho, posicao > 1, posicao < len(pendentes)))


async def mostrar_texto_do_rascunho(message, state, rascunho):
    """
    Só o texto do rascunho, com o teclado dele, sem mandar de novo o vídeo, o print e os álbuns:
    a volta do Tirar Produto ➖, com as marcas de quem sai do post.
    """
    pendentes = rascunhos_da_tela()
    ids = [r["id"] for r in pendentes]
    if rascunho["id"] not in ids:
        await mostrar_rascunho(message, state, lista=LISTA_DOS_RASCUNHOS)
        return
    posicao = ids.index(rascunho["id"]) + 1
    await state.set_state(ShopeeVideoFluxo.rascunho)
    await state.update_data(rascunho_id=rascunho["id"], lista=LISTA_DOS_RASCUNHOS)
    await message.answer(texto_rascunho(rascunho, posicao, len(pendentes)), parse_mode="HTML",
                         disable_web_page_preview=True,
                         reply_markup=teclado_do_rascunho(rascunho, posicao > 1, posicao < len(pendentes)))


@router.message(F.text == BOTAO_RASCUNHOS, StateFilter("*"))
async def rascunhos_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    logger.info("📝 Shopee Vídeo: Rascunhos do Robô.")
    await mostrar_rascunho(message, state, lista=LISTA_DOS_RASCUNHOS)


@router.message(F.text == BOTAO_APROVADOS, StateFilter("*"))
async def aprovados_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    logger.info("⏳ Shopee Vídeo: Aprovados para Postar.")
    await mostrar_rascunho(message, state, lista=LISTA_DOS_APROVADOS)


async def _rascunho_da_vez(message, state):
    """O rascunho que está na tela, se ele ainda espera aprovação; senão mostra o próximo."""
    ident = (await state.get_data()).get("rascunho_id")
    rascunho = robo.pegar(ident) if ident else None
    if not rascunho or rascunho["estado"] != "rascunho":
        await message.answer("Esse rascunho já foi resolvido. Mostro o próximo.")
        await mostrar_rascunho(message, state, lista=LISTA_DOS_RASCUNHOS)
        return None
    return rascunho


@router.message(F.text == BOTAO_APROVAR, StateFilter("*"))
async def aprovar_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    rascunho = await _rascunho_da_vez(message, state)
    if not rascunho:
        return
    if rascunho.get("versao_de"):
        await message.answer("↩️ Esta é a versão de antes de um rascunho que você editou: ela só sai do celular. "
                             f"Toque em {BOTAO_RECUSAR}.")
        return
    quando = robo.aprovar(rascunho["id"])
    logger.info("✅ Shopee Vídeo: rascunho aprovado.")
    tirar = sorted(rascunho.get("tirar") or []) if robo.pode_tirar(rascunho) else []
    sem_eles = (f" Na hora de postar, ele tira {numeros_por_extenso(tirar)} "
                f"{'produtos' if len(tirar) > 1 else 'produto'}, como você marcou." if tirar else "")
    if quando is None:
        # Com a nova versão do Editar ✏️, o robô refaz o rascunho no celular antes (P192 1).
        await message.answer("✅ Aprovado, com a nova versão do vídeo. Numa das próximas rodadas, o robô refaz o "
                             "rascunho no celular com ela (uns 10 min de celular) e só depois apaga o de antes. Aí "
                             f"ele ganha a hora de ir ao ar e vai para <b>{BOTAO_APROVADOS}</b>; o robô avisa aqui."
                             + sem_eles, parse_mode="HTML")
    else:
        await message.answer(f"✅ Aprovado. O robô posta por volta de <b>{_data_curta(quando)}</b> e manda aqui o "
                             f"link do post e o comentário.{sem_eles} Aprovando outros, os horários se ajustam, para todos "
                             f"saírem bem espaçados no dia. Até lá, ele fica em <b>{BOTAO_APROVADOS}</b>, "
                             f"onde o {BOTAO_POSTAR_AGORA} posta na hora.", parse_mode="HTML")
    await mostrar_rascunho(message, state, depois_de=rascunho["id"], depois_de_resolver=True,
                           lista=LISTA_DOS_RASCUNHOS)


@router.message(F.text == BOTAO_RECUSAR, StateFilter("*"))
async def pedir_recusa(message: types.Message, state: FSMContext):
    if not _admin(message): return
    if not await _rascunho_da_vez(message, state):
        return
    await message.answer("❌ <b>Recusar</b> este rascunho? O robô apaga do celular, e o vídeo não volta. Se ele "
                         "foi feito hoje, o robô faz outro no lugar ainda hoje, com outro vídeo, quando cabe no "
                         f"Horário do Robô (pelo menos {robo.ESPACO_MINIMO} min depois).",
                         parse_mode="HTML", reply_markup=teclado_com_cancelar("Confirmar Recusa ✅"))
    await state.set_state(ShopeeVideoFluxo.aguardando_confirmacao_recusa)


@router.message(F.text == BOTAO_PROXIMO, StateFilter("*"))
async def proximo_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    ident = (await state.get_data()).get("rascunho_id")
    ids = [r["id"] for r in rascunhos_da_tela(await _lista_da_tela(state))]
    # O botão de um teclado antigo no último rascunho: só avisa, sem mandar o mesmo de novo.
    if ident in ids and ids.index(ident) == len(ids) - 1:
        await message.answer(f"📝 Este é o último {_nome_na_tela(robo.pegar(ident)).lower()}: não há próximo.",
                             reply_markup=teclado_do_rascunho(robo.pegar(ident), len(ids) > 1, False))
        return
    await mostrar_rascunho(message, state, depois_de=ident)


@router.message(F.text == BOTAO_ANTERIOR, StateFilter("*"))
async def anterior_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    ident = (await state.get_data()).get("rascunho_id")
    ids = [r["id"] for r in rascunhos_da_tela(await _lista_da_tela(state))]
    if ident in ids and ids.index(ident) == 0:
        await message.answer(f"📝 Este é o primeiro {_nome_na_tela(robo.pegar(ident)).lower()}: não há anterior.",
                             reply_markup=teclado_do_rascunho(robo.pegar(ident), False, len(ids) > 1))
        return
    await mostrar_rascunho(message, state, antes_de=ident)


@router.message(F.text == BOTAO_POSTAR_AGORA, StateFilter("*"))
async def postar_agora_handler(message: types.Message, state: FSMContext):
    """
    O aprovado da tela vai ao ar na hora, a qualquer hora (mesmo pausado ou fora do Horário do
    Robô) e sem esperar os 30 min do último post; o que não sai continua aprovado, sem gastar
    tentativa das rodadas. Escolha do Rafael (03/11, P138): DECISOES.md, Shopee Vídeo.
    """
    if not _admin(message): return
    ident = (await state.get_data()).get("rascunho_id")
    rascunho = robo.pegar(ident) if ident else None
    if not rascunho or rascunho["estado"] != "aprovado":
        await message.answer("Esse rascunho não está mais esperando a hora de ir ao ar. Mostro os que estão.")
        await mostrar_rascunho(message, state, lista=LISTA_DOS_APROVADOS)
        return
    if robo.postando_agora(rascunho):
        # O vídeo já pedido sai da lista até ir ao ar: o 2º toque só repetiria o pedido (07/11).
        await message.answer(f"🚀 Este vídeo já está sendo postado agora. O robô manda aqui o link do post quando "
                             f"sair; se algo impedir, ele diz o quê, e o vídeo volta para {BOTAO_APROVADOS}.",
                             reply_markup=teclado_painel(ler_config()))
        await state.set_state(ShopeeVideoFluxo.menu)
        return
    if robo_ocupado():
        await message.answer("⏳ O robô está no meio de uma rodada no celular. Tente de novo em alguns minutos.")
        return
    logger.info("🚀 Shopee Vídeo: Postar Agora.")
    robo.atualizar(rascunho["id"], postar_agora_em=robo._momento())
    await state.set_state(ShopeeVideoFluxo.menu)
    # Acima do teto pelos pontos de penalidade, o botão continua valendo, com o aviso (P145).
    aviso = apelacoes.aviso_acima_do_teto(robo.postados_de_hoje(), rascunhos_hoje(ler_config()),
                                          apelacoes.pontos_de_agora(robo.ler_estado()), "posts")
    await message.answer("🚀 Postando agora no Motorola. Em uns 5 min o robô manda aqui o link do post e o "
                         f"comentário; até lá, o vídeo sai de {BOTAO_APROVADOS}. Se algo impedir, o robô diz o quê, e "
                         "ele volta para lá, aprovado." + aviso, parse_mode="HTML",
                         reply_markup=teclado_painel(ler_config()))
    asyncio.create_task(_postar_agora(rascunho["id"]))


async def _postar_agora(ident):
    """
    A rodada do Postar Agora 🚀. Acabada sem o post (o robô não postou e o rascunho continua
    aprovado), a marca sai, e o vídeo volta para Aprovados para Postar ⏳.
    """
    try:
        await rodar_robo("--postar", str(ident))
    finally:
        rascunho = robo.pegar(ident)
        if rascunho and rascunho["estado"] == "aprovado" and rascunho.get("postar_agora_em"):
            robo.atualizar(ident, postar_agora_em=None)


# --- Tirar Produto ➖ (P123): marcar os produtos que saem do post ---

def texto_tirar(rascunho, marcados):
    """A tela do Tirar Produto ➖: os produtos numerados, na ordem do post, com o ➖ nos que saem."""
    linhas = "\n".join(f"{n}. {html_escape(nome)}{TIRAR_NO_TEXTO if n in marcados else ''}"
                       for n, nome in enumerate(rascunho["produtos"], 1))
    return ("➖ <b>Tirar produto do post</b>\n\n"
            "Toque no número de cada produto que sai do post; tocando de novo, ele volta. Pelo menos 1 fica.\n\n"
            f"{linhas}\n\n"
            f"<b>{BOTAO_PRONTO_TIRAR}</b>: guarda a escolha e volta ao rascunho, para você aprovar. Na hora de "
            "postar, o robô tira os marcados no celular e confere a tela final antes do Postar. O vídeo fica "
            "como está, e o Canal Afiliados recebe só os links que ficam.")


def teclado_tirar(total, marcados):
    """Um botão por produto (Produto N, com o ➖ quando marcado), 3 por linha, e o Pronto ao lado do Cancelar."""
    botoes = [KeyboardButton(text=f"Produto {n}{MARCA_DE_TIRAR if n in marcados else ''}")
              for n in range(1, total + 1)]
    return montar_teclado([botoes[i:i + 3] for i in range(0, len(botoes), 3)]
                          + [[KeyboardButton(text=BOTAO_PRONTO_TIRAR), KeyboardButton(text="Cancelar ❌")]])


@router.message(F.text == BOTAO_TIRAR, StateFilter("*"))
async def pedir_produtos_a_tirar(message: types.Message, state: FSMContext):
    if not _admin(message): return
    rascunho = await _rascunho_da_vez(message, state)
    if not rascunho:
        return
    if not robo.pode_tirar(rascunho):
        await message.answer("🛍️ Este rascunho tem um produto só, e ele fica no post.")
        return
    marcados = sorted(rascunho.get("tirar") or [])
    await state.set_state(ShopeeVideoFluxo.aguardando_produtos_a_tirar)
    await state.update_data(tirar=marcados)
    await message.answer(texto_tirar(rascunho, marcados), parse_mode="HTML",
                         reply_markup=teclado_tirar(len(rascunho["produtos"]), marcados))


@router.message(ShopeeVideoFluxo.aguardando_produtos_a_tirar, F.text == BOTAO_PRONTO_TIRAR)
async def salvar_produtos_a_tirar(message: types.Message, state: FSMContext):
    rascunho = await _rascunho_da_vez(message, state)
    if not rascunho:
        return
    marcados = sorted((await state.get_data()).get("tirar") or [])
    robo.atualizar(rascunho["id"], tirar=marcados)
    logger.info(f"➖ Shopee Vídeo: {len(marcados)} produto(s) marcado(s) para sair do post.")
    await message.answer(f"➖ Guardado: {numeros_por_extenso(marcados)} "
                         f"{'saem' if len(marcados) > 1 else 'sai'} do post na hora de postar." if marcados else
                         "➖ Guardado: nenhum produto sai do post.")
    await mostrar_texto_do_rascunho(message, state, robo.pegar(rascunho["id"]))


@router.message(ShopeeVideoFluxo.aguardando_produtos_a_tirar)
async def marcar_produto_a_tirar(message: types.Message, state: FSMContext):
    rascunho = await _rascunho_da_vez(message, state)
    if not rascunho:
        return
    total = len(rascunho["produtos"])
    marcados = set((await state.get_data()).get("tirar") or [])
    achado = re.fullmatch(r"Produto (\d+)(?:" + re.escape(MARCA_DE_TIRAR) + ")?", (message.text or "").strip())
    numero = int(achado.group(1)) if achado else 0
    if not 1 <= numero <= total:
        await message.answer(f"Toque no número de um produto, em {BOTAO_PRONTO_TIRAR} ou em Cancelar ❌.",
                             reply_markup=teclado_tirar(total, marcados))
        return
    if numero in marcados:
        marcados.discard(numero)
    elif len(marcados) + 1 >= total:
        await message.answer("🛍️ Pelo menos 1 produto fica no post: desmarque outro antes de marcar este.",
                             reply_markup=teclado_tirar(total, marcados))
        return
    else:
        marcados.add(numero)
    await state.update_data(tirar=sorted(marcados))
    await message.answer(texto_tirar(rascunho, marcados), parse_mode="HTML", reply_markup=teclado_tirar(total, marcados))


# --- Editar ✏️ (P191 1 e P192 1): a miniatura e a legenda da fala de um rascunho ---

NOMES_NO_EDITAR = {edicao_video.MINIATURA_A_DIREITA: "a miniatura à direita",
                   edicao_video.MINIATURA_A_ESQUERDA: "a miniatura à esquerda",
                   edicao_video.SEM_MINIATURA: "sem a miniatura"}
_refazendo = asyncio.Lock()


def linha_do_editar(lado, legenda, sem_fala=""):
    """
    Como o vídeo fica pelo Editar ✏️, numa linha: "a miniatura à esquerda, sem a legenda da fala"; no vídeo
    sem a fala para a legenda, o porquê no lugar dela.
    """
    miniatura = NOMES_NO_EDITAR.get(lado, NOMES_NO_EDITAR[edicao_video.MINIATURA_A_DIREITA])
    if sem_fala:
        return f"{miniatura}, sem a legenda da fala ({sem_fala})"
    return f"{miniatura}, {'com' if legenda else 'sem'} a legenda da fala"


def texto_editar(lado, legenda, sem_fala=""):
    """
    A tela do Editar ✏️ de um rascunho, com o vídeo como está agora (lado e legenda), que os botões marcam com o ✅.
    No vídeo sem a fala para a legenda (sem_fala, o porquê), os botões dela não aparecem: com ou sem, o vídeo
    ficaria igual.
    """
    if sem_fala:
        legenda_da_fala = (f"Legenda da fala: este vídeo não tem ({sem_fala}); por isso, os botões dela não "
                           "aparecem.\n")
    else:
        legenda_da_fala = ("<b>Com Legenda 💬</b> / <b>Sem Legenda 🔇</b>: as palavras faladas escritas embaixo, ao "
                           "lado da seta.\n")
    return ("✏️ <b>Editar este vídeo</b>\n"
            f"Agora ele está assim: <b>{linha_do_editar(lado, legenda, sem_fala)}</b> (o ✅ nos botões de baixo).\n\n"
            "Toque no que quer mudar: o servidor refaz o vídeo na hora (uns minutos, sem usar o celular), com o "
            "mesmo título, os mesmos produtos, a mesma capa e os mesmos textos, e manda a nova versão aqui. Ela só "
            "vai para o celular quando você aprovar.\n\n"
            "<b>Direita ➡️</b> / <b>Esquerda ⬅️</b>: a miniatura da foto do anúncio no canto de cima à direita ou à "
            "esquerda (à esquerda, os textos do alto passam para a direita).\n"
            "<b>Sem Miniatura ✖️</b>: o vídeo vai sem a miniatura.\n"
            f"{legenda_da_fala}"
            "<b>Cancelar ❌</b>: volta ao rascunho sem mudar nada.")


def teclado_editar(lado, legenda, com_legenda=True):
    """
    Os botões do Editar ✏️, dinâmicos: o ✅ marca como o vídeo está agora (lado e legenda). No vídeo sem a fala
    para a legenda, sem os botões dela. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    """
    def botao(rotulo, marcado):
        return KeyboardButton(text=f"{MARCA_DO_EDITAR}{rotulo}" if marcado else rotulo)
    linhas = [[botao(rotulo, valor == lado) for rotulo, valor in LADOS_NO_EDITAR.items()]]
    if com_legenda:
        linhas.append([botao(rotulo, valor == bool(legenda)) for rotulo, valor in LEGENDA_NO_EDITAR.items()])
    linhas.append([KeyboardButton(text="Cancelar ❌")])
    return montar_teclado(linhas)


def _o_video_agora(rascunho):
    """(lado, legenda, sem_fala) do vídeo do rascunho como está agora: o da nova versão ou o da edição."""
    lado, legenda = robo.escolhas_do_rascunho(rascunho)
    return lado, legenda, robo.sem_a_fala(rascunho)


@router.message(F.text == BOTAO_EDITAR, StateFilter("*"))
async def editar_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    rascunho = await _rascunho_da_vez(message, state)
    if not rascunho:
        return
    if not robo.pode_editar(rascunho):
        await message.answer("✏️ Este rascunho não dá para editar: ele não guardou o que a edição precisa (é de "
                             "antes do Editar ✏️ ou tem um produto sem o link).")
        return
    lado, legenda, sem_fala = _o_video_agora(rascunho)
    await state.set_state(ShopeeVideoFluxo.editando_rascunho)
    await message.answer(texto_editar(lado, legenda, sem_fala), parse_mode="HTML",
                         reply_markup=teclado_editar(lado, legenda, not sem_fala))


@router.message(ShopeeVideoFluxo.editando_rascunho, F.text.in_(list(OPCOES_DO_EDITAR)))
async def escolher_no_editar(message: types.Message, state: FSMContext):
    """
    O toque numa opção do Editar ✏️ sem o ✅ refaz o vídeo na hora, no servidor, sem o celular (P192 1), com a
    outra escolha como está; o toque no botão com o ✅ só diz que o vídeo já está assim. Pedido do Rafael (os botões
    mostram como o vídeo está, sem um passo a mais para refazer): DECISOES.md, Shopee Vídeo.
    """
    rascunho = await _rascunho_da_vez(message, state)
    if not rascunho:
        return
    lado, legenda, sem_fala = _o_video_agora(rascunho)
    teclado = teclado_editar(lado, legenda, not sem_fala)
    tipo, valor = OPCOES_DO_EDITAR[message.text]
    if tipo == "legenda" and sem_fala:
        await message.answer(f"⚠️ Este vídeo não tem a legenda da fala ({sem_fala}): com ou sem a legenda, ele fica "
                             "igual. Dá para mudar só a miniatura.", reply_markup=teclado)
        return
    novo_lado, nova_legenda = (valor, legenda) if tipo == "lado" else (lado, valor)
    if novo_lado == lado and bool(nova_legenda) == bool(legenda):
        await message.answer(f"Ele já está assim ({linha_do_editar(lado, legenda, sem_fala)}): o ✅ marca como o vídeo "
                             "está. Toque numa opção sem o ✅ para mudar.", reply_markup=teclado)
        return
    if _refazendo.locked():
        await message.answer("⏳ Já estou refazendo um vídeo. Toque de novo quando ele chegar.", reply_markup=teclado)
        return
    await message.answer(f"⏳ Refazendo o vídeo no servidor ({linha_do_editar(novo_lado, nova_legenda, sem_fala)}). "
                         "Leva uns minutos, sem usar o celular; a nova versão chega aqui.")
    logger.info("✏️ Shopee Vídeo: Editar do rascunho.")
    async with _refazendo:
        try:
            ok, texto = await asyncio.to_thread(robo.reeditar, rascunho["id"], novo_lado, nova_legenda)
        except Exception as e:
            ok, texto = False, f"erro ({type(e).__name__})"
    if not ok:
        await message.answer(f"⚠️ A nova versão não saiu ({html_escape(texto)}). O rascunho continua como estava.",
                             parse_mode="HTML")
    await mostrar_rascunho(message, state, lista=LISTA_DOS_RASCUNHOS, este=rascunho["id"])


@router.message(F.text == BOTAO_MANTER_O_DE_ANTES, StateFilter("*"))
async def manter_o_de_antes_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    rascunho = await _rascunho_da_vez(message, state)
    if not rascunho:
        return
    robo.manter_a_versao_de_antes(rascunho["id"])
    logger.info("↩️ Shopee Vídeo: vídeo de antes mantido no rascunho.")
    await message.answer("↩️ Fica o vídeo de antes; a nova versão saiu.")
    await mostrar_texto_do_rascunho(message, state, robo.pegar(rascunho["id"]))


# --- Celular do robô ---
# Plano do celular de verdade (roteiro_robo_shopee_video.md, fase 1c): parear uma vez,
# com o código que só existe enquanto a janela dele está aberta no celular, e
# reconectar quando a porta muda (o celular reiniciou ou a depuração foi desligada).

def teclado_celular():
    return montar_teclado([[KeyboardButton(text=BOTAO_RECONECTAR), KeyboardButton(text=BOTAO_TELA)],
                           [KeyboardButton(text=BOTAO_PAREAR), KeyboardButton(text=BOTAO_PAREAR_QR)],
                           [KeyboardButton(text=BOTAO_PASSO_A_PASSO), KeyboardButton(text=BOTAO_VOLTAR_ROBO)]])


# Para o Rafael refazer tudo sozinho depois de resetar o celular, talvez meses depois:
# frases curtas, na ordem, com os nomes das telas como aparecem no Motorola. Desde a P386 1 (12/12/2026), só as 3
# partes que o Android e as contas exigem; o resto o servidor liga sozinho depois do pareamento (preparo_no_painel).
PASSO_A_PASSO = (
    "📖 <b>Passo a passo do celular do robô</b>\n"
    "Para quando você resetar o celular guardado (ou trocar de celular). São 3 partes; o resto eu faço sozinho.\n\n"
    "🔁 <b>Só reiniciou?</b> Não precisa de nada: o ajudante liga a Depuração por Wi-Fi sozinho, e eu volto. Se não "
    f"voltar em 15 min, ligue a <b>Depuração por Wi-Fi</b> (parte 3) e toque em <b>{BOTAO_RECONECTAR}</b>.\n"
    "🔑 <b>O bot disse que o celular não reconhece mais o servidor?</b> O pareamento venceu: refaça só o "
    "pareamento (o fim da parte 3).\n\n"
    "1️⃣ <b>O celular:</b> configure, entre na sua conta Google e conecte no <b>Wi-Fi de casa</b>. Deixe no "
    "carregador.\n"
    "2️⃣ <b>Os apps:</b> na Play Store, instale a <b>Shopee</b> e o <b>Tailscale</b>. Na Shopee, entre na sua conta "
    "pessoal (a de sempre; se pedir verificação, resolva com a mão). No Tailscale, entre com a mesma conta de antes e "
    "ligue (aceite o pedido de VPN); depois: Configurações → Rede e Internet → VPN → ⚙️ do Tailscale → ligue <b>VPN "
    "sempre ativa</b>.\n"
    "3️⃣ <b>A depuração e o pareamento:</b> Configurações → Sobre o telefone → toque <b>7 vezes</b> em \"Número da "
    "versão\" (ele pede o PIN). Em Opções do desenvolvedor, ligue a <b>Depuração por Wi-Fi</b> (toque em Permitir e "
    f"marque <b>Sempre permitir nesta rede</b>). Aqui no bot, toque em <b>{BOTAO_PAREAR_QR}</b> e leia o QR com a câmera "
    f"do Motorola (ou <b>{BOTAO_PAREAR}</b>, com o código de 6 dígitos).\n\n"
    "✅ <b>Depois do pareamento, eu faço o resto sozinho</b> e mando aqui um ✅ em cada item, em uns 3 min: o "
    "<b>Manter ativado</b> (\"Nunca deixar a tela em modo ocioso enquanto o telefone estiver carregando\": no "
    f"carregador, a tela não apaga), o <b>{celular_robo.OPCAO_DO_PRAZO}</b> (sem ela, o Android corta o pareamento em "
    "7 dias), que ficam sempre ligadas, a bateria sem restrição da Shopee e do Tailscale, a porta fixa com a "
    "Depuração USB e o ajudante que liga a depuração depois de reiniciar. Se algo não ligar, a mensagem diz onde "
    "ligar com a mão.\n"
    "💡 Não achou uma opção? Use a lupa 🔍 no alto das Configurações e digite o nome dela.\n\n"
    "<b>Uma vez só, no navegador</b> (para o celular não sair da rede depois de uns meses): "
    "login.tailscale.com → Machines → o celular → ⋯ → <b>Disable key expiry</b>. Se o celular antigo "
    "ainda aparecer na lista, pode tirar (⋯ → Remove)."
)


def _data_curta(texto):
    return f"{texto[8:10]}/{texto[5:7]} às {texto[11:16]}" if texto and len(texto) >= 16 else "?"


async def texto_celular():
    dados = celular_robo.ler()
    rede = await asyncio.to_thread(celular_robo.celulares_na_rede)
    conectado = await asyncio.to_thread(celular_robo.conectado_no_painel) if dados.get("porta") else False
    # Conectado, lê o prazo do pareamento na hora (e guarda, para o aviso do alertas.py).
    prazo = await asyncio.to_thread(celular_robo.anotar_prazo, True) if conectado else None
    if not rede:
        linha_rede = "❌ nenhum celular (ligue o Tailscale no celular guardado)"
    else:
        linha_rede = ", ".join(f"<b>{html_escape(c['nome'])}</b> {'✅ ligado' if c['online'] else '⚠️ fora do ar'}"
                               for c in rede)
    pareado = f"✅ em {_data_curta(dados['pareado_em'])}" if dados.get("pareado_em") else "⏳ ainda não"
    if conectado:
        conexao = f"✅ conectado ({html_escape(dados.get('modelo') or 'celular')})"
    elif dados.get("porta"):
        conexao = f"⚠️ desconectado: toque em {BOTAO_RECONECTAR}"
    else:
        conexao = "⏳ ainda não"
    # A porta fixa do adb (P382 1): a troca de ponto de Wi-Fi não derruba mais o celular.
    if dados.get("porta") == celular_robo.PORTA_FIXA:
        linha_fixa = ("✅ ligada: a troca de Wi-Fi não derruba mais o celular, e, depois de reiniciar, o ajudante "
                      "liga a Depuração por Wi-Fi sozinho")
    elif dados.get("porta_fixa_falhou_em"):
        linha_fixa = (f"⚠️ não abriu em {_data_curta(dados['porta_fixa_falhou_em'])}; o servidor tenta de novo "
                      "numa reconexão depois de 24 h")
    else:
        linha_fixa = "⏳ o servidor liga sozinho na próxima conexão"
    if prazo == 0:
        linha_prazo = f"✅ sem prazo ({html_escape(celular_robo.OPCAO_DO_PRAZO)} ligada)"
    elif prazo:
        linha_prazo = (f"⚠️ vence {prazo} dia(s) depois de feito: no Motorola, em Opções do desenvolvedor, ligue "
                       f"<b>{html_escape(celular_robo.OPCAO_DO_PRAZO)}</b>")
    else:
        linha_prazo = "⏳ lido só com o celular conectado"
    linha_preparo = _linha_do_preparo(dados.get("preparo"))
    if conectado and prazo:
        situacao = ("⚠️ <b>Conectado, mas o pareamento vence</b>: ligue no Motorola a opção do "
                    "\"Prazo do pareamento\", abaixo.")
    elif conectado:
        situacao = "✅ <b>Tudo certo</b>: o robô consegue usar o Motorola."
    elif dados.get("pareado_em"):
        situacao = f"⚠️ <b>Desconectado</b>: toque em <b>{BOTAO_RECONECTAR}</b>."
    else:
        situacao = f"⏳ <b>Ainda não ligado ao servidor</b>: siga o <b>{BOTAO_PASSO_A_PASSO}</b>."
    return ("📱 <b>Celular do Robô</b>\n"
            "O Motorola guardado, onde o robô automático posta. Ele fala com o servidor pela rede "
            "privada (Tailscale).\n\n"
            f"{situacao}\n"
            f"🌐 Na rede privada: {linha_rede}\n"
            f"🔗 Pareado: {pareado}\n"
            f"📶 Conexão: {conexao}\n"
            f"🔒 Porta fixa: {linha_fixa}\n"
            f"⏳ Prazo do pareamento: {linha_prazo}\n"
            f"🧰 Preparo: {linha_preparo}\n\n"
            "<b>O que cada botão faz</b>\n"
            f"🔄 <b>{BOTAO_RECONECTAR}</b>: use quando aparecer \"desconectado\". O servidor acha o "
            "celular sozinho; se não achar, ligue a Depuração por Wi-Fi no Motorola e toque de novo.\n"
            f"🖥️ <b>{BOTAO_TELA}</b>: manda aqui um link de 30 min para ver e tocar na tela do Motorola de "
            "longe (por exemplo, para resolver a verificação da Shopee).\n"
            f"🔗 <b>{BOTAO_PAREAR}</b>: depois de resetar o Motorola, trocar de celular ou quando eu disser que o "
            "celular não reconhece mais o servidor (o pareamento venceu).\n"
            f"📷 <b>{BOTAO_PAREAR_QR}</b>: o mesmo pareamento, lendo com a câmera do Motorola um QR que eu mando "
            f"aqui (se não der, o {BOTAO_PAREAR} com o código de 6 dígitos).\n"
            f"📖 <b>{BOTAO_PASSO_A_PASSO}</b>: o guia completo para deixar o celular pronto de novo.")


def _linha_do_preparo(preparo):
    """O último preparo do celular (P386 1) numa linha: tudo pronto, ou o que falta, com a hora."""
    if not preparo or not preparo.get("itens"):
        return "⏳ na próxima conexão, eu confiro e ligo sozinho o que faltar"
    faltando = [item["item"] for item in preparo["itens"] if item["estado"] == "falta"]
    quando = _data_curta(preparo.get("em"))
    if not faltando:
        return f"✅ tudo pronto (conferido em {quando})"
    return f"⚠️ falta {html_escape(', '.join(faltando))} (conferido em {quando})"


# O preparo do celular depois da conexão pelo painel (P386 1): o aviso com o ✅ de cada item sai aqui na conversa, e o
# ajudante que falta é instalado pelo explorar numa unidade própria do systemd (o vigia do aviso do Play Protect só
# existe nele), uma de cada vez; o bot também o instala sozinho quando o preparo de outra conexão o viu faltando
# (instalar_o_ajudante_que_falta). Decisão do Rafael: DECISOES.md, Shopee Vídeo.
UNIDADE_DO_AJUDANTE_DO_CELULAR = "celular-ajudante"
POSTADOR = os.path.join(os.path.dirname(ROBO), "postador_shopee_video.py")
MAXIMO_DO_AJUDANTE = 30 * 60
_ajudante_do_celular = asyncio.Lock()
_tarefas_do_preparo = set()


async def _ajudante_pelo_explorar():
    """
    O explorar com os passos do ajudante (instalar e testar, celular_robo.AJUDANTE_PELO_EXPLORAR) numa unidade própria
    do systemd, e espera ela acabar. False quando o servidor não deixa criar a unidade (ou já há uma rodando).
    """
    criada = await _comando(
        "sudo", "-n", "systemd-run", f"--unit={UNIDADE_DO_AJUDANTE_DO_CELULAR}", "--collect", "--quiet",
        f"--uid={os.getuid()}", f"--working-directory={os.path.dirname(ROBO)}",
        f"--property=RuntimeMaxSec={MAXIMO_DO_AJUDANTE}", "--property=SyslogIdentifier=celular_ajudante",
        "--setenv=PYTHONUNBUFFERED=1", sys.executable, POSTADOR, "--explorar", "--celular",
        celular_robo.AJUDANTE_PELO_EXPLORAR)
    if criada != 0:
        registro_processos.registrar("shopee_video", "celular: preparo", "ajudante não começou",
                                     "a unidade do explorar não foi criada", ok=False)
        return False
    for _ in range((MAXIMO_DO_AJUDANTE + 60) // 10):
        await asyncio.sleep(10)
        if await _comando("systemctl", "is-active", "--quiet", UNIDADE_DO_AJUDANTE_DO_CELULAR) != 0:
            break
    return True


async def _instalar_o_ajudante_e_conferir():
    """
    O ajudante que faltava instalado e testado pelo explorar, e o preparo feito de novo depois: o relatório com o item
    do ajudante (celular_robo.marcar_o_ajudante_instalado), ou None sem o celular. Um de cada vez.
    """
    async with _ajudante_do_celular:
        celular_robo.anotar_a_tentativa_do_ajudante()
        if not await _ajudante_pelo_explorar():
            return None
        relatorio = await asyncio.to_thread(celular_robo.preparar_o_celular)
        return celular_robo.marcar_o_ajudante_instalado(relatorio) if relatorio else None


async def preparo_no_painel(message, inicio):
    """
    Depois da conexão pelo painel (o pareamento, o Reconectar e a porta mandada; P386 1): o preparo desta conexão (o do
    reconectar_sozinho, feito depois de `inicio`) ou um agora, e o aviso com o ✅ de cada item aqui na conversa. Com o
    ajudante faltando, o aviso diz que ele está sendo instalado, e o resultado vem numa 2ª mensagem, sem prender o
    painel.
    """
    relatorio = celular_robo.ler().get("preparo")
    if not relatorio or (relatorio.get("em") or "") < inicio:
        relatorio = await asyncio.to_thread(celular_robo.preparar_o_celular)
    if not relatorio:
        return
    if not relatorio.get("ajudante_falta") or _ajudante_do_celular.locked():
        await message.answer(celular_robo.texto_do_preparo(relatorio), parse_mode="HTML")
        return
    await message.answer(celular_robo.texto_do_preparo(relatorio) + "\n\n⏳ Instalando o ajudante agora (uns 3 min); "
                         "aviso aqui quando terminar.", parse_mode="HTML")

    async def depois():
        final = await _instalar_o_ajudante_e_conferir()
        if final:
            await message.answer(celular_robo.texto_do_preparo(
                final, "🧰 <b>Celular do robô: o ajudante</b> (P386 1)"), parse_mode="HTML")
        else:
            await message.answer("⚠️ O ajudante não foi instalado agora (o explorar não começou ou o celular saiu). "
                                 "Eu tento de novo sozinho no Horário do Robô.")

    tarefa = asyncio.ensure_future(depois())
    _tarefas_do_preparo.add(tarefa)
    tarefa.add_done_callback(_tarefas_do_preparo.discard)


async def instalar_o_ajudante_que_falta(agora=None):
    """
    O ajudante que o preparo de uma conexão fora do painel viu faltando (P386 1), instalado pelo bot no Horário do
    Robô, com o celular conectado, uma tentativa a cada celular_robo.TENTATIVA_DO_AJUDANTE_REPETE; o resultado vai ao
    privado. Não espera a instalação: devolve True se a começou.
    """
    if _ajudante_do_celular.locked() or not celular_robo.ajudante_por_instalar(agora) \
            or not robo.ps.no_horario_das_rodadas(agora) or not await asyncio.to_thread(celular_robo.conectado):
        return False

    async def instalar():
        final = await _instalar_o_ajudante_e_conferir()
        if final:
            await asyncio.to_thread(celular_robo.mandar_html, celular_robo.texto_do_preparo(
                final, "🧰 <b>Celular do robô: o ajudante</b> (P386 1)"))

    tarefa = asyncio.ensure_future(instalar())
    _tarefas_do_preparo.add(tarefa)
    tarefa.add_done_callback(_tarefas_do_preparo.discard)
    return True


async def mostrar_celular(message: types.Message, state: FSMContext):
    await state.set_state(ShopeeVideoFluxo.celular)
    await message.answer(await texto_celular(), parse_mode="HTML", reply_markup=teclado_celular())


@router.message(F.text == BOTAO_CELULAR, StateFilter("*"))
async def celular_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    logger.info("📱 Acessando o celular do robô.")
    await mostrar_celular(message, state)


@router.message(F.text == BOTAO_PASSO_A_PASSO, StateFilter("*"))
async def passo_a_passo_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await state.set_state(ShopeeVideoFluxo.celular)
    await message.answer(PASSO_A_PASSO, parse_mode="HTML", reply_markup=teclado_celular())


@router.message(F.text == BOTAO_TELA, StateFilter("*"))
async def abrir_tela_handler(message: types.Message, state: FSMContext):
    """
    A tela do celular no navegador, para o Rafael resolver a verificação ou mexer no app
    de longe. O link vai no privado (pelo avisar_rafael), nunca no log.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    if not _admin(message): return
    await state.set_state(ShopeeVideoFluxo.celular)
    if not await asyncio.to_thread(celular_robo.conectado):
        await message.answer(f"⚠️ O celular está desconectado: toque em {BOTAO_RECONECTAR} primeiro.",
                             reply_markup=teclado_celular())
        return
    await message.answer("⏳ Abrindo a tela do celular (leva até 1 min)...")
    logger.info("🖥️ Abrindo a tela do celular do robô.")
    if await asyncio.to_thread(av.abrir_tela, True):
        await message.answer(
            "✅ O link da tela chegou aqui no privado e vale 30 min. Na página, toque em "
            "<b>Terminei</b> quando acabar: enquanto ela está aberta, o robô não mexe no celular.",
            parse_mode="HTML", reply_markup=teclado_celular())
        return
    motivo = av._ler_estado_tela().removeprefix("erro: ") or "não respondeu a tempo"
    await message.answer(f"❌ A tela não abriu ({html_escape(motivo)}). Tente de novo daqui a pouco.",
                         parse_mode="HTML", reply_markup=teclado_celular())


@router.message(F.text == BOTAO_VOLTAR, StateFilter("*"))
async def voltar_ao_painel(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_painel(message, state)


async def _seguir_com_celular(message, state, celular, acao):
    """Com o celular escolhido, pede o código (parear), pareia pelo QR (qr) ou pede a porta (reconectar)."""
    await state.update_data(celular_ip=celular["ip"], celular_nome=celular["nome"])
    nome = html_escape(celular["nome"])
    if acao == "qr":
        await _parear_pelo_qr(message, state, celular)
        return
    if acao == "parear":
        await message.answer(
            f"🔗 <b>Parear o celular</b> ({nome})\n\n"
            "No celular guardado:\n"
            "1. Opções do desenvolvedor → <b>Depuração por Wi-Fi</b>.\n"
            "2. Toque em <b>Parear dispositivo com código de pareamento</b>.\n"
            "3. Mande aqui o <b>código de 6 dígitos</b> e a <b>porta</b> (o número depois dos dois-pontos "
            "em \"Endereço IP e porta\"), assim: <code>123456 37123</code>.\n\n"
            "<i>Deixe a janela do código aberta até eu responder. Apago a sua mensagem logo depois de "
            "usar o código.</i>",
            parse_mode="HTML", reply_markup=teclado_cancelar)
        await state.set_state(ShopeeVideoFluxo.aguardando_pareamento)
    else:
        await message.answer(
            f"🔄 <b>Conectar ao celular</b> ({nome})\n\n"
            "No celular guardado, abra Opções do desenvolvedor → <b>Depuração por Wi-Fi</b> (ligada). "
            "No alto aparece <b>Endereço IP e porta</b>: mande aqui só a <b>porta</b>, o número depois "
            "dos dois-pontos (ex.: <code>41235</code>).",
            parse_mode="HTML", reply_markup=teclado_cancelar)
        await state.set_state(ShopeeVideoFluxo.aguardando_porta)


async def _escolher_celular(message, state, acao):
    """Acha o celular ligado na rede privada; com mais de um, pergunta qual."""
    online = [c for c in await asyncio.to_thread(celular_robo.celulares_na_rede) if c["online"]]
    if not online:
        await message.answer(
            "⚠️ Não achei nenhum celular ligado na rede privada. No celular guardado, confira se o "
            "<b>Tailscale</b> está ligado e se ele está no Wi-Fi.", parse_mode="HTML", reply_markup=teclado_celular())
        return
    salvo = next((c for c in online if c["ip"] == celular_robo.ler().get("ip")), None)
    if salvo or len(online) == 1:
        await _seguir_com_celular(message, state, salvo or online[0], acao)
        return
    await state.update_data(acao_celular=acao, celulares=online)
    await message.answer("Qual destes é o celular guardado?", reply_markup=montar_teclado(
        [[KeyboardButton(text=c["nome"])] for c in online] + [[KeyboardButton(text="Cancelar ❌")]]))
    await state.set_state(ShopeeVideoFluxo.aguardando_escolha_celular)


@router.message(F.text == BOTAO_PAREAR, StateFilter("*"))
async def pedir_pareamento(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await _escolher_celular(message, state, "parear")


@router.message(F.text == BOTAO_PAREAR_QR, StateFilter("*"))
async def pedir_pareamento_pelo_qr(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await _escolher_celular(message, state, "qr")


# O andamento do pareamento pelo QR, na legenda do QR, trocado a cada tanto, com um relógio que
# gira: o que o Motorola já fez, o que o servidor está fazendo e o tempo do prazo (pedido do
# Rafael, vídeo de 05/11/2026: DECISOES.md, Shopee Vídeo).
ANDAMENTO_DO_QR_A_CADA = 6
RELOGIOS_DO_QR = "🕐🕑🕒🕓🕔🕕🕖🕗🕘🕙🕚🕛"


def _andamento_do_qr(etapa, detalhe, segundos, passo):
    """As linhas do andamento do pareamento pelo QR (etapa e detalhe do celular_robo.parear_pelo_qr)."""
    if etapa == "procurando":
        motorola = "⏳ esperando você ler o QR"
        servidor = "🔎 procurando, pela rede privada, o pareamento que o Motorola abre ao ler o QR"
    elif etapa == "pareando":
        motorola = "✅ leu o QR e abriu o pareamento"
        servidor = f"📡 pareando (tentativa {detalhe} de {celular_robo.TENTATIVAS_POR_PORTA_DO_QR})"
    else:
        motorola = "✅ leu o QR e abriu o pareamento"
        servidor = f"⚠️ a tentativa não completou ({detalhe[:120]}); sigo tentando até o fim do prazo"
    total = celular_robo.ESPERA_DO_QR
    return (f"\n\n<b>Agora</b> {RELOGIOS_DO_QR[passo % len(RELOGIOS_DO_QR)]} {segundos // 60}:{segundos % 60:02d} "
            f"de {total // 60}:{total % 60:02d}\n📱 Motorola: {html_escape(motorola)}\n🖥️ Servidor: "
            f"{html_escape(servidor)}")


async def _parear_pelo_qr(message, state, celular):
    """
    O pareamento pelo QR (P149 2): manda o QR, espera o Rafael ler com a câmera do Motorola, pareia
    na porta que o celular abre e conecta. A legenda do QR mostra o andamento enquanto isso
    (_andamento_do_qr), e o QR (com a senha do pareamento) sai da conversa no fim.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    await state.set_state(ShopeeVideoFluxo.celular)
    await message.answer("⏳ Preparando o QR (uns 30 s)…")
    # As portas abertas antes do QR (a da Depuração por Wi-Fi): a do pareamento é a que aparece depois.
    antes = set(await asyncio.to_thread(celular_robo.portas_abertas, celular["ip"]))
    _nome, senha, texto = celular_robo.novo_qr()
    minutos = celular_robo.ESPERA_DO_QR // 60
    legenda = ("📷 <b>Parear pelo QR</b>\n\nNo Motorola: Opções do desenvolvedor → <b>Depuração por Wi-Fi</b> → "
               "<b>Parear o dispositivo com um código QR</b>, e aponte a câmera para este QR (aberto em outra "
               f"tela, como o seu celular ou o computador).\n\n<i>Fico procurando o celular por até {minutos} "
               "min. Apago o QR depois.</i>")
    foto = await message.answer_photo(BufferedInputFile(celular_robo.imagem_do_qr(texto), "qr.png"),
                                      caption=legenda + _andamento_do_qr("procurando", "", 0, 0), parse_mode="HTML")
    andamento = {"etapa": "procurando", "detalhe": ""}
    tarefa = asyncio.ensure_future(asyncio.to_thread(
        celular_robo.parear_pelo_qr, celular["ip"], senha, antes,
        avisar=lambda etapa, detalhe="": andamento.update(etapa=etapa, detalhe=detalhe)))
    relogio = asyncio.get_running_loop().time
    inicio, passo = relogio(), 0
    while not tarefa.done():
        await asyncio.wait({tarefa}, timeout=ANDAMENTO_DO_QR_A_CADA)
        if tarefa.done():
            break
        passo += 1
        try:
            await foto.edit_caption(caption=legenda + _andamento_do_qr(
                andamento["etapa"], andamento["detalhe"], int(relogio() - inicio), passo), parse_mode="HTML")
        except Exception as e:
            logger.debug(f"Celular do robô: o andamento do QR não foi atualizado ({type(e).__name__}).")
    ok, motivo = tarefa.result()
    try:
        await foto.delete()
    except Exception as e:
        logger.warning(f"⚠️ Celular do robô: não consegui apagar o QR do pareamento ({type(e).__name__}).")
    if not ok:
        logger.warning(f"⚠️ Celular do robô: pareamento pelo QR falhou ({motivo}).")
        await message.answer(f"⚠️ Não pareou pelo QR: {html_escape(motivo)}. No Motorola, toque em voltar para sair "
                             "do “Pareando dispositivo…”. Tente de novo, ou use o "
                             f"{BOTAO_PAREAR} (o código de 6 dígitos).", reply_markup=teclado_celular())
        return
    logger.info("✅ Celular do robô: pareado pelo QR.")
    await message.answer("✅ <b>Pareado pelo QR!</b> ⏳ Conectando ao celular…", parse_mode="HTML")
    inicio = celular_robo._agora()
    ok, resultado = await asyncio.to_thread(celular_robo.reconectar_sozinho, avisar=False)
    if ok:
        await message.answer(f"✅ <b>Celular conectado:</b> {html_escape(resultado)}.", parse_mode="HTML")
        await preparo_no_painel(message, inicio)
    else:
        await message.answer(f"⚠️ Pareou, mas não conectou: {html_escape(resultado)}. Toque em {BOTAO_RECONECTAR}.")
    await mostrar_celular(message, state)


@router.message(F.text == BOTAO_RECONECTAR, StateFilter("*"))
async def pedir_reconexao(message: types.Message, state: FSMContext):
    """Primeiro procura a porta nova sozinho; só pede a porta ao Rafael se não achar."""
    if not _admin(message): return
    if not celular_robo.ler().get("pareado_em"):
        await message.answer(f"⚠️ O celular ainda não foi pareado: toque em {BOTAO_PAREAR} primeiro.",
                             reply_markup=teclado_celular())
        return
    await message.answer("⏳ Procurando o celular guardado (pode levar até 3 min)...")
    inicio = celular_robo._agora()
    ok, resultado = await asyncio.to_thread(celular_robo.reconectar_sozinho, avisar=False)
    if ok:
        logger.info("✅ Celular do robô: reconectado sozinho.")
        await message.answer(f"✅ <b>Celular conectado:</b> {html_escape(resultado)}.", parse_mode="HTML")
        await preparo_no_painel(message, inicio)
        await mostrar_celular(message, state)
        return
    if celular_robo.pede_pareamento(resultado):
        logger.warning("⚠️ Celular do robô: o pareamento venceu; o Rafael precisa parear de novo.")
        await message.answer(f"⚠️ Não reconectei: {html_escape(resultado)}.", reply_markup=teclado_celular())
        await state.set_state(ShopeeVideoFluxo.celular)
        return
    await message.answer(f"⚠️ Não achei sozinho: {html_escape(resultado)}.")
    await _escolher_celular(message, state, "reconectar")


# --- Respostas dentro de cada ajuste ---
# Ficam depois de todos os botões: no aiogram ganha o primeiro handler que casar, e um
# botão do painel tocado no meio de um ajuste tem de abrir o botão, não virar resposta.

@router.message(StateFilter(ShopeeVideoFluxo.aguardando_tipo_faixa, ShopeeVideoFluxo.aguardando_faixa))
async def confirmar_faixa(message: types.Message, state: FSMContext):
    # Sem tocar em Faixa ou Fixo, um "5-10" ou "6" digitado direto também vale.
    tipo = (await state.get_data()).get("tipo_faixa")
    faixa, aviso = ler_faixa_escolhida(message.text, tipo, com_exemplos_de_agora(FAIXA_DO_ASSISTENTE), MAXIMO_POR_DIA)
    if aviso:
        await message.answer(aviso, parse_mode="HTML", reply_markup=teclado_cancelar if tipo else teclado_faixa_ou_fixo)
        return
    piso, topo = faixa
    await state.update_data(faixa=[piso, topo])
    await message.answer(f"Definir <b>{rotulo_faixa(piso, topo)}</b> vídeos por dia?",
                         parse_mode="HTML", reply_markup=teclado_aprovar_cancelar)
    await state.set_state(ShopeeVideoFluxo.aguardando_confirmacao_faixa)


@router.message(ShopeeVideoFluxo.aguardando_confirmacao_faixa, F.text == "Aprovar ✅")
async def salvar_faixa(message: types.Message, state: FSMContext):
    piso, topo = (await state.get_data())["faixa"]
    alterar_config(limite_min=piso, limite_max=topo)
    exemplos.lembrar_faixa(FAIXA_DO_ASSISTENTE["nome"], piso, topo)
    logger.info(f"✅ Shopee Vídeo: {piso} a {topo} vídeos por dia.")
    await message.answer(f"✅ Vídeos por dia: <b>{rotulo_faixa(piso, topo)}</b>.", parse_mode="HTML")
    await mostrar_assistente(message, state)


@router.message(ShopeeVideoFluxo.aguardando_janela)
async def confirmar_janela(message: types.Message, state: FSMContext):
    janela = interpretar_janela(message.text)
    if not janela:
        await message.answer(
            f"⚠️ Use o formato <code>{exemplo_do_horario(ler_config(), False)}</code>, com o início menor que "
            "o fim (de 0 a 24).",
            parse_mode="HTML", reply_markup=teclado_janela_dia_todo)
        return
    inicio, fim = janela
    await state.update_data(janela=[inicio, fim])
    await message.answer(f"Postar <b>{rotulo_janela(inicio, fim)}</b>?", parse_mode="HTML", reply_markup=teclado_aprovar_cancelar)
    await state.set_state(ShopeeVideoFluxo.aguardando_confirmacao_janela)


@router.message(ShopeeVideoFluxo.aguardando_confirmacao_janela, F.text == "Aprovar ✅")
async def salvar_janela(message: types.Message, state: FSMContext):
    inicio, fim = (await state.get_data())["janela"]
    alterar_config(inicio=inicio, fim=fim)
    exemplos.lembrar_janela("shopee_video_assistente", inicio, fim)
    logger.info(f"✅ Shopee Vídeo: janela {inicio}h-{fim}h.")
    await message.answer(f"✅ Horário de postagem: <b>{rotulo_janela(inicio, fim)}</b>.", parse_mode="HTML")
    await mostrar_assistente(message, state)


@router.message(ShopeeVideoFluxo.aguardando_confirmacao_pausa,
                F.text.in_(["Confirmar Pausa ✅", "Confirmar Retomada ✅"]))
async def salvar_pausa(message: types.Message, state: FSMContext):
    pausar = message.text == "Confirmar Pausa ✅"
    alterar_config(pausado=pausar)
    logger.info(f"✅ Shopee Vídeo {'pausado' if pausar else 'retomado'}.")
    await message.answer("⏸️ Modo assistente <b>pausado</b>." if pausar
                         else "▶️ Modo assistente <b>retomado</b>.", parse_mode="HTML")
    await mostrar_assistente(message, state)


@router.message(ShopeeVideoFluxo.aguardando_fonte, F.text.in_(list(assistente.FONTES.values())))
async def salvar_fonte(message: types.Message, state: FSMContext):
    fonte = next(chave for chave, nome in assistente.FONTES.items() if nome == message.text)
    alterar_config(fonte=fonte)
    logger.info(f"✅ Shopee Vídeo: vídeos de {fonte}.")
    await message.answer(f"✅ Fonte dos vídeos: <b>{message.text}</b>.", parse_mode="HTML")
    await mostrar_painel(message, state)


@router.message(StateFilter(ShopeeVideoFluxo.aguardando_tipo_faixa_robo, ShopeeVideoFluxo.aguardando_faixa_robo))
async def confirmar_faixa_robo(message: types.Message, state: FSMContext):
    tipo = (await state.get_data()).get("tipo_faixa")
    faixa, aviso = ler_faixa_escolhida(message.text, tipo, com_exemplos_de_agora(FAIXA_DO_ROBO), robo.MAXIMO_POR_DIA)
    if aviso:
        await message.answer(aviso, parse_mode="HTML", reply_markup=teclado_cancelar if tipo else teclado_faixa_ou_fixo)
        return
    piso, topo = faixa
    await state.update_data(faixa=[piso, topo])
    await message.answer(f"Definir <b>{rotulo_faixa(piso, topo)}</b> rascunhos por dia?",
                         parse_mode="HTML", reply_markup=teclado_aprovar_cancelar)
    await state.set_state(ShopeeVideoFluxo.aguardando_confirmacao_faixa_robo)


@router.message(ShopeeVideoFluxo.aguardando_confirmacao_faixa_robo, F.text == "Aprovar ✅")
async def salvar_faixa_robo(message: types.Message, state: FSMContext):
    piso, topo = (await state.get_data())["faixa"]
    alterar_config(robo_limite_min=piso, robo_limite_max=topo)
    exemplos.lembrar_faixa(FAIXA_DO_ROBO["nome"], piso, topo)
    logger.info(f"✅ Shopee Vídeo: robô com {piso} a {topo} rascunhos por dia.")
    await message.answer(f"✅ Rascunhos por dia: <b>{rotulo_faixa(piso, topo)}</b>.{replanejar_hoje()}",
                         parse_mode="HTML")
    await mostrar_robo(message, state)


@router.message(ShopeeVideoFluxo.aguardando_janela_robo)
async def confirmar_janela_robo(message: types.Message, state: FSMContext):
    janela = interpretar_janela(message.text)
    if not janela:
        await message.answer(
            f"⚠️ Use o formato <code>{exemplo_do_horario(ler_config(), True)}</code>, com o início menor que "
            "o fim (de 0 a 24).",
            parse_mode="HTML", reply_markup=teclado_janela_dia_todo)
        return
    inicio, fim = janela
    await state.update_data(janela=[inicio, fim])
    await message.answer(f"Robô trabalhando <b>{rotulo_janela(inicio, fim)}</b>?", parse_mode="HTML",
                         reply_markup=teclado_aprovar_cancelar)
    await state.set_state(ShopeeVideoFluxo.aguardando_confirmacao_janela_robo)


@router.message(ShopeeVideoFluxo.preparar_de_onde, F.text.in_(list(ORIGEM_DO_BOTAO)))
async def preparar_de_onde_handler(message: types.Message, state: FSMContext):
    """
    Um rascunho na hora, a mais do plano do dia, mesmo pausado ou fora do Horário do Robô, com o vídeo da origem
    tocada (P243): para testar ou ter mais um. Ele entra em Rascunhos do Robô 📝 como os outros.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    if not _admin(message): return
    if robo_ocupado():
        await message.answer("⏳ O robô está no meio de uma rodada no celular. Tente de novo em alguns minutos.")
        return
    de = ORIGEM_DO_BOTAO[message.text]
    pode, motivo = robo.o_de_ia_pode()
    if de == "ia" and not pode:
        await message.answer(f"✨ {motivo[:1].upper()}{motivo[1:]}. Toque em {BOTAO_PREPARAR_DO_GRUPO} para um vídeo "
                             "do grupo.", reply_markup=teclado_preparar())
        return
    logger.info(f"⚡ Shopee Vídeo: Preparar 1 Agora ({de}).")
    # Acima do teto pelos pontos de penalidade, o botão continua valendo, com o aviso (P145).
    aviso = apelacoes.aviso_acima_do_teto(robo.rascunhos_de_hoje(), rascunhos_hoje(ler_config()),
                                          apelacoes.pontos_de_agora(robo.ler_estado()))
    chega = (f"Em uns 5 a 10 min ele chega em {BOTAO_RASCUNHOS}, e o robô avisa aqui; se o vídeo tiver um problema "
             "próprio, ele passa sozinho ao próximo (até 3), e se algo impedir, ele diz o quê.")
    if de == "fonte":
        texto = f"⚡ Preparando 1 rascunho agora no Motorola, com o próximo vídeo do grupo. {chega}"
    elif de == "ia" and robo.flow.video_pronto():
        texto = ("✨ Preparando 1 rascunho agora no Motorola, com o vídeo de IA pronto que esperava. Em uns 5 a 10 min "
                 f"ele chega em {BOTAO_RASCUNHOS}, e o robô avisa aqui.")
    elif de == "ia":
        texto = ("✨ Preparando 1 rascunho agora com um vídeo de IA: o robô escolhe o produto, faz o vídeo no Google "
                 "Flow do Motorola e confere; depois ele vira o rascunho. Leva uns 20 a 40 min, e o robô avisa aqui "
                 "cada passo.")
    else:
        texto = ("🎲 Preparando 1 rascunho agora no Motorola: o robô sorteia entre um vídeo do grupo e um de IA e "
                 "avisa aqui o que saiu."
                 + ("" if pode else " Hoje o De IA já chegou ao limite: vai um vídeo do grupo."))
    await state.set_state(ShopeeVideoFluxo.menu_robo)
    await message.answer(texto + aviso, parse_mode="HTML", reply_markup=teclado_robo(ler_config()))
    asyncio.create_task(preparar_agora(de))


@router.message(ShopeeVideoFluxo.fazer_agora)
async def pedir_atividade_agora(message: types.Message, state: FSMContext):
    """
    A tecla de uma atividade no Fazer Agora: a que ainda não saiu hoje até o limite do dia fica pedida,
    e o robô a faz na próxima folga do celular; a que já saiu, ele avisa e não repete (P162 1).
    """
    if not _admin(message): return
    atividade = atividade_da_tecla(message.text)
    if not atividade:
        await message.answer(f"Toque numa das atividades ou em {BOTAO_VOLTAR_ROBO}.", reply_markup=teclado_fazer_agora())
        return
    nome = robo.ATIVIDADES_DO_FAZER_AGORA[atividade][0]
    pedido, feitas, limite = robo.pedir_agora(atividade)
    if not pedido and not limite:
        texto = (f"{MARCA_DO_DESLIGADO} <b>{nome}</b> está com 0 por dia em Robô Automático 🤖 → {BOTAO_COMENTARIOS}. "
                 "Mude a faixa lá para o robô fazer.")
    elif not pedido:
        conta = f" ({feitas} de {limite}, o limite do dia)" if limite > 1 else ""
        texto = f"✅ {nome} já saiu hoje{conta}. Não repito, para não passar do limite do dia."
    else:
        logger.info("⏩ Shopee Vídeo: Fazer Agora.")
        texto = (f"⏩ Pedido anotado: o robô faz <b>{nome}</b> na próxima folga do celular"
                 + (" (agora ele está no meio de uma rodada; faz logo depois)" if robo_ocupado() else "")
                 + " e avisa aqui como foi.")
        asyncio.create_task(rodar_robo("--fazer"))
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_fazer_agora())


@router.message(ShopeeVideoFluxo.aguardando_confirmacao_janela_robo, F.text == "Aprovar ✅")
async def salvar_janela_robo(message: types.Message, state: FSMContext):
    inicio, fim = (await state.get_data())["janela"]
    alterar_config(robo_inicio=inicio, robo_fim=fim)
    exemplos.lembrar_janela("shopee_video_robo", inicio, fim)
    logger.info(f"✅ Shopee Vídeo: Horário do Robô {inicio}h-{fim}h.")
    await message.answer(f"✅ Horário do robô: <b>{rotulo_janela(inicio, fim)}</b>.{replanejar_hoje()}",
                         parse_mode="HTML")
    await mostrar_robo(message, state)


@router.message(ShopeeVideoFluxo.aguardando_confirmacao_pausa_robo,
                F.text.in_(["Confirmar Pausa ✅", "Confirmar Retomada ✅"]))
async def salvar_pausa_robo(message: types.Message, state: FSMContext):
    """
    Pausar: o robô para e o assistente volta a mandar no privado. Retomar: antes, o
    servidor acha o celular sozinho (a porta da Depuração por Wi-Fi muda); sem o celular,
    continua pausado e diz o que fazer.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    if message.text == "Confirmar Pausa ✅":
        alterar_config(robo_pausado=True, robo_pausa_motivo="")
        logger.info("✅ Robô automático da Shopee Vídeo pausado.")
        config = ler_config()
        if pausa_no_meio_do_curso(config):
            # No meio do curso, a pausa vale como a do curso e volta sozinha no fim (pedido do Rafael, 07/12/2026).
            alterar_config(robo_pausa_motivo=cursos_robo.MOTIVO_DA_PAUSA)
            await message.answer("⏸️ Robô automático <b>pausado</b>, e o celular fica só no curso. Quando o curso "
                                 "terminar, o robô volta a postar sozinho. Enquanto isso, o modo assistente manda as "
                                 "postagens aqui no privado.", parse_mode="HTML")
            await mostrar_robo(message, state)
            return
        if robo.suspensa(config):
            await message.answer(
                "⏸️ Robô automático <b>pausado</b>. A conta de Shopee Vídeo está suspensa pela Shopee até "
                f"{robo.quando_acaba(robo.suspenso_ate(config))}. Depois disso, o robô continua pausado e o modo "
                "assistente volta a mandar as postagens aqui (se ele não estiver pausado).", parse_mode="HTML")
        else:
            await message.answer("⏸️ Robô automático <b>pausado</b>. O modo assistente volta a mandar as "
                                 "postagens aqui no privado.", parse_mode="HTML")
        await mostrar_robo(message, state)
        return
    await message.answer("⏳ Procurando o celular guardado (pode levar até 3 min)...")
    ok, resultado = await asyncio.to_thread(celular_robo.reconectar_sozinho)
    if not ok:
        logger.warning(f"⚠️ Robô automático: não retomou, celular fora ({resultado}).")
        if celular_robo.pede_pareamento(resultado):
            dica = "Depois de parear, toque de novo em <b>Retomar Postagem ▶️</b>."
        else:
            dica = ("No Motorola: Configurações → Sistema → Opções do desenvolvedor → ligue a <b>Depuração por "
                    "Wi-Fi</b> (se ela já estiver ligada, desligue e ligue de novo) e confira se o <b>Tailscale</b> "
                    "está ligado. Depois toque de novo em <b>Retomar Postagem ▶️</b>. Se ainda não der, pareie de "
                    "novo em <b>Celular do Robô 📱 → Parear Celular 🔗</b> e deixe ligada, nas Opções do "
                    f"desenvolvedor, a opção <b>{html_escape(celular_robo.OPCAO_DO_PRAZO)}</b>.")
        await message.answer(
            f"⚠️ Não retomei: {html_escape(resultado)}.\n\n{dica} Enquanto isso, o modo assistente continua "
            "mandando as postagens aqui.", parse_mode="HTML")
        await mostrar_robo(message, state)
        return
    # A hora da retomada: o alerta de robô sem rodar conta dela, não da rodada de antes da pausa.
    alterar_config(robo_pausado=False, robo_pausa_motivo="",
                   robo_retomado_em=datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S"))
    logger.info("✅ Robô automático da Shopee Vídeo retomado.")
    config = ler_config()
    suspensao = (f"\n\n⛔ A conta de Shopee Vídeo está suspensa pela Shopee até "
                 f"{robo.quando_acaba(robo.suspenso_ate(config))}: ele começa sozinho depois disso."
                 if robo.suspensa(config) else "")
    # Por que o celular tinha saído, lido nele agora na volta (celular_robo.motivo_da_queda).
    queda = celular_robo.ler().get("ultima_queda") or {}
    agora_menos = (datetime.now(fuso_horario) - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
    motivo_da_queda = (f"\n\n📵 Por que o celular tinha saído: {html_escape(queda['motivo'])}."
                       if queda.get("motivo") and (queda.get("voltou_em") or "") >= agora_menos else "")
    # O que ficou para trás hoje volta espalhado no resto do dia, nunca colado (o robô:
    # recuperar_horarios e o_que_fazer). Pedido do Rafael (01/11): DECISOES.md, Shopee Vídeo.
    estado = robo.estado_do_dia(config)
    perdidos = robo.horarios_vencidos(estado) - estado["feitos"]
    # Os vídeos que o assistente mandou com o robô sem o celular e o Rafael marcou com Postei ✅
    # fecham horários do plano de hoje, primeiro os que passaram (P156 1); os que ainda estão sem
    # o toque, ele pode marcar agora.
    cobertos = len(robo.cobertos_pelo_assistente(estado))
    sem_postei = assistente.sem_postei_cobrindo_o_robo(estado["data"])
    a_preparar = max(perdidos - cobertos, 0)
    agora_txt = datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")
    atrasados = sum(1 for r in robo.listar("aprovado") if r["postar_em"] and r["postar_em"] <= agora_txt)
    para_tras = (f"\n\n🗓️ Ficou para trás hoje: {a_preparar} horário(s) de rascunho e {atrasados} aprovado(s) "
                 "atrasado(s). O primeiro sai na próxima rodada, e os outros voltam espalhados no resto do dia, "
                 f"com pelo menos {robo.ESPACO_MINIMO} min entre um e outro (1 h em média). O rascunho que não "
                 "couber sem apertar fica de fora; o aprovado que não couber hoje sai amanhã cedo."
                 if a_preparar > 1 or atrasados > 1 else "")
    fechados = (f"\n\n📲 {cobertos} vídeo(s) que o assistente mandou sem o celular e você marcou com "
                f"{assistente.BOTAO_POSTEI} fecham horário(s) de rascunho de hoje (primeiro os que passaram, depois "
                "os próximos): o robô prepara só o que falta para fechar o dia." if cobertos else "")
    marcar = (f"\n\n📲 {sem_postei} vídeo(s) que o assistente mandou hoje sem o celular ainda estão sem o "
              f"{assistente.BOTAO_POSTEI}. Se você postou, toque nele na mensagem do vídeo: o robô desconta do plano "
              "de hoje." if sem_postei else "")
    # Os alertas do CELULAR DESCONECTADO param aqui, com o CELULAR DE VOLTA (P205 1).
    de_volta = f"{robo.CELULAR_DE_VOLTA}\n\n" if robo.fim_do_alerta_desconectado() else ""
    await message.answer(f"{de_volta}▶️ Robô automático <b>retomado</b> ({html_escape(resultado)} conectado). O modo "
                         f"assistente fica em espera.{motivo_da_queda}{para_tras}{fechados}{marcar}{suspensao}",
                         parse_mode="HTML")
    await mostrar_robo(message, state)


def texto_da_reposicao(novo, sem_repor):
    """O que acontece no lugar do rascunho recusado (P235 1): a hora do outro, ou por que não há outro."""
    if novo:
        return (f"\n\n🔁 No lugar dele, o robô faz outro rascunho hoje, com outro vídeo, a partir das <b>{novo}</b>. "
                f"Ele chega em {BOTAO_RASCUNHOS} como os outros.")
    if sem_repor == robo.RECUSADO_SEM_ESPACO:
        return (f"\n\n🔁 Hoje não cabe outro rascunho no lugar dele: o Horário do Robô não tem mais um espaço de "
                f"pelo menos {robo.ESPACO_MINIMO} min depois de agora e dos outros horários. Se quiser outro, toque em "
                f"{BOTAO_PREPARAR}.")
    return "\n\n🔁 Ele foi feito em outro dia: só o rascunho feito hoje ganha outro no lugar."


@router.message(ShopeeVideoFluxo.aguardando_confirmacao_recusa, F.text == "Confirmar Recusa ✅")
async def salvar_recusa(message: types.Message, state: FSMContext):
    ident = (await state.get_data()).get("rascunho_id")
    rascunho = robo.pegar(ident) if ident else None
    if rascunho and rascunho["estado"] == "rascunho":
        novo, sem_repor = robo.recusar(ident)
        logger.info("❌ Shopee Vídeo: rascunho recusado.")
        await message.answer("❌ Recusado. O robô apaga o rascunho do celular na próxima rodada."
                             + texto_da_reposicao(novo, sem_repor), parse_mode="HTML")
    await mostrar_rascunho(message, state, depois_de=ident, depois_de_resolver=True, lista=LISTA_DOS_RASCUNHOS)


@router.message(ShopeeVideoFluxo.aguardando_comentarios)
async def receber_comentarios(message: types.Message, state: FSMContext):
    if not _admin(message): return
    tipo = (await state.get_data()).get("tipo_de_comentario")
    if tipo not in interacoes.TIPOS_DE_COMENTARIO:
        await mostrar_comentarios(message, state)
        return
    faixa = interpretar_comentarios(message.text)
    if not faixa:
        exemplo_faixa, exemplo_fixo = exemplos_dos_comentarios(tipo)
        await message.answer(f"⚠️ Mande a faixa com um traço (ex.: <code>{exemplo_faixa}</code>), um número só (ex.: "
                             f"<code>{exemplo_fixo}</code>) ou <code>0</code>, até "
                             f"{interacoes.MAXIMO_DE_COMENTARIOS}.", parse_mode="HTML", reply_markup=teclado_cancelar)
        return
    await state.update_data(faixa_de_comentarios=list(faixa))
    await message.answer(f"Definir <b>{_faixa_escrita(faixa[0], faixa[1])}</b> comentário(s) por dia em "
                         f"<b>{NOMES_DOS_COMENTARIOS[tipo]}</b>?", parse_mode="HTML",
                         reply_markup=teclado_aprovar_cancelar)
    await state.set_state(ShopeeVideoFluxo.aguardando_confirmacao_comentarios)


@router.message(ShopeeVideoFluxo.aguardando_confirmacao_comentarios, F.text == "Aprovar ✅")
async def salvar_comentarios(message: types.Message, state: FSMContext):
    if not _admin(message): return
    dados = await state.get_data()
    tipo, faixa = dados.get("tipo_de_comentario"), dados.get("faixa_de_comentarios")
    if tipo not in interacoes.TIPOS_DE_COMENTARIO or not faixa:
        await mostrar_comentarios(message, state)
        return
    piso, topo = faixa
    db.atualizar_config(CHAVE_CONFIG, lambda config: config.update({interacoes.CHAVE_DOS_COMENTARIOS: {
        **(config.get(interacoes.CHAVE_DOS_COMENTARIOS) or {}), tipo: [piso, topo]}}))
    exemplos.lembrar_faixa(f"comentarios_{tipo}", piso, topo)
    registro_processos.registrar("shopee_video", PROCESSO_DOS_COMENTARIOS, "faixa mudada no painel", tipo, ok=True)
    logger.info(f"💬 [Shopee Vídeo] Comentários por dia mudados no painel ({tipo}).")
    hoje = robo.comentarios_do_dia(tipo)
    await message.answer(f"✅ {NOMES_DOS_COMENTARIOS[tipo]}: <b>{_faixa_escrita(piso, topo)}</b> por dia. "
                         f"O sorteio de hoje deu <b>{hoje}</b>, e vale a partir da próxima rodada do robô.",
                         parse_mode="HTML")
    await mostrar_comentarios(message, state)


@router.message(StateFilter(ShopeeVideoFluxo.aguardando_confirmacao_faixa,
                            ShopeeVideoFluxo.aguardando_confirmacao_janela,
                            ShopeeVideoFluxo.aguardando_confirmacao_pausa,
                            ShopeeVideoFluxo.aguardando_fonte,
                            ShopeeVideoFluxo.aguardando_confirmacao_faixa_robo,
                            ShopeeVideoFluxo.aguardando_confirmacao_janela_robo,
                            ShopeeVideoFluxo.aguardando_confirmacao_pausa_robo,
                            ShopeeVideoFluxo.aguardando_confirmacao_recusa,
                            ShopeeVideoFluxo.aguardando_confirmacao_comentarios))
async def confirmar_com_os_botoes(message: types.Message, state: FSMContext):
    await message.answer("Toque em um dos botões para confirmar ou em Cancelar ❌.")


@router.message(ShopeeVideoFluxo.aguardando_escolha_celular)
async def receber_escolha_celular(message: types.Message, state: FSMContext):
    dados = await state.get_data()
    celular = next((c for c in dados.get("celulares", []) if c["nome"] == message.text), None)
    if not celular:
        await message.answer("Toque no nome do celular guardado ou em Cancelar ❌.")
        return
    await _seguir_com_celular(message, state, celular, dados.get("acao_celular", "parear"))


@router.message(ShopeeVideoFluxo.aguardando_pareamento)
async def receber_pareamento(message: types.Message, state: FSMContext):
    lido = celular_robo.interpretar_pareamento(message.text)
    try:
        await message.delete()
    except Exception as e:
        logger.warning(f"⚠️ Celular do robô: não consegui apagar a mensagem do código ({type(e).__name__}).")
    if not lido:
        await message.answer("⚠️ Mande o código de 6 dígitos e a porta, separados por espaço "
                             "(ex.: <code>123456 37123</code>).", parse_mode="HTML", reply_markup=teclado_cancelar)
        return
    codigo, porta = lido
    dados = await state.get_data()
    await message.answer("⏳ Pareando com o celular…")
    ok, motivo = await asyncio.to_thread(celular_robo.parear, dados["celular_ip"], porta, codigo)
    if not ok:
        logger.warning(f"⚠️ Celular do robô: pareamento falhou ({motivo}).")
        await message.answer(f"⚠️ Não pareou: {motivo}. Toque em {BOTAO_PAREAR} para tentar de novo, com um "
                             "código novo.", reply_markup=teclado_celular())
        await state.set_state(ShopeeVideoFluxo.celular)
        return
    logger.info("✅ Celular do robô: pareado.")
    await message.answer(
        "✅ <b>Pareado!</b> Agora feche a janela do código. No alto da tela Depuração por Wi-Fi aparece "
        "<b>Endereço IP e porta</b>: mande aqui só a <b>porta</b>, o número depois dos dois-pontos "
        "(ex.: <code>41235</code>).", parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(ShopeeVideoFluxo.aguardando_porta)


# Depois dos botões do painel (registrados antes, eles ganham deste): o número de um filtro do 2º nível (P252 1).
@router.message(ShopeeVideoFluxo.aguardando_filtro_video_ia)
async def receber_filtro_video_ia(message: types.Message, state: FSMContext):
    if not _admin(message): return
    botao = (await state.get_data()).get("filtro_video_ia")
    if botao not in FILTROS_DO_PAINEL:
        await mostrar_video_ia(message, state)
        return
    chave, nome, padrao = FILTROS_DO_PAINEL[botao]
    valor = interpretar_filtro(chave, message.text)
    if valor is None:
        jeito = ("em reais (ex.: <code>20</code> ou <code>19,90</code>)" if chave == "video_ia_preco_minimo"
                 else f"(ex.: <code>{exemplos.exemplo(nome, padrao)}</code>)")
        await message.answer(f"⚠️ Mande só o número {jeito}.", parse_mode="HTML", reply_markup=teclado_cancelar)
        return
    alterar_config(**{chave: valor})
    exemplos.lembrar(nome, _preco_escrito(valor) if chave == "video_ia_preco_minimo" else valor)
    registro_processos.registrar("shopee_video", PROCESSO_DO_VIDEO_DE_IA, "filtro do produto mudado no painel",
                                 NOMES_DOS_FILTROS[chave], ok=True)
    logger.info(f"✨ [Shopee Vídeo] Vídeo de IA: {NOMES_DOS_FILTROS[chave]} mudado pelo painel.")
    await message.answer(f"✅ Pronto: {NOMES_DOS_FILTROS[chave]} agora é <b>{_valor_do_filtro(chave, valor)}</b>. "
                         "Vale a partir da próxima escolha do produto do vídeo de IA.", parse_mode="HTML")
    await mostrar_video_ia(message, state)


@router.message(ShopeeVideoFluxo.aguardando_porta)
async def receber_porta(message: types.Message, state: FSMContext):
    porta = celular_robo.interpretar_porta(message.text)
    if not porta:
        await message.answer("⚠️ Mande só a porta, o número depois dos dois-pontos (ex.: <code>41235</code>).",
                             parse_mode="HTML", reply_markup=teclado_cancelar)
        return
    dados = await state.get_data()
    await message.answer("⏳ Conectando ao celular…")
    inicio = celular_robo._agora()
    ok, resultado = await asyncio.to_thread(celular_robo.conectar, dados["celular_ip"], porta)
    if not ok:
        logger.warning(f"⚠️ Celular do robô: conexão falhou ({resultado}).")
        if celular_robo.pede_pareamento(resultado):
            # A porta está certa: o celular é que não reconhece mais o servidor.
            await message.answer(f"⚠️ Não conectou: {resultado}.", reply_markup=teclado_celular())
            await state.set_state(ShopeeVideoFluxo.celular)
            return
        await message.answer(f"⚠️ Não conectou: {resultado}. Confira a porta e mande de novo.",
                             reply_markup=teclado_cancelar)
        return
    logger.info("✅ Celular do robô: conectado.")
    await message.answer(f"✅ <b>Celular conectado:</b> {html_escape(resultado)}.", parse_mode="HTML")
    await preparo_no_painel(message, inicio)
    await mostrar_celular(message, state)
