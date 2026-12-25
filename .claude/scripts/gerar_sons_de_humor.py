#!/usr/bin/env python3
"""
Os sons das edições, feitos do zero (síntese), sem direitos de ninguém (P435 1): os de comédia (o "tan tan taaan", o
arranhão de disco, o boing, o apito subindo e descendo, os grilos, o "tum-dum-tsss" e a caixa registradora) e os das
passagens e dos textos (o pop, o whoosh e o impacto) e os da cena da frase do começo (o clique da luz, o pano da cortina, o
sopro, a lâmina, a caixa que se abre, o livro que se folheia e o zíper que corre), em WAV mono de 48 kHz, com o pico em 0,89. O Claude os usa
nas edições do scratchpad, e a midia/estilos/sons guarda os que o servidor usa (estilos_da_edicao.py e cena_da_frase.py), em
FLAC; nenhum robô importa este arquivo.

Uso: python3 .claude/scripts/gerar_sons_de_humor.py PASTA
"""
import numpy as np, wave, sys, os
R = 48000
rng = np.random.default_rng(7)
out = sys.argv[1]

def salvar(nome, x, pico=0.89):
    x = np.asarray(x, np.float64)
    x = x / (np.max(np.abs(x)) + 1e-9) * pico
    y = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    with wave.open(os.path.join(out, nome + ".wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes(y.tobytes())

def t_(d):
    return np.arange(int(d * R)) / R

def env(n, a=0.01, r=0.05):
    e = np.ones(n)
    na, nr = int(a * R), int(r * R)
    if na: e[:na] = np.linspace(0, 1, na)
    if nr: e[-nr:] *= np.linspace(1, 0, nr)
    return e

def lowpass(x, fc):
    # um polo, ida e volta (sem defasagem)
    a = np.exp(-2 * np.pi * fc / R)
    def um(v):
        y = np.empty_like(v); s = 0.0
        for i, val in enumerate(v):
            s = (1 - a) * val + a * s; y[i] = s
        return y
    return um(um(x)[::-1])[::-1]

def fft_filtro(x, lo=None, hi=None):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / R)
    m = np.ones_like(f)
    if lo: m *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4)
    if hi: m *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * m, len(x))

def reverb(x, tempo=0.9, mistura=0.25):
    n = int(tempo * R)
    ir = rng.standard_normal(n) * np.exp(-6.9 * np.arange(n) / n)
    ir = fft_filtro(ir, hi=5000)
    y = np.convolve(x, ir)
    y = np.concatenate([y, np.zeros(len(x) + n - len(y))])[: len(x) + n]
    y = y / (np.max(np.abs(y)) + 1e-9) * np.max(np.abs(x))
    seco = np.concatenate([x, np.zeros(n)])
    return seco * (1 - mistura) + y * mistura

def metal(f, d, vib=0.0, brilho=1.3, nh=24):
    t = t_(d)
    fase = 2 * np.pi * np.cumsum(f * (1 + vib * np.sin(2 * np.pi * 5.5 * t) * np.clip(t / 0.25, 0, 1))) / R
    s = sum(np.sin(k * fase) / k ** brilho for k in range(1, nh + 1))
    return s

# 1) "tan tan taaaan" dramático: metais graves + tímpano
def sting():
    partes = []
    for f, d, v in ((196, 0.20, 0), (196, 0.20, 0), (185, 1.25, 0.006)):
        n = int(d * R)
        s = metal(f, d, v) + 0.7 * metal(f / 2, d, v) + 0.35 * metal(f * 1.5, d, v)
        e = env(n, 0.012, 0.06 if d < 1 else 0.5) * (np.exp(-1.2 * t_(d)) if d > 1 else 1)
        s = s * e
        tt = t_(min(d, 0.5)); tim = np.sin(2 * np.pi * np.cumsum(70 * (1 + 0.6 * np.exp(-tt * 18))) / R) * np.exp(-tt * 7)
        s[: len(tim)] += 1.6 * tim
        partes.append(s); partes.append(np.zeros(int(0.06 * R)))
    x = np.concatenate(partes)
    return reverb(lowpass(x, 2600), 1.0, 0.3)

