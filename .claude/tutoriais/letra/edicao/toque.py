"""Os sons macios do vídeo, feitos do zero: o toque na tela, o "plim" do passo pronto e a passagem de um passo ao outro."""
import numpy as np

R = 48000


def _t(d):
    return np.arange(int(d * R)) / R


def _some(n, entra=0.002, sai=0.02):
    e = np.ones(n)
    a, b = int(entra * R), int(sai * R)
    e[:a] = np.linspace(0, 1, a)
    e[-b:] *= np.linspace(1, 0, b)
    return e


def toc():
    """Um toque de dedo no vidro: um corpo grave que morre logo e um estalo leve."""
    t = _t(0.16)
    corpo = np.sin(2 * np.pi * (300 * t - 380 * t ** 2)) * np.exp(-t * 34)
    estalo = np.random.default_rng(5).normal(0, 1, len(t)) * np.exp(-t * 420) * 0.22
    estalo = np.convolve(estalo, np.ones(6) / 6, "same")
    x = (corpo + estalo) * _some(len(t))
    return x / np.abs(x).max()


def sino(notas=((659.26, 0.0), (987.77, 0.13)), dura=1.5):
    """Um sininho macio: o passo que deu certo."""
    x = np.zeros(int(dura * R))
    for f, em in notas:
        t = _t(dura - em)
        n = sum(a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * q) for h, a, q in ((1, 1.0, 3.6), (2, 0.28, 6.0), (3, 0.10, 9.0)))
        n[:240] *= np.linspace(0, 1, 240)
        x[-len(n):] += n
    x *= _some(len(x), 0.001, 0.3)
    return x / np.abs(x).max()


def passagem(dura=0.5):
    """Um sopro leve, para o passo que troca."""
    t = _t(dura)
    ruido = np.random.default_rng(9).normal(0, 1, len(t))
    f = np.fft.rfft(ruido)
    fr = np.fft.rfftfreq(len(t), 1 / R)
    f *= np.exp(-((np.log(np.maximum(fr, 1)) - np.log(900)) / 0.7) ** 2)
    x = np.fft.irfft(f, len(t)) * np.sin(np.pi * np.clip(t / dura, 0, 1)) ** 2
    return x / np.abs(x).max()
