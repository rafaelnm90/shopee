"""
A voz inteira e o tempo de cada frase e de cada palavra: corta as frases no silêncio, põe as pausas do roteiro e escreve
voz.wav e tempo.json (a linha do tempo que as duas edições usam). Bloco sem a gravação entra com o tempo estimado.
"""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "edicao"))
import som
import roteiro

AQUI = os.path.dirname(os.path.abspath(__file__))
R = som.TAXA
COMECO = 0.25          # a voz entra logo: nenhum vídeo começa mudo


def gravacoes():
    """nome do pedido → (wav, palavras ouvidas), o mais novo de cada um."""
    achadas = {}
    for pasta in sorted(glob.glob(os.path.join(AQUI, "vozes_teste", "*")) + glob.glob(os.path.join(AQUI, "vozes", "*"))):
        dados = json.load(open(os.path.join(pasta, "vozes.json"), encoding="utf-8"))["falas"]
        for nome, f in dados.items():
            if nome.endswith("sulafat") or "palavras" not in f:
                continue
            achadas[nome.replace("-gacrux", "")] = (os.path.join(pasta, nome + ".wav"), f["palavras"])
    return achadas


def main():
    g = gravacoes()
    pedacos, tempos, t = [], {}, COMECO
    for pedido, blocos in roteiro.PEDIDOS.items():
        frases = [f for b in blocos for f in roteiro.BLOCOS[b]]
        if pedido in g:
            wav, palavras = g[pedido]
            x = som.ler(wav)
            x = som.filtrar(x, "highpass=f=70")
            alinhadas = som.alinhar(palavras, [f[1] for f in frases])
            cortes = som.cortes(x, alinhadas)
        else:
            x = None
            print("sem a gravação:", pedido)
        for n, (chave, texto, pausa) in enumerate(frases):
            if x is not None:
                a, b = cortes[n]
                trecho = x[int(a * R):int(b * R)].copy()
                borda = int(0.012 * R)
                trecho[:borda] *= np.linspace(0, 1, borda)
                trecho[-borda:] *= np.linspace(1, 0, borda)
                pal = [[p, round(t + max(0, c - a), 3), round(t + min(f, b) - a, 3)] for p, c, f in alinhadas[n]]
            else:
                dura = sum(c.isalpha() for c in texto) / 9.3
                trecho = np.zeros(int(dura * R))
                ps, k, total = texto.split(), 0, sum(len(p) for p in texto.split())
                pal = []
                for p in ps:
                    pal.append([p, round(t + dura * k / total, 3), round(t + dura * (k + len(p)) / total, 3)])
                    k += len(p)
            dura = len(trecho) / R
            tempos[chave] = {"de": round(t, 3), "ate": round(t + dura, 3), "pausa": pausa, "texto": texto, "palavras": pal}
            pedacos.append((t, trecho))
            t += dura + pausa
    total = np.zeros(int(t * R) + 1)
    for em, trecho in pedacos:
        i = int(em * R)
        total[i:i + len(trecho)] += trecho
    som.gravar(os.path.join(AQUI, "voz.wav"), total)
    json.dump({"duracao": round(t, 3), "frases": tempos}, open(os.path.join(AQUI, "cenas", "tempo.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    print("duração", round(t, 1), "s")
    for c, f in tempos.items():
        print(c, f["de"], f["ate"], "+", f["pausa"], f["texto"][:60])


if __name__ == "__main__":
    main()
