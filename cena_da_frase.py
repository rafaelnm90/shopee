"""
A cena da frase do começo dos vídeos que o servidor edita sozinho, sem o Claude (P463 1, 24/12/2026).

Depois da capa, uns 2 segundos com a frase sozinha na tela, em letra dourada com serifa, e, atrás dela, o 1º quadro do
vídeo escondido, que se revela quando ela acaba: a luz acende, a cortina na cor do produto abre, a imagem desembaça, o
holofote acha o produto, a lâmina de luz corta a tela, a caixa de presente se abre ou, nos livros e cadernos, a capa dura vira
e, nas mochilas, bolsas e estojos, o zíper corre no tecido na cor do produto; no que é da casa, a persiana vira as lâminas e sobe ou a porta
de entrada se abre, e a câmera entra, e, no da cozinha, do banheiro ou da limpeza, os azulejos da parede viram, um a um; na roupa leve, uma
rajada leva o pano dela, com a frase bordada; no produto de festa, os fogos abrem no céu da noite, e o último mostra o vídeo; e, no que é
de praia, a frase vai escrita na areia, e a onda que a leva mostra o vídeo; no que é de moto, a viseira escura do capacete, com a estrada
da noite, sobe com a frase; no que é de escola, a frase vai escrita a giz na lousa, e o apagador a troca pelo vídeo; no que é macio ou
de dormir, a câmera entra nas nuvens do amanhecer, e a névoa se abre no vídeo; no que é da folga, os dias da semana são arrancados do
calendário, e atrás do sábado está o vídeo; no relógio, o ponteiro de um mostrador dourado dá a volta e troca a frase pelo vídeo; e, em
qualquer produto, a câmera do celular, fora de foco, acha o foco nele; no que é do banheiro, a mão limpa o vidro embaçado; no tênis, o
laço do cadarço se desfaz; no terno, o paletó se abre; no que vem na caixa, o papel de seda se afasta; no que embala, uma lâmina corta
o plástico; no que é de carro ou de moto, o farol acende numa garagem, e a luz dele vira o vídeo; e, no que é de computador, a frase é
digitada num teclado aceso, no escuro, e o Enter solta a luz que mostra o vídeo; no móvel, o lençol branco que o cobre é puxado para cima
com a frase; no que é de escola, além da lousa, a capa de um caderno vira na espiral; e, na frase de quem procurou e achou ("Achei na
Shopee...", "Como tirar..."), ela é digitada numa barra de busca, que se abre no vídeo; e, no que é de beleza, as lâmpadas de um espelho de
camarim acendem, e a câmera entra nele; no que é de piscina ou de água, uma gota cai na água, e o vídeo aparece nos anéis dela; no
calçado aberto, a palmilha dele, com a frase, bate no chão e sai andando; no ventilador, ele liga, o vento leva as letras, e a câmera
passa pela grade até o vídeo; no que guarda em gaveta, ela se abre, e o vídeo está dentro dela; no que vai na geladeira, a porta dela se
abre, e a câmera entra; no climatizador, as aletas viram, e a câmera passa por elas; e, no que corta ou cozinha, a faca raspa os legumes
da tábua, e o vídeo fica atrás dela (desenho_da_cena.CENAS). Toda abertura que o Claude cria num vídeo entra aqui também (pedidos do
Rafael, 27/12/2026 e 01/01/2027: quantas forem precisas). A música vai abafada e abre no mesmo instante, com o som da coisa. O vídeo
começa logo depois, inteiro, e a miniatura entra com ele. O padrão que o Rafael aprovou em três vídeos do Claude:
DECISOES.md, Trabalho com o Claude.

Vale nos três estilos (Normal, Zoeira e Dinâmico). Quem usa é o edicao_video, que põe a cena entre a capa e o vídeo
(videos.com_foto_e_miniatura, cena). Sem a frase, com o texto do próprio criador na tela, sem o tempo que a Shopee Vídeo
aceita ou com um 1º quadro escuro ou liso, o vídeo vai como antes, com a frase no lugar dela. O desenho sai num processo à
parte (desenho_da_cena.py). Aqui ficam a escolha da cena, a frase em partes, o som e o registro.
"""
import json
import logging
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
from collections import OrderedDict
from datetime import datetime

import db
import registro_processos
import videos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

LIGADA = True
CHAVE = "cena_da_frase"                 # as cenas dos últimos vídeos, da mais velha para a mais nova: a seguinte é outra
USADAS_GUARDADAS, DA_IA = 12, 3         # quantas ficam guardadas, e até quantas a IA dá para cada vídeo
PROCESSO = "edição do vídeo: cena da frase"
LUZ, CORTINA, EMBACADO, HOLOFOTE, CORTE, CAIXA, LIVRO = "luz", "cortina", "embacado", "holofote", "corte", "caixa", "livro"
ZIPER, PERSIANA, AZULEJO, TECIDO, FOGOS, ONDA, VISEIRA = "ziper", "persiana", "azulejo", "tecido", "fogos", "onda", "viseira"
GIZ, PORTA, NUVENS, FOLHINHA, MOSTRADOR, FOCO = "lousa", "porta", "nuvens", "folhinha", "mostrador", "foco"
VAPOR, CADARCO, PALETO, SEDA, PLASTICO, FAROL = "vapor", "cadarco", "paleto", "seda", "plastico", "farois"
TECLADO, CADERNO, LENCOL, BUSCA, CONVERSA, CAMARIM = "teclado", "caderno", "lencol", "busca", "conversa", "camarim"
AGUA, PALMILHA, VENTILADOR, GAVETA = "agua", "palmilha", "ventilador", "gaveta"
GELADEIRA = "geladeira"
CLIMATIZADOR = "climatizador"
TABUA = "tabua"
CENAS = (LUZ, CORTINA, EMBACADO, HOLOFOTE, CORTE, CAIXA, LIVRO, ZIPER, PERSIANA, AZULEJO, TECIDO, FOGOS, ONDA, VISEIRA, GIZ, PORTA, NUVENS,
         FOLHINHA, MOSTRADOR, FOCO, VAPOR, CADARCO, PALETO, SEDA, PLASTICO, FAROL, TECLADO, CADERNO, LENCOL, BUSCA, CONVERSA, CAMARIM,
         AGUA, PALMILHA, VENTILADOR, GAVETA, GELADEIRA, CLIMATIZADOR, TABUA)
NOMES = {LUZ: "a luz que acende", CORTINA: "a cortina que abre", EMBACADO: "a imagem que desembaça",
         HOLOFOTE: "o holofote", CORTE: "a lâmina de luz", CAIXA: "a caixa que se abre", LIVRO: "a capa de livro que vira",
         ZIPER: "o zíper que corre", PERSIANA: "a persiana que sobe", AZULEJO: "os azulejos que viram",
         TECIDO: "o tecido que o vento leva", FOGOS: "os fogos no céu", ONDA: "a onda na areia", VISEIRA: "a viseira que sobe",
         GIZ: "a lousa que se apaga", PORTA: "a porta que se abre", NUVENS: "as nuvens que se abrem",
         FOLHINHA: "o calendário até o sábado", MOSTRADOR: "o ponteiro do relógio que dá a volta",
         FOCO: "a câmera que acha o foco", VAPOR: "a mão que limpa o vidro", CADARCO: "o cadarço que desamarra",
         PALETO: "o paletó que se abre", SEDA: "o papel de seda da caixa", PLASTICO: "o plástico que a lâmina corta",
         FAROL: "o farol que acende", TECLADO: "a frase digitada e o Enter", CADERNO: "a capa do caderno que vira",
         LENCOL: "o lençol puxado do móvel", BUSCA: "a busca que se abre no vídeo",
         CONVERSA: "a conversa em que a resposta é o vídeo", CAMARIM: "o espelho de camarim que acende",
         AGUA: "a gota que cai na água", PALMILHA: "a palmilha que sai andando", VENTILADOR: "o ventilador que liga",
         GAVETA: "a gaveta que se abre", GELADEIRA: "a geladeira que se abre",
         CLIMATIZADOR: "o climatizador que liga", TABUA: "a tábua que a faca raspa"}
SEM_A_CENA = "sem a cena"
# De que a abertura fala, para a comparação das visualizações (01/01/2027, na dúvida do Rafael: "sempre do produto ou nem sempre?"): do
# próprio produto, do lugar onde ele é usado, da frase, ou de nenhum deles, as que servem a qualquer um.
DO_PRODUTO, DO_LUGAR, DA_FRASE, DE_QUALQUER_UM = "o próprio produto", "o lugar onde ele é usado", "a frase", "de qualquer produto"
DE_QUE_FALA = {**dict.fromkeys((LIVRO, ZIPER, TECIDO, VISEIRA, MOSTRADOR, CADARCO, PALETO, PLASTICO, FAROL, TECLADO, CADERNO, LENCOL,
                                PALMILHA, VENTILADOR, GAVETA, GELADEIRA, CLIMATIZADOR), DO_PRODUTO),
               **dict.fromkeys((PERSIANA, AZULEJO, FOGOS, ONDA, GIZ, PORTA, NUVENS, FOLHINHA, VAPOR, CAMARIM, AGUA, TABUA),
                               DO_LUGAR),
               **dict.fromkeys((BUSCA, CONVERSA), DA_FRASE),
               **dict.fromkeys((LUZ, CORTINA, EMBACADO, HOLOFOTE, CORTE, CAIXA, SEDA, FOCO), DE_QUALQUER_UM)}

# O que a IA lê para escolher, no pedido dos textos da tela (edicao_video.prompt_dos_textos, com as chaves dobradas do
# format).
NO_PROMPT = ("- \"cenas\": como a imagem se revela quando a frase do começo acaba: as que combinam com o que a frase diz e com "
             "o produto, da que mais combina para a que menos, até três, e uma só quando só ela faz sentido: \"cortina\" (uma "
             "cortina de teatro na cor do produto: roupa, calçado, bolsa, beleza, o que se exibe, e a própria cortina), "
             "\"luz\" (a luz acende: eletrônico, cozinha, o que acende, mostra ou surpreende), \"embacado\" (o vidro embaçado fica "
             "nítido: limpeza, banho, bebida, o que era confuso e fica claro), \"holofote\" (a roda de luz acha o produto no "
             "escuro: um objeto só, um detalhe, um achado), \"corte\" (uma lâmina de luz corta a tela em duas: o que corta, "
             "abre, separa ou acaba com um problema), \"foco\" (a câmera do celular, fora de foco, com os cantos do leitor em volta da "
             "frase, acha o foco no produto: um achado que ninguém conhece, o que se mostra ou se lê com o celular, câmera, tripé, placa "
             "de Pix ou de QR code, eletrônico, um detalhe que surpreende), \"caixa\" (uma caixa de presente com um lacre dourado se "
             "abre: kit, jogo, brinquedo, presente, o que chega em casa, uma surpresa), \"livro\" (uma capa dura vira e as folhas "
             "passam: só para livro, caderno, agenda, álbum ou Bíblia), \"seda\" (a caixa se abre, e o papel de seda de dentro se "
             "afasta: só para o que vem na caixa: calçado, bolsa, perfume, joia, óculos), \"cadarco\" (o laço do cadarço se desfaz: só "
             "para tênis e calçado de amarrar), \"paleto\" (um paletó na cor do produto se desabotoa e se abre: só para terno, blazer, "
             "camisa social ou gravata), \"vapor\" (a mão limpa o vidro embaçado do box: só para o que é do banheiro, do banho ou de "
             "limpar vidro), \"plastico\" (uma lâmina corta o filme plástico esticado: só para o que embala, sela ou corta o filme), "
             "\"ziper\" (o tecido na cor do produto, com um zíper dourado que corre e "
             "abre a tela: só para o que fecha com zíper: mochila, bolsa, estojo, mala, necessaire, jaqueta), \"persiana\" (uma "
             "persiana na cor do produto vira as lâminas, deixa a luz entrar e sobe: só para o que é da casa: sala, quarto, móvel, "
             "cama, tapete, decoração), \"lencol\" (o lençol branco que cobre um móvel novo é puxado para cima, e ele aparece: só para "
             "móvel e jogo de cama: cadeira, banqueta, mesa, sofá, poltrona, rack, painel de TV, cômoda, estante, sapateira, "
             "guarda-roupa, cama, cabeceira, escrivaninha, penteadeira, lençol), \"porta\" (a porta de entrada da casa, na cor do "
             "produto, se abre, e a câmera entra na imagem: "
             "só para o que é da casa ou se usa ao chegar nela: móvel, tapete, capacho, sapateira, decoração, organizador, fechadura, "
             "chinelo, pantufa, presente de casa nova), \"azulejo\" (os azulejos de uma parede viram, um a um, e formam a imagem: só "
             "para cozinha, banheiro, lavanderia, limpeza ou organização), \"tecido\" (o pano da roupa balança ao vento com a "
             "frase bordada, e uma rajada o leva: só para roupa leve: vestido, saia, blusa, camisa, pijama, saída de praia, "
             "lenço, lençol), \"fogos\" (fogos de artifício abrem no céu da noite, e o último mostra a imagem: só para festa: "
             "balão, decoração de festa ou de aniversário, Ano Novo, taça para o brinde da virada), \"onda\" (a frase vai "
             "escrita na areia da praia, e uma onda a leva e mostra a imagem: só para o que vai à praia ou à piscina: biquíni, "
             "maiô, sunga, canga, chinelo, óculos de sol, boia, guarda-sol, cadeira ou bolsa de praia, cooler, protetor solar), "
             "\"viseira\" (por dentro da viseira escura do capacete, com a estrada da noite passando, e ela sobe e mostra a imagem: "
             "só para o que é de moto: capacete, viseira, luva, jaqueta, baú, suporte de celular ou acessório para moto), \"farois\" (o "
             "farol de um carro ou de uma moto na garagem, à noite, acende, e a luz dele cresce e vira a imagem: só para o que é de carro "
             "ou de moto, e para farol, também o de bicicleta), \"lousa\" (a "
             "frase é escrita a giz na lousa da escola, e o apagador a troca pela imagem: só para o que é de escola ou de papelaria: "
             "caderno, estojo, lápis, caneta, mochila escolar, lancheira, livro didático, brinquedo de aprender), \"caderno\" (a frase "
             "vai na capa de um caderno de espiral, na cor do produto, e ela vira e mostra a imagem: também só para o que é de escola "
             "ou de papelaria), \"nuvens\" (a "
             "câmera entra nas nuvens do amanhecer, e a névoa se abre na imagem: só para o que é macio como uma nuvem ou de dormir: "
             "travesseiro, manta, cobertor, edredom, colchão, pantufa, chinelo nuvem, naninha, berço e enxoval de bebê), "
             "\"folhinha\" (os dias da semana são arrancados de um calendário, um a um, e atrás do sábado está a imagem: só para o que é "
             "da folga e do fim de semana: chinelo, bermuda, cooler, churrasqueira e o que é de churrasco, rede de descanso, cadeira de "
             "praia, pescaria, camping, baralho e jogo de tabuleiro), \"camarim\" (as lâmpadas de um espelho de camarim acendem uma a uma, e a "
             "câmera entra nele: só para o que é de beleza: maquiagem, pele, cabelo, unha, perfume, e para espelho e penteadeira), "
             "\"agua\" (a água vista de cima, com a frase boiando, e uma gota que cai e mostra a imagem nos anéis dela: só para o que é de "
             "piscina ou leva água: piscina, boia, torneira, filtro, bebedouro, garrafa de água, aquário, mangueira, regador), \"palmilha\" (a "
             "palmilha do calçado, vista de cima, na cor dele, com a frase, bate no chão e sai andando: só para calçado aberto e baixo: "
             "chinelo, slide, papete, rasteirinha, tamanco, sandália sem salto), \"ventilador\" (um ventilador na cor do produto liga, o "
             "vento leva as letras da frase, uma a uma, e a câmera passa pela grade: só para ventilador e circulador de ar), \"gaveta\" (a "
             "gaveta de madeira com a frase na frente se abre, e o vídeo está dentro dela: só para o que vai numa gaveta ou tem gavetas, como "
             "organizador de gaveta, colmeia, porta-talher, gaveteiro e cômoda), \"geladeira\" (a porta de uma geladeira antiga, na cor do "
             "produto, com a frase nela, se abre, a luz acende, e o vídeo está lá dentro: só para o que vai na geladeira, como pote, marmita, "
             "garrafa de água, jarra, forma de gelo e organizador de geladeira), \"climatizador\" (as aletas da frente de um climatizador, com a "
             "frase nelas, viram uma a uma, o vento sai, e a câmera passa por elas até a imagem: só para climatizador e ar-condicionado), "
             "\"tabua\" (a frase vai numa tábua de corte com legumes em volta, e a faca a raspa e mostra a imagem: só para o que corta, pica ou "
             "cozinha: faca, tábua, fatiador, ralador, processador, liquidificador, panela, air fryer), "
             "\"mostrador\" (a frase vai no meio de um mostrador de relógio "
             "dourado, e o ponteiro dá uma volta e mostra a imagem: só para relógio, smartwatch, despertador ou cronômetro) ou "
             "\"teclado\" (no escuro, a frase é digitada num teclado com luz, letra por letra, e o Enter acende a imagem: só para o que é "
             "de computador: teclado, mouse, headset, notebook e o que é dele, mesa, cadeira e acessório gamer);\n"
             "- \"produto_em\": onde está o centro do produto no 1º quadro do vídeo: {{\"x\": de 0 a 100, \"y\": de 0 a 100}} "
             "(x: 0 é a esquerda; y: 0 é o alto), ou null se ele não aparece nesse quadro;\n"
             "- \"tira\": só no calçado aberto, como é a tira dele vista de cima: \"dedo\" (em V, presa entre os dedos), \"faixa\" (uma "
             "faixa larga só, como no chinelo slide) ou \"outra\" (várias tiras, cruzadas ou de outro jeito); nos outros produtos, null;\n")
