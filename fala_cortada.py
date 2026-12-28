"""
A última frase da fala que já vem cortada do vídeo de origem, no meio de uma palavra: ela sai, e a fala acaba na frase de antes.

O erro veio do vídeo da piscina (Rafael, 27/12/2026: "A última palavra ficou cortada a palavra família"): quem o fez parou a gravação em
"é perfeita pra famí", e a nossa edição repetia o corte, com a palavra inteira na legenda. DECISOES.md, Shopee Vídeo.

Como é achada, sem a IA (onde_para):
- o som segue alto até o último instante. A palavra dita até o fim some aos poucos, em uns 0,1 s;
- o reconhecimento de voz ouve a última palavra até ali;
- antes dela há uma pausa que bate com o fim de uma frase (a vírgula ou o ponto que ele ouviu). É nela que a fala passa a acabar.
Sem a pausa certa, o vídeo segue como veio: cortar no lugar errado seria outro erro.

Só no vídeo em que a voz está sozinha: no que tem música de quem o fez, o pedaço mudo deixaria um buraco nela. O registro conta os dois.
O som novo entra na edição no lugar do original (assistente_shopee_video e robo_shopee_video), antes da legenda e da nossa música.
"""
import logging
import subprocess

import registro_processos
import videos

logger = logging.getLogger("fala_cortada")

LIGADO = True                           # desligado nos testes, menos nos daqui
PROCESSO = "edição do vídeo: fala cortada na origem"
SAIU, COM_MUSICA, SEM_A_PAUSA, NAO_SAIU = ("a frase pela metade saiu", "fica: há música junto", "fica: sem a pausa certa antes dela",
                                           "o som não foi refeito")
TAXA, QUADRO = 16000, 0.01              # a do som medido, e de quantos em quantos segundos
ALTO, FIM_OLHADO = 8.0, (0.10, 0.04)    # dB abaixo da fala em que o fim ainda está alto; e o pedaço dele que conta, contado do último som
SOM = 30.0                              # dB abaixo da fala: menos que isso é o rastro que a compressão deixa depois do corte
ATE_O_FIM = 0.25                        # s: a última palavra ouvida acaba no máximo isto antes do último som
VOLTA, PAUSA, CALADO = 3.5, 0.10, 12.0  # s que se volta para achar a pausa, o menor tamanho dela e quantos dB ela fica abaixo da fala
PERTO = 0.45                            # s entre a pausa e o fim de frase que o reconhecimento ouviu: o tempo dele erra um pouco
POUCAS_PALAVRAS = 4                     # que têm de sobrar: menos que isso, a fala inteira é a frase cortada
FIM_DE_FRASE = (",", ".", "!", "?", ";", ":", "…")


def _volumes(amostras):
    """O volume (dB) de cada pedaço de QUADRO s do som (numpy, de -1 a 1)."""
    import numpy as np
    tamanho = round(TAXA * QUADRO)
    pedacos = amostras[:len(amostras) // tamanho * tamanho].reshape(-1, tamanho)
    return 20 * np.log10(np.sqrt((pedacos.astype(np.float64) ** 2).mean(1)) + 1e-6)


def cortada_no_fim(amostras, palavras):
    """A fala [(início, fim, palavra)] acaba no meio de uma palavra?"""
    import numpy as np
    volumes = _volumes(amostras)
    if len(palavras) <= POUCAS_PALAVRAS or len(volumes) < 100:
        return False
    fala = np.percentile(volumes, 85)
    ultimo = int(np.flatnonzero(volumes > fala - SOM)[-1]) + 1
    longe, perto = (round(tempo / QUADRO) for tempo in FIM_OLHADO)
    return bool(volumes[ultimo - longe:ultimo - perto].min() > fala - ALTO and palavras[-1][1] >= ultimo * QUADRO - ATE_O_FIM)


def onde_para(amostras, palavras):
    """
    (o segundo em que a fala passa a acabar, quantas palavras ficam): a pausa mais longa dos últimos segundos, perto de um fim de frase;
    None quando nenhuma serve.
    """
    import numpy as np
    volumes = _volumes(amostras)
    calados = volumes < np.percentile(volumes, 85) - CALADO
    fim, pausas, inicio = len(volumes), [], None
    for n in range(max(0, fim - round(VOLTA / QUADRO)), fim + 1):
        calado = n < fim and calados[n]
        if calado and inicio is None:
            inicio = n
        elif not calado and inicio is not None:
            if n < fim and (n - inicio) * QUADRO >= PAUSA:
                pausas.append((n - inicio, inicio * QUADRO, n * QUADRO))
            inicio = None
    frases = [(n + 1, (palavra[1] + seguinte[0]) / 2) for n, (palavra, seguinte) in enumerate(zip(palavras, palavras[1:]))
              if palavra[2].rstrip('"”').endswith(FIM_DE_FRASE)]
    for _tamanho, comeca, acaba in sorted(pausas, reverse=True):
        perto = [(abs(quando - (comeca + acaba) / 2), ficam) for ficam, quando in frases]
        if perto and min(perto)[0] <= PERTO and min(perto)[1] >= POUCAS_PALAVRAS:
            return round(comeca + 0.01, 3), min(perto)[1]
    return None


def _som(video):
    import numpy as np
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", str(TAXA), "-f", "s16le", "-"],
                               capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return np.frombuffer(feito.stdout[:len(feito.stdout) // 2 * 2], np.int16) / 32768.0 if feito.stdout else None


def _a_cortada(video):
    """(o som, as palavras ouvidas) do vídeo em que a fala acaba no meio de uma palavra; None nos outros."""
    palavras = videos.palavras_faladas(video)
    if not palavras or len(palavras) <= POUCAS_PALAVRAS:
        return None
    amostras = _som(video)
    return (amostras, palavras) if amostras is not None and cortada_no_fim(amostras, palavras) else None


def vem_cortada(video):
    """A origem cortou a fala no meio da última palavra? Só com a voz sozinha: a música que segue até o fim engana a medida."""
    import separacao_shopee_video as separacao
    return bool(_a_cortada(video)) and separacao.sem_musica(video)


def para_postar(video, destino):
    """O vídeo em destino sem a última frase da fala, quando a origem a cortou no meio; devolve o caminho, ou "": segue como veio."""
    import separacao_shopee_video as separacao
    cortada = _a_cortada(video) if LIGADO else None
    if not cortada:
        return ""
    amostras, palavras = cortada
    if not separacao.sem_musica(video):
        return _anotar(COM_MUSICA)
    onde = onde_para(amostras, palavras)
    if onde is None:
        return _anotar(SEM_A_PAUSA)
    motivo = videos.sem_som_nos_trechos(video, [(onde[0], len(amostras) / TAXA + 1)], destino)
    if motivo:
        return _anotar(NAO_SAIU, motivo, ok=False)
    videos.mesmo_som(video, destino)
    videos.lembrar_a_fala(destino, palavras[:onde[1]])
    _anotar(SAIU, f"{len(palavras) - onde[1]} palavra(s), os últimos {len(amostras) / TAXA - onde[0]:.1f} s", ok=True)
    return destino


def _anotar(resultado, detalhe="", ok=None):
    registro_processos.registrar("shopee_video", PROCESSO, resultado, detalhe, ok=ok)
    return ""
