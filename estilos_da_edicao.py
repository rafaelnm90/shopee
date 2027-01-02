"""
Os estilos da edição feitos pelo próprio servidor, sem o Claude (pedido do Rafael de 21/12/2026: o vídeo pronto em 2 a
4 minutos, sem depender do crédito do Claude).

O corpo do vídeo na Zoeira (o meme palavra por palavra, os emojis pulando, a câmera que chega perto e os sons de
comédia) ou no Dinâmico (uma cena por frase, com as passagens de cinema e a legenda grande em duas cores), tirados dos
moldes das edições do Claude que o Rafael aprovou em 21/12. O Normal continua sendo o Editor 2 (edicao_video).

O caminho de um vídeo (corpo):

1. O vídeo tem de servir para um estilo (porque_nao_serve): em pé, de 5 a 75 s, sem texto do criador na maior parte
   dele nem no lugar dos nossos. O que não serve vai com a edição normal.
2. A IA vê o vídeo e marca o que só ela enxerga (marcas_da_ia): as palavras fortes, os emojis, onde está o produto a
   cada momento, se já há música e, no vídeo em que ninguém fala do produto, os textos curtos, escritos com a imagem de cada
   momento na mão (textos_dos_momentos). Sem a resposta dela, os textos que o robô já tem.
3. O plano (plano_do_video): cada texto, emoji, chegada da câmera, passagem e som, com o tempo e o lugar, só em números.
4. A conta do plano (defeitos_do_plano): dois textos juntos, letra encostando em letra ou texto fora do lugar mandam o
   vídeo para a edição normal, antes de desenhar. Depois, o desenho, num processo à parte (desenho_dos_estilos), e o som
   por cima (juntar_o_som).
5. Por cima do corpo, a capa, a miniatura, a seta e a chamada do robô (edicao_video.editar_para_postar).

Nada entra duas vezes: a música só no vídeo sem música, e baixa por baixo da voz; a legenda é a da fala que o robô já
ouviu; e a voz de quem fala do produto fica sempre como veio (P446 1). O estilo de cada vídeo é sorteado, sem repetir o
do anterior, ou é o que a pessoa escolheu (estilo_da_vez).

Usado por: edicao_video.editar_para_postar (com estilo), em todo vídeo que o modo assistente manda, o pedido na hora (P447
1) e o do horário, e video_ia.yml (as amostras, só para o Claude ver).

    python3 estilos_da_edicao.py amostras     no servidor: cada estilo com e sem fala, nos casos do Claude
"""
import contextvars
import json
import logging
import math
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

import caixinha_do_titulo
import cena_da_frase
import db
import promessas
import registro_processos
import rostos
import videos

logger = logging.getLogger("Estilos")

NORMAL, ZOEIRA, DINAMICO = "normal", "zoeira", "dinamico"
ESTILOS = (NORMAL, ZOEIRA, DINAMICO)
NOMES = {NORMAL: "Normal", ZOEIRA: "Zoeira", DINAMICO: "Dinâmico"}
# Ligados em 22/12/2026 (P447 1): o vídeo pedido na hora, no Quero um vídeo 🎬 e no Enviar 1 Agora 📤, e o do horário do
# modo assistente saem num deles, por sorteio (assistente_shopee_video._estilo_da_vez). Desligados, vão com a edição
# normal, sem nada disso. Decisão do Rafael: DECISOES.md, Trabalho com o Claude
LIGADO = True
CHAVE = "estilos_da_edicao"         # o último estilo e a última letra, para não repetir
PROCESSO = "edição do vídeo: estilo do servidor"
NORMAL_NO_LUGAR, NAO_SAIU = "a edição normal no lugar", "o estilo não saiu"

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "midia", "estilos")
# Emoji de duplo sentido (o rosto com calor, de língua para fora) não entra na pasta: a IA o punha em roupa de criança.
EMOJIS = tuple(sorted(os.path.splitext(nome)[0] for nome in os.listdir(os.path.join(PASTA, "emojis"))
                      if nome.endswith(".png"))) if os.path.isdir(os.path.join(PASTA, "emojis")) else ()
# No produto de bebê ou de criança, só os desta lista, que não têm outra leitura (22/12: DECISOES.md, Shopee Vídeo).
EMOJIS_DE_CRIANCA = tuple(nome for nome in EMOJIS if nome in {
    "arco_iris", "bebe", "bicicleta", "bola", "brilhos", "cachorro", "casa", "cem", "certo", "estrela", "flor", "gato",
    "joinha", "lapis", "livro", "mochila", "ok", "palmas", "paleta", "patinha", "presente", "sol", "sorriso", "trofeu",
    "urso"})
_DE_CRIANCA = re.compile(r"\b(infantil|infantis|juvenil|juvenis|crian[cç]as?|beb[eê]s?|baby|babies|kids?|menin[oa]s?|"
                         r"rec[eé]m[- ]nascid[oa]s?|maternidade|fraldas?|enxoval|escolar(?:es)?|brinquedos?)\b", re.IGNORECASE)

# O vídeo que serve para um estilo: em pé (9:16, com folga) e de uma duração que o desenho faz em poucos minutos.
PROPORCAO, FOLGA_DA_PROPORCAO = 9 / 16, 0.03
DURACAO_DO_ESTILO = (5.0, 75.0)
LIMITE_DO_DESENHO = 420             # s, com o servidor ocupado; passou disso, a edição normal

# O lugar dos textos, em px do vídeo de 720x1280: abaixo da miniatura e da caixa da chamada do robô, que vão até uns
# 26% da altura, e acima da plaquinha da seta (edicao_video.CAIXA_DAS_SETINHAS), com folga: o texto colado nela parece
# um texto só (lições 47 e 60 do licoes_edicao.md).
TOPO, PE = 372, 672
FOLGA_DO_ALTO = 6
LARGURA_DOS_TEXTOS = 600
MEIO = 360
CENTROS = (478, 528, 578)           # o centro do bloco, do mais alto ao mais baixo; o do meio, na falta de motivo
# No comercial feito com a foto do anúncio (comercial_da_foto), o produto fica no meio da tela do começo ao fim, bem onde os
# textos iriam. Eles vão no alto, entre a barra de busca do app e ele, ao lado da miniatura (edicao_video.caixa_do_alto), na letra
# que cabe ali em duas linhas. A câmera do comercial deixa esse lugar livre, e a do estilo quase não chega perto. Análise e pedido
# do Rafael de 25/12/2026: DECISOES.md, Shopee Vídeo.
TOPO_NO_COMERCIAL, PE_NO_COMERCIAL, LETRA_NO_COMERCIAL = 144, 330, 0.8
PERTO_NO_COMERCIAL, LETRA_MINIMA_NO_COMERCIAL = 1.04, 50
# Os textos curtos dos outros vídeos também vão para o alto quando o produto enche o lugar de sempre deles e o alto está livre
# (_no_alto): num exemplo de 27/12/2026, "O visor é nítido" tapava o visor do relógio, com a parede vazia em cima. Os dois lugares, em
# px de 720x1280 (o do alto até onde a câmera do estilo traz a imagem), quanto desenho a mais o de sempre precisa ter, o mínimo para
# haver algo ali e quantos quadros a conta olha. Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
LUGAR_DE_SEMPRE, LUGAR_DO_ALTO = (110, 390, 610, 620), (64, 144, 463, 360)
MAIS_CHEIO, TEM_ALGO, QUADROS_OLHADOS, PARTE_DO_ALTO_OCUPADO = 1.2, 5.0, 24, 1 / 3
ABAIXO_DO_ALTO = 110                # px: o emoji da Zoeira continua embaixo do texto, também com ele no alto
# px entre os textos e ela, porque o contorno da letra passa um pouco da medida; e a menor letra ali, para a palavra comprida caber.
FOLGA_DA_MINIATURA, MENOR_AO_LADO_DELA = 14, 28
MENOR_DO_RESTO = 38                 # px: o resto da frase da Zoeira, no alto, com menos que isso vai em duas linhas
PARTE_COBERTA_PELO_CRIADOR = 0.35   # do tempo: com o criador nesse lugar mais que isso, a edição normal

# As letras de cada estilo (todas livres: midia/estilos/LICENCAS.md). maiusculas: a palavra inteira em CAIXA ALTA.
LETRAS = {
    ZOEIRA: ({"arquivo": "Anton-Regular.ttf", "maiusculas": True, "espaco": 0.75},
             {"arquivo": "Bangers-Regular.ttf", "maiusculas": True, "espaco": 1.0},
             {"arquivo": "LuckiestGuy-Regular.ttf", "maiusculas": True, "espaco": 0.9}),
    DINAMICO: ({"arquivo": "Fredoka.ttf", "variacao": "Bold", "maiusculas": False, "espaco": 1.0},
               {"arquivo": "Poppins-ExtraBold.ttf", "maiusculas": False, "espaco": 1.0},
               {"arquivo": "LuckiestGuy-Regular.ttf", "maiusculas": True, "espaco": 0.9}),
}
BRANCO = (255, 255, 255)
# Os degradês da palavra forte (de cima, de baixo e o contorno escuro): amarelo-laranja, rosa-lilás, azul-ciano e
# verde-limão. LONGE_DO_PRODUTO: a parte da volta das cores que separa o degradê da cor do produto.
LONGE_DO_PRODUTO = 0.13
DEGRADES = (((255, 222, 60), (255, 138, 20), (52, 24, 4)), ((255, 126, 200), (150, 90, 246), (38, 14, 70)),
            ((110, 226, 255), (40, 130, 255), (8, 24, 70)), ((206, 255, 96), (60, 200, 90), (10, 44, 20)))
PRETO = (0, 0, 0)

# O tamanho das letras (px em 720x1280): a palavra forte, as outras do bloco e o bloco sem palavra forte.
TAMANHOS = {ZOEIRA: (100, 60, 78), DINAMICO: (88, 88, 88)}
MENOR_LETRA = 40
# De uma linha à seguinte, em vezes o tamanho da letra; o contorno, do mesmo jeito (o do desenho_dos_estilos); a folga,
# em px, entre o que se vê de uma linha e da outra; e a letra do Dinâmico em que a frase comprida passa a três linhas.
ESPACO_DA_LINHA = {ZOEIRA: 1.16, DINAMICO: 1.10}
CONTORNO_POR_TAMANHO, ENTRE_AS_LINHAS = 0.085, 2
LETRA_EM_TRES_LINHAS = 70
LETRAS_DO_BLOCO, PALAVRAS_DO_BLOCO = {ZOEIRA: 24, DINAMICO: 24}, 6
# A frase que se parte bem em duas linhas pode ter um pouco mais: "ESSA PISCINA / DE 5.200 LITROS" não separa o número do que ele conta.
A_MAIS_EM_DUAS_LINHAS, LETRAS_DA_LINHA = 4, 15
LETRAS_IDEAIS = 15
# Além das de ligação, as palavras que ficam penduradas no fim de um bloco: pedem a seguinte.
PEDEM_A_SEGUINTE = {"é", "são", "foi", "era", "tá", "tem", "ele", "ela", "eles", "elas", "eu", "você", "a", "esse", "essa",
                    "este", "esta", "isso", "seu", "sua", "meu", "minha", "muito", "muita", "mais", "bem", "super", "tão",
                    "só", "já", "não", "nem", "se", "como", "quando", "onde", "mas", "pro", "ainda", "até", "cada", "todo",
                    "toda", "olha", "vai", "pode", "fica", "qualquer", "outro", "outra", "dois", "duas", "três", "quatro",
                    "cinco", "seis", "sete", "oito", "nove", "dez", "doze", "quinze", "vinte", "trinta", "cem", "mil", "meia"}
COMECA_NA_LIGACAO = 0.2             # o desconto do bloco que começa em "com", "e", "para"...
# Menos no "de", que é do nome dito antes dele: "ESSE CONJUNTO" e, no bloco seguinte, "DE TAÇAS DEIXA SUA MESA" (amostra de 28/12/2026).
DO_NOME_DE_ANTES = {"de", "do", "da", "dos", "das"}
PAUSA_QUE_SEPARA = 0.45             # s sem fala: o bloco seguinte começa outro
FICA_DEPOIS_DA_FALA = 0.45          # s que o bloco fica na pausa, para dar tempo de ler
ADIANTA = 0.05                      # a palavra aparece um tiquinho antes de ser dita
# O bloco com menos que isto na tela não dá para ler: as palavras ditas depressa vão juntas no mesmo (RAPIDO_DEMAIS no
# custo). O texto nunca fica além do começo do seguinte: um de cada vez na tela. Pedido do Rafael (23/12/2026, 22h11):
# DECISOES.md, Shopee Vídeo.
MINIMO_DO_BLOCO, RAPIDO_DEMAIS = 0.45, 2.5
# A última palavra que mal aparece antes de o bloco sair ("COM 3 METROS", com o METROS na tela por 0,25 s, no vídeo da piscina que o
# Rafael mandou, 27/12/2026, 19h19): o bloco acaba noutra palavra ou leva a seguinte junto.
A_ULTIMA_PALAVRA_FICA, MAL_APARECE = 0.42, 0.35
O_CURTO_FICA = 4.5                  # s: o texto curto do vídeo sem fala sai, mesmo sem outro depois dele
# A caixinha no lugar do título do criador (caixinha_do_titulo, P480 1), em s: o máximo sem um texto nela; o vão entre dois textos em que
# dá tempo de ler outro com calma; o mínimo de cada um; e o que se perde de um para o outro.
CAIXINHA_VAZIA, VAO_PARA_OUTRO, O_DELA_FICA, DE_UM_AO_OUTRO = 1.2, 2.0, 1.6, 0.3
# s: sem a caixinha, o trecho sem nada para ler que já pede um texto, quanto o texto espera para entrar nele e quanto fica
# (sem_um_vao_comprido).
VAO_SEM_NADA, ENTRA_NO_VAO, O_DO_VAO_FICA = 4.0, 0.5, 3.2

# O ritmo de cada estilo.
CAMERA_ATE = 1.05
CHEGA_PERTO, FICA_PERTO, ENTRE_AS_CHEGADAS = 1.13, 0.85, 2.6
CENA_MINIMA, CENA_MAXIMA = 1.7, 4.2
PASSAGENS = (("chicote", 0.134), ("zoom", 0.167), ("chicote_cima", 0.134), ("luz", 0.267))
ENTRE_OS_EMOJIS, MAXIMO_DE_EMOJIS = 1.3, 6
NOTAS_DO_SUSPENSE, PASSO_DO_SUSPENSE, FICA_DO_SUSPENSE = (0.0, 0.26, 0.52), 0.13, 0.42

# O som: o volume de cada efeito (RMS de 0,3 s, medido, em dB) e quanto ele fica abaixo da voz ou, sem ela, da música
# (os volumes das edições aprovadas: lições 3, 33, 39 e 43). A referência é a das músicas do robô, -16 LUFS.
VOLUME_DOS_SONS = {"pop": -13.8, "whoosh": -17.3, "impacto": -11.5, "sting": -10.6, "scratch": -11.4, "boing": -9.8,
                   "badumtss": -13.4, "kaching": -13.4}
ABAIXO_DA_VOZ = {"pop": -10, "whoosh": -9, "impacto": -7, "sting": -10, "scratch": -10, "boing": -11, "badumtss": -10,
                 "kaching": -9}
ABAIXO_DA_MUSICA = {"pop": -10, "whoosh": -5, "impacto": -2, "sting": -3, "scratch": -4, "boing": -6, "badumtss": -3,
                    "kaching": -4}
REFERENCIA = -16.0
MUSICA_COM_VOZ, MUSICA_SOB_A_VOZ, RAMPA = -2.0, -9.0, 0.15      # dB: nas pausas e por baixo de cada fala
SOM_DE_FUNDO_COM_MUSICA = -10.0     # dB: o barulho da cena, sem ninguém falando do produto, por baixo da música
LIMITE_DO_PICO = 0.79
# Com o fundo das pausas a menos disto da voz, já há algo tocando (ou barulho demais): a nossa música não entra.
FUNDO_JA_CHEIO = 12.0
# E, com o silêncio entre as palavras a mais disto abaixo da voz, não há música nenhuma, mesmo que a IA diga que há: nas
# amostras de 22/12/2026, ela ouviu música em 2 vídeos que só tinham a fala (o silêncio ficava uns 27 dB abaixo).
FUNDO_VAZIO = 22.0
PAUSA_CURTA = 0.15                  # s entre uma palavra e a seguinte: já dá para ouvir o que toca por baixo
VOZ_IRREGULAR = 12.0                # dB entre a parte alta e a baixa da voz: o compressor leve entra antes


# --- O estilo da vez ---

def estilo_da_vez(pedido="", dos=ESTILOS):
    """O estilo pedido ou, sem ele, um sorteado entre os outros, nunca o do vídeo anterior."""
    def andar(dados):
        opcoes = [e for e in dos if e != dados.get("ultimo")] or list(dos)
        dados["ultimo"] = pedido if pedido in dos else random.choice(opcoes)
        return dados["ultimo"]
    return db.atualizar_config(CHAVE, andar) or (pedido if pedido in dos else random.choice(dos))


def _letra_da_vez(estilo):
    """A letra do estilo, uma depois da outra, para dois vídeos seguidos não terem a mesma."""
    def andar(dados):
        vez = int(dados.get(f"letra_{estilo}") or 0) % len(LETRAS[estilo])
        dados[f"letra_{estilo}"] = vez + 1
        return vez
    return LETRAS[estilo][db.atualizar_config(CHAVE, andar) or 0]


def _cores_da_palavra_forte(rgb, sorte=random):
    """
    (de cima, de baixo, contorno) da palavra forte: um dos DEGRADES longe da cor do produto, que fica quase sempre
    atrás do texto (o azul sumia num frasco azul), com o contorno num tom quase preto da cor dele. O produto sem tom
    (preto, branco, cinza, bege) combina com qualquer um.
    """
    import colorsys
    tom, saturacao, _brilho = colorsys.rgb_to_hsv(*(c / 255 for c in rgb)) if rgb else (0, 0, 0)
    if saturacao < 0.35:
        return sorte.choice(DEGRADES)

    def longe(degrade):
        # As duas pontas: com a de cima na cor do produto, metade da letra some nele (o rosa num kit rosa, 22/12/2026).
        tons = [colorsys.rgb_to_hsv(*(c / 255 for c in cor))[0] for cor in degrade[:2]]
        return min(min(abs(tom - outro), 1 - abs(tom - outro)) for outro in tons)
    de_cima, de_baixo, _contorno = sorte.choice([d for d in DEGRADES if longe(d) >= LONGE_DO_PRODUTO]
                                                or [max(DEGRADES, key=longe)])
    return de_cima, de_baixo, tuple(round(c * 255) for c in colorsys.hsv_to_rgb(tom, 0.80, 0.22))


# --- O vídeo serve? ---

