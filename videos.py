"""
Arquivo de vídeo tratado do mesmo jeito em todos os robôs: medir a resolução
(ffprobe), subir para 720p o vídeo pequeno antes de postar e a assinatura SHA-256 que
reconhece o mesmo vídeo. Usado pelo Espião e pelo Espelhador (motor_userbot), pelos
Autorais (espelhador_videos_autorais, pelo repetidos_publico) e pelo Baixador
(downloader_bot, só a medição). Os quadros espalhados do vídeo (quadros) vão nos casos
das falhas do robô da Shopee Vídeo (casos_robo). A foto do produto no começo, com a
miniatura e a seta por cima (com_foto_e_miniatura), é a edição dos vídeos do Rafael
(edicao_video), que sai em 1080x1920 (px); o vídeo remontado sem as partes paradas, com trechos acelerados ou em
câmera lenta e textos por cima (movimento, com_cortes_e_ritmo), é o Editor 2 dela; o volume
do som (volume_do_som) leva o som de cada vídeo ao das músicas de fundo. O vídeo
sem som nenhum (mudo) ganha uma música da Shopee na hora de postar (assistente_shopee_video).
As partes de um vídeo, uma depois da outra (juntar), são o vídeo de IA de 16 s
(flow_shopee_video, P246 1). A assinatura da imagem (assinatura_do_video, mesmo_video) reconhece o
mesmo vídeo também noutro arquivo, recomprimido ou baixado de novo: o robô e o modo assistente da
Shopee Vídeo nunca usam o mesmo vídeo duas vezes (P307). O que o Telegram precisa saber do vídeo grande
para o mostrar com a capa, do tamanho certo e com a duração (para_o_telegram, para_o_telethon).

Um lugar só para que um ajuste no tratamento valha para todos os canais
(DECISOES.md, Código e manutenção).
"""
import asyncio
import hashlib
import contextlib
import json
import logging
import math
import os
import re
import subprocess
import tempfile
import threading
import time
from collections import OrderedDict

logger = logging.getLogger("Videos")

# Vídeo com o lado menor abaixo disto é re-renderizado em 720x1280, com bordas pretas
# no que sobrar, para não sair borrado no Telegram.
LADO_MINIMO = 720
FILTRO_720P = "scale=720:1280:force_original_aspect_ratio=decrease,pad=720:1280:(ow-iw)/2:(oh-ih)/2:color=black"
# A imagem quase do formato da tela enche a tela toda, sem borda, perdendo um fio de um lado (os estilos do servidor).
ENCHE_A_TELA_720P = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280"
# A edição sai em 1080x1920 (escolha do Rafael, 24/12/2026, P464 3: DECISOES.md, Shopee Vídeo). Os lugares, os tamanhos e o
# que a IA responde seguem pensados na tela de 720x1280, a dos rascunhos guardados também, e cada medida vira px do arquivo
# só na hora de desenhar (px).
ESCALA = 1.5
TELA_DO_ARQUIVO = (1080, 1920)
FILTRO_DA_EDICAO = ("scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos,"
                    "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black")
ENCHE_A_TELA_DA_EDICAO = "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920"


def px(medida):
    """A medida pensada em 720x1280 em px do arquivo da edição."""
    return math.floor(medida * ESCALA + 0.5)


# A compressão do vídeo pronto (o CRF do x264: quanto menor, mais fiel). A Shopee comprime o vídeo de novo, e o que chega já
# comprimido demais perde o contorno do produto (pedido do Rafael, 27/12, 21h15: DECISOES.md, Shopee Vídeo). O arquivo
# maior segue cabendo no que o bot manda (taxa_que_cabe).
QUALIDADE_DO_PRONTO = 19


async def dimensoes(caminho, timeout=None):
    """
    (largura, altura) do vídeo pelo ffprobe, ou (None, None) se não der para ler.
    Com timeout (segundos), encerra o ffprobe que passar disso e devolve (None, None).
    """
    try:
        processo = await asyncio.create_subprocess_exec(
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", caminho,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
    except OSError:
        return None, None
    try:
        saida, _ = await asyncio.wait_for(processo.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        processo.kill()
        return None, None
    if processo.returncode != 0:
        return None, None
    try:
        largura, altura = saida.decode().strip().splitlines()[0].split("x")[:2]
        return int(largura), int(altura)
    except (ValueError, IndexError):
        return None, None


def medidas_na_tela(caminho, timeout=30):
    """(largura, altura) do vídeo como ele aparece, com o giro que o celular anota nele; (0, 0) sem dar para ler."""
    try:
        saida = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                "stream=width,height:stream_side_data=rotation", "-of", "json", caminho],
                               capture_output=True, text=True, timeout=timeout).stdout
        trilha = json.loads(saida)["streams"][0]
        largura, altura = int(trilha["width"]), int(trilha["height"])
        giros = [int(lado.get("rotation") or 0) for lado in trilha.get("side_data_list") or []]
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.SubprocessError):
        return 0, 0
    return (altura, largura) if any(giro % 180 for giro in giros) else (largura, altura)


def etiqueta_do_video(caminho, timeout=30):
    """
    A etiqueta das cores do vídeo (a faixa e a tabela), em opções do ffmpeg, para o arquivo feito dele sair com a mesma: sem ela, a
    cor que se lê muda. [] no que vem sem etiqueta e sem dar para ler.
    """
    try:
        trilha = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                            "stream=color_range,color_space,color_transfer,color_primaries", "-of", "json", caminho],
                                           capture_output=True, text=True, timeout=timeout).stdout)["streams"][0]
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
        return []
    opcoes = {"color_range": "-color_range", "color_space": "-colorspace", "color_transfer": "-color_trc",
              "color_primaries": "-color_primaries"}
    return [parte for nome, opcao in opcoes.items() if trilha.get(nome) not in (None, "unknown", "reserved")
            for parte in (opcao, trilha[nome])]


def imagem_sem_as_bordas(caminho, timeout=120):
    """
    (largura, altura, x, y, até x, até y): as medidas do vídeo e onde começa e acaba a imagem dele, sem a borda preta que
    já vem no arquivo; None sem dar para ler. Vale a imagem de todos os quadros: a borda de um só, escuro, não conta.
    """
    largura, altura = medidas_na_tela(caminho) or (0, 0)
    if not largura or not altura:
        return None
    try:
        saida = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", caminho, "-an", "-vf",
                                "fps=2,cropdetect=limit=24:round=2:reset=1", "-f", "null", "-"],
                               capture_output=True, text=True, timeout=timeout).stderr
    except (OSError, subprocess.SubprocessError):
        return None
    achados = [tuple(map(int, achado)) for achado in re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", saida)]
    if not achados:
        return None
    return (largura, altura, min(q[2] for q in achados), min(q[3] for q in achados),
            max(q[0] + q[2] for q in achados), max(q[1] + q[3] for q in achados))


# A borda preta fina de cada lado que já vem em alguns vídeos (uns 5 px, comum nos feitos por IA) aparecia no vídeo pronto
# e, com o zoom dos estilos, aparecia e sumia (a amostra da garrafa, 22/12/2026): ela sai, e a imagem enche a tela. A larga
# é do enquadramento do próprio vídeo e fica.
BORDA_FINA = 0.04                   # da largura ou da altura, de cada lado
PERTO_DA_TELA = 0.06                # quanto a imagem pode fugir do 9:16 para encher a tela sem perder nada que se note
RECORTES_LEMBRADOS = 20
_recortes = OrderedDict()           # a marca do arquivo -> o recorte dele, medido uma vez só
_trava_dos_recortes = threading.Lock()


def _lembrar_o_recorte(caminho, recorte):
    marca = marca_do_arquivo(caminho)
    if marca is not None:
        with _trava_dos_recortes:
            _recortes[marca] = recorte
            while len(_recortes) > RECORTES_LEMBRADOS:
                _recortes.popitem(last=False)


def recorte_lembrado(caminho):
    """O recorte_da_tela já medido deste arquivo; None quando ninguém o mediu."""
    marca = marca_do_arquivo(caminho)
    with _trava_dos_recortes:
        return _recortes.get(marca) if marca is not None else None


def mesmo_recorte(de, para):
    """O arquivo `para` tem a mesma imagem de `de` (só o som mudou): o recorte vale para os dois."""
    recorte = recorte_lembrado(de)
    if recorte is not None:
        _lembrar_o_recorte(para, recorte)


# As medidas da imagem (medida_uma_vez): as outras são do som, e valem para o arquivo em que só a imagem mudou.
DEFEITOS_DA_ORIGEM = "defeitos da origem"        # defeitos_da_origem
FOTO_NO_ALTO, BEIRADA = "foto parada no alto", "largura das beiradas"        # tira_do_alto e nitidez_do_video
MEDIDAS_DA_IMAGEM = ("trocas de cena", "passagens de cena", DEFEITOS_DA_ORIGEM, FOTO_NO_ALTO, BEIRADA)


def mesmo_som(de, para):
    """O arquivo `para` tem o som de `de` (só a imagem mudou): a fala já ouvida, as medidas do som e a música inteira valem para os dois."""
    antes, agora = marca_do_arquivo(de), marca_do_arquivo(para)
    if antes is None or agora is None:
        return
    with _trava_das_falas:
        if antes in _falas_ouvidas:
            _falas_ouvidas[agora] = _falas_ouvidas[antes]
            while len(_falas_ouvidas) > FALAS_GUARDADAS:
                _falas_ouvidas.popitem(last=False)
    with _trava_das_medidas:
        for (nome, marca), medida in list(_medidas.items()):
            if marca == antes and nome not in MEDIDAS_DA_IMAGEM:
                _medidas[(nome, agora)] = medida
        while len(_medidas) > MEDIDAS_GUARDADAS:
            _medidas.popitem(last=False)
    inteira, segundo = musica_de_antes(de)
    if inteira:
        lembrar_a_musica(para, inteira, segundo)
    arquivo, segundo, mudou, nossa = fundo_da_voz(de) or ("", 0.0, 0.0, False)
    if arquivo:
        lembrar_o_fundo(para, arquivo, segundo, mudou, nossa)


def lembrar_a_fala(caminho, palavras):
    """As palavras [(início, fim, palavra)] que já se sabe da fala do arquivo: o palavras_faladas responde com elas, sem ouvir de novo."""
    marca = marca_do_arquivo(caminho)
    if marca is None:
        return
    with _trava_das_falas:
        _falas_ouvidas[marca] = tuple(palavras)
        _falas_ouvidas.move_to_end(marca)
        while len(_falas_ouvidas) > FALAS_GUARDADAS:
            _falas_ouvidas.popitem(last=False)


def fala_lembrada(caminho):
    """As palavras [(início, fim, palavra)] que o palavras_faladas já ouviu neste arquivo; None quando ninguém perguntou ainda."""
    with _trava_das_falas:
        palavras = _falas_ouvidas.get(marca_do_arquivo(caminho))
    return None if palavras is None else list(palavras)


def aproximado(caminho, destino, corte, meio=0.5, espera=180):
    """
    Grava em destino o vídeo em pé com a imagem mais perto, em TELA_DO_ARQUIVO: sai o alto (corte, de 0 a 1 da altura) e a mesma parte dos
    lados, com o ponto `meio` da largura (de 0 a 1) o mais no meio que der; o som é o mesmo (mesmo_som). True quando saiu.
    """
    largura, altura = medidas_na_tela(caminho) or (0, 0)
    if not largura or not altura or not 0 < corte < 1:
        return False
    fica = 1 - corte
    da_largura, da_altura = round(largura * fica / 2) * 2, round(altura * fica / 2) * 2
    x = round(min(max(meio - fica / 2, 0.0), corte) * largura / 2) * 2
    filtro = (f"crop={da_largura}:{da_altura}:{min(x, largura - da_largura)}:{altura - da_altura},"
              f"scale={TELA_DO_ARQUIVO[0]}:{TELA_DO_ARQUIVO[1]}:flags=lanczos,unsharp=5:5:0.5:5:5:0,setsar=1")
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", caminho, "-map", "0:v:0", "-map", "0:a:0?", "-vf", filtro,
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "copy",
                                "-movflags", "+faststart", destino], capture_output=True, timeout=espera)
    except (OSError, subprocess.SubprocessError):
        return False
    if feito.returncode != 0 or not os.path.exists(destino):
        return False
    mesmo_som(caminho, destino)
    return True


def _medir_o_recorte(caminho):
    medidas = imagem_sem_as_bordas(caminho)
    if not medidas:
        return ""
    largura, altura, x, y, ate_x, ate_y = medidas
    bordas = (x / largura, (largura - ate_x) / largura, y / altura, (altura - ate_y) / altura)
    if not all(0 <= borda <= BORDA_FINA for borda in bordas):
        return ""
    # Do lado que tem a borda, mais 2 px: a compressão deixa a beira dela cinza.
    x, y = x + 2 * bool(x), y + 2 * bool(y)
    ate_x, ate_y = ate_x - 2 * (ate_x < largura), ate_y - 2 * (ate_y < altura)
    if abs((ate_x - x) / (ate_y - y) * 16 / 9 - 1) > PERTO_DA_TELA:
        return ""
    return f"{ate_x - x}:{ate_y - y}:{x}:{y}"


def recorte_da_tela(caminho):
    """
    "largura:altura:x:y" da imagem do vídeo sem a borda preta fina, para ela encher a tela; "" quando ele vai como veio: com
    faixa preta larga, longe do 9:16 ou sem a medida. O mesmo arquivo, sem mudar, é medido uma vez só, e a edição (tela_720p)
    usa a medida.
    """
    recorte = recorte_lembrado(caminho)
    if recorte is None:
        recorte = _medir_o_recorte(caminho)
        _lembrar_o_recorte(caminho, recorte)
    return recorte


def tela_720p(caminho):
    """O filtro que põe este vídeo em 720x1280: sem a borda preta fina, quando ela foi medida (recorte_da_tela), ou inteiro."""
    recorte = recorte_lembrado(caminho)
    return f"crop={recorte},{ENCHE_A_TELA_720P}" if recorte else FILTRO_720P


def tela_da_edicao(caminho):
    """Como a tela_720p, no tamanho do arquivo da edição (1080x1920)."""
    recorte = recorte_lembrado(caminho)
    return f"crop={recorte},{ENCHE_A_TELA_DA_EDICAO}" if recorte else FILTRO_DA_EDICAO


def na_tela(caminho, x, y):
    """O ponto do quadro do vídeo (x e y de 0 a 100) em px de 720x1280, como ele fica na edição (tela_720p); None sem as medidas."""
    largura, altura = medidas_na_tela(caminho) or (0, 0)
    if not largura or not altura:
        return None
    recorte = recorte_lembrado(caminho)
    da_largura, da_altura, de_x, de_y = map(int, recorte.split(":")) if recorte else (largura, altura, 0, 0)
    vezes = (max if recorte else min)(720 / da_largura, 1280 / da_altura)
    return [round((x / 100 * largura - de_x) * vezes + (720 - da_largura * vezes) / 2),
            round((y / 100 * altura - de_y) * vezes + (1280 - da_altura * vezes) / 2)]


def quadro_na_tela(caminho, segundos, timeout=60, do_arquivo=False):
    """
    O quadro do vídeo nesse segundo como ele fica na edição, no fundo preto, em 720x1280 (tela_720p: para a IA e as contas),
    em PNG (bytes); None quando não sai. do_arquivo: no tamanho do arquivo da edição e com as cores lidas na tabela do HD,
    como ele sai marcado, para o que é desenhado por cima emendar no vídeo sem o quadro mudar (cena_da_frase).
    """
    tela = (f"{tela_da_edicao(caminho)},setsar=1,scale=in_color_matrix=bt709:in_range=tv,format=rgb24" if do_arquivo
            else f"{tela_720p(caminho)},setsar=1")
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, segundos):.2f}", "-i", caminho,
                                "-frames:v", "1", "-vf", tela, "-f", "image2pipe",
                                "-vcodec", "png", "-"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    saida = getattr(feito, "stdout", b"") or b""
    return saida if getattr(feito, "returncode", 1) == 0 and saida.startswith(b"\x89PNG") else None


def quadros(caminho, pasta, quantos=4, largura=360, timeout=20):
    """
    Grava em pasta quantos quadros do vídeo (quadro_1.jpg...), espalhados do começo ao fim,
    com essa largura. Devolve quantos saíram; vídeo que não abre dá 0, sem erro.
    """
    try:
        duracao = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", caminho],
            capture_output=True, text=True, timeout=timeout).stdout.strip() or 0)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0
    feitos = 0
    for i in range(quantos if duracao > 0 else 0):
        destino = os.path.join(pasta, f"quadro_{i + 1}.jpg")
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{duracao * (i + 0.5) / quantos:.2f}", "-i", caminho,
                            "-frames:v", "1", "-vf", f"scale={largura}:-2", destino],
                           capture_output=True, timeout=timeout)
        except (OSError, subprocess.SubprocessError):
            continue
        feitos += os.path.exists(destino)
    return feitos


async def verificar_e_otimizar_video(caminho_video, relatorio=None):
    """
    Vídeo com o lado menor abaixo de 720 px é re-renderizado para 720x1280 e substitui
    o original no mesmo caminho, que é sempre o devolvido. Em qualquer falha, o arquivo
    fica como está.

    Como o caminho não muda, quem precisa saber se houve re-renderização passa um dict
    em `relatorio` e recebe relatorio["upscaled"] = True quando ela aconteceu.
    """
    if not caminho_video or not os.path.exists(caminho_video):
        return caminho_video

    try:
        logger.info(f"🔎 [Upscaling] Inspecionando resolução física de: {caminho_video}")
        largura, altura = await dimensoes(caminho_video)
        if not largura or not altura:
            logger.warning("⚠️ [Upscaling] Falha ao ler metadados. Ignorando otimização.")
            return caminho_video

        if min(largura, altura) >= LADO_MINIMO:
            logger.info(f"✅ [Upscaling] Qualidade aprovada ({largura}x{altura}). Nenhuma maquiagem necessária.")
            return caminho_video

        logger.info(f"🛠️ [Upscaling] Resolução baixa detectada ({largura}x{altura}). Iniciando renderização para 720p...")
        caminho_temp = f"{caminho_video}_upscaled.mp4"
        comando_ffmpeg = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y", "-i", caminho_video,
            "-vf", FILTRO_720P,
            "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-c:a", "copy", caminho_temp,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        await comando_ffmpeg.communicate()

        if comando_ffmpeg.returncode == 0 and os.path.exists(caminho_temp):
            os.replace(caminho_temp, caminho_video)
            if relatorio is not None:
                relatorio["upscaled"] = True
            logger.info("✨ [Upscaling] Sucesso! Vídeo re-renderizado para 720x1280 e substituído.")
        else:
            logger.error("❌ [Upscaling] Falha na renderização do FFmpeg. Mantendo arquivo original.")
            if os.path.exists(caminho_temp):
                os.remove(caminho_temp)

    except Exception as e:
        logger.error(f"❌ [Upscaling] Erro na função de otimização: {e}")

    return caminho_video


