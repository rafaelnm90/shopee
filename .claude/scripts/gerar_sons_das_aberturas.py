#!/usr/bin/env python3
"""
Os sons da persiana que sobe, dos azulejos que viram e do tecido que o vento leva (cena_da_frase.py), montados com pancadinhas gravadas
de madeira, louça, vidro e pano, livres (CC0): os pacotes do Kenney que vêm no `game-sound-effects@0.2.5`, do npm; o vento é feito aqui,
do zero. Cada pancada cai na hora em que a lâmina, o azulejo ou o pano se mexe no desenho (desenho_da_cena._com_a_persiana e
_com_os_azulejos; desenho_do_tecido): mudou o tempo lá, muda aqui. Saem em WAV mono de 48 kHz, e a midia/estilos/sons os guarda em FLAC;
nenhum robô importa este arquivo.

Uso: python3 .claude/scripts/gerar_sons_das_aberturas.py PASTA_DO_PACOTE PASTA      (a do pacote: a que tem public/sounds)
"""
import os
import subprocess
import sys
import wave

import numpy as np

R = 48000
DURA = 1.05                                     # s da revelação das duas (cena_da_frase.REVELACAO)
SORTE = np.random.default_rng(4)


def ler(pacote, nome):
    """A pancada, desde o começo dela, com o pico em 1."""
    bruto = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", os.path.join(pacote, "public", "sounds", nome + ".mp3"), "-ac", "1",
                            "-ar", str(R), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    som = np.frombuffer(bruto, np.float32).astype(np.float64)
    som = som / np.abs(som).max()
    return som[max(0, np.argmax(np.abs(som) > 0.02) - 40):]


def no_tom(som, vezes):
    quantos = int(len(som) / vezes)
    return np.interp(np.arange(quantos) * vezes, np.arange(len(som)), som)


def curta(som, dura, some=0.05):
    som = som[:int(dura * R)].copy()
    fim = min(len(som), int(some * R))
    som[-fim:] *= np.linspace(1, 0, fim) ** 1.5
    return som


def por(tudo, som, segundo, volume):
    onde = int(segundo * R)
    quantos = min(len(som), len(tudo) - onde)
    tudo[onde:onde + quantos] += som[:quantos] * volume


def filtrado(som, de, ate):
    f, hz = np.fft.rfft(som), np.maximum(np.fft.rfftfreq(len(som), 1 / R), 1)
    return np.fft.irfft(f / (1 + (de / hz) ** 4) / (1 + (hz / ate) ** 4), len(som))


def persiana(pacote):
    """Os estalinhos das lâminas virando, cada uma batendo na barra que sobe, o cordão correndo e a batida lá em cima."""
    leves, media = [ler(pacote, f"impact-sounds/impactWood_light_00{k}") for k in range(5)], ler(pacote, "impact-sounds/impactWood_medium_001")
    som, t = np.zeros(int(1.30 * R)), np.arange(int(1.30 * R)) / R
    for k in range(14):
        por(som, curta(no_tom(leves[k % 5], SORTE.uniform(1.35, 1.75)), 0.07), 0.02 + 0.33 * (k / 13) ** 0.9 + SORTE.uniform(0, 0.012),
            0.46 + 0.20 * np.sin(np.pi * k / 13))
    laminas, junta, alta = 20, 13.5, 1920.0
    for k in range(laminas):
        quanto = (alta + junta - (k + 0.5) * alta / laminas - (laminas - k - 0.5) * junta) / (alta + junta + 40)
        if 0 < quanto < 1:
            por(som, curta(no_tom(leves[k * 3 % 5], SORTE.uniform(1.10, 1.45)), 0.10), (0.34 + 0.62 * quanto ** (1 / 1.9)) * DURA,
                0.52 + 0.30 * quanto)
    cordao = filtrado(SORTE.standard_normal(len(som)), 900, 5200)
    som += (cordao / np.abs(cordao).max() * 0.10 * np.clip((t - 0.36) / 0.25, 0, 1) * np.clip((DURA - t) / 0.08, 0, 1)
            * (0.6 + 0.4 * np.sin(2 * np.pi * 21 * t)))
    por(som, curta(no_tom(media, 1.05), 0.24, 0.12), 0.96 * DURA, 0.80)
    return np.tanh(som * 1.5)