def _coberto_pelo_criador(por_cima, duracao):
    """A parte do tempo em que algo do criador passa pelo lugar dos nossos textos."""
    import edicao_video
    caixa = (MEIO - LARGURA_DOS_TEXTOS // 2, TOPO, MEIO + LARGURA_DOS_TEXTOS // 2, PE)
    trechos = sorted((max(0.0, c[4]), min(duracao, c[5])) for c in por_cima or ()
                     if len(c) >= 6 and edicao_video._cruza_a_caixa(c, caixa))
    coberto, ate = 0.0, 0.0
    for inicio, fim in trechos:
        coberto += max(0.0, fim - max(inicio, ate))
        ate = max(ate, fim)
    return coberto / duracao if duracao else 0.0


def porque_nao_serve(video, textos, duracao):
    """O porquê fixo de o vídeo ir com a edição normal, ou "" quando ele serve para um estilo."""
    if not textos:
        return "sem os textos da IA"
    if not DURACAO_DO_ESTILO[0] <= duracao <= DURACAO_DO_ESTILO[1]:
        return "a duração do vídeo"
    largura, altura = videos.medidas_na_tela(video)
    if not largura or abs(largura / altura - PROPORCAO) > FOLGA_DA_PROPORCAO:
        return "o vídeo não é em pé"
    if textos.get("texto_no_video") or textos.get("legenda_no_video"):
        return "o vídeo já tem texto próprio na tela"
    if _coberto_pelo_criador(textos.get("por_cima"), duracao) > PARTE_COBERTA_PELO_CRIADOR:
        return "o criador pôs algo no lugar dos nossos textos"
    return ""


# --- As marcas da IA ---

LIMITE_DO_TEXTO_CURTO = 34              # o que o pedido diz à IA; a que passa um pouco ainda cabe em 3 linhas, com tempo de ler
MAXIMO_DO_TEXTO_CURTO, TEMPO_DO_COMPRIDO = 42, 2.2          # letras; s na tela para o que passa do LIMITE_DO_TEXTO_CURTO
LETRAS_POR_SEGUNDO = 20                 # o que se lê sem correr: o texto que fica pouco na tela é menor que o LIMITE_DO_TEXTO_CURTO
_REGRAS_DA_ZOEIRA = (
    "O tom é o dos memes brasileiros de internet: engraçado e leve, de quem se reconhece na situação. Conte uma "
    "historinha: o perrengue do dia a dia, o produto chegando e o arremate engraçado. ")
# A historinha de quem comprou, e não o comercial: pedidos como num comercial, os textos do chinelo de 23/12 saíram
# "Estilo que marca", "Detalhes de qualidade" e "Feito para durar", que servem para qualquer produto (curso 25, aula 318).
# O 1º é a frase do começo que o robô já escolheu (edicao_video.opcoes_da_frase_do_comeco), quando cabe. Nem o inventário
# do que se vê: no chinelo de 24/12, com uma cor em cada corte, saíram "Azul vivo muito lindo" e "Mostra a sola inteira".
# O verbo que a IA aponta em cada texto é conferido (_com_verbo). Decisão do Claude pela P449 1 (23 e 24/12/2026):
# DECISOES.md, Shopee Vídeo.
_REGRAS_DO_DINAMICO = (
    "O tom é o de uma amiga que comprou e está mostrando, com energia, numa historinha curta. O 1º texto é o que faz a "
    "pessoa parar de rolar o feed: o incômodo que ela conhece ou a surpresa. Os do meio dizem, com verbo, o que ela ganha "
    "com o que a imagem mostra naquele momento (ex.: \"Dobra inteiro e volta\", \"Cabe na gaveta cheia\"). O último é o "
    "arremate. Cada texto só serve para este produto: nada de elogio que cabe em qualquer um (\"Estilo que marca\", "
    "\"Detalhes de qualidade\", \"Feito para durar\"), nem de descrever a imagem, que a pessoa já está vendo (\"Azul vivo "
    "muito lindo\", \"Mostra a sola inteira\"). Com várias cores ou modelos no vídeo, diga com o que cada um combina ou "
    "quem vai gostar dele. Todo texto tem um verbo e se lê como se fala, com os artigos (\"A tampa não vaza\", e não "
    "\"Tampa não vaza\"). ")
_NUNCA = (
    "Nunca: preço, desconto, promoção, prazo, garantia, número que o vídeo não mostra, nome de marca, de linha ou de "
    "coleção (nem o que está escrito na embalagem ou no vídeo), promessa de saúde (aliviar dor ou cansaço, massagear, "
    "relaxar o corpo), de resultado no corpo (o cabelo que para de cair ou cresce, a pele que clareia) ou de que o produto "
    "dura (não quebra, não desbota, não escorrega), palavrão, piada com o corpo, a aparência, a idade, a profissão ou "
    "qualquer grupo de pessoas, e piada de enganar, mentir ou passar a perna em alguém (o dono do imóvel, o marido, o chefe). ")


def emojis_do_produto(nome):
    """Os emojis que a IA pode usar no vídeo do produto: todos ou, no de bebê ou de criança, só os EMOJIS_DE_CRIANCA."""
    return EMOJIS_DE_CRIANCA if _DE_CRIANCA.search(str(nome or "")) else EMOJIS


def _pedido_com_fala(estilo, nome, palavras, duracao):
    numeradas = " ".join(f"{i}:{p['texto']}" for i, p in enumerate(palavras))
    return (
        f"Você edita vídeos curtos de produto para o Brasil. Veja o vídeo ({duracao:.0f} s), do produto \"{nome}\". Ele "
        f"vai ganhar a legenda grande da fala, palavra por palavra, no estilo {NOMES[estilo]}. As palavras faladas, com "
        f"o número de cada uma:\n{numeradas}\n\n"
        "Responda só com um JSON com estas chaves:\n"
        "- \"fala\": \"produto\" quando quem fala (na tela ou narrando) fala do produto ou do que o vídeo mostra; "
        "\"conversa\" quando o que se ouve é conversa de fundo, sem relação com ele;\n"
        "- \"musica\": true se já há música tocando no vídeo, mesmo baixinha por baixo da fala; senão, false;\n"
        f"- \"fortes\": os números das palavras que carregam a ideia (o produto, a vantagem, um número, uma emoção), no "
        f"máximo {max(2, len(palavras) // 4)}, nunca uma palavra de ligação;\n"
        "- \"emojis\": até 6 momentos, espalhados, em que um emoji mostra a própria coisa que a palavra diz (o bolo em "
        "\"receitas\", o relógio em \"minutos\"); na dúvida, sem ele (a ampulheta em \"organização\" não diz nada): "
        "[{\"palavra\": número, \"emoji\": nome}], só com estes nomes: " + ", ".join(emojis_do_produto(nome)) + ";\n"
        "- \"arremate\": o número da palavra mais forte do vídeo inteiro;\n"
        + _PEDIDO_DO_LUGAR)


_PEDIDO_DO_LUGAR = (
    "- \"produto\": onde está, na tela, o detalhe do produto que importa em cada momento, um a cada 2 a 4 segundos, do "
    "começo ao fim: [{\"inicio\": segundos, \"x\": de 0 a 100, \"y\": de 0 a 100}] (x: 0 é a esquerda; y: 0 é o alto);\n"
    "- \"rostos\": quando aparece um rosto, o alto e a base dele, em % da altura da tela: [{\"inicio\": segundos, \"fim\": "
    "segundos, \"topo\": 0 a 100, \"base\": 0 a 100}]; sem rosto, [].\n")


# Para o texto acompanhar a imagem no vídeo sem fala, a IA recebe as trocas de cena medidas, também as passagens rápidas: de
# cabeça, ela erra até 2 s, e "O preto combina com tudo" ficou na tela com o chinelo azul (amostra de 24/12/2026).
TROCA_PARA_O_TEXTO, MAXIMO_DE_TROCAS = 0.20, 20


def pedido_das_trocas(video, duracao, uso):
    """A linha do pedido à IA com os segundos em que o vídeo troca de cena (uso: o que fazer com eles); "" sem nenhuma."""
    trocas = cortes_do_video(video, duracao, TROCA_PARA_O_TEXTO)
    if not trocas or len(trocas) > MAXIMO_DE_TROCAS:
        return ""
    return f"As trocas de cena do vídeo, medidas: {', '.join(f'{t:.1f}' for t in trocas)} s. {uso}"


def _pedido_sem_fala(estilo, nome, duracao, quantos, frase="", na_cena=False, trocas=""):
    return (
        f"Você edita vídeos curtos de produto para o Brasil. Veja o vídeo ({duracao:.0f} s), do produto \"{nome}\". "
        f"Ninguém fala do produto nele, e ele vai no estilo {NOMES[estilo]}, com textos curtos na tela. "
        + (_REGRAS_DA_ZOEIRA if estilo == ZOEIRA else _REGRAS_DO_DINAMICO)
        + (f"Antes do vídeo, esta frase abre sozinha na tela: \"{cena_da_frase.com_a_resposta(frase, ' / ')}\". Os textos seguem dela, "
           "sem repeti-la. "
           if frase and na_cena else
           f"O 1º texto é esta frase, e os outros seguem dela: \"{frase}\". " if frase else "") + _NUNCA
        + "Só vale o que o vídeo mostra.\n\nResponda só com um JSON com estas chaves:\n"
        "- \"musica\": true se já há música tocando no vídeo; senão, false;\n"
        f"- \"textos\": {quantos} textos, um depois do outro, do começo ao fim do vídeo, cada um com 2 a 6 palavras "
        f"(até {LIMITE_DO_TEXTO_CURTO} letras), em português certo, sem emoji. Cada texto começa quando aparece na imagem o "
        "que ele diz e acaba antes de isso sair dela: o que fala da cor preta só fica na tela com o preto à vista. "
        + (f"{trocas} " if trocas else "")
        + "[{\"inicio\": segundos, com uma casa decimal, \"fim\": segundos, \"texto\": "
        "\"...\", " + ("\"verbo\": a palavra do texto que é o verbo, " if estilo == DINAMICO else "")
        + "\"forte\": a palavra do texto que fica maior, \"emoji\": um dos nomes abaixo, quando combina, ou \"\"}]; "
        "o último é o arremate, sem mandar comprar;\n"
        "- os nomes dos emojis: " + ", ".join(emojis_do_produto(nome)) + ";\n"
        "- \"suspense\": o segundo em que o detalhe mais curioso do produto aparece de perto, ou null;\n"
        + _PEDIDO_DO_LUGAR)


def _perguntar(video, pedido):
    import edicao_video
    return edicao_video._resposta_da_ia(video, pedido)


def _numero(valor, minimo, maximo):
    """O número da IA dentro do intervalo, ou None."""
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        return None
    return min(max(valor, minimo), maximo) if math.isfinite(valor) else None


def _lugares_do_produto(bruto, duracao):
    """[(início, x, y)] em px, em ordem, do detalhe do produto em cada momento."""
    achados = []
    for item in bruto if isinstance(bruto, list) else []:
        if not isinstance(item, dict):
            continue
        valores = [_numero(item.get("inicio"), 0, duracao), _numero(item.get("x"), 12, 88), _numero(item.get("y"), 12, 85)]
        if None not in valores:
            achados.append((round(valores[0], 2), round(valores[1] * 7.2), round(valores[2] * 12.8)))
    return sorted(achados)


def _rostos(bruto, duracao):
    achados = []
    for item in bruto if isinstance(bruto, list) else []:
        if not isinstance(item, dict):
            continue
        inicio, fim = _numero(item.get("inicio"), 0, duracao), _numero(item.get("fim"), 0, duracao)
        topo, base = _numero(item.get("topo"), 0, 100), _numero(item.get("base"), 0, 100)
        if None not in (inicio, fim, topo, base) and fim > inicio and base > topo:
            achados.append((inicio, fim, round(topo * 12.8), round(base * 12.8)))
    return achados


# As promessas ficam no promessas.py.
PRECO_OU_COMPRA = re.compile(r"r\$|\breais\b|\d+\s*%|\bdesconto|\bpromo|\boferta|\bfrete|\bgr[áa]tis\b|\bgarant|\bbarat|\bcaros?\b"
                             r"|\bpechinch|\bpaguei\b|\bcust(?:a|ou)\b", re.IGNORECASE)
# O que o vídeo não tem como provar: a amostra das 16h41 de 24/12/2026 disse "Veio o sachê de brinde" e "Vem com etiqueta oficial".
SEM_PROVA = re.compile(r"\bbrindes?\b|\boficia(?:l|is)\b|\borigina(?:l|is)\b|\baut[êe]ntic\w+|\bleg[íi]tim\w+", re.IGNORECASE)


def letras_no_tempo(tempo):
    """Quantas letras dá para ler num texto que fica tempo segundos na tela."""
    if tempo >= TEMPO_DO_COMPRIDO:
        return MAXIMO_DO_TEXTO_CURTO
    return min(LIMITE_DO_TEXTO_CURTO, math.floor(tempo * LETRAS_POR_SEGUNDO + 1e-6))


def _comprido(texto, tempo=TEMPO_DO_COMPRIDO):
    """
    O texto curto não cabe na tela, ou não dá para ler em tempo segundos? Ele sai inteiro: cortado, na amostra das 17h02 de
    24/12/2026, virou "Pus tanta alça que pareço" e "O verso esconde todos os meus".
    """
    return len(texto) > letras_no_tempo(tempo)


def _textos_curtos(bruto, duracao, do_produto=(), emojis=EMOJIS, nome=""):
    """
    [{"inicio", "texto", "forte", "emoji"}] do vídeo sem fala, só os certos: em português, sem preço, promessa (nome é o do
    produto: promessas.promessa e sem_prova) nem o nome de uma marca (do_produto: as que a IA viu, edicao_video.marcas_do_produto) e com
    tempo para ler (o seguinte só começa MINIMO_PARA_LER depois). Até a 1ª resposta errada não derruba as outras.
    """
    import edicao_video
    achados = []
    for item in bruto if isinstance(bruto, list) else []:
        if not isinstance(item, dict):
            continue
        inicio = _numero(item.get("inicio"), 0, max(0.0, duracao - 1.2))
        texto = edicao_video._so_letras(str(item.get("texto") or ""), 200)
        if inicio is None or not texto or _comprido(texto) or PRECO_OU_COMPRA.search(texto) or SEM_PROVA.search(texto) \
                or edicao_video.letras_fora_do_portugues(texto) \
                or edicao_video.tem_marca(texto, do_produto) or edicao_video.fala_de_promocao(texto) \
                or promessas.promessa(texto, nome) or promessas.sem_prova(texto, nome, a_imagem_confere=True) \
                or edicao_video.PALAVRAS_GENERICAS & set(edicao_video._sem_acento(texto)):
            continue
        achados.append({"inicio": round(inicio, 2), "texto": texto, "forte": str(item.get("forte") or ""),
                        "emoji": item.get("emoji") if item.get("emoji") in emojis else ""})
        fim = _numero(item.get("fim"), 0, duracao)
        if fim is not None and fim > inicio:
            achados[-1]["fim"] = round(fim, 2)
        if "verbo" in item:
            achados[-1]["verbo"] = str(item["verbo"] or "")
    achados = _com_verbo(sorted(achados, key=lambda t: t["inicio"]))
    certos = []
    for texto in achados:
        if not certos or texto["inicio"] - certos[-1]["inicio"] >= 1.1:
            certos.append(texto)
    return certos


MINIMO_DE_TEXTOS = 4                    # menos que isso, o vídeo fica vazio: os sem verbo ficam
SO_DESCREVEM = {"mostra", "mostram", "aparece", "aparecem", "exibe", "exibem", "destaca", "destacam", "revela", "revelam", "ve",
                "vemos", "mostrei", "segurei", "puxei"}


def _com_verbo(textos):
    """
    Os textos sem os que só descrevem a imagem: os em que a palavra que a IA apontou como verbo não está no texto ou é uma
    das SO_DESCREVEM ("Mostra sola resistente"). Se sobram menos de MINIMO_DE_TEXTOS, ou se a IA não apontou nenhum, vão todos.
    """
    import edicao_video
    certos = [texto for texto in textos if "verbo" not in texto or
              (set(edicao_video._sem_acento(texto["verbo"])) - SO_DESCREVEM) & set(edicao_video._sem_acento(texto["texto"]))]
    return [{chave: valor for chave, valor in texto.items() if chave != "verbo"}
            for texto in (certos if len(certos) >= min(MINIMO_DE_TEXTOS, len(textos)) else textos)]


def _frase_do_comeco(estilo, textos):
    """A frase do começo que o robô escolheu, para abrir o Dinâmico; "" na Zoeira, que conta a história dela, ou se não cabe."""
    frase = (textos or {}).get("gancho") or ""
    return frase if estilo == DINAMICO and len(frase) <= LIMITE_DO_TEXTO_CURTO else ""


def _com_a_frase(frase, curtos):
    """Os textos curtos com a frase do começo no lugar do 1º, com a palavra mais comprida dela em destaque."""
    if frase and curtos:
        curtos[0].update(texto=frase, forte=max((p for p in frase.split() if not _de_ligacao(p)), key=len, default=""))
    return curtos


# A IA também erra a hora do texto por muito: "Dobra inteiro e volta" entrou 13 s antes de alguém dobrar o chinelo (amostra
# de 24/12/2026). Com os quadros do momento de cada texto na mão, ela diz qual não bate e escreve outro, do que aparece ali.
# Cada imagem leva o número dela, e a IA diz o que vê antes de comparar: com 11 imagens soltas e só o veredito, na amostra
# seguinte ela pôs "O chinelo branco estiloso" em cima do preto.
QUADROS_DE_CADA_TEXTO = (0.35, 0.8)     # as partes do tempo da frase da narração em que a imagem é olhada
QUADROS_DA_CONFERENCIA = (0.1, 0.6)     # as do texto na tela: ele já tem de bater com a imagem quando entra
PROMPT_DA_IMAGEM = (
    "As imagens são de um vídeo do produto \"{nome}\". Cada uma tem um número em cima e mostra dois momentos seguidos, enquanto o "
    "texto daquele número está na tela. Os textos:\n{textos}\n\nFaça um número de cada vez. Primeiro, em \"na_imagem\", diga o que "
    "se vê na imagem dele: a cor do produto, a parte que aparece, o que a mão ou a pessoa faz, onde o produto está (na mão, no "
    "pulso, no pé, na mesa) e, quando dá para ver, o cômodo da casa (sala de jantar, quarto, cozinha). Só depois compare com o texto. "
    "\"combina\": false quando ele fala de uma cor, uma parte, uma ação ou um lugar que não está em \"na_imagem\"; true quando "
    "está, e também na frase de opinião ou de sentimento, na piada, no exagero e na comparação (\"Levei a casa inteira pra aula\", na "
    "mochila cheia), que não descrevem a imagem. Quando for false, escreva em \"outro\" o texto "
    "certo para essa imagem: troque só a palavra que não bate, quando dá (\"O preto combina com tudo\", na imagem do azul, vira \"O "
    "azul combina com tudo\"); senão, um novo, no mesmo tom (o engraçado continua engraçado), que diga o que a pessoa ganha com o que "
    "aparece ali, com verbo, e nunca uma etiqueta (\"Estojo solto\", \"Muitas divisórias\") nem uma ordem (\"Toque no pompom\"). "
    "Ele tem de 2 a 6 palavras, até as letras que vêm no fim dele, em português certo, sem emoji, sem elogio que cabe em qualquer "
    "produto (bonito, lindo, estiloso) "
    "e diferente de todos os outros da lista. Em \"forte\", a palavra dele que fica maior. " + _NUNCA + "\n\nResponda só com um "
    "JSON: {{\"textos\": [{{\"numero\": 1, \"na_imagem\": \"...\", \"combina\": true ou false, \"outro\": \"\", \"forte\": \"\"}}]}}, "
    "com um item para cada número.")
PROCESSO_DA_IMAGEM = "edição do vídeo: textos conferidos com a imagem"
COM_A_IMAGEM, SEM_A_CONFERENCIA, AO_PE_DA_LETRA = "conferidos", "sem a conferência", "ao pé da letra, a historinha fica"
ELOGIO_VAZIO = re.compile(r"\b(?:bonit|lind|estilos|maravilhos|incr[ií]ve|perfeit|surpreend|impression|encant|conquist)\w*"
                          r"|\btop\b|\bqualidade\b", re.IGNORECASE)
# As cores que a IA chama de mais de um jeito contam como a mesma (o marrom ela também diz que é caramelo). Fora as que são
# também outra coisa: o creme, o vinho, a laranja, o gelo.
CORES = tuple(re.compile(rf"\b(?:{nomes})\b") for nomes in (
    "branc[oa]s?|cinzas?", "pret[oa]s?|cinzas?|grafite|chumbo", "azu(?:l|is)|marinho", "verdes?", "vermelh[oa]s?",
    "rosa|lilas|rox[oa]s?", "marro(?:m|ns)|caramelo|terracota|beges?|castanhos?", "amarel[oa]s?|dourad[oa]s?"))
# O cômodo da casa, do mesmo jeito: na cortina refeita em 26/12/2026, "Quarto de hotel moderno" foi para a tela em cima de uma
# sala de jantar, e a IA disse que combinava. A comparação ("parece suíte de hotel") não diz onde o produto está. Decisão do
# Claude pela P449 1: DECISOES.md, Shopee Vídeo.
COMODOS = tuple(re.compile(rf"\b(?:{nomes})\b") for nomes in (
    "quartos?|suites?|dormitorios?|closets?", "salas?", "cozinhas?|area gourmet", "banheiros?|lavabos?",
    "varandas?|sacadas?|quintal|quintais|jardi(?:m|ns)|area externa", "escritorios?|home office", "lavanderias?|area de servico",
    "garage(?:m|ns)"))
COMPARA = re.compile(r"\b(?:parec\w+|cara de|jeito de|clima de|igual|tipo)\b")
# E a parte do corpo: "Testei a pulseira no meu pulso" foi para a tela com o relógio ainda na mão (27/12/2026). (o que o texto diz, o
# que a imagem precisa ter): a palavra dele ou alguém com o produto no corpo. Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
_NO = r"\bn[oa]s? (?:meus? |minhas? |seus? |suas? )?"
_COM_O_PRODUTO = r"usando\b|vest(?:e|indo|ida)\b|provando\b"
_ALGUEM = r"mulher|homem|pessoa|modelo|menin[oa]|moca|crianca"      # no vestido e no capacete, quem aparece já está com ele
NO_CORPO = tuple((re.compile(_NO + texto + r"\b(?! d[aeo]s?\b)"), re.compile(rf"\b(?:{imagem}|{_COM_O_PRODUTO})")) for texto, imagem in (
    (r"(?:pulsos?|bracos?)", r"(?:pulsos?|bracos?|antebraco)\b"),          # a "pulseira" na mão não é o pulso
    (r"(?:pes?|tornozelos?)", r"(?:pes?|calca(?:ndo|r)?|pisa(?:ndo|r)?|anda(?:ndo|r)?|caminha\w*|tornozelos?)\b"),
    (r"(?:pescoco|colo)", r"(?:pescoco|colo)\b"), (r"cabeca", r"cabeca|cabelo|testa\b|" + _ALGUEM),
    (r"(?:corpo|cintura)", r"corpo|cintura\b|barriga|quadril|" + _ALGUEM),
    (r"(?:rosto|olhos?|labios?|boca)", r"rosto|face\b|olho|labio|boca\b|bochecha|" + _ALGUEM),
    (r"(?:orelhas?|ouvidos?)", r"orelha|ouvido"), (r"dedos?", r"dedo|maos?\b|unha"), (r"(?:costas|ombros?)", r"costas|ombro")))


def _quais(grupos, texto):
    import edicao_video
    simples = " ".join(edicao_video._sem_acento(texto))
    return {i for i, grupo in enumerate(grupos) if grupo.search(simples)}


def _outra_cor(texto, na_imagem):
    """O texto diz uma cor, e a IA viu outra na imagem dele?"""
    dita, vista = _quais(CORES, texto), _quais(CORES, na_imagem)
    return bool(dita and vista and not dita & vista)


def _outro_comodo(texto, na_imagem):
    """O texto diz que é um cômodo da casa, e a IA viu outro na imagem dele?"""
    dito, visto = _quais(COMODOS, texto), _quais(COMODOS, na_imagem)
    return bool(dito and visto and not dito & visto) and not _quais((COMPARA,), texto)


def _fora_do_corpo(texto, na_imagem):
    """O texto diz que o produto está no corpo de alguém ("no meu pulso"), e a IA não viu isso na imagem dele?"""
    import edicao_video
    dito, visto = (" ".join(edicao_video._sem_acento(t)) for t in (texto, na_imagem))
    return bool(visto) and any(diz.search(dito) and not mostra.search(visto) for diz, mostra in NO_CORPO)


def _de_outra_imagem(texto, na_imagem):
    return _outra_cor(texto, na_imagem) or _outro_comodo(texto, na_imagem) or _fora_do_corpo(texto, na_imagem)


def _imagem_do_texto(quadros, numero, letras=()):
    """
    Os quadros do momento de um texto lado a lado, com o número dele numa faixa branca em cima e, com as letras, a de cada quadro
    no canto da faixa, em cima dele (JPEG, bytes).
    """
    import io
    from PIL import Image, ImageDraw
    faixa = 46
    folha = Image.new("RGB", (sum(q.width for q in quadros) + 6 * (len(quadros) - 1), quadros[0].height + faixa), BRANCO)
    desenho, letra_da_faixa = ImageDraw.Draw(folha), _fonte(LETRAS[ZOEIRA][0], 32)
    desenho.text((10, 2), f"IMAGEM {numero}", font=letra_da_faixa, fill=PRETO)
    x = 0
    for i, quadro in enumerate(quadros):
        folha.paste(quadro, (x, faixa))
        x += quadro.width + 6
        if i < len(letras):
            desenho.text((x - 16, 2), letras[i], font=letra_da_faixa, fill=PRETO, anchor="ra")
    saida = io.BytesIO()
    folha.save(saida, "JPEG", quality=80)
    return saida.getvalue()


def _momentos_na_tela(curtos, duracao):
    """[(início, fim)] em segundos de cada texto na tela: até o seguinte, até a imagem dele sair ou por O_CURTO_FICA."""
    momentos = []
    for texto, seguinte in zip(curtos, curtos[1:] + [{"inicio": duracao}]):
        inicio = texto["inicio"]
        momentos.append((inicio, max(min(texto.get("fim") or duracao, seguinte["inicio"], inicio + O_CURTO_FICA), inicio + 0.6)))
    return momentos


def perguntar_com_as_imagens(video, momentos, duracao, pedido, instantes=None, partes=None):
    """
    O texto que a IA responde ao pedido vendo cada momento do vídeo ([(início, fim)], em segundos): as partes do tempo dele (os
    QUADROS_DE_CADA_TEXTO, sem elas) ou os instantes ({letra: parte do tempo dele}), com a letra de cada um, numa imagem com o
    número (1 em diante). "" sem a resposta dela e None sem os quadros.
    """
    import edicao_video
    partes = tuple((instantes or {}).values()) or partes or QUADROS_DE_CADA_TEXTO
    cada = len(partes)
    quadros = videos.quadros_dos_tempos(video, [min(inicio + (fim - inicio) * parte, duracao - 0.1)
                                                for inicio, fim in momentos for parte in partes])
    if not quadros:
        return None
    imagens = [(_imagem_do_texto(quadros[i * cada:(i + 1) * cada], i + 1, tuple(instantes or ())), "image/jpeg")
               for i in range(len(momentos))]
    return edicao_video._resposta_das_fotos(pedido, imagens)


def _por_numero(itens, quantos):
    """{"1": item} dos itens da resposta da IA, pelo número da imagem de cada um (também o "IMAGEM 3"), sem os de fora da lista."""
    certos = {}
    for item in itens if isinstance(itens, list) else []:
        numero = re.search(r"\d+", str(item.get("numero"))) if isinstance(item, dict) else None
        if numero and 1 <= int(numero.group()) <= quantos:
            certos.setdefault(str(int(numero.group())), item)
    return certos


def ver_as_imagens(video, momentos, duracao, pedido, partes=None):
    """
    O que a IA responde de cada momento do vídeo ([(início, fim)], em segundos), na lista "textos": {"1": resposta}. {} sem a
    resposta dela e None sem os quadros. Também a narração (narracao_shopee_video._com_a_imagem).
    """
    import edicao_video
    resposta = perguntar_com_as_imagens(video, momentos, duracao, pedido, partes=partes)
    if resposta is None:
        return None
    return _por_numero((edicao_video._json_do_texto(resposta) or {}).get("textos"), len(momentos))


def _que_a_imagem_mostra(video, nome, curtos, duracao, do_produto=(), fixo=False, das_imagens=False, diario=None, estilo=None):
    """
    Os textos curtos do vídeo sem fala conferidos com os quadros do momento de cada um: o que a imagem não mostra dá lugar ao
    que a IA escreve do que aparece ali, ou sai quando o novo não serve (_textos_curtos, sem ELOGIO_VAZIO nem repetido). fixo:
    o 1º é a frase do começo, já escolhida. Sem os quadros ou sem a resposta da IA, ficam todos como vieram; sobrando menos de
    2, nenhum: o errado não vai para a tela. das_imagens: a historinha já foi escrita com as imagens na mão (textos_dos_momentos); se a
    IA recusa a metade dela ou mais, está lendo a piada ao pé da letra: num exemplo de 27/12/2026, a da mochila virou "Estojo solto",
    "Muitas divisórias" e "Mochila completa". Aí ela fica, menos o que diz outra cor, outro cômodo ou outro lugar (_de_outra_imagem).
    A linha dela recusada também fica, menos a que narra um gesto que a imagem não mostra (_so_da_mao): em 15 recusas das amostras de 27 e
    28/12/2026, o texto novo era quase sempre pior ("O marrom serve para tudo" virava "Mostro o gloss marrom claro"). Na Zoeira (estilo), a do
    gesto fica quando o novo não serve.
    diario: a lista do textos_dos_momentos, que recebe também uma linha de cada texto conferido (NA_CONFERENCIA), para as amostras.
    """
    olhados = curtos[1:] if fixo else curtos
    if not olhados:
        return curtos
    momentos = _momentos_na_tela(olhados, duracao)
    lista = "\n".join(f"{i}. \"{texto['texto']}\" (até {min(LIMITE_DO_TEXTO_CURTO, letras_no_tempo(fim - inicio))} letras)"
                      for i, (texto, (inicio, fim)) in enumerate(zip(olhados, momentos), 1))
    respostas = ver_as_imagens(video, momentos, duracao, PROMPT_DA_IMAGEM.format(nome=nome, textos=lista), QUADROS_DA_CONFERENCIA)
    if not respostas:
        registro_processos.registrar("shopee_video", PROCESSO_DA_IMAGEM, SEM_A_CONFERENCIA,
                                     SEM_OS_QUADROS if respostas is None else SEM_A_RESPOSTA, ok=None)
        return curtos
    import edicao_video
    certos, trocados, tirados, ficaram = [], 0, 0, 0
    recusados = sum((respostas.get(str(numero)) or {}).get("combina") is False for numero in range(1, len(olhados) + 1))
    ao_pe_da_letra = das_imagens and recusados >= 2 and 2 * recusados >= len(olhados)
    for numero, (texto, (inicio, fim)) in enumerate(zip(olhados, momentos), 1):
        resposta = respostas.get(str(numero)) or {}
        vista = str(resposta.get("na_imagem") or "")
        if diario is not None:
            diario.append([numero, inicio, fim, vista, texto["texto"], f"{NA_CONFERENCIA}: " + (
                "combina" if resposta.get("combina") is not False else f"não combina, {resposta.get('outro') or 'sem outro'}")])
        if (resposta.get("combina") is not False or ao_pe_da_letra) and not _de_outra_imagem(texto["texto"], vista):
            certos.append(texto)
            continue
        if das_imagens and not _so_da_mao(texto["texto"]) and not _de_outra_imagem(texto["texto"], vista):
            certos.append(texto)
            ficaram += 1
            continue
        novo = _textos_curtos([{"inicio": texto["inicio"], "texto": resposta.get("outro"), "forte": resposta.get("forte")}],
                              duracao, do_produto, nome=nome)
        ditos = {outro["texto"].lower() for outro in curtos + certos}
        if novo and novo[0]["texto"].lower() not in ditos and not ELOGIO_VAZIO.search(novo[0]["texto"]) \
                and not SO_DESCREVEM & set(edicao_video._sem_acento(novo[0]["texto"])) \
                and not E_UMA_ORDEM.match(novo[0]["texto"]) and not _so_da_mao(novo[0]["texto"]) \
                and not _de_outra_imagem(novo[0]["texto"], vista) and not _comprido(novo[0]["texto"], fim - inicio):
            certos.append(dict(novo[0], **({"fim": texto["fim"]} if texto.get("fim") else {})))
            trocados += 1
        elif das_imagens and estilo == ZOEIRA and not _de_outra_imagem(texto["texto"], vista):
            certos.append(texto)
            ficaram += 1
        else:
            tirados += 1
    registro_processos.registrar("shopee_video", PROCESSO_DA_IMAGEM, AO_PE_DA_LETRA if ao_pe_da_letra else COM_A_IMAGEM,
                                 (f"{recusados} recusado(s), " if ao_pe_da_letra else "")
                                 + f"{trocados} trocado(s) e {tirados} tirado(s) de {len(olhados)}"
                                 + (f", {ficaram} fica(m)" if ficaram else ""), ok=None)
    prontos = curtos[:1] * bool(fixo) + certos
    return prontos if len(prontos) >= 2 else []


def _sem_repetir_a_frase(frase, curtos):
    """
    Os textos sem o que diz de novo a frase que abriu o vídeo sozinha: "O pé pedia maciez" logo depois de "Achei o chinelo macio
    que meu pé pedia" (amostra de 24/12/2026). Duas palavras em comum, pelo começo delas, já é a mesma ideia.
    """
    certos = [texto for texto in curtos if len(_ideias(frase) & _ideias(texto["texto"])) < 2]
    return certos if len(certos) >= 2 else curtos


# --- Os textos escritos pelas imagens de cada momento ---

# A IA que escreve vendo o vídeo inteiro erra a hora e inventa para encher: na amostra de 24/12/2026, com as imagens conferidas
# só depois, o chinelo ainda ganhou "A sola mostra detalhes", com a palmilha na tela, e "A cor firme não sai". Aqui o servidor
# parte o vídeo nos momentos dele, pelas trocas de cena medidas, e a IA escreve o texto de cada um com a imagem dele na mão; sem
# nada de novo para dizer, o momento fica sem texto. Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
MOMENTO_CURTO = 1.2                                 # s: a cena mais curta que isso passa sem texto, não daria para ler
MOMENTO_LONGO = {ZOEIRA: 3.0, DINAMICO: 4.0}        # s: a cena mais comprida que isso vira mais de um momento
MAXIMO_DE_MOMENTOS = 12
DEPOIS_DA_CENA, A_FRASE_ABRE = 0.5, 2.4             # s: onde o 1º texto começa, com a frase antes do vídeo ou no começo dele
MINIMO_DOS_MOMENTOS = 2
MUITAS_COMPRIDAS = 2                    # as linhas a refazer numa historinha que valem mais um pedido à IA (_encurtadas e _sem_narrar)
CHEIA = 0.6                             # a parte dos momentos com texto em que a historinha já está boa, sem mais um pedido à IA
# As partes do tempo do momento em que a IA o olha. A linha entra na tela no instante em que o que ela diz já aparece, e não no
# começo do momento: no vídeo do porta-joias (25/12/2026), "Coloquei as correntes nos ganchinhos" ficou 3 s na tela com a caixa
# ainda vazia. Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
INSTANTES = {"A": 0.08, "B": 0.45, "C": 0.82}
DA_PARA_LER = 1.2                                   # s: com menos que isso até o fim do momento, a linha não entra
PROCESSO_DOS_MOMENTOS = "edição do vídeo: textos dos momentos"
_TOM_DOS_MOMENTOS = {
    ZOEIRA: _REGRAS_DA_ZOEIRA,
    DINAMICO: "O tom é o de uma amiga que comprou e conta para a outra num áudio, com energia, na primeira pessoa (eu, meu, minha, "
              "aqui em casa): como era antes, o que ela descobriu usando e como ficou. "}
_O_QUE_O_TEXTO_DIZ = {
    ZOEIRA: "a graça de quem se reconhece na situação que essa imagem lembra: um exagero, uma comparação ou uma confissão",
    DINAMICO: "o que ela contaria enquanto essa imagem passa: a mão que faz algo, o que isso resolveu para ela; um detalhe, para que "
              "ele serve no dia dela; outra cor ou outro modelo, com o que ela usa ou para quem daria"}
# Uma historinha inteira de outro produto ensina mais que a regra: sem ela, na amostra das 16h30 de 24/12/2026, saíram ordens
# secas ("Lave com ele", "Hidrate a mecha") e infinitivos ("Segurar firme").
EXEMPLO_DOS_MOMENTOS = {
    ZOEIRA: ((("um balde e um pano no chão", "Domingo, 8 da manhã, eu e o balde"),
              ("a mão gira o esfregão no balde", "Ele torce, eu só assisto"),
              ("o esfregão embaixo do sofá", "Achei até a meia perdida"), ("o chão da sala limpo", "Minha mãe pediu o link")),),
    DINAMICO: ((("a mochila fechada", "Eu saía com duas bolsas"), ("a mão abre o bolso da frente", "Agora acho a chave na hora"),
                ("o notebook entra na mochila", "Meu notebook coube e sobrou espaço"), ("a mochila verde", "A verde eu levo pra praia")),
               (("a cenoura no cortador", "Eu levava meia hora nisso"), ("a mão desce a tampa", "Hoje é uma apertada e pronto"),
                ("a caixa cheia de cubinhos", "A salada da semana já está pronta"), ("a peça na pia", "Lavo na torneira e guardo")))}
# Duas historinhas inteiras, e o servidor fica com a que tem mais linhas que servem. Com uma só, na amostra das 16h41 de
# 24/12/2026, o Dinâmico do kit de cabelo saiu "A tampa abre fácil", "O borrifador espalha bem" e "O kit completo resolve", as
# etiquetas da prateleira; com três jeitos de cada linha, na das 16h52, nenhuma linha continuava a de antes ("Eu achava a rotina
# chata", "Meu cabelo pedia ajuda", "Eu gastava muito tempo"), e a Zoeira só contava o que a mão fazia ("Olhei o lado dela").
HISTORINHAS = 2
# O que a mão acabou de fazer, que a pessoa já está vendo: "Encaixou o estojo", "Fechou o zíper", "Abriu tudo" e "Tirou o estojo", na
# mochila de um exemplo de 27/12/2026, no lugar da outra historinha. Só com uma parte do produto e nada mais: "Apertou, saiu", "Fechou o
# look" e "Encaixou na pia" contam outra coisa. Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
_PARTES_DO_PRODUTO = (
    r"(?:z[íi]per|estojo|tampa|caixa|embalagem|sacola|saco|pacote|bols[oa]|mochila|al[çc]a|aba|fecho|fivela|pulseira|cord[ãa]o|cadar[çc]o"
    r"|velcro|presilha|trava|bot[ãa]o|gaveta|porta|pote|garrafa|garrafinha|copo|cabo|haste|pino|capa|livro|p[áa]gina|compartimento"
    r"|divis[óo]ria|etiqueta|visor|tela)s?")
NARRA_A_MAO = re.compile(
    r"^(?:(?:encaix|fech|tir|coloc|bot|peg|pux|apert|segur|levant|abaix|mostr|solt|gir|dobr|enrol|toc)(?:ou|uei|ei)|coloquei|toquei"
    r"|abriu?|p[ôou]s) "
    r"(?:(?:(?:[oa]s?|uma?|n[oa]s?) )?" + _PARTES_DO_PRODUTO + r"(?: (?:d[aeo]s? )?[\w-]+)?|tudo)\W*$", re.IGNORECASE)
# E a mesma coisa na 1ª pessoa, uma linha atrás da outra: "Encaixei o estojo no bolso", "Fechei tudo bem certinho", "Olhei as alças bem
# firmes" e "Li todas as etiquetas penduradas", na mesma mochila, refeita. Uma ou duas são de quem conta ("Testei a vermelha primeiro"), e a
# que diz o que veio depois também ("Abri e adorei o forro").
PELA_MINHA_MAO = re.compile(
    r"^(?:encaixei|fechei|abri|tirei|retirei|coloquei|botei|pus|peguei|puxei|apertei|segurei|levantei|abaixei|mostrei|soltei|girei|virei"
    r"|dobrei|enrolei|toquei|passei|olhei|li|conferi|senti|mexi|examinei|analisei|medi|testei|guardei|mostro|coloco|abro|fecho|tiro|passo"
    r"|seguro|encaixo|puxo) (?!.*\b(?:e|pra?)\b|.*\bpara (?!ver\b|mostrar\b|testar\b))", re.IGNORECASE)
MUITAS_PELA_MAO = 3


def _so_da_mao(texto):
    """O texto só conta o gesto da mão ("Encaixei o estojo no bolso", "Abriu a tampa")?"""
    return bool(PELA_MINHA_MAO.match(texto) or NARRA_A_MAO.match(texto))


# A ordem a quem vê: "Toque no pompom", que a conferência pôs no lugar de "Achei o pompom" na mesma mochila, parece a seta do produto.
E_UMA_ORDEM = re.compile(
    r"^(?:toque|encaixe|aperte|puxe|gire|abra|feche|guarde|coloque|ponha|pegue|lave|use|leve|sinta|veja|olhe|repare|note|confira"
    r"|experimente|aproveite|compre|garanta) (?:[oa]s?|n[oa]s?|n?uma?|em|com|aqui|agora|s[óo]|como|que|tudo|seus?|suas?|tod[oa]s?)\b",
    re.IGNORECASE)
ETIQUETA = re.compile(r"^(?:o|a|os|as)\s+(?:\S+\s+){1,3}(?:(?:bem|f[áa]cil|muito|suave|demais|melhor|sempre)|resolve|resolvem|ajuda"
                      r"|ajudam|compensa|compensam|funciona|funcionam)\W*$", re.IGNORECASE)
# E a etiqueta sem verbo, na Zoeira também: "Alça macia demais", "Costas bem protegidas", "Lateral espaçosa" e "Alças reforçadas", da IA
# mais fraca, que responde quando a cota da melhor já acabou (a mochila das 12h49 de 27/12/2026).
SEM_VERBO = re.compile(
    r"^(?!.*[,!?])(?!.*\b(?:[ée]|era|s[ãa]o|foi|t[eê]m|veio|vem|fic\w+|achei|ador\w+|am\w+|parec\w+|vir\w+|deix\w+|eu|meus?|minhas?"
    r"|pra|pro)\b)(?:[oa]s? )?[\w-]+ (?:(?:bem|muito|super|mais|t[ãa]o) )?(?:\w*[aeiou]d[oa]s?|\w+os[oa]s?|\w+[áaeií]ve(?:l|is)|firmes?"
    r"|maci[oa]s?|leves?|larg[oa]s?|grandes?|fortes?|dupl[oa]s?|secret[oa]s?|resistentes?|frontal|lateral)(?: demais)?\W*$", re.IGNORECASE)
PROMPT_DOS_MOMENTOS = (
    "Você edita vídeos curtos de produto para o Brasil. As imagens são de um vídeo do produto \"{nome}\", na ordem em que passam. "
    "Cada uma tem um número em cima e mostra três instantes do mesmo momento, A, B e C, um depois do outro. Ninguém fala do produto "
    "no vídeo: ele vai no estilo {estilo}, com uma linha curta na tela em cada momento, e as linhas, lidas uma depois da outra, "
    "contam uma historinha só. "
    "{tom}{frase}" + _NUNCA + "\n\nO jeito, em outros produtos (não copie nenhuma linha daqui):\n{exemplo}\n\n"
    "Responda só com um JSON, com duas listas.\n"
    "\"imagens\": para cada número, {{\"numero\": 1, \"a\": \"...\", \"b\": \"...\", \"c\": \"...\"}}, com o que se vê em cada instante, "
    "sem aspas: a cor do produto, a parte dele que aparece (por cima, por baixo, de lado, por dentro), o que a mão ou a pessoa faz, "
    "como e onde ele está (a caixa ainda vazia, a caixa já cheia; na mão, no pulso, no pé, na mesa) e, quando dá para ver, o cômodo "
    "da casa (sala de jantar, quarto, cozinha). "
    "No instante igual ao de antes, \"igual\".\n"
    "\"historinhas\": " + str(HISTORINHAS) + " versões completas e bem diferentes, a melhor primeiro. Cada uma tem \"ideia\", uma "
    "frase com o que quem comprou contaria, e \"textos\", com a linha de cada número, na ordem: {{\"numero\": 1, \"texto\": \"...\", "
    "\"desde\": \"A\", \"verbo\": \"...\", \"forte\": \"...\", \"emoji\": \"\"}}.\n\n"
    "Cada linha diz {o_que_diz}. Ela continua a de antes: a 1ª abre a história, as do meio contam o que a pessoa foi descobrindo, e a "
    "última é o arremate, sem mandar comprar. Leia a versão inteira em voz alta: tem de soar como uma pessoa contando, e não como a "
    "etiqueta do produto. É uma frase com verbo e com os artigos, de 3 a 7 palavras (até {limite} letras), em português certo e sem "
    "emoji. Só vale o que está em \"imagens\" no mesmo número: nem a cor, nem a parte, nem a ação de outro, nem outro cômodo da "
    "casa (o quarto, numa sala de jantar), nem dizer que cabe ou que serve o que não aparece ali (o notebook que ninguém pôs na "
    "mochila), nem que está no corpo o que só está na mão (\"no meu pulso\"). A linha entra na tela no instante de \"desde\", a "
    "letra do primeiro em que já se vê o que ela diz: A, sempre que "
    "der, ou B. O que só aparece em C é da linha do número seguinte, "
    "porque a pessoa nunca lê o que ainda não aconteceu: com a caixa ainda vazia, \"Guardei tudo no lugar\" está errado, e \"Tem lugar "
    "até pra corrente\", certo. Se nenhum dos três mostra o que a linha diz, \"desde\": \"\". Nunca uma ordem "
    "(\"Lave com ele\", \"Abra para ver\"), um verbo solto (\"Segurar firme\"), a descrição da imagem ou do que a mão faz, que a "
    "pessoa já está vendo (\"A sola mostra detalhes\", \"Segurei a alça\"), a etiqueta que serve para todo produto igual (\"A tampa "
    "abre fácil\", \"As alças são macias\", \"O kit completo resolve\") nem o elogio (\"Super macio\", \"A qualidade surpreende\"). "
    "Sem nada de novo para contar num momento, \"texto\": \"\": a imagem sozinha vale mais que uma linha que serve para tudo. "
    "{rapidas}\n\"verbo\" é a palavra da linha que é o verbo; \"forte\", a que fica maior; \"emoji\", um destes nomes, só quando mostra a "
    "própria coisa que a linha diz, ou \"\": {emojis}.")
# A linha que não dá tempo de ler volta à IA uma vez, só para ficar curta: no vídeo encurtado, com os momentos de uns 2 s, quatro das
# cinco linhas saíam por isso, e ele ficava quase sem texto (amostra de 27/12/2026). Decisão do Claude pela P449 1: DECISOES.md,
# Shopee Vídeo.
PROMPT_DAS_COMPRIDAS = (
    "Estas linhas vão na tela de um vídeo do produto \"{nome}\", uma de cada vez, e cada uma fica 1 ou 2 segundos: só dá tempo de ler o "
    "tanto de letras que vem no fim dela, contando os espaços. Encurte cada uma para caber, sem mudar o que ela conta e sem virar "
    "etiqueta: ainda uma frase de gente, com verbo, em português certo.\n{linhas}\n"
    "Responda só com um JSON, com todas elas: {{\"1\": {{\"texto\": \"a linha curta\", \"verbo\": \"a palavra dela que é o verbo\"}}}}.")
# E as que só narram a mão ou são etiqueta, quando as duas historinhas são assim: a IA as troca, também numa pergunta só, com o que se vê
# em cada cena.
PROMPT_DAS_QUE_NARRAM = (
    "Um vídeo do produto \"{nome}\" passa sem ninguém falar, e cada cena leva uma linha curta na tela. As linhas abaixo só dizem o que a "
    "mão está fazendo, e quem assiste já está vendo, ou são etiqueta, sem ninguém contando nada. Troque cada uma por outra, para a mesma "
    "cena: {o_que_diz}. {tom}Só vale o que a cena "
    "mostra: nunca diga que cabe, que serve ou que faz o que não aparece nela.\n{linhas}\n"
    "Assim, em outros produtos (não copie): \"Girei o esfregão no balde\" vira \"Ele torce, eu só assisto\"; \"Abaixei a tampa\" vira "
    "\"Hoje é uma apertada e pronto\"; \"Bolso frontal espaçoso\" vira \"Agora acho a chave na hora\".\n"
    "Cada linha é uma frase de gente, com verbo, de 3 a 7 palavras, até o tanto de letras que vem no fim dela, em português certo, sem "
    "emoji, diferente das outras, e nunca começa pelo que a mão fez (\"Abri\", \"Fechei\", \"Tirei\", \"Coloquei\", \"Olhei\"). " + _NUNCA +
    "\nResponda só com um JSON, com todas elas: {{\"1\": {{\"texto\": \"a linha nova\", \"verbo\": \"a palavra dela que é o verbo\", "
    "\"forte\": \"a que fica maior\"}}}}.")
SEM_O_QUE_DIZER, NAO_SERVE, DESCREVE, E_ELOGIO, E_O_EXEMPLO, VERBO_SOLTO = (
    "sem o que dizer", "não serve", "só descreve", "elogio vazio", "o exemplo do pedido", "verbo solto")
DE_OUTRA_COR, DE_OUTRO_COMODO, REPETE_A_IDEIA, E_ETIQUETA = "de outra cor", "de outro cômodo", "repete", "etiqueta"
SO_NARRA, E_ORDEM, DA_ETIQUETA_DA_LOJA = "só narra a mão", "é uma ordem", "só aparece a etiqueta da loja"
NAO_CONTAM = (SO_NARRA, E_ETIQUETA)     # não contam história nenhuma: refeitas pela IA ou, sem ela, de volta quando quase nada sobra
# A mão na etiqueta da loja não mostra nada do produto, e a IA inventa o que ela seria: "Guardei documento atrás" e "Veio com manual", na
# mesma mochila de 27/12/2026.
NA_ETIQUETA_DA_LOJA = re.compile(r"\bm[ãa]os?\b(?: \w+){1,4} etiquetas?\b", re.IGNORECASE)
APARECE_TARDE, NAO_APARECE, FORA_DO_CORPO = "aparece tarde", "não aparece", "fora do corpo"
COMPRIDO, SEM_O_FIM = "comprido demais", "sem o fim"
OUTRA_VERSAO, SERVIA, NA_CONFERENCIA = "outra versão", "servia", "na conferência"
SEM_A_RESPOSTA, SEM_OS_QUADROS = "sem a resposta da IA", "sem os quadros"


def _curtas_juntas(cenas, maior):
    """As cenas [(início, fim)] com as mais curtas que MOMENTO_CURTO, quando vêm seguidas, numa só de até maior segundos."""
    saida, de_curtas = [], False
    for inicio, fim in cenas:
        curta = fim - inicio < MOMENTO_CURTO
        if curta and de_curtas and inicio - saida[-1][1] < 0.01 and fim - saida[-1][0] <= maior:
            saida[-1] = (saida[-1][0], fim)
        else:
            saida.append((inicio, fim))
        de_curtas = curta
    return saida


def momentos_do_video(video, duracao, estilo, desde=0.0, chamada=None):
    """
    [(início, fim)] dos momentos do vídeo a partir de desde, em segundos: as cenas entre as trocas medidas, com as mais compridas que
    MOMENTO_LONGO partidas por igual, no máximo MAXIMO_DE_MOMENTOS. As mais curtas que MOMENTO_CURTO, uma atrás da outra (as cores de
    um short, uma por segundo), viram um momento só, e a que está sozinha fica sem texto. chamada: o tempo da chamada vermelha do robô
    (tempo_da_chamada), que fica sem texto nenhum: a historinha é contada em volta dele.
    """
    bordas = [desde, *(t for t in cortes_do_video(video, duracao, TROCA_PARA_O_TEXTO) if t > desde), duracao]
    cenas = list(zip(bordas, bordas[1:]))
    if chamada:
        cenas = [(de, ate) for a, b in cenas for de, ate in ((a, min(b, chamada[0])), (max(a, chamada[1]), b)) if ate > de]
    longo = MOMENTO_LONGO[estilo]
    cenas = [(a, b) for a, b in _curtas_juntas(cenas, longo) if b - a >= MOMENTO_CURTO]
    while True:
        momentos = []
        for inicio, fim in cenas:
            partes = math.ceil((fim - inicio) / longo - 1e-6)
            passo = (fim - inicio) / partes
            momentos += [(round(inicio + i * passo, 2), round(inicio + (i + 1) * passo, 2)) for i in range(partes)]
        if len(momentos) <= MAXIMO_DE_MOMENTOS or longo >= duracao:
            break
        longo *= 1.25
    if len(momentos) > MAXIMO_DE_MOMENTOS:
        # Tantas cenas assim é um clipe: os textos ficam nas mais compridas.
        momentos = sorted(sorted(momentos, key=lambda m: m[0] - m[1])[:MAXIMO_DE_MOMENTOS])
    return momentos


def _ideias(texto):
    import edicao_video
    return {palavra[:4] for palavra in edicao_video._sem_acento(texto) if palavra not in edicao_video.PALAVRAS_DE_LIGACAO}


def _porque_o_texto_sai(texto, verbo, na_imagem, estilo, ditos):
    """O porquê fixo de o texto de um momento não ir para a tela, além dos do _textos_curtos; "" quando ele serve."""
    import edicao_video
    palavras, verbos = edicao_video._sem_acento(texto), edicao_video._sem_acento(verbo)
    # "Essa já é minha" acaba ali; "Levei pra minha", não.
    e_dela = palavras[-1] in ("meu", "meus", "minha", "minhas") and palavras[-2:-1] in (["e"], ["foi"], ["sera"], ["so"])
    if palavras[-1] in edicao_video.PALAVRAS_DE_LIGACAO or not e_dela \
            and palavras[-1] in ("meu", "meus", "minha", "minhas", "todo", "todos", "ate"):
        return SEM_O_FIM
    if any(len(_ideias(exemplo) & _ideias(texto)) >= 3 for historinha in EXEMPLO_DOS_MOMENTOS[estilo] for _vista, exemplo in historinha):
        return E_O_EXEMPLO
    if palavras[0] in verbos and re.search(r"[aeio]r$", palavras[0]):
        return VERBO_SOLTO
    if E_UMA_ORDEM.match(texto):
        return E_ORDEM
    if SO_DESCREVEM & set(palavras) or estilo == DINAMICO and not set(verbos) & set(palavras):
        return DESCREVE
    if ELOGIO_VAZIO.search(texto):
        return E_ELOGIO
    if _outra_cor(texto, na_imagem):
        return DE_OUTRA_COR
    if _outro_comodo(texto, na_imagem):
        return DE_OUTRO_COMODO
    if _fora_do_corpo(texto, na_imagem):
        return FORA_DO_CORPO
    if any(len(_ideias(dito) & _ideias(texto)) >= 2 or _ideias(dito) == _ideias(texto) for dito in ditos):
        return REPETE_A_IDEIA
    if NARRA_A_MAO.match(texto):
        return SO_NARRA
    if SEM_VERBO.match(texto):
        return E_ETIQUETA
    return E_ETIQUETA if estilo == DINAMICO and ETIQUETA.search(texto) else ""


def _o_que_a_ia_viu(item):
    """{letra: o que a IA viu em cada um dos INSTANTES do momento}; o "igual" repete o de antes."""
    vista, de_antes = {}, ""
    for letra in INSTANTES:
        dito = str(item.get(letra.lower()) or "").strip()
        de_antes = vista[letra] = de_antes if dito.lower().strip(" .") in ("", "igual") else dito
    return vista


def _instante_da_linha(linha, texto, vista):
    """
    A letra do instante em que a linha entra: a do "desde" da IA (A, sem o campo), ou a seguinte, quando a cor ou o cômodo que o
    texto diz só aparece depois; "" quando a IA diz que nenhum dos três mostra aquilo.
    """
    letra = str(linha.get("desde", "A") or "").strip().upper()[:1]
    if letra not in INSTANTES:
        return ""
    return next((outra for outra in INSTANTES if outra >= letra and not _de_outra_imagem(texto, vista.get(outra, ""))), letra)


def _historinhas(resposta, quantos):
    """({"1": _o_que_a_ia_viu na imagem}, [{"1": linha}, uma por versão]) da resposta dela; da que veio quebrada, o que se lê."""
    import edicao_video
    dados = edicao_video._json_do_texto(resposta) or {}
    vistas = {numero: _o_que_a_ia_viu(item) for numero, item in _por_numero(dados.get("imagens"), quantos).items()}
    versoes = [versao.get("textos") for versao in dados.get("historinhas") or [] if isinstance(versao, dict)] \
        if isinstance(dados.get("historinhas"), list) else []
    soltas = dados.get("textos") if isinstance(dados.get("textos"), list) else []
    versoes += [soltas] + [item.get("textos") for item in soltas if isinstance(item, dict)]
    return vistas, [linhas for linhas in (_por_numero(versao, quantos) for versao in versoes) if linhas]


def _linhas_que_servem(linhas, vistas, momentos, estilo, frase, duracao, do_produto, emojis, nome):
    """
    ({número: o texto do _textos_curtos}, {número: (a linha, o porquê fixo de ficar fora)}) de uma historinha da IA. A linha que só
    serve no fim do momento dela (APARECE_TARDE) fica enquanto o seguinte passa, quando ele não tem texto: o que ela diz já apareceu, e
    o vídeo não fica sem nada escrito. No exemplo da mochila de 27/12/2026, "Até o pompom veio junto" saía, com 4 s vazios em seguida.
    """
    certos, fora = {}, {}
    pela_mao = {numero for numero, linha in linhas.items() if PELA_MINHA_MAO.match(str(linha.get("texto") or "").strip())}

    def conferida(numero, ate):
        """(o texto pronto ou o da IA, o porquê fixo de ele sair, "" quando serve), com a linha na tela até o segundo ate."""
        inicio, fim = momentos[numero - 1]
        linha, vista = linhas.get(str(numero)) or {}, vistas.get(str(numero)) or {}
        texto, porque, serve = str(linha.get("texto") or "").strip(), SEM_O_QUE_DIZER, []
        letra = _instante_da_linha(linha, texto, vista)
        entra = inicio if letra in ("A", "") else round(inicio + (fim - inicio) * INSTANTES[letra], 2)
        if texto and not letra:
            porque = NAO_APARECE
        elif texto and letra != "A" and ate - entra < DA_PARA_LER:
            porque = APARECE_TARDE
        elif _comprido(texto, ate - entra):
            porque = COMPRIDO
        elif texto:
            serve = _textos_curtos([{"inicio": entra, "fim": ate, "texto": texto, "forte": linha.get("forte"),
                                     "emoji": linha.get("emoji")}], duracao, do_produto, emojis, nome)
            porque = _porque_o_texto_sai(serve[0]["texto"], str(linha.get("verbo") or ""), vista.get(letra, ""), estilo,
                                         [frase] * bool(frase) + [certo["texto"] for certo in certos.values()]) if serve else NAO_SERVE
            if serve and NA_ETIQUETA_DA_LOJA.search(vista.get(letra, "")) and "etiquet" not in nome.lower():
                porque = DA_ETIQUETA_DA_LOJA
            if not porque and len(pela_mao) >= MUITAS_PELA_MAO and str(numero) in pela_mao:
                porque = SO_NARRA
        return serve[0] if serve else {"texto": texto, "inicio": entra}, porque
    for numero, (_inicio, fim) in enumerate(momentos, 1):
        texto, porque = conferida(numero, fim)
        if porque:
            fora[numero] = (texto, porque)
        else:
            certos[numero] = texto
    for numero in [numero for numero, (_texto, porque) in fora.items() if porque == APARECE_TARDE and numero < len(momentos)]:
        (_de, fim), (de_depois, fim_depois) = momentos[numero - 1:numero + 1]
        vista = (vistas.get(str(numero + 1)) or {}).get("A", "")
        if de_depois - fim > 0.3 or _de_outra_imagem(fora[numero][0]["texto"], vista):
            continue                    # a chamada vermelha está no meio, ou a cena seguinte já mostra outra cor ou outro cômodo
        livre = certos[numero + 1]["inicio"] if numero + 1 in certos else fim_depois
        entra, de_antes = fora[numero][0]["inicio"], certos.get(numero - 1) or {}
        if (de_antes.get("fim") or 0) > entra:
            # A linha de antes também passou para este momento: ela sai quando esta entra, se der tempo de ler.
            if entra - de_antes["inicio"] < DA_PARA_LER or _comprido(de_antes["texto"], entra - de_antes["inicio"]):
                continue
        texto, porque = conferida(numero, min(livre, entra + MOMENTO_LONGO[estilo]))
        if not porque:
            certos[numero] = texto
            fora.pop(numero)
            if (de_antes.get("fim") or 0) > entra:
                de_antes["fim"] = entra
    return certos, fora


def _so_texto(pedido):
    """O que a IA respondeu a um pedido sem vídeo nem imagem; "" sem ela."""
    import asyncio

    import api_gemini
    try:
        return asyncio.run(api_gemini.gerar_texto_gemini(pedido)) or ""
    except Exception as e:
        logger.warning(f"⚠️ [Estilos] A IA não respondeu: {type(e).__name__}")
        return ""


def _refeitas(linhas, saem, motivos, momentos, pedido):
    """
    A historinha com as linhas que saem por um dos motivos (saem: o 2º do _linhas_que_servem) trocadas pelas que a IA escreveu, todas numa
    pergunta só; a que ela não devolveu, ou que passou das letras que dá tempo de ler (letras_no_tempo), fica como veio. pedido: a função
    que monta a pergunta com [(o número na pergunta, o do momento, a linha, até quantas letras)].
    """
    import edicao_video
    itens = [(str(i), str(numero), linhas[str(numero)],
              min(LIMITE_DO_TEXTO_CURTO, letras_no_tempo(momentos[numero - 1][1] - texto["inicio"])))
             for i, (numero, texto) in enumerate(((n, t) for n, (t, porque) in saem.items() if porque in motivos), 1)]
    dados = edicao_video._json_do_texto(_so_texto(pedido(itens))) or {}
    prontas = dict(linhas)
    for i, numero, linha, cabem in itens:
        nova = dados.get(i) if isinstance(dados, dict) else None
        texto = str(nova.get("texto") or "").strip() if isinstance(nova, dict) else ""
        if texto and len(texto) <= cabem:
            # A palavra em destaque pode ter saído: fica a mais comprida das que sobraram.
            forte = str(nova.get("forte") or linha.get("forte") or "")
            if not forte or forte.lower() not in texto.lower():
                forte = _a_mais_comprida(texto)
            prontas[numero] = dict(linha, texto=texto, verbo=str(nova.get("verbo") or ""), forte=forte)
    return prontas


def _encurtadas(linhas, saem, nome, momentos):
    """As linhas compridas demais para o tempo delas na tela, encurtadas pela IA (_refeitas)."""
    return _refeitas(linhas, saem, (COMPRIDO,), momentos, lambda itens: PROMPT_DAS_COMPRIDAS.format(
        nome=nome, linhas="\n".join(f"{i}. {linha['texto']} (até {cabem} letras)" for i, _numero, linha, cabem in itens)))


def _sem_narrar(linhas, saem, nome, momentos, vistas, estilo):
    """As linhas que só narram a mão e as etiquetas, trocadas pela IA pelo que elas contariam, com o que se vê na cena (_refeitas)."""
    def na_cena(numero):
        return next((visto for visto in (vistas.get(numero) or {}).values() if visto), "o produto")
    return _refeitas(linhas, saem, NAO_CONTAM, momentos, lambda itens: PROMPT_DAS_QUE_NARRAM.format(
        nome=nome, o_que_diz=_O_QUE_O_TEXTO_DIZ[estilo], tom=_TOM_DOS_MOMENTOS[estilo], linhas="\n".join(
            f"{i}. {linha['texto']} (na cena: {na_cena(numero)}; até {cabem} letras)" for i, numero, linha, cabem in itens)))


def _pedido_das_rapidas(video, momentos, duracao):
    """A linha do pedido à IA com os momentos em que passa mais de uma cena (_curtas_juntas); "" sem nenhum."""
    trocas = cortes_do_video(video, duracao, TROCA_PARA_O_TEXTO)
    numeros = [str(numero) for numero, (inicio, fim) in enumerate(momentos, 1)
               if any(inicio + 0.05 < t < fim - 0.05 for t in trocas)]
    return (f"Nas imagens de número {', '.join(numeros)}, o vídeo passa depressa por várias cenas: a linha vale para as três juntas (as "
            "cores, as estampas, as partes dele), nunca para uma só." if numeros else "")


def textos_dos_momentos(video, estilo, nome, duracao, frase="", na_cena=False, do_produto=(), emojis=EMOJIS, diario=None,
                        chamada=None):
    """
    Os textos curtos do vídeo sem fala, escritos pela IA com a imagem de cada momento (momentos_do_video) na mão, no jeito do
    _textos_curtos, cada um a partir do instante em que o que ele diz já aparece (INSTANTES); None sem os quadros ou sem a resposta
    dela, e [] quando quase nenhum serve. Ela manda HISTORINHAS inteiras, e fica a que tem mais linhas que servem, a 1ª no empate;
    a ETIQUETA e o que só narra a mão só voltam quando sobra menos da metade dos momentos com texto. frase: a do começo, que abre o
    vídeo ou, com na_cena, já passou sozinha antes dele. diario: a lista que recebe [número, início, fim, o que a IA viu, texto,
    porquê] de cada linha, para as amostras (edicao_video.fazer_as_amostras_dos_textos). Na edição normal (textos_da_normal), a
    historinha é a do Dinâmico, a de quem comprou. chamada: o tempo da chamada do robô, sem texto (momentos_do_video).
    """
    do_estilo, estilo = estilo, DINAMICO if estilo == NORMAL else estilo
    momentos = momentos_do_video(video, duracao, estilo, DEPOIS_DA_CENA if na_cena else A_FRASE_ABRE if frase else 0.0, chamada)
    if not momentos:
        return None
    depois_da_frase = (f"Antes delas, a pessoa lê esta frase: \"{cena_da_frase.com_a_resposta(frase, ' / ')}\". As linhas seguem dela, "
                       "sem repeti-la. ") if frase else ""
    resposta = perguntar_com_as_imagens(video, momentos, duracao, PROMPT_DOS_MOMENTOS.format(
        nome=nome, estilo=NOMES[estilo], tom=_TOM_DOS_MOMENTOS[estilo], frase=depois_da_frase, limite=LIMITE_DO_TEXTO_CURTO,
        o_que_diz=_O_QUE_O_TEXTO_DIZ[estilo], emojis=", ".join(emojis),
        rapidas=_pedido_das_rapidas(video, momentos, duracao),
        exemplo="\n".join("- " + "; ".join(f"{vista}: \"{texto}\"" for vista, texto in historinha)
                          for historinha in EXEMPLO_DOS_MOMENTOS[estilo])), INSTANTES)
    vistas, versoes = _historinhas(resposta, len(momentos))
    diario = [] if diario is None else diario
    if not versoes:
        diario.append([0, 0.0, 0.0, (resposta or "")[:1500], "", SEM_OS_QUADROS if resposta is None else SEM_A_RESPOSTA])
        return None
    def ler(linhas):
        return _linhas_que_servem(linhas, vistas, momentos, estilo, frase, duracao, do_produto, emojis, nome)

    def quantas(lida, *motivos):
        return sum(porque in motivos for _texto, porque in lida[1].values())

    def melhor(*motivos):
        return max(range(len(lidas)), key=lambda i: len(lidas[i][0]) + quantas(lidas[i], *motivos))
    lidas, trocou, encurtou = [ler(linhas) for linhas in versoes], 0, 0
    # As duas historinhas só narram a mão ou são etiquetas: a IA troca as linhas da que mais ganharia com isso.
    narra = melhor(*NAO_CONTAM, COMPRIDO)
    if len(lidas[melhor()][0]) < CHEIA * len(momentos) and quantas(lidas[narra], *NAO_CONTAM) >= MUITAS_COMPRIDAS:
        antes, versoes[narra] = quantas(lidas[narra], *NAO_CONTAM), _sem_narrar(
            versoes[narra], lidas[narra][1], nome, momentos, vistas, estilo)
        lidas[narra] = ler(versoes[narra])
        trocou = antes - quantas(lidas[narra], *NAO_CONTAM)
    # A versão que mais ganharia com as compridas encurtadas; uma só, com o resto cheio, não vale mais um pedido à IA.
    ganha = melhor(COMPRIDO)
    compridas = quantas(lidas[ganha], COMPRIDO)
    if compridas >= MUITAS_COMPRIDAS or compridas and 2 * len(lidas[ganha][0]) < len(momentos):
        lidas[ganha] = ler(_encurtadas(versoes[ganha], lidas[ganha][1], nome, momentos))
        encurtou = compridas - quantas(lidas[ganha], COMPRIDO)
    escolhida = max(range(len(lidas)), key=lambda i: len(lidas[i][0]))
    certos, fora = lidas[escolhida]
    for numero, (etiqueta, porque) in fora.items():
        if porque in NAO_CONTAM and 2 * len(certos) < len(momentos):
            certos[numero] = etiqueta
    porques = [porque + " de volta" * (numero in certos) for numero, (_texto, porque) in fora.items()]
    for i, (servem, saem) in enumerate(lidas):
        for numero, (inicio, fim) in enumerate(momentos, 1):
            texto, porque = (servem[numero], "") if numero in servem else saem[numero]
            diario.append([numero, texto.get("inicio", inicio), fim,
                           "; ".join(f"{letra}: {dito}" for letra, dito in (vistas.get(str(numero)) or {}).items()), texto["texto"],
                           porque if i == escolhida else f"{OUTRA_VERSAO}: {porque or SERVIA}"])
    esperam = sum(certos[numero]["inicio"] > momentos[numero - 1][0] for numero in certos)
    seguem = sum((certos[numero].get("fim") or 0) > momentos[numero - 1][1] + 0.01 for numero in certos)
    contados = ", ".join([f"{porques.count(porque)} {porque}" for porque in sorted(set(porques))]
                         + [f"{esperam} espera(m) a imagem"] * bool(esperam) + [f"{seguem} segue(m) na cena seguinte"] * bool(seguem)
                         + [f"{encurtou} encurtada(s)"] * bool(encurtou) + [f"{trocou} que não contava(m) nada, trocada(s)"] * bool(trocou))
    registro_processos.registrar("shopee_video", PROCESSO_DOS_MOMENTOS, f"{do_estilo}",
                                 f"{len(certos)} texto(s) em {len(momentos)} momento(s), da versão {escolhida + 1} de {len(lidas)}"
                                 + (f"; {contados}" if contados else ""), ok=None)
    if len(certos) < MINIMO_DOS_MOMENTOS:
        return []
    prontos = [certos[numero] for numero in sorted(certos)]
    if frase and not na_cena:
        prontos.insert(0, _a_frase_abre(frase))
    # Quem escreveu não vê o próprio erro: a mesma IA, olhando só se cada texto pronto bate com a imagem dele, pega o que passou.
    return _que_a_imagem_mostra(video, nome, prontos, duracao, do_produto, fixo=bool(frase) and not na_cena, das_imagens=True,
                                diario=diario, estilo=do_estilo)


def _a_mais_comprida(texto):
    """A palavra mais comprida do texto, fora as de ligação: a que vai em destaque quando a IA não disse outra."""
    return max((palavra for palavra in texto.split() if not _de_ligacao(palavra)), key=len, default="")


def _a_frase_abre(frase):
    """A frase do começo como o 1º texto do vídeo, com a palavra mais comprida dela em destaque."""
    return {"inicio": 0.0, "fim": A_FRASE_ABRE, "texto": frase, "emoji": "", "forte": _a_mais_comprida(frase)}


def _revisados(curtos):
    """
    Os textos curtos com a ortografia revisada, como os outros textos da tela ("Flexivel e macio", numa amostra de
    23/12); a palavra em destaque acompanha a revisão. O que ninguém entende sai ("Fechando o teste com cheiro", num
    exemplo de 27/12/2026), menos o 1º que abre o vídeo com a frase do começo, no Dinâmico.
    """
    import edicao_video
    antes = [texto["texto"].split() for texto in curtos]
    sem_sentido = edicao_video.revisar_lugares([(texto, "texto", MAXIMO_DO_TEXTO_CURTO) for texto in curtos]) or ()
    for texto, palavras in zip(curtos, antes):
        depois = texto["texto"].split()
        if depois != palavras and len(depois) == len(palavras):
            fortes = _limpa(texto["forte"]).lower().split()
            texto["forte"] = " ".join(nova for velha, nova in zip(palavras, depois) if _limpa(velha).lower() in fortes)
    return [texto for i, texto in enumerate(curtos) if i not in sem_sentido or texto["inicio"] == 0.0]


def textos_da_normal(video, nome, duracao, textos, na_cena=False):
    """
    Os textos do momento da edição normal do vídeo em que ninguém fala (edicao_video.momentos_nos_vaos): [{"inicio", "fim",
    "texto", "forte"}], a historinha dos textos_dos_momentos revisada, sem a frase do começo, que a edição já põe; [] sem ela.
    """
    frase = (textos or {}).get("gancho") or ""
    escritos = textos_dos_momentos(video, NORMAL, nome, duracao, frase, na_cena, (textos or {}).get("marcas") or (), (),
                                   chamada=tempo_da_chamada(textos, duracao))
    escritos = _revisados([texto for texto in escritos or [] if texto["texto"] != frase])
    return [{"inicio": texto["inicio"], "fim": texto.get("fim", texto["inicio"] + MOMENTO_LONGO[DINAMICO]),
             "texto": texto["texto"], "forte": texto["forte"]} for texto in escritos]


def marcas_da_ia(video, estilo, nome, palavras, duracao, textos=None):
    """
    O que a IA viu no vídeo, só o que veio certo: "fala", "musica", "fortes", "emojis", "arremate", "produto", "rostos"
    e, sem fala do produto, "textos" e "suspense". O vídeo cuja fala é só conversa de fundo ganha um 2º pedido, o do
    vídeo sem fala (lição 43: fala sem relação com o produto não vira legenda nem fica no som).
    """
    marcas, permitidos = {}, emojis_do_produto(nome)
    if palavras:
        dados = _perguntar(video, _pedido_com_fala(estilo, nome, palavras, duracao))
        marcas = {"fala": "conversa" if dados.get("fala") == "conversa" else "produto"}
        total = len(palavras)
        marcas["fortes"] = _fortes(dados.get("fortes"), palavras)
        marcas["emojis"] = [(int(e["palavra"]), e["emoji"]) for e in dados.get("emojis") or []
                            if isinstance(e, dict) and e.get("emoji") in permitidos and _indice(e.get("palavra"), total)]
        marcas["arremate"] = int(dados["arremate"]) if _indice(dados.get("arremate"), total) else None
    if not palavras or marcas.get("fala") == "conversa":
        # Com a frase na cena de antes do vídeo (cena_da_frase), os textos seguem dela, nos dois estilos.
        na_cena = bool((textos or {}).get("frase_na_cena"))
        frase = (textos or {}).get("gancho") or "" if na_cena else _frase_do_comeco(estilo, textos)
        trocas = pedido_das_trocas(video, duracao, "Use esses segundos para começar e acabar os textos.")
        do_produto, abre = (textos or {}).get("marcas") or (), "" if na_cena else frase
        # Os textos saem das imagens de cada momento, enquanto a IA vê o vídeo inteiro para o resto; sem os das imagens, vão os
        # que ela escreve pelo vídeo, conferidos depois.
        marcas["diario"] = []           # o que a IA escreveu e o porquê de cada linha, para as amostras (encurta_video)
        with ThreadPoolExecutor(1) as ao_lado:
            dos_momentos = ao_lado.submit(contextvars.copy_context().run, textos_dos_momentos, video, estilo, nome, duracao, frase,
                                          na_cena, do_produto, permitidos, marcas["diario"], tempo_da_chamada(textos, duracao))
            dados = _perguntar(video, _pedido_sem_fala(estilo, nome, duracao, _quantos_textos(estilo, duracao), frase, na_cena,
                                                       trocas))
            curtos = dos_momentos.result()
        if curtos is None:
            curtos = _com_a_frase(abre, _textos_curtos(dados.get("textos"), duracao, do_produto, permitidos, nome))
            if na_cena:
                curtos = _sem_repetir_a_frase(frase, curtos)
            curtos = _que_a_imagem_mostra(video, nome, curtos, duracao, do_produto, fixo=bool(abre))
        marcas["textos"] = _revisados(curtos)
        marcas["suspense"] = _numero(dados.get("suspense"), 1.5, max(1.5, duracao - 3.0))
    if isinstance(dados.get("musica"), bool):
        marcas["musica"] = dados["musica"]
    marcas["produto"] = _lugares_do_produto(dados.get("produto"), duracao)
    # Os que a IA viu e os que o servidor mediu.
    marcas["rostos"] = _rostos(dados.get("rostos"), duracao) + rostos.alturas(rostos.do_video(video), duracao)
    marcas["respondeu"] = bool(dados)
    return marcas


def _quantos_textos(estilo, duracao):
    """Quantos textos curtos pedir: um a cada 2 s na Zoeira e a cada 2,8 s no Dinâmico."""
    return min(12, max(3, round(duracao / (2.0 if estilo == ZOEIRA else 2.8))))


def _indice(valor, total):
    return isinstance(valor, int) and not isinstance(valor, bool) and 0 <= valor < total


def _de_ligacao(texto):
    import edicao_video
    return texto.lower().strip(" ,.;:!?-") in edicao_video.PALAVRAS_DE_LIGACAO


def _fortes(bruto, palavras):
    """Os números das palavras fortes, sem as de ligação; sem a resposta da IA, a mais longa de cada pedaço da fala."""
    fortes = {i for i in bruto if _indice(i, len(palavras)) and not _de_ligacao(palavras[i]["texto"])
              and (len(_limpa(palavras[i]["texto"])) >= 3 or any(c.isdigit() for c in palavras[i]["texto"]))} \
        if isinstance(bruto, list) else set()
    if fortes:
        return fortes
    for inicio in range(0, len(palavras), 5):
        candidatas = [i for i in range(inicio, min(inicio + 5, len(palavras))) if not _de_ligacao(palavras[i]["texto"])]
        if candidatas:
            maior = max(candidatas, key=lambda i: len(palavras[i]["texto"]))
            if len(palavras[maior]["texto"]) >= 5:
                fortes.add(maior)
    return fortes


# --- Os textos ---

def palavras_da_legenda(legendas):
    """
    [{"texto", "t", "fim"}]: cada palavra da legenda da fala com o tempo dela no áudio (edicao_video.legendas_no_tempo);
    sem o tempo de cada uma, repartido igual pelo trecho.
    """
    palavras = []
    for inicio, fim, texto, *resto in legendas:
        partes = texto.split()
        tempos = resto[0] if resto and len(resto[0]) == len(partes) else None
        for i, parte in enumerate(partes):
            passo = (fim - inicio) / len(partes)
            de, ate = tempos[i] if tempos else (inicio + i * passo, inicio + (i + 1) * passo)
            palavras.append({"texto": parte, "t": round(de, 2), "fim": round(ate, 2)})
    return palavras


def _limpa(texto):
    """A palavra sem a vírgula, o ponto ou os dois-pontos do fim (o !, o ? e as reticências ficam)."""
    if texto.endswith("..."):
        return texto
    return texto.rstrip(",.;:") or texto


def _custo_do_bloco(palavras, ultimo_da_fala, letras):
    """
    Quanto o bloco (as palavras seguidas de uma legenda) fica longe do ideal; None quando ele não pode existir. O bom
    acaba na pontuação ou na pausa, tem umas LETRAS_IDEAIS, começa de preferência numa palavra de ligação ("com banqueta
    estofada") e nunca termina numa palavra que pede a seguinte ("e três").
    """
    textos = [_limpa(p["texto"]) for p in palavras]
    tamanho = len(" ".join(textos))
    em_duas = min((max(len(" ".join(textos[:k])), len(" ".join(textos[k:]))) for k in range(1, len(textos))), default=0)
    cabe = tamanho <= letras or tamanho <= letras + A_MAIS_EM_DUAS_LINHAS and em_duas <= LETRAS_DA_LINHA
    if len(palavras) > PALAVRAS_DO_BLOCO or (not cabe and len(palavras) > 1):
        return None
    custo = 1.0 + ((tamanho - LETRAS_IDEAIS) / LETRAS_IDEAIS) ** 2 + (0.7 if tamanho > letras else 0.0)
    for antes, depois in zip(palavras, palavras[1:]):       # nada de pausa ou fim de frase no meio do bloco
        if depois["t"] - antes["fim"] > PAUSA_QUE_SEPARA:
            return None
        custo += 3.0 if _fim_de_frase(antes["texto"]) else 0.7 if antes["texto"][-1:] in ",;:" else 0.0
    if palavras[0]["numero"] and _de_ligacao(textos[0]) and textos[0].lower() not in DO_NOME_DE_ANTES:
        custo -= COMECA_NA_LIGACAO
    if ultimo_da_fala:
        return custo
    fim = palavras[-1]
    seguinte = fim["fim"] + fim["pausa"]
    if seguinte - palavras[0]["t"] < MINIMO_DO_BLOCO:
        custo += RAPIDO_DEMAIS
    if seguinte - fim["t"] < A_ULTIMA_PALAVRA_FICA:
        custo += MAL_APARECE
    if _fim_de_frase(fim["texto"]) or fim["pausa"] > PAUSA_QUE_SEPARA:
        return custo - 1.0
    if fim["texto"][-1:] in ",;:":
        return custo - 0.7
    simples = textos[-1].lower()
    if _de_ligacao(simples) or simples in PEDEM_A_SEGUINTE or re.fullmatch(r"\d[\d.,]*", simples):
        custo += 1.3
    return custo - (0.3 if fim["pausa"] > 0.2 else 0.0)


def _fim_de_frase(texto):
    return texto[-1:] in ".!?" and not texto.endswith("...")


def blocos_da_fala(palavras, fortes, letras):
    """
    As palavras em blocos de até PALAVRAS_DO_BLOCO, cada um na tela até o seguinte: entre todos os jeitos de dividir a
    fala, o de menor custo (_custo_do_bloco), para a legenda quebrar onde a frase quebra.
    """
    prontas = [dict(p, forte=i in fortes, numero=i,
                    pausa=palavras[i + 1]["t"] - p["fim"] if i + 1 < len(palavras) else 9.0)
               for i, p in enumerate(palavras)]
    total = len(prontas)
    melhor = [(0.0, 0)] + [(math.inf, 0)] * total       # o custo das i primeiras palavras e onde começa o último bloco
    for ate in range(1, total + 1):
        for de in range(max(0, ate - PALAVRAS_DO_BLOCO), ate):
            custo = _custo_do_bloco(prontas[de:ate], ate == total, letras)
            if custo is not None and melhor[de][0] + custo < melhor[ate][0]:
                melhor[ate] = (melhor[de][0] + custo, de)
    blocos, ate = [], total
    while ate > 0:
        blocos.insert(0, prontas[melhor[ate][1]:ate])
        ate = melhor[ate][1]
    return [_no_maximo_um_destaque(bloco) for bloco in blocos]


def _no_maximo_um_destaque(bloco):
    """No bloco, só um destaque: a palavra forte mais longa, com as fortes coladas nela (tudo forte é nada forte)."""
    fortes = [i for i, p in enumerate(bloco) if p["forte"]]
    if len(fortes) < 2:
        return bloco
    maior = max(fortes, key=lambda i: len(bloco[i]["texto"]))
    junto = {maior} | {i for i in (maior - 1, maior + 1) if i in fortes}
    return [dict(p, forte=i in junto) for i, p in enumerate(bloco)]


# Quanto tempo o texto curto fica na tela para dar tempo de ler, mesmo com a imagem dele já saindo.
LE_EM_S, LE_CADA_PALAVRA_S = 0.7, 0.28
A_ULTIMA_FICA = 0.7                     # s: o texto inteiro na tela, depois que a última palavra dele entra
PERTO_DA_TROCA = 0.4                    # s: a hora da IA a menos disto de uma troca de cena vale como a da troca


def _na_troca(textos, cortes):
    """
    Os textos curtos na hora da imagem: o que a IA pôs perto de uma troca de cena começa nela, e o que veio sem o fim dele
    ("fim") acaba no 1º corte depois do tempo de ler, porque a cena seguinte já mostra outra coisa.
    """
    certos = []
    for texto in textos:
        perto = min(cortes, key=lambda t: abs(t - texto["inicio"]), default=None)
        inicio = perto if perto is not None and texto["inicio"] > 0 and abs(perto - texto["inicio"]) <= PERTO_DA_TROCA \
            else texto["inicio"]
        de_ler = inicio + LE_EM_S + LE_CADA_PALAVRA_S * len(texto["texto"].split())
        fim = texto.get("fim") or next((t for t in cortes if t >= de_ler), None)
        certos.append(dict(texto, inicio=inicio, **({"fim": round(max(fim, de_ler), 2)} if fim else {})))
    return [texto for k, texto in enumerate(certos) if not k or texto["inicio"] > certos[k - 1]["inicio"]]


def _tempos_dos_textos(textos, duracao):
    """
    Os textos curtos em blocos com o tempo de cada palavra: a 1ª na hora do texto e as outras logo depois, mais juntas no que sai
    cedo da tela, para a última também ficar tempo de ler (A_ULTIMA_FICA). A 1ª leva o "ate", o segundo em que a imagem do que ele
    diz sai da tela, quando se sabe.
    """
    blocos = []
    for k, texto in enumerate(textos):
        fim = textos[k + 1]["inicio"] if k + 1 < len(textos) else duracao
        partes = texto["texto"].split()
        sai = min(fim, texto.get("fim") or fim)
        passo = min(0.24, (fim - texto["inicio"]) * 0.45 / max(1, len(partes)),
                    max(0.05, (sai - texto["inicio"] - A_ULTIMA_FICA) / max(1, len(partes))))
        forte = _limpa(texto["forte"]).lower().split()
        blocos.append([{"texto": parte, "t": round(texto["inicio"] + 0.1 + i * passo, 2),
                        "fim": round(texto["inicio"] + 0.1 + (i + 1) * passo, 2),
                        "forte": _limpa(parte).lower() in forte, "emoji": texto["emoji"] if i == len(partes) - 1 else ""}
                       for i, parte in enumerate(partes)])
        if texto.get("fim"):
            blocos[-1][0]["ate"] = texto["fim"]
    return blocos


def _fonte(letra, tamanho):
    from PIL import ImageFont
    fonte = ImageFont.truetype(os.path.join(PASTA, "letras", letra["arquivo"]), int(tamanho))
    if letra.get("variacao"):
        fonte.set_variation_by_name(letra["variacao"])
    return fonte


def _largura(texto, letra, tamanho):
    return _fonte(letra, tamanho).getlength(texto)


def _tinta(texto, letra, tamanho):
    """
    (alto, pé) do que se vê da linha, com o contorno, em px a partir do centro dela (o y do desenho): o acento da
    maiúscula sobe bem acima das outras letras, e a cedilha desce.
    """
    fonte = _fonte(letra, tamanho)
    meio = sum(fonte.getmetrics()) / 2
    _x1, alto, _x2, pe = fonte.getbbox(texto)
    contorno = max(3, round(tamanho * CONTORNO_POR_TAMANHO))
    return alto - meio - contorno, pe - meio + contorno


def _coluna(letra):
    """A largura dos textos: a de sempre ou a do lugar ao lado da miniatura (letra["coluna"]: no comercial da foto e _ao_lado_dela)."""
    return letra.get("coluna") or LARGURA_DOS_TEXTOS


def _que_cabe(texto, letra, tamanho):
    """O maior tamanho de letra, até o pedido, em que o texto cabe na coluna (_coluna)."""
    medida = _largura(texto, letra, 100) or 1
    menor = MENOR_AO_LADO_DELA if letra.get("coluna") else MENOR_LETRA
    return max(menor, min(tamanho, math.floor(100 * _coluna(letra) / medida)))


def _tamanhos(letra, estilo):
    """Os TAMANHOS do estilo, menores no comercial da foto (letra["no_comercial"])."""
    return tuple(round(tamanho * LETRA_NO_COMERCIAL) for tamanho in TAMANHOS[estilo]) if letra.get("no_comercial") else TAMANHOS[estilo]


def _linhas_do_meme(bloco, letra):
    """
    As linhas do bloco na Zoeira, como nos memes: a palavra forte sozinha e grande, e o resto pequeno em cima ou embaixo;
    sem palavra forte, uma ou duas linhas do mesmo tamanho.
    """
    grande, pequena, media = _tamanhos(letra, ZOEIRA)
    fortes = [i for i, p in enumerate(bloco) if p["forte"]]
    if fortes:
        de, ate = fortes[0], fortes[0] + 1
        while ate in fortes and _junto(bloco[de:ate + 1], letra, grande * 0.8):
            ate += 1
        grupos = [(bloco[:de], pequena), (bloco[de:ate], grande), (bloco[ate:], pequena)]
        # Na coluna estreita do alto, o resto comprido de um lado só vai em duas linhas: numa, a letra ficava pequena demais
        # ("SAIU UM ESTOJO DO BOLSO" em cima de "MÁGICO", num exemplo de 27/12/2026).
        resto = bloco[:de] + bloco[ate:]
        if letra.get("no_comercial") and (not bloco[:de] or not bloco[ate:]) and len(resto) > 2 \
                and _que_cabe(_frase(resto, letra), letra, pequena) < MENOR_DO_RESTO:
            meio = _meio(resto)
            partes = [(resto[:meio], pequena), (resto[meio:], pequena)]
            grupos = [*partes, (bloco[de:ate], grande)] if bloco[:de] else [(bloco[de:ate], grande), *partes]
    else:
        meio = _meio(bloco) if len(bloco) > 2 or not _junto(bloco, letra, media * 0.8) else len(bloco)
        grupos = [(bloco[:meio], media), (bloco[meio:], media)]
    linhas = []
    for palavras, tamanho in grupos:
        if palavras:
            linhas.append({"tam": _que_cabe(_frase(palavras, letra), letra, tamanho), "palavras": palavras})
    return linhas


def _alturas_das_linhas(linhas, letra, estilo):
    """
    ([o centro de cada linha, do alto do bloco], altura do bloco): o espaço de sempre entre as linhas (ESPACO_DA_LINHA) e
    o que faltar para o acento de uma não entrar na de cima ("OLHA QUE" com "MÓVEL" embaixo, amostra de 23/12/2026).
    """
    centros, y, pe_de_antes = [], 0.0, None
    for linha in linhas:
        alto = linha["tam"] * ESPACO_DA_LINHA[estilo]
        alto_da_tinta, pe = _tinta(_frase(linha["palavras"], letra), letra, linha["tam"])
        if pe_de_antes is not None:
            y += max(0.0, pe_de_antes + ENTRE_AS_LINHAS - (y + alto / 2 + alto_da_tinta))
        centros.append(y + alto / 2)
        pe_de_antes = y + alto / 2 + pe
        y += alto
    return centros, y


def _linhas_da_legenda(bloco, letra):
    """
    As linhas do bloco no Dinâmico: todas do mesmo tamanho, quebradas onde a frase cabe, em até duas; a frase que só
    caberia em duas com a letra pequena vai em três, com a letra ainda grande (LETRA_EM_TRES_LINHAS). No alto do comercial da
    foto só cabem duas.
    """
    tamanho, no_comercial = _tamanhos(letra, DINAMICO)[0], letra.get("no_comercial")
    menor, em_tres = (LETRA_MINIMA_NO_COMERCIAL, 0) if no_comercial else (56, LETRA_EM_TRES_LINHAS)
    while True:
        linhas, atual = [], []
        for palavra in bloco:
            if atual and _largura(_frase(atual + [palavra], letra), letra, tamanho) > _coluna(letra):
                linhas.append(atual)
                atual = []
            atual.append(palavra)
        linhas.append(atual)
        cabe = all(_largura(_frase(linha, letra), letra, tamanho) <= _coluna(letra) for linha in linhas)
        if (cabe and (len(linhas) <= 2 or (len(linhas) == 3 and tamanho <= em_tres))) or tamanho <= menor:
            return [{"tam": _que_cabe(_frase(linha, letra), letra, tamanho), "palavras": linha} for linha in linhas]
        tamanho -= 6


def _na_letra(palavra, letra):
    texto = _limpa(palavra["texto"])
    return texto.upper() if letra["maiusculas"] or palavra.get("forte") else texto


def _frase(palavras, letra):
    return " ".join(_na_letra(p, letra) for p in palavras)


def _junto(palavras, letra, tamanho):
    return _largura(_frase(palavras, letra), letra, tamanho) <= _coluna(letra)


def _meio(bloco):
    import edicao_video
    return edicao_video._ponto_de_corte([p["texto"] for p in bloco])


def _do_criador(por_cima):
    """[(início, fim, topo, base)], em px, do que o criador pôs por cima do vídeo na coluna dos nossos textos."""
    esquerda, direita = MEIO - LARGURA_DOS_TEXTOS / 2, MEIO + LARGURA_DOS_TEXTOS / 2
    return [(c[4], c[5], c[2] * 12.8, c[3] * 12.8) for c in por_cima or ()
            if len(c) >= 6 and c[0] * 7.2 < direita and c[1] * 7.2 > esquerda]


FOLGA_DO_CRIADOR = 12                   # px entre o nosso texto e o do criador
# A foto ou o texto que o criador deixa parado num canto: a câmera que chega perto cortava a beirada dele e o fazia passear pela tela (a
# piscina, 27/12/2026). Com uma coisa dessas, por mais de FICA_PARADA do vídeo e a menos de PERTO_DA_BEIRADA % dela, a câmera não chega
# perto. DECISOES.md, Shopee Vídeo.
FICA_PARADA, PERTO_DA_BEIRADA = 0.5, 12.0


def com_coisa_na_beirada(por_cima, duracao):
    """O criador deixou uma coisa parada perto da beirada do vídeo, que a câmera chegando perto cortaria?"""
    return any(len(c) >= 6 and min(c[5], duracao) - max(c[4], 0.0) >= FICA_PARADA * duracao
               and (min(c[0], c[2]) < PERTO_DA_BEIRADA or max(c[1], c[3]) > 100 - PERTO_DA_BEIRADA) for c in por_cima or ())


def _la_em_cima(marcas):
    """Os textos vão no alto da tela, ao lado da miniatura? No comercial da foto e no vídeo em que o produto enche o lugar deles."""
    return bool(marcas.get("da_foto") or marcas.get("no_alto"))


def _desenho(quadro, caixa):
    """
    Quanto desenho há na caixa (px de 720x1280) do quadro já só com os contornos: a parede lisa dá uns 2, e o produto de perto, de 5
    para cima.
    """
    from PIL import ImageStat
    vezes = quadro.width / 720
    return ImageStat.Stat(quadro.crop(tuple(round(medida * vezes) for medida in caixa))).mean[0]


def _no_alto(video, textos, marcas, escolhas, duracao):
    """
    (lado, ocupado) dos textos curtos que vão no alto, ao lado da miniatura, e não no meio da tela. lado: o da miniatura, quando o alto
    está livre em todos os momentos em que a IA o conferiu (lugares_nos_momentos) e o lugar de sempre deles tem bem mais desenho que
    ele, porque é onde o produto está; "" quando eles ficam no lugar de sempre: com alguém falando (a legenda divide a tela com a
    chamada vermelha, que é do alto), com a miniatura fora do canto dela, com o alto ocupado por mais de PARTE_DO_ALTO_OCUPADO do vídeo
    ou sem a conta. ocupado: [(início, fim)] em que um rosto ou uma coisa do criador está lá, e o texto desse tempo fica no lugar de
    sempre. O rosto que a IA diz só conta quando o servidor também acha algum no vídeo (rostos).
    """
    import edicao_video
    lado = escolhas.get("miniatura") or edicao_video.MINIATURA_A_DIREITA
    lugar = {edicao_video.MINIATURA_A_DIREITA: "alto_esquerda", edicao_video.MINIATURA_A_ESQUERDA: "alto_direita"}.get(lado)
    if not lugar or not marcas.get("textos") or textos.get("da_foto") or textos.get("ao_lado_dela"):
        return "", []
    # A 1ª resposta da IA dá por ocupado o alto que os quadros mostram livre (o relógio e a mochila inteiros de 27/12/2026): quem decide
    # é a conferência nos quadros, que a esta altura já acabou.
    conferidos = escolhas.get(edicao_video.ALTO_CONFERIDO)
    momentos = conferidos and conferidos() or textos.get("lugares_nos_momentos") or ()
    if not momentos:
        return "", []

    def fica(porque):
        registro_processos.registrar("shopee_video", PROCESSO_DO_LUGAR, NO_MEIO, porque, ok=None)
        return "", []
    if any(lugar not in lugares for _de, _ate, lugares in momentos):
        return fica("a IA viu o alto ocupado")
    medidos = rostos.alturas(rostos.do_video(video), duracao)
    no_caminho = [*(marcas.get("rostos") or () if medidos else ()), *medidos, *_do_criador(textos.get("por_cima"))]
    ocupado = [(de, ate) for de, ate, topo, base in no_caminho if topo < LUGAR_DO_ALTO[3] and base > LUGAR_DO_ALTO[1]]
    if _tempo_coberto(ocupado) > PARTE_DO_ALTO_OCUPADO * duracao:
        return fica(f"um rosto ou o que o criador pôs no alto, {_tempo_coberto(ocupado):.0f} de {duracao:.0f} s")
    from PIL import ImageFilter
    quantos = min(QUADROS_OLHADOS, max(6, round(duracao)))
    quadros = [quadro.convert("L").filter(ImageFilter.GaussianBlur(1)).filter(ImageFilter.FIND_EDGES)
               for quadro in videos.quadros_dos_tempos(video, [(i + 0.5) * duracao / quantos for i in range(quantos)])]
    if not quadros:
        return fica("sem os quadros")
    do_meio, do_alto = (statistics.median(_desenho(quadro, caixa) for quadro in quadros)
                        for caixa in (LUGAR_DE_SEMPRE, LUGAR_DO_ALTO))
    desenho = f"desenho: {do_meio:.1f} no meio, {do_alto:.1f} no alto"
    if do_meio < TEM_ALGO or do_meio < MAIS_CHEIO * do_alto:
        return fica(desenho)
    registro_processos.registrar("shopee_video", PROCESSO_DO_LUGAR, NO_ALTO, desenho, ok=None)
    return lado, ocupado


def _tempo_coberto(tempos):
    """Os segundos cobertos por [(início, fim)], uma vez só onde eles se encontram."""
    total, ate = 0.0, 0.0
    for inicio, fim in sorted(tempos):
        total, ate = total + max(0.0, fim - max(inicio, ate)), max(ate, fim)
    return total


def _no_lugar_de_sempre(letra, marcas):
    """A letra e as marcas do texto que fica no meio da tela, num vídeo em que os outros vão no alto (_no_alto)."""
    return {chave: valor for chave, valor in letra.items() if chave not in ("no_comercial", "coluna")}, \
        {chave: valor for chave, valor in marcas.items() if chave not in ("no_alto", "meio_ao_lado")}


PROCESSO_DO_LUGAR = "edição do vídeo: lugar dos textos do estilo"
NO_ALTO, NO_MEIO = "no alto, ao lado da miniatura", "no meio da tela"


def _faixa(marcas):
    """
    (topo, pé) da faixa dos textos: TOPO a PE ou, no comercial da foto e no _no_alto, o alto da tela, ao lado da miniatura. No vídeo que
    vai com o Rótulo de IA (marcas["com_o_rotulo"]), o cartão do app fica mais alto, a seta sobe com ele, e o pé sobe junto.
    """
    if _la_em_cima(marcas):
        return TOPO_NO_COMERCIAL, PE_NO_COMERCIAL
    import edicao_video
    return TOPO, PE - (edicao_video.SUBIDA_COM_O_ROTULO_DE_IA if marcas.get("com_o_rotulo") else 0)


def _meio_da_faixa(marcas):
    """O meio dos textos na largura: o da tela ou o do lugar ao lado da miniatura (o comercial da foto, _no_alto e _ao_lado_dela)."""
    return marcas.get("meio_ao_lado", MEIO)


def _ao_lado_dela(escolhas):
    """
    (esquerda, direita) do lugar dos textos quando a miniatura desceu para baixo da coisa que o criador pôs nos dois cantos de cima
    (edicao_video.miniatura_abaixo), na altura deles: ficam ao lado dela, como em todo vídeo (pedido do Rafael de 25/12/2026,
    10h47: DECISOES.md, Shopee Vídeo). None quando ela está no canto de sempre ou acima deles.
    """
    import edicao_video
    desce, largura = escolhas.get(edicao_video.MINIATURA_ABAIXO) or (0, 0)
    if not desce or escolhas.get("miniatura") == edicao_video.SEM_MINIATURA:
        return None
    x, y = edicao_video.centro_da_miniatura(largura, escolhas.get("miniatura"), desce)
    if y + largura / 2 + FOLGA_DA_MINIATURA <= TOPO:
        return None
    borda = MEIO - LARGURA_DOS_TEXTOS // 2
    if x > MEIO:
        return borda, x - largura // 2 - FOLGA_DA_MINIATURA
    return x + largura // 2 + FOLGA_DA_MINIATURA, 2 * MEIO - borda


def _menor(linha, parte):
    """
    A linha com a letra diminuída, até MENOR_LETRA, e nunca aumentada: a que já veio menor que ela, para caber na coluna, passava por
    trás da miniatura.
    """
    return dict(linha, tam=min(linha["tam"], max(MENOR_LETRA, math.floor(linha["tam"] * parte))))


def _no_alto_do_comercial(linhas, letra, estilo):
    """
    (linhas, alturas, altura, centro) do bloco no alto do comercial da foto, pelo que se vê das letras: o acento da maiúscula não
    entra na barra de busca do app, e a cedilha não encosta no produto. A letra desce até o bloco caber.
    """
    for _vez in range(4):
        alturas, altura = _alturas_das_linhas(linhas, letra, estilo)
        alto = alturas[0] + _tinta(_frase(linhas[0]["palavras"], letra), letra, linhas[0]["tam"])[0]
        tinta = alturas[-1] + _tinta(_frase(linhas[-1]["palavras"], letra), letra, linhas[-1]["tam"])[1] - alto
        cabe = PE_NO_COMERCIAL - TOPO_NO_COMERCIAL
        if tinta <= cabe:
            break
        linhas = [_menor(linha, cabe / tinta) for linha in linhas]
    return linhas, alturas, altura, round(TOPO_NO_COMERCIAL + max(0, (cabe - tinta) / 2) - alto + altura / 2)


def _na_altura_da_faixa(linhas, letra, estilo, cabe):
    """(linhas, alturas, altura) do bloco, com a letra menor quando ele passa da altura da faixa (a do Rótulo de IA é mais baixa)."""
    alturas, altura = _alturas_das_linhas(linhas, letra, estilo)
    for _vez in range(4):
        if altura <= cabe:
            break
        linhas = [_menor(linha, cabe / altura) for linha in linhas]
        alturas, altura = _alturas_das_linhas(linhas, letra, estilo)
    return linhas, alturas, altura


def _centro_do_bloco(inicio, fim, altura, estilo, marcas):
    """
    O centro do bloco, sempre na faixa dos textos (_faixa) e fora dos rostos. Na Zoeira, o texto fica no alto da
    faixa, com o emoji embaixo dele; no Dinâmico, no lugar de CENTROS mais longe do detalhe do produto naquele tempo.
    Com o texto do criador ali naquele tempo (marcas["do_criador"]), o lugar é o que não encosta nele; None quando não há.
    """
    rostos = [(topo, base) for t0, t1, topo, base in marcas.get("rostos") or () if t0 < fim and t1 > inicio]
    topo_da_faixa, pe_da_faixa = _faixa(marcas)
    no_alto, embaixo = topo_da_faixa + FOLGA_DO_ALTO + altura / 2, pe_da_faixa - altura / 2
    if estilo == ZOEIRA:
        possiveis, longe = (no_alto, embaixo), lambda centro: 0 if centro == no_alto else -1
    else:
        ys = [y for t, _x, y in marcas.get("produto") or () if inicio - 1.5 <= t <= fim + 0.5] or \
             [y for _t, _x, y in marcas.get("produto") or ()]
        possiveis = [min(max(c, no_alto), embaixo) for c in CENTROS]
        longe = lambda centro: min(min((abs(centro - y) for y in ys), default=0), 160) - abs(centro - CENTROS[1]) * 0.3

    def coberto(centro, faixas):
        return sum(max(0, min(centro + altura / 2, base) - max(centro - altura / 2, topo)) for topo, base in faixas)
    criador = [(topo - FOLGA_DO_CRIADOR, base + FOLGA_DO_CRIADOR) for t0, t1, topo, base in marcas.get("do_criador") or ()
               if t0 < fim and t1 > inicio]
    if criador:
        # Também logo acima e logo abaixo do texto dele, dentro da faixa.
        possiveis = list(possiveis) + [c for topo, base in criador for c in (topo - altura / 2, base + altura / 2)
                                       if no_alto <= c <= embaixo]
    melhor = min(possiveis, key=lambda centro: (round(coberto(centro, criador)), coberto(centro, rostos), -longe(centro)))
    return None if coberto(melhor, criador) >= 1 else round(melhor)


def textos_no_lugar(blocos, estilo, letra, marcas, duracao):
    """
    Os textos do plano, cada palavra na linha, no tamanho e na altura dela, e os emojis de cada bloco no espaço que
    sobra embaixo dele. Devolve (textos, [(início, fim, y do espaço livre embaixo, bloco)]).
    """
    textos, lugares = [], []
    centro_de_antes = None
    for k, bloco in enumerate(blocos):
        inicio = max(0.0, bloco[0]["t"] - ADIANTA)
        seguinte = blocos[k + 1][0]["t"] - ADIANTA if k + 1 < len(blocos) else duracao
        # O último bloco (e o de antes de uma pausa) fica mais um pouco, para dar tempo de ler.
        fim = min(seguinte, max(bloco[-1]["fim"] + FICA_DEPOIS_DA_FALA, inicio + 0.9)) if bloco[0].get("numero") is not None \
            else min(seguinte, inicio + (duracao if marcas.get("na_caixinha") else O_CURTO_FICA), bloco[0].get("ate", duracao))
        if fim - inicio < MINIMO_DO_BLOCO:
            fim = min(seguinte, duracao, inicio + MINIMO_DO_BLOCO)
        # No tempo em que o alto está ocupado, o texto fica no lugar de sempre, mesmo com os outros no alto.
        fora_do_alto = marcas.get("no_alto") and any(de < fim and ate > inicio for de, ate in marcas.get("alto_ocupado") or ())
        da_letra, daqui = _no_lugar_de_sempre(letra, marcas) if fora_do_alto else (letra, marcas)
        linhas = _linhas_do_meme(bloco, da_letra) if estilo == ZOEIRA else _linhas_da_legenda(bloco, da_letra)
        faixa, na_de_sempre = _faixa(daqui), not _la_em_cima(daqui)
        if na_de_sempre:
            linhas, alturas, altura = _na_altura_da_faixa(linhas, da_letra, estilo, faixa[1] - faixa[0] - FOLGA_DO_ALTO)
            centro = _centro_do_bloco(inicio, fim, altura, estilo, daqui)
            # A perna do "g" e do "ç" desce mais que a conta da linha: o que se vê do bloco também fica acima do pé da faixa.
            desce = max(altura / 2, alturas[-1] - altura / 2 + _tinta(_frase(linhas[-1]["palavras"], da_letra), da_letra,
                                                                      linhas[-1]["tam"])[1])
            centro = None if centro is None else min(centro, math.floor(faixa[1] - desce))
        else:
            linhas, alturas, altura, centro = _no_alto_do_comercial(linhas, da_letra, estilo)
        if centro is None:
            continue                    # o texto do criador ocupa o lugar todo: o nosso não entra por cima dele
        # A legenda que pula de lugar a cada frase cansa: só muda quando a mudança é grande.
        if estilo == DINAMICO and na_de_sempre and centro_de_antes is not None and abs(centro - centro_de_antes) < 70 \
                and faixa[0] + altura / 2 <= centro_de_antes <= faixa[1] - desce:
            centro = centro_de_antes
        centro_de_antes = centro
        alto_do_bloco, x = centro - altura / 2, _meio_da_faixa(daqui)
        prontas = []
        for linha, meio in zip(linhas, alturas):
            prontas.append({"tam": linha["tam"], "y": round(alto_do_bloco + meio), **({"x": x} if x != MEIO else {}),
                            "palavras": [{"texto": _na_letra(p, letra), "t": round(max(0.0, p["t"] - ADIANTA), 2),
                                          "forte": bool(p["forte"])} for p in linha["palavras"]]})
        textos.append({"fim": round(fim, 2), "linhas": prontas, "faixa": list(faixa),
                       **({"coluna": _coluna(da_letra)} if fora_do_alto else {})})
        lugares.append((round(inicio, 2), round(fim, 2), round(alto_do_bloco + altura), bloco))
    return textos, lugares


TAMANHO_DO_EMOJI = 112


def emojis_no_lugar(lugares, marcas, duracao):
    """
    Os emojis no espaço livre logo embaixo do texto de cada um, na hora da palavra e até o texto sair: um de cada vez,
    com ENTRE_OS_EMOJIS de folga. O que não tem espaço (o texto de três linhas) fica de fora.
    """
    pela_palavra = dict(marcas.get("emojis") or ())
    achados = []
    for inicio, fim, pe, bloco in lugares:
        for palavra in bloco:
            nome = palavra.get("emoji") or pela_palavra.get(palavra.get("numero"))
            quando = max(inicio, palavra["t"])
            if not nome or fim - quando < 0.5 or (achados and quando - achados[-1]["t"] < ENTRE_OS_EMOJIS):
                continue
            tamanho = min(TAMANHO_DO_EMOJI, _faixa(marcas)[1] + (ABAIXO_DO_ALTO if marcas.get("no_alto") else 4) - pe)
            if tamanho < 76:
                continue
            achados.append({"nome": nome, "t": round(quando, 2), "fim": fim, "x": _meio_da_faixa(marcas),
                            "y": round(pe + tamanho / 2), "tam": tamanho})
            break
    return achados[:min(MAXIMO_DE_EMOJIS, max(2, round(duracao / 2.5)))]


# --- A câmera ---

def _produto_em(marcas, t):
    """Onde está o detalhe do produto no segundo t (o do momento, ou o meio da tela)."""
    achado = (MEIO, 600)
    for inicio, x, y in marcas.get("produto") or ():
        if inicio <= t + 0.3:
            achado = (x, y)
    return achado


def _sem_cortar_o_rosto(y, vezes, inicio, fim, marcas):
    """O centro do zoom que mantém na tela o alto do rosto de quem aparece nesse tempo (sem rosto, o pedido)."""
    topos = [topo for t0, t1, topo, _base in marcas.get("rostos") or () if t0 < fim and t1 > inicio]
    if not topos or vezes <= 1.001:
        return y
    return round(max(0, min(y, (min(topos) * vezes - 16) / (vezes - 1))))


def _chegadas(blocos, marcas, duracao):
    """A câmera que chega perto do produto na hora da palavra forte, com folga entre uma e outra."""
    chegadas = []
    for bloco in blocos:
        for palavra in bloco:
            if not palavra["forte"] or palavra["t"] < 0.8 or palavra["t"] > duracao - 1.0:
                continue
            if chegadas and palavra["t"] - chegadas[-1]["t"] < ENTRE_AS_CHEGADAS:
                continue
            x, y = _produto_em(marcas, palavra["t"])
            fim = round(min(duracao, palavra["t"] + FICA_PERTO), 2)
            vezes = PERTO_NO_COMERCIAL if marcas.get("da_foto") else CHEGA_PERTO
            y = _sem_cortar_o_rosto(y, vezes * CAMERA_ATE, palavra["t"], fim, marcas)
            chegadas.append({"t": round(palavra["t"] - 0.02, 2), "fim": fim, "vezes": vezes, "x": x, "y": y})
            break
    return chegadas


def cortes_do_video(video, duracao, limiar=0.30):
    """
    Os segundos em que o próprio vídeo passa de uma cena para outra (as nossas passagens caem neles: lição 9): o instante em que a cena
    nova já está inteira na tela.
    """
    return [fim for _inicio, fim in videos.trocas_de_cena(video, limiar) if 0.3 < fim < duracao - 0.3]


def cenas_do_dinamico(blocos, cortes, marcas, duracao, sorte=random):
    """
    (cenas, passagens): uma cena por frase, de CENA_MINIMA a CENA_MAXIMA, cada uma com um enquadramento e um empurrão
    lento diferentes do da anterior. As trocas caem primeiro nos cortes do próprio vídeo, para não brigar com eles, e
    depois no começo das frases; a mesma passagem nunca vem duas vezes seguidas. No comercial da foto, que já tem as cenas e a
    câmera dele, só os cortes dele, e a câmera quase não chega perto (PERTO_NO_COMERCIAL).
    """
    trocas = [0.0, duracao]
    for t in list(cortes) + ([] if marcas.get("da_foto") else [round(bloco[0]["t"] - ADIANTA, 2) for bloco in blocos[1:]]):
        if all(abs(t - outra) >= CENA_MINIMA for outra in trocas):
            trocas.append(t)
    inteiras = [0.0]
    for t in sorted(trocas)[1:]:                # a cena longa demais ganha uma troca no meio
        while t - inteiras[-1] > CENA_MAXIMA + CENA_MINIMA:
            inteiras.append(round(inteiras[-1] + (t - inteiras[-1]) / math.ceil((t - inteiras[-1]) / CENA_MAXIMA), 2))
        inteiras.append(round(t, 2))
    cenas, passagens, de_antes = [], [], ""
    for k, (inicio, fim) in enumerate(zip(inteiras, inteiras[1:])):
        x, y = _produto_em(marcas, (inicio + fim) / 2)
        de, ate = ((1.0, 1.08) if k % 3 == 0 else (1.16, 1.24) if k % 3 == 1 else (1.12, 1.03)) if not marcas.get("da_foto") \
            else ((1.0, PERTO_NO_COMERCIAL) if k % 2 == 0 else (PERTO_NO_COMERCIAL, 1.0))
        if marcas.get("camera_parada"):
            de = ate = 1.0
        y = _sem_cortar_o_rosto(y, max(de, ate), inicio, fim, marcas)
        cenas.append({"t": inicio, "fim": fim, "de": de, "ate": ate, "x": x, "y": y})
        if k:
            tipo, dura = sorte.choice([p for p in PASSAGENS if p[0] != de_antes])
            de_antes = tipo
            passagens.append({"t": round(inicio - dura / 2, 3), "fim": round(inicio + dura / 2, 3), "tipo": tipo, "para": k})
    return cenas, passagens


# --- O som ---

def _ganho(som, com_voz):
    alvo = REFERENCIA + (ABAIXO_DA_VOZ if com_voz else ABAIXO_DA_MUSICA)[som]
    return round(10 ** ((alvo - VOLUME_DOS_SONS[som]) / 20), 3)


def fundo_das_pausas(video, palavras):
    """
    Quantos dB o som das pausas fica abaixo do da fala (o meio de cada um, em janelas de 0,1 s); None sem pausas que
    deem para medir. Pouco abaixo, já há música ou barulho por baixo da voz.
    """
    janela = 0.1
    volumes = videos.som_por_janela(video, janela=janela)
    na_fala, na_pausa = [], []
    for i, volume in enumerate(volumes):
        t = (i + 0.5) * janela
        if any(p["t"] <= t <= p["fim"] for p in palavras):
            na_fala.append(volume)
        elif all(t < p["t"] - 0.15 or t > p["fim"] + 0.25 for p in palavras):
            na_pausa.append(volume)
    if len(na_fala) < 5 or len(na_pausa) < 5:
        return None
    return sorted(na_fala)[len(na_fala) // 2] - sorted(na_pausa)[len(na_pausa) // 2]


def sem_nada_por_baixo(video, palavras):
    """
    True quando, nas pausas curtas entre as palavras, o som cai mais de FUNDO_VAZIO dB abaixo do da fala: só há a voz no
    vídeo. Pede ao menos 2 pausas (o fim da fala conta como uma), porque a batida de uma música também tem falhas.
    """
    janela = 0.05
    volumes = videos.som_por_janela(video, janela=janela)
    na_fala = sorted(v for i, v in enumerate(volumes) if any(p["t"] <= (i + 0.5) * janela <= p["fim"] for p in palavras))
    pausas = [(a["fim"], b["t"]) for a, b in zip(palavras, palavras[1:]) if b["t"] - a["fim"] >= PAUSA_CURTA]
    if palavras and len(volumes) * janela - palavras[-1]["fim"] >= 2 * PAUSA_CURTA:
        pausas.append((palavras[-1]["fim"], len(volumes) * janela))
    mais_quietos = []
    for inicio, fim in pausas:
        dentro = [v for i, v in enumerate(volumes) if inicio <= i * janela and (i + 1) * janela <= fim + 1e-6]
        if dentro:
            mais_quietos.append(min(dentro))
    if len(na_fala) < 10 or len(mais_quietos) < 2:
        return False
    mais_quietos.sort()
    # Com um número par de pausas, vale a mais alta das duas do meio: na dúvida, há algo por baixo.
    return na_fala[len(na_fala) // 2] - mais_quietos[len(mais_quietos) // 2] > FUNDO_VAZIO


def _voz_irregular(video, palavras):
    """A parte baixa da voz está mais de VOZ_IRREGULAR dB abaixo da alta (quem fala longe do celular: lição 41)?"""
    volumes = [v for i, v in enumerate(videos.som_por_janela(video, janela=0.3))
               if any(p["t"] <= (i + 0.5) * 0.3 <= p["fim"] for p in palavras)]
    if len(volumes) < 6:
        return False
    volumes.sort()
    return volumes[int(len(volumes) * 0.9)] - volumes[int(len(volumes) * 0.15)] > VOZ_IRREGULAR


def som_do_plano(video, marcas, palavras, com_musica, musica, efeitos, duracao):
    """
    O som do vídeo em números: a voz (no volume das músicas), a nossa música só quando o vídeo não tem uma, baixa sob
    cada fala, e os efeitos. com_musica: o painel deixa a música entrar; musica: o arquivo dela. O silêncio entre as
    palavras vale mais que o que a IA ouviu (sem_nada_por_baixo), menos com a música que o robô já pôs (musica_certa); e o
    que toca por baixo e não é música, só barulho (separacao_shopee_video.sem_musica), não a segura.
    """
    com_som = not videos.mudo(video)
    com_voz = bool(palavras) and marcas.get("fala") != "conversa"
    ja_tem = com_som and marcas.get("musica") is True
    if com_voz and not marcas.get("musica_certa"):
        fundo = fundo_das_pausas(video, palavras) if not ja_tem else None
        ja_tem = (fundo is not None and fundo < FUNDO_JA_CHEIO) or (ja_tem and not sem_nada_por_baixo(video, palavras))
    if ja_tem and not marcas.get("musica_certa"):
        import separacao_shopee_video as separacao
        ja_tem = not separacao.sem_musica(video)
    entra = bool(com_musica and musica and not ja_tem)
    som = {"efeitos": [dict(e, ganho=_ganho(e["som"], com_voz)) for e in efeitos], "ja_tem_musica": bool(ja_tem)}
    if com_som and marcas.get("fala") != "conversa":
        import edicao_video
        ganho = edicao_video.ganho_do_som(videos.volume_do_som(video))
        som["original"] = {"ganho_db": ganho if com_voz or ja_tem or not entra else SOM_DE_FUNDO_COM_MUSICA,
                           "comprimir": com_voz and _voz_irregular(video, palavras)}
    if entra:
        som["musica"] = {"arquivo": musica, "de": videos.comeco_depois_da_abertura(musica),
                         "ganho_db": MUSICA_COM_VOZ if com_voz else 0.0,
                         "abaixar": _trechos_da_fala(palavras) if com_voz else []}
    return som


def _trechos_da_fala(palavras, folga=0.5):
    """[(início, fim)] da fala seguida, para a música baixar uma vez por frase, e não a cada palavra."""
    trechos = []
    for palavra in palavras:
        if trechos and palavra["t"] - trechos[-1][1] <= folga:
            trechos[-1][1] = max(trechos[-1][1], palavra["fim"])
        else:
            trechos.append([palavra["t"], palavra["fim"]])
    return [(round(a, 2), round(b, 2)) for a, b in trechos]


def comando_do_som(mudo, video, som, duracao, destino):
    """O ffmpeg que põe o som do plano no vídeo desenhado (mudo), sem mexer na imagem."""
    entradas, filtros, vozes = ["-i", mudo], [], []

    def entrada(*argumentos):
        entradas.extend(argumentos)
        return entradas.count("-i") - 1
    preparo = "aresample=48000,aformat=channel_layouts=stereo"
    original = som.get("original")
    if original:
        n = entrada("-i", video)
        filtro = f"[{n}:a:0]{preparo},volume={original['ganho_db']:g}dB"
        if original.get("comprimir"):
            filtro += ",acompressor=threshold=0.05:ratio=2.5:attack=10:release=200:knee=4:makeup=2.2"
        filtros.append(f"{filtro},afade=t=out:st={max(0.0, duracao - 0.2):.2f}:d=0.2[original]")
        vozes.append("[original]")
    musica = som.get("musica")
    if musica:
        n = entrada("-i", musica["arquivo"])
        # Da parte cheia dela, logo depois do que a abertura toca, repetida no vídeo mais longo que ela.
        filtro = (f"[{n}:a:0]{preparo},atrim=start={musica['de']:g},asetpts=PTS-STARTPTS,aloop=loop=-1:size=2000000000,"
                  f"atrim=0:{duracao:.3f},volume={musica['ganho_db']:g}dB,"
                  f"afade=t=in:st=0:d=0.05,afade=t=out:st={max(0.0, duracao - 0.5):.2f}:d=0.5")
        if musica["abaixar"]:
            # Baixa sob cada frase, com uma rampa curta de cada lado (lição 19: a curva exata, e não o automático).
            filtro += "," + videos.volume_nos_trechos(musica["abaixar"], MUSICA_SOB_A_VOZ, RAMPA)
        filtros.append(filtro + "[musica]")
        vozes.append("[musica]")
    for k, efeito in enumerate(som["efeitos"]):
        n = entrada("-i", os.path.join(PASTA, "sons", f"{efeito['som']}.flac"))
        atraso = round(max(0.0, efeito["t"]) * 1000)
        filtros.append(f"[{n}:a:0]{preparo},volume={efeito['ganho']:g},adelay={atraso}|{atraso}[efeito{k}]")
        vozes.append(f"[efeito{k}]")
    if not vozes:
        filtros.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{duracao:.3f}[som]")
    else:
        filtros.append(f"{''.join(vozes)}amix=inputs={len(vozes)}:normalize=0:duration=longest,"
                       f"apad=whole_dur={duracao:.3f},atrim=0:{duracao:.3f},alimiter=limit={LIMITE_DO_PICO}:level=disabled[som]")
    return (["ffmpeg", "-v", "error", "-y"] + entradas + ["-filter_complex", ";".join(filtros), "-map", "0:v:0", "-map",
            "[som]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-t", f"{duracao:.3f}", "-movflags",
            "+faststart", destino])


def musica_por_baixo(video, palavras, musica, destino):
    """
    O vídeo sem música nenhuma na edição normal (P447 1): a mesma imagem, com a nossa música por baixo, baixa sob cada
    fala (palavras: videos.palavras_faladas; sem fala, o som da cena é que fica baixo, por baixo da música). Devolve ""
    quando saiu em destino ou o porquê fixo de o vídeo ficar com o som dele.
    """
    duracao = videos.duracao(video)
    palavras = [{"texto": palavra, "t": inicio, "fim": fim} for inicio, fim, palavra in palavras]
    som = som_do_plano(video, {"musica": False}, palavras, True, musica, [], duracao)
    if not som.get("musica"):
        return JA_HA_ALGO_TOCANDO
    return juntar_o_som(video, {"video": video, "som": som, "duracao": duracao}, destino)


# --- O plano ---

def _textos_de_reserva(textos, duracao):
    """Sem os textos curtos da IA: a frase do começo (se ela não abriu sozinha na cena) e a vantagem que o robô já tem."""
    comeco = textos.get("nome") if textos.get("frase_na_cena") else textos.get("gancho") or textos.get("nome")
    frases = [t for t in (comeco, textos.get("vantagem")) if t]
    parte = duracao / 3                 # o fim é da chamada do robô
    return [{"inicio": round(k * parte + 0.1, 2), "texto": frase, "forte": max(frase.split(), key=len), "emoji": ""}
            for k, frase in enumerate(frases)]


def plano_do_video(video, estilo, nome, textos, legendas, duracao, marcas, com_legenda=True, com_musica=True, musica="",
                   cor=None, letra=None, sorte=random):
    """
    O plano do vídeo no estilo, ou None quando não há nenhum texto para pôr nele. legendas: as da fala, no tempo do
    áudio; com_legenda e com_musica: as escolhas do painel; cor: a do produto (RGB). Com textos["da_foto"] (o comercial feito
    com a foto do anúncio, e o lado da miniatura nele) ou textos["no_alto"] (o produto no lugar deles e o alto livre: _no_alto), os
    textos vão no alto da tela, ao lado dela (_faixa); com
    textos["ao_lado_dela"] (a miniatura desceu até a altura deles: _ao_lado_dela), na coluna que sobra; com
    textos["com_o_rotulo"] (o vídeo vai com o Rótulo de IA ligado), acima da seta, que sobe com o cartão do app.
    """
    palavras, chamada = palavras_da_legenda(legendas) if legendas else [], None
    letra = dict(letra or _letra_da_vez(estilo))
    de_cima, de_baixo, contorno = _cores_da_palavra_forte(cor, sorte)
    letra.update(branca=[BRANCO, BRANCO], forte=[de_cima, de_baixo] if estilo == DINAMICO else [de_cima, de_cima],
                 contorno=contorno if estilo == DINAMICO else PRETO)
    fala_do_produto = bool(palavras) and marcas.get("fala") != "conversa"
    if fala_do_produto and com_legenda:
        blocos = blocos_da_fala(palavras, marcas.get("fortes") or set(), LETRAS_DO_BLOCO[estilo])
    else:
        curtos = marcas.get("textos") or ([] if fala_do_produto else _textos_de_reserva(textos, duracao))
        chamada = tempo_da_chamada(textos, duracao)
        curtos = _fora_da_chamada(_na_troca(curtos, cortes_do_video(video, duracao)), chamada, duracao)
        curtos = (sem_a_caixinha_vazia if marcas.get("na_caixinha") else sem_um_vao_comprido)(
            curtos, caixinha_do_titulo.que_enchem(textos), chamada, duracao)
        blocos = _tempos_dos_textos(curtos, duracao)
    if not blocos:
        return None
    lado = textos.get("da_foto") or textos.get("no_alto")
    if lado:
        import edicao_video
        esquerda, _topo, direita, _base = edicao_video.caixa_do_alto(lado)
        esquerda += FOLGA_DA_MINIATURA if lado == edicao_video.MINIATURA_A_ESQUERDA else 0
        direita -= FOLGA_DA_MINIATURA if lado == edicao_video.MINIATURA_A_DIREITA else 0
        letra.update(no_comercial=True, coluna=direita - esquerda)
        marcas = dict(marcas, meio_ao_lado=round((esquerda + direita) / 2), **{"da_foto" if textos.get("da_foto") else "no_alto": True})
    elif textos.get("ao_lado_dela"):
        esquerda, direita = textos["ao_lado_dela"]
        letra["coluna"] = direita - esquerda
        marcas = dict(marcas, meio_ao_lado=round((esquerda + direita) / 2))
    suspense = None
    if estilo == ZOEIRA and not fala_do_produto and marcas.get("suspense") \
            and not com_coisa_na_beirada(textos.get("por_cima"), duracao):
        suspense = _lugar_do_suspense(marcas["suspense"], blocos, duracao, chamada)
    marcas = dict(marcas, do_criador=_do_criador(textos.get("por_cima")), com_o_rotulo=bool(textos.get("com_o_rotulo")),
                  camera_parada=com_coisa_na_beirada(textos.get("por_cima"), duracao))
    na_tela, lugares = textos_no_lugar(blocos, estilo, letra, marcas, duracao)
    if not na_tela:
        return None
    # A chamada vermelha desce junto com a miniatura e, no vídeo em que alguém fala, caía em cima da legenda: ninguém lia nenhuma das
    # duas (o vídeo da piscina que o Rafael mandou, 27/12/2026, 19h19). Fica a legenda, que é o que a pessoa está dizendo.
    sem_a_chamada = fala_do_produto and com_legenda and a_chamada_tapa(na_tela, textos, letra, duracao)
    if sem_a_chamada:
        textos = dict(textos, chamada="")
    if suspense is not None:
        for texto, (inicio, _fim, _pe, _bloco) in zip(na_tela, lugares):
            if inicio < suspense < texto["fim"]:
                texto["fim"] = round(suspense - 0.05, 2)
        lugares = [(a, min(b, round(suspense - 0.05, 2)) if a < suspense < b else b, pe, bloco)
                   for a, b, pe, bloco in lugares]
    emojis = [] if marcas.get("na_caixinha") else emojis_no_lugar(lugares, marcas, duracao)
    arremate = _hora_do_arremate(marcas, palavras, blocos)
    plano = {"video": os.path.abspath(video), "recorte": videos.recorte_da_tela(video), "duracao": round(duracao, 3),
             "estilo": estilo, "letra": letra, "textos": na_tela, "emojis": emojis, **({"chamada": list(chamada)} if chamada else {}),
             **({"sem_a_chamada": True} if sem_a_chamada else {}),
             **({"titulo": list(textos["titulo"]), "caixinha": list(caixinha_do_titulo.CAIXA)} if marcas.get("na_caixinha") else {})}
    if estilo == ZOEIRA:
        efeitos = _montar_a_zoeira(plano, blocos, lugares, marcas, duracao, arremate, suspense, fala_do_produto)
        da_chamada = _hora_da_chamada(duracao) if textos.get("chamada") else None
        if da_chamada is not None and all(abs(da_chamada - e["t"]) > 0.8 for e in efeitos if e["som"] != "pop"):
            efeitos.append({"som": "kaching", "t": da_chamada})
    else:
        efeitos = _montar_o_dinamico(plano, blocos, cortes_do_video(video, duracao), marcas, duracao, arremate, sorte)
    plano["som"] = som_do_plano(video, marcas, palavras, com_musica, musica, efeitos, duracao)
    # Onde o produto está no 1º quadro, para o holofote da cena da frase (cena_da_frase).
    plano["produto_no_comeco"] = [round(v) for v in _produto_em(marcas, 0.0)] if marcas.get("produto") else None
    return plano


def _hora_da_chamada(duracao):
    """O segundo do corpo em que a chamada do robô aparece por cima (a 3ª parte: edicao_video.horarios_dos_textos)."""
    import edicao_video
    horarios = edicao_video.horarios_dos_textos([None, None, "chamada"], duracao)
    return horarios[0][1] if horarios else None


def tempo_da_chamada(textos, duracao):
    """
    (de, até) em que a chamada vermelha do robô fica na tela, com a folga de um texto ao outro, ou None sem ela: os textos curtos
    do vídeo em que ninguém fala saem antes e só voltam depois. Dois textos juntos, ninguém lê nenhum. DECISOES.md, Shopee Vídeo.
    """
    import edicao_video
    horarios = edicao_video.horarios_dos_textos([None, None, "chamada"], duracao) if (textos or {}).get("chamada") else ()
    return next(((round(de - edicao_video.ENTRE_OS_TEXTOS, 2), round(ate + edicao_video.ENTRE_OS_TEXTOS, 2))
                 for _texto, de, ate in horarios), None)


def a_chamada_tapa(na_tela, textos, letra, duracao):
    """
    A chamada vermelha do robô (tempo_da_chamada, no lugar dela, que desce com a miniatura: textos["desce"]) cairia em cima de algum
    dos textos do plano?
    """
    import edicao_video
    quando = tempo_da_chamada(textos, duracao)
    if not quando:
        return False
    _esquerda, topo, _direita, pe = edicao_video.caixa_do_alto(desce=textos.get("desce") or 0)
    for texto in na_tela:
        entrada = min(palavra["t"] for linha in texto["linhas"] for palavra in linha["palavras"])
        alturas = [linha["y"] + valor for linha in texto["linhas"]
                   for valor in _tinta(" ".join(palavra["texto"] for palavra in linha["palavras"]), letra, linha["tam"])]
        if entrada < quando[1] and texto["fim"] > quando[0] and min(alturas) < pe and max(alturas) > topo:
            return True
    return False


def _fora_da_chamada(curtos, chamada, duracao):
    """
    Os textos curtos sem ficar na tela junto da chamada do robô (tempo_da_chamada): o que ainda estaria nela sai antes, o que entraria com
    ela espera ela sair, quando a imagem dele continua ali, e o que não daria tempo de ler (_comprido) fica de fora. Sem a espera, o último
    texto de uma amostra de 28/12/2026 sumia, porque a troca da cena dele caía 0,3 s antes do fim da chamada.
    """
    if not chamada:
        return curtos
    de, ate = chamada
    certos = []
    for texto, seguinte in zip(curtos, curtos[1:] + [None]):
        if texto["inicio"] < de:
            certos.append(dict(texto, fim=round(min(texto.get("fim") or de, de), 2)))
        else:
            certos.append(dict(texto, inicio=max(texto["inicio"], ate)))
        sai = min(certos[-1].get("fim") or duracao, max(seguinte["inicio"], ate) if seguinte else duracao)
        na_tela = sai - certos[-1]["inicio"]
        if texto["inicio"] < ate and (na_tela < MOMENTO_CURTO or _comprido(texto["texto"], na_tela)):
            certos.pop()
    return certos


def sem_um_vao_comprido(curtos, enchem, chamada, duracao):
    """
    Os textos curtos do vídeo sem um trecho comprido (VAO_SEM_NADA) sem nada para ler, como o das cenas em que a IA não teve o que dizer
    (5 s numa amostra de 28/12/2026): nele entra um dos que servem em qualquer cena (enchem: a vantagem e o nome do produto), uma vez cada
    um, quando não repete a ideia de outro texto do vídeo.
    """
    na_tela = sorted([(texto["inicio"], min(texto.get("fim") or duracao, texto["inicio"] + O_CURTO_FICA)) for texto in curtos]
                     + ([chamada] if chamada else [])) + [(duracao, duracao)]
    ditas = [_ideias(texto["texto"]) for texto in curtos]
    livres = [frase for frase in enchem if all(len(_ideias(frase) & dita) < 2 and _ideias(frase) != dita for dita in ditas)]
    novos, agora = [], 0.0
    for de, ate in na_tela:
        while de - agora > VAO_SEM_NADA:
            entra = agora + (ENTRA_NO_VAO if agora else ADIANTA)
            frase = next((frase for frase in livres if len(frase) <= letras_no_tempo(min(O_DO_VAO_FICA, de - entra))), None)
            if frase is None:
                break
            livres.remove(frase)
            agora = min(entra + O_DO_VAO_FICA, de)
            novos.append({"inicio": round(entra, 2), "fim": round(agora, 2), "texto": frase, "forte": max(frase.split(), key=len),
                          "emoji": ""})
        agora = max(agora, ate)
    return sorted(curtos + novos, key=lambda texto: texto["inicio"])


def sem_a_caixinha_vazia(curtos, enchem, chamada, duracao):
    """
    Os textos curtos do vídeo com a caixinha (caixinha_do_titulo), que nunca fica vazia. Cada um sai quando a imagem dele sai (o "fim") ou
    depois de O_CURTO_FICA, e, no vão até o seguinte, entram os que servem em qualquer cena (enchem: a vantagem e o nome do produto), um de
    cada vez; o vão curto (VAO_PARA_OUTRO), o próprio texto cobre. A chamada vermelha (de, até) também vai dentro dela.
    """
    cheios, vez = [], 0
    for inicio, fim in ((0.0, chamada[0]), (chamada[1], duracao)) if chamada else ((0.0, duracao),):
        agora, daqui = inicio, []
        for texto in sorted((texto for texto in curtos if inicio <= texto["inicio"] < fim), key=lambda t: t["inicio"]) + [None]:
            vem = texto["inicio"] if texto else fim
            while vem - agora > (VAO_PARA_OUTRO if daqui else CAIXINHA_VAZIA):
                perto = {outro["texto"] for outro in daqui[-1:] + ([texto] if texto else [])}
                frase = next((frase for frase in enchem[vez:] + enchem[:vez]
                              if frase not in perto and len(frase) <= letras_no_tempo(vem - agora - DE_UM_AO_OUTRO)), None)
                if frase is None:
                    break
                sai = vem if vem - agora - O_CURTO_FICA <= VAO_PARA_OUTRO else agora + O_CURTO_FICA
                daqui.append({"inicio": round(agora + ADIANTA, 2), "fim": sai, "texto": frase, "forte": max(frase.split(), key=len),
                              "emoji": ""})
                agora, vez = sai, (enchem.index(frase) + 1) % len(enchem)
            if daqui:
                daqui[-1]["fim"] = vem
            if texto:
                agora = min(fim, max(texto["inicio"] + O_DELA_FICA, min(texto.get("fim") or duracao, texto["inicio"] + O_CURTO_FICA)))
                daqui.append(dict(texto, fim=agora))
        cheios += [dict(texto, fim=round(texto["fim"], 2)) for texto in daqui]
    return cheios


def _hora_do_arremate(marcas, palavras, blocos):
    """O segundo da palavra mais forte do vídeo (a tremida ou o impacto): a que a IA disse ou a forte do último texto."""
    numero = marcas.get("arremate")
    if numero is not None and numero < len(palavras) and marcas.get("fala") != "conversa":
        return palavras[numero]["t"]
    fortes = [p["t"] for bloco in blocos[1:] for p in bloco if p["forte"]]
    return fortes[-1] if fortes else None


def _lugar_do_suspense(quando, blocos, duracao, chamada=None):
    """
    O começo do "tan tan taaan", que pede a tela sem texto: o mais perto da hora que a IA deu, entre o fim de um texto e
    o começo do seguinte (blocos), fora do tempo da chamada do robô (tempo_da_chamada); None sem um vão em que ele caiba perto dela.
    """
    precisa = NOTAS_DO_SUSPENSE[-1] + FICA_DO_SUSPENSE + 0.25
    vaos, (da_chamada, volta) = [], chamada or (math.inf, -math.inf)
    for bloco, seguinte in zip(blocos, blocos[1:]):
        cedo, tarde = bloco[-1]["fim"] + 0.4, seguinte[0]["t"] - precisa
        for de, ate in ((cedo, min(tarde, da_chamada - precisa)), (max(cedo, volta), tarde)):
            if de <= ate:
                vaos.append(round(min(max(quando, de), ate), 2))
    perto = min(vaos, key=lambda t: abs(t - quando), default=None)
    return perto if perto is not None and abs(perto - quando) <= 3.0 else None


def _montar_a_zoeira(plano, blocos, lugares, marcas, duracao, arremate, suspense, com_voz):
    """A câmera e os sons da Zoeira no plano. Devolve os efeitos sonoros [{"som", "t"}]."""
    x, y = _produto_em(marcas, duracao / 2)
    y = _sem_cortar_o_rosto(y, CAMERA_ATE, 0, duracao, marcas)
    parada = marcas.get("camera_parada")
    plano.update(entrada="pulo", camera={"ate": 1.0 if parada else CAMERA_ATE, "x": x, "y": y},
                 aproximacoes=[] if parada else _chegadas(blocos, marcas, duracao), degraus=[], tremores=[])
    efeitos, ultimo_pop = [], -9.0 if com_voz else 0.0      # sem voz, o arranhão de disco abre o vídeo
    for inicio, _fim, _pe, _bloco in lugares:
        if inicio - ultimo_pop >= 1.6:
            efeitos.append({"som": "pop", "t": inicio})
            ultimo_pop = inicio
    for emoji in plano["emojis"][:2]:
        efeitos.append({"som": "boing", "t": emoji["t"]})
    if suspense is not None:
        px, py = _produto_em(marcas, suspense)
        plano["degraus"].append({"t": suspense, "x": px, "y": py, "notas": list(NOTAS_DO_SUSPENSE),
                                 "passo": PASSO_DO_SUSPENSE, "fica": FICA_DO_SUSPENSE})
        fim = suspense + NOTAS_DO_SUSPENSE[-1] + FICA_DO_SUSPENSE
        plano["aproximacoes"] = [c for c in plano["aproximacoes"] if c["fim"] < suspense or c["t"] > fim]
        efeitos.append({"som": "sting", "t": suspense})
    if arremate is not None:
        plano["tremores"].append(round(arremate, 2))
        efeitos.append({"som": "badumtss", "t": round(arremate + 0.05, 2)})
        efeitos = [e for e in efeitos if e["som"] != "boing" or abs(e["t"] - arremate) > 1.0]
    if not com_voz:
        plano["tremores"].insert(0, 0.15)
        efeitos.append({"som": "scratch", "t": 0.12})
    return efeitos


def _montar_o_dinamico(plano, blocos, cortes, marcas, duracao, arremate, sorte):
    """As cenas, as passagens, as luzes e os sons do Dinâmico no plano. Devolve os efeitos sonoros."""
    cenas, passagens = cenas_do_dinamico(blocos, cortes, marcas, duracao, sorte)
    plano.update(entrada="foco", cenas=cenas, passagens=passagens, impactos=[], faixas_de_luz=[])
    plano["emojis"] = []                # o Dinâmico é o comercial: sem emoji
    efeitos = [{"som": "whoosh", "t": round(max(0.0, p["t"] - 0.12), 2)} for p in passagens]
    # O impacto na palavra mais forte ou, com uma passagem em cima dela, na forte mais perto que está livre.
    livres = [p["t"] for bloco in blocos for p in bloco
              if p["forte"] and p["t"] > 0.5 and all(not q["t"] - 0.3 < p["t"] < q["fim"] + 0.25 for q in passagens)]
    if arremate is not None and livres:
        hora = round(min(livres, key=lambda t: abs(t - arremate)), 2)
        plano["impactos"].append(hora)
        efeitos.append({"som": "impacto", "t": hora})
    if len(cenas) >= 3:
        cena = max(cenas[1:], key=lambda c: c["fim"] - c["t"])
        meio = (cena["t"] + cena["fim"]) / 2
        plano["faixas_de_luz"].append([round(meio - 0.5, 2), round(meio + 0.5, 2)])
    return efeitos


# --- O corpo ---

SEM_O_DESENHO, DESENHO_LENTO, DESENHO_FECHADO = "o desenho falhou", "o desenho passou do tempo", "o desenho não abriu"
SEM_O_SOM = "o som não saiu"
JA_HA_ALGO_TOCANDO = "já há algo tocando por baixo da fala"
FALHAS_DO_ESTILO = (SEM_O_DESENHO, DESENHO_LENTO, DESENHO_FECHADO, SEM_O_SOM)


# O que a conta do plano acha antes de desenhar (defeitos_do_plano): com um deles, vai a edição normal.
DOIS_TEXTOS, LINHA_NA_OUTRA = "dois textos ao mesmo tempo", "uma linha encostada na outra"
FORA_DO_LUGAR, RAPIDO, EMOJI_NO_TEXTO = "texto fora do lugar dele", "texto rápido demais", "emoji por cima do texto"
DEFEITOS_DO_PLANO = (DOIS_TEXTOS, LINHA_NA_OUTRA, FORA_DO_LUGAR, RAPIDO, EMOJI_NO_TEXTO)
RAPIDO_PARA_LER = 0.12              # s: nem um piscar


def defeitos_do_plano(plano, onde=None):
    """
    Os defeitos que os números do plano já mostram, sem desenhar; [] sem nenhum: dois textos juntos, uma linha encostada
    na outra (o acento), texto fora da faixa dele (_faixa) ou do que o app mostra, texto que mal aparece e emoji por
    cima de palavra. onde, uma lista, ganha de que lado e por quantos px cada texto passou do lugar dele, para o registro.
    Pedido do Rafael (23/12/2026, 22h11): DECISOES.md, Trabalho com o Claude.
    """
    letra, textos, achados = plano["letra"], plano["textos"], set()
    da_chamada, volta = plano.get("chamada") or (math.inf, math.inf)
    entradas = [min(p["t"] for linha in texto["linhas"] for p in linha["palavras"]) for texto in textos]
    caixas = []
    for n, (texto, entrada, seguinte) in enumerate(zip(textos, entradas, entradas[1:] + [plano["duracao"] + 9]), 1):
        if texto["fim"] > seguinte + 0.02 or entrada < volta - 0.1 and texto["fim"] > da_chamada + 0.1:
            achados.add(DOIS_TEXTOS)
        if texto["fim"] - entrada < RAPIDO_PARA_LER:
            achados.add(RAPIDO)
        pe_de_antes, (topo, base) = None, texto.get("faixa") or (TOPO, PE)
        for linha in texto["linhas"]:
            frase = " ".join(palavra["texto"] for palavra in linha["palavras"])
            alto, pe = (linha["y"] + valor for valor in _tinta(frase, letra, linha["tam"]))
            meia = _largura(frase, letra, linha["tam"]) / 2 + linha["tam"] * CONTORNO_POR_TAMANHO
            if pe_de_antes is not None and alto < pe_de_antes - 1.5:
                achados.add(LINHA_NA_OUTRA)
            passou, lado = max((topo - 20 - alto, "acima"), (pe - base - 8, "abaixo"),
                               (meia - (texto.get("coluna") or _coluna(letra)) / 2 - 12, "dos lados"))
            if passou > 0:
                achados.add(FORA_DO_LUGAR)
                if onde is not None:
                    onde.append(f"o texto {n} de {len(textos)} passa {math.ceil(passou)} px {lado}")
            pe_de_antes = pe
        caixas.append((entrada, texto["fim"], pe_de_antes))
    for emoji in plano.get("emojis") or ():
        alto = emoji["y"] - emoji["tam"] / 2
        if any(de < emoji["fim"] and ate > emoji["t"] and pe is not None and alto < pe - emoji["tam"] * 0.12
               for de, ate, pe in caixas):
            achados.add(EMOJI_NO_TEXTO)
    return [defeito for defeito in DEFEITOS_DO_PLANO if defeito in achados]


def desenhar(plano, destino, espera=LIMITE_DO_DESENHO):
    """O vídeo do plano, sem som, em destino, num processo à parte. Devolve "" ou o porquê fixo."""
    programa = os.path.join(os.path.dirname(os.path.abspath(__file__)), "desenho_dos_estilos.py")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8",
                                     dir=os.path.dirname(os.path.abspath(destino))) as arquivo:
        json.dump(plano, arquivo, ensure_ascii=False)
    try:
        feito = subprocess.run(["nice", "-n", "5", sys.executable, programa, arquivo.name, destino], capture_output=True,
                               timeout=espera)
    except subprocess.TimeoutExpired:
        return DESENHO_LENTO
    except OSError:
        return DESENHO_FECHADO
    finally:
        os.remove(arquivo.name)
    if feito.returncode or not os.path.exists(destino):
        erro = (feito.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        logger.warning(f"⚠️ [Estilos] O desenho falhou: {(erro or ['sem motivo'])[-1][:200]}")
        return SEM_O_DESENHO
    return ""


def com_a_caixinha(video, titulo, destino):
    """
    O vídeo em destino só com a caixinha no lugar do título do criador (caixinha_do_titulo), com o som dele: é em cima dele que a edição
    Normal põe os textos e a miniatura. Devolve "" ou o porquê fixo.
    """
    plano = {"video": os.path.abspath(video), "recorte": videos.recorte_da_tela(video), "duracao": round(videos.duracao(video), 3),
             "so_a_caixinha": True, "titulo": list(titulo), "caixinha": list(caixinha_do_titulo.CAIXA)}
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino))) as pasta:
        mudo = os.path.join(pasta, "mudo.mp4")
        porque = desenhar(plano, mudo)
        if porque:
            return porque
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mudo, "-i", video, "-map", "0:v:0", "-map", "1:a:0?", "-c", "copy",
                            "-movflags", "+faststart", destino], capture_output=True, timeout=120, check=True)
        except (OSError, subprocess.SubprocessError):
            return SEM_O_SOM
    videos.mesmo_som(video, destino)
    return ""


