"""
O vídeo da fonte que já vem cheio de defeitos fica de lado, e vai o próximo.

O pedido veio do vídeo da piscina (Rafael, 27/12/2026, 22h36): ele trazia a imagem fraca, a foto do criador colada no alto e a última
palavra da fala cortada, e cada conserto mostrava o defeito seguinte. "Esse vídeo como está cheios de problemas eu pularia e não usaria
esse vídeo." Um defeito só, a edição conserta (nitidez_do_video, tira_do_alto e fala_cortada); com dois ou mais, o vídeo é pulado. O de
imagem muito fraca também é, sozinho, quando não há os minutos que a nitidez pede: o pedido na hora e o rascunho do robô.

Tudo é medido no arquivo, sem a IA, antes de ela e a edição serem gastas (porque_pular). Quem usa: o modo assistente e o grupo dos amigos
(assistente_shopee_video), os rascunhos do robô (robo_shopee_video) e a busca da madrugada (videos_dos_campeoes). O vídeo que o Rafael
escolhe (o de um produto que ele pediu e o que volta de outro dia) não passa por aqui. DECISOES.md, Shopee Vídeo.
"""
import logging

import fala_cortada
import nitidez_do_video
import registro_processos
import tira_do_alto
import videos

logger = logging.getLogger("defeitos_da_origem")

LIGADO = True                           # desligado nos testes, menos nos daqui
PROCESSO = "edição do vídeo: defeitos da origem"
IMAGEM, FOTO, FALA = "imagem muito fraca", "foto do criador colada no alto", "fala cortada no meio da última palavra"
MUITO_FRACA = 4.5                       # px da beirada (nitidez_do_video.medir): 5 dos 40 vídeos medidos na fonte em 27/12/2026
MUITOS = 2                              # com tantos defeitos, o vídeo é pulado
PULADO, SEGUE, NENHUM = "pulado", "segue, para a edição consertar", "sem defeito"


def _medir(video):
    achados = []
    if nitidez_do_video.beirada_do(video) >= MUITO_FRACA:
        achados.append(IMAGEM)
    if tira_do_alto.parada_no_alto(video):
        achados.append(FOTO)
    # A fala demora mais para ser ouvida e, sozinha, não tira o vídeo: só conta com outro defeito já achado.
    if len(achados) == MUITOS - 1 and fala_cortada.vem_cortada(video):
        achados.append(FALA)
    return tuple(achados)


def defeitos(video):
    """Os defeitos que já vêm no vídeo (textos fixos), medidos uma vez por arquivo; [] sem eles ou quando não deu para medir."""
    try:
        return list(videos.medida_uma_vez(videos.DEFEITOS_DA_ORIGEM, video, lambda: _medir(video)))
    except Exception as e:
        logger.warning(f"⚠️ [Origem] Os defeitos do vídeo não foram medidos: {type(e).__name__}")
        return []


def porque_pular(video, ha_tempo=True):
    """
    Os defeitos do vídeo que tem de ser pulado, numa frase; "" no que segue. ha_tempo: quem pergunta tem os minutos que a nitidez refeita
    pede; sem eles, a imagem muito fraca já basta. O registro conta os três casos, só com os textos fixos.
    """
    if not LIGADO:
        return ""
    achados = defeitos(video)
    pula = len(achados) >= MUITOS or (IMAGEM in achados and not ha_tempo)
    registro_processos.registrar("shopee_video", PROCESSO, PULADO if pula else SEGUE if achados else NENHUM, ", ".join(achados), ok=None)
    return ", ".join(achados) if pula else ""
