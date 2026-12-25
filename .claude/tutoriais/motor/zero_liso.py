"""
zero_liso.py: o zero da letra dos tutoriais sem o risco no meio, que confunde quem lê "30". A Atkinson Hyperlegible Next só
tem o zero cortado; aqui o contorno de fora fica igual, e os dois furos viram um só. Escreve zero-PESO.woff2 (só o "0", com
outro nome, como a licença OFL pede). Precisa do fontTools e do brotli.
"""
import os

import numpy as np
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

AQUI = os.path.dirname(os.path.abspath(__file__))


def contornos(glifos, nome):
    """Cada contorno do glifo em pontos: a curva vira 24 pedacinhos."""
    pena = DecomposingRecordingPen(glifos)
    glifos[nome].draw(pena)
    todos, atual = [], []
    for op, p in pena.value:
        if op == "moveTo":
            atual = [p[0]]
        elif op == "lineTo":
            atual.append(p[0])
        elif op == "qCurveTo":
            p = list(p)
            pontos = [atual[-1]]
            for i, c in enumerate(p[:-1]):
                fim = p[-1] if i == len(p) - 2 else ((c[0] + p[i + 1][0]) / 2, (c[1] + p[i + 1][1]) / 2)
                a = pontos[-1]
                for k in np.linspace(0, 1, 25)[1:]:
                    pontos.append(((1 - k) ** 2 * a[0] + 2 * k * (1 - k) * c[0] + k * k * fim[0],
                                   (1 - k) ** 2 * a[1] + 2 * k * (1 - k) * c[1] + k * k * fim[1]))
            atual += pontos[1:]
        elif op in ("closePath", "endPath"):
            todos.append(atual)
    return todos


def area(p):
    x, y = np.array(p).T
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def casco(pontos):
    """O contorno de fora de um monte de pontos, no sentido anti-horário."""
    p = sorted(set((round(x, 2), round(y, 2)) for x, y in pontos))
    vira = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    def meio(lista):
        s = []
        for q in lista:
            while len(s) >= 2 and vira(s[-2], s[-1], q) <= 0:
                s.pop()
            s.append(q)
        return s[:-1]
    return meio(p) + meio(p[::-1])


for peso in (600, 700, 800):
    f = instantiateVariableFont(TTFont(os.path.join(AQUI, "fonte.woff2")), {"wght": peso})
    cs = sorted(contornos(f.getGlyphSet(), "zero"), key=lambda c: -abs(area(c)))
    fora, furo = cs[0], casco([p for c in cs[1:] for p in c])
    if (area(fora) > 0) == (area(furo) > 0):
        furo = furo[::-1]
    pena = TTGlyphPen(None)
    for c in (fora, furo):
        pena.moveTo(tuple(round(v) for v in c[0]))
        for q in c[1:]:
            pena.lineTo(tuple(round(v) for v in q))
        pena.closePath()
    f["glyf"]["zero"] = pena.glyph()
    for n in f["name"].names:
        if n.nameID in (1, 3, 4, 6, 16):
            n.string = "ZeroLiso" + str(peso)
    op = Options()
    op.flavor, op.layout_features, op.name_IDs = "woff2", [], ["*"]
    s = Subsetter(op)
    s.populate(unicodes=[0x30])
    s.subset(f)
    f.flavor = "woff2"
    f.save(os.path.join(AQUI, f"zero-{peso}.woff2"))
    print(peso, len(cs), "contornos antes;", os.path.getsize(os.path.join(AQUI, f"zero-{peso}.woff2")), "bytes")