# 2) arranhão de disco: o "disco" tocado para frente e para trás
def scratch():
    base_t = t_(3.0)
    conteudo = (np.sin(2 * np.pi * 220 * base_t) + 0.6 * np.sin(2 * np.pi * 277 * base_t) + 0.5 * np.sin(2 * np.pi * 330 * base_t)
                + 0.9 * fft_filtro(rng.standard_normal(len(base_t)), 300, 6000))
    d = 0.42; t = t_(d)
    v = 9 * np.sin(2 * np.pi * (1 / 0.21) * t) * np.sin(np.pi * t / d) ** 0.5
    pos = 1.2 * R + np.cumsum(v)
    i0 = np.floor(pos).astype(int); fr = pos - i0
    x = conteudo[i0] * (1 - fr) + conteudo[i0 + 1] * fr
    x *= np.abs(v) ** 0.6 / np.max(np.abs(v)) ** 0.6
    x = fft_filtro(x, 120, 9000)
    return x * env(len(x), 0.005, 0.04)

# 3) boing de mola
def boing():
    d = 0.75; t = t_(d)
    f = 190 * (1 + 0.45 * t / d) * (1 + 0.35 * np.exp(-4.5 * t) * np.sin(2 * np.pi * 11 * t))
    fase = 2 * np.pi * np.cumsum(f) / R
    s = np.sin(fase) + 0.55 * np.sin(2 * fase) + 0.3 * np.sin(3 * fase) + 0.15 * np.sin(5 * fase)
    s *= np.exp(-3.2 * t) * env(len(t), 0.004, 0.05)
    clique = fft_filtro(rng.standard_normal(int(0.02 * R)), 800, 5000) * np.exp(-np.arange(int(0.02 * R)) / (0.004 * R))
    s[: len(clique)] += 0.8 * clique
    return s

# 4) apito subindo (cara desconfiada)
def apito_sobe():
    d = 0.55; t = t_(d)
    f = 520 * (1500 / 520) ** (t / d) * (1 + 0.025 * np.sin(2 * np.pi * 7 * t))
    s = np.sin(2 * np.pi * np.cumsum(f) / R) + 0.06 * fft_filtro(rng.standard_normal(len(t)), 2000, 8000)
    return s * env(len(t), 0.04, 0.09)

def apito_desce():
    d = 0.5; t = t_(d)
    f = 1700 * (600 / 1700) ** (t / d) * (1 + 0.02 * np.sin(2 * np.pi * 8 * t))
    s = np.sin(2 * np.pi * np.cumsum(f) / R)
    return s * env(len(t), 0.02, 0.08)

# 5) grilos (o silêncio constrangedor)
def grilos():
    d = 1.7; n = int(d * R); x = np.zeros(n)
    for fc, t0, passo in ((4350, 0.05, 0.42), (4780, 0.25, 0.47)):
        tc = t0
        while tc < d - 0.15:
            for k in range(3):
                a = int((tc + k * 0.032) * R); m = int(0.02 * R)
                tt = np.arange(m) / R
                x[a:a + m] += np.sin(2 * np.pi * fc * tt) * np.sin(np.pi * tt / 0.02) ** 2
            tc += passo + rng.uniform(-0.03, 0.03)
    noite = lowpass(rng.standard_normal(n), 300) * 0.5
    return x + noite * 0.4

# 6) "tum-dum-tsss" da piada
def badumtss():
    n = int(1.6 * R); x = np.zeros(n)
    def tambor(t0, f0, f1, dec, ruido):
        tt = t_(0.5); f = f1 + (f0 - f1) * np.exp(-tt * 25)
        s = np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-tt / dec)
        s += ruido * fft_filtro(rng.standard_normal(len(tt)), 1500, 7000) * np.exp(-tt / 0.06)
        a = int(t0 * R); x[a:a + len(s)] += s
    tambor(0.00, 260, 190, 0.09, 1.1)
    tambor(0.17, 160, 110, 0.18, 0.25)
    tambor(0.36, 130, 48, 0.28, 0.1)
    tt = t_(1.2)
    prato = fft_filtro(rng.standard_normal(len(tt)), 4500, 14000) * np.exp(-tt / 0.35)
    for _ in range(14):
        prato += 0.08 * np.sin(2 * np.pi * rng.uniform(3000, 9000) * tt) * np.exp(-tt / 0.4)
    a = int(0.36 * R); x[a:a + len(prato)] += 0.7 * prato
    return x

