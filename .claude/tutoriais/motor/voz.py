"""
A voz dos tutoriais: a mesma em todos os vídeos, para o canal ter um jeito só de falar.

    python3 voz.py VIDEO SAIDA.json [PEDIDO...]     o pedido das vozes, para o narracao_shopee_video.py cifrar-falas

O roteiro de cada vídeo (VIDEO/roteiro.py) tem BLOCOS, em que cada frase é (chave, texto, pausa): a pausa (s) é o silêncio
depois dela, para a pessoa ter tempo de fazer, e a barra "|" no texto é onde a legenda troca. PEDIDOS junta os blocos que
cabem num pedido só à voz: a chave grátis dá poucos por dia.
"""
import importlib.util
import json
import os
import sys

VOZ = "Gacrux"
JEITO = ("Fale em português do Brasil, devagar e com carinho, como uma professora paciente ensinando a avó a mexer no "
         "celular. Dicção bem clara, um sorriso na voz e uma pausa curta entre as frases")
MAXIMO_DO_PEDIDO = 600          # as letras de cada fala, pelo narracao_shopee_video.MAXIMO_DA_FALA


def roteiro(video):
    """O roteiro.py da pasta do vídeo, lido pelo caminho: cada vídeo tem o dele, com o mesmo nome."""
    ficha = importlib.util.spec_from_file_location("roteiro_do_video", os.path.join(video, "roteiro.py"))
    modulo = importlib.util.module_from_spec(ficha)
    ficha.loader.exec_module(modulo)
    return modulo


def limpo(texto):
    """A frase como a voz a diz, sem as trocas da legenda."""
    return " ".join(texto.replace("|", " ").split())


def frases(r, pedido):
    """[(chave, texto, pausa)] de um pedido, com as trocas da legenda."""
    return [f for bloco in r.PEDIDOS[pedido] for f in r.BLOCOS[bloco]]


def falas(r, pedidos=None):
    """O pedido das vozes, um texto por pedido."""
    lista = []
    for nome in pedidos or r.PEDIDOS:
        texto = " ".join(limpo(f[1]) for f in frases(r, nome))
        if len(texto) > MAXIMO_DO_PEDIDO:
            sys.exit(f"{nome}: {len(texto)} letras, e o máximo é {MAXIMO_DO_PEDIDO}")
        lista.append({"nome": nome, "voz": VOZ, "jeito": JEITO, "texto": texto})
    return {"falas": lista}


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    r = roteiro(sys.argv[1])
    pedido = falas(r, sys.argv[3:])
    with open(sys.argv[2], "w", encoding="utf-8") as arquivo:
        json.dump(pedido, arquivo, ensure_ascii=False, indent=1)
    total = [f for bloco in r.BLOCOS.values() for f in bloco]
    letras = sum(c.isalpha() for f in total for c in f[1])
    print({f["nome"]: len(f["texto"]) for f in pedido["falas"]}, "letras por pedido")
    print("o vídeo inteiro: uns", round(letras / 9.3 + sum(f[2] for f in total)), "s")