def azulejo(pacote):
    """Um estalo de louça a cada dois azulejos, na hora em que eles viram, da frase para fora."""
    louca = [[ler(pacote, f"impact-sounds/impactPlate_light_00{k}") for k in range(5)],
             [ler(pacote, f"impact-sounds/impactGlass_light_00{k}") for k in (0, 1, 3, 4)],
             [ler(pacote, f"casino-audio/chip-lay-{k}") for k in (1, 2, 3)]]
    som, lado = np.zeros(int(1.45 * R)), 180
    x, y = (np.arange(6) + 0.5) * lado, (1920 % lado - lado) / 2 + (np.arange(11) + 0.5) * lado
    longe = np.hypot((x[None] - 540) * 1.15, y[:, None] - 840)
    viram = (np.sort((longe / longe.max() * 0.5).ravel()) + 0.25)[::2] * DURA
    for k, segundo in enumerate(viram):
        tipo = louca[k % 3]
        por(som, curta(no_tom(tipo[k % len(tipo)], SORTE.uniform(1.25, 1.95)), 0.16, 0.08), segundo + SORTE.uniform(-0.012, 0.012),
            (0.26 if k % 3 else 0.40) * (1 - 0.45 * k / len(viram)))
    return np.tanh(filtrado(som, 260, 6500) * 1.6)


ANTES_DA_RAJADA = 0.25                          # s: o vento chega um pouco antes de o pano se soltar (cena_da_frase.SONS)


def tecido(pacote):
    """A rajada que chega, o pano que se solta e bate três vezes no ar, e o vento que vai embora com ele."""
    som, t = np.zeros(int(1.45 * R)), np.arange(int(1.45 * R)) / R - ANTES_DA_RAJADA
    chega, vai = np.clip((t + ANTES_DA_RAJADA) / 0.34, 0, 1) ** 1.6, np.clip((1.12 - t) / 0.72, 0, 1) ** 1.4
    # O vento: grave na chegada e mais agudo enquanto o pano sobe, com um tremor lento.
    for de, ate, quanto in ((130, 900, 1.0 - 0.45 * np.clip(t / 0.5, 0, 1)), (500, 3000, 0.25 + 0.60 * np.clip(t / 0.45, 0, 1))):
        ar = filtrado(SORTE.standard_normal(len(som)), de, ate)
        treme = np.interp(t, np.linspace(t[0], t[-1], 16), SORTE.uniform(0.7, 1.0, 16))
        som += ar / np.abs(ar).max() * 0.50 * quanto * chega * vai * treme
    panos = [ler(pacote, f"rpg-audio/cloth{k}") for k in (1, 3, 2, 4)]
    for pano, tom, segundo, volume in zip(panos, (0.78, 0.86, 0.92, 1.0), (0.02, 0.21, 0.39, 0.56), (0.95, 0.72, 0.50, 0.30)):
        por(som, filtrado(curta(no_tom(pano, tom), 0.42, 0.20), 110, 5200), ANTES_DA_RAJADA + segundo, volume)
    return np.tanh(som * 1.3)


def main(pacote, pasta):
    for nome, faz in (("persiana", persiana), ("azulejo", azulejo), ("tecido", tecido)):
        som = faz(pacote)
        pontos = (som / np.abs(som).max() * 0.89 * 32767).astype(np.int16)
        with wave.open(os.path.join(pasta, nome + ".wav"), "wb") as arquivo:
            arquivo.setnchannels(1)
            arquivo.setsampwidth(2)
            arquivo.setframerate(R)
            arquivo.writeframes(pontos.tobytes())
        print("ok", nome)


if __name__ == "__main__":
    main(*sys.argv[1:3])
