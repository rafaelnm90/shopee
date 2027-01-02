#!/usr/bin/env python3
"""
A narração por voz de IA nos vídeos sem fala da Shopee Vídeo: uma fala curta, de quem mostra um achado para uma amiga, que a
IA escreve vendo o vídeo (gancho, problema, solução e chamada, só com o que o vídeo e o nome do produto mostram) e o servidor
monta só com as frases que servem, sem marca, preço nem promessa (montar_a_fala), narrada por uma voz grátis feita no
próprio servidor (o Kokoro, de código aberto), com a música ou o som do vídeo baixinho por baixo, que sobe um pouco onde a
voz para (onde_o_fundo_sobe), e editada como os vídeos de sempre (o Editor 2, com a legenda da fala).

As amostras da P353 1 (resposta do Rafael em 01/12/2026): 3 vídeos sem fala da Fonte dos Vídeos do robô, cada um na
voz de mulher e na de homem, só no privado do Rafael (fazer_as_amostras).

Nos vídeos que vão ao ar, a P355 1 (03/12/2026): metade dos vídeos sem fala vai com a narração na voz de mulher, e a
outra metade como antes, só com a música, um e outro, para o checkup comparar as visualizações (narrar_para_postar,
que o rascunho do robô, robo_shopee_video.copiar_para_o_rascunho, e o modo assistente, assistente_shopee_video._editar,
chamam antes da edição). O vídeo de um amigo no grupo dos amigos também vai com ela em metade das vezes, por sorteio,
fora dessa medição (sorteada, P447 1). A voz é sintética: no robô, o vídeo narrado vai com o Rótulo de IA ligado (P8), e
no modo assistente e no grupo a mensagem lembra de ligá-lo.

Usado pelo workflow video_ia.yml (só à mão):
    python3 narracao_shopee_video.py instalar   # o Kokoro no servidor (o pacote e o modelo), só o que falta
    python3 narracao_shopee_video.py amostras   # as 3 amostras no privado do Rafael

O log do Actions é público: saem só estados e números; a fala, o produto e o vídeo vão só no privado.
Decisões do Rafael (P353 1 e P355 1): DECISOES.md, Shopee Vídeo.
Decisão do Rafael (P447 1): DECISOES.md, Trabalho com o Claude.
"""
import asyncio
import concurrent.futures
import importlib.util
import json
import logging
import math
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import wave
from collections import OrderedDict, namedtuple

import db
import promessas
import registro_processos
import videos

logger = logging.getLogger(__name__)

PASTA = os.path.join(os.path.expanduser("~"), "shopee_video", "narracao")
PASTA_DA_VOZ = os.path.join(os.path.expanduser("~"), "shopee_video", "voz")
# O Kokoro (licença Apache 2.0): o modelo e as vozes nos arquivos oficiais do pacote kokoro-onnx. O pacote fica fora
# do requirements.txt (o onnxruntime pesaria no CI e em cada deploy): o `instalar` o põe no venv do servidor, e sem ele
# o vídeo da vez da voz vai sem ela, com o porquê no registro (SEM_A_VOZ_NO_SERVIDOR), que o checkup mostra.
ENDERECO_DO_MODELO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
ARQUIVOS_DO_MODELO = ("kokoro-v1.0.onnx", "voices-v1.0.bin")
PACOTE = "kokoro-onnx>=0.4,<1"
# Abaixo disto livre no disco, o modelo não é baixado: o servidor não pode lotar (pedido do Rafael).
LIVRE_PARA_BAIXAR = 3 * 1024 ** 3
IDIOMA = "pt-br"
# As vozes do português do Brasil do Kokoro (pf_ de mulher, pm_ de homem); sem a da lista, a 1ª do mesmo tipo.
VOZES = (("mulher", "pf_dora"), ("homem", "pm_alex"))
FRASE_DO_TESTE = "Teste da voz para os vídeos da Shopee."

AMOSTRAS = 3
# Quantos vídeos da fonte o robô olha até achar as 3 amostras (cada um passa pelo reconhecimento de voz).
VIDEOS_OLHADOS = 20
DURACAO_MINIMA, DURACAO_MAXIMA = 6.0, 45.0
# O reconhecimento de voz que ouve até isto num vídeo sem fala ouviu ruído, não alguém falando.
PALAVRAS_DE_RUIDO = 2

# O tamanho da fala: a voz lê umas 2,7 a 3 palavras por segundo (medido em 23/12/2026); ela começa um pouco depois do começo e acaba
# antes do fim do vídeo.
PALAVRAS_POR_SEGUNDO = 2.7
COMECO_DA_VOZ = 0.4
SOBRA_NO_FIM = 0.6
MINIMO_DE_PALAVRAS, MAXIMO_DE_PALAVRAS = 8, 90
# A fala enche o vídeo: a IA escreve a cena, o incômodo e PARTES_A_MAIS partes além das que cabem, e o servidor escolhe as que
# servem (montar_a_fala). Servindo menos de PARTE_QUE_SERVE das palavras que cabem, ela é pedida de novo, uma vez. A IA conta
# frases melhor do que palavras: numa amostra de 23/12/2026, com "de 76 a 90 palavras" no pedido, vieram 46, e a voz acabou
# aos 17 s de um vídeo de 40 s; em 24/12/2026, vieram 117. A voz lê até a FOLGA_DAS_PALAVRAS, um pouco mais rápido.
PARTE_QUE_SERVE, FOLGA_DAS_PALAVRAS = 0.6, 1.1
PALAVRAS_DA_FRASE, MINIMO_DE_FRASES, PARTES_A_MAIS = 11, 4, 3
# Sobrando mais de SOBRA_QUE_ESPALHA segundos, a voz se espalha pelo vídeo: uma pausa entre as frases, de PAUSA_DA_VOZ a
# PAUSA_MAXIMA, e a última, a chamada, nos últimos segundos.
SOBRA_QUE_ESPALHA, PAUSA_DA_VOZ, PAUSA_MAXIMA = 3.0, 0.35, 2.2
# Cada parte da fala sai na hora em que aquilo aparece no vídeo (em 24/12/2026, a voz disse "essa cor marrom" com o chinelo azul
# na tela): começa até ADIANTA segundos antes de aparecer, com no máximo ESPERA_MAXIMA de silêncio antes dela. A que aponta
# para a tela (uma cor, "aqui") fica de fora quando só caberia com menos de A_VISTA segundos dela ainda na tela ou mais de
# CEDO_DEMAIS antes.
ADIANTA, ESPERA_MAXIMA, A_VISTA, CEDO_DEMAIS = 0.2, 3.5, 1.5, 1.0
# Mais que isto sem ninguém falar, a IA é chamada de novo para contar o que aparece ali: numa amostra de 24/12/2026, a voz parou
# aos 26 s e só voltou na chamada, aos 39.
SILENCIO_MAXIMO = 5.0
# A fala que passa um pouco do vídeo é lida mais rápido, até isto; passando, a IA escreve uma mais curta (1 vez).
VELOCIDADE_MAXIMA = 1.2
# A voz no volume das nossas músicas (edicao_video.VOLUME_DAS_MUSICAS) e o fundo (a música ou o som do vídeo) bem
# mais baixo, para a fala ficar clara.
VOLUME_DA_VOZ = -16.0
VOLUME_DO_FUNDO = -30.0
SUBIDA_MAXIMA = 20.0
# Onde a voz para, o fundo sobe, e baixa de novo antes da frase seguinte, como já era nos estilos da edição: num volume só, os segundos
# entre uma frase e outra ficavam quase em silêncio (a aula de som do curso de edição, 28/12/2026: DECISOES.md, Shopee Vídeo).
SOBE_NAS_PAUSAS, PAUSA_QUE_SOBE, RAMPA_DA_PAUSA = 6.0, 0.8, 0.3         # dB, s e s
LIMITE_DA_LEGENDA = 1000

# --- A narração nos vídeos que vão ao ar (P355 1) ---
# Metade dos vídeos sem fala vai com a narração na voz de mulher (a maioria de quem compra é mulher) e a outra metade
# como antes, só com a música (o vídeo com o som dele, sem fala, fica com o som), um e outro, pela vez na chave
# CHAVE_DA_VEZ, que o robô e o modo assistente dividem. O rascunho do robô guarda a vez de cada vídeo (a coluna
# narracao), e o checkup compara as visualizações dos dois grupos (visualizacoes_shopee_video.comparar_a_narracao):
# com os números, o Rafael decide se a voz fica em todos. A vez da voz que falha volta para o vídeo sem fala seguinte.
# Escolha do Rafael (03/12/2026, P355 1): DECISOES.md, Shopee Vídeo.
NARRACAO_NOS_POSTS = True
VOZ_DOS_POSTS = "mulher"
CHAVE_DA_VEZ = "shopee_video_narracao"
COM_A_VOZ, SO_A_MUSICA = "voz", "musica"
# O registro de cada vídeo sem fala que vai ao ar (textos fixos: o checkup conta por eles).
PROCESSO_DA_NARRACAO = "edição do vídeo: narração por voz de IA"
# Quanto cada parte da narração levou: o vídeo pedido na hora espera por ela (P447 1).
PROCESSO_DAS_ETAPAS_DA_VOZ = "edição do vídeo: tempo da narração"
NARRADO, NA_VEZ_DA_MUSICA, SEM_A_NARRACAO = "com a voz", "na vez da música", "a voz falhou"
POR_SORTEIO = "por sorteio (grupo dos amigos)"
SEM_A_VOZ_NO_SERVIDOR = "a voz não está instalada no servidor"
SEM_A_FALA_DA_IA = "a IA não escreveu a fala"
FALA_QUE_NAO_CABE = "a fala não coube no vídeo"
MISTURA_QUE_FALHOU = "a mistura da voz com o som falhou"

# A IA que escrevia a fala corrida repetia a imagem ("a palmilha tem ranhuras", nas amostras de 24/12/2026). Agora, de cada
# coisa, ela escreve o que a imagem mostra, no que aquilo ajuda e só então o que a amiga diz, e a voz lê só essa parte; a
# chamada do fim é sempre a CHAMADA_DA_VOZ, posta pelo servidor.
PROMPT_DO_ROTEIRO = """Escreva o que uma voz fala por cima de um vídeo curto de achadinho da Shopee, em português do Brasil.
Ninguém fala no vídeo: veja-o inteiro antes de escrever.

O produto: {nome}
O vídeo tem {segundos} segundos.{trocas}

Quem fala é uma amiga que mostra um achado para a outra, numa conversa: palavras simples, "você", "pra", do jeito que a gente
fala em casa. Não é comercial nem descrição de anúncio.

Escreva frases curtas, de umas {por_frase} palavras cada:
1. "cena", o gancho: uma cena que a outra vive e em que este produto ajuda. É uma cena de verdade, do dia dela, que se entende na
primeira vez: nunca a brincadeira de dentro de um brinquedo (para um avião de brinquedo, a cena é a criança em casa sem ter o que
fazer, e não o embarque do voo), nem uma piada que precisa de explicação;
2. "incomodo", o problema: o que chateia nessa cena, sem exagerar e sem dizer "o problema é";
3. "partes", a solução: {partes} partes, cada uma de uma coisa diferente que o vídeo mostra, na ordem em que aparece, do começo
ao fim dele. Em cada uma, nesta ordem: em "de" e "ate", de que segundo a que segundo do vídeo aquilo fica na tela; em "mostra",
o que está na imagem; em "muda", no que aquilo ajuda a outra no dia dela; e, em "fala", o que a amiga diz nessa hora. A outra já
está vendo a imagem: a "fala" conta o que muda, e nunca descreve. Nada de "tem", "traz", "mostra" ou "aparece" na "fala".

Um exemplo do jeito de falar, de outro produto ({produto_do_exemplo}):
{exemplo}
Comece a "cena" no jeito em que a do exemplo começa, com a cena deste produto, e não repita nenhuma frase dele.

Regras das frases:
- Só o que o vídeo e o nome do produto mostram: nada de medida, material, resultado ou garantia que não apareça.
- Nada de saúde nem de bem-estar (aliviar, massagear, relaxar o corpo, melhorar a postura ou o sono), nem resultado no corpo
(o cabelo que para de cair ou cresce, a pele que clareia, o peso que some), nem que o produto dura, é seguro, não escorrega,
não estraga ou não machuca, mesmo que o nome dele diga: o vídeo não prova.
- Sem preço, desconto, frete, cupom ou promoção.
- Sem marca, nome de loja, personagem, time ou pessoa famosa, e sem falar do símbolo ou do logotipo que aparece nele: use o
nome genérico do produto.
- Sem palavra de comercial: garante, proporciona, possui, oferece, ideal, perfeito, incrível, qualidade, praticidade,
versátil, acabamento, sofisticado, indispensável, toque especial.
- Não diga que comprou, usou ou testou o produto.
- Os números por extenso, e a palavra que todo mundo conhece no lugar do nome técnico.
- Cada frase inteira, com o verbo e o ponto no fim, sem emoji, hashtag, aspas, travessão ou lista, e cada uma começando de um
jeito. A chamada para tocar no produto vem depois, pronta: não a escreva.
- Siga as diretrizes da Shopee Vídeo abaixo.

Diretrizes da Shopee Vídeo:
{diretrizes}

Responda só com um JSON:
{{"cena": "...", "incomodo": "...", "partes": [{{"de": 0, "ate": 0, "mostra": "...", "muda": "...", "fala": "..."}}]}}"""