# O que tem capa e folhas: só nele a capa dura vira (LIVRO), escolhida pela IA ou pelas palavras.
_DE_FOLHEAR = r"\b(?:livros?|livrinhos?|livret\w+|cadernos?|caderninhos?|cadernetas?|agendas?|planners?|fichários?|bíblias?|gibis?|" \
              r"mangás?|álbum|álbuns)\b"
# O que fecha com zíper: só nele o tecido se abre (ZIPER).
_DE_ZIPER = r"\b(?:mochil(?:a|as|inha|ão)|bolsas?(?! de (?:água|gelo))|estojos?|(?<!porta-)malas?|maletas?|n[eé]cessaires?|pochetes?|" \
            r"lancheiras?|jaquetas?|corta-?vento|barracas?|z[ií]per)\b"
# A roupa leve, que o vento leva: só nela, e no lençol, o tecido voa (TECIDO). O lenço umedecido e o de papel não são pano.
_DE_VESTIR_LEVE = r"\b(?:vestid(?:o|os|inho|inhos|ão)|saias?|saída de praia|cangas?|blus(?:a|as|inha|inhas)|" \
                  r"camis(?:a|as|eta|etas|ola|olas|ão|ões)|regatas?|cropped|(?:k|qu)imonos?|pijamas?|robes?|túnicas?|pantalonas?|" \
                  r"macaquinhos?|linho|voil|echarpes?|xales?|pashminas?|" \
                  r"len[çc]os?(?! (?:umedecid|de papel|demaquil|removedor)))\b"
_DE_TECIDO_LEVE = _DE_VESTIR_LEVE + r"|\blen[çc](?:ol|óis)\b"
# O que é de festa: só nele os fogos abrem (FOGOS). A manga balão é roupa, e o "presente de aniversário" no nome de uma caneca não faz
# dela um produto de festa. O que vai à mesa da virada, só em dezembro, até o Ano Novo.
_DE_FESTA = r"\b(?:bexigas?|(?<!manga )(?<!mangas )(?<!saia )(?<!cal[çc]a )(?<!blusa )(?<!short )(?<!cortina )bal(?:ão|ões)|confetes?|" \
            r"serpentinas?|r[eé]veillon|ano[- ]novo|(?<!presente )(?<!presente de )(?<!presente para )(?<!presentes )anivers[áa]rios?|" \
            r"kit festas?|(?:decora[çc][ãa]o|painel|enfeites?) (?:de |para |da |pra )?festas?)\b"
_DA_VIRADA = r"\b(?:taças?|espumantes?|champanhes?|champagnes?|balde de gelo|roupa branca)\b"
DIA_DA_VIRADA = 10                      # de dezembro em diante
# O que vai à praia ou à piscina: só nele a onda passa (ONDA). A pantufa fica em casa; a boia da caixa d'água, o cooler do computador, a
# prancha de cabelo e o que limpa a piscina não são de praia.
_DE_PRAIA = r"\b(?:praias?|biqu[ií]nis?|mai[oôó]s?|sungas?|cangas?|chinel(?:o|os|inho|inhos|ão)|" \
            r"[óo]culos (?:de |para |pra )?(?:sol|praia)|guarda[- ]?s[oó](?:l|is)|ombrelones?|bronzeador\w*|" \
            r"(?:protetor|filtro|óleo|loção) (?:solar|bronzeador\w*)|chap[ée]us? (?:de )?(?:palha|sol)|" \
            r"(?<!torneira )(?<!torneira de )(?<!chave )(?<!chave de )(?<!registro )b[oó]ias?(?! (?:de |da |para |pra |a )?(?:caixa|" \
            r"n[ií]vel|el[ée]trica|torneira|descarga|reservat|água|aqu[aá]rio))|" \
            r"caixas? t[ée]rmicas?|coolers? (?:t[ée]rmic\w+|(?:de |para |pra )?(?:cervejas?|bebidas?|latas?|latinhas?))|" \
            r"pranchas? (?:de |para |pra )?(?:surfe?|bodyboard|stand)|bodyboard|snorkel|m[áa]scaras? de mergulho|" \
            r"piscinas?(?! (?:de )?(?:bolinhas?|bolas?)))\b"
_NAO_E_DE_PRAIA = r"\b(?:pantufas?|pel[uú]cias?|felpud\w+|plush|inverno|(?:de|para|pra) (?:quarto|dormir)|cloro|algicida|limpa\w*|" \
                  r"limpeza|aspirador\w*|peneiras?|(?:bombas?|filtros?) (?:de |para |pra )?(?:piscinas?|água)|escovas?|" \
                  r"quadros? decorativ\w+)\b"
# O que é de moto: só nele a viseira do capacete sobe (VISEIRA). A viseira sozinha é também um boné, o capacete de obra e o de bicicleta não
# têm a escura, e a moto de brinquedo, a do nome do celular e a serra não são de quem anda de moto.
_DE_MOTO = r"\b(?:capacetes?|viseiras? (?:fum[êe]|cristal|(?:(?:de |do |para |pra |p/ ?)?(?:o )?(?:capacete|moto)))|" \
           r"motos?(?! ?(?:[gxz]\d*|e\d+|edge|one|serras?)\b)|motociclet\w+|motociclis\w+|motoqueir\w+|motoboys?|intercomunicador\w*)\b"
_NAO_E_DE_MOTO = r"\b(?:obras?|epis?|eletricistas?|pedreiros?|constru[çc][ãa]o|bikes?|bicicletas?|ciclis\w+|patins|patinetes?|skates?|" \
                 r"capilar|cabelos?|brinquedos?|miniaturas?|fric[çc][ãa]o|pel[uú]cias?|motorola|pel[ií]culas?|capinhas?|hot wheels)\b"
# O que é de escola: só nele a frase vai na lousa (GIZ) ou na capa do caderno (CADERNO). A caneta de tatuagem, a de tela e o lápis de olho
# não são de papelaria.
_DE_ESCOLA = r"\b(?:escolar(?:es)?|escolas?|volta [àa]s aulas|papelaria|cadern\w+|fich[áa]rios?|lapiseiras?|apontador(?:es)?|canetinhas?|" \
             r"hidrocor|marca[- ]?textos?|lancheiras?|giz(?: de cera)?|lousas?|quadros? negros?|did[áa]tic\w+|alfabetiza\w+|tabuada|" \
             r"caligrafia|post[- ]?its?|planners?|" \
             r"l[áa]pis(?! (?:de |para |pra )?(?:olhos?|boca|l[áa]bios|sobrancelhas?|labial|delineador))|" \
             r"canetas?(?! (?:de |para |pra )?(?:tatuagem|toque|touch|delineador\w*|sobrancelhas?|c[íi]lios|laser|espi[ãa]|tira))|" \
             r"estojos?(?= (?:escolar|de (?:l[áa]pis|canetas?)|box|duplo|triplo|100)))\b"
_E_O_CADERNO = r"\b(?:cadernos?|fich[áa]rios?)\b"
_NAO_E_DE_ESCOLA = r"\b(?:tatuagem|maquiagem|delineador\w*|sobrancelhas?|c[íi]lios|stylus|tablets?|ipad|celular|galaxy|iphone|uniforme)\b"
# O que é macio como uma nuvem ou de dormir: só nele a câmera entra nas nuvens (NUVENS). A manta térmica e a asfáltica, a câmera que grava
# na nuvem, a escova de cerdas macias, o berço de carregar o celular e o colchão da piscina não são.
_NO_NOME = r"\bnuve(?:m|ns)\b"
_DE_NUVEM = _NO_NOME + r"|\b(?:travesseir\w+|fronhas?|mantas?|mantinhas?|cobertor(?:es)?|edredo[mn]s?|cobre[- ]?leitos?|" \
            r"colch(?:ão|ões)|pantufas?|naninhas?|ber[çc]os?|enxova(?:l|is)|cueiros?|ninhos? (?:de |para |pra )?(?:beb[êe]|redutor)|" \
            r"m[óo]biles? (?:de |para |pra )?(?:beb[êe]|ber[çc]o|musical|infantil)|m[áa]scaras? (?:de |para |pra )?dormir|soninho)\b"
_NAO_E_DE_NUVEM = r"\b(?:mantas? (?:de )?(?:t[ée]rmicas?|asf[áa]ltic\w+|l[íi]quidas?|bidim|magn[ée]tic\w+|ac[úu]stic\w+|alum[ií]n\w+|" \
                  r"emerg[êe]ncia)|c[âa]meras?|wi-?fi|armazena\w+|grava\w+|backup|escovas?|celular|carregador\w*|massageador\w*|" \
                  r"piscinas?|praias?)\b"
# O que o nome do anúncio diz antes do produto: o "Kit 2", o "Conjunto", o "Nova".
_ATE_O_PRODUTO = r"^\W*(?:(?:kits?|conjuntos?|jogos?|par(?:es)?|nov[oa]s?|lind[oa]s?|mini|promo[çc][ãa]o|oferta|de|com|c/|x|un(?:idades?)?|" \
                 r"pe[çc]as?|\d+)\W+)*"
# O que vai numa gaveta ou tem gavetas: nele, a da frase se abre, e o vídeo está dentro (GAVETA). O puxador, o trilho, a trava e o adesivo
# são coisas da gaveta, e não o que se guarda nela; a da geladeira é outra; e a bolsa de viagem só diz onde se guarda.
_DE_GAVETA = r"\b(?:gavet(?:a|as|eiros?)|c[ôo]modas?|criados?[- ]?mudos?|mesas? de cabeceira|porta[- ]?talher(?:es)?|colm[eé]ias? organizadoras?|" \
             r"organizador\w* (?:\w+ ){0,3}(?:guarda[- ]?roupas?|closets?|meias|calcinhas?|cuecas?|suti[ãa]s?|jeans|talher(?:es)?))\b"
