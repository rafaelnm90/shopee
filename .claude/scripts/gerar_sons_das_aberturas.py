#!/usr/bin/env python3
"""
Os sons da persiana que sobe, dos azulejos que viram, do tecido que o vento leva, dos fogos de artifício, da onda na areia, da viseira do
capacete, da lousa, da porta, das nuvens, do calendário, do mostrador do relógio, da câmera que acha o foco, do vidro que a mão limpa, do cadarço,
do paletó, do papel de seda, do plástico cortado, do farol que acende, do teclado, da barra de busca, da conversa, da capa do caderno, do lençol
do móvel, das lâmpadas do camarim, da gota na água, da palmilha que bate no chão, do ventilador que liga, da gaveta, da geladeira, do climatizador
e da tábua de corte (cena_da_frase.py). Os três primeiros, o da porta, o do paletó e o do lençol, montados com pancadinhas gravadas de madeira,
louça, vidro, pano e trinco, livres (CC0): os pacotes do Kenney que vêm no `game-sound-effects@0.2.5`, do npm; o do teclado, o da busca, o da
conversa, o do caderno, o da água, o do ventilador, o da gaveta, o da geladeira, o do climatizador e o da tábua, com teclas, toques, bolhas,
folha, livro, pingo, respingo, botões, trincos, vidro e madeira gravados, livres também (CC0): o `sfx-brain-kit@1.0.1`, do npm; os outros são
feitos aqui, do zero. Cada pancada cai na hora em que a lâmina, o azulejo, o pano, o fogo, a água, a viseira, o apagador, a maçaneta, a folha, o
ponteiro, a mão, o nó, o botão, a luz, a tecla, o balão ou a capa se mexe no desenho (desenho_da_cena._com_a_persiana e _com_os_azulejos;
desenho_do_tecido; desenho_dos_fogos.FOGOS; desenho_da_onda.Onda.frente; desenho_da_viseira.Viseira.quanto_abriu; desenho_da_conversa.ENTRA, LIDO
e DIGITA; desenho_da_lousa.PASSADAS; desenho_da_porta.ANTES; desenho_das_nuvens.BRANCO; desenho_da_folhinha.PASSO; desenho_do_mostrador.TIQUE;
desenho_do_foco.ACHOU; desenho_do_vapor.PASSADA; desenho_do_cadarco.PUXA; desenho_do_paleto.DESABOTOA; desenho_da_seda.PAPEL;
desenho_do_plastico.CORTA; desenho_do_farol.LANTERNINHA_EM; cena_da_frase.batidas_do_teclado, que o som lê de lá; desenho_do_caderno.VIRA;
desenho_do_camarim.ANTES e PASSO; desenho_da_palmilha.BATE e PASSO; desenho_do_ventilador.LIGA e DEPRESSA, desenho_da_gaveta.ANTES e PARA,
desenho_da_geladeira.abriu, desenho_do_climatizador.virou e desenho_da_tabua.faca_em, que o som lê de lá): mudou o tempo lá, muda aqui.
Saem em WAV mono de 48 kHz, e a midia/estilos/sons os guarda em FLAC; nenhum robô importa este arquivo.

Uso: python3 .claude/scripts/gerar_sons_das_aberturas.py PASTA_DO_PACOTE PASTA PASTA_DAS_TECLAS [SÓ_ESTE]
     (a do pacote: a que tem public/sounds; a das teclas: a que tem audio/keyboard, com o toque do celular em audio/interface, as bolhas
     em audio/pops e a folha e o livro em audio/everyday-props)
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


def lencol(pacote):
    """O lençol do móvel: a mão o belisca, e ele corre pelo encosto e pelo braço, cada vez mais depressa, e sai batendo no ar."""
    dura = 1.15                                 # s: ele sai da tela aos 0,70 (desenho_do_tecido.VOO)
    som, t = np.zeros(int(dura * R)), np.arange(int(dura * R)) / R
    # O pano que raspa no móvel: o chiado cresce com a velocidade da mão e some quando ele se solta.
    corre = np.clip(t / 0.46, 0, 1) ** 1.3 * np.clip((0.86 - t) / 0.34, 0, 1) ** 1.2
    for de, ate, quanto in ((260, 1500, 0.55), (1200, 4800, 0.75)):
        pano = filtrado(SORTE.standard_normal(len(som)), de, ate)
        fios = np.interp(t, np.linspace(0, dura, 60), SORTE.uniform(0.55, 1.0, 60))
        som += pano / np.abs(pano).max() * quanto * corre * fios
    panos = [ler(pacote, f"rpg-audio/cloth{k}") for k in (2, 1, 4, 3)]
    for pano, tom, segundo, volume in zip(panos, (1.05, 0.88, 0.94, 0.82), (0.0, 0.10, 0.30, 0.52), (0.45, 0.80, 0.70, 0.42)):
        por(som, filtrado(curta(no_tom(pano, tom), 0.40, 0.18), 130, 6000), segundo, volume)
    return np.tanh(som * 1.3) * np.clip((dura - t) / 0.12, 0, 1)


ANTES_DOS_FOGOS = 1.36                          # s: do começo do som à revelação (cena_da_frase.SONS)


def fogos(_pacote):
    """Quatro estouros de longe, o foguete do último subindo e ele, grave e mais perto, com o chiado das faíscas que caem."""
    dura = ANTES_DOS_FOGOS + 1.75
    som = np.zeros(int(dura * R))

    def estouro(segundos, grave, forte, ar, chiado, demora):
        t = np.arange(int(segundos * R)) / R
        pancada = np.sin(2 * np.pi * (grave * t + 34 * (1 - np.exp(-t * 26)) / 26)) * np.exp(-t * 8.5) * forte
        perto = filtrado(SORTE.standard_normal(len(t)), 60, 1500) * np.exp(-t * 9) * ar
        rebate = filtrado(SORTE.standard_normal(len(t)), 50, 500) * np.exp(-t * 2.6) * ar * 0.35
        estalos = np.zeros(len(t))
        for _ in range(int(230 * segundos)):
            onde, quantos = int((demora + SORTE.exponential(0.42)) * R), int(R * SORTE.uniform(0.003, 0.011))
            if onde + quantos < len(t):
                estalos[onde:onde + quantos] += (SORTE.standard_normal(quantos) * np.exp(-np.arange(quantos) / (quantos * 0.28))
                                                 * SORTE.uniform(0.25, 1.0))
        tudo = pancada + perto + rebate + chiado * filtrado(estalos, 2500, 9000)
        return tudo * np.clip(t / 0.004, 0, 1) * np.clip((segundos - t) / 0.35, 0, 1)

    for antes, volume in ((1.32, 0.34), (0.98, 0.30), (0.64, 0.36), (0.40, 0.32)):
        por(som, estouro(1.3, 62, 0.8, 0.55, 0.30, 0.34), ANTES_DOS_FOGOS - antes, volume)
    t = np.arange(int(0.55 * R)) / R
    sobe, passo = np.zeros(len(t)), len(t) // 24
    for k in range(24):
        de, ate, tom = max(0, (k - 1) * passo), min(len(t), (k + 2) * passo), 900 + 2400 * (k / 23) ** 1.4
        sobe[de:ate] += filtrado(SORTE.standard_normal(ate - de), tom * 0.8, tom * 1.25) * np.hanning(ate - de)
    por(som, sobe / np.abs(sobe).max() * np.sin(np.pi * t / 0.55) ** 1.3, ANTES_DOS_FOGOS - 0.55, 0.16)
    por(som, estouro(1.7, 48, 1.2, 0.8, 0.42, 0.24), ANTES_DOS_FOGOS, 1.0)
    return np.tanh(som * 1.2)


ANTES_DA_ONDA = 0.45                            # s: do começo do som à hora em que a onda chega à tela (cena_da_frase.SONS)
COBRE_A_TELA, RECUA, ACABA = 0.54, 0.63, 1.35   # s, desde ela: os tempos do desenho (desenho_da_onda.COBRE, FERVE e REVELACAO)


def onda(_pacote):
    """A água que chega, a pancada mole quando ela cobre a tela, e a espuma que chia e estala enquanto ela recua."""
    dura = ANTES_DA_ONDA + ACABA + 0.75
    t = np.arange(int(dura * R)) / R - ANTES_DA_ONDA
    som = np.zeros(len(t))

    def agua(de, ate, chega, forte, some, quanto):
        """O ruído da água numa faixa: cresce de `chega` até `forte` e some aos poucos, com um tremor lento."""
        sobe = np.clip((t - chega) / (forte - chega), 0, 1) ** 1.9
        desce = np.exp(-np.clip(t - forte, 0, None) / some)
        ruido = filtrado(SORTE.standard_normal(len(t)), de, ate)
        treme = np.interp(t, np.linspace(t[0], t[-1], 22), SORTE.uniform(0.72, 1.0, 22))
        return ruido / np.abs(ruido).max() * sobe * desce * treme * quanto

    som += agua(70, 420, -0.45, COBRE_A_TELA * 0.75, 0.34, 1.05) + agua(300, 1900, -0.40, COBRE_A_TELA * 0.95, 0.42, 0.95)
    som += agua(1500, 7500, -0.20, RECUA, 0.52, 0.60)
    # A espuma: milhares de bolhas que estouram, mais agudas e mais raras com o tempo.
    bolhas = np.zeros(len(t))
    for _ in range(4200):
        segundo = COBRE_A_TELA * 0.3 + SORTE.gamma(2.2, 0.24)
        onde, quantos = int((segundo + ANTES_DA_ONDA) * R), int(R * SORTE.uniform(0.0012, 0.0050))
        if onde + quantos < len(t):
            tom = SORTE.uniform(1500, 5200) * (1 + 0.5 * segundo)
            bolhas[onde:onde + quantos] += (np.sin(2 * np.pi * tom * np.arange(quantos) / R) * np.exp(-np.arange(quantos) / (quantos * 0.3))
                                            * SORTE.uniform(0.15, 1.0) ** 2)
    som += filtrado(bolhas, 1200, 9500) * 0.16
    return np.tanh(som * 1.25) * np.clip((t + ANTES_DA_ONDA) / 0.03, 0, 1) * np.clip((t[-1] - t) / 0.45, 0, 1) ** 1.3


ANTES_DA_VISEIRA = 1.30                         # s do som antes de ela subir: a moto que passa ao longe
DENTES_DA_TRAVA, PAROU = (0.08, 0.17, 0.27, 0.39, 0.56), 0.80   # s, desde ela: quando prende em cada dente e quando para (o desenho)


def viseira(_pacote):
    """A moto que passa ao longe e, na hora, a unha na aba, os dentes da trava, cada vez mais espaçados, e a batida do fim."""
    dura = ANTES_DA_VISEIRA + PAROU + 0.35
    t = np.arange(int(dura * R)) / R
    # O motor de um cilindro, com a nota que sobe, passa e desce, por cima do vento.
    passa, corre, perto = 0.86, 26.0, 7.0
    longe = np.sqrt(((t - passa) * corre) ** 2 + perto ** 2)
    volta = np.cumsum(62 / (1 + (t - passa) * corre ** 2 / longe / 340)) / R
    motor = np.exp(-(volta % 1) / 0.16) + 0.55 * np.exp(-(volta * 2 % 1) / 0.12)
    motor = filtrado(motor - motor.mean(), 60, 620)
    vento = filtrado(SORTE.standard_normal(len(t)), 260, 1500)
    som = (motor / np.abs(motor).max() * 0.9 + vento / vento.std() * 0.10) * (perto / longe) ** 1.15
    som *= np.clip(t / 0.22, 0, 1) * np.clip((ANTES_DA_VISEIRA + 0.25 - t) / 0.45, 0, 1) * 0.72

    def plastico(notas, dura, volume):
        """Um estalo de plástico duro: (a nota, quanto dura, a força) de cada uma, com o raspão do começo."""
        s = np.arange(int(dura * R)) / R
        estalo = sum(forca * np.sin(2 * np.pi * nota * s + SORTE.uniform(0, 6)) * np.exp(-s / some) for nota, some, forca in notas)
        return (estalo + SORTE.standard_normal(len(s)) * np.exp(-s / 0.0022) * 0.9) * volume

    por(som, plastico(((1650, 0.010, 0.8), (2900, 0.007, 0.6), (4700, 0.004, 0.3)), 0.09, 0.40), ANTES_DA_VISEIRA, 1)
    for k, dente in enumerate(DENTES_DA_TRAVA):
        por(som, plastico(((980 + 40 * k, 0.013, 0.9), (2150 + 60 * k, 0.008, 0.55), (3600, 0.004, 0.25)), 0.08, 0.26 + 0.02 * k),
            ANTES_DA_VISEIRA + dente, 1)
    batida = plastico(((430, 0.045, 1.0), (890, 0.028, 0.8), (1720, 0.016, 0.4), (2600, 0.008, 0.2)), 0.22, 0.50)
    por(som, batida, ANTES_DA_VISEIRA + PAROU, 1)
    # O plástico correndo entre um dente e outro.
    corre = filtrado(SORTE.standard_normal(len(t)), 1200, 4200)
    correndo = np.clip((t - ANTES_DA_VISEIRA) / 0.06, 0, 1) * np.clip((ANTES_DA_VISEIRA + PAROU - t) / 0.12, 0, 1)
    return som + corre / corre.std() * correndo * 0.022


ANTES_DA_LOUSA = 1.40                           # s do som antes de o apagador passar: o giz que escreve
PASSADA = 1.15 / 3.06                           # s de cada passada dele (desenho_da_lousa.REVELACAO e PASSADAS)


def lousa(_pacote):
    """O giz que bate e risca a lousa, letra por letra, e o feltro que passa três vezes."""
    dura = ANTES_DA_LOUSA + 3 * PASSADA + 0.30
    t = np.arange(int(dura * R)) / R
    som = np.zeros(len(t))
    chiado = filtrado(SORTE.standard_normal(len(t)), 1900, 6800)
    chiado /= np.abs(chiado).max()
    segundo = 0.03
    while segundo < ANTES_DA_LOUSA - 0.46:
        # Cada traço: o toque seco da ponta, o risco curto e a volta, que quase não se ouve.
        longo = SORTE.uniform(0.045, 0.105)
        no_traco = (t - segundo) / longo
        risco = np.clip(no_traco / 0.12, 0, 1) * np.clip((1 - no_traco) / 0.35, 0, 1) * (no_traco > 0)
        treme = 0.75 + 0.25 * np.sin(2 * np.pi * SORTE.uniform(150, 260) * t)
        som += chiado * risco * treme * SORTE.uniform(0.35, 0.75)
        s = np.arange(int(0.03 * R)) / R
        nota = SORTE.uniform(1250, 1900)
        toque = np.sin(2 * np.pi * nota * s) * np.exp(-s / 0.0045) + 0.6 * np.sin(2 * np.pi * 420 * s) * np.exp(-s / 0.008)
        por(som, toque, segundo, SORTE.uniform(0.35, 0.65))
        segundo += longo + SORTE.uniform(0.012, 0.055)
    for k in range(3):
        # O feltro: um sopro grave e largo, que cresce no meio da passada e muda um pouco de tom a cada volta.
        no_meio = (t - ANTES_DA_LOUSA - k * PASSADA) / PASSADA
        passa = np.where((no_meio > 0) & (no_meio < 1.08), np.sin(np.pi * np.clip(no_meio / 1.08, 0, 1)) ** 1.3, 0)
        feltro = filtrado(SORTE.standard_normal(len(t)), 240 + 40 * k, 2100 - 200 * (k == 1))
        som += feltro / np.abs(feltro).max() * passa * 0.95
        s = np.arange(int(0.06 * R)) / R
        por(som, np.sin(2 * np.pi * 135 * s) * np.exp(-s / 0.014), ANTES_DA_LOUSA + k * PASSADA + 0.01, 0.5)
    return som * np.clip((t[-1] - t) / 0.08, 0, 1)


ANTES_DA_PORTA = 0.34                           # s do som antes de a porta começar a abrir: a maçaneta que desce


def porta(pacote):
    """A maçaneta que desce, a lingueta que solta e a porta que se abre, com o ar da casa que vem junto."""
    dura = ANTES_DA_PORTA + 1.40
    t = np.arange(int(dura * R)) / R
    som = np.zeros(len(t))
    trinco, abre = ler(pacote, "rpg-audio/metalLatch"), filtrado(ler(pacote, "rpg-audio/doorOpen_1"), 70, 7000)
    por(som, curta(no_tom(trinco, 0.72), 0.20, 0.10), 0.07, 0.34)
    # O estalo da lingueta, o ponto mais forte da gravação, cai quando a folha sai do batente.
    por(som, abre, ANTES_DA_PORTA + 0.03 - np.argmax(np.abs(abre)) / R, 1.0)
    p = np.clip((t - ANTES_DA_PORTA) / 1.10, 0, 1)
    ar = filtrado(SORTE.standard_normal(len(t)), 160, 1500)
    som += ar / np.abs(ar).max() * 0.42 * np.sin(np.pi * p) ** 1.4 * (1 - 0.35 * p)
    return som * np.clip((t[-1] - t) / 0.10, 0, 1)


ANTES_DAS_NUVENS = 0.90                         # s do som antes de a câmera entrar nas nuvens: o vento lá em cima
MERGULHO, NEVOA_ABERTA = 0.48, 1.20             # s: a névoa tampa a tela, e se abre (desenho_das_nuvens.BRANCO e REVELACAO)


def nuvens(_pacote):
    """O vento baixinho do alto, o ar que cresce no mergulho, abafa dentro da nuvem e se solta quando ela se abre."""
    dura = ANTES_DAS_NUVENS + NEVOA_ABERTA + 0.35
    t = np.arange(int(dura * R)) / R
    no_mergulho = np.clip((t - ANTES_DAS_NUVENS) / MERGULHO, 0, 1)
    faixa = lambda de, ate: (lambda s: s / s.std())(filtrado(SORTE.standard_normal(len(t)), de, ate))
    # O vento lá em cima: grave, em ondas lentas, e some no mergulho.
    rajada = 0.75 + 0.25 * np.sin(2 * np.pi * 0.9 * t - 0.6)
    som = faixa(130, 620) * rajada * 0.20 * np.clip(t / 0.55, 0, 1) ** 1.5 * (1 - 0.5 * no_mergulho)
    # O ar do mergulho: sobe de tom com a velocidade, e o corte dele é a névoa que tampa tudo.
    for de, ate, volume, vem in ((240, 900, 0.60, 1.4), (600, 2400, 0.42, 2.2), (1500, 5200, 0.17, 3.2)):
        depois = np.exp(-np.clip(t - ANTES_DAS_NUVENS - MERGULHO, 0, None) / (0.10 if de > 500 else 0.24))
        som += faixa(de, ate) * volume * no_mergulho ** vem * depois
    # Dentro da nuvem, o som é fofo; aberta, um sopro claro e leve.
    aberta = np.clip((t - ANTES_DAS_NUVENS - MERGULHO) / (NEVOA_ABERTA - MERGULHO), 0, 1)
    som += faixa(700, 4200) * 0.15 * np.sin(np.pi * aberta) ** 1.6
    return som * np.clip((t[-1] - t) / 0.25, 0, 1)


def _rasgo(dura):
    """O picote que cede: estalinhos cada vez mais juntos, sobre um chiado que sobe."""
    n = int(dura * R)
    parte, som = np.arange(n) / n, np.zeros(n)
    quando = np.cumsum(SORTE.exponential(1 / np.linspace(260, 620, 90)))
    for segundo in quando[quando < dura - 0.01]:
        onde, comprido = int(segundo * R), int(SORTE.uniform(0.0012, 0.0042) * R)
        comprido = min(comprido, n - onde)
        cai = np.exp(-np.arange(comprido) / (comprido * 0.30)) * SORTE.uniform(0.35, 1)
        som[onde:onde + comprido] += SORTE.standard_normal(comprido) * cai
    um = lambda s: s / np.abs(s).max()
    som = um(filtrado(som, 1300, 8200)) * 0.85 + um(filtrado(SORTE.standard_normal(n), 1800, 7000)) * 0.30 * parte
    return som * np.clip(parte / 0.06, 0, 1) * np.clip((1 - parte) / 0.10, 0, 1) * (0.55 + 0.45 * parte)


def _papel(dura, batidas, de=420, ate=3800):
    """A folha solta no ar: o papel que bate algumas vezes, cada vez mais fraco."""
    n = int(dura * R)
    parte = np.arange(n) / n
    som = filtrado(SORTE.standard_normal(n), de, ate)
    onda = np.abs(np.sin(np.pi * batidas * parte ** 0.8)) ** 1.6 * (1 - parte) ** 1.2
    return som / np.abs(som).max() * onda * np.clip(parte / 0.04, 0, 1)


DIAS, PASSO_DA_FOLHA, DO_SABADO = 5, 0.25, 0.42     # como em desenho_da_folhinha


def folhinha(_pacote):
    """Cinco folhas arrancadas, uma a cada passo, o toque do sábado e a folha dele que se levanta, com o ar da câmera entrando."""
    abre = PASSO_DA_FOLHA * (DIAS - 1) + DO_SABADO
    som = np.zeros(int((abre + 1.05) * R))
    for k in range(DIAS):
        por(som, _rasgo(0.15 + 0.012 * (k % 3)), k * PASSO_DA_FOLHA, 0.84 + 0.04 * k)
        por(som, _papel(0.34, 3 + k % 2), k * PASSO_DA_FOLHA + 0.09, 0.30)
    t = np.arange(int(0.16 * R)) / R
    por(som, np.sin(2 * np.pi * (190 - 420 * t) * t) * np.exp(-t / 0.032), abre - DO_SABADO + 0.05, 0.30)
    por(som, _papel(0.42, 2, 300, 3000), abre, 0.70)
    t = np.arange(int(0.95 * R)) / R / 0.95
    ar = filtrado(SORTE.standard_normal(len(t)), 260, 1700)
    por(som, ar / np.abs(ar).max() * np.sin(np.pi * t ** 1.4) ** 1.5, abre + 0.08, 0.62)
    return som


TIQUE, TIQUES, VOLTA_DO_PONTEIRO, POUSO = 0.267, 5, 0.92, 1.10    # como em desenho_do_mostrador (a volta e o pouso, contados da revelação)


def _tique(tom, corpo=0.021):
    """Um tique de relógio de parede: macio, com o corpo de madeira da caixa e um estalinho da engrenagem no começo."""
    t = np.arange(int(0.12 * R)) / R
    estalo = filtrado(SORTE.standard_normal(len(t)), 1100, 4200) * np.exp(-t / 0.0024)
    caixa = sum(forca * np.sin(2 * np.pi * tom * vezes * t) * np.exp(-t / (corpo * dura))
                for vezes, forca, dura in ((1.0, 0.70, 1.0), (0.32, 0.26, 1.5), (1.32, 0.12, 0.6)))
    return (estalo / np.abs(estalo).max() * 0.20 + caixa) * np.clip(t / 0.0006, 0, 1)


def mostrador(_pacote):
    """Os tiques da frase, a volta do ponteiro, um ar que sobe com a corda correndo por baixo, e o anel que encaixa no relógio."""
    abre = TIQUE * TIQUES
    som = np.zeros(int((abre + POUSO + 0.35) * R))
    for k in range(TIQUES + 1):
        por(som, _tique(1720 if k % 2 == 0 else 1520), k * TIQUE, 0.50 + 0.05 * k)
    t = np.arange(int(VOLTA_DO_PONTEIRO * R)) / R / VOLTA_DO_PONTEIRO
    corre = np.sin(np.pi * np.clip(t, 0, 1) ** 1.25) ** 1.4
    for de, ate, volume, vem in ((260, 1300, 0.52, 1.0), (900, 3600, 0.40, 1.7), (2400, 7000, 0.14, 2.6)):
        ar = filtrado(SORTE.standard_normal(len(t)), de, ate)
        por(som, ar / np.abs(ar).max() * corre * np.clip(t * 1.6, 0, 1) ** vem, abre, volume)
    # A corda: os dentes da engrenagem passando depressa, com o ponteiro.
    giro = t * t * (3 - 2 * t)
    for dente in range(1, 60):
        por(som, _tique(2050, 0.006), abre + VOLTA_DO_PONTEIRO * float(np.interp(dente / 60, giro, t)), 0.085)
    por(som, _tique(1040, 0.034), abre + POUSO, 0.62)
    return som


def _motor(dura):
    """O motorzinho da lente: um chiado de dentinhos que corre, para e estala de leve."""
    t = np.arange(int((dura + 0.12) * R)) / R
    corre = np.clip(t / 0.02, 0, 1) * np.exp(-np.clip(t - dura, 0, None) / 0.018)
    dentes = 0.5 + 0.5 * np.sign(np.sin(2 * np.pi * np.cumsum(140 + 260 * np.clip(t / dura, 0, 1)) / R))
    chiado = filtrado(SORTE.standard_normal(len(t)), 1400, 5200) * (0.35 + 0.65 * dentes) * corre
    zumbido = np.sin(2 * np.pi * np.cumsum(420 + 380 * np.clip(t / dura, 0, 1)) / R) * corre
    depois = np.clip(t - dura - 0.04, 0, None)
    estalo = np.where(depois > 0, np.sin(2 * np.pi * 2300 * depois) * np.exp(-depois / 0.004), 0)
    return 0.55 * chiado / np.abs(chiado).max() + 0.30 * zumbido + 0.70 * estalo


def _bipe(tom, dura, some):
    t = np.arange(int(dura * R)) / R
    som = np.sin(2 * np.pi * tom * t) + 0.22 * np.sin(4 * np.pi * tom * t) + 0.06 * np.sin(6 * np.pi * tom * t)
    return som * np.clip(t / 0.003, 0, 1) * np.clip((dura - t) / some, 0, 1)


def foco(_pacote):
    """A lente que quase acha o foco, a que acha e o bipe de dois tons na hora dos cantos verdes (a frase acaba a 0,60 s)."""
    abre, som = 0.60, np.zeros(int(1.50 * R))
    por(som, _motor(0.13), 0.10, 0.34)
    por(som, _motor(0.20), abre - 0.02, 0.62)
    por(som, _bipe(1568, 0.075, 0.012), abre + 0.40, 0.62)
    por(som, _bipe(2093, 0.13, 0.07), abre + 0.485, 0.80)
    return som


def _no_pico(som):
    return som / (np.abs(som).max() + 1e-9)


def vapor(_pacote):
    """As três passadas da mão no vidro molhado, a cada 0,35 s: o pano da pele que corre, com um guincho baixinho que sobe e desce."""
    som = np.zeros(int(1.30 * R))
    for k in range(3):
        t = np.arange(int(0.34 * R)) / R
        x = t / t[-1]
        corre = _no_pico(filtrado(SORTE.standard_normal(len(t)), 420, 3000 + 300 * (k == 1))) * np.sin(np.pi * x) ** 1.1
        nota = (820 - 60 * k) + 420 * np.sin(np.pi * x) + 14 * np.sin(2 * np.pi * 31 * t)
        aspero = 0.45 + 0.55 * np.abs(filtrado(SORTE.standard_normal(len(t)), 20, 90)) / 0.5
        guincho = np.sin(2 * np.pi * np.cumsum(nota) / R) * np.clip(aspero, 0, 1.4) * np.sin(np.pi * x) ** 2
        por(som, 0.80 * corre + 0.16 * guincho, 0.35 * k, (1.0, 0.92, 0.80)[k])
    return som


def cadarco(_pacote):
    """O tecido que roça enquanto é puxado, o nó que cede a 0,44 s, com um estalo macio, e as duas pontas que correm para os lados."""
    puxa, some, dura = 0.44, 0.42, 0.98
    t = np.arange(int(dura * R)) / R
    graos = 0.55 + 0.45 * np.clip(np.sin(2 * np.pi * np.cumsum(26 + 46 * np.clip(t / puxa, 0, 1)) / R), 0, 1) ** 0.7
    roca = filtrado(SORTE.standard_normal(len(t)), 900, 4200) * graos * np.interp(t, [0, 0.10, puxa - 0.02, puxa + 0.02], [0, 0.30, 1, 0])
    corre = filtrado(SORTE.standard_normal(len(t)), 700, 3000) * np.interp(t, [puxa, puxa + 0.10, puxa + some, dura], [0, 0.85, 0.12, 0])
    depois = np.clip(t - puxa, 0, None)
    cede = np.where(t >= puxa, np.sin(2 * np.pi * (150 - 320 * np.clip(depois, 0, 0.15)) * depois) * np.exp(-depois / 0.035), 0)
    estalo = np.where(t >= puxa, _no_pico(filtrado(SORTE.standard_normal(len(t)), 1200, 5200)) * np.exp(-depois / 0.010), 0)
    return 0.55 * _no_pico(roca) + 0.50 * _no_pico(corre) + 0.75 * cede + 0.45 * estalo


def paleto(pacote):
    """O botão que passa pela casa, seco e baixo, a 0,13 s, e as duas abas de pano que correm para os lados."""
    som, t = np.zeros(int(1.35 * R)), np.arange(int(0.09 * R)) / R
    panos = [ler(pacote, f"rpg-audio/cloth{k}") for k in (1, 2, 3, 4)]
    por(som, curta(filtrado(panos[2], 500, 5200), 0.10, 0.08), 0.06, 0.40)
    toque = np.sin(2 * np.pi * (250 - 420 * t) * t) * np.exp(-t / 0.014) + 0.5 * np.sin(2 * np.pi * 1180 * t) * np.exp(-t / 0.005)
    por(som, toque, 0.125, 0.46)
    for pano, tom, segundo, volume in ((panos[0], 0.52, 0.18, 0.95), (panos[1], 0.46, 0.27, 0.85), (panos[3], 0.60, 0.40, 0.55)):
        corre = _no_pico(filtrado(no_tom(pano, tom), 170, 7800))[:int(0.95 * R)]
        no_meio = np.interp(np.arange(len(corre)) / len(corre), [0, 0.22, 0.50, 0.80, 1], [0.15, 0.8, 1, 0.45, 0])
        por(som, corre * no_meio, segundo, volume)
    return som * np.clip((1.35 - np.arange(len(som)) / R) / 0.18, 0, 1)


def _amassado(dura, estalos, de, ate, seco):
    """Papel ou plástico amassado: estalinhos soltos, cada um curtinho, por cima de um roçar bem baixo."""
    som = _no_pico(filtrado(SORTE.standard_normal(int(dura * R)), de, ate)) * 0.10
    for segundo in np.sort(SORTE.uniform(0.01, dura - 0.06, estalos)):
        t = np.arange(int(SORTE.uniform(2, 5) * seco * R)) / R
        estalo = filtrado(SORTE.standard_normal(len(t)), de * SORTE.uniform(0.7, 1.6), ate) * np.exp(-t / seco)
        por(som, _no_pico(estalo), segundo, SORTE.uniform(0.1, 1.0) ** 2)
    return som


def seda(_pacote):
    """A caixa que se abre (o sons/caixa.flac do repositório) e, a partir de 0,62 s, o papel de seda que se afasta para os lados."""
    da_caixa = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "midia", "estilos", "sons", "caixa.flac")
    bruto = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", da_caixa, "-ac", "1", "-ar", str(R), "-f", "f32le", "-"],
                           capture_output=True, check=True).stdout
    som = np.zeros(int(1.60 * R))
    por(som, _no_pico(np.frombuffer(bruto, np.float32).astype(np.float64)), 0.0, 0.95)
    papel = _amassado(0.90, 120, 1400, 9000, 0.006)
    x = np.arange(len(papel)) / len(papel)
    por(som, _no_pico(papel) * np.interp(x, [0, 0.12, 0.55, 1], [0.2, 0.9, 1, 0]), 0.62, 0.85)
    return som


def plastico(_pacote):
    """O filme esticado, que estala baixinho, a lâmina que corre a partir de 0,55 s, com o estalo seco no fim, e as metades que fogem."""
    som = np.zeros(int(1.30 * R))
    esticado = _amassado(0.60, 22, 2500, 9000, 0.004)
    por(som, _no_pico(esticado) * np.interp(np.arange(len(esticado)) / len(esticado), [0, 0.1, 0.8, 1], [0, 1, 1, 0]), 0.0, 0.30)
    dura = 0.32
    t = np.arange(int(dura * R)) / R
    ruido, corre = SORTE.standard_normal(len(t)), np.zeros(len(t))
    for k, centro in enumerate(np.geomspace(1700, 7800, 8)):
        corre += filtrado(ruido, centro / 1.3, centro * 1.3) * np.exp(-((t / dura) ** 0.8 * 7 - k) ** 2)
    corre *= 0.62 + 0.38 * (np.sin(2 * np.pi * np.cumsum(95 + 130 * t / dura) / R) > 0.2)
    por(som, _no_pico(corre) * np.interp(t / dura, [0, 0.08, 0.85, 1], [0, 0.55, 1, 0]) ** 1.2, 0.55, 0.85)
    fim = np.arange(int(0.16 * R)) / R
    estalo = _no_pico(filtrado(SORTE.standard_normal(len(fim)), 1800, 9000)) * np.exp(-fim / 0.012)
    por(som, estalo + 0.6 * np.sin(2 * np.pi * 240 * fim) * np.exp(-fim / 0.02), 0.55 + 0.30, 0.55)
    foge = _amassado(0.42, 40, 2200, 9500, 0.005)
    por(som, _no_pico(foge) * np.interp(np.arange(len(foge)) / len(foge), [0, 0.15, 0.6, 1], [0.2, 1, 0.6, 0]), 0.76, 0.60)
    return som


def farol(_pacote):
    """A chavinha da lanterna, baixinha; aos 0,52 s, os dois estalos do relé, com o zumbido do filamento, e a luz que cresce, num sopro."""
    liga = 0.52
    t = np.arange(int(1.55 * R)) / R
    som, depois, ligado = np.zeros(len(t)), np.maximum(t - liga, 0), t >= liga

    def estalo(segundo, notas, forca):
        s = np.arange(int(0.09 * R)) / R
        toca = sum(a * np.sin(2 * np.pi * tom * s + SORTE.uniform(0, 6)) * np.exp(-s / some) for tom, some, a in notas)
        por(som, toca + SORTE.standard_normal(len(s)) * np.exp(-s / 0.0016) * 1.1, segundo, forca)
    estalo(0.012, ((1900, 0.006, 0.8), (4100, 0.004, 0.5)), 0.26)
    estalo(liga, ((1450, 0.008, 0.9), (3300, 0.005, 0.7), (5600, 0.003, 0.4)), 0.66)
    estalo(liga + 0.036, ((1150, 0.012, 0.9), (2600, 0.007, 0.6), (4400, 0.004, 0.3)), 0.85)
    som += 0.85 * np.sin(2 * np.pi * (150 * depois - 90 * depois ** 2)) * np.exp(-depois / 0.055) * np.clip(depois / 0.004, 0, 1) * ligado
    zumbido = np.sin(2 * np.pi * 120 * t) + 0.5 * np.sin(2 * np.pi * 240 * t + 1) + 0.25 * np.sin(2 * np.pi * 480 * t)
    som += 0.05 * zumbido * np.clip((depois - 0.03) / 0.05, 0, 1) * np.exp(-np.maximum(depois - 0.10, 0) / 0.22) * ligado
    abre = np.clip((depois - 0.10) / 0.30, 0, 1) ** 1.6 * np.exp(-(np.maximum(depois - 0.42, 0) / 0.24) ** 1.3)
    sopro = 0.7 * filtrado(SORTE.standard_normal(len(t)), 180, 900) \
        + 0.35 * filtrado(SORTE.standard_normal(len(t)), 900, 4200) * np.clip((depois - 0.18) / 0.3, 0, 1)
    sobe = np.clip(depois / 0.6, 0, 1)
    corpo = np.sin(2 * np.pi * np.cumsum(82 + 70 * sobe) / R) + 0.4 * np.sin(2 * np.pi * np.cumsum(164 + 140 * sobe) / R)
    return (som + abre * (0.62 * sopro / np.abs(sopro).max() + 0.20 * corpo)) * np.clip((1.55 - t) / 0.18, 0, 1)


def gravado(pacote, pasta, nome):
    """Um som gravado do sfx-brain-kit, no tom dele, começando no ataque e com o pico em 1."""
    arquivo = os.path.join(pacote, "audio", pasta, f"{nome}.wav")
    bruto = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", str(R), "-f", "f32le", "-"],
                           capture_output=True, check=True).stdout
    som = np.frombuffer(bruto, np.float32).astype(np.float64)
    som = som / np.abs(som).max()
    return som[max(0, np.argmax(np.abs(som) > 0.05) - 24):]


def caderno(pacote):
    """
    A capa dura que vira na espiral: ela descola e corre no ar, uma folha pesada, mais grave que a de papel fino; os anéis de arame tilintam
    baixinho enquanto ela gira; e ela deita na mesa, com o baque macio de um livro.
    """
    dura, deita = 1.05, 0.84                                # s: a revelação, e quando ela chega ao outro lado (desenho_do_caderno.VIRA)
    som = np.zeros(int((dura + 0.55) * R))
    t = np.arange(len(som)) / R
    por(som, no_tom(gravado(pacote, "everyday-props", "props-page-turn"), 0.62), 0.02, 0.95)
    vento = filtrado(SORTE.standard_normal(len(t)), 120, 700)
    som += 0.34 * vento / np.abs(vento).max() * np.exp(-((t - 0.40) / 0.16) ** 2)
    for quando, tom, forca in ((0.13, 3150, 0.7), (0.21, 4120, 0.5), (0.30, 2780, 1.0), (0.37, 3640, 0.6), (0.47, 4480, 0.5),
                               (0.58, 3010, 0.6)):
        depois = np.maximum(t - quando, 0)
        toque = sum(peso * np.sin(2 * np.pi * tom * vezes * depois) for vezes, peso in ((1, 1.0), (1.52, 0.5), (2.31, 0.3)))
        som += 0.035 * forca * toque * np.exp(-depois / 0.045) * (t >= quando)
    por(som, no_tom(gravado(pacote, "everyday-props", "props-book-close"), 0.72), deita, 0.62)
    depois = np.maximum(t - deita, 0)
    som += 0.30 * np.sin(2 * np.pi * (64 * depois + 26 * (1 - np.exp(-depois * 26)) / 26)) * np.exp(-depois / 0.07) * (t >= deita)
    return som * np.clip((dura + 0.50 - t) / 0.12, 0, 1)


ANTES_DO_ENTER = 2.50                           # s: do começo do som à revelação (cena_da_frase.SONS)
ANTES_DA_RESPOSTA = 2.00                        # s: o mesmo, na conversa


def teclado(pacote):
    """
    Uma tecla em cada batida da frase digitada, contada do fim para o começo, com a de espaço de vez em quando; o Enter, com o corpo da
    mesa; e a luz que corre dele: um sopro que abre, com um acorde baixinho embaixo.
    """
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import cena_da_frase

    def tecla(nome):
        return gravado(pacote, "keyboard", f"keyboard-{nome}")
    letras, espaco = [tecla(f"letter-{forca}") for forca in ("medium", "soft", "firm")], tecla("space-medium")
    som = np.zeros(int((ANTES_DO_ENTER + 1.05) * R))
    t = np.arange(len(som)) / R - ANTES_DO_ENTER
    for k, antes in enumerate(cena_da_frase.batidas_do_teclado()):
        qual = espaco if k % 6 == 4 else letras[(k * 2 + k // 4) % 3]
        por(som, no_tom(qual, SORTE.uniform(0.92, 1.10)), ANTES_DO_ENTER - antes, SORTE.uniform(0.42, 0.62))
    por(som, no_tom(tecla("return-firm"), 0.88), ANTES_DO_ENTER - 0.02, 1.0)
    depois = np.maximum(t, 0)
    mesa = np.sin(2 * np.pi * (58 * depois + 40 * (1 - np.exp(-depois * 30)) / 30))
    som += 0.42 * mesa * np.exp(-depois / 0.09) * np.clip(depois / 0.003, 0, 1)
    abre = np.clip(depois / 0.42, 0, 1) ** 1.5 * np.clip((0.98 - t) / 0.50, 0, 1) ** 1.3
    fundo, brilho = (filtrado(SORTE.standard_normal(len(t)), de, ate) for de, ate in ((160, 900), (1400, 7000)))
    som += abre * (0.30 * fundo / np.abs(fundo).max() + 0.26 * brilho / np.abs(brilho).max() * np.clip(depois / 0.5, 0, 1))
    acorde = sum(peso * np.sin(2 * np.pi * tom * (t + 3) + fase) for tom, peso, fase in ((220, 1.0, 0), (277.2, 0.7, 1), (329.6, 0.7, 2),
                                                                                        (440, 0.5, 3)))
    return np.tanh((som + 0.055 * acorde * abre) * 2.2)


def _a_janela(t):
    """A janela que se abre no vídeo em t = 0: um sopro macio que sobe, com um tom quente embaixo."""
    depois = np.maximum(t, 0)
    abre = np.clip(depois / 0.20, 0, 1) ** 1.4 * np.clip((0.86 - t) / 0.56, 0, 1) ** 1.6
    fundo, brilho = (filtrado(SORTE.standard_normal(len(t)), de, ate) for de, ate in ((240, 1100), (1500, 6500)))
    ar = 0.34 * fundo / np.abs(fundo).max() + 0.24 * brilho / np.abs(brilho).max() * np.clip(depois / 0.40, 0, 1)
    sobe = 2 * np.pi * (196 * depois + 98 * (depois - 0.18 * (1 - np.exp(-depois / 0.18))))
    return abre * (ar + 0.085 * np.sin(sobe) + 0.045 * np.sin(1.5 * sobe + 1))


def busca(pacote):
    """
    Um toque leve de celular em cada letra digitada, nas mesmas batidas do teclado; o toque que confirma; e a barra que se abre no vídeo:
    um sopro macio que sobe, com um tom quente embaixo.
    """
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import cena_da_frase

    toques = [gravado(pacote, "interface", f"click-tap-{forca}") for forca in ("soft", "medium")]
    som = np.zeros(int((ANTES_DO_ENTER + 0.95) * R))
    t = np.arange(len(som)) / R - ANTES_DO_ENTER
    for k, antes in enumerate(cena_da_frase.batidas_do_teclado()):
        por(som, no_tom(toques[(k * 3 + k // 5) % 2], SORTE.uniform(0.94, 1.08)), ANTES_DO_ENTER - antes, SORTE.uniform(0.34, 0.50))
    por(som, no_tom(gravado(pacote, "interface", "click-button-medium"), 0.92), ANTES_DO_ENTER - 0.02, 0.85)
    return np.tanh((som + _a_janela(t)) * 2.0)


def conversa(pacote):
    """
    A bolha do balão que entra, os dois estalinhos de lido, a bolha menor de quem responde, com um toque em cada pontinho que sobe, e a
    resposta: a bolha grande e a janela que se abre no vídeo.
    """
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import desenho_da_conversa as desenho

    media, miuda, grande = (gravado(pacote, "pops", f"pop-{tamanho}-bubble") for tamanho in ("medium", "small", "large"))
    toque = gravado(pacote, "interface", "click-tap-soft")
    som = np.zeros(int((ANTES_DA_RESPOSTA + 0.95) * R))
    por(som, media, ANTES_DA_RESPOSTA - desenho.ENTRA + 0.05, 0.80)
    for k in range(2):
        por(som, no_tom(toque, 1.25), ANTES_DA_RESPOSTA - desenho.LIDO + 0.06 * k, 0.22)
    por(som, miuda, ANTES_DA_RESPOSTA - desenho.DIGITA + 0.05, 0.46)
    for k in range(1, 3):
        por(som, no_tom(toque, 0.92 + 0.08 * k), ANTES_DA_RESPOSTA - desenho.DIGITA + 0.62 * (0.25 + 0.85 * k / (2 * np.pi)), 0.20)
    por(som, grande, ANTES_DA_RESPOSTA, 0.80)
    return np.tanh((som + _a_janela(np.arange(len(som)) / R - ANTES_DA_RESPOSTA)) * 1.8)


def camarim(_pacote):
    """
    As fileiras de lâmpadas que acendem, uma a cada passo e um pouco mais aguda que a de antes, com o zumbido quente delas crescendo por
    baixo, e o clarão macio da imagem no espelho, com o ar da câmera que entra.
    """
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import desenho_do_camarim as desenho

    som = np.zeros(int((desenho.ANTES + 1.25) * R))
    for k in range(desenho.FILEIRAS):
        t, tom = np.arange(int(0.10 * R)) / R, 2 ** (k / 24)
        estalo = _no_pico(filtrado(SORTE.standard_normal(len(t)), 1300, 5200)) * np.exp(-t / 0.0024)
        corpo = np.sin(2 * np.pi * 430 * tom * t) * np.exp(-t / 0.013) + 0.16 * np.sin(2 * np.pi * 2150 * tom * t) * np.exp(-t / 0.020)
        por(som, (0.34 * estalo + 0.66 * corpo) * np.clip(t / 0.0006, 0, 1), desenho.PASSO * k + 0.03, 0.42 + 0.03 * k)
    t = np.arange(len(som)) / R - desenho.ANTES
    zumbe = sum(forca * np.sin(2 * np.pi * hz * t) for hz, forca in ((120, 1.0), (240, 0.5), (360, 0.28), (600, 0.10)))
    som += zumbe * 0.035 * np.clip((t + desenho.ANTES) / 1.1, 0, 1) ** 1.5 * np.clip((0.55 - t) / 0.45, 0, 1)
    for de, ate, volume, sobe, desce in ((120, 1100, 0.62, 0.13, 0.34), (900, 3400, 0.30, 0.22, 0.26), (2600, 7000, 0.08, 0.10, 0.16)):
        ar = _no_pico(filtrado(SORTE.standard_normal(len(t)), de, ate))
        entra = np.where(t < sobe, np.clip(t / sobe, 0, 1) ** 1.6, np.exp(-np.clip(t - sobe, 0, None) / desce))
        som += ar * volume * entra * np.clip((1.22 - t) / 0.25, 0, 1)
    return np.tanh(som * 1.5)


ANTES_DA_AGUA = 1.50                            # s do som antes de a gota cair: a marola da piscina (cena_da_frase.SONS)


def agua(pacote):
    """A marola que bate de leve na borda, a gota que cai, a água que ela levanta, os pingos que voltam e a onda que passa e some."""
    dura = ANTES_DA_AGUA + 1.35
    t = np.arange(int(dura * R)) / R - ANTES_DA_AGUA
    som = np.zeros(len(t))

    def marulho(comeca, leva, de, ate, quanto):
        """Uma água que sobe e desce devagar: o ruído numa faixa, com o tremor dela."""
        q = np.clip((t - comeca) / leva, 0, 1)
        ruido = filtrado(SORTE.standard_normal(len(t)), de, ate)
        treme = np.interp(t, np.linspace(t[0], t[-1], 40), SORTE.uniform(0.35, 1.0, 40))
        return ruido / np.abs(ruido).max() * np.sin(np.pi * q) ** 1.5 * treme * quanto

    for comeca, leva, quanto in ((-1.75, 0.95, 0.30), (-1.15, 0.80, 0.24), (-0.62, 0.90, 0.28), (0.05, 1.25, 0.42)):
        som += marulho(comeca, leva, 260, 1500, quanto) + marulho(comeca + 0.08, leva * 0.8, 1400, 5200, quanto * 0.35)
    # As bolhinhas da marola: o tom de cada uma sobe enquanto ela some.
    for segundo, tom, volume in [(SORTE.uniform(-1.4, -0.15), SORTE.uniform(520, 980), SORTE.uniform(0.05, 0.12)) for _ in range(9)] + [
            (0.035, 430, 0.62), (0.10, 640, 0.34), (0.17, 820, 0.20)]:
        quantos = int(0.11 * R)
        q = np.arange(quantos) / R
        por(som, np.sin(2 * np.pi * tom * (q + 3.2 * q ** 2)) * np.exp(-q / 0.026) * np.clip(q / 0.002, 0, 1), ANTES_DA_AGUA + segundo, volume)
    pingo, respingo = gravado(pacote, "everyday-props", "props-drip"), gravado(pacote, "everyday-props", "props-splash")
    por(som, curta(pingo, 0.32), ANTES_DA_AGUA, 0.85)
    por(som, curta(no_tom(respingo, 0.92), 0.62, 0.3), ANTES_DA_AGUA + 0.012, 0.62)
    for k, segundo in enumerate((0.27, 0.34, 0.39, 0.47, 0.58)):                  # os pingos que ela levantou, de volta
        por(som, curta(no_tom(pingo, 1.25 + 0.16 * (k % 3)), 0.16), ANTES_DA_AGUA + segundo, 0.20 - 0.025 * k)
    return np.tanh(som * 1.15) * np.clip((t - t[0]) / 0.08, 0, 1) * np.clip((t[-1] - t) / 0.35, 0, 1)


ANTES_DA_PALMILHA = 1.30                        # s do som antes do 1º passo: as batidas do pé (cena_da_frase.SONS)


def _toc():
    """O chinelo de borracha que bate no chão de madeira: o baque curto da borracha e o som da tábua embaixo dele."""
    t = np.arange(int(0.20 * R)) / R
    baque = np.sin(2 * np.pi * (118 * t - 90 * t * t)) * np.exp(-t * 38)
    tabua = np.sin(2 * np.pi * 242 * t + 0.4) * np.exp(-t * 62)
    borracha = _no_pico(filtrado(SORTE.standard_normal(len(t)), 60, 2600) * np.exp(-t * 190))
    return _no_pico((0.80 * baque + 0.45 * tabua + 0.55 * borracha) * np.clip(t / 0.0012, 0, 1))


def palmilha(_pacote):
    """As três batidas do chinelo no chão e os dois passos dele: o ar de cada um, o primeiro pouso e o segundo, já fora da tela."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import desenho_da_palmilha as desenho

    som = np.zeros(int((ANTES_DA_PALMILHA + 1.35) * R))
    for bate, quanto in zip((*desenho.BATE, desenho.PASSO), (0.92, 0.84, 0.90, 1.0)):
        por(som, _toc(), ANTES_DA_PALMILHA + bate, quanto)
    por(som, _no_pico(filtrado(_toc(), 40, 700)), ANTES_DA_PALMILHA + desenho.REVELACAO - 0.02, 0.34)
    for comeca, leva, quanto in ((0.02, desenho.PASSO + 0.02, 0.20), (desenho.PASSO + desenho.PARADA, 0.56, 0.26)):
        t = np.arange(int(leva * R)) / R
        por(som, _no_pico(filtrado(SORTE.standard_normal(len(t)), 260, 2200)) * np.sin(np.pi * t / t[-1]) ** 2, ANTES_DA_PALMILHA + comeca, quanto)
    return np.tanh(som * 1.1)