# O jeito de falar, num exemplo inteiro por pedido: só com as regras, a fala saía como anúncio ("a palmilha texturizada acomoda
# bem os pés a cada passo dado"). O servidor sorteia o exemplo, nunca o do vídeo anterior nem o de um produto parecido com o
# do vídeo: com o mesmo em todo pedido, as quatro falas das amostras de 24/12/2026 começaram com "Sabe aquele".
# (o produto, a cena, o incômodo, ((o que a imagem mostra, no que ajuda, o que a amiga diz), ...))
EXEMPLOS_DA_VOZ = (
    ("um organizador de gaveta", "Sabe aquela gaveta que você abre e já desiste?",
     "Você procura a colher e acha o abridor, o pregador e até a vela de aniversário.",
     (("seis divisórias", "acha a colher sem procurar", "Aqui cada coisa fica no seu canto, e você acha de primeira."),
      ("a mão muda uma divisória de lugar", "guarda o que é comprido",
       "Dá pra mudar o tamanho dos espaços, então cabe até a concha."),
      ("a gaveta fecha", "não emperra mais", "E a gaveta volta a fechar, sem ninguém empurrar com o joelho."))),
    ("um escorredor de louça que abre em cima da pia", "Toda vez que você lava a louça, falta lugar pra secar.",
     "Aí o prato fica empilhado no pano, pingando na pia inteira.",
     (("as barras abrem por cima da cuba", "a pia não fica molhada",
       "Esse abre em cima da própria pia, e a água já cai no ralo."),
      ("uma mão põe pratos, copos e folhas", "resolve mais de uma coisa",
       "Vai o prato, vai o copo e ainda a salada que você acabou de lavar."),
      ("ele é enrolado e guardado", "não ocupa lugar", "Secou tudo, é só enrolar e guardar na gaveta."))),
    ("uma luz sem fio com sensor", "Quem nunca bateu o dedinho na quina da cama de madrugada?",
     "Você não quer acender a luz do quarto e acordar todo mundo.",
     (("a luz acende quando a mão passa", "não procura o interruptor no escuro",
       "Essa acende sozinha quando você passa e apaga quando você sai."),
      ("ela é colada na parede", "não precisa de eletricista", "É só colar na parede, sem furo e sem fio aparecendo."),
      ("ela ilumina o armário", "acha a roupa cedo", "No armário, então, acabou a caça à blusa no escuro."))),
    ("uma escova que tira pelo de sofá", "Se você tem bichinho em casa, já sabe como fica o sofá.",
     "A visita senta e levanta com a calça cheia de pelo.",
     (("a escova passa no sofá", "limpa rápido", "Passa uma vez, e olha o tanto de pelo que vem."),
      ("um botão solta o pelo", "não suja a mão", "Depois é só apertar aqui, que ela solta tudo no lixo."),
      ("ela limpa a cama e o carro", "uma só resolve a casa toda", "Vai no sofá, na cama e até no banco do carro."))),
    ("uma garrafa de água com as horas marcadas", "Olha o que eu achei pra quem esquece de beber água.",
     "O copo fica longe, e, quando você lembra, já é de noite.",
     (("as horas marcadas na garrafa", "sabe se está bebendo pouco",
       "Você bate o olho e já sabe quanto falta beber até o almoço."),
      ("o canudo na tampa", "bebe sem parar o que faz", "Pelo canudo, dá pra beber até com a mão ocupada."),
      ("a alça", "leva pra todo lado", "E, com essa alça, ela vai pendurada na bolsa."))),
    ("um varal de chão com rodinhas", "Imagina lavar a roupa, começar a chover e não ter onde pendurar.",
     "Vira camiseta na cadeira, meia no box e toalha na porta.",
     (("as abas abrem dos dois lados", "pendura roupa grande", "Com as duas abas abertas, sobra lugar até pro lençol."),
      ("ele anda nas rodinhas", "muda de lugar sem carregar", "Abriu o sol, você empurra ele até a janela."),
      ("ele fica fechado atrás da porta", "não atrapalha a passagem", "Secou, é só fechar, que ele some atrás da porta."))),
    ("um jogo de potes que encaixam", "Eu não sabia que dava pra guardar pote desse jeito.",
     "Em casa, a tampa sempre some bem na hora de guardar a comida.",
     (("um pote entra no outro", "libera o armário", "Um entra dentro do outro, e sobra espaço no armário."),
      ("a tampa fecha com quatro travas", "fecha sem força", "A tampa fecha dos quatro lados, e você ouve o clique."),
      ("os potes na geladeira", "acha a comida sem abrir nada",
       "Na geladeira, você acha a sobra do almoço sem abrir um por um."))),
)

# O fim do pedido quando, da fala de antes, serve menos do que o vídeo pede (escrever_a_fala).
PEDIDO_DE_NOVO = """

Você já escreveu uma vez, e a fala ficou curta: servem {servem} palavras, e cabem {palavras}.{silencios}{erradas}
Escreva tudo de novo, com {partes} partes diferentes: cada "fala" conta o que muda no dia da outra, ou um momento em que o
produto ajuda, sem descrever a imagem, sem repetir e sem inventar nada."""

# --- O que a voz não diz ---
# O pedido já proíbe, e mesmo assim a narração de uma amostra de 24/12/2026 disse que o chinelo "massageia e garante bem-estar",
# que ele "vai durar" e que tem "o símbolo da marca na lateral". O servidor confere cada frase: as das PROIBIDAS nunca vão, e a
# que só soa mal (o tom de comercial, a que descreve) só vai quando faltam outras. As promessas ficam no promessas.py, que os
# outros textos do vídeo também usam.
# Decisão do Claude pela P449 1 (24/12/2026): DECISOES.md, Shopee Vídeo.
FALA_DA_MARCA = "fala da marca ou do símbolo dela"
FALA_DE_PRECO = "fala de preço, desconto ou pressa"
DIZ_QUE_COMPROU = "diz que comprou ou usou"
TOM_DE_COMERCIAL = "tem palavra de comercial"
SO_DESCREVE = "só descreve o que a imagem já mostra"
COPIA_O_EXEMPLO = "copia o exemplo do pedido"
NAO_SE_DIZ = "a voz não diz isso"
PROIBIDAS = (promessas.PROMETE_SAUDE, promessas.PROMETE_NO_CORPO, promessas.PROMETE_COM_PRAZO, promessas.PROMETE_DEMAIS,
             promessas.ENGANA_ALGUEM, promessas.AFIRMA_SEM_PROVA, FALA_DA_MARCA, FALA_DE_PRECO, DIZ_QUE_COMPROU, COPIA_O_EXEMPLO)
_NAO_DIZ = (
    (FALA_DA_MARCA, re.compile(
        r"\b(?:da|de|pela) marca\b|\b(?:a|uma) marca\b(?! d)|\bmarca (?:famosa|conhecida|registrada|original)\b|\blogotipo\w*"
        r"|\blogomarca\w*|\b(?:o|com|seu|pelo|do) logo\b|\bs[íi]mbolo\b|\borigina(?:l|is)\b|\baut[êe]ntic\w*|\bgrife\b"
        r"|\bnome (?:\w+ ){0,2}(?:escrit|gravad|estampad|destaque)\w*", re.I)),
    (DIZ_QUE_COMPROU, re.compile(
        r"\b(?:comprei|testei|usei|experimentei)\b|\b(?:o meu|a minha) (?:j[áa] )?chegou\b|\bchegou (?:o meu|a minha)\b"
        r"|^uso\b|\beu uso\b|\buso (?:direto|sempre|tod[oa]|muito)\b", re.I)),
    (TOM_DE_COMERCIAL, re.compile(
        r"\bproporcion\w*|\bidea(?:l|is)\b|\bperfeit\w*|\bincr[íi]ve(?:l|is)\b|\bqualidade\b|\bpraticidade\b|\bvers[áa]te(?:l|is)\b"
        r"|\bvers[áa]til\b|\bversatilidade\b|\bacabamento\b|\bsofistica\w*|\bindispens[áa]ve(?:l|is)\b|\bessencia(?:l|is)\b"
        r"|\bimperd[íi]ve(?:l|is)\b|\bmaravilhos\w*|\bsensaciona(?:l|is)\b|\brevolucion\w*|\bexcelentes?\b|\bn[ãa]o pode faltar\b"
        r"|\bpossu(?:i|em)\b|\boferece\w*|\bapresenta\w*|\bconta com\b|\btoque especial\b|\bo problema [ée]\b", re.I)),
)
# "A palmilha tem ranhuras que firmam o passo", "Na frente aparecem as luzes": diz o que o produto tem ou é, ou o que se vê, e não
# fala com a amiga. "Ele tem bolso, cabe até o seu celular" fala, e "O chato é quando aperta" não é do produto. No perfume de 26/12/2026,
# a voz disse "Tem cem mililitros de líquido rosado num frasco de vidro bem bonito".
_DESCREVE = re.compile(r"^(?:est[ea]s?|ess[ea]s?|[oa]s?|el[ea]s?) (?!chato|ruim|pior|dif[íi]cil|legal|bom|melhor|mais|jeito)"
                       r"(?:[\w-]+ ){0,5}(?:tem|t[êe]m|vem|v[êe]m|é|s[ãa]o) "
                       r"|^t[êe]m (?!(?:gente|horas?|dias?|vez(?:es)?|coisas?|jeito|quem|que)\b)"
                       r"|\b(?:traz|trazem|mostra|mostram|aparecem?|exibem?)\b", re.I)
_COM_A_AMIGA = re.compile(r"\b(?:voc[êe]s?|seus?|suas?|pra|d[áa]|cabem?|gente|nem|olha)\b", re.I)
CHAMADA_DA_VOZ = "Toque no produto aqui embaixo."
# A chamada que a IA escreve mesmo assim sai, para não ser dita duas vezes.
_CHAMADA_DA_IA = re.compile(r"\b(?:toque|toca|clique|clica) (?:aqui )?(?:n[oa] |em )?(?:produto|carrinho|sacol\w+|tela|bot[ãa]o|link)"
                            r"|\bgarant(?:a|e|ir) (?:j[áa] )?[oa]s? s(?:eu|ua)s?\b", re.I)
# A frase que aponta para o que está na tela naquela hora: dita com outra coisa na tela, ela mente.
_APONTA = re.compile(r"\b(?:aqui|ali|ness[ea]s?|nest[ea]s?|cor(?:es)?|bran[cq]\w+|pret\w+|azu\w+|verd(?:es?|inh\w+)|vermelh\w+"
                     r"|marro\w+|amarel\w+|cinz\w+|ros(?:as?|inhas?|ad\w+|[ée])|beges?|laranjas?|lil[áa]s|rox\w+|dourad\w+|pratead\w+)\b",
                     re.I)

# Uma parte da fala: o que a voz diz, de que segundo a que segundo aquilo fica na tela (None sem a resposta da IA) e se ela só faz
# sentido com aquilo na tela (_com_a_imagem), como a que aponta (_APONTA).
Parte = namedtuple("Parte", "fala de ate so_ali", defaults=(None, None, False))
PROCESSO_DA_FALA = "edição do vídeo: fala da narração"
FALA_CERTA, FALA_ESCOLHIDA, FALA_REFEITA = "todas servem", "sem as que não servem", "pedida de novo"

_MARCAS_DAS_PARTES = re.compile(r"^\s*(?:(?:\d+\s*[.)-]|[-*•])\s*)?(?:(?:gancho|problema|solu[çc][ãa]o|chamada)\s*:\s*)?",
                                re.I)
_EMOJIS = re.compile("[☀-➿\U0001f000-\U0001faff️‍]")


def limpar_a_fala(texto):
    """
    A fala da IA só com o que a voz lê: numa linha, sem as marcas das partes, aspas, emojis e hashtags, e com o ponto no fim de
    cada linha (sem ele, a voz lê tudo de um fôlego: uma das falas de 24/12/2026 veio com uma frase por linha, sem nenhum).
    """
    linhas = []
    for linha in str(texto or "").splitlines():
        linha = _EMOJIS.sub("", re.sub(r"#\w+", "", _MARCAS_DAS_PARTES.sub("", linha)))
        linha = re.sub(r"\s*[—–]\s*", ", ", re.sub(r"[\"“”*_~`]", "", linha))
        linha = re.sub(r"\s+", " ", linha).strip(" ,;")
        if linha:
            linhas.append(linha if linha[-1] in ".!?…" else linha + ".")
    return " ".join(linhas)