def imagem_abre(caminho):
    """A imagem abre no ffmpeg? Uma que não abre, repetida em laço, prende o ffmpeg até o tempo acabar."""
    try:
        saida = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width", "-of", "csv=p=0",
             caminho], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    largura = saida.stdout.strip().splitlines()[0] if saida.stdout.strip() else ""
    return saida.returncode == 0 and largura.isdigit() and int(largura) > 0


def tem_audio(caminho):
    try:
        saida = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
             caminho], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return bool(saida.strip())


QUADROS_POR_SEGUNDO = 30
# As cores no celular (P204 1): o celular lê o vídeo em HD na tabela de cores BT.709. Cada imagem
# que entra no vídeo (a capa, a foto, a miniatura, a seta, a moldura e os textos) é convertida
# nessa tabela, e o arquivo sai com a etiqueta dela; sem isso, o rosa, o laranja e o vermelho
# apareciam mais claros e o verde mais escuro que a cor escolhida. O vídeo do criador fica com os
# valores que veio: só a imagem passa pela conversão.
NA_TABELA_DO_HD = "scale=out_color_matrix=bt709:out_range=tv"
ETIQUETA_DAS_CORES = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                      "-color_range", "tv"]
_NO_RITMO = f",setsar=1,fps={QUADROS_POR_SEGUNDO}"
_TELA = f"{FILTRO_DA_EDICAO}{_NO_RITMO}"
# O vídeo da edição: em 1080x1920, no fundo preto, no mesmo ritmo de quadros.
TELA_DA_EDICAO = f"{_TELA},format=yuv420p"
# Cada imagem em tela cheia (a capa, a foto) do mesmo jeito, passando pela cor de verdade (RGB; a
# foto em JPEG é lida na tabela dela) para a tabela do HD.
TELA_DA_IMAGEM = f"format=rgb24,{_TELA},{NA_TABELA_DO_HD},format=yuv420p"
# Cada imagem por cima do vídeo (a miniatura, a seta, a moldura, os textos), com a transparência dela.
POR_CIMA = f"format=rgba,{NA_TABELA_DO_HD},format=yuva420p"
# A imagem parada, repetida até o fim do vídeo depois de pronta (a entrada dela, sem o -loop).
REPETIR = "loop=loop=-1:size=1"
# A música de fundo entra e sai devagar, em segundos.
ENTRADA_DA_MUSICA = 0.3
SAIDA_DA_MUSICA = 1.5
# Onde cada música do robô fica cheia, em segundos, sempre no começo de um compasso: antes disso ela só se anuncia, uns
# 10 dB mais baixa, e o vídeo de 10 a 15 s acabava dentro da introdução. A música começa nela em toda edição.
MUSICA_CHEIA = {"musica_aconchegante.m4a": 22.857, "musica_animada.m4a": 8.136, "musica_calma.m4a": 6.154,
                "musica_divertida.m4a": 15.484, "musica_elegante.m4a": 5.217, "musica_energia.m4a": 7.5,
                "musica_fofa.m4a": 9.231, "musica_misterio.m4a": 20.0, "musica_romantica.m4a": 13.333,
                "musica_tecnologia.m4a": 8.571, "musica_tropical.m4a": 9.6}


# O compasso de cada uma, em segundos: a volta dela ao fim do arquivo cai nele, sem tropeçar.
COMPASSO_DA_MUSICA = {"musica_aconchegante.m4a": 2.85714, "musica_animada.m4a": 2.0339, "musica_calma.m4a": 3.07692,
                      "musica_divertida.m4a": 1.93548, "musica_elegante.m4a": 2.6087, "musica_energia.m4a": 1.875,
                      "musica_fofa.m4a": 2.30769, "musica_misterio.m4a": 2.5, "musica_romantica.m4a": 3.33333,
                      "musica_tecnologia.m4a": 2.14286, "musica_tropical.m4a": 2.4}
# A abertura mais comprida, a foto do começo e a cena da frase (cena_da_frase.tempos): ela toca o que vem logo antes, na música, do que
# segue no vídeo. Com a do vídeo começando na parte cheia, a abertura caía inteira na introdução, de 1 a 15 dB mais baixa, e a capa
# e a frase do começo iam quase mudas (medido em 28/12/2026).
ABERTURA_MAIS_LONGA = 5.5


def comeco_da_parte_cheia(musica):
    """O segundo em que a música de fundo (o caminho dela) fica cheia; 0 na que não está na tabela."""
    return MUSICA_CHEIA.get(os.path.basename(musica or ""), 0.0)


def comeco_depois_da_abertura(musica):
    """
    O segundo da música em que começa o vídeo que ela já abriu: a abertura, até a mais comprida, fica na parte cheia dela, e o vídeo
    segue do ponto em que a abertura parou, no começo de um compasso. 0 na que não está na tabela.
    """
    compasso = COMPASSO_DA_MUSICA.get(os.path.basename(musica or ""))
    if not compasso:
        return comeco_da_parte_cheia(musica)
    return round(comeco_da_parte_cheia(musica) + math.ceil(ABERTURA_MAIS_LONGA / compasso) * compasso, 3)


def _capa_do_resto_na_abertura(indice, passagem=0.0):
    """
    O filtro que põe a capa do resto da abertura (a entrada `indice`) sobre a do 1º quadro
    ([primeiro]), saindo em [foto] (P129). Sem a `passagem`, ela cobre a do 1º quadro do 2º quadro
    em diante; com a `passagem` (segundos), a do 1º quadro continua inteira no 1º quadro e se desfaz
    na outra nesse tempo, sem o pulo de uma para a outra (P175 1). As duas têm o fundo preto
    inteiro, sem transparência.
    """
    if passagem > 0:
        # A passagem começa no meio do caminho entre o 1º e o 2º quadro: o 1º fica com a do 1º quadro inteira.
        comeco = 0.5 / QUADROS_POR_SEGUNDO
        return (f"[{indice}:v]format=rgba,{_TELA},fade=t=in:st={comeco:.4f}:d={passagem:.3f}:alpha=1,"
                f"{NA_TABELA_DO_HD},format=yuva420p[resto];"
                "[primeiro][resto]overlay=shortest=1,format=yuv420p[foto]")
    return f"[{indice}:v]{TELA_DA_IMAGEM}[resto];[primeiro][resto]overlay=enable='gte(n,1)':shortest=1[foto]"


# O som que sobe passa pelo limitador, que segura os picos neste nível (-2 dBFS, com folga para o
# que a compressão do áudio aumenta), para não estourar (P222 1: DECISOES.md, Shopee Vídeo).
PICO_DO_SOM = 0.79


def _ajuste_do_som(ganho):
    """O filtro que muda o volume do som em `ganho` dB (P222 1); o que sobe passa pelo limitador; nada sem ganho."""
    if not ganho:
        return ""
    return f",volume={ganho:.2f}dB" + (f",alimiter=limit={PICO_DO_SOM}:level=disabled" if ganho > 0 else "")


def _fora_dos_trechos(trechos):
    """A expressão do ffmpeg que vale 1 fora dos trechos [(início, fim)] (em segundos) e 0 dentro deles."""
    return "not(" + "+".join(f"between(t,{inicio:.3f},{fim:.3f})" for inicio, fim in trechos) + ")"


# A música que "abre": até um instante, só os graves dela, como de trás de uma porta; dali em diante, inteira (a cena da
# frase do começo, cena_da_frase.py). O alto-falante de um celular quase não toca abaixo de uns 400 Hz: com o corte em 480 Hz, os 3
# primeiros segundos do vídeo iam de 7 a 15 LU abaixo do resto nele, quase mudos (medido nas 11 músicas em 01/01/2027). Com ele em
# 700 Hz, um pouco mais alta, a abertura fica de 2 a 8 abaixo: continua abafada, e dá para ouvir.
CORTE_DO_ABAFADO, VOLUME_DO_ABAFADO = 700, 1.4          # Hz e vezes
# As nossas que ainda perdem mais, porque quase tudo nelas fica acima do corte: o chiado da bateria e o som fininho.
MAIS_NO_ABAFADO = {"musica_animada.m4a": 1.3, "musica_energia.m4a": 1.25, "musica_fofa.m4a": 1.25}       # vezes
ABRIR_EM = 0.14                                         # s


def abafar_ate(desde, entrada, saida, musica=""):
    """
    Os filtros que levam o som da entrada ("[a]") à saída ("[b]"): abafado até o segundo desde e aberto depois. musica: o arquivo
    dele, para o volume da parte abafada das nossas (MAIS_NO_ABAFADO).
    """
    volume = VOLUME_DO_ABAFADO * MAIS_NO_ABAFADO.get(os.path.basename(musica or ""), 1.0)
    aberto, marca = f"min(1\\,max(0\\,(t-{desde:.3f})/{ABRIR_EM}))", saida.strip("[]")
    return (f"{entrada}asplit=2[{marca}_a][{marca}_b];[{marca}_a]volume=eval=frame:volume='{aberto}'[{marca}_c];"
            f"[{marca}_b]lowpass=f={CORTE_DO_ABAFADO},lowpass=f={CORTE_DO_ABAFADO},"
            f"volume=eval=frame:volume='{volume:.3f}*(1-{aberto})'[{marca}_d];"
            f"[{marca}_c][{marca}_d]amix=inputs=2:normalize=0:duration=first{saida}")


# O som da abertura (a foto do começo e a cena da frase) que já vem no começo do som do próprio vídeo: o corpo que o Claude
# edita (edicao_claude, som_da_capa).
NO_CORPO = "no corpo"
SURGIR_DA_MINIATURA = 0.25          # s, na que espera a frase do começo sair (espera_da_miniatura)
# O vídeo comprido e agitado em 1080x1920 pode passar do que o bot consegue mandar (50 MB): a taxa máxima o segura neste
# tamanho. No curto, ela passa longe do que o vídeo usa e não vai.
MAIOR_ARQUIVO = 46 * 1024 * 1024
TAXA_DO_SOM = 160                   # kbit/s, com a folga do arquivo
TAXA_SEM_LIMITE = 12000             # kbit/s


def taxa_que_cabe(segundos):
    """A taxa máxima do vídeo desta duração (kbit/s) para o arquivo caber no MAIOR_ARQUIVO; 0 quando ele cabe de sobra."""
    taxa = int(MAIOR_ARQUIVO * 8 / 1000 / max(segundos, 1)) - TAXA_DO_SOM
    return taxa if taxa < TAXA_SEM_LIMITE else 0


def _letreiros_por_cima(letreiros, primeira, entra, sai):
    """
    (as entradas, o filtro) que põem os letreiros [(imagem, início, fim, x, y)] por cima do vídeo do rótulo `entra`, um a um,
    saindo em `sai`: cada imagem (PNG com fundo transparente, já no tamanho do arquivo; a terminada em .apng, animada desde
    o início dela) com o canto de cima à esquerda em (x, y) (px de 720x1280), nesses segundos dele. `primeira`: o número da
    entrada do 1º letreiro.
    """
    entradas, partes, anterior = [], [], entra
    for i, (imagem, inicio, fim, x, y) in enumerate(letreiros):
        entradas += ["-i", imagem]
        # O letreiro animado (APNG: as caixas do alto, com o pulinho da P240 1) começa a animação na hora em que
        # entra; o parado vale o vídeo todo.
        atraso = f",setpts=PTS+{inicio:.3f}/TB" if imagem.endswith(".apng") else ""
        seguinte = sai if i == len(letreiros) - 1 else f"t{i + 1}"
        # Do início até antes do fim: o letreiro que acaba quando o seguinte começa (as legendas da
        # fala) não fica junto com ele no quadro da troca, um por cima do outro.
        partes.append(f"[{primeira + i}:v]{POR_CIMA}{atraso}[letreiro{i}];"
                      f"[{anterior}][letreiro{i}]overlay=x={px(x)}:y={px(y)}:enable='gte(t,{inicio:.2f})*lt(t,{fim:.2f})',"
                      f"format=yuv420p[{seguinte}]")
        anterior = seguinte
    return entradas, ";".join(partes)