_E_A_GAVETA = _ATE_O_PRODUTO + r"(?:gaveteiros?|c[ôo]modas?|criados?[- ]?mudos?|mesas? de cabeceira)\b"
_NAO_E_DE_GAVETA = r"\b(?:puxador\w*|trilhos?|corredi[çc]as?|travas?|fechaduras?|dobradi[çc]as?|adesiv[oa]s?|pap(?:el|éis)|geladeiras?|" \
                   r"freezers?|marmitas?|ferramentas?|trocador\w*|necessaires?|malas?|viagens?|viagem)\b"
# O que vai na geladeira, e ela mesma: nele, a porta dela se abre, e o vídeo está lá dentro (GELADEIRA). A bolsa e a mochila térmicas têm o
# zíper, a garrafa de café é quente, o "refrigerador de ar" é um climatizador, a caixa térmica vai à praia, o abridor e o suporte só falam da
# garrafa, e a peça e o puxador são da geladeira, mas ninguém os guarda nela.
_DE_GELADEIRA = r"\b(?:geladeiras?|frigobar(?:es)?|refrigerador(?:es)?|freezers?|congelador(?:es)?|marmitas?|vasilhas?|" \
                r"potes? (?:\w+ ){0,2}(?:herm[ée]tic\w*|organizador\w*|alimentos?|mantimentos?|comida|tampas?|vidro)|" \
                r"(?:kits?|conjuntos?|jogos?|\d+) (?:\w+ ){0,2}potes?|garraf(?:a|as|ão|ões)|squeezes?|jarras?|formas? (?:de |para )?gelo|" \
                r"porta[- ]?(?:ovos|frios|latas)|copos? t[ée]rmicos?)\b"
_E_A_GELADEIRA = _ATE_O_PRODUTO + r"(?:geladeiras?|frigobar(?:es)?|refrigerador(?:es)?|freezers?)\b"
_NAO_E_DE_GELADEIRA = r"\b(?:bolsas?|mochilas?|lancheiras?|sacolas?|caixas? t[ée]rmicas?|coolers?|climatizador\w*|umidificador\w*|" \
                      r"ventilador\w*|abridor\w*|suportes?|escovas?|(?:de |para |pra )caf[ée]|cafeteiras?|chaleiras?|vinhos?|perfumes?|" \
                      r"mamadeiras?|puxador\w*|borrachas?|adesiv[oa]s?|[íi]m[ãa]s?|capas?|pezinhos?|rodinhas?|base|term[ôo]metros?|lâmpadas?|" \
                      r"cosm[ée]ticos?|tempero\w*|tintas?|potes? (?:de |para )?(?:planta|ra[çc][ãa]o|creme))\b"
# O que corta, pica e cozinha: nele, a faca raspa os legumes da tábua, e o vídeo está embaixo (TABUA). A tábua de passar, a faca de mato, o
# ralador de pé, o processador do computador e o mixer de som são outra coisa.
_A_DE_CORTE = r"(?:t[áa]buas? (?:\w+ )?(?:de |para |pra )?(?:corte|cortar|carnes?|cozinha|legumes|bambu|frios|churrasco)|facas?|cutelos?)\b"
_E_A_TABUA = _ATE_O_PRODUTO + _A_DE_CORTE
_DE_COZINHAR = r"\b(?:" + _A_DE_CORTE + r"|(?:fatiador|ralador|descascador|espremedor|picador|triturador)(?:es)?\b|mandolin\w*|" \
               r"(?:cortador|moedor)(?:es)? (?:\w+ )?(?:de |para )?(?:legumes?|verduras?|frutas?|batatas?|alhos?|cebolas?|carnes?|pizzas?)\b|" \
               r"processador(?:es)? (?:\w+ ){0,2}(?:alimentos?|alhos?|legumes?|el[ée]tricos?|manua(?:l|is))\b|liquidificador(?:es)?\b|" \
               r"mixers?\b|batedeiras?\b|air ?fryers?\b|fritadeiras?\b|panelas?\b|frigideiras?\b|ca[çc]arolas?\b|assadeiras?\b|" \
               r"pipoqueiras?\b|sandu[ií]cheiras?\b|centr[íi]fugas? (?:de |para )?saladas?\b)"
_NAO_E_DE_COZINHAR = r"\b(?:passar|t[áa]tic[ao]s?|militar(?:es)?|ca[çc]a|pescas?|sobreviv\w+|canivetes?|camping|intel|amd|ryzen|gamer|placas?|" \
                     r"papel|estiletes?|gavetas?|faqueiros?|dj|[áa]udio|som|maquiagem|cut[íi]culas?|unhas?|p[ée]s?|calos?|cabelos?|isopor|" \
                     r"gramas?|massinha|livros?|receitas?|adesiv[oa]s?|suportes?|brinquedos?)\b"
# O que é de piscina, com os azulejos dela no fundo da água (AGUA): ela, o que boia nela, o que a limpa e o que se usa para nadar. A de
# bolinhas não tem água; e, no nome do guarda-sol, da caixa térmica e da cadeira ("praia, piscina e camping"), ela é só um lugar.
_A_PISCINA = r"piscinas?(?! (?:de )?(?:bolinhas?|bolas?))\b"
_E_DE_PISCINA = _ATE_O_PRODUTO + r"(?:" + _A_PISCINA + r"|b[oó]ias?(?! (?:de |para |d['’´])?(?:caixa|n[íi]vel))\b|" \
                r"coletes? (?:de nata|infl|salva|flut)|splash\b)"
_DE_PISCINA = r"\b(?:" + _A_PISCINA + r"|nata[çc][ãa]o|nadadeiras?|snorkel|algicida)"
_NAO_E_DE_PISCINA = r"\b(?:guarda-?\s?s[oó](?:l|is)|ombrelon\w+|sombr\w+|caixas? t[ée]rmicas?|coolers?|cadeiras?|mesas?|cangas?|" \
                    r"sa[íi]das? (?:de )?(?:praia|banho)|short\w*|chap[ée]us?|bolsas?|toalhas?|tendas?|barracas?|churrasqueiras?|" \
                    r"rel[óo]gios?|smartwatch\w*|caixas? de som|[óo]culos de sol|protetor(?:es)?|bronzeador\w*)\b"
# O que leva água, vista limpa, sem os azulejos. O que é de outra bebida (o que também diz água é), o que guarda, abre ou seca a garrafa,
# a mochila que a traz no kit, o gabinete aquário e o purificador de ar não são.
_DE_AGUA = r"\b(?:torneiras?|filtros? (?:de |para |pra )?(?:água|torneiras?|barro)|purificador(?:es)?(?! de ar)|bebedouros?|" \
           r"garraf(?:a|as|inha|inhas|ão|ões)|squeezes?|canti(?:l|s)|aqu[áa]rios?|mangueiras?(?! (?:de |para )?(?:g[áa]s|ar\b|led))|" \
           r"regador(?:es)?|irrigador(?:es)?|bombas? (?:de |d['’´])[áa]gua|chuveir\w+|duchas?|jarras?|" \
           r"lavadoras? (?:de )?(?:alta )?press[ãa]o|lava[- ]?jatos?|arejador(?:es)?|moringas?)\b"
_OUTRA_BEBIDA = r"\b(?:vinhos?|cervejas?|azeites?|caf[ée]s?|leite|licor(?:es)?|whisky|gin|cacha[çc]a)\b"
_NAO_E_DE_AGUA = r"\b(?:abridor(?:es)?|saca[- ]?rolhas?|porta[- ]?garrafas?|adegas?|perfumes?|combust[íi]ve(?:l|is)|gasolina|" \
                 r"escorredor\w*|secador\w*|escovas?|rolhas?|expositor\w*|organizador\w*|suportes?|quadros?|adesivos?|climatizador\w*|" \
                 r"ventilador\w*|rel[óo]gios?|caixas? de som|automotiv\w+|carros?|mochil\w+|lancheiras?|estojos?|gabinetes?|gamer)\b"
# O calçado aberto e baixo, em que a palmilha fica à vista: só nele ela bate no chão e sai andando (PALMILHA). A pantufa e o babuche são
# fechados, a sandália de salto é outro desenho, e o que enfeita, guarda ou conserta o chinelo não é ele.
_DE_CALCADO_ABERTO = r"\b(?:chinel(?:o|os|inho|inhos|ão|ões)|slides?|papetes?|sand[áa]lias?|rasteir(?:as?|inhas?)|tamancos?|havaianas?)\b"
_NAO_E_CALCADO_ABERTO = r"\b(?:pantufas?|babuches?|clogs?|pel[uú]cias?|felpud\w+|plush|saltos?(?! baixo)|anabelas?|meia[- ]pata|" \
                        r"chaveiros?|enfeites?|pingentes?|strass|adesivos?|moldes?|projetor(?:es)?|tiras? (?:para|pra)|" \
                        r"correias? (?:para|pra)|bonecas?|cachorros?|pets?)\b"
_E_A_PALMILHA = _ATE_O_PRODUTO + r"palmilhas?\b"
_DE_DEDO = r"\b(?:(?<!separador de )dedos?|havaianas?|flip[- ]?flops?)\b"
# A tira do calçado aberto, que a IA diz pelo vídeo (NO_PROMPT): em V, entre os dedos, e uma faixa larga têm desenho; a de outro jeito, não.
TIRA_DE_DEDO, TIRA_LARGA, OUTRA_TIRA = "dedo", "faixa", "outra"
# O que refresca o ar por aletas, sem pás à vista: só nele as da frente viram (CLIMATIZADOR). O miniventilador de mesa com umidificador ou
# água também é uma caixa assim; a bomba, a placa, o filtro e a capa são peças dele, e o do carro e o do caminhão são outro desenho.
_O_CLIMATIZADOR = r"(?:climatizador(?:es)?|ar(?:es)?[- ]condicionados?|(?:resfriador|refrigerador)(?:es)? (?:de |do )?ar)\b"
_E_O_CLIMATIZADOR = _ATE_O_PRODUTO + r"(?:(?:grande|aparelho|ventilador(?:es|zinhos?)?|umidificador(?:es)?|port[áa]til)\W+){0,2}" \
                    + _O_CLIMATIZADOR
_DE_MESA_COM_AGUA = _ATE_O_PRODUTO + r"ventilador(?=.*\b(?:umidificador|reservat[óo]rio))(?=.*\b(?:usb|led|mesa|escrit[óo]rio))"
_NAO_E_O_CLIMATIZADOR = r"\b(?:automotiv\w+|ve[íi]cul\w+|carros?|caminh\w+|instala[çc][ãa]o|limpa\w*|higieniza\w*|" \
                        r"(?:capas?|filtros?|bombas?|suportes?|controles?|placas?|colm[eé]ias?|motor(?:es)?|pe[çc]as?|grades?) " \
                        r"(?:\w+ ){0,3}(?:de |do |para |pra |p/ ?)(?:o |seu )?(?:climatizador\w*|ar[- ]condicionado))\b"
# O que faz vento com pás atrás de uma grade: só nele o ventilador liga e leva as letras (VENTILADOR). O de teto não tem grade, o que só
# vem "com ventilador" (o lampião, o boné) é outra coisa, o do computador é peça dele, e a hélice, a capa ou o suporte do ventilador
# também não são ele.
_O_VENTILADOR = r"(?:ventilador(?:es|zinhos?)?|circulador(?:es)? (?:de )?ar)\b"
_E_O_VENTILADOR = _ATE_O_PRODUTO + _O_VENTILADOR
_DE_VENTO = r"\b" + _O_VENTILADOR
_NAO_E_DE_VENTO = r"\b(?:teto|climatizador\w*|umidificador\w*|coolers?|gabinetes?|processador\w*|placas? de v[íi]deo|" \
                  r"com (?:um |mini )*ventilador\w*|" \
                  r"(?:h[ée]lices?|p[áa]s?|capas?|grades?|motor(?:es)?|suportes?|protetor(?:es)?|pe[çc]as?|controles?|chaves?|bases?|telas?|" \
                  r"capacitor(?:es)?) (?:\w+ ){0,3}(?:de |do |para |pra |p/ ?)(?:o |seu |mini )*ventilador\w*)\b"
# O que é da folga, do fim de semana: só nele os dias da semana são arrancados do calendário (FOLHINHA). O chinelo de banho e o de hospital,
# a bermuda de treino e a de compressão, o cooler do computador, a calça pescador e a isca de barata não são.
_DE_FOLGA = r"\b(?:chinel(?:o|os|ão)|bermudas?|coolers?|caixas? t[ée]rmicas?|churrasc\w+|churrasqueir\w+|espet(?:o|os|inho|inhos)|" \
            r"grelhas?|redes? (?:de |para |pra )?(?:descanso|dormir|balan[çc]o|varanda|camping)|cadeiras? (?:de |para |pra )?" \
            r"(?:praia|pesca|camping|balan[çc]o)|camping|barracas? (?:de |para |pra )?praia|pesca(?:ria)?|molinetes?|carretilhas?|" \
            r"iscas?|baralhos?|domin[óo]s?|jogos? de (?:tabuleiro|cartas)|bolas? de (?:futebol|futsal|v[ôo]lei|futev[ôo]lei))\b"
_NAO_E_DE_FOLGA = r"\b(?:banho|banheiro|quarto|hospital\w*|enferm\w+|ortop[ée]dic\w+|treino|academia|compress[ãa]o|ciclis\w+|" \
                  r"modelador\w*|cir[úu]rgic\w+|p[óo]s[- ]?(?:parto|operat\w+)|social|alfaiataria|notebook|pc|gamer|cpu|" \
                  r"processador\w*|gabinete|placas?|celular|iphone|ps[45]|xbox|console|ventoinha|marmitas?|delivery|entregas?|" \
                  r"baratas?|formigas?|ratos?|insetos?|moscas?|cupi(?:m|ns)|beb[êe]s?|infantil)\b"