def contar_palavras(texto):
    return len((texto or "").split())


def frases_da_fala(texto):
    """A fala frase por frase (o que acaba em ponto, exclamação, interrogação ou reticências)."""
    return [frase for frase in re.split(r"(?<=[.!?…])\s+", texto or "") if frase]


def _frases_dos_exemplos():
    """As frases dos EXEMPLOS_DA_VOZ e dos EXEMPLOS_DA_LIGACAO, sem acento nem pontuação: a fala do vídeo nunca é uma delas."""
    import edicao_video
    return {" ".join(edicao_video._sem_acento(frase)) for _produto_dele, cena, incomodo, partes in EXEMPLOS_DA_VOZ
            for frase in (cena, incomodo, *(parte[-1] for parte in partes))} | {
                " ".join(edicao_video._sem_acento(frase)) for exemplo in EXEMPLOS_DA_LIGACAO for frase in exemplo}


def por_que_a_voz_nao_diz(frase, nome=""):
    """O porquê fixo de a voz não dizer a frase (as PROIBIDAS primeiro) ou ""."""
    import edicao_video
    porque = promessas.promessa(frase, nome) or promessas.sem_prova(frase, nome, a_imagem_confere=True)
    if porque:
        return porque
    if edicao_video.fala_de_promocao(frase):
        return FALA_DE_PRECO
    if " ".join(edicao_video._sem_acento(frase)) in _frases_dos_exemplos():
        return COPIA_O_EXEMPLO
    for porque, padrao in _NAO_DIZ:
        if padrao.search(frase or ""):
            return porque
    return SO_DESCREVE if _DESCREVE.search(frase or "") and not _COM_A_AMIGA.search(frase) else ""


def frases_que_nao_servem(fala, nome=""):
    """[(frase, porquê)] das frases da fala que a voz não diz (por_que_a_voz_nao_diz)."""
    conferidas = ((frase, por_que_a_voz_nao_diz(frase, nome)) for frase in frases_da_fala(fala))
    return [(frase, porque) for frase, porque in conferidas if porque]


def _na_hora(abre, partes, palavras, duracao):
    """
    As partes que a voz diz no vídeo de `duracao` s, depois das frases de abre e antes da chamada, em até `palavras` palavras:
    cada uma na hora em que aquilo está na tela (de, ate) ou, sem a hora, uma depois da outra. Ficam de fora a que não cabe
    mais, a que fala do que já saiu da tela ou ainda não chegou (so_ali ou _APONTA) e a que começa como outra já dita.
    """
    def leva(frase):
        return contar_palavras(frase) / PALAVRAS_POR_SEGUNDO + PAUSA_DA_VOZ

    agora = COMECO_DA_VOZ + sum(leva(frase) for frase in abre)
    fim = COMECO_DA_VOZ + tempo_para_a_voz(duracao) - leva(CHAMADA_DA_VOZ)
    sobram = palavras * FOLGA_DAS_PALAVRAS - contar_palavras(" ".join((*abre, CHAMADA_DA_VOZ)))
    ditas, comecos = [], {tuple(frase.casefold().split()[:2]) for frase in abre}
    for parte in partes:
        comeca = max(agora, min(max(agora, (parte.de or 0.0) - ADIANTA), fim - leva(parte.fala)))
        cedo = parte.de is not None and comeca < parte.de - CEDO_DEMAIS
        tarde = parte.ate is not None and comeca > parte.ate - A_VISTA
        jeito = tuple(parte.fala.casefold().split()[:2])
        if (cedo or tarde) and (parte.so_ali or _APONTA.search(parte.fala)) or jeito in comecos or contar_palavras(parte.fala) > sobram \
                or comeca + leva(parte.fala) > fim + PAUSA_DA_VOZ:
            continue
        ditas.append(parte)
        comecos.add(jeito)
        sobram -= contar_palavras(parte.fala)
        agora = comeca + leva(parte.fala)
    return ditas


def montar_a_fala(escrita, nome, palavras, duracao, so_as_boas=False):
    """
    A fala do vídeo de `duracao` s, com até `palavras` palavras (e a FOLGA_DAS_PALAVRAS), em [Parte], das frases que a IA
    escreveu (escrita: frases_da_resposta), na ordem delas e com a CHAMADA_DA_VOZ no fim: a cena, o incômodo e as partes que
    servem, cada uma na hora dela (_na_hora). As que só soam mal entram quando as boas não bastam (_basta; menos com
    so_as_boas); as PROIBIDAS, nunca. No vídeo curto, em que não caberia nenhuma parte, saem o incômodo e, depois, a cena. []
    sem uma parte que sirva.
    """
    cena, incomodo, partes = escrita
    conferidas = [(parte, por_que_a_voz_nao_diz(parte.fala, nome)) for parte in partes]
    boas = [parte for parte, porque in conferidas if not porque]
    todas = [parte for parte, porque in conferidas if porque not in PROIBIDAS]
    for abre in ([cena, incomodo], [cena], []):
        abre = [frase for frase in abre if frase and por_que_a_voz_nao_diz(frase, nome) not in PROIBIDAS]
        faladas = [Parte(frase) for frase in abre]
        fala = [*faladas, *_na_hora(abre, boas, palavras, duracao), Parte(CHAMADA_DA_VOZ)]
        if not so_as_boas and not _basta(fala, palavras, duracao):
            outra = [*faladas, *_na_hora(abre, todas, palavras, duracao), Parte(CHAMADA_DA_VOZ)]
            fala = max(fala, outra, key=lambda uma: _quanto_enche(uma, duracao))
        if len(fala) > len(abre) + 1:
            return fala
    return []


def texto_da_fala(fala):
    """O texto que a voz lê, de uma fala montada (montar_a_fala)."""
    return " ".join(parte.fala for parte in fala)


def _frases_e_horas(fala):
    """(frases, alvos, limites) da fala montada, para _quando_comecam: a parte de duas frases só tem hora na 1ª."""
    frases, alvos, limites = [], [], []
    for parte in fala:
        for n, frase in enumerate(frases_da_fala(parte.fala)):
            frases.append(frase)
            alvos.append(None if n or parte.de is None else parte.de - COMECO_DA_VOZ - ADIANTA)
            limites.append(None if n or parte.ate is None else parte.ate - COMECO_DA_VOZ - A_VISTA)
    return frases, alvos, limites


def silencios(fala, duracao):
    """[(início, fim)], em segundos do vídeo, dos trechos de mais de SILENCIO_MAXIMO em que a fala montada não diz nada."""
    frases, alvos, limites = _frases_e_horas(fala)
    if len(frases) < 2:
        return []
    tempos = [contar_palavras(frase) / PALAVRAS_POR_SEGUNDO for frase in frases]
    comecos = _quando_comecam(tempos, alvos, tempo_para_a_voz(duracao), limites) or []
    vaos = [(COMECO_DA_VOZ + comeco + tempo, COMECO_DA_VOZ + seguinte)
            for comeco, tempo, seguinte in zip(comecos, tempos, comecos[1:])]
    return [(inicio, fim) for inicio, fim in vaos if fim - inicio > SILENCIO_MAXIMO]


def _quanto_enche(fala, duracao):
    """A nota para escolher entre duas falas: as palavras dela, menos as que caberiam nos silêncios longos."""
    calada = sum(fim - inicio - SILENCIO_MAXIMO for inicio, fim in silencios(fala, duracao))
    return contar_palavras(texto_da_fala(fala)) - calada * PALAVRAS_POR_SEGUNDO


def _basta(fala, palavras, duracao):
    """A fala enche o vídeo: PARTE_QUE_SERVE das `palavras` que cabem, sem um silêncio longo."""
    return contar_palavras(texto_da_fala(fala)) >= palavras * PARTE_QUE_SERVE and not silencios(fala, duracao)


def frases_que_cabem(palavras):
    """Em quantas frases a IA escreve a fala de `palavras` palavras."""
    return max(MINIMO_DE_FRASES, round(palavras / PALAVRAS_DA_FRASE))


def palavras_que_cabem(duracao):
    """Quantas palavras a fala tem, no máximo, para caber no vídeo de `duracao` segundos."""
    livre = max(0.0, duracao - COMECO_DA_VOZ - SOBRA_NO_FIM)
    return max(MINIMO_DE_PALAVRAS, min(MAXIMO_DE_PALAVRAS, int(livre * PALAVRAS_POR_SEGUNDO)))


def tempo_para_a_voz(duracao):
    """Os segundos em que a voz cabe no vídeo de `duracao` segundos."""
    return max(0.0, duracao - COMECO_DA_VOZ - SOBRA_NO_FIM)


def velocidade_que_cabe(segundos_da_fala, duracao):
    """
    A velocidade para a fala de `segundos_da_fala` caber no vídeo: 1.0 quando já cabe; até VELOCIDADE_MAXIMA quando
    passa um pouco; None quando nem assim cabe (a IA escreve uma fala mais curta).
    """
    cabe = tempo_para_a_voz(duracao)
    if segundos_da_fala <= cabe:
        return 1.0
    if cabe <= 0:
        return None
    velocidade = _no_degrau(segundos_da_fala / cabe)
    return velocidade if velocidade <= VELOCIDADE_MAXIMA else None


def _no_degrau(velocidade):
    """A velocidade no degrau de cima (de 0,05 em 0,05): as contas da voz inteira e da espalhada caem na mesma leitura."""
    return round(math.ceil(velocidade * 20 - 1e-6) / 20, 2)


def vozes_do_brasil(disponiveis):
    """(rótulo, voz) das vozes de VOZES que o modelo tem; sem uma, a 1ª do Brasil do mesmo tipo (pf_ ou pm_)."""
    disponiveis = sorted(disponiveis or ())
    escolhidas = []
    for rotulo, voz in VOZES:
        if voz in disponiveis:
            escolhidas.append((rotulo, voz))
            continue
        outra = next((nome for nome in disponiveis if nome.startswith(voz[:3])), None)
        if outra:
            escolhidas.append((rotulo, outra))
    return escolhidas


def ganho(medido, alvo):
    """Quantos dB o som medido (LUFS) sobe ou desce até o alvo, subindo no máximo SUBIDA_MAXIMA; 0 sem a medida."""
    if medido is None:
        return 0.0
    return round(min(alvo - medido, SUBIDA_MAXIMA), 1)


def onde_o_fundo_sobe(voz, duracao, comeca=0.0):
    """
    Os trechos [(início, fim)] do vídeo de `duracao` s em que o fundo fica SOBE_NAS_PAUSAS dB mais alto (videos.volume_nos_trechos): as
    pausas de PAUSA_QUE_SOBE s ou mais da voz, o arquivo só dela, que entra no segundo `comeca`. A subida e a descida ficam dentro da
    pausa, sem encostar na fala; a que vai até a ponta do vídeo não desce antes dela.
    """
    trechos = []
    for inicio, fim in videos.pausas_da_voz(voz, PAUSA_QUE_SOBE, comeca, duracao):
        trechos.append((-RAMPA_DA_PAUSA if inicio <= 0 else round(inicio + RAMPA_DA_PAUSA, 2),
                        round(fim + RAMPA_DA_PAUSA if fim >= duracao - videos.JANELA_DA_PAUSA else fim - RAMPA_DA_PAUSA, 2)))
    return trechos


def comando_da_mistura(video, fala, destino, duracao, ganho_da_voz, ganho_do_fundo=0.0, musica=None, com_som=False, sobe=()):
    """
    O ffmpeg que põe a voz (começando em COMECO_DA_VOZ) por cima do fundo baixinho: o próprio som do vídeo (com_som)
    ou, no vídeo mudo, a música, da parte cheia dela, em volta, do começo ao fim; a imagem vai copiada, e tudo é cortado
    na duração do vídeo. sobe: os trechos em que o fundo sobe (onde_o_fundo_sobe).
    """
    atraso = int(COMECO_DA_VOZ * 1000)
    entradas = ["-i", video, "-i", fala]
    filtros = [f"[1:a]adelay={atraso}|{atraso},volume={ganho_da_voz:.1f}dB[voz]"]
    fundo = ",".join(filter(None, (f"volume={ganho_do_fundo:.1f}dB", videos.volume_nos_trechos(sobe, SOBE_NAS_PAUSAS, RAMPA_DA_PAUSA))))
    if com_som:
        filtros.append(f"[0:a]{fundo}[fundo]")
    elif musica:
        entradas += ["-i", musica]
        filtros.append(f"[2:a]atrim=start={videos.comeco_depois_da_abertura(musica):g},asetpts=PTS-STARTPTS,"
                       f"aloop=loop=-1:size=2000000000,{fundo}[fundo]")
    if com_som or musica:
        filtros.append("[voz][fundo]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"
                       "alimiter=limit=0.95[som]")
    else:
        filtros.append("[voz]apad,alimiter=limit=0.95[som]")
    return (["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *entradas, "-filter_complex", ";".join(filtros),
             "-map", "0:v:0", "-map", "[som]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
             "-t", f"{duracao:.2f}", "-movflags", "+faststart", destino])