def comando_foto_e_miniatura(foto, video, destino, segundos, miniatura, centro, com_audio, seta=None,
                             centro_seta=None, pulso_da_seta=(0, 1), capa=None, musica=None, total=0.0,
                             outras=(), troca=0.0, capa_do_resto=None, moldura=None, espera_da_moldura=0.0,
                             passagem=0.0, sem_seta=(), sem_moldura=(), ganho=0.0, espera_da_seta=0.0,
                             surgir_da_seta=0.0, espera_da_miniatura=0.0, cena=None, taxa=0, letreiros=(),
                             som_da_abertura=None):
    """
    O ffmpeg da edição: a foto em tela cheia (fundo preto) por `segundos`, ou a `capa` no
    lugar dela, quando vier (uma imagem já montada, como a da bebida alcoólica com os
    avisos), depois o vídeo em 1080x1920 com a foto em miniatura (`miniatura` px de largura; as medidas chegam em px de
    720x1280 e viram as do arquivo aqui: px)
    com o centro em `centro` (x, y) até o fim; com `miniatura` 0, sem ela (o canto tem coisa
    do criador do vídeo, P81). Com `seta` (uma animação APNG com fundo transparente), a seta
    com o centro em `centro_seta`, `espera_da_seta` segundos depois da foto (a animação começa
    ali), aparecendo aos poucos em `surgir_da_seta` segundos, até o fim; `pulso_da_seta` =
    (primeiro quadro, quantos quadros) é o trecho do fim da animação que se repete até o fim do
    vídeo. O som do vídeo começa depois da foto; por baixo dela (e da cena) vai o `som_da_abertura` (um arquivo, que pode
    passar um pouco para dentro do vídeo, ou NO_CORPO, quando o som do próprio vídeo já traz o dela no começo), e, sem ele,
    ela vai em silêncio; vídeo sem som sai sem som. Com a `musica` (caminho de um arquivo de áudio), ela é o som do
    vídeo inteiro, foto incluída (`total` segundos), em laço se o vídeo for mais longo,
    entrando e saindo devagar; o som do vídeo não entra. Com as `outras` (caminhos de outras
    fotos do produto, na ordem), a miniatura troca entre a `foto` e cada uma delas, uma volta
    só, `troca` segundos cada, no mesmo lugar: a `foto` primeiro, e a última fica até o fim.
    Com a `capa_do_resto` (o caminho de outra imagem), a `capa` fica só no 1º quadro, o que o app
    usa como capa na grade do perfil, e a `capa_do_resto` no resto da abertura (P129); com a
    `passagem` (segundos), a `capa` se desfaz nela nesse tempo, sem o pulo (P175 1). Com a
    `moldura` (o caminho de uma imagem do tamanho da tela, com o fundo transparente), ela vai por
    cima do vídeo `espera_da_moldura` segundos depois da abertura, até o fim, por baixo da seta (a
    do cartão do produto, P128, que espera o cartão do app aparecer, P140 2). A seta e a moldura
    somem nos trechos de `sem_seta` e de `sem_moldura` ([(início, fim)], em segundos do corpo do
    vídeo, depois da abertura): o tempo em que o criador pôs alguma coisa no lugar delas (P218 1).
    Com o `ganho` (dB), o som do vídeo sobe ou desce esse tanto, sem estourar (_ajuste_do_som, P222 1);
    a música, quando vem, já está no volume certo. Com a `espera_da_miniatura` (segundos do corpo do vídeo), ela só entra
    ali, aparecendo em SURGIR_DA_MINIATURA: o alto fica livre para a frase do começo, de ponta a ponta. Com a `cena`
    ({"video", "som", "segundos", "revela"}, a cena da frase do começo: cena_da_frase.fazer), ela vai entre a abertura e o
    corpo, com o som dela, e a miniatura espera o fim dela; com a `musica`, a música vai abafada até ela se revelar. A `taxa`
    (kbit/s, taxa_que_cabe) é a máxima do vídeo; 0, sem limite. Os `letreiros` ([(imagem, início, fim, x, y)]:
    _letreiros_por_cima) vão por cima do corpo, por baixo da miniatura, nos segundos dele.
    """
    na_cena = float(cena["segundos"]) if cena else 0.0
    if cena and cena.get("desde_a_foto"):
        som_da_abertura = cena["som"]
    som_da_abertura = som_da_abertura if com_audio and not musica else None
    if cena:
        # A seta e a moldura contam o tempo desde a abertura, e o que é do corpo começa depois da cena.
        sem_seta, sem_moldura = ([(a + na_cena, b + na_cena) for a, b in trechos] for trechos in (sem_seta, sem_moldura))
        espera_da_miniatura = max(espera_da_miniatura, na_cena)
    # A foto vai no fundo preto do FILTRO_DA_EDICAO: o app usa o primeiro quadro como capa na grade
    # do perfil, e o número de visualizações, em letras brancas, só se lê no escuro.
    # Escolha do Rafael (29/10, P72): DECISOES.md, Shopee Vídeo.
    filtro = f"[0:v]{TELA_DA_IMAGEM}[{'primeiro' if capa_do_resto else 'foto'}];"
    do_corpo = "so_o_corpo" if cena else "corpo"
    filtro += f"[1:v]{tela_da_edicao(video)}{_NO_RITMO},format=yuv420p[{'t0' if letreiros else do_corpo}];"
    # A miniatura entrega o corpo do vídeo em [comfoto]; com a moldura, em [semmoldura], e a
    # moldura entra por cima dele, lá no fim, saindo em [comfoto].
    fim = "semmoldura" if moldura else "comfoto"
    if miniatura:
        miniatura = px(miniatura)
        lugar = f"x={px(centro[0])}-w/2:y={px(centro[1])}-h/2:shortest=1"
        desde = f"gte(t,{espera_da_miniatura:.3f})" if espera_da_miniatura > 0 else ""
        surgir = f",fade=t=in:st={espera_da_miniatura:.3f}:d={SURGIR_DA_MINIATURA}:alpha=1" if desde else ""
        if outras:
            # As outras fotos entram por último na lista: os números das outras entradas não mudam.
            # Cada foto cabe no quadrado da miniatura, sem esticar: a de outra loja que não é
            # quadrada não passa do canto que é conferido livre do que o criador pôs na tela.
            primeira = 3 + (1 if seta else 0) + (1 if musica or com_audio and som_da_abertura != NO_CORPO else 0)
            indices = [2] + list(range(primeira, primeira + len(outras)))
            anterior = "corpo"
            for n, indice in enumerate(indices):
                ultima = n == len(indices) - 1
                de, ate = na_cena + n * troca, na_cena + (n + 1) * troca
                janela = f"lt(t,{ate:.3f})" if n == 0 else f"gte(t,{de:.3f})" if ultima else f"gte(t,{de:.3f})*lt(t,{ate:.3f})"
                janela = f"{desde}*{janela}" if desde else janela
                rotulo = fim if ultima else f"mini{n}_no_corpo"
                filtro += (f"[{indice}:v]scale={miniatura}:{miniatura}:force_original_aspect_ratio=decrease,"
                           f"format=rgba,pad={miniatura}:{miniatura}:(ow-iw)/2:(oh-ih)/2:color=black@0,"
                           f"{POR_CIMA}{surgir if n == 0 else ''}[mini{n}];"
                           f"[{anterior}][mini{n}]overlay={lugar}:enable='{janela}'[{rotulo}];")
                anterior = rotulo
        else:
            quando = f":enable='{desde}'" if desde else ""
            # A imagem entra uma vez, e o filtro a repete já pronta: lida de novo a cada quadro, ela pesava na edição.
            filtro += (f"[2:v]scale={miniatura}:-2,{POR_CIMA},{REPETIR}{surgir}[mini];"
                       f"[corpo][mini]overlay={lugar}{quando}[{fim}];")
    else:
        # A entrada da foto em laço continua na lista (os números das outras não mudam), sem uso.
        filtro += f"[corpo]null[{fim}];"
    entradas = ["-loop", "1", "-t", str(segundos), "-i", capa or foto, "-i", video,
                *(["-loop", "1"] if outras and miniatura else []), "-i", foto]
    if seta:
        inicio, quadros = pulso_da_seta
        entradas += ["-i", seta]
        # A seta que espera (P239 1) começa a animação na hora em que entra, e o overlay deixa o vídeo como
        # está até o primeiro quadro dela.
        atraso = f",setpts=PTS+{espera_da_seta:.3f}/TB" if espera_da_seta > 0 else ""
        surgir = f",fade=t=in:st={espera_da_seta:.3f}:d={surgir_da_seta:.3f}:alpha=1" if surgir_da_seta > 0 else ""
        filtro += (f"[3:v]{POR_CIMA},loop=loop=-1:size={quadros}:start={inicio}{atraso}{surgir}[seta];"
                   f"[comfoto][seta]overlay=x={px(centro_seta[0])}-w/2:y={px(centro_seta[1])}-h/2:shortest=1"
                   + (f":enable='{_fora_dos_trechos(sem_seta)}'" if sem_seta else "") + ","
                   "format=yuv420p[editado];"
                   "[foto][editado]concat=n=2:v=1:a=0[v]")
    else:
        filtro += "[foto][comfoto]concat=n=2:v=1:a=0[v]"
    saida = ["-map", "[v]"]
    if musica:
        entradas += ["-i", musica]
        # Da parte cheia dela, em volta no vídeo mais longo que ela.
        filtro += (f";[{4 if seta else 3}:a]aresample=44100,aformat=channel_layouts=stereo,"
                   f"atrim=start={comeco_da_parte_cheia(musica):g},asetpts=PTS-STARTPTS,aloop=loop=-1:size=2000000000,"
                   f"atrim=0:{total:.3f},asetpts=PTS-STARTPTS,afade=t=in:d={ENTRADA_DA_MUSICA},"
                   f"afade=t=out:st={max(0.0, total - SAIDA_DA_MUSICA):.3f}:d={SAIDA_DA_MUSICA}{'[inteira]' if cena else '[a]'}")
        if cena:
            # A música vai abafada na capa e na cena, e abre no instante em que a imagem se revela.
            filtro += ";" + abafar_ate(segundos + float(cena["revela"]), "[inteira]", "[abrindo]", musica) + (
                f";[abrindo][da_cena]amix=inputs=2:normalize=0:duration=first,alimiter=limit={PICO_DO_SOM}:level=disabled[a]"
                if cena.get("som") else ";[abrindo]anull[a]")
        saida += ["-map", "[a]", "-c:a", "aac", "-b:a", "128k"]
    elif som_da_abertura == NO_CORPO:
        filtro += f";[1:a]aresample=44100,aformat=channel_layouts=stereo{_ajuste_do_som(ganho)}[a]"
        saida += ["-map", "[a]", "-c:a", "aac", "-b:a", "128k"]
    elif som_da_abertura:
        entradas += ["-i", som_da_abertura]
        espera = round((segundos + na_cena) * 1000)
        filtro += (f";[{4 if seta else 3}:a]aresample=44100,aformat=channel_layouts=stereo[abre];"
                   f"[1:a]aresample=44100,aformat=channel_layouts=stereo{_ajuste_do_som(ganho)},adelay={espera}|{espera}[som];"
                   f"[abre][som]amix=inputs=2:normalize=0:duration=longest,alimiter=limit={PICO_DO_SOM}:level=disabled[a]")
        saida += ["-map", "[a]", "-c:a", "aac", "-b:a", "128k"]
    elif com_audio:
        silencio = 4 if seta else 3
        calado = segundos if not cena or cena.get("som") else segundos + na_cena
        entradas += ["-f", "lavfi", "-t", str(calado), "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        partes = [f"[{silencio}:a]"] + (["[da_cena]"] if cena and cena.get("som") else []) + ["[som]"]
        filtro += (f";[1:a]aresample=44100,aformat=channel_layouts=stereo{_ajuste_do_som(ganho)}[som];"
                   f"{''.join(partes)}concat=n={len(partes)}:v=0:a=1[a]")
        saida += ["-map", "[a]", "-c:a", "aac", "-b:a", "128k"]
    if miniatura:
        for outra in outras:
            entradas += ["-loop", "1", "-i", outra]
    if capa_do_resto:
        # Entra por último, para os números das outras entradas não mudarem.
        indice = entradas.count("-i")
        entradas += ["-loop", "1", "-t", str(segundos), "-i", capa_do_resto]
        filtro += ";" + _capa_do_resto_na_abertura(indice, passagem)
    if moldura:
        indice = entradas.count("-i")
        entradas += ["-loop", "1", "-i", moldura]
        # O t é o do corpo do vídeo: a espera conta do fim da abertura.
        condicoes = ([f"gte(t,{espera_da_moldura:.3f})"] if espera_da_moldura > 0 else []) + (
            [_fora_dos_trechos(sem_moldura)] if sem_moldura else [])
        quando = f":enable='{'*'.join(condicoes)}'" if condicoes else ""
        filtro += (f";[{indice}:v]{POR_CIMA}[moldura];[semmoldura][moldura]overlay=0:0:shortest=1{quando}"
                   "[comfoto]")
    if cena:
        # As entradas dela vão por último, para os números das outras não mudarem.
        indice = entradas.count("-i")
        entradas += ["-i", cena["video"]]
        filtro += f";[{indice}:v]{TELA_DA_EDICAO}[cena];[cena][so_o_corpo]concat=n=2:v=1:a=0[corpo]"
        if cena.get("som") and (musica or com_audio and not som_da_abertura):
            entradas += ["-i", cena["som"]]
            espera = round(segundos * 1000)
            filtro += (f";[{indice + 1}:a]aresample=44100,aformat=channel_layouts=stereo"
                       + (f",adelay={espera}|{espera}" if musica else "") + "[da_cena]")
    if letreiros:
        # Também por último.
        dos_letreiros, por_cima = _letreiros_por_cima(letreiros, entradas.count("-i"), "t0", do_corpo)
        entradas += dos_letreiros
        filtro += ";" + por_cima
    limite = ["-maxrate", f"{taxa}k", "-bufsize", f"{2 * taxa}k"] if taxa else []
    return (["ffmpeg", "-v", "error", "-y"] + entradas + ["-filter_complex", filtro] + saida
            + ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(QUALIDADE_DO_PRONTO), *limite, *ETIQUETA_DAS_CORES,
               "-movflags", "+faststart", destino])


def com_foto_e_miniatura(video, foto, destino, segundos=2, miniatura=180, centro=(576, 128), seta=None,
                         centro_seta=None, espera=300, pulso_da_seta=(0, 1), capa=None, musica=None, outras=(),
                         moldura=None, espera_da_moldura=0.0, passagem=0.0, sem_seta=(),
                         sem_moldura=(), ganho=0.0, espera_da_seta=0.0, surgir_da_seta=0.0, espera_da_miniatura=0.0,
                         cena=None, letreiros=(), som_da_abertura=None):
    """
    Grava em destino o vídeo com a foto (bytes) no começo e em miniatura por cima, e a seta
    (caminho de uma animação APNG com fundo transparente), se vier. Com a `capa` (bytes de
    uma imagem, ou o par (a do 1º quadro, a do resto da abertura), P129), ela abre o vídeo no
    lugar da foto; com o par e a `passagem` (segundos), a do 1º quadro se desfaz na outra nesse
    tempo (P175 1). Com a `musica` (caminho de um arquivo de
    áudio), ela é o som do vídeo inteiro. Com as `outras` (bytes de outras fotos do produto, na
    ordem), a miniatura troca entre a foto e cada uma delas, uma volta só, com o vídeo dividido
    igual entre elas; a outra que não abre fica de fora, sem derrubar a edição. Com a `moldura`
    (bytes de uma imagem do tamanho da tela, transparente fora dela), ela vai por cima do vídeo
    `espera_da_moldura` segundos depois da abertura; a que não abre fica de fora. A seta entra
    `espera_da_seta` segundos depois da abertura, aparecendo em `surgir_da_seta` (P239 1), e a miniatura,
    `espera_da_miniatura` segundos depois dela. A seta e a moldura somem nos trechos de `sem_seta` e de
    `sem_moldura` (P218 1). Com o `ganho` (dB), o som do vídeo
    sobe ou desce esse tanto, sem estourar (P222 1). A `cena` da frase do começo (cena_da_frase.fazer) vai entre a
    abertura e o vídeo. Os `letreiros` (imagem PNG em bytes, parada ou animada, início, fim, x, y) vão por cima do vídeo,
    nos segundos dele. O `som_da_abertura` vai por baixo da foto e da cena, no vídeo que tem som (comando_foto_e_miniatura).
    Devolve "" quando
    deu certo, ou o motivo fixo de não ter dado (o destino não fica pela metade).
    """
    if not foto:
        return "a foto do anúncio não veio"
    # Ao lado do destino: o os.replace no fim não atravessa disco.
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino))) as pasta:
        caminho_da_foto = os.path.join(pasta, "foto.jpg")
        with open(caminho_da_foto, "wb") as arquivo:
            arquivo.write(foto)
        if not imagem_abre(caminho_da_foto):
            return "a foto do anúncio não é uma imagem que abre"
        caminho_da_capa = caminho_do_resto = None
        if capa:
            capa, resto = capa if isinstance(capa, (tuple, list)) else (capa, None)
            caminho_da_capa = os.path.join(pasta, "capa.png")
            with open(caminho_da_capa, "wb") as arquivo:
                arquivo.write(capa)
            if not imagem_abre(caminho_da_capa):
                return "a capa não é uma imagem que abre"
            if resto:
                # A do resto da abertura que não abre fica de fora: a do 1º quadro vai na abertura toda.
                caminho_do_resto = os.path.join(pasta, "capa_do_resto.png")
                with open(caminho_do_resto, "wb") as arquivo:
                    arquivo.write(resto)
                if not imagem_abre(caminho_do_resto):
                    caminho_do_resto = None
        caminho_da_moldura = None
        if moldura:
            caminho_da_moldura = os.path.join(pasta, "moldura.png")
            with open(caminho_da_moldura, "wb") as arquivo:
                arquivo.write(moldura)
            if not imagem_abre(caminho_da_moldura):
                caminho_da_moldura = None
        caminhos_das_outras = []
        for n, outra in enumerate((outras or ()) if miniatura else ()):
            caminho = os.path.join(pasta, f"outra_{n}.jpg")
            with open(caminho, "wb") as arquivo:
                arquivo.write(outra or b"")
            if imagem_abre(caminho):
                caminhos_das_outras.append(caminho)
        temporario = os.path.join(pasta, "editado.mp4")
        corpo = duracao(video)
        inteiro = segundos + (float(cena["segundos"]) if cena else 0.0) + corpo
        total = inteiro if musica else 0.0
        # Cada foto da miniatura fica o mesmo tempo; sem a duração do vídeo, a miniatura não troca.
        troca = corpo / (1 + len(caminhos_das_outras)) if caminhos_das_outras else 0.0
        comando = comando_foto_e_miniatura(caminho_da_foto, video, temporario, segundos, miniatura, centro,
                                           tem_audio(video), seta, centro_seta, pulso_da_seta, caminho_da_capa,
                                           musica if total > segundos else None, total,
                                           caminhos_das_outras if troca else (), troca, caminho_do_resto,
                                           caminho_da_moldura, espera_da_moldura, passagem, sem_seta,
                                           sem_moldura, ganho, espera_da_seta, surgir_da_seta, espera_da_miniatura, cena,
                                           taxa_que_cabe(inteiro), _gravar_os_letreiros(letreiros, pasta), som_da_abertura)
        try:
            feito = subprocess.run(comando, capture_output=True, timeout=espera)
        except subprocess.TimeoutExpired:
            return f"o ffmpeg passou de {espera // 60} min"
        except OSError:
            return "o ffmpeg não abriu"
        if feito.returncode != 0 or not os.path.exists(temporario) or not os.path.getsize(temporario):
            return f"o ffmpeg falhou (código {feito.returncode})"
        os.replace(temporario, destino)
    return ""


def abertura_com_passagem(capa, resto, destino, segundos=2, passagem=0.3, espera=120):
    """
    Grava em destino só a abertura do vídeo, sem som: a `capa` (bytes, a do 1º quadro, que a grade
    usa) e o `resto` (bytes, a do vídeo aberto) por `segundos`, com a passagem de uma para a outra
    em `passagem` segundos, como no vídeo que vai ao ar (P175 1). O exemplo do painel. Devolve ""
    quando deu certo, ou o motivo fixo de não ter dado (o destino não fica pela metade).
    """
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino))) as pasta:
        caminhos = []
        for nome, imagem in (("capa.png", capa), ("resto.png", resto)):
            caminhos.append(os.path.join(pasta, nome))
            with open(caminhos[-1], "wb") as arquivo:
                arquivo.write(imagem or b"")
            if not imagem_abre(caminhos[-1]):
                return "a capa não é uma imagem que abre"
        temporario = os.path.join(pasta, "abertura.mp4")
        filtro = f"[0:v]{TELA_DA_IMAGEM}[primeiro];" + _capa_do_resto_na_abertura(1, passagem)
        comando = (["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", str(segundos), "-i", caminhos[0],
                    "-loop", "1", "-t", str(segundos), "-i", caminhos[1], "-filter_complex", filtro,
                    "-map", "[foto]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(QUALIDADE_DO_PRONTO),
                    "-pix_fmt", "yuv420p", *ETIQUETA_DAS_CORES, "-movflags", "+faststart", temporario])
        try:
            feito = subprocess.run(comando, capture_output=True, timeout=espera)
        except subprocess.TimeoutExpired:
            return f"o ffmpeg passou de {espera // 60} min"
        except OSError:
            return "o ffmpeg não abriu"
        if feito.returncode != 0 or not os.path.exists(temporario) or not os.path.getsize(temporario):
            return f"o ffmpeg falhou (código {feito.returncode})"
        os.replace(temporario, destino)
    return ""