# O relógio, o smartwatch e o despertador: só neles o ponteiro do mostrador dá a volta (MOSTRADOR), e ele vem antes das outras. O relógio
# de luz, o comparador da oficina, o carregador, a película e a caixa de guardar não são o relógio.
_DE_RELOGIO = r"\b(?:rel[óo]gios?|smart[- ]?watch\w*|despertador(?:es)?|cron[ôo]metros?|timers? (?:de |para |pra )?cozinha)\b"
_NAO_E_RELOGIO = r"\b(?:comparador\w*|rel[óo]gios? (?:medidor\w* )?(?:de |da )?(?:luz|água|energia|gás|pressão)|medidor\w*|brinquedos?|" \
                 r"carregador\w*|cabos?|pel[ií]culas?|capinhas?|cases?|capas?|suportes?|expositor\w*|baterias?|pilhas?|" \
                 r"(?:caixas?|porta|estojos?)[- ](?:(?:de|para|pra|p/) )?rel[óo]gios?|organizador\w* (?:\w+ ){0,4}rel[óo]gios?)\b"
# O que é do banheiro, do banho e do vidro: só nele a mão limpa o vapor (VAPOR). A joia com banho de ouro, a toalha de mesa, a de praia e o
# retrovisor não são, e o espelho, só o do banheiro.
_DE_BANHEIRO = r"\b(?:banheir(?:o|os|a|as)|chuveir\w+|duchas?|banho|roup(?:ão|ões)|saboneteiras?|sabonetes?|shampoos?|xampus?|" \
               r"condicionador(?:es)?|toalh(?:a|as|eiro|eiros|inha|inhas)|porta[- ](?:escovas?|papel higi[êe]nico)|desemba[çc]\w+|" \
               r"limpa[- ]?vidros?|rod(?:o|os|inho|inhos)|umidificador(?:es)?|sauna|privadas?|vasos? sanit[áa]rios?|" \
               r"box (?:de |do |para |pra )?(?:banheiro|vidro))\b"
_NAO_E_DE_BANHEIRO = r"\b(?:mesa|praia|piscina|banho[- ]maria|banho de (?:ouro|prata|r[óo]dio|loja|lua|sol)|(?:em|com|no|de) ouro|" \
                     r"retrovisor(?:es)?|carros?|automotiv\w+|motos?|cachorros?|gatos?|pets?|camarim|salas?|quartos?|decorativ\w+|" \
                     r"m[ãa]e d'água|livros?)\b"
# O que é de beleza (maquiagem, pele, cabelo, unha, perfume), a penteadeira e o próprio espelho: só nele as lâmpadas do camarim acendem
# (CAMARIM), e no espelho ele vem antes de todas. A base da mesa, o pó de café, a paleta de pintura, a máscara de solda, o esmalte dos
# dentes, a escova da louça e o espelho do carro, o do banheiro e o da tomada não são. O que é de banho (sabonete, shampoo) segue no box.
_DE_BELEZA = r"\b(?:maquiage(?:m|ns)|make(?: ?up)?|bat(?:om|ons)|gloss|lip (?:oil|tint|balm|gloss)|r[íi]me(?:l|is)|delineador(?:es)?|" \
             r"m[áa]scaras? (?:de |para |pra )?(?:c[íi]lios|cabelos?|capila(?:r|res)|facia(?:l|is)|faciais)|blush(?:es)?|c[íi]lios|" \
             r"corretivos?(?! (?:escolar(?:es)?|em fita|de (?:papel|texto|postura|caneta)))|esfoliantes?|sobrancelhas?|" \
             r"iluminador(?:es)? (?:facia(?:l|is)|corpora(?:l|is)|l[íi]quidos?|de maquiagem)|primer(?:s)?(?: facia(?:l|is))?|" \
             r"paletas? (?:de )?(?:sombras?|maquiagem|contornos?|blush)|sombras? (?:para |de )?(?:os )?olhos|" \
             r"base (?:l[íi]quida|matte|facial|de maquiagem|cover\w*|stick|mousse|cushion)|p[óo] (?:compacto|facial|solto|banana|" \
             r"transl[úu]cido|matte)|demaquilante|skin ?care|s[ée]rum|hidratantes?|protetor(?:es)? sola(?:r|res)|[áa]gua micelar|" \
             r"cremes? (?:facia(?:l|is)|corpora(?:l|is)|anti\w*|clareador(?:es)?|(?:de |para |pra )(?:as )?(?:m[ãa]os|p[ée]s|rosto|pele|" \
             r"cabelos?|pentear))|esmaltes?|unhas?|chapinhas?|babyliss|perfumes?|leave[- ]in|[óo]leos? (?:capila(?:r|res)|facia(?:l|is)|" \
             r"corpora(?:l|is))|(?:pranchas?|escovas?) (?:alisador\w*|secador\w*|modelador\w*|rotativ\w+|(?:de |para |pra )cabelos?)|" \
             r"secador(?:es)? (?:de |para |pra )cabelos?|modelador(?:es)? (?:de |para |pra )(?:cachos?|cabelos?)|penteadeiras?|" \
             r"mega ?hair|perucas?|(?:apliques?|mechas?|[óo]leos?) (?:de |para |pra )?cabelos?|[óo]leos? reparador(?:es)?|" \
             r"cabelos? (?:cachead\w+|humanos?|org[âa]nic\w+|sint[ée]tic\w+))\b"
_NAO_E_DE_BELEZA = r"\b(?:pets?|cachorros?|gatos?|pel[uú]cias?|carros?|motos?|automotiv\w+|soldas?|dentes?|denta(?:l|is)|unha de gato|" \
                   r"(?:tinta|pistola|compressor|esp[áa]tula)s?|esmaltes? sint[ée]tic\w+|caf[ée]|roupas?|sof[áa]s?|parede|piso|ambientes?|" \
                   r"joias?|bijuterias?|formigas?|baratas?)\b"
_E_O_ESPELHO = r"\b(?:espelhos?|penteadeiras?)\b"
_NAO_E_O_ESPELHO = r"\b(?:retrovisor(?:es)?|carros?|automotiv\w+|motos?|bikes?|bicicletas?|(?<!quarto )(?<!sala )banheir\w+|tomadas?|" \
                   r"interruptor(?:es)?|4x[24]|odontol[óo]gic\w+|denta(?:l|is)|adesivos?|d'água|limpa\w*|desemba[çc]\w+|suportes?|rack|" \
                   r"pel[ií]culas?|guarda-?\s?roupas?|arm[áa]rios?|quadros?|porta|joias?|capinhas?|cases?|bolsas?)\b"
# O calçado de amarrar: só nele o laço se desfaz (CADARCO). O tênis sem cadarço só com a frase que fala disso, e o que é do esporte ou
# para guardar, limpar e calçar o tênis não é o tênis.
_DE_AMARRAR = r"\b(?:t[êe]nis|sapat[êe]nis|chuteiras?|coturnos?|cadar[çc]os?|sapatos? oxford)\b"
_SEM_CADARCO = r"\b(?:sem cadar[çc]o|slip[- ]?on|calce f[áa]cil|velcro|el[áa]stico)\b"
_NAO_E_DE_AMARRAR = r"\b(?:mesa|raquetes?|bolas? de|meias?|palmilhas?|sapateiras?|organizador\w*|limpa\w*|lava\w*|escovas?|porta|" \
                    r"suportes?|desodorante|expositor\w*|cal[çc]adeira|secador\w*|caixas?|sacos?|protetor\w*|saias?|shorts?|chaveiros?)\b"
_FALA_DE_AMARRAR = r"\b(?:amarr\w+|desamarr\w+|cadar[çc]os?)\b"
# O terno e o que vai com ele: só nele o paletó se abre (PALETO).
_DE_TERNO = r"\b(?:ternos?|palet[óo]s?|blazers?|smokings?|gravatas?|camisas? socia(?:l|is)|coletes? socia(?:l|is))\b"
_NAO_E_DE_TERNO = r"\b(?:capas? (?:de |para |pra |p/ ?)|cabides?|porta|fantasias?|bod(?:y|ies)|pets?|cachorros?|organizador\w*)\b"
# O que vem na caixa com o papel: calçado, bolsa, perfume, joia, óculos (SEDA). A bolsa de água quente e o que guarda ou limpa isso não vêm.
_DE_CAIXA_COM_PAPEL = r"\b(?:t[êe]nis|sapat(?:o|os|ilha|ilhas|[êe]nis)|sand[áa]lias?|tamancos?|scarpins?|mocassi(?:m|ns)|" \
                      r"bot(?:a|as|inha|inhas|ina|inas)|rasteirinhas?|chuteiras?|coturnos?|bols(?:a|as|inha|inhas)|carteiras?|perfumes?|" \
                      r"colar(?:es)?|brincos?|pulseiras?|an(?:el|éis|eis)|(?:semi)?joias?|alian[çc]as?|[óo]culos)\b"
_NAO_VEM_NA_CAIXA = r"\b(?:mesa|raquetes?|t[ée]rmicas?|(?:de|para) (?:água|gelo|gelos|compras|feira|obra)|sapateiras?|" \
                    r"organizador\w*|limpa\w*|escovas?|porta|suportes?|expositor\w*|palmilhas?|meias?|graxa|secador\w*|" \
                    r"nata[çc][ãa]o|mergulho|prote[çc][ãa]o|epi|ferramentas?|cachorros?|pets?)\b"
# O que é de carro ou de moto, e o farol e a lanterna deles e os da bicicleta: só nele o farol acende (FAROL), o da frente de um carro no
# que é de carro (_DE_CARRO) e o de uma moto no resto. O carro e a moto de brinquedo, a cadeirinha do bebê, o carregador de celular "de
# parede e veicular" e a lanterna de festa ficam de fora, e a de mão também: ela não é de um carro.
_E_O_FAROL = r"\b(?:far[óo]is|farol(?:ete|etes)?|sinaleiras?|giroflex|lanternas? (?:traseiras?|dianteiras?|" \
             r"(?:de |para |pra |p/ ?|do |da )?(?:motos?|carros?|bikes?|bicicletas?|caminh(?:ão|ões))))\b"
_DE_CARRO = r"\b(?:carros?|autom[óo]ve(?:l|is)|automotiv\w+|veicular(?:es)?|ve[íi]culos?|caminh(?:ão|ões|onete|onetes)|" \
            r"para-?brisas?|porta-?malas|volantes?)\b"
_DE_FAROL = "|".join((_E_O_FAROL, _DE_CARRO, r"\bretrovisor(?:es)?\b"))
_NAO_E_DE_FAROL = r"\b(?:brinquedos?|miniaturas?|fric[çc][ãa]o|controle remoto|pel[uú]cias?|hot wheels|infantil|infantis|beb[êe]s?|" \
                  r"cadeirinhas?|carros? de (?:m[ãa]o|feira|compras|bonecas?)|gamers?|videogames?|festas?|juninas?|papel|japonesas?|" \
                  r"marroquinas?|decorativ\w+|de parede|quadros?|capinhas?|camis\w+)\b"
# O que é de computador: só nele a frase é digitada (TECLADO), e, no próprio teclado, ela vem antes de todas. O teclado de música, o de
# brinquedo e o da fechadura não são, nem as 10 "pcs" de um kit; a mochila e a capa de notebook fecham com zíper, e a webcam é uma câmera
# (FOCO).
_E_O_TECLADO = r"\bteclados?\b"
_DE_COMPUTADOR = _E_O_TECLADO + r"|\b(?:mouses?|mouse ?pads?|headsets?|notebooks?|laptops?|computador(?:es)?|gamers?|" \
                 r"(?:(?:para|pra|p/|de|do|no) (?:o )?|mini )pc|pc gamer|desktops?|" \
                 r"monitor(?:es)? (?:de |para |pra )?(?:computador|led|ips))\b"
_NAO_E_DE_COMPUTADOR = r"\b(?:musica(?:l|is)|pianos?|infantil|infantis|beb[êe]s?|brinquedos?|mickey|minnie|fechaduras?|cofres?|alarmes?|" \
                       r"interfones?|capas?|cases?|capinhas?|mochilas?|bolsas?|pastas?|camis\w+|moletons?|moletom|pijamas?|canecas?|" \
                       r"copos?|quadros?|adesivos? de parede|tapetes?|luvas?)\b"
# O que embala, sela ou corta o filme de cozinha: só nele a lâmina corta o plástico (PLASTICO). A película do celular não é ele.
_DE_EMBALAR = r"\b(?:(?:papel|pl[áa]stico|rolos? de)[- ]?filmes?|filmes? (?:pl[áa]sticos?|pvc|aderentes?|stretch|de pvc)|" \
              r"cortador(?:es)? de (?:papel|filmes?|pl[áa]stico)|porta[- ]?(?:rolos?|filmes?)|seladoras?|embaladoras?|pl[áa]stico bolha|" \
              r"sacos? (?:a|para|de) v[áa]cuo|embaladora a v[áa]cuo)\b"
