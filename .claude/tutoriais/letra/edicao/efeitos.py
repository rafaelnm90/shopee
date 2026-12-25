"""Os sons da edição, feitos do zero e macios: nada de susto para quem usa fone ou aparelho no ouvido. Todos no tom de Sol."""
import numpy as np
from toque import R, _some, _t, sino, toc


def _banda(n, centro, larg, semente):
    f = np.fft.rfft(np.random.default_rng(semente).normal(0, 1, n))
    fr = np.fft.rfftfreq(n, 1 / R)
    return np.fft.irfft(f * np.exp(-((np.log(np.maximum(fr, 1)) - np.log(centro)) / larg) ** 2), n)


def _sopro(d, de, ate, pico, semente):
    """Ar passando: o ruído que anda do grave ao agudo, com a força no `pico` do caminho."""
    n = int(d * R)
    t = np.arange(n) / n
    grave, agudo = _banda(n, de, .55, semente), _banda(n, ate, .55, semente + 1)
    grave, agudo = grave / grave.std(), agudo / agudo.std()
    forca = np.where(t < pico, np.sin(np.pi / 2 * t / pico) ** 2, np.cos(np.pi / 2 * (t - pico) / (1 - pico)) ** 2)
    x = (grave * (1 - t) + agudo * t) * forca
    return x / np.abs(x).max()


def _marimba(f, d=.5):
    t = _t(d)
    x = (np.sin(2 * np.pi * f * t) + .25 * np.sin(2 * np.pi * f * 3.93 * t) * np.exp(-t * 30)) * np.exp(-t * 9)
    x[:96] *= np.linspace(0, 1, 96)
    return x * _some(len(t), .001, .05)


def _notas(lista):
    fim = max(em + d for _, em, d, _ in lista)
    x = np.zeros(int(fim * R) + 1)
    for f, em, d, v in lista:
        n = _marimba(f, d) * v
        i = int(em * R)
        x[i:i + len(n)] += n
    return x / np.abs(x).max()


def pop():
    t = _t(.13)
    x = np.sin(2 * np.pi * (420 * t + 2300 * t ** 2)) * np.exp(-t * 32) * _some(len(t), .003, .03)
    return x / np.abs(x).max()


def sobe(d=.55):
    t = _t(d)
    x = np.sin(2 * np.pi * (330 * t + 260 * t ** 2 / d)) * np.sin(np.pi * t / d) ** 1.5
    y = _sopro(d, 500, 2200, .7, 21) * .35
    return (x + y) / np.abs(x + y).max()


def tecla(n=12, passo=.115):
    x = np.zeros(int((n * passo + .1) * R))
    g = np.random.default_rng(3)
    for i in range(n):
        t = _t(.03)
        c = g.normal(0, 1, len(t)) * np.exp(-t * 260)
        c = np.convolve(c, np.ones(4) / 4, "same") + .5 * np.sin(2 * np.pi * 900 * t) * np.exp(-t * 200)
        j = int((i * passo + g.uniform(-.015, .015) + .02) * R)
        x[j:j + len(c)] += c * g.uniform(.6, 1)
    return x / np.abs(x).max()


def festa():
    x = np.zeros(int(1.6 * R))
    est = pop()
    x[:len(est)] += est
    ch = _banda(int(.9 * R), 5200, .5, 8)
    ch = ch / np.abs(ch).max() * np.exp(-_t(.9) * 5) * .35
    x[:len(ch)] += ch
    ar = _notas([(392, .0, .6, .8), (493.88, .09, .6, .8), (587.33, .18, .6, .85), (783.99, .27, .9, 1)])
    x[:len(ar)] += ar
    return x / np.abs(x).max()


# nome: (o som, o pico na mistura; a voz tem pico perto de 0,5)
SONS = {
    "sopro": (_sopro(.5, 450, 1700, .45, 11), .15), "pop": (pop(), .17), "toc": (toc(), .42), "sino": (sino(((659.26, 0), (987.77, .12)), 1.4), .15),
    "sobe": (sobe(), .11), "arrasta": (_sopro(1.1, 700, 1500, .35, 31), .085), "abre": (_sopro(.4, 600, 2400, .4, 41), .13),
    "vira": (_sopro(.32, 700, 2600, .5, 51), .14), "risca": (_sopro(.38, 2600, 3600, .5, 61), .10),
    "cresce": (_notas([(392, 0, .5, .8), (493.88, .13, .5, .9), (587.33, .26, .7, 1)]), .20), "festa": (festa(), .24),
    "tecla": (tecla(), .10), "passo": (_notas([(293.66, 0, .5, 1), (587.33, .11, .8, .8)]), .24),
}
