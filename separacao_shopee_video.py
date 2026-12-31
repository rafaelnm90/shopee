"""
A separação da voz e da música dos vídeos da Shopee Vídeo (P367 1 e P371 1, 10/12/2026). No vídeo em que alguém fala
por cima de uma música que abafa a fala, uma IA grátis, no próprio servidor, separa a fala da música: o modelo de
separação de vocais Kim_Vocal_2 (MDX-Net, em ONNX), rodado pelo onnxruntime que a voz da narração já usa, sem custo e
sem mandar o som a ninguém. A mistura nova põe a fala no volume das nossas músicas e a música bem abaixo, como na
narração (narracao_shopee_video.VOLUME_DA_VOZ e VOLUME_DO_FUNDO).

Nos vídeos que vão ao ar (P371 1, separar_para_postar): nos rascunhos do robô e no modo assistente, só quando a
música abafa a fala e a IA, ouvindo o vídeo, diz que alguém fala e ninguém canta; com alguém cantando (o cantor da
música), o vídeo vai como veio. As amostras (P367 1), com o antes e o depois, só no privado do Rafael, pelo
video_ia.yml (separacao-instalar baixa o modelo, só o que falta; separacao-amostras faz e manda as amostras). O log é
público: só números e textos fixos.
"""
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import wave

import numpy as np

import narracao_shopee_video as narracao
import registro_processos
import videos

logger = logging.getLogger(__name__)
PASTA_DO_MODELO = os.path.join(os.path.expanduser("~"), "shopee_video", "separacao")
PASTA = os.path.join(PASTA_DO_MODELO, "amostras")
MODELO = "Kim_Vocal_2.onnx"
ENDERECO_DO_MODELO = "https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/"
TAMANHO_MINIMO_DO_MODELO = 50_000_000
LIVRE_PARA_BAIXAR = 1024 ** 3

# Os números do modelo (os do Kim_Vocal_2 no MDX-Net): o som em 44,1 kHz e estéreo, em pedaços de DIM_T quadros de
# HOP amostras, com a transformada de N_FFT pontos, da qual o modelo vê só as DIM_F primeiras faixas de frequência; a
# voz que ele devolve sai um pouco baixa e é corrigida por COMPENSACAO.
TAXA = 44100
N_FFT, HOP, DIM_F, DIM_T = 7680, 1024, 3072, 256
COMPENSACAO = 1.009

# As amostras: vídeos de DURACAO_MINIMA a DURACAO_MAXIMA s da Fonte dos Vídeos, com fala (o reconhecimento de voz
# ouve pelo menos PALAVRAS_DA_FALA palavras) e com a música abafando a fala (separadas, a música fica a menos de
# MUSICA_QUE_ABAFA dB abaixo da voz), até AMOSTRAS, olhando no máximo VIDEOS_OLHADOS.
AMOSTRAS = 3
VIDEOS_OLHADOS = 30
DURACAO_MINIMA, DURACAO_MAXIMA = 6.0, 60.0
PALAVRAS_DA_FALA = 6
MUSICA_QUE_ABAFA = 8.0


# --- O som ---

def ler_o_som(video, timeout=120):
    """O som do vídeo em float32, (2, amostras), a TAXA; None sem som ou quando o ffmpeg falha."""
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vn", "-ac", "2", "-ar", str(TAXA), "-f",
                                "f32le", "-"], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    if feito.returncode != 0 or not feito.stdout:
        return None
    return np.frombuffer(feito.stdout, dtype=np.float32).reshape(-1, 2).T.copy()


def gravar_wav(som, destino):
    """O som (2, amostras) num WAV de 16 bits, estéreo, a TAXA."""
    dados = (np.clip(som, -1.0, 1.0).T * 32767).astype(np.int16)
    with wave.open(destino, "wb") as arquivo:
        arquivo.setnchannels(2)
        arquivo.setsampwidth(2)
        arquivo.setframerate(TAXA)
        arquivo.writeframes(dados.tobytes())


# A janela de Hann periódica, a mesma do treino do modelo.
JANELA = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)).astype(np.float32)