def legenda_da_amostra(numero, total, rotulo, fala, nome, link):
    """A legenda do vídeo no privado do Rafael: qual amostra e voz, o que a voz fala, o produto e o link."""
    cabecalho = f"🎙️ Amostra {numero} de {total} da narração por voz de IA (P353), voz de {rotulo}."
    rodape = "\n\n".join(parte for parte in (f"Produto: {nome}" if nome else "", link or "") if parte)
    sobra = LIMITE_DA_LEGENDA - len(cabecalho) - len(rodape) - 40
    corpo = fala if len(fala) <= sobra else fala[:max(0, sobra - 1)].rstrip() + "…"
    return f"{cabecalho}\n\nO que a voz fala: {corpo}" + (f"\n\n{rodape}" if rodape else "")


def musica_da_amostra(numero):
    """A música de fundo da amostra no vídeo mudo: uma das nossas, uma diferente em cada amostra, sem mexer na vez
    das músicas do robô."""
    import edicao_video
    _nome, arquivo = edicao_video.MUSICAS[(numero - 1) % len(edicao_video.MUSICAS)]
    return os.path.join(edicao_video.PASTA_DA_MIDIA, arquivo)


# --- O que roda no servidor ---

# Duas frases ao mesmo tempo, com dois núcleos cada uma: no servidor, 20 s de voz saem em 15 s, e não em 29, como com uma
# frase por vez nos quatro núcleos (medido em 24/12/2026).
FRASES_POR_VEZ, NUCLEOS_POR_FRASE = 2, 2


class _UmaVezSo:
    """
    O Kokoro que lê cada frase uma vez só em cada velocidade: a conta de se a fala cabe, a voz inteira e a espalhada pelo
    vídeo usam a mesma leitura. No servidor, a voz é a parte mais demorada do vídeo pedido na hora (24/12/2026).
    """

    def __init__(self, kokoro):
        self.kokoro, self.lidas = kokoro, {}

    def get_voices(self):
        return self.kokoro.get_voices()

    def create(self, texto, voice, speed=1.0, lang=IDIOMA):
        pedido = (texto, voice, round(speed, 2), lang)
        if pedido not in self.lidas:
            self.lidas[pedido] = self.kokoro.create(texto, voice=voice, speed=speed, lang=lang)
        return self.lidas[pedido]

    def ler_juntas(self, frases, voice, speed=1.0, lang=IDIOMA):
        """As frases que faltam, FRASES_POR_VEZ ao mesmo tempo; a que falhar assim é lida no create, na vez dela."""
        faltam = [frase for frase in dict.fromkeys(frases) if (frase, voice, round(speed, 2), lang) not in self.lidas]
        if len(faltam) < 2:
            return
        try:
            # Os fonemas saem um de cada vez, porque a biblioteca deles não aceita dois pedidos juntos, e a voz é aberta antes.
            voz = self.kokoro.get_voice_style(voice)
            fonemas = [self.kokoro.tokenizer.phonemize(frase, lang) for frase in faltam]
            with concurrent.futures.ThreadPoolExecutor(FRASES_POR_VEZ) as grupo:
                sons = list(grupo.map(lambda fonema: self.kokoro.create(fonema, voice=voz, speed=speed, lang=lang,
                                                                        is_phonemes=True), fonemas))
        except Exception as e:
            logger.warning(f"⚠️ [Narração] As frases vão uma por vez: {type(e).__name__}")
            return
        for frase, som in zip(faltam, sons):
            self.lidas[(frase, voice, round(speed, 2), lang)] = som


def _kokoro():
    import onnxruntime
    from kokoro_onnx import Kokoro
    modelo, vozes = (os.path.join(PASTA_DA_VOZ, nome) for nome in ARQUIVOS_DO_MODELO)
    opcoes = onnxruntime.SessionOptions()
    opcoes.intra_op_num_threads = NUCLEOS_POR_FRASE
    sessao = onnxruntime.InferenceSession(modelo, opcoes, providers=["CPUExecutionProvider"])
    return _UmaVezSo(Kokoro.from_session(sessao, vozes))


def _ler_as_frases(kokoro, frases, voz, velocidade):
    """[(amostras, taxa)] de cada frase, na ordem."""
    if hasattr(kokoro, "ler_juntas"):
        kokoro.ler_juntas(frases, voz, velocidade)
    return [kokoro.create(frase, voice=voz, speed=velocidade, lang=IDIOMA) for frase in frases]


def gravar_wav(amostras, taxa, destino):
    """O som (números de -1 a 1) num .wav de 16 bits; devolve a duração em segundos."""
    import numpy
    pcm = (numpy.clip(numpy.asarray(amostras, dtype="float32"), -1.0, 1.0) * 32767).astype("<i2").tobytes()
    with wave.open(destino, "wb") as arquivo:
        arquivo.setnchannels(1)
        arquivo.setsampwidth(2)
        arquivo.setframerate(int(taxa))
        arquivo.writeframes(pcm)
    return len(pcm) / 2 / float(taxa)


def falar(kokoro, texto, voz, destino, velocidade=1.0):
    """O texto lido frase por frase, com PAUSA_DA_VOZ entre elas, em destino; devolve os segundos."""
    import numpy
    inteiro, taxa = [], 0
    for amostras, taxa in _ler_as_frases(kokoro, frases_da_fala(texto), voz, velocidade):
        inteiro += [numpy.zeros(int(PAUSA_DA_VOZ * taxa), dtype="float32")] if inteiro else []
        inteiro.append(numpy.asarray(amostras, dtype="float32"))
    return gravar_wav(numpy.concatenate(inteiro), taxa, destino)


def _quando_comecam(tempos, alvos, cabe, limites=None):
    """
    O segundo em que cada frase começa, desde o começo da voz, com tempos (quanto cada uma leva), alvos (a hora em que a imagem
    de cada uma aparece) e limites (até quando ela pode começar com a imagem ainda na tela), None sem a hora: a 1ª no 0, a
    última, a chamada, no fim (cabe), e as outras na hora delas, uma depois da outra, com no máximo ESPERA_MAXIMA de silêncio
    antes. A pausa entre elas é a maior, até PAUSA_MAXIMA, que não tira nenhuma da hora dela, para o silêncio que sobra não ficar
    todo antes da chamada. None quando não cabem.
    """
    limites = limites or [None] * len(tempos)
    ultimos = [cabe - tempos[-1]]
    for tempo in reversed(tempos[:-1]):
        ultimos.insert(0, ultimos[0] - PAUSA_DA_VOZ - tempo)
    if ultimos[0] < 0:
        return None

    def com_a_pausa(pausa):
        comecos = [0.0]
        for i in range(1, len(tempos) - 1):
            livre = comecos[-1] + tempos[i - 1] + pausa
            alvo = livre if alvos[i] is None else min(max(livre, alvos[i]), livre + ESPERA_MAXIMA)
            comecos.append(round(min(alvo, ultimos[i]), 3))
        return [*comecos, round(ultimos[-1], 3)]

    igual = max(PAUSA_DA_VOZ, min((cabe - sum(tempos)) / (len(tempos) - 1), PAUSA_MAXIMA))
    tentativas = [com_a_pausa(igual - (igual - PAUSA_DA_VOZ) * passo / 10) for passo in range(11)]
    return min(tentativas, key=lambda comecos: sum(limite is not None and comeco > limite
                                                   for comeco, limite in zip(comecos, limites)))


def espalhar_a_voz(kokoro, fala, voz, destino, duracao):
    """
    A fala (de montar_a_fala) lida frase por frase, cada uma na hora do que ela diz (_quando_comecam), e a última, a chamada,
    no fim do vídeo, um pouco mais rápido quando não cabe (até VELOCIDADE_MAXIMA): (segundos até o fim da voz, [(início, fim)
    de cada frase, desde o começo da voz]). None quando não há o que espalhar (uma frase só, ou sem tempo): fica a voz de
    antes, lida de uma vez.
    """
    import numpy
    cabe = tempo_para_a_voz(duracao)
    frases, alvos, limites = _frases_e_horas(fala)
    if len(frases) < 2:
        return None
    velocidade = 1.0
    for _vez in range(2):
        lidas = _ler_as_frases(kokoro, frases, voz, velocidade)
        sons, taxa = [numpy.asarray(amostras, dtype="float32") for amostras, _taxa in lidas], lidas[-1][1]
        tempos = [len(som) / float(taxa) for som in sons]
        comecos = _quando_comecam(tempos, alvos, cabe, limites)
        if comecos:
            break
        livre = cabe - PAUSA_DA_VOZ * (len(frases) - 1)
        velocidade = _no_degrau(sum(tempos) / livre) if livre > 0 else VELOCIDADE_MAXIMA + 1
        if velocidade > VELOCIDADE_MAXIMA:
            return None
    if not comecos:
        return None
    inteiro = numpy.zeros(max(int(round(comeco * taxa)) + len(som) for som, comeco in zip(sons, comecos)), dtype="float32")
    for som, comeco in zip(sons, comecos):
        posicao = int(round(comeco * taxa))
        inteiro[posicao:posicao + len(som)] = som
    return gravar_wav(inteiro, taxa, destino), [(comeco, comeco + tempo) for comeco, tempo in zip(comecos, tempos)]


def instalar():
    """O pacote kokoro-onnx no venv e o modelo em PASTA_DA_VOZ, só o que falta; no fim, cada voz fala uma frase."""
    if importlib.util.find_spec("kokoro_onnx"):
        print("Pacote da voz: já instalado")
    else:
        feito = subprocess.run([sys.executable, "-m", "pip", "install", "-q", PACOTE], capture_output=True,
                               timeout=1200)
        print(f"Pacote da voz: {'instalado' if feito.returncode == 0 else f'falhou (código {feito.returncode})'}")
        if feito.returncode != 0:
            return 1
    os.makedirs(PASTA_DA_VOZ, exist_ok=True)
    for nome in ARQUIVOS_DO_MODELO:
        caminho = os.path.join(PASTA_DA_VOZ, nome)
        if os.path.exists(caminho) and os.path.getsize(caminho) > 1_000_000:
            print(f"{nome}: já baixado ({os.path.getsize(caminho) // 1_000_000} MB)")
            continue
        if shutil.disk_usage(PASTA_DA_VOZ).free < LIVRE_PARA_BAIXAR:
            print(f"{nome}: não baixado (menos de {LIVRE_PARA_BAIXAR // 1024 ** 3} GB livres no disco)")
            return 1
        parcial = caminho + ".baixando"
        try:
            urllib.request.urlretrieve(ENDERECO_DO_MODELO + nome, parcial)
        except Exception as e:
            print(f"{nome}: não baixado ({type(e).__name__})")
            return 1
        os.replace(parcial, caminho)
        print(f"{nome}: baixado ({os.path.getsize(caminho) // 1_000_000} MB)")
    kokoro = _kokoro()
    vozes = vozes_do_brasil(kokoro.get_voices())
    os.makedirs(PASTA, exist_ok=True)
    for rotulo, voz in vozes:
        destino = os.path.join(PASTA, f"teste_{rotulo}.wav")
        segundos = falar(kokoro, FRASE_DO_TESTE, voz, destino)
        os.remove(destino)
        print(f"Voz de {rotulo}: a frase do teste em {segundos:.1f} s")
    print(f"Vozes do Brasil no modelo: {len(vozes)} de {len(VOZES)}")
    return 0 if len(vozes) == len(VOZES) else 1


def sem_fala(arquivo):
    """O vídeo em que ninguém fala (pelo reconhecimento de voz); False quando não deu para ouvir."""
    palavras = videos.palavras_faladas(arquivo)
    return palavras is not None and len(palavras) <= PALAVRAS_DE_RUIDO


def frases_da_resposta(resposta):
    """
    (cena, incômodo, [Parte]) da resposta da IA (o JSON do PROMPT_DO_ROTEIRO), cada frase limpa e sem a chamada
    que ela escreve mesmo assim; ("", "", []) sem o que ler. O texto corrido também vale, na mesma ordem; o JSON pela metade,
    não, porque a voz leria as chaves.
    """
    import edicao_video
    dados = edicao_video._json_do_texto(resposta or "")
    if dados:
        brutas = dados.get("partes") if isinstance(dados.get("partes"), list) else []
        brutas = [bruta if isinstance(bruta, dict) else {"fala": bruta} for bruta in brutas]
        partes = [Parte(_sem_a_chamada(bruta.get("fala")), _segundo(bruta.get("de")), _segundo(bruta.get("ate")))
                  for bruta in brutas]
        cena, incomodo = _sem_a_chamada(dados.get("cena")), _sem_a_chamada(dados.get("incomodo"))
    else:
        corrido = limpar_a_fala(None if "{" in (resposta or "") else resposta)
        cena, incomodo, *resto = [*map(_sem_a_chamada, frases_da_fala(corrido)), "", ""]
        partes = [Parte(frase) for frase in resto]
    return cena, incomodo, [parte for parte in partes if parte.fala]