_NAO_E_DE_EMBALAR = r"\b(?:papel higi[êe]nico|pel[ií]culas?|carros?|automotiv\w+|vidros?|janelas?|c[âa]meras?|fotogr[áa]fic\w+)\b"
# A placa de Pix e a de QR code: é a câmera do celular que as lê (FOCO). O "no Pix" é a forma de pagar, no nome de qualquer produto.
_DE_LEITOR = r"\b(?:placas?|plaquinhas?|displays?|tote(?:m|ns)|adesivos?|suportes?)\b.{0,60}(?<!no )(?<!via )\b(?:pix|qr ?codes?)\b"
# O produto que já é a abertura: a cortina abre a cortina, e a persiana sobe na persiana, com ou sem a escolha da IA. A cortina rolô e a
# romana sobem; a de LED é luz; o biquíni, o top e o sutiã cortina são roupa. Decisão do Claude pela P449 1 (26/12/2026): DECISOES.md,
# Shopee Vídeo.
_DE_PERSIANA = r"\bpersianas?\b|\bcortinas? (?:tipo )?(?:rol[oôó]s?|romanas?|de rolo)\b"
_DE_CORTINA = r"\bcortinas?\b(?! (?:de )?(?:led|luz|luzes|ar)\b)"
_NAO_E_CORTINA = r"\b(?:biqu[ií]nis?|mai[oôó]s?|tops?|sutiãs?|calcinhas?|blus\w+|vestid\w+|pisca\w*|led|cascata)\b"
# O móvel, que chega coberto, e o jogo de lençol: só neles o lençol é puxado (LENCOL). O nome do anúncio diz o móvel logo no começo, depois
# do "Kit 2" ou do "Conjunto": a luminária de mesa, a capa de sofá, a almofada para cadeira e a mesa posta não são ele. A cadeira gamer é
# de computador, a de praia é da folga, a do carro é do bebê, a cama elástica e a do cachorro são outra coisa.
_DE_MOVEL = _ATE_O_PRODUTO + r"(?:cadeiras?|banquetas?|banquinhos?|bancos?|mesas?|mesinhas?|escrivaninhas?|sof[áa]s?|poltronas?|namoradeiras?|" \
            r"pu(?:ffs?|fes?|f)|racks?|pain(?:el|éis) (?:de |para |pra |p/ ?)?(?:tv|televis\w+|sala|home)|c[ôo]modas?|gaveteiros?|" \
            r"sapateiras?|estantes?|guarda-?\s?roupas?|roupeiros?|arm[áa]rios?|cabeceiras?|camas?|beliches?|penteadeiras?|" \
            r"aparador(?:es)?|buffets?|cristaleiras?|criados?-?\s?mudos?|balc[ãa]o|balc[õo]es)\b"
_DE_LENCOL = r"\blen[çc](?:ol|óis)\b"
_NAO_E_DE_MOVEL = r"\b(?:gamers?|praias?|camping|pesca(?:ria)?|carros?|autom[óo]ve(?:l|is)|veicular\w*|motos?|bikes?|bicicletas?|" \
                  r"el[áa]sticas?|cachorros?|gatos?|pets?|brinquedos?|miniaturas?|bonecas?|infl[áa]ve(?:l|is)|digitalizadoras?|de som|" \
                  r"posta|t[êe]nis de mesa|ping-?\s?pong|sinuca|bilhar|massagem|maca|hospitala\w+|len[çc](?:o|os|ol|óis) (?:de papel|" \
                  r"umedecid\w+|t[ée]rmic\w+|descart[áa]ve(?:l|is)))\b"
# O que já é da porta de entrada: só nele ela vem antes de todas (PORTA). A campainha da bicicleta e o trinco do carro não são da casa.
_DE_PORTA = r"\b(?:fechaduras?|ma[çc]anetas?|capachos?|campainhas?|olhos? m[áa]gicos?|trincos?|veda[- ]?portas?|" \
            r"puxador(?:es)? (?:de |para |pra )?portas?|(?:tapetes?|enfeites?|guirlandas?) (?:de |para |pra )?(?:portas?|entrada))\b"
_NAO_E_DA_PORTA = r"\b(?:bikes?|bicicletas?|carros?|motos?|automotiv\w+|geladeiras?|malas?|portas?[- ](?:malas|luvas))\b"
# O que se veste, se calça ou se usa no corpo: a persiana e os azulejos não vão nele, nem com a escolha da IA (num tênis filmado num quarto,
# ela deu a persiana, 26/12/2026). O que guarda ou expõe essas coisas é da casa. A porta vai no que se calça ao chegar em casa.
_DE_CHEGAR = r"\b(?:chinel(?:o|os|inho|inhos|ão)|pantufas?)\b"
_DE_USAR = r"\b(?:vestid(?:o|os|inho|inhos)|blus(?:a|as|inha|inhas)|camis(?:a|as|eta|etas|ola|olas|ão|ões)|calças?|saias?|shorts?|" \
           r"bermudas?|macac(?:ão|ões|quinho)|biqu[ií]nis?|mai[oôó]s?|tênis|sand[aá]lias?|rasteirinhas?|chinelos?|botas?|" \
           r"sapat(?:o|os|ilha|ilhas)|bolsas?(?! de (?:água|gelo))|mochilas?|colar(?:es)?|brincos?|pulseiras?|óculos|bat(?:om|ons)|" \
           r"perfumes?|maquiagem|esmaltes?|cílios)\b"
_DE_GUARDAR = r"\b(?:organizador\w*|cabides?|porta|suportes?|expositor\w*|sapateiras?|caixas?|cestos?|varal|gavetas?|passadeiras?|ferro)\b"
# Sem a escolha da IA, pelo nome do produto e pela frase.
_PELAS_PALAVRAS = (
    (LIVRO, _DE_FOLHEAR),
    (FOGOS, _DE_FESTA + "|" + _DA_VIRADA),
    (VISEIRA, _DE_MOTO),
    (FAROL, _DE_FAROL),
    (TECLADO, _DE_COMPUTADOR),
    (PLASTICO, _DE_EMBALAR),
    (PALETO, _DE_TERNO),
    (ZIPER, _DE_ZIPER),
    (GIZ, _DE_ESCOLA),
    (TECIDO, _DE_VESTIR_LEVE),
    (NUVENS, _NO_NOME),
    (CADARCO, _DE_AMARRAR + "|" + _FALA_DE_AMARRAR),
    (VAPOR, _DE_BANHEIRO),
    (AGUA, _E_DE_PISCINA + "|" + _DE_PISCINA + "|" + _DE_AGUA),
    (PALMILHA, _DE_CALCADO_ABERTO),
    (CLIMATIZADOR, _O_CLIMATIZADOR + "|" + _DE_MESA_COM_AGUA),
    (VENTILADOR, _DE_VENTO),
    (GELADEIRA, _DE_GELADEIRA),
    (GAVETA, _DE_GAVETA),
    (TABUA, _DE_COZINHAR),
    (ONDA, _DE_PRAIA),
    (SEDA, r"\bperfumes?\b"),
    (CAMARIM, _DE_BELEZA),
    (FOLHINHA, _DE_FOLGA),
    (PORTA, r"\b(?:pantufas?|sapateiras?|cabideiros?|porta[- ]chaves|casa nova|chegar em casa|aparador(?:es)? (?:de |para |pra )?(?:sala|"
            r"entrada|hall))\b"),
    (LENCOL, _DE_MOVEL + "|" + _DE_LENCOL),
    (NUVENS, _DE_NUVEM),
    (FOCO, r"\b(?:c[âa]meras?|webcams?|trip[ée]s?|ring ?lights?|selfies?|maquininhas?|lupas?|bin[óo]culos?|telesc[óo]pios?|"
           r"microsc[óo]pios?|endosc[óo]pios?|leitor(?:es)? de c[óo]digos?)\b"),
    (CORTE, r"\b(?:cort(?!in)\w+|faca|facas|tesoura|serra|lâmina|fatiador|ralador|abridor|aparador|barbeador|nunca mais|chega de|adeus)\b"),
    (SEDA, _DE_CAIXA_COM_PAPEL),
    (CORTINA, r"\b(?:vestido|blusa|camis\w+|calça|saia|short|bermuda|conjunto|macacão|biqu[ií]ni|maiô|tênis|sand[aá]lia|rasteirinha|"
              r"chinelo|sapato|bota|bolsa|mochila|colar|brinco|rel[oó]gio|óculos|batom|perfume|maquiagem|esmalte|cílios)\b"),
    (PERSIANA, r"\b(?:tapetes?|sof[aá]s?|cadeiras?|poltronas?|puffs?|racks?|estantes?|camas?|colch(?:a|as|ão|ões)|"
               r"len[çc](?:ol|óis)|edredo[mn]s?|mantas?|almofadas?|travesseiros?|quadros?|decora\w+|sala|quarto)\b"),
    (EMBACADO, r"\b(?:limp\w+|mop|rodo|esponja|sab[ãa]o|detergente|banho|banheiro|chuveiro|toalha|garrafa|copo|squeeze|espelho|vidro|"
               r"janela|box|desembaç\w+|umidificador|climatizador|ventilador)\b"),
    (AZULEJO, r"\b(?:azulejos?|rejunte|cozinha|pia|cooktop|fogão|escorredor|porta[- ]temperos?|temperos?|potes?|marmitas?|lavanderia|"
              r"lixeira|torneira|organizador\w*)\b"),
    (LUZ, r"\b(?:lumin[aá]ria|l[aâ]mpada|led|abajur|lanterna|pisca\w*|refletor|fritadeira|air ?fryer|forno|panela|cafeteira|mixer|"
          r"liquidificador|caixa de som|fone|carregador|smart\w*|árvore|natal)\b"),
    (CAIXA, r"\b(?:kit|jogo|presente\w*|brinquedo\w*|bonec[ao]|pel[uú]cia|quebra-cabeça|estojo|cesta|surpresa)\b"),
)

# --- A frase em duas falas ---

# A frase que é a queixa de quem ainda não tem o produto ("Eu: não tenho um tênis que combina com tudo"), e a resposta da Shopee, que é a
# imagem dele aparecendo logo depois. Dos anúncios que ficam meses no ar, mostrados na aula 78 do curso 26 (26/12/2026); na abertura, a
# pergunta fica sozinha na tela, e a resposta entra pouco antes de a imagem se revelar. DECISOES.md, Shopee Vídeo.
A_RESPOSTA = "A Shopee:"
A_RESPOSTA_FICA = 0.55                  # s a mais, para ela ser lida antes de o produto aparecer


def em_duas_falas(frase):
    """A frase do começo é a queixa de quem ainda não tem o produto ("Eu: ...")? Sem os dois pontos ("Eu não sabia"), não."""
    return bool(re.match(r"\s*eu\s*:\s*\w", str(frase or ""), re.I))


def com_a_resposta(frase, junta="\n"):
    """A frase como quem vê o vídeo a lê: as duas falas, uma embaixo da outra (junta: o que as separa); as outras, como são."""
    return f"{frase}{junta}{A_RESPOSTA}" if em_duas_falas(frase) else frase


# --- A frase em partes ---

_ABERTURAS_FIXAS = ((r"^achei na shopee[,:]?\s+", "Achei na Shopee"), (r"^pov\s*[:,-]?\s+", "POV"))
_ARTIGOS = {"o", "a", "os", "as", "um", "uma", "esse", "essa", "este", "esta", "meu", "minha", "seu", "sua", "no", "na", "do", "da"}
_LIGACOES = {"de", "que", "e", "com", "pra", "para", "por", "em", "no", "na", "do", "da", "dos", "das", "nos", "nas", "sem", "ao", "à",
             "pro"}
LETRAS_IDEAIS_DA_FORTE, MAXIMO_DA_FORTE = 12, 20
LETRAS_DE_UMA_LINHA = 25


def _letras(palavras):
    return len(" ".join(palavras))


def _nota_do_corte(meio, forte):
    """Quanto o corte da frase em meio e parte forte é bom: a parte forte curta e inteira, e o meio que pede por ela."""
    letras = _letras(forte)
    nota = -abs(letras - LETRAS_IDEAIS_DA_FORTE) * (0.55 if letras > LETRAS_IDEAIS_DA_FORTE else 0.8)
    comeca = forte[0].lower()
    # "sem esfregar" é forte já no "sem"; as outras palavras de ligação no começo da parte dourada a enfraquecem.
    nota -= 5 if comeca in ("que", "e") else 0 if comeca == "sem" else 2.5 if comeca in _LIGACOES | {"mais"} \
        else 1.5 if comeca in _ARTIGOS else 0
    if meio:
        acaba = meio[-1].lower()
        nota -= 9 if len(meio) == 1 and len(meio[0]) <= 3 else 0
        # "e" e "que" podem fechar a linha de cima, pedindo a de baixo; "de", "pra" e "com" vão com o que vem depois.
        nota -= 5 if acaba in _ARTIGOS else 4 if acaba in _LIGACOES - {"e", "que"} | {"mais", "muito", "super"} else 0
        nota -= 3 if acaba in ("não", "nunca") else 0
        nota += 1.5 if acaba == "que" else 0
        nota -= max(0, _letras(meio) - 2 * LETRAS_DE_UMA_LINHA) * 2
    else:
        nota += 2 if letras <= 18 else -1.5     # a frase curta vai inteira em dourado
    return nota


def _em_linhas(palavras, de_uma=LETRAS_DE_UMA_LINHA):
    """
    O meio em até 2 linhas parecidas, sem acabar a de cima num artigo nem numa palavra de ligação, e de preferência numa vírgula; as
    reticências do espanto ("Espera aí... um rodo que") fecham sempre a de cima, que é onde quem lê para. de_uma: até quantas letras ele
    cabe numa linha só.
    """
    pausa = next((i for i, palavra in enumerate(palavras[:-1], 1) if palavra.endswith("...")), 0)
    if pausa:
        return [" ".join(palavras[:pausa]), " ".join(palavras[pausa:])]
    if not palavras or _letras(palavras) <= de_uma:
        return [" ".join(palavras)] if palavras else []
    cortes = range(1, len(palavras))
    k = min(cortes, key=lambda i: abs(_letras(palavras[:i]) - _letras(palavras[i:]))
            + (6 if palavras[i - 1].lower() in _ARTIGOS | _LIGACOES else 0) - (10 if palavras[i - 1].endswith(",") else 0))
    return [" ".join(palavras[:k]), " ".join(palavras[k:])]