def primeiro_quadro(plano, pasta):
    """O 1º quadro do vídeo do plano, sem nenhum texto nem emoji nosso, em PNG (bytes): o que está atrás da cena da frase."""
    limpo, caminho = dict(plano, textos=[], emojis=[]), os.path.join(pasta, "plano_do_quadro.json")
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(limpo, arquivo, ensure_ascii=False)
    programa = os.path.join(os.path.dirname(os.path.abspath(__file__)), "desenho_dos_estilos.py")
    subprocess.run([sys.executable, programa, caminho, pasta, "0"], capture_output=True, timeout=60, check=True)
    with open(os.path.join(pasta, "q_00.00.png"), "rb") as arquivo:
        return arquivo.read()


def juntar_o_som(mudo, plano, destino, espera=180):
    """O vídeo desenhado com o som do plano, em destino. Devolve "" ou o porquê fixo."""
    try:
        feito = subprocess.run(comando_do_som(mudo, plano["video"], plano["som"], plano["duracao"], destino),
                               capture_output=True, timeout=espera)
    except (OSError, subprocess.SubprocessError):
        return SEM_O_SOM
    return "" if feito.returncode == 0 and os.path.exists(destino) else SEM_O_SOM


# O último corpo feito neste processo: o porquê, as marcas da IA e o plano, para as amostras mostrarem.
ULTIMO = {}


