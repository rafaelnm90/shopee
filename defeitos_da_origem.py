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

    python3 defeitos_da_origem.py [QUANTOS]             quantos dos próximos vídeos da fonte seriam pulados, só os números
    python3 defeitos_da_origem.py "ritmo [QUANTOS]"     quantos nasceram a 24 quadros por segundo, como os feitos por IA, com uma folha
                                                        de cada um num caso, para o Claude ver
"""
import logging
import os
import subprocess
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
    if tira_do_alto.corte_do_alto(video):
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


def ver_o_ritmo(quantos=40):
    """
    No servidor, para o Claude: dos próximos vídeos da fonte, do pack e da busca dos campeões, quais nasceram a 24 quadros por segundo
    (videos.nasceu_a_24), cada um com uma folha de quadros num caso (casos_robo), para ele olhar se são mesmo feitos por IA, e uma cópia
    leve dos que nasceram, com a ficha do arquivo (ffprobe). No log, só números.
    """
    import casos_robo
    import encurta_video
    import pack_de_videos
    import videos_dos_campeoes

    def da_pasta(pasta):
        nomes = [os.path.join(pasta, nome) for nome in os.listdir(pasta)] if os.path.isdir(pasta) else []
        return sorted(nomes, key=os.path.getmtime, reverse=True)
    destino = casos_robo.guardar(None, "ritmo", "amostra", "os vídeos que nasceram a 24 quadros por segundo, para o Claude ver")
    if not destino:
        print("O caso não abriu")
        return 1
    contas = []
    for nome, arquivos in (("fonte", [arquivo for arquivo, _link in encurta_video._candidatos()]),
                           ("pack", da_pasta(pack_de_videos.PASTA)), ("campeoes", da_pasta(videos_dos_campeoes.PASTA))):
        vistos = [arquivo for arquivo in arquivos if arquivo and arquivo.lower().endswith(".mp4") and os.path.exists(arquivo)][:quantos]
        a_24 = 0
        for numero, arquivo in enumerate(vistos, 1):
            nasceu = videos.nasceu_a_24(arquivo)
            a_24 += nasceu
            dele = os.path.join(destino, f"{nome}_{numero:02d}_{'24' if nasceu else '30'}")
            videos.folha_de_quadros(arquivo, f"{dele}.jpg", quantos=5, largura=180)
            if nasceu:
                videos.copia_leve(arquivo, f"{dele}.mp4", largura=270)
                ficha = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", arquivo],
                                       capture_output=True, text=True, timeout=60).stdout
                with open(f"{dele}.json", "w", encoding="utf-8") as saida:
                    saida.write(ficha)
        contas.append(f"{nome}: {a_24} de {len(vistos)}")
    print(f"Nasceram a 24 quadros por segundo: {'; '.join(contas)}")
    return 0


if __name__ == "__main__":
    pedido = "".join(sys.argv[1:2]).split()
    numeros = [int(parte) for parte in pedido if parte.isdigit()][:1]
    sys.exit((ver_o_ritmo if "ritmo" in pedido else contar)(*numeros))