def partes_da_frase(frase):
    """
    {"cima", "linhas", "forte"} da frase do começo: "Achei na Shopee" (ou "POV") pequeno em cima, o meio em até 2 linhas e a
    parte forte, as últimas palavras, grande e dourada; na em_duas_falas, o "Eu:" abre o meio, e a "resposta" vai embaixo. None com a
    frase vazia.
    """
    resto, cima = " ".join(str(frase or "").split()), ""
    for padrao, rotulo in _ABERTURAS_FIXAS:
        achado = re.match(padrao, resto, re.I)
        if achado and resto[achado.end():]:
            cima, resto = rotulo, resto[achado.end():]
            break
    palavras, duas = resto.split(), em_duas_falas(resto)
    if duas and palavras[0].lower() != "eu:":
        palavras = re.sub(r"^eu\s*:\s*", "Eu: ", resto, flags=re.I).split()
    if not palavras:
        return None
    # A parte forte sempre no fim, onde a imagem se revela, e quem fala ("Eu:") nunca nela.
    cortes = [k for k in range(int(duas), len(palavras)) if _letras(palavras[k:]) <= MAXIMO_DA_FORTE] or [len(palavras) - 1]
    k = max(cortes, key=lambda i: (_nota_do_corte(palavras[:i], palavras[i:]), -i))
    return {"cima": cima, "linhas": _em_linhas(palavras[:k]), "forte": " ".join(palavras[k:]),
            **({"resposta": A_RESPOSTA} if duas else {})}


LETRAS_NO_BALAO = 16                    # o mesmo, no balão da conversa, mais estreito que a tela


def no_balao(partes):
    """As partes da frase em duas falas na conversa (CONVERSA): sem o "Eu:" e sem a resposta, que são os nomes em cima dos dois balões."""
    palavras = " ".join(partes["linhas"]).removeprefix("Eu:").split()
    return {"cima": "", "linhas": _em_linhas(palavras, LETRAS_NO_BALAO), "forte": partes["forte"]}


# --- A escolha e o tempo ---

# Quanto a frase fica antes de a imagem se revelar: a do molde e, na mais comprida, mais um pouco para dar tempo de ler.
FICA, FICA_NO_MAXIMO, LETRAS_NO_MOLDE, POR_LETRA = 1.45, 2.05, 40, 0.025
# As do desenho_da_cena.
REVELACAO = {LUZ: 0.30, CORTINA: 0.62, EMBACADO: 0.50, HOLOFOTE: 0.50, CORTE: 0.66, CAIXA: 0.90, LIVRO: 1.10, ZIPER: 1.00,
             PERSIANA: 1.05, AZULEJO: 1.05, TECIDO: 0.95, FOGOS: 1.15, ONDA: 1.35, VISEIRA: 1.00, GIZ: 1.15, PORTA: 1.10,
             NUVENS: 1.20, FOLHINHA: 1.05, MOSTRADOR: 1.15, FOCO: 0.90, VAPOR: 1.25, CADARCO: 0.95, PALETO: 1.10, SEDA: 1.50,
             PLASTICO: 0.72, FAROL: 0.90, TECLADO: 0.85, CADERNO: 1.05, LENCOL: 0.80,
             BUSCA: 0.62, CONVERSA: 0.62, CAMARIM: 1.10, AGUA: 1.20, PALMILHA: 1.08,
             VENTILADOR: 1.05, GAVETA: 1.22, GELADEIRA: 1.24, CLIMATIZADOR: 1.14, TABUA: 0.94}
DIGITADAS = (TECLADO, BUSCA)            # as cenas em que a frase entra letra por letra, nas batidas do som (batidas_do_teclado)
SOBRA = 0.05
# No teclado, a frase é digitada: uma tecla a cada POR_TECLA, no ritmo de quem digita, e uma PAUSA antes do Enter. A partir de
# TECLAS_NO_SOM letras, algumas teclas caem juntas, como em quem digita depressa.
COMECA_A_DIGITAR, PAUSA, POR_TECLA, TECLAS_NO_SOM = 0.12, 0.42, 0.055, 36
SEM_FRASE, TEXTO_DO_CRIADOR = "a IA não deu a frase do começo", "o vídeo já tem o texto do criador"
LONGO_DEMAIS = "passaria do tempo que a Shopee Vídeo aceita"
QUADRO_RUIM = "o 1º quadro é escuro ou liso demais"
SEM_O_DESENHO, DESENHO_LENTO = "o desenho não saiu", "o desenho passou do tempo"
FALHAS = (SEM_O_DESENHO, DESENHO_LENTO)
LIMITE_DO_DESENHO = 90                  # s, com o servidor ocupado; o normal são uns 10


def batidas_do_teclado(quantas=TECLAS_NO_SOM):
    """Quantos segundos antes do Enter cai cada uma das últimas `quantas` teclas, da última para a primeira (o som sai destas mesmas)."""
    batidas, antes = [], PAUSA
    for k in range(quantas):
        batidas.append(round(antes, 4))
        antes += POR_TECLA * (1 + 0.30 * math.sin(2.4 * k + 0.7 * math.sin(0.9 * k)))
    return batidas


def teclas_da_frase(partes):
    """Quantos segundos antes do Enter cai cada letra digitada, na ordem delas: o meio, a parte forte e a resposta."""
    quantas = sum(map(len, [*partes["linhas"], partes["forte"], partes.get("resposta", "")]))
    batidas = batidas_do_teclado(min(quantas, TECLAS_NO_SOM))
    return [batidas[(quantas - 1 - k) * len(batidas) // quantas] for k in range(quantas)]


def tempos(frase, cena):
    """(o segundo em que a imagem se revela, a duração da cena)."""
    revela = min(FICA_NO_MAXIMO, FICA + max(0, len(frase) - LETRAS_NO_MOLDE) * POR_LETRA) + (A_RESPOSTA_FICA if em_duas_falas(frase) else 0)
    if cena in DIGITADAS:
        revela = max(FICA, COMECA_A_DIGITAR + teclas_da_frase(partes_da_frase(frase))[0])
    # Em quadros inteiros, para o vídeo entrar no quadro seguinte ao último da cena.
    duracao = round((revela + REVELACAO[cena] + SOBRA) * videos.QUADROS_POR_SEGUNDO) / videos.QUADROS_POR_SEGUNDO
    return round(revela, 3), round(duracao, 3)


def por_que_nao(textos, duracao, segundos_da_capa):
    """O porquê fixo de o vídeo ir sem a cena, só pelos textos e pelo tempo dele; "" quando ela cabe."""
    import edicao_video
    if edicao_video.lugar_dos_textos(textos) == edicao_video.SEM_LUGAR or (textos or {}).get("texto_no_video"):
        return TEXTO_DO_CRIADOR
    frase = (textos or {}).get("gancho") or ""
    if not partes_da_frase(frase):
        return SEM_FRASE
    mais_longa = max(tempos(frase, cena)[1] for cena in CENAS if cena not in SO_NO_PRODUTO or SO_NO_PRODUTO[cena]("", frase))
    if not duracao or segundos_da_capa + mais_longa + duracao > videos.TEMPO_NA_SHOPEE_VIDEO[1]:
        return LONGO_DEMAIS
    return ""


# O holofote só serve com o produto num lugar em que a luz o ilumina inteiro, embaixo da frase e longe do que o app cobre
# (px de 720x1280); sem saber onde ele está, a luz achava a mão da pessoa (amostra de 24/12/2026).
ONDE_A_LUZ_ALCANCA = ((90, 630), (580, 900))


def produto_no_comeco(bruto):
    """[x, y] do produto no 1º quadro (de 0 a 100, do quadro do vídeo), da resposta da IA; None sem ela."""
    try:
        x, y = float(bruto["x"]), float(bruto["y"])
    except (KeyError, TypeError, ValueError):
        return None
    return [round(x, 1), round(y, 1)] if 0 <= x <= 100 and 0 <= y <= 100 else None


def a_luz_alcanca(onde):
    """O holofote ilumina o produto neste ponto (px de 720x1280)?"""
    return bool(onde) and all(de <= ponto <= ate for ponto, (de, ate) in zip(onde, ONDE_A_LUZ_ALCANCA))


def de_folhear(nome, frase):
    """O produto tem capa e folhas (livro, caderno, agenda), pelo nome ou pela frase?"""
    return bool(re.search(_DE_FOLHEAR, f"{nome or ''} {frase or ''}", re.I))


def de_ziper(nome, frase):
    """
    O produto fecha com zíper (mochila, bolsa, estojo, mala, jaqueta)? Pelo nome dele; a frase só vale sem o nome: o batom que
    "cabe na bolsa" não abre com zíper.
    """
    return bool(re.search(_DE_ZIPER, nome or frase or "", re.I))


def de_tecido_leve(nome, frase):
    """O produto é uma roupa ou um pano leve (vestido, saia, blusa, lençol)? Pelo nome dele, como no zíper."""
    return bool(re.search(_DE_TECIDO_LEVE, nome or frase or "", re.I))


def de_festa(nome, frase, agora=None):
    """O produto é de festa (balão, decoração, aniversário, Ano Novo) ou, perto da virada, do brinde dela? Pelo nome dele, como no zíper."""
    texto, hoje = nome or frase or "", agora or datetime.now(fuso_horario)
    perto_da_virada = hoje.month == 12 and hoje.day >= DIA_DA_VIRADA
    return bool(re.search(_DE_FESTA, texto, re.I) or perto_da_virada and re.search(_DA_VIRADA, texto, re.I))


def de_praia(nome, frase):
    """O produto vai à praia ou à piscina (biquíni, canga, chinelo, óculos de sol, boia, cooler)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_PRAIA, texto, re.I)) and not re.search(_NAO_E_DE_PRAIA, texto, re.I)


def de_piscina(nome, frase):
    """O produto é de piscina ou de nadar: a água dele tem os azulejos no fundo? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_E_DE_PISCINA, texto, re.I)) or (bool(re.search(_DE_PISCINA, texto, re.I))
                                                           and not re.search(_NAO_E_DE_PISCINA, texto, re.I))


def de_agua(nome, frase):
    """
    O produto é de piscina ou leva água (torneira, filtro, garrafa, aquário, mangueira)? Pelo nome dele, como no zíper. O que se veste ou
    se calça "para praia e piscina" não é, a não ser o de nadar.
    """
    texto = nome or frase or ""
    if de_piscina(nome, frase):
        return not de_usar(nome, frase) or bool(re.search(r"\bnata[çc][ãa]o\b", texto, re.I))
    return (bool(re.search(_DE_AGUA, texto, re.I)) and not re.search(_NAO_E_DE_AGUA, texto, re.I)
            and (not re.search(_OUTRA_BEBIDA, texto, re.I) or bool(re.search(r"\b[áa]gua\b", texto, re.I))))


def de_calcado_aberto(nome, frase):
    """O produto é um calçado aberto e baixo (chinelo, slide, papete, sandália, rasteirinha, tamanco)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return (bool(re.search(_DE_CALCADO_ABERTO, texto, re.I)) and not re.search(_NAO_E_CALCADO_ABERTO, texto, re.I)
            and not re.search(_E_A_PALMILHA, texto, re.I) and not re.search(_DE_GUARDAR, texto, re.I))


def de_clima(nome, frase):
    """O produto é um climatizador ou um ar-condicionado, que sopra por aletas, sem pás à vista? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(f"{_E_O_CLIMATIZADOR}|{_DE_MESA_COM_AGUA}" if nome else r"\b" + _O_CLIMATIZADOR, texto, re.I)) \
        and not re.search(_NAO_E_O_CLIMATIZADOR, texto, re.I)


def so_de_ar(nome):
    """É um ar-condicionado, sem o tanque de água do climatizador? Pelo nome do anúncio."""
    return bool(re.search(r"\bar(?:es)?[- ]condicionados?\b", nome or "", re.I)) \
        and not re.search(r"climatizador|umidificador|ventilador|[áa]gua|gelo", nome or "", re.I)


def de_vento(nome, frase):
    """O produto é um ventilador ou um circulador de ar, com as pás atrás da grade? Pelo nome dele, como no zíper: o climatizador, que
    também diz "ventilador", é uma caixa, sem pás à vista (de_clima)."""
    return bool(re.search(_E_O_VENTILADOR if nome else _DE_VENTO, nome or frase or "", re.I)) \
        and not re.search(_NAO_E_DE_VENTO, nome or frase or "", re.I)


def de_dedo(nome, tira=None):
    """A tira do calçado é em V, presa entre os dedos? Pelo que a IA viu no vídeo (tira, do NO_PROMPT) ou, sem isso, pelo nome do anúncio."""
    return tira == TIRA_DE_DEDO if tira else bool(re.search(_DE_DEDO, nome or "", re.I))


def de_moto(nome, frase):
    """O produto é de quem anda de moto (capacete, viseira, luva ou acessório de moto)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_MOTO, texto, re.I)) and not re.search(_NAO_E_DE_MOTO, texto, re.I)


def de_escola(nome, frase):
    """O produto é de escola ou de papelaria (caderno, lápis, caneta, mochila escolar, lancheira)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_ESCOLA, texto, re.I)) and not re.search(_NAO_E_DE_ESCOLA, texto, re.I)


def de_nuvem(nome, frase):
    """O produto é macio como uma nuvem ou de dormir (travesseiro, manta, pantufa, chinelo nuvem, berço)? Pelo nome, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_NUVEM, texto, re.I)) and not re.search(_NAO_E_DE_NUVEM, texto, re.I)


def de_folga(nome, frase):
    """O produto é da folga, do fim de semana (chinelo, bermuda, cooler, churrasco, rede, pescaria)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_FOLGA, texto, re.I)) and not re.search(_NAO_E_DE_FOLGA, texto, re.I)


def de_relogio(nome, frase):
    """O produto é um relógio (de pulso, de parede, smartwatch, despertador, cronômetro)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_RELOGIO, texto, re.I)) and not re.search(_NAO_E_RELOGIO, texto, re.I)


def de_banheiro(nome, frase):
    """O produto é do banheiro, do banho ou de limpar vidro (chuveiro, toalha, rodo, espelho)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_BANHEIRO, texto, re.I)) and not re.search(_NAO_E_DE_BANHEIRO, texto, re.I)


