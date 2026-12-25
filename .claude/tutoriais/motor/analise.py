"""
analise.py VIDEO [ARQUIVO.mp4]: os números de um vídeo pronto, para comparar com os de antes (o ANALISE.md): quanto demora até o
passo 1, quanto dura o fecho, o ritmo da voz, quanto da tela está ocupada e os momentos vazios ou parados demais.
"""
import json
import os
import subprocess
import sys

import numpy as np

POR_SEGUNDO = 4
LARGO, ALTO = 480, 270
COLUNAS, LINHAS = 12, 5          # a tela em quadradinhos, sem a faixa da legenda
VAZIA, PARADA = 0.24, 2.6        # menos quadradinhos ocupados que isso é tela vazia; mais segundos que isso sem mexer é parada


def quadros(arquivo):
    bruto = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-vf", f"fps={POR_SEGUNDO},scale={LARGO}:{ALTO},format=gray", "-f",
                            "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(bruto, np.uint8).reshape(-1, ALTO, LARGO).astype(np.float32)


def ocupada(q):
    """Quanto da tela tem alguma coisa, de 0 a 1: os quadradinhos com detalhe, sem a legenda e sem a etiqueta do passo."""
    alto = int(ALTO * .82)
    cheios, total = 0, 0
    for i in range(LINHAS):
        for j in range(COLUNAS):
            if i == 0 and j < 3:
                continue
            c = q[alto * i // LINHAS:alto * (i + 1) // LINHAS, LARGO * j // COLUNAS:LARGO * (j + 1) // COLUNAS]
            total += 1
            cheios += np.abs(np.diff(c, axis=1)).max() > 14 or np.abs(np.diff(c, axis=0)).max() > 14
    return cheios / total


def trechos(marcas, minimo):
    """Os trechos seguidos de True com `minimo` segundos ou mais: [(de, ate)]."""
    saida, de = [], None
    for i, m in enumerate([*marcas, False]):
        if m and de is None:
            de = i
        if not m and de is not None:
            if (i - de) / POR_SEGUNDO >= minimo:
                saida.append((de / POR_SEGUNDO, i / POR_SEGUNDO))
            de = None
    return saida


def main(video, arquivo=None):
    caminho = next(c for c in (f"{video}/tempo.json", f"{video}/cenas/tempo.json") if os.path.exists(c))
    with open(caminho, encoding="utf-8") as f:
        t = json.load(f)
    frases, dura = list(t["frases"].items()), t["duracao"]
    falando = sum(f["ate"] - f["de"] for _, f in frases)
    letras = sum(c.isalpha() for _, f in frases for p in f["palavras"] for c in p[0])
    fecho = dura - t["frases"]["f1"]["de"]
    print(f"{dura:.0f} s; passo 1 aos {t['frases']['b1']['de']:.0f} s; fecho de {fecho:.0f} s ({fecho / dura * 100:.0f}%); "
          f"{letras / falando:.1f} letras por segundo; {len(frases)} frases, a maior de {max(f['ate'] - f['de'] for _, f in frases):.1f} s")
    q = quadros(arquivo or f"{video}/saida/pronto.mp4")
    o = np.array([ocupada(x) for x in q])
    mexe = np.array([99.0, *[np.abs(b - a)[:int(ALTO * .82)].mean() for a, b in zip(q, q[1:])]])
    onde = lambda s: next((k for k, f in reversed(frases) if f["de"] - .2 <= s), frases[0][0])
    print(f"tela ocupada: {np.median(o) * 100:.0f}% no meio do caminho; vazia (menos de {VAZIA * 100:.0f}%) em {(o < VAZIA).mean() * 100:.0f}% do tempo")
    for nome, marcas, minimo in (("vazia", o < VAZIA, 1.0), ("parada", mexe < .12, PARADA)):
        for de, ate in trechos(marcas, minimo):
            print(f"  {nome}: {de:.1f} a {ate:.1f} s ({onde(de)})")


if __name__ == "__main__":
    main(*sys.argv[1:]) if len(sys.argv) in (2, 3) else sys.exit(__doc__)
