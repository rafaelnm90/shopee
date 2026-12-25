"""
tempo.py VIDEO: a voz inteira e o tempo de cada frase e de cada palavra. Corta as frases no silêncio, põe as pausas do
roteiro e escreve VIDEO/voz.wav e VIDEO/tempo.json (a linha do tempo das cenas, da legenda e do som). O pedido sem a
gravação entra com o tempo estimado, para as cenas andarem enquanto a voz não chega.
"""
import glob
import json
import os
import sys

import numpy as np

import som
import voz

R = som.TAXA
COMECO = 0.25          # a voz entra logo: nenhum vídeo começa mudo
LETRAS_POR_SEGUNDO = 9.3


def gravacoes(video):
    """pedido → (wav, palavras ouvidas), o mais novo de cada um."""
    achadas = {}
    for caminho in sorted(glob.glob(os.path.join(video, "vozes", "*", "vozes.json"))):
        with open(caminho, encoding="utf-8") as arquivo:
            for nome, f in json.load(arquivo)["falas"].items():
                if f.get("palavras"):
                    achadas[nome] = (os.path.join(os.path.dirname(caminho), nome + ".wav"), f["palavras"], f["texto"])
    return achadas


def estimadas(texto, t):
    """As palavras da frase ainda sem a gravação, pelo tamanho de cada uma."""
    palavras = texto.split()
    total, dura, k, saida = sum(len(p) for p in palavras), sum(c.isalpha() for c in texto) / LETRAS_POR_SEGUNDO, 0, []
    for p in palavras:
        saida.append([p, round(t + dura * k / total, 3), round(t + dura * (k + len(p)) / total, 3)])
        k += len(p)
    return dura, saida


def main(video):
    r, g = voz.roteiro(video), gravacoes(video)
    pedacos, tempos, t = [], {}, COMECO
    for pedido in r.PEDIDOS:
        frases = voz.frases(r, pedido)
        textos = [voz.limpo(f[1]) for f in frases]
        x = None
        if pedido in g and g[pedido][2] == " ".join(textos):
            x = som.filtrar(som.ler(g[pedido][0]), "highpass=f=70")
            alinhadas = som.alinhar(g[pedido][1], textos)
            cortes = som.cortes(x, alinhadas)
        else:
            print("sem a gravação de agora:", pedido)
        for n, (chave, com_cortes, pausa) in enumerate(frases):
            if x is None:
                dura, palavras = estimadas(textos[n], t)
                trecho = np.zeros(int(dura * R))
            else:
                a, b = cortes[n]
                trecho = x[int(a * R):int(b * R)].copy()
                borda = int(0.012 * R)
                trecho[:borda] *= np.linspace(0, 1, borda)
                trecho[-borda:] *= np.linspace(1, 0, borda)
                palavras = [[p, round(t + max(0, c - a), 3), round(t + min(f, b) - a, 3)] for p, c, f in alinhadas[n]]
            dura = len(trecho) / R
            tempos[chave] = {"de": round(t, 3), "ate": round(t + dura, 3), "pausa": pausa, "legenda": com_cortes,
                             "palavras": palavras}
            pedacos.append((t, trecho))
            t += dura + pausa
    total = np.zeros(int(t * R) + 1)
    for em, trecho in pedacos:
        i = int(em * R)
        total[i:i + len(trecho)] += trecho
    som.gravar(os.path.join(video, "voz.wav"), total)
    with open(os.path.join(video, "tempo.json"), "w", encoding="utf-8") as arquivo:
        json.dump({"duracao": round(t, 3), "frases": tempos}, arquivo, ensure_ascii=False, indent=0)
    print("duração", round(t, 1), "s")
    for c, f in tempos.items():
        print(c, f["de"], f["ate"], "+", f["pausa"], voz.limpo(f["legenda"])[:70])


if __name__ == "__main__":
    main(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