def stft(som):
    """A transformada de um pedaço de HOP * (DIM_T - 1) amostras, centrada: (2, N_FFT // 2 + 1, DIM_T), complexa."""
    com_bordas = np.pad(som, ((0, 0), (N_FFT // 2, N_FFT // 2)), mode="reflect")
    quadros = np.stack([com_bordas[:, i * HOP:i * HOP + N_FFT] * JANELA for i in range(DIM_T)], axis=-1)
    return np.fft.rfft(quadros, axis=1)


def istft(espectro, amostras):
    """A volta da stft: o som (2, amostras), pela soma dos quadros com a janela."""
    quadros = np.fft.irfft(espectro, n=N_FFT, axis=1) * JANELA[None, :, None]
    total = N_FFT + HOP * (DIM_T - 1)
    som, peso = np.zeros((2, total), np.float32), np.zeros(total, np.float32)
    for i in range(DIM_T):
        som[:, i * HOP:i * HOP + N_FFT] += quadros[:, :, i]
        peso[i * HOP:i * HOP + N_FFT] += JANELA ** 2
    som /= np.maximum(peso, 1e-8)
    return som[:, N_FFT // 2:N_FFT // 2 + amostras]


def separar(som, prever):
    """
    (voz, resto) do som (2, amostras): o som em pedaços que se sobrepõem nas bordas, cada um pela transformada, o
    modelo (prever: o espectro (1, 4, DIM_F, DIM_T) de entrada, o da voz de saída) e a volta; o resto é o som menos a
    voz.
    """
    amostras = som.shape[1]
    borda = N_FFT // 2
    pedaco = HOP * (DIM_T - 1)
    util = pedaco - 2 * borda
    sobra = util - amostras % util
    com_bordas = np.concatenate([np.zeros((2, borda), np.float32), som, np.zeros((2, sobra + borda), np.float32)], 1)
    faixas = N_FFT // 2 + 1
    partes = []
    for inicio in range(0, com_bordas.shape[1] - 2 * borda, util):
        trecho = com_bordas[:, inicio:inicio + pedaco]
        if trecho.shape[1] < pedaco:
            trecho = np.pad(trecho, ((0, 0), (0, pedaco - trecho.shape[1])))
        espectro = stft(trecho)
        entrada = np.stack([espectro.real, espectro.imag], axis=1).reshape(4, faixas, DIM_T)[:, :DIM_F, :]
        saida = np.asarray(prever(entrada[None].astype(np.float32)), dtype=np.float32)[0]
        cheio = np.zeros((4, faixas, DIM_T), np.float32)
        cheio[:, :DIM_F, :] = saida
        cheio = cheio.reshape(2, 2, faixas, DIM_T)
        partes.append(istft(cheio[:, 0] + 1j * cheio[:, 1], pedaco)[:, borda:borda + util])
    voz = np.concatenate(partes, 1)[:, :amostras] * COMPENSACAO
    return voz, som - voz


def _modelo():
    """A função que roda o modelo (o espectro de entrada → o da voz); levanta sem o modelo baixado."""
    import onnxruntime
    sessao = onnxruntime.InferenceSession(os.path.join(PASTA_DO_MODELO, MODELO), providers=["CPUExecutionProvider"])
    nome = sessao.get_inputs()[0].name
    return lambda entrada: sessao.run(None, {nome: entrada})[0]


def comando_da_remistura(video, voz, musica, destino, ganho_da_voz, ganho_da_musica, sobe=()):
    """
    O ffmpeg que junta a voz e a música separadas, cada uma com o ganho dela, na imagem do vídeo (copiada). sobe: os trechos em que
    a música sobe, onde a voz para (narracao_shopee_video.onde_o_fundo_sobe).
    """
    nas_pausas = videos.volume_nos_trechos(sobe, narracao.SOBE_NAS_PAUSAS, narracao.RAMPA_DA_PAUSA)
    filtros = (f"[1:a]volume={ganho_da_voz:.1f}dB[voz];[2:a]volume={ganho_da_musica:.1f}dB{',' if nas_pausas else ''}{nas_pausas}[musica];"
               "[voz][musica]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,alimiter=limit=0.95[som]")
    return ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", video, "-i", voz, "-i", musica,
            "-filter_complex", filtros, "-map", "0:v:0", "-map", "[som]", "-c:v", "copy", "-c:a", "aac", "-b:a",
            "160k", "-shortest", "-movflags", "+faststart", destino]


def separar_o_video(video, pasta, prever):
    """
    O vídeo separado em pasta: (voz.wav, musica.wav, volume da voz, volume da música), os volumes em LUFS; None sem o
    som do vídeo.
    """
    som = ler_o_som(video)
    if som is None or som.shape[1] < TAXA:
        return None
    voz, musica = separar(som, prever)
    caminho_da_voz, caminho_da_musica = os.path.join(pasta, "voz.wav"), os.path.join(pasta, "musica.wav")
    gravar_wav(voz, caminho_da_voz)
    gravar_wav(musica, caminho_da_musica)
    return (caminho_da_voz, caminho_da_musica, videos.volume_do_som(caminho_da_voz),
            videos.volume_do_som(caminho_da_musica))


# A música do próprio vídeo, sem a voz, para tocar por baixo da capa e da frase do começo dele: com alguém falando desde o
# começo, era uma das nossas que tocava ali, e ela dava lugar à do vídeo na hora em que o produto aparece. O Rafael não gostou
# (25/12/2026, 1h54): DECISOES.md, Shopee Vídeo. Só os primeiros segundos: é de onde sai a abertura.
SEGUNDOS_DA_MUSICA, MUSICA_QUE_SE_OUVE = 17.0, -42.0        # s e LUFS


def so_a_musica(video):
    """
    (o WAV em bytes, o volume em LUFS, se ela tem batida) da música do vídeo sem a voz, nos primeiros SEGUNDOS_DA_MUSICA; None sem
    o modelo, sem o som ou quando o que sobra sem a voz não é música (videos.soa_como_musica). O mesmo arquivo é separado uma vez
    só.
    """
    return videos.medida_uma_vez(SO_A_MUSICA, video, lambda: _separar_a_musica(video)) or None


SO_A_MUSICA = "só a música"


def sem_musica(video):
    """
    O som diz que não há música nenhuma no vídeo, só a voz e o barulho da cena? Com alguém falando, pelo que sobra dele sem a voz; sem
    ninguém, pelo som inteiro (videos.so_barulho); no narrado pelo robô, pelo som que ele tinha antes (videos.fundo_da_voz). False
    também quando não deu para medir.
    """
    fundo = videos.fundo_da_voz(video)
    if fundo:
        return not fundo[-1] and videos.so_barulho(fundo[0])
    palavras = videos.palavras_faladas(video)
    if not palavras:
        return palavras is not None and videos.so_barulho(video)
    return videos.medida_uma_vez(SO_A_MUSICA, video, lambda: _separar_a_musica(video)) == ()


def _separar_a_musica(video):
    """
    O que o so_a_musica diz; () quando não há música, que também vale como medido. A separação que falha nunca segura o vídeo: a
    abertura vai sem ela.
    """
    som = ler_o_som(video)
    if som is None or som.shape[1] < 2 * TAXA:
        return None
    try:
        return _a_musica(separar(som[:, :int(SEGUNDOS_DA_MUSICA * TAXA)], _modelo())[1])
    except Exception as e:
        logger.warning(f"⚠️ [Separação] A música do vídeo não saiu de baixo da voz: {type(e).__name__}")
        return None


def _a_musica(som):
    """O que o so_a_musica diz do som que sobrou sem a voz, ou () quando ele não é música."""
    with tempfile.TemporaryDirectory() as pasta:
        caminho = os.path.join(pasta, "musica.wav")
        gravar_wav(som, caminho)
        volume = videos.volume_do_som(caminho)
        if volume is None or volume < MUSICA_QUE_SE_OUVE or not videos.soa_como_musica(caminho):
            return ()
        with open(caminho, "rb") as arquivo:
            return arquivo.read(), volume, videos.tem_batida(caminho)


def _guardar_a_musica(video, caminho, mudou=0.0):
    """
    A música que o separar_o_video já achou (caminho) vale para o so_a_musica: o vídeo não é separado duas vezes. mudou: quantos dB
    ela foi mudada no vídeo (o remisturado).
    """
    def medir():
        som = ler_o_som(caminho)
        return None if som is None else _a_musica(som[:, :int(SEGUNDOS_DA_MUSICA * TAXA)] * 10 ** (mudou / 20))
    videos.medida_uma_vez(SO_A_MUSICA, video, medir)


def musica_abafa(volume_da_voz, volume_da_musica):
    """A música separada fica a menos de MUSICA_QUE_ABAFA dB abaixo da voz (ou acima dela)?"""
    if volume_da_voz is None or volume_da_musica is None:
        return False
    return volume_da_musica > volume_da_voz - MUSICA_QUE_ABAFA


def remisturar(video, separado, destino):
    """
    O vídeo com a voz no VOLUME_DA_VOZ e a música no VOLUME_DO_FUNDO da narração, mais alta onde a voz para, como nela
    (separado: o de separar_o_video). False quando a mistura falha.
    """
    voz, musica, volume_da_voz, volume_da_musica = separado
    comando = comando_da_remistura(video, voz, musica, destino,
                                   narracao.ganho(volume_da_voz, narracao.VOLUME_DA_VOZ),
                                   narracao.ganho(volume_da_musica, narracao.VOLUME_DO_FUNDO),
                                   narracao.onde_o_fundo_sobe(voz, videos.duracao(video)))
    try:
        feito = subprocess.run(comando, capture_output=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return False
    return feito.returncode == 0 and os.path.exists(destino)


# --- Fala ou canto ---
# O modelo separa toda voz da música, também a do cantor: no vídeo em que alguém canta, a separação deixa o cantor alto
# e a música baixinha, e a experiência fica pior (as 3 amostras da P367 1 eram de canto). Quem diz se é fala ou canto é
# a IA, ouvindo o vídeo, e só nos vídeos em que a música abafa a fala: com canto, mesmo junto com alguém falando, o
# vídeo fica como veio. Pedido do Rafael (10/12/2026, depois da P371 1): DECISOES.md, Shopee Vídeo.
PROMPT_DA_FALA_OU_CANTO = (
    "Ouça o vídeo inteiro: ele tem música, e o reconhecimento de voz ouviu palavras nele.\n"
    "\"fala\": true quando alguém fala no vídeo (conversando, explicando, mostrando o produto ou narrando), com a voz "
    "de quem aparece ou de quem narra sem aparecer; false quando ninguém fala.\n"
    "\"canto\": true quando alguém canta no vídeo: a letra de uma música cantada (o rap também), mesmo baixinha e "
    "mesmo junto com alguém falando; false quando a música não tem ninguém cantando.\n"
    "Responda só com um JSON, como {\"fala\": true, \"canto\": false}."
)
# Os porquês fixos de o vídeo com a música abafando a fala ficar como veio (o checkup conta por eles).
COM_CANTO, SEM_FALA, SEM_A_IA = "alguém canta", "a IA não ouviu fala", "sem a resposta da IA"


def _resposta_da_ia(video, pedido):
    """O JSON que a IA respondeu ouvindo o vídeo (dict); {} quando ela não respondeu."""
    import asyncio
    import json
    import re

    import api_gemini
    try:
        resposta = asyncio.run(api_gemini.analisar_video_gemini(video, pedido))
    except Exception:
        return {}
    achado = re.search(r"\{.*\}", resposta or "", re.S)
    try:
        dados = json.loads(achado.group(0)) if achado else {}
    except ValueError:
        return {}
    return dados if isinstance(dados, dict) else {}


def alguem_fala(video):
    """A IA, ouvindo o vídeo, diz se alguém fala nele (o canto não conta): True ou False; None sem a resposta dela."""
    fala = _resposta_da_ia(video, PROMPT_DA_FALA_OU_CANTO).get("fala")
    return fala if isinstance(fala, bool) else None


def porque_nao_separar(video):
    """
    "" quando a IA, ouvindo o vídeo, diz que alguém fala nele e ninguém canta; senão, o porquê fixo: COM_CANTO (com ou
    sem alguém falando), SEM_FALA ou SEM_A_IA (sem a resposta dela, o vídeo também fica como veio).
    """
    dados = _resposta_da_ia(video, PROMPT_DA_FALA_OU_CANTO)
    fala, canto = dados.get("fala"), dados.get("canto")
    if not isinstance(fala, bool) or not isinstance(canto, bool):
        return SEM_A_IA
    if canto:
        return COM_CANTO
    return "" if fala else SEM_FALA


# --- Nos vídeos que vão ao ar (P371 1) ---
# Nos rascunhos do robô e no modo assistente (o vídeo do Rafael; no grupo dos amigos, não), o vídeo em
# que alguém fala por cima de uma música que abafa a fala vai com a fala separada, no volume das nossas músicas, e a
# música bem baixa; o resto vai como veio. A voz é a do próprio vídeo: sem o Rótulo de IA.
# Escolha do Rafael (10/12/2026, P371 1): DECISOES.md, Shopee Vídeo.
SEPARACAO_NOS_POSTS = True
DURACAO_MAXIMA_NOS_POSTS = 180.0
SEPARADO = "separado"
# O registro de cada vídeo com fala que vai ao ar (textos fixos: o checkup conta por eles).
PROCESSO_DA_SEPARACAO = "edição do vídeo: separação da voz e da música"
FALA_SEPARADA, SEM_ABAFAR, FICA_COMO_VEIO = "fala separada", "a música não abafa a fala", "fica como veio"
SEM_A_SEPARACAO = "a separação falhou"
SEM_O_MODELO, SEM_O_SOM, MISTURA_QUE_FALHOU = "o modelo não abriu", "o som do vídeo não abriu", "a mistura falhou"


def _numeros(separado):
    return f"a fala em {_volume(separado[2])} e a música em {_volume(separado[3])}"


def _separar(video, destino, pasta):
    """(resultado, detalhe, ok) para o registro, com o vídeo separado em destino quando o resultado é FALA_SEPARADA."""
    try:
        prever = _modelo()
    except Exception:
        return SEM_A_SEPARACAO, SEM_O_MODELO, False
    separado = separar_o_video(video, pasta, prever)
    if not separado:
        return SEM_A_SEPARACAO, SEM_O_SOM, False
    _guardar_a_musica(video, separado[1])
    if not musica_abafa(separado[2], separado[3]):
        return SEM_ABAFAR, _numeros(separado), None
    porque = porque_nao_separar(video)
    if porque:
        return FICA_COMO_VEIO, f"{porque}; {_numeros(separado)}", None
    if not remisturar(video, separado, destino):
        return SEM_A_SEPARACAO, MISTURA_QUE_FALHOU, False
    # A abertura do vídeo separado toca essa mesma música, sem separar de novo o que acabou de ser juntado.
    _guardar_a_musica(destino, separado[1], narracao.ganho(separado[3], narracao.VOLUME_DO_FUNDO))
    return FALA_SEPARADA, _numeros(separado), True


def separar_para_postar(video, destino):
    """
    A separação da voz e da música no vídeo que vai ao ar (P371 1). No vídeo com som e com fala (o reconhecimento de
    voz ouve pelo menos PALAVRAS_DA_FALA palavras), de DURACAO_MINIMA a DURACAO_MAXIMA_NOS_POSTS s, o modelo separa a
    fala da música; quando a música abafa a fala (musica_abafa) e a IA diz que alguém fala e ninguém canta
    (porque_nao_separar), o vídeo com a fala no volume das nossas músicas e a música bem baixa fica em destino, para a
    edição de sempre. Devolve SEPARADO (o vídeo em destino) ou "" (o vídeo vai como veio). O registro anota cada
    vídeo com fala, com o porquê fixo.
    """
    if not SEPARACAO_NOS_POSTS or not video or not os.path.exists(video):
        return ""
    if not DURACAO_MINIMA <= videos.duracao(video) <= DURACAO_MAXIMA_NOS_POSTS or videos.mudo(video):
        return ""
    palavras = videos.palavras_faladas(video)
    if not palavras or len(palavras) < PALAVRAS_DA_FALA:
        return ""
    pasta = os.path.splitext(destino)[0] + "_separacao"
    try:
        os.makedirs(pasta, exist_ok=True)
        resultado, detalhe, ok = _separar(video, destino, pasta)
    except Exception as e:
        resultado, detalhe, ok = SEM_A_SEPARACAO, f"erro ({type(e).__name__})", False
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    if resultado != FALA_SEPARADA and os.path.exists(destino):
        os.remove(destino)
    registro_processos.registrar("shopee_video", PROCESSO_DA_SEPARACAO, resultado, detalhe, ok=ok)
    return SEPARADO if resultado == FALA_SEPARADA else ""


# --- A instalação e as amostras (video_ia.yml) ---

def instalar():
    """O modelo em PASTA_DO_MODELO, só se falta; no fim, um teste de 2 s de som pelo modelo."""
    os.makedirs(PASTA_DO_MODELO, exist_ok=True)
    caminho = os.path.join(PASTA_DO_MODELO, MODELO)
    if os.path.exists(caminho) and os.path.getsize(caminho) > TAMANHO_MINIMO_DO_MODELO:
        print(f"Modelo da separação: já baixado ({os.path.getsize(caminho) // 1_000_000} MB)")
    else:
        if shutil.disk_usage(PASTA_DO_MODELO).free < LIVRE_PARA_BAIXAR:
            print(f"Modelo da separação: não baixado (menos de {LIVRE_PARA_BAIXAR // 1024 ** 3} GB livres no disco)")
            return 1
        parcial = caminho + ".baixando"
        try:
            urllib.request.urlretrieve(ENDERECO_DO_MODELO + MODELO, parcial)
        except Exception as e:
            print(f"Modelo da separação: não baixado ({type(e).__name__})")
            return 1
        os.replace(parcial, caminho)
        print(f"Modelo da separação: baixado ({os.path.getsize(caminho) // 1_000_000} MB)")
    try:
        prever = _modelo()
        teste = (0.1 * np.sin(2 * np.pi * 440 * np.arange(2 * TAXA) / TAXA)).astype(np.float32)
        voz, resto = separar(np.stack([teste, teste]), prever)
    except Exception as e:
        print(f"Teste da separação: falhou ({type(e).__name__})")
        return 1
    print(f"Teste da separação: ok ({voz.shape[1] / TAXA:.1f} s de som)")
    return 0


def _volume(valor):
    return f"{valor:.1f} LUFS" if valor is not None else "sem a medida"


def escolher_videos(prever, pasta_base):
    """
    Até AMOSTRAS vídeos da fonte com fala e com a música abafando a fala, sem ninguém cantando (porque_nao_separar),
    com o produto: [(arquivo, duração, separado, (nome, link))], cada um já separado numa pasta dentro de pasta_base.
    """
    escolhidos, olhados, abafados, fora = [], 0, 0, {}
    for _id, arquivo, link, _legenda in narracao._candidatos():
        if len(escolhidos) >= AMOSTRAS or olhados >= VIDEOS_OLHADOS:
            break
        if not arquivo or not link or not os.path.exists(arquivo) or not arquivo.lower().endswith(".mp4"):
            continue
        duracao = videos.duracao(arquivo)
        if not DURACAO_MINIMA <= duracao <= DURACAO_MAXIMA or videos.mudo(arquivo):
            continue
        olhados += 1
        palavras = videos.palavras_faladas(arquivo)
        if not palavras or len(palavras) < PALAVRAS_DA_FALA:
            continue
        pasta = os.path.join(pasta_base, f"video_{olhados}")
        os.makedirs(pasta, exist_ok=True)
        separado = separar_o_video(arquivo, pasta, prever)
        if not separado or not musica_abafa(separado[2], separado[3]):
            shutil.rmtree(pasta, ignore_errors=True)
            continue
        abafados += 1
        porque = porque_nao_separar(arquivo)
        if porque:
            fora[porque] = fora.get(porque, 0) + 1
            shutil.rmtree(pasta, ignore_errors=True)
            continue
        produto = narracao._produto(link)
        if not produto:
            shutil.rmtree(pasta, ignore_errors=True)
            continue
        escolhidos.append((arquivo, duracao, separado, (produto[0], produto[2])))
    porques = "".join(f"; {quantos} com o porquê \"{porque}\"" for porque, quantos in sorted(fora.items()))
    print(f"Vídeos olhados: {olhados}; com a música abafando a fala: {abafados}{porques}; com alguém falando, sem "
          f"canto, e com o produto: {len(escolhidos)}")
    return escolhidos


def legenda_da_amostra(numero, total, momento, separado, nome, link):
    """A legenda de cada vídeo da amostra no privado do Rafael: qual amostra, antes ou depois, os volumes e o produto."""
    _voz, _musica, volume_da_voz, volume_da_musica = separado
    if momento == "antes":
        explicacao = (f"o som como veio: a fala em {_volume(volume_da_voz)} e a música em {_volume(volume_da_musica)}"
                      " (quanto mais perto de zero, mais alto)")
    else:
        explicacao = (f"a fala separada pela IA, no volume das nossas músicas ({narracao.VOLUME_DA_VOZ:.0f} LUFS), e a "
                      f"música bem baixa ({narracao.VOLUME_DO_FUNDO:.0f} LUFS)")
    legenda = f"🎚️ Amostra {numero} de {total}, {momento.upper()}: {explicacao}.\n\n📦 {nome}\n🔗 {link}"
    return legenda[:narracao.LIMITE_DA_LEGENDA]


def fazer_as_amostras():
    """As amostras no privado do Rafael, cada uma com o antes e o depois; o log só com números."""
    import avisar_rafael
    try:
        prever = _modelo()
    except Exception as e:
        print(f"O modelo da separação não abriu ({type(e).__name__}): rode antes a ação separacao-instalar")
        return 1
    os.makedirs(PASTA, exist_ok=True)
    try:
        escolhidos = escolher_videos(prever, PASTA)
        if not escolhidos:
            print("Nenhum vídeo com fala sem canto e a música abafando, com o produto, na fonte agora")
            return 1
        avisar_rafael.mandar_texto(
            f"🎚️ As amostras da separação da voz e da música: {len(escolhidos)} vídeo(s) da Fonte dos Vídeos em que "
            "alguém fala por cima de uma música que abafa a fala, sem ninguém cantando, cada um com o ANTES (o som "
            "como veio) e o DEPOIS (a fala separada por uma IA grátis, aqui no servidor, e a música bem baixa), como o "
            "robô faz nos vídeos que vão ao ar (P371).")
        mandados = 0
        for numero, (arquivo, duracao, separado, (nome, link)) in enumerate(escolhidos, start=1):
            depois = os.path.join(os.path.dirname(separado[0]), "depois.mp4")
            if not remisturar(arquivo, separado, depois):
                print(f"Amostra {numero}: vídeo de {duracao:.0f} s, a mistura falhou")
                continue
            antes_foi = avisar_rafael.mandar_video(
                arquivo, legenda_da_amostra(numero, len(escolhidos), "antes", separado, nome, link))
            depois_foi = avisar_rafael.mandar_video(
                depois, legenda_da_amostra(numero, len(escolhidos), "depois", separado, nome, link))
            mandados += bool(antes_foi) + bool(depois_foi)
            print(f"Amostra {numero}: vídeo de {duracao:.0f} s; a fala em {_volume(separado[2])} e a música em "
                  f"{_volume(separado[3])}; antes {'mandado' if antes_foi else 'não mandado'}, depois "
                  f"{'mandado' if depois_foi else 'não mandado'}")
        print(f"Vídeos mandados ao privado: {mandados}")
        return 0 if mandados else 1
    finally:
        shutil.rmtree(PASTA, ignore_errors=True)


def main(argumentos):
    if argumentos == ["instalar"]:
        return instalar()
    if argumentos == ["amostras"]:
        # Os módulos logam nomes e links; aqui o log é público, e o resultado sai pelos prints.
        logging.disable(logging.CRITICAL)
        try:
            return fazer_as_amostras()
        finally:
            logging.disable(logging.NOTSET)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