ANTES_DO_VENTO = 0.75                           # s do som antes da revelação: o clique e o motor que pega velocidade (cena_da_frase.SONS)


def ventilador(pacote):
    """O clique do botão, o motor que sobe de tom, o vento picado pelas pás cada vez mais depressa e a rajada que leva as letras."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import desenho_do_ventilador as desenho

    dura = ANTES_DO_VENTO + 1.30
    t = np.arange(int(dura * R)) / R - ANTES_DO_VENTO
    desde = np.clip(t - desenho.LIGA, 0, None)
    q = np.clip(desde / desenho.ATE_LA, 0, 1)
    # As pás passam no giro do desenho: a velocidade cresce com o quadrado do tempo.
    giro = desenho.DEPRESSA * (desenho.ATE_LA * q ** 3 / 3 + np.clip(desde - desenho.ATE_LA, 0, None))
    pica = 1 - 0.55 * (1 - 0.55 * q) * (0.5 + 0.5 * np.cos(desenho.PAS * giro))

    def ar(de, ate):
        return _no_pico(filtrado(SORTE.standard_normal(len(t)), de, ate))
    vento = (ar(90, 700) * 0.55 * q ** 1.4 + ar(500, 2600) * 0.34 * q ** 2 + ar(2400, 7000) * 0.10 * q ** 2.6) * pica
    motor = np.cumsum(2 * np.pi * (58 + 62 * q ** 1.2) / R)
    zumbe = (np.sin(motor) + 0.45 * np.sin(2 * motor + 0.6) + 0.18 * np.sin(3 * motor)) * 0.15 * q ** 0.8
    # A rajada que leva as letras, e a câmera que passa pela grade: sobe, abre e some.
    rajada = (ar(220, 1500) * 0.75 + ar(1400, 6000) * 0.42) * np.sin(np.pi * np.clip((t + 0.02) / 0.95, 0, 1) ** 0.62) ** 1.6 * 0.95
    som = (vento + zumbe) * np.clip((1.22 - t) / 0.55, 0, 1) ** 1.4 + rajada
    por(som, curta(gravado(pacote, "mechanical", "mechanical-switch-heavy"), 0.16), ANTES_DO_VENTO + desenho.LIGA - 0.015, 0.62)
    return np.tanh(som * 1.1) * np.clip((t - t[0]) / 0.03, 0, 1) * np.clip((t[-1] - t) / 0.2, 0, 1)


ANTES_DA_GAVETA = 0.30                          # s do som antes da revelação: a mão no puxador (cena_da_frase.SONS)


def gaveta(pacote):
    """A mão no puxador, a madeira que corre no trilho, mais grave quanto mais devagar, e a batida macia dela toda aberta."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import desenho_da_gaveta as desenho

    dura = ANTES_DA_GAVETA + desenho.PARA * desenho.REVELACAO + 0.45
    t = np.arange(int(dura * R)) / R - ANTES_DA_GAVETA
    q = np.clip((t + desenho.ANTES) / (desenho.PARA * desenho.REVELACAO + desenho.ANTES), 0, 1)
    saiu = 1 - (1 - q ** 1.7) ** 2.3                                # o mesmo andar do desenho
    corre = _no_pico(np.gradient(saiu))
    som = np.zeros(len(t))
    for de, ate, volume, vem in ((70, 320, 0.95, 0.8), (260, 1100, 0.55, 1.0), (900, 3800, 0.20, 1.6)):
        som += _no_pico(filtrado(SORTE.standard_normal(len(t)), de, ate)) * volume * corre ** vem
    # O trilho não é liso: o rangido baixinho treme com a distância que ela andou.
    som *= 0.80 + 0.20 * np.sin(2 * np.pi * 34 * saiu + 1.1 * np.sin(2 * np.pi * 7 * saiu))
    por(som, curta(gravado(pacote, "foley", "foley-wood-slide"), 0.50), ANTES_DA_GAVETA - desenho.ANTES + 0.02, 0.50)
    por(som, curta(no_tom(gravado(pacote, "mechanical", "mechanical-latch-light"), 0.80), 0.11), 0.04, 0.30)
    para = ANTES_DA_GAVETA + desenho.PARA * desenho.REVELACAO - 0.05
    por(som, curta(no_tom(gravado(pacote, "foley", "foley-wood-touch"), 0.62), 0.20), para, 0.62)
    por(som, np.sin(2 * np.pi * 88 * t[:int(0.22 * R)]) * np.exp(-np.arange(int(0.22 * R)) / R / 0.045), para, 0.34)
    return som * np.clip((t - t[0]) / 0.01, 0, 1) * np.clip((t[-1] - t) / 0.08, 0, 1)


