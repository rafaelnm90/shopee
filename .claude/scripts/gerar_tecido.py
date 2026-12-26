#!/usr/bin/env python3
"""
O movimento do tecido ao vento da cena da frase do começo (desenho_do_tecido.py), feito uma vez aqui e guardado em
midia/estilos/tecido.npz: o servidor só o desenha.

O pano é uma malha de pontos presa em cima, franzida como o decote de um vestido, com molas entre os vizinhos, o peso e o vento. Ele
balança na brisa enquanto a frase é lida, e, aos SOLTA segundos, uma rajada o solta e o leva para o alto, à direita. A posição de cada
ponto é em px do vídeo (1080x1920); z é o que ele tem para a frente. No arquivo, só os números inteiros da diferença entre um instante e
o seguinte e entre um ponto e o vizinho, em dois planos de bytes: uns 500 KB.

    python3 .claude/scripts/gerar_tecido.py
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import desenho_do_tecido as tecido  # noqa: E402

COLUNAS, LINHAS = tecido.COLUNAS, 2 * tecido.LINHAS     # a malha da conta tem o dobro das linhas da guardada
PASSOS, VOLTAS = 8, 4                   # por quadro de 1/30 s
SEMENTE = 7


def _molas():
    """As molas em grupos sem ponto repetido, para resolver cada grupo de uma vez: (de, para, o comprimento, a força)."""
    i = np.arange(COLUNAS * LINHAS).reshape(LINHAS, COLUNAS)
    dx, dy = tecido.LARGO / (COLUNAS - 1), tecido.ALTO / (LINHAS - 1)
    grupos = []

    def por(a, b, resto, forca):
        grupos.append((a.ravel(), b.ravel(), resto, forca))
    for r in (0, 1):
        por(i[:, r:COLUNAS - 1:2], i[:, r + 1::2][:, :i[:, r:COLUNAS - 1:2].shape[1]], dx, 1.0)
        por(i[r:LINHAS - 1:2], i[r + 1::2][:i[r:LINHAS - 1:2].shape[0]], dy, 1.0)
        por(i[r:LINHAS - 1:2, :-1], i[r + 1::2, 1:][:i[r:LINHAS - 1:2].shape[0]], math.hypot(dx, dy), 0.35)
        por(i[r:LINHAS - 1:2, 1:], i[r + 1::2, :-1][:i[r:LINHAS - 1:2].shape[0]], math.hypot(dx, dy), 0.35)
    for r in range(4):                                  # as mais longas, que seguram a dobra
        a = i[:, r:COLUNAS - 2:4]
        por(a, i[:, r + 2::4][:, :a.shape[1]], 2 * dx, 0.06)
        a = i[r:LINHAS - 2:4]
        por(a, i[r + 2::4][:a.shape[0]], 2 * dy, 0.10)
    return grupos


def simular():
    """As posições do pano (120 por segundo, do segundo 0 ao fim do voo)."""
    solta, ate = tecido.SOLTA, tecido.SOLTA + tecido.VOO
    sorteio = np.random.default_rng(SEMENTE)
    u, v = np.meshgrid(np.linspace(0, 1, COLUNAS), np.linspace(0, 1, LINHAS))
    # O franzido: dobras de larguras desiguais.
    larguras = sorteio.uniform(0.7, 1.5, 11)
    fase = np.interp(u, np.linspace(0, 1, 12), np.concatenate([[0], np.cumsum(larguras)]) / larguras.sum()) * 11 * 2 * math.pi
    altura = 19 * (0.75 + 0.5 * np.interp(u, np.linspace(0, 1, 9), sorteio.uniform(0, 1, 9)))
    p = np.stack([tecido.X0 + (tecido.X1 - tecido.X0) * u, tecido.Y0 + tecido.ALTO * 0.985 * v,
                  altura * np.sin(fase) * (0.55 + 0.45 * v)], -1).reshape(-1, 3)
    antes, casa, preso, grupos = p.copy(), p.copy(), np.zeros(COLUNAS * LINHAS, bool), _molas()
    preso[:COLUNAS] = True
    h, t, passo, guardados = 1 / 30 / PASSOS, -1.7, 0, []
    ondas = [(sorteio.uniform(0, 2 * math.pi), sorteio.uniform(0.8, 1.25)) for _ in range(6)]
    solta_em = np.concatenate([solta + 0.02 + 0.20 * u[0], np.full(COLUNAS * LINHAS - COLUNAS, -9.0)])
    while t < ate + 0.02:
        voando, q = t >= solta, min(max((t - solta) / 0.30, 0.0), 1.0)
        forca = q * q * (3 - 2 * q)
        x, y = p[:, 0], p[:, 1]
        g = p.reshape(LINHAS, COLUNAS, 3)
        normal = np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0))
        normal = (normal / np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-6)).reshape(-1, 3)
        vel = (p - antes) / h
        # O vento: a brisa de antes, em ondas que correm o pano; depois, a rajada que o leva.
        onda = sum(np.sin((x * a + y * b) / c + t * w * k1 + f1) * s for (f1, k1), (a, b, c, w, s) in zip(ondas, (
            (0.8, 0.6, 210, 3.1, 260), (-0.35, 0.9, 330, 2.3, 330), (0.95, -0.2, 160, 4.3, 120), (0.2, 1.0, 520, 1.5, 300),
            (1.0, 0.3, 90, 5.5, 45), (0.6, -0.8, 260, 2.9, 130))))
        vento = np.stack([np.full_like(x, 90.0), np.full_like(x, -20.0),
                          60 + onda * (0.62 + 0.5 * np.clip(y / 1900, 0, 1.2))], -1)
        if voando:
            corre = np.sin((0.62 * x - 0.78 * y) / 175 - t * 15.0 + 1.3 * np.sin(y / 420))
            rajada = np.stack([2500 + 500 * corre, -2300 + 380 * corre, 700 + 1500 * corre], -1)
            vento = vento * (1 - forca) + rajada * forca
        relativo = vento - vel
        acel = (relativo * normal).sum(1, keepdims=True) * normal * (5.2 + 3.5 * forca) + relativo * (0.35 + 1.15 * forca)
        acel[:, 1] += 2600 * (1 - 0.92 * forca)
        if voando:
            # O canto de baixo, à esquerda, sai primeiro; o resto vem atrás dele.
            frente = np.clip(1.15 - 0.55 * u.ravel() - 0.15 * (1 - v.ravel()), 0.35, 1.2)
            acel += np.array([6400.0, -7600.0, 1500.0]) * (frente * forca)[:, None]
        antes, p = p, p + (p - antes) * (0.996 if voando else 0.992) + acel * h * h
        preso = preso & (t < solta_em)
        for _ in range(VOLTAS):
            for a, b, resto, k in grupos:
                d = p[b] - p[a]
                tamanho = np.sqrt((d * d).sum(1)) + 1e-9
                wa, wb = ~preso[a], ~preso[b]
                corrige = d * ((tamanho - resto) / tamanho * k)[:, None]
                soma = wa.astype(float) + wb + 1e-9
                p[a] += corrige * (wa / soma)[:, None]
                p[b] -= corrige * (wb / soma)[:, None]
            p[preso] = casa[preso]
        t += h
        passo += 1
        if passo % 2 == 0 and t >= -1e-6:
            guardados.append(p.reshape(LINHAS, COLUNAS, 3).copy())
    return np.stack(guardados)


def main():
    feito = simular()
    k = int(round(tecido.SOLTA * 120))
    # A brisa em 30 instantes por segundo e o voo em 60, uma linha sim e a outra não.
    guardado = np.concatenate([feito[:k + 1:120 // tecido.NA_BRISA], feito[k::120 // tecido.NO_VOO][1:]])[:, ::2]
    inteiro = np.round(np.clip(guardado, -8000, 8000)).astype(np.int16)
    d = np.diff(inteiro, axis=0, prepend=np.zeros((1,) + inteiro.shape[1:], np.int16))
    d = np.diff(d, axis=2, prepend=np.zeros(d.shape[:2] + (1, 3), np.int16))
    cru = np.frombuffer(np.ascontiguousarray(np.moveaxis(d, -1, 0)).astype("<i2").tobytes(), np.uint8).reshape(-1, 2)
    np.savez_compressed(tecido.ARQUIVO, planos=cru.T.copy(), forma=np.array(inteiro.shape))
    print(inteiro.shape, os.path.getsize(tecido.ARQUIVO) // 1024, "KB")
    assert np.abs(tecido.malha() - np.round(guardado)).max() < 1e-3


if __name__ == "__main__":
    main()