def corpo(video, estilo, nome, textos, destino, escolhas=None, musica="", cor=None):
    """
    O corpo do vídeo no estilo, em destino. Devolve (porquê, plano): porquê "" quando saiu; senão, o texto fixo de o
    vídeo ir com a edição normal (o destino não fica pela metade). escolhas: as do painel (legenda, musica). Um erro
    no estilo nunca deixa a pessoa sem o vídeo: vai a edição normal, e o registro diz qual foi o erro.
    """
    if estilo not in (ZOEIRA, DINAMICO):
        return "o estilo é o normal", None
    try:
        return _corpo(video, estilo, nome, textos, destino, escolhas or {}, musica, cor)
    except Exception as e:
        porque = f"erro ({type(e).__name__})"
        ULTIMO.update(porque=porque)
        registro_processos.registrar("shopee_video", PROCESSO, NAO_SAIU, porque, ok=False)
        return porque, None


def _corpo(video, estilo, nome, textos, destino, escolhas, musica, cor):
    import edicao_video
    comeco = time.monotonic()
    duracao = videos.duracao(video)
    porque = porque_nao_serve(video, textos, duracao)
    plano, marcas, na_ia, onde = None, {}, 0.0, []
    if not porque:
        textos = dict(textos, ao_lado_dela=_ao_lado_dela(escolhas))
        legendas, _sem = edicao_video.legendas_da_fala(textos)
        legendas = edicao_video.legendas_no_tempo(video, legendas)[0]
        antes_da_ia = time.monotonic()
        marcas = marcas_da_ia(video, estilo, nome, palavras_da_legenda(legendas) if legendas else [], duracao, textos)
        na_ia = time.monotonic() - antes_da_ia
        if textos.get("tem_musica") is True:
            # Basta uma das duas respostas da IA (ou o robô, que já pôs a dele com a narração) dizer que há música.
            marcas["musica"] = True
            marcas["musica_certa"] = bool(textos.get("musica_certa"))
        marcas["na_caixinha"] = bool(textos.get("titulo") and escolhas.get("miniatura") != edicao_video.SEM_MINIATURA)
        textos["no_alto"], marcas["alto_ocupado"] = _no_alto(video, textos, marcas, escolhas, duracao) if not marcas["na_caixinha"] \
            else (escolhas.get("miniatura") or edicao_video.MINIATURA_A_DIREITA, [])
        plano = plano_do_video(video, estilo, nome, textos, legendas, duracao, marcas,
                               com_legenda=escolhas.get("legenda", True), com_musica=escolhas.get("musica", True),
                               musica=musica, cor=cor)
        porque = ", ".join(defeitos_do_plano(plano, onde)) if plano else "nenhum texto para o estilo"
    if not porque:
        with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino))) as pasta:
            mudo, pronto = os.path.join(pasta, "mudo.mp4"), os.path.join(pasta, "pronto.mp4")
            porque = desenhar(plano, mudo) or juntar_o_som(mudo, plano, pronto)
            if not porque:
                os.replace(pronto, destino)
    gasto = time.monotonic() - comeco
    ULTIMO.update(porque=porque, marcas=marcas, plano=plano, segundos=gasto, na_ia=na_ia)
    # O defeito no plano conta como falha: o checkup o mostra, para o Claude ver por que o plano saiu assim.
    falhou = porque in FALHAS_DO_ESTILO or porque.split(", ")[0] in DEFEITOS_DO_PLANO
    registro_processos.registrar("shopee_video", PROCESSO, NOMES[estilo] if not porque else
                                 NAO_SAIU if falhou else NORMAL_NO_LUGAR,
                                 "; ".join([porque, *onde]) if porque else f"{duracao:.0f} s de vídeo em {gasto:.0f} s, {na_ia:.0f} s da IA",
                                 ok=not porque or (False if falhou else None))
    return porque, plano