def _sem_a_chamada(frase):
    """A frase da IA limpa; "" quando ela é a chamada, que é do servidor."""
    limpa = limpar_a_fala(frase)
    return "" if _CHAMADA_DA_IA.search(limpa) else limpa


def _segundo(valor):
    """O segundo do vídeo que a IA deu (12, "12s" ou "0:12"), ou None."""
    achado = re.fullmatch(r"\s*(?:(\d+):)?(\d+(?:[.,]\d+)?)\s*s?\s*", str(valor if valor is not None else ""))
    return int(achado.group(1) or 0) * 60 + float(achado.group(2).replace(",", ".")) if achado else None


def exemplo_da_vez(nome=""):
    """
    O exemplo do jeito de falar no pedido deste vídeo: (o produto dele, o JSON), sorteado entre os EXEMPLOS_DA_VOZ, nunca o do
    vídeo anterior nem o de um produto parecido com o do vídeo (nome), que a IA copiaria.
    """
    import edicao_video
    raizes = {palavra[:6] for palavra in edicao_video._sem_acento(nome) if len(palavra) >= 4}
    servem = [exemplo for exemplo in EXEMPLOS_DA_VOZ
              if not raizes & {palavra[:6] for palavra in edicao_video._sem_acento(exemplo[0]) if len(palavra) >= 4}]

    def sortear(dados):
        novos = [exemplo[0] for exemplo in servem or EXEMPLOS_DA_VOZ if exemplo[0] != dados.get("exemplo")]
        dados["exemplo"] = random.choice(novos)
        return dados["exemplo"]

    escolhido = db.atualizar_config(CHAVE_DA_VEZ, sortear) or random.choice(servem or EXEMPLOS_DA_VOZ)[0]
    produto, cena, incomodo, partes = next(exemplo for exemplo in EXEMPLOS_DA_VOZ if exemplo[0] == escolhido)
    return produto, json.dumps({"cena": cena, "incomodo": incomodo,
                                "partes": [{"de": 8 + 5 * i, "ate": 13 + 5 * i, **dict(zip(("mostra", "muda", "fala"), parte))}
                                           for i, parte in enumerate(partes)]}, ensure_ascii=False)


def pedir_a_fala(video, nome, duracao, palavras, exemplo, antes=None):
    """
    As frases que a IA escreve vendo o vídeo (frases_da_resposta), no jeito do exemplo (exemplo_da_vez), para uma fala de até
    `palavras` palavras. Com antes (as que ela escreveu e que não bastaram), o pedido diz quanto falta e as que não servem.
    """
    import api_gemini
    import assistente_shopee_video as assistente
    import estilos_da_edicao
    trocas = estilos_da_edicao.pedido_das_trocas(video, duracao, "Use esses segundos em \"de\" e \"ate\".")
    # Além das partes, a fala tem a cena, o incômodo e a chamada.
    partes = max(1, frases_que_cabem(palavras) - 3) + PARTES_A_MAIS
    pedido = PROMPT_DO_ROTEIRO.format(nome=nome or "o produto do vídeo", segundos=int(round(duracao)), partes=partes,
                                      por_frase=PALAVRAS_DA_FRASE, produto_do_exemplo=exemplo[0], exemplo=exemplo[1],
                                      trocas=f" {trocas}" if trocas else "",
                                      diretrizes=assistente.ler_diretrizes())
    if antes:
        boa = montar_a_fala(antes, nome, palavras, duracao, so_as_boas=True)
        erradas = "".join(f'\n- "{frase}" ({porque})' for frase, porque in _que_nao_servem(antes, nome))
        calada = "".join(f" Ninguém fala do segundo {inicio:.0f} ao {fim:.0f}: conte também o que aparece ali."
                         for inicio, fim in silencios(boa, duracao))
        pedido += PEDIDO_DE_NOVO.format(servem=contar_palavras(texto_da_fala(boa)), palavras=palavras, partes=partes,
                                        silencios=calada, erradas="\nEstas frases não servem:" + erradas if erradas else "")
    try:
        resposta = asyncio.run(api_gemini.analisar_video_gemini(video, pedido))
    except Exception:
        resposta = None
    return frases_da_resposta(resposta)


def _que_nao_servem(escrita, nome):
    """[(frase, porquê)] das frases da escrita (frases_da_resposta) que a voz não diz."""
    cena, incomodo, partes = escrita
    conferidas = ((frase, por_que_a_voz_nao_diz(frase, nome)) for frase in (cena, incomodo, *(parte.fala for parte in partes)))
    return [(frase, porque) for frase, porque in conferidas if porque]


def _completada(escrita, outra, vaos):
    """A escrita com as partes da outra que aparecem nos vãos em que ela não falava (silencios), na ordem do vídeo."""
    cena, incomodo, partes = escrita
    novas = [parte for parte in outra[2] if parte.de is not None and any(inicio - 1 <= parte.de < fim for inicio, fim in vaos)]
    juntas = sorted((*partes, *novas), key=lambda parte: parte.de if parte.de is not None else -1.0)
    return cena, incomodo, juntas


def escrever_a_fala(video, nome, duracao, palavras):
    """
    As frases da narração do vídeo (frases_da_resposta), para montar_a_fala: a IA as escreve e, quando as que servem não
    bastam (_basta), escreve de novo, uma vez, sabendo quais não servem e em que trecho ninguém fala; fica o que enche mais o
    vídeo: a 1ª, a 2ª ou a 1ª completada com a 2ª nesses trechos. O registro diz só quantas servem e os porquês fixos.
    """
    def montada(frases):
        return montar_a_fala(frases, nome, palavras, duracao, so_as_boas=True)

    exemplo = exemplo_da_vez(nome)
    escrita = pedir_a_fala(video, nome, duracao, palavras, exemplo)
    if not escrita[2]:
        return escrita
    erradas, como, boa = _que_nao_servem(escrita, nome), FALA_CERTA, montada(escrita)
    if not _basta(boa, palavras, duracao):
        como = FALA_REFEITA
        outra = pedir_a_fala(video, nome, duracao, palavras, exemplo, antes=escrita)
        escrita = max(escrita, outra, _completada(escrita, outra, silencios(boa, duracao)),
                      key=lambda frases: _quanto_enche(montada(frases), duracao))
    elif erradas:
        como = FALA_ESCOLHIDA
    todas = sum(map(bool, escrita[:2])) + len(escrita[2])
    porques = ", ".join(sorted({porque for _frase, porque in erradas}))
    registro_processos.registrar("shopee_video", PROCESSO_DA_FALA, como,
                                 f"{todas - len(_que_nao_servem(escrita, nome))} de {todas} frases servem"
                                 + (f": {porques}" if porques else ""), ok=True)
    return _revisada(_com_a_imagem(video, nome, escrita, duracao))


# A IA erra a hora do que ela viu: numa amostra de 24/12/2026, a voz disse "Tem esse tônico para borrifar" com o shampoo e a
# máscara na tela. Com os quadros da hora de cada parte, numerados como os dos textos (estilos_da_edicao), ela diz o que vê, se a
# frase combina e se ela só vale com aquilo na tela. Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
PROCESSO_DA_IMAGEM = "edição do vídeo: fala conferida com a imagem"
PROMPT_DA_IMAGEM = (
    "As imagens são de um vídeo do produto \"{nome}\", narrado por uma amiga que mostra um achado para a outra. Cada uma tem um "
    "número em cima e mostra dois momentos seguidos, enquanto ela diz a frase daquele número. As frases:\n{frases}\n\n"
    "Faça um número de cada vez. Primeiro, em \"na_imagem\", diga o que se vê na imagem dele: o item, a cor, a parte do produto e "
    "o que a mão ou a pessoa faz. Só depois compare com a frase. \"combina\": false quando ela fala de um item, uma cor, uma parte "
    "ou uma ação que não está em \"na_imagem\"; true quando está, e também quando fala do produto inteiro ou do dia a dia. "
    "\"so_ali\": true quando ela só faz sentido com aquilo na tela (fala de um item do kit, de uma cor ou de um movimento); false "
    "quando serve em qualquer hora do vídeo. Quando \"combina\" for false, escreva em \"outra\" a frase certa para essa imagem, do "
    "mesmo tamanho e no mesmo jeito de falar, que conte no que aquilo ajuda a outra no dia dela, sem descrever a imagem e sem "
    "prometer saúde, resultado no corpo ou que o produto dura; sem preço nem marca.\n\nResponda só com um JSON: {{\"textos\": "
    "[{{\"numero\": 1, \"na_imagem\": \"...\", \"combina\": true ou false, \"so_ali\": true ou false, \"outra\": \"\"}}]}}, com um item "
    "para cada número.")


def _com_a_imagem(video, nome, escrita, duracao):
    """
    A escrita (frases_da_resposta) com as partes que têm hora conferidas com a imagem dela: a que não combina dá lugar à que a
    IA escreve do que aparece ali ou, quando a nova não serve (por_que_a_voz_nao_diz), sai. Sem os quadros ou sem a resposta,
    todas ficam como vieram.
    """
    import estilos_da_edicao
    cena, incomodo, partes = escrita
    com_hora = [parte for parte in partes if parte.de is not None and parte.ate is not None and parte.de < parte.ate <= duracao + 1]
    if not com_hora:
        return escrita
    frases = "\n".join(f'{i}. "{parte.fala}"' for i, parte in enumerate(com_hora, 1))
    respostas = estilos_da_edicao.ver_as_imagens(video, [(parte.de, parte.ate) for parte in com_hora], duracao,
                                                 PROMPT_DA_IMAGEM.format(nome=nome or "o produto do vídeo", frases=frases))
    if not respostas:
        registro_processos.registrar("shopee_video", PROCESSO_DA_IMAGEM, "sem a conferência",
                                     "sem os quadros" if respostas is None else "sem a resposta da IA", ok=None)
        return escrita
    certas, trocadas, tiradas = [], 0, 0
    for parte in partes:
        resposta = respostas.get(str(com_hora.index(parte) + 1)) or {} if parte in com_hora else {}
        parte = parte._replace(so_ali=resposta.get("so_ali") is True)
        if resposta.get("combina") is not False:
            certas.append(parte)
            continue
        outra = _sem_a_chamada(resposta.get("outra"))
        if outra and not por_que_a_voz_nao_diz(outra, nome) and outra not in (feita.fala for feita in (*partes, *certas)):
            certas.append(parte._replace(fala=outra, so_ali=True))
            trocadas += 1
        else:
            tiradas += 1
    registro_processos.registrar("shopee_video", PROCESSO_DA_IMAGEM, "conferida",
                                 f"{trocadas} trocada(s) e {tiradas} tirada(s) de {len(com_hora)}", ok=None)
    return cena, incomodo, certas


def _revisada(escrita):
    """
    A escrita (frases_da_resposta) com a ortografia e a concordância revisadas, como os textos da tela: a voz de uma amostra de
    24/12/2026 disse "os fios caem no pente e parecem que nunca passam daquele tamanho".
    """
    import edicao_video
    cena, incomodo, partes = escrita
    frases = [{"fala": frase} for frase in (cena, incomodo, *(parte.fala for parte in partes))]
    edicao_video.revisar_lugares([(frase, "fala", len(frase["fala"]) + 12) for frase in frases if frase["fala"]])
    cena, incomodo, *faladas = (frase["fala"] for frase in frases)
    return cena, incomodo, [parte._replace(fala=fala) for parte, fala in zip(partes, faladas)]


