"""
O roteiro do vídeo "aumentar a letra do celular": cada bloco é uma gravação da voz, e cada frase, uma legenda.
A pausa (s) é o silêncio depois da frase, para a pessoa ter tempo de fazer.
"""
VOZ = "Gacrux"
JEITO = ("Fale em português do Brasil, devagar e com carinho, como uma professora paciente ensinando a avó a mexer no "
         "celular. Dicção bem clara, um sorriso na voz e uma pausa curta entre as frases")

BLOCOS = {
    "abertura": [
        ("a1", "A letra do seu celular está pequena demais?", 0.35),
        ("a2", "Você vive afastando o celular para conseguir ler?", 0.5),
        ("a3", "Calma, isso tem jeito!", 0.6),
        ("a4", "Hoje eu vou te mostrar como deixar essa letra bem maior.", 0.6),
        ("a5", "São só quatro passos, e eu vou bem devagar.", 0.5),
        ("a6", "Se precisar, pode pausar o vídeo.", 0.9),
    ],
    "passo1": [
        ("b1", "Passo um. No seu celular, procure o desenho de uma engrenagem.", 0.8),
        ("b2", "O nome dela é Configurar, ou Configurações.", 0.8),
        ("b3", "Não achou? Coloque o dedo no meio da tela e arraste para cima.", 0.9),
        ("b4", "Assim, aparece tudo o que você tem no celular.", 0.7),
        ("b5", "Achou a engrenagem? Toque nela, uma vez só.", 2.2),
    ],
    "passo2": [
        ("c1", "Passo dois. Abriu uma lista, não foi? Procure a palavra Tela.", 0.8),
        ("c2", "Para ver o resto da lista, arraste o dedo para cima, devagar.", 0.9),
        ("c3", "Achou? Toque em Tela.", 2.2),
        ("c4", "No celular da Samsung, está escrito Visor. É a mesma coisa.", 0.9),
    ],
    "passo3": [
        ("d1", "Passo três. Toque em Tamanho da fonte.", 2.2),
        ("d2", "Fonte é só o nome que o celular dá para a letra.", 0.7),
        ("d3", "Não achou? Procure uma linha com a palavra fonte, ou a palavra texto.", 1.0),
    ],
    "passo4": [
        ("e1", "Passo quatro. Agora, escolha o tamanho da letra.", 0.7),
        ("e2", "Toque em Grande. Olha só a letra crescendo!", 1.8),
        ("e3", "Quer maior ainda? Toque em Enorme.", 2.0),
        ("e4", "No seu celular aparece uma bolinha numa linha?", 0.5),
        ("e5", "Então, coloque o dedo na bolinha e arraste para a direita.", 1.2),
        ("e6", "Pode mexer sem medo, até ficar bom para os seus olhos.", 0.9),
    ],
    "pronto": [
        ("f1", "Pronto! O celular já guardou sozinho.", 0.8),
        ("f2", "Olha a diferença: antes, era assim. E agora, ficou assim!", 1.6),
        ("f3", "Vamos repetir? Engrenagem. Tela. Tamanho da fonte. E escolha a letra maior.", 1.2),
        ("f4", "Se este vídeo te ajudou, mande para quem também aperta os olhos para ler.", 0.6),
        ("f5", "E me conte aqui embaixo: o que mais você quer aprender no celular?", 0.6),
        ("f6", "Um abraço, e até o próximo!", 2.5),
    ],
}


# Cada pedido à voz junta os blocos que cabem nele: a chave grátis dá poucos pedidos por dia.
PEDIDOS = {"abertura": ["abertura"], "passos12": ["passo1", "passo2"], "passos34": ["passo3", "passo4"],
           "pronto": ["pronto"]}


def falas(pedidos=None):
    """O pedido das vozes, um texto por pedido."""
    return {"falas": [{"nome": nome, "voz": VOZ, "jeito": JEITO,
                       "texto": " ".join(f[1] for b in PEDIDOS[nome] for f in BLOCOS[b])}
                      for nome in (pedidos or PEDIDOS)]}