# --- As amostras ---

# O que mostrar: o estilo, se alguém fala no vídeo e, no sem fala, se ele leva a narração por voz de IA (P447 1).
AMOSTRAS = ((ZOEIRA, True, False), (DINAMICO, True, False), (DINAMICO, False, False), (ZOEIRA, False, True))
# A da edição normal com os textos do momento, só quando pedida: vai com o vídeo, a foto e o que o Editar ✏️ guarda, para o
# Claude a refazer com e sem uma coisa, sem gastar a IA.
SO_QUANDO_PEDIDAS = ((NORMAL, False, False),)
VIDEOS_OLHADOS = 40


def _uma_amostra(pedido, arquivo, foto, nome, destino, anotar=None):
    """
    O vídeo editado como no pedido na hora (assistente_shopee_video._editar), com pressa. Devolve (motivo, como, conta). anotar
    recebe o que o editar_para_postar anota.
    """
    import api_gemini
    import edicao_video
    import narracao_shopee_video as narracao
    estilo, _com_fala, narrar = pedido
    com_o_som, tem_musica = arquivo, False
    with api_gemini.com_pressa() as pressa:
        if narrar:
            narrado = os.path.splitext(destino)[0] + "_narrado.mp4"
            if narracao.narrar_para_postar(arquivo, nome, narrado, sorteada=narracao.COM_A_VOZ) == narracao.COM_A_VOZ:
                com_o_som, tem_musica = narrado, narracao.com_a_nossa_musica(arquivo)
        try:
            motivo, como, _detalhe = edicao_video.editar_para_postar(
                com_o_som, foto, destino, nome, estilo=estilo, tem_musica=tem_musica,
                **({"anotar": anotar} if anotar is not None else {}))
        finally:
            if com_o_som != arquivo:
                os.remove(com_o_som)
    return motivo, como, pressa.resumo()


