"""mistura.py VIDEO SAIDA.wav: a voz, a música baixinha do roteiro (MUSICA) e os sons das cenas (VIDEO/sons.json) num som só, a -14 LUFS."""
import json, os, subprocess, sys
import numpy as np
import som
import efeitos
import voz as voz_do_canal
R = som.TAXA
# música: compasso em s, 1º e último compasso do trecho que se repete, total de compassos (o último é o do acorde final)
MUSICAS = {"divertida": (4 * 60 / 124, 8, 28, 32), "calma": (4 * 60 / 78, 2, 18, 20), "aconchegante": (60 / 21, 8, 20, 21)}

# no fim, sem ninguém falando, quanto a música sobe (o acorde final da aconchegante já é baixinho)
NO_FIM = {"divertida": -4.0, "calma": -4.0, "aconchegante": 3.0}


def musica(nome, dura, fala_ate, volta):
    """A música do vídeo inteiro, de `dura` s: o trecho dela se repete quantas vezes precisar, contado do fim para o
    começo, para o acorde final soar logo depois da última palavra (`fala_ate`)."""
    comp, ini, fim, total = MUSICAS[nome]
    x = som.ler(f"{som.MIDIA}/musica_{nome}.m4a", canais=2)
    x = x * 10 ** ((-16 - som.volume(x)["I"]) / 20)
    acorde = fala_ate + .05                    # quando o último compasso começa
    antes, anda = int(acorde // comp), acorde % comp    # os compassos inteiros antes dele, e o pedaço de compasso do começo
    n = antes + 1
    partes, falta = [(ini, total)], n - (total - ini)
    while falta > 0:
        k = min(falta, fim - ini)
        partes.insert(0, (fim - k, fim)); falta -= k
    s = np.zeros((int(dura * R) + R, 2)); em = 0.0; b = int(volta * R)
    for i, (a, z) in enumerate(partes):
        ultimo = i == len(partes) - 1
        a -= anda / comp if i == 0 else 0
        p = x[int(a * comp * R):(len(x) if ultimo else int(z * comp * R) + b)].copy()
        if i:
            p[:b] *= np.sqrt(np.linspace(0, 1, b))[:, None]
        if not ultimo:
            p[-b:] *= np.sqrt(np.linspace(1, 0, b))[:, None]
        j = int(em * R); m = min(len(p), len(s) - j); s[j:j + m] += p[:m]; em += (z - a) * comp
    print("música:", nome, partes, "acaba em", round(em, 2))
    return s[:int(dura * R)]


def main():
    video, saida = sys.argv[1:3]
    nome = voz_do_canal.roteiro(video).MUSICA
    T = json.load(open(f"{video}/tempo.json", encoding="utf-8")); dura = T["duracao"]
    n = int(dura * R)
    # a voz: cada frase no mesmo volume, um pouco mais de brilho (o ouvido mais velho perde o agudo)
    voz = som.ler(f"{video}/voz.wav")[:n]; voz = np.pad(voz, (0, n - len(voz)))
    fr = list(T["frases"].values())
    lv = [20 * np.log10(np.sqrt(np.mean(voz[int(f["de"] * R):int(f["ate"] * R)] ** 2)) + 1e-9) for f in fr]
    alvo = float(np.median(lv)); print("volume das frases: de", round(min(lv), 1), "a", round(max(lv), 1), "dB")
    for f, v in zip(fr, lv):
        voz[int(f["de"] * R):int(f["ate"] * R)] *= 10 ** (np.clip(alvo - v, -5, 5) / 20)
    voz = som.filtrar(voz, "equalizer=f=3000:t=q:w=0.9:g=2.5,equalizer=f=220:t=q:w=1:g=-1.5,acompressor=threshold=-22dB:ratio=2.2:attack=10:release=160:makeup=1")[:n]
    voz = np.pad(voz, (0, n - len(voz))); voz *= 10 ** ((-17 - som.volume(voz)["I"]) / 20)
    # a música: bem baixa enquanto ela fala, sobe nas pausas e no fim
    fala = np.zeros(n // 480 + 1)
    for f in fr:
        fala[int(f["de"] * 100):int(f["ate"] * 100) + 1] = 1
    alvo_db = np.where(fala > 0, -24.0, -17.0); ult = int(fr[-1]["ate"] * 100); alvo_db[ult:] = NO_FIM[nome]
    prim = int(fr[0]["de"] * 100); alvo_db[:prim] = -12.0
    g = np.empty(len(alvo_db)); v = alvo_db[0]
    for i, a in enumerate(alvo_db):
        # antecipa a fala em 0,25 s, desce depressa e sobe devagar
        a = min(alvo_db[i:i + 25].min(), a); v += (a - v) * (.10 if a < v else .022); g[i] = v
    ganho = 10 ** (np.interp(np.arange(n) / 480, np.arange(len(g)), g) / 20)
    mus = musica(nome, dura, fr[-1]["ate"], .03) * ganho[:, None]
    fim = int(.8 * R); mus[-fim:] *= np.linspace(1, 0, fim)[:, None] ** 1.5; ent = int(.05 * R); mus[:ent] *= np.linspace(0, 1, ent)[:, None]
    # os sons da edição
    ef = np.zeros((n + 3 * R, 2)); conta = {}
    for s in json.load(open(f"{video}/sons.json", encoding="utf-8")):
        x, pico = efeitos.SONS[s["tipo"]]; conta[s["tipo"]] = conta.get(s["tipo"], 0) + 1
        i = int(max(0, s["t"]) * R); y = x * pico * s["volume"]
        lado = np.linspace(.5, -.5, len(x)) if s["tipo"] == "sopro" else np.zeros(len(x))
        if i + len(x) <= len(ef):
            ef[i:i + len(x), 0] += y * np.sqrt((1 - lado) / 2) * 1.414; ef[i:i + len(x), 1] += y * np.sqrt((1 + lado) / 2) * 1.414
    print("sons:", conta)
    # quem ouve pouco perde a palavra com um som por cima: embaixo de cada uma, o som fica 10 dB abaixo da voz
    forca = lambda y, de, ate: 20 * np.log10(np.sqrt(np.mean(y[int(de * R):int(ate * R)] ** 2)) + 1e-7)
    palavras = [(k, p, de, max(ate, de + .08)) for k, f in T["frases"].items() for p, de, ate in f["palavras"]]
    em_cima = lambda y, de, ate: max(forca(y, a, a + .08) for a in np.arange(max(0, de - .04), ate, .04)) - forca(voz, de, ate)
    desce, um = np.ones(n), ef[:n].mean(axis=1); baixados = 0
    for _, _, de, ate in palavras:
        d = em_cima(um, de, ate) + 10
        if d > 0:
            a, b = int(max(0, de - .06) * R), int((ate + .04) * R); desce[a:b] = np.minimum(desce[a:b], 10 ** (-min(d, 14) / 20)); baixados += 1
    janela = np.hanning(int(.05 * R)); desce = np.convolve(np.pad(desce, len(janela), mode="edge"), janela / janela.sum(), "same")[len(janela):-len(janela)]
    ef[:n] *= desce[:, None]; um = ef[:n].mean(axis=1)
    perto = [f"{k} {p} {de:.1f}s ({d:+.0f} dB)" for k, p, de, ate in palavras if (d := em_cima(um, de, ate)) > -7]
    print("palavras com o som baixado:", baixados, "; ainda alto:", ", ".join(perto) or "nenhuma")
    tudo = voz[:, None] + mus + ef[:n]
    v = som.volume(tudo); print("antes de fechar:", v)
    tudo = tudo * 10 ** ((-14 - v["I"]) / 20)
    cru = saida + ".cru.wav"                    # um para cada saída: as duas versões se misturam ao mesmo tempo
    som.gravar(cru, tudo)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", cru, "-af", "alimiter=limit=0.79:attack=4:release=60:level=disabled", "-ar", "48000", "-c:a", "pcm_s16le", saida], check=True)
    os.remove(cru)
    f = som.ler(saida, canais=2); print("pronto:", som.volume(f))
    m = f.mean(axis=1); q = [round(20 * np.log10(np.sqrt(np.mean(m[i:i + 12000] ** 2)) + 1e-7), 1) for i in range(0, len(m) - 12000, 12000)]
    print("0,25 s mais quieto:", min(q[:-3]), "em", q.index(min(q[:-3])) / 4, "s; o 1º:", q[0], "; mudos:", sum(a < -50 for a in q[:-3]))
    vf = np.concatenate([voz[int(x["de"] * R):int(x["ate"] * R)] for x in fr]); mf = np.concatenate([mus[int(x["de"] * R):int(x["ate"] * R)] for x in fr])
    print("a voz sobre a música:", round(som.volume(vf)["I"] - som.volume(mf)["I"], 1), "dB")


if __name__ == "__main__":
    main()
