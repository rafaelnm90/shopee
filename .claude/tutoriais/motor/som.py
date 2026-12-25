"""O som do tutorial: as frases da voz cortadas no silêncio, no lugar de cada uma, com a música baixinha e os sons do toque."""
import difflib
import os
import re
import subprocess
import unicodedata

import numpy as np

TAXA = 48000
MIDIA = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "midia"))


def ler(caminho, taxa=TAXA, canais=1):
    """O som do arquivo em números (−1 a 1)."""
    bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", caminho, "-ac", str(canais), "-ar", str(taxa), "-f", "f32le",
                            "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(bruto, np.float32).astype(np.float64)
    return x if canais == 1 else x.reshape(-1, canais)


def gravar(caminho, x, taxa=TAXA):
    canais = 1 if x.ndim == 1 else x.shape[1]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(taxa), "-ac", str(canais), "-i", "-",
                    "-c:a", "pcm_s24le", caminho], input=x.astype(np.float32).tobytes(), check=True)


def forca(x, janela=0.01, taxa=TAXA):
    """O volume de cada janela, em dB."""
    n = int(janela * taxa)
    m = len(x) // n
    return 20 * np.log10(np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(axis=1)) + 1e-7)


# o reconhecimento de voz escreve os números em algarismos, e o roteiro, por extenso
NUMEROS = {"1": "um", "2": "dois", "3": "tres", "4": "quatro", "5": "cinco", "6": "seis", "7": "sete", "8": "oito", "9": "nove",
           "10": "dez", "15": "quinze", "20": "vinte", "30": "trinta", "40": "quarenta", "50": "cinquenta"}


def _limpa(palavra):
    p = unicodedata.normalize("NFD", palavra.lower())
    p = re.sub(r"[^a-z0-9]", "", "".join(c for c in p if unicodedata.category(c) != "Mn"))
    return NUMEROS.get(p, p)


def alinhar(palavras, frases):
    """
    O começo e o fim de cada palavra do texto pelo que o reconhecimento ouviu: [[(palavra, começo, fim), ...] por frase].
    A que ele ouviu diferente ganha o tempo do buraco dela, dividido por letras.
    """
    texto = [(n, p) for n, frase in enumerate(frases) for p in frase.split() if _limpa(p)]
    a, b = [_limpa(p) for _, p in texto], [_limpa(p[2]) for p in palavras]
    tempo = [None] * len(texto)
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(n):
            tempo[i + k] = (palavras[j + k][0], palavras[j + k][1])
    i = 0
    while i < len(texto):
        if tempo[i]:
            i += 1
            continue
        f = i
        while f < len(texto) and not tempo[f]:
            f += 1
        de = tempo[i - 1][1] if i else 0.0
        ate = tempo[f][0] if f < len(texto) else (palavras[-1][1] if palavras else 0.0)
        pesos = [max(1, len(a[k])) for k in range(i, f)]
        t = de
        for k, peso in zip(range(i, f), pesos):
            d = max(0.0, ate - de) * peso / sum(pesos)
            tempo[k] = (t, t + d)
            t += d
        i = f
    saida = [[] for _ in frases]
    for (n, p), (c, f) in zip(texto, tempo):
        saida[n].append((p, c, f))
    return saida


def cortes(x, alinhadas, taxa=TAXA):
    """
    Onde cada frase começa e acaba no som: do silêncio antes da 1ª palavra ao silêncio depois da última. O limite entre
    duas frases é o ponto mais quieto entre elas.
    """
    db = forca(x, 0.01, taxa)
    piso = np.percentile(db, 8)
    limiar = max(piso + 12, -48)
    limites = [0.0]
    for antes, depois in zip(alinhadas, alinhadas[1:]):
        a, b = antes[-1][2] - 0.12, depois[0][1] + 0.12
        i, j = int(max(0, a) * 100), int(b * 100)
        trecho = db[i:max(j, i + 1)]
        # o meio do maior silêncio dentro do intervalo
        quieto = trecho < limiar
        melhor, corrida, inicio = (0, 0), 0, 0
        for k, q in enumerate(list(quieto) + [False]):
            if q:
                if corrida == 0:
                    inicio = k
                corrida += 1
            else:
                if corrida > melhor[0]:
                    melhor = (corrida, inicio)
                corrida = 0
        k = melhor[1] + melhor[0] // 2 if melhor[0] else int(np.argmin(trecho))
        limites.append((i + k) / 100)
    limites.append(len(x) / taxa)
    saida = []
    for a, b in zip(limites, limites[1:]):
        i, j = int(a * 100), min(int(b * 100), len(db))
        vivos = [k for k in range(i, j) if db[k] >= limiar]
        saida.append((max(a, vivos[0] / 100 - 0.05), min(b, vivos[-1] / 100 + 0.14)) if vivos else (a, b))
    return saida


def volume(x, taxa=TAXA):
    """O volume (LUFS) pelo ebur128 do ffmpeg."""
    canais = 1 if x.ndim == 1 else x.shape[1]
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(taxa), "-ac", str(canais), "-i", "-",
                        "-af", "ebur128=peak=true", "-f", "null", "-"], input=x.astype(np.float32).tobytes(),
                       capture_output=True)
    texto = r.stderr.decode()
    resumo = texto[texto.rfind("Summary:"):]
    pega = lambda nome: float(re.search(nome + r":\s+(-?[\d.]+|-inf)", resumo).group(1))
    return {"I": pega("I"), "LRA": pega("LRA"), "pico": pega("Peak")}


def filtrar(x, filtros, taxa=TAXA):
    canais = 1 if x.ndim == 1 else x.shape[1]
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(taxa), "-ac", str(canais), "-i", "-", "-af", filtros,
                        "-f", "f32le", "-ar", str(taxa), "-ac", str(canais), "-"], input=x.astype(np.float32).tobytes(),
                       capture_output=True, check=True)
    y = np.frombuffer(r.stdout, np.float32).astype(np.float64)
    return y if canais == 1 else y.reshape(-1, canais)


def melodia(x, taxa=TAXA):
    """A altura da voz (Hz): a baixa, a do meio e a alta (quartis, pelo YIN). Voz sem melodia tem as três perto uma da outra."""
    passo = taxa // 16000
    x, janela, saida = x[:len(x) // passo * passo].reshape(-1, passo).mean(axis=1), 640, []
    atrasos = np.arange(1, 229)                                   # de 70 Hz para cima, a 16 mil amostras por segundo
    for i in range(0, len(x) - janela - 229, 640):
        s = x[i:i + janela + 229]
        if np.sqrt((s[:janela] ** 2).mean()) < 0.015:
            continue
        d = ((np.lib.stride_tricks.sliding_window_view(s, janela)[1:229] - s[:janela]) ** 2).sum(axis=1)
        d = d * atrasos / np.maximum(np.cumsum(d), 1e-9)
        bons = [k for k in range(39, 227) if d[k] < 0.12 and d[k] <= d[k + 1]]
        if bons:
            saida.append(16000 / atrasos[bons[0]])
    return [round(float(v)) for v in np.percentile(saida, [25, 50, 75])] if saida else [0, 0, 0]