def juntar(partes, destino, espera=300):
    """
    Grava em destino os vídeos das partes, um depois do outro, no tamanho da 1ª e com o som (sem som quando uma das
    partes não tem). O vídeo de IA de 16 s (P246 1): a original do Flow e a continuação do Estender, quando o Flow
    baixa só a continuação. Devolve "" quando deu certo, ou o motivo fixo de não ter dado (o destino não fica pela
    metade).
    """
    largura, altura = asyncio.run(dimensoes(partes[0], timeout=30)) if partes else (None, None)
    if not largura or not altura:
        return "a 1ª parte não é um vídeo que abre"
    com_audio = all(tem_audio(parte) for parte in partes)
    entradas, filtro = [], ""
    for indice, parte in enumerate(partes):
        entradas += ["-i", parte]
        filtro += (f"[{indice}:v]scale={largura}:{altura}:force_original_aspect_ratio=decrease,"
                   f"pad={largura}:{altura}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={QUADROS_POR_SEGUNDO},"
                   f"format=yuv420p[v{indice}];")
        if com_audio:
            filtro += f"[{indice}:a]aresample=48000[a{indice}];"
    filtro += ("".join(f"[v{indice}]" + (f"[a{indice}]" if com_audio else "") for indice in range(len(partes)))
               + f"concat=n={len(partes)}:v=1:a={1 if com_audio else 0}[v]" + ("[a]" if com_audio else ""))
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino))) as pasta:
        temporario = os.path.join(pasta, "juntos.mp4")
        comando = (["ffmpeg", "-v", "error", "-y", *entradas, "-filter_complex", filtro, "-map", "[v]",
                    *(["-map", "[a]", "-c:a", "aac", "-b:a", "192k"] if com_audio else ["-an"]),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", temporario])
        try:
            feito = subprocess.run(comando, capture_output=True, timeout=espera)
        except subprocess.TimeoutExpired:
            return f"o ffmpeg passou de {espera // 60} min"
        except OSError:
            return "o ffmpeg não abriu"
        if feito.returncode != 0 or not os.path.exists(temporario) or not os.path.getsize(temporario):
            return f"o ffmpeg falhou (código {feito.returncode})"
        os.replace(temporario, destino)
    return ""


# O som que fica mudo num trecho (a marca falada no vídeo de IA, P444 1) desce e sobe numa rampa desta duração, em
# segundos, para a borda não estalar.
RAMPA_DO_MUDO = 0.015


def sem_som_nos_trechos(caminho, trechos, destino, espera=120):
    """
    Grava em destino o vídeo com o som mudo nos trechos [(início, fim)], em segundos, com a rampa curta nas bordas
    (RAMPA_DO_MUDO); a imagem vai igual, sem recodificar. Devolve "" quando deu certo, ou o motivo fixo de não ter
    dado (o destino não fica pela metade).
    """
    trechos = [(max(0.0, float(inicio)), float(fim)) for inicio, fim in trechos or () if float(fim) > float(inicio)]
    if not trechos:
        return "sem trecho para deixar mudo"
    if not os.path.exists(caminho) or not tem_audio(caminho):
        return "o vídeo não tem som"
    # O ganho de cada amostra: 0 dentro de cada trecho, 1 fora, e a rampa na borda (clip de 0 a 1 da distância ao
    # trecho, dividida pela rampa), multiplicado trecho a trecho.
    ganho = "*".join(f"clip(max(({inicio:.3f}-t)/{RAMPA_DO_MUDO},(t-{fim:.3f})/{RAMPA_DO_MUDO}),0,1)"
                     for inicio, fim in trechos)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino))) as pasta:
        temporario = os.path.join(pasta, "mudo.mp4")
        comando = ["ffmpeg", "-v", "error", "-y", "-i", caminho, "-map", "0:v:0?", "-map", "0:a:0",
                   "-c:v", "copy", "-af", f"aeval='val(ch)*{ganho}':c=same", "-c:a", "aac", "-b:a", "192k",
                   "-movflags", "+faststart", temporario]
        try:
            feito = subprocess.run(comando, capture_output=True, timeout=espera)
        except subprocess.TimeoutExpired:
            return f"o ffmpeg passou de {espera // 60} min"
        except OSError:
            return "o ffmpeg não abriu"
        if feito.returncode != 0 or not os.path.exists(temporario) or not os.path.getsize(temporario):
            return f"o ffmpeg falhou (código {feito.returncode})"
        os.replace(temporario, destino)
    return ""


def sem_o_som(caminho, destino, espera=120):
    """Uma cópia do vídeo sem a trilha de som, em destino, com a imagem igual, sem recodificar; False quando não deu."""
    try:
        saida = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", caminho, "-map", "0:v:0", "-c", "copy",
                                "-an", destino], capture_output=True, timeout=espera)
    except (OSError, subprocess.SubprocessError):
        return False
    return saida.returncode == 0 and os.path.exists(destino) and os.path.getsize(destino) > 0


def duracao(caminho, timeout=30):
    """A duração do vídeo em segundos, pelo ffprobe; 0 quando não dá para ler."""
    try:
        saida = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", caminho],
            capture_output=True, text=True, timeout=timeout).stdout.strip()
        return max(0.0, float(saida or 0))
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0.0


def atraso_da_imagem(caminho, timeout=30):
    """Quantos segundos a imagem do arquivo começa depois do som, pelo ffprobe; 0 quando começam juntos ou não dá para ler."""
    try:
        saida = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,start_time", "-of", "csv=p=0", caminho],
                               capture_output=True, text=True, timeout=timeout).stdout
        comecos = dict(linha.split(",")[:2] for linha in reversed(saida.split()) if "," in linha)
        return max(0.0, float(comecos["video"]) - float(comecos["audio"]))
    except (KeyError, OSError, ValueError, subprocess.SubprocessError):
        return 0.0


# O tempo de um vídeo na Shopee Vídeo: no mínimo 3 segundos e no máximo 1 minuto (Central de Ajuda do Afiliado,
# "Principais dúvidas sobre Shopee Video", lida em 22/12/2026). DECISOES.md, Shopee Vídeo.
TEMPO_NA_SHOPEE_VIDEO = (3.0, 60.0)


def cabe_na_shopee_video(caminho, a_mais=0.0):
    """Se o vídeo, com os a_mais segundos que a edição põe, fica no tempo da Shopee Vídeo; o que não dá para medir, passa."""
    segundos = duracao(caminho)
    minimo, maximo = TEMPO_NA_SHOPEE_VIDEO
    return not segundos or minimo <= segundos + a_mais <= maximo


# O Telegram só mede e tira a capa do vídeo de até 10 MB: o maior, mandado sem as medidas, aparece quadrado, com 0
# segundo e sem capa (o clone de 21/12, 10:38). O arquivo um pouco abaixo disso já leva as dele.
GRANDE_PARA_O_TELEGRAM = 9 * 1024 * 1024
LADO_DA_CAPA_DO_ENVIO = 320
# O quadro da capa: logo depois do começo, porque o primeiro pode ser preto.
SEGUNDO_DA_CAPA_DO_ENVIO = 0.5


def capa_do_envio(caminho, timeout=30):
    """O quadro do começo que vira a capa do vídeo no Telegram, em JPEG de até 320 px de lado; b"" sem dar para tirar."""
    lado = LADO_DA_CAPA_DO_ENVIO
    for segundo in (SEGUNDO_DA_CAPA_DO_ENVIO, 0):
        try:
            imagem = subprocess.run(
                ["ffmpeg", "-v", "error", "-ss", str(segundo), "-i", caminho, "-frames:v", "1", "-vf",
                 f"scale={lado}:{lado}:force_original_aspect_ratio=decrease", "-q:v", "5",
                 "-f", "image2pipe", "-c:v", "mjpeg", "-"], capture_output=True, timeout=timeout).stdout
        except (OSError, subprocess.SubprocessError):
            return b""
        if imagem:
            return imagem
    return b""


def medidas_do_envio(caminho):
    """
    O que o Telegram não descobre sozinho no vídeo grande: {"width", "height", "duration", "capa"}, só com o que deu para
    ler. {} no vídeo que ele mesmo mede (até GRANDE_PARA_O_TELEGRAM) e no arquivo que não abre.
    """
    try:
        if os.path.getsize(caminho) <= GRANDE_PARA_O_TELEGRAM:
            return {}
    except OSError:
        return {}
    medidas = {}
    largura, altura = medidas_na_tela(caminho) or (0, 0)
    if largura and altura:
        medidas.update(width=largura, height=altura)
    segundos = round(duracao(caminho))
    if segundos:
        medidas["duration"] = segundos
    capa = capa_do_envio(caminho)
    if capa:
        medidas["capa"] = capa
    return medidas


async def para_o_telegram(caminho):
    """Os parâmetros a mais do send_video (aiogram) para o arquivo aparecer direito: send_video(..., **para_o_telegram)."""
    medidas = await asyncio.to_thread(medidas_do_envio, caminho)
    capa = medidas.pop("capa", b"")
    if capa:
        from aiogram.types import BufferedInputFile
        medidas["thumbnail"] = BufferedInputFile(capa, "capa.jpg")
    return medidas


async def para_o_telethon(caminho):
    """O mesmo do para_o_telegram para o send_file e o send_message das contas (Telethon)."""
    medidas = await asyncio.to_thread(medidas_do_envio, caminho)
    parametros = {"thumb": medidas["capa"]} if medidas.get("capa") else {}
    if medidas.get("width") and medidas.get("duration"):
        from telethon.tl.types import DocumentAttributeVideo
        parametros["attributes"] = [DocumentAttributeVideo(
            duration=medidas["duration"], w=medidas["width"], h=medidas["height"], supports_streaming=True)]
    return parametros


# O movimento é medido em quadros pequenos, em tons de cinza: basta para ver se a imagem
# mexe, e um vídeo de um minuto passa em poucos segundos.
LADO_DO_MOVIMENTO = 64


def movimento(caminho, por_segundo=10, timeout=120):
    """
    Quanto a imagem muda de um quadro para o seguinte, por_segundo vezes por segundo: a
    diferença média entre os dois (0 a 255). Imagem parada fica perto de 0; mão mexendo no
    produto, bem acima. Vídeo que não abre dá [].
    """
    import numpy
    lado = LADO_DO_MOVIMENTO
    try:
        feito = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", caminho, "-vf", f"fps={por_segundo},scale={lado}:{lado},format=gray",
             "-f", "rawvideo", "-"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return []
    if feito.returncode != 0:
        return []
    bruto = numpy.frombuffer(feito.stdout, dtype=numpy.uint8)
    total = len(bruto) // (lado * lado)
    if total < 2:
        return []
    quadros = bruto[:total * lado * lado].reshape(total, lado * lado).astype(numpy.int16)
    return [float(valor) for valor in numpy.abs(numpy.diff(quadros, axis=0)).mean(axis=1)]


