"""O roteiro de "A tela do celular apaga rápido demais?" (o formato está no motor/voz.py)."""
MUSICA = "aconchegante"          # violão e piano, a de cozinha e receita

BLOCOS = {
    "abertura": [
        ("a1", "A tela do seu celular|apaga rápido demais?", 0.3),
        ("a2", "Você está no meio da receita|e, de repente,|fica tudo escuro?", 0.6),
        ("a3", "Calma,|não é defeito!", 0.5),
        ("a4", "Dá para deixar essa tela acesa|por mais tempo.", 0.5),
        ("a5", "São só quatro passos,|e eu vou bem devagar.", 0.7),
    ],
    "passo1": [
        ("b1", "Passo um.|Procure este desenho,|a engrenagem.", 0.6),
        ("b2", "O nome dela é Configurar,|ou Configurações.", 0.7),
        ("b3", "Não está na sua tela?|Arraste o dedo|de baixo para cima,|e aparece tudo.", 0.8),
        ("b4", "Achou? Toque nela,|uma vez só.", 2.1),
    ],
    "passo2": [
        ("c1", "Passo dois.|Nessa lista,|procure a palavra Tela.", 0.7),
        ("c2", "Arraste o dedo para cima,|devagar,|até ela aparecer.", 0.8),
        ("c3", "Achou?|Toque em Tela.", 2.1),
        ("c4", "Se o seu é Samsung,|procure Visor.|É a mesma coisa.", 0.9),
    ],
    "passo3": [
        ("d1", "Passo três.|Toque em|Tempo limite da tela.", 2.3),
        ("d2", "É quanto tempo|a tela espera,|antes de apagar.", 0.7),
        ("d3", "No Samsung,|pode estar escrito|Duração da luz de fundo.", 0.9),
        ("d4", "Não achou?|Procure a palavra tempo,|ou a palavra suspensão.", 1.0),
    ],
    "passo4": [
        ("e1", "Passo quatro.|Agora, escolha o tempo.", 0.6),
        ("e2", "Toque em cinco minutos.", 2.1),
        ("e3", "Assim, dá para ler|a receita inteira,|com calma.", 0.5),
        ("e4", "Não precisa mais do que isso:|tela acesa gasta bateria.", 0.8),
    ],
    "pronto": [
        ("f1", "Pronto!|O celular já guardou sozinho.", 0.8),
        ("f2", "Olha a diferença:|antes, trinta segundos.|Agora, cinco minutos!", 1.6),
        ("f3", "Acabou de usar?|Aperte o botão do lado,|e a tela apaga na hora.", 0.9),
        ("f4", "Vamos repetir?|Engrenagem.|Tela.|Tempo limite da tela.|E cinco minutos.", 1.2),
        ("f5", "Se este vídeo te ajudou,|mande para quem vive|tocando na tela,|só para ela não apagar.", 0.6),
        ("f6", "E escreva aqui embaixo:|o que é mais difícil para você|no celular?", 0.6),
        ("f7", "Um abraço,|e até o próximo!", 2.5),
    ],
}

PEDIDOS = {"comeco": ["abertura", "passo1"], "meio": ["passo2", "passo3"], "fim": ["passo4", "pronto"]}