ANTES_DA_GELADEIRA = 0.30                       # s do som antes da revelação: a borracha que desgruda


def geladeira(pacote):
    """A borracha que desgruda, a luz que liga, o ar que a porta empurra, as garrafas que se tocam nela e o ar frio que escorre."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import desenho_da_geladeira as desenho

    dura = ANTES_DA_GELADEIRA + desenho.REVELACAO + 0.10
    t = np.arange(int(dura * R)) / R - ANTES_DA_GELADEIRA
    som, desgruda = np.zeros(len(t)), ANTES_DA_GELADEIRA - desenho.ANTES
    s = np.arange(int(0.20 * R)) / R
    # A ventosa da borracha: um puxão curto de ar e o baque macio da porta que solta.
    por(som, _no_pico(filtrado(SORTE.standard_normal(len(s)), 170, 1500)) * np.exp(-((s - 0.036) / 0.026) ** 2), desgruda, 0.90)
    por(som, np.sin(2 * np.pi * (78 * s + 1.3 * (1 - np.exp(-s / 0.030)))) * np.exp(-s / 0.042), desgruda + 0.034, 0.85)
    # O ar que ela empurra, pelo mesmo andar do desenho.
    corre = _no_pico(np.gradient(np.array([desenho.abriu(float(u)) for u in t[::240]]))).clip(0)
    corre = np.interp(t, t[::240], corre) * (t > -0.05)
    som += _no_pico(filtrado(SORTE.standard_normal(len(t)), 120, 720)) * corre ** 1.2 * 0.46
    som += _no_pico(filtrado(SORTE.standard_normal(len(t)), 700, 2600)) * corre ** 1.8 * 0.15
    # A luz liga, e as garrafas da porta balançam.
    por(som, curta(gravado(pacote, "mechanical", "mechanical-switch-light"), 0.07), ANTES_DA_GELADEIRA + 0.05, 0.20)
    vidro = gravado(pacote, "foley", "foley-glass-touch")
    for segundo, tom, volume in ((0.20, 1.00, 0.36), (0.285, 1.19, 0.24), (0.40, 0.92, 0.15)):
        por(som, curta(no_tom(vidro, tom), 0.34, 0.20), ANTES_DA_GELADEIRA + segundo, volume)
    # O motor, baixinho, e o ar frio que escorre.
    aberta = np.clip(t / 0.25, 0, 1)
    som += (np.sin(2 * np.pi * 60 * t) + 0.6 * np.sin(2 * np.pi * 120 * t + 0.7) + 0.25 * np.sin(2 * np.pi * 180 * t)) * aberta * 0.055
    frio = np.clip((t - 0.10) / 0.35, 0, 1) * np.clip((desenho.REVELACAO - t) / 0.55, 0, 1)
    som += _no_pico(filtrado(SORTE.standard_normal(len(t)), 2400, 8500)) * frio * 0.13
    return som * np.clip((t - t[0]) / 0.01, 0, 1) * np.clip((t[-1] - t) / 0.16, 0, 1)


ANTES_DO_CLIMATIZADOR = 0.55                    # s do som antes da revelação: o botão e as luzes da velocidade (cena_da_frase.SONS)


def climatizador(pacote):
    """O bipe do botão, um tique por luz da velocidade, o motorzinho das aletas, o encaixe da última e o vento que sai."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import desenho_do_climatizador as desenho

    dura = ANTES_DO_CLIMATIZADOR + desenho.REVELACAO + 0.06
    t = np.arange(int(dura * R)) / R - ANTES_DO_CLIMATIZADOR
    som = np.zeros(len(t))
    por(som, _bipe(1568, 0.10, 0.05), ANTES_DO_CLIMATIZADOR + desenho.LIGA, 0.20)
    tique = curta(gravado(pacote, "mechanical", "mechanical-switch-light"), 0.06)
    for k in range(3):
        por(som, no_tom(tique, 1.0 + 0.14 * k), ANTES_DO_CLIMATIZADOR + desenho.LIGA + 0.10 + desenho.LUZ * k, 0.20)
    # O motorzinho: soa enquanto alguma aleta vira, pelo andar do desenho.
    viram = np.array([sum(desenho.virou(k, float(u)) for k in range(desenho.ALETAS)) for u in t[::240]])
    corre = np.interp(t, t[::240], _no_pico(np.gradient(viram)).clip(0))
    giro = np.cumsum(2 * np.pi * (210 + 190 * corre) / R)
    som += (np.sin(giro) + 0.5 * np.sin(2.01 * giro) + 0.25 * np.sin(3.02 * giro)) * corre ** 0.7 * 0.060
    som += _no_pico(filtrado(SORTE.standard_normal(len(t)), 900, 4200)) * corre ** 1.4 * 0.10
    acaba = desenho.VIRA + desenho.ESCADA * (desenho.ALETAS - 1) + desenho.ANDA
    por(som, curta(no_tom(gravado(pacote, "mechanical", "mechanical-latch-light"), 0.86), 0.10), ANTES_DO_CLIMATIZADOR + acaba - 0.04, 0.24)
    # O vento: nasce com a 1ª aleta, cresce com a câmera que chega e some quando ela passa.
    q = np.clip((t - desenho.VIRA) / (desenho.REVELACAO - desenho.VIRA), 0, 1)
    sopro = np.sin(np.pi * q ** 0.80) ** 1.5
    for de, ate, volume, vem in ((110, 620, 0.78, 1.0), (480, 2400, 0.44, 1.3), (2200, 7000, 0.14, 1.9)):
        som += _no_pico(filtrado(SORTE.standard_normal(len(t)), de, ate)) * volume * sopro ** vem
    return np.tanh(som * 1.1) * np.clip((t - t[0]) / 0.01, 0, 1) * np.clip((t[-1] - t) / 0.12, 0, 1)