def som_por_janela(caminho, janela=0.5, timeout=120):
    """
    O volume do som (dBFS, de -100 a 0) em cada janela de `janela` segundos do vídeo, do
    começo ao fim. Vídeo sem som ou que não abre dá [].
    """
    import numpy
    amostras_por_segundo = 8000
    try:
        feito = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", caminho, "-vn", "-ac", "1", "-ar", str(amostras_por_segundo),
             "-f", "s16le", "-"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return []
    if feito.returncode != 0 or not feito.stdout:
        return []
    som = numpy.frombuffer(feito.stdout[:len(feito.stdout) // 2 * 2], dtype=numpy.int16).astype(numpy.float64)
    por_janela = int(amostras_por_segundo * janela)
    volumes = []
    for inicio in range(0, len(som), por_janela):
        pedaco = som[inicio:inicio + por_janela]
        rms = float(numpy.sqrt(numpy.mean(pedaco ** 2))) if len(pedaco) else 0.0
        volumes.append(max(-100.0, float(20 * numpy.log10(rms / 32768))) if rms > 0 else -100.0)
    return volumes


def volume_nos_trechos(trechos, db, rampa):
    """
    O filtro do ffmpeg que muda o volume em db dentro de cada trecho [(início, fim)], com uma rampa de `rampa` s de cada lado, fora
    dele, e deixa o resto como está: a música que baixa sob cada fala, ou que sobe onde a voz para. "" sem trechos.
    """
    if not trechos:
        return ""
    soma = "+".join(f"min(1\\,max(0\\,min((t-{a - rampa:.2f})/{rampa}\\,({b + rampa:.2f}-t)/{rampa})))" for a, b in trechos)
    return f"volume=eval=frame:volume='pow(10\\,{db}*min(1\\,{soma})/20)'"


# Onde uma voz para: as janelas seguidas em que ela fica PAUSA_ABAIXO dB abaixo da parte alta dela. Vale para o arquivo só da voz: a
# narração, ou a fala que a separação tirou da música, que deixa um resto dela bem baixinho.
JANELA_DA_PAUSA, PAUSA_ABAIXO = 0.05, 26.0


def pausas_da_voz(voz, minimo, comeca, duracao):
    """
    [(início, fim)] de cada pausa de `minimo` s ou mais de uma voz sozinha num arquivo (voz), nos segundos do vídeo de `duracao` s em que
    ele entra no segundo `comeca`: entre as frases, antes da 1ª e depois da última. [] sem dar para medir.
    """
    volumes = som_por_janela(voz, janela=JANELA_DA_PAUSA)
    if not volumes:
        return []
    alta = sorted(volumes)[int(len(volumes) * 0.9)]
    volumes = [-100.0] * round(comeca / JANELA_DA_PAUSA) + volumes
    volumes += [-100.0] * (round(duracao / JANELA_DA_PAUSA) - len(volumes))
    pausas, desde = [], None
    for i, volume in enumerate([*volumes, 0.0]):
        if volume < alta - PAUSA_ABAIXO:
            desde = i if desde is None else desde
        elif desde is not None:
            if (i - desde) * JANELA_DA_PAUSA >= minimo - 1e-6:
                pausas.append((round(desde * JANELA_DA_PAUSA, 2), round(i * JANELA_DA_PAUSA, 2)))
            desde = None
    return pausas


# A música do próprio vídeo na abertura (a foto do começo e a cena da frase): o vídeo começa do zero depois dela, e a música
# que começa baixinha (um fade, o fim da frase de antes) deixava um buraco bem quando a imagem se revela (visto em 24/12/2026).
# O som da abertura sai do trecho dela que emenda na primeira batida, e toca até ela. DECISOES.md, Shopee Vídeo.
TAXA_DA_EMENDA, PASSO_DA_EMENDA = 8000, 0.05
QUEDA_DO_COMECO = 8.0               # dB abaixo do volume dela: isso é o começo baixinho
COMECO_MAIS_LONGO = 2.5             # s: mais que isso não é um começo baixinho, é o vídeo que começa quieto
TRECHO_DA_EMENDA = 2.0              # s da música comparados com o resto dela
SEMELHANCA_DA_EMENDA = 0.35         # de 0 a 1
FOLGA_DA_BATIDA = 0.02              # s em volta de cada batida, onde a volta sem um trecho parecido pode cair


def emenda_da_musica(caminho, antes, timeout=60):
    """
    Onde a abertura de `antes` segundos emenda na música do vídeo: (a primeira batida, em segundos do vídeo, 0 na que já começa
    no volume dela; o segundo da música em que o som da abertura começa, para acabar nessa batida; a semelhança do trecho com o
    começo). Sem um trecho parecido, a música da abertura acaba numa batida ou, na que não tem batida, é a da primeira em diante.
    (0.0, 0.0, 0.0) no vídeo que não dá para medir. O mesmo arquivo é medido uma vez só.
    """
    return medida_uma_vez(f"emenda de {antes:.2f}", caminho, lambda: _achar_a_emenda(caminho, antes, timeout)) or (0.0, 0.0, 0.0)


def _achar_a_emenda(caminho, antes, timeout):
    import numpy
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-i", caminho, "-vn", "-t", "90", "-ac", "1", "-ar", str(TAXA_DA_EMENDA),
                                "-f", "s16le", "-"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if feito.returncode != 0:
        return None
    som = numpy.frombuffer(feito.stdout[:len(feito.stdout) // 2 * 2], dtype=numpy.int16).astype(numpy.float64) / 32768
    passo = int(TAXA_DA_EMENDA * PASSO_DA_EMENDA)
    if len(som) < TAXA_DA_EMENDA * 4:
        return 0.0, 0.0, 0.0
    potencia = (som[:len(som) // passo * passo].reshape(-1, passo) ** 2).mean(axis=1) + 1e-12
    alvo = float(numpy.median(potencia[:int(12 / PASSO_DA_EMENDA)])) * 10 ** (-QUEDA_DO_COMECO / 10)
    batida, meio_segundo = 0.0, int(0.5 / PASSO_DA_EMENDA)
    if potencia[:meio_segundo // 2].mean() < alvo:
        cheios = (k for k in range(1, int(COMECO_MAIS_LONGO / PASSO_DA_EMENDA))
                  if potencia[k] >= alvo and potencia[k:k + meio_segundo].mean() >= alvo)
        batida = next(cheios, 0) * PASSO_DA_EMENDA
    # A correlação do trecho que começa na batida com o resto da música, dividida pela energia dos dois.
    molde = som[int(batida * TAXA_DA_EMENDA):int((batida + TRECHO_DA_EMENDA) * TAXA_DA_EMENDA)]
    primeiro = int((antes + batida) * TAXA_DA_EMENDA)
    if len(som) - len(molde) <= primeiro:
        return batida, batida, 0.0
    tamanho = 1 << int(numpy.ceil(numpy.log2(len(som) + len(molde))))
    cruzada = numpy.fft.irfft(numpy.fft.rfft(som, tamanho) * numpy.conj(numpy.fft.rfft(molde, tamanho)), tamanho)
    soma = numpy.concatenate([[0.0], numpy.cumsum(som ** 2)])
    energia = numpy.sqrt(numpy.maximum(soma[len(molde):] - soma[:-len(molde)], 1e-9)) * max(float(numpy.linalg.norm(molde)), 1e-9)
    parecido = cruzada[:len(energia)] / energia
    onde = primeiro + int(numpy.argmax(parecido[primeiro:]))
    if parecido[onde] >= SEMELHANCA_DA_EMENDA:
        return batida, onde / TAXA_DA_EMENDA - batida - antes, float(parecido[onde])
    # Sem um trecho parecido, a música volta ao começo numa batida, na que mais se parece com ele: fora dela, a volta tropeça.
    entre = (compasso(caminho, timeout) or (0.0, 0.0))[0]
    folga, melhor = int(FOLGA_DA_BATIDA * TAXA_DA_EMENDA), None
    for volta in range(1, int(len(parecido) / TAXA_DA_EMENDA / entre) + 1 if entre else 0):
        lugar = int((batida + volta * entre) * TAXA_DA_EMENDA)
        if lugar - folga < primeiro or lugar + folga >= len(parecido):
            continue
        perto = lugar - folga + int(numpy.argmax(parecido[lugar - folga:lugar + folga]))
        if melhor is None or parecido[perto] > parecido[melhor]:
            melhor = perto
    if melhor is None:
        return batida, batida, float(parecido[onde])
    return batida, melhor / TAXA_DA_EMENDA - batida - antes, float(parecido[melhor])


# O curto que o servidor faz de um vídeo comprido (encurta_video) leva um pedaço da música dele. A abertura dele toca o que vem logo
# antes desse pedaço na música inteira, e nada emenda. {a marca do curto: (o arquivo com a música inteira, o segundo em que ele começa)}
_musicas_inteiras = OrderedDict()


def lembrar_a_musica(video, inteira, segundo):
    """Guarda de onde veio a música do vídeo: do segundo `segundo` do arquivo `inteira` (musica_de_antes)."""
    marca = marca_do_arquivo(video)
    if marca is None:
        return
    with _trava_das_medidas:
        _musicas_inteiras[marca] = (inteira, segundo)
        while len(_musicas_inteiras) > MEDIDAS_GUARDADAS:
            _musicas_inteiras.popitem(last=False)


def musica_de_antes(video):
    """(o arquivo com a música inteira, o segundo dela em que a do vídeo começa); ("", 0.0) sem saber ou sem o arquivo."""
    marca = marca_do_arquivo(video)
    with _trava_das_medidas:
        inteira, segundo = _musicas_inteiras.get(marca, ("", 0.0)) if marca is not None else ("", 0.0)
    return (inteira, segundo) if inteira and os.path.exists(inteira) else ("", 0.0)


# O que o robô pôs por baixo da narração (narracao_shopee_video), a nossa música ou o som do próprio vídeo: a abertura toca a mesma, sem
# separar a voz dela. {a marca do narrado: (o arquivo, o segundo dele em que o vídeo começa, quantos dB ele mudou, se é a nossa)}
_fundos_da_voz = OrderedDict()


def lembrar_o_fundo(video, arquivo, segundo, mudou, nossa):
    """Guarda o que toca por baixo da narração do vídeo (fundo_da_voz)."""
    marca = marca_do_arquivo(video)
    if marca is None:
        return
    with _trava_das_medidas:
        _fundos_da_voz[marca] = (arquivo, segundo, mudou, nossa)
        while len(_fundos_da_voz) > MEDIDAS_GUARDADAS:
            _fundos_da_voz.popitem(last=False)


def fundo_da_voz(video):
    """
    (o arquivo, o segundo dele em que o vídeo começa, quantos dB ele mudou ao entrar, se é a nossa música) do que toca por baixo da
    narração do vídeo; None no vídeo que não foi narrado aqui ou sem o arquivo.
    """
    marca = marca_do_arquivo(video)
    with _trava_das_medidas:
        fundo = _fundos_da_voz.get(marca) if marca is not None else None
    return fundo if fundo and os.path.exists(fundo[0]) else None


# A música acaba no vídeo ou foi cortada nele? A que acaba já vem baixando antes do fim; a cortada está no volume dela, ou some num
# instante. O Rafael percebeu o corte no fim dos exemplos do encurtador (27/12/2026): DECISOES.md, Shopee Vídeo.
PASSO_DO_FIM, FIM_OUVIDO, QUEDA_DO_FIM = 0.05, 30.0, 5.0        # s de cada medida; dB abaixo do volume dela que ainda se ouvem; e a queda
ANTES_DO_FIM_DELA = (0.8, 0.4)          # s antes do fim em que a que acaba sozinha já caiu


def fim_da_musica(caminho, timeout=60):
    """
    O segundo do vídeo em que a música acaba sozinha, baixando até sumir; 0.0 na que foi cortada, no vídeo sem som ou sem dar para
    medir. O mesmo arquivo é medido uma vez só.
    """
    return medida_uma_vez("fim da música", caminho, lambda: _achar_o_fim_da_musica(caminho, timeout)) or 0.0


def _achar_o_fim_da_musica(caminho, timeout):
    import numpy
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-i", caminho, "-vn", "-ac", "1", "-ar", str(TAXA_DA_EMENDA), "-f", "s16le",
                                "-"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    som = numpy.frombuffer(feito.stdout[:len(feito.stdout) // 2 * 2], dtype=numpy.int16).astype(numpy.float64) / 32768
    passo = int(TAXA_DA_EMENDA * PASSO_DO_FIM)
    if feito.returncode != 0:
        return None
    if len(som) < TAXA_DA_EMENDA * 6:
        return 0.0
    volume = 10 * numpy.log10((som[:len(som) // passo * passo].reshape(-1, passo) ** 2).mean(axis=1) + 1e-12)
    # O volume dela perto do fim, sem o silêncio que sobra depois: a música mais baixa no fim não é a que está acabando.
    ouvidos = numpy.flatnonzero(volume > numpy.median(volume) - FIM_OUVIDO)
    if not len(ouvidos):
        return 0.0
    cheio = float(numpy.median(volume[max(0, ouvidos[-1] - int(8 / PASSO_DO_FIM)):ouvidos[-1] + 1]))
    ultimo = int(numpy.flatnonzero(volume > cheio - FIM_OUVIDO)[-1])
    antes = volume[ultimo + 1 - int(ANTES_DO_FIM_DELA[0] / PASSO_DO_FIM):ultimo + 1 - int(ANTES_DO_FIM_DELA[1] / PASSO_DO_FIM)]
    if not len(antes) or float(antes.mean()) > cheio - QUEDA_DO_FIM:
        return 0.0
    return round((ultimo + 1) * PASSO_DO_FIM, 2)


# Música ou só barulho? A música tem batida (a energia que sobe sempre no mesmo passo) ou notas (os picos do som que ficam no
# mesmo lugar). Medido em 25/12/2026 em 90 sons: as nossas 11, os vídeos da fonte, inteiros e sem a voz, misturas de voz e música
# e barulhos simulados. Sem música, a batida vai até 0,17 e as notas até 0,8; só o motor, que tem notas e não tem batida, engana.
BATIDA_DE_MUSICA, NOTAS_DE_MUSICA = 0.24, 1.3
TAXA_DA_BATIDA, JANELA_DA_BATIDA, PASSO_DA_BATIDA = 11025, 1024, 256        # amostras por segundo, e as da conta
ENTRE_AS_BATIDAS, QUADROS_DE_UMA_NOTA = (0.28, 1.2), 8                      # s; 8 quadros são uns 0,25 s


def batida_e_notas(caminho, timeout=60):
    """(quanto a batida se repete, de 0 a 1; quantas notas duram, em média) do som do arquivo; (0.0, 0.0) sem dar para medir."""
    return medida_uma_vez("batida e notas", caminho, lambda: _medir_a_batida(caminho, timeout)) or (0.0, 0.0)


def tem_batida(caminho):
    """O som do arquivo tem a batida de uma música? A que não tem pode ser uma música calma ou só barulho."""
    return batida_e_notas(caminho)[0] >= BATIDA_DE_MUSICA


def soa_como_musica(caminho):
    """O som do arquivo tem batida ou notas de música? O barulho da cena e a voz sozinha não têm."""
    return tem_batida(caminho) or batida_e_notas(caminho)[1] >= NOTAS_DE_MUSICA


def so_barulho(caminho):
    """O som do arquivo foi medido, e não tem batida nem notas de música? False também quando não deu para medir."""
    medida = medida_uma_vez("batida e notas", caminho, lambda: _medir_a_batida(caminho, 60))
    return medida is not None and medida[0] < BATIDA_DE_MUSICA and medida[1] < NOTAS_DE_MUSICA


def compasso(caminho, timeout=60):
    """
    (o tempo entre as batidas da música, o tempo da primeira), em segundos, contados do começo do som; None no som sem batida
    (tem_batida) ou sem dar para medir. O mesmo arquivo é medido uma vez só.
    """
    if not tem_batida(caminho):
        return None
    return medida_uma_vez("compasso", caminho, lambda: _medir_o_compasso(caminho, timeout)) or None


def _medir_o_compasso(caminho, timeout):
    """O passo que mais se repete na subida do som, perto de 120 batidas por minuto no empate, e o começo que cai em mais subidas."""
    import numpy
    subida = _subida_do_som(caminho, timeout, 60)
    if subida is None:
        return None
    por_segundo = TAXA_DA_BATIDA / PASSO_DA_BATIDA
    # A média de 1 s em volta sai: fica só o que se destaca, e não o refrão mais cheio que a estrofe.
    subida = subida - numpy.convolve(subida, numpy.ones(int(por_segundo)) / int(por_segundo), "same")
    repete = numpy.correlate(subida, subida, "full")[len(subida) - 1:]
    passos = numpy.arange(int(ENTRE_AS_BATIDAS[0] * por_segundo), int(ENTRE_AS_BATIDAS[1] * por_segundo))
    if len(repete) <= passos[-1] + 1:
        return None
    passo = int(passos[numpy.argmax(repete[passos] * (1 - 0.15 * numpy.abs(numpy.log2(passos / por_segundo / 0.5))))])
    # O pico entre dois quadros da conta: sem isso, a batida anda até meio quadro por compasso e sai do lugar no fim do vídeo.
    a, b, c = (float(repete[passo + k]) for k in (-1, 0, 1))
    entre = (passo + (0.5 * (a - c) / (a - 2 * b + c) if a - 2 * b + c else 0.0)) / por_segundo
    tempos = numpy.arange(len(subida)) / por_segundo
    comecos = numpy.linspace(0, entre, 48, endpoint=False)
    primeira = max(comecos, key=lambda comeco: numpy.interp(numpy.arange(comeco, tempos[-1], entre), tempos, subida).mean())
    # Cada quadro da conta olha JANELA_DA_BATIDA amostras: a batida está no meio dele.
    return round(float(entre), 4), round(float(primeira) + JANELA_DA_BATIDA / 2 / TAXA_DA_BATIDA, 3)


def _espectro_do_som(caminho, timeout, segundos):
    """O espectro do som, quadro a quadro (JANELA_DA_BATIDA, PASSO_DA_BATIDA), num volume só; None sem som ou curto demais."""
    import numpy
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-i", caminho, "-vn", "-t", str(segundos), "-ac", "1", "-ar", str(TAXA_DA_BATIDA),
                                "-f", "s16le", "-"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    som = numpy.frombuffer(feito.stdout[:len(feito.stdout) // 2 * 2], dtype=numpy.int16).astype(numpy.float64)
    if feito.returncode != 0 or len(som) < TAXA_DA_BATIDA * 4:
        return None
    volume = float(numpy.sqrt((som ** 2).mean()))
    if volume < 1.0:
        return numpy.zeros((0, 0))
    som *= 0.1 / volume
    janela, passo = JANELA_DA_BATIDA, PASSO_DA_BATIDA
    quadros = numpy.stack([som[i:i + janela] for i in range(0, len(som) - janela, passo)]) * numpy.hanning(janela)
    return numpy.abs(numpy.fft.rfft(quadros, axis=1))


def _subida_do_som(caminho, timeout, segundos):
    """Quanto o som sobe de um quadro para o seguinte, em todas as frequências somadas; None sem som."""
    import numpy
    espectro = _espectro_do_som(caminho, timeout, segundos)
    if espectro is None or not espectro.size:
        return None
    return numpy.maximum(0.0, numpy.diff(numpy.log1p(1000 * espectro), axis=0)).sum(axis=1)


def _medir_a_batida(caminho, timeout):
    import numpy
    espectro = _espectro_do_som(caminho, timeout, 30)
    if espectro is None:
        return None
    if not espectro.size:
        return 0.0, 0.0
    sobe = numpy.maximum(0.0, numpy.diff(numpy.log1p(1000 * espectro), axis=0)).sum(axis=1)
    sobe -= sobe.mean()
    repete = numpy.correlate(sobe, sobe, "full")[len(sobe) - 1:]
    de, ate = (int(segundos * TAXA_DA_BATIDA / PASSO_DA_BATIDA) for segundos in ENTRE_AS_BATIDAS)
    # Uma nota é um pico do espectro, a menos de 20 dB do mais alto, no mesmo lugar por QUADROS_DE_UMA_NOTA seguidos.
    meio = espectro[:, 1:-1]
    pico = ((meio > espectro[:, :-2]) & (meio > espectro[:, 2:])
            & (meio > 0.1 * espectro.max(axis=1, keepdims=True)))
    ficam = numpy.logical_and.reduce([pico[k:len(pico) - QUADROS_DE_UMA_NOTA + 1 + k] for k in range(QUADROS_DE_UMA_NOTA)])
    return float(repete[de:ate].max() / max(float(repete[0]), 1e-9)), float(ficam.sum(axis=1).mean())


# O que já foi medido de cada arquivo (o volume do som, as trocas de cena), enquanto ele não muda: a música, a narração e a
# montagem perguntam pelo mesmo vídeo, e o vídeo pedido na hora não espera a mesma conta duas vezes (P447 1). Só as últimas
# MEDIDAS_GUARDADAS, e só a que deu certo.
MEDIDAS_GUARDADAS = 24
_medidas = OrderedDict()
_travas_dos_arquivos = {}
_trava_das_medidas = threading.Lock()


@contextlib.contextmanager
def _um_por_vez(chave):
    """Quem pede a mesma medida do mesmo arquivo ao mesmo tempo espera a de quem chegou antes, em vez de medir de novo."""
    with _trava_das_medidas:
        trava, quantos = _travas_dos_arquivos.get(chave, (None, 0))
        trava = trava or threading.Lock()
        _travas_dos_arquivos[chave] = (trava, quantos + 1)
    try:
        with trava:
            yield
    finally:
        with _trava_das_medidas:
            trava, quantos = _travas_dos_arquivos[chave]
            if quantos > 1:
                _travas_dos_arquivos[chave] = (trava, quantos - 1)
            else:
                del _travas_dos_arquivos[chave]


def medida_uma_vez(nome, caminho, medir):
    """O que medir() diz do arquivo, guardado enquanto ele não muda (marca_do_arquivo); o None é medido de novo."""
    marca = marca_do_arquivo(caminho)
    if marca is None:
        return medir()
    chave = (nome, marca)
    with _um_por_vez(chave):
        with _trava_das_medidas:
            if chave in _medidas:
                _medidas.move_to_end(chave)
                return _medidas[chave]
        medida = medir()
        if medida is not None:
            with _trava_das_medidas:
                _medidas[chave] = medida
                while len(_medidas) > MEDIDAS_GUARDADAS:
                    _medidas.popitem(last=False)
        return medida


def volume_do_som(caminho, timeout=120):
    """
    O volume do som do vídeo em LUFS (a medida das redes, EBU R128, do começo ao fim), pelo loudnorm do
    ffmpeg; None sem a trilha de áudio, no silêncio ou quando não dá para medir (P222 1). O mesmo arquivo, sem mudar, é
    medido uma vez só.
    """
    return medida_uma_vez("volume", caminho, lambda: _medir_o_volume(caminho, timeout))


def _medir_o_volume(caminho, timeout):
    try:
        feito = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", caminho, "-vn", "-af",
                                "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if feito.returncode != 0:
        return None
    erro = getattr(feito, "stderr", b"") or b""
    blocos = re.findall(r"\{[^{}]*\}", erro.decode("utf-8", "replace") if isinstance(erro, bytes) else str(erro))
    try:
        medido = float(json.loads(blocos[-1]).get("input_i")) if blocos else None
    except (ValueError, TypeError, AttributeError):
        return None
    return medido if medido is not None and math.isfinite(medido) else None


# O vídeo parado para carregar grava o silêncio do aparelho (-91 dB); a pausa de quem fala ainda tem o barulho do lugar.
NIVEL_SEM_SOM_DB = -85


def trechos_sem_som(caminho, minimo=10, timeout=900):
    """
    [(início, fim)], em segundos, dos trechos do vídeo sem som nenhum (abaixo de NIVEL_SEM_SOM_DB) por minimo segundos ou mais, na
    ordem; [] sem nenhum. None quando não dá para medir. O trecho que vai até o fim do arquivo vem com o fim None.
    """
    try:
        feito = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", caminho, "-vn", "-af",
                                f"silencedetect=noise={NIVEL_SEM_SOM_DB}dB:d={minimo}", "-f", "null", "-"],
                               capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if feito.returncode != 0:
        return None
    erro = getattr(feito, "stderr", b"") or b""
    erro = erro.decode("utf-8", "replace") if isinstance(erro, bytes) else str(erro)
    trechos = []
    for qual, segundos in re.findall(r"silence_(start|end): (-?[\d.]+)", erro):
        if qual == "start":
            trechos.append((max(0.0, float(segundos)), None))
        elif trechos and trechos[-1][1] is None:
            trechos[-1] = (trechos[-1][0], float(segundos))
    return trechos


# A nota do ffmpeg para quanto a imagem mudou de um quadro ao outro (0 a 1): o corte seco passa de 0,3; a passagem rápida de uma
# cena a outra fica perto de 0,2, e a câmera que anda, abaixo disso.
MENOR_TROCA, TROCA_JUNTA_S = 0.18, 0.25


def cortes(caminho, limiar=0.30, timeout=120):
    """
    Os segundos em que o próprio vídeo troca de cena, com a nota da mudança acima do limiar, na ordem: das trocas a menos de
    TROCA_JUNTA_S uma da outra, a mais forte. [] sem nenhuma ou quando ele não abre. O mesmo arquivo é medido uma vez só.
    """
    notas = medida_uma_vez("trocas de cena", caminho, lambda: _notas_das_trocas(caminho, timeout)) or ()
    juntas = []
    for t, nota in notas:
        if nota <= limiar:
            continue
        if juntas and t - juntas[-1][0] <= TROCA_JUNTA_S:
            juntas[-1] = max(juntas[-1], (t, nota), key=lambda troca: troca[1])
        else:
            juntas.append((t, nota))
    return [t for t, _nota in juntas]


def _notas_das_trocas(caminho, timeout):
    try:
        saida = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", caminho, "-an", "-vf",
                                f"scale=160:-2,select='gt(scene,{MENOR_TROCA})',metadata=print:key=lavfi.scene_score",
                                "-f", "null", "-"], capture_output=True, text=True, timeout=timeout).stderr
    except (OSError, subprocess.SubprocessError):
        return None
    return [(round(float(t), 2), float(nota))
            for t, nota in re.findall(r"pts_time:([\d.]+)[^\n]*\n[^\n]*lavfi\.scene_score=([\d.]+)", saida or "")]


# A passagem de uma cena para outra vista em quadros pequenos: o corte seco entre duas cenas parecidas (o mesmo produto, no mesmo
# lugar, noutra cor), que a nota do ffmpeg deixa passar, e a mistura das duas imagens (o "dissolver" dos editores), que ela nem
# mede. Na mistura, o quadro do meio é uma média do de antes com o de depois; na câmera que anda, não é.
QUADROS_DA_PASSAGEM, TELA_DA_PASSAGEM = 15, (36, 64)
LADO_DA_MISTURA = 5                 # quadros entre o do meio e o de antes, e entre ele e o de depois
MUDOU_NA_MISTURA = 30               # a diferença média entre o de antes e o de depois (0 a 255)
MISTURA, MISTURA_CERTA = 0.46, 0.36  # o que sobra fora da média, em parte dessa diferença: a mistura inteira e o meio dela
CORTE_SECO = (14, 3.2)              # quanto um quadro muda do anterior: a diferença média e quantas vezes a dos vizinhos


def passagens(caminho, timeout=120):
    """
    [(início, fim)] de cada troca de cena do próprio vídeo, em segundos, na ordem: o corte seco começa e acaba no mesmo instante, e a
    mistura vai do primeiro ao último quadro com as duas imagens. [] sem nenhuma ou quando ele não abre. O mesmo arquivo é medido uma
    vez só.
    """
    return list(medida_uma_vez("passagens de cena", caminho, lambda: _medir_as_passagens(caminho, timeout)) or ())


def _medir_as_passagens(caminho, timeout):
    import numpy
    largura, altura = TELA_DA_PASSAGEM
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-i", caminho, "-vf", f"fps={QUADROS_DA_PASSAGEM},scale={largura}:{altura}",
                                "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    cada = largura * altura * 3
    total = len(feito.stdout) // cada
    if feito.returncode != 0 or total <= 2 * LADO_DA_MISTURA:
        return None if feito.returncode != 0 else []
    quadros = numpy.frombuffer(feito.stdout[:total * cada], dtype=numpy.uint8).reshape(total, cada).astype(numpy.float32)
    mudou = numpy.concatenate(([0.0], numpy.abs(numpy.diff(quadros, axis=0)).mean(axis=1)))
    lado = LADO_DA_MISTURA
    secos = [i for i in range(1, total)
             if mudou[i] > CORTE_SECO[0] and mudou[i] > CORTE_SECO[1] * max(float(numpy.median(mudou[max(0, i - lado):i + lado + 1])), 1.0)]
    misturados = []                 # [quadro, sobra], os seguidos juntos
    for i in range(lado, total - lado):
        if any(abs(i - seco) <= lado for seco in secos):
            continue
        antes, depois = quadros[i - lado], quadros[i + lado]
        passo = depois - antes
        diferenca = float(numpy.abs(passo).mean())
        if diferenca < MUDOU_NA_MISTURA:
            continue
        parte = float((quadros[i] - antes) @ passo) / float(passo @ passo)
        sobra = float(numpy.abs(quadros[i] - antes - parte * passo).mean()) / diferenca
        if 0.15 <= parte <= 0.88 and sobra <= MISTURA:
            if misturados and i - misturados[-1][-1][0] <= 2:
                misturados[-1].append((i, sobra))
            else:
                misturados.append([(i, sobra)])
    achadas = [(i, i) for i in secos] + [(grupo[0][0], grupo[-1][0]) for grupo in misturados
                                         if len(grupo) > 1 and min(sobra for _i, sobra in grupo) <= MISTURA_CERTA]
    juntas = []
    for inicio, fim in sorted(achadas):
        if juntas and inicio - juntas[-1][1] <= 2:
            juntas[-1] = (juntas[-1][0], max(fim, juntas[-1][1]))
        else:
            juntas.append((inicio, fim))
    return [(round(inicio / QUADROS_DA_PASSAGEM, 2), round(fim / QUADROS_DA_PASSAGEM, 2)) for inicio, fim in juntas]


def trocas_de_cena(caminho, limiar=0.30):
    """
    [(início, fim)] de cada troca de cena do próprio vídeo, em segundos, na ordem: as da nota do ffmpeg acima do limiar (cortes) e as
    medidas nos quadros pequenos (passagens), as que se encostam juntas. Nos 34 vídeos da fonte medidos em 27/12/2026, a nota sozinha
    deixava passar 32 trocas.
    """
    juntas = []
    for inicio, fim in sorted([(t, t) for t in cortes(caminho, limiar)] + passagens(caminho)):
        if juntas and inicio - juntas[-1][1] <= TROCA_JUNTA_S:
            juntas[-1] = (juntas[-1][0], max(fim, juntas[-1][1]))
        else:
            juntas.append((inicio, fim))
    return juntas


# A marca que a ferramenta de IA grava dentro do vídeo que ela faz: a credencial C2PA, com o tipo da origem (Veo, Flow, Gemini,
# Sora), e o rótulo AIGC das ferramentas da China. Ela não erra, mas some quando o vídeo passa por um editor ou é mandado pelo
# celular: em 23/12/2026, 4 dos 122 vídeos da fila a tinham, e num deles a IA que olha a imagem disse "filmado, com certeza".
CREDENCIAL_DE_IA = (b"c2pa", b"rainedAlgorithmicMedia")
ROTULO_AIGC = (b"AIGC", b"ContentProducer")
# O nosso comercial, com a cena feita por computador em volta da foto do anúncio (comercial_da_foto): também pede o Rótulo de IA.
DO_COMERCIAL = "comercial feito com a foto do anuncio"


def marca_de_ia(caminho):
    """O arquivo do vídeo traz a marca da ferramenta de IA que o fez? Sem o arquivo, não."""
    try:
        with open(caminho, "rb") as arquivo:
            dados = arquivo.read()
    except OSError:
        return False
    return any(all(parte in dados for parte in marca) for marca in (CREDENCIAL_DE_IA, ROTULO_AIGC, (DO_COMERCIAL.encode(),)))


# A ferramenta de IA faz o vídeo a 24 quadros por segundo, e o celular grava a 30. O editor por onde ele passa o põe numa linha de 30: ou
# sem repetir nada, e a média continua 24, ou com um quadro repetido a cada cinco (com um quadro a menos depois disso, a seis e a quatro).
# O de outra câmera repete noutro passo, como o de 25, a cada seis. Medido em 01/01/2027 nos vídeos do servidor, olhados um a um: dos 36
# que nasceram a 24, 34 eram de IA, um, de um vestido no espelho, deixa dúvida, e um, de uma máscara de cabelo, foi filmado e montado por
# gente, com três cenas de menos de meio segundo; dos mais de 70 a 30, nenhum entrou.
RITMO_DE_24, REPETE_A_CADA = (23.4, 24.6), 5
# O quadro repetido muda até esta parte do que mudam os dois vizinhos, que precisam se mexer. Com pelo menos tantos repetidos, esta parte
# deles tem de cair a um múltiplo de cinco quadros do seguinte ou do outro depois dele: nos de IA foram 97% ou mais, e, nos filmados, até 23%.
QUADRO_REPETIDO, VIZINHO_SE_MEXE, REPETIDOS_NO_MINIMO, PARTE_NO_PASSO = 0.25, 0.3, 8, 0.9
SEGUNDOS_DO_RITMO = 30
# A IA segura cada cena; quem monta um anúncio filmado corta mais depressa. Nos outros 35 vídeos desse ritmo, nenhum tinha duas cenas assim.
CENA_RAPIDA, CENAS_RAPIDAS = 0.6, 2


def no_ritmo_da_ia(caminho):
    """O vídeo nasceu a 24 quadros por segundo e sem cortes rápidos, como os que uma IA faz? Sem a medida, não."""
    return nasceu_a_24(caminho) and _cenas_rapidas(caminho) < CENAS_RAPIDAS


def _cenas_rapidas(caminho):
    """Quantas cenas do vídeo duram menos que CENA_RAPIDA."""
    trocas = trocas_de_cena(caminho)
    comecos, fins = [0.0] + [fim for _inicio, fim in trocas], [inicio for inicio, _fim in trocas] + [duracao(caminho)]
    return sum(fim - comeco < CENA_RAPIDA for comeco, fim in zip(comecos, fins))


def nasceu_a_24(caminho, timeout=90):
    """O vídeo nasceu a 24 quadros por segundo? Sem a medida, não. O mesmo arquivo é medido uma vez só."""
    return medida_uma_vez("ritmo de 24", caminho, lambda: _ritmo_de_24(caminho, timeout)) is True


def _ritmo_de_24(caminho, timeout):
    import numpy
    try:
        ritmo = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate", "-of",
                                "csv=p=0", caminho], capture_output=True, text=True, timeout=timeout).stdout
        cima, baixo = ritmo.strip().strip(",").split("/")
        if RITMO_DE_24[0] <= int(cima) / int(baixo) <= RITMO_DE_24[1]:
            return True
        feito = subprocess.run(["ffmpeg", "-v", "error", "-t", str(SEGUNDOS_DO_RITMO), "-i", caminho, "-an", "-fps_mode", "passthrough",
                                "-vf", "scale=72:128:flags=area,format=gray", "-f", "rawvideo", "-"], capture_output=True, timeout=timeout)
    except (OSError, ValueError, ZeroDivisionError, subprocess.SubprocessError):
        return None
    quadros = numpy.frombuffer(feito.stdout[:len(feito.stdout) // (72 * 128) * 72 * 128], numpy.uint8).reshape(-1, 72 * 128)
    if len(quadros) < 4:
        return False
    return _repete_como_24(numpy.abs(numpy.diff(quadros.astype(numpy.int16), axis=0)).mean(axis=1))


def _repete_como_24(muda):
    """Os quadros repetidos no meio do movimento vêm a cada cinco? muda: o quanto cada quadro é diferente do anterior."""
    import numpy
    vizinhos = numpy.minimum(muda[:-2], muda[2:])
    onde = numpy.flatnonzero((muda[1:-1] <= QUADRO_REPETIDO * vizinhos) & (vizinhos >= VIZINHO_SE_MEXE))
    if len(onde) < REPETIDOS_NO_MINIMO:
        return False
    no_passo = [any((seguinte - este) % REPETE_A_CADA == 0 for seguinte in onde[lugar + 1:lugar + 3]) for lugar, este in enumerate(onde[:-1])]
    return sum(no_passo) / len(no_passo) >= PARTE_NO_PASSO


def com_a_marca_do_comercial(origem, destino):
    """O vídeo de origem em destino, sem refazer, com a marca do nosso comercial gravada nele (marca_de_ia). True quando saiu."""
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", origem, "-map", "0", "-c", "copy", "-metadata",
                                f"comment={DO_COMERCIAL}", "-movflags", "+faststart", destino], capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return False
    return not feito.returncode and os.path.exists(destino)


# Abaixo disto do começo ao fim, o vídeo é mudo: o silêncio digital fica em -100 e o chiado
# mais baixo de uma gravação, perto de -60; fala e música passam de -40.
VOLUME_DO_MUDO = -60.0


def mudo(caminho, timeout=120):
    """
    True quando o vídeo não tem som que se ouça: sem a trilha de áudio, ou com ela abaixo de
    VOLUME_DO_MUDO do começo ao fim. Arquivo que não existe não é mudo.
    """
    if not os.path.exists(caminho):
        return False
    if not tem_audio(caminho):
        return True
    volumes = medida_uma_vez("janelas", caminho, lambda: som_por_janela(caminho, timeout=timeout) or None)
    return bool(volumes) and max(volumes) <= VOLUME_DO_MUDO


# O tempo de cada palavra falada no vídeo vem do reconhecimento de voz (faster-whisper, em CPU), pelo
# próprio som: as legendas da fala seguem o áudio, não o tempo que a IA estima vendo o vídeo (no vídeo
# do Rafael das 19:29 de 02/11, o tempo da IA adiantou as legendas até 2 s da fala). O modelo vem do
# huggingface.co na primeira vez e fica no cache do servidor.
MODELO_DA_FALA = "small"
MODELO_DA_FALA_LIMPA = "base"           # a voz de IA nossa, sem barulho por cima, com o texto já sabido (narracao_shopee_video)
# A fala ouvida de cada arquivo fica guardada enquanto ele não muda (o caminho, o tamanho, a hora da última mudança e
# o inode): a narração, a separação da voz e a edição perguntam pelo mesmo vídeo, e cada vez do reconhecimento de voz
# leva segundos de CPU. Só as últimas FALAS_GUARDADAS, e só o que foi ouvido (o None tenta de novo na vez seguinte).
FALAS_GUARDADAS = 8
_falas_ouvidas = OrderedDict()
_trava_das_falas = threading.Lock()


def marca_do_arquivo(caminho):
    """O que muda quando o arquivo muda: (caminho real, tamanho, hora da última mudança, inode); None sem ele."""
    try:
        estado = os.stat(caminho)
    except OSError:
        return None
    return os.path.realpath(caminho), estado.st_size, estado.st_mtime_ns, estado.st_ino


def palavras_faladas(caminho, modelo=MODELO_DA_FALA):
    """
    [(início, fim, palavra)] da fala em português do vídeo, em segundos desde o começo dele, na ordem;
    [] sem fala. None quando não dá para ouvir (sem o reconhecimento de voz instalado, sem o modelo,
    vídeo que não abre): quem chama fica com o tempo que tinha. O mesmo arquivo, sem mudar, é ouvido uma
    vez só (_falas_ouvidas), pelo modelo de quem perguntou primeiro.
    """
    if not os.path.exists(caminho):
        return None
    marca = marca_do_arquivo(caminho)
    with _um_por_vez(("fala", marca)):
        with _trava_das_falas:
            if marca is not None and marca in _falas_ouvidas:
                _falas_ouvidas.move_to_end(marca)
                return list(_falas_ouvidas[marca])
        palavras = _ouvir_as_palavras(caminho, modelo)
        if palavras is not None and marca is not None:
            with _trava_das_falas:
                _falas_ouvidas[marca] = tuple(palavras)
                _falas_ouvidas.move_to_end(marca)
                while len(_falas_ouvidas) > FALAS_GUARDADAS:
                    _falas_ouvidas.popitem(last=False)
        return palavras


# O reconhecimento de voz começa a palavra de depois de uma pausa no fim da palavra anterior: na amostra de 24/12/2026, o "A" de
# "A sujeira sai fácil" ficou 1,8 s sozinho na tela. A que dura mais do que se leva para dizê-la começa mais perto do fim dela.
MAIS_LONGA_S, MAIS_LONGA_POR_LETRA_S = 0.5, 0.1


def _sem_a_pausa(inicio, fim, palavra):
    return max(inicio, fim - MAIS_LONGA_S - MAIS_LONGA_POR_LETRA_S * len(palavra)), fim, palavra


def _ouvir_as_palavras(caminho, modelo):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    try:
        ouvinte = WhisperModel(modelo, device="cpu", compute_type="int8")
        trechos, _info = ouvinte.transcribe(caminho, language="pt", vad_filter=True, word_timestamps=True)
        return [_sem_a_pausa(float(palavra.start), float(palavra.end), palavra.word.strip())
                for trecho in trechos for palavra in (trecho.words or []) if palavra.word.strip()]
    except Exception as e:
        logger.warning(f"⚠️ [Vídeos] O reconhecimento de voz não ouviu o vídeo: {type(e).__name__}")
        return None


# O reconhecimento de voz às vezes pula janelas inteiras de 30 s com alguém falando: na aula 9:12 (01/01/2027) ficaram 60 s sem
# nenhuma palavra, e a legenda da própria aula mostrava a fala. O vão grande entre duas falas é ouvido de novo, sozinho, uma vez.
VAO_DA_FALA_S = 20


def _so_as_falas(trechos, desde=0.0):
    """[(início, fim, texto)] dos trechos do reconhecimento de voz que têm texto, com os segundos contados a partir de desde."""
    return [(desde + float(trecho.start), desde + float(trecho.end), trecho.text.strip()) for trecho in trechos if trecho.text.strip()]


def _vaos_da_fala(ouvidos, segundos):
    """[(de, até)] dos vãos de VAO_DA_FALA_S ou mais sem fala nenhuma, do começo ao fim do arquivo (segundos é a duração dele)."""
    vaos, ate_aqui = [], 0.0
    for inicio, fim, _texto in [*ouvidos, (segundos, segundos, "")]:
        if inicio - ate_aqui >= VAO_DA_FALA_S:
            vaos.append((ate_aqui, inicio))
        ate_aqui = max(ate_aqui, fim)
    return vaos


def _ouvir_o_vao(modelo, caminho, de, ate):
    """As falas do pedaço de de a ate, ouvido sozinho, como em _so_as_falas; [] sem nenhuma ou quando não dá para ouvir."""
    with tempfile.TemporaryDirectory() as pasta:
        pedaco = os.path.join(pasta, "vao.wav")
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{de:.2f}", "-t", f"{ate - de:.2f}", "-i", caminho, "-vn",
                            "-ac", "1", "-ar", "16000", pedaco], capture_output=True, timeout=300, check=True)
            trechos, _info = modelo.transcribe(pedaco, language="pt", vad_filter=True, condition_on_previous_text=False)
            return _so_as_falas(trechos, de)
        except Exception as e:
            logger.warning(f"⚠️ [Vídeos] O vão da fala não foi ouvido de novo: {type(e).__name__}")
            return []


def fala_em_trechos(caminho):
    """
    [(início, texto)] da fala em português do vídeo, trecho por trecho, em segundos desde o começo dele, na
    ordem; [] sem fala. None quando não dá para ouvir, como em palavras_faladas. É a fala inteira para o
    Claude ler (as aulas gravadas pelo celular do robô, cursos_robo); o vão grande entre duas falas é ouvido de novo.
    """
    if not os.path.exists(caminho):
        return None
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return None
    try:
        modelo = WhisperModel(MODELO_DA_FALA, device="cpu", compute_type="int8")
        trechos, _info = modelo.transcribe(caminho, language="pt", vad_filter=True)
        ouvidos = _so_as_falas(trechos)
    except Exception as e:
        logger.warning(f"⚠️ [Vídeos] O reconhecimento de voz não ouviu o vídeo: {type(e).__name__}")
        return None
    for de, ate in (_vaos_da_fala(ouvidos, duracao(caminho)) if ouvidos else []):
        ouvidos += _ouvir_o_vao(modelo, caminho, de, ate)
    return [(inicio, texto) for inicio, _fim, texto in sorted(ouvidos)]


def folhas_de_quadros(caminho, pasta, maximo=40, largura=360, por_folha=5, timeout=900):
    """
    Folhas de quadros do vídeo para o Claude ver por inteiro (folha_01.jpg...), a receita do
    .claude/scripts/ver_video.sh: até maximo quadros espalhados do começo ao fim (um a cada 2 s, no
    mínimo), por_folha lado a lado em cada folha, cada um com essa largura. Devolve quantas folhas
    saíram; vídeo que não abre dá 0, sem erro.
    """
    segundos = duracao(caminho)
    if segundos <= 0:
        return 0
    intervalo = max(2, math.ceil(segundos / maximo))
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", caminho, "-vf",
                        f"fps=1/{intervalo},scale={largura}:-2,tile={por_folha}x1:padding=4",
                        os.path.join(pasta, "folha_%02d.jpg")], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return 0
    return len([nome for nome in os.listdir(pasta) if re.fullmatch(r"folha_\d+\.jpg", nome)])


def folha_de_quadros(caminho, destino, quantos=6, largura=200, timeout=120):
    """
    Uma folha só (destino, JPG) com quantos quadros do vídeo lado a lado, espalhados do começo ao fim, para o Claude ver
    as amostras. True quando ela saiu; vídeo que não abre dá False, sem erro.
    """
    segundos = duracao(caminho)
    if segundos <= 0:
        return False
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", caminho, "-vf",
                        f"fps={quantos / max(segundos, 1):.4f},scale={largura}:-2,tile={quantos}x1", "-frames:v", "1",
                        destino], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return False
    return os.path.exists(destino)


def folhas_do_video_inteiro(caminho, prefixo, por_segundo=2, largura=236, colunas=10, linhas=4, timeout=120, por_cima=""):
    """
    O vídeo do começo ao fim em folhas JPG ({prefixo}_1.jpg, _2...), com por_segundo quadros de cada segundo, da esquerda para a
    direita e de cima para baixo, para o Claude o ver inteiro. por_cima: o filtro que mostra em cada quadro o que o app tapa
    (edicao_video.o_que_o_app_tapa). Devolve os caminhos, na ordem; [] quando ele não abre.
    """
    segundos = duracao(caminho)
    if segundos <= 0:
        return []
    folhas = math.ceil(max(1, segundos * por_segundo) / (colunas * linhas))
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", caminho, "-an", "-vf",
                        f"fps={por_segundo},scale={largura}:-2,{por_cima + ',' if por_cima else ''}tile={colunas}x{linhas}",
                        "-frames:v", str(folhas), "-q:v", "4",
                        f"{prefixo}_%d.jpg"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return []
    return [folha for folha in (f"{prefixo}_{n}.jpg" for n in range(1, folhas + 1)) if os.path.exists(folha)]


def quadros_dos_tempos(caminho, tempos, largura=240, timeout=120):
    """
    [imagem do PIL, RGB]: o quadro do vídeo em cada um dos tempos (segundos, em ordem crescente), com essa largura, lidos numa
    passada só do vídeo; [] quando falta algum ou o vídeo não abre.
    """
    from PIL import Image
    tempos = sorted(round(max(0.0, tempo), 3) for tempo in tempos)
    do_quadro = tamanho_do_quadro(caminho)
    if not tempos or not do_quadro[0]:
        return []
    altura = _par(do_quadro[1] * largura / do_quadro[0])
    # De cada tempo, o 1º quadro a partir dele: o que vem depois do último escolhido antes do tempo.
    escolha = "+".join(f"gte(t,{tempo})*(isnan(prev_selected_t)+lt(prev_selected_t,{tempo}))" for tempo in tempos)
    try:
        bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", caminho, "-vf", f"select='{escolha}',scale={largura}:{altura}",
                                "-fps_mode", "vfr", "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                               capture_output=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    cada = largura * altura * 3
    if len(bruto) != cada * len(tempos):
        return []
    return [Image.frombytes("RGB", (largura, altura), bruto[i * cada:(i + 1) * cada]) for i in range(len(tempos))]


def comentario_do_arquivo(caminho, timeout=30):
    """O texto gravado na etiqueta comment do próprio arquivo do vídeo; "" sem ele."""
    try:
        return subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=comment", "-of", "csv=p=0", caminho],
                              capture_output=True, text=True, timeout=timeout).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def tamanho_do_quadro(caminho, timeout=30):
    """(largura, altura) do vídeo pelo ffprobe, sem o asyncio do dimensoes; (None, None) se não der para ler."""
    try:
        saida = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                "stream=width,height", "-of", "csv=s=x:p=0", caminho],
                               capture_output=True, text=True, timeout=timeout).stdout
        largura, altura = saida.strip().splitlines()[0].split("x")[:2]
        return int(largura), int(altura)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None, None


# As fotos da tela de uma aula, para o Claude ver as telas com os próprios olhos (P331 1). O vídeo é olhado a cada
# FOTO_A_CADA s, de segundo em segundo, para nenhuma parte da aula ficar de fora (pedido do Rafael, 28/11/2026), sem
# arquivo no meio, numa miniatura em cinza de CASAS_DA_MINIATURA casas (fina o bastante para a letra de um slide mudar
# a casa); a casa que mudou mais de MUDOU_A_CASA tons conta como mudada. Tela nova (outro slide, um item que apareceu
# nele, outra página, outro programa): foto quando pelo menos TELA_NOVA das casas mudaram desde a última foto e ficaram
# paradas nas AMOSTRAS_PARADAS amostras seguintes, e isso é ao menos ASSENTOU do que mudou: a pessoa falando para a
# câmera não para, e o slide com a câmera dela no canto, sim. Com ela, a última imagem da tela de antes, quando ela
# mudou depois da última foto. Mudança pequena que para (uma linha que apareceu, a pessoa digitando, um número que
# mudou): foto quando ao menos TELA_IGUAL das casas mudaram e pararam do mesmo jeito, no máximo uma a cada FOTO_PEQUENA
# s; nela, a parte da tela que não para de mexer (a câmera de quem dá a aula, num canto: a casa que mexeu em ao menos
# VIVA_EM das últimas JANELA_VIVA trocas de amostra, contadas desde VIVA_DESDE trocas) não conta, para a mudança
# pequena no slide virar foto mesmo com a pessoa falando no canto (P337 1, a comparação mais sensível). Mudança que não
# para (a pessoa se mexendo, o mouse): uma foto a cada FOTO_PARADA s. Tela igual à de uma foto que já ficou (menos de
# TELA_IGUAL das casas mudadas), também a que volta depois (o slide e o programa, um depois do outro): nenhuma foto,
# porque seria repetida. No máximo FOTOS_POR_MINUTO em média na aula inteira, uma trava só para o vídeo com defeito,
# bem acima do que uma aula dá, para o disco não lotar: passado dela, saem primeiro as de um minuto, depois as da
# mudança pequena e as da tela de antes (TIPOS_DAS_FOTOS); o segundo de cada uma que saiu vai ao telas.txt, para o
# Claude puxar do vídeo de todos os segundos (P337 1).
FOTO_A_CADA = 1
FOTO_PARADA = 60
FOTO_PEQUENA = 5
CASAS_DA_MINIATURA = (96, 54)
MUDOU_A_CASA = 24
TELA_NOVA = 0.015
AMOSTRAS_PARADAS = 2
ASSENTOU = 1 / 3
TELA_IGUAL = 0.003
JANELA_VIVA = 10
VIVA_EM = 0.3
VIVA_DESDE = 5
FOTOS_POR_MINUTO = 30
TIPOS_DAS_FOTOS = ("nova", "antes", "pequena", "parada")
# O prazo para olhar o vídeo inteiro: PRAZO_POR_SEGUNDO s para cada segundo de aula, nunca menos de PRAZO_DAS_FOTOS (a
# aula de horas também é olhada até o fim).
PRAZO_DAS_FOTOS = 5400
PRAZO_POR_SEGUNDO = 3
QUALIDADE_DA_FOTO = 85
# As folhas das fotos: uma embaixo da outra, cada uma com o minuto numa faixa em cima, até ALTURA_DA_FOLHA (o lado
# maior que o Claude vê sem a imagem diminuir).
ALTURA_DA_FOLHA = 1568
FAIXA_DO_MINUTO = 30


def _par(valor):
    return int(valor) // 2 * 2


def _corte_do_recorte(recorte, largura, altura):
    """
    O filtro do ffmpeg que corta o quadro no recorte (x, y, largura, altura, em pixels do vídeo), com tudo par e dentro
    do quadro: ([filtro] ou [] sem recorte, largura, altura do que sai).
    """
    if not recorte:
        return [], largura, altura
    x, y = min(max(0, _par(recorte[0])), largura - 2), min(max(0, _par(recorte[1])), altura - 2)
    largura, altura = max(2, _par(min(recorte[2], largura - x))), max(2, _par(min(recorte[3], altura - y)))
    return [f"crop={largura}:{altura}:{x}:{y}"], largura, altura


def amostras_da_tela(caminho, recorte=None, timeout=PRAZO_DAS_FOTOS, abrir=subprocess.Popen):
    """
    O vídeo a cada FOTO_A_CADA s, só no recorte (x, y, largura, altura, em pixels do vídeo) ou no quadro inteiro, sem
    arquivo no meio: gera (segundo, imagem). Para no fim do vídeo ou no prazo; o vídeo que não abre não gera nada.
    """
    from PIL import Image
    largura, altura = tamanho_do_quadro(caminho)
    if not largura or not altura:
        return
    corte, largura, altura = _corte_do_recorte(recorte, largura, altura)
    filtro = ",".join(corte + [f"fps=1/{FOTO_A_CADA}"])
    tamanho = largura * altura * 3
    try:
        processo = abrir(["ffmpeg", "-v", "error", "-nostdin", "-i", caminho, "-an", "-vf", filtro, "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "pipe:1"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError:
        return
    limite, numero = time.monotonic() + timeout, 0
    try:
        while time.monotonic() < limite:
            dados = processo.stdout.read(tamanho)
            if len(dados) < tamanho:
                break
            yield numero * FOTO_A_CADA, Image.frombytes("RGB", (largura, altura), dados)
            numero += 1
    finally:
        processo.stdout.close()
        processo.kill()
        processo.wait()


def _casas(imagem):
    """A miniatura da imagem em cinza, casa por casa (cada uma, de 0 a 255, a média da casa)."""
    import numpy
    from PIL import Image
    return numpy.asarray(imagem.convert("L").resize(CASAS_DA_MINIATURA, Image.Resampling.BOX), dtype=numpy.int16)


def _mudadas(casas, outras):
    """As casas que mudaram mais de MUDOU_A_CASA tons entre duas miniaturas (sim ou não, casa por casa)."""
    return abs(casas - outras) > MUDOU_A_CASA


def _mudou(casas, outras):
    """A fração das casas que mudaram entre duas miniaturas."""
    return float(_mudadas(casas, outras).mean())


class _JaFotografadas:
    """As miniaturas das telas que viraram foto, para a tela que volta não virar foto repetida."""

    def __init__(self):
        import numpy
        self.casas, self.quantas = numpy.zeros((64,) + CASAS_DA_MINIATURA[::-1], dtype=numpy.int16), 0

    def tem(self, casas):
        """Alguma das fotos é a mesma tela (menos de TELA_IGUAL das casas mudadas)?"""
        if not self.quantas:
            return False
        return bool((_mudadas(self.casas[:self.quantas], casas).mean(axis=(1, 2)) < TELA_IGUAL).any())

    def guardar(self, casas):
        import numpy
        if self.quantas == len(self.casas):
            self.casas = numpy.concatenate([self.casas, numpy.zeros_like(self.casas)])
        self.casas[self.quantas] = casas
        self.quantas += 1


class _ZonaViva:
    """
    A parte da tela que não para de mexer (a câmera de quem dá a aula, num canto): as casas que mexeram em ao menos
    VIVA_EM das últimas JANELA_VIVA trocas de amostra; nenhuma antes de VIVA_DESDE trocas.
    """

    def __init__(self):
        import collections
        self.trocas, self.soma = collections.deque(), None

    def somar(self, mexeu):
        self.trocas.append(mexeu)
        self.soma = mexeu.astype("int16") if self.soma is None else self.soma + mexeu
        if len(self.trocas) > JANELA_VIVA:
            self.soma = self.soma - self.trocas.popleft()

    def casas(self):
        """As casas vivas (sim ou não, casa por casa), ou False quando ainda não há trocas bastantes."""
        if self.soma is None or len(self.trocas) < VIVA_DESDE:
            return False
        return self.soma >= VIVA_EM * len(self.trocas)


def escolher_as_fotos(amostras, numeros=None):
    """
    As amostras da tela [(segundo, imagem)], em ordem, que viram foto (a regra no alto de FOTO_A_CADA): gera (segundo,
    imagem, tipo), da primeira à última, antes do limite de FOTOS_POR_MINUTO; o tipo é um dos TIPOS_DAS_FOTOS: a tela
    nova, a última imagem da tela de antes, a da mudança pequena que parou ou a de um minuto na que não para. numeros
    (um dict), quando vem, ganha "repetidas": as telas iguais à de uma foto que já ficou, que não viraram foto.
    """
    ultima, desde, anterior, repetidas = None, 0, None, 0
    fotografadas, viva = _JaFotografadas(), _ZonaViva()

    def com_casas_e_trocas():
        antes = None
        for segundo, imagem in amostras:
            casas = _casas(imagem)
            if antes is not None:
                viva.somar(_mudadas(casas, antes))
            antes = casas
            yield segundo, imagem, casas

    com_casas = com_casas_e_trocas()
    fila = [amostra for _vez, amostra in zip(range(AMOSTRAS_PARADAS + 1), com_casas)]
    while fila:
        segundo, imagem, casas = fila[0]
        fotos = [(fila[0], "nova")] if ultima is None else []
        if ultima is not None:
            mudadas = _mudadas(casas, ultima)
            mexeram = mudadas & False
            for antes, depois in zip(fila, fila[1:]):
                mexeram = mexeram | _mudadas(depois[2], antes[2])
            paradas, mudou = float((mudadas & ~mexeram).mean()), float(mudadas.mean())
            completa = len(fila) > AMOSTRAS_PARADAS
            assentou = completa and paradas >= mudou * ASSENTOU
            # O mesmo longe da parte que não para de mexer (P337 1): a câmera no canto não segura a foto do slide.
            vivas = viva.casas()
            fora = True if vivas is False else ~vivas
            paradas_fora, mudou_fora = float((mudadas & ~mexeram & fora).mean()), float((mudadas & fora).mean())
            assentou_fora = completa and paradas_fora >= mudou_fora * ASSENTOU
            if assentou and paradas >= TELA_NOVA or assentou_fora and paradas_fora >= TELA_NOVA:
                if anterior is not None and _mudou(anterior[2], ultima) >= TELA_IGUAL:
                    fotos.append((anterior, "antes"))
                fotos.append((fila[0], "nova"))
            elif ((assentou and paradas >= TELA_IGUAL or assentou_fora and paradas_fora >= TELA_IGUAL)
                  and segundo - desde >= FOTO_PEQUENA):
                fotos.append((fila[0], "pequena"))
            elif mudou >= TELA_IGUAL and segundo - desde >= FOTO_PARADA:
                fotos.append((fila[0], "parada"))
        for (de_segundo, de_imagem, de_casas), tipo in fotos:
            if fotografadas.tem(de_casas):
                repetidas += 1
                continue
            fotografadas.guardar(de_casas)
            yield de_segundo, de_imagem, tipo
        if fotos:
            ultima, desde, anterior = casas, segundo, None
        else:
            anterior = fila[0]
        fila = fila[1:] + [amostra for _vez, amostra in zip(range(1), com_casas)]
    if anterior is not None and _mudou(anterior[2], ultima) >= TELA_IGUAL:
        if fotografadas.tem(anterior[2]):
            repetidas += 1
        else:
            yield anterior[0], anterior[1], "antes"
    if numeros is not None:
        numeros["repetidas"] = repetidas


def _espalhadas(fotos, quantas):
    """Até `quantas` das fotos, espalhadas por igual na ordem delas."""
    if quantas <= 0:
        return []
    passo = len(fotos) / quantas
    return [fotos[int(numero * passo)] for numero in range(min(quantas, len(fotos)))]


def no_limite(fotos, segundos):
    """As fotos [(segundo, nome, tipo)] que ficam no limite de FOTOS_POR_MINUTO em média: passado dele, os tipos na
    ordem de TIPOS_DAS_FOTOS, e, do tipo que não cabe inteiro, as mais espalhadas."""
    vagas = max(FOTOS_POR_MINUTO, math.ceil(segundos * FOTOS_POR_MINUTO / 60))
    ficam = []
    for tipo in TIPOS_DAS_FOTOS:
        do_tipo = [foto for foto in fotos if foto[2] == tipo]
        ficam += do_tipo if len(do_tipo) <= vagas - len(ficam) else _espalhadas(do_tipo, vagas - len(ficam))
    return sorted(ficam)


def prazo_das_fotos(caminho):
    """O prazo para olhar o vídeo inteiro (PRAZO_POR_SEGUNDO), pela duração dele."""
    return max(PRAZO_DAS_FOTOS, PRAZO_POR_SEGUNDO * (duracao(caminho) or 0))


# Todos os segundos da aula num vídeo leve (P337 1): um quadro por segundo, só no recorte do vídeo da aula, no x264
# com QUALIDADE_DOS_SEGUNDOS (a tela parada quase não ocupa, e a letra pequena continua legível) e um quadro inteiro a
# cada QUADROS_ENTRE_CHAVES. Fica no servidor até o check da aula, para o Claude puxar qualquer segundo que quiser
# (quadros_dos_segundos), mesmo o que não virou foto.
QUALIDADE_DOS_SEGUNDOS = 28
QUADROS_ENTRE_CHAVES = 600


def video_dos_segundos(caminho, destino, recorte=None, timeout=None, rodar=subprocess.run):
    """O vídeo de todos os segundos da aula (a regra no alto de QUALIDADE_DOS_SEGUNDOS) em destino; True quando saiu."""
    largura, altura = tamanho_do_quadro(caminho)
    if not largura or not altura:
        return False
    corte, _largura, _altura = _corte_do_recorte(recorte, largura, altura)
    filtro = ",".join(corte + [f"fps=1/{FOTO_A_CADA}", "scale=trunc(iw/2)*2:trunc(ih/2)*2"])
    comando = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", caminho, "-an", "-vf", filtro, "-c:v", "libx264",
               "-preset", "veryfast", "-crf", str(QUALIDADE_DOS_SEGUNDOS), "-g", str(QUADROS_ENTRE_CHAVES),
               "-pix_fmt", "yuv420p", "-movflags", "+faststart", destino]
    try:
        feito = rodar(comando, capture_output=True, timeout=prazo_das_fotos(caminho) if timeout is None else timeout)
        saiu = feito.returncode == 0 and os.path.isfile(destino) and os.path.getsize(destino) > 0
    except (OSError, subprocess.SubprocessError):
        saiu = False
    if not saiu and os.path.exists(destino):
        os.remove(destino)
    return saiu


def copia_leve(caminho, destino, largura=540, timeout=300):
    """Uma cópia pequena do vídeo, com o som, só para alguém assistir (os casos do Claude têm limite de tamanho). True quando saiu."""
    comando = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", caminho, "-vf", f"scale={largura}:-2", "-c:v", "libx264", "-preset",
               "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", destino]
    try:
        feito = subprocess.run(comando, capture_output=True, timeout=timeout)
        return feito.returncode == 0 and os.path.isfile(destino) and os.path.getsize(destino) > 0
    except (OSError, subprocess.SubprocessError):
        return False


def _trechos(segundos):
    """Os segundos em trechos seguidos: [3, 4, 5, 9] dá [(3, 5), (9, 9)]."""
    trechos = []
    for segundo in sorted(set(segundos)):
        if trechos and segundo == trechos[-1][1] + 1:
            trechos[-1] = (trechos[-1][0], segundo)
        else:
            trechos.append((segundo, segundo))
    return trechos


def quadros_dos_segundos(video, segundos, pasta, rodar=subprocess.run):
    """
    Os quadros dos segundos pedidos do vídeo de todos os segundos (video_dos_segundos), em JPEG na pasta
    (segundo_000124.jpg): [(segundo, nome)], na ordem, só os que o vídeo tem.
    """
    for inicio, fim in _trechos(segundos):
        try:
            rodar(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", str(inicio), "-i", video, "-frames:v",
                   str(fim - inicio + 1), "-vf", f"fps=1/{FOTO_A_CADA}", "-start_number", str(inicio), "-q:v", "2",
                   os.path.join(pasta, "segundo_%06d.jpg")], capture_output=True, timeout=300)
        except (OSError, subprocess.SubprocessError):
            continue
    feitos = []
    for segundo in sorted(set(segundos)):
        nome = f"segundo_{segundo:06d}.jpg"
        if os.path.isfile(os.path.join(pasta, nome)):
            feitos.append((segundo, nome))
    return feitos


def fotos_da_tela(caminho, pasta, recorte=None, timeout=None, amostras=None, numeros=None):
    """
    As fotos da tela de uma aula (a regra no alto de FOTO_A_CADA), na pasta, cada uma pelo segundo do vídeo
    (tela_000124.jpg): [(segundo, nome)], da primeira à última. amostras: as do vídeo (amostras_da_tela), nos testes.
    numeros (um dict), quando vem, ganha as "candidatas" (as fotos antes do limite de FOTOS_POR_MINUTO), as
    "repetidas" (escolher_as_fotos), para a aula dizer se chegou na trava, e as "cortadas" (os segundos das que
    passaram da trava, para o Claude puxar do vídeo de todos os segundos, P337 1).
    """
    vistas = [0]

    def contadas(lista):
        for segundo, imagem in lista:
            vistas[0] = segundo + FOTO_A_CADA
            yield segundo, imagem

    fotos, contagem = [], {}
    if amostras is None:
        amostras = amostras_da_tela(caminho, recorte, prazo_das_fotos(caminho) if timeout is None else timeout)
    for segundo, imagem, tipo in escolher_as_fotos(contadas(amostras), contagem):
        nome = f"tela_{segundo:06d}.jpg"
        imagem.save(os.path.join(pasta, nome), quality=QUALIDADE_DA_FOTO)
        fotos.append((segundo, nome, tipo))
    ficam = no_limite(fotos, vistas[0])
    cortadas = sorted(set(fotos) - set(ficam))
    for _segundo, nome, _tipo in cortadas:
        os.remove(os.path.join(pasta, nome))
    if numeros is not None:
        numeros.update(candidatas=len(fotos), repetidas=contagem.get("repetidas", 0),
                       cortadas=[segundo for segundo, _nome, _tipo in cortadas])
    return [(segundo, nome) for segundo, nome, _tipo in ficam]


def minuto_do_video(segundo):
    """O segundo do vídeo como mm:ss (h:mm:ss passada uma hora)."""
    horas, resto = divmod(int(segundo), 3600)
    minutos, segundos = divmod(resto, 60)
    return f"{horas}:{minutos:02d}:{segundos:02d}" if horas else f"{minutos:02d}:{segundos:02d}"


def folhas_das_fotos(fotos, pasta):
    """
    As fotos [(segundo, nome)] da pasta em folhas para o Claude (telas_001.jpg...), uma embaixo da outra, cada uma com o
    minuto em cima: [(nome da folha, [segundos das fotos nela, de cima para baixo])].
    """
    from PIL import Image, ImageDraw, ImageFont
    try:
        letra = ImageFont.load_default(size=22)
    except TypeError:
        letra = ImageFont.load_default()
    grupos, altura = [], 0
    for segundo, nome in fotos:
        with Image.open(os.path.join(pasta, nome)) as imagem:
            tamanho = imagem.size
        if not grupos or altura + tamanho[1] + FAIXA_DO_MINUTO > ALTURA_DA_FOLHA:
            grupos.append([])
            altura = 0
        grupos[-1].append((segundo, nome, tamanho))
        altura += tamanho[1] + FAIXA_DO_MINUTO
    folhas = []
    for numero, grupo in enumerate(grupos, 1):
        largura = max(tamanho[0] for _segundo, _nome, tamanho in grupo)
        folha = Image.new("RGB", (largura, sum(tamanho[1] + FAIXA_DO_MINUTO for _s, _n, tamanho in grupo)), "white")
        desenho, y = ImageDraw.Draw(folha), 0
        for segundo, nome, tamanho in grupo:
            desenho.rectangle((0, y, largura, y + FAIXA_DO_MINUTO - 1), fill=(32, 32, 32))
            desenho.text((8, y + 3), f"[{minuto_do_video(segundo)}]", fill="white", font=letra)
            with Image.open(os.path.join(pasta, nome)) as imagem:
                folha.paste(imagem.convert("RGB"), (0, y + FAIXA_DO_MINUTO))
            y += tamanho[1] + FAIXA_DO_MINUTO
        nome_da_folha = f"telas_{numero:03d}.jpg"
        folha.save(os.path.join(pasta, nome_da_folha), quality=QUALIDADE_DA_FOTO)
        folhas.append((nome_da_folha, [segundo for segundo, _nome, _tamanho in grupo]))
    return folhas


# Na emenda de dois trechos, o som entra e sai em 30 ms, sem estalo.
EMENDA_DO_SOM = 0.03
# O vídeo que ainda passa por outra edição: qualidade alta e gravação mais rápida, com o arquivo maior, que sai logo.
GRAVACAO_NO_MEIO = ["-c:v", "libx264", "-preset", "superfast", "-crf", "17"]


def recorte_do_zoom(zoom):
    """
    O filtro do zoom leve de um trecho já em 1080x1920 (o corte do parado do vídeo de IA, P255 1): o miolo do quadro,
    em 9:16 e com a largura múltipla de 18 (a altura sai inteira e par), aumentado de volta para 1080x1920.
    """
    largura = int(TELA_DO_ARQUIVO[0] / zoom) // 18 * 18
    return f"crop={largura}:{largura * 16 // 9},scale=1080:1920:flags=lanczos,setsar=1"


def comando_cortes_e_ritmo(video, trechos, destino, com_audio, letreiros=()):
    """
    O ffmpeg do vídeo remontado: trechos = [(início, fim, velocidade)], cada pedaço do vídeo
    original na ordem da lista (que pode trocar a ordem do original), na velocidade dele (o som acompanha, sem mudar o tom; o que não está
    em nenhum trecho sai). Sai em 1080x1920, com os letreiros [(imagem, início, fim, x, y)] por cima, nos segundos do vídeo
    já remontado (_letreiros_por_cima). O trecho com um 4º número maior que 1 (o zoom) entra aproximado por ele
    (recorte_do_zoom); com algum assim, cada trecho já vai a 1080x1920 antes da emenda.
    """
    quantos = len(trechos)
    filtro = f"[0:v]split={quantos}" + "".join(f"[v{i}]" for i in range(quantos)) + ";"
    if com_audio:
        filtro += f"[0:a]asplit={quantos}" + "".join(f"[a{i}]" for i in range(quantos)) + ";"
    zooms = [trecho[3] if len(trecho) > 3 else 1.0 for trecho in trechos]
    com_zoom, juntar = any(zoom > 1 for zoom in zooms), ""
    for i, trecho in enumerate(trechos):
        inicio, fim, velocidade = trecho[:3]
        tamanho = ""
        if com_zoom:
            tamanho = f",{tela_da_edicao(video)},setsar=1" + (f",{recorte_do_zoom(zooms[i])}" if zooms[i] > 1 else "")
        filtro += (f"[v{i}]trim=start={inicio:.3f}:end={fim:.3f},"
                   f"setpts=(PTS-STARTPTS)/{velocidade:g}{tamanho}[c{i}];")
        juntar += f"[c{i}]"
        if com_audio:
            fica = (fim - inicio) / velocidade
            filtro += (f"[a{i}]atrim=start={inicio:.3f}:end={fim:.3f},asetpts=PTS-STARTPTS,"
                       f"atempo={velocidade:g},afade=t=in:d={EMENDA_DO_SOM},"
                       f"afade=t=out:st={max(0.0, fica - EMENDA_DO_SOM):.3f}:d={EMENDA_DO_SOM}[b{i}];")
            juntar += f"[b{i}]"
    filtro += f"{juntar}concat=n={quantos}:v=1:a={1 if com_audio else 0}[corpo]" + ("[som]" if com_audio else "") + ";"
    filtro += (f"[corpo]fps={QUADROS_POR_SEGUNDO},{FILTRO_DA_EDICAO if com_zoom else tela_da_edicao(video)},setsar=1,"
               "format=yuv420p[t0]")
    dos_letreiros, por_cima = _letreiros_por_cima(letreiros, 1, "t0", f"t{len(letreiros)}")
    entradas = ["-i", video] + dos_letreiros
    filtro += f";{por_cima}" if por_cima else ""
    saida = ["-map", f"[t{len(letreiros)}]"]
    if com_audio:
        saida += ["-map", "[som]", "-c:a", "aac", "-b:a", "128k"]
    # Qualidade alta aqui: o vídeo remontado ainda passa pela edição do Editor 1 depois.
    return (["ffmpeg", "-v", "error", "-y"] + entradas + ["-filter_complex", filtro] + saida
            + [*GRAVACAO_NO_MEIO, *ETIQUETA_DAS_CORES, "-movflags", "+faststart", destino])


def animada(imagem):
    """Se a imagem PNG (bytes) é animada (APNG: o pedaço acTL vem antes do primeiro IDAT)."""
    dados = imagem.find(b"IDAT")
    return b"acTL" in imagem[:dados if dados > 0 else len(imagem)]


def _gravar_os_letreiros(letreiros, pasta):
    """Os letreiros com a imagem (bytes) gravada na pasta, para o ffmpeg: [(caminho, início, fim, x, y)]."""
    gravados = []
    for i, (imagem, inicio, fim, x, y) in enumerate(letreiros):
        caminho = os.path.join(pasta, f"letreiro_{i}.{'apng' if animada(imagem) else 'png'}")
        with open(caminho, "wb") as arquivo:
            arquivo.write(imagem)
        gravados.append((caminho, inicio, fim, x, y))
    return gravados


def com_cortes_e_ritmo(video, trechos, destino, letreiros=(), espera=300):
    """
    Grava em destino o vídeo remontado pelos trechos (início, fim, velocidade), com os
    letreiros (imagem PNG em bytes, parada ou animada, início, fim, x, y) por cima. Devolve "" quando deu
    certo, ou o motivo fixo de não ter dado (o destino não fica pela metade).
    """
    if not trechos:
        return "o vídeo não tem nenhum trecho para montar"
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino))) as pasta:
        temporario = os.path.join(pasta, "remontado.mp4")
        comando = comando_cortes_e_ritmo(video, trechos, temporario, tem_audio(video), _gravar_os_letreiros(letreiros, pasta))
        try:
            feito = subprocess.run(comando, capture_output=True, timeout=espera)
        except subprocess.TimeoutExpired:
            return f"o ffmpeg passou de {espera // 60} min"
        except OSError:
            return "o ffmpeg não abriu"
        if feito.returncode != 0 or not os.path.exists(temporario) or not os.path.getsize(temporario):
            return f"o ffmpeg falhou (código {feito.returncode})"
        os.replace(temporario, destino)
    return ""