# 7) caixa registradora (ka-ching)
def kaching():
    n = int(1.1 * R); x = np.zeros(n)
    m = int(0.05 * R); x[:m] += fft_filtro(rng.standard_normal(m), 1000, 6000) * np.exp(-np.arange(m) / (0.01 * R))
    a = int(0.07 * R); x[a:a + m] += 0.8 * fft_filtro(rng.standard_normal(m), 1500, 7000) * np.exp(-np.arange(m) / (0.008 * R))
    tt = t_(0.95)
    for f0, amp in ((2100, 1), (2100 * 2.76, 0.6), (2100 * 5.4, 0.3), (2650, 0.8), (2650 * 2.76, 0.4)):
        b = int(0.14 * R); x[b:b + len(tt)] += amp * np.sin(2 * np.pi * f0 * tt) * np.exp(-tt / 0.28)
    return x

# 8) pop da palavra que aparece
def pop():
    d = 0.11; t = t_(d)
    f = 340 * (980 / 340) ** np.clip(t / 0.05, 0, 1)
    s = np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-t / 0.028)
    s += 0.25 * fft_filtro(rng.standard_normal(len(t)), 1500, 6000) * np.exp(-t / 0.004)
    return s * env(len(t), 0.002, 0.03)

# 9) whoosh curto da passagem: o ar que passa, do grave ao agudo e de volta
def whoosh():
    d = 0.42; t = t_(d); n = len(t)
    ruido = rng.standard_normal(n)
    x = np.zeros(n)
    centros = np.geomspace(350, 3800, 9)
    pos = np.interp(t / d, [0, 0.55, 1], [0, 1, 0.35]) * (len(centros) - 1)
    for i, fc in enumerate(centros):
        x += fft_filtro(ruido, fc / 1.35, fc * 1.35) * np.exp(-((pos - i) / 1.1) ** 2)
    volume = np.interp(t / d, [0, 0.5, 1], [0, 1, 0]) ** 1.7
    return x * volume

# 10) impacto: a pancada grave com o estalo no começo
def impacto():
    d = 0.95; t = t_(d)
    f = 42 + 95 * np.exp(-t * 16)
    s = np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-t / 0.26)
    s += 0.35 * np.sin(4 * np.pi * np.cumsum(f) / R) * np.exp(-t / 0.12)
    s += 0.5 * fft_filtro(rng.standard_normal(len(t)), 200, 3200) * np.exp(-t / 0.035)
    return reverb(s * env(len(t), 0.002, 0.15), 0.5, 0.18)

# 11) clique do interruptor: dois estalos secos com o corpo da caixinha e um grave curto, da luz que chega
def clique():
    d = 0.42; t = t_(d); x = np.zeros(len(t))
    for t0, amp in ((0.0, 0.7), (0.026, 1.0)):
        a = int(t0 * R); tt = t[: len(t) - a]
        x[a:] += amp * (fft_filtro(rng.standard_normal(len(tt)), 1400, 9000) * np.exp(-tt / 0.0045)
                        + 0.55 * np.sin(2 * np.pi * 1150 * tt) * np.exp(-tt / 0.010) + 0.35 * np.sin(2 * np.pi * 430 * tt) * np.exp(-tt / 0.016))
    x += 0.35 * np.sin(2 * np.pi * np.cumsum(58 + 40 * np.exp(-t * 22)) / R) * np.exp(-t / 0.10)
    return x * env(len(t), 0.0005, 0.06)