ANTES_DA_TABUA = 1.40                           # s do som antes da revelação: as rodelas que caem (cena_da_frase.SONS)


def tabua(pacote):
    """As rodelas que caem na madeira, uma a uma, o aço que encosta e a faca que raspa a tábua, no andar do desenho."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    import desenho_da_tabua as desenho

    dura = ANTES_DA_TABUA + desenho.REVELACAO + 0.10
    t = np.arange(int(dura * R)) / R - ANTES_DA_TABUA
    som, s = np.zeros(len(t)), np.arange(int(0.09 * R)) / R
    madeira = gravado(pacote, "foley", "foley-wood-touch")
    for k, (_nome, _x, _y, raio, _giro) in enumerate(desenho.RODELAS):
        bate = ANTES_DA_TABUA + desenho.CAI + desenho.CADA * k + 0.86 * desenho.QUEDA
        # A rodela maior cai mais grave e mais forte; por cima da madeira, o estalinho molhado dela.
        por(som, curta(no_tom(madeira, 1.55 - raio / 105 + 0.05 * (k % 3)), 0.09), bate, 0.16 + raio / 330)
        molhado = _no_pico(filtrado(SORTE.standard_normal(len(s)), 700, 3400)) * np.exp(-s / 0.012)
        por(som, molhado, bate, 0.06 + raio / 900)
    # O aço que encosta: o tinido fino, que some depressa.
    u = np.arange(int(0.42 * R)) / R
    tons = ((3140, 1.0, 0.085), (4730, 0.6, 0.060), (7050, 0.35, 0.040))
    tinido = sum(v * np.sin(2 * np.pi * f * u + f) * np.exp(-u / some) for f, v, some in tons)
    por(som, tinido * np.clip(u / 0.004, 0, 1), ANTES_DA_TABUA - 0.03, 0.10)
    # A raspada: o chiado do fio na madeira, tão forte quanto a faca corre, e tremido pelos veios.
    anda = np.array([desenho.faca_em(float(v)) for v in t[::240]])
    corre = np.interp(t, t[::240], _no_pico(np.gradient(anda)).clip(0)) * ((t > -desenho.ANTES) & (t < desenho.RASPA * desenho.REVELACAO))
    corre = np.convolve(corre, np.hanning(1201) / np.hanning(1201).sum(), "same")
    veios = 0.82 + 0.18 * np.sin(2 * np.pi * np.interp(t, t[::240], anda) / 21)
    for de, ate, volume, vem in ((260, 1100, 0.34, 1.0), (1100, 4200, 0.50, 1.2), (4200, 9000, 0.16, 1.6)):
        som += _no_pico(filtrado(SORTE.standard_normal(len(t)), de, ate)) * volume * corre ** vem * veios
    return som * np.clip((t - t[0]) / 0.01, 0, 1) * np.clip((t[-1] - t) / 0.10, 0, 1)


def main(pacote, pasta, das_teclas="", so_este=""):
    for nome, faz in (("persiana", persiana), ("azulejo", azulejo), ("tecido", tecido), ("fogos", fogos), ("onda", onda),
                      ("viseira", viseira), ("lousa", lousa), ("porta", porta), ("nuvens", nuvens), ("folhinha", folhinha),
                      ("mostrador", mostrador), ("foco", foco), ("vapor", vapor), ("cadarco", cadarco), ("paleto", paleto),
                      ("seda", seda), ("plastico", plastico), ("farol", farol), ("teclado", teclado), ("caderno", caderno),
                      ("lencol", lencol), ("busca", busca), ("conversa", conversa), ("camarim", camarim), ("agua", agua),
                      ("palmilha", palmilha), ("ventilador", ventilador), ("gaveta", gaveta),
                      ("geladeira", geladeira), ("climatizador", climatizador), ("tabua", tabua)):
        if so_este not in ("", nome):
            continue
        som = faz(das_teclas if faz in (teclado, caderno, busca, conversa, agua, ventilador, gaveta, geladeira,
                                  climatizador, tabua) else pacote)
        pontos = (som / np.abs(som).max() * 0.89 * 32767).astype(np.int16)
        with wave.open(os.path.join(pasta, nome + ".wav"), "wb") as arquivo:
            arquivo.setnchannels(1)
            arquivo.setsampwidth(2)
            arquivo.setframerate(R)
            arquivo.writeframes(pontos.tobytes())
        print("ok", nome)


if __name__ == "__main__":
    main(*sys.argv[1:5])
