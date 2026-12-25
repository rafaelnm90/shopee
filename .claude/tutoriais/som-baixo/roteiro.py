"""O roteiro de "O som do celular está baixo demais?" (o formato está no motor/voz.py)."""
MUSICA = "calma"
RITMO, PAUSA_DENTRO = {"fim": 1.08}, .6   # o fim veio a 9,5 letras por segundo, contra 10,4 e 11,2 dos outros dois

BLOCOS = {
    "abertura": [
        ("a1", "O som do seu celular|está baixo demais?", 0.3),
        ("a2", "Você cola o celular no ouvido,|e nem assim escuta?", 0.5),
        ("a3", "Calma,|isso tem jeito!", 0.4),
        ("a4", "São quatro passos,|bem devagar.|E o primeiro|você já faz agora, comigo.", 0.6),
    ],
    "passo1": [
        ("b1", "Passo um.|Olhe do lado do celular.", 0.5),
        ("b2", "Esse botão comprido|é o do volume.|Em alguns celulares,|ele fica do outro lado.", 0.6),
        ("b3", "Com um vídeo tocando,|pode ser este aqui,|aperte a parte de cima.", 2.4),
        ("b4", "De novo.|Mais uma vez.", 1.6),
        ("b5", "Está me ouvindo melhor?", 1.5),
        ("b6", "A tela apagou?|Você apertou|o botão de ligar.|Aperte outra vez,|e ela acende.", 0.8),
    ],
    "passo2": [
        ("c1", "Passo dois.|A ligação|tem outro volume.", 0.5),
        ("c2", "É como torneira:|abrir a da cozinha|não abre a do banheiro.", 0.9),
        ("c3", "Então, no meio da ligação,|aperte o mesmo botão.", 2.2),
        ("c4", "Ainda está baixo?|Toque em Viva-voz.", 2.0),
        ("c5", "Assim, nem precisa|pôr no ouvido.", 0.8),
    ],
    "passo3": [
        ("d1", "Passo três.|O botão está quebrado?|Dá para aumentar pela tela.", 0.5),
        ("d2", "Toque na engrenagem.|Depois,|em Som e vibração.", 2.0),
        ("d3", "No Samsung,|é Sons e vibração,|e depois Volume.", 1.6),
        ("d4", "Procure Volume de mídia.|É o som|dos vídeos e dos áudios.", 0.8),
        ("d5", "Arraste a bolinha|para a direita.", 2.2),
    ],
    "passo4": [
        ("e1", "Passo quatro.|Olhe embaixo do celular.", 0.5),
        ("e2", "O som sai|por esses furinhos.|Não tampe com a mão,|nem com a capinha.", 0.8),
        ("e3", "Estão sujos?|Passe uma escova de dente seca,|bem de leve.", 1.0),
        ("e4", "Nada de água,|nem de agulha!", 0.9),
    ],
    "pronto": [
        ("f1", "Pronto!|Antes, assim.|Agora, assim!", 1.2),
        ("f2", "Vamos repetir?|O botão do lado.|Na ligação, o mesmo botão.|Volume de mídia.|E os furinhos livres.", 1.3),
        ("f3", "Te ajudou?|Mande para quem vive pedindo:|fala mais alto!", 1.0),
        ("f4", "Um abraço,|e até o próximo!", 2.5),
    ],
}

PEDIDOS = {"comeco": ["abertura", "passo1"], "meio": ["passo2", "passo3"], "fim": ["passo4", "pronto"]}
