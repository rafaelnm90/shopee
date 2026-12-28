"""
O vídeo da fonte que já vem cheio de defeitos fica de lado, e vai o próximo.

O pedido veio do vídeo da piscina (Rafael, 27/12/2026, 22h36): ele trazia a imagem fraca, a foto do criador colada no alto e a última
palavra da fala cortada, e cada conserto mostrava o defeito seguinte. "Esse vídeo como está cheios de problemas eu pularia e não usaria
esse vídeo." Um defeito só, a edição conserta (nitidez_do_video, tira_do_alto e fala_cortada); com dois ou mais, o vídeo é pulado. O de
imagem muito fraca também é, sozinho, quando não há os minutos que a nitidez pede: o pedido na hora e o rascunho do robô sem o vídeo
separado antes do horário.

Tudo é medido no arquivo, sem a IA, antes de ela e a edição serem gastas (porque_pular). Quem usa: o modo assistente e o grupo dos amigos
(assistente_shopee_video), os rascunhos do robô (robo_shopee_video) e a busca da madrugada (videos_dos_campeoes). O vídeo que o Rafael
escolhe (o de um produto que ele pediu e o que volta de outro dia) não passa por aqui. DECISOES.md, Shopee Vídeo.

    python3 defeitos_da_origem.py [QUANTOS]     quantos dos próximos vídeos da fonte seriam pulados, só os números
"""
import logging
import os
import sys
from collections import Counter

import fala_cortada
import nitidez_do_video
import registro_processos
import tira_do_alto
import videos

logger = logging.getLogger("defeitos_da_origem")

LIGADO = True                           # desligado nos testes, menos nos daqui
PROCESSO = "edição do vídeo: defeitos da origem"
IMAGEM, FOTO, FALA = "imagem muito fraca", "foto do criador colada no alto", "fala cortada no meio da última palavra"
# px da beirada na tela (nitidez_do_video.beirada_na_tela): 5 dos 40 vídeos medidos na fonte em 27/12/2026.
MUITO_FRACA = 4.5
MUITOS = 2                              # com tantos defeitos, o vídeo é pulado
PULADO, SEGUE, NENHUM = "pulado", "segue, para a edição consertar", "sem defeito"


def _medir(video):
    achados = []
    if nitidez_do_video.beirada_na_tela(video) >= MUITO_FRACA:
        achados.append(IMAGEM)
    if tira_do_alto.o_que_ha(video)[1] == tira_do_alto.FOTO_COLADA:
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


def _pula(achados, ha_tempo):
    return len(achados) >= MUITOS or (IMAGEM in achados and not ha_tempo)


def porque_pular(video, ha_tempo=True):
    """
    Os defeitos do vídeo que tem de ser pulado, numa frase; "" no que segue. ha_tempo: quem pergunta tem os minutos que a nitidez refeita
    pede; sem eles, a imagem muito fraca já basta. O registro conta os três casos, só com os textos fixos.
    """
    if not LIGADO:
        return ""
    achados = defeitos(video)
    pula = _pula(achados, ha_tempo)
    registro_processos.registrar("shopee_video", PROCESSO, PULADO if pula else SEGUE if achados else NENHUM, ", ".join(achados), ok=None)
    return ", ".join(achados) if pula else ""


def contar(quantos=40):
    """No servidor, para o Claude: dos próximos vídeos da fonte, quantos têm cada defeito e quantos seriam pulados. No log, só números."""
    import encurta_video
    arquivos = [arquivo for arquivo, _link in encurta_video._candidatos()
                if arquivo and arquivo.lower().endswith(".mp4") and os.path.exists(arquivo)][:quantos]
    medidos, atrasos = [defeitos(arquivo) for arquivo in arquivos], [videos.atraso_da_imagem(arquivo) for arquivo in arquivos]
    cada_um = Counter(defeito for achados in medidos for defeito in achados)
    print(f"Vídeos medidos: {len(medidos)}; sem defeito: {sum(not achados for achados in medidos)}; "
          + "".join(f"{defeito}: {cada_um[defeito]}; " for defeito in (IMAGEM, FOTO, FALA))
          + f"pulados: {sum(_pula(achados, True) for achados in medidos)}, e no pedido na hora: "
          f"{sum(_pula(achados, False) for achados in medidos)}; a imagem começa mais de 0,05 s depois do som em "
          f"{sum(atraso > 0.05 for atraso in atrasos)}, o maior com {max(atrasos, default=0.0):.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(contar(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 40))
