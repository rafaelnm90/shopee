"""
O olhar crítico do vídeo pronto (pedido do Rafael, 23/12/2026, 22h11: "qro q vc valide as coisas q vc faz. Ou seja vc vai
abrir o vídeo e assistir o vídeo seu com olhar crítico"; DECISOES.md, Trabalho com o Claude).

O vídeo que o robô edita sozinho vai a quem pediu sem passar pelos olhos do Claude. Aqui ele é aberto e olhado inteiro
antes de ir, como quem recebe o vê, já com a capa, a miniatura, a seta e a chamada:

1. O que dá para medir, com o ffmpeg (medidas): quadro preto no meio, vídeo mudo, som estourado e o tamanho errado.
2. O que só se vê (pela_ia): a IA recebe o vídeo todo em folhas de quadros (folhas), com o segundo de cada um, e diz os
   defeitos da lista (TIPOS): um texto por cima do outro, texto cortado, texto em cima do rosto e quadro quebrado. Cada
   um que ela aponta é olhado de novo, de perto, nos quadros daquele segundo (confirmar): só o confirmado conta.

Quem usa: assistente_shopee_video (o vídeo com o defeito confirmado é refeito na edição Normal antes de ir) e o
video_ia.yml (olhar-amostras, para o Claude medir quanto ele acerta).

    python3 olhar_critico.py amostras     no servidor: os mudanca_olhar_*.mp4 da pasta das mudanças
"""
import glob
import io
import logging
import os
import re
import subprocess
import sys
import tempfile
import time

import videos

logger = logging.getLogger("Olhar")

# As folhas para a IA: até QUADROS quadros do vídeo todo, POR_SEGUNDO por segundo nos vídeos curtos, POR_FOLHA em cada
# uma, com o segundo escrito no canto. O texto que fica 0,25 s na tela aparece em pelo menos um quadro.
POR_SEGUNDO, QUADROS, LARGURA, COLUNAS, LINHAS = 4, 120, 300, 6, 2
POR_FOLHA = COLUNAS * LINHAS
# Os quadros de perto do segundo apontado, para confirmar.
DE_PERTO, LARGURA_DE_PERTO = (-0.2, 0.0, 0.2), 540

SOBRE_TEXTO, CORTADO, NO_ROSTO, QUEBRADO = "texto_sobre_texto", "texto_cortado", "texto_no_rosto", "quadro_quebrado"
TIPOS = {
    SOBRE_TEXTO: "dois textos diferentes ocupando o mesmo lugar ou encostados um no outro, um atrapalhando a leitura do outro",
    CORTADO: "uma palavra de um texto da edição cortada pela borda da tela ou escondida atrás da miniatura",
    NO_ROSTO: "um texto da edição em cima dos olhos ou da boca de uma pessoa",
    QUEBRADO: "um quadro preto, corrompido, com pedaço faltando ou com duas cenas misturadas por mais de um instante",
}
PRETO, MUDO, ESTOURADO, TAMANHO = "quadro preto", "sem som", "som estourado", "tamanho errado"

PROMPT = """Você confere vídeos curtos de produto antes de irem ao ar. Procure o defeito, e não a confirmação de que está bom.

As imagens são as folhas de um vídeo só, na ordem: {quadros} quadros, {por_segundo} por segundo, da esquerda para a direita e de cima para baixo. O número amarelo no canto de cima de cada quadro é o segundo do vídeo, escrito por nós só para você: ele não faz parte do vídeo.

O que é certo neste vídeo, e não é defeito:
- no começo, a capa: a foto do anúncio com o nome do produto em cima, que se desfaz na cena seguinte;
- a miniatura da foto do produto num canto de cima;
- a plaquinha vermelha "TOQUE NO PRODUTO", com a seta, embaixo, à esquerda;
- uma caixa de texto no alto, ao lado da miniatura, e a legenda da fala mais embaixo, ao mesmo tempo, separadas;
- a legenda que aparece palavra por palavra, e o texto que entra ou sai sumindo aos poucos;
- o que está escrito no próprio produto ou que já veio na cena filmada.

Os defeitos que contam:
{tipos}

Diga só o que você vê com clareza em pelo menos um quadro. Responda só com o JSON:
{{"defeitos": [{{"tipo": "texto_sobre_texto", "segundo": 3.25, "o_que": "até 12 palavras"}}]}}
Sem nenhum defeito, {{"defeitos": []}}."""

PROMPT_DE_PERTO = """São {quantos} quadros seguidos de um vídeo curto de produto, perto do segundo {segundo:.2f}, com a edição por cima (textos, a miniatura da foto do produto e a plaquinha vermelha "TOQUE NO PRODUTO").

Alguém apontou este defeito: {tipo}.

Olhe com atenção cada quadro. A caixa de texto no alto e a legenda mais embaixo, separadas, não são defeito; o texto que entra ou sai sumindo aos poucos, também não. O defeito aparece mesmo em algum destes quadros, a ponto de atrapalhar quem assiste?
Responda só com o JSON: {{"confirma": true}} ou {{"confirma": false}}."""


def folhas(video):
    """[JPEG em bytes] das folhas do vídeo inteiro e quantos quadros por segundo elas têm; ([], 0) quando ele não abre."""
    segundos = videos.duracao(video)
    if segundos <= 0:
        return [], 0
    ritmo = min(POR_SEGUNDO, QUADROS / segundos)
    with tempfile.TemporaryDirectory() as pasta:
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf",
                            f"fps={ritmo:.4f},scale={LARGURA}:-2,drawtext=text='%{{pts\\:flt}}':x=4:y=4:fontsize=20:"
                            f"fontcolor=yellow:box=1:boxcolor=black,tile={COLUNAS}x{LINHAS}:padding=6", "-q:v", "3",
                            os.path.join(pasta, "f_%02d.jpg")], capture_output=True, timeout=180, check=True)
        except (OSError, subprocess.SubprocessError):
            return [], 0
        prontas = []
        for nome in sorted(glob.glob(os.path.join(pasta, "f_*.jpg"))):
            with open(nome, "rb") as arquivo:
                prontas.append(arquivo.read())
    return prontas, ritmo


