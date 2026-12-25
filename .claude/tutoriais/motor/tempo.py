"""
tempo.py VIDEO: a voz inteira e o tempo de cada frase e de cada palavra. Corta as frases no silêncio, põe as pausas do
roteiro e escreve VIDEO/voz.wav e VIDEO/tempo.json (a linha do tempo das cenas, da legenda e do som). O pedido sem a
gravação entra com o tempo estimado, para as cenas andarem enquanto a voz não chega.

Cada pedido volta num ritmo e com uma melodia: a 1ª linha diz as letras por segundo e a altura (Hz) de cada um. O que veio
mais lento que os outros anda um pouco mais depressa com RITMO no roteiro ({"fim": 1.1}, no máximo 1.15), e PAUSA_DENTRO (em
segundos) é o maior silêncio de dentro de uma frase. O que veio grave e sem melodia (abaixo de 130-165-210) se grava de novo.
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


def encurtar_silencios(x, palavras, maximo):
    """O trecho com cada silêncio comprido no tamanho máximo, tirado do meio dele, e as palavras no tempo novo."""
    db = som.forca(x, 0.01)
    quieto, tirar, i = list(db < max(np.percentile(db, 8) + 12, -48)) + [False], [], 0
    while i < len(quieto):
        f = i
        while quieto[f]:
            f += 1
        sobra = (f - i) / 100 - maximo
        if 0 < i and f < len(quieto) - 1 and sobra > 0.05:
            meio = (i + f) / 200
            tirar.append((meio - sobra / 2, meio + sobra / 2))
        i = max(f, i + 1)
    n = int(0.01 * R)
    for a, b in reversed(tirar):
        antes, depois = x[:int(a * R)].copy(), x[int(b * R):].copy()
        rampa = np.linspace(0, 1, n)
        depois[:n] = depois[:n] * rampa + x[int(a * R):int(a * R) + n] * (1 - rampa)
        x = np.concatenate([antes, depois])
    menos = lambda t: sum(min(max(t - a, 0), b - a) for a, b in tirar)
    return x, [(p, c - menos(c), f - menos(f)) for p, c, f in palavras]


def main(video):
    r, g = voz.roteiro(video), gravacoes(video)
    pedacos, tempos, t = [], {}, COMECO
    ritmos, maximo, falado = getattr(r, "RITMO", {}), getattr(r, "PAUSA_DENTRO", None), {}
    for pedido in r.PEDIDOS:
        frases = voz.frases(r, pedido)
        textos = [voz.limpo(f[1]) for f in frases]
        x = None
        if pedido in g and g[pedido][2] == " ".join(textos):
            x = som.filtrar(som.ler(g[pedido][0]), "highpass=f=70")
            alinhadas, ritmo = som.alinhar(g[pedido][1], textos), ritmos.get(pedido, 1)
            if ritmo != 1:
                x = som.filtrar(x, f"atempo={ritmo}")
                alinhadas = [[(p, c / ritmo, f / ritmo) for p, c, f in frase] for frase in alinhadas]
            cortes = som.cortes(x, alinhadas)
        else:
            print("sem a gravação de agora:", pedido)
        for n, (chave, com_cortes, pausa) in enumerate(frases):
            if x is None:
                dura, palavras = estimadas(textos[n], t)
                trecho = np.zeros(int(dura * R))
            else:
                a, b = cortes[n]
                trecho, ouvidas = x[int(a * R):int(b * R)].copy(), [(p, c - a, f - a) for p, c, f in alinhadas[n]]
                if maximo:
                    trecho, ouvidas = encurtar_silencios(trecho, ouvidas, maximo)
                borda = int(0.012 * R)
                trecho[:borda] *= np.linspace(0, 1, borda)
                trecho[-borda:] *= np.linspace(1, 0, borda)
                palavras = [[p, round(t + max(0, c), 3), round(t + min(f, len(trecho) / R), 3)] for p, c, f in ouvidas]
                falado.setdefault(pedido, ([], []))[0].extend(palavras)
                falado[pedido][1].append(trecho)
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
    print("duração", round(t, 1), "s;", "; ".join(
        f"{k}: {sum(sum(c.isalnum() for c in p) for p, _, _ in ps) / sum(f - c for _, c, f in ps):.1f} letras/s, "
        f"{'-'.join(map(str, som.melodia(np.concatenate(xs))))} Hz" for k, (ps, xs) in falado.items()))
    for c, f in tempos.items():
        print(c, f["de"], f["ate"], "+", f["pausa"], voz.limpo(f["legenda"])[:70])


if __name__ == "__main__":
    main(sys.argv[1]) if len(sys.argv) == 2 else sys.exit(__doc__)