def calcular_hash_video(caminho_arquivo):
    """SHA-256 do arquivo (identifica o mesmo vídeo em qualquer canal), ou None se não der para ler."""
    hash_sha256 = hashlib.sha256()
    try:
        with open(caminho_arquivo, "rb") as f:
            for bloco in iter(lambda: f.read(65536), b""):
                hash_sha256.update(bloco)
        return hash_sha256.hexdigest()
    except Exception as e:
        logger.error(f"❌ Erro na leitura física para calcular hash do ficheiro {caminho_arquivo}: {e}")
        return None


# A assinatura da imagem do vídeo: a duração e o desenho de PONTOS_DA_ASSINATURA quadros espalhados (cada quadro em 9x8
# pontos de cinza, cada ponto comparado com o vizinho da direita: um dHash de 64 bits). O SHA-256 muda quando o mesmo
# vídeo vem noutro arquivo (baixado de novo, recomprimido, noutro tamanho); a assinatura quase não muda. O robô e o
# modo assistente da Shopee Vídeo a guardam de cada vídeo usado e deixam de lado o que tem a mesma: o mesmo produto
# pode voltar em outro vídeo, mas o mesmo vídeo nunca. Escolha do Rafael (26/11/2026, P307): DECISOES.md, Shopee Vídeo.
PONTOS_DA_ASSINATURA = (0.2, 0.4, 0.6, 0.8)
# Diferença de cinza (0 a 255) entre vizinhos que não vira bit, para o ruído da compressão não mudar o desenho.
MARGEM_DA_ASSINATURA = 3
# Quadro de uma cor só (o desvio dos 72 pontos abaixo disto) não tem desenho e fica de fora da comparação.
QUADRO_LISO = 4
# Até quantos bits diferentes (de 64) dois quadros são o mesmo, e a diferença de duração (s) do mesmo vídeo.
BITS_DO_MESMO_QUADRO = 10
FOLGA_DA_DURACAO = 1.0


