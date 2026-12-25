"""O roteiro de "Propaganda pulando na tela do celular?" (o formato está no motor/voz.py)."""
MUSICA = "calma"

BLOCOS = {
    "abertura": [
        ("a1", "Propaganda pulando|na tela do celular?", 0.3),
        ("a2", "Você abre a foto da neta,|e vem um anúncio na frente?", 0.5),
        ("a3", "Calma,|isso tem jeito!", 0.4),
        ("a4", "São quatro passos,|bem devagar.", 0.6),
    ],
    "passo1": [
        ("b1", "Passo um.|Não toque na propaganda.", 0.6),
        ("b2", "Ela diz que você ganhou um prêmio?|Que o celular está com vírus?|É mentira.", 0.8),
        ("b3", "Não toque nem no xis:|às vezes, ele também|é de mentira.", 0.9),
        ("b4", "Saia pelo botão do meio,|embaixo na tela.", 2.2),
    ],
    "passo2": [
        ("c1", "Passo dois.|Vamos achar o culpado.", 0.5),
        ("c2", "Essa propaganda|pega carona num aplicativo|que você baixou.", 0.8),
        ("c3", "Quando ela aparecer de novo,|toque nos três risquinhos,|embaixo na tela.", 2.0),
        ("c4", "No Motorola,|é um quadradinho.", 1.2),
        ("c5", "Olhe o desenho|em cima da propaganda.|É o culpado!", 1.4),
        ("c6", "Não deu para saber?|Pense no último que você baixou:|uma lanterna, um joguinho.", 0.9),
    ],
    "passo3": [
        ("d1", "Passo três.|Tire o culpado do celular.", 0.5),
        ("d2", "Toque na engrenagem,|e depois em Apps.|No Samsung, é Aplicativos.", 2.0),
        ("d3", "Toque em Ver todos,|ache o mesmo desenho,|e toque nele.", 2.0),
        ("d4", "Agora, em Desinstalar.|É o mesmo que jogar fora.|E depois, em OK.", 2.0),
        ("d5", "Suas fotos e conversas|ficam no lugar.", 0.9),
    ],
    "passo4": [
        ("e1", "Passo quatro.|Veja se não ficou outro escondido.", 0.5),
        ("e2", "Abra a Play Store,|a loja dos aplicativos.|Toque na bolinha com a sua foto,|no alto da tela.", 2.0),
        ("e3", "Toque em Play Protect,|e depois em Verificar.", 2.2),
        ("e4", "Ele procura sozinho, de graça.|Não baixe o antivírus|que a propaganda oferece!", 1.0),
    ],
    "pronto": [
        ("f1", "Pronto!|Antes, assim.|Agora, a foto inteirinha!", 1.2),
        ("f2", "Vamos repetir?|Não toque.|Ache o culpado.|Desinstale.|E mande verificar.", 1.3),
        ("f3", "Te ajudou?|Mande para quem vive|brigando com propaganda.", 1.0),
        ("f4", "Um abraço,|e até o próximo!", 2.5),
    ],
}

PEDIDOS = {"comeco": ["abertura", "passo1"], "meio": ["passo2", "passo3"], "fim": ["passo4", "pronto"]}
