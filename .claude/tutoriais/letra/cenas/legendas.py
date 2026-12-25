"""Os pedaços da legenda, feitos à mão: cada um cabe numa linha e acaba onde a voz respira."""
import json, os
L = {
 "a1": "A letra do seu celular|está pequena demais?",
 "a2": "Você vive afastando|o celular|para conseguir ler?",
 "a3": "Calma, isso tem jeito!",
 "a4": "Hoje eu vou te mostrar|como deixar essa letra|bem maior.",
 "a5": "São só quatro passos,|e eu vou bem devagar.",
 "a6": "Se precisar,|pode pausar o vídeo.",
 "b1": "Passo um.|No seu celular,|procure o desenho|de uma engrenagem.",
 "b2": "O nome dela é Configurar,|ou Configurações.",
 "b3": "Não achou?|Coloque o dedo|no meio da tela|e arraste para cima.",
 "b4": "Assim, aparece tudo|o que você tem|no celular.",
 "b5": "Achou a engrenagem?|Toque nela,|uma vez só.",
 "c1": "Passo dois.|Abriu uma lista, não foi?|Procure a palavra Tela.",
 "c2": "Para ver o resto da lista,|arraste o dedo para cima,|devagar.",
 "c3": "Achou?|Toque em Tela.",
 "c4": "No celular da Samsung,|está escrito Visor.|É a mesma coisa.",
 "d1": "Passo três.|Toque em|Tamanho da fonte.",
 "d2": "Fonte é só o nome|que o celular dá|para a letra.",
 "d3": "Não achou?|Procure uma linha|com a palavra fonte,|ou a palavra texto.",
 "e1": "Passo quatro.|Agora, escolha|o tamanho da letra.",
 "e2": "Toque em Grande.|Olha só a letra crescendo!",
 "e3": "Quer maior ainda?|Toque em Enorme.",
 "e4": "No seu celular aparece|uma bolinha numa linha?",
 "e5": "Então, coloque o dedo|na bolinha|e arraste para a direita.",
 "e6": "Pode mexer sem medo,|até ficar bom|para os seus olhos.",
 "f1": "Pronto!|O celular já guardou sozinho.",
 "f2": "Olha a diferença:|antes, era assim.|E agora, ficou assim!",
 "f3": "Vamos repetir?|Engrenagem.|Tela.|Tamanho da fonte.|E escolha a letra maior.",
 "f4": "Se este vídeo te ajudou,|mande para quem|também aperta os olhos|para ler.",
 "f5": "E me conte aqui embaixo:|o que mais você quer|aprender no celular?",
 "f6": "Um abraço,|e até o próximo!",
}
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import roteiro
frases = {f[0]: f[1] for b in roteiro.BLOCOS.values() for f in b}
assert set(frases) == set(L), set(frases) ^ set(L)
for k, t in L.items():
    assert t.replace("|", " ").split() == frases[k].split(), (k, t, frases[k])
json.dump(L, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "legendas.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("legendas:", sum(t.count("|") + 1 for t in L.values()), "pedaços; o maior tem", max(len(p) for t in L.values() for p in t.split("|")), "letras")