def _de_perto(video, segundo):
    """[JPEG em bytes]: os quadros de DE_PERTO em volta do segundo, grandes."""
    from PIL import Image
    prontos, fim = [], videos.duracao(video)
    for passo in DE_PERTO:
        png = videos.quadro_na_tela(video, min(max(0.0, segundo + passo), max(0.0, fim - 0.05)))
        try:
            quadro = Image.open(io.BytesIO(png or b"")).convert("RGB")
        except Exception:
            continue
        quadro = quadro.resize((LARGURA_DE_PERTO, round(quadro.height * LARGURA_DE_PERTO / quadro.width)))
        saida = io.BytesIO()
        quadro.save(saida, "JPEG", quality=88)
        prontos.append(saida.getvalue())
    return prontos


def confirmar(video, tipo, segundo):
    """O defeito aparece mesmo, de perto? True ou False; None sem os quadros ou sem a resposta da IA."""
    import edicao_video
    quadros = _de_perto(video, segundo)
    if not quadros:
        return None
    dados = edicao_video._json_das_fotos(PROMPT_DE_PERTO.format(quantos=len(quadros), segundo=segundo, tipo=TIPOS[tipo]),
                                         [(quadro, "image/jpeg") for quadro in quadros])
    resposta = (dados or {}).get("confirma")
    return resposta if isinstance(resposta, bool) else None


def pela_ia(video):
    """
    [(tipo, segundo, confirmado)] dos defeitos que a IA viu nas folhas, cada um olhado de perto uma vez; None sem a
    resposta dela.
    """
    import edicao_video
    imagens, ritmo = folhas(video)
    if not imagens:
        return None
    duracao = videos.duracao(video)
    pedido = PROMPT.format(quadros=round(duracao * ritmo), por_segundo=f"{ritmo:.1f}".rstrip("0").rstrip("."),
                           tipos="\n".join(f'- "{tipo}": {texto};' for tipo, texto in TIPOS.items()))
    dados = edicao_video._json_das_fotos(pedido, [(imagem, "image/jpeg") for imagem in imagens])
    if dados is None or not isinstance(dados.get("defeitos"), list):
        return None
    achados, vistos = [], set()
    for item in dados["defeitos"]:
        try:
            tipo, segundo = str(item["tipo"]), float(item["segundo"])
        except (KeyError, TypeError, ValueError):
            continue
        # O mesmo defeito em segundos vizinhos é um só.
        if tipo not in TIPOS or not 0 <= segundo <= duracao or (tipo, round(segundo)) in vistos:
            continue
        vistos.add((tipo, round(segundo)))
        achados.append((tipo, round(segundo, 2), confirmar(video, tipo, segundo)))
        if len(achados) >= 4:
            break
    return achados


def medidas(video):
    """[(defeito, detalhe em número)] do que se mede sem a IA."""
    achados = []
    largura, altura = videos.tamanho_do_quadro(video)
    if (largura, altura) != (720, 1280):
        achados.append((TAMANHO, f"{largura}x{altura}"))
    try:
        dito = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-vf", "blackdetect=d=0.1:pix_th=0.06",
                               "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True,
                              timeout=180).stderr
    except (OSError, subprocess.SubprocessError):
        return achados
    fim = videos.duracao(video)
    for comeco, ate in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", dito):
        # O escurecer do fim do vídeo é da edição.
        if float(ate) < fim - 0.3:
            achados.append((PRETO, f"{float(comeco):.1f} a {float(ate):.1f} s"))
    if videos.mudo(video):
        achados.append((MUDO, ""))
    picos = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", dito)
    if picos and float(picos[-1]) > 0.5:
        achados.append((ESTOURADO, f"{picos[-1]} dBFS"))
    return achados


def olhar(video):
    """
    (defeitos, sem_resposta): os defeitos confirmados do vídeo pronto, [(rótulo, segundo ou número)], e se a IA ficou sem
    responder (aí só valem as medidas).
    """
    defeitos = list(medidas(video))
    vistos = pela_ia(video)
    defeitos += [(tipo, f"{segundo:.1f} s") for tipo, segundo, confirmado in vistos or () if confirmado]
    return defeitos, vistos is None


def amostras():
    """O olhar nos mudanca_olhar_*.mp4 que o Claude mandou: o que mediu, o que a IA apontou e o que confirmou."""
    import mudancas_rafael
    for caminho in sorted(glob.glob(os.path.join(mudancas_rafael.PASTA_DOS_VIDEOS, "mudanca_olhar_*.mp4"))):
        comeco = time.monotonic()
        medido, visto = medidas(caminho), pela_ia(caminho)
        nome = os.path.basename(caminho)[len("mudanca_olhar_"):-4]
        print(f"Amostra {nome}: medidas {medido or 'nada'}; IA "
              + ("sem resposta" if visto is None else "nada" if not visto else
                 ", ".join(f"{tipo} aos {segundo:.1f} s ({'confirmado' if ok else 'não confirmado' if ok is False else '?'})"
                           for tipo, segundo, ok in visto))
              + f"; {time.monotonic() - comeco:.0f} s")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    if sys.argv[1:] == ["amostras"]:
        sys.exit(amostras())
    print(__doc__)
    sys.exit(1)