def _nome_da_amostra(amostra):
    """"dinamico-sem-fala": como o quais do video_ia.yml pede só algumas das amostras."""
    return f"{amostra[0]}-{'com' if amostra[1] else 'sem'}-fala"


def fazer_as_amostras(quais=""):
    """
    No servidor: uma amostra de cada linha de AMOSTRAS, com vídeos da fonte do robô, nos casos do Claude (casos_robo),
    com o plano de cada uma, o vídeo como veio e, nas sem narração, o mesmo vídeo com a edição de sempre, sem o estilo
    (o antes e o depois que o Claude mostra ao Rafael). Nada é postado nem mandado a ninguém, e o log só tem números.
    quais: só estas (_nome_da_amostra, também a SO_QUANDO_PEDIDAS), separadas por vírgula; vazio, todas as AMOSTRAS.
    """
    import casos_robo
    import edicao_video
    import narracao_shopee_video as narracao
    pedidas = {nome.strip() for nome in quais.split(",") if nome.strip()}
    faltam, feitas, olhados = [a for a in AMOSTRAS + SO_QUANDO_PEDIDAS * bool(pedidas)
                               if not pedidas or _nome_da_amostra(a) in pedidas], 0, 0
    total = len(faltam)
    pasta = casos_robo.guardar(None, "estilos", "amostra", "os estilos da edição do servidor, para o Claude ver")
    if not pasta:
        print("O caso não abriu")
        return 1
    for _id, arquivo, link, _legenda in narracao._candidatos():
        if not faltam or olhados >= VIDEOS_OLHADOS:
            break
        if not arquivo or not link or not os.path.exists(arquivo) or not arquivo.lower().endswith(".mp4"):
            continue
        duracao = videos.duracao(arquivo)
        if not DURACAO_DO_ESTILO[0] <= duracao <= 40:
            continue
        olhados += 1
        com_fala = not narracao.sem_fala(arquivo)
        pedido = next((a for a in faltam if a[1] == com_fala), None)
        produto = narracao._produto(link) if pedido else None
        if not produto:
            continue
        nome, foto, _link = produto
        porque = porque_nao_serve(arquivo, edicao_video.textos_da_tela(arquivo, nome), duracao)
        if porque:
            # Antes da edição inteira: o vídeo que não serve sairia com a normal, uns 2 min de trabalho à toa.
            print(f"Vídeo {olhados} ({duracao:.0f} s) não serve: {porque}")
            continue
        numero, comeco = feitas + 1, time.monotonic()
        destino = os.path.join(pasta, f"{numero}_{pedido[0]}_{'com_fala' if com_fala else 'sem_fala'}.mp4")
        ULTIMO.clear()
        anotado = {} if pedido[0] == NORMAL else None
        motivo, como, conta = _uma_amostra(pedido, arquivo, foto, nome, destino, anotado)
        porque = motivo if pedido[0] == NORMAL else ULTIMO.get("porque", "a edição não chegou ao estilo")
        das_etapas = registro_processos.sequencia("shopee_video", edicao_video.PROCESSO_DAS_ETAPAS, "2000-01-01 00:00:00")
        print(f"Amostra {numero}: {NOMES[pedido[0]]}, {'com' if com_fala else 'sem'} fala"
              f"{', com a narração' if pedido[2] else ''}, vídeo de {duracao:.0f} s, "
              f"{time.monotonic() - comeco:.0f} s de trabalho (o estilo {ULTIMO.get('segundos', 0):.0f} s, "
              f"{ULTIMO.get('na_ia', 0):.0f} s da IA): {porque or 'no estilo'}{f'; {motivo}' if motivo else ''}; {conta}"
              + (f"; {das_etapas[-1][3]}" if das_etapas else ""))
        with open(os.path.join(pasta, f"{numero}.json"), "w", encoding="utf-8") as saida:
            json.dump({"nome": nome, "estilo": pedido[0], "como": como, "conta": conta, **ULTIMO, **(anotado or {})}, saida,
                      ensure_ascii=False, indent=1, default=list)
        if porque:
            if os.path.exists(destino):
                os.remove(destino)
            continue                    # o vídeo que não serviu dá a vez a outro
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", arquivo, "-vf", "scale=360:-2", "-crf", "30", "-c:a", "aac",
                        "-b:a", "96k", os.path.join(pasta, f"{numero}_como_veio.mp4")], timeout=180)
        if pedido[0] == NORMAL:
            shutil.copy(arquivo, os.path.join(pasta, f"{numero}_fonte.mp4"))
            with open(os.path.join(pasta, f"{numero}_foto.jpg"), "wb") as saida:
                saida.write(foto)
        elif not pedido[2]:
            _uma_amostra(("",) + pedido[1:], arquivo, foto, nome, os.path.join(pasta, f"{numero}_sem_estilo.mp4"))
        faltam.remove(pedido)
        feitas += 1
    print(f"Amostras nos casos: {feitas} de {total} ({olhados} vídeo(s) olhado(s))")
    return 0 if feitas else 1


def main(argumentos):
    if argumentos[:1] == ["amostras"]:
        logging.disable(logging.CRITICAL)
        return fazer_as_amostras(*argumentos[1:2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    # O edicao_video importa este módulo pelo nome: as amostras rodam nele, e não numa 2ª cópia, sem o ULTIMO da edição.
    import estilos_da_edicao
    sys.exit(estilos_da_edicao.main(sys.argv[1:]))