def de_beleza(nome, frase):
    """O produto é de beleza (maquiagem, pele, cabelo, unha, perfume), uma penteadeira ou um espelho? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return (bool(re.search(_DE_BELEZA, texto, re.I)) and not re.search(_NAO_E_DE_BELEZA, texto, re.I)
            or bool(re.search(_E_O_ESPELHO, texto, re.I)) and not re.search(_NAO_E_O_ESPELHO, texto, re.I))


def de_amarrar(nome, frase):
    """
    O produto é um calçado de amarrar (tênis, chuteira, coturno)? Pelo nome dele, como no zíper. O fechado sem cadarço, só com a frase que
    fala de amarrar ("Cansado de amarrar tênis pra sair?"); o aberto, nunca: "não tem muito haver cadarço com chinelo" (Rafael, 01/01/2027:
    DECISOES.md, Shopee Vídeo).
    """
    texto = nome or frase or ""
    if re.search(_NAO_E_DE_AMARRAR, texto, re.I) or re.search(_DE_CALCADO_ABERTO, nome or "", re.I):
        return False
    if re.search(_FALA_DE_AMARRAR, frase or "", re.I) and de_usar(nome, frase):
        return True
    return bool(re.search(_DE_AMARRAR, texto, re.I)) and not re.search(_SEM_CADARCO, texto, re.I)


def de_terno(nome, frase):
    """O produto é um terno, um blazer ou vai com ele (camisa social, gravata)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_TERNO, texto, re.I)) and not re.search(_NAO_E_DE_TERNO, texto, re.I)


def de_caixa_com_papel(nome, frase):
    """O produto costuma vir numa caixa com papel de seda (calçado, bolsa, perfume, joia, óculos)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_CAIXA_COM_PAPEL, texto, re.I)) and not re.search(_NAO_VEM_NA_CAIXA, texto, re.I)


def de_embalar(nome, frase):
    """O produto embala, sela ou corta o filme de cozinha? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_EMBALAR, texto, re.I)) and not re.search(_NAO_E_DE_EMBALAR, texto, re.I)


def de_farol(nome, frase):
    """O produto é de carro ou de moto, ou é um farol, também o da bicicleta? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return de_moto(nome, frase) or bool(re.search(_DE_FAROL, texto, re.I)) and not re.search(_NAO_E_DE_FAROL, texto, re.I)


def de_carro(nome, frase):
    """O produto é de carro, e não de moto? É o farol de um carro que acende nele (FAROL), no lugar do da moto."""
    texto = nome or frase or ""
    return bool(re.search(_DE_CARRO, texto, re.I)) and not re.search(_DE_MOTO, texto, re.I)


def de_computador(nome, frase):
    """O produto é de computador ou de quem joga nele? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_COMPUTADOR, texto, re.I)) and not re.search(_NAO_E_DE_COMPUTADOR, texto, re.I)


def de_gaveta(nome, frase):
    """O produto vai numa gaveta ou tem gavetas (o organizador, a colmeia, o porta-talher, a cômoda)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_E_A_GAVETA, nome or "", re.I)) \
        or bool(re.search(_DE_GAVETA, texto, re.I)) and not re.search(_NAO_E_DE_GAVETA, texto, re.I)


def de_geladeira(nome, frase):
    """O produto vai na geladeira (o pote, a marmita, a garrafa, o organizador dela) ou é ela mesma? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_GELADEIRA, texto, re.I)) and not re.search(_NAO_E_DE_GELADEIRA, texto, re.I)


def de_cozinhar(nome, frase):
    """O produto corta, pica ou cozinha (a faca, a tábua, o ralador, o liquidificador, a panela)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_COZINHAR, texto, re.I)) and not re.search(_NAO_E_DE_COZINHAR, texto, re.I)


def de_movel(nome, frase):
    """O produto é um móvel ou um jogo de lençol? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(f"{_DE_MOVEL}|{_DE_LENCOL}", texto, re.I)) and not re.search(_NAO_E_DE_MOVEL, texto, re.I)


def de_usar(nome, frase):
    """O produto se veste, se calça ou vai no corpo (o tênis, a blusa, a bolsa, o perfume)? Pelo nome dele, como no zíper."""
    texto = nome or frase or ""
    return bool(re.search(_DE_USAR, texto, re.I)) and not re.search(_DE_GUARDAR, texto, re.I)


def a_do_produto(nome, frase):
    """
    A cena que o próprio produto é: MOSTRADOR no relógio, PERSIANA na persiana, PORTA na fechadura e no capacho, FOCO na placa de Pix e na
    de QR code, FAROL no farol e na lanterna do carro, da moto e da bicicleta, TECLADO no teclado, CADERNO no caderno, CAMARIM no espelho,
    AGUA na piscina, CLIMATIZADOR no climatizador, VENTILADOR no ventilador, GAVETA na cômoda e no gaveteiro, GELADEIRA na geladeira,
    TABUA na faca e na tábua de corte, CORTINA na cortina, "" nos outros. Pelo nome dele, como no zíper.
    """
    texto = nome or frase or ""
    if de_relogio(nome, frase):
        return MOSTRADOR
    if re.search(_ATE_O_PRODUTO + _A_PISCINA, texto, re.I):
        return AGUA
    if nome and de_clima(nome, frase):
        return CLIMATIZADOR
    if nome and de_vento(nome, frase):
        return VENTILADOR
    if nome and re.search(_E_A_GAVETA, nome, re.I):
        return GAVETA
    if nome and re.search(_E_A_GELADEIRA, nome, re.I) and de_geladeira(nome, frase):
        return GELADEIRA
    if nome and re.search(_E_A_TABUA, nome, re.I) and de_cozinhar(nome, frase):
        return TABUA
    if re.search(_DE_PERSIANA, texto, re.I):
        return PERSIANA
    if re.search(_DE_PORTA, texto, re.I) and not re.search(_NAO_E_DA_PORTA, texto, re.I):
        return PORTA
    if re.search(_DE_LEITOR, texto, re.I):
        return FOCO
    if re.search(_E_O_FAROL, texto, re.I) and de_farol(nome, frase):
        return FAROL
    if re.search(_E_O_TECLADO, texto, re.I) and de_computador(nome, frase):
        return TECLADO
    if re.search(_E_O_CADERNO, texto, re.I) and de_escola(nome, frase):
        return CADERNO
    if re.search(_E_O_ESPELHO, texto, re.I) and not re.search(_NAO_E_O_ESPELHO, texto, re.I):
        return CAMARIM
    return CORTINA if re.search(_DE_CORTINA, texto, re.I) and not re.search(_NAO_E_CORTINA, texto, re.I) else ""


# A frase de quem procurou e achou, ou o que alguém digitaria numa busca: só ela vai na barra (BUSCA), em qualquer produto.
_DE_BUSCA = r"^\s*(?:achei na shopee|procur(?:o|ei|ava|ando)|como (?!assim|se\b)|onde (?:compr|ach|encontr)|existe )"


def de_busca(nome, frase):
    """A frase é a de quem procurou e achou ("Achei na Shopee um rodo...") ou o que se digita numa busca ("Como tirar mancha do sofá")?"""
    return bool(re.search(_DE_BUSCA, frase or "", re.I))


def de_conversa(nome, frase):
    """A frase tem as duas falas (em_duas_falas)? Na conversa (CONVERSA), o "Eu" é o balão da direita, e a resposta da Shopee, o vídeo."""
    return em_duas_falas(frase)


# As cenas que só servem num tipo de produto (as PELA_FRASE, num tipo de frase), com a pergunta que diz se é ele.
SO_NO_PRODUTO = {LIVRO: de_folhear, ZIPER: de_ziper, TECIDO: de_tecido_leve, FOGOS: de_festa, ONDA: de_praia, VISEIRA: de_moto,
                 GIZ: de_escola, NUVENS: de_nuvem, FOLHINHA: de_folga, MOSTRADOR: de_relogio, VAPOR: de_banheiro, CADARCO: de_amarrar,
                 PALETO: de_terno, SEDA: de_caixa_com_papel, PLASTICO: de_embalar, FAROL: de_farol,
                 TECLADO: de_computador, CADERNO: de_escola, LENCOL: de_movel, BUSCA: de_busca,
                 CONVERSA: de_conversa, CAMARIM: de_beleza, AGUA: de_agua, PALMILHA: de_calcado_aberto,
                 VENTILADOR: de_vento, GAVETA: de_gaveta, GELADEIRA: de_geladeira, CLIMATIZADOR: de_clima,
                 TABUA: de_cozinhar}
# As que quem diz se servem é a frase, em qualquer produto: a IA não as escolhe, e elas se revezam com as que combinam.
PELA_FRASE = (BUSCA, CONVERSA)


def serve_na_frase(cena, frase):
    """A cena guardada serve com esta frase, que o Rafael pode ter trocado no Editar ✏️? Só as PELA_FRASE dependem dela."""
    return cena in CENAS and (cena not in PELA_FRASE or SO_NO_PRODUTO[cena]("", frase))


# Sem a escolha da IA, a que se reveza com a das palavras do produto.
TAMBEM = {GIZ: CADERNO, LENCOL: PERSIANA, CAMARIM: CORTINA, AGUA: ONDA, PALMILHA: ONDA, GAVETA: PERSIANA,
          GELADEIRA: AZULEJO, TABUA: AZULEJO}
# As que falam de um lugar da casa: vão quando a IA as escolhe ou pelas palavras do produto, e nunca sorteadas nem num sapato (de_usar).
SO_COM_MOTIVO = (PERSIANA, AZULEJO, PORTA)
# As que tapam o quadro inteiro até a frase acabar.
TAPAM_TUDO = (CORTINA, CAIXA, LIVRO, ZIPER, PERSIANA, AZULEJO, TECIDO, FOGOS, ONDA, VISEIRA, GIZ, PORTA, NUVENS, FOLHINHA, MOSTRADOR,
              PALETO, SEDA, FAROL, TECLADO, CADERNO, LENCOL, BUSCA, CONVERSA, CAMARIM, AGUA, PALMILHA,
              VENTILADOR, GAVETA, GELADEIRA, CLIMATIZADOR, TABUA)


def _no_corpo(cena, nome, frase):
    """A cena de um lugar da casa (SO_COM_MOTIVO) não serve neste produto, que se usa no corpo? A porta serve no chinelo e na pantufa."""
    return cena in SO_COM_MOTIVO and de_usar(nome, frase) and not (cena == PORTA and re.search(_DE_CHEGAR, nome or frase or "", re.I))


def pelas_palavras(nome, frase):
    """A cena que combina pelas palavras do produto e da frase; "" sem nenhuma."""
    texto = f"{nome or ''} {frase or ''}"
    return a_do_produto(nome, frase) or next((cena for cena, padrao in _PELAS_PALAVRAS if re.search(padrao, texto, re.I)
                 and (cena not in SO_NO_PRODUTO or SO_NO_PRODUTO[cena](nome, frase))), "")


# O texto do próprio criador no 1º quadro, atrás da frase: com a luz ou o embaçado, ele aparece embaixo dela (o "Forninho" atrás
# do "no forno novo", numa amostra de 24/12/2026). As que servem ali são as que tapam o quadro inteiro até a frase acabar (TAPAM_TUDO).
LUGAR_DA_FRASE, NO_COMECO = (24.0, 64.0), 0.6          # % da altura do vídeo e s


def do_criador_no_comeco(textos):
    """O criador pôs um texto no 1º quadro, no lugar da frase? (por_cima, da IA e do leitor: texto_do_criador)"""
    return any(len(caixa) >= 6 and caixa[4] <= NO_COMECO and min(caixa[3], LUGAR_DA_FRASE[1]) > max(caixa[2], LUGAR_DA_FRASE[0])
               for caixa in (textos or {}).get("por_cima") or ())


def da_resposta(dados):
    """As cenas que a IA deu (NO_PROMPT), sem repetir e só as que existem, até DA_IA."""
    dadas = (dados or {}).get("cenas")
    cenas = [cena for cena in (dadas if isinstance(dadas, list) else [dadas]) if isinstance(cena, str) and cena in CENAS]
    return list(dict.fromkeys(cenas))[:DA_IA]