# 12) o pano da cortina que abre: um sopro grave e macio, com o roçar das dobras
def pano():
    d = 0.95; t = t_(d); n = len(t)
    ruido = rng.standard_normal(n)
    volume = np.interp(t / d, [0, 0.35, 0.62, 1], [0, 1, 0.75, 0]) ** 1.5
    x = fft_filtro(ruido, 180, 1500) + 0.35 * fft_filtro(ruido, 1500, 5200) * (0.6 + 0.4 * np.sin(2 * np.pi * np.cumsum(9 + 7 * t / d) / R))
    return x * volume

# 13) sopro: a imagem que clareia, do escuro ao aberto
def sopro():
    d = 0.80; t = t_(d); n = len(t)
    ruido = rng.standard_normal(n); x = np.zeros(n)
    centros = np.geomspace(300, 5200, 9)
    pos = np.interp(t / d, [0, 0.55, 1], [0, 7.2, 8])
    for i, fc in enumerate(centros):
        x += fft_filtro(ruido, fc / 1.4, fc * 1.4) * np.exp(-((pos - i) / 1.3) ** 2)
    return x * np.interp(t / d, [0, 0.45, 1], [0, 1, 0]) ** 1.6

# 14) a lâmina de luz: o chiado que sobe com o trilho por baixo, e o estalo seco no fim
def lamina():
    d = 0.36; t = t_(d); r = rng.standard_normal(len(t)); x = np.zeros(len(t))
    centros = np.geomspace(1700, 7800, 8); pos = (t / d) ** 0.8 * 7
    for i, c in enumerate(centros):
        x += fft_filtro(r, c / 1.3, c * 1.3) * np.exp(-((pos - i) / 1.0) ** 2)
    x *= 0.62 + 0.38 * (np.sin(2 * np.pi * np.cumsum(95 + 130 * t / d) / R) > 0.2)
    x *= np.interp(t / d, [0, 0.08, 0.85, 1], [0, 0.55, 1, 0]) ** 1.2
    tt = t_(0.16)
    fim = fft_filtro(rng.standard_normal(len(tt)), 1800, 9000) * np.exp(-tt / 0.012) * 1.5 + 0.8 * np.sin(2 * np.pi * 240 * tt) * np.exp(-tt / 0.02)
    y = np.concatenate([x / np.abs(x).max(), np.zeros(int(0.14 * R))]); a = int(0.335 * R)
    y[a:a + len(fim)] += fim[: len(y) - a] * 0.5
    return y