# No vídeo curto não cabem todas as frases, e a conferência tira outras: a que sobra às vezes não responde à cena do começo. Foi assim em 4
# dos 9 vídeos narrados de 01/01/2027 ("Imagina guardar comida na geladeira e ficar tudo misturado. O material liso facilita a limpeza no dia
# a dia."; e, sozinha, "O papel alumínio também encaixa direitinho na mesma caixa."). Antes de a voz ler, a IA lê a fala como ela ficou e
# troca só a cena, que não depende da imagem: as outras já foram conferidas com ela e não mudam. Com a IA reescrevendo todas, a prova das
# 21h13 ligou 2 das 4 soltas. Decisão do Claude pela P449 1 (01/01/2027): DECISOES.md, Shopee Vídeo.
PROCESSO_DA_LIGACAO = "edição do vídeo: fala da narração ligada"
JA_LIGAVA, LIGADA, FICOU_COMO_ESTAVA = "já ligava", "ligada", "ficou como estava"
# Quantas palavras a cena nova pode ter a mais que a de antes: a fala foi medida para caber no vídeo.
FOLGA_DA_LIGACAO = 2
PROMPT_DA_CENA = """Uma voz lê isto por cima de um vídeo do produto "{nome}". Quem fala é uma amiga que mostra um achado para a outra.

CENA: {antes}
DEPOIS, e isto não muda:
{depois}

A CENA é um momento do dia da outra. Ela só serve quando a frase 1 é a resposta dela: quem ouve a cena já está precisando do que a frase 1
conta. Em outros produtos, com a mesma frase 1 e só a cena trocada:
{exemplos}

Responda nesta ordem:
- "precisa": do que a outra está precisando na CENA, em poucas palavras;
- "resolve": o que a frase 1 resolve, em poucas palavras;
- "liga": true, se as duas coisas são a mesma; false, se não são;
- "cena": "" quando liga; quando não liga, outra cena, em que a outra está precisando do que está em "resolve".

A outra cena:
- acontece de verdade no dia dela, em casa, na rua ou no trabalho, e se entende na primeira vez;
- {tamanho}, com até {maximo} palavras no total, nas palavras simples de quem conversa, em português certo;
- não fala do produto nem do que ele tem ou faz, e não repete as palavras das frases de DEPOIS;
- sem saúde nem corpo, sem preço, sem marca, sem cor, sem "aqui", "ali" ou "essa", e sem "comprei" ou "usei".
{de_novo}
Responda só com um JSON: {{"precisa": "...", "resolve": "...", "liga": true, "cena": ""}}"""
# Sem a cena, que não coube, a fala começa por uma frase da imagem.
PROMPT_DA_PRIMEIRA = """Uma voz lê isto por cima de um vídeo do produto "{nome}". Quem fala é uma amiga que mostra um achado para a outra.

{depois}

Nada é dito antes da frase 1: a outra ainda não sabe do que se trata. Ela só serve quando se entende sozinha e já diz no que o produto ajuda.
"Também", "além disso" e "e ainda", sem nada antes, sobram.

Responda nesta ordem:
- "liga": true, se a frase 1 serve assim; false, se não serve;
- "cena": "" quando serve; quando não serve, a frase 1 dita de outro jeito.

O outro jeito:
- fala da mesma coisa que ela, porque é dito na hora em que aquilo aparece no vídeo, e não acrescenta nada que não esteja nela ou no nome do
produto;
- uma frase só, com até {maximo} palavras, nas palavras simples de quem conversa, em português certo;
- sem saúde nem corpo, sem preço, sem marca, sem "aqui", "ali" ou "essa" quando ela não tinha, e sem "comprei" ou "usei".
{de_novo}
Responda só com um JSON: {{"liga": true, "cena": ""}}"""
_DE_NOVO = '\nVocê já respondeu uma vez, com "{nova}", e ela não serve: {porque}. Escreva outra.\n'
# (a cena que não liga, a que liga, a frase 1, igual nas duas), de outros produtos.
EXEMPLOS_DA_LIGACAO = (
    ("Sabe quando você sai de casa atrasada?", "Sabe quando você procura o carregador e acha tudo, menos ele?",
     "Cada coisa tem o bolso dela, e você acha de primeira."),
    ("Toda vez que chega visita, falta lugar no sofá.", "Toda vez que chega visita, você repara no sofá sem graça.",
     "Uma cor viva já muda a cara da sala."))


def _por_que_a_cena_nao_serve(nova, antes, depois, nome, da_imagem):
    """
    O porquê fixo de a cena nova não valer no lugar das frases de antes ([Parte]), com as de depois ([Parte]), ou "". da_imagem: ela troca a
    frase que é dita na hora da imagem dela, e não a cena.
    """
    frases, de_antes = frases_da_fala(nova), texto_da_fala(antes)
    if not frases:
        return "sem a frase nova"
    # A frase da imagem pode só descrever, e a que já era assim antes também.
    aceitas = {"", SO_DESCREVE, por_que_a_voz_nao_diz(de_antes, nome)} - set(PROIBIDAS) if da_imagem else {""}
    nao_diz = [porque for porque in (por_que_a_voz_nao_diz(frase, nome) for frase in frases) if porque not in aceitas]
    if nao_diz:
        return f"{NAO_SE_DIZ}: {nao_diz[0]}"
    if contar_palavras(nova) > contar_palavras(de_antes) + FOLGA_DA_LIGACAO:
        return f"passa de {contar_palavras(de_antes) + FOLGA_DA_LIGACAO} palavras"
    if _APONTA.search(nova) and not (da_imagem and _APONTA.search(de_antes)):
        return "aponta para a tela na hora errada"
    if tuple(nova.casefold().split()[:2]) in {tuple(parte.fala.casefold().split()[:2]) for parte in depois}:
        return "começa igual a outra frase"
    return ""


def ligar_a_fala(fala, escrita, nome, diario=None):
    """
    A fala montada (montar_a_fala) com a cena do começo levando ao que vem depois: a IA a lê como ela ficou e, se a 1ª frase de depois não
    responde à cena, escreve outra (PROMPT_DA_CENA); na fala que ficou sem a cena, a 1ª frase é que tem de se entender sozinha
    (PROMPT_DA_PRIMEIRA). A que não serve é pedida mais uma vez, com o porquê. Sem a resposta ou sem uma que sirva, fica a fala de antes.
    diario, quando vem, ganha (a fala de antes, a nova ou "", o porquê), para as amostras e o caderno da edição.
    """
    faladas, chamada = [parte for parte in fala if parte.fala != CHAMADA_DA_VOZ], [parte for parte in fala if parte.fala == CHAMADA_DA_VOZ]
    da_cena = 0
    while da_cena < len(faladas) and faladas[da_cena].fala in escrita[:2]:
        da_cena += 1
    antes, depois = faladas[:da_cena or 1], faladas[da_cena or 1:]
    if not faladas or da_cena and not depois:
        return fala
    molde, listadas = (PROMPT_DA_CENA, depois) if da_cena else (PROMPT_DA_PRIMEIRA, faladas)
    como, porque, nova, de_novo = FICOU_COMO_ESTAVA, "sem a resposta da IA", "", ""
    for _tentativa in range(2):
        dados = _ia_da_ligacao(molde.format(
            nome=nome or "o produto do vídeo", antes=texto_da_fala(antes), de_novo=de_novo,
            depois="\n".join(f"{n}. {parte.fala}" for n, parte in enumerate(listadas, 1)),
            exemplos="\n".join(f'- não liga: "{solta}" e, depois, "{frase}"\n- liga: "{ligada}" e, depois, "{frase}"'
                               for solta, ligada, frase in EXEMPLOS_DA_LIGACAO),
            tamanho="uma frase só" if len(antes) == 1 else "uma ou duas frases",
            maximo=contar_palavras(texto_da_fala(antes)) + FOLGA_DA_LIGACAO))
        if not dados:
            break
        if dados["liga"]:
            como, porque = JA_LIGAVA, ""
            break
        nova = _sem_a_chamada(dados.get("cena"))
        porque = _por_que_a_cena_nao_serve(nova, antes, depois, nome, not da_cena)
        if not porque:
            como = LIGADA
            break
        de_novo = _DE_NOVO.format(nova=nova, porque=porque)
    ligada = fala
    if como == LIGADA:
        revisada = _revisada((nova, "", []))[0]
        nova = nova if _por_que_a_cena_nao_serve(revisada, antes, depois, nome, not da_cena) else revisada
        ligada = [Parte(nova) if da_cena else antes[0]._replace(fala=nova), *depois, *chamada]
    registro_processos.registrar("shopee_video", PROCESSO_DA_LIGACAO, como, porque, ok=None)
    if diario is not None:
        sem_a_chamada = [parte for parte in ligada if parte.fala != CHAMADA_DA_VOZ]
        diario.append((texto_da_fala(faladas), texto_da_fala(sem_a_chamada) if como == LIGADA else nova, porque or como))
    return ligada


def _ia_da_ligacao(pedido):
    """O JSON da resposta, com o "liga" certo, ou None."""
    import api_gemini
    import edicao_video
    try:
        dados = edicao_video._json_do_texto(asyncio.run(api_gemini.gerar_texto_gemini(pedido)) or "")
    except Exception:
        return None
    return dados if dados and isinstance(dados.get("liga"), bool) else None


# As falas que a voz disse em 01/01/2027, para a prova (video_ia.yml, textos-amostras com "fala"): (o produto, a cena e o incômodo, as frases
# da imagem). As soltas e as que já se ligavam.
FALAS_SOLTAS = (
    ("Kit de potes com travas", ("Imagina guardar comida na geladeira e ficar tudo misturado.",),
     ("O material liso facilita a limpeza no dia a dia.",)),
    ("Cortador de papel filme", (), ("O papel alumínio também encaixa direitinho na mesma caixa.",)),
    ("Relógio de pulso masculino", ("Sabe aquele encontro em que você quer passar uma impressão bem boa?",),
     ("Com esse visor você confere tudo só de bater o olho rápido.",)),
    ("Copo térmico com canudo", ("Sempre que você sai de casa, quer levar sua bebida preferida.",
                                 "Só que carregar aquele copo pesado e grande na bolsa é ruim."),
     ("A cor vermelha destaca bastante.", "Você pendura o enfeite na cordinha.", "A alça ajuda a carregar.", "Fica lindo em cima da mesa.")))
FALAS_LIGADAS = (
    ("Mini processador de alho", ("Eu não sabia que dava pra picar o alho tão rápido.",),
     ("É só jogar os dentes de alho dentro e tampar tudo.",)),
    ("Carimbo de rolinho", ("Olha esse rolinho que carimba linhas inteiras num instante.",),
     ("Aí é só pegar o lápis e colorir do seu jeito.",)),
    ("Lápis de cor triangular", ("Se você estuda todos os dias, já sabe como enjoam os lápis comuns.",),
     ("Olha que lindeza essas cores organizadas na lata.",)))


def prova_da_ligacao():
    """No log, o que a IA faz com as falas fixas da prova (ligar_a_fala): as soltas que ela liga e as boas que ela deixa como estão."""
    ligadas = iguais = 0
    for falas, soltas in ((FALAS_SOLTAS, True), (FALAS_LIGADAS, False)):
        for nome, cena, frases in falas:
            diario = []
            ligar_a_fala([*map(Parte, (*cena, *frases)), Parte(CHAMADA_DA_VOZ)], (*cena, "", "")[:2] + ([],), nome, diario)
            _antes, nova, porque = diario[0]
            ligadas += soltas and porque == LIGADA
            iguais += not soltas and porque == JA_LIGAVA
            print(f"Ligação ({nome}, {'solta' if soltas else 'boa'}): {porque}{': ' + nova if nova else ''}")
    print(f"Amostra da ligação: {ligadas} de {len(FALAS_SOLTAS)} soltas ligadas e {iguais} de {len(FALAS_LIGADAS)} boas como estavam")
    return 0


def roteiro_do_tamanho(video, nome, duracao, palavras, diario=None):
    """O texto da narração do vídeo, de até `palavras` palavras (escrever_a_fala, montar_a_fala e ligar_a_fala, que enche o diario)."""
    escrita = escrever_a_fala(video, nome, duracao, palavras)
    return texto_da_fala(ligar_a_fala(montar_a_fala(escrita, nome, palavras, duracao), escrita, nome, diario))


def _candidatos():
    """Os vídeos da Fonte dos Vídeos do robô que ainda não foram usados, do mais novo para o mais velho."""
    import assistente_shopee_video as assistente
    fonte = (db.ler_config("shopee_video", {}) or {}).get("fonte") or assistente.FONTE_PADRAO
    return assistente.candidatos_nao_usados(fonte)


def _produto(link):
    """(nome, foto em bytes, link do anúncio) do produto do link do vídeo; None sem o produto ou sem a foto."""
    import assistente_shopee_video as assistente
    import postador_shopee_video as ps
    try:
        produtos, destino = asyncio.run(assistente.produtos_do_link(link))
        foto = ps.baixar_foto(produtos[0].get("imagem")) if produtos else None
    except Exception:
        return None
    if not produtos or not foto:
        return None
    return produtos[0].get("nome") or "", foto, destino


def escolher_videos():
    """Até AMOSTRAS vídeos sem fala da fonte, com o produto e a foto: [(arquivo, duração, (nome, foto, link))]."""
    escolhidos, olhados = [], 0
    for _id, arquivo, link, _legenda in _candidatos():
        if len(escolhidos) >= AMOSTRAS or olhados >= VIDEOS_OLHADOS:
            break
        if not arquivo or not link or not os.path.exists(arquivo) or not arquivo.lower().endswith(".mp4"):
            continue
        duracao = videos.duracao(arquivo)
        if not DURACAO_MINIMA <= duracao <= DURACAO_MAXIMA:
            continue
        olhados += 1
        produto = _produto(link)
        if produto and sem_fala(arquivo):
            escolhidos.append((arquivo, duracao, produto))
    print(f"Vídeos olhados: {olhados}; sem fala e com o produto: {len(escolhidos)}")
    return escolhidos


