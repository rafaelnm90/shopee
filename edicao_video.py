#!/usr/bin/env python3
"""
A edição dos vídeos da Shopee Vídeo como o Rafael faz à mão no LumaFusion: a foto do
anúncio do produto nos primeiros segundos e, no vídeo inteiro, uma miniatura dela no canto
de cima à direita e a seta vermelha pulsando para baixo acima do cartão do produto, embaixo à
esquerda (a montagem fica no videos.com_foto_e_miniatura, com o resto do tratamento de vídeo).

Vale para os vídeos de todas as fontes do robô (FONTES_COM_EDICAO): o Rafael confirmou que
todos os grupos e vídeos dele são autorais. Fica desligada até ele ver um exemplo no
privado e ligar no painel (Shopee Vídeo 🎬 → Robô Automático 🤖 → Edição dos Vídeos ✂️;
chave edicao_ligada de shopee_video). Escolhas do Rafael (25/10/2026, P37 e depois da
P38): DECISOES.md, Shopee Vídeo.

O Editor 2 (editar_2, "com legendas") é esta edição com os textos da tela (no começo, uma frase
de curiosidade ou emoção, e, no fim, uma chamada para o produto: P343 2) no vídeo original, sem
cortar nada nem mudar a velocidade. É o que
vai ao ar (editar_para_postar): o Rafael escolheu o Editor 2 nos rascunhos do robô e no modo
assistente, e o vídeo em que ele não sai vai com o Editor 1 (28/10/2026, P50 e P51). O
exemplo de cada editor (exemplo_editor_1 e exemplo_editor_2) entrega primeiro esse vídeo
original e depois até 2 versões modificadas, diferentes de verdade, cada uma abrindo com um
momento diferente e seguindo dali, cada uma de um tamanho; no Editor 2, remontadas (sem as
partes paradas, com trechos acelerados e uma câmera lenta curta), com outra vantagem na tela
e outra chamada no fim. As versões ficam só no exemplo: nada delas vai ao ar (pedidos de 27 e
28/10/2026: DECISOES.md, Shopee Vídeo).

Usado pelo robô automático (robo_shopee_video, na cópia do vídeo que vai ao rascunho), pelo
modo assistente (assistente_shopee_video, no vídeo que vai ao privado do Rafael) e pelo
painel da Shopee Vídeo (os exemplos).
"""
import concurrent.futures
import contextvars
import functools
import logging
import math
import os
import random
import re
import shutil
import sys
import tempfile
import threading

import assistente_shopee_video as assistente
import caixinha_do_titulo
import cena_da_frase
import db
import postador_shopee_video as ps
import promessas
import registro_processos
import rostos
import texto_do_criador
import tira_do_alto
import videos

logger = logging.getLogger(__name__)

# Todas as fontes do robô, na ordem em que o exemplo procura um vídeo.
FONTES_COM_EDICAO = tuple(assistente.FONTES)
# A foto do produto sozinha antes do vídeo, em segundos: o Giro que o robô põe no começo do vídeo no app
# (robo_shopee_video.por_o_giro) cai entre uns 0,7 e 1,1 s e fica inteiro em cima da foto, e o vídeo do
# criador começa logo depois. Escolha do Rafael (13/11, P221 1): DECISOES.md, Shopee Vídeo.
SEGUNDOS_DA_FOTO = 1.5
# Os rascunhos feitos antes da P221 1 não guardaram o tempo da foto: foram com 2 s, e o Editar ✏️ os refaz assim.
SEGUNDOS_DA_FOTO_SEM_ANOTACAO = 2.0
# A passagem da capa da grade (o 1º quadro, que o app usa na grade) para a do vídeo aberto (P129):
# em vez do pulo de um quadro para o outro, que o app mostra como uma piscada porque segura o 1º
# quadro enquanto o vídeo começa, a da grade fica inteira no 1º quadro e se desfaz na do vídeo
# aberto em PASSAGEM_DA_CAPA segundos. O exemplo do painel (Capa com Chamada) mostra a passagem, e
# PASSAGEM_NOS_VIDEOS a liga nos vídeos que vão ao ar (rascunhos do robô e modo assistente): o Rafael
# viu o exemplo e escolheu as duas capas com a passagem. Escolha do Rafael (07/11, P175 1, e 08/11,
# P178 1): DECISOES.md, Shopee Vídeo.
PASSAGEM_DA_CAPA = 0.3
PASSAGEM_NOS_VIDEOS = True
# Nos rascunhos com produtos a mais, a miniatura troca entre as fotos diferentes dos produtos do
# post, uma volta só, com o vídeo dividido igual entre elas e pelo menos este tanto de segundos
# para cada: as que não cabem ficam de fora. Escolha do Rafael (30/10, P103): DECISOES.md, Shopee Vídeo.
MINIMO_POR_FOTO = 3
# A miniatura e a seta no vídeo de 720x1280, do começo do vídeo até o fim. A miniatura fica no
# alto à direita, fora do ícone da barra de busca do app e longe do canto da tela (pedido do
# Rafael, 01/11, P120: DECISOES.md, Shopee Vídeo): a ponta de cima à direita logo abaixo da barra
# de busca (FIM_DA_BARRA_DE_BUSCA) e um pouco para dentro da borda que o app mostra
# (VISIVEL_NO_APP), o que o tests/test_edicao_video.py confere. O tamanho é o de sempre, 25% da
# largura do vídeo (escolha do Rafael, 02/11, P121: DECISOES.md, Shopee Vídeo).
LARGURA_DA_MINIATURA = 180
# O canto de cima à direita da miniatura fica sempre no mesmo lugar: menor, ela encolhe para
# dentro dele. Escolha do Rafael (29/10, P97): DECISOES.md, Shopee Vídeo.
CANTO_DA_MINIATURA = (657, 150)
CENTRO_DA_MINIATURA = (CANTO_DA_MINIATURA[0] - LARGURA_DA_MINIATURA // 2,
                       CANTO_DA_MINIATURA[1] + LARGURA_DA_MINIATURA // 2)
# O sinal que aponta o cartão do produto: a seta vermelha (escolha do Rafael, 05/12/2026, P365 1, no lugar da
# mãozinha amarela da P231 1). O cartão é desenhado pelo app por cima do vídeo, no tamanho e no lugar de cada
# celular: a mãozinha que tocava a borda de cima dele ficava atrás do cartão em outros celulares (no do Rafael,
# só uma mancha amarela). A seta não encosta no cartão: fica num lugar seguro, acima de onde ele aparece em
# qualquer tela, e pulsa para baixo, apontando para ele, uma volta por segundo, com "TOQUE NO PRODUTO" numa
# caixa vermelha em cima; num vermelho bem chamativo (o pedido do Rafael), com o contorno branco e a sombra
# leve (P127). Ela é sempre vermelha: a cor do painel vale só para a moldura do cartão (que segue desligada,
# P230 1). Entra junto com o cartão (ENTRADA_DA_MAOZINHA) e vai até o fim do vídeo: o arquivo guarda uma
# volta, que se repete (PULSO_DA_SETA). O seta_vermelha.apng sai do .claude/scripts/gerar_seta.py, com
# MARGEM_DA_SETA px transparentes de cada lado para o contorno e a sombra. No código e nas escolhas do painel
# (a chave "setinhas"), ela ficou com o nome das setinhas da P130. DECISOES.md, Shopee Vídeo.
SETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "midia", "seta_vermelha.apng")
MARGEM_DA_SETA = 10
# O pé da seta (com a sombra, no ponto mais baixo da volta) fica uns 80 px do vídeo acima da borda de cima do
# cartão do produto (CARTAO_DO_PRODUTO), e a caixa do texto, à esquerda, dentro do que o app mostra
# (VISIVEL_NO_APP): o cartão maior ou mais alto de outro celular não a cobre. P365 1: DECISOES.md, Shopee Vídeo.
CENTRO_DA_SETA = (150, 761)
# A seta entra junto com o cartão do produto, que o app mostra de 2,3 a 2,6 s depois que o vídeo abre
# (medido nas gravações do Rafael de 16/11): entrando antes, ela apontaria para o nada. Ela aparece aos
# poucos, de transparente a inteira, em SURGIR_DA_MAOZINHA, e a volta dela começa ali, de cima. Escolha do
# Rafael (16/11, P239 1, para a mãozinha; vale para a seta da P365 1): DECISOES.md, Shopee Vídeo.
ENTRADA_DA_MAOZINHA = 2.5           # segundos desde o começo do vídeo (com a foto da abertura)
SURGIR_DA_MAOZINHA = 0.15
# O que se vê da seta no vídeo de 720x1280 (x1, y1, x2, y2: com a caixa, o contorno e a sombra, em todos
# os quadros do arquivo, sem a margem transparente; o tests/test_edicao_video.py confere no arquivo), sem a
# subida do Rótulo de IA: o lugar dela que o que o criador pôs por cima não pode cruzar (P218 1).
CAIXA_DAS_SETINHAS = (69, 691, 234, 831)
# O que o app da Shopee mostra do vídeo de 720x1280 num celular de tela 20:9, medido no
# celular do Rafael (vídeo de 28/10, P71): ele enche a tela e corta uns 47 px de cada lado
# (fica visível de x 47 a 673), a barra de busca do alto vai até y 140 e o cartão do produto
# embaixo começa em y 870. Os textos e a legenda da fala ficam dentro disso (o tests/test_edicao_video.py
# confere); a seta fica acima do cartão, sem encostar nele (P365 1).
VISIVEL_NO_APP = (47, 673)
FIM_DA_BARRA_DE_BUSCA = 140
COMECO_DO_CARTAO_DO_PRODUTO, FIM_DO_CARTAO_DO_PRODUTO = 870, 1100
# A miniatura em cima à esquerda (escolha do painel, P192 1): o canto de cima à esquerda dela no espelho
# do de sempre, na mesma distância da borda que o app mostra e logo abaixo da barra de busca.
CANTO_DA_ESQUERDA = (VISIVEL_NO_APP[0] + VISIVEL_NO_APP[1] - CANTO_DA_MINIATURA[0], CANTO_DA_MINIATURA[1])
# A moldura vermelha (VERMELHO_DO_DESTAQUE, P140 2) em volta do cartão do produto que o app mostra
# embaixo (o cartão é do app, por cima do vídeo; a moldura vai no vídeo, por baixo dele), no lugar
# em que o cartão aparece no celular do Rafael (medido no vídeo dele de 02/11, 12:36, com o nome em
# 2 linhas e uma linha de estrelas ou de desconto), de ESPERA_DA_MOLDURA segundos depois do fim da
# abertura até o fim do vídeo: o cartão do app aparece uns 0,5 s depois da abertura, e a moldura
# vazia ficava solta antes dele (vídeos do Rafael das 00:32 e 00:36 de 03/11, P140 2). O cartão só
# aparece uns segundos depois do começo, pode ser fechado no X e muda de tamanho e de lugar com o
# celular e o nome do produto (02/11, P128): o Rafael liga e desliga a moldura no painel, com a
# seta, e escolhe a cor da moldura (ESCOLHAS_PADRAO, P192 1). DECISOES.md, Shopee Vídeo.
ESPERA_DA_MOLDURA = 1.5                         # depois da abertura, com o cartão do app já na tela
# Com o Rótulo de IA ligado, o app põe embaixo a linha "Identificado como conteúdo gerado por IA",
# e o cartão do produto sobe a altura dela (medido no print do Rafael de 03/11, 07:08: o cartão 40
# px mais alto no vídeo de 720x1280). A moldura, a seta e a legenda da fala sobem junto, para
# ficarem no mesmo lugar em relação ao cartão. Pedido do Rafael (vídeo das 07:10 de 03/11):
# DECISOES.md, Shopee Vídeo.
SUBIDA_COM_O_ROTULO_DE_IA = 40
CARTAO_DO_PRODUTO = (68, 911, 550, 1096)        # x1, y1, x2, y2 no vídeo de 720x1280
FOLGA_DO_CARTAO = 8                             # entre o cartão e a moldura
GROSSURA_DA_MOLDURA_DO_CARTAO = 7               # a da moldura da miniatura
RAIO_DO_CARTAO = 17                             # o arredondado dos cantos do cartão
PULSO_DA_SETA = (0, 25)                         # a volta inteira da seta, em laço
# As legendas da fala: o que as pessoas falam no vídeo, escrito pela IA vendo o vídeo e posto por
# nós na edição (não o Captions do app: assim o Rafael vê a legenda no rascunho antes de aprovar).
# O pé da legenda fica logo acima do cartão do produto que o app mostra (PE_DA_LEGENDA: ela fica nessa
# altura desde a P239 1); ela vai à direita da seta, sem cobri-la, até
# antes da coluna dos ícones do app à direita
# (o perfil, o coração e os comentários, que começam em COLUNA_DOS_ICONES, medido no celular do
# Rafael no vídeo de 02/11, 12:36: pedido dele, a legenda passava por cima dos ícones), sempre na
# mesma altura. O vídeo sem fala (só música ou canto) e o que já tem a fala escrita na tela vão sem
# ela. Escolha do Rafael (01/11, P118): DECISOES.md, Shopee Vídeo. A letra: em CAIXA ALTA, grossa e
# estreitada (ESTREITA_DA_LEGENDA), branca com o contorno preto e a sombra, que a põem à frente do
# vídeo, na maior de LETRA_DA_LEGENDA em que o trecho cabe em LINHAS_DA_LEGENDA linhas. Escolha do
# Rafael (12/11, P214 1): DECISOES.md, Shopee Vídeo.
TAMANHO_DA_SETA = (202, 160)        # o arquivo da seta, com a margem (o tests/test_edicao_video.py confere)
# O lado da seta é o do pedaço com ela, sem a margem do contorno e da sombra.
PE_DA_LEGENDA = 866
ESQUERDA_DA_LEGENDA = CAIXA_DAS_SETINHAS[2] + 11   # à direita da seta, onde sempre esteve
COLUNA_DOS_ICONES = 586
ALTO_DOS_ICONES = 705               # a foto do perfil, no vídeo com o Rótulo de IA (print do Rafael, 25/12/2026)
DIREITA_DA_LEGENDA = COLUNA_DOS_ICONES - 12
LETRA_DA_LEGENDA = (34, 28)         # a maior e a menor
LINHAS_DA_LEGENDA = 2
CONTORNO_DA_LEGENDA = 3
ESTREITA_DA_LEGENDA = 0.85          # a largura das letras
SOMBRA_DA_LEGENDA = (2, 3)          # para a direita e para baixo
COR_DA_SOMBRA = (0, 0, 0, 200)
ENTRE_AS_LINHAS = 1.12              # da base de uma linha à da outra, em tamanhos da letra
# A IA escreve a fala inteira, palavra por palavra, um trecho por frase dita e sem limite de tamanho
# (com um limite, ela resume e pula frases); o trecho que não cabe em LINHAS_DA_LEGENDA linhas é
# dividido aqui, com o tempo repartido pelo tamanho de cada parte. Pedido do Rafael (02/11):
# DECISOES.md, Shopee Vídeo.
# Um trecho mais curto que isto passa rápido demais para ler e sai.
MINIMO_NA_TELA = 0.4
# A legenda da fala some enquanto uma coisa que o criador pôs por cima do vídeo passa pelo lugar dela, como
# as setinhas e a moldura do cartão (tempos_sob_o_criador): no vídeo do quadro do leão (vídeo do Rafael de
# 14/11, 08:15), nos últimos 2 s, a nossa legenda ficou na mesma altura do texto que a criadora escreveu, e as
# letras se misturavam. A parte da legenda fora desse tempo continua; a que sobra mais curta que
# MINIMO_NA_TELA sai. Escolha do Rafael (14/11, P224 1): DECISOES.md, Shopee Vídeo.
PROCESSO_DAS_LEGENDAS = "edição do vídeo: legendas da fala"
# Uns minutos bastam para um vídeo curto; depois disso a edição desiste (e o vídeo fica para depois).
ESPERA_MAXIMA = 300
# Quantos vídeos de cada fonte o exemplo tenta até achar um com a foto do anúncio na API:
# a fonte do robô pode ter só vídeos de Ver Produtos na frente, e as outras também contam.
VIDEOS_POR_FONTE = 6
# Os vídeos já mostrados no exemplo (os ids da fonte, em "ids"): cada toque mostra um vídeo
# novo; sem vídeo novo com foto, recomeça pelos já mostrados. Em "sem_foto", os que não têm a
# foto do anúncio (os de Ver Produtos e os sem oferta), para não gastar tempo com eles de
# novo. Pedido do Rafael (25/10): DECISOES.md, Shopee Vídeo.
CHAVE_EXEMPLOS = "edicao_exemplos_mostrados"
EXEMPLOS_LEMBRADOS = 100
SEM_FOTO_LEMBRADOS = 300


# A música de fundo do vídeo sem som: músicas instrumentais feitas pelo Claude do zero, por síntese
# (.claude/scripts/gerar_musicas.py), sem pedaço de música de ninguém, porque a regra 7 da Shopee pune música de
# terceiros sem licença: as 3 primeiras da P55 (28/10) e as 8 seguintes, cada uma com o clima de outros tipos de
# vídeo, da P242 1 (16/11). Cada vídeo mudo leva a que a IA escolhe para ele (P241 1, CLIMA_DAS_MUSICAS) ou, sem ela,
# a próxima, em rodízio (a vez fica em MUSICA_DA_VEZ, na chave shopee_video), e no exemplo cada versão modificada
# leva outra. Escolhas do Rafael: DECISOES.md, Shopee Vídeo.
MUSICAS = (("animada", "musica_animada.m4a"), ("calma", "musica_calma.m4a"),
           ("divertida", "musica_divertida.m4a"), ("romântica", "musica_romantica.m4a"),
           ("elegante", "musica_elegante.m4a"), ("energia", "musica_energia.m4a"),
           ("tecnologia", "musica_tecnologia.m4a"), ("fofa", "musica_fofa.m4a"),
           ("aconchegante", "musica_aconchegante.m4a"), ("tropical", "musica_tropical.m4a"),
           ("mistério", "musica_misterio.m4a"))
PASTA_DA_MIDIA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "midia")
MUSICA_DA_VEZ = "musica_de_fundo_da_vez"
# A música do vídeo que vai sem o som dele: a IA, que já vê o vídeo para escrever os textos, diz qual das nossas
# combina com ele, pelo clima de cada uma; sem a resposta dela, vai a da vez no rodízio, e o registro conta de onde
# veio cada uma (PROCESSO_DA_MUSICA). Escolha do Rafael (16/11, P241 1): DECISOES.md, Shopee Vídeo.
CLIMA_DAS_MUSICAS = {
    "animada": "pop dançante, para vídeo agitado e alegre: moda jovem, festa, dança, achadinho que anima",
    "calma": "lo-fi tranquilo, para vídeo calmo do dia a dia: organização, rotina, decoração simples, autocuidado",
    "divertida": "ukulele e assobio, para vídeo engraçado ou leve: comédia, bichinho fazendo graça, criança",
    "romântica": "piano e cordas suaves, para vídeo delicado: beleza, maquiagem, skincare, joia, perfume, presente",
    "elegante": "jazz suave com piano elétrico, para vídeo sofisticado: moda, bolsa, relógio, decoração fina",
    "energia": "eletrônica forte, para vídeo de força e movimento: academia, esporte, ferramenta, carro, moto",
    "tecnologia": "sintetizadores modernos, para vídeo de tecnologia: celular, fone, eletrônico, luz de LED, gadget",
    "fofa": "caixinha de música e pizzicato, para vídeo fofo: bebê, criança pequena, brinquedo, filhote, papelaria",
    "aconchegante": "violão dedilhado e piano, para vídeo de casa e cuidado: cozinha, receita, café, cama e banho",
    "tropical": "batida de verão, tambor de aço e marimba, para vídeo de verão: praia, piscina, viagem, moda praia",
    "mistério": "pizzicato e tique-taque, para vídeo de curiosidade: coisa inusitada, antes e depois, truque",
}
PROCESSO_DA_MUSICA = "edição do vídeo: música de fundo"
ESCOLHIDA_PELA_IA, DA_VEZ_NO_RODIZIO = "escolhida pela IA", "a da vez no rodízio"
# O som de cada vídeo editado vai ao volume das nossas músicas de fundo (-16 LUFS, o das redes, P55),
# sem estourar: o que veio baixinho sobe no máximo SUBIDA_MAXIMA_DO_SOM (para não aumentar o chiado), e a
# diferença menor que DIFERENCA_QUE_NAO_SE_OUVE fica como veio. O registro anota quanto cada um subiu ou
# desceu (PROCESSO_DO_VOLUME). Escolha do Rafael (13/11, P222 1): DECISOES.md, Shopee Vídeo.
VOLUME_DAS_MUSICAS = -16.0
SUBIDA_MAXIMA_DO_SOM = 10.0
DIFERENCA_QUE_NAO_SE_OUVE = 1.0
PROCESSO_DO_VOLUME = "edição do vídeo: volume do som"
# O vídeo em que ninguém fala e cujo som, mesmo com a subida máxima, fica mais de FICA_BAIXO_DEMAIS dB abaixo das
# nossas músicas também ganha a música de fundo da vez no lugar do som, como o mudo (P55): o vídeo de IA que vem só
# com o barulho da cena, em -37,5 LUFS, passava quase mudo no feed. O vídeo com fala nunca perde o som, nem o que
# não dá para ouvir. O registro conta cada um (PROCESSO_DO_BAIXINHO). Escolha do Rafael (16/11, P237 1):
# DECISOES.md, Shopee Vídeo.
FICA_BAIXO_DEMAIS = 6.0
PROCESSO_DO_BAIXINHO = "edição do vídeo: som baixo demais"
TROCADO_PELA_MUSICA, FICOU_O_SOM = "trocado pela música de fundo", "ficou o som"
SEM_FALA_NO_SOM, COM_FALA_NO_SOM, SEM_OUVIR_A_FALA = "sem fala", "com fala", "sem o reconhecimento de voz"


def ligada():
    return bool((db.ler_config("shopee_video", {}) or {}).get("edicao_ligada"))


def musicas_de_fundo(video, quantas=1, ouviu_fala=False, anotar=None, escolhida=None, forcar=False):
    """
    A música (nome, caminho) de cada um dos `quantas` vídeos que saem deste (o original e as
    versões): a 1ª é a que a IA escolheu para o vídeo (escolhida, um nome de MUSICAS, P241 1) ou, sem ela, a da
    vez, que anda uma casa, e as das versões vêm na ordem depois dela; [None] * quantas quando o vídeo tem som. O
    de som baixo demais em que ninguém fala também ganha a música (fala_no_som_baixinho, P237 1; ouviu_fala: a IA
    ouviu alguém falar nele). anotar (dict), quando vem, recebe em "baixinho" o porquê e o som medido do
    som baixo demais, com ou sem a música, e em "musica" a do vídeo e se foi a IA que a escolheu. forcar: a música
    vai mesmo com o som do vídeo (o vídeo de IA de unboxing, sem fala, P256 2).
    """
    if not forcar and not videos.mudo(video):
        fala, medido = fala_no_som_baixinho(video, ouviu_fala)
        if fala and anotar is not None:
            anotar["baixinho"] = {"fala": fala, "medido": round(medido, 1)}
        if fala != SEM_FALA_NO_SOM:
            return [None] * quantas

    def andar(dados):
        vez = int(dados.get(MUSICA_DA_VEZ) or 0) % len(MUSICAS)
        dados[MUSICA_DA_VEZ] = (vez + 1) % len(MUSICAS)
        return vez

    nomes = [nome for nome, _ in MUSICAS]
    pela_ia = escolhida in nomes
    vez = nomes.index(escolhida) if pela_ia else (db.atualizar_config("shopee_video", andar) or 0)
    escolhidas = [MUSICAS[(vez + n) % len(MUSICAS)] for n in range(quantas)]
    if anotar is not None:
        anotar["musica"] = {"nome": escolhidas[0][0], "pela_ia": pela_ia}
    return [(nome, os.path.join(PASTA_DA_MIDIA, arquivo)) for nome, arquivo in escolhidas]


def _caminho(musica):
    return musica[1] if musica else None


def ganho_do_som(medido):
    """
    Quantos dB o som do vídeo (medido em LUFS: videos.volume_do_som) sobe ou desce para chegar ao
    VOLUME_DAS_MUSICAS, subindo no máximo SUBIDA_MAXIMA_DO_SOM; 0 sem a medida ou quando a diferença não se
    ouve (P222 1).
    """
    if medido is None:
        return 0.0
    ganho = VOLUME_DAS_MUSICAS - medido
    if abs(ganho) < DIFERENCA_QUE_NAO_SE_OUVE:
        return 0.0
    return round(min(ganho, SUBIDA_MAXIMA_DO_SOM), 1)


def baixinho_demais(medido):
    """O som (LUFS) que, mesmo com a subida máxima, fica mais de FICA_BAIXO_DEMAIS dB abaixo das músicas (P237 1)."""
    return medido is not None and medido + SUBIDA_MAXIMA_DO_SOM < VOLUME_DAS_MUSICAS - FICA_BAIXO_DEMAIS


def fala_no_som_baixinho(video, ouviu_fala=False):
    """
    (porquê, medido): o som do vídeo em LUFS (videos.volume_do_som) e, quando ele é baixo demais
    (baixinho_demais), se alguém fala no vídeo: SEM_FALA_NO_SOM (a IA não ouviu fala, ouviu_fala, e o
    reconhecimento de voz não achou nenhuma palavra: o vídeo ganha a música, P237 1), COM_FALA_NO_SOM ou
    SEM_OUVIR_A_FALA (o reconhecimento de voz não ouviu o vídeo); nesses dois, fica o som. "" no som que não
    é baixo demais, sem perguntar ao reconhecimento de voz.
    """
    medido = videos.volume_do_som(video)
    if not baixinho_demais(medido):
        return "", medido
    if ouviu_fala:
        return COM_FALA_NO_SOM, medido
    palavras = videos.palavras_faladas(video)
    if palavras is None:
        return SEM_OUVIR_A_FALA, medido
    return (COM_FALA_NO_SOM if palavras else SEM_FALA_NO_SOM), medido


def _registrar_o_baixinho(baixinho):
    """O registro do som baixo demais do vídeo que vai ao ar (baixinho: o que musicas_de_fundo anota, P237 1)."""
    if not baixinho:
        return
    trocado = baixinho.get("fala") == SEM_FALA_NO_SOM
    registro_processos.registrar("shopee_video", PROCESSO_DO_BAIXINHO, TROCADO_PELA_MUSICA if trocado else FICOU_O_SOM,
                                 f"{baixinho.get('fala')}; o som estava em {baixinho.get('medido', 0.0):.1f} LUFS",
                                 ok=None)


def _registrar_a_musica(musica):
    """O registro da música do vídeo que vai ao ar sem o som dele (musica: o que musicas_de_fundo anota, P241 1)."""
    if musica:
        registro_processos.registrar("shopee_video", PROCESSO_DA_MUSICA,
                                     ESCOLHIDA_PELA_IA if musica.get("pela_ia") else DA_VEZ_NO_RODIZIO,
                                     musica.get("nome", ""), ok=None)


def _registrar_o_volume(volume):
    """O registro de quanto o som do vídeo subiu ou desceu (volume: o "volume" que editar anota, P222 1)."""
    if not volume:
        return
    ganho = volume.get("ganho") or 0.0
    resultado = "subiu" if ganho > 0 else "desceu" if ganho < 0 else "ficou como veio"
    limite = " (no limite da subida)" if ganho >= SUBIDA_MAXIMA_DO_SOM else ""
    registro_processos.registrar("shopee_video", PROCESSO_DO_VOLUME, resultado,
                                 f"{ganho:+.1f} dB{limite}; o som estava em {volume.get('medido', 0.0):.1f} LUFS",
                                 ok=None)


def vale_para(fonte):
    """A edição entra no vídeo desta fonte agora? Ligada, em qualquer fonte do robô."""
    return fonte in FONTES_COM_EDICAO and ligada()


# A capa da bebida alcoólica: a tela de 720x1280 que abre o vídeo (o app usa o primeiro
# quadro como capa) com a foto do anúncio em cima e, logo embaixo, os três avisos da Shopee
# em letras brancas, no fundo preto da foto do começo (onde o número de visualizações da
# grade se lê, P72). Fica no meio da tela, longe das bordas que a grade da Shopee corta na
# miniatura. Escolhas do Rafael (26/10, P43; 29/10, P72): DECISOES.md, Shopee Vídeo.
# Os lugares e os tamanhos daqui são todos os da tela de 720x1280, a TELA; o desenho sai no tamanho do arquivo, 1080x1920
# (videos.px): a escolha do Rafael de 24/12/2026, P464 3: DECISOES.md, Shopee Vídeo.
TELA = (720, 1280)
AREA_DA_FOTO = (60, 740)        # de cima a baixo, em y
AREA_DOS_AVISOS = (790, 1090)
MARGEM_DOS_AVISOS = 40
MAIOR_LETRA = 44


def capa_com_avisos(foto):
    """A capa da bebida alcoólica (PNG, bytes) com a foto do anúncio (bytes); None se a foto não abre."""
    import io

    import matplotlib
    from PIL import Image, ImageDraw, ImageFont
    try:
        imagem = Image.open(io.BytesIO(foto)).convert("RGB")
    except Exception:
        return None
    largura = videos.TELA_DO_ARQUIVO[0]
    capa = Image.new("RGB", videos.TELA_DO_ARQUIVO, "black")
    topo, base = (videos.px(y) for y in AREA_DA_FOTO)
    escala = min(largura / imagem.width, (base - topo) / imagem.height)
    imagem = imagem.resize((max(1, round(imagem.width * escala)), max(1, round(imagem.height * escala))))
    capa.paste(imagem, ((largura - imagem.width) // 2, topo + (base - topo - imagem.height) // 2))

    desenho = ImageDraw.Draw(capa)
    fonte_ttf = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf")
    cima, baixo = (videos.px(y) for y in AREA_DOS_AVISOS)
    # A maior letra em que o aviso mais comprido cabe na largura, com a margem.
    for tamanho in range(MAIOR_LETRA, 12, -2):
        fonte = ImageFont.truetype(fonte_ttf, videos.px(tamanho))
        if max(desenho.textlength(aviso, font=fonte) for aviso in assistente.AVISOS_DE_ALCOOL) \
                <= largura - 2 * videos.px(MARGEM_DOS_AVISOS):
            break
    passo = (baixo - cima) / len(assistente.AVISOS_DE_ALCOOL)
    for i, aviso in enumerate(assistente.AVISOS_DE_ALCOOL):
        desenho.text((largura / 2, cima + passo * (i + 0.5)), aviso, font=fonte, fill="white", anchor="mm")
    saida = io.BytesIO()
    capa.save(saida, format="PNG")
    return saida.getvalue()


# A capa com chamada: a foto do anúncio do mesmo tamanho da capa sem texto (a foto quadrada
# ocupa a largura toda, no meio da tela, como no FILTRO_DA_EDICAO do começo do vídeo) e, por cima do
# pé da foto, uma faixa com a frase da capa (no laranja da Shopee com letras brancas, ou na cor do
# produto, P159 2; a frase curta que a IA escreve para ela, P106; sem marca, sem preço e sem
# promoção, regras 9, 13 e 14).
# Tudo dentro do que a grade do perfil mostra da capa (o corte do meio, medido no print do
# Rafael de 29/10: de y 196 a 1116 da tela de 720x1280; na largura, a grade mostra o quadro em
# 3:4, os 690 px do meio, de x 15 a 705, e o que fica na borda da tela some: vídeo do Rafael de
# 02/11, 12:36; no Motorola do Rafael, a grade mostra mais, GRADE_NO_CELULAR), sem misturar com o
# que a grade põe por cima: o número de visualizações, embaixo à esquerda (NUMERO_DA_GRADE), fica
# em cima da foto, como nos outros posts, longe da frase, que vai na faixa de cima (P188 2), com só o
# fio fino embaixo (P196 1), e a sacolinha da Shopee, em cima à direita (SACOLINHA_DA_GRADE), fica na
# faixa de cima, à direita da frase; o selo "Fixado" dos vídeos fixados no perfil, em cima à
# esquerda (FIXADO_DA_GRADE, medido no Motorola em 29/10), cobre o começo da frase, só nos fixados
# (P188 2). Começa desligada (chave capa_com_chamada de shopee_video): ele vê o exemplo no privado e
# liga no painel. A bebida alcoólica fica com a capa dos avisos. Escolhas do Rafael (29/10, P76;
# 30/10, P107): DECISOES.md, Shopee Vídeo.
CHAVE_DA_CAPA = "capa_com_chamada"
VISIVEL_NA_GRADE = (196, 1116)                  # de cima a baixo, em y
LARGURA_NA_GRADE = (VISIVEL_NA_GRADE[1] - VISIVEL_NA_GRADE[0]) * 3 // 4
LADOS_NA_GRADE = ((TELA[0] - LARGURA_NA_GRADE) // 2, (TELA[0] + LARGURA_NA_GRADE) // 2)   # em x
NUMERO_DA_GRADE = (52, 1005, 228, 1055)         # x1, y1, x2, y2
SACOLINHA_DA_GRADE = (587, 210, 667, 278)
FIXADO_DA_GRADE = (36, 200, 252, 305)
FOTO_DA_CAPA = (0, 280, 720, 1000)              # entre a sacolinha e o número: a foto quadrada, 720x720
LARANJA_DA_SHOPEE = (238, 77, 45)
# O vermelho do destaque: a caixa da última mensagem (a chamada para o produto), a moldura do cartão
# do produto, para chamar mais a atenção que o laranja, que se mistura nos vídeos
# de tons quentes. A miniatura e a capa ficam na cor do produto (CORES_DO_PRODUTO), ou no laranja da
# Shopee. Escolha do Rafael (03/11, P140 2): DECISOES.md, Shopee Vídeo.
VERMELHO_DO_DESTAQUE = (214, 24, 38)
# A cor de cada vídeo: a cor principal do produto, que a IA diz junto com os textos da tela, no
# lugar do laranja do fio e da faixa da capa e da moldura da miniatura, e do preto da caixa do nome
# e da vantagem, com a letra branca ou preta, a de mais contraste (CONTRASTE_DA_LETRA_BRANCA: com o
# laranja da Shopee, a branca de sempre). A moldura do cartão e a chamada final continuam no
# vermelho do destaque, e a seta, no vermelho dela. No produto de várias cores, a principal é a que mais aparece
# nele (P179 1). O produto vermelho (para a chamada final continuar se destacando) e o vídeo sem a
# cor da IA ficam com as cores de sempre, como o "colorido", que a IA não deve mais dizer. Cada
# nome tem um tom fixo, para o vídeo não sair com um tom estranho; o preto é um cinza bem escuro, para a
# faixa aparecer no preto. São 35 tons, do claro ao escuro de cada cor (o rosa-bebê, o
# rosa e o pink; o cinza-claro, o cinza e o grafite), e a IA diz o mais parecido com o do produto (P304 1);
# os nomes de antes continuam com o tom de antes, como o rascunho os guarda (nome_da_cor). Escolhas do
# Rafael (06/11, P159 2; 08/11, P179 1; 26/11, P304 1): DECISOES.md, Shopee Vídeo.
CORES_DO_PRODUTO = {
    "preto": (45, 45, 45), "grafite": (66, 68, 72), "cinza": (120, 120, 120), "prata": (180, 184, 190),
    "cinza-claro": (205, 206, 209), "branco": (245, 245, 245), "creme": (240, 228, 200), "bege": (220, 195, 155),
    "azul-marinho": (25, 45, 105), "azul-petróleo": (20, 85, 100), "azul": (30, 90, 210),
    "azul-claro": (80, 170, 235), "azul-bebê": (160, 200, 235), "turquesa": (20, 170, 190),
    "verde-água": (70, 195, 175), "verde-escuro": (25, 95, 55), "verde": (35, 150, 75),
    "verde-claro": (130, 205, 95), "verde-oliva": (105, 125, 50), "amarelo": (250, 205, 35),
    "amarelo-claro": (250, 228, 135), "mostarda": (190, 140, 20), "dourado": (205, 165, 65),
    "laranja": LARANJA_DA_SHOPEE, "pêssego": (250, 175, 125), "salmão": (242, 128, 112),
    "rosa-bebê": (244, 167, 198), "rosa": (230, 90, 150), "pink": (222, 36, 128), "vinho": (128, 24, 52),
    "lilás": (185, 145, 225), "roxo": (125, 65, 175), "caramelo": (180, 110, 50), "marrom": (115, 75, 45),
    "marrom-escuro": (85, 52, 30),
}
CORES_DE_SEMPRE = ("vermelho", "colorido")
CONTRASTE_DA_LETRA_BRANCA = 3.0
LETRA_BRANCA, LETRA_PRETA = (255, 255, 255), (0, 0, 0)
ALFA_DA_CAIXA_DA_COR = 230
PROCESSO_DA_COR = "edição do vídeo: cor do produto"
COM_AS_CORES_DE_SEMPRE = "as cores de sempre"
# A faixa e o fio nunca ficam na cor do fundo da foto: na cor dele (o produto branco numa foto de
# fundo branco), a faixa da frase some na foto (print do Rafael de 07/11, 04:15). Aí o fio e a faixa
# das duas capas vão na 2ª cor que mais se destaca no produto, que a IA diz junto com a principal
# ("cor_2"; no vermelho, o laranja da Shopee, como na P159 2; P173); sem ela, ou com ela sumindo
# também, num tom mais escuro da cor que some (no branco, um cinza-claro) e, no fundo escuro (a cor
# que some é escura: a letra branca contrasta com ela), num mais claro, com a letra que contrasta
# (P174 3), cada tom mais longe dela até não sumir (tons_da_cor). A caixa do nome e da vantagem e a
# moldura da miniatura continuam na cor do produto. Some: PARTE_QUE_SOME ou mais da tira do pé ou da
# do alto da foto (BEIRADA_DA_FOTO da altura dela, como ela fica na capa da grade: o alto encosta na
# faixa de cima, e o pé, na de baixo) a até TOLERANCIA_DO_FUNDO da cor (a soma das diferenças das três cores).
# Escolhas do Rafael (07/11, P173 e P174 3): DECISOES.md, Shopee Vídeo.
TOLERANCIA_DO_FUNDO = 60
PARTE_QUE_SOME = 0.25
BEIRADA_DA_FOTO = 0.03
# Quanto fica da cor em cada tom: o mais escuro é a cor vezes o número; o mais claro anda até o
# branco o que falta do número (0,72: 28% do caminho).
TONS_DA_COR = (0.72, 0.5, 0.3)
# Com todos os tons sumindo também (a beirada da foto com todos eles), o laranja e o grafite do preto.
NO_LUGAR_DA_QUE_SOME = (LARANJA_DA_SHOPEE, CORES_DO_PRODUTO["preto"])
PROCESSO_DA_FAIXA_QUE_SOME = "edição do vídeo: faixa que some na foto"
A_2A_COR, SEM_A_2A_COR, A_2A_COR_SOME_TAMBEM = "a 2ª cor do produto", "sem a 2ª cor", "a 2ª cor some também"
TOM_MAIS_ESCURO, TOM_MAIS_CLARO = "um tom mais escuro", "um tom mais claro"
# No produto branco, cinza ou preto (SEM_COR), a faixa na cor dele saía cinza, e a capa se apagava na grade: o fio e a
# faixa das duas capas vão na cor viva que mais aparece na foto do anúncio (cor_viva). Um ponto da foto tem cor viva com
# esta saturação e este brilho (PONTO_COM_COR), e a foto, com PARTE_COM_COR deles ou mais, fora a pele, que pesa só
# PESO_DA_PELE: a pele de quem mostra o produto não é a cor dele. O tom é o da própria foto, com pelo menos esta
# saturação e este brilho (TOM_VIVO), porque a média dos pontos sai apagada. Na foto sem cor viva, vai a 2ª cor do
# produto, quando ela tem cor, ou o laranja da Shopee, como no vídeo sem a cor da IA. A moldura da miniatura continua na
# cor do produto. Escolha do Rafael (24/12, P465 1): DECISOES.md, Shopee Vídeo.
SEM_COR = ("preto", "grafite", "cinza", "prata", "cinza-claro", "branco")
PONTO_COM_COR, TOM_VIVO = (0.42, 0.35), (0.62, 0.66)
PARTE_COM_COR, PESO_DA_PELE = 0.02, 0.25
PROCESSO_DA_CAPA_PELA_FOTO = "edição do vídeo: capa na cor da foto"
A_COR_VIVA, O_LARANJA = "a cor viva da foto", "o laranja da Shopee"
# Na foto só com cores claras (a lingerie lilás), cor_viva procura de novo com esta saturação, a partir de PARTE_PALIDA da
# foto. E a cor que a IA disse só vai na capa quando ela aparece na foto do anúncio: a IA olha o vídeo, e o anúncio às
# vezes mostra o produto de outra cor (a faixa marrom com o chinelo branco e com a caixa vermelha). Aparece: os pontos
# com a matiz dela (até MATIZ_PERTO) são PARTE_DA_COR da foto ou mais e PARTE_ENTRE_AS_CORES dos pontos coloridos ou
# mais; na cor escura (brilho abaixo de COR_ESCURA), só os escuros contam: a pele tem a matiz do marrom. Decisão do Claude
# pela P449 1 (25/12): DECISOES.md, Shopee Vídeo.
PONTO_PALIDO, PARTE_PALIDA = (0.2, 0.35), 0.08
MATIZ_PERTO, PARTE_DA_COR, PARTE_ENTRE_AS_CORES = 20 / 360, 0.03, 0.12
COR_ESCURA, FOLGA_DO_ESCURO = 0.6, 0.15
FORA_DA_FOTO = "{cor}, que não está na foto"
# As palavras antes de uma cor que faz parte do nome ("suco de laranja", "taça de vinho"): a frase da capa fica como veio.
ANTES_DA_COR = ("de", "da", "do", "das", "dos", "com", "e", "em", "cor", "na", "no", "para")


def cor_do_produto(nome):
    """
    O tom (RGB) da cor do produto pelo nome que a IA deu; None com as cores de sempre (vermelho,
    colorido, sem a cor).
    """
    return CORES_DO_PRODUTO.get(" ".join(str(nome or "").lower().split()))


def letra_que_contrasta(cor):
    """
    A letra (RGB) em cima da cor: a branca quando o contraste dela com a cor chega a
    CONTRASTE_DA_LETRA_BRANCA (a conta da luminância do W3C), senão a preta.
    """
    def linear(canal):
        canal /= 255
        return canal / 12.92 if canal <= 0.03928 else ((canal + 0.055) / 1.055) ** 2.4
    luminancia = sum(peso * linear(canal) for peso, canal in zip((0.2126, 0.7152, 0.0722), cor[:3]))
    return LETRA_BRANCA if 1.05 / (luminancia + 0.05) >= CONTRASTE_DA_LETRA_BRANCA else LETRA_PRETA


def caixa_dos_textos(cor=None):
    """O fundo (RGBA) da caixa do nome e da vantagem: na cor do produto, ou o preto de sempre (FUNDO_DOS_TEXTOS)."""
    return tuple(cor[:3]) + (ALFA_DA_CAIXA_DA_COR,) if cor else FUNDO_DOS_TEXTOS


# As escolhas do painel para os vídeos que vão ao ar (Edição dos Vídeos ✂️ → Itens do Vídeo 🧩, na chave
# CHAVE_DAS_ESCOLHAS de shopee_video): a miniatura em cima à direita (a de sempre), em cima à esquerda (os
# textos do alto passam para a direita, e a IA olha o canto da esquerda) ou sem ela; a legenda da fala, a
# seta vermelha (a chave "setinhas", P365 1) e a moldura do cartão, cada uma com ou sem; e a cor da moldura (a
# seta é sempre vermelha, e a caixa da chamada continua no vermelho do destaque; "produto" é a cor do
# produto, e sem ela, o vermelho). Tudo
# começa como era (ESCOLHAS_PADRAO) e vale para os próximos rascunhos do robô e vídeos do modo assistente,
# e nos exemplos dos editores. Escolhas do Rafael (10/11, P191 1 e P192 1): DECISOES.md, Shopee Vídeo.
CHAVE_DAS_ESCOLHAS = "edicao_escolhas"
MINIATURA_A_DIREITA, MINIATURA_A_ESQUERDA, SEM_MINIATURA = "direita", "esquerda", "sem"
LADOS_DA_MINIATURA = (MINIATURA_A_DIREITA, MINIATURA_A_ESQUERDA, SEM_MINIATURA)
DESTAQUE_NA_COR_DO_PRODUTO = "produto"
CORES_DO_DESTAQUE = {"vermelho": VERMELHO_DO_DESTAQUE, "laranja": LARANJA_DA_SHOPEE, "amarelo": (250, 204, 21),
                     "verde": (22, 163, 74), "azul": (37, 99, 235), "branco": (255, 255, 255),
                     DESTAQUE_NA_COR_DO_PRODUTO: None}
ESCOLHAS_PADRAO = {"miniatura": MINIATURA_A_DIREITA, "legenda": True, "setinhas": True, "moldura": True,
                   "cor": "vermelho"}


# Em quantos segundos do corpo do vídeo a miniatura entra, só quando a edição pede (o opcoes.json do Claude): a frase do
# começo de ponta a ponta fica com o alto só para ela, e a miniatura entra quando ela sai.
MINIATURA_EM, MINIATURA_NO_MAXIMO_EM = "miniatura_em", 6.0
# [quanto ela desce, a largura], em px do vídeo de 720x1280, quando a coisa do criador ocupa os dois cantos de cima (miniatura_abaixo).
MINIATURA_ABAIXO = "miniatura_abaixo"
# O vídeo com a caixinha no lugar do título do criador (caixinha_do_titulo): os textos do alto vão dentro dela, e os desta lista, que servem
# em qualquer cena, enchem os vãos. A lista vazia é a do corpo de um estilo, que já traz os textos dele.
NA_CAIXINHA = "na_caixinha"
SEM_A_CAIXINHA = "a caixinha no lugar do título do criador não saiu"
# Só para o estilo, nas escolhas dele: quem espera a conferência do alto nos quadros (_conferir_o_alto_ao_lado) e devolve os lugares de
# cada momento já conferidos.
ALTO_CONFERIDO = "alto_conferido"
# True quando o lugar da seta foi conferido e está livre: ela fica, mesmo com a IA dizendo que o criador pôs algo ali (_conferir_a_seta).
SETA_LIVRE = "seta_livre"


def escolhas_certas(escolhas):
    """As escolhas da edição com o padrão no que falta ou não vale (ESCOLHAS_PADRAO); None é o padrão."""
    certas = dict(ESCOLHAS_PADRAO)
    if not isinstance(escolhas, dict):
        return certas
    if escolhas.get("miniatura") in LADOS_DA_MINIATURA:
        certas["miniatura"] = escolhas["miniatura"]
    for chave in ("legenda", "setinhas", "moldura"):
        if isinstance(escolhas.get(chave), bool):
            certas[chave] = escolhas[chave]
    if escolhas.get("cor") in CORES_DO_DESTAQUE:
        certas["cor"] = escolhas["cor"]
    espera = escolhas.get(MINIATURA_EM)
    if isinstance(espera, (int, float)) and not isinstance(espera, bool) and 0 < espera <= MINIATURA_NO_MAXIMO_EM:
        certas[MINIATURA_EM] = round(float(espera), 2)
    abaixo = escolhas.get(MINIATURA_ABAIXO)
    if (isinstance(abaixo, (list, tuple)) and len(abaixo) == 2 and all(type(medida) is int for medida in abaixo)
            and abaixo[0] > 0 and MENOR_MINIATURA <= abaixo[1] <= LARGURA_DA_MINIATURA):
        certas[MINIATURA_ABAIXO] = list(abaixo)
    if escolhas.get(SETA_LIVRE) is True:
        certas[SETA_LIVRE] = True
    enchem = escolhas.get(NA_CAIXINHA)
    if isinstance(enchem, (list, tuple)) and all(isinstance(frase, str) and frase for frase in enchem):
        certas[NA_CAIXINHA] = list(enchem)
    return certas


def escolhas_do_painel():
    """As escolhas da edição que o Rafael deixou no painel (escolhas_certas)."""
    return escolhas_certas((db.ler_config("shopee_video", {}) or {}).get(CHAVE_DAS_ESCOLHAS))


def cor_do_destaque(escolhas=None, cor=None):
    """
    A cor (RGB) da moldura do cartão pelas escolhas: a do painel ou, com "produto", a do produto (cor; sem
    ela, nas cores de sempre, o vermelho do destaque). A seta é sempre vermelha (P365 1).
    """
    escolhida = CORES_DO_DESTAQUE.get(escolhas_certas(escolhas)["cor"])
    if escolhida is None:
        return tuple(cor[:3]) if cor else VERMELHO_DO_DESTAQUE
    return escolhida


def nome_do_destaque(escolhas=None, cor=None):
    """A cor da moldura, para o registro: "em azul" (a do painel) ou "na cor do produto"."""
    escolhida = escolhas_certas(escolhas)["cor"]
    if escolhida == DESTAQUE_NA_COR_DO_PRODUTO:
        return "na cor do produto" if cor else "em vermelho"
    return f"em {escolhida}"


FOLGA_DA_FAIXA = 9                              # entre as letras e a borda da faixa (em cima e embaixo)
# O app, com o vídeo aberto, corta os lados do quadro (VISIVEL_NO_APP): a frase fica dentro
# do que ele mostra, com esta folga de cada lado, para as pontas não sumirem. Pedido do Rafael
# (vídeo de 31/10, 08:38): DECISOES.md, Shopee Vídeo.
MARGEM_DA_FAIXA = 12
# A moldura da miniatura, de cantos arredondados, no laranja ou na cor do produto (pedidos do
# Rafael, P115, P117, P119 e P159 2: DECISOES.md, Shopee Vídeo). As camadas vão de fora para dentro,
# (cor, grossura em px na foto do tamanho da capa); na miniatura, cada uma tem a metade da grossura
# (ESCALA_NA_MINIATURA), dentro do lugar dela. A foto do começo do vídeo, sem a frase, vai sem
# moldura (P119).
CAMADAS_DA_MOLDURA = ((LARANJA_DA_SHOPEE, 14),)
GROSSURA_DA_MOLDURA = sum(grossura for _cor, grossura in CAMADAS_DA_MOLDURA)
RAIO_DA_FOTO = 34                               # o arredondado dos cantos da foto da miniatura, dentro da moldura
ESCALA_NA_MINIATURA = 0.5
# A capa com a frase, nas duas capas da abertura (a da grade, no 1º quadro do vídeo, e a do vídeo
# aberto, no resto, P129): a faixa de cima, do alto do quadro até PE_DA_FAIXA_DE_CIMA, com a frase
# (só o título), e, logo abaixo dela, a foto do anúncio, sem moldura; a faixa e o fio no laranja ou
# na cor do produto (P159 2). A frase é a mesma nas duas capas e não se mexe ao abrir o vídeo: fica
# no mesmo lugar (lugar_das_letras_na_grade), no meio da tela, antes da sacolinha da grade e dos ícones
# do vídeo aberto, dentro do que o app mostra do vídeo aberto e abaixo da barra de pesquisa dele, na maior
# letra que cabe, até um teto harmônico (LETRAS_NA_GRADE), em duas linhas (ENTRELINHA_NA_GRADE; a
# frase de uma palavra só, numa), um pouco mais estreita (APERTO_DA_LETRA) para caber maior.
# Na capa da grade, a faixa de cima e o fio de baixo vão de uma beirada à outra do quadro, e nada fica
# no preto do fundo: a foto tampa o que a grade do celular mostra (GRADE_NO_CELULAR), da faixa de cima
# até o fio fino de baixo, como o fio do vídeo aberto (a cor vai de PE_DA_FOTO_NA_GRADE ao fim do
# quadro, e a grade mostra só FIO_NA_GRADE dela), e o número de visualizações fica em cima da foto,
# como nos outros posts, longe da frase. A foto quase do formato do lugar (quase quadrado: a quadrada
# perde só uns 1% de cada lado) aumenta sem deformar, perdendo no máximo CORTE_MAXIMO_AO_TAMPAR dela; a
# outra estica só até ESTICAR_ATE na direção em que falta, e o que ainda faltar fica com a própria
# foto desfocada (DESFOQUE_DO_FUNDO) atrás dela, com a foto no meio do desfocado.
# No vídeo aberto, que corta mais dos lados (VISIVEL_NO_APP), a faixa de cima vai de um lado ao outro
# do que o app mostra, e a foto, inteira, fica logo abaixo dela, no maior tamanho que cabe acima do
# cartão do produto que o app põe por cima do vídeo (CARTAO_NO_VIDEO_ABERTO), com o fio (FIO_DA_CAPA)
# logo abaixo do pé dela, e o vão em volta dela na cor, escurecendo até o pé da tela (P303 1). Nas duas
# capas, a foto colada num quadrado branco perde antes as faixas brancas de enchimento
# (sem_faixas_brancas). Pedidos do Rafael (P139 2, P168, P169 1, P171, o print
# de 07/11 às 02:49, P188 2, P189 B, P196 1, P198 1, P206 1, P207 1 e P303 1): DECISOES.md, Shopee Vídeo.
FIO_DA_CAPA = 8
# O que a grade do perfil mostra no Motorola do Rafael (print de 06/11, 21:09): o quadro em 3:4 com
# a largura toda. Com a foto menor que isso, a grade mostra o preto em volta dela (P168).
GRADE_NO_CELULAR = (160, 1120)                  # de cima a baixo, em y, de x 0 a 720
PE_DA_FAIXA_DE_CIMA = 368                       # a faixa de cima das duas capas: a frase em duas linhas grandes
# O fio de baixo da capa da grade (P196 1): a cor vai de PE_DA_FOTO_NA_GRADE ao fim do quadro. A grade do
# Motorola do Rafael corta uns 6 px a mais embaixo que GRADE_NO_CELULAR (print de 14/11, 09:34): com 21, ficam uns
# 15 px da cor à vista, uma vez e meia o fio da P196 1. Escolha do Rafael (14/11, P226 3): DECISOES.md, Shopee Vídeo.
FIO_NA_GRADE = 21
PE_DA_FOTO_NA_GRADE = GRADE_NO_CELULAR[1] - FIO_NA_GRADE   # daqui ao fim do quadro, a cor do fio
CORTE_MAXIMO_AO_TAMPAR = 0.07                   # da foto aumentada; mais que isso, ela estica
ESTICAR_ATE = 0.15                              # da altura ou da largura da foto
DESFOQUE_DO_FUNDO = 24                          # o raio do desfoque da foto atrás, em px
# A faixa branca de enchimento da foto do anúncio: a foto deitada colada num quadrado branco, com uma
# faixa toda branca em cima e outra embaixo, ou a foto em pé, com as faixas dos lados. Antes das capas,
# as faixas saem, e a foto que fica tampa o lugar dela como as outras (P168 e P169 1). A foto de fundo
# branco não tem faixa: o produto fica no meio, com o branco em volta, e a foto não começa numa borda
# reta de um lado ao outro logo depois do branco. Pedidos do Rafael (print de 11/11 às 20:33, P206 1 e
# P207 1): DECISOES.md, Shopee Vídeo.
BRANCO_DA_FAIXA = 240                           # cada uma das três cores a partir disso (o JPEG suja o branco)
LINHA_DA_FAIXA_BRANCA = 0.98                    # da linha: a linha da faixa, quase toda branca
FAIXA_BRANCA_MINIMA = 0.03                      # da altura da foto: cada uma das duas faixas
# No máximo isso de branco nas linhas logo depois da faixa: uma janela clara encostada na borda da foto passa (17% na foto de
# um vestido, em 24/12/2026, que ficou com as faixas dos lados na capa).
BORDA_RETA = 0.30
TIRA_DA_FOTO_NOS_LADOS = 0.05                   # da largura: as tiras dos lados da foto entre as faixas
BRANCO_NOS_LADOS = 0.5                          # no máximo isso de branco nessas tiras
PROCESSO_DAS_FAIXAS_BRANCAS = "edição do vídeo: faixas brancas da foto"
FAIXAS_EM_CIMA_E_EMBAIXO = "tiradas em cima e embaixo"
FAIXAS_DOS_LADOS = "tiradas dos lados"
# A maior e a menor letra da frase: a maior que cabe na faixa, mas não passa de 92, para ficar
# harmônica (com até 120, as duas linhas enchiam a faixa toda). Pedido do Rafael (print de 07/11,
# 02:49): DECISOES.md, Shopee Vídeo.
LETRAS_NA_GRADE = (92, 36)
APERTO_DA_LETRA = 0.8                           # da largura da letra
ENTRELINHA_NA_GRADE = 1.1                       # mais junta, para as duas linhas caberem maiores
# Medidos no vídeo do Rafael de 06/11 (09:56, o Motorola com o vídeo aberto pelo Perfil): o
# cartão "Comprar com cupom" cobre o vídeo de y 920 a 1094, e a barra de pesquisa, até y 140.
CARTAO_NO_VIDEO_ABERTO = 920
TOPO_NO_VIDEO_ABERTO = 140
# No vídeo aberto, a coluna de ícones do app (o perfil, o coração, os comentários) fica do lado
# direito, a partir deste x do quadro (medido no mesmo vídeo): a frase acaba antes dela. Escolha do
# Rafael (06/11, P165 1): DECISOES.md, Shopee Vídeo.
ICONES_NO_VIDEO_ABERTO = 586


def capa_ligada():
    return bool((db.ler_config("shopee_video", {}) or {}).get(CHAVE_DA_CAPA))


# A linha que termina numa palavra de ligação ("Acaba com a / bagunça") vale como uma letra
# PENALIDADE_DA_QUEBRA px menor: a quebra boa ganha, se a letra não ficar muito menor.
PENALIDADE_DA_QUEBRA = 8


def _termina_em_ligacao(linha):
    """Se a linha termina numa palavra de ligação ("Acaba com a / bagunça"): a quebra ruim."""
    return linha.split(" ")[-1].lower().strip(",.-:") in PALAVRAS_DE_LIGACAO


def _medida_das_letras(linhas, fonte):
    """(largura, altura) em px das letras de _letras_apertadas, sem desenhá-las."""
    passo = round(fonte.size * ENTRELINHA_NA_GRADE)
    caixas = [fonte.getbbox(linha, anchor="ma") for linha in linhas]
    largura = max(caixa[2] for caixa in caixas) - min(caixa[0] for caixa in caixas)
    altura = (max(caixa[3] + i * passo for i, caixa in enumerate(caixas)) -
              min(caixa[1] + i * passo for i, caixa in enumerate(caixas)))
    return round(largura * APERTO_DA_LETRA), altura


def _letras_apertadas(linhas, fonte, cor_da_letra):
    """
    As linhas da frase da capa da grade (PIL, RGBA, só o pedaço com as letras, no transparente),
    uma embaixo da outra (ENTRELINHA_NA_GRADE) e centradas, com APERTO_DA_LETRA da largura (P171).
    """
    from PIL import Image, ImageDraw
    passo = round(fonte.size * ENTRELINHA_NA_GRADE)
    largura = max(ImageDraw.Draw(Image.new("L", (1, 1))).textlength(linha, font=fonte) for linha in linhas)
    letras = Image.new("RGBA", (round(largura) + 2 * fonte.size, passo * len(linhas) + 2 * fonte.size), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(letras)
    for i, linha in enumerate(linhas):
        desenho.text((letras.width / 2, fonte.size + i * passo), linha, font=fonte, fill=cor_da_letra, anchor="ma")
    letras = letras.crop(letras.getbbox())
    return letras.resize((max(1, round(letras.width * APERTO_DA_LETRA)), letras.height), Image.LANCZOS)


def _quebra_da_grade(chamada, fonte_ttf, largura, altura):
    """
    (fonte, linhas) da frase da capa da grade: a maior letra de LETRAS_NA_GRADE em que ela cabe no
    retângulo de largura x altura px da faixa (lugar_das_letras_na_grade), numa linha ou em duas, a
    que deixar a letra maior: com a mesma letra, a de duas linhas, que ocupa mais a faixa (a palavra
    só fica numa linha); nas duas, a quebra mais equilibrada, e a que termina a 1ª linha numa palavra
    de ligação vale como uma letra PENALIDADE_DA_QUEBRA px menor. None se não cabe nem na menor letra.
    Pedidos do Rafael (vídeos e prints de 07/11, das 01:04 às 02:49): DECISOES.md, Shopee Vídeo.
    """
    from PIL import ImageFont
    palavras = chamada.split(" ")
    quebras = [[chamada]] + [[" ".join(palavras[:k]), " ".join(palavras[k:])] for k in range(1, len(palavras))]
    maior, menor = LETRAS_NA_GRADE
    fontes = {}
    melhor = None
    for linhas in quebras:
        ligacao = len(linhas) > 1 and _termina_em_ligacao(linhas[0])
        for tamanho in range(maior, menor - 1, -2):
            if tamanho not in fontes:
                fontes[tamanho] = ImageFont.truetype(fonte_ttf, tamanho)
            medida = _medida_das_letras(linhas, fontes[tamanho])
            if medida[0] > largura or medida[1] > altura:
                continue
            # A maior letra desta quebra.
            nota = (tamanho - (PENALIDADE_DA_QUEBRA if ligacao else 0), len(linhas), -medida[0])
            if melhor is None or nota > melhor[0]:
                melhor = (nota, linhas, fontes[tamanho])
            break
    return (melhor[2], melhor[1]) if melhor else None


def _letras_da_grade(chamada, fonte_ttf, cor_da_letra, largura, altura):
    """As letras da frase da capa da grade (_letras_apertadas), no tamanho do arquivo, na letra e nas linhas de _quebra_da_grade."""
    from PIL import ImageFont
    quebra = _quebra_da_grade(chamada, fonte_ttf, largura, altura)
    return _letras_apertadas(quebra[1], ImageFont.truetype(fonte_ttf, videos.px(quebra[0].size)), cor_da_letra) if quebra else None


def com_moldura(imagem, escala=1.0, cor=None):
    """
    A imagem do PIL com a moldura em volta (CAMADAS_DA_MOLDURA, cada grossura vezes a escala; com a
    cor do produto, P159 2, nela): RGBA, maior que ela duas vezes a grossura, com os cantos da foto e
    da moldura arredondados e o transparente fora deles (a miniatura).
    """
    from PIL import Image, ImageDraw
    camadas = [(tuple(cor) if cor else da_camada, max(1, round(grossura * escala)))
               for da_camada, grossura in CAMADAS_DA_MOLDURA]
    total = sum(grossura for _cor, grossura in camadas)
    raio = max(2, round(RAIO_DA_FOTO * escala))
    largura, altura = imagem.size
    saida = Image.new("RGBA", (largura + 2 * total, altura + 2 * total), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(saida)
    fora = total
    for cor, grossura in camadas:
        desenho.rounded_rectangle((total - fora, total - fora, total + largura + fora - 1, total + altura + fora - 1),
                                  raio + fora, fill=cor)
        fora -= grossura
    mascara = Image.new("L", imagem.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, largura - 1, altura - 1), raio, fill=255)
    saida.paste(imagem.convert("RGB"), (total, total), mascara)
    return saida


def _foto_que_cabe(foto, lado, altura=None):
    """
    A foto (bytes) no PIL, em RGB, no maior tamanho que cabe num quadrado de lado px (ou num
    retângulo de lado x altura px), sem esticar; None se não abre.
    """
    import io

    from PIL import Image
    try:
        imagem = Image.open(io.BytesIO(foto or b"")).convert("RGB")
    except Exception:
        return None
    escala = min(lado / imagem.width, (altura or lado) / imagem.height)
    return imagem.resize((max(1, round(imagem.width * escala)), max(1, round(imagem.height * escala))))


def _foto_que_tampa(foto, largura, altura):
    """
    A foto (bytes) no PIL, em RGB, aumentada sem deformar até tampar um retângulo de largura x
    altura px, com o que passa dele cortado por igual dos dois lados (P168); None se não abre ou
    se o corte passa de CORTE_MAXIMO_AO_TAMPAR da foto aumentada (a foto que não é quase quadrada).
    """
    import io

    from PIL import Image, ImageOps
    try:
        imagem = Image.open(io.BytesIO(foto or b"")).convert("RGB")
    except Exception:
        return None
    proporcao = (imagem.width / imagem.height) / (largura / altura)
    if 1 - min(proporcao, 1 / proporcao) > CORTE_MAXIMO_AO_TAMPAR:
        return None
    return ImageOps.fit(imagem, (largura, altura))


def _foto_que_tampa_esticando(foto, largura, altura):
    """
    A foto (bytes) no PIL, em RGB, tampando um retângulo de largura x altura px sem cortar nada
    dela (P169 1): no maior tamanho que cabe, esticada só até ESTICAR_ATE na direção em que falta;
    o que ainda faltar fica com a própria foto desfocada, aumentada até tampar, atrás dela, com a
    foto no meio, na altura e na largura (P206 1). None se não abre.
    """
    import io

    from PIL import Image, ImageFilter, ImageOps
    try:
        imagem = Image.open(io.BytesIO(foto or b"")).convert("RGB")
    except Exception:
        return None
    escala = min(largura / imagem.width, altura / imagem.height)
    tamanho = (max(1, round(min(largura, imagem.width * escala * (1 + ESTICAR_ATE)))),
               max(1, round(min(altura, imagem.height * escala * (1 + ESTICAR_ATE)))))
    esticada = imagem.resize(tamanho, Image.LANCZOS)
    if tamanho == (largura, altura):
        return esticada
    fundo = ImageOps.fit(imagem, (largura, altura)).filter(ImageFilter.GaussianBlur(DESFOQUE_DO_FUNDO * largura / TELA[0]))
    # A foto no meio do desfocado, com ele por igual dos dois lados. Pedido do Rafael (11/11, P206 1):
    # DECISOES.md, Shopee Vídeo.
    fundo.paste(esticada, ((largura - tamanho[0]) // 2, (altura - tamanho[1]) // 2))
    return fundo


def _faixas_brancas(branco):
    """
    (começo, fim) das linhas da foto entre a faixa branca de cima e a de baixo, ou None sem as duas:
    branco é a matriz (numpy, linhas x colunas) de quais pontos são brancos. A faixa são as linhas da
    beirada quase todas brancas (cada uma com FAIXA_BRANCA_MINIMA da altura, pelo menos); a foto começa
    numa borda reta (as linhas logo depois da faixa quase sem branco) e vai de um lado ao outro (as
    tiras dos lados sem muito branco).
    """
    por_linha = branco.mean(axis=1)
    altura, largura = branco.shape
    cima = 0
    while cima < altura and por_linha[cima] >= LINHA_DA_FAIXA_BRANCA:
        cima += 1
    baixo = altura
    while baixo > cima and por_linha[baixo - 1] >= LINHA_DA_FAIXA_BRANCA:
        baixo -= 1
    pula = max(2, round(0.005 * altura))        # a passagem borrada do JPEG entre a faixa e a foto
    if (min(cima, altura - baixo) < FAIXA_BRANCA_MINIMA * altura or baixo - cima < 0.3 * altura
            or baixo - cima <= 2 * (pula + 4)):
        return None
    if max(por_linha[cima + pula:cima + pula + 4].mean(), por_linha[baixo - pula - 4:baixo - pula].mean()) > BORDA_RETA:
        return None
    meio = branco[cima + pula:baixo - pula]
    tira = max(1, round(TIRA_DA_FOTO_NOS_LADOS * largura))
    if max(meio[:, :tira].mean(), meio[:, -tira:].mean()) > BRANCO_NOS_LADOS:
        return None
    return cima, baixo


def faixas_brancas(foto):
    """
    Onde a foto do anúncio (bytes) tem as faixas brancas de enchimento, com a caixa (esquerda, cima,
    direita, baixo) da foto sem elas: (FAIXAS_EM_CIMA_E_EMBAIXO, caixa) na foto deitada colada num
    quadrado branco, (FAIXAS_DOS_LADOS, caixa) na foto em pé (P207 1); None sem as faixas (a foto de
    fundo branco também) ou com a foto que não abre.
    """
    import io

    import numpy
    from PIL import Image
    try:
        imagem = Image.open(io.BytesIO(foto or b"")).convert("RGB")
    except Exception:
        return None
    branco = (numpy.asarray(imagem) >= BRANCO_DA_FAIXA).all(axis=2)
    linhas = _faixas_brancas(branco)
    if linhas:
        return FAIXAS_EM_CIMA_E_EMBAIXO, (0, linhas[0], imagem.width, linhas[1])
    colunas = _faixas_brancas(branco.T)
    if colunas:
        return FAIXAS_DOS_LADOS, (colunas[0], 0, colunas[1], imagem.height)
    return None


def sem_faixas_brancas(foto):
    """A foto do anúncio (bytes) sem as faixas brancas de enchimento (faixas_brancas), em PNG; sem elas, a foto como veio."""
    import io

    from PIL import Image
    achadas = faixas_brancas(foto)
    if not achadas:
        return foto
    saida = io.BytesIO()
    Image.open(io.BytesIO(foto)).convert("RGB").crop(achadas[1]).save(saida, "PNG")
    return saida.getvalue()


def miniatura_com_moldura(foto, largura=LARGURA_DA_MINIATURA, cor=None):
    """
    A foto (bytes) da miniatura com a moldura (ESCALA_NA_MINIATURA da grossura da foto do
    começo; na cor do produto, quando vem, P159 2), num quadrado de largura px (os do arquivo: videos.px) com o fundo
    transparente (PNG, bytes): a moldura fica dentro do lugar de sempre da miniatura. None com a
    foto que não abre.
    """
    from PIL import Image
    escala = videos.ESCALA * ESCALA_NA_MINIATURA * largura / LARGURA_DA_MINIATURA
    largura = videos.px(largura)
    total = sum(max(1, round(grossura * escala)) for _cor, grossura in CAMADAS_DA_MOLDURA)
    imagem = _foto_que_cabe(foto, max(1, largura - 2 * total))
    if not imagem:
        return None
    emoldurada = com_moldura(imagem, escala, cor)
    quadro = Image.new("RGBA", (largura, largura), (0, 0, 0, 0))
    quadro.paste(emoldurada, ((largura - emoldurada.width) // 2, (largura - emoldurada.height) // 2), emoldurada)
    return _png(quadro)


def _png(imagem):
    import io
    saida = io.BytesIO()
    imagem.save(saida, format="PNG")
    return saida.getvalue()


@functools.lru_cache(maxsize=8)
def moldura_do_cartao(rotulo_de_ia=False, cor=None):
    """
    A moldura em volta do cartão do produto (PNG, bytes, do tamanho do arquivo, transparente fora dela), no vermelho do
    destaque ou na cor (RGB) escolhida no painel (cor_do_destaque, P192 1). Com rotulo_de_ia=True,
    SUBIDA_COM_O_ROTULO_DE_IA mais alta, como o cartão do app. Os cantos são arredondados como os do
    cartão, desenhados 4 vezes maiores e reduzidos, para a borda não ficar serrilhada.
    """
    from PIL import Image, ImageDraw
    x1, y1, x2, y2 = CARTAO_DO_PRODUTO
    subida = SUBIDA_COM_O_ROTULO_DE_IA if rotulo_de_ia else 0
    y1, y2 = y1 - subida, y2 - subida
    fora = FOLGA_DO_CARTAO + GROSSURA_DA_MOLDURA_DO_CARTAO
    caixa = tuple(videos.px(medida) for medida in (x1 - fora, y1 - fora, x2 + fora, y2 + fora))
    vezes = 4 * videos.ESCALA
    largura, altura = (caixa[2] - caixa[0]) * 4, (caixa[3] - caixa[1]) * 4
    mascara = Image.new("L", (largura, altura), 0)
    desenho = ImageDraw.Draw(mascara)
    desenho.rounded_rectangle((0, 0, largura - 1, altura - 1), (RAIO_DO_CARTAO + fora) * vezes, fill=255)
    dentro = GROSSURA_DA_MOLDURA_DO_CARTAO * vezes
    desenho.rounded_rectangle((dentro, dentro, largura - 1 - dentro, altura - 1 - dentro),
                              (RAIO_DO_CARTAO + FOLGA_DO_CARTAO) * vezes, fill=0)
    anel = Image.new("RGBA", (caixa[2] - caixa[0], caixa[3] - caixa[1]), tuple(cor or VERMELHO_DO_DESTAQUE)[:3] + (255,))
    anel.putalpha(mascara.resize(anel.size, Image.LANCZOS))
    tela = Image.new("RGBA", videos.TELA_DO_ARQUIVO, (0, 0, 0, 0))
    tela.paste(anel, caixa[:2])
    return _png(tela)


def foto_em_tela_cheia(foto):
    """
    A abertura do vídeo sem capa (PNG, bytes, do tamanho do arquivo): a foto do anúncio (bytes) no maior
    tamanho que cabe na tela, no meio, no fundo preto, sem moldura, como o FILTRO_DA_EDICAO do
    videos.py faz com a foto (escolha do Rafael, P119). Ela vai montada à parte porque o ffmpeg
    recebe a foto da miniatura já com a moldura (P115). None com a foto que não abre.
    """
    import io

    from PIL import Image
    try:
        imagem = Image.open(io.BytesIO(foto or b"")).convert("RGB")
    except Exception:
        return None
    largura, altura = videos.TELA_DO_ARQUIVO
    escala = min(largura / imagem.width, altura / imagem.height)
    imagem = imagem.resize((max(1, round(imagem.width * escala)), max(1, round(imagem.height * escala))))
    tela = Image.new("RGB", videos.TELA_DO_ARQUIVO, "black")
    tela.paste(imagem, ((largura - imagem.width) // 2, (altura - imagem.height) // 2))
    return _png(tela)


def lados_da_capa(no_video=False):
    """De onde a onde (em x) vão o fio e a faixa da capa com a frase: o vídeo todo na da grade, o que o app mostra no vídeo aberto."""
    return VISIVEL_NO_APP if no_video else (0, TELA[0])


def lugar_da_foto(no_video=False):
    """
    (esquerda, cima, direita, baixo) do lugar da foto na capa com a frase, logo abaixo da faixa de
    cima (P188 2): na da grade, de uma beirada à outra do quadro até o fio fino de baixo (P196 1), e a
    foto tampa tudo (P168 e P169 1); no vídeo aberto (P129), de um lado ao outro do que o app mostra
    até o fio, acima do cartão do produto, e a foto entra inteira (P160 2 e P189 B).
    """
    if no_video:
        return (VISIVEL_NO_APP[0], PE_DA_FAIXA_DE_CIMA, VISIVEL_NO_APP[1],
                CARTAO_NO_VIDEO_ABERTO - MARGEM_DA_FAIXA - FIO_DA_CAPA)
    return 0, PE_DA_FAIXA_DE_CIMA, TELA[0], PE_DA_FOTO_NA_GRADE


def _foto_da_grade(foto):
    """
    A foto (bytes) como ela fica na capa da grade (sem as faixas brancas de enchimento, P206 1 e P207 1;
    lugar_da_foto: P168 e P169 1), no PIL, em RGB; None se não abre.
    """
    x1, cima, x2, baixo = lugar_da_foto()
    largura, altura = x2 - x1, baixo - cima
    foto = sem_faixas_brancas(foto)
    return _foto_que_tampa(foto, largura, altura) or _foto_que_tampa_esticando(foto, largura, altura)


def _some_na_foto(imagem, cor):
    """
    True quando PARTE_QUE_SOME ou mais da tira do pé ou da do alto da imagem (PIL, RGB; BEIRADA_DA_FOTO
    da altura dela) fica a até TOLERANCIA_DO_FUNDO da cor.
    """
    import numpy
    altura = max(1, round(imagem.height * BEIRADA_DA_FOTO))
    for cima in (imagem.height - altura, 0):
        tira = numpy.asarray(imagem.crop((0, cima, imagem.width, cima + altura)), dtype=numpy.int16)
        iguais = numpy.abs(tira - numpy.array(cor[:3], dtype=numpy.int16)).sum(axis=2) <= TOLERANCIA_DO_FUNDO
        if float(iguais.mean()) >= PARTE_QUE_SOME:
            return True
    return False


def cor_da_segunda(nome):
    """
    O tom (RGB) da 2ª cor do produto pelo nome que a IA deu (P173): o vermelho vai no laranja da
    Shopee, como na P159 2; None sem ela.
    """
    nome = " ".join(str(nome or "").lower().split())
    return cor_do_produto(nome) or (LARANJA_DA_SHOPEE if nome in CORES_DE_SEMPRE else None)


def tons_da_cor(cor):
    """
    Os tons da cor (RGB) para o fio e a faixa no lugar dela (P174 3), na ordem de tentar: os mais
    escuros (TONS_DA_COR) e depois os mais claros; na cor escura (a letra branca contrasta com ela,
    como o fundo escuro em que ela some), os mais claros primeiro.
    """
    cor = tuple(cor[:3])
    escuros = [tuple(round(canal * parte) for canal in cor) for parte in TONS_DA_COR]
    claros = [tuple(round(canal + (255 - canal) * (1 - parte)) for canal in cor) for parte in TONS_DA_COR]
    return claros + escuros if letra_que_contrasta(cor) == LETRA_BRANCA else escuros + claros


def cor_da_faixa(foto, cor=None, segunda=None):
    """
    A cor (RGB) do fio e da faixa da capa com a frase, a mesma nas duas capas (a da grade e a do vídeo
    aberto, para a abertura não trocar de cor): a do produto (P159 2; sem ela, o laranja da Shopee)
    ou, quando ela some no fundo da foto (foto, bytes), a 2ª cor do produto (segunda, RGB:
    cor_da_segunda, P173) e, sem ela ou com ela sumindo também, o 1º dos tons_da_cor que não some
    (P174 3); com todos sumindo, a 1ª de NO_LUGAR_DA_QUE_SOME que não some.
    """
    cor = tuple(cor) if cor else LARANJA_DA_SHOPEE
    imagem = _foto_da_grade(foto)
    if imagem is None or not _some_na_foto(imagem, cor):
        return cor
    outras = ([tuple(segunda)] if segunda else []) + tons_da_cor(cor) + list(NO_LUGAR_DA_QUE_SOME)
    return next((outra for outra in outras if outra != cor and not _some_na_foto(imagem, outra)), cor)


def _canais_da_foto(foto):
    """Os pontos da foto (bytes) reduzida, em RGB (0 a 255), e a matiz, a saturação e o brilho deles (0 a 1); None se não abre."""
    import io
    import numpy
    from PIL import Image
    try:
        imagem = Image.open(io.BytesIO(foto)).convert("RGB").resize((160, 160))
    except Exception:
        return None
    pontos = numpy.asarray(imagem, dtype=numpy.float32).reshape(-1, 3)
    return (pontos, *(numpy.asarray(canal, dtype=numpy.float32).reshape(-1) / 255 for canal in imagem.convert("HSV").split()))


def cor_viva(foto):
    """
    A cor viva (RGB) que mais aparece na foto do anúncio (bytes), num tom vivo tirado dela (P465 1): a faixa de matiz
    com mais cor, contando menos a pele; na foto só com cores claras, a clara que mais aparece (PONTO_PALIDO), sem a pele.
    None na foto quase sem cor ou que não abre.
    """
    import colorsys
    import numpy
    canais = _canais_da_foto(foto)
    if canais is None:
        return None
    pontos, matiz, saturacao, brilho = canais
    pele = ((matiz < 0.075) | (matiz > 0.97)) & (saturacao < 0.65)
    for ponto, parte, da_pele in ((PONTO_COM_COR, PARTE_COM_COR, PESO_DA_PELE), (PONTO_PALIDO, PARTE_PALIDA, 0.0)):
        com_cor = (saturacao >= ponto[0]) & (brilho >= ponto[1])
        if float((com_cor & ~pele).mean()) >= parte:
            break
    else:
        return None
    peso = numpy.where(com_cor, saturacao * brilho * numpy.where(pele, da_pele, 1.0), 0.0)
    por_matiz = numpy.histogram(matiz, bins=24, range=(0, 1), weights=peso)[0]
    maior = int(numpy.argmax(por_matiz + (numpy.roll(por_matiz, 1) + numpy.roll(por_matiz, -1)) / 2))
    perto = numpy.abs((matiz - (maior + 0.5) / 24 + 0.5) % 1 - 0.5) < 1 / 16
    tom = numpy.average(pontos, axis=0, weights=numpy.where(perto, peso, 0.0)) / 255
    matiz, saturacao, brilho = colorsys.rgb_to_hsv(*(float(canal) for canal in tom))
    return tuple(round(255 * canal) for canal in colorsys.hsv_to_rgb(matiz, max(saturacao, TOM_VIVO[0]),
                                                                     max(brilho, TOM_VIVO[1])))


def aparece_na_foto(foto, cor):
    """
    True quando a cor (RGB) aparece na foto do anúncio (bytes): PARTE_DA_COR da foto e PARTE_ENTRE_AS_CORES dos pontos
    coloridos dela têm a matiz da cor. Também na foto que não abre, em que não há com que comparar.
    """
    import colorsys
    import numpy
    canais = _canais_da_foto(foto)
    if canais is None:
        return True
    _pontos, matiz, saturacao, brilho = canais
    alvo, viva, clara = colorsys.rgb_to_hsv(*(canal / 255 for canal in cor[:3]))
    com_cor = (saturacao >= min(0.25, 0.6 * viva)) & (brilho >= 0.15)
    perto = com_cor & (numpy.abs((matiz - alvo + 0.5) % 1 - 0.5) <= MATIZ_PERTO)
    if clara < COR_ESCURA:
        perto &= brilho <= clara + FOLGA_DO_ESCURO
    return bool(perto.mean() >= PARTE_DA_COR and perto.sum() >= PARTE_ENTRE_AS_CORES * com_cor.sum())


def cor_fora_da_foto(textos, foto):
    """True quando a cor do produto que a IA viu no vídeo não aparece na foto do anúncio; o produto sem cor (SEM_COR), nunca."""
    cor = cor_do_produto(textos.get("cor"))
    return bool(cor) and textos.get("cor") not in SEM_COR and not aparece_na_foto(foto, cor)


def cores_da_capa(textos, foto):
    """
    (cor, 2ª cor) do fio e da faixa da capa, em RGB ou None: as do produto que a IA disse nos textos, quando aparecem na
    foto do anúncio, ou, no produto sem cor (SEM_COR) e no de outra cor na foto (cor_fora_da_foto), a cor viva da foto e,
    sem ela, a 2ª dele quando tem cor (P465 1); None, o laranja da Shopee.
    """
    cor, segunda = cor_do_produto(textos.get("cor")), cor_da_segunda(textos.get("cor_2"))
    sem_cor = textos.get("cor_2") in SEM_COR
    if segunda and not sem_cor and not aparece_na_foto(foto, segunda):
        segunda = None
    if textos.get("cor") not in SEM_COR and not cor_fora_da_foto(textos, foto):
        return cor, segunda
    segunda = None if sem_cor else segunda
    return cor_viva(foto) or segunda, segunda


def nome_da_cor(cor):
    """
    Como o rascunho guarda a cor (RGB) da faixa, para o post conferir a faixa nela (cor_guardada): o
    nome dela no CORES_DO_PRODUTO, o #rrggbb do tom de fora da lista (P174 3) e "" com o laranja da
    Shopee (o de sempre).
    """
    cor = tuple(cor or LARANJA_DA_SHOPEE)[:3]
    if cor == LARANJA_DA_SHOPEE:
        return ""
    return next((nome for nome, tom in CORES_DO_PRODUTO.items() if tom == cor), "#%02x%02x%02x" % cor)


def cor_guardada(texto):
    """O tom (RGB) da cor que o rascunho guardou (nome_da_cor): pelo nome da lista ou pelo #rrggbb; None com o laranja."""
    texto = str(texto or "").strip()
    if len(texto) == 7 and texto.startswith("#"):
        try:
            return tuple(int(texto[i:i + 2], 16) for i in (1, 3, 5))
        except ValueError:
            return None
    return cor_do_produto(texto)


def lugar_das_letras_na_grade():
    """
    (esquerda, cima, direita, baixo) do retângulo da frase na faixa de cima, o mesmo nas duas capas,
    para a frase não se mexer ao abrir o vídeo (P189 B): abaixo do que a grade esconde e da barra de
    pesquisa do vídeo aberto, com a folga; a direita termina antes da sacolinha da grade e da coluna de
    ícones do vídeo aberto (P165 1), com a margem, e a esquerda fica à mesma distância do meio do que o
    vídeo aberto mostra, para a frase ficar no meio da tela (P198 1); longe do número de visualizações,
    que fica embaixo, em cima da foto (P188 2 e P196 1).
    """
    direita = min(SACOLINHA_DA_GRADE[0], ICONES_NO_VIDEO_ABERTO) - MARGEM_DA_FAIXA
    return (VISIVEL_NO_APP[0] + VISIVEL_NO_APP[1] - direita, max(GRADE_NO_CELULAR[0], TOPO_NO_VIDEO_ABERTO) + FOLGA_DA_FAIXA,
            direita, PE_DA_FAIXA_DE_CIMA - FOLGA_DA_FAIXA)


# No vídeo aberto, o vão em volta da foto (dos lados dela e embaixo, no que o app mostra) vai na cor da faixa e, do
# fio para baixo, escurece até o pé da tela, onde o app escreve o @ da loja e o título em branco: no pé, fica
# ESCURO_NO_PE da cor, e o escuro anda um pouco mais depressa no começo (CURVA_DO_ESCURO, menos que 1). Fora do que o
# app mostra, o preto continua: por ele, no print da grade, se sabe qual das duas capas ela mostra (faixa_nos_lados).
# Escolha do Rafael (26/11, P303 1): DECISOES.md, Shopee Vídeo.
ESCURO_NO_PE = 0.22
CURVA_DO_ESCURO = 0.9


def _cor_em_volta_da_foto(desenho, cor, esquerda, direita, inicio):
    """
    O vão da capa do vídeo aberto, de esquerda a direita, do pé da faixa de cima ao pé da tela: a cor até inicio (o
    lado da foto e o fio) e, dali, escurecendo até ESCURO_NO_PE dela. As três medidas, em px do arquivo.
    """
    escura = tuple(round(canal * ESCURO_NO_PE) for canal in cor)
    desenho.rectangle((esquerda, videos.px(PE_DA_FAIXA_DE_CIMA), direita - 1, inicio - 1), fill=tuple(cor))
    altura = max(1, videos.TELA_DO_ARQUIVO[1] - 1 - inicio)
    for y in range(inicio, videos.TELA_DO_ARQUIVO[1]):
        parte = ((y - inicio) / altura) ** CURVA_DO_ESCURO
        desenho.line((esquerda, y, direita - 1, y), fill=tuple(round(a + (b - a) * parte) for a, b in zip(cor, escura)))


def capa_com_chamada(foto, chamada, no_video=False, cor=None, segunda=None):
    """
    A capa com chamada (PNG, bytes, do tamanho do arquivo): a faixa de cima, do alto do quadro até
    PE_DA_FAIXA_DE_CIMA, com a frase, e a foto do anúncio (bytes) logo abaixo dela (P188 2). A frase
    fica no mesmo lugar nas duas capas (lugar_das_letras_na_grade), na maior letra que cabe, até um
    teto harmônico, em duas linhas ou numa (_letras_da_grade; print do Rafael de 07/11, 02:49). Na da
    grade (o 1º quadro do vídeo), nada fica no preto do fundo: a foto tampa o lugar dela
    (lugar_da_foto), a quase do formato dele aumentada sem deformar (_foto_que_tampa, P168) e a outra
    esticada até ESTICAR_ATE, com a própria foto desfocada no que ainda faltar
    (_foto_que_tampa_esticando, P169 1), e, embaixo dela, só o fio fino, como no vídeo aberto (a cor
    vai do pé da foto ao fim do quadro, e a grade mostra FIO_NA_GRADE dela, P196 1), com o número de
    visualizações em cima da foto; a faixa e o fio vão de uma beirada à outra. Com no_video=True, a do resto da
    abertura (P129): a mesma faixa de cima, de um lado ao outro do que o app mostra, e a foto inteira logo
    abaixo dela, acima do cartão do produto, com o fio logo abaixo do pé dela (P189 B), e o vão em volta
    dela na mesma cor, escurecendo do fio até o pé da tela (_cor_em_volta_da_foto, P303 1); fora do que o app
    mostra, o preto. A faixa e o fio vão na cor do produto (P159 2; sem ela, o laranja da Shopee) ou, quando ela some
    no fundo da foto, na 2ª cor do produto (segunda, RGB) ou num tom da cor (cor_da_faixa, P173 e P174
    3), com a letra que contrasta. Nada da foto fica coberto (P139 2). Nas duas capas, a foto colada num
    quadrado branco entra sem as faixas brancas de enchimento (sem_faixas_brancas, P206 1 e P207 1).
    None sem a chamada, com a foto que não abre ou com a chamada que não cabe nem na menor letra.
    """
    import matplotlib
    from PIL import Image, ImageDraw
    chamada = " ".join((chamada or "").split())
    if not chamada:
        return None
    foto = sem_faixas_brancas(foto)
    x1, cima, x2, baixo = (videos.px(medida) for medida in lugar_da_foto(no_video))
    if no_video:
        imagem = _foto_que_cabe(foto, x2 - x1, baixo - cima)
    else:
        # Na grade, a foto tampa o lugar todo: a quase do formato dele aumentada (P168), a outra
        # esticada até ESTICAR_ATE e com a própria foto desfocada no que ainda faltar, no meio dele
        # (P169 1 e P206 1).
        imagem = _foto_que_tampa(foto, x2 - x1, baixo - cima) or _foto_que_tampa_esticando(foto, x2 - x1, baixo - cima)
    if not imagem:
        return None
    cor = cor_da_faixa(foto, cor, segunda)
    fonte_ttf = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf")
    x1_das_letras, y1_das_letras, x2_das_letras, y2_das_letras = lugar_das_letras_na_grade()
    letras = _letras_da_grade(chamada, fonte_ttf, letra_que_contrasta(cor), x2_das_letras - x1_das_letras,
                              y2_das_letras - y1_das_letras)
    if not letras:
        return None
    esquerda, direita = (videos.px(x) for x in lados_da_capa(no_video))
    faixa = videos.px(PE_DA_FAIXA_DE_CIMA)
    capa = Image.new("RGB", videos.TELA_DO_ARQUIVO, "black")
    desenho = ImageDraw.Draw(capa)
    if no_video:
        # O vão em volta da foto, na cor, e do fio para baixo escurecendo até o pé da tela (P303 1); o fio logo
        # abaixo do pé da foto (P189 B) fica dentro da cor.
        _cor_em_volta_da_foto(desenho, cor, esquerda, direita, cima + imagem.height + videos.px(FIO_DA_CAPA))
    # A faixa de cima, com a frase no meio do retângulo dela: igual nas duas capas.
    desenho.rectangle((esquerda, 0, direita - 1, faixa - 1), fill=cor)
    capa.paste(letras, (round((videos.px(x1_das_letras + x2_das_letras) - letras.width) / 2),
                        round((videos.px(y1_das_letras + y2_das_letras) - letras.height) / 2)), letras)
    # A foto logo abaixo da faixa, no meio da largura do lugar dela.
    capa.paste(imagem, (x1 + (x2 - x1 - imagem.width) // 2, cima))
    if not no_video:
        # O fio de baixo: a cor vai do pé da foto ao fim do quadro, e a grade mostra só FIO_NA_GRADE dela (P196 1).
        desenho.rectangle((esquerda, baixo, direita - 1, videos.TELA_DO_ARQUIVO[1] - 1), fill=cor)
    return _png(capa)


# A faixa da capa com chamada num print (o quadro da grade do perfil): por ela o robô confere a capa
# do post (marcar_o_post). Aqui, laranja é a cor da faixa (a de sempre, ou a do produto, P159 2), e
# branco, a das letras (letra_que_contrasta). Laranja: até TOLERANCIA_DO_LARANJA da cor da faixa
# (a soma das diferenças das três cores). A faixa são linhas seguidas com o laranja nas mesmas pontas (a
# faixa é um retângulo), cheias (pelo menos LINHA_CHEIA entre as pontas) ou com as letras
# brancas (pelo menos LINHA_COM_LETRAS), de pelo menos LARGURA_MINIMA_DA_FAIXA da caixa.
# Nas linhas do meio das letras, o branco pode passar do laranja (letra grossa, o print em JPEG
# borrando a borda delas) e, com a faixa maior que a caixa, as letras chegam às pontas: entre as
# pontas da faixa, essas linhas são só laranja, branco e a mistura dos dois (a borda das letras),
# pelo menos LINHA_DA_FAIXA delas, com um pouco de laranja (LARANJA_COM_LETRAS: o branco da foto,
# sem laranja nenhum, não é faixa). Sem isso, a medida pegaria só o pedaço da faixa acima das
# letras.
TOLERANCIA_DO_LARANJA = 60
LINHA_CHEIA = 0.9
LINHA_COM_LETRAS = 0.4
LINHA_DA_FAIXA = 0.95
LARANJA_COM_LETRAS = 0.1
LARGURA_MINIMA_DA_FAIXA = 0.15
PONTAS_DA_FAIXA = 4                             # em px: quanto as pontas variam de uma linha para a outra
LINHAS_CHEIAS_DA_FAIXA = 2
# A borda de cima e a de baixo da moldura laranja (P115) também são linhas laranja cheias, mas
# finas: a faixa da chamada tem pelo menos esta fração da altura da caixa (no quadro da grade, ela
# fica em uns 11%; a borda da moldura, em uns 1%).
ALTURA_MINIMA_DA_FAIXA = 0.02
# Na mesma linha da faixa, o laranja de fora dela (a moldura laranja da miniatura, P115, um
# produto laranja na foto) fica separado dela por outras cores: as pontas da faixa saem só do
# pedaço da linha nas cores dela, com fendas de até FENDA_NA_FAIXA px (o borrado do JPEG em volta
# das letras).
FENDA_NA_FAIXA = 3
# As linhas do meio das letras entre dois pedaços da mesma faixa (_juntar_os_pedacos).
LINHA_ENTRE_PEDACOS = 0.75


def cores_da_faixa(pontos, cor=LARANJA_DA_SHOPEE):
    """
    Os pontos (numpy, altura x largura x 3) na cor da faixa (o laranja, ou a cor do produto, P159
    2), na cor das letras (letra_que_contrasta) ou na mistura das duas (a borda das letras), até
    TOLERANCIA_DO_LARANJA do caminho entre as duas cores.
    """
    import numpy
    laranja = numpy.array(cor, dtype=numpy.float32)
    rumo = numpy.array(letra_que_contrasta(cor), dtype=numpy.float32) - laranja
    pontos = pontos.astype(numpy.float32)
    passo = numpy.clip(((pontos - laranja) @ rumo) / float(rumo @ rumo), 0, 1)
    return numpy.abs(pontos - (laranja + passo[..., None] * rumo)).sum(axis=2) <= TOLERANCIA_DO_LARANJA


def _laranja_do_pedaco(laranja, cores):
    """
    As colunas laranja (numpy) do pedaço da linha que tem a faixa: a linha é cortada onde passa
    uma cor que não é da faixa (cores: o laranja, o branco das letras e a mistura dos dois), com
    fendas de até FENDA_NA_FAIXA px, e fica o pedaço de mais laranja.
    """
    import numpy
    colunas = numpy.flatnonzero(laranja)
    if not len(colunas):
        return colunas
    pontos = numpy.flatnonzero(cores | laranja)
    cortes = numpy.flatnonzero(numpy.diff(pontos) > FENDA_NA_FAIXA + 1)
    inicios = numpy.concatenate(([pontos[0]], pontos[cortes + 1]))
    fins = numpy.concatenate((pontos[cortes], [pontos[-1]]))
    soma = numpy.concatenate(([0], numpy.cumsum(laranja)))
    melhor = int(numpy.argmax(soma[fins + 1] - soma[inicios]))
    return colunas[(colunas >= inicios[melhor]) & (colunas <= fins[melhor])]


def _juntar_os_pedacos(blocos, laranja, da_faixa):
    """
    Os blocos (na ordem, de cima para baixo) com os pedaços da mesma faixa juntos: na faixa
    pequena do print em JPEG do celular, as linhas do meio das letras ficam com menos de
    LINHA_DA_FAIXA nas cores da faixa e cortam a faixa em dois, cada um mais baixo que
    ALTURA_MINIMA_DA_FAIXA. Dois pedaços com as mesmas pontas, separados só por linhas com
    pelo menos LINHA_ENTRE_PEDACOS nas cores da faixa e LARANJA_COM_LETRAS de laranja entre
    elas, são a mesma faixa.
    """
    juntos = []
    for bloco in blocos:
        antes = juntos[-1] if juntos else None
        if antes and abs(bloco["esquerda"] - antes["esquerda"]) <= PONTAS_DA_FAIXA and abs(
                bloco["direita"] - antes["direita"]) <= PONTAS_DA_FAIXA:
            trecho, meio = slice(antes["esquerda"], antes["direita"] + 1), slice(antes["baixo"], bloco["cima"])
            if ((da_faixa[meio, trecho].mean(axis=1) >= LINHA_ENTRE_PEDACOS).all()
                    and (laranja[meio, trecho].mean(axis=1) >= LARANJA_COM_LETRAS).all()):
                antes.update(baixo=bloco["baixo"], cheias=antes["cheias"] + bloco["cheias"])
                continue
        juntos.append(dict(bloco))
    return juntos


def faixa_laranja(imagem, caixa=None, cor=None):
    """
    A faixa laranja (ou na cor do produto, P159 2) dentro da caixa (x1, y1, x2, y2; sem ela, a
    imagem inteira) da imagem do PIL: (cima, baixo, esquerda, direita), em pontos da imagem, a de
    mais linhas entre as achadas (com pelo menos LINHAS_CHEIAS_DA_FAIXA linhas cheias). None sem ela.
    """
    import numpy
    cor = tuple(cor) if cor else LARANJA_DA_SHOPEE
    x1, y1, x2, y2 = caixa or (0, 0, imagem.width, imagem.height)
    pontos = numpy.asarray(imagem.convert("RGB").crop((x1, y1, x2, y2)), dtype=numpy.int16)
    laranja = numpy.abs(pontos - numpy.array(cor, dtype=numpy.int16)).sum(axis=2) <= TOLERANCIA_DO_LARANJA
    da_faixa = cores_da_faixa(pontos, cor)
    minimo = max(2, int(laranja.shape[1] * LARGURA_MINIMA_DA_FAIXA))
    blocos, atual = [], None
    for y, linha in enumerate(laranja):
        colunas = _laranja_do_pedaco(linha, da_faixa[y])
        faixa = None
        if len(colunas) and colunas[-1] - colunas[0] + 1 >= minimo:
            esquerda, direita = int(colunas[0]), int(colunas[-1])
            cheio = len(colunas) / (direita - esquerda + 1)
            if cheio >= LINHA_COM_LETRAS:
                faixa = (esquerda, direita, cheio >= LINHA_CHEIA)
        mesma = (atual is not None and faixa is not None and abs(faixa[0] - atual["esquerda"]) <= PONTAS_DA_FAIXA
                 and abs(faixa[1] - atual["direita"]) <= PONTAS_DA_FAIXA)
        if not mesma and atual is not None and not (faixa and faixa[2]):
            # A linha do meio das letras: entre as pontas da faixa, só as cores dela. (Uma linha
            # cheia com outras pontas é outra faixa.)
            trecho = slice(atual["esquerda"], atual["direita"] + 1)
            if da_faixa[y, trecho].mean() >= LINHA_DA_FAIXA and linha[trecho].mean() >= LARANJA_COM_LETRAS:
                atual["baixo"] = y + 1
                continue
        if mesma:
            atual["baixo"] = y + 1
            atual["cheias"] += faixa[2]
            if faixa[2]:
                atual["esquerda"], atual["direita"] = faixa[0], faixa[1]
            continue
        if atual is not None:
            blocos.append(atual)
        atual = ({"cima": y, "baixo": y + 1, "esquerda": faixa[0], "direita": faixa[1], "cheias": int(faixa[2])}
                 if faixa else None)
    if atual is not None:
        blocos.append(atual)
    blocos = _juntar_os_pedacos([b for b in blocos if b["cheias"] >= LINHAS_CHEIAS_DA_FAIXA], laranja, da_faixa)
    blocos = [b for b in blocos if b["baixo"] - b["cima"] >= ALTURA_MINIMA_DA_FAIXA * laranja.shape[0]]
    if not blocos:
        return None
    melhor = max(blocos, key=lambda b: b["baixo"] - b["cima"])
    return (y1 + melhor["cima"], y1 + melhor["baixo"], x1 + melhor["esquerda"], x1 + melhor["direita"] + 1)


def _capa_da_vez(foto, vantagem, no_video=False, cor=None, segunda=None):
    """A capa com chamada do vídeo que vai ao ar, ou None (a capa de sempre) quando ela não sai: o vídeo não para por ela."""
    try:
        return capa_com_chamada(foto, vantagem, no_video, cor, segunda)
    except Exception:
        return None


# As letras da foto da capa: a capa usa sempre a foto do anúncio inteira, como ela é, com as letras
# que tiver, sem corte e sem quadro do vídeo. A IA só diz se a foto tem letras escritas (fora as
# impressas no próprio produto ou na embalagem), para o rascunho anotar (coluna letras) e a medição
# de quais posts levam punição (P146 2) separar as capas com e sem elas. Escolha do Rafael (08/11,
# P181 2): DECISOES.md, Shopee Vídeo.
PROMPT_DAS_LETRAS_DA_FOTO = """Esta é a foto do anúncio de um produto. Veja se há letras escritas na foto: legendas, frases, preços, selos ou etiquetas com texto, marcas-d'água, em qualquer língua (português também). Não conte as letras impressas no próprio produto ou na embalagem dele (a marca, o rótulo).

Responda só com um JSON, sem mais nada:
{"letras": true ou false}"""
PROCESSO_DAS_LETRAS_DA_FOTO = "edição do vídeo: letras na foto da capa"
# O que a IA viu na foto (textos fixos: o registro e o checkup contam por eles).
COM_LETRAS = "com letras"
SEM_LETRAS = "sem letras"
SEM_RESPOSTA_DAS_LETRAS = "a IA não respondeu"
# O que o rascunho anota na coluna letras: vazio quando a IA não respondeu (fica fora da medição).
LETRAS_ANOTADAS = {COM_LETRAS: "1", SEM_LETRAS: "0"}


def _resposta_das_fotos(prompt, imagens):
    """O texto que a IA responde vendo as fotos [(bytes, tipo)]; "" sem resposta, também quando o pedido falha."""
    import asyncio

    import api_gemini
    try:
        return asyncio.run(api_gemini.gerar_texto_gemini(prompt, imagens=imagens)) or ""
    except Exception:
        return ""


def _json_do_texto(texto):
    """
    O JSON (dict) do texto da IA, ou None quando ele não traz um que sirva. A vírgula a mais no fim de uma lista e a quebra de linha
    dentro de um texto não o derrubam; de uma lista "textos" com um item quebrado, ficam os outros.
    """
    import json
    import re
    achado = re.search(r"\{.*\}", texto or "", re.S)
    if not achado:
        return None
    limpo = re.sub(r",(\s*[\]}])", r"\1", achado.group(0))
    try:
        dados = json.loads(limpo, strict=False)
        return dados if isinstance(dados, dict) else None
    except ValueError:
        pass
    itens, ate, leitor = [], limpo.find('"textos"'), json.JSONDecoder(strict=False)
    while 0 <= ate < len(limpo):
        ate = limpo.find("{", ate)
        if ate < 0:
            break
        try:
            item, ate = leitor.raw_decode(limpo, ate)
            itens.append(item)
        except ValueError:
            ate += 1
    return {"textos": itens} if itens else None


def _json_das_fotos(prompt, imagens):
    """O JSON (dict) que a IA responde vendo as fotos [(bytes, tipo)], ou None sem resposta que sirva."""
    return _json_do_texto(_resposta_das_fotos(prompt, imagens))


def letras_da_foto(foto):
    """
    COM_LETRAS, SEM_LETRAS ou SEM_RESPOSTA_DAS_LETRAS (a foto que não abre também): se a foto do
    anúncio (bytes) tem letras escritas, pela IA. Só para a medição: a foto vai à capa como está
    (P181 2).
    """
    import io

    from PIL import Image
    try:
        Image.open(io.BytesIO(foto or b"")).convert("RGB")
    except Exception:
        return SEM_RESPOSTA_DAS_LETRAS
    tipo = "image/png" if foto.startswith(b"\x89PNG") else "image/jpeg"
    letras = (_json_das_fotos(PROMPT_DAS_LETRAS_DA_FOTO, [(foto, tipo)]) or {}).get("letras")
    if not isinstance(letras, bool):
        return SEM_RESPOSTA_DAS_LETRAS
    return COM_LETRAS if letras else SEM_LETRAS


def recorte_do_video_aberto(capa):
    """O pedaço da capa (PNG, bytes) que o app mostra com o vídeo aberto (VISIVEL_NO_APP, na altura toda), em PNG: o exemplo do painel."""
    return _faixa_da_capa(capa, (0, TELA[1]), VISIVEL_NO_APP)


# Na grade do perfil, a capa do post é o 1º quadro do vídeo quando a faixa da frase chega aos dois
# lados do quadro (a capa da grade vai de uma beirada à outra); com a faixa só no meio e os lados
# sem a cor dela, a grade pegou outro quadro da abertura (o do vídeo aberto, P129). Olha uma
# tira fina de cada lado, perto da borda do quadro, e as do meio, de cima a baixo: a mais
# colorida delas, porque as letras da frase cruzam muitas (a frase acaba antes da sacolinha e dos
# ícones do app, P165 1; depois dela, a faixa vem sem letras).
TIRA_DOS_LADOS = 0.008                          # da largura do quadro, a partir de cada borda
PARTE_DOS_LADOS = 0.8                           # da altura da faixa, na cor dela, para dizer que ela está ali
COLUNAS_DO_MEIO = tuple(i / 50 for i in range(5, 46))   # de 2% em 2% da largura do quadro, de 10% a 90%


def faixa_nos_lados(imagem, caixa, cor=None):
    """
    No print da grade (PIL), com o quadro da capa do post em caixa (x1, y1, x2, y2): True quando a
    faixa da frase (laranja, ou na cor do produto, P159 2) chega aos dois lados do quadro (o 1º
    quadro do vídeo), False quando ela está no meio e não chega a nenhum dos lados (outro quadro
    da abertura) e None quando não dá para dizer (sem a faixa, ou num lado só).
    """
    cor = tuple(cor) if cor else LARANJA_DA_SHOPEE
    x1, y1, x2, y2 = caixa
    largura, altura = x2 - x1, y2 - y1
    if largura < 50 or altura < 50:
        return None
    imagem = imagem.convert("RGB")
    # A faixa de cima que a grade mostra, na escala do quadro: a parte dela que tem de aparecer na cor
    # numa coluna.
    minimo = (PARTE_DOS_LADOS * (PE_DA_FAIXA_DE_CIMA - GRADE_NO_CELULAR[0]) * altura
              / (GRADE_NO_CELULAR[1] - GRADE_NO_CELULAR[0]))

    def laranjas(x):
        return sum(1 for y in range(y1, y2)
                   if sum(abs(a - b) for a, b in zip(imagem.getpixel((x, y)), cor)) <= TOLERANCIA_DO_LARANJA)

    lados = [laranjas(x) for x in (x1 + round(largura * TIRA_DOS_LADOS), x2 - 1 - round(largura * TIRA_DOS_LADOS))]
    if all(n >= minimo for n in lados):
        return True
    if not any(lados) and max(laranjas(x1 + round(largura * parte)) for parte in COLUNAS_DO_MEIO) >= minimo:
        return False
    return None


def recorte_da_grade(capa):
    """O pedaço da capa (PNG, bytes) que a grade do perfil mostra no celular do Rafael (GRADE_NO_CELULAR, na largura toda), em PNG: o exemplo do painel."""
    return _faixa_da_capa(capa, GRADE_NO_CELULAR)


def _faixa_da_capa(capa, faixa, lados=None):
    """
    A faixa da capa (PNG, bytes) de y cima a baixo, entre os lados (em x; sem eles, na largura toda), em PNG. As medidas são
    as da TELA; a capa, do tamanho que vier.
    """
    import io

    from PIL import Image
    with Image.open(io.BytesIO(capa)) as imagem:
        vezes = imagem.width / TELA[0]
        cima, baixo = faixa
        esquerda, direita = lados or (0, TELA[0])
        saida = io.BytesIO()
        pedaco = (math.floor(medida * vezes + 0.5) for medida in (esquerda, cima, direita, baixo))
        imagem.crop(tuple(pedaco)).save(saida, format="PNG")
    return saida.getvalue()


def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
           rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, cena=None, letreiros=(),
           som_da_abertura=None):
    """
    O vídeo editado com a foto (bytes) em destino: "" quando deu certo, ou o motivo fixo.
    Com avisos=True (bebida alcoólica), a capa com os avisos abre o vídeo no lugar da foto;
    sem eles, a capa (bytes de uma imagem, como a capa com chamada; ou o par (a do 1º quadro,
    a do resto da abertura), P129), quando vem. Com a musica
    (caminho), ela é o som do vídeo inteiro (o vídeo sem som, P55). Com miniatura=False (ou 0),
    o vídeo vai sem a nossa miniatura (o canto dela tem coisa do criador, P81); com uma largura
    menor (miniatura_no_video), ela vai desse tamanho, no mesmo canto (P97). Com as outras_fotos
    (bytes de outras fotos do mesmo produto, na ordem, as que cabem: fotos_que_cabem), a
    miniatura troca entre a foto e cada uma delas, uma volta só, o mesmo tempo para cada (P103).
    Com rotulo_de_ia=True (o vídeo vai com o Rótulo de IA ligado), a seta (SETA, P365 1) e a
    moldura do cartão sobem SUBIDA_COM_O_ROTULO_DE_IA, como o cartão do app. Com a cor do produto (RGB,
    P159 2), a moldura da miniatura vai nela. As escolhas do painel (escolhas_certas; None, as de sempre,
    P192 1): a miniatura à direita, à esquerda ou sem ela, a seta vermelha (a chave "setinhas") e a
    moldura do cartão com ou sem, e a cor da moldura (cor_do_destaque; a seta é sempre vermelha). A seta e a
    moldura somem enquanto uma coisa que o criador pôs por cima (por_cima, P212 1) passa pelo lugar delas
    (tempos_sob_o_criador, P218 1);
    anotar (dict), quando vem, recebe esses trechos em "sob_o_criador". Sem a música, o som do vídeo vai ao
    volume das nossas músicas, sem estourar (ganho_do_som, P222 1), e anotar recebe em "volume" o som
    medido (LUFS) e o ganho (dB). A foto (ou a capa) abre o vídeo por segundos (sem eles, SEGUNDOS_DA_FOTO;
    o Editar ✏️ de um rascunho usa o tempo com que ele foi feito, P221 1). A seta entra aos
    ENTRADA_DA_MAOZINHA s do vídeo, com o cartão do app, aparecendo em SURGIR_DA_MAOZINHA (P239 1). A cena da frase do
    começo (cena_da_frase.fazer), quando vem, vai entre a foto e o vídeo. Os letreiros [(imagem, início, fim, x, y)] (os
    textos do Editor 2) vão por cima do vídeo, por baixo da miniatura e da seta, nos segundos dele, na mesma gravação. O
    som_da_abertura (_som_da_foto ou videos.NO_CORPO) vai por baixo da foto do começo; sem ele, ela vai em silêncio, menos com
    a música, que toca desde ela, e com a cena, que traz o dela.
    """
    escolhas = escolhas_certas(escolhas)
    lado = escolhas["miniatura"]
    segundos = SEGUNDOS_DA_FOTO if segundos is None else segundos
    if avisos and foto:
        capa = capa_com_avisos(foto)
        if not capa:
            return "a capa com os avisos da bebida alcoólica não saiu"
    # A miniatura vai com a moldura (P115); a foto do começo, sem a capa, vai em tela cheia no
    # fundo preto, sem a moldura (P119). A foto que não abre segue como veio, e o ffmpeg diz o
    # motivo.
    if not capa:
        capa = foto_em_tela_cheia(foto)
    largura = 0 if lado == SEM_MINIATURA else largura_da_miniatura(miniatura)
    if largura:
        foto = miniatura_com_moldura(foto, largura, cor) or foto
        outras_fotos = [miniatura_com_moldura(outra, largura, cor) or outra for outra in outras_fotos]
    subida = SUBIDA_COM_O_ROTULO_DE_IA if rotulo_de_ia else 0
    destaque = cor_do_destaque(escolhas, cor)
    moldura = moldura_do_cartao(rotulo_de_ia, destaque) if escolhas["moldura"] else None
    sem_seta = tempos_sob_o_criador([caixa_das_setinhas(subida)], por_cima) if escolhas["setinhas"] and not escolhas.get(SETA_LIVRE) else []
    sem_moldura = tempos_sob_o_criador(linhas_da_moldura(subida), por_cima) if moldura else []
    if anotar is not None and (sem_seta or sem_moldura):
        # Junto do que o Editor 2 já anotou da legenda da fala (P224 1).
        anotar.setdefault("sob_o_criador", {}).update(setinhas=sem_seta, moldura=sem_moldura)
    # O som do vídeo no volume das nossas músicas, sem estourar (P222 1); com a música de fundo, ela é o som.
    ganho = 0.0
    if not musica:
        medido = videos.volume_do_som(video)
        ganho = ganho_do_som(medido)
        if anotar is not None and medido is not None:
            anotar["volume"] = {"medido": round(medido, 1), "ganho": ganho}
    # A seta é sempre vermelha (P365 1): a cor do painel vale só para a moldura do cartão.
    seta = SETA if escolhas["setinhas"] else None
    return videos.com_foto_e_miniatura(video, foto, destino, segundos, largura,
                                       centro_da_miniatura(largura, lado, (escolhas.get(MINIATURA_ABAIXO) or [0])[0]), seta,
                                       (CENTRO_DA_SETA[0], CENTRO_DA_SETA[1] - subida), ESPERA_MAXIMA,
                                       PULSO_DA_SETA, capa, musica, outras=outras_fotos, moldura=moldura,
                                       espera_da_moldura=ESPERA_DA_MOLDURA,
                                       passagem=PASSAGEM_DA_CAPA if PASSAGEM_NOS_VIDEOS else 0.0,
                                       sem_seta=sem_seta, sem_moldura=sem_moldura, ganho=ganho,
                                       espera_da_seta=max(0.0, ENTRADA_DA_MAOZINHA - segundos),
                                       surgir_da_seta=SURGIR_DA_MAOZINHA,
                                       espera_da_miniatura=escolhas.get(MINIATURA_EM, 0.0),
                                       **({"cena": cena} if cena else {}), **({"letreiros": letreiros} if letreiros else {}),
                                       **({"som_da_abertura": som_da_abertura} if som_da_abertura else {}))


def largura_da_miniatura(miniatura):
    """A largura da miniatura pedida, em px: True é a de sempre; False ou 0, sem ela; um número, essa (P97)."""
    if miniatura is True:
        return LARGURA_DA_MINIATURA
    return int(miniatura or 0)


def centro_da_miniatura(largura, lado=MINIATURA_A_DIREITA, desce=0):
    """
    O centro da miniatura desta largura: com o canto de cima à direita no lugar de sempre (P97) ou, à
    esquerda (escolha do painel, P192 1), com o canto de cima à esquerda no espelho dele (CANTO_DA_ESQUERDA).
    desce: os px que ela desce, embaixo da coisa que o criador pôs nos dois cantos (miniatura_abaixo).
    """
    if lado == MINIATURA_A_ESQUERDA:
        return CANTO_DA_ESQUERDA[0] + largura // 2, CANTO_DA_ESQUERDA[1] + largura // 2 + desce
    return CANTO_DA_MINIATURA[0] - largura // 2, CANTO_DA_MINIATURA[1] + largura // 2 + desce


def fotos_que_cabem(duracao, quantas):
    """
    Quantas das fotos da miniatura que troca (contando a do 1º produto) cabem num vídeo de duracao
    segundos com pelo menos MINIMO_POR_FOTO segundos cada, uma volta só: as primeiras, as que
    pagam mais por venda. 1 é a miniatura de uma foto só (P103).
    """
    return max(1, min(quantas, int(duracao // MINIMO_POR_FOTO)))


# --- Editor 2 ---
# O Editor 1 (sem legendas) é a edição de cima. O Editor 2 (com legendas) é o Editor 1 com os
# textos da tela (a frase do começo e uma chamada para o produto no fim, P343 2) por cima do vídeo original, sem
# cortar nada nem mudar a velocidade, e é o que vai ao ar (editar_para_postar; escolhas do
# Rafael de 28/10/2026: DECISOES.md, Shopee Vídeo). A remontagem daqui (as partes paradas saem, os trechos calmos
# ficam mais rápidos, o de mais ação ganha uma câmera lenta curta) vale só nas versões
# modificadas do exemplo (editar_2_e_versoes).

# O vídeo é olhado em janelas de meio segundo.
JANELA = 0.5
QUADROS_DO_MOVIMENTO = 10           # por segundo, na medição
# Diferença média entre quadros (0 a 255) abaixo disto é imagem parada; abaixo da fração
# do movimento típico do vídeo também (um vídeo agitado tem o "parado" mais alto).
PARADO = 0.8
PARADO_DO_TIPICO = 0.15
# Abaixo desta fração do típico, o trecho é calmo: vai acelerado.
CALMO_DO_TIPICO = 0.6
ACELERADO = 1.5
# O segundo de mais ação vai em câmera lenta (só em vídeo de 6 s ou mais).
CAMERA_LENTA = 0.75
SEGUNDOS_EM_CAMERA_LENTA = 1.0
VIDEO_COM_CAMERA_LENTA = 6
# Parado por 1 s ou mais sai; parado mais curto só acelera.
PARADO_QUE_SAI = 1.0
# Um trecho acelerado ou normal dura pelo menos isto: mais curto, segue a velocidade do
# vizinho (trocar a cada meio segundo deixa o vídeo soluçando).
TRECHO_MINIMO = 1.5
# O vídeo remontado não fica com menos que isto, nem com menos da metade do original:
# perto disso, ele corta e acelera menos.
MINIMO_DO_REMONTADO = 8

# Os textos da tela: um de cada vez, longe da seta e dos botões do app, em letra que se lê
# bem (a regra 13 da Shopee pune texto pequeno ou sobreposto), mas sem tampar o produto: a
# caixa ocupa uns 7% da tela, e em cada vídeo a IA escolhe o lugar em que ela não cobre o
# produto nem o rosto de alguém (escolha do Rafael, P46: a letra grande, logo abaixo da
# miniatura, cobria o alto do móvel e o decote do vestido). Todos longe das bordas que o app
# corta (VISIVEL_NO_APP) e abaixo da barra de busca, com a letra um pouco menor (escolha do
# Rafael, P71: a caixa do alto encostava na borda e ficava embaixo da busca). Os lugares, em
# (x, topo, largura máxima das linhas, quantas linhas; a caixa tem mais 56 px de margem) no
# vídeo de 720x1280; x None = centralizado, x negativo = encostado na direita, a -x px da borda:
# - "alto": no topo, à esquerda, ao lado da miniatura (que vai de x 477 a 657);
# - "meio": logo abaixo da miniatura (que vai até y 330), centralizado;
# - "esquerda" e "direita": nos lados, numa caixa estreita de até 3 linhas, no meio da
#   altura: acima da seta (que começa em y 726) e da coluna de botões do app à direita.
# Os nossos textos vão sempre ao "alto", ao lado da miniatura, e nunca mudam de lugar: o que, na hora dele,
# cobriria o produto, um rosto ou o que o criador pôs por cima não aparece (escolha do Rafael, 13/11, P220 1:
# DECISOES.md, Shopee Vídeo). Os outros lugares ficam como os nomes da lista da IA (_LUGAR_NO_PROMPT), que diz
# se o alto está livre. SEM_LUGAR: o vídeo vai sem os textos (o texto próprio do vídeo na maior parte do
# tempo, P52).
LUGARES_DOS_TEXTOS = {"alto": (68, 150, 340, 2), "meio": (None, 340, 480, 2),
                      "esquerda": (64, 400, 170, 3), "direita": (-64, 400, 170, 3)}
LUGAR_PADRAO = "alto"
SEM_LUGAR = "nenhum"
# Os lugares como a IA diz (_LUGAR_NO_PROMPT): o alto dos dois lados, porque a miniatura pode ir para o
# outro canto de cima (P213 1), e o nosso "alto" é o do lado oposto ao dela (lugares_dos_textos).
LUGARES_DA_IA = ("alto_esquerda", "alto_direita", "meio", "esquerda", "direita")
# Cada texto nosso desvia do que o criador pôs por cima do vídeo no momento em que o texto aparece
# (P212 1, _cobre_o_criador). A IA acerta o lugar e o tempo das coisas dele só mais ou menos: elas contam
# com esta folga, em px do vídeo de 720x1280 e em segundos.
FOLGA_DO_CRIADOR = 24
FOLGA_NO_TEMPO_DO_CRIADOR = 0.3
# O que some sob a coisa do criador (as setinhas, a moldura do cartão e a legenda da fala:
# tempos_sob_o_criador) espera mais um pouco depois do fim dela para voltar: a IA dá esse fim um pouco cedo, e
# no vídeo do quadro do leão (14/11) as setinhas voltariam uns 0,4 s antes de o texto da criadora sair da tela,
# com a folga de FOLGA_NO_TEMPO_DO_CRIADOR. Pedido do Rafael junto da P224 1: DECISOES.md, Shopee Vídeo.
ESPERA_DEPOIS_DO_CRIADOR = 1.0
TOPO_DOS_TEXTOS = LUGARES_DOS_TEXTOS["meio"][1]
LARGURA_DOS_TEXTOS = LUGARES_DOS_TEXTOS["meio"][2]
LETRA_DOS_TEXTOS = (36, 28)         # a maior e a menor
SEGUNDOS_DE_CADA_TEXTO = 3.0
# No vídeo comprido, a chamada do fim entra no máximo a estes segundos do fim, e não aos 2/3 dele: no de 46 s de um relógio
# (27/12/2026), ela saiu aos 34 s, e os 12 últimos ficaram sem texto nenhum. Nos de até uns 19 s, nada muda. Pedido do Rafael de
# 27/12/2026 (0h15, os vídeos da Fábrica mais perto dos dele): DECISOES.md, Shopee Vídeo.
CHAMADA_PERTO_DO_FIM = 6.0
# As caixas do alto (a frase do começo e a chamada) entram com um pulinho: nascem transparentes, com
# TAMANHO_AO_NASCER do tamanho, crescem até PASSA_DO_TAMANHO e assentam no tamanho delas, em ENTRADA_DAS_CAIXAS;
# e saem sumindo em SAIDA_DAS_CAIXAS, encolhendo até TAMANHO_AO_SAIR. O movimento puxa o olho para o texto, como
# nos vídeos editados no CapCut. A legenda da fala, embaixo, fica sem ele: ela troca a cada frase, e um pulinho
# em cada troca cansaria. Escolha do Rafael (16/11, P240 1): DECISOES.md, Shopee Vídeo.
ENTRADA_DAS_CAIXAS = 0.25
SAIDA_DAS_CAIXAS = 0.2
TAMANHO_AO_NASCER = 0.6
PASSA_DO_TAMANHO = 1.08
TAMANHO_AO_SAIR = 0.92
CRESCE_ATE = 0.6                    # a parte da entrada em que ela cresce; no resto, assenta
APARECE_ATE = 0.45                  # a parte da entrada em que ela vai do transparente ao inteiro
FUNDO_DOS_TEXTOS = (20, 20, 20, 200)
BORDA_DOS_TEXTOS = (28, 18)         # da caixa até as letras, dos lados e em cima e embaixo
FUNDO_DA_CHAMADA = VERMELHO_DO_DESTAQUE + (230,)
# As manchetes (a frase do começo e a vantagem, no meio do vídeo) vão no vidro escuro: a caixa meio transparente, com
# o aro claro fino e a sombra macia, na letra Inter grossa e branca, com as palavras distribuídas como na caixa de
# antes (em até 2 linhas, as mais parecidas no tamanho, sem acabar uma linha numa palavra de ligação), todas do
# mesmo tamanho, que desce de LETRA_DA_MANCHETE[0] até LETRA_DA_MANCHETE[1] (a Inter é mais estreita que a letra da
# caixa de antes). A chamada do fim continua na caixa vermelha, e a legenda da fala, a de antes. VIDRO é o fundo
# que pede o vidro (manchete_no_vidro). Escolha do Rafael (21/12/2026, P439, P441 e P442 1):
# DECISOES.md, Shopee Vídeo.
VIDRO = "vidro"
LETRA_DA_MANCHETE = (40, 30)
FONTE_DA_MANCHETE = os.path.join(PASTA_DA_MIDIA, "Inter-ExtraBold.ttf")
FUNDO_DO_VIDRO = (12, 12, 16, 150)
ARO_DO_VIDRO = (255, 255, 255, 60)
FOLGA_DO_VIDRO = (24, 14)           # da caixa até as letras, dos lados e em cima e embaixo
MARGEM_DO_VIDRO = 14                # a folga do PNG em volta da caixa, onde fica a sombra
# A chamada vai em CAIXA ALTA (P140 2), mais larga que em minúsculas: a letra dela pode descer até
# esta, para caber nas mesmas linhas (a maiúscula desta letra tem a altura da minúscula da menor
# dos outros textos).
LETRA_MENOR_DA_CHAMADA = 24
MAXIMO_DO_NOME = 28
MAXIMO_DA_VANTAGEM = 36
MAXIMO_DA_CHAMADA = 32
# A frase do começo (P343 2) vai em 2 linhas até MAXIMO_EM_DUAS_LINHAS letras e, acima disso, em 3, do mesmo lado e na
# mesma altura da miniatura (a caixa de 3 linhas acaba onde ela acaba, y 330): as frases que se falam de verdade têm de 38
# a 46 letras ("Achei na Shopee a árvore que cabe na mesinha"), e em 36 a IA só conseguia as que descrevem o produto
# (amostras de 23/12). Decisão do Claude pela P449 1 (23/12/2026): DECISOES.md, Shopee Vídeo.
MAXIMO_EM_DUAS_LINHAS = MAXIMO_DA_VANTAGEM
LINHAS_DA_FRASE_LONGA = 3
MAXIMO_DO_GANCHO = 46
# A frase da capa com chamada: o nome do produto como o comprador procura na Shopee, que diz o
# tipo e para que serve, em letra grande em até 2 linhas da capa (a frase longa encolhia a letra
# até ficar difícil de ler na grade do perfil, P106; só a vantagem não dizia o que é o produto,
# P122). A vantagem que o vídeo mostra só entra depois do nome, se ainda couber: espremida no
# tamanho, ela toma o lugar do que diz o tipo ("Aquecedor rápido", num aquecedor de mamadeira,
# parece um aquecedor de ambiente na grade do Perfil). Com até 24 letras, a letra fica em 56 ou
# mais; com o nome e a vantagem juntos (uns 30), cairia para uns 44. Nunca o nome de uma marca.
# Sem a frase, vai o nome do produto (P131). Escolhas do Rafael (30/10, 02/11 e 30/11, P345 1):
# DECISOES.md, Shopee Vídeo.
MAXIMO_DA_CAPA = 24
PROCESSO_DA_FRASE_DA_CAPA = "edição do vídeo: frase da capa"
# A frase tem de 2 a 5 palavras (o tipo e para que serve: "Aquecedor de mamadeira", "Caixa de
# som com luzes"), até MAXIMO_DA_CAPA caracteres (com os espaços, como a IA conta), e começa pelo
# que é o produto: a 1ª palavra dela, sem artigo nem número na frente, tem o mesmo começo de uma
# das palavras do nome genérico que a IA deu ("Travessas" e "Travessa", "Sapatinho" e "Sapato");
# sem o nome, não há com o que conferir. A que não segue volta à IA uma vez, só a frase, com o
# que estava errado; ainda errada, vai o nome do produto (P131). No print da grade de 02/11
# (16:06), a capa "Remove bolinhas de tecido" era a vantagem: a frase da IA passou do tamanho.
# Pedido do Rafael: DECISOES.md, Shopee Vídeo.
PALAVRAS_DA_CAPA = (2, 5)
COMECO_IGUAL = 3                    # letras do começo, pelo menos, iguais às de uma palavra do nome
OPCOES_DA_CAPA = 3                  # com um jeito só, 16 de 30 frases passavam das 24 letras e pediam a IA de novo (25/12/2026)
# "Garrafão térmico 5 litros" tem 25 letras, e a capa saiu "Garrafão térmico bom" (01/01/2027): a medida por extenso encurta, e o
# elogio do fim, que não diz nada do produto, sai.
MEDIDAS_CURTAS = (("litros?", "L"), ("mililitros?", "ml"), ("cent[íi]metros?", "cm"), ("metros?", "m"), ("quilos?", "kg"))
ELOGIO_VAZIO = {"bom", "boa", "bons", "boas", "otimo", "otima", "otimos", "otimas", "perfeito", "perfeita", "perfeitos", "perfeitas",
                "incrivel", "incriveis", "top"}
SO_COM_O_ELOGIO = {"muito", "super", "bem", "mais", "tao"}
SEM_FRASE = "sem frase"
LONGA_DEMAIS = f"mais de {MAXIMO_DA_CAPA} letras"
FORA_DAS_PALAVRAS = f"fora de {PALAVRAS_DA_CAPA[0]} a {PALAVRAS_DA_CAPA[1]} palavras"
SEM_O_PRODUTO = "sem dizer o que é o produto"
LETRA_FORA = "letra fora do português"
PROMPT_DA_FRASE_DA_CAPA = (
    "Escreva a frase da capa de um vídeo de produto da Shopee: o nome do produto como o comprador procura na "
    "Shopee, que diz o tipo e para que serve, para quem vê só a capa saber o que é, de {minimo} a "
    "{maximo_de_palavras} palavras e até {maximo} caracteres contando os espaços (ex.: \"Aquecedor de "
    "mamadeira\", \"Serra mármore\", \"Caixa de som com luzes\"); a vantagem que o vídeo mostra só entra "
    "depois do nome, se ainda couber (ex.: \"Mop giratório que seca\").\n"
    "O produto: {nome}\nA vantagem que o vídeo mostra: {vantagem}\n"
    "A frase de antes não serviu: {porque}.\n"
    "Nunca o nome de uma marca: nada de nome, modelo, logo ou slogan de marca, só o nome genérico; sem preço, "
    "desconto, promoção, emoji ou hashtag. Escreva com a ortografia e a acentuação certas do português do "
    "Brasil. Responda só com a frase, sem aspas.")

# A IA escreve os textos da tela vendo o vídeo, com as regras da Shopee Vídeo
# que mais pegam texto na tela (regras 7, 13 e 14 das diretrizes): sem marca, sem prometer o
# que o vídeo não mostra, sem preço ou promoção. O preço e o desconto ficam só no cartão do
# produto, que o app mostra sempre atualizado (com o desconto do Pix): no vídeo eles ficariam
# parados no dia do post e podiam não bater com o cartão. No lugar deles, a chamada para o
# produto anexado embaixo, onde a seta aponta. Escolha do Rafael (29/10, P80): DECISOES.md,
# Shopee Vídeo.
_NOME_NO_PROMPT = ("- \"nome\": o nome genérico do produto, como o comprador procura (ex.: \"Copo Térmico\"), "
                   f"até {MAXIMO_DO_NOME} caracteres;\n")
_CAPA_NO_PROMPT = ("- \"capa\": para a capa do vídeo, o nome do produto como o comprador procura na Shopee, que "
                   "diz o tipo e para que serve, para quem vê só a capa saber o que é, escrito de três jeitos, do "
                   f"melhor para o mais curto, cada um de {PALAVRAS_DA_CAPA[0]} a {PALAVRAS_DA_CAPA[1]} palavras e até "
                   f"{MAXIMO_DA_CAPA} caracteres contando os espaços "
                   "(ex.: \"Aquecedor de mamadeira\", \"Serra mármore\", \"Caixa de som com luzes\"); a vantagem "
                   "que o vídeo mostra só entra depois do nome, se ainda couber (ex.: \"Mop giratório que "
                   "seca\"); nunca o nome de uma marca, só o nome genérico;\n")
# A frase do começo do vídeo, no lugar do nome e da vantagem na tela: a que mais prende quem rola o feed é a de
# curiosidade ou de emoção, nos primeiros segundos (curso 4, aulas 12 e 13: "Todo mundo pergunta onde comprei"), com
# a chamada para comprar no fim, como antes. A IA a escreve vendo o vídeo, com as regras de sempre (sem marca, sem
# prometer o que o vídeo não mostra). O nome e a vantagem continuam no pedido: a capa e a frase dela os usam.
# Escolha do Rafael (30/11/2026, P343 2): DECISOES.md, Shopee Vídeo.
_GANCHO_NO_PROMPT = ("- \"gancho\": a frase do começo do vídeo, para prender quem está rolando o feed: 1 frase curta "
                     "de curiosidade ou de emoção sobre o que o vídeo mostra, com palavras suas (ex.: \"Todo mundo "
                     f"pergunta onde comprei\", \"Um detalhe simples muda a manhã\"), até {MAXIMO_DO_GANCHO} "
                     "caracteres;\n")
# A frase do começo nas fórmulas da aula 268 do curso 7 (P390 1, 12/12/2026): metade dos vídeos do robô (os da fonte)
# e do modo assistente (os do Rafael; os do grupo dos amigos, não) abre com "Achei na Shopee ..." (o achado) ou "POV:
# você ..." (a pessoa com o problema resolvido), e a outra metade com a frase de hoje (_GANCHO_NO_PROMPT), um e outro,
# pela vez na chave CHAVE_DA_FORMULA (tirar_a_vez_da_formula). A frase que a IA escreve fora da fórmula fica de fora
# da medição, e a vez da fórmula volta. O rascunho do robô guarda a vez (coluna abertura), e o checkup compara as
# visualizações (visualizacoes_shopee_video.comparar_a_abertura). Sem preço nem promoção, como sempre: o "baratinho"
# e o "precinho" da aula ficam de fora. Escolha do Rafael: DECISOES.md, Shopee Vídeo.
# A 3ª fórmula é a das duas falas (cena_da_frase.em_duas_falas): "Eu: ..." e, logo antes de o produto aparecer, "A Shopee:". E um
# vídeo não abre com a mesma fórmula do anterior dela quando a IA deu outra que serve (qual_formula, a_ultima_formula). Decisão do
# Claude pela P449 1 (26/12/2026): DECISOES.md, Shopee Vídeo.
METADE_COM_A_FORMULA = True
CHAVE_DA_FORMULA = "shopee_video_abertura"
COM_A_FORMULA, FRASE_DE_HOJE = "formula", "hoje"
_GANCHO_NA_FORMULA = (
    "- \"gancho\": a frase do começo do vídeo, para prender quem está rolando o feed, numa destas três fórmulas, a "
    "que combina com o produto e o vídeo: \"Achei na Shopee\" e o que o vídeo mostra, como um achado (ex.: \"Achei "
    "na Shopee o mop que torce\"); \"POV: você\" e a pessoa com o problema resolvido pelo produto (ex.: \"POV: você "
    "não torce mais pano\"); ou \"Eu:\" e a queixa de quem ainda não tem o produto, que aparece logo depois, como a "
    "resposta da Shopee (ex.: \"Eu: cansei de torcer pano na mão\"). Comece exatamente por \"Achei na Shopee\", por "
    "\"POV: você\" ou por \"Eu:\", com o resto em palavras "
    f"suas, até {MAXIMO_DO_GANCHO} caracteres no total, sem preço, desconto, promoção, \"baratinho\" nem "
    "\"precinho\";\n")


O_ACHADO, O_POV, AS_DUAS_FALAS = "achei na Shopee", "POV", "eu e a Shopee"


def qual_formula(gancho):
    """A fórmula da frase do começo: O_ACHADO ("Achei na Shopee"), O_POV ("POV: você"), AS_DUAS_FALAS ("Eu: ...") ou ""."""
    if cena_da_frase.em_duas_falas(gancho):
        return AS_DUAS_FALAS
    palavras = _sem_acento(gancho or "")
    return O_ACHADO if palavras[:3] == ["achei", "na", "shopee"] else O_POV if palavras[:2] == ["pov", "voce"] else ""


def na_formula(gancho):
    """A frase do começo numa das fórmulas da P390 1 (qual_formula)?"""
    return bool(qual_formula(gancho))


def a_ultima_formula():
    """A fórmula com que o último vídeo dela abriu (qual_formula), para o seguinte abrir com outra; "" sem ela."""
    return (db.ler_config(CHAVE_DA_FORMULA, {}) or {}).get("ultima") or ""


def tirar_a_vez_da_formula():
    """
    A vez da frase do começo do vídeo que vai ao ar (P390 1): COM_A_FORMULA ou FRASE_DE_HOJE, um e outro, começando
    pela fórmula; a vez anda uma casa. Sem o banco, a fórmula.
    """
    def andar(dados):
        vez = dados.get("vez") if dados.get("vez") in (COM_A_FORMULA, FRASE_DE_HOJE) else COM_A_FORMULA
        dados["vez"] = FRASE_DE_HOJE if vez == COM_A_FORMULA else COM_A_FORMULA
        return vez
    return db.atualizar_config(CHAVE_DA_FORMULA, andar) or COM_A_FORMULA


def devolver_a_vez_da_formula():
    """A vez da fórmula que não saiu (a IA escreveu fora dela, ou não respondeu) volta: o próximo vídeo vai com ela."""
    def voltar(dados):
        dados["vez"] = COM_A_FORMULA
    db.atualizar_config(CHAVE_DA_FORMULA, voltar)


def abertura_dos_textos(textos, formula):
    """
    A vez da frase do começo, pelos textos da IA (P390 1): na vez da fórmula (formula=True), COM_A_FORMULA só com a
    frase numa das fórmulas (na_formula); na de hoje, FRASE_DE_HOJE com a frase; "" sem ela (o nome abre o vídeo) ou
    com a frase fora da fórmula na vez dela: esses ficam de fora da medição.
    """
    gancho = (textos or {}).get("gancho") or ""
    if not gancho:
        return ""
    if formula:
        return COM_A_FORMULA if na_formula(gancho) else ""
    return FRASE_DE_HOJE
_CHAMADA_NO_PROMPT = ("- \"chamada\": uma frase curta para o fim do vídeo, com palavras suas, chamando para o "
                      f"produto anexado aqui embaixo, até {MAXIMO_DA_CHAMADA} caracteres, sem mandar para fora da "
                      "Shopee; quem vê compra tocando no produto, e a loja não é nossa: nunca escreva link, bio, site, "
                      "loja ou lojinha; depois de \"garanta o seu\" vem o produto, pelo nome que todo mundo usa (o relógio, a "
                      "mochila), nunca uma parte ou uma função dele;\n")
# Como cada texto é escrito, com a fórmula e sem ela (as duas metades da P390 1 seguem as mesmas regras): a palavra que
# todo mundo conhece no lugar da técnica (quem não sabe o que é um cueiro passa direto pelo vídeo dele), o que mais
# importa a quem compra no lugar de como o produto é, a frase que se fala em voz alta sem travar e nada de pressa
# inventada. Do curso 25, aula 318. Curta de propósito: nas amostras de 23/12, a regra comprida fez a IA passar do
# tamanho em 5 textos de 6 vídeos. Decisão do Claude pela P449 1 (23/12/2026): DECISOES.md, Shopee Vídeo.
_JEITO_NO_PROMPT = (
    "Como escrever cada texto: use a palavra que todo mundo conhece no lugar do nome técnico (ex.: \"pano de enrolar o "
    "bebê\", e não \"cueiro\"); na vantagem, entre o que o vídeo mostra, fale do que mais importa a quem compra, e não "
    "de como o produto é (ex.: \"Limpa o vidro sozinho\", e não \"Motor potente\"); leia cada frase em voz alta: a que "
    "trava é reescrita; e nada de pressa inventada (\"antes que acabe\", \"últimas unidades\").\n")
# Enquanto o cupom do vídeo vale (o frete grátis exclusivo para a compra feita pelo vídeo, sem valor mínimo, que o robô
# lê uma vez por dia em Meus Cupons), a chamada fala dele, sem prometer mais do que ele diz. É a única exceção à regra
# de não falar de promoção, e só na chamada. Escolha do Rafael (26/11/2026, P313 1): DECISOES.md, Shopee Vídeo.
_CUPOM_NA_CHAMADA = (
    "  Hoje quem compra pelo vídeo pode usar {cupom}: a \"chamada\" fala desse cupom, chamando para o produto "
    "anexado aqui embaixo (ex.: \"Frete grátis pelo vídeo\", \"Use o cupom de frete grátis\"), sem prometer mais do "
    "que o cupom diz: sem dizer que o frete é grátis para tudo, sempre ou para todos, e sem valor, desconto, prazo ou "
    "estoque. Só a chamada fala do cupom, e é a única exceção à regra de não falar de promoção abaixo; o nome, a "
    "vantagem e a capa seguem as regras.\n")
# O registro conta se a chamada falou do cupom pedido (ps.fala_do_cupom).
PROCESSO_DO_CUPOM_NA_CHAMADA = "edição do vídeo: cupom do vídeo na chamada"
# A cor principal do produto (P159 2), de uma lista fixa: cada nome tem um tom no CORES_DO_PRODUTO, e a IA diz o
# tom mais parecido com o do produto (P304 1). No produto de várias cores, a que mais aparece nele, sem o
# "colorido" (P179 1). E a 2ª cor que mais se destaca nele, de outra cor, para o fio e a faixa da capa quando a
# principal some no fundo da foto (P173).
_COR_NO_PROMPT = ("Diga também \"cor\", a cor que mais aparece no produto que o vídeo mostra, no tom mais "
                  "parecido com o dele, uma destas: "
                  + ", ".join(list(CORES_DO_PRODUTO) + list(CORES_DE_SEMPRE[:1]))
                  + "; mesmo quando ele tem várias cores, diga a que mais aparece nele. E \"cor_2\", a "
                  "segunda cor que mais se destaca no produto, da mesma lista, de outra cor (não um tom da mesma "
                  "cor da \"cor\"; vazio quando ele é de uma cor só).\n")
# A música de fundo que combina com o vídeo, se ele for ao ar sem o som dele (P241 1): uma das nossas, pelo clima.
_MUSICA_NO_PROMPT = ("Diga também \"musica\", a música de fundo que combina com o vídeo se ele for ao ar sem o som "
                     "dele, uma destas: " + "; ".join(f"{nome} ({clima})" for nome, clima in CLIMA_DAS_MUSICAS.items())
                     + ".\n")
# Se o vídeo já tem música: a nossa só entra, baixinha, no que não tem nenhuma (P447 1).
_TEM_MUSICA_NO_PROMPT = ("E \"tem_musica\": true se já há música tocando no som do vídeo, mesmo baixinha por baixo da "
                         "fala; false se não há música nenhuma nele.\n")
_REGRAS_NO_PROMPT = ("Regras da Shopee Vídeo: nada de nome, logo ou slogan de marca; nada que o vídeo não mostre; "
                     "sem preço, desconto, promoção, emoji ou hashtag. Escreva com a ortografia e a acentuação "
                     "certas do português do Brasil e confira cada palavra antes de responder.\n")
# As marcas que a IA vê, para o servidor conferir que nenhuma entrou nos nossos textos (_sem_marca_nos_textos).
_MARCAS_NO_PROMPT = (
    "Diga também as marcas do produto: \"marcas\", a lista dos nomes de marca, de linha ou de coleção dele que aparecem "
    "no nome aqui em cima, na embalagem ou no vídeo, um por item, só o nome próprio, sem as palavras do tipo do "
    "produto; [] sem nenhuma. Nenhum desses nomes entra nos textos.\n")
_FALAS_NO_PROMPT = (
    "Diga também onde alguém fala no vídeo (voz de gente, também a de quem narra sem aparecer; não música): "
    "\"falas\", a lista dos trechos em segundos desde o começo do vídeo, como [[início, fim], ...]; [] se ninguém "
    "fala.\n"
)
# O que o criador pôs por cima do vídeo é só o que ele acrescentou na edição, nunca o que foi
# filmado: no rascunho dos fones de 02/11, a IA contou como coisa do criador no canto da nossa
# miniatura o nome escrito na capa de uma revista em cima da mesa, e a miniatura saiu (P81).
_O_QUE_FOI_FILMADO_NAO_CONTA = (
    "Nas perguntas abaixo sobre o que o próprio vídeo pôs por cima da imagem, só conta o que foi acrescentado "
    "por cima na edição do vídeo (legenda, título, frase, figurinha, foto ou quadro); as coisas filmadas, que "
    "fazem parte da cena, como o produto, a embalagem, uma caixa, um livro, uma revista ou a tela de um celular, "
    "e o que está escrito nelas, nunca contam.\n"
)
# Os lugares em que os nossos textos não cobrem o produto nem o rosto de alguém, na maior parte do
# vídeo, do melhor para o pior, com o alto dos dois lados (a miniatura pode ir ao outro canto, P213 1).
# Os nossos textos ficam sempre no alto do lado oposto ao da miniatura (P220 1): sem os lugares de cada
# momento (_LUGARES_NOS_MOMENTOS_NO_PROMPT), o texto só entra quando esse alto está nesta lista (P47). O que o
# criador pôs por cima do vídeo fica para a pergunta de onde e quando (_POR_CIMA_NO_PROMPT): o texto que, no
# tempo dele, cobriria uma dessas coisas não aparece (P212 1 e P220 1: no vídeo da garrafinha, o nome e a
# chamada tinham ficado em cima das frases do criador no alto). Os quadros e as fotos do criador também
# contam (P82). DECISOES.md, Shopee Vídeo.
_LUGAR_NO_PROMPT = (
    "Diga em que lugares os textos podem ficar sem cobrir o produto nem o rosto de alguém, na maior parte do "
    "vídeo: \"lugares\", a lista dos lugares livres, do melhor para o pior, entre estes: \"alto_esquerda\" (no "
    "topo, à esquerda, até uns 65% da largura, entre uns 12% e 22% da altura), \"alto_direita\" (no topo, à "
    "direita, a partir de uns 35% da largura, na mesma altura), \"meio\" (centralizado, entre uns 27% e 36% da "
    "altura), \"esquerda\" (perto da borda esquerda, até uns 40% da largura, entre uns 31% e 45% da altura) e "
    "\"direita\" (o mesmo, perto da borda direita); [] se todos cobrem o produto ou um rosto. Aqui não contam as "
    "fotos, quadros e textos que o próprio vídeo pôs por cima da imagem: diga onde e quando eles aparecem na "
    "pergunta deles, abaixo.\n"
)
# O produto e as pessoas se mexem: o lugar livre na maior parte do vídeo pode estar em cima do produto na hora
# de um texto (no vídeo do celular de 13/11, a vantagem e a chamada ficaram em cima do celular, que a pessoa
# mexia na mão). A IA recebe os momentos em que os nossos textos entram (momentos_dos_textos, os mesmos do
# horarios_dos_textos) e diz os lugares livres do produto e do rosto em cada um; o texto cujo lugar fixo, o
# alto, não está livre no momento dele não aparece (_letreiros). Escolha do Rafael (13/11, P220 1):
# DECISOES.md, Shopee Vídeo.
_LUGARES_NOS_MOMENTOS_NO_PROMPT = (
    "Os textos da tela (a frase do começo, a vantagem e a chamada) entram um de cada vez, nestes momentos do vídeo: "
    "{momentos} (em segundos desde o começo do vídeo). Como o produto e as pessoas se mexem, diga também, para "
    "cada um desses momentos, na mesma ordem, os lugares da lista acima que ficam livres do produto e do rosto de "
    "alguém durante todo aquele momento, do melhor para o pior: \"lugares_nos_momentos\", uma lista com a lista "
    "de lugares de cada momento, como {exemplo}; [] no momento em que todos cobrem o produto ou um rosto.\n"
)
EXEMPLO_DOS_MOMENTOS = [["alto_esquerda", "meio"], ["esquerda"], ["alto_esquerda"]]
# Vídeo que já tem texto próprio na tela na maior parte do tempo vai sem as nossas legendas
# (escolha do Rafael, P52). A IA diz os trechos em que o texto do criador aparece, e a conta do
# tempo é feita aqui (parte_com_texto_proprio): no rascunho dos fones de 02/11, ela tinha dito
# que o texto ficava na maior parte do tempo, e as duas frases do criador só apareciam nos
# últimos 5 s de 26. O texto dentro das fotos e quadros do produto que o criador pôs por cima
# (as cores, a quantidade) não conta: é a miniatura dele, como a nossa (escolha do Rafael,
# 29/10, P82). DECISOES.md, Shopee Vídeo.
_TEXTO_NO_VIDEO_NO_PROMPT = (
    "Diga também em que trechos o próprio vídeo mostra texto escrito por cima da imagem, como legenda, título ou "
    "frase (não contam marca d'água, nome do perfil, o que está escrito no produto ou na embalagem, nem o texto "
    "dentro das fotos e quadros do produto que o vídeo pôs por cima, como as cores ou a quantidade): "
    "\"textos_do_video\", a lista dos trechos em que algum desses textos está na tela, cada um com o começo e o "
    "fim em segundos desde o começo do vídeo, como [{{\"inicio\": 0.0, \"fim\": 3.0}}]; [] se não há nenhum.\n"
)
# Onde e quando aparece cada coisa que o criador pôs por cima do vídeo, em qualquer parte da tela: os
# nossos textos desviam dela no momento em que ela está na tela (P212 1, _cobre_o_criador), e a
# miniatura, que fica lá o vídeo inteiro, de qualquer uma que passa pelo canto dela (P81 e P97,
# miniatura_no_video). A conta de cruzar é feita aqui: no print de 29/10, a legenda do criador,
# centralizada logo abaixo da barra de busca, passava por baixo da ponta da miniatura, e a IA tinha
# dito que o canto estava livre.
_POR_CIMA_NO_PROMPT = (
    "Diga também onde e quando aparecem, em qualquer parte da tela, as legendas, títulos, frases, fotos, quadros e "
    "figuras que o próprio vídeo pôs por cima da imagem (sem marca d'água, logo, nome do perfil nem as coisas "
    "filmadas): \"por_cima_do_video\", a lista com a parte da tela que cada um ocupa, em porcentagem da largura e "
    "da altura do vídeo, contando da borda esquerda e da borda de cima, e o começo e o fim, em segundos desde o "
    "começo do vídeo, do tempo em que ele fica na tela, como "
    "[{{\"esquerda\": 30, \"direita\": 70, \"topo\": 14, \"base\": 19, \"inicio\": 0.0, \"fim\": 3.0}}] (o que "
    "aparece em lugares diferentes entra uma vez em cada lugar, em qualquer momento do vídeo); [] se não há "
    "nenhum.\n"
)
# A nossa miniatura só entra quando o canto de cima à direita, onde ela fica, está livre do
# que o criador pôs por cima do vídeo: foto, quadro, texto ou figura (no vídeo da cortina de
# 29/10, ela cobriu a ponta da colagem das cores do criador). Marca d'água, logo e nome do
# perfil não contam. Ela fica lá o vídeo inteiro: o que passa por ela em qualquer momento
# conta. Escolha do Rafael (29/10, P81): DECISOES.md, Shopee Vídeo. Com a coisa do criador dita
# no lugar (_POR_CIMA_NO_PROMPT), a que fica logo abaixo do canto faz a miniatura diminuir em vez de
# sair (escolha do Rafael, 29/10, P97). E o mesmo do outro canto de cima: com o canto dela
# ocupado, ela vai para o outro, se ele estiver livre (escolha do Rafael, 12/11, P213 1).
_CANTO_NO_PROMPT = (
    "Diga também se o canto de cima {canto_no_prompt} do vídeo (de uns {canto_de}% a {canto_ate}% da largura e de "
    "uns 9% a 29% da altura) "
    "tem, em qualquer parte, foto, quadro, texto ou figura que o próprio vídeo pôs por cima da imagem, em "
    "qualquer momento (não contam marca d'água, logo nem nome do perfil; as coisas filmadas também não): "
    "\"canto_ocupado\", true ou false. E o mesmo do canto de cima {outro_canto_no_prompt} (de uns {outro_de}% a "
    "{outro_ate}% da largura, na mesma altura): \"outro_canto_ocupado\", true ou false.\n"
)
# As legendas da fala (P118): só a voz de gente falando em português, como foi dita; sem fala, só
# música ou canto, ou com a fala em outra língua, nenhuma. A narração de quem não aparece também é fala: no
# vídeo da sapateira (29/11), o locutor narrava do começo ao fim, e a IA respondeu que ninguém falava.
_LEGENDAS_NO_PROMPT = (
    "Escreva também as legendas do que é falado no vídeo (voz de gente falando, também a de quem narra sem "
    "aparecer: narração, locutor ou voz gerada por computador; não música nem canto), "
    "em português do Brasil, com a ortografia e a acentuação certas: \"legendas\", a lista dos trechos na ordem, "
    "cada um com o começo e o fim em segundos desde o começo do vídeo e o texto falado. O texto é exatamente o "
    "que foi dito, palavra por palavra, do começo ao fim da fala: sem resumir, sem encurtar, sem trocar palavras "
    "e sem pular nenhuma frase. Siga o áudio, não a imagem: cada frase dita entra uma vez, na ordem e no tempo "
    "em que foi dita, mesmo quando a imagem se repete. Um trecho por frase (ou pedaço de frase) dita de uma vez, "
    "do tamanho que for: as longas são divididas na tela. Como "
    "[{{\"inicio\": 0.0, \"fim\": 2.0, \"texto\": \"...\"}}]; [] se ninguém fala, se só tem música ou "
    "canto, ou se a fala não é em português. Diga também se o próprio vídeo já mostra o que as pessoas falam "
    "escrito na tela (legenda da fala): \"legenda_no_video\", true ou false.\n"
)
_FALAS_E_LUGAR_NO_PROMPT = (_FALAS_NO_PROMPT + _O_QUE_FOI_FILMADO_NAO_CONTA + _LUGAR_NO_PROMPT
                            + "{lugares_nos_momentos}" + _TEXTO_NO_VIDEO_NO_PROMPT + _POR_CIMA_NO_PROMPT
                            + _CANTO_NO_PROMPT + _LEGENDAS_NO_PROMPT)
# Os fatos de que sai a frase do começo, pedida depois numa pergunta só dela (_com_a_melhor_frase).
_FATOS_NO_PROMPT = (
    "Diga primeiro os fatos: \"mostra\", o que o vídeo mostra o produto fazendo, sem elogio, em até 25 palavras, e "
    "\"dor\", o incômodo do dia a dia de quem procura este produto, em até 15 palavras.\n")
# Os textos do vídeo que vai ao ar: o original, sem cortes (as falas só importam nas versões).
PROMPT_DOS_TEXTOS = (
    "Você vai ver um vídeo curto de um produto vendido na Shopee: {nome}.\n"
    + _FATOS_NO_PROMPT
    + "Escreva cinco textos curtos para a tela e a capa do vídeo, em português do Brasil:\n"
    + _NOME_NO_PROMPT
    + "- \"vantagem\": uma vantagem do produto que o próprio vídeo mostra (ex.: \"Mantém gelado o dia todo\"), "
    f"até {MAXIMO_DA_VANTAGEM} caracteres;\n"
    + _CAPA_NO_PROMPT
    + _GANCHO_NO_PROMPT
    + _CHAMADA_NO_PROMPT
    + "{cupom_na_chamada}"
    + _JEITO_NO_PROMPT + _REGRAS_NO_PROMPT + _MARCAS_NO_PROMPT + _COR_NO_PROMPT + _MUSICA_NO_PROMPT + _TEM_MUSICA_NO_PROMPT + cena_da_frase.NO_PROMPT
    + _O_QUE_FOI_FILMADO_NAO_CONTA + _LUGAR_NO_PROMPT
    + "{lugares_nos_momentos}" + _TEXTO_NO_VIDEO_NO_PROMPT + _POR_CIMA_NO_PROMPT + _CANTO_NO_PROMPT
    + _LEGENDAS_NO_PROMPT
    + "Responda só com o JSON: {{\"mostra\": \"...\", \"dor\": \"...\", \"nome\": \"...\", \"vantagem\": \"...\", "
    "\"capa\": [\"...\", \"...\", \"...\"], \"gancho\": \"...\", \"chamada\": \"...\", \"marcas\": [], "
    "\"cor\": \"...\", \"cor_2\": \"...\", \"musica\": \"...\", \"tem_musica\": false, \"cenas\": [\"...\"], "
    "\"lugares\": [\"alto_esquerda\", \"meio\"], "
    "{chave_dos_momentos}"
    "\"textos_do_video\": [], "
    "\"por_cima_do_video\": [], \"canto_ocupado\": false, \"outro_canto_ocupado\": false, \"legendas\": [], "
    "\"legenda_no_video\": false}}"
)

# Onde alguém fala, o vídeo fica inteiro e na velocidade normal: nada de corte, aceleração
# ou câmera lenta (escolha do Rafael, P45: o 1º exemplo cortou o começo da fala junto com a
# parte parada). Os trechos com fala vêm da IA, com esta folga de cada lado; sem a resposta
# dela, vale todo trecho com som acima de SILENCIO (pode ser música: na dúvida, não mexe).
FOLGA_DA_FALA = 0.3
SILENCIO = -40.0                    # dBFS


def janelas_com_fala(falas, duracao, volumes=()):
    """
    As janelas (de JANELA segundos) em que alguém fala: pelos trechos da IA (falas, [(início,
    fim)]) ou, sem eles (None), pelas janelas com som (volumes, dBFS por janela).
    """
    janelas = max(1, int(-(-duracao // JANELA))) if duracao > 0 else 0
    if falas is None:
        return frozenset(i for i, volume in enumerate(volumes) if i < janelas and volume > SILENCIO)
    protegidas = set()
    for inicio, fim in falas:
        for i in range(janelas):
            if i * JANELA < fim + FOLGA_DA_FALA and (i + 1) * JANELA > inicio - FOLGA_DA_FALA:
                protegidas.add(i)
    return frozenset(protegidas)


def ritmo(movimentos, duracao, por_segundo=QUADROS_DO_MOVIMENTO, com_fala=frozenset()):
    """
    [(início, fim, velocidade)] do vídeo remontado, pelo movimento de cada janela: parado
    de PARADO_QUE_SAI ou mais sai, calmo vai a ACELERADO, o resto a 1, e o segundo de mais
    ação em CAMERA_LENTA. As janelas com_fala ficam inteiras, a 1. Sem medição, o vídeo fica
    inteiro como está.
    """
    if duracao <= 0:
        return []
    if not movimentos:
        return [(0.0, duracao, 1.0)]
    janelas = max(1, int(-(-duracao // JANELA)))
    por_janela = round(por_segundo * JANELA)
    medidas, quietude = [], []
    for i in range(janelas):
        # A diferença j é a mudança que chega no quadro j+1: a janela i junta as que chegam
        # dentro dela.
        pedaco = sorted(movimentos[max(0, i * por_janela - 1):(i + 1) * por_janela - 1])
        if not pedaco:
            medidas.append(medidas[-1] if medidas else 0.0)
            quietude.append(quietude[-1] if quietude else 0.0)
            continue
        medidas.append(sum(pedaco) / len(pedaco))
        # A mediana não conta o salto de uma troca de cena: a janela que começa parada é parada.
        quietude.append(pedaco[len(pedaco) // 2])
    # Calmo ou ação pela média com as vizinhas (sem isso o ritmo troca a cada meio segundo);
    # parado pela janela mesmo, para o corte pegar o parado inteiro, até a borda.
    suave = [sum(medidas[max(0, i - 1):i + 2]) / len(medidas[max(0, i - 1):i + 2]) for i in range(janelas)]
    tipico = sorted(suave)[len(suave) // 2]
    parado, calmo = max(PARADO, PARADO_DO_TIPICO * tipico), CALMO_DO_TIPICO * tipico

    def tamanho(i):
        return min(JANELA, duracao - i * JANELA)

    tipo = ["fala" if i in com_fala else "parado" if quietude[i] < parado else "calmo" if suave[i] < calmo
            else "acao" for i in range(janelas)]
    # Parado curto não sai: fica como calmo.
    i = 0
    while i < janelas:
        fim = i
        while fim < janelas and tipo[fim] == "parado":
            fim += 1
        if fim > i and sum(tamanho(j) for j in range(i, fim)) < PARADO_QUE_SAI:
            tipo[i:fim] = ["calmo"] * (fim - i)
        i = max(fim, i + 1)
    lenta = set()
    if duracao >= VIDEO_COM_CAMERA_LENTA:
        quantas = max(1, round(SEGUNDOS_EM_CAMERA_LENTA / JANELA))
        acao = [i for i in range(janelas - quantas + 1) if all(tipo[j] == "acao" for j in range(i, i + quantas))]
        if acao:
            # Pela mediana: o salto de uma emenda não puxa a câmera lenta para ela.
            pico = max(acao, key=lambda i: sum(quietude[i:i + quantas]))
            lenta = set(range(pico, pico + quantas))

    def velocidades(cortar, acelerar):
        return [CAMERA_LENTA if i in lenta
                else (0.0 if cortar else ACELERADO if acelerar else 1.0) if tipo[i] == "parado"
                else ACELERADO if tipo[i] == "calmo" and acelerar else 1.0 for i in range(janelas)]

    def sem_trechos_curtos(vel):
        vel = list(vel)
        for _ in range(janelas):
            corridas, i = [], 0
            while i < janelas:
                fim = i
                while fim < janelas and vel[fim] == vel[i]:
                    fim += 1
                corridas.append((i, fim, vel[i]))
                i = fim
            mudou = False
            for n, (inicio, fim, v) in enumerate(corridas):
                if (v not in (1.0, ACELERADO) or sum(tamanho(j) for j in range(inicio, fim)) >= TRECHO_MINIMO
                        or any(tipo[j] == "fala" for j in range(inicio, fim))):
                    continue
                vizinhos = [corridas[k][2] for k in (n - 1, n + 1)
                            if 0 <= k < len(corridas) and corridas[k][2] in (1.0, ACELERADO)]
                if vizinhos:
                    vel[inicio:fim] = [vizinhos[0]] * (fim - inicio)
                    mudou = True
                    break
            if not mudou:
                return vel
        return vel

    def remontado(vel):
        return sum(tamanho(i) / v for i, v in enumerate(vel) if v)

    limite = min(duracao, max(MINIMO_DO_REMONTADO, duracao / 2))
    for cortar, acelerar in ((True, True), (False, True), (False, False)):
        vel = sem_trechos_curtos(velocidades(cortar, acelerar))
        if remontado(vel) >= limite - 1e-6:
            break
    trechos = []
    for i, v in enumerate(vel):
        inicio, fim = i * JANELA, i * JANELA + tamanho(i)
        if not v:
            continue
        if trechos and trechos[-1][2] == v and abs(trechos[-1][1] - inicio) < 1e-6:
            trechos[-1] = (trechos[-1][0], fim, v)
        else:
            trechos.append((inicio, fim, v))
    return trechos


def letreiro(texto, fundo=FUNDO_DOS_TEXTOS, largura_maxima=None, linhas_maximas=2, menor=None):
    """
    O texto da tela (PNG com fundo transparente, bytes): as letras numa caixa de cantos redondos,
    brancas ou pretas, as de mais contraste com o fundo (letra_que_contrasta: na caixa na cor do
    produto, P159 2), em até linhas_maximas linhas de até largura_maxima (padrão:
    LARGURA_DOS_TEXTOS), com a letra de LETRA_DOS_TEXTOS, que desce até a `menor` (padrão: a menor
    de LETRA_DOS_TEXTOS). As medidas são as da TELA, e a imagem sai no tamanho do arquivo (videos.px).
    """
    import io

    import matplotlib
    from PIL import Image, ImageDraw, ImageFont
    fonte_ttf = os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf")
    rascunho = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    maior, menor = LETRA_DOS_TEXTOS[0], menor or LETRA_DOS_TEXTOS[1]
    limite = largura_maxima or LARGURA_DOS_TEXTOS
    for tamanho in range(maior, menor - 1, -2):
        fonte = ImageFont.truetype(fonte_ttf, tamanho)
        linhas, linha = [], ""
        # Só o espaço comum separa as linhas: o espaço fixo não quebra.
        for palavra in [p for p in texto.split(" ") if p]:
            tentativa = f"{linha} {palavra}".strip()
            if not linha or rascunho.textlength(tentativa, font=fonte) <= limite:
                linha = tentativa
            else:
                linhas.append(linha)
                linha = palavra
        linhas.append(linha)
        if len(linhas) <= linhas_maximas and all(rascunho.textlength(t, font=fonte) <= limite for t in linhas):
            if _palavrinha_sozinha(linhas):
                # "GARANTA JÁ O / SEU": as linhas parecidas, que cabem na mesma letra, no lugar das cheias.
                linhas = _linhas_da_manchete([p for p in texto.split(" ") if p], lambda t: rascunho.textlength(t, font=fonte),
                                             limite, linhas_maximas) or linhas
            break
    dos_lados, em_cima = (videos.px(borda) for borda in BORDA_DOS_TEXTOS)
    altura_da_linha, fonte = videos.px(tamanho * 1.25), ImageFont.truetype(fonte_ttf, videos.px(tamanho))
    largura = round(max(rascunho.textlength(t, font=fonte) for t in linhas)) + 2 * dos_lados
    altura = altura_da_linha * len(linhas) + 2 * em_cima
    imagem = Image.new("RGBA", (largura, altura), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(imagem)
    desenho.rounded_rectangle((0, 0, largura - 1, altura - 1), radius=videos.px(22), fill=fundo)
    for i, texto_da_linha in enumerate(linhas):
        desenho.text((largura / 2, em_cima + altura_da_linha * (i + 0.5)), texto_da_linha, font=fonte,
                     fill=letra_que_contrasta(fundo), anchor="mm")
    saida = io.BytesIO()
    imagem.save(saida, format="PNG")
    return saida.getvalue()


def _palavrinha_sozinha(linhas):
    """A última linha ficou só com uma palavra curta, ou outra acabou numa palavra de ligação."""
    return len(linhas) > 1 and (" " not in linhas[-1].strip() and len(linhas[-1].strip(" ,.!?")) <= 4
                                or _ligacao_no_fim_da_linha(linhas))


def _linhas_da_manchete(palavras, medir, limite, linhas_maximas):
    """
    As linhas da manchete nesse tamanho de letra (medir(texto) → largura em px): numa linha, se cabe; senão, em
    até linhas_maximas linhas que cabem em limite, as de largura mais parecida (a mais larga a menor possível), sem
    acabar uma linha numa palavra de ligação, quando dá; None quando nenhuma divisão cabe.
    """
    import itertools
    texto = " ".join(palavras)
    if medir(texto) <= limite:
        return [texto]
    for quantas in range(2, min(linhas_maximas, len(palavras)) + 1):
        melhor, nota_melhor = None, None
        for cortes in itertools.combinations(range(1, len(palavras)), quantas - 1):
            pontas = (0,) + cortes + (len(palavras),)
            linhas = [" ".join(palavras[a:b]) for a, b in zip(pontas, pontas[1:])]
            larguras = [medir(linha) for linha in linhas]
            if max(larguras) > limite:
                continue
            ligacoes = sum(palavras[b - 1].lower().strip(",.!?") in PALAVRAS_DE_LIGACAO for b in cortes)
            nota = (ligacoes, max(larguras))
            if nota_melhor is None or nota < nota_melhor:
                melhor, nota_melhor = linhas, nota
        if melhor:
            return melhor
    return None


def _com_sombra(camada, raio, deslocamento, forca):
    """A camada (RGBA) com a sombra macia embaixo dela, da mesma forma, mais escura e borrada."""
    from PIL import Image, ImageFilter
    sombra = Image.new("RGBA", camada.size, (0, 0, 0, 0))
    sombra.putalpha(camada.getchannel("A").point(lambda v: v * forca // 255))
    sombra = sombra.filter(ImageFilter.GaussianBlur(raio))
    fundo = Image.new("RGBA", camada.size, (0, 0, 0, 0))
    fundo.alpha_composite(sombra, deslocamento)
    fundo.alpha_composite(camada)
    return fundo


def manchete_no_vidro(texto, largura_maxima=None, linhas_maximas=2):
    """
    A manchete (PNG com fundo transparente, bytes): as letras brancas no vidro escuro (VIDRO, P442 1), em até
    linhas_maximas linhas de até largura_maxima (padrão: LARGURA_DOS_TEXTOS), as de largura mais parecida
    (_linhas_da_manchete), no meio da caixa, com a letra de LETRA_DA_MANCHETE. O PNG tem MARGEM_DO_VIDRO em volta
    da caixa, para a sombra (_letreiro_no_lugar põe a caixa no lugar da de antes). As medidas são as da TELA, e a imagem
    sai no tamanho do arquivo (videos.px). O que vem depois de uma quebra de linha ("A Shopee:") fica na última linha, sozinho, e fora
    quando a frase precisa de todas elas.
    """
    import io

    from PIL import Image, ImageDraw, ImageFont
    rascunho = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    limite = largura_maxima or LARGURA_DOS_TEXTOS
    texto, _quebra, embaixo = texto.partition("\n")
    # Só o espaço comum separa as linhas: o espaço fixo não quebra.
    palavras = [p for p in texto.split(" ") if p]
    linhas = None
    for resto in ([embaixo], []) if embaixo and linhas_maximas > 1 else ([],):
        for tamanho in range(LETRA_DA_MANCHETE[0], LETRA_DA_MANCHETE[1] - 1, -2):
            fonte = ImageFont.truetype(FONTE_DA_MANCHETE, tamanho)
            linhas = _linhas_da_manchete(palavras, lambda t: rascunho.textlength(t, font=fonte), limite, linhas_maximas - len(resto))
            if linhas:
                linhas = linhas + resto
                break
        if linhas:
            break
    if not linhas:
        # Nem na menor letra cabe: a linha mais comprida passa um pouco do limite, como na caixa de antes.
        linhas = _linhas_da_manchete(palavras, lambda t: rascunho.textlength(t, font=fonte), float("inf"),
                                     linhas_maximas) or [" ".join(palavras)]
    px = videos.px
    passo, fonte = px(tamanho * 1.25), ImageFont.truetype(FONTE_DA_MANCHETE, px(tamanho))
    dos_lados, em_cima, m = px(FOLGA_DO_VIDRO[0]), px(FOLGA_DO_VIDRO[1]), px(MARGEM_DO_VIDRO)
    largura = round(max(rascunho.textlength(linha, font=fonte) for linha in linhas)) + 2 * dos_lados
    altura = passo * len(linhas) + 2 * em_cima
    vidro = Image.new("RGBA", (largura + 2 * m, altura + 2 * m), (0, 0, 0, 0))
    ImageDraw.Draw(vidro).rounded_rectangle((m, m, m + largura, m + altura), radius=px(20), fill=FUNDO_DO_VIDRO,
                                            outline=ARO_DO_VIDRO, width=px(2))
    imagem = _com_sombra(vidro, px(10), (0, px(4)), 110)
    letras = Image.new("RGBA", imagem.size, (0, 0, 0, 0))
    desenho = ImageDraw.Draw(letras)
    for i, linha in enumerate(linhas):
        desenho.text((m + largura / 2, m + em_cima + passo * (i + 0.5)), linha, font=fonte,
                     fill=(255, 255, 255, 255), anchor="mm")
    imagem.alpha_composite(_com_sombra(letras, px(4), (0, px(2)), 150))
    saida = io.BytesIO()
    imagem.save(saida, format="PNG")
    return saida.getvalue()


# A letra dos textos do momento (momentos_nos_vaos), a do vídeo da mochila que o Rafael preferiu (25/12): grossa e condensada,
# em CAIXA ALTA, branca com o contorno preto e a palavra forte na cor do produto, clara. Todos do mesmo tamanho no vídeo: o
# maior em que o mais comprido deles cabe em duas linhas. Com a miniatura à esquerda, do outro lado.
FONTE_DO_MOMENTO = os.path.join(PASTA_DA_MIDIA, "estilos", "letras", "Anton-Regular.ttf")
LETRA_DO_MOMENTO, LARGURA_DO_MOMENTO, X_DO_MOMENTO = (54, 38), 396, 56
CONTORNO_DO_MOMENTO, LINHA_DO_MOMENTO, FOLGA_DO_MOMENTO = 0.085, 1.30, 12      # em vezes a letra; e px do PNG em volta
COR_DA_FORTE = (255, 214, 64)           # no produto sem cor


def cor_do_momento(textos):
    """A cor (RGB) da palavra forte dos textos do momento: a 2ª cor do produto ou a dele, num tom claro e vivo; sem cor, o amarelo."""
    import colorsys
    for nome in (textos.get("cor_2"), textos.get("cor")):
        cor = VERMELHO_DO_DESTAQUE if nome == "vermelho" else cor_do_produto(nome)
        if cor and nome not in SEM_COR:
            matiz, saturacao, _brilho = colorsys.rgb_to_hsv(*(canal / 255 for canal in cor))
            return tuple(round(255 * canal) for canal in colorsys.hsv_to_rgb(matiz, min(max(saturacao, 0.45), 0.62), 1.0))
    return COR_DA_FORTE


def _linhas_do_momento(texto, tamanho, quantas=2):
    """As linhas do texto do momento nesse tamanho de letra (px da TELA), ou None quando ele não cabe em tantas."""
    from PIL import ImageFont
    medir = ImageFont.truetype(FONTE_DO_MOMENTO, tamanho).getlength
    return _linhas_da_manchete(texto.upper().split(), medir, LARGURA_DO_MOMENTO, quantas)


def tamanho_dos_momentos(momentos):
    """O maior tamanho de letra em que todos os textos do momento cabem em duas linhas; o menor, quando algum não cabe."""
    maior, menor = LETRA_DO_MOMENTO
    return next((tamanho for tamanho in range(maior, menor, -2)
                 if all(_linhas_do_momento(momento["texto"], tamanho) for momento in momentos)), menor)


def letreiro_do_momento(momento, tamanho, cor=COR_DA_FORTE):
    """O texto do momento em PNG (bytes), no tamanho de letra dos momentos do vídeo, com a palavra forte (momento["forte"]) na cor."""
    import io

    from PIL import Image, ImageDraw, ImageFont
    # O que nem na menor letra cabe em duas linhas vai em três.
    linhas = (_linhas_do_momento(momento["texto"], tamanho) or _linhas_do_momento(momento["texto"], tamanho, 3)
              or [momento["texto"].upper()])
    fortes = {"".join(filter(str.isalnum, palavra)) for palavra in str(momento.get("forte") or "").upper().split()}
    fonte, px = ImageFont.truetype(FONTE_DO_MOMENTO, videos.px(tamanho)), videos.px
    contorno, passo, folga = px(tamanho * CONTORNO_DO_MOMENTO), px(tamanho * LINHA_DO_MOMENTO), px(FOLGA_DO_MOMENTO)
    largura = round(max(fonte.getlength(linha) for linha in linhas))
    letras = Image.new("RGBA", (largura + 2 * folga, passo * len(linhas) + 2 * folga), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(letras)
    # O contorno de todas as palavras primeiro, para o de uma não cair em cima da outra.
    for so_o_contorno in (True, False):
        for i, linha in enumerate(linhas):
            x = folga + (largura - fonte.getlength(linha)) / 2
            for palavra in linha.split():
                forte = "".join(filter(str.isalnum, palavra)) in fortes
                desenho.text((x, folga + passo * (i + 0.5)), palavra, font=fonte, anchor="lm",
                             fill=(0, 0, 0, 255) if so_o_contorno else (*(cor if forte else (255, 255, 255)), 255),
                             **({"stroke_width": contorno, "stroke_fill": (0, 0, 0, 255)} if so_o_contorno else {}))
                x += fonte.getlength(palavra + " ")
    saida = io.BytesIO()
    _com_sombra(letras, px(5), (0, px(3)), 170).save(saida, format="PNG")
    return saida.getvalue()


def _momento_no_lugar(momento, tamanho, cor, lado=MINIATURA_A_DIREITA, desce=0):
    """
    (imagem, x, y) do texto do momento no alto, do lado oposto ao da miniatura (lado) ou, sem ela, no meio; desce: os px que ele desce
    junto com ela (miniatura_abaixo).
    """
    imagem = letreiro_do_momento(momento, tamanho, cor)
    x = X_DO_MOMENTO - FOLGA_DO_MOMENTO
    if lado == MINIATURA_A_ESQUERDA:
        x = TELA[0] - x - _medidas_do_png(imagem)[0]
    elif lado == SEM_MINIATURA:
        x = (TELA[0] - _medidas_do_png(imagem)[0]) // 2
    return imagem, x, LUGARES_DOS_TEXTOS[LUGAR_PADRAO][1] - FOLGA_DO_MOMENTO + desce


def letreiro_da_chamada(texto, largura_maxima=None, linhas_maximas=2):
    """
    A caixa da chamada para o produto (a última mensagem): vermelha, com o texto em CAIXA ALTA e a
    letra que desce até LETRA_MENOR_DA_CHAMADA. Escolha do Rafael (03/11, P140 2): DECISOES.md,
    Shopee Vídeo.
    """
    return letreiro(texto.upper(), FUNDO_DA_CHAMADA, largura_maxima, linhas_maximas, LETRA_MENOR_DA_CHAMADA)


# Palavra que não pode fechar o texto cortado: "amarração na" fica "amarração".
PALAVRAS_DE_LIGACAO = {"a", "o", "as", "os", "ao", "aos", "à", "às", "e", "ou", "de", "da", "do", "das", "dos",
                       "em", "na", "no", "nas", "nos", "com", "sem", "para", "pra", "por", "um", "uma", "que", "nossa",
                       "nosso", "nossas", "nossos", "pelo", "pela"}
# Nem o começo de uma palavra que a IA escreveu separada, nem o verbo que pede o resto: "Garanta o seu brinquedo anti", de
# "anti estresse", foi para a caixa vermelha de um exemplo de 27/12/2026, e "Toque no produto e garanta" sairia do mesmo jeito.
NAO_FECHAM_O_CORTE = PALAVRAS_DE_LIGACAO | {
    "anti", "super", "hiper", "ultra", "multi", "mini", "micro", "semi", "auto", "pré", "pós",
    "esse", "essa", "esses", "essas", "este", "esta", "estes", "estas", "desse", "dessa", "deste", "desta", "nesse", "nessa",
    "garanta", "leve", "pegue", "aproveite", "conheça", "veja", "confira", "tenha", "deixe", "escolha", "compre"}
POSSESSIVOS = {"seu", "sua", "seus", "suas", "meu", "minha", "meus", "minhas"}


def _pede_o_resto(palavras):
    """A última palavra do texto cortado pede outra depois dela? "Garanta o seu" já diz tudo; "garanta sua" e "para o seu", não."""
    fim = [palavra.lower().strip(",.-:") for palavra in palavras[-3:]]
    if fim[-1] in POSSESSIVOS:
        return fim[-2:-1] not in (["o"], ["a"], ["os"], ["as"]) or len(fim) < 3 or fim[0] in PALAVRAS_DE_LIGACAO
    return fim[-1] in NAO_FECHAM_O_CORTE


# O acento que a palavra não tem: num vídeo de protetor solar (01/01/2027), a pessoa diz que ele é "super fluido", e a legenda
# saiu "super fluído". A revisão da ortografia pela IA não passa pelas legendas da fala.
ACENTO_A_MAIS = {"fluído": "fluido", "fluída": "fluida", "gratuíto": "gratuito", "gratuíta": "gratuita", "ítem": "item",
                 "íten": "iten", "côco": "coco", "idéia": "ideia", "jóia": "joia", "bóia": "boia"}


def _sem_o_acento_a_mais(texto):
    """O texto sem o acento que a palavra não tem (ACENTO_A_MAIS), no singular e no plural, nas mesmas letras grandes ou pequenas."""
    import re

    def certa(achado):
        palavra, sem_ele = achado[0], ACENTO_A_MAIS[achado[0].lower()]
        return sem_ele.upper() if palavra.isupper() else sem_ele.capitalize() if palavra[0].isupper() else sem_ele
    return re.sub(r"\b(?:" + "|".join(ACENTO_A_MAIS) + r")(?=s?\b)", certa, texto, flags=re.I)


def _so_letras(texto, maximo):
    """
    O texto da IA só com letras, números e pontuação simples (a fonte não tem emoji), até
    `maximo` caracteres. Maior que isso, é cortado na última palavra inteira, sem terminar
    numa que pede outra depois dela (_pede_o_resto).
    """
    import re
    limpo = _sem_o_acento_a_mais(" ".join(re.sub(r"[^\w\s.,!?%/+\-:()]", " ", texto or "").split()))
    if len(limpo) <= maximo:
        return limpo
    palavras = limpo[:maximo].rsplit(" ", 1)[0].rstrip(" ,.-:").split()
    while palavras and _pede_o_resto(palavras):
        palavras.pop()
    return " ".join(palavras).rstrip(" ,.-:")


# As letras do português, com os acentos que ele tem: letra fora delas (um "ü", um "ñ") é palavra
# que a IA escreveu errado, e o texto não vai assim para a tela nem para a capa. Pedido do Rafael
# em 30/10: DECISOES.md, Shopee Vídeo.
LETRAS_DO_PORTUGUES = frozenset("abcdefghijklmnopqrstuvwxyzáàâãçéêíóôõúªº")
PROMPT_DA_ORTOGRAFIA = ("Corrija a ortografia e a acentuação deste texto curto em português do Brasil, sem mudar o "
                        "sentido nem acrescentar nada. Responda só com o texto corrigido, sem aspas:\n{texto}")
PROCESSO_DA_ORTOGRAFIA = "edição do vídeo: ortografia da IA"


def letras_fora_do_portugues(texto):
    """As letras do texto que não existem no português (ex.: ["ü"]), em ordem; [] quando todas existem."""
    return sorted({letra for letra in (texto or "").lower() if letra.isalpha() and letra not in LETRAS_DO_PORTUGUES})


def _texto_certo(texto, maximo):
    """
    O texto da IA limpo (_so_letras) e com as letras do português. Com letra que não existe
    nele, a IA reescreve só o texto, uma vez, com a ortografia certa; ainda errado, ou sem
    resposta, "": o texto sai, como quando a IA não o dá (a capa de sempre, uma legenda a menos).
    """
    import asyncio

    import api_gemini
    limpo = _so_letras(texto, maximo)
    if not limpo or not letras_fora_do_portugues(limpo):
        return limpo
    try:
        resposta = asyncio.run(api_gemini.gerar_texto_gemini(PROMPT_DA_ORTOGRAFIA.format(texto=limpo)))
    except Exception:
        resposta = ""
    corrigido = _so_letras(str(resposta or "").strip().strip('"\''), maximo)
    if corrigido and not letras_fora_do_portugues(corrigido):
        registro_processos.registrar("shopee_video", PROCESSO_DA_ORTOGRAFIA, "corrigida", "letra fora do português",
                                     ok=True)
        return corrigido
    registro_processos.registrar("shopee_video", PROCESSO_DA_ORTOGRAFIA, "texto tirado",
                                 "letra fora do português, sem a correção", ok=False)
    return ""


# A revisão de todos os textos de um vídeo, numa chamada só de texto, pega o erro feito só com
# letras do português (o acento que falta, a letra trocada), que a conferência das letras não vê.
# Pedido do Rafael em 30/10: DECISOES.md, Shopee Vídeo.
PROMPT_DA_REVISAO = (
    "Revise a ortografia, a acentuação e a concordância destes textos curtos em português do Brasil, que vão na tela ou na "
    "voz de um vídeo. Corrija só letras, acentos, palavras escritas errado e o plural ou o singular trocado (ex.: \"os fios "
    "parecem que nunca crescem\" vira \"os fios parece que nunca crescem\"): não mude o sentido, o jeito de falar nem o \"pra\", "
    "não troque palavra certa, não acrescente nem tire nada. Responda só com o mesmo JSON, as mesmas chaves e os textos "
    "revisados, e mais a chave \"sem_sentido\": a lista das chaves dos textos que, lidos sozinhos na tela, ninguém entende, "
    "porque a frase foi cortada no meio ou as palavras não combinam (ex.: \"Garanta o seu brinquedo anti\", \"Cores intensas "
    "com acabamento\", \"Fechando o teste com cheiro\", \"Garanta o seu toque inteligente\", porque ninguém compra um toque). "
    "Gíria, piada, exagero e frase curta de quem conversa têm sentido e não entram nela; sem nenhum, []:\n{textos}")
# Com mais de um em cada três sem sentido, é a IA que não entendeu o pedido: ficam todos.
SEM_SENTIDO_DEMAIS = 3
# A revisão que muda mais que a ortografia (outra frase, palavra a mais ou a menos, texto cortado)
# não vale: fica o texto como a IA o deu.
PARECIDO_NA_REVISAO = 0.8
MAXIMOS_DOS_TEXTOS = {"nome": MAXIMO_DO_NOME, "vantagem": MAXIMO_DA_VANTAGEM, "chamada": MAXIMO_DA_CHAMADA,
                      "capa": MAXIMO_DA_CAPA, "gancho": MAXIMO_DO_GANCHO}


def _so_ortografia(antes, depois, maximo):
    """O texto revisado (depois) quando a revisão mexeu só na ortografia de antes; "" quando não."""
    import difflib
    revisado = _so_letras(depois, 10 ** 6)
    if (not revisado or revisado == antes or letras_fora_do_portugues(revisado) or len(revisado) > maximo
            or abs(len(revisado.split()) - len(antes.split())) > 1
            or difflib.SequenceMatcher(None, antes.lower(), revisado.lower()).ratio() < PARECIDO_NA_REVISAO):
        return ""
    return revisado


def _revisar_ortografia(textos):
    """
    Revisa pela IA, numa chamada só, os textos da tela (a frase do começo, o nome, a vantagem e a chamada, também os
    das versões) e troca cada um pelo revisado quando a revisão mexeu só na ortografia; a vantagem que ninguém entende
    sai, e a chamada dá lugar à de reserva. Sem resposta, os textos ficam como vieram. Muda textos e o devolve.
    """
    lugares = [(textos, chave, MAXIMOS_DOS_TEXTOS[chave]) for chave in MAXIMOS_DOS_TEXTOS if textos.get(chave)]
    lugares += [(versao, chave, MAXIMOS_DOS_TEXTOS[chave]) for versao in textos.get("versoes") or []
                for chave in ("vantagem", "chamada") if versao.get(chave)]
    for i in revisar_lugares(lugares):
        lugar, chave, _maximo = lugares[i]
        # A frase do começo e a da capa têm as conferências delas, e o nome não sai: aqui, só a vantagem e a chamada.
        if chave in ("vantagem", "chamada"):
            lugar[chave] = CHAMADA_DE_RESERVA if chave == "chamada" else ""
    return textos


def revisar_lugares(lugares):
    """
    A revisão da ortografia de uma lista de textos curtos [(onde fica, a chave, o maior tamanho)], numa chamada só à IA:
    cada um é trocado no lugar dele quando ela mexeu só na ortografia. Também os textos dos estilos (estilos_da_edicao).
    Devolve os números, na lista, dos que ninguém entende (a frase cortada no meio), para quem chamou tirar; [] sem nenhum.
    """
    import asyncio
    import json
    import re

    import api_gemini
    if not lugares:
        return []
    pedido = json.dumps({f"t{i}": lugar[chave] for i, (lugar, chave, _m) in enumerate(lugares)}, ensure_ascii=False)
    try:
        resposta = asyncio.run(api_gemini.gerar_texto_gemini(PROMPT_DA_REVISAO.format(textos=pedido)))
        achado = re.search(r"\{.*\}", resposta or "", re.S)
        revisados = json.loads(achado.group(0)) if achado else {}
    except Exception:
        revisados = {}
    if not isinstance(revisados, dict) or not revisados:
        registro_processos.registrar("shopee_video", PROCESSO_DA_ORTOGRAFIA, "sem a revisão", "a IA não respondeu")
        return []
    corrigidos = 0
    for i, (lugar, chave, maximo) in enumerate(lugares):
        revisado = _so_ortografia(lugar[chave], str(revisados.get(f"t{i}") or ""), maximo)
        if revisado:
            lugar[chave] = revisado
            corrigidos += 1
    ditos = revisados.get("sem_sentido")
    sem_sentido = [i for i in range(len(lugares)) if f"t{i}" in ditos] if isinstance(ditos, list) else []
    contados = [f"{corrigidos} corrigido(s)" if corrigidos else "nada a corrigir"]
    if sem_sentido:
        demais = len(sem_sentido) * SEM_SENTIDO_DEMAIS > len(lugares)
        contados.append(f"{len(sem_sentido)} sem sentido" + ", demais: ficam" * demais)
        sem_sentido = [] if demais else sem_sentido
    registro_processos.registrar("shopee_video", PROCESSO_DA_ORTOGRAFIA, "revisada", "; ".join(contados), ok=True)
    return sem_sentido


def _resposta_da_ia(video, prompt):
    """O JSON que a IA respondeu vendo o vídeo (dict); {} quando ela não respondeu."""
    import asyncio
    import json
    import re

    import api_gemini
    try:
        resposta = asyncio.run(api_gemini.analisar_video_gemini(video, prompt))
    except Exception:
        return {}
    achado = re.search(r"\{.*\}", resposta or "", re.S)
    try:
        dados = json.loads(achado.group(0)) if achado else {}
    except ValueError:
        return {}
    return dados if isinstance(dados, dict) else {}


def _nome_lugar_e_falas(dados, duracao=0.0, momentos=()):
    """
    O nome, os lugares livres do produto e do rosto (P212 1; sem a lista, o lugar único) e os de cada momento dos
    nossos textos (momentos, os do pedido: "lugares_nos_momentos", P220 1), a cor do produto
    (P159 2) e a 2ª cor (P173), as falas, se o vídeo já tem texto próprio na tela na maior parte do tempo (pelos
    trechos que a IA deu e a duracao do vídeo, em segundos; com a parte do tempo em "parte_com_texto"), onde e
    quando o criador pôs coisa por cima ("por_cima", P212 1) e se o canto da nossa miniatura e o outro canto de
    cima têm coisa dele (P81 e P213 1), da resposta da IA, só os que vieram certos.
    """
    textos = {}
    nome = _texto_certo(str(dados.get("nome") or ""), MAXIMO_DO_NOME)
    if nome:
        textos["nome"] = nome
    # A lista de lugares (P212 1); sem ela, o lugar único, se veio.
    lugares = _lugares_da_ia(dados.get("lugares"))
    if lugares is not None:
        textos["lugares"] = lugares
    elif dados.get("lugar") in LUGARES_DOS_TEXTOS or dados.get("lugar") == SEM_LUGAR:
        textos["lugar"] = dados["lugar"]
    nos_momentos = _lugares_da_ia_nos_momentos(dados.get("lugares_nos_momentos"), momentos)
    if nos_momentos is not None:
        textos["lugares_nos_momentos"] = nos_momentos
    cor = " ".join(str(dados.get("cor") or "").lower().split())
    if cor in CORES_DO_PRODUTO or cor in CORES_DE_SEMPRE:
        textos["cor"] = cor
    # A 2ª cor (P173): da lista, sem o "colorido", e diferente da principal.
    segunda = " ".join(str(dados.get("cor_2") or "").lower().split())
    if segunda != textos.get("cor") and (segunda in CORES_DO_PRODUTO or segunda == CORES_DE_SEMPRE[0]):
        textos["cor_2"] = segunda
    musica = musica_da_ia(dados.get("musica"))
    if musica:
        textos["musica"] = musica
    for chave in ("canto_ocupado", "outro_canto_ocupado", "tem_musica"):
        if isinstance(dados.get(chave), bool):
            textos[chave] = dados[chave]
    trechos = _trechos_com_texto(dados.get("textos_do_video"))
    parte = parte_com_texto_proprio(trechos, duracao) if trechos is not None else None
    if parte is not None:
        textos["texto_no_video"] = parte > PARTE_COM_TEXTO_PROPRIO
        textos["parte_com_texto"] = round(parte, 2)
    # Onde e quando (P212 1); sem a lista nova, a de antes, só do alto e sem o tempo.
    por_cima = (_por_cima_do_video(dados["por_cima_do_video"]) if isinstance(dados.get("por_cima_do_video"), list)
                else _por_cima_no_alto(dados.get("por_cima_no_alto")))
    if por_cima:
        textos["por_cima"] = por_cima
    falas = _falas(dados.get("falas"))
    if falas is not None:
        textos["falas"] = falas
    legendas = _legendas(dados.get("legendas"))
    if legendas is not None:
        textos["legendas"] = legendas
    if isinstance(dados.get("legenda_no_video"), bool):
        textos["legenda_no_video"] = dados["legenda_no_video"]
    return textos


def musica_da_ia(bruta):
    """
    A música de fundo que a IA escolheu para o vídeo (P241 1): o nome de uma das MUSICAS, pela 1ª palavra da
    resposta, sem acento nem maiúscula (ela pode repetir o clima depois); "" quando não é nenhuma delas.
    """
    palavras = _sem_acento(str(bruta or ""))
    for nome, _arquivo in MUSICAS:
        if palavras and palavras[0] == _sem_acento(nome)[0]:
            return nome
    return ""


def _lugares_da_ia(bruto):
    """
    Os lugares livres do produto e do rosto que a IA deu (LUGARES_DA_IA), na ordem dela e sem repetir; [] quando
    ela disse que nenhum está livre (P47); None quando a lista não veio ou veio só com nomes que não existem.
    """
    if not isinstance(bruto, list):
        return None
    lugares = []
    for lugar in bruto:
        if lugar in LUGARES_DA_IA and lugar not in lugares:
            lugares.append(lugar)
    return lugares if lugares or not bruto else None


# Os nossos textos na tela, um de cada vez, cada um na sua parte do vídeo (horarios_dos_textos): no começo, a frase
# de curiosidade ou emoção, no lugar do nome (P343 2); no meio, a vantagem que o vídeo mostra, a 2ª manchete; no fim,
# a chamada para o produto, como antes. A frase e a vantagem vão no vidro (manchete_no_vidro). Escolhas do Rafael
# (30/11/2026, P343 2, e 21/12/2026, P442 1): DECISOES.md, Shopee Vídeo.
PARTES_DOS_TEXTOS = ("gancho", "vantagem", "chamada")
# Como os pedidos à IA chamam cada um, nos momentos deles (_momentos_no_prompt).
NOMES_DAS_PARTES = {"gancho": "a frase do começo", "vantagem": "a vantagem", "chamada": "a chamada"}
# A marca dos textos feitos desde a P442 1 (textos_da_tela e textos_das_versoes): a vantagem no meio e as manchetes
# no vidro. Os rascunhos de antes dela, no Editar ✏️, ficam como saíram (o meio vazio e a caixa de antes), porque a
# IA disse os lugares só dos momentos deles.
CHAVE_DAS_MANCHETES = "manchetes"
MANCHETES_NO_VIDRO = "vidro"


def manchetes_no_vidro(textos):
    """Os textos são dos feitos desde a P442 1 (a vantagem no meio e as manchetes no vidro)?"""
    return (textos or {}).get(CHAVE_DAS_MANCHETES) == MANCHETES_NO_VIDRO


def momentos_dos_textos(duracao, textos=None):
    """
    [(início, fim)], em segundos, em que os nossos textos entram num vídeo de duracao segundos (os mesmos do
    horarios_dos_textos, pelas PARTES_DOS_TEXTOS: o da frase do começo, o da vantagem e o da chamada, P442 1), para a
    IA dizer os lugares livres do produto e do rosto em cada um (P220 1); [] sem a duração. Com os textos, pelas
    partes deles (partes_na_tela): os rascunhos de antes da P343 2 têm os 3 momentos do nome, da vantagem e da
    chamada, e os de antes da P442 1, os 2 da frase do começo e da chamada.
    """
    if not duracao:
        return []
    partes = PARTES_DOS_TEXTOS if textos is None else partes_na_tela(textos)
    return [(inicio, fim) for _texto, inicio, fim in horarios_dos_textos(list(partes), duracao)]


def partes_na_tela(textos):
    """
    (começo, meio, fim): os nossos textos de cada parte do vídeo, na ordem (_letreiros). No começo, a frase de
    curiosidade ou emoção ("gancho"; a IA respondeu sem ela, o nome), no meio a vantagem (P442 1; sem ela, a parte
    do meio vazia, None, e a chamada continua no fim) e, no fim, a chamada (P343 2). Os rascunhos de antes da P442 1
    (sem a marca manchetes_no_vidro), no Editar ✏️, ficam com o meio vazio, e os de antes da P343 2 (sem a chave
    "gancho"), com o nome, a vantagem e a chamada que guardaram, como saíram. Com os textos do momento
    (textos["momentos"]), o meio fica com eles, e a vantagem não entra. A frase em duas falas ("Eu: ...") leva a resposta na linha
    de baixo (cena_da_frase.com_a_resposta).
    """
    if "gancho" not in textos:
        return textos.get("nome", ""), textos.get("vantagem", ""), textos.get("chamada", "")
    no_vidro, comeco = manchetes_no_vidro(textos), textos.get("gancho") or textos.get("nome", "")
    meio = (textos.get("vantagem") or None) if no_vidro and not textos.get("momentos") else None
    return cena_da_frase.com_a_resposta(comeco) if no_vidro else comeco, meio, textos.get("chamada", "")


# No vídeo em que ninguém fala, a edição normal leva, no lugar da vantagem do meio, um texto curto na hora de cada coisa: a
# historinha de quem comprou, que a IA escreve com os quadros de cada momento na mão, como no Dinâmico
# (estilos_da_edicao.textos_da_normal): {"inicio", "fim", "texto", "forte"}. No lugar dos nossos textos, um de cada vez, só
# nos vãos da frase do começo e da chamada; o que, na hora dele, cobriria o produto, um rosto ou o que o criador pôs por cima
# não entra, como os outros (P220 1). O jeito e a letra (letreiro_do_momento) do vídeo que o Rafael preferiu em 25/12:
# DECISOES.md, Shopee Vídeo.
FICA_O_DO_MOMENTO, MINIMO_DO_DO_MOMENTO, ENTRE_OS_TEXTOS = 3.2, 1.3, 0.25      # s
PROCESSO_DOS_TEXTOS_DO_MOMENTO = "edição do vídeo: textos do momento na normal"
COM_OS_DO_MOMENTO, SEM_OS_DO_MOMENTO = "com a historinha", "a vantagem no lugar"


def momentos_nos_vaos(momentos, ocupados, duracao):
    """
    Os textos do momento que cabem entre os ocupados ([(início, fim)], a frase do começo e a chamada), com ENTRE_OS_TEXTOS de
    folga e o "inicio" e o "fim" em que cada um fica na tela: até FICA_O_DO_MOMENTO, e o que ficaria menos de
    MINIMO_DO_DO_MOMENTO, ou menos do que leva para ler (estilos_da_edicao.letras_no_tempo), sai. Os da caixinha no lugar do título do
    criador ("na_caixinha") já vêm com o tempo certo (caixinha_do_titulo.textos_dela).
    """
    import estilos_da_edicao
    momentos, prontos = sorted(momentos or (), key=lambda m: m["inicio"]), []
    for n, momento in enumerate(momentos):
        inicio, fim = max(0.0, float(momento["inicio"])), min(float(momento["fim"]), duracao - 0.1)
        if n + 1 < len(momentos):
            fim = min(fim, float(momentos[n + 1]["inicio"]) - ENTRE_OS_TEXTOS)
        for comeco, termino in ocupados:
            if inicio < termino + ENTRE_OS_TEXTOS and fim > comeco - ENTRE_OS_TEXTOS:
                # O texto fica do lado do vão em que sobra mais dele.
                antes, depois = comeco - ENTRE_OS_TEXTOS - inicio, fim - termino - ENTRE_OS_TEXTOS
                inicio, fim = (inicio, comeco - ENTRE_OS_TEXTOS) if antes >= depois else (termino + ENTRE_OS_TEXTOS, fim)
        if momento.get("na_caixinha"):
            prontos.append(dict(momento, inicio=round(inicio, 2), fim=round(fim, 2)))
        elif fim - inicio >= MINIMO_DO_DO_MOMENTO and len(momento["texto"]) <= estilos_da_edicao.letras_no_tempo(fim - inicio):
            prontos.append(dict(momento, inicio=round(inicio, 2), fim=round(min(fim, inicio + FICA_O_DO_MOMENTO), 2)))
    return prontos


def _tempos_das_partes(textos, duracao, na_cena=False):
    """[(início, fim)] da frase do começo e da chamada no vídeo; com a frase na cena de antes dele (na_cena), só da chamada."""
    comeco, meio, fim = partes_na_tela(textos)
    return [(de, ate) for _texto, de, ate in horarios_dos_textos([None if na_cena else comeco or None, meio, fim or None], duracao)]


def tem_texto_na_tela(textos):
    """Algum dos nossos textos da tela veio (partes_na_tela)?"""
    return any(partes_na_tela(textos))


def _lugares_da_ia_nos_momentos(bruto, momentos):
    """
    [[início, fim, [lugares]]]: os lugares livres do produto e do rosto que a IA deu para cada momento dos nossos
    textos (momentos: [(início, fim)], os do pedido), na ordem dela e sem repetir (_lugares_da_ia); [] num momento
    em que nenhum está livre. None sem os momentos, quando a lista não veio, veio com outro número de momentos ou
    com um momento só de nomes que não existem: vale a lista do vídeo todo.
    """
    if not momentos or not isinstance(bruto, list) or len(bruto) != len(momentos):
        return None
    nos_momentos = []
    for (inicio, fim), lugares in zip(momentos, bruto):
        lugares = _lugares_da_ia(lugares)
        if lugares is None:
            return None
        nos_momentos.append([inicio, fim, lugares])
    return nos_momentos


def _no_lado(lugares, lado):
    """
    Os lugares da IA (LUGARES_DA_IA) com a miniatura no lado (o deste vídeo, que pode ser o outro canto, P213 1):
    o alto do lado oposto ao dela vira o "alto", e o do lado dela fica de fora; sem a miniatura, os textos vão no meio do
    alto, que só está livre com os dois lados livres.
    """
    alto = "alto_direita" if lado == MINIATURA_A_ESQUERDA else "alto_esquerda"
    if lado == SEM_MINIATURA and "alto_direita" not in lugares:
        alto = None
    return ["alto" if lugar == alto else lugar for lugar in lugares if lugar == alto or lugar in LUGARES_DOS_TEXTOS]


def lugares_dos_textos(textos, lado=MINIATURA_A_DIREITA):
    """
    Os lugares livres do produto e do rosto na maior parte deste vídeo (LUGARES_DOS_TEXTOS), do melhor para o
    pior, pela lista da IA ("lugares", P212 1), com a miniatura no lado (_no_lado); nos rascunhos guardados antes
    da P212 1, o lugar único que a IA deu. [] quando nenhum fica livre (P47); None quando a IA não disse.
    """
    if "lugares" in textos:
        return _no_lado(textos["lugares"], lado)
    if textos.get("lugar") == SEM_LUGAR:
        return []
    return [textos["lugar"]] if textos.get("lugar") in LUGARES_DOS_TEXTOS else None


def lugares_nos_momentos(textos, lado=MINIATURA_A_DIREITA):
    """
    [(início, fim, [lugares])]: os lugares livres do produto e do rosto no momento de cada texto nosso, pela IA
    ("lugares_nos_momentos", P220 1), com a miniatura no lado (_no_lado). None sem eles (os rascunhos de antes,
    ou a IA não respondeu): vale a lista do vídeo todo (lugares_dos_textos).
    """
    momentos = []
    for item in textos.get("lugares_nos_momentos") or ():
        try:
            inicio, fim, lugares = float(item[0]), float(item[1]), item[2]
        except (TypeError, ValueError, IndexError):
            return None
        if not isinstance(lugares, (list, tuple)):
            return None
        momentos.append((inicio, fim, _no_lado(lugares, lado)))
    return momentos or None


def lugar_dos_textos(textos):
    """
    O lugar das nossas legendas: sempre o alto, ao lado da miniatura, em todo vídeo (escolha do Rafael, 13/11,
    P220 1; com a miniatura à esquerda, o alto passa para a direita: _letreiro_no_lugar), e nenhum quando o
    vídeo já tem texto próprio na tela na maior parte do tempo (P52). Quais textos entram, pelo produto, o rosto
    e o que o criador pôs por cima na hora de cada um, _letreiros diz.
    """
    return SEM_LUGAR if textos.get("texto_no_video") else LUGAR_PADRAO


# A IA erra o lugar do produto e do rosto quando o diz em palavras, para os dois lados: no rascunho de 13/11 que o
# Rafael mostrou, ela deu o alto como ocupado pelo produto ou um rosto nos 3 momentos, e nenhum dos nossos textos
# entrou, com o alto livre no vídeo todo (pergunta dele: "Pq não veio legenda de incentivo?"); no post de 27/11 que
# ele mostrou, uma moça com os frascos na mão, ela deu o alto como livre, e os 3 textos ficaram em cima do rosto
# dela. Como a do canto da miniatura (_conferir_o_canto), uma 2ª pergunta confere todos os momentos dos nossos
# textos: ela vê os quadros de cada momento com o retângulo do texto daquele momento desenhado (caixas_do_alto) e
# diz só se ele cobre o produto ou um rosto. A resposta dela decide: livre em todos os quadros, o texto do momento
# entra; coberto, não aparece; sem a resposta, vale a 1ª (P220 1). DECISOES.md, Shopee Vídeo.
QUADROS_DO_ALTO = 3                     # quadros de cada momento conferido, espalhados nele
VEZES_DOS_QUADROS = 2                   # a resposta fora do formato é pedida de novo
# A folha de cada momento vai à IA em JPEG, com a cor inteira em cada ponto (sem a subamostragem), para o
# retângulo ficar nítido: uns 100 a 150 KB, um quinto do PNG.
QUALIDADE_DOS_QUADROS = 85
# O retângulo dos nossos textos no alto, com a miniatura à direita (x1, y1, x2, y2, em px do vídeo de 720x1280),
# com uma folga de uns 5 px: o maior texto mede uns 396 x 141 px a partir de LUGARES_DOS_TEXTOS["alto"] (o que
# não cabe em 2 linhas fica com 3, na letra menor).
CAIXA_DO_ALTO = (68, 150, 470, 296)
# A folga em volta do retângulo de cada texto (caixas_do_alto), em px: a caixa cresce um pouco no pulinho (P240 1).
FOLGA_DA_CAIXA_DO_ALTO = 6
VERMELHO_DA_CONFERENCIA = (255, 0, 0)
PROMPT_DO_ALTO = (
    "Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.\n"
    "Cada imagem é um momento do vídeo, com {quadros} quadros dele lado a lado. O retângulo vermelho é onde vai "
    "entrar {o_que} por cima do vídeo. Diga, para cada imagem, na ordem, se em algum dos quadros dela o "
    "retângulo vermelho fica em cima de alguma parte do produto ({nome}) ou de alguma parte do rosto de alguém (a "
    "testa, os olhos, o nariz, a boca ou o queixo). O fundo, a mesa, as mãos e as outras coisas da cena que não são "
    "o produto nem um rosto não contam.\n"
    "Diga também, para cada imagem, na mesma ordem, o que aparece dentro do retângulo, em até 6 palavras (\"dentro\"), e se ali só há um "
    "pedaço liso do produto (\"liso\"). O \"liso\" só é true quando, em todos os quadros da imagem, o produto é tão grande na cena que "
    "vai de um lado ao outro dela, como uma cortina, um tapete, uma colcha ou um tecido filmado de perto, e dentro do retângulo só "
    "aparece o pano ou a superfície dele, igual ao que há em volta, sem rosto, sem mão, sem a beirada do produto e sem nenhum detalhe "
    "dele (argola, trilho, barra, costura, botão, zíper, bolso, estampa ou letra). Na dúvida, false.\n"
    "Responda só com um JSON: {{\"cobre\": [true ou false para cada imagem, na ordem], \"dentro\": [o que há em cada uma], "
    "\"liso\": [true ou false para cada uma]}}"
)
# Quando o produto enche a tela (uma cortina, um tapete, uma colcha), o texto pode ir num pedaço liso dele, e nunca em cima de um rosto nem
# do detalhe que o vídeo mostra, como a argola ou a barra (escolha do Rafael de 26/12/2026, P472 1). A IA diz o que há no lugar do texto, e
# estas palavras dela o tiram do liso, mesmo com o "liso" dela. DECISOES.md, Shopee Vídeo.
NAO_E_LISO = re.compile(
    r"\b(?:rostos?|cabe[çc]as?|cabelos?|bocas?|olhos?|pesco[çc]os?|m[ãa]os?|dedos?|bra[çc]os?|pernas?|p[ée]s?|pessoas?|argolas?|ilh[óo]s|"
    r"ilhoses|trilhos?|var(?:ão|ões)|ganchos?|bainhas?|barras?|barrados?|beiradas?|bordas?|costuras?|bot(?:ão|ões)|z[íi]per(?:es)?|"
    r"bolsos?|al[çc]as?|golas?|mangas?|estampas?|estampad\w+|desenhos?|bordad\w+|letras?|textos?|palavras?|n[úu]meros?|logo\w*|marcas?|"
    r"etiquetas?|franjas?|la[çc]os?)\b", re.IGNORECASE)
UM_TEXTO_NOSSO, A_FOTO_DO_ANUNCIO = "um texto nosso", "uma foto pequena do anúncio"
# A seta some enquanto uma coisa que o criador pôs por cima passa pelo lugar dela (P218 1), pelo lugar que a IA dá, e ela às vezes erra o
# lugar ou toma por colado o que foi filmado: em 26/12/2026, a piscina ficou sem a seta os 11 s inteiros, com o texto do criador só no
# alto. Quando ela sumiria por SETA_SUMIDA_DEMAIS do vídeo, uma 2ª pergunta olha os quadros com o lugar dela marcado, como no alto dos
# textos. Decisão do Claude pela P449 1 (26/12/2026): DECISOES.md, Shopee Vídeo.
SETA_SUMIDA_DEMAIS, COISAS_CONFERIDAS = 0.4, 5
PROCESSO_DA_SETA = "edição do vídeo: seta conferida nos quadros"
PROMPT_DA_SETA = (
    "Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.\n"
    "Cada imagem é um momento do vídeo, com {quadros} quadros dele lado a lado. O retângulo vermelho é onde vai entrar uma seta nossa "
    "por cima do vídeo. Diga, para cada imagem, na ordem, se em algum dos quadros dela o retângulo vermelho encosta numa coisa que quem "
    "fez o vídeo colou por cima dele na edição: um texto, uma legenda, um emoji, uma foto, uma figura ou um botão. O que foi filmado "
    "não conta: o produto, o que está escrito ou desenhado nele ou na embalagem, as mãos, as pessoas, a mesa, o chão e o fundo.\n"
    "Responda só com um JSON: {{\"cobre\": [true ou false para cada imagem, na ordem]}}"
)
PROCESSO_DO_ALTO = "edição do vídeo: alto conferido nos quadros"
ALTO_LIVRE, ALTO_OCUPADO, ALTO_LIVRE_EM_PARTE = "livre", "ocupado", "livre em parte"
ALTO_NO_LISO = "livre num pedaço liso do produto"
ALTO_SEM_RESPOSTA = "a 2ª pergunta ficou sem resposta"
# Por que ela ficou sem resposta, no detalhe do registro (textos fixos), para a falha mostrar a causa.
ALTO_SEM_OS_QUADROS = "um quadro do vídeo não saiu"
ALTO_SEM_A_IA = "a IA não respondeu"
ALTO_FORA_DO_FORMATO = "a resposta veio fora do formato"


def caixa_do_alto(lado=MINIATURA_A_DIREITA, desce=0):
    """
    O retângulo dos nossos textos no alto (CAIXA_DO_ALTO), do lado oposto ao da miniatura (lado) ou, sem ela, no meio; desce: os px que
    ele desce junto com ela (miniatura_abaixo).
    """
    x1, y1, x2, y2 = CAIXA_DO_ALTO
    if lado == SEM_MINIATURA:
        x1, x2 = (TELA[0] - x2 + x1) // 2, (TELA[0] + x2 - x1) // 2
    elif lado == MINIATURA_A_ESQUERDA:
        x1, x2 = TELA[0] - x2, TELA[0] - x1
    return x1, y1 + desce, x2, y2 + desce


def caixas_do_alto(textos, lado=MINIATURA_A_DIREITA):
    """
    [(x1, y1, x2, y2)], em px do vídeo de 720x1280: o retângulo de cada texto da tela no alto, do lado oposto ao da
    miniatura (lado), na ordem dos momentos (momentos_dos_textos: os das partes com texto, partes_na_tela, a frase do
    começo, a vantagem e a chamada, P442 1), do tamanho dele (_letreiro_no_lugar, como o _letreiros o põe: as
    manchetes no vidro nos textos feitos desde a P442 1) e com a folga FOLGA_DA_CAIXA_DO_ALTO, para a 2ª pergunta do
    alto ver o lugar de cada um. Quando falta ou se repete um deles, os tempos dos que ficam mudam
    (horarios_dos_textos), e cada momento leva o retângulo dos maiores (caixa_do_alto). Com a miniatura embaixo da coisa do
    criador, eles descem com ela (textos["desce"]).
    """
    partes, desce = partes_na_tela(textos), textos.get("desce") or 0
    manchete = VIDRO if manchetes_no_vidro(textos) else caixa_dos_textos()
    escritos, fundos = [], []
    for n, texto in enumerate(partes):
        if texto is not None:
            escritos.append(str(texto or ""))
            fundos.append(FUNDO_DA_CHAMADA if n == len(partes) - 1 else manchete)
    caixas = [_caixa_no_alto(_letreiro_no_lugar(texto, fundo, LUGAR_PADRAO, lado, desce))
              for texto, fundo in zip(escritos, fundos) if texto]
    if not all(escritos) or len(set(escritos)) < len(escritos):
        x1, y1, x2, y2 = caixa_do_alto(lado, desce)
        # Com a frase do começo em 3 linhas, o retângulo dos maiores desce até o pé dela.
        pes = [caixa[3] for caixa, texto in zip(caixas, filter(None, escritos)) if _em_tres_linhas(texto)]
        return [(x1, y1, x2, max([y2, *pes]))] * len(escritos)
    return caixas


def _caixa_no_alto(letreiro):
    """O retângulo (x1, y1, x2, y2) de um texto da tela já no lugar dele (imagem, x, y), com a FOLGA_DA_CAIXA_DO_ALTO."""
    imagem, x, y = letreiro
    largura, altura = _medidas_do_png(imagem)
    return (max(0, x - FOLGA_DA_CAIXA_DO_ALTO), max(0, y - FOLGA_DA_CAIXA_DO_ALTO),
            min(TELA[0], x + largura + FOLGA_DA_CAIXA_DO_ALTO), min(TELA[1], y + altura + FOLGA_DA_CAIXA_DO_ALTO))


def _quadros_do_momento(video, inicio, fim, caixa):
    """
    A imagem (JPEG, bytes) com QUADROS_DO_ALTO quadros do vídeo entre início e fim (em segundos), lado a lado, cada
    um como fica na edição (videos.quadro_na_tela) e com a caixa (x1, y1, x2, y2, em px) desenhada em vermelho,
    para a 2ª pergunta do alto; None quando algum quadro não sai.
    """
    import io

    from PIL import Image, ImageDraw
    largura, altura = TELA[0] // 2, TELA[1] // 2
    folha = Image.new("RGB", (largura * QUADROS_DO_ALTO, altura), "black")
    for n in range(QUADROS_DO_ALTO):
        png = videos.quadro_na_tela(video, inicio + (fim - inicio) * (n + 0.5) / QUADROS_DO_ALTO)
        try:
            quadro = Image.open(io.BytesIO(png or b"")).convert("RGB")
        except Exception:
            return None
        ImageDraw.Draw(quadro).rectangle(caixa, outline=VERMELHO_DA_CONFERENCIA, width=8)
        folha.paste(quadro.resize((largura, altura)), (largura * n, 0))
    saida = io.BytesIO()
    folha.save(saida, "JPEG", quality=QUALIDADE_DOS_QUADROS, subsampling=0)
    return saida.getvalue()


def _cobre_na_resposta(texto, quantos):
    """
    [cobre?] de cada lugar na resposta da IA, ou None fora do formato. Com um lugar só, ela às vezes responde por quadro ou sem a lista:
    em 26/12/2026, a piscina ficou outra vez sem a seta por isso.
    """
    cobre = (_json_do_texto(texto) or {}).get("cobre")
    if quantos == 1 and isinstance(cobre, bool):
        cobre = [cobre]
    if not isinstance(cobre, list) or not cobre or not all(isinstance(c, bool) for c in cobre):
        return None
    return [any(cobre)] if quantos == 1 else cobre if len(cobre) == quantos else None


def _lisos_na_resposta(texto, quantos):
    """
    [é um pedaço liso do produto que enche a tela?] de cada lugar na resposta da IA ao PROMPT_DO_ALTO (P472 1): o "liso" dela, com o que ela
    diz que há ali ("dentro") sem nada do NAO_E_LISO. O que falta ou veio fora do formato não é liso.
    """
    dados = _json_do_texto(texto) or {}
    liso, dentro = dados.get("liso"), dados.get("dentro")
    liso, dentro = ([liso] if isinstance(liso, bool) else liso), ([dentro] if isinstance(dentro, str) else dentro)
    if not isinstance(liso, list) or not isinstance(dentro, list) or not liso or not dentro:
        return [False] * quantos
    if quantos == 1:                        # com um lugar só, ela às vezes responde por quadro
        liso, dentro = [all(sim is True for sim in liso)], [" ".join(map(str, dentro))]
    if len(liso) != quantos or len(dentro) != quantos:
        return [False] * quantos
    # "Pano liso, sem argolas nem barra" fala do que não está ali.
    ha = [re.sub(r"\bsem\s+\w+(?:(?:,|\s+e|\s+nem|\s+ou)\s+\w+)*", " ", str(palavras), flags=re.IGNORECASE) for palavras in dentro]
    return [sim is True and bool(palavras.strip()) and not NAO_E_LISO.search(palavras) for sim, palavras in zip(liso, ha)]


def _o_que_cobrem(video, lugares, nome="", o_que="", pedido=PROMPT_DO_ALTO, lisos=None):
    """
    [cobre?] de cada um dos lugares [(início, fim, caixa)], nos quadros do momento dele (_quadros_do_momento e o pedido): em
    algum quadro, o que vai entrar ali (o_que) fica em cima do produto ou de um rosto (PROMPT_DO_ALTO) ou do que o criador colou no
    vídeo (PROMPT_DA_SETA)? A resposta fora do formato é pedida mais uma vez. (None, o porquê fixo) sem a resposta. lisos: a lista que
    recebe se cada lugar é um pedaço liso do produto que enche a tela (_lisos_na_resposta).
    """
    imagens = []
    for inicio, fim, caixa in lugares:
        imagem = _quadros_do_momento(video, inicio, fim, caixa)
        if imagem is None:
            return None, ALTO_SEM_OS_QUADROS
        imagens.append((imagem, "image/jpeg"))
    pergunta = pedido.format(quadros=QUADROS_DO_ALTO, nome=nome or "o produto anunciado", o_que=o_que)
    for _vez in range(VEZES_DOS_QUADROS):
        texto = _resposta_das_fotos(pergunta, imagens)
        if not texto.strip():
            return None, ALTO_SEM_A_IA
        cobre = _cobre_na_resposta(texto, len(lugares))
        if cobre is not None:
            if lisos is not None:
                lisos[:] = _lisos_na_resposta(texto, len(lugares))
            return cobre, ""
    return None, ALTO_FORA_DO_FORMATO


def conferir_o_alto(video, textos, lado=MINIATURA_A_DIREITA, nome="", na_cena=False):
    """
    Confere nos quadros (_quadros_do_momento e PROMPT_DO_ALTO) todos os momentos dos nossos textos, cada um com o
    retângulo do texto daquele momento no alto (caixas_do_alto), do lado oposto ao da miniatura (lado). Com a
    resposta, ela decide: o momento em que o retângulo fica livre em todos os quadros ganha o alto entre os livres,
    e o coberto o perde, também quando a 1ª resposta da IA o deu como livre. Sem os lugares de cada momento, os
    momentos dos textos (momentos_dos_textos) partem da lista do vídeo todo e, sem ela, do lugar único ou do alto
    livre (o de quando a IA não disse). Muda textos["lugares_nos_momentos"] só com a resposta e devolve
    (conferidos, livres, discordou): quantos momentos foram conferidos, em quantos o alto estava livre nos quadros
    (None sem a resposta) e em quantos a 1ª resposta discordou dos quadros ({"livre": dados como livres e cobertos
    nos quadros, "ocupado": dados como ocupados e livres nos quadros}; sem a resposta, {"motivo":
    ALTO_SEM_OS_QUADROS, ALTO_SEM_A_IA ou ALTO_FORA_DO_FORMATO}); (0, 0, {}) sem nada a conferir. Cada texto do momento
    (textos["momentos"], momentos_nos_vaos; na_cena: a frase do começo já passou antes do vídeo) é conferido na mesma pergunta e
    leva a resposta com ele ("livre"). O rosto que o servidor mede embaixo do retângulo (rostos.do_video) o cobre, mesmo com a IA
    dizendo que está livre ou sem responder; "rosto" conta quantos só a medida viu. O retângulo em cima só de um pedaço liso do produto
    que enche a tela fica livre (P472 1); "liso" conta quantos.
    """
    alto = "alto_direita" if lado == MINIATURA_A_ESQUERDA else "alto_esquerda"
    momentos = []
    for item in textos.get("lugares_nos_momentos") or ():
        try:
            momentos.append([float(item[0]), float(item[1]), list(item[2])])
        except (TypeError, ValueError, IndexError):
            momentos = []
            break
    if not momentos:
        if isinstance(textos.get("lugares"), list):
            inicial = list(textos["lugares"])
        else:
            livres = lugares_dos_textos(textos, lado)
            inicial = [alto] if livres is None or LUGAR_PADRAO in livres else []
        momentos = [[inicio, fim, list(inicial)]
                    for inicio, fim in momentos_dos_textos(videos.duracao(video), textos)]
    caixas = caixas_do_alto(textos, lado)
    if len(momentos) > len(caixas):
        # A IA diz os lugares dos momentos de todas as partes (PARTES_DOS_TEXTOS); sem o texto de uma delas (a vantagem
        # que não veio certa, P442 1), ficam só os momentos dos textos que entram, pelo tempo deles, cada um com o
        # retângulo do seu texto.
        tempos = momentos_dos_textos(videos.duracao(video), textos)
        dos_textos = [momento for momento in momentos
                      if any(momento[0] < fim and momento[1] > inicio for inicio, fim in tempos)]
        if len(dos_textos) == len(caixas):
            momentos = dos_textos
    conferidos = list(zip(momentos, caixas))
    das_partes = len(conferidos)
    if textos.get("momentos"):
        duracao = videos.duracao(video)
        do_momento = momentos_nos_vaos(textos["momentos"], _tempos_das_partes(textos, duracao, na_cena), duracao)
        textos["momentos"], tamanho = do_momento, tamanho_dos_momentos(do_momento)
        conferidos += [(momento, _caixa_no_alto(_momento_no_lugar(momento, tamanho, COR_DA_FORTE, lado, textos.get("desce") or 0)))
                       for momento in do_momento]
    if not conferidos:
        return 0, 0, {}
    lugares = [(*((momento["inicio"], momento["fim"]) if isinstance(momento, dict) else momento[:2]), caixa)
               for momento, caixa in conferidos]
    lisos = [False] * len(lugares)
    cobre, motivo = _o_que_cobrem(video, lugares, nome, UM_TEXTO_NOSSO, lisos=lisos)
    no_rosto = rostos.cobertos(rostos.do_video(video), lugares)
    discordou = {"livre": 0, "ocupado": 0} if cobre else {"motivo": motivo}
    if cobre:
        no_liso = [em_cima and liso and not rosto for em_cima, liso, rosto in zip(cobre, lisos, no_rosto)]
        cobre = [em_cima and not liso for em_cima, liso in zip(cobre, no_liso)]
        if any(no_liso):
            discordou["liso"] = sum(no_liso)
    if any(no_rosto):
        discordou["rosto"] = sum(rosto and not (cobre and cobre[n]) for n, rosto in enumerate(no_rosto))
    elif not cobre:
        return len(conferidos), None, discordou
    # Coberto (True), livre (False) ou, sem a resposta da IA e sem rosto ali, como estava (None).
    vistos = [rosto or (cobre[n] if cobre else None) for n, rosto in enumerate(no_rosto)]
    for (momento, _caixa), coberto in zip(conferidos[das_partes:], vistos[das_partes:]):
        if coberto is not None:
            momento["livre"] = not coberto
    for (momento, _caixa), coberto in zip(conferidos[:das_partes], vistos):
        if coberto and alto in momento[2]:
            momento[2] = [lugar for lugar in momento[2] if lugar != alto]
            discordou["livre"] = discordou.get("livre", 0) + 1
        elif coberto is False and alto not in momento[2]:
            momento[2].append(alto)
            discordou["ocupado"] += 1
    textos["lugares_nos_momentos"] = momentos
    return len(conferidos), vistos.count(False) if cobre else None, discordou


def resultado_do_alto(conferidos, livres, discordou=None):
    """
    (resultado, detalhe) da 2ª pergunta do alto, para o registro (PROCESSO_DO_ALTO): só textos fixos e números, com
    os momentos em que a 1ª resposta da IA discordou dos quadros (discordou, o de conferir_o_alto), quando algum, e,
    sem a resposta, o porquê, quando veio.
    """
    motivo, no_rosto, no_liso = (discordou or {}).get("motivo"), (discordou or {}).get("rosto"), (discordou or {}).get("liso")
    com_rosto = f"; {no_rosto} com um rosto que só a medida viu" if no_rosto else ""
    if livres is None:
        return ALTO_SEM_RESPOSTA, f"{conferidos} momento(s) a conferir" + (f"; {motivo}" if motivo else "") + com_rosto
    resultado = ALTO_NO_LISO if no_liso else ALTO_LIVRE if livres == conferidos else ALTO_OCUPADO if not livres else ALTO_LIVRE_EM_PARTE
    detalhe = f"{livres} de {conferidos} momento(s) com o alto livre nos quadros"
    if no_liso:
        detalhe += f"; {no_liso} num pedaço liso do produto que enche a tela"
    if (discordou or {}).get("livre"):
        detalhe += f"; {discordou['livre']} livre(s) pela 1ª resposta e coberto(s) nos quadros"
    if (discordou or {}).get("ocupado"):
        detalhe += f"; {discordou['ocupado']} ocupado(s) pela 1ª resposta e livre(s) nos quadros"
    return resultado, detalhe + com_rosto


def _momentos_conferidos(video, textos, lado=MINIATURA_A_DIREITA, nome=""):
    """Os lugares de cada momento (lugares_nos_momentos) depois da 2ª pergunta do alto (conferir_o_alto)."""
    if lugar_dos_textos(textos) != SEM_LUGAR and tem_texto_na_tela(textos):
        conferir_o_alto(video, textos, lado, nome)
    return lugares_nos_momentos(textos, lado)


# "Na maior parte do tempo" (P52): o texto próprio do vídeo na tela em mais da metade dele.
PARTE_COM_TEXTO_PROPRIO = 0.5


def _trechos_com_texto(bruto):
    """
    Os trechos em que o vídeo mostra texto próprio na tela, como a IA deu ([(início, fim)], em
    segundos), só os certos; None quando a lista não veio.
    """
    if not isinstance(bruto, list):
        return None
    trechos = []
    for trecho in bruto:
        if not isinstance(trecho, dict):
            continue
        try:
            inicio, fim = float(trecho.get("inicio")), float(trecho.get("fim"))
        except (TypeError, ValueError):
            continue
        if fim > inicio >= 0:
            trechos.append((inicio, fim))
    return trechos


def parte_com_texto_proprio(trechos, duracao):
    """
    A parte do vídeo (de 0 a 1) com texto próprio na tela: os trechos somados, o que se cruza
    contando uma vez e só dentro da duração do vídeo (em segundos). None sem a duração.
    """
    if not duracao or duracao <= 0:
        return None
    total, ate = 0.0, 0.0
    for inicio, fim in sorted(trechos):
        inicio, fim = max(inicio, ate), min(fim, duracao)
        if fim > inicio:
            total += fim - inicio
            ate = fim
    return total / duracao


def _duracao_dos_trechos(duracao, dados):
    """A duração do vídeo para a conta dos trechos com texto próprio: só quando a IA deu trechos (0 sem eles)."""
    return duracao if dados.get("textos_do_video") else 0.0


def _caixa_da_ia(item):
    """
    (esquerda, direita, topo, base), em % do vídeo, de uma coisa que a IA diz que o criador pôs por cima
    dele; None sem os quatro números. Resposta em fração (0,3) vira %.
    """
    try:
        valores = [float(item[chave]) for chave in ("esquerda", "direita", "topo", "base")]
    except (KeyError, TypeError, ValueError):
        return None
    if not all(math.isfinite(valor) for valor in valores):
        return None
    if max(valores) <= 1 and any(valor != int(valor) for valor in valores):
        valores = [round(valor * 100, 1) for valor in valores]
    valores = [min(max(valor, 0.0), 100.0) for valor in valores]
    return tuple(sorted(valores[:2]) + sorted(valores[2:]))


def _por_cima_no_alto(lista):
    """
    [(esquerda, direita, topo, base)], em % do vídeo, do que a IA diz que o criador pôs no
    alto da tela, sem o tempo (o pedido de antes da P212 1); só os que vieram com os quatro números.
    """
    return [caixa for caixa in map(_caixa_da_ia, lista if isinstance(lista, list) else []) if caixa]


# A coisa do criador que a IA deu sem o tempo certo conta o vídeo inteiro: daqui até este segundo.
ATE_O_FIM = 24 * 3600.0


def _por_cima_do_video(lista):
    """
    [(esquerda, direita, topo, base, início, fim)]: onde (em % do vídeo, _caixa_da_ia) e quando (em segundos)
    aparece cada coisa que a IA diz que o criador pôs por cima do vídeo, em qualquer parte da tela (P212 1); a
    que veio sem o começo e o fim certos conta o vídeo inteiro (de 0 a ATE_O_FIM).
    """
    caixas = []
    for item in lista if isinstance(lista, list) else []:
        caixa = _caixa_da_ia(item)
        if not caixa:
            continue
        try:
            inicio, fim = float(item["inicio"]), float(item["fim"])
        except (KeyError, TypeError, ValueError):
            inicio, fim = 0.0, ATE_O_FIM
        if not (math.isfinite(inicio) and math.isfinite(fim) and fim > inicio >= 0):
            inicio, fim = 0.0, ATE_O_FIM
        caixas.append(caixa + (round(inicio, 2), round(fim, 2)))
    return caixas


# A IA acerta o lugar das coisas na tela só mais ou menos: o que ela diz que o criador pôs no
# alto conta como em cima da miniatura também quando passa a esta folga dela (px do vídeo de
# 720x1280). A miniatura é tomada como quadrada, como a foto do anúncio quase sempre é.
FOLGA_DA_MINIATURA = 30
# Com a coisa do criador logo abaixo do canto, a miniatura diminui, no mesmo canto, só o
# necessário para ficar acima dela, com a folga (sem encostar); se precisar ficar menor que
# 2/3 do tamanho de sempre, fica de fora. Escolha do Rafael (29/10, P97): DECISOES.md, Shopee Vídeo.
MENOR_MINIATURA = LARGURA_DA_MINIATURA * 2 // 3
# O canto que a IA olha para dizer se está ocupado (_CANTO_NO_PROMPT), em % do vídeo: da
# esquerda à direita e de cima a baixo, o lugar da miniatura com a folga (ela fica logo abaixo da
# barra de busca, P120).
CANTO_OLHADO_PELA_IA = (62, 95, 9, 29)


def canto_olhado(lado=MINIATURA_A_DIREITA):
    """O canto que a IA olha (CANTO_OLHADO_PELA_IA), em %: à esquerda (P192 1), o espelho dele."""
    comeco, fim, desde, ate = CANTO_OLHADO_PELA_IA
    return (100 - fim, 100 - comeco, desde, ate) if lado == MINIATURA_A_ESQUERDA else (comeco, fim, desde, ate)


def _cruza_a_miniatura(caixa, largura=LARGURA_DA_MINIATURA, lado=MINIATURA_A_DIREITA):
    """
    A caixa (em % do vídeo; com o tempo ou sem ele) passa pela miniatura desta largura, no lado dela, com a
    folga? A miniatura fica o vídeo inteiro: o tempo da caixa não conta.
    """
    esquerda, direita, topo, base = caixa[:4]
    largura_da_tela, altura = TELA
    meia = largura / 2 + FOLGA_DA_MINIATURA
    x, y = centro_da_miniatura(largura, lado)
    return (esquerda * largura_da_tela / 100 < x + meia and direita * largura_da_tela / 100 > x - meia
            and topo * altura / 100 < y + meia and base * altura / 100 > y - meia)


def _no_canto_olhado(caixa, lado=MINIATURA_A_DIREITA):
    """A caixa (em % do vídeo) entra no canto que a IA olha para o canto_ocupado?"""
    esquerda, direita, topo, base = caixa[:4]
    comeco, fim, desde, ate = canto_olhado(lado)
    return esquerda < fim and direita > comeco and topo < ate and base > desde


def _canto_ocupado_sem_onde(textos, lado):
    """
    A IA disse que o canto do lado da miniatura está ocupado sem nenhuma coisa nele dizendo onde (P81).
    O canto_ocupado vale para o canto que ela olhou primeiro ("lado_olhado"; sem ele, o da direita), e o
    outro_canto_ocupado, para o outro canto de cima (P213 1).
    """
    olhado = textos.get("lado_olhado", MINIATURA_A_DIREITA)
    ocupado = textos.get("canto_ocupado") if lado == olhado else textos.get("outro_canto_ocupado")
    return bool(ocupado) and not any(_no_canto_olhado(caixa, lado) for caixa in textos.get("por_cima", ()))


def miniatura_no_video(textos, lado=MINIATURA_A_DIREITA):
    """
    A largura da nossa miniatura neste vídeo, em px: a de sempre com o canto livre ou sem a
    resposta da IA. Quando alguma das coisas que ela diz que o criador pôs no alto passa pela
    miniatura, a miniatura diminui no mesmo canto até ficar acima dela, com a folga, e fica de
    fora (0) se precisar ficar menor que MENOR_MINIATURA (P81 e P97). Com o canto ocupado sem
    nenhuma coisa no canto dizendo onde, também fica de fora (P81). lado: o da miniatura, que o
    Rafael escolhe no painel (P192 1), ou o outro canto de cima (P213 1: canto_da_miniatura); sem ela
    (SEM_MINIATURA), 0.
    """
    if lado == SEM_MINIATURA:
        return 0
    caixas = list(textos.get("por_cima", ()))
    if _canto_ocupado_sem_onde(textos, lado):
        return 0
    largura = LARGURA_DA_MINIATURA
    for caixa in caixas:
        if _cruza_a_miniatura(caixa, largura, lado):
            # A base da miniatura sobe até ficar a folga acima do topo da caixa. Menor, ela
            # só encolhe para dentro do canto: a caixa que não passava não passa a passar.
            cabe = caixa[2] * TELA[1] / 100 - FOLGA_DA_MINIATURA - CANTO_DA_MINIATURA[1]
            largura = min(largura, int(cabe) // 2 * 2)
    return largura if largura >= MENOR_MINIATURA else 0


# A miniatura vai em todo vídeo (pedido do Rafael de 25/12/2026, 10h47). Com coisa do criador nos dois cantos de cima, como o "POV: ..."
# que ele escreve no meio do alto, ela desce, do lado do painel, para logo embaixo dessa coisa, sempre acima da seta e dos ícones do
# app. Ali pode estar o produto: os quadros do vídeo com o lugar dela desenhado vão à mesma pergunta dos textos (_o_que_cobrem) e, com
# ele ou um rosto embaixo dela na maior parte do vídeo, ou sem a resposta, ela vai no tamanho menor. DECISOES.md, Shopee Vídeo.
MINIATURA_EMBAIXO_DO_CRIADOR = "embaixo da coisa do criador"
MOMENTOS_DA_MINIATURA = 3
FOLGA_DA_SETA = 10


def _quanto_desce(textos, lado):
    """
    Quantos px a miniatura desce, no lado dela, para ficar embaixo de tudo o que o criador pôs no alto, com a folga; None quando ela
    chegaria à seta ou aos ícones do app, ou sem saber onde a coisa dele está (P81). O que ele pôs no lado dos nossos textos também
    conta, porque eles descem com ela (_letreiros), a não ser que só por isso ela já não coubesse.
    """
    if _canto_ocupado_sem_onde(textos, lado):
        return None
    largura, altura = TELA
    x, meia = centro_da_miniatura(LARGURA_DA_MINIATURA, lado)[0], LARGURA_DA_MINIATURA / 2 + FOLGA_DA_MINIATURA
    dos_textos = caixa_do_alto(lado)
    limite = min(ALTO_DOS_ICONES, caixa_das_setinhas(SUBIDA_COM_O_ROTULO_DE_IA)[1]) - FOLGA_DA_SETA
    for colunas in ([(x - meia, x + meia), (dos_textos[0], dos_textos[2])], [(x - meia, x + meia)]):
        topo = CANTO_DA_MINIATURA[1]
        for esquerda, direita, de_cima, base, *_tempo in sorted(textos.get("por_cima", ()), key=lambda caixa: caixa[2]):
            if (any(esquerda * largura / 100 < x2 and direita * largura / 100 > x1 for x1, x2 in colunas)
                    and base * altura / 100 > topo - FOLGA_DA_MINIATURA
                    and de_cima * altura / 100 < topo + LARGURA_DA_MINIATURA + FOLGA_DA_MINIATURA):
                topo = math.ceil(base * altura / 100) + FOLGA_DA_MINIATURA
        if topo + LARGURA_DA_MINIATURA <= limite:
            return topo - CANTO_DA_MINIATURA[1]
    return None


def miniatura_abaixo(video, textos, lado=MINIATURA_A_DIREITA, nome=""):
    """
    [quanto ela desce, a largura] da miniatura que não cabe em nenhum dos dois cantos de cima (miniatura_no_video 0, depois do
    canto_da_miniatura), com o registro; None sem lugar para ela também embaixo da coisa do criador.
    """
    desce = _quanto_desce(textos, lado)
    if not desce:
        return None
    (x, y), meia, duracao = centro_da_miniatura(LARGURA_DA_MINIATURA, lado, desce), LARGURA_DA_MINIATURA // 2, videos.duracao(video)
    cobre, motivo = _o_que_cobrem(video, [
        (duracao * n / MOMENTOS_DA_MINIATURA, duracao * (n + 1) / MOMENTOS_DA_MINIATURA, (x - meia, y - meia, x + meia, y + meia))
        for n in range(MOMENTOS_DA_MINIATURA)], nome, A_FOTO_DO_ANUNCIO)
    largura = MENOR_MINIATURA if cobre is None or sum(cobre) * 2 > len(cobre) else LARGURA_DA_MINIATURA
    registro_processos.registrar(
        "shopee_video", PROCESSO_DO_CANTO, MINIATURA_EMBAIXO_DO_CRIADOR,
        f"desceu {desce * 100 / TELA[1]:.0f}% da altura, com {largura} px; "
        + (motivo or f"em cima do produto ou de um rosto em {sum(cobre)} de {len(cobre)} momento(s)"), ok=True)
    return [desce, largura]


def largura_nas_escolhas(textos, escolhas):
    """A largura da miniatura com as escolhas deste vídeo: a de embaixo da coisa do criador (MINIATURA_ABAIXO) ou a do canto."""
    if escolhas["miniatura"] != SEM_MINIATURA and escolhas.get(MINIATURA_ABAIXO):
        return escolhas[MINIATURA_ABAIXO][1]
    return miniatura_no_video(textos, escolhas["miniatura"])


# O vídeo que o Claude editou já traz os textos dele, e a miniatura, que vai em todo vídeo, entra por cima. No do chinelo, ela tapou o
# fim de todos, e o Rafael recebeu "o texto cortado" (25/12/2026, 10h25): antes de pô-la, o servidor lê as letras do canto dela.
# DECISOES.md, Shopee Vídeo.
PROCESSO_DAS_LETRAS_NO_CANTO = "edição do vídeo: letras no canto da miniatura"
SEM_LETRAS_NO_CANTO, NO_CANTO_SEM_LETRAS = "canto livre", "no outro canto, sem letras"
COM_LETRAS_NOS_DOIS, SEM_LER_O_CANTO = "letras nos dois cantos: fica no dela", "sem o leitor"
LETRAS_NO_CANTO = 1.0                   # s: menos que isso é uma leitura solta


def letras_no_canto(corpo, escolhas):
    """
    Por quantos segundos o corpo que o Claude editou tem letras (os textos dele e as impressas no produto) no canto da miniatura
    das escolhas, na hora em que ela está na tela (texto_do_criador.no_lugar); None sem o leitor.
    """
    (x, y), meia = centro_da_miniatura(LARGURA_DA_MINIATURA, escolhas["miniatura"]), LARGURA_DA_MINIATURA / 2
    largura, altura = TELA
    canto = ((x - meia) / largura * 100, (x + meia) / largura * 100, (y - meia) / altura * 100, (y + meia) / altura * 100)
    return texto_do_criador.no_lugar(corpo, canto, escolhas.get(MINIATURA_EM) or 0.0)


def canto_no_corpo(corpo, escolhas):
    """
    (o canto da miniatura no corpo que o Claude editou, o resultado fixo, o detalhe): o das escolhas; o outro canto de cima, quando
    nele ela taparia letras; ou, com letras nos dois, o das escolhas mesmo assim: a miniatura vai em todo vídeo (pedido do Rafael de
    25/12/2026, 10h47), e as letras dos dois cantos são as impressas no produto, como a capa do livro. As da edição não chegam aqui: o
    pacote do Claude não fecha com elas embaixo da miniatura (edicao_claude.onde_a_miniatura_nao_cabe).
    """
    lado, ditas = escolhas["miniatura"], []
    outro = MINIATURA_A_ESQUERDA if lado == MINIATURA_A_DIREITA else MINIATURA_A_DIREITA
    for canto, resultado in ((lado, SEM_LETRAS_NO_CANTO), (outro, NO_CANTO_SEM_LETRAS)):
        segundos = letras_no_canto(corpo, dict(escolhas, miniatura=canto))
        if segundos is None or segundos < LETRAS_NO_CANTO:
            return canto, SEM_LER_O_CANTO if segundos is None else resultado, "; ".join(ditas)
        ditas.append(f"{segundos:.1f} s com letras à {canto}")
    return lado, COM_LETRAS_NOS_DOIS, "; ".join(ditas)


def _canto_no_corpo(corpo, escolhas):
    """O canto_no_corpo, com o registro; com a miniatura desligada no painel, nada é lido."""
    if escolhas["miniatura"] == SEM_MINIATURA:
        return SEM_MINIATURA
    canto, resultado, detalhe = canto_no_corpo(corpo, escolhas)
    registro_processos.registrar("shopee_video", PROCESSO_DAS_LETRAS_NO_CANTO, resultado, detalhe, ok=None)
    return canto


# Por que a nossa miniatura não vai inteira num vídeo: o canto ocupado sem a IA dizer onde (P81)
# ou a coisa do criador no alto que passa por ela (P97). O registro separa os dois, para o
# checkup mostrar qual tira a miniatura dos rascunhos.
PROCESSO_DO_CANTO = "edição do vídeo: canto da miniatura"
CANTO_SEM_DIZER_ONDE = "o canto ocupado, sem dizer onde"


def por_que_a_miniatura(textos, lado=MINIATURA_A_DIREITA):
    """
    O porquê fixo da miniatura menor ou de fora neste vídeo, pela resposta da IA: o canto
    ocupado sem dizer onde, ou a altura (em % do vídeo) em que começa a coisa mais alta do
    criador que passa por ela; "" quando nada a tira. lado: o da miniatura (P192 1).
    """
    if _canto_ocupado_sem_onde(textos, lado):
        return CANTO_SEM_DIZER_ONDE
    topos = [caixa[2] for caixa in textos.get("por_cima", ()) if _cruza_a_miniatura(caixa, lado=lado)]
    return f"a coisa do criador no alto começa a {min(topos):.0f}% da altura" if topos else ""


# A IA às vezes conta como coisa do criador o que foi filmado no canto da miniatura (uma revista em
# cima da mesa no rascunho dos fones de 02/11; no vídeo do Rafael das 22:38 de 02/11, a caixa do
# produto atrás do brinquedo, com as letras impressas), e a miniatura saía sem precisar (P81).
# Quando a resposta tira ou diminui a miniatura, uma pergunta só sobre o canto confere se o que está
# lá foi posto por cima na edição: só filmado, a miniatura fica do tamanho de sempre; sem
# resposta, vale a 1ª. Pedido do Rafael ("Pq não veio a miniatura?"): DECISOES.md, Shopee Vídeo.
PROMPT_DO_CANTO = (
    "Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.\n"
    "Olhe só o canto de cima {canto_no_prompt} do vídeo ({largura_do_canto} da largura e do topo até uns 35% da "
    "altura), "
    "do começo ao fim. Diga se, em algum momento, há nesse canto algo que o próprio vídeo pôs por cima da imagem "
    "na edição: legenda, título, frase, figurinha, foto, quadro ou seta, que fica parado na tela enquanto a cena "
    "se mexe atrás. As coisas filmadas, que fazem parte da cena e se mexem com ela, nunca contam: o produto, a "
    "embalagem, uma caixa, um livro, uma revista, uma tela, um cartaz, e o que está escrito ou desenhado nelas. "
    "Marca d'água, logo e nome do perfil também não contam.\n"
    "Responda só com um JSON, nesta ordem: {{\"o_que_ha_no_canto\": \"o que se vê ali\", "
    "\"por_cima_na_edicao\": true ou false}}"
)
CANTO_FILMADO = "mantida - no canto, só o que foi filmado"


def outro_canto(lado):
    """O outro canto de cima, para onde a miniatura pode ir (P213 1): o da esquerda, ou o da direita."""
    return MINIATURA_A_DIREITA if lado == MINIATURA_A_ESQUERDA else MINIATURA_A_ESQUERDA


def _pergunta_do_canto(lado):
    """A pergunta só sobre o canto de cima do lado (PROMPT_DO_CANTO)."""
    return PROMPT_DO_CANTO.format(
        canto_no_prompt="à esquerda" if lado == MINIATURA_A_ESQUERDA else "à direita",
        largura_do_canto="da borda até uns 45%" if lado == MINIATURA_A_ESQUERDA else "de uns 55% a 100%")


def _conferir_o_canto(video, textos, lado=MINIATURA_A_DIREITA):
    """
    Confere, numa pergunta só sobre o canto, a resposta da IA que tira ou diminui a nossa
    miniatura (miniatura_no_video): com o canto só filmado, o canto fica livre e saem as coisas que
    passavam pela miniatura; com algo posto por cima, ou sem resposta, fica a 1ª. textos["canto_filmado"]
    guarda o porquê da 1ª, para o registro. Muda textos e o devolve. lado: o da miniatura (P192 1).
    """
    if miniatura_no_video(textos, lado) >= LARGURA_DA_MINIATURA:
        return textos
    if _resposta_da_ia(video, _pergunta_do_canto(lado)).get("por_cima_na_edicao") is False:
        textos["canto_filmado"] = por_que_a_miniatura(textos, lado)
        textos["canto_ocupado"] = False
        textos["por_cima"] = [caixa for caixa in textos.get("por_cima", ()) if not _cruza_a_miniatura(caixa, lado=lado)]
    return textos


# Com coisa do criador no canto da miniatura, ela vai inteira para o outro canto de cima, quando ele está
# livre: a IA disse que está (outro_canto_ocupado false), nada que ela diz que o criador pôs por cima passa
# pela miniatura lá, e a pergunta só sobre esse canto confirma. Com os dois cantos ocupados, ou sem a
# resposta, ela fica no canto do painel e diminui ou fica de fora, como antes (P81 e P97). Os nossos textos
# do alto vão para o lado oposto ao dela (lugares_dos_textos). Escolha do Rafael (12/11, P213 1):
# DECISOES.md, Shopee Vídeo. Os porquês fixos de ela não ir, para o registro:
MINIATURA_NO_OUTRO_CANTO = "no outro canto"
OUTRO_CANTO_SEM_RESPOSTA = "a IA não disse se o outro canto está livre"
OUTRO_CANTO_OCUPADO = "o outro canto também tem coisa do criador"
OUTRO_CANTO_NA_2A_PERGUNTA = "a 2ª pergunta viu coisa do criador no outro canto"
OUTRO_CANTO_SEM_A_2A = "a 2ª pergunta do outro canto ficou sem resposta"


def canto_da_miniatura(video, textos, lado=MINIATURA_A_DIREITA):
    """
    O canto da nossa miniatura neste vídeo (P213 1): o do painel (lado) quando ela cabe inteira nele, sem ela
    (SEM_MINIATURA) ou sem a resposta da IA; senão, o outro canto de cima (outro_canto), quando ele está livre
    pela resposta da IA e pela pergunta só sobre ele (_pergunta_do_canto); senão, o do painel, onde ela diminui
    ou fica de fora (P81 e P97), e textos["outro_canto"] guarda o porquê fixo, para o registro.
    """
    if lado == SEM_MINIATURA or not textos or miniatura_no_video(textos, lado) >= LARGURA_DA_MINIATURA:
        return lado
    outro = outro_canto(lado)
    if "outro_canto_ocupado" not in textos:
        textos["outro_canto"] = OUTRO_CANTO_SEM_RESPOSTA
        return lado
    if textos["outro_canto_ocupado"] or miniatura_no_video(textos, outro) < LARGURA_DA_MINIATURA:
        textos["outro_canto"] = OUTRO_CANTO_OCUPADO
        return lado
    resposta = _resposta_da_ia(video, _pergunta_do_canto(outro)).get("por_cima_na_edicao")
    if resposta is not False:
        textos["outro_canto"] = OUTRO_CANTO_NA_2A_PERGUNTA if resposta is True else OUTRO_CANTO_SEM_A_2A
        return lado
    return outro


def _vantagem_e_chamada(dados, textos):
    """Põe em textos a vantagem e a chamada da resposta da IA, só as que vieram certas."""
    for chave, maximo in (("vantagem", MAXIMO_DA_VANTAGEM), ("chamada", MAXIMO_DA_CHAMADA)):
        bruto = str(dados.get(chave) or "")
        if chave == "chamada":
            # O lugar que não existe sai antes do corte pelo tamanho: cortada antes, "Garanta já o seu na nossa lojinha"
            # ia para a tela como "Garanta já o seu na nossa" (amostra de 24/12/2026).
            bruto = em_duas_frases(com_o_nome_certo(chamada_no_lugar_certo(_so_letras(bruto, 10 ** 6))))
        limpo = _texto_certo(bruto, maximo)
        if chave == "chamada" and len(bruto) > maximo and len(limpo.split()) < 3:
            limpo = CHAMADA_DE_RESERVA
        if limpo:
            textos[chave] = limpo
    return textos


# Quantos vídeos abrem com a frase do começo (P343 2) e quantos com o nome no lugar dela, porque a IA não a deu.
PROCESSO_DO_GANCHO = "edição do vídeo: frase do começo"
COM_O_GANCHO, COM_O_NOME_NO_COMECO = "com a frase do começo", "com o nome no começo"
SEM_O_GANCHO_DA_IA = "a IA não deu a frase do começo"


def _com_o_gancho(dados, textos):
    """
    Põe em textos a frase do começo da resposta da IA ("gancho", P343 2), limpa e com as letras do português; ""
    quando ela respondeu sem a frase certa, e a parte do começo fica com o nome (partes_na_tela). A que passa do tamanho
    não é cortada, como a da capa: pela metade, ela não diz nada. Sem a resposta, nada: o vídeo vai sem os textos.
    """
    if dados:
        frase = _frase_limpa(str(dados.get("gancho") or ""))
        textos["gancho"] = _texto_certo(frase, MAXIMO_DO_GANCHO) if len(frase) <= MAXIMO_DO_GANCHO else ""
    return textos


def _sem_acento(texto):
    """As palavras do texto em minúsculas e sem acento, só as letras e os números."""
    import re
    import unicodedata
    simples = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", simples)


def _mesmo_comeco(palavra, outra):
    """As duas palavras começam igual, pelo menos COMECO_IGUAL letras e todas menos uma da menor."""
    comum = len(os.path.commonprefix([palavra, outra]))
    return comum >= COMECO_IGUAL and comum >= min(len(palavra), len(outra)) - 1


def comeca_pelo_produto(frase, nome, anuncio=""):
    """
    A frase começa pelo que é o produto (P122)? A 1ª palavra dela, sem artigo nem número na
    frente, tem o mesmo começo de uma palavra do nome (_mesmo_comeco) ou da 1ª do nome do anúncio, que é o que
    ele é: "Cortador de filme", no anúncio do cortador que a IA chamou de "Dispenser Papel Filme", dava lugar a
    "Dispenser de papel" (01/01/2027). Sem o nome, sim.
    """
    do_nome = [p for p in _sem_acento(nome) if len(p) >= COMECO_IGUAL and p not in PALAVRAS_DE_LIGACAO]
    if not do_nome:
        return True
    do_anuncio = next((p for p in _sem_acento(anuncio) if len(p) >= COMECO_IGUAL and p not in PALAVRAS_DE_LIGACAO | {"kit"}
                       and not p[0].isdigit()), None)
    primeira = next((p for p in _sem_acento(frase) if p not in PALAVRAS_DE_LIGACAO and not p.isdigit()), "")
    return any(_mesmo_comeco(primeira, palavra) for palavra in do_nome + [do_anuncio] * bool(do_anuncio))


# Nenhum texto nosso fala de preço, desconto ou promoção (P80), nem inventa pressa: o pedido já proíbe, e mesmo assim, nas
# amostras de 23/12, uma chamada saiu com "com desconto" e outra com "antes que acabe". O servidor confere cada texto: a
# vantagem e a frase do começo que falam disso ficam de fora, a chamada dá lugar à de reserva, e a frase da capa volta à
# IA. Enquanto o cupom do vídeo vale, a chamada pode falar dele (P313 1), sem a pressa. Dizer que é caro também é falar de
# preço: um relógio abriu com "Parece caro mas coube no bolso" (27/12/2026).
PALAVRAS_DE_PROMOCAO = {
    "desconto", "descontos", "promocao", "promocoes", "oferta", "ofertas", "off", "preco", "precos", "precinho", "barato",
    "barata", "baratos", "baratas", "baratinho", "baratinha", "gratis", "reais", "caro", "caros", "pechincha",
    "pechinchas", "promo", "paguei", "custa", "custou"}
PRESSA_INVENTADA = ("antes que acabe", "vai acabar", "esta acabando", "ta acabando", "ultima unidade", "ultimas unidades",
                    "ultima chance", "ultimas pecas", "corra", "so hoje", "por tempo limitado")
COM_PROMOCAO = "fala de preço, desconto ou pressa"
CHAMADA_DE_RESERVA = "Toque no produto aqui embaixo"
# A chamada que manda para um lugar que não existe na Shopee Vídeo, ou diz que a loja é nossa: nas amostras de
# 23/12/2026, "Garanta já o seu no link" e "Garanta o seu na nossa lojinha". Lá, a pessoa compra tocando no produto. O
# pedaço errado sai ("Garanta já o seu"), e a que não fica inteira sem ele dá lugar à de reserva.
_FORA_DO_VIDEO = r"(?:links?|bio|sites?|loj(?:a|as|inha|inhas)|direct|inbox|stories|perfil)"
_ONDE_NAO_EXISTE = (r"[\s,]+(?:(?:aqui|l[aá]|clicando|clique|acesse|pelo|pela|no|na|nos|nas|do|da|nosso|nossa|meu|minha)\s+)+"
                    + _FORA_DO_VIDEO + r"\b.*$")
# Duas frases coladas: "Garanta o seu toque aqui embaixo" (27/12/2026) parece que a pessoa garante um toque.
_COLADAS = (r"\b((?:o|a|os|as) (?:seu|sua|seus|suas)|embaixo|abaixo|produto) "
            r"(toque(?= (?:aqui|no produto|embaixo|abaixo|agora|j[áa])\b)|clique|veja|confira|olhe|garanta|leve|aproveite|pegue)\b")
PROCESSO_DA_PROMOCAO = "edição do vídeo: promoção nos textos"
SEM_PROMOCAO, PROMOCAO_TIRADA = "sem promoção", "com promoção, tirada"


def fala_de_promocao(texto, com_cupom=False):
    """O texto fala de preço, desconto ou promoção, ou inventa pressa? Com o cupom do vídeo, só a pressa conta."""
    palavras = _sem_acento(texto)
    junto = f" {' '.join(palavras)} "
    if any(f" {pressa} " in junto for pressa in PRESSA_INVENTADA):
        return True
    return not com_cupom and ("R$" in (texto or "") or bool(PALAVRAS_DE_PROMOCAO & set(palavras)))


def chamada_no_lugar_certo(chamada):
    """A chamada sem "no link", "na bio" ou "na nossa lojinha"; a de reserva quando não sobra uma frase inteira."""
    import re
    texto = " ".join(str(chamada or "").split())
    if not re.search(rf"\b{_FORA_DO_VIDEO}\b", texto, re.I):
        return texto
    resto = re.sub(_ONDE_NAO_EXISTE, "", texto, flags=re.I).rstrip(" ,;:-")
    certo = len(resto.split()) >= 3 and not re.search(rf"\b{_FORA_DO_VIDEO}\b", resto, re.I)
    return resto + (texto[-1] if texto[-1:] in "!?" and resto[-1:] not in "!?" else "") if certo else CHAMADA_DE_RESERVA


def em_duas_frases(chamada):
    """A chamada com as duas frases separadas: "Garanta o seu! Toque aqui embaixo"."""
    import re
    return re.sub(_COLADAS, lambda achado: f"{achado.group(1)}! {achado.group(2).capitalize()}", chamada or "", flags=re.I)


# "Garanta o seu calça jeans" e "o seu kit taças e bowl de vidro" (amostra de 28/12/2026): a IA copia o "o seu" do pedido sem o fazer
# concordar com o produto. O servidor acerta pela terminação do nome dele; o que ela não diz (tênis, kit, sofá) fica como veio, e os
# nomes que enganam (o pijama, o porta-joias, a moto) estão nas duas listas.
_O_SEU = r"\b([oa]s?) (seus?|suas?) (\w+)\b(?!-)"
_DELE_EM_A = {"pijama", "mapa", "sistema", "aroma", "programa", "cinema", "planeta", "dia", "diadema", "ima",
              *"porta guarda para lava seca saca tira corta limpa cata mata apara conta tapa puxa quebra vira espanta espreme afia".split()}
_DELA_EM_O = {"moto", "foto", "flor", "cor", "oculos"}
_KIT_SEM_O_DE = (r"\b(kit|jogo|conjunto) (?!(?:de|do|da|dos|das|com|sem|para|pra|mais|tr[êe]s|seis|dois|duas|v[áa]rios|v[áa]rias|simples|gr[áa]tis)\b)"
                 r"([^\W\d]+s)\b")


def com_o_nome_certo(chamada):
    """A chamada com "o seu" concordando com o nome do produto ("a sua calça jeans") e com o "de" do kit ("kit de taças")."""
    import re

    def acertar(achado):
        artigo, dono, nome = achado.groups()
        simples = "".join(_sem_acento(nome))
        um_so = simples[:-1] if simples.endswith("s") else simples
        if {simples, um_so} & (_DELE_EM_A | _DELA_EM_O):
            return achado.group(0)
        dela = bool(re.search(r"(?:a|[çs]ão|ções|sões|dades?|gem|gens)$", nome[:-1] if nome.endswith("as") else nome, re.I))
        dele = not dela and bool(re.search(r"(?:o|or|ores)$", nome[:-1] if nome.endswith("os") else nome, re.I))
        if not dela and not dele:
            return achado.group(0)
        varios = nome.endswith("s")
        certo = (("as suas" if varios else "a sua") if dela else ("os seus" if varios else "o seu"))
        return f"{certo.capitalize() if artigo[0].isupper() else certo} {nome}" if certo != f"{artigo} {dono}".lower() else achado.group(0)

    return re.sub(_KIT_SEM_O_DE, r"\1 de \2", re.sub(_O_SEU, acertar, chamada or "", flags=re.I), flags=re.I)


# Nos estilos do servidor, a legenda da fala vai grande no meio da tela: com a pessoa (ou a nossa narração) já chamando para o
# produto, a caixa vermelha do fim dizia a mesma coisa ao mesmo tempo ("clica no carrinho abaixo" na legenda e "toque no
# produto aqui embaixo" na caixa, na amostra de 24/12/2026). A chamada fica só na voz, com a seta de sempre.
CHAMADA_NA_FALA = (r"\b(?:cli(?:ca|que|car)|to(?:ca|que|car) (?:no|na|aqui|em)|garant(?:a|e|ir) (?:j[aá] )?[oa]s? s(?:eu|ua)s?|"
                   r"carrinho|sacolinha|link|compr(?:e|a) (?:agora|j[aá]|aqui|[oa] s(?:eu|ua))|"
                   r"pe(?:ga|gue) (?:j[aá] )?[oa] s(?:eu|ua))\b")
PROCESSO_DA_CHAMADA_DO_FIM = "edição do vídeo: chamada do fim"
NA_VOZ = "só na voz, que já chama"
EM_CIMA_DA_LEGENDA = "ficou de fora: cairia em cima da legenda"          # estilos_da_edicao.a_chamada_tapa


def a_fala_ja_chama(textos):
    """Alguém no vídeo (ou a nossa narração) já chama para o produto? (as legendas da fala)"""
    import re
    return any(re.search(CHAMADA_NA_FALA, str(legenda[2]), re.I) for legenda in (textos or {}).get("legendas") or ())


PROCESSO_DA_PROMESSA = "edição do vídeo: promessa nos textos"
SEM_PROMESSA, PROMESSA_TIRADA = "sem promessa", "com promessa, tirada"


def _dito(textos, nome):
    """O nome do anúncio e a fala do vídeo: o que alguém disse do produto (promessas.sem_prova)."""
    return " ".join([nome or "", *(str(trecho[2]) for trecho in textos.get("legendas") or () if len(trecho) > 2)])


def _sem_promessa_nos_textos(textos, nome, visto=""):
    """
    Os nossos textos sem a vantagem e a frase do começo que prometem saúde ou o que o vídeo não mostra (promessas.promessa) ou que afirmam
    o que ninguém disse nem mostrou (promessas.sem_prova; visto: o que a IA vê no vídeo): a frase "Meu pé não cansa o dia todo" abriu a
    amostra de um chinelo em 24/12/2026. Muda textos e o devolve.
    """
    onde = []
    for chave, rotulo in (("vantagem", "a vantagem"), ("gancho", "a frase do começo")):
        if promessas.promessa(textos.get(chave), nome) or promessas.sem_prova(textos.get(chave), _dito(textos, nome), visto):
            textos[chave] = ""
            onde.append(rotulo)
    registro_processos.registrar("shopee_video", PROCESSO_DA_PROMESSA, PROMESSA_TIRADA if onde else SEM_PROMESSA,
                                 ", ".join(onde), ok=True)
    return textos


def _sem_promocao_nos_textos(textos, cupom=""):
    """
    Os nossos textos sem preço, desconto, promoção nem pressa inventada (fala_de_promocao), e a chamada sem mandar para
    um lugar que não existe no vídeo (chamada_no_lugar_certo). Muda textos e o devolve.
    """
    onde = []
    if textos.get("chamada"):
        certa = chamada_no_lugar_certo(textos["chamada"])
        if certa != " ".join(textos["chamada"].split()):
            textos["chamada"] = certa
            onde.append("o lugar na chamada")
    for chave, rotulo in (("vantagem", "a vantagem"), ("gancho", "a frase do começo"), ("chamada", "a chamada")):
        if fala_de_promocao(textos.get(chave), com_cupom=bool(cupom) and chave == "chamada"):
            textos[chave] = CHAMADA_DE_RESERVA if chave == "chamada" else ""
            onde.append(rotulo)
    registro_processos.registrar("shopee_video", PROCESSO_DA_PROMOCAO, PROMOCAO_TIRADA if onde else SEM_PROMOCAO,
                                 ", ".join(onde), ok=True)
    return textos


# A frase do começo é a que faz a pessoa parar de rolar o feed (P343 2). Pedida junto com os outros campos do vídeo, ela
# saía fraca: nas amostras de 23/12, "Achei na Shopee o chinelo perfeito" e "Achei na Shopee a serra mármore", que
# servem para qualquer produto ou só dizem o nome dele. Por isso, a IA que vê o vídeo diz os fatos ("mostra" e "dor",
# _FATOS_NO_PROMPT), e a frase ganha uma pergunta só dela, com QUADROS_DA_FRASE quadros do vídeo (sem eles, ela inventava
# o que não se vê: "não pinica", "não rasga") e OPCOES_DA_FRASE opções, da melhor para a pior; o servidor confere cada uma
# (por_que_a_frase_do_comeco_nao_serve) e fica com a primeira que serve. Sem nenhuma, vale a da 1ª resposta. O tamanho
# pedido é menor que o que cabe (TAMANHO_PEDIDO), porque a IA conta as letras por baixo. Decisão do Claude pela P449 1
# (23/12/2026): DECISOES.md, Shopee Vídeo.
OPCOES_DA_FRASE = 8
QUADROS_DA_FRASE = 5
TAMANHO_PEDIDO = 40
MAXIMO_DO_FATO = 300
PROCESSO_DA_MELHOR_FRASE = "edição do vídeo: frase do começo escolhida"
UMA_DAS_OPCOES, A_DA_PRIMEIRA_RESPOSTA, SEM_NENHUMA_FRASE = "uma das opções", "a da 1ª resposta", "nenhuma: o nome no lugar"
SEM_AS_OPCOES = "a IA não deu as opções"
# A legenda da fala vem logo depois da frase: nas malas de 31/12/2026, sem as opções da IA, a frase da 1ª resposta era a própria primeira
# fala ("Vai viajar e quer praticidade..."), e a tela disse a mesma coisa duas vezes seguidas. A vantagem vai no lugar dela.
REPETE_A_FALA, A_VANTAGEM_NO_LUGAR = "repete a primeira fala", "a vantagem, no lugar da que repete a fala"
COMECO_DA_FALA, IGUAIS_A_FALA, PARTE_REPETIDA = 1.5, 3, 0.75
# As opções passam por uma 2ª pergunta, só de quem lê: um tênis abriu com "POV: você esqueceu que o dia tem dez horas" (26/12/2026), que
# segue todas as regras e não quer dizer nada. Quem escreveu a lista a tinha posto na frente.
PROCESSO_DE_QUEM_LE = "edição do vídeo: frases do começo lidas de novo"
LIDAS_DE_NOVO, SEM_QUEM_LEIA = "lidas de novo", "sem resposta"
PROMPT_DE_QUEM_LE = (
    "Um vídeo curto da Shopee vai abrir com uma destas frases, sozinha na tela, antes de o produto aparecer.\n"
    "O produto: {nome}\n"
    "O que o vídeo mostra: {mostra}\n"
    "As frases:\n{lista}\n"
    "{duas_falas}"
    "Leia cada uma como quem rola o feed e nunca viu este vídeo. Ficam de fora a que não faz sentido sozinha ou precisa ser lida duas "
    "vezes (ex., para um tênis: \"você esqueceu que o dia tem dez horas\"), a que ninguém falaria assim no dia a dia e a que diz do "
    "produto o que o vídeo não mostra.\n"
    "Responda só com o JSON, com os números das que ficam, da que mais dá vontade de continuar assistindo para a que menos dá: "
    "{{\"ordem\": [2, 5, 1]}}")
NAS_DUAS_FALAS = "Na que tem \"A Shopee:\", a resposta é o próprio produto, que aparece logo depois dela.\n"
FRASE_LONGA = "longa demais"
FORA_DA_FORMULA, FORMULA_FORA_DA_VEZ = "fora da fórmula", "na fórmula, fora da vez"
SERVE_PARA_QUALQUER = "serve para qualquer produto"
SO_O_NOME = "só diz o nome do produto"
SO_DESCREVE = "só descreve o produto"
# "Relógio igualzinho ao caro" (amostra de 23/12) diz que o produto é cópia de outro, e a Shopee pune a cópia como contrafeito.
PARECE_COPIA = "parece cópia de outro produto"
_COPIA = re.compile(r"\b(?:igual(?:zinh[oa])?s?|id[êe]ntic[oa]s?|parecid[oa]s?|a cara) (?:a|à|ao|aos|às|com|d[oae])\b.*"
                    r"\b(?:car[oa]s?|marcas?|famos[oa]s?|originais|original|importad[oa]s?|grife)\b|\br[ée]plica|\bimita|\bprimeira linha\b",
                    re.IGNORECASE)
PALAVRAS_GENERICAS = {"perfeito", "perfeita", "perfeitos", "perfeitas", "ideal", "ideais", "incrivel", "incriveis",
                      "maravilhoso", "maravilhosa", "sensacional", "imperdivel", "top", "milagroso", "milagrosa"}
SEM_PESO_NA_FRASE = {"achei", "na", "shopee", "pov", "voce", "eu", "este", "esta", "esse", "essa", "estes", "estas", "esses",
                     "essas", "um", "uma", "novo", "nova", "olha", "veja", "conheca", "achou", "comprou", "encontrou",
                     "tem", "usa", "muito", "bem", "mais"}
# O que faz uma frase curta dizer algo ("o varal que some", "a serra sem pó"), mesmo com uma palavra só além do nome.
LIGA_A_VANTAGEM = {"que", "sem", "nao", "nunca", "pra", "para", "ate", "sozinho", "sozinha"}
PROMPT_DA_FRASE_DO_COMECO = (
    "Você escreve a frase que aparece nos 3 primeiros segundos de um vídeo curto de produto da Shopee, para quem está "
    "rolando o feed parar e assistir.\n"
    "O produto: {nome}\n"
    "O que o vídeo mostra: {mostra}\n"
    "O incômodo de quem procura este produto: {dor}\n"
    "Vão junto alguns quadros do vídeo, na ordem.\n"
    "Escreva {quantas} frases diferentes entre si, {jeito}. Cada frase:\n"
    "- é como uma pessoa conta para uma amiga: fala do que ela ganha, do que sente ou do incômodo que acaba. Descrever o "
    "produto não serve, porque a imagem já mostra (não: \"Vestido de renda com babados\"; sim: \"Já sei com que roupa eu "
    "vou na festa\");\n"
    "- só serve para este produto: nada de \"perfeito\", \"ideal\", \"incrível\", \"de verdade\", nem só o nome dele;\n"
    "- usa a palavra que todo mundo conhece, e não o nome técnico;\n"
    "- não promete o que não dá para ver nos quadros, como \"não machuca\", \"não escorrega\", \"não cansa\", \"não rasga\", "
    "\"é seguro\", \"não esquenta\" ou \"dura mais\", nem resultado no corpo de quem usa (\"meu cabelo parou de cair\", "
    "\"minha pele clareou\"), nem pela queixa de outro produto (\"Chega de relógio que descarrega\" promete que este não "
    "descarrega);\n"
    "- não aumenta o que o vídeo diz: se ele fala em menos óleo, a frase não diz sem óleo;\n"
    "- se fala em voz alta sem travar;\n"
    "- tem de 4 a 8 palavras e no máximo {maximo} caracteres, contando os espaços;\n"
    "- não tem marca, preço, desconto, promoção, pressa (\"antes que acabe\"), emoji nem hashtag.\n"
    "Responda só com o JSON, da melhor para a pior: {{\"frases\": [\"...\", \"...\"]}}")
# Quem se reconhece na frase para de rolar: a frase que diz para quem é o produto (aula 318 do curso 25) só entra quando
# ele é mesmo de um grupo, e só na metade sem a fórmula, porque as da P390 1 têm o começo fixo.
_FRASES_DE_HOJE = (
    "de curiosidade ou de emoção (ex., para um mop: \"Nunca mais torci o pano na mão\"; para uma forma de gelo: \"Olha "
    "como o gelo sai fácil\"). Se o produto é de um grupo certo de pessoas (quem tem gato, quem mora de aluguel, quem tem "
    "bebê, quem usa óculos), duas das frases dizem esse grupo logo no começo (ex., para um arranhador: \"Quem tem gato em "
    "casa vai entender\"; para um gancho que não fura: \"Quem mora de aluguel precisa disso\"; para um tira-pelos: \"Se você "
    "tem cachorro, precisa ver isso\"); se ele serve para todo mundo, nenhuma")
# Os outros jeitos dessa metade, cada um só quando combina com o produto. Cada vídeo recebe JEITOS_POR_VIDEO deles, sorteados: com todos
# no mesmo pedido, a IA passa do tamanho, e as aberturas de um vídeo e do outro saem iguais (decisão do Claude pela P449 1, 28/12/2026:
# DECISOES.md, Shopee Vídeo.). A que manda parar com o incômodo ("Pare de...") e a pergunta com "Olha isso" vêm do livrinho dos ganchos da
# aula 101 do curso 26: das 51 dele, as que o robô pode dizer sem ter comprado nem testado o produto e sem falar de preço. A que junta o
# que a pessoa ama com o trabalho que ela odeia é das mais vistas do perfil que vende, na aula 6 do curso 32. E o espanto, a comparação e
# a de quem vai comprar vêm das cem frases da aula 1 do curso 35.
JEITOS_POR_VIDEO = 3
JEITOS_DA_FRASE_DE_HOJE = (
    "Quando o incômodo de quem procura o produto é uma coisa que a pessoa faz e que este produto dispensa, uma das frases manda parar "
    "com ela, começando por \"Pare de\" (ex., para um mop: \"Pare de torcer o pano na mão\"; para um passador a vapor: \"Pare de "
    "montar a tábua de passar\")",
    "Uma das frases é a pergunta a quem vive o incômodo, acabando em \"Olha isso\", só quando os quadros mostram ele resolvido (ex., "
    "para uma forma de gelo: \"Seu gelo nunca sai da forma? Olha isso\"; para um organizador: \"Sua gaveta não fecha? Olha isso\")",
    "Quando este produto tira o trabalho de uma coisa de que a pessoa gosta, uma das frases junta as duas, começando por \"Ama\" e com "
    "\"mas odeia\" no meio (ex., para um ralador de coco: \"Ama coco fresco, mas odeia tirar a polpa?\"; para um mop: \"Ama casa limpa, "
    "mas odeia torcer o pano?\")",
    "Quando o produto faz uma coisa que ninguém espera dele e os quadros mostram, uma das frases é o espanto, começando por \"Espera "
    "aí...\" (ex., para um mop: \"Espera aí... um rodo que torce sozinho?\"; para um varal: \"Espera aí... um varal que some?\")",
    "Quando o produto faz o serviço de uma coisa que todo mundo tem em casa, uma das frases compara os dois, começando por \"É tipo\" "
    "e com \"só que\" no meio (ex., para um miniaspirador: \"É tipo um aspirador, só que pro teclado\"; para uma centrífuga de salada: "
    "\"É tipo um secador, só que de salada\")",
    "Uma das frases fala com quem está para comprar um produto deste, começando por \"Antes de comprar\" e acabando no que os quadros "
    "mostram de diferente nele (ex., para uma mochila: \"Antes de comprar mochila, olha os bolsos\"; para uma panela: \"Antes de comprar "
    "panela, olha essa tampa\")")


def _frases_de_hoje():
    """O pedido das frases da metade sem a fórmula, com os jeitos da vez, sorteados."""
    return ". ".join((_FRASES_DE_HOJE, *random.sample(JEITOS_DA_FRASE_DE_HOJE, JEITOS_POR_VIDEO)))


_FRASES_NA_FORMULA = (
    "três começando exatamente por \"Achei na Shopee\" e o que ele faz, como um achado (ex., para um varal: \"Achei na "
    "Shopee o varal que some na parede\"), três começando exatamente por \"POV: você\" e a pessoa com o incômodo "
    "resolvido (ex., para um mop: \"POV: você não torce mais o pano na mão\") e duas começando exatamente por \"Eu:\" e a "
    "queixa de quem ainda não tem este produto, com um pouco de graça: logo depois dela a tela mostra \"A Shopee:\", que o robô "
    "escreve, e o produto aparece, como a resposta (ex., para um tênis: \"Eu: não tenho um tênis que combina com tudo\"; para um "
    "organizador: \"Eu: nunca acho nada nesta gaveta\")")


def _quadros_para_a_ia(video, quantos=QUADROS_DA_FRASE):
    """Alguns quadros do vídeo, na ordem, como a IA os recebe junto de um pedido de texto ([(bytes, tipo)]); [] sem ele."""
    if not video:
        return []
    with tempfile.TemporaryDirectory() as pasta:
        videos.quadros(video, pasta, quantos=quantos, largura=320)
        imagens = []
        for nome in sorted(os.listdir(pasta)):
            with open(os.path.join(pasta, nome), "rb") as quadro:
                imagens.append((quadro.read(), "image/jpeg"))
    return imagens


def _lidas_de_novo(frases, nome, mostra):
    """As opções só com as que fazem sentido para quem lê, na ordem dessa leitura (PROMPT_DE_QUEM_LE); sem a resposta, como vieram."""
    import asyncio
    import json
    import re

    import api_gemini
    lista = "\n".join(f"{numero}. {cena_da_frase.com_a_resposta(frase, ' / ')}" for numero, frase in enumerate(frases, 1))
    duas_falas = NAS_DUAS_FALAS if any(map(cena_da_frase.em_duas_falas, frases)) else ""
    try:
        resposta = asyncio.run(api_gemini.gerar_texto_gemini(
            PROMPT_DE_QUEM_LE.format(nome=nome, mostra=mostra, lista=lista, duas_falas=duas_falas)))
        ordem = json.loads(re.search(r"\{.*\}", resposta or "", re.S).group(0))["ordem"]
        ficam = list(dict.fromkeys(numero for numero in ordem if type(numero) is int and 1 <= numero <= len(frases)))
    except Exception:
        ficam = []
    registro_processos.registrar("shopee_video", PROCESSO_DE_QUEM_LE, LIDAS_DE_NOVO if ficam else SEM_QUEM_LEIA,
                                 f"{len(ficam)} de {len(frases)} ficam" if ficam else "", ok=None)
    return [frases[numero - 1] for numero in ficam] or frases


def opcoes_da_frase_do_comeco(nome, dados, formula=False, video=None):
    """
    As opções da frase do começo que a IA escreve pelos fatos do vídeo (dados, a 1ª resposta dela: "mostra" e "dor") e
    pelos quadros dele, lidas de novo por ela (_lidas_de_novo), da melhor para a pior; [] sem os fatos ou sem a resposta. formula: na
    vez da fórmula da P390 1.
    """
    import asyncio
    import json
    import re

    import api_gemini
    mostra, dor = (" ".join(str((dados or {}).get(chave) or "").split())[:MAXIMO_DO_FATO] for chave in ("mostra", "dor"))
    if not mostra:
        return []
    pedido = PROMPT_DA_FRASE_DO_COMECO.format(
        nome=nome, mostra=mostra, dor=dor or "(não se sabe)", quantas=OPCOES_DA_FRASE, maximo=TAMANHO_PEDIDO,
        jeito=_FRASES_NA_FORMULA if formula else _frases_de_hoje())
    try:
        resposta = asyncio.run(api_gemini.gerar_texto_gemini(pedido, imagens=_quadros_para_a_ia(video)))
        frases = json.loads(re.search(r"\{.*\}", resposta or "", re.S).group(0))["frases"]
        frases = [frase.strip() for frase in frases if isinstance(frase, str) and frase.strip()][:2 * OPCOES_DA_FRASE]
    except Exception:
        return []
    return _lidas_de_novo(frases, nome, mostra) if len(frases) > 1 else frases


def _frase_limpa(frase):
    """A frase do começo só com as letras da fonte, sem o ponto do fim; na das duas falas, sem a resposta, que a cena põe."""
    limpa = _so_letras(frase, 10 ** 6).rstrip(" .")
    return re.sub(r"[\s/|,.;-]*\b(?:a\s+)?shopee\s*:\s*$", "", limpa, flags=re.I) if cena_da_frase.em_duas_falas(limpa) else limpa


def por_que_a_frase_do_comeco_nao_serve(frase, nome, formula=False, marcas=(), dito=None, visto=""):
    """
    O porquê fixo de uma opção da frase do começo não servir; "" quando ela serve. dito e visto: o que a fala e a imagem do vídeo provam
    (promessas.sem_prova); sem o dito, só o nome.
    """
    limpa = _frase_limpa(frase)
    palavras = _sem_acento(limpa)
    if not palavras:
        return SEM_FRASE
    if len(limpa) > MAXIMO_DO_GANCHO:
        return FRASE_LONGA
    if letras_fora_do_portugues(limpa):
        return LETRA_FORA
    if na_formula(limpa) != bool(formula):
        return FORA_DA_FORMULA if formula else FORMULA_FORA_DA_VEZ
    if tem_marca(limpa, marcas or ()):
        return COM_A_MARCA
    if _COPIA.search(limpa):
        return PARECE_COPIA
    if fala_de_promocao(frase):
        return COM_PROMOCAO
    if promessas.promessa(limpa, nome):
        return promessas.promessa(limpa, nome)
    if promessas.sem_prova(limpa, nome if dito is None else dito, visto):
        return promessas.AFIRMA_SEM_PROVA
    if PALAVRAS_GENERICAS & set(palavras) or " de verdade" in " ".join(palavras):
        return SERVE_PARA_QUALQUER
    do_nome = [p for p in _sem_acento(nome) if p not in PALAVRAS_DE_LIGACAO]
    com_peso = [p for p in palavras if p not in SEM_PESO_NA_FRASE and p not in PALAVRAS_DE_LIGACAO]
    diz = [p for p in com_peso if not any(p == outra or _mesmo_comeco(p, outra) for outra in do_nome)]
    if not diz:
        return SO_O_NOME
    # O achado é o produto: "Achei na Shopee a comidinha pronta", numa forma de gelo, promete outra coisa.
    if palavras[:3] == ["achei", "na", "shopee"] and len(diz) == len(com_peso):
        return SEM_O_PRODUTO
    # A que começa pelo produto ("Vestido de renda com babados") ou só põe um adjetivo nele ("o chinelo macio") diz o que
    # a imagem já mostra.
    if not formula and comeca_pelo_produto(limpa, nome) or len(diz) < 2 and not LIGA_A_VANTAGEM & set(palavras):
        return SO_DESCREVE
    return ""


def repete_a_fala(frase, legendas):
    """A frase diz o mesmo que a primeira fala do vídeo (a legenda que começa em até COMECO_DA_FALA segundos)?"""
    primeira = {palavra for inicio, _fim, texto, *_resto in legendas or () if inicio <= COMECO_DA_FALA for palavra in _sem_acento(texto)}
    com_peso = [palavra for palavra in _sem_acento(frase) if palavra not in PALAVRAS_DE_LIGACAO]
    iguais = sum(palavra in primeira or any(_mesmo_comeco(palavra, outra) for outra in primeira) for palavra in com_peso)
    return iguais >= IGUAIS_A_FALA and iguais >= PARTE_REPETIDA * len(com_peso)


def _com_a_melhor_frase(textos, opcoes, nome, formula=False, marcas=(), visto="", de_novo=None):
    """
    Troca a frase do começo de textos pela primeira das opções (opcoes_da_frase_do_comeco) que serve, na vez da fórmula de
    preferência a que não é da fórmula do vídeo anterior dela (a_ultima_formula). Sem nenhuma, a IA escreve outras uma vez (de_novo), e,
    sem nenhuma outra vez, fica a da 1ª resposta, que ninguém conferiu, menos a que serve para qualquer produto: "Achado incrível que
    vai facilitar seu dia" abriu o exemplo de um relógio (27/12/2026). A que repete a primeira fala (repete_a_fala) dá lugar à vantagem,
    quando ela serve de frase. O registro diz só qual opção foi ou os porquês fixos. visto: o que a IA vê no vídeo. Muda textos e o
    devolve.
    """
    nomes, falas = f"{nome} {textos.get('nome', '')}", textos.get("legendas")

    def por_que_nao(frase, formula):
        return (por_que_a_frase_do_comeco_nao_serve(frase, nomes, formula, marcas, _dito(textos, nome), visto)
                or (REPETE_A_FALA if repete_a_fala(frase, falas) else ""))
    porques, servem = [], []
    for pedir in (lambda: opcoes, de_novo):
        for numero, opcao in enumerate(pedir() if pedir and not servem else [], 1):
            porque = por_que_nao(opcao, formula)
            if porque:
                porques.append(porque)
            else:
                servem.append((numero, _frase_limpa(opcao)))
    if servem:
        ultima = a_ultima_formula() if formula else ""
        numero, textos["gancho"] = next((serve for serve in servem if ultima and qual_formula(serve[1]) != ultima), servem[0])
        registro_processos.registrar("shopee_video", PROCESSO_DA_MELHOR_FRASE, UMA_DAS_OPCOES, f"a {numero}ª", ok=True)
        return textos
    qual = A_DA_PRIMEIRA_RESPOSTA
    if PALAVRAS_GENERICAS & set(_sem_acento(textos.get("gancho"))):
        qual, textos["gancho"] = SEM_NENHUMA_FRASE, ""
    elif repete_a_fala(textos.get("gancho"), falas) and textos.get("vantagem") and not por_que_nao(textos["vantagem"], False):
        qual, textos["gancho"], textos["vantagem"] = A_VANTAGEM_NO_LUGAR, textos["vantagem"], ""
    registro_processos.registrar("shopee_video", PROCESSO_DA_MELHOR_FRASE, qual, ", ".join(sorted(set(porques))) or SEM_AS_OPCOES, ok=None)
    return textos


# Nenhum texto nosso traz o nome de uma marca: a regra da Shopee e a do Rafael (P345 1). O pedido já proíbe, e mesmo
# assim uma das capas das amostras de 22/12 saiu com a marca do kit. Por isso, a IA diz também as marcas que vê
# (_MARCAS_NO_PROMPT), e o servidor confere cada texto com elas: a frase da capa que traz uma volta à IA e, se insistir,
# dá lugar ao nome sem ela; do nome e da chamada saem só as palavras da marca; a vantagem e a frase do começo que a
# trazem ficam de fora (sem a palavra, a frase perderia o sentido). O registro diz em quais textos, nunca a marca.
COM_A_MARCA = "com o nome de uma marca"
PROCESSO_DA_MARCA = "edição do vídeo: marca nos textos"
SEM_MARCA, MARCA_TIRADA, MARCAS_SEM_RESPOSTA = "sem marca", "com marca, tirada", "a IA não disse as marcas"
MENOR_MARCA = 3                     # letras: menos que isso casaria com qualquer texto
NUNCA_E_MARCA = {"shopee"}          # a chamada do fim fala dela
# As marcas que o povo usa como nome da coisa: a IA que procura "a palavra que todo mundo conhece" escreveu "maquita" no
# lugar de serra mármore (amostras de 23/12), e não a deu como marca. Contam em todo texto nosso.
MARCAS_QUE_VIRARAM_NOME = [[marca] for marca in (
    "maquita", "makita", "babyliss", "gilete", "gillette", "durex", "tupperware", "bombril", "xerox", "pirex", "havaiana",
    "havaianas", "crocs", "stanley", "lego", "nike", "adidas", "iphone", "samsung")] + [["super", "bonder"]]
# O que sobra do nome sem a marca e não diz o que é o produto ("Kit").
SO_O_COLETIVO = {"kit", "conjunto", "combo", "jogo", "par", "caixa", "linha", "colecao", "produto", "item"}


def marcas_do_produto(bruto):
    """As marcas que a IA deu, cada uma em palavras simples (["marca", "tal"]); None quando a lista não veio."""
    if not isinstance(bruto, list):
        return None
    marcas = []
    for item in bruto:
        palavras = _sem_acento(item) if isinstance(item, str) else []
        uteis = set(palavras) - PALAVRAS_DE_LIGACAO - SO_O_COLETIVO - NUNCA_E_MARCA
        if uteis and len("".join(palavras)) >= MENOR_MARCA and palavras not in marcas:
            marcas.append(palavras)
    return marcas


def _lugares_da_marca(texto, marcas):
    """Quais palavras do texto (os lugares em texto.split()) são o nome de uma das marcas, sem acento nem maiúsculas."""
    pedacos = [(i, pedaco) for i, palavra in enumerate((texto or "").split()) for pedaco in _sem_acento(palavra)]
    achados = set()
    for marca in (*(marcas or ()), *MARCAS_QUE_VIRARAM_NOME):
        for n in range(len(pedacos) - len(marca) + 1):
            if [pedaco for _i, pedaco in pedacos[n:n + len(marca)]] == marca:
                achados.update(i for i, _pedaco in pedacos[n:n + len(marca)])
    return achados


def tem_marca(texto, marcas):
    """O texto traz o nome de uma das marcas (marcas_do_produto) ou de uma que virou nome da coisa ("maquita")?"""
    return bool(_lugares_da_marca(texto, marcas))


def sem_a_marca(texto, marcas):
    """
    O texto sem as palavras da marca, nem a palavra de ligação que só levava a ela ("Kit da Marca Tal": "Kit"); "" quando
    o que sobra não diz o que é o produto (SO_O_COLETIVO).
    """
    fora = _lugares_da_marca(texto, marcas)
    if not fora:
        return texto
    ficam = []
    for i, palavra in enumerate(texto.split()):
        if i not in fora:
            ficam.append(palavra)
            continue
        while ficam and ficam[-1].lower() in PALAVRAS_DE_LIGACAO:
            ficam.pop()
    limpo = " ".join(ficam).strip(" ,.-:")
    return limpo if set(_sem_acento(limpo)) - PALAVRAS_DE_LIGACAO - SO_O_COLETIVO else ""


def _sem_marca_nos_textos(textos, marcas):
    """
    Os nossos textos sem o nome das marcas (marcas_do_produto): o nome e a chamada perdem só as palavras dela, e a
    vantagem e a frase do começo que a trazem ficam de fora. As marcas vão em textos["marcas"], para os textos dos
    estilos (estilos_da_edicao). Muda textos e o devolve.
    """
    onde = ["a capa"] if COM_A_MARCA in (textos.get("capa_de_novo"), textos.get("sem_a_capa")) else []
    for chave, rotulo in (("nome", "o nome"), ("vantagem", "a vantagem"), ("gancho", "a frase do começo"),
                          ("chamada", "a chamada")):
        if tem_marca(textos.get(chave), marcas):
            textos[chave] = sem_a_marca(textos[chave], marcas) if chave in ("nome", "chamada") else ""
            onde.append(rotulo)
    if marcas is None:
        registro_processos.registrar("shopee_video", PROCESSO_DA_MARCA, MARCAS_SEM_RESPOSTA, ", ".join(onde), ok=None)
        return textos
    textos["marcas"] = marcas
    registro_processos.registrar("shopee_video", PROCESSO_DA_MARCA, MARCA_TIRADA if onde else SEM_MARCA,
                                 ", ".join(onde), ok=True)
    return textos


def por_que_a_frase_nao_serve(frase, nome, marcas=(), anuncio=""):
    """O porquê fixo da frase da capa (já limpa) não seguir a regra (P122 e P345 1); "" quando ela segue."""
    if not frase:
        return SEM_FRASE
    if len(frase) > MAXIMO_DA_CAPA:
        return LONGA_DEMAIS
    if not PALAVRAS_DA_CAPA[0] <= len(frase.split()) <= PALAVRAS_DA_CAPA[1]:
        return FORA_DAS_PALAVRAS
    if tem_marca(frase, marcas):
        return COM_A_MARCA
    if fala_de_promocao(frase):
        return COM_PROMOCAO
    if promessas.promessa(frase, nome) or promessas.sem_prova(frase, nome):
        return promessas.promessa(frase, nome) or promessas.AFIRMA_SEM_PROVA
    if not comeca_pelo_produto(frase, nome, anuncio):
        return SEM_O_PRODUTO
    return ""


def _enxuta(frase):
    """A frase da capa sem o elogio vazio do fim e, maior que o limite, com a medida curta ("5 litros", "5L")."""
    palavras = frase.split()
    while palavras and (_sem_acento(palavras[-1]) or [""])[0] in ELOGIO_VAZIO:
        palavras.pop()
        while palavras and _sem_acento(palavras[-1]) and _sem_acento(palavras[-1])[0] in PALAVRAS_DE_LIGACAO | SO_COM_O_ELOGIO:
            palavras.pop()
    frase = " ".join(palavras)
    for medida, curta in MEDIDAS_CURTAS if len(frase) > MAXIMO_DA_CAPA else ():
        frase = re.sub(rf"(\d) ?{medida}\b", rf"\g<1>{curta}", frase, flags=re.I)
    return frase


def _frase_que_serve(bruto, nome, marcas=(), anuncio=""):
    """
    (frase, porquê) da frase da capa que veio da IA: a frase limpa (_enxuta) e "" quando ela segue a regra;
    senão, o porquê fixo. Com letra que não existe no português, a IA corrige uma vez
    (_texto_certo); a frase maior que o limite não é cortada (cortada, perderia o sentido).
    """
    frase = _enxuta(_so_letras(bruto, 10 ** 6))
    porque = por_que_a_frase_nao_serve(frase, nome, marcas, anuncio)
    if porque:
        return frase, porque
    certa = _texto_certo(frase, MAXIMO_DA_CAPA)
    if not certa:
        return frase, LETRA_FORA
    return certa, por_que_a_frase_nao_serve(certa, nome, marcas, anuncio)


def _explicacao_para_a_ia(frase, porque, marcas=()):
    """O que estava errado na frase de antes, para o pedido de novo à IA."""
    if porque == COM_A_MARCA:
        nomes = ", ".join(" ".join(marca) for marca in marcas if tem_marca(frase, [marca]))
        return f"\"{frase}\" traz o nome de uma marca ({nomes}): sem ele, diga o tipo do produto e para que serve"
    if porque == LONGA_DEMAIS:
        return f"\"{frase}\" tem {len(frase)} caracteres, mais que {MAXIMO_DA_CAPA}"
    if porque == FORA_DAS_PALAVRAS:
        return f"\"{frase}\" tem {len(frase.split())} palavra(s)"
    if porque == SEM_O_PRODUTO:
        return f"\"{frase}\" não começa pelo que é o produto"
    if porque == LETRA_FORA:
        return f"\"{frase}\" tem letra que não existe no português"
    return "a frase não veio"


def _pedir_a_frase_de_novo(textos, frase, porque, marcas=()):
    """A frase da capa que a IA reescreveu, numa chamada só de texto; "" sem resposta."""
    import asyncio

    import api_gemini
    pedido = PROMPT_DA_FRASE_DA_CAPA.format(
        minimo=PALAVRAS_DA_CAPA[0], maximo_de_palavras=PALAVRAS_DA_CAPA[1], maximo=MAXIMO_DA_CAPA,
        nome=textos.get("nome") or "o do vídeo", vantagem=textos.get("vantagem") or "a que o vídeo mostra",
        porque=_explicacao_para_a_ia(frase, porque, marcas))
    try:
        resposta = asyncio.run(api_gemini.gerar_texto_gemini(pedido))
    except Exception:
        resposta = ""
    linhas = [linha.strip() for linha in str(resposta or "").splitlines() if linha.strip()]
    return linhas[0].strip("\"'“”").rstrip(".") if linhas else ""


def _com_a_frase_da_capa(bruto, textos, marcas=(), anuncio=""):
    """
    Põe em textos["capa"] a frase da capa (P122): dos jeitos que a IA escreveu (bruto, a lista ou um só), o 1º que
    segue a regra (por_que_a_frase_nao_serve), com o número dele em textos["capa_opcao"] quando não é o 1º. Sem nenhum,
    o 1º volta à IA uma vez, só a frase, com o que estava errado, e textos["capa_de_novo"] guarda o porquê dele. Sem
    nenhuma certa, textos["sem_a_capa"] guarda o porquê da 2ª, e a capa vai com o nome (frase_da_capa). Muda textos e o
    devolve.
    """
    nome = textos.get("nome", "")
    opcoes = [str(opcao or "") for opcao in (bruto if isinstance(bruto, list) else [bruto])][:OPCOES_DA_CAPA] or [""]
    recusadas = []
    for numero, opcao in enumerate(opcoes, 1):
        frase, porque = _frase_que_serve(opcao, nome, marcas, anuncio)
        if not porque:
            textos.update({"capa": frase}, **({"capa_opcao": numero} if numero > 1 else {}))
            return textos
        recusadas.append((frase, porque))
    frase, porque = recusadas[0]
    textos["capa_de_novo"] = porque
    # Sem o nome nem a vantagem, a IA não teria de onde tirar a frase: sem pedir de novo.
    pedida = _pedir_a_frase_de_novo(textos, frase, porque, marcas) if nome or textos.get("vantagem") else ""
    nova, porque_da_nova = _frase_que_serve(pedida, nome, marcas, anuncio)
    if porque_da_nova:
        textos["sem_a_capa"] = porque_da_nova
    else:
        textos["capa"] = nova
    return textos


def registro_da_frase(textos, frase):
    """
    (resultado, detalhe, ok) da frase da capa para o registro: "curta", "curta na 2ª vez" (com o
    porquê da 1ª), "o nome (sem a curta)" ou "a vantagem (sem a curta nem o nome)" (com o porquê
    das duas), e as letras da frase.
    """
    letras = f"{len(frase)} letras"
    primeira = textos.get("capa_de_novo", "")
    if textos.get("capa"):
        if primeira:
            return "curta na 2ª vez", f"a 1ª: {primeira}; {letras}", True
        return "curta", (f"a {textos['capa_opcao']}ª opção; " if textos.get("capa_opcao") else "") + letras, True
    resultado = "o nome (sem a curta)" if textos.get("nome") else "a vantagem (sem a curta nem o nome)"
    if primeira:
        return resultado, f"a 1ª: {primeira}; a 2ª: {textos.get('sem_a_capa', SEM_FRASE)}; {letras}", None
    return resultado, letras, None


def frase_da_capa(textos):
    """
    A frase da capa com chamada: a da IA, o nome do produto como o comprador procura, com a vantagem
    só se couber (P122 e P345 1); sem ela nem na 2ª vez, o nome genérico do produto, que diz o que ele
    é (o que não cabe numa linha vai em duas); sem o nome, a vantagem.
    Escolhas do Rafael (02/11, P131; 30/11, P345 1): DECISOES.md, Shopee Vídeo.
    """
    return textos.get("capa") or textos.get("nome") or textos.get("vantagem", "")


def sem_a_cor_de_fora(frase, foto):
    """
    A frase da capa sem a cor do fim dela quando a foto do anúncio (bytes), logo abaixo, mostra o produto de outra cor
    ("Jaqueta de yoga rosa" com a jaqueta branca vira "Jaqueta de yoga"); com menos de duas palavras de sobra, como veio.
    """
    palavras = frase.split()
    if len(palavras) < 3 or palavras[-2].lower() in ANTES_DA_COR:
        return frase
    nome = palavras[-1].lower().strip(".,!")
    nome = nome if nome in CORES_DO_PRODUTO else nome[:-1] + "o"
    cor = VERMELHO_DO_DESTAQUE if nome == "vermelho" else cor_do_produto(nome)
    return frase if cor is None or nome in SEM_COR or aparece_na_foto(foto, cor) else " ".join(palavras[:-1])


def _lado_no_prompt(lado):
    """
    O que os pedidos à IA dizem do lado da miniatura (P192 1): o canto que ela olha primeiro, o do lado da
    miniatura, e o outro canto de cima, para onde ela pode ir (P213 1). Sem a miniatura, o de sempre.
    """
    comeco, fim, _desde, _ate = canto_olhado(lado)
    outro_comeco, outro_fim, _desde, _ate = canto_olhado(outro_canto(lado))
    nomes = ("à esquerda", "à direita") if lado == MINIATURA_A_ESQUERDA else ("à direita", "à esquerda")
    return {"canto_no_prompt": nomes[0], "canto_de": comeco, "canto_ate": fim,
            "outro_canto_no_prompt": nomes[1], "outro_de": outro_comeco, "outro_ate": outro_fim}


def _em_segundos(segundos):
    """Os segundos como o pedido à IA diz (0,3)."""
    return f"{segundos:.1f}".replace(".", ",")


def _momentos_no_prompt(momentos):
    """
    O que os pedidos à IA dizem dos momentos dos nossos textos (momentos: [(início, fim)], momentos_dos_textos),
    para ela dizer os lugares livres em cada um (P220 1); nada sem os momentos.
    """
    import json

    if not momentos:
        return {"lugares_nos_momentos": "", "chave_dos_momentos": ""}
    nomes = [NOMES_DAS_PARTES[parte] for parte in PARTES_DOS_TEXTOS if parte]
    ditos = [f"o {n}º ({texto}) de {_em_segundos(inicio)} s a {_em_segundos(fim)} s"
             for n, ((inicio, fim), texto) in enumerate(zip(momentos, nomes), 1)]
    lista = ", ".join(ditos[:-1]) + " e " + ditos[-1] if len(ditos) > 1 else ditos[0]
    exemplo = json.dumps(EXEMPLO_DOS_MOMENTOS[:len(momentos)], ensure_ascii=False)
    return {"lugares_nos_momentos": _LUGARES_NOS_MOMENTOS_NO_PROMPT.format(momentos=lista, exemplo=exemplo),
            "chave_dos_momentos": f"\"lugares_nos_momentos\": {exemplo}, "}


def prompt_dos_textos(nome, lado=MINIATURA_A_DIREITA, momentos=(), cupom="", formula=False):
    """
    O pedido dos textos do vídeo que vai ao ar, com o canto do lado da miniatura (P192 1) e os momentos dos nossos
    textos (momentos_dos_textos; sem eles, só os lugares do vídeo todo). Com o cupom (o cupom do vídeo que vale agora,
    P313 1), a chamada fala dele (_CUPOM_NA_CHAMADA). Com formula=True (a vez da fórmula, P390 1), a frase do começo
    é pedida numa das fórmulas (_GANCHO_NA_FORMULA), no lugar da de hoje.
    """
    pedido = PROMPT_DOS_TEXTOS.format(nome=nome, cupom_na_chamada=_CUPOM_NA_CHAMADA.format(cupom=cupom) if cupom else "",
                                      **_lado_no_prompt(lado_olhado(lado)), **_momentos_no_prompt(momentos))
    return pedido.replace(_GANCHO_NO_PROMPT, _GANCHO_NA_FORMULA) if formula else pedido


def prompt_das_versoes(nome, lado=MINIATURA_A_DIREITA, momentos=()):
    """O pedido dos textos do exemplo com as versões, com o canto do lado da miniatura (P192 1) e os momentos."""
    return PROMPT_DAS_VERSOES.format(nome=nome, **_lado_no_prompt(lado_olhado(lado)), **_momentos_no_prompt(momentos))


def lado_olhado(lado):
    """O canto que a IA olha: o da miniatura; sem ela, o de sempre (à direita)."""
    return MINIATURA_A_ESQUERDA if lado == MINIATURA_A_ESQUERDA else MINIATURA_A_DIREITA


def _o_que_o_leitor_achou(achados):
    """O texto_do_criador.achar que correu ao lado da IA; None quando ele falhou ou passou do tempo."""
    try:
        return achados.result(timeout=texto_do_criador.ESPERA)
    except Exception as e:
        logger.warning(f"⚠️ [Edição] O leitor do texto do criador falhou: {type(e).__name__}")
        return None


def textos_da_tela(video, nome, lado=MINIATURA_A_DIREITA, cupom="", formula=None, frase=""):
    """
    {"nome", "vantagem", "capa", "chamada", "lugares", "lugares_nos_momentos", "texto_no_video", "parte_com_texto",
    "canto_ocupado", "outro_canto_ocupado", "por_cima"} que a IA escreveu vendo o vídeo, só o que veio certo; {} sem
    resposta. Com a frase da capa pedida de novo, "capa_de_novo" (e, sem ela, "sem_a_capa") diz
    por quê (_com_a_frase_da_capa). A IA olha o canto do lado da miniatura (lado, escolha do painel,
    P192 1), e "lado_olhado" guarda o da esquerda (sem ele, foi o da direita, o de sempre). Com o cupom (o cupom do
    vídeo que vale agora), a chamada fala dele, e o registro conta se ela falou (P313 1). Com formula (o vídeo na
    medição da frase do começo, P390 1: True na vez da fórmula, False na de hoje), "abertura" diz como a frase saiu
    (abertura_dos_textos); sem ela (None), o vídeo fica de fora da medição, sem a chave. frase: a frase do começo que o Claude
    escolheu para este vídeo, no lugar da que a IA escreveria.
    """
    olhado = lado_olhado(lado)
    duracao = videos.duracao(video)
    momentos = momentos_dos_textos(duracao)
    # O leitor do servidor procura o texto do criador enquanto a IA responde (texto_do_criador).
    leitor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    achados = leitor.submit(texto_do_criador.achar, video)
    leitor.shutdown(wait=False)
    dados = _resposta_da_ia(video, prompt_dos_textos(nome, olhado, momentos, cupom, formula=bool(formula)))
    if cupom and dados:
        usou = ps.fala_do_cupom(dados.get("chamada"))
        registro_processos.registrar("shopee_video", PROCESSO_DO_CUPOM_NA_CHAMADA,
                                     "com o cupom" if usou else "sem o cupom",
                                     "" if usou else "a IA não falou do cupom na chamada", ok=None)
    textos = _com_o_gancho(dados, _vantagem_e_chamada(
        dados, _nome_lugar_e_falas(dados, _duracao_dos_trechos(duracao, dados), momentos)))
    # Só este pedido traz a frase da capa; sem resposta da IA, não há o que pedir de novo.
    if dados:
        textos = texto_do_criador.juntar(textos, _o_que_o_leitor_achou(achados))
        # A IA disse os lugares dos 3 momentos (a frase, a vantagem e a chamada): as manchetes vão no vidro (P442 1).
        textos[CHAVE_DAS_MANCHETES] = MANCHETES_NO_VIDRO
        cenas = cena_da_frase.da_resposta(dados)
        if cenas:
            textos["cenas"] = cenas
        onde = cena_da_frase.produto_no_comeco(dados.get("produto_em"))
        if onde:
            textos["produto_em"] = onde
        if dados.get("tira") in (cena_da_frase.TIRA_DE_DEDO, cena_da_frase.TIRA_LARGA, cena_da_frase.OUTRA_TIRA):
            textos["tira"] = dados["tira"]
        if olhado != MINIATURA_A_DIREITA:
            textos["lado_olhado"] = olhado
        marcas = marcas_do_produto(dados.get("marcas"))
        # A pergunta da frase do começo corre ao lado das outras: o vídeo pedido na hora não espera por ela (P447 1).
        ao_lado = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        opcoes = None if frase else ao_lado.submit(contextvars.copy_context().run, opcoes_da_frase_do_comeco,
                                                   textos.get("nome") or nome, dados, bool(formula), video)
        ao_lado.shutdown(wait=False)
        textos = _sem_marca_nos_textos(_com_a_frase_da_capa(dados.get("capa"), textos, marcas, nome), marcas)
        visto = str(dados.get("mostra") or "")
        textos = _sem_promessa_nos_textos(_sem_promocao_nos_textos(textos, cupom), nome, visto)
        # Sem a miniatura, o canto dela não precisa da 2ª pergunta.
        if lado != SEM_MINIATURA:
            textos = _conferir_o_canto(video, textos, olhado)
        textos = _com_a_fala_certa(video, textos)
        if opcoes:
            textos = _com_a_melhor_frase(textos, opcoes.result(), nome, bool(formula), marcas, visto, lambda: opcoes_da_frase_do_comeco(
                textos.get("nome") or nome, dados, bool(formula), video))
    textos = _revisar_ortografia(textos)
    if frase and textos:
        textos["gancho"] = _frase_limpa(frase)
    if formula is not None and textos:
        textos["abertura"] = abertura_dos_textos(textos, formula)
    return textos


def _falas(bruto):
    """Os trechos com fala que a IA deu ([(início, fim)], em segundos); None quando não vieram certos."""
    if not isinstance(bruto, list):
        return None
    falas = []
    for trecho in bruto:
        try:
            inicio, fim = float(trecho[0]), float(trecho[1])
        except (TypeError, ValueError, IndexError):
            return None
        if fim > inicio >= 0:
            falas.append((inicio, fim))
    return falas


def _segundos_da_ia(tempo):
    """O tempo que a IA escreveu, em segundos: 5, 5.2, "5.2" ou "00:05" (minutos e segundos)."""
    minutos, _dois_pontos, segundos = str(tempo).rpartition(":")
    return float(segundos) + 60 * float(minutos or 0)


def _trecho_da_fala(trecho):
    """(início, fim, texto) de um trecho da fala que a IA deu, se ele é certo: com o começo antes do fim e o
    texto com as letras do português (o trecho com letra de outra língua sai); senão, None. O começo vale também com o
    nome que ela às vezes dá ao campo, "comeco"."""
    if not isinstance(trecho, dict):
        return None
    try:
        inicio, fim = _segundos_da_ia(trecho.get("inicio", trecho.get("comeco"))), _segundos_da_ia(trecho.get("fim"))
    except ValueError:
        return None
    texto = _so_letras(str(trecho.get("texto") or ""), 10 ** 6)
    if texto and fim > inicio >= 0 and not letras_fora_do_portugues(texto):
        return inicio, fim, texto
    return None


def _legendas(bruto):
    """
    As legendas da fala que a IA deu ([(início, fim, texto)], em ordem), só os trechos certos
    (_trecho_da_fala); None quando a lista não veio.
    """
    if not isinstance(bruto, list):
        return None
    return sorted(trecho for trecho in map(_trecho_da_fala, bruto) if trecho)


# Por que o vídeo vai sem as legendas da fala (textos fixos: o registro e o checkup contam por eles).
SEM_FALA = "ninguém fala em português no vídeo"
LEGENDA_JA_NO_VIDEO = "o vídeo já tem a fala escrita na tela"
SEM_AS_LEGENDAS_DA_IA = "a IA não deu as legendas"
SO_CANTO = "só canto: a letra da música não ganha legenda"


def legendas_da_fala(textos):
    """
    ([(início, fim, texto)], porquê): as legendas da fala que vão no vídeo, e o porquê fixo quando não
    vai nenhuma. Escolha do Rafael (01/11, P118): DECISOES.md, Shopee Vídeo.
    """
    if textos.get("legenda_no_video"):
        return [], LEGENDA_JA_NO_VIDEO
    if "legendas" not in textos:
        return [], SEM_AS_LEGENDAS_DA_IA
    if not textos["legendas"]:
        return [], SO_CANTO if textos.get("so_canto") else SEM_FALA
    return list(textos["legendas"]), ""


# A fala que a 1ª resposta não ouviu: no vídeo da sapateira (29/11), o locutor narrava do começo ao fim, sem
# aparecer, e a IA respondeu que ninguém falava. Quando ela dá o vídeo sem fala (legendas []) e sem a fala escrita
# na tela, e o reconhecimento de voz do servidor ouve nele PALAVRAS_PARA_CONFERIR palavras ou mais, a IA ouve o
# vídeo de novo, com o que o reconhecimento ouviu (PROMPT_DA_FALA), e diz se é fala em português, de quem aparece
# ou de quem narra, ou se é música, canto ou outra língua; sendo fala, as legendas são as dessa resposta (P118).
# O registro diz o que ela achou, só com números.
PALAVRAS_PARA_CONFERIR = 5
MAXIMO_DO_OUVIDO = 1500
PROCESSO_DA_FALA_CONFERIDA = "edição do vídeo: fala conferida"
FALA_ACHADA = "com fala"
FALA_NAO_ACHADA = "sem fala"
FALA_SEM_RESPOSTA = "sem resposta"
PROMPT_DA_FALA = (
    "Ouça o vídeo. O reconhecimento de voz ouviu nele estas palavras: \"{ouvido}\"\n"
    "Diga se o vídeo tem fala em português do Brasil: a voz de alguém que aparece no vídeo ou a de quem narra sem "
    "aparecer (narração, locutor ou voz gerada por computador). Música, canto e fala em outra língua não contam: "
    "\"fala\", true ou false.\n"
    "Com fala, escreva as legendas do que é falado, com a ortografia e a acentuação certas: \"legendas\", a lista "
    "dos trechos na ordem, cada um com o começo e o fim em segundos desde o começo do vídeo e o texto falado. O "
    "texto é exatamente o que foi dito, palavra por palavra, do começo ao fim da fala: sem resumir, sem encurtar, "
    "sem trocar palavras e sem pular nenhuma frase; as palavras ouvidas acima ajudam, mas vale o que o áudio diz. "
    "Um trecho por frase (ou pedaço de frase) dita de uma vez. Sem fala, \"legendas\": [].\n"
    "Responda só com um JSON, como {{\"fala\": true, \"legendas\": [{{\"inicio\": 0.0, \"fim\": 2.0, "
    "\"texto\": \"...\"}}]}}."
)


def _conferir_a_fala(video, textos):
    """
    O vídeo que a IA deu sem fala (legendas []) e sem a fala escrita na tela, conferido pelo reconhecimento de voz
    (videos.palavras_faladas): com PALAVRAS_PARA_CONFERIR palavras ou mais ouvidas, a IA ouve o vídeo de novo
    (PROMPT_DA_FALA) e, sendo fala em português, as legendas dela entram em textos. Muda textos e o devolve.
    """
    if textos.get("legendas") != [] or textos.get("legenda_no_video"):
        return textos
    palavras = videos.palavras_faladas(video)
    if not palavras or len(palavras) < PALAVRAS_PARA_CONFERIR:
        return textos
    ouvido = " ".join(palavra for _inicio, _fim, palavra in palavras)[:MAXIMO_DO_OUVIDO]
    dados = _resposta_da_ia(video, PROMPT_DA_FALA.format(ouvido=ouvido.replace('"', "'")))
    ouvidas = f"{len(palavras)} palavra(s) no reconhecimento de voz"
    if not isinstance(dados.get("fala"), bool):
        registro_processos.registrar("shopee_video", PROCESSO_DA_FALA_CONFERIDA, FALA_SEM_RESPOSTA, ouvidas)
        return textos
    legendas = _legendas(dados.get("legendas")) if dados["fala"] else None
    if legendas:
        textos["legendas"] = legendas
        registro_processos.registrar("shopee_video", PROCESSO_DA_FALA_CONFERIDA, FALA_ACHADA,
                                     f"{len(legendas)} trecho(s); {ouvidas}", ok=True)
    else:
        porque = "a IA deu fala, sem as legendas" if dados["fala"] else "música, canto ou outra língua"
        registro_processos.registrar("shopee_video", PROCESSO_DA_FALA_CONFERIDA, FALA_NAO_ACHADA,
                                     f"{porque}; {ouvidas}")
    return textos


# A letra cantada nunca ganha legenda: só a fala (P118 e a entrada de 29/11). No vídeo dos bodies infantis de 20/12,
# com um funk cantado do começo ao fim e ninguém falando, as legendas saíram com a letra da música, embora os dois
# pedidos de cima digam que canto não conta: num pedido com muitas tarefas, a IA escreveu o que ouviu. Por isso, todo
# vídeo que fica com legendas passa por uma pergunta só sobre isso (PROMPT_DA_LETRA_CANTADA): só canto, as legendas
# saem; canto e fala juntos, ficam só as da fala que essa resposta escreve (sem elas, nenhuma: na dúvida, a letra não
# entra); sem canto, ficam como estão. Sem a resposta, ficam como estão, e o registro diz por quê. A fala dessa resposta só
# entra quando repete PARTE_DA_FALA das palavras da 1ª escuta: no vídeo do gabinete de 01/01/2027, de voz enrolada, a 1ª
# ouviu três frases, e esta, um pedaço de uma; a legenda pela metade, ou do que ninguém entendeu, é pior do que nenhuma.
# Pedido do Rafael (20/12/2026): DECISOES.md, Shopee Vídeo.
PARTE_DA_FALA = 0.5
PROCESSO_DA_LETRA_CANTADA = "edição do vídeo: letra cantada"
SO_A_LETRA, LETRA_E_FALA, SEM_LETRA, LETRA_SEM_RESPOSTA = "só canto", "canto e fala", "sem canto", "sem resposta"
PROMPT_DA_LETRA_CANTADA = (
    "Ouça o som do vídeo inteiro, com atenção às vozes.\n"
    "\"canto\": true quando alguém canta no vídeo: a letra de uma música cantada (o rap e o funk também), mesmo "
    "baixinha e mesmo junto com alguém falando; false quando ninguém canta.\n"
    "\"fala\": true quando alguém fala no vídeo (conversando, explicando, mostrando o produto ou narrando), com a voz "
    "de quem aparece ou de quem narra sem aparecer; false quando ninguém fala. A letra cantada nunca é fala.\n"
    "Com canto e fala juntos, escreva as legendas só do que é falado, nunca da letra cantada, com a ortografia e a "
    "acentuação certas: \"legendas\", a lista dos trechos na ordem, com todas as frases faladas do começo ao fim, cada um "
    "com \"inicio\" e \"fim\", em segundos desde o começo do vídeo, e \"texto\", o que é falado, palavra por palavra. Nos "
    "outros casos, \"legendas\": [].\n"
    "Responda só com um JSON, como {\"canto\": false, \"fala\": true, \"legendas\": []}."
)


def _sem_a_letra_cantada(video, textos):
    """
    O vídeo que fica com legendas da fala, conferido pela pergunta da letra cantada (PROMPT_DA_LETRA_CANTADA): só
    canto, nenhuma legenda (e textos["so_canto"], para o porquê de legendas_da_fala); canto e fala, só as da fala, quando
    as duas escutas ouvem a mesma coisa (PARTE_DA_FALA); sem canto ou sem a resposta, como estão. Muda textos e o devolve.
    """
    legendas = textos.get("legendas")
    if not legendas or textos.get("legenda_no_video"):
        return textos
    dados = _resposta_da_ia(video, PROMPT_DA_LETRA_CANTADA)
    canto, fala = dados.get("canto"), dados.get("fala")
    trechos = f"{len(legendas)} trecho(s) de legenda"
    if not isinstance(canto, bool) or not isinstance(fala, bool):
        registro_processos.registrar("shopee_video", PROCESSO_DA_LETRA_CANTADA, LETRA_SEM_RESPOSTA, trechos)
        return textos
    if not canto:
        registro_processos.registrar("shopee_video", PROCESSO_DA_LETRA_CANTADA, SEM_LETRA, trechos, ok=True)
        return textos
    so_da_fala = (_legendas(dados.get("legendas")) or []) if fala else []
    antes, agora = ([_palavra_simples(palavra) for _inicio, _fim, texto, *_tempos in lista for palavra in texto.split()]
                    for lista in (legendas, so_da_fala))
    iguais = len(_pares_com_o_som(antes, agora))
    if iguais < PARTE_DA_FALA * len(antes):
        so_da_fala = []
    textos["legendas"] = so_da_fala
    textos["com_canto"] = True
    if not so_da_fala:
        textos["so_canto"] = True
    registro_processos.registrar("shopee_video", PROCESSO_DA_LETRA_CANTADA, LETRA_E_FALA if fala else SO_A_LETRA,
                                 f"{trechos}; {len(so_da_fala)} só da fala"
                                 + (f", {iguais} de {len(antes)} palavra(s) iguais nas duas escutas" if fala else ""), ok=True)
    return textos


# A legenda que não bate com a voz. A IA escreve a fala vendo o vídeo, e às vezes troca uma palavra pelo que está na
# imagem ou pula uma frase: nas amostras de 22/12, "flores lindas" saiu "lavandas lindas" num vídeo, e noutro faltou a
# 1ª frase inteira. Por isso, as palavras de conteúdo que o reconhecimento de voz do servidor ouviu e a legenda não tem
# (o_que_nao_bate) vão a uma pergunta só sobre elas (PROMPT_DA_LEGENDA_CONFERIDA), e a legenda nova só entra quando não
# deixa mais palavras de fora do que a de antes: o reconhecimento também erra, e quem decide é a IA, ouvindo de novo. O
# ponto em que as duas soam igual (MESMO_SOM) não vai à pergunta: ali quem errou foi o reconhecimento, e a IA, com o texto
# dele na frente, copiava o erro (no vídeo do carregador de 01/01/2027, "que praticidade" virou "aqui para a cidade", e
# "retráteis", "retrátas"); na resposta, a palavra copiada dele que soa como a de antes também volta à de antes. O
# vídeo em que alguém canta fica de fora: nele, o reconhecimento ouve a letra da música, que nunca entra (20/12). O
# registro diz como ficou, só com números. A legenda diz exatamente o que a voz diz: DECISOES.md, Shopee Vídeo.
PROCESSO_DA_LEGENDA_CONFERIDA = "edição do vídeo: legenda conferida com a voz"
LEGENDA_BATE, LEGENDA_CORRIGIDA = "bate com a voz", "corrigida"
LEGENDA_MANTIDA, LEGENDA_SEM_RESPOSTA = "a de antes ficou", "sem resposta"
LEGENDA_DO_ROTEIRO = "o texto da nossa narração"
LETRAS_DE_CONTEUDO = 4          # a palavra ouvida com menos letras não conta: é a que o reconhecimento mais erra
PARECIDA = 0.6                  # "comforto" e "conforto", "adquiro" e "adquire o": a mesma palavra, ouvida de outro jeito
MESMO_SOM = 0.7                 # "que praticidade" e "aqui para a cidade": as mesmas letras, separadas noutras palavras
MAXIMO_DE_PONTOS = 6
PROMPT_DA_LEGENDA_CONFERIDA = (
    "Ouça a fala do vídeo do começo ao fim, com atenção a cada palavra.\n"
    "A legenda dela foi escrita assim: \"{legenda}\"\n"
    "O servidor, pelo som, ouviu assim: \"{ouvido}\"\n"
    "As duas não batem nestes pontos: {pontos}.\n"
    "Ouça esses pontos de novo e escreva a legenda certa da fala inteira: exatamente o que a voz diz, palavra por "
    "palavra, do começo ao fim. Vale só o som, nunca o que aparece na imagem nem o nome do produto. Nenhuma frase fica "
    "de fora, e nada é resumido, encurtado ou trocado por uma palavra parecida. A letra de uma música cantada e a fala "
    "em outra língua não entram. Use a ortografia e a acentuação certas do português do Brasil.\n"
    "\"legendas\": a lista dos trechos na ordem, cada um com o começo e o fim em segundos desde o começo do vídeo e o "
    "texto falado, um trecho por frase (ou pedaço de frase) dita de uma vez.\n"
    "Responda só com um JSON, como {{\"legendas\": [{{\"inicio\": 0.0, \"fim\": 2.0, \"texto\": \"...\"}}]}}."
)


def _palavra_simples(palavra):
    """A palavra sem acento, em minúsculas e só com letras e números."""
    return "".join(_pedacos_da_palavra(palavra))


def _soam_igual(umas, outras):
    """True quando as duas listas de palavras, com as letras juntas, soam como a mesma coisa (MESMO_SOM)."""
    import difflib
    juntas = ["".join(map(_palavra_simples, palavras)) for palavras in (umas, outras)]
    return all(juntas) and difflib.SequenceMatcher(None, *juntas, autojunk=False).ratio() >= MESMO_SOM


def _fora_da_legenda(ouvidas, escritas):
    """As palavras de conteúdo ouvidas que não têm nenhuma parecida entre as escritas (sozinha ou com a vizinha)."""
    import difflib
    escritas = [_palavra_simples(palavra) for palavra in escritas]
    escritas += ["".join(par) for par in zip(escritas, escritas[1:])]
    fora = []
    for ouvida in ouvidas:
        simples = _palavra_simples(ouvida)
        if len(simples) < LETRAS_DE_CONTEUDO or simples.isdigit() or ouvida.lower().strip(",.:;!?") in PALAVRAS_DE_LIGACAO:
            continue
        if not any(difflib.SequenceMatcher(None, simples, escrita).ratio() >= PARECIDA for escrita in escritas):
            fora.append(ouvida)
    return fora


def o_que_nao_bate(legendas, palavras):
    """
    [(o que a legenda diz, o que o servidor ouviu, quantas palavras de conteúdo ficaram de fora)] em cada ponto em que
    a legenda da IA ([(início, fim, texto)]) troca ou pula uma palavra de conteúdo que o reconhecimento de voz ouviu
    ([(início, fim, palavra)]). O ponto com número de um dos lados ("100%" e "cem por cento") fica de fora, como o que soa
    igual (_soam_igual) e a palavra que só a legenda tem: o reconhecimento perde palavras, e a legenda não erra por ter
    uma a mais.
    """
    import difflib
    escritas = [palavra for _inicio, _fim, texto, *_tempos in legendas for palavra in texto.split()]
    ouvidas = [palavra for _inicio, _fim, palavra in palavras]
    comparacao = difflib.SequenceMatcher(None, [_palavra_simples(palavra) for palavra in escritas],
                                         [_palavra_simples(palavra) for palavra in ouvidas], autojunk=False)
    pontos = []
    for tipo, de, ate, do_som, ate_o_som in comparacao.get_opcodes():
        if tipo not in ("replace", "insert"):
            continue
        na_legenda, no_som = escritas[de:ate], ouvidas[do_som:ate_o_som]
        if any(letra.isdigit() for palavra in na_legenda + no_som for letra in palavra):
            continue
        fora = _fora_da_legenda(no_som, na_legenda)
        if fora and not _soam_igual(na_legenda, no_som):
            pontos.append((" ".join(na_legenda), " ".join(no_som), len(fora)))
    return pontos


def _pontos_no_pedido(pontos):
    """Os pontos em que as duas não batem, em palavras, para o pedido à IA (os MAXIMO_DE_PONTOS primeiros)."""
    return "; ".join(f"a legenda diz '{escrito}', e o servidor ouviu '{ouvido}'" if escrito
                     else f"a legenda pula '{ouvido}'" for escrito, ouvido, _quantas in pontos[:MAXIMO_DE_PONTOS])


# A palavra que a IA põe na legenda sem a voz dizer. No vídeo cortado em cima da fala, ela completa o começo: numa amostra
# de 22/12, a voz já entra em "conforto", e a legenda saiu "Procurando conforto" numa vez e "Quer mais conforto" noutra. O
# som mostra: é a palavra que o reconhecimento não ouviu, sem nada ouvido no lugar dela, e que não cabe no tempo entre as
# vizinhas (com ela, a fala passaria de LETRAS_POR_SEGUNDO). Com tempo para ela, fica: o reconhecimento perde palavras.
LETRAS_POR_SEGUNDO = 26             # uma narração rápida fica entre 15 e 20
LEGENDA_SEM_A_INVENTADA = "palavra inventada tirada"


def _pares_com_o_som(escritas, ouvidas):
    """{lugar na legenda: lugar no som} das palavras iguais e, nos trechos diferentes, das parecidas, na ordem."""
    import difflib
    pares = {}
    for tipo, de, ate, do_som, ate_o_som in difflib.SequenceMatcher(None, escritas, ouvidas,
                                                                    autojunk=False).get_opcodes():
        if tipo == "equal":
            pares.update(zip(range(de, ate), range(do_som, ate_o_som)))
            continue
        for k in range(de, ate):
            for n in range(do_som, ate_o_som):
                if difflib.SequenceMatcher(None, escritas[k], ouvidas[n]).ratio() >= PARECIDA:
                    pares[k], do_som = n, n + 1
                    break
    return pares


def _inventadas(escritas, palavras):
    """Os lugares, na legenda, das palavras que a voz não teve tempo de dizer (LETRAS_POR_SEGUNDO)."""
    pares = _pares_com_o_som(escritas, [_palavra_simples(palavra) for _inicio, _fim, palavra in palavras])
    fora, k = set(), 0
    while k < len(escritas):
        if k in pares:
            k += 1
            continue
        fim = k
        while fim < len(escritas) and fim not in pares:
            fim += 1
        antes, depois = pares.get(k - 1), pares.get(fim)
        # Entre duas palavras achadas, ou antes da 1ª, e sem nada ouvido no lugar delas.
        if depois is not None and depois == (0 if antes is None else antes + 1):
            vizinhas = range(k if antes is None else k - 1, fim + 1)
            segundos = palavras[depois][1] - (0.0 if antes is None else palavras[antes][0])
            if sum(len(escritas[j]) for j in vizinhas) > LETRAS_POR_SEGUNDO * segundos:
                fora.update(range(k, fim))
        k = fim
    return fora


def sem_as_inventadas(legendas, palavras):
    """
    (legendas, quantas saíram): as legendas da IA ([(início, fim, texto)]) sem as palavras que a voz não diz, pelas
    ouvidas no som ([(início, fim, palavra)]); a frase que perde a 1ª palavra começa com maiúscula na seguinte.
    """
    escritas = [palavra for _inicio, _fim, texto in legendas for palavra in texto.split()]
    fora = _inventadas([_palavra_simples(palavra) for palavra in escritas], palavras)
    if not fora or len(fora) == len(escritas):
        return legendas, 0
    limpas, k = [], 0
    for inicio, fim, texto in legendas:
        ficam = [palavra for n, palavra in enumerate(texto.split(), k) if n not in fora]
        if ficam and k in fora and texto[:1].isupper():
            ficam[0] = ficam[0][:1].upper() + ficam[0][1:]
        k += len(texto.split())
        if ficam:
            limpas.append((inicio, fim, " ".join(ficam)))
    return limpas, len(fora)


def _conferir_com_o_som(video, textos):
    """
    As legendas da fala conferidas com o que o reconhecimento de voz ouviu: os pontos que não batem corrigidos
    (_corrigir_os_pontos) e sem as palavras que a voz não diz (sem_as_inventadas). Muda textos e o devolve.
    """
    if not textos.get("legendas") or textos.get("legenda_no_video") or textos.get("com_canto"):
        return textos
    palavras = videos.palavras_faladas(video)
    if not palavras or len(palavras) < PALAVRAS_PARA_CONFERIR:
        return textos
    _corrigir_os_pontos(video, textos, palavras)
    textos["legendas"], quantas = sem_as_inventadas(textos["legendas"], palavras)
    if quantas:
        registro_processos.registrar("shopee_video", PROCESSO_DA_LEGENDA_CONFERIDA, LEGENDA_SEM_A_INVENTADA,
                                     f"{quantas} palavra(s)", ok=True)
    return textos


def _sem_copiar_o_reconhecimento(novas, antes, palavras):
    """
    A legenda nova ([(início, fim, texto)]) com as palavras da de antes de volta onde a IA só copiou o que o servidor ouviu
    (palavras) e as duas soam igual (_soam_igual): ali quem errou foi o reconhecimento de voz.
    """
    import difflib
    escritas = [(n, palavra) for n, (_inicio, _fim, texto) in enumerate(novas) for palavra in texto.split()]
    de_antes = [palavra for _inicio, _fim, texto, *_tempos in antes for palavra in texto.split()]
    ouvidas = {_palavra_simples(palavra) for _inicio, _fim, palavra in palavras}
    certas = [[] for _ in novas]
    for tipo, de, ate, da_nova, ate_a_nova in difflib.SequenceMatcher(
            None, [_palavra_simples(palavra) for palavra in de_antes],
            [_palavra_simples(palavra) for _n, palavra in escritas], autojunk=False).get_opcodes():
        trecho = escritas[da_nova:ate_a_nova]
        copiou = (tipo == "replace" and all(_palavra_simples(palavra) in ouvidas for _n, palavra in trecho)
                  and _soam_igual(de_antes[de:ate], [palavra for _n, palavra in trecho]))
        if copiou:
            certas[trecho[0][0]].extend(de_antes[de:ate])
        else:
            for n, palavra in trecho:
                certas[n].append(palavra)
    return [(inicio, fim, " ".join(ficam)) for (inicio, fim, _texto), ficam in zip(novas, certas) if ficam]


def _corrigir_os_pontos(video, textos, palavras):
    """
    Onde uma palavra de conteúdo ouvida (palavras: [(início, fim, palavra)]) ficou de fora da legenda (o_que_nao_bate), a
    IA ouve de novo e escreve a fala inteira (PROMPT_DA_LEGENDA_CONFERIDA), e a legenda nova, sem o que ela só copiou do
    reconhecimento (_sem_copiar_o_reconhecimento), entra quando não deixa mais palavras de fora do que a de antes. Muda
    textos.
    """
    legendas = textos["legendas"]
    pontos = o_que_nao_bate(legendas, palavras)
    if not pontos:
        registro_processos.registrar("shopee_video", PROCESSO_DA_LEGENDA_CONFERIDA, LEGENDA_BATE, "", ok=True)
        return
    escrito = " ".join(texto for _inicio, _fim, texto, *_tempos in legendas)
    ouvido = " ".join(palavra for _inicio, _fim, palavra in palavras)
    dados = _resposta_da_ia(video, PROMPT_DA_LEGENDA_CONFERIDA.format(
        legenda=escrito[:MAXIMO_DO_OUVIDO].replace('"', "'"), ouvido=ouvido[:MAXIMO_DO_OUVIDO].replace('"', "'"),
        pontos=_pontos_no_pedido(pontos).replace('"', "'")))
    novas = _legendas(dados.get("legendas"))
    fora = sum(quantas for *_ponto, quantas in pontos)
    antes = f"{len(pontos)} ponto(s), {fora} palavra(s) fora da legenda"
    if not novas:
        registro_processos.registrar("shopee_video", PROCESSO_DA_LEGENDA_CONFERIDA, LEGENDA_SEM_RESPOSTA, antes)
        return
    novas = _sem_copiar_o_reconhecimento(novas, legendas, palavras)
    agora = sum(quantas for *_ponto, quantas in o_que_nao_bate(novas, palavras))
    corrigiu = agora <= fora
    if corrigiu:
        textos["legendas"] = novas
    registro_processos.registrar("shopee_video", PROCESSO_DA_LEGENDA_CONFERIDA,
                                 LEGENDA_CORRIGIDA if corrigiu else LEGENDA_MANTIDA, f"{antes}, {agora} depois", ok=True)


def _com_a_fala_certa(video, textos):
    """
    As legendas da fala conferidas com o som do vídeo: a fala que a 1ª resposta não ouviu (_conferir_a_fala), a letra
    cantada fora (_sem_a_letra_cantada) e o que não bate com a voz corrigido (_conferir_com_o_som). No vídeo com a nossa
    narração por voz de IA, a legenda é o próprio texto que a voz leu (narracao_shopee_video.legendas_do_roteiro), sem
    perguntar nada à IA. Muda textos e o devolve.
    """
    import narracao_shopee_video
    roteiro = [(inicio, fim, _so_letras(frase, 10 ** 6))
               for inicio, fim, frase in narracao_shopee_video.legendas_do_roteiro(video)]
    if roteiro:
        textos["legendas"], textos["legenda_no_video"] = roteiro, False
        registro_processos.registrar("shopee_video", PROCESSO_DA_LEGENDA_CONFERIDA, LEGENDA_DO_ROTEIRO, "", ok=True)
        return textos
    return _conferir_com_o_som(video, _sem_a_letra_cantada(video, _conferir_a_fala(video, textos)))


# O tempo das legendas da fala vem do som do vídeo (videos.palavras_faladas), palavra por palavra: a IA
# escreve o texto (P118), e cada palavra dela fica no tempo da mesma palavra no áudio; a que o áudio não
# reconheceu fica entre as vizinhas. No vídeo do Rafael das 19:29 de 02/11, o tempo que a IA estima
# vendo o vídeo adiantava as legendas até 2 s da fala. Com menos de PARTE_ACHADA_NO_AUDIO das palavras
# da IA achadas no áudio, ou sem o reconhecimento de voz, as legendas ficam com o tempo da IA, e o
# registro diz por quê. Cada legenda fica na tela até DEPOIS_DA_FALA depois da última palavra dela, ou
# até a seguinte começar. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
PARTE_ACHADA_NO_AUDIO = 0.5
DEPOIS_DA_FALA = 0.3
SEGUNDOS_POR_PALAVRA = 0.3       # a palavra da IA antes da 1ª ou depois da última achada no áudio
PROCESSO_DO_TEMPO_DAS_LEGENDAS = "edição do vídeo: tempo das legendas"
PELO_AUDIO = "pelo áudio"
PELO_TEMPO_DA_IA = "pelo tempo da IA"
SEM_O_RECONHECIMENTO = "sem o reconhecimento de voz"
FALA_NAO_BATEU = "a fala do áudio não bateu com a da IA"


def _pedacos_da_palavra(palavra):
    """A palavra sem acento, em minúsculas e só com letras e números, em pedaços pelo hífen ("mesa-posta": mesa, posta)."""
    import unicodedata
    simples = unicodedata.normalize("NFKD", palavra.casefold()).encode("ascii", "ignore").decode()
    return [p for p in ("".join(c for c in parte if c.isalnum()) for parte in simples.split("-")) if p]


def _preencher_os_tempos(tempos, de_qual=None):
    """
    Dá tempo às palavras que o áudio não reconheceu (None em tempos, [(início, fim)] na ordem): entre as
    vizinhas achadas, repartido igual; antes da 1ª e depois da última, SEGUNDOS_POR_PALAVRA cada uma. Com
    de_qual (a legenda de cada palavra) e um silêncio entre as vizinhas, a palavra fica junto da legenda dela:
    numa amostra de 24/12/2026, o "Toque" da chamada apareceu 8 s antes, colado no fim da frase anterior.
    """
    n = 0
    while n < len(tempos):
        if tempos[n] is not None:
            n += 1
            continue
        fim_da_falta = n
        while fim_da_falta < len(tempos) and tempos[fim_da_falta] is None:
            fim_da_falta += 1
        quantas = fim_da_falta - n
        antes = tempos[n - 1][1] if n else None
        depois = tempos[fim_da_falta][0] if fim_da_falta < len(tempos) else None
        if antes is None:
            antes = max(0.0, depois - quantas * SEGUNDOS_POR_PALAVRA)
        if depois is None or depois < antes:
            depois = antes + quantas * SEGUNDOS_POR_PALAVRA
        if de_qual and n and fim_da_falta < len(tempos) and depois - antes > 2 * quantas * SEGUNDOS_POR_PALAVRA \
                and de_qual[n - 1] != de_qual[fim_da_falta]:
            while n < fim_da_falta and de_qual[n] == de_qual[n - 1]:
                tempos[n] = (antes, antes + SEGUNDOS_POR_PALAVRA)
                antes, n = antes + SEGUNDOS_POR_PALAVRA, n + 1
            ultima = fim_da_falta - 1
            while ultima >= n and de_qual[ultima] == de_qual[fim_da_falta]:
                tempos[ultima] = (depois - SEGUNDOS_POR_PALAVRA, depois)
                depois, ultima = depois - SEGUNDOS_POR_PALAVRA, ultima - 1
            quantas = ultima + 1 - n
        for j in range(quantas):
            passo = (depois - antes) / quantas
            tempos[n + j] = (antes + j * passo, antes + (j + 1) * passo)
        n = fim_da_falta


def legendas_no_tempo_da_fala(legendas, palavras):
    """
    (legendas no tempo do áudio, palavras da IA achadas, palavras da IA): as legendas da IA ([(início,
    fim, texto)]) no tempo das palavras do áudio ([(início, fim, palavra)], do reconhecimento de voz),
    como [(início, fim, texto, tempos)], com tempos = [(início, fim)] de cada palavra do texto, para a
    legenda longa ser dividida no tempo certo (pedacos_da_legenda). As legendas vêm None quando o áudio
    não acha PARTE_ACHADA_NO_AUDIO das palavras da IA.
    """
    import difflib
    da_ia = [(i, palavra) for i, (_inicio, _fim, texto) in enumerate(legendas) for palavra in texto.split()]
    pedacos_da_ia = [(k, pedaco) for k, (_i, palavra) in enumerate(da_ia) for pedaco in _pedacos_da_palavra(palavra)]
    pedacos_do_audio = [(inicio, fim, pedaco) for inicio, fim, palavra in palavras or ()
                        for pedaco in _pedacos_da_palavra(palavra)]
    comparacao = difflib.SequenceMatcher(None, [pedaco for _k, pedaco in pedacos_da_ia],
                                         [pedaco for *_tempo, pedaco in pedacos_do_audio], autojunk=False)
    tempos = [None] * len(da_ia)
    for bloco in comparacao.get_matching_blocks():
        for n in range(bloco.size):
            k = pedacos_da_ia[bloco.a + n][0]
            inicio, fim, _pedaco = pedacos_do_audio[bloco.b + n]
            tempos[k] = (inicio, fim) if tempos[k] is None else (min(tempos[k][0], inicio), max(tempos[k][1], fim))
    achadas = sum(1 for tempo in tempos if tempo is not None)
    if not da_ia or achadas < PARTE_ACHADA_NO_AUDIO * len(da_ia):
        return None, achadas, len(da_ia)
    _preencher_os_tempos(tempos, [i for i, _palavra in da_ia])
    no_tempo, k = [], 0
    for _inicio, _fim, texto in legendas:
        deste = tempos[k:k + len(texto.split())]
        k += len(deste)
        if deste:
            no_tempo.append((round(deste[0][0], 2), round(deste[-1][1] + DEPOIS_DA_FALA, 2), texto,
                             [(round(a, 2), round(b, 2)) for a, b in deste]))
    return sorted(no_tempo, key=lambda legenda: legenda[:2]), achadas, len(da_ia)


def legendas_no_tempo(video, legendas):
    """
    (legendas, resultado, detalhe): as legendas da IA no tempo do áudio do vídeo (legendas_no_tempo_da_fala),
    ou como vieram, com o tempo da IA, e o porquê fixo, para o registro. Sem legendas, (legendas, "", "").
    """
    if not legendas:
        return legendas, "", ""
    palavras = videos.palavras_faladas(video)
    if palavras is None:
        return legendas, PELO_TEMPO_DA_IA, SEM_O_RECONHECIMENTO
    no_tempo, achadas, total = legendas_no_tempo_da_fala(legendas, palavras)
    if no_tempo is None:
        return legendas, PELO_TEMPO_DA_IA, f"{FALA_NAO_BATEU} ({achadas} de {total} palavras no áudio)"
    return no_tempo, PELO_AUDIO, f"{achadas} de {total} palavras no áudio"


def _linhas_da_legenda(texto, cabe):
    """
    As linhas do texto quebradas na largura da legenda (só no espaço comum; cabe(linha) diz se a linha
    cabe nela). Em duas linhas, a quebra que cabe vem de preferência depois de um ponto ou de uma vírgula
    e sem palavra de ligação no fim da 1ª ("Tratamento potente / e duradouro"; a que só cabe com ela fica
    para a letra_e_linhas_da_legenda tentar a letra menor); entre as iguais, a da 1ª linha mais comprida.
    Escolha do Rafael (10/11, P199 1): DECISOES.md, Shopee Vídeo. O texto que não cabe em duas linhas vai
    quebrado palavra a palavra, e a legenda tenta a letra menor ou é dividida antes.
    """
    palavras = texto.split()
    if palavras and cabe(" ".join(palavras)):
        return [" ".join(palavras)], True
    quebras = []
    for i in range(1, len(palavras)):
        primeira, segunda = " ".join(palavras[:i]), " ".join(palavras[i:])
        if cabe(primeira) and cabe(segunda):
            # A 2ª linha só com "DE" ("COM APARÊNCIA / DE", amostra de 24/12/2026) é pior que a 1ª acabar nela.
            nota = (int(palavras[i - 1].lower().strip(",.-:") in PALAVRAS_DE_LIGACAO)
                    + 2 * int(segunda.lower().strip(",.-:") in PALAVRAS_DE_LIGACAO)
                    - int(palavras[i - 1][-1:] in ",;:.!?"))
            quebras.append((nota, -i, [primeira, segunda]))
    if quebras and LINHAS_DA_LEGENDA >= 2:
        return min(quebras)[2], True
    linhas, linha = [], ""
    for palavra in palavras:
        tentativa = f"{linha} {palavra}".strip()
        if not linha or cabe(tentativa):
            linha = tentativa
        else:
            linhas.append(linha)
            linha = palavra
    if linha:
        linhas.append(linha)
    return linhas, all(cabe(t) for t in linhas)


def _ligacao_no_fim_da_linha(linhas):
    """
    Alguma linha, menos a última, termina em palavra de ligação ("com esse kit de / banho de verniz"), ou a última é só uma
    ("com aparência / de").
    """
    return any(linha.split()[-1].lower().strip(",.-:") in PALAVRAS_DE_LIGACAO for linha in linhas[:-1] if linha) \
        or len(linhas) > 1 and linhas[-1].lower().strip(" ,.-:") in PALAVRAS_DE_LIGACAO


@functools.lru_cache(maxsize=16)
def _fonte_da_legenda(tamanho):
    """A letra da legenda da fala neste tamanho (a DejaVu Sans Bold do matplotlib)."""
    import matplotlib
    from PIL import ImageFont
    return ImageFont.truetype(os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf"), tamanho)


def _medida_da_linha(linha, fonte, vezes=1):
    """
    (esquerda, largura) da linha da legenda nesta letra, antes de estreitar: onde o contorno começa, a partir
    do começo do texto, e a largura com o contorno e a sombra. vezes: quantas vezes maior que a da TELA é a letra.
    """
    from PIL import Image, ImageDraw
    rascunho = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    esquerda, _topo, direita, _pe = rascunho.textbbox((0, 0), linha, font=fonte, anchor="ls",
                                                      stroke_width=math.ceil((CONTORNO_DA_LEGENDA + 1) * vezes))
    return esquerda, direita - esquerda + math.ceil((SOMBRA_DA_LEGENDA[0] + 2) * vezes)


def letra_e_linhas_da_legenda(texto):
    """
    (tamanho, linhas) da legenda do texto em CAIXA ALTA: a maior letra de LETRA_DA_LEGENDA em que ele cabe em
    LINHAS_DA_LEGENDA linhas entre ESQUERDA_DA_LEGENDA e DIREITA_DA_LEGENDA, estreitado. A troca de linha que
    deixa palavra de ligação no fim da 1ª só fica quando nenhuma letra menor quebra sem ela (P199 1). None
    quando nem a menor letra cabe; a palavra sozinha que não cabe vem na menor (legenda_da_fala a encolhe).
    """
    texto = " ".join(texto.upper().split())
    if not texto:
        return None
    livre = DIREITA_DA_LEGENDA - ESQUERDA_DA_LEGENDA
    maior, menor = LETRA_DA_LEGENDA
    escolhida = None
    for tamanho in range(maior, menor - 1, -2):
        fonte = _fonte_da_legenda(tamanho)
        linhas, cabe = _linhas_da_legenda(
            texto, lambda linha: _medida_da_linha(linha, fonte)[1] * ESTREITA_DA_LEGENDA <= livre)
        if cabe and len(linhas) <= LINHAS_DA_LEGENDA:
            escolhida = escolhida or (tamanho, linhas)
            if not _ligacao_no_fim_da_linha(linhas):
                return tamanho, linhas
    if escolhida:
        return escolhida
    return None if " " in texto else (menor, [texto])


def legenda_da_fala(texto):
    """
    A legenda (PNG com fundo transparente, bytes): o texto em CAIXA ALTA, na letra grossa estreitada
    (ESTREITA_DA_LEGENDA), branco com contorno preto e a sombra, sem caixa, com as linhas centralizadas, na
    letra e nas linhas de letra_e_linhas_da_legenda. None quando nem a menor letra cabe (o trecho é dividido
    antes); a palavra sozinha que não cabe nem na menor vai encolhida até caber, para nenhuma palavra ficar
    de fora. As medidas são as da TELA, e a imagem sai no tamanho do arquivo (videos.px). Escolha do Rafael (12/11, P214
    1): DECISOES.md, Shopee Vídeo.
    """
    from PIL import Image, ImageDraw
    achada = letra_e_linhas_da_legenda(texto)
    if not achada:
        return None
    tamanho, linhas = achada
    px = videos.px
    fonte, contorno = _fonte_da_legenda(px(tamanho)), px(CONTORNO_DA_LEGENDA)
    livre = math.floor((DIREITA_DA_LEGENDA - ESQUERDA_DA_LEGENDA) * videos.ESCALA)
    medidas = [_medida_da_linha(linha, fonte, videos.ESCALA) for linha in linhas]
    acima, abaixo = fonte.getmetrics()
    folga = px(CONTORNO_DA_LEGENDA + 2)
    dx, dy = (px(anda) for anda in SOMBRA_DA_LEGENDA)
    passo = px(tamanho * ENTRE_AS_LINHAS)
    largura = max(larga for _esquerda, larga in medidas)
    altura = 2 * folga + acima + abaixo + passo * (len(linhas) - 1) + dy
    imagem = Image.new("RGBA", (largura, altura), (0, 0, 0, 0))
    desenho = ImageDraw.Draw(imagem)
    for i, (linha, (esquerda, larga)) in enumerate(zip(linhas, medidas)):
        comeco = ((largura - larga) // 2 + 1 - esquerda, folga + acima + passo * i)
        desenho.text((comeco[0] + dx, comeco[1] + dy), linha, font=fonte, fill=COR_DA_SOMBRA, anchor="ls",
                     stroke_width=contorno + 1, stroke_fill=COR_DA_SOMBRA)
        desenho.text(comeco, linha, font=fonte, fill="white", anchor="ls", stroke_width=contorno, stroke_fill="black")
    escala = min(1.0, livre / (largura * ESTREITA_DA_LEGENDA))
    imagem = imagem.resize((max(1, round(largura * ESTREITA_DA_LEGENDA * escala)), max(1, round(altura * escala))),
                           Image.LANCZOS)
    return _png(imagem)


# Ao dividir um trecho em dois, o corte depois de uma vírgula ou de um ponto vale esta parte do tamanho
# do trecho a mais perto do meio: a legenda fica com a frase inteira quando dá. O corte depois de uma
# palavra de ligação ("com esse kit de / banho de") ou antes do "de" que prende o nome ao que vem antes
# ("banho / de verniz") vale PENALIDADE_DA_LIGACAO a mais longe: a troca de legenda fica nas pausas da
# fala e não separa o nome do produto. Escolha do Rafael (10/11, P199 1): DECISOES.md, Shopee Vídeo.
PREFERENCIA_DA_PONTUACAO = 0.25
PENALIDADE_DA_LIGACAO = 0.25
PRENDEM_AO_ANTERIOR = {"de", "da", "do", "das", "dos"}


def _ponto_de_corte(palavras):
    """
    Onde dividir as palavras em duas partes: perto do meio (em letras), de preferência depois de uma
    pontuação, e não depois de uma palavra de ligação nem antes do "de" que prende o nome ao anterior.
    """
    total = len(" ".join(palavras))
    melhor, nota_melhor = len(palavras) // 2, None
    for i in range(1, len(palavras)):
        nota = abs(total - 2 * len(" ".join(palavras[:i]))) / total
        if palavras[i - 1][-1:] in ",;:.!?":
            nota -= PREFERENCIA_DA_PONTUACAO
        if palavras[i - 1].lower().strip(",.-:") in PALAVRAS_DE_LIGACAO:
            nota += PENALIDADE_DA_LIGACAO
        if palavras[i].lower().strip(",.-:") in PRENDEM_AO_ANTERIOR:
            nota += PENALIDADE_DA_LIGACAO
        if nota_melhor is None or nota < nota_melhor:
            melhor, nota_melhor = i, nota
    return melhor


def pedacos_da_legenda(inicio, fim, texto, tempos=None):
    """
    [(início, fim, texto, imagem)] do trecho: o que não cabe numa legenda (LINHAS_DA_LEGENDA linhas) é
    dividido em dois pelas palavras (_ponto_de_corte), até caber; nenhuma palavra fica de fora (a palavra
    sozinha que não cabe nem na menor letra vai encolhida, legenda_da_fala). Com os tempos de cada palavra
    no áudio ([(início, fim)], legendas_no_tempo_da_fala), a 2ª parte começa quando a 1ª palavra dela é
    dita; sem eles, o tempo é repartido pelo tamanho de cada parte.
    """
    imagem = legenda_da_fala(texto)
    palavras = texto.split()
    if imagem or len(palavras) < 2:
        return [(inicio, fim, texto, imagem)] if imagem else []
    meio = _ponto_de_corte(palavras)
    primeira, segunda = " ".join(palavras[:meio]), " ".join(palavras[meio:])
    if tempos and len(tempos) == len(palavras):
        corte = min(max(tempos[meio][0], inicio), fim)
        return (pedacos_da_legenda(inicio, corte, primeira, tempos[:meio])
                + pedacos_da_legenda(corte, fim, segunda, tempos[meio:]))
    corte = inicio + (fim - inicio) * len(primeira) / (len(primeira) + len(segunda))
    return pedacos_da_legenda(inicio, corte, primeira) + pedacos_da_legenda(corte, fim, segunda)


def _trechos_que_cabem(inicio, fim, texto, tempos=None):
    """[(início, fim, imagem)] do trecho, já dividido em legendas que cabem (pedacos_da_legenda)."""
    return [(comeco, final, imagem) for comeco, final, _texto, imagem in pedacos_da_legenda(inicio, fim, texto, tempos)]


def letreiros_da_fala(legendas, duracao, subida=0):
    """
    [(imagem, início, fim, x, y)]: as legendas da fala no vídeo, cada uma até a seguinte começar,
    dentro da duração do vídeo; o trecho curto demais para ler (MINIMO_NA_TELA) sai. O pé de cada uma
    fica em PE_DA_LEGENDA (subida px mais alto: o vídeo com o Rótulo de IA, SUBIDA_COM_O_ROTULO_DE_IA),
    e ela vai centralizada entre ESQUERDA_DA_LEGENDA e DIREITA_DA_LEGENDA.
    legendas: [(início, fim, texto)], ou com os tempos de cada palavra no áudio no 4º lugar
    (legendas_no_tempo_da_fala).
    """
    pedacos = []
    for inicio, fim, texto, *tempos in sorted(legendas, key=lambda legenda: legenda[:2]):
        pedacos += _trechos_que_cabem(max(0.0, inicio), min(duracao, fim), texto, tempos[0] if tempos else None)
    letreiros = []
    for i, (inicio, fim, imagem) in enumerate(pedacos):
        if i + 1 < len(pedacos):
            fim = min(fim, pedacos[i + 1][0])
        if fim - inicio < MINIMO_NA_TELA:
            continue
        largura, altura = _medidas_do_png(imagem)
        x = ESQUERDA_DA_LEGENDA + (DIREITA_DA_LEGENDA - ESQUERDA_DA_LEGENDA - largura) // 2
        letreiros.append((imagem, round(inicio, 2), round(fim, 2), x, PE_DA_LEGENDA - subida - altura))
    return letreiros


def _medidas_do_png(imagem):
    """(largura, altura) do PNG de um letreiro nas medidas da TELA (ele vem no tamanho do arquivo), do cabeçalho dele (bytes 16 a 24)."""
    return tuple(math.ceil(int.from_bytes(imagem[i:i + 4], "big") / videos.ESCALA) for i in (16, 20))


def horarios_dos_textos(textos, duracao):
    """
    [(texto, início, fim)]: um de cada vez, cada um na sua parte do vídeo remontado; o que não cabe sai. A parte
    None fica vazia, e os outros ficam no tempo da parte deles (a chamada no fim, P343 2; no vídeo comprido, a
    CHAMADA_PERTO_DO_FIM segundos do fim).
    """
    while textos and duracao / len(textos) < 1.5:
        textos = textos[:-1]
    if not textos:
        return []
    parte = duracao / len(textos)
    comecos = [parte * i + 0.3 for i in range(len(textos))]
    if len(textos) == len(PARTES_DOS_TEXTOS):
        comecos[-1] = max(comecos[-1], duracao - CHAMADA_PERTO_DO_FIM)
    return [(texto, round(comecos[i], 2), round(min(parte * (i + 1) - 0.2, comecos[i] + SEGUNDOS_DE_CADA_TEXTO), 2))
            for i, texto in enumerate(textos) if texto is not None]


def _remontagem(video, original, falas):
    """(janelas com fala, trechos do vídeo remontado) pelo movimento do vídeo e pelas falas da IA."""
    com_fala = janelas_com_fala(falas, original, videos.som_por_janela(video, JANELA) if falas is None else ())
    return com_fala, ritmo(videos.movimento(video, QUADROS_DO_MOVIMENTO), original, com_fala=com_fala)


def _segundos_remontados(trechos):
    return sum((fim - inicio) / vel for inicio, fim, vel in trechos)


def _segundos_com_fala(com_fala, original):
    return sum(min(JANELA, original - i * JANELA) for i in com_fala)


def _lugar(lugar):
    """O lugar da IA, se é um que existe; sem ele, LUGAR_PADRAO."""
    return lugar if lugar in LUGARES_DOS_TEXTOS or lugar == SEM_LUGAR else LUGAR_PADRAO


def _em_tres_linhas(texto):
    """O texto do alto que pode ir em LINHAS_DA_FRASE_LONGA: o comprido e o das duas falas, com a resposta na linha de baixo."""
    return len(texto) > MAXIMO_EM_DUAS_LINHAS or "\n" in texto


def _letreiro_no_lugar(texto, fundo, lugar, lado=MINIATURA_A_DIREITA, desce=0):
    """
    (imagem, x, y) do texto da tela (com o fundo; a chamada, na caixa dela; o fundo VIDRO, a manchete no vidro, P442
    1) no lugar (LUGARES_DOS_TEXTOS). Com a miniatura à esquerda (lado, P192 1), o "alto" passa para a direita, ao lado
    dela; sem ela, para o meio. desce: os px que o "alto" desce junto com a miniatura (miniatura_abaixo).
    """
    x_do_lugar, topo, largura_maxima, linhas_maximas = LUGARES_DOS_TEXTOS[lugar]
    if lugar == "alto" and lado != MINIATURA_A_DIREITA:
        x_do_lugar = -x_do_lugar if lado == MINIATURA_A_ESQUERDA else None
    if fundo == FUNDO_DA_CHAMADA:
        imagem = letreiro_da_chamada(texto, largura_maxima, linhas_maximas)
    elif fundo == VIDRO:
        if lugar == "alto" and _em_tres_linhas(texto):
            linhas_maximas = LINHAS_DA_FRASE_LONGA
        imagem = manchete_no_vidro(texto, largura_maxima, linhas_maximas)
    else:
        imagem = letreiro(texto, fundo, largura_maxima, linhas_maximas)
    largura = _medidas_do_png(imagem)[0]
    if x_do_lugar is None:
        x = (TELA[0] - largura) // 2
    else:
        x = TELA[0] + x_do_lugar - largura if x_do_lugar < 0 else x_do_lugar
    if fundo == VIDRO:
        # A sombra do vidro fica na folga do PNG: a caixa dele começa onde começaria a de antes.
        if x_do_lugar is not None:
            x += MARGEM_DO_VIDRO if x_do_lugar < 0 else -MARGEM_DO_VIDRO
        topo -= MARGEM_DO_VIDRO
    return imagem, x, topo + (desce if lugar == "alto" else 0)


def _cobre_o_criador(caixa, inicio, fim, do_criador):
    """
    O texto nosso nesta caixa (x1, y1, x2, y2, em px do vídeo de 720x1280), de início a fim (em segundos), cobre
    alguma das coisas do criador (do_criador: [(esquerda, direita, topo, base, início, fim)], em % do vídeo e em
    segundos), com as folgas FOLGA_DO_CRIADOR e FOLGA_NO_TEMPO_DO_CRIADOR? P212 1.
    """
    for coisa in do_criador:
        comeco, termino = coisa[4:6]
        if comeco - FOLGA_NO_TEMPO_DO_CRIADOR >= fim or termino + FOLGA_NO_TEMPO_DO_CRIADOR <= inicio:
            continue
        if _cruza_a_caixa(coisa, caixa):
            return True
    return False


def _cruza_a_caixa(coisa, caixa):
    """
    A coisa do criador ((esquerda, direita, topo, base, ...), em % do vídeo) passa pela caixa (x1, y1, x2, y2, em
    px do vídeo de 720x1280), com a folga FOLGA_DO_CRIADOR (a IA acerta o lugar só mais ou menos)?
    """
    esquerda, direita, topo, base = coisa[:4]
    x1, y1, x2, y2 = caixa
    largura, altura = TELA
    return (esquerda * largura / 100 - FOLGA_DO_CRIADOR < x2 and direita * largura / 100 + FOLGA_DO_CRIADOR > x1
            and topo * altura / 100 - FOLGA_DO_CRIADOR < y2 and base * altura / 100 + FOLGA_DO_CRIADOR > y1)


# As setinhas e a moldura do cartão somem enquanto uma coisa que o criador pôs por cima do vídeo passa pelo
# lugar delas, e voltam depois: no rascunho do creme de cabelo (vídeo do Rafael das 13:10 de 13/11), as
# setinhas ficavam em cima do começo da 2ª linha da frase da criadora. O lugar e o tempo vêm da mesma resposta
# da IA que diz o que o criador pôs por cima (por_cima, P212 1), com as mesmas folgas; a moldura conta pelas 4
# linhas dela (a coisa do criador dentro do cartão fica embaixo dele, no app). Escolha do Rafael (13/11,
# P218 1): DECISOES.md, Shopee Vídeo.
def caixa_das_setinhas(subida=0):
    """O que se vê das setinhas (x1, y1, x2, y2, em px do vídeo de 720x1280), com a subida do Rótulo de IA."""
    x1, y1, x2, y2 = CAIXA_DAS_SETINHAS
    return x1, y1 - subida, x2, y2 - subida


def o_que_o_app_tapa(largura, rotulo_de_ia=False):
    """
    O filtro do ffmpeg que mostra, num quadro dessa largura, o que o app da Shopee corta (as tiras escuras dos lados) e tapa: a barra de
    busca e o cartão do produto, claros, e a coluna dos ícones, vermelha. Com o Rótulo de IA, o cartão e os ícones ficam mais altos. Só
    para as folhas que o Claude vê antes de um vídeo ir ao Rafael, nunca no vídeo: em 26/12/2026, dois foram com a legenda embaixo do
    cartão, e as folhas não mostravam. DECISOES.md, Trabalho com o Claude.
    """
    vezes, subida = largura / TELA[0], SUBIDA_COM_O_ROTULO_DE_IA if rotulo_de_ia else 0
    esquerda, direita = (round(x * vezes) for x in VISIVEL_NO_APP)
    x1, x2 = (round(CARTAO_DO_PRODUTO[lado] * vezes) for lado in (0, 2))
    y1, y2 = (round((y - subida) * vezes) for y in (COMECO_DO_CARTAO_DO_PRODUTO, FIM_DO_CARTAO_DO_PRODUTO))
    icones, alto = round(COLUNA_DOS_ICONES * vezes), round((ALTO_DOS_ICONES + SUBIDA_COM_O_ROTULO_DE_IA - subida) * vezes)
    caixas = ((0, 0, esquerda, "ih", "black@0.65"), (direita, 0, largura - direita, "ih", "black@0.65"),
              (esquerda, 0, direita - esquerda, round(FIM_DA_BARRA_DE_BUSCA * vezes), "white@0.4"),
              (x1, y1, x2 - x1, y2 - y1, "white@0.5"), (icones, alto, direita - icones, "ih", "red@0.35"))
    return ",".join(f"drawbox=x={x}:y={y}:w={w}:h={h}:color={cor}:t=fill" for x, y, w, h, cor in caixas)


def linhas_da_moldura(subida=0):
    """As 4 linhas da moldura do cartão (x1, y1, x2, y2, em px do vídeo de 720x1280): em cima, embaixo e dos lados."""
    x1, y1, x2, y2 = CARTAO_DO_PRODUTO
    y1, y2 = y1 - subida, y2 - subida
    fora, folga = FOLGA_DO_CARTAO + GROSSURA_DA_MOLDURA_DO_CARTAO, FOLGA_DO_CARTAO
    return [(x1 - fora, y1 - fora, x2 + fora, y1 - folga), (x1 - fora, y2 + folga, x2 + fora, y2 + fora),
            (x1 - fora, y1 - fora, x1 - folga, y2 + fora), (x2 + folga, y1 - fora, x2 + fora, y2 + fora)]


def tempos_sob_o_criador(caixas, por_cima):
    """
    [(início, fim)] em segundos do vídeo, em ordem e sem se sobrepor, em que alguma coisa do criador (por_cima;
    só as que têm o tempo, como nos textos) passa por alguma das caixas (px do vídeo de 720x1280), com as folgas
    de lugar e de tempo da P212 1 e, no fim, a espera de ESPERA_DEPOIS_DO_CRIADOR: o tempo em que as setinhas
    ou a moldura (P218 1) ou a legenda da fala (P224 1) somem.
    """
    return _trechos_juntos((max(0.0, coisa[4] - FOLGA_NO_TEMPO_DO_CRIADOR), coisa[5] + ESPERA_DEPOIS_DO_CRIADOR)
                           for coisa in por_cima or () if len(coisa) >= 6
                           and any(_cruza_a_caixa(coisa, caixa) for caixa in caixas))


def _trechos_juntos(trechos):
    """[(início, fim)] em ordem, com os que se encostam ou se sobrepõem num só."""
    juntos = []
    for inicio, fim in sorted(trechos):
        if juntos and inicio <= juntos[-1][1]:
            juntos[-1] = (juntos[-1][0], max(juntos[-1][1], fim))
        else:
            juntos.append((inicio, fim))
    return juntos


def fala_fora_do_criador(letreiros, por_cima):
    """
    (letreiros, trechos): as legendas da fala ([(imagem, início, fim, x, y)], letreiros_da_fala) sem o tempo em
    que alguma coisa do criador (por_cima, as que têm o tempo) passa pelo lugar de cada uma, como as setinhas
    (tempos_sob_o_criador): a parte de fora desse tempo continua, e a que sobra mais curta que MINIMO_NA_TELA sai.
    trechos: [(início, fim)] em que alguma legenda sumiu, em ordem e sem se sobrepor. Escolha do Rafael (14/11,
    P224 1): DECISOES.md, Shopee Vídeo.
    """
    do_criador = [coisa for coisa in por_cima or () if len(coisa) >= 6]
    if not do_criador:
        return list(letreiros), []
    ficam, sumiram = [], []
    for letreiro in letreiros:
        imagem, inicio, fim, x, y = letreiro
        largura, altura = _medidas_do_png(imagem)
        sob = [(de, ate) for de, ate in tempos_sob_o_criador([(x, y, x + largura, y + altura)], do_criador)
               if de < fim and ate > inicio]
        if not sob:
            ficam.append(letreiro)
            continue
        comeco = inicio
        for de, ate in sob:
            if de - comeco >= MINIMO_NA_TELA:
                ficam.append((imagem, comeco, round(de, 2), x, y))
            sumiram.append((max(de, inicio), min(ate, fim)))
            comeco = max(comeco, round(ate, 2))
        if fim - comeco >= MINIMO_NA_TELA:
            ficam.append((imagem, comeco, fim, x, y))
    return ficam, _trechos_juntos(sumiram)


def _lugares_na_hora(inicio, fim, nos_momentos):
    """
    Os lugares livres do produto e do rosto no tempo de um texto (de início a fim, em segundos), pelos momentos
    da IA (nos_momentos: [(início, fim, [lugares])], lugares_nos_momentos): os livres em todos os momentos que
    cruzam esse tempo, na ordem do 1º deles; None quando nenhum cruza.
    """
    na_hora = None
    for comeco, termino, lugares in nos_momentos or ():
        if comeco < fim and termino > inicio:
            na_hora = list(lugares) if na_hora is None else [lugar for lugar in na_hora if lugar in lugares]
    return na_hora


def _livre_na_hora(lugar, inicio, fim, nos_momentos=None, lugares=None):
    """
    O lugar fica livre do produto e do rosto no tempo de um texto (de início a fim, em segundos)? Pelos livres
    dos momentos da IA que cruzam esse tempo (nos_momentos, _lugares_na_hora); sem eles, pelos livres na maior
    parte do vídeo (lugares, lugares_dos_textos); sem nenhum dos dois (a IA não disse), livre.
    """
    livres = _lugares_na_hora(inicio, fim, nos_momentos)
    if livres is None:
        livres = lugares
    return livres is None or lugar in livres


def _quadro_do_pulinho(caixa, tela, escala, alfa):
    """Um quadro do pulinho: a caixa (RGBA) nessa escala e transparência, no meio da tela (o tamanho do quadro)."""
    from PIL import Image
    quadro = Image.new("RGBA", tela, (0, 0, 0, 0))
    largura, altura = round(caixa.width * escala), round(caixa.height * escala)
    if alfa <= 0 or largura < 2 or altura < 2:
        return quadro
    menor = caixa if (largura, altura) == caixa.size else caixa.resize((largura, altura), Image.LANCZOS)
    if alfa < 1:
        menor = menor.copy()
        menor.putalpha(menor.getchannel("A").point(lambda v: round(v * alfa)))
    quadro.alpha_composite(menor, ((tela[0] - largura) // 2, (tela[1] - altura) // 2))
    return quadro


def com_pulinho(letreiro):
    """
    O letreiro (imagem PNG, início, fim, x, y) de uma caixa do alto com o pulinho (P240 1), como (APNG, início,
    fim, x, y): os quadros da entrada (ENTRADA_DAS_CAIXAS), a caixa parada e os quadros da saída
    (SAIDA_DAS_CAIXAS), no ritmo de quadros do vídeo, numa tela com folga para a caixa que passa do tamanho dela.
    x e y (nas medidas da TELA) andam a folga, e a caixa parada fica no mesmo lugar, igual à de antes. Na janela curta, a
    entrada e a saída encolhem juntas, e a caixa fica parada um pouco no meio.
    """
    import io

    from PIL import Image
    imagem, inicio, fim, x, y = letreiro
    caixa = Image.open(io.BytesIO(imagem)).convert("RGBA")
    folga = (math.ceil(caixa.width * (PASSA_DO_TAMANHO - 1) / 2) + 1,
             math.ceil(caixa.height * (PASSA_DO_TAMANHO - 1) / 2) + 1)
    tela = (caixa.width + 2 * folga[0], caixa.height + 2 * folga[1])
    passo = 1 / videos.QUADROS_POR_SEGUNDO
    janela = max(0.0, fim - inicio)
    encolhe = min(1.0, janela * 0.8 / (ENTRADA_DAS_CAIXAS + SAIDA_DAS_CAIXAS))
    entrada = max(1, round(ENTRADA_DAS_CAIXAS * encolhe / passo))
    saida = max(1, round(SAIDA_DAS_CAIXAS * encolhe / passo))
    quadros = []
    for n in range(entrada):
        k = n / entrada
        escala = (TAMANHO_AO_NASCER + (PASSA_DO_TAMANHO - TAMANHO_AO_NASCER) * k / CRESCE_ATE if k < CRESCE_ATE
                  else PASSA_DO_TAMANHO - (PASSA_DO_TAMANHO - 1) * (k - CRESCE_ATE) / (1 - CRESCE_ATE))
        quadros.append(_quadro_do_pulinho(caixa, tela, escala, min(1.0, k / APARECE_ATE)))
    quadros.append(_quadro_do_pulinho(caixa, tela, 1.0, 1.0))
    for n in range(saida):
        k = 1 - n / saida
        quadros.append(_quadro_do_pulinho(caixa, tela, TAMANHO_AO_SAIR + (1 - TAMANHO_AO_SAIR) * k, k))
    # O começo de cada quadro, desde a entrada, e o fim do último: a caixa parada fica até a saída, que acaba no
    # fim da janela (dali em diante, o overlay já não mostra o letreiro).
    sai = max(entrada * passo, janela - saida * passo)
    comecos = [n * passo for n in range(entrada + 1)] + [sai + n * passo for n in range(saida + 1)]
    ms = [round(1000 * t) for t in comecos]
    duracoes = [max(1, b - a) for a, b in zip(ms, ms[1:])]
    saida_png = io.BytesIO()
    quadros[0].save(saida_png, format="PNG", save_all=True, append_images=quadros[1:], duration=duracoes, loop=1,
                    disposal=1, blend=0)
    return saida_png.getvalue(), inicio, fim, x - folga[0] / videos.ESCALA, y - folga[1] / videos.ESCALA


def _letreiros(textos, lugar, duracao, lado=MINIATURA_A_DIREITA, lugares=None, por_cima=(), anotar=None,
               nos_momentos=None, momentos=(), cor_da_forte=COR_DA_FORTE, desce=0):
    """
    ([(imagem, início, fim, x, y)], textos que entraram): os textos ([(texto, fundo)], na ordem; vazios e
    repetidos saem; o texto None deixa a parte dele vazia, e os outros ficam no tempo da parte deles: a parte do
    meio, P343 2) um de cada vez no vídeo remontado, todos no mesmo lugar (lugar: o de LUGARES_DOS_TEXTOS que
    lugar_dos_textos dá, sempre o alto, ao lado da miniatura; com ela à esquerda, lado, P192 1, o "alto" passa
    para a direita), sem nunca mudar de lugar. O texto que, no tempo dele, cobriria uma das coisas que o criador
    pôs por cima do vídeo (por_cima, as que têm o tempo: _por_cima_do_video) ou cairia em cima do produto ou de
    um rosto (o lugar fora dos livres do momento dele, nos_momentos: lugares_nos_momentos; sem eles, dos livres
    na maior parte do vídeo, lugares: lugares_dos_textos) não aparece, e os outros aparecem no tempo deles
    (escolha do Rafael, 13/11, P220 1: DECISOES.md, Shopee Vídeo). momentos: os textos do momento (textos["momentos"]), na
    letra deles, nos vãos dos outros (momentos_nos_vaos), com a palavra forte na cor_da_forte. anotar (dict) recebe quantos
    não entraram "pelo_criador" e "pelo_produto" (o produto ou um rosto), quando algum. desce: os px que todos descem junto com a
    miniatura, quando ela vai embaixo da coisa que o criador pôs nos dois cantos de cima (miniatura_abaixo); o que chegaria à seta
    não entra.
    """
    fundos, ordem = {}, []
    for texto, fundo in textos:
        if texto is None:
            ordem.append(None)
        elif texto and texto not in fundos:
            fundos[texto] = fundo
            ordem.append(texto)
    if lugar == SEM_LUGAR:
        return [], []
    # Só as coisas do criador com o tempo: as dos rascunhos de antes da P212 1 vieram sem ele, e a IA já tinha
    # escolhido o lugar fora delas.
    do_criador = [coisa for coisa in por_cima or () if len(coisa) >= 6]
    letreiros, postos, pelo_criador, pelo_produto = [], [], 0, 0
    das_partes = horarios_dos_textos(ordem, duracao)
    do_momento = [momento for momento in momentos_nos_vaos(momentos, [(inicio, fim) for _texto, inicio, fim in das_partes], duracao)
                  if momento["texto"] not in fundos]
    tamanho = tamanho_dos_momentos(do_momento)
    todos = [(texto, inicio, fim, None) for texto, inicio, fim in das_partes]
    todos += [(momento["texto"], momento["inicio"], momento["fim"], momento) for momento in do_momento]
    for texto, inicio, fim, momento in sorted(todos, key=lambda item: item[1]):
        imagem, x, y = _momento_no_lugar(momento, tamanho, cor_da_forte, lado, desce) if momento \
            else _letreiro_no_lugar(texto, fundos[texto], lugar, lado, desce)
        largura, altura = _medidas_do_png(imagem)
        livre = momento.get("livre") if momento else None
        # Embaixo da coisa do criador, só o que se vê do texto conta: a folga transparente do PNG dele encosta nela.
        folga = 0 if not desce else FOLGA_DO_MOMENTO if momento else MARGEM_DO_VIDRO if fundos[texto] == VIDRO else 0
        visto = (x + folga, y + folga, x + largura - folga, y + altura - folga)
        if (_cobre_o_criador(visto, inicio, fim, do_criador)
                or desce and visto[3] > caixa_das_setinhas(SUBIDA_COM_O_ROTULO_DE_IA)[1]):
            pelo_criador += 1
        elif not (_livre_na_hora(lugar, inicio, fim, nos_momentos, lugares) if livre is None else livre):
            pelo_produto += 1
        else:
            letreiros.append((imagem, inicio, fim, x, y))
            postos.append(texto)
    if anotar is not None and (pelo_criador or pelo_produto):
        anotar.update({"pelo_criador": pelo_criador, "pelo_produto": pelo_produto})
    return letreiros, postos


def editar_2(video, foto, destino, nome="", vantagem="", chamada="", lugar=None, avisos=False, musica=None,
             capa=None, miniatura=True, outras_fotos=(), legendas=(), rotulo_de_ia=False, cor=None, escolhas=None,
             lugares=None, por_cima=(), nos_momentos=None, segundos=None, vidro=False, cena=None, som_da_abertura=None,
             momentos=(), cor_da_forte=COR_DA_FORTE):
    """
    O Editor 2 em destino: o vídeo original, inteiro, na ordem e na velocidade dele, com os
    textos da tela por cima, e depois o Editor 1 (com avisos=True, a capa dos avisos da bebida
    alcoólica no lugar da foto; sem eles, a capa, quando vem). Nada é cortado nem acelerado:
    isso fica para as versões modificadas do exemplo (pedido do Rafael de 28/10/2026:
    DECISOES.md, Shopee Vídeo). nome, vantagem e chamada: os textos das 3 partes do vídeo, na ordem
    (partes_na_tela: a frase do começo, a vantagem e a chamada, P442 1; no Editar ✏️ dos rascunhos de antes dela, o
    meio vazio, None, e, nos de antes da P343 2, o nome, a vantagem e a chamada). Com vidro=True (os textos feitos
    desde a P442 1, manchetes_no_vidro), a frase do começo e a vantagem vão no vidro (manchete_no_vidro); sem ele, na
    caixa de antes. lugar: onde vão os textos (um de LUGARES_DOS_TEXTOS,
    lugar_dos_textos; SEM_LUGAR = sem os textos; sem ele, LUGAR_PADRAO). Com a musica (caminho), ela é o som do
    vídeo inteiro. As legendas da fala ([(início, fim, texto)], P118) vão embaixo, à direita da seta.
    Com rotulo_de_ia=True, a legenda da fala, as setinhas e a moldura sobem com o cartão do app.
    Com a cor do produto (RGB, P159 2), a caixa dos textos (menos a da chamada) e a moldura da miniatura vão nela.
    As escolhas do painel (escolhas_certas; None, as de sempre, P192 1) vão à edição (editar).
    Os textos da tela ficam sempre no mesmo lugar, e o que, na hora dele, cobriria o que o criador pôs por cima
    (por_cima, com o tempo) ou o produto ou um rosto (fora dos lugares livres do momento dele, nos_momentos:
    lugares_nos_momentos; sem eles, dos livres na maior parte do vídeo, lugares: lugares_dos_textos) não
    aparece (P220 1, _letreiros). A foto abre o vídeo por segundos (sem eles, SEGUNDOS_DA_FOTO, P221 1), e a cena da
    frase do começo, quando vem (P463 1: cena_da_frase), vai depois dela; o som_da_abertura, por baixo da foto (editar).
    momentos: os textos do momento, no vídeo em que ninguém fala, com a palavra forte na cor_da_forte (_letreiros).
    Devolve (motivo, resumo {original, lugar, textos, legendas}): motivo "" quando deu certo.
    """
    original = videos.duracao(video)
    if not original:
        return "o vídeo não abre", {}
    return _editor_2_no_original(video, foto, destino, original, nome, vantagem, chamada, _lugar(lugar), avisos,
                                 musica, capa, miniatura, outras_fotos, legendas, rotulo_de_ia, cor, escolhas,
                                 lugares, por_cima, nos_momentos, segundos, vidro, **({"cena": cena} if cena else {}),
                                 **({"som_da_abertura": som_da_abertura} if som_da_abertura else {}),
                                 **({"momentos": momentos, "cor_da_forte": cor_da_forte} if momentos else {}))


def _editor_2_no_original(video, foto, destino, original, nome, vantagem, chamada, lugar, avisos=False,
                          musica=None, capa=None, miniatura=True, outras_fotos=(), legendas=(), rotulo_de_ia=False,
                          cor=None, escolhas=None, lugares=None, por_cima=(), nos_momentos=None, segundos=None,
                          vidro=False, cena=None, som_da_abertura=None, momentos=(), cor_da_forte=COR_DA_FORTE):
    """
    O Editor 2 em destino, com a duração do vídeo já medida (editar_2_e_versoes usa no 1º vídeo). nome, vantagem
    e chamada são os textos das 3 partes do vídeo, como no editar_2 (P442 1: a frase do começo, a vantagem e a
    chamada; com vidro=True, as duas primeiras no vidro).
    Com as legendas da fala ([(início, fim, texto)], P118), elas vão embaixo, à direita da seta. O texto da
    tela que, na hora dele, cobriria o que o criador pôs por cima, o produto ou um rosto não aparece (lugares,
    por_cima e nos_momentos, P220 1), e resumo["nao_entraram"] diz quantos e por quê; as setinhas e a moldura
    somem enquanto o que o criador pôs passa pelo lugar delas, e resumo["sob_o_criador"] diz quando (P218 1).
    """
    escolhas = escolhas_certas(escolhas)
    caixa = VIDRO if vidro else caixa_dos_textos(cor)
    fora = {}
    # Com a miniatura embaixo da coisa do criador, os textos vão ao lado dela, como em todo vídeo.
    desce = (escolhas.get(MINIATURA_ABAIXO) or [0])[0] if escolhas["miniatura"] != SEM_MINIATURA else 0
    if escolhas.get(NA_CAIXINHA):
        momentos, nome, vantagem = caixinha_do_titulo.textos_dela(nome, chamada, momentos, escolhas[NA_CAIXINHA], original), None, None
    letreiros, textos = _letreiros([(nome, caixa), (vantagem, caixa), (chamada, FUNDO_DA_CHAMADA)], lugar, original,
                                   escolhas["miniatura"], lugares, por_cima, fora, nos_momentos, momentos, cor_da_forte, desce)
    if NA_CAIXINHA in escolhas:
        letreiros = [(imagem, inicio, fim) + caixinha_do_titulo.no_meio(*_medidas_do_png(imagem), escolhas["miniatura"])
                     for imagem, inicio, fim, _x, _y in letreiros]
    # As caixas do alto entram com o pulinho e saem sumindo (P240 1); a legenda da fala fica parada.
    letreiros = [com_pulinho(letreiro) for letreiro in letreiros]
    subida = SUBIDA_COM_O_ROTULO_DE_IA if rotulo_de_ia else 0
    da_fala = letreiros_da_fala(legendas, original, subida) if legendas else []
    # A legenda da fala some enquanto o que o criador pôs por cima passa pelo lugar dela (P224 1).
    da_fala, sem_fala = fala_fora_do_criador(da_fala, por_cima)
    letreiros += da_fala
    resumo = {"original": original, "lugar": lugar, "textos": textos, "miniatura": miniatura,
              "legendas": len(da_fala), "na_tela": [(letreiro[1], letreiro[2]) for letreiro in letreiros]}
    if fora:
        resumo["nao_entraram"] = fora
    if sem_fala:
        resumo["sob_o_criador"] = {"legenda": sem_fala}
    # O vídeo inteiro, na velocidade dele: só os textos entram por cima, na mesma gravação da capa e da seta.
    return (editar(video, foto, destino, avisos, musica, capa, miniatura, outras_fotos, rotulo_de_ia, cor=cor,
                   escolhas=escolhas, por_cima=por_cima, anotar=resumo, segundos=segundos,
                   **({"cena": cena} if cena else {}), **({"letreiros": letreiros} if letreiros else {}),
                   **({"som_da_abertura": som_da_abertura} if som_da_abertura else {})), resumo)


# Como saiu o vídeo que vai ao ar, para o registro (textos fixos: o checkup conta por eles).
COM_LEGENDAS = "editado com legendas (Editor 2)"
SEM_LEGENDAS_NA_TELA = "editado com o Editor 2, sem legendas na tela"
SO_COM_O_EDITOR_1 = "editado sem legendas (Editor 1)"
COM_OS_AVISOS = ", com os avisos"
COM_A_CHAMADA = ", com a chamada na capa"
COM_MUSICA = ", com música de fundo"
SEM_A_MINIATURA = ", sem a nossa miniatura"
COM_A_MINIATURA_MENOR = ", com a miniatura menor"
COM_A_MINIATURA_ALTERNADA = ", com a miniatura alternada"
COM_AS_LEGENDAS_DA_FALA = ", com as legendas da fala"
# O vídeo de IA com o corpo editado pelo Claude com a skill de edição do curso (P420 1 e P421 1: edicao_claude).
COM_A_EDICAO_DO_CLAUDE = ", com a edição do Claude"
# O vídeo com o corpo num dos estilos que o servidor faz sozinho (estilos_da_edicao).
COM_O_ESTILO = ", no estilo {estilo}"
ESTILO_NORMAL = "normal"            # estilos_da_edicao.NORMAL
# As escolhas do painel que mudam o vídeo (P192 1); SEM_A_MINIATURA continua no começo da desligada, para
# quem procura por ele (o robô: a miniatura que troca).
SEM_A_MINIATURA_PELO_PAINEL = SEM_A_MINIATURA + " (desligada no painel)"
COM_A_MINIATURA_A_ESQUERDA = ", com a miniatura à esquerda"
# A miniatura no outro canto de cima, porque o do painel tinha coisa do criador (P213 1).
COM_A_MINIATURA_NO_OUTRO_CANTO = ", com a miniatura no outro canto"
SEM_AS_SETINHAS = ", sem a seta"
SEM_A_MOLDURA_DO_CARTAO = ", sem a moldura do cartão"
LEGENDAS_DESLIGADAS = "a legenda da fala desligada no painel"
# O porquê, no detalhe do registro, quando o Editor 2 saiu sem algum texto.
TEXTO_JA_NO_VIDEO = "o vídeo já tem texto próprio na tela"
SEM_OS_TEXTOS_DA_IA = "a IA não deu os textos da tela"
SEM_O_LUGAR_FIXO = "na hora de cada texto, o lugar fixo dele cobria o produto, um rosto ou o que o criador pôs"
# Os textos da tela que não entraram por cobrir, na hora deles, o que o criador pôs por cima ou o produto ou
# um rosto (P220 1): quantos de cada um, em cada vídeo em que algum ficou de fora.
PROCESSO_DOS_TEXTOS_DE_FORA = "edição do vídeo: textos que não entraram"
# Se a IA respondeu com a lista dos lugares livres do produto e do rosto (P212 1) e com a de cada momento dos
# nossos textos (P220 1), em cada vídeo que vai ao ar.
PROCESSO_DOS_LUGARES = "edição do vídeo: lugares dos textos"
# As setinhas e a moldura do cartão (P218 1) e a legenda da fala (P224 1) que sumiram enquanto o que o criador
# pôs por cima passava pelo lugar delas: em quantos trechos e por quantos segundos do vídeo.
PROCESSO_SOB_O_CRIADOR = "edição do vídeo: setinhas, moldura e legenda sob o criador"
# O que pode sumir sob o criador: a chave no "sob_o_criador" da edição, o nome no detalhe e no resultado.
SOMEM_SOB_O_CRIADOR = (("setinhas", "setinhas", "as setinhas"), ("moldura", "moldura", "a moldura"),
                       ("legenda", "legenda", "a legenda da fala"))
COM_A_LISTA, SEM_A_LISTA = "com a lista da IA", "sem a lista da IA"
COM_OS_MOMENTOS = "com os lugares de cada momento"
NADA_DO_CRIADOR = "nada do criador por cima"
COM_O_TEMPO, SEM_O_TEMPO = "o que o criador pôs por cima, com o tempo", "o que o criador pôs por cima, sem o tempo"


def _na_seta(por_cima, rotulo_de_ia=False):
    """As coisas do criador (as que têm o tempo) que passam pelo lugar da seta, que sobe com o Rótulo de IA."""
    caixa = caixa_das_setinhas(SUBIDA_COM_O_ROTULO_DE_IA if rotulo_de_ia else 0)
    return [coisa for coisa in por_cima or () if len(coisa) >= 6 and _cruza_a_caixa(coisa, caixa)]


def _onde_estao(coisas):
    """"12-88% x 55-70%": o lugar de cada coisa do criador na tela (da esquerda à direita e do alto ao pé), só os números."""
    return ", ".join(f"{esquerda:.0f}-{direita:.0f}% x {topo:.0f}-{base:.0f}%" for esquerda, direita, topo, base, *_tempo in coisas)


def _conferir_a_seta(video, textos, rotulo_de_ia=False):
    """
    A 2ª pergunta da seta (PROMPT_DA_SETA) sobre cada coisa do criador que a faria sumir, no tempo dela, enquanto o servidor edita.
    Devolve o que espera a resposta (True: o lugar está livre em todas, e a seta fica o vídeo inteiro), ou None quando ela sumiria por
    pouco tempo ou há coisa demais ali.
    """
    coisas, duracao = _na_seta(textos.get("por_cima"), rotulo_de_ia), videos.duracao(video)
    caixa = caixa_das_setinhas(SUBIDA_COM_O_ROTULO_DE_IA if rotulo_de_ia else 0)
    sumida = sum(max(0.0, min(fim, duracao) - inicio) for inicio, fim in tempos_sob_o_criador([caixa], coisas))
    if not duracao or sumida < SETA_SUMIDA_DEMAIS * duracao or len(coisas) > COISAS_CONFERIDAS:
        return None
    lugares = [(min(coisa[4], duracao), min(coisa[5], duracao), caixa) for coisa in coisas]
    fio = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    feita = fio.submit(contextvars.copy_context().run, _o_que_cobrem, video, lugares, "", "", PROMPT_DA_SETA)
    fio.shutdown(wait=False)

    def esperar():
        cobre, motivo = feita.result()
        livre = cobre is not None and not any(cobre)
        registro_processos.registrar("shopee_video", PROCESSO_DA_SETA,
                                     ALTO_LIVRE if livre else ALTO_SEM_RESPOSTA if cobre is None else ALTO_OCUPADO,
                                     f"{motivo + ': ' if motivo else ''}{_onde_estao(coisas)}", ok=None)
        return livre
    return esperar


def _registrar_o_que_sumiu(sob, duracao=0.0, na_seta=()):
    """
    O registro das setinhas, da moldura (P218 1) e da legenda da fala (P224 1) que sumiram sob o que o criador pôs
    por cima (sob: o "sob_o_criador" de editar e do Editor 2), com os segundos dentro do vídeo (duracao; sem ela,
    só os trechos). na_seta: as coisas dele que passam pela seta (_na_seta), para o registro dizer onde estavam.
    """
    sumiram = [(nome, artigo, (sob or {}).get(chave)) for chave, nome, artigo in SOMEM_SOB_O_CRIADOR
               if (sob or {}).get(chave)]
    if not sumiram:
        return

    def quanto(trechos):
        segundos = sum(max(0.0, min(fim, duracao) - inicio) for inicio, fim in trechos) if duracao else 0.0
        return f"{len(trechos)} trecho(s)" + (f", {segundos:.0f} s" if duracao else "")
    nomes = [artigo for _nome, artigo, _trechos in sumiram]
    juntos = nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]
    resultado = juntos + (" sumiram" if len(nomes) > 1 or nomes[0].startswith("as ") else " sumiu")
    detalhe = "; ".join(f"{nome}: {quanto(trechos)}" for nome, _artigo, trechos in sumiram)
    if na_seta and sob.get("setinhas"):
        detalhe += f"; na seta: {_onde_estao(na_seta[:3])}"
    registro_processos.registrar("shopee_video", PROCESSO_SOB_O_CRIADOR, resultado, detalhe, ok=None)


def _avisado(avisos, com_capa, musica, miniatura, outras_fotos, escolhas, cor, painel=None):
    """
    O que o jeito do vídeo que vai ao ar diz depois do editor (textos fixos: o checkup conta por eles):
    os avisos, a capa com a frase, a música, a miniatura (de fora, menor, à esquerda, no outro canto que não
    o do painel, alternada) e os itens do painel que mudam o vídeo (P192 1). painel: o lado da miniatura no
    painel, quando o deste vídeo pode ser outro (P213 1).
    """
    lado = escolhas["miniatura"]
    no_outro_canto = bool(miniatura) and painel not in (None, lado, SEM_MINIATURA)
    return ((COM_OS_AVISOS if avisos else "") + (COM_A_CHAMADA if com_capa else "") + (COM_MUSICA if musica else "")
            + (SEM_A_MINIATURA_PELO_PAINEL if lado == SEM_MINIATURA else SEM_A_MINIATURA if not miniatura
               else COM_A_MINIATURA_MENOR if miniatura < LARGURA_DA_MINIATURA else "")
            + (COM_A_MINIATURA_NO_OUTRO_CANTO if no_outro_canto
               else COM_A_MINIATURA_A_ESQUERDA if lado == MINIATURA_A_ESQUERDA and miniatura else "")
            + (COM_A_MINIATURA_ALTERNADA if outras_fotos and miniatura else "")
            + ("" if escolhas["setinhas"] else SEM_AS_SETINHAS)
            + ("" if escolhas["moldura"] else SEM_A_MOLDURA_DO_CARTAO)
            + (f", moldura {nome_do_destaque(escolhas, cor)}"
               if escolhas["moldura"] and cor_do_destaque(escolhas, cor) != VERMELHO_DO_DESTAQUE else ""))


def _corpo_do_estilo(video, estilo, produto, textos, destino, escolhas, cor, na_cena=False, rotulo_de_ia=False):
    """
    (arquivo, nome do estilo, plano) do corpo do vídeo feito pelo servidor no estilo (estilos_da_edicao.corpo), ao lado do
    destino; ("", "", None) quando o vídeo vai com a edição de sempre: o Normal, o que não serve ou o que não saiu.
    na_cena: a frase do começo abre sozinha, antes do vídeo, e os textos dele seguem dela. rotulo_de_ia: o vídeo vai com o
    Rótulo de IA ligado, a seta sobe, e os textos sobem com ela.
    """
    import estilos_da_edicao
    if estilo not in (estilos_da_edicao.ZOEIRA, estilos_da_edicao.DINAMICO):
        return "", "", None
    if na_cena:
        textos = dict(textos, frase_na_cena=True)
    if rotulo_de_ia:
        textos = dict(textos, com_o_rotulo=True)
    musica = musicas_de_fundo(video, escolhida=textos.get("musica"), forcar=True)[0]
    arquivo = os.path.splitext(destino)[0] + "_estilo.mp4"
    porque, plano = estilos_da_edicao.corpo(video, estilo, produto, textos, arquivo, escolhas, _caminho(musica), cor)
    return ("", "", None) if porque else (arquivo, estilos_da_edicao.NOMES[estilo], plano)


# A nossa música, baixinha, no vídeo que não tem nenhuma (P447 1). Em toda edição do servidor desde 25/12/2026: é a música que
# abre o vídeo, por baixo da capa e da frase do começo, e segue até o fim dele.
PROCESSO_DA_MUSICA_BAIXINHA = "edição do vídeo: música baixinha no vídeo sem música"


def _com_a_musica_baixinha(video, textos, destino, qual=""):
    """
    (o vídeo sem música nenhuma com a nossa por baixo, ao lado do destino, (o nome, o arquivo) dela):
    estilos_da_edicao.musica_por_baixo; ("", None) quando ele vai com o som dele: a IA ouviu música nele ou não disse (e o
    silêncio entre as palavras não a desmente), o reconhecimento de voz não o ouviu, ou já há algo tocando por baixo da fala.
    qual: o nome da que o rascunho já tinha (o Editar ✏️), sem perguntar de novo.
    """
    import estilos_da_edicao
    if textos.get("musica_certa") or videos.mudo(video):
        return "", None
    palavras = videos.palavras_faladas(video)
    if palavras is None:
        return "", None
    if not qual and textos.get("tem_musica") is not False and not _so_a_voz(video):
        return "", None
    escolhida = musicas_de_fundo(video, escolhida=qual or textos.get("musica"), forcar=True)[0]
    arquivo = os.path.splitext(destino)[0] + "_com_musica.mp4"
    porque = estilos_da_edicao.musica_por_baixo(video, palavras, _caminho(escolhida), arquivo)
    registro_processos.registrar("shopee_video", PROCESSO_DA_MUSICA_BAIXINHA, "com o som dele" if porque else "posta",
                                 porque, ok=None if porque else True)
    if porque:
        return "", None
    videos.mesmo_recorte(video, arquivo)
    return arquivo, escolhida


def _tem_fala(textos):
    """A IA ouviu alguém falar no vídeo? (a letra cantada não conta: legendas_da_fala)"""
    return bool(textos.get("legendas") or textos.get("falas"))


# A IA às vezes diz que não há música no vídeo que tem, e a nossa entraria por cima da dele; e às vezes diz que há onde só há barulho
# (o ventilador, a rua, o papel da caixa): em 26/12/2026, 2 vídeos assim abriram em silêncio e foram sem música nenhuma.
PROCESSO_DA_MUSICA_DO_VIDEO = "edição do vídeo: a música do vídeo pelo som"
A_IA_NAO_OUVIU, SO_HA_BARULHO = "a IA não ouviu a música que há", "a IA ouviu música, e só há barulho"
SOM_DE_MUSICA = -28.0                   # LUFS: mais baixo que isso, o que se repete é o barulho da cena (cortar, bater)


def _conferir_a_musica(video, textos):
    """
    Confere pelo som o que a IA disse da música do vídeo (textos["tem_musica"]) e o corrige, com o registro. O "não há" cai quando há
    uma batida nele (videos.tem_batida): no som do vídeo em que ninguém fala e, no com fala, no que sobra dele sem a voz
    (separacao_shopee_video.so_a_musica), quando as pausas da fala não estão em silêncio. O "há", e a falta da resposta, caem quando
    só há a voz e o barulho da cena (separacao_shopee_video.sem_musica): a nossa música entra, da capa ao fim.
    """
    if videos.mudo(video):
        return
    import separacao_shopee_video as separacao
    if textos.get("tem_musica") is not False:
        if separacao.sem_musica(video):
            registro_processos.registrar("shopee_video", PROCESSO_DA_MUSICA_DO_VIDEO, SO_HA_BARULHO, "", ok=None)
            textos["tem_musica"] = False
        return
    # Por baixo da nossa narração, o som que o vídeo tinha antes dela (videos.fundo_da_voz), sem separar a voz.
    fundo = videos.fundo_da_voz(video)
    if not fundo and (_tem_fala(textos) or videos.palavras_faladas(video)):
        achada = separacao.so_a_musica(video) if _pode_ter_musica(video) else None
        ha = bool(achada and achada[2])
    else:
        som = fundo[0] if fundo else video
        ha = videos.tem_batida(som) and (videos.volume_do_som(som) or -99.0) >= SOM_DE_MUSICA
    if ha:
        textos["tem_musica"] = True
        registro_processos.registrar("shopee_video", PROCESSO_DA_MUSICA_DO_VIDEO, A_IA_NAO_OUVIU, "", ok=None)


def _pode_ter_musica(video):
    """As pausas da fala não estão em silêncio, ou não há pausa que diga?"""
    import estilos_da_edicao
    if _so_a_voz(video):
        return False
    fundo = estilos_da_edicao.fundo_das_pausas(video, _palavras_do_som(video))
    return fundo is None or fundo < estilos_da_edicao.FUNDO_VAZIO


PROCESSO_DA_EMENDA = "edição do vídeo: começo da música dele"
COMECO_COBERTO, EMENDADA, SEM_EMENDA = "o começo baixinho coberto", "emendada na abertura", "sem trecho parecido"
SEGUIDA = "seguida, sem emenda"          # a do encurtado pelo servidor (encurta_video)
# Uma música só, da capa ao fim: com o vídeo tendo a dele, uma das nossas tocava na capa e na frase do começo e sumia na hora em que
# o produto aparecia. O Rafael (25/12/2026, 1h54): "dá um choque de quebra de ritmo". DECISOES.md, Shopee Vídeo.
PROCESSO_DA_MUSICA_DO_COMECO = "edição do vídeo: música do começo"
A_QUE_SEGUE, A_DO_VIDEO = "a nossa, que segue no vídeo", "a do próprio vídeo"
A_DELE_SEM_A_VOZ, SO_O_DA_CENA = "a do próprio vídeo, sem a voz", "só o som da cena"
# A do vídeo em que alguém fala, sozinha na abertura: perto do volume das nossas, mesmo a que vai bem baixa por baixo da voz.
MUSICA_DELE_SOZINHA, SOBE_SEM_A_VOZ = -18.0, 20.0               # LUFS e dB


def _musica_da_cena(video, textos, musica, plano, duracao, pasta):
    """
    A música que toca por baixo da foto do começo e da cena da frase, abafada até a imagem se revelar (cena_da_frase.fazer e
    som_da_foto, base), sempre a mesma que segue no vídeo: a nossa que já vai nele, no trecho logo antes do dele, para uma emendar
    na outra; a do próprio vídeo, sem ninguém falando, no trecho que emenda na primeira batida dela (videos.emenda_da_musica) ou, no
    encurtado pelo servidor, no que vem logo antes do pedaço dele (videos.musica_de_antes); ou, com alguém falando, a dele separada da
    voz (separacao_shopee_video.so_a_musica, na pasta). None no vídeo mudo, em que a nossa
    música já toca do começo ao fim, e no que não tem música nenhuma: a cena vai só com o som dela. musica: a nossa que vai nele
    por baixo da fala; plano: o do estilo, quando o corpo é dele; duracao: a da foto com a cena.
    """
    import estilos_da_edicao
    do_plano = ((plano or {}).get("som") or {}).get("musica") or {}
    nossa = do_plano.get("arquivo") or musica
    if nossa:
        comeca = do_plano.get("de", videos.comeco_depois_da_abertura(nossa))
        qual, base = A_QUE_SEGUE, {"arquivo": nossa, "de": comeca - duracao, "ganho_db": 0.0,
                                   "ate_db": do_plano.get("ganho_db", estilos_da_edicao.MUSICA_COM_VOZ)}
    elif videos.mudo(video):
        return None
    elif not _tem_fala(textos):
        inteira, segundo = videos.musica_de_antes(video)
        if inteira and segundo >= duracao:
            batida, de, como, conta = 0.0, segundo - duracao, SEGUIDA, f"do segundo {segundo:.1f} da música inteira"
        else:
            batida, de, parecido = videos.emenda_da_musica(video, duracao)
            como = COMECO_COBERTO if batida else EMENDADA if parecido >= videos.SEMELHANCA_DA_EMENDA else SEM_EMENDA
            inteira, conta = video, f"{batida:.1f} s, {parecido:.1f}"
        qual, base = A_DO_VIDEO, {"arquivo": inteira, "de": de, "ganho_db": ganho_do_som(videos.volume_do_som(video)), "passa": batida}
        registro_processos.registrar("shopee_video", PROCESSO_DA_EMENDA, como, conta)
    else:
        qual, base = _a_de_baixo_da_narracao(video, duracao) or (A_DELE_SEM_A_VOZ, _a_dele_sem_a_voz(video, duracao, pasta))
    registro_processos.registrar("shopee_video", PROCESSO_DA_MUSICA_DO_COMECO, qual if base else SO_O_DA_CENA, "", ok=None)
    return base and dict(base, qual=qual)


def _a_de_baixo_da_narracao(video, duracao):
    """
    (qual, base) da música que toca por baixo da narração, para a abertura (_musica_da_cena), do arquivo dela, sem separar a voz
    (videos.fundo_da_voz): a nossa, no trecho logo antes do que segue no vídeo; ou a do próprio vídeo, no que emenda no começo dela, sem
    base quando o som dele não é música. None no vídeo que não foi narrado aqui.
    """
    fundo = videos.fundo_da_voz(video)
    if not fundo:
        return None
    arquivo, segundo, mudou, nossa = fundo
    segue = round(mudou + ganho_do_som(videos.volume_do_som(video)), 1)
    if nossa:
        return A_QUE_SEGUE, {"arquivo": arquivo, "de": segundo - duracao, "ganho_db": 0.0, "ate_db": segue}
    volume = videos.volume_do_som(arquivo)
    if volume is None or not videos.soa_como_musica(arquivo):
        return A_DO_VIDEO, None
    _batida, de, _parecido = videos.emenda_da_musica(arquivo, duracao)
    return A_DO_VIDEO, {"arquivo": arquivo, "de": de, "ganho_db": round(min(SOBE_SEM_A_VOZ, MUSICA_DELE_SOZINHA - volume), 1),
                        "ate_db": segue}


def _a_dele_sem_a_voz(video, duracao, pasta):
    """
    A música do vídeo em que alguém fala, sem a voz, para a abertura (_musica_da_cena): ela desce para o volume dela quando o vídeo
    entra. None quando ele não tem música ou a separação não saiu. Vale o que o som diz, também contra o "não há música" da IA.
    """
    import separacao_shopee_video as separacao
    achada = separacao.so_a_musica(video) if _pode_ter_musica(video) else None
    if not achada:
        return None
    som, volume, _batida = achada
    arquivo = os.path.join(pasta, "a_musica_dele.wav")
    with open(arquivo, "wb") as saida:
        saida.write(som)
    _batida, de, _parecido = videos.emenda_da_musica(arquivo, duracao)
    return {"arquivo": arquivo, "de": de, "ganho_db": round(min(SOBE_SEM_A_VOZ, MUSICA_DELE_SOZINHA - volume), 1),
            "ate_db": ganho_do_som(videos.volume_do_som(video))}


def _palavras_do_som(video):
    """As palavras que o reconhecimento de voz ouviu, como as contas do som as querem."""
    return [{"t": inicio, "fim": fim} for inicio, fim, _palavra in videos.palavras_faladas(video) or ()]


def _so_a_voz(video):
    """Nas pausas da fala, o vídeo fica em silêncio: não há música por baixo dela."""
    import estilos_da_edicao
    return estilos_da_edicao.sem_nada_por_baixo(video, _palavras_do_som(video))


def _lugar_da_seta(escolhas, rotulo_de_ia):
    """A caixa da seta vermelha no vídeo que vai com ela (caixa_das_setinhas), já com a subida do Rótulo de IA; None no que vai sem."""
    return caixa_das_setinhas(SUBIDA_COM_O_ROTULO_DE_IA if rotulo_de_ia else 0) if escolhas["setinhas"] else None


def _a_cena_da_frase(video, textos, produto, cor, pasta, musica="", mudo=False, plano=None, qual="", da_foto=None, seta=None):
    """
    A cena da frase do começo do vídeo (cena_da_frase.fazer), na pasta; None, com o porquê no registro, quando ela não sai, e
    a frase volta ao lugar dela, por cima do vídeo. musica: a nossa que vai nele por baixo da fala; mudo: a nossa toca do
    começo ao fim dele, e a cena leva só o som da revelação; plano: o do estilo, quando o corpo é dele; qual: a cena já
    escolhida (o Editar ✏️); da_foto: os segundos da foto do começo, que o som dela cobre também (sem eles, SEGUNDOS_DA_FOTO);
    seta: o lugar da seta (_lugar_da_seta), em que a frase nunca encosta.
    """
    import estilos_da_edicao
    try:
        frase = textos["gancho"]
        onde = videos.na_tela(video, *textos["produto_em"]) if textos.get("produto_em") else (plano or {}).get("produto_no_comeco")
        cena = qual if cena_da_frase.serve_na_frase(qual, frase) else cena_da_frase.escolher(textos, produto, onde=onde)
        duracao = cena_da_frase.tempos(frase, cena)[1]
        quadro = estilos_da_edicao.primeiro_quadro(plano, pasta) if plano else videos.quadro_na_tela(video, 0, do_arquivo=True)
        da_foto = 0.0 if mudo else SEGUNDOS_DA_FOTO if da_foto is None else da_foto
        base = None if mudo else _musica_da_cena(video, textos, musica, plano, da_foto + duracao, pasta)
        feita = cena_da_frase.fazer(quadro, frase, cena, pasta, cor=cor, centro=onde, base=base, da_foto=da_foto if base else 0.0,
                                    nome=produto, tira=textos.get("tira"), seta=seta)
    except Exception as e:
        logger.warning(f"⚠️ [Edição] A cena da frase deu erro: {type(e).__name__}")
        feita = cena_da_frase.SEM_O_DESENHO
    cena_da_frase.registrar(feita)
    return feita if isinstance(feita, dict) else None


# A foto do começo ia em silêncio em todo vídeo com som próprio: 1,5 s parado e mudo, bem onde quem rola a tela decide se fica
# (medido em 24/12/2026, nos vídeos do robô e nos do Claude). Agora a música começa com ela e abre quando o vídeo entra, como na
# cena da frase (P463 1). Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
PROCESSO_DO_SOM_DA_FOTO = "edição do vídeo: som na foto do começo"
COM_A_CENA, SEM_SOM_NA_FOTO = "com a cena da frase", "a foto em silêncio"


def _som_da_foto(video, textos, pasta, musica="", plano=None, segundos=None):
    """
    O som da foto do começo no vídeo que vai sem a cena da frase (cena_da_frase.som_da_foto): o arquivo, na pasta, ou None,
    com o registro. O que os parâmetros dizem: _a_cena_da_frase.
    """
    segundos = SEGUNDOS_DA_FOTO if segundos is None else segundos
    try:
        base = _musica_da_cena(video, textos, musica, plano, segundos, pasta)
        feito = cena_da_frase.som_da_foto(segundos, pasta, base)
    except Exception as e:
        logger.warning(f"⚠️ [Edição] O som da foto do começo deu erro: {type(e).__name__}")
        base, feito = None, None
    registro_processos.registrar("shopee_video", PROCESSO_DO_SOM_DA_FOTO,
                                 base["qual"] if feito else SEM_SOM_NA_FOTO, ok=True if feito else None)
    return feito


def segundos_a_mais(pronto):
    """Quantos segundos a edição pôs antes do vídeo neste vídeo pronto: a foto do começo e a cena da frase, quando foi com ela."""
    return SEGUNDOS_DA_FOTO + cena_da_frase.segundos_no(pronto)


def _largar_a_cena(pasta):
    """Apaga a pasta da cena, que já está dentro do vídeo pronto."""
    if pasta:
        shutil.rmtree(pasta, ignore_errors=True)


def _largar_o_corpo(arquivo):
    """Apaga o corpo do estilo, que já está dentro do vídeo pronto."""
    if arquivo:
        try:
            os.remove(arquivo)
        except OSError:
            pass


# Quanto tempo cada parte da edição levou, em cada vídeo que vai ao ar: onde o vídeo pedido na hora gasta o dele (P447 1).
PROCESSO_DAS_ETAPAS = "edição do vídeo: tempo das etapas"


def _adiantar_as_medidas(video):
    """
    As medidas do vídeo que a edição usa depois dos textos da IA (a borda preta, o volume, a fala e a música, sem a voz de quem
    fala), feitas enquanto ela responde: o videos.py guarda cada uma. Devolve o que espera o fim delas.
    """
    def medir():
        videos.recorte_da_tela(video)
        # Os rostos, ao lado do resto: quem precisa deles (o alto dos textos e os estilos) espera o fim da medida.
        threading.Thread(target=rostos.do_video, args=(video,), daemon=True).start()
        for medida in (videos.mudo, videos.volume_do_som, videos.batida_e_notas):
            medida(video)
        if videos.palavras_faladas(video) and not videos.fundo_da_voz(video) and _pode_ter_musica(video):
            import separacao_shopee_video as separacao
            separacao.so_a_musica(video)
    ao_lado = threading.Thread(target=medir, daemon=True)
    ao_lado.start()
    return ao_lado.join


def _com_os_do_momento(video, textos, produto, na_cena):
    """
    Põe em textos os textos do momento do vídeo em que ninguém fala (estilos_da_edicao.textos_da_normal), e o registro conta. Sem
    eles, a vantagem do meio fica como sempre: um erro aqui nunca segura o vídeo.
    """
    import estilos_da_edicao
    porque = "a IA não deu o bastante"
    try:
        momentos = estilos_da_edicao.textos_da_normal(video, produto, videos.duracao(video), textos, na_cena)
    except Exception as e:
        momentos, porque = [], f"erro ({type(e).__name__})"
        logger.warning(f"⚠️ [Edição] Os textos do momento não saíram: {type(e).__name__}")
    if momentos:
        textos["momentos"] = momentos
    registro_processos.registrar("shopee_video", PROCESSO_DOS_TEXTOS_DO_MOMENTO, COM_OS_DO_MOMENTO if momentos else SEM_OS_DO_MOMENTO,
                                 f"{len(momentos)} texto(s)" if momentos else porque, ok=None)


def _conferir_o_alto_ao_lado(video, textos, canto, produto, os_do_momento=False, na_cena=False, na_caixinha=False):
    """
    O alto dos textos em cada momento é conferido nos quadros, com o retângulo do texto daquele momento desenhado
    (conferir_o_alto), também onde a 1ª resposta da IA o deu como livre, enquanto o servidor desenha o vídeo (P447 1). Devolve
    o que espera a resposta, põe em textos os lugares já conferidos, que o Editar ✏️ guarda e que ele devolve, e anota no registro o que
    a 2ª pergunta viu e em quantos momentos ela discordou da 1ª; None sem texto nosso no alto. os_do_momento: a IA escreve antes, ali
    mesmo, os textos do momento (_com_os_do_momento), que são conferidos junto; na_cena: a frase do começo abre antes do vídeo.
    na_caixinha: o alto é da caixinha no lugar do título do criador (caixinha_do_titulo), já conferida, e nada mais é perguntado.
    """
    if lugar_dos_textos(textos) == SEM_LUGAR or not tem_texto_na_tela(textos):
        return None
    # Numa cópia: o desenho lê os textos ao mesmo tempo.
    dele = dict(textos)
    fio = concurrent.futures.ThreadPoolExecutor(max_workers=1)

    def escrever_e_conferir():
        if os_do_momento:
            _com_os_do_momento(video, dele, produto, na_cena)
        if na_caixinha:
            return 0, 0, 0
        return conferir_o_alto(video, dele, canto, produto, **({"na_cena": True} if na_cena and dele.get("momentos") else {}))
    feita = fio.submit(contextvars.copy_context().run, escrever_e_conferir)
    fio.shutdown(wait=False)
    ja_veio = []

    def esperar():
        # O estilo pode perguntar antes do desenho: a resposta entra nos textos e no registro uma vez só.
        if not ja_veio:
            conferidos, livres, discordou = feita.result()
            for chave in ("lugares_nos_momentos", "momentos"):
                if chave in dele:
                    textos[chave] = dele[chave]
            if conferidos:
                resultado, detalhe = resultado_do_alto(conferidos, livres, discordou)
                registro_processos.registrar("shopee_video", PROCESSO_DO_ALTO, resultado, detalhe, ok=None)
            ja_veio.append(True)
        return textos.get("lugares_nos_momentos")
    return esperar


def editar_para_postar(video, foto, destino, produto="", avisos=False, outras_fotos=(), rotulo_de_ia=False,
                       anotar=None, escolhas=None, musica_no_lugar=False, cupom="", medir_a_abertura=False,
                       corpo_da_skill=None, estilo="", tem_musica=False, sem_a_chamada=False, miniatura_em=0.0,
                       som_da_capa=False, da_foto=False, frase="", sortear_a_abertura=False):
    """
    O vídeo que vai ao ar (o rascunho do robô e o vídeo do modo assistente) em destino: o
    vídeo original, sem cortes, com o Editor 2: no começo, a frase de curiosidade ou emoção (sem ela,
    o nome), e, no fim, a chamada para o produto (P343 2), que a IA escreve vendo o vídeo (produto: o nome
    do produto para ela; sem ele, o vídeo vai sem os textos), sem o preço (P80); o registro conta quantos
    abrem com a frase (PROCESSO_DO_GANCHO). As versões modificadas ficam só no exemplo. Se o Editor
    2 não sai, o vídeo vai com o Editor 1 (foto, miniatura e seta, sem legendas). Escolhas do
    Rafael (28/10/2026, P50 e P51): DECISOES.md, Shopee Vídeo. Com avisos=True (bebida
    alcoólica), a capa dos avisos abre o vídeo nos dois.
    Devolve (motivo, como, detalhe): motivo "" quando o vídeo saiu editado; como, o jeito
    (COM_LEGENDAS, SEM_LEGENDAS_NA_TELA ou SO_COM_O_EDITOR_1, mais COM_OS_AVISOS); detalhe,
    o porquê fixo de faltar algum texto ou o Editor 2 ("" quando não falta nada). O vídeo sem
    som ganha a música de fundo da vez (P55), e o de som baixo demais em que ninguém fala também (P237 1:
    fala_no_som_baixinho, com o registro PROCESSO_DO_BAIXINHO), e o jeito leva COM_MUSICA. Com a capa com
    chamada ligada (P76), a frase curta da IA para a capa (P106; sem ela, a vantagem) vai na capa
    de todos os vídeos (P100), e o jeito leva COM_A_CHAMADA. Com as outras_fotos (bytes das
    outras fotos diferentes dos produtos do post, as que cabem: fotos_que_cabem), a miniatura
    troca entre a foto e cada uma delas (P103), e o jeito leva COM_A_MINIATURA_ALTERNADA.
    A capa com a frase abre o vídeo, no rascunho do robô e no modo assistente (P125). Com
    rotulo_de_ia=True (o vídeo vai com o Rótulo de IA ligado), a moldura do cartão, as setinhas e a legenda da fala sobem com o
    cartão do app (SUBIDA_COM_O_ROTULO_DE_IA). Com a cor principal do produto, que a IA diz com os
    textos (P159 2), o fio e a faixa da capa, a caixa da frase do começo e a moldura da
    miniatura vão nela (o fio e a faixa, só quando ela não some no fundo da foto; senão, na 2ª cor
    do produto ou num tom da cor: cor_da_faixa, P173 e P174 3); anotar (dict) recebe em "cor" a cor
    da faixa (nome_da_cor: o nome, o #rrggbb do tom ou "" com o laranja), que o robô guarda no
    rascunho para conferir a faixa no post. A foto do anúncio vai à capa inteira, com as letras que
    tiver (P181 2); com a capa, anotar recebe em "letras" "1" ou "0" (se ela tem letras, pela IA:
    letras_da_foto; "" sem a resposta), para a medição de quais posts levam punição. As escolhas do
    painel (escolhas; None, as que estão lá: escolhas_do_painel, P192 1) dizem o lado da miniatura (ou
    sem ela), se vão a legenda da fala, a seta e a moldura do cartão, e a cor da moldura; o jeito
    leva as que mudam o vídeo. Com coisa do criador no canto do painel, a miniatura vai inteira ao outro
    canto de cima, se ele estiver livre (P213 1: canto_da_miniatura; o jeito leva
    COM_A_MINIATURA_NO_OUTRO_CANTO, e o Editar ✏️ guarda o canto em que ela saiu), e os textos da tela ficam
    sempre no alto, ao lado da miniatura, e o que, na hora dele, cobriria o que o criador pôs por cima, o
    produto ou um rosto não aparece (P220 1). O som do vídeo vai ao volume das nossas músicas, sem estourar, e o
    registro anota quanto ele subiu ou desceu (P222 1). Com musica_no_lugar (o vídeo de IA de unboxing, sem fala,
    P256 2), a música de fundo vai no lugar do som, mesmo com o som do vídeo, e sem a legenda da fala. Com o cupom (o
    cupom do vídeo que vale agora, no rascunho do robô), a chamada fala dele (P313 1). Com medir_a_abertura (o vídeo
    da fonte do rascunho do robô e o do Rafael no modo assistente, P390 1), a frase do começo vai na fórmula ("Achei
    na Shopee" ou "POV: você") num vídeo e na de hoje no seguinte, pela vez (tirar_a_vez_da_formula), e anotar
    recebe em "abertura" como ela saiu, só quando apareceu no vídeo (COM_A_FORMULA, FRASE_DE_HOJE ou "", fora da
    medição); a vez da fórmula que não sai volta. Com o corpo_da_skill (o vídeo de IA editado pelo Claude com a skill
    de edição do curso, P420 1 e P421 1: edicao_claude), a IA vê o vídeo como veio (video), e a edição vai no corpo,
    que já tem a legenda e os textos da skill: por cima dele vão só a capa, a seta, a miniatura e a chamada do fim,
    sem a legenda da fala, a frase do começo e a música de fundo (e, com sem_a_chamada, sem a chamada: a voz já a faz, e
    o Claude pediu; com miniatura_em, a miniatura só entra nesse segundo dele, MINIATURA_EM; com
    som_da_capa, o som dele já traz, no começo, o da foto do começo); o jeito leva COM_A_EDICAO_DO_CLAUDE, e o Editar ✏️ refaz do
    mesmo jeito ("da_skill" no que ele guarda). Escolhas do Rafael: DECISOES.md, Shopee Vídeo. Com um estilo
    (estilos_da_edicao: a Zoeira ou o Dinâmico), o servidor faz o corpo nele, com a legenda, a música e os sons, e por
    cima vão as mesmas peças; o vídeo que não serve para o estilo vai com a edição de sempre. Nela, com um estilo pedido
    (também o Normal), o vídeo sem música nenhuma ganha a nossa, baixinha (P447 1), e anotar recebe em "estilo" o que
    saiu. tem_musica: o vídeo já chega com música (a nossa, por baixo da narração, ou a separada da fala), e nenhuma
    outra entra. da_foto: o vídeo é o comercial feito com a foto do anúncio (comercial_da_foto): os textos dos estilos vão no alto,
    acima do produto e ao lado da miniatura (estilos_da_edicao._faixa). frase: a frase do começo que o Claude escolheu, fora da medição.
    sortear_a_abertura: o vídeo de um amigo do grupo, que também abre com a fórmula em metade das vezes, por sorteio, sem mexer na vez da
    medição dos vídeos do Rafael. anotar recebe também em "na_tela" o tempo de cada texto e trecho da legenda ([início, fim], em segundos
    do vídeo), que a gaveta do grupo confere (gaveta_dos_amigos).
    """
    escolhas = escolhas_certas(escolhas_do_painel() if escolhas is None else escolhas)
    if musica_no_lugar or corpo_da_skill:
        escolhas = dict(escolhas, legenda=False)
    if corpo_da_skill and miniatura_em:
        escolhas = escolhas_certas(dict(escolhas, **{MINIATURA_EM: miniatura_em}))
    lado = escolhas["miniatura"]
    if not foto:
        # Sem a foto do anúncio nenhum dos dois sai: o motivo é o do Editor 1, sem gastar a IA.
        return (editar(video, foto, destino, avisos, escolhas=escolhas),
                SO_COM_O_EDITOR_1 + (COM_OS_AVISOS if avisos else ""), "")
    # A foto que o criador deixou parada no alto sai antes de tudo: a IA, os textos e a miniatura já veem o vídeo aproximado.
    aproximado, como_aproximou = ("", None) if corpo_da_skill or da_foto or avisos else tira_do_alto.sem_a_foto(video, produto, destino)
    video = aproximado or video
    # A frase do começo na fórmula num vídeo e na de hoje no seguinte (P390 1): a vez só anda no vídeo que pede os
    # textos à IA.
    formula = medida = None
    if METADE_COM_A_FORMULA and produto and not frase:
        if medir_a_abertura:
            formula = medida = tirar_a_vez_da_formula() == COM_A_FORMULA
        elif sortear_a_abertura:
            formula = random.random() < 0.5
        if anotar is not None and formula is not None:
            anotar["formula"] = formula         # para o caderno da edição repetir o mesmo vídeo (caderno_da_edicao)
    etapas = registro_processos.Etapas()
    esperar_as_medidas = _adiantar_as_medidas(video) if produto and not corpo_da_skill else None
    textos = textos_da_tela(video, produto, lado, **({"cupom": cupom} if cupom else {}),
                            **({"formula": formula} if formula is not None else {}),
                            **({"frase": frase} if frase else {})) if produto else {}
    etapas.feita("textos")
    if esperar_as_medidas:
        esperar_as_medidas()
        etapas.feita("som")
    if textos and (tem_musica or (videos.fundo_da_voz(video) or (False,))[-1]):
        # Também no vídeo em que a nossa toca por baixo da narração: outra nossa nunca entra por cima dela.
        textos["tem_musica"] = textos["musica_certa"] = True
    elif textos and not corpo_da_skill:
        _conferir_a_musica(video, textos)
    if corpo_da_skill and sem_a_chamada and textos:
        textos["chamada"] = ""
    # O título que o criador escreveu e deixou parado no alto some atrás da caixinha, com os nossos textos e a miniatura nela (P480 1):
    # antes da cena da frase, que não abre o vídeo com texto dele.
    na_caixinha, com_a_caixinha = {}, ""
    if textos and lado != SEM_MINIATURA and not (avisos or corpo_da_skill or da_foto) and caixinha_do_titulo.entra(video, textos, produto):
        na_caixinha = {"na_caixinha": True}
        escolhas = escolhas_certas(dict(escolhas, **{NA_CAIXINHA: caixinha_do_titulo.que_enchem(textos)}))
    vez_da_frase = textos.get("abertura", "")
    # A música de fundo no vídeo sem som (P55) e no de som baixo demais em que ninguém fala (P237 1): a fala que a IA
    # ouviu evita perguntar ao reconhecimento de voz.
    som = {}
    if not corpo_da_skill:
        # A borda preta fina que o vídeo já traz sai em toda a edição (videos.tela_da_edicao).
        videos.recorte_da_tela(video)
    # A cor do produto no lugar do laranja e do preto (P159 2); o registro conta cada uma.
    cor = cor_do_produto(textos.get("cor"))
    # A frase do começo abre sozinha na tela, antes do vídeo, com a imagem que se revela quando ela acaba (P463 1:
    # cena_da_frase), nos três estilos; o vídeo editado pelo Claude já traz a dele.
    vai_a_cena, pasta_da_cena, cena = False, "", None
    if cena_da_frase.LIGADA and textos and not avisos and not corpo_da_skill:
        sem_a_cena = cena_da_frase.por_que_nao(textos, videos.duracao(video), SEGUNDOS_DA_FOTO)
        vai_a_cena = not sem_a_cena
        if sem_a_cena:
            cena_da_frase.registrar(sem_a_cena)
    # Sem a nossa miniatura quando o criador já pôs coisa no canto dela (P81); menor quando a
    # coisa dele fica logo abaixo do canto (P97); no outro canto de cima, quando ele está livre (P213 1),
    # e aí os nossos textos do alto vão para o lado oposto ao dela. Sem ela também quando o Rafael a
    # desliga no painel, que diz o canto dela (P192 1).
    canto = canto_da_miniatura(video, textos, lado)
    if corpo_da_skill:
        # A IA viu os cantos livres no vídeo original, e não no editado.
        canto = _canto_no_corpo(corpo_da_skill, dict(escolhas, miniatura=canto))
    if da_foto and textos:
        textos["da_foto"] = canto
    # Com coisa do criador nos dois cantos de cima, a miniatura vai logo embaixo dela, e os nossos textos e a chamada descem junto: antes
    # da conferência do lugar deles e do estilo.
    if textos and not corpo_da_skill and canto != SEM_MINIATURA and not miniatura_no_video(textos, canto):
        escolhas = escolhas_certas(dict(escolhas, **{MINIATURA_ABAIXO: miniatura_abaixo(video, textos, canto, produto)}))
        textos["desce"] = (escolhas.get(MINIATURA_ABAIXO) or [0])[0]
    # Num corpo já editado, por cima vai só a chamada do fim, e a voz que já a faz a tira. O Normal é um dos três do sorteio
    # (estilos_da_edicao.estilo_da_vez), mas é a edição de sempre, sem corpo.
    com_estilo = bool(estilo and estilo != ESTILO_NORMAL and textos and not avisos and not corpo_da_skill and not musica_no_lugar)
    sem_a_nossa_chamada = com_estilo and escolhas["legenda"] and textos.get("chamada") and a_fala_ja_chama(textos)
    # Na edição normal do vídeo em que ninguém fala, os textos do momento no lugar da vantagem.
    na_normal = {"os_do_momento": True, "na_cena": vai_a_cena} \
        if textos and not avisos and not corpo_da_skill and manchetes_no_vidro(textos) \
        and not (textos.get("legendas") or textos.get("falas") or textos.get("por_cima") and not textos.get("desce")) else {}
    o_alto = None if sem_a_nossa_chamada or corpo_da_skill and not textos.get("chamada") \
        else _conferir_o_alto_ao_lado(video, textos, canto, produto, **({} if com_estilo else na_normal), **na_caixinha)
    # No corpo que o Claude editou, o lugar da seta já ficou livre: o que o criador pôs no vídeo de antes não conta.
    a_seta = None if not textos or not escolhas["setinhas"] else (lambda: True) if corpo_da_skill \
        else _conferir_a_seta(video, textos, rotulo_de_ia)
    # O corpo já editado: o do Claude ou, com um estilo, o que o servidor faz agora.
    corpo, nome_do_estilo, plano = corpo_da_skill, "", None
    if com_estilo:
        corpo, nome_do_estilo, plano = _corpo_do_estilo(
            video, estilo, produto, textos, destino, dict(escolhas, miniatura=canto, **{ALTO_CONFERIDO: o_alto}), cor, vai_a_cena,
            rotulo_de_ia)
        if corpo:
            if sem_a_nossa_chamada or (plano or {}).get("sem_a_chamada"):
                textos["chamada"] = ""
                registro_processos.registrar("shopee_video", PROCESSO_DA_CHAMADA_DO_FIM,
                                             NA_VOZ if sem_a_nossa_chamada else EM_CIMA_DA_LEGENDA, "", ok=None)
            escolhas = dict(escolhas, legenda=False, **({NA_CAIXINHA: []} if na_caixinha else {}))
        elif sem_a_nossa_chamada or na_normal:
            # O estilo que não saiu dá lugar à edição de sempre, com os nossos textos no alto e, sem ninguém falando, os do momento.
            o_alto = _conferir_o_alto_ao_lado(video, textos, canto, produto, **na_normal, **na_caixinha)
        etapas.feita("estilo")
    if na_caixinha and not corpo:
        com_a_caixinha = _com_a_caixinha(video, textos, destino)
        if not com_a_caixinha:
            # Sem ela, o título do criador continua à vista, e nada nosso vai por cima dele.
            escolhas = escolhas_certas(dict(escolhas, **{NA_CAIXINHA: None}))
            textos["texto_no_video"] = True
        video = com_a_caixinha or video
    # O corpo pronto vai com o som dele: o que o Claude deixou (o do Flow como veio, lição 12 do licoes_edicao.md) ou o
    # do estilo.
    musica_da_vez = None if corpo else musicas_de_fundo(
        video, ouviu_fala=bool(textos.get("legendas") or textos.get("falas")), anotar=som,
        escolhida=textos.get("musica"), forcar=musica_no_lugar)[0]
    musica = _caminho(musica_da_vez)
    # O que falta no som do vídeo: a música, baixinha, quando ele não tem nenhuma (P447 1), em toda edição do servidor: é ela
    # que abre o vídeo e segue até o fim dele.
    com_musica, a_baixinha = _com_a_musica_baixinha(video, textos, destino) \
        if textos and not avisos and not corpo and not musica else ("", None)
    baixinha = _caminho(a_baixinha)
    if estilo and anotar is not None:
        anotar["estilo"] = estilo if nome_do_estilo else ESTILO_NORMAL
    # O fio e a faixa da capa: a cor do produto ou, no produto sem cor (P465 1) e no de outra cor na foto, a cor viva
    # dela, e a 2ª cor, para quando a principal some no fundo da foto (P173). A moldura da miniatura, que mostra a mesma
    # foto, vai com a faixa quando a cor do produto não está nela.
    na_capa, segunda = cores_da_capa(textos, foto)
    fora_da_foto = cor_fora_da_foto(textos, foto)
    pela_foto = fora_da_foto or textos.get("cor") in SEM_COR
    na_moldura = cor_da_faixa(foto, na_capa, segunda) if fora_da_foto else cor
    if textos:
        registro_processos.registrar("shopee_video", PROCESSO_DA_COR, textos.get("cor") if cor else COM_AS_CORES_DE_SEMPRE,
                                     "" if cor else (textos.get("cor") or "a IA não disse a cor"), ok=None)
        # Se a IA deu os lugares livres (do vídeo todo e de cada momento) e o tempo do que o criador pôs por
        # cima (P212 1 e P220 1): o checkup confere que o pedido é seguido, mesmo nos vídeos em que todos entraram.
        coisas = textos.get("por_cima", ())
        registro_processos.registrar("shopee_video", PROCESSO_DOS_LUGARES,
                                     COM_OS_MOMENTOS if "lugares_nos_momentos" in textos
                                     else COM_A_LISTA if "lugares" in textos else SEM_A_LISTA,
                                     NADA_DO_CRIADOR if not coisas
                                     else COM_O_TEMPO if any(len(coisa) >= 6 for coisa in coisas) else SEM_O_TEMPO,
                                     ok=None)
    if anotar is not None:
        anotar["cor"] = textos.get("cor", "") if cor else ""
    # Sem a frase da capa, o nome e a vantagem da IA, a capa fica a de antes; a bebida alcoólica, com a
    # dos avisos. A capa com chamada vai em todos os vídeos, menos na bebida alcoólica, que abre
    # com a capa dos avisos. Escolha do Rafael (30/10, P100): DECISOES.md, Shopee Vídeo.
    frase = sem_a_cor_de_fora(frase_da_capa(textos), foto)
    capa = None
    if capa_ligada() and not avisos and frase:
        # Quantas capas saem com a frase curta (P122), quantas só na 2ª vez e quantas com o
        # nome (P131) ou a vantagem, por falta dela, e por quê.
        resultado, detalhe, ok = registro_da_frase(textos, frase)
        registro_processos.registrar("shopee_video", PROCESSO_DA_FRASE_DA_CAPA, resultado, detalhe, ok=ok)
        # A foto do anúncio vai à capa inteira, com as letras que tiver (P181 2). No rascunho do robô
        # (anotar), a IA diz se ela tem letras, para a medição de quais posts levam punição (P146 2);
        # o modo assistente fica fora da medição e não gasta a pergunta.
        if anotar is not None:
            letras = letras_da_foto(foto)
            registro_processos.registrar("shopee_video", PROCESSO_DAS_LETRAS_DA_FOTO, letras, "",
                                         ok=letras != SEM_RESPOSTA_DAS_LETRAS)
            anotar["letras"] = LETRAS_ANOTADAS.get(letras, "")
        # A foto colada num quadrado branco entra nas capas sem as faixas brancas de enchimento (P206 1
        # e P207 1): o registro conta quantas e de que lado.
        faixas = faixas_brancas(foto)
        if faixas:
            registro_processos.registrar("shopee_video", PROCESSO_DAS_FAIXAS_BRANCAS, faixas[0], "", ok=None)
        capa = _capa_da_vez(foto, frase, cor=na_capa, segunda=segunda)
        faixa = cor_da_faixa(foto, na_capa, segunda) if capa else None
        if faixa and pela_foto:
            registro_processos.registrar("shopee_video", PROCESSO_DA_CAPA_PELA_FOTO,
                                         O_LARANJA if not na_capa else A_2A_COR if na_capa == segunda else A_COR_VIVA,
                                         FORA_DA_FOTO.format(cor=textos["cor"]) if fora_da_foto else textos["cor"], ok=None)
            if anotar is not None:
                anotar["cor"] = nome_da_cor(faixa)
        if faixa and faixa != (na_capa or LARANJA_DA_SHOPEE):
            # A faixa que some no fundo da foto vai na 2ª cor do produto (P173) ou, sem ela, num tom
            # da cor (P174 3): o registro conta de onde veio a cor, e o robô confere no post a faixa
            # na cor em que ela saiu.
            nome = nome_da_cor(faixa)
            if segunda and faixa == tuple(segunda):
                resultado, detalhe = A_2A_COR, nome or "laranja"
            else:
                detalhe = A_2A_COR_SOME_TAMBEM if segunda else SEM_A_2A_COR
                resultado = ((TOM_MAIS_ESCURO if sum(faixa) < sum(na_capa or LARANJA_DA_SHOPEE) else TOM_MAIS_CLARO)
                             if nome.startswith("#") else nome or "laranja")
            registro_processos.registrar("shopee_video", PROCESSO_DA_FAIXA_QUE_SOME, resultado, detalhe, ok=None)
            if anotar is not None:
                anotar["cor"] = nome
    abertura = capa
    if capa:
        # O 1º quadro, que o app usa como capa da grade, vai com a capa da grade; o resto da
        # abertura, com a do vídeo aberto (P129). Sem esta, a da grade fica na abertura toda.
        no_video = _capa_da_vez(foto, frase, no_video=True, cor=na_capa, segunda=segunda)
        if no_video:
            abertura = (capa, no_video)
    if canto != lado:
        if not corpo_da_skill:
            registro_processos.registrar("shopee_video", PROCESSO_DO_CANTO, MINIATURA_NO_OUTRO_CANTO,
                                         f"o do painel: {por_que_a_miniatura(textos, lado)}", ok=True)
        escolhas = dict(escolhas, miniatura=canto)
    # No corpo que o Claude editou, os cantos já foram conferidos nele (_canto_no_corpo): a coisa do criador do vídeo de antes não conta.
    miniatura = LARGURA_DA_MINIATURA if corpo_da_skill and canto != SEM_MINIATURA else largura_nas_escolhas(textos, escolhas)
    if textos.get("canto_filmado"):
        registro_processos.registrar("shopee_video", PROCESSO_DO_CANTO, CANTO_FILMADO,
                                     f"a 1ª resposta: {textos['canto_filmado']}", ok=True)
    if canto != SEM_MINIATURA and miniatura < LARGURA_DA_MINIATURA and not escolhas.get(MINIATURA_ABAIXO):
        registro_processos.registrar("shopee_video", PROCESSO_DO_CANTO, "menor" if miniatura else "de fora",
                                     por_que_a_miniatura(textos, canto)
                                     + (f"; {textos['outro_canto']}" if textos.get("outro_canto") else ""))
    avisado = _avisado(avisos, bool(capa), musica, miniatura, outras_fotos, escolhas, na_moldura, lado)
    if corpo:
        avisado += COM_O_ESTILO.format(estilo=nome_do_estilo) if nome_do_estilo else COM_A_EDICAO_DO_CLAUDE
    # As legendas da fala (P118): só o que alguém fala, num vídeo que ainda não a tem escrita na tela,
    # no tempo do áudio, palavra por palavra; nenhuma com ela desligada no painel (P192 1).
    if not escolhas["legenda"]:
        legendas, sem_legendas = [], LEGENDAS_DESLIGADAS
    else:
        legendas, sem_legendas = legendas_da_fala(textos) if produto else ([], SEM_AS_LEGENDAS_DA_IA)
    legendas, tempo_das_legendas, detalhe_do_tempo = legendas_no_tempo(video, legendas)
    if tempo_das_legendas:
        registro_processos.registrar("shopee_video", PROCESSO_DO_TEMPO_DAS_LEGENDAS, tempo_das_legendas,
                                     detalhe_do_tempo, ok=tempo_das_legendas == PELO_AUDIO)
    etapas.feita("capa")
    if vai_a_cena:
        pasta_da_cena = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(destino)))
        cena = _a_cena_da_frase(video, textos, produto, cor, pasta_da_cena, baixinha, bool(musica), plano,
                                seta=_lugar_da_seta(escolhas, rotulo_de_ia))
        etapas.feita("cena")
    # A foto do começo com som (_som_da_foto): o da cena já a cobre, e a nossa música, quando é o som do vídeo, também.
    som_da_abertura = videos.NO_CORPO if corpo_da_skill and som_da_capa else None
    if textos and not cena and not musica and not corpo_da_skill:
        pasta_da_cena = pasta_da_cena or tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(destino)))
        som_da_abertura = _som_da_foto(video, textos, pasta_da_cena, baixinha, plano)
    if o_alto:
        o_alto()
        etapas.feita("lugares")
    if a_seta and a_seta():
        escolhas = escolhas_certas(dict(escolhas, **{SETA_LIVRE: True}))
    if anotar is not None:
        # O que o Editar ✏️ do rascunho precisa para refazer a edição sem perguntar de novo à IA (P192 1).
        # O tempo da foto do começo também: o Editar ✏️ a refaz com ele, e a medição da P221 1 separa os posts.
        anotar["refazer"] = {"textos": textos_para_guardar(textos), "frase": frase if capa else "",
                             "musica": musica_da_vez[0] if musica_da_vez else "", "avisos": bool(avisos),
                             "rotulo_de_ia": bool(rotulo_de_ia), "escolhas": escolhas,
                             "segundos_da_foto": SEGUNDOS_DA_FOTO, **({"da_skill": True} if corpo else {}),
                             **({"som_da_capa": True} if som_da_abertura == videos.NO_CORPO else {}),
                             **({"cor_da_capa": list(cor_da_faixa(foto, na_capa, segunda))}
                                if capa and pela_foto else {}),
                             **({"baixinha": a_baixinha[0]} if a_baixinha else {}),
                             **({"cena": cena["cena"]} if cena else {}),
                             **({"aproximado": como_aproximou} if aproximado and not corpo else {})}
    if "gancho" in textos and lugar_dos_textos(textos) != SEM_LUGAR and (cena or not corpo):
        # Quantos vídeos abrem com a frase do começo e quantos com o nome no lugar dela (P343 2).
        registro_processos.registrar("shopee_video", PROCESSO_DO_GANCHO,
                                     COM_O_GANCHO if textos["gancho"] else COM_O_NOME_NO_COMECO,
                                     "" if textos["gancho"] else SEM_O_GANCHO_DA_IA, ok=None)
    comeco, meio, fim = partes_na_tela(textos)
    if cena:
        comeco = None                   # ela já abriu o vídeo, sozinha
    if corpo:
        # No corpo já editado, só a chamada do fim: o começo e o meio são dele.
        comeco = meio = None
    try:
        motivo_2, resumo = editar_2(corpo or com_musica or video, foto, destino, comeco, meio, fim,
                                    lugar_dos_textos(textos), avisos,
                                    musica, abertura, miniatura, outras_fotos, legendas, rotulo_de_ia, cor=na_moldura,
                                    escolhas=escolhas, lugares=lugares_dos_textos(textos, canto),
                                    por_cima=textos.get("por_cima", ()),
                                    nos_momentos=lugares_nos_momentos(textos, canto),
                                    vidro=manchetes_no_vidro(textos), **({"cena": cena} if cena else {}),
                                    **({"som_da_abertura": som_da_abertura} if som_da_abertura else {}),
                                    **({"momentos": textos["momentos"], "cor_da_forte": cor_do_momento(textos)}
                                       if textos.get("momentos") and not corpo else {}))
    except Exception as e:
        # O erro no meio do Editor 2 também deixa o vídeo ir com o Editor 1.
        motivo_2, resumo = f"erro ({type(e).__name__})", {}
    if not motivo_2:
        etapas.feita("montagem")
        registro_processos.registrar(
            "shopee_video", PROCESSO_DAS_ETAPAS, nome_do_estilo or ("com a edição do Claude" if corpo_da_skill else "Normal"),
            f"vídeo de {videos.duracao(video):.0f} s: {etapas.texto()}", ok=None)
        postas = resumo.get("legendas", 0)
        # Com as palavras e os segundos de fala, o checkup vê se a IA resume a fala (poucas palavras
        # por segundo): a legenda é a fala inteira (pedido do Rafael, 02/11).
        palavras = sum(len(texto.split()) for _inicio, _fim, texto, *_tempos in legendas)
        segundos = sum(max(0.0, fim - inicio) for inicio, fim, *_resto in legendas)
        registro_processos.registrar("shopee_video", PROCESSO_DAS_LEGENDAS, "postas" if postas else "sem as legendas",
                                     f"{postas} trecho(s), {palavras} palavra(s) em {segundos:.0f} s de fala"
                                     if postas else sem_legendas or "nenhum trecho cabe", ok=True if postas else None)
        avisado += COM_AS_LEGENDAS_DA_FALA if postas else ""
        _registrar_o_que_sumiu(resumo.get("sob_o_criador"), resumo.get("original") or 0.0, _na_seta(textos.get("por_cima"), rotulo_de_ia))
        _registrar_o_volume(resumo.get("volume"))
        _registrar_o_baixinho(som.get("baixinho"))
        _registrar_a_musica(som.get("musica"))
        fora = resumo.get("nao_entraram") or {}
        if fora:
            # Os textos da tela que não entraram por cobrir, na hora deles, o que o criador pôs por cima, o
            # produto ou um rosto (P220 1).
            registro_processos.registrar("shopee_video", PROCESSO_DOS_TEXTOS_DE_FORA,
                                         "algum ficou de fora" if resumo.get("textos") else "nenhum entrou",
                                         f"{fora.get('pelo_criador', 0)} pelo que o criador pôs por cima, "
                                         f"{fora.get('pelo_produto', 0)} pelo produto ou um rosto", ok=None)
        detalhe = ""
        if textos.get("texto_no_video"):
            # Com a parte do tempo em que o texto do criador fica na tela (P52: mais da metade).
            detalhe = TEXTO_JA_NO_VIDEO + (f" ({textos['parte_com_texto']:.0%} do tempo)"
                                           if "parte_com_texto" in textos else "")
        elif not tem_texto_na_tela(textos):
            detalhe = SEM_OS_TEXTOS_DA_IA
        elif fora and not resumo.get("textos"):
            detalhe = SEM_O_LUGAR_FIXO
        # A frase do começo que não apareceu (cobriria o produto, um rosto ou o que o criador pôs por cima) fica de
        # fora da medição da P390 1.
        _anotar_a_abertura(anotar, medida, vez_da_frase if cena or comeco in (resumo.get("textos") or ()) else "",
                           textos.get("gancho"))
        na_tela = _tempos_na_tela(plano, resumo)
        if anotar is not None and na_tela:
            anotar["na_tela"] = na_tela
        _largar_o_corpo(corpo if nome_do_estilo else com_musica)
        _largar_o_corpo(aproximado)
        _largar_o_corpo(com_a_caixinha)
        _largar_a_cena(pasta_da_cena)
        cena_da_frase.lembrar(destino, cena["segundos"] if cena else 0.0)
        return "", (COM_LEGENDAS if resumo.get("textos") else SEM_LEGENDAS_NA_TELA) + avisado, detalhe
    sob = {}
    motivo_1 = editar(corpo or com_musica or video, foto, destino, avisos, musica, abertura, miniatura, outras_fotos,
                      rotulo_de_ia, cor=na_moldura, escolhas=escolhas, por_cima=textos.get("por_cima", ()), anotar=sob,
                      **({"cena": cena} if cena else {}), **({"som_da_abertura": som_da_abertura} if som_da_abertura else {}))
    if not motivo_1:
        _registrar_o_que_sumiu(sob.get("sob_o_criador"), na_seta=_na_seta(textos.get("por_cima"), rotulo_de_ia))
        _registrar_o_volume(sob.get("volume"))
        _registrar_o_baixinho(som.get("baixinho"))
        _registrar_a_musica(som.get("musica"))
        cena_da_frase.lembrar(destino, cena["segundos"] if cena else 0.0)
    # O Editor 1 vai sem os textos da tela: sem a cena, a frase do começo não aparece, e o vídeo fica de fora da medição.
    _anotar_a_abertura(anotar, medida, vez_da_frase if cena else "", textos.get("gancho"))
    _largar_o_corpo(corpo if nome_do_estilo else com_musica)
    _largar_o_corpo(aproximado)
    _largar_o_corpo(com_a_caixinha)
    _largar_a_cena(pasta_da_cena)
    return motivo_1, SO_COM_O_EDITOR_1 + avisado, f"o Editor 2 não saiu: {motivo_2}"


def _com_a_caixinha(video, textos, destino):
    """O vídeo com a caixinha no lugar do título do criador (textos["titulo"]), para a edição Normal ir por cima; "" quando não saiu."""
    import estilos_da_edicao
    novo = f"{destino}.caixinha.mp4"
    porque = estilos_da_edicao.com_a_caixinha(video, textos["titulo"], novo)
    if not porque:
        return novo
    caixinha_do_titulo.nao_saiu(porque)
    _largar_o_corpo(novo)
    return ""


def _tempos_na_tela(plano, resumo):
    """
    [[início, fim]] de cada texto nosso e de cada trecho da legenda no vídeo, em segundos dele: os que o estilo desenhou (plano) e os que
    a edição pôs por cima (resumo["na_tela"]).
    """
    do_estilo = [([palavra["t"] for linha in texto["linhas"] for palavra in linha["palavras"]], texto["fim"])
                 for texto in (plano or {}).get("textos") or ()]
    tempos = [(min(entram), fim) for entram, fim in do_estilo if entram] + list((resumo or {}).get("na_tela") or ())
    return [[round(inicio, 2), round(fim, 2)] for inicio, fim in sorted(tempos)]


# Quantos vídeos da medição da P390 1 abrem com a frase na fórmula, quantos com a de hoje e quantos ficam de fora (a
# IA escreveu fora da fórmula, não deu a frase ou ela não apareceu no vídeo).
PROCESSO_DA_ABERTURA = "edição do vídeo: frase do começo na fórmula"


def _anotar_a_abertura(anotar, formula, abertura, gancho=""):
    """
    A vez da frase do começo do vídeo editado (P390 1): em anotar["abertura"], o registro conta, com a fórmula da frase (gancho), que
    o próximo vídeo não repete (a_ultima_formula), e a vez da fórmula que não saiu volta (devolver_a_vez_da_formula). Nada com o vídeo
    fora da medição (formula None).
    """
    if formula is None:
        return
    if anotar is not None:
        anotar["abertura"] = abertura
    registro_processos.registrar("shopee_video", PROCESSO_DA_ABERTURA,
                                 {COM_A_FORMULA: "na fórmula", FRASE_DE_HOJE: "a frase de hoje"}.get(abertura,
                                                                                                    "fora da medição"),
                                 qual_formula(gancho) if abertura else "na vez da fórmula" if formula else "na vez da frase de hoje",
                                 ok=None)
    if formula and abertura != COM_A_FORMULA:
        devolver_a_vez_da_formula()
    elif formula:
        db.atualizar_config(CHAVE_DA_FORMULA, lambda dados: dados.update(ultima=qual_formula(gancho)))


# O que o Editar ✏️ guarda dos textos da IA de cada rascunho (P192 1): o que a edição usa, sem a frase da
# capa, que vai à parte.
TEXTOS_GUARDADOS = ("nome", "vantagem", "chamada", "lugar", "texto_no_video", "canto_ocupado", "por_cima",
                    "lado_olhado", "legendas", "legenda_no_video", "cor", "cor_2", "lugares", "outro_canto_ocupado",
                    "lugares_nos_momentos", "gancho", "produto_em", "tira", "momentos", "tem_musica", "titulo", CHAVE_DAS_MANCHETES)


def textos_para_guardar(textos):
    """Os textos da IA que a edição usa, em JSON (as caixas e as legendas viram listas)."""
    guardar = {}
    for chave in TEXTOS_GUARDADOS:
        if chave in textos:
            valor = textos[chave]
            guardar[chave] = [list(item) for item in valor] if chave in ("por_cima", "legendas") else valor
    return guardar


def _textos_guardados(guardados):
    """Os textos guardados por textos_para_guardar de volta como a edição os usa (as listas viram tuplas)."""
    textos = {}
    for chave in TEXTOS_GUARDADOS:
        if chave in (guardados or {}):
            valor = guardados[chave]
            textos[chave] = ([tuple(item) for item in valor if isinstance(item, (list, tuple))]
                             if chave in ("por_cima", "legendas") else valor)
    return textos


def refazer_para_postar(video, foto, destino, guardado, outras_fotos=(), lado=None, legenda=None):
    """
    O Editar ✏️ de um rascunho do robô (P192 1): a edição do vídeo original (video) refeita em destino,
    sem perguntar de novo à IA, com o que editar_para_postar guardou (guardado: o anotar["refazer"] dele) e
    a mesma foto do anúncio (foto) e fotos da miniatura que troca (outras_fotos). Muda só o lado da
    miniatura (lado: direita, esquerda ou sem) e a legenda da fala (legenda: True ou False); a música, a
    capa com a frase, os textos, as setinhas, a moldura e a cor ficam as do rascunho. Com a miniatura do
    outro lado, ela diminui ou fica de fora pelo que o criador pôs no alto (P81 e P97): o lado que o Rafael
    escolhe aqui vale, sem ir sozinha ao outro canto (P213 1 é para o rascunho que o robô prepara; o lado
    guardado já é o canto em que ela saiu). Os textos da tela ficam no alto, ao lado da miniatura, e o que
    cobriria, na hora dele, o que o criador pôs por cima, o produto ou um rosto não aparece, como no rascunho
    (P220 1). A foto do começo fica o tempo com que o rascunho foi feito (P221 1; o de antes dela não o guardou e
    foi com SEGUNDOS_DA_FOTO_SEM_ANOTACAO), e a cena da frase do começo, quando ele a tem, é a mesma (P463 1). Devolve
    (motivo, como): motivo "" quando saiu.
    """
    escolhas = escolhas_certas((guardado or {}).get("escolhas"))
    # O corpo editado pelo Claude (edicao_claude) ou por um estilo: o vídeo guardado já traz a legenda e os textos dele; por
    # cima, como no rascunho, só a capa, a seta, a miniatura e a chamada do fim.
    da_skill = bool((guardado or {}).get("da_skill"))
    # O rascunho que saiu com a imagem aproximada, sem a foto do criador no alto (tira_do_alto): os lugares dos textos são os dela.
    aproximado = ""
    if (guardado or {}).get("aproximado") and not da_skill:
        aproximado = tira_do_alto.de_novo(video, destino, guardado["aproximado"])
        if not aproximado:
            return tira_do_alto.NAO_SAIU, ""
    video = aproximado or video
    if lado in LADOS_DA_MINIATURA:
        escolhas["miniatura"] = lado
    elif da_skill:
        escolhas["miniatura"] = _canto_no_corpo(video, escolhas)
    if da_skill:
        # A que desceu era pela coisa do criador no vídeo de antes, e o corpo do Claude já tem o canto livre.
        escolhas.pop(MINIATURA_ABAIXO, None)
    if legenda is not None:
        escolhas["legenda"] = bool(legenda)
    textos = _textos_guardados((guardado or {}).get("textos"))
    cor, segunda = cor_do_produto(textos.get("cor")), cor_da_segunda(textos.get("cor_2"))
    na_capa = na_moldura = cor
    if (guardado or {}).get("cor_da_capa"):
        # A faixa na cor da foto, como ela saiu (P465 1), e a moldura, quando a do produto não estava nela
        # (cor_fora_da_foto); o rascunho de antes, na do produto.
        na_capa, segunda = tuple(guardado["cor_da_capa"]), None
        na_moldura = cor if textos.get("cor") in SEM_COR else na_capa
    # A caixinha no lugar do título do criador, a mesma do rascunho; o corpo pronto já a traz.
    com_a_caixinha = _com_a_caixinha(video, textos, destino) if escolhas.get(NA_CAIXINHA) and textos.get("titulo") and not da_skill else ""
    if escolhas.get(NA_CAIXINHA) and not da_skill and not com_a_caixinha:
        _largar_o_corpo(aproximado)
        return SEM_A_CAIXINHA, ""
    video = com_a_caixinha or video
    musica = dict(MUSICAS).get((guardado or {}).get("musica") or "")
    musica = os.path.join(PASTA_DA_MIDIA, musica) if musica else None
    avisos, frase = bool((guardado or {}).get("avisos")), (guardado or {}).get("frase") or ""
    abertura = None
    if frase and not avisos:
        # A mesma capa com a frase (P125), refeita com a foto e a cor do rascunho.
        capa = _capa_da_vez(foto, frase, cor=na_capa, segunda=segunda)
        no_video = _capa_da_vez(foto, frase, no_video=True, cor=na_capa, segunda=segunda) if capa else None
        abertura = (capa, no_video) if capa and no_video else capa
    canto = escolhas["miniatura"]
    # Os textos do momento do rascunho; com a miniatura do outro lado, o lugar deles ali não foi conferido.
    momentos = textos.get("momentos") or ()
    if canto != escolhas_certas((guardado or {}).get("escolhas"))["miniatura"]:
        momentos = [{chave: valor for chave, valor in momento.items() if chave != "livre"} for momento in momentos]
    miniatura = LARGURA_DA_MINIATURA if da_skill and canto != SEM_MINIATURA else largura_nas_escolhas(textos, escolhas)
    if not da_skill:
        videos.recorte_da_tela(video)
    legendas = []
    if escolhas["legenda"] and not da_skill:
        legendas = legendas_no_tempo(video, legendas_da_fala(textos)[0])[0]
    comeco, meio, fim = partes_na_tela(textos)
    # A nossa música por baixo do vídeo sem nenhuma, a mesma do rascunho.
    com_musica, baixinha = _com_a_musica_baixinha(video, textos, destino, guardado["baixinha"]) \
        if (guardado or {}).get("baixinha") and not da_skill and not musica else ("", None)
    com_som, baixinha = com_musica or video, _caminho(baixinha)
    # A cena da frase do rascunho, a mesma, refeita (P463 1); o corpo editado pelo Claude já traz a dele.
    cena, pasta_da_cena = None, ""
    segundos = (guardado or {}).get("segundos_da_foto") or SEGUNDOS_DA_FOTO_SEM_ANOTACAO
    if (guardado or {}).get("cena") and textos.get("gancho") and not da_skill and not avisos:
        pasta_da_cena = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(destino)))
        cena = _a_cena_da_frase(video, textos, "", cor, pasta_da_cena, baixinha, mudo=bool(musica), qual=guardado["cena"],
                                da_foto=segundos, seta=_lugar_da_seta(escolhas, (guardado or {}).get("rotulo_de_ia")))
    som_da_abertura = videos.NO_CORPO if da_skill and guardado.get("som_da_capa") else None
    if textos and not cena and not musica and not da_skill:
        pasta_da_cena = pasta_da_cena or tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(destino)))
        som_da_abertura = _som_da_foto(video, textos, pasta_da_cena, baixinha, segundos=segundos)
    if cena:
        comeco = None
    if da_skill:
        comeco = meio = None
    motivo, resumo = editar_2(com_som, foto, destino, comeco, meio, fim, lugar_dos_textos(textos), avisos,
                              musica, abertura, miniatura, outras_fotos if miniatura else (), legendas,
                              bool((guardado or {}).get("rotulo_de_ia")), cor=na_moldura, escolhas=escolhas,
                              lugares=lugares_dos_textos(textos, canto), por_cima=textos.get("por_cima", ()),
                              nos_momentos=lugares_nos_momentos(textos, canto),
                              segundos=segundos, vidro=manchetes_no_vidro(textos), **({"cena": cena} if cena else {}),
                              **({"som_da_abertura": som_da_abertura} if som_da_abertura else {}),
                              **({"momentos": momentos, "cor_da_forte": cor_do_momento(textos)}
                                 if momentos and not da_skill else {}))
    _largar_o_corpo(com_musica)
    _largar_o_corpo(aproximado)
    _largar_o_corpo(com_a_caixinha)
    _largar_a_cena(pasta_da_cena)
    if motivo:
        return motivo, ""
    como = ((COM_LEGENDAS if resumo.get("textos") else SEM_LEGENDAS_NA_TELA)
            + _avisado(avisos, bool(abertura), musica, miniatura, outras_fotos, escolhas, na_moldura)
            + (COM_AS_LEGENDAS_DA_FALA if resumo.get("legendas") else "")
            + (COM_A_EDICAO_DO_CLAUDE if da_skill else ""))
    return "", como


def _fontes_do_exemplo():
    """A fonte que o robô usa para postar primeiro, depois as outras."""
    fonte = (db.ler_config("shopee_video", {}) or {}).get("fonte", assistente.FONTE_PADRAO)
    return (fonte,) + tuple(f for f in FONTES_COM_EDICAO if f != fonte)


def _videos_do_exemplo(pular):
    """
    (id, arquivo, link) dos próximos vídeos que o robô pegaria para postar (os ainda não
    usados, do mais novo para o mais velho), até VIDEOS_POR_FONTE de cada fonte, sem os de
    pular.
    """
    achados = []
    for fonte in _fontes_do_exemplo():
        da_fonte = 0
        for id_video, arquivo, link, _ in assistente.candidatos_nao_usados(fonte):
            if da_fonte >= VIDEOS_POR_FONTE:
                break
            if (id_video not in pular and arquivo and link and os.path.exists(arquivo)
                    and not arquivo.lower().endswith(assistente.EXTENSOES_DE_IMAGEM)):
                achados.append((id_video, arquivo, link))
                da_fonte += 1
    return achados


def _lembrar(lista, id_video, limite, recomecar=False):
    """Põe o vídeo na lista (ids ou sem_foto) da chave dos exemplos; recomecar zera a lista antes."""
    def alterar(dados):
        anteriores = [] if recomecar else dados.get(lista, [])
        dados[lista] = (anteriores + [id_video])[-limite:]
    db.atualizar_config(CHAVE_EXEMPLOS, alterar)


def _exemplo(lista, editar_um):
    """
    O próximo vídeo que o robô pegaria para postar, editado por editar_um(arquivo, link,
    foto) → (motivo, extra), sem postar e sem gastar o vídeo. Cada chamada pega um vídeo que
    o exemplo deste editor (a `lista` da chave dos exemplos) ainda não mostrou; sem nenhum
    novo com a foto do anúncio, recomeça pelos já mostrados. Devolve (nome do produto, "",
    extra) quando deu certo, ou (None, motivo, extra).
    """
    dados = db.ler_config(CHAVE_EXEMPLOS, {}) or {}
    mostrados, sem_foto = set(dados.get(lista, [])), set(dados.get("sem_foto", []))
    algum_sem_foto = False
    for recomecar in (False, True):
        pular = sem_foto if recomecar else mostrados | sem_foto
        for id_video, arquivo, link in _videos_do_exemplo(pular):
            foto = ps.foto_do_produto({"link": link})
            if not foto:
                algum_sem_foto = True
                sem_foto.add(id_video)
                _lembrar("sem_foto", id_video, SEM_FOTO_LEMBRADOS)
                continue
            motivo, extra = editar_um(arquivo, link, foto)
            if motivo:
                return None, motivo, extra
            _lembrar(lista, id_video, EXEMPLOS_LEMBRADOS, recomecar=recomecar)
            return ps.nome_do_produto({"link": link}) or "produto do link", "", extra
        if not mostrados:
            break
    if algum_sem_foto or _videos_do_exemplo(set()):
        return None, ("nenhum dos próximos vídeos tem a foto do anúncio na API agora (os de Ver Produtos, "
                      "com vários produtos, não têm uma foto só)"), None
    return None, "nenhum vídeo com o arquivo e o link no servidor agora", None


def _produto_do_link(link):
    """O produto do link pela API de afiliado ({nome, preco, ...}); {} quando ela não diz."""
    import asyncio
    try:
        produtos, _ = asyncio.run(assistente.produtos_do_link(link))
    except Exception:
        return {}
    return produtos[0] if produtos else {}


# --- Os exemplos dos Editores 1 e 2: o vídeo completo e as versões ---
# O exemplo de cada editor entrega, de um vídeo, o vídeo completo e até 2 versões diferentes
# de verdade (pedido do Rafael de 27/10/2026, depois do que a Rafaela contou no grupo sobre as
# ferramentas que "multiplicam" um vídeo: DECISOES.md, Shopee Vídeo). O 1º é o vídeo original,
# inteiro e sem cortes, só com as edições do Editor 1 (sem legendas) ou do Editor 2 (com
# legendas), como vai ao ar; depois vêm as versões modificadas. Cada versão abre com um
# momento diferente do vídeo (o gancho), que a IA aponta com a vantagem que ele mostra, e
# segue dali; o que vinha antes do gancho vai para o fim. E cada uma tem um tamanho: a 1ª uns
# 3/4 do completo e a 2ª a mais curta (escolha do Rafael, P49: nas versões do conjunto de
# jardim, todas voltavam ao começo do vídeo depois do gancho e terminavam iguais, com o mesmo
# tamanho). Assim, em nenhum segundo dois vídeos mostram a mesma parte. As versões dos dois
# editores são remontadas (sem as partes paradas, com o ritmo; o Editor 1 no mesmo padrão do
# Editor 2, só sem legendas, pedido do Rafael de 28/10); as do Editor 2 têm os textos na tela
# (a vantagem do gancho e uma chamada diferente no fim). Não são cópias quase iguais para
# a Shopee não reconhecer o mesmo vídeo (a regra 9 pune mensagens repetitivas): versão só sai
# com um gancho longe do começo do vídeo e dos das outras, e o vídeo curto, ou com fala do
# começo ao fim, rende menos versões.
VERSOES_POR_VIDEO = 3
# O tamanho de cada vídeo entregue, em fração do completo, na ordem (o completo e as versões);
# nenhum fica com menos de MINIMO_DO_REMONTADO. O que sai é o fim da versão, nunca o meio de
# uma fala (P45).
TAMANHO_DAS_VERSOES = (1.0, 0.75, 0.5)
# O gancho tem pelo menos isto do vídeo original e não tem fala: a fala fica inteira e na
# ordem (P45). O começo de uma versão fica a pelo menos ENTRE_VERSOES do começo do vídeo (onde
# o completo começa) e das outras versões, no vídeo original, contando a volta do fim ao
# começo: mais perto, os dois mostram quase a mesma coisa o tempo todo.
GANCHO_MINIMO = 1.0
ENTRE_VERSOES = 3.0
# Pedaço que sobra menor que isto, ao dividir um trecho no começo do gancho ou no corte do fim,
# sai (emenda curta demais só soluça).
PEDACO_MINIMO = 0.2

PROMPT_DAS_VERSOES = (
    "Você vai ver um vídeo curto de um produto vendido na Shopee: {nome}.\n"
    "Vamos entregar o vídeo completo e versões diferentes dele: cada versão abre com um momento diferente e "
    "destaca uma vantagem diferente do produto. Em português do Brasil, escreva:\n"
    + _NOME_NO_PROMPT
    + "- \"vantagem\": uma vantagem do produto que o próprio vídeo mostra, para o vídeo completo, diferente das "
    f"vantagens das versões, até {MAXIMO_DA_VANTAGEM} caracteres;\n"
    + _GANCHO_NO_PROMPT.replace("começo do vídeo,", "começo do vídeo completo,")
    + _CHAMADA_NO_PROMPT.replace("o fim do vídeo,", "o fim do vídeo completo, diferente das chamadas das versões,")
    + "- \"versoes\": até 3, cada uma com \"vantagem\" (uma vantagem do produto que o vídeo mostra naquele "
    f"momento, até {MAXIMO_DA_VANTAGEM} caracteres), \"inicio\" e \"fim\" (os segundos do vídeo em que ela "
    "aparece melhor, de 1 a 4 segundos, sem ninguém falando, com pelo menos "
    f"{ENTRE_VERSOES:.0f} segundos entre o começo do vídeo e o começo de um momento, e entre o começo de um "
    "momento e o de outro) e \"chamada\" (uma frase curta para o fim do "
    f"vídeo, chamando para o produto anexado aqui embaixo, até {MAXIMO_DA_CHAMADA} caracteres, diferente em cada "
    "versão, sem mandar para fora da Shopee). Só ponha uma versão com um momento e uma vantagem que as outras "
    "não têm: se o vídeo mostra uma coisa só, uma versão só.\n"
    + _JEITO_NO_PROMPT + _REGRAS_NO_PROMPT + _COR_NO_PROMPT + _MUSICA_NO_PROMPT + _FALAS_E_LUGAR_NO_PROMPT
    + "Responda só com o JSON: {{\"nome\": \"...\", \"vantagem\": \"...\", \"gancho\": \"...\", \"chamada\": \"...\", "
    "\"cor\": \"...\", \"cor_2\": \"...\", \"musica\": \"...\", "
    "\"versoes\": [{{\"vantagem\": \"...\", "
    "\"inicio\": 0.0, \"fim\": 0.0, \"chamada\": \"...\"}}], \"falas\": [[0.0, 0.0]], "
    "\"lugares\": [\"alto_esquerda\", \"meio\"], {chave_dos_momentos}\"textos_do_video\": [], "
    "\"por_cima_do_video\": [], \"canto_ocupado\": false, \"outro_canto_ocupado\": false, \"legendas\": [], "
    "\"legenda_no_video\": false}}"
)


def textos_das_versoes(video, nome, lado=MINIATURA_A_DIREITA):
    """
    {"nome", "vantagem" e "chamada" (as do vídeo completo), "lugar", "falas", "versoes":
    [{"vantagem", "chamada", "inicio", "fim"}]} que a IA escreveu vendo o vídeo, só o que veio
    certo; {} quando ela não respondeu. A IA olha o canto do lado da miniatura (lado, P192 1).
    """
    olhado = lado_olhado(lado)
    duracao = videos.duracao(video)
    momentos = momentos_dos_textos(duracao)
    dados = _resposta_da_ia(video, prompt_das_versoes(nome, olhado, momentos))
    textos = _com_o_gancho(dados, _vantagem_e_chamada(
        dados, _nome_lugar_e_falas(dados, _duracao_dos_trechos(duracao, dados), momentos)))
    if dados and olhado != MINIATURA_A_DIREITA:
        textos["lado_olhado"] = olhado
    if dados:
        # Como no que vai ao ar (textos_da_tela): as manchetes no vidro, com a vantagem no meio (P442 1).
        textos[CHAVE_DAS_MANCHETES] = MANCHETES_NO_VIDRO
        # O exemplo mostra as legendas da fala como vai ao ar, também a da narração que a 1ª resposta não ouviu, e
        # sem a letra cantada.
        textos = _com_a_fala_certa(video, textos)
    versoes = []
    for bruta in dados.get("versoes") if isinstance(dados.get("versoes"), list) else []:
        if not isinstance(bruta, dict):
            continue
        try:
            inicio, fim = float(bruta.get("inicio")), float(bruta.get("fim"))
        except (TypeError, ValueError):
            continue
        vantagem = _texto_certo(str(bruta.get("vantagem") or ""), MAXIMO_DA_VANTAGEM)
        if vantagem and fim > inicio >= 0:
            versoes.append({"vantagem": vantagem, "inicio": inicio, "fim": fim,
                            "chamada": _texto_certo(str(bruta.get("chamada") or ""), MAXIMO_DA_CHAMADA)})
    if versoes:
        textos["versoes"] = versoes[:VERSOES_POR_VIDEO]
    return _revisar_ortografia(textos)


def planejar_versoes(trechos, ganchos, com_fala, inteira=None):
    """
    As versões do vídeo, além do completo, [{"gancho": n do gancho em ganchos, "trechos",
    "curta"}], no máximo VERSOES_POR_VIDEO - 1: cada uma abre no seu gancho ((início, fim) no
    vídeo original) e segue dali até o fim dos trechos, e o que vinha antes do gancho vai para
    o fim. A n-ésima tem até uns TAMANHO_DAS_VERSOES[n] do completo (inteira, em segundos;
    sem ela, os trechos inteiros), nunca menos que MINIMO_DO_REMONTADO ("curta" quando saiu o
    fim dela). Gancho com fala, menor que
    GANCHO_MINIMO dentro dos trechos ou que começa a menos de ENTRE_VERSOES do começo do vídeo
    ou de outra versão fica de fora; sem nenhum, [] (só o completo).
    """
    guardado = sum(b - a for a, b, _ in trechos)
    inteira = inteira or _segundos_remontados(trechos)
    # O completo começa no começo do vídeo.
    versoes, comecos = [], [0.0]
    for n, (inicio, fim) in enumerate(ganchos):
        if len(versoes) >= VERSOES_POR_VIDEO - 1:
            break
        if any(i * JANELA < fim and (i + 1) * JANELA > inicio for i in com_fala):
            continue
        if sum(max(0.0, min(b, fim) - max(a, inicio)) for a, b, _ in trechos) < GANCHO_MINIMO:
            continue
        # Onde a versão começa, em segundos do vídeo original que ficaram nos trechos; a
        # distância conta a volta do fim ao começo, porque cada versão segue até o fim e
        # recomeça do começo.
        comeco = sum(max(0.0, min(b, inicio) - a) for a, b, _ in trechos)
        if any(min(abs(comeco - outro), guardado - abs(comeco - outro)) < ENTRE_VERSOES for outro in comecos):
            continue
        depois, antes = [], []
        for a, b, v in trechos:
            if inicio <= a:
                depois.append((a, b, v))
            elif inicio >= b:
                antes.append((a, b, v))
            else:
                if b - inicio >= PEDACO_MINIMO:
                    depois.append((inicio, b, v))
                if inicio - a >= PEDACO_MINIMO:
                    antes.append((a, inicio, v))
        girada = depois + antes
        alvo = max(MINIMO_DO_REMONTADO, inteira * TAMANHO_DAS_VERSOES[len(versoes) + 1])
        encurtada = _sem_o_fim(girada, alvo, com_fala)
        curta = _segundos_remontados(encurtada) < _segundos_remontados(girada) - 0.5
        comecos.append(comeco)
        versoes.append({"gancho": n, "trechos": encurtada if curta else girada, "curta": curta})
    return versoes


def _sem_o_fim(trechos, alvo, com_fala):
    """Os trechos do começo até dar alvo segundos remontados; o corte não cai no meio de uma fala."""
    ficam, tempo = [], 0.0
    for a, b, v in trechos:
        if tempo + (b - a) / v <= alvo + 1e-6:
            ficam.append((a, b, v))
            tempo += (b - a) / v
            continue
        corte = a + (alvo - tempo) * v
        # A fala que o corte pegaria no meio fica inteira: o corte vai para o fim dela.
        while corte < b and int(corte // JANELA) in com_fala:
            corte = (int(corte // JANELA) + 1) * JANELA
        if b - corte < PEDACO_MINIMO:
            corte = b
        if corte - a >= PEDACO_MINIMO:
            ficam.append((a, corte, v))
        break
    return ficam


def arquivo_da_versao(destino, numero):
    """O arquivo do vídeo entregue (1 o completo; 2 e 3 as versões) ao lado de destino: exemplo.mp4 → exemplo_2.mp4."""
    raiz, extensao = os.path.splitext(destino)
    return f"{raiz}_{numero}{extensao}"


def _resumo_do_completo(arquivo, remontado, textos=(), vantagem="", musica=None):
    return {"arquivo": arquivo, "remontado": remontado, "curta": False, "textos": list(textos),
            "vantagem": vantagem, "gancho": None, "musica": musica[0] if musica else ""}


def _resumo_da_remontagem(trechos, original, com_fala):
    """O que a remontagem das versões muda no vídeo original (números, para a legenda)."""
    return {"cortado": original - sum(fim - inicio for inicio, fim, _ in trechos),
            "acelerados": sum(1 for *_, v in trechos if v > 1),
            "camera_lenta": sum(1 for *_, v in trechos if v < 1),
            "com_fala": _segundos_com_fala(com_fala, original)}


def _resumo_da_versao(arquivo, plano, da_ia, textos=(), musica=None):
    return {"arquivo": arquivo, "remontado": _segundos_remontados(plano["trechos"]), "curta": plano["curta"],
            "textos": list(textos), "vantagem": da_ia.get("vantagem", ""), "gancho": (da_ia["inicio"], da_ia["fim"]),
            "musica": musica[0] if musica else ""}


def _versoes_modificadas(video, foto, destino, planos, versoes_da_ia, resumo, textos_da_versao, musicas,
                         miniatura=True, cor=None, escolhas=None):
    """
    As versões modificadas (planos de planejar_versoes) em arquivo_da_versao(destino, 2, 3...):
    cada uma remontada com os trechos dela, com os letreiros de textos_da_versao(plano, da_ia)
    → (letreiros, textos), e o Editor 1 por cima (com a miniatura ou sem ela, como o original),
    com a sua música (musicas, uma por versão, None no vídeo com som); cada uma entra em
    resumo["versoes"]. Devolve (motivo, resumo): motivo "" quando todas saíram.
    """
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino))) as pasta:
        for numero, (plano, musica) in enumerate(zip(planos, musicas), 2):
            da_ia = versoes_da_ia[plano["gancho"]]
            letreiros, textos = textos_da_versao(plano, da_ia)
            letreiros = [com_pulinho(letreiro) for letreiro in letreiros]
            arquivo = arquivo_da_versao(destino, numero)
            resumo["versoes"].append(_resumo_da_versao(arquivo, plano, da_ia, textos, musica))
            corpo = os.path.join(pasta, f"remontado_{numero}.mp4")
            motivo = videos.com_cortes_e_ritmo(video, plano["trechos"], corpo, letreiros, ESPERA_MAXIMA)
            if not motivo:
                motivo = editar(corpo, foto, arquivo, musica=_caminho(musica), miniatura=miniatura, cor=cor,
                                escolhas=escolhas)
            if motivo:
                return motivo, resumo
    return "", resumo


def editar_1_e_versoes(video, foto, destino, versoes_da_ia=(), falas=None, miniatura=True, escolhas=None,
                       musica_da_ia=""):
    """
    O Editor 1 e as versões em arquivo_da_versao(destino, n): o 1º é o vídeo original, sem
    cortes, com o Editor 1; os seguintes são as versões modificadas, remontadas como as do
    Editor 2 (sem as partes paradas, com o ritmo), mas sem textos (pedido do Rafael, 28/10:
    DECISOES.md, Shopee Vídeo). versoes_da_ia = [{"vantagem", "inicio", "fim", ...}]. No vídeo sem som, o
    completo leva a música que a IA escolheu (musica_da_ia, P241 1), como o que vai ao ar.
    Devolve (motivo, resumo): motivo "" quando todos saíram; o que a remontagem muda nas
    versões fica em resumo["remontagem"].
    """
    original = videos.duracao(video)
    if not original:
        return "o vídeo não abre", {}
    com_fala, trechos = _remontagem(video, original, falas)
    planos = planejar_versoes(trechos, [(v["inicio"], v["fim"]) for v in versoes_da_ia], com_fala, original)
    musicas = musicas_de_fundo(video, 1 + len(planos), ouviu_fala=bool(falas), escolhida=musica_da_ia)
    completo = arquivo_da_versao(destino, 1)
    resumo = {"original": original, "inteiro": original, "com_fala": _segundos_com_fala(com_fala, original),
              "remontagem": _resumo_da_remontagem(trechos, original, com_fala), "miniatura": miniatura,
              "versoes": [_resumo_do_completo(completo, original, musica=musicas[0])]}
    motivo = editar(video, foto, completo, musica=_caminho(musicas[0]), miniatura=miniatura, escolhas=escolhas)
    if motivo:
        return motivo, resumo
    return _versoes_modificadas(video, foto, destino, planos, versoes_da_ia, resumo, lambda plano, da_ia: ((), []),
                                musicas[1:], miniatura, escolhas=escolhas)


def editar_2_e_versoes(video, foto, destino, nome="", vantagem="", versoes_da_ia=(), chamada="", falas=None,
                       lugar=None, miniatura=True, legendas=(), cor=None, escolhas=None, lugares=None, por_cima=(),
                       nos_momentos=None, musica_da_ia="", partes=None, vidro=False):
    """
    O Editor 2 e as versões em arquivo_da_versao(destino, n): o 1º é o vídeo original, sem
    cortes, com o Editor 2 (os textos das 3 partes, partes: os de partes_na_tela, a frase do começo, a vantagem e a
    chamada, P442 1, no vidro com vidro=True; sem elas, o nome, a vantagem e a chamada), como vai ao ar; os seguintes
    são as
    versões modificadas (planejar_versoes), cada uma remontada (sem as partes paradas, com o
    ritmo), com os seus textos (a vantagem do gancho, o nome e a chamada da versão, nessa ordem)
    e com o Editor 1 por cima. versoes_da_ia = [{"vantagem", "chamada", "inicio", "fim"}]. Com a cor
    do produto (RGB, P159 2), a caixa do nome e da vantagem e a moldura da miniatura vão nela, como
    no vídeo que vai ao ar. Os textos ficam sempre no mesmo lugar (P220 1): no completo, o que, na hora dele,
    cobriria o que o criador pôs por cima (por_cima), o produto ou um rosto (nos_momentos; sem eles, lugares)
    não aparece, como no que vai ao ar; nas versões remontadas, o tempo muda, e só conta a lista do vídeo todo
    (lugares). No vídeo sem som, o completo leva a música que a IA escolheu (musica_da_ia, P241 1), como o que vai
    ao ar. Devolve (motivo, resumo): motivo "" quando todos saíram; o que a remontagem muda nas versões fica
    em resumo["remontagem"].
    """
    original = videos.duracao(video)
    if not original:
        return "o vídeo não abre", {}
    com_fala, trechos = _remontagem(video, original, falas)
    lugar = _lugar(lugar)
    caixa = caixa_dos_textos(cor)
    planos = planejar_versoes(trechos, [(v["inicio"], v["fim"]) for v in versoes_da_ia], com_fala, original)
    musicas = musicas_de_fundo(video, 1 + len(planos), ouviu_fala=bool(falas or legendas), escolhida=musica_da_ia)
    completo = arquivo_da_versao(destino, 1)
    comeco, meio, fim = partes or (nome, vantagem, chamada)
    motivo, do_completo = _editor_2_no_original(video, foto, completo, original, comeco, meio, fim, lugar,
                                                musica=_caminho(musicas[0]), miniatura=miniatura, legendas=legendas,
                                                cor=cor, escolhas=escolhas, lugares=lugares, por_cima=por_cima,
                                                nos_momentos=nos_momentos, vidro=vidro)
    resumo = {"original": original, "inteiro": original, "lugar": lugar, "miniatura": miniatura,
              "com_fala": _segundos_com_fala(com_fala, original),
              "remontagem": _resumo_da_remontagem(trechos, original, com_fala),
              "versoes": [_resumo_do_completo(completo, original, do_completo["textos"], vantagem, musicas[0])]}
    if do_completo.get("nao_entraram"):
        resumo["nao_entraram"] = do_completo["nao_entraram"]
    if motivo:
        return motivo, resumo
    certas = escolhas_certas(escolhas)
    lado, desce = certas["miniatura"], (certas.get(MINIATURA_ABAIXO) or [0])[0]
    return _versoes_modificadas(video, foto, destino, planos, versoes_da_ia, resumo, lambda plano, da_ia: _letreiros(
        [(da_ia.get("vantagem", ""), caixa), (nome, caixa), (da_ia.get("chamada", ""), FUNDO_DA_CHAMADA)],
        lugar, _segundos_remontados(plano["trechos"]), lado, lugares, desce=desce), musicas[1:], miniatura, cor, escolhas)


def _exemplo_das_versoes(destino, lista, editar_versoes, escolhas=None):
    """
    O exemplo de um editor de versões: o próximo vídeo que o robô pegaria, com os textos que
    a IA escreveu vendo o vídeo e o produto da API, editado por editar_versoes(arquivo, foto,
    textos, produto, escolhas) → (motivo, resumo), com as escolhas do painel (P192 1) e o canto da
    miniatura deste vídeo (o outro canto de cima, quando o do painel tem coisa do criador e o outro
    está livre: canto_da_miniatura, P213 1), como vai ao ar.
    """
    escolhas = escolhas_certas(escolhas)
    lado = escolhas["miniatura"]

    def editar_um(arquivo, link, foto):
        produto = _produto_do_link(link)
        textos = textos_das_versoes(arquivo, produto["nome"], lado) if produto.get("nome") else {}
        canto = canto_da_miniatura(arquivo, textos, lado)
        deste = dict(escolhas, miniatura=canto)
        if textos and canto != SEM_MINIATURA and not miniatura_no_video(textos, canto):
            deste = escolhas_certas(dict(deste, **{MINIATURA_ABAIXO: miniatura_abaixo(arquivo, textos, canto, produto.get("nome", ""))}))
        motivo, resumo = editar_versoes(arquivo, foto, textos, produto, deste)
        resumo["lugar_da_ia"] = "lugar" in textos or "lugares" in textos
        resumo["texto_no_video"] = bool(textos.get("texto_no_video"))
        resumo["miniatura"] = largura_nas_escolhas(textos, deste)
        resumo["lado"] = canto
        resumo["lado_do_painel"] = lado
        resumo["textos_da_ia"] = bool(textos.get("nome") or textos.get("vantagem") or textos.get("chamada"))
        resumo["versoes_da_ia"] = len(textos.get("versoes", []))
        return motivo, resumo

    return _exemplo(lista, editar_um)


def exemplo_editor_1(destino):
    """
    O exemplo do Editor 1 (sem legendas): o completo e as versões em arquivo_da_versao(destino,
    n) (a lista em resumo["versoes"]). Tem a lista própria dos já mostrados. Devolve (nome do
    produto, "", resumo) quando deu certo, ou (None, motivo, resumo ou None).
    """
    return _exemplo_das_versoes(destino, "ids", lambda arquivo, foto, textos, produto, escolhas: editar_1_e_versoes(
        arquivo, foto, destino, textos.get("versoes", []), textos.get("falas"),
        largura_nas_escolhas(textos, escolhas), escolhas, textos.get("musica", "")), escolhas_do_painel())


def exemplo_editor_2(destino):
    """
    O exemplo do Editor 2 (com legendas), como o do Editor 1, com os textos na tela e, no vídeo
    completo, as legendas da fala, como vai ao ar (P118): no completo, a frase do começo, a vantagem e a chamada
    (partes_na_tela, P442 1, as duas primeiras no vidro); nas versões, a vantagem do momento, o nome e a chamada da
    versão.
    """
    return _exemplo_das_versoes(destino, "ids_2", lambda arquivo, foto, textos, produto, escolhas: editar_2_e_versoes(
        arquivo, foto, destino, textos.get("nome", ""), textos.get("vantagem", ""), textos.get("versoes", []),
        textos.get("chamada", ""), textos.get("falas"), lugar_dos_textos(textos),
        largura_nas_escolhas(textos, escolhas),
        legendas_no_tempo(arquivo, legendas_da_fala(textos)[0])[0] if escolhas["legenda"] else [],
        cor=cor_do_produto(textos.get("cor")), escolhas=escolhas,
        lugares=lugares_dos_textos(textos, escolhas["miniatura"]), por_cima=textos.get("por_cima", ()),
        nos_momentos=_momentos_conferidos(arquivo, textos, escolhas["miniatura"], produto),
        musica_da_ia=textos.get("musica", ""), partes=partes_na_tela(textos), vidro=manchetes_no_vidro(textos)),
        escolhas_do_painel())


def _abertura_do_exemplo(capa, no_video):
    """
    A abertura do vídeo (MP4, bytes) com a passagem da capa da grade para a do vídeo aberto (P175 1),
    para o exemplo do painel; None quando ela não sai (o exemplo vai só com as fotos).
    """
    with tempfile.TemporaryDirectory() as pasta:
        destino = os.path.join(pasta, "abertura.mp4")
        if videos.abertura_com_passagem(capa, no_video, destino, SEGUNDOS_DA_FOTO, PASSAGEM_DA_CAPA):
            return None
        with open(destino, "rb") as arquivo:
            return arquivo.read()


def exemplo_capa():
    """
    O exemplo da capa com chamada (P76), com o próximo vídeo que o robô pegaria: a frase curta
    que a IA escreve vendo o vídeo (P106; sem ela, a vantagem), na capa. Tem a lista própria dos
    já mostrados. Devolve (nome do produto, "", {"capa", "grade", "video", "abertura", "chamada"})
    quando deu certo (as imagens em PNG: a capa inteira do 1º quadro, o pedaço que a grade do
    perfil mostra e o que o app mostra do vídeo aberto no resto da abertura, P129; e a abertura em
    MP4, com a passagem de uma capa para a outra, P175 1), ou (None, motivo, None).
    """
    def editar_um(arquivo, link, foto):
        produto = _produto_do_link(link)
        textos = textos_da_tela(arquivo, produto["nome"]) if produto.get("nome") else {}
        frase = sem_a_cor_de_fora(frase_da_capa(textos), foto)
        if not frase:
            return "a IA não escreveu a frase da capa, o nome nem a vantagem do produto deste vídeo", None
        # A foto do anúncio inteira (P181 2) e a cor da capa, como no vídeo que vai ao ar (P159 2 e P465 1).
        cor, segunda = cores_da_capa(textos, foto)
        capa = capa_com_chamada(foto, frase, cor=cor, segunda=segunda)
        if not capa:
            return "a capa com a chamada não saiu", None
        exemplo = {"capa": capa, "grade": recorte_da_grade(capa), "chamada": frase}
        no_video = capa_com_chamada(foto, frase, no_video=True, cor=cor, segunda=segunda)
        if no_video:
            exemplo["video"] = recorte_do_video_aberto(no_video)
            abertura = _abertura_do_exemplo(capa, no_video)
            if abertura:
                exemplo["abertura"] = abertura
        return "", exemplo

    return _exemplo("ids_capa", editar_um)


# --- As amostras dos textos: a frase do começo da 1ª resposta e a da pergunta só dela, nos mesmos vídeos ---

AMOSTRAS_DOS_TEXTOS = 6


def fazer_as_amostras_dos_textos():
    """
    No servidor: os textos que a IA escreve para os próximos vídeos da fonte do robô, metade deles na fórmula da P390 1,
    com cada opção da frase do começo e o porquê das que não servem, e, nos vídeos sem fala, a fala da narração
    (narracao_shopee_video.roteiro_do_tamanho) e os textos curtos dos estilos (estilos_da_edicao.textos_dos_momentos), num caso do
    Claude (casos_robo), com uma folha de quadros de cada vídeo.
    Nada é postado nem mandado a ninguém, e o log só tem números.
    """
    import json
    import subprocess
    import time

    import casos_robo
    import estilos_da_edicao
    import narracao_shopee_video as narracao
    pasta = casos_robo.guardar(None, "textos", "amostra", "os textos da tela, para o Claude ver")
    if not pasta:
        print("O caso não abriu")
        return 1
    feitas = []
    for _id, arquivo, link, _legenda in narracao._candidatos():
        if len(feitas) >= AMOSTRAS_DOS_TEXTOS:
            break
        if not arquivo or not link or not os.path.exists(arquivo) or not arquivo.lower().endswith(".mp4"):
            continue
        produto = narracao._produto(link)
        if not produto:
            continue
        nome, duracao, formula = produto[0], videos.duracao(arquivo), len(feitas) % 2 == 0
        dados = _resposta_da_ia(arquivo, prompt_dos_textos(nome, momentos=momentos_dos_textos(duracao), formula=formula))
        generico, comeco = str(dados.get("nome") or ""), time.monotonic()
        opcoes = opcoes_da_frase_do_comeco(generico or nome, dados, formula, arquivo)
        marcas = marcas_do_produto(dados.get("marcas"))
        feitas.append({
            "produto": nome, "formula": formula, "segundos": round(time.monotonic() - comeco, 1),
            **{chave: str(dados.get(chave) or "") for chave in ("mostra", "dor", *MAXIMOS_DOS_TEXTOS) if chave != "capa"},
            "capa": _com_a_frase_da_capa(dados.get("capa"), {"nome": generico}, marcas, nome).get("capa", ""), "capas": dados.get("capa"),
            "cenas": cena_da_frase.da_resposta(dados),
            "opcoes": [[opcao, por_que_a_frase_do_comeco_nao_serve(opcao, f"{nome} {generico}", formula, marcas)]
                       for opcao in opcoes]})
        do_criador = texto_do_criador.achar(arquivo)
        feitas[-1]["leitor"] = {"conta": getattr(do_criador, "conta", "sem o leitor"), "achados": do_criador}
        if narracao.DURACAO_MINIMA <= duracao <= narracao.DURACAO_MAXIMA and narracao.sem_fala(arquivo):
            comeco = time.monotonic()
            escrita = []
            fala = narracao.roteiro_do_tamanho(arquivo, nome, duracao, narracao.palavras_que_cabem(duracao), escrita)
            feitas[-1]["voz"] = {"fala": fala, "escrita": escrita, "duracao": round(duracao, 1), "segundos": round(time.monotonic() - comeco, 1),
                                 "comercial": [frase for frase, _porque in narracao.frases_que_nao_servem(fala, nome)]}
            # Os textos curtos dos dois estilos, com o que a IA viu em cada momento e o porquê de cada um que não vai para a tela.
            feitas[-1]["estilos"] = {}
            for estilo in (estilos_da_edicao.DINAMICO, estilos_da_edicao.ZOEIRA):
                diario, comeco = [], time.monotonic()
                finais = estilos_da_edicao.textos_dos_momentos(
                    arquivo, estilo, nome, duracao, next((o for o, porque in feitas[-1]["opcoes"] if not porque), ""), True,
                    marcas or (), estilos_da_edicao.emojis_do_produto(nome), diario)
                feitas[-1]["estilos"][estilo] = {"momentos": diario, "segundos": round(time.monotonic() - comeco, 1),
                                                 "na_tela": [[texto["inicio"], texto["texto"]] for texto in finais or []]}
        videos.folha_de_quadros(arquivo, os.path.join(pasta, f"textos_{len(feitas)}.jpg"))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "2", "-i", arquivo, "-vf",
                        f"{videos.FILTRO_720P},setsar=1", "-frames:v", "1",
                        os.path.join(pasta, f"quadro_{len(feitas)}.jpg")], timeout=60)
    with open(os.path.join(pasta, "textos.json"), "w", encoding="utf-8") as saida:
        json.dump(feitas, saida, ensure_ascii=False, indent=1)
    vieram = [amostra for amostra in feitas if amostra["nome"]]
    longas = sum(len(amostra[chave]) > maximo for amostra in vieram for chave, maximo in MAXIMOS_DOS_TEXTOS.items())
    print(f"Textos: {len(vieram)} de {len(feitas)} vídeo(s) com a resposta da IA, {longas} acima do tamanho")
    opcoes = [porque for amostra in feitas for _opcao, porque in amostra["opcoes"]]
    recusadas = {porque: opcoes.count(porque) for porque in opcoes if porque}
    print(f"Frase do começo: {sum(any(not p for _o, p in a['opcoes']) for a in feitas)} de {len(feitas)} com uma opção que "
          f"serve; {len(opcoes)} opções, recusadas: {recusadas or 'nenhuma'}; "
          f"{max((a['segundos'] for a in feitas), default=0)} s a mais demorada")
    for amostra in feitas:
        print(f"Leitor do texto do criador: {len(amostra['leitor']['achados'] or [])} achado(s); {amostra['leitor']['conta']}")
    vozes = [amostra["voz"] for amostra in feitas if "voz" in amostra]
    print(f"Fala da narração: {sum(bool(voz['fala']) for voz in vozes)} de {len(vozes)} vídeo(s) sem fala; "
          f"{sum(len(voz['comercial']) for voz in vozes)} frase(s) com tom de comercial")
    for amostra in feitas:
        for estilo, dito in amostra.get("estilos", {}).items():
            da_versao = [porque for *_resto, porque in dito["momentos"]
                         if not porque.startswith((estilos_da_edicao.OUTRA_VERSAO, estilos_da_edicao.NA_CONFERENCIA))]
            print(f"Textos curtos, {estilo}: {da_versao.count('')} em {len(da_versao)} momento(s), {dito['segundos']} s; fora: "
                  f"{', '.join(sorted(filter(None, da_versao))) or 'nenhum'}")
    return 0 if feitas else 1


# As frases da prova da revisão (prova_da_revisao): as que ninguém entende e, em volta delas, gíria, piada e frase curta, que
# têm de ficar. Rodar antes e depois de mudar o PROMPT_DA_REVISAO.
FRASES_DA_PROVA = (
    ({"Fechando o teste com cheiro", "Garanta o seu brinquedo anti"},
     ("Vai dar dó de dar", "Brilho que cega a inimiga", "Tirando o primeiro tesouro", "Seguindo com o rosa", "Agora quero um pra mim",
      "Testando todas juntas", "Toque no produto aqui embaixo", "Pus na mesa para descansar")),
    ({"Cores intensas com acabamento", "Deixa o pé muito"},
     ("Textura que gruda na alma", "Amei a flexibilidade dele", "O pé agradece", "Olha o tamanho disso", "Nem parece que é de plástico",
      "Deformei tudo com as mãos", "Clique no carrinho e leve o seu", "Cabe na bolsa")))


def prova_da_revisao():
    """No log, o que a revisão dos textos achou de cada frase fixa da prova: as sem sentido que passaram e as boas que ela tirou."""
    certas = total = 0
    for sem_sentido, boas in FRASES_DA_PROVA:
        frases = [*boas[:3], *sorted(sem_sentido), *boas[3:]]
        ditas = {frases[i] for i in revisar_lugares([({"texto": frase}, "texto", 60) for frase in frases])}
        certas += len(ditas & sem_sentido)
        total += len(sem_sentido)
        print(f"Passaram: {', '.join(sorted(sem_sentido - ditas)) or 'nenhuma'}; tiradas por engano: "
              f"{', '.join(sorted(ditas - sem_sentido)) or 'nenhuma'}")
    print(f"Amostra da revisão: {certas} de {total} sem sentido achadas")
    return 0


# As frases do começo da prova de quem lê (prova_de_quem_le), com o que ele não pode deixar passar: a que só entende quem já viu o vídeo.
# A da raquete foi a 1ª da ordem dele em 31/12/2026, num vídeo do grupo dos amigos. Rodar antes e depois de mudar o PROMPT_DE_QUEM_LE.
FRASES_DE_QUEM_LE = (
    ("Raquete elétrica", "Uma raquete elétrica contra mosquitos, com a luz que mostra que está ligada e a base que sai.",
     ("Mosquito à noite de novo, e agora?", "Quem tem bebê não dorme com mosquito", "Espera aí... raquete que tira a base?",
      "Antes de comprar raquete, olha o suporte", "O pernilongo acaba com o meu sono", "Zumbido no ouvido de madrugada, de novo"),
     {"Espera aí... raquete que tira a base?"}),
    ("Tela para galinheiro", "Um rolo de tela, uma mulher com o rolo na mão e a tela já cercando as galinhas no sítio.",
     ("Suas galinhas vivem fugindo? Olha isso", "Quem cria galinha vai entender isso", "Chega de correr atrás de galinha",
      "Olha como ficou o cercado das galinhas", "Espera, a ponta do rolo dobra?"), {"Espera, a ponta do rolo dobra?"}),
    ("Tênis", "Um tênis de tecido leve, a sola que dobra na mão e alguém andando com ele.",
     ("Você esqueceu que o dia tem dez horas", "O pé agradece no fim do dia", "Já sei com que tênis eu vou", "Olha como ele dobra fácil",
      "Quem trabalha em pé vai entender"), {"Você esqueceu que o dia tem dez horas"}))


def prova_de_quem_le():
    """No log, a ordem de quem lê as frases fixas da prova: quantas ficam, a que vem na frente e as que só entende quem viu o vídeo."""
    passaram = total = 0
    for nome, mostra, frases, confusas in FRASES_DE_QUEM_LE:
        ordem = _lidas_de_novo(list(frases), nome, mostra)
        ficaram = [frase for frase in ordem if frase in confusas]
        passaram, total = passaram + len(ficaram), total + len(confusas)
        print(f"Quem lê ({nome}): {len(ordem)} de {len(frases)} ficam; na frente: {ordem[0]}; confusas que passaram: "
              f"{', '.join(ficaram) or 'nenhuma'}")
    print(f"Amostra de quem lê: {total - passaram} de {total} confusas fora")
    return 0


def main(argumentos):
    import logging
    if argumentos[:1] == ["textos-amostras"]:
        logging.disable(logging.CRITICAL)
        import narracao_shopee_video
        qual, _, quantas = "".join(argumentos[1:2]).partition(":")
        provas = {"revisao": prova_da_revisao, "leitura": prova_de_quem_le, "voz": lambda: narracao_shopee_video.amostras_da_fala(quantas)}
        return provas.get(qual, fazer_as_amostras_dos_textos)()
    print(__doc__)
    return 2


if __name__ == "__main__":
    # Os outros módulos importam este pelo nome: as amostras rodam nele, e não numa 2ª cópia.
    import edicao_video
    sys.exit(edicao_video.main(sys.argv[1:]))