# 15) a caixa de presente: o lacre de papel que se parte, o papelão que se dobra e um brilho leve
def caixa():
    d = 1.25; t = t_(d); n = len(t)
    rasgo = fft_filtro(rng.standard_normal(n), 1500, 8500) * np.interp(t, [0, 0.012, 0.10, 0.17, 0.20], [0, 1, 0.7, 0.35, 0])
    rasgo *= 0.35 + 0.65 * np.repeat(rng.random(n // 150 + 1), 150)[:n] ** 1.6
    dobra = fft_filtro(rng.standard_normal(n), 180, 1500) * np.interp(t, [0.10, 0.34, 0.62, 0.95], [0, 1, 0.55, 0])
    range_ = np.zeros(n)
    for q in np.sort(rng.uniform(0.16, 0.62, 13)):
        a = int(q * R); k = np.arange(min(int(0.030 * R), n - a)) / R
        range_[a:a + len(k)] += ((np.sin(2 * np.pi * rng.uniform(260, 620) * k) + 0.6 * rng.standard_normal(len(k)))
                                 * np.exp(-k / 0.006) * rng.uniform(0.3, 1))
    ar = fft_filtro(rng.standard_normal(n), 500, 2600) * np.interp(t, [0.22, 0.52, 0.85, d], [0, 0.8, 0.25, 0])
    brilho = sum(np.sin(2 * np.pi * f * t + i) * np.exp(-np.clip(t - 0.14 - 0.045 * i, 0, None) / 0.30) * (t > 0.14 + 0.045 * i)
                 for i, f in enumerate((1568, 1976, 2349, 2960)))
    partes = ((0.62, rasgo), (0.60, dobra), (0.26, range_), (0.30, ar), (0.075, brilho))
    return sum(quanto * parte / np.abs(parte).max() for quanto, parte in partes) * np.interp(t, [0, d - 0.1, d], [1, 1, 0])

# 16) o livro: a capa dura que range e se solta, e três folhas que viram, cada uma um sopro que sobe e um estalinho no fim
def livro():
    d = 1.25; t = t_(d); n = len(t)
    x = fft_filtro(rng.standard_normal(n), 160, 900) * np.interp(t, [0, 0.10, 0.32, 0.55], [0, 1, 0.5, 0])
    x *= 0.55 / np.abs(x).max()
    for q, quando in enumerate((0.15, 0.30, 0.45, 0.59)):
        a = int(quando * R); k = np.arange(min(int(0.30 * R), n - a)) / R
        sobe = np.interp(k, [0, 0.10, 0.19, 0.24, 0.30], [0, 0.45, 1, 0.25, 0]) ** 1.3
        vento = fft_filtro(rng.standard_normal(len(k)), 900 + 250 * q, 6500) * sobe
        estalo = np.zeros(len(k)); b = int(0.19 * R); kk = k[: len(k) - b]
        estalo[b:] = fft_filtro(rng.standard_normal(len(kk)), 1800, 7500) * np.exp(-kk / 0.007)
        x[a:a + len(k)] += (0.62 * vento / np.abs(vento).max() + 0.30 * estalo / np.abs(estalo).max()) * (1 - 0.12 * q)
    return x * np.interp(t, [0, d - 0.1, d], [1, 1, 0])

# 17) o zíper: um estalinho por dente, mais rápido no meio da corrida, com o chiado do metal e a batida macia do cursor no fim
def ziper():
    corre = 0.66; t = t_(corre + 0.20); n = len(t)
    fase = np.cumsum(70 + 150 * np.sin(np.pi * np.clip(t / corre, 0, 1)) ** 0.8) / R
    dentes = np.nonzero(np.diff(np.floor(fase)) > 0)[0]
    z = np.zeros(n)
    for i, a in enumerate(dentes[dentes < corre * R]):
        k = np.arange(int(0.006 * R)) / R; q = a / R / corre
        agudo = 2300 + 2900 * np.sin(np.pi * q) ** 0.7
        estalo = (np.sin(2 * np.pi * agudo * k) + 0.7 * rng.standard_normal(len(k))) * np.exp(-k / 0.0011)
        z[a:a + len(k)] += estalo[: n - a] * (0.75 + 0.25 * (i % 2)) * np.interp(q, [0, 0.07, 0.9, 1], [0.35, 0.9, 1, 0.55])
    chia = fft_filtro(rng.standard_normal(n), 2600, 9500) * np.interp(t / corre, [0, 0.1, 0.8, 1.0, 1.05], [0, 0.5, 1, 0.5, 0])
    bate = np.zeros(n); a = int(corre * R); k = np.arange(n - a) / R
    bate[a:] = np.sin(2 * np.pi * 210 * k) * np.exp(-k / 0.022) + 0.5 * fft_filtro(rng.standard_normal(n - a), 1500, 6000) * np.exp(-k / 0.010)
    return sum(quanto * parte / np.abs(parte).max() for quanto, parte in ((0.62, z), (0.20, chia), (0.34, bate)))

for nome, fn in (("pop", pop), ("whoosh", whoosh), ("impacto", impacto), ("sting", sting), ("scratch", scratch), ("boing", boing), ("apito_sobe", apito_sobe),
                 ("apito_desce", apito_desce), ("grilos", grilos), ("badumtss", badumtss), ("kaching", kaching),
                 ("clique", clique), ("pano", pano), ("sopro", sopro), ("lamina", lamina), ("caixa", caixa), ("livro", livro),
                 ("ziper", ziper)):
    salvar(nome, fn())
    print("ok", nome)
