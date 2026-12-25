"""O roteiro de "O celular não toca quando ligam?" (o formato está no motor/voz.py)."""
MUSICA = "divertida"             # ukulele e assobio

BLOCOS = {
    "abertura": [
        ("a1", "Ligaram para você,|e o celular|não tocou?", 0.4),
        ("a2", "E, quando você viu,|eram três|chamadas perdidas?", 0.6),
        ("a3", "Quase nunca é defeito.|É só o som|que está desligado.", 0.5),
        ("a4", "Vamos arrumar juntos,|em quatro passos,|bem devagar.", 0.7),
    ],
    "passo1": [
        ("b1", "Passo um.|Procure a engrenagem.|O nome é Configurar,|ou Configurações.", 0.7),
        ("b2", "Não está na sua tela?|Arraste o dedo|de baixo para cima.", 0.8),
        ("b3", "Achou? Toque nela,|uma vez só.", 2.1),
        ("b4", "Nessa lista,|toque em|Som e vibração.", 2.2),
    ],
    "passo2": [
        ("c1", "Passo dois.|Procure|Volume do toque.", 0.7),
        ("c2", "É o som de quando|alguém liga.", 1.2),
        ("c3", "A bolinha está|na ponta esquerda?|O celular está mudo.", 0.8),
        ("c4", "Arraste a bolinha|para a direita,|até o fim.", 2.4),
        ("c5", "Ele toca um pouquinho,|só para você ouvir.", 1.0),
        ("c6", "No Samsung,|entre antes em Volume.", 1.4),
        ("c7", "Os botões do lado|quase sempre mudam|só o som dos vídeos.", 0.9),
    ],
    "passo3": [
        ("d1", "Passo três.|Arraste o dedo|do alto da tela para baixo.", 2.7),
        ("d2", "Procure este desenho:|um círculo|com um tracinho.", 0.7),
        ("d3", "É o Não perturbe.|Aceso, ele deixa|o celular mudo.", 0.7),
        ("d4", "Está aceso?|Toque nele,|e ele apaga.", 2.2),
        ("d5", "Em alguns celulares,|o desenho é uma lua.", 0.8),
        ("d6", "E veja o aviãozinho:|com ele aceso,|nenhuma ligação chega.", 2.4),
    ],
    "passo4": [
        ("e1", "Passo quatro.|O teste:|peça para alguém|ligar para você.", 1.8),
        ("e2", "Tocou?|Que beleza!", 0.8),
        ("e3", "Não tocou?|Desligue o celular,|ligue de novo,|e tente outra vez.", 0.9),
        ("e4", "E deixe a tela|sempre para cima:|em alguns, como o Motorola,|virar para baixo|pode tirar o som.", 0.9),
    ],
    "pronto": [
        ("f1", "Vamos repetir?|Engrenagem.|Som e vibração.|Volume do toque,|para a direita.", 0.7),
        ("f2", "E, no alto da tela,|o Não perturbe|e o aviãozinho, apagados.", 1.9),
        ("f3", "Se este vídeo te ajudou,|mande para aquela pessoa|que nunca atende|a sua ligação!", 1.8),
        ("f4", "E escreva aqui embaixo:|o seu voltou a tocar?", 0.6),
        ("f5", "Um abraço,|e até o próximo!", 2.5),
    ],
}

PEDIDOS = {"comeco": ["abertura", "passo1"], "meio": ["passo2", "passo3"], "fim": ["passo4", "pronto"]}
