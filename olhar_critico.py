"""
A conferência do vídeo pronto (pedido do Rafael, 23/12/2026, 22h11: "qro q vc valide as coisas q vc faz. Ou seja vc vai
abrir o vídeo e assistir o vídeo seu com olhar crítico"; DECISOES.md, Trabalho com o Claude).

O vídeo que o robô edita sozinho vai a quem pediu sem passar pelos olhos do Claude. Aqui ele é aberto e medido do
começo ao fim antes de ir, já com a capa, a miniatura, a seta e a chamada (defeitos): quadro preto no meio, imagem
parada que no original se mexe, vídeo sem som ou que começa em silêncio, som estourado, tamanho e duração errados. O
que já vem no vídeo de origem (uma passagem em preto, um trecho parado) não conta. O texto por cima de texto é conta
exata, feita no plano, antes do desenho (estilos_da_edicao.defeitos_do_plano).

A IA ficou de fora: na prova de 23/12/2026, com dez vídeos, ela não viu a legenda por cima da outra no vídeo que o Rafael
apontou, acusou uma frase que só estava entrando e levou até 2 minutos num deles.

Quem usa: assistente_shopee_video (o vídeo com defeito num estilo é refeito na edição Normal), robo_shopee_video e
espera_do_claude (anotam). O registro diz só os rótulos: o que sair com defeito vira ponto no checkup, para o Claude ver.
"""
import logging
import re
import subprocess

import registro_processos
import videos

logger = logging.getLogger("Olhar")

PROCESSO = "edição do vídeo: conferência do pronto"
SEM_DEFEITO, REFEITO, COM_DEFEITO = "sem defeito", "refeito na edição normal", "com defeito"
PRETO, PARADO, MUDO = "quadro preto no meio", "imagem parada", "sem som"
ESTOURADO, TAMANHO, DURACAO = "som estourado", "tamanho errado", "duração errada"
# O vídeo tem som e começa sem ele: quem rola a tela decide ali se fica (até 24/12/2026, a foto do começo ia sempre muda).
COMECO_MUDO, COMECO, SILENCIO = "começo sem som", 1.0, -60.0        # s do começo e o pico dele, em dBFS

TELA = videos.TELA_DO_ARQUIVO
# O que conta: um preto de 0,1 s; 1,5 s a mais de imagem parada que no original; um pico acima do que o AAC passa sozinho.
PRETO_DE, PARADO_A_MAIS, PICO_MAXIMO = 0.1, 1.5, 1.0
FIM_ESCURO = 0.4                    # s do fim: a edição escurece ali
# A faixa do pé do quadro, sem nenhuma peça nossa (a seta e a legenda acabam antes): ali, a imagem parada é parada mesmo.
FAIXA_SEM_NADA = "crop=iw:ih*0.13:0:ih*0.85"
FOLGA_DA_DURACAO = 1.0
PROPORCAO, FOLGA_DA_PROPORCAO = 9 / 16, 0.03


def _segundos(dito, comeco, fim, ate):
    """[(de, até)] dos trechos que o ffmpeg disse; o que não fechou vai até o fim do vídeo."""
    inicios = [float(valor) for valor in re.findall(rf"{comeco}:?\s*([\d.]+)", dito)]
    fins = [float(valor) for valor in re.findall(rf"{fim}:?\s*([\d.]+)", dito)]
    return [(de, fins[i] if i < len(fins) else ate) for i, de in enumerate(inicios)]


def medir(video, espera=180):
    """
    O que se mede do vídeo: {"preto": [(de, até)], "parado": segundos somados na faixa do pé, "pico": dBFS ou None,
    "duracao", "tamanho"}; None quando o ffmpeg não abre o vídeo.
    """
    duracao = videos.duracao(video)
    if duracao <= 0:
        return None
    grafo = (f"[0:v]split=2[a][b];[a]blackdetect=d={PRETO_DE}:pix_th=0.06[x];"
             f"[b]{FAIXA_SEM_NADA},freezedetect=n=-55dB:d=1[y]")
    try:
        feito = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-filter_complex", grafo, "-map", "[x]",
                                "-map", "[y]", "-map", "0:a?", "-af", "ebur128=peak=true", "-f", "null", "-"],
                               capture_output=True, text=True, timeout=espera)
    except (OSError, subprocess.SubprocessError):
        return None
    dito = feito.stderr or ""
    if feito.returncode:
        return None
    picos = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", dito)
    return {"preto": _segundos(dito, "black_start", "black_end", duracao),
            "parado": sum(ate - de for de, ate in _segundos(dito, "freeze_start", "freeze_end", duracao)),
            "pico": float(picos[-1]) if picos else None, "duracao": duracao, "tamanho": videos.tamanho_do_quadro(video)}


def comeco_mudo(video, espera=60):
    """O vídeo, que tem som, começa em silêncio? False também quando não deu para medir."""
    try:
        dito = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-t", str(COMECO), "-i", video, "-vn", "-af", "volumedetect",
                               "-f", "null", "-"], capture_output=True, text=True, timeout=espera).stderr or ""
    except (OSError, subprocess.SubprocessError):
        return False
    pico = re.search(r"max_volume:\s*(-?[\d.]+) dB", dito)
    return bool(pico) and float(pico.group(1)) < SILENCIO


def pedem_outra_edicao(achados):
    """Algum destes defeitos sai refazendo o vídeo na edição Normal? O começo sem som sairia igual nela."""
    return any(achado != COMECO_MUDO for achado in achados)


def _em_pe(tamanho):
    largura, altura = tamanho
    return bool(largura and altura) and abs(largura / altura - PROPORCAO) <= FOLGA_DA_PROPORCAO


def defeitos(video, original="", abertura=0.0, fecho=0.0):
    """
    Os rótulos dos defeitos do vídeo pronto (video); [] sem nenhum. original: o vídeo como veio, para o que já é dele não
    contar; abertura: os segundos da capa e da cena da frase (cena_da_frase), que o pronto tem a mais e em que o escuro é
    de propósito; fecho: os do fecho dela, no fim, do mesmo jeito. Sem conseguir medir, [] (o vídeo segue como antes).
    """
    pronto = medir(video)
    if not pronto:
        return []
    antes = medir(original) if original else None
    achados = []
    if tuple(pronto["tamanho"]) != TELA:
        achados.append(TAMANHO)
    no_meio = [trecho for trecho in pronto["preto"] if trecho[0] < pronto["duracao"] - FIM_ESCURO - fecho and trecho[1] > abertura + 0.1]
    if len(no_meio) > len((antes or {}).get("preto") or ()):
        achados.append(PRETO)
    # Fora do quadro em pé, a faixa do pé é a barra da edição, parada sempre.
    if antes and _em_pe(antes["tamanho"]) and pronto["parado"] - abertura - fecho > antes["parado"] + PARADO_A_MAIS:
        achados.append(PARADO)
    if videos.mudo(video):
        achados.append(MUDO)
    elif comeco_mudo(video):
        achados.append(COMECO_MUDO)
    if pronto["pico"] is not None and pronto["pico"] > PICO_MAXIMO:
        achados.append(ESTOURADO)
    if antes and abs(pronto["duracao"] - abertura - fecho - antes["duracao"]) > FOLGA_DA_DURACAO:
        achados.append(DURACAO)
    return achados


def anotar(achados, refeito=False):
    """O registro da conferência: o vídeo que saiu com defeito é falha, e o checkup o mostra."""
    registro_processos.registrar("shopee_video", PROCESSO, REFEITO if refeito else COM_DEFEITO if achados else SEM_DEFEITO,
                                 ", ".join(achados), ok=None if refeito else not achados)