def desenho_dos_pontos(pontos):
    """O dHash (16 dígitos hexadecimais) de 72 pontos de cinza (8 linhas de 9), ou None num quadro liso."""
    pontos = list(pontos)[:72]
    if len(pontos) < 72:
        return None
    media = sum(pontos) / 72
    if (sum((ponto - media) ** 2 for ponto in pontos) / 72) ** 0.5 < QUADRO_LISO:
        return None
    bits = 0
    for linha in range(8):
        for coluna in range(8):
            esquerda, direita = pontos[linha * 9 + coluna], pontos[linha * 9 + coluna + 1]
            bits = bits << 1 | (esquerda > direita + MARGEM_DA_ASSINATURA)
    return f"{bits:016x}"


def _desenho_do_quadro(caminho, segundos, timeout=20):
    """O desenho (desenho_dos_pontos) do quadro do vídeo nesse segundo; None no quadro liso ou que não sai."""
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, segundos):.2f}", "-i", caminho,
                                "-frames:v", "1", "-vf", "scale=9:8:flags=area,format=gray", "-f", "rawvideo", "-"],
                               capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if getattr(feito, "returncode", 1) != 0:
        return None
    return desenho_dos_pontos(getattr(feito, "stdout", b"") or b"")


def assinatura_do_video(caminho):
    """
    A assinatura do vídeo, "duração;desenho;desenho;desenho;desenho" (o quadro liso fica "-"), ou None quando o vídeo
    não abre ou nenhum quadro tem desenho.
    """
    total = duracao(caminho)
    if total <= 0:
        return None
    desenhos = [_desenho_do_quadro(caminho, total * ponto) for ponto in PONTOS_DA_ASSINATURA]
    if not any(desenhos):
        return None
    return ";".join([f"{total:.1f}"] + [desenho or "-" for desenho in desenhos])


def mesmo_video(uma, outra):
    """
    True quando as duas assinaturas são do mesmo vídeo: as durações a até FOLGA_DA_DURACAO s e, dos quadros com
    desenho nas duas, pelo menos 2 iguais (até BITS_DO_MESMO_QUADRO bits diferentes) e no máximo 1 diferente.
    """
    try:
        duracao_uma, *desenhos_uma = uma.split(";")
        duracao_outra, *desenhos_outra = outra.split(";")
        if abs(float(duracao_uma) - float(duracao_outra)) > FOLGA_DA_DURACAO:
            return False
        pares = [(int(a, 16), int(b, 16)) for a, b in zip(desenhos_uma, desenhos_outra) if a != "-" and b != "-"]
    except (AttributeError, ValueError):
        return False
    iguais = sum(bin(a ^ b).count("1") <= BITS_DO_MESMO_QUADRO for a, b in pares)
    return iguais >= 2 and iguais >= len(pares) - 1