def escolher(textos, nome="", sorte=random, onde=None):
    """
    A cena do vídeo: a que o próprio produto é (a_do_produto); das que a IA disse que combinam (textos["cenas"]), a feita do produto
    (SO_NO_PRODUTO) ou a que está há mais tempo sem aparecer; sem elas, a das palavras dele ou uma sorteada; e nunca a do vídeo
    anterior. onde: o produto no 1º quadro (px); sem ele num lugar que a luz alcança, o holofote fica de fora. As de um tipo de produto
    só (SO_NO_PRODUTO: o livro no que tem folhas, a onda no que é de praia, o cadarço no tênis) não vão nos outros, nem com a escolha da
    IA, e as de um lugar da casa (SO_COM_MOTIVO) não entram no sorteio nem no que se usa no corpo (de_usar). As PELA_FRASE, que quem
    diz se servem é a frase, entram na vez das que a IA deu ou, sem elas, das que vêm das palavras. Com o texto do criador atrás da
    frase (do_criador_no_comeco), só as que tapam o quadro inteiro (TAPAM_TUDO). O calçado de outra tira (OUTRA_TIRA) fica sem a palmilha,
    que é desenhada com a dele.
    """
    podem = [cena for cena in (TAPAM_TUDO if do_criador_no_comeco(textos) else CENAS)
             if cena != PALMILHA or (textos or {}).get("tira") != OUTRA_TIRA]
    frase = (textos or {}).get("gancho")
    outras = [cena for cena in podem if (cena != HOLOFOTE or a_luz_alcanca(onde))
              and (cena not in SO_NO_PRODUTO or SO_NO_PRODUTO[cena](nome, frase))
              and not _no_corpo(cena, nome, frase)]
    sorte.shuffle(outras)
    da_ia, da_palavra = [cena for cena in (textos or {}).get("cenas") or () if cena in outras], pelas_palavras(nome, frase)
    pela_frase = [cena for cena in PELA_FRASE if cena in outras]
    grupos = [[cena for cena in (a_do_produto(nome, frase),) if cena in outras], [cena for cena in da_ia if cena in SO_NO_PRODUTO],
              da_ia and da_ia + pela_frase, [cena for cena in (da_palavra, TAMBEM.get(da_palavra), *pela_frase) if cena in outras],
              [cena for cena in outras if cena not in SO_COM_MOTIVO]]

    def andar(dados):
        usadas = list(dados.get("usadas") or [])
        # Há quantos vídeos cada uma apareceu; a que nunca apareceu vem antes, e, no empate, vale a ordem da IA.
        ha_quanto = {cena: vezes for vezes, cena in reversed(list(enumerate(reversed(usadas))))}
        for grupo in grupos:
            livres = [cena for cena in grupo if ha_quanto.get(cena) != 0]
            if livres:
                cena = max(livres, key=lambda c: ha_quanto.get(c, USADAS_GUARDADAS))
                break
        dados["usadas"] = (usadas + [cena])[-USADAS_GUARDADAS:]
        return cena
    try:
        return db.atualizar_config(CHAVE, andar)
    except Exception as e:
        logger.warning(f"⚠️ [Cena da frase] As últimas cenas não foram lidas: {type(e).__name__}")
        return next(grupo for grupo in grupos if grupo)[0]


def quadro_serve(png):
    """O 1º quadro mostra alguma coisa? (nem preto, nem de uma cor só: o vídeo que abre com um fade)"""
    import io

    from PIL import Image, ImageStat
    try:
        imagem = Image.open(io.BytesIO(png or b"")).convert("L").crop((72, 128, 648, 1152))
    except Exception:
        return False
    medida = ImageStat.Stat(imagem)
    return medida.mean[0] >= 22 and medida.stddev[0] >= 9


# --- O som ---

PASTA_DOS_SONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "midia", "estilos", "sons")
# O som da revelação de cada cena: (o arquivo, quanto antes dela ele começa, o volume). Fica uns 6 dB abaixo da música.
SONS = {LUZ: ("clique", 0.01, 0.62), CORTINA: ("pano", 0.16, 0.50), EMBACADO: ("sopro", 0.10, 0.42),
        HOLOFOTE: ("sopro", 0.10, 0.42), CORTE: ("lamina", 0.0, 0.60), CAIXA: ("caixa", 0.0, 0.46), LIVRO: ("livro", 0.0, 0.44),
        ZIPER: ("ziper", 0.0, 0.42), PERSIANA: ("persiana", 0.0, 0.32), AZULEJO: ("azulejo", 0.0, 0.40),
        TECIDO: ("tecido", 0.25, 0.44), FOGOS: ("fogos", 1.36, 0.50), ONDA: ("onda", 0.45, 0.40),
        VISEIRA: ("viseira", 1.30, 0.42), GIZ: ("lousa", 1.40, 0.42), PORTA: ("porta", 0.34, 0.50),
        NUVENS: ("nuvens", 0.90, 0.44), FOLHINHA: ("folhinha", 1.42, 0.46), MOSTRADOR: ("mostrador", 1.335, 0.42),
        FOCO: ("foco", 0.60, 0.22), VAPOR: ("vapor", 0.0, 0.30), CADARCO: ("cadarco", 0.0, 0.44), PALETO: ("paleto", 0.0, 0.42),
        SEDA: ("seda", 0.0, 0.40), PLASTICO: ("plastico", 0.55, 0.42), FAROL: ("farol", 0.52, 0.50),
        TECLADO: ("teclado", 2.50, 0.46), CADERNO: ("caderno", 0.0, 0.44), LENCOL: ("lencol", 0.02, 0.48),
        BUSCA: ("busca", 2.50, 0.52), CONVERSA: ("conversa", 2.00, 0.46), CAMARIM: ("camarim", 1.42, 0.44),
        AGUA: ("agua", 1.50, 0.46), PALMILHA: ("palmilha", 1.30, 0.46), VENTILADOR: ("ventilador", 0.75, 0.46),
        GAVETA: ("gaveta", 0.30, 0.48), GELADEIRA: ("geladeira", 0.30, 0.48), CLIMATIZADOR: ("climatizador", 0.55, 0.44),
        TABUA: ("tabua", 1.40, 0.46)}
FIM_NA_BATIDA = 0.03                    # s: a do próprio vídeo acaba na batida em que ele continua
# Sem a cena, a foto do começo leva só a música, e o vídeo entra com este som.
SEM_CENA, SOM_DO_VIDEO_ENTRANDO, ABRE_ANTES_DO_VIDEO = "", ("sopro", 0.10, 0.30), 0.10


def _comando_do_som(cena, revela, duracao, destino, base=None, desde=0.0):
    """
    O ffmpeg do som da cena, já no volume em que ele vai: só o som da revelação ou, com a base ({"arquivo", "de", "ganho_db",
    "ate_db", "passa"}), a música por baixo, abafada até a revelação. ate_db: o volume com que ela segue no vídeo; passa: os
    segundos em que ela segue vídeo adentro, por cima do começo baixinho da música dele (videos.emenda_da_musica). desde: o segundo
    antes do qual o som da revelação não toca (no teclado, o da 1ª letra: o começo do arquivo, que sobra, sai).
    """
    nome, antes, volume = SONS.get(cena, SOM_DO_VIDEO_ENTRANDO)
    sobra = max(0.0, desde - (revela - antes))
    atraso = round(max(0.0, revela - antes + sobra) * 1000)
    preparo = "aresample=44100,aformat=channel_layouts=stereo"
    entradas = ["-i", os.path.join(PASTA_DOS_SONS, f"{nome}.flac")]
    # Depois do corte, os tempos são contados de novo no fim: sem isso, o amix perde o silêncio que o adelay põe na frente.
    corta = f"atrim=start={sobra:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.004," if sobra else ""
    conta = ",asetpts=N/SR/TB" if sobra else ""
    filtros, vozes = [f"[0:a]{preparo},{corta}volume={volume},adelay={atraso}|{atraso}{conta}[efeito]"], "[efeito]"
    inteiro = duracao + (float(base.get("passa", 0.0)) if base else 0.0)
    if base:
        entradas += ["-i", base["arquivo"]]
        segue = float(base.get("ate_db", base["ganho_db"])) - float(base["ganho_db"])
        filtro = (f"[1:a]{preparo},atrim=start={max(0.0, base['de']):.3f},asetpts=PTS-STARTPTS,aloop=loop=-1:size=2000000000,"
                  f"atrim=0:{inteiro:.3f},asetpts=PTS-STARTPTS,volume={base['ganho_db']:.2f}dB,afade=t=in:d=0.12")
        if "passa" in base:
            filtro += f",afade=t=out:st={inteiro - FIM_NA_BATIDA:.3f}:d={FIM_NA_BATIDA}"
        elif abs(segue) > 0.5:
            filtro += (f",volume=eval=frame:volume='pow(10\\,{segue:.2f}*min(1\\,max(0\\,(t-{revela:.3f})/"
                       f"{max(0.1, duracao - revela):.3f}))/20)'")
        filtros += [filtro + "[musica]", videos.abafar_ate(revela, "[musica]", "[base]", base["arquivo"])]
        vozes += "[base]"
    filtros.append(f"{vozes}amix=inputs={2 if base else 1}:normalize=0:duration=longest,apad=whole_dur={inteiro:.3f},"
                   f"atrim=0:{inteiro:.3f},alimiter=limit={videos.PICO_DO_SOM}:level=disabled[som]")
    return (["ffmpeg", "-v", "error", "-y"] + entradas + ["-filter_complex", ";".join(filtros), "-map", "[som]", "-ar", "44100",
            "-c:a", "pcm_s16le", destino])


def fazer_o_som(cena, revela, duracao, destino, base=None, desde=0.0):
    """O som da cena (_comando_do_som) em destino; False quando não saiu, e ela vai muda."""
    for tentativa in ([base, None] if base else [None]):
        try:
            feito = subprocess.run(_comando_do_som(cena, revela, duracao, destino, tentativa, desde), capture_output=True,
                                   timeout=60)
            if not feito.returncode and os.path.exists(destino):
                return True
        except (OSError, subprocess.SubprocessError):
            pass
    return False


def som_da_foto(segundos, pasta, base):
    """
    O som da foto do começo no vídeo que vai sem a cena: a música da base, que abre quando o vídeo entra (_comando_do_som).
    Devolve o arquivo, na pasta, ou None sem a base ou sem o som.
    """
    destino = os.path.join(pasta, "foto.wav")
    if not base or not fazer_o_som(SEM_CENA, segundos - ABRE_ANTES_DO_VIDEO, segundos, destino, base):
        return None
    return destino


# --- A cena ---

def desenhar(plano, destino, espera=LIMITE_DO_DESENHO):
    """A cena do plano, sem som, em destino, num processo à parte (desenho_da_cena.py). Devolve "" ou o porquê fixo."""
    programa = os.path.join(os.path.dirname(os.path.abspath(__file__)), "desenho_da_cena.py")
    caminho = destino + ".json"
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(plano, arquivo, ensure_ascii=False)
    try:
        feito = subprocess.run(["nice", "-n", "5", sys.executable, programa, caminho, destino], capture_output=True, timeout=espera)
    except subprocess.TimeoutExpired:
        return DESENHO_LENTO
    except OSError:
        return SEM_O_DESENHO
    finally:
        os.remove(caminho)
    if feito.returncode or not os.path.exists(destino):
        erro = (feito.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        logger.warning(f"⚠️ [Cena da frase] O desenho falhou: {(erro or ['sem motivo'])[-1][:200]}")
        return SEM_O_DESENHO
    return ""


def fazer(quadro, frase, cena, pasta, cor=None, centro=None, base=None, da_foto=0.0, nome="", tira=None, seta=None):
    """
    A cena pronta na pasta, para o videos.com_foto_e_miniatura: {"video", "som", "segundos", "revela", "cena", "frase"}, ou o
    porquê fixo (texto) de ela não sair. quadro: o 1º quadro do vídeo na tela (PNG); cor: a do produto (RGB); centro: onde o
    produto está (px de 720x1280); base: a música da cena (_comando_do_som); da_foto: os segundos da foto do começo, que o som
    da cena cobre também, antes dela ("desde_a_foto"); nome: o do produto, que diz se o farol é o de um carro (de_carro) e se a água é a de
    uma piscina (de_piscina), e se o aparelho é um ar-condicionado (so_de_ar); tira: a do calçado aberto, pela IA (de_dedo); seta: o lugar da
    seta vermelha do app (x1, y1, x2, y2, em px de 720x1280), em que a frase nunca encosta.
    """
    if not quadro_serve(quadro):
        return QUADRO_RUIM
    revela, duracao = tempos(frase, cena)
    caminho = os.path.join(pasta, "cena_quadro.png")
    with open(caminho, "wb") as arquivo:
        arquivo.write(quadro)
    video, som = os.path.join(pasta, "cena.mp4"), os.path.join(pasta, "cena.wav")
    do_que_e = {FAROL: ("carro", de_carro(nome, frase)), AGUA: ("piscina", de_piscina(nome, frase)),
                PALMILHA: ("dedo", de_dedo(nome, tira)), CLIMATIZADOR: ("so_de_ar", so_de_ar(nome))}.get(cena, ("", False))
    porque = desenhar({"quadro": caminho, "cena": cena, "cor": list(cor) if cor else None, "centro": list(centro) if centro else None,
                       "frase": partes_da_frase(frase), "revela": revela, "duracao": duracao, "seta": list(seta) if seta else None,
                       **({do_que_e[0]: True} if do_que_e[1] else {})}, video)
    if porque:
        return porque
    desde = da_foto + (revela - teclas_da_frase(partes_da_frase(frase))[0] if cena in DIGITADAS else 0.0)
    feito = fazer_o_som(cena, da_foto + revela, da_foto + duracao, som, base, desde)
    return {"video": video, "som": som if feito else None, "segundos": duracao, "revela": revela, "cena": cena, "frase": frase,
            "desde_a_foto": bool(feito and da_foto)}


def registrar(cena):
    """O registro da cena que saiu, ou do porquê (texto fixo) de o vídeo ir sem ela."""
    if isinstance(cena, dict):
        registro_processos.registrar("shopee_video", PROCESSO, NOMES[cena["cena"]], f"{cena['segundos']:.1f} s", ok=True)
    else:
        registro_processos.registrar("shopee_video", PROCESSO, SEM_A_CENA, cena, ok=False if cena in FALHAS else None)


# Quantos segundos a cena pôs em cada vídeo pronto, para a conferência dele (olhar_critico) não tomar a cena por defeito.
VIDEOS_LEMBRADOS = 20
_com_a_cena = OrderedDict()
_trava = threading.Lock()


def lembrar(video, segundos):
    marca = videos.marca_do_arquivo(video)
    if marca is None:
        return
    with _trava:
        _com_a_cena[marca] = segundos
        while len(_com_a_cena) > VIDEOS_LEMBRADOS:
            _com_a_cena.popitem(last=False)


def segundos_no(video):
    """Quantos segundos a cena pôs neste vídeo pronto; 0 no que foi sem ela."""
    marca = videos.marca_do_arquivo(video)
    with _trava:
        return _com_a_cena.get(marca, 0.0) if marca is not None else 0.0


def pasta_da_cena(destino):
    """Uma pasta temporária ao lado do destino, para a cena de um vídeo."""
    return tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino)))