def _falas_que_cabem(kokoro, vozes, video, nome, duracao, pasta, etapas=None, diario=None):
    """
    (fala, [(rótulo, wav, segundos, velocidade)], "") das vozes que cabem no vídeo: a fala da IA, em [Parte]; se nem na
    VELOCIDADE_MAXIMA ela cabe, a mesma com menos frases (1 vez). (None, [], porquê) sem a fala: SEM_A_FALA_DA_IA ou
    FALA_QUE_NAO_CABE. diario, quando vem, ganha todas as frases que a IA escreveu e, depois, o da ligação delas (ligar_a_fala).
    """
    palavras = palavras_que_cabem(duracao)
    escrita = escrever_a_fala(video, nome, duracao, palavras)
    if etapas:
        etapas.feita("fala da IA")
    if diario is not None:
        diario.append([escrita[0], escrita[1], *(parte.fala for parte in escrita[2])])
    for _tentativa in range(2):
        fala = ligar_a_fala(montar_a_fala(escrita, nome, palavras, duracao), escrita, nome, diario)
        lida = texto_da_fala(fala)
        if contar_palavras(lida) < MINIMO_DE_PALAVRAS:
            return None, [], SEM_A_FALA_DA_IA
        gravadas, mais_longa = [], 0.0
        for rotulo, voz in vozes:
            wav = os.path.join(pasta, f"{rotulo}.wav")
            segundos = falar(kokoro, lida, voz, wav)
            velocidade = velocidade_que_cabe(segundos, duracao)
            mais_longa = max(mais_longa, segundos)
            if velocidade is None:
                break
            if velocidade != 1.0:
                segundos = falar(kokoro, lida, voz, wav, velocidade)
            gravadas.append((rotulo, wav, segundos, velocidade))
        else:
            return fala, gravadas, ""
        # A fala não coube nem lida mais rápido: vai com menos frases, na medida do que coube.
        cabe = tempo_para_a_voz(duracao) * VELOCIDADE_MAXIMA
        palavras = max(MINIMO_DE_PALAVRAS, int(contar_palavras(lida) * cabe / max(mais_longa, 0.1) * 0.9))
    return None, [], FALA_QUE_NAO_CABE


def misturar(video, wav, destino, duracao, numero):
    """O vídeo com a voz por cima e o fundo baixinho (o som do vídeo ou, no mudo, a música da amostra)."""
    com_som = not videos.mudo(video)
    musica = None if com_som else musica_da_amostra(numero)
    fundo = videos.volume_do_som(video if com_som else musica)
    comando = comando_da_mistura(video, wav, destino, duracao, ganho(videos.volume_do_som(wav), VOLUME_DA_VOZ),
                                 ganho(fundo, VOLUME_DO_FUNDO), musica=musica, com_som=com_som,
                                 sobe=onde_o_fundo_sobe(wav, duracao, COMECO_DA_VOZ))
    feito = subprocess.run(comando, capture_output=True, timeout=300)
    return feito.returncode == 0 and os.path.exists(destino)


# --- Nos vídeos que vão ao ar (P355 1) ---

def tirar_a_vez():
    """
    A vez do vídeo sem fala que vai ao ar: COM_A_VOZ ou SO_A_MUSICA, um e outro, começando pela voz; a vez anda uma
    casa. Sem o banco, a voz.
    """
    def andar(dados):
        vez = dados.get("vez") if dados.get("vez") in (COM_A_VOZ, SO_A_MUSICA) else COM_A_VOZ
        dados["vez"] = SO_A_MUSICA if vez == COM_A_VOZ else COM_A_VOZ
        return vez
    return db.atualizar_config(CHAVE_DA_VEZ, andar) or COM_A_VOZ


def devolver_a_vez():
    """A vez da voz que falhou volta: o próximo vídeo sem fala vai com ela."""
    def voltar(dados):
        dados["vez"] = COM_A_VOZ
    db.atualizar_config(CHAVE_DA_VEZ, voltar)


def com_a_nossa_musica(video):
    """O fundo da narração deste vídeo é a nossa música (o mudo e o de som baixo demais: misturar_para_postar)?"""
    import edicao_video
    return videos.mudo(video) or edicao_video.baixinho_demais(videos.volume_do_som(video))


def misturar_para_postar(video, wav, destino, duracao, mudo):
    """
    O vídeo com a voz por cima do fundo baixinho, o fundo de como ele iria sem a voz: no mudo e no de som baixo demais
    (edicao_video.baixinho_demais, P237 1), a música de fundo da vez (P55); senão, o som dele. False quando a mistura
    falha ou o som dele não dá para medir (sem a medida, o fundo iria no volume cheio, por cima da voz). A edição fica
    sabendo o que toca por baixo da voz (videos.lembrar_o_fundo), para abrir o vídeo com a mesma música.
    """
    import edicao_video
    medido = None if mudo else videos.volume_do_som(video)
    com_som = not mudo and not edicao_video.baixinho_demais(medido)
    if com_som and medido is None:
        return False
    musica = None
    if not com_som:
        escolhida = edicao_video.musicas_de_fundo(video, forcar=True)[0]
        musica = escolhida[1] if escolhida else None
    fundo = ganho(medido if com_som else videos.volume_do_som(musica) if musica else None, VOLUME_DO_FUNDO)
    comando = comando_da_mistura(video, wav, destino, duracao, ganho(videos.volume_do_som(wav), VOLUME_DA_VOZ), fundo,
                                 musica=musica, com_som=com_som, sobe=onde_o_fundo_sobe(wav, duracao, COMECO_DA_VOZ))
    try:
        feito = subprocess.run(comando, capture_output=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return False
    if feito.returncode != 0 or not os.path.exists(destino):
        return False
    if com_som or musica:
        videos.lembrar_o_fundo(destino, video if com_som else musica, 0.0 if com_som else videos.comeco_depois_da_abertura(musica),
                               fundo, not com_som)
    return True


# O que a nossa voz leu em cada vídeo narrado, enquanto o arquivo não muda: a legenda dele é o próprio texto. Ouvindo a
# narração de volta, a IA erra o que soa igual (nas amostras de 22/12, "trás" no lugar de "traz"), e cada pergunta
# custa uns segundos. Só os ROTEIROS_GUARDADOS últimos, na memória: a edição vem logo depois da narração.
ROTEIROS_GUARDADOS = 8
_roteiros = OrderedDict()
_trava_dos_roteiros = threading.Lock()


def guardar_o_roteiro(narrado, fala, segundos, tempos=None, diario=None):
    """
    Guarda o que a voz leu (fala) e em quantos segundos no vídeo narrado, para legendas_do_roteiro; com tempos, o
    (início, fim) de cada frase da voz espalhada (espalhar_a_voz); com o diario de _falas_que_cabem, o que a IA escreveu.
    """
    marca = videos.marca_do_arquivo(narrado)
    if marca is None or not fala:
        return
    with _trava_dos_roteiros:
        _roteiros[marca] = (fala, segundos, tuple(tempos or ()), tuple(diario or ()))
        while len(_roteiros) > ROTEIROS_GUARDADOS:
            _roteiros.popitem(last=False)


def legendas_do_roteiro(video):
    """
    [(início, fim, frase)] da nossa narração neste vídeo, uma por frase: a voz espalhada, no tempo de cada uma; a lida de
    uma vez, com o tempo repartido pelas letras (a edição acerta cada palavra pelo som). [] no vídeo que não foi narrado
    aqui.
    """
    marca = videos.marca_do_arquivo(video)
    with _trava_dos_roteiros:
        fala, segundos, tempos, _diario = _roteiros.get(marca, ("", 0.0, (), ())) if marca is not None else ("", 0.0, (), ())
    frases = frases_da_fala(fala)
    if frases and len(tempos) == len(frases):
        return [(round(COMECO_DA_VOZ + comeco, 2), round(COMECO_DA_VOZ + fim, 2), frase)
                for (comeco, fim), frase in zip(tempos, frases)]
    letras = sum(len(frase) for frase in frases)
    legendas, inicio = [], COMECO_DA_VOZ
    for frase in frases:
        fim = inicio + segundos * len(frase) / letras
        legendas.append((round(inicio, 2), round(fim, 2), frase))
        inicio = fim
    return legendas


def escrita_do_roteiro(video):
    """O que a IA escreveu para a voz deste vídeo e a ligação das frases, para o caderno da edição; [] no que não foi narrado aqui."""
    marca = videos.marca_do_arquivo(video)
    with _trava_dos_roteiros:
        return list(_roteiros[marca][3]) if marca is not None and marca in _roteiros else []


def _narrar(video, nome, duracao, mudo, destino, pasta):
    """(porquê, detalhe): "" e os números da fala com o vídeo narrado em destino; senão, o porquê fixo e ""."""
    etapas = registro_processos.Etapas()
    try:
        kokoro = _kokoro()
        vozes = [(rotulo, voz) for rotulo, voz in vozes_do_brasil(kokoro.get_voices()) if rotulo == VOZ_DOS_POSTS]
    except Exception:
        return SEM_A_VOZ_NO_SERVIDOR, ""
    if not vozes:
        return SEM_A_VOZ_NO_SERVIDOR, ""
    etapas.feita("abrir a voz")
    diario = []
    fala, gravadas, porque = _falas_que_cabem(kokoro, vozes, video, nome, duracao, pasta, etapas, diario)
    if not fala:
        return porque, ""
    _rotulo, wav, segundos, velocidade = gravadas[0]
    na_hora = any(parte.de is not None for parte in fala)
    espalhada = (espalhar_a_voz(kokoro, fala, vozes[0][1], wav, duracao)
                 if na_hora or tempo_para_a_voz(duracao) - segundos > SOBRA_QUE_ESPALHA else None)
    fim_da_voz, tempos = espalhada or (segundos, None)
    etapas.feita("voz")
    if not misturar_para_postar(video, wav, destino, duracao, mudo):
        return MISTURA_QUE_FALHOU, ""
    lida = texto_da_fala(fala)
    guardar_o_roteiro(destino, lida, fim_da_voz, tempos, diario)
    # O tempo de cada palavra da nossa voz, ouvido enquanto a IA escreve os textos da edição: o texto já se sabe, e o modelo
    # leve basta numa voz limpa.
    threading.Thread(target=videos.palavras_faladas, args=(destino, videos.MODELO_DA_FALA_LIMPA), daemon=True).start()
    etapas.feita("mistura")
    registro_processos.registrar("shopee_video", PROCESSO_DAS_ETAPAS_DA_VOZ, NARRADO, etapas.texto(), ok=None)
    return "", (f"{contar_palavras(lida)} palavra(s) em {segundos:.0f} s de fala, num vídeo de {duracao:.0f} s, "
                f"velocidade {velocidade:.2f}" + (", cada frase na hora da imagem" if tempos and na_hora else
                                                 ", com pausas até o fim do vídeo" if tempos else ""))


def narrar_para_postar(video, nome, destino, sorteada=False):
    """
    A narração no vídeo que vai ao ar (P355 1). No vídeo sem fala (o mudo, ou o que o reconhecimento de voz não ouve
    ninguém falando: sem_fala), de DURACAO_MINIMA a DURACAO_MAXIMA s e com o nome do produto (nome), a vez
    (tirar_a_vez) diz se ele vai com a voz: na vez dela, a IA escreve a fala vendo o vídeo, a voz de mulher a narra, e
    o vídeo com a voz por cima do fundo baixinho fica em destino, para a edição de sempre (misturar_para_postar).
    Devolve COM_A_VOZ (o vídeo narrado em destino), SO_A_MUSICA (o vídeo sem fala na vez da música, que vai como
    antes) ou "" (fora da medição: com fala, sem saber se tem fala, fora da duração, sem o nome ou a voz que falhou,
    que devolve a vez). O registro anota cada vídeo sem fala, com o porquê fixo da voz que falhou. Com sorteada (o
    vídeo de um amigo no grupo dos amigos, P447 1), metade vai com a voz pelo sorteio, sem mexer na vez, que é a da
    medição dos vídeos do Rafael; sorteada=COM_A_VOZ (as amostras dos estilos) já é a voz, sem o sorteio.
    """
    if not NARRACAO_NOS_POSTS or not nome or not video or not os.path.exists(video):
        return ""
    duracao = videos.duracao(video)
    if not DURACAO_MINIMA <= duracao <= DURACAO_MAXIMA:
        return ""
    mudo = videos.mudo(video)
    if not mudo and not sem_fala(video):
        return ""
    vez = tirar_a_vez() if not sorteada else random.choice((COM_A_VOZ, SO_A_MUSICA)) if sorteada is True else sorteada
    if vez != COM_A_VOZ:
        registro_processos.registrar("shopee_video", PROCESSO_DA_NARRACAO, NA_VEZ_DA_MUSICA,
                                     POR_SORTEIO if sorteada else "", ok=None)
        return SO_A_MUSICA
    pasta = os.path.splitext(destino)[0] + "_voz"
    try:
        os.makedirs(pasta, exist_ok=True)
        porque, detalhe = _narrar(video, nome, duracao, mudo, destino, pasta)
    except Exception as e:
        porque, detalhe = f"erro ({type(e).__name__})", ""
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
    if porque:
        if not sorteada:
            devolver_a_vez()
        if os.path.exists(destino):
            os.remove(destino)
        registro_processos.registrar("shopee_video", PROCESSO_DA_NARRACAO, SEM_A_NARRACAO, porque, ok=False)
        return ""
    registro_processos.registrar("shopee_video", PROCESSO_DA_NARRACAO, NARRADO, detalhe, ok=True)
    return COM_A_VOZ


def fazer_as_amostras():
    """As AMOSTRAS amostras, cada uma nas 2 vozes, no privado do Rafael; o log só com números."""
    import avisar_rafael
    import edicao_video
    try:
        kokoro = _kokoro()
    except Exception as e:
        print(f"A voz não abriu ({type(e).__name__}): rode antes a ação narracao-instalar")
        return 1
    vozes = vozes_do_brasil(kokoro.get_voices())
    if len(vozes) < len(VOZES):
        print(f"Vozes do Brasil no modelo: {len(vozes)} de {len(VOZES)}")
        return 1
    escolhidos = escolher_videos()
    if not escolhidos:
        print("Nenhum vídeo sem fala com o produto na fonte agora")
        return 1
    avisar_rafael.mandar_texto(
        f"🎙️ As amostras da narração por voz de IA (P353): {len(escolhidos)} vídeo(s) sem fala da Fonte dos Vídeos, "
        "cada um com a voz de mulher e a de homem, feitas aqui no servidor, de graça (o Kokoro, de código aberto). "
        "A fala é da IA, vendo o vídeo, e a música ou o som do vídeo ficam baixinho por baixo. Nada mudou no robô: "
        "depois me diga, na conversa, se a narração entra nos vídeos sem fala e com qual voz.")
    mandados = 0
    for numero, (arquivo, duracao, (nome, foto, link)) in enumerate(escolhidos, start=1):
        pasta = os.path.join(PASTA, f"amostra_{numero}")
        os.makedirs(pasta, exist_ok=True)
        try:
            fala, gravadas, _porque = _falas_que_cabem(kokoro, vozes, arquivo, nome, duracao, pasta)
            if not fala:
                print(f"Amostra {numero}: vídeo de {duracao:.0f} s, sem uma fala que caiba")
                continue
            partes = []
            for rotulo, wav, segundos, velocidade in gravadas:
                narrado = os.path.join(pasta, f"{rotulo}_narrado.mp4")
                editado = os.path.join(pasta, f"{rotulo}_editado.mp4")
                if not misturar(arquivo, wav, narrado, duracao, numero):
                    partes.append(f"{rotulo}: a mistura falhou")
                    continue
                motivo, _como, _detalhe = edicao_video.editar_para_postar(narrado, foto, editado, nome)
                final = editado if not motivo and os.path.exists(editado) else narrado
                legenda = legenda_da_amostra(numero, len(escolhidos), rotulo, texto_da_fala(fala), nome, link)
                foi = avisar_rafael.mandar_video(final, legenda)
                mandados += bool(foi)
                partes.append(f"{rotulo}: {segundos:.1f} s, velocidade {velocidade:.2f}, "
                              f"{'editado' if final == editado else 'sem a edição'}, "
                              f"{'mandado' if foi else 'não mandado'}")
            print(f"Amostra {numero}: vídeo de {duracao:.0f} s, fala de {contar_palavras(fala)} palavras; "
                  + "; ".join(partes))
        finally:
            shutil.rmtree(pasta, ignore_errors=True)
    print(f"Vídeos mandados ao privado: {mandados}")
    return 0 if mandados else 1


# --- As vozes do Google para as edições do Claude ---
# Nas edições com a skill (edicao_claude.py), a narração dos vídeos sem fala vai com a voz mais natural que for grátis
# (pedido do Rafael de 20/12/2026: "deixa a voz de forma mais natural possível. Para cada vídeo pode colocar uma voz
# nova"): a fala do Gemini, o modelo de voz do Google, só pela chave grátis do servidor (P415 2; a paga, nunca: ele
# quer só o que é grátis), com uma voz diferente em cada vídeo, entre as VOZES_DO_GOOGLE. O Claude escreve as falas,
# escolhe a voz e o jeito de falar e as manda cifradas (cifrar_as_falas, pelo video_ia.yml com vozes-para-o-claude); o
# servidor grava cada fala num caso do casos_robo (vozes_para_o_claude), que o casos_robo.yml leva cifrado de volta. A
# chave nunca sai do servidor, e o log tem só contagens, o modelo e as vozes.
VOZES_DO_GOOGLE = ("Zephyr", "Puck", "Charon", "Kore", "Fenrir", "Leda", "Orus", "Aoede", "Callirrhoe", "Autonoe",
                   "Enceladus", "Iapetus", "Umbriel", "Algieba", "Despina", "Erinome", "Algenib", "Rasalgethi",
                   "Laomedeia", "Achernar", "Alnilam", "Schedar", "Gacrux", "Pulcherrima", "Achird",
                   "Zubenelgenubi", "Vindemiatrix", "Sadachbia", "Sadaltager", "Sulafat")
TAXA_DO_GOOGLE = 24000            # o som que o modelo devolve: PCM de 16 bits, mono
MAXIMO_DE_FALAS = 6
MAXIMO_DA_FALA = 600              # letras de cada fala: a narração de um vídeo curto
MAXIMO_DO_JEITO = 300
# O plano grátis do modelo de voz aceita poucos pedidos por minuto (3, na tabela do Google): uma pausa entre as
# falas e, na cota do minuto estourada, mais uma tentativa depois de esperar.
ESPERA_ENTRE_AS_FALAS = 21
ESPERA_DA_COTA = 40
PROCESSO_DAS_VOZES = "edição do Claude: vozes do Google"


def modelo_de_voz(cliente):
    """O modelo de voz (tts) que a chave enxerga, o Flash antes do Pro (o Pro não tem plano grátis); None sem nenhum."""
    nomes = sorted(m.name.split("/")[-1] for m in cliente.models.list() if "tts" in (m.name or ""))
    flash = [nome for nome in nomes if "flash" in nome]
    return (flash or nomes or [None])[0]


def falar_pelo_google(cliente, modelo, texto, voz, jeito, destino):
    """Grava em destino (WAV mono, TAXA_DO_GOOGLE) a fala do texto na voz do Google, no jeito pedido. Devolve os s."""
    from google.genai import types
    pedido = f"{jeito.strip()}: {texto.strip()}" if (jeito or "").strip() else texto.strip()
    config = types.GenerateContentConfig(
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voz))))
    resposta = cliente.models.generate_content(model=modelo, contents=pedido, config=config)
    dados = resposta.candidates[0].content.parts[0].inline_data.data
    if not dados:
        raise ValueError("sem o som na resposta")
    with wave.open(destino, "wb") as arquivo:
        arquivo.setnchannels(1)
        arquivo.setsampwidth(2)
        arquivo.setframerate(TAXA_DO_GOOGLE)
        arquivo.writeframes(dados)
    return len(dados) / 2 / TAXA_DO_GOOGLE


