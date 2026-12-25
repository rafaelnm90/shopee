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


def _desliza(de, ate, d, curva=1.0):
    """Um tom que anda de uma altura à outra, sem degrau."""
    t = _t(d)
    f = de * (ate / de) ** ((t / d) ** curva)
    return np.sin(2 * np.pi * np.cumsum(f) / R)


def _soma(*partes):
    """Junta os sons, cada um com o instante e a força dele."""
    x = np.zeros(max(int(em * R) + len(p) for p, em, _ in partes))
    for p, em, v in partes:
        i = int(em * R)
        x[i:i + len(p)] += p * v
    return x / np.abs(x).max()


def apaga():
    """A tela que apaga: um tom que cai e um "tum" macio."""
    t = _t(.34)
    cai = _desliza(660, 165, .34, .7) * np.exp(-t * 9) * _some(len(t), .004, .08)
    tum = np.sin(2 * np.pi * 92 * _t(.26)) * np.exp(-_t(.26) * 16) * _some(int(.26 * R), .003, .05)
    return _soma((cai, 0, 1), (tum, .05, .8))


def acende():
    """A luz que acende: o estalo do interruptor e um brilho que sobe."""
    t = _t(.42)
    sobe_ = _desliza(392, 784, .42, .6) * np.sin(np.pi * np.clip(t / .42, 0, 1)) ** 1.2 * .5
    return _soma((toc(), 0, .55), (sobe_, .03, 1), (sino(((783.99, 0), (1174.66, .07)), 1.0), .10, .6))


def tique(f=1250):
    """O tique do relógio, de madeira."""
    t = _t(.06)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 95) + .5 * np.sin(2 * np.pi * f * 2.3 * t) * np.exp(-t * 160)
    return x * _some(len(t), .001, .02) / np.abs(x).max()


def pisca():
    """Os olhos que piscam no escuro: dois pinguinhos."""
    return _soma((tique(880), 0, 1), (tique(1174), .085, .8))


def pegada():
    """Um passo no chão."""
    t = _t(.2)
    baque = np.sin(2 * np.pi * (150 * t - 210 * t ** 2)) * np.exp(-t * 26) * _some(len(t), .002, .05)
    solado = _banda(len(t), 900, .5, 71)
    return _soma((baque, 0, 1), (solado / np.abs(solado).max() * np.exp(-t * 60), 0, .35), (tique(560), 0, .55))


def papel():
    """O papelzinho que gruda: um sopro curto e o tapa."""
    n = int(.16 * R)
    folha = _banda(n, 2600, .6, 81)
    folha = folha / np.abs(folha).max() * np.exp(-_t(.16) * 34)
    return _soma((_sopro(.16, 900, 2600, .8, 85), 0, .5), (folha, .13, .8), (np.sin(2 * np.pi * 165 * _t(.14)) * np.exp(-_t(.14) * 30) * _some(int(.14 * R)), .13, 1))


def botao():
    """O botão do lado do celular: aperta e solta."""
    def clique(f):
        t = _t(.05)
        x = np.sin(2 * np.pi * f * t) * np.exp(-t * 130) + .6 * np.sin(2 * np.pi * 210 * t) * np.exp(-t * 60)
        return x * _some(len(t), .001, .015)
    return _soma((clique(1500), 0, 1), (clique(1900), .13, .55))


def desce(d=1.5):
    """A bateria acabando: um tom que vai caindo."""
    t = _t(d)
    x = _desliza(587, 196, d, 1.1) * np.sin(np.pi * np.clip(t / d, 0, 1)) ** .8
    return x * (1 + .25 * np.sin(2 * np.pi * 6 * t)) / 1.25


def trim():
    """O telefone tocando, macio: dois toques curtos, com as duas campainhas se revezando."""
    n = int(1.25 * R)
    x = np.zeros(n)
    for toque in (0, .46):
        for i in range(8):
            f, em = (783.99, 987.77)[i % 2], toque + i * .042
            t = _t(.42)
            b = (np.sin(2 * np.pi * f * t) + .30 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 22)) * np.exp(-t * 11) * _some(len(t), .002, .08)
            j = int(em * R)
            x[j:j + len(b)] += b[:n - j] * (.7 + .3 * np.sin(np.pi * (i + 1) / 9))
    return x / np.abs(x).max()


def tecla_do_telefone(grave, agudo):
    """O som da tecla do telefone: os mesmos dois tons do aparelho de verdade, de leve."""
    t = _t(.19)
    return (np.sin(2 * np.pi * grave * t) + .8 * np.sin(2 * np.pi * agudo * t)) / 1.8 * _some(len(t), .008, .05)


def tuu():
    """O "tuu" de quem liga e espera atender (425 Hz, o do telefone brasileiro)."""
    t = _t(.75)
    return np.sin(2 * np.pi * 425 * t) * _some(len(t), .03, .08)


# nome: (o som, o pico na mistura; a voz tem pico perto de 0,5)
SONS = {
    "apaga": (apaga(), .30), "acende": (acende(), .22), "tique": (tique(), .10), "pisca": (pisca(), .13), "pegada": (pegada(), .30),
    "papel": (papel(), .22), "botao": (botao(), .30), "desce": (desce(), .085),
    "sopro": (_sopro(.5, 450, 1700, .45, 11), .15), "pop": (pop(), .17), "toc": (toc(), .42), "sino": (sino(((659.26, 0), (987.77, .12)), 1.4), .15),
    "sobe": (sobe(), .11), "arrasta": (_sopro(1.1, 700, 1500, .35, 31), .085), "abre": (_sopro(.4, 600, 2400, .4, 41), .13),
    "vira": (_sopro(.32, 700, 2600, .5, 51), .14), "risca": (_sopro(.38, 2600, 3600, .5, 61), .10),
    "cresce": (_notas([(392, 0, .5, .8), (493.88, .13, .5, .9), (587.33, .26, .7, 1)]), .20), "festa": (festa(), .24),
    "trim": (trim(), .20), "tuu": (tuu(), .07), "tom1": (tecla_do_telefone(697, 1209), .09), "tom2": (tecla_do_telefone(697, 1336), .09),
    "tom3": (tecla_do_telefone(697, 1477), .09), "tom4": (tecla_do_telefone(770, 1209), .09),
    "tecla": (tecla(), .10), "passo": (_notas([(293.66, 0, .5, 1), (587.33, .11, .8, .8)]), .24),
}
