#!/usr/bin/env python3
"""
Robô automático da Shopee Vídeo: no celular guardado do Rafael (celular_robo.py), prepara
rascunhos sozinho e posta os que o Rafael aprova no bot (Shopee Vídeo 🎬 → Rascunhos do
Robô 📝, no painel_shopee_video.py). Usa os passos e as conferências do explorar
(postador_shopee_video.py): a IA confere o produto do link com o vídeo; no link de produto,
a busca pela foto do app acha o mesmo item em outras lojas para os espaços livres, até 6
produtos (P59); cada produto é achado no topo de Minhas Curtidas (pelo nome parecido ou,
por último, pela foto conferida pela IA), ganha o nome da IA no cartão do vídeo (P265 1) e
a tela final é conferida antes de salvar e de postar. No fim de cada rascunho, salvo ou não,
descurte os produtos que curtiu para ele.

O painel (bot_mestre) chama uma rodada a cada 15 min, num processo à parte: o robô passa
minutos tocando no celular, e a IA dele não pode dividir a conexão com a do bot.

    python3 robo_shopee_video.py --rodada
    python3 robo_shopee_video.py --treino      # o treino na hora (botão Testar Caminho 🧭)
    python3 robo_shopee_video.py --preparar    # um rascunho na hora (botão Preparar 1 Agora ⚡)
    python3 robo_shopee_video.py --preparar --de aleatorio|fonte|ia   # com a origem escolhida (P243)
    python3 robo_shopee_video.py --saude       # a Saúde do Vídeo na hora (botão Gerar Apelação ⚖️)
    python3 robo_shopee_video.py --saude-no-curso   # a Saúde do dia, com o robô pausado pelo curso (P348 2)
    python3 robo_shopee_video.py --postar ID   # o aprovado na hora (botão Postar Agora 🚀, P138)
    python3 robo_shopee_video.py --fazer       # o pedido do Fazer Agora ⏩ que espera (P162 1)
    python3 robo_shopee_video.py --print-do-rascunho [AAAA-MM-DDTHH:MM]   # o print do rascunho mais novo no privado

Cada rodada faz no máximo uma coisa, nesta ordem, sem hora marcada: cada uma sai na 1ª rodada em
que pode (P161 1):
0. às 4h, a 1ª coisa do dia, descurte tudo em Meus favoritos (Criadores & Afiliados), uma vez por
   dia (P25): enquanto ela não acaba, a hora é só dela; acabada, fica livre. A que não termina na
   hora volta no mesmo dia, na 1ª rodada livre (P137);
1. o treino da semana, na primeira rodada de segunda-feira: percorre o caminho até a tela
   final sem salvar nem postar e confere cada tela com o mapa (os CAMINHOs abaixo);
2. apaga no app um rascunho que o Rafael recusou;
3. posta um rascunho aprovado cuja hora chegou: os aprovados saem um de cada vez, com um
   intervalo sorteado entre eles, sempre dentro do Horário do Robô;
4. faz no Google Flow o vídeo de IA do dia (P232 1: 1 por dia, no Omni 1.2 Flash, com o produto que
   paga mais por venda entre os produtos em alta da API de afiliado, P234 1), quando o plano do dia
   ainda tem um horário por vir: ele vira o rascunho desse horário; os do Preparar 1 Agora ⚡ → De IA ✨
   contam junto, até VIDEOS_DE_IA_POR_DIA no dia (P243);
5. prepara um rascunho novo quando um horário do plano do dia passou: cada dia sorteia
   quantos (a faixa Rascunhos por Dia) e espalha os horários pelo Horário do Robô;
6. responde os comentários novos dos vídeos do Rafael, 3 vezes por dia, das 8h às 22h, com pelo
   menos 3 h entre uma leitura e outra (P70 e P161 1; Notificações → Lives, Vídeos e ...; o texto
   é da IA e cada resposta é conferida embaixo do comentário);
7. comenta num post antigo dele, 1 vez por dia (ou o número do dia da faixa do painel,
   espalhado), das 8h às 22h (P148 2 e P266);
8. manda uma mensagem numa live de outro criador (Live e Vídeo → Lives), pela faixa do
   painel, espalhadas pelo Horário do Robô (P266; sem a faixa, as lives ficam de fora);
9. curte um vídeo de outro criador no feed Live e Vídeo → Para você e, quando a IA tem algo
   específico a dizer, comenta nele: até 5 por dia (ou, pela faixa do painel, o número do dia de
   comentários), um por rodada, espalhados pelo Horário do Robô; o que falha tenta de novo na
   rodada seguinte (P151 1, P152 e P266; interacoes_shopee_video.py).
Pausado (Pausar Postagem ⏸️), fora do Horário do Robô, com a tela do celular aberta no
privado do Rafael ou com o explorar tocando nele, não toca em nada. Celular desconectado:
tenta reconectar sozinho (celular_robo.reconectar_sozinho); sem conseguir, pausa a
Postagem e avisa, e o modo assistente volta a mandar as postagens no privado até o
Rafael tocar em Retomar Postagem ▶️. Antes de escolher o que fazer, a rodada confere a tela
do celular pelo adb (conferir_a_tela, P203 1): apagada no carregador, o robô a acende como o
botão de ligar, sem desbloquear nada; apagada fora do carregador, que não acende ou com a tela
de bloqueio na frente, a rodada para sem tocar no app e sem gastar a vez de nada, e o Rafael
recebe um aviso só. Na Verificação da Shopee para na hora e manda o link da tela do celular
no privado. Com a conta de Shopee Vídeo suspensa pela Shopee (o
aviso fica nas Notificações do app), não prepara, não posta e não treina até o fim da
suspensão (o Postar vídeo fica fechado), e o modo assistente espera junto; o resto segue
no horário de sempre, e com o celular fora da tomada só pula. No fim, os dois voltam
sozinhos (painel_shopee_video), e o treino da segunda que caiu na suspensão roda primeiro.

Nunca toca em Postar sem o Aprovar do Rafael no bot, nem nos botões de comprar. Depois de
postar, curte o próprio vídeo, comenta nele e curte o comentário (P148 2); o que não sai (e o
link do post que não saiu, buscar_o_link_de_novo) volta nas rodadas seguintes. No log, só
estados e números: nada de nome de produto, título ou link.
Decisão do Rafael: DECISOES.md, Shopee Vídeo.
"""
import asyncio
import contextvars
import functools
import hashlib
import html
import io
import itertools
import json
import logging
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from xml.etree import ElementTree as ET

import android_virtual as av
import apelacoes_shopee_video as apelacoes
import api_shopee
import assistente_shopee_video as assistente
import avisar_rafael
import caderno_da_edicao
import casos_robo
import celular_robo
import cliques_do_site
import cursos_robo
import db
import defeitos_da_origem
import destaques_shopee_video as destaques
import edicao_claude
import edicao_video
import encurta_video
import epocas
import etiquetas_dos_links
import espera_do_claude
import fala_cortada
import flow_shopee_video as flow
import interacoes_shopee_video as interacoes
import irmaos_dos_campeoes
import narracao_shopee_video as narracao
import nitidez_do_video
import ofertas_exclusivas
import pack_de_videos
import pedidos_do_canal
import postador_shopee_video as ps
import precos_vistos
import registro_processos
import replicas
import separacao_shopee_video as separacao
import tendencia_shopee_video as tendencia
import vendas
import videos
import videos_dos_campeoes
import visualizacoes_shopee_video as visualizacoes
import vitrine_shopee_video as vv
from api_shopee import eh_video, link_para_converter
from fuso import fuso_horario
from legendas import nome_da_legenda, prova_do_produto

logger = logging.getLogger("RoboShopeeVideo")

CHAVE_CONFIG = "shopee_video"  # a mesma chave do painel_shopee_video
# Começa pausado: o Rafael retoma no painel. Rascunhos por dia em faixa (sorteada a cada
# dia) e o Horário do Robô, em horas de Brasília.
# robo_produtos_a_mais: os espaços livres com o mesmo item de outras lojas (P59), ligados
# até o Rafael desligar no painel ou uma punição por produto parar (P73).
# robo_video_ia: o vídeo de IA do dia no Google Flow, que vira um dos rascunhos do dia (P232 1), ligado até o
# Rafael desligar no painel (Vídeo de IA ✨).
PADRAO = {"robo_pausado": True, "robo_limite_min": 1, "robo_limite_max": 2,
          "robo_inicio": ps.HORARIO_DAS_RODADAS[0], "robo_fim": ps.HORARIO_DAS_RODADAS[1],
          "robo_produtos_a_mais": True, "robo_video_ia": True, "robo_aprovacao": True}
MAXIMO_POR_DIA = 20
CHAVE_DIA = "shopee_video_robo_dia"
# Rascunho do plano que não deu certo volta nas rodadas seguintes: até estas vezes a mais
# com o mesmo vídeo e, se não der, com outro, até VIDEOS_POR_HORARIO vídeos no horário.
# Depois disso o robô espera o próximo horário do plano. Decisão do Rafael: DECISOES.md,
# Shopee Vídeo.
TENTATIVAS_A_MAIS = 2
VIDEOS_POR_HORARIO = 3
# A IA que volta sem o título ganha mais uma chance, depois desta pausa (segundos).
TENTATIVAS_DO_TITULO = 2
# O Google bloqueia pelo conteúdo do vídeo (24/10/2026, PROHIBITED_CONTENT nas duas
# tentativas): esses códigos se repetem para o mesmo vídeo, então ele fica de lado na hora.
BLOQUEIOS_DO_CONTEUDO = ps.api_gemini.BLOQUEIOS_DO_CONTEUDO
ESPERA_DO_TITULO = 45
# Em 10/11, o título de um rascunho levou 15 min (das 06:59 às 07:14), e a rodada passou do
# limite dela sem dizer onde o tempo foi. Os textos da IA que passam deste tempo (segundos) vão ao
# registro com o tempo de cada parte (api_gemini.TEMPOS_DA_IA: o envio do vídeo, o processamento
# no Google, as respostas dos modelos) e o que ficou fora da IA (a pausa entre as tentativas).
LENTIDAO_DA_IA = 120
# Vídeo de produto sem oferta de afiliado (não paga comissão) fica de lado antes de tocar
# no celular; numa rodada, até estes. Decisão do Rafael: DECISOES.md, Shopee Vídeo.
VIDEOS_SEM_OFERTA_POR_RODADA = 5
SEM_OFERTA = "o link não diz o produto do vídeo (produto sem oferta de afiliado)"
# O produto que foi ao ar há menos de DIAS_ENTRE_O_MESMO_PRODUTO dias, ou que vai (o rascunho esperando a aprovação
# e o aprovado), ainda não volta: o vídeo dele fica de lado antes do rascunho e o robô passa ao próximo da fonte
# (produtos_ja_postados). Passados os dias, o produto volta em outro vídeo, quantas vezes for, tenha vendido ou não;
# o mesmo vídeo, nunca (MESMO_VIDEO). Escolha do Rafael (26/11/2026, P307, no lugar da P166 1): DECISOES.md,
# Shopee Vídeo.
DIAS_ENTRE_O_MESMO_PRODUTO = 7
# O produto do vídeo de IA, nos avisos: sem post e sem vídeo de IA nesses dias (P307 e P312 1).
SEM_POST_NEM_VIDEO_DE_IA = f"sem post nem vídeo de IA nos últimos {DIAS_ENTRE_O_MESMO_PRODUTO} dias"
PRODUTO_JA_POSTADO = "o produto deste vídeo já foi postado há menos de 7 dias (pelo robô ou pelo assistente)"
# O produto campeão volta antes (resposta do Rafael, 28/11/2026, P323 1, a ideia 7 do curso): o que vendeu pelo menos
# VENDAS_DO_CAMPEAO unidade pelos vídeos dele nos últimos dias (o relatório de afiliado, como no fixar pelas vendas
# da P317 1) volta já no dia seguinte ao último vídeo dele, sempre em outro vídeo (MESMO_VIDEO), até
# VIDEOS_DO_CAMPEAO vídeos nos últimos DIAS_ENTRE_O_MESMO_PRODUTO dias (os posts do robô e os Postei ✅ do
# assistente); o rascunho esperando a aprovação e o aprovado continuam segurando o produto. Vale nos vídeos da fonte,
# no robô e no assistente (produtos_que_nao_voltam); o vídeo de IA continua com os 7 dias (produtos_ja_postados).
# DECISOES.md, Shopee Vídeo.
VENDAS_DO_CAMPEAO = 1
# O campeão conta como se pagasse BONUS_DO_CAMPEAO vezes mais na escolha, sem somar com os outros bônus: 2 produtos deram
# 70% da comissão em 90 dias. Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Shopee Vídeo.
BONUS_DO_CAMPEAO = 1.5
VIDEOS_DO_CAMPEAO = 3
PROCESSO_DO_CAMPEAO = "produto do vídeo: campeão de volta"
# O vídeo que o robô ou o modo assistente já usou (o mesmo vídeo noutro arquivo também, pela assinatura da imagem:
# videos.assinatura_do_video) fica de lado, e vai o próximo da fonte (video_ja_usado; P307).
MESMO_VIDEO = "o mesmo vídeo já foi usado (pelo robô ou pelo assistente), também noutro arquivo"
# O vídeo que, com a capa da edição, não cabe no tempo que a Shopee Vídeo aceita (videos.TEMPO_NA_SHOPEE_VIDEO): o app
# corta o que passa de 1 minuto (22/12/2026). DECISOES.md, Shopee Vídeo.
FORA_DO_TEMPO = "fora do tempo da Shopee Vídeo (de 3 segundos a 1 minuto)"
# O que já vem da origem com dois defeitos ou mais (defeitos_da_origem), como no modo assistente (pedido do Rafael de 27/12/2026, 22h36).
COM_DEFEITOS = "o vídeo já vem cheio de defeitos"
# Onde estava o produto do vídeo que ficou de lado por já ter sido postado: o registro diz só o
# rótulo fixo e quem deixou de lado, para o checkup conferir que o produto foi ou vai mesmo ao ar
# (anotar_onde_ja_foi; P166 1, P167 1 e P307).
PROCESSO_DO_JA_POSTADO = "produto do vídeo: já postado, onde estava"
ONDE_JA_FOI = {"rascunho": "rascunho do robô esperando a aprovação", "aprovado": "aprovado no robô",
               "postado": "postado pelo robô"}
POSTEI_NO_ASSISTENTE, EM_NENHUM = "marcado com Postei ✅ no assistente", "em nenhum"
# O produto fora de vez dos vídeos (replicas.fora: o que um comprador disse que é falsificado, interacoes.diz_que_e_falso, e o que parece
# réplica) e o do vídeo punido como Contrafeito, sem o recurso aceito: nenhum volta, nem o campeão. Decisão do Claude (26/12/2026,
# P449 1): DECISOES.md, Shopee Vídeo.
DITO_FALSO, CONTRAFEITO = "dito falsificado", "contrafeito"
# Produtos do Ver Produtos que o robô confere num vídeo (cada um custa 2 conferências da IA).
MAXIMO_PRODUTOS_DO_VIDEO = 6
# O mesmo produto de outra loja (P33): as buscas da API pelo nome trazem até estes cada,
# entram só os de nome parecido (PARECIDO_NA_BUSCA% das palavras do nome do link), e a IA
# confere com o vídeo até CANDIDATOS_NA_IA deles (cada um custa até 2 conferências).
# A busca usa as primeiras PALAVRAS_DA_BUSCA palavras do nome: o nome inteiro traz pouco.
# "Paga mais" é o que o Rafael recebe numa venda, o preço vezes a comissão (P58).
OFERTAS_NA_BUSCA = 20
PARECIDO_NA_BUSCA = 60
CANDIDATOS_NA_IA = 2
PALAVRAS_DA_BUSCA = 6
# A faixa do mais barato (P284 1): entre o produto do link e o mesmo item de outras lojas (o
# que a IA confirma pela foto), só entra a loja que cobra no máximo MAIS_CARO_QUE_O_MAIS_BARATO%
# a mais que a mais barata, e entre elas vai a que paga mais por venda: quem compra pega a
# barata, e a loja bem mais cara paga mais por venda, mas não vende. Vale na troca do link de
# produto (P33), na do Ver Produtos (P57), nos produtos a mais (P59) e nos links a mais do modo
# assistente (P283 1). A troca busca pelo nome por maior comissão e por mais vendidos (onde
# costuma estar a mais barata), e a IA confere de uma vez até CANDIDATOS_DA_FAIXA, com os até
# MAIS_BARATOS_NA_IA mais baratos que o do link entre eles: são eles que dão o começo da faixa.
MAIS_CARO_QUE_O_MAIS_BARATO = 25
ORDENS_DA_TROCA = (5, 2)
CANDIDATOS_DA_FAIXA = 8
MAIS_BARATOS_NA_IA = 3
# Nos mesmos quatro lugares, só entra o anúncio com nota NOTA_DO_ANUNCIO ou mais e VENDIDOS_DO_ANUNCIO vendidos ou
# mais: o anúncio sem histórico pode ser golpe, e quem compra desiste. Entre eles, o que paga mais, na faixa do mais
# barato. O produto do link (ou o do criador no Ver Produtos) sem a nota ou os vendidos dá lugar ao anúncio bom da
# faixa que paga alguma comissão, mesmo pagando menos que ele; sem nenhum bom, fica o dele. Escolha do Rafael
# (26/11/2026, P309 1): DECISOES.md, Shopee Vídeo.
NOTA_DO_ANUNCIO = 4.5
VENDIDOS_DO_ANUNCIO = 100


def anuncio_bom(nota, vendas):
    """Se o anúncio tem a nota e os vendidos para entrar na troca, nos produtos a mais e nos links a mais (P309 1)."""
    return (nota or 0) >= NOTA_DO_ANUNCIO and (vendas or 0) >= VENDIDOS_DO_ANUNCIO


def anuncio_sem_historico(produto):
    """
    Se o produto do post ({nota, vendas}, da API) tem nota ou vendidos abaixo dos de anuncio_bom (P309 1). Sem os
    dois números (quem chamou não os tem), não: o produto fica como antes.
    """
    if "nota" not in produto and "vendas" not in produto:
        return False
    return not anuncio_bom(produto.get("nota"), produto.get("vendas"))


def _a_nota_minima():
    """A nota mínima do anúncio escrita como no app (4,5)."""
    return f"{NOTA_DO_ANUNCIO:.1f}".replace(".", ",")


def nota_e_vendas(oferta):
    """(a nota, os vendidos) de uma oferta da API de afiliado."""
    return assistente._numero(oferta.get("ratingStar")), int(assistente._numero(oferta.get("sales")))
# Na foto do Ver Produtos (P39), a oferta achada pelo nome tem de ser quase o mesmo nome do
# produto anexado: a foto vai em tela cheia no começo do vídeo e na miniatura.
PARECIDO_DA_FOTO = 80
# O player do vídeo no app; sem ele, o link não abriu o vídeo.
PLAYER_DO_VIDEO = "rn_vod_player_view_with_surface"
# Segundos a mais antes de desistir do Ver Produtos: o player às vezes demora a mostrá-lo.
ESPERA_DO_VER_PRODUTOS = 8
CHAVE_ESTADO = "shopee_video_robo"
PASTA_RASCUNHOS = os.path.join(av.PASTA_TRABALHO, "rascunhos")
# Minutos entre uma postagem aprovada e a seguinte: o maior espaço que cabe no resto do Horário do Robô, entre estes dois. Nos 113
# posts do robô em novembro de 2026, os que saíram menos de 90 min depois do anterior foram vistos 32% menos no 1º dia e 20% menos em 3
# dias; daí para cima, mais espaço não mudou nada, e o que sobra do dia fica para os que o Rafael ainda vai aprovar. Escolha dele
# (P476 1): DECISOES.md, Shopee Vídeo.
INTERVALO_DAS_POSTAGENS = (30, 180)
FOLGA_DO_FIM = 60               # minutos antes do fim do Horário do Robô em que sai o último do dia
JA_VAI_SAIR = 10                # minutos: o aprovado com a hora mais perto que isso não muda de horário
# Minutos sorteados até a primeira postagem, quando nenhuma está marcada.
ESPERA_DA_PRIMEIRA = (5, 40)
# Segunda-feira: o treino da semana roda na primeira rodada do dia. Escolha do Rafael.
DIA_DO_TREINO = 0
MAXIMO_DA_RODADA = 30 * 60  # segundos; o painel mata a rodada que passa disso

# Estados de um rascunho: o que ainda está no app do celular e o que já saiu dele. "refazer": o
# rascunho editado (Editar ✏️) e aprovado, que o robô refaz no app com a nova versão do vídeo antes de
# ir ao ar (P192 1).
NO_APP = ("rascunho", "aprovado", "recusado", "refazer")

# A suspensão da conta de Shopee Vídeo, como a Shopee avisa (Motorola, 23/10/2026): nas
# Notificações (filtro "Lives, Vídeos e ..."), "Sua conta foi banida temporariamente até
# 26-10-2026 19:04:26 devido ... Você não poderá publicar conteúdos em Shopee Vídeo
# durante o período de suspensão"; na Saúde do Vídeo, "Seu acesso para postar vídeos foi
# banido até 26/10/2026 19:04:26 devido a múltiplas violações". A data é de Brasília.
SUSPENSAO = re.compile(r"\b(?:conta|acesso)\b.{0,80}?\bbanid[oa]\b.{0,40}?\baté (\d{1,2})[-/](\d{1,2})[-/](\d{4}),? "
                       r"(\d{1,2}):(\d{2})(?::(\d{2}))?", re.IGNORECASE | re.DOTALL)
ABA_DAS_NOTIFICACOES = "Notificações"
FILTRO_DOS_VIDEOS = "Lives, Vídeos"
# Quantas vezes o robô rola a lista das notificações procurando o aviso.
ROLADAS_NAS_NOTIFICACOES = 2
# Uns minutos depois do fim antes de voltar: o relógio da Shopee pode atrasar um pouco.
FOLGA_DA_SUSPENSAO = timedelta(minutes=15)
# O aviso de penalidade nas Notificações ("[Esta ação gerou pontos de penalidade] ...").
PENALIDADE = "pontos de penalidade"

# A Saúde do Vídeo (mapeada no Motorola em 24/10/2026, com o vídeo do Rafael): Perfil em
# Shopee Vídeo → Centro do criador (a tela "Live e Vídeo") → o quadro Saúde do Vídeo, que
# abre uma página web com o aviso de suspensão, os pontos de penalidade e os Vídeos de
# Violação dos últimos 30 dias (tipo, "Data de Punição: ..." e "Status da Apelação: ...",
# cada um num texto). Cada punição abre a tela Removido: o título, "Postado em: HH:MM:SS
# AAAA-MM-DD.", a explicação da Shopee e o Apelar aqui, que abre o Recurso, com a Razão
# para apelar de até 200 caracteres e o Enviar. Desde 30/11/2026, o robô recorre sozinho
# por ali (_recorrer, pedido do Rafael). A punição com o recurso recusado abre a "Apelação
# inválida", com o título e o "Postado em: AAAA-MM-DD HH:MM:SS" (a data na outra ordem).
CAMINHO_CENTRO_DO_CRIADOR = [("Centro do criador", 8, "Saúde do Vídeo")]
SAUDE_DO_VIDEO = "Saúde do Vídeo"
VIDEOS_DE_VIOLACAO = "Vídeos de Violação"
# Desde 04/11/2026 (vídeo do Rafael), o Centro do criador abre como "Creator Center", sem o
# quadro Saúde do Vídeo: no alto ficam "Ao vivo: ..." e "Vídeo: ..." (a situação de cada um),
# e o "Vídeo: ..." abre a Account Health, com as abas Live e Vídeo. A aba Vídeo traz o mesmo de
# antes (o aviso de suspensão, o Ponto de Penalidade e os Vídeos de Violação); a Live tem os
# pontos das lives, que não contam aqui. O robô aceita as duas telas: o app do Motorola pode
# atualizar depois do celular do Rafael.
ENTRADA_DA_SAUDE = ("vídeo:", "video:")
ABA_DO_VIDEO = "Vídeo"
NA_ABA_DA_LIVE = ("Lives com Violação", "Status de Saúde da Live")
STATUS_DO_VIDEO = "status da saúde do vídeo"
# A página carrega pela rede e mostra os títulos antes do número: sem o número, a suspensão e a
# lista podem estar pela metade, e o robô não tira conclusão nenhuma dela.
MOTIVO_SEM_OS_PONTOS = "a Saúde do Vídeo abriu sem o número do Ponto de Penalidade"
DATA_DA_PUNICAO = "Data de Punição:"
STATUS_DA_APELACAO = "Status da Apelação:"
POSTADO_EM = "Postado em:"
APELAR_AQUI = "Apelar aqui"
ROLADAS_NA_SAUDE = 4
# O Centro do criador e a Saúde do Vídeo carregam pela rede (React e página web): o robô
# relê a tela até este tanto de segundos antes de dar a leitura por parada.
ESPERA_DA_SAUDE = 24
# O quadro "Rascunhos: N" da grade do Perfil carrega pela rede depois do Postar vídeo: o
# robô relê a tela até este tanto de segundos (24/10/2026, 08:58, a postagem do aprovado
# parou com a grade ainda carregando).
ESPERA_DOS_RASCUNHOS = 18
# O aviso do Android "Shopee não está respondendo" (24/10/2026, 13:17 e 13:38, dois
# rascunhos pararam com ele na frente): quantas vezes o robô toca em Aguardar e os
# segundos que dá ao app depois de cada toque.
VEZES_DO_AGUARDAR = 3
ESPERA_DO_AGUARDAR = 15
# Segundos que a Shopee tem para abrir depois de fechada pelo aviso de app travado.
ESPERA_DEPOIS_DE_REABRIR = 20
# Produto de loja de férias (a página avisa) não entra no Adicionar Produto do vídeo.
MOTIVO_DE_FERIAS = "a loja do produto está de férias: a Shopee não deixa anexar o produto ao vídeo"
# Nem o esgotado, que o link abre sem a página dele (ps.esgotado).
MOTIVO_DE_ESGOTADO = "o produto do link está esgotado: não dá para vender com o vídeo"
# A Saúde é lida de novo pelo aviso de penalidade nas Notificações só depois disto.
INTERVALO_DA_SAUDE = timedelta(hours=6)
# Depois do Já recorri, a Saúde é lida de hora em hora até sair o resultado (escolha do
# Rafael em 24/10, P6).
INTERVALO_DO_RECURSO = timedelta(hours=1)


class Parada(Exception):
    """
    A rodada para aqui. do_video=True quando o problema é do vídeo (a IA não confirmou,
    o produto não foi achado): ele não volta. Sem isso, o vídeo pode ir numa próxima vez.
    caso_guardado=True: quem parou já guardou o caso com a tela da hora (casos_robo).
    """

    def __init__(self, motivo, do_video=False):
        super().__init__(motivo)
        self.motivo, self.do_video, self.caso_guardado = motivo, do_video, False


class Verificacao(Exception):
    """A Shopee abriu a Verificação (CAPTCHA): só o Rafael resolve."""


class Suspensa(Exception):
    """
    A Shopee suspendeu a conta de Shopee Vídeo até ate (Brasília): nada de preparar nem
    postar até lá. Não é uma Parada: não gasta tentativa nem avisa rascunho que não saiu.
    """

    def __init__(self, ate):
        super().__init__(f"conta de Shopee Vídeo suspensa pela Shopee até {quando_acaba(ate)}")
        self.ate = ate


# --- Configuração e plano do dia ---

def ler_config():
    return {**PADRAO, **(db.ler_config(CHAVE_CONFIG, {}) or {})}


def agora_br(agora=None):
    return agora or datetime.now(fuso_horario)


def janela_do_robo(config):
    """
    (início, fim) do Horário do Robô que vale agora: o do painel e, enquanto o curso não termina, sem a madrugada,
    que é do curso; com o Dia Todo, das 4h às 24h (P296 1: DECISOES.md, Trabalho com o Claude). Os botões do painel
    valem a qualquer hora, como sempre.
    """
    return cursos_robo.horario_do_robo(config["robo_inicio"], config["robo_fim"])


def no_horario_do_robo(config, agora=None):
    """Agora está no Horário do Robô (o do painel, sem a madrugada do curso: janela_do_robo)?"""
    inicio, fim = janela_do_robo(config)
    return inicio <= agora_br(agora).hour < fim


def no_horario(config, agora=None):
    """O robô pode rodar agora: no Horário do Robô ou na hora do descurtir."""
    return no_horario_do_robo(config, agora) or na_hora_do_descurtir(agora)


# A limpeza de Meus favoritos (os produtos curtidos para o Adicionar Produto, a lista de afiliado) é a
# 1ª coisa do dia, às 4h, de madrugada (P25): nessa hora, enquanto ela não acaba, o robô não prepara,
# não posta e não interage. Acabada, o resto da hora fica livre como as outras do Horário do Robô.
# Escolhas do Rafael (24/10, P25, e 06/11, P161 1): DECISOES.md, Shopee Vídeo.
HORA_DO_DESCURTIR = 4
# Com um aprovado indo ao ar nesse tempo (o das rodadas), a rodada não começa tarefa longa:
# a seguinte já pega o post na hora. Escolha do Rafael (P30): DECISOES.md, Shopee Vídeo.
ANTES_DO_POST = timedelta(minutes=15)


def na_hora_do_descurtir(agora=None):
    return agora_br(agora).hour == HORA_DO_DESCURTIR


def descurtir_pendente(agora=None):
    """
    Falta descurtir tudo hoje? Uma vez por dia, e de novo na rodada seguinte (na mesma
    hora) quando a anterior parou depois de VOLTAS_DO_DESCURTIR voltas ou parou no meio (a
    tela que não abriu, o app travado, um erro: _agir). A Verificação da Shopee para tudo, sem
    tentar de novo.
    """
    estado = ler_estado()
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    return bool(estado.get("descurtir_continuar")) or not (estado.get("descurtir_em") or "").startswith(hoje)


# A limpeza de hoje que não terminou na hora dela (o celular fora às 4h, o app travado nas 4
# rodadas da hora, as voltas que acabaram) roda de novo no mesmo dia, na 1ª rodada livre, sem
# segurar um post (o_que_fazer), até LIMPEZAS_FORA_DA_HORA vezes por dia. Escolha do Rafael
# (02/11, P137 1): DECISOES.md, Shopee Vídeo.
LIMPEZAS_FORA_DA_HORA = 2
FORA_DA_HORA = "fora da hora"


def limpeza_fora_da_hora_pendente(agora=None):
    """A limpeza de hoje não terminou na hora dela, já passou a hora, e ainda cabe uma vez fora dela?"""
    momento = agora_br(agora)
    if momento.hour <= HORA_DO_DESCURTIR or not descurtir_pendente(agora):
        return False
    fora = ler_estado().get("descurtir_fora") or {}
    return fora.get("dia") != momento.strftime("%Y-%m-%d") or int(fora.get("vezes") or 0) < LIMPEZAS_FORA_DA_HORA


def _contar_limpeza_fora_da_hora(agora=None):
    """Mais uma limpeza fora da hora dela no dia (a conta de LIMPEZAS_FORA_DA_HORA)."""
    dia = agora_br(agora).strftime("%Y-%m-%d")
    fora = ler_estado().get("descurtir_fora") or {}
    vezes = int(fora.get("vezes") or 0) + 1 if fora.get("dia") == dia else 1
    gravar_estado(descurtir_fora={"dia": dia, "vezes": vezes})


def anotar_limpeza_sem_celular(agora=None, resultado="celular fora na suspensão"):
    """
    Na suspensão, com o celular fora da tomada, a limpeza das 4h não roda (pedido do
    Rafael: DECISOES.md, Shopee Vídeo); com o robô pausado (por ele, ou sozinho sem o
    celular), também não. Fica no registro uma vez por dia, com o porquê (resultado), para
    o checkup mostrar o motivo em vez de cobrar a limpeza que faltou.
    """
    if not na_hora_do_descurtir(agora) or not descurtir_pendente(agora):
        return
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    if ler_estado().get("descurtir_sem_celular") == hoje:
        return
    gravar_estado(descurtir_sem_celular=hoje)
    registro_processos.registrar(REGISTRO, "descurtir tudo (4h)", resultado, ok=None, agora=agora)
    # A de Meus Favoritos (comprador) vem junto com a das 4h (P137 1): o mesmo porquê, para o
    # checkup não cobrá-la como esquecida.
    registro_processos.registrar(REGISTRO, PROCESSO_DE_COMPRADOR, resultado, ok=None, agora=agora)


# A rodada da hora do descurtir que não chega à limpeza ainda por fazer (o celular com outra
# rodada ou com o explorar, a tela do celular aberta no privado) fica no registro com o porquê,
# como a do robô pausado (anotar_limpeza_sem_celular): o checkup diz por que a limpeza não rodou
# na hora. Só o motivo fixo do código.
PROCESSO_SEM_LIMPEZA = "hora do descurtir: rodada sem a limpeza"
# A rodada que acha o celular com o explorar (o Claude mapeando uma tela) não roda: fica no registro, e o checkup a
# conta no meio do atraso de um post aprovado (24/11/2026: os explorar seguidos das 10:20 às 10:46 seguraram um post
# por 34 min, e o checkup não dizia por quê).
PROCESSO_SEM_O_CELULAR = "rodada sem o celular"


def anotar_rodada_sem_limpeza(motivo, agora=None):
    """Na hora do descurtir, com a limpeza de hoje por fazer, a rodada que não chegou a ela (o motivo)."""
    if na_hora_do_descurtir(agora) and descurtir_pendente(agora):
        registro_processos.registrar(REGISTRO, PROCESSO_SEM_LIMPEZA, motivo, ok=None, agora=agora)


def trechos_de_postar(config):
    """
    Os trechos do dia, em minutos (início, fim), em que o robô prepara e posta: o Horário do Robô
    inteiro. A hora do descurtir também entra: o horário que cai nela espera a limpeza acabar
    (o_que_fazer). Escolha do Rafael (06/11, P161 1): DECISOES.md, Shopee Vídeo.
    """
    inicio, fim = janela_do_robo(config)
    inicio, fim = inicio * 60, min(fim * 60, 24 * 60 - 1)
    return [(inicio, fim)] if fim > inicio else []


def pontos_do_dia(dia):
    """Os pontos de penalidade que valem para o plano do dia (os lidos antes do trimestre valem 0)."""
    momento = datetime.strptime(dia, "%Y-%m-%d").replace(hour=12, tzinfo=fuso_horario)
    return apelacoes.pontos_de_agora(ler_estado(), momento)


def quantos_hoje(config, dia):
    """
    Quantos rascunhos o dia faz: o sorteio na faixa do painel e, com 4 pontos de penalidade ou
    mais, a parte dela com o teto da escada (P144 e P145; os pontos lidos antes do trimestre
    valem 0). Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    return apelacoes.quantos_pelos_pontos(CHAVE_ESTADO, dia, config["robo_limite_min"], config["robo_limite_max"],
                                          pontos_do_dia(dia))


def feito_com(config, dia):
    """
    Com o que o plano do dia é feito: a faixa do painel e os pontos daquela hora. Fica no plano
    para o checkup e o painel mostrarem quando o que vale agora já não é o do plano.
    """
    return {"faixa": [config["robo_limite_min"], config["robo_limite_max"]], "pontos": pontos_do_dia(dia)}


ESTADOS_SALVOS = ("rascunho", "aprovado", "postado", "recusado", "apagado")


def _criados_hoje(estados, agora=None):
    """Os rascunhos nesses estados criados hoje; a versão de antes de um rascunho refeito no app não conta."""
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    return [r for r in listar(*estados) if (r["criado_em"] or "").startswith(hoje) and not r["versao_de"]]


def rascunhos_de_hoje(agora=None):
    """
    Os rascunhos salvos hoje (o do Preparar 1 Agora também), para o aviso do teto pelos pontos; o recusado que
    ganhou outro no lugar (P235 1) não conta, porque o outro conta por ele.
    """
    repostos = set(_plano_guardado_de_hoje(agora).get("recusados_repostos") or [])
    return sum(1 for r in _criados_hoje(ESTADOS_SALVOS, agora) if r["id"] not in repostos)


def postados_de_hoje(agora=None):
    """Os posts de hoje, para o aviso do teto pelos pontos no Postar Agora."""
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    return sum(1 for r in listar("postado") if (r["postado_em"] or "").startswith(hoje))


def planejar(config, dia):
    """
    Horários ("HH:MM") dos rascunhos do dia: o Horário do Robô dividido em partes iguais,
    um minuto sorteado em cada parte, como os envios do modo assistente. Mesmo dia,
    mesma lista. Nunca a mesma quantidade nem os mesmos horários todo dia.
    """
    quantos = quantos_hoje(config, dia)
    trechos = trechos_de_postar(config)
    total = sum(b - a for a, b in trechos)
    if quantos <= 0 or total <= 0:
        return []
    parte = total / quantos
    sorteio = random.Random(f"{CHAVE_ESTADO}:{dia}")
    horarios = []
    for i in range(quantos):
        corrido = int(i * parte + sorteio.uniform(min(5, parte / 3), max(parte - 5, parte * 2 / 3)))
        for a, b in trechos:
            if corrido < b - a:
                minuto = a + corrido
                break
            corrido -= b - a
        else:
            minuto = trechos[-1][1] - 1
        horarios.append(f"{minuto // 60:02d}:{minuto % 60:02d}")
    return sorted(horarios)


def estado_do_dia(config, agora=None):
    """O plano de hoje ({data, horarios, feitos, feito_com}), refeito quando o dia muda."""
    dia = agora_br(agora).strftime("%Y-%m-%d")
    estado = db.ler_config(CHAVE_DIA, {}) or {}
    if estado.get("data") != dia:
        estado = {"data": dia, "horarios": planejar(config, dia), "feitos": 0, "feito_com": feito_com(config, dia)}
        db.salvar_config(CHAVE_DIA, estado)
    return estado


def horarios_vencidos(estado, agora=None):
    hora = agora_br(agora).strftime("%H:%M")
    return sum(1 for h in estado["horarios"] if h <= hora)


# Os horários do plano que passaram sem o robô (o celular fora, o robô fora do ar) não se
# perdem: o primeiro sai na volta e os outros voltam espalhados no resto do dia, junto dos que
# ainda faltam, com ESPACO_MEDIO em média e nunca menos de ESPACO_MINIMO entre um e outro (o
# mesmo espaço das postagens); o que não cabe sem apertar fica de fora. Só os do dia: o plano
# recomeça à meia-noite. A pausa do Rafael e a suspensão continuam pulando. Pedido do Rafael
# (01/11, no lugar da P16): DECISOES.md, Shopee Vídeo.
ESPACO_MEDIO = 60
ESPACO_MINIMO = INTERVALO_DAS_POSTAGENS[0]
PROCESSO_DOS_PERDIDOS = "horários perdidos na volta"
# Sem o celular, o modo assistente cobre o robô no privado. Cada vídeo que ele mandou nesse tempo e
# o Rafael marcou com Postei ✅ fecha um horário do plano do dia do robô: primeiro os que passaram
# (na volta do celular), depois os próximos que chegarem. Assim o dia não passa do plano nem do
# teto da escada dos pontos (P145). Sem o toque, o robô recupera todos, como antes. Escolha do
# Rafael (05/11, P156 1): DECISOES.md, Shopee Vídeo.
PROCESSO_DOS_COBERTOS = "horários cobertos pelo assistente"


def cobertos_pelo_assistente(estado):
    """Os vídeos do assistente postados no dia do plano, cobrindo o robô sem o celular, que ainda não fecharam um horário."""
    ja_contados = set(estado.get("cobertos") or [])
    return [ident for ident in assistente.postados_cobrindo_o_robo(estado["data"]) if ident not in ja_contados]


def _espalhar(trechos, quantos, sorteio):
    """quantos horários ("HH:MM") nos trechos (minutos do dia): partes iguais, um minuto sorteado no meio de cada."""
    total = sum(b - a for a, b in trechos)
    parte = total / quantos
    horarios = []
    for i in range(quantos):
        # No meio da parte (de 1/4 a 3/4): entre um horário e o seguinte fica no mínimo meia parte.
        corrido = int(i * parte + sorteio.uniform(parte / 4, parte * 3 / 4))
        for a, b in trechos:
            if corrido < b - a:
                minuto = a + corrido
                break
            corrido -= b - a
        else:
            minuto = trechos[-1][1] - 1
        horarios.append(f"{minuto // 60:02d}:{minuto % 60:02d}")
    return sorted(horarios)


def recuperar_horarios(config, estado, perdidos, agora=None):
    """
    Devolve ao plano de hoje os perdidos (os horários que passaram sem rascunho, fora o que sai
    agora): com os que ainda faltam, espalhados nos trechos de postar a partir de ESPACO_MINIMO
    depois de agora. Cabem tantos quantos deixam ESPACO_MEDIO em média; os que faltavam nunca
    saem do plano (só mudam de minuto, para o espaço ficar natural), e os perdidos que não cabem
    ficam de fora. Muda estado["horarios"] (o mesmo número de horários no dia) e devolve
    (recuperados, de fora).
    """
    momento = agora_br(agora)
    hora = momento.strftime("%H:%M")
    passados = [h for h in estado["horarios"] if h <= hora]
    futuros = [h for h in estado["horarios"] if h > hora]
    inicio = momento.hour * 60 + momento.minute + ESPACO_MINIMO
    trechos = [(max(a, inicio), b) for a, b in trechos_de_postar(config) if b > inicio]
    cabem = int(sum(b - a for a, b in trechos) // ESPACO_MEDIO)
    recuperados = max(0, min(perdidos, cabem - len(futuros)))
    if recuperados:
        sorteio = random.Random(f"{CHAVE_ESTADO}:{estado['data']}:{hora}")
        estado["horarios"] = sorted(passados[:len(passados) - recuperados]
                                    + _espalhar(trechos, len(futuros) + recuperados, sorteio))
    return recuperados, perdidos - recuperados


# Os Rascunhos por Dia ou o Horário do Robô mudaram: o plano de hoje é
# refeito na hora com o que vale agora (P157 1), e é o do dia inteiro: o que já saiu hoje entra na
# conta, e só o que falta sai, espalhado no resto do dia como os perdidos. Já saíram: os rascunhos de
# hoje (os do Preparar 1 Agora, os recusados e o que está no preparo também) e os vídeos do
# assistente que cobriram o robô (P156 1). Pedido do Rafael (06/11): DECISOES.md, Shopee Vídeo. O
# recusado que ganhou outro no lugar não conta (o outro conta por ele), e os horários a mais dele
# entram no plano refeito (P235 1, 16/11).
PROCESSO_DO_PLANO_REFEITO = "plano de hoje refeito"
ESTADOS_QUE_SAIRAM = ("preparando",) + ESTADOS_SALVOS


def replanejar_hoje(config, agora=None):
    """
    Refaz o plano de hoje com o número do dia que vale agora (quantos_hoje): os horários passados são
    os que já saíram hoje, e os que faltam se espalham a partir de ESPACO_MINIMO depois de agora,
    tantos quantos deixam ESPACO_MEDIO em média (nunca menos que o plano do dia inteiro teria daqui
    ao fim); os que não cabem ficam de fora, como horários passados sem tentativa. O horário que
    espera a nova tentativa é um dos que faltam; sem lugar no dia, ele acaba aqui, como o que está no
    preparo. Devolve o plano, com "refeito" ({no_dia, saidos, faltam, de_fora, proximo}) para a
    resposta do painel.
    """
    estado = estado_do_dia(config, agora)
    momento = agora_br(agora)
    hora, dia = momento.strftime("%H:%M"), estado["data"]
    no_dia = quantos_hoje(config, dia)
    repostos = set(estado.get("recusados_repostos") or [])
    rascunhos = sorted(r["criado_em"][11:16] for r in _criados_hoje(ESTADOS_QUE_SAIRAM, agora)
                       if r["id"] not in repostos)
    cobertos = assistente.postados_cobrindo_o_robo(dia)
    saidos = len(rascunhos) + len(cobertos)
    esperando = int(bool(estado.get("repetir")) and estado.get("tentativas", 0) > 0 and not estado.get("em_preparo"))
    if saidos >= no_dia:
        esperando = 0
        estado.update(repetir=False, tentativas=0, videos=VIDEOS_POR_HORARIO, reposto=True)
    inicio = momento.hour * 60 + momento.minute + ESPACO_MINIMO
    trechos = [(max(a, inicio), b) for a, b in trechos_de_postar(config) if b > inicio]
    cabem = max(int(sum(b - a for a, b in trechos) // ESPACO_MEDIO),
                sum(1 for h in planejar(config, dia) if h > hora)) if trechos else 0
    faltam = max(no_dia - saidos - esperando, 0)
    novos = min(faltam, cabem)
    de_fora = faltam - novos
    futuros = _espalhar(trechos, novos, random.Random(f"{CHAVE_ESTADO}:{dia}:{hora}:refeito")) if novos else []
    # Com mais saídos que o número novo, ficam os últimos: o plano tem sempre o número do dia.
    passados = (rascunhos + [hora] * len(cobertos))[-no_dia:] if no_dia else []
    passados += [hora] * (esperando + de_fora)
    estado.update(horarios=sorted(passados) + futuros, feitos=len(passados), cobertos=cobertos,
                  sem_tentar=min(len(cobertos), no_dia) + de_fora, repostos=[], volta_do_horario="",
                  no_lugar_de_recusados=[], feito_com=feito_com(config, dia),
                  refeito={"no_dia": no_dia, "saidos": saidos, "faltam": esperando + novos, "de_fora": de_fora,
                           "proximo": futuros[0] if futuros and not esperando else ""})
    db.salvar_config(CHAVE_DIA, estado)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_PLANO_REFEITO, f"{esperando + novos} de {no_dia} a fazer",
                                 f"já saíram {saidos}; de fora por falta de espaço no dia: {de_fora}",
                                 ok=None, agora=agora)
    return estado


# O horário do plano que acaba sem rascunho (os VIDEOS_POR_HORARIO vídeos não passaram, ou não havia
# vídeo na fonte) volta uma vez, mais tarde no mesmo dia: no meio do maior vão livre dos trechos de
# postar (o Horário do Robô), a pelo menos ESPACO_MINIMO de agora
# e de cada um dos outros horários que faltam; sem um vão assim, fica de fora. O horário que já é a
# volta de outro não volta de novo. Escolha do Rafael (02/11, P132): DECISOES.md, Shopee Vídeo.
PROCESSO_DO_HORARIO_SEM_RASCUNHO = "horário sem rascunho"


def _minuto_do_dia(hora):
    """ "HH:MM" em minutos do dia."""
    horas, minutos = hora.split(":")
    return int(horas) * 60 + int(minutos)


def vao_para_o_horario(config, estado, agora=None):
    """
    O "HH:MM" em que o horário sem rascunho volta: o meio do maior pedaço dos trechos de postar
    que fica a pelo menos ESPACO_MINIMO de agora e de cada horário que falta; None sem pedaço.
    """
    momento = agora_br(agora)
    hora = momento.strftime("%H:%M")
    inicio = momento.hour * 60 + momento.minute + ESPACO_MINIMO
    ocupados = [_minuto_do_dia(h) for h in estado["horarios"] if h > hora]
    livres = []
    for a, b in trechos_de_postar(config):
        pedacos = [(max(a, inicio), b)]
        for minuto in ocupados:
            pedacos = [parte for x, y in pedacos
                       for parte in ((x, min(y, minuto - ESPACO_MINIMO + 1)), (max(x, minuto + ESPACO_MINIMO), y))]
        livres += [(x, y) for x, y in pedacos if y > x]
    if not livres:
        return None
    x, y = max(livres, key=lambda pedaco: (pedaco[1] - pedaco[0], -pedaco[0]))
    minuto = (x + y - 1) // 2
    return f"{minuto // 60:02d}:{minuto % 60:02d}"


def repor_o_horario(config, estado, agora=None):
    """
    O horário do plano acabou sem rascunho: ele sai dos que já passaram e volta no vão livre do
    resto do dia (vao_para_o_horario), uma vez. Muda estado (os horários, os feitos e "repostos",
    os horários que são a volta de outro) e devolve o "HH:MM" novo, ou "" quando ele não volta; o
    registro diz qual.
    """
    if estado.get("reposto"):
        registro_processos.registrar(REGISTRO, PROCESSO_DO_HORARIO_SEM_RASCUNHO, "de fora",
                                     "já era a volta de outro horário", ok=None, agora=agora)
        return ""
    feitos = estado.get("feitos", 0)
    novo = vao_para_o_horario(config, estado, agora) if feitos > 0 else None
    if not novo:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_HORARIO_SEM_RASCUNHO, "de fora", "sem espaço no dia",
                                     ok=None, agora=agora)
        return ""
    horarios = sorted(estado["horarios"])
    # O deste horário é o último que a rodada já contou como feito.
    del horarios[feitos - 1]
    estado.update(horarios=sorted(horarios + [novo]), feitos=feitos - 1,
                  repostos=estado.get("repostos", []) + [novo])
    registro_processos.registrar(REGISTRO, PROCESSO_DO_HORARIO_SEM_RASCUNHO, "volta mais tarde", f"às {novo}",
                                 ok=None, agora=agora)
    return novo


# O rascunho feito hoje que o Rafael recusa hoje abre mais um horário hoje, no vão livre do resto do
# dia, como a volta da P132 (vao_para_o_horario: a pelo menos ESPACO_MINIMO de agora e de cada
# horário que falta), e o robô faz outro rascunho, com outro vídeo; sem um vão assim, fica sem. O de
# outro dia não é reposto. O vídeo de IA recusado é reposto por um vídeo da fonte: o do dia já foi
# usado, e nunca sai um 2º no dia. O plano guarda os recusados repostos ("recusados_repostos": o
# plano refeito e o aviso do teto não os contam, porque o outro conta por eles) e os horários a mais
# ("no_lugar_de_recusados", que o painel e o checkup mostram à parte do número do dia). Escolha do
# Rafael (16/11, P235 1): DECISOES.md, Shopee Vídeo.
PROCESSO_DA_RECUSA = "rascunho recusado"
RECUSADO_DE_OUTRO_DIA = "feito em outro dia"
RECUSADO_SEM_ESPACO = "sem espaço no dia"


def _plano_guardado_de_hoje(agora=None):
    """O plano de hoje como está guardado, sem criar o do dia ({} sem ele)."""
    plano = db.ler_config(CHAVE_DIA, {}) or {}
    return plano if plano.get("data") == agora_br(agora).strftime("%Y-%m-%d") else {}


def no_lugar_de_recusados(agora=None):
    """Os horários que o plano de hoje ganhou no lugar de rascunhos recusados (P235 1)."""
    return list(_plano_guardado_de_hoje(agora).get("no_lugar_de_recusados") or [])


def repor_o_recusado(rascunho, agora=None):
    """
    O rascunho que o Rafael acabou de recusar (P235 1): o de hoje abre mais um horário hoje, no vão livre
    do resto do dia. Devolve (o "HH:MM" do horário novo, "") ou ("", o porquê de não repor:
    RECUSADO_DE_OUTRO_DIA ou RECUSADO_SEM_ESPACO); o registro diz qual.
    """
    if not (rascunho.get("criado_em") or "").startswith(agora_br(agora).strftime("%Y-%m-%d")):
        registro_processos.registrar(REGISTRO, PROCESSO_DA_RECUSA, "não reposto", RECUSADO_DE_OUTRO_DIA,
                                     ok=None, agora=agora)
        return "", RECUSADO_DE_OUTRO_DIA
    config = ler_config()
    estado = estado_do_dia(config, agora)
    novo = vao_para_o_horario(config, estado, agora)
    if not novo:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_RECUSA, "não reposto", RECUSADO_SEM_ESPACO,
                                     ok=None, agora=agora)
        return "", RECUSADO_SEM_ESPACO
    estado.update(horarios=sorted(estado["horarios"] + [novo]),
                  recusados_repostos=estado.get("recusados_repostos", []) + [rascunho["id"]],
                  no_lugar_de_recusados=estado.get("no_lugar_de_recusados", []) + [novo])
    db.salvar_config(CHAVE_DIA, estado)
    registro_processos.registrar(REGISTRO, PROCESSO_DA_RECUSA, "reposto", f"outro rascunho às {novo}",
                                 ok=None, agora=agora)
    return novo, ""


def consumir_horarios(config, agora=None, pular=False):
    """
    Marca como feitos os horários que já passaram e diz se havia algum novo. Vários de uma
    vez (o celular fora, o robô fora do ar): o primeiro sai agora e os outros voltam ao resto
    do dia (recuperar_horarios), nunca todos de uma vez. O horário novo ganha as tentativas a
    mais, começa no primeiro vídeo e tira a repetição do anterior. pular=True (a pausa do
    Rafael, a suspensão): passam sem rascunho. Os vídeos que o assistente mandou com o robô sem
    o celular e o Rafael marcou com Postei ✅ fecham horários antes disso (cobertos_pelo_assistente,
    P156 1): com todos fechados, nenhum rascunho agora (False). Os que passam sem tentativa,
    pulados, cobertos ou de fora por falta de espaço no dia, somam em "sem_tentar", que o
    checkup desconta do que cobra.
    """
    estado = estado_do_dia(config, agora)
    passados = horarios_vencidos(estado, agora)
    if passados <= estado["feitos"]:
        return False
    novos = passados - estado["feitos"]
    # Na pausa do Rafael os horários passam sem rascunho de qualquer jeito: o vídeo do assistente
    # marcado conta contra eles, e não fecha mais um depois.
    cobertos = cobertos_pelo_assistente(estado)[:novos]
    if cobertos:
        estado["cobertos"] = list(estado.get("cobertos") or []) + cobertos
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_COBERTOS, f"{len(cobertos)} de {novos}",
                                     "fechados pelos vídeos do assistente com Postei ✅", ok=None, agora=agora)
    sobram = 0 if pular else novos - len(cobertos)
    de_fora = novos - len(cobertos) if pular else max(sobram - 1, 0)
    recuperados = 0
    if not pular and sobram > 1:
        recuperados, de_fora = recuperar_horarios(config, estado, sobram - 1, agora)
        passados -= recuperados
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_PERDIDOS, f"{recuperados} de {sobram - 1} de volta ao plano",
                                     f"de fora por falta de espaço no dia: {de_fora}", ok=None, agora=agora)
    # O horário que começa agora é a volta de um que acabou sem rascunho (P132)? Os horários
    # espalhados de novo na volta do celular (recuperar_horarios) mudam de minuto: a marca sai.
    repostos = [] if recuperados else estado.get("repostos", [])
    atual = sorted(estado["horarios"])[passados - 1]
    hora = agora_br(agora).strftime("%H:%M")
    estado.update(feitos=passados, tentativas=TENTATIVAS_A_MAIS, videos=1, repetir=False,
                  sem_tentar=estado.get("sem_tentar", 0) + de_fora + len(cobertos),
                  reposto=not pular and sobram > 0 and atual in repostos,
                  repostos=[h for h in repostos if h > hora], volta_do_horario="")
    db.salvar_config(CHAVE_DIA, estado)
    return pular or sobram > 0


def marcar_para_repetir(config, agora=None, video=None, do_video=False):
    """
    O rascunho do plano não deu certo. Com tentativa sobrando, o mesmo vídeo volta na
    rodada seguinte. Sem tentativa, ou com o problema no próprio vídeo (do_video: ele já
    ficou de lado), o horário passa a outro vídeo, com as tentativas de novo, até
    VIDEOS_POR_HORARIO; o vídeo que esgotou as tentativas fica de lado só hoje. Sem vídeo
    na fonte não há outro para tentar: o horário acaba e volta mais tarde no mesmo dia, uma vez
    (repor_o_horario, P132). Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    estado = estado_do_dia(config, agora)
    if not do_video and estado.get("tentativas", 0) > 0:
        estado["repetir"] = True
    elif video and estado.get("videos", 1) < VIDEOS_POR_HORARIO:
        if not do_video:
            estado["evitar"] = estado.get("evitar", []) + [video]
        # Uma tentativa a mais que no começo do horário: a primeira do vídeo novo também
        # passa pelo repetir_o_que_falhou.
        estado.update(videos=estado.get("videos", 1) + 1, tentativas=TENTATIVAS_A_MAIS + 1, repetir=True)
    else:
        # O horário acabou sem rascunho: volta mais tarde no mesmo dia, uma vez (P132).
        estado.update(repetir=False, volta_do_horario=repor_o_horario(config, estado, agora))
    db.salvar_config(CHAVE_DIA, estado)


def repetir_o_que_falhou(config, agora=None):
    """O rascunho do plano que falhou volta nesta rodada? Gasta uma das tentativas a mais."""
    estado = estado_do_dia(config, agora)
    if not estado.get("repetir") or estado.get("tentativas", 0) <= 0:
        return False
    estado.update(repetir=False, tentativas=estado["tentativas"] - 1)
    db.salvar_config(CHAVE_DIA, estado)
    return True


def _em_preparo(config, agora, comecou):
    """
    Marca no plano do dia que o rascunho do horário está sendo preparado. Se a rodada
    morrer no meio (sem chegar ao fim do preparo), a rodada seguinte vê a marca e o horário
    tenta de novo (soltar_preparos_interrompidos).
    """
    estado = estado_do_dia(config, agora)
    estado["em_preparo"] = comecou
    db.salvar_config(CHAVE_DIA, estado)


def ler_estado():
    return db.ler_config(CHAVE_ESTADO, {}) or {}


def gravar_estado(**campos):
    db.atualizar_config(CHAVE_ESTADO, lambda dados: dados.update(campos))


def semana(agora=None):
    ano, numero, _ = agora_br(agora).isocalendar()
    return f"{ano}-{numero:02d}"


def treino_da_semana_pendente(agora=None):
    """
    O treino tem de rodar? Na segunda, se o desta semana ainda não rodou; o da segunda
    que caiu na suspensão da conta, logo que ela acaba (adiar_treino_da_suspensao); e na volta
    do robô depois do curso, antes de tudo (treinar_na_volta).
    """
    estado = ler_estado()
    if estado.get("treino_depois_da_suspensao"):
        return True
    return agora_br(agora).weekday() == DIA_DO_TREINO and estado.get("treino_semana") != semana(agora)


def adiar_treino_da_suspensao(agora=None):
    """
    Na suspensão o treino não roda (ele passa pelo Postar vídeo, que a Shopee fecha): o da
    segunda que cai nela roda logo que ela acaba, antes de voltar a postar. Escolha do
    Rafael (P41): DECISOES.md, Shopee Vídeo.
    """
    estado = ler_estado()
    if (not estado.get("treino_depois_da_suspensao") and agora_br(agora).weekday() == DIA_DO_TREINO
            and estado.get("treino_semana") != semana(agora)):
        gravar_estado(treino_depois_da_suspensao=True)


def treinar_na_volta():
    """
    O robô volta depois de semanas parado pelo curso: a 1ª coisa dele é o treino, para a tela que a Shopee mudou nesse tempo
    aparecer antes de um rascunho de verdade. Decisão do Claude (P449 1): DECISOES.md, Shopee Vídeo.
    """
    gravar_estado(treino_depois_da_suspensao=True)


# --- Suspensão da conta pela Shopee ---

def quando_acaba(ate):
    return ate.strftime("%d/%m às %H:%M")


def suspenso_ate(config):
    """O fim da suspensão guardado (datetime de Brasília), ou None."""
    try:
        fim = datetime.strptime(config.get("robo_suspenso_ate") or "", "%Y-%m-%d %H:%M:%S")
        return fim.replace(tzinfo=fuso_horario)
    except ValueError:
        return None


def suspensa(config, agora=None):
    """
    A conta de Shopee Vídeo está suspensa agora (até o fim e a folga)? Enquanto estiver, o
    robô não prepara, não posta e não treina (o_que_fazer), e o assistente fica em espera.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    ate = suspenso_ate(config)
    return bool(ate) and agora_br(agora) < ate + FOLGA_DA_SUSPENSAO


def guardar_suspensao(ate):
    """
    Guarda o fim da suspensão. A pausa do Rafael (robo_pausado) fica como está: no fim,
    volta o que ele tinha escolhido. Devolve True se a data é nova (para avisar uma vez só).
    """
    texto = ate.strftime("%Y-%m-%d %H:%M:%S")

    def gravar(dados):
        nova = dados.get("robo_suspenso_ate") != texto
        dados["robo_suspenso_ate"] = texto
        return nova
    return bool(db.atualizar_config(CHAVE_CONFIG, gravar))


def remarcar_aprovados(config, agora=None, sorteio=random):
    """
    Todos os aprovados ganham horário novo, também os atrasados, espalhados como na aprovação (horarios_espalhados): no fim da suspensão
    e na volta do robô, nunca saem todos de uma vez. Devolve quantos são.
    """
    return _dar_os_horarios(sorted(listar("aprovado"), key=_na_ordem_de_sair), config, agora, "", sorteio)


def espalhar_os_aprovados(config, agora=None, sorteio=random):
    """
    Os aprovados que ainda esperam a hora se espalham de novo pelo resto do Horário do Robô, na ordem em que estavam, a cada um que
    entra na fila (P476 1). O que já vai sair (JA_VAI_SAIR) e o atrasado, que sai na próxima rodada, ficam com a hora deles.
    """
    perto = _momento(agora_br(agora) + timedelta(minutes=JA_VAI_SAIR))
    aprovados = sorted(listar("aprovado"), key=_na_ordem_de_sair)
    na_vez = [r["postar_em"] for r in aprovados if r["postar_em"] and r["postar_em"] <= perto]
    return _dar_os_horarios([r for r in aprovados if not r["postar_em"] or r["postar_em"] > perto], config, agora, max(na_vez, default=""),
                     sorteio)


def _na_ordem_de_sair(rascunho):
    return rascunho["postar_em"] or "9999", rascunho["aprovado_em"] or "", rascunho["id"]


def _dar_os_horarios(aprovados, config, agora, marcado, sorteio):
    ultimo = max([r["postado_em"] for r in listar("postado") if r["postado_em"]] + [marcado])
    horarios = horarios_espalhados(len(aprovados), config, agora, ultimo, sorteio)
    for rascunho, quando in zip(aprovados, horarios):
        atualizar(rascunho["id"], postar_em=quando)
    return len(aprovados)


def fim_da_suspensao(agora=None):
    """
    A suspensão acabou (com a folga)? Tira a marca, espalha de novo os aprovados e devolve
    o aviso para o privado do Rafael; None se não havia suspensão ou ela continua. O
    painel chama a cada 15 min. Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    config = ler_config()
    ate = suspenso_ate(config)
    if not ate or suspensa(config, agora):
        return None
    db.atualizar_config(CHAVE_CONFIG, lambda dados: dados.pop("robo_suspenso_ate", None))
    return _aviso_de_volta(config, remarcar_aprovados(config, agora), "a suspensão da Shopee Vídeo acabou")


def _aviso_de_volta(config, aprovados, motivo):
    """O aviso de que robô e assistente voltam (a pausa do Rafael continua valendo)."""
    fila = f" Os {aprovados} aprovado(s) que esperavam saem espalhados no Horário do Robô." if aprovados else ""
    if not config["robo_pausado"]:
        return (f"✅ Robô da Shopee Vídeo: {motivo}. Voltei a preparar e postar no Horário do Robô, e o modo "
                f"assistente segue em espera.{fila}\n\n"
                "Se você tirou o Motorola do carregador, ponha de volta e confira a Depuração por Wi-Fi: sem o "
                "celular, o robô pausa e avisa aqui, e o modo assistente volta a mandar as postagens.")
    if config.get("pausado", True):
        return (f"✅ Shopee Vídeo: {motivo}. O robô e o modo assistente continuam pausados, como você deixou: "
                "para voltar, toque em Shopee Vídeo 🎬 → Robô Automático 🤖 → Retomar Postagem ▶️.")
    return (f"✅ Shopee Vídeo: {motivo}. O robô continua pausado, como você deixou, e o modo assistente volta a "
            "mandar as postagens aqui no privado.")


def suspensao_retirada(ate):
    """A Shopee já tirou essa suspensão antes do prazo (o aviso dela ainda fica nas Notificações)?"""
    return ate.strftime("%Y-%m-%d %H:%M:%S") in (ler_estado().get("suspensoes_retiradas") or [])


def anotar_retirada(ate):
    texto = ate.strftime("%Y-%m-%d %H:%M:%S")
    db.atualizar_config(CHAVE_ESTADO, lambda dados: dados.update(
        suspensoes_retiradas=sorted(set(dados.get("suspensoes_retiradas") or []) | {texto})[-10:]))


def suspensao_acabou_antes(agora=None):
    """
    A Saúde do Vídeo não mostra mais o bloqueio, mas o robô esperava a suspensão: a
    Shopee a tirou antes do prazo (o recurso deu certo e os pontos baixaram). Tira a
    marca, espalha os aprovados e avisa. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    """
    config = ler_config()
    ate = suspenso_ate(config)
    if not ate or not suspensa(config, agora):
        return False
    anotar_retirada(ate)
    db.atualizar_config(CHAVE_CONFIG, lambda dados: dados.pop("robo_suspenso_ate", None))
    logger.info("✅ [Robô Shopee Vídeo] A Shopee tirou a suspensão antes do prazo.")
    avisar(_aviso_de_volta(config, remarcar_aprovados(config, agora),
                           "a Shopee tirou a suspensão antes do prazo (a Saúde do Vídeo não mostra mais o bloqueio; "
                           "o recurso deve ter dado certo)"))
    return True


def suspensao_na_tela(xml, agora=None):
    """
    O fim da suspensão que a tela (Notificações ou Saúde do Vídeo) mostra (datetime de
    Brasília), ou None. Suspensão que já acabou não conta; com mais de uma, vale a que
    acaba por último.
    """
    fins = []
    for el in ps.elementos(xml):
        texto = el["texto"]
        if "publicar" not in texto.casefold() and "postar" not in texto.casefold():
            continue
        for dia, mes, ano, hora, minuto, segundo in SUSPENSAO.findall(texto):
            try:
                fim = datetime(int(ano), int(mes), int(dia), int(hora), int(minuto), int(segundo or 0),
                               tzinfo=fuso_horario)
            except ValueError:
                continue
            if fim > agora_br(agora):
                fins.append(fim)
    return max(fins, default=None)


# --- Rascunhos (tabela shopee_video_rascunhos) ---

COLUNAS = ("id", "id_video", "criado_em", "estado", "arquivo", "print", "link", "produtos", "titulo",
           "comentario", "aprovado_em", "postar_em", "postado_em", "link_post", "motivo", "fonte", "conferencia",
           "rotulo_ia", "mais_produtos", "itens", "capas", "chamada", "marca", "vistas", "links_dos_produtos",
           "falhas_ao_postar", "outras_capas", "recusadas", "outra_cor", "tirar", "trocado", "comentarios_proprios",
           "achado", "cor", "itens_do_video", "busca_do_link", "postar_agora_em", "letras", "valor", "edicao",
           "nova_versao", "versao_de", "no_app_em", "segundos_da_foto", "video_ia", "aprovado_por", "anuncios",
           "assinatura", "narracao", "em_uso", "abertura", "rosto", "destaques", "mostra")
# Colunas que vieram depois da tabela: entram nas tabelas antigas sem perder nada.
# rotulo_ia: vazio = o rótulo de IA desligado; com texto = ligado, e o texto é o que a IA viu.
# mais_produtos: os produtos anexados além do do link (P59), [{nome, link, endereco}], na ordem do post.
# itens: o número (itemId) de cada produto anexado no link de produto, na ordem do post, e se é
# um produto a mais, [{item, a_mais}]: a medição das vendas da P73.
# capas: os arquivos das fotos de capa dos produtos do post, na ordem, no rascunho com produtos
# a mais: o Rafael as vê em álbum antes de aprovar (P75).
# chamada: "1" quando o vídeo vai com a capa com chamada (P76); marca: a marca da capa dele na
# grade do Perfil, guardada no post; vistas: as visualizações lidas na grade, [[momento, número]]
# (a medição da P76, visualizacoes_shopee_video).
# links_dos_produtos: no Ver Produtos, o link de cada produto anexado, na ordem do post ("" no que
# a API não achou), para o Rafael conferir no rascunho, produto por produto (P83).
# falhas_ao_postar: quantas vezes o aprovado não saiu na hora de postar (P99); zera ao aprovar.
# outras_capas: as posições (1, 2, ...) dos produtos do post cuja foto de capa não é a do anúncio
# do post: o álbum e o texto do rascunho as marcam (P102).
# recusadas: os arquivos das fotos de capa dos anúncios que a IA recusou nos produtos a mais: o
# Rafael os vê num álbum à parte, para conferir a IA (pedido dele de 01/11, provisório).
# outra_cor: as posições (1, 2, ...) dos produtos do post que são o mesmo modelo em outra cor ou
# estampa, com a foto na miniatura que troca: o texto e o álbum do rascunho os marcam (02/11).
# tirar: as posições (1, 2, ...) dos produtos que o Rafael marcou para sair do post (P123): o robô
# os tira da tela final na hora de postar, e o rascunho postado fica só com os que ficaram.
# comentarios_proprios: os textos que o robô comentou no vídeo do post (P148 2), para o próximo
# nunca sair igual.
# achado: "1" quando o produto do link não era o do vídeo e o robô achou o do vídeo pela busca da
# IA (P158 2); "0" no de link de produto sem isso; vazio nos de antes e nos de Ver Produtos (a
# medição de quais posts levam punição, P146 2, separa).
# cor: a cor em que a faixa da capa saiu no vídeo, para o post conferir a faixa nela: o nome da do
# produto (P159 2) ou, quando ela some no fundo da foto, o da 2ª cor (P173) ou o #rrggbb do tom
# (P174 3); vazio com o laranja (as cores de sempre).
# itens_do_video: os números (itemId) do produto do vídeo, o do link e o que foi ao post (o da troca ou
# o achado pela IA), ou os do criador no Ver Produtos: o mesmo produto só volta depois de 7 dias (P307).
# busca_do_link: no post que ficou sem o link logo depois de postar, {"vezes": [momento de cada busca
# que não deu certo], "fim": "" enquanto o robô tenta de novo, "copiado" ou "desistiu"}
# (buscar_o_link_de_novo, P148 2).
# postar_agora_em: quando o Rafael tocou em Postar Agora 🚀 neste aprovado; vazio quando o pedido acabou
# sem o post (postando_agora).
# letras: "1" quando a foto do anúncio, que vai inteira à capa (P181 2), tem letras escritas, pela IA
# (edicao_video.letras_da_foto); "0" sem elas; vazio nos de antes e quando a IA não respondeu (a
# medição de quais posts levam punição, P146 2, separa).
# edicao: o que o Editar ✏️ precisa para refazer a edição sem a IA (P192 1): o que editar_para_postar
# guardou (os textos da IA, a frase da capa, a música, as escolhas do painel) e os arquivos do vídeo
# original, da foto do anúncio e das fotos da miniatura que troca, ao lado do vídeo do rascunho, e
# "versoes", quantas versões do vídeo já foram ao app (a galeria do celular tem uma de cada).
# nova_versao: a versão refeita pelo Editar ✏️ que espera o Aprovar ✅ (o arquivo, o número, a
# miniatura, a legenda e o jeito); vazio sem ela.
# versao_de: no registro da versão de antes de um rascunho refeito no app, o id do rascunho; ela é
# apagada do app como um recusado e não conta como rascunho do dia.
# no_app_em: quando o rascunho foi salvo no app pela última vez (refeito pelo Editar ✏️); vazio é o
# criado_em. A lista do app vem por ele (posicao_no_app).
# segundos_da_foto: o tempo da foto do começo do vídeo editado ("1.5"; "0" no que foi sem a edição); vazio nos
# de antes da P221 1, que foram com 2 s. A medição da foto do começo compara as visualizações pelos dois
# (visualizacoes_shopee_video.comparar_a_foto).
# video_ia: no rascunho do vídeo de IA do dia (P232 1), o que o Flow fez ({modelo, custo, estilo, cena, conferencia,
# gerado_em, resolucao}); {} nos vídeos da fonte. A medição de quais posts levam punição (P146 2) separa por ele.
# aprovado_por: APROVADO_PELO_ROBO quando o robô aprovou o rascunho sozinho (a aprovação desligada, pedido de 18/11);
# vazio quando foi o Rafael. O aprovado sozinho que não vai ao ar é recusado sozinho (P254 3, _nao_saiu_o_post).
# anuncios: o nome de cada produto como o anúncio o tem (o da lista de Minhas Curtidas), na ordem de produtos, que
# guarda o nome que o post mostra: o da IA, quando ele ficou no cartão do produto (P265 1). Vazio nos de antes, em
# que os dois são o mesmo (anuncios_do). O robô procura os produtos por ele (o refazer, o treino, os links).
# assinatura: a assinatura da imagem do vídeo da fonte (videos.assinatura_do_video): o mesmo vídeo não volta, nem noutro
# arquivo (P307). Vazia no vídeo de IA e nos de antes.
# narracao: no vídeo sem fala, a vez dele na medição da narração por voz de IA (P355 1): "voz" (foi com a narração) ou
# "musica" (foi sem ela, como antes); vazia no vídeo com fala, nos que ficaram fora da medição e nos de antes. O checkup
# compara as visualizações pelos dois (visualizacoes_shopee_video.comparar_a_narracao).
# em_uso: se o vídeo mostra o produto em uso ("1") ou parado ("0"), pela IA, no mesmo pedido do título
# (assistente.marca_do_em_uso); vazio sem a resposta dela e nos de antes. A análise de segunda compara as vendas dos
# dois tipos (posts_pelo_em_uso, P374 1). rosto: do mesmo jeito, se o rosto de alguém aparece no vídeo ("1") ou não
# ("0") (assistente.marca_do_rosto e posts_pelo_rosto).
# abertura: a vez do vídeo na medição da frase do começo (P390 1): "formula" (abriu com "Achei na Shopee" ou "POV:
# você") ou "hoje" (com a frase de curiosidade ou emoção de hoje); vazia no vídeo que ficou fora da medição (o de IA, a
# frase fora da fórmula ou que não apareceu) e nos de antes. O checkup compara as visualizações pelos dois
# (visualizacoes_shopee_video.comparar_a_abertura).
# destaques: quantos vídeos em destaque a página do produto do link tinha na escolha (destaques_shopee_video); vazia sem a
# contagem. Para comparar as vendas do produto com lugar com as dos outros.
# mostra: o que o vídeo mostra do produto, pela IA do título, para o comentário no vídeo (assistente.ler_resposta).
COLUNAS_NOVAS = ("fonte", "conferencia", "rotulo_ia", "mais_produtos", "itens", "capas", "chamada", "marca", "vistas",
                 "links_dos_produtos", "falhas_ao_postar", "outras_capas", "recusadas", "outra_cor", "tirar",
                 "trocado", "comentarios_proprios", "achado", "cor", "itens_do_video", "busca_do_link",
                 "postar_agora_em", "letras", "valor", "edicao", "nova_versao", "versao_de", "no_app_em",
                 "segundos_da_foto", "video_ia", "aprovado_por", "anuncios", "assinatura", "narracao", "em_uso",
                 "abertura", "rosto", "destaques", "mostra")


def _criar_tabela(con):
    con.execute("CREATE TABLE IF NOT EXISTS shopee_video_rascunhos ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, id_video TEXT, criado_em TEXT, estado TEXT, "
                "arquivo TEXT, print TEXT, link TEXT, produtos TEXT, titulo TEXT, comentario TEXT, "
                "aprovado_em TEXT, postar_em TEXT, postado_em TEXT, link_post TEXT, motivo TEXT, "
                "fonte TEXT, conferencia TEXT, rotulo_ia TEXT, mais_produtos TEXT, itens TEXT, capas TEXT)")
    existentes = {linha[1] for linha in con.execute("PRAGMA table_info(shopee_video_rascunhos)")}
    for coluna in COLUNAS_NOVAS:
        if coluna not in existentes:
            con.execute(f"ALTER TABLE shopee_video_rascunhos ADD COLUMN {coluna} TEXT")


def _momento(agora=None):
    return agora_br(agora).strftime("%Y-%m-%d %H:%M:%S")


def _linha_para_dict(linha):
    rascunho = dict(zip(COLUNAS, linha))
    rascunho["produtos"] = json.loads(rascunho["produtos"] or "[]")
    rascunho["mais_produtos"] = json.loads(rascunho["mais_produtos"] or "[]")
    rascunho["itens"] = json.loads(rascunho["itens"] or "[]")
    rascunho["capas"] = json.loads(rascunho["capas"] or "[]")
    rascunho["vistas"] = json.loads(rascunho["vistas"] or "[]")
    rascunho["links_dos_produtos"] = json.loads(rascunho["links_dos_produtos"] or "[]")
    rascunho["outras_capas"] = json.loads(rascunho["outras_capas"] or "[]")
    rascunho["recusadas"] = json.loads(rascunho["recusadas"] or "[]")
    rascunho["outra_cor"] = json.loads(rascunho["outra_cor"] or "[]")
    rascunho["tirar"] = json.loads(rascunho["tirar"] or "[]")
    rascunho["comentarios_proprios"] = json.loads(rascunho["comentarios_proprios"] or "[]")
    rascunho["itens_do_video"] = json.loads(rascunho["itens_do_video"] or "[]")
    rascunho["busca_do_link"] = json.loads(rascunho["busca_do_link"] or "{}")
    rascunho["edicao"] = json.loads(rascunho["edicao"] or "{}")
    rascunho["nova_versao"] = json.loads(rascunho["nova_versao"] or "{}")
    rascunho["video_ia"] = json.loads(rascunho["video_ia"] or "{}")
    rascunho["anuncios"] = json.loads(rascunho["anuncios"] or "[]")
    return rascunho


def listar(*estados):
    """Os rascunhos nesses estados, do mais velho para o mais novo."""
    with db.conexao() as con:
        _criar_tabela(con)
        marcas = ",".join("?" * len(estados))
        linhas = con.execute(f"SELECT {', '.join(COLUNAS)} FROM shopee_video_rascunhos "
                             f"WHERE estado IN ({marcas}) ORDER BY criado_em, id", estados).fetchall()
    return [_linha_para_dict(linha) for linha in linhas]


def pegar(ident):
    with db.conexao() as con:
        _criar_tabela(con)
        linha = con.execute(f"SELECT {', '.join(COLUNAS)} FROM shopee_video_rascunhos WHERE id = ?",
                            (ident,)).fetchone()
    return _linha_para_dict(linha) if linha else None


def atualizar(ident, **campos):
    for coluna in ("produtos", "mais_produtos", "itens", "capas", "vistas", "links_dos_produtos", "outras_capas",
                   "recusadas", "outra_cor", "tirar", "comentarios_proprios", "itens_do_video", "busca_do_link",
                   "edicao", "nova_versao", "video_ia", "anuncios"):
        if coluna in campos:
            campos[coluna] = json.dumps(campos[coluna], ensure_ascii=False)
    with db.conexao() as con:
        _criar_tabela(con)
        con.execute(f"UPDATE shopee_video_rascunhos SET {', '.join(f'{c} = ?' for c in campos)} WHERE id = ?",
                    (*campos.values(), ident))


def criar(id_video, agora=None):
    with db.conexao() as con:
        _criar_tabela(con)
        cursor = con.execute("INSERT INTO shopee_video_rascunhos (id_video, criado_em, estado) VALUES (?, ?, ?)",
                             (id_video, _momento(agora), "preparando"))
        return cursor.lastrowid


def apagar_registro(ident):
    with db.conexao() as con:
        _criar_tabela(con)
        con.execute("DELETE FROM shopee_video_rascunhos WHERE id = ?", (ident,))


def ids_usados(agora=None):
    """
    Os vídeos que o robô já usou ou pulou: não voltam. O que estava em análise na Shopee
    (MOTIVO_EM_ANALISE: o criador acabou de postar e ela ainda não liberou) fica de lado só no
    dia: a partir do dia seguinte volta a ser candidato e, já liberado, pode virar rascunho.
    Escolha do Rafael (02/11, P134): DECISOES.md, Shopee Vídeo.
    """
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    with db.conexao() as con:
        _criar_tabela(con)
        linhas = con.execute("SELECT id_video, estado, motivo, criado_em FROM shopee_video_rascunhos").fetchall()
    return {id_video for id_video, estado, motivo, criado_em in linhas
            if not (estado == "pulado" and motivo == MOTIVO_EM_ANALISE and (criado_em or "") < hoje)}


def onde_os_produtos_foram(agora=None):
    """
    {itemId: onde} dos produtos que ainda não voltam: o produto do vídeo dos rascunhos do robô esperando a aprovação e
    aprovados, o dos postados há menos de DIAS_ENTRE_O_MESMO_PRODUTO dias (o do link e o que foi ao post) e o dos vídeos
    do modo assistente marcados com Postei ✅ nesses dias. Os produtos a mais não contam. onde é o rótulo do lugar mais
    adiantado: o post do robô vale mais que o Postei ✅, que vale mais que o aprovado e o rascunho. (P166 1 e P307)
    E, sem prazo, os ditos_falsos.
    """
    desde = inicio_do_prazo(agora)
    rascunhos = listar("rascunho", "aprovado", "refazer", "postado")

    def do_robo(estado):
        # O editado que o robô refaz no app (P192 1) conta como aprovado. O postado conta pela hora do post (o de antes
        # da coluna, pela do rascunho).
        estados = (estado, "refazer") if estado == "aprovado" else (estado,)
        return (ONDE_JA_FOI[estado], [item for rascunho in rascunhos if rascunho["estado"] in estados
                                      and (estado != "postado"
                                           or (rascunho["postado_em"] or rascunho["criado_em"] or "") >= desde)
                                      for item in _itens_do_post(rascunho)])

    lugares = [do_robo("rascunho"), do_robo("aprovado"), (POSTEI_NO_ASSISTENTE, assistente.itens_postados(desde)),
               do_robo("postado"), (DITO_FALSO, ditos_falsos())]
    return {str(item): onde for onde, itens in lugares for item in itens if item}


def ditos_falsos():
    """
    Os números (itemId) dos produtos que não voltam mais: os fora de vez (replicas.fora) e os dos vídeos punidos como Contrafeito, menos
    os de recurso aceito. Sem conseguir ler, nenhum: nada aqui segura o robô.
    """
    try:
        itens = set(replicas.fora())
        for p in apelacoes.todas():
            if CONTRAFEITO in (p["tipo"] or "").casefold() and p["situacao"] not in (apelacoes.ACEITA, apelacoes.RETIRADA):
                rascunho = pegar(p["rascunho"]) if p["rascunho"] else None
                itens |= set(_itens_do_post(rascunho) if rascunho else [_mandado_punido(p["titulo"]).get("item")])
        return {str(item) for item in itens if item}
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Os produtos ditos falsos não foram lidos: {type(e).__name__}")
        return set()


def inicio_do_prazo(agora=None):
    """
    A hora de DIAS_ENTRE_O_MESMO_PRODUTO dias atrás ("AAAA-MM-DD HH:MM:SS"): o produto que foi ao ar depois dela, ou
    que teve um vídeo de IA gerado depois dela, ainda não volta (P307 e P312 1).
    """
    return (agora_br(agora) - timedelta(days=DIAS_ENTRE_O_MESMO_PRODUTO)).strftime("%Y-%m-%d %H:%M:%S")


def _itens_do_post(rascunho):
    """O produto do vídeo de um rascunho (o do link e o que foi ao post), sem os produtos a mais."""
    return list(rascunho["itens_do_video"]) + [item.get("item") for item in rascunho["itens"] if not item.get("a_mais")]


def video_do_produto(item):
    """
    O link do vídeo que o robô postou com este produto (itemId): o de mais visualizações e, no empate, o mais novo; ""
    sem nenhum. Conta só o produto do vídeo, e não o a mais, com o link guardado, sem punição e ainda no ar. É a prova em
    vídeo do Achadinho (DECISOES.md, Grupo Público e Achadinhos).
    """
    punidos = {p["rascunho"] for p in apelacoes.todas()}
    posts = [r for r in listar("postado") if r["link_post"] and r["id"] not in punidos
             and str(item) in {str(numero) for numero in _itens_do_post(r) if numero}
             and not interacoes.resultado_de(interacoes.marca_do_post(r["link_post"]), interacoes.TIPO_DO_REMOVIDO)]
    if not posts:
        return ""
    return max(posts, key=lambda r: ((r["vistas"][-1][1] or 0) if r["vistas"] else 0, r["postado_em"] or ""))["link_post"]


def produtos_ja_postados(agora=None):
    """
    Os números (itemId) dos produtos que ainda não voltam pela regra dos 7 dias (onde_os_produtos_foram), a do vídeo de
    IA; nos vídeos da fonte, o campeão volta antes (produtos_que_nao_voltam). (P166 1, P307 e P323 1)
    """
    return set(onde_os_produtos_foram(agora))


def _videos_dos_produtos(itens, agora=None):
    """
    {itemId: {"esperando", "dias"}} dos produtos (itens), como em onde_os_produtos_foram: "esperando", com um rascunho
    do robô esperando a aprovação ou aprovado; "dias", o dia de cada vídeo dele que foi ao ar nos últimos
    DIAS_ENTRE_O_MESMO_PRODUTO dias (os posts do robô e os Postei ✅ do assistente; o produto duas vezes no mesmo post
    conta um vídeo). Os produtos a mais não contam. (P323 1)
    """
    desde = inicio_do_prazo(agora)
    videos = {str(item): {"esperando": False, "dias": []} for item in itens}
    for rascunho in listar("rascunho", "aprovado", "refazer", "postado"):
        quando = rascunho["postado_em"] or rascunho["criado_em"] or ""
        for item in {str(item) for item in _itens_do_post(rascunho) if item} & set(videos):
            if rascunho["estado"] != "postado":
                videos[item]["esperando"] = True
            elif quando >= desde:
                videos[item]["dias"].append(quando[:10])
    for item, quando in assistente.postei_com_a_hora(desde):
        if str(item) in videos:
            videos[str(item)]["dias"].append(quando[:10])
    return videos


def campeoes_de_volta(agora=None, presos=None):
    """
    Os números (itemId) dos campeões que voltam hoje, antes dos 7 dias (P323 1): entre os que ainda não voltam (presos,
    os produtos_ja_postados, quando o chamador já os tem), os que venderam VENDAS_DO_CAMPEAO unidade ou mais pelos
    vídeos do Rafael (_vendidos_por_item), sem rascunho esperando a aprovação nem aprovado, sem vídeo hoje e com menos
    de VIDEOS_DO_CAMPEAO vídeos nos últimos dias. Um dos ditos_falsos, nunca. Sem as vendas lidas, nenhum: fica a regra
    dos 7 dias.
    """
    presos = produtos_ja_postados(agora) if presos is None else presos
    if not presos:
        return set()
    try:
        vendidos = _vendidos_por_item(agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] As vendas do produto campeão não foram lidas: {type(e).__name__}")
        return set()
    campeoes = {item for item in presos - ditos_falsos() if vendidos.get(item, 0) >= VENDAS_DO_CAMPEAO}
    if not campeoes:
        return set()
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    videos = _videos_dos_produtos(campeoes, agora)
    return {item for item in campeoes if not videos[item]["esperando"] and hoje not in videos[item]["dias"]
            and len(videos[item]["dias"]) < VIDEOS_DO_CAMPEAO}


def produtos_que_nao_voltam(agora=None):
    """
    Os números (itemId) dos produtos cujo vídeo da fonte ainda não volta, no robô e no assistente: os de
    produtos_ja_postados, menos os campeões que voltam hoje (campeoes_de_volta). (P307 e P323 1)
    """
    presos = produtos_ja_postados(agora)
    return presos - campeoes_de_volta(agora, presos)


def o_produto_volta(item, quem, agora=None):
    """
    Se o vídeo do produto (item) pode ir agora, no robô ou no assistente (quem): o que ainda não volta é anotado onde
    estava (anotar_onde_ja_foi), e o campeão que volta antes dos 7 dias, no registro dele (anotar_o_campeao). Sem o
    item, vai. (P307 e P323 1)
    """
    item = str(item or "")
    presos = produtos_ja_postados(agora)
    if not item or item not in presos:
        return True
    if item in campeoes_de_volta(agora, presos):
        anotar_o_campeao(item, quem, agora)
        return True
    anotar_onde_ja_foi(item, quem, agora)
    return False


def anotar_o_campeao(item, quem, agora=None):
    """
    Anota no registro o campeão que voltou antes dos 7 dias (P323 1): só o rótulo fixo, quem o deixou voltar ("robô" ou
    "assistente") e os números (as unidades vendidas pelos vídeos e os vídeos dele nos últimos dias). Nada aqui segura
    o robô.
    """
    try:
        vendidos = _vendidos_por_item(agora).get(str(item), 0)
        videos = len(_videos_dos_produtos({str(item)}, agora)[str(item)]["dias"])
        registro_processos.registrar(REGISTRO, PROCESSO_DO_CAMPEAO, "de volta",
                                     f"{quem}; {vendidos} vendido(s) e {videos} vídeo(s) em "
                                     f"{DIAS_ENTRE_O_MESMO_PRODUTO} dias", ok=None)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O campeão de volta não foi anotado: {type(e).__name__}")


def anotar_onde_ja_foi(item, quem, agora=None):
    """
    Anota no registro onde estava o produto do vídeo que ficou de lado por já ter sido postado: só o
    rótulo fixo (ONDE_JA_FOI, o Postei ✅ do assistente ou "em nenhum") e quem deixou o vídeo de lado
    ("robô" ou "assistente"). Nada aqui segura o robô.
    """
    try:
        onde = onde_os_produtos_foram(agora).get(str(item or ""), EM_NENHUM)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_JA_POSTADO, onde, quem, ok=None)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Onde estava o produto já postado não foi anotado: {type(e).__name__}")


def assinaturas_usadas():
    """
    As assinaturas (videos.assinatura_do_video) dos vídeos que o robô e o modo assistente já usaram: os rascunhos do
    robô, menos os pulados (o vídeo que ficou de lado não foi usado), e os vídeos mandados pelo assistente (P307).
    """
    with db.conexao() as con:
        _criar_tabela(con)
        do_robo = [linha[0] for linha in con.execute(
            "SELECT assinatura FROM shopee_video_rascunhos "
            "WHERE estado != 'pulado' AND COALESCE(assinatura, '') != ''")]
    return do_robo + assistente.assinaturas_mandadas()


def video_ja_usado(assinatura, usadas=None):
    """Se o vídeo dessa assinatura é o de um vídeo que o robô ou o assistente já usou (videos.mesmo_video; P307)."""
    if not assinatura:
        return False
    usadas = assinaturas_usadas() if usadas is None else usadas
    return any(videos.mesmo_video(assinatura, outra) for outra in usadas)


def assinatura_do(video):
    """A assinatura da imagem do arquivo do vídeo, ou "" quando ela não sai (o vídeo segue, como antes; P307)."""
    try:
        return videos.assinatura_do_video(video["arquivo"]) or ""
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A assinatura do vídeo não saiu: {type(e).__name__}")
        return ""


def item_do_video(video):
    """O número (itemId) do produto do link do vídeo, pela API de afiliado; "" quando ela não diz."""
    try:
        produtos, _ = asyncio.run(assistente.produtos_do_link(video["link"]))
    except Exception:
        return ""
    return str((produtos[0] if produtos else {}).get("item") or "")


# --- Histórico das tentativas (tabela shopee_video_tentativas) ---
# Cada coisa que o robô tenta (rascunho, postar, apagar, treino) e como terminou, com o
# passo em que parou. O Rafael vê em Histórico do Robô 📋, recebe o aviso do rascunho que
# não saiu e o resumo das 22h; o diagnóstico do servidor, que é público, conta só os
# resultados e os passos, nunca o produto nem o motivo. Decisão do Rafael: DECISOES.md,
# Shopee Vídeo. Fica 3 dias no banco, como todo registro de processo (DECISOES.md,
# Trabalho com o Claude).
DIAS_DO_HISTORICO = 3
# As tentativas de cada dia por ação e resultado, por DIAS_DA_CONTAGEM dias (o histórico guarda
# só 3): a medição dos produtos a mais (P73) olha 7 dias.
CHAVE_TENTATIVAS_POR_DIA = "shopee_video_tentativas_por_dia"
DIAS_DA_CONTAGEM = 30
LINHAS_DO_HISTORICO = 12
# O passo em que parou, achado no motivo (as frases fixas do robô e do postador). A
# ordem importa: o primeiro trecho que aparece no motivo decide.
PASSOS = (
    ("a API da Shopee negou a lista de produtos", "busca negada pela Shopee"),
    ("vídeo de IA:", "vídeo de IA no Flow"),
    ("fixar no perfil:", "fixar no perfil"),
    ("a tela do celular está apagada", "tela do celular apagada"),
    ("a tela do celular não acendeu", "tela do celular apagada"),
    ("a tela de bloqueio está na frente", "tela de bloqueio"),
    ("suspensa pela Shopee", "conta suspensa pela Shopee"),
    ("rodada foi interrompida", "rodada interrompida"),
    ("a API da Shopee negou a busca", "busca negada pela Shopee"),
    ("não está respondendo", "app travado"),
    ("edição do vídeo não saiu", "edição do vídeo"),
    ("bebida alcoólica só vai", "edição do vídeo"),
    ("bebida alcoólica em espera", "bebida alcoólica em espera"),
    ("depois do Feito", "anexar o produto"),
    ("efeitos na edição", "efeitos na edição"),
    # O caminho até o Perfil em Shopee Vídeo (CAMINHO_PERFIL), o mesmo do post, do rascunho, do
    # treino e da Saúde: antes do "Criadores & Afiliados" da limpeza dos favoritos.
    ("a tela não mostrou Criadores & Afiliados", "navegar no app"),
    ("a tela não mostrou Conta", "navegar no app"),
    ("a tela não mostrou Perfil em Shopee Vídeo", "navegar no app"),
    ("a tela não mostrou Postar vídeo", "navegar no app"),
    ("não casaram com a grade", "visualizações na grade"),
    ("Meus Favoritos", "descurtir em Meus Favoritos"),
    ("busca pela foto", "busca pela foto"),
    ("câmera da busca", "busca pela foto"),
    ("Criadores & Afiliados", "descurtir em Meus Favoritos"),
    ("de férias", "loja de férias"),
    ("está esgotado", "produto esgotado"),
    ("notificação do comentário", "achar a notificação"),
    ("vídeo do post não abriu", "abrir o vídeo do post"),
    ("painel de comentários", "abrir os comentários"),
    ("comentário não está", "achar o comentário"),
    ("Responder", "tocar em Responder"),
    ("IA não escreveu", "texto da IA"),
    ("campo de comentar", "abrir o campo de comentar"),
    ("campo de escrever", "escrever o texto"),
    ("botão de enviar", "enviar"),
    ("resposta não", "conferir a resposta"),
    ("envio do comentário", "esperar o envio"),
    ("comentário não apareceu", "conferir o comentário"),
    ("coração do vídeo do feed", "curtir no feed"),
    ("Centro do criador", "achar a Saúde no Centro do criador"),
    ("Permitir a reutilização", "chave de reutilização"),
    ("Rótulo de IA", "rótulo de IA"),
    ("Saúde do Vídeo não abriu", "abrir a Saúde do Vídeo"),
    ("sem o número do Ponto", "ler os pontos de penalidade"),
    ("em análise na Shopee", "vídeo em análise"),
    ("sem oferta de afiliado", "oferta de afiliado"),
    ("menos que o mínimo por venda", "valor por venda"),
    ("já foi postado", "produto já postado"),
    ("mesmo vídeo", "mesmo vídeo"),
    ("fora do tempo da Shopee", "tempo do vídeo"),
    ("cheio de defeitos", "defeitos da origem"),
    ("o link não diz o produto", "achar o produto do link"),
    ("violação", "diretrizes da Shopee"),
    ("não devolveu o título", "título da IA"),
    # A janela do produto (P265 1), antes do "a IA": a parada das 06:54 de 24/11/2026 no nome da IA saiu no checkup
    # como "conferência da IA".
    ("nome da IA", "nome do produto"),
    ("lista de cupons", "lista de cupons"),
    ("a IA", "conferência da IA"),
    ("Ver Produtos", "Ver Produtos"),
    ("foi removido", "vídeo removido"),
    ("coração", "curtir o produto"),
    ("curtido", "curtir o produto"),
    ("não está na página", "curtir o produto"),
    ("galeria", "escolher o vídeo na galeria"),
    ("rascunho aberto", "abrir o rascunho"),
    ("nenhum rascunho salvo", "abrir o rascunho"),
    ("legenda", "escrever o título"),
    ("título", "escrever o título"),
    ("toquei em Rascunhos", "salvar em Rascunhos"),
    ("produto a mais", "anexar o produto"),
    ("Adicionar", "anexar o produto"),
    ("não está na lista", "anexar o produto"),
    ("tela final", "conferir a tela final"),
    ("Postar", "postar"),
    ("Excluir", "apagar o rascunho"),
    ("verificação", "verificação da Shopee"),
    ("desconectado", "celular desconectado"),
    ("nenhum vídeo", "vídeo da fonte"),
    ("sem oferta", "oferta de afiliado"),
    ("não consegui voltar", "navegar no app"),
    ("não achei", "navegar no app"),
    ("erro", "erro inesperado"),
)
SIMBOLOS = {"salvo": "✅", "postado": "📤", "apagado": "🗑️", "pulado": "⏭️", "de lado": "↪️", "parou": "⚠️", "erro": "❌",
            "verificação": "🧩", "suspensa": "⛔", "sem vídeo": "📭", "treino ok": "🧭", "treino parou": "🧭",
            "saúde lida": "🩺", "respondido": "💬", "comentado": "❤️", "curtido": "👍", "descurtido": "💔",
            "refeito": "✏️", "pronto": "🎞️", "descartado": "🚫"}
NOMES_DAS_ACOES = {"rascunho": "Rascunho", "postar": "Postagem", "apagar": "Apagar rascunho",
                   "refazer": "Refazer rascunho editado",
                   "treino": "Testar Caminho", "rodada": "Rodada", "saude": "Saúde do Vídeo",
                   "responder": "Resposta a comentário", "feed": "Feed (Para você)",
                   "comentar_post": "Comentário no post", "post_antigo": "Comentário em post antigo",
                   "live": "Mensagem em live", "destaques": "Vídeos em Destaque dos produtos",
                   "descurtir": "Limpeza dos favoritos (4h)", "video_ia": "Vídeo de IA do dia (Flow)"}
# Como o resultado aparece para o Rafael no resumo das 22h e no Histórico (no banco fica o
# resultado de sempre, que o checkup conta). Pedido do Rafael (25/10): DECISOES.md, Shopee Vídeo.
NOMES_DOS_RESULTADOS = {"descurtido": "limpeza dos favoritos", "curtido": "curtido, sem comentário"}


def _criar_tabela_tentativas(con):
    # O vídeo de cada tentativa do rascunho (o id da fonte): o checkup conta se o vídeo que parou no anexar
    # voltou numa rodada seguinte e virou rascunho (P182 1 e P216 1); o produto anotado muda com a troca de loja.
    con.execute("CREATE TABLE IF NOT EXISTS shopee_video_tentativas ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, momento TEXT, acao TEXT, resultado TEXT, "
                "passo TEXT, motivo TEXT, produto TEXT, video TEXT)")
    if "video" not in {linha[1] for linha in con.execute("PRAGMA table_info(shopee_video_tentativas)")}:
        con.execute("ALTER TABLE shopee_video_tentativas ADD COLUMN video TEXT")


def passo_do_motivo(motivo):
    """Em que passo o robô parou, em poucas palavras, a partir do motivo."""
    texto = str(motivo or "").casefold()
    if not texto:
        return ""
    return next((passo for trecho, passo in PASSOS if trecho.casefold() in texto), "outro")


def registrar_tentativa(acao, resultado, motivo="", produto="", agora=None, video=""):
    """
    Guarda uma tentativa no histórico (video: o id da fonte, nas do rascunho); as com mais de DIAS_DO_HISTORICO
    dias saem.
    """
    try:
        with db.conexao() as con:
            _criar_tabela_tentativas(con)
            con.execute("INSERT INTO shopee_video_tentativas (momento, acao, resultado, passo, motivo, produto, video) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (_momento(agora), acao, resultado, passo_do_motivo(motivo), str(motivo or ""),
                         str(produto or ""), str(video or "")))
            corte = _momento(agora_br(agora) - timedelta(days=DIAS_DO_HISTORICO))
            con.execute("DELETE FROM shopee_video_tentativas WHERE momento < ?", (corte,))
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Tentativa não entrou no histórico: {type(e).__name__}")
    _contar_no_dia(acao, resultado, agora)


def _contar_no_dia(acao, resultado, agora=None):
    """Mais uma tentativa com essa ação e esse resultado no dia (só a contagem, sem o motivo)."""
    dia = agora_br(agora).strftime("%Y-%m-%d")
    corte = (agora_br(agora) - timedelta(days=DIAS_DA_CONTAGEM)).strftime("%Y-%m-%d")

    def contar(dados):
        for velho in [d for d in dados if d < corte]:
            dados.pop(velho)
        do_dia = dados.setdefault(dia, {})
        do_dia[f"{acao}: {resultado}"] = do_dia.get(f"{acao}: {resultado}", 0) + 1

    db.atualizar_config(CHAVE_TENTATIVAS_POR_DIA, contar)


def tentativas_desde(desde):
    """As tentativas a partir de desde ("AAAA-MM-DD HH:MM:SS"), da mais nova para a mais velha."""
    with db.conexao() as con:
        _criar_tabela_tentativas(con)
        linhas = con.execute("SELECT momento, acao, resultado, passo, motivo, produto, COALESCE(video, '') "
                             "FROM shopee_video_tentativas WHERE momento >= ? ORDER BY id DESC", (desde,)).fetchall()
    return [dict(zip(("momento", "acao", "resultado", "passo", "motivo", "produto", "video"), linha)) for linha in linhas]


def _ultimas_24h(agora=None):
    return tentativas_desde(_momento(agora_br(agora) - timedelta(hours=24)))


def _produto_do_video(video):
    return ps.nome_do_produto(video) or ("vídeo com vários produtos (Ver Produtos)" if video.get("de_video") else "")


def _contagem(lista):
    """"✅ 1 salvo | ⏭️ 3 pulado" com o que aconteceu, na ordem de SIMBOLOS."""
    contas = {}
    for tentativa in lista:
        contas[tentativa["resultado"]] = contas.get(tentativa["resultado"], 0) + 1
    return " | ".join(f"{SIMBOLOS.get(r, '•')} {contas[r]} {NOMES_DOS_RESULTADOS.get(r, r)}"
                      for r in SIMBOLOS if r in contas)


def texto_historico(agora=None):
    """A tela do Histórico do Robô 📋: as tentativas das últimas 24 h, da mais nova para a mais velha."""
    lista = _ultimas_24h(agora)
    if not lista:
        return "📋 <b>Histórico do Robô</b>\n\nNenhuma tentativa nas últimas 24 h."
    linhas = ["📋 <b>Histórico do Robô</b> (últimas 24 h)", _contagem(lista), ""]
    for t in lista[:LINHAS_DO_HISTORICO]:
        quando = datetime.strptime(t["momento"], "%Y-%m-%d %H:%M:%S").strftime("%d/%m %H:%M")
        linhas.append(f"{SIMBOLOS.get(t['resultado'], '•')} <b>{quando}</b> · "
                      f"{NOMES_DAS_ACOES.get(t['acao'], t['acao'])}: "
                      f"{html.escape(NOMES_DOS_RESULTADOS.get(t['resultado'], t['resultado']))}")
        if t["produto"]:
            linhas.append(f"   🛍️ {html.escape(t['produto'][:80])}")
        if t["motivo"]:
            linhas.append(f"   📍 {html.escape(t['passo'])}: {html.escape(t['motivo'][:120])}")
    if len(lista) > LINHAS_DO_HISTORICO:
        linhas.append(f"\n… e mais {len(lista) - LINHAS_DO_HISTORICO} tentativa(s) antes destas.")
    return "\n".join(linhas)


def motivo_da_espera(config, agora=None):
    """Por que um aprovado já na hora de ir ao ar ainda não saiu (o que o o_que_fazer segura agora)."""
    if config["robo_pausado"]:
        return "a Postagem está pausada"
    if suspensa(config, agora):
        return f"conta suspensa pela Shopee até {quando_acaba(suspenso_ate(config))}"
    if na_hora_do_descurtir(agora) and descurtir_pendente(agora):
        return f"às {HORA_DO_DESCURTIR}h a limpeza dos favoritos vem primeiro; acabada, ele posta"
    if not no_horario_do_robo(config, agora):
        return "fora do Horário do Robô"
    return "sai numa das próximas rodadas (a cada 15 min)"


def texto_da_fila(config=None, agora=None):
    """
    A tela da Fila de Rascunhos 🗂️: os rascunhos esperando a aprovação do Rafael e os
    aprovados, com a hora prevista de ir ao ar e, para o que já passou da hora, por que ainda
    não saiu. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    """
    config = config or ler_config()
    agora_txt = _momento(agora)

    def produto(r):
        nomes = r["produtos"] or []
        return html.escape((nomes[0] if nomes else r["titulo"] or "?")[:70]) + (
            f" (+{len(nomes) - 1})" if len(nomes) > 1 else "")

    def curta(texto):
        return f"{texto[8:10]}/{texto[5:7]} às {texto[11:16]}" if texto and len(texto) >= 16 else "?"

    linhas = ["🗂️ <b>Fila de Rascunhos</b>", ""]
    pendentes = esperando_aprovacao()
    linhas.append(f"📝 <b>Esperando a sua aprovação ({len(pendentes)})</b>")
    linhas += [f"• {produto(r)}\n   salvo em {curta(r['criado_em'])}" for r in pendentes] or ["nenhum"]
    aprovados = sorted(listar("aprovado"), key=lambda r: (r["postar_em"] or "", r["id"]))
    linhas += ["", f"✅ <b>Aprovados, esperando ir ao ar ({len(aprovados)})</b>"]
    espera = motivo_da_espera(config, agora)
    for r in aprovados:
        linhas.append(f"• {produto(r)}\n   posta por volta de {curta(r['postar_em'])}")
        if postando_agora(r, agora):
            linhas.append(f"   🚀 postando agora (você pediu às {r['postar_agora_em'][11:16]})")
        falhas = int(r.get("falhas_ao_postar") or 0)
        if falhas:
            # O post que não saiu e vai ser tentado de novo (P99).
            linhas.append(f"   🔁 não saiu {falhas} vez(es) ({html.escape(r['motivo'] or '?')}); tento de novo "
                          f"(tentativa {falhas + 1} de {TENTATIVAS_DE_POSTAR})")
        if r["postar_em"] and r["postar_em"] <= agora_txt:
            linhas.append(f"   ⏳ já passou da hora: {html.escape(espera)}")
    if not aprovados:
        linhas.append("nenhum")
    # Os editados (Editar ✏️) e aprovados que o robô refaz no celular antes de ganhar a hora (P192 1).
    refazer = listar("refazer")
    if refazer:
        linhas += ["", f"✏️ <b>Editados, esperando o robô refazer no celular ({len(refazer)})</b>"]
        linhas += [f"• {produto(r)}" + (f"\n   🔁 não saiu {r['falhas_ao_postar']} vez(es) "
                                        f"({html.escape(r['motivo'] or '?')}); tento de novo"
                                        if int(r.get("falhas_ao_postar") or 0) else "") for r in refazer]
    if pendentes or aprovados:
        linhas.append("")
    if pendentes:
        linhas.append("Para aprovar ou recusar: Rascunhos do Robô 📝.")
    if aprovados:
        linhas.append("Para postar já um aprovado: Aprovados para Postar ⏳.")
    return "\n".join(linhas)


# A parada que já deu certo depois, no resumo das 22h: a contagem é das últimas 24 h, e a leitura da Saúde que parou às 8h02 de
# 01/01/2027 e saiu às 8h47 chegou à noite como "1 parou", sem dizer que já estava resolvida (pergunta do Rafael: DECISOES.md,
# Shopee Vídeo).
DERAM_CERTO = ("salvo", "postado", "apagado", "treino ok", "saúde lida", "respondido", "comentado", "curtido", "descurtido",
               "refeito", "pronto")


def deu_certo_depois(lista, k):
    """
    A hora ("08:47") em que o que parou na tentativa k da lista (da mais nova para a mais velha) deu certo depois, ou "": a mesma
    tarefa e, quando a tentativa é de um vídeo ou de um produto, com o mesmo vídeo ou o mesmo produto.
    """
    parada = lista[k]
    de_quem = next((campo for campo in ("video", "produto") if parada[campo]), "acao")
    certa = next((t for t in reversed(lista[:k]) if t["resultado"] in DERAM_CERTO and t["acao"] == parada["acao"]
                  and t[de_quem] == parada[de_quem]), None)
    return certa["momento"][11:16] if certa else ""


def texto_resumo(agora=None):
    """
    O resumo das 22h: o que o robô fez nas últimas 24 h, onde parou e o que já deu certo depois (deu_certo_depois). None sem
    nenhuma tentativa e no dia em que ele só leu a Saúde do Vídeo (a pausa do curso) e nada espera a aprovação: não há o que
    contar.
    """
    lista = _ultimas_24h(agora)
    if not lista or (all(t["resultado"] == "saúde lida" for t in lista) and not esperando_aprovacao()):
        return None
    problemas = {}
    for k, t in enumerate(lista):
        if t["resultado"] in ("pulado", "parou", "erro", "verificação", "sem vídeo", "treino parou"):
            problemas.setdefault(t["passo"] or "outro", []).append((t["momento"][11:16], deu_certo_depois(lista, k)))
    linhas = ["🤖 <b>Resumo do Robô da Shopee Vídeo</b> (últimas 24 h)", "", _contagem(lista)]
    if problemas:
        linhas += ["", "<b>Onde parou</b>"]
    for passo, vezes in sorted(problemas.items(), key=lambda p: -len(p[1])):
        certas = [certa for _parou, certa in vezes if certa]
        if certas and len(vezes) == 1:
            como = f"parou às {vezes[0][0]}, deu certo às {certas[0]} ✅"
        else:
            como = f"{len(vezes)}×" + (f", {len(certas)} {'deram' if len(certas) > 1 else 'deu'} certo depois ✅" if certas else "")
        linhas.append(f"• {html.escape(passo)}: {como}")
    linhas += ["", f"📝 Esperando a sua aprovação: <b>{len(esperando_aprovacao())}</b>",
               "Detalhes: Robô Automático 🤖 → Histórico do Robô 📋."]
    return "\n".join(linhas)


def aviso_rascunho_nao_saiu(config, agora=None):
    """
    O fim do "começando um rascunho" quando o rascunho do plano não sai: o produto, o
    passo em que parou, o motivo e quando o robô tenta de novo.
    """
    ultima = (tentativas_desde(_momento(agora_br(agora) - timedelta(hours=1))) or [{}])[0]
    estado = estado_do_dia(config, agora)
    video = f"vídeo {estado.get('videos', 1)} de {VIDEOS_POR_HORARIO}"
    if estado.get("repetir") and estado.get("tentativas", 0) > TENTATIVAS_A_MAIS:
        proxima = f"Tento de novo na próxima rodada (em até 15 min), com outro vídeo: {video}."
    elif estado.get("repetir"):
        feita = TENTATIVAS_A_MAIS - estado.get("tentativas", 0) + 1
        proxima = (f"Tento de novo na próxima rodada (em até 15 min): tentativa {feita + 1} de "
                   f"{TENTATIVAS_A_MAIS + 1} do {video}.")
    else:
        futuros = [h for h in estado.get("horarios", []) if h > agora_br(agora).strftime("%H:%M")]
        volta = estado.get("volta_do_horario")
        proxima = (f"As tentativas deste horário acabaram: ele volta às {volta}, hoje mesmo." if volta
                   else f"As tentativas deste horário acabaram. Próximo horário do plano: {futuros[0]}." if futuros
                   else "As tentativas deste horário acabaram, e hoje não há mais horários: amanhã tem plano novo.")
    return ("⏭️ Robô da Shopee Vídeo: o rascunho não saiu.\n\n"
            f"🛍️ Produto: {ultima.get('produto') or '—'}\n"
            f"📍 Parou em: {ultima.get('passo') or 'outro'}\n"
            f"❓ Motivo: {ultima.get('motivo') or '—'}\n\n"
            f"🔁 {proxima}\n\n"
            "Tudo o que o robô tentou: Robô Automático 🤖 → Histórico do Robô 📋.")


def esperando_aprovacao():
    return listar("rascunho")


# A aprovação dos rascunhos (pedido do Rafael, 18/11): ligada, o padrão, todo rascunho espera o Aprovar dele em
# Rascunhos do Robô 📝 (P227); desligada no painel (Robô Automático 🤖 → Aprovação 👍), o robô aprova sozinho cada
# rascunho novo logo depois de salvar, e ele vai ao ar como depois do Aprovar (espalhar_os_aprovados). O aprovado
# sozinho que não vai ao ar em TENTATIVAS_DE_POSTAR tentativas é recusado sozinho, com a aprovação ainda desligada
# (P254 3); o que o Rafael aprovou, o refazer que não deu certo e o recusado que não saiu do celular voltam para ele.
# Pedido do Rafael (18/11/2026) e P254 3: DECISOES.md, Shopee Vídeo.
PROCESSO_DA_APROVACAO = "aprovação dos rascunhos"
# Quem aprovou (coluna aprovado_por): o robô, sozinho (aprovar_sozinho e o Aprovar Também os que Esperam do painel).
APROVADO_PELO_ROBO = "robô"


def aprovacao_ligada(config=None):
    """Os rascunhos esperam o Aprovar do Rafael? Ligada até ele desligar no painel (pedido de 18/11)."""
    config = ler_config() if config is None else config
    return bool(config.get("robo_aprovacao", True))


def aprovar_sozinho(ident, agora=None):
    """
    O rascunho recém-salvo com a aprovação desligada: o robô aprova por ele, e o rascunho ganha a hora de ir ao ar
    como no Aprovar (aprovar). Devolve essa hora.
    """
    quando = aprovar(ident, agora, por=APROVADO_PELO_ROBO)
    registro_processos.registrar(REGISTRO, PROCESSO_DA_APROVACAO, "aprovado sozinho", "aprovação desligada", ok=True)
    return quando


# O aprovado que o Rafael mandou postar no Postar Agora 🚀 sai de Aprovados para Postar ⏳ enquanto o
# robô o posta: tocar de novo nele só repetiria o pedido. O pedido que acaba sem o post limpa a marca
# (o robô e o painel), e ele volta à lista; a marca vale no máximo ESPERA_DO_POSTAR_AGORA, para o
# aprovado não sumir de vez se a rodada morrer. Pedido do Rafael (vídeo de 07/11, 00:59): DECISOES.md,
# Shopee Vídeo.
ESPERA_DO_POSTAR_AGORA = timedelta(seconds=MAXIMO_DA_RODADA + 10 * 60)


def postando_agora(rascunho, agora=None):
    """Se o aprovado está sendo postado agora pelo Postar Agora 🚀 (postar_agora_em recente)."""
    marca = (rascunho or {}).get("postar_agora_em")
    return bool(marca) and marca > _momento(agora_br(agora) - ESPERA_DO_POSTAR_AGORA)


def aprovados_na_fila(agora=None):
    """
    Os aprovados que ainda não foram ao ar, pela hora de postar, fora os que o Postar Agora 🚀 está
    postando: a lista de Aprovados para Postar ⏳.
    """
    return sorted((r for r in listar("aprovado") if not postando_agora(r, agora)),
                  key=lambda r: (r["postar_em"] or "", r["id"]))


def horarios_espalhados(quantos, config, agora=None, ultimo="", sorteio=random):
    """
    Os horários dos próximos `quantos` aprovados, em ordem: o 1º daqui a poucos minutos (ESPERA_DA_PRIMEIRA) ou, com um post há pouco
    (ultimo), depois do espaço, e os outros pelo resto do Horário do Robô, com o maior espaço que couber (INTERVALO_DAS_POSTAGENS). O
    que não cabe no dia sai no seguinte, desde o começo do horário. Na hora do descurtir, o post espera a limpeza acabar (o_que_fazer,
    P161 1). Decisões do Rafael: DECISOES.md, Shopee Vídeo.
    """
    momento = agora_br(agora)
    inicio, fim = janela_do_robo(config)
    menor, maior = INTERVALO_DAS_POSTAGENS
    anterior = datetime.strptime(ultimo, "%Y-%m-%d %H:%M:%S").replace(tzinfo=momento.tzinfo) if ultimo else None
    dia, saida = momento.replace(hour=0, minute=0, second=0, microsecond=0), []

    def espaco(de, ate, partes):
        return max(menor, min(maior, (ate - de).total_seconds() / 60 / max(1, partes)))
    while len(saida) < quantos:
        faltam = quantos - len(saida)
        acaba = dia + timedelta(hours=fim)
        limite = acaba - timedelta(minutes=FOLGA_DO_FIM)
        primeiro = max(dia + timedelta(hours=inicio), momento) + timedelta(minutes=sorteio.randint(*ESPERA_DA_PRIMEIRA))
        if anterior:
            primeiro = max(primeiro, anterior + timedelta(minutes=espaco(anterior, limite, faltam)))
        if primeiro < acaba:
            entre = espaco(primeiro, limite, faltam - 1)
            quando = primeiro
            while len(saida) < quantos and (quando == primeiro or quando <= limite + timedelta(seconds=30)):
                saida.append(_momento(quando))
                quando += timedelta(minutes=entre)
        dia += timedelta(days=1)
    return saida


def postou_ha_pouco(agora=None):
    """O último post saiu há menos de ESPACO_MINIMO? Aí o aprovado atrasado espera (o_que_fazer)."""
    ultimo = max((r["postado_em"] for r in listar("postado") if r["postado_em"]), default="")
    return bool(ultimo) and ultimo > _momento(agora_br(agora) - timedelta(minutes=ESPACO_MINIMO))


def aprovar(ident, agora=None, por=""):
    """
    O Rafael aprovou no bot: o rascunho ganha a hora de ir ao ar. Devolve essa hora. Com a nova versão do
    Editar ✏️, o robô primeiro refaz o rascunho no app com ela ("refazer", P192 1), e a hora de ir ao ar sai
    quando ele estiver refeito: devolve None. por: APROVADO_PELO_ROBO quando o robô aprova sozinho; vazio, o Rafael
    (o Aprovar dele num aprovado sozinho que voltou tira a marca).
    """
    rascunho = pegar(ident)
    arquivo = ((rascunho or {}).get("nova_versao") or {}).get("arquivo")
    if arquivo and os.path.exists(arquivo):
        atualizar(ident, estado="refazer", aprovado_em=_momento(agora), postar_em=None, falhas_ao_postar="0",
                  postar_agora_em=None, motivo="", aprovado_por=por)
        return None
    atualizar(ident, estado="aprovado", aprovado_em=_momento(agora), postar_em=None, falhas_ao_postar="0",
              postar_agora_em=None, aprovado_por=por)
    espalhar_os_aprovados(ler_config(), agora)
    return (pegar(ident) or {}).get("postar_em")


def recusar(ident, agora=None):
    """
    O Rafael recusou: o robô apaga o rascunho do app numa próxima rodada, e o vídeo não volta. O de hoje
    abre mais um horário hoje, para outro rascunho (P235 1). Devolve o que repor_o_recusado devolve.
    """
    rascunho = pegar(ident)
    atualizar(ident, estado="recusado", aprovado_em=_momento(agora))
    return repor_o_recusado(rascunho, agora) if rascunho else ("", RECUSADO_DE_OUTRO_DIA)


def o_que_fazer(config, agora=None):
    """
    A tarefa desta rodada: ("descurtir", None) (tudo em Meus Favoritos, a 1ª coisa do dia, às 4h:
    enquanto ela não acaba, nessa hora só ela), ("treino", None), ("apagar", id), ("postar", id),
    ("saude", None) (a Saúde do Vídeo, uma vez por dia e de hora em hora depois do Já recorri),
    ("video_ia", None) (o vídeo de IA do dia no Google Flow, P232 1: video_de_ia_pendente),
    ("rascunho", None), ("responder", None) (os comentários dos vídeos, 3 vezes por dia,
    respostas_pendentes), ("live", None) (a mensagem numa live, pela faixa do painel, P266), ("feed", None)
    (um vídeo do feed, espalhados pelo dia, P152),
    ("comentar_post", id) (o comentário de depois do post que volta, ou o link do post que não
    saiu e é buscado de novo, link_do_post_pendente), ("post_antigo", id) (o
    comentário do dia num post antigo), ("destaques", None) (nas folgas, os Vídeos em Destaque dos produtos dos
    próximos vídeos, destaques_por_contar) ou None. Sem hora marcada: cada uma sai na 1ª rodada em que
    pode, e a seguinte vem na rodada depois (P161 1). Gasta o horário do plano, ou uma tentativa a
    mais do rascunho que falhou, quando escolhe um rascunho.
    """
    if na_hora_do_descurtir(agora):
        if descurtir_pendente(agora):
            # A limpeza é a 1ª coisa do dia (P25); acabada, o resto da hora fica livre (P161 1).
            return "descurtir", None
        if not no_horario_do_robo(config, agora):
            # Fora do Horário do Robô, a rodada das 4h só vem pela limpeza.
            return None
    # Na suspensão a Shopee fecha o Postar vídeo: o treino, o preparo e a postagem, que
    # passam por ele, esperam o fim. O resto segue: a limpeza dos favoritos, apagar o
    # recusado, a Saúde do Vídeo, as respostas e o feed. Pedido do Rafael (25/10): DECISOES.md.
    sem_postar = suspensa(config, agora)
    if treino_da_semana_pendente(agora) and not sem_postar:
        return "treino", None
    recusados = listar("recusado")
    if recusados:
        return "apagar", recusados[0]["id"]
    postar = not sem_postar
    agora_txt = _momento(agora)
    aprovados = listar("aprovado")
    prontos = [r for r in aprovados if r["postar_em"] and r["postar_em"] <= agora_txt]
    if postar and prontos and postou_ha_pouco(agora):
        # Dois posts nunca saem colados (na volta do celular, com o robô fora do ar): os
        # aprovados que esperavam ganham horário novo, espalhados como na aprovação.
        # Pedido do Rafael (01/11): DECISOES.md, Shopee Vídeo.
        remarcar_aprovados(config, agora)
        aprovados = listar("aprovado")
        prontos = [r for r in aprovados if r["postar_em"] and r["postar_em"] <= agora_txt]
    if postar and prontos:
        return "postar", min(prontos, key=lambda r: r["postar_em"])["id"]
    # O comentário de depois do post que não saiu (o vídeo ainda em análise) volta com o post, e o
    # link do post que não saiu também é buscado de novo (P148 2).
    pendente = (link_do_post_pendente(agora) or comentario_do_post_pendente(agora)) if postar else None
    if pendente:
        return "comentar_post", pendente["id"]
    # Um aprovado vai ao ar antes da próxima rodada: nada de tarefa longa (Saúde, rascunho,
    # respostas, feed), que seguraria o celular na hora do post. Escolha do Rafael (P30).
    logo = _momento(agora_br(agora) + ANTES_DO_POST)
    if postar and any(r["postar_em"] and agora_txt < r["postar_em"] <= logo for r in aprovados):
        return None
    # O rascunho editado (Editar ✏️) e aprovado é refeito no app antes de ganhar a hora de ir ao ar (P192 1).
    refazer = listar("refazer")
    if postar and refazer:
        return "refazer", refazer[0]["id"]
    # A limpeza das 4h que não terminou volta no mesmo dia (P137).
    if limpeza_fora_da_hora_pendente(agora):
        return "descurtir", None
    if saude_do_dia_pendente(agora) or saude_pedida_pelo_recurso(agora):
        return "saude", None
    # O vídeo de IA do dia vem antes do rascunho que vai usá-lo (P232 1).
    if postar and video_de_ia_pendente(config, agora):
        return "video_ia", None
    # O vídeo do próximo rascunho com o Claude (P434 1 e P443 1): o horário espera a edição dele, até o prazo.
    if postar and not esperando_o_claude(agora) and (consumir_horarios(config, agora)
                                                       or repetir_o_que_falhou(config, agora)):
        return "rascunho", None
    # As respostas e o comentário do dia num post antigo (P148 2), durante o dia (P161 1).
    if respostas_pendentes(agora):
        return "responder", None
    antigo = post_antigo_pendente(agora)
    if antigo:
        return "post_antigo", antigo["id"]
    # A mensagem do dia numa live de outro criador (P266), espalhadas pelo Horário do Robô como o feed.
    if live_pendente(agora):
        return "live", None
    if feed_pendente(agora):
        return "feed", None
    # Sem mais nada a fazer, a contagem dos Vídeos em Destaque que a escolha do próximo vídeo olha.
    if postar and destaques_por_contar(config, agora):
        return "destaques", None
    return None


# --- Toques no celular ---

def pausa(segundos):
    """Espera com uns segundos a mais sorteados: toque em ritmo de máquina denuncia robô."""
    time.sleep(segundos + random.uniform(0.5, 2.5))


# O painel do Android (a cortina que desce do alto da tela, com o Wi-Fi, o Bluetooth e a lanterna)
# aberto por cima do app esconde a Shopee inteira: a leitura da tela traz só ele. Às 23:39 de
# 02/11 ele estava aberto no Motorola na volta do celular, e o post parou sem ver o Conta embaixo.
# O voltar fecha o painel sem mexer no app; as peças abaixo só existem com ele aberto.
PECAS_DO_PAINEL_DO_ANDROID = ("quick_settings_panel", "qs_frame", "notification_stack_scroller",
                              "notification_panel")


def painel_do_android_aberto(xml):
    """O painel do Android cobre a tela: as peças dele na leitura e nada da Shopee."""
    texto = str(xml or "")
    return (f'package="{ps.PACOTE}"' not in texto
            and any(f'{ps.PACOTE_SISTEMA}:id/{peca}"' in texto for peca in PECAS_DO_PAINEL_DO_ANDROID))


def fechar_o_painel_do_android(d):
    """Fecha o painel do Android com o voltar e devolve a tela de baixo; fica no registro."""
    d.press("back")
    pausa(2)
    xml = d.dump_hierarchy()
    registro_processos.registrar(REGISTRO, "voltar no app", "painel do Android por cima",
                                 "continuou aberto" if painel_do_android_aberto(xml) else "fechado com o voltar",
                                 ok=None)
    return xml


# A leitura da tela que traz só as barras do Android (a de cima e a de baixo) e nada do app: no
# Motorola, em 06/11/2026, às 19:31, com uma live tocando no Para você, a leitura veio assim com o
# app aberto na tela, e o feed parou sem "ver" a aba. A tela é lida de novo antes de seguir. A
# leitura que nem assim traz o app não conta como falha no registro: o passo que precisava dela é
# que para, e conta lá (no checkup de 08/11, 4 leituras assim, com vídeo tocando no feed e no
# próprio post, e nenhuma parada); o registro diz que app estava na frente (_quem_esta_na_frente).
RELEITURAS_SEM_O_APP, ESPERA_SEM_O_APP = 3, 2
PROCESSO_DA_LEITURA_DA_TELA = "leitura da tela"


def so_as_barras_do_android(xml):
    """A leitura tem só o Android (as barras de cima e de baixo), sem nada do app na tela."""
    return set(re.findall(r'package="([^"]*)"', str(xml or ""))) == {ps.PACOTE_SISTEMA}


def _reler_sem_o_app(d, xml):
    """
    Com só as barras do Android na leitura (so_as_barras_do_android), relê a tela até
    RELEITURAS_SEM_O_APP vezes; o registro diz se o app voltou à leitura.
    """
    vezes = 0
    while so_as_barras_do_android(xml) and vezes < RELEITURAS_SEM_O_APP:
        pausa(ESPERA_SEM_O_APP)
        vezes += 1
        xml = d.dump_hierarchy()
    if vezes:
        if not so_as_barras_do_android(xml):
            registro_processos.registrar(REGISTRO, PROCESSO_DA_LEITURA_DA_TELA, "só as barras do Android",
                                         f"o app voltou na {vezes}ª releitura", ok=True)
        else:
            frente = _quem_esta_na_frente(d)
            registro_processos.registrar(REGISTRO, PROCESSO_DA_LEITURA_DA_TELA, "só as barras do Android",
                                         f"sem o app em {vezes} releituras" + (f"; na frente: {frente}" if frente else ""),
                                         ok=None)
    return xml


def _quem_esta_na_frente(d):
    """
    O app na frente do celular, em rótulos fixos (o registro é público): "a Shopee (a tela dela)",
    "o Android" ou "outro app"; "" sem a leitura.
    """
    try:
        atual = d.app_current() or {}
    except Exception:
        return ""
    pacote, atividade = atual.get("package") or "", atual.get("activity") or ""
    if pacote == ps.PACOTE:
        return f"a Shopee ({atividade.rsplit('.', 1)[-1]})" if atividade else "a Shopee"
    if pacote == ps.PACOTE_SISTEMA:
        return "o Android"
    return "outro app" if pacote else ""


def tela(d, seguir=False):
    """
    A tela de agora; para na hora se for a Verificação. Com o painel do Android aberto por
    cima do app, fecha o painel (fechar_o_painel_do_android); com só as barras do Android na
    leitura, lê de novo (_reler_sem_o_app). Com o aviso do Android de app que
    não responde ("Shopee não está respondendo", com Fechar app e Aguardar), toca em
    Aguardar e dá um tempo ao app. Ainda travado depois de VEZES_DO_AGUARDAR toques,
    fecha e reabre a Shopee (fechar_e_reabrir). O passo que esperava outra tela não
    continua do início do app: a rodada para; com seguir=True (o voltar, que leva ao
    início de qualquer jeito), devolve a tela do app reaberto.
    """
    xml = d.dump_hierarchy()
    if tela_de_bloqueio_na_leitura(xml):
        raise parada_na_tela_de_bloqueio()
    if painel_do_android_aberto(xml):
        xml = fechar_o_painel_do_android(d)
    xml = _reler_sem_o_app(d, xml)
    for vez in range(VEZES_DO_AGUARDAR + 1):
        if ps.eh_verificacao(xml):
            raise Verificacao()
        if not app_travado(xml):
            if vez:
                registro_processos.registrar(REGISTRO, "app travado", "voltou depois do Aguardar",
                                             f"{vez} toque(s)", ok=True)
            return xml
        if vez == VEZES_DO_AGUARDAR:
            break
        d.click(*ps.achar(xml, "@aerr_wait"))
        pausa(ESPERA_DO_AGUARDAR)
        xml = d.dump_hierarchy()
    xml = fechar_e_reabrir(d, xml)
    if seguir:
        return xml
    raise Parada("a Shopee não está respondendo (aviso do Android): fechei e reabri o app; o passo fica "
                 "para a próxima rodada")


def fechar_e_reabrir(d, xml):
    """
    A Shopee continua sem responder depois dos Aguardar: toca em Fechar app no aviso do
    Android e abre a Shopee de novo. Devolve a tela do app reaberto. A Verificação que
    aparecer depois para a rodada como sempre (o Rafael recebe o link da tela); o app
    ainda travado também para. Fora este aviso, do produto que não fica com o app aberto há
    muitas horas e do app sem memória (reabrir_o_app_antigo_ou_sem_memoria, P193 1 e P215 1), o
    robô nunca fecha o app.
    Escolha do Rafael (24/10, P15): DECISOES.md, Shopee Vídeo.
    """
    fechar = ps.achar(xml, "@aerr_close")
    if not fechar:
        registro_processos.registrar(REGISTRO, "app travado", "continuou travado", "o aviso sem o Fechar app",
                                     ok=False)
        raise Parada("a Shopee não está respondendo e o aviso do Android não tem o Fechar app")
    d.click(*fechar)
    pausa(4)
    d.app_start(ps.PACOTE, wait=True)
    pausa(ESPERA_DEPOIS_DE_REABRIR)
    xml = d.dump_hierarchy()
    if ps.eh_verificacao(xml):
        registro_processos.registrar(REGISTRO, "app travado", "fechado e reaberto", "a Verificação apareceu",
                                     ok=False)
        raise Verificacao()
    if app_travado(xml):
        registro_processos.registrar(REGISTRO, "app travado", "continuou travado", "depois de fechar e reabrir",
                                     ok=False)
        raise Parada("a Shopee não está respondendo, mesmo depois de fechar e reabrir o app")
    registro_processos.registrar(REGISTRO, "app travado", "fechado e reaberto",
                                 f"depois de {VEZES_DO_AGUARDAR} toque(s) em Aguardar", ok=True)
    return xml


# Escolha do Rafael (10/11, P193 1): o produto que não fica na tela final depois do Feito, nem na 2ª
# vez, com o app da Shopee aberto há mais de HORAS_DO_APP_ABERTO, faz o robô fechar e reabrir o app
# (em 10/11, das 05:44 às 06:24, 3 produtos seguidos não ficaram com o app aberto havia 16 h e a
# memória dele perto do teto do celular). Escolha do Rafael (12/11, P215 1): com a memória do Java do
# app acima de MEMORIA_PARA_REABRIR, o primeiro problema dele também fecha e reabre o app, mesmo
# aberto há menos tempo: o produto que não ficou e a página em branco por falta de memória (a tela
# que não mostrou o que devia, pagina_em_branco). Em 12/11, às 20:52 e às 21:11 o produto não ficou
# com o app aberto havia 11 h e 410 a 460 MB, e às 08:58 e às 21:26 a página abriu em branco com o
# Java no teto dos 512 MB; os 11 produtos que ficaram de primeira no dia tinham menos de 400 MB. O caso
# guarda antes a tela da falha; o vídeo volta mais tarde, como sempre (P182 1); a Verificação que
# aparecer na volta para tudo e avisa. DECISOES.md, Shopee Vídeo.
HORAS_DO_APP_ABERTO = 12
MEMORIA_PARA_REABRIR = 400
PROCESSO_DO_APP_REABERTO = "app reaberto: produto que não ficou"
PROCESSO_DA_PAGINA_EM_BRANCO = "app reaberto: página em branco"
# A tela que não mostrou o que devia: o começo dos motivos do tocar, do voltar_ate e dos "não achei"
# de cada passo, e o meio do motivo do seguir ("depois de X, a tela não mostrou Y").
COMECOS_DA_PAGINA_EM_BRANCO = ("não achei ", "não consegui voltar até ")
MEIO_DA_PAGINA_EM_BRANCO = ", a tela não mostrou "


def pagina_em_branco(motivo):
    """A parada é da tela que não mostrou o que devia (o botão, a página ou a volta até ela)?"""
    texto = str(motivo or "")
    return texto.startswith(COMECOS_DA_PAGINA_EM_BRANCO) or MEIO_DA_PAGINA_EM_BRANCO in texto


def reabrir_o_app_antigo_ou_sem_memoria(d, motivo):
    """
    Depois da parada, com o caso já guardado: fecha a Shopee e abre de novo quando o problema é do
    app. O produto que não ficou depois do Feito (MOTIVO_DO_PRIMEIRO_QUE_NAO_FICOU) reabre com o app
    aberto há mais de HORAS_DO_APP_ABERTO (P193 1) ou com a memória do Java dele acima de
    MEMORIA_PARA_REABRIR (P215 1); a página em branco (pagina_em_branco), só pela memória (P215 1).
    Devolve se reabriu. Outra parada, ou sem as leituras do celular, não fecha nada. A Verificação
    na volta para (Verificacao).
    """
    produto = str(motivo or "").startswith(MOTIVO_DO_PRIMEIRO_QUE_NAO_FICOU)
    if not produto and not pagina_em_branco(motivo):
        return False
    minutos = casos_robo.minutos_do_app(d, ps.PACOTE)
    memoria = casos_robo.memoria_do_app(d, ps.PACOTE)
    pelo_tempo = produto and minutos is not None and minutos > HORAS_DO_APP_ABERTO * 60
    pela_memoria = memoria is not None and memoria[0] > MEMORIA_PARA_REABRIR
    if not pelo_tempo and not pela_memoria:
        return False

    def anotar(resultado, detalhe, ok):
        # Cada problema no registro dele, com o nome fixo que o checkup conhece.
        if produto:
            registro_processos.registrar(REGISTRO, PROCESSO_DO_APP_REABERTO, resultado, detalhe, ok=ok)
        else:
            registro_processos.registrar(REGISTRO, PROCESSO_DA_PAGINA_EM_BRANCO, resultado, detalhe, ok=ok)

    leituras = ([f"o app aberto há {faixa_do_app_aberto(minutos)}"] if minutos is not None else []) + (
        [f"a memória do app {faixa_da_memoria_do_app(memoria[0])}"] if memoria else [])
    detalhe = (" e ".join(razao for razao, vale in (("pelo tempo aberto", pelo_tempo), ("pela memória", pela_memoria))
                          if vale) + ": " + "; ".join(leituras))
    try:
        d.app_stop(ps.PACOTE)
        pausa(4)
        d.app_start(ps.PACOTE, wait=True)
        pausa(ESPERA_DEPOIS_DE_REABRIR)
        verificacao = ps.eh_verificacao(d.dump_hierarchy())
    except Exception as e:
        # O celular que não responde no meio (o adb que cai) não muda o que a parada já decidiu: o
        # resto dela segue, e a próxima rodada começa do início do app, como sempre.
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não consegui fechar e reabrir o app: {type(e).__name__}")
        anotar("não reabriu", f"{detalhe}; {type(e).__name__}", ok=False)
        return False
    if verificacao:
        anotar("a Verificação apareceu", detalhe, ok=False)
        raise Verificacao()
    anotar("fechado e reaberto", detalhe, ok=True)
    return True


def app_travado(xml):
    """O aviso do Android de app que não responde (os botões Fechar app e Aguardar) está na tela?"""
    return tem(xml, "@aerr_wait")


def tem(xml, alvo):
    return ps.achar(xml, alvo) is not None


def esperar_na_tela(d, alvo, segundos):
    """Relê a tela a cada 3 s, por até `segundos`, até o alvo aparecer. Devolve a tela com ele, ou None."""
    voltas = max(1, segundos // 3)
    for volta in range(voltas + 1):
        xml = tela(d)
        if tem(xml, alvo):
            return xml
        if volta < voltas:
            pausa(3)
    return None


def tocar(d, alvo, espera):
    """Toca no botão (texto ou @id) e espera. Nunca nos proibidos (Postar, comprar)."""
    xml = tela(d)
    ponto = ps.achar(xml, alvo)
    if not ponto:
        raise Parada(f"não achei {alvo} na tela")
    if ps.eh_alvo_proibido(alvo) or ps.proibido_no_ponto(xml, *ponto):
        raise Parada(ps.RECUSA)
    d.click(*ponto)
    pausa(espera)


# A tela que demora a carregar (no Motorola, em 30/10, Criadores & Afiliados ficou em branco
# mais de 8 s depois do toque): o caminho relê a tela por até este tempo antes de parar.
ESPERA_A_MAIS_NO_CAMINHO = 12


def seguir(d, caminho):
    """
    Faz os toques do caminho e confere, depois de cada um, que a tela esperada abriu (a que
    demora a carregar tem mais ESPERA_A_MAIS_NO_CAMINHO segundos). O que demora a aparecer
    na tela (DEMORAM_A_APARECER) é esperado antes do toque.
    """
    for alvo, espera, esperado in caminho:
        if alvo in DEMORAM_A_APARECER:
            esperar_o_que_demora(d, alvo)
        tocar(d, alvo, espera)
        xml = tela(d)
        if alvo == "@tv_pick_top_next" and tem(xml, "Dicas de Upload"):
            # Só na primeira vez: a janela de dicas antes da edição.
            tocar(d, "Ok", 3)
            tocar(d, "Próximo", 8)
            xml = tela(d)
        if not tem(xml, esperado) and not esperar_na_tela(d, esperado, ESPERA_A_MAIS_NO_CAMINHO):
            raise Parada(f"depois de {alvo}, a tela não mostrou {esperado}")


# O caminho no app, como foi mapeado no Motorola (roteiro_robo_shopee_video.md): o que
# tocar, quantos segundos esperar e o que tem de aparecer depois. O treino confere cada
# passo contra este mapa; as rodadas seguem o mesmo caminho.
CAMINHO_PERFIL = [
    ("Eu", 6, "Criadores & Afiliados"),
    ("Criadores & Afiliados", 8, "Conta"),
    ("Conta", 5, "Perfil em Shopee Vídeo"),
    ("Perfil em Shopee Vídeo", 6, "Postar vídeo"),
]
CAMINHO_GALERIA = [
    ("Postar vídeo", 8, "Biblioteca"),
    ("Biblioteca", 6, "@ll_check"),
]
# Depois da galeria (com só o vídeo mais novo marcado): a edição e a tela final.
CAMINHO_EDICAO = [
    ("@tv_pick_top_next", 10, "@tv_compress"),
    ("@tv_compress", 10, "@et_caption"),
]
# Na edição, antes do Próximo, em todos os vídeos: o efeito Giro no começo (Efeitos → aba
# Transição → Giro → ✓). Pedido do Rafael: DECISOES.md, Shopee Vídeo.
# A tela de Efeitos (SSZMultipleEffectActivity) tem o ✕ (@iv_close), o ✓ (@iv_done) e a
# lista da aba Transição com o Giro primeiro; o efeito posto mostra o Desfazer (@ll_undo). Na
# primeira vez num celular, o toque no Giro só baixa o efeito, e o seguinte o põe.
# O Realçar fica desligado, e o robô não toca nele (toda edição nova começa com ele desligado):
# ele mudava a luz de cada quadro, e a faixa da capa da grade, toda preenchida, saía num laranja
# mais escuro na grade que no vídeo aberto. Escolha do Rafael (07/11, P177 2): DECISOES.md, Shopee Vídeo.
EFEITOS = "Efeitos"
GIRO = "Giro"
ABA_DO_GIRO = "Transição"
VEZES_DO_GIRO = 3
ESPERA_DO_GIRO = 6
EFEITOS_COMPLETOS = "giro"
CAMINHO_PRODUTO = [
    ("@ll_add_product_symbol", 8, "Minhas Curtidas"),
    ("Minhas Curtidas", 5, "Mais Recente"),
    ("Mais Recente", 5, "Adicionar"),
]
# Com um produto já anexado, a tela final mostra "Adicionar Mais" (mapeado no Motorola em
# 23/10/2026): a mesma lista, com o anexado marcado como "Adicionado".
CAMINHO_MAIS_UM_PRODUTO = [
    ("@tv_add_more", 8, "Minhas Curtidas"),
    ("Minhas Curtidas", 5, "Mais Recente"),
    ("Mais Recente", 5, "Adicionar"),
]
# A linha do Adicionar produto (e o Adicionar Mais) da tela final que acaba de abrir pode
# aparecer só alguns segundos depois, como a fileira dos produtos (ps.ESPERA_DA_FILEIRA): no
# Motorola, em 06/11/2026, às 16:26, ela ainda não estava na tela 12 s depois do Próximo da
# edição. O caminho relê a tela por até ps.ESPERA_DA_FILEIRA s antes do toque (seguir).
DEMORAM_A_APARECER = {"@ll_add_product_symbol": "Adicionar produto", "@tv_add_more": "Adicionar Mais"}


def esperar_o_que_demora(d, alvo):
    """
    Relê a tela, de 3 em 3 s e por até ps.ESPERA_DA_FILEIRA s, até o alvo (um dos
    DEMORAM_A_APARECER) aparecer. O registro anota quando ele demorou; sem ele, a rodada para
    no passo de anexar o produto, com a linha dos produtos como a tela estava (rótulos fixos).
    """
    xml = tela(d)
    voltas = 0
    while not tem(xml, alvo) and voltas < ps.ESPERA_DA_FILEIRA // 3:
        pausa(3)
        voltas += 1
        xml = tela(d)
    nome = DEMORAM_A_APARECER[alvo]
    if not tem(xml, alvo):
        raise Parada(f"a tela final não mostrou o {nome} em {voltas * 3} s a mais ({ps.linha_dos_produtos(xml)})")
    if voltas:
        registro_processos.registrar(REGISTRO, "anexar o produto", f"o {nome} demorou a aparecer",
                                     f"mais {voltas * 3} s", ok=True)


def por_o_giro(d):
    """
    Põe o efeito Giro onde está o cursor da linha do tempo, que a tela de Efeitos abre parado no
    começo do vídeo, e confirma no ✓. Sem o Desfazer depois de VEZES_DO_GIRO toques (o
    primeiro pode só baixar o efeito), sai pelo ✕ sem mudar nada. True se o efeito ficou.
    """
    tocar(d, EFEITOS, 4)
    xml = esperar_na_tela(d, "@iv_done", 8)
    if not xml:
        raise Parada("efeitos na edição: a tela de Efeitos não abriu")
    if not tem(xml, GIRO) and tem(xml, ABA_DO_GIRO):
        tocar(d, ABA_DO_GIRO, 2)
    for _ in range(VEZES_DO_GIRO):
        tocar(d, GIRO, 2)
        if esperar_na_tela(d, "@ll_undo", ESPERA_DO_GIRO):
            tocar(d, "@iv_done", 3)
            return True
    tocar(d, "@iv_close", 3)
    return False


def voltar_para_a_edicao(d):
    """
    Volta à edição do vídeo (com o Próximo, @tv_compress) se um efeito deixou outra tela
    aberta. A tela de Efeitos tem o ✓; o ✕ dela sai sem mudar nada. Na edição, o voltar
    abriria a pergunta de sair: nele, nada é tocado.
    """
    for _ in range(3):
        xml = tela(d)
        if tem(xml, "@tv_compress") and not tem(xml, "@iv_done"):
            return
        if tem(xml, "@iv_done") and tem(xml, "@iv_close"):
            tocar(d, "@iv_close", 3)
            continue
        d.press("back")
        pausa(3)
    raise Parada("efeitos na edição: a edição do vídeo não voltou")


def efeitos_na_edicao(d):
    """
    O Giro na edição do vídeo, antes do Próximo, sem tocar no Realçar (pedidos do Rafael, 31/10 e
    P177 2: DECISOES.md, Shopee Vídeo). O Giro que não dá certo não derruba o rascunho: o vídeo
    segue sem ele, e o registro diz por quê (o checkup mostra). Devolve o que ficou, para o treino.
    """
    try:
        giro = "posto" if por_o_giro(d) else f"não ficou depois de {VEZES_DO_GIRO} toques"
    except Parada as e:
        giro = f"não: {e.motivo}"
    voltar_para_a_edicao(d)
    ficou = EFEITOS_COMPLETOS if giro == "posto" else "nenhum"
    registro_processos.registrar(REGISTRO, "efeitos na edição", ficou, f"giro: {giro}", ok=ficou == EFEITOS_COMPLETOS)
    return ficou


def aviso_de_sair(xml):
    """
    A janela que o voltar abre na tela final ("Se você voltar, ... serão ..."), com
    Cancelar e o botão de confirmar (@buttonDefaultPositive). No Motorola (22/10/2026),
    confirmar volta para a edição do vídeo; num rascunho aberto, o rascunho continua
    salvo na lista.
    """
    return (tem(xml, "@buttonDefaultPositive")
            and any(el["id"] == "content" and "voltar" in el["texto"].casefold() for el in ps.elementos(xml)))


# O aviso de erro do app da Shopee ("Ops! Algo deu errado. Estamos verificando nisso.") não
# fecha com o voltar (Motorola, 31/10/2026, 15:48 e 15:59: o robô apertou voltar até desistir);
# o único botão dele leva à página inicial do app.
BOTAO_DO_ERRO_DO_APP = "Voltar à Página Inicial"


def erro_do_app(xml):
    """O aviso de erro do app, com o Voltar à Página Inicial, está na tela?"""
    return tem_exato(xml, BOTAO_DO_ERRO_DO_APP)


def tem_exato(xml, texto):
    """Algum elemento com exatamente esse texto (o "Eu" da barra, não um "seu" no meio de outro)."""
    return any(ps._normal(el["texto"]) == ps._normal(texto) for el in ps.elementos(xml))


def sair_da_edicao(xml):
    """
    A janela que o voltar abre na edição de um vídeo novo (Motorola, 23/10/2026): "Deseja
    sair da página de edição?", com Salvar Rascunho, Descartar (@tv_no_save) e Cancelar.
    O robô descarta: o que ele não terminou não vira rascunho na lista do app.
    """
    return tem(xml, "@tv_no_save") and tem(xml, "sair da página de edição")


def descartar_a_capa(xml):
    """
    A pergunta que o voltar abre na Selecione sua capa (SSZMediaCoverEditActivity) com alguma
    mudança na capa (Motorola, 30/10/2026): "Descartar Alterações na Capa?", com Cancelar
    (@tv_cancel) e Confirmar (@tv_discard). O voltar na pergunta só a fecha e volta para a capa:
    o robô confirma, como no Descartar da edição, e a capa sai sem a mudança.
    """
    return tem(xml, "@tv_discard") and tem(xml, "Descartar Alterações na Capa")


def fora_da_shopee(xml):
    """
    A tela é de outro app (o Telegram, a tela inicial do celular): um voltar a mais na
    Shopee sai dela e mostra o app que estava embaixo. Avisos do Android por cima da
    Shopee (pacotes "android" e "com.android.*") não contam: o voltar os fecha. Sem o
    pacote nos elementos, não dá para saber: False.
    """
    pacotes = {el["pacote"] for el in ps.elementos(xml) if el["pacote"]}
    outros = {p for p in pacotes if p != "android" and not p.startswith("com.android.")}
    return bool(outros) and ps.PACOTE not in pacotes


# A página do app presa carregando (ps.pagina_carregando) não sai com o voltar e segurava o
# celular por horas: cada rodada parava em "não consegui voltar até Eu". Abrir um link no app
# ainda funciona por cima dela. Depois deste tanto de voltar sem sair dela, o robô abre a página
# inicial pelo link, uma vez, sem fechar o app (P15: DECISOES.md, Shopee Vídeo).
VOLTAS_NA_PAGINA_CARREGANDO = 3
ESPERA_DA_PAGINA_INICIAL = 8
# Com um vídeo tocando no Para você (Motorola, 07/11/2026, às 18:12 e às 18:56), a leitura vinha só
# com as barras do Android, mesmo relida (_reler_sem_o_app): o voltar não via o Eu, apertava voltar
# em vão, a rodada parava, e o vídeo seguia tocando em laço. No caminho até a barra de baixo, a
# página inicial abre pelo link, como na página presa carregando (uma vez por voltar).
ATE_PELA_PAGINA_INICIAL = ("Eu",)


def voltar(d, ate, vezes=15):
    """
    Aperta voltar, confirmando os avisos de sair, até a tela ter um elemento com o texto
    exato. Nunca fecha o app à força (fechar e reabrir em seguida chama a Verificação),
    fora o aviso do Android de app que não responde (tela). Fora da Shopee, não aperta
    voltar: traz a Shopee de volta para a frente. Na página presa carregando, abre a
    página inicial pelo link (VOLTAS_NA_PAGINA_CARREGANDO); no caminho até o Eu, também com a
    leitura sem o app, só com as barras do Android (ATE_PELA_PAGINA_INICIAL).
    """
    carregando, abriu_o_inicio = 0, False
    for _ in range(vezes):
        xml = tela(d, seguir=True)
        if tem_exato(xml, ate) and not tem(xml, "@et_caption"):
            return
        if so_as_barras_do_android(xml) and ate in ATE_PELA_PAGINA_INICIAL and not abriu_o_inicio:
            abriu_o_inicio = True
            registro_processos.registrar(REGISTRO, "voltar no app", "leitura sem o app",
                                         "a página inicial aberta pelo link", ok=None)
            ps.abrir_pagina_inicial(d)
            pausa(ESPERA_DA_PAGINA_INICIAL)
            continue
        if fora_da_shopee(xml):
            # Nunca apertar voltar em outro app: a Shopee volta para a frente.
            logger.warning("⚠️ [Robô Shopee Vídeo] O voltar saiu da Shopee: trazendo a Shopee de volta.")
            d.app_start(ps.PACOTE, wait=True)
            pausa(5)
            continue
        if aviso_de_sair(xml):
            tocar(d, "@buttonDefaultPositive", 3)
            continue
        if vv.janela_do_grupo_novo(ps.elementos(xml)):
            # A janela do nome da categoria nova da vitrine não fecha com o voltar (Motorola, 17/12/2026): sai pelo
            # Cancelar dela, sem criar nada (P406 1).
            botao = vv.botao_da_janela(ps.elementos(xml), vv.CANCELAR)
            if botao:
                _tocar_no_ponto(d, xml, ps._centro(botao), 3)
                continue
        if sair_da_edicao(xml):
            tocar(d, "@tv_no_save", 4)
            continue
        if descartar_a_capa(xml):
            tocar(d, "@tv_discard", 3)
            continue
        if erro_do_app(xml):
            registro_processos.registrar(REGISTRO, "voltar no app", "aviso de erro do app",
                                         f"{BOTAO_DO_ERRO_DO_APP} tocado", ok=None)
            tocar(d, BOTAO_DO_ERRO_DO_APP, 5)
            continue
        carregando = carregando + 1 if ps.pagina_carregando(xml) else 0
        if carregando > VOLTAS_NA_PAGINA_CARREGANDO and not abriu_o_inicio:
            abriu_o_inicio = True
            registro_processos.registrar(REGISTRO, "voltar no app", "página presa carregando",
                                         "a página inicial aberta pelo link", ok=None)
            ps.abrir_pagina_inicial(d)
            pausa(ESPERA_DA_PAGINA_INICIAL)
            continue
        d.press("back")
        pausa(3)
    onde = onde_ficou(d) + (", a página presa carregando" if carregando else "")
    registro_processos.registrar(REGISTRO, "voltar no app", f"não chegou ao {ate}", onde, ok=False)
    raise Parada(f"não consegui voltar até {ate} ({onde})")


def onde_ficou(d):
    """
    A tela em que o voltar ficou preso, só com nomes fixos (o registro sai no checkup, que
    é público): o app, o nome da tela dele (a classe, sem o pacote) e se a tela do celular
    estava ligada. Nunca o texto da tela.
    """
    try:
        atual = d.app_current() or {}
        app = atual.get("package") or "?"
        nome = (atual.get("activity") or "?").rsplit(".", 1)[-1]
    except Exception:
        app, nome = "?", "?"
    try:
        ligada = {True: "ligada", False: "desligada"}.get((d.info or {}).get("screenOn"), "?")
    except Exception:
        ligada = "?"
    return f"app {app}, tela {nome}, tela do celular {ligada}"


# A tela do celular antes de cada rodada (P203 1, 11/11/2026). Naquela manhã, das 06:44 às 08:14, a
# tela estava apagada (a leitura trazia só o Moto Display) e, das 08:27 às 09:33, acesa na tela de
# bloqueio, com a Shopee por trás: cada rodada tentava o app em vão. Tudo pelo adb, sem passar pelo
# app. Apagada com o celular no carregador, o robô acende a tela como o botão de ligar, sem
# desbloquear nada, e a rodada segue. Apagada fora do carregador (a tela apagaria de novo no meio e
# gastaria a bateria) ou sem a carga lida, que não acende, ou com a tela de bloqueio na frente, a
# rodada para antes de escolher o que fazer: o plano do dia, os aprovados e os pedidos não gastam a
# vez, como com o celular desconectado, e o Rafael recebe um aviso só por problema, até a tela voltar.
# Sem a leitura da tela, a rodada segue como antes. Decisão do Rafael: DECISOES.md, Shopee Vídeo.
TELA_APAGADA = "a tela do celular está apagada"
TELA_NAO_ACENDEU = "a tela do celular não acendeu"
TELA_DE_BLOQUEIO = "a tela de bloqueio está na frente"
PROCESSO_DA_TELA = "tela do celular"
MOTIVOS_DA_TELA = {
    "fora_do_carregador": TELA_APAGADA + " ({carga})",
    "nao_acendeu": TELA_NAO_ACENDEU + " quando o robô tentou ({carga})",
    "bloqueio": TELA_DE_BLOQUEIO + " (o robô não desbloqueia o celular; {carga})",
}
ROTULOS_DA_TELA = {"fora_do_carregador": "apagada fora do carregador", "nao_acendeu": "não acendeu",
                   "bloqueio": "tela de bloqueio"}
_NADA_PERDE_A_VEZ = ("Até lá, nada sai no celular, e nada perde a vez: os rascunhos do plano voltam espalhados "
                     "no resto do dia, e os aprovados esperam.")
AVISOS_DA_TELA = {
    "fora_do_carregador": (
        "🔌 Robô da Shopee Vídeo: a tela do celular do robô está apagada ({carga}).\n\n"
        "Fora do carregador, o robô não acende a tela: ela apagaria de novo no meio e gastaria a bateria. "
        + _NADA_PERDE_A_VEZ + "\n\n"
        "Ponha o celular no carregador: na rodada seguinte (em até 15 min) o robô acende a tela sozinho. Se "
        "aparecer a tela de bloqueio, desbloqueie com a mão."),
    "nao_acendeu": (
        "⚠️ Robô da Shopee Vídeo: a tela do celular do robô está apagada e não acendeu quando o robô tentou "
        "({carga}). " + _NADA_PERDE_A_VEZ + "\n\n"
        "Aperte o botão de ligar do celular e, se aparecer a tela de bloqueio, desbloqueie com a mão: o robô "
        "continua sozinho na rodada seguinte (em até 15 min)."),
    "bloqueio": (
        "🔒 Robô da Shopee Vídeo: o celular do robô está na tela de bloqueio ({carga}), e o robô não desbloqueia "
        "o celular. " + _NADA_PERDE_A_VEZ + "\n\n"
        "Desbloqueie o celular com a mão e deixe-o no carregador, com o Manter ativado ligado (assim a tela não "
        "apaga e não bloqueia de novo): o robô continua sozinho na rodada seguinte (em até 15 min)."),
}

# Os alertas do celular (P205 1, 11/11/2026): a tela que não deixa o robô usar o celular (CELULAR
# DESLIGADO, conferir_a_tela) e o celular que o servidor perdeu (CELULAR DESCONECTADO,
# pausar_por_desconexao) voltam de hora em hora enquanto duram, e o alerta de antes sai do privado;
# no fim, o CELULAR DE VOLTA. Na suspensão da conta, como antes: o da tela vem uma vez por problema, e o
# celular fora só avisa pela falha do servidor (alertas.py, P155 1). Decisão do Rafael: DECISOES.md,
# Shopee Vídeo.
CELULAR_DESLIGADO = "🚨⚠️🚨⚠️🚨CELULAR DESLIGADO🚨⚠️🚨⚠️🚨"
CELULAR_DESCONECTADO = "🚨⚠️🚨⚠️🚨CELULAR DESCONECTADO🚨⚠️🚨⚠️🚨"
CELULAR_DE_VOLTA = "✅ CELULAR DE VOLTA"
ALERTA_DE_NOVO = timedelta(hours=1)
DE_HORA_EM_HORA = ("Este alerta volta de hora em hora enquanto isso durar (o de antes sai daqui), e o "
                   f"{CELULAR_DE_VOLTA} avisa quando acabar.")
UMA_VEZ_NA_SUSPENSAO = "Com a conta suspensa, este alerta vem uma vez só."
# Cada alerta no registro (o checkup confere o de hora em hora, mostra o que não chegou ao Rafael e
# aponta o alerta de antes que ficou no privado). O detalhe diz o que houve com o de antes, no alerta
# que chegou (vazio quando não havia um).
PROCESSO_DO_ALERTA = "alerta do celular"
O_DE_ANTES_SAIU = "o de antes saiu do privado"
O_DE_ANTES_FICOU = "o de antes ficou no privado"


def _anotar_alerta(resultado, ok=True, agora=None, detalhe=""):
    registro_processos.registrar(REGISTRO, PROCESSO_DO_ALERTA, resultado, detalhe, ok=ok, agora=agora)


class TelaSemUso(Exception):
    """A tela do celular não deixa a rodada começar (conferir_a_tela): o motivo, o problema e se ele é novo."""

    def __init__(self, motivo, problema, novo):
        super().__init__(motivo)
        self.motivo, self.problema, self.novo = motivo, problema, novo


def _carga_do_celular():
    """A carga lida pelo adb (ou None) e a descrição dela, para o motivo e o aviso."""
    try:
        energia = celular_robo.ler_energia()
    except Exception as e:
        return None, f"carga não lida (erro {type(e).__name__})"
    return energia, celular_robo.descrever_energia(energia)


def avisar_com_id(texto):
    """O aviso no privado com o id da mensagem, para apagar depois: o id (True sem ele), ou None se não chegou."""
    try:
        return avisar_rafael.mandar_texto_com_id(texto)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Aviso não chegou ao Rafael: {type(e).__name__}")
        return None


def _alertar(texto, anterior=None):
    """
    Manda um alerta do celular e, se ele chegou, apaga do privado o de antes (anterior: o id dele; o
    Telegram só deixa apagar até 48 h). Devolve o id do novo, ou None quando ele não chegou (o de antes
    fica, e o alerta tenta de novo na vez seguinte), e o detalhe do registro sobre o de antes:
    O_DE_ANTES_SAIU, O_DE_ANTES_FICOU (o Telegram recusou, ou ele foi sem o id) ou vazio (o novo não
    chegou, ou não havia um).
    """
    ident = avisar_com_id(texto)
    if not ident or not anterior:
        return ident, ""
    if isinstance(anterior, bool) or not isinstance(anterior, int):
        return ident, O_DE_ANTES_FICOU
    return ident, O_DE_ANTES_SAIU if avisar_rafael.apagar_mensagem(anterior) else O_DE_ANTES_FICOU


def _hora_de_alertar(ultimo, agora=None):
    """Passou ALERTA_DE_NOVO desde o último alerta (ou ele não tem a hora)?"""
    try:
        quando = datetime.strptime(ultimo or "", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return True
    return agora_br(agora).replace(tzinfo=None) - quando >= ALERTA_DE_NOVO


def _sem_a_tela(problema, carga, agora=None):
    """
    O TelaSemUso do problema, com o registro e o CELULAR DESLIGADO ao Rafael (P205 1): na hora, e de novo
    de hora em hora enquanto o problema dura, apagando o alerta de antes; um problema diferente alerta
    na hora (o celular posto no carregador que acende na tela de bloqueio, por exemplo). Na suspensão
    da conta, uma vez só por problema. O alerta que não chega tenta de novo na rodada seguinte.
    """
    registro_processos.registrar(REGISTRO, PROCESSO_DA_TELA, ROTULOS_DA_TELA[problema], carga, ok=None, agora=agora)
    estado = ler_estado()
    novo = estado.get("tela_avisada") != problema
    na_suspensao = suspensa(ler_config(), agora)
    if novo or (not na_suspensao and _hora_de_alertar(estado.get("tela_avisada_em"), agora)):
        fecho = UMA_VEZ_NA_SUSPENSAO if na_suspensao else DE_HORA_EM_HORA
        ident, o_de_antes = _alertar(
            f"{CELULAR_DESLIGADO}\n\n{AVISOS_DA_TELA[problema].format(carga=carga)}\n\n{fecho}",
            estado.get("tela_avisada_id"))
        if ident:
            gravar_estado(tela_avisada=problema, tela_avisada_em=_momento(agora), tela_avisada_id=ident)
        _anotar_alerta(("celular desligado: 1º alerta" if novo else "celular desligado: de novo") if ident
                       else "celular desligado: não chegou", ok=bool(ident), agora=agora, detalhe=o_de_antes)
    return TelaSemUso(MOTIVOS_DA_TELA[problema].format(carga=carga), problema, novo)


def _tela_de_volta(agora=None):
    """A tela acesa e sem a tela de bloqueio depois do alerta: o CELULAR DE VOLTA, e o próximo problema alerta na hora."""
    if ler_estado().get("tela_avisada"):
        gravar_estado(tela_avisada="", tela_avisada_em="", tela_avisada_id=None)
        registro_processos.registrar(REGISTRO, PROCESSO_DA_TELA, "de volta depois do aviso", ok=True, agora=agora)
        chegou = avisar(f"{CELULAR_DE_VOLTA}\n\nA tela do celular do robô voltou (acesa e sem a tela de bloqueio): o "
                        "robô continua sozinho.")
        _anotar_alerta("celular de volta: a tela" if chegou else "celular de volta: não chegou", ok=bool(chegou),
                       agora=agora)


def _ler(funcao):
    """Uma leitura do celular pelo adb: o que ela devolve, ou None quando ela falha."""
    try:
        return funcao()
    except Exception:
        return None


def conferir_a_tela(agora=None):
    """
    A tela do celular antes de a rodada escolher o que fazer: TelaSemUso quando ela não deixa tocar no
    app (o aviso ao Rafael sai daqui); apagada no carregador, o robô a acende. Sem a leitura da tela, a
    rodada segue como antes; sem a leitura da tela de bloqueio, também (a leitura do app a acha:
    tela_de_bloqueio_na_leitura).
    """
    acesa = _ler(celular_robo.tela_acesa)
    if acesa is None:
        return
    carga = None
    if not acesa:
        energia, carga = _carga_do_celular()
        if not (energia or {}).get("carregador"):
            raise _sem_a_tela("fora_do_carregador", carga, agora)
        if not _ler(celular_robo.acender_tela):
            raise _sem_a_tela("nao_acendeu", carga, agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DA_TELA, "acesa pelo robô", carga, ok=True, agora=agora)
    bloqueio = _ler(celular_robo.tela_de_bloqueio)
    if bloqueio:
        raise _sem_a_tela("bloqueio", carga or _carga_do_celular()[1], agora)
    if bloqueio is False:
        _tela_de_volta(agora)
    _tela_em_pe(agora)


def _tela_em_pe(agora=None):
    """
    A tela do celular sempre em pé (P301 2, 26/11/2026; DECISOES.md, Trabalho com o Claude): a cada rodada, o robô
    desliga a rotação automática quando ela foi ligada, e o registro anota quando a tela foi posta em pé ou não ficou.
    Sem a leitura, a rodada segue como antes.
    """
    feito = _ler(celular_robo.deixar_a_tela_em_pe)
    if feito == celular_robo.POSTA_EM_PE:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_TELA, "posta em pé", "rotação automática desligada",
                                     ok=True, agora=agora)
    elif feito == celular_robo.NAO_FICOU_EM_PE:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_TELA, "não ficou em pé", "a rotação não mudou", ok=False,
                                     agora=agora)
    # As notificações nunca descem por cima da tela (P344), conferidas como a tela em pé.
    escondidas = _ler(celular_robo.esconder_as_notificacoes)
    if escondidas in (celular_robo.ESCONDIDAS, celular_robo.NAO_FICARAM_ESCONDIDAS):
        registro_processos.registrar(REGISTRO, PROCESSO_DA_TELA, escondidas, "por cima da tela",
                                     ok=escondidas == celular_robo.ESCONDIDAS, agora=agora)
    # O Menu de acessibilidade que o curso ligou (P333 1) sai antes de a rodada usar a Shopee.
    if _ler(celular_robo.desligar_o_menu) == celular_robo.MENU_DESLIGADO:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_TELA, celular_robo.MENU_DESLIGADO,
                                     "antes da rodada do robô", ok=True, agora=agora)


def _rodada_sem_a_tela(e, na_hora, preparar, pedido_de_post, treino, saude, pedidos, agora=None):
    """
    A rodada que a tela não deixou começar: nada do plano, dos aprovados nem dos pedidos gasta a vez.
    O histórico anota o 1º aviso de cada problema e cada pedido do Rafael, que ganha a resposta (o
    pedido do Fazer Agora sai da lista, como com o celular desconectado: sem isso, voltaria a cada
    rodada).
    """
    if e.novo or na_hora:
        registrar_tentativa("rodada", "parou", e.motivo, agora=agora)
    if not na_hora:
        anotar_rodada_sem_limpeza(f"{PROCESSO_DA_TELA}: {ROTULOS_DA_TELA[e.problema]}", agora)
    if pedidos:
        tirar_pedido(*(p["atividade"] for p in pedidos))
        nomes = ", ".join(ATIVIDADES_DO_FAZER_AGORA[p["atividade"]][0] for p in pedidos)
        avisar(f"⏩ Robô da Shopee Vídeo: não fiz o que você pediu no Fazer Agora ({nomes}): {e.motivo}. Peça de "
               "novo quando a tela do celular voltar.")
    elif saude:
        avisar(f"⚠️ Robô da Shopee Vídeo: não consegui ler a Saúde do Vídeo ({e.motivo}). Toque de novo em "
               "Gerar Apelação ⚖️ quando a tela do celular voltar.")
    elif treino:
        avisar(f"🧭 Treino do robô da Shopee Vídeo: não comecei ({e.motivo}). Toque de novo em Testar Caminho 🧭 "
               "quando a tela do celular voltar.")
    return _resposta(preparar, e.motivo, pedido_de_post)


# A tela de bloqueio na leitura do app, no meio de uma ação (a rodada começou com ela livre, ou o
# adb não disse se ela estava na frente). Ela traz também as peças do painel do Android, e o voltar
# não a fecha: o robô para na hora, com o mesmo aviso de uma vez, em vez de apertar voltar em vão.
# As peças que só ela tem (e o teclado da senha) são as do Motorola em 11/11/2026, às 09:33.
PECAS_DA_TELA_DE_BLOQUEIO = ("keyguard_bottom_area", "keyguard_status_view", "keyguard_security_container",
                             "keyguard_host_view")


def tela_de_bloqueio_na_leitura(xml):
    """A leitura é a tela de bloqueio (ou o teclado da senha), sem nada da Shopee."""
    texto = str(xml or "")
    return (f'package="{ps.PACOTE}"' not in texto
            and any(f'{ps.PACOTE_SISTEMA}:id/{peca}"' in texto for peca in PECAS_DA_TELA_DE_BLOQUEIO))


def parada_na_tela_de_bloqueio(agora=None):
    """A Parada da tela de bloqueio achada na leitura, com o registro e o aviso de uma vez."""
    return Parada(_sem_a_tela("bloqueio", _carga_do_celular()[1], agora).motivo)


def ir_ao_inicio(d):
    """O app na tela de início (a barra de baixo, com Eu), abrindo o app se precisar."""
    d.app_start(ps.PACOTE, wait=True)
    pausa(5)
    voltar(d, "Eu")


def marcar_so_o_mais_novo(d):
    """
    Na galeria, deixa marcado só o vídeo mais novo (o 1º da grade). O app lembra a
    marcação de antes (visto no Motorola em 23/10/2026): tocar sem olhar desmarcaria o
    vídeo, ou juntaria dois vídeos no mesmo post. Cada quadro tem a caixa @ll_check, com
    o número da ordem (@check) quando está marcado.
    """
    for _ in range(4):
        elementos = ps.elementos(tela(d))
        caixas = sorted((el for el in elementos if el["id"] == "ll_check"),
                        key=lambda el: (el["caixa"][1], el["caixa"][0]))
        if not caixas:
            raise Parada("a galeria não mostrou os vídeos")
        marcados = [i for i, caixa in enumerate(caixas)
                    if any(el["id"] == "check" and el["texto"].strip() and ps._dentro(ps._centro(el), caixa["caixa"])
                           for el in elementos)]
        if marcados == [0]:
            return
        # Primeiro desmarca o que não é o mais novo; depois marca o mais novo.
        alvo = next((i for i in marcados if i != 0), 0)
        d.click(*ps._centro(caixas[alvo]))
        pausa(2)
    raise Parada("não consegui deixar marcado só o vídeo mais novo na galeria")


def ir_ao_perfil(d):
    ir_ao_inicio(d)
    seguir(d, CAMINHO_PERFIL)


def ler_suspensao(d, agora=None, postar_fechado=False):
    """
    A conta está suspensa, e até quando? Primeiro as Notificações (rápido); achando o
    aviso, confirma na Saúde do Vídeo, que mostra a situação de agora: com o recurso
    aceito, a Shopee tira a suspensão antes do prazo, mas o aviso antigo continua nas
    Notificações. A suspensão que a Saúde não mostra fica anotada como retirada e não é
    mais conferida. Sem a Saúde abrir, o teste é o Postar vídeo: abrindo a Biblioteca, a
    conta não está bloqueada e o aviso antigo também fica como retirado; quem chega aqui
    porque o Postar vídeo não abriu (postar_fechado) fica com o aviso. Sem aviso: None.
    Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    """
    ate = _suspensao_nas_notificacoes(d, agora)
    if not ate or suspensao_retirada(ate):
        return None
    try:
        xml = abrir_saude(d, agora)
        if pontos_de_penalidade(xml) is None:
            # A página pela metade pode ainda não mostrar o bloqueio: não vale como confirmação.
            raise Parada(MOTIVO_SEM_OS_PONTOS)
        na_saude = suspensao_na_tela(xml, agora)
    except Parada as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não confirmei a suspensão na Saúde do Vídeo: {ps.mascarar(e.motivo)}")
        if postar_fechado or not postar_abre(d):
            return ate
        logger.info("✅ [Robô Shopee Vídeo] O Postar vídeo abriu a Biblioteca: o aviso antigo de suspensão não vale mais.")
        na_saude = None
    if not na_saude:
        anotar_retirada(ate)
        return None
    return na_saude


def postar_abre(d):
    """
    O Postar vídeo abre a Biblioteca? Com a conta bloqueada, não abre (Motorola,
    23/10/2026). Só abre e olha: não escolhe vídeo nenhum, e o passo seguinte do robô
    começa de novo do início do app.
    """
    try:
        ir_ao_perfil(d)
        seguir(d, CAMINHO_GALERIA[:1])
    except Parada:
        return False
    return True


def _suspensao_nas_notificacoes(d, agora=None):
    """
    O fim da suspensão que o aviso nas Notificações (filtro Lives, Vídeos e ...) diz, ou
    None. Só toca na aba e no filtro e rola a lista: não abre nenhuma notificação.
    """
    try:
        ir_ao_inicio(d)
        tocar(d, ABA_DAS_NOTIFICACOES, 6)
        tocar(d, FILTRO_DOS_VIDEOS, 5)
        for vez in range(ROLADAS_NAS_NOTIFICACOES + 1):
            xml = tela(d)
            if any(PENALIDADE in el["texto"].casefold() for el in ps.elementos(xml)):
                gravar_estado(penalidade_vista_em=_momento(agora))
            ate = suspensao_na_tela(xml, agora)
            if ate:
                return ate
            if vez < ROLADAS_NAS_NOTIFICACOES:
                ps.rolar(d)
                pausa(2)
    except Parada as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não consegui olhar as Notificações: {ps.mascarar(e.motivo)}")
    return None


def abrir_galeria(d, agora=None):
    """
    Postar vídeo → Biblioteca. Com a conta de Shopee Vídeo suspensa, o Postar vídeo não
    abre nada (Motorola, 23/10/2026): sem a Biblioteca, o robô olha nas Notificações se
    é suspensão antes de dar a rodada por parada.
    """
    try:
        seguir(d, CAMINHO_GALERIA)
    except Parada:
        ate = ler_suspensao(d, agora, postar_fechado=True)
        if ate:
            raise Suspensa(ate) from None
        raise


# --- A Saúde do Vídeo e as punições (apelação: apelacoes_shopee_video.py) ---

def punicoes_na_tela(xml):
    """
    As punições que a lista Vídeos de Violação mostra: [{tipo, data, status, ponto}], na
    ordem da tela. O tipo é o texto logo antes de "Data de Punição:"; punição sem o status
    na tela (cortada embaixo) fica para depois de rolar.
    """
    achadas, anterior, atual = [], None, None
    for el in ps.elementos(xml):
        texto = " ".join(el["texto"].split())
        if not texto:
            continue
        if texto.startswith(DATA_DA_PUNICAO) and anterior:
            atual = {"tipo": anterior["texto"], "data": texto[len(DATA_DA_PUNICAO):].strip(), "status": "",
                     "ponto": ps._centro(anterior)}
        elif texto.startswith(STATUS_DA_APELACAO) and atual:
            atual["status"] = texto[len(STATUS_DA_APELACAO):].strip()
            achadas.append(atual)
            atual = None
        else:
            anterior = dict(el, texto=texto)
    return achadas


def pontos_de_penalidade(xml):
    """
    O número logo depois de "Ponto de Penalidade" na Saúde do Vídeo, ou None. Com a seção "Status
    da Saúde do Vídeo" na tela (a Account Health), o dela: a aba Live tem os pontos das lives. Sem
    ponto nenhum no trimestre, a Shopee põe um traço no lugar do número, com a frase SEM_PONTOS: 0.
    """
    elementos = [el for el in ps.elementos(xml) if el["texto"].strip()]
    inicio = next((i for i, el in enumerate(elementos) if STATUS_DO_VIDEO in ps._normal(el["texto"])), 0)
    for i, el in enumerate(elementos[inicio:], inicio):
        if "ponto de penalidade" in el["texto"].casefold():
            perto = [e["texto"].strip() for e in elementos[i + 1:i + 3]]
            seguinte = next((texto for texto in perto if texto.isdigit()), None)
            if seguinte:
                return int(seguinte)
            return 0 if _com_o_traco(perto) and any(SEM_PONTOS in ps._normal(e["texto"]) for e in elementos[i + 1:]) else None
    return None


# A Saúde do Vídeo no começo do trimestre, com a conta sem ponto nenhum (1/01/2027, 8h02): "-" no lugar do número e, embaixo, "O ponto
# de penalidade seria exibido aqui caso haja alguma atualização no seu acesso de publicação de vídeo."
SEM_PONTOS = "seria exibido aqui"
TRACOS = {"-", "–", "—", "−"}


def _com_o_traco(textos):
    return any(texto in TRACOS for texto in textos)


def _postado_como_no_removido(texto):
    """
    A data do post como a tela Removido escreve ("HH:MM:SS AAAA-MM-DD"): a "Apelação inválida" a escreve na outra
    ordem, e as duas punições do mesmo vídeo precisam da mesma data (apelacoes.mesmo_video).
    """
    for formato in ("%H:%M:%S %Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(texto, formato).strftime("%H:%M:%S %Y-%m-%d")
        except ValueError:
            continue
    return texto


def ler_removido(xml):
    """
    A tela Removido de uma punição (ou a de depois do recurso, a Apelo em Progresso ou a
    Apelação inválida): o título do vídeo (o texto logo antes do "Postado em"), a data do
    post, a explicação da Shopee e se ainda há o Apelar aqui.
    """
    elementos = [el for el in ps.elementos(xml) if el["texto"].strip()]
    titulo = postado = explicacao = ""
    for i, el in enumerate(elementos):
        texto = " ".join(el["texto"].split())
        if texto.startswith(POSTADO_EM):
            postado = _postado_como_no_removido(texto[len(POSTADO_EM):].strip().rstrip("."))
            titulo = " ".join(elementos[i - 1]["texto"].split()) if i else ""
            explicacao = next((" ".join(e["texto"].split()) for e in elementos[i + 1:]
                               if not e["texto"].strip().startswith(APELAR_AQUI)), "")
            break
    return {"titulo": titulo, "postado_em": postado, "explicacao": apelacoes.ler_explicacao(explicacao),
            "pode_apelar": tem(xml, APELAR_AQUI)}


def rascunho_do_post(titulo, postado_em):
    """
    O rascunho postado pelo robô que é o vídeo punido: pelo título (como o app lê, com
    ".." no lugar dos emojis) ou pela hora do post (a Shopee mostra "HH:MM:SS
    AAAA-MM-DD"), com até 20 min de diferença. None: o vídeo não é do robô.
    """
    postados = listar("postado")
    for r in postados:
        if r["titulo"] and titulo and (mesma_legenda(titulo, r["titulo"])
                                       or mesma_legenda(titulo, ps.como_o_android_le(r["titulo"]))):
            return r
    try:
        quando = datetime.strptime(postado_em, "%H:%M:%S %Y-%m-%d")
    except ValueError:
        return None
    for r in postados:
        try:
            if abs((datetime.strptime(r["postado_em"] or "", "%Y-%m-%d %H:%M:%S") - quando).total_seconds()) <= 20 * 60:
                return r
        except ValueError:
            continue
    return None


# O vídeo punido como Produto Irrelevante comparado com a foto do anúncio (apelacoes.comparar).
PROCESSO_DA_COMPARACAO = "punição: vídeo comparado com o anúncio"
SO_IGUAIS, COM_DIFERENCA = "só o que é igual", "com o que não bate"


def _quadros_do_mandado(mandado):
    """Os quadros do vídeo que foi ao Rafael, pelo arquivo do Telegram; [] sem ele."""
    if not mandado.get("arquivo_tg"):
        return []
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = os.path.join(pasta, "video.mp4")
        return apelacoes.quadros_do_video(arquivo) if avisar_rafael.baixar(mandado["arquivo_tg"], arquivo) else []


# Quanto a edição põe antes do vídeo, no máximo (a capa e a cena da frase): mais que isso, o arquivo não é o mesmo vídeo.
ATRASO_MAXIMO_DA_EDICAO = 10


def _atraso_da_edicao(postado, original):
    """Quantos segundos o vídeo postado tem antes do começo do original (a edição não corta nada); None sem poder medir."""
    duracoes = [videos.duracao(caminho) if caminho else 0 for caminho in (postado, original)]
    atraso = duracoes[0] - duracoes[1]
    return atraso if all(duracoes) and 0 <= atraso <= ATRASO_MAXIMO_DA_EDICAO else None


def _guardar_os_quadros(rascunho, agora=None):
    """
    Os quadros do vídeo que acabou de ir ao ar (o original, quando há) e a foto do produto dele, para o recurso de uma punição que venha:
    os arquivos do rascunho saem do servidor depois do post.
    """
    edicao = rascunho.get("edicao") or {}
    arquivo, foto = (next((caminho for caminho in caminhos if caminho and os.path.exists(caminho)), "") for caminhos in (
        (edicao.get("original"), rascunho.get("arquivo")), (*(rascunho.get("capas") or [])[:1], edicao.get("foto"))))
    try:
        if arquivo:
            postado = rascunho.get("arquivo")
            apelacoes.guardar_os_quadros(rascunho["id"], arquivo, foto, agora,
                                         0 if arquivo == postado else _atraso_da_edicao(postado, arquivo))
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Os quadros do vídeo postado não foram guardados: {type(e).__name__}")


def _quadros_e_foto(rascunho, mandado):
    """(os quadros do vídeo punido, a foto do anúncio dele): [] sem o vídeo e None sem a foto."""
    quadros, foto = apelacoes.quadros_guardados(rascunho["id"]) if rascunho else (_quadros_do_mandado(mandado), None)
    return quadros, foto or (ps.foto_do_produto({"link": (rascunho or mandado).get("link")}) if quadros else None)


def _comparar_com_o_anuncio(rascunho, mandado, nome):
    """
    O vídeo punido como Produto Irrelevante comparado com a foto do anúncio (apelacoes.comparar): o que é igual vai ao texto do recurso, e
    o que não bate, só ao aviso do Rafael. {} sem os quadros, sem a foto ou sem a resposta da IA: o recurso sai como sempre.
    """
    comparacao, porque, comeco = {}, "sem os quadros do vídeo", time.monotonic()
    ate_a_foto = 0
    try:
        quadros, foto = _quadros_e_foto(rascunho, mandado)
        ate_a_foto = time.monotonic() - comeco
        if quadros and foto:
            comparacao = asyncio.run(apelacoes.comparar(quadros, foto, nome))
        porque = "sem a resposta da IA" if quadros and foto else "sem a foto do anúncio" if quadros else porque
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O vídeo punido não foi comparado com o anúncio: {type(e).__name__}")
        porque = f"erro ({type(e).__name__})"
    resultado = COM_DIFERENCA if comparacao.get("diferentes") else SO_IGUAIS if comparacao.get("iguais") else porque
    registro_processos.registrar(REGISTRO, PROCESSO_DA_COMPARACAO, resultado, f"{ate_a_foto:.0f} s até ter os quadros e a foto, "
                                 f"{time.monotonic() - comeco - ate_a_foto:.0f} s na IA", ok=bool(comparacao) or None)
    return comparacao


def _mandado_punido(titulo):
    """Os textos do vídeo que o Rafael postou com os passos do assistente e que a punição mostra com este título; {} sem ele."""
    return assistente.mandado_com_o_titulo(lambda mandado: bool(titulo and mandado) and (
        mesma_legenda(titulo, mandado) or mesma_legenda(titulo, ps.como_o_android_le(mandado))))


# A IA escreve o recurso com o celular parado na tela da punição: cada modelo tem o tempo dos vídeos pedidos na hora
# (api_gemini.com_pressa), e os pedidos juntos, este prazo. Na amostra de 26/12/2026, modelos lentos levaram o texto a 10 minutos.
PRAZO_DA_IA_NO_RECURSO = 5 * 60


def _texto_da_apelacao(tipo, detalhe, rascunho):
    """
    O texto do recurso pela IA, com o que o robô sabe do vídeo: o do rascunho dele ou o do vídeo que o Rafael postou com os passos do
    assistente. Na punição de produto, com o que é igual entre o vídeo e a foto do anúncio, e só com isso quando a IA não responde na
    hora de escrever. Devolve (texto, observação).
    """
    if not detalhe["pode_apelar"]:
        return "", "A Shopee não mostra mais o Apelar aqui nesta punição: o prazo do recurso acabou."
    produtos, conferencia, fonte, mandado = [], "", "", {}
    if rascunho:
        produtos = rascunho["produtos"] or []
        fonte = rascunho.get("fonte") or ""
        try:
            conferencia = "; ".join(str(v) for v in json.loads(rascunho.get("conferencia") or "[]"))[:400]
        except (TypeError, ValueError):
            conferencia = ""
    else:
        mandado = _mandado_punido(detalhe["titulo"])
        produtos = [produto["nome"] for produto in mandado.get("produtos") or [] if produto.get("nome")]
    with ps.api_gemini.com_pressa(PRAZO_DA_IA_NO_RECURSO):
        comparacao = _comparar_com_o_anuncio(rascunho, mandado, produtos[0]) if produtos and apelacoes.de_produto(tipo) else {}
        if comparacao.get("diferentes") or comparacao and not comparacao["iguais"]:
            # A comparação de agora vê o que a de antes do post não viu: o texto não diz mais que é o mesmo produto em tudo.
            conferencia = ""
        ps.api_gemini.mais_tempo()
        texto, observacao = asyncio.run(apelacoes.gerar_texto(tipo, detalhe["explicacao"], detalhe["titulo"], produtos, conferencia, fonte,
                                                              comparacao=apelacoes.em_palavras(comparacao)))
    if not texto and apelacoes.texto_da_comparacao(comparacao):
        texto, observacao = apelacoes.texto_da_comparacao(comparacao), ""
    if apelacoes.em_palavras(comparacao):
        observacao = " ".join(filter(None, [observacao, "Comparei o vídeo com a foto do anúncio. "
                                            + apelacoes.em_palavras(comparacao)]))
    return texto, observacao


# Quantas punições a amostra do recurso refaz, da mais nova para a mais velha.
AMOSTRAS_DO_RECURSO = 2


def amostra_do_recurso(maximo=AMOSTRAS_DO_RECURSO):
    """
    No servidor, à mão (video_ia.yml, recurso-amostra): o texto do recurso das últimas punições de produto com o vídeo à mão, escrito de
    novo com o código de agora, num caso do Claude com os quadros do vídeo, a foto do anúncio e o que a IA comparou. Nada vai à Shopee nem
    ao Rafael, e o log só tem números.
    """
    pasta = casos_robo.guardar(None, "recurso", "amostra", "o texto do recurso, para o Claude ver")
    feitas = []
    tempos = [0.0, 0.0]
    for p in apelacoes.todas() if pasta else ():
        if len(feitas) >= maximo:
            break
        comeco = time.monotonic()
        rascunho = pegar(p["rascunho"]) if p["rascunho"] else None
        quadros, foto = _quadros_e_foto(rascunho, {} if rascunho else _mandado_punido(p["titulo"])) if apelacoes.de_produto(p["tipo"]) \
            else ([], None)
        if not quadros or not foto:
            continue
        com_os_dois = time.monotonic()
        texto, observacao = _texto_da_apelacao(p["tipo"], {"titulo": p["titulo"], "explicacao": "", "pode_apelar": True}, rascunho)
        tempos = [tempos[0] + com_os_dois - comeco, tempos[1] + time.monotonic() - com_os_dois]
        feitas.append({"titulo": p["titulo"], "enviado_antes": p["texto"], "texto": texto, "observacao": observacao})
        for n, imagem in enumerate([foto, *quadros]):
            with open(os.path.join(pasta, f"recurso_{len(feitas)}_{f'quadro_{n}' if n else 'anuncio'}.jpg"), "wb") as saida:
                saida.write(imagem)
    if pasta:
        with open(os.path.join(pasta, "recurso.json"), "w", encoding="utf-8") as saida:
            json.dump(feitas, saida, ensure_ascii=False, indent=1)
    print(f"Recurso: {len(feitas)} texto(s) de novo, com {', '.join(str(len(feita['texto'])) for feita in feitas) or '0'} caracteres; "
          f"{sum('Não bate' in feita['observacao'] for feita in feitas)} com algo que não bate; {tempos[0]:.0f} s até ter os quadros e a "
          f"foto, {tempos[1]:.0f} s até o texto (com os quadros e a foto de novo)")
    return 0 if feitas else 1


# --- O recurso automático (pedido do Rafael, 30/11/2026, no vídeo dele das 20:57) ---
# O robô recorre sozinho de cada punição nova que ainda tem o Apelar aqui, como o Rafael mostrou: na tela Removido, o
# Apelar aqui abre o Recurso (no alto, o link das Diretrizes da Comunidade; embaixo, a Razão para apelar, com o
# contador "N/200", e o Enviar). O robô toca no campo, escreve o texto da IA (o mesmo que o aviso mandava colar),
# confere o contador e toca no Enviar; o "Apelo em Progresso" confirma, e o voltar leva de novo à lista. Os únicos
# toques são o Apelar aqui, o campo e o Enviar: nunca o link das Diretrizes nem o "Ver todos" da explicação. O que
# não confirma (o Recurso que não abre, o texto que não fica, o contador diferente) não passa do Enviar: a punição
# fica pendente, com o aviso de sempre no privado (o texto para colar e os lembretes), e o caso fica guardado.
# Pedido do Rafael: DECISOES.md, Shopee Vídeo.
RAZAO_PARA_APELAR = "Razão para apelar"
ENVIAR_O_RECURSO = "Enviar"
APELO_EM_PROGRESSO = "Apelo em Progresso"
ESPERA_DO_RECURSO = 12
# O Enviar que não mostra o "Apelo em Progresso" pode ter enviado: em 26/12/2026, o app ficou na tela do Recurso com o texto no campo, e a
# lista já dizia "Em andamento" (o print do Rafael, minutos depois). O robô deu o recurso como não enviado, e o aviso pediu ao Rafael um
# que já tinha ido. Quem diz é a lista: a de logo depois (tentar_o_recurso) e, sem o recurso nela, a Saúde aberta de novo no fim da
# leitura (_recursos_que_entraram). Só o que nem assim aparece fica pendente, com o aviso. DECISOES.md, Shopee Vídeo.
SEM_O_APELO = "o Apelo em Progresso não apareceu depois do Enviar"
CONTADOR_DO_RECURSO = re.compile(r"(\d{1,3})\s*/\s*" + str(apelacoes.TAMANHO_DO_TEXTO))
VOLTAS_ATE_A_LISTA = 5
PROCESSO_DO_RECURSO = "punição: recurso automático"
SEM_O_CONTADOR = "o contador do Recurso não mostrou o texto"


def contador_do_recurso(xml):
    """O número do contador da Razão para apelar ("153/200" → 153), ou None sem ele na tela."""
    for el in ps.elementos(xml) if xml else []:
        achado = CONTADOR_DO_RECURSO.fullmatch(" ".join(el["texto"].split()))
        if achado:
            return int(achado.group(1))
    return None


def _letras_no_contador(texto):
    """As contas que o contador pode fazer do texto: as letras e as unidades de UTF-16 (o emoji conta 2 na página)."""
    return {len(texto), len(texto.encode("utf-16-le")) // 2}


def _so_o_texto(xml, alvo):
    """O centro do elemento cujo texto (ou descrição) é exatamente o alvo, ou None: nunca o que só começa assim."""
    procurado = ps._normal(alvo)
    el = next((el for el in (ps.elementos(xml) if xml else [])
               if procurado in (ps._normal(el["texto"]), ps._normal(el["descricao"]))), None)
    return ps._centro(el) if el else None


def _escrever_o_recurso(d, campo, texto):
    """
    Toca no campo da Razão para apelar, escreve o texto e confere o campo e o contador. Com o texto no campo e o
    contador sem ele (a página não contou a escrita), cola pela área de transferência, como o Rafael faz, e confere de
    novo. Devolve "" com o texto contado; senão, o motivo.
    """
    d.click(*ps._centro(campo))
    pausa(1)
    _esperar_o_teclado(d)
    ficou, letras, na_1a = _escrever_e_conferir(d, texto)
    if not ficou:
        return f"o texto não ficou no campo do Recurso ({letras} de {len(texto)} letras)"
    if na_1a:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_RECURSO, ESCRITO_NA_2A_VEZ, na_1a, ok=None)
    contador = contador_do_recurso(tela(d))
    if contador is None or contador in _letras_no_contador(texto):
        return ""
    ps.colar(d, texto)
    pausa(2)
    contador = contador_do_recurso(tela(d))
    if contador is None or contador in _letras_no_contador(texto):
        return ""
    return f"{SEM_O_CONTADOR} ({contador} de {len(texto)} letras)"


def _fotos_do_enviar(d):
    """As telas de logo depois do Enviar numa imagem (o aviso que o app mostra some em uns 3 s, e a leitura da tela não o vê), ou None."""
    try:
        return ps.fotos_do_toque(d)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Sem as fotos de depois do Enviar: {type(e).__name__}")
        return None


def _recorrer(d, texto, fotos):
    """
    Na tela Removido de uma punição: Apelar aqui → Recurso → o texto na Razão para apelar → Enviar, e espera o "Apelo
    em Progresso". Devolve "" quando ele apareceu; senão, o motivo (texto fixo, com números). Sem o texto contado no
    campo, nunca toca no Enviar. fotos: a lista que recebe as telas de logo depois dele.
    """
    xml = tela(d)
    ponto = ps.achar(xml, APELAR_AQUI)
    if not ponto:
        return "a tela da punição sem o Apelar aqui"
    if ps.proibido_no_ponto(xml, *ponto):
        return ps.RECUSA
    d.click(*ponto)
    pausa(4)
    xml = esperar_na_tela(d, RAZAO_PARA_APELAR, ESPERA_DO_RECURSO)
    if not xml:
        return "o Recurso não abriu depois do Apelar aqui"
    campo = next((el for el in ps.elementos(xml) if el["classe"] == "EditText"), None)
    if not campo:
        return "o Recurso sem o campo da Razão para apelar"
    motivo = _escrever_o_recurso(d, campo, texto)
    if motivo:
        return motivo
    xml = tela(d)
    enviar = _so_o_texto(xml, ENVIAR_O_RECURSO)
    if not enviar:
        return "o Recurso sem o Enviar"
    if ps.proibido_no_ponto(xml, *enviar):
        return ps.RECUSA
    d.click(*enviar)
    fotos.append(_fotos_do_enviar(d))
    pausa(1)
    if not esperar_na_tela(d, APELO_EM_PROGRESSO, ESPERA_DO_RECURSO):
        return SEM_O_APELO
    return ""


def _voltar_a_lista_da_saude(d):
    """Aperta voltar até a lista da Saúde do Vídeo (as punições com a Data de Punição) aparecer de novo."""
    for _ in range(VOLTAS_ATE_A_LISTA):
        if punicoes_na_tela(tela(d)):
            return
        d.press("back")
        pausa(3)
    if not punicoes_na_tela(tela(d)):
        raise Parada("não voltei à lista da Saúde do Vídeo depois do recurso")


def _a_punicao_na_tela(xml, punicao):
    """A mesma punição (o tipo e a data) na lista da tela, com o status de agora, ou None."""
    procurada = apelacoes.chave(punicao["tipo"], punicao["data"])
    return next((p for p in punicoes_na_tela(xml) if apelacoes.chave(p["tipo"], p["data"]) == procurada), None)


def _recorrida_na_lista(xml, punicao):
    """A lista na tela já mostra o recurso dessa punição como enviado (o status não é mais Não Recorrido)?"""
    na_lista = _a_punicao_na_tela(xml, punicao)
    return bool(na_lista) and apelacoes.recorrida_no_app(na_lista["status"])


def _registrar_o_recurso(texto, motivo, onde="", agora=None):
    """O resultado do recurso automático: só o resultado, o motivo fixo, o tamanho do texto e onde ele foi visto."""
    registro_processos.registrar(REGISTRO, PROCESSO_DO_RECURSO, "não enviado" if motivo else "enviado",
                                 motivo or f"{len(texto)} de {apelacoes.TAMANHO_DO_TEXTO} caracteres{onde}",
                                 ok=not motivo, agora=agora)


def tentar_o_recurso(d, texto, punicao, agora=None):
    """
    O recurso automático de uma punição, da tela Removido (_recorrer), e a volta à lista. Devolve "" quando o recurso
    foi enviado; senão, o motivo, com o caso guardado. Com o SEM_O_APELO e a lista ainda sem o recurso, o resultado só
    vai ao registro depois da conferência do fim da leitura (_recursos_que_entraram).
    """
    fotos = []
    try:
        motivo = _recorrer(d, texto, fotos)
    except Parada as e:
        motivo = e.motivo
    caso = _guardar_caso(d, "recurso", "não enviado", motivo, agora=agora) if motivo else None
    if caso and fotos and fotos[0]:
        fotos[0].save(os.path.join(caso, "depois_do_enviar.jpg"), quality=85)
    if motivo != SEM_O_APELO:
        _registrar_o_recurso(texto, motivo, agora=agora)
    _voltar_a_lista_da_saude(d)
    if motivo == SEM_O_APELO and _recorrida_na_lista(tela(d), punicao):
        casos_robo.tirar(caso)
        _registrar_o_recurso(texto, "", ", visto na lista da Saúde", agora)
        return ""
    return motivo


def _recursos_que_entraram(d, punicoes, agora=None):
    """
    As chaves das punições que a Saúde do Vídeo, aberta de novo, mostra com o recurso enviado. A Saúde que não abre de novo não diz nada, e
    cada uma fica pendente.
    """
    faltam, entraram = {apelacoes.chave(p["tipo"], p["data"]) for p in punicoes}, set()
    try:
        abrir_saude(d, agora)
    except Parada as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A Saúde não abriu de novo para conferir o recurso: {e.motivo}")
        return entraram
    for _ in range(ROLADAS_NA_SAUDE + 1):
        for p in punicoes_na_tela(tela(d)):
            chave = apelacoes.chave(p["tipo"], p["data"])
            if chave in faltam:
                faltam.discard(chave)
                if apelacoes.recorrida_no_app(p["status"]):
                    entraram.add(chave)
        if not faltam:
            break
        ps.rolar(d)
        pausa(3)
    return entraram


# --- O vídeo de Produto Irrelevante que o robô apaga (P183 2, P185 1 e P351 1; o caminho do vídeo de 30/11/2026) ---
# O vídeo removido pela Shopee fica na grade do Perfil em Shopee Vídeo com a marca "Removido por violar as diretrizes
# da comunidade" no lugar da capa. Aberto, mostra a mesma faixa no alto, "Este vídeo foi removido por violar as
# Diretrizes da Comunidade.", a legenda embaixo (cortada, com "... Veja mais") e, na coluna da direita, o Excluir (a
# lixeira), que abre o "Excluir vídeo?" com o Cancelar e o Confirmar. O robô procura na grade, de cima para baixo, os
# vídeos com a marca, abre um por um e só toca no Excluir quando a legenda é a do vídeo da punição (inteira, igual ao
# título; cortada, com LETRAS_PARA_APAGAR letras ou mais do começo dele) e de nenhum outro post do robô nem do vídeo de
# outra punição (_e_o_video_da_punicao); nunca num vídeo sem a marca de removido. O vídeo que o robô não postou (o do
# modo assistente ou o postado à mão, P351 1) é conferido do mesmo jeito, pelo título lido na punição. A capa não
# aparece no vídeo removido: a conferência é pela legenda. Depois do Confirmar, confere que o vídeo saiu da tela. O que
# não dá certo conta uma tentativa (apelacoes.TENTATIVAS_DE_APAGAR), com o caso guardado; na última, o Rafael recebe o
# pedido para apagar à mão. Quais punições: apelacoes.para_apagar. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
MARCA_DE_REMOVIDO = "removido por violar"
REMOVIDO_NO_VIDEO = "este vídeo foi removido por violar"
EXCLUIR = "Excluir"
EXCLUIR_VIDEO = "Excluir vídeo?"
CONFIRMAR = "Confirmar"
# A grade rola devagar, um quarto da tela por vez (ps.rolar_a_lista_devagar, sem embalo): nenhuma linha passa sem ser
# vista. O vídeo removido já aberto (o quadro dele na mesma linha, com os mesmos vizinhos, na altura em que a rolagem o
# deixa) não é aberto de novo; a grade é lida de novo depois de cada volta, porque ela pode voltar noutra altura.
ROLADAS_PARA_APAGAR = 80
# Quanto a grade sobe a cada rolada devagar (a fração da altura da tela) e a folga ao reconhecer o mesmo quadro.
SUBIDA_DA_GRADE = (ps.ARRASTO_DA_LISTA[0] - ps.ARRASTO_DA_LISTA[1]) / 100
FOLGA_DA_SUBIDA = 0.4
ABERTOS_PARA_APAGAR = 15
ESPERA_DO_VIDEO_REMOVIDO = 9
APAGAR_POR_LEITURA = 1
PROCESSO_DE_APAGAR = "punição: apagar o vídeo"
LEGENDA_DE_OUTRO = "a legenda do vídeo removido não é a do vídeo da punição"
LEGENDA_DE_DOIS = "a legenda do vídeo removido serve a mais de um vídeo"
# Para apagar, a legenda do vídeo removido tem de identificar o post: inteira, igual ao título dele, ou, cortada pelo
# app, com pelo menos estas letras do começo dele (sem os espaços). A legenda curta que só é o começo do título (outro
# vídeo do mesmo produto, com um título mais curto) nunca basta.
LETRAS_PARA_APAGAR = 30


def removidos_na_grade(xml):
    """Onde tocar em cada vídeo da grade do Perfil com a marca de removido pela Shopee, de cima para baixo."""
    elementos = ps.elementos(xml) if xml else []
    if _video_removido_aberto(xml):
        return []
    quadros = quadros_da_lista(xml)
    pontos = []
    for marca in (el for el in elementos if ps._normal(el["texto"] or el["descricao"]).startswith(MARCA_DE_REMOVIDO)):
        centro = ps._centro(marca)
        quadro = next((q for q in quadros if ps._dentro(centro, q["caixa"])), None)
        pontos.append(ps._centro(quadro) if quadro else centro)
    return sorted(set(pontos), key=lambda p: (p[1], p[0]))


def _assinatura_na_grade(xml, ponto):
    """
    O quadro da grade nesse ponto pela linha dele: a posição na linha e os textos dos quadros da linha (o número de
    visualizações de cada vizinho, a marca de removido). O mesmo quadro, depois de rolar, tem a mesma assinatura.
    """
    quadros = quadros_da_lista(xml)
    quadro = next((q for q in quadros if ps._dentro(ponto, q["caixa"])), None)
    if not quadro:
        return None
    textos = [el for el in ps.elementos(xml) if el["texto"].strip()]
    linha = sorted((q for q in quadros if abs(q["caixa"][1] - quadro["caixa"][1]) <= 20), key=lambda q: q["caixa"][0])
    return linha.index(quadro), tuple(tuple(ps._normal(el["texto"]) for el in textos
                                            if ps._dentro(ps._centro(el), q["caixa"])) for q in linha)


def _grade_na_tela(xml):
    """A grade como a tela mostra (cada quadro inteiro e os textos dele): igual depois de rolar, a lista acabou."""
    textos = [el for el in ps.elementos(xml) if el["texto"].strip()] if xml else []
    return tuple((tuple(q["caixa"]), tuple(ps._normal(el["texto"]) for el in textos
                                            if ps._dentro(ps._centro(el), q["caixa"]))) for q in quadros_da_lista(xml))


def _ja_aberto(abertos, assinatura, ponto, rolada, subida):
    """
    O quadro removido nesse ponto já foi aberto? Pela assinatura dele (_assinatura_na_grade) na altura em que as roladas
    desde a abertura o deixam (subida: quanto a grade sobe por rolada, em pixels); sem a assinatura, só na mesma tela.
    """
    for assinatura_aberta, ponto_aberto, rolada_aberta in abertos:
        if assinatura is None or assinatura_aberta is None:
            perto = abs(ponto[1] - ponto_aberto[1]) <= 30 and abs(ponto[0] - ponto_aberto[0]) <= 30
            if rolada == rolada_aberta and perto:
                return True
            continue
        esperado = ponto_aberto[1] - (rolada - rolada_aberta) * subida
        if assinatura == assinatura_aberta and abs(ponto[1] - esperado) <= subida * FOLGA_DA_SUBIDA:
            return True
    return False


def _video_removido_aberto(xml):
    """A tela é a de um vídeo removido pela Shopee, aberto ("Este vídeo foi removido por violar...")?"""
    return any(ps._normal(el["texto"]).startswith(REMOVIDO_NO_VIDEO) for el in (ps.elementos(xml) if xml else []))


def legenda_do_removido(xml):
    """
    A legenda do vídeo removido aberto: a da caixa "video caption" (como no feed), ou o texto que termina no "Veja mais"
    do corte. "" sem ela.
    """
    elementos = ps.elementos(xml) if xml else []
    for caixa in (el for el in elementos if ps._normal(el["descricao"]).startswith("video caption")
                  and ps._normal(el["descricao"]) != "video caption user"):
        texto = next((el["texto"] for el in elementos if el["texto"].strip()
                      and ps._dentro(ps._centro(el), caixa["caixa"])), "")
        if texto:
            return texto
    return next((el["texto"] for el in elementos if "veja mais" in ps._normal(el["texto"])), "")


def legenda_que_identifica(legenda, titulo):
    """
    A legenda do vídeo removido aberto identifica o post com esse título? Inteira (sem o corte do app), só igual ao
    título; cortada ("..." ou "Veja mais"), pelo começo, com pelo menos LETRAS_PARA_APAGAR letras. Mais exigente que
    legenda_do_post, que basta para achar o post, mas não para apagar.
    """
    partes = re.split(r"\.\.\.|…|Veja mais", legenda or "")
    lida, cortada = ps._o_que_conta(partes[0]), len(partes) > 1
    for texto in (titulo, ps.como_o_android_le(titulo)):
        inteiro = ps._o_que_conta(texto)
        if lida and inteiro and (lida == inteiro or (cortada and len(lida) >= LETRAS_PARA_APAGAR
                                                     and inteiro.startswith(lida))):
            return True
    return False


def _e_o_video_da_punicao(legenda, punicao, rascunho, postados, punicoes=()):
    """
    A legenda do vídeo removido aberto é a do vídeo da punição (o título lido na punição ou o do rascunho do robô,
    legenda_que_identifica; o vídeo que o robô não postou, sem o rascunho, só pelo da punição, P351 1) e de nenhum
    outro post do robô nem do vídeo de outra punição (pelo começo, legenda_do_post, que pega mais)? Devolve "" quando
    é; senão, o motivo.
    """
    titulos = [punicao["titulo"] or ""] + ([rascunho["titulo"] or ""] if rascunho else [])
    if not any(legenda_que_identifica(legenda, titulo) for titulo in titulos):
        return LEGENDA_DE_OUTRO
    outros = [r["titulo"] for r in postados if not rascunho or r["id"] != rascunho["id"]]
    outros += [q["titulo"] for q in punicoes if q["id"] != punicao["id"] and not apelacoes.mesmo_video(punicao, q)]
    if any(titulo and legenda_do_post(legenda, titulo) for titulo in outros):
        return LEGENDA_DE_DOIS
    return ""


def _excluir_o_aberto(d, legenda):
    """
    No vídeo removido aberto: Excluir → "Excluir vídeo?" → Confirmar, e confere que o vídeo saiu da tela. Devolve ""
    quando saiu; senão, o motivo. Sem o "Excluir vídeo?" na tela, nunca toca no Confirmar.
    """
    xml = tela(d)
    ponto = _so_o_texto(xml, EXCLUIR)
    if not ponto:
        return "o vídeo removido aberto sem o Excluir"
    if ps.proibido_no_ponto(xml, *ponto):
        return ps.RECUSA
    d.click(*ponto)
    pausa(2)
    xml = esperar_na_tela(d, EXCLUIR_VIDEO, ESPERA_DO_VIDEO_REMOVIDO)
    confirmar = _so_o_texto(xml, CONFIRMAR) if xml and _so_o_texto(xml, EXCLUIR_VIDEO) else None
    if not confirmar:
        return "o Excluir vídeo? não abriu com o Confirmar"
    d.click(*confirmar)
    pausa(5)
    xml = tela(d)
    if _so_o_texto(xml, EXCLUIR_VIDEO):
        return "o Excluir vídeo? continuou na tela depois do Confirmar"
    if _video_removido_aberto(xml) and _so_o_texto(xml, EXCLUIR) and legenda_do_removido(xml) == legenda:
        return "o vídeo removido continuou na tela depois do Confirmar"
    return ""


def _de_volta_a_grade(d, roladas):
    """Volta do vídeo removido aberto à grade do Perfil; fora da mesma altura, abre o Perfil e rola de novo."""
    d.press("back")
    pausa(4)
    xml = tela(d)
    if not _video_removido_aberto(xml) and removidos_na_grade(xml):
        return xml
    ir_ao_perfil(d)
    for _ in range(roladas):
        ps.rolar_a_lista_devagar(d)
        pausa(3)
    return tela(d)


def apagar_um(d, punicao, agora=None):
    """
    Apaga no Perfil o vídeo da punição (apelacoes.para_apagar): rola a grade, abre cada vídeo com a marca de removido
    e exclui o que é o da punição (_e_o_video_da_punicao). Devolve "" quando apagou; senão, o motivo. A legenda que
    serve a mais de um vídeo (outro post do robô ou o vídeo de outra punição) para tudo: nada é apagado. Sem o post do
    robô (o vídeo que ele não postou, P351 1, ou o post que já saiu do banco), só pelo título da punição.
    """
    rascunho = pegar(punicao["rascunho"]) if punicao["rascunho"] else None
    postados, punicoes = listar("postado"), apelacoes.todas()
    subida = d.window_size()[1] * SUBIDA_DA_GRADE
    ir_ao_perfil(d)
    abertos, vistas, anterior, telas = [], set(), None, 0
    for rolada in range(ROLADAS_PARA_APAGAR + 1):
        if rolada:
            ps.rolar_a_lista_devagar(d)
            pausa(3)
        xml = tela(d)
        telas += 1
        grade = _grade_na_tela(xml)
        if rolada and grade == anterior:
            break
        anterior = grade
        while True:
            ponto = next((p for p in removidos_na_grade(xml)
                          if not _ja_aberto(abertos, _assinatura_na_grade(xml, p), p, rolada, subida)), None)
            if not ponto:
                break
            if len(abertos) >= ABERTOS_PARA_APAGAR:
                return f"não achei o vídeo entre os {len(abertos)} removidos abertos na grade"
            abertos.append((_assinatura_na_grade(xml, ponto), ponto, rolada))
            d.click(*ponto)
            pausa(4)
            aberto = None
            for _ in range(max(1, ESPERA_DO_VIDEO_REMOVIDO // 3)):
                aberto = tela(d)
                if _video_removido_aberto(aberto):
                    break
                pausa(3)
            if not _video_removido_aberto(aberto):
                return "o vídeo com a marca de removido não abriu como removido"
            legenda = legenda_do_removido(aberto)
            if legenda not in vistas:
                vistas.add(legenda)
                motivo = _e_o_video_da_punicao(legenda, punicao, rascunho, postados, punicoes)
                if not motivo:
                    return _excluir_o_aberto(d, legenda)
                if motivo != LEGENDA_DE_OUTRO:
                    return motivo
            xml = _de_volta_a_grade(d, rolada)
    return f"não achei o vídeo na grade ({len(abertos)} removido(s) aberto(s) em {telas} tela(s))"


def apagar_os_recusados(d, agora=None):
    """
    Apaga o vídeo de cada punição de apelacoes.para_apagar (o do robô e, P351 1, o que ele não postou), até
    APAGAR_POR_LEITURA por leitura da Saúde, e avisa no privado. A que não sai conta uma tentativa; a legenda que
    serve a mais de um vídeo e a última tentativa param de vez, com o pedido ao Rafael para apagar à mão. Devolve
    quantos apagou.
    """
    apagados = 0
    for punicao in apelacoes.para_apagar()[:APAGAR_POR_LEITURA]:
        try:
            motivo = apagar_um(d, punicao, agora)
        except Parada as e:
            motivo = e.motivo
        titulo = punicao["titulo"][:150]
        if not motivo:
            apelacoes.marcar_apagado(punicao, agora)
            apagados += 1
            registro_processos.registrar(REGISTRO, PROCESSO_DE_APAGAR, "apagado", ok=True, agora=agora)
            avisar(f"🗑️ Robô da Shopee Vídeo: apaguei o vídeo marcado como Produto Irrelevante "
                   f"(punição de {punicao['data_punicao']}), depois do recurso recusado:\n🎬 {titulo}\n\n"
                   "Antes do Excluir, conferi no Perfil que o vídeo removido era esse, pela legenda.")
            continue
        vezes = apelacoes.contar_tentativa_de_apagar(punicao, de_vez=motivo == LEGENDA_DE_DOIS)
        registro_processos.registrar(REGISTRO, PROCESSO_DE_APAGAR, "não apagado",
                                     f"{motivo}; tentativa {vezes} de {apelacoes.TENTATIVAS_DE_APAGAR}", ok=False,
                                     agora=agora)
        _guardar_caso(d, "apagar", "não apagado", motivo, agora=agora)
        if vezes >= apelacoes.TENTATIVAS_DE_APAGAR:
            avisar(f"🗑️ Robô da Shopee Vídeo: não consegui apagar o vídeo marcado como Produto Irrelevante (punição "
                   f"de {punicao['data_punicao']}, recurso recusado), e parei de tentar ({motivo}):\n🎬 {titulo}\n\n"
                   f"Apague à mão: {apelacoes.CAMINHO_PARA_APAGAR}. Se você já apagou, pode ignorar.")
    return apagados


# Os seguidores do perfil em Shopee Vídeo, um número por dia (os últimos DIAS_DOS_SEGUIDORES),
# lidos no Perfil quando o robô passa por ele para a Saúde do Vídeo: o checkup mostra se
# sobem. Escolha do Rafael (P70): DECISOES.md, Shopee Vídeo.
CHAVE_SEGUIDORES = "shopee_video_seguidores"
DIAS_DOS_SEGUIDORES = 35


def seguidores_na_tela(xml):
    """O número logo acima de "Seguidores" no Perfil em Shopee Vídeo ("1,2K" → 1200), ou None."""
    elementos = ps.elementos(xml) if xml else []
    rotulo = next((el for el in elementos if ps._normal(el["texto"]) == "seguidores"), None)
    if not rotulo:
        return None
    x, y = ps._centro(rotulo)
    for el in elementos:
        ex, ey = ps._centro(el)
        if el is not rotulo and el["texto"].strip() and abs(ex - x) <= 80 and y - 100 <= ey < y:
            return interacoes.contagem(el["texto"])
    return None


def anotar_seguidores(xml, agora=None):
    """Guarda os seguidores de hoje (a leitura mais nova do dia); devolve o número ou None."""
    numero = seguidores_na_tela(xml)
    if numero is None:
        return None
    hoje = agora_br(agora).strftime("%Y-%m-%d")

    def anotar(guardado):
        dias = guardado.setdefault("dias", {})
        dias[hoje] = numero
        for dia in sorted(dias)[:-DIAS_DOS_SEGUIDORES]:
            del dias[dia]

    db.atualizar_config(CHAVE_SEGUIDORES, anotar)
    return numero


def _entrada_da_saude(xml):
    """
    Onde tocar no Centro do criador para abrir a Saúde do Vídeo, ou None. No app de antes, o
    nome do quadro Saúde do Vídeo não aceita toque: o que aceita na mesma linha (o "Melhoria
    Necessária", "Bom"...) ou, sem ele, a frase logo abaixo. No de agora (Creator Center,
    04/11/2026), o "Vídeo: ..." do alto da tela.
    """
    elementos = ps.elementos(xml) if xml else []
    rotulo = next((el for el in elementos if ps._normal(el["texto"]) == ps._normal(SAUDE_DO_VIDEO)), None)
    if rotulo:
        x, y = ps._centro(rotulo)
        na_linha = [el for el in elementos
                    if el["clicavel"] and abs(ps._centro(el)[1] - y) <= 60 and ps._centro(el)[0] > x]
        abaixo = [el for el in elementos if el["clicavel"] and y < ps._centro(el)[1] <= y + 200]
        return ps._centro((na_linha or sorted(abaixo, key=lambda el: ps._centro(el)[1]) or [rotulo])[0])
    novo = next((el for el in elementos
                 if any(ps._normal(el[campo]).startswith(ENTRADA_DA_SAUDE) for campo in ("texto", "descricao"))), None)
    return ps._centro(novo) if novo else None


def _na_aba_da_live(xml):
    """A Account Health aberta na aba Live (os pontos das lives), sem a lista dos vídeos?"""
    return any(tem(xml, texto) for texto in NA_ABA_DA_LIVE) and not tem(xml, VIDEOS_DE_VIOLACAO)


def _esperar_a_saude(d):
    """
    Relê a Saúde do Vídeo, que carrega pela rede (os títulos antes do número), até aparecerem os
    Vídeos de Violação e o número do Ponto de Penalidade. Aberta na aba Live (a Account Health),
    toca uma vez na aba Vídeo. O traço no lugar do número (sem ponto nenhum, pontos_de_penalidade)
    só vale em duas leituras seguidas: ele pode ser o lugar do número que a rede ainda traz. Devolve
    a tela com os Vídeos de Violação (com o número, se ele chegou a tempo), ou None.
    """
    vista, trocou, com_o_traco = None, False, False
    voltas = max(1, ESPERA_DA_SAUDE // 3)
    for volta in range(voltas + 1):
        xml = tela(d)
        aba = None if trocou or not _na_aba_da_live(xml) else next(
            (el for el in ps.elementos(xml) if ps._normal(el["texto"]) == ps._normal(ABA_DO_VIDEO)), None)
        if aba:
            d.click(*ps._centro(aba))
            trocou = True
        elif tem(xml, VIDEOS_DE_VIOLACAO):
            vista, pontos, antes = xml, pontos_de_penalidade(xml), com_o_traco
            com_o_traco = pontos == 0 and _com_o_traco(el["texto"].strip() for el in ps.elementos(xml))
            if pontos is not None and (antes or not com_o_traco):
                return xml
        if volta < voltas:
            pausa(3)
    return vista


def abrir_saude(d, agora=None):
    """
    Perfil em Shopee Vídeo → Centro do criador → a Saúde do Vídeo (_entrada_da_saude: o quadro do
    app de antes ou o "Vídeo: ..." do de agora) → a aba Vídeo. De passagem pelo Perfil, anota os
    seguidores. Devolve a tela da Saúde; sem o número dos pontos, só se ele não chegou a tempo.
    """
    ir_ao_perfil(d)
    anotar_seguidores(tela(d), agora)
    botao, espera, _quadro = CAMINHO_CENTRO_DO_CRIADOR[0]
    # O Perfil mostra o alto (os números e o Postar vídeo) antes do resto, que vem pela rede: em
    # 13/11, às 00:28, o Centro do criador ainda não estava na tela 8 s depois do toque no Perfil.
    # O robô relê a tela por até ESPERA_A_MAIS_NO_CAMINHO antes de dar a leitura por parada.
    if not esperar_na_tela(d, botao, ESPERA_A_MAIS_NO_CAMINHO):
        raise Parada(f"não achei {botao} na tela")
    tocar(d, botao, espera)
    xml, ponto = None, None
    voltas = max(1, ESPERA_DA_SAUDE // 3)
    for volta in range(voltas + 1):
        xml = tela(d)
        ponto = _entrada_da_saude(xml)
        if ponto or volta == voltas:
            break
        pausa(3)
    if not ponto:
        raise Parada("o Centro do criador não mostrou a Saúde do Vídeo")
    if ps.proibido_no_ponto(xml, *ponto):
        raise Parada(ps.RECUSA)
    d.click(*ponto)
    pausa(8)
    saude = _esperar_a_saude(d)
    if not saude:
        raise Parada("a Saúde do Vídeo não abriu")
    return saude


def _guardar_a_punicao(punicao, detalhe, rascunho, texto, observacao, motivo, agora=None):
    """
    Guarda uma punição lida. motivo: "" com o recurso enviado (com o aviso, uma vez, no privado), o porquê de ele não ter saído (a
    observação do aviso para recorrer à mão) ou None, sem recurso a mandar.
    """
    if motivo:
        observacao = " ".join(filter(None, [observacao, "O robô tentou recorrer sozinho e não conseguiu "
                                            f"({motivo}): recorra pelo app com o texto abaixo."]))
    ident = apelacoes.guardar(punicao["tipo"], punicao["data"], punicao["status"], detalhe["titulo"],
                              detalhe["postado_em"], rascunho["id"] if rascunho else None,
                              (rascunho or {}).get("fonte") or "", texto, observacao,
                              pode_apelar=detalhe["pode_apelar"], agora=agora, recorrida_pelo_robo=motivo == "")
    if motivo == "":
        avisar(apelacoes.aviso_do_recurso(apelacoes.pegar(ident)))


def ler_saude(d, agora=None):
    """
    Lê a Saúde do Vídeo: a suspensão, os pontos de penalidade e cada punição. Punição nova:
    abre a tela dela e lê o vídeo (também a já recorrida no app, para saber de que vídeo é);
    sem recurso, pede à IA o texto e recorre sozinho (tentar_o_recurso), com um aviso no
    privado; o recurso que não sai fica pendente em apelacoes_shopee_video, e o bot_mestre a
    manda no privado com o texto para colar e lembra de hora em hora. Punição já conhecida
    só atualiza o status (recorrida no app = o lembrete para). No fim, apaga o vídeo do robô
    marcado como Produto Irrelevante com o recurso recusado (apagar_os_recusados). Devolve
    (novas, total, pontos). Pedidos do Rafael: DECISOES.md, Shopee Vídeo.
    """
    # A tentativa conta para a leitura do dia mesmo se der errado: a Saúde que não abre não
    # pode tomar todas as rodadas do dia no lugar dos rascunhos.
    gravar_estado(saude_tentada_em=_momento(agora))
    xml = abrir_saude(d, agora)
    pontos = pontos_de_penalidade(xml)
    if pontos is None:
        # Sem o número, a página não carregou inteira: a punição que ainda não apareceu pareceria
        # tirada, a suspensão acabada e os pontos zerados. Os da última leitura continuam valendo
        # (a escada dos posts por dia, P145), e a parada guarda o caso com a tela.
        raise Parada(MOTIVO_SEM_OS_PONTOS)
    ate = suspensao_na_tela(xml, agora)
    if ate:
        if guardar_suspensao(ate):
            avisar_suspensao(ate)
    else:
        # Sem o bloqueio na Saúde: se o robô esperava a suspensão, ela saiu antes do prazo.
        suspensao_acabou_antes(agora)
    vistas, novas, completa, aceitas, recusadas, por_conferir = set(), 0, False, [], [], []
    for _ in range(ROLADAS_NA_SAUDE + 1):
        andou = False
        while True:
            punicao = next((p for p in punicoes_na_tela(tela(d))
                            if apelacoes.chave(p["tipo"], p["data"]) not in vistas), None)
            if not punicao:
                break
            vistas.add(apelacoes.chave(punicao["tipo"], punicao["data"]))
            andou = True
            antes = apelacoes.situacao_de(punicao["tipo"], punicao["data"])
            ja_recorrida = apelacoes.recorrida_no_app(punicao["status"])
            if antes:
                ident = apelacoes.guardar(punicao["tipo"], punicao["data"], punicao["status"], agora=agora)
                if antes in (apelacoes.PENDENTE, apelacoes.RECORRIDA) and apelacoes.aceita_no_app(punicao["status"]):
                    aceitas.append(apelacoes.pegar(ident))
                elif (antes in (apelacoes.PENDENTE, apelacoes.RECORRIDA)
                      and apelacoes.recusada_no_app(punicao["status"])):
                    recusadas.append(apelacoes.pegar(ident))
                continue
            d.click(*punicao["ponto"])
            pausa(7)
            xml = tela(d)
            if not tem(xml, POSTADO_EM):
                # A tela da punição não abriu: o voltar sairia da lista. A nova sem recurso fica para a próxima
                # leitura; a já recorrida no app entra sem o vídeo, para o status ser acompanhado.
                logger.warning("⚠️ [Robô Shopee Vídeo] A tela de uma punição não abriu na Saúde do Vídeo.")
                if ja_recorrida:
                    apelacoes.guardar(punicao["tipo"], punicao["data"], punicao["status"], agora=agora)
                continue
            detalhe = ler_removido(xml)
            if apelacoes.recusada_no_app(punicao["status"]):
                _guardar_a_tela_da_recusa(d, detalhe, agora)
            rascunho = rascunho_do_post(detalhe["titulo"], detalhe["postado_em"])
            texto, observacao, motivo = "", "", None     # None: sem recurso a mandar
            if not ja_recorrida:
                texto, observacao = _texto_da_apelacao(punicao["tipo"], detalhe, rascunho)
                texto = apelacoes.texto_para_copiar({"texto": texto, "tipo": punicao["tipo"],
                                                     "titulo": detalhe["titulo"],
                                                     "fonte": (rascunho or {}).get("fonte") or ""})
            if texto and detalhe["pode_apelar"]:
                # Pedido do Rafael (30/11/2026): o robô recorre sozinho. Volta à lista com ou sem o recurso enviado.
                motivo = tentar_o_recurso(d, texto, punicao, agora)
            else:
                d.press("back")
                pausa(4)
            if motivo == SEM_O_APELO:
                # Só é guardada depois da conferência do fim: pendente, o aviso para recorrer à mão já sairia.
                por_conferir.append((punicao, detalhe, rascunho, texto, observacao))
            else:
                _guardar_a_punicao(punicao, detalhe, rascunho, texto, observacao, motivo, agora)
            if ja_recorrida:
                continue
            novas += 1
            if apelacoes.de_produto(punicao["tipo"]):
                parar_os_produtos_a_mais(punicao, rascunho)
        if not andou:
            completa = True
            break
        ps.rolar(d)
        pausa(3)
    entraram = _recursos_que_entraram(d, [vez[0] for vez in por_conferir], agora) if por_conferir else set()
    for punicao, detalhe, rascunho, texto, observacao in por_conferir:
        entrou = apelacoes.chave(punicao["tipo"], punicao["data"]) in entraram
        _registrar_o_recurso(texto, "" if entrou else SEM_O_APELO, ", visto na Saúde aberta de novo", agora)
        _guardar_a_punicao(punicao, detalhe, rascunho, texto, observacao, "" if entrou else SEM_O_APELO, agora)
    if completa:
        # A recusada volta para a lista com a data da recusa: antes de contar o que sumiu, as duas viram uma.
        for p in apelacoes.juntar_as_renovadas(vistas, agora):
            if p["situacao"] == apelacoes.RECUSADA:
                recusadas.append(p)
            elif p["situacao"] == apelacoes.ACEITA:
                aceitas.append(p)
        # Na virada do trimestre, os pontos zeram sozinhos: não contam como caídos pelo recurso (pontos_de_agora).
        for p in apelacoes.retirar_ausentes(vistas, agora, cairam=pontos < (apelacoes.pontos_de_agora(agora=agora) or 0)):
            if p["situacao"] == apelacoes.RETIRADA:
                aceitas.append(p)
            else:
                avisar(f"🔎 Robô da Shopee Vídeo: a punição {p['tipo']} ({p['data_punicao']}) saiu da lista da Saúde do Vídeo, mas os "
                       f"pontos não caíram ({pontos}). Ainda não sei o resultado do recurso: a próxima leitura confere de novo.")
    _anotar_os_resultados(aceitas, recusadas, agora)
    for p in aceitas:
        avisar(f"🎉 Robô da Shopee Vídeo: o recurso da punição {p['tipo']} ({p['data_punicao']}) deu certo: a Shopee "
               "a tirou ou marcou como aceita na Saúde do Vídeo. Parei de lembrar dela.")
    for p in recusadas:
        apagar = apelacoes.pedido_para_apagar(p)
        avisar(f"❌ Robô da Shopee Vídeo: a Shopee não aceitou o recurso da punição {p['tipo']} ({p['data_punicao']}). "
               "Os pontos dela continuam na Saúde do Vídeo." + (f"\n\n{apagar}" if apagar else ""))
    antes = ler_estado()
    gravar_estado(saude_lida_em=_momento(agora), saude_pontos=pontos, saude_punicoes=len(vistas))
    _seguir_os_pontos(antes.get("saude_pontos") if antes.get("saude_lida_em") else None, pontos, agora)
    _apagar_junto(d, agora)
    _sair_sem_salvar(d)
    return novas, len(vistas), pontos


# O resultado de cada recurso no registro (o checkup o mostra), para o Claude ler o texto dele, escrever a lição e melhorar o próximo
# (licoes_recursos.md), e a tela da punição depois da recusa num caso: o que a Shopee escreve nela, e se ainda dá para recorrer.
# Pedido do Rafael (26/12/2026): DECISOES.md, Shopee Vídeo.
PROCESSO_DO_RESULTADO = "punição: resultado do recurso"
PROCESSO_DA_TELA_DA_RECUSA = "punição: tela do recurso recusado"


def _anotar_os_resultados(aceitas, recusadas, agora=None):
    """O resultado de cada recurso, com a regra da punição e quanto a Shopee levou para responder, quando se sabe a hora do envio."""
    for punicoes, resultado in ((aceitas, "aceito"), (recusadas, "recusado")):
        for p in punicoes:
            horas = ""
            if p.get("recorrida_em"):
                enviado = datetime.strptime(p["recorrida_em"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                horas = f", {(agora_br(agora) - enviado).total_seconds() / 3600:.0f} h depois do envio"
            registro_processos.registrar(REGISTRO, PROCESSO_DO_RESULTADO, resultado, f"{p['tipo']}{horas}", ok=None, agora=agora)


def _guardar_a_tela_da_recusa(d, detalhe, agora=None):
    """A tela da punição com o recurso recusado, aberta na leitura da Saúde: vai a um caso, e o registro diz se ainda há o Apelar aqui."""
    casos_robo.guardar(d, "saude", "recurso recusado", "a tela da punição depois da recusa, para o Claude ler", passo="saude", agora=agora)
    registro_processos.registrar(REGISTRO, PROCESSO_DA_TELA_DA_RECUSA,
                                 "ainda com o Apelar aqui" if detalhe["pode_apelar"] else "sem o Apelar aqui", ok=None, agora=agora)


def _seguir_os_pontos(antes, pontos, agora=None):
    """
    A leitura da Saúde mudou o degrau dos pontos (P145): o plano de hoje do robô, feito à meia-noite com os de antes, é
    refeito na hora (o do modo assistente se refaz sozinho, assistente.estado_do_dia), e o Rafael sabe quantos vídeos por dia
    ficam. Na volta de 02/01/2027, com os pontos zerando só depois da leitura de 1º/01, o dia sairia com o teto de 2.
    Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
    """
    config, plano = ler_config(), db.ler_config(CHAVE_DIA, {}) or {}
    do_plano = (plano.get("feito_com") or {}).get("pontos") if plano.get("data") == agora_br(agora).strftime("%Y-%m-%d") else None
    if do_plano is not None and apelacoes.degrau_dos_pontos(do_plano) != apelacoes.degrau_dos_pontos(pontos):
        replanejar_hoje(config, agora)
    texto = aviso_dos_pontos(antes, pontos, config, agora) if antes is not None else ""
    if texto:
        avisar(texto)


def aviso_dos_pontos(antes, pontos, config, agora=None):
    """Quantos vídeos por dia ficam quando os pontos mudam de degrau, para o privado do Rafael; "" no mesmo degrau."""
    if apelacoes.degrau_dos_pontos(antes) == apelacoes.degrau_dos_pontos(pontos):
        return ""
    # A faixa de quem posta agora: a do robô ou, com ele pausado, a do modo assistente.
    piso, topo = config["robo_limite_min"], config["robo_limite_max"]
    if config["robo_pausado"] and config.get("limite_min") and config.get("limite_max"):
        piso, topo = config["limite_min"], config["limite_max"]
    de, ate, teto = apelacoes.faixa_pelos_pontos(piso, topo, pontos)
    faixa = "nenhum" if teto == 0 else f"{de} a {ate}" if ate > de else str(de)
    if pontos < antes:
        texto = (f"🎉 Shopee Vídeo: os pontos de punição caíram de {antes} para {pontos}. Os vídeos por dia "
                 + (f"voltam para a sua faixa inteira ({faixa})" if teto is None else f"sobem para {faixa}"))
    else:
        texto = (f"⚠️ Shopee Vídeo: os pontos de punição subiram de {antes} para {pontos}. Os vídeos por dia descem para "
                 f"{faixa}, até os pontos baixarem (recurso aceito) ou zerarem em {apelacoes.quando_zeram(agora)}")
    if suspensa(config, agora):
        return f"{texto}. A conta volta a postar em {quando_acaba(suspenso_ate(config))}."
    return f"{texto}. Já vale no plano de hoje."


def _apagar_junto(d, agora=None):
    """Os vídeos para apagar, depois da leitura da Saúde: erro aqui não desfaz a leitura (já guardada)."""
    if not apelacoes.para_apagar():
        return
    try:
        apagar_os_recusados(d, agora)
    except Verificacao:
        raise
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao apagar o vídeo da punição: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DE_APAGAR, f"erro ({type(e).__name__})", ok=False, agora=agora)


def saude_do_dia_pendente(agora=None):
    """O robô ainda não tentou ler a Saúde do Vídeo hoje? (uma vez por dia)"""
    return not (ler_estado().get("saude_tentada_em") or "").startswith(agora_br(agora).strftime("%Y-%m-%d"))


# A Saúde do Vídeo com o robô pausado pelo curso o dia todo (P348 2, 30/11/2026: DECISOES.md, Shopee Vídeo): 1 vez por
# dia, de manhã, a partir da HORA_DA_SAUDE_NO_CURSO, entre uma aula e outra (nenhuma aula é cortada). A Saúde e, desde a
# P457 1 (23/12/2026), as visualizações da grade do Perfil, em uns 5 a 7 min com a vitrine (P406 1), e o celular volta ao
# curso: a punição nova é recorrida pelo robô, como antes do curso (o recurso que não
# sai chega no privado com o texto, lembrar_apelacoes), e o vídeo do robô com o recurso recusado é apagado (alguns
# minutos a mais, só quando há um). A leitura que não chega à Saúde (o celular fora, a tela apagada) é pedida de novo
# depois de ESPERA_DA_SAUDE_NO_CURSO; a tentada no dia, também pelo Gerar Apelação ⚖️, vale pelo dia.
HORA_DA_SAUDE_NO_CURSO = 8
ESPERA_DA_SAUDE_NO_CURSO = timedelta(hours=1)


def pausado_pelo_curso(config):
    """
    O robô está parado durante o curso o dia todo (P332 1): pausado pelo curso ou já pausado quando ele começou
    (pausado_pelo_curso_em, painel_shopee_video.pausa_do_curso)? A pausa sem o celular fica de fora: nela, nada se lê.
    """
    motivo = config.get("robo_pausa_motivo") or ""
    return (cursos_robo.curso_o_dia_todo() and bool(config.get("robo_pausado")) and motivo != MOTIVO_DA_DESCONEXAO
            and (motivo == cursos_robo.MOTIVO_DA_PAUSA or bool(config.get("pausado_pelo_curso_em"))))


def saude_no_curso_pendente(config, agora=None):
    """
    Com o robô pausado pelo curso, a Saúde do Vídeo do dia espera o celular (P348 2)? Já é de manhã (a partir da
    HORA_DA_SAUDE_NO_CURSO), ela não foi tentada hoje e a última vez pedida para ela tem ESPERA_DA_SAUDE_NO_CURSO
    ou mais.
    """
    momento = agora_br(agora)
    if not pausado_pelo_curso(config) or momento.hour < HORA_DA_SAUDE_NO_CURSO or not saude_do_dia_pendente(momento):
        return False
    return (ler_estado().get("saude_no_curso_em") or "") <= _momento(momento - ESPERA_DA_SAUDE_NO_CURSO)


def anotar_a_saude_no_curso(agora=None):
    """A leitura do curso saiu para o celular agora: sem chegar à Saúde, a próxima só depois da espera."""
    gravar_estado(saude_no_curso_em=_momento(agora))


def soltar_a_saude_no_curso():
    """A leitura do curso não chegou ao celular, que já estava com o explorar do Claude: ela volta a valer na folga seguinte."""
    gravar_estado(saude_no_curso_em="")


def saude_pedida_pelo_recurso(agora=None):
    """
    O Rafael tocou em Já recorri numa punição e o resultado ainda não saiu: a Saúde é
    lida de hora em hora (a última tentativa tem 1 h ou mais). Escolha do Rafael:
    DECISOES.md, Shopee Vídeo.
    """
    if not apelacoes.esperando_resultado(agora):
        return False
    return (ler_estado().get("saude_tentada_em") or "") <= _momento(agora_br(agora) - INTERVALO_DO_RECURSO)


def saude_pedida_pela_notificacao(agora=None):
    """
    O robô viu o aviso de penalidade nas Notificações depois da última leitura da Saúde,
    e ela tem mais de INTERVALO_DA_SAUDE: lê de novo para achar a punição nova.
    """
    estado = ler_estado()
    vista = estado.get("penalidade_vista_em") or ""
    ultima = max(estado.get("saude_lida_em") or "", estado.get("saude_tentada_em") or "")
    return bool(vista) and vista > ultima and ultima <= _momento(agora_br(agora) - INTERVALO_DA_SAUDE)


# A legenda e a comparação com o título ficam no postador, que o explorar também usa.
legenda_na_tela = ps.legenda_na_tela
mesma_legenda = ps.mesma_legenda


def video_do_rascunho(rascunho):
    """O vídeo no formato que as conferências do explorar usam, com os produtos que o rascunho anexou."""
    return {"id": rascunho["id_video"], "arquivo": rascunho["arquivo"], "link": rascunho["link"],
            "nome": (rascunho["produtos"] or [""])[0], "produtos": rascunho["produtos"] or []}


def anuncios_do(rascunho):
    """
    O nome de cada produto como o anúncio o tem (o da lista de Minhas Curtidas), na ordem do post: o que o rascunho
    guardou quando o post mostra o nome da IA (P265 1); nos de antes, os próprios produtos. É por ele que o robô
    procura cada produto na lista, na página dele e na API.
    """
    produtos = list(rascunho.get("produtos") or [])
    anuncios = list(rascunho.get("anuncios") or [])
    return anuncios if len(anuncios) == len(produtos) else produtos


def nomes_da_ia_do(rascunho):
    """{nome do anúncio: nome da IA} dos produtos do rascunho que levam o nome da IA no post (P265 1)."""
    return {anuncio: nome for anuncio, nome in zip(anuncios_do(rascunho), rascunho.get("produtos") or [])
            if anuncio != nome}


# --- Tirar produto no post (P123) ---
# Em Rascunhos do Robô, o Rafael marca os produtos que saem do post (Tirar Produto ➖) e aprova; na
# hora de postar, o robô os tira da tela final pelo X de cada um, confere a tela final e posta. O
# Canal Afiliados e a medição das vendas recebem só os que ficaram, e sempre fica pelo menos 1.
# Escolha do Rafael (02/11, P123): DECISOES.md, Shopee Vídeo.
PROCESSO_DE_TIRAR = "tirar produto no post"


def pode_tirar(rascunho):
    """
    O rascunho deixa tirar produto? Com 2 produtos ou mais, cada um com o seu link: no vídeo de
    link, o do link e os produtos a mais; no Ver Produtos, um link por produto.
    """
    nomes = rascunho.get("produtos") or []
    if len(nomes) < 2:
        return False
    if rascunho.get("links_dos_produtos"):
        return len(rascunho["links_dos_produtos"]) == len(nomes)
    return len(rascunho.get("mais_produtos") or []) + 1 == len(nomes)


def _posicao_da_capa(caminho):
    """A posição do produto (1, 2, ...) pelo nome do arquivo da foto de capa ({ident}_capa_{n}); None se não diz."""
    achado = re.search(r"_capa_(\d+)\.", os.path.basename(caminho or ""))
    return int(achado.group(1)) if achado else None


def com_os_que_ficam(rascunho):
    """
    O rascunho só com os produtos que ficam no post, sem os que o Rafael marcou para tirar: os
    nomes, o link (o do 1º que fica, no vídeo de link), os produtos a mais, os links do Ver
    Produtos, os itens da medição, as fotos de capa e as marcas, renumeradas. A conferência da
    tela final no post, o Canal Afiliados e a medição das vendas saem daqui. Sem marca (ou com
    todas, o que o painel não deixa), o mesmo rascunho.
    """
    nomes = list(rascunho.get("produtos") or [])
    tirar = {n for n in rascunho.get("tirar") or [] if 1 <= n <= len(nomes)}
    ficam = [n for n in range(1, len(nomes) + 1) if n not in tirar]
    if not tirar or not ficam or not pode_tirar(rascunho):
        return rascunho
    nova = {antiga: posicao for posicao, antiga in enumerate(ficam, 1)}

    def por_posicao(lista):
        return [lista[n - 1] for n in ficam] if len(lista) == len(nomes) else list(lista)

    filtrado = dict(rascunho, tirar=[], produtos=por_posicao(nomes),
                    anuncios=por_posicao(rascunho.get("anuncios") or []),
                    itens=por_posicao(rascunho.get("itens") or []),
                    capas=[c for c in rascunho.get("capas") or [] if _posicao_da_capa(c) not in tirar],
                    outras_capas=[nova[n] for n in rascunho.get("outras_capas") or [] if n in nova],
                    outra_cor=[nova[n] for n in rascunho.get("outra_cor") or [] if n in nova])
    if rascunho.get("links_dos_produtos"):
        # Ver Produtos: o link do rascunho é o do vídeo original; cada produto tem o seu.
        filtrado["links_dos_produtos"] = por_posicao(rascunho["links_dos_produtos"])
    else:
        produtos = por_posicao([{"link": rascunho["link"]}] + list(rascunho.get("mais_produtos") or []))
        filtrado.update(link=produtos[0]["link"], mais_produtos=produtos[1:])
    return filtrado


def campos_que_ficam(filtrado):
    """O que o rascunho postado guarda depois de tirar os produtos marcados (com_os_que_ficam)."""
    return {campo: filtrado[campo] for campo in ("produtos", "anuncios", "link", "mais_produtos", "itens", "capas",
                                                 "outras_capas", "outra_cor", "links_dos_produtos", "tirar")
            if campo in filtrado}


def avisar(texto):
    try:
        return avisar_rafael.mandar_texto(texto)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Aviso não chegou ao Rafael: {type(e).__name__}")
        return False


def avisar_foto(caminho, legenda):
    try:
        return avisar_rafael.mandar_foto(caminho, legenda)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Foto não chegou ao Rafael: {type(e).__name__}")
        return False


def avisar_video(caminho, legenda):
    try:
        return avisar_rafael.mandar_video(caminho, legenda)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Vídeo não chegou ao Rafael: {type(e).__name__}")
        return False


# --- Preparar um rascunho ---

def _candidatos_da_fonte(config, evitar=(), agora=None):
    """
    (id, arquivo, link, legenda) de cada vídeo da Fonte dos Vídeos do painel que nem o assistente mandou nem o robô usou
    (ids_usados), fora os de evitar (os que esgotaram as tentativas hoje e os que pagam menos que o mínimo,
    evitar_hoje) e o arquivo que o robô já levou ao Canal Afiliados, que volta pelo Viral (o loop; pedido do Rafael,
    30/10: DECISOES.md, Shopee Vídeo), do mais novo para o mais velho, sem abrir o link.
    O que o assistente ou um amigo só pulou sem o produto do link continua aqui
    (assistente.fora_da_fonte_do_robo).
    """
    fonte = config.get("fonte", assistente.FONTE_PADRAO)
    usados = ids_usados(agora) | set(evitar)
    with db.conexao() as con:
        mandados = assistente.fora_da_fonte_do_robo(con)
    for id_video, arquivo, link, legenda in assistente._candidatos(fonte if fonte in assistente.FONTES
                                                                      else assistente.FONTE_PADRAO):
        if (id_video in mandados or id_video in usados or not arquivo or not link
                or not os.path.exists(arquivo) or arquivo.lower().endswith(assistente.EXTENSOES_DE_IMAGEM)
                or pedidos_do_canal.ja_foi_ao_canal(arquivo)):
            continue
        yield id_video, arquivo, link, legenda


def _videos_da_fonte(config, evitar=(), agora=None):
    """Os vídeos da fonte (_candidatos_da_fonte), com o link de produto ou de vídeo (Ver Produtos; "de_video")."""
    for id_video, arquivo, link, legenda in _candidatos_da_fonte(config, evitar, agora):
        yield {"id": id_video, "arquivo": os.path.abspath(arquivo), "link": link, "nome": nome_da_legenda(legenda),
               "de_video": eh_video(asyncio.run(link_para_converter(link)))}


def proximo_video(config, evitar=(), agora=None):
    """O próximo vídeo da fonte (_videos_da_fonte), ou None sem nenhum."""
    return next(_videos_da_fonte(config, evitar, agora), None)


# Escolha do Rafael (10/11, P194 1): de 25/09 a 09/11, 2 produtos deram 70% da comissão, e os posts
# do robô ainda não tinham vendido. Entre os próximos VIDEOS_NA_ESCOLHA vídeos da fonte, o robô
# escolhe o de produto que paga mais por venda (o preço vezes a comissão do produto do link, pela API
# de afiliado; desde a P308 1, pesado pelos vendidos e com a nota boa na frente, PESOS_DOS_VENDIDOS
# abaixo) e deixa de lado, só no dia, o que paga menos de MINIMO_POR_VENDA reais (no dia
# seguinte ele é visto de novo: o preço e a comissão mudam). O vídeo de vários produtos (o link é de
# um vídeo, e os produtos ficam no Ver Produtos, que só o celular lê), o de produto sem oferta e o de
# produto já postado ficam na vez deles, como antes (o primeiro vira rascunho; os outros ficam de
# lado): um produto antes deles na fila só passa na frente se pagar o mínimo. O registro diz só
# posições e contagens (o checkup é público); o valor vai no rascunho (coluna valor). O de vários
# produtos passa pelo mínimo depois de aberto no celular (P200 1, conferir_o_minimo_do_ver_produtos).
# DECISOES.md, Shopee Vídeo.
VIDEOS_NA_ESCOLHA = 10
MINIMO_POR_VENDA = 2.0
PROCESSO_DA_ESCOLHA = "escolha pelo valor por venda"
# O curso escolhe primeiro o que vende: o valor por venda de cada produto da escolha vale vezes o peso dos vendidos do
# anúncio (PESOS_DOS_VENDIDOS: 3 com 1.000 ou mais, 2 de 100 a 999, 1 com menos de 100), e o de nota abaixo de
# NOTA_DA_ESCOLHA (ou sem nota) só entra sem outro de nota boa. Ganha o de maior valor assim; o mínimo por venda
# continua no valor de verdade, e o rascunho guarda o valor por venda (coluna valor). Escolha do Rafael (26/11/2026,
# P308 1): DECISOES.md, Shopee Vídeo.
PESOS_DOS_VENDIDOS = ((1000, 3), (100, 2), (0, 1))
NOTA_DA_ESCOLHA = 4.5


def peso_dos_vendidos(vendas):
    """O peso dos vendidos do anúncio na escolha do vídeo (PESOS_DOS_VENDIDOS; P308 1)."""
    return next(peso for minimo, peso in PESOS_DOS_VENDIDOS if (vendas or 0) >= minimo)


def valor_na_escolha(valor, preco, vendidos):
    """
    Quanto o produto vale na escolha: o que paga por venda (valor), só a parte dos pedidos que costuma ficar no preço dele
    (vendas.parte_que_fica, P473 1), vezes o peso dos vendidos do anúncio (P308 1).
    """
    return valor * vendas.parte_que_fica(preco) * peso_dos_vendidos(vendidos)


# O vídeo de link de vídeo (Ver Produtos, com 1 produto ou vários) vai na vez dele e, aberto no celular,
# com o valor por venda de cada produto da lista (os do criador e os trocados pela loja que paga mais,
# trocar_os_do_ver_produtos), fica de lado só no dia se o que paga mais pagar menos de MINIMO_POR_VENDA,
# antes de anexar (o descurtir do fim tira o que ele curtiu), e o horário passa ao próximo vídeo. Não é
# falha: sem caso guardado, e a tentativa entra como "de lado". Sem o valor de nenhum (a API não achou
# nenhum pelo nome), segue como antes. Escolha do Rafael (11/11, P200 1): DECISOES.md, Shopee Vídeo.
MOTIVO_VER_PRODUTOS_ABAIXO = "os produtos do Ver Produtos pagam menos que o mínimo por venda"


class DeLadoNoDia(Parada):
    """O vídeo fica de lado só hoje pelo que paga (P200 1): o horário passa ao próximo vídeo, sem ser falha."""

    def __init__(self, motivo):
        super().__init__(motivo, do_video=True)


def melhor_valor_do_ver_produtos(produtos):
    """
    O que paga mais por venda entre os produtos do Ver Produtos, ou None sem o valor de nenhum: o 0 é a
    oferta que a API não achou pelo nome (ou sem o preço ou a comissão), não um produto que paga 0.
    """
    valores = [p["valor"] for p in produtos or [] if (p.get("valor") or 0) > 0]
    return max(valores) if valores else None


def conferir_o_minimo_do_ver_produtos(produtos):
    """DeLadoNoDia quando o que paga mais do Ver Produtos paga menos que MINIMO_POR_VENDA (P200 1); senão, nada."""
    melhor = melhor_valor_do_ver_produtos(produtos)
    if melhor is None or melhor >= MINIMO_POR_VENDA:
        return
    registro_processos.registrar(REGISTRO, PROCESSO_DA_ESCOLHA, "Ver Produtos abaixo do mínimo - de lado no dia",
                                 f"{len(produtos)} produto(s)", ok=None)
    raise DeLadoNoDia(f"{MOTIVO_VER_PRODUTOS_ABAIXO} (o que paga mais: {assistente._reais(melhor)} por venda)")
SEM_VIDEO_NA_FONTE = "nenhum vídeo da fonte com arquivo e link de produto para um rascunho"


def de_onde_veio_o_video(video, fonte):
    """A linha do aviso do começo do rascunho que diz qual vídeo da fonte o robô pegou (P194 1)."""
    nome_da_fonte = assistente.FONTES.get(fonte, fonte)
    if video.get("video_ia"):
        # A lista de onde o produto veio (P234 1), quando o andamento do vídeo a diz, e a época (P311 1).
        origem = video["video_ia"].get("origem")
        epoca = frase_do_bonus(video["video_ia"].get("epoca"), video["video_ia"].get("mais_vendido"), "P311 1",
                               video["video_ia"].get("cupom"), video["video_ia"].get("campeao"),
                               video["video_ia"].get("tendencia"), video["video_ia"].get("clima"))
        do_tipo = frase_do_irmao(video["video_ia"].get("irmao"))
        return (f"Vídeo: o vídeo de IA do dia, feito no Google Flow com o produto que paga mais por venda "
                f"({assistente._reais(video.get('valor') or 0)}){f' entre {origem}' if origem else ''}, "
                f"{SEM_POST_NEM_VIDEO_DE_IA} (P232 1, P234 1 e P312 1).{epoca}{do_tipo}\n"
                f"{flow.legenda_da_producao(video['video_ia'])}")
    if video.get("valor") is not None:
        quanto_cai = vendas.frase_do_que_fica(video.get("preco"))
        vendidos, nota = video.get("vendas") or 0, video.get("nota") or 0
        irmao = videos_dos_campeoes.irmao_de(video.get("id"))
        exclusiva = (f" É do mesmo tipo de um produto que já vendeu {_milhar(irmao)} unidades pelos seus vídeos."
                     if irmao else
                     " É de uma loja das suas Ofertas Exclusivas, com a comissão maior."
                     if videos_dos_campeoes.das_exclusivas(video.get("id")) else
                     " É de uma das lojas que mais pagam comissão na Shopee."
                     if videos_dos_campeoes.das_que_mais_pagam(video.get("id")) else "")
        if videos_dos_campeoes.eh_comercial(video.get("id")):
            qual = "novo dele" if videos_dos_campeoes.eh_de_campeao(video.get("id")) else "deste produto"
            exclusiva += f" Não há vídeo {qual} nos grupos: montei este com a foto do anúncio, sem o Flow."
        epoca = frase_do_bonus(video.get("epoca"), video.get("mais_vendido"), "P310 1", video.get("cupom"),
                               video.get("campeao"), video.get("tendencia"), video.get("clima"))
        do_dia = ("Vídeo: um novo de um produto que já vendeu pelos seus vídeos, o campeão do dia" if video.get("do_dia") else
                  f"Vídeo: o de maior valor pelas vendas entre os próximos {VIDEOS_NA_ESCOLHA} de {nome_da_fonte} ainda "
                  "não usados")
        return (f"{do_dia}: {assistente._reais(video['valor'])} por venda, {_milhar(vendidos)} vendidos (vale "
                f"{peso_dos_vendidos(vendidos)}x) e {_a_nota(nota)} (P194 1 e P308 1).{quanto_cai}"
                f"{epoca}{exclusiva}"
                + frase_dos_destaques(video.get("destaques")))
    return f"Vídeo: o mais novo de {nome_da_fonte} ainda não usado."


def frase_dos_destaques(quantos):
    """Quantos vídeos em destaque a página do produto já tem, para o aviso do rascunho; "" sem a contagem."""
    if quantos is None:
        return ""
    return (f" A página do produto já tem mais de {destaques.POUCOS} vídeos em destaque." if quantos > destaques.POUCOS else
            f" A página do produto tem {quantos} vídeo(s) em destaque: há lugar para este."
            if quantos else " A página do produto ainda não tem nenhum vídeo em destaque: há lugar para este.")


def _milhar(numero):
    """O número com o ponto do milhar (1.234)."""
    return f"{int(numero or 0):,}".replace(",", ".")


def _a_nota(nota):
    """A nota do anúncio no aviso (nota 4,8), ou "sem nota"."""
    return f"nota {nota:.1f}".replace(".", ",") if nota else "sem nota"


def evitar_hoje(config, agora=None):
    """Os vídeos que ficam fora da escolha hoje: os que esgotaram as tentativas e os abaixo do mínimo."""
    estado = estado_do_dia(config, agora)
    return estado.get("evitar", []) + estado.get("abaixo_do_minimo", [])


def _deixar_de_lado_no_dia(ids, config, agora=None):
    """Os vídeos que pagam menos que o mínimo ficam fora da escolha só hoje (no plano do dia)."""
    if not ids:
        return
    estado = estado_do_dia(config, agora)
    estado["abaixo_do_minimo"] = sorted(set(estado.get("abaixo_do_minimo", [])) | set(ids))
    db.salvar_config(CHAVE_DIA, estado)


# --- A época (P310 1) ---

# A próxima data do comércio, a até epocas.DIAS_DA_EPOCA dias: a IA diz quais produtos da escolha do vídeo (os próximos da
# fonte, P310 1, e os da lista do vídeo de IA, P311 1) combinam com ela (o tema da data ou o presente típico dela; o
# produto comum, que serve de presente em qualquer época, não), EPOCA_POR_PEDIDO por pedido, e o que combina conta
# como se pagasse BONUS_DA_EPOCA vezes mais. As datas de promoção geral (Black Friday, 11.11, Dia do Consumidor) ficam
# de fora: nelas todo produto vende. Sem data no prazo ou sem a resposta da IA, a escolha fica como antes. A resposta
# de cada produto (o número dele e se combina, nunca o nome) vale até a data passar (CHAVE_DA_EPOCA). O cupom do dia
# vem depois (a P313). Escolha do Rafael (26/11/2026, P310 1 e P311 1): DECISOES.md, Shopee Vídeo. As datas e os prazos
# (P460 2) ficam no epocas.py.
BONUS_DA_EPOCA = 1.5
EPOCA_POR_PEDIDO = 20
CHAVE_DA_EPOCA = "shopee_video_epoca"
PROCESSO_DA_EPOCA = "escolha pela época"
PROMPT_DA_EPOCA = """Hoje é {hoje}. A próxima data do comércio no Brasil é {nome}, em {data}. Para cada produto da \
lista, diga se ele combina com essa data: se as pessoas procuram esse produto por causa dela (o tema da data, como a \
decoração, a fantasia, a roupa, a comida ou o utensílio da festa, ou o presente típico dela, o que as lojas mostram na \
vitrine da data). O produto comum, que serve de presente em qualquer época do ano, não combina.

Responda SOMENTE com um JSON, sem nada antes ou depois: uma lista com um objeto por produto, na ordem da lista, cada \
um com "n" (o número do produto) e "combina" (true ou false).

Produtos:
{produtos}"""


# O produto que só serve para uma festa (a árvore, a fantasia, o ovo de Páscoa) não vende depois dela, e os vídeos dele
# seguem na fonte por uns 8 dias. Do dia da festa até epocas.DIAS_DEPOIS_DA_FESTA dias depois, ele conta
# PESO_DEPOIS_DA_FESTA do que vale: só vai quando não há outro melhor. A resposta da IA de cada produto fica em
# CHAVE_DA_FESTA_QUE_PASSOU, como a da época; sem ela, nada muda. Decisão do Claude pela P449 1, junto da P460 2
# (23/12/2026): DECISOES.md, Shopee Vídeo.
PESO_DEPOIS_DA_FESTA = 0.2
CHAVE_DA_FESTA_QUE_PASSOU = "shopee_video_festa_que_passou"
PROMPT_DA_FESTA_QUE_PASSOU = """Hoje é {hoje}. Já passou: {festas}. Para cada produto da lista, diga se ele só serve para \
essa festa, e por isso quase ninguém o compra agora: a decoração, a fantasia, a roupa, a louça, a embalagem ou a comida com \
o tema dela. O produto de uso no ano inteiro e o presente comum, mesmo muito vendidos na época da festa, não.

Responda SOMENTE com um JSON, sem nada antes ou depois: uma lista com um objeto por produto, na ordem da lista, cada \
um com "n" (o número do produto) e "combina" (true quando ele só serve para a festa que passou, ou false).

Produtos:
{produtos}"""


# O clima da estação também muda o que se procura (epocas.estacao): a IA diz de cada produto da escolha se o clima de agora, ou o que
# está chegando, faz as pessoas o procurarem mais, e ele conta como se pagasse BONUS_DO_CLIMA vezes mais, sem somar com os outros bônus e
# com menos peso do que a data; o do clima contrário conta PESO_FORA_DO_CLIMA do que vale. A resposta de cada produto vale até o fim da
# estação (CHAVE_DO_CLIMA). Pedido do Rafael (30/12/2026): DECISOES.md, Shopee Vídeo.
BONUS_DO_CLIMA = 1.3
PESO_FORA_DO_CLIMA = 0.5
CHAVE_DO_CLIMA = "shopee_video_clima"
A_FAVOR, CONTRA = 1, -1
_CLIMAS = {"a favor": A_FAVOR, "contra": CONTRA, "igual": 0}
PROMPT_DO_CLIMA = """Hoje é {hoje}, e no Brasil é {estacao}. Nesta época, muita gente procura o que serve para {pede}. Para cada \
produto da lista, diga o que o clima faz com a procura por ele agora:
- "a favor": as pessoas compram mais esse produto por causa do clima de agora ou do que está chegando;
- "contra": ele é do clima contrário ({contrario}), e quase ninguém o compra agora;
- "igual": ele se vende do mesmo jeito o ano inteiro. É o caso da maioria dos produtos, e, na dúvida, é este.

Responda SOMENTE com um JSON, sem nada antes ou depois: uma lista com um objeto por produto, na ordem da lista, cada \
um com "n" (o número do produto) e "clima" ("a favor", "contra" ou "igual").

Produtos:
{produtos}"""


def frase_da_epoca(nome, pergunta):
    """A frase do aviso que diz que o produto combina com a época (P310 1 e P311 1), com o espaço na frente."""
    return (f" Combina com a época de {nome}: conta como se pagasse {round((BONUS_DA_EPOCA - 1) * 100)}% a mais "
            f"({pergunta}).")


def frase_do_bonus(epoca, mais_vendido, pergunta, cupom=False, campeao=False, tendencia=False, clima=""):
    """
    As frases do aviso que dizem por que o produto contou a mais na escolha: a época (frase_da_epoca, com a pergunta
    dela), a lista dos mais vendidos da semana (P324 1) ou a da Tendência, o mínimo do cupom do vídeo com valor e mínimo
    (P338 1), a venda pelos vídeos do Rafael nos últimos 7 dias e o clima (o nome da estação), sem somar nenhum deles. "" sem nenhum.
    """
    frase = frase_da_epoca(epoca, pergunta) if epoca else ""
    if mais_vendido:
        frase += (" Está também na lista dos mais vendidos da semana pela Shopee Vídeo, sem somar com a época (P324 1)."
                  if epoca else
                  " Está na lista dos mais vendidos da semana pela Shopee Vídeo: conta como se pagasse "
                  f"{round((BONUS_DOS_MAIS_VENDIDOS - 1) * 100)}% a mais (P324 1).")
    elif tendencia:
        frase += (" Também está entre os que mais cresceram na semana pela Shopee Vídeo, sem somar com a época."
                  if epoca else
                  " Está entre os que mais cresceram na semana pela Shopee Vídeo: conta como se pagasse "
                  f"{round((BONUS_DOS_MAIS_VENDIDOS - 1) * 100)}% a mais.")
    if cupom:
        frase += (" Custa também o mínimo do cupom do vídeo com valor e mínimo, sem somar (P338 1)."
                  if epoca or mais_vendido or tendencia else
                  " Custa o mínimo do cupom do vídeo com valor e mínimo: conta como se pagasse "
                  f"{round((BONUS_DO_CUPOM - 1) * 100)}% a mais (P338 1).")
    if campeao:
        frase += (" Também já vendeu pelos seus vídeos nesta semana, sem somar." if frase else
                  " Já vendeu pelos seus vídeos nesta semana: conta como se pagasse "
                  f"{round((BONUS_DO_CAMPEAO - 1) * 100)}% a mais.")
    if clima:
        frase += (f" Também combina com o clima de agora ({clima.lower()}), sem somar." if frase else
                  f" Combina com o clima de agora ({clima.lower()}): conta como se pagasse "
                  f"{round((BONUS_DO_CLIMA - 1) * 100)}% a mais.")
    return frase


def frase_do_irmao(vendidos):
    """A frase do aviso do vídeo de IA de um irmão dos campeões (irmaos_para_o_video_de_ia); "" sem ser um."""
    return (f" É do mesmo tipo de um produto que já vendeu {_milhar(vendidos)} unidades pelos seus vídeos: conta como se pagasse "
            f"{round((BONUS_DO_CAMPEAO - 1) * 100)}% a mais.") if vendidos else ""


def _um_de_cada(resposta, quantos, ler):
    """[ler(objeto), ...] na ordem da lista, do JSON que a IA respondeu; None quando ela não dá a lista toda."""
    texto = str(resposta or "")
    try:
        lista = json.loads(texto[texto.index("["):texto.rindex("]") + 1])
        lidos = {int(objeto["n"]): ler(objeto) for objeto in lista}
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
    if set(lidos) != set(range(1, quantos + 1)):
        return None
    return [lidos[n] for n in range(1, quantos + 1)]


def ler_a_epoca(resposta, quantos):
    """[combina, ...] na ordem da lista, da resposta da IA (PROMPT_DA_EPOCA); None quando ela não dá a lista toda."""
    return _um_de_cada(resposta, quantos, lambda objeto: objeto.get("combina") is True)


def ler_o_clima(resposta, quantos):
    """[A_FAVOR, CONTRA ou 0, ...] na ordem da lista, da resposta da IA (PROMPT_DO_CLIMA); None quando ela não dá a lista toda."""
    return _um_de_cada(resposta, quantos, lambda objeto: _CLIMAS.get(str(objeto.get("clima")).strip().lower(), 0))


def _pela_ia(parte, montar, ler):
    """O que a IA respondeu (ler) de cada produto da parte ([{item, nome}]) ao pedido (montar(lista)), ou None sem resposta."""
    lista = "\n".join(f"{n}. {p['nome']}" for n, p in enumerate(parte, 1))
    try:
        resposta = asyncio.run(ps.api_gemini.gerar_texto_gemini(montar(lista)))
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A IA da época não respondeu: {type(e).__name__}")
        resposta = None
    return ler(resposta, len(parte))


def _perguntar_de_cada_um(produtos, marca, chave, montar, agora=None, ler=ler_a_epoca, so_guardadas=False):
    """
    {item: a resposta} dos produtos ([{item, nome}]) numa pergunta à IA (montar(lista) → o pedido; ler: sim ou não, ou a
    do clima), EPOCA_POR_PEDIDO por pedido, só pelos que ainda não têm a resposta guardada (em chave, enquanto a marca, a
    data, é a mesma). O que ficou sem resposta não entra. so_guardadas: só as respostas já guardadas, sem perguntar nada.
    """
    guardado = db.ler_config(chave, {}) or {}
    itens = dict(guardado.get("itens") or {}) if guardado.get("epoca") == marca else {}
    faltam = [] if so_guardadas else list({str(p["item"]): p for p in produtos if str(p["item"]) not in itens}.values())
    novos = {}
    for comeco in range(0, len(faltam), EPOCA_POR_PEDIDO):
        parte = faltam[comeco:comeco + EPOCA_POR_PEDIDO]
        lidos = _pela_ia(parte, montar, ler)
        if lidos is None:
            registro_processos.registrar(REGISTRO, PROCESSO_DA_EPOCA, "sem a resposta da IA",
                                         f"{len(parte)} produto(s)", ok=None, agora=agora)
        else:
            novos.update({str(p["item"]): lido for p, lido in zip(parte, lidos)})
    if novos:
        itens.update(novos)

        def guardar(dados):
            # A escolha dos vídeos da fonte e a do vídeo de IA gravam a mesma chave: cada uma junta as suas.
            if dados.get("epoca") != marca:
                dados.clear()
                dados["epoca"] = marca
            dados["itens"] = {**(dados.get("itens") or {}), **novos}
        db.atualizar_config(chave, guardar)
    return {str(p["item"]): itens[str(p["item"])] for p in produtos if str(p["item"]) in itens}


def clima_dos_produtos(produtos, agora=None, so_guardadas=False):
    """{item: A_FAVOR, CONTRA ou 0} dos produtos ([{item, nome}]) com o clima da estação de agora, pela IA; {} sem resposta nenhuma."""
    fim, nome = epocas.estacao(agora)
    pede, contrario = epocas.NO_CLIMA[nome]
    return _perguntar_de_cada_um(
        produtos, f"{fim.isoformat()} {nome}", CHAVE_DO_CLIMA,
        lambda lista: PROMPT_DO_CLIMA.format(hoje=agora_br(agora).strftime("%d/%m/%Y"), estacao=nome.lower(), pede=pede,
                                             contrario=contrario, produtos=lista), agora, ler_o_clima, so_guardadas)


def marcar_o_clima(produtos, agora=None, so_guardadas=False):
    """
    Os produtos ([{item, nome, epoca, ...}]) com "clima" (o nome da estação, no que ela faz vender mais, ou "") e "fora_do_clima" (o
    do clima contrário, menos quando ele é da próxima data do comércio).
    """
    clima = clima_dos_produtos([p for p in produtos if p.get("item") and p.get("nome")], agora, so_guardadas)
    nome = epocas.estacao(agora)[1]
    return [dict(p, clima=nome if clima.get(str(p.get("item"))) == A_FAVOR else "",
                 fora_do_clima=clima.get(str(p.get("item"))) == CONTRA and not p.get("epoca")) for p in produtos]


def combinam_com_a_data(produtos, data, nome, chave, agora=None, so_guardadas=False):
    """
    {item: combina} dos produtos ([{item, nome}]) com uma data do comércio (epocas), pela IA, com as respostas guardadas em
    chave (_perguntar_de_cada_um); {} sem resposta nenhuma. A busca dos vídeos da época a usa também (videos_da_epoca).
    """
    return _perguntar_de_cada_um(
        produtos, f"{data.isoformat()} {nome}", chave,
        lambda lista: PROMPT_DA_EPOCA.format(hoje=agora_br(agora).strftime("%d/%m/%Y"), nome=nome,
                                             data=data.strftime("%d/%m/%Y"), produtos=lista), agora, so_guardadas=so_guardadas)


def combinam_com_a_epoca(produtos, agora=None, so_guardadas=False):
    """
    ({item: combina}, a época) dos produtos ([{item, nome}]) pela próxima data do comércio (epocas.proxima_epoca), pela IA
    (combinam_com_a_data). ({}, None) sem data no prazo ou sem resposta nenhuma; sem a resposta da IA, valem só os já
    guardados (o que falta não combina). (P310 1 e P311 1)
    """
    epoca = epocas.proxima_epoca(agora)
    if not epoca or not produtos:
        return {}, epoca
    combinam = combinam_com_a_data(produtos, epoca[0], epoca[1], CHAVE_DA_EPOCA, agora, so_guardadas)
    if not combinam:
        # Sem nenhuma resposta, a época não entra na escolha nem no registro dela.
        return {}, None
    return {str(p["item"]): combinam.get(str(p["item"]), False) for p in produtos}, epoca


def so_da_festa_que_passou(produtos, agora=None, so_guardadas=False):
    """Os itens dos produtos ([{item, nome}]) que só servem para uma festa que passou há pouco, pela IA; sem ela, nenhum."""
    festas = epocas.festas_que_passaram(agora)
    if not festas or not produtos:
        return set()
    respostas = _perguntar_de_cada_um(
        produtos, ", ".join(f"{data.isoformat()} {nome}" for data, nome in festas), CHAVE_DA_FESTA_QUE_PASSOU,
        lambda lista: PROMPT_DA_FESTA_QUE_PASSOU.format(
            hoje=agora_br(agora).strftime("%d/%m/%Y"), produtos=lista,
            festas=" e ".join(f"{nome} ({data:%d/%m/%Y})" for data, nome in festas)), agora, so_guardadas=so_guardadas)
    return {item for item, so_dela in respostas.items() if so_dela}


# A lista dos mais vendidos da semana pela Shopee Vídeo (P324 1 e P325 1), que o robô lê uma vez por dia na área de
# afiliado (ler_os_mais_vendidos): na escolha dos próximos vídeos da fonte (P194 1) e na do produto do vídeo de IA
# (P234 1), o produto que está nela conta como se pagasse BONUS_DOS_MAIS_VENDIDOS vezes mais por venda, sem somar com a
# época (bonus_da_escolha: o da época e da lista conta uma vez só). Está na lista o produto de mesmo nome (a régua do
# nome na tela, ps.nome_na_pagina) e de preço a até PRECO_NA_LISTA% do da lista: dois anúncios de nome igual e preço
# bem diferente são outros produtos. A lista é da semana: vale por DIAS_DA_LISTA dias depois da leitura, e a leitura que
# para deixa valendo a de antes. Escolha do Rafael (28/11/2026, P324 1 e P325 1): DECISOES.md, Shopee Vídeo.
# A aba Tendência da mesma página tem os produtos cuja venda mais cresceu na semana (lista_da_tendencia): o que está nela e
# não na outra conta o mesmo tanto, sem somar. Decisão do Claude (25/12/2026, P449 1): DECISOES.md, Shopee Vídeo.
CHAVE_DOS_MAIS_VENDIDOS = "shopee_video_mais_vendidos"
BONUS_DOS_MAIS_VENDIDOS = 1.5
PRECO_NA_LISTA = 20
DIAS_DA_LISTA = 7


def lista_dos_mais_vendidos(agora=None):
    """Os produtos da última lista dos mais vendidos ([{posicao, nome, vendidos, preco, nota}]); [] sem ela no prazo."""
    dados = db.ler_config(CHAVE_DOS_MAIS_VENDIDOS, {}) or {}
    lido_em = dados.get("lido_em") or ""
    if not lido_em or lido_em < _momento(agora_br(agora) - timedelta(days=DIAS_DA_LISTA)):
        return []
    return list(dados.get("itens") or [])


def lista_da_tendencia(agora=None):
    """Os produtos da última leitura da aba Tendência ([{posicao, nome, vendidos, preco, nota}]); [] sem ela no prazo."""
    dados = db.ler_config(CHAVE_DOS_MAIS_VENDIDOS, {}) or {}
    if (dados.get("tendencia_em") or "") < _momento(agora_br(agora) - timedelta(days=DIAS_DA_LISTA)):
        return []
    return list(dados.get("tendencia") or [])


def na_lista_dos_mais_vendidos(nome, preco, lista):
    """O produto (o nome do anúncio e o preço "a partir de") está na lista dos mais vendidos? Sem o preço, só o nome."""
    if not nome:
        return False
    for item in lista:
        if not ps.nome_na_pagina(item.get("nome") or "", nome):
            continue
        da_lista = assistente._numero(item.get("preco"))
        if not preco or not da_lista or abs(preco - da_lista) <= da_lista * PRECO_NA_LISTA / 100:
            return True
    return False


def bonus_da_escolha(epoca, mais_vendido, cupom=False, campeao=False, tendencia=False, clima=""):
    """
    Quantas vezes o produto conta na escolha: o bônus da época (P310 1), o da lista dos mais vendidos (P324 1) ou da
    Tendência, o do cupom do vídeo com valor e mínimo que vale para o preço dele (P338 1), o do que já vendeu pelos
    vídeos do Rafael nos últimos 7 dias ou o do clima da estação, sem somar nenhum deles.
    """
    return max(BONUS_DA_EPOCA if epoca else 1, BONUS_DOS_MAIS_VENDIDOS if mais_vendido or tendencia else 1,
               BONUS_DO_CUPOM if cupom else 1, BONUS_DO_CAMPEAO if campeao else 1, BONUS_DO_CLIMA if clima else 1)


def marcar_os_campeoes(produtos, agora=None):
    """
    Os produtos ([{item, ...}]) com "campeao" (se venderam VENDAS_DO_CAMPEAO unidade ou mais pelos vídeos do Rafael nos
    últimos 7 dias, a mesma conta do campeão que volta antes, P323 1). Sem as vendas lidas, nenhum.
    """
    try:
        vendidos = _vendidos_por_item(agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] As vendas para a escolha não foram lidas: {type(e).__name__}")
        vendidos = {}
    return [dict(produto, campeao=vendidos.get(str(produto.get("item") or ""), 0) >= VENDAS_DO_CAMPEAO)
            for produto in produtos]


def marcar_o_cupom(produtos, agora=None):
    """
    Os produtos ([{preco, ...}]) com "cupom" (o cupom com valor e mínimo vale para o preço dele agora, P338 1, com a
    folga acima do mínimo, P388 1).
    """
    def vale(produto):
        cupom = cupom_para_o_preco(produto.get("preco"), agora)
        return bool(cupom) and not cupom.get("sem_folga")
    return [dict(produto, cupom=vale(produto)) for produto in produtos]


def marcar_os_mais_vendidos(produtos, agora=None):
    """
    Os produtos ([{nome, preco, ...}]) com "mais_vendido" (se estão na lista dos mais vendidos de agora, P324 1) e
    "tendencia" (se estão na da Tendência e não naquela).
    """
    lista, em_alta = lista_dos_mais_vendidos(agora), lista_da_tendencia(agora)

    def marcado(produto):
        nome, preco = produto.get("nome") or "", assistente._numero(produto.get("preco"))
        mais_vendido = na_lista_dos_mais_vendidos(nome, preco, lista)
        return dict(produto, mais_vendido=mais_vendido,
                    tendencia=not mais_vendido and na_lista_dos_mais_vendidos(nome, preco, em_alta))
    return [marcado(produto) for produto in produtos]


# Os Vídeos em Destaque da página de cada produto (destaques_shopee_video): no vídeo da estratégia que o Rafael mandou em
# 16/12/2026, é ali que quem vai comprar vê o vídeo, e só vale postar em produto com até 5. O robô conta, nas folgas do
# celular, os produtos dos próximos vídeos da fonte, e a na_ordem_da_escolha põe os que têm lugar na frente. Até
# DESTAQUES_POR_RODADA páginas por rodada, e nenhuma começa depois de SEGUNDOS_DOS_DESTAQUES. O registro, só números.
# Resposta do Rafael à P461 (24/12/2026): DECISOES.md, Shopee Vídeo.
PROCESSO_DOS_DESTAQUES = "vídeos em destaque"
DESTAQUES_POR_RODADA, SEGUNDOS_DOS_DESTAQUES = 4, 240


def destaques_por_contar(config, agora=None):
    """
    Os próximos vídeos da fonte ([(id, link)]) com o produto ainda sem contagem, sem abrir link nem usar o celular. Um
    erro aqui não para a rodada, que olha isto por último: a contagem fica para outra.
    """
    try:
        proximos = itertools.islice(_candidatos_da_fonte(config, evitar_hoje(config, agora), agora), VIDEOS_NA_ESCOLHA)
        return destaques.por_contar([(ident, link) for ident, _arquivo, link, _legenda in proximos], agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Vídeos em Destaque: a fonte não foi lida: {type(e).__name__}")
        return []


def contar_os_destaques(d, config, agora=None, limite=DESTAQUES_POR_RODADA, depois_de_cada=None):
    """
    Conta os Vídeos em Destaque dos produtos que faltam (destaques_por_contar), até `limite` páginas nesta vez, e guarda
    cada um. O vídeo sem oferta e o que paga menos que o mínimo por venda não entram na escolha: ficam olhados, sem abrir
    a página. A página que não dá para contar fica para o dia seguinte e não para os outros. depois_de_cada(número, o
    que deu): a tela de cada um para os casos, no explorar. Devolve o que aconteceu, só em números.
    """
    comeco, vistos, partes = time.monotonic(), 0, []
    for ident, link in destaques_por_contar(config, agora):
        if vistos >= limite or time.monotonic() - comeco > SEGUNDOS_DOS_DESTAQUES:
            break
        produto = _produto_do_link_do_video({"link": link}) or {}
        item, nome = str(produto.get("item") or ""), produto.get("nome") or ""
        if item and destaques.quantos_tem(item, agora) is not None:
            destaques.anotar(ident, item, agora=agora, contado=False)
            continue
        if not item or not nome or para_a_escolha({}, produto, 0)["valor"] < MINIMO_POR_VENDA:
            destaques.anotar(ident, item, None, agora)
            continue
        vistos += 1
        inicio = time.monotonic()
        # Como na curtida do produto (_curtir_os_produtos): o app no início, o link aberto e a página conferida.
        ir_ao_inicio(d)
        ps.limpar_aviso_rapido(d)
        ps.abrir_link(d, link)
        quantos, porque = None, "a página do produto não abriu"
        if _esperar_a_pagina_do_produto(d, a_mais=True):
            try:
                quantos, porque = destaques.contar_na_pagina(d, {"link": link, "produto": nome})
            except Exception as e:
                logger.warning(f"⚠️ [Robô Shopee Vídeo] Vídeos em Destaque não contados: {type(e).__name__}")
                porque = f"erro ({type(e).__name__})"
        # Na Verificação da Shopee, a rodada para aqui (tela).
        tela(d)
        destaques.anotar(ident, item, quantos, agora)
        passou = quantos is not None and quantos > destaques.POUCOS
        partes.append((f"mais de {destaques.POUCOS}" if passou else str(quantos) if quantos is not None else porque)
                      + f" ({time.monotonic() - inicio:.0f} s)")
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_DESTAQUES, "não contado" if quantos is None else "contado",
                                     partes[-1], ok=quantos is not None, agora=agora)
        if depois_de_cada:
            depois_de_cada(vistos, partes[-1])
    return f"vídeos em destaque: {'; '.join(partes) or 'nenhum produto a contar'}"


def _produto_do_link_do_video(video):
    """O produto do link do vídeo pela API de afiliado ({nome, preco, comissao, item}), ou None sem a oferta."""
    produtos, _ = asyncio.run(assistente.produtos_do_link(video["link"]))
    return produtos[0] if produtos else None


def para_a_escolha(video, produto, posicao):
    """
    O vídeo da fonte com o que a escolha olha do produto do link (a oferta da API: assistente.produtos_do_link): quanto
    paga por venda ("valor"), os vendidos, a nota e os "pontos", o valor_na_escolha (P194 1, P308 1 e P473 1).
    """
    preco, vendas = assistente._numero(produto.get("preco")), int(assistente._numero(produto.get("vendas")))
    valor = valor_por_venda(preco, assistente._numero(produto.get("comissao")))
    return {"pontos": valor_na_escolha(valor, preco, vendas), "valor": valor, "vendas": vendas,
            "nota": assistente._numero(produto.get("nota")), "posicao": posicao, "video": video,
            "item": str(produto.get("item") or ""), "nome": produto.get("nome") or "", "epoca": "", "clima": "", "preco": preco}


def com_os_bonus(opcoes, agora=None, so_guardadas=False):
    """
    (as opções, a época): cada opção (para_a_escolha) com os pontos do que combina com a próxima data do comércio (P310
    1), do que está na lista dos mais vendidos da semana (P324 1), do que custa o mínimo do cupom do vídeo com valor e
    mínimo (P338 1), do que já vendeu pelos vídeos do Rafael nos últimos 7 dias e do que o clima da estação faz vender
    mais (marcar_o_clima), sem somar nenhum deles (bonus_da_escolha); o que só serve para uma festa que passou há pouco
    conta PESO_DEPOIS_DA_FESTA do que vale, com "passou", e o do clima contrário, PESO_FORA_DO_CLIMA. Com uma só, os pontos
    não mudam, mas o "passou" vem: o grupo dos amigos não recebe esse vídeo. E "destaques", quantos vídeos em destaque a
    página do produto tem (None sem a contagem), que a na_ordem_da_escolha olha. so_guardadas: sem perguntar nada à IA, só com
    o que ela já respondeu desses produtos.
    """
    epoca, contados = None, destaques.contagens(agora)
    opcoes = [dict(opcao, destaques=contados.get(opcao["item"])) for opcao in
              marcar_os_campeoes(marcar_o_cupom(marcar_os_mais_vendidos(opcoes, agora), agora), agora)]
    com_nome = [o for o in opcoes if o["item"] and o["nome"]]
    if not so_guardadas:
        # As três perguntas à IA ao mesmo tempo, que uma depois da outra demoram mais do que a escolha do assistente espera. As respostas
        # ficam guardadas, e o resto daqui as lê de lá.
        perguntas = [so_da_festa_que_passou] + ([combinam_com_a_epoca, clima_dos_produtos] if len(opcoes) > 1 else [])
        with ThreadPoolExecutor(len(perguntas)) as ao_lado:
            for feita in [ao_lado.submit(contextvars.copy_context().run, perguntar, com_nome, agora) for perguntar in perguntas]:
                feita.result()
    passados = so_da_festa_que_passou(com_nome, agora, so_guardadas=True)
    for opcao in opcoes:
        opcao["passou"] = opcao["item"] in passados
    if len(opcoes) > 1:
        combinam, epoca = combinam_com_a_epoca(com_nome, agora, so_guardadas=True)
        for opcao in opcoes:
            if combinam.get(opcao["item"]):
                opcao["epoca"] = epoca[1]
        opcoes = marcar_o_clima(opcoes, agora, so_guardadas=True)
        for opcao in opcoes:
            opcao["pontos"] *= bonus_da_escolha(opcao["epoca"], opcao["mais_vendido"], opcao["cupom"], opcao["campeao"],
                                                opcao["tendencia"], opcao["clima"])
            opcao["pontos"] *= PESO_DEPOIS_DA_FESTA if opcao["passou"] else 1
            opcao["pontos"] *= PESO_FORA_DO_CLIMA if opcao["fora_do_clima"] else 1
    return opcoes, epoca


def na_ordem_da_escolha(opcoes):
    """
    As opções da que ganha à última: a nota abaixo de NOTA_DA_ESCOLHA só depois das de nota boa (P308 1); o produto com
    até 5 Vídeos em Destaque na página, onde o do Rafael tem lugar, antes do que ainda não foi contado (ou que quase ninguém
    compra), e o de mais que isso por último (a estratégia de 16/12/2026: destaques_shopee_video.lugar); e a de maior valor
    pelas vendas antes; no empate, a mais nova da fonte.
    """
    return sorted(opcoes, key=lambda opcao: (opcao["nota"] < NOTA_DA_ESCOLHA, lugar_na_escolha(opcao),
                                             -opcao["pontos"], opcao["posicao"]))


def lugar_na_escolha(opcao):
    """O lugar do vídeo dele na página do produto desta opção (destaques_shopee_video.lugar), pelos vendidos do anúncio."""
    return destaques.lugar(opcao.get("destaques"), opcao.get("vendas") or 0)


def escolher_o_video(config, evitar=(), agora=None, ja_postados=None, de_volta=()):
    """
    (o vídeo do próximo rascunho, ""), ou (None, o porquê) sem nenhum (P194 1). O de produto ganha
    "valor" (o que paga por venda), "vendas" e "nota" (do anúncio) e "posicao" (na fila dos próximos
    VIDEOS_NA_ESCOLHA). Entre os de produto, ganha o de maior valor pelos vendidos, com a nota boa na frente (P308 1).
    ja_postados: os produtos que ainda não voltam (produtos_que_nao_voltam); de_volta: os campeões que voltam antes,
    para o registro (P323 1).
    """
    candidatos = list(itertools.islice(_videos_da_fonte(config, evitar, agora), VIDEOS_NA_ESCOLHA))
    if not candidatos:
        return None, SEM_VIDEO_NA_FONTE
    if ja_postados is None:
        presos = produtos_ja_postados(agora)
        de_volta = campeoes_de_volta(agora, presos)
        ja_postados = presos - de_volta
    melhores, abaixo = [], []
    for posicao, video in enumerate(candidatos, 1):
        if not video["de_video"]:
            produto = _produto_do_link_do_video(video)
            if produto and str(produto.get("item") or "") not in ja_postados:
                opcao = para_a_escolha(video, produto, posicao)
                if opcao["valor"] < MINIMO_POR_VENDA:
                    abaixo.append(video["id"])
                else:
                    melhores.append(opcao)
                continue
        # O de vários produtos, o sem oferta e o já postado: na vez deles, se nenhum antes paga o mínimo.
        if melhores:
            break
        _deixar_de_lado_no_dia(abaixo, config, agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DA_ESCOLHA,
                                     "na vez dele: " + ("vídeo de vários produtos" if video["de_video"]
                                                        else "sem oferta ou já postado"),
                                     f"o {posicao}º de {len(candidatos)}; {len(abaixo)} abaixo do mínimo",
                                     ok=None)
        return video, ""
    _deixar_de_lado_no_dia(abaixo, config, agora)
    if not melhores:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_ESCOLHA, "todos abaixo do mínimo",
                                     f"{len(abaixo)} de {len(candidatos)}", ok=None)
        return None, f"os próximos {len(candidatos)} vídeos da fonte pagam menos que o mínimo por venda"
    melhores, epoca = com_os_bonus(melhores, agora)
    # Um por dia, o vídeo do produto que já vendeu pelos vídeos do Rafael ganha a escolha (videos_dos_campeoes).
    escolhido = videos_dos_campeoes.com_o_do_dia(na_ordem_da_escolha(melhores), agora)[0]
    da_epoca = sum(1 for melhor in melhores if melhor["epoca"])
    da_lista = sum(1 for melhor in melhores if melhor["mais_vendido"])
    em_alta = sum(1 for melhor in melhores if melhor["tendencia"])
    do_cupom = sum(1 for melhor in melhores if melhor["cupom"])
    do_clima = sum(1 for melhor in melhores if melhor["clima"])
    fora_do_clima = sum(1 for melhor in melhores if melhor.get("fora_do_clima"))
    passados = sum(1 for melhor in melhores if melhor.get("passou"))
    contados = sum(1 for melhor in melhores if melhor["destaques"] is not None)
    com_lugar = sum(1 for melhor in melhores if lugar_na_escolha(melhor) == destaques.COM_LUGAR)
    registro_processos.registrar(REGISTRO, PROCESSO_DA_ESCOLHA,
                                 ("o campeão do dia" if escolhido.get("do_dia") else "o de maior valor pelos vendidos")
                                 + ("" if escolhido["nota"] >= NOTA_DA_ESCOLHA else ", sem nota boa")
                                 + (", da época" if escolhido["epoca"] else "")
                                 + (", dos mais vendidos" if escolhido["mais_vendido"] else "")
                                 + (", da tendência" if escolhido["tendencia"] else "")
                                 + (", com o mínimo do cupom" if escolhido["cupom"] else "")
                                 + (", já vendeu pelos vídeos" if escolhido["campeao"] else "")
                                 + (", do clima" if escolhido["clima"] else ""),
                                 f"o {escolhido['posicao']}º de {len(candidatos)}; {len(abaixo)} abaixo do mínimo; "
                                 f"vale {peso_dos_vendidos(escolhido['vendas'])}x"
                                 + (f"; época: {da_epoca} de {len(melhores)}" if epoca else "")
                                 + (f"; da festa que passou: {passados} de {len(melhores)}" if passados else "")
                                 + (f"; mais vendidos: {da_lista} de {len(melhores)}" if da_lista else "")
                                 + (f"; tendência: {em_alta} de {len(melhores)}" if em_alta else "")
                                 + (f"; mínimo do cupom: {do_cupom} de {len(melhores)}" if do_cupom else "")
                                 + (f"; clima: {do_clima} de {len(melhores)}, {fora_do_clima} do contrário"
                                    if do_clima or fora_do_clima else "")
                                 + (f"; com lugar nos destaques: {com_lugar} de {contados} contado(s)" if contados else "")
                                 + vendas.contagem_dos_caros(melhores, escolhido)
                                 + ("; campeão de volta" if escolhido["item"] in de_volta else ""),
                                 ok=True)
    return dict(escolhido["video"], **{campo: escolhido.get(campo)
                                       for campo in ("valor", "preco", "vendas", "nota", "posicao", "epoca",
                                                     "mais_vendido", "tendencia", "cupom", "campeao", "clima", "do_dia",
                                                     "destaques")}), ""


# O Preparar 1 Agora ⚡ que cai num vídeo com problema próprio (em análise na Shopee, a foto do
# produto que a busca não acha, a IA que não confirma o produto) passa sozinho ao próximo vídeo,
# até VIDEOS_DO_PEDIDO, como os horários do plano, com o aviso de cada um que fica de lado. O
# próximo só começa com tempo para um rascunho inteiro na rodada: o painel a interrompe em
# MAXIMO_DA_RODADA, contados do começo dela, e um rascunho leva até MINUTOS_DE_UM_RASCUNHO com os
# produtos a mais (os prazos deles, de MINUTOS_PARA_ANEXAR_OS_A_MAIS, mais o fim) e até
# MINUTOS_DE_UM_RASCUNHO_SEM_OS_A_MAIS sem eles (desligados no painel ou pelos pontos, P145: os
# tempos do registro "tempo do rascunho" ficam de 5 a 15 min). Escolha do Rafael (02/11, P133):
# DECISOES.md, Shopee Vídeo.
VIDEOS_DO_PEDIDO = VIDEOS_POR_HORARIO
MINUTOS_DE_UM_RASCUNHO = 25
MINUTOS_DE_UM_RASCUNHO_SEM_OS_A_MAIS = 15


def minutos_de_um_rascunho():
    """Quanto um rascunho pode levar agora: MINUTOS_DE_UM_RASCUNHO com os produtos a mais; sem eles, menos."""
    return MINUTOS_DE_UM_RASCUNHO_SEM_OS_A_MAIS if sem_os_a_mais() else MINUTOS_DE_UM_RASCUNHO


def preparar_o_pedido(d, config, agora=None, comeco=None, de=None):
    """
    O rascunho do Preparar 1 Agora: preparar_rascunho com o próximo vídeo a cada Parada do
    próprio vídeo, até VIDEOS_DO_PEDIDO vídeos, enquanto cabe outro rascunho na rodada e a fonte
    tem outro vídeo. O que não é do vídeo (o celular, a Verificação, a suspensão, o app) para
    tudo, como antes; a Parada do último vídeo sobe com o motivo dele, dizendo qual vídeo era e
    por que não houve outro, para a resposta no privado. comeco: o time.monotonic() do começo
    da rodada, de onde o painel conta MAXIMO_DA_RODADA (sem ele, agora). O registro diz em que
    minuto da rodada cada próximo vídeo começou ou ficou sem tempo (só números).
    de: de onde vem o vídeo (P243): "fonte" (Do Grupo 📥), "ia" (De IA ✨, preparar_o_de_ia) ou "aleatorio"
    (Aleatório 🎲: sortear_a_origem; o de IA que não gera nada dá lugar ao da fonte); None, como antes dela.
    """
    comeco = time.monotonic() if comeco is None else comeco
    sorteado = de == "aleatorio"
    if sorteado:
        de = sortear_a_origem(agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_BOTAO, "sorteio", "de IA" if de == "ia" else "do grupo",
                                     ok=None, agora=agora)
        avisar(f"🎲 Robô da Shopee Vídeo: no sorteio do Aleatório saiu {'De IA ✨' if de == 'ia' else 'Do Grupo 📥'}.")
    if de == "ia":
        try:
            return preparar_o_de_ia(d, config, agora, comeco)
        except SemOVideoDeIa as e:
            if not sorteado:
                return f"sem o vídeo de IA: {e}"
            registro_processos.registrar(REGISTRO, PROCESSO_DO_BOTAO, "sorteio", "do grupo no lugar do de IA",
                                         ok=None, agora=agora)
            avisar(f"🎲 Robô da Shopee Vídeo: o vídeo de IA do sorteio não saiu ({e}). Vou com um vídeo do grupo.")
            de = "fonte"
            passados = time.monotonic() - comeco
            if passados > MAXIMO_DA_RODADA - minutos_de_um_rascunho() * 60:
                return "não há tempo para um vídeo do grupo nesta rodada; toque de novo em Preparar 1 Agora ⚡"
    for vez in range(1, VIDEOS_DO_PEDIDO + 1):
        try:
            return preparar_rascunho(d, config, agora, de=de)
        except Parada as e:
            if not e.do_video:
                raise
            qual = f"o vídeo {vez} de {VIDEOS_DO_PEDIDO} {'também ' if vez > 1 else ''}ficou de lado: "
            if vez == VIDEOS_DO_PEDIDO:
                e.motivo = qual + e.motivo
                raise
            passados, minutos = time.monotonic() - comeco, minutos_de_um_rascunho()
            if passados > MAXIMO_DA_RODADA - minutos * 60:
                registro_processos.registrar(REGISTRO, PROCESSO_DO_BOTAO, "sem tempo para outro vídeo",
                                             f"aos {_minutos(passados)} min da rodada; um rascunho leva até "
                                             f"{minutos} min", ok=None, agora=agora)
                e.motivo = (f"{qual}{e.motivo}; não há tempo para outro vídeo nesta rodada, toque de novo em "
                            "Preparar 1 Agora ⚡")
                raise
            if not proximo_video(config, evitar_hoje(config, agora), agora):
                e.motivo = f"{qual if vez > 1 else ''}{e.motivo}; a fonte não tem outro vídeo para tentar"
                raise
            registro_processos.registrar(REGISTRO, PROCESSO_DO_BOTAO, "próximo vídeo",
                                         f"o {vez + 1}º, aos {_minutos(passados)} min da rodada", ok=None, agora=agora)
            avisar(f"⚠️ Robô da Shopee Vídeo: o vídeo {vez} de {VIDEOS_DO_PEDIDO} do rascunho que você pediu ficou "
                   f"de lado ({e.motivo}). Vou para o próximo vídeo.")


def preparar_o_de_ia(d, config, agora=None, comeco=None):
    """
    O rascunho do De IA ✨ do Preparar 1 Agora ⚡ (P243). O vídeo de IA pronto que espera vira o rascunho; sem ele, o
    gerado que falta baixar segue, ou o robô faz um novo no Flow (fazer_o_video_de_ia, com o produto escolhido como
    o do dia), se o dia ainda cabe outro Gerar (o_de_ia_pode). O rascunho sai na mesma rodada quando o tempo dá;
    senão, fica pedido (rascunho_de_ia_pedido) e o painel chama a rodada seguinte na hora. SemOVideoDeIa quando nada
    foi gerado nem havia vídeo pronto (o limite do dia, nenhum produto serviu): o Aleatório vai então à fonte.
    """
    comeco = time.monotonic() if comeco is None else comeco
    # A rodada que continua a de antes (o painel a chama pelo rascunho_de_ia_pedido) só acaba o vídeo dela: se outra
    # rodada já o levou a um rascunho, não gera outro.
    continuacao = bool(ler_estado().get("rascunho_de_ia_pedido"))
    gravar_estado(rascunho_de_ia_pedido=False)
    if not video_de_ia_para_o_rascunho(evitar_hoje(config, agora), agora=agora, esperar=False):
        pendente = flow.producao().get("estado") in flow.ESTADOS_PENDENTES
        if not pendente and continuacao:
            registro_processos.registrar(REGISTRO, PROCESSO_DO_BOTAO, "vídeo de IA",
                                         "já usado por outra rodada", ok=None, agora=agora)
            return JaAvisado("o vídeo de IA pedido já foi usado por outra rodada")
        if not pendente:
            pode, motivo = o_de_ia_pode(agora)
            if not pode:
                raise SemOVideoDeIa(motivo)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_BOTAO, "vídeo de IA",
                                     "baixar o gerado" if pendente else "gerar um novo", ok=None, agora=agora)
        resultado = fazer_o_video_de_ia(d, config, agora, do_botao=True)
        atual = flow.producao()
        if atual.get("estado") in flow.ESTADOS_PENDENTES:
            gravar_estado(rascunho_de_ia_pedido=True)
            avisar("🎞️ Robô da Shopee Vídeo: gerei no Google Flow o vídeo de IA que você pediu, mas ele ainda não "
                   "ficou pronto. Baixo e faço o rascunho em seguida, numa rodada logo depois desta.")
            return JaAvisado(resultado)
        if not video_de_ia_para_o_rascunho(evitar_hoje(config, agora), agora=agora, esperar=False):
            if not atual.get("gerado_em"):
                raise SemOVideoDeIa(resultado.removeprefix("vídeo de IA: "))
            # Gerado e conferido com outro produto: o aviso do fazer_o_video_de_ia já disse.
            return JaAvisado(resultado)
    passados, minutos = time.monotonic() - comeco, minutos_de_um_rascunho()
    if passados > MAXIMO_DA_RODADA - minutos * 60:
        gravar_estado(rascunho_de_ia_pedido=True)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_BOTAO, "rascunho do vídeo de IA na rodada seguinte",
                                     f"aos {_minutos(passados)} min da rodada; um rascunho leva até {minutos} min",
                                     ok=None, agora=agora)
        avisar("🎞️ Robô da Shopee Vídeo: o vídeo de IA que você pediu está pronto. O rascunho sai em seguida, numa "
               "rodada logo depois desta (nesta não cabe mais um rascunho).")
        return JaAvisado(DE_IA_NA_RODADA_SEGUINTE)
    return preparar_rascunho(d, config, agora, de="ia")


# --- Vídeo de IA do dia (P232 1 e P234 1) ---
# Depois dos 3 vídeos do teste do Google Flow (P229 1), o Rafael escolheu o Omni 1.2 Flash, o mais avançado, para 1
# vídeo de IA por dia, que vira um rascunho do robô no lugar de um da fonte. Numa rodada própria, quando o plano do
# dia ainda tem um horário por vir, o robô escolhe o produto pela API de afiliado da Shopee (P234 1, abaixo), a IA
# escreve o pedido pela foto do anúncio (flow.pedido_para_o_anuncio), o Flow gera e o robô baixa; a IA confere o
# vídeo com a foto. Pronto, ele vira o rascunho do próximo horário (preparar_rascunho), com a nossa edição, a troca
# de loja, os produtos a mais, as conferências de sempre e o Rótulo de IA ligado; o Rafael aprova em Rascunhos do
# Robô 📝. Desde a P247 1, o vídeo é o de 16 s com uma pessoa vendendo o produto (os 8 s gerados e mais 8 s do
# Estender), e a fala que o servidor ouve vai no rascunho (P248 1). Desde a P260 1, o vídeo começa pela imagem de um
# personagem com o produto (flow.imagem_da_producao; sem ela, sai pela foto do anúncio, como antes), e o formato podia
# ser também a comédia (P251 1), o unboxing (P256 2) e o mãos e voz (P262). Desde a P269 3, todo vídeo de IA do robô é
# a propaganda de TV de 8 s (flow.SO_A_PROPAGANDA_NA_PRODUCAO: 24 créditos, dentro dos 50 grátis do dia), e desde a
# P278 1 a IA escolhe pelo produto se ela mostra um dos personagens, pela imagem dele, ou só o produto, pela foto do
# anúncio. O do robô é 1 por dia; os do Preparar 1 Agora ⚡ → De IA ✨ contam junto no limite do dia
# (VIDEOS_DE_IA_POR_DIA, P243). No registro, só rótulos fixos, chaves e números.
# Escolhas do Rafael (15/11/2026, P232 1 e P234 1; 16/11/2026, P243; 17/11/2026, P247 1; 19/11/2026, P260 1;
# 21/11/2026, P269 3; 22/11/2026, P278 1): DECISOES.md, Shopee Vídeo.
PROCESSO_DO_VIDEO_DE_IA = "vídeo de IA do dia"
# Quantos dos produtos que pagam mais vão à IA em cada tentativa, um por um, até ela achar a foto boa para o vídeo.
FOTOS_PARA_A_IA = 5
ROTULO_DO_VIDEO_DE_IA = "o vídeo foi feito por IA no Google Flow (o vídeo de IA do dia, P232 1)"
# O vídeo com a narração por voz de IA (P355 1) tem uma voz sintética: vai com o Rótulo de IA ligado (P8).
ROTULO_DA_NARRACAO = "a narração do vídeo é uma voz de IA (P355 1)"
# O produto do vídeo de IA não depende dos vídeos da fonte (em 15/11, 9 dos próximos 10 do Viral eram de link de
# vídeo, sem produto para escolher, e o dia ficou sem vídeo de IA). O robô pede à API de afiliado os produtos em
# alta (ofertas_para_o_video_de_ia: os 100 primeiros); fica com os de nota NOTA_MINIMA_DO_VIDEO_DE_IA ou mais, que
# pagam pelo menos MINIMO_POR_VENDA por venda e não foram postados nos últimos 7 dias (P307), e vai do que paga mais
# por venda para o que paga menos, até a IA achar a foto do anúncio boa para o vídeo. Sem a lista dos produtos em alta
# (a API nega, ou ela vem vazia), os mais vendidos das palavras-chave dos nichos dos Achadinhos. O produto que teve
# um vídeo gerado só ganha outro, novo, 7 dias depois do último (do post ou, sem post, do Gerar: flow.itens_gerados
# com inicio_do_prazo, P312 1), e o de foto que a IA recusou não volta (flow.fotos_recusadas): a lista muda pouco de
# um dia para o outro, e sem isso o mesmo produto seria o 1º todo dia.
# Escolha do Rafael (15/11/2026, P234 1, e 26/11/2026, P312 1): DECISOES.md, Shopee Vídeo.
NOTA_MINIMA_DO_VIDEO_DE_IA = 4.5
ORIGEM_EM_ALTA = "os produtos em alta da Shopee"
ORIGEM_DOS_IRMAOS = "os do mesmo tipo dos produtos que já venderam pelos seus vídeos"
ORIGEM_DOS_NICHOS = "os mais vendidos dos nichos dos Achadinhos"
# Na busca pelos nichos: quantas palavras-chave por vez e quantos produtos de cada uma (os 40 do garimpo deles).
PALAVRAS_DOS_NICHOS_POR_VEZ = 6
OFERTAS_POR_PALAVRA = 40
MOTIVO_DA_LISTA_NEGADA = "a API da Shopee negou a lista de produtos"
# O 2º nível da escolha (P252 1, com os parâmetros da criadora do vídeo do YouTube de 18/11): dos produtos que passam
# no 1º (o de cima), vêm primeiro os que já venderam bastante (as vendas que a API dá), os de preço bom para vender (a
# partir de um mínimo, sem máximo: "exceto a qstao do preço não tem limite máximo") e os que poucos afiliados
# divulgam (o mais perto que temos: em quantos canais do Espião o produto apareceu nos últimos dias,
# tendencia.canais_do_espiao); entre eles, do que paga mais por venda para o que paga menos. Sem nenhum que sirva
# (nenhum passa, ou a IA recusa a foto dos que passam), vale o 1º nível. Os números ficam nestas chaves de
# shopee_video, que o Rafael muda no painel (Vídeo de IA ✨), com estes valores de começo.
# Escolha do Rafael (18/11/2026, P252 1): DECISOES.md, Shopee Vídeo.
FILTROS_DO_VIDEO_DE_IA = {"video_ia_vendidos_minimos": 1000, "video_ia_preco_minimo": 20.0,
                          "video_ia_canais_maximos": 2}
# As amostras do vídeo de IA (P236 1, flow_shopee_video.amostra) escolhem o produto como a produção, com o registro
# à parte: o checkup conta o vídeo do dia sem elas.
PROCESSO_DA_AMOSTRA = "amostra do vídeo de IA"
# Tantos produtos seguidos sem o link curto (a API de afiliado fora do ar) encerram a tentativa: os outros só
# gastariam o tempo da rodada, e a próxima tentativa do dia olha os mesmos.
SEM_LINK_CURTO_SEGUIDOS = 3
# O Preparar 1 Agora ⚡ pergunta de onde vem o vídeo (pedido do Rafael, 16/11), nesta ordem: Aleatório 🎲 (meio a
# meio entre os outros dois), Do Grupo 📥 (o próximo da Fonte dos Vídeos, como sempre foi) e De IA ✨ (o vídeo de IA
# pronto que espera ou o gerado que falta baixar; sem eles, um novo no Flow, com o produto escolhido como o do dia).
# O do botão é o rascunho a mais, na hora, mesmo com o Vídeo de IA ✨ desligado (ele liga o do robô), e conta no
# limite de vídeos de IA do dia junto com o do robô: VIDEOS_DE_IA_POR_DIA Gerar (None: sem limite).
# Escolha do Rafael (P243): DECISOES.md, Shopee Vídeo.
ORIGENS_DO_PEDIDO = ("aleatorio", "fonte", "ia")
# "P243 até 5 por dia" (16/11): 5 contando o do robô; com os 48 créditos do vídeo de 16 s (P247 1), do 2º em diante,
# cada um passa dos 50 créditos grátis.
VIDEOS_DE_IA_POR_DIA = 5
# O rascunho do vídeo de IA do botão que não cabe na mesma rodada (o vídeo gerado e por baixar, ou pronto sem tempo
# para o rascunho) fica pedido no estado do robô (rascunho_de_ia_pedido), e o painel chama a rodada seguinte na hora.
DE_IA_NA_RODADA_SEGUINTE = "vídeo de IA pronto; o rascunho sai na rodada seguinte"
# Sem créditos do Flow para o vídeo, o robô para os vídeos de IA e fica só nos vídeos dos grupos até o crédito voltar
# (pedido do Rafael, 19/11/2026: "qndo os créditos do flow acabar, nós vamos parar de fazer vídeo por ia e ficar só
# nos vídeos dos grupos ok? Até que o crédito volte"). O andamento fica "sem créditos" (flow.SEM_CREDITOS), sem
# gastar nada e sem contar como tentativa do dia; o saldo é lido de novo depois de ESPERA_SEM_CREDITOS, antes de
# escolher outro produto (os 50 do dia voltam uma vez por dia, numa hora que o app não diz). O De IA ✨ do Preparar 1
# Agora ⚡ responde que está sem créditos, e o Aleatório 🎲 vai aos vídeos dos grupos.
# Decisão do Rafael: DECISOES.md, Shopee Vídeo.
ESPERA_SEM_CREDITOS = timedelta(hours=2)


class SemOVideoDeIa(Exception):
    """O De IA ✨ do Preparar 1 Agora ⚡ não gerou nem achou vídeo pronto (o limite do dia, nenhum produto serviu)."""


class JaAvisado(str):
    """O resultado do Preparar 1 Agora ⚡ que já foi dito ao Rafael no privado: o _agir não repete o aviso."""


def video_de_ia_ligado(config):
    """O vídeo de IA do dia está ligado no painel (Vídeo de IA ✨)? Ligado até o Rafael desligar (P232 1)."""
    return bool(config.get("robo_video_ia", True))


def cabe_outro_video_de_ia(dia, atual=None):
    """O dia ainda cabe outro Gerar no Flow, contando o do robô e os do Preparar 1 Agora ⚡ (VIDEOS_DE_IA_POR_DIA)?"""
    return VIDEOS_DE_IA_POR_DIA is None or flow.gerados_no_dia(dia, atual) < VIDEOS_DE_IA_POR_DIA


def creditos_podem_ter_voltado(atual, agora=None):
    """
    O andamento "sem créditos" (flow.SEM_CREDITOS) já esperou ESPERA_SEM_CREDITOS desde a última leitura do saldo?
    Sem a hora da leitura, sim.
    """
    try:
        lido = datetime.strptime(atual.get("sem_creditos_em") or "", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return True
    return agora_br(agora).replace(tzinfo=None) - lido >= ESPERA_SEM_CREDITOS


def texto_sem_creditos(atual):
    """O porquê do vídeo de IA parado sem créditos, com os números da última leitura do saldo."""
    return (f"sem créditos do Google Flow ({atual.get('saldo', 0)} na conta; o vídeo pede "
            f"{atual.get('preciso', flow.custo_do_video_de_ia())}). Os vídeos de IA voltam quando o crédito voltar "
            f"(os {flow.CREDITOS_GRATIS_DO_DIA} do dia ou os do mês); até lá, os rascunhos saem dos vídeos dos grupos")


def o_de_ia_pode(agora=None):
    """
    (o De IA ✨ do Preparar 1 Agora ⚡ pode sair agora, por que não) (P243). Com o vídeo de IA pronto que espera ou o
    gerado que falta baixar, sempre: nada novo é gerado. Sem eles, enquanto o dia cabe outro Gerar e não está sem
    créditos (a leitura sem crédito vale por ESPERA_SEM_CREDITOS; depois, o saldo é lido de novo).
    """
    atual = flow.producao()
    if flow.video_pronto() or atual.get("estado") in flow.ESTADOS_PENDENTES:
        return True, ""
    if atual.get("estado") == flow.SEM_CREDITOS and not creditos_podem_ter_voltado(atual, agora):
        return False, texto_sem_creditos(atual)
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    if cabe_outro_video_de_ia(hoje, atual):
        return True, ""
    feitos = flow.gerados_no_dia(hoje, atual)
    return False, f"hoje já {'saiu 1 vídeo' if feitos == 1 else f'saíram {feitos} vídeos'} de IA, o limite do dia"


def sortear_a_origem(agora=None, sorteio=None):
    """O Aleatório 🎲 do Preparar 1 Agora ⚡ (P243): "ia" ou "fonte", meio a meio; sem o De IA (o limite), "fonte"."""
    return "ia" if o_de_ia_pode(agora)[0] and (sorteio or random.random)() < 0.5 else "fonte"


def _sem_produto_pela_fonte(atual):
    """
    O "sem produto" que não diz de que lista veio é o da escolha pelos vídeos da fonte, que a P234 1 trocou pela
    lista da API de afiliado: não fecha o dia, e a escolha pela API ainda tem as tentativas dela.
    """
    return atual.get("estado") == "sem produto" and not atual.get("origem")


def video_de_ia_pendente(config, agora=None):
    """
    A rodada faz o vídeo de IA do dia agora (o_que_fazer)? O vídeo já gerado que falta baixar ou conferir, sim; o
    pronto espera o rascunho. Sem vídeo hoje: só com o plano do dia tendo um horário por vir (o vídeo vira o rascunho
    dele), uma vez por dia, e a produção que parou antes do Gerar tenta de novo até flow.TENTATIVAS_ANTES_DO_GERAR.
    Os vídeos do Preparar 1 Agora ⚡ contam no limite do dia (VIDEOS_DE_IA_POR_DIA, P243).
    """
    if not video_de_ia_ligado(config):
        return False
    atual = flow.producao()
    estado = atual.get("estado")
    if estado in flow.ESTADOS_PENDENTES:
        return True
    # O pronto espera o rascunho; o que perdeu o arquivo conta como o vídeo do dia dele, e o do dia seguinte sai.
    if estado == "pronto" and os.path.exists(atual.get("arquivo") or ""):
        return False
    # Sem créditos, o saldo só é lido de novo depois da espera (até lá, os rascunhos saem dos vídeos dos grupos).
    if estado == flow.SEM_CREDITOS and not creditos_podem_ter_voltado(atual, agora):
        return False
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    if flow.o_do_robo_saiu(hoje, atual) or not cabe_outro_video_de_ia(hoje, atual):
        return False
    plano = estado_do_dia(config, agora)
    return plano.get("feitos", 0) < len(plano.get("horarios") or [])


def palavras_dos_nichos(agora=None):
    """
    As palavras-chave dos nichos dos Achadinhos para a busca de hoje: uma de cada nicho por vez (a 1ª de cada um,
    depois a 2ª...), PALAVRAS_DOS_NICHOS_POR_VEZ por dia, começando onde o dia anterior parou (pela data, sem
    sorteio), para todas terem a vez delas.
    """
    nichos = (db.ler_config("achadinhos_config", {}) or {}).get("nichos") or []
    listas = [[str(palavra).strip() for palavra in nicho.get("keywords") or [] if str(palavra).strip()]
              for nicho in nichos]
    palavras = list(dict.fromkeys(palavra for grupo in itertools.zip_longest(*listas) for palavra in grupo if palavra))
    if not palavras:
        return []
    comeco = agora_br(agora).toordinal() * PALAVRAS_DOS_NICHOS_POR_VEZ % len(palavras)
    return (palavras[comeco:] + palavras[:comeco])[:PALAVRAS_DOS_NICHOS_POR_VEZ]


def ofertas_para_o_video_de_ia(agora=None):
    """
    (as ofertas da API de afiliado de onde sai o produto do vídeo de IA, de onde elas vieram) (P234 1): os produtos em
    alta da Shopee e, quando a API não dá essa lista (nega, ou vem vazia), os mais vendidos das palavras-chave de hoje
    dos nichos dos Achadinhos (palavras_dos_nichos). api_shopee.BuscaNegada quando a API não responde a nenhum pedido.
    """
    negada = None
    try:
        ofertas = asyncio.run(api_shopee.ofertas_em_alta_shopee(negada_levanta=True))
        if ofertas:
            return ofertas, ORIGEM_EM_ALTA
    except api_shopee.BuscaNegada as e:
        negada = e
    ofertas, respondidas = [], 0
    for palavra in palavras_dos_nichos(agora):
        try:
            ofertas += asyncio.run(api_shopee.buscar_ofertas_shopee(palavra, limite=OFERTAS_POR_PALAVRA, sort_type=2,
                                                                    negada_levanta=True))
            respondidas += 1
        except api_shopee.BuscaNegada as e:
            negada = e
            if not respondidas:
                # A 1ª palavra também sem resposta: a API está fora, e as outras só gastariam o tempo da rodada.
                break
    if negada and not respondidas:
        raise negada
    return ofertas, ORIGEM_DOS_NICHOS


def candidatos_do_video_de_ia(ofertas, ja_postados, fora=()):
    """
    (os produtos das ofertas que servem para o vídeo de IA, as contagens da peneira) (P234 1). Servem os de nota
    NOTA_MINIMA_DO_VIDEO_DE_IA ou mais, que pagam pelo menos MINIMO_POR_VENDA por venda (o preço "a partir de" vezes a
    comissão), não postados nos últimos 7 dias (ja_postados, P307) e fora dos que tiveram um vídeo gerado nesses dias
    ou a foto recusada (fora, P312 1): [{item, link, nome, imagem, valor, vendas, preco}], do que paga mais por venda,
    contando a parte dos pedidos que fica (_o_que_fica, P473 1), para o que paga menos (no empate, o que vende mais). As
    contagens ({"lista", "nota", "minimo", "novos"}, cada uma
    dentro da anterior) vão ao registro.
    """
    fora = set(ja_postados) | set(fora)
    vistos, bons = set(), []
    contagem = {"lista": 0, "nota": 0, "minimo": 0, "novos": 0}
    for oferta in ofertas:
        item = str(oferta.get("itemId") or "")
        link = oferta.get("productLink") or ""
        nome = (oferta.get("productName") or "").strip()
        imagem = oferta.get("imageUrl") or ""
        if not item or not link or not nome or not imagem or item in vistos:
            continue
        vistos.add(item)
        contagem["lista"] += 1
        if assistente._numero(oferta.get("ratingStar")) < NOTA_MINIMA_DO_VIDEO_DE_IA:
            continue
        contagem["nota"] += 1
        preco = assistente._numero(oferta.get("priceMin")) or assistente._numero(oferta.get("price"))
        valor = valor_por_venda(preco, api_shopee.porcento_no_video(oferta))
        if valor < MINIMO_POR_VENDA:
            continue
        contagem["minimo"] += 1
        if item in fora:
            continue
        contagem["novos"] += 1
        bons.append({"item": item, "link": link, "nome": nome, "imagem": imagem, "valor": valor,
                     "vendas": int(assistente._numero(oferta.get("sales"))), "preco": preco})
    return sorted(bons, key=lambda bom: (-_o_que_fica(bom), -bom["vendas"])), contagem


def _o_que_fica(bom):
    """O que um candidato do vídeo de IA paga por venda, só a parte dos pedidos que costuma ficar no preço dele (P473 1)."""
    return bom["valor"] * vendas.parte_que_fica(bom["preco"])


def irmaos_para_o_video_de_ia(fora):
    """
    Os irmãos dos campeões (irmaos_dos_campeoes, a última leitura) na forma dos candidatos do vídeo de IA, sem os itens de fora, com
    "irmao": quantas unidades o campeão do mesmo tipo já vendeu pelos vídeos. Decisão do Claude pela P449 1 (26/12/2026): DECISOES.md,
    Shopee Vídeo.
    """
    return [{"item": produto["id"], "link": produto["link"], "nome": produto["nome"], "imagem": produto["imagem"],
             "valor": produto["valor"], "vendas": produto["vendas"], "preco": produto["preco"], "irmao": produto["irmao"],
             "origem": ORIGEM_DOS_IRMAOS}
            for produto in irmaos_dos_campeoes.guardados()
            if produto["id"] not in fora and produto["imagem"] and produto["nota"] >= NOTA_MINIMA_DO_VIDEO_DE_IA]


def pela_epoca(bons, agora=None):
    """
    (os candidatos do vídeo de IA na ordem com a época, a época ou None) (P311 1): o que combina com a próxima data do
    comércio (combinam_com_a_epoca) conta como se pagasse BONUS_DA_EPOCA vezes mais por venda, como nos vídeos da
    fonte (P310 1), e o da lista dos mais vendidos da semana também (P324 1), sem somar os dois (bonus_da_escolha), do
    que vale mais para o que vale menos (no empate, o que vende mais), cada um com "epoca" (o nome da data, ou "") e
    "mais_vendido"; o que só serve para uma festa que passou há pouco conta PESO_DEPOIS_DA_FESTA do que vale. O que o clima
    da estação faz vender mais e o do clima contrário contam como na escolha da fonte (marcar_o_clima). Sem a data no
    prazo, sem a resposta da IA e sem a lista, a ordem fica a mesma.
    """
    combinam, epoca = combinam_com_a_epoca(bons, agora) if len(bons) > 1 else ({}, None)
    passados = so_da_festa_que_passou(bons, agora) if len(bons) > 1 else set()
    # O que custa o mínimo do cupom do vídeo com valor e mínimo (P338 1), o que já vendeu pelos vídeos nos últimos 7 dias e
    # o do mesmo tipo de um campeão (irmaos_para_o_video_de_ia) também valem mais, sem somar.
    marcados = [dict(bom, epoca=epoca[1] if epoca and combinam.get(bom["item"]) else "")
                for bom in marcar_os_campeoes(marcar_o_cupom(marcar_os_mais_vendidos(bons, agora), agora), agora)]
    marcados = marcar_o_clima(marcados, agora) if len(marcados) > 1 else [dict(bom, clima="") for bom in marcados]
    return sorted(marcados, key=lambda bom: (-_o_que_fica(bom) * bonus_da_escolha(bom["epoca"], bom["mais_vendido"],
                                                                              bom["cupom"],
                                                                              bom["campeao"] or bom.get("irmao"),
                                                                              bom["tendencia"], bom["clima"])
                                             * (PESO_DEPOIS_DA_FESTA if bom["item"] in passados else 1)
                                             * (PESO_FORA_DO_CLIMA if bom.get("fora_do_clima") else 1),
                                             -bom["vendas"])), epoca


def filtros_do_video_de_ia(config=None):
    """Os números do 2º nível da escolha (P252 1): os do painel e, no que faltar, os de FILTROS_DO_VIDEO_DE_IA."""
    config = ler_config() if config is None else config
    return {chave: padrao if config.get(chave) is None else config[chave]
            for chave, padrao in FILTROS_DO_VIDEO_DE_IA.items()}


def texto_dos_filtros(filtros):
    """Os cortes do 2º nível em palavras (P252 1), para a tela do Vídeo de IA ✨ e o aviso do vídeo pronto."""
    partes = []
    if filtros["video_ia_vendidos_minimos"]:
        partes.append(f"já venderam {int(filtros['video_ia_vendidos_minimos']):,} ou mais".replace(",", "."))
    if filtros["video_ia_preco_minimo"]:
        partes.append(f"custam a partir de {assistente._reais(float(filtros['video_ia_preco_minimo']))}")
    canais = int(filtros["video_ia_canais_maximos"])
    partes.append((f"apareceram em até {canais} {'canal' if canais == 1 else 'canais'} do Espião" if canais
                   else "não apareceram em nenhum canal do Espião") + f" nos últimos {tendencia.DIAS_DO_ESPIAO} dias")
    return " e ".join(partes) if len(partes) < 3 else f"{partes[0]}, {partes[1]} e {partes[2]}"


def no_segundo_nivel(bom, canais, filtros):
    """O produto passa nos cortes do 2º nível (P252 1)? canais: {item: em quantos canais do Espião ele apareceu}."""
    return (bom["vendas"] >= filtros["video_ia_vendidos_minimos"] and bom["preco"] >= filtros["video_ia_preco_minimo"]
            and canais.get(bom["item"], 0) <= filtros["video_ia_canais_maximos"])


def pelos_dois_niveis(bons, canais, filtros):
    """
    (os candidatos na ordem da escolha, quantos passam no 2º nível) (P252 1): primeiro os que passam nos cortes do 2º
    nível e depois os outros, cada grupo na ordem do 1º (do que paga mais por venda para o que paga menos; no empate,
    o que vende mais). Cada um com o "nivel" (2 ou 1) em que entrou.
    """
    marcados = [dict(bom, nivel=2 if no_segundo_nivel(bom, canais, filtros) else 1) for bom in bons]
    # O sorted é estável: dentro de cada nível, fica a ordem do 1º.
    return sorted(marcados, key=lambda bom: -bom["nivel"]), sum(1 for bom in marcados if bom["nivel"] == 2)


def _canais_do_espiao(agora=None):
    """
    (os canais do Espião por produto, quantos links do Espião ficaram sem seguir) (tendencia.canais_do_espiao). Sem a
    contagem (um erro), (None, 0): o corte dos canais fica de fora nesta escolha, e o registro diz.
    """
    try:
        return asyncio.run(tendencia.canais_do_espiao(agora_br(agora)))
    except Exception as e:
        logger.warning(f"⚠️ [Vídeo de IA] Sem a contagem dos canais do Espião: {type(e).__name__}")
        return None, 0


def escolher_para_o_video_de_ia(agora=None, fora=(), amostra=False, longo=True, fala_inteira=False,
                                maos_e_voz=False, propaganda=False):
    """
    (o pedido do vídeo de IA do dia, de onde veio a lista, se ainda há produto por olhar) (P234 1). Dos candidatos da
    lista da API de afiliado (candidatos_do_video_de_ia), primeiro os do 2º nível (P252 1, pelos_dois_niveis) e depois
    os outros, cada grupo do que paga mais por venda para o que paga menos (o da época valendo BONUS_DA_EPOCA vezes
    mais, P311 1), o 1º, até FOTOS_PARA_A_IA, cuja foto do anúncio a IA acha boa para o vídeo, com o pedido dela
    (flow.pedido_para_o_anuncio), o link curto que o celular abre, "id" (o nome do vídeo de IA entre os vídeos do
    robô), "item", "valor", "posicao", "origem", "nivel" (2 ou 1), os "filtros" do 2º nível e a "epoca" (o nome da
    data com que ele combina, ou ""). Sem nenhum, o pedido é None; a foto que a IA recusou fica lembrada, e o produto
    não volta, como o que a IA de vídeo costuma mudar (flow.MUDA_NA_IA, P245 1), que conta à parte no registro.
    api_shopee.BuscaNegada quando a API não deu a lista. fora: mais produtos que ficam de fora (os das amostras já
    feitas); amostra=True: a escolha de uma amostra (P236 1), no registro dela. longo: o pedido do vídeo de 16 s com
    uma pessoa vendendo o produto (P246 1), o padrão do vídeo de IA desde a P247 1; longo=False, o de 8 s, num estilo
    diferente dos últimos vídeos (as amostras de 8 s). fala_inteira: o de 16 s com a fala do começo ao fim de cada
    parte (P255 1), na amostra. No vídeo da produção, desde a P269 3, o pedido é sempre o da propaganda de TV de 8 s
    (flow.SO_A_PROPAGANDA_NA_PRODUCAO); sem ela, a IA escolhe pelo produto entre o vendedor, o mãos e voz (P262), o
    unboxing (P256 2), a comédia (P251 1, com os personagens da P260 1) e a propaganda (P269 1), e a duração, 8 ou
    16 s (P262): nunca dois unboxing seguidos, e no máximo 1 comédia a cada 3 vídeos de IA (flow.comedia_pode).
    maos_e_voz: o de 16 s no formato mãos e voz (P261 1), a amostra. propaganda: o de 8 s com cara de propaganda de
    TV (P268 1), a amostra.
    """
    ofertas, origem = ofertas_para_o_video_de_ia(agora)
    # O produto que teve um vídeo de IA ganha outro, novo, 7 dias depois do último: do post (produtos_ja_postados) ou,
    # sem post, do Gerar (itens_gerados); a foto que a IA recusou fica de fora sempre (P312 1). O registro conta os
    # que voltam assim (os de vídeo de IA mais antigo), para a conferência pelos números.
    recentes = flow.itens_gerados(inicio_do_prazo(agora))
    de_volta = set(flow.itens_gerados()) - set(recentes)
    nao_voltam = set(produtos_ja_postados(agora)) | set(recentes + flow.fotos_recusadas() + list(fora))
    bons, contagem = candidatos_do_video_de_ia(ofertas, nao_voltam)
    dos_irmaos = {irmao["item"]: irmao for irmao in irmaos_para_o_video_de_ia(nao_voltam)}
    bons = [dict(bom, irmao=(dos_irmaos.pop(bom["item"], None) or {}).get("irmao", 0)) for bom in bons] + list(dos_irmaos.values())
    # O que combina com a próxima data do comércio vale BONUS_DA_EPOCA vezes mais; os 2 níveis da P252 1 continuam,
    # cada um nessa ordem (P311 1).
    bons, epoca = pela_epoca(bons, agora)
    filtros = filtros_do_video_de_ia()
    canais, sem_seguir = _canais_do_espiao(agora) if bons else ({}, 0)
    bons, no_segundo = pelos_dois_niveis(bons, canais or {}, filtros)
    peneira = (f"{origem}: {contagem['lista']} da lista; {contagem['nota']} com a nota; {contagem['minimo']} pagam o "
               f"mínimo; {contagem['novos']} novos; {no_segundo} no 2º nível"
               + (" (sem a contagem do Espião)" if canais is None else "")
               + (f" ({sem_seguir} link(s) do Espião sem seguir)" if sem_seguir else "")
               + (f"; época: {sum(1 for bom in bons if bom['epoca'])} de {len(bons)}" if epoca else "")
               + (f"; mais vendidos: {sum(1 for bom in bons if bom['mais_vendido'])} de {len(bons)}"
                  if any(bom["mais_vendido"] for bom in bons) else "")
               + (f"; tendência: {sum(1 for bom in bons if bom['tendencia'])} de {len(bons)}"
                  if any(bom["tendencia"] for bom in bons) else "")
               + (f"; mínimo do cupom: {sum(1 for bom in bons if bom['cupom'])} de {len(bons)}"
                  if any(bom["cupom"] for bom in bons) else "")
               + (f"; clima: {sum(1 for bom in bons if bom['clima'])} de {len(bons)}, "
                  f"{sum(1 for bom in bons if bom.get('fora_do_clima'))} do contrário"
                  if any(bom["clima"] or bom.get("fora_do_clima") for bom in bons) else "")
               + (f"; irmãos dos campeões: {sum(1 for bom in bons if bom.get('irmao'))} de {len(bons)}"
                  if any(bom.get("irmao") for bom in bons) else "")
               + (f"; {sum(1 for bom in bons if bom['item'] in de_volta)} de volta depois de 7 dias"
                  if any(bom["item"] in de_volta for bom in bons) else ""))
    evitar = flow.evitar_os_recentes(flow.estilos_recentes())
    # O unboxing (P256 2) é mais um formato, nunca o único: fora das amostras e do vídeo logo depois de um unboxing. A
    # comédia (P251 1), no máximo 1 a cada 3 vídeos de IA e só com a foto aprovada de um personagem dela.
    da_producao = longo and not amostra and not fala_inteira
    # Desde a P269 3, todo vídeo de IA da produção é a propaganda de TV de 8 s: sem a escolha do formato.
    so_a_propaganda = da_producao and flow.SO_A_PROPAGANDA_NA_PRODUCAO
    com_unboxing = da_producao and not so_a_propaganda and not flow.ultimo_foi_unboxing()
    com_comedia = da_producao and not so_a_propaganda and flow.comedia_pode()
    # E cada um com um roteiro sorteado, o de sempre ou outro: todos saíam iguais (o Rafael, 25/12/2026, 12h45).
    variacao = flow.sortear_a_variacao() if so_a_propaganda else None
    olhadas = recusadas = mudam = sem_link = seguidos = 0
    for posicao, bom in enumerate(bons, 1):
        if olhadas >= FOTOS_PARA_A_IA or seguidos >= SEM_LINK_CURTO_SEGUIDOS:
            break
        link = asyncio.run(api_shopee.converter_link_shopee(bom["link"], api_shopee.ETIQUETA_SHOPEE_VIDEO,
                                                            avisar_falha=False))
        if not link or link == bom["link"]:
            # Sem o link curto, o celular não abre o produto (fica no esqueleto da página).
            sem_link += 1
            seguidos += 1
            continue
        seguidos = 0
        olhadas += 1
        pedido, serve = flow.pedido_para_o_anuncio(link, bom["nome"], foto_do_anuncio(bom["imagem"]), evitar,
                                                   longo=longo, fala_inteira=fala_inteira, com_unboxing=com_unboxing,
                                                   com_comedia=com_comedia, maos_e_voz=maos_e_voz,
                                                   da_producao=da_producao,
                                                   **({"propaganda": True} if propaganda or so_a_propaganda else {}),
                                                   **({"variacao": variacao} if variacao else {}))
        if pedido:
            # Na comédia, o pedido daqui é o do vendedor (para quando a imagem do personagem não vale): o formato à
            # parte. A duração que a IA escolheu (P262) vai junto.
            formato = pedido.get("formato")
            _anotar_a_escolha(amostra, "produto escolhido", f"{peneira}; o {posicao}º; do {bom['nivel']}º nível; "
                              + ("da época; " if bom["epoca"] else "")
                              + ("dos mais vendidos; " if bom["mais_vendido"] else "")
                              + ("da tendência; " if bom["tendencia"] else "")
                              + ("com o mínimo do cupom; " if bom["cupom"] else "")
                              + ("do clima; " if bom["clima"] else "")
                              + ("já vendeu pelos vídeos; " if bom["campeao"] else "")
                              + ("irmão de um campeão; " if bom.get("irmao") else "")
                              + ("de volta; " if bom["item"] in de_volta else "") + f"estilo {pedido['estilo']}"
                              + (f"; formato {formato}" if formato and formato != pedido["estilo"] else "")
                              + (f"; {pedido['duracao_pedida']} s" if pedido.get("duracao_pedida") else "")
                              + (f"; roteiro {variacao['roteiro']}" if variacao else "")
                              + (f"; {mudam} pulado(s) pelo que a IA de vídeo muda" if mudam else ""), agora)
            return (dict(pedido, id=f"ia:{agora_br(agora).strftime('%Y-%m-%d')}", item=bom["item"],
                         valor=bom["valor"], posicao=posicao, origem=bom.get("origem") or origem, nivel=bom["nivel"],
                         filtros=filtros, epoca=bom["epoca"], mais_vendido=bom["mais_vendido"],
                         tendencia=bom["tendencia"], cupom=bom["cupom"], campeao=bom["campeao"], clima=bom["clima"],
                         irmao=bom.get("irmao") or 0), origem, True)
        if serve is False:
            recusadas += 1
            flow.lembrar_foto_recusada(bom["item"])
        elif serve == flow.MUDA_NA_IA:
            # Lembrado como a foto recusada (o produto não volta), e contado à parte no registro (P245 1).
            mudam += 1
            flow.lembrar_foto_recusada(bom["item"])
    restam = len(bons) > recusadas + mudam
    _anotar_a_escolha(amostra, "sem foto" if restam else "sem produto",
                      f"{peneira}; {olhadas} foto(s) olhada(s), {recusadas} recusada(s)"
                      + (f", {mudam} com o que a IA de vídeo muda" if mudam else "")
                      + (f", {sem_link} sem o link curto" if sem_link else ""), agora)
    return None, origem, restam


def _anotar_a_escolha(amostra, resultado, detalhe, agora=None):
    """A escolha do produto no registro: a do vídeo do dia ou a de uma amostra (P236 1), cada uma no seu."""
    if amostra:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_AMOSTRA, resultado, detalhe, ok=None, agora=agora)
    else:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, resultado, detalhe, ok=None, agora=agora)


def _soltar_a_fonte_do_video_de_ia(atual):
    """
    A reserva do vídeo de IA entre os vídeos usados sai (o de IA não saiu). No andamento em que o produto veio de
    um vídeo da fonte, é esse vídeo que volta à fila.
    """
    if not atual.get("id_video"):
        return
    with db.conexao() as con:
        assistente._criar_tabela(con)
        con.execute("DELETE FROM shopee_video_enviados WHERE id_unico = ? AND status = 'robo'", (atual["id_video"],))


def fazer_o_video_de_ia(d, config, agora=None, do_botao=False):
    """
    O vídeo de IA do dia na rodada (P232 1): escolhe o produto pela API de afiliado (P234 1), gera no Flow o vídeo de
    8 ou 16 s, que a IA escolhe pelo produto (P262; o de 16 s com o Estender, P247 1), baixa e a IA confere com a foto
    do anúncio, e o servidor ouve a fala e corta o silêncio ou mantém o vídeo inteiro (P262); o que já foi gerado só
    segue de onde parou (nunca outro Gerar por cima dele). do_botao: o vídeo pedido no De IA ✨ do Preparar 1 Agora ⚡
    (P243), com as tentativas dele à parte das do robô. Devolve o que aconteceu numa frase.
    """
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    atual = flow.producao()
    botao = {"do_botao": True} if do_botao else {}
    if atual.get("estado") not in flow.ESTADOS_PENDENTES:
        if atual.get("estado") == "escolhido":
            # A rodada de antes caiu no meio, antes do Gerar: a reserva dela sai.
            _soltar_a_fonte_do_video_de_ia(atual)
        if atual.get("estado") == flow.SEM_CREDITOS:
            # Depois de uma leitura sem crédito, o saldo de novo antes de escolher outro produto (a escolha pede
            # à IA a foto e o pedido): sem crédito, fica como estava até a próxima leitura.
            try:
                saldo = flow.saldo_da_conta(d)
            except flow.Parada as e:
                return _video_de_ia_parou(str(e), agora)
            # O saldo que paga o vídeo de agora (a propaganda de TV de 8 s, P269 3).
            if saldo < flow.custo_do_video_de_ia():
                return _video_de_ia_sem_creditos(flow.SemCreditos(saldo, flow.custo_do_video_de_ia()), agora)
            registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "créditos de volta",
                                         f"{saldo} na conta", ok=True, agora=agora)
            _avisar_os_creditos(AVISO_DOS_CREDITOS_DE_VOLTA.format(saldo=saldo), "voltaram", agora)
        de_hoje = (atual.get("data") == hoje and not _sem_produto_pela_fonte(atual)
                   and bool(atual.get("do_botao")) == do_botao)
        tentativas = (atual.get("tentativas_de_gerar", 0) if de_hoje else 0) + 1
        try:
            escolhido, origem, restam = escolher_para_o_video_de_ia(agora)
        except api_shopee.BuscaNegada as e:
            # A API sem resposta não é falta de produto: tenta de novo no dia, como a que para antes do Gerar.
            motivo = f"vídeo de IA: {MOTIVO_DA_LISTA_NEGADA} ({e})"
            flow.recomecar_producao(hoje, estado="parou", tentativas_de_gerar=tentativas, motivo=motivo, **botao)
            registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "parou", "a API negou a lista de produtos",
                                         ok=False, agora=agora)
            registrar_tentativa("video_ia", "parou", motivo, agora=agora)
            return f"{motivo}; parado"
        if not escolhido:
            # Com produto ainda por olhar (a IA não achou boa a foto dos que viu), tenta de novo no dia.
            flow.recomecar_producao(hoje, estado="sem foto" if restam else "sem produto",
                                    tentativas_de_gerar=tentativas, origem=origem, **botao)
            registrar_tentativa("video_ia", "sem vídeo",
                                "vídeo de IA: nenhum produto da lista da Shopee serviu para o vídeo", agora=agora)
            return "vídeo de IA: nenhum produto da lista da Shopee serviu desta vez"
        atual = flow.comecar_producao(hoje, escolhido, tentativas, do_botao=do_botao)
    if atual["estado"] != "baixado":
        # A imagem do personagem com o produto (P260 1) sai no começo da produção, uma vez: o registro diz o que houve.
        imagem_antes = bool(atual.get("imagem"))
        try:
            baixado = flow.producao_no_celular(d, atual)
        except flow.SemCreditos as e:
            return _video_de_ia_sem_creditos(e, agora)
        except flow.Parada as e:
            return _video_de_ia_parou(str(e), agora)
        finally:
            if not imagem_antes:
                _anotar_a_imagem(agora)
        if not baixado:
            return _video_de_ia_sem_ficar_pronto(d, agora)
    estado = flow.conferir_a_producao()
    atual = flow.producao()
    if atual.get("fala_conferida"):
        # A fala que o servidor ouviu (P248 1), só o rótulo fixo: a embolada ou cortada vai no rascunho.
        registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "fala conferida",
                                     flow.ROTULOS_DA_FALA.get(atual["fala_conferida"].get("situacao"), "?"),
                                     ok=None, agora=agora)
    if atual.get("marca_na_fala"):
        # A marca que o locutor falou (P444 1), só o rótulo fixo e o número de trechos: deixada muda, ou o aviso no
        # rascunho quando não deu.
        marca = atual["marca_na_fala"]
        registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "marca na fala",
                                     flow.ROTULOS_DA_MARCA.get(marca.get("situacao"), "?")
                                     + (f"; {marca['trechos']} trecho(s)" if marca.get("trechos") else ""),
                                     ok=None, agora=agora)
    if atual.get("silencio"):
        # O silêncio cortado ou o vídeo mantido inteiro (P262): a duração pedida, os porquês fixos e os números.
        _anotar_o_silencio(atual, agora)
    if atual.get("formato") == flow.ESTILO_DA_PROPAGANDA:
        # Na propaganda de TV, a voz é a do locutor: a boca de quem está em cena que não combina com ela descarta o
        # vídeo (P316 1), e o registro conta cada conferência, só com o rótulo fixo.
        boca = (atual.get("conferencia") or {}).get("boca")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "boca conferida",
                                     {True: "não combina com a voz", False: "sem problema"}.get(boca, "sem resposta"),
                                     ok=None, agora=agora)
    if estado == "descartado":
        _soltar_a_fonte_do_video_de_ia(atual)
        conferencia = atual.get("conferencia") or {}
        if conferencia.get("mesmo") is False:
            visto, como = "a IA viu outro produto", ("saiu com outro produto, pela conferência da IA com a foto do "
                                                     "anúncio")
        elif conferencia.get("outro") is True:
            # O produto do anúncio está no vídeo, mas outro produto, comida ou bebida aparece sozinho ou em destaque
            # num plano (o plano final de um comercial com outra coisa da época): descartado como o de outro produto.
            visto, como = "a IA viu mais um produto", ("mostra outro produto além do anúncio, num plano sozinho ou em "
                                                       "destaque, pela conferência da IA com a foto do anúncio")
        elif flow.erro_da_cena(atual):
            # A pessoa que não usaria o produto, ele diferente de uma cena para a outra ou solto no ar (25/12/2026).
            visto, como = flow.erro_da_cena(atual)
            como += ", pela conferência da IA"
        else:
            # A propaganda com a boca de quem aparece sem combinar com a voz do locutor (P316 1).
            visto, como = "a IA viu a boca fora da voz", ("saiu com a boca de quem aparece sem combinar com a voz, "
                                                          "pela conferência da IA")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "descartado", visto, ok=False, agora=agora)
        registrar_tentativa("video_ia", "descartado", f"vídeo de IA: {visto} no vídeo",
                            produto=atual.get("nome", ""), agora=agora, video=atual.get("id_video", ""))
        if atual.get("do_botao"):
            qual, depois = "que você pediu", (". Toque de novo em Preparar 1 Agora ⚡ → De IA ✨ para tentar outro, se o "
                                               "dia ainda tiver espaço para vídeo de IA.")
        else:
            qual, depois = "de hoje", ", e o de amanhã sai normalmente."
        mandar_o_video_de_ia_descartado(atual, (
            f"⚠️ Robô da Shopee Vídeo: o vídeo de IA {qual} {como}. Ele não vira rascunho{depois}\n\n"
            f"Produto: {atual.get('nome', '')}\n{flow.legenda_da_producao(atual)}"), agora)
        return f"vídeo de IA: {visto} no vídeo; não vira rascunho"
    registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "pronto",
                                 atual.get("resolucao") or "sem a janela da resolução", ok=True, agora=agora)
    registrar_tentativa("video_ia", "pronto", produto=atual.get("nome", ""), agora=agora,
                        video=atual.get("id_video", ""))
    vira = ("que você pediu no Google Flow. Agora ele vira o rascunho" if atual.get("do_botao")
            else "do dia no Google Flow. Ele vira o próximo rascunho")
    # Com a aprovação desligada (pedido de 18/11), o rascunho dele também vai ao ar sozinho.
    chega = ("chega em Rascunhos do Robô 📝 para você aprovar" if aprovacao_ligada(config)
             else "vai ao ar sozinho, porque a aprovação está desligada (o aviso do rascunho diz a hora)")
    avisar(f"🎞️ Robô da Shopee Vídeo: fiz o vídeo de IA {vira}, com a nossa edição e o Rótulo de IA ligado, e "
           f"{chega}.\n\n"
           f"Produto: {atual.get('nome', '')}\n{de_onde_veio_o_produto_do_video_de_ia(atual)}"
           f"{flow.legenda_da_producao(atual)}")
    return "vídeo de IA: pronto para o rascunho"


def _anotar_o_silencio(atual, agora=None):
    """
    A decisão do silêncio do vídeo de IA (P262) no registro: a duração que a IA escolheu, "cortado" com as durações
    e os pedaços tirados, ou "mantido" com o porquê fixo do flow. Só números e textos fixos.
    """
    silencio = atual.get("silencio") or {}
    pedida = f"{atual['duracao_pedida']} s; " if atual.get("duracao_pedida") else ""
    if silencio.get("decisao") == "cortado":
        detalhe = (f"{pedida}de {silencio.get('antes')} para {silencio.get('depois')} s, "
                   f"{silencio.get('cortes')} pedaço(s) parado(s)")
    else:
        detalhe = f"{pedida}{silencio.get('motivo') or '?'}"
    registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, f"silêncio {silencio.get('decisao') or '?'}",
                                 detalhe, ok=None, agora=agora)


def _anotar_a_imagem(agora=None):
    """
    O que houve com a imagem do personagem com o produto (P260 1) no registro: o personagem (a chave) e quantas
    imagens, ou o porquê sem ela (o texto fixo do código; sem foto aprovada e a propaganda que a IA quis só com o
    produto, P278 1, não são falha). Nada sem a imagem tentada.
    """
    imagem = flow.producao().get("imagem") or {}
    if imagem.get("estado") == "feita":
        registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "imagem do personagem",
                                     f"{imagem.get('personagem')}; {imagem.get('tentativas', 1)} imagem(ns)", ok=True,
                                     agora=agora)
    elif imagem.get("estado") == "sem":
        motivo = imagem.get("motivo") or "?"
        registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "sem a imagem do personagem", motivo,
                                     ok=None if motivo in (flow.SEM_FOTO_APROVADA, flow.SO_O_PRODUTO) else False,
                                     agora=agora)


def de_onde_veio_o_produto_do_video_de_ia(atual):
    """
    A linha do aviso do vídeo de IA pronto que diz a escolha do produto (P234 1), com o nível em que ele entrou (P252
    1) e a época, quando ele combina com ela (P311 1); "" sem a lista de onde veio.
    """
    if not atual.get("origem"):
        return ""
    valor = assistente._reais(atual.get("valor") or 0)
    epoca = frase_do_bonus(atual.get("epoca"), atual.get("mais_vendido"), "P311 1", atual.get("cupom"),
                           atual.get("campeao"), atual.get("tendencia"), atual.get("clima")) + frase_do_irmao(atual.get("irmao"))
    if atual.get("nivel") == 2 and atual.get("filtros"):
        return (f"Escolha: o que paga mais por venda ({valor}) entre {atual['origem']} que "
                f"{texto_dos_filtros(atual['filtros'])}, {SEM_POST_NEM_VIDEO_DE_IA}.{epoca}\n")
    if atual.get("nivel") == 1:
        return (f"Escolha: o que paga mais por venda ({valor}) entre {atual['origem']}, {SEM_POST_NEM_VIDEO_DE_IA}, "
                f"pelo 1º nível (nenhum produto do 2º nível serviu).{epoca}\n")
    return f"Escolha: o que paga mais por venda ({valor}) entre {atual['origem']}, {SEM_POST_NEM_VIDEO_DE_IA}.{epoca}\n"


# O vídeo gerado que não chega ao servidor em tantas rodadas é dado por perdido (o crédito já foi).
TENTATIVAS_DE_BAIXAR = 3


def _video_de_ia_parou(motivo, agora=None):
    """
    A produção parou no Flow (o caso já foi guardado). Antes do Gerar, nada foi gasto, e a produção tenta de novo
    no dia (video_de_ia_pendente). Depois do Gerar (o dos 8 s ou o do Estender, no vídeo de 16 s), o vídeo segue de
    onde parou na próxima rodada, sem gerar outro, até TENTATIVAS_DE_BAIXAR vezes. Devolve o resultado da rodada.
    """
    atual = flow.producao()
    motivo = f"vídeo de IA: {motivo}"
    depois_do_gerar = atual.get("estado") in ("gerando", "estendendo")
    perdido = False
    if depois_do_gerar:
        vezes = atual.get("tentativas_de_baixar", 0) + 1
        perdido = vezes >= TENTATIVAS_DE_BAIXAR
        if perdido:
            flow.guardar_producao(estado="descartado", tentativas_de_baixar=vezes, motivo=motivo)
            _soltar_a_fonte_do_video_de_ia(atual)
        else:
            flow.guardar_producao(tentativas_de_baixar=vezes)
    else:
        flow.guardar_producao(estado="parou", motivo=motivo)
        _soltar_a_fonte_do_video_de_ia(atual)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "parou",
                                 "depois do Gerar" if depois_do_gerar else "antes do Gerar", ok=False, agora=agora)
    registrar_tentativa("video_ia", "parou", motivo, agora=agora, video=atual.get("id_video", ""))
    if perdido:
        _avisar_o_video_de_ia_perdido(atual, f"parou no Google Flow em {TENTATIVAS_DE_BAIXAR} rodadas depois do Gerar")
    return f"{motivo}; parado"


def _video_de_ia_sem_creditos(e, agora=None):
    """
    O saldo do Flow não pagava o vídeo (flow.SemCreditos): nada foi gerado. O andamento fica "sem créditos", com o
    saldo e a hora da leitura, sem contar como tentativa do dia (a reserva do produto sai), e o robô fica nos vídeos
    dos grupos até o crédito voltar: a leitura seguinte vem depois de ESPERA_SEM_CREDITOS (pedido do Rafael,
    19/11/2026). Devolve o resultado da rodada.
    """
    atual = flow.producao()
    # A leitura de 2 em 2 h que ainda não acha crédito não avisa de novo: só a que muda o andamento (P257 1).
    acabaram_agora = atual.get("estado") != flow.SEM_CREDITOS
    _soltar_a_fonte_do_video_de_ia(atual)
    # A tentativa que esta rodada abriu (o "escolhido" do comecar_producao) não conta: o problema não é o produto.
    tentativas = max(0, int(atual.get("tentativas_de_gerar") or 0) - (atual.get("estado") == "escolhido"))
    flow.guardar_producao(estado=flow.SEM_CREDITOS, saldo=e.saldo, preciso=e.preciso, tentativas_de_gerar=tentativas,
                          sem_creditos_em=agora_br(agora).strftime("%Y-%m-%d %H:%M:%S"))
    registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "sem créditos",
                                 f"{e.saldo} na conta, o vídeo pede {e.preciso}", ok=None, agora=agora)
    if acabaram_agora:
        _avisar_os_creditos(AVISO_DOS_CREDITOS_ACABARAM.format(saldo=e.saldo, preciso=e.preciso), "acabaram", agora)
    return f"vídeo de IA: {texto_sem_creditos(flow.producao())}"


# O aviso no privado quando os créditos do Flow acabam e quando voltam, uma vez cada (a leitura de 2 em 2 h que
# ainda não acha crédito fica calada). Escolha do Rafael (19/11/2026, P257 1): DECISOES.md, Shopee Vídeo.
AVISO_DOS_CREDITOS_ACABARAM = (
    "🪙 Robô da Shopee Vídeo: os créditos do Google Flow acabaram: {saldo} na conta, e o vídeo de IA pede {preciso}. "
    "Fico só nos vídeos dos grupos e confiro o saldo de novo a cada 2 h; aviso quando o crédito voltar.")
AVISO_DOS_CREDITOS_DE_VOLTA = (
    "✅ Robô da Shopee Vídeo: os créditos do Google Flow voltaram: {saldo} na conta. O vídeo de IA volta a sair.")


def _avisar_os_creditos(texto, quando, agora=None):
    """O aviso dos créditos do Flow no privado do Rafael (P257 1); o registro diz se chegou."""
    chegou = avisar(texto)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "aviso dos créditos",
                                 f"{quando} - {'no privado' if chegou else 'não chegou'}", ok=None, agora=agora)


def _video_de_ia_sem_ficar_pronto(d, agora=None):
    """
    O vídeo gerado não ficou pronto a tempo nesta rodada (o porquê no andamento, "espera"). Conta entre as
    TENTATIVAS_DE_BAIXAR rodadas depois do Gerar, como a parada (P232 1 e P247 1: até 3 rodadas): o vídeo de IA vem
    antes do rascunho, das respostas e do feed (o_que_fazer), e um vídeo que nunca fica pronto (a continuação que o
    Flow perdeu) prenderia o robô numa espera atrás da outra. Na última, ele sai ("descartado"), com a tela do Flow
    guardada para o Claude ver o porquê. Devolve o resultado da rodada.
    """
    atual = flow.producao()
    vezes = atual.get("tentativas_de_baixar", 0) + 1
    espera = atual.get("espera") or flow.ESPERA_DOS_8_S
    if vezes < TENTATIVAS_DE_BAIXAR:
        flow.guardar_producao(tentativas_de_baixar=vezes)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "gerado",
                                     f"baixa na próxima rodada ({espera}; rodada {vezes} de {TENTATIVAS_DE_BAIXAR})",
                                     ok=None, agora=agora)
        return "vídeo de IA: gerado, mas não ficou pronto a tempo; a próxima rodada baixa"
    motivo = f"vídeo de IA: não ficou pronto no Flow em {vezes} rodadas ({espera})"
    casos_robo.guardar(d, "video de IA", "parou", motivo, passo="flow")
    flow.guardar_producao(estado="descartado", tentativas_de_baixar=vezes, motivo=motivo)
    _soltar_a_fonte_do_video_de_ia(atual)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "parou", f"não ficou pronto ({espera})",
                                 ok=False, agora=agora)
    registrar_tentativa("video_ia", "parou", motivo, agora=agora, video=atual.get("id_video", ""))
    _avisar_o_video_de_ia_perdido(atual, f"não ficou pronto no Google Flow em {vezes} rodadas ({espera})")
    return f"{motivo}; parado"


def _avisar_o_video_de_ia_perdido(atual, porque):
    """
    O aviso do vídeo de IA gerado que saiu sem chegar ao servidor (as rodadas depois do Gerar acabaram), como o dos
    outros descartados (P245 1): o do De IA ✨ diz como pedir outro (o Preparar 1 Agora ⚡ conta com este aviso).
    """
    if atual.get("do_botao"):
        qual, depois = "que você pediu", (" Toque de novo em Preparar 1 Agora ⚡ → De IA ✨ para tentar outro, se o dia "
                                          "ainda tiver espaço para vídeo de IA.")
    else:
        qual, depois = "de hoje", " O de amanhã sai normalmente."
    avisar(f"⚠️ Robô da Shopee Vídeo: o vídeo de IA {qual} {porque} e saiu: ele não vira rascunho.{depois}\n\n"
           f"Produto: {atual.get('nome', '')}")


def video_de_ia_para_o_rascunho(evitar=(), ja_postados=None, agora=None, esperar=True):
    """
    O vídeo de IA do dia pronto (P232 1) no jeito de um vídeo da fonte, para o preparar_rascunho: o arquivo é o do
    Flow, e o link, o do produto escolhido; "video_ia" leva o andamento. None sem ele, com ele de lado hoje (evitar:
    as tentativas do horário acabaram) ou com o produto postado nos últimos 7 dias (P307: ele sai). Com a edição do
    Claude ligada (edicao_claude.LIGADA), o vídeo de IA do robô espera o editado do Claude com a skill de edição do
    curso até 24 h depois de pronto (P420 1, P421 1 e P422 1): None enquanto espera; com o editado, ele vai em
    "corpo_da_skill"; passado o prazo, vai com a edição de hoje. "vez_do_claude" leva a vez (edicao_claude.vez). O do
    De IA ✨ do Preparar 1 Agora ⚡ (o Rafael pediu agora: esperar=False, ou o vídeo feito pelo botão) não espera.
    """
    atual = flow.video_pronto()
    if not atual or atual.get("id_video") in set(evitar):
        return None
    ja_postados = produtos_ja_postados() if ja_postados is None else ja_postados
    if atual.get("item") and atual["item"] in ja_postados:
        flow.guardar_producao(estado="descartado", motivo=PRODUTO_JA_POSTADO)
        _soltar_a_fonte_do_video_de_ia(atual)
        edicao_claude.largar(atual.get("id_video"))
        registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "descartado", "produto já postado", ok=None)
        return None
    # O De IA ✨ pedido no painel não espera a edição do Claude, só o vídeo de IA do dia. Escolha do Rafael (P425 1):
    # DECISOES.md, Trabalho com o Claude.
    vez = _vez_do_claude(atual, agora) if esperar and not atual.get("do_botao") else edicao_claude.FORA_DO_CAMINHO
    if vez == edicao_claude.ESPERANDO:
        return None
    if vez != edicao_claude.EDITADO and not esperar and edicao_claude.guardado(atual.get("id_video")):
        # Pedido agora: o que já voltou do Claude vai editado por ele; o que ainda não voltou, com a edição de hoje.
        vez = (edicao_claude.EDITADO if edicao_claude.editado(atual.get("id_video"))
               else edicao_claude.PEDIDO_AGORA)
    corpo = edicao_claude.editado(atual["id_video"]) if vez == edicao_claude.EDITADO else ""
    return {"id": atual["id_video"], "arquivo": atual["arquivo"], "link": atual["link"], "nome": atual["nome"],
            "de_video": False, "item_do_link": atual.get("item", ""), "valor": atual.get("valor"), "video_ia": atual,
            "vez_do_claude": vez, **({"corpo_da_skill": corpo} if corpo else {}),
            **(_escolhas_do_claude(atual["id_video"]) if corpo else {})}


def _escolhas_do_claude(ident):
    """O que o Claude pediu do que vai por cima do corpo dele, e o som dele já com o da capa (opcoes.json)."""
    espera = edicao_claude.miniatura_em(ident)
    return {**({"sem_a_chamada": True} if edicao_claude.sem_a_chamada(ident) else {}),
            **({"som_da_capa": True} if edicao_claude.som_da_capa(ident) else {}),
            **({"miniatura_em": espera} if espera else {})}


def _vez_do_claude(atual, agora=None):
    """
    A vez do vídeo de IA pronto no caminho do Claude (edicao_claude.vez): na 1ª vez, ele é guardado para o Claude,
    com o prazo contado de quando ficou pronto (a conferência do Flow, P422 1). Com a edição do Claude ou a dos vídeos
    (o painel) desligada, ou sem conseguir guardar, fica fora do caminho: vai como hoje.
    """
    # Com a edição dos vídeos desligada no painel, o vídeo vai sem edição nenhuma: esperar o Claude não faz sentido.
    if not edicao_claude.LIGADA or not edicao_video.ligada():
        return edicao_claude.FORA_DO_CAMINHO
    ident = atual.get("id_video")
    vez = edicao_claude.vez(ident, agora)
    if vez == edicao_claude.FORA_DO_CAMINHO:
        # Só o que serve à edição: o nome do produto (a manchete, se o Rafael aprovar), o formato e a fala pedida.
        dados = {chave: atual[chave] for chave in ("nome", "estilo", "formato", "fala", "duracao") if atual.get(chave)}
        if edicao_claude.guardar(ident, edicao_claude.VIDEO_DE_IA, atual.get("arquivo"), atual.get("foto"), dados,
                                 pronto_em=atual.get("conferido_em") or None, agora=agora):
            vez = edicao_claude.vez(ident, agora)
    return vez


# Os rascunhos do robô com os vídeos da fonte também esperam a edição do Claude com a skill (P434 1), sem voz de IA
# (P443 1). Até ANTES_DO_HORARIO antes do próximo horário do plano, de passagem na rodada e sem o celular, o robô
# separa o vídeo desse rascunho (separar_para_o_claude, com a mesma escolha do preparar_rascunho) e o guarda no
# caminho do Claude (edicao_claude, o tipo VIDEO_DA_FONTE, que chama o Claude na hora). O vídeo separado fica
# reservado como o do rascunho (o assistente e a escolha seguinte não o pegam), e o horário espera a edição
# (esperando_o_claude) até os prazos da P434 1 (edicao_claude.vez: 30 min sem o Claude abrir o vídeo, 2 h depois de
# aberto). O rascunho sai com o corpo do Claude, sem a narração da P355 1 e fora das medições dela e da frase do
# começo (P390 1), ou, sem o Claude a tempo, com a edição de hoje. O Preparar 1 Agora ⚡ e o Fazer Agora ⏩ não
# esperam: o separado que ainda espera fica para o horário, e eles vão com outro vídeo (como o De IA ✨, P425 1).
# Escolhas do Rafael (P434 1 e P443 1): DECISOES.md, Trabalho com o Claude.
FONTE_ESPERA_O_CLAUDE = True
ANTES_DO_HORARIO = timedelta(hours=1)
CHAVE_DO_SEPARADO = "shopee_video_separado_para_o_claude"
PROCESSO_DO_SEPARADO = "edição do Claude: vídeo da fonte do rascunho"
# Sem a voz de IA na edição do Claude (P443 1): o dados.json leva a narração "nenhuma", como no grupo dos amigos.
SEM_NARRACAO_PARA_O_CLAUDE = "nenhuma"
# Sem vídeo na fonte, a separação seguinte espera este tanto (a escolha não fica batendo na API a cada rodada).
ESPERA_SEM_VIDEO_PARA_O_CLAUDE = timedelta(minutes=30)
# Os campos do vídeo da fonte que o separado guarda no banco: só o que o preparar_rascunho usa.
CAMPOS_DO_SEPARADO = ("id", "arquivo", "link", "nome", "de_video", "valor", "vendas", "nota", "posicao", "epoca",
                      "mais_vendido", "tendencia", "cupom", "campeao", "clima", "do_dia", "destaques", "assinatura", "item_do_link")


def ident_da_fonte(id_video):
    """O nome do vídeo da fonte do rascunho no caminho do Claude (o do modo assistente começa com "fonte_")."""
    return edicao_claude.nome_da_pasta(f"robo_{id_video}")


def separado():
    """O vídeo da fonte separado para o próximo rascunho ({"video", "ident", "separado_em"}), ou {} sem ele."""
    valor = db.ler_config(CHAVE_DO_SEPARADO, {}) or {}
    if not isinstance(valor, dict) or not isinstance(valor.get("video"), dict) or not valor.get("ident"):
        return {}
    return valor


def fonte_espera_o_claude(config):
    """
    Os rascunhos dos vídeos da fonte esperam o Claude? Com a skill em todas as edições e a chamada na hora prontas
    (espera_do_claude.pode_esperar: sem a chave, o Claude não acorda) e a edição dos vídeos ligada para a fonte do painel.
    """
    return bool(FONTE_ESPERA_O_CLAUDE and espera_do_claude.pode_esperar()
                and edicao_video.vale_para(config.get("fonte", assistente.FONTE_PADRAO)))


def proximo_horario(config, agora=None):
    """O próximo horário de rascunho do plano de hoje que ainda não saiu (datetime de Brasília), ou None."""
    estado = estado_do_dia(config, agora)
    horarios = sorted(estado.get("horarios") or [])
    feitos = estado.get("feitos", 0)
    if feitos >= len(horarios):
        return None
    hora, minuto = (int(parte) for parte in horarios[feitos].split(":"))
    return agora_br(agora).replace(hour=hora, minute=minuto, second=0, microsecond=0)


def separar_para_o_claude_pendente(config, agora=None):
    """
    O vídeo do próximo rascunho do plano vai agora ao Claude? Com a espera ligada (fonte_espera_o_claude), sem outro
    separado, com o próximo horário a ANTES_DO_HORARIO ou menos (ou já passado) e fora da espera depois da separação
    que não achou vídeo. O separado velho, que o caminho do Claude já apagou (edicao_claude.DIAS_NO_SERVIDOR), sai.
    """
    atual = separado()
    if atual:
        if (atual.get("separado_em") or _momento(agora)) < _momento(
                agora_br(agora) - timedelta(days=edicao_claude.DIAS_NO_SERVIDOR)):
            soltar_o_separado("velho", agora)
        return False
    if not fonte_espera_o_claude(config):
        return False
    guardado = db.ler_config(CHAVE_DO_SEPARADO, {}) or {}
    sem_video = guardado.get("sem_video_em") if isinstance(guardado, dict) else ""
    if sem_video and sem_video > _momento(agora_br(agora) - ESPERA_SEM_VIDEO_PARA_O_CLAUDE):
        return False
    proximo = proximo_horario(config, agora)
    return proximo is not None and proximo - agora_br(agora) <= ANTES_DO_HORARIO


def separar_para_o_claude(config, agora=None):
    """
    Separa o vídeo do próximo rascunho e o guarda para o Claude (P434 1 e P443 1): a mesma escolha do
    preparar_rascunho (escolher_da_fonte), sem o celular; o vídeo fica reservado como o do rascunho. Os dados do
    Claude levam só o nome do produto da legenda e a narração "nenhuma". Devolve o que aconteceu, numa frase (o
    registro anota só rótulos).
    """
    evitar = evitar_hoje(config, agora)
    ja_postados = produtos_ja_postados(agora)
    de_volta = campeoes_de_volta(agora, ja_postados)
    video, sem_video = escolher_da_fonte(config, evitar, agora, ja_postados - de_volta, de_volta,
                                         anotar_sem_video=False, ha_tempo=True)
    if not video:
        db.salvar_config(CHAVE_DO_SEPARADO, {"sem_video_em": _momento(agora)})
        registro_processos.registrar(REGISTRO, PROCESSO_DO_SEPARADO, "sem vídeo", ok=None, agora=agora)
        return f"nenhum vídeo para o Claude: {sem_video}"
    ident = ident_da_fonte(video["id"])
    dados = {"nome": video.get("nome") or "", "narracao": SEM_NARRACAO_PARA_O_CLAUDE}
    if not ident or not edicao_claude.guardar(ident, edicao_claude.VIDEO_DA_FONTE, video["arquivo"], dados=dados,
                                               agora=agora):
        registro_processos.registrar(REGISTRO, PROCESSO_DO_SEPARADO, "não guardado", ok=False, agora=agora)
        return "o vídeo não foi guardado para o Claude"
    assistente.registrar(video["id"], "robo", "separado para o Claude", agora)
    guardado = {campo: video[campo] for campo in CAMPOS_DO_SEPARADO
                if isinstance(video.get(campo), (str, int, float, bool))}
    db.salvar_config(CHAVE_DO_SEPARADO, {"video": guardado, "ident": ident, "separado_em": _momento(agora)})
    # O fraco ganha a nitidez até o horário: ela entra no rascunho que sai com a edição do servidor (copiar_para_o_rascunho).
    nitidez_do_video.adiantar(video["arquivo"], ident)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_SEPARADO, "guardado",
                                 "link de vídeo" if video.get("de_video") else "link de produto", ok=True, agora=agora)
    return "o vídeo do próximo rascunho foi ao Claude"


def esperando_o_claude(agora=None):
    """O vídeo separado para o próximo rascunho ainda espera a edição do Claude, dentro do prazo (edicao_claude.vez)?"""
    atual = separado()
    return bool(atual) and edicao_claude.vez(atual["ident"], agora) == edicao_claude.ESPERANDO


def soltar_o_separado(motivo, agora=None, tirar_a_reserva=True):
    """
    O separado sai: do caminho do Claude (a pasta e o editado), da chave e, com tirar_a_reserva, da reserva (o vídeo
    volta à fonte). O rascunho salvo com ele fica com a reserva do rascunho (tirar_a_reserva=False).
    """
    atual = separado()
    if not atual:
        return
    edicao_claude.largar(atual["ident"])
    nitidez_do_video.largar()
    if tirar_a_reserva:
        with db.conexao() as con:
            assistente._criar_tabela(con)
            con.execute("DELETE FROM shopee_video_enviados WHERE id_unico = ? AND status = 'robo'",
                        (atual["video"].get("id"),))
    db.salvar_config(CHAVE_DO_SEPARADO, {})
    registro_processos.registrar(REGISTRO, PROCESSO_DO_SEPARADO, "solto", motivo, ok=None, agora=agora)


def manter_o_separado(id_video, agora=None):
    """
    O rascunho do separado que não saiu por um problema que não é do vídeo (o celular, o app, a rodada que morreu): o
    vídeo continua separado, com o editado do Claude, e volta à reserva que o desfazer tirou.
    """
    atual = separado()
    if atual and id_video and atual["video"].get("id") == id_video:
        assistente.registrar(id_video, "robo", "separado para o Claude", agora)


def _separar_junto(config, agora=None):
    """
    A separação do vídeo do próximo rascunho para o Claude (separar_para_o_claude), quando pendente, de passagem na
    rodada: fora da suspensão, e o que der errado fica no log e no registro, sem mudar a rodada.
    """
    try:
        if suspensa(config, agora) or not separar_para_o_claude_pendente(config, agora):
            return
        separar_para_o_claude(config, agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O vídeo do próximo rascunho não foi ao Claude: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_SEPARADO, "erro", type(e).__name__, ok=False, agora=agora)


def do_separado(evitar=(), nao_voltam=(), agora=None):
    """
    O vídeo separado para o Claude no rascunho de agora, com a vez dele (edicao_claude.vez, em "vez_do_claude") e o
    corpo do Claude quando voltou editado ("corpo_da_skill"); "separado" o marca. None sem ele, enquanto ele ainda
    espera o Claude (o pedido de agora não espera: ele fica para o horário) ou quando não serve mais (de lado hoje, o
    mesmo vídeo já usado, o produto postado nesse meio-tempo): esse sai, e a escolha segue como antes.
    """
    atual = separado()
    if not atual:
        return None
    video = dict(atual["video"])
    vez = edicao_claude.vez(atual["ident"], agora)
    if vez == edicao_claude.ESPERANDO:
        return None
    if (video.get("id") in set(evitar) or (video.get("assinatura") and video_ja_usado(video["assinatura"]))
            or (video.get("item_do_link") and video["item_do_link"] in set(nao_voltam))):
        soltar_o_separado("não serve mais", agora)
        return None
    video.update(separado=True, vez_do_claude=vez)
    if vez == edicao_claude.EDITADO:
        video["corpo_da_skill"] = edicao_claude.editado(atual["ident"])
        video.update(_escolhas_do_claude(atual["ident"]))
    return video


def resumo_do_video_de_ia(atual):
    """
    O que fica no rascunho (coluna video_ia) do vídeo que o Flow fez; no de 16 s (P247 1), também a duração, a fala
    pedida e a que o servidor ouviu, que o Rafael vê em Rascunhos do Robô 📝 antes de aprovar (P248 1), e o formato e o
    personagem, ou por que o vídeo saiu sem ele (P260 1). Desde a P262, a duração que a IA escolheu, com o porquê, e o
    silêncio cortado ou mantido (o de 8 s, "curta", também). Desde a P387 1, o jeito do pedido ("pedido": em JSON ou o
    de hoje), para o checkup comparar as visualizações dos dois; e, desde 25/12/2026, o roteiro sorteado ("variacao").
    """
    resumo = {chave: atual.get(chave) for chave in ("modelo", "custo", "estilo", "cena", "conferencia", "gerado_em",
                                                    "resolucao")}
    resumo.update({chave: atual[chave] for chave in ("longa", "curta", "duracao", "fala", "fala_conferida", "formato",
                                                      "personagem", "duracao_pedida", "motivo_da_duracao", "silencio",
                                                      "pedido", "json_falhou", "variacao")
                   if atual.get(chave)})
    if atual.get("imagem"):
        resumo["imagem"] = {chave: atual["imagem"][chave] for chave in ("estado", "personagem", "pessoa", "storyboard", "motivo",
                                                                        "tentativas") if chave in atual["imagem"]}
    return resumo


def _video_de_ia_nao_saiu(video, do_video, agora=None, motivo="", visto=""):
    """
    O rascunho do vídeo de IA não saiu: com o problema no próprio vídeo, ele sai ("descartado") e vai ao privado do
    Rafael com o motivo da Parada e o que a IA viu (visto), só para ele ver (P245 1); sem ele (o celular, o app), fica
    para o próximo horário, até flow.TENTATIVAS_DO_RASCUNHO, e depois sai ("desistiu").
    """
    if not video or not video.get("video_ia"):
        return
    vezes = flow.producao().get("tentativas_do_rascunho", 0) + 1
    estado = "descartado" if do_video else "desistiu" if vezes >= flow.TENTATIVAS_DO_RASCUNHO else ""
    flow.guardar_producao(tentativas_do_rascunho=vezes, **({"estado": estado} if estado else {}))
    if estado:
        edicao_claude.largar(video.get("id"))
    registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "rascunho não saiu",
                                 {"descartado": "problema no próprio vídeo", "desistiu": "tentativas acabaram"}.get(
                                     estado, f"tentativa {vezes} de {flow.TENTATIVAS_DO_RASCUNHO}"),
                                 ok=False, agora=agora)
    if estado == "descartado":
        atual = flow.producao()
        do_botao = atual.get("do_botao")
        depois = (" Toque de novo em Preparar 1 Agora ⚡ → De IA ✨ para tentar outro, se o dia ainda tiver espaço "
                  "para vídeo de IA." if do_botao else " O de amanhã sai normalmente.")
        # A conferência do Flow, que deixou o vídeo passar, fica de fora: o porquê é o do rascunho.
        mandar_o_video_de_ia_descartado(atual, (
            f"⚠️ Robô da Shopee Vídeo: o vídeo de IA {'que você pediu' if do_botao else 'de hoje'} não virou "
            f"rascunho: {motivo or 'um problema no próprio vídeo'}.{depois}"
            + (f"\n\nO que a IA viu: {visto}" if visto else "")
            + f"\n\nProduto: {atual.get('nome', '')}\n{flow.legenda_da_producao(atual, com_a_conferencia=False)}"),
            agora)


# O vídeo de IA descartado (pela conferência do Flow ou por um problema do próprio vídeo no rascunho, como a
# conferência do produto) vai ao privado do Rafael logo depois do aviso, só para ele ver: não vira rascunho e não é
# postado. Escolha do Rafael (16/11/2026, P245 1): DECISOES.md, Shopee Vídeo.
LEGENDA_DO_DESCARTADO = ("🗑️ O vídeo de IA descartado, o do aviso acima, só para você ver: não vira rascunho e não é "
                         "postado.")


def mandar_o_video_de_ia_descartado(atual, aviso, agora=None):
    """
    O aviso do vídeo de IA descartado e, logo depois, o próprio vídeo, com a LEGENDA_DO_DESCARTADO (P245 1). Sem o
    arquivo no servidor, ou sem o Telegram aceitar o vídeo (o Bot API não manda mais de 50 MB), vai só o aviso. O
    registro diz se o vídeo foi. True quando o vídeo chegou.
    """
    avisar(aviso)
    arquivo = atual.get("arquivo") or ""
    foi = bool(arquivo) and os.path.exists(arquivo) and avisar_video(arquivo, LEGENDA_DO_DESCARTADO)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "descartado no privado",
                                 "com o vídeo" if foi else "só o aviso, sem o vídeo", ok=None, agora=agora)
    return bool(foi)


def _o_que_a_ia_viu(ident):
    """O que a IA disse na última conferência do rascunho (a coluna conferencia); "" sem ela."""
    try:
        vistos = json.loads((pegar(ident) or {}).get("conferencia") or "[]")
    except ValueError:
        return ""
    return str(vistos[-1]).strip() if isinstance(vistos, list) and vistos else ""


def escolher_da_fonte(config, evitar, agora, nao_voltam, de_volta, anotar_sem_video=True, ha_tempo=False):
    """
    (o vídeo da fonte do rascunho, "") ou (None, o porquê): o de produto que paga mais por venda entre os próximos
    (escolher_o_video, P194 1), passando ao seguinte, até VIDEOS_SEM_OFERTA_POR_RODADA vezes, o vídeo já usado (P307),
    o de produto sem oferta e o de produto já postado nos últimos 7 dias (P307 e P323 1), cada um anotado como pulado.
    anotar_sem_video=False (a separação para o Claude, P443 1): sem a tentativa "sem vídeo" no histórico, que é do
    rascunho. ha_tempo (também a separação, 1 h antes do horário): dá tempo de refazer a imagem muito fraca
    (nitidez_do_video.adiantar); sem ele, o vídeo só com esse defeito fica na fonte, para um horário com tempo.
    """
    for _ in range(VIDEOS_SEM_OFERTA_POR_RODADA):
        # O de produto que paga mais por venda entre os próximos da fonte (P194 1).
        video, sem_video = escolher_o_video(config, evitar, agora, nao_voltam, de_volta)
        if not video:
            if anotar_sem_video:
                registrar_tentativa("rascunho", "sem vídeo", sem_video, agora=agora)
            return None, sem_video
        # O vídeo que o robô ou o assistente já usou não volta, nem noutro arquivo (P307).
        video["assinatura"] = assinatura_do(video)
        if video_ja_usado(video["assinatura"]):
            motivo = MESMO_VIDEO
        elif not videos.cabe_na_shopee_video(video["arquivo"], edicao_video.SEGUNDOS_DA_FOTO):
            motivo = FORA_DO_TEMPO
        elif achados := defeitos_da_origem.porque_pular(video["arquivo"], ha_tempo):
            motivo = f"{COM_DEFEITOS}: {achados}"
            if achados == defeitos_da_origem.IMAGEM:
                evitar = [*evitar, video["id"]]
                continue
        # No link de vídeo, os produtos vêm do Ver Produtos, no celular.
        elif video["de_video"]:
            return video, ""
        else:
            motivo = SEM_OFERTA
            if ps.nome_do_produto(video):
                # O produto do link que foi ao ar há menos de 7 dias ainda não volta, menos o campeão (P307 e
                # P323 1).
                video["item_do_link"] = item_do_video(video)
                if video["item_do_link"] not in nao_voltam:
                    return video, ""
                motivo = PRODUTO_JA_POSTADO
                anotar_onde_ja_foi(video["item_do_link"], "robô", agora)
        atualizar(criar(video["id"], agora), estado="pulado", motivo=motivo)
        registrar_tentativa("rascunho", "pulado", motivo, agora=agora, video=video["id"])
    resultado = (f"os próximos {VIDEOS_SEM_OFERTA_POR_RODADA} vídeos da fonte são de produtos sem oferta de "
                 "afiliado ou já postados, ou vídeos já usados, fora do tempo da Shopee Vídeo ou cheios de defeitos")
    if anotar_sem_video:
        registrar_tentativa("rascunho", "sem vídeo", resultado, agora=agora)
    return None, resultado


def preparar_rascunho(d, config, agora=None, de=None):
    """
    Um rascunho novo, do vídeo da fonte até Rascunhos, com todas as conferências. O vídeo
    fica reservado (o assistente não o pega) enquanto o robô trabalha nele.

    Antes de tocar no celular, o vídeo cujo produto não tem oferta de afiliado (a API não
    diz o produto: não paga comissão) fica de lado, e o robô passa ao próximo na mesma
    rodada, sem gastar a tentativa do horário. Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    O vídeo de IA do dia pronto vira o rascunho do horário, no lugar de um vídeo da fonte (P232 1).
    de (o Preparar 1 Agora ⚡, P243): "fonte" fica só com os vídeos da fonte; "ia", só com o vídeo de IA pronto.
    """
    evitar = evitar_hoje(config, agora)
    # O vídeo de IA fica com os 7 dias (P307); os vídeos da fonte, com o campeão que volta antes (P323 1).
    ja_postados = produtos_ja_postados(agora)
    de_volta = campeoes_de_volta(agora, ja_postados)
    nao_voltam = ja_postados - de_volta
    # Desligado no painel, o vídeo de IA pronto espera o Rafael ligar de novo; o De IA ✨ do botão o usa mesmo assim.
    usa_o_de_ia = de == "ia" or (de is None and video_de_ia_ligado(config))
    do_flow = video_de_ia_para_o_rascunho(evitar, ja_postados, agora, esperar=de != "ia") if usa_o_de_ia else None
    if de == "ia" and not do_flow:
        resultado = "o vídeo de IA não está pronto para o rascunho"
        registrar_tentativa("rascunho", "sem vídeo", resultado, agora=agora)
        return resultado
    # O vídeo separado para o Claude vem antes da escolha (P434 1 e P443 1), e o de IA pronto, antes dele.
    video = do_flow or (do_separado(evitar, nao_voltam, agora) if de != "ia" else None)
    if not video:
        video, sem_video = escolher_da_fonte(config, evitar, agora, nao_voltam, de_volta)
        if not video:
            return sem_video
    ident = criar(video["id"], agora)
    if video.get("assinatura"):
        # A assinatura da imagem do vídeo: o mesmo vídeo não volta, nem noutro arquivo (P307).
        atualizar(ident, assinatura=video["assinatura"])
    if video.get("valor") is not None:
        # O que o produto do link paga por venda, para a medição da escolha (P194 1).
        atualizar(ident, valor=f"{video['valor']:.2f}")
    if video.get("destaques") is not None:
        # Quantos vídeos em destaque a página dele tinha, para a medição da estratégia de 16/12/2026.
        atualizar(ident, destaques=str(video["destaques"]))
    if video.get("video_ia"):
        # O que o Flow fez fica no rascunho: o texto dele e a medição das punições dizem que é vídeo de IA (P232 1).
        atualizar(ident, video_ia=resumo_do_video_de_ia(video["video_ia"]))
    assistente.registrar(video["id"], "robo", "rascunho do robô", agora)
    # curtidos: os produtos que o robô curtiu (descurtir_no_fim); celular: se ele já usou o
    # celular (o caso só lê a tela quando ela é deste rascunho).
    curtidos, celular = [], []
    comeco = time.monotonic()
    try:
        _preparar(d, ident, video, config.get("fonte", assistente.FONTE_PADRAO), agora, curtidos, celular)
    except Suspensa as e:
        _desfazer_reserva(ident, video["id"], "conta suspensa", False)
        _video_de_ia_nao_saiu(video, False, agora)
        manter_o_separado(video["id"] if video.get("separado") else None, agora)
        registrar_tentativa("rascunho", "suspensa", str(e), _produto_do_video(video), agora, video["id"])
        if curtidos:
            gravar_estado(favoritos_limpos=False)
        raise
    except Verificacao:
        _guardar_caso(d, "rascunho", "verificação", "verificação da Shopee na tela", video, ident, agora)
        _desfazer_reserva(ident, video["id"], "verificação", False)
        _video_de_ia_nao_saiu(video, False, agora)
        manter_o_separado(video["id"] if video.get("separado") else None, agora)
        if curtidos:
            # Na Verificação o robô para sem descurtir: a curtida fica para as 4h.
            gravar_estado(favoritos_limpos=False)
        registrar_tentativa("rascunho", "verificação", "verificação da Shopee na tela", _produto_do_video(video), agora,
                            video["id"])
        raise
    except Parada as e:
        # O de lado no dia pelo que paga (P200 1) não é falha: sem caso, e o vídeo volta amanhã.
        de_lado = isinstance(e, DeLadoNoDia)
        resultado = "de lado" if de_lado else "pulado" if e.do_video else "parou"
        # O que a IA viu no vídeo de IA que ela recusou, lido antes de o rascunho sair, vai com ele ao privado (P245 1).
        visto = (_o_que_a_ia_viu(ident) if video.get("video_ia") and e.motivo.startswith(ps.MOTIVO_OUTRO_PRODUTO)
                 else "")
        if de_lado:
            _deixar_de_lado_no_dia([video["id"]], config, agora)
        else:
            _guardar_caso(d if celular else None, "rascunho", resultado, e.motivo, video, ident, agora)
        # O vídeo de IA que não sai não fica entre os pulados da fonte: o andamento dele diz o que houve
        # (_video_de_ia_nao_saiu).
        _desfazer_reserva(ident, video["id"], e.motivo, e.do_video and not de_lado and not video.get("video_ia"))
        _video_de_ia_nao_saiu(video, e.do_video, agora, e.motivo, visto)
        if video.get("separado"):
            # O separado com problema próprio (ou de lado hoje) sai do caminho do Claude; o resto o mantém (P443 1).
            if e.do_video or de_lado:
                soltar_o_separado("de lado hoje" if de_lado else "problema no próprio vídeo", agora)
            else:
                manter_o_separado(video["id"], agora)
        registrar_tentativa("rascunho", resultado, e.motivo, _produto_do_video(video), agora, video["id"])
        e.id_video = video["id"]
        if celular:
            # Com o caso já guardado com a tela da falha: o app aberto há muitas horas ou sem memória
            # é fechado e reaberto (P193 1 e P215 1), e o descurtir do fim já vai no app novo.
            try:
                reabrir_o_app_antigo_ou_sem_memoria(d, e.motivo)
            except Verificacao:
                if curtidos:
                    gravar_estado(favoritos_limpos=False)
                raise
        descurtir_no_fim(d, video, curtidos)
        raise
    except Exception as e:
        _guardar_caso(d if celular else None, "rascunho", "erro", f"erro inesperado ({type(e).__name__})", video,
                      ident, agora)
        _desfazer_reserva(ident, video["id"], type(e).__name__, False)
        _video_de_ia_nao_saiu(video, False, agora)
        manter_o_separado(video["id"] if video.get("separado") else None, agora)
        registrar_tentativa("rascunho", "erro", f"erro inesperado ({type(e).__name__})", _produto_do_video(video), agora,
                            video["id"])
        e.id_video = video["id"]
        descurtir_no_fim(d, video, curtidos)
        raise
    produtos = (pegar(ident) or {}).get("produtos") or []
    registrar_tentativa("rascunho", "salvo", produto=", ".join(produtos) or _produto_do_video(video), agora=agora,
                        video=video["id"])
    if video.get("video_ia"):
        flow.guardar_producao(estado="usado", rascunho=ident, usado_em=_momento(agora))
        registro_processos.registrar(REGISTRO, PROCESSO_DO_VIDEO_DE_IA, "virou rascunho", ok=True, agora=agora)
        # Com a edição do Claude ou, passado o prazo, com a de hoje (P422 1); a pasta do caminho sai.
        edicao_claude.anotar_a_vez(video.get("vez_do_claude"), agora)
        edicao_claude.largar(video["id"])
    elif video.get("separado"):
        # Com a edição do Claude ou, sem ele a tempo, com a de hoje (P434 1 e P443 1); o separado sai, e o vídeo fica
        # com a reserva do rascunho.
        edicao_claude.anotar_a_vez(video.get("vez_do_claude"), agora, tipo=edicao_claude.VIDEO_DA_FONTE)
        soltar_o_separado("rascunho salvo", agora, tirar_a_reserva=False)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_TEMPO, faixa_do_tempo(time.monotonic() - comeco),
                                 f"{max(len(produtos), 1)} produto(s)")
    descurtir_no_fim(d, video, curtidos)
    return "rascunho salvo"


# O tempo de cada rascunho salvo, em faixas de 5 min, com quantos produtos ele levou: a régua
# dos prazos do rascunho (MINUTOS_PARA_OS_ESPACOS e MINUTOS_PARA_ANEXAR_OS_A_MAIS) dentro da
# rodada (MAXIMO_DA_RODADA). Só números no registro.
PROCESSO_DO_TEMPO = "tempo do rascunho"


def faixa_do_tempo(segundos):
    """A faixa de 5 min em que cai o tempo (ex.: 754 s → "10 a 15 min")."""
    comeco = int(segundos // 300) * 5
    return f"{comeco} a {comeco + 5} min"


def descurtir_no_fim(d, video, curtidos):
    """
    O fim de cada rascunho, salvo ou não: descurte os produtos que o robô curtiu nele
    (curtidos: (NoVerProdutos, nome), pelo cartão da lista do Ver Produtos, ou (link, nome), pelo
    link, com os produtos a mais da P59; o link None é o do vídeo), pelo mesmo caminho do curtir. A
    curtida só serve para o produto subir em Minhas Curtidas; o rascunho salvo guarda o
    produto anexado, e o postar confere a tela final antes de tocar em Postar. O que não
    descurtir aqui fica para o descurtir das 4h. A Verificação da Shopee segue parando
    tudo; a conta suspensa não passa por aqui (o robô não toca no celular nela).
    Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    """
    if not curtidos:
        return
    todos = False
    try:
        # Os curtidos pela lista do Ver Produtos são achados de novo nela, pelo nome do cartão (os
        # do Ver Mais também); os outros, um por um, pelo link de cada um. A lista só fica limpa
        # se todos descurtirem.
        pela_lista = [(onde.cartao, nome) for onde, nome in curtidos if isinstance(onde, NoVerProdutos)]
        descurtidos = 0
        if pela_lista:
            _abrir_ver_produtos(d, video)
        for cartao, nome in pela_lista:
            achado = _achar_cartao(d, lambda texto, cartao=cartao: texto == cartao, {cartao})
            if not achado or ps.proibido_no_ponto(achado[2], *achado[1]):
                registro_processos.registrar(REGISTRO, "descurtir no fim do rascunho", "produto fora da lista",
                                             ok=False)
                continue
            d.click(*achado[1])
            pausa(8)
            xml = tela(d)
            if ps.nome_na_pagina_do_produto(xml) == nome:
                descurtidos += ps.descurtir_na_pagina(d, xml)[0]
            else:
                registro_processos.registrar(REGISTRO, "descurtir no fim do rascunho", "outro produto no cartão",
                                             ok=False)
            d.press("back")
            pausa(4)
        for link, _nome in [(onde, nome) for onde, nome in curtidos if not isinstance(onde, NoVerProdutos)]:
            link = link or video["link"]
            ir_ao_inicio(d)
            ps.limpar_aviso_rapido(d)
            ps.abrir_link(d, link)
            pausa(8)
            descurtidos += ps.descurtir(d, dict(video, link=link))[0]
        todos = descurtidos == len(curtidos)
    except Verificacao:
        gravar_estado(favoritos_limpos=False)
        raise
    except Parada as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não descurti no fim do rascunho: {ps.mascarar(e.motivo)}")
        registro_processos.registrar(REGISTRO, "descurtir no fim do rascunho", "parou", ok=False)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao descurtir no fim do rascunho: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, "descurtir no fim do rascunho", "erro", type(e).__name__, ok=False)
    if not todos:
        # Uma curtida ficou para trás: a lista não está limpa até o descurtir das 4h (P27).
        gravar_estado(favoritos_limpos=False)


def _guardar_caso(d, acao, resultado, motivo, video=None, ident=None, agora=None):
    """
    O caso completo da tentativa que não deu certo (motivo, vídeo, título, produtos, print e
    tela), cifrado para o checkup do Claude e apagado depois (casos_robo). Pedido do
    Rafael: DECISOES.md, Shopee Vídeo.
    """
    return casos_robo.guardar(d, acao, resultado, motivo, passo_do_motivo(motivo), video,
                              pegar(ident) if ident else None, agora)


def _desfazer_reserva(ident, id_video, motivo, do_video):
    """Vídeo com problema próprio fica marcado e não volta; nos outros casos, volta para a fila."""
    if do_video:
        atualizar(ident, estado="pulado", motivo=motivo)
    else:
        apagar_registro(ident)
    with db.conexao() as con:
        assistente._criar_tabela(con)
        con.execute("DELETE FROM shopee_video_enviados WHERE id_unico = ? AND status = 'robo'", (id_video,))


MOTIVO_DA_RODADA_INTERROMPIDA = "a rodada foi interrompida no meio do preparo"
# A busca da API de afiliado que ficou sem resposta (api_shopee.BuscaNegada: o erro de sistema da
# Shopee que não passou em nenhuma tentativa, a API fora do ar) não é do vídeo: ele volta mais tarde,
# como nas outras falhas que não são do vídeo (P182 1). Sem isso, a busca negada parecia a busca que
# não achou nada, e o vídeo ficava de lado de vez (12/11, um vídeo de Ver Produtos às 10:13).
MOTIVO_DA_BUSCA_NEGADA = "a API da Shopee negou a busca do produto"


def motivo_da_busca_negada(erro):
    """O motivo da Parada pela busca negada, com o código do erro da API ou o tipo da falha."""
    return f"{MOTIVO_DA_BUSCA_NEGADA} ({erro}); o vídeo volta mais tarde"


def soltar_preparos_interrompidos(agora=None):
    """
    Rascunho que ficou em "preparando" por mais que uma rodada inteira: a rodada morreu no
    meio (o deploy reinicia o bot_mestre e mata o processo dela). O vídeo volta para a fila
    e a tentativa entra no histórico, para o checkup ver; o horário do plano que estava em
    preparo (em_preparo no plano do dia) tenta de novo. Devolve quantos soltou.
    """
    limite = _momento(agora_br(agora) - timedelta(seconds=MAXIMO_DA_RODADA))
    presos = [r for r in listar("preparando") if (r["criado_em"] or "") < limite]
    for rascunho in presos:
        # O caso leva o que a rodada morta anotou desde o começo do rascunho: o último passo
        # diz onde ela parou. Sem o celular: quem vai usá-lo agora é a rodada de agora.
        _guardar_caso(None, "rascunho", "parou", MOTIVO_DA_RODADA_INTERROMPIDA, ident=rascunho["id"], agora=agora)
        _desfazer_reserva(rascunho["id"], rascunho["id_video"], "a rodada foi interrompida", False)
        # O vídeo separado para o Claude continua separado, com o editado dele (P443 1).
        manter_o_separado(rascunho["id_video"], agora)
        registrar_tentativa("rascunho", "parou", MOTIVO_DA_RODADA_INTERROMPIDA, agora=agora, video=rascunho["id_video"])
        registro_processos.registrar(REGISTRO, "preparo interrompido", "solto", "o vídeo voltou para a fila", ok=False)
    estado = estado_do_dia(ler_config(), agora)
    if estado.get("em_preparo"):
        # O rascunho do plano morreu no meio: o horário tenta de novo, e a tentativa perdida
        # volta, porque a culpa não foi do vídeo. Decisão do Rafael: DECISOES.md, Shopee Vídeo.
        estado.update(em_preparo=False, repetir=True, tentativas=estado.get("tentativas", 0) + 1)
        db.salvar_config(CHAVE_DIA, estado)
        registro_processos.registrar(REGISTRO, "preparo interrompido", "horário do plano tenta de novo", ok=None)
    return len(presos)


def _conferir(resultado, do_video=True):
    ok, motivo = resultado
    if not ok:
        raise Parada(motivo, do_video=do_video)


# Minhas Curtidas está limpa quando a última limpeza deu certo: o descurtir das 4h acabou
# a lista, e cada rascunho desde então descurtiu o que curtiu. Qualquer curtida que ficou
# para trás suja a lista até o próximo descurtir das 4h. Escolha do Rafael (P27):
# DECISOES.md, Shopee Vídeo.
def lista_limpa():
    return bool(ler_estado().get("favoritos_limpos"))


def _conferir_curtida(resultado):
    """Confere a curtida; o curtido de outro dia que não descurtiu fica mais embaixo: a lista não está limpa."""
    _conferir(resultado)
    if resultado[1] == ps.CURTIDO_DE_ANTES:
        gravar_estado(favoritos_limpos=False)


def _codigos_da_ia():
    """Os códigos do Google (finish_reason e block_reason) da última resposta vazia, sem o STOP."""
    return sorted(ps.api_gemini.codigos_do_google(ps.api_gemini.ULTIMO_ERRO_IA))


def _motivo_da_ia(textos=None):
    """
    Por que a IA não deu o título, em códigos fixos do Google (nunca o texto dela): a resposta
    vazia traz o finish_reason (SAFETY, RECITATION, MAX_TOKENS...) ou o block_reason; a cota
    e os outros erros vêm do ULTIMO_ERRO_IA; sem erro, a IA respondeu sem o JSON (textos None)
    ou com o JSON sem o título.
    """
    erro = ps.api_gemini.ULTIMO_ERRO_IA or ""
    codigos = _codigos_da_ia()
    if codigos:
        return f"resposta vazia ({', '.join(codigos)})"
    if "VAZIO" in erro:
        return "resposta vazia"
    if re.search(r"429|RESOURCE_EXHAUSTED|quota", erro, re.I):
        return "cota da IA"
    if erro:
        return "erro da IA"
    return "resposta sem o título" if textos is not None else "resposta sem o JSON"


def _avisar_recusa(video, nomes, recusa):
    """
    O vídeo que o Google recusou, no privado na hora: o vídeo, o produto, o que o Google disse
    e o que deu o pedido em palavras leves. Sem conseguir mandar o vídeo, vai só o texto.
    Escolha do Rafael (P29): DECISOES.md, Shopee Vídeo.
    """
    legenda = assistente.texto_da_recusa(recusa, ", ".join(nomes or []))
    if not (video.get("arquivo") and os.path.exists(video["arquivo"]) and avisar_video(video["arquivo"], legenda)):
        avisar(legenda)


def _textos_da_ia(video, nomes=None):
    """
    O título e o comentário da IA. A IA às vezes volta vazia (bloqueio do Google que muda de
    uma tentativa para outra, como o RECITATION): mais uma chance depois de uma pausa, antes
    de desistir. O pedido recusado pelo conteúdo (BLOQUEIOS_DO_CONTEUDO) já é refeito pelo
    assistente com as regras em palavras leves (P28); recusado de novo, o vídeo fica de lado
    na hora, e o horário passa ao próximo. Cada falha entra no registro com o motivo em código
    fixo, para o checkup mostrar a causa.
    """
    motivo, recusa = "", None
    comeco = time.monotonic()
    ps.api_gemini.zerar_tempos_da_ia()
    # Enquanto o cupom do vídeo vale, o comentário do Gem (o que vai ao Rafael quando o robô não comenta depois do
    # post e a IA não escreve o curto, _comentar_a_mao) também fala dele, como o comentário do robô (P313 1 e P314 1).
    cupom = cupom_do_video()
    try:
        for vez in range(TENTATIVAS_DO_TITULO):
            ps.api_gemini.ULTIMO_ERRO_IA, assistente.ULTIMA_RECUSA = None, None
            textos = asyncio.run(assistente.textos_do_video(video["arquivo"], video.get("nome") or "",
                                                            **({"cupom": cupom} if cupom else {}),
                                                            **({"anuncio": nomes[0]} if len(nomes or []) == 1
                                                               and nomes[0] else {})))
            recusa = assistente.ULTIMA_RECUSA or recusa
            if textos and textos.get("violacao"):
                # A IA viu violação das diretrizes, e o título costuma vir vazio: quem chama pula o
                # vídeo e avisa o Rafael, sem gastar as tentativas do horário no mesmo vídeo (um kit
                # de calcinhas voltou assim 4 vezes seguidas na madrugada de 03/11).
                return textos
            if textos and textos["titulo"]:
                if textos.get("regras_leves"):
                    registro_processos.registrar(REGISTRO, "título da IA", "veio com as regras em palavras leves",
                                                 ok=True)
                elif vez:
                    registro_processos.registrar(REGISTRO, "título da IA", "veio na nova tentativa", ok=True)
                else:
                    # O de primeira também conta: sem ele, o checkup via só as falhas e cobrava o
                    # passo como se ele nunca desse certo.
                    registro_processos.registrar(REGISTRO, "título da IA", "veio de primeira", ok=True)
                return textos
            motivo = _motivo_da_ia(textos)
            registro_processos.registrar(REGISTRO, "título da IA", "sem título", motivo, ok=False)
            if BLOQUEIOS_DO_CONTEUDO & set(_codigos_da_ia()):
                raise Parada(f"a IA não devolveu o título ({motivo}, também com as regras em palavras leves): o "
                             "Google bloqueia o conteúdo deste vídeo", do_video=True)
            if vez + 1 < TENTATIVAS_DO_TITULO:
                pausa(ESPERA_DO_TITULO)
        raise Parada(f"a IA não devolveu o título ({motivo})")
    finally:
        _anotar_lentidao_da_ia(time.monotonic() - comeco)
        # Uma vez por vídeo, com o que deu por último (o Rafael vê a causa da recusa).
        if recusa:
            _avisar_recusa(video, nomes, recusa)


def _anotar_lentidao_da_ia(segundos):
    """
    Os textos da IA que passaram de LENTIDAO_DA_IA vão ao registro com onde o tempo foi, como
    "15 min: 2 análises, envio 70 s, processamento do Google 12 min, resposta 90 s (3 modelos),
    fora da IA 20 s; o mais lento: gemini-x, 60 s, respondeu" (só números, o nome do modelo e o
    resultado em palavras fixas).
    """
    if segundos < LENTIDAO_DA_IA:
        return
    tempos = ps.api_gemini.TEMPOS_DA_IA
    na_ia = tempos["envio"] + tempos["processamento"] + tempos["resposta"]
    lento = ps.api_gemini.MAIS_LENTO
    registro_processos.registrar(
        REGISTRO, "título da IA", "demorou",
        f"{_duracao(segundos)}: {tempos['analises']} análise{'s' if tempos['analises'] != 1 else ''}, "
        f"envio {_duracao(tempos['envio'])}, processamento do Google {_duracao(tempos['processamento'])}, "
        f"resposta {_duracao(tempos['resposta'])} ({tempos['modelos']} modelo{'s' if tempos['modelos'] != 1 else ''}), "
        f"fora da IA {_duracao(max(segundos - na_ia, 0))}"
        + (f"; o mais lento: {lento['modelo']}, {_duracao(lento['segundos'])}, {lento['resultado']}" if lento else ""))


def _duracao(segundos):
    """O tempo em segundos até 2 min e em minutos depois (ex.: 70 → "70 s", 720 → "12 min")."""
    return f"{round(segundos)} s" if segundos < 120 else f"{round(segundos / 60)} min"


# Eu → Criadores & Afiliados → Meus favoritos, como o Rafael ensinou (vídeo de 25/10/2026): a
# lista de afiliado (AN_MyLikesListPage), a mesma do Minhas Curtidas do Adicionar Produto (o
# Meus Favoritos de comprador, direto na aba Eu, é outra lista). Cada produto tem uma caixa de
# marcar; na barra de baixo ficam a caixa de marcar tudo, o "Selecionado N/50" (até 50 de cada
# vez), o Like (desde 27/11/2026, o Excluir), que tira os marcados ("Removido das Minhas Curtidas
# com sucesso!"), e o Compartilhar. O robô marca e tira de novo, até a lista acabar, em VOLTAS_DO_DESCURTIR voltas
# por rodada. Nunca toca em Compartilhar nem no Substituir Tudo do aviso do alto da lista.
CRIADORES_E_AFILIADOS = "Criadores & Afiliados"
MEUS_FAVORITOS = "Meus favoritos"
# Uma aba da área de afiliado: com ela na tela, o toque em Criadores & Afiliados pegou (sem ela,
# "Meus favoritos" acharia o Meus Favoritos de comprador da aba Eu).
ABA_DE_AFILIADO = "Conversão"
# O filtro do alto da lista: com ele na tela, Meus favoritos abriu.
FILTRO_DOS_FAVORITOS = "Melhor Oferta"
# O produto que saiu da loja fica na lista com o selo "Inválido" na foto, e o Like não o tira
# (29/10/2026, Motorola): sobrando só ele, a lista acabou. Na linha dos filtros há também um
# filtro com o mesmo nome, que não é selo de produto.
SELO_INVALIDO = "Inválido"
CAIXA_DE_MARCAR = "AN_Checkbox_CheckedIconUnCheckIcon_Img"
# O botão da barra de baixo que tira os marcados: o Like; na versão 3.85.37 do app (Motorola, 27/11/2026), o mesmo
# botão passou a se chamar Excluir. O robô aceita os dois.
BOTOES_DE_TIRAR = ("Like", "Excluir")
NUNCA_NOS_FAVORITOS = ("compartilhar", "substituir")
LIMITE_DA_SELECAO = 50
VOLTAS_DO_DESCURTIR = 10
# Sem a caixa de marcar tudo, o robô marca um por um, rolando a lista até estas vezes.
ROLAGENS_DA_SELECAO = 12
# O botão que confirma a remoção, se o app perguntar (nunca o Cancelar).
CONFIRMAR_REMOCAO = ("@buttonDefaultPositive", "Remover", "Excluir", "Confirmar", "Sim", "OK")


def selecionados(xml):
    """(marcados, máximo) do "Selecionado N/M" da barra de Meus favoritos; None sem ele na tela."""
    for el in ps.elementos(xml):
        achado = re.search(r"selecionado\D*(\d+)\s*/\s*(\d+)", el["texto"], re.I)
        if achado:
            return int(achado.group(1)), int(achado.group(2))
    return None


def _marcados(xml):
    return (selecionados(xml) or (0, 0))[0]


def caixas_de_marcar(xml):
    """
    (a caixa de marcar tudo, [as caixas dos produtos]), pelo id da caixa: a de marcar tudo é a
    da linha do "Selecionado N/M"; as outras são as dos produtos na tela.
    """
    lista = ps.elementos(xml)
    texto = next((el for el in lista if re.match(r"selecionado", el["texto"].strip(), re.I)), None)
    linha = (texto["caixa"][1] + texto["caixa"][3]) // 2 if texto else None
    barra, produtos = None, []
    for el in lista:
        if el["id"] != CAIXA_DE_MARCAR:
            continue
        if linha is not None and el["caixa"][1] <= linha <= el["caixa"][3]:
            barra = ps._centro(el)
        elif ps._centro(el) not in produtos:
            produtos.append(ps._centro(el))
    return barra, produtos


def produtos_invalidos(xml):
    """Quantos produtos da tela têm o selo Inválido (o filtro Inválido, na linha do Melhor Oferta, não conta)."""
    lista = ps.elementos(xml)
    filtro = next((el["caixa"] for el in lista if ps._normal(el["texto"]) == ps._normal(FILTRO_DOS_FAVORITOS)), None)
    return sum(1 for el in lista if ps._normal(el["texto"]) == ps._normal(SELO_INVALIDO)
               and not (filtro and filtro[1] <= ps._centro(el)[1] <= filtro[3]))


def so_invalidos(xml):
    """Todos os produtos da tela (pelo menos um) têm o selo Inválido."""
    produtos = caixas_de_marcar(xml)[1]
    return bool(produtos) and produtos_invalidos(xml) >= len(produtos)


def _so_restam_invalidos(d, xml):
    """
    Quantos produtos inválidos sobraram, quando só eles sobraram em Meus favoritos: os da tela
    são todos inválidos e, rolando uma vez, não aparece outro. 0 quando há outros produtos.
    """
    if not so_invalidos(xml):
        return 0
    quantos = produtos_invalidos(xml)
    ps.rolar(d)
    pausa(2)
    depois = tela(d)
    if caixas_de_marcar(depois)[1] and not so_invalidos(depois):
        return 0
    return max(quantos, produtos_invalidos(depois))


def _ponto_exato(xml, alvo):
    """O centro do elemento com exatamente esse texto (ou esse @id); None sem ele."""
    for el in ps.elementos(xml):
        if (alvo.startswith("@") and el["id"] == alvo[1:]) or ps._normal(el["texto"]) == ps._normal(alvo):
            return ps._centro(el)
    return None


def _seguro(xml, ponto):
    """O toque nesse ponto não cai em Compartilhar, no Substituir Tudo nem em nada proibido (comprar, carrinho)."""
    if ps.proibido_no_ponto(xml, *ponto):
        return False
    return not any(ps._dentro(ponto, el["caixa"]) and any(p in el["texto"].casefold() for p in NUNCA_NOS_FAVORITOS)
                   for el in ps.elementos(xml))


def _confirmar_remocao(d, fora_de=None):
    """
    Se o app pergunta antes de remover, toca no botão que confirma: o da pergunta, por cima da tela, que vem por último
    na leitura dela. O botão da barra que acabou de ser tocado (fora_de: o ponto dele), que pode ter o mesmo nome do da
    pergunta (o Excluir), nunca é tocado de novo: sem a pergunta, nada é tocado.
    """
    xml = tela(d)
    for alvo in CONFIRMAR_REMOCAO:
        pontos = [ps._centro(el) for el in ps.elementos(xml)
                  if ((alvo.startswith("@") and el["id"] == alvo[1:]) or ps._normal(el["texto"]) == ps._normal(alvo))
                  and not (fora_de and ps._dentro(fora_de, el["caixa"]))]
        if pontos and not ps.proibido_no_ponto(xml, *pontos[-1]):
            d.click(*pontos[-1])
            pausa(3)
            return


def pagina_dos_favoritos(d, segundos=12):
    """
    Como Meus favoritos abriu, relendo a tela por até `segundos`: "com produtos" (as caixas de
    marcar dos produtos) ou "vazia" (o filtro do alto da lista, sem nenhum produto, até o fim da
    espera). None: a página não abriu.
    """
    voltas = max(1, segundos // 3)
    for volta in range(voltas + 1):
        xml = tela(d)
        if caixas_de_marcar(xml)[1]:
            return "com produtos"
        if volta < voltas:
            pausa(3)
    return "vazia" if tem(xml, FILTRO_DOS_FAVORITOS) else None


def _marcar(d):
    """
    Marca até LIMITE_DA_SELECAO produtos: primeiro pela caixa de marcar tudo; se ela não marcar
    nenhum, um por um, rolando a lista. Cada toque é conferido pelo "Selecionado N/M": o que
    desmarcou (já estava marcado) leva outro toque. Os que já estavam marcados de antes valem.
    Devolve quantos ficaram marcados.
    """
    xml = tela(d)
    marcados = _marcados(xml)
    if marcados:
        return marcados
    barra, _ = caixas_de_marcar(xml)
    if barra and _seguro(xml, barra):
        d.click(*barra)
        pausa(2)
        xml = tela(d)
        marcados = _marcados(xml)
        if marcados:
            return marcados
    for _ in range(ROLAGENS_DA_SELECAO):
        for ponto in caixas_de_marcar(xml)[1]:
            if marcados >= LIMITE_DA_SELECAO:
                return marcados
            if not _seguro(xml, ponto):
                continue
            d.click(*ponto)
            pausa(1)
            xml = tela(d)
            if _marcados(xml) < marcados:
                d.click(*ponto)
                pausa(1)
                xml = tela(d)
            marcados = _marcados(xml)
        if marcados >= LIMITE_DA_SELECAO:
            break
        ps.rolar(d)
        pausa(2)
        xml = tela(d)
    return marcados


def _abrir_meus_favoritos(d):
    """
    Do início do app: Eu → Criadores & Afiliados → Meus favoritos. Devolve como a lista abriu
    (pagina_dos_favoritos: "com produtos" ou "vazia"); sem ela, a rodada para.
    """
    ir_ao_inicio(d)
    tocar(d, "Eu", 5)
    if not esperar_na_tela(d, CRIADORES_E_AFILIADOS, 9):
        ps.rolar(d)
        pausa(2)
        if not tem(tela(d), CRIADORES_E_AFILIADOS):
            raise Parada("não achei Criadores & Afiliados na aba Eu")
    tocar(d, CRIADORES_E_AFILIADOS, 6)
    if not esperar_na_tela(d, ABA_DE_AFILIADO, 12) or not tem(tela(d), MEUS_FAVORITOS):
        raise Parada("a área de Criadores & Afiliados não abriu com Meus favoritos")
    tocar(d, MEUS_FAVORITOS, 6)
    pagina = pagina_dos_favoritos(d)
    if pagina is None:
        raise Parada("Meus favoritos não abriu (nem produtos, nem o filtro da lista)")
    return pagina


def descurtir_tudo(d, agora=None):
    """
    A rotina das 4h: tira de Meus favoritos (a lista de afiliado, a do Minhas Curtidas) tudo o
    que está curtido (_descurtir_os_de_afiliado) e, com essa lista acabada, também o que está em
    Meus Favoritos de comprador (limpar_favoritos_de_comprador, P137 1). O que para no meio fica
    para a rodada seguinte (_limpeza_de_novo). Escolhas do Rafael (P25, P137 e o caminho que ele
    ensinou): DECISOES.md, Shopee Vídeo.
    """
    resultado, acabou = _descurtir_os_de_afiliado(d, agora)
    if not acabou:
        return resultado
    return f"{resultado}; {limpar_favoritos_de_comprador(d, agora)}"


def _descurtir_os_de_afiliado(d, agora=None):
    """
    Tira de Meus favoritos (a lista de afiliado, a do Minhas Curtidas) tudo o que está curtido:
    Eu → Criadores & Afiliados → Meus favoritos → marcar → Like, até a lista acabar. Sobrou
    depois de VOLTAS_DO_DESCURTIR voltas: a rodada seguinte, na mesma hora, continua. O produto
    inválido (que saiu da loja), que o Like não tira, fica: sobrando só ele, a lista acabou. Só
    números no registro, nunca o nome dos produtos. (o que dizer, se a lista acabou)
    """
    pagina = _abrir_meus_favoritos(d)
    fora = "" if na_hora_do_descurtir(agora) else FORA_DA_HORA
    if pagina == "vazia":
        registro_processos.registrar(REGISTRO, "descurtir tudo (4h)", "nada curtido", fora, ok=True)
        gravar_estado(favoritos_limpos=True)
        ir_ao_inicio(d)
        return "nada curtido em Meus favoritos", True
    removidos, acabou, invalidos, reaberta = 0, False, 0, False
    for _volta in range(VOLTAS_DO_DESCURTIR):
        xml = tela(d)
        if not caixas_de_marcar(xml)[1]:
            acabou = True
            break
        invalidos = _so_restam_invalidos(d, xml)
        if invalidos:
            acabou = True
            break
        marcados = _marcar(d)
        if not marcados:
            raise Parada("marquei os produtos de Meus favoritos, mas nenhum ficou marcado")
        xml = tela(d)
        ponto = next(filter(None, (_ponto_exato(xml, botao) for botao in BOTOES_DE_TIRAR)), None)
        if not ponto or not _seguro(xml, ponto):
            raise Parada("a barra de Meus favoritos não mostrou o Like nem o Excluir")
        d.click(*ponto)
        pausa(3)
        _confirmar_remocao(d, fora_de=ponto)
        pausa(2)
        xml = tela(d)
        restantes = _marcados(xml)
        if restantes >= marcados:
            # Os mesmos continuam marcados: o Like não tirou. Sendo só os inválidos, a lista
            # acabou; com outros, é uma pergunta do app que o robô não conhece, por exemplo.
            invalidos = _so_restam_invalidos(d, xml)
            if invalidos:
                acabou = True
                break
            if not reaberta:
                # A lista da tela pode estar velha: em 13/11, às 04:13, o 1º Like tirou os 2 produtos e
                # limpou a marcação, mas eles continuaram na tela, e o 2º Like, neles, não fez nada (na
                # rodada seguinte, a lista aberta de novo só tinha 1 inválido). Antes de dar por
                # parada, o robô abre a lista de novo uma vez, e ela vem como a Shopee guardou.
                reaberta = True
                if _abrir_meus_favoritos(d) == "vazia":
                    acabou = True
                    break
                continue
            raise Parada(f"toquei em Like, mas os produtos marcados continuaram em Meus favoritos "
                         f"({marcados} marcado(s); {produtos_invalidos(xml)} inválido(s) na tela)")
        # O inválido marcado junto continua marcado depois do Like: não conta como tirado.
        removidos += marcados - restantes
    else:
        xml = tela(d)
        invalidos = _so_restam_invalidos(d, xml) if caixas_de_marcar(xml)[1] else 0
        acabou = not caixas_de_marcar(xml)[1] or bool(invalidos)
    gravar_estado(descurtir_continuar=not acabou, favoritos_limpos=acabou)
    ir_ao_inicio(d)
    ficam = f"; {invalidos} inválido(s) ficam" if invalidos else ""
    ficam += "; a lista aberta de novo" if reaberta else ""
    registro_processos.registrar(REGISTRO, "descurtir tudo (4h)", "descurtido" if acabou else "continua depois",
                                 f"{removidos} produto(s){ficam}" + (f"; {fora}" if fora else ""),
                                 ok=True if acabou else None)
    if not acabou:
        return f"{removidos} produto(s) descurtido(s) em Meus favoritos; o resto fica para a próxima rodada", False
    return (f"{removidos} produto(s) descurtido(s) em Meus favoritos"
            + (f"; {invalidos} inválido(s) ficam (o Like não tira produto que saiu da loja)" if invalidos else "")), True


# Meus Favoritos de comprador (aba Eu → Meus Favoritos, a tela Visualização do Comprador): a
# lista do coração da página do produto, que o robô curte para o Adicionar Produto e descurte no
# fim do rascunho; o que não descurtiu ali ficava para sempre. A limpeza tira também esses (P137
# 1): Editar (o app guarda a edição aberta: com o "Selecionado N/50" na tela, ela já está), a
# caixa de marcar tudo da barra de baixo (até 50 de cada vez), Remover dos Favoritos e o Sim da
# pergunta, até a lista acabar; no fim, Feito. O carrinho do alto e o de cada produto (que só
# aparecem fora da edição) nunca são tocados. Mapa no Motorola em 02/11/2026 (o explorar):
# roteiro. Escolha do Rafael (P137 1): DECISOES.md, Shopee Vídeo.
FAVORITOS_DE_COMPRADOR = "Meus Favoritos"         # na aba Eu; o de afiliado fica em Criadores & Afiliados
TITULO_DE_COMPRADOR = "Visualização do Comprador"
EDITAR_FAVORITOS, FEITO_FAVORITOS = "Editar", "Feito"
REMOVER_DOS_FAVORITOS = "Remover dos Favoritos"
PROCESSO_DE_COMPRADOR = "descurtir em Meus Favoritos (comprador)"
# A página aberta sem o Editar nem a seleção, até o fim desta espera: a lista está vazia.
ESPERA_DA_EDICAO = 9


def _marcar_tudo_de_comprador(xml):
    """O centro da caixa de marcar tudo (a caixa à esquerda do "Selecionado N/M", na mesma linha); None sem ela."""
    lista = ps.elementos(xml)
    texto = next((el for el in lista if re.match(r"selecionado", el["texto"].strip(), re.I)), None)
    if not texto:
        return None
    x1, y1, _x2, y2 = texto["caixa"]
    meio = (y1 + y2) // 2
    caixas = [el["caixa"] for el in lista if el.get("clicavel") and el["caixa"][1] <= meio <= el["caixa"][3]
              and el["caixa"][2] <= x1 + 2 and el["caixa"][2] - el["caixa"][0] <= 2 * (y2 - y1) + 20]
    if not caixas:
        return None
    caixa = max(caixas, key=lambda c: c[2])
    return (caixa[0] + caixa[2]) // 2, (caixa[1] + caixa[3]) // 2


def _edicao_de_comprador(d):
    """
    A tela de Meus Favoritos de comprador na edição (com o "Selecionado N/M"): toca no Editar
    quando a edição está fechada. None quando a página não tem nem o Editar nem a seleção até o fim
    da espera (a lista vazia).
    """
    voltas = max(1, ESPERA_DA_EDICAO // 3)
    for volta in range(voltas + 1):
        xml = tela(d)
        if selecionados(xml):
            return xml
        ponto = _ponto_exato(xml, EDITAR_FAVORITOS)
        if ponto:
            if not _seguro(xml, ponto):
                raise Parada("o Editar de Meus Favoritos de comprador caiu num lugar proibido")
            d.click(*ponto)
            pausa(3)
            xml = esperar_na_tela(d, "Selecionado", ESPERA_DA_EDICAO)
            if not xml:
                raise Parada("o Editar de Meus Favoritos de comprador não abriu a seleção")
            return xml
        if volta < voltas:
            pausa(3)
    return None


def limpar_favoritos_de_comprador(d, agora=None):
    """
    Tira tudo de Meus Favoritos de comprador (o comentário acima), em VOLTAS_DO_DESCURTIR voltas,
    e devolve o que dizer. Para (Parada) quando a tela não é a esperada; a limpeza tenta de novo
    (_limpeza_de_novo). Só números no registro.
    """
    fora = "" if na_hora_do_descurtir(agora) else FORA_DA_HORA
    ir_ao_inicio(d)
    tocar(d, "Eu", 5)
    xml = tela(d)
    ponto = _ponto_exato(xml, FAVORITOS_DE_COMPRADOR)
    if not ponto:
        ps.rolar(d)
        pausa(2)
        xml = tela(d)
        ponto = _ponto_exato(xml, FAVORITOS_DE_COMPRADOR)
    if not ponto or not _seguro(xml, ponto):
        raise Parada("não achei Meus Favoritos na aba Eu")
    d.click(*ponto)
    pausa(5)
    if not esperar_na_tela(d, TITULO_DE_COMPRADOR, ESPERA_A_MAIS_NO_CAMINHO):
        raise Parada("Meus Favoritos de comprador não abriu")
    removidos, acabou = 0, False
    for _volta in range(VOLTAS_DO_DESCURTIR):
        xml = _edicao_de_comprador(d)
        if xml is None:
            acabou = True
            break
        marcados = _marcados(xml)
        if not marcados:
            ponto = _marcar_tudo_de_comprador(xml)
            if not ponto or not _seguro(xml, ponto):
                raise Parada("Meus Favoritos de comprador sem a caixa de marcar tudo")
            d.click(*ponto)
            pausa(2)
            xml = tela(d)
            marcados = _marcados(xml)
        if not marcados:
            acabou = True
            break
        ponto = _ponto_exato(xml, REMOVER_DOS_FAVORITOS)
        if not ponto or not _seguro(xml, ponto):
            raise Parada("Meus Favoritos de comprador sem o Remover dos Favoritos")
        d.click(*ponto)
        pausa(3)
        _confirmar_remocao(d)
        pausa(2)
        # Com a pergunta ainda aberta, a tela só tem ela (sem o título da página).
        depois = esperar_na_tela(d, TITULO_DE_COMPRADOR, ESPERA_DA_EDICAO)
        if not depois:
            raise Parada("depois do Remover dos Favoritos, a página de Meus Favoritos de comprador não voltou")
        if selecionados(depois) and _marcados(depois) >= marcados:
            raise Parada(f"toquei em Remover dos Favoritos, mas os {marcados} marcado(s) continuaram em Meus "
                         "Favoritos de comprador")
        removidos += marcados
    # A edição fica fechada, como estava antes da limpeza (o app a guarda aberta).
    xml = tela(d)
    ponto = _ponto_exato(xml, FEITO_FAVORITOS)
    if ponto and _seguro(xml, ponto):
        d.click(*ponto)
        pausa(2)
    ir_ao_inicio(d)
    detalhe = f"{removidos} produto(s)" + (f"; {fora}" if fora else "")
    if not acabou:
        registro_processos.registrar(REGISTRO, PROCESSO_DE_COMPRADOR, "continua depois", detalhe, ok=None)
        gravar_estado(descurtir_continuar=True)
        return f"{removidos} produto(s) tirado(s) de Meus Favoritos de comprador; o resto fica para a próxima rodada"
    registro_processos.registrar(REGISTRO, PROCESSO_DE_COMPRADOR, "removido" if removidos else "nada curtido",
                                 detalhe, ok=True)
    if not removidos:
        return "nada em Meus Favoritos de comprador"
    return f"{removidos} produto(s) tirado(s) de Meus Favoritos de comprador"


# --- O mesmo produto com mais comissão (P33) ---

PROCESSO_DA_COMISSAO = "comissão: o mesmo produto que paga mais"


def termo_da_busca(nome):
    """
    As primeiras PALAVRAS_DA_BUSCA palavras do nome, sem o "0" do selo da loja colado, sem o
    que vem entre colchetes ou parênteses e sem símbolos.
    """
    limpo = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", ps.sem_o_selo_colado(nome))
    palavras = [p for p in re.sub(r"[^\w\s-]", " ", limpo).split() if p.strip("-_")]
    return " ".join(palavras[:PALAVRAS_DA_BUSCA])


def valor_por_venda(preco, comissao):
    """O que o Rafael recebe numa venda: o preço vezes a comissão (em %, com a Comissão Extra)."""
    return preco * comissao / 100


def teto_da_faixa(precos):
    """
    O preço mais alto que ainda entra na faixa do mais barato (P284 1): o menor dos preços
    dados mais MAIS_CARO_QUE_O_MAIS_BARATO%, em centavos (o exatamente no teto ainda entra);
    0 sem nenhum preço.
    """
    precos = [preco for preco in precos if preco]
    return round(min(precos) * (1 + MAIS_CARO_QUE_O_MAIS_BARATO / 100), 2) if precos else 0


def na_faixa(precos_do_post, produtos):
    """
    Dos produtos ([{preco, ...}], o mesmo item de outras lojas, já conferidos pela IA), os que
    custam no máximo MAIS_CARO_QUE_O_MAIS_BARATO% a mais que o mais barato deles e do produto do
    post (precos_do_post), na mesma ordem (P284 1).
    """
    teto = teto_da_faixa(list(precos_do_post) + [produto.get("preco") for produto in produtos])
    return [produto for produto in produtos if produto.get("preco") and produto["preco"] <= teto]


def candidatos_da_troca(original, ofertas, fora=None):
    """
    Das ofertas das buscas, as que podem ser o produto do link (original: {nome, preco,
    comissao, item}) em outra loja: nome parecido com o dele, com link e preço, até
    MAIS_CARO_QUE_O_MAIS_BARATO% mais caras que ele (acima disso, nunca cabem na faixa, P284 1),
    com a nota e os vendidos de anuncio_bom (P309 1), sem o próprio produto do link nem o mesmo
    anúncio duas vezes: [{nome, link, comissao, preco, valor, vendas, nota, imagem, item}], do que
    paga mais por venda para o que paga menos. O preço é o "a partir de" dos dois lados, e o anúncio em
    que ele é de um acessório fica de fora (precos_vistos.preco_de_acessorio). Sem o preço
    do produto do link, nenhuma: não há com o que comparar. fora (dict), quando vem, conta os de nome
    parecido que ficaram de fora pela nota ou pelos vendidos ("sem nota ou vendidos").
    """
    fora = {} if fora is None else fora
    if not original.get("preco"):
        return []
    teto = teto_da_faixa([original["preco"]])
    vistos = {str(original.get("item") or "")} - {""}
    candidatos = []
    for oferta in ofertas:
        nome = (oferta.get("productName") or "").strip()
        link = oferta.get("productLink") or ""
        preco = assistente._numero(oferta.get("priceMin")) or assistente._numero(oferta.get("price"))
        numero = re.search(r"/product/\d+/(\d+)", link)
        item = str(oferta.get("itemId") or "") or (numero.group(1) if numero else "")
        if not nome or not link or not preco or preco > teto or (item or link) in vistos:
            continue
        if ps.parecido_entre([nome], original["nome"])[0] < PARECIDO_NA_BUSCA:
            continue
        # O menor preço de um acessório puxaria a faixa do mais barato para baixo, e o produto sairia dela.
        if precos_vistos.preco_de_acessorio(oferta):
            continue
        nota, vendas = nota_e_vendas(oferta)
        if not anuncio_bom(nota, vendas):
            fora["sem nota ou vendidos"] = fora.get("sem nota ou vendidos", 0) + 1
            continue
        vistos.add(item or link)
        comissao = api_shopee.porcento_no_video(oferta)
        candidatos.append({"nome": nome, "link": link, "comissao": comissao, "preco": preco,
                           "valor": valor_por_venda(preco, comissao), "vendas": vendas, "nota": nota,
                           "imagem": oferta.get("imageUrl") or "", "item": item})
    return sorted(candidatos, key=lambda c: (-c["valor"], -c["vendas"]))


def opcoes_na_faixa(video, original, capa):
    """
    As lojas do produto do link (original: {nome, preco, comissao, item}) que a troca pode pegar
    (P33, P57 e P284 1): as buscas da API pelo nome (ORDENS_DA_TROCA), os candidatos_da_troca, e a
    IA confere de uma vez, pela foto de cada anúncio com a capa do post, quais são o mesmo item, da
    mesma cor. Dos confirmados, ficam os que cabem na faixa do mais barato deles e do produto do
    link: os que pagam mais por venda que ele ou, com ele fora da faixa ou sem a nota e os vendidos
    (anuncio_sem_historico, P309 1), todos os da faixa que pagam alguma comissão, mesmo abaixo do
    mínimo por venda (P286 2: o da faixa é o que vende), do que paga mais para o que paga menos.
    Devolve (opções, o resultado do registro quando não há nenhuma, ou "").
    """
    termo = termo_da_busca(original["nome"])
    ofertas = []
    for ordem in ORDENS_DA_TROCA:
        ofertas.extend(asyncio.run(api_shopee.buscar_ofertas_shopee(termo, limite=OFERTAS_NA_BUSCA, sort_type=ordem)))
    fora = {}
    candidatos = candidatos_da_troca(original, ofertas, fora)
    if not candidatos:
        if fora.get("sem nota ou vendidos"):
            return [], "mantido - nenhum anúncio bom na busca"
        return [], "mantido - nenhum parecido na busca" if ofertas else "mantido - a busca não trouxe nada"
    baratos = sorted((c for c in candidatos if c["preco"] < original["preco"]),
                     key=lambda c: c["preco"])[:MAIS_BARATOS_NA_IA]
    para_a_ia = baratos + [c for c in candidatos if c not in baratos][:CANDIDATOS_DA_FAIXA - len(baratos)]
    fotos = []
    for candidato in para_a_ia:
        try:
            foto = ps.baixar_foto(candidato["imagem"])
        except Exception:
            # A foto que não baixa só tira esse anúncio da conferência da IA.
            foto = None
        if foto:
            fotos.append((candidato, foto))
    if not fotos:
        return [], "mantido - sem a foto dos anúncios"
    de_outra_cor = set()
    posicoes, _ = ps.ia_confere_iguais(video, original["nome"], [(c["nome"], f) for c, f in fotos], capa=capa,
                                       precos=[c["preco"] for c, _f in fotos], preco_do_post=original["preco"],
                                       outra_cor=de_outra_cor)
    confirmados = [fotos[i][0] for i in posicoes if i not in de_outra_cor]
    if not confirmados:
        return [], "mantido - a IA não confirmou nenhum"
    teto = teto_da_faixa([original["preco"]] + [c["preco"] for c in confirmados])
    antes = valor_por_venda(original["preco"], original["comissao"])
    if anuncio_sem_historico(original):
        # Escolha do Rafael (26/11/2026, P309 1): o do link sem a nota ou os vendidos dá lugar ao anúncio bom da faixa.
        opcoes = [c for c in confirmados if c["preco"] <= teto and c["valor"] > 0]
        porque = "mantido - nenhum anúncio bom na faixa"
    elif original["preco"] <= teto:
        opcoes = [c for c in confirmados if c["preco"] <= teto and c["valor"] > antes]
        porque = "mantido - o do link é o que paga mais na faixa"
    else:
        # Escolha do Rafael (22/11, P286 2): fora da faixa, vale a loja da faixa mesmo abaixo do mínimo por venda.
        opcoes = [c for c in confirmados if c["preco"] <= teto and c["valor"] > 0]
        porque = "mantido - os da faixa não pagam comissão"
    return sorted(opcoes, key=lambda c: (-c["valor"], -c["vendas"])), "" if opcoes else porque


def como_trocou(original, candidato):
    """O detalhe do registro da troca, só números: quanto a mais por venda ou, pela faixa (P284 1), quanto mais
    barato."""
    antes = valor_por_venda(original["preco"], original["comissao"])
    if candidato["valor"] > antes:
        return f"mais {round((candidato['valor'] / antes - 1) * 100)}% por venda" if antes else ""
    if anuncio_sem_historico(original):
        return "pela nota e os vendidos do anúncio"
    return f"pela faixa: {round((1 - candidato['preco'] / original['preco']) * 100)}% mais barato"


def trocar_pela_maior_comissao(video):
    """
    O mesmo produto do link, de outra loja, pela faixa do mais barato (P284 1): das lojas que
    cobram no máximo MAIS_CARO_QUE_O_MAIS_BARATO% a mais que a mais barata do mesmo item (o do
    link entre elas), a que paga mais por venda (o preço vezes a comissão, contando a Comissão
    Extra), como o Rafael faz pela busca por foto: a API busca pelo nome, a IA confere de uma vez
    quais anúncios são o mesmo item (opcoes_na_faixa), e o escolhido passa pela conferência com o
    vídeo pela foto do anúncio, com a mesma régua do produto do link (o mesmo item, da mesma cor).
    O primeiro confirmado vale: {nome, link, comissao, preco, valor, antes, valor_antes, vistos},
    com o link curto que o celular abre. Nenhum: None, e o robô segue com o produto do link. A
    troca é um ganho a mais: um erro nela nunca derruba o rascunho.
    Escolhas do Rafael (25/10, P33; 28/10, P58; 22/11, P284 1 e P286 2): DECISOES.md, Shopee Vídeo.
    """
    try:
        return _trocar_pela_maior_comissao(video)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A busca do produto que paga mais deu erro: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DA_COMISSAO, f"mantido - erro ({type(e).__name__})")
        return None


def _trocar_pela_maior_comissao(video):
    def anotar(resultado, detalhe="", ok=None):
        registro_processos.registrar(REGISTRO, PROCESSO_DA_COMISSAO, resultado, detalhe, ok=ok)

    produtos, _ = asyncio.run(assistente.produtos_do_link(video["link"]))
    if not produtos:
        anotar("mantido - a API não disse o produto do link")
        return None
    original = produtos[0]
    if not original["preco"]:
        anotar("mantido - a API não disse o preço do produto do link")
        return None
    # A capa do anúncio do post vai à IA como o produto do post; a do anúncio de outra loja
    # pode ser outra (P102), e o álbum do rascunho marca a diferente.
    capa = foto_do_anuncio(original.get("imagem"))
    if not capa:
        anotar("mantido - sem a foto de capa do post")
        return None
    opcoes, porque = opcoes_na_faixa(video, original, capa)
    if not opcoes:
        anotar(porque)
        return None
    for candidato in opcoes[:CANDIDATOS_NA_IA]:
        link = asyncio.run(api_shopee.converter_link_shopee(candidato["link"], api_shopee.ETIQUETA_SHOPEE_VIDEO,
                                                            avisar_falha=False))
        if not link or link == candidato["link"]:
            # Sem o link curto, o celular não abre o produto (fica no esqueleto da página).
            continue
        vistos = []
        ok, _ = ps.ia_confere_produto(dict(video, link=link), vistos, avisar=False, capa=capa)
        if ok:
            anotar("trocado", como_trocou(original, candidato), ok=True)
            return {**candidato, "link": link, "antes": original["comissao"],
                    "valor_antes": valor_por_venda(original["preco"], original["comissao"]), "vistos": vistos}
    anotar("mantido - a IA não confirmou nenhum")
    return None

# --- O produto do vídeo quando o do link é outro (P158 2) ---

# O produto do link que não é o do vídeo (a IA viu outro): a IA diz o que o vídeo mostra em
# palavras de busca, a API busca por elas (por relevância), e dos RELEVANTES_DO_ACHADO primeiros,
# do que paga mais por venda para o que paga menos, até ACHADOS_NA_IA passam pela mesma conferência
# dupla da IA com a foto do anúncio. O primeiro confirmado toma o lugar do produto do link;
# nenhum, o vídeo fica de lado como antes. Nos horários e no Preparar 1 Agora, com qualquer
# número de pontos. Escolha do Rafael (06/11, P158 2): DECISOES.md, Shopee Vídeo.
PROCESSO_DO_PRODUTO_ACHADO = "produto do vídeo: busca pela IA"
RELEVANTES_DO_ACHADO = 5
ACHADOS_NA_IA = 3


def candidatos_do_achado(ofertas, fora=""):
    """
    Os RELEVANTES_DO_ACHADO primeiros da busca (a API já os dá por relevância) com nome, link e
    preço, sem o item do link (fora: a IA já o recusou), do que paga mais por venda para o que paga
    menos: [{nome, link, comissao, preco, valor, vendas, imagem, item}].
    """
    candidatos = []
    for oferta in ofertas:
        nome = (oferta.get("productName") or "").strip()
        link = oferta.get("productLink") or ""
        preco = assistente._numero(oferta.get("priceMin")) or assistente._numero(oferta.get("price"))
        numero = re.search(r"/product/\d+/(\d+)", link)
        item = str(oferta.get("itemId") or "") or (numero.group(1) if numero else "")
        if not nome or not link or not preco or (fora and item == fora):
            continue
        comissao = api_shopee.porcento_no_video(oferta)
        candidatos.append({"nome": nome, "link": link, "comissao": comissao, "preco": preco,
                           "valor": valor_por_venda(preco, comissao),
                           "vendas": int(assistente._numero(oferta.get("sales"))),
                           "imagem": oferta.get("imageUrl") or "", "item": item})
        if len(candidatos) >= RELEVANTES_DO_ACHADO:
            break
    return sorted(candidatos, key=lambda c: (-c["valor"], -c["vendas"]))


def achar_o_produto_do_video(video):
    """
    O produto que o vídeo mostra, achado na Shopee e conferido pela IA como o produto do link é:
    {nome, link, comissao, preco, valor, vendas, imagem, item, vistos}, com o link curto que o
    celular abre; None quando não acha. Um erro aqui só deixa o vídeo de lado, como antes; a busca
    que a API da Shopee nega sobe (api_shopee.BuscaNegada), porque não é do vídeo.
    """
    try:
        return _achar_o_produto_do_video(video)
    except api_shopee.BuscaNegada:
        raise
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A busca do produto do vídeo deu erro: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_PRODUTO_ACHADO, f"não achado - erro ({type(e).__name__})")
        return None


def _achar_o_produto_do_video(video):
    def anotar(resultado, detalhe="", ok=None):
        registro_processos.registrar(REGISTRO, PROCESSO_DO_PRODUTO_ACHADO, resultado, detalhe, ok=ok)

    busca = ps.ia_diz_o_produto_do_video(video)
    if not busca:
        anotar("não achado - a IA não disse o produto")
        return None
    try:
        ofertas = asyncio.run(api_shopee.buscar_ofertas_shopee(busca, limite=OFERTAS_NA_BUSCA, sort_type=1,
                                                               negada_levanta=True))
    except api_shopee.BuscaNegada as e:
        anotar("não achado - a busca foi negada pela Shopee", str(e), ok=False)
        raise
    candidatos = candidatos_do_achado(ofertas, fora=item_do_link(video["link"]))
    if not candidatos:
        anotar("não achado - a busca não trouxe nada")
        return None
    conferidos = 0
    for candidato in candidatos:
        if conferidos >= ACHADOS_NA_IA:
            break
        link = asyncio.run(api_shopee.converter_link_shopee(candidato["link"], api_shopee.ETIQUETA_SHOPEE_VIDEO,
                                                            avisar_falha=False))
        if not link or link == candidato["link"]:
            # Sem o link curto, o celular não abre o produto (fica no esqueleto da página).
            continue
        conferidos += 1
        vistos = []
        ok, _ = ps.ia_confere_produto(dict(video, link=link), vistos, avisar=False)
        if ok:
            anotar("achado", f"{conferidos}º conferido, de {len(candidatos)} da busca", ok=True)
            return {**candidato, "link": link, "vistos": vistos}
    anotar("não achado - a IA não confirmou nenhum", f"{conferidos} conferido(s), de {len(candidatos)} da busca")
    return None


# --- O mesmo produto com mais comissão no Ver Produtos (P57) ---

PROCESSO_DA_TROCA_DO_VER_PRODUTOS = "ver produtos: o mesmo produto que paga mais"


def _valor_da_oferta(oferta):
    """O que o Rafael recebe numa venda pela oferta da API (o preço "a partir de" vezes a comissão); 0 sem ela."""
    preco = assistente._numero((oferta or {}).get("priceMin")) or assistente._numero((oferta or {}).get("price"))
    return valor_por_venda(preco, api_shopee.porcento_no_video(oferta))


def trocar_os_do_ver_produtos(d, video, nomes, fotos, vistos, curtidos, prazo, de_outra_cor=()):
    """
    Os produtos do Ver Produtos (nomes: os que a IA confirmou, na ordem) como o post os leva
    (P57): cada um da mesma cor do vídeo ganha a troca do link de produto (P33, P58 e P284 1: a
    loja que paga mais por venda na faixa do mais barato, opcoes_na_faixa, com a foto da página do
    produto do criador, fotos[nome], como o produto do post; a IA confere o escolhido com o
    vídeo), e o 1º confirmado toma o lugar dele,
    curtido pelo link (curtidos recebe (link, nome)). Depois, os da mesma cor do vídeo do que
    paga mais por venda para o que paga menos (o 1º dá a foto da edição, P39) e os de outra cor
    (de_outra_cor) no fim, do mesmo jeito; o valor vem da oferta achada pelo nome, e o produto
    sem ela fica atrás dos que têm, na ordem do criador. Devolve [{nome, link (o curto do
    trocado; "" no do criador), valor, trocado (o nome do produto do criador que saiu, ou ""),
    do_video, foto (a da página, no do criador), imagem, preco e item (os do anúncio)}], na ordem
    do post. Passado o prazo (time.monotonic), os que faltam ficam os do criador. A
    troca é um ganho a mais: um erro nela deixa o produto do criador; a Verificação, não.
    Escolhas do Rafael (28/10, P57 e P58; 05/11, P154 3; 22/11, P284 1): DECISOES.md, Shopee Vídeo.
    """
    produtos = []
    for nome in nomes:
        try:
            parecido, _exato, oferta = _oferta_parecida(nome)
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] A oferta de um produto do Ver Produtos não veio: {type(e).__name__}")
            parecido, oferta = 0, {}
        oferta = oferta if parecido >= PARECIDO_DA_FOTO else {}
        produto = {"nome": nome, "link": "", "valor": _valor_da_oferta(oferta), "trocado": "", "do_video": True,
                   "foto": fotos.get(nome), "imagem": oferta.get("imageUrl") or "", "item": str(oferta.get("itemId") or ""),
                   "preco": assistente._numero(oferta.get("priceMin")) or assistente._numero(oferta.get("price"))}
        if nome not in de_outra_cor:
            trocado = _trocar_um_do_ver_produtos(d, video, produto, oferta, fotos.get(nome), vistos, curtidos, prazo)
            if trocado:
                # O do criador continua curtido e entra no lugar do trocado que não entra em Minhas Curtidas
                # (P225 1).
                produto = dict(trocado, original=produto)
        produtos.append(produto)
    return (sorted((p for p in produtos if p["nome"] not in de_outra_cor), key=lambda p: -p["valor"])
            + sorted((p for p in produtos if p["nome"] in de_outra_cor), key=lambda p: -p["valor"]))


def _trocar_um_do_ver_produtos(d, video, produto, oferta, foto, vistos, curtidos, prazo):
    """Um produto do Ver Produtos trocado pelo mesmo item de outra loja (trocar_os_do_ver_produtos), ou None."""
    def anotar(resultado, detalhe="", ok=None):
        registro_processos.registrar(REGISTRO, PROCESSO_DA_TROCA_DO_VER_PRODUTOS, resultado, detalhe, ok=ok)

    if time.monotonic() > prazo:
        anotar("mantido - sem tempo na rodada")
        return None
    preco = assistente._numero(oferta.get("priceMin")) or assistente._numero(oferta.get("price"))
    if not oferta or not preco:
        anotar("mantido - a API não achou o produto pelo nome" if not oferta else "mantido - a API não disse o preço")
        return None
    if not foto:
        anotar("mantido - sem a foto da página do produto")
        return None
    nota, vendas = nota_e_vendas(oferta)
    original = {"nome": produto["nome"], "preco": preco, "item": produto.get("item") or "",
                "comissao": api_shopee.porcento_no_video(oferta), "nota": nota, "vendas": vendas}
    try:
        candidatos, porque = opcoes_na_faixa(video, original, foto)
        if not candidatos:
            anotar(porque)
            return None
        if time.monotonic() > prazo:
            anotar("mantido - sem tempo na rodada")
            return None
        for candidato in candidatos[:CANDIDATOS_NA_IA]:
            if time.monotonic() > prazo:
                anotar("mantido - sem tempo na rodada")
                return None
            link = asyncio.run(api_shopee.converter_link_shopee(candidato["link"], api_shopee.ETIQUETA_SHOPEE_VIDEO,
                                                                avisar_falha=False))
            if not link or link == candidato["link"]:
                # Sem o link curto, o celular não abre o produto (fica no esqueleto da página).
                continue
            deste = []
            ok, _ = ps.ia_confere_produto(dict(video, link=link), deste, avisar=False, capa=foto)
            if not ok:
                continue
            # O da outra loja é curtido pela página dele, como no link de produto: sem a curtida,
            # fica o do criador (já curtido pela lista).
            ir_ao_inicio(d)
            ps.limpar_aviso_rapido(d)
            ps.abrir_link(d, link)
            curtiu = _esperar_a_pagina_do_produto(d, a_mais=True) and ps.curtir(d, dict(video, link=link))
            pausa(3)
            if not curtiu or not curtiu[0]:
                anotar("mantido - o da outra loja não curtiu")
                return None
            if curtiu[1] == ps.CURTIDO_DE_ANTES:
                gravar_estado(favoritos_limpos=False)
            curtidos.append((link, candidato["nome"]))
            vistos.extend(deste)
            anotar("trocado", como_trocou(original, candidato), ok=True)
            return {"nome": candidato["nome"], "link": link, "valor": candidato["valor"], "trocado": produto["nome"],
                    "do_video": True, "foto": None, "imagem": candidato["imagem"], "item": candidato["item"],
                    "preco": candidato["preco"], "comissao": candidato["comissao"], "antes": original["comissao"],
                    "valor_antes": valor_por_venda(preco, original["comissao"])}
        anotar("mantido - a IA não confirmou nenhum")
    except (Verificacao, Suspensa):
        raise
    except Parada as e:
        anotar("mantido - parou", passo_do_motivo(e.motivo))
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A troca de um produto do Ver Produtos parou: {ps.mascarar(e.motivo)}")
    except Exception as e:
        anotar(f"mantido - erro ({type(e).__name__})")
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A troca de um produto do Ver Produtos deu erro: {type(e).__name__}")
    return None


# --- Os espaços livres com o mesmo item de outras lojas (P59) ---
# A busca pela foto do app, como o Rafael ensinou em vídeo (28/10/2026; o caminho está no
# roteiro): Eu → Criadores & Afiliados → a câmera da barra de busca → a foto do anúncio na
# galeria → os resultados, na ordem Vendas Populares. O robô lê os primeiros
# RESULTADOS_DA_FOTO cartões, acha cada um na API de afiliado pelo nome e pelo preço (o link,
# a foto e a comissão), fica com os até MAIS_CARO_QUE_O_MAIS_BARATO% mais caros que o produto
# do link, do que paga mais por venda para o que paga menos, e a IA confere com o vídeo, de uma
# vez, quais são o mesmo item. Dos confirmados, só os da faixa do mais barato deles e do produto
# do post (P284 1), até ESPACOS_DO_VIDEO no total com o do vídeo, entram no rascunho como ele:
# curtidos, anexados e descurtidos no fim. 6 é o ideal, não obrigatório.
# Escolhas do Rafael (28/10, P59, P67 e P68; 22/11, P284 1): DECISOES.md, Shopee Vídeo.
PROCESSO_DOS_ESPACOS = "espaços livres: o mesmo item de outras lojas"
# Em que minuto do rascunho a busca começou e quanto levou cada parte, com o mesmo resultado
# da linha da contagem: a régua de MINUTOS_PARA_OS_ESPACOS.
PROCESSO_DO_TEMPO_DOS_ESPACOS = "espaços livres: tempo de cada parte"
# Quantos anúncios a IA deixou de fora por serem outro produto (a outra foto de capa não tira,
# P102). Pedido do Rafael (30/10): o que dificulta achar a causa vira registro.
PROCESSO_DAS_RECUSAS_DA_IA = "espaços livres: por que a IA deixou de fora"
# Por que o cartão não foi achado pelo nome na API, numa linha à parte: a busca sem nenhuma
# oferta, uma oferta de nome parecido (o anúncio com o nome um pouco diferente do cartão) ou só
# ofertas de outros produtos (a busca não trouxe o anúncio). Só números, para o checkup achar
# qual conserto a busca pede.
PROCESSO_DA_BUSCA_NA_API = "espaços livres: por que a API não achou o cartão"
PARECIDO_NA_API = 60
ESPACOS_DO_VIDEO = 6
RESULTADOS_DA_FOTO = 20
ROLAGENS_DA_FOTO = 8
CANDIDATOS_DOS_ESPACOS = 8
# O preço do cartão e o da API podem diferir uns centavos (arredondamento, cupom do app).
DIFERENCA_DE_PRECO = 5
# O cartão com esta parte (%) das palavras do nome do produto do post tem o nome parecido: a
# contagem diz no registro se a busca partiu da foto certa.
NOME_PARECIDO_NA_BUSCA = 25
# Passado isto desde o começo do rascunho, os espaços livres ficam de fora: o resto do
# preparo (título, edição, anexar e conferir) tem de caber na rodada (MAXIMO_DA_RODADA).
# Depois de MINUTOS_PARA_ANEXAR_OS_A_MAIS, o produto a mais que falta anexar também fica de
# fora (os que pagam menos, que são os últimos a anexar).
MINUTOS_PARA_OS_ESPACOS = 10
MINUTOS_PARA_ANEXAR_OS_A_MAIS = 20
CAMERA_DA_BUSCA = "@AN_ImageSearchIconEntry_IcCameraOutline_Img"
FECHAR_OS_RESULTADOS = "@AN_component_IcCloseShape_Img"
ORDEM_DA_BUSCA = "Vendas Populares"


def foto_do_anuncio(endereco):
    """A foto de um anúncio (bytes) pelo endereço que a API de afiliado deu; None quando não baixa."""
    try:
        return ps.baixar_foto(endereco)
    except Exception:
        return None


def item_do_link(link):
    """O número do item (itemId) do produto do link; "" quando o link não leva a um produto."""
    return ps.item_do_link(link)


def oferta_do_cartao(cartao, perdas=None):
    """
    A oferta da API do cartão da busca pela foto: a busca pelo nome, por relevância, e vale a
    de mesmo nome (igual ou cortado) e mesmo preço (até DIFERENCA_DE_PRECO% de diferença). Lojas
    diferentes costumam copiar o mesmo título; entre as de mesmo nome e preço, fica a de taxa
    de comissão e preço mais perto dos do cartão (no empate, a mais relevante), que é o anúncio
    do cartão, e não o primeiro com aquele título, que pode ser o do próprio post. {} quando
    não acha: sem a oferta não há o link para curtir e para o canal, nem a foto da IA.
    perdas (dict), quando vem, conta por que não achou: "nome" (nenhuma oferta da busca com o
    mesmo nome) ou "preço" (a de mesmo nome tem outro preço), só números para o checkup.
    """
    ofertas = asyncio.run(api_shopee.buscar_ofertas_shopee(termo_da_busca(cartao["nome"]), limite=OFERTAS_NA_BUSCA,
                                                           sort_type=1))
    mesmo_nome = False
    iguais = []
    for ordem, oferta in enumerate(ofertas):
        if not ps.nome_na_pagina(oferta.get("productName") or "", cartao["nome"]):
            continue
        mesmo_nome = True
        preco = assistente._numero(oferta.get("priceMin")) or assistente._numero(oferta.get("price"))
        if preco and abs(preco - cartao["preco"]) <= cartao["preco"] * DIFERENCA_DE_PRECO / 100:
            taxa = assistente._numero(oferta.get("commissionRate")) * 100
            # Arredondado: 0.12 * 100 dá 12.000000000000002, e o empate tem de ser empate.
            longe_da_taxa = round(abs(taxa - cartao["comissao"]), 2) if cartao.get("comissao") else 0
            iguais.append((longe_da_taxa, round(abs(preco - cartao["preco"]), 2), ordem, oferta))
    if iguais:
        return min(iguais, key=lambda igual: igual[:3])[3]
    if perdas is not None:
        for motivo in ("preço",) if mesmo_nome else ("nome", _porque_sem_o_nome(ofertas, cartao["nome"])):
            perdas[motivo] = perdas.get(motivo, 0) + 1
    return {}


def _porque_sem_o_nome(ofertas, nome):
    """Por que nenhuma oferta da busca teve o nome do cartão (PROCESSO_DA_BUSCA_NA_API)."""
    if not ofertas:
        return "busca vazia"
    parecido = ps.mais_parecido([oferta.get("productName") or "" for oferta in ofertas], nome)[0]
    return "nome parecido" if parecido >= PARECIDO_NA_API else "outros produtos"


def nome_parecido(nome_do_cartao, nome_do_post):
    """O nome do cartão tem NOME_PARECIDO_NA_BUSCA% das palavras (de 3 letras ou mais) do nome do post?"""
    alvo = {palavra for palavra in ps._nome_normal(nome_do_post).split() if len(palavra) >= 3}
    palavras = set(ps._nome_normal(nome_do_cartao).split())
    return bool(alvo) and len(alvo & palavras) * 100 >= NOME_PARECIDO_NA_BUSCA * len(alvo)


def candidatos_da_foto(original, item_do_rascunho, achados, fora=None):
    """
    Dos cartões da busca pela foto já achados na API ([(cartão, oferta)], na ordem de Vendas
    Populares), os que podem ir nos espaços livres, do que paga mais por venda para o que paga
    menos (no empate, o mais vendido): até MAIS_CARO_QUE_O_MAIS_BARATO% mais caros que o produto do
    link (acima disso, nunca cabem na faixa do mais barato, P284 1), nunca o produto que já está no
    rascunho nem o mesmo item duas vezes, e só com a nota e os vendidos de anuncio_bom (P309 1).
    [{nome, endereco, imagem, preco, comissao, valor, vendas, nota, item}]. Sem o preço do produto do
    link, nenhum. fora (dict), quando vem, conta por que cada achado ficou de fora, só números para o
    checkup: "sem o preço do post", "sem dados" (a API não deu o item, o link ou o preço),
    "o do rascunho", "repetido" (o mesmo anúncio de outro cartão), "sem nota ou vendidos" e "mais
    caro", com "o mais perto": quantos % acima do preço do post está o mais barato deles.
    """
    fora = {} if fora is None else fora

    def contar(motivo):
        fora[motivo] = fora.get(motivo, 0) + 1

    if not original.get("preco"):
        contar("sem o preço do post")
        return []
    teto = teto_da_faixa([original["preco"]])
    vistos = set()
    candidatos = []
    for ordem, (_cartao, oferta) in enumerate(achados):
        item = str(oferta.get("itemId") or "")
        endereco = oferta.get("productLink") or ""
        preco = assistente._numero(oferta.get("priceMin")) or assistente._numero(oferta.get("price"))
        comissao = api_shopee.porcento_no_video(oferta)
        if not item or not endereco or not preco:
            contar("sem dados")
            continue
        if item_do_rascunho and item == str(item_do_rascunho):
            contar("o do rascunho")
            continue
        if item in vistos:
            contar("repetido")
            continue
        nota, vendas = nota_e_vendas(oferta)
        if not anuncio_bom(nota, vendas):
            contar("sem nota ou vendidos")
            continue
        if preco > teto:
            contar("mais caro")
            # Para cima: o que passou do teto nunca aparece como os 25% dele.
            acima = math.ceil(round((preco / original["preco"] - 1) * 100, 6))
            fora["o mais perto"] = min(fora.get("o mais perto", acima), acima)
            continue
        vistos.add(item)
        candidatos.append({"nome": (oferta.get("productName") or "").strip(), "endereco": endereco,
                           "imagem": oferta.get("imageUrl") or "", "preco": preco, "comissao": comissao,
                           "valor": valor_por_venda(preco, comissao), "vendas": vendas, "nota": nota, "item": item,
                           "ordem": ordem})
    return sorted(candidatos, key=lambda c: (-c["valor"], c["ordem"]))


def buscar_pela_foto(d, foto):
    """
    Os primeiros RESULTADOS_DA_FOTO cartões da busca pela foto do app, na ordem Vendas
    Populares (P68): (cartões, motivo); sem cartão, o motivo em texto fixo. A foto do anúncio
    entra na galeria como a mais nova e sai no fim, deu certo ou não. Nunca toca no botão de
    tirar foto (a câmera do Motorola).
    """
    arquivo = ps.por_foto_na_galeria(d, foto)
    if not arquivo:
        return [], "a foto do anúncio não apareceu na galeria"
    try:
        return _buscar_pela_foto(d)
    finally:
        ps.tirar_foto_da_galeria(d, arquivo)


def _buscar_pela_foto(d):
    ir_ao_inicio(d)
    tocar(d, "Eu", 5)
    if not esperar_na_tela(d, CRIADORES_E_AFILIADOS, 9):
        ps.rolar(d)
        pausa(2)
        if not tem(tela(d), CRIADORES_E_AFILIADOS):
            raise Parada("a busca pela foto não achou Criadores & Afiliados na aba Eu")
    tocar(d, CRIADORES_E_AFILIADOS, 6)
    if not esperar_na_tela(d, CAMERA_DA_BUSCA, 12):
        raise Parada("a área de Criadores & Afiliados não abriu com a câmera da busca")
    tocar(d, CAMERA_DA_BUSCA, 5)
    xml = esperar_na_tela(d, ps.PESQUISAR_NA_GALERIA, 9)
    ponto = ps.primeira_foto_da_galeria(xml) if xml else None
    if not ponto:
        raise Parada("a câmera da busca não mostrou a foto da galeria")
    d.click(*ponto)
    pausa(8)
    xml = esperar_na_tela(d, FECHAR_OS_RESULTADOS, 15)
    if not xml:
        raise Parada("os resultados da busca pela foto não abriram")
    cartoes = []
    if ps.sem_resultados_da_busca(xml):
        motivo = "a busca pela foto não achou o produto"
    else:
        tocar(d, ORDEM_DA_BUSCA, 8)
        vistos = set()
        for rolagem in range(ROLAGENS_DA_FOTO + 1):
            xml = tela(d)
            novos = [c for c in ps.cartoes_da_busca(xml) if (c["nome"], c["preco"], c["comissao"]) not in vistos]
            vistos.update((c["nome"], c["preco"], c["comissao"]) for c in novos)
            cartoes.extend(novos)
            if len(cartoes) >= RESULTADOS_DA_FOTO or ps.fim_dos_resultados(xml) or (rolagem and not novos):
                break
            ps.rolar(d)
            pausa(3)
        motivo = "" if cartoes else "a busca pela foto não mostrou nenhum cartão inteiro"
    # O X dos resultados volta à câmera; o voltar sai dela e da área de afiliado.
    tocar(d, FECHAR_OS_RESULTADOS, 3)
    ir_ao_inicio(d)
    return cartoes[:RESULTADOS_DA_FOTO], motivo


def _minutos(segundos):
    """Os segundos em minutos com uma casa, no jeito brasileiro (2,5), para o registro."""
    return f"{segundos / 60:.1f}".replace(".", ",")


def fora_do_preco_em_texto(fora):
    """
    Por que os achados na API ficaram de fora do preço (candidatos_da_foto), em texto curto, só números: o registro
    dos espaços livres e o dos links a mais do modo assistente.
    """
    partes = [f"mais caros {fora['mais caro']}, o mais perto +{fora['o mais perto']}%"] if fora.get("mais caro") else []
    partes += [f"{rotulo} {fora[chave]}" for chave, rotulo in
               (("o do rascunho", "o do rascunho"), ("repetido", "repetidos"), ("sem dados", "sem dados"),
                ("sem nota ou vendidos", "sem nota ou vendidos"))
               if fora.get(chave)]
    if fora.get("sem o preço do post"):
        partes.append("sem o preço do post")
    return f" ({'; '.join(partes)})" if partes else ""


def sem_os_a_mais():
    """
    Por que o rascunho de agora vai sem os produtos a mais (P59), em (resultado, detalhe) para o
    registro dos espaços livres: desligados no painel ou só o produto do vídeo pelos pontos.
    None quando eles vão.
    """
    if not ler_config().get("robo_produtos_a_mais", True):
        return "nenhum - desligados", ""
    # Com 4 pontos de penalidade ou mais, só o produto do vídeo vai ao post (P145).
    pontos = apelacoes.pontos_de_agora(ler_estado())
    if pontos >= apelacoes.PONTOS_SO_O_PRODUTO_DO_VIDEO:
        return "nenhum - só o produto do vídeo pelos pontos", f"{pontos} ponto(s) de penalidade"
    return None


def espacos_livres(d, video, principal, original, vistos, prazo, inicio=None, recusados=None,
                   espacos=ESPACOS_DO_VIDEO - 1):
    """
    Os produtos a mais do rascunho (P59; no Ver Produtos, nos espaços que sobram, P66): até
    espacos do mesmo item, de outras lojas, conferidos pela IA com o vídeo, do que paga mais por
    venda para o que paga menos: [{nome, link, endereco, preco, comissao, valor, item}], com o
    link curto que o celular abre. Nenhum quando passou o prazo (time.monotonic), a busca não
    acha ou a IA não confirma. Um erro aqui nunca derruba o rascunho; a Verificação, sim.
    inicio (time.monotonic do começo do rascunho), quando vem, põe no registro em que minuto
    do rascunho a busca começou e quanto levou cada parte: a régua dos prazos, só números.
    """
    def anotar(resultado, detalhe="", ok=None):
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_ESPACOS, resultado, detalhe, ok=ok)
        # O tempo vai numa linha à parte, com o mesmo resultado: a contagem já enche o detalhe.
        if inicio is not None:
            registro_processos.registrar(REGISTRO, PROCESSO_DO_TEMPO_DOS_ESPACOS, resultado, tempos())

    marcas = [("começo", time.monotonic())]

    def marcar(parte):
        marcas.append((parte, time.monotonic()))

    def tempos():
        if inicio is None:
            return ""
        partes = [f"{parte} {_minutos(fim - comeco)} min" for (_, comeco), (parte, fim) in zip(marcas, marcas[1:])]
        return f"aos {_minutos(marcas[0][1] - inicio)} min do rascunho" + (": " + ", ".join(partes) if partes else "")

    motivo = sem_os_a_mais()
    if motivo:
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_ESPACOS, *motivo)
        return []
    if time.monotonic() > prazo:
        anotar("nenhum - sem tempo na rodada")
        return []
    # A capa do anúncio do post: a busca pela foto parte dela, e ela vai à IA como o produto do
    # post. A foto do produto a mais pode ser outra (P102); o álbum do rascunho marca a diferente.
    capa = foto_do_anuncio(original.get("imagem"))
    if not capa:
        anotar("nenhum - sem a foto de capa do post")
        return []
    try:
        cartoes, motivo = buscar_pela_foto(d, capa)
        marcar("busca")
        if not cartoes:
            anotar(f"nenhum - {motivo}")
            return []
        achados, perdas = [], {}
        for cartao in cartoes:
            oferta = oferta_do_cartao(cartao, perdas)
            if oferta:
                achados.append((cartao, oferta))
        if perdas.get("nome"):
            registro_processos.registrar(REGISTRO, PROCESSO_DA_BUSCA_NA_API, "sem o nome",
                                         f"{perdas['nome']} cartão(ões): busca vazia {perdas.get('busca vazia', 0)}, "
                                         f"nome parecido {perdas.get('nome parecido', 0)}, "
                                         f"outros produtos {perdas.get('outros produtos', 0)}")
        fora_do_preco = {}
        candidatos = candidatos_da_foto(original, principal.get("item") or item_do_link(video["link"]), achados,
                                        fora_do_preco)[:CANDIDATOS_DOS_ESPACOS]
        # Quantos cartões têm o nome parecido com o do produto do post (a busca que partiu de
        # outra foto não traz nenhum), por que os outros não foram achados na API (o nome ou
        # o preço), em quantos anúncios diferentes caíram os achados e por que eles ficaram de
        # fora do preço. Só números.
        parecidos = sum(1 for cartao in cartoes if nome_parecido(cartao["nome"], principal["nome"]))
        fora = f" (sem o nome {perdas.get('nome', 0)}, outro preço {perdas.get('preço', 0)})" if perdas else ""
        diferentes = len({str(oferta.get("itemId") or "") for _cartao, oferta in achados} - {""})
        contagem = (f"{len(cartoes)} na busca ({parecidos} com o nome parecido), {len(achados)} na API{fora}, "
                    f"{diferentes} anúncio(s) diferente(s), {len(candidatos)} no preço"
                    f"{fora_do_preco_em_texto(fora_do_preco)}")
        fotos = []
        for candidato in candidatos:
            try:
                foto_do_candidato = ps.baixar_foto(candidato["imagem"])
            except Exception:
                # A foto que não baixa só tira esse anúncio da conferência da IA.
                foto_do_candidato = None
            if foto_do_candidato:
                fotos.append((candidato, foto_do_candidato))
        marcar("API")
        if not fotos:
            anotar("nenhum - nenhum do mesmo preço na API", contagem)
            return []
        if time.monotonic() > prazo:
            anotar("nenhum - sem tempo na rodada", contagem)
            return []
        recusas, de_outra_cor = {}, set()
        # O preço vai junto ao nome de cada foto: a imitação com a foto da marca costuma custar
        # muito menos que o produto do post (ps.IMITACAO).
        posicoes, motivo_da_ia = ps.ia_confere_iguais(video, principal["nome"],
                                                      [(c["nome"], f) for c, f in fotos], capa=capa, recusas=recusas,
                                                      precos=[c.get("preco") for c, _f in fotos],
                                                      preco_do_post=original.get("preco"), outra_cor=de_outra_cor)
        marcar("IA")
        # A foto de cada um vai junto: o álbum das capas do rascunho (P75) e, no de outra cor (o
        # mesmo modelo em outra cor ou estampa), a miniatura que troca, sem a qual ele não vai.
        confirmados = [dict(fotos[i][0], foto=fotos[i][1], outra_cor=i in de_outra_cor)
                       for i in posicoes if OUTRA_COR_NOS_PRODUTOS or i not in de_outra_cor]
        # Só os da faixa do mais barato deles e do produto do post (P284 1); o registro conta os de fora.
        da_faixa = na_faixa([original.get("preco"), principal.get("preco")], confirmados)
        fora_da_faixa = len(confirmados) - len(da_faixa)
        confirmados = da_faixa[:espacos]
        # O mesmo modelo em outra cor fica de fora (P142 1), e o registro conta quantos.
        fora_pela_cor = 0 if OUTRA_COR_NOS_PRODUTOS else sum(1 for i in posicoes if i in de_outra_cor)
        if fora_pela_cor:
            registro_processos.registrar(REGISTRO, PROCESSO_DA_OUTRA_COR, "de fora",
                                         f"{fora_pela_cor} - {MOTIVO_DA_OUTRA_COR_DESLIGADA}")
        # Os que a IA conferiu e recusou (só quando ela respondeu): o álbum dos recusados, para o
        # Rafael conferir se ela está acertando. Pedido dele (01/11): DECISOES.md, Shopee Vídeo.
        if recusados is not None and "outro produto" in recusas:
            recusados.extend(foto for i, (_candidato, foto) in enumerate(fotos) if i not in set(posicoes))
        if motivo_da_ia:
            vistos.append(f"Produtos a mais ({len(confirmados)} de {len(fotos)}): {motivo_da_ia}")
        mais = []
        for candidato in confirmados:
            link = asyncio.run(api_shopee.converter_link_shopee(candidato["endereco"], api_shopee.ETIQUETA_SHOPEE_VIDEO,
                                                                avisar_falha=False))
            # Sem o link curto, o celular não abre o produto (fica no esqueleto da página).
            if link and link != candidato["endereco"]:
                mais.append({**candidato, "link": link})
        contagem += f", {len(fotos)} na IA, {len(posicoes)} confirmados" + (
            f", {fora_da_faixa} fora da faixa do mais barato" if fora_da_faixa else "")
        if recusas and len(posicoes) < len(fotos):
            # Quantos a IA deixou de fora, numa linha à parte (a contagem já enche o detalhe).
            registro_processos.registrar(REGISTRO, PROCESSO_DAS_RECUSAS_DA_IA, "de fora pela IA",
                                         f"outro produto {recusas.get('outro produto', 0)} (de {len(fotos)} na IA)")
        if mais:
            variacoes = sum(1 for produto in mais if produto.get("outra_cor"))
            anotar("achados", f"{len(mais)} a mais" + (f" ({variacoes} de outra cor)" if variacoes else "")
                   + f"; {contagem}", ok=True)
        else:
            anotar("nenhum - a IA não confirmou nenhum" if not posicoes
                   else "nenhum - fora da faixa do mais barato" if fora_da_faixa and not confirmados
                   else "nenhum - sem o link curto", contagem)
        return mais
    except (Verificacao, Suspensa):
        raise
    except Parada as e:
        anotar("parou", passo_do_motivo(e.motivo), ok=False)
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A busca pela foto parou: {ps.mascarar(e.motivo)}")
        return []
    except Exception as e:
        anotar("erro", type(e).__name__, ok=False)
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A busca dos produtos a mais deu erro: {type(e).__name__}")
        return []


def espacos_do_ver_produtos(d, video, produtos, vistos, prazo, inicio, recusados, curtidos, variacoes):
    """
    Os produtos do Ver Produtos (os do criador, também os do Ver Mais, e os trocados, na ordem do
    post) com os espaços que sobram, até ESPACOS_DO_VIDEO, cheios com o mesmo item de outras lojas
    do 1º da mesma cor do vídeo (P59): a mesma busca pela foto dos vídeos de link de produto
    (espacos_livres, com as mesmas travas: o painel, os pontos e o prazo), partindo da foto e do
    preço do anúncio dele. Os achados são curtidos pelo link (o que não curte fica de fora) e
    entram na ordem do post, do que paga mais por venda para o que paga menos, com os de outra cor
    no fim; o de outra cor vai para variacoes, com a foto que entra na miniatura. Devolve os
    produtos na ordem do post. Escolhas do Rafael (28/10, P59 e P66; 05/11, P154 3): DECISOES.md,
    Shopee Vídeo.
    """
    de_outra_cor = {nome for nome, _foto in variacoes}
    base = next((p for p in produtos if p["nome"] not in de_outra_cor), None)
    sobram = ESPACOS_DO_VIDEO - len(produtos)
    if not base or sobram <= 0:
        return produtos
    base["base"] = True
    mais = espacos_livres(d, video, {"nome": base["nome"], "item": base.get("item") or ""},
                          {"imagem": base.get("imagem"), "preco": base.get("preco")}, vistos, prazo, inicio,
                          recusados, espacos=sobram)
    if not mais:
        return produtos
    feitos = _curtir_os_produtos(d, video, sorted(mais, key=lambda p: -p["valor"]), curtidos)
    variacoes.extend((p["nome"], p.get("foto")) for p in feitos if p.get("outra_cor"))
    outra_cor = de_outra_cor | {p["nome"] for p in feitos if p.get("outra_cor")}
    todos = produtos + feitos
    return (sorted((p for p in todos if p["nome"] not in outra_cor), key=lambda p: -p["valor"])
            + sorted((p for p in todos if p["nome"] in outra_cor), key=lambda p: -p["valor"]))


def ordem_do_post(principal, mais):
    """
    Os produtos do rascunho de link de produto na ordem do post: os da mesma cor do vídeo (o
    do link e os a mais iguais), do que paga mais por venda para o que paga menos (P59), e
    depois os de outra cor, do mesmo jeito. O 1º dá a foto do começo e da miniatura, que tem de
    ser a da cor do vídeo; o de outra cor só vai com a foto dele na miniatura que troca, como
    no Ver Produtos. Pedidos do Rafael (01/11 e 02/11): DECISOES.md, Shopee Vídeo.
    """
    mesma_cor = [principal] + [produto for produto in mais if not produto.get("outra_cor")]
    outra_cor = [produto for produto in mais if produto.get("outra_cor")]
    return (sorted(mesma_cor, key=lambda produto: -produto["valor"])
            + sorted(outra_cor, key=lambda produto: -produto["valor"]))


def _curtir_os_produtos(d, video, produtos, curtidos):
    """
    Curte cada produto do rascunho de link de produto pela página dele, de trás para a frente
    na ordem do post (ordem_do_post): o curtido por último fica no alto de Minhas Curtidas, e o
    anexar pega do alto para baixo, na ordem do post (P59). O produto do vídeo que não curte
    para o rascunho, como sempre; o produto a mais que não curte (loja de férias, coração que
    não pega) só fica de fora. Devolve os curtidos, na ordem do post; curtidos recebe (link,
    nome) de cada um, para o descurtir do fim.
    """
    feitos = []
    for produto in reversed(produtos):
        a_mais = not produto.get("do_video")
        este = dict(video, link=produto["link"])
        ir_ao_inicio(d)
        ps.limpar_aviso_rapido(d)
        ps.abrir_link(d, produto["link"])
        if not _esperar_a_pagina_do_produto(d, a_mais=a_mais):
            continue
        resultado = ps.curtir(d, este)
        if a_mais and not resultado[0]:
            registro_processos.registrar(REGISTRO, PROCESSO_DOS_ESPACOS, "produto a mais de fora", "não curtiu",
                                         ok=None)
            continue
        _conferir_curtida(resultado)
        curtidos.append((produto["link"], produto["nome"]))
        feitos.append(produto)
        pausa(3)
    return feitos[::-1]


def produto_do_criador(nome, link, original, item=None):
    """
    O produto do link do post (o do criador) como o rascunho o leva, de reserva do trocado pelo da loja que paga
    mais (P225 1): {nome, link, do_video, preco, comissao, valor, item}; original: o que a API disse dele (preco e
    comissao); item: o número dele já conhecido (sem ele, pelo link).
    """
    preco, comissao = (original or {}).get("preco") or 0, (original or {}).get("comissao") or 0
    return {"nome": nome, "link": link, "do_video": True, "preco": preco, "comissao": comissao,
            "valor": valor_por_venda(preco, comissao), "item": item or item_do_link(link)}


def curtir_de_reserva(d, video, produto, curtidos):
    """
    Curte pela página dele o produto do criador de reserva do trocado pela loja que paga mais (P225 1), antes dos
    produtos do post: ele fica abaixo deles em Minhas Curtidas. True quando curtiu (curtidos recebe (link, nome),
    para o descurtir do fim); a curtida que não pega só deixa o rascunho sem a reserva, e o registro diz por quê.
    """
    ir_ao_inicio(d)
    ps.limpar_aviso_rapido(d)
    ps.abrir_link(d, produto["link"])
    curtiu = _esperar_a_pagina_do_produto(d, a_mais=True) and ps.curtir(d, dict(video, link=produto["link"]))
    pausa(3)
    if not curtiu or not curtiu[0]:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_COMISSAO, "sem o do criador de reserva",
                                     "loja de férias ou esgotado" if curtiu is False else "não curtiu", ok=None)
        return False
    if curtiu[1] == ps.CURTIDO_DE_ANTES:
        gravar_estado(favoritos_limpos=False)
    curtidos.append((produto["link"], produto["nome"]))
    registro_processos.registrar(REGISTRO, PROCESSO_DA_COMISSAO, "o do criador curtido de reserva", ok=None)
    return True


CAMINHO_DOS_PRODUTOS_A_MAIS = "Shopee Vídeo 🎬 → Robô Automático 🤖 → Produtos a Mais 🛍️"


def parar_os_produtos_a_mais(punicao, rascunho=None):
    """
    Punição nova por produto que não é o do vídeo: os produtos a mais (P59) param sozinhos,
    até o Rafael ligar de novo no painel, e o aviso no privado diz se o vídeo punido tinha
    produtos a mais. Os rascunhos seguem só com o produto do link.
    Escolha do Rafael (29/10, P73): DECISOES.md, Shopee Vídeo.
    """
    if not ler_config().get("robo_produtos_a_mais", True):
        return
    parados = f"punição de {punicao['tipo']} ({punicao['data']})"
    db.atualizar_config(CHAVE_CONFIG, lambda dados: dados.update(robo_produtos_a_mais=False,
                                                                 robo_produtos_a_mais_parados=parados,
                                                                 robo_produtos_a_mais_parados_em=_momento()))
    a_mais = sum(1 for item in (rascunho or {}).get("itens") or [] if item.get("a_mais"))
    if not rascunho:
        contexto = "Não achei o rascunho do robô desse vídeo."
    elif a_mais:
        contexto = f"O vídeo punido tinha {a_mais} produto(s) a mais."
    else:
        contexto = "O vídeo punido não tinha produtos a mais."
    registro_processos.registrar(REGISTRO, PROCESSO_DOS_ESPACOS, "desligados - punição de produto",
                                 "com produtos a mais" if a_mais else ("sem produtos a mais" if rascunho
                                                                        else "vídeo sem rascunho do robô"),
                                 ok=None)
    avisar(f"⚠️ Robô da Shopee Vídeo: a Shopee deu uma punição de {punicao['tipo']} ({punicao['data']}). Como "
           "você escolheu, desliguei os produtos a mais (o mesmo item de outras lojas): os próximos rascunhos vão "
           f"só com o produto do link. {contexto}\n\nPara ligar de novo: {CAMINHO_DOS_PRODUTOS_A_MAIS}.")


def religar_a_pausa_sem_hora():
    """
    Migração única (P153 3): a pausa dos produtos a mais por punição de produto que não guarda
    quando parou (robo_produtos_a_mais_parados_em, que toda pausa guarda) sai, e eles voltam como
    estavam, até 6 por vídeo: o Rafael escolheu que voltem quando os pontos deixarem. Até lá, com
    apelacoes.PONTOS_SO_O_PRODUTO_DO_VIDEO pontos ou mais, a escada já deixa só o produto do vídeo
    (espacos_livres, P145). A pausa de uma punição nova fica até ele ligar de novo no painel (P73).
    Devolve True quando religou. Escolha do Rafael (05/11, P153 3): DECISOES.md, Shopee Vídeo.
    """
    config = ler_config()
    if (config.get("robo_produtos_a_mais", True) or not config.get("robo_produtos_a_mais_parados")
            or config.get("robo_produtos_a_mais_parados_em")):
        return False

    def religar(dados):
        if dados.get("robo_produtos_a_mais_parados_em") or not dados.get("robo_produtos_a_mais_parados"):
            return False
        dados.update(robo_produtos_a_mais=True, robo_produtos_a_mais_parados=None)
        return True

    religados = bool(db.atualizar_config(CHAVE_CONFIG, religar))
    if religados:
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_ESPACOS, "religados - voltam quando os pontos deixarem",
                                     "escolha da P153", ok=True)
    return religados


def _mais_produtos(produtos):
    """Os produtos a mais como o rascunho os guarda: [{nome, link, endereco}] (endereço vazio no do vídeo)."""
    return [{"nome": p["nome"], "link": p["link"], "endereco": p.get("endereco") or ""} for p in produtos]


def _itens(produtos):
    """
    O número (itemId) de cada produto do post, na ordem, e se é um produto a mais: com ele, a
    medição da P73 acha nas vendas o que veio do produto do vídeo e o que veio dos a mais.
    """
    return [{"item": str(p.get("item") or ""), "a_mais": not p.get("do_video")} for p in produtos]


def guardar_capas(ident, video, produtos):
    """
    As fotos de capa dos produtos do post, na ordem, em arquivos ao lado do vídeo do rascunho
    ({ident}_capa_{n}): o Rafael as vê em álbum em Rascunhos do Robô antes de aprovar, e saem
    com o vídeo depois de usadas. A do produto a mais veio da conferência; a do produto do link
    (ou da troca), da API. A que não vem fica de fora. Devolve os caminhos.
    Escolha do Rafael (29/10, P75): DECISOES.md, Shopee Vídeo.
    """
    caminhos = []
    for n, produto in enumerate(produtos, 1):
        # O álbum é para o Rafael revisar: a foto que falha não derruba o rascunho já anexado.
        try:
            foto = foto_do_produto_do_post(video, produto)
            if not foto:
                continue
            caminho = os.path.join(PASTA_RASCUNHOS, f"{ident}_capa_{n}.{ps.extensao_da_foto(foto) or 'jpg'}")
            with open(caminho, "wb") as arquivo:
                arquivo.write(foto)
            caminhos.append(caminho)
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] A foto de capa de um produto não foi guardada: {type(e).__name__}")
    return caminhos


def guardar_recusados(ident, fotos):
    """
    As fotos de capa dos anúncios de outras lojas que a IA recusou nos produtos a mais, em
    arquivos ao lado do vídeo do rascunho ({ident}_recusado_{n}): o Rafael as vê num álbum à
    parte em Rascunhos do Robô, para conferir se a IA está acertando; nenhuma vai no post, e
    saem com o vídeo depois de usadas. Provisório: quando o Rafael pedir, o álbum sai. Devolve
    os caminhos. Pedido dele (01/11): DECISOES.md, Shopee Vídeo.
    """
    caminhos = []
    for n, foto in enumerate(fotos, 1):
        try:
            caminho = os.path.join(PASTA_RASCUNHOS, f"{ident}_recusado_{n}.{ps.extensao_da_foto(foto) or 'jpg'}")
            with open(caminho, "wb") as arquivo:
                arquivo.write(foto)
            caminhos.append(caminho)
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] A foto de um recusado não foi guardada: {type(e).__name__}")
    return caminhos


def foto_do_produto_do_post(video, produto):
    """
    A foto de capa (bytes) de um produto do post: a do produto a mais veio da conferência; a do
    produto do link (ou da troca) vem da API e fica guardada no produto, para o álbum, a marca da
    outra foto e a miniatura não a baixarem de novo. None quando não vem.
    """
    if not produto.get("foto"):
        try:
            produto["foto"] = ps.anuncio_do_produto(dict(video, link=produto["link"])).get("foto")
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] A foto de capa de um produto não veio: {type(e).__name__}")
            return None
    return produto.get("foto")


# A parte da foto que entra na comparação, em fração da largura e da altura: sem a borda, onde a
# loja põe selo, moldura ou texto.
MIOLO_DA_FOTO = (0.1, 0.9)
# A mesma foto tem as mesmas cores: o miolo é dividido numa grade de GRADE_DA_COR x GRADE_DA_COR, e
# a cor média de cada pedaço pode variar até COR_PARECIDA (a soma das diferenças das três cores, de
# 0 a 765); a compressão e um ajuste de luz da loja ficam abaixo disso. O mesmo modelo em outra cor,
# fotografado igual, muda muitos pedaços e é outra foto: ele entra na miniatura que troca, como o
# Rafael pediu (01/11: toda variação entra na miniatura).
GRADE_DA_COR = 8
COR_PARECIDA = 80
# A mesma foto em duas lojas nem sempre vem igual pixel a pixel: no vídeo do Rafael de 02/11 (a
# viseira), a foto do 3º link era a do 1º descida uns 9% por uma faixa com o nome da loja no alto, e
# a miniatura a mostrou duas vezes. A comparação procura o melhor encaixe do miolo de uma foto na
# outra, com um pouco de zoom e de deslocamento (ESCALAS_DO_ENCAIXE, DESLOCAMENTOS_DO_ENCAIXE, em
# fração do miolo), com as duas reduzidas a LADO_DA_COMPARACAO; no melhor encaixe, a diferença média
# fica até DIFERENCA_PARECIDA (de 0 a 255), e até PEDACOS_DIFERENTES pedaços da grade podem passar
# de COR_PARECIDA (o texto ou o selo que a loja pôs por cima). Pedido dele: DECISOES.md, Shopee Vídeo.
LADO_DA_COMPARACAO = 48
ESCALAS_DO_ENCAIXE = (0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.15)
DESLOCAMENTOS_DO_ENCAIXE = (-0.12, -0.09, -0.06, -0.03, 0.0, 0.03, 0.06, 0.09, 0.12)
DIFERENCA_PARECIDA = 14
PEDACOS_DIFERENTES = 4
# Miolo quase de uma cor só (o desvio abaixo disto): não há desenho para comparar.
FOTO_SEM_DESENHO = 6


def _encaixes(imagem, lado):
    """
    Os recortes do miolo da imagem (do PIL) com um pouco de zoom e de deslocamento, reduzidos a
    lado x lado, como matrizes de cor (numpy): os candidatos ao melhor encaixe.
    """
    import numpy
    from PIL import Image
    largura, altura = imagem.size
    # Reduzida antes, para os recortes saírem rápido: o miolo com umas 4 vezes o lado final.
    fator = min(1.0, 4 * lado / max(1.0, largura * (MIOLO_DA_FOTO[1] - MIOLO_DA_FOTO[0])))
    if fator < 1.0:
        imagem = imagem.resize((max(1, int(largura * fator)), max(1, int(altura * fator))), Image.BOX)
        largura, altura = imagem.size
    de, ate = MIOLO_DA_FOTO
    meio_x, meio_y = largura / 2, altura / 2
    miolo_x, miolo_y = largura * (ate - de), altura * (ate - de)
    for escala in ESCALAS_DO_ENCAIXE:
        corte_x, corte_y = miolo_x * escala, miolo_y * escala
        for desloca_x in DESLOCAMENTOS_DO_ENCAIXE:
            for desloca_y in DESLOCAMENTOS_DO_ENCAIXE:
                x1 = meio_x + desloca_x * miolo_x - corte_x / 2
                y1 = meio_y + desloca_y * miolo_y - corte_y / 2
                if x1 < 0 or y1 < 0 or x1 + corte_x > largura or y1 + corte_y > altura:
                    continue
                caixa = (x1, y1, x1 + corte_x, y1 + corte_y)
                yield numpy.asarray(imagem.resize((lado, lado), Image.BOX, box=caixa), dtype=numpy.float32)


def mesma_foto(foto, outra):
    """
    Se as duas fotos (bytes) são a mesma imagem: no melhor encaixe do miolo de uma na outra (com
    um pouco de zoom e de deslocamento, a loja que amplia ou corta a foto), as mesmas cores, com
    uns poucos pedaços diferentes (o texto ou o selo da loja). O selo, a moldura ou o texto que a
    loja põe na borda não contam. None quando alguma não abre ou não tem desenho para comparar.
    """
    import numpy
    from PIL import Image, ImageStat
    imagens = []
    for dados in (foto, outra):
        try:
            imagens.append(Image.open(io.BytesIO(dados or b"")).convert("RGB"))
        except Exception:
            return None
    um, outro = imagens
    largura, altura = um.size
    de, ate = MIOLO_DA_FOTO
    miolo = um.crop((int(largura * de), int(altura * de), int(largura * ate), int(altura * ate)))
    if min(miolo.size) < GRADE_DA_COR or ImageStat.Stat(miolo.convert("L")).stddev[0] < FOTO_SEM_DESENHO:
        return None
    lado = LADO_DA_COMPARACAO
    base = numpy.asarray(miolo.resize((lado, lado), Image.BOX), dtype=numpy.float32)
    melhor = min(((float(numpy.abs(base - candidato).mean()), candidato) for candidato in _encaixes(outro, lado)),
                 key=lambda par: par[0], default=None)
    if melhor is None:
        return None
    media, encaixe = melhor
    if media > DIFERENCA_PARECIDA:
        return False
    passo = lado // GRADE_DA_COR
    grade = lambda matriz: matriz.reshape(GRADE_DA_COR, passo, GRADE_DA_COR, passo, 3).mean(axis=(1, 3))
    diferentes = int((numpy.abs(grade(base) - grade(encaixe)).sum(axis=2) > COR_PARECIDA).sum())
    return diferentes <= PEDACOS_DIFERENTES


def com_outra_foto_de_capa(video, produtos, capa):
    """
    As posições (1, 2, ...) dos produtos do post cuja foto de capa não é a do anúncio do post
    (capa, em bytes): o álbum e o texto do rascunho as marcam, para o Rafael conferir antes de
    aprovar. A comparação é da imagem (mesma_foto), não da IA, que confunde o mesmo produto com
    a mesma foto. Sem a capa do post, nenhuma; a foto que não abre não é marcada.
    Escolha do Rafael (30/10, P102): DECISOES.md, Shopee Vídeo.
    """
    if not capa:
        return []
    return [n for n, produto in enumerate(produtos, 1)
            if mesma_foto(foto_do_produto_do_post(video, produto), capa) is False]


def itens_postados():
    """
    Os produtos de cada vídeo de link de produto que o robô postou: [(dia do post AAAA-MM-DD,
    [{item, a_mais}])], para a medição das vendas dos produtos a mais (P73).
    """
    return [((r["postado_em"] or "")[:10], r["itens"]) for r in listar("postado") if r["itens"] and r["postado_em"]]


def nomes_da_ia(nomes, titulo=""):
    """
    {nome procurado: nome da IA} dos produtos do rascunho (assistente.nomes_no_video, P265 1), com o do vídeo chamado
    como no título dele; {} quando a IA não responde, e cada produto vai com o nome do anúncio, como antes. O registro
    conta quantos ganharam o nome.
    """
    try:
        novos = asyncio.run(assistente.nomes_no_video(nomes, titulo=titulo))
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Os nomes da IA para os produtos não vieram: {type(e).__name__}")
        novos = {}
    registro_processos.registrar(REGISTRO, PROCESSO_DO_NOME, "nomes da IA pedidos",
                                 f"{sum(1 for nome in dict.fromkeys(nomes) if nome in novos)} de "
                                 f"{len(dict.fromkeys(nomes))}", ok=None)
    return novos


# Depois do Feito, o produto aparece na fileira da tela final. No Motorola, em 30/10 (06:17) e
# em 31/10 (09:15 e 09:35), o 1º produto não ficou: a tela final voltou com a edição da legenda
# aberta por cima (a legenda já escrita, em foco e com o texto marcado pela cópia) e a linha dos
# produtos vazia. Por isso os produtos vão antes da legenda, e o 1º anexado é conferido na tela
# final: sem ele, o robô o anexa de novo, uma vez (VEZES_DO_PRIMEIRO_PRODUTO). O que não fica
# nem na 2ª vez não é problema do vídeo: a falha vem em rajadas (07/11 às 6h e das 16h às 17h,
# 08/11 às 19h, 09/11 às 13h, com 4 produtos diferentes seguidos), e fora delas todos ficam. O
# vídeo volta como nas outras falhas que não são dele: o mesmo vídeo nas rodadas seguintes, até
# TENTATIVAS_A_MAIS vezes, e depois fica de lado só no dia (escolha do Rafael, P182 1:
# DECISOES.md, Shopee Vídeo). A tela de logo depois do Feito (ESPERA_LOGO_DEPOIS_DO_FEITO) vai
# para o caso e, em rótulos fixos, para o registro: um aviso do app na tela some antes da conferência.
VEZES_DO_PRIMEIRO_PRODUTO = 2
MOTIVO_DO_PRIMEIRO_QUE_NAO_FICOU = ("o produto anexado pelo Adicionar não ficou na tela final depois do Feito, "
                                    "nem na 2ª vez")
ESPERA_LOGO_DEPOIS_DO_FEITO, ESPERA_DEPOIS_DO_FEITO = 1, 6


def anexar_os_produtos(d, video, nomes, a_mais=(), limpa=False, prazo=None, curtidos_de_fora=0, do_criador=None,
                       voltaram=None, novos=None, anuncios=None, cupons=False):
    """
    Anexa os produtos curtidos, na ordem de nomes (o 1º pelo Adicionar produto, os outros
    pelo Adicionar Mais). O produto a mais (a posição está em a_mais, P59) que não anexa, ou
    que chega depois do prazo (time.monotonic), só fica de fora; o do vídeo que não anexa
    para o rascunho. Devolve (os nomes como a lista os mostrou, as posições anexadas). Os
    curtidos ficam no alto da lista: cada um é procurado entre os que ainda não foram
    anexados, e mais os curtidos_de_fora (o de outra cor que saiu antes de anexar continua
    curtido no alto). Com a lista limpa (a limpeza anterior deu certo), o produto não é procurado
    rolando a lista inteira (P27). O 1º anexado é conferido na tela final depois do Feito e,
    sem ele, anexado de novo uma vez (VEZES_DO_PRIMEIRO_PRODUTO). do_criador ({posição: nome}): o
    produto do criador, também curtido, de cada produto trocado pelo da loja que paga mais (P33 e P57); o
    trocado que não entra em Minhas Curtidas, com outros produtos na lista, dá lugar a ele, e voltaram (set)
    recebe a posição (_anexar_um, P225 1). novos ({nome procurado: nome da IA}): o nome que cada produto leva no cartão
    do vídeo, escrito na janela do Adicionar antes do Feito (P265 1); o que fica entra nos anexados no lugar do nome da
    lista, e anuncios (lista) recebe, na mesma ordem, o nome da lista de cada anexado. cupons=True: olha a lista de
    cupons na janela do 1º produto (P265 1).
    """
    anexados, no_post = [], []
    do_criador = do_criador or {}
    anuncios = [] if anuncios is None else anuncios
    _AVISO_DO_FEITO.update(texto="", logo="")
    for i, nome in enumerate(nomes):
        if i in a_mais and prazo is not None and time.monotonic() > prazo:
            registro_processos.registrar(REGISTRO, PROCESSO_DOS_ESPACOS, "produto a mais de fora",
                                         "sem tempo na rodada", ok=None)
            continue
        primeiro = not anexados
        for vez in range(1, (VEZES_DO_PRIMEIRO_PRODUTO if primeiro else 1) + 1):
            anexado = _anexar_um(d, video, nome, anexados, len(nomes) - len(anexados) + curtidos_de_fora, limpa,
                                 i in a_mais, do_criador.get(i, ""), novos, anuncios, cupons and primeiro and vez == 1)
            if not anexado:
                break
            if voltaram is not None:
                # O do criador no lugar do trocado: pelo caminho do trocado que não entrou na lista, ou achado
                # pelo nome parecido no lugar do trocado (P225 1).
                if anexado == VOLTOU_AO_CRIADOR or _foi_o_do_criador(anexados[-1], nome, do_criador.get(i, "")):
                    voltaram.add(i)
                else:
                    voltaram.discard(i)
            if not primeiro or primeiro_na_tela_final(d, vez, anexados[0] if anexados else nome):
                no_post.append(i)
                break
            # O Feito não deixou o produto na tela final: ele sai da conta e vai de novo.
            anexados.clear()
            anuncios.clear()
        else:
            # O produto que o app não deixa na tela final nem na 2ª vez: a falha é da hora, e o
            # vídeo volta mais tarde (P182 1).
            aviso = _AVISO_DO_FEITO["texto"]
            raise Parada(MOTIVO_DO_PRIMEIRO_QUE_NAO_FICOU + (f"; o app avisou: {aviso}" if aviso else ""))
    return anexados, no_post


def _anexar_um(d, video, nome, anexados, no_topo, limpa, a_mais, criador="", novos=None, anuncios=None, cupons=False):
    """
    Um produto: o caminho até Minhas Curtidas, o Adicionar dele e o Feito. False quando é um
    produto a mais que não anexou: ele fica de fora, e o robô volta à tela final. Com o criador (o
    nome do produto do criador, também curtido, do produto trocado pelo da loja que paga mais), o
    trocado que não entra em Minhas Curtidas, com outros produtos na lista, dá lugar a ele
    (_o_do_criador_no_lugar, P225 1), e a volta é VOLTOU_AO_CRIADOR; senão, True. Antes do Feito, na janela do
    produto, a lista de cupons (cupons=True) e o nome da IA do produto que entrou (novos), que fica no lugar do nome
    da lista em anexados; anuncios recebe o nome da lista (P265 1).
    """
    seguir(d, CAMINHO_PRODUTO if not anexados else CAMINHO_MAIS_UM_PRODUTO)
    ok, motivo = ps.adicionar_produto(d, dict(video, produto=nome), anexados, no_topo=no_topo,
                                      rolar_a_lista=not limpa, ultima_chance=not a_mais,
                                      avisar=not a_mais and not criador)
    if not ok and a_mais:
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_ESPACOS, "produto a mais de fora", "não anexou", ok=None)
        voltar_a_tela_final(d)
        return False
    fora = not ok and str(motivo or "").startswith(ps.MOTIVO_FORA_DE_MINHAS_CURTIDAS)
    voltou = False
    if fora and criador:
        # O trocado que não entrou em Minhas Curtidas: com outros produtos na lista, é o anúncio dele que o app
        # não deixa pôr no vídeo, e o do criador fica no lugar; com a lista vazia, é a lista atrasada (P216 1).
        voltou = ps.MOTIVO_DA_LISTA_VAZIA not in motivo and _o_do_criador_no_lugar(d, video, criador, anexados,
                                                                                  no_topo, limpa)
        if voltou:
            ok, fora = True, False
        else:
            # O aviso que o adicionar_produto daria, sem o do criador no lugar.
            avisar(ps.aviso_fora_de_minhas_curtidas(nome))
    if fora:
        # O produto curtido que a lista de Minhas Curtidas não mostra, nem pela foto do 1º: a lista do
        # Adicionar Produto às vezes demora a mostrar o curtido agora (às 05:54 de 13/11, vazia nas 4
        # leituras; pouco depois das 8h, já o mostrava). A falha é da hora, não do vídeo: ele volta mais
        # tarde, como o produto que não fica depois do Feito (P182 1). Escolha do Rafael (13/11, P216 1):
        # DECISOES.md, Shopee Vídeo.
        raise Parada(motivo)
    _conferir((ok, motivo))
    limpar_aviso_do_app(d)
    if anuncios is not None:
        anuncios.append(anexados[-1])
    # Na janela do produto, antes do Feito: a lista de cupons e o nome da IA (P265 1).
    if cupons:
        _olhar_os_cupons(d, video)
    novo = (novos or {}).get(criador if voltou else nome, "")
    ficou = _trocar_o_nome(d, novo, anexados[-1]) if novo else ""
    if ficou:
        anexados[-1] = ficou
    # A tela de logo depois do Feito vai para o caso e, em rótulos fixos, para o registro do produto
    # que não ficou; a espera de depois do Feito continua a mesma.
    tocar(d, "Feito", ESPERA_LOGO_DEPOIS_DO_FEITO)
    try:
        _AVISO_DO_FEITO["logo"] = como_ficou_logo_depois_do_feito(tela(d))
        casos_robo.anotar_tela(d, "tela logo depois do Feito")
    except (Verificacao, Parada):
        raise
    except Exception:
        # Só anota: a leitura que falha não para o rascunho (a conferência da tela final relê).
        _AVISO_DO_FEITO["logo"] = ""
    time.sleep(ESPERA_DEPOIS_DO_FEITO - ESPERA_LOGO_DEPOIS_DO_FEITO)
    return VOLTOU_AO_CRIADOR if voltou else True


# --- O nome da IA e o cupom na janela do produto (P265 1) ---
# Escolha do Rafael (21/11, P265 1; vídeos dele das 15:26 e 15:27): na janela "Editar informações do produto" que o
# Adicionar abre, cada produto do post ganha o nome da IA (assistente.nomes_no_video), e o robô olha a lista de cupons
# e escolhe um se houver, sem nunca criar cupom. O nome que não fica no campo sai (vazio, vai o nome do anúncio, como
# antes), e o produto segue. A Shopee não dá cupom aos afiliados hoje (Central de Ajuda, artigo 171162), e a lista
# veio vazia na gravação: o robô a olha na janela do 1º produto de cada rascunho; vazia, o post segue sem cupom. A
# lista que não vem vazia ainda não tem o toque de escolher mapeado: a tela fica num caso para o Claude ensinar o
# robô, o Rafael é avisado uma vez, e o post segue sem cupom. DECISOES.md, Shopee Vídeo.
PROCESSO_DO_NOME = "nome do produto no vídeo"
PROCESSO_DO_CUPOM = "cupom do produto"
ESPERA_DOS_CUPONS = 8
MOTIVO_DA_JANELA_DO_NOME = "a janela do produto fechou enquanto o robô escrevia o nome da IA"
MOTIVO_DA_JANELA_DOS_CUPONS = "a janela do produto não voltou depois da lista de cupons"
MOTIVO_DO_CAMPO_DO_NOME = "o campo do nome do produto não voltou ao vazio depois do nome da IA que não ficou"
# A 1ª lista de cupons que não vem vazia: quando a tela foi guardada para o Claude ({"lista_guardada_em"}). O
# "guardada_em" que o banco tiver é da tela do Erro de Carregamento (22/11, 11:25), que não é a lista, e não conta.
CHAVE_DOS_CUPONS = "shopee_video_cupons"
# O app aceita só alguns emojis no nome do produto (22/11: 🪑 e 🪞 passaram; ✨, 🌙 e as carinhas, não, com o aviso
# "Emoji não permitido"). O nome da IA com o emoji recusado vai com outro, sorteado entre os de reserva que o app ainda
# não recusou, e, recusado também, sem emoji; o rascunho nunca para por isso. O que o app aceita ou recusa fica anotado
# (CHAVE_DOS_EMOJIS, só os emojis, sem o nome), e o recusado não é tentado de novo. Escolha do Rafael (22/11, P280 2,
# "pode colocar algum outro q de certo ou pelo menos aleatórizar entre os emojis"): DECISOES.md, Shopee Vídeo.
CHAVE_DOS_EMOJIS = "shopee_video_emojis_do_nome"
EMOJIS_DE_RESERVA = ("🫶", "🪄", "🫧", "🪩")
EMOJIS_ANOTADOS = 100


def _do_emoji(c):
    """O caractere faz parte de um emoji: o símbolo, o tom de pele, o junta-emoji (ZWJ) e o seletor de emoji."""
    return ord(c) in (0x200D, 0xFE0F, 0x20E3) or (unicodedata.category(c) in ("So", "Sk") and ord(c) >= 0x2190)


def separar_o_emoji(nome):
    """
    (o nome sem emoji, o emoji do fim ou ""): o nome da IA termina com um emoji (assistente.PROMPT_DOS_NOMES); um emoji
    no meio também sai do nome.
    """
    texto = (nome or "").rstrip()
    fim = len(texto)
    while fim and (_do_emoji(texto[fim - 1]) or texto[fim - 1] == " " and fim < len(texto)):
        fim -= 1
    base = " ".join("".join(c for c in texto[:fim] if not _do_emoji(c)).split())
    return base, "".join(c for c in texto[fim:] if c != " ")


def emojis_do_nome():
    """{"aceitos": [...], "recusados": [...]}: os emojis que o app já aceitou ou recusou no nome do produto."""
    dados = db.ler_config(CHAVE_DOS_EMOJIS, {}) or {}
    return {"aceitos": list(dados.get("aceitos") or []), "recusados": list(dados.get("recusados") or [])}


def anotar_o_emoji(emoji, aceito):
    """O emoji que o app aceitou ou recusou no nome do produto (o último resultado vale; os EMOJIS_ANOTADOS últimos)."""
    if not emoji:
        return

    def alterar(dados):
        aceitos, recusados = list(dados.get("aceitos") or []), list(dados.get("recusados") or [])
        destino, outra = (aceitos, recusados) if aceito else (recusados, aceitos)
        if emoji in outra:
            outra.remove(emoji)
        if emoji not in destino:
            destino.append(emoji)
        dados.update(aceitos=aceitos[-EMOJIS_ANOTADOS:], recusados=recusados[-EMOJIS_ANOTADOS:])
    db.atualizar_config(CHAVE_DOS_EMOJIS, alterar, {})


def outro_emoji(evitar, sorteio=random.choice):
    """Um emoji de reserva fora de evitar (os recusados e o que acabou de ser recusado), sorteado; "" sem nenhum."""
    livres = [emoji for emoji in EMOJIS_DE_RESERVA if emoji not in evitar]
    return sorteio(livres) if livres else ""


def nomes_para_tentar(novo):
    """
    [(nome, emoji)] na ordem de tentar (P280 2): o da IA com o emoji dela (se o app ainda não o recusou), o mesmo nome
    com um emoji de reserva sorteado e o nome sem emoji. O nome sem emoji vai só uma vez.
    """
    base, emoji = separar_o_emoji(novo)
    if not emoji:
        return [(novo, "")]
    recusados = set(emojis_do_nome()["recusados"])
    tentativas = [] if emoji in recusados else [(novo, emoji)]
    reserva = outro_emoji(recusados | {emoji})
    if reserva and base:
        tentativas.append((f"{base} {reserva}", reserva))
    if base:
        tentativas.append((base, ""))
    return tentativas


# Em 24/11/2026, às 06:54 (Motorola), o nome da IA escrito logo depois do toque no campo, com o teclado ainda abrindo,
# deixou 1 letra só no campo, e o apagar, do mesmo jeito, não tirou a letra: o rascunho parou. O robô espera o teclado
# abrir (até ESPERA_DO_TECLADO s), escreve no EditText em foco (ps.escrever: com o teclado aberto, a janela dele também
# tem um nó em foco), confere o campo na tela e escreve de novo quando ele não mostra o texto, até ESCRITAS_NO_CAMPO
# vezes, como no campo de comentar (22/11). O registro diz quando só a 2ª deu certo e, quando nem ela, as letras que
# ficaram.
ESPERA_DO_TECLADO = 4
ESCRITA_QUE_NAO_FICOU = "a escrita não ficou no campo"


def _esperar_o_teclado(d):
    """Espera o teclado abrir depois do toque no campo, até ESPERA_DO_TECLADO s. True quando ele abriu."""
    for _ in range(ESPERA_DO_TECLADO):
        if interacoes.teclado_aberto(tela(d)):
            return True
        pausa(1)
    return False


def _como_pedido(escrito, texto, anuncio=""):
    """O campo mostra o texto pedido? Para "" (apagar), vazio ou com o nome do anúncio em cinza (anuncio)."""
    if texto:
        return ps.mesmo_nome(escrito, texto)
    return not (escrito or "").strip() or bool(anuncio and ps.nome_na_pagina(escrito, anuncio))


def _escrever_no_campo(d, campo, texto, anuncio=""):
    """
    Toca no campo do nome, espera o teclado, escreve o texto ("" apaga; anuncio: o nome do anúncio, que o campo vazio
    pode mostrar em cinza), confere o campo na tela e, quando ele não mostra o texto, escreve de novo, até
    ESCRITAS_NO_CAMPO vezes. Fecha o teclado, que cobre metade da janela. A janela que fecha no meio fica para quem
    chamou (sem escrever de novo: o texto iria a outro lugar).
    """
    d.click(*ps._centro(campo))
    pausa(1)
    _esperar_o_teclado(d)
    primeira, escrito = None, ""
    for _ in range(ESCRITAS_NO_CAMPO):
        ps.escrever(d, texto)
        pausa(2)
        lista = ps.elementos(tela(d))
        na_tela = ps.campo_do_nome(lista)
        escrito = na_tela["texto"] if na_tela else ""
        if _como_pedido(escrito, texto, anuncio):
            if primeira is not None:
                registro_processos.registrar(REGISTRO, PROCESSO_DO_NOME, ESCRITO_NA_2A_VEZ,
                                             f"{primeira} de {len(texto)} letras na 1ª" if texto
                                             else f"apagar: {primeira} letra(s) ficaram na 1ª", ok=None)
            break
        if primeira is None:
            primeira = len(escrito)
        if not ps.janela_de_editar_aberta(lista):
            break
    else:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_NOME, ESCRITA_QUE_NAO_FICOU,
                                     f"{len(escrito)} de {len(texto)} letras no campo, em {ESCRITAS_NO_CAMPO} escritas"
                                     if texto else f"apagar: {len(escrito)} letra(s) ficaram, em {ESCRITAS_NO_CAMPO} "
                                     "vezes", ok=False)
    _fechar_teclado(d)


def _trocar_o_nome(d, novo, anuncio=""):
    """
    Escreve o nome da IA no campo Nome do produto da janela do Adicionar e confere: a janela aberta, o campo com o nome
    e sem os avisos do app (o de nome curto e o de emoji, que não deixam o Feito fechar a janela). Com o aviso de
    emoji, tenta o nome com outro emoji e, depois, sem emoji (nomes_para_tentar, P280 2). Devolve o nome que ficou.
    Senão, apaga o que escreveu (o campo vazio leva o nome do anúncio, como antes; anuncio: o nome da lista, que o campo
    vazio pode mostrar em cinza) e devolve "". A janela que fecha no meio, ou o campo que não volta ao vazio, para o
    rascunho. O registro diz o que houve, em rótulos fixos e números (o nome não vai: o registro é público).
    """
    campo = ps.campo_do_nome(ps.elementos(tela(d)))
    if not campo:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_NOME, "ficou o do anúncio", "a janela sem o campo do nome",
                                     ok=False)
        return ""
    emoji_da_ia = separar_o_emoji(novo)[1]
    como = "o campo vazio"
    for nome, emoji in nomes_para_tentar(novo):
        _escrever_no_campo(d, campo, nome)
        lista = ps.elementos(tela(d))
        if not ps.janela_de_editar_aberta(lista):
            raise Parada(MOTIVO_DA_JANELA_DO_NOME)
        campo = ps.campo_do_nome(lista)
        curto, recusado = ps.nome_curto_na_janela(lista), ps.emoji_no_nome_na_janela(lista)
        if campo and ps.mesmo_nome(campo["texto"], nome) and not curto and not recusado:
            anotar_o_emoji(emoji, True)
            jeito = "" if emoji == emoji_da_ia else "; com outro emoji" if emoji else "; sem emoji"
            registro_processos.registrar(REGISTRO, PROCESSO_DO_NOME, "nome da IA no produto",
                                         f"{assistente.tamanho_no_app(nome)} letras{jeito}", ok=True)
            return nome
        como = ("com o aviso de nome curto" if curto else "com o aviso de emoji" if recusado else "sem o campo"
                if not campo else "o campo com outro texto" if campo["texto"] else "o campo vazio")
        if not (recusado and campo and not curto):
            break
        # O emoji recusado fica anotado e não volta; vai o próximo nome (com outro emoji ou sem emoji).
        anotar_o_emoji(emoji, False)
    if campo:
        _escrever_no_campo(d, campo, "", anuncio)
        lista = ps.elementos(tela(d))
        if not ps.janela_de_editar_aberta(lista):
            raise Parada(MOTIVO_DA_JANELA_DO_NOME)
        campo = ps.campo_do_nome(lista)
        if campo and campo["texto"].strip() and not (anuncio and ps.nome_na_pagina(campo["texto"], anuncio)):
            raise Parada(MOTIVO_DO_CAMPO_DO_NOME)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_NOME, "ficou o do anúncio", f"o nome da IA não ficou: {como}",
                                 ok=False)
    return ""


def _olhar_os_cupons(d, video):
    """
    Abre a lista de cupons pelo Selecionar Cupom da janela do produto e volta a ela pelo voltar (P265 1). Vazia (o de
    hoje para afiliados), segue sem cupom. A tela do Erro de Carregamento (a lista que o app não carregou) não é a
    lista: segue sem cupom, sem tocar no Atualizar. A que não vem vazia: a tela fica guardada para o Claude ensinar o
    toque de escolher (_guardar_a_lista_de_cupons) e segue sem cupom; nenhum toque nela. Nunca toca no Adicionar
    Cupom (cria cupom: ps.TEXTOS_PROIBIDOS). Sem a janela do produto de volta, para o rascunho.
    """
    xml = tela(d)
    botao = ps.selecionar_cupom(ps.elementos(xml))
    if not botao:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_CUPOM, "sem o Selecionar Cupom na janela", ok=None)
        return
    x, y = ps._centro(botao)
    if ps.proibido_no_ponto(xml, x, y):
        registro_processos.registrar(REGISTRO, PROCESSO_DO_CUPOM, "toque recusado", ps.RECUSA[:80], ok=False)
        return
    d.click(x, y)
    lista, sem_carregar = [], False
    for _ in range(ESPERA_DOS_CUPONS // 2):
        pausa(2)
        xml = tela(d)
        lista, sem_carregar = ps.elementos(xml), ps.com_erro_de_carregamento(xml)
        if ps.na_lista_de_cupons(lista) and (ps.sem_cupom_para_escolher(lista) or sem_carregar):
            break
    if not ps.na_lista_de_cupons(lista):
        if ps.janela_de_editar_aberta(lista):
            registro_processos.registrar(REGISTRO, PROCESSO_DO_CUPOM, "a lista não abriu", ok=False)
            return
        raise Parada(MOTIVO_DA_JANELA_DOS_CUPONS)
    if ps.sem_cupom_para_escolher(lista):
        registro_processos.registrar(REGISTRO, PROCESSO_DO_CUPOM, "lista sem cupom", ok=None)
    elif sem_carregar:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_CUPOM, "a lista não carregou",
                                     "o Erro de Carregamento do app; segue sem cupom", ok=None)
    else:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_CUPOM, "lista sem o aviso de vazia",
                                     "pode ter cupom; segue sem", ok=None)
        _guardar_a_lista_de_cupons(d, video)
    d.press("back")
    pausa(2)
    if not ps.janela_de_editar_aberta(ps.elementos(tela(d))):
        raise Parada(MOTIVO_DA_JANELA_DOS_CUPONS)


def _guardar_a_lista_de_cupons(d, video):
    """
    A 1ª lista de cupons que não vem vazia: o caso com a tela, para o Claude ensinar o robô a escolher o cupom, e o
    aviso ao Rafael. Uma vez só (CHAVE_DOS_CUPONS): depois, só o registro.
    """
    if (db.ler_config(CHAVE_DOS_CUPONS, {}) or {}).get("lista_guardada_em"):
        return
    casos_robo.guardar(d, "cupom", "lista de cupons", "a lista de cupons não veio vazia: a tela fica para o Claude "
                       "ensinar o robô a escolher o cupom", passo=PROCESSO_DO_CUPOM, video=video)
    db.salvar_config(CHAVE_DOS_CUPONS, {"lista_guardada_em": _momento()})
    avisar("🎟️ Robô da Shopee Vídeo: a lista de cupons do produto não veio vazia, como costuma vir para afiliados. "
           "Guardei a tela para o Claude ensinar o robô a escolher o cupom; até lá, os rascunhos seguem sem cupom.")


# O produto trocado pelo mesmo item da loja que paga mais (P33, no link de produto; P57, no Ver Produtos) que
# não entra em Minhas Curtidas, com outros produtos curtidos na lista: às 22:34, 22:48 e 23:03 de 13/11, o kit
# da outra loja nunca apareceu nela, nas 3 vezes, e às 23:17 um produto que não foi trocado apareceu logo depois
# de curtido. Não é a lista atrasada (essa fica vazia, P216 1): é o anúncio que o app não deixa pôr no vídeo. O
# produto do criador, curtido também antes da edição (no Ver Produtos, ele já é curtido pela lista), entra no
# lugar dele na mesma rodada; a foto do começo do vídeo e a miniatura, já feitas, continuam as do anúncio da
# outra loja, o mesmo item que a IA conferiu. Sem o do criador na lista, o vídeo volta mais tarde, como na
# P216 1. Escolha do Rafael (14/11, P225 1): DECISOES.md, Shopee Vídeo.
VOLTOU_AO_CRIADOR = "o do criador no lugar do trocado"


def _o_do_criador_no_lugar(d, video, criador, anexados, no_topo, limpa):
    """
    O produto do criador (criador: o nome dele) procurado pelo nome em Minhas Curtidas e anexado no lugar do
    trocado pela loja que paga mais que não entrou nela (P225 1), sem a última chance pela foto: o do criador já
    está curtido há minutos. True quando anexou; o registro e o aviso no privado dizem o que houve.
    """
    ok, _motivo = ps.adicionar_produto(d, dict(video, produto=criador), anexados, no_topo=no_topo,
                                       rolar_a_lista=not limpa, ultima_chance=False, avisar=False)
    registro_processos.registrar(REGISTRO, "anexar o produto",
                                 "voltou ao produto do criador" if ok else "nem o do criador na lista",
                                 "o trocado pela loja que paga mais não entrou em Minhas Curtidas, com outros "
                                 "produtos na lista", ok=ok)
    if ok:
        avisar("🤖 Robô da Shopee Vídeo: o produto que eu troquei pelo de outra loja, que paga mais por venda, não "
               "entrou em Minhas Curtidas (a lista mostrava os outros curtidos). Como você escolheu, voltei ao produto "
               f"do criador neste rascunho.\n\nProduto: {criador}\n\nA foto do começo do vídeo e a miniatura "
               "continuam as do anúncio da outra loja, o mesmo produto que a IA conferiu com o vídeo.")
    return ok


def _foi_o_do_criador(na_lista, trocado, criador):
    """
    O produto anexado (na_lista: o nome que a lista mostrou) é o do criador, e não o trocado pela loja que paga
    mais? Pelo nome mais parecido com o de cada um: o nome igual ou cortado vale 100, e o empate fica com o
    trocado, o procurado (P225 1).
    """
    if not criador or not na_lista:
        return False

    def nota(nome):
        return 100 if ps.nome_na_pagina(na_lista, nome) else ps.parecido_entre([na_lista], nome)[0]
    return nota(criador) > nota(trocado)


def como_ficou_logo_depois_do_feito(xml):
    """
    Como estava a tela logo depois do Feito, em rótulos fixos (o registro é público): a janela do
    produto ainda aberta, a tela final (como ela voltou: ps.como_esta_a_tela_final) ou outra tela.
    """
    if ps.janela_de_editar_aberta(ps.elementos(xml)):
        return "a janela do produto ainda aberta"
    if tem(xml, "@et_caption"):
        return "a tela final, " + ps.como_esta_a_tela_final(xml)
    return "outra tela"


def primeiro_na_tela_final(d, vez=1, nome=""):
    """
    Depois do Feito do 1º produto, a tela final mostra o produto na fileira? Relê a tela por
    até ps.ESPERA_DA_FILEIRA s. Sem ele, ou quando ele só veio na 2ª vez, o registro diz como a
    tela voltou (a linha dos produtos, a edição da legenda aberta por cima, a legenda em foco)
    e os sinais do nome do produto (ps.forma_do_nome), só com rótulos fixos: o próximo caso
    mostra a causa (pedido do Rafael de 30/10). O que fica de primeira anota os sinais dele
    (sinais_de_quem_ficou), para o checkup comparar com os que não ficam.
    """
    xml = tela(d)
    for _ in range(ps.ESPERA_DA_FILEIRA // 3):
        if ps.produtos_na_fileira(xml):
            break
        pausa(3)
        xml = tela(d)
    if ps.produtos_na_fileira(xml):
        if vez > 1:
            registro_processos.registrar(REGISTRO, "anexar o produto", f"anexado na {vez}ª vez",
                                         ps.como_esta_a_tela_final(xml) + ps.forma_do_nome(nome), ok=True)
        else:
            registro_processos.registrar(REGISTRO, PROCESSO_DOS_SINAIS_DO_APP, FICOU_DE_PRIMEIRA,
                                         sinais_de_quem_ficou(d), ok=None)
        return True
    lido, aviso = aviso_do_app(d)
    _AVISO_DO_FEITO["texto"] = aviso
    # O texto do aviso pode trazer o nome do produto: no registro (o checkup é público), só se houve.
    sobre_o_aviso = ("; o app mostrou um aviso" if aviso else "; sem aviso do app") if lido else ""
    logo = _AVISO_DO_FEITO.get("logo")
    registro_processos.registrar(REGISTRO, "anexar o produto", "não ficou depois do Feito",
                                 f"{vez}ª vez; {ps.como_esta_a_tela_final(xml)}{sobre_o_aviso}"
                                 + (f"; logo depois do Feito: {logo}" if logo else "") + ps.forma_do_nome(nome),
                                 ok=False)
    registro_processos.registrar(REGISTRO, PROCESSO_DOS_SINAIS_DO_APP, f"{vez}ª vez", sinais_do_app(d), ok=None)
    fechar_a_edicao_da_legenda(d, xml)
    return False


# Os sinais de que o app da Shopee estava instável perto do produto que não ficou: em 08/11 (das
# 19:04 às 19:31), no começo da noite em que o app travou 3 vezes e a leitura da tela veio sem ele
# 4 vezes, 2 produtos diferentes não ficaram seguidos (nem na 2ª vez) e 1 só ficou na 2ª vez,
# depois de um dia em que todos ficaram de primeira. A cada produto que não fica, o registro
# (PROCESSO_DOS_SINAIS_DO_APP, numa linha à parte: a do anexar já chega perto do tamanho que o
# registro guarda) diz quantas vezes o app travou e a leitura veio sem ele nesta janela, e há
# quantos minutos o app está aberto, para separar o produto da hora (só números e rótulos fixos:
# o registro sai no checkup público).
PROCESSO_DOS_SINAIS_DO_APP = "sinais do app no anexar"
JANELA_DOS_SINAIS_DO_APP = timedelta(hours=1)
# Em 09/11, das 13:08 às 13:37, 4 produtos diferentes seguidos não ficaram (nem na 2ª vez), sem o
# app travar nem a leitura vir sem ele, com o app aberto havia 16 h; na mesma hora, a busca de
# ofertas da API de afiliado deu o erro de sistema da própria Shopee (api_shopee), e às 14:03 o
# produto seguinte ficou de primeira. A linha dos sinais diz também quantas buscas da API deram
# esse erro nesta janela, e o produto que fica de primeira ganha a mesma linha (FICOU_DE_PRIMEIRA,
# com o app aberto em faixas de horas, para o checkup agrupar): o checkup compara os que ficam com
# os que não ficam, e separa a falha da Shopee da do app aberto há muito tempo.
FICOU_DE_PRIMEIRA = "ficou de primeira"
FAIXAS_DO_APP_ABERTO = ((1, "menos de 1 h"), (6, "1 a 6 h"), (12, "6 a 12 h"), (24, "12 a 24 h"))
# Em 10/11, das 05:44 às 06:24, 3 produtos seguidos não ficaram, com o app aberto havia 16 h e o
# Java dele perto do teto (512 MB no Motorola), pelo log do coletor: a cada Feito, o app refazia a
# tela de publicar e perdia o produto. A linha dos sinais diz também a memória do Java do app
# (casos_robo.memoria_do_app), e a do que fica de primeira, em faixas (FAIXAS_DA_MEMORIA, em MB).
FAIXAS_DA_MEMORIA = ((300, "menos de 300 MB"), (400, "300 a 400 MB"), (450, "400 a 450 MB"))


def sinais_do_app(d, agora=None):
    """
    Os sinais do app em rótulos fixos, como "na última hora: app travado 1, leitura sem o app 0,
    erro de sistema da Shopee na API 2; o app aberto há 95 min; a memória do app 310 de 400 MB".
    """
    desde = (agora_br(agora) - JANELA_DOS_SINAIS_DO_APP).strftime("%Y-%m-%d %H:%M:%S")
    travado = len(registro_processos.sequencia(REGISTRO, "app travado", desde))
    sem_o_app = sum(1 for linha in registro_processos.sequencia(REGISTRO, PROCESSO_DA_LEITURA_DA_TELA, desde)
                    if str(linha[3]).startswith("sem o app"))
    minutos = casos_robo.minutos_do_app(d, ps.PACOTE)
    memoria = casos_robo.memoria_do_app(d, ps.PACOTE)
    return (f"na última hora: app travado {travado}, leitura sem o app {sem_o_app}, "
            f"erro de sistema da Shopee na API {erros_da_api_da_shopee(desde)}"
            + (f"; o app aberto há {minutos} min" if minutos is not None else "")
            + (f"; a memória do app {memoria[0]} de {memoria[1]} MB" if memoria else ""))


def sinais_de_quem_ficou(d, agora=None):
    """
    Os sinais do produto que ficou de primeira, em faixas que o checkup agrupa: "na última hora:
    erro de sistema da Shopee na API 0; o app aberto há 12 a 24 h; a memória do app 300 a 400 MB".
    """
    desde = (agora_br(agora) - JANELA_DOS_SINAIS_DO_APP).strftime("%Y-%m-%d %H:%M:%S")
    minutos = casos_robo.minutos_do_app(d, ps.PACOTE)
    memoria = casos_robo.memoria_do_app(d, ps.PACOTE)
    return (f"na última hora: erro de sistema da Shopee na API {erros_da_api_da_shopee(desde)}"
            + (f"; o app aberto há {faixa_do_app_aberto(minutos)}" if minutos is not None else "")
            + (f"; a memória do app {faixa_da_memoria_do_app(memoria[0])}" if memoria else ""))


def faixa_do_app_aberto(minutos):
    """Há quanto tempo o app está aberto, na faixa de FAIXAS_DO_APP_ABERTO ("mais de 1 dia" depois da última)."""
    return next((rotulo for horas, rotulo in FAIXAS_DO_APP_ABERTO if minutos < horas * 60), "mais de 1 dia")


def faixa_da_memoria_do_app(megas):
    """A memória do Java do app na faixa de FAIXAS_DA_MEMORIA ("450 MB ou mais" depois da última)."""
    return next((rotulo for teto, rotulo in FAIXAS_DA_MEMORIA if megas < teto), "450 MB ou mais")


def erros_da_api_da_shopee(desde):
    """
    Quantas buscas da API de afiliado deram o erro de sistema da própria Shopee desde o momento
    ("AAAA-MM-DD HH:MM:SS"), em qualquer robô: as que a nova tentativa salvou e as negadas por ele.
    """
    salvas = registro_processos.sequencia(api_shopee.ROBO_DO_REGISTRO, api_shopee.PROCESSO_DO_ERRO_DE_SISTEMA, desde)
    negadas = registro_processos.sequencia(api_shopee.ROBO_DO_REGISTRO, api_shopee.PROCESSO_DA_BUSCA_NEGADA, desde,
                                           resultado=api_shopee.RESULTADO_DO_ERRO_DE_SISTEMA)
    return len(salvas) + len(negadas)


# O último aviso curto (toast) do app depois do Feito do produto que não ficou, para a parada dizer
# o que o app respondeu (31/10/2026, 15:21 e 15:35: o mesmo produto não ficou duas vezes, e a tela
# não dizia por quê).
# Com ele, logo: como estava a tela logo depois do último Feito (como_ficou_logo_depois_do_feito).
_AVISO_DO_FEITO = {"texto": "", "logo": ""}


def limpar_aviso_do_app(d):
    """Esquece o último aviso curto (toast) do app: o que vier depois do próximo toque é dele."""
    try:
        d.clear_toast()
    except Exception:
        pass


def aviso_do_app(d):
    """
    O último aviso curto (toast) que o app mostrou, pelo uiautomator2: (lido, texto, sem os
    números). Sem conseguir ler, (False, ""); lido e sem aviso, (True, ""). No uiautomator2 o
    last_toast é uma propriedade, não uma função (chamada, dava erro, e o robô nunca lia o aviso).
    """
    try:
        texto = d.last_toast
    except Exception:
        return False, ""
    return True, re.sub(r"\d+", "#", str(texto or "")).strip()[:100]


def fechar_a_edicao_da_legenda(d, xml):
    """
    A edição da legenda aberta por cima da tela final (rl_overlay, a tela escurecida) cobre a
    linha dos produtos, e o toque no Adicionar produto cairia nela. Um toque no rótulo
    "Adicionar produto", que não é botão, a fecha; sem ela por cima, o toque não faz nada.
    """
    rotulo = ps.achar(xml, "@tv_add_product_title")
    if tem(xml, "@rl_overlay") and rotulo and not ps.proibido_no_ponto(xml, *rotulo):
        d.click(*rotulo)
        pausa(3)


def voltar_a_tela_final(d, vezes=3):
    """
    Depois do produto a mais que não anexou, volta da lista de Minhas Curtidas (ou da janela de
    editar o nome) para a tela final; o aviso de sair dela, se abrir, fica no Cancelar. Os
    produtos vão antes da legenda, e sem a legenda escrita um voltar a mais na tela final leva à
    edição do vídeo sem aviso: depois de cada voltar, a tela final tem uns segundos para
    aparecer antes do próximo.
    """
    for _ in range(vezes):
        xml = tela(d)
        if tem(xml, "@et_caption"):
            return
        if aviso_de_sair(xml):
            tocar(d, "Cancelar", 3)
            continue
        d.press("back")
        pausa(3)
        if esperar_na_tela(d, "@et_caption", ESPERA_A_MAIS_NO_CAMINHO):
            return
    if not tem(tela(d), "@et_caption"):
        raise Parada("o produto a mais não anexou, e o voltar não voltou à tela final")


def escrever_a_legenda(d, titulo):
    """
    O título da IA na legenda da tela final, conferido pela cópia do campo (com os emojis), e o
    OK que fecha a edição dela. Vai depois dos produtos (VEZES_DO_PRIMEIRO_PRODUTO diz por quê).
    """
    tocar(d, "@et_caption", 3)
    ps.escrever(d, titulo)
    pausa(3)
    copiada = ps.legenda_copiada(d)
    na_tela = copiada or ps.legenda_lida(d)
    if not mesma_legenda(na_tela, titulo):
        # Por onde leu, tamanhos e códigos de caractere, nunca o texto: o diagnóstico do
        # servidor, que é público, mostra esta conferência para achar o que não bateu.
        conferencia = (f"{'pela cópia' if copiada else 'sem a cópia, pela acessibilidade'}: "
                       f"{ps.comparar_legenda(na_tela, titulo)}; {_forma_do_titulo(titulo)}")
        gravar_estado(ultima_legenda=conferencia, ultima_legenda_em=_momento())
        raise Parada(f"o título não ficou na legenda ({conferencia})")
    tocar(d, "@tv_right", 3)


# --- A capa com a frase no post ---
# A capa com a frase abre o vídeo (P125), e o app usa o 1º quadro como capa da grade (P129): no
# post, o registro diz se a faixa da frase (na cor do produto, P159 2) chegou à grade
# (marcar_o_post). Escolhas do Rafael: DECISOES.md, Shopee Vídeo.
PROCESSO_DA_CAPA = "capa no post"
PROCESSO_DO_BOTAO = "preparar 1 agora"
# A faixa da capa com a frase vai de um lado ao outro da capa: a cor dela mais estreita que isto da
# largura do quadro é outra coisa (o selo Fixado da grade, um produto da mesma cor na foto).
LARGURA_DA_FAIXA_NA_CAPA = 0.6
# A faixa olhada pela parte de cima do quadro (retomada de 12/11: o post das 02:06, com a faixa na
# grade e a cor a 5 da edição, saiu "sem a faixa"): a miniatura que a grade mostra vem comprimida, e
# a frase em duas linhas grandes, com a sacolinha do app por cima, desmonta a faixa achada linha a
# linha. Sem ela, vale a parte de cima do quadro, onde a capa da grade põe a faixa, na cor dela de
# um lado ao outro.
PARTE_DA_FAIXA_OLHADA = 0.85     # da altura da faixa de cima, a partir do alto do quadro
FAIXA_NA_COR = 0.5               # da parte olhada, na cor da faixa (as letras e a sacolinha ficam de fora)
COLUNA_NA_COR = 0.25             # de uma coluna da parte olhada, na cor, para ela contar


def faixa_de_cima(imagem, caixa, cor):
    """
    A faixa de cima do quadro da grade (caixa x1, y1, x2, y2 da imagem do PIL) pela parte em que a
    capa da grade a põe: (cima, baixo, esquerda, direita) quando a parte olhada tem a cor em
    FAIXA_NA_COR dos pontos, de um lado ao outro (LARGURA_DA_FAIXA_NA_CAPA); None sem ela.
    """
    import numpy
    x1, y1, x2, y2 = caixa
    altura_da_faixa = ((edicao_video.PE_DA_FAIXA_DE_CIMA - edicao_video.GRADE_NO_CELULAR[0])
                       / (edicao_video.GRADE_NO_CELULAR[1] - edicao_video.GRADE_NO_CELULAR[0]))
    baixo = y1 + round((y2 - y1) * altura_da_faixa * PARTE_DA_FAIXA_OLHADA)
    if baixo <= y1 or x2 <= x1:
        return None
    pontos = numpy.asarray(imagem.convert("RGB").crop((x1, y1, x2, baixo)), dtype=numpy.int16)
    na_cor = numpy.abs(pontos - numpy.array(cor, dtype=numpy.int16)).sum(axis=2) <= edicao_video.TOLERANCIA_DO_LARANJA
    if na_cor.mean() < FAIXA_NA_COR:
        return None
    colunas = numpy.flatnonzero(na_cor.mean(axis=0) >= COLUNA_NA_COR)
    if not len(colunas) or colunas[-1] - colunas[0] + 1 < (x2 - x1) * LARGURA_DA_FAIXA_NA_CAPA:
        return None
    return (y1, baixo, x1 + int(colunas[0]), x1 + int(colunas[-1]) + 1)


def faixa_da_capa(imagem, caixa, cor=None):
    """
    A faixa da capa com a frase (laranja, ou na cor do produto, P159 2) na caixa (x1, y1, x2, y2)
    da imagem do PIL, o quadro da grade: (cima, baixo, esquerda, direita), ou None. Só a que vai de
    um lado ao outro da caixa (LARGURA_DA_FAIXA_NA_CAPA); sem ela achada linha a linha, a da parte
    de cima do quadro (faixa_de_cima).
    """
    faixa = edicao_video.faixa_laranja(imagem, caixa, cor)
    if faixa and faixa[3] - faixa[2] >= (caixa[2] - caixa[0]) * LARGURA_DA_FAIXA_NA_CAPA:
        return faixa
    return faixa_de_cima(imagem, caixa, tuple(cor) if cor else edicao_video.LARANJA_DA_SHOPEE)


# A cor da faixa no post (P204 1): a soma das diferenças das três cores entre a faixa que chegou à
# grade e a cor da edição. O registro guarda só a faixa de valores em que ela caiu, para o checkup
# mostrar se a cor chega certa ao celular (com a tabela de cores errada, o rosa e o laranja chegavam
# a uns 30 dela).
PROCESSO_DA_COR_DA_CAPA = "cor da capa no post"
FAIXAS_DA_DIFERENCA_DA_COR = (10, 20, 40)


def diferenca_da_cor(imagem, faixa, cor):
    """
    A soma das diferenças das três cores entre a cor do meio da faixa (cima, baixo, esquerda,
    direita) na imagem do PIL, só dos pontos perto da cor (sem as letras), e a cor. None sem nenhum.
    """
    import numpy
    cima, baixo, esquerda, direita = faixa
    pontos = numpy.asarray(imagem.convert("RGB").crop((esquerda, cima, direita, baixo)), dtype=numpy.int16)
    pontos = pontos.reshape(-1, 3)
    alvo = numpy.array(cor, dtype=numpy.int16)
    perto = pontos[numpy.abs(pontos - alvo).sum(axis=1) <= edicao_video.TOLERANCIA_DO_LARANJA]
    if not len(perto):
        return None
    return int(numpy.abs(numpy.median(perto, axis=0) - alvo).sum())


def faixa_da_diferenca_da_cor(diferenca):
    """O resultado no registro: "até 10 da cor da edição", "de 11 a 20 ...", ... ou "mais de 40 ..."."""
    de = 0
    for ate in FAIXAS_DA_DIFERENCA_DA_COR:
        if diferenca <= ate:
            return f"até {ate} da cor da edição" if not de else f"de {de} a {ate} da cor da edição"
        de = ate + 1
    return f"mais de {FAIXAS_DA_DIFERENCA_DA_COR[-1]} da cor da edição"


def _preparar(d, ident, video, fonte, agora=None, curtidos=None, celular=None):
    """
    O rascunho no celular. curtidos recebe cada produto que o robô curtiu (descurtir_no_fim);
    celular ganha um item quando o robô começa a usar o celular.
    """
    curtidos = [] if curtidos is None else curtidos
    celular = [] if celular is None else celular
    vistos = []
    inicio = time.monotonic()
    prazo = inicio + MINUTOS_PARA_OS_ESPACOS * 60
    # principal: o produto do link (ou o da troca); produtos: os do rascunho de link de
    # produto na ordem do post, com o link de cada um. No Ver Produtos, os dois ficam None, e
    # do_ver_produtos tem os do post, na ordem (os do criador, os trocados e os a mais).
    principal = produtos = do_ver_produtos = None
    # No Ver Produtos, os de outra cor (nome, foto da página): a foto deles vai na miniatura. Nos
    # produtos a mais, as fotos de capa dos que a IA recusou: o álbum dos recusados do rascunho.
    variacoes, recusados = [], []
    # No Ver Produtos, o link curto de cada produto trocado pelo da loja que paga mais (P57).
    links_trocados, trocados = {}, 0
    # No link de produto trocado pelo da loja que paga mais (P33), o produto do criador, de reserva (P225 1),
    # e se ele foi curtido.
    do_criador, reserva = None, False
    if video.get("de_video"):
        celular.append(True)
        avisar("🤖 Robô da Shopee Vídeo: começando um rascunho.\n\nProdutos: os do Ver Produtos do vídeo; a IA "
               "confere cada um.\n" + de_onde_veio_o_video(video, fonte))
        fotos_da_pagina = {}
        nomes = _produtos_do_video(d, video, vistos, curtidos, variacoes, fotos_da_pagina)
        # Cada um trocado pelo mesmo item da loja que paga mais, e todos do que paga mais por venda
        # para o que paga menos (o 1º dá a foto da edição). Escolhas do Rafael (28/10, P57 e P58;
        # 05/11, P154 3): DECISOES.md, Shopee Vídeo.
        do_ver_produtos = trocar_os_do_ver_produtos(d, video, nomes, fotos_da_pagina, vistos, curtidos, prazo,
                                                    {nome for nome, _foto in variacoes})
        nomes = [p["nome"] for p in do_ver_produtos]
        # O 1º produto (o que dá a foto da edição) que foi ao ar há menos de 7 dias ainda não volta, menos o campeão
        # (P307 e P323 1).
        atualizar(ident, itens_do_video=[p["item"] for p in do_ver_produtos if p.get("do_video") and p.get("item")])
        if do_ver_produtos and not o_produto_volta(do_ver_produtos[0].get("item"), "robô", agora):
            raise Parada(PRODUTO_JA_POSTADO, do_video=True)
        # O mínimo por venda, que só o celular deixa ver no vídeo de link de vídeo (P200 1).
        conferir_o_minimo_do_ver_produtos(do_ver_produtos)
        links_trocados = {p["nome"]: p["link"] for p in do_ver_produtos if p["trocado"]}
        trocados = len(links_trocados)
        # A medição de quais posts levam punição (P146 2) cruza a troca com a Saúde.
        atualizar(ident, trocado="1" if trocados else "0")
        if trocados:
            avisar(f"🤖 Robô da Shopee Vídeo: troquei {trocados} de {len(do_ver_produtos)} produto(s) do Ver "
                   "Produtos pelo mesmo item de outra loja (a que paga mais por venda entre as que cobram até "
                   f"{MAIS_CARO_QUE_O_MAIS_BARATO}% acima da mais barata, com nota {_a_nota_minima()} e "
                   f"{VENDIDOS_DO_ANUNCIO} vendidos ou mais; conferido pela IA com o vídeo):\n"
                   + "\n".join(f"• {p['nome']}: {p['comissao']:.1f}%, "
                               f"{assistente._reais(p['valor'])} por venda (o do criador pagava {p['antes']:.1f}%, "
                               f"{assistente._reais(p['valor_antes'])})" for p in do_ver_produtos if p["trocado"]))
    else:
        nome = ps.nome_do_produto(video)
        if not nome:
            raise Parada("o link não diz o produto do vídeo", do_video=True)
        # O preço do produto do link do post: a régua da faixa do mais barato dos produtos a mais (P284 1).
        do_post, _ = asyncio.run(assistente.produtos_do_link(video["link"]))
        original = do_post[0] if do_post else {}
        # O mesmo produto de outra loja que paga mais por venda, já conferido pela IA com o
        # vídeo, toma o lugar do produto do link (o video muda aqui: curtir, anexar e descurtir
        # usam o novo). Escolhas do Rafael (25/10, P33; 28/10, P58; 22/11, P284 1): DECISOES.md, Shopee Vídeo.
        troca = trocar_pela_maior_comissao(video)
        # Se o produto foi trocado pelo de outra loja: a medição de quais posts levam punição
        # (P146 2, apelacoes_shopee_video.punicoes_por_tipo_de_post) cruza isso com a Saúde.
        atualizar(ident, trocado="1" if troca else "0")
        if troca:
            # O produto do criador fica de reserva: curtido antes da edição, ele entra no lugar do trocado que
            # não entra em Minhas Curtidas (P225 1).
            do_criador = produto_do_criador(nome, video["link"], original, video.get("item_do_link"))
            video["link"] = troca["link"]
            nome = ps.nome_do_produto(video) or troca["nome"]
            vistos.extend(troca["vistos"])
        # Antes de tocar no celular, o Rafael sabe qual vídeo e qual produto o robô pegou.
        avisar(f"🤖 Robô da Shopee Vídeo: começando um rascunho.\n\nProduto: {nome}\n"
               + (f"Comissão: {troca['comissao']:.1f}%, {assistente._reais(troca['valor'])} por venda (o produto do "
                  f"link pagava {troca['antes']:.1f}%, {assistente._reais(troca['valor_antes'])}: troquei pelo mesmo "
                  "produto de outra loja, a que paga mais por venda entre as que cobram até "
                  f"{MAIS_CARO_QUE_O_MAIS_BARATO}% acima da mais barata, com nota {_a_nota_minima()} e "
                  f"{VENDIDOS_DO_ANUNCIO} vendidos ou mais, conferido pela IA com o vídeo)\n"
                  if troca else "")
               + de_onde_veio_o_video(video, fonte))
        achado = None
        if not troca:
            ok, motivo = ps.ia_confere_produto(video, vistos, avisar=False)
            # O vídeo de IA foi feito com a foto deste produto: se a IA vê outro, o vídeo é que está errado (P232 1).
            if not ok and motivo.startswith(ps.MOTIVO_OUTRO_PRODUTO) and not video.get("video_ia"):
                # O produto do link não é o do vídeo: o robô procura o do vídeo na Shopee, com a
                # mesma conferência dupla da IA (P158 2). A busca negada pela API não é do vídeo.
                try:
                    achado = achar_o_produto_do_video(video)
                except api_shopee.BuscaNegada as e:
                    raise Parada(motivo_da_busca_negada(e))
                if not achado:
                    avisar(f"{ps.AVISO_IA}\n\nProduto do link: {nome}\nO que a IA viu: {vistos[-1] if vistos else ''}\n"
                           "Procurei o produto do vídeo na Shopee, e a IA não confirmou nenhum.")
            if motivo == ps.MOTIVO_DE_REPLICA:
                avisar(f"🤖 Robô da Shopee Vídeo: pulei o vídeo.\n\nProduto: {nome}\nEle mostra o logo de uma marca que o anúncio não "
                       "diz, o que costuma ser réplica, e a Shopee pune vídeo de produto falsificado. Vou ao próximo da fila.")
            if not ok and not achado:
                # O produto e o que a IA viu ficam no rascunho pulado: o caso do checkup do
                # Claude (casos_robo) os lê dele.
                atualizar(ident, fonte=fonte, produtos=[nome], conferencia=json.dumps(vistos, ensure_ascii=False))
                raise Parada(motivo, do_video=True)
        # A medição de quais posts levam punição (P146 2) separa o produto achado pela IA.
        atualizar(ident, achado="1" if achado else "0")
        if achado:
            video["link"] = achado["link"]
            nome = ps.nome_do_produto(video) or achado["nome"]
            vistos.extend(achado["vistos"])
            # O achado é o produto do post também para a régua dos produtos a mais (P58).
            original = {"nome": nome, "preco": achado["preco"], "comissao": achado["comissao"],
                        "imagem": achado["imagem"]}
            avisar(f"🤖 Robô da Shopee Vídeo: o produto do link não era o do vídeo. Achei o do vídeo na Shopee, "
                   f"conferido {ps.VEZES_DA_IA} vezes pela IA com a foto do anúncio:\n\nProduto: {nome}\n"
                   f"Comissão: {achado['comissao']:.1f}%, {assistente._reais(achado['valor'])} por venda")
        principal = {"nome": nome, "link": video["link"], "do_video": True,
                     "preco": troca["preco"] if troca else original.get("preco", 0),
                     "comissao": troca["comissao"] if troca else original.get("comissao", 0)}
        principal["valor"] = valor_por_venda(principal["preco"], principal["comissao"])
        principal["item"] = item_do_link(video["link"])
        # O produto que vai ao post (o da troca ou o achado pela IA) também não pode ter ido há menos de 7 dias, menos
        # o campeão (P307 e P323 1).
        atualizar(ident, itens_do_video=[i for i in dict.fromkeys((video.get("item_do_link"), principal["item"])) if i])
        if not o_produto_volta(principal["item"], "robô", agora):
            raise Parada(PRODUTO_JA_POSTADO, do_video=True)
        nomes = [nome]
    # A origem e o que a IA viu ficam no rascunho, para o Rafael validar com isso na mão.
    atualizar(ident, fonte=fonte, conferencia=json.dumps(vistos, ensure_ascii=False))
    textos = _textos_da_ia(video, nomes)
    if textos["violacao"]:
        avisar(f"⚠️ Robô da Shopee Vídeo: pulei o vídeo. A IA viu possível violação das diretrizes: "
               f"{textos['motivo'] or 'sem motivo'}")
        raise Parada("a IA viu violação das diretrizes", do_video=True)
    # O logo de uma loja, o @ de outra pessoa ou a marca de outro app por cima do vídeo da fonte (assistente.logo_que_tira);
    # o vídeo de IA do dia é do próprio robô.
    logo = "" if video.get("video_ia") else assistente.logo_que_tira(textos, fonte)
    if logo:
        raise Parada(f"o vídeo tem por cima: {logo}", do_video=True)
    # O de uma festa que já passou, pelo título que a IA escreveu e pelo que ela viu na cena; o de IA do dia já nasce da época
    # (epocas.proxima_epoca).
    if not video.get("video_ia") and epocas.festa_fora_da_hora(f"{textos.get('mostra') or ''} {textos['titulo']}", agora):
        raise Parada(assistente.DE_OUTRA_FESTA, do_video=True)
    # Bebida alcoólica em espera enquanto a página oficial das diretrizes a proíbe: fica de lado
    # antes dos produtos a mais e da edição. Escolha do Rafael (31/10, P111): DECISOES.md,
    # Shopee Vídeo.
    if assistente.bebida_em_espera(textos):
        raise Parada(assistente.MOTIVO_BEBIDA_EM_ESPERA, do_video=True)
    # O vídeo que o criador fez por IA com um detalhe diferente do anúncio (assistente.detalhe_trocado_pela_ia); o de IA do dia tem a
    # conferência dele.
    trocado = "" if video.get("video_ia") or not principal else asyncio.run(assistente.detalhe_trocado_pela_ia(video, textos))
    if trocado:
        atualizar(ident, conferencia=json.dumps([*vistos, trocado], ensure_ascii=False))
        raise Parada(assistente.DETALHE_TROCADO, do_video=True)

    # Vídeo claramente feito por IA vai com o Rótulo de IA ligado; na dúvida, desligado.
    # Escolha do Rafael (24/10, P8): DECISOES.md, Shopee Vídeo.
    rotulo_ia = (textos.get("sinal_ia") or "a IA viu que o vídeo é gerado por IA") if textos.get("feito_por_ia") else ""
    if video.get("video_ia"):
        # O vídeo de IA do dia é feito por IA de certeza: o rótulo vai sempre ligado (P8 e P232 1).
        rotulo_ia = ROTULO_DO_VIDEO_DE_IA

    if principal:
        # Os espaços livres com o mesmo item de outras lojas (P59), depois das conferências sem
        # o celular e antes da edição: todos são curtidos, e o 1º, o que paga mais por venda, dá
        # a foto da edição e o link do rascunho (P57). Escolhas do Rafael:
        # DECISOES.md, Shopee Vídeo.
        celular.append(True)
        mais = espacos_livres(d, video, principal, original, vistos, prazo, inicio, recusados)
        # O do criador de reserva vai antes: curtido primeiro, fica abaixo dos do post em Minhas Curtidas (P225 1).
        reserva = bool(do_criador) and curtir_de_reserva(d, video, do_criador, curtidos)
        produtos = _curtir_os_produtos(d, video, ordem_do_post(principal, mais), curtidos)
        video["link"] = produtos[0]["link"]
        nomes = [p["nome"] for p in produtos]
        atualizar(ident, conferencia=json.dumps(vistos, ensure_ascii=False))
    elif do_ver_produtos is not None:
        # No Ver Produtos, os espaços que sobram, até 6, com o mesmo item de outras lojas (P59),
        # depois dos produtos do criador e do Ver Mais (P66), na mesma hora do preparo.
        do_ver_produtos = espacos_do_ver_produtos(d, video, do_ver_produtos, vistos, prazo, inicio, recusados,
                                                  curtidos, variacoes)
        nomes = [p["nome"] for p in do_ver_produtos]
        atualizar(ident, conferencia=json.dumps(vistos, ensure_ascii=False))

    os.makedirs(PASTA_RASCUNHOS, exist_ok=True)
    copia = os.path.join(PASTA_RASCUNHOS, f"{ident}.mp4")
    # Com produtos a mais (o mesmo item de outras lojas), a miniatura troca entre as fotos de capa
    # diferentes dos produtos do post (P103). No Ver Produtos, entre a foto do 1º e as dos de outra
    # cor (a foto da página de cada um): eles aparecem no vídeo. Pedido do Rafael (01/11):
    # DECISOES.md, Shopee Vídeo.
    outras = [foto for foto in (foto_do_produto_do_post(video, p) for p in (produtos or [])[1:]) if foto]
    if do_ver_produtos is not None:
        # Os de outra cor e os produtos a mais (o mesmo item do 1º, de outras lojas), na ordem do post.
        da_pagina = dict(variacoes)
        outras = [foto for foto in (da_pagina.get(p["nome"]) if p["nome"] in da_pagina
                                    else None if p.get("do_video") else p.get("foto")
                                    for p in do_ver_produtos[1:]) if foto]
    # O link curto de cada produto do Ver Produtos que não é o do criador (o trocado, P57, e o a mais).
    links_conhecidos = {p["nome"]: p["link"] for p in do_ver_produtos or [] if p.get("link")}
    # A capa com a frase abre o vídeo, e o app usa o 1º quadro como capa da grade. Escolha do
    # Rafael (02/11, P125): DECISOES.md, Shopee Vídeo.
    miniatura, edicao = {}, {}
    como = copiar_para_o_rascunho(video, fonte, copia, nomes, alcool=textos.get("bebida_alcoolica", False),
                                  outras=outras, miniatura=miniatura, rotulo_de_ia=bool(rotulo_ia),
                                  link_do_1o=links_conhecidos.get(nomes[0]) if nomes else None, edicao=edicao,
                                  narrar=True)
    if edicao.get("narracao") == narracao.COM_A_VOZ:
        # A narração é uma voz sintética: o vídeo vai com o Rótulo de IA ligado (P8 e P355 1).
        rotulo_ia = rotulo_ia or ROTULO_DA_NARRACAO
    # O de outra cor só vai com a foto dele na miniatura que troca: sem ela (sem a nossa
    # miniatura, ou sem tempo para a foto dele), sai antes de anexar. Ele já foi curtido e fica no
    # alto de Minhas Curtidas até o descurtir do fim: o anexar procura os outros abaixo dele.
    # Pedidos do Rafael (01/11 e 02/11): DECISOES.md, Shopee Vídeo.
    antes = len(nomes)
    de_outra_cor = dict(variacoes)
    if produtos:
        produtos = com_a_foto_na_miniatura([(p, p.get("foto"), p.get("outra_cor")) for p in produtos],
                                           miniatura.get("fotos", []))
        nomes = [p["nome"] for p in produtos]
    elif de_outra_cor:
        nomes = com_a_foto_na_miniatura([(n, de_outra_cor.get(n), n in de_outra_cor) for n in nomes],
                                        miniatura.get("fotos", []))
    if do_ver_produtos is not None:
        por_nome = {p["nome"]: p for p in do_ver_produtos}
        do_ver_produtos = [por_nome[n] for n in nomes]
    # O do criador trocado pelo da loja que paga mais (P57) também continua curtido no alto, como o de reserva do
    # link de produto (P225 1).
    curtidos_de_fora = antes - len(nomes) + trocados + (1 if reserva else 0)
    # O do criador de cada produto trocado, que entra no lugar dele quando ele não entra em Minhas Curtidas (P225 1).
    if produtos:
        no_lugar = {i: do_criador["nome"] for i, p in enumerate(produtos) if reserva and p.get("do_video")}
    else:
        no_lugar = {i: p["trocado"] for i, p in enumerate(do_ver_produtos or []) if p.get("trocado")}
    # O nome de cada produto no cartão do vídeo, pela IA, num pedido só; o do criador que pode entrar no lugar do
    # trocado também ganha o dele (P265 1).
    novos = nomes_da_ia(nomes + list(no_lugar.values()), textos["titulo"])
    atualizar(ident, arquivo=copia, link=video["link"], produtos=nomes, titulo=textos["titulo"],
              comentario=textos.get("comentario") or "", rotulo_ia=rotulo_ia,
              mais_produtos=_mais_produtos(produtos[1:] if produtos else []),
              chamada="1" if edicao_video.COM_A_CHAMADA in (como or "") else "", cor=edicao.get("cor", ""),
              letras=edicao.get("letras", ""), edicao=edicao.get("guardado") or {},
              segundos_da_foto=segundos_da_foto(edicao), narracao=edicao.get("narracao", ""),
              em_uso=assistente.marca_do_em_uso(textos), rosto=assistente.marca_do_rosto(textos),
              abertura=edicao.get("abertura", ""), mostra=textos.get("mostra") or "")
    ir_ao_perfil(d)

    # O vídeo na galeria com um nome só dele: o mais novo da galeria é o que vai no rascunho.
    if not ps.por_na_galeria(d, copia, nome_na_galeria(ident)):
        raise Parada("o vídeo não apareceu na galeria do celular")
    abrir_galeria(d, agora)
    marcar_so_o_mais_novo(d)
    seguir(d, CAMINHO_EDICAO[:1])
    efeitos_na_edicao(d)
    seguir(d, CAMINHO_EDICAO[1:])

    # Os curtidos agora ficam em cima da lista: o 2º produto do vídeo procura entre os que
    # sobraram no topo. A tela final e o postar conferem o nome que a lista mostra, que pode
    # ser outro que o da API. Escolha do Rafael (P18): DECISOES.md, Shopee Vídeo.
    # Com a lista limpa (a limpeza anterior deu certo), o produto não é procurado rolando a
    # lista inteira; o topo continua conferido. Escolha do Rafael (P27): DECISOES.md, Shopee Vídeo.
    a_mais = {i for i, produto in enumerate(produtos or do_ver_produtos or []) if not produto.get("do_video")}
    voltaram, anuncios = set(), []
    # Na janela de cada produto, o nome da IA e, na do 1º, a lista de cupons (P265 1).
    anexados, no_post = anexar_os_produtos(d, video, nomes, a_mais, lista_limpa(),
                                           inicio + MINUTOS_PARA_ANEXAR_OS_A_MAIS * 60, curtidos_de_fora,
                                           no_lugar, voltaram, novos=novos, anuncios=anuncios, cupons=True)
    if len(anuncios) != len(anexados):
        # O nome da lista de cada anexado; sem ele, o próprio nome anexado (o post vai como antes da P265 1).
        anuncios = list(anexados)
    if voltaram:
        # O post leva o do criador no lugar do trocado que não entrou em Minhas Curtidas (P225 1): o link, o
        # número do produto e a medição da troca (P146 2) passam a ser os dele.
        lista = produtos or do_ver_produtos
        for i in voltaram:
            lista[i] = do_criador if produtos else lista[i]["original"]
            nomes[i] = lista[i]["nome"]
        atualizar(ident, trocado="1" if any(lista[i].get("trocado") for i in no_post) else "0")
    # A legenda vai depois dos produtos: em foco nas idas à lista de Minhas Curtidas, o 1º
    # produto às vezes não fica (VEZES_DO_PRIMEIRO_PRODUTO).
    escrever_a_legenda(d, textos["titulo"])
    _conferir(ps.conferir_tela_final(d, dict(video, produtos=anexados)))
    if produtos:
        ordem = [produtos[i] for i in no_post]
        capas = guardar_capas(ident, video, ordem) if len(ordem) > 1 else []
        # Os de outra foto de capa que a do anúncio do post vêm marcados (P102).
        outras = com_outra_foto_de_capa(video, ordem, foto_do_anuncio(original.get("imagem"))) if capas else []
        atualizar(ident, produtos=anexados, anuncios=anuncios, link=ordem[0]["link"],
                  mais_produtos=_mais_produtos(ordem[1:]),
                  itens=_itens(ordem), capas=capas, outras_capas=outras,
                  recusadas=guardar_recusados(ident, recusados),
                  outra_cor=[n for n, produto in enumerate(ordem, 1) if produto.get("outra_cor")])
    else:
        ordem = [do_ver_produtos[i] for i in no_post] if do_ver_produtos else []
        a_mais_do_ver = {}
        if any(not p.get("do_video") for p in ordem):
            # Com produtos a mais, como no link de produto: o álbum das capas (P75), a marca do
            # produto a mais com outra foto de capa que a do anúncio do 1º do criador (P102) e os
            # números da medição (P73).
            base = next((p for p in do_ver_produtos if p.get("base")), {})
            capa = foto_do_anuncio(base.get("imagem")) if base.get("imagem") else None
            a_mais_do_ver = {"itens": _itens(ordem), "capas": guardar_capas(ident, video, ordem),
                             "outras_capas": [n for n, p in enumerate(ordem, 1) if not p.get("do_video") and capa
                                              and mesma_foto(foto_do_produto_do_post(video, p), capa) is False]}
        if edicao.get("guardado"):
            # Como o Editar ✏️ curte de novo cada produto do post no refazer (P202 1): o do criador pela
            # lista do Ver Produtos, pelo nome da página dele; o trocado (P57) e o a mais, pelo link.
            atualizar(ident, edicao=dict(edicao["guardado"], curtir=[
                {"nome": nomes[i], "link": links_conhecidos.get(nomes[i], "")} for i in no_post]))
        atualizar(ident, produtos=anexados, anuncios=anuncios,
                  links_dos_produtos=links_do_ver_produtos(anuncios, [links_conhecidos.get(nomes[i], "")
                                                                      for i in no_post]),
                  outra_cor=[n for n, i in enumerate(no_post, 1) if nomes[i] in de_outra_cor],
                  recusadas=guardar_recusados(ident, recusados), **a_mais_do_ver)
    # Antes do print: o Rafael vê no print as chaves como vão ao ar, a Permitir a reutilização
    # desligada (P408 1) e o Rótulo de IA pela IA (P8).
    _conferir(ps.desligar_a_reutilizacao(d), do_video=False)
    _conferir(ps.ajustar_rotulo_de_ia(d, bool(rotulo_ia)))

    print_tela = os.path.join(PASTA_RASCUNHOS, f"{ident}.png")
    d.screenshot(print_tela)
    tocar(d, "@tv_drafts_box", 12)
    if tem(tela(d), "@btn_post"):
        raise Parada("toquei em Rascunhos, mas o app continuou na tela final")
    atualizar(ident, estado="rascunho", print=print_tela)
    # Com a aprovação desligada no painel (pedido de 18/11), o robô aprova por ele na hora.
    quando = None if aprovacao_ligada() else aprovar_sozinho(ident, agora)
    esperando = len(esperando_aprovacao())
    a_mais_no_post = sum(1 for i in no_post if i in a_mais)
    em_outra_cor = sum(1 for i in no_post if i in a_mais and (produtos or do_ver_produtos or [])[i].get("outra_cor"))
    de_outras_lojas = (f"{a_mais_no_post} de outras lojas: {a_mais_no_post - em_outra_cor} iguais e {em_outra_cor} "
                       "em outra cor, com a foto na miniatura" if em_outra_cor
                       else f"{a_mais_no_post} iguais de outras lojas")
    com_produtos = (f", com {len(anexados)} produtos ({'os' if do_ver_produtos else 'o'} do vídeo e {de_outras_lojas})"
                    if a_mais_no_post else "")
    # Quantos produtos levam o nome da IA no cartão do vídeo (P265 1).
    com_o_nome = sum(1 for anuncio, nome in zip(anuncios, anexados) if anuncio != nome)
    if com_o_nome:
        com_produtos += (", com o nome da IA no cartão do produto" if len(anexados) == 1
                         else f", {com_o_nome} de {len(anexados)} com o nome da IA no cartão do produto")
    if quando:
        avisar(f"📝 Robô da Shopee Vídeo: rascunho novo salvo no celular{com_produtos} e aprovado sozinho, porque a "
               f"aprovação está desligada. Ele vai ao ar por volta de {quando[8:10]}/{quando[5:7]} às {quando[11:16]} "
               "e fica até lá em Shopee Vídeo 🎬 → Aprovados para Postar ⏳ (o Postar Agora 🚀 posta na hora; o Pausar "
               "Postagem ⏸️ segura todos).")
    else:
        avisar(f"📝 Robô da Shopee Vídeo: rascunho novo salvo no celular{com_produtos}. {esperando} esperando a sua "
               "aprovação em Shopee Vídeo 🎬 → Rascunhos do Robô 📝.")


PROCESSO_DA_EDICAO = "edição do vídeo: rascunho do robô"
# A miniatura das variações (P103): uma só ou alternada, com quantas fotos e o tempo de cada.
PROCESSO_DA_MINIATURA = "edição do vídeo: miniatura das variações"
MOTIVO_SEM_EDICAO = "a edição do vídeo não saiu: só vídeo editado vai à Shopee Vídeo"
MOTIVO_SEM_AVISOS = "bebida alcoólica só vai com os avisos na capa, e a edição dos vídeos está desligada"


def copiar_para_o_rascunho(video, fonte, copia, nomes=(), alcool=False, outras=(), miniatura=None, rotulo_de_ia=False,
                           link_do_1o=None, edicao=None, narrar=False):
    """
    A cópia do vídeo que vai ao rascunho. Com a edição ligada, ela vai com o Editor 2: o vídeo
    original, sem cortes, com a foto do produto no começo, a miniatura e a seta (todos os vídeos
    do Rafael são autorais) e as legendas (nome, vantagem e uma chamada para o produto, P80); se
    o Editor 2 não sai, com o Editor 1, sem legendas (edicao_video.editar_para_postar). No vídeo
    de Ver Produtos, a foto é a do 1º produto anexado (nomes[0]). Com a edição ligada,
    só vai vídeo editado: o que não sai editado fica de lado (Parada) e o robô pega o próximo;
    sem a foto do anúncio, o vídeo não volta, e o ffmpeg que falhou ou a busca que a API da
    Shopee negou deixam tentar de novo depois. Bebida alcoólica (alcool=True) abre com a
    capa dos avisos da Shopee no lugar da foto, e sem a edição ela não tem como levar os
    avisos: fica de lado. Devolve como o vídeo
    saiu (o jeito de edicao_video.editar_para_postar; "" sem a edição). outras: as fotos de capa
    dos outros produtos do post, na ordem, no rascunho com produtos a mais (o mesmo item): com
    elas, a miniatura troca entre as fotos diferentes (fotos_da_miniatura, P103). Com a capa com
    chamada ligada, o vídeo abre com a capa com a frase (P125). miniatura (dict) recebe em
    "fotos" as fotos da miniatura que troca no vídeo, a do 1º e as outras, e nada sem a nossa
    miniatura: o de outra cor só vai no post com a foto dele nela (com_a_foto_na_miniatura). Com
    rotulo_de_ia=True (o vídeo vai com o Rótulo de IA ligado), a moldura do cartão, a seta e a
    legenda da fala sobem com o cartão do app, que sobe com a linha do rótulo (03/11). link_do_1o:
    no Ver Produtos, o link curto do 1º produto trocado pelo da loja que paga mais (P57): a foto vem
    do anúncio dele, como no link de produto. edicao (dict) recebe em "cor" a cor em que a faixa da
    capa saiu (a do produto, P159 2, ou a 2ª cor ou o tom no lugar da que some na foto, P173 e P174 3;
    "" com o laranja). Com narrar=True (o rascunho de um vídeo da fonte), o vídeo sem fala, na vez da voz, vai com a
    narração por voz de IA (P355 1: narracao.narrar_para_postar): o vídeo narrado entra na edição e no que o Editar ✏️
    guarda no lugar do original, com o Rótulo de IA (a voz é sintética, P8), e edicao recebe em "narracao" a vez do
    vídeo (narracao.COM_A_VOZ, narracao.SO_A_MUSICA ou ""). E o vídeo em que alguém fala por cima de uma música que
    abafa a fala, sem ninguém cantando, vai com a fala separada da música e a música bem baixa (P371 1:
    separacao.separar_para_postar), no lugar do original do mesmo jeito, sem o Rótulo de IA (a voz é a do vídeo).
    Escolhas do Rafael (25/10, P37, depois da P38, P39 e "só vídeos editados"; 26/10, P43;
    28/10, Editor 2, P51): DECISOES.md, Shopee Vídeo.
    """
    if not edicao_video.vale_para(fonte):
        if alcool:
            raise Parada(MOTIVO_SEM_AVISOS, do_video=True)
        shutil.copyfile(video["arquivo"], copia)
        return ""
    if video.get("de_video") and link_do_1o:
        anuncio = ps.anuncio_do_produto(dict(video, link=link_do_1o))
    elif video.get("de_video"):
        try:
            anuncio = anuncio_do_ver_produtos(nomes[0]) if nomes else {}
        except api_shopee.BuscaNegada as e:
            raise Parada(motivo_da_busca_negada(e))
    else:
        anuncio = ps.anuncio_do_produto(video)
    trocam = fotos_da_miniatura(video, anuncio["foto"], outras) if outras and anuncio.get("foto") else []
    # O vídeo de IA de unboxing vai sem fala, com a música de fundo no lugar do som (P256 2).
    unboxing = (video.get("video_ia") or {}).get("estilo") == flow.ESTILO_DO_UNBOXING
    # Enquanto o cupom do vídeo vale, a chamada fala dele (P313 1).
    cupom = cupom_do_video()
    # Metade dos vídeos sem fala vai com a narração na voz de mulher, e a outra metade como antes, um e outro (P355 1).
    # O vídeo em que alguém fala por cima de uma música que abafa a fala vai com a fala separada; com alguém cantando,
    # como veio (P371 1). som_refeito: o vídeo narrado ou o separado, que entra no lugar do original, ou o do pack em que
    # ninguém fala, sem a música dele (pack_de_videos.sem_a_musica_dele), que vai como um vídeo mudo. curto: o comprido em que
    # ninguém fala, encurtado, e todo o resto é feito em cima dele (P475 1: encurta_video.para_postar). nitido: o fraco, com a
    # nitidez que o servidor adiantou enquanto o separado esperava o horário (nitidez_do_video.adiantar). inteira: o que vem com a
    # última palavra da fala pela metade, sem essa frase (fala_cortada).
    som_refeito, sem_musica, curto, nitido, inteira = None, "", "", "", ""
    # O vídeo editado pelo Claude com a skill (o de IA, P420 1 e P421 1, e o da fonte do rascunho, P434 1): o corpo dele
    # vai com a capa, a seta, a miniatura e a chamada do fim por cima, como hoje (edicao_claude).
    corpo = video.get("corpo_da_skill") or ""
    # Metade dos vídeos da fonte abre com a frase na fórmula ("Achei na Shopee" ou "POV: você"), e a outra metade com a
    # de hoje, um e outro, medindo (P390 1); o vídeo de IA fica de fora, com as medições dele. O da fonte editado pelo
    # Claude também: ele vai sem a voz de IA (P443 1), com o som e a manchete que o Claude deixou.
    medir = narrar and not alcool and not video.get("video_ia") and not corpo
    if medir:
        curto = encurta_video.para_postar(video["arquivo"], anuncio.get("nome", ""), os.path.splitext(copia)[0] + "_curto.mp4")
        nitido = "" if curto else nitidez_do_video.adiantado(video["arquivo"], ident_da_fonte(video.get("id")))
        inteira = fala_cortada.para_postar(curto or nitido or video["arquivo"], os.path.splitext(copia)[0] + "_fala_inteira.mp4")
        sem_musica = pack_de_videos.sem_a_musica_dele(video.get("id"), inteira or curto or nitido or video["arquivo"],
                                                      os.path.splitext(copia)[0] + "_sem_a_musica.mp4")
        som_refeito = sem_musica or inteira or curto or nitido or None
        caminho = os.path.splitext(copia)[0] + "_narrado.mp4"
        vez = narracao.narrar_para_postar(som_refeito or video["arquivo"], anuncio.get("nome", ""), caminho)
        if edicao is not None:
            edicao["narracao"] = vez
        if vez == narracao.COM_A_VOZ:
            som_refeito, rotulo_de_ia = caminho, True
        elif not vez:
            caminho = os.path.splitext(copia)[0] + "_separado.mp4"
            if separacao.separar_para_postar(som_refeito or video["arquivo"], caminho) == separacao.SEPARADO:
                som_refeito = caminho

    def editar(corpo_da_skill=""):
        # O corpo que o Claude editou vai sem caderno: ele tem os arquivos da própria edição.
        editar_o_video = edicao_video.editar_para_postar if corpo_da_skill else functools.partial(caderno_da_edicao.editar, "rascunho")
        return editar_o_video(som_refeito or video["arquivo"], anuncio.get("foto"), copia,
                              anuncio.get("nome", ""), avisos=alcool, outras_fotos=trocam,
                              rotulo_de_ia=rotulo_de_ia, anotar=edicao,
                              **({"musica_no_lugar": True} if unboxing else {}),
                              **({"cupom": cupom} if cupom else {}),
                              **({"medir_a_abertura": True} if medir else {}),
                              **({"corpo_da_skill": corpo_da_skill} if corpo_da_skill else {}),
                              **({"da_foto": True} if videos_dos_campeoes.eh_comercial(video.get("id")) else {}),
                              **({chave: video[chave] for chave in ("sem_a_chamada", "miniatura_em", "som_da_capa")
                                  if video.get(chave)} if corpo_da_skill else {}))
    try:
        motivo, como, detalhe = editar(corpo)
        if motivo and corpo:
            # O corpo do Claude que não sai com a capa e a seta por cima: o vídeo vai com a edição de hoje, do bruto.
            edicao_claude.anotar_o_corpo_sem_a_edicao()
            video["vez_do_claude"], corpo = edicao_claude.CORPO_SEM_A_EDICAO, ""
            if edicao is not None:
                edicao.clear()
            motivo, como, detalhe = editar()
        # Com o Editor 1 o vídeo vai, mas conta como falha: o checkup mostra por que o Editor 2 não saiu.
        so_com_o_editor_1 = como.startswith(edicao_video.SO_COM_O_EDITOR_1)
        registro_processos.registrar(REGISTRO, PROCESSO_DA_EDICAO, "vídeo de lado" if motivo else como,
                                     motivo or detalhe, ok=not motivo and not so_com_o_editor_1)
        if motivo:
            raise Parada(f"{MOTIVO_SEM_EDICAO} ({motivo})", do_video=motivo.startswith("a foto do anúncio"))
        _conferir_o_pronto(copia, "" if corpo else som_refeito or video["arquivo"])
        if miniatura is not None and anuncio.get("foto") and edicao_video.SEM_A_MINIATURA not in como:
            miniatura["fotos"] = [anuncio["foto"]] + list(trocam)
        if edicao is not None:
            # O que o Editar ✏️ do rascunho precisa (P192 1; também no de Ver Produtos, P202 1): o vídeo narrado,
            # quando foi com a voz, o separado ou o corpo editado pelo Claude, que a edição refeita mantém.
            edicao["guardado"] = guardar_para_o_editar(copia, corpo or som_refeito or video["arquivo"],
                                                       anuncio.get("foto"), trocam, edicao.get("refazer"))
    finally:
        for refeito in {som_refeito, sem_musica, inteira, curto} - {None, "", nitido}:
            # O Editar ✏️ fica com a ligação dele no disco ({id}_original.mp4). O nítido sai com o separado (soltar_o_separado): o
            # rascunho que para no celular volta no horário seguinte com ele.
            try:
                os.remove(refeito)
            except OSError:
                pass
    return como


def _conferir_o_pronto(copia, original):
    """
    O vídeo editado do rascunho medido do começo ao fim (olhar_critico): o defeito vai ao registro, e o checkup o mostra
    ao Claude; o rascunho segue para o OK do Rafael. original: o vídeo como veio, ou "" com o corpo do Claude, que pode
    ter outra duração. Pedido do Rafael (23/12/2026, 22h11): DECISOES.md, Trabalho com o Claude.
    """
    import olhar_critico
    try:
        olhar_critico.anotar(olhar_critico.defeitos(copia, original, edicao_video.segundos_a_mais(copia)))
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A conferência do vídeo pronto deu erro: {type(e).__name__}")


def segundos_da_foto(edicao):
    """
    O tempo da foto do começo do vídeo do rascunho, para a coluna segundos_da_foto (P221 1): o que a edição usou
    (o edicao_video.editar_para_postar o guarda no "refazer" do anotar, edicao), em texto ("1.5"), ou "0" no
    vídeo que foi sem a edição, sem a foto.
    """
    segundos = ((edicao or {}).get("refazer") or {}).get("segundos_da_foto")
    return f"{segundos:g}" if segundos else "0"


# --- Editar ✏️ (P191 1 e P192 1) ---
# Em Rascunhos do Robô 📝, o Editar ✏️ muda a miniatura (à direita, à esquerda ou sem) e a legenda da fala
# (com ou sem) de um rascunho: o servidor refaz a edição do vídeo original com as escolhas da IA guardadas no
# rascunho, sem o celular, e manda a nova versão ao Rafael. Com o Aprovar ✅, o robô refaz o rascunho no app
# com ela (o app não deixa trocar o vídeo de um rascunho: o vídeo, os produtos e o título vão de novo), e a
# versão de antes só sai do app depois de o novo ficar salvo. Escolhas do Rafael (10/11, P191 1 e P192 1):
# DECISOES.md, Shopee Vídeo.
PROCESSO_DO_EDITAR = "editar o rascunho"
PROCESSO_DO_REFAZER = "refazer o rascunho editado"
SEM_O_QUE_EDITAR = "este rascunho não guardou o que a edição precisa (é de antes do Editar ✏️)"


def guardar_para_o_editar(copia, original, foto, outras, refazer):
    """
    O que o Editar ✏️ do rascunho precisa para refazer a edição sem a IA, ao lado do vídeo do rascunho (copia,
    {id}.mp4): o vídeo original ({id}_original.mp4; uma ligação no disco quando dá, para não ocupar o dobro), a
    foto do anúncio ({id}_foto.jpg) e as fotos da miniatura que troca ({id}_outra_{n}.jpg), com o que o
    edicao_video.editar_para_postar guardou (refazer). Devolve o que vai à coluna edicao, ou {} quando algo
    falta: o rascunho fica sem o Editar ✏️, nunca deixa de sair.
    """
    if not refazer or not foto or not original or not os.path.exists(original):
        return {}
    base = os.path.splitext(copia)[0]
    try:
        guardado = base + "_original.mp4"
        if os.path.exists(guardado):
            os.remove(guardado)
        try:
            os.link(original, guardado)
        except OSError:
            shutil.copyfile(original, guardado)
        caminho_da_foto = f"{base}_foto.{ps.extensao_da_foto(foto) or 'jpg'}"
        with open(caminho_da_foto, "wb") as arquivo:
            arquivo.write(foto)
        caminhos = []
        for n, outra in enumerate(outras or (), 1):
            caminho = f"{base}_outra_{n}.{ps.extensao_da_foto(outra) or 'jpg'}"
            with open(caminho, "wb") as arquivo:
                arquivo.write(outra)
            caminhos.append(caminho)
    except OSError as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O que o Editar precisa não foi guardado: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_EDITAR, "sem o Editar",
                                     f"os arquivos não foram guardados ({type(e).__name__})", ok=False)
        return {}
    return dict(refazer, original=guardado, foto=caminho_da_foto, outras=caminhos, versoes=1)


def pode_editar(rascunho):
    """
    O rascunho que espera a aprovação deixa o Editar ✏️? Com o que a edição precisa guardado e o jeito de curtir
    de novo cada produto anexado, para refazer o rascunho no app: no vídeo de link de produto, o link de cada um;
    no de Ver Produtos (P202 1), o que o rascunho guardou (curtir: o do criador pelo nome, na lista do vídeo
    dele; o trocado e o a mais pelo link). A versão de antes de um rascunho refeito não.
    """
    guardado = (rascunho or {}).get("edicao") or {}
    nomes = (rascunho or {}).get("produtos") or []
    if not (rascunho and rascunho.get("estado") == "rascunho" and not rascunho.get("versao_de")
            and guardado.get("original") and os.path.exists(guardado["original"])
            and guardado.get("foto") and os.path.exists(guardado["foto"]) and nomes and rascunho.get("link")):
        return False
    if rascunho.get("links_dos_produtos") or guardado.get("curtir"):
        return len(guardado.get("curtir") or []) == len(nomes)
    return len(rascunho.get("mais_produtos") or []) + 1 == len(nomes)


def sem_a_fala(rascunho):
    """
    Por que o Editar ✏️ não tem a legenda da fala para pôr ou tirar no vídeo do rascunho (o porquê fixo de
    edicao_video.legendas_da_fala: ninguém fala em português, a fala já escrita na tela, a IA sem as
    legendas), ou "" quando tem: o servidor refaz o vídeo com o que a IA escreveu, e sem a fala dela, com ou
    sem a legenda, o vídeo fica igual.
    """
    return edicao_video.legendas_da_fala(((rascunho or {}).get("edicao") or {}).get("textos") or {})[1]


def escolhas_do_rascunho(rascunho):
    """O lado da miniatura e a legenda da fala do vídeo do rascunho: os da nova versão ou os da edição."""
    nova = (rascunho or {}).get("nova_versao") or {}
    if nova.get("arquivo"):
        return nova.get("miniatura") or edicao_video.MINIATURA_A_DIREITA, bool(nova.get("legenda"))
    escolhas = edicao_video.escolhas_certas(((rascunho or {}).get("edicao") or {}).get("escolhas"))
    return escolhas["miniatura"], escolhas["legenda"]


def reeditar(ident, lado, legenda, agora=None):
    """
    O Editar ✏️ no servidor, sem o celular: a edição do vídeo original refeita com o lado da miniatura (lado) e
    a legenda da fala (legenda) pedidos, numa nova versão ({id}_nova_{n}.mp4), que espera o Aprovar ✅ do Rafael
    (nova_versao). Devolve (ok, o jeito ou o motivo).
    """
    rascunho = pegar(ident)
    if not rascunho or rascunho["estado"] != "rascunho":
        return False, "o rascunho não espera mais a sua aprovação"
    if not pode_editar(rascunho):
        return False, SEM_O_QUE_EDITAR
    guardado = rascunho["edicao"]
    versao = int(guardado.get("versoes") or 1) + 1
    destino = os.path.join(PASTA_RASCUNHOS, f"{ident}_nova_{versao}.mp4")
    try:
        with open(guardado["foto"], "rb") as arquivo:
            foto = arquivo.read()
        outras = []
        for caminho in guardado.get("outras") or []:
            with open(caminho, "rb") as arquivo:
                outras.append(arquivo.read())
        motivo, como = edicao_video.refazer_para_postar(guardado["original"], foto, destino, guardado, outras, lado,
                                                        legenda)
    except Exception as e:
        motivo, como = f"erro ({type(e).__name__})", ""
    registro_processos.registrar(REGISTRO, PROCESSO_DO_EDITAR, "não saiu" if motivo else "nova versão",
                                 motivo or f"miniatura: {lado}; legenda: {'com' if legenda else 'sem'}",
                                 ok=not motivo, agora=agora)
    if motivo:
        return False, motivo
    atualizar(ident, nova_versao={"arquivo": destino, "versao": versao, "miniatura": lado, "legenda": bool(legenda),
                                  "como": como, "feita_em": _momento(agora)})
    return True, como


def manter_a_versao_de_antes(ident):
    """O Rafael fica com o vídeo de antes do Editar ✏️: a nova versão sai, e o rascunho volta a ser o de antes."""
    rascunho = pegar(ident)
    arquivo = ((rascunho or {}).get("nova_versao") or {}).get("arquivo")
    if arquivo and os.path.exists(arquivo):
        os.remove(arquivo)
    if rascunho:
        atualizar(ident, nova_versao={})


def fotos_da_miniatura(video, foto, outras):
    """
    As outras fotos da miniatura que troca (bytes), depois da foto do 1º produto (foto): as fotos
    de capa dos outros produtos do post (outras, na ordem do post) diferentes dela e entre si, pela
    comparação da imagem (mesma_foto; a que não abre fica de fora), só as que cabem no vídeo com
    pelo menos edicao_video.MINIMO_POR_FOTO segundos cada: ficam as primeiras, as que pagam mais
    por venda. [] é a miniatura de uma foto só. O registro anota quantas e o tempo de cada; um
    erro aqui nunca derruba o rascunho. Escolha do Rafael (30/10, P103): DECISOES.md, Shopee Vídeo.
    """
    try:
        diferentes = [foto]
        for outra in outras:
            if all(mesma_foto(outra, ja) is False for ja in diferentes):
                diferentes.append(outra)
        duracao = videos.duracao(video["arquivo"]) if len(diferentes) > 1 else 0.0
        cabem = edicao_video.fotos_que_cabem(duracao, len(diferentes))
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A escolha das fotos da miniatura deu erro: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DA_MINIATURA, "uma só", f"erro ({type(e).__name__})",
                                     ok=False)
        return []
    if len(diferentes) < 2:
        resultado, detalhe = "uma só", "nenhuma foto diferente da do 1º produto"
    elif not duracao:
        resultado, detalhe = "uma só", "a duração do vídeo não foi lida"
    elif cabem < 2:
        resultado, detalhe = "uma só", f"o vídeo é curto para trocar ({duracao:.0f} s)"
    else:
        resultado = "alternada"
        detalhe = (f"{cabem} fotos" + (f" de {len(diferentes)} diferentes" if cabem < len(diferentes) else "")
                   + f", {duracao / cabem:.1f}".replace(".", ",") + " s cada")
    registro_processos.registrar(REGISTRO, PROCESSO_DA_MINIATURA, resultado, detalhe,
                                 ok=True if resultado == "alternada" else None)
    return diferentes[1:cabem]


# O de outra cor (o mesmo modelo em outra cor ou estampa) só vai no post com a foto dele na
# miniatura que troca: é ela que o mostra no vídeo, e sem isso a Shopee pode dar o produto como
# irrelevante. Sem a nossa miniatura (o canto do criador, P81, ou a edição desligada) ou sem tempo
# para a foto dele na troca (P103), ele sai antes de anexar. Vale nos produtos a mais e no Ver
# Produtos. Pedidos do Rafael (01/11 e 02/11): DECISOES.md, Shopee Vídeo.
PROCESSO_DA_OUTRA_COR = "outra cor: foto na miniatura"
# O mesmo modelo em outra cor, nos produtos a mais e no Ver Produtos: desligado. Um post com o
# produto do vídeo e 2 do mesmo modelo em outra cor foi punido como Produto Irrelevante (a página
# da Política de Relevância de Produto diz que outra cor deixa o produto "fraco", mas a punição
# veio). Volta a True só quando a Shopee liberar outra cor por escrito. Escolha do Rafael (03/11,
# P142 1): DECISOES.md, Shopee Vídeo.
OUTRA_COR_NOS_PRODUTOS = False
MOTIVO_DA_OUTRA_COR_DESLIGADA = "outra cor desligada (P142)"


def na_miniatura(foto, fotos_da_miniatura):
    """A foto (bytes) aparece na miniatura que troca: ela mesma ou uma igual (mesma_foto)."""
    return bool(foto) and any(foto == ja or mesma_foto(foto, ja) is True for ja in fotos_da_miniatura)


def com_a_foto_na_miniatura(itens, fotos_da_miniatura):
    """
    Os itens que vão ao post, na ordem: itens = [(item, foto, de_outra_cor)] na ordem do post e
    fotos_da_miniatura, as fotos da miniatura que troca no vídeo ([] sem a nossa miniatura). O
    1º e os da mesma cor ficam sempre; o de outra cor, só com a foto aparecendo na miniatura. O
    registro anota cada um de outra cor.
    """
    ficam = []
    for posicao, (item, foto, de_outra_cor) in enumerate(itens):
        if not de_outra_cor or posicao == 0:
            ficam.append(item)
        elif na_miniatura(foto, fotos_da_miniatura):
            registro_processos.registrar(REGISTRO, PROCESSO_DA_OUTRA_COR, "no post", "a foto na miniatura", ok=True)
            ficam.append(item)
        else:
            motivo = "sem a nossa miniatura" if not fotos_da_miniatura else "a foto não coube na miniatura"
            registro_processos.registrar(REGISTRO, PROCESSO_DA_OUTRA_COR, "de fora", motivo)
    return ficam


def _oferta_parecida(nome, negada_levanta=False):
    """
    (quanto o nome parece, se é o mesmo nome, a oferta) da busca pelo nome na API, por
    relevância: a de nome igual (ou cortado, ps.nome_na_pagina), senão a de nome mais
    parecido; no empate, a mais relevante. (0, False, {}) sem nenhuma. Com negada_levanta=True,
    a busca que a API nega levanta api_shopee.BuscaNegada em vez de parecer vazia.
    """
    ofertas = asyncio.run(api_shopee.buscar_ofertas_shopee(termo_da_busca(nome), limite=OFERTAS_NA_BUSCA,
                                                           sort_type=1, negada_levanta=negada_levanta))
    notas = [(ps.nome_na_pagina(oferta.get("productName") or "", nome),
              ps.parecido_entre([oferta.get("productName") or ""], nome)[0], -i) for i, oferta in enumerate(ofertas)]
    exato, parecido, melhor = max(notas, default=(False, 0, None))
    return (parecido, exato, ofertas[-melhor]) if melhor is not None else (0, False, {})


def oferta_pelo_nome(nome):
    """
    A oferta da API de afiliado de um produto anexado num vídeo de Ver Produtos (o link é do
    vídeo, não do produto): a busca pelo nome, por relevância, e vale a de nome mais
    parecido, com pelo menos PARECIDO_DA_FOTO% das palavras. {} quando não acha.
    """
    parecido, _exato, oferta = _oferta_parecida(nome)
    return oferta if oferta and parecido >= PARECIDO_DA_FOTO else {}


# O que a busca pelo nome achou para os produtos do Ver Produtos: com o nome igual ao do app,
# parecido ou nada. Antes de a miniatura do Ver Produtos trocar entre as fotos de todos, o
# Claude confere por estes números se a busca acerta o anúncio de cada produto e pergunta de
# novo ao Rafael. Escolha dele (30/10, P105): DECISOES.md, Shopee Vídeo.
PROCESSO_DOS_LINKS_DO_VER_PRODUTOS = "ver produtos: links pelo nome"


def links_do_ver_produtos(nomes, ja_sabidos=()):
    """
    O link de cada produto anexado num vídeo de Ver Produtos, na ordem do post, para o Rafael
    conferir no rascunho, produto por produto: a oferta achada na API pelo nome (a mesma busca
    dos links do Canal Afiliados), em link curto com a etiqueta da Shopee Vídeo, como o dos
    produtos a mais; "" no que a API não acha. ja_sabidos (na ordem de nomes): o link curto do
    produto trocado pelo da loja que paga mais (P57), que vale como veio, sem a busca. Dois
    produtos de nome quase igual que caem no mesmo anúncio: o link fica com o de nome igual ao do
    anúncio (senão, o mais parecido) e o outro fica sem, para nunca mostrar o link de um produto
    no lugar do de outro. O registro conta quantos links vieram com o nome igual ao do app, com o
    nome parecido, da troca e quantos ficaram sem (P105). Pedido do Rafael (29/10, P83):
    DECISOES.md, Shopee Vídeo.
    """
    ja_sabidos = (list(ja_sabidos) + [""] * len(nomes))[:len(nomes)]
    achados = []
    for nome, sabido in zip(nomes, ja_sabidos):
        if sabido:
            achados.append((0, False, {}))
            continue
        try:
            parecido, exato, oferta = _oferta_parecida(nome)
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] O link do produto do Ver Produtos não veio: {type(e).__name__}")
            parecido, exato, oferta = 0, False, {}
        achados.append((parecido, exato, oferta if parecido >= PARECIDO_DA_FOTO else {}))
    links, usados = list(ja_sabidos), set()
    for i in sorted(range(len(achados)), key=lambda i: (not achados[i][1], -achados[i][0])):
        oferta = achados[i][2]
        item, endereco = str(oferta.get("itemId") or ""), oferta.get("productLink") or ""
        if not endereco or (item and item in usados):
            continue
        usados.add(item)
        try:
            links[i] = asyncio.run(api_shopee.converter_link_shopee(endereco, api_shopee.ETIQUETA_SHOPEE_VIDEO,
                                                                   avisar_falha=False)) or endereco
        except Exception:
            links[i] = endereco
    pela_busca = [(link, achado) for link, achado, sabido in zip(links, achados, ja_sabidos) if not sabido]
    iguais = sum(1 for link, (_, exato, _o) in pela_busca if link and exato)
    parecidos = sum(1 for link, (_, exato, _o) in pela_busca if link and not exato)
    da_troca = len(links) - len(pela_busca)
    sem = len(pela_busca) - iguais - parecidos
    if links:
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_LINKS_DO_VER_PRODUTOS,
                                     "todos achados" if not sem else "nenhum achado" if sem == len(links)
                                     else "achados em parte",
                                     f"{iguais} com o nome igual, {parecidos} com o nome parecido, {sem} sem"
                                     + (f", {da_troca} da troca de loja" if da_troca else ""),
                                     ok=True if not sem else None)
    return links


# O que a busca pelo nome deu para a foto do 1º produto do Ver Produtos: sem a foto, o vídeo
# fica de lado, e o registro diz por quê (nenhuma oferta na busca, o nome pouco parecido, com a
# porcentagem, ou a foto que não baixou), só com rótulos e números.
PROCESSO_DA_FOTO_DO_VER_PRODUTOS = "ver produtos: foto pelo nome"


def anuncio_do_ver_produtos(nome):
    """
    {"foto", "nome"} do anúncio do 1º produto anexado num vídeo de Ver Produtos, achado
    pelo nome (a oferta de nome mais parecido, com pelo menos PARECIDO_DA_FOTO% das palavras,
    como em oferta_pelo_nome). {} quando não acha, e foto None quando ela não baixa: o vídeo
    fica de lado (só vídeo editado vai). A IA já conferiu esse produto com o vídeo, e o nome
    fica o do app (o que ela conferiu). A busca que a API nega sobe (api_shopee.BuscaNegada):
    não é do vídeo, que volta mais tarde.
    Escolha do Rafael (25/10, P39): DECISOES.md, Shopee Vídeo.
    """
    try:
        parecido, _exato, oferta = _oferta_parecida(nome, negada_levanta=True)
        if not oferta or parecido < PARECIDO_DA_FOTO:
            registro_processos.registrar(REGISTRO, PROCESSO_DA_FOTO_DO_VER_PRODUTOS,
                                         "nome pouco parecido" if oferta else "nenhuma oferta na busca",
                                         f"{parecido}% das palavras" if oferta else "", ok=False)
            return {}
        foto = ps.baixar_foto(oferta.get("imageUrl") or "")
        registro_processos.registrar(REGISTRO, PROCESSO_DA_FOTO_DO_VER_PRODUTOS,
                                     "achada" if foto else "a foto não baixou", f"{parecido}% das palavras",
                                     ok=bool(foto))
        return {"foto": foto, "nome": nome}
    except api_shopee.BuscaNegada as e:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_FOTO_DO_VER_PRODUTOS, "a busca foi negada pela Shopee",
                                     str(e), ok=False)
        raise
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A foto do produto do Ver Produtos não veio: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DA_FOTO_DO_VER_PRODUTOS, "a busca falhou",
                                     type(e).__name__, ok=False)
        return {}


def _esperar_a_pagina_do_produto(d, voltas=4, a_mais=False):
    """
    Espera a página do produto abrir (uns 12 s), olhando a cada volta o aviso de loja de
    férias, que some em segundos, e a tela do produto esgotado (ps.esgotado). Produto de loja de
    férias não entra no Adicionar Produto do vídeo, mesmo curtido (24/10/2026, o teclado curtido às
    14:25 não estava na lista), e o esgotado não vende: o vídeo fica de lado na hora, antes da galeria
    e do título. O produto a mais (a_mais=True, P59) só fica de fora: devolve False. Página sem
    nenhum dos dois: True.
    """
    for _ in range(voltas):
        pausa(2)
        xml = tela(d)
        de_ferias = ps.loja_de_ferias(d, xml)
        if de_ferias or ps.esgotado(xml):
            como = "produto a mais de fora" if a_mais else "vídeo pulado"
            if de_ferias:
                registro_processos.registrar(REGISTRO, "produto de loja de férias", como, ok=None)
            else:
                registro_processos.registrar(REGISTRO, "produto esgotado", como, ok=None)
            if a_mais:
                return False
            raise Parada(MOTIVO_DE_FERIAS if de_ferias else MOTIVO_DE_ESGOTADO, do_video=True)
    return True


PROCESSO_DO_CRIADOR = "ver produtos: conferência pela foto"
# Os produtos que o criador esconde no "Ver Mais (N)" da lista do Ver Produtos entram como os
# outros (P66): o robô toca no botão e lê os cartões que aparecem, arrastando a lista devagar
# até o "Esconder". Em cada procura do próximo cartão, até VEZES_DO_VER_MAIS toques no botão (a
# lista pode voltar fechada da página do produto) e ROLAGENS_DO_VER_PRODUTOS arrastos. O registro
# conta, só em números, quantos cartões o robô abriu, quantos o botão escondia e os toques e
# arrastos. Escolha do Rafael (28/10, P66): DECISOES.md, Shopee Vídeo.
PROCESSO_DO_VER_MAIS = "ver produtos: ver mais"
VEZES_DO_VER_MAIS = 2
ROLAGENS_DO_VER_PRODUTOS = 6
# O produto curtido pela lista do Ver Produtos, pelo nome do cartão dele na lista: o descurtir do
# fim (descurtir_no_fim) o acha de novo nela. O curtido pelo link guarda o link.
NoVerProdutos = namedtuple("NoVerProdutos", "cartao")


def _achar_cartao(d, procurado, conhecidos, andamento=None):
    """
    O 1º cartão do criador na lista do Ver Produtos cujo nome procurado(nome) aceita (o próximo
    que o robô ainda não abriu, ou o de um produto curtido): (o nome do cartão, onde tocar, a
    tela), ou None quando a lista acabou. Sem ele na tela, toca no "Ver Mais (N)" (os outros
    abrem na mesma lista) e, sem o botão, arrasta a lista devagar, nunca passando do "Esconder"
    nem do "Você Também Pode Gostar" (as recomendações, que não são do vídeo). Sem nada
    conhecido da lista na tela (o título, o Ver Mais, o fim da lista do criador ou um cartão de
    conhecidos, os nomes já vistos nela), os cartões podem ser recomendações: o robô não toca
    nem arrasta, e a lista acabou para ele. andamento (dict) soma os toques no Ver Mais, os
    arrastos e quantos o botão escondia.
    """
    andamento = {} if andamento is None else andamento
    toques = rolagens = 0
    while True:
        xml = tela(d)
        cartoes = ps.cartoes_vinculados(xml)
        if not ps.lista_do_criador_na_tela(xml) and not any(cartao in conhecidos for cartao, _ in cartoes):
            andamento["sem_referencia"] = True
            return None
        for cartao, ponto in cartoes:
            if procurado(cartao):
                return cartao, ponto, xml
        ver_mais = ps.ver_mais_da_lista(xml)
        if ver_mais and toques < VEZES_DO_VER_MAIS:
            if ps.proibido_no_ponto(xml, *ver_mais):
                raise Parada(ps.RECUSA)
            andamento["escondidos"] = max(andamento.get("escondidos", 0), ps.quantos_no_ver_mais(xml))
            ps.limpar_aviso_rapido(d)
            d.click(*ver_mais)
            pausa(4)
            toques += 1
            andamento["ver_mais"] = andamento.get("ver_mais", 0) + 1
            continue
        if ps.fim_da_lista_do_criador(xml) or rolagens >= ROLAGENS_DO_VER_PRODUTOS:
            return None
        ps.rolar_a_lista_devagar(d)
        pausa(3)
        rolagens += 1
        andamento["rolagens"] = andamento.get("rolagens", 0) + 1


def _anotar_o_ver_mais(lidos, andamento):
    """A linha do registro do Ver Mais (PROCESSO_DO_VER_MAIS), só quando a lista tinha o botão ou se perdeu."""
    if not andamento.get("ver_mais") and not andamento.get("sem_referencia"):
        return
    registro_processos.registrar(
        REGISTRO, PROCESSO_DO_VER_MAIS,
        "parou - a lista sem nada conhecido na tela" if andamento.get("sem_referencia") else "lidos",
        f"{len(lidos)} cartão(ões) aberto(s); o Ver Mais escondia {andamento.get('escondidos', 0)}, tocado "
        f"{andamento.get('ver_mais', 0)} vez(es); {andamento.get('rolagens', 0)} arrasto(s)",
        ok=None if andamento.get("sem_referencia") else True)


def _produtos_do_video(d, video, vistos, curtidos=None, variacoes=None, fotos=None):
    """
    Link de vídeo (Ver Produtos): abre o vídeo no celular e, na lista do Ver Produtos (pelo
    "Ver Produtos (N)" ou, com um produto só, pela barra dele), cada produto que o criador
    vinculou, também os do Ver Mais (P66; nunca as recomendações de "Você Também Pode Gostar"),
    até MAXIMO_PRODUTOS_DO_VIDEO: lê o nome na página dele, a IA compara a foto da página com o
    vídeo VEZES_DA_IA vezes, e o confirmado é curtido (curtidos recebe (NoVerProdutos, nome)). O
    mesmo modelo em outra cor ou estampa entra também, e variacoes (lista) recebe (nome, foto)
    dele: a foto vai na miniatura que troca. fotos (dict) recebe a foto da página de cada
    confirmado, para a troca pela loja que paga mais (P57). Devolve os nomes confirmados, os da
    mesma cor primeiro (o 1º dá a foto da edição); nenhum ou vídeo removido: o vídeo fica de lado.
    Decisões do Rafael (23/10; 28/10, P66; 01/11, a outra cor): DECISOES.md, Shopee Vídeo.
    """
    _abrir_ver_produtos(d, video)
    confirmados, de_ferias, de_outra_cor, lidos, andamento = [], 0, [], [], {}
    for _ in range(MAXIMO_PRODUTOS_DO_VIDEO):
        achado = _achar_cartao(d, lambda cartao: cartao not in lidos, lidos, andamento)
        if not achado:
            break
        cartao, ponto, xml = achado
        lidos.append(cartao)
        if ps.proibido_no_ponto(xml, *ponto):
            raise Parada(ps.RECUSA)
        ps.limpar_aviso_rapido(d)
        d.click(*ponto)
        pausa(8)
        xml = tela(d)
        nome = ps.nome_na_pagina_do_produto(xml)
        if ps.loja_de_ferias(d, xml):
            # Não entra no Adicionar Produto do vídeo: fica de fora, como o recusado pela IA.
            registro_processos.registrar(REGISTRO, "produto de loja de férias", "produto do Ver Produtos de fora",
                                         ok=None)
            de_ferias += 1
        elif nome and nome not in confirmados:
            # A foto da página é o anúncio exato que a criadora vinculou: a IA vê o item e a cor,
            # que o nome muitas vezes não diz. Sem ela, o produto fica de fora.
            foto = ps.foto_da_pagina_do_produto(d, xml)
            deste = []
            ok, outra_cor, _ = ps.ia_confere_do_criador(video, nome, foto, deste) if foto else (False, False, "")
            # O mesmo modelo em outra cor fica de fora, como outro produto (P142 1).
            fora_pela_cor = ok and outra_cor and not OUTRA_COR_NOS_PRODUTOS
            registro_processos.registrar(
                REGISTRO, PROCESSO_DO_CRIADOR,
                "de fora - sem a foto da página" if not foto else "de fora - outro produto" if not ok
                else "de fora - outra cor" if fora_pela_cor
                else "outra cor - a foto vai na miniatura" if outra_cor else "mesmo produto",
                ok=True if ok and not fora_pela_cor else None)
            if ok and not fora_pela_cor:
                _conferir_curtida(ps.curtir_na_pagina(d, xml))
                if curtidos is not None:
                    curtidos.append((NoVerProdutos(cartao), nome))
                confirmados.append(nome)
                vistos.extend(deste)
                if fotos is not None:
                    fotos[nome] = foto
                if outra_cor:
                    de_outra_cor.append(nome)
                    if variacoes is not None:
                        variacoes.append((nome, foto))
        d.press("back")
        pausa(4)
    _anotar_o_ver_mais(lidos, andamento)
    if not confirmados:
        raise Parada(MOTIVO_DE_FERIAS if de_ferias else "a IA não confirmou nenhum produto do Ver Produtos",
                     do_video=True)
    # Os da mesma cor do vídeo primeiro: o 1º anexado dá a foto do começo e da miniatura (P39).
    return [n for n in confirmados if n not in de_outra_cor] + [n for n in confirmados if n in de_outra_cor]


def _curtir_de_novo_pelo_ver_produtos(d, video, produtos, curtidos):
    """
    O refazer do rascunho de Ver Produtos editado (P202 1), pelo mesmo caminho do rascunho: os produtos do
    criador (sem link) curtidos de novo na lista do Ver Produtos do vídeo dele, cada um achado pelo nome da
    página (curtidos recebe (NoVerProdutos, nome), para o descurtir do fim); o trocado pela loja que paga
    mais (P57) e o produto a mais, pelo link deles (_curtir_os_produtos). Sem a IA: os produtos já foram
    conferidos no rascunho. Devolve os curtidos, na ordem do post.
    """
    faltam = [p["nome"] for p in produtos if not p["link"]]
    feitos = set()
    if faltam:
        _abrir_ver_produtos(d, video)
        lidos, andamento = [], {}
        while faltam:
            achado = _achar_cartao(d, lambda cartao: cartao not in lidos, lidos, andamento)
            if not achado:
                break
            cartao, ponto, xml = achado
            lidos.append(cartao)
            if ps.proibido_no_ponto(xml, *ponto):
                raise Parada(ps.RECUSA)
            ps.limpar_aviso_rapido(d)
            d.click(*ponto)
            pausa(8)
            xml = tela(d)
            nome = ps.nome_na_pagina_do_produto(xml)
            if nome in faltam:
                _conferir_curtida(ps.curtir_na_pagina(d, xml))
                curtidos.append((NoVerProdutos(cartao), nome))
                faltam.remove(nome)
                feitos.add(nome)
            d.press("back")
            pausa(4)
        _anotar_o_ver_mais(lidos, andamento)
    feitos.update(p["nome"] for p in _curtir_os_produtos(d, video, [p for p in produtos if p["link"]], curtidos))
    return [p for p in produtos if p["nome"] in feitos]


# O link de vídeo que abre o aviso "Vídeo em Análise" da Shopee: o vídeo do criador ainda não
# foi liberado ao público, e a tela não tem o Ver Produtos (Motorola, 02/11/2026).
MOTIVO_EM_ANALISE = "o vídeo do link está em análise na Shopee (ainda não é público)"


def _abrir_ver_produtos(d, video):
    """
    Abre o vídeo do link e a lista do Ver Produtos (pelo "Ver Produtos (N)" ou, com um
    produto só, pela barra dele). Devolve quantos produtos o criador vinculou.
    """
    ir_ao_inicio(d)
    ps.abrir_link(d, video["link"])
    pausa(12)
    xml = tela(d)
    if not ps.video_removido(xml) and not ps.video_em_analise(xml) and not tem(xml, "Ver Produtos"):
        pausa(ESPERA_DO_VER_PRODUTOS)
        xml = tela(d)
    if ps.video_removido(xml):
        raise Parada("o vídeo do link foi removido", do_video=True)
    if ps.video_em_analise(xml):
        raise Parada(MOTIVO_EM_ANALISE, do_video=True)
    if tem(xml, "Ver Produtos"):
        tocar(d, "Ver Produtos", 6)
    else:
        # Vídeo com um produto só: no lugar do Ver Produtos, a barra com o nome dele, que
        # abre a mesma lista.
        barra = ps.barra_dos_produtos(xml)
        if not barra:
            raise Parada(_sem_ver_produtos(xml), do_video=True)
        if ps.proibido_no_ponto(xml, *barra):
            raise Parada(ps.RECUSA)
        d.click(*barra)
        pausa(6)
    quantos = len(ps.produtos_vinculados(tela(d)))
    if not quantos:
        raise Parada("o Ver Produtos não mostrou os produtos do criador", do_video=True)
    return quantos


def _sem_ver_produtos(xml):
    """
    Por que o vídeo não mostrou o Ver Produtos, em texto fixo, que o investigar_robo.yml
    mostra: o link não abriu o player, o player tem o cartão de um produto (com o botão
    de comprar) sem o Ver Produtos nem a barra dos produtos, ou nem isso.
    """
    lista = ps.elementos(xml)
    if not any(el["id"] == PLAYER_DO_VIDEO for el in lista):
        return "o link de vídeo não abriu o vídeo no app (sem o Ver Produtos)"
    if any(ps.texto_proibido(el["texto"]) for el in lista):
        return "o vídeo mostrou o cartão de um produto, sem o Ver Produtos"
    return "o link de vídeo não mostrou o Ver Produtos"


def nome_na_galeria(ident, versao=1):
    """O nome do vídeo do rascunho na galeria do celular; cada versão do Editar ✏️ tem o seu (P192 1)."""
    return f"robo_shopee_video_{ident}.mp4" if versao <= 1 else f"robo_shopee_video_{ident}_v{versao}.mp4"


# O vídeo, o print, as fotos de capa (P75) e as dos recusados de cada rascunho: {id}.mp4, {id}.png,
# {id}_capa_{n}.jpg e {id}_recusado_{n}.jpg; e o que o Editar ✏️ guarda (P192 1): o vídeo original
# ({id}_original.mp4), a foto do anúncio ({id}_foto.jpg), as fotos da miniatura que troca
# ({id}_outra_{n}.jpg) e cada versão refeita, com o print dela ({id}_nova_{n}.mp4 e .png).
ARQUIVO_NO_SERVIDOR = re.compile(r"^(\d+)(?:_(?:capa|recusado|outra)_\d+\.(?:jpg|png|webp)|_foto\.(?:jpg|png|webp)"
                                 r"|_original\.mp4|_nova_\d+\.(?:mp4|png)|\.(?:mp4|png))$")


# --- Os rascunhos no app ---

def abrir_lista_de_rascunhos(d):
    """
    Perfil em Shopee Vídeo → o quadro "Rascunhos: N" (o 1º da grade; só aparece com
    algum rascunho salvo) → a lista, com Selecionar no alto.
    """
    ir_ao_perfil(d)
    if not esperar_na_tela(d, "Rascunhos:", ESPERA_DOS_RASCUNHOS):
        raise Parada(f"o Perfil não tem nenhum rascunho salvo (o quadro Rascunhos não apareceu em "
                     f"{ESPERA_DOS_RASCUNHOS} s)")
    tocar(d, "Rascunhos:", 6)
    if not tem(tela(d), "Selecionar"):
        raise Parada("a lista de rascunhos não abriu")


def quadros_da_lista(xml):
    """
    Os rascunhos da lista, na ordem da tela (linha a linha, da esquerda para a direita):
    os blocos de toque grandes abaixo do alto da tela.
    """
    quadros = [el for el in ps.elementos(xml)
               if el["clicavel"] and el["caixa"][1] > 250
               and el["caixa"][2] - el["caixa"][0] >= 200 and el["caixa"][3] - el["caixa"][1] >= 250]
    return sorted(quadros, key=lambda el: (el["caixa"][1], el["caixa"][0]))


def posicao_no_app(rascunho):
    """
    Onde o rascunho fica na lista do app: a lista vem do mais novo para o mais velho, e
    os rascunhos do robô são os mais novos (o antigo só com o vídeo é o último).
    """
    no_app = sorted(listar(*NO_APP), key=lambda r: (r["no_app_em"] or r["criado_em"], r["id"]), reverse=True)
    return next(i for i, r in enumerate(no_app) if r["id"] == rascunho["id"])


def _forma_do_titulo(titulo):
    """O tamanho do título como o app conta (cada emoji de fora do plano básico vale 2) e quantos emojis desses."""
    return (f"o título tem {len(titulo.encode('utf-16-le')) // 2} no contador do app e "
            f"{sum(ord(c) > 0xFFFF for c in titulo)} emoji(s) de fora do plano básico")


def tirar_os_marcados(d, rascunho):
    """
    No rascunho reaberto para postar, tira da tela final os produtos que o Rafael marcou para
    sair do post (P123), do último para o primeiro (tirar um não muda a posição dos de antes
    dele), pelo X de cada um. O que não sai para o post sem tocar em mais nada: o aprovado tenta
    de novo (P99), e o app, sem salvar, volta a ter todos. Devolve quantos tirou.
    """
    marcados = sorted({n for n in rascunho.get("tirar") or [] if 1 <= n <= len(rascunho["produtos"])}, reverse=True)
    nomes = list(rascunho["produtos"])
    for posicao in marcados:
        ok, motivo = ps.tirar_da_fileira(d, nomes, posicao - 1)
        if not ok:
            registro_processos.registrar(REGISTRO, PROCESSO_DE_TIRAR, "de fora", motivo, ok=False)
            raise Parada(f"não consegui tirar o {posicao}º produto, que você marcou para sair do post: {motivo}")
        nomes.pop(posicao - 1)
    registro_processos.registrar(REGISTRO, PROCESSO_DE_TIRAR, "tirados",
                                 f"{len(marcados)} de {len(rascunho['produtos'])} produtos", ok=True)
    return len(marcados)


def abrir_rascunho(d, rascunho):
    """
    Abre o rascunho e chega à tela final; confere que a legenda é o título dele e que o
    produto anexado é o do vídeo. Não bateu: para sem tocar em nada mais.
    """
    abrir_lista_de_rascunhos(d)
    quadros = quadros_da_lista(tela(d))
    posicao = posicao_no_app(rascunho)
    if posicao >= len(quadros):
        raise Parada(f"a lista de rascunhos tem {len(quadros)}; o rascunho seria o {posicao + 1}º")
    d.click(*ps._centro(quadros[posicao]))
    pausa(10)
    seguir(d, [("@tv_compress", 10, "@et_caption")])
    tela(d)
    # Aqui só a leitura pela acessibilidade, sem a cópia: o Ctrl+A na tela final abre a
    # edição do texto e tira o Postar da tela (Motorola, 23/10/2026). Essa leitura traz
    # ".." no lugar de cada emoji de fora do plano básico; o texto com os emojis já foi
    # conferido pela cópia do campo quando o rascunho foi preparado.
    lida = ps.legenda_lida(d)
    if not (mesma_legenda(lida, rascunho["titulo"])
            or mesma_legenda(lida, ps.como_o_android_le(rascunho["titulo"]))):
        raise Parada("o rascunho aberto não tem o título do aprovado")
    _conferir(ps.conferir_tela_final(d, video_do_rascunho(rascunho)), do_video=False)


def publicar(d, rascunho, agora=None):
    """
    Posta o rascunho aprovado, manda no privado o link do post e comenta no vídeo (P148 2). Antes,
    olha nas Notificações se a conta está suspensa: não se sabe o que o Postar faz com a
    conta suspensa, e o robô não marca como postado o que não foi ao ar. Os produtos que o
    Rafael marcou para sair do post saem antes de tudo (P123), e a tela final é conferida
    só com os que ficam.
    """
    ate = ler_suspensao(d, agora)
    if ate:
        raise Suspensa(ate)
    # O rascunho reaberto tem todos os produtos: o app só guarda o rascunho pelo Salvar, e a
    # volta da tela final do post que não saiu descarta o que o robô mudou nela.
    abrir_rascunho(d, rascunho)
    no_post = com_os_que_ficam(rascunho)
    if no_post is not rascunho:
        tirar_os_marcados(d, rascunho)
        _conferir(ps.conferir_tela_final(d, video_do_rascunho(no_post)), do_video=False)
    _conferir(ps.ajustar_rotulo_de_ia(d, bool(rascunho.get("rotulo_ia"))), do_video=False)
    # O ps.postar desliga a Permitir a reutilização e confere antes do toque (P408 1).
    _conferir(ps.postar(d, video_do_rascunho(no_post)), do_video=False)
    pausa(15)
    atualizar(rascunho["id"], estado="postado", postado_em=_momento(agora),
              **(campos_que_ficam(no_post) if no_post is not rascunho else {}))
    _guardar_os_quadros(no_post, agora)
    # O post anterior que ainda esperava o link deixa de ser o mais novo da grade: o robô não o
    # acharia mais sem confundir com este.
    for anterior in links_esperando(agora):
        if anterior["id"] != rascunho["id"]:
            desistir_do_link(anterior, "outro vídeo foi ao ar antes", agora)
    link = link_do_post(d, ident=rascunho["id"], agora=agora)
    if link:
        atualizar(rascunho["id"], link_post=link)
    else:
        atualizar(rascunho["id"], busca_do_link={"vezes": [_momento(agora)], "fim": ""})
    sairam = len(rascunho["produtos"]) - len(no_post["produtos"])
    avisar("✅ Robô da Shopee Vídeo: postei o vídeo que você aprovou"
           + (f", sem {'os produtos' if sairam > 1 else 'o produto'} que você marcou para sair "
              f"({sairam} de {len(rascunho['produtos'])})" if sairam else "")
           + ".\n\n" + (f"🔗 {link}" if link else AVISO_SEM_O_LINK_AGORA))
    if link:
        levar_ao_canal(no_post, link)
        comentar_depois_do_post(d, rascunho["id"], agora)
    return "rascunho aprovado postado"


def botao_de_compartilhar(xml):
    """
    No player do vídeo (o que tem "Adicionar um comentário"), o ícone de compartilhar
    fica na coluna da direita, sem texto: a descrição é "... video share icon". O Perfil
    tem outro compartilhar, o do perfil, que não serve. None se não achou.
    """
    if not tem(xml, "Adicionar um comentário"):
        return None
    for el in ps.elementos(xml):
        descricao = el["descricao"].casefold()
        if el["clicavel"] and "video" in descricao and "share" in descricao:
            return ps._centro(el)
    return None


PROCESSO_DO_LINK_DO_POST = "link do post"


def link_do_post(d, ident=None, agora=None, titulo=None, busca=1):
    """
    O link do post que acabou de sair: Perfil em Shopee Vídeo → o vídeo mais novo → o
    ícone de compartilhar → Copiar link (mapeado no Motorola em 22/10/2026). Qualquer
    passo que não aparece: sem link (o post saiu do mesmo jeito, e o robô busca de novo nas
    rodadas seguintes, buscar_o_link_de_novo). Nada aqui desfaz a postagem: até a Verificação
    só abre a tela do celular no privado. Com o ident do rascunho, antes de abrir o vídeo
    guarda a marca da capa dele na grade (a medição da capa com chamada, P76). Com o titulo (a
    busca de novo, busca > 1), o vídeo aberto só vale com a legenda do post (legenda_do_post):
    outro vídeo pode ter ido ao ar depois. O registro diz em que passo o link não saiu (rótulos
    fixos), e o caso do que não saiu fica para o checkup do Claude: sem o link, o vídeo não vai ao
    Canal Afiliados nem ganha o comentário.
    """
    def sem_o_link(porque, caso=True):
        registro_processos.registrar(REGISTRO, PROCESSO_DO_LINK_DO_POST, "sem o link",
                                     f"{porque}{f' (na {busca}ª busca)' if busca > 1 else ''}", ok=False,
                                     agora=agora)
        if caso:
            try:
                _guardar_caso(d, "postar" if busca == 1 else "comentar_post", "sem o link",
                              f"link do post: {porque}", ident=ident, agora=agora)
            except Exception as e:
                logger.warning(f"⚠️ [Robô Shopee Vídeo] Caso do link do post não guardado: {type(e).__name__}")
        return ""

    try:
        ir_ao_perfil(d)
        # Na grade do Perfil vêm primeiro o quadro "Rascunhos: N" e os vídeos fixados; o
        # mais novo é o primeiro depois deles.
        quadros = [q for q in quadros_da_lista(tela(d))
                   if not any(tem_texto_no_quadro(d, q, texto) for texto in ("Rascunhos", "Fixado"))]
        if not quadros:
            return sem_o_link("nenhum vídeo na grade do Perfil")
        if ident and not titulo:
            marcar_o_post(d, ident, quadros[0]["caixa"])
        d.click(*ps._centro(quadros[0]))
        pausa(8)
        xml = tela(d)
        if titulo:
            video = interacoes.video_do_feed(xml)
            if not video:
                return sem_o_link("o vídeo mais novo da grade não abriu no player")
            if not legenda_do_post(video["legenda"], titulo):
                return sem_o_link("o vídeo mais novo da grade não é o do post")
        compartilhar = botao_de_compartilhar(xml)
        if not compartilhar:
            return sem_o_link(MOTIVO_DO_POST_EM_ANALISE if ps.video_em_analise(xml)
                              else "sem o botão de compartilhar no vídeo")
        d.click(*compartilhar)
        pausa(4)
        if not tem(tela(d), "Copiar link"):
            return sem_o_link("sem o Copiar link")
        tocar(d, "Copiar link", 3)
        link = ps.link_copiado(d)
        if not link:
            return sem_o_link("o Copiar link não deixou o link copiado")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_LINK_DO_POST, "copiado",
                                     f"na {busca}ª busca" if busca > 1 else "", ok=True, agora=agora)
        return link
    except Verificacao:
        av.abrir_tela(celular=True, verificacao=True)
        return sem_o_link("verificação da Shopee", caso=False)
    except Parada as e:
        return sem_o_link(f"parou em {passo_do_motivo(e.motivo)}")
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Link do post não saiu: {type(e).__name__}")
        return sem_o_link(f"erro ({type(e).__name__})")


def tem_texto_no_quadro(d, quadro, texto):
    return any(ps._dentro(ps._centro(el), quadro["caixa"]) and texto.casefold() in el["texto"].casefold()
               for el in ps.elementos(d.dump_hierarchy()))


# --- As visualizações dos vídeos na grade do Perfil (a medição da capa com chamada) ---
# Escolha do Rafael (29/10, P76): depois de 7 dias com a capa com chamada, o Claude compara as
# visualizações dos vídeos com a chamada com as dos de antes. A grade do Perfil em Shopee Vídeo
# mostra o número embaixo de cada vídeo ("123", "1,2 mil"), mas não diz qual vídeo é qual: no
# post, o robô guarda a marca da capa do vídeo novo (visualizacoes_shopee_video), e uma vez por
# dia, depois da Saúde do Vídeo, acha na grade cada vídeo dele dos últimos
# DIAS_DAS_VISUALIZACOES dias pela marca e anota o número. DECISOES.md, Shopee Vídeo.
DIAS_DAS_VISUALIZACOES = 8
# Os vídeos comparados no painel e no checkup: os postados nestes últimos dias.
DIAS_DA_COMPARACAO = 21
LEITURAS_POR_VIDEO = 12
ROLADAS_DA_GRADE = 6
# Durante o curso (P457 1), a leitura vai junto da Saúde da manhã, em uns 2 min: menos telas, que bastam para os vídeos
# que o Rafael posta à mão, os mais novos da grade.
ROLADAS_NO_CURSO = 3
# Uma vez por semana, fora do curso, a leitura vai até o fim da grade: os vídeos que o Rafael postou à mão antes do robô, os
# que mais venderam, ao lado dos posts do robô (visualizacoes.grade_na_ordem), e quantos estão sem produto, porque a Shopee tira
# o anúncio que acabou (mensagem dele de 25/12/2026, 18h03). As primeiras telas, com a marca de cada capa; daí até o último vídeo
# (contar_ate_o_fim), só a conta, num arrasto maior e sem o print: ele tem mais de mil vídeos, e a leitura que parava na 60ª tela
# contava só os 435 mais novos como se fossem todos ("Mas eu tenho mais de 1000 vídeos postados", 25/12, 19h5x). DECISOES.md, Shopee Vídeo.
ROLADAS_DA_GRADE_INTEIRA = 60
# O arrasto da conta anda 3 fileiras, menos que as 4 que cabem na tela: nenhuma passa sem aparecer inteira.
ARRASTO_DA_CONTA = (0.90, 0.32)
ROLADAS_DA_CONTA = 900
# O app carrega a grade aos pedaços: sem vídeo novo embaixo, a conta espera e tenta de novo antes de dizer que acabou (s).
ESPERAS_DO_FIM_DA_GRADE = (4, 8, 12)
# As capas dos vídeos mais vistos vão num caso, com o lugar de cada um: é como o Claude vê quais são, entre os postados à mão.
CAPAS_DOS_MAIS_VISTOS = 24
DIAS_ENTRE_AS_GRADES_INTEIRAS = 7
PROCESSO_DA_GRADE = "vídeos no Perfil"
# A capa do vídeo novo pode demorar a carregar na grade: até tantas tentativas, com a pausa entre elas.
TENTATIVAS_DA_MARCA, PAUSA_DA_MARCA = 3, 4
# Quadro cortado pela beirada da tela (mais baixo que isto do mais alto) fica para a próxima rolada.
QUADRO_INTEIRO = 0.9
PROCESSO_DAS_VISUALIZACOES = "visualizações na grade do perfil"
# Nenhum vídeo do robô casou com a grade (00:39 de 09/11: 0 de 36, com 31 de 32 na véspera): o
# registro diz o que a grade mostrou (os quadros, os com o número, os com a capa carregada e a
# marca mais perto) e o caso guarda a tela, para achar a causa.
MOTIVO_DAS_VISUALIZACOES = "as capas dos posts não casaram com a grade do Perfil"
# O 1º quadro do vídeo vai com a capa da grade, e o resto da abertura com a do vídeo aberto
# (P129): na grade do post, a faixa da frase de um lado ao outro do quadro diz que o app
# usou o 1º quadro; a faixa só no meio, que pegou outro quadro da abertura (aí a grade mostra a
# do vídeo aberto, mais estreita).
LADOS_DA_CAPA = {True: "o 1º quadro na grade (a faixa de lado a lado)",
                 False: "outro quadro na grade (a faixa só no meio)"}
COR_NA_CAPA = "na cor do produto"
# A faixa que não aparece na grade (checkup de 11/11: o post das 21:37, o 1º de um rascunho feito
# depois da P204 1, sem a causa no registro): a capa pode ainda estar carregando, e o robô olha de
# novo; sem ela no fim, o registro diz quanto do quadro tem a cor da faixa, e o caso guarda o print da
# grade e os quadros do vídeo para o checkup do Claude.
MOTIVO_DA_CAPA_SEM_A_FAIXA = "a faixa da capa não apareceu na grade do Perfil"


def parte_na_cor(imagem, caixa, cor):
    """Quanto da caixa (x1, y1, x2, y2) da imagem do PIL tem a cor (até TOLERANCIA_DO_LARANJA), de 0 a 1."""
    import numpy
    pontos = numpy.asarray(imagem.convert("RGB").crop(caixa), dtype=numpy.int16)
    if not pontos.size:
        return 0.0
    perto = numpy.abs(pontos - numpy.array(cor, dtype=numpy.int16)).sum(axis=2) <= edicao_video.TOLERANCIA_DO_LARANJA
    return float(perto.mean())


def marcar_o_post(d, ident, caixa):
    """
    Guarda no rascunho a marca da capa do vídeo que acabou de ir ao ar (o quadro da grade em
    caixa). Sem a marca (a capa não carregou, o print falhou), o vídeo fica fora da medição, e o
    checkup conta. Com a capa com a frase (P125), o registro diz se a faixa da frase chegou à grade
    e se a grade pegou o 1º quadro do vídeo (P129); sem a faixa, o robô olha de novo, e o que
    continuar sem ela guarda o caso. Nada aqui segura o post nem o link.
    """
    try:
        rascunho = pegar(ident) or {}
        chamada = bool(rascunho.get("chamada"))
        # A faixa vai na cor que a edição usou: a do produto (P159 2) ou a do lugar dela (P173, P174 3).
        cor = edicao_video.cor_guardada(rascunho.get("cor")) if chamada else None
        vista = None
        for tentativa in range(TENTATIVAS_DA_MARCA):
            if tentativa:
                pausa(PAUSA_DA_MARCA)
            imagem = d.screenshot()
            marca = visualizacoes.marca_da_capa(imagem, caixa)
            if not marca:
                continue
            faixa = faixa_da_capa(imagem, caixa, cor) if chamada else None
            vista = (imagem, marca, faixa)
            if faixa or not chamada:
                break
        if not vista:
            return None
        imagem, marca, faixa = vista
        atualizar(ident, marca=marca)
        if chamada:
            lados = edicao_video.faixa_nos_lados(imagem, caixa, cor) if faixa else None
            # O registro diz também se a faixa procurada era a da cor do produto ou a de
            # sempre: o checkup separa a 1ª capa colorida que chega à grade.
            partes = [LADOS_DA_CAPA.get(lados, ""), COR_NA_CAPA if cor else ""]
            if not faixa:
                na_cor = parte_na_cor(imagem, caixa, cor or edicao_video.LARANJA_DA_SHOPEE)
                partes.append(f"{round(100 * na_cor)}% do quadro na cor da faixa")
            registro_processos.registrar(REGISTRO, PROCESSO_DA_CAPA,
                                         "no post com a faixa" if faixa else "no post sem a faixa",
                                         "; ".join(filter(None, partes)), ok=bool(faixa))
            diferenca = diferenca_da_cor(imagem, faixa, cor or edicao_video.LARANJA_DA_SHOPEE) if faixa else None
            if diferenca is not None:
                registro_processos.registrar(REGISTRO, PROCESSO_DA_COR_DA_CAPA,
                                             faixa_da_diferenca_da_cor(diferenca))
            if not faixa:
                _guardar_caso(d, "postar", "capa sem a faixa", MOTIVO_DA_CAPA_SEM_A_FAIXA, ident=ident)
        return marca
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A marca da capa do post não saiu: {type(e).__name__}")
    return None


# O vídeo com produto tem uma sacolinha no canto de cima, à direita, da capa na grade; o sem produto, não (as telas do Motorola,
# 25/12/2026). Ela é um desenho pequeno e quadrado, sem texto: só a árvore crua da tela a mostra.
LADO_DA_SACOLINHA = (40, 100)
_NUMERO_NA_GRADE = re.compile(r"\bvideo (\d+)$")


def _sacolinhas(xml):
    """O centro de cada desenho pequeno e quadrado da tela: as sacolinhas da grade estão entre eles."""
    try:
        nos = ET.fromstring(xml).iter("node")
    except (ET.ParseError, TypeError):
        return []
    menor, maior = LADO_DA_SACOLINHA
    caixas = [ps._limites(no) for no in nos if no.get("class", "").endswith("ImageView")]
    return [((x1 + x2) // 2, (y1 + y2) // 2) for x1, y1, x2, y2 in filter(None, caixas)
            if menor <= x2 - x1 <= maior and menor <= y2 - y1 <= maior]


def quadros_da_grade(xml):
    """
    Os vídeos da grade do Perfil que estão inteiros na tela, na ordem dela, sem o quadro
    "Rascunhos: N": [{"caixa", "fixado", "vistas", "produto", "numero"}], vistas o número embaixo do quadro (None
    quando ele não aparece), produto se a capa tem a sacolinha e numero o lugar do vídeo na grade inteira, que o app dá
    (None sem ele).
    """
    textos = [el for el in (ps.elementos(xml) if xml else []) if el["texto"].strip()]
    sacolinhas = _sacolinhas(xml)
    quadros = []
    for quadro in quadros_da_lista(xml):
        dentro = [el for el in textos if ps._dentro(ps._centro(el), quadro["caixa"])]
        if any(ps._normal(el["texto"]).startswith("rascunhos") for el in dentro):
            continue
        numeros = [interacoes.contagem(el["texto"]) for el in dentro if ps._normal(el["texto"]) != "fixado"]
        numeros = [n for n in numeros if n is not None]
        x1, y1, x2, y2 = quadro["caixa"]
        canto = (x2 - (x2 - x1) * 0.34, y1, x2, y1 + (y2 - y1) * 0.25)
        lugar = _NUMERO_NA_GRADE.search(quadro["descricao"] or "")
        quadros.append({"caixa": quadro["caixa"], "fixado": any(ps._normal(el["texto"]) == "fixado" for el in dentro),
                        "vistas": numeros[-1] if numeros else None, "produto": any(ps._dentro(s, canto) for s in sacolinhas),
                        "numero": int(lugar.group(1)) if lugar else None})
    altura = max((q["caixa"][3] - q["caixa"][1] for q in quadros), default=0)
    return [q for q in quadros if q["caixa"][3] - q["caixa"][1] >= altura * QUADRO_INTEIRO]


def grade_inteira_pendente(agora=None):
    """A leitura até o fim da grade passou de DIAS_ENTRE_AS_GRADES_INTEIRAS dias, ou nunca foi feita?"""
    limite = _momento(agora_br(agora) - timedelta(days=DIAS_ENTRE_AS_GRADES_INTEIRAS))
    return (ler_estado().get("grade_inteira_em") or "") < limite


def _por_na_conta(vistos, quadros):
    """Os quadros da tela em vistos ({o lugar na grade: o quadro}), sem perder o número de visualizações já lido."""
    for quadro in quadros:
        lugar = quadro["numero"]
        if lugar is not None and (quadro["vistas"] is not None or lugar not in vistos):
            vistos[lugar] = quadro


def _guardar_as_capas(d, quadros, capas):
    """As capas da tela que estão entre as CAPAS_DOS_MAIS_VISTOS de maior número até aqui: capas {o lugar: (as visualizações, a imagem)}."""
    piso = sorted((vistas for vistas, _capa in capas.values()), reverse=True)[:CAPAS_DOS_MAIS_VISTOS]
    piso = piso[-1] if len(piso) == CAPAS_DOS_MAIS_VISTOS else 0
    novas = [q for q in quadros if q["numero"] is not None and q["numero"] not in capas and (q["vistas"] or 0) > piso]
    if novas:
        pausa(1)
        imagem = d.screenshot().convert("RGB")
        capas.update({q["numero"]: (q["vistas"], imagem.crop(q["caixa"])) for q in novas})


def contar_ate_o_fim(d, vistos, capas=None, parar_em=None):
    """
    Desce a grade do Perfil, de onde ela está, até o último vídeo (ou até o do lugar parar_em entrar na tela), e põe em vistos {o
    lugar na grade: o quadro (se tem a sacolinha, se é fixado e as visualizações)}. capas (um dicionário): recebe as capas dos mais
    vistos. True quando chegou ao fim ou ao parar_em; False quando parou no limite das roladas.
    """
    largura, altura = d.window_size()
    de, ate = (int(altura * parte) for parte in ARRASTO_DA_CONTA)
    esperas = 0
    for _rolada in range(ROLADAS_DA_CONTA):
        ultimo = max(vistos, default=-1)
        d.swipe(largura // 2, de, largura // 2, ate, 0.4)
        pausa(0)
        quadros = quadros_da_grade(tela(d))
        _por_na_conta(vistos, quadros)
        if capas is not None:
            _guardar_as_capas(d, quadros, capas)
        if parar_em in vistos:
            return True
        if max(vistos, default=-1) > ultimo:
            esperas = 0
        elif esperas == len(ESPERAS_DO_FIM_DA_GRADE):
            return True
        else:
            pausa(ESPERAS_DO_FIM_DA_GRADE[esperas])
            esperas += 1
    return False


def contar_os_videos(d, agora=None):
    """
    Só a conta, do primeiro ao último vídeo do Perfil (o passo grade:contar do explorar): quantos têm produto e quantos não têm, com
    as visualizações de cada um guardadas e as capas dos mais vistos num caso, para o Claude escolher os fixados e os que merecem um
    vídeo novo. Devolve visualizacoes.conta_dos_produtos().
    """
    ir_ao_perfil(d)
    quadros = quadros_da_grade(tela(d))
    if not quadros:
        raise Parada("a grade do Perfil não apareceu")
    vistos, capas = {}, {}
    _por_na_conta(vistos, quadros)
    _guardar_as_capas(d, quadros, capas)
    fim = contar_ate_o_fim(d, vistos, capas)
    visualizacoes.guardar_a_conta_dos_produtos(vistos, _momento(agora), fim)
    _guardar_o_caso_das_capas(vistos, capas)
    return visualizacoes.conta_dos_produtos()


def _guardar_o_caso_das_capas(vistos, capas):
    """As CAPAS_DOS_MAIS_VISTOS de maior número numa folha, com o lugar na grade em cima de cada uma, num caso para o Claude ver."""
    from PIL import Image, ImageDraw
    pasta = casos_robo.guardar(None, "perfil", "para olhar", "as capas dos vídeos mais vistos do Perfil, para o Claude ver", passo="grade")
    escolhidos = sorted(capas, key=lambda lugar: -capas[lugar][0])[:CAPAS_DOS_MAIS_VISTOS]
    if not pasta or not escolhidos:
        return
    largura, altura, colunas = 300, 440, 6
    folha = Image.new("RGB", (largura * colunas, altura * -(-len(escolhidos) // colunas)), "white")
    for i, lugar in enumerate(escolhidos):
        capa = capas[lugar][1]
        x, y = largura * (i % colunas), altura * (i // colunas)
        folha.paste(capa.resize((largura - 10, min(altura - 34, round(capa.height * (largura - 10) / capa.width)))), (x, y + 30))
        ImageDraw.Draw(folha).text((x + 4, y + 8), f"lugar {lugar} | {capas[lugar][0]} vistas | "
                                   + ("com produto" if vistos[lugar]["produto"] else "SEM produto"), fill="black")
    folha.save(os.path.join(pasta, "capas.jpg"), quality=85)


def anotar_visualizacoes(d, agora=None, no_curso=False, inteira=None):
    """
    No Perfil, acha na grade, pela marca, cada vídeo que o robô postou nos últimos
    DIAS_DAS_VISUALIZACOES dias e anota as visualizações dele no rascunho (vistas). Rola a
    grade até ROLADAS_DA_GRADE vezes, até achar todos ou chegar ao fim. Na primeira tela, anota
    também as dos fixados (P300 1). Todos os vídeos lidos, também os que o Rafael postou à mão, ficam na grade do dia
    (_guardar_a_grade_do_dia, P457 1). no_curso: a leitura junto da Saúde da manhã, com o robô pausado pelo curso, que
    olha ROLADAS_NO_CURSO telas a mais mesmo sem nenhum post do robô. Fora do curso, uma vez por semana, vai até o fim da
    grade (grade_inteira_pendente), e também com inteira=True, o passo grade do explorar. Devolve (achados, procurados).
    """
    limite = _momento(agora_br(agora) - timedelta(days=DIAS_DAS_VISUALIZACOES))
    procurados = sorted((r for r in listar("postado") if r.get("marca") and (r["postado_em"] or "") >= limite),
                        key=lambda r: (r["postado_em"], r["id"]), reverse=True)
    mandados = assistente.para_achar_na_grade(agora)
    if not procurados and not mandados and not no_curso and not inteira:
        return 0, 0
    if inteira is None:
        inteira = not no_curso and grade_inteira_pendente(agora)
    ir_ao_perfil(d)
    achados, vistos, anterior, todos, com_produto = {}, set(), None, [], {}
    roladas = ROLADAS_NO_CURSO if no_curso else ROLADAS_DA_GRADE_INTEIRA if inteira else ROLADAS_DA_GRADE
    for rolada in range(roladas + 1):
        if rolada:
            ps.rolar(d)
            pausa(4)
        caixas = quadros_da_grade(tela(d))
        # Sem nenhuma capa carregada na tela (os quadros ainda cinza), espera e tira o print de
        # novo, como no post (marcar_o_post).
        for tentativa in range(TENTATIVAS_DA_MARCA):
            if tentativa:
                pausa(PAUSA_DA_MARCA)
            imagem = d.screenshot()
            quadros = [(visualizacoes.marca_da_capa(imagem, q["caixa"]), q["vistas"]) for q in caixas]
            if not quadros or any(marca for marca, _vistas in quadros):
                break
        if not rolada:
            # Os fixados ficam no começo da grade (P300 1).
            _anotar_os_fixados_da_grade(d, caixas, [marca for marca, _vistas in quadros], agora)
        # O quadro que já apareceu antes da rolada não conta de novo.
        novos = [q for q in quadros if q not in vistos]
        vistos.update(quadros)
        todos += visualizacoes.sem_repetir([(marca, vistas, q["fixado"], q["produto"])
                                            for (marca, vistas), q in zip(quadros, caixas)], todos)
        _por_na_conta(com_produto, caixas)
        faltam = [(r["id"], r["marca"]) for r in procurados if r["id"] not in achados]
        achados.update(visualizacoes.casar(novos, faltam))
        if quadros == anterior or (procurados and not no_curso and not inteira and len(achados) == len(procurados)):
            break
        anterior = quadros
    momento = _momento(agora)
    _guardar_a_grade_do_dia(todos, mandados, momento)
    if inteira:
        visualizacoes.guardar_a_conta_dos_produtos(com_produto, momento, contar_ate_o_fim(d, com_produto))
    if inteira and todos:
        gravar_estado(grade_inteira_em=momento)
    if not procurados:
        return 0, 0
    for rascunho in procurados:
        if rascunho["id"] in achados:
            leituras = (rascunho.get("vistas") or []) + [[momento, achados[rascunho["id"]]]]
            atualizar(rascunho["id"], vistas=leituras[-LEITURAS_POR_VIDEO:])
    detalhe = f"{len(achados)} de {len(procurados)} vídeo(s)"
    if not achados:
        detalhe += _o_que_a_grade_mostrou(vistos, procurados)
        _guardar_caso(d, "visualizacoes", "nenhum achado", MOTIVO_DAS_VISUALIZACOES, agora=agora)
    registro_processos.registrar(REGISTRO, PROCESSO_DAS_VISUALIZACOES, "lidas", detalhe, ok=bool(achados))
    return len(achados), len(procurados)


# De tempo em tempo, os vídeos do Perfil abertos dentro do app, como quem o visita vê: "Eu gostaria q de tempo em tempo vc tbm
# verifique alguns vídeos aleatórios que estão sendo postados no meu perfil" (o Rafael, 25/12/2026, 18h04). O 1º é um dos mais novos,
# e os outros, mais para baixo, ao acaso. Só olha: o único toque é na capa, para abrir. As folhas vão num caso, para o Claude ver a
# legenda e os textos por baixo dos ícones, da busca e do cartão do produto. DECISOES.md, Shopee Vídeo.
VIDEOS_PARA_OLHAR = 3
PRINTS_DO_VIDEO = (1.5, 2.5, 3.0, 3.5)      # a espera antes de cada print do vídeo aberto (s)
TELAS_ENTRE_OS_VIDEOS = (2, 8)
ROTULO_DE_IA_NO_VIDEO = "identificado como conteúdo gerado por ia"


def _abrir_um_da_grade(d, sorteio, do_comeco):
    """Toca na capa de um vídeo da tela da grade, ao acaso (do_comeco: um dos mais novos, fora os fixados). Devolve o quadro."""
    quadros = [q for q in quadros_da_grade(tela(d)) if not (do_comeco and q["fixado"])]
    if not quadros:
        raise Parada("a grade do Perfil não apareceu")
    quadro = sorteio.choice(quadros)
    ponto = ps._centro(quadro)
    if ps.proibido_no_ponto(tela(d), *ponto):
        raise Parada("há um botão proibido em cima da capa do vídeo")
    d.click(*ponto)
    pausa(3)
    return quadro


def _o_video_aberto(xml):
    """O que a tela do vídeo aberto diz dele: {"produto", "comentarios", "rotulo_de_ia"}; None sem o player."""
    lista = ps.elementos(xml)
    if not any(el["id"].startswith("rn_vod_player_view") for el in lista):
        return None
    balao = next((el for el in lista if el["descricao"].startswith("click video comment")), None)
    numeros = [interacoes.contagem(el["texto"]) for el in lista if balao and el["texto"] and ps._dentro(ps._centro(el), balao["caixa"])]
    return {"produto": any(el["descricao"].endswith("video product icon") for el in lista),
            "comentarios": next((n for n in numeros if n is not None), 0),
            "rotulo_de_ia": any(ps._normal(el["texto"]).startswith(ROTULO_DE_IA_NO_VIDEO) for el in lista)}


def olhar_videos_do_perfil(d, quantos=VIDEOS_PARA_OLHAR, sorteio=random):
    """
    Abre alguns vídeos do Perfil dentro do app e guarda num caso, de cada um, os prints em alguns momentos e o que a tela diz: as
    visualizações, se tem o produto, os comentários e o Rótulo de IA. Devolve [o que cada um mostrou].
    """
    from PIL import Image
    ir_ao_perfil(d)
    olhados, folhas = [], []
    for i in range(quantos):
        if i:
            for _ in range(sorteio.randint(*TELAS_ENTRE_OS_VIDEOS)):
                ps.rolar(d)
                pausa(1.5)
            pausa(2)
        quadro = _abrir_um_da_grade(d, sorteio, do_comeco=not i)
        visto = _o_video_aberto(tela(d))
        if visto is None:
            raise Parada("o vídeo da grade não abriu")
        prints = []
        for espera in PRINTS_DO_VIDEO:
            pausa(espera)
            print_ = d.screenshot().convert("RGB")
            prints.append(print_.resize((540, round(print_.height * 540 / print_.width))))
        folha = Image.new("RGB", (sum(p.width for p in prints), max(p.height for p in prints)))
        for lugar, print_ in enumerate(prints):
            folha.paste(print_, (sum(p.width for p in prints[:lugar]), 0))
        folhas.append(folha)
        olhados.append(dict(visto, numero=quadro["numero"], vistas=quadro["vistas"], fixado=quadro["fixado"],
                            sacolinha=quadro["produto"]))
        d.press("back")
        pausa(3)
    pasta = casos_robo.guardar(None, "perfil", "para olhar", "vídeos do Perfil abertos no app, para o Claude ver", passo="perfil")
    if pasta:
        for numero, folha in enumerate(folhas, 1):
            folha.save(os.path.join(pasta, f"video_{numero}.jpg"), quality=85)
        with open(os.path.join(pasta, "videos.json"), "w", encoding="utf-8") as arquivo:
            json.dump(olhados, arquivo, ensure_ascii=False, indent=1)
    return olhados


def _guardar_a_grade_do_dia(quadros, mandados, momento):
    """
    Os vídeos lidos na grade do Perfil, com as visualizações do dia, e os que o modo assistente mandou ao Rafael achados
    entre eles pela capa (P457 1): é como se sabe o que ele postou sem o Postei ✅. Só números no registro. Erro aqui não
    segura a leitura dos posts do robô.
    """
    try:
        lida = visualizacoes.guardar_a_grade(quadros, mandados, momento)
        sem_postei = assistente.anotar_na_grade(lida["dele"], momento)
        novos = "a 1ª leitura" if lida["novos"] is None else f"{lida['novos']} novo(s)"
        registro_processos.registrar(REGISTRO, PROCESSO_DA_GRADE, "lidos" if quadros else "nenhum na tela",
                                     f"{lida['videos']} vídeo(s), {novos}; {len(lida['dele'])} dos mandados a ele, "
                                     f"{sem_postei} sem o Postei", ok=bool(quadros))
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A grade do dia não ficou guardada: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DA_GRADE, f"erro ({type(e).__name__})", ok=False)


def _o_que_a_grade_mostrou(vistos, procurados):
    """
    Para o registro da leitura que não achou nenhum vídeo (MOTIVO_DAS_VISUALIZACOES): quantos
    quadros a grade mostrou, quantos com o número, quantos com a capa carregada e a marca mais
    perto de uma dos posts (casa até visualizacoes.MARCA_PARECIDA). Só números.
    """
    com_numero = sum(1 for _marca, vistas in vistos if vistas is not None)
    com_capa = [marca for marca, _vistas in vistos if marca]
    distancias = [visualizacoes.diferenca(marca, r["marca"]) for marca in com_capa for r in procurados]
    perto = (f", a marca mais perto: {min(distancias)} (casa até {visualizacoes.MARCA_PARECIDA})"
             if distancias else "")
    return (f"; na grade: {len(vistos)} quadro(s), {com_numero} com o número, {len(com_capa)} com a capa"
            + perto)


def _anotar_visualizacoes_junto(d, agora=None, no_curso=False):
    """As visualizações lidas depois da Saúde do Vídeo (no_curso, também com o robô pausado): erro aqui não derruba a rodada."""
    try:
        achados, procurados = anotar_visualizacoes(d, agora, no_curso)
        if procurados:
            logger.info(f"📈 [Robô Shopee Vídeo] Visualizações: achei {achados} de {procurados} vídeo(s) na grade.")
    except (Parada, Verificacao) as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não li as visualizações: {ps.mascarar(getattr(e, 'motivo', ''))}")
        registro_processos.registrar(REGISTRO, PROCESSO_DAS_VISUALIZACOES, "parou", ok=False)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao ler as visualizações: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DAS_VISUALIZACOES, f"erro ({type(e).__name__})", ok=False)


# --- O cupom do dia exclusivo para vídeo (P313 1) ---
# A Shopee põe na carteira dos compradores cupons de frete grátis EXCLUSIVO PARA VÍDEO, sem valor mínimo, que só valem
# na compra feita pelo vídeo, em lotes de alguns dias (em 26/11, um até 29/11 e outro que começava à noite). Uma
# vez por dia, de passagem depois da Saúde do Vídeo, o robô lê a lista em Meus Cupons (Eu → Minha carteira → Cupons),
# só lendo: rola até o fim e nunca toca em Usar, Usar depois, Inserir código, Ganhe mais cupons nem Histórico. Cada
# lote do frete grátis exclusivo para vídeo e sem valor mínimo fica guardado com a janela em que vale
# (CHAVE_DO_CUPOM_DO_VIDEO; ps.janela_do_cupom), e, enquanto um deles vale, a IA usa o cupom na chamada do vídeo (a
# caixa vermelha) e no comentário de depois do post, sem prometer mais do que o cupom diz (cupom_do_video). Escolha do
# Rafael (26/11/2026, P313 1): DECISOES.md, Shopee Vídeo.
CAMINHO_DE_MEUS_CUPONS = [("Eu", 6, "Minha carteira"), ("Cupons", 6, "Meus Cupons")]
CHAVE_DO_CUPOM_DO_VIDEO = "shopee_video_cupom_do_video"
PROCESSO_DA_LEITURA_DOS_CUPONS = "cupom do vídeo: leitura de Meus Cupons"
PROCESSO_DO_CUPOM_NO_COMENTARIO = "cupom do vídeo: comentário do post"
ROLADAS_EM_MEUS_CUPONS = 25
ESPERA_DE_MEUS_CUPONS = 12
# O cupom como a IA o recebe: o que o cartão diz, sem nada a mais.
CUPOM_DO_VIDEO = "o cupom de frete grátis da Shopee exclusivo para a compra feita pelo vídeo, sem valor mínimo"
MOTIVO_SEM_MEUS_CUPONS = "a lista de Meus Cupons não apareceu na tela"


def cupom_do_dia_pendente(agora=None):
    """O robô ainda não tentou ler a lista de Meus Cupons hoje (uma vez por dia)?"""
    tentado = (db.ler_config(CHAVE_DO_CUPOM_DO_VIDEO, {}) or {}).get("tentado_em") or ""
    return not tentado.startswith(agora_br(agora).strftime("%Y-%m-%d"))


def cupom_do_video(agora=None):
    """
    O cupom do vídeo para a IA (CUPOM_DO_VIDEO) quando um lote dele vale agora, pela última leitura de Meus Cupons;
    "" sem ele.
    """
    momento = _momento(agora)
    lotes = (db.ler_config(CHAVE_DO_CUPOM_DO_VIDEO, {}) or {}).get("lotes") or []
    return CUPOM_DO_VIDEO if any((lote.get("de") or "") <= momento <= (lote.get("ate") or "") for lote in lotes) else ""


def _esperar_os_cartoes(d):
    """A tela de Meus Cupons com os cartões (a lista carrega pela rede): relê a cada 2 s, por ESPERA_DE_MEUS_CUPONS."""
    xml = tela(d)
    for _ in range(ESPERA_DE_MEUS_CUPONS // 2):
        if ps.cartoes_de_cupom(ps.elementos(xml)):
            break
        pausa(2)
        xml = tela(d)
    return xml


def ler_meus_cupons(d):
    """
    Lê a lista de Meus Cupons, só lendo: abre pelo CAMINHO_DE_MEUS_CUPONS e rola até o fim (até ROLADAS_EM_MEUS_CUPONS
    vezes, parando quando a tela não traz cartão nem pedaço novo). Devolve os cartões lidos ({N: pedaços},
    ps.cartoes_de_cupom); o do cupom do vídeo com valor e mínimo leva também "restricao", pelas Condições dele
    (P360 1: _condicoes_na_tela). Sem a lista na tela, para (Parada).
    """
    ir_ao_inicio(d)
    seguir(d, CAMINHO_DE_MEUS_CUPONS)
    xml = _esperar_os_cartoes(d)
    cartoes = {}
    for vez in range(ROLADAS_EM_MEUS_CUPONS + 1):
        lista = ps.elementos(xml)
        if not ps.na_tela_de_meus_cupons(lista):
            raise Parada(MOTIVO_SEM_MEUS_CUPONS)
        antes = json.dumps(cartoes, sort_keys=True)
        for numero, pedacos in ps.cartoes_de_cupom(lista).items():
            for campo, texto in pedacos.items():
                cartoes.setdefault(numero, {}).setdefault(campo, texto)
        sem_novidade = vez and json.dumps(cartoes, sort_keys=True) == antes
        # As Condições também na última tela: o cartão que só apareceu inteiro nela.
        _condicoes_na_tela(d, xml, cartoes)
        if sem_novidade:
            break
        ps.rolar(d)
        pausa(2)
        xml = tela(d)
    return cartoes


# --- As Condições do cupom do vídeo com valor e mínimo (P360 1) ---
# Na mesma leitura do dia de Meus Cupons, o robô abre as Condições de cada cupom do vídeo com valor e mínimo, só lendo
# (ps.ponto_das_condicoes: o toque no texto Condições do cartão; a página Detalhes do Cupom é lida rolando até a seção
# seguinte aparecer, e a tecla voltar devolve a lista na mesma altura; o Usar Cupom e o Saiba mais nunca se tocam).
# Com restrição de produtos, lojas ou categorias (ps.restricao_do_cupom), o lote fica "restrito": os textos falam do
# cupom sem o preço com ele (cupons_para_a_ia, linha_do_cupom_no_canal); sem restrição, como antes. Escolha do Rafael
# (04/12/2026, P360 1): DECISOES.md, Shopee Vídeo.
CONDICOES_POR_LEITURA = 4
ESPERA_DAS_CONDICOES = 10
ROLADAS_NAS_CONDICOES = 3


def _voltar_a_meus_cupons(d):
    """De volta à lista de Meus Cupons pela tecla voltar, até 3 vezes; Parada sem ela."""
    for _ in range(3):
        if ps.na_tela_de_meus_cupons(ps.elementos(tela(d))):
            return
        d.press("back")
        pausa(2)
    if not ps.na_tela_de_meus_cupons(ps.elementos(tela(d))):
        raise Parada(MOTIVO_SEM_MEUS_CUPONS)


def _ler_as_condicoes(d, xml, ponto):
    """
    As Condições de um cartão de Meus Cupons, só lendo: o toque no texto Condições, a seção lida rolando a página dos
    detalhes até a seção seguinte aparecer (até ROLADAS_NAS_CONDICOES vezes) e a volta à lista. Devolve o que elas
    dizem dos produtos (ps.restricao_do_cupom) ou None sem a seção (a página que não abriu ou não carregou).
    """
    _tocar_no_ponto(d, xml, ponto, 3)
    textos, itens, acabou = [], [], False
    for _ in range(ESPERA_DAS_CONDICOES // 2):
        lista = ps.elementos(tela(d))
        if ps.na_tela_dos_detalhes_do_cupom(lista) and any(
                texto in ps.SECOES_DOS_DETALHES_DO_CUPOM for texto in ps.textos_dos_detalhes_do_cupom(lista)):
            break
        pausa(2)
    else:
        _voltar_a_meus_cupons(d)
        return None
    for vez in range(ROLADAS_NAS_CONDICOES + 1):
        if not ps.na_tela_dos_detalhes_do_cupom(lista):
            break
        novos = [texto for texto in ps.textos_dos_detalhes_do_cupom(lista) if texto not in textos]
        textos += novos
        itens, acabou = ps.condicoes_do_cupom(textos)
        if acabou or (vez and not novos) or vez == ROLADAS_NAS_CONDICOES:
            break
        ps.rolar(d)
        pausa(2)
        lista = ps.elementos(tela(d))
    _voltar_a_meus_cupons(d)
    return ps.restricao_do_cupom(itens) if itens or acabou else None


def _condicoes_na_tela(d, xml, cartoes):
    """
    As Condições dos cartões do cupom do vídeo com valor e mínimo que estão na tela e ainda não foram lidas (até
    CONDICOES_POR_LEITURA na leitura do dia): cada uma fica no cartão ("restricao"; None quando não deu para ler).
    """
    lista = ps.elementos(xml)
    for numero, cartao in cartoes.items():
        lidas = sum("restricao" in c for c in cartoes.values())
        if ("restricao" in cartao or lidas >= CONDICOES_POR_LEITURA or cartao.get("selo") != ps.SELO_DO_VIDEO
                or not ps.desconto_e_minimo(cartao)):
            continue
        ponto = ps.ponto_das_condicoes(lista, numero)
        if ponto:
            cartao["restricao"] = _ler_as_condicoes(d, xml, ponto)
            xml = _voltar_ao_cartao(d, numero)
            lista = ps.elementos(xml)


def _voltar_ao_cartao(d, numero):
    """
    A lista de Meus Cupons na altura do cartão N depois das Condições dele: a volta deixa a lista onde estava, e, se ela
    voltar ao alto, o robô rola até o cartão, para a leitura seguir dele. Devolve a tela; Parada sem o cartão.
    """
    for vez in range(ROLADAS_EM_MEUS_CUPONS + 1):
        xml = tela(d)
        if any(el["id"] == ps.CARTAO_DO_CUPOM + numero for el in ps.elementos(xml)):
            return xml
        if vez < ROLADAS_EM_MEUS_CUPONS:
            ps.rolar(d)
            pausa(2)
    raise Parada(MOTIVO_SEM_MEUS_CUPONS)


def lotes_do_cupom_do_video(cartoes, lido_em):
    """
    Os lotes do cupom do vídeo entre os cartões lidos ([{"de", "ate"}], em texto, do que começa antes ao que começa
    depois): os de frete grátis exclusivos para vídeo e sem valor mínimo, com a validade que o robô conhece.
    """
    lotes = []
    for cartao in cartoes.values():
        if (cartao.get("selo") == ps.SELO_DO_VIDEO and cartao.get("titulo") == ps.TITULO_DO_FRETE_GRATIS
                and cartao.get("regra") == ps.SEM_VALOR_MINIMO):
            janela = ps.janela_do_cupom(cartao.get("validade", ""), lido_em)
            if janela:
                lotes.append({"de": _momento(janela[0]), "ate": _momento(janela[1])})
    return sorted(lotes, key=lambda lote: lote["de"])


# --- O cupom do vídeo com valor e mínimo (P338 1) ---
# Nos dias em que a Shopee põe na carteira um cupom EXCLUSIVO PARA VÍDEO de desconto em reais com compra mínima (ex.:
# R$ 20 de desconto em compras acima de R$ 129), a leitura do dia de Meus Cupons guarda também cada lote dele, com a
# janela em que vale, o desconto e o mínimo (a chave "com_minimo" de CHAVE_DO_CUPOM_DO_VIDEO). Enquanto um vale, o
# produto que custa o mínimo ou mais conta na escolha como se pagasse BONUS_DO_CUPOM vezes mais por venda, sem somar
# com a época e os Mais Vendidos (bonus_da_escolha), e o comentário de depois do post, o comentário para colar do
# modo assistente e do grupo dos amigos e o post do Canal Afiliados dizem o preço com o cupom, comprando pelo vídeo.
# O preço é o "a partir de" da API de afiliado, menos o desconto do cupom de maior desconto entre os que valem para
# ele. Escolha do Rafael (29/11/2026, P338 1): DECISOES.md, Shopee Vídeo.
BONUS_DO_CUPOM = 1.5
# A folga acima do mínimo (P388 1, 12/12/2026, pela aula 73 do curso 7): o desconto automático da loja no carrinho
# pode deixar a compra abaixo do mínimo do cupom, e aí ele não entra. O bônus na escolha e o preço com o cupom nos
# textos só valem para o produto que custa pelo menos o mínimo mais FOLGA_DO_MINIMO (com o mínimo de R$ 129, a partir
# de R$ 141,90); entre o mínimo e a folga, o cupom fica "sem_folga", e os textos falam dele sem o preço com ele. Escolha
# do Rafael (P388 1): DECISOES.md, Shopee Vídeo.
FOLGA_DO_MINIMO = 0.10


def lotes_do_cupom_com_minimo(cartoes, lido_em):
    """
    Os lotes do cupom do vídeo com valor e mínimo entre os cartões lidos ([{"de", "ate", "desconto", "minimo"}], do
    que começa antes ao que começa depois): os exclusivos para vídeo de desconto em reais com compra mínima, com a
    validade que o robô conhece. O de Condições com restrição de produtos leva "restrito" (P360 1), e o que só tem o
    aviso geral da Shopee, "aviso_geral".
    """
    lotes = []
    for cartao in cartoes.values():
        valores = ps.desconto_e_minimo(cartao) if cartao.get("selo") == ps.SELO_DO_VIDEO else None
        janela = ps.janela_do_cupom(cartao.get("validade", ""), lido_em) if valores else None
        if janela:
            lote = {"de": _momento(janela[0]), "ate": _momento(janela[1]), "desconto": valores[0],
                    "minimo": valores[1]}
            if ps.cupom_restrito(cartao.get("restricao")):
                lote["restrito"] = True
            if cartao.get("restricao") == "aviso geral":
                lote["aviso_geral"] = True
            lotes.append(lote)
    return sorted(lotes, key=lambda lote: (lote["de"], -lote["desconto"]))


def cupons_com_minimo(agora=None):
    """Os lotes do cupom do vídeo com valor e mínimo que valem agora, pela última leitura de Meus Cupons."""
    momento = _momento(agora)
    lotes = (db.ler_config(CHAVE_DO_CUPOM_DO_VIDEO, {}) or {}).get("com_minimo") or []
    return [lote for lote in lotes if (lote.get("de") or "") <= momento <= (lote.get("ate") or "")]


def cupom_para_o_preco(preco, agora=None):
    """
    O cupom com valor e mínimo que vale agora para o produto desse preço (o "a partir de" da API), com "com_cupom" (o
    preço depois do desconto): o de maior desconto entre os que têm o mínimo até o preço, primeiro entre os sem
    restrição de produtos nas Condições (P360 1) e, entre esses, os com a folga acima do mínimo (P388 1); o restrito
    vem só sem nenhum outro, com "restrito", e o do preço abaixo do mínimo mais a folga, com "sem_folga". None sem
    nenhum.
    """
    try:
        preco = float(preco or 0)
    except (TypeError, ValueError):
        return None
    servem = [lote for lote in cupons_com_minimo(agora) if preco > 0 and preco >= float(lote.get("minimo") or 0)]
    if not servem:
        return None
    melhor = max(servem, key=lambda lote: (not lote.get("restrito"), com_a_folga(preco, lote),
                                          float(lote.get("desconto") or 0)))
    cupom = dict(melhor, com_cupom=round(preco - float(melhor["desconto"]), 2))
    if not com_a_folga(preco, melhor):
        cupom["sem_folga"] = True
    return cupom


def com_a_folga(preco, lote):
    """O preço passa do mínimo do cupom com a folga (FOLGA_DO_MINIMO, P388 1)? A conta em centavos, sem arredondar."""
    return round(float(preco) * 100) >= round(float(lote.get("minimo") or 0) * (1 + FOLGA_DO_MINIMO) * 100)


def preco_com_o_cupom(cupom):
    """
    O preço com o cupom no jeito brasileiro ("R$ 129,00"), como vai nos textos; "" sem o cupom, com o cupom restrito
    (P360 1) e com o produto abaixo do mínimo mais a folga (P388 1), que os textos não dizem.
    """
    return ps.em_reais(cupom["com_cupom"]) if cupom and not (cupom.get("restrito") or cupom.get("sem_folga")) else ""


def cupom_com_o_preco_para_a_ia(cupom):
    """O cupom com valor e mínimo como a IA o recebe para o comentário: o desconto, o mínimo e o preço com ele."""
    return (f"o cupom de {ps.em_reais(cupom['desconto'])} de desconto da Shopee exclusivo para a compra feita pelo "
            f"vídeo, em compras acima de {ps.em_reais(cupom['minimo'])}: com ele, o produto sai a partir de "
            f"{preco_com_o_cupom(cupom)}")


def cupom_sem_o_preco_para_a_ia(cupom):
    """
    O cupom com valor e mínimo do produto abaixo do mínimo mais a folga (P388 1) como a IA o recebe para o comentário:
    o desconto e o mínimo, sem o preço com ele (interacoes.CUPOM_SEM_O_PRECO_NO_PROPRIO).
    """
    return (f"o cupom de {ps.em_reais(cupom['desconto'])} de desconto da Shopee exclusivo para a compra feita pelo "
            f"vídeo, em compras acima de {ps.em_reais(cupom['minimo'])}")


def valores_do_cupom(cupom):
    """Os valores em reais do cupom ("R$ 20,00" e "R$ 129,00"), os únicos que o comentário sem o preço pode dizer."""
    return (ps.em_reais(cupom["desconto"]), ps.em_reais(cupom["minimo"]))


# O cupom restrito como a IA o recebe para o comentário (P360 1): sem valor nenhum, e o comentário fala dele sem o
# preço com ele (interacoes.CUPOM_RESTRITO_NO_PROPRIO).
CUPOM_RESTRITO = ("o cupom de desconto da Shopee exclusivo para a compra feita pelo vídeo, que vale só em produtos "
                  "selecionados")


def cupons_para_a_ia(cupom="", com_minimo=None):
    """
    O que o pedido do comentário curto (interacoes.gerar_proprio) recebe dos cupons do vídeo: o de frete grátis
    (P313 1) e o com valor e mínimo que vale para o preço do produto (P338 1), com o preço com ele; o restrito pelas
    Condições, sem o preço (P360 1); o do produto abaixo do mínimo mais a folga, com o desconto e o mínimo e sem o preço
    (P388 1).
    """
    pedido = {"cupom": cupom} if cupom else {}
    if com_minimo and com_minimo.get("restrito"):
        pedido.update(cupom_restrito=CUPOM_RESTRITO)
    elif com_minimo and com_minimo.get("sem_folga"):
        pedido.update(cupom_sem_o_preco=cupom_sem_o_preco_para_a_ia(com_minimo),
                      valores_do_cupom=valores_do_cupom(com_minimo))
    elif com_minimo:
        pedido.update(cupom_com_o_preco=cupom_com_o_preco_para_a_ia(com_minimo), preco=preco_com_o_cupom(com_minimo))
    return pedido


def preco_do_produto_do_post(rascunho, agora=None):
    """
    O "a partir de" do 1º produto do rascunho pela API de afiliado, para o preço com o cupom (P338 1); 0 sem ele. Só
    pergunta à API com um cupom com valor e mínimo valendo agora.
    """
    links = [link for link in (rascunho.get("links_dos_produtos") or []) if link] or [rascunho.get("link") or ""]
    if not cupons_com_minimo(agora) or not links[0]:
        return 0.0
    try:
        produtos, _ = asyncio.run(assistente.produtos_do_link(links[0]))
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Sem o preço do produto do post para o cupom: {type(e).__name__}")
        return 0.0
    return assistente._numero(produtos[0].get("preco")) if produtos else 0.0


# O registro diz, só com frases fixas, se o comentário pedido com o preço com o cupom disse esse preço (P338 1).
PROCESSO_DO_PRECO_NO_COMENTARIO = "cupom do vídeo: preço no comentário do post"
PROCESSO_DO_PRECO_A_MAO = "cupom do vídeo: preço no comentário para colar à mão"


def resultado_do_preco(texto, com_minimo):
    """
    (resultado, detalhe) do registro do preço com o cupom no comentário, em frases fixas: se ele disse o preço com o
    cupom (P338 1) ou, com o cupom restrito pelas Condições, se ficou sem valor em reais (P360 1).
    """
    if com_minimo.get("restrito"):
        if interacoes.sem_valor_em_reais(texto):
            return "cupom restrito, sem o preço", ""
        return "cupom restrito, com valor", "a IA escreveu um valor em reais com o cupom restrito"
    if com_minimo.get("sem_folga"):
        # O produto abaixo do mínimo mais a folga (P388 1): só os valores do próprio cupom.
        if interacoes.so_os_valores(texto, valores_do_cupom(com_minimo)):
            return "cupom sem a folga, sem o preço", ""
        return "cupom sem a folga, com outro valor", "a IA escreveu um valor em reais que não é o do cupom"
    if interacoes.com_o_preco_certo(texto, preco_com_o_cupom(com_minimo)):
        return "com o preço", ""
    return "sem o preço", "a IA não disse o preço com o cupom"


def anotar_o_preco_com_o_cupom(texto, com_minimo, agora=None, a_mao=False):
    """
    Com o cupom com valor e mínimo valendo para o produto, o registro diz se o comentário (o de depois do post ou, com
    a_mao, o para colar à mão) disse o preço com ele (resultado_do_preco).
    """
    if not com_minimo:
        return
    resultado, detalhe = resultado_do_preco(texto, com_minimo)
    # Um registrar por processo, com o nome fixo: o checkup confere cada processo pelo nome no código.
    if a_mao:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_PRECO_A_MAO, resultado, detalhe, ok=None, agora=agora)
    else:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_PRECO_NO_COMENTARIO, resultado, detalhe, ok=None,
                                     agora=agora)


def ler_o_cupom_do_dia(d, agora=None):
    """
    A leitura do dia de Meus Cupons (P313 1): guarda os lotes do cupom do vídeo (CHAVE_DO_CUPOM_DO_VIDEO), anota no
    registro só números (os cupons lidos, os do vídeo, os do frete grátis sem valor mínimo e se algum vale agora) e
    volta ao Eu. A tentativa conta como a do dia mesmo quando para: a leitura de antes fica valendo até a do dia
    seguinte; o que é lido fica guardado mesmo se a volta ao Eu parar.
    """
    momento = agora_br(agora)
    db.atualizar_config(CHAVE_DO_CUPOM_DO_VIDEO, lambda dados: dados.update(tentado_em=_momento(momento)))
    cartoes = ler_meus_cupons(d)
    lotes = lotes_do_cupom_do_video(cartoes, momento)
    # O desconto com valor e mínimo (P338 1) fica guardado na mesma leitura.
    com_minimo = lotes_do_cupom_com_minimo(cartoes, momento)
    db.atualizar_config(CHAVE_DO_CUPOM_DO_VIDEO, lambda dados: dados.update(lido_em=_momento(momento), lotes=lotes,
                                                                            com_minimo=com_minimo))
    do_video = sum(cartao.get("selo") == ps.SELO_DO_VIDEO for cartao in cartoes.values())
    valendo = bool(cupom_do_video(momento))
    registro_processos.registrar(REGISTRO, PROCESSO_DA_LEITURA_DOS_CUPONS,
                                 "com o cupom do vídeo valendo" if valendo else "sem o cupom do vídeo valendo",
                                 f"{len(cartoes)} cupom(ns) na lista; {do_video} exclusivo(s) para vídeo; "
                                 f"{len(lotes)} lote(s) do frete grátis sem valor mínimo"
                                 + (f"; {len(com_minimo)} lote(s) do desconto com valor mínimo, "
                                    f"{len(cupons_com_minimo(momento))} valendo" if com_minimo else "")
                                 + _condicoes_no_registro(cartoes),
                                 ok=True, agora=momento)
    voltar(d, "Eu")
    return lotes


def _condicoes_no_registro(cartoes):
    """O que as Condições lidas disseram, só em números, para o registro da leitura do dia (P360 1); "" sem nenhuma."""
    restricoes = [cartao["restricao"] for cartao in cartoes.values() if "restricao" in cartao]
    if not restricoes:
        return ""
    return (f"; Condições de {len(restricoes)} cupom(ns): {restricoes.count('restrito')} com restrição de produtos, "
            f"{restricoes.count('aviso geral')} só com o aviso geral, {restricoes.count(None)} sem ler")


def _ler_o_cupom_do_dia_junto(d, agora=None):
    """A leitura do dia de Meus Cupons depois da Saúde do Vídeo, uma vez por dia: erro aqui não derruba a rodada."""
    if not cupom_do_dia_pendente(agora):
        return
    try:
        ler_o_cupom_do_dia(d, agora)
    except (Parada, Verificacao) as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não li Meus Cupons: {ps.mascarar(getattr(e, 'motivo', ''))}")
        registro_processos.registrar(REGISTRO, PROCESSO_DA_LEITURA_DOS_CUPONS, "parou",
                                     getattr(e, "motivo", "") or "a Verificação na tela", ok=False, agora=agora)
        if isinstance(e, Verificacao):
            raise
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao ler Meus Cupons: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DA_LEITURA_DOS_CUPONS, f"erro ({type(e).__name__})", ok=False,
                                     agora=agora)


# --- A leitura da lista dos mais vendidos da semana pela Shopee Vídeo (P324 1 e P325 1) ---
# Uma vez por dia, de passagem depois da Saúde do Vídeo e de Meus Cupons, o robô lê na área de afiliado (Eu →
# Criadores & Afiliados → Oferta → Mais Vendidos) a lista dos mais vendidos, com o canal Shopee Vídeo e o período
# Semanal nos filtros (a página abre em Todos canais e Mensal), só lendo: rola até MAIS_VENDIDOS_NA_LISTA produtos ou o
# fim da lista, sem tocar em nenhum produto, no coração ou no compartilhar (ps.IDS_PROIBIDOS). O nome, o preço, os
# vendidos e a nota de cada um ficam só no banco (CHAVE_DOS_MAIS_VENDIDOS); o registro diz só quantos. A lista vale na
# escolha (lista_dos_mais_vendidos). Escolha do Rafael (28/11/2026, P324 1 e P325 1): DECISOES.md, Shopee Vídeo.
CAMINHO_DA_AREA_DE_AFILIADO = [("Eu", 6, "Criadores & Afiliados"), ("Criadores & Afiliados", 8, "Oferta")]
PROCESSO_DOS_MAIS_VENDIDOS = "mais vendidos: leitura da lista"
MAIS_VENDIDOS_NA_LISTA = 100
ROLADAS_NOS_MAIS_VENDIDOS = 45
# Sem produto novo depois de uma rolada, a lista pode estar carregando os próximos: espera e lê de novo, até estas
# vezes seguidas, antes de dar a lista por acabada.
SEM_NOVOS_NOS_MAIS_VENDIDOS = 2
ESPERA_DOS_MAIS_VENDIDOS = 12
# Trocado um filtro, a lista na tela ainda pode ser a de antes por uns segundos: o robô espera os produtos mudarem,
# até estes segundos, antes de ler (a lista nova com os mesmos produtos no alto também segue depois disso).
ESPERA_DA_LISTA_NOVA = 12
PERIODO_DA_LISTA = "Semanal"
CANAL_DA_LISTA = "Shopee Vídeo"
MOTIVO_SEM_OS_MAIS_VENDIDOS = "a página dos mais vendidos não apareceu na tela"
MOTIVO_FILTRO_DOS_MAIS_VENDIDOS = "o filtro dos mais vendidos não ficou como o robô pediu"
# Na mesma passagem, a aba Tendência da mesma página, com os mesmos filtros: os produtos cuja venda mais cresceu na
# semana pela Shopee Vídeo, os TENDENCIA_NA_LISTA primeiros (a aula 24 do curso 26: o que cresce ainda tem poucos vídeos).
# A que para não perde a lista dos mais vendidos, já guardada. Decisão do Claude (25/12/2026, P449 1):
# DECISOES.md, Shopee Vídeo.
ABA_DA_TENDENCIA = "Tendência"
PROCESSO_DA_TENDENCIA = "mais vendidos: leitura da tendência"
TENDENCIA_NA_LISTA = 50
# A aba pode abrir rolada como a outra ficou: o robô sobe até ver o 1º produto, no máximo estas vezes.
SUBIDAS_ATE_O_PRIMEIRO = 8


def mais_vendidos_pendente(agora=None):
    """
    O robô ainda não tentou ler a lista dos mais vendidos hoje (uma vez por dia)? A lista lida hoje pelo passo do
    explorar (ps.mais_vendidos_no_explorar) também conta.
    """
    dados = db.ler_config(CHAVE_DOS_MAIS_VENDIDOS, {}) or {}
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    return not any((dados.get(campo) or "").startswith(hoje) for campo in ("tentado_em", "lido_em"))


def _tocar_no_ponto(d, xml, ponto, espera):
    """O toque num ponto da tela, nunca num proibido (ps.proibido_no_ponto)."""
    if ps.proibido_no_ponto(xml, *ponto):
        raise Parada(ps.RECUSA)
    d.click(*ponto)
    pausa(espera)


def abrir_os_mais_vendidos(d):
    """
    A página dos mais vendidos aberta pela área de afiliado: o Eu, Criadores & Afiliados, a aba Oferta (a área abre na
    última aba usada) e o Mais Vendidos dela, que pode estar mais acima se a página ficou rolada. Parada sem ela.
    """
    ir_ao_inicio(d)
    seguir(d, CAMINHO_DA_AREA_DE_AFILIADO)
    tocar(d, "Oferta", 4)
    for _ in range(3):
        if tem(tela(d), "Mais Vendidos"):
            break
        ps.rolar(d, para_cima=True)
        pausa(2)
    tocar(d, "Mais Vendidos", 6)
    for _ in range(ESPERA_DOS_MAIS_VENDIDOS // 3 + 1):
        if ps.na_pagina_dos_mais_vendidos(ps.elementos(tela(d))):
            return
        pausa(3)
    raise Parada(MOTIVO_SEM_OS_MAIS_VENDIDOS)


def _por_o_filtro(d, opcoes, alvo):
    """
    O filtro da página (o das opcoes) no alvo: toca no rótulo dele, na linha dos filtros, e na opção da lista que abre
    embaixo, e confere na linha. Já no alvo, não toca em nada; com outra coisa na linha depois de 2 vezes, Parada.
    Devolve se trocou o filtro (a lista da tela pode ainda ser a de antes: _esperar_a_lista_nova).
    """
    trocou = False
    for _ in range(2):
        xml = tela(d)
        lista = ps.elementos(xml)
        if ps.filtro_dos_mais_vendidos(lista, opcoes) == ps._normal(alvo):
            return trocou
        rotulo = ps.rotulo_do_filtro(lista, opcoes)
        if not rotulo:
            break
        _tocar_no_ponto(d, xml, rotulo, 2)
        xml = tela(d)
        opcao = ps.opcao_do_filtro(ps.elementos(xml), alvo)
        if not opcao:
            break
        _tocar_no_ponto(d, xml, opcao, 4)
        trocou = True
    if ps.filtro_dos_mais_vendidos(ps.elementos(tela(d)), opcoes) != ps._normal(alvo):
        raise Parada(MOTIVO_FILTRO_DOS_MAIS_VENDIDOS)
    return trocou


def _esperar_a_lista_nova(d, antes):
    """
    Depois da troca dos filtros, espera na tela produtos diferentes dos de antes da troca (antes, como os devolve
    ps.itens_dos_mais_vendidos), até ESPERA_DA_LISTA_NOVA s: sem isso, os primeiros da leitura seriam os da lista de
    antes (Mensal e Todos canais), e as posições lidas não voltam a ser lidas.
    """
    for _ in range(ESPERA_DA_LISTA_NOVA // 3):
        agora = ps.itens_dos_mais_vendidos(ps.elementos(tela(d)))
        if agora and agora != antes:
            return
        pausa(3)


def rolar_os_mais_vendidos(d, quantos=None):
    """
    Os produtos da lista ({posição: {nome, vendidos, preco, nota}}), rolando até quantos (MAIS_VENDIDOS_NA_LISTA) ou o fim
    (a tela que não traz produto novo SEM_NOVOS_NOS_MAIS_VENDIDOS vezes seguidas), até ROLADAS_NOS_MAIS_VENDIDOS roladas.
    """
    quantos = quantos or MAIS_VENDIDOS_NA_LISTA
    itens, sem_novos = {}, 0
    for _ in range(ROLADAS_NOS_MAIS_VENDIDOS + 1):
        lista = ps.elementos(tela(d))
        if not ps.na_pagina_dos_mais_vendidos(lista):
            raise Parada(MOTIVO_SEM_OS_MAIS_VENDIDOS)
        novos = {posicao: item for posicao, item in ps.itens_dos_mais_vendidos(lista).items() if posicao not in itens}
        itens.update(novos)
        if len([p for p in itens if p <= quantos]) >= quantos:
            break
        sem_novos = 0 if novos else sem_novos + 1
        if sem_novos > SEM_NOVOS_NOS_MAIS_VENDIDOS:
            break
        # Sem nenhum produto lido ainda, a lista está carregando: rolar pularia os primeiros.
        if itens:
            ps.rolar(d)
        pausa(2 if novos else 4)
    return {posicao: item for posicao, item in itens.items() if posicao <= quantos}


def _ler_a_aba(d, quantos):
    """Os produtos da aba aberta ([{posicao, nome, vendidos, preco, nota}]), com o canal e o período nos filtros."""
    antes = ps.itens_dos_mais_vendidos(ps.elementos(tela(d)))
    trocou = _por_o_filtro(d, ps.CANAIS_DOS_MAIS_VENDIDOS, CANAL_DA_LISTA)
    if _por_o_filtro(d, ps.PERIODOS_DOS_MAIS_VENDIDOS, PERIODO_DA_LISTA) or trocou:
        _esperar_a_lista_nova(d, antes)
    return [dict(item, posicao=posicao) for posicao, item in sorted(rolar_os_mais_vendidos(d, quantos).items())]


def ler_a_tendencia(d, agora=None):
    """
    A aba Tendência, com a página dos mais vendidos na tela: guarda os produtos ("tendencia" e "tendencia_em", na
    CHAVE_DOS_MAIS_VENDIDOS) e devolve quantos leu. A que para fica no registro, e a de antes vale no prazo dela.
    """
    momento = agora_br(agora)
    try:
        xml = tela(d)
        lista = ps.elementos(xml)
        aba = ps.aba_dos_mais_vendidos(lista, ABA_DA_TENDENCIA)
        if not aba:
            raise Parada(MOTIVO_SEM_OS_MAIS_VENDIDOS)
        antes = ps.itens_dos_mais_vendidos(lista)
        _tocar_no_ponto(d, xml, aba, 3)
        _esperar_a_lista_nova(d, antes)
        for _ in range(SUBIDAS_ATE_O_PRIMEIRO):
            na_tela = ps.itens_dos_mais_vendidos(ps.elementos(tela(d)))
            if not na_tela or min(na_tela) == 1:
                break
            ps.rolar(d, para_cima=True)
            pausa(1)
        lidos = _ler_a_aba(d, TENDENCIA_NA_LISTA)
    except Parada as e:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_TENDENCIA, "parou", str(e), ok=False, agora=momento)
        return 0
    if lidos:
        db.atualizar_config(CHAVE_DOS_MAIS_VENDIDOS, lambda dados: dados.update(tendencia_em=_momento(momento), tendencia=lidos))
    dos_mais = lista_dos_mais_vendidos(agora)
    novos = [item for item in lidos if not na_lista_dos_mais_vendidos(item["nome"], item["preco"], dos_mais)]
    registro_processos.registrar(REGISTRO, PROCESSO_DA_TENDENCIA, "lida" if lidos else "sem produto na lista",
                                 f"{len(lidos)} produto(s), {len(novos)} fora dos mais vendidos; {CANAL_DA_LISTA}, {PERIODO_DA_LISTA}",
                                 ok=bool(lidos), agora=momento)
    return len(lidos)


def ler_os_mais_vendidos(d, agora=None, tentativa_do_dia=True):
    """
    A leitura do dia da lista dos mais vendidos da semana pela Shopee Vídeo (P324 1 e P325 1): abre a página, põe o
    canal e o período nos filtros, lê a lista, guarda os produtos (CHAVE_DOS_MAIS_VENDIDOS; a lista sem nenhum produto
    não troca a de antes), lê a aba Tendência (ler_a_tendencia) e volta ao Eu. A tentativa conta como a do dia mesmo
    quando para: a lista de antes fica valendo até o prazo dela (DIAS_DA_LISTA). A do passo do explorar
    (tentativa_do_dia=False) só conta quando lê a lista. Devolve quantos produtos leu.
    """
    momento = agora_br(agora)
    if tentativa_do_dia:
        db.atualizar_config(CHAVE_DOS_MAIS_VENDIDOS, lambda dados: dados.update(tentado_em=_momento(momento)))
    abrir_os_mais_vendidos(d)
    lidos = _ler_a_aba(d, MAIS_VENDIDOS_NA_LISTA)
    if lidos:
        db.atualizar_config(CHAVE_DOS_MAIS_VENDIDOS, lambda dados: dados.update(lido_em=_momento(momento),
                                                                                itens=lidos))
    registro_processos.registrar(REGISTRO, PROCESSO_DOS_MAIS_VENDIDOS, "lida" if lidos else "sem produto na lista",
                                 f"{len(lidos)} produto(s); do {lidos[0]['posicao'] if lidos else 0}º ao "
                                 f"{lidos[-1]['posicao'] if lidos else 0}º; {CANAL_DA_LISTA}, {PERIODO_DA_LISTA}",
                                 ok=bool(lidos), agora=momento)
    ler_a_tendencia(d, momento)
    voltar(d, "Eu")
    return len(lidos)


def _ler_os_mais_vendidos_junto(d, agora=None):
    """A leitura do dia da lista dos mais vendidos, depois de Meus Cupons; o erro não derruba a rodada."""
    if not mais_vendidos_pendente(agora):
        return
    try:
        ler_os_mais_vendidos(d, agora)
    except (Parada, Verificacao) as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não li os mais vendidos: {ps.mascarar(getattr(e, 'motivo', ''))}")
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_MAIS_VENDIDOS, "parou",
                                     getattr(e, "motivo", "") or "a Verificação na tela", ok=False, agora=agora)
        if isinstance(e, Verificacao):
            raise
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao ler os mais vendidos: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_MAIS_VENDIDOS, f"erro ({type(e).__name__})", ok=False,
                                     agora=agora)



# --- As campanhas de afiliados (P356 1 e P359 1) ---
# Uma vez por dia, de passagem depois da lista dos mais vendidos, o robô lê a lista das campanhas de afiliados (Eu →
# Criadores & Afiliados → Oferta → Campanhas, aba Todos), só lendo. Cada campanha nova abre pelos detalhes (o toque
# no título): o print vai ao privado do Rafael com o resumo da IA (o prazo, a comissão ou o prêmio, como participar).
# Com o botão de inscrição no app (ps.BOTOES_DE_INSCRICAO, o texto exato), o robô se inscreve e confere na aba
# Registrado; a inscrição que pede algo para escrever ou fala em pagamento fica com o Rafael, sem nada escrito. Nada
# mais é tocado: o Quero dos cupons, os links das imagens (o formulário de fora) e os produtos da página da campanha,
# nunca. O título, as datas e a situação de cada campanha ficam só no banco (CHAVE_DAS_CAMPANHAS); o registro diz só
# quantas. Escolha do Rafael (04/12/2026, P356 1 e P359 1): DECISOES.md, Shopee Vídeo.
CHAVE_DAS_CAMPANHAS = "shopee_video_campanhas"
PROCESSO_DAS_CAMPANHAS = "campanhas: leitura da lista"
PASTA_DAS_CAMPANHAS = os.path.join(av.PASTA_TRABALHO, "campanhas")
ROLADAS_NAS_CAMPANHAS = 10
SEM_NOVAS_NAS_CAMPANHAS = 2
ESPERA_DAS_CAMPANHAS = 12
# Na primeira leitura, as campanhas que a P359 já contou ao Rafael (as que começaram antes dela) não são novas.
CAMPANHAS_NOVAS_DESDE = datetime(2026, 12, 4, 8, 30)
# Por dia, no máximo estas campanhas novas abertas e avisadas; as outras ficam para o dia seguinte.
NOVAS_POR_DIA = 5
# A campanha que acabou há mais destes dias sai da memória.
DIAS_DAS_CAMPANHAS_NA_MEMORIA = 30
# Depois do toque na inscrição, só estes botões de confirmar (o texto exato) são tocados; o "concordo" com termos
# ou outro passo desconhecido fica para o Rafael ver no print.
CONFIRMACOES_DA_INSCRICAO = frozenset({"confirmar", "registrar", "ok"})
PALAVRAS_DE_PAGAMENTO = ("pagamento", "pagar", "cartão de crédito", "pix")
MOTIVO_SEM_AS_CAMPANHAS = "a página das campanhas não apareceu na tela"
MOTIVO_SEM_OS_DETALHES = "os detalhes da campanha não abriram"
PROMPT_DA_CAMPANHA = (
    "Esta é a tela de uma campanha do Programa de Afiliados da Shopee, aberta no app. Resuma para o afiliado, em "
    "português, em até 3 linhas curtas e sem inventar nada que não esteja na tela: o prazo, a comissão ou o prêmio e "
    "como participar (se pede inscrição, formulário ou só divulgar os produtos). O que a tela não mostra, diga que "
    "ela não mostra.")
TEXTO_DA_INSCRICAO = {
    "inscrita": "✅ Me inscrevi pelo botão do app e conferi na aba Registrado.",
    "sem botão": "Não há botão de inscrição no app: ou é só divulgar, ou a inscrição é por fora (aí fica com você).",
    "pede dados": "O botão de inscrição pede dados para escrever: não escrevi nada, a inscrição fica com você.",
    "pede pagamento": "A inscrição fala em pagamento: não fiz, fica com você.",
    "não confirmou": "Toquei na inscrição, mas a campanha não apareceu na aba Registrado: confira no app.",
}


def campanhas_pendente(agora=None):
    """O robô ainda não tentou ler as campanhas hoje (uma vez por dia)? A leitura de hoje pelo explorar também conta."""
    dados = db.ler_config(CHAVE_DAS_CAMPANHAS, {}) or {}
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    return not any((dados.get(campo) or "").startswith(hoje) for campo in ("tentado_em", "lido_em"))


def marca_da_campanha(campanha):
    """A identidade da campanha na memória: o título e o começo (a mesma campanha volta todo dia na lista)."""
    return hashlib.sha1(f"{campanha['titulo']}|{campanha['inicio']}".encode("utf-8")).hexdigest()[:16]


def _data_da_campanha(texto):
    """A data como na tela ("31/12/2026 23:59" ou "31/12/2026") em datetime; None sem ela."""
    for formato in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime((texto or "").strip(), formato)
        except ValueError:
            continue
    return None


def campanhas_da_memoria(conhecidas, agora=None):
    """A memória sem as campanhas que acabaram há mais de DIAS_DAS_CAMPANHAS_NA_MEMORIA dias."""
    limite = agora_br(agora).replace(tzinfo=None) - timedelta(days=DIAS_DAS_CAMPANHAS_NA_MEMORIA)
    return {marca: campanha for marca, campanha in conhecidas.items()
            if (_data_da_campanha(campanha.get("fim")) or datetime.max) >= limite}


def abrir_as_campanhas(d):
    """
    A lista das campanhas aberta pela área de afiliado: o Eu, Criadores & Afiliados, a aba Oferta e o Campanhas dela,
    que pode estar mais acima se a página ficou rolada, e a aba Todos. Parada sem ela.
    """
    ir_ao_inicio(d)
    seguir(d, CAMINHO_DA_AREA_DE_AFILIADO)
    tocar(d, "Oferta", 4)
    for _ in range(3):
        if tem(tela(d), "Campanhas"):
            break
        ps.rolar(d, para_cima=True)
        pausa(2)
    tocar(d, "Campanhas", 6)
    for _ in range(ESPERA_DAS_CAMPANHAS // 3 + 1):
        if ps.na_pagina_das_campanhas(ps.elementos(tela(d))):
            _tocar_na_aba(d, "Todos")
            return
        pausa(3)
    raise Parada(MOTIVO_SEM_AS_CAMPANHAS)


def _tocar_na_aba(d, nome):
    """A aba (Todos ou Registrado) da lista das campanhas."""
    xml = tela(d)
    ponto = ps.aba_das_campanhas(ps.elementos(xml), nome)
    if not ponto:
        raise Parada(MOTIVO_SEM_AS_CAMPANHAS)
    _tocar_no_ponto(d, xml, ponto, 3)


def _voltar_a_lista(d):
    """De volta à lista das campanhas pela tecla voltar, até 4 vezes; Parada sem ela."""
    for _ in range(4):
        if ps.na_pagina_das_campanhas(ps.elementos(tela(d))):
            return
        d.press("back")
        pausa(3)
    if not ps.na_pagina_das_campanhas(ps.elementos(tela(d))):
        raise Parada(MOTIVO_SEM_AS_CAMPANHAS)


def _inscrever(d, xml, ponto):
    """
    O toque no botão de inscrição e, depois, só nas confirmações conhecidas (CONFIRMACOES_DA_INSCRICAO) que aparecem
    com ele. A tela nova com um campo para escrever ("pede dados") ou que fala em pagamento ("pede pagamento") para
    tudo, sem escrever nada. Devolve "tocada" (a conferência é na aba Registrado) ou o porquê de não seguir.
    """
    antes = {ps._normal(el["texto"]) for el in ps.elementos(xml) if el["texto"]}
    _tocar_no_ponto(d, xml, ponto, 5)
    for _ in range(2):
        xml = tela(d)
        lista = ps.elementos(xml)
        if ps.pede_dados(lista):
            return "pede dados"
        novos = [el for el in lista if el["texto"] and ps._normal(el["texto"]) not in antes]
        if any(palavra in ps._normal(el["texto"]) for el in novos for palavra in PALAVRAS_DE_PAGAMENTO):
            return "pede pagamento"
        confirmar = next((el for el in novos if ps._normal(el["texto"]) in CONFIRMACOES_DA_INSCRICAO), None)
        if not confirmar:
            return "tocada"
        antes |= {ps._normal(el["texto"]) for el in novos}
        _tocar_no_ponto(d, xml, ps._centro(confirmar), 5)
    return "tocada"


def _na_aba_registrado(d, marca):
    """A campanha aparece na aba Registrado (a conferência da inscrição)? Volta à aba Todos depois."""
    _tocar_na_aba(d, "Registrado")
    achou = any(marca_da_campanha(c) == marca for c in ps.campanhas_na_tela(ps.elementos(tela(d))))
    _tocar_na_aba(d, "Todos")
    return achou


def _resumo_da_campanha(caminho):
    """O resumo da IA pelo print dos detalhes (PROMPT_DA_CAMPANHA); "" sem a resposta."""
    try:
        with open(caminho, "rb") as arquivo:
            imagem = arquivo.read()
        resposta = asyncio.run(ps.api_gemini.gerar_texto_gemini(PROMPT_DA_CAMPANHA, imagens=[(imagem, "image/png")]))
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Sem o resumo da campanha: {type(e).__name__}")
        return ""
    return " ".join((resposta or "").split())[:500]


def aviso_da_campanha(campanha, resumo, inscricao):
    """A legenda do print da campanha nova no privado do Rafael (até o limite da legenda do Telegram)."""
    linhas = [f"📣 Campanha de Afiliados nova na Shopee: {campanha['titulo']}",
              f"De {campanha['inicio'] or '?'} até {campanha['fim'] or '?'}"
              + (f" ({campanha['situacao']})." if campanha.get("situacao") else ".")]
    if resumo:
        linhas.append(resumo)
    linhas.append(TEXTO_DA_INSCRICAO.get(inscricao, TEXTO_DA_INSCRICAO["sem botão"]))
    linhas.append("No app: Eu → Criadores & Afiliados → Oferta → Campanhas (P359 1).")
    return "\n".join(linhas)[:1000]


def _ver_a_campanha(d, campanha, marca):
    """
    Os detalhes da campanha nova (o toque no título): o print, o resumo da IA e, com o botão de inscrição nos detalhes
    ou no cartão da lista, a inscrição, conferida na aba Registrado. Avisa o Rafael e devolve o que houve com a
    inscrição (as chaves de TEXTO_DA_INSCRICAO). O print sai do servidor depois do aviso.
    """
    _tocar_no_ponto(d, tela(d), campanha["ponto"], 6)
    for _ in range(3):
        xml = tela(d)
        if not ps.na_pagina_das_campanhas(ps.elementos(xml)):
            break
        pausa(3)
    else:
        raise Parada(MOTIVO_SEM_OS_DETALHES)
    os.makedirs(PASTA_DAS_CAMPANHAS, exist_ok=True)
    caminho = os.path.join(PASTA_DAS_CAMPANHAS, f"{marca}.png")
    d.screenshot(caminho)
    resumo = _resumo_da_campanha(caminho)
    botao = ps.botao_de_inscricao(ps.elementos(xml))
    inscricao = _inscrever(d, xml, botao) if botao else "sem botão"
    _voltar_a_lista(d)
    if inscricao == "sem botão":
        xml = tela(d)
        no_cartao = next((c for c in ps.campanhas_na_tela(ps.elementos(xml))
                          if marca_da_campanha(c) == marca and c.get("inscricao")), None)
        if no_cartao:
            inscricao = _inscrever(d, xml, no_cartao["inscricao"])
            _voltar_a_lista(d)
    if inscricao == "tocada":
        inscricao = "inscrita" if _na_aba_registrado(d, marca) else "não confirmou"
    legenda = aviso_da_campanha(campanha, resumo, inscricao)
    if not avisar_foto(caminho, legenda):
        avisar(legenda)
    try:
        os.remove(caminho)
    except OSError:
        pass
    return inscricao


def ler_as_campanhas(d, agora=None, tentativa_do_dia=True):
    """
    A leitura do dia das campanhas de afiliados (P359 1): abre a lista, lê os cartões rolando até o fim, e cada
    campanha nova (fora da memória, CHAVE_DAS_CAMPANHAS) abre pelos detalhes, com o aviso e, se der, a inscrição
    (_ver_a_campanha), até NOVAS_POR_DIA. Na primeira leitura, as que começaram antes da P359 só entram na memória.
    A tentativa conta como a do dia mesmo quando para; a do passo do explorar (tentativa_do_dia=False) só conta
    quando lê a lista. Devolve (quantas leu, quantas novas avisou, quantas inscreveu).
    """
    momento = agora_br(agora)
    if tentativa_do_dia:
        db.atualizar_config(CHAVE_DAS_CAMPANHAS, lambda dados: dados.update(tentado_em=_momento(momento)))
    abrir_as_campanhas(d)
    conhecidas = campanhas_da_memoria(dict((db.ler_config(CHAVE_DAS_CAMPANHAS, {}) or {}).get("vistas") or {}),
                                      momento)
    primeira = not conhecidas
    lidas, avisadas, inscritas, sem_novas, roladas = {}, 0, 0, 0, 0
    while roladas <= ROLADAS_NAS_CAMPANHAS:
        lista = ps.elementos(tela(d))
        if not ps.na_pagina_das_campanhas(lista):
            raise Parada(MOTIVO_SEM_AS_CAMPANHAS)
        na_tela = [c for c in ps.campanhas_na_tela(lista) if marca_da_campanha(c) not in lidas]
        aberta = False
        for campanha in na_tela:
            marca = marca_da_campanha(campanha)
            lidas[marca] = campanha
            if marca in conhecidas or avisadas >= NOVAS_POR_DIA:
                continue
            memoria = {campo: campanha.get(campo, "") for campo in ("titulo", "inicio", "fim", "situacao")}
            if primeira and (_data_da_campanha(campanha["inicio"]) or datetime.max) < CAMPANHAS_NOVAS_DESDE:
                conhecidas[marca] = dict(memoria, inscricao="contada na P359", vista_em=_momento(momento))
                continue
            inscricao = _ver_a_campanha(d, campanha, marca)
            conhecidas[marca] = dict(memoria, inscricao=inscricao, vista_em=_momento(momento))
            # Guardada logo: a leitura que para depois não avisa a mesma campanha de novo.
            db.atualizar_config(CHAVE_DAS_CAMPANHAS, lambda dados: dados.update(vistas=dict(conhecidas)))
            avisadas += 1
            inscritas += inscricao == "inscrita"
            aberta = True
            break
        if aberta:
            # De volta dos detalhes, a lista é lida de novo antes de rolar.
            continue
        sem_novas = 0 if na_tela else sem_novas + 1
        if sem_novas >= SEM_NOVAS_NAS_CAMPANHAS:
            break
        ps.rolar(d)
        pausa(2)
        roladas += 1
    if lidas:
        db.atualizar_config(CHAVE_DAS_CAMPANHAS, lambda dados: dados.update(lido_em=_momento(momento),
                                                                            vistas=dict(conhecidas)))
    registro_processos.registrar(REGISTRO, PROCESSO_DAS_CAMPANHAS, "lida" if lidas else "sem campanha na lista",
                                 f"{len(lidas)} campanha(s); {avisadas} nova(s) avisada(s); {inscritas} inscrita(s)",
                                 ok=bool(lidas), agora=momento)
    voltar(d, "Eu")
    return len(lidas), avisadas, inscritas


def _ler_as_campanhas_junto(d, agora=None):
    """A leitura do dia das campanhas de afiliados, depois dos mais vendidos; o erro não derruba a rodada."""
    if not campanhas_pendente(agora):
        return
    try:
        ler_as_campanhas(d, agora)
    except (Parada, Verificacao) as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não li as campanhas: {ps.mascarar(getattr(e, 'motivo', ''))}")
        registro_processos.registrar(REGISTRO, PROCESSO_DAS_CAMPANHAS, "parou",
                                     getattr(e, "motivo", "") or "a Verificação na tela", ok=False, agora=agora)
        if isinstance(e, Verificacao):
            raise
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao ler as campanhas: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DAS_CAMPANHAS, f"erro ({type(e).__name__})", ok=False,
                                     agora=agora)


# --- As Ofertas Exclusivas (pedido do Rafael de 24/12/2026) ---
# De 3 em 3 dias, de passagem depois da vitrine (na pausa do curso, junto com a Saúde da manhã, P348 2), o robô lê em Eu →
# Criadores & Afiliados → Oferta → Ofertas Exclusivas quais lojas convidaram a conta com uma comissão maior: a API de afiliado
# paga essa comissão, mas não diz as lojas. Só lendo: nunca o Salvar nem um produto. O resto é do ofertas_exclusivas.
# DECISOES.md, Shopee Vídeo.
PROCESSO_DAS_EXCLUSIVAS = "ofertas exclusivas: leitura das lojas"
ESPERA_DAS_EXCLUSIVAS = 15
ROLADAS_NAS_EXCLUSIVAS = 25
# Sem nada novo depois de tantas roladas seguidas, a lista acabou (a tela seguinte pode ainda estar carregando).
SEM_NOVAS_NAS_EXCLUSIVAS = 2
MOTIVO_SEM_AS_EXCLUSIVAS = "a página das ofertas exclusivas não apareceu na tela"


def abrir_as_exclusivas(d):
    """A página Ofertas Exclusivas aberta pela aba Oferta da área de afiliado, com as lojas carregadas. Parada sem ela."""
    ir_ao_inicio(d)
    seguir(d, CAMINHO_DA_AREA_DE_AFILIADO)
    tocar(d, "Oferta", 4)
    for _ in range(3):
        if tem(tela(d), "Ofertas Exclusivas"):
            break
        ps.rolar(d, para_cima=True)
        pausa(2)
    tocar(d, "Ofertas Exclusivas", 6)
    aberta = False
    for _ in range(ESPERA_DAS_EXCLUSIVAS // 3 + 1):
        lista = ps.elementos(tela(d))
        aberta = ofertas_exclusivas.na_pagina(lista)
        if aberta and ofertas_exclusivas.lojas_na_tela(lista):
            return
        pausa(3)
    if not aberta:
        raise Parada(MOTIVO_SEM_AS_EXCLUSIVAS)


def ler_as_exclusivas(d, agora=None, tentativa_do_dia=True):
    """
    A leitura das lojas das Ofertas Exclusivas, da primeira à última, rolando a página. A tentativa conta como a do dia mesmo
    quando para; a do passo do explorar (tentativa_do_dia=False) só conta quando lê a lista. Devolve quantas lojas leu; sem
    nenhuma, as de antes ficam.
    """
    momento = agora_br(agora)
    if tentativa_do_dia:
        ofertas_exclusivas.anotar_a_tentativa(momento)
    abrir_as_exclusivas(d)
    lidas, sem_novas = {}, 0
    for _ in range(ROLADAS_NAS_EXCLUSIVAS):
        lista = ps.elementos(tela(d))
        if not ofertas_exclusivas.na_pagina(lista):
            raise Parada(MOTIVO_SEM_AS_EXCLUSIVAS)
        sem_novas = 0 if ofertas_exclusivas.juntar(lidas, ofertas_exclusivas.lojas_na_tela(lista)) else sem_novas + 1
        if sem_novas >= SEM_NOVAS_NAS_EXCLUSIVAS:
            break
        ps.rolar(d)
        pausa(2)
    if lidas:
        ofertas_exclusivas.guardar(lidas, momento)
    registro_processos.registrar(REGISTRO, PROCESSO_DAS_EXCLUSIVAS, "lida" if lidas else "sem loja na lista",
                                 f"{len(lidas)} loja(s), {len(ofertas_exclusivas.lojas(momento))} com o convite valendo",
                                 ok=True if lidas else None, agora=momento)
    voltar(d, "Eu")
    return len(lidas)


def _ler_as_exclusivas_junto(d, agora=None):
    """A leitura das Ofertas Exclusivas quando chega a vez dela, depois da vitrine; o erro não derruba a rodada."""
    if not ofertas_exclusivas.pendente(agora_br(agora)):
        return
    try:
        ler_as_exclusivas(d, agora)
    except (Parada, Verificacao) as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não li as ofertas exclusivas: {ps.mascarar(getattr(e, 'motivo', ''))}")
        registro_processos.registrar(REGISTRO, PROCESSO_DAS_EXCLUSIVAS, "parou",
                                     getattr(e, "motivo", "") or "a Verificação na tela", ok=False, agora=agora)
        if isinstance(e, Verificacao):
            raise
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao ler as ofertas exclusivas: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DAS_EXCLUSIVAS, f"erro ({type(e).__name__})", ok=False, agora=agora)


def _ler_os_cliques_junto(d, agora=None):
    """
    Os cliques nos links dele, do site do afiliado (cliques_do_site), na vez de cada semana: a última leitura da Saúde, porque sai
    da Shopee para o Chrome. A tela em que ela para vai aos casos; o erro não derruba a rodada.
    """
    if not cliques_do_site.pendente(agora_br(agora)):
        return
    try:
        cliques_do_site.ler(d, agora_br(agora), pausa=pausa)
    except cliques_do_site.SemOsCliques as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não li os cliques do site: {e}")
        casos_robo.guardar(d, "saude", "parou", str(e), passo="cliques do site", agora=agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao ler os cliques do site: {type(e).__name__}")


# --- A vitrine do afiliado (P406 1) ---
# Uma vez por dia, de passagem depois das leituras da Saúde do Vídeo (na pausa do curso, junto com a Saúde da manhã,
# P348 2), o robô mantém a Vitrine do Afiliado da conta (Eu → Criadores & Afiliados → Conta → Vitrine do Afiliado →
# Gerenciamento de Produtos) pelo caminho da Central de Ajuda do Afiliado: Adicionar Produto → Adicionar por Link de
# Importação, com o link do anúncio, e Adicionar à Vitrine; depois, no lápis do produto, o nome curto do cartão do
# vídeo (P265 1) e as categorias que a IA escolhe entre as da vitrine (uma nova, larga e no padrão emoji + nome, só
# quando nenhuma serve: vitrine_shopee_video), e Salvar. Entram os produtos dos posts dos últimos DIAS_DOS_POSTADOS
# dias (os do robô e os Postei ✅ do assistente) e até vv.MAIS_VENDIDOS_POR_DIA por dia da lista dos mais vendidos;
# o que sumiu da Shopee (P364 1) sai pela lixeira. Nunca o Compartilhe para Ganhar. O lugar de cada botão sai da
# leitura da tela (vv.cartoes_na_tela), nunca de um ponto fixo. A tela que o robô não conhece fica nos casos e para a
# vez; o produto volta na vez seguinte, até vv.TENTATIVAS. Os nomes, os links e as categorias ficam só no banco
# (vv.CHAVE_DA_VITRINE); o registro diz só quantos. Escolha do Rafael (17/12/2026, P406 1): DECISOES.md, Shopee Vídeo.
PROCESSO_DA_VITRINE = "vitrine do afiliado"
CAMINHO_DA_VITRINE = [("Eu", 6, "Criadores & Afiliados"), ("Criadores & Afiliados", 8, "Conta"),
                      ("Conta", 5, "Vitrine do Afiliado"), ("Vitrine do Afiliado", 8, vv.TITULO_DA_GESTAO)]
DIAS_DOS_POSTADOS = 7
# Por vez, no máximo estas buscas na API pelos nomes da lista dos mais vendidos.
BUSCAS_DOS_MAIS_VENDIDOS = 12
ROLADAS_NA_VITRINE = 40
ESPERA_DO_IMPORTAR = 12
ROLADAS_NO_GRUPO = 6
# A lista puxada para baixo já no alto se atualiza: até ESPERA_DA_RODINHA s pela rodinha antes de cada toque no
# Adicionar Produto, e até TOQUES_NO_ADICIONAR toques (_abrir_o_adicionar).
ESPERA_DA_RODINHA, TOQUES_NO_ADICIONAR = 20, 3
# O produto novo entra no alto da lista (Motorola, 17/12/2026): antes de importar, o robô olha estas primeiras telas.
TELAS_NO_ALTO = 2
# As primeiras vezes guardam a tela de cada passo nos casos, para o Claude conferir o caminho no app (P406 1).
TELAS_PARA_O_CLAUDE = 12
MOTIVO_SEM_A_GESTAO = "o Gerenciamento de Produtos da vitrine não abriu na aba pedida"
MOTIVO_SEM_A_FOLHA = "a folha do Adicionar por Link de Importação não ficou na tela"
MOTIVO_DO_LINK_NO_CAMPO = "o link do anúncio não ficou no campo da folha de importar"
MOTIVO_SEM_A_FOLHA_DO_NOME = "depois do Adicionar à Vitrine, a folha Editar Nome do Produto não ficou na tela"
MOTIVO_DEPOIS_DE_IMPORTAR = "depois do 2º Adicionar à Vitrine, a tela não foi o formulário nem a lista dos produtos"
MOTIVO_SEM_O_CARTAO = "o produto importado não apareceu na lista da vitrine"
MOTIVO_SEM_O_FORMULARIO = "o formulário do produto não abriu (ou fechou no meio)"
MOTIVO_DO_SALVAR = "depois do Salvar, a lista dos produtos não voltou"
MOTIVO_DO_VOLTAR_DO_FORMULARIO = "depois da tecla voltar no formulário sem mudança, a lista dos produtos não voltou"
MOTIVO_DO_GRUPO = "a escolha das categorias (Escolher o Grupo) não ficou como o robô pediu"
MOTIVO_DA_EXCLUSAO = "a lixeira do produto não abriu a confirmação esperada"


def sumidos_da_shopee():
    """Os itemId dos produtos que sumiram da Shopee, pela conferência dos anúncios dos posts (P364 1)."""
    import reposicao_shopee_video as reposicao
    return list(((db.ler_config(reposicao.CHAVE_DAS_REPOSICOES, {}) or {}).get("sumidos") or {}))


def _postados_para_a_vitrine(agora=None):
    """
    Os produtos dos vídeos postados nos últimos DIAS_DOS_POSTADOS dias (desde vv.INICIO_DA_VITRINE): o do vídeo de cada
    post do robô (sem os produtos a mais, que são o mesmo item de outras lojas, P59), com o nome da IA do cartão quando
    o post o levou (P265 1), e o de cada Postei ✅ do modo assistente. O post de Ver Produtos sem os números dos
    produtos vai pelos links (links_dos_produtos), que _produtos_para_a_vitrine segue até o anúncio.
    [{"item" ou "link_curto", "nome", "anuncio", "origem", "postado_em"}]
    """
    desde = max(vv.INICIO_DA_VITRINE, _momento(agora_br(agora) - timedelta(days=DIAS_DOS_POSTADOS)))
    postados = []
    for rascunho in listar("postado"):
        quando = rascunho["postado_em"] or ""
        if quando < desde:
            continue
        nomes, anuncios = list(rascunho.get("produtos") or []), anuncios_do(rascunho)
        alinhados = len(nomes) == len(anuncios)
        itens = list(rascunho.get("itens") or [])
        if itens:
            junto = len(itens) == len(nomes) and alinhados
            for i, item in enumerate(itens):
                if item.get("a_mais") or not str(item.get("item") or "").isdigit():
                    continue
                postados.append({"item": str(item["item"]), "origem": vv.DO_ROBO, "postado_em": quando,
                                 "nome": nomes[i] if junto and nomes[i] != anuncios[i] else "",
                                 "anuncio": anuncios[i] if junto else ""})
            continue
        links = list(rascunho.get("links_dos_produtos") or [])
        for i, link in enumerate(links):
            if link:
                junto = len(links) == len(nomes) and alinhados
                postados.append({"link_curto": link, "origem": vv.DO_ROBO, "postado_em": quando,
                                 "nome": nomes[i] if junto and nomes[i] != anuncios[i] else "",
                                 "anuncio": anuncios[i] if junto else ""})
    for item, quando in assistente.postei_com_a_hora(desde):
        postados.append({"item": str(item), "nome": "", "anuncio": "", "origem": vv.DO_ASSISTENTE,
                         "postado_em": quando or ""})
    return postados


async def _item_do_link_curto(link):
    """O itemId do produto a que o link curto leva (seguido até a página do produto); "" sem ele."""
    for endereco in await api_shopee.seguir_link(link):
        canonico = api_shopee.produto_do_link(endereco)
        if canonico:
            return canonico.rstrip("/").rsplit("/", 1)[-1]
    return ""


async def _mais_vendidos_para_a_vitrine(faltam, fora, agora=None):
    """
    As ofertas da API dos primeiros da lista dos mais vendidos da semana (lista_dos_mais_vendidos) que podem entrar
    hoje (vv.mais_vendidos_que_servem), até faltam: cada nome da lista buscado na API e casado pelo nome e pelo preço
    (na_lista_dos_mais_vendidos), até BUSCAS_DOS_MAIS_VENDIDOS buscas. fora: os itemId que já vão nesta vez.
    """
    achadas, servem, buscas = [], [], 0
    for item in sorted(lista_dos_mais_vendidos(agora), key=lambda i: i.get("posicao") or 0):
        if len(servem) >= faltam or buscas >= BUSCAS_DOS_MAIS_VENDIDOS:
            break
        if item.get("nota") and item["nota"] < vv.NOTA_MINIMA:
            continue
        buscas += 1
        nome = re.sub(r"(\.\.\.|…)\s*$", "", item.get("nome") or "").strip()
        try:
            ofertas = await api_shopee.buscar_ofertas_shopee(nome[:80], limite=10, sort_type=1)
        except Exception as e:
            logger.warning(f"⚠️ [Vitrine] A busca na API de um dos mais vendidos falhou: {type(e).__name__}")
            ofertas = []
        oferta = next((o for o in ofertas if str(o.get("itemId") or "") not in fora and na_lista_dos_mais_vendidos(
            o.get("productName") or "", assistente._numero(o.get("priceMin") or o.get("price")), [item])), None)
        if oferta:
            achadas.append(oferta)
            servem = vv.mais_vendidos_que_servem(achadas, agora)[:faltam]
    return servem, buscas


async def _produtos_para_a_vitrine(agora=None, limite=vv.POR_VEZ):
    """
    Os produtos que entram na vitrine nesta vez, até limite, na ordem: os postados que ainda não estão nela
    (vv.para_entrar) e, depois, os da lista dos mais vendidos. Cada um com o link do anúncio (o que leva ao produto),
    o nome do anúncio e o nome curto (o do cartão do vídeo do robô; sem ele, o da IA, como o do cartão, P265 1).
    O produto que a API não acha conta como uma vez em que não entrou (vv.anotar_falha).
    [{"item", "link", "anuncio", "nome", "origem"}], e as contagens para o registro.
    """
    postados = []
    for produto in _postados_para_a_vitrine(agora):
        if produto.get("link_curto"):
            item = await _item_do_link_curto(produto.pop("link_curto"))
            if not item:
                continue
            produto["item"] = item
        postados.append(produto)
    produtos, sem_anuncio = [], 0
    for produto in vv.para_entrar(postados, agora):
        if len(produtos) >= limite:
            break
        anuncio = await api_shopee.anuncio_do_item(produto["item"])
        if not anuncio:
            sem_anuncio += 1
            vv.anotar_falha(produto["item"])
            continue
        produtos.append(dict(produto, link=anuncio["link"], anuncio=produto.get("anuncio") or anuncio["nome"]))
    buscas = 0
    if len(produtos) < limite:
        faltam = min(limite - len(produtos), vv.MAIS_VENDIDOS_POR_DIA - vv.mais_vendidos_de_hoje(agora))
        if faltam > 0:
            mais, buscas = await _mais_vendidos_para_a_vitrine(faltam, {p["item"] for p in produtos}, agora)
            produtos += mais
    sem_nome = [p["anuncio"] for p in produtos if not p.get("nome") and p.get("anuncio")]
    contas = {"postados": len(postados), "sem_anuncio": sem_anuncio, "buscas": buscas,
              "nomes_pedidos": len(sem_nome), "nomes_da_ia": 0, "nomes_porque": ""}
    if sem_nome:
        try:
            nomes = await assistente.nomes_no_video(sem_nome)
        except Exception as e:
            logger.warning(f"⚠️ [Vitrine] Os nomes curtos da IA não vieram: {type(e).__name__}")
            nomes, contas["nomes_porque"] = {}, f"a IA não respondeu ({type(e).__name__})"
        for produto in produtos:
            if not produto.get("nome"):
                produto["nome"] = nomes.get(produto.get("anuncio") or "", "")
                contas["nomes_da_ia"] += bool(produto["nome"])
        if not contas["nomes_porque"] and contas["nomes_da_ia"] < len(sem_nome):
            contas["nomes_porque"] = "a régua do nome do cartão (assistente.nome_valido) deixou de fora"
    return produtos, contas


def _guardar_para_o_claude(d, passo):
    """Nas primeiras vezes da vitrine, a tela de cada passo nos casos, até TELAS_PARA_O_CLAUDE (P406 1)."""
    guardadas = int(vv.ler().get("telas_para_o_claude") or 0)
    if guardadas >= TELAS_PARA_O_CLAUDE:
        return
    db.atualizar_config(vv.CHAVE_DA_VITRINE, lambda dados: dados.update(telas_para_o_claude=guardadas + 1))
    casos_robo.guardar(d, "vitrine", "tela", f"vitrine: {passo}", passo=PROCESSO_DA_VITRINE)


def _ir_a_aba(d, aba):
    """O Gerenciamento de Produtos na aba (vv.ABA_DOS_PRODUTOS ou vv.ABA_DAS_CATEGORIAS); Parada sem ela."""
    for _ in range(2):
        lista = ps.elementos(tela(d))
        if vv.na_gestao(lista, aba):
            return
        if not vv.na_gestao(lista):
            break
        if aba == vv.ABA_DOS_PRODUTOS and vv.cartoes_na_tela(lista):
            # Já na aba Produtos, com a lista descida: a volta do formulário do produto a deixa no cartão editado
            # (Motorola, 20/12/2026, 08:19), e o Adicionar Produto, que diz a aba, fica no alto. O toque na aba já
            # aberta não sobe a lista.
            _subir_ate_o_alto(d)
            if vv.na_gestao(ps.elementos(tela(d)), aba):
                return
        tocar(d, aba, 3)
    for _ in range(3):
        if vv.na_gestao(ps.elementos(tela(d)), aba):
            return
        pausa(3)
    raise Parada(MOTIVO_SEM_A_GESTAO)


# O total de vídeos do Perfil na página da vitrine (vv.total_de_videos).
PROCESSO_DO_TOTAL = "total de vídeos do Perfil"


def _guardar_o_total_da_tela(d, agora=None):
    """O total de vídeos da página da vitrine que está na tela, guardado (vv.guardar_o_total); devolve o número, ou None sem ele."""
    total = vv.total_de_videos(ps.elementos(tela(d)))
    if total is not None:
        vv.guardar_o_total(total, agora)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_TOTAL, "lido" if total is not None else "a página não disse o total",
                                 ok=total is not None, agora=agora)
    return total


def anotar_o_total_de_videos(d, agora=None):
    """A página da vitrine aberta, só lendo, e o total de vídeos do Perfil guardado. Devolve o número, ou None sem ele."""
    ir_ao_inicio(d)
    seguir(d, CAMINHO_DA_VITRINE)
    return _guardar_o_total_da_tela(d, agora)


def _anotar_o_total_junto(d, agora=None):
    """
    Uma vez por dia, depois da vitrine: a vez dela que não teve o que fazer nem abriu a página, e o total é lido aqui. O erro não
    derruba a rodada.
    """
    if agora_br(agora).strftime("%Y-%m-%d") in vv.totais_de_videos():
        return
    try:
        anotar_o_total_de_videos(d, agora)
    except Verificacao:
        raise
    except Parada as e:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_TOTAL, "parou", e.motivo, ok=False, agora=agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao ler o total de vídeos: {type(e).__name__}")


def abrir_a_gestao_da_vitrine(d):
    """O Gerenciamento de Produtos da vitrine aberto pelo Eu, na aba Produtos. Parada sem ele."""
    ir_ao_inicio(d)
    seguir(d, CAMINHO_DA_VITRINE)
    # De passagem, o total de vídeos do Perfil, que fica nesta página.
    _guardar_o_total_da_tela(d)
    tocar(d, vv.TITULO_DA_GESTAO, 6)
    _ir_a_aba(d, vv.ABA_DOS_PRODUTOS)


def ler_as_categorias_da_vitrine(d):
    """Os nomes das categorias da vitrine (a aba Categoria, rolada até o Sem mais), e volta à aba Produtos."""
    _ir_a_aba(d, vv.ABA_DAS_CATEGORIAS)
    nomes, antes = [], None
    for _ in range(ROLADAS_NA_VITRINE + 1):
        lista = ps.elementos(tela(d))
        na_tela = vv.categorias_na_tela(lista)
        nomes += [nome for nome in na_tela if nome not in nomes]
        if vv.fim_da_lista(lista) or na_tela == antes:
            break
        antes = na_tela
        ps.rolar(d)
        pausa(2)
    _ir_a_aba(d, vv.ABA_DOS_PRODUTOS)
    return nomes


def _fechar_o_teclado(d):
    """Fecha o teclado aberto (a tecla voltar só com ele na tela: sem ele, ela fecharia a folha ou o formulário)."""
    if interacoes.teclado_aberto(tela(d)):
        d.press("back")
        pausa(2)


def _subir_ate_o_alto(d):
    """
    A lista da aba Produtos no alto: rola para cima até o Adicionar Produto, a 1ª linha dela, aparecer (ou os cartões
    pararem de mudar), e nunca mais que isso: puxada já no alto, a lista se atualiza, com a rodinha por cima do botão.
    """
    antes = None
    for _ in range(ROLADAS_NA_VITRINE):
        lista = ps.elementos(tela(d))
        nomes = [c["nome"] for c in vv.cartoes_na_tela(lista)]
        if vv.no_alto_da_lista(lista) or nomes == antes:
            return
        antes = nomes
        ps.rolar(d, para_cima=True)
        pausa(1)


def _abrir_o_adicionar(d):
    """
    A folha do Adicionar Produto (o Adicionar por Link de Importação e o Selecionar Produto). Com a rodinha do atualizar
    por cima do botão, o toque cai nela e nada abre (Motorola, 22/12/2026, 08:26): o robô espera ela sair e, com a lista
    ainda na tela, toca de novo.
    """
    for _ in range(TOQUES_NO_ADICIONAR):
        for _ in range(ESPERA_DA_RODINHA // 2):
            if not vv.atualizando(tela(d)):
                break
            pausa(2)
        tocar(d, vv.ADICIONAR_PRODUTO, 3)
        if not vv.na_gestao(ps.elementos(tela(d)), vv.ABA_DOS_PRODUTOS) or ps.achar(tela(d), vv.POR_LINK):
            return


def _achar_o_cartao(d, produto):
    """O cartão do produto na aba Produtos (vv.cartao_do_produto), do alto até o Sem mais; None sem ele."""
    _subir_ate_o_alto(d)
    antes = None
    for _ in range(ROLADAS_NA_VITRINE + 1):
        lista = ps.elementos(tela(d))
        cartoes = vv.cartoes_na_tela(lista)
        cartao = vv.cartao_do_produto(cartoes, produto)
        if cartao:
            return cartao
        nomes = [c["nome"] for c in cartoes]
        if vv.fim_da_lista(lista) or nomes == antes:
            return None
        antes = nomes
        ps.rolar(d)
        pausa(2)
    return None


def _importar(d, produto, nome):
    """
    Adicionar Produto → Adicionar por Link de Importação → o link do anúncio no campo → Adicionar à Vitrine → na folha
    Editar Nome do Produto, o nome curto no campo e o 2º Adicionar à Vitrine, que põe o produto na vitrine. Devolve
    (o que abriu depois: "lista" ou "formulario", se o nome ficou na folha). Parada no resto.
    """
    _abrir_o_adicionar(d)
    tocar(d, vv.POR_LINK, 3)
    campo = vv.campo_do_link(ps.elementos(tela(d)))
    if not campo:
        raise Parada(MOTIVO_SEM_A_FOLHA)
    d.click(*ps._centro(campo))
    pausa(1)
    _esperar_o_teclado(d)
    for _ in range(ESCRITAS_NO_CAMPO):
        ps.escrever(d, produto["link"])
        pausa(2)
        campo = vv.campo_do_link(ps.elementos(tela(d)))
        if campo and "".join(campo["texto"].split()) == produto["link"]:
            break
    else:
        raise Parada(MOTIVO_DO_LINK_NO_CAMPO)
    _fechar_o_teclado(d)
    if not vv.folha_de_importar(ps.elementos(tela(d))):
        raise Parada(MOTIVO_SEM_A_FOLHA)
    _guardar_para_o_claude(d, "o link no campo, antes do Adicionar à Vitrine")
    tocar(d, vv.ADICIONAR_A_VITRINE, 4)
    if not _esperar_a_tela(d, vv.folha_do_nome, ESPERA_DO_IMPORTAR):
        raise Parada(MOTIVO_SEM_A_FOLHA_DO_NOME)
    nome_ficou, _ = _escrever_o_nome(d, nome, vv.campo_da_folha_do_nome)
    if not vv.folha_do_nome(ps.elementos(tela(d))):
        raise Parada(MOTIVO_SEM_A_FOLHA_DO_NOME)
    _guardar_para_o_claude(d, "a folha Editar Nome do Produto, antes do 2º Adicionar à Vitrine")
    tocar(d, vv.ADICIONAR_A_VITRINE, 4)
    for _ in range(ESPERA_DO_IMPORTAR // 2):
        lista = ps.elementos(tela(d))
        if vv.no_formulario(lista):
            _guardar_para_o_claude(d, "o formulário depois do 2º Adicionar à Vitrine")
            return "formulario", nome_ficou
        if vv.na_gestao(lista, vv.ABA_DOS_PRODUTOS):
            _guardar_para_o_claude(d, "a lista depois do 2º Adicionar à Vitrine")
            return "lista", nome_ficou
        pausa(2)
    raise Parada(MOTIVO_DEPOIS_DE_IMPORTAR)


def _abrir_o_formulario(d, produto, cartao=None):
    """
    O lápis do cartão do produto (o cartão já achado, ou achado aqui): o formulário Editar Informações do Produto.
    Parada sem o cartão ou sem ele.
    """
    cartao = cartao or _achar_o_cartao(d, produto)
    if not cartao:
        raise Parada(MOTIVO_SEM_O_CARTAO)
    _tocar_no_ponto(d, tela(d), cartao["lapis"], 4)
    for _ in range(3):
        if vv.no_formulario(ps.elementos(tela(d))):
            return
        pausa(2)
    raise Parada(MOTIVO_SEM_O_FORMULARIO)


def _escrever_o_nome(d, nome, achar_o_campo=vv.campo_do_nome):
    """
    O nome no campo (o Nome do Produto do formulário ou, com achar_o_campo, o da folha Editar Nome do Produto), até
    ESCRITAS_NO_CAMPO vezes, e o teclado fechado. Devolve (o nome está no campo, o robô escreveu nele).
    """
    campo = achar_o_campo(ps.elementos(tela(d)))
    if not campo or not nome:
        return False, False
    if ps.mesmo_nome(campo["texto"], nome):
        return True, False
    d.click(*ps._centro(campo))
    pausa(1)
    _esperar_o_teclado(d)
    ficou = False
    for _ in range(ESCRITAS_NO_CAMPO):
        ps.escrever(d, nome)
        pausa(2)
        campo = achar_o_campo(ps.elementos(tela(d)))
        if campo and ps.mesmo_nome(campo["texto"], nome):
            ficou = True
            break
    _fechar_o_teclado(d)
    return ficou, True


def _sair_do_formulario(d, salvar):
    """
    Sai do formulário do produto: pelo Salvar, quando o robô mudou algo nele, ou pela tecla voltar, sem mudança (o
    Salvar fica cinza e não responde sem uma mudança, Motorola, 17/12/2026, 19:20). Conferido pela volta à lista dos
    produtos; Parada sem ela.
    """
    if not vv.no_formulario(ps.elementos(tela(d))):
        raise Parada(MOTIVO_SEM_O_FORMULARIO)
    if salvar:
        _guardar_para_o_claude(d, "o formulário preenchido, antes do Salvar")
        tocar(d, vv.SALVAR, 4)
    else:
        d.press("back")
        pausa(3)
    for _ in range(5):
        lista = ps.elementos(tela(d))
        if vv.na_gestao(lista) and not vv.no_formulario(lista):
            _ir_a_aba(d, vv.ABA_DOS_PRODUTOS)
            return
        confirmar = vv.salvar_da_janela(lista) if salvar else None
        if confirmar:
            # A janela "Salvar Informações do Produto" por cima do formulário (19/12/2026): o Salvar dela.
            d.click(*ps._centro(confirmar))
            pausa(3)
            continue
        pausa(2)
    if not salvar or not vv.no_formulario(ps.elementos(tela(d))):
        raise Parada(MOTIVO_DO_SALVAR if salvar else MOTIVO_DO_VOLTAR_DO_FORMULARIO)
    # O Salvar que não respondeu: a tela fica nos casos, e o formulário sai pela tecla voltar, sem salvar, para o
    # celular não ficar nele; o produto volta na vez seguinte (já no alto da lista, pelo lápis).
    parada = Parada(MOTIVO_DO_SALVAR)
    parada.caso_guardado = bool(casos_robo.guardar(d, "vitrine", "parou", MOTIVO_DO_SALVAR, passo=PROCESSO_DA_VITRINE))
    d.press("back")
    pausa(3)
    raise parada


def _cartao_no_alto(d, produto):
    """
    O cartão do produto entre os primeiros da lista (as TELAS_NO_ALTO primeiras telas), onde o produto novo entra: o
    que entrou numa vez que parou no meio não é importado de novo. None sem ele; a lista volta ao alto, onde fica o
    Adicionar Produto.
    """
    _subir_ate_o_alto(d)
    antes = None
    for volta in range(TELAS_NO_ALTO):
        lista = ps.elementos(tela(d))
        cartoes = vv.cartoes_na_tela(lista)
        cartao = vv.cartao_do_produto(cartoes, produto)
        if cartao:
            return cartao
        nomes = [c["nome"] for c in cartoes]
        if vv.fim_da_lista(lista) or nomes == antes or volta == TELAS_NO_ALTO - 1:
            break
        antes = nomes
        ps.rolar(d)
        pausa(2)
    _subir_ate_o_alto(d)
    return None


def _esperar_a_tela(d, condicao, segundos=9):
    """A lista da tela quando a condição vale, relida a cada 3 s por até segundos; None sem ela."""
    for volta in range(max(1, segundos // 3) + 1):
        lista = ps.elementos(tela(d))
        if condicao(lista):
            return lista
        if volta < max(1, segundos // 3):
            pausa(3)
    return None


def _linha_no_grupo(d, nome):
    """
    A linha da categoria no Escolher o Grupo (vv.linhas_do_grupo): na tela, e senão rolando a lista até o alto e
    depois até o fim (até a lista parar de mudar). None sem ela.
    """
    for para_cima in (None, True, False):
        antes = None
        for _ in range(ROLADAS_NO_GRUPO + 1):
            linhas = vv.linhas_do_grupo(tela(d))
            linha = vv.linha_da_categoria_no_grupo(linhas, nome)
            if linha:
                return linha
            nomes = [l["nome"] for l in linhas]
            if para_cima is None or nomes == antes:
                break
            antes = nomes
            ps.rolar(d, para_cima=para_cima)
            pausa(1)
    return None


def _criar_o_grupo(d, nova):
    """
    A categoria nova pelo Adicionar Novo do Escolher o Grupo: o nome na janela Novo Nome do Grupo e o Confirmar dela;
    o nome que não fica no campo sai pelo Cancelar (a janela não fecha com a tecla voltar). Devolve se a janela
    confirmou. Parada sem a janela.
    """
    tocar(d, vv.ADICIONAR_NOVO, 3)
    lista = _esperar_a_tela(d, vv.janela_do_grupo_novo, 6)
    campo = vv.campo_do_grupo_novo(lista or [])
    if not campo:
        raise Parada(MOTIVO_DO_GRUPO)
    d.click(*ps._centro(campo))
    pausa(1)
    _esperar_o_teclado(d)
    ps.escrever(d, nova)
    pausa(2)
    campo = vv.campo_do_grupo_novo(ps.elementos(tela(d)))
    escrito = bool(campo) and vv._simples(campo["texto"]) == vv._simples(nova)
    # Com o teclado aberto, a tecla voltar só fecha o teclado: a janela fica.
    _fechar_o_teclado(d)
    xml = tela(d)
    botao = vv.botao_da_janela(ps.elementos(xml), vv.CONFIRMAR if escrito else vv.CANCELAR)
    if not botao:
        raise Parada(MOTIVO_DO_GRUPO)
    _tocar_no_ponto(d, xml, ps._centro(botao), 3)
    xml = tela(d)
    if vv.janela_do_grupo_novo(ps.elementos(xml)):
        cancelar = vv.botao_da_janela(ps.elementos(xml), vv.CANCELAR)
        if not cancelar:
            raise Parada(MOTIVO_DO_GRUPO)
        _tocar_no_ponto(d, xml, ps._centro(cancelar), 3)
        return False
    return escrito


def _escolher_as_categorias(d, escolhidas, nova):
    """
    No formulário do produto: a linha Categoria abre o Escolher o Grupo; a nova (quando a IA pediu) é criada pelo
    Adicionar Novo, e cada categoria pedida fica marcada (o robô nunca desmarca: as que já estavam marcadas ficam). O
    Confirmar (só vale com uma mudança; sem ela, a tecla voltar) volta ao formulário. Devolve as pedidas que ficaram
    marcadas e se o robô mudou o Escolher o Grupo. Parada sem ele ou sem a volta ao formulário.
    """
    rotulo, _ = vv.linha_da_categoria(ps.elementos(tela(d)))
    if not rotulo:
        raise Parada(MOTIVO_DO_GRUPO)
    _tocar_no_ponto(d, tela(d), ps._centro(rotulo), 3)
    if not _esperar_a_tela(d, vv.na_escolha_do_grupo):
        raise Parada(MOTIVO_DO_GRUPO)
    pedidas, mudou, ficaram = list(escolhidas), False, []
    if nova and _criar_o_grupo(d, nova):
        # A categoria criada já muda o Escolher o Grupo: o Confirmar vale mesmo que ela venha marcada.
        pedidas.append(nova)
        mudou = True
    for nome in pedidas:
        linha = _linha_no_grupo(d, nome)
        if linha and not linha["marcada"]:
            _tocar_no_ponto(d, tela(d), linha["ponto"], 2)
            linha = vv.linha_da_categoria_no_grupo(vv.linhas_do_grupo(tela(d)), nome)
            mudou = True
        if linha and linha["marcada"]:
            ficaram.append(nome)
    _guardar_para_o_claude(d, "o Escolher o Grupo antes do Confirmar")
    if mudou:
        tocar(d, vv.CONFIRMAR, 3)
    else:
        d.press("back")
        pausa(2)
    if not _esperar_a_tela(d, vv.no_formulario):
        raise Parada(MOTIVO_DO_GRUPO)
    return ficaram, mudou


def _por_na_vitrine(d, produto, escolhidas, nova):
    """
    Um produto na vitrine: importado pelo link, com o nome curto na folha Editar Nome do Produto, e, no formulário do
    lápis, o nome (se não ficou na folha) e as categorias. O produto que já está no alto da lista (de uma vez que parou
    no meio) não é importado de novo. Sem nada a mudar, o formulário nem abre. Devolve (o nome ficou, as categorias
    que ficaram, já estava na lista). Parada na tela que o robô não conhece (o caso fica guardado).
    """
    nome = vv.nome_na_vitrine(produto.get("nome"), produto.get("anuncio"))
    ja_estava = _cartao_no_alto(d, produto) is not None
    depois, na_folha = ("lista", False) if ja_estava else _importar(d, produto, nome)
    if depois == "lista" and not (escolhidas or nova) and (na_folha or not produto.get("nome")):
        return na_folha, [], ja_estava
    if depois == "lista":
        _abrir_o_formulario(d, produto)
    nome_ficou, escreveu = _escrever_o_nome(d, nome) if produto.get("nome") else (na_folha, False)
    ficaram, confirmou = _escolher_as_categorias(d, escolhidas, nova) if (escolhidas or nova) else ([], False)
    # O nome que não ficou não é salvo pela metade: só o que ficou, ou as categorias confirmadas, pedem o Salvar.
    _sair_do_formulario(d, salvar=(escreveu and nome_ficou) or confirmou)
    return nome_ficou or na_folha, ficaram, ja_estava


def _tirar_da_vitrine(d, produto):
    """
    O produto sai da vitrine pela lixeira do cartão e a confirmação (vv.botao_de_excluir). Devolve se saiu; o que já
    não está na lista conta como fora. Parada sem a confirmação esperada (o caso fica guardado e nada é tocado).
    """
    cartao = _achar_o_cartao(d, produto)
    if not cartao:
        return True
    _tocar_no_ponto(d, tela(d), cartao["lixeira"], 3)
    xml = tela(d)
    botao = vv.botao_de_excluir(ps.elementos(xml))
    _guardar_para_o_claude(d, "a confirmação da lixeira")
    if not botao:
        casos_robo.guardar(d, "vitrine", "parou", MOTIVO_DA_EXCLUSAO, passo=PROCESSO_DA_VITRINE)
        d.press("back")
        pausa(2)
        raise Parada(MOTIVO_DA_EXCLUSAO)
    _tocar_no_ponto(d, xml, ps._centro(botao), 4)
    _ir_a_aba(d, vv.ABA_DOS_PRODUTOS)
    return vv.cartao_do_produto(vv.cartoes_na_tela(ps.elementos(tela(d))), produto) is None


def _categorias_depois(d, produtos, categorias, resumo, novos):
    """
    Os produtos que entraram sem categoria numa vez de antes (vv.sem_categoria) ganham as da IA pelo lápis deles, como
    no _por_na_vitrine; os que entraram nesta vez (novos, os itemId) já tiveram a vez deles. Sem a resposta da IA,
    nenhum segue (ficam para a vez seguinte), e o produto que já não está na lista sai da conta da vitrine.
    """
    for produto in produtos:
        if produto["item"] in novos:
            continue
        escolhidas, nova, porque = asyncio.run(vv.categorias_pela_ia(produto.get("anuncio") or produto.get("nome"),
                                                                     categorias))
        if not (escolhidas or nova):
            motivo = f"depois: {porque or 'a IA não escolheu nenhuma'}"
            resumo["porques"][motivo] = resumo["porques"].get(motivo, 0) + 1
            if porque.startswith("a IA não respondeu"):
                return
            vv.anotar_tentativa_da_categoria(produto["item"])
            continue
        cartao = _achar_o_cartao(d, produto)
        if not cartao:
            vv.anotar_saida(produto["item"])
            continue
        _abrir_o_formulario(d, produto, cartao)
        ficaram, confirmou = _escolher_as_categorias(d, escolhidas, nova)
        _sair_do_formulario(d, salvar=confirmou)
        if nova and nova in ficaram:
            categorias.append(nova)
            vv.anotar_categorias(categorias)
            resumo["novas"] += 1
            resumo["categorias"] = len(categorias)
        if ficaram:
            vv.anotar_as_categorias_do_produto(produto["item"], ficaram)
            resumo["depois"] += 1
        else:
            vv.anotar_tentativa_da_categoria(produto["item"])


def _resumo_da_vez(contas, entraram, resumo):
    """O resumo da vez para o registro e o passo do explorar: só números e motivos fixos do código."""
    porques = "; ".join(f"{n} {p}" for p, n in sorted(resumo["porques"].items())) or "nenhum"
    nomes = (f"nome curto da IA: {contas.get('nomes_da_ia', 0)} de {contas.get('nomes_pedidos', 0)}"
             + (f" ({contas['nomes_porque']})" if contas.get("nomes_porque") else ""))
    return (f"{sum(entraram.values())} entrou(aram) "
            f"({', '.join(f'{n} de {o}' for o, n in entraram.items()) or 'nenhum'}); {resumo['sairam']} saiu(íram); "
            f"{resumo['ja_estavam']} já estava(m) no alto da lista; {resumo['sem_nome']} sem o nome curto ({nomes}); "
            f"{resumo['sem_categoria']} sem categoria (por quê: {porques}); "
            f"{resumo.get('depois', 0)} de antes, sem categoria, com ela agora; {resumo['categorias']} categoria(s), "
            f"{resumo['novas']} nova(s); {contas.get('sem_anuncio', 0)} sem o anúncio na API")


def atualizar_a_vitrine(d, agora=None, limite=vv.POR_VEZ, tentativa_do_dia=True):
    """
    A vez do dia da vitrine do afiliado (P406 1): os produtos que entram (_produtos_para_a_vitrine, antes de tocar no
    celular), as categorias lidas, cada produto posto (_por_na_vitrine, com as categorias da IA), os que entraram sem
    categoria numa vez de antes com as da IA agora (_categorias_depois) e os sumidos tirados (_tirar_da_vitrine). A
    tentativa conta como a do dia mesmo quando para; a do passo do explorar (tentativa_do_dia=False) não conta. O resumo
    (só números e motivos fixos) fica no registro e na chave, também o da vez que para (vv.anotar_resumo). Devolve
    (quantos entraram, quantos saíram).
    """
    momento = agora_br(agora)
    if tentativa_do_dia:
        vv.anotar_a_vez(momento)
    produtos, contas = asyncio.run(_produtos_para_a_vitrine(momento, limite))
    sair = vv.para_sair(sumidos_da_shopee())
    sem_categoria = vv.sem_categoria()
    if not produtos and not sair and not sem_categoria:
        texto = (f"{contas['postados']} postado(s) na semana, todos na vitrine; "
                 f"{contas['buscas']} busca(s) nos mais vendidos")
        vv.anotar_resumo(f"nada a fazer: {texto}", momento)
        registro_processos.registrar(REGISTRO, PROCESSO_DA_VITRINE, "nada a fazer", texto, ok=None, agora=momento)
        return 0, 0
    entraram = {}
    resumo = {"sairam": 0, "ja_estavam": 0, "sem_nome": 0, "sem_categoria": 0, "novas": 0, "categorias": 0,
              "depois": 0, "porques": {}}
    try:
        abrir_a_gestao_da_vitrine(d)
        categorias = ler_as_categorias_da_vitrine(d)
        vv.anotar_categorias(categorias)
        resumo["categorias"] = len(categorias)
        for produto in produtos:
            escolhidas, nova, porque = asyncio.run(vv.categorias_pela_ia(
                produto.get("anuncio") or produto.get("nome"), categorias))
            try:
                nome_ficou, ficaram, ja_estava = _por_na_vitrine(d, produto, escolhidas, nova)
            except Parada:
                vv.anotar_falha(produto["item"])
                raise
            if nova and nova in ficaram:
                categorias.append(nova)
                vv.anotar_categorias(categorias)
                resumo["novas"] += 1
                resumo["categorias"] = len(categorias)
            vv.anotar_entrada(dict(produto, nome=vv.nome_na_vitrine(produto.get("nome"), produto.get("anuncio"))
                                   if nome_ficou else ""), ficaram, momento)
            entraram[produto["origem"]] = entraram.get(produto["origem"], 0) + 1
            resumo["ja_estavam"] += ja_estava
            resumo["sem_nome"] += not nome_ficou
            if not ficaram:
                resumo["sem_categoria"] += 1
                motivo = porque or "a categoria da IA não ficou marcada"
                resumo["porques"][motivo] = resumo["porques"].get(motivo, 0) + 1
        _categorias_depois(d, sem_categoria, categorias, resumo, {produto["item"] for produto in produtos})
        for produto in sair:
            if _tirar_da_vitrine(d, produto):
                vv.anotar_saida(produto["item"])
                resumo["sairam"] += 1
    except Parada as e:
        vv.anotar_resumo(f"parou ({e.motivo}) depois de: {_resumo_da_vez(contas, entraram, resumo)}", momento)
        raise
    texto = _resumo_da_vez(contas, entraram, resumo)
    vv.anotar_resumo(texto, momento)
    registro_processos.registrar(REGISTRO, PROCESSO_DA_VITRINE, "atualizada", texto, ok=True, agora=momento)
    voltar(d, "Eu")
    return sum(entraram.values()), resumo["sairam"]


def vitrine_pendente(agora=None):
    """A vez do dia da vitrine ainda não saiu (vv.vitrine_pendente)."""
    return vv.vitrine_pendente(agora)


def _atualizar_a_vitrine_junto(d, agora=None, no_curso=False):
    """
    A vez do dia da vitrine, depois das leituras da Saúde; o erro não derruba a rodada. Na pausa do curso (no_curso),
    a lista dos mais vendidos, que a rodada de lá não lê, é lida antes quando já não vale (P406 1).
    """
    if not vitrine_pendente(agora):
        return
    if no_curso and not lista_dos_mais_vendidos(agora) and vv.mais_vendidos_de_hoje(agora) < vv.MAIS_VENDIDOS_POR_DIA:
        _ler_os_mais_vendidos_junto(d, agora)
    try:
        atualizar_a_vitrine(d, agora)
    except (Parada, Verificacao) as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] A vitrine parou: {ps.mascarar(getattr(e, 'motivo', ''))}")
        if isinstance(e, Parada) and not e.caso_guardado:
            casos_robo.guardar(d, "vitrine", "parou", e.motivo, passo=PROCESSO_DA_VITRINE, agora=agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DA_VITRINE, "parou",
                                     getattr(e, "motivo", "") or "a Verificação na tela", ok=False, agora=agora)
        if isinstance(e, Verificacao):
            raise
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro na vitrine: {type(e).__name__}")
        casos_robo.guardar(d, "vitrine", "erro", type(e).__name__, passo=PROCESSO_DA_VITRINE, agora=agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DA_VITRINE, f"erro ({type(e).__name__})", ok=False,
                                     agora=agora)


def medicao_da_capa(agora=None):
    """
    A comparação da capa com chamada (P76) com os vídeos postados nos últimos
    DIAS_DA_COMPARACAO dias; depois que o Rafael liga a capa, só os de depois.
    """
    limite = _momento(agora_br(agora) - timedelta(days=DIAS_DA_COMPARACAO))
    return visualizacoes.comparar([r for r in listar("postado") if (r["postado_em"] or "") >= limite],
                                  ler_config().get("capa_com_chamada_desde"))


# --- Canal Afiliados: o vídeo postado vai à fila do canal ---

PROCESSO_DO_CANAL = "canal afiliados: vídeo para a fila"


def levar_ao_canal(rascunho, link_post):
    """
    O vídeo aprovado e postado vai à fila do Canal Afiliados, com o link do post e os links
    dos produtos: o robô deixa o pedido (pedidos_do_canal), e o bot_mestre põe na fila no
    padrão do canal. Sem o link do post, não vai, e o aviso diz (P63). Nada aqui desfaz
    nem segura o post. Decisões do Rafael (28/10, P62 a P64): DECISOES.md, Shopee Vídeo.
    O vídeo do pack comprado não vai ao canal (pack_de_videos.so_do_rafael).
    """
    try:
        if pack_de_videos.so_do_rafael(rascunho.get("id_video")):
            registro_processos.registrar(REGISTRO, PROCESSO_DO_CANAL, "de fora - vídeo do pack")
            return
        if not link_post:
            # Falha do robô (o caminho do Copiar link): o checkup cobra a que se repete.
            registro_processos.registrar(REGISTRO, PROCESSO_DO_CANAL, "de fora - sem o link do post", ok=False)
            avisar("📺 Canal Afiliados: o vídeo que postei não foi para a fila do canal, porque não consegui "
                   "copiar o link do post na Shopee Vídeo (sem o link, ele não vai).")
            return
        produtos = produtos_para_o_canal(rascunho)
        numeros = numeros_dos_produtos([endereco for _, endereco in produtos])
        # O preço do produto do vídeo, para o preço com o cupom do vídeo com valor e mínimo no post (P338 1).
        preco = preco_para_o_canal(produtos[0][1] if produtos else "")
        pedidos_do_canal.pedir(rascunho["id"], rascunho["arquivo"], link_post, [link for link, _ in produtos],
                               (rascunho["produtos"] or [""])[0], numeros=numeros, preco=preco)
        # Quantos produtos vão com a nota e os vendidos no post do canal (P326 2): só a contagem.
        com_prova = sum(1 for numero in numeros if prova_do_produto(numero))
        registro_processos.registrar(REGISTRO, PROCESSO_DO_CANAL, "pedido",
                                     f"com a nota e os vendidos: {com_prova} de {len(numeros)}", ok=True)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O vídeo não foi para o Canal Afiliados: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_CANAL, f"erro ({type(e).__name__})", ok=False)
        avisar("📺 Canal Afiliados: o vídeo que postei não foi para a fila do canal (o pedido não foi guardado).")


def preco_para_o_canal(endereco, agora=None):
    """
    O "a partir de" do produto do vídeo pela API de afiliado, para o preço com o cupom no post do Canal Afiliados
    (P338 1); None sem ele. Só pergunta à API com um cupom do vídeo com valor e mínimo valendo agora.
    """
    if not endereco or not cupons_com_minimo(agora):
        return None
    try:
        return asyncio.run(api_shopee.preco_do_anuncio(endereco))
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O preço do produto para o cupom não veio: {type(e).__name__}")
        return None


def linha_do_cupom_no_canal(preco, dia_do_post, agora=None):
    """
    A linha do preço com o cupom do vídeo com valor e mínimo no post do Canal Afiliados (P338 1): quando o cupom vale
    agora para o produto e ainda vale no fim do dia em que o post sai (dia_do_post, "AAAA-MM-DD"; a fila do canal
    posta ao longo do dia), com a data em que ele acaba, chamando para comprar pelo vídeo. "" sem ele.
    """
    cupom = cupom_para_o_preco(preco, agora)
    if not cupom or (cupom.get("ate") or "") < f"{dia_do_post} 23:59:59":
        return ""
    ate = datetime.strptime(cupom["ate"][:10], "%Y-%m-%d").strftime("%d/%m")
    if cupom.get("restrito"):
        # Com restrição de produtos nas Condições, o cupom sem o preço com ele (P360 1).
        return (f"🎟️ Comprando pelo vídeo, o cupom de {ps.em_reais(cupom['desconto'])} em compras acima de "
                f"{ps.em_reais(cupom['minimo'])} (até {ate}) vale em produtos selecionados: confira no carrinho")
    if cupom.get("sem_folga"):
        # O produto abaixo do mínimo mais a folga, que o desconto da loja no carrinho pode tirar do mínimo: o cupom sem
        # o preço com ele (P388 1).
        return (f"🎟️ Comprando pelo vídeo, vale o cupom de {ps.em_reais(cupom['desconto'])} em compras acima de "
                f"{ps.em_reais(cupom['minimo'])} (até {ate}): confira no carrinho se a compra passa do mínimo")
    return (f"🎟️ Comprando pelo vídeo, com o cupom de {ps.em_reais(cupom['desconto'])} em compras acima de "
            f"{ps.em_reais(cupom['minimo'])} (até {ate}): a partir de {preco_com_o_cupom(cupom)}")


def links_para_o_canal(rascunho):
    """Os links de afiliado dos produtos do rascunho, com a etiqueta do Canal Afiliados (produtos_para_o_canal)."""
    return [link for link, _ in produtos_para_o_canal(rascunho)]


def numeros_dos_produtos(enderecos):
    """
    A (nota, vendidos) de cada endereço de produto, pela API de afiliado, na hora em que o vídeo vai ao canal: a nota
    e os vendidos no post do Canal Afiliados e do Grupo Público (P326 2). None no que a API não dá. Escolha do Rafael:
    DECISOES.md, Canal principal.
    """
    numeros = []
    for endereco in enderecos:
        try:
            numeros.append(asyncio.run(api_shopee.nota_e_vendidos(endereco)))
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] A nota e os vendidos do produto não vieram: {type(e).__name__}")
            numeros.append(None)
    return numeros


def produtos_para_o_canal(rascunho):
    """
    [(o link de afiliado, o endereço do anúncio)] de cada produto do rascunho, com a etiqueta do Canal Afiliados. No
    link de produto, o do produto anexado (o do link ou o da troca, P33) e os dos produtos a
    mais (P59), na ordem do post; no vídeo de Ver Produtos, cada produto anexado pelo link dele
    no rascunho (links_dos_produtos: o achado pelo nome, o trocado pelo da loja que paga mais,
    P57, e o a mais, P66), que leva ao anúncio exato do post, e o sem link achado na API pelo
    nome (como a foto da edição, P39); o que não se acha fica de fora. A API que falha deixa o
    link original, e o Rafael fica sabendo, como em todo robô que troca link (06/10:
    DECISOES.md, Canal Viral).
    """
    destino = asyncio.run(link_para_converter(rascunho["link"]))
    if eh_video(destino):
        # O produto sem link é achado na API pelo nome do anúncio, não pelo da IA no cartão (P265 1).
        nomes = anuncios_do(rascunho)
        curtos = rascunho.get("links_dos_produtos") or []
        curtos = curtos if len(curtos) == len(nomes) else [""] * len(nomes)
        enderecos = [(api_shopee.produto_do_link(asyncio.run(link_para_converter(curto))) if curto else None)
                     or oferta_pelo_nome(nome).get("productLink") for nome, curto in zip(nomes, curtos)]
    else:
        enderecos = [destino] + [produto.get("endereco") or asyncio.run(link_para_converter(produto["link"]))
                                 for produto in rascunho.get("mais_produtos") or []]
    produtos = []
    for endereco in filter(None, enderecos):
        link = asyncio.run(api_shopee.converter_link_shopee(
            endereco, [api_shopee.ETIQUETA_CANAL_AFILIADOS, etiquetas_dos_links.VIDEO])) or endereco
        if link not in [ja for ja, _ in produtos]:
            produtos.append((link, endereco))
    return produtos


def apagar_do_app(d, rascunho):
    """
    Apaga do app o rascunho que o Rafael recusou. Confere antes, abrindo-o, que é o
    rascunho recusado; volta para a lista (o rascunho continua salvo) → Selecionar → o
    rascunho → "Excluir (1)" → a janela "Excluir vídeos selecionados?" → Confirmar.
    Com outro número no Excluir, para sem apagar nada.
    """
    abrir_rascunho(d, rascunho)
    voltar(d, "Selecionar")
    quadros = quadros_da_lista(tela(d))
    posicao = posicao_no_app(rascunho)
    tocar(d, "Selecionar", 3)
    d.click(*ps._centro(quadros[posicao]))
    pausa(2)
    if not tem(tela(d), "Excluir (1)"):
        raise Parada("a lista não marcou só o rascunho recusado para excluir")
    tocar(d, "Excluir (1)", 3)
    if not tem(tela(d), "Excluir vídeos selecionados?"):
        raise Parada("a confirmação de excluir não apareceu")
    tocar(d, "Confirmar", 6)
    atualizar(rascunho["id"], estado="apagado")
    return "rascunho recusado apagado"


def de_ver_produtos(rascunho):
    """O rascunho é de um vídeo de Ver Produtos (os produtos do criador, um link por produto)?"""
    return bool(rascunho.get("links_dos_produtos") or (rascunho.get("edicao") or {}).get("curtir"))


def produtos_para_refazer(rascunho):
    """
    Os produtos do rascunho na ordem do post, para o robô curtir de novo ao refazer o rascunho no app: no de
    link de produto, com o link de cada um (o 1º é o do vídeo, os outros os produtos a mais); no de Ver
    Produtos (P202 1), o que ele guardou: o do criador sem link (o nome da página dele, achado na lista do
    Ver Produtos) e o trocado e o a mais com o link. [] sem o jeito de curtir algum. O nome é o do anúncio, não o da
    IA no cartão (P265 1).
    """
    nomes = anuncios_do(rascunho)
    if de_ver_produtos(rascunho):
        curtir = (rascunho.get("edicao") or {}).get("curtir") or []
        if not nomes or len(curtir) != len(nomes) or not all(c.get("nome") for c in curtir):
            return []
        return [{"nome": c["nome"], "link": c.get("link") or "", "do_video": True} for c in curtir]
    links = [rascunho.get("link") or ""] + [p.get("link") or "" for p in rascunho.get("mais_produtos") or []]
    if not nomes or len(links) != len(nomes) or not all(links):
        return []
    return [{"nome": nome, "link": link, "do_video": n == 0} for n, (nome, link) in enumerate(zip(nomes, links))]


def _guardar_a_versao_de_antes(rascunho):
    """
    A versão de antes do rascunho refeito no app ganha um registro próprio, recusado (o robô a apaga do app
    como os recusados, conferindo antes o título e os produtos), no lugar dela na lista do app (no_app_em) e
    com versao_de, para não contar como rascunho do dia. Devolve o id dele.
    """
    antigo = criar(rascunho["id_video"])
    atualizar(antigo, estado="recusado", criado_em=rascunho["criado_em"],
              no_app_em=rascunho.get("no_app_em") or rascunho["criado_em"], versao_de=str(rascunho["id"]),
              titulo=rascunho["titulo"], produtos=rascunho["produtos"], anuncios=rascunho.get("anuncios") or [],
              link=rascunho["link"], mais_produtos=rascunho.get("mais_produtos") or [], arquivo=rascunho["arquivo"],
              print=rascunho["print"], fonte=rascunho.get("fonte"), rotulo_ia=rascunho.get("rotulo_ia"),
              aprovado_em=_momento(), motivo="a versão de antes do Editar ✏️")
    return antigo


def refazer_no_app(d, rascunho, agora=None):
    """
    O rascunho que o Rafael editou (Editar ✏️) e aprovou, refeito no app com a nova versão do vídeo (P192 1):
    o app não deixa trocar o vídeo de um rascunho, então o robô curte de novo os produtos (os mesmos links),
    põe a nova versão na galeria com um nome só dela, faz o rascunho do zero (os mesmos produtos, na mesma
    ordem, e o mesmo título), confere a tela final e salva. Só com o novo salvo, a versão de antes sai do app
    (_guardar_a_versao_de_antes e apagar_do_app); o que não sair dela na hora fica para a próxima rodada, como
    um recusado. O rascunho passa a ser o novo e ganha a hora de ir ao ar. No fim, descurte o que curtiu.
    """
    nova = rascunho.get("nova_versao") or {}
    arquivo, versao = nova.get("arquivo"), int(nova.get("versao") or 2)
    if not arquivo or not os.path.exists(arquivo):
        raise Parada("a nova versão do vídeo não está mais no servidor")
    produtos = produtos_para_refazer(rascunho)
    if not produtos:
        raise Parada("o rascunho não tem como curtir de novo cada produto para refazer no app")
    video = dict(video_do_rascunho(rascunho), arquivo=arquivo)
    curtidos, verificacao = [], False
    try:
        # No de Ver Produtos, pelo mesmo caminho do rascunho: a lista do vídeo do criador (P202 1).
        feitos = (_curtir_de_novo_pelo_ver_produtos(d, video, produtos, curtidos) if de_ver_produtos(rascunho)
                  else _curtir_os_produtos(d, video, produtos, curtidos))
        if len(feitos) != len(produtos):
            raise Parada(f"não consegui curtir de novo {len(produtos) - len(feitos)} de {len(produtos)} produto(s)")
        ir_ao_perfil(d)
        if not ps.por_na_galeria(d, arquivo, nome_na_galeria(rascunho["id"], versao)):
            raise Parada("a nova versão do vídeo não apareceu na galeria do celular")
        abrir_galeria(d, agora)
        marcar_so_o_mais_novo(d)
        seguir(d, CAMINHO_EDICAO[:1])
        efeitos_na_edicao(d)
        seguir(d, CAMINHO_EDICAO[1:])
        # Todos os produtos de antes, na mesma ordem: o que não anexa para tudo (nenhum é "a mais" aqui). Cada um
        # procurado pelo nome do anúncio e com o nome da IA de antes no cartão; o que fica é o da tela (P265 1).
        nomes, anuncios = anuncios_do(rascunho), []
        anexados, no_post = anexar_os_produtos(d, video, nomes, (), lista_limpa(), novos=nomes_da_ia_do(rascunho),
                                               anuncios=anuncios)
        if len(anuncios) != len(anexados):
            anuncios = list(anexados)
        if len(no_post) != len(nomes):
            raise Parada(f"o rascunho novo ficou com {len(no_post)} de {len(nomes)} produto(s)")
        escrever_a_legenda(d, rascunho["titulo"])
        _conferir(ps.conferir_tela_final(d, dict(video_do_rascunho(rascunho), produtos=anexados)))
        _conferir(ps.desligar_a_reutilizacao(d), do_video=False)
        _conferir(ps.ajustar_rotulo_de_ia(d, bool(rascunho.get("rotulo_ia"))))
        print_tela = os.path.join(PASTA_RASCUNHOS, f"{rascunho['id']}_nova_{versao}.png")
        d.screenshot(print_tela)
        tocar(d, "@tv_drafts_box", 12)
        if tem(tela(d), "@btn_post"):
            raise Parada("toquei em Rascunhos, mas o app continuou na tela final")
        # O novo está salvo: a versão de antes ganha o registro dela, e o rascunho passa a ser o novo.
        antigo = _guardar_a_versao_de_antes(rascunho)
        escolhas = edicao_video.escolhas_certas((rascunho.get("edicao") or {}).get("escolhas"))
        escolhas.update(miniatura=nova.get("miniatura") or escolhas["miniatura"], legenda=bool(nova.get("legenda")))
        atualizar(rascunho["id"], arquivo=arquivo, print=print_tela, no_app_em=_momento(agora), nova_versao={},
                  produtos=anexados, anuncios=anuncios,
                  edicao=dict(rascunho.get("edicao") or {}, versoes=versao, escolhas=escolhas), estado="aprovado",
                  postar_em=None, falhas_ao_postar="0", postar_agora_em=None, motivo="")
        espalhar_os_aprovados(ler_config(), agora)
        quando = (pegar(rascunho["id"]) or {}).get("postar_em")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_REFAZER, "refeito no app",
                                     f"{len(nomes)} produto(s), versão {versao}", ok=True, agora=agora)
        apagado = ""
        try:
            apagar_do_app(d, pegar(antigo))
            apagado = "apaguei a versão de antes."
        except Parada as e:
            # Fica recusada: a próxima rodada tenta de novo, conferindo o título e os produtos antes.
            registro_processos.registrar(REGISTRO, PROCESSO_DO_REFAZER, "a versão de antes ficou", e.motivo,
                                         ok=False, agora=agora)
            apagado = f"a versão de antes ainda não saiu do celular ({e.motivo}): tento de novo na próxima rodada."
        avisar(f"✏️ Robô da Shopee Vídeo: refiz no celular o rascunho que você editou e {apagado} Ele vai ao ar "
               f"por volta de {quando[11:16]} e fica em Aprovados para Postar ⏳ até lá.")
        return "rascunho editado refeito no app"
    except Verificacao:
        # Na Verificação o robô para sem tocar em mais nada: a curtida fica para as 4h.
        verificacao = True
        if curtidos:
            gravar_estado(favoritos_limpos=False)
        raise
    finally:
        if not verificacao:
            descurtir_no_fim(d, video, curtidos)


def faxina_dos_arquivos(d):
    """
    O vídeo e o print de cada rascunho são a memória só deste robô, para aquele rascunho:
    ficam no servidor e na galeria do celular enquanto ele espera a aprovação ou a vez de
    ir ao ar, e saem depois de usados (postado, apagado do app, ou o preparo que parou no
    meio). Do rascunho fica só a linha no banco, que impede o mesmo vídeo de voltar. Roda
    no fim de cada rodada que mexeu no celular, ainda dentro da trava: nenhum rascunho
    está sendo preparado ao mesmo tempo. Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    guardar = {rascunho["id"] for rascunho in listar(*NO_APP)}
    usados = {}
    for nome in os.listdir(PASTA_RASCUNHOS) if os.path.isdir(PASTA_RASCUNHOS) else []:
        achado = ARQUIVO_NO_SERVIDOR.match(nome)
        if achado and int(achado.group(1)) not in guardar:
            usados.setdefault(int(achado.group(1)), []).append(os.path.join(PASTA_RASCUNHOS, nome))
    for ident, arquivos in sorted(usados.items()):
        # A cópia do servidor sai só depois da galeria: é ela que lembra o que falta tirar
        # do celular, se ele cair no meio. Com o Editar ✏️, cada versão que foi à galeria (e a que pode
        # ter ido numa vez que parou no meio) também sai (P192 1).
        try:
            edicao = (pegar(ident) or {}).get("edicao") or {}
            ultima = int(edicao.get("versoes") or 1) + (1 if edicao else 0)
            for versao in range(1, ultima + 1):
                caminho = f"{ps.GALERIA}/{nome_na_galeria(ident, versao)}"
                d.shell(["rm", "-f", caminho])
                d.shell(["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE",
                         "-d", "file://" + caminho])
            for arquivo in arquivos:
                os.remove(arquivo)
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] Vídeo usado não saiu do celular ou do servidor: "
                           f"{type(e).__name__}")
            return


# --- Treino ---

# Quantos rascunhos usados, do mais novo para o mais velho, o treino olha atrás de um de
# link de produto: o de link de vídeo (Ver Produtos) abre o vídeo, não a página do produto.
RASCUNHOS_DO_TREINO = 12
# Quantos produtos ele tenta: o que esgotou ou mudou de nome desde o post não diz nada do app (25/12/2026, o 1º ensaio
# acusou "mudou" num kit de Natal esgotado).
PRODUTOS_DO_TREINO = 4
SEM_A_PAGINA_DO_PRODUTO = "sem a página do produto, porque os últimos usados estão esgotados"


def rascunhos_do_treino():
    """
    Os rascunhos usados com link de produto, do mais novo para o mais velho, para o treino abrir a página completa de um deles:
    até PRODUTOS_DO_TREINO, entre os últimos RASCUNHOS_DO_TREINO, um de cada produto.
    """
    usados, vistos = listar(*NO_APP, "postado", "apagado"), set()
    for rascunho in list(reversed(usados))[:RASCUNHOS_DO_TREINO]:
        if len(vistos) >= PRODUTOS_DO_TREINO:
            return
        nome = anuncios_do(rascunho)[0] if rascunho["produtos"] else ""
        if rascunho["link"] and nome and nome not in vistos \
                and not eh_video(asyncio.run(link_para_converter(rascunho["link"]))):
            vistos.add(nome)
            yield rascunho


def _pagina_no_treino(d):
    """
    A página completa de um produto já usado, sem curtir: o 1º que abrir. Devolve "" ou, com todos esgotados,
    SEM_A_PAGINA_DO_PRODUTO; o que não abre sem estar esgotado, em todos, levanta a Parada, porque a página pode ter mudado.
    """
    outro, tentados = "", 0
    for usado in rascunhos_do_treino():
        tentados += 1
        ir_ao_inicio(d)
        ps.abrir_link(d, usado["link"])
        pausa(12)
        # O nome guardado no rascunho, o que o app mostrou: a API pode não dizer mais o
        # produto de um link antigo (a oferta saiu), e o treino acusaria uma mudança no app.
        video = dict(video_do_rascunho(usado), produto=anuncios_do(usado)[0])
        ok, motivo, _ = ps.abrir_pagina_completa(d, video)
        if ok:
            return ""
        outro = outro if motivo == ps.PRODUTO_ESGOTADO else motivo
    if outro:
        raise Parada(f"página do produto: {outro}")
    return SEM_A_PAGINA_DO_PRODUTO if tentados else ""


# O treino passa pela Biblioteca, que pode estar vazia: a faxina tira dela cada vídeo usado, e o robô passa semanas parado
# num curso. Ele leva um vídeo só dele, de poucos segundos, e o tira no fim.
VIDEO_DO_TREINO = "treino_shopee_video.mp4"
SEGUNDOS_DO_TREINO = 6


def _video_do_treino():
    """O vídeo curto do treino, feito aqui uma vez; None quando ele não sai (o treino segue com o que houver na galeria)."""
    caminho = os.path.join(PASTA_RASCUNHOS, VIDEO_DO_TREINO)
    if os.path.exists(caminho):
        return caminho
    feito = caminho + ".fazendo.mp4"
    try:
        os.makedirs(PASTA_RASCUNHOS, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=720x1280:rate=30", "-f", "lavfi",
                        "-i", "sine=frequency=220:sample_rate=44100", "-t", str(SEGUNDOS_DO_TREINO), "-c:v", "libx264", "-pix_fmt",
                        "yuv420p", "-c:a", "aac", "-shortest", feito], check=True, timeout=120)
        os.replace(feito, caminho)
        return caminho
    except (OSError, subprocess.SubprocessError) as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O vídeo do treino não foi feito: {type(e).__name__}")
        return None


def _tirar_o_video_do_treino(d):
    caminho = f"{ps.GALERIA}/{VIDEO_DO_TREINO}"
    d.shell(["rm", "-f", caminho])
    d.shell(["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", "file://" + caminho])


def _caminho_do_treino(d, agora=None):
    """
    O caminho todo, da página de um produto já usado, sem curtir, à tela final, sem salvar nem postar. A tela que não é a do mapa
    (os CAMINHOs) levanta a Parada, e a conta suspensa, a Suspensa. Devolve o que ficou por conferir ("" ou
    SEM_A_PAGINA_DO_PRODUTO).
    """
    ressalva = _pagina_no_treino(d)
    na_galeria = _video_do_treino()
    if na_galeria:
        ps.por_na_galeria(d, na_galeria, VIDEO_DO_TREINO)
    try:
        # O quadro "Rascunhos: N" só aparece com algum rascunho salvo: o treino não o exige.
        ir_ao_perfil(d)
        abrir_galeria(d, agora)
        marcar_so_o_mais_novo(d)
        seguir(d, CAMINHO_EDICAO[:1])
        efeitos = efeitos_na_edicao(d)
        if efeitos != EFEITOS_COMPLETOS:
            raise Parada(f"efeitos na edição: ficou {efeitos}")
        seguir(d, CAMINHO_EDICAO[1:])
        # A linha do Adicionar produto pode aparecer só alguns segundos depois (DEMORAM_A_APARECER).
        xml = esperar_na_tela(d, "@ll_add_product_symbol", ps.ESPERA_DA_FILEIRA) or tela(d)
        faltam = [alvo for alvo in ("@et_caption", "@ll_add_product_symbol", "@tv_drafts_box", "@btn_post")
                  if not tem(xml, alvo)]
        if faltam:
            raise Parada(f"a tela final não tem {', '.join(faltam)}")
        seguir(d, CAMINHO_PRODUTO)
        return ressalva
    finally:
        if na_galeria:
            _tirar_o_video_do_treino(d)


def ensaiar(d, agora=None):
    """
    O caminho do treino a pedido do Claude, pelo explorar, também com o robô pausado pelo curso: não conta como o da semana nem
    avisa o Rafael. (True, o que ficou) ou (False, o porquê), e a tela que mudou vai num caso. Com a conta suspensa, nem começa: o
    Postar vídeo não abre, e o ensaio diria que a tela mudou (1/01/2027, 4h09).
    """
    config = ler_config()
    if suspensa(config, agora):
        return False, str(Suspensa(suspenso_ate(config)))
    try:
        ressalva = _caminho_do_treino(d, agora)
        certo, porque = True, ("caminho OK, da página do produto à tela final (nada salvo nem postado)" if not ressalva
                               else f"caminho OK até a tela final (nada salvo nem postado), {ressalva}")
    except Suspensa as e:
        certo, porque = False, str(e)
    except Parada as e:
        casos_robo.guardar(d, "treino", "parou", e.motivo, passo="ensaio", agora=agora)
        certo, porque = False, f"mudou: {e.motivo}"
    _sair_sem_salvar(d)
    return certo, porque


def treinar(d, agora=None):
    """
    Percorre o caminho todo até a tela final sem salvar nem postar, conferindo cada tela
    com o mapa (os CAMINHOs): se a Shopee mudou o app, o Rafael fica sabendo antes de uma
    rodada de verdade travar no meio. Avisa no privado: caminho OK, ou a tela que mudou, com o print.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    # O resultado do treino anterior sai: enquanto este roda, o painel mostra "rodando".
    gravar_estado(treino_semana=semana(agora), treino_em=_momento(agora), treino_resultado="",
                  treino_depois_da_suspensao=False)
    try:
        ressalva = _caminho_do_treino(d, agora)
    except Suspensa as e:
        gravar_estado(treino_resultado=str(e))
        _sair_sem_salvar(d)
        raise
    except Parada as e:
        gravar_estado(treino_resultado=f"mudou: {e.motivo}")
        _print_do_treino(d, f"⚠️ Treino do robô da Shopee Vídeo: algo mudou no app ({e.motivo}). "
                            "Parei sem salvar nem postar; o Claude remapeia o caminho.")
        _sair_sem_salvar(d)
        return f"treino: mudou ({e.motivo})"
    _sair_sem_salvar(d)
    gravar_estado(treino_resultado="ok")
    avisar("🧭 Treino do robô da Shopee Vídeo: caminho OK. Todas as telas estão como o robô conhece, "
           + ("do link do produto até a tela final (sem salvar nem postar)." if not ressalva else
              f"até a tela final (sem salvar nem postar), {ressalva}."))
    return "treino: caminho OK"


def _print_do_treino(d, legenda):
    caminho = os.path.join(PASTA_RASCUNHOS, "treino.png")
    try:
        os.makedirs(PASTA_RASCUNHOS, exist_ok=True)
        d.screenshot(caminho)
        if not avisar_foto(caminho, legenda):
            avisar(legenda)
    finally:
        if os.path.exists(caminho):
            os.remove(caminho)


def _sair_sem_salvar(d):
    try:
        ir_ao_inicio(d)
    except (Parada, Verificacao):
        pass


# --- Respostas aos comentários e o feed (interacoes_shopee_video) ---
# Pedidos do Rafael de 24/10/2026 (P9, P10 e P11): DECISOES.md, Shopee Vídeo. Cada
# resposta e cada comentário no feed é conferido na tela depois de enviado, entra no
# registro de processos (o checkup conta) e no Histórico do Robô; o que não se confirma
# para e não se repete às cegas.

# Quantas vezes o robô rola as Notificações procurando a linha do topo da vez anterior.
ROLADAS_NAS_RESPOSTAS = 6
# Na volta de uma pausa (a dos cursos segura o robô por semanas), os comentários que chegaram nela ficam fundo na lista: a
# leitura desce até a hora da última de antes, e os comentários são respondidos do mais velho para o mais novo, em quantas
# rodadas precisar. Cada um aberto do começo da lista leva alguns minutos, e a rodada tem hora para acabar (MAXIMO_DA_RODADA).
# Decisão do Claude (26/12/2026, P449 1): DECISOES.md, Shopee Vídeo.
PAUSA_DAS_RESPOSTAS = timedelta(days=1)
ROLADAS_NA_VOLTA = 100
TEMPO_DAS_RESPOSTAS = 18 * 60
# As respostas aos comentários dos vídeos do Rafael (P70) e o comentário do dia num post antigo
# (P148 2) saem durante o dia (DURANTE_O_DIA), quando as pessoas comentam, sem hora marcada: na 1ª
# rodada em que o celular está livre. As respostas, LEITURAS_DAS_RESPOSTAS vezes por dia, com pelo
# menos ESPACO_DAS_RESPOSTAS entre uma leitura e outra; cada leitura espera o começo da parte dela
# (o dia dividido em LEITURAS_DAS_RESPOSTAS partes iguais: das 8h, das 12h40 e das 17h20), para as
# três não saírem todas de manhã. Escolha do Rafael (06/11, P161 1): DECISOES.md, Shopee Vídeo.
DURANTE_O_DIA = (8, 22)
LEITURAS_DAS_RESPOSTAS = 3
ESPACO_DAS_RESPOSTAS = timedelta(hours=3)
PROCESSO_DA_LEITURA = "leitura das respostas"
# Respostas numa rodada (cada uma leva perto de 1 min); o resto fica para a rodada seguinte.
RESPOSTAS_POR_RODADA = 8
# O painel de comentários abre uns 8 s depois do vídeo (Motorola, 24/10/2026).
ESPERA_DOS_COMENTARIOS = 20
ROLADAS_NO_PAINEL = 4
ABA_DO_FEED = "Live e Vídeo"
ABA_PARA_VOCE = "Para você"
# Quantos vídeos do feed o robô passa, no máximo, procurando um para comentar.
VIDEOS_OLHADOS_NO_FEED = 12
# O painel chama uma rodada a cada 15 min (painel_shopee_video).
INTERVALO_DAS_RODADAS = timedelta(minutes=15)
# Os vídeos do feed do dia se espalham pelo Horário do Robô, um por rodada: o espaço entre dois
# que deram certo é o dia do robô dividido pelos do dia, no passo das rodadas, menos esta folga
# (a rodada seguinte começa uns segundos ou minutos antes da hora certa). Escolha do Rafael
# (P152): DECISOES.md, Shopee Vídeo.
FOLGA_DO_FEED = timedelta(minutes=5)
REGISTRO = "shopee_video"


def durante_o_dia(agora=None):
    """Agora está na parte do dia das respostas e do post antigo (DURANTE_O_DIA)?"""
    return DURANTE_O_DIA[0] <= agora_br(agora).hour < DURANTE_O_DIA[1]


def leituras_de_hoje(agora=None):
    """Quantas leituras das Notificações para responder o robô começou hoje (a continuação não conta)."""
    leituras = ler_estado().get("respostas_leituras") or {}
    return int(leituras.get("vezes") or 0) if leituras.get("dia") == agora_br(agora).strftime("%Y-%m-%d") else 0


def comeco_da_leitura(vez, agora=None):
    """Desde quando a leitura de número vez (0, 1, 2...) pode sair hoje: o começo da parte dela no dia."""
    inicio, fim = DURANTE_O_DIA
    comeco = agora_br(agora).replace(hour=inicio, minute=0, second=0, microsecond=0)
    return comeco + timedelta(hours=fim - inicio) * vez / LEITURAS_DAS_RESPOSTAS


def respostas_pendentes(agora=None):
    """
    Hora de responder os comentários? Durante o dia, até LEITURAS_DAS_RESPOSTAS leituras, cada uma
    a partir do começo da parte dela (comeco_da_leitura) e a ESPACO_DAS_RESPOSTAS ou mais da
    anterior; e de novo na rodada seguinte quando a anterior parou no limite de
    RESPOSTAS_POR_RODADA. Escolha do Rafael (06/11, P161 1): DECISOES.md, Shopee Vídeo.
    """
    estado = ler_estado()
    if estado.get("respostas_continuar"):
        return True
    momento = agora_br(agora)
    feitas = leituras_de_hoje(momento)
    if not durante_o_dia(momento) or feitas >= LEITURAS_DAS_RESPOSTAS:
        return False
    if (estado.get("respostas_em") or "") > _momento(momento - ESPACO_DAS_RESPOSTAS):
        return False
    return momento >= comeco_da_leitura(feitas, momento)


def contar_leitura(agora=None):
    """Mais uma leitura das respostas hoje (respostas_em e a conta do dia); fica no registro."""
    vez, anterior = leituras_de_hoje(agora) + 1, ler_estado().get("respostas_em") or ""
    if anterior and anterior < _momento(agora_br(agora) - PAUSA_DAS_RESPOSTAS) and not ler_estado().get("respostas_desde"):
        # A volta de uma pausa: vale até tudo o que chegou nela ter um fim (responder_comentarios).
        gravar_estado(respostas_desde=anterior)
    gravar_estado(respostas_em=_momento(agora),
                  respostas_leituras={"dia": agora_br(agora).strftime("%Y-%m-%d"), "vezes": vez})
    registro_processos.registrar(REGISTRO, PROCESSO_DA_LEITURA, f"{vez}ª de {LEITURAS_DAS_RESPOSTAS} hoje",
                                 ok=None, agora=agora)


def _dia(agora=None):
    return agora_br(agora).strftime("%Y-%m-%d")


def comentarios_do_dia(tipo, agora=None, config=None):
    """Quantos comentários do tipo (interacoes.LIVES, ANTIGOS ou FEED) o robô faz hoje (P266)."""
    return interacoes.comentarios_do_dia(config or ler_config(), tipo, _dia(agora))


def videos_do_feed_que_faltam(agora=None):
    """
    Quantos dos vídeos do feed de hoje ainda faltam: pela faixa do painel, os comentários do número do dia (P266);
    sem ela, até VIDEOS_NO_FEED_POR_DIA vídeos, o comentado e o só curtido contando (P151 1).
    """
    config = ler_config()
    return max(0, comentarios_do_dia(interacoes.FEED, agora, config) - interacoes.feitos_no_feed_hoje(config, agora))


def feed_pendente(agora=None):
    """
    Falta algum vídeo do feed hoje (videos_do_feed_que_faltam), e o último que contou foi há intervalo_do_feed ou
    mais? Um por rodada, em qualquer hora do robô. O que falha não conta nem mexe no feed_em: a rodada seguinte
    tenta de novo, até dar certo. Escolhas do Rafael (P151 1, P152 e P266): DECISOES.md, Shopee Vídeo.
    """
    if not videos_do_feed_que_faltam(agora):
        return False
    return (ler_estado().get("feed_em") or "") <= _momento(agora_br(agora) - intervalo_do_feed(ler_config(), agora))


def espaco_entre_comentarios(horas, quantos):
    """
    O espaço entre dois comentários do dia que deram certo: as horas da parte do dia em que eles saem divididas
    pelos do dia, no passo das rodadas, menos a FOLGA_DO_FEED. Escolha do Rafael (P152): DECISOES.md.
    """
    espaco = timedelta(hours=max(1, horas)) / max(1, quantos)
    passos = max(1, int(espaco / INTERVALO_DAS_RODADAS))
    return passos * INTERVALO_DAS_RODADAS - FOLGA_DO_FEED


def intervalo_do_feed(config, agora=None):
    """
    O espaço entre dois vídeos do feed que contaram: o Horário do Robô dividido pelos do dia (espaco_entre_comentarios).
    No Dia Todo, com 5 por dia, 4h40; das 8h às 22h, 2h40. A hora das 4h conta: acabada a limpeza, ela fica livre
    (P161 1).
    """
    inicio, fim = janela_do_robo(config)
    return espaco_entre_comentarios(fim - inicio, comentarios_do_dia(interacoes.FEED, agora, config))


def _ir_as_notificacoes(d):
    ir_ao_inicio(d)
    tocar(d, ABA_DAS_NOTIFICACOES, 6)
    tocar(d, FILTRO_DOS_VIDEOS, 5)


def _ler_notificacoes(d, topo=None, curtidas=None, agora=None, desde=""):
    """
    As linhas das Notificações (filtro Lives, Vídeos e ...), de cima para baixo: [{"texto", "hora",
    "chave"}], a chave a marca do aviso com a hora dele (interacoes.chave_da_linha: a mesma pessoa
    curtindo outro vídeo mais tarde é outra linha, e o topo da vez anterior não se confunde com ela).
    Rola até achar a linha do topo da vez anterior (ou até ROLADAS_NAS_RESPOSTAS); sem topo guardado,
    só a primeira tela. Com a lista curtidas, junta nela as linhas de curtida de vídeo de cada tela,
    com a marca da capa pequena (_juntar_curtidas, P263 1). desde, na volta de uma pausa: a hora da última leitura de antes
    dela, até onde a lista desce (ROLADAS_NA_VOLTA); lá embaixo, as curtidas são velhas demais para a conta das 24 h.
    """
    _ir_as_notificacoes(d)
    lidas = []
    for vez in range((ROLADAS_NA_VOLTA if desde else ROLADAS_NAS_RESPOSTAS) + 1):
        xml = tela(d)
        chaves, novas = {linha["chave"] for linha in lidas}, []
        for linha in interacoes.linhas_das_notificacoes(xml, FILTRO_DOS_VIDEOS):
            chave = interacoes.chave_da_linha(linha["texto"], linha["hora"], agora)
            if chave not in chaves:
                chaves.add(chave)
                novas.append({"texto": linha["texto"], "hora": linha["hora"], "chave": chave})
        lidas += novas
        if curtidas is not None and vez <= ROLADAS_NAS_RESPOSTAS:
            _juntar_curtidas(d, xml, curtidas, agora)
        if any(PENALIDADE in linha["texto"].casefold() for linha in novas):
            # O aviso de penalidade faz o robô ler a Saúde do Vídeo (saude_pedida_pela_notificacao).
            gravar_estado(penalidade_vista_em=_momento())
        if not topo or posicao_do_topo(lidas, topo) is not None or (vez and not novas):
            break
        if desde and any(_antes_de(linha["hora"], desde, agora) for linha in novas):
            break
        ps.rolar(d)
        pausa(0 if desde else 2)
    return lidas


def _antes_de(hora, desde, agora=None):
    """A linha das Notificações, pela hora escrita nela, é de antes de desde (um _momento)?"""
    quando = interacoes.momento_da_hora(hora, agora)
    return bool(quando) and _momento(quando) < desde


def posicao_do_topo(lidas, topo):
    """
    Onde está, nas linhas lidas, a do topo da leitura anterior: pela chave (o aviso com a hora) ou, no
    topo guardado antes da hora entrar nele, pelo aviso só. None sem ela.
    """
    return next((i for i, linha in enumerate(lidas) if topo in (linha["chave"], interacoes.marca(linha["texto"]))),
                None)


# As Notificações guardam por 30 dias o que a Shopee avisou: o resultado de cada recurso ("O recurso para o vídeo em "26-12-2026
# 15:11:14" foi analisado. ..."), as punições e os comentários. O passo avisos do explorar lê a lista para trás, só rolando, para o
# Claude aprender com os recursos. Pedido do Rafael (26/12/2026, 18h18): DECISOES.md, Shopee Vídeo.
AVISO_DE_ROTINA = re.compile(r"\bcurtiu seu v[ií]deo\b|\bvisitou seu perfil\b", re.I)
MINUTOS_DOS_AVISOS = 25
ARRASTO_DOS_AVISOS = (0.86, 0.34)
# A volta depois de uma rolada que passou do lugar: aos poucos, até aparecer uma linha já lida.
VOLTA_DOS_AVISOS, VOLTAS_DO_SALTO = (0.4, 0.6), 8
# O fim da lista carrega pela rede: os segundos que cada nova leitura espera antes de dar a lista por acabada.
ESPERAS_DO_FIM_DOS_AVISOS = (2, 5, 10)
# Indo direto aos mais velhos, os arrastos entre uma leitura e outra.
ARRASTOS_DO_ATALHO = 4


def ler_os_avisos_antigos(d, desde, a_partir_de="", continuar=lambda: True, agora=None):
    """
    As Notificações (filtro Lives, Vídeos e ...) lidas de cima para baixo, só rolando, até a data desde, o fim da lista ou
    MINUTOS_DOS_AVISOS. Com a_partir_de, a lista desce depressa até essa data, lendo por alto. Datas em "AAAA-MM-DD".
    continuar, chamado a cada tela, diz se o celular ainda é de quem lê. Devolve {"avisos", "comentarios" (cada um [a hora,
    o texto]; a curtida e a visita ao perfil só contam), "linhas", "ate" (a hora da linha mais velha), "saltos" (as roladas
    que passaram do lugar e foram voltadas), "fim" (por que parou)}.
    """
    _ir_as_notificacoes(d)
    lidas, lido = {}, {"avisos": [], "comentarios": [], "saltos": 0, "ate": ""}

    def ler_a_tela():
        """As chaves das linhas à vista, com as novas guardadas."""
        chaves = set()
        for linha in interacoes.linhas_das_notificacoes(tela(d), FILTRO_DOS_VIDEOS):
            texto, chave = linha["texto"], interacoes.chave_da_linha(linha["texto"], linha["hora"], agora)
            chaves.add(chave)
            if chave in lidas:
                continue
            quando = interacoes.momento_da_hora(linha["hora"], agora)
            lidas[chave] = f"{quando:%Y-%m-%d %H:%M}" if quando else ""
            if lidas[chave] and (not lido["ate"] or lidas[chave] < lido["ate"]):
                lido["ate"] = lidas[chave]
            if not AVISO_DE_ROTINA.search(texto):
                onde = "comentarios" if interacoes.comentario_da_notificacao(texto) else "avisos"
                lido[onde].append([lidas[chave] or linha["hora"], texto])
        return chaves

    def rolar(arrasto=ARRASTO_DOS_AVISOS, vezes=1):
        largura, altura = d.window_size()
        de, ate = (int(altura * parte) for parte in arrasto)
        for _ in range(vezes):
            d.swipe(largura // 2, de, largura // 2, ate, 0.4)
            time.sleep(random.uniform(0.5, 1.0))

    acaba, esperas = time.monotonic() + MINUTOS_DOS_AVISOS * 60, 0
    ler_a_tela()
    while True:
        if lido["ate"] and lido["ate"] < desde:
            lido["fim"] = "a data pedida"
        elif not continuar():
            lido["fim"] = "o robô pediu o celular"
        elif time.monotonic() >= acaba:
            lido["fim"] = f"{MINUTOS_DOS_AVISOS} minutos"
        elif esperas > len(ESPERAS_DO_FIM_DOS_AVISOS):
            lido["fim"] = "o fim da lista"
        if lido.get("fim"):
            return dict(lido, linhas=len(lidas))
        no_atalho = bool(a_partir_de) and (not lido["ate"] or lido["ate"][:10] > a_partir_de)
        conhecidas = set(lidas)
        rolar(vezes=ARRASTOS_DO_ATALHO if no_atalho else 1)
        a_vista = ler_a_tela()
        if a_vista and conhecidas and not no_atalho and not a_vista & conhecidas:
            # A rolada passou do lugar, e uma linha pode ter ficado sem ser lida: volta aos poucos até uma já lida, lendo.
            lido["saltos"] += 1
            for _volta in range(VOLTAS_DO_SALTO):
                rolar(VOLTA_DOS_AVISOS)
                if ler_a_tela() & conhecidas:
                    break
        if len(lidas) > len(conhecidas):
            esperas = 0
        else:
            esperas += 1
            if esperas <= len(ESPERAS_DO_FIM_DOS_AVISOS):
                time.sleep(ESPERAS_DO_FIM_DOS_AVISOS[esperas - 1])


def guardar_os_avisos_antigos(lido):
    """Os avisos e os comentários lidos (ler_os_avisos_antigos) num caso, um por linha, para o Claude ler. True quando guardou."""
    pasta = casos_robo.guardar(None, "avisos", "para olhar", "os avisos antigos da Shopee nas Notificações, para o Claude ler",
                               passo="avisos")
    if not pasta:
        return False
    for nome in ("avisos", "comentarios"):
        with open(os.path.join(pasta, f"{nome}.txt"), "w", encoding="utf-8") as f:
            f.writelines(f"{hora} | {' '.join(texto.split())}\n" for hora, texto in lido[nome])
    return True


def responder_comentarios(d, agora=None):
    """
    Responde os comentários novos dos vídeos do Rafael: lê as Notificações até a linha do
    topo da vez anterior e, do mais velho para o mais novo, abre cada "comentou no seu
    vídeo" e responde (_responder_um). Na primeira vez só guarda o topo (P11: só os novos).
    O topo só anda quando todos os comentários acima dele tiveram um fim: o que falhou volta
    na próxima vez. Na volta de uma pausa (respostas_desde, contar_leitura), a leitura desce até a última de antes dela, e o
    que não cabe na rodada fica para a seguinte.
    """
    estado, acaba = ler_estado(), time.monotonic() + TEMPO_DAS_RESPOSTAS
    topo, desde = estado.get("respostas_topo"), estado.get("respostas_desde") or ""
    curtidas = []
    lidas = _ler_notificacoes(d, topo, curtidas, agora, desde)
    if not lidas:
        registro_processos.registrar(REGISTRO, "notificações (respostas)", "lista vazia", ok=None)
        return "respostas: nenhuma notificação"
    linhas = [linha["texto"] for linha in lidas]
    if not topo:
        for texto in linhas:
            if interacoes.comentario_da_notificacao(texto):
                interacoes.guardar(interacoes.marca(texto), "comentario", "anterior", agora)
        gravar_estado(respostas_topo=lidas[0]["chave"])
        registro_processos.registrar(REGISTRO, "notificações (respostas)", "topo guardado", ok=True)
        return "respostas: guardei o topo das notificações (respondo os que chegarem daqui em diante)"
    posicao = posicao_do_topo(lidas, topo)
    # As curtidas que chegaram desde a leitura anterior (acima do topo dela) entram na conta do vídeo que
    # viraliza (P263 1); sem o topo achado, as lidas, e a chave de cada linha evita contar duas vezes.
    _guardar_as_curtidas(curtidas, None if posicao is None else {linha["chave"] for linha in lidas[:posicao]}, agora)
    if posicao is not None:
        novas = linhas[:posicao]
        registro_processos.registrar(REGISTRO, "notificações (respostas)", "topo achado",
                                     f"{len(novas)} linha(s) nova(s)", ok=True)
    else:
        # A linha do topo sumiu ou ficou longe demais: vale tudo o que foi lido (na volta de uma pausa, o que chegou nela), e
        # as marcas evitam responder de novo o que já teve um fim.
        novas = [linha["texto"] for linha in lidas if not desde or not _antes_de(linha["hora"], desde, agora)]
        registro_processos.registrar(REGISTRO, "notificações (respostas)", "topo não achado",
                                     f"{len(linhas)} linha(s) lida(s)", ok=None)
    # O mesmo aviso em duas linhas (com horas diferentes) é respondido uma vez só.
    pendentes = list(dict.fromkeys(t for t in novas if interacoes.comentario_da_notificacao(t)
                                   and not interacoes.terminado(interacoes.marca(t))))
    contagem, sobrou = {}, False
    quando = {linha["texto"]: interacoes.momento_da_hora(linha["hora"], agora) for linha in lidas}
    for i, texto in enumerate(reversed(pendentes)):
        if i >= RESPOSTAS_POR_RODADA or time.monotonic() >= acaba:
            sobrou = True
            break
        if _reclamacao_antiga(texto, quando[texto], agora):
            contagem[interacoes.RECLAMACAO_ANTIGA] = contagem.get(interacoes.RECLAMACAO_ANTIGA, 0) + 1
            continue
        resultado = _responder_um(d, texto, agora, ROLADAS_NA_VOLTA if desde else ROLADAS_NAS_RESPOSTAS,
                                  _momento(quando[texto]) if quando[texto] else "")
        contagem[resultado] = contagem.get(resultado, 0) + 1
        pausa(random.uniform(4, 12))
    if not any(not interacoes.terminado(interacoes.marca(t)) for t in pendentes):
        gravar_estado(respostas_topo=lidas[0]["chave"], respostas_desde="")
    gravar_estado(respostas_continuar=sobrou)
    if not pendentes:
        return "respostas: nenhum comentário novo"
    return "respostas: " + ", ".join(f"{n} {r}" for r, n in sorted(contagem.items())) + (
        "; o resto fica para a próxima rodada" if sobrou else "")


# Quem diz que o produto é falsificado tem uns 7 dias para pedir a devolução pelo app (Central de Ajuda, artigo 76204): depois deles, a
# resposta já não ajuda. O comentário velho assim só aparece na volta de uma pausa longa, que o Claude lê antes e conta ao Rafael.
PRAZO_DA_RECLAMACAO = timedelta(days=7)


def _reclamacao_antiga(texto, quando, agora=None):
    """O comentário diz que o produto é falsificado e passou do PRAZO_DA_RECLAMACAO? Fica marcado como terminado, sem abrir o vídeo."""
    _nome, comentario = interacoes.comentario_da_notificacao(texto)
    if not quando or not interacoes.diz_que_e_falso(comentario) or agora_br(agora) - quando < PRAZO_DA_RECLAMACAO:
        return False
    interacoes.guardar(interacoes.marca(texto), "comentario", interacoes.RECLAMACAO_ANTIGA, agora)
    registro_processos.registrar(REGISTRO, "responder comentário", interacoes.RECLAMACAO_ANTIGA, "", ok=None,
                                 origem=interacoes.marca(texto))
    return True


def _abrir_notificacao(d, texto, roladas=ROLADAS_NAS_RESPOSTAS, quando="", agora=None):
    """
    Abre o vídeo pela linha da notificação (o texto exato), rolando a lista até ela, no máximo roladas vezes. Com a hora da
    linha (quando, um _momento), sobe quando tudo o que está à vista é mais velho: na volta de uma pausa, o comentário seguinte
    fica acima do que acabou de ser respondido, e a aba pode guardar o lugar da lista.
    """
    _ir_as_notificacoes(d)
    for vez in range(roladas + 1):
        a_vista = interacoes.linhas_das_notificacoes(tela(d), FILTRO_DOS_VIDEOS)
        linha = next((t for t in a_vista if t["texto"] == texto), None)
        if linha:
            d.click(*linha["ponto"])
            pausa(4)
            return
        if vez < roladas:
            acima = bool(quando and a_vista) and all(_antes_de(t["hora"], quando, agora) for t in a_vista)
            ps.rolar(d, para_cima=acima)
            pausa(0 if roladas > ROLADAS_NAS_RESPOSTAS else 2)
    raise Parada("a notificação do comentário não está mais na lista")


# --- O vídeo que viraliza nos fixados do Perfil (P263 1) ---
# Escolha do Rafael (20/11/2026, P263 1): nas leituras das Notificações do dia (as das respostas, das 8h às 22h),
# o vídeo dele com MINIMO_DE_CURTIDAS curtidas ou mais nas últimas 24 h entra no lugar do fixado que esfriou (P300 1,
# abaixo; o app deixa FIXADOS_NO_PERFIL: "Você só pode fixar até 3 vídeos"), e o aviso no privado traz os 2 links.
# As curtidas de cada vídeo saem das linhas "curtiu seu vídeo." (interacoes); o vídeo abre pela linha da
# curtida, e o Fixar e o Desfixar ficam na folha do compartilhar dele, ao lado do Copiar link e do Promover, que o
# robô nunca toca (ps.TEXTOS_PROIBIDOS). Uma troca por leitura, conferida com a folha aberta de novo (o Fixar vira
# Desfixar, e o contrário). O vídeo que o robô fixou, ou achou já fixado, sai da conta por ESPERA_DO_JA_VISTO: sem
# isso, dois vídeos em alta trocariam de lugar a cada leitura. DECISOES.md, Shopee Vídeo.
MINIMO_DE_CURTIDAS = 10
FIXADOS_NO_PERFIL = 3
ESPERA_DO_JA_VISTO = timedelta(hours=24)
CANDIDATOS_POR_LEITURA = 3
# O player do vídeo aberto pela curtida e a folha do compartilhar levam uns segundos para aparecer.
ESPERA_DO_PLAYER, ESPERA_DA_FOLHA = 12, 9
PROCESSO_DAS_CURTIDAS = "curtidas nas notificações"
PROCESSO_DO_FIXAR = "fixar no perfil"
MOTIVO_DO_FIXAR = "fixar no perfil: "
SEM_O_LINK = "o link não saiu"
# O comentário no vídeo que o robô fixa (pedido do Rafael, 21/11/2026): logo depois do Fixar, ele comenta no
# vídeo como no de depois do post (P148 2: curte o vídeo, a IA escreve um texto curto chamando para comprar e ele
# curte o comentário), e o aviso vai ao privado com o texto e o link. O que não sai volta nas leituras seguintes
# das Notificações, pelo link do vídeo, até TENTATIVAS_DO_COMENTARIO_FIXADO vezes; na última, o Rafael recebe o
# porquê e o link, para comentar à mão, se quiser. O vídeo comentado não ganha outro comentário do robô por
# interacoes.DIAS_ENTRE_COMENTARIOS dias, como o post antigo. O vídeo que viraliza e o robô acha já fixado (pelo
# Rafael, à mão) fica como está e ganha o comentário do mesmo jeito. DECISOES.md, Shopee Vídeo.
TENTATIVAS_DO_COMENTARIO_FIXADO = 3
PROCESSO_DO_COMENTARIO_FIXADO = "vídeo fixado: comentar"
NO_VIDEO_FIXADO = "no vídeo que fixei no seu Perfil"
# O fixado que sai na troca (resposta do Rafael, 25/11/2026, P300 1, com 30 dias no lugar dos 3 da pergunta): o que
# esfriou, e não o de menos visualizações, que pode ser um vídeo novo começando a crescer. O robô anota as
# visualizações de cada fixado (o número embaixo do quadro na grade, pela marca da capa, como na medição da P76): uma
# vez por dia, na leitura da grade depois da Saúde do Vídeo, sem toque a mais, e também na troca e logo depois de
# fixar um. Sai o que ganhou menos visualizações por dia desde a anotação mais velha dele nos últimos
# DIAS_DO_RITMO_DOS_FIXADOS dias; no empate, o de menos curtidas no coração (lidas quando o robô abre cada fixado para
# conferir, _entre_os_fixados: as curtidas das Notificações não se ligam à capa da grade). O fixado com menos de
# HORAS_PARA_O_RITMO horas de anotação (o recém-fixado) não sai; sem essas horas de nenhum, sai o de menos
# visualizações, menos o que apareceu nos fixados depois dos outros. Com menos de FIXADOS_NO_PERFIL fixados, nenhum
# sai (pedido do Rafael, 25/11/2026). DECISOES.md, Shopee Vídeo.
DIAS_DO_RITMO_DOS_FIXADOS = 30
HORAS_PARA_O_RITMO = 24
CHAVE_DOS_FIXADOS = "shopee_video_fixados"
PROCESSO_DOS_FIXADOS = "fixados: visualizações anotadas"
# O lugar vazio entre os fixados (resposta do Rafael, 25/11/2026, P299 1; "Compensa muito ter sempre 3 produtos
# fixados"): a cada leitura das Notificações, o robô confere na grade do Perfil se há menos de FIXADOS_NO_PERFIL
# fixados; havendo, entra o vídeo mais curtido nas últimas 24 h que não está fixado, mesmo com menos de
# MINIMO_DE_CURTIDAS, e, sem curtida em vídeo que não esteja fixado, o último que o robô tirou dos fixados (guardado
# com o link copiado antes do Desafixar; o que para em TENTATIVAS_DO_TIRADO leituras sai). Um por leitura, com o
# aviso no privado e o comentário, como no fixar. DECISOES.md, Shopee Vídeo.
TENTATIVAS_DO_TIRADO = 3
# Os vendidos na escolha dos fixados (resposta do Rafael, 27/11/2026, P317 1): as unidades que os vídeos dele venderam
# pela Shopee Vídeo nos últimos DIAS_DAS_VENDAS_DOS_FIXADOS dias, pelo relatório de afiliado
# (vendas.vendidos_pelos_videos), somadas pelos produtos de cada post do robô (o do vídeo, o do post e os a mais).
# Entra o post do robô que mais vendeu e não está fixado, mesmo sem MINIMO_DE_CURTIDAS curtidas, aberto pelo link
# do post, e sai o fixado que menos vendeu; no empate, as curtidas e as visualizações, como antes (P263 1 e P300 1).
# O vídeo que viraliza pelas curtidas só entra no lugar de um fixado que vendeu o mesmo que ele ou menos. O post que
# mais vendeu e se mostra fixado, removido ou em análise sai da conta por ESPERA_DO_JA_VISTO. DECISOES.md, Shopee Vídeo.
DIAS_DAS_VENDAS_DOS_FIXADOS = 7
# O vídeo postado à mão não tem o post do robô. O que o assistente mandou é achado pela capa (assistente.item_da_capa); o
# outro, o robô abre uma vez, antes de uma troca, lê o nome no cartão do produto (nome_no_cartao) e o acha nas vendas pelos
# vídeos dos últimos DIAS_DO_NOME_NAS_VENDAS dias: contando 0, um post do robô com 1 venda tiraria do alto do Perfil o
# produto que vende toda semana. O nome fica guardado pela capa (CHAVE_DOS_FIXADOS, "produtos"); a que abriu sem nome, por
# ESPERA_DO_SEM_NOME. Decisão do Claude (25/12/2026, P449 1): DECISOES.md, Shopee Vídeo.
DIAS_DO_NOME_NAS_VENDAS = 90
PRODUTOS_GUARDADOS = 30
ESPERA_DO_SEM_NOME = timedelta(days=7)


def _juntar_curtidas(d, xml, curtidas, agora=None):
    """
    Junta em curtidas as linhas de curtida de vídeo da tela (xml) ainda não juntadas, com a marca da capa
    pequena de cada uma, tirada do print: {"texto", "hora", "chave", "video"}, a chave a mesma das linhas
    lidas (interacoes.chave_da_linha). A capa que não carregou fica sem a marca. Nada aqui segura as
    respostas: o que falhar só fica fora da conta.
    """
    try:
        juntadas = {curtida["chave"] for curtida in curtidas}
        achadas = []
        for linha in interacoes.curtidas_das_notificacoes(xml, FILTRO_DOS_VIDEOS):
            chave = interacoes.chave_da_linha(linha["texto"], linha["hora"], agora)
            if chave not in juntadas:
                juntadas.add(chave)
                achadas.append(dict(linha, chave=chave))
        if not achadas:
            return
        marcas = []
        for tentativa in range(TENTATIVAS_DA_MARCA):
            if tentativa:
                pausa(PAUSA_DA_MARCA)
            imagem = d.screenshot()
            marcas = [visualizacoes.marca_da_miniatura(imagem, linha["miniatura"]) for linha in achadas]
            if all(marcas):
                break
        for linha, marca in zip(achadas, marcas):
            curtidas.append({"texto": linha["texto"], "hora": linha["hora"], "chave": linha["chave"], "video": marca})
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Curtidas das Notificações fora da conta: {type(e).__name__}")


def _guardar_as_curtidas(curtidas, novas, agora=None):
    """
    Guarda as curtidas que chegaram desde a leitura anterior (as de chave em novas, as linhas acima do topo
    dela; None, sem o topo achado: todas). A hora de cada uma sai do que está escrito na linha
    (interacoes.momento_da_hora); a que não diz a hora fica com a hora da leitura anterior das curtidas,
    porque chegou depois dela (sem ela, fica de fora). O registro diz quantas entraram, quantas ficaram sem a
    capa ou com a hora escrita de outro jeito e as curtidas do vídeo mais curtido em 24 h. Nada aqui segura
    as respostas.
    """
    try:
        momento = agora_br(agora)
        anterior = ler_estado().get("curtidas_lidas_em") or ""
        lidas, sem_capa, sem_hora = [], 0, 0
        for curtida in curtidas:
            if novas is not None and curtida["chave"] not in novas:
                continue
            if not curtida["video"]:
                sem_capa += 1
                continue
            quando = interacoes.momento_da_hora(curtida["hora"], momento)
            if not quando:
                sem_hora += 1
                if not anterior:
                    continue
                quando = datetime.strptime(anterior, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
            lidas.append({"texto": curtida["texto"], "chave": curtida["chave"], "video": curtida["video"],
                          "momento": quando})
        novas = interacoes.guardar_curtidas(lidas, momento)
        gravar_estado(curtidas_lidas_em=_momento(momento))
        mais = interacoes.videos_mais_curtidos(momento)
        partes = [f"{novas} nova(s)", f"o vídeo mais curtido com {mais[0]['curtidas'] if mais else 0} em 24 h"]
        if sem_capa:
            partes.append(f"{sem_capa} sem a capa")
        if sem_hora:
            partes.append(f"{sem_hora} com a hora escrita de outro jeito")
        registro_processos.registrar(REGISTRO, PROCESSO_DAS_CURTIDAS, "lidas", "; ".join(partes), ok=None,
                                     agora=agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Curtidas das Notificações não guardadas: {type(e).__name__}")


def _ja_vistos(agora=None):
    """As marcas das capas fora da conta: os vídeos fixados pelo robô, ou achados fixados, há menos de um dia."""
    limite = _momento(agora_br(agora) - ESPERA_DO_JA_VISTO)
    return [v["video"] for v in ler_estado().get("fixar_vistos") or [] if (v.get("em") or "") >= limite]


def _anotar_visto(video, agora=None):
    """O vídeo (a marca da capa) sai da conta por ESPERA_DO_JA_VISTO; os vistos mais velhos saem do estado."""
    limite = _momento(agora_br(agora) - ESPERA_DO_JA_VISTO)

    def anotar(dados):
        vistos = [v for v in dados.get("fixar_vistos") or [] if (v.get("em") or "") >= limite]
        dados["fixar_vistos"] = vistos + [{"video": video, "em": _momento(agora)}]

    db.atualizar_config(CHAVE_ESTADO, anotar)


def fixar_o_que_viraliza(d, agora=None):
    """
    Depois das respostas de cada leitura das Notificações: o comentário no vídeo fixado que não saiu na leitura
    de antes volta (_comentar_de_novo_no_fixado), o pedido de uma vez do comentário no 1º fixado do Perfil sai
    (_comentar_no_1o_fixado), e o vídeo com MINIMO_DE_CURTIDAS curtidas ou mais nas últimas 24 h que não está
    fixado entra no lugar do fixado que esfriou (P300 1) e ganha o comentário; o já fixado, só o comentário
    (_fixar_no_perfil), até CANDIDATOS_POR_LEITURA vídeos olhados; sem nenhum que fique, o lugar vazio entre os
    fixados recebe outro vídeo (_encher_o_lugar_vazio, P299 1). Uma vez por leitura: a continuação dela
    (respostas_continuar) não troca de novo. Devolve o que fez, para a rodada, ou "". O que para fica no registro,
    com o caso para o checkup do Claude; a Verificação segue adiante, como nas respostas.
    """
    momento = agora_br(agora)
    leitura = f"{momento:%Y-%m-%d}#{leituras_de_hoje(momento)}"
    if ler_estado().get("fixar_leitura") == leitura:
        return ""
    gravar_estado(fixar_leitura=leitura)
    # A nova tentativa vem antes do pedido de uma vez e do fixar: o comentário que parar neles volta na leitura
    # seguinte, e não nesta.
    feitos = [f for f in (_comentar_de_novo_no_fixado(d, momento), _comentar_no_1o_fixado(d, momento),
                          _fixar_um(d, momento)) if f]
    return "; ".join(feitos[:1] + [f.removeprefix(MOTIVO_DO_FIXAR) for f in feitos[1:]])


def _fixar_um(d, agora):
    """
    O fixar de uma leitura (fixar_o_que_viraliza): primeiro o post que mais vendeu pelos vídeos
    (_fixar_o_que_mais_vendeu, P317 1); sem troca por ele, o primeiro dos candidatos com as curtidas em alta que dá
    certo, ou o que parou; sem nenhum que fique, o lugar vazio entre os fixados (_encher_o_lugar_vazio, P299 1).
    """
    feito = _sem_parar(d, agora, lambda: _fixar_o_que_mais_vendeu(d, agora))
    if feito:
        return feito
    vistos = _ja_vistos(agora)
    mais_curtidos = interacoes.videos_mais_curtidos(agora)
    curtidos = [v for v in mais_curtidos if not any(
        visualizacoes.diferenca(v["video"], visto) <= visualizacoes.MARCA_PARECIDA for visto in vistos)]
    em_alta = [v for v in curtidos if v["curtidas"] >= MINIMO_DE_CURTIDAS]
    if not em_alta:
        maior = mais_curtidos[0]["curtidas"] if mais_curtidos else 0
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "nenhum vídeo para fixar",
                                     f"o mais curtido com {maior} em 24 h"
                                     + (", já visto" if maior >= MINIMO_DE_CURTIDAS else ""), ok=None, agora=agora)
    feito = _tentar_os_candidatos(d, em_alta, agora)
    if feito:
        return feito
    feito = _sem_parar(d, agora, lambda: _encher_o_lugar_vazio(d, agora, [v for v in curtidos if v not in em_alta]))
    if feito:
        return feito
    return "fixar no perfil: nenhum dos vídeos com as curtidas em alta ficou para fixar" if em_alta else ""


def _tentar_os_candidatos(d, candidatos, agora, no_lugar_vazio=False):
    """
    Os candidatos (os mais curtidos) no fixar, até CANDIDATOS_POR_LEITURA: o que fez o primeiro que dá certo, o que
    parou, ou "" quando nenhum ficou (já fixado, o coração com menos curtidas).
    """
    for candidato in candidatos[:CANDIDATOS_POR_LEITURA]:
        feito = _sem_parar(d, agora, lambda c=candidato: _fixar_no_perfil(d, c, agora, no_lugar_vazio=no_lugar_vazio))
        if feito:
            return feito
    return ""


def _sem_parar(d, agora, fazer):
    """
    fazer() no fixar dos fixados: a Parada e o erro ficam no registro (com o caso guardado) e viram o que a rodada
    devolve, com o app saindo do que estava aberto; a Verificação segue adiante, como nas respostas.
    """
    try:
        return fazer()
    except Verificacao:
        raise
    except Parada as e:
        porque = e.motivo.removeprefix(MOTIVO_DO_FIXAR)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "parou", porque, ok=False, agora=agora)
        if not e.caso_guardado:
            _guardar_caso(d, "fixar", "parou", e.motivo, agora=agora)
        _sair_sem_salvar(d)
        return f"fixar no perfil: parou ({porque})"
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Fixar no Perfil não saiu: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "erro", type(e).__name__, ok=False, agora=agora)
        _sair_sem_salvar(d)
        return f"fixar no perfil: erro ({type(e).__name__})"


def _encher_o_lugar_vazio(d, agora, curtidos):
    """
    O lugar vazio entre os FIXADOS_NO_PERFIL (P299 1), conferido na grade do Perfil a cada leitura: entra o vídeo mais
    curtido nas últimas 24 h que não está fixado, mesmo com menos de MINIMO_DE_CURTIDAS (curtidos: os de menos, do mais
    curtido para o menos, sem os vistos), até CANDIDATOS_POR_LEITURA olhados; sem nenhum que fique, o último que o robô
    tirou dos fixados (_fixar_o_ultimo_tirado). Um por leitura. Devolve o que fez, ou "" com os fixados completos.
    """
    fixados, _marcas = anotar_os_fixados(d, agora)
    if len(fixados) >= FIXADOS_NO_PERFIL:
        return ""
    feito = _tentar_os_candidatos(d, curtidos, agora, no_lugar_vazio=True)
    if feito:
        return feito
    return _fixar_o_ultimo_tirado(d, agora, len(fixados))


def _vendidos_por_item(agora=None):
    """
    {itemId: unidades} que os vídeos do Rafael venderam pela Shopee Vídeo nos últimos DIAS_DAS_VENDAS_DOS_FIXADOS dias,
    contando hoje, pelo relatório de afiliado que o bot_mestre guarda de hora em hora (P317 1). As de um dos ditos_falsos
    contam como as outras: o vídeo dele que está no ar, também entre os fixados, fica como está (P474).
    """
    desde = (agora_br(agora) - timedelta(days=DIAS_DAS_VENDAS_DOS_FIXADOS - 1)).strftime("%Y-%m-%d")
    return vendas.vendidos_pelos_videos(db.ler_config("banco_pedidos", {}) or {}, desde)


def _itens_que_o_post_vende(rascunho):
    """Os produtos (itemId) da sacolinha do post do robô: o do vídeo, o do post e os a mais (P317 1)."""
    return ({str(item) for item in rascunho["itens_do_video"] if item}
            | {str(item.get("item")) for item in rascunho["itens"] if item.get("item")})


def posts_pelo_em_uso():
    """
    [(dia do post AAAA-MM-DD, assistente.EM_USO ou PARADO, [itemId])] dos posts do robô que a IA anotou, com os
    produtos da sacolinha (_itens_que_o_post_vende): a comparação das vendas dos dois tipos (vendas.texto_do_em_uso,
    P374 1). Sem o vídeo de IA do dia, que não vem dos grupos, e sem o post de que não se sabe o produto.
    """
    return _posts_pela_coluna("em_uso", (assistente.EM_USO, assistente.PARADO))


def _posts_pela_coluna(coluna, valores):
    """[(dia do post, valor, [itemId])] dos posts do robô com um dos valores da coluna, sem o vídeo de IA."""
    posts = []
    for r in listar("postado"):
        itens = sorted(_itens_que_o_post_vende(r))
        if r["postado_em"] and itens and r[coluna] in valores and not r["video_ia"]:
            posts.append((r["postado_em"][:10], r[coluna], itens))
    return posts


def posts_em_numeros():
    """
    Cada post do robô, do mais velho ao mais novo, no que pode explicar as visualizações dele: [{"postado_em",
    "segundos" (a duração do vídeo da fonte, pela assinatura da imagem), "leituras" (as visualizações [[momento,
    número]]), "produto", "valor", "itens" (quantos produtos), "da_sacolinha" (quais) e as marcas de cada medição}]. Para o Claude
    procurar o que dá mais visualizações e o que vende (vendas.texto_dos_posts_em_numeros, no relatório cifrado).
    """
    posts = []
    for r in listar("postado"):
        duracao = (r["assinatura"] or "").split(";", 1)[0]
        posts.append({"postado_em": r["postado_em"], "segundos": assistente._numero(duracao) or None,
                      "leituras": r["vistas"] or [], "produto": (r["produtos"] or [""])[0], "valor": r["valor"],
                      "itens": len(_itens_que_o_post_vende(r)), "da_sacolinha": sorted(_itens_que_o_post_vende(r)),
                      "fonte": r["fonte"], "video_ia": bool(r["video_ia"]),
                      "rotulo": bool(r["rotulo_ia"]),
                      **{campo: r[campo] for campo in ("em_uso", "rosto", "narracao", "abertura", "chamada", "letras",
                                                       "destaques")}})
    return posts


def marcas_dos_posts():
    """[(quando foi ao ar, a marca da capa)] dos posts do robô, para achá-los na grade (visualizacoes.grade_na_ordem)."""
    return [(r["postado_em"], r["marca"]) for r in listar("postado") if r["postado_em"] and r["marca"]]


def posts_pelo_rosto():
    """Como em posts_pelo_em_uso, pelo rosto de alguém no vídeo (assistente.COM_ROSTO ou SEM_ROSTO)."""
    return _posts_pela_coluna("rosto", (assistente.COM_ROSTO, assistente.SEM_ROSTO))


def posts_pela_narracao():
    """
    [(dia do post AAAA-MM-DD, narracao.COM_A_VOZ ou SO_A_MUSICA, [itemId])] dos posts do robô sem fala na medição da
    voz (P355 1), com os produtos da sacolinha: a comparação das vendas dos dois (vendas.texto_da_narracao, P443 1).
    Sem o vídeo de IA e sem o post de que não se sabe o produto.
    """
    return _posts_pela_coluna("narracao", (narracao.COM_A_VOZ, narracao.SO_A_MUSICA))


def vendidos_dos_posts(agora=None):
    """
    Os posts do robô com as unidades que os produtos deles venderam pelos vídeos (_vendidos_por_item, P317 1):
    [{"rascunho", "vendidos"}], do mais novo para o mais velho. O produto que está em dois posts conta nos dois: a
    venda não diz de qual vídeo ela veio.
    """
    vendidos = _vendidos_por_item(agora)
    posts = [{"rascunho": r, "vendidos": sum(vendidos.get(item, 0) for item in _itens_que_o_post_vende(r))}
             for r in listar("postado")]
    return sorted(posts, key=lambda p: p["rascunho"]["postado_em"] or p["rascunho"]["criado_em"] or "", reverse=True)


def _posts_dos_fixados(marcas, posts):
    """{lugar do fixado: id do post do robô} pelas capas parecidas (visualizacoes.casar, como nas visualizações da P76)."""
    procurados = [(p["rascunho"]["id"], p["rascunho"]["marca"]) for p in posts]
    return {i: ident for ident, i in visualizacoes.casar([(marca, i) for i, marca in enumerate(marcas)], procurados).items()}


def _vendidos_dos_fixados(marcas, posts, agora=None):
    """
    (vendidos, ids) dos fixados da grade (marcas: as capas deles, na ordem): as unidades de cada um, pelo post do robô
    de capa parecida ou, no postado à mão, pelo produto do cartão dele (_item_do_fixado), e os ids dos posts achados
    entre eles; 0 no fixado sem um nem outro, ou sem a capa (P317 1).
    """
    quadro_do_post = _posts_dos_fixados(marcas, posts)
    do_post = {p["rascunho"]["id"]: p["vendidos"] for p in posts}
    por_item = None
    vendidos = []
    for i, marca in enumerate(marcas):
        if i in quadro_do_post:
            vendidos.append(do_post[quadro_do_post[i]])
            continue
        item = _item_do_fixado(marca, agora)
        if item and por_item is None:
            por_item = _vendidos_por_item(agora)
        vendidos.append(por_item.get(item, 0) if item else 0)
    return vendidos, set(quadro_do_post.values())


# O cartão do produto no vídeo aberto (Motorola, 25/12/2026, às 22h40, nos três fixados): o painel, que só tem o id, com a foto,
# o nome do anúncio, a nota, o preço e o Comprar, e, embaixo dele, a barra com o cupom ("R$15 de desconto") e o "Ver Produtos
# (4)". No vídeo de vários produtos, o painel mostra o 1º. A leitura procurava o painel pela descrição, só via a barra, e o cupom
# virou o nome dos três: eles contaram 0 vendidos, e são os produtos que mais vendem.
PAINEL_DO_PRODUTO, BARRA_DO_PRODUTO = "product tip panel", "video product icon"
LETRAS_DE_UM_NOME = 8          # o "-35%" e o preço do cartão não são o nome
NAO_E_O_NOME = re.compile(r"ver produtos|comprar|r\$|-?\d+ ?%|frete gratis")


def _parece_nome(texto):
    """O texto do cartão é o nome de um produto (e não o cupom, o preço, o Comprar nem o "Ver Produtos (N)")?"""
    return len(texto) >= LETRAS_DE_UM_NOME and not NAO_E_O_NOME.match(ps._normal(texto))


def nome_no_cartao(xml):
    """
    O nome do produto no cartão embaixo do vídeo aberto: o texto mais comprido dentro dele que é um nome, sem as letras invisíveis
    que alguns anúncios põem entre as outras nem o "0" do selo da loja colado na frente. "" no vídeo sem produto e no que só mostra
    a barra.
    """
    lista = ps.elementos(xml)
    caixas = [el["caixa"] for el in lista
              if el["id"] == PAINEL_DO_PRODUTO or ps._normal(el["descricao"]).endswith((BARRA_DO_PRODUTO, PAINEL_DO_PRODUTO))]
    textos = ["".join(letra for letra in el["texto"] if unicodedata.category(letra) != "Cf").strip() for el in lista
              if any(ps._dentro(ps._centro(el), caixa) for caixa in caixas)]
    return re.sub(r"^0(?=[^\W\d_])", "", max(filter(_parece_nome, textos), key=len, default=""))


def _produtos_guardados():
    """
    Os nomes já lidos nos cartões dos fixados postados à mão: [{"marca", "nome", "em"}], o mais novo no fim. O que não é um nome (o
    cupom, lido antes de 25/12/2026) não conta: o fixado é aberto de novo.
    """
    return [p for p in (db.ler_config(CHAVE_DOS_FIXADOS, {}) or {}).get("produtos") or [] if not p["nome"] or _parece_nome(p["nome"])]


def _nome_guardado(marca):
    """O {"marca", "nome", "em"} da capa parecida com a marca, o mais novo; None sem ela."""
    return next((p for p in reversed(_produtos_guardados()) if _mesma_capa(p.get("marca"), marca)), None)


def guardar_o_produto(marca, nome, agora=None):
    """Guarda o nome do cartão do vídeo da capa (marca), no lugar do que havia dela; nada sem a marca."""
    if not marca:
        return
    novo = {"marca": marca, "nome": nome[:200], "em": _momento(agora)}
    db.atualizar_config(CHAVE_DOS_FIXADOS, lambda dados: dados.update(
        produtos=([p for p in dados.get("produtos") or [] if not _mesma_capa(p.get("marca"), marca)] + [novo])[-PRODUTOS_GUARDADOS:]))


def _item_do_nome(nome, agora=None):
    """O produto (itemId) que os vídeos dele venderam com o nome do cartão; "" sem ele."""
    if not nome:
        return ""
    desde = (agora_br(agora) - timedelta(days=DIAS_DO_NOME_NAS_VENDAS)).strftime("%Y-%m-%d")
    return vendas.item_pelo_nome(db.ler_config("banco_pedidos", {}) or {}, nome, desde)


def _item_do_fixado(marca, agora=None):
    """
    O produto do fixado postado à mão: o do vídeo que o assistente mandou com essa capa ou, sem ele, o do nome já lido no
    cartão (conhecer_os_fixados); "" sem nenhum.
    """
    if not marca:
        return ""
    guardado = _nome_guardado(marca)
    return assistente.item_da_capa(marca) or (_item_do_nome(guardado["nome"], agora) if guardado else "")


def conhecer_os_fixados(d, fixados, marcas, posts, agora=None):
    """
    Abre pela capa, uma vez cada, os fixados que não são post do robô e de que ainda não se sabe o produto, lê o nome no
    cartão e o guarda (guardar_o_produto). Só olha: o único toque é na capa. Devolve quantos abriu; a grade do Perfil
    volta à tela quando abriu algum.
    """
    limite = _momento(agora_br(agora) - ESPERA_DO_SEM_NOME)
    do_robo, abertos = _posts_dos_fixados(marcas, posts), 0
    for i, marca in enumerate(marcas):
        guardado = _nome_guardado(marca) if marca else None
        if (not marca or i in do_robo or guardado and (guardado["nome"] or guardado["em"] >= limite)
                or _item_do_fixado(marca, agora)):
            continue
        # A cada volta, a grade de novo: o voltar do app pode cair noutra tela.
        na_grade = _fixados_do_perfil(d) if abertos else fixados
        if i >= len(na_grade):
            break
        ponto = ps._centro(na_grade[i])
        if ps.proibido_no_ponto(tela(d), *ponto):
            break
        d.click(*ponto)
        pausa(6)
        xml = _esperar_o_player(d)
        nome = nome_no_cartao(xml)
        guardar_o_produto(marca, nome, agora)
        abertos += 1
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_FIXADOS, "produto lido" if nome else "produto sem o nome",
                                     "nas vendas pelos vídeos" if _item_do_nome(nome, agora) else "fora das vendas pelos vídeos",
                                     ok=None, agora=agora)
        if not nome:
            casos_robo.guardar(d, "fixados", "sem o nome", "o cartão do produto do fixado não disse o nome", passo="cartão")
        elif not _item_do_nome(nome, agora):
            # O nome pode ter sido lido no lugar errado do cartão: a tela fica para o Claude conferir.
            casos_robo.guardar(d, "fixados", "fora das vendas", "o nome do cartão do fixado não está nas vendas pelos vídeos",
                               passo="cartão")
    if abertos:
        _fixados_do_perfil(d)
    return abertos


def _vendidos_pela_legenda(legenda, posts):
    """As unidades do post do robô de legenda igual à do vídeo do player (legenda_do_post); 0 sem ele (P317 1)."""
    return next((p["vendidos"] for p in posts if p["rascunho"]["titulo"]
                 and legenda_do_post(legenda, p["rascunho"]["titulo"])), 0)


def _vistos_pelas_vendas(agora=None):
    """Os ids dos posts fora da entrada pelas vendas: os que se mostraram fixados, removidos ou em análise há menos de
    ESPERA_DO_JA_VISTO (P317 1)."""
    limite = _momento(agora_br(agora) - ESPERA_DO_JA_VISTO)
    return {v["id"] for v in ler_estado().get("fixar_vendidos_vistos") or [] if (v.get("em") or "") >= limite}


def _anotar_visto_pelas_vendas(ident, agora=None):
    """O post (o id do rascunho) sai da entrada pelas vendas por ESPERA_DO_JA_VISTO; os mais velhos saem do estado."""
    limite = _momento(agora_br(agora) - ESPERA_DO_JA_VISTO)

    def anotar(dados):
        vistos = [v for v in dados.get("fixar_vendidos_vistos") or [] if (v.get("em") or "") >= limite]
        dados["fixar_vendidos_vistos"] = vistos + [{"id": ident, "em": _momento(agora)}]

    db.atualizar_config(CHAVE_ESTADO, anotar)


def _unidades(numero):
    return f"{numero} unidade" + ("s" if numero != 1 else "")


def _fixar_o_que_mais_vendeu(d, agora):
    """
    A entrada pelas vendas (P317 1): o post do robô que mais vendeu pelos vídeos e não está entre os fixados entra
    quando há lugar entre eles ou quando vendeu mais que o fixado que menos vendeu, que sai
    (_desfixar_o_que_esfriou, pelas vendas). Ele abre pelo link do post e é conferido na folha do compartilhar e
    nos fixados da grade (pela legenda); o fixar, a volta do que saiu, o aviso, o comentário e as anotações são os do
    fixar das curtidas. Sem nenhuma venda, nada no celular. Devolve o que fez, ou "" quando as vendas não mudam os
    fixados, para o fixar pelas curtidas.
    """
    posts = vendidos_dos_posts(agora)
    if not any(p["vendidos"] for p in posts):
        return ""
    fixados, marcas = anotar_os_fixados(d, agora)
    vistos = _vistos_pelas_vendas(agora)

    def escolher():
        """(o post que mais vendeu fora dos fixados, as unidades do fixado que menos vendeu, ou -1 com lugar vazio)."""
        vendidos, ids_fixados = _vendidos_dos_fixados(marcas, posts, agora)
        # O produto que já está no alto do Perfil, num vídeo dele, não ganha um segundo lugar.
        no_alto = {_item_do_fixado(marca, agora) for i, marca in enumerate(marcas) if i not in _posts_dos_fixados(marcas, posts)} - {""}
        de_fora = [p for p in posts if p["vendidos"] and p["rascunho"]["link_post"]
                   and p["rascunho"]["id"] not in ids_fixados | vistos
                   and not _itens_que_o_post_vende(p["rascunho"]) & no_alto
                   and not interacoes.resultado_de(interacoes.marca_do_post(p["rascunho"]["link_post"]),
                                                   interacoes.TIPO_DO_REMOVIDO)]
        # No empate, o mais novo (posts vem do mais novo para o mais velho, e o max fica com o primeiro).
        return (max(de_fora, key=lambda p: p["vendidos"], default=None),
                min(vendidos, default=0) if len(fixados) >= FIXADOS_NO_PERFIL else -1)
    candidato, menos = escolher()
    if candidato and candidato["vendidos"] > menos and conhecer_os_fixados(d, fixados, marcas, posts, agora):
        candidato, menos = escolher()
    if not candidato or candidato["vendidos"] <= menos:
        de_fora_vendeu = candidato["vendidos"] if candidato else 0
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "pelas vendas: nenhuma troca",
                                     f"o que mais vendeu fora dos fixados com {de_fora_vendeu}; o fixado que menos "
                                     f"vendeu com {max(menos, 0)}", ok=None, agora=agora)
        return ""
    rascunho, link = candidato["rascunho"], candidato["rascunho"]["link_post"]
    try:
        legenda = _abrir_o_video_do_post(d, link)["legenda"]
    except Parada as e:
        if e.motivo not in (MOTIVO_DO_POST_REMOVIDO, MOTIVO_DO_POST_EM_ANALISE):
            raise
        _anotar_visto_pelas_vendas(rascunho["id"], agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "pulado", "pelas vendas: o post " + (
            "removido" if e.motivo == MOTIVO_DO_POST_REMOVIDO else "em análise"), ok=None, agora=agora)
        return ""
    situacao = interacoes.estado_do_fixar(_abrir_a_folha(d))
    if situacao == "desfixar":
        _fechar_a_folha(d)
        _anotar_visto_pelas_vendas(rascunho["id"], agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "já fixado", "pelas vendas: o que mais vendeu",
                                     ok=None, agora=agora)
        return ""
    if situacao != "fixar":
        raise Parada(MOTIVO_DO_FIXAR + "sem o Fixar na folha do compartilhar")
    _fechar_a_folha(d)
    curtidas = []
    if _entre_os_fixados(d, legenda, curtidas):
        _anotar_visto_pelas_vendas(rascunho["id"], agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "já fixado",
                                     "pelas vendas: conferido nos fixados do Perfil", ok=None, agora=agora)
        return ""
    fixados = _fixados_do_perfil(d)
    cheio = len(fixados) >= FIXADOS_NO_PERFIL
    if cheio and candidato["vendidos"] <= min(_vendidos_dos_fixados(_marcas_dos_fixados(d, fixados), posts, agora)[0]):
        # Os fixados mudaram no meio da leitura (um fixado à mão ocupou o lugar vazio): nenhum sai pelas vendas.
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "pelas vendas: nenhuma troca",
                                     "os fixados mudaram no meio da leitura", ok=None, agora=agora)
        return ""
    saiu = _desfixar_o_que_esfriou(d, fixados, agora, curtidas, posts) if cheio else None
    para_que = (f"para dar lugar ao que mais vendeu ({_unidades(candidato['vendidos'])} nos últimos "
                f"{DIAS_DAS_VENDAS_DOS_FIXADOS} dias, pelos seus vídeos)")
    _anotar_visto_pelas_vendas(rascunho["id"], agora)
    if not _fixar_ou_devolver(d, lambda: _fixar_o_video(d, None, legenda, link=link), saiu, link, para_que, agora):
        return _ja_fixado_depois(d, {"video": rascunho["marca"] or MARCA_SEM_A_CAPA, "curtidas": 0}, link, saiu, agora,
                                 "pelas vendas; ", comentar=False, para_que=para_que)
    resultado, porque, aviso, feito = _o_que_o_fixar_diz(None, link, saiu, vendidos=candidato["vendidos"])
    registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, resultado, porque, ok=True, agora=agora)
    avisar(aviso)
    corte = _momento(agora_br(agora) - timedelta(days=interacoes.DIAS_ENTRE_COMENTARIOS))
    if interacoes.ultimo_comentario(link) > corte:
        # O post já ganhou o comentário do robô nesses dias (o de depois do post ou o de post antigo, P148 2).
        registro_processos.registrar(REGISTRO, PROCESSO_DO_COMENTARIO_FIXADO, "já comentado",
                                     f"no post, há menos de {interacoes.DIAS_ENTRE_COMENTARIOS} dias", ok=None,
                                     agora=agora)
        comentario = "já tinha comentado nele"
    else:
        comentario = _comentar_no_fixado(d, rascunho["marca"] or MARCA_SEM_A_CAPA, link, agora)
    _anotar_os_fixados_junto(d, agora)
    return f"fixar no perfil: {feito}; {comentario}"


# O fixado escolhido pelo Claude com as vendas e as visualizações na mão, também entre os vídeos que o Rafael postou à mão, que são
# os que mais vendem e de que o robô não sabe o produto: "Eu já te ensinei a analisar quais vídeos tem q ser fixados e já te ensinei
# a ficar já" (25/12/2026, 19h5x; a regra é a dele, P263 1, P300 1 e P317 1). DECISOES.md, Shopee Vídeo.
PORQUE_DO_ESCOLHIDO = {
    "vendas": "o que mais vendeu pelos seus vídeos, em unidades, entre os que não estavam fixados",
    "vistas": "o mais visto dos seus vídeos com produto, entre os que não estavam fixados"}


def _o_quadro_do_lugar(d, lugar):
    """
    O quadro do vídeo do lugar (o que o app dá na grade do Perfil, do 0 em diante), com a grade parada nele. Parada quando ele não
    aparece ou não é mais o vídeo que a última conta viu ali (um post novo empurra os outros): as visualizações só crescem.
    """
    vistos = {}
    _por_na_conta(vistos, quadros_da_grade(tela(d)))
    if lugar not in vistos:
        contar_ate_o_fim(d, vistos, parar_em=lugar)
        pausa(2)
    quadro = next((q for q in quadros_da_grade(tela(d)) if q["numero"] == lugar), None)
    if not quadro:
        raise Parada(MOTIVO_DO_FIXAR + "o vídeo escolhido não apareceu na grade")
    conta = {numero: vistas for numero, vistas, _produto in (visualizacoes.conta_dos_produtos() or {}).get("grade") or []}
    antes, agora_ = conta.get(lugar), quadro["vistas"]
    if antes is None or agora_ is None or not antes <= agora_ <= antes * 1.1 + 50:
        raise Parada(MOTIVO_DO_FIXAR + "o vídeo desse lugar não é o que a conta viu; conte de novo")
    return quadro


def fixar_o_escolhido(d, lugar, porque="vendas", agora=None):
    """
    Fixa no Perfil o vídeo do lugar da grade (contar_os_videos), aberto pela capa, conferido na folha do compartilhar e nos
    fixados, como no fixar das curtidas. Só o que tem produto. Com os FIXADOS_NO_PERFIL ocupados, sai o de sempre
    (_o_que_esfriou: o sem produto antes dos outros). O aviso com os dois links e o comentário no vídeo também são os de
    sempre. Devolve o que fez; Parada diz por que não.
    """
    agora = agora_br(agora)
    anotar_os_fixados(d, agora)
    quadro = _o_quadro_do_lugar(d, lugar)
    if quadro["fixado"]:
        raise Parada(MOTIVO_DO_FIXAR + "o vídeo escolhido já está fixado")
    if not quadro["produto"]:
        raise Parada(MOTIVO_DO_FIXAR + "o vídeo escolhido está sem produto")
    ponto = ps._centro(quadro)
    if ps.proibido_no_ponto(tela(d), *ponto):
        raise Parada(ps.RECUSA)
    marca = visualizacoes.marca_da_capa(d.screenshot(), quadro["caixa"])
    d.click(*ponto)
    pausa(6)
    xml = _esperar_o_player(d)
    legenda, do_cartao = interacoes.video_do_feed(xml)["legenda"], nome_no_cartao(xml)
    if do_cartao:
        guardar_o_produto(marca, do_cartao, agora)
    if interacoes.estado_do_fixar(_abrir_a_folha(d)) != "fixar":
        raise Parada(MOTIVO_DO_FIXAR + "a folha do vídeo escolhido não mostrou o Fixar")
    link = _copiar_link_da_folha(d)
    if not link:
        raise Parada(MOTIVO_DO_FIXAR + "sem o link do vídeo escolhido")
    _fechar_a_folha(d)
    curtidas = []
    if _entre_os_fixados(d, legenda, curtidas):
        raise Parada(MOTIVO_DO_FIXAR + "o vídeo escolhido já está fixado")
    fixados = _fixados_do_perfil(d)
    saiu = (_desfixar_o_que_esfriou(d, fixados, agora, curtidas, vendidos_dos_posts(agora))
            if len(fixados) >= FIXADOS_NO_PERFIL else None)
    para_que = f"para dar lugar a {PORQUE_DO_ESCOLHIDO[porque]}"
    if not _fixar_ou_devolver(d, lambda: _fixar_o_video(d, None, legenda, link=link), saiu, link, para_que, agora):
        return _ja_fixado_depois(d, {"video": MARCA_SEM_A_CAPA, "curtidas": 0}, link, saiu, agora, "escolhido; ", comentar=False,
                                 para_que=para_que) or "o vídeo escolhido já estava fixado"
    registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "trocado" if saiu else "fixado",
                                 f"escolhido pelas {porque}: " + (f"no lugar do fixado {_qual(saiu)}" if saiu else "no lugar vazio"),
                                 ok=True, agora=agora)
    avisar(f"📌 Robô da Shopee Vídeo: fixei no seu Perfil {PORQUE_DO_ESCOLHIDO[porque]}.\n\n📌 Fixado agora: {link}"
           + (_linha_do_que_saiu(saiu) if saiu else f"\n\nAinda havia lugar entre os {FIXADOS_NO_PERFIL} fixados: nenhum saiu."))
    comentario = _comentar_no_fixado(d, MARCA_SEM_A_CAPA, link, agora)
    _anotar_os_fixados_junto(d, agora)
    return (f"troquei o fixado {_qual(saiu)} pelo escolhido" if saiu else "fixei o escolhido no lugar vazio") + f"; {comentario}"


def _o_tirado():
    """O último vídeo que o robô tirou dos fixados e não voltou: {"link", "marca", "em", "falhas"}, ou None."""
    tirado = (db.ler_config(CHAVE_DOS_FIXADOS, {}) or {}).get("tirado") or {}
    return tirado if tirado.get("link") else None


def _anotar_o_tirado(link, marca, agora=None):
    """Guarda o vídeo que o robô acabou de tirar dos fixados (o link copiado antes do Desafixar e a marca da capa na
    grade), o que volta no lugar vazio sem vídeo curtido (P299 1). Sem o link, não há como abrir: nada muda."""
    if link:
        db.atualizar_config(CHAVE_DOS_FIXADOS, lambda dados: dados.update(
            tirado={"link": link, "marca": marca, "em": _momento(agora), "falhas": 0}))


def _esquecer_o_tirado(link):
    """O tirado de link voltou aos fixados (ou não abre mais): sai do estado."""
    def esquecer(dados):
        if (dados.get("tirado") or {}).get("link") == link:
            dados.pop("tirado")

    db.atualizar_config(CHAVE_DOS_FIXADOS, esquecer)


def _contar_a_falha_do_tirado(link):
    """Mais uma leitura em que o último tirado não voltou; na TENTATIVAS_DO_TIRADO, ele sai do estado."""
    def contar(dados):
        tirado = dados.get("tirado") or {}
        if tirado.get("link") == link:
            tirado["falhas"] = tirado.get("falhas", 0) + 1
            if tirado["falhas"] >= TENTATIVAS_DO_TIRADO:
                dados.pop("tirado")

    db.atualizar_config(CHAVE_DOS_FIXADOS, contar)


def _fixar_o_ultimo_tirado(d, agora, quantos):
    """
    Sem vídeo curtido que fique no lugar vazio, o último que o robô tirou dos fixados volta (P299 1): aberto pelo link
    copiado antes do Desafixar e fixado como no fixar (_tocar_no_fixar), com o aviso no privado, o comentário (P263 1,
    pedido de 21/11/2026) e as anotações. O já fixado (fixado de novo à mão) só sai do estado; o que para em
    TENTATIVAS_DO_TIRADO leituras (o vídeo removido, por exemplo) também. quantos: os fixados que a grade mostrou.
    Devolve o que fez, ou "".
    """
    tirado = _o_tirado()
    if not tirado:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "lugar vazio",
                                     "sem vídeo curtido para fixar e sem vídeo tirado pelo robô", ok=None, agora=agora)
        return ""
    link = tirado["link"]
    try:
        _abrir_o_video_do_post(d, link)
        situacao = interacoes.estado_do_fixar(_abrir_a_folha(d))
        if situacao == "desfixar":
            _fechar_a_folha(d)
            _esquecer_o_tirado(link)
            registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "já fixado", "o último tirado pelo robô",
                                         ok=None, agora=agora)
            return ""
        if situacao != "fixar":
            raise Parada(MOTIVO_DO_FIXAR + "sem o Fixar na folha do compartilhar")
        _tocar_no_fixar(d)
    except Parada:
        _contar_a_falha_do_tirado(link)
        raise
    _esquecer_o_tirado(link)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "fixado", "no lugar vazio: o último que o robô tirou",
                                 ok=True, agora=agora)
    em = tirado.get("em") or ""
    avisar(f"📌 Robô da Shopee Vídeo: o seu Perfil estava com {quantos} de {FIXADOS_NO_PERFIL} fixados, e nenhum "
           f"vídeo seu com curtidas nas últimas 24 h ficou para o lugar vazio: fixei de novo o último vídeo que eu "
           f"tinha tirado dos fixados (tirado em {em[8:10]}/{em[5:7]}).\n\n📌 Fixado agora: {link}")
    comentario = _comentar_no_fixado(d, tirado.get("marca") or MARCA_SEM_A_CAPA, link, agora)
    _anotar_os_fixados_junto(d, agora)
    return f"fixar no perfil: fixei de novo, no lugar vazio, o último que eu tinha tirado; {comentario}"


# A folha do compartilhar do vídeo aberto pelas Notificações só diz se ele está fixado depois de o app carregar o
# Perfil: em 25/11/2026, às 08:03, com o app aberto havia 22 min, o vídeo que viralizava, já fixado, mostrou o Afixar,
# e o robô tirou dos fixados o de menos visualizações; aberto de novo, depois do Perfil, o mesmo vídeo mostrou o
# Desafixar, e o lugar ficou vazio. Pedido do Rafael (25/11/2026): conferir se o vídeo já está fixado antes de tirar
# qualquer fixado, e o Perfil sempre com os FIXADOS_NO_PERFIL. O robô passa pelo Perfil antes de olhar a folha e, antes
# do Desafixar, confere o vídeo nos próprios fixados, abertos pela grade (_entre_os_fixados); o fixado que ele tira
# volta quando o novo não fica (_devolver_o_desfixado). DECISOES.md, Shopee Vídeo.
def _fixar_no_perfil(d, candidato, agora, no_lugar_vazio=False):
    """
    O vídeo das curtidas (candidato: {"video", "curtidas"}) nos fixados do Perfil: passa pelo Perfil (anotando as
    visualizações dos fixados, P300 1), abre o vídeo pela linha da curtida, confere no coração que ele tem as curtidas
    e, na folha do compartilhar, que não está fixado; copia o link e confere de novo, nos fixados da grade, que ele não
    é um deles; tira do Perfil o fixado que esfriou (_desfixar_o_que_esfriou) quando os FIXADOS_NO_PERFIL estão
    ocupados, abre o vídeo de novo e o fixa, conferindo cada passo, comenta nele (_comentar_no_fixado) e anota os
    fixados de novo, para o novo começar a contar o dia dele; o já fixado só ganha o comentário, se ainda não tem o do
    robô (_ja_fixado). no_lugar_vazio (P299 1): o mais curtido, com menos de MINIMO_DE_CURTIDAS, no lugar que sobra
    entre os fixados; nenhum sai, o já fixado fica sem o comentário (ele não está viralizando), e o lugar ocupado no
    meio da leitura (um fixado à mão) encerra o fixar dela. Devolve o que fez, ou "" quando o vídeo fica de fora (já
    fixado e comentado, ou com menos curtidas no coração), para olhar o seguinte. O fixar que para depois do desfixar
    devolve o que saiu e avisa o Rafael.
    """
    anotar_os_fixados(d, agora)
    xml = _abrir_pela_curtida(d, candidato["video"])
    video = interacoes.video_do_feed(xml)
    no_coracao = interacoes.curtidas_do_video(xml)
    if no_coracao is None:
        raise Parada(MOTIVO_DO_FIXAR + "sem o número de curtidas no coração do vídeo")
    if no_coracao < min(MINIMO_DE_CURTIDAS, candidato["curtidas"]):
        # A conta juntou linhas de vídeos diferentes: o coração não confirma.
        _anotar_visto(candidato["video"], agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "pulado", "o coração do vídeo com menos curtidas",
                                     ok=None, agora=agora)
        return ""
    legenda, do_cartao = video["legenda"], nome_no_cartao(xml)
    # O comentário no já fixado é do vídeo que viraliza (21/11/2026); o do lugar vazio não chegou lá.
    comentar = not no_lugar_vazio
    antes = "no lugar vazio; " if no_lugar_vazio else ""
    situacao = interacoes.estado_do_fixar(_abrir_a_folha(d))
    if situacao == "desfixar":
        # Fixado pelo Rafael, à mão: fica como está, e o vídeo que viraliza ganha o comentário, se o robô ainda não
        # comentou nele (pedido do Rafael, 21/11/2026).
        sem_comentario = comentar and _do_mesmo_video(_comentarios_dos_fixados(ler_estado(), agora),
                                                      candidato["video"]) is None
        link = _copiar_link_da_folha(d) if sem_comentario else ""
        _fechar_a_folha(d)
        return _ja_fixado(d, candidato, link, agora, antes.removesuffix("; "), comentar=comentar)
    if situacao != "fixar":
        raise Parada(MOTIVO_DO_FIXAR + "sem o Fixar na folha do compartilhar")
    link = _copiar_link_da_folha(d)
    _fechar_a_folha(d)
    curtidas = []
    if _entre_os_fixados(d, legenda, curtidas):
        # O player ficou no fixado de mesma legenda: o comentário sai nele.
        return _ja_fixado(d, candidato, link, agora, antes + "conferido nos fixados do Perfil", comentar=comentar)
    fixados = _fixados_do_perfil(d)
    if no_lugar_vazio and len(fixados) >= FIXADOS_NO_PERFIL:
        # Um fixado à mão no meio da leitura ocupou o lugar: nenhum sai pelo vídeo que não viraliza.
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "lugar ocupado", "no meio da leitura", ok=None,
                                     agora=agora)
        return "fixar no perfil: o lugar vazio entre os fixados foi ocupado no meio da leitura"
    cheio = len(fixados) >= FIXADOS_NO_PERFIL
    # O vídeo que viraliza só entra no lugar de um fixado que vendeu o mesmo que ele ou menos (P317 1).
    posts = vendidos_dos_posts(agora) if cheio else []
    if any(p["vendidos"] for p in posts):
        do_video = _vendidos_pela_legenda(legenda, posts) or _vendidos_por_item(agora).get(_item_do_nome(do_cartao, agora), 0)
        marcas = _marcas_dos_fixados(d, fixados)
        if do_video >= min(_vendidos_dos_fixados(marcas, posts, agora)[0], default=0) and conhecer_os_fixados(
                d, fixados, marcas, posts, agora):
            fixados = _fixados_do_perfil(d)
        menos = min(_vendidos_dos_fixados(marcas, posts, agora)[0], default=0)
        if do_video < menos:
            _anotar_visto(candidato["video"], agora)
            registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "pulado",
                                         f"pelas vendas: o vídeo que viraliza com {do_video}; o fixado que menos "
                                         f"vendeu com {menos}", ok=None, agora=agora)
            return ""
    # Com 1 ou 2 fixados, nenhum sai: o vídeo que viraliza só entra (pedido do Rafael, 25/11/2026).
    saiu = _desfixar_o_que_esfriou(d, fixados, agora, curtidas, posts) if cheio else None
    para_que = f"para dar lugar ao que está viralizando ({candidato['curtidas']} curtidas nas últimas 24 h)"
    fixou = _fixar_ou_devolver(d, lambda: _fixar_o_video(d, candidato["video"], legenda), saiu, link, para_que, agora)
    if not fixou:
        return _ja_fixado_depois(d, candidato, link, saiu, agora, antes, comentar=comentar)
    _anotar_visto(candidato["video"], agora)
    resultado, porque, aviso, feito = _o_que_o_fixar_diz(candidato, link, saiu, no_lugar_vazio)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, resultado, porque, ok=True, agora=agora)
    avisar(aviso)
    comentario = _comentar_no_fixado(d, candidato["video"], link, agora)
    # O vídeo que entrou começa a contar o dia dele agora (P300 1).
    _anotar_os_fixados_junto(d, agora)
    return f"fixar no perfil: {feito}; {comentario}"


def _fixar_ou_devolver(d, fixar, saiu, link, para_que, agora):
    """
    fixar() depois de tirar saiu dos fixados (None: nenhum saiu). A Parada no meio devolve o que saiu
    (_devolver_o_desfixado) e avisa o Rafael com os dois links; para_que: por que o novo ia entrar, no aviso.
    """
    try:
        return fixar()
    except Parada as e:
        if saiu:
            # O registro e o aviso saem mesmo quando a volta para no meio (a Verificação, um erro do celular).
            voltou = False
            try:
                voltou = _devolver_o_desfixado(d, saiu)
            finally:
                registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "devolvido" if voltou else "não devolvido",
                                             "o desfixado, depois do fixar que parou", ok=voltou, agora=agora)
                avisar(f"⚠️ Robô da Shopee Vídeo: tirei dos fixados do seu Perfil {_qual_saiu(saiu)}, {para_que}, "
                       f"mas não consegui fixar o novo ({e.motivo.removeprefix(MOTIVO_DO_FIXAR)}). "
                       + ("Pus de volta o que tinha tirado, e o seu Perfil continua com os "
                          f"{FIXADOS_NO_PERFIL} fixados. Tento de novo na próxima leitura das Notificações." if voltou
                          else "E não consegui pôr de volta o que tirei: se quiser, fixe-o à mão, para o Perfil "
                          f"voltar a ter os {FIXADOS_NO_PERFIL} fixados.")
                       + f"\n\n📤 Saiu: {saiu['link'] or SEM_O_LINK}\n📌 O que ia entrar: {link or SEM_O_LINK}")
        raise


def _o_que_o_fixar_diz(candidato, link, saiu, no_lugar_vazio=False, vendidos=None):
    """
    O que o fixar que deu certo anota e diz: (resultado, porque) para o registro, o aviso no privado e o que fez, para
    a rodada. A troca diz o que saiu (P300 1 e P317 1); o lugar vazio (P299 1), as curtidas do vídeo que entrou.
    vendidos: as unidades do vídeo que entrou pelas vendas (P317 1); None no que entrou pelas curtidas.
    """
    if vendidos is not None:
        vendidas = f"{_unidades(vendidos)} vendida" + ("s" if vendidos != 1 else "")
        aviso = (f"📌 Robô da Shopee Vídeo: fixei no seu Perfil o vídeo que mais vendeu nos últimos "
                 f"{DIAS_DAS_VENDAS_DOS_FIXADOS} dias ({vendidas} pelos seus vídeos).\n\n"
                 f"📌 Fixado agora: {link or SEM_O_LINK}")
        if not saiu:
            aviso += f"\n\nAinda havia lugar entre os {FIXADOS_NO_PERFIL} fixados: nenhum saiu."
            return "fixado", "pelas vendas: no lugar vazio", aviso, "fixei o vídeo que mais vendeu"
        return ("trocado", f"pelas vendas: no lugar do fixado {_qual(saiu)}", aviso + _linha_do_que_saiu(saiu),
                f"troquei o fixado {_qual(saiu)} pelo vídeo que mais vendeu")
    if no_lugar_vazio:
        curtidas = f"{candidato['curtidas']} curtida" + ("s" if candidato["curtidas"] != 1 else "")
        aviso = (f"📌 Robô da Shopee Vídeo: havia um lugar vazio entre os {FIXADOS_NO_PERFIL} fixados do seu Perfil, "
                 f"e fixei nele o seu vídeo com mais curtidas nas últimas 24 h que não estava fixado ({curtidas} nas "
                 f"Notificações, menos de {MINIMO_DE_CURTIDAS}).\n\n📌 Fixado agora: {link or SEM_O_LINK}")
        return "fixado", "no lugar vazio: o mais curtido em 24 h", aviso, "fixei no lugar vazio o mais curtido em 24 h"
    porque = f"no lugar do fixado {_qual(saiu)}" if saiu else f"com menos de {FIXADOS_NO_PERFIL} fixados no Perfil"
    aviso = (f"📌 Robô da Shopee Vídeo: fixei no seu Perfil o vídeo que está viralizando ({candidato['curtidas']} "
             f"curtidas nas últimas 24 h, nas Notificações).\n\n📌 Fixado agora: {link or SEM_O_LINK}")
    aviso += (_linha_do_que_saiu(saiu) if saiu
              else f"\n\nAinda havia lugar entre os {FIXADOS_NO_PERFIL} fixados: nenhum saiu.")
    feito = f"troquei o fixado {_qual(saiu)} pelo vídeo que viraliza" if saiu else "fixei o vídeo que viraliza"
    return ("trocado" if saiu else "fixado"), porque, aviso, feito


def _qual(saiu):
    """Como o fixado que saiu é chamado: o que está sem produto, o que menos vendeu (P317 1), o que menos cresceu
    (P300 1) ou o de menos visualizações."""
    if saiu.get("sem_produto"):
        return "sem produto"
    if saiu.get("pelas_vendas"):
        return "que menos vendeu"
    return "que menos cresceu" if saiu.get("ritmo") is not None else "de menos visualizações"


def _linha_do_que_saiu(saiu):
    """A linha do aviso com o fixado que saiu e o link dele."""
    if saiu.get("sem_produto"):
        return f"\n📤 Saiu dos fixados (a Shopee tirou o anúncio, e ele estava sem produto): {saiu['link'] or SEM_O_LINK}"
    if saiu.get("pelas_vendas"):
        return (f"\n📤 Saiu dos fixados (o que menos vendeu nos últimos {DIAS_DAS_VENDAS_DOS_FIXADOS} dias: "
                f"{_unidades(saiu['vendidos'])}): {saiu['link'] or SEM_O_LINK}")
    if saiu.get("ritmo") is not None:
        dias = f"{saiu['dias']} dia" + ("s" if saiu["dias"] != 1 else "")
        return (f"\n📤 Saiu dos fixados (o que menos cresceu: {_com_pontos(saiu['ritmo'])} visualizações por dia "
                f"em {dias}; {_com_pontos(saiu['vistas'])} no total): {saiu['link'] or SEM_O_LINK}")
    return (f"\n📤 Saiu dos fixados (o de menos visualizações, {_com_pontos(saiu['vistas'])}): "
            f"{saiu['link'] or SEM_O_LINK}")


def _com_pontos(numero):
    """O número com o ponto dos milhares, como o Rafael lê (1.200)."""
    return f"{numero:,}".replace(",", ".")


def _qual_saiu(saiu):
    """O fixado que saiu, nos avisos: o que menos vendeu (P317 1), o que menos cresceu (P300 1) ou, sem o ritmo dele,
    o de menos visualizações."""
    return f"o vídeo {_qual(saiu)}"


def _entre_os_fixados(d, legenda, curtidas=None):
    """
    O vídeo da legenda é um dos fixados do Perfil? Abre cada fixado pela grade (aberto por ela, o app sabe que ele está
    fixado) e compara a legenda do player com a do vídeo que viraliza (_mesmo_video). True deixa o player no fixado de
    mesma legenda; False, no último aberto. Sem a legenda do vídeo que viraliza, nenhum fixado se distingue dele: para
    antes de tirar algum. curtidas (uma lista): recebe as curtidas do coração de cada fixado aberto, na ordem da grade
    (None no que não mostra o número), o desempate da troca (P300 1).
    """
    if not _comeco_da_legenda(legenda):
        raise Parada(MOTIVO_DO_FIXAR + "sem a legenda do vídeo para conferir nos fixados")
    for i in range(FIXADOS_NO_PERFIL):
        fixados = _fixados_do_perfil(d)
        if i >= len(fixados):
            return False
        xml, ponto = tela(d), ps._centro(fixados[i])
        if ps.proibido_no_ponto(xml, *ponto):
            raise Parada(ps.RECUSA)
        d.click(*ponto)
        pausa(6)
        xml = _esperar_o_player(d)
        if curtidas is not None:
            curtidas.append(interacoes.curtidas_do_video(xml))
        if _mesmo_video(legenda, interacoes.video_do_feed(xml)["legenda"]):
            return True
    return False


def _ja_fixado(d, candidato, link, agora, detalhe="", abrir=None, comentar=True):
    """
    O vídeo que viraliza que já está fixado fica como está e ganha o comentário, se o robô ainda não comentou nele
    (pedido do Rafael, 21/11/2026): no player aberto ou no que abrir() abre. Sai da conta por ESPERA_DO_JA_VISTO.
    Devolve o que fez, ou "" quando ele já tem o comentário do robô, para olhar o vídeo seguinte. comentar=False (o
    do lugar vazio, P299 1): sem o comentário.
    """
    _anotar_visto(candidato["video"], agora)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "já fixado", detalhe, ok=None, agora=agora)
    if not comentar or _do_mesmo_video(_comentarios_dos_fixados(ler_estado(), agora), candidato["video"]) is not None:
        return ""
    return (MOTIVO_DO_FIXAR + "o vídeo que viraliza já estava fixado; "
            + _comentar_no_fixado(d, candidato["video"], link, agora, abrir=abrir))


def _abrir_pela_curtida(d, video):
    """
    Abre o vídeo pela linha de curtida dele nas Notificações (a capa pequena de marca parecida com video), rolando a
    lista até ROLADAS_NAS_RESPOSTAS vezes, e devolve a tela do player (_esperar_o_player). Parada sem a linha.
    """
    _ir_as_notificacoes(d)
    for vez in range(ROLADAS_NAS_RESPOSTAS + 1):
        xml = tela(d)
        linhas = interacoes.curtidas_das_notificacoes(xml, FILTRO_DOS_VIDEOS)
        if linhas:
            imagem = d.screenshot()
            for linha in linhas:
                marca = visualizacoes.marca_da_miniatura(imagem, linha["miniatura"])
                if marca and visualizacoes.diferenca(marca, video) <= visualizacoes.MARCA_PARECIDA:
                    if ps.proibido_no_ponto(xml, *linha["ponto"]):
                        raise Parada(ps.RECUSA)
                    d.click(*linha["ponto"])
                    pausa(4)
                    return _esperar_o_player(d)
        if vez < ROLADAS_NAS_RESPOSTAS:
            ps.rolar(d)
            pausa(2)
    raise Parada(MOTIVO_DO_FIXAR + "a curtida do vídeo não está mais nas Notificações")


def _esperar_o_player(d):
    """
    A tela do player do vídeo aberto, esperada por até ESPERA_DO_PLAYER s, com o painel de comentários
    fechado (às vezes ele abre sozinho por cima do vídeo).
    """
    voltas = max(1, ESPERA_DO_PLAYER // 3)
    for volta in range(voltas + 1):
        xml = tela(d)
        if interacoes.painel_aberto(xml):
            d.press("back")
            pausa(2)
            continue
        if interacoes.video_do_feed(xml):
            return xml
        if volta < voltas:
            pausa(3)
    raise Parada(MOTIVO_DO_FIXAR + "o vídeo não abriu no player")


def _abrir_a_folha(d):
    """Abre a folha do compartilhar do vídeo do player (o painel de comentários fechado antes) e devolve a tela dela."""
    xml = tela(d)
    if interacoes.painel_aberto(xml):
        d.press("back")
        pausa(2)
        xml = tela(d)
    ponto = interacoes.compartilhar_do_video(xml)
    if not ponto:
        raise Parada(MOTIVO_DO_FIXAR + "sem o compartilhar no vídeo")
    if ps.proibido_no_ponto(xml, *ponto):
        raise Parada(ps.RECUSA)
    d.click(*ponto)
    pausa(3)
    folha = esperar_na_tela(d, "Copiar link", ESPERA_DA_FOLHA)
    if not folha:
        raise Parada(MOTIVO_DO_FIXAR + "a folha do compartilhar não abriu")
    return folha


def _fechar_a_folha(d):
    """Fecha a folha do compartilhar com o voltar, só se ela ainda está aberta: o voltar a mais sairia do vídeo."""
    for _ in range(2):
        if not interacoes.texto_exato(tela(d), "Copiar link"):
            return
        d.press("back")
        pausa(2)


def _tocar_exato(d, rotulos, espera=3):
    """
    Toca no elemento de texto igual a um dos nomes do botão (rotulos: um texto ou os nomes dele em cada celular, como
    interacoes.FIXAR; pelo texto exato, o Fixar nunca cai no Desfixar), nunca num proibido.
    """
    rotulos = (rotulos,) if isinstance(rotulos, str) else tuple(rotulos)
    xml = tela(d)
    texto = interacoes.rotulo_na_tela(xml, rotulos)
    if not texto:
        raise Parada(f"{MOTIVO_DO_FIXAR}sem o {rotulos[0]} na folha do compartilhar")
    ponto = interacoes.texto_exato(xml, texto)
    if ps.eh_alvo_proibido(texto) or ps.proibido_no_ponto(xml, *ponto):
        raise Parada(ps.RECUSA)
    d.click(*ponto)
    pausa(espera)


def _copiar_link_da_folha(d):
    """
    O link do vídeo pelo Copiar link da folha aberta, com a área de transferência limpa antes (um link
    antigo nunca vai no aviso); "" sem ele.
    """
    try:
        d.set_clipboard("")
    except Exception:
        return ""
    _tocar_exato(d, "Copiar link")
    return ps.link_copiado(d)


def _fixados_do_perfil(d):
    """Os vídeos com o selo Fixado na grade do Perfil (os primeiros dela): [{"caixa", "fixado", "vistas"}]."""
    ir_ao_perfil(d)
    for tentativa in range(TENTATIVAS_DA_MARCA):
        if tentativa:
            pausa(PAUSA_DA_MARCA)
        quadros = quadros_da_grade(tela(d))
        if quadros:
            return [q for q in quadros if q["fixado"]]
    raise Parada(MOTIVO_DO_FIXAR + "a grade do Perfil não carregou")


def _marcas_dos_fixados(d, fixados):
    """
    As marcas das capas dos fixados (os quadros da grade na tela), na ordem deles: None na capa que não carregou
    depois de TENTATIVAS_DA_MARCA prints, com a pausa entre eles.
    """
    marcas = [None] * len(fixados)
    for tentativa in range(TENTATIVAS_DA_MARCA):
        if tentativa:
            pausa(PAUSA_DA_MARCA)
        imagem = d.screenshot()
        marcas = [marca or visualizacoes.marca_da_capa(imagem, q["caixa"]) for marca, q in zip(marcas, fixados)]
        if all(marcas):
            break
    return marcas


def _mesma_capa(marca, outra):
    return bool(marca and outra) and visualizacoes.diferenca(marca, outra) <= visualizacoes.MARCA_PARECIDA


def _notas_dos_fixados(agora=None):
    """
    As visualizações anotadas dos fixados (P300 1) nos últimos DIAS_DO_RITMO_DOS_FIXADOS dias: [{"marca", "vistas",
    "em"}], a marca a da capa na grade do Perfil.
    """
    limite = _momento(agora_br(agora) - timedelta(days=DIAS_DO_RITMO_DOS_FIXADOS))
    return [n for n in (db.ler_config(CHAVE_DOS_FIXADOS, {}) or {}).get("notas") or [] if (n.get("em") or "") >= limite]


def _guardar_os_fixados(fixados, marcas, agora=None):
    """
    Anota as visualizações de cada fixado com a capa e o número na grade (P300 1), uma vez por dia cada um, e registra
    quantos entraram; as anotações de mais de DIAS_DO_RITMO_DOS_FIXADOS dias saem. Com os FIXADOS_NO_PERFIL na grade,
    todos com a capa, as do vídeo que não está mais entre eles também saem: fixado de novo, ele conta do zero, como o
    recém-fixado (um quadro cortado ou sem a capa nunca apaga as de um fixado). Sem fixado na grade, nada muda.
    """
    if not fixados:
        return
    momento = _momento(agora)
    limite = _momento(agora_br(agora) - timedelta(days=DIAS_DO_RITMO_DOS_FIXADOS))
    lidos = [(marca, q["vistas"]) for q, marca in zip(fixados, marcas) if marca and q["vistas"] is not None]
    todas = len(fixados) >= FIXADOS_NO_PERFIL and len(marcas) == len(fixados) and all(marcas)

    def anotar(dados):
        notas = [n for n in dados.get("notas") or [] if (n.get("em") or "") >= limite
                 and (not todas or any(_mesma_capa(n["marca"], marca) for marca in marcas))]
        novas = 0
        for marca, vistas in lidos:
            if not any(n["em"][:10] == momento[:10] and _mesma_capa(n["marca"], marca) for n in notas):
                notas.append({"marca": marca, "vistas": vistas, "em": momento})
                novas += 1
        dados["notas"] = notas
        return novas

    novas = db.atualizar_config(CHAVE_DOS_FIXADOS, anotar) or 0
    registro_processos.registrar(REGISTRO, PROCESSO_DOS_FIXADOS, "anotados",
                                 f"{novas} nova(s); {len(lidos)} de {len(fixados)} fixado(s) com a capa e o número",
                                 ok=bool(lidos), agora=agora)


def anotar_os_fixados(d, agora=None):
    """Os fixados da grade do Perfil (_fixados_do_perfil), com as visualizações anotadas (P300 1): (fixados, marcas)."""
    fixados = _fixados_do_perfil(d)
    marcas = _marcas_dos_fixados(d, fixados)
    _guardar_os_fixados(fixados, marcas, agora)
    return fixados, marcas


def _anotar_os_fixados_junto(d, agora=None):
    """As visualizações dos fixados anotadas no meio de outra coisa (P300 1): só a Verificação segue adiante."""
    try:
        anotar_os_fixados(d, agora)
    except Verificacao:
        raise
    except Parada as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não anotei os fixados: {ps.mascarar(e.motivo)}")
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_FIXADOS, "parou", e.motivo.removeprefix(MOTIVO_DO_FIXAR),
                                     ok=False, agora=agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao anotar os fixados: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DOS_FIXADOS, "erro", type(e).__name__, ok=False, agora=agora)


def _anotar_os_fixados_da_grade(d, quadros, marcas, agora=None):
    """
    Os fixados da tela da grade lida para as visualizações dos posts (anotar_visualizacoes): as visualizações deles
    entram nas anotações do dia (P300 1), sem toque a mais; a capa de fixado que ainda não carregou ganha mais prints
    (_marcas_dos_fixados). Erro aqui não segura a leitura.
    """
    try:
        fixados = [q for q in quadros if q["fixado"]]
        marcas = [marca for q, marca in zip(quadros, marcas) if q["fixado"]]
        if not all(marcas):
            marcas = _marcas_dos_fixados(d, fixados)
        _guardar_os_fixados(fixados, marcas, agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao anotar os fixados da grade: {type(e).__name__}")


def _ritmo_do_fixado(notas, marca, vistas, agora=None):
    """
    O ritmo do fixado de capa marca, com vistas visualizações agora: {"ritmo", "dias", "primeira"}. primeira: o momento
    da anotação mais velha dele nas notas (None sem nenhuma, ou sem a marca); ritmo: as visualizações por dia desde ela
    (None quando ela tem menos de HORAS_PARA_O_RITMO horas); dias: os dias desde ela, para o aviso.
    """
    dele = [n for n in notas if _mesma_capa(n["marca"], marca)]
    if not dele:
        return {"ritmo": None, "dias": 0, "primeira": None}
    primeira = min(dele, key=lambda n: n["em"])
    horas = (datetime.strptime(_momento(agora), "%Y-%m-%d %H:%M:%S")
             - datetime.strptime(primeira["em"], "%Y-%m-%d %H:%M:%S")).total_seconds() / 3600
    ritmo = round((vistas - primeira["vistas"]) * 24 / horas) if horas >= HORAS_PARA_O_RITMO else None
    return {"ritmo": ritmo, "dias": max(1, round(horas / 24)), "primeira": primeira["em"]}


def _o_que_esfriou(fixados, marcas, agora=None, curtidas=None, vendidos=None):
    """
    O fixado que sai na troca (P300 1), entre os que mostram o número na grade: (quadro, ritmo, porque), ritmo o
    {"ritmo", "dias"} dele. O que está sem produto (a capa sem a sacolinha: a Shopee tirou o anúncio) sai antes dos que
    têm um. vendidos (as unidades de cada fixado, na ordem deles, P317 1): sai o que menos vendeu, e
    o resto vale no empate. Sai o de menor ritmo (_ritmo_do_fixado); no empate, o de menos curtidas no coração
    (curtidas: as de cada fixado, na ordem deles, lidas em _entre_os_fixados; sem o número de algum, não desempatam) e
    depois o de menos visualizações. O fixado sem o ritmo (o recém-fixado) fica. Sem o ritmo de nenhum, sai o de menos
    visualizações, menos o que tem a 1ª anotação mais nova que a dos outros (fixado depois deles), e o ritmo vai None.
    (None, None, "") sem o número de nenhum.
    """
    notas = _notas_dos_fixados(agora)
    curtidas = list(curtidas or [])
    lidos = []
    for i, (quadro, marca) in enumerate(zip(fixados, marcas)):
        if quadro["vistas"] is not None:
            ritmo = _ritmo_do_fixado(notas, marca, quadro["vistas"], agora)
            lidos.append({"quadro": quadro, "coracao": curtidas[i] if i < len(curtidas) else None,
                          "vendidos": vendidos[i] if vendidos and i < len(vendidos) else 0, **ritmo})
    if not lidos:
        return None, None, ""
    antes = ""
    # Quem abre o fixado sem produto não tem o que comprar. Decisão do Claude (25/12/2026, P449 1): DECISOES.md, Shopee Vídeo.
    sem_produto = [f for f in lidos if f["quadro"].get("produto") is False]
    if 0 < len(sem_produto) < len(lidos):
        lidos, antes = sem_produto, "o que está sem produto"
    menos = min(f["vendidos"] for f in lidos)
    if any(f["vendidos"] > menos for f in lidos):
        lidos, antes = [f for f in lidos if f["vendidos"] == menos], (antes + ", " if antes else "") + "o que menos vendeu"
    if antes and len(lidos) == 1:
        alvo = lidos[0]
        return alvo["quadro"], ({"ritmo": alvo["ritmo"], "dias": alvo["dias"]} if alvo["ritmo"] is not None else None), antes
    no_empate = (antes + "; no empate, ") if antes else ""
    com_ritmo = [f for f in lidos if f["ritmo"] is not None]
    if not com_ritmo:
        mais_velha = min((f["primeira"] for f in lidos if f["primeira"]), default=None)
        antigos = [f for f in lidos if f["primeira"] in (None, mais_velha)]
        return (min(antigos, key=lambda f: f["quadro"]["vistas"])["quadro"], None,
                no_empate + "o de menos visualizações")
    menor = min(f["ritmo"] for f in com_ritmo)
    empatados = [f for f in com_ritmo if f["ritmo"] == menor]
    pelo_coracao = (len({f["coracao"] for f in empatados}) > 1
                    and all(f["coracao"] is not None for f in empatados))
    alvo = min(empatados, key=lambda f: ((f["coracao"] if pelo_coracao else 0), f["quadro"]["vistas"]))
    porque = no_empate + "o que menos cresceu" + ("; no empate, o de menos curtidas" if pelo_coracao else "")
    return alvo["quadro"], {"ritmo": alvo["ritmo"], "dias": alvo["dias"]}, porque


def _desfixar_o_que_esfriou(d, fixados, agora, curtidas=None, posts=None):
    """
    Tira dos fixados o que esfriou (_o_que_esfriou, P300 1), pelas capas na tela da grade: abre o vídeo, confere o
    Desfixar na folha do compartilhar, copia o link, toca no Desfixar e confere com a folha aberta de novo (o Fixar no
    lugar). posts (vendidos_dos_posts, P317 1): sai o que menos vendeu, e o resto vale no empate. Devolve {"link",
    "vistas", "ritmo", "dias", "vendidos", "pelas_vendas", "sem_produto"}, o ritmo None quando saiu o de menos
    visualizações, pelas_vendas True quando outro fixado vendeu mais que ele e sem_produto True quando ele saiu por estar
    sem produto. O que saiu fica guardado (_anotar_o_tirado): ele volta
    no lugar vazio sem vídeo curtido para ele (P299 1).
    """
    marcas = _marcas_dos_fixados(d, fixados)
    vendidos = _vendidos_dos_fixados(marcas, posts, agora)[0] if posts else None
    alvo, ritmo, porque = _o_que_esfriou(fixados, marcas, agora, curtidas, vendidos)
    if not alvo:
        raise Parada(MOTIVO_DO_FIXAR + "sem as visualizações dos fixados na grade")
    dele = vendidos[fixados.index(alvo)] if vendidos else 0
    pelas_vendas = bool(vendidos) and any(v > dele for v in vendidos)
    xml, ponto = tela(d), ps._centro(alvo)
    if ps.proibido_no_ponto(xml, *ponto):
        raise Parada(ps.RECUSA)
    d.click(*ponto)
    pausa(6)
    _esperar_o_player(d)
    if interacoes.estado_do_fixar(_abrir_a_folha(d)) != "desfixar":
        raise Parada(MOTIVO_DO_FIXAR + "o vídeo do selo Fixado não mostrou o Desfixar")
    link = _copiar_link_da_folha(d)
    if not interacoes.rotulo_na_tela(tela(d), interacoes.DESFIXAR):
        # O Copiar link fechou a folha.
        _abrir_a_folha(d)
    _tocar_exato(d, interacoes.DESFIXAR)
    _fechar_a_folha(d)
    if interacoes.estado_do_fixar(_abrir_a_folha(d)) != "fixar":
        raise Parada(MOTIVO_DO_FIXAR + "o Desfixar não ficou")
    _fechar_a_folha(d)
    _anotar_o_tirado(link, marcas[fixados.index(alvo)], agora)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_FIXAR, "desfixado", porque, ok=True, agora=agora)
    return {"link": link, "vistas": alvo["vistas"], **(ritmo or {"ritmo": None, "dias": 0}), "vendidos": dele,
            "pelas_vendas": pelas_vendas, "sem_produto": porque.startswith("o que está sem produto")}


def _mesmo_video(legenda, outra):
    """
    As duas legendas lidas no player são do mesmo vídeo? Pelo começo, sem o "... Veja mais" do corte (que pode cair
    em lugares diferentes) e sem os espaços nem os caracteres invisíveis, como em legenda_do_post.
    """
    a, b = _comeco_da_legenda(legenda), _comeco_da_legenda(outra)
    if a == b:
        return True
    curta, longa = sorted((a, b), key=len)
    return len(curta) >= LETRAS_DA_LEGENDA and longa.startswith(curta)


def _comeco_da_legenda(texto):
    """A legenda lida no player sem o "... Veja mais" do corte, sem os espaços nem os caracteres invisíveis."""
    return ps._o_que_conta(re.split(r"\.\.\.|…|Veja mais", texto or "")[0])


def _fixar_o_video(d, video, legenda, link=""):
    """
    Abre de novo o vídeo das curtidas pela linha dele, ou pelo link do post (o que mais vendeu, P317 1), confere que é o
    mesmo vídeo (pela legenda) e o fixa (_tocar_no_fixar). True quando fixou; False, sem tocar em nada, quando a folha
    já mostra o Desfixar (o vídeo já estava fixado: o app só mostrou agora, ou o Rafael o fixou no meio).
    """
    if link:
        aberto, de_onde = _abrir_o_video_do_post(d, link), "pelo link do post"
    else:
        aberto, de_onde = interacoes.video_do_feed(_abrir_pela_curtida(d, video)), "pela curtida"
    if not _mesmo_video(legenda, aberto["legenda"]):
        raise Parada(MOTIVO_DO_FIXAR + f"outro vídeo abriu {de_onde}")
    if interacoes.estado_do_fixar(_abrir_a_folha(d)) == "desfixar":
        _fechar_a_folha(d)
        return False
    _tocar_no_fixar(d)
    return True


def _tocar_no_fixar(d):
    """
    Toca no Fixar da folha do compartilhar aberta e confere com a folha aberta de novo (o Desfixar no lugar). O aviso
    do limite de fixados ("Você só pode fixar até 3 vídeos") para.
    """
    _tocar_exato(d, interacoes.FIXAR)
    if interacoes.limite_de_fixados(tela(d)):
        raise Parada(MOTIVO_DO_FIXAR + "o app disse que o limite de fixados acabou")
    _fechar_a_folha(d)
    if interacoes.estado_do_fixar(_abrir_a_folha(d)) != "desfixar":
        raise Parada(MOTIVO_DO_FIXAR + "o Fixar não ficou")
    _fechar_a_folha(d)


def _devolver_o_desfixado(d, saiu):
    """
    Fixa de novo o vídeo que saiu dos fixados (saiu: {"link", "vistas"}), aberto pelo link copiado antes do Desfixar.
    True quando ele voltou (ou já estava fixado), e ele deixa de ser o último tirado (P299 1); False sem o link ou
    quando o Fixar não ficou. O resto (a Verificação, um erro do celular) segue adiante, e quem chamou avisa o Rafael
    do mesmo jeito.
    """
    if not saiu.get("link"):
        return False
    try:
        _abrir_o_video_do_post(d, saiu["link"])
        if interacoes.estado_do_fixar(_abrir_a_folha(d)) != "desfixar":
            _tocar_no_fixar(d)
        _fechar_a_folha(d)
        _esquecer_o_tirado(saiu["link"])
        return True
    except Parada as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O fixado tirado por engano não voltou: {e.motivo}")
        return False


def _ja_fixado_depois(d, candidato, link, saiu, agora, antes="", comentar=True,
                      para_que="para dar lugar ao que está viralizando"):
    """
    O vídeo que viraliza que só se mostrou fixado quando abriu de novo para o Fixar: já estava fixado, e a troca não
    devia ter acontecido. O que saiu dos fixados volta (_devolver_o_desfixado); sem voltar, o Rafael recebe o link dele
    para fixar à mão. Depois, como no já fixado (_ja_fixado), com o vídeo que viraliza aberto de novo para o comentário.
    antes: o começo do registro (o do lugar vazio, P299 1, e o das vendas, P317 1); comentar: como no _ja_fixado;
    para_que: por que o vídeo ia entrar, no aviso.
    """
    detalhe = antes + "ao abrir de novo"
    if saiu:
        # O aviso sai mesmo quando a volta para no meio (a Verificação, um erro do celular).
        voltou = False
        try:
            voltou = _devolver_o_desfixado(d, saiu)
        finally:
            if not voltou:
                avisar(f"⚠️ Robô da Shopee Vídeo: tirei dos fixados do seu Perfil {_qual_saiu(saiu)} {para_que}, "
                       f"mas ele já estava fixado, e não consegui fixar de novo o que tirei. Se quiser, fixe-o à mão, "
                       f"para o Perfil voltar a ter os {FIXADOS_NO_PERFIL} fixados.\n\n📤 Saiu: "
                       f"{saiu['link'] or SEM_O_LINK}")
        detalhe = antes + "depois do desfixar; o desfixado " + ("voltou" if voltou else "não voltou")

    def abrir():
        if link:
            return _abrir_o_video_do_post(d, link)
        return interacoes.video_do_feed(_abrir_pela_curtida(d, candidato["video"]))

    return _ja_fixado(d, candidato, link, agora, detalhe, abrir=abrir, comentar=comentar)


def _comentarios_dos_fixados(dados, agora=None):
    """Os comentários nos vídeos fixados (fixados_comentarios do estado) dos últimos DIAS_ENTRE_COMENTARIOS dias."""
    limite = _momento(agora_br(agora) - timedelta(days=interacoes.DIAS_ENTRE_COMENTARIOS))
    return [c for c in dados.get("fixados_comentarios") or [] if (c.get("em") or "") >= limite]


def _do_mesmo_video(comentarios, video):
    """O comentário do vídeo (a marca da capa das curtidas, parecida) entre os comentários, ou None."""
    return next((c for c in comentarios
                 if visualizacoes.diferenca(c["video"], video) <= visualizacoes.MARCA_PARECIDA), None)


def _anotar_o_comentario_do_fixado(video, link, resultado, agora=None):
    """
    Anota o resultado do comentário no vídeo fixado ("falhou" conta mais uma tentativa) e devolve quantas
    tentativas ele já teve. Os de mais de DIAS_ENTRE_COMENTARIOS dias saem do estado.
    """
    def anotar(dados):
        comentarios = _comentarios_dos_fixados(dados, agora)
        achado = _do_mesmo_video(comentarios, video)
        if not achado:
            achado = {"video": video, "link": link, "em": _momento(agora), "tentativas": 0}
            comentarios.append(achado)
        achado["link"] = achado.get("link") or link
        achado["resultado"] = resultado
        if resultado == "falhou":
            achado["tentativas"] = achado.get("tentativas", 0) + 1
        dados["fixados_comentarios"] = comentarios
        return achado["tentativas"]

    return db.atualizar_config(CHAVE_ESTADO, anotar) or 0


def comentario_do_fixado_pendente(agora=None):
    """
    O vídeo fixado pelo robô cujo comentário não saiu e volta agora (menos de TENTATIVAS_DO_COMENTARIO_FIXADO
    tentativas), o mais velho primeiro; None sem nenhum.
    """
    pendentes = [c for c in _comentarios_dos_fixados(ler_estado(), agora)
                 if c.get("resultado") == "falhou" and c.get("tentativas", 0) < TENTATIVAS_DO_COMENTARIO_FIXADO]
    return min(pendentes, key=lambda c: c.get("em") or "", default=None)


def _legenda_sem_o_corte(legenda):
    """A legenda do player sem o "... Veja mais" do corte: o título do vídeo para a IA."""
    return re.split(r"\.\.\.|…|Veja mais", legenda or "")[0].strip()


def _comentar_no_fixado(d, video, link, agora, abrir=None):
    """
    O comentário no vídeo fixado (video: a marca da capa das curtidas), que está no player ou abre por abrir() (na
    nova tentativa): _comentar_no_aberto, com a legenda do player no lugar do título. O aviso vai ao privado com o
    texto e o link. O que não dá certo fica no registro e no caso e volta na próxima leitura das Notificações
    (comentario_do_fixado_pendente); na última tentativa, o Rafael recebe o porquê e o link. Devolve o que fez, numa
    frase para o que o fixar devolve. A Verificação segue adiante.
    """
    anterior = _do_mesmo_video(_comentarios_dos_fixados(ler_estado(), agora), video)
    if anterior and anterior.get("resultado") in interacoes.COMENTADOS_NO_PROPRIO:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_COMENTARIO_FIXADO, "já comentado",
                                     f"há menos de {interacoes.DIAS_ENTRE_COMENTARIOS} dias", ok=None, agora=agora)
        return "já tinha comentado nele"
    guardado = False
    try:
        aberto = abrir() if abrir else interacoes.video_do_feed(_esperar_o_player(d))
        resultado, texto, curtidas = _comentar_no_aberto(d, aberto, ONDE_DO_FIXADO, "",
                                                         _legenda_sem_o_corte(aberto["legenda"]), agora=agora)
    except Verificacao:
        raise
    except Parada as e:
        motivo, guardado = e.motivo.removeprefix(MOTIVO_DO_FIXAR), e.caso_guardado
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O comentário no vídeo fixado não saiu: {type(e).__name__}")
        motivo = f"erro inesperado ({type(e).__name__})"
    else:
        _anotar_o_comentario_do_fixado(video, link, resultado, agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_COMENTARIO_FIXADO, resultado, ok=resultado == "comentado",
                                     agora=agora)
        avisar(_aviso_do_comentario(resultado, texto, curtidas, onde=NO_VIDEO_FIXADO) + linha_do_link(link, SEM_O_LINK))
        return "comentei nele" if resultado == "comentado" else "comentei nele, sem o comentário aparecer na lista"
    tentativas = _anotar_o_comentario_do_fixado(video, link, "falhou", agora)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_COMENTARIO_FIXADO, "parou", motivo, ok=False, agora=agora)
    if not guardado:
        try:
            _guardar_caso(d, "fixar", "parou", f"comentar no vídeo fixado: {motivo}", agora=agora)
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] Caso do comentário no fixado não guardado: {type(e).__name__}")
    if tentativas < TENTATIVAS_DO_COMENTARIO_FIXADO:
        return f"o comentário nele parou ({motivo}), e volta na próxima leitura"
    _anotar_o_comentario_do_fixado(video, link, "desistiu", agora)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_COMENTARIO_FIXADO, "desistiu", motivo, ok=False, agora=agora)
    avisar(f"⚠️ Robô da Shopee Vídeo: não consegui comentar {NO_VIDEO_FIXADO} ({motivo}), em "
           f"{TENTATIVAS_DO_COMENTARIO_FIXADO} tentativas. Se quiser, comente à mão." + linha_do_link(link, SEM_O_LINK))
    return f"o comentário nele parou ({motivo}), na última tentativa"


def _comentar_de_novo_no_fixado(d, agora):
    """
    A nova tentativa do comentário no vídeo fixado que não saiu (comentario_do_fixado_pendente), uma por leitura das
    Notificações: o vídeo abre pelo link copiado no fixar (como o do post, P148 2) ou, sem ele, pela linha da
    curtida. Devolve o que fez, ou "" sem nenhuma pendente.
    """
    pendente = comentario_do_fixado_pendente(agora)
    if not pendente:
        return ""

    def abrir():
        if pendente.get("link"):
            return _abrir_o_video_do_post(d, pendente["link"])
        return interacoes.video_do_feed(_abrir_pela_curtida(d, pendente["video"]))

    return (f"{MOTIVO_DO_FIXAR}vídeo fixado antes: "
            + _comentar_no_fixado(d, pendente["video"], pendente.get("link") or "", agora, abrir))


# O vídeo que o Rafael fixou à mão em 20/11 ficou sem o comentário, e ele o pediu (21/11/2026: "Esse caso é agora,
# porque eu fixei nele ontem, mas não comentou"). Pedido de uma vez só, pela data: na leitura seguinte das
# Notificações, o robô comenta no 1º fixado da grade do Perfil (o Fixar põe o vídeo no topo: o 1º é o mais novo),
# conferido pelo Desfixar na folha do compartilhar. O que para antes do comentário volta na leitura seguinte, até
# TENTATIVAS_DO_PEDIDO vezes; o comentário que para volta pelo link, como o do fixar. DECISOES.md, Shopee Vídeo.
PEDIDOS_DE_COMENTARIO_NO_1O_FIXADO = ("2026-11-21",)
TENTATIVAS_DO_PEDIDO = 3
# A marca do vídeo do pedido no estado dos comentários quando a capa da grade não carrega no print.
MARCA_SEM_A_CAPA = "0" * 16


def _pedido_do_1o_fixado():
    """O pedido de comentário no 1º fixado ainda não feito e com tentativas sobrando, ou None."""
    anotados = ler_estado().get("pedidos_do_fixado") or {}
    return next((p for p in PEDIDOS_DE_COMENTARIO_NO_1O_FIXADO
                 if not (anotados.get(p) or {}).get("feito")
                 and (anotados.get(p) or {}).get("tentativas", 0) < TENTATIVAS_DO_PEDIDO), None)


def _anotar_o_pedido(pedido, feito):
    """Conta mais uma tentativa do pedido de comentário no 1º fixado (feito: o vídeo chegou ao comentário)."""
    def anotar(dados):
        pedidos = dados.setdefault("pedidos_do_fixado", {})
        atual = pedidos.setdefault(pedido, {"tentativas": 0, "feito": False})
        atual["tentativas"] += 1
        atual["feito"] = atual["feito"] or feito

    db.atualizar_config(CHAVE_ESTADO, anotar)


def _marca_do_quadro(d, quadro):
    """A marca da capa do quadro da grade (visualizacoes.marca_da_capa), esperando ela carregar; ou MARCA_SEM_A_CAPA."""
    for tentativa in range(TENTATIVAS_DA_MARCA):
        if tentativa:
            pausa(PAUSA_DA_MARCA)
        marca = visualizacoes.marca_da_capa(d.screenshot(), quadro["caixa"])
        if marca:
            return marca
    return MARCA_SEM_A_CAPA


def _comentar_no_1o_fixado(d, agora):
    """
    O pedido de uma vez do comentário no 1º fixado da grade do Perfil (PEDIDOS_DE_COMENTARIO_NO_1O_FIXADO): abre o
    vídeo pela grade, confere na folha do compartilhar que ele está fixado (o Desfixar), copia o link e comenta
    (_comentar_no_fixado, com a marca da capa da grade). Devolve o que fez, ou "" sem pedido. A Verificação segue
    adiante.
    """
    pedido = _pedido_do_1o_fixado()
    if not pedido:
        return ""
    try:
        fixados = _fixados_do_perfil(d)
        if not fixados:
            raise Parada(MOTIVO_DO_FIXAR + "nenhum vídeo com o selo Fixado na grade do Perfil")
        primeiro = fixados[0]
        marca = _marca_do_quadro(d, primeiro)
        xml, ponto = tela(d), ps._centro(primeiro)
        if ps.proibido_no_ponto(xml, *ponto):
            raise Parada(ps.RECUSA)
        d.click(*ponto)
        pausa(6)
        _esperar_o_player(d)
        if interacoes.estado_do_fixar(_abrir_a_folha(d)) != "desfixar":
            raise Parada(MOTIVO_DO_FIXAR + "o 1º vídeo do selo Fixado não mostrou o Desfixar")
        link = _copiar_link_da_folha(d)
        _fechar_a_folha(d)
    except Verificacao:
        raise
    except Exception as e:
        if isinstance(e, Parada):
            porque, guardado = e.motivo.removeprefix(MOTIVO_DO_FIXAR), e.caso_guardado
        else:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] O 1º fixado do Perfil não abriu: {type(e).__name__}")
            porque, guardado = f"erro inesperado ({type(e).__name__})", False
        _anotar_o_pedido(pedido, False)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_COMENTARIO_FIXADO, "parou", f"1º fixado: {porque}",
                                     ok=False, agora=agora)
        if not guardado:
            try:
                _guardar_caso(d, "fixar", "parou", f"comentar no 1º fixado: {porque}", agora=agora)
            except Exception as erro:
                logger.warning(f"⚠️ [Robô Shopee Vídeo] Caso do 1º fixado não guardado: {type(erro).__name__}")
        return f"{MOTIVO_DO_FIXAR}1º fixado do Perfil: parou ({porque})"
    _anotar_o_pedido(pedido, True)
    return f"{MOTIVO_DO_FIXAR}1º fixado do Perfil: " + _comentar_no_fixado(d, marca, link, agora)


def _abrir_comentarios(d):
    """
    O painel de comentários do vídeo aberto pela notificação. Às vezes ele abre sozinho uns
    8 s depois do vídeo; outras, só o vídeo aparece (Motorola, 24/10/2026), e o robô toca no
    balão de comentários da coluna da direita.
    """
    if esperar_na_tela(d, "Comentários", ESPERA_DOS_COMENTARIOS // 2):
        return
    xml = tela(d)
    video = interacoes.video_do_feed(xml)
    if not video:
        raise Parada("o vídeo do comentário não abriu")
    if ps.proibido_no_ponto(xml, *video["balao"]):
        raise Parada(ps.RECUSA)
    d.click(*video["balao"])
    pausa(3)
    if not esperar_na_tela(d, "Comentários", ESPERA_DOS_COMENTARIOS // 2):
        raise Parada("o painel de comentários não abriu")


def _achar_no_painel(d, nome, comentario):
    """
    (tela, comentários do painel, posição do comentário da pessoa ou None), rolando o painel.
    Respostas escondidas ("Ver # respostas") embaixo dele são abertas uma vez, para o robô ver
    se o Rafael já respondeu.
    """
    abertas = False
    xml, painel, i = "", [], None
    for vez in range(ROLADAS_NO_PAINEL + 1):
        xml = tela(d)
        painel = interacoes.comentarios_do_painel(xml)
        i = interacoes.alvo_no_painel(painel, nome, comentario)
        if i is not None:
            escondidas = painel[i]["ver_respostas"] or next(
                (c["ver_respostas"] for c in interacoes.respostas_embaixo(painel, i) if c["ver_respostas"]), None)
            if escondidas and not abertas:
                d.click(*escondidas)
                pausa(3)
                abertas = True
                xml = tela(d)
                painel = interacoes.comentarios_do_painel(xml)
                i = interacoes.alvo_no_painel(painel, nome, comentario)
            return xml, painel, i
        if vez < ROLADAS_NO_PAINEL:
            ps.rolar(d)
            pausa(2)
    return xml, painel, None


def _fechar_teclado(d):
    """Fecha o teclado, se ele está na tela: o voltar sem teclado fecharia o painel."""
    if interacoes.teclado_aberto(tela(d)):
        d.press("back")
        pausa(2)


# Depois do toque no enviar, o texto fica no campo, com três pontinhos no lugar do enviar, até a Shopee aceitar o
# comentário; aceito, a caixa de escrever fecha sozinha e ele entra na lista. Em 22/11/2026, à 01:24 (Motorola), o
# envio passou de 12 s, e o voltar e a rolagem do robô, 4 s depois do toque, fecharam a caixa com ele no meio: o
# comentário não saiu. O robô espera o texto sair do campo, olhando a tela de PASSO_DA_ESPERA_DO_ENVIO em
# PASSO_DA_ESPERA_DO_ENVIO s, até ESPERA_DO_ENVIO s depois do toque; o que não termina fica no registro.
PRIMEIRA_OLHADA_DO_ENVIO = 4
PASSO_DA_ESPERA_DO_ENVIO = 3
ESPERA_DO_ENVIO = 30
PROCESSO_DO_ENVIO = "enviar comentário"


def _esperar_o_envio(d, texto):
    """
    Espera o texto enviado sair do campo de escrever (a caixa fecha ou o campo se esvazia): True quando ele
    saiu; False quando continua no campo ESPERA_DO_ENVIO s depois do toque no enviar (o envio não terminou).
    """
    esperado = PRIMEIRA_OLHADA_DO_ENVIO
    pausa(esperado)
    while True:
        campo = interacoes.campo_de_escrever(tela(d))
        if not campo or not interacoes.parecidos(campo["texto"], texto):
            return True
        if esperado >= ESPERA_DO_ENVIO:
            registro_processos.registrar(REGISTRO, PROCESSO_DO_ENVIO, "envio sem terminar",
                                         f"o texto ficou no campo {ESPERA_DO_ENVIO} s depois do enviar", ok=False)
            return False
        pausa(PASSO_DA_ESPERA_DO_ENVIO)
        esperado += PASSO_DA_ESPERA_DO_ENVIO


# Logo depois de o campo abrir, o texto escrito às vezes não fica inteiro (Motorola, 22/11/2026, 16:39: no campo de
# comentar do feed ficou só a 1ª letra, com o teclado aberto). O robô escreve de novo uma vez antes de desistir; o
# registro diz quando só a 2ª deu certo, e o motivo da parada, quantas letras ficaram no campo. A escrita e a
# conferência vão só no EditText em foco (ps.editavel_em_foco): em 25/11/2026, às 04:22 e às 08:03, com o teclado já
# aberto, o nó em foco achado era o da janela do teclado, e o comentário parou com "gg" no campo.
ESCRITAS_NO_CAMPO = 2


ESCRITO_NA_2A_VEZ = "texto escrito na 2ª vez"


def _escrever_e_conferir(d, texto):
    """
    Escreve no campo em foco e confere que ele mostra exatamente o texto; sem isso, escreve de novo, até
    ESCRITAS_NO_CAMPO vezes. Devolve (ficou, letras, na_1a): se o texto ficou, quantas letras o campo mostra e,
    quando só a 2ª escrita deu certo, o detalhe para o registro (as letras que a 1ª deixou); senão, "".
    """
    primeira = None
    for _ in range(ESCRITAS_NO_CAMPO):
        ps.escrever(d, texto)
        pausa(2)
        campo = ps.editavel_em_foco(d)
        escrito = (campo.get_text() if campo.exists else "") or ""
        if ps._normal(escrito) == ps._normal(texto):
            return True, len(escrito), "" if primeira is None else f"{primeira} de {len(texto)} letras na 1ª"
        if primeira is None:
            primeira = len(escrito)
    return False, len(escrito), ""


def _escrever_e_enviar(d, texto):
    """
    Escreve no campo em foco, confere o que ficou (_escrever_e_conferir), toca no enviar ao
    lado e espera o envio terminar (_esperar_o_envio). Para antes de enviar se o campo não
    mostra exatamente o texto. Devolve se o envio terminou.
    """
    ficou, letras, na_1a = _escrever_e_conferir(d, texto)
    if not ficou:
        raise Parada(f"o texto não ficou no campo de escrever ({letras} de {len(texto)} letras)")
    if na_1a:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_ENVIO, ESCRITO_NA_2A_VEZ, na_1a, ok=None)
    xml = tela(d)
    campo_na_tela = interacoes.campo_de_escrever(xml)
    enviar = interacoes.botao_de_enviar(xml, campo_na_tela) if campo_na_tela else None
    if not enviar:
        raise Parada("não achei o botão de enviar ao lado do campo")
    if ps.proibido_no_ponto(xml, *enviar):
        raise Parada(ps.RECUSA)
    d.click(*enviar)
    terminou = _esperar_o_envio(d, texto)
    _fechar_teclado(d)
    return terminou


def _o_video_da_legenda(legenda):
    """(o rascunho que o robô postou, os textos do vídeo que o assistente mandou) com esta legenda: None e {} sem eles."""
    def e_o_titulo(titulo):
        return bool(titulo and legenda) and interacoes.parecidos(titulo, legenda)
    post = next((r for r in reversed(listar("postado")) if e_o_titulo(r["titulo"])), None)
    return post, ({} if post else assistente.mandado_com_o_titulo(e_o_titulo))


def _anotar_o_dito_falso(legenda, agora=None):
    """
    O produto do vídeo que um comprador disse que é falsificado não vai em vídeo novo (ditos_falsos). Devolve NAO_VOLTA_MAIS, JA_SABIDO
    (o que já estava fora: o Rafael já foi avisado) ou POSTADO_A_MAO, o que o banco não sabe qual é: o do vídeo postado à mão, sem o
    assistente, só ele conhece. Nada aqui segura a resposta.
    """
    try:
        post, mandado = _o_video_da_legenda(legenda)
        itens = {str(item) for item in (_itens_do_post(post) if post else [mandado.get("item")]) if item}
        novos = itens - set(replicas.fora())
        replicas.tirar(sorted(novos), agora_br(agora))
        return NAO_VOLTA_MAIS if novos else JA_SABIDO if itens else POSTADO_A_MAO
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O produto dito falso não foi anotado: {type(e).__name__}")
        return POSTADO_A_MAO


# O que o banco sabe do produto que um comprador disse que é falsificado (o detalhe do registro).
NAO_VOLTA_MAIS, JA_SABIDO, POSTADO_A_MAO = "não volta mais", "já estava fora", "postado à mão"


def _alerta_de_falso(nome, comentario):
    """O que o aviso do comentário sem resposta diz a mais quando a pessoa reclama que o produto é falsificado; "" nos outros."""
    return f"\n\n🚨 A pessoa diz que o produto é falsificado:\n{nome}: {comentario}" if interacoes.diz_que_e_falso(comentario) else ""


def _aviso_da_resposta(nome, comentario, produto, resposta, legenda, agora=None):
    """
    O aviso, no privado, do comentário respondido. No de quem diz que o produto é falsificado, o alerta vai na frente: a Shopee pune o
    vídeo do produto falso, e o robô não mexe no que está no ar (P474). O alerta vem uma vez por produto.
    """
    conversa = f"{nome}: {comentario}\nResposta: {resposta}"
    falso = _anotar_o_dito_falso(legenda, agora) if interacoes.diz_que_e_falso(comentario) else ""
    if falso:
        registro_processos.registrar(REGISTRO, "responder comentário", "produto dito falsificado", falso, ok=None)
    if falso in ("", JA_SABIDO):
        return f"💬 Robô da Shopee Vídeo: respondi um comentário no seu vídeo de {produto or 'um produto'}:\n\n{conversa}"
    return (f"🚨 Uma pessoa comentou que o produto do seu vídeo de {produto or 'um produto'} é falsificado:\n\n{conversa}\n\n"
            "O vídeo fica no ar, como está. Se quiser apagar, abra pelo link: a Shopee pode dar pontos de punição por produto falsificado."
            + (" Vídeo novo dele o robô já não faz." if falso == NAO_VOLTA_MAIS else ""))


def _com_o_nome_do_anuncio(produto, legenda):
    """
    O nome do cartão do vídeo com o nome inteiro do anúncio ao lado, quando o banco sabe qual é (o post do robô ou o vídeo que o
    assistente mandou, achados pela legenda). O do cartão é curto, e é no do anúncio que estão a voltagem, a medida, a cor e as peças
    que as pessoas perguntam. Decisão do Claude (26/12/2026, P449 1): DECISOES.md, Shopee Vídeo.
    """
    try:
        post, mandado = _o_video_da_legenda(legenda)
        nomes = anuncios_do(post) if post else [p.get("nome") for p in mandado.get("produtos") or []]
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Nome do anúncio do vídeo comentado: {type(e).__name__}")
        return produto
    anuncio = next((nome for nome in nomes if nome), "")
    if len(anuncio) <= len(produto):
        return produto
    return f"{produto} (o nome inteiro no anúncio: {anuncio})" if produto else anuncio


def ensaiar_a_resposta(d, agora=None):
    """
    O caminho da resposta a um comentário a pedido do Claude, pelo explorar, sem escrever nem enviar nada, para ver antes da volta
    do robô se o app mudou alguma tela: as Notificações até a última leitura dele, o vídeo do comentário mais velho que chegou
    depois, e ele achado no painel, que vai num caso. (True, o que achou) ou (False, o porquê), só com números e textos fixos.
    """
    estado = ler_estado()
    desde = estado.get("respostas_desde") or estado.get("respostas_em") or _momento(agora_br(agora) - PAUSA_DAS_RESPOSTAS)
    try:
        lidas = _ler_notificacoes(d, estado.get("respostas_topo") or "sem topo", None, agora, desde)
        comentarios = [linha for linha in lidas if interacoes.comentario_da_notificacao(linha["texto"])
                       and not _antes_de(linha["hora"], desde, agora)]
        achado = f"{len(lidas)} linha(s) lida(s), {len(comentarios)} comentário(s) desde a última leitura"
        if not comentarios:
            return True, achado
        linha = comentarios[-1]
        nome, comentario = interacoes.comentario_da_notificacao(linha["texto"])
        quando = interacoes.momento_da_hora(linha["hora"], agora)
        _abrir_notificacao(d, linha["texto"], ROLADAS_NA_VOLTA, _momento(quando) if quando else "", agora)
        _abrir_comentarios(d)
        _xml, painel, i = _achar_no_painel(d, nome, comentario)
        casos_robo.guardar(d, "respostas", "para olhar", "o painel do comentário mais velho, no ensaio da resposta", passo="ensaio")
        if i is None:
            return True, f"{achado}; o mais velho não está mais no vídeo ({len(painel)} comentário(s) no painel)"
        return bool(painel[i]["responder"]), (
            f"{achado}; o mais velho achado no painel, com {interacoes.do_criador_embaixo(painel, i)} resposta(s) do perfil e o "
            f"Responder {'à vista' if painel[i]['responder'] else 'fora da vista'} (nada escrito nem enviado)")
    except Parada as e:
        casos_robo.guardar(d, "respostas", "parou", e.motivo, passo="ensaio", agora=agora)
        return False, f"mudou: {e.motivo}"
    finally:
        _sair_sem_salvar(d)


def _responder_um(d, texto, agora=None, roladas=ROLADAS_NAS_RESPOSTAS, quando=""):
    """
    Responde um comentário: abre o vídeo pela notificação, acha o comentário da pessoa no
    painel, confere que ninguém do perfil respondeu ainda, pede a resposta à IA, toca em
    Responder daquele comentário, escreve, envia e confere que a resposta ficou embaixo
    dele. Devolve o resultado ("respondido", "já respondido", "pulado", "lugar errado",
    "falhou" ou "desistiu").
    """
    marca = interacoes.marca(texto)
    nome, comentario = interacoes.comentario_da_notificacao(texto)
    produto = ""
    try:
        _abrir_notificacao(d, texto, roladas, quando, agora)
        _abrir_comentarios(d)
        xml, painel, i = _achar_no_painel(d, nome, comentario)
        if i is None:
            raise Parada("o comentário não está mais no vídeo")
        produto = interacoes.produto_do_painel(xml)
        respostas = interacoes.do_criador_embaixo(painel, i)
        if respostas:
            _guardar_o_perfil(painel, i)
            interacoes.guardar(marca, "comentario", "já respondido", agora)
            registro_processos.registrar(REGISTRO, "responder comentário", "já respondido",
                                         f"{respostas} resposta(s) do perfil", ok=None if respostas == 1 else False,
                                         origem=marca)
            return "já respondido"
        legenda = next((c["texto"] or c["nome"] for c in painel if c["criador"] and not c["resposta"]), "")
        anteriores = ler_estado().get("respostas_textos") or []
        resposta = asyncio.run(interacoes.gerar_resposta(comentario, _com_o_nome_do_anuncio(produto, legenda), legenda, anteriores))
        if resposta is None:
            raise Parada("a IA não escreveu a resposta")
        if not resposta:
            interacoes.guardar(marca, "comentario", "pulado", agora)
            registro_processos.registrar(REGISTRO, "responder comentário", "pulado pela IA",
                                         "ofensivo, golpe ou propaganda", ok=None, origem=marca)
            registrar_tentativa("responder", "pulado", "a IA achou o comentário ofensivo, golpe ou propaganda",
                                produto, agora)
            avisar(f"💬 Robô da Shopee Vídeo: não respondi um comentário no vídeo de {produto or 'um produto'}: "
                   "a IA achou ofensivo, golpe ou propaganda. Se quiser, responda à mão." + _alerta_de_falso(nome, comentario))
            return "pulado"
        if not painel[i]["responder"]:
            raise Parada("não achei o Responder do comentário")
        d.click(*painel[i]["responder"])
        pausa(3)
        campo = interacoes.campo_de_escrever(tela(d))
        if not campo or not ps._normal(campo["texto"]).startswith("respond"):
            raise Parada("o Responder não abriu o campo da resposta")
        _escrever_e_enviar(d, resposta)
        lugar, painel, i, visto = _conferir_resposta(d, nome, comentario, resposta,
                                                        lambda: _abrir_notificacao(d, texto, roladas, quando, agora))
        if lugar == "embaixo":
            _curtir_o_comentario(d, nome, comentario, marca)
            _guardar_o_perfil(painel, i)
            interacoes.guardar(marca, "comentario", "respondido", agora)
            gravar_estado(respostas_textos=(anteriores + [resposta])[-10:])
            registro_processos.registrar(REGISTRO, "responder comentário", "respondido", visto, ok=True,
                                         origem=marca)
            registrar_tentativa("responder", "respondido", produto=produto, agora=agora)
            avisar_com_o_link(d, "resposta", _aviso_da_resposta(nome, comentario, produto, resposta, legenda, agora), agora)
            return "respondido"
        if lugar == "outro lugar":
            # Erro grave (P12): a resposta foi parar embaixo de outro comentário ou solta.
            motivo = "a resposta não ficou embaixo do comentário certo"
            interacoes.guardar(marca, "comentario", "lugar errado", agora)
            registro_processos.registrar(REGISTRO, "responder comentário", "resposta no lugar errado", visto,
                                         ok=False, origem=marca)
            registrar_tentativa("responder", "parou", motivo, produto, agora)
            _guardar_caso(d, "responder", "lugar errado", f"{motivo} ({visto})", agora=agora)
            avisar_com_o_link(d, "resposta", f"⚠️ Robô da Shopee Vídeo: a resposta a um comentário no vídeo de "
                                             f"{produto or 'um produto'} não ficou embaixo do comentário certo. "
                                             f"Confira no app e apague à mão se precisar: \"{resposta}\". Não vou "
                                             "responder esse comentário de novo.", agora)
            return "lugar errado"
        raise Parada(f"a resposta não apareceu embaixo do comentário; {visto}")
    except Parada as e:
        # Na próxima vez, o robô confere de novo se o perfil já respondeu antes de responder:
        # uma resposta que saiu sem aparecer na tela não vira duas.
        tentativas = interacoes.guardar_falha(marca, "comentario", agora)
        registro_processos.registrar(REGISTRO, "responder comentário", "parou", e.motivo, ok=False, origem=marca)
        registrar_tentativa("responder", "parou", e.motivo, produto, agora)
        _guardar_caso(d, "responder", "parou", e.motivo, agora=agora)
        if tentativas < interacoes.TENTATIVAS_DO_COMENTARIO:
            return "falhou"
        interacoes.guardar(marca, "comentario", "desistiu", agora)
        registro_processos.registrar(REGISTRO, "responder comentário", "sem resposta",
                                     f"{tentativas} tentativa(s)", ok=False, origem=marca)
        avisar(f"⚠️ Robô da Shopee Vídeo: tentei {tentativas} vezes e não consegui responder o comentário de "
               f"{nome} no vídeo de {produto or 'um produto'} ({e.motivo}). Ele fica para você responder à mão."
               + _alerta_de_falso(nome, comentario))
        return "desistiu"
    finally:
        _sair_sem_salvar(d)


def _curtir_o_comentario(d, nome, comentario, marca):
    """
    Curte o comentário da pessoa que o robô acabou de responder, pelo coração da linha dele,
    e confere pelo "Curtido pelo criador" que aparece embaixo. Pedido do Rafael (30/10):
    DECISOES.md, Shopee Vídeo. A curtida que não sai fica só no registro: a resposta já foi.
    """
    try:
        xml = tela(d)
        painel = interacoes.comentarios_do_painel(xml)
        i = interacoes.alvo_no_painel(painel, nome, comentario)
        if i is not None and painel[i]["curtido"]:
            resultado = "já curtido"
        elif i is None or not painel[i]["curtir"]:
            resultado = "sem o coração na tela"
        elif ps.proibido_no_ponto(xml, *painel[i]["curtir"]):
            resultado = "recusado"
        else:
            d.click(*painel[i]["curtir"])
            pausa(2)
            depois = interacoes.comentarios_do_painel(tela(d))
            j = interacoes.alvo_no_painel(depois, nome, comentario)
            resultado = "curtido" if j is not None and depois[j]["curtido"] else "não confirmado"
    except Exception as e:
        resultado = f"erro ({type(e).__name__})"
    registro_processos.registrar(REGISTRO, "curtir comentário", resultado,
                                 ok=True if resultado in ("curtido", "já curtido") else False, origem=marca)
    return resultado


def _conferir_resposta(d, nome, comentario, resposta, reabrir):
    """
    Onde a resposta enviada ficou (interacoes.onde_ficou) e o que foi visto, em rótulos
    fixos para o registro (interacoes.como_ficou): (lugar, painel, i, visto). Primeiro no
    painel como ficou depois de enviar; sem confirmar ali, de novo com o vídeo reaberto
    pela notificação (reabrir). Logo depois de enviar, o painel nem sempre mostra a resposta no lugar
    em que ela ficou (Motorola, 30/10/2026); reaberto, ele vem recarregado da Shopee.
    """
    pausa(3)
    painel = interacoes.comentarios_do_painel(tela(d))
    i = interacoes.alvo_no_painel(painel, nome, comentario)
    if interacoes.onde_ficou(painel, i, resposta) == "embaixo":
        return "embaixo", painel, i, "conferida na hora"
    na_hora = interacoes.como_ficou(painel, i, resposta)
    _sair_sem_salvar(d)
    reabrir()
    _abrir_comentarios(d)
    _, painel, i = _achar_no_painel(d, nome, comentario)
    lugar = interacoes.onde_ficou(painel, i, resposta)
    if lugar == "embaixo":
        return lugar, painel, i, f"conferida ao reabrir (na hora: {na_hora})"
    return lugar, painel, i, f"na hora: {na_hora}; ao reabrir: {interacoes.como_ficou(painel, i, resposta)}"


def _guardar_o_perfil(painel, i):
    """A marca do nome do perfil do Rafael (o da resposta com o selo Criador), para o feed pular os vídeos dele."""
    dono = next((c["nome"] for c in interacoes.respostas_embaixo(painel, i) if c["criador"] and c["nome"]), "")
    if dono:
        gravar_estado(conta_marca=interacoes.marca(dono))


def _da_conta(nome):
    """O nome é o do perfil do Rafael? O visto nas respostas (conta_marca) e os que a troca do perfil pôs e tirou (contas_marcas)."""
    estado = ler_estado()
    return bool(nome) and interacoes.marca(nome) in {estado.get("conta_marca"), *(estado.get("contas_marcas") or [])}


def _proprio(video):
    """O vídeo do feed é do próprio Rafael? Pelo nome do perfil (_da_conta) ou pelo título postado."""
    if _da_conta(video["autor"]):
        return True
    return any(interacoes.parecidos(r["titulo"] or "", video["legenda"]) for r in listar("postado") if r["titulo"])


def _curtir_no_feed(d, video):
    """Curte o vídeo pelo coração da coluna da direita e confere que ficou curtido."""
    if interacoes.coracao_curtido(video["coracao_desc"]):
        return
    xml = tela(d)
    if ps.proibido_no_ponto(xml, *video["coracao"]):
        raise Parada(ps.RECUSA)
    d.click(*video["coracao"])
    pausa(2)
    depois = interacoes.video_do_feed(tela(d))
    curtido = interacoes.coracao_curtido(depois["coracao_desc"]) if depois else None
    if not depois or curtido is False or (curtido is None and depois["coracao_desc"] == video["coracao_desc"]):
        registro_processos.registrar(REGISTRO, "feed: curtir", "não curtiu", ok=False)
        raise Parada("o toque no coração do vídeo do feed não curtiu")
    registro_processos.registrar(REGISTRO, "feed: curtir", "curtido", ok=True)


def painel_de_comentarios(d, segundos=12):
    """
    A tela com o painel de comentários aberto, relendo por até `segundos`, ou None. Vale o
    título ("N Comentários", "0 Comentário"), o campo de comentar ou o de escrever: no vídeo
    sem nenhum comentário, o painel abre com "0 Comentário" e já escrevendo (Motorola, 25/10/2026).
    """
    voltas = max(1, segundos // 3)
    for volta in range(voltas + 1):
        xml = tela(d)
        if interacoes.campo_de_comentar(xml) or interacoes.campo_de_escrever(xml) or tem(xml, "Comentário"):
            return xml
        if volta < voltas:
            pausa(3)
    return None


def _comentar_no_feed(d, video, texto):
    """
    Abre os comentários pelo balão, escreve e envia. Devolve (apareceu, terminou): se o
    comentário apareceu na lista e se o envio terminou (_esperar_o_envio); antes de enviar,
    o que não dá certo para (Parada).
    """
    xml = tela(d)
    if ps.proibido_no_ponto(xml, *video["balao"]):
        raise Parada(ps.RECUSA)
    d.click(*video["balao"])
    pausa(3)
    xml = painel_de_comentarios(d)
    if not xml:
        raise Parada("o painel de comentários do vídeo do feed não abriu")
    # No vídeo sem nenhum comentário, o painel já abre com o campo de escrever em foco e o
    # teclado ("Adicionar um comentário...", Motorola, 25/10/2026): escreve direto.
    if not interacoes.campo_de_escrever(xml):
        campo = interacoes.campo_de_comentar(xml)
        if not campo:
            raise Parada("não achei o campo de comentar no vídeo do feed")
        d.click(*campo)
        pausa(2)
        if not interacoes.campo_de_escrever(tela(d)):
            raise Parada("o campo de comentar não abriu")
    terminou = _escrever_e_enviar(d, texto)
    for vez in range(2):
        if any(interacoes.parecidos(c["texto"], texto) for c in interacoes.comentarios_do_painel(tela(d))):
            return True, terminou
        if not vez:
            ps.rolar(d, para_cima=True)
            pausa(2)
    return False, terminou


def interagir_no_feed(d, agora=None):
    """
    Live e Vídeo → Para você: passa as lives, olha uns vídeos e, num vídeo de outro criador
    em que ainda não esteve, curte e, quando a IA tem algo específico a dizer, comenta (texto
    da IA, diferente dos anteriores; sem nada a dizer, só a curtida, P151 1). Um vídeo por
    rodada; os do dia se espalham pelo Horário do Robô (feed_pendente, P152). Pedido do Rafael (P10).
    """
    ir_ao_inicio(d)
    tocar(d, ABA_DO_FEED, 8)
    tocar(d, ABA_PARA_VOCE, 6)
    # Comenta o 1º, o 2º ou o 3º vídeo que der: não sempre o primeiro que aparece.
    pular = random.randint(0, 2)
    anteriores = ler_estado().get("feed_textos") or []
    try:
        for olhada in range(VIDEOS_OLHADOS_NO_FEED):
            # Cada tela olhada fica no registro com o que o robô viu nela (um texto fixo):
            # o checkup mostra onde ele se perde quando nenhum vídeo serve. O vídeo que
            # serviria leva a faixa dos comentários dele.
            video, motivo = interacoes.ler_o_feed(tela(d))
            marca = interacoes.marca(video["autor"], video["legenda"]) if video else None
            faixa = ""
            if not video:
                visto = "live pulada" if motivo == "live" else f"pulada: {motivo}"
            elif interacoes.resultado_de(marca, "video_feed"):
                visto = "já comentado antes"
            elif _proprio(video):
                visto = "vídeo do próprio perfil"
            elif _muitos_comentarios(video, olhada):
                visto = "muitos comentários"
            else:
                faixa = faixa_dos_comentarios(video)
                pausa(random.uniform(6, 14))  # assiste um pouco antes
                if not pular:
                    registro_processos.registrar(REGISTRO, "feed: vídeo olhado", "escolhido", faixa, ok=None)
                    return _interagir_com(d, video, marca, anteriores, agora)
                pular -= 1
                visto = "deixado passar"
            registro_processos.registrar(REGISTRO, "feed: vídeo olhado", visto, faixa, ok=None)
            pausa(random.uniform(2, 6))
            ps.rolar(d)
            pausa(4)
        registro_processos.registrar(REGISTRO, "feed: comentar", "nenhum vídeo para comentar", ok=None)
        return "feed: nenhum vídeo para comentar"
    except Parada as e:
        # O caso guarda a tela de agora (o painel que não abriu, por exemplo), antes de sair.
        _guardar_caso(d, "feed", "parou", e.motivo, agora=agora)
        e.caso_guardado = True
        raise
    finally:
        _sair_sem_salvar(d)


def faixa_dos_comentarios(video):
    """
    Quantos comentários tem o vídeo do feed, em faixa, para o registro: mostra se o robô
    lê o número embaixo do balão, de que depende a preferência pelos de poucos (P70).
    """
    numero = video.get("comentarios")
    if numero is None:
        return "sem o número de comentários"
    return (f"até {interacoes.POUCOS_COMENTARIOS} comentários" if numero <= interacoes.POUCOS_COMENTARIOS
            else f"mais de {interacoes.POUCOS_COMENTARIOS} comentários")


def _muitos_comentarios(video, olhada):
    """
    O vídeo tem mais de POUCOS_COMENTARIOS (o comentário do robô sumiria no meio)? Só na 1ª
    metade das telas: sem nenhum com poucos, depois vale qualquer um, para os do dia
    saírem. Escolha do Rafael (P70): DECISOES.md, Shopee Vídeo.
    """
    return ((video.get("comentarios") or 0) > interacoes.POUCOS_COMENTARIOS
            and olhada < VIDEOS_OLHADOS_NO_FEED // 2)


# A tela do vídeo vai à IA com metade do tamanho: basta para ver o produto e gasta menos.
TAMANHO_DA_TELA_PARA_A_IA = (540, 1200)


def _tela_do_video(d):
    """A tela do vídeo do feed em JPEG, para a IA comentar o que aparece nele (P70); None se o print falhar."""
    try:
        imagem, saida = d.screenshot().convert("RGB"), io.BytesIO()
        imagem.thumbnail(TAMANHO_DA_TELA_PARA_A_IA)
        imagem.save(saida, format="JPEG", quality=80)
        return saida.getvalue()
    except Exception:
        return None


MOTIVO_DO_FEED_SEM_O_COMENTARIO = "o comentário não apareceu no vídeo do feed"
MOTIVO_DO_FEED_SEM_O_ENVIO = "o envio do comentário no vídeo do feed não terminou"


def _interagir_com(d, video, marca, anteriores, agora=None):
    texto = asyncio.run(interacoes.gerar_comentario(video["legenda"], anteriores, _tela_do_video(d)))
    if texto is None:
        raise Parada("a IA não escreveu o comentário do feed")
    if not texto:
        interacoes.guardar(marca, "video_feed", "pulado", agora)
        registro_processos.registrar(REGISTRO, "feed: comentar", "pulado pela IA", ok=None, origem=marca)
        return "feed: a IA pulou o vídeo"
    if texto == interacoes.CURTIR and curtidas_sem_comentario_acabaram(agora):
        # Pela faixa do painel, a curtida sem comentário não conta nos do dia, e o robô procura outro vídeo para o
        # comentário: elas ficam no máximo no número do dia, e a de depois disso não sai (P266).
        interacoes.guardar(marca, "video_feed", "pulado", agora)
        registro_processos.registrar(REGISTRO, "feed: comentar", "pulado sem curtir", MOTIVO_DAS_CURTIDAS_DO_DIA,
                                     ok=None, origem=marca)
        return "feed: vídeo sem nada para comentar, deixado sem curtir"
    _curtir_no_feed(d, video)
    if texto == interacoes.CURTIR:
        # Sem nada específico para dizer, fica só a curtida, e o vídeo não volta. Sem a faixa do painel, ele conta
        # nos do dia (P151 1); com ela, não, e a rodada seguinte procura outro para o comentário (P266).
        # Escolhas do Rafael: DECISOES.md, Shopee Vídeo.
        _feito_no_feed(marca, interacoes.SO_CURTIDO, agora)
        registro_processos.registrar(REGISTRO, "feed: comentar", interacoes.SO_CURTIDO,
                                     "a IA não viu nada específico para comentar", ok=True, origem=marca)
        registrar_tentativa("feed", "curtido", agora=agora)
        return "feed: 1 vídeo curtido, sem comentário"
    try:
        apareceu, terminou = _comentar_no_feed(d, video, texto)
    except Parada as e:
        # A curtida já saiu: o vídeo fica como só curtido (sem a faixa do painel, conta nos do dia, para nunca
        # passarem de VIDEOS_NO_FEED_POR_DIA curtidas por dia). A parada segue para o caso e o checkup.
        _feito_no_feed(marca, interacoes.SO_CURTIDO, agora)
        registro_processos.registrar(REGISTRO, "feed: comentar", interacoes.SO_CURTIDO,
                                     f"o comentário parou: {e.motivo}", ok=False, origem=marca)
        raise
    gravar_estado(feed_textos=(anteriores + [texto])[-10:])
    if not apareceu:
        # Enviado sem aparecer: pode ter saído, então o vídeo não volta e conta no dia. O caso
        # guarda o painel logo depois do envio e os toques até ele: às 23:38 de 08/11, sem o
        # caso, não deu para ver por que o comentário não apareceu. O envio que não terminou
        # (o texto ainda no campo) tem o motivo dele.
        motivo = MOTIVO_DO_FEED_SEM_O_COMENTARIO if terminou else MOTIVO_DO_FEED_SEM_O_ENVIO
        _feito_no_feed(marca, "não confirmado", agora)
        registro_processos.registrar(REGISTRO, "feed: comentar", "não confirmado",
                                     "enviado sem aparecer na lista" if terminou else "o envio não terminou",
                                     ok=False, origem=marca)
        registrar_tentativa("feed", "parou", motivo, agora=agora)
        _guardar_caso(d, "feed", "parou", motivo, agora=agora)
        _avisar_o_comentario_do_feed(d, video, texto, "não confirmado", agora)
        return "feed: comentário enviado sem aparecer na lista"
    _feito_no_feed(marca, "comentado", agora)
    registro_processos.registrar(REGISTRO, "feed: comentar", "comentado", ok=True, origem=marca)
    registrar_tentativa("feed", "comentado", agora=agora)
    _avisar_o_comentario_do_feed(d, video, texto, "comentado", agora)
    return "feed: 1 vídeo curtido e comentado"


def _avisar_o_comentario_do_feed(d, video, texto, resultado, agora=None):
    """O comentário no vídeo de outro criador no privado do Rafael, com o link do vídeo (pedido de 19/11/2026)."""
    onde = f"no vídeo de {video['autor']} (outro criador), no feed Para você,"
    avisar_com_o_link(d, "feed", _aviso_do_comentario(resultado, texto, ("curtido", ""), onde), agora)


def _feito_no_feed(marca, estado, agora=None):
    """
    O vídeo do feed feito: a marca, para não voltar, e, quando ele conta nos do dia (interacoes.que_contam_no_feed),
    o feed_em, de onde se conta o espaço até o próximo. O que falha antes da curtida não passa por aqui, e a rodada
    seguinte tenta de novo (P152); pela faixa do painel, o só curtido também não mexe no feed_em (P266).
    """
    interacoes.guardar(marca, "video_feed", estado, agora)
    if estado in interacoes.que_contam_no_feed(ler_config()):
        gravar_estado(feed_em=_momento(agora))


MOTIVO_DAS_CURTIDAS_DO_DIA = "as curtidas sem comentário de hoje já chegaram ao número do dia"


def curtidas_sem_comentario_acabaram(agora=None):
    """
    Pela faixa do painel (P266), as curtidas sem comentário de hoje já chegaram ao número de comentários do dia
    (P267 1)? Sem a faixa, nunca: o só curtido conta nos do dia, como antes (P151 1).
    """
    config = ler_config()
    if not interacoes.feed_pela_faixa(config):
        return False
    return interacoes.so_curtidos_hoje(agora) >= comentarios_do_dia(interacoes.FEED, agora, config)


# --- As lives (P266) ---

# A faixa de comentários por dia nas lives de outros criadores (Robô Automático 🤖 → Comentários 💬): cada dia sorteia
# um número na faixa, e o robô comenta nesse tanto de lives, uma por rodada, espalhadas pelo Horário do Robô como o
# feed (P152); o que falha tenta de novo na rodada seguinte. Sem a faixa no painel, as lives continuam puladas. Na
# live, o robô só toca, pelo id, no Diga alguma coisa, no enviar e no compartilhar, e no Copiar link: nunca nos de
# comprar nem nos de presente. Escolha do Rafael (21/11/2026, P266): DECISOES.md, Shopee Vídeo.
PROCESSO_DA_LIVE = "live: comentar"
PROCESSO_DA_LIVE_OLHADA = "live: olhada"
# Quantas lives o robô passa numa rodada, no máximo, procurando uma para comentar.
LIVES_OLHADAS = 4
# A live leva uns segundos para mostrar quem apresenta e as mensagens (Motorola, 21/11/2026).
ESPERA_DA_LIVE = 10
MOTIVO_DA_LIVE_SEM_A_MENSAGEM = "a mensagem não apareceu na live"


def lives_que_faltam(agora=None):
    """Quantas lives ainda ganham a mensagem hoje (P266): as do dia menos as comentadas."""
    return max(0, comentarios_do_dia(interacoes.LIVES, agora) - interacoes.lives_hoje(agora))


def live_pendente(agora=None):
    """
    Falta alguma live hoje (lives_que_faltam), e a última comentada foi há o espaço do dia ou mais (o Horário do
    Robô dividido pelas do dia, como o feed, P152)? O que falha não mexe no live_em: a rodada seguinte tenta de novo.
    """
    if not lives_que_faltam(agora):
        return False
    config = ler_config()
    inicio, fim = janela_do_robo(config)
    espaco = espaco_entre_comentarios(fim - inicio, comentarios_do_dia(interacoes.LIVES, agora, config))
    return (ler_estado().get("live_em") or "") <= _momento(agora_br(agora) - espaco)


def _live_propria(live):
    """A live é do próprio Rafael? Pelo nome do perfil (_da_conta)."""
    return _da_conta(live["anfitriao"])


def comentar_numa_live(d, agora=None):
    """
    Live e Vídeo → Lives: na live de outro criador ainda sem a mensagem do robô hoje, a IA escreve uma mensagem sobre
    o que aparece na tela, e o robô a manda pelo Diga alguma coisa e confere que ela apareceu entre as mensagens.
    Sem nada específico para dizer (a IA pula), passa para a live seguinte, até LIVES_OLHADAS. Uma live por rodada
    (live_pendente). Cada live olhada fica no registro com o que o robô viu nela (um texto fixo).
    """
    ir_ao_inicio(d)
    tocar(d, ABA_DO_FEED, 8)
    tocar(d, interacoes.ABA_DAS_LIVES, ESPERA_DA_LIVE)
    anteriores = ler_estado().get("live_textos") or []
    vista = None
    try:
        for _ in range(LIVES_OLHADAS):
            live, visto = interacoes.ler_a_live(tela(d))
            if live:
                marca = interacoes.marca_da_live(live["anfitriao"], agora)
                antes = interacoes.resultado_de(marca, interacoes.TIPO_DA_LIVE)
                if marca == vista:
                    # O registro mostra se o arrasto não troca de live (o checkup conta).
                    visto = "a mesma live depois do arrasto"
                elif antes:
                    visto = "já comentada hoje" if antes in interacoes.COMENTARIOS_QUE_CONTAM else "pulada antes hoje"
                elif _live_propria(live):
                    visto = "live do próprio perfil"
                else:
                    imagem = _tela_do_video(d)
                    if not imagem:
                        raise Parada("o print da live para a IA falhou")
                    texto = asyncio.run(interacoes.gerar_mensagem_da_live(imagem, anteriores))
                    if texto is None:
                        raise Parada("a IA não escreveu a mensagem da live")
                    if texto:
                        registro_processos.registrar(REGISTRO, PROCESSO_DA_LIVE_OLHADA, "escolhida", ok=None)
                        return _mandar_na_live(d, live, marca, texto, anteriores, agora)
                    interacoes.guardar(marca, interacoes.TIPO_DA_LIVE, "pulado", agora)
                    visto = "pulada pela IA"
                vista = marca
            registro_processos.registrar(REGISTRO, PROCESSO_DA_LIVE_OLHADA, visto, ok=None)
            ps.proxima_live(d)
            pausa(ESPERA_DA_LIVE)
        registro_processos.registrar(REGISTRO, PROCESSO_DA_LIVE, "nenhuma live para comentar", ok=None)
        return "live: nenhuma live para comentar"
    except Parada as e:
        # O caso guarda a tela de agora (o campo que não abriu, por exemplo), antes de sair.
        _guardar_caso(d, "live", "parou", e.motivo, agora=agora)
        e.caso_guardado = True
        raise
    finally:
        _sair_sem_salvar(d)


def _mandar_na_live(d, live, marca, texto, anteriores, agora=None):
    """
    Toca no Diga alguma coisa, escreve a mensagem no campo, confere o que ficou e toca no enviar; fechado o campo,
    procura a mensagem entre as da live. A que não aparece fica como enviada sem confirmar (pode ter saído; a live
    não ganha outra hoje) e o caso guarda a tela. A mensagem vai ao privado do Rafael com o link da live.
    """
    tocar(d, f"@{interacoes.ID_DO_DIGA_ALGUMA_COISA}", 3)
    if not tem(tela(d), f"@{interacoes.ID_DO_CAMPO_DA_LIVE}"):
        raise Parada("o campo de escrever da live não abriu")
    ficou, letras, na_1a = _escrever_e_conferir(d, texto)
    if not ficou:
        raise Parada(f"o texto não ficou no campo da live ({letras} de {len(texto)} letras)")
    if na_1a:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_LIVE, ESCRITO_NA_2A_VEZ, na_1a, ok=None)
    tocar(d, f"@{interacoes.ID_DO_ENVIAR_DA_LIVE}", 3)
    _fechar_teclado(d)
    if tem(tela(d), f"@{interacoes.ID_DO_CAMPO_DA_LIVE}"):
        # O campo da live que fica aberto sem o teclado fecha com mais um voltar.
        d.press("back")
        pausa(2)
    apareceu = interacoes.mensagem_na_live(tela(d), texto)
    resultado = "comentado" if apareceu else "não confirmado"
    interacoes.guardar(marca, interacoes.TIPO_DA_LIVE, resultado, agora)
    gravar_estado(live_em=_momento(agora), live_textos=(anteriores + [texto])[-10:])
    registro_processos.registrar(REGISTRO, PROCESSO_DA_LIVE, resultado,
                                 "" if apareceu else "enviada sem aparecer nas mensagens", ok=apareceu, origem=marca)
    if apareceu:
        registrar_tentativa("live", "comentado", agora=agora)
    else:
        registrar_tentativa("live", "parou", MOTIVO_DA_LIVE_SEM_A_MENSAGEM, agora=agora)
        _guardar_caso(d, "live", "parou", MOTIVO_DA_LIVE_SEM_A_MENSAGEM, agora=agora)
    onde = f"na live de {live['anfitriao']} (outro criador), em Live e Vídeo → Lives"
    aviso = _aviso_do_comentario(resultado, texto, ("", ""), onde)
    try:
        link, porque = link_do_video_aberto(d, "live", agora, na_live=True)
    except Verificacao:
        avisar(aviso + linha_do_link("", "verificação da Shopee na tela"))
        raise
    avisar(aviso + linha_do_link(link, porque))
    return "live: mensagem enviada" + ("" if apareceu else " sem aparecer nas mensagens")


# --- O comentário no próprio vídeo (P148 2) ---

# Depois de cada post, o robô curte o vídeo, escreve um comentário (texto curto da IA, chamando
# para comprar) e curte o comentário; 1 vez por dia, das 8h às 22h (P161 1), faz o mesmo num
# post antigo dele. O vídeo abre pelo link do post, no mesmo player do feed. Escolha do Rafael
# (P148 2, avisado da regra de Spam e Falso Engajamento): DECISOES.md, Shopee Vídeo.
PROCESSO_DO_PROPRIO = "próprio post: comentar"
PROCESSO_DO_ANTIGO = "post antigo: comentar"
MOTIVO_DO_POST_EM_ANALISE = "o vídeo do post ainda está em análise na Shopee"
MOTIVO_DO_POST_REMOVIDO = "o vídeo do post foi removido"
# Quantos textos do robô, de todos os posts, a IA recebe para não repetir nenhum.
TEXTOS_GUARDADOS_DO_PROPRIO = 20


def _abrir_o_video_do_post(d, link):
    """O vídeo do Rafael pelo link do post, no player do feed (interacoes.video_do_feed). Parada se não abriu."""
    ir_ao_inicio(d)
    ps.abrir_link(d, link)
    pausa(12)
    xml = tela(d)
    video = interacoes.video_do_feed(xml)
    if not video and not ps.video_removido(xml) and not ps.video_em_analise(xml):
        pausa(ESPERA_DO_VER_PRODUTOS)
        xml = tela(d)
        video = interacoes.video_do_feed(xml)
    if ps.video_removido(xml):
        # Marcado, o post sai da escolha do post antigo (interacoes.TIPO_DO_REMOVIDO).
        interacoes.guardar(interacoes.marca_do_post(link), interacoes.TIPO_DO_REMOVIDO, "removido")
        raise Parada(MOTIVO_DO_POST_REMOVIDO)
    if ps.video_em_analise(xml):
        raise Parada(MOTIVO_DO_POST_EM_ANALISE)
    if not video:
        raise Parada("o vídeo do post não abriu no player")
    return video


# Onde o comentário no vídeo do Rafael é feito, no nome do registro: o de depois do post e o do post antigo (P148 2)
# e o do vídeo fixado no Perfil (pedido do Rafael, 21/11/2026). O antigo=True de antes é o post antigo.
ONDE_DO_PROPRIO, ONDE_DO_ANTIGO, ONDE_DO_FIXADO = "próprio post", "post antigo", "vídeo fixado"
ACAO_DO_CASO_DO_COMENTARIO = {ONDE_DO_PROPRIO: "comentar_post", ONDE_DO_ANTIGO: "post_antigo", ONDE_DO_FIXADO: "fixar"}


def _onde_do_comentario(antigo):
    """O lugar do comentário (ONDE_DO_*): antigo=True é o post antigo, False o próprio post; um texto é o lugar."""
    if isinstance(antigo, str):
        return antigo
    return ONDE_DO_ANTIGO if antigo else ONDE_DO_PROPRIO


def _registrar_no_post(antigo, passo, resultado, ok, agora=None):
    """
    O passo do comentário no vídeo do Rafael no registro, com o lugar dele na frente (_onde_do_comentario): o de
    post antigo e o do vídeo fixado são interações; o outro vai com o post.
    """
    onde = _onde_do_comentario(antigo)
    if onde == ONDE_DO_ANTIGO:
        registro_processos.registrar(REGISTRO, f"post antigo: {passo}", resultado, ok=ok, agora=agora)
    elif onde == ONDE_DO_FIXADO:
        registro_processos.registrar(REGISTRO, f"vídeo fixado: {passo}", resultado, ok=ok, agora=agora)
    else:
        registro_processos.registrar(REGISTRO, f"próprio post: {passo}", resultado, ok=ok, agora=agora)


def _curtir_o_video_do_post(d, video, antigo, agora=None):
    """
    Curte o vídeo do Rafael pelo coração do player, só se ele não está curtido: o toque no
    curtido descurtiria, e sem a tela dizer o estado o robô não toca. A curtida que não sai
    fica só no registro, e o comentário segue.
    """
    curtido = interacoes.coracao_curtido(video["coracao_desc"])
    if curtido:
        resultado = "já curtido"
    elif curtido is None:
        resultado = "coração sem o estado na tela"
    elif ps.proibido_no_ponto(tela(d), *video["coracao"]):
        resultado = "recusado"
    else:
        d.click(*video["coracao"])
        pausa(2)
        depois = interacoes.video_do_feed(tela(d))
        resultado = "curtido" if depois and interacoes.coracao_curtido(depois["coracao_desc"]) else "não confirmado"
    _registrar_no_post(antigo, "curtir o vídeo", resultado, resultado in ("curtido", "já curtido"), agora)
    return resultado


def _abrir_os_comentarios_do_post(d, video):
    """O painel de comentários do vídeo do post, pelo balão do player: a tela com ele aberto."""
    if ps.proibido_no_ponto(tela(d), *video["balao"]):
        raise Parada(ps.RECUSA)
    d.click(*video["balao"])
    pausa(3)
    xml = painel_de_comentarios(d)
    if not xml:
        raise Parada("o painel de comentários do vídeo do post não abriu")
    return xml


def _abrir_o_campo_do_post(d, xml):
    """O campo de escrever do painel aberto. No vídeo sem nenhum comentário ele já abre escrevendo."""
    if interacoes.campo_de_escrever(xml):
        return
    campo = interacoes.campo_de_comentar(xml)
    if not campo:
        raise Parada("não achei o campo de comentar no vídeo do post")
    d.click(*campo)
    pausa(2)
    if not interacoes.campo_de_escrever(tela(d)):
        raise Parada("o campo de comentar do vídeo do post não abriu")


def _linha_do_texto(painel, texto):
    """O comentário do painel com o texto que o robô escreveu, ou None."""
    return next((c for c in painel if interacoes.parecidos(c["texto"], texto)), None)


def _apareceu_no_painel(d, texto):
    """O comentário enviado está na lista (relendo e, sem ele, com o painel rolado para o alto)?"""
    for vez in range(2):
        if _linha_do_texto(interacoes.comentarios_do_painel(tela(d)), texto):
            return True
        if not vez:
            ps.rolar(d, para_cima=True)
            pausa(2)
    return False


def _comentario_curtido(linha):
    return bool(linha) and (linha["curtido"] or interacoes.coracao_curtido(linha["coracao_desc"]) is True)


def _curtir_o_comentario_do_post(d, texto, antigo, agora=None, ident=None):
    """
    Curte o comentário que o robô acabou de escrever, pelo coração da linha dele, e confere pelo
    "Curtido pelo criador", pelo coração curtido ou pelo número de curtidas do coração, que sobe (no
    comentário do próprio Rafael, só o número muda). A curtida que não sai não para nada (o
    comentário já foi): fica no registro, e o caso dela guarda a tela de logo depois e os últimos
    toques, para o Claude ver se o toque não pegou ou se a curtida não aparece (casos_robo).
    """
    try:
        xml = tela(d)
        linha = _linha_do_texto(interacoes.comentarios_do_painel(xml), texto)
        if _comentario_curtido(linha):
            resultado = "já curtido"
        elif not linha or not linha["curtir"]:
            resultado = "sem o coração na tela"
        elif ps.proibido_no_ponto(xml, *linha["curtir"]):
            resultado = "recusado"
        else:
            d.click(*linha["curtir"])
            pausa(2)
            depois = _linha_do_texto(interacoes.comentarios_do_painel(tela(d)), texto)
            subiu = bool(depois) and depois["curtidas"] > linha["curtidas"]
            resultado = "curtido" if _comentario_curtido(depois) or subiu else "não confirmado"
    except Exception as e:
        resultado = f"erro ({type(e).__name__})"
    ok = resultado in ("curtido", "já curtido")
    _registrar_no_post(antigo, "curtir o comentário", resultado, ok, agora)
    if not ok:
        _guardar_caso(d, ACAO_DO_CASO_DO_COMENTARIO[_onde_do_comentario(antigo)], "curtida não confirmada",
                      f"a curtida no comentário do próprio post não se confirmou ({resultado})", ident=ident,
                      agora=agora)
    return resultado


def comentar_no_post(d, rascunho, antigo=False, agora=None):
    """
    O comentário do Rafael num post do robô (P148 2): abre o vídeo pelo link do post e comenta nele
    (_comentar_no_aberto), com o produto e o título do rascunho e sem repetir os que o robô já fez
    nesse post. Devolve (resultado, texto, curtidas), como o _comentar_no_aberto.
    """
    video = _abrir_o_video_do_post(d, rascunho["link_post"])
    feitos = rascunho.get("comentarios_proprios") or []
    produto = (rascunho.get("produtos") or [""])[0]
    onde = _onde_do_comentario(antigo)
    return _comentar_no_aberto(
        d, video, onde, produto, rascunho.get("titulo") or "", feitos, agora, rascunho["id"],
        ao_enviar=lambda texto: atualizar(rascunho["id"], comentarios_proprios=feitos + [texto]),
        preco=preco_do_produto_do_post(rascunho, agora) if onde == ONDE_DO_PROPRIO else 0, mostra=rascunho.get("mostra") or "")


def _comentar_no_aberto(d, video, onde, produto, titulo, feitos=(), agora=None, ident=None, ao_enviar=None,
                        preco=0, mostra=""):
    """
    O comentário do Rafael no vídeo dele que está no player (video, de interacoes.video_do_feed): curte
    o vídeo (se ainda não está curtido), abre os comentários, pede à IA um texto curto chamando para
    comprar, diferente dos comentários do Rafael na tela, dos já feitos nesse vídeo (feitos) e dos
    últimos de todos, escreve, envia, confere que apareceu e curte o comentário. onde: o lugar no
    registro (ONDE_DO_*); ao_enviar(texto), logo depois do envio. Devolve (resultado, texto, curtidas):
    "comentado" ou "não confirmado" (enviado sem aparecer na lista: pode ter saído, e não é repetido),
    o texto e o que saiu das duas curtidas (o vídeo e o comentário). O que não dá certo antes de
    enviar para (Parada), sem nada escrito. preco: o "a partir de" do produto do post, para o preço com o cupom do
    vídeo com valor e mínimo (P338 1). mostra: o que o vídeo mostra do produto.
    """
    curtiu_o_video = _curtir_o_video_do_post(d, video, onde, agora)
    xml = _abrir_os_comentarios_do_post(d, video)
    na_tela = [c["texto"] for c in interacoes.comentarios_do_painel(xml) if c["criador"] and c["texto"]]
    recentes = ler_estado().get("proprio_textos") or []
    anteriores = list(dict.fromkeys(na_tela + list(feitos) + recentes))
    # Enquanto o cupom do vídeo vale, o comentário de depois do post fala dele (P313 1); o do post antigo e o do
    # fixado, não.
    cupom = cupom_do_video(agora) if onde == ONDE_DO_PROPRIO else ""
    # E o preço com o cupom do vídeo com valor e mínimo, quando o produto custa o mínimo (P338 1).
    com_minimo = cupom_para_o_preco(preco, agora) if onde == ONDE_DO_PROPRIO else None
    texto = asyncio.run(interacoes.gerar_proprio(produto, titulo, anteriores, **cupons_para_a_ia(cupom, com_minimo),
                                                 **({"mostra": mostra} if mostra else {})))
    if not texto:
        raise Parada("a IA não escreveu o comentário do post")
    if cupom:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_CUPOM_NO_COMENTARIO,
                                     "com o cupom" if ps.fala_do_cupom(texto) else "sem o cupom",
                                     "" if ps.fala_do_cupom(texto) else "a IA não falou do cupom", ok=None,
                                     agora=agora)
    anotar_o_preco_com_o_cupom(texto, com_minimo, agora)
    _abrir_o_campo_do_post(d, xml)
    _escrever_e_enviar(d, texto)
    apareceu = _apareceu_no_painel(d, texto)
    if ao_enviar:
        ao_enviar(texto)
    gravar_estado(proprio_textos=(recentes + [texto])[-TEXTOS_GUARDADOS_DO_PROPRIO:])
    curtiu_o_comentario = _curtir_o_comentario_do_post(d, texto, onde, agora, ident) if apareceu else ""
    return ("comentado" if apareceu else "não confirmado"), texto, (curtiu_o_video, curtiu_o_comentario)


# Sem o comentário do robô no vídeo que foi ao ar, o Rafael recebe um para colar à mão, no padrão do comentário do
# robô depois do post (interacoes.gerar_proprio, P148 2): curto, sem hashtag, chamando para comprar, com o cupom do
# vídeo enquanto ele vale (P313 1) e diferente dos já feitos nesse post e dos últimos dos vídeos dele. Sem a resposta da
# IA, vai o comentário do Gem guardado no rascunho, como antes. Escolha do Rafael (27/11/2026, P315 1): DECISOES.md,
# Shopee Vídeo.
PROCESSO_DO_COMENTARIO_A_MAO = "próprio post: comentário para colar à mão"


def _comentario_curto_para_colar(rascunho, agora=None):
    """
    O comentário curto para o Rafael colar à mão e o cupom pedido nele ("" sem cupom valendo); None sem a resposta da
    IA. O texto entra nos últimos comentários do robô, para o seguinte não sair igual. Nada aqui levanta: isto roda
    também logo depois de um post (desistir_do_link), que não pode parecer que não saiu.
    """
    try:
        recentes = ler_estado().get("proprio_textos") or []
        anteriores = list(dict.fromkeys(list(rascunho.get("comentarios_proprios") or []) + recentes))
        produto = (rascunho.get("produtos") or [""])[0]
        cupom = cupom_do_video(agora)
        com_minimo = cupom_para_o_preco(preco_do_produto_do_post(rascunho, agora), agora)
        texto = asyncio.run(interacoes.gerar_proprio(produto, rascunho.get("titulo") or "", anteriores,
                                                     **cupons_para_a_ia(cupom, com_minimo),
                                                     **({"mostra": rascunho["mostra"]} if rascunho.get("mostra") else {})))
        if texto:
            gravar_estado(proprio_textos=(recentes + [texto])[-TEXTOS_GUARDADOS_DO_PROPRIO:])
            anotar_o_preco_com_o_cupom(texto, com_minimo, agora, a_mao=True)
        return texto, cupom
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O comentário curto para colar não saiu: {type(e).__name__}")
        return None, ""


def _comentar_a_mao(rascunho, motivo="", agora=None):
    """
    Sem o comentário do robô, o Rafael recebe um para comentar à mão: o curto (P315 1) ou, sem a resposta da IA, o do
    Gem. O registro diz qual foi e, com o cupom valendo, se o curto falou dele; nunca o texto.
    """
    if motivo:
        avisar(f"⚠️ Robô da Shopee Vídeo: não consegui comentar no vídeo que foi ao ar ({motivo}).")
    texto, cupom = _comentario_curto_para_colar(rascunho, agora)
    if texto:
        falou = ps.fala_do_cupom(texto)
        detalhe = ("com o cupom" if falou else "sem o cupom - a IA não falou do cupom") if cupom else ""
        registro_processos.registrar(REGISTRO, PROCESSO_DO_COMENTARIO_A_MAO, "curto", detalhe, ok=True, agora=agora)
    elif rascunho.get("comentario"):
        texto = rascunho["comentario"]
        registro_processos.registrar(REGISTRO, PROCESSO_DO_COMENTARIO_A_MAO, "o do Gem", "sem a resposta da IA",
                                     ok=False, agora=agora)
    else:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_COMENTARIO_A_MAO, "nenhum",
                                     "sem a resposta da IA e sem o do Gem", ok=False, agora=agora)
    if texto:
        avisar(ps.AVISO_COMENTARIO)
        avisar(texto)


def comentar_depois_do_post(d, ident, agora=None):
    """
    Logo depois do post, o comentário no vídeo (P148 2). Nada aqui desfaz nem para o post: o que
    não dá certo fica no registro e volta nas rodadas seguintes (comentario_do_post_pendente). Sem
    o link do post, o comentário para colar vai ao Rafael para ele comentar à mão (_comentar_a_mao).
    """
    try:
        rascunho = pegar(ident)
        if not rascunho:
            return ""
        if not rascunho.get("link_post"):
            registro_processos.registrar(REGISTRO, PROCESSO_DO_PROPRIO, "sem o link do post", ok=False, agora=agora)
            _comentar_a_mao(rascunho, agora=agora)
            return "sem o link do post"
        return tentar_o_comentario_do_post(d, rascunho, agora)
    except Exception as e:
        # O post já foi ao ar: nada daqui pode fazê-lo parecer que não saiu.
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O comentário depois do post não rodou: {type(e).__name__}")
        return "erro"


def tentar_o_comentario_do_post(d, rascunho, agora=None):
    """
    Uma tentativa do comentário de depois do post. Nunca para a rodada: o que não deu certo conta
    uma tentativa e volta depois de INTERVALO_DO_PROPRIO; na última, o Rafael recebe o comentário
    para fazer à mão (_comentar_a_mao). Devolve "comentado", "não confirmado" ou "parou".
    """
    marca = interacoes.marca_do_post(rascunho["link_post"])
    try:
        resultado, texto, curtidas = comentar_no_post(d, rascunho, antigo=False, agora=agora)
    except Verificacao:
        av.abrir_tela(celular=True, verificacao=True)
        motivo = "verificação da Shopee na tela"
    except Parada as e:
        motivo = e.motivo
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O comentário no post não saiu: {type(e).__name__}")
        motivo = f"erro inesperado ({type(e).__name__})"
    else:
        interacoes.guardar(marca, interacoes.TIPO_DO_POST, resultado, agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_PROPRIO, resultado, ok=resultado == "comentado",
                                     origem=marca, agora=agora)
        registrar_tentativa("comentar_post", resultado, agora=agora)
        avisar(_aviso_do_comentario(resultado, texto, curtidas) + linha_do_link(rascunho["link_post"]))
        return resultado
    tentativas = interacoes.guardar_falha(marca, interacoes.TIPO_DO_POST, agora)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_PROPRIO, "parou", motivo, ok=False, origem=marca,
                                 agora=agora)
    registrar_tentativa("comentar_post", "parou", motivo, agora=agora)
    try:
        _guardar_caso(d, "comentar_post", "parou", motivo, ident=rascunho["id"], agora=agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Caso do comentário no post não guardado: {type(e).__name__}")
    if tentativas >= interacoes.TENTATIVAS_DO_PROPRIO:
        interacoes.guardar(marca, interacoes.TIPO_DO_POST, "desistiu", agora)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_PROPRIO, "desistiu", motivo, ok=False, origem=marca,
                                     agora=agora)
        _comentar_a_mao(rascunho, motivo, agora)
    return "parou"


def _aviso_do_comentario(resultado, texto, curtidas, onde="no vídeo que foi ao ar"):
    """O aviso de um comentário do robô: onde, o texto e só as curtidas que saíram (o link vem em linha_do_link)."""
    feitas = [nome for nome, curtida in zip(("o vídeo", "o comentário"), curtidas) if curtida in ("curtido", "já curtido")]
    curti = f" e curti {' e '.join(feitas)}" if feitas else ""
    enviado = "" if resultado == "comentado" else " (enviado, mas não apareceu na lista)"
    return f"💬 Robô da Shopee Vídeo: comentei {onde}{curti}{enviado}:\n\n{texto}"


# Todo comentário que o robô escreve (no vídeo dele depois do post, no post antigo, no feed e nas respostas aos
# comentários) vai ao privado do Rafael com o texto e o link do vídeo, para ele conferir no app. Pedido do Rafael
# (19/11/2026): DECISOES.md, Shopee Vídeo.
def linha_do_link(link, porque=""):
    """A linha do link do vídeo comentado no fim do aviso; sem ele, o porquê."""
    if link:
        return f"\n\n🔗 {link}"
    return f"\n\n🔗 O link do vídeo não saiu ({porque or 'sem o link'})."


def _dia_do_post(rascunho):
    """O dia do post (DD/MM), para o aviso do comentário no post antigo."""
    data = (rascunho.get("postado_em") or "")[:10]
    return f"{data[8:10]}/{data[5:7]}" if len(data) == 10 else "outro dia"


# O link do vídeo que o robô comentou fora dos posts dele (o do feed e o das respostas): o compartilhar do player e o
# Copiar link, como no link do post, com a área de transferência limpa antes, para um link antigo nunca passar pelo
# deste vídeo. O registro diz se saiu (só rótulos fixos).
PROCESSO_DO_LINK_COMENTADO = "link do vídeo comentado"


def link_do_video_aberto(d, onde, agora=None, na_live=False):
    """
    O link do vídeo aberto no player, depois do comentário (onde: "feed", "resposta" ou "live", para o registro):
    fecha o teclado e o painel de comentários, toca no compartilhar e no Copiar link e lê o link copiado. Na live
    (na_live), o compartilhar é o da barra de baixo dela (iv_share, P266). (link, "") ou ("", o porquê, num texto
    fixo). Nada aqui para a rodada (o comentário já saiu); a Verificação segue adiante.
    """
    def sem(porque):
        registro_processos.registrar(REGISTRO, PROCESSO_DO_LINK_COMENTADO, "sem o link", f"{onde}: {porque}",
                                     ok=False, agora=agora)
        return "", porque

    try:
        _fechar_teclado(d)
        for _ in range(0 if na_live else 2):
            if not interacoes.painel_aberto(tela(d)):
                break
            d.press("back")
            pausa(2)
        xml = tela(d)
        if not na_live and interacoes.painel_aberto(xml):
            return sem("o painel de comentários não fechou")
        compartilhar = (ps.achar(xml, f"@{interacoes.ID_DO_COMPARTILHAR_DA_LIVE}") if na_live
                        else interacoes.compartilhar_do_video(xml))
        if not compartilhar:
            return sem("sem o compartilhar no vídeo")
        if ps.proibido_no_ponto(xml, *compartilhar):
            return sem("recusado")
        try:
            d.set_clipboard("")
        except Exception:
            return sem("a área de transferência não foi limpa")
        d.click(*compartilhar)
        pausa(4)
        if not tem(tela(d), "Copiar link"):
            d.press("back")
            pausa(2)
            return sem("sem o Copiar link")
        tocar(d, "Copiar link", 3)
        link = ps.link_copiado(d)
        if not link:
            return sem("o Copiar link não deixou o link copiado")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_LINK_COMENTADO, "copiado", onde, ok=True, agora=agora)
        return link, ""
    except Verificacao:
        sem("verificação da Shopee na tela")
        raise
    except Parada:
        return sem("parou no caminho do Copiar link")
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O link do vídeo comentado não saiu: {type(e).__name__}")
        return sem(f"erro inesperado ({type(e).__name__})")


def avisar_com_o_link(d, onde, aviso, agora=None):
    """O aviso do comentário com o link do vídeo aberto (link_do_video_aberto); na Verificação, vai sem ele antes."""
    try:
        link, porque = link_do_video_aberto(d, onde, agora)
    except Verificacao:
        avisar(aviso + linha_do_link("", "verificação da Shopee na tela"))
        raise
    avisar(aviso + linha_do_link(link, porque))


def comentario_do_post_pendente(agora=None):
    """
    O post do robô de menos de 1 dia cujo comentário de depois do post não saiu e volta agora
    (P148 2): a última tentativa há INTERVALO_DO_PROPRIO ou mais e menos de TENTATIVAS_DO_PROPRIO
    tentativas. O mais novo primeiro; None sem nenhum.
    """
    momento = agora_br(agora)
    desde, limite = _momento(momento - timedelta(days=1)), _momento(momento - interacoes.INTERVALO_DO_PROPRIO)
    for rascunho in reversed(listar("postado")):
        if not rascunho["link_post"] or (rascunho["postado_em"] or "") < desde:
            continue
        situacao = interacoes.situacao(interacoes.marca_do_post(rascunho["link_post"]), interacoes.TIPO_DO_POST)
        if (situacao and situacao["resultado"] == "falhou" and situacao["momento"] <= limite
                and situacao["tentativas"] < interacoes.TENTATIVAS_DO_PROPRIO):
            return rascunho
    return None


# O post que ficou sem o link logo depois de postar (o vídeo ainda em análise na Shopee, um passo
# que não apareceu): sem o link, o robô não comenta nem leva o vídeo ao Canal Afiliados. Como a
# falha antes de comentar (P148 2), ele busca o link de novo nas rodadas seguintes, a cada
# INTERVALO_DO_PROPRIO, até TENTATIVAS_DO_LINK buscas contando a de logo depois do post, só
# enquanto o post é o mais novo do robô, e confere pela legenda que o vídeo aberto é o do post.
# Com o link, faz o que o post faria (o link no privado, o canal e o comentário); sem ele, o
# comentário do Gem vai ao Rafael e o aviso do canal também, como antes. DECISOES.md, Shopee Vídeo.
TENTATIVAS_DO_LINK = 3
AVISO_SEM_O_LINK_AGORA = ("O link do post não saiu agora (ele está no seu Perfil em Shopee Vídeo). Tento de novo nas "
                          "próximas rodadas: com ele, comento no vídeo e levo o vídeo ao Canal Afiliados.")
# A legenda que o player mostra vem cortada no fim ("... Veja mais"): o começo dela, com pelo
# menos estas letras, tem de ser o começo do título do post.
LETRAS_DA_LEGENDA = 12


def legenda_do_post(legenda, titulo):
    """
    A legenda do vídeo aberto no player (cortada no fim, com "..." e "Veja mais") é a do post com
    esse título? Pelo começo, sem os espaços nem os caracteres invisíveis (ps.mesma_legenda), e
    também como a acessibilidade lê os emojis (ps.como_o_android_le).
    """
    lida = ps._o_que_conta(re.split(r"\.\.\.|…|Veja mais", legenda or "")[0])
    if len(lida) < LETRAS_DA_LEGENDA:
        return False
    return any(ps._o_que_conta(texto).startswith(lida) for texto in (titulo, ps.como_o_android_le(titulo)))


def links_esperando(agora=None):
    """Os posts do robô de menos de 1 dia que ficaram sem o link e ainda esperam a busca de novo."""
    desde = _momento(agora_br(agora) - timedelta(days=1))
    return [r for r in listar("postado") if not r["link_post"] and (r["postado_em"] or "") >= desde
            and r["busca_do_link"].get("vezes") and not r["busca_do_link"].get("fim")]


def link_do_post_pendente(agora=None):
    """
    O post sem o link que o robô busca de novo agora, ou None: o mais novo do robô (outro vídeo
    depois dele seria o mais novo da grade), esperando a busca, a última há INTERVALO_DO_PROPRIO
    ou mais.
    """
    postados = listar("postado")
    if not postados:
        return None
    ultimo = max(postados, key=lambda r: (r["postado_em"] or "", r["id"]))
    if ultimo["id"] not in {r["id"] for r in links_esperando(agora)}:
        return None
    limite = _momento(agora_br(agora) - interacoes.INTERVALO_DO_PROPRIO)
    return ultimo if ultimo["busca_do_link"]["vezes"][-1] <= limite else None


def desistir_do_link(rascunho, motivo, agora=None):
    """
    O post fica sem o link de vez: o comentário para colar vai ao Rafael para ele comentar à mão
    (_comentar_a_mao, P148 2 e P315 1), e o aviso diz que o vídeo não foi ao Canal Afiliados (P63).
    """
    busca = dict(rascunho["busca_do_link"] or {})
    atualizar(rascunho["id"], busca_do_link={**busca, "fim": "desistiu"})
    registro_processos.registrar(REGISTRO, PROCESSO_DO_PROPRIO, "sem o link do post", motivo, ok=False, agora=agora)
    _comentar_a_mao(rascunho, agora=agora)
    levar_ao_canal(rascunho, "")


def buscar_o_link_de_novo(d, rascunho, agora=None):
    """
    A busca de novo do link do post que não saiu logo depois de postar (link_do_post_pendente):
    com o link, o robô manda o link no privado, leva o vídeo ao Canal Afiliados e comenta, como
    no post; sem ele, conta a busca e, na última, desiste (desistir_do_link).
    """
    busca = dict(rascunho["busca_do_link"] or {})
    vezes = list(busca.get("vezes") or [])
    link = link_do_post(d, ident=rascunho["id"], agora=agora, titulo=rascunho["titulo"], busca=len(vezes) + 1)
    if not link:
        vezes.append(_momento(agora))
        atualizar(rascunho["id"], busca_do_link={**busca, "vezes": vezes})
        if len(vezes) >= TENTATIVAS_DO_LINK:
            desistir_do_link(pegar(rascunho["id"]), f"{len(vezes)} buscas", agora)
            return f"link do post: não saiu em {len(vezes)} buscas"
        return f"link do post: não saiu na {len(vezes)}ª busca"
    atualizar(rascunho["id"], link_post=link, busca_do_link={**busca, "fim": "copiado"})
    postado = pegar(rascunho["id"])
    hora = (postado["postado_em"] or "")[11:16]
    avisar(f"🔗 Robô da Shopee Vídeo: consegui o link do vídeo que foi ao ar às {hora}:\n\n{link}")
    levar_ao_canal(postado, link)
    return f"link do post: copiado na {len(vezes) + 1}ª busca; comentário: {comentar_depois_do_post(d, postado['id'], agora)}"


def _tentativas_do_antigo_hoje(momento):
    """Quantas vezes o robô tentou hoje o comentário do post antigo."""
    estado = ler_estado()
    return int(estado.get("antigo_tentativas") or 0) if estado.get("antigo_dia") == momento.strftime("%Y-%m-%d") else 0


def post_antigo_pendente(agora=None):
    """
    O post antigo que ganha o comentário agora (P148 2), ou None: durante o dia (P161 1), menos comentários hoje que
    os do dia (pela faixa do painel, P266; sem ela, 1), menos de TENTATIVAS_DO_PROPRIO falhas hoje, a última
    tentativa há INTERVALO_DO_PROPRIO ou mais, o último comentário há o espaço do dia ou mais (as horas de
    DURANTE_O_DIA divididas pelos do dia, como o feed, P152) e um post que pode ganhá-lo
    (interacoes.escolher_post_antigo).
    """
    momento = agora_br(agora)
    if not durante_o_dia(momento):
        return None
    do_dia = comentarios_do_dia(interacoes.ANTIGOS, momento)
    feitos = interacoes.antigos_hoje(momento)
    if feitos >= do_dia:
        return None
    if _tentativas_do_antigo_hoje(momento) - feitos >= interacoes.TENTATIVAS_DO_PROPRIO:
        return None
    estado = ler_estado()
    if (estado.get("antigo_em") or "") > _momento(momento - interacoes.INTERVALO_DO_PROPRIO):
        return None
    espaco = espaco_entre_comentarios(DURANTE_O_DIA[1] - DURANTE_O_DIA[0], do_dia)
    if feitos and (estado.get("antigo_feito_em") or "") > _momento(momento - espaco):
        return None
    return interacoes.escolher_post_antigo(listar("postado"), momento)


def comentar_post_antigo(d, rascunho, agora=None):
    """
    O comentário do dia num post antigo (P148 2). O que não dá certo fica no registro e no caso,
    e volta mais tarde no mesmo dia (post_antigo_pendente).
    """
    momento = agora_br(agora)
    gravar_estado(antigo_dia=momento.strftime("%Y-%m-%d"), antigo_tentativas=_tentativas_do_antigo_hoje(momento) + 1,
                  antigo_em=_momento(agora))
    marca = interacoes.marca_do_post(rascunho["link_post"])
    try:
        resultado, texto, curtidas = comentar_no_post(d, rascunho, antigo=True, agora=agora)
    except Parada as e:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_ANTIGO, "parou", e.motivo, ok=False, origem=marca,
                                     agora=agora)
        _guardar_caso(d, "post_antigo", "parou", e.motivo, ident=rascunho["id"], agora=agora)
        e.caso_guardado = True
        raise
    interacoes.guardar(marca, interacoes.TIPO_DO_ANTIGO, resultado, agora)
    if resultado in interacoes.COMENTADOS_NO_PROPRIO:
        # De onde se conta o espaço até o próximo comentário do dia (post_antigo_pendente, P266).
        gravar_estado(antigo_feito_em=_momento(agora))
    registro_processos.registrar(REGISTRO, PROCESSO_DO_ANTIGO, resultado, ok=resultado == "comentado", origem=marca,
                                 agora=agora)
    registrar_tentativa("post_antigo", resultado, agora=agora)
    avisar(_aviso_do_comentario(resultado, texto, curtidas,
                                f"no seu vídeo de {_dia_do_post(rascunho)} (o comentário do dia num post antigo)")
           + linha_do_link(rascunho["link_post"]))
    return ("post antigo: comentado e curtido" if resultado == "comentado"
            else "post antigo: comentário enviado sem aparecer na lista")


# --- Fazer Agora (P162 1) ---

# O botão Fazer Agora ⏩ (Robô Automático 🤖): o Rafael manda o robô fazer uma atividade do dia na
# próxima folga do celular, sem esperar a vez dela, como o Preparar 1 Agora: mesmo pausado, fora do
# horário ou com a conta suspensa (que não fecha nenhuma delas). Só o que ainda não saiu hoje até o
# limite do dia: a limpeza e a Saúde do Vídeo (1 vez), as leituras das respostas
# (LEITURAS_DAS_RESPOSTAS) e os comentários do dia no post antigo, na live e no feed (pela faixa do
# painel, P266). O pedido fica no estado (fazer_agora) até a rodada que o faz; o de
# outro dia sai sem fazer, e com o celular desconectado os pedidos saem com o aviso. Escolha do
# Rafael (06/11, P162 1): DECISOES.md, Shopee Vídeo.
ATIVIDADES_DO_FAZER_AGORA = {
    "limpeza": ("Limpeza dos Favoritos", "descurtir"),
    "saude": ("Saúde do Vídeo", "saude"),
    "respostas": ("Responder Comentários", "responder"),
    "post_antigo": ("Comentário no Post Antigo", "post_antigo"),
    "live": ("Mensagem em Live", "live"),
    "feed": ("Feed", "feed"),
}
PROCESSO_DO_FAZER_AGORA = "fazer agora"


def feitas_hoje(atividade, agora=None):
    """(feitas, limite) hoje da atividade do Fazer Agora."""
    momento = agora_br(agora)
    if atividade == "limpeza":
        return int(not descurtir_pendente(momento)), 1
    if atividade == "saude":
        return int((ler_estado().get("saude_lida_em") or "").startswith(momento.strftime("%Y-%m-%d"))), 1
    if atividade == "respostas":
        return min(leituras_de_hoje(momento), LEITURAS_DAS_RESPOSTAS), LEITURAS_DAS_RESPOSTAS
    if atividade == "post_antigo":
        limite = comentarios_do_dia(interacoes.ANTIGOS, momento)
        return min(interacoes.antigos_hoje(momento), limite), limite
    if atividade == "live":
        limite = comentarios_do_dia(interacoes.LIVES, momento)
        return limite - lives_que_faltam(momento), limite
    limite = comentarios_do_dia(interacoes.FEED, momento)
    return limite - videos_do_feed_que_faltam(momento), limite


def _de_hoje(pedidos, agora=None):
    hoje = agora_br(agora).strftime("%Y-%m-%d")
    return [p for p in pedidos or [] if p.get("atividade") in ATIVIDADES_DO_FAZER_AGORA
            and (p.get("pedido_em") or "").startswith(hoje)]


def pedidos_de_agora(agora=None):
    """Os pedidos do Fazer Agora de hoje que esperam a folga do celular, na ordem em que o Rafael pediu."""
    return _de_hoje(ler_estado().get("fazer_agora"), agora)


def pedir_agora(atividade, agora=None):
    """
    O Rafael tocou numa atividade do Fazer Agora: (pedido, feitas, limite). A que já saiu hoje até o
    limite do dia não é pedida, e a que já espera não é pedida de novo. O pedido fica no registro.
    """
    feitas, limite = feitas_hoje(atividade, agora)
    if feitas >= limite:
        return False, feitas, limite
    novo = []

    def anotar(dados):
        pedidos = _de_hoje(dados.get("fazer_agora"), agora)
        if not any(p["atividade"] == atividade for p in pedidos):
            pedidos.append({"atividade": atividade, "pedido_em": _momento(agora)})
            novo.append(True)
        dados["fazer_agora"] = pedidos

    db.atualizar_config(CHAVE_ESTADO, anotar)
    if novo:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FAZER_AGORA, "pedido",
                                     ATIVIDADES_DO_FAZER_AGORA[atividade][0], ok=None, agora=agora)
    return True, feitas, limite


def tirar_pedido(*atividades):
    """Os pedidos do Fazer Agora saem da lista (a rodada que os faz, ou o celular desconectado)."""
    db.atualizar_config(CHAVE_ESTADO, lambda dados: dados.update(fazer_agora=[
        p for p in dados.get("fazer_agora") or [] if p.get("atividade") not in atividades]))


def acao_do_pedido(atividade, agora=None):
    """
    A ação da rodada para o pedido do Fazer Agora, que sai da lista: (ação, id), ou (None, o porquê)
    quando ele não cabe mais (a atividade saiu antes, na vez dela, ou nenhum post pode ganhar o
    comentário do post antigo).
    """
    tirar_pedido(atividade)
    acao = ATIVIDADES_DO_FAZER_AGORA[atividade][1]
    feitas, limite = feitas_hoje(atividade, agora)
    if feitas >= limite:
        return None, "já tinha saído hoje, na vez dela"
    if atividade == "post_antigo":
        rascunho = interacoes.escolher_post_antigo(listar("postado"), agora_br(agora))
        if not rascunho:
            return None, "nenhum post dos últimos 30 dias pode ganhar o comentário agora"
        return acao, rascunho["id"]
    return acao, None


# --- A rodada ---

# A pausa que o robô faz sozinho quando perde o celular (robo_pausa_motivo); o painel a
# mostra diferente da pausa do botão.
MOTIVO_DA_DESCONEXAO = "celular desconectado"
# O caminho de volta ao automático, com o botão onde ele está no painel (Robô Automático 🤖) e
# o pareamento para quando a depuração já está ligada e o adb não conecta.
COMO_RETOMAR = ("no Motorola, em Opções do desenvolvedor, deixe a Depuração por Wi-Fi ligada (se ela já estiver "
                "ligada, desligue e ligue de novo) e, no bot, toque em Shopee Vídeo 🎬 → Robô Automático 🤖 → "
                "Retomar Postagem ▶️. Eu acho o celular sozinho. Se ainda não der, pareie de novo em Robô "
                "Automático 🤖 → Celular do Robô 📱 → Parear Celular 🔗 e deixe ligada, nas Opções do "
                f"desenvolvedor, a opção {celular_robo.OPCAO_DO_PRAZO}.")
# Com o pareamento vencido, ligar e desligar a depuração não adianta: só parear de novo.
COMO_RETOMAR_PAREANDO = (f"{celular_robo.COMO_PAREAR}. Depois, no bot, toque em Shopee Vídeo 🎬 → Robô "
                         "Automático 🤖 → Retomar Postagem ▶️.")


def _alerta_desconectado(motivo):
    """O texto do CELULAR DESCONECTADO (P205 1), com o motivo e o caminho de volta ao automático."""
    como = COMO_RETOMAR_PAREANDO if celular_robo.pede_pareamento(motivo) else COMO_RETOMAR
    return (f"{CELULAR_DESCONECTADO}\n\n📱 Robô da Shopee Vídeo: perdi a conexão com o celular guardado ({motivo}). "
            "Pausei a Postagem, e o modo assistente volta a mandar as postagens aqui no privado para você postar à "
            f"mão.\n\nPara voltar ao automático: {como}\n\n{DE_HORA_EM_HORA}")


def pausar_por_desconexao(motivo, agora=None):
    """
    Sem o celular, a Postagem pausa sozinha (o botão vira Retomar Postagem ▶️) e o modo
    assistente volta a mandar as postagens no privado, para o Rafael postar à mão. O CELULAR
    DESCONECTADO volta de hora em hora até o celular voltar (lembrar_celular_desconectado, P205 1).
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    db.atualizar_config(CHAVE_CONFIG, lambda dados: dados.update(robo_pausado=True,
                                                                robo_pausa_motivo=MOTIVO_DA_DESCONEXAO))
    logger.warning(f"⚠️ [Robô Shopee Vídeo] Celular desconectado ({motivo}): Postagem pausada.")
    anterior = (ler_estado().get("alerta_desconectado") or {}).get("id")
    ident, o_de_antes = _alertar(_alerta_desconectado(motivo), anterior)
    # Sem o alerta (o Telegram fora), a hora fica vazia, e o painel tenta de novo em 15 min.
    gravar_estado(alerta_desconectado={"motivo": motivo, "em": _momento(agora) if ident else "",
                                       "id": ident or anterior})
    _anotar_alerta("celular desconectado: 1º alerta" if ident else "celular desconectado: não chegou",
                   ok=bool(ident), agora=agora, detalhe=o_de_antes)


def fim_do_alerta_desconectado(como="o Retomar Postagem", agora=None):
    """
    O celular de volta depois do CELULAR DESCONECTADO (o Retomar Postagem ▶️, ou a conferência do
    painel): os alertas param. True quando havia um alerta, para quem chamou dizer o CELULAR DE VOLTA.
    """
    if not ler_estado().get("alerta_desconectado"):
        return False
    gravar_estado(alerta_desconectado={})
    _anotar_alerta(f"celular de volta: {como}", agora=agora)
    return True


def lembrar_celular_desconectado(agora=None):
    """
    O painel chama a cada 15 min com a Postagem pausada sem o celular (P205 1). Com o celular de volta
    (o Reconectar Celular 🔄, ou a rede de volta), o CELULAR DE VOLTA, e os alertas param: a Postagem
    continua esperando o Retomar Postagem ▶️, como sempre. Sem ele, de hora em hora, o CELULAR
    DESCONECTADO de novo, apagando o de antes. Na suspensão da conta, nada (o alertas.py avisa a falha
    do servidor, P155 1). Devolve o que fez, numa palavra, ou None.
    """
    alerta = ler_estado().get("alerta_desconectado") or {}
    config = ler_config()
    if (not alerta or not config["robo_pausado"] or config.get("robo_pausa_motivo") != MOTIVO_DA_DESCONEXAO
            or suspensa(config, agora)):
        return None
    if not celular_robo.pareando_agora() and celular_robo.conectado():
        fim_do_alerta_desconectado("o servidor achou o celular", agora)
        avisar(f"{CELULAR_DE_VOLTA}\n\nO servidor achou o celular do robô de novo. A Postagem continua pausada: "
               "toque em Shopee Vídeo 🎬 → Robô Automático 🤖 → Retomar Postagem ▶️ para o robô voltar.")
        return "de volta"
    if not _hora_de_alertar(alerta.get("em"), agora):
        return None
    ident, o_de_antes = _alertar(_alerta_desconectado(alerta.get("motivo") or "sem o motivo"), alerta.get("id"))
    if not ident:
        _anotar_alerta("celular desconectado: não chegou", ok=False, agora=agora)
        return "alerta não chegou"
    gravar_estado(alerta_desconectado={**alerta, "em": _momento(agora), "id": ident})
    _anotar_alerta("celular desconectado: de novo", agora=agora, detalhe=o_de_antes)
    return "alertado de novo"


# --- O celular sem conexão durante o curso ---

# O curso usa o celular com a Postagem pausada (P332 1): sem ele, a gravação para, e o CELULAR DESCONECTADO avisa de
# hora em hora como na P205 1 (em 06/12 e em 09/12/2026 o celular ficou fora mais de 17 h sem aviso). A queda curta,
# que a gravação reconecta sozinha (cursos_robo.noite), não avisa; e o aviso fica entre as horas do dia de
# HORAS_DO_ALERTA_NO_CURSO, porque o curso grava também de noite e nada do curso vai ao privado de madrugada. Pedido do
# Rafael (07/12/2026): DECISOES.md, Shopee Vídeo.
FORA_NO_CURSO = timedelta(minutes=30)
HORAS_DO_ALERTA_NO_CURSO = (8, 22)
COMO_VOLTAR_NO_CURSO = ("no Motorola, em Opções do desenvolvedor, ligue a Depuração por Wi-Fi (se ela já estiver ligada, "
                        "desligue e ligue de novo). Eu acho o celular sozinho, e o curso continua de onde parou: não "
                        "precisa tocar em nada no bot. Se ainda não der, pareie de novo em Robô Automático 🤖 → "
                        "Celular do Robô 📱 → Parear Celular 🔗.")


def celular_fora_no_curso(agora=None):
    """
    (desde, motivo) do celular que o servidor não vê há FORA_NO_CURSO, com a última reconexão falhando depois da última
    vez em que o viu (celular_robo: visto_em e falha_em); None com ele no ar ou fora há pouco.
    """
    dados = celular_robo.ler()
    visto, falha_em = dados.get("visto_em") or "", dados.get("falha_em") or ""
    if not visto or not falha_em or falha_em <= visto:
        return None
    try:
        fora = agora_br(agora).replace(tzinfo=None) - datetime.strptime(visto, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    return (visto, dados.get("falha") or "sem o motivo") if fora >= FORA_NO_CURSO else None


def _alerta_no_curso(desde, motivo):
    """O texto do CELULAR DESCONECTADO durante o curso, com a hora da queda, o motivo e o caminho de volta."""
    como = (f"{celular_robo.COMO_PAREAR}. Depois disso, o curso continua sozinho de onde parou."
            if celular_robo.pede_pareamento(motivo) else COMO_VOLTAR_NO_CURSO)
    return (f"{CELULAR_DESCONECTADO}\n\n📱 O celular do robô está sem conexão desde as {desde[11:16]} de "
            f"{desde[8:10]}/{desde[5:7]} ({motivo}), e a gravação do curso parou.\n\nPara voltar: {como}\n\n"
            f"{DE_HORA_EM_HORA}")


def lembrar_celular_no_curso(agora=None):
    """
    O painel chama a cada 15 min com a Postagem pausada durante o curso (pela pausa do curso ou do Rafael). Com o celular
    fora há FORA_NO_CURSO (celular_fora_no_curso), o CELULAR DESCONECTADO, e de novo de hora em hora, apagando o de
    antes, só entre as HORAS_DO_ALERTA_NO_CURSO; com ele de volta depois do alerta, o CELULAR DE VOLTA, e os alertas
    param. Na suspensão da conta, nada (o alertas.py avisa a falha do servidor, P155 1). Devolve o que fez, numa
    palavra, ou None.
    """
    alerta = ler_estado().get("alerta_no_curso") or {}
    if suspensa(ler_config(), agora):
        return None
    fora = celular_fora_no_curso(agora)
    if not fora:
        if not alerta:
            return None
        gravar_estado(alerta_no_curso={})
        if not alerta.get("id"):
            return None
        avisar(f"{CELULAR_DE_VOLTA}\n\nO servidor achou o celular do robô de novo: a gravação do curso continua "
               "sozinha.")
        _anotar_alerta("celular de volta: no curso", agora=agora)
        return "de volta"
    inicio, fim = HORAS_DO_ALERTA_NO_CURSO
    if not inicio <= agora_br(agora).hour < fim or not _hora_de_alertar(alerta.get("em"), agora):
        return None
    desde, motivo = fora
    ident, o_de_antes = _alertar(_alerta_no_curso(desde, motivo), alerta.get("id"))
    if not ident:
        _anotar_alerta("celular desconectado no curso: não chegou", ok=False, agora=agora)
        return "alerta não chegou"
    gravar_estado(alerta_no_curso={"em": _momento(agora), "id": ident})
    _anotar_alerta("celular desconectado no curso: " + ("de novo" if alerta.get("id") else "1º alerta"), agora=agora,
                   detalhe=o_de_antes)
    return "alertado"


def rodada(treino=False, preparar=False, d=None, agora=None, saude=False, postar=None, fazer=False, de=None,
           saude_no_curso=False):
    """
    Uma rodada. treino=True é o botão Testar Caminho 🧭, preparar=True o Preparar 1
    Agora ⚡, saude=True o Gerar Apelação ⚖️ (Relatório Geral 📊 → Saúde da Shopee
    Vídeo 🩺), postar=ID o Postar Agora 🚀 (Aprovados para Postar ⏳, P138) e o pedido do Fazer
    Agora ⏩ que espera (P162 1; fazer=True: só ele): rodam na hora, mesmo pausado ou fora do
    horário (o Rafael pediu agora), e o rascunho do Preparar 1 Agora é a mais do plano do dia. Com a conta suspensa, a única coisa que o robô faz no
    celular é ler a Saúde do Vídeo (uma vez por dia, ou pelo botão). Devolve o que
    aconteceu, numa frase. de: de onde vem o vídeo do Preparar 1 Agora ⚡ (P243, preparar_o_pedido).
    saude_no_curso=True: a Saúde do Vídeo do dia com o robô pausado pelo curso, entre uma aula e outra (P348 2): só a
    Saúde, sem o resumo no privado e sem as leituras de passagem, e nunca com uma aula gravando.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    # O painel interrompe a rodada em MAXIMO_DA_RODADA contados daqui (o Preparar 1 Agora mede o
    # tempo que sobra para outro vídeo a partir deste começo).
    comeco = time.monotonic()
    saude = saude or saude_no_curso
    religar_a_pausa_sem_hora()
    config = ler_config()
    pedido_de_post = postar is not None
    pedidos = [] if treino or preparar or saude or pedido_de_post else pedidos_de_agora(agora)
    if fazer and not pedidos:
        return "nada a fazer agora"
    na_hora = treino or preparar or saude or pedido_de_post or bool(pedidos)
    if not na_hora:
        if config["robo_pausado"]:
            # Pausa do Rafael: os horários que passam nela são pulados. Pausa sozinha, por
            # desconexão: ficam, e na volta do celular contam como um só, como com o robô fora
            # do ar. Escolha do Rafael (24/10, P16): DECISOES.md, Shopee Vídeo.
            if config.get("robo_pausa_motivo") != MOTIVO_DA_DESCONEXAO:
                consumir_horarios(config, agora, pular=True)
            return "pausado"
        if suspensa(config, agora):
            # Os horários de rascunho que passam na suspensão são pulados, como pausado: o
            # preparo e a postagem esperam o fim (o_que_fazer), e o resto segue. O treino da
            # segunda fica para logo depois do fim.
            consumir_horarios(config, agora, pular=True)
            adiar_treino_da_suspensao(agora)
        if not no_horario(config, agora):
            return "fora do Horário do Robô"
    elif suspensa(config, agora) and not saude and not pedidos:
        ate = quando_acaba(suspenso_ate(config))
        feito = ("preparei o rascunho" if preparar else "postei o rascunho que você pediu" if pedido_de_post
                 else "testei o caminho")
        avisar(f"⛔ Robô da Shopee Vídeo: não {feito}. A conta "
               f"de Shopee Vídeo está suspensa pela Shopee até {ate}, e até lá o Postar vídeo não abre: o "
               "robô não prepara, não posta e não testa o caminho (o resto continua).")
        return f"conta suspensa até {ate}"
    if d is None:
        if av.tela_aberta():
            if not na_hora:
                anotar_rodada_sem_limpeza("a tela do celular aberta no privado", agora)
            return _resposta(preparar, "a tela do celular está aberta no privado do Rafael", pedido_de_post)
        if not celular_robo.conectado():
            ok, motivo = celular_robo.reconectar_sozinho()
            if not ok and not na_hora and suspensa(config, agora):
                # Na suspensão o Rafael pode tirar o Motorola do carregador: o celular fora é
                # esperado, e o robô não pausa; só a falha do servidor vira aviso, depois de 30 min
                # (alertas.py, P155 1). No fim dela, sem o celular, pausa e
                # avisa como sempre. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
                anotar_limpeza_sem_celular(agora)
                return f"conta suspensa até {quando_acaba(suspenso_ate(config))}; celular fora (esperado)"
            if not ok:
                if not na_hora:
                    pausar_por_desconexao(motivo, agora)
                registrar_tentativa("rodada", "parou", f"celular desconectado ({motivo})", agora=agora)
                if pedidos:
                    # Sem o celular não há folga para esperar: os pedidos saem, com o aviso (P162 1).
                    tirar_pedido(*(p["atividade"] for p in pedidos))
                    nomes = ", ".join(ATIVIDADES_DO_FAZER_AGORA[p["atividade"]][0] for p in pedidos)
                    avisar(f"⏩ Robô da Shopee Vídeo: não fiz o que você pediu no Fazer Agora ({nomes}): o celular "
                           f"do robô está desconectado ({motivo}). Peça de novo quando ele voltar.")
                return _resposta(preparar, f"celular desconectado ({motivo})", pedido_de_post)
        # De hora em hora, o prazo do pareamento no Motorola: sem a opção que o desliga, o
        # Android corta o pareamento em 7 dias, e o alertas.py avisa o Rafael antes.
        # Pedido do Rafael: DECISOES.md, Shopee Vídeo.
        try:
            celular_robo.anotar_prazo(agora=agora)
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] Prazo do pareamento não lido: {type(e).__name__}")
    # A gravação do curso de madrugada solta o celular para o robô na hora: o robô da Shopee Vídeo nunca para
    # por causa do curso (pedido do Rafael, 22/11/2026: DECISOES.md, Trabalho com o Claude).
    if cursos_robo.gravando():
        if saude_no_curso:
            # A Saúde do dia no curso só vem entre uma aula e outra: a aula que grava nunca é cortada por ela (P348 2).
            return "a Saúde do dia espera o fim da aula do curso"
        cursos_robo.liberar_para_o_robo("robô")
    with celular_robo.trava() as livre:
        if not livre:
            if not na_hora:
                anotar_rodada_sem_limpeza("o celular com o explorar", agora)
            registro_processos.registrar(REGISTRO, PROCESSO_SEM_O_CELULAR, "o celular com o explorar", ok=None,
                                         agora=agora)
            return _resposta(preparar, "o explorar está tocando no celular", pedido_de_post)
        # Dentro da trava, nenhum preparo está rodando: o "preparando" antigo é de uma rodada morta.
        soltar_preparos_interrompidos(agora)
        # O histórico da tela e da tomada, que o celular apaga sozinho, guardado no servidor a cada
        # rodada: a próxima parada da tela mostra o que aconteceu antes dela (android.yml estado).
        try:
            celular_robo.guardar_marcos_do_celular(agora)
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] Histórico da tela e da tomada não guardado: {type(e).__name__}")
        # Antes de escolher o que fazer, a tela do celular (P203 1): sem ela, nada gasta a vez.
        try:
            conferir_a_tela(agora)
        except TelaSemUso as e:
            # A Saúde do dia no curso não pede nada ao Rafael: a tela tem os alertas dela (P205 1).
            return _rodada_sem_a_tela(e, na_hora, preparar, pedido_de_post, treino, saude and not saude_no_curso,
                                      pedidos, agora)
        pedida = None
        if treino:
            acao, ident = "treino", None
        elif preparar:
            acao, ident = "rascunho", None
        elif saude:
            acao, ident = "saude", None
        elif pedido_de_post:
            # O Postar Agora 🚀 vale a qualquer hora e sem esperar os 30 min do último post (P138).
            rascunho = pegar(postar)
            if not rascunho or rascunho["estado"] != "aprovado":
                return _resposta(False, "ele não está mais aprovado esperando a hora de ir ao ar", True)
            registro_processos.registrar(REGISTRO, PROCESSO_DO_POSTAR_AGORA, "pedido", ok=None, agora=agora)
            acao, ident = "postar", rascunho["id"]
        elif pedidos:
            # O pedido do Fazer Agora mais antigo (P162 1); os outros ficam para as rodadas seguintes.
            pedida = pedidos[0]["atividade"]
            nome = ATIVIDADES_DO_FAZER_AGORA[pedida][0]
            acao, ident = acao_do_pedido(pedida, agora)
            if not acao:
                registro_processos.registrar(REGISTRO, PROCESSO_DO_FAZER_AGORA, "não saiu", ident, ok=None,
                                             agora=agora)
                avisar(f"⏩ Robô da Shopee Vídeo: {nome}, do Fazer Agora: não fiz, porque {ident}.")
                return f"fazer agora: {ident}"
            registro_processos.registrar(REGISTRO, PROCESSO_DO_FAZER_AGORA, "na rodada", nome, ok=None, agora=agora)
        else:
            # O vídeo do próximo rascunho vai ao Claude antes do horário, de passagem e sem o celular (P434 1 e
            # P443 1).
            _separar_junto(config, agora)
            acao, ident = o_que_fazer(config, agora) or (None, None)
        if not acao:
            return "nada a fazer agora"
        if preparar:
            # O rascunho pedido no botão vale a qualquer hora: o checkup o separa do preparo do plano.
            registro_processos.registrar(REGISTRO, PROCESSO_DO_BOTAO, "pedido", ok=None, agora=agora)
        # O celular anota as últimas ações, que o caso da falha guarda (casos_robo).
        d = casos_robo.com_historico(d or ps.conectar(celular=True))
        # O volume de mídia que a gravação do curso subiu e não devolveu (ela caiu no meio) volta ao de antes.
        try:
            cursos_robo.devolver_o_volume(d)
        except Exception as e:
            logger.warning(f"⚠️ [Robô Shopee Vídeo] Volume do celular não devolvido: {type(e).__name__}")
        try:
            # A Saúde do dia no curso não manda o resumo: só a punição nova vai ao privado (P348 2).
            pedido = ((saude and not saude_no_curso) or pedido_de_post or pedida == "saude") and na_hora
            resultado = _agir(d, acao, ident, preparar, config, agora, pedido=pedido, comeco=comeco, de=de,
                              so_a_saude=saude_no_curso)
            if pedida and pedida != "saude":
                # A Saúde pedida já manda o resumo dela; as outras dizem aqui como foi.
                avisar(f"⏩ Robô da Shopee Vídeo: {ATIVIDADES_DO_FAZER_AGORA[pedida][0]}, do Fazer Agora: "
                       f"{resultado}.")
            if acao != "saude" and saude_pedida_pela_notificacao(agora):
                _ler_saude_junto(d, agora)
            return resultado
        finally:
            # Só a rodada que tocou no celular pode ter deixado um vídeo aberto.
            if d.acoes:
                deixar_sem_video(d, agora)
                # A versão da Shopee e do Flow, só lendo, no registro quando muda: a falha logo depois de uma
                # atualização fica ligada a ela (pedido do Rafael de 19/12/2026, DECISOES.md, Trabalho com o Claude).
                try:
                    celular_robo.anotar_as_versoes_dos_apps(d, agora)
                except Exception as e:
                    logger.warning(f"⚠️ [Robô Shopee Vídeo] Versões dos apps não lidas: {type(e).__name__}")
            faxina_dos_arquivos(d)


# Vídeo deixado aberto no celular do robô roda em laço, e cada volta pode contar como uma
# visualização a mais: no vídeo do Rafael das 16:31 de 02/11, o vídeo que o robô postou às 15:59
# ainda rodava no Motorola meia hora depois (o link do post é copiado com o vídeo aberto), e o feed
# fica no vídeo do outro criador. No fim de cada rodada que mexeu no celular, o robô volta à barra
# de baixo do app e abre o Eu, onde nenhum vídeo toca. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
PROCESSO_DO_FIM_DA_RODADA = "celular no fim da rodada"


def deixar_sem_video(d, agora=None):
    """
    No fim da rodada, o app no Eu (a barra de baixo, sem vídeo tocando). Na Verificação não toca
    em nada; o que falha fica no registro e no log, e nunca muda o resultado da rodada.
    """
    try:
        voltar(d, "Eu")
        tocar(d, "Eu", 3)
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIM_DA_RODADA, "no Eu", ok=True, agora=agora)
        # O app respondeu até o fim: a tela estava livre (P203 1).
        _tela_de_volta(agora)
    except Verificacao:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIM_DA_RODADA, "parado na Verificação", ok=None,
                                     agora=agora)
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] O celular não voltou ao Eu no fim da rodada: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO_DO_FIM_DA_RODADA, "não voltou ao Eu", type(e).__name__,
                                     ok=False, agora=agora)


def _agir(d, acao, ident, preparar, config, agora, pedido=False, comeco=None, de=None, so_a_saude=False):
    """
    A ação da rodada no celular, já dentro da trava, com o que fazer quando ela para.
    pedido=True: o Rafael pediu a Saúde do Vídeo pelo botão Gerar Apelação ⚖️ e espera a resposta.
    comeco: o time.monotonic() do começo da rodada (preparar_o_pedido). de: a origem do Preparar 1 Agora ⚡ (P243).
    so_a_saude=True: a Saúde do dia no curso: das leituras de passagem, só as visualizações do Perfil (P348 2 e P457 1:
    o celular volta logo ao curso).
    """
    # O rascunho entra no histórico pelo preparar_rascunho, que sabe qual vídeo tentou.
    produto = ", ".join((pegar(ident) or {}).get("produtos") or []) if ident else ""
    try:
        if acao == "treino":
            resultado = treinar(d, agora)
            registrar_tentativa("treino", "treino ok" if "OK" in resultado else "treino parou",
                                "" if "OK" in resultado else resultado, agora=agora)
            return resultado
        if acao == "saude":
            novas, total, pontos = ler_saude(d, agora)
            resultado = f"saúde lida: {total} punição(ões) em 30 dias, {novas} nova(s)"
            registrar_tentativa("saude", "saúde lida", agora=agora)
            if pedido:
                avisar(f"🩺 Robô da Shopee Vídeo: li a Saúde do Vídeo. Pontos de penalidade: "
                       f"{'?' if pontos is None else pontos}. Punições nos últimos 30 dias: {total}; "
                       f"{novas} nova(s)" + (" (cada uma com o aviso aqui: recorrida por mim ou, se não deu, com "
                                             "o texto para você colar)." if novas else ".")
                       + "\n\nTudo em Relatório Geral 📊 → Saúde da Shopee Vídeo 🩺.")
            # De passagem, as visualizações dos vídeos na grade do Perfil (P76), também na Saúde do dia no curso, com
            # os vídeos que o Rafael posta à mão (P457 1).
            _anotar_visualizacoes_junto(d, agora, no_curso=so_a_saude)
            # E, uma vez por dia, o cupom do vídeo em Meus Cupons (P313 1), a lista dos mais vendidos da semana (P324
            # 1) e as campanhas de afiliados (P359 1). Na Saúde do dia no curso, não: o celular volta ao curso (P348 2).
            if not so_a_saude:
                _ler_o_cupom_do_dia_junto(d, agora)
                _ler_os_mais_vendidos_junto(d, agora)
                _ler_as_campanhas_junto(d, agora)
            # A vitrine do afiliado, uma vez por dia, também na Saúde do dia no curso (P406 1).
            _atualizar_a_vitrine_junto(d, agora, no_curso=so_a_saude)
            _anotar_o_total_junto(d, agora)
            # E, de 3 em 3 dias, as lojas das Ofertas Exclusivas, também na Saúde do dia no curso (menos de 1 min).
            _ler_as_exclusivas_junto(d, agora)
            # E, uma vez por semana, os cliques nos links dele, no site do afiliado (uns 2 min).
            _ler_os_cliques_junto(d, agora)
            return resultado
        if acao == "descurtir":
            # A lista só fica limpa se este descurtir chegar ao fim (P27).
            if not na_hora_do_descurtir(agora):
                _contar_limpeza_fora_da_hora(agora)
            gravar_estado(descurtir_em=_momento(agora), descurtir_continuar=False, favoritos_limpos=False)
            resultado = descurtir_tudo(d, agora)
            registrar_tentativa("descurtir", "descurtido", agora=agora)
            return resultado
        if acao == "responder":
            # A continuação da leitura que parou no limite da rodada não é uma leitura a mais (P161 1).
            if not ler_estado().get("respostas_continuar"):
                contar_leitura(agora)
            gravar_estado(respostas_continuar=False)
            resultado = responder_comentarios(d, agora)
            # Depois das respostas da leitura, o vídeo que viraliza vai para os fixados do Perfil (P263 1).
            fixado = fixar_o_que_viraliza(d, agora)
            return f"{resultado}; {fixado}" if fixado else resultado
        if acao == "feed":
            return interagir_no_feed(d, agora)
        if acao == "live":
            return comentar_numa_live(d, agora)
        if acao == "destaques":
            return contar_os_destaques(d, config, agora)
        if acao in ("comentar_post", "post_antigo"):
            rascunho = pegar(ident)
            if acao == "comentar_post" and rascunho and not rascunho["link_post"] and rascunho["busca_do_link"]:
                return buscar_o_link_de_novo(d, rascunho, agora)
            if not rascunho or not rascunho["link_post"]:
                return f"{acao}: o post não está mais no banco"
            if acao == "post_antigo":
                return comentar_post_antigo(d, rascunho, agora)
            return f"comentário no post: {tentar_o_comentario_do_post(d, rascunho, agora)}"
        if acao == "apagar":
            resultado = apagar_do_app(d, pegar(ident))
            registrar_tentativa("apagar", "apagado", produto=produto, agora=agora)
            return resultado
        if acao == "postar":
            resultado = publicar(d, pegar(ident), agora)
            registrar_tentativa("postar", "postado", produto=produto, agora=agora)
            return resultado
        if acao == "refazer":
            resultado = refazer_no_app(d, pegar(ident), agora)
            registrar_tentativa("refazer", "refeito", produto=produto, agora=agora)
            return resultado
        if acao == "video_ia":
            return fazer_o_video_de_ia(d, config, agora)
        if not preparar:
            _em_preparo(config, agora, True)
        try:
            resultado = (preparar_o_pedido(d, config, agora, comeco, de=de) if preparar
                         else preparar_rascunho(d, config, agora))
        finally:
            if not preparar:
                _em_preparo(config, agora, False)
        if resultado == "rascunho salvo" or isinstance(resultado, JaAvisado):
            return resultado
        _repetir_depois(acao, preparar, config, agora)
        _avisar_que_nao_saiu(acao, preparar, config, agora)
        return _resposta(preparar, resultado)
    except Suspensa as e:
        resultado = _suspender(e, acao, preparar, produto, agora)
        # A punição que levou à suspensão ganha o texto do recurso na mesma rodada.
        _ler_saude_junto(d, agora)
        return resultado
    except Verificacao:
        logger.warning("⚠️ [Robô Shopee Vídeo] Verificação da Shopee na tela: parado.")
        if acao != "rascunho":
            _guardar_caso(d, acao, "verificação", "verificação da Shopee na tela", ident=ident, agora=agora)
            registrar_tentativa(acao, "verificação", "verificação da Shopee na tela", produto, agora)
        av.abrir_tela(celular=True, verificacao=True)
        return f"{acao}: verificação na tela; parado"
    except Parada as e:
        if acao != "rascunho" and not e.caso_guardado:
            _guardar_caso(d, acao, "parou", e.motivo, ident=ident, agora=agora)
        verificacao = False
        if acao != "rascunho":
            # Com o caso já guardado com a tela da falha: a página em branco do app sem memória fecha
            # e reabre a Shopee (P215 1); a do rascunho já foi no preparar_rascunho.
            try:
                reabrir_o_app_antigo_ou_sem_memoria(d, e.motivo)
            except Verificacao:
                verificacao = True
        if acao == "postar":
            _nao_saiu_o_post(ident, e.motivo, pedido, agora)
        elif acao == "refazer":
            _nao_saiu_o_refazer(ident, e.motivo)
        elif acao == "apagar":
            # Não insiste: o Rafael decide de novo pelo botão.
            atualizar(ident, estado="rascunho", postar_em=None, motivo=e.motivo)
            avisar(f"⚠️ Robô da Shopee Vídeo: não consegui apagar o rascunho ({e.motivo}). Não toquei em mais "
                   "nada; ele voltou para Rascunhos do Robô 📝.")
        if acao != "rascunho":
            registrar_tentativa(acao, "parou", e.motivo, produto, agora)
        if acao == "saude" and pedido:
            avisar(f"⚠️ Robô da Shopee Vídeo: não consegui ler a Saúde do Vídeo ({e.motivo}). Toque de novo em "
                   "Gerar Apelação ⚖️ daqui a pouco.")
        _limpeza_de_novo(acao)
        _repetir_depois(acao, preparar, config, agora, getattr(e, "id_video", None), e.do_video)
        _avisar_que_nao_saiu(acao, preparar, config, agora)
        if verificacao:
            logger.warning("⚠️ [Robô Shopee Vídeo] Verificação da Shopee na tela depois de reabrir o app: parado.")
            av.abrir_tela(celular=True, verificacao=True)
            return f"{acao}: verificação na tela; parado"
        return _resposta(preparar, f"{acao}: parado ({e.motivo})")
    except Exception as e:
        # Erro que ninguém previu: a rodada termina com o tipo dele, e o celular fica
        # para a próxima rodada voltar ao início.
        logger.exception(f"❌ [Robô Shopee Vídeo] Erro na rodada ({acao}): {type(e).__name__}")
        if acao != "rascunho":
            _guardar_caso(d, acao, "erro", f"erro inesperado ({type(e).__name__})", ident=ident, agora=agora)
            registrar_tentativa(acao, "erro", f"erro inesperado ({type(e).__name__})", produto, agora)
        if acao == "postar":
            _nao_saiu_o_post(ident, f"erro inesperado ({type(e).__name__})", pedido, agora)
        elif acao == "refazer":
            _nao_saiu_o_refazer(ident, f"erro inesperado ({type(e).__name__})")
        _limpeza_de_novo(acao)
        _repetir_depois(acao, preparar, config, agora, getattr(e, "id_video", None))
        _avisar_que_nao_saiu(acao, preparar, config, agora)
        return _resposta(preparar, f"{acao}: erro {type(e).__name__}")


def _limpeza_de_novo(acao):
    """
    A limpeza das 4h que parou no meio (a tela que não abriu, o app travado, um erro) tenta de
    novo na rodada seguinte, ainda na hora dela, como a que passou das voltas: sem isso, ela só
    voltava no dia seguinte, e as curtidas acumulavam em Meus favoritos (vídeo do Rafael das 20:17
    de 02/11: DECISOES.md, Shopee Vídeo).
    """
    if acao == "descurtir":
        gravar_estado(descurtir_continuar=True)


# O aprovado que não sai na hora de postar (a tela que não carregou, o app travado) continua
# aprovado: o robô tenta de novo nas rodadas seguintes, conferindo tudo antes de tocar em
# Postar, e só depois de TENTATIVAS_DE_POSTAR vezes ele volta para o Rafael aprovar de novo.
# Escolha do Rafael (30/10, P99): DECISOES.md, Shopee Vídeo.
TENTATIVAS_DE_POSTAR = 3


# O Postar Agora 🚀 (Aprovados para Postar ⏳): o aprovado vai ao ar na hora, a qualquer hora e sem
# esperar os 30 min do último post; o que não sai continua aprovado, sem gastar nenhuma das
# TENTATIVAS_DE_POSTAR das rodadas. Escolha do Rafael (03/11, P138): DECISOES.md, Shopee Vídeo.
PROCESSO_DO_POSTAR_AGORA = "postar agora"


def _nao_saiu_o_post(ident, motivo, pedido=False, agora=None):
    """
    Conta a vez em que o aprovado não saiu e avisa: tenta de novo, ou volta para o Rafael na última; o aprovado
    sozinho, com a aprovação ainda desligada, é recusado sozinho na última (P254 3). O pedido no Postar Agora 🚀
    não conta: o aprovado fica como estava.
    """
    if pedido:
        # Volta para Aprovados para Postar ⏳ (postando_agora).
        atualizar(ident, motivo=motivo, postar_agora_em=None)
        avisar(f"⚠️ Robô da Shopee Vídeo: não consegui postar agora o rascunho que você pediu ({motivo}). Não "
               "toquei em mais nada. Ele continua aprovado, em Aprovados para Postar ⏳: vai ao ar na hora "
               "marcada, ou toque de novo em Postar Agora 🚀.")
        return
    rascunho = pegar(ident) or {}
    falhas = int(rascunho.get("falhas_ao_postar") or 0) + 1
    if falhas < TENTATIVAS_DE_POSTAR:
        atualizar(ident, falhas_ao_postar=str(falhas), motivo=motivo)
        avisar(f"⚠️ Robô da Shopee Vídeo: não consegui postar o rascunho aprovado ({motivo}). Não toquei em mais "
               f"nada. Ele continua aprovado: tento de novo na próxima rodada (tentativa {falhas + 1} de "
               f"{TENTATIVAS_DE_POSTAR}).")
        return
    if rascunho.get("aprovado_por") == APROVADO_PELO_ROBO and not aprovacao_ligada():
        _recusar_o_aprovado_sozinho(ident, motivo, agora)
        return
    atualizar(ident, estado="rascunho", postar_em=None, falhas_ao_postar="0", motivo=motivo)
    avisar(f"⚠️ Robô da Shopee Vídeo: tentei postar o rascunho aprovado {TENTATIVAS_DE_POSTAR} vezes e não "
           f"consegui (da última vez: {motivo}). Não toquei em mais nada; ele voltou para Rascunhos do Robô 📝 "
           "para você decidir de novo.")


def _recusar_o_aprovado_sozinho(ident, motivo, agora=None):
    """
    O aprovado sozinho que não foi ao ar em TENTATIVAS_DE_POSTAR tentativas, com a aprovação desligada: o robô o
    recusa sozinho, como no Recusar do Rafael (sai do celular numa das próximas rodadas, e o de hoje abre mais um
    horário hoje, repor_o_recusado, P235 1). Escolha do Rafael (P254 3): DECISOES.md, Shopee Vídeo.
    """
    atualizar(ident, postar_em=None, falhas_ao_postar="0", motivo=motivo)
    novo, sem_repor = recusar(ident, agora)
    registro_processos.registrar(REGISTRO, PROCESSO_DA_APROVACAO, "recusado sozinho",
                                 f"{TENTATIVAS_DE_POSTAR} tentativas de post sem sair", ok=None)
    if novo:
        no_lugar = f" Ele era de hoje: no lugar dele, faço outro rascunho hoje, com outro vídeo, a partir das {novo}."
    elif sem_repor == RECUSADO_SEM_ESPACO:
        no_lugar = " Hoje não cabe outro rascunho no lugar dele no Horário do Robô."
    else:
        no_lugar = " Ele era de outro dia: só o de hoje ganha outro no lugar."
    avisar(f"⚠️ Robô da Shopee Vídeo: tentei postar {TENTATIVAS_DE_POSTAR} vezes o rascunho que aprovei sozinho e não "
           f"consegui (da última vez: {motivo}). Como a aprovação está desligada, recusei ele sozinho: sai do celular "
           f"numa das próximas rodadas e não vai ao ar.{no_lugar}")


def _nao_saiu_o_refazer(ident, motivo):
    """
    O rascunho editado que não foi refeito no app (P192 1): a versão de antes continua no celular, sem mudança.
    Tenta de novo nas rodadas seguintes, até TENTATIVAS_DE_POSTAR vezes; depois volta para o Rafael, com a nova
    versão guardada (ele aprova de novo ou fica com o vídeo de antes).
    """
    rascunho = pegar(ident)
    if not rascunho or rascunho["estado"] != "refazer":
        return
    falhas = int(rascunho.get("falhas_ao_postar") or 0) + 1
    if falhas < TENTATIVAS_DE_POSTAR:
        atualizar(ident, falhas_ao_postar=str(falhas), motivo=motivo)
        avisar(f"⚠️ Robô da Shopee Vídeo: não consegui refazer no celular o rascunho que você editou ({motivo}). O "
               "de antes continua no celular, sem mudança. Tento de novo na próxima rodada (tentativa "
               f"{falhas + 1} de {TENTATIVAS_DE_POSTAR}).")
        return
    atualizar(ident, estado="rascunho", aprovado_em=None, falhas_ao_postar="0", motivo=motivo)
    avisar(f"⚠️ Robô da Shopee Vídeo: tentei {TENTATIVAS_DE_POSTAR} vezes refazer no celular o rascunho que você "
           f"editou e não consegui (da última vez: {motivo}). O de antes continua no celular. Ele voltou para "
           "Rascunhos do Robô 📝 com a nova versão guardada: aprove de novo para eu tentar outra vez, ou fique com "
           "o vídeo de antes.")


def _suspender(e, acao, preparar, produto="", agora=None):
    """
    A conta está suspensa: guarda até quando e avisa o Rafael uma vez. O aprovado continua
    aprovado e sai depois da suspensão (fim_da_suspensao); o rascunho do plano não gasta
    tentativa nem manda o aviso de que não saiu. Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    ate = quando_acaba(e.ate)
    logger.warning(f"⛔ [Robô Shopee Vídeo] Conta suspensa pela Shopee até {ate}: robô e assistente em espera.")
    if acao != "rascunho":
        registrar_tentativa(acao, "suspensa", str(e), produto, agora)
    if guardar_suspensao(e.ate):
        avisar_suspensao(e.ate)
    elif preparar:
        _resposta(preparar, str(e))
    return str(e)


def avisar_suspensao(ate):
    """O aviso, uma vez por suspensão, de que robô e assistente esperam até o fim dela."""
    avisar(f"⛔ Robô da Shopee Vídeo: a Shopee suspendeu a sua conta de Shopee Vídeo até {quando_acaba(ate)} (o aviso "
           "está nas Notificações e na Saúde do Vídeo do app da Shopee).\n\n"
           "Até lá o robô não prepara nem posta (o Postar vídeo fica fechado), o modo assistente espera, e não "
           "chegam avisos de rascunho que não saiu. Os rascunhos aprovados ficam guardados e saem depois, "
           "espalhados. O resto continua no horário de sempre: a limpeza dos favoritos às 4h, as respostas aos "
           "comentários, o feed e a Saúde do Vídeo (com o celular fora da tomada, o robô só pula, sem avisar).\n\n"
           "Quando a suspensão acabar, os dois voltam sozinhos e eu aviso aqui. Se quiser que o robô continue "
           "pausado depois, toque em Shopee Vídeo 🎬 → Robô Automático 🤖 → Pausar Postagem ⏸️.")


def _ler_saude_junto(d, agora=None):
    """A Saúde do Vídeo lida no fim de outra ação (suspensão achada, aviso de penalidade): erro não derruba a rodada."""
    try:
        ler_saude(d, agora)
    except (Parada, Verificacao) as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Não li a Saúde do Vídeo: {ps.mascarar(getattr(e, 'motivo', ''))}")
    except Exception as e:
        logger.warning(f"⚠️ [Robô Shopee Vídeo] Erro ao ler a Saúde do Vídeo: {type(e).__name__}")


def _avisar_que_nao_saiu(acao, preparar, config, agora=None):
    """
    O rascunho do plano que não saiu ganha um aviso no privado, com o passo e a próxima
    tentativa. O Preparar 1 Agora já responde pelo _resposta. Decisão do Rafael:
    DECISOES.md, Shopee Vídeo.
    """
    if acao == "rascunho" and not preparar:
        avisar(aviso_rascunho_nao_saiu(config, agora))


def _repetir_depois(acao, preparar, config, agora=None, video=None, do_video=False):
    """
    Rascunho do plano que não deu certo volta na rodada seguinte (marcar_para_repetir: 3
    tentativas por vídeo, até VIDEOS_POR_HORARIO vídeos). O Preparar 1 Agora não volta numa
    rodada seguinte: no mesmo toque ele já passou aos próximos vídeos (preparar_o_pedido, P133).
    A Verificação da Shopee não passa por aqui: ela para tudo. Decisão do Rafael: DECISOES.md,
    Shopee Vídeo.
    """
    if acao == "rascunho" and not preparar:
        marcar_para_repetir(config, agora, video, do_video)


def _resposta(preparar, resultado, postar=False):
    """
    No Preparar 1 Agora e no Postar Agora 🚀 o Rafael espera a resposta: o que impediu vai
    também no privado.
    """
    if preparar:
        avisar(f"⚠️ Robô da Shopee Vídeo: não preparei o rascunho que você pediu ({resultado}).")
    elif postar:
        avisar(f"⚠️ Robô da Shopee Vídeo: não postei agora o rascunho que você pediu ({resultado}). Se ele "
               "continua aprovado, ele volta para Aprovados para Postar ⏳: vai ao ar na hora marcada, ou toque de "
               "novo em Postar Agora 🚀.")
    return resultado


def _primeiro_quadro(arquivo):
    """O 1º quadro do vídeo (a capa que o app usa na grade) num PNG ao lado dos rascunhos; None quando não sai."""
    if not arquivo or not os.path.exists(arquivo):
        return None
    destino = os.path.join(PASTA_RASCUNHOS, "capa_para_conferir.png")
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", arquivo, "-frames:v", "1", destino],
                       capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return destino if os.path.exists(destino) else None


def print_do_rascunho(desde=None):
    """
    Manda no privado do Rafael o print da tela final do rascunho mais novo esperando a aprovação,
    feito desde `desde` ("AAAA-MM-DD HH:MM"), e o 1º quadro do vídeo dele, a capa que vai para a
    grade: para conferir a capa sem abrir Rascunhos do Robô 📝 (pedido do Rafael, 02/11). Não mexe
    no celular. Devolve o que aconteceu numa frase só com o horário (vai no log do avisar.yml).
    """
    rascunhos = [r for r in listar("rascunho") if not desde or (r["criado_em"] or "") >= desde]
    if not rascunhos:
        return "nenhum rascunho esperando a aprovação" + (f" feito desde {desde[11:16]}" if desde else "")
    rascunho = rascunhos[-1]
    hora = (rascunho["criado_em"] or "")[11:16]
    fotos = 0
    if rascunho["print"] and os.path.exists(rascunho["print"]):
        fotos += bool(avisar_foto(rascunho["print"], f"🖼️ Rascunho das {hora}: o print da tela final, com a capa como o "
                                                     "app mostra. Ele espera a sua aprovação em Rascunhos do Robô 📝."))
    quadro = _primeiro_quadro(rascunho["arquivo"])
    if quadro:
        try:
            fotos += bool(avisar_foto(quadro, f"🖼️ Rascunho das {hora}: o 1º quadro do vídeo, a capa que vai para a "
                                              "grade do perfil."))
        finally:
            os.remove(quadro)
    return f"rascunho das {hora}: {fotos} foto(s) mandada(s)"


def main(argumentos):
    logging.basicConfig(level=os.getenv("NIVEL_LOG", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
    if argumentos[:1] == ["recurso-amostra"]:
        logging.disable(logging.CRITICAL)
        return amostra_do_recurso()
    if "--print-do-rascunho" in argumentos:
        resto = argumentos[argumentos.index("--print-do-rascunho") + 1:]
        print(print_do_rascunho(resto[0].replace("T", " ") if resto and resto[0].strip() else None))
        return 0
    treino, preparar, saude = "--treino" in argumentos, "--preparar" in argumentos, "--saude" in argumentos
    fazer, saude_no_curso = "--fazer" in argumentos, "--saude-no-curso" in argumentos
    # De onde vem o vídeo do Preparar 1 Agora ⚡ (P243): --de aleatorio, fonte ou ia.
    de = None
    if "--de" in argumentos:
        resto = argumentos[argumentos.index("--de") + 1:]
        if not preparar or not resto or resto[0] not in ORIGENS_DO_PEDIDO:
            print(__doc__)
            return 2
        de = resto[0]
    postar = None
    if "--postar" in argumentos:
        resto = argumentos[argumentos.index("--postar") + 1:]
        if not resto or not resto[0].isdigit():
            print(__doc__)
            return 2
        postar = int(resto[0])
    if (not treino and not preparar and not saude and not saude_no_curso and not fazer and postar is None
            and "--rodada" not in argumentos):
        print(__doc__)
        return 2
    resultado = rodada(treino=treino, preparar=preparar, saude=saude, postar=postar, fazer=fazer, de=de,
                       saude_no_curso=saude_no_curso)
    logger.info(f"🤖 [Robô Shopee Vídeo] {resultado}.")
    # O resultado fica no banco com o texto mascarado (sem nome de produto), para o
    # diagnóstico do servidor, que é público, mostrar como foi a última rodada.
    gravar_estado(ultima_rodada=ps.mascarar(resultado), ultima_rodada_em=_momento())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