def falas_validas(dados):
    """As falas do pedido do Claude que valem, [(nome, texto, voz, jeito)]: a voz entre as do Google, o texto curto."""
    falas = []
    for item in (dados or {}).get("falas") or []:
        if not isinstance(item, dict):
            continue
        nome = re.sub(r"[^a-z0-9_-]", "", str(item.get("nome") or "").lower())[:40]
        texto = str(item.get("texto") or "").strip()
        voz = str(item.get("voz") or "")
        if nome and texto and len(texto) <= MAXIMO_DA_FALA and voz in VOZES_DO_GOOGLE:
            falas.append((nome, texto, voz, str(item.get("jeito") or "")[:MAXIMO_DO_JEITO]))
    return falas[:MAXIMO_DE_FALAS]


def _cota(erro):
    texto = str(erro)
    return "cota" if ("429" in texto or "RESOURCE_EXHAUSTED" in texto) else type(erro).__name__


def vozes_para_o_claude(texto_cifrado, valor_chave=None):
    """
    No servidor: abre as falas cifradas do Claude, grava cada uma na voz do Google pela chave grátis (nunca a paga) e
    as guarda num caso do casos_robo, com o vozes.json (o modelo, a voz e os segundos de cada uma). Devolve (gravadas,
    porquê fixo quando nenhuma).
    """
    import json

    from cryptography.fernet import Fernet

    import api_gemini
    import casos_robo
    import registro_privado
    try:
        valor = valor_chave or registro_privado.chave()
        dados = json.loads(Fernet(valor).decrypt(texto_cifrado.strip().encode("ascii")).decode("utf-8"))
    except Exception:
        return 0, "o pedido não abriu"
    falas = falas_validas(dados)
    if not falas:
        return 0, "nenhuma fala válida"
    cliente = api_gemini.cliente_da_gratis()
    if cliente is None:
        return 0, "sem a chave grátis"
    try:
        modelo = modelo_de_voz(cliente)
    except Exception as e:
        return 0, f"a lista dos modelos falhou ({_cota(e)})"
    if not modelo:
        return 0, "a chave grátis não tem modelo de voz"
    pasta = casos_robo.guardar(None, "voz do Google", "amostra", "as falas para a edição do Claude")
    if not pasta:
        return 0, "o caso não foi guardado"
    feitas = {}
    for numero, (nome, texto, voz, jeito) in enumerate(falas):
        if numero:
            time.sleep(ESPERA_ENTRE_AS_FALAS)
        destino = os.path.join(pasta, f"{nome}.wav")
        try:
            try:
                segundos = falar_pelo_google(cliente, modelo, texto, voz, jeito, destino)
            except Exception as e:
                if _cota(e) != "cota":
                    raise
                time.sleep(ESPERA_DA_COTA)
                segundos = falar_pelo_google(cliente, modelo, texto, voz, jeito, destino)
            feitas[nome] = {"voz": voz, "segundos": round(segundos, 2)}
        except Exception as e:
            feitas[nome] = {"voz": voz, "erro": _cota(e)}
    with open(os.path.join(pasta, "vozes.json"), "w", encoding="utf-8") as arquivo:
        json.dump({"modelo": modelo, "falas": feitas}, arquivo, ensure_ascii=False, indent=1)
    gravadas = sum(1 for fala in feitas.values() if "segundos" in fala)
    registro_processos.registrar("shopee_video", PROCESSO_DAS_VOZES, "gravadas" if gravadas else "nenhuma",
                                 f"{gravadas} de {len(falas)} fala(s)", ok=bool(gravadas))
    print(f"Vozes: modelo {modelo}; " + "; ".join(
        f"{fala['voz']} {fala.get('segundos', fala.get('erro'))}" for fala in feitas.values()))
    return gravadas, "" if gravadas else "nenhuma fala gravada"


def cifrar_as_falas(dados, valor_chave):
    """No ambiente do Claude: o pedido das falas cifrado com a chave do registro_privado (a do servidor)."""
    import json

    from cryptography.fernet import Fernet
    return Fernet(valor_chave).encrypt(json.dumps(dados, ensure_ascii=False).encode("utf-8")).decode("ascii")


def main(argumentos):
    if len(argumentos) == 2 and argumentos[0] == "vozes-para-o-claude":
        logging.disable(logging.CRITICAL)
        try:
            gravadas, porque = vozes_para_o_claude(argumentos[1])
        except Exception as e:
            gravadas, porque = 0, f"erro inesperado ({type(e).__name__})"
        finally:
            logging.disable(logging.NOTSET)
        print(f"Vozes: {gravadas} fala(s) gravada(s) nos casos" + (f" ({porque})" if porque else ""))
        return 0 if gravadas else 1
    if len(argumentos) == 2 and argumentos[0] == "cifrar-falas":
        import json

        import registro_privado
        valor = os.environ.get(registro_privado.VARIAVEL_CHAVE, "")
        if not valor:
            print(f"Falta a variável {registro_privado.VARIAVEL_CHAVE} no ambiente do Claude.")
            return 1
        with open(argumentos[1], encoding="utf-8") as arquivo:
            print(cifrar_as_falas(json.load(arquivo), valor.strip().encode("ascii")))
        return 0
    if argumentos == ["instalar"]:
        return instalar()
    if argumentos == ["amostras"]:
        # Os módulos logam nomes e links; aqui o log é público, e o resultado sai pelos prints.
        logging.disable(logging.CRITICAL)
        try:
            return fazer_as_amostras()
        finally:
            logging.disable(logging.NOTSET)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
