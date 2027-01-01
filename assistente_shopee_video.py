"""
Modo assistente da Shopee Vídeo: prepara cada postagem e manda no privado do Rafael,
que posta pelo próprio celular. Usado pelo painel_shopee_video (bot_mestre).

Para cada vídeo:
- o vídeo vem da fonte escolhida no painel (padrão: os Autorais), entre os próximos que
  ainda têm o arquivo e não foram mandados: o de produto que paga e vende mais, como no
  rascunho do robô (na_ordem_do_valor), ou o mais novo, sem a oferta de nenhum;
- a IA (Gemini) assiste ao vídeo com o prompt do Gem "Shopee Vídeo" do Rafael,
  adaptado, e com o resumo das diretrizes (diretrizes_shopee_video.md): devolve o
  título (130 a 150 caracteres, sem marca, com as palavras que o comprador busca no nome
  e nas hashtags; curto, é pedido mais uma vez), o texto do
  comentário e se viu violação. Vídeo com violação não é mandado; o Rafael recebe o motivo;
- os produtos saem do link do post: link de produto vira nome, preço e comissão pela
  API de afiliado; link de vídeo da Shopee Vídeo não diz os produtos, e o Rafael os
  vê no próprio vídeo.
- a IA confere, pela foto do anúncio, que o produto do link é o do vídeo, como nos
  rascunhos do robô (_o_produto_confere); o de outro produto dá lugar ao próximo.

Com a edição dos vídeos ligada no painel do robô (edicao_video), o vídeo vai já editado,
com o Editor 2, como nos rascunhos do robô (o vídeo original, sem cortes, com a foto do
anúncio no começo, a miniatura, a seta e as legendas; se ele não sai, com o Editor 1, sem
legendas), e o que não dá para editar (link de vídeo, sem uma foto só, ou sem a foto na
API) fica de lado: o assistente tenta o próximo na mesma hora, até VIDEOS_POR_ENVIO.
Pedidos do Rafael (25/10, P40): só vídeo editado; (28/10, P50): o Editor 2 aqui também.

Quando mandar: cada dia sorteia quantos vídeos (a faixa do painel) e espalha os
horários pela janela do painel, com um sorteio fixo por dia e mais deles perto da hora em que
o Rafael costuma postar (os Postei ✅, costume_na_janela). A cada volta do agendador,
manda no máximo um vídeo, e só se um horário já passou. Pausado, os horários que
passam são pulados, para não sair tudo de uma vez ao retomar.

Cada mensagem traz o botão Postei ✅, que o Rafael toca depois de postar. O vídeo mandado com
o robô pausado sozinho, sem o celular (cobrindo), conta no plano do dia do robô: na volta,
ele prepara só o que falta para fechá-lo (P156 1).

O robô nunca posta, curte nem comenta na Shopee (diretriz 9.1.1).
Decisão do Rafael: DECISOES.md, Shopee Vídeo.
"""
import asyncio
import bisect
import contextlib
import difflib
import hashlib
import html
import itertools
import json
import logging
import os
import random
import re
import shutil
import tempfile
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import aiohttp

import api_gemini
import api_shopee
import apelacoes_shopee_video as apelacoes
import caderno_da_edicao
import cena_da_frase
import db
import defeitos_da_origem
import destaques_shopee_video as destaques
import edicao_claude
import epocas
import etiquetas_dos_links
import espera_do_claude as espera
import estrela_da_ia
import gaveta_dos_amigos as gaveta
import legendas
import narracao_shopee_video as narracao
import pack_de_videos
import pedidos_do_canal
import precos_vistos
import promessas
import registro_processos
import separacao_shopee_video as separacao
import texto_do_criador
import vendas as vendas_dele
import videos
import videos_dos_campeoes
import visualizacoes_shopee_video as visualizacoes
from fuso import fuso_horario

logger = logging.getLogger("ShopeeVideo")

CHAVE_DIA = "shopee_video_dia"
ARQUIVO_DIRETRIZES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "diretrizes_shopee_video.md")
TITULO_MIN, TITULO_MAX = 130, 150
# Os avisos que a Shopee exige em vídeo de bebida alcoólica (e-mail de 26/10/2026): na capa,
# que é a foto do produto no começo do vídeo editado (edicao_video), e no fim do título, que
# no app é a legenda. O aviso falado fica faltando. Escolha do Rafael (P43): DECISOES.md,
# Shopee Vídeo.
AVISOS_DE_ALCOOL = ("Produto destinado a adultos", "Consumo proibido para menores de 18 anos", "Beba com moderação")
TEXTO_DOS_AVISOS = ". ".join(AVISOS_DE_ALCOOL) + "."
SEM_AVISOS = "vídeo de lado: bebida alcoólica só vai com os avisos na capa, e a edição não saiu"
# A bebida alcoólica fica em espera: a página oficial das Diretrizes da Comunidade Shopee Vídeo
# (Central de Ajuda, lida em 31/10/2026) ainda proíbe vendê-la ou divulgá-la, e só o e-mail de
# 26/10 a liberou com os avisos. Enquanto a página não trouxer a regra nova, o robô e o modo
# assistente deixam de lado todo vídeo de bebida alcoólica; o Claude confere a página toda
# segunda e, quando ela mudar, volta isto a False (os avisos da P43 seguem prontos). Escolha
# do Rafael (31/10, P111): DECISOES.md, Shopee Vídeo.
BEBIDA_EM_ESPERA = True
MOTIVO_BEBIDA_EM_ESPERA = ("bebida alcoólica em espera: a página oficial das diretrizes da Shopee Vídeo ainda "
                           "proíbe divulgá-la (P111)")
SEM_BEBIDA = "vídeo de lado: bebida alcoólica em espera (a página oficial ainda proíbe)"


def bebida_em_espera(textos):
    """Se o vídeo é de bebida alcoólica (a IA disse) e a bebida está em espera (BEBIDA_EM_ESPERA)."""
    return bool(BEBIDA_EM_ESPERA and textos and textos.get("bebida_alcoolica") is True)
URL_API = "https://open-api.affiliate.shopee.com.br/graphql"
LINK_DO_POST = re.compile(r"https?://[^\s<>\"]*shopee[^\s<>\"]*")
EXTENSOES_DE_IMAGEM = (".jpg", ".jpeg", ".png", ".webp", ".gif")

# De onde o assistente pode puxar os vídeos: filas que guardam o arquivo e o link do
# produto. Os Parceiros ficam de fora: os vídeos são deles.
FONTES = {
    "autorais": "Autorais 🎥",
    "viral": "Viral (Espião) 🕵️",
    "principal": "Canal Afiliados 📺",
    "publico": "Grupo Público 📬",
}
FONTE_PADRAO = "autorais"
# Com a edição ligada, quantos vídeos o assistente tenta numa vez até achar um que sai
# editado; e a frase do resultado do que fica de lado por isso.
VIDEOS_POR_ENVIO = 5
# Os segundos a mais que a nitidez de um vídeo fraco da fonte pode levar (nitidez_do_video): o do horário é preparado 1 h antes, e o
# Claude ainda o edita (espera_do_claude.ADIANTO); o da gaveta do grupo não tem hora.
CALMA_DO_HORARIO, CALMA_DA_GAVETA = 15 * 60, 40 * 60
SEM_EDICAO = "vídeo de lado: a edição não saiu (só vídeo editado vai)"
# O link que não diz o produto (link de vídeo do Ver Produtos, ou produto sem oferta): sem o
# celular, o assistente não tem a foto do anúncio para a edição. Fica de lado, como o que não
# sai editado, mas não é falha: o robô, com o celular, acha os produtos do Ver Produtos.
SEM_PRODUTO_NO_LINK = "vídeo de lado: o link não diz o produto (link de vídeo ou sem oferta), sem a foto para a edição"
# O produto que foi ao ar há menos de 7 dias, ou que vai, ainda não volta: o do vídeo, pelo número do anúncio,
# conferido como o robô confere (os rascunhos dele que esperam a aprovação e os aprovados, os postados nos últimos 7
# dias e os vídeos daqui marcados com Postei ✅ nesses dias). Fica de lado, sem gastar a edição nem a IA, e vai o
# próximo da fonte. Passados os 7 dias, o produto volta em outro vídeo; o mesmo vídeo, nunca (MESMO_VIDEO). O campeão,
# que vendeu pelos vídeos do Rafael, volta antes, como no robô (robo_shopee_video.campeoes_de_volta). Escolhas do
# Rafael (06/11, P167 1; 26/11/2026, P307; 28/11/2026, P323 1): DECISOES.md, Shopee Vídeo.
JA_POSTADO = "vídeo de lado: o produto já foi postado há menos de 7 dias (pelo robô ou marcado com Postei ✅)"
# O vídeo que o robô ou o assistente já usou fica de lado, também noutro arquivo (a assinatura da imagem,
# videos.assinatura_do_video), aqui e no grupo dos amigos (cada vídeo vai a uma pessoa só) (P307).
MESMO_VIDEO = "vídeo de lado: o mesmo vídeo já foi usado (pelo robô ou pelo assistente)"
# O vídeo que, com a capa da edição, não cabe no tempo da Shopee Vídeo (videos.TEMPO_NA_SHOPEE_VIDEO): o app corta o que
# passa de 1 minuto, com a chamada do fim (22/12/2026). DECISOES.md, Shopee Vídeo.
FORA_DO_TEMPO = "vídeo de lado: fora do tempo da Shopee Vídeo (de 3 segundos a 1 minuto)"
# O vídeo que já vem da origem com dois defeitos ou mais (defeitos_da_origem) é pulado, e o de imagem muito fraca fica na fonte quando o
# pedido é para já: a nitidez dele leva minutos. Pedido do Rafael (27/12/2026, 22h36: "eu pularia e não usaria esse vídeo"):
# DECISOES.md, Shopee Vídeo.
COM_DEFEITOS = "vídeo de lado: já vem da origem cheio de defeitos"
SEM_TEMPO_PARA_A_IMAGEM = "vídeo deixado na fonte: a imagem é muito fraca, e não dá tempo de refazer"
# O produto do link é conferido com o vídeo pela foto do anúncio, como o robô confere os rascunhos dele (P13 e P19): em
# 03/11/2026, 4 punições no mesmo dia deixaram as visualizações de cada vídeo em um terço, e quem posta agora é o
# Rafael. Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Shopee Vídeo.
OUTRO_PRODUTO = "vídeo de lado: o produto do link não é o do vídeo (pela foto do anúncio)"
STATUS_OUTRO_PRODUTO = "outro_produto"
PROCESSO_DA_CONFERENCIA = "conferência da IA (produto × vídeo)"
CONFERIDO = "✅ O produto do link foi conferido com o vídeo.\n"
SEM_CONFERIR = ("⚠️ <b>Confira o produto antes de postar:</b> agora não consegui comparar o link com o vídeo, e produto "
                "diferente vira punição.\n")
SEM_TEXTO_DA_IA = "a IA não gerou o texto; o vídeo foi pulado"
VIOLACAO = "vídeo pulado por possível violação das diretrizes"
# O logo de uma loja, o @ de quem gravou ou a marca de outro app por cima do vídeo dos outros (LOGOS_POR_CIMA, logo_que_tira).
COM_LOGO = "vídeo de lado: tem por cima o logo de uma loja, o @ de outra pessoa ou a marca de outro app"
DETALHE_TROCADO = "vídeo de lado: feito por IA, com um detalhe diferente do anúncio"
# O título que a IA escreve, ou o que ela vê na cena ("mostra"), fala do Natal em janeiro (epocas.festa_fora_da_hora): ninguém mais
# procura. O que o Rafael pede vai.
DE_OUTRA_FESTA = "vídeo de lado: é de uma festa que já passou ou está longe"

PROMPT = """Atue como um especialista em Growth Hacking e Marketing para Shopee. Analise \
detalhadamente o vídeo (produto, estilo e público-alvo) e gere o texto para postar na Shopee Vídeo.

Responda SOMENTE com um JSON, sem nada antes ou depois, neste formato:
{{"violacao": false, "motivo": "", "feito_por_ia": false, "sinal_ia": "", "bebida_alcoolica": false, \
"em_uso": false, "rosto": false, "logo": "", "mostra": "...", "titulo": "...", "comentario": "..."}}

"titulo": o Título do Vídeo, com apenas o nome do produto (sem frase de gancho nem texto \
criativo), seguido de emojis e do máximo possível de hashtags de alta performance e grande \
volume de busca, escolhidas para a visibilidade e a venda deste produto (ex.: Varal de Chão \
Dobrável #varal #varaldechao #organizacao #roupas), nenhuma repetida. O total (título + emojis + hashtags) deve \
ter obrigatoriamente entre {titulo_min} e {titulo_max} caracteres, preenchendo o espaço ao \
máximo sem passar do limite.
{busca_no_titulo}
"comentario": uma Descrição Estratégica para o comentário, para persuadir o cliente e \
impulsionar o vídeo (SEO e copy de vendas), com obrigatoriamente entre 400 e 450 caracteres \
no total (texto + hashtags), terminando com um rodapé de 5 a 10 hashtags complementares \
(cauda longa e sinônimos que não estão no título).

{cupom_no_comentario}É proibido usar, promover ou associar marcas registradas: nada de logotipos, nomes de \
marcas (ex.: Stanley, Apple) ou identidades visuais em nenhuma parte (título, comentário, \
hashtags). Para produto de marca famosa, use termos genéricos (ex.: "Copo Térmico de Inox" \
e #copotermico em vez da marca).

Antes de responder, analise com rigor o vídeo e o texto que você gerou contra as diretrizes \
da Shopee Vídeo abaixo. Se algo violar uma diretriz, responda "violacao": true e diga em \
"motivo", em uma frase curta, qual regra. Se não, "violacao": false e "motivo": "".

"feito_por_ia": true se a imagem do vídeo foi gerada por IA (a cena inteira, o produto ou a pessoa, \
avatar ou apresentador artificial) ou se a voz que narra é sintética. Muito vídeo de produto gerado \
por IA parece filmado: antes de responder, procure nele um destes sinais: peças a mais (a pessoa calça \
o par do tênis e segura um terceiro na mão), mão com dedos errados ou que atravessa o produto, letra ou \
marca que embaralha ou muda de um corte para o outro, objeto que surge, some ou se deforma, parte do \
produto que muda no meio do movimento. Visto um deles, true. Vídeo filmado de verdade, mesmo \
com cortes, filtros, legendas, música ou imagens do anúncio, é false; na dúvida, false. Julgue \
só o vídeo, nunca o nome do produto: produto artificial (planta, flor ou cabelo artificial) num \
vídeo filmado não é conteúdo gerado por IA. Quando for true, diga em "sinal_ia", em uma frase \
curta, o que no vídeo mostra que é IA; senão, "sinal_ia": "".

"bebida_alcoolica": true se o produto vendido no vídeo for bebida alcoólica (cerveja, vinho, \
destilado, licor, drink pronto com álcool); copo, taça, balde de gelo, abridor e outros \
acessórios são false. Bebida alcoólica sozinha não é violação: os avisos obrigatórios da capa e \
da legenda são postos depois, fora do seu texto; é violação só o que continua proibido nas \
diretrizes (menor de idade bebendo, incentivo ao consumo excessivo, glorificar a bebida).

"em_uso": true se o vídeo mostra o produto sendo usado: alguém usando ou demonstrando para que ele \
serve, ou o produto funcionando (ligado, enchendo, cortando, limpando, vestido no corpo). false se \
ele só aparece parado: na mesa ou na prateleira, girando, na embalagem, só sendo mostrado ou em fotos \
do anúncio. Julgue só o que o vídeo mostra; na dúvida, false. Este campo só anota o tipo do vídeo: \
não muda o título nem o comentário.

"rosto": true se o rosto de uma pessoa de verdade aparece de um jeito que dá para reconhecer quem é, em \
qualquer momento do vídeo. false se só aparecem as mãos, o corpo, a pessoa de costas ou com o rosto \
cortado, longe, borrado ou desenhado. Também só anota.

"logo": o que está escrito ou desenhado por cima do vídeo em boa parte dele e não é o produto nem a legenda: \
"loja" (o nome ou o logo de uma loja), "criador" (o @ ou o nome de quem gravou), "app" (a marca d'água de \
outro aplicativo) ou "" (nada disso). A marca impressa no próprio produto não conta. Também só anota.

"mostra": numa frase curta, sem marca, o que o vídeo mostra ou diz do produto: o que ele é, as partes e o que ele faz ali (ex.: \
"ventilador de pé que dobra ao meio, com controle"). Só o que dá para ver ou ouvir. Com enfeite de Natal, de Páscoa ou de outra \
festa na cena, diga de qual (ex.: "impressora de etiquetas entre presentes de Natal"); também só anota.

{produto}Diretrizes da Shopee Vídeo:
{diretrizes}"""

# As palavras do nome do produto e das hashtags do título são as que o comprador digita na busca da Shopee para achar o
# produto, escolhidas pela IA pelo que o vídeo mostra (o nome do post só ajuda a identificar o produto), e as hashtags
# seguem as regras do título: sem marca nem nada do tipo, com o termo genérico. Vale no robô, no modo assistente e no
# grupo dos amigos. Escolha do Rafael (29/11/2026, P341): DECISOES.md, Shopee Vídeo.
BUSCA_NO_TITULO = (
    "\nEscolha as palavras do nome do produto e das hashtags pensando na busca da Shopee, como um especialista em "
    "busca: as palavras certas que o comprador digita para achar este produto (o nome pelo qual ele é mais procurado, "
    "os sinônimos e as buscas mais longas dele), pelo que o vídeo mostra do produto. O nome do post, quando vem, só "
    "ajuda a identificar o produto; as palavras do título são as da busca. No nome e nas hashtags, as regras de "
    "sempre: nada de marca, logo, slogan, personagem, time, filme, desenho, artista ou nome de loja (use o termo "
    "genérico, como abaixo).\n"
    "Cada hashtag é uma busca de quem quer este produto (num vestido longo de festa: #vestidolongo #vestidodefesta "
    "#vestidomadrinha). A que serve para qualquer produto não ajuda ninguém a achar este e fica de fora: #estilo, #elegancia, "
    "#tendencia, #moda, #lookdodia, #praticidade, #utilidades, #oferta, #promocao, #shopee e as parecidas.\n")

# O título não contradiz o produto que vai ligado ao vídeo: em 21/12/2026, dois vestidos longos do anúncio foram com
# "Vestido Midi" e #vestidomidi, e um fatiador de legumes, com "Faca". Quem busca "vestido longo" não acha o vídeo, e o
# título de outro produto é o Produto Irrelevante das diretrizes (item 2). As palavras continuam as da busca, escolhidas
# pela IA (P341): o nome do anúncio só serve para ela conferir, e o comprimento da roupa que ainda sai trocado é
# corrigido aqui (com_o_comprimento_do_anuncio).
# Decisão do Claude pela P449 1 (22/12/2026), em cima da P341: DECISOES.md, Shopee Vídeo.
ANUNCIO_NO_TITULO = (
    "\nO produto que vai ligado ao vídeo é este anúncio da Shopee: \"{anuncio}\". Ele serve só para você conferir: as "
    "palavras do título continuam as da busca, escolhidas por você, sem copiar o nome do anúncio nem a marca, mas nenhuma "
    "delas pode contradizer o anúncio no tipo do produto, no comprimento, no tamanho, na quantidade ou no material. Se "
    "ele diz vestido longo, e você diria midi, ou ele diz fatiador, e você diria faca, vale o que ele diz, também nas "
    "hashtags. A hashtag de um produto parecido que não é este também contradiz: numa piscina de armação, nada de "
    "#piscinainflavel; numa mochila sem rodas, nada de #mochilacomrodinhas.\n")

# Enquanto o cupom do vídeo vale (o frete grátis exclusivo para a compra feita pelo vídeo, sem valor mínimo, que o robô
# lê uma vez por dia em Meus Cupons), o comentário para colar fala dele, sem prometer mais do que ele diz, como o
# comentário de depois do post do robô (P313 1); a chamada do vídeo editado também (edicao_video, cupom). Vale para os
# vídeos do Rafael e os do grupo dos amigos: no comentário curto (comentario_curto) e no do Gem, que vai quando o curto
# não sai. Escolha do Rafael (26/11/2026, P314 1): DECISOES.md, Shopee Vídeo.
CUPOM_NO_COMENTARIO = (
    "Hoje quem compra pelo vídeo pode usar {cupom}: o \"comentario\" fala desse cupom, chamando para comprar pelo "
    "vídeo, sem prometer mais do que ele diz (sem dizer que o frete é grátis para tudo, sempre ou para todos, e sem "
    "valor, desconto, prazo ou estoque). Só o comentário fala do cupom; o título segue como acima.\n\n")
PROCESSO_DO_CUPOM_NO_COMENTARIO = "cupom do vídeo: comentário do assistente"
PROCESSO_DO_CUPOM_NO_GRUPO = "cupom do vídeo: comentário do grupo dos amigos"
# E o preço com o cupom do vídeo com valor e mínimo nesses comentários (P338 1).
PROCESSO_DO_PRECO_NO_COMENTARIO = "cupom do vídeo: preço no comentário do assistente"
PROCESSO_DO_PRECO_NO_GRUPO = "cupom do vídeo: preço no comentário do grupo dos amigos"
# O comentário para colar (o passo 4 da mensagem, no privado do Rafael e no grupo dos amigos) sai no padrão do
# comentário que o robô faz no vídeo depois do post (interacoes.gerar_proprio, P148 2): curto, sem hashtag, chamando
# para comprar, com o cupom do vídeo enquanto ele vale (P314 1) e diferente dos últimos comentários dos vídeos do Rafael
# (os do robô e os daqui). Sem a resposta da IA, vai o comentário do Gem, como antes. O título continua o do Gem.
# Pedido do Rafael (vídeo de 26/11/2026, 20:07): DECISOES.md, Shopee Vídeo.
PROCESSO_DO_COMENTARIO = "assistente: comentário para colar"
PROCESSO_DO_TITULO = "título da IA: o produto do anúncio"
PROCESSO_DA_PROMESSA_NO_TITULO = "título da IA: promessa"
PROCESSO_DAS_HASHTAGS = "título da IA: hashtags"
# O que o vídeo mostra ("mostra" do PROMPT), para o comentário não falar só pelo nome do anúncio: o ventilador de pé de 26/12/2026 ganhou
# "cabe na bolsa", porque o anúncio dizia "portátil de mão". Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
LETRAS_DO_QUE_MOSTRA = 200


# --- Quando mandar ---

def hoje(agora=None):
    return (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d")


def quantos_hoje(config, dia):
    """
    Quantos envios o dia faz: o sorteio na faixa do painel e, com 4 pontos de penalidade ou mais
    na Saúde do Vídeo, a parte dela com o teto da escada, como no robô (P145). Decisão do Rafael:
    DECISOES.md, Shopee Vídeo.
    """
    return apelacoes.quantos_pelos_pontos("shopee_video", dia, config["limite_min"], config["limite_max"], pontos_do_dia(dia))


def pontos_do_dia(dia):
    """Os pontos de penalidade que valem para o plano do dia (os lidos antes do trimestre valem 0)."""
    return apelacoes.pontos_de_agora(agora=datetime.strptime(dia, "%Y-%m-%d").replace(hour=12, tzinfo=fuso_horario))


# Quem posta o vídeo do assistente é o Rafael, e, até 22/12/2026, o que chegava das 17h às 20h ele postava em 11 min, e o
# das 14h às 17h, 3 h depois: os horários do dia continuam espalhados pela janela do painel, com mais deles perto da hora
# em que ele costuma postar, pelos Postei ✅ dos últimos DIAS_DO_COSTUME dias. O vídeo chega ANTES_DO_POSTEI min antes
# (a espera do Claude e a edição). Com menos de POSTEI_DO_COSTUME na janela, ela é dividida por igual.
# Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
DIAS_DO_COSTUME, POSTEI_DO_COSTUME = 28, 5
ANTES_DO_POSTEI = 30                # min
PESO_DO_COSTUME = 0.6               # a parte dos horários que segue o costume; o resto, por igual
PROCESSO_DOS_HORARIOS = "assistente: horários do dia"


def costume_na_janela(inicio, fim, dia):
    """
    O peso de cada minuto da janela (de inicio a fim, em minutos do dia) pela hora em que ele costuma postar, com 1 de
    média; [] sem Postei ✅ que chegue. Só os de antes de dia: o plano do dia não muda no meio dele.
    """
    desde = (datetime.strptime(dia, "%Y-%m-%d") - timedelta(days=DIAS_DO_COSTUME)).strftime("%Y-%m-%d")
    with db.conexao() as con:
        _criar_tabela(con)
        horas = [linha[0][11:16] for linha in con.execute(
            "SELECT postado_em FROM shopee_video_enviados WHERE status = 'enviado' AND COALESCE(amigo, '') = '' "
            "AND postado_em >= ? AND postado_em < ?", (desde, dia))]
    minutos = [int(hora[:2]) * 60 + int(hora[3:5]) - ANTES_DO_POSTEI for hora in horas]
    minutos = [minuto for minuto in minutos if inicio <= minuto < fim]
    if len(minutos) < POSTEI_DO_COSTUME:
        return []
    # Cada Postei ✅ pesa a hora em volta dele, mais no meio (o triângulo de 1 h para cada lado).
    pesos = [sum(max(0.0, 1 - abs(m - postado) / 60) for postado in minutos) for m in range(inicio, fim)]
    media = sum(pesos) / len(pesos)
    return [1 - PESO_DO_COSTUME + PESO_DO_COSTUME * peso / media for peso in pesos]


def planejar(config, dia):
    """
    Horários ("HH:MM") dos envios do dia: a janela dividida em partes iguais ou, com o costume dele
    (costume_na_janela), menores nas horas em que ele mais posta, e um horário sorteado dentro de cada
    parte. Mesmo dia, mesma lista (sorteio fixo).
    """
    quantos = quantos_hoje(config, dia)
    if quantos <= 0:
        return []
    inicio, fim = config["inicio"] * 60, min(config["fim"] * 60, 24 * 60 - 1)
    parte = (fim - inicio) / quantos
    sorteio = random.Random(f"shopee_video:{dia}")
    ate_o_minuto = list(itertools.accumulate(costume_na_janela(inicio, fim, dia)))
    horarios = []
    for i in range(quantos):
        lugar = i * parte + sorteio.uniform(min(5, parte / 3), max(parte - 5, parte * 2 / 3))
        minuto = inicio + (bisect.bisect_left(ate_o_minuto, lugar) if ate_o_minuto else int(lugar))
        horarios.append(f"{minuto // 60:02d}:{minuto % 60:02d}")
    return sorted(horarios)


def estado_do_dia(config, agora=None):
    """
    O plano de hoje ({data, horarios, feitos, pontos}), refeito quando o dia muda ou quando a leitura da Saúde do Vídeo muda
    o degrau dos pontos (P145): os horários que já passaram contam como feitos. DECISOES.md, Shopee Vídeo.
    """
    dia = hoje(agora)
    estado, pontos = db.ler_config(CHAVE_DIA, {}) or {}, pontos_do_dia(dia)
    outro_degrau = (estado.get("data") == dia and estado.get("pontos") is not None
                    and apelacoes.degrau_dos_pontos(estado["pontos"]) != apelacoes.degrau_dos_pontos(pontos))
    if estado.get("data") != dia or outro_degrau:
        estado = {"data": dia, "horarios": planejar(config, dia), "feitos": 0, "pontos": pontos}
        if outro_degrau:
            estado["feitos"] = vencidos(estado, agora)
        db.salvar_config(CHAVE_DIA, estado)
        costume = costume_na_janela(config["inicio"] * 60, min(config["fim"] * 60, 24 * 60 - 1), dia)
        registro_processos.registrar("shopee_video", PROCESSO_DOS_HORARIOS, "perto da hora em que ele posta" if costume
                                     else "por igual na janela",
                                     ("refeito pelos pontos: " if outro_degrau else "") + ", ".join(estado["horarios"]), ok=None)
    return estado


def vencidos(estado, agora=None, adianto=timedelta(0)):
    """Quantos horários do plano já passaram (ou estão a menos de adianto)."""
    agora = agora or datetime.now(fuso_horario)
    ate = agora + adianto
    hora = ate.strftime("%H:%M") if ate.date() == agora.date() else "24:00"
    return sum(1 for h in estado["horarios"] if h <= hora)


def adianto_do_claude(fonte):
    """
    Quanto antes do horário o vídeo automático do Rafael é preparado: o bastante para ele chegar na hora já com a edição
    do Claude (espera_do_claude.ADIANTO); nada quando o Claude não pode ser chamado ou a edição está desligada.
    """
    return espera.ADIANTO if _edicao_ligada(fonte) and espera.pode_esperar() else timedelta(0)


def decidir_envio(config, agora=None, adianto=timedelta(0)):
    """
    O horário (datetime) do vídeo a preparar agora, se é a hora dele ou falta menos de adianto; None sem nenhum. Marca o
    horário como feito antes de mandar: se o envio falhar, aquele horário fica perdido em vez de repetir em laço.
    Vários horários vencidos de uma vez (robô fora do ar) contam como um só, o último.
    """
    agora = agora or datetime.now(fuso_horario)
    estado = estado_do_dia(config, agora)
    passados = vencidos(estado, agora, adianto)
    if passados <= estado["feitos"]:
        return None
    estado["feitos"] = passados
    db.salvar_config(CHAVE_DIA, estado)
    if config["pausado"]:
        return None
    hora, minuto = estado["horarios"][passados - 1].split(":")
    return agora.replace(hour=int(hora), minute=int(minuto), second=0, microsecond=0)


# --- Qual vídeo ---

# As colunas que vieram depois entram na tabela que já existe no servidor. cobrindo: "1" no vídeo
# mandado enquanto o robô estava pausado sozinho, sem o celular (o assistente cobrindo o robô);
# postado_em: quando o Rafael tocou em Postei ✅ nele (P156 1). item: o número (itemId) do produto do
# vídeo mandado: o robô não repete nos 7 dias o produto que o Rafael postou (P307). amigo: o id do Telegram do amigo
# que recebeu o vídeo no grupo dos amigos (P271 2): o produto não volta para ele (amigos_shopee_video). assinatura: a
# assinatura da imagem do vídeo mandado (videos.assinatura_do_video): o mesmo vídeo não volta, nem noutro arquivo
# (P307). em_uso: se o vídeo mostra o produto em uso ("1") ou parado ("0"), pela IA, no vídeo mandado ao Rafael; vazio
# sem a resposta dela, nos do grupo dos amigos e nos de antes (marca_do_em_uso, P374 1). rosto: do mesmo jeito, se o
# rosto de alguém aparece no vídeo ("1") ou não ("0") (marca_do_rosto). estilo: a edição com que o vídeo foi ao Rafael,
# um dos estilos do servidor, EDICAO_DO_CLAUDE ou AS_DUAS_VERSOES, para a comparação das vendas (vendas.texto_do_estilo).
# capa: a marca da capa dele na grade do Perfil (visualizacoes_shopee_video.marca_do_video), por onde a leitura de cada
# manhã o acha entre os vídeos do Perfil (P457 1): no_ar_em, quando ele foi ao ar, pela 1ª leitura em que apareceu, e
# vistas, as visualizações de cada dia ([[momento, número]]). destaques: quantos vídeos em destaque a página do produto já
# tinha na escolha (destaques_shopee_video); vazia sem a contagem. arquivo_tg e passos: o arquivo do Telegram e os textos do vídeo que
# foi ao Rafael (guardar_o_mandado), com que ele volta em Não Postados 📼 mesmo depois de a conversa apagar a mensagem. cena: a abertura da
# frase do começo (cena_da_frase.CENAS, o nome que o Claude deu à dele ou SEM_A_CENA), para a comparação das visualizações (01/01/2027).
COLUNAS_NOVAS = ("cobrindo", "postado_em", "item", "amigo", "assinatura", "em_uso", "narracao", "rosto", "estilo", "capa",
                 "no_ar_em", "vistas", "trocado_em", "destaques", "reenviado_em", "arquivo_tg", "passos", "cena")
# Quando o Rafael postou o vídeo mandado: o Postei ✅ e, sem ele, a leitura da grade (P457 1).
QUANDO_FOI_AO_AR = "COALESCE(NULLIF(postado_em, ''), NULLIF(no_ar_em, ''), '')"
# Até quantos dias depois de mandado o vídeo ainda é procurado na grade.
DIAS_PARA_ACHAR_NA_GRADE, LEITURAS_DO_VIDEO = 30, 30
# A edição do vídeo mandado, além dos estilos do servidor: a do Claude no lugar dela, ou as duas antes do Postei ✅ (não
# dá para saber qual ele postou).
EDICAO_DO_CLAUDE, EDICAO_DO_CLAUDE_COM_MEMES, AS_DUAS_VERSOES = "claude", "claude_memes", "as_duas"


def _criar_tabela(con):
    con.execute("CREATE TABLE IF NOT EXISTS shopee_video_enviados ("
                "id_unico TEXT PRIMARY KEY, enviado_em TEXT, status TEXT, motivo TEXT)")
    existentes = {linha[1] for linha in con.execute("PRAGMA table_info(shopee_video_enviados)")}
    for coluna in COLUNAS_NOVAS:
        if coluna not in existentes:
            con.execute(f"ALTER TABLE shopee_video_enviados ADD COLUMN {coluna} TEXT")


# Consulta de cada fila em tabela: (SQL, prefixo do id). Os Autorais ficam sem prefixo,
# que foi como os primeiros envios foram registrados; as outras levam o nome da fonte
# para um id não colidir com o de outra fila.
CONSULTAS = {
    "autorais": ("SELECT id_unico, caminho_arquivo, legenda FROM fila_autorais ORDER BY data_captura DESC", ""),
    "principal": ("SELECT id_unico, caminho_video, legenda FROM fila_postagens ORDER BY id DESC", "principal:"),
    "publico": ("SELECT id_unico, caminho_arquivo, legenda FROM fila_publico ORDER BY data_captura DESC", "publico:"),
}


# O arquivo escrito mais que isto depois da captura do clone (os segundos no id dele) é de outro clone.
FOLGA_DO_ARQUIVO_DO_CLONE = 10 * 60


def arquivo_do_proprio_clone(item):
    """
    Se o arquivo do item da fila do Espião é o vídeo dele. O arquivo com o id do clone no nome é
    dele. O de nome antigo ("temp_clone_ (N)", o primeiro nome livre que o Telethon dava) pode ser de
    outro clone: depois que o vídeo de um clone já postado no Viral sai do disco, o próximo baixado
    pegava o nome, e o item antigo, que fica na fila até o fim do dia, apontava para o vídeo novo (o
    robô juntava o link de um vídeo com o arquivo de outro; 07/11, 15:57 e 16:11). O id guarda a hora
    da captura, depois do download: o arquivo escrito bem depois dela é de outro clone.
    """
    caminho, ident = str(item.get("caminho_video") or ""), str(item.get("id") or "")
    if ident and ident in os.path.basename(caminho):
        return True
    try:
        capturado = int(ident.split("_")[1])
        return os.path.getmtime(caminho) <= capturado + FOLGA_DO_ARQUIVO_DO_CLONE
    except (IndexError, ValueError, OSError):
        # Sem a hora no id ou sem o arquivo, não há o que comparar (o que não existe já fica de fora).
        return True


def _candidatos(fonte):
    """(id, arquivo, link, legenda) dos vídeos da fonte, do mais novo para o mais velho."""
    if fonte == "viral":
        fila = (db.ler_config("fila_clonagem", {"fila": []}) or {}).get("fila", [])
        # O que o Espião trouxe do Canal Afiliados é nosso (o vídeo que o robô postou, os posts
        # do Rafael): pegar de volta daria loop. Pedido do Rafael (30/10): DECISOES.md, Shopee Vídeo.
        fila = [item for item in fila if str(item.get("chat_origem")) != pedidos_do_canal.CANAL
                and arquivo_do_proprio_clone(item)]
        # Os do pack que o Rafael comprou entram na mesma escolha (P458 2); o que já foi à fila do Viral saiu da lista dele.
        na_fila = {item.get("id") for item in fila}
        fila += [video for video in pack_de_videos.guardados() if video.get("id") not in na_fila]
        # Os vídeos novos dos produtos que já venderam vão na frente: a escolha só olha os primeiros da fila.
        fila = videos_dos_campeoes.na_frente() + sorted(fila, key=lambda item: item.get("data_captura") or "", reverse=True)
        return [(f"viral:{item.get('id')}", item.get("caminho_video"), item.get("link_original"), "")
                for item in fila]
    sql, prefixo = CONSULTAS[fonte]
    with db.conexao() as con:
        linhas = con.execute(sql).fetchall()
    candidatos = []
    for id_unico, arquivo, legenda in linhas:
        link = LINK_DO_POST.search(legenda or "")
        candidatos.append((f"{prefixo}{id_unico}", arquivo, link.group(0) if link else None, legenda))
    return candidatos


def candidatos_nao_usados(fonte):
    """
    (id, arquivo, link, legenda) dos vídeos da fonte que nem o assistente mandou nem o robô
    automático usou, do mais novo para o mais velho (para o explorar e o investigar_robo).
    """
    with db.conexao() as con:
        _criar_tabela(con)
        usados = {linha[0] for linha in con.execute("SELECT id_unico FROM shopee_video_enviados")}
        try:
            usados |= {linha[0] for linha in con.execute("SELECT id_video FROM shopee_video_rascunhos")}
        except Exception:
            pass    # o robô automático ainda não criou a tabela dele
    return [candidato for candidato in _candidatos(fonte if fonte in FONTES else FONTE_PADRAO)
            if candidato[0] not in usados]


def proximo_video(fonte=FONTE_PADRAO, pular=(), para_outro=False):
    """O vídeo mais novo da fonte que ainda não foi mandado (_proximos_videos); None se não há nenhum."""
    return next(_proximos_videos(fonte, pular, para_outro), None)


def _proximos_videos(fonte=FONTE_PADRAO, pular=(), para_outro=False):
    """
    {"id", "arquivo", "link", "nome"} de cada vídeo da fonte que ainda tem o arquivo e o link
    e não foi mandado, fora o arquivo que o robô já levou ao Canal Afiliados (o loop), do mais
    novo para o mais velho. pular: os ids que quem chama já olhou e deixou para outra pessoa (o
    produto que o amigo já recebeu, amigos_shopee_video) ou passou sem contar nas tentativas
    (SEM_CUSTO, P318 1). para_outro: o vídeo vai (também) a outra pessoa, no grupo dos amigos, e o do pack, o de um
    campeão e o das ofertas exclusivas, que são só para o Rafael postar, ficam de fora (pack_de_videos e videos_dos_campeoes).
    """
    try:
        candidatos = _candidatos(fonte if fonte in FONTES else FONTE_PADRAO)
        with db.conexao() as con:
            _criar_tabela(con)
            mandados = {linha[0] for linha in con.execute("SELECT id_unico FROM shopee_video_enviados")}
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] Não deu para ler a fila ({fonte}): {type(e).__name__}")
        return
    for id_unico, arquivo, link, legenda in candidatos:
        if (id_unico in mandados or id_unico in pular or not arquivo or not link or not os.path.exists(arquivo)
                or arquivo.lower().endswith(EXTENSOES_DE_IMAGEM) or pedidos_do_canal.ja_foi_ao_canal(arquivo)
                or (para_outro and (pack_de_videos.so_do_rafael(id_unico) or videos_dos_campeoes.so_do_rafael(id_unico)))):
            continue
        yield {"id": id_unico, "arquivo": arquivo, "link": link, "nome": legendas.nome_da_legenda(legenda)}


# Com o Motorola só no curso (P448 3), quem posta é o Rafael: o vídeo que ele recebe é escolhido como o do rascunho do
# robô, entre os próximos da fonte, o de produto que paga e vende mais (robo_shopee_video: P194 1, P308 1, P310 1, P324 1
# e P338 1), no lugar do mais novo. O que paga menos que o mínimo por venda vai depois dos outros, e nunca falta vídeo:
# sem a oferta de nenhum, ou com a API demorando mais que ESPERA_DA_ESCOLHA, vai o mais novo, como antes. O amigo do
# grupo recebe um dos que pagam e vendem mais depois dos que ficam para o Rafael (na_ordem_do_amigo). O registro diz a
# posição e as contagens, nunca o produto.
# Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Shopee Vídeo.
PROCESSO_DA_ESCOLHA = "assistente: escolha do vídeo"
O_QUE_PAGA_MAIS, O_MAIS_NOVO, O_CAMPEAO_DO_DIA = "o de maior valor pelas vendas", "o mais novo", "o campeão do dia"
SEM_A_IA_A_TEMPO = "; sem a resposta da IA a tempo"
CONSULTAS_JUNTAS = 5
ESPERA_DA_ESCOLHA = 40              # s, pelas ofertas da API
# As perguntas à IA sobre os produtos (a data que vem, a festa que passou e o clima) têm o tempo delas: dentro dos 40 s, com a IA
# demorando, a escolha inteira caía no mais novo (7 das 16 que os checkups de 27 a 31/12/2026 contaram), e a gaveta ficava sem vídeo.
# Sem a resposta a tempo, valem só as já guardadas, e a ordem sai pelo que cada um paga e vende; o trabalho sem pressa espera a cota do
# minuto.
ESPERA_DOS_BONUS, ESPERA_SEM_PRESSA = 30, 10 * 60      # s
# O link de vídeo, o sem oferta e o de produto postado há menos de 7 dias não servem agora: a escolha passa por eles, até
# este tanto da fila, para olhar as 10 opções do robô. A oferta de cada link vale por OFERTA_GUARDADA segundos.
OLHADOS_NA_ESCOLHA = 30
OFERTA_GUARDADA = 3 * 3600
_ofertas_vistas = {}


async def na_ordem_do_valor(fonte=FONTE_PADRAO, agora=None, para_outro=False, sem_pressa=False):
    """
    Os próximos vídeos da fonte na ordem em que o Rafael os recebe, o que paga e vende mais primeiro, cada um com a
    "escolha" (linha_da_escolha); [] com um só ou sem o que comparar: vai o mais novo (proximo_video). sem_pressa: ninguém
    está esperando o vídeo (ESPERA_SEM_PRESSA).
    """
    try:
        opcoes, olhados = await asyncio.wait_for(_opcoes_da_escolha(fonte, agora, para_outro), ESPERA_DA_ESCOLHA)
        return await _ordenar_pelo_valor(opcoes, olhados, agora, ESPERA_SEM_PRESSA if sem_pressa else ESPERA_DOS_BONUS)
    except Exception as e:
        porque = "a API demorou" if isinstance(e, asyncio.TimeoutError) else f"erro ({type(e).__name__})"
        registro_processos.registrar("shopee_video", PROCESSO_DA_ESCOLHA, O_MAIS_NOVO, porque, ok=False)
        return []


# Os melhores da vez que ficam para o Rafael quando um amigo pede: o amigo recebia o próximo da fila, e os dois vídeos de 26/12/2026
# eram de produtos que pagam o mínimo da Shopee (1,5%). Pedido do Rafael de 27/12/2026 (0h15): DECISOES.md, Shopee Vídeo.
FICAM_PARA_O_RAFAEL = 3
PROCESSO_DA_ESCOLHA_DO_AMIGO = "grupo dos amigos: escolha do vídeo"


async def na_ordem_do_amigo(fonte=FONTE_PADRAO, agora=None, sem_pressa=False):
    """
    Os próximos vídeos da fonte na ordem em que um amigo do grupo os recebe: os que pagam pelo menos o mínimo por venda, na ordem do
    valor, com os FICAM_PARA_O_RAFAEL melhores no fim deles, e depois os que pagam menos; [] sem o que comparar. O que só serve para
    a festa que já passou é o último de todos: em 28/12/2026, uns potes de Natal vinham antes dos 3 melhores.
    """
    todos = await na_ordem_do_valor(fonte, agora, para_outro=True, sem_pressa=sem_pressa)
    passados = [video for video in todos if video["escolha"].get("passou")]
    ordem = [video for video in todos if not video["escolha"].get("passou")]
    pagam = [video for video in ordem if not video["escolha"]["pouco"]]
    dele = pagam[FICAM_PARA_O_RAFAEL:] + pagam[:FICAM_PARA_O_RAFAEL]
    if ordem:
        registro_processos.registrar("shopee_video", PROCESSO_DA_ESCOLHA_DO_AMIGO,
                                     "um dos que pagam mais" if len(pagam) > FICAM_PARA_O_RAFAEL else
                                     "um dos que ficariam para o Rafael" if pagam else "nenhum paga o mínimo",
                                     f"{len(pagam)} de {len(ordem)} acima do mínimo", ok=None)
    return dele + [video for video in ordem if video["escolha"]["pouco"]] + passados


async def _oferta_do_link(link, vez):
    """A oferta do produto do link (produtos_do_link), ou None sem ela; a já vista vale por OFERTA_GUARDADA."""
    vista = _ofertas_vistas.get(link)
    if vista and time.monotonic() - vista[0] < OFERTA_GUARDADA:
        return vista[1]
    async with vez:
        produtos, _destino = await produtos_do_link(link)
    for velho in [outro for outro, (quando, _o) in _ofertas_vistas.items()
                  if time.monotonic() - quando >= OFERTA_GUARDADA]:
        _ofertas_vistas.pop(velho, None)
    _ofertas_vistas[link] = (time.monotonic(), produtos[0] if produtos else None)
    return _ofertas_vistas[link][1]


async def _opcoes_da_escolha(fonte, agora, para_outro=False):
    """([as opções da escolha entre os próximos vídeos da fonte, com a oferta de cada um], quantos foram olhados); ([], 0) com um só."""
    import robo_shopee_video as robo
    fila = list(itertools.islice(_proximos_videos(fonte, para_outro=para_outro), OLHADOS_NA_ESCOLHA))
    if len(fila) < 2:
        return [], 0
    presos = await asyncio.to_thread(produtos_ja_postados, agora)
    vez, opcoes, olhados = asyncio.Semaphore(CONSULTAS_JUNTAS), [], 0
    while olhados < len(fila) and len(opcoes) < robo.VIDEOS_NA_ESCOLHA:
        parte = fila[olhados:olhados + robo.VIDEOS_NA_ESCOLHA]
        ofertas = await asyncio.gather(*(_oferta_do_link(video["link"], vez) for video in parte),
                                       return_exceptions=True)
        opcoes += [robo.para_a_escolha(video, produto, posicao)
                   for posicao, (video, produto) in enumerate(zip(parte, ofertas), olhados + 1)
                   if isinstance(produto, dict) and str(produto.get("item") or "") not in presos]
        olhados += len(parte)
    if not opcoes:
        registro_processos.registrar("shopee_video", PROCESSO_DA_ESCOLHA, O_MAIS_NOVO,
                                     f"nenhum dos {olhados} com oferta e fora dos 7 dias", ok=None)
    return opcoes[:robo.VIDEOS_NA_ESCOLHA], olhados


async def _ordenar_pelo_valor(opcoes, olhados, agora, espera=ESPERA_DOS_BONUS):
    """As opções (_opcoes_da_escolha) na ordem em que o Rafael as recebe; espera: quantos segundos pelas perguntas à IA."""
    import robo_shopee_video as robo
    if not opcoes:
        return []
    que_pagam, da_ia = [opcao for opcao in opcoes if opcao["valor"] >= robo.MINIMO_POR_VENDA], ""
    try:
        pagam, _epoca = await asyncio.wait_for(asyncio.to_thread(robo.com_os_bonus, que_pagam, agora), espera)
    except asyncio.TimeoutError:
        da_ia = SEM_A_IA_A_TEMPO
        pagam, _epoca = await asyncio.to_thread(robo.com_os_bonus, que_pagam, agora, so_guardadas=True)
    # Um por dia, o vídeo do produto que já vendeu pelos vídeos dele ganha a escolha (videos_dos_campeoes.com_o_do_dia).
    ordem = videos_dos_campeoes.com_o_do_dia(robo.na_ordem_da_escolha(pagam), agora) + robo.na_ordem_da_escolha(
        [opcao for opcao in opcoes if opcao["valor"] < robo.MINIMO_POR_VENDA])
    primeiro = ordem[0]
    contados = [opcao for opcao in pagam if opcao["destaques"] is not None]
    com_lugar = sum(1 for opcao in contados if robo.lugar_na_escolha(opcao) == destaques.COM_LUGAR)
    registro_processos.registrar(
        "shopee_video", PROCESSO_DA_ESCOLHA, O_CAMPEAO_DO_DIA if primeiro.get("do_dia") else O_QUE_PAGA_MAIS,
        f"o {primeiro['posicao']}º de {olhados} olhado(s); {len(opcoes)} com oferta, {len(opcoes) - len(pagam)} abaixo "
        f"do mínimo; vale {robo.peso_dos_vendidos(primeiro['vendas'])}x"
        + ("" if primeiro["nota"] >= robo.NOTA_DA_ESCOLHA else ", sem nota boa")
        + (f"; com lugar nos destaques: {com_lugar} de {len(contados)} contado(s)" if contados else "")
        + vendas_dele.contagem_dos_caros(opcoes, primeiro) + da_ia, ok=True)
    return [dict(opcao["video"], escolha=dict(
        {campo: opcao.get(campo) for campo in ("valor", "preco", "vendas", "nota", "epoca", "mais_vendido", "tendencia", "cupom", "campeao",
                                               "clima", "do_dia", "destaques")},
        entre=len(opcoes), pouco=opcao["valor"] < robo.MINIMO_POR_VENDA, passou=bool(opcao.get("passou")),
        ja_vendeu=videos_dos_campeoes.ja_vendeu(opcao["video"]["id"]),
        irmao=videos_dos_campeoes.irmao_de(opcao["video"]["id"]),
        exclusiva=videos_dos_campeoes.das_exclusivas(opcao["video"]["id"]),
        que_mais_paga=videos_dos_campeoes.das_que_mais_pagam(opcao["video"]["id"]),
        comercial=videos_dos_campeoes.eh_comercial(opcao["video"]["id"]))) for opcao in ordem]


DOS_GRUPOS = "dos grupos"
# O começo do id do vídeo que o Claude fez e mandou pronto para postar (video_para_postar.py).
DO_CLAUDE = "claude"
DA_FONTE = {"autorais": "dos seus Autorais", "principal": "do Canal Afiliados", "publico": "do Grupo Público",
            DO_CLAUDE: "feito pelo Claude para este produto"}


def linha_de_onde_veio(id_unico, escolha=None):
    """
    A linha dos passos que diz de onde o vídeo veio: dos grupos, do pack ou montado no servidor com a foto. O Rafael tomou um montado
    com a foto por vídeo do Flow com outro prompt ("esse do chineloq eu mandei foi gerado lá né?", 25/12/2026, 19h08).
    DECISOES.md, Shopee Vídeo.
    """
    escolha = escolha or {}
    if videos_dos_campeoes.eh_comercial(id_unico) or escolha.get("comercial") or escolha.get("da_foto"):
        onde = (f"montei com a foto {escolha.get('da_foto') or 'do anúncio'}, sem o Flow, porque não há vídeo "
                f"{'novo dele' if escolha.get('ja_vendeu') else 'deste produto'} nos grupos")
    else:
        onde = (("do pack de vídeos" if pack_de_videos.eh_do_pack(id_unico)
                 else DA_FONTE.get(str(id_unico or "").split(":")[0], DOS_GRUPOS)) + ", com a nossa edição")
        if escolha.get("encurtado"):
            onde += ". Encurtei de {} para {} segundos, só com as melhores cenas".format(*escolha["encurtado"])
    return f"📍 <b>De onde veio:</b> {onde}.\n"


def linha_da_escolha(escolha):
    """
    A linha dos passos que diz por que este vídeo veio antes dos outros, ou, no do produto que o Rafael pediu ("pedido"; "do_claude", o
    porquê do que o Claude escolheu), quanto ele paga, ou, no que voltou em Não Postados 📼 ("de_volta"), quando ele chegou antes; ""
    no que veio só por ser o mais novo.
    """
    if escolha and escolha.get("de_volta"):
        paga = (f" Hoje paga uns {_reais(escolha['valor'])} por venda" + (f", {int(escolha['vendas']):,} vendidos".replace(",", ".")
                                                                          if escolha.get("vendas") else "")
                + (f", nota {escolha['nota']:.1f}".replace(".", ",") if escolha.get("nota") else "") + ".") if escolha.get("valor") else ""
        return f"🔁 Te mandei este vídeo em {escolha['de_volta']}, e você ainda não postou.{paga}\n"
    if not escolha or (escolha.get("entre") or 0) < 2 and not escolha.get("pedido"):
        return ""
    vendas = int(escolha.get("vendas") or 0)
    vendidos = f"{vendas:,} vendidos".replace(",", ".") if vendas else "sem venda recente no anúncio"
    nota = f", nota {escolha['nota']:.1f}".replace(".", ",") if escolha.get("nota") else ""
    if escolha.get("pedido"):
        quem = (f"🎬 Escolhi este produto: {html.escape(escolha['do_claude'])}. Uns" if escolha.get("do_claude")
                else "🙋 O produto que você pediu: uns")
        return f"{quem} {_reais(escolha.get('valor') or 0)} por venda, {vendidos}{nota}.\n"
    do_dia = escolha.get("do_dia") and escolha.get("ja_vendeu")
    motivo = (f"Vídeo novo de um produto que já vendeu {escolha['ja_vendeu']} unidades pelos seus vídeos" if do_dia
              else f"Entre os próximos {escolha['entre']} vídeos, nenhum paga bem; este é o que paga mais" if escolha.get("pouco")
              else (f"Escolhido entre os próximos {escolha['entre']} vídeos porque o produto ainda tem lugar nos Vídeos em "
                    "Destaque") if destaques.lugar(escolha.get("destaques"), vendas) == destaques.COM_LUGAR
              else f"Escolhido entre os próximos {escolha['entre']} vídeos por pagar e vender mais")
    a_mais = [f"combina com a data que vem aí ({escolha['epoca']})" if escolha.get("epoca") else "",
              "está entre os mais vendidos da semana" if escolha.get("mais_vendido") else
              "é um dos que mais cresceram na semana na Shopee Vídeo" if escolha.get("tendencia") else "",
              "dá para usar o cupom do vídeo" if escolha.get("cupom") else "",
              f"combina com o clima de agora ({escolha['clima'].lower()})" if escolha.get("clima") else "",
              f"é do mesmo tipo de um produto que já vendeu {escolha['irmao']} unidades pelos seus vídeos" if escolha.get("irmao") else
              "é de uma loja das suas Ofertas Exclusivas, com a comissão maior" if escolha.get("exclusiva") else
              "é de uma das lojas que mais pagam comissão na Shopee" if escolha.get("que_mais_paga") else "",
              "" if do_dia else f"já vendeu {escolha['ja_vendeu']} unidades pelos seus vídeos" if escolha.get("ja_vendeu")
              else "já vendeu pelos seus vídeos nesta semana" if escolha.get("campeao") else ""]
    a_mais = " e ".join(frase for frase in a_mais if frase)
    return (f"💰 {motivo}: uns {_reais(escolha.get('valor') or 0)} por venda, {vendidos}{nota}."
            + (f" Também {a_mais}." if a_mais else "") + vendas_dele.frase_do_que_fica(escolha.get("preco")) + "\n")


def registrar(id_unico, status, motivo="", agora=None, cobrindo=False, item="", amigo="", assinatura="", em_uso="",
              narracao="", rosto="", estilo="", capa="", contagem="", cena=""):
    # narracao: no vídeo sem fala, a vez dele na medição da voz (P355 1): "voz", "musica" ou "", para a comparação das
    # vendas dos dois (vendas.texto_da_narracao, P443 1). contagem: a dos vídeos em destaque do produto (coluna destaques).
    momento = (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")
    with db.conexao() as con:
        _criar_tabela(con)
        con.execute("INSERT OR REPLACE INTO shopee_video_enviados (id_unico, enviado_em, status, motivo, cobrindo, "
                    "item, amigo, assinatura, em_uso, narracao, rosto, estilo, capa, destaques, cena) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (id_unico, momento, status, motivo, "1" if cobrindo else "", item, str(amigo or ""),
                     assinatura or "", em_uso or "", narracao or "", rosto or "", estilo or "", capa or "",
                     "" if contagem is None else str(contagem), cena or ""))


def anotar_as_duas_versoes(id_unico):
    """
    A 2ª versão do vídeo chegou ao Rafael antes do Postei ✅: não dá para saber qual das duas ele posta. A capa é a mesma
    nas duas, e o vídeo continua sendo achado na grade. A abertura de cada uma é outra: nenhuma conta.
    """
    with db.conexao() as con:
        _criar_tabela(con)
        con.execute("UPDATE shopee_video_enviados SET estilo = ?, cena = '' WHERE id_unico = ? "
                    f"AND {QUANDO_FOI_AO_AR} = ''", (AS_DUAS_VERSOES, id_unico))


def para_achar_na_grade(agora=None):
    """
    [(id_unico, marca da capa)] dos vídeos mandados ao Rafael nos últimos dias, do mais novo para o mais velho (P457 1); o que
    voltou ao privado (nao_postados) conta do dia da volta.
    """
    desde = ((agora or datetime.now(fuso_horario)) - timedelta(days=DIAS_PARA_ACHAR_NA_GRADE)).strftime("%Y-%m-%d %H:%M:%S")
    with db.conexao() as con:
        _criar_tabela(con)
        return con.execute("SELECT id_unico, capa FROM shopee_video_enviados WHERE status = 'enviado' "
                           "AND COALESCE(amigo, '') = '' AND COALESCE(capa, '') != '' "
                           "AND MAX(enviado_em, COALESCE(reenviado_em, '')) >= ? "
                           "ORDER BY MAX(enviado_em, COALESCE(reenviado_em, '')) DESC", (desde,)).fetchall()


def item_da_capa(marca):
    """O produto (itemId) do vídeo mandado ao Rafael com essa capa (a marca dela), o mais novo; "" sem ele."""
    with db.conexao() as con:
        _criar_tabela(con)
        linhas = con.execute("SELECT capa, item FROM shopee_video_enviados WHERE status = 'enviado' AND COALESCE(amigo, '') = '' "
                             "AND COALESCE(capa, '') != '' AND COALESCE(item, '') != '' ORDER BY enviado_em DESC").fetchall()
    return next((item for capa, item in linhas if visualizacoes.diferenca(capa, marca) <= visualizacoes.MARCA_PARECIDA), "")


def sem_postei(desde=""):
    """
    [(id_unico, chave do botão, enviado_em, item)] dos vídeos mandados ao Rafael de desde em diante que ele não marcou com o
    Postei ✅, que a leitura do Perfil não achou e que ele não trocou por outro: os que voltam em Não Postados 📼.
    """
    with db.conexao() as con:
        _criar_tabela(con)
        return [(id_unico, chave_do_envio(id_unico), enviado_em, item or "") for id_unico, enviado_em, item in con.execute(
            "SELECT id_unico, enviado_em, item FROM shopee_video_enviados WHERE status = 'enviado' AND COALESCE(amigo, '') = '' "
            f"AND COALESCE(trocado_em, '') = '' AND {QUANDO_FOI_AO_AR} = '' AND enviado_em >= ? ORDER BY enviado_em", (desde,))]


def anotar_o_reenvio(id_unico, capa, agora=None, edicao=None):
    """
    O vídeo voltou ao privado do Rafael (nao_postados), com a marca da capa dele: é por ela que a leitura do Perfil acha o que
    ele postar sem tocar no Postei ✅. edicao: {"estilo", "narracao", "cena"} do que foi editado de novo, para as medições.
    """
    momento = (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")
    with db.conexao() as con:
        _criar_tabela(con)
        con.execute("UPDATE shopee_video_enviados SET reenviado_em = ?, capa = COALESCE(NULLIF(?, ''), capa) WHERE id_unico = ?",
                    (momento, capa or "", id_unico))
        if edicao:
            con.execute("UPDATE shopee_video_enviados SET estilo = ?, narracao = ?, cena = ? WHERE id_unico = ?",
                        (edicao.get("estilo") or edicao_claude.TOM_NORMAL, edicao.get("narracao") or "", edicao.get("cena") or "",
                         id_unico))


def para_voltar(textos, produtos, link, nomes=None, narrado=False, mudo=False):
    """Os textos do vídeo, como o nao_postados os lê da conversa (dos_passos): com eles, a mensagem dos passos é montada de novo."""
    return {"titulo": textos.get("titulo") or "", "comentario": textos.get("comentario") or "", "link": link or "",
            "nomes": [nome for nome in [(nomes or {}).get(produtos[0].get("nome"))] if nome] if produtos else [],
            "produtos": [{campo: produto.get(campo) for campo in ("nome", "preco", "comissao")} for produto in produtos],
            "narrado": bool(narrado), "feito_por_ia": bool(textos.get("feito_por_ia")), "mudo": bool(mudo)}


def guardar_o_mandado(id_unico, enviado, passos=None):
    """
    Guarda o arquivo do Telegram do vídeo que acabou de ir ao Rafael (enviado: a mensagem) e, quando vêm, os textos dele (para_voltar).
    A conversa dele apaga as mensagens depois de uns dias, e o bot manda o arquivo de novo por aqui, sem baixar nem subir nada.
    """
    arquivo = str(getattr(getattr(enviado, "video", None), "file_id", "") or "")
    if not arquivo:
        return
    with db.conexao() as con:
        _criar_tabela(con)
        con.execute("UPDATE shopee_video_enviados SET arquivo_tg = ?, passos = COALESCE(?, passos) WHERE id_unico = ?",
                    (arquivo, json.dumps(passos, ensure_ascii=False) if passos else None, id_unico))


def mandado_com_o_titulo(e_o_titulo):
    """
    Os textos (para_voltar) do vídeo mandado ao Rafael com o título que e_o_titulo reconhece, o mais novo, com o arquivo do Telegram em
    "arquivo_tg" e o produto do vídeo em "item"; {} sem ele. O recurso da punição de um vídeo que ele postou à mão diz qual produto
    foi junto e compara os dois (robo_shopee_video._texto_da_apelacao).
    """
    with db.conexao() as con:
        _criar_tabela(con)
        linhas = con.execute("SELECT passos, arquivo_tg, item FROM shopee_video_enviados WHERE status = 'enviado' "
                             "AND COALESCE(amigo, '') = '' AND COALESCE(passos, '') != '' "
                             "ORDER BY MAX(enviado_em, COALESCE(reenviado_em, '')) DESC").fetchall()
    mandados = (dict(json.loads(texto), arquivo_tg=arquivo or "", item=item or "") for texto, arquivo, item in linhas)
    return next((mandado for mandado in mandados if e_o_titulo(mandado.get("titulo") or "")), {})


def guardados_dos_mandados(ids):
    """{id_unico: os textos, com o arquivo do Telegram em "arquivo_tg" e a marca da capa} dos vídeos com os dois guardados."""
    with db.conexao() as con:
        _criar_tabela(con)
        linhas = con.execute("SELECT id_unico, arquivo_tg, passos, capa FROM shopee_video_enviados "
                             "WHERE COALESCE(arquivo_tg, '') != '' AND COALESCE(passos, '') != ''").fetchall()
    ids = set(ids)
    return {id_unico: dict(json.loads(passos), arquivo_tg=arquivo, capa=capa or "")
            for id_unico, arquivo, passos, capa in linhas if id_unico in ids}


def anotar_na_grade(achados, momento):
    """
    Os vídeos mandados que a leitura da grade achou no Perfil: {id_unico: (vistas, no_ar_em)} (visualizacoes.guardar_a_grade).
    Cada um guarda as visualizações do dia e, na 1ª vez, quando foi ao ar: a hora da grade ou, sem ela (a 1ª leitura de
    todas), o meio entre o envio e agora. Devolve quantos estavam sem o Postei ✅ e apareceram agora.
    """
    sem_postei = 0
    with db.conexao() as con:
        _criar_tabela(con)
        for id_unico, (vistas, no_ar) in achados.items():
            linha = con.execute("SELECT enviado_em, postado_em, no_ar_em, vistas FROM shopee_video_enviados "
                                "WHERE id_unico = ?", (id_unico,)).fetchone()
            if not linha:
                continue
            enviado_em, postado_em, ja_no_ar, leituras = linha
            if not ja_no_ar:
                sem_postei += not postado_em
                # O vídeo nunca foi ao ar antes de chegar a ele.
                ja_no_ar = max(no_ar or visualizacoes.meio_do_intervalo(enviado_em, momento) or enviado_em, enviado_em)
            leituras = (json.loads(leituras or "[]") + [[momento, vistas]])[-LEITURAS_DO_VIDEO:]
            con.execute("UPDATE shopee_video_enviados SET no_ar_em = ?, vistas = ? WHERE id_unico = ?",
                        (ja_no_ar, json.dumps(leituras), id_unico))
    return sem_postei


def vistos_por_estilo(desde=""):
    """
    [{"postado_em", "estilo", "cena", "vistas"}] dos vídeos mandados ao Rafael que a leitura da grade achou no Perfil, postados de
    desde em diante: as visualizações de cada estilo da edição (visualizacoes.medianas_por_estilo, P457 1) e de cada abertura.
    """
    with db.conexao() as con:
        _criar_tabela(con)
        return [{"postado_em": quando, "estilo": estilo or "", "cena": cena or "", "vistas": json.loads(vistas or "[]")}
                for quando, estilo, cena, vistas in con.execute(
                    f"SELECT {QUANDO_FOI_AO_AR}, estilo, cena, vistas FROM shopee_video_enviados WHERE status = 'enviado' "
                    f"AND COALESCE(amigo, '') = '' AND COALESCE(no_ar_em, '') != '' AND {QUANDO_FOI_AO_AR} >= ? "
                    f"ORDER BY {QUANDO_FOI_AO_AR}", (desde,))]


def fora_da_fonte_do_robo(con):
    """
    Os ids da tabela dos mandados que o robô automático não pega: todos, menos o vídeo que o
    assistente ou o pedido de um amigo só deixou de lado porque o link não diz o produto (o de
    link de vídeo, que o robô abre pelo Ver Produtos, ou sem oferta), sem a IA e sem a edição. Só
    o vídeo mandado não vai a mais ninguém, e o robô não muda com o grupo dos amigos (P271 2 e
    P277 1): no pedido de um amigo de 26/11, às 21:00, os 5 vídeos de link de vídeo que ele pulou
    tinham saído da fonte do robô também. O de produto que não é o do vídeo também fica: o robô procura o certo (P158 2).
    """
    _criar_tabela(con)
    return {linha[0] for linha in con.execute(
        "SELECT id_unico FROM shopee_video_enviados WHERE status != ? "
        "AND NOT (status = 'sem_edicao' AND COALESCE(motivo, '') = ?)", (STATUS_OUTRO_PRODUTO, SEM_PRODUTO_NO_LINK))}


def itens_do_amigo(amigo):
    """Os números (itemId) dos produtos dos vídeos que o amigo já recebeu no grupo dos amigos (P271 2)."""
    with db.conexao() as con:
        _criar_tabela(con)
        return {linha[0] for linha in con.execute(
            "SELECT item FROM shopee_video_enviados WHERE status IN ('enviado', ?) AND amigo = ? "
            "AND COALESCE(item, '') != ''", (STATUS_ESPERANDO, str(amigo)))}


def produtos_ja_postados(agora=None):
    """
    Os números (itemId) dos produtos cujo vídeo ainda não volta, os mesmos que o robô confere nos vídeos da fonte: a
    regra dos 7 dias, menos o campeão que volta antes (P167 1, P307 e P323 1).
    """
    # O robô importa este módulo: o import fica aqui dentro.
    import robo_shopee_video
    return robo_shopee_video.produtos_que_nao_voltam(agora)


def _o_produto_volta(item, agora=None):
    """
    Se o vídeo do produto pode ir ao Rafael, como no robô: o que não volta fica anotado onde estava, e o campeão que
    volta antes dos 7 dias, no registro dele (P167 1, P307 e P323 1).
    """
    import robo_shopee_video
    return robo_shopee_video.o_produto_volta(item, "assistente", agora)


def itens_postados(desde=""):
    """
    Os números (itemId) dos produtos dos vídeos mandados que o Rafael postou (P166 1): os marcados com Postei ✅ e os que
    a leitura da grade achou no Perfil (P457 1); com desde (AAAA-MM-DD HH:MM:SS), só os postados dali em diante (os 7
    dias da P307).
    """
    return [item for item, _quando in postei_com_a_hora(desde)]


def itens_mandados(desde):
    """Os números (itemId) dos produtos dos vídeos mandados ao Rafael de desde (AAAA-MM-DD HH:MM:SS) em diante, com ou sem Postei."""
    with db.conexao() as con:
        _criar_tabela(con)
        return {linha[0] for linha in con.execute(
            "SELECT item FROM shopee_video_enviados WHERE COALESCE(amigo, '') = '' AND COALESCE(item, '') != '' "
            "AND status IN ('enviado', ?) AND enviado_em >= ?", (STATUS_ESPERANDO, desde))}


def postei_com_a_hora(desde=""):
    """
    [(itemId, quando)] dos vídeos mandados que o Rafael postou de desde em diante, pelo Postei ✅ ou, sem ele, pela
    leitura da grade (P457 1): os vídeos de cada produto nos últimos dias, que o campeão conta (P323 1).
    """
    with db.conexao() as con:
        _criar_tabela(con)
        return [(linha[0], linha[1]) for linha in con.execute(
            f"SELECT item, {QUANDO_FOI_AO_AR} FROM shopee_video_enviados WHERE status = 'enviado' "
            f"AND {QUANDO_FOI_AO_AR} != '' AND COALESCE(item, '') != '' AND {QUANDO_FOI_AO_AR} >= ?", (desde or "",))]


def postados_pelo_em_uso():
    """
    [(dia do post AAAA-MM-DD, EM_USO ou PARADO, [itemId])] dos vídeos mandados que o Rafael postou (o Postei ✅ ou a
    leitura da grade, P457 1) e que a IA anotou: a comparação das vendas dos dois tipos (vendas.texto_do_em_uso, P374
    1). Só o produto do vídeo: os links a mais não ficam guardados.
    """
    return _postados_pela_coluna("em_uso", (EM_USO, PARADO))


def _postados_pela_coluna(coluna, valores):
    """[(dia do post, valor, [itemId])] dos vídeos que o Rafael postou, com um dos valores da coluna."""
    with db.conexao() as con:
        _criar_tabela(con)
        return [(linha[0][:10], linha[1], [linha[2]]) for linha in con.execute(
            f"SELECT {QUANDO_FOI_AO_AR}, {coluna}, item FROM shopee_video_enviados WHERE status = 'enviado' "
            f"AND {QUANDO_FOI_AO_AR} != '' AND COALESCE(item, '') != '' "
            f"AND {coluna} IN ({', '.join('?' * len(valores))}) "
            f"AND COALESCE(amigo, '') = '' ORDER BY {QUANDO_FOI_AO_AR}", valores)]


def postados_pelo_rosto():
    """
    Como em postados_pelo_em_uso, pelo rosto (COM_ROSTO ou SEM_ROSTO): a comparação das vendas dos vídeos em que alguém
    aparece com as dos outros (vendas.texto_do_rosto).
    """
    return _postados_pela_coluna("rosto", (COM_ROSTO, SEM_ROSTO))


def postados_pelo_estilo():
    """
    Como em postados_pelo_em_uso, pela edição com que o vídeo foi ao Rafael (o estilo do servidor, a do Claude ou as duas
    versões): a comparação das vendas de cada estilo (vendas.texto_do_estilo).
    """
    return _postados_pela_coluna("estilo", (edicao_claude.TOM_NORMAL, edicao_claude.TOM_ZOEIRA, edicao_claude.TOM_DINAMICO,
                                            EDICAO_DO_CLAUDE, EDICAO_DO_CLAUDE_COM_MEMES, AS_DUAS_VERSOES))


def postados_pela_narracao():
    """
    [(dia do Postei ✅ AAAA-MM-DD, "voz" ou "musica", [itemId])] dos vídeos sem fala mandados ao Rafael na medição da
    voz (P355 1) que ele marcou com Postei ✅: a comparação das vendas dos dois (vendas.texto_da_narracao, P443 1). Só
    o produto do vídeo, como na P374 1.
    """
    return _postados_pela_coluna("narracao", (narracao.COM_A_VOZ, narracao.SO_A_MUSICA))


def assinaturas_mandadas():
    """As assinaturas da imagem dos vídeos mandados, ao Rafael e aos amigos, dos que esperam o Claude e dos da gaveta do grupo (P307)."""
    with db.conexao() as con:
        _criar_tabela(con)
        return [linha[0] for linha in con.execute(
            "SELECT assinatura FROM shopee_video_enviados WHERE status IN ('enviado', ?, ?) "
            "AND COALESCE(assinatura, '') != ''", (STATUS_ESPERANDO, STATUS_NA_GAVETA))]


# O botão Postei ✅ de cada vídeo mandado: o Rafael toca depois de postar. O vídeo mandado com o
# robô sem o celular (cobrindo) conta no plano do dia do robô, que na volta prepara só o que falta
# para fechá-lo (robo_shopee_video.consumir_horarios). Escolha do Rafael (05/11, P156 1):
# DECISOES.md, Shopee Vídeo.
CALLBACK_POSTEI = "sv_postei:"
BOTAO_POSTEI = "Postei ✅"
MARCADO, JA_MARCADO, NAO_ACHADO = "marcado", "já marcado", "não achado"
# A página do produto mostra os primeiros vídeos dele em Vídeos em Destaque, e é ali que o comprador os vê: no vídeo da
# estratégia que o Rafael mandou em 16/12/2026 ("qro sem dúvidas implementar isso"), só vale postar em produto com até 5.
# O robô conta nas folgas do celular (destaques_shopee_video, P461 1), e os passos dizem quantos são; sem a contagem, quem
# olha é o Rafael, ao favoritar, e o Mandar outro ⏭️ (trocar) traz outro vídeo na hora no lugar do que ele não vai postar.
# Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
CALLBACK_OUTRO = "sv_outro:"
BOTAO_OUTRO = "Mandar outro ⏭️"
DICA_DO_DESTAQUE = (
    "\n👀 Na página do produto, desça até <b>Vídeos em Destaque</b>: com até 5 vídeos, o seu pode aparecer para quem vai "
    f"comprar. Com mais que isso, quase ninguém o vê: toque em <b>{BOTAO_OUTRO}</b>.")


def dica_do_destaque(escolha):
    """
    A linha do passo de favoritar sobre os Vídeos em Destaque da página do produto: quantos o robô contou ou, sem a
    contagem, o pedido para o Rafael olhar (DICA_DO_DESTAQUE). O produto que já vendeu pelos vídeos dele vai com qualquer
    número: a venda já mostrou que o vídeo dele chega a quem compra.
    """
    escolha = escolha or {}
    quantos = escolha.get("destaques")
    if escolha.get("ja_vendeu") or escolha.get("campeao"):
        return ("\n👀 Este produto já vendeu pelos seus vídeos: poste mesmo que a página dele já mostre mais de "
                f"{destaques.POUCOS} vídeos em <b>Vídeos em Destaque</b>.")
    if quantos is None:
        return DICA_DO_DESTAQUE
    if destaques.lugar(quantos) == destaques.SEM_LUGAR:
        return (f"\n👀 Contei mais de {destaques.POUCOS} vídeos em <b>Vídeos em Destaque</b> na página do produto, e quase "
                f"ninguém chega a ver o seu ali. Se preferir outro produto, toque em <b>{BOTAO_OUTRO}</b>.")
    ali = ("ainda não há nenhum" if not quantos else "há só 1" if quantos == 1 else f"são só {quantos}")
    return (f"\n👀 Contei na página do produto: {ali} em <b>Vídeos em Destaque</b>, e o seu pode aparecer ali para quem vai "
            "comprar.")


def chave_do_envio(id_unico):
    """O id do vídeo em poucos caracteres, para o botão: o Telegram aceita até 64 bytes no callback."""
    return hashlib.sha1(id_unico.encode()).hexdigest()[:16]


# O botão de copiar do Telegram leva até isto; o texto maior fica só na mensagem, onde o toque também copia.
MAXIMO_DO_COPIAR = 256


def o_que_os_botoes_levam(textos, produtos, link, nomes):
    """O que vai nos botões da mensagem dos passos (botoes_da_postagem): o link, os textos e o nome no vídeo do 1º."""
    return {"link": link or "", "titulo": textos.get("titulo") or "", "comentario": textos.get("comentario") or "",
            "nome": (nomes or {}).get(produtos[0].get("nome"), "") if produtos else ""}


def botoes_da_postagem(botoes, id_unico="", no_lugar_do_outro=None):
    """
    Os botões embaixo dos passos, na ordem de usar: abrir o produto para favoritar, com id_unico (o privado do Rafael) o
    Mandar outro ⏭️, copiar o título, o nome no vídeo e o comentário com um toque e, com id_unico, o Postei ✅. botoes:
    o_que_os_botoes_levam; o envio guardado sem eles vai só com o Postei. no_lugar_do_outro: o botão que vai no lugar do Mandar
    outro ⏭️ no vídeo que voltou (nao_postados). None sem nenhum.
    Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Shopee Vídeo.
    """
    from aiogram.types import CopyTextButton, InlineKeyboardButton, InlineKeyboardMarkup
    botoes = botoes or {}

    def copiar(rotulo, chave):
        texto = botoes.get(chave) or ""
        return [InlineKeyboardButton(text=rotulo, copy_text=CopyTextButton(text=texto))] if (
            0 < len(texto) <= MAXIMO_DO_COPIAR) else []

    outro = [no_lugar_do_outro or InlineKeyboardButton(
        text=BOTAO_OUTRO, callback_data=f"{CALLBACK_OUTRO}{chave_do_envio(id_unico)}")] if id_unico and botoes.get("link") else []
    linhas = [[InlineKeyboardButton(text="❤️ Abrir o produto", url=botoes["link"])] if botoes.get("link") else [], outro,
              copiar("📋 Copiar o título", "titulo"), copiar("🏷️ Copiar o nome do produto", "nome"),
              copiar("💬 Copiar o comentário", "comentario")]
    if id_unico:
        linhas.append([InlineKeyboardButton(text=BOTAO_POSTEI,
                                            callback_data=f"{CALLBACK_POSTEI}{chave_do_envio(id_unico)}")])
    linhas = [linha for linha in linhas if linha]
    return InlineKeyboardMarkup(inline_keyboard=linhas) if linhas else None


def sem_o_postei(teclado):
    """O teclado dos passos depois do Postei ✅: os botões de copiar ficam (o comentário se cola depois de postar), e o
    Mandar outro ⏭️ sai com ele."""
    linhas = [linha for linha in getattr(teclado, "inline_keyboard", None) or []
              if not any((botao.callback_data or "").startswith((CALLBACK_POSTEI, CALLBACK_OUTRO)) for botao in linha)]
    return type(teclado)(inline_keyboard=linhas) if linhas else None


def marcar_postado(chave, agora=None):
    """
    O Rafael tocou em Postei ✅: guarda a hora no vídeo mandado (o de chave_do_envio). Devolve
    (MARCADO, JA_MARCADO ou NAO_ACHADO, se ele saiu cobrindo o robô).
    """
    momento = (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")
    with db.conexao() as con:
        _criar_tabela(con)
        linhas = con.execute("SELECT id_unico, postado_em, cobrindo FROM shopee_video_enviados "
                             "WHERE status = 'enviado'").fetchall()
        for id_unico, postado_em, cobrindo in linhas:
            if chave_do_envio(id_unico) != chave:
                continue
            if postado_em:
                return JA_MARCADO, cobrindo == "1"
            con.execute("UPDATE shopee_video_enviados SET postado_em = ? WHERE id_unico = ?", (momento, id_unico))
            return MARCADO, cobrindo == "1"
    return NAO_ACHADO, False


def trocar(chave, agora=None):
    """
    O Rafael tocou em Mandar outro ⏭️: o vídeo mandado (o de chave_do_envio) fica marcado como trocado, não conta no plano do
    dia, e a 2ª versão dele, se ainda vinha, não vem mais. O produto continua de lado como o dos outros mandados. Devolve
    True, ou False quando não achou, já foi trocado ou já foi postado.
    """
    momento = (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")
    with db.conexao() as con:
        _criar_tabela(con)
        abertos = [linha[0] for linha in con.execute(
            "SELECT id_unico FROM shopee_video_enviados WHERE status = 'enviado' AND COALESCE(postado_em, '') = '' "
            "AND COALESCE(trocado_em, '') = ''")]
        achado = next((id_unico for id_unico in abertos if chave_do_envio(id_unico) == chave), None)
        if achado is None:
            return False
        con.execute("UPDATE shopee_video_enviados SET trocado_em = ? WHERE id_unico = ?", (momento, achado))
    espera.desistir(achado)
    return True


def postados_cobrindo_o_robo(dia):
    """
    Os ids dos vídeos que saíram com o robô sem o celular e que o Rafael marcou como postados no dia
    (AAAA-MM-DD), na ordem em que ele marcou (P156 1).
    """
    with db.conexao() as con:
        _criar_tabela(con)
        return [linha[0] for linha in con.execute(
            "SELECT id_unico FROM shopee_video_enviados WHERE status = 'enviado' AND cobrindo = '1' "
            "AND postado_em LIKE ? ORDER BY postado_em, id_unico", (dia + "%",))]


def sem_postei_cobrindo_o_robo(dia):
    """Quantos vídeos mandados no dia (AAAA-MM-DD) com o robô sem o celular ainda estão sem o Postei ✅."""
    with db.conexao() as con:
        _criar_tabela(con)
        return con.execute("SELECT COUNT(*) FROM shopee_video_enviados WHERE status = 'enviado' AND cobrindo = '1' "
                           "AND enviado_em LIKE ? AND COALESCE(postado_em, '') = '' AND COALESCE(trocado_em, '') = ''",
                           (dia + "%",)).fetchone()[0]


def enviados_hoje(agora=None):
    """Os vídeos que o assistente mandou hoje no privado (os do grupo dos amigos e os que o Rafael trocou por outro não
    contam no plano do dia)."""
    with db.conexao() as con:
        _criar_tabela(con)
        return con.execute("SELECT COUNT(*) FROM shopee_video_enviados WHERE status = 'enviado' "
                           "AND enviado_em LIKE ? AND COALESCE(amigo, '') = '' AND COALESCE(trocado_em, '') = ''",
                           (hoje(agora) + "%",)).fetchone()[0]


def enviados_aos_amigos(agora=None):
    """(hoje, no total): os vídeos mandados no grupo dos amigos (amigos_shopee_video), para o painel dele."""
    with db.conexao() as con:
        _criar_tabela(con)
        hoje_, total = con.execute(
            "SELECT COALESCE(SUM(enviado_em LIKE ?), 0), COUNT(*) FROM shopee_video_enviados WHERE status = 'enviado' "
            "AND COALESCE(amigo, '') != ''", (hoje(agora) + "%",)).fetchone()
    return int(hoje_), int(total)


# --- Produtos ---

async def produtos_do_link(link):
    """
    (produtos, destino): produtos = lista de {nome, preco, comissao, imagem, vendas, nota, item} na ordem de
    adicionar (menor preço; no empate, maior comissão), vazia quando o link é de um
    vídeo da Shopee Vídeo (os produtos ficam no próprio vídeo) ou a API não respondeu.
    destino = o endereço para o Rafael abrir.
    """
    destino = await api_shopee.link_para_converter(link)
    produto = api_shopee.produto_do_link(destino)
    if api_shopee.eh_video(destino) or not produto:
        return [], link
    loja, item = re.search(r"/product/(\d+)/(\d+)", produto).groups()
    dados = await _consultar_produto(loja, item)
    if not dados:
        return [], link
    return ordenar_produtos([{**dados, "item": item}]), link


async def _consultar_produto(loja, item):
    # Números direto na consulta: declarar a variável como Int64 dá "wrong type".
    consulta = (f"query {{ productOfferV2(shopId: {int(loja)}, itemId: {int(item)}, limit: 1) "
                f"{{ nodes {{ productName priceMin priceMax {api_shopee.CAMPOS_DA_COMISSAO} imageUrl sales "
                f"ratingStar shopName }} }} }}")
    headers, corpo = api_shopee.gerar_headers_e_payload({"query": consulta})
    try:
        async with aiohttp.ClientSession() as sessao:
            async with sessao.post(URL_API, headers=headers, data=corpo) as resp:
                dados = await resp.json(content_type=None)
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] A API de afiliado não respondeu: {type(e).__name__}")
        return None
    nos = (((dados or {}).get("data") or {}).get("productOfferV2") or {}).get("nodes") or []
    if not nos:
        return None
    no = nos[0]
    if precos_vistos.capacidade_falsa(no):
        # O vídeo do pen drive de capacidade falsa fica de lado, como o de link que não diz o produto.
        logger.info("🚫 [Shopee Vídeo] O produto do link é de capacidade falsa pelo preço: fica de lado.")
        return None
    # Os vendidos e a nota do anúncio pesam na escolha do vídeo do robô (P308 1).
    return {"nome": no.get("productName") or "", "preco": _numero(no.get("priceMin")),
            "comissao": api_shopee.porcento_no_video(no), "imagem": no.get("imageUrl") or "",
            "vendas": int(_numero(no.get("sales"))), "nota": _numero(no.get("ratingStar")), "loja": no.get("shopName") or ""}


def _numero(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return 0.0


def ordenar_produtos(produtos):
    """Menor preço primeiro; no empate, a maior comissão (regra do Rafael)."""
    return sorted(produtos, key=lambda p: (p["preco"], -p["comissao"]))


# --- Os links a mais (P283 1) ---
# O mesmo produto do vídeo em outras lojas, como os produtos a mais do robô (P59), sem o celular: as buscas da API pelo
# nome (por maior comissão e por mais vendidos, como a troca da P33), os de nome parecido e de preço que pode caber
# na faixa do mais barato (P284 1), e a IA confere pela foto quais são o mesmo item, da mesma cor (P142 1). Dos
# confirmados, só os que custam no máximo MAIS_CARO_QUE_O_MAIS_BARATO% a mais que o mais barato deles e do produto do
# vídeo, do que paga mais por venda para o que paga menos; o do vídeo vai sempre, em 1º.
# Até LINKS_DO_VIDEO links com o do vídeo: o teto, não a meta. No vídeo de link de vídeo (Ver Produtos), nenhum. Nos
# vídeos do Rafael, os links a mais seguem os produtos a mais do robô (desligados no painel ou com os pontos que deixam
# só o produto do vídeo, P145, nenhum); os amigos postam na conta deles. Escolhas do Rafael (22/11, P283 1 e P284 1):
# DECISOES.md, Shopee Vídeo.
LINKS_DO_VIDEO = 6
PROCESSO_DOS_LINKS = "assistente: links a mais"


async def links_a_mais(video, produtos, do_rafael=True):
    """
    Até LINKS_DO_VIDEO - 1 anúncios do mesmo produto do vídeo em outras lojas, conferidos pela IA pela foto, do que
    paga mais por venda para o que paga menos: [{nome, preco, comissao, endereco, item}]. Nenhum sem o produto do
    link ou o preço dele, sem a foto do anúncio, sem nenhum de nome e preço parecidos, sem a confirmação da IA e, nos
    vídeos do Rafael (do_rafael), com os produtos a mais do robô fora. Um erro aqui nunca derruba o envio.
    """
    if not produtos or not produtos[0].get("preco"):
        return []
    # O robô importa este módulo: os imports ficam aqui dentro.
    import postador_shopee_video as ps
    import robo_shopee_video as robo

    def anotar(resultado, detalhe=""):
        registro_processos.registrar("shopee_video", PROCESSO_DOS_LINKS, resultado, detalhe, ok=None)

    try:
        motivo = robo.sem_os_a_mais() if do_rafael else None
        if motivo:
            anotar(*motivo)
            return []
        original = produtos[0]
        capa = await asyncio.to_thread(robo.foto_do_anuncio, original.get("imagem"))
        if not capa:
            anotar("nenhum - sem a foto do anúncio")
            return []
        ofertas = []
        for ordem in robo.ORDENS_DA_TROCA:
            ofertas.extend(await api_shopee.buscar_ofertas_shopee(robo.termo_da_busca(original["nome"]),
                                                                  limite=robo.OFERTAS_NA_BUSCA, sort_type=ordem))
        parecidas = [(None, oferta) for oferta in ofertas
                     if ps.parecido_entre([oferta.get("productName") or ""], original["nome"])[0]
                     >= robo.PARECIDO_NA_BUSCA]
        fora_do_preco = {}
        candidatos = robo.candidatos_da_foto(original, original.get("item"), parecidas, fora_do_preco)
        # Os mais baratos que o do vídeo também vão à IA: são eles que dão o começo da faixa (P284 1).
        baratos = sorted((c for c in candidatos if c["preco"] < original["preco"]),
                         key=lambda c: c["preco"])[:robo.MAIS_BARATOS_NA_IA]
        escolhidos = baratos + [c for c in candidatos if c not in baratos][:robo.CANDIDATOS_DOS_ESPACOS - len(baratos)]
        fotos = []
        for candidato in escolhidos:
            foto = await asyncio.to_thread(robo.foto_do_anuncio, candidato["imagem"])
            if foto:
                fotos.append((candidato, foto))
        # O registro diz por que os de nome parecido não foram à IA (mais caros, repetidos, sem a nota ou os
        # vendidos, o próprio produto do vídeo) e quantas fotos não baixaram: só números.
        sem_foto = len(escolhidos) - len(fotos)
        contagem = (f"{len(ofertas)} na busca, {len(parecidas)} de nome parecido"
                    f"{robo.fora_do_preco_em_texto(fora_do_preco)}, {len(fotos)} na IA"
                    + (f", {sem_foto} sem a foto" if sem_foto else ""))
        if not fotos:
            anotar("nenhum - sem a foto dos anúncios" if escolhidos else "nenhum - nenhum de nome e preço parecidos",
                   contagem)
            return []
        de_outra_cor, recusas = set(), {}
        posicoes, motivo_da_ia = await asyncio.to_thread(ps.ia_confere_iguais, video, original["nome"],
                                                         [(c["nome"], f) for c, f in fotos], capa=capa,
                                                         recusas=recusas, precos=[c["preco"] for c, _f in fotos],
                                                         preco_do_post=original["preco"], outra_cor=de_outra_cor)
        if not posicoes and "outro produto" not in recusas:
            # A IA não respondeu (ou faltou o vídeo para ela ver): o motivo é um texto fixo do código, nunca o que a
            # IA escreveu, que só existe quando ela responde.
            anotar("nenhum - sem a resposta da IA", f"{contagem} - {motivo_da_ia}")
            return []
        chaves = ("nome", "preco", "comissao", "endereco", "valor", "item")
        confirmados = [{chave: fotos[i][0][chave] for chave in chaves}
                       for i in posicoes if robo.OUTRA_COR_NOS_PRODUTOS or i not in de_outra_cor]
        # O mesmo modelo em outra cor fica de fora (P142 1): contado à parte, para não parecer recusa da IA.
        fora_pela_cor = len(posicoes) - len(confirmados)
        da_faixa = sorted(robo.na_faixa([original["preco"]], confirmados), key=lambda p: -p["valor"])
        mais = [{chave: p[chave] for chave in ("nome", "preco", "comissao", "endereco", "item")}
                for p in da_faixa][:LINKS_DO_VIDEO - 1]
        contagem += (f", {len(confirmados)} confirmados, "
                     f"{len(confirmados) - len(da_faixa)} fora da faixa do mais barato"
                     + (f", {fora_pela_cor} de outra cor" if fora_pela_cor else ""))
        anotar(f"{len(mais)} a mais" if mais else "nenhum - fora da faixa do mais barato" if confirmados
               else "nenhum - só de outra cor" if fora_pela_cor else "nenhum - a IA não confirmou nenhum", contagem)
        return mais
    except Exception as e:
        anotar("erro", type(e).__name__)
        logger.warning(f"⚠️ [Shopee Vídeo] Os links a mais não saíram: {type(e).__name__}")
        return []


# A etiqueta dos links que vão ao grupo dos amigos (etiquetas_dos_links).
DO_GRUPO_DOS_AMIGOS = [api_shopee.ETIQUETA_GRUPO_DOS_AMIGOS, etiquetas_dos_links.VIDEO]


async def com_os_links(mais, etiqueta):
    """
    Os links a mais com o link curto, o que o app abre, na etiqueta de quem vai abrir; o que fica sem o link curto
    sai da lista.
    """
    com_link = []
    for produto in mais:
        link = await api_shopee.converter_link_shopee(produto["endereco"], etiqueta, avisar_falha=False)
        if link and link != produto["endereco"]:
            com_link.append({**produto, "link": link})
    return com_link


# --- Texto da IA ---

# As mesmas regras das diretrizes em palavras leves. O filtro do Google recusa o pedido
# (PROHIBITED_CONTENT) quando o texto com nudez, exploração infantil e menores vai junto com
# um vídeo comum que mostra uma pessoa (máscara de cílios, folha depilatória, 25/10/2026).
# Da mais longa para a mais curta; o espaço casa também com a quebra de linha do arquivo.
# Escolha do Rafael (P28): DECISOES.md, Shopee Vídeo.
TROCAS_LEVES = [
    ("Qualquer sexualização, nudez ou roupa reveladora", "Qualquer conteúdo impróprio ou roupa inadequada"),
    ("Suicídio, automutilação e atos perigosos", "Saúde e atos perigosos"),
    ("qualquer coisa sexual com animais", "qualquer coisa imprópria com animais"),
    ("Violência e imagens chocantes", "Agressão e imagens chocantes"),
    ("Nudez, imitação de nudez", "Pouca roupa ou aparência de pouca roupa"),
    ("sexo sem consentimento", "conteúdo adulto"),
    ("exploração infantil", "conteúdo impróprio com crianças"),
    ("Menores de idade", "Crianças e adolescentes"),
    ("menores de idade", "crianças e adolescentes"),
    ("menores de 18 anos", "pessoas abaixo de 18 anos"),
    ("Nudez e sexo", "Conteúdo adulto"),
    ("menor em atividade", "criança em atividade"),
    ("linguagem sexual", "linguagem adulta"),
    ("beijo erótico", "beijo provocante"),
    ("ambiente íntimo", "ambiente particular"),
    ("partes íntimas", "partes do corpo"),
    ("violência realista", "cenas fortes"),
    ("mortos, feridas", "cenas tristes"),
    ("sexualizar", "provocar"),
    ("sexualização", "conteúdo impróprio"),
    ("fetiche", "conteúdo adulto"),
    ("Terrorismo", "Grupos extremistas"),
    ("se ferir", "se machucar"),
    ("violência", "agressão"),
    ("sexual", "adulto"),
    ("nudez", "pouca roupa"),
    ("abuso", "maus-tratos"),
]


def ler_diretrizes(leves=False):
    """O resumo das diretrizes; leves=True: as mesmas regras com TROCAS_LEVES."""
    try:
        with open(ARQUIVO_DIRETRIZES, encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        return ""
    if leves:
        for forte, leve in TROCAS_LEVES:
            texto = re.sub(r"\s+".join(map(re.escape, forte.split())), leve, texto)
    return texto


def produtos_proibidos():
    """
    A lista dos produtos proibidos na Shopee Vídeo, da seção dela no resumo das diretrizes, numa linha só: para quem
    escolhe o produto antes de ter o vídeo (o vídeo de IA, no flow_shopee_video). "" sem ela.
    """
    secao = re.search(r"^## Produtos proibidos na Shopee Vídeo\n(.*?)(?=^## )", ler_diretrizes(), re.M | re.S)
    itens = re.findall(r"^- \*\*[^*]+\*\* (.*?)(?=^- |\Z)", secao.group(1) if secao else "", re.M | re.S)
    return "; ".join(" ".join(item.split()).rstrip(".") for item in itens)


def montar_prompt(nome_produto="", leves=False, cupom="", anuncio=""):
    """
    O pedido do título e do comentário, com o nome e as hashtags do título nas palavras da busca (BUSCA_NO_TITULO,
    P341) e batendo com o produto do anúncio (anuncio, o nome dele: ANUNCIO_NO_TITULO). Com o cupom (o cupom do vídeo que
    vale agora, cupom_do_video), o comentário fala dele (CUPOM_NO_COMENTARIO, P314 1).
    """
    produto = f"Nome do produto, segundo o post (pode ajudar a identificar): {nome_produto}\n\n" if nome_produto else ""
    do_anuncio = ANUNCIO_NO_TITULO.format(anuncio=" ".join(anuncio.split())[:200]) if anuncio else ""
    return PROMPT.format(titulo_min=TITULO_MIN, titulo_max=TITULO_MAX, produto=produto,
                         busca_no_titulo=BUSCA_NO_TITULO + do_anuncio,
                         cupom_no_comentario=CUPOM_NO_COMENTARIO.format(cupom=cupom) if cupom else "",
                         diretrizes=ler_diretrizes(leves))


def cupom_do_video(agora=None):
    """
    O cupom do vídeo que vale agora, pela leitura do dia do robô em Meus Cupons (robo_shopee_video.cupom_do_video); ""
    sem ele (P314 1).
    """
    # O robô importa este módulo: o import fica aqui dentro.
    import robo_shopee_video
    return robo_shopee_video.cupom_do_video(agora)


def cupom_para_o_preco(preco, agora=None):
    """O cupom do vídeo com valor e mínimo que vale agora para o produto desse preço (robo.cupom_para_o_preco, P338
    1); None sem ele."""
    import robo_shopee_video
    return robo_shopee_video.cupom_para_o_preco(preco, agora)


def anotar_o_preco_no_comentario(texto, com_minimo, amigo=False):
    """
    O registro diz se o comentário pedido com o preço com o cupom disse esse preço (P338 1) ou, com o cupom restrito
    pelas Condições, se ficou sem valor em reais (P360 1): só a frase fixa (robo.resultado_do_preco).
    """
    import robo_shopee_video as robo
    resultado, detalhe = robo.resultado_do_preco(texto, com_minimo)
    # Um registrar por processo, com o nome fixo: o checkup confere cada processo pelo nome no código.
    if amigo:
        registro_processos.registrar("shopee_video", PROCESSO_DO_PRECO_NO_GRUPO, resultado, detalhe, ok=None)
    else:
        registro_processos.registrar("shopee_video", PROCESSO_DO_PRECO_NO_COMENTARIO, resultado, detalhe, ok=None)


def anotar_o_cupom_no_comentario(textos, amigo=False):
    """O registro diz se o comentário pedido com o cupom do vídeo falou dele (só a frase fixa, nunca o texto)."""
    import postador_shopee_video as ps
    falou = ps.fala_do_cupom((textos or {}).get("comentario"))
    resultado, detalhe = ("com o cupom", "") if falou else ("sem o cupom", "a IA não falou do cupom")
    # Um registrar por processo, com o nome fixo: o checkup confere cada processo pelo nome no código.
    if amigo:
        registro_processos.registrar("shopee_video", PROCESSO_DO_CUPOM_NO_GRUPO, resultado, detalhe, ok=None)
    else:
        registro_processos.registrar("shopee_video", PROCESSO_DO_CUPOM_NO_COMENTARIO, resultado, detalhe, ok=None)


async def comentario_curto(produto, titulo, cupom="", com_minimo=None, mostra=""):
    """
    O comentário para colar no padrão do comentário do robô depois do post (interacoes.gerar_proprio), diferente dos
    últimos dos vídeos do Rafael (a lista proprio_textos do robô), que passa a contar este também, para o seguinte não
    sair igual. Com o cupom (o cupom do vídeo que vale agora), fala dele; com o cupom com valor e mínimo que vale para
    o preço do produto (com_minimo, robo.cupom_para_o_preco), diz o preço com ele (P338 1), ou, restrito pelas
    Condições a produtos selecionados, fala dele sem o preço (P360 1). mostra: o que o vídeo mostra do produto (ler_resposta).
    None sem a resposta da IA.
    """
    # O robô importa este módulo: os imports ficam aqui dentro.
    import interacoes_shopee_video as interacoes
    import robo_shopee_video as robo
    recentes = robo.ler_estado().get("proprio_textos") or []
    texto = await interacoes.gerar_proprio(produto, titulo, recentes, **robo.cupons_para_a_ia(cupom, com_minimo),
                                           **({"mostra": mostra} if mostra else {}))
    if texto:
        def juntar(dados):
            textos = (dados.get("proprio_textos") or []) + [texto]
            dados["proprio_textos"] = textos[-robo.TEXTOS_GUARDADOS_DO_PROPRIO:]
        db.atualizar_config(robo.CHAVE_ESTADO, juntar)
    return texto


def anotar_o_comentario(curto, amigo=False):
    """O registro diz se o comentário para colar saiu curto ou foi o do Gem (só frases fixas, nunca o texto)."""
    onde = "grupo dos amigos" if amigo else "privado"
    registro_processos.registrar("shopee_video", PROCESSO_DO_COMENTARIO, "curto" if curto else "o do Gem",
                                 onde if curto else f"{onde} - sem a resposta da IA", ok=bool(curto))


# A recusa do Google no último textos_do_video, para o aviso ao Rafael (escolha dele, P29):
# o que o Google disse (api_gemini.ULTIMA_RECUSA) e "leves" = o que deu o pedido refeito
# com as regras em palavras leves ("passou", "recusado de novo" ou "sem resposta"). None
# se o Google não recusou.
ULTIMA_RECUSA = None

# O que cada código e cada categoria do Google quer dizer, em palavras simples.
CODIGOS_DO_GOOGLE = {
    "PROHIBITED_CONTENT": "conteúdo proibido (o Google não diz qual parte)",
    "BLOCKLIST": "palavra da lista proibida do Google",
    "SPII": "dado pessoal sensível",
    "SAFETY": "segurança",
    "IMAGE_SAFETY": "imagem imprópria",
}
CATEGORIAS_DO_GOOGLE = {
    "HARM_CATEGORY_SEXUALLY_EXPLICIT": "sexual",
    "HARM_CATEGORY_DANGEROUS_CONTENT": "perigoso",
    "HARM_CATEGORY_HARASSMENT": "assédio",
    "HARM_CATEGORY_HATE_SPEECH": "ódio",
    "HARM_CATEGORY_CIVIC_INTEGRITY": "política",
}
NIVEIS_DO_GOOGLE = {"HIGH": "alto", "MEDIUM": "médio", "LOW": "baixo", "NEGLIGIBLE": "mínimo"}


def texto_da_recusa(recusa, produto=""):
    """O aviso do vídeo recusado pelo Google: o produto, o que o Google disse e o pedido refeito."""
    codigos = ", ".join(f"{CODIGOS_DO_GOOGLE.get(c, c)} ({c})" for c in recusa.get("codigos") or []) or "sem código"
    categorias = ", ".join(f"{CATEGORIAS_DO_GOOGLE.get(c, c)} ({NIVEIS_DO_GOOGLE.get(n, n)})"
                           for c, n in recusa.get("categorias") or [])
    leves = {
        "passou": "passou ✅: a causa era o texto das diretrizes no pedido, não o vídeo. O vídeo segue normalmente.",
        "recusado de novo": "recusado de novo ❌: o problema parece ser o próprio vídeo. Ele foi pulado.",
    }.get(recusa.get("leves"), "a IA não respondeu ⚠️ (tenta de novo mais tarde ou pula o vídeo).")
    return (f"🚫 Shopee Vídeo: o Google recusou o pedido do título deste vídeo.\n\n"
            f"Produto: {produto or 'não identificado'}\n"
            f"O que o Google disse: {codigos}\n"
            + (f"Categorias marcadas: {categorias}\n" if categorias else "")
            + f"\nPedido de novo com as regras em palavras leves: {leves}")


def recusado_pelo_conteudo():
    """A última análise de vídeo foi recusada pelo Google pelo conteúdo do pedido?"""
    return bool(api_gemini.BLOQUEIOS_DO_CONTEUDO & api_gemini.codigos_do_google(api_gemini.ULTIMO_ERRO_IA))


def ler_resposta(texto):
    """
    O JSON da IA como dict ({violacao, motivo, feito_por_ia, sinal_ia, bebida_alcoolica,
    em_uso, rosto, titulo, comentario}); None se não veio um JSON. feito_por_ia e bebida_alcoolica só valem
    com true de verdade. Na bebida alcoólica, o título já leva os avisos no fim. em_uso, rosto e logo ficam None
    quando a IA não diz true ou false (marca_do_em_uso, P374 1, e marca_do_rosto).
    """
    achado = re.search(r"\{.*\}", texto or "", re.S)
    if not achado:
        return None
    try:
        dados = json.loads(achado.group(0))
    except ValueError:
        return None
    if not isinstance(dados, dict):
        return None
    alcool = dados.get("bebida_alcoolica") is True
    em_uso, rosto, logo = dados.get("em_uso"), dados.get("rosto"), dados.get("logo")
    titulo = str(dados.get("titulo") or "")
    return {"violacao": bool(dados.get("violacao")), "motivo": str(dados.get("motivo") or "").strip(),
            "feito_por_ia": dados.get("feito_por_ia") is True, "sinal_ia": str(dados.get("sinal_ia") or "").strip(),
            "bebida_alcoolica": alcool, "em_uso": em_uso if isinstance(em_uso, bool) else None,
            "rosto": rosto if isinstance(rosto, bool) else None,
            "logo": logo if isinstance(logo, str) and logo in LOGOS_POR_CIMA else None,
            "mostra": " ".join(str(dados.get("mostra") or "").split())[:LETRAS_DO_QUE_MOSTRA],
            "titulo": titulo_com_avisos(titulo) if alcool and titulo.strip()
            else encaixar_titulo(sem_hashtag_repetida(com_os_acentos(titulo))),
            "comentario": str(dados.get("comentario") or "").strip()}


# Se o vídeo mostra o produto em uso ou parado, que a IA anota no mesmo pedido do título (o "em_uso" do PROMPT), no
# rascunho do robô e no vídeo que o modo assistente manda ao Rafael: "1" em uso, "0" parado, "" sem a resposta dela. A
# escolha do vídeo não muda; a análise de segunda compara as vendas dos dois tipos (vendas.texto_do_em_uso). Escolha do
# Rafael (11/12/2026, P374 1): DECISOES.md, Shopee Vídeo.
EM_USO, PARADO = "1", "0"


def marca_do_em_uso(textos):
    """A marca do tipo do vídeo pelos textos da IA (ler_resposta): EM_USO, PARADO ou "" sem a resposta (P374 1)."""
    em_uso = (textos or {}).get("em_uso")
    return EM_USO if em_uso is True else PARADO if em_uso is False else ""


# Se o rosto de alguém aparece no vídeo, que a IA anota no mesmo pedido ("rosto" do PROMPT): quem aparece num vídeo
# usado sem autorização pode denunciar, e a conta fica sem os links de afiliado por um tempo (a aula 13 do curso 3). Por
# enquanto só mede: a escolha do vídeo não muda, e a análise de segunda compara as vendas dos dois tipos
# (vendas.texto_do_rosto); com os números, o Claude pergunta ao Rafael se o robô prefere os sem rosto.
# Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Shopee Vídeo.
COM_ROSTO, SEM_ROSTO = "1", "0"


# O logo de uma loja, o @ do criador ou a marca d'água de outro app por cima do vídeo, que a IA anota no mesmo pedido
# ("logo" do PROMPT): a Shopee não recomenda vídeo de terceiros e proíbe a marca d'água de outro app, e o vídeo de
# 22/12/2026, às 18h52, tinha o logo de uma loja o tempo todo. Eles ficam de lado, e quase não fazem falta (no dia seguinte, 13
# de 13 vídeos vieram sem nada por cima); nas fontes do próprio Rafael, o @ pode ser o dele. Decisão do Claude pela P449 1
# (24/12/2026): DECISOES.md, Shopee Vídeo.
LOGOS_POR_CIMA = {"": "sem logo", "loja": "logo ou nome de loja", "criador": "@ ou nome do criador",
                  "app": "marca d'água de outro app"}
PROCESSO_DO_LOGO = "vídeo da fonte: logo por cima"


def logo_que_tira(textos, fonte):
    """O que o vídeo dos outros tem por cima e o deixa de fora ("logo ou nome de loja"), ou "" (também nas fontes dele)."""
    logo = (textos or {}).get("logo") or ""
    return LOGOS_POR_CIMA[logo] if logo and fonte not in apelacoes.FONTES_PROPRIAS else ""


# O vídeo feito por IA pede o Rótulo de conteúdo gerado por IA (P8). Quem diz é a IA que escreve o título ("feito_por_ia" do
# PROMPT) e, desde 23/12/2026, também a marca que a ferramenta grava no arquivo (videos.marca_de_ia): os vídeos de IA de
# agora parecem filmados, e ela deixou passar um com o disco da serra trocado. Desde 28/12/2026, também a estrela que a ferramenta do
# Google desenha no canto da imagem (estrela_da_ia), que fica quando o vídeo passa por um editor. Desde 31/12/2026, também o aviso que o
# próprio criador escreve ("Feito por IA", texto_do_criador). Desde 01/01/2027, também o ritmo de 24 quadros por segundo em que ele
# nasceu (videos.no_ritmo_da_ia). Decisões do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
PROCESSO_DO_FEITO_POR_IA = "vídeo da fonte: feito por IA"
SINAL_DO_ARQUIVO = "o arquivo do vídeo traz a marca da ferramenta de IA que o fez"
SINAL_DA_ESTRELA = "o canto da imagem traz a estrela da ferramenta de IA que o fez"
SINAL_DO_AVISO = "o criador escreveu no próprio vídeo que ele foi feito por IA"
SINAL_DO_RITMO = "o vídeo nasceu a 24 quadros por segundo, como os que uma IA faz (o celular grava a 30)"
SINAIS_NO_REGISTRO = {SINAL_DO_ARQUIVO: "pela marca no arquivo", SINAL_DA_ESTRELA: "pela estrela na imagem",
                      SINAL_DO_AVISO: "pelo aviso escrito no vídeo", SINAL_DO_RITMO: "pelos 24 quadros por segundo"}


def sinal_de_ia(arquivo):
    """
    O que mostra, no próprio vídeo, que uma IA o fez (SINAIS_NO_REGISTRO), sem perguntar à IA que olha a imagem; "" sem nada. Cada medida
    é feita uma vez por arquivo.
    """
    if videos.marca_de_ia(arquivo):
        return SINAL_DO_ARQUIVO
    with ThreadPoolExecutor(2) as ao_lado:
        aviso, ritmo = ao_lado.submit(texto_do_criador.avisa_que_e_de_ia, arquivo), ao_lado.submit(videos.no_ritmo_da_ia, arquivo)
        return (SINAL_DA_ESTRELA if estrela_da_ia.no_video(arquivo) else SINAL_DO_AVISO if aviso.result()
                else SINAL_DO_RITMO if ritmo.result() else "")


def marca_do_rosto(textos):
    """COM_ROSTO, SEM_ROSTO ou "" sem a resposta da IA."""
    rosto = (textos or {}).get("rosto")
    return COM_ROSTO if rosto is True else SEM_ROSTO if rosto is False else ""


def tamanho_no_app(texto):
    """
    O tamanho como o contador da Shopee conta (o "x/150" da legenda): cada emoji de fora
    do plano básico (💡, 👗) vale 2, como no Motorola em 23/10/2026 ("Teste 💡 ok 👗 fim ✨",
    18 caracteres, apareceu como 20/150).
    """
    return len((texto or "").encode("utf-16-le")) // 2


def _sem_acento(texto):
    return unicodedata.normalize("NFKD", str(texto or "").lower()).encode("ascii", "ignore").decode()


def sem_hashtag_repetida(titulo):
    """O título com cada hashtag uma vez só (a repetida, também com outro acento ou maiúscula, sai), na mesma ordem."""
    vistas, palavras = set(), []
    for palavra in str(titulo or "").split():
        chave = _sem_acento(palavra) if palavra.startswith("#") else ""
        if chave and chave in vistas:
            continue
        vistas.add(chave)
        palavras.append(palavra)
    return " ".join(palavras)


# As palavras de produto que a IA às vezes escreve sem o acento no nome do título ("Fritadeira Eletrica", em 23/12/2026), com
# o acento certo. A que é outra palavra sem o acento (pratica, publico, lá) fica de fora; as hashtags seguem sem acento, como
# as pessoas digitam. Decisão do Claude pela P449 1 (24/12/2026): DECISOES.md, Shopee Vídeo.
COM_ACENTO = {_sem_acento(palavra): palavra for palavra in (
    "acessório acessórios aço acrílica acrílicas acrílico acrílicos açúcar acústica acústico água ajustáveis ajustável algodão "
    "alumínio anéis antiaderência armário armários áudio automação automática automáticas automático automáticos avião balança "
    "balanças balcão básica básicas básico básicos bebê bebês biquíni biquínis blusão botão botões braço braços cabeça cabeças "
    "cadarço cadarços cães café cafés calça calçado calçados calção calças calções calendário calendários câmera câmeras caminhão cão "
    "cápsula cápsulas cartão cartões cerâmica chapéu chapéus cílios clássica clássico colchão coleção coleções cômoda cômodas "
    "compatíveis compatível conexão confortáveis confortável coração corações cordão cosméticos criança crianças crochê decoração "
    "decorações descartáveis descartável diversão dobráveis dobrável ecológica ecológicas ecológico ecológicos edição edições "
    "educação elástica elásticas elástico elásticos elétrica elétricas elétrico elétricos eletrônico eletrônicos escritório "
    "escritórios espaçosa espaçosas espaçoso espaçosos espátula espátulas essência essências estação estável extensão fáceis fácil "
    "finanças fixação flexíveis flexível fogão função funções giratória giratórias giratório giratórios hermética herméticas "
    "hermético herméticos hidratação hidráulica hidráulico higiênico hipoalergênica hipoalergênicas hipoalergênico hipoalergênicos "
    "iluminação impermeáveis impermeável inoxidáveis inoxidável laço laços lâmina lâminas lâmpada lâmpadas lápis laváveis lavável "
    "lenço lençóis lençol lenços líquido luminária luminárias macacão maçaneta maçanetas macramê mãe mães mágica mágicas mágico "
    "mágicos magnética magnéticas magnético magnéticos maiô maiôs mão mãos máquina máquinas mármore máscara máscaras metálica "
    "metálicas metálico metálicos móveis não óculos óleo óleos opção opções orgânica orgânicas orgânico orgânicos organização "
    "ortopédica ortopédico ortopédicos ótima ótimo pão película películas pincéis plástica plástico plásticos portáteis portátil "
    "precisão pressão proteção rápida rápidas rápido rápidos recarregáveis recarregável refeição refeições reforçada reforçadas "
    "reforçado reforçados régua réguas relógio relógios removíveis removível resistência retráteis retrátil reutilizáveis "
    "reutilizável rímel roupão roupões sandália sandálias sapatênis sintética sintéticas sintético sintéticos sofá sofás sucção sutiã "
    "sutiãs tábua tábuas também tática tático televisão tênis térmica térmicas térmico térmicos trança tranças tricô única único "
    "universitário utilitário vácuo válvula válvulas vedação ventilação versão vídeo visão você xícara xícaras").split()
    if _sem_acento(palavra) != palavra}


def com_os_acentos(titulo, anuncio=""):
    """
    O título com o acento que faltou nas palavras do nome do produto: as de COM_ACENTO e as de 4 letras ou mais que o anúncio
    escreve com ele. As hashtags ficam como vieram.
    """
    certas = {_sem_acento(palavra): palavra for palavra in re.findall(r"[^\W\d_]{4,}", str(anuncio or "").lower())
              if _sem_acento(palavra) != palavra}
    certas.update(COM_ACENTO)

    def com_acento(achada):
        palavra = achada.group()
        certa = certas.get(palavra.lower())
        if not certa:
            return palavra
        return certa.upper() if palavra.isupper() else certa.capitalize() if palavra[0].isupper() else certa
    return " ".join(palavra if palavra.startswith("#") else re.sub(r"[^\W\d_]+", com_acento, palavra)
                    for palavra in str(titulo or "").split())


# O comprimento da roupa: um exclui o outro, e a IA o vê errado no vídeo (a barra fora do quadro). O da manga, do cabo ou
# da alça não é o da roupa.
_COMPRIMENTOS = ("longo", "midi", "curto", "mini")
_ROUPA = re.compile(r"vestid|saia|macac|camisol|chemise|kimono|quimono|casac|cardig")
_NAO_E_DA_ROUPA = {"manga", "mangas", "cabo", "cano", "alca", "alcas", "barra", "pelo", "pelos", "cabelo"}


def _comprimento(palavra):
    """O comprimento (_COMPRIMENTOS) que a palavra diz, sozinha (Midi, longas) ou no fim da hashtag da roupa; "" sem ele."""
    limpa = re.sub(r"[^a-z]", "", _sem_acento(palavra))
    limpa = re.sub(r"(long|curt)[oa]s?$", r"\1o", re.sub(r"(midi|mini)s$", r"\1", limpa))
    if not palavra.startswith("#"):
        return limpa if limpa in _COMPRIMENTOS else ""
    return next((c for c in _COMPRIMENTOS if limpa.endswith(c) and _ROUPA.search(limpa)), "")


def _comprimentos_do(texto):
    """[(posição, o comprimento, a palavra)] da roupa no texto, sem os da manga, do cabo e parecidos."""
    palavras = str(texto or "").split()
    return [(i, _comprimento(palavra), palavra) for i, palavra in enumerate(palavras) if _comprimento(palavra)
            and re.sub(r"[^a-z]", "", _sem_acento(palavras[i - 1] if i else "")) not in _NAO_E_DA_ROUPA]


def com_o_comprimento_do_anuncio(titulo, anuncio):
    """
    O título da roupa com o comprimento do anúncio (longo, midi, curto ou mini) no lugar de outro que ele não diz, no
    nome e nas hashtags. O anúncio que não é de roupa, não diz nenhum ou diz mais de um não muda nada.
    """
    do_anuncio = {comprimento: re.sub(r"\W", "", palavra) for _i, comprimento, palavra in _comprimentos_do(anuncio)}
    if len(do_anuncio) != 1 or not _ROUPA.search(_sem_acento(anuncio)):
        return titulo
    (certo, no_anuncio), palavras = next(iter(do_anuncio.items())), str(titulo or "").split()
    for i, comprimento, palavra in _comprimentos_do(titulo):
        if comprimento == certo:
            continue
        if palavra.startswith("#"):
            # O fim da hashtag (#vestidomidi) vira o do anúncio.
            palavras[i] = re.sub(r"(?:midis?|minis?|long[oa]s?|curt[oa]s?)$", _sem_acento(no_anuncio), palavra,
                                 flags=re.IGNORECASE)
        else:
            sinais = re.search(r"\W*$", palavra).group()
            palavras[i] = (no_anuncio.capitalize() if palavra[0].isupper() else no_anuncio.lower()) + sinais
    return sem_hashtag_repetida(" ".join(palavras))


def encaixar_titulo(titulo, limite=TITULO_MAX):
    """O título dentro dos 150 do contador da Shopee: tira palavras do fim, nunca corta uma no meio."""
    titulo = " ".join(titulo.split())
    while tamanho_no_app(titulo) > limite and " " in titulo:
        titulo = titulo.rsplit(" ", 1)[0]
    while tamanho_no_app(titulo) > limite:
        titulo = titulo[:-1]
    return titulo


def titulo_com_avisos(titulo):
    """
    O título da bebida alcoólica, com os avisos no fim e tudo dentro dos 150: o título perde
    palavras do fim (as hashtags primeiro), os avisos nunca.
    """
    espaco = TITULO_MAX - tamanho_no_app(TEXTO_DOS_AVISOS) - 1
    return f"{encaixar_titulo(titulo, espaco)} {TEXTO_DOS_AVISOS}".strip()


# As palavras que a hashtag junta sem contar como palavra dela, e o quanto uma escrita errada se parece com a certa. A curta fica de
# fora: "sapatenis" se parece com "sapato" e "tênis" juntos, e está certa.
_SOLTAS = {"de", "da", "do", "das", "dos", "com", "sem", "para", "pra", "por", "em", "no", "na", "um", "uma"}
PARECIDA, LETRAS_PARA_CONFERIR = 0.88, 11


def _com_final(palavra):
    """O padrão da palavra com qualquer final e a ligação de depois: "piscinas de" na #piscinasdeplastico não é erro."""
    return re.escape(palavra[:-1] if len(palavra) > 4 else palavra) + "[a-z]{0,5}"


def _hashtag_certa(limpa, juntas):
    """A hashtag (sem acento, sem o #) que a IA quis escrever, das juntas ({escrita: as palavras dela}), ou "" quando ela não tem erro."""
    if len(limpa) < LETRAS_PARA_CONFERIR or not limpa.isalpha() or limpa in juntas:
        return ""
    nota, certa = max(((difflib.SequenceMatcher(None, limpa, junta).ratio(), junta) for junta in juntas), default=(0, ""))
    if nota < PARECIDA or re.fullmatch("".join(map(_com_final, juntas[certa])), limpa):
        return ""
    return certa


def com_as_hashtags_certas(titulo, anuncio="", agora=None):
    """
    O título sem a hashtag de uma data que não está perto (epocas.fora_da_hora: "#diadasmaes" em dezembro; a do produto que é dela, como a
    árvore de Natal, fica) e com a escrita errada ("#piscinaesinfatil") no lugar certo, pelas palavras do nome do produto e do anúncio.
    Decisão do Claude pela P449 1 (26/12/2026): DECISOES.md, Shopee Vídeo.
    """
    palavras_do_titulo = str(titulo or "").split()
    nome = " ".join(palavra for palavra in palavras_do_titulo if not palavra.startswith("#"))
    do_produto = list(dict.fromkeys(palavra for palavra in re.findall(r"[a-z]{3,}", _sem_acento(f"{nome} {anuncio}"))
                                    if palavra not in _SOLTAS))[:16]
    juntas = {palavra: (palavra,) for palavra in do_produto}
    juntas.update({a + b: (a, b) for a in do_produto for b in do_produto if a != b})
    tudo_junto, prontas, fora, erradas = "".join(re.findall(r"[a-z]+", _sem_acento(f"{nome} {anuncio}"))), [], 0, 0
    for palavra in palavras_do_titulo:
        if palavra.startswith("#"):
            limpa = _sem_acento(palavra).lstrip("#")
            if epocas.fora_da_hora(limpa, agora) and not epocas.fora_da_hora(tudo_junto, agora):
                fora += 1
                continue
            certa = _hashtag_certa(limpa, juntas)
            if certa:
                erradas, palavra = erradas + 1, f"#{certa}"
        prontas.append(palavra)
    if fora or erradas:
        registro_processos.registrar("shopee_video", PROCESSO_DAS_HASHTAGS, "corrigidas",
                                     f"{fora} de data longe, {erradas} escrita(s) errado", ok=None)
    return sem_hashtag_repetida(" ".join(prontas))


async def gerar_textos(arquivo, nome_produto="", leves=False, cupom="", anuncio=""):
    textos = ler_resposta(await api_gemini.analisar_video_gemini(arquivo, montar_prompt(nome_produto, leves, cupom,
                                                                                       anuncio)))
    if textos:
        textos["titulo"] = com_as_hashtags_certas(textos["titulo"], anuncio or nome_produto)
    if textos and anuncio:
        textos["titulo"] = com_os_acentos(textos["titulo"], anuncio)
        certo = encaixar_titulo(com_o_comprimento_do_anuncio(textos["titulo"], anuncio))
        if certo != textos["titulo"]:
            registro_processos.registrar("shopee_video", PROCESSO_DO_TITULO, "comprimento trocado pelo do anúncio", ok=True)
            textos["titulo"] = certo
    return textos


def com_a_marca_de_ia(textos, arquivo):
    """
    Os textos da IA com o feito_por_ia ligado quando o próprio vídeo mostra que uma IA o fez (sinal_de_ia), mesmo que a IA o tenha visto
    como filmado. O registro diz só como ele foi reconhecido.
    """
    if not textos:
        return textos
    sinal = sinal_de_ia(arquivo)
    como = SINAIS_NO_REGISTRO.get(sinal) or ("pelo que a IA viu" if textos.get("feito_por_ia") else "sem sinal")
    if sinal:
        textos.update(feito_por_ia=True, sinal_ia=textos.get("sinal_ia") or sinal)
    registro_processos.registrar("shopee_video", PROCESSO_DO_FEITO_POR_IA, como, ok=None)
    return textos


async def textos_do_video(arquivo, nome_produto="", cupom="", anuncio=""):
    """Os textos da IA para o vídeo (_pedir_os_textos), com o feito por IA que o próprio vídeo mostra (com_a_marca_de_ia)."""
    return await asyncio.to_thread(com_a_marca_de_ia, await _pedir_os_textos(arquivo, nome_produto, cupom, anuncio), arquivo)


async def _pedir_os_textos(arquivo, nome_produto="", cupom="", anuncio=""):
    """
    O texto da IA para o vídeo. Recusado pelo Google pelo conteúdo do pedido: pede mais uma
    vez com as regras em palavras leves (TROCAS_LEVES), e os textos dizem "regras_leves".
    Título abaixo de TITULO_MIN: pede mais uma vez e fica com o título mais longo; se
    continuar curto, vai assim mesmo, e a mensagem mostra o tamanho para o Rafael completar
    se quiser. O que promete (promessas.promessa) também é pedido de novo e, prometendo outra vez,
    perde a frase da promessa. Violação na segunda resposta também vale. Com o cupom (o cupom do vídeo que vale agora), o
    comentário fala dele, em todos os pedidos (P314 1); com o anuncio (o nome do anúncio do produto), o título bate com
    ele (ANUNCIO_NO_TITULO).
    Decisões do Rafael (P28 e o título curto): DECISOES.md, Shopee Vídeo.
    """
    global ULTIMA_RECUSA
    api_gemini.ULTIMO_ERRO_IA = None
    ULTIMA_RECUSA, leves = None, False
    extra = {**({"cupom": cupom} if cupom else {}), **({"anuncio": anuncio} if anuncio else {})}
    textos = await gerar_textos(arquivo, nome_produto, **extra)
    if textos is None and recusado_pelo_conteudo():
        logger.info("🔁 [Shopee Vídeo] O Google recusou o pedido pelo conteúdo; pedindo de novo com as "
                    "regras em palavras leves.")
        recusa, leves = dict(api_gemini.ULTIMA_RECUSA or {}), True
        textos = await gerar_textos(arquivo, nome_produto, leves=True, **extra)
        if textos:
            textos["regras_leves"] = True
        recusa["leves"] = "passou" if textos else "recusado de novo" if recusado_pelo_conteudo() else "sem resposta"
        ULTIMA_RECUSA = recusa
    if textos and textos.get("logo") is not None:
        registro_processos.registrar("shopee_video", PROCESSO_DO_LOGO, LOGOS_POR_CIMA[textos["logo"]], ok=None)
    if not textos or textos["violacao"] or not textos["titulo"]:
        return textos
    produto = anuncio or nome_produto
    promete = bool(promessas.promessa(textos["titulo"], produto))
    if tamanho_no_app(textos["titulo"]) >= TITULO_MIN and not promete:
        return textos
    logger.info(f"🔁 [Shopee Vídeo] Título com {tamanho_no_app(textos['titulo'])} caracteres (mínimo {TITULO_MIN})"
                f"{' e uma promessa' if promete else ''}; pedindo de novo à IA.")
    outra = await gerar_textos(arquivo, nome_produto, leves=leves, **extra)
    if outra and leves:
        outra["regras_leves"] = True
    if outra and outra["titulo"]:
        ainda = bool(promessas.promessa(outra["titulo"], produto))
        if outra["violacao"] or (promete and not ainda) or (
                promete == ainda and tamanho_no_app(outra["titulo"]) > tamanho_no_app(textos["titulo"])):
            textos = outra
    if promete:
        antes = textos["titulo"]
        textos["titulo"] = sem_a_promessa(antes, produto)
        registro_processos.registrar(
            "shopee_video", PROCESSO_DA_PROMESSA_NO_TITULO,
            "a promessa ficou" if promessas.promessa(textos["titulo"], produto) else
            "outro título" if textos["titulo"] == antes else "a frase da promessa saiu", ok=None)
    return textos


def sem_a_promessa(titulo, produto=""):
    """O título sem as frases que prometem (promessas.promessa); quando só sobrariam as hashtags, ele fica como veio."""
    partes = re.split(r"(?<=[.!?])\s+|\s+(?=#)", titulo)
    certas = [parte for parte in partes if not promessas.promessa(parte, produto)]
    return " ".join(certas) if any(not parte.startswith("#") for parte in certas) else titulo


# --- O nome de cada produto no vídeo (P265 1) ---
# Na janela "Editar informações do produto" que o Adicionar abre, o app deixa trocar o nome que o vídeo mostra no
# cartão do produto (de 10 a 255 letras; com o campo vazio, vai o nome do anúncio). Escolha do Rafael (21/11, P265 1):
# cada produto do post ganha um nome curto da IA, que destaca o produto e ajuda a vender, fiel ao anúncio, sem marca
# nem personagem (diretriz 7: o nome genérico) e sem promoção inventada (diretriz 14); o modo assistente manda o nome
# junto, para ele colar. DECISOES.md, Shopee Vídeo.
LETRAS_DO_NOME_NO_VIDEO = (20, 40)
# A régua de quem confere o nome na tela (o robô, na tela final e no Tirar Produto): sem os sinais e os emojis, pelo
# menos LETRAS_MINIMAS_DO_NOME (a do nome cortado, postador_shopee_video.TAMANHO_MINIMO_DO_NOME); e no máximo
# LETRAS_MAXIMAS_DO_NOME no contador da Shopee (cada emoji vale 2), para caber no cartão do vídeo.
LETRAS_MINIMAS_DO_NOME = 15
LETRAS_MAXIMAS_DO_NOME = 45
# Preço, promoção e frete nunca vão no nome (diretriz 14): a IA é avisada, e o nome com um deles fica de fora.
PALAVRAS_DE_PROMOCAO = ("desconto", "promoç", "promoc", "frete", "grátis", "gratis", "oferta", "cupom", "barat",
                        "liquida", "queima", "imperdível", "imperdivel", "black friday", "r$", "%")
PROMPT_DOS_NOMES = """Você escreve o nome que aparece no cartão do produto de um vídeo da Shopee Vídeo. \
Para cada nome de anúncio da lista abaixo, escreva um nome novo que destaque o produto e ajude a vender, \
seguindo todas as regras:
1. De {minimo} a {maximo} letras, contando os espaços, terminado com um emoji que combine com o produto \
(ex.: o anúncio "Caneca Personagem X Presente Geek Nerd Colecionável Pronta Entrega" vira "Caneca Geek \
Colecionável para Presente ☕").
2. Primeiro o que o produto é; depois a vantagem principal que o nome do anúncio diz.
3. Fiel ao anúncio: só o que o nome do anúncio diz. Não invente material, tamanho, quantidade, cor, função, \
garantia nem resultado.
4. Sem marca, logo, slogan, personagem, time, filme, desenho, artista ou nome de loja: use o nome genérico \
(diretriz 7 da Shopee Vídeo; ex.: "Copo Térmico", não a marca do copo).
5. Sem preço, desconto, promoção, frete, cupom, porcentagem ou urgência (diretriz 14: nada de promoção \
inventada nem informação falsa).
6. Português do Brasil, com a ortografia certa, sem hashtag e sem o nome inteiro em CAIXA ALTA.
7. Cada produto com um nome diferente dos outros da lista, mesmo quando são o mesmo item de lojas diferentes.
{pelo_titulo}
Responda SOMENTE com um JSON, sem nada antes ou depois: uma lista com um objeto por produto, na ordem da lista, \
cada um com "n" (o número do produto), "nome" (o nome novo) e "tirados" (as marcas, os personagens e os nomes de \
loja que estavam no nome do anúncio e ficaram de fora; [] sem nenhum).

Produtos:
{produtos}"""


# O anúncio às vezes chama o produto por outro nome: em 31/12/2026, um vídeo com o título "Spray Fixador de Maquiagem" foi com "Primer Facial"
# no cartão, e quem viu o vídeo procura no cartão o que o título diz.
NOMES_PELO_TITULO = """8. O vídeo vai com este título, já conferido com a imagem: "{titulo}". O produto 1 é o do vídeo: o nome dele, e o \
de todo item da lista que é o mesmo produto, chama o produto como o título chama, para quem viu o vídeo reconhecer o que está no \
cartão (ex.: com o título "Spray fixador de maquiagem", o anúncio "Primer Facial Longa Duração" vira "Spray Fixador de Maquiagem ✨", \
e não "Primer Facial"). O nome do anúncio completa o que ele diz, sem contrariar o título, e os outros produtos da lista seguem só o \
anúncio deles.
"""


def letras_do_nome(texto):
    """O nome como o robô o compara na tela: sem caixa, sem os sinais e sem os emojis (ps._nome_normal)."""
    texto = unicodedata.normalize("NFKC", str(texto or "")).casefold()
    return " ".join("".join(c if c.isalnum() else " " for c in texto).split())


def nome_valido(nome, tirados=()):
    """
    O nome da IA pode ir ao cartão do produto? Do tamanho da régua (LETRAS_MINIMAS_DO_NOME e LETRAS_MAXIMAS_DO_NOME),
    sem preço, promoção nem frete (PALAVRAS_DE_PROMOCAO), sem hashtag e sem as marcas e os personagens que a própria IA
    disse ter tirado (tirados).
    """
    nome = " ".join(str(nome or "").split())
    if len(letras_do_nome(nome)) < LETRAS_MINIMAS_DO_NOME or tamanho_no_app(nome) > LETRAS_MAXIMAS_DO_NOME:
        return False
    if "#" in nome or any(palavra in nome.casefold() for palavra in PALAVRAS_DE_PROMOCAO):
        return False
    palavras = f" {letras_do_nome(nome)} "
    return not any(f" {tirado} " in palavras for tirado in (letras_do_nome(t) for t in tirados or ()) if tirado)


def ler_os_nomes(resposta, nomes):
    """
    {nome do anúncio: nome da IA} da resposta (a lista em JSON), na ordem de nomes: só os que passam na régua
    (nome_valido) e sem repetir um nome (o 2º produto com o mesmo nome fica com o do anúncio). {} sem a lista.
    """
    achado = re.search(r"\[.*\]", resposta or "", re.S)
    try:
        itens = json.loads(achado.group(0)) if achado else []
    except ValueError:
        return {}
    novos, vistos = {}, set()
    for item in itens if isinstance(itens, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            n = int(item.get("n"))
        except (TypeError, ValueError):
            continue
        nome = " ".join(str(item.get("nome") or "").split()).strip("\"'“”")
        tirados = [str(t) for t in item.get("tirados") or [] if isinstance(t, str)] \
            if isinstance(item.get("tirados"), list) else []
        if not 1 <= n <= len(nomes) or nomes[n - 1] in novos or not nome_valido(nome, tirados):
            continue
        if letras_do_nome(nome) in vistos:
            continue
        vistos.add(letras_do_nome(nome))
        novos[nomes[n - 1]] = nome
    return novos


async def nomes_no_video(nomes, titulo=""):
    """
    O nome que cada produto leva no cartão do vídeo (P265 1): {nome do anúncio: nome da IA}, num pedido só para a lista
    toda, só com os que passam na régua (ler_os_nomes); {} sem a resposta da IA. O que fica de fora vai com o nome do
    anúncio, como antes. Com o título do vídeo, o cartão chama o produto como ele (NOMES_PELO_TITULO).
    """
    nomes = [nome for nome in dict.fromkeys(str(n or "").strip() for n in nomes or ()) if nome]
    if not nomes:
        return {}
    lista = "\n".join(f"{n}. {nome}" for n, nome in enumerate(nomes, 1))
    # Só a frase do título: as hashtags não dizem o que o produto é.
    dito = " ".join(str(titulo or "").split("#")[0].replace('"', "").split())
    resposta = await api_gemini.gerar_texto_gemini(PROMPT_DOS_NOMES.format(
        minimo=LETRAS_DO_NOME_NO_VIDEO[0], maximo=LETRAS_DO_NOME_NO_VIDEO[1], produtos=lista,
        pelo_titulo=NOMES_PELO_TITULO.format(titulo=dito) if dito else ""))
    return ler_os_nomes(resposta, nomes)


# --- Mensagem ---

def _reais(valor):
    return f"R$ {valor:.2f}".replace(".", ",")


def _porcento(valor):
    """A taxa em %, como se escreve: 1,5%, 3% ou 12,5%."""
    return f"{valor:.1f}".replace(".0", "").replace(".", ",") + "%"


def _linha_do_produto(produto):
    # A comissão do vídeo da Shopee Vídeo, a da Shopee mais a extra do vendedor (P297 1: api_shopee.comissao_no_video).
    return f"{html.escape(produto['nome'])}: {_reais(produto['preco'])}, comissão {_porcento(produto['comissao'])}"


def _passo_do_nome(produtos, nomes):
    """
    O nome da IA de cada produto, para o Rafael colar em Nome do produto, na janela que o Adicionar abre, antes do
    Feito (P265 1); "" sem nenhum. O produto sem o nome da IA fica com o do anúncio (o campo vazio).
    """
    no_video = [nomes.get(p["nome"], "") for p in produtos]
    if not any(no_video):
        return ""
    if len(no_video) == 1:
        lista = f"<code>{html.escape(no_video[0])}</code>"
    else:
        lista = "\n".join(f"{n}. " + (f"<code>{html.escape(nome)}</code>" if nome
                                      else "fica o nome do anúncio (deixe o campo vazio)")
                          for n, nome in enumerate(no_video, 1))
    return ("🏷️ <b>Nome no vídeo:</b> na janela que abre no Adicionar, toque em Nome do produto, cole o nome "
            f"(toque para copiar) e depois em Feito.\n{lista}\n")


# A chave Permitir a reutilização da última tela, que o app abre ligada (a 1ª das chaves de lá): os passos lembram de
# desligá-la antes do Postar, no privado e no grupo dos amigos, como o robô faz nos posts dele (P408 1 e P409 1).
# Decisão do Rafael: DECISOES.md, Shopee Vídeo.
LEMBRETE_DA_REUTILIZACAO = ("🔒 <b>Na última tela, antes de Postar,</b> desligue <b>Permitir a reutilização</b> "
                            "(a 1ª chave).\n")


def montar_mensagem(textos, produtos, link, mudo=False, cobrindo=False, nomes=None, amigo="", mais=(), narrado=False,
                    escolha=None, conferencia="", id_unico=""):
    """
    A mensagem do privado, em passos na ordem de fazer, com título e comentário para
    copiar com um toque: salvar o vídeo, favoritar o produto, postar, comentar e tocar em
    Postei ✅ (o botão da mensagem; com cobrindo=True, o robô está sem o celular, e o passo diz
    que o vídeo conta no plano do dia dele, P156 1). nomes ({nome do anúncio: nome da IA}): o nome de
    cada produto no vídeo, para copiar no Adicionar (P265 1). amigo (a menção, em HTML): a mensagem vai ao
    grupo dos amigos, chamando o amigo, sem o Postei ✅, que é do plano do Rafael (P277 1). mais ([{nome, preco,
    comissao, link}]): o mesmo produto em outras lojas, depois do produto do vídeo, cada um com o seu link (P283 1).
    Favoritar vem antes de postar: abrir o link do produto no meio da postagem tira o
    Rafael da tela de postar, e ele perde o que já fez. Com mudo=True (o vídeo que vai não
    tem som: o editado já leva a música de fundo, P55), o passo de postar lembra de pôr uma
    música da Shopee (P48). Com narrado=True (o vídeo vai com a narração por voz de IA, P355 1) ou com o vídeo que a IA
    viu que foi feito por IA (textos["feito_por_ia"]), o passo de postar lembra de ligar o Rótulo de conteúdo gerado por
    IA na tela final (P8). Toda mensagem, também a
    do grupo dos amigos, lembra de desligar a Permitir a reutilização na tela final (P409 1). Os botões que vão embaixo
    são os de botoes_da_postagem. escolha: por que este vídeo veio antes dos outros (linha_da_escolha), só no privado, como o
    id_unico, que diz de onde ele veio (linha_de_onde_veio).
    conferencia: CONFERIDO ou SEM_CONFERIR, a linha da comparação do produto do link com o vídeo.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    mais = list(mais or ())
    if len(produtos) == 1 and mais:
        linhas = [f"{i}. {_linha_do_produto(p)}\n🔗 {html.escape(l)}"
                  for i, (p, l) in enumerate([(produtos[0], link)] + [(p, p["link"]) for p in mais], 1)]
        favoritar = ("2️⃣ <b>Favorite os produtos</b> ❤️ (o do vídeo e o mesmo produto em outras lojas)\n"
                     + "\n".join(linhas) + "\nAbra cada link, toque no coração e volte aqui.")
        adicionar = "Adicionar Produto → Minhas Curtidas → os produtos, na ordem da lista → Postar."
    elif len(produtos) == 1:
        favoritar = (f"2️⃣ <b>Favorite o produto</b> ❤️\n{_linha_do_produto(produtos[0])}\n"
                     f"🔗 {html.escape(link)}\nAbra, toque no coração e volte aqui." + ("" if amigo else dica_do_destaque(escolha)))
        adicionar = "Adicionar Produto → Minhas Curtidas → o produto → Postar."
    elif produtos:
        linhas = [f"{i}. {_linha_do_produto(p)}" for i, p in enumerate(produtos, 1)]
        favoritar = ("2️⃣ <b>Favorite os produtos</b> ❤️\n" + "\n".join(linhas)
                     + f"\n🔗 {html.escape(link)}\nAbra, toque no coração e volte aqui.")
        adicionar = "Adicionar Produto → Minhas Curtidas → os produtos, na ordem da lista → Postar."
    else:
        favoritar = ("2️⃣ <b>Favorite os produtos</b> ❤️\n"
                     "Abra o link e, em Ver Produtos, favorite só os que o criador vinculou ao vídeo "
                     "(nunca os de Você Também Pode Gostar). Depois volte aqui.\n"
                     f"🔗 {html.escape(link)}")
        adicionar = ("Adicionar Produto → Minhas Curtidas → os produtos: o de menor preço primeiro; "
                     "no empate, o de maior comissão → Postar.")

    tamanho = tamanho_no_app(textos["titulo"])
    curto = f", abaixo de {TITULO_MIN} ⚠️" if tamanho < TITULO_MIN else ""
    alcool = ("🔞 <b>Bebida alcoólica:</b> os 3 avisos da Shopee já estão na capa (a foto do começo do vídeo) e "
              "no fim do título. Deixe a capa no 1º quadro e não tire os avisos do título.\n"
              if textos.get("bebida_alcoolica") else "")
    musica = ("🔇 <b>Vídeo sem som:</b> na tela de edição, a que vem depois do Próximo, toque em Adicionar "
              "Música, escolha uma música da Shopee e toque em Próximo.\n" if mudo else "")
    # O vídeo do grupo feito por IA pede o mesmo rótulo que o robô liga sozinho nos dele (P8): sem ele, a Shopee pune.
    # Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
    de_ia = (("🎙️ <b>Narração por voz de IA:</b>", "a voz do vídeo é de IA") if narrado else
             ("🤖 <b>Vídeo feito por IA:</b>", "a imagem do vídeo é de IA") if textos.get("feito_por_ia") else None)
    rotulo = (f"{de_ia[0]} na última tela, antes de Postar, ligue o Rótulo de conteúdo gerado por IA ({de_ia[1]}).\n"
              if de_ia else "")
    postei = ("" if amigo else f"\n\n5️⃣ <b>Postou?</b> Toque em <b>{BOTAO_POSTEI}</b> aqui embaixo."
              + (" O robô está sem o celular, e este vídeo conta no plano de hoje dele: na volta, ele prepara só o "
                 "que falta para fechar o dia." if cobrindo else ""))
    return (
        (f"🎬 {amigo}, a sua postagem para a Shopee Vídeo está pronta\n" if amigo
         else "🎬 <b>Postagem pronta para a Shopee Vídeo</b>\n" + (linha_de_onde_veio(id_unico, escolha) if id_unico else "")
         + linha_da_escolha(escolha))
        + "Siga na ordem: abrir o link no meio da postagem faz a Shopee perder o que você já fez. Os botões embaixo "
        "abrem o produto e copiam cada texto com um toque.\n\n"
        "1️⃣ <b>Salve o vídeo</b> acima na galeria.\n\n"
        f"{conferencia}{favoritar}\n\n"
        "3️⃣ <b>Poste:</b> Shopee → Eu → Criadores e Afiliados → Perfil em Shopee Vídeo → "
        "Postar vídeo → escolha o vídeo → Próximo.\n"
        f"{musica}"
        f"{rotulo}"
        f"{LEMBRETE_DA_REUTILIZACAO}"
        f"{alcool}"
        f"📝 <b>Título</b> ({tamanho} caracteres{curto}; toque para copiar):\n"
        f"<code>{html.escape(textos['titulo'])}</code>\n"
        f"{adicionar}\n"
        f"{_passo_do_nome(produtos + mais, nomes or {})}\n"
        "4️⃣ <b>Depois de postar, comente</b> no vídeo (toque para copiar):\n"
        f"<code>{html.escape(textos['comentario'])}</code>"
        f"{postei}"
    )


# --- Envio ---

# As frases do envio no privado que o grupo dos amigos também lê (o pedido do Rafael no grupo, P281 1).
MANDADO_NO_PRIVADO = "postagem mandada no seu privado"
# A skill em todas as edições (P434 1): o vídeo preparado espera a edição do Claude e vai, editado por ele ou, sem ele a
# tempo, com a edição normal, pela tarefa de cada minuto do espera_do_claude.
ESPERANDO_O_CLAUDE = "vídeo preparado, esperando a edição do Claude"
# O status do vídeo que espera o Claude no registro dos mandados: ele não volta à fonte e conta como mandado ao amigo e
# como vídeo já usado enquanto espera; entregue, vira "enviado".
STATUS_ESPERANDO = "esperando_o_claude"
# O do vídeo pronto na gaveta do grupo dos amigos (gaveta_dos_amigos): sai da fonte de todos até um amigo o receber.
STATUS_NA_GAVETA = "na_gaveta"
# A 2ª versão de um pedido no grupo dos amigos, com a edição do Claude, em resposta a ele. Nenhum pedido novo a ganha: o do
# amigo desde 24/12/2026, e o do Rafael desde 27/12/2026. DECISOES.md, Trabalho com o Claude.
LEGENDA_DA_SEGUNDA_VERSAO = ("✨ {mencao}, a 2ª versão do seu vídeo, com a edição do Claude. Os passos são os mesmos "
                             "da 1ª: poste a que preferir.")
# O vídeo do Rafael pedido na hora no Enviar 1 Agora 📤 (P447 1): a edição do servidor vai assim que fica pronta, e este aviso
# vai nos passos quando a do Claude fica esperando para vir depois.
AVISO_NA_HORA = ("\n✨ Feito na hora pelo servidor. Uma 2ª versão, com a edição do Claude, pode chegar aqui depois: "
                 "poste a que preferir.")
# O vídeo do Rafael cuja edição do Claude passou de 10 min (P445 1): a edição do robô vai como a 1ª versão, com este
# aviso nos passos, e a do Claude chega depois, só o vídeo, no privado e no pedido dele no grupo.
AVISO_DA_SEGUNDA_VERSAO_DO_RAFAEL = ("\n✨ A edição do Claude passou de 10 min: esta é a do robô. A do Claude chega "
                                     "aqui depois, como a 2ª versão: poste a que preferir.")
LEGENDA_DA_SEGUNDA_VERSAO_DO_RAFAEL = ("✨ A 2ª versão do seu vídeo, com a edição do Claude. Os passos são os mesmos da "
                                       "1ª: poste a que preferir.")
# O que o Claude viu no vídeo e quem vai postar precisa saber (o avisos.json do pacote de volta, P430 1): no fim dos
# passos ou da legenda da 2ª versão e, sem o editado, numa mensagem só. Em 23/12, na serra mármore feita por IA, ele
# escreveu que o disco do vídeo não era o do anúncio, e a nota ficou só no servidor.
NOTA_DO_CLAUDE = "\n⚠️ <b>Nota do Claude:</b> {nota}"
NOTA_SEM_O_EDITADO = "⚠️ <b>Nota do Claude</b> sobre o vídeo que chegou aqui há pouco: {nota}"
SEM_VIDEO_NO_ENVIO = "não há vídeo em "
# O tempo de cada vídeo pedido na hora, do começo do preparo à entrega ("vídeos rápidos", de 2 a 4 min: P447 1), no
# registro: o checkup mostra, e o que passa de TEMPO_DO_VIDEO_NA_HORA conta como falha.
PROCESSO_DO_TEMPO = "assistente: tempo do vídeo na hora"
NO_TEMPO, DEMOROU = "no tempo", "demorou"
TEMPO_DO_VIDEO_NA_HORA = 300    # s


def _anotar_o_tempo(medida):
    total = round(time.monotonic() - medida["comeco"])
    registro_processos.registrar(
        "shopee_video", PROCESSO_DO_TEMPO, NO_TEMPO if total <= TEMPO_DO_VIDEO_NA_HORA else DEMOROU,
        f"{total} s ao todo ({round(medida.get('edicao', 0))} s da edição, {medida.get('videos', 1)} vídeo(s) olhado(s)"
        + (f"; {medida['ia'].resumo()}" if medida.get("ia") else "") + ")",
        ok=total <= TEMPO_DO_VIDEO_NA_HORA)


@contextlib.contextmanager
def _pressa(na_hora, medida):
    """
    No vídeo pedido na hora, os pedidos à IA vão com pressa (P447 1: api_gemini.com_pressa), e medida recebe a conta
    deles; no do horário, que pode esperar, nada muda.
    """
    if not na_hora:
        yield
        return
    with api_gemini.com_pressa() as medida["ia"]:
        yield


async def _titulo_escrito(tarefa):
    """O título que a IA escreve noutra tarefa, para o nome do cartão; "" sem ele (quem espera os textos é que trata a falha)."""
    try:
        return ((await asyncio.shield(tarefa)) or {}).get("titulo") or ""
    except Exception:
        return ""


async def _links_e_nomes(video, produtos, do_rafael, titulo="", escrevendo=None):
    """
    (anúncios, nomes): o mesmo produto em outras lojas (links_a_mais) e o nome de cada um no vídeo (P265 1), pelo título dele, que no pedido
    na hora ainda está sendo escrito (escrevendo).
    """
    mais = await links_a_mais(video, produtos, do_rafael=do_rafael)
    if not produtos:
        return mais, {}
    if escrevendo is not None:
        titulo = await _titulo_escrito(escrevendo)
    return mais, await nomes_no_video([p["nome"] for p in produtos + mais], titulo=titulo)


async def _o_que_a_ia_escreveu(tarefa):
    """Os textos da tarefa que correu junto com a edição; None sem ela ou quando ela falhou (pede-se de novo)."""
    if tarefa is None:
        return None
    try:
        return await tarefa
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] Os textos pedidos junto com a edição não vieram: {type(e).__name__}")
        return None


async def preparar_e_enviar(bot, admin_id, agora=None, fonte=FONTE_PADRAO, cobrindo=False, no_grupo=None,
                            na_hora=False, horario=None):
    """
    Prepara o próximo vídeo e manda no privado. Devolve o que aconteceu, numa frase,
    para o log e para o botão Enviar 1 Agora. cobrindo=True: o robô está pausado sozinho, sem o
    celular, e o vídeo postado conta no plano do dia dele (P156 1). no_grupo ({"mencao", "grupo",
    "responder_a"}): o pedido do Rafael no grupo dos amigos, e o mesmo vídeo vai também ao grupo (P281 1). na_hora
    (o Enviar 1 Agora 📤; o pedido no grupo é sempre na hora, P447 1): o vídeo vai assim que fica pronto, com a edição
    do servidor num estilo sorteado, e, no Enviar 1 Agora, a do Claude vem depois, como a 2ª versão; sem ele (o envio do horário), o vídeo
    espera a edição do Claude (P434 1 e P445 1), com a do servidor, também num estilo sorteado, de reserva. horario: a
    hora em que ele chega ao Rafael, preparado antes dela (decidir_envio).
    """
    na_hora = na_hora or bool(no_grupo)
    pular, tentativas, medida = set(), 0, {"comeco": time.monotonic(), "videos": 0}
    ordem = await na_ordem_do_valor(fonte, agora, bool(no_grupo))
    while tentativas < VIDEOS_POR_ENVIO and len(pular) < PASSADOS_POR_PEDIDO:
        video = ordem.pop(0) if ordem else proximo_video(fonte, pular, bool(no_grupo))
        if not video:
            registro_processos.registrar("shopee_video", "assistente: envio", "sem vídeo na fonte", ok=False)
            return f"{SEM_VIDEO_NO_ENVIO}{FONTES.get(fonte, fonte)} para mandar (a fila está vazia ou sem arquivos)"
        medida["videos"] += 1
        try:
            with tempfile.TemporaryDirectory() as pasta, _pressa(na_hora, medida):
                resultado = await _preparar_e_enviar(bot, admin_id, video, agora, fonte, pasta, cobrindo,
                                                     no_grupo=no_grupo, na_hora=na_hora, medida=medida, horario=horario)
        except Exception as e:
            # Vídeo que dá erro (ex.: o Telegram recusa o arquivo) é pulado: sem isso, ele
            # voltaria em todo horário e travaria a fila.
            registrar(video["id"], "erro", type(e).__name__, agora)
            registro_processos.registrar("shopee_video", "assistente: envio", "erro", type(e).__name__, ok=False)
            raise
        # As frases do resultado são fixas (_preparar_e_enviar).
        registro_processos.registrar("shopee_video", "assistente: envio", resultado,
                                     ok=None if resultado in DO_PROPRIO_VIDEO
                                     else resultado in (MANDADO_NO_PRIVADO, ESPERANDO_O_CLAUDE))
        if na_hora and resultado == MANDADO_NO_PRIVADO:
            _anotar_o_tempo(medida)
        if resultado not in (*DE_LADO, JA_POSTADO):
            return resultado
        if resultado == SEM_TEMPO_PARA_A_IMAGEM or no_grupo and resultado in SEM_CUSTO:
            # O pedido do Rafael no grupo passa pelo vídeo que fica de lado sem gastar a IA nem a edição sem contar nas
            # tentativas (P318 1); no privado, cada um conta, como antes, menos o que continua na fonte e voltaria na vez seguinte.
            pular.add(video["id"])
            continue
        tentativas += 1
    return (f"nenhum dos {VIDEOS_POR_ENVIO} próximos vídeos deu para mandar (só vai o vídeo editado, de produto que "
            "não foi ao ar nos últimos 7 dias, e nunca um vídeo já usado); tento de novo no próximo horário")


async def enviar_este(bot, admin_id, guardado, pedido, agora=None, fonte=FONTE_PADRAO):
    """
    Prepara e manda na hora, no privado do Rafael, o vídeo (guardado: videos_dos_campeoes) do produto que ele pediu pelo link
    (pedido: video_do_produto), como o Enviar 1 Agora 📤. Devolve a frase fixa do que aconteceu (_preparar_e_enviar).
    """
    import video_do_produto
    da_foto = {video_do_produto.COM_A_FOTO_DELE: "que você mandou", video_do_produto.COM_A_DO_ANUNCIO: "do anúncio"}
    video = {"id": guardado["id"], "arquivo": guardado["caminho_video"], "link": guardado["link_original"], "nome": guardado["nome"],
             "pedido": True, "escolha": {**{campo: pedido.get(campo) for campo in ("valor", "vendas", "nota")}, "pedido": True,
                                         "do_claude": pedido.get("do_claude") or "",
                                         "da_foto": da_foto.get(pedido.get("jeito"), "do anúncio") if guardado.get("comercial") else ""}}
    medida = {"comeco": time.monotonic(), "videos": 1}
    try:
        with tempfile.TemporaryDirectory() as pasta, _pressa(True, medida):
            resultado = await _preparar_e_enviar(bot, admin_id, video, agora, fonte, pasta, na_hora=True, medida=medida)
    except Exception as e:
        registrar(video["id"], "erro", type(e).__name__, agora)
        registro_processos.registrar("shopee_video", PROCESSO_DO_PEDIDO_DELE, "erro", type(e).__name__, ok=False)
        raise
    registro_processos.registrar("shopee_video", PROCESSO_DO_PEDIDO_DELE, resultado, ok=resultado == MANDADO_NO_PRIVADO or None)
    return resultado


# O vídeo não postado que saiu da conversa e foi editado de novo, pronto para voltar (painel_nao_postados).
DE_VOLTA = "vídeo não postado editado de novo"


async def refazer_este(bot, admin_id, video, bruto, destino, agora=None, fonte=FONTE_PADRAO):
    """
    O vídeo que já foi ao Rafael e saiu da conversa (painel_nao_postados), editado de novo do original (bruto, o que veio do grupo)
    com a edição de hoje, sem mandar nada: o editado fica em destino. Devolve (a frase fixa do que aconteceu, os textos dele); no de
    outro produto, os textos são só o que a IA viu ("a_ia_viu"). O que o Claude já comparou ("confere") passa pelo _desempate, o que é
    feito por IA ("feito_por_ia", dito por ela ou por ele) continua assim, e a frase do começo que ele escolheu ("frase") é a que vai.
    """
    feito, vistos = {}, []

    def guardar(arquivo, passos):
        shutil.copyfile(arquivo, destino)
        feito.update(passos)

    de_volta = {"id": f"volta_{video['chave']}", "arquivo": bruto, "link": video["passos"]["link"],
                "nome": (video["passos"].get("hoje") or {}).get("nome") or "", "pedido": True, "de_volta": guardar,
                "vistos": vistos, "confere": video["passos"].get("confere"),
                "feito_por_ia": bool(video["passos"].get("feito_por_ia")), "frase": video["passos"].get("frase") or ""}
    with tempfile.TemporaryDirectory() as pasta:
        resultado = await _preparar_e_enviar(bot, admin_id, de_volta, agora, fonte, pasta)
    # O feito por IA com um detalhe trocado também é outro produto para a Shopee, e vai ao Claude com o que a IA viu.
    if resultado == DETALHE_TROCADO:
        resultado = OUTRO_PRODUTO
    if resultado == OUTRO_PRODUTO and vistos:
        feito["a_ia_viu"] = vistos[-1]
    return resultado, feito


# O grupo dos amigos (amigos_shopee_video.py): cada vídeo vai a uma pessoa só, no grupo, em resposta ao pedido dela,
# e fica no mesmo registro dos vídeos mandados (nem o assistente nem o robô o pegam de novo). O produto que o amigo já
# recebeu não volta para ele: o vídeo fica na fonte para os outros, e o produto pode ir a outra pessoa (P271 2).
# Escolhas do Rafael (21 e 22/11, P271 2 a P277 1): DECISOES.md, Shopee Vídeo.
PROCESSO_DO_AMIGO = "grupo dos amigos: envio"
PROCESSO_DO_PEDIDO_DELE = "assistente: vídeo do produto pedido"
JA_RECEBIDO = "vídeo deixado para os outros: o amigo já recebeu este produto"
MANDADO_AO_AMIGO = "vídeo mandado no grupo dos amigos"
SEM_VIDEO_PARA_O_AMIGO = "sem vídeo na fonte para o amigo"
JA_COM_OUTRO = "vídeo de lado: o robô pegou este vídeo enquanto ele era preparado"
NENHUM_PARA_O_AMIGO = "nenhum dos próximos vídeos deu para mandar ao amigo"
# A gaveta do grupo (gaveta_dos_amigos): o vídeo pronto que o amigo recebe em segundos, e o que se faz de manhã cedo para ela.
MANDADO_DA_GAVETA = "vídeo pronto da gaveta mandado no grupo dos amigos"
NA_GAVETA = "vídeo pronto guardado na gaveta do grupo dos amigos"
FORA_DO_TEMPO_DA_GAVETA = "vídeo deixado na fonte: curto ou comprido demais para a gaveta"
NAO_SERVE_PARA_A_GAVETA = "vídeo deixado na fonte: a edição não ficou boa para a gaveta"
# O que um pedido feito no grupo (o de um amigo ou o do Rafael) passa sem contar nas VIDEOS_POR_ENVIO tentativas, que
# valem só para o vídeo que gasta a IA ou a edição: o de produto que o amigo já recebeu, o do link que não diz o produto
# (link de vídeo ou sem oferta), o vídeo já usado e o de produto que o Rafael postou nos últimos 7 dias. Sem a regra, os
# 5 mais novos de link de vídeo deixavam o amigo sem vídeo (26/11, às 21:00). Escolha do Rafael (P318 1): DECISOES.md,
# Shopee Vídeo.
SEM_CUSTO = (JA_RECEBIDO, SEM_PRODUTO_NO_LINK, MESMO_VIDEO, JA_POSTADO, FORA_DO_TEMPO, FORA_DO_TEMPO_DA_GAVETA, COM_DEFEITOS,
             SEM_TEMPO_PARA_A_IMAGEM)
# Os vídeos que um pedido passa assim, antes de desistir.
PASSADOS_POR_PEDIDO = 30
# Os vídeos de outro produto que cada volta da gaveta passa antes de desistir: cada um gasta até 2 perguntas à IA.
OUTROS_PRODUTOS_POR_VOLTA = 3
# O que fica de lado pelo próprio vídeo: o próximo vai no lugar, no mesmo pedido. A IA sem resposta para o pedido
# (o próximo vídeo também ficaria sem o texto, e cada um que passa sai da fonte).
DE_LADO = (SEM_EDICAO, SEM_AVISOS, SEM_PRODUTO_NO_LINK, SEM_BEBIDA, VIOLACAO, JA_COM_OUTRO, MESMO_VIDEO, FORA_DO_TEMPO,
           COM_DEFEITOS, SEM_TEMPO_PARA_A_IMAGEM, OUTRO_PRODUTO, DETALHE_TROCADO, COM_LOGO, DE_OUTRA_FESTA)
# Dos de lado, os que não são falha do robô: o defeito é do vídeo.
DO_PROPRIO_VIDEO = (SEM_PRODUTO_NO_LINK, SEM_BEBIDA, JA_POSTADO, MESMO_VIDEO, FORA_DO_TEMPO, COM_DEFEITOS, SEM_TEMPO_PARA_A_IMAGEM,
                    OUTRO_PRODUTO, DETALHE_TROCADO, COM_LOGO, DE_OUTRA_FESTA)


async def preparar_para_o_amigo(bot, admin_id, amigo, agora=None, fonte=FONTE_PADRAO):
    """
    Prepara o próximo vídeo da fonte para um amigo do grupo dos amigos e manda no grupo, como no privado do Rafael,
    sem o Postei ✅ (amigo: {"id", "mencao", "grupo", "responder_a"}: o id do Telegram, a menção em HTML, o grupo e a
    mensagem a que o vídeo responde). O vídeo recusado pelo Google e a violação continuam avisados no privado do
    Rafael (admin_id). Vai um dos que pagam e vendem mais (na_ordem_do_amigo), feito na hora: quem chama olha antes a gaveta
    (entregar_da_gaveta). Devolve a frase do que aconteceu.
    """
    pular, tentativas, medida = set(), 0, {"comeco": time.monotonic(), "videos": 0}
    ordem = await na_ordem_do_amigo(fonte, agora)
    while tentativas < VIDEOS_POR_ENVIO and len(pular) < PASSADOS_POR_PEDIDO:
        video = ordem.pop(0) if ordem else proximo_video(fonte, pular, para_outro=True)
        if not video:
            registro_processos.registrar("shopee_video", PROCESSO_DO_AMIGO, SEM_VIDEO_PARA_O_AMIGO, ok=False)
            return SEM_VIDEO_PARA_O_AMIGO
        medida["videos"] += 1
        try:
            with tempfile.TemporaryDirectory() as pasta, _pressa(True, medida):
                resultado = await _preparar_e_enviar(bot, admin_id, video, agora, fonte, pasta, amigo=amigo,
                                                     medida=medida)
        except Exception as e:
            registrar(video["id"], "erro", type(e).__name__, agora, amigo=amigo["id"])
            registro_processos.registrar("shopee_video", PROCESSO_DO_AMIGO, "erro", type(e).__name__, ok=False)
            raise
        if resultado != JA_RECEBIDO:
            registro_processos.registrar("shopee_video", PROCESSO_DO_AMIGO, resultado,
                                         ok=None if resultado in DO_PROPRIO_VIDEO else resultado == MANDADO_AO_AMIGO)
        if resultado == MANDADO_AO_AMIGO:
            _anotar_o_tempo(medida)
        if resultado in SEM_CUSTO:
            pular.add(video["id"])
            continue
        tentativas += 1
        if resultado not in DE_LADO:
            return resultado
    registro_processos.registrar("shopee_video", PROCESSO_DO_AMIGO, NENHUM_PARA_O_AMIGO, ok=False)
    return NENHUM_PARA_O_AMIGO


async def entregar_da_gaveta(bot, amigo, agora=None):
    """
    Manda ao amigo o vídeo pronto mais velho da gaveta de um produto que ele ainda não recebeu; devolve se foi. O anúncio é conferido
    antes: o que saiu da Shopee sai da gaveta, e vai o seguinte.
    """
    dono = str(amigo["id"])
    for envio in gaveta.os_que_servem(itens_do_amigo(dono), agora):
        if envio.get("item") and await api_shopee.produto_a_venda(None, envio["item"]) is False:
            gaveta.tirar(envio["video_id"], gaveta.SEM_O_ANUNCIO)
            continue
        await _mandar_ao_amigo(bot, amigo, gaveta.caminho(envio), envio["passos"].replace(gaveta.QUEM, amigo["mencao"]),
                               estilo=envio.get("estilo") or "", botoes=envio.get("botoes"))
        registrar(envio["video_id"], "enviado", "", agora, item=envio.get("item") or "", amigo=dono,
                  assinatura=envio.get("assinatura") or "")
        gaveta.tirar(envio["video_id"])
        registro_processos.registrar("shopee_video", PROCESSO_DO_AMIGO, MANDADO_DA_GAVETA, ok=True)
        return True
    return False


async def preparar_para_a_gaveta(bot, admin_id, agora=None, fonte=FONTE_PADRAO):
    """
    Edita, sem pressa, um dos vídeos que pagam e vendem mais e o guarda pronto na gaveta do grupo (gaveta_dos_amigos), se ele ficou
    bom; o que não serve para ela continua na fonte. Uma edição por vez. Devolve a frase do que aconteceu.
    """
    amigo = {"id": gaveta.DONO, "mencao": gaveta.QUEM, "grupo": None, "gaveta": True}
    de_fora, de_outro_produto = gaveta.de_fora(), 0
    for video in await na_ordem_do_amigo(fonte, agora, sem_pressa=True):
        if video["escolha"]["pouco"] or video["escolha"].get("passou") or video["id"] in de_fora:
            continue
        with tempfile.TemporaryDirectory() as pasta:
            resultado = await _preparar_e_enviar(bot, admin_id, video, agora, fonte, pasta, amigo=amigo)
        # Na gaveta, o de outro produto só gasta a conferência, que vem antes da edição: vai o próximo, na mesma volta.
        de_outro_produto += resultado == OUTRO_PRODUTO
        if resultado not in SEM_CUSTO and not (resultado == OUTRO_PRODUTO and de_outro_produto < OUTROS_PRODUTOS_POR_VOLTA):
            return resultado
    return NENHUM_PARA_O_AMIGO


def _estilo_da_vez(tom=""):
    """
    O estilo da edição do servidor em cada vídeo, o pedido na hora (P447 1) e o do horário: um sorteado, nunca o do vídeo
    anterior (estilos_da_edicao.estilo_da_vez), ou o tom de um pedido que já o traz; "" com os estilos desligados.
    """
    import estilos_da_edicao
    return estilos_da_edicao.estilo_da_vez(tom) if estilos_da_edicao.LIGADO else ""


def _conferir_o_pronto(pronto, original, feito, estilo, editar, anotar=None):
    """
    O vídeo editado é medido do começo ao fim antes de ir (olhar_critico): com defeito num estilo, ele é refeito na edição
    Normal (editar), uma vez; com defeito também nela, vai assim mesmo, e o registro o mostra como falha, para o Claude
    ver. feito: o (motivo, como, detalhe) da edição, que volta igual ou é o da refeita. anotar (dict) recebe em "defeitos"
    os do vídeo que vai. Pedido do Rafael (23/12/2026, 22h11): DECISOES.md, Trabalho com o Claude.
    """
    import edicao_video
    import estilos_da_edicao
    import olhar_critico
    try:
        achados = olhar_critico.defeitos(pronto, original, edicao_video.segundos_a_mais(pronto))
        if olhar_critico.pedem_outra_edicao(achados) and estilo in (estilos_da_edicao.ZOEIRA, estilos_da_edicao.DINAMICO):
            olhar_critico.anotar(achados, refeito=True)
            de_novo = editar(estilos_da_edicao.NORMAL)
            if de_novo[0]:
                return de_novo
            feito, achados = de_novo, olhar_critico.defeitos(pronto, original, edicao_video.segundos_a_mais(pronto))
        olhar_critico.anotar(achados)
        if anotar is not None:
            anotar["defeitos"] = list(achados)
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] A conferência do vídeo pronto deu erro: {type(e).__name__}")
    return feito


def _editar(video, produtos, destino, avisos=False, cupom="", narrar=False, anotar=None, estilo="", do_amigo=False, com_calma=0):
    """
    O vídeo editado em destino, com o Editor 2 (ou o Editor 1, se ele não sai) e a foto do
    anúncio do produto do link; com avisos=True, a capa dos avisos da bebida alcoólica no
    lugar da foto; com o cupom (o cupom do vídeo que vale agora), a chamada fala dele (P314 1).
    Com narrar=True (o vídeo do Rafael), o vídeo sem fala, na vez da voz, vai com a narração por voz de IA
    (P355 1: narracao_shopee_video.narrar_para_postar), e anotar (dict) recebe em "narracao" a vez dele;
    e o vídeo em que alguém fala por cima de uma música que abafa a fala, sem ninguém cantando, vai com a fala separada
    e a música bem baixa (P371 1: separacao_shopee_video.separar_para_postar); e a frase do começo vai na fórmula
    ("Achei na Shopee" ou "POV: você") num vídeo e na de hoje no seguinte (P390 1: edicao_video.editar_para_postar com
    medir_a_abertura). estilo é o da edição do servidor (_estilo_da_vez), e o vídeo de um amigo do grupo (do_amigo) vai como o
    dele, com a narração e a fórmula da frase por sorteio, fora das medições (P447 1 e o pedido de 27/12/2026).
    com_calma: os segundos que o vídeo que não é para já tem a mais, para a nitidez do que vem fraco da fonte ser refeita
    (nitidez_do_video); 0, sem ela.
    Anota no registro como saiu e devolve "" quando deu certo, ou o motivo
    fixo. O edicao_video importa este módulo: o import fica aqui dentro.
    """
    import edicao_video
    import encurta_video
    import fala_cortada
    import nitidez_do_video
    import postador_shopee_video as ps
    try:
        foto = ps.baixar_foto(produtos[0].get("imagem")) if produtos else None
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] A foto do anúncio não veio: {type(e).__name__}")
        foto = None
    produto = produtos[0] if produtos else {}
    if anotar is not None:
        # A foto vai também ao caminho do Claude, quando o vídeo espera a edição dele (P434 1: espera_do_claude).
        anotar["foto"] = foto
    # Metade dos vídeos sem fala vai com a narração na voz de mulher, e a outra metade como antes, um e outro (P355 1).
    # O vídeo em que alguém fala por cima de uma música que abafa a fala vai com a fala separada; com alguém cantando,
    # como veio (P371 1). som_refeito: o vídeo narrado ou o separado, que entra no lugar do original. tem_musica: ele já
    # leva a nossa música por baixo da narração, ou a dele, separada da fala, e nenhuma outra entra (P447 1). O vídeo do
    # pack em que ninguém fala entra sem a música dele (sem_musica), como um vídeo mudo (pack_de_videos).
    # O comprido em que ninguém fala vai encurtado (curto), e todo o resto é feito em cima dele (P475 1: encurta_video.para_postar).
    # Depois dele, o fraco com a nitidez refeita (nitido) e o que vem com a última palavra pela metade, sem essa frase (inteira).
    original, curto, som_refeito, sem_musica, tem_musica, narrado = video["arquivo"], "", None, "", False, False
    nitido = inteira = ""
    if (narrar or do_amigo) and not avisos:
        curto = encurta_video.para_postar(original, produto.get("nome", ""), os.path.splitext(destino)[0] + "_curto.mp4")
        if curto and anotar is not None:
            anotar["encurtado"] = [round(videos.duracao(original)), round(videos.duracao(curto))]
        original = curto or original
        if com_calma:
            nitido = nitidez_do_video.para_postar(original, os.path.splitext(destino)[0] + "_nitido.mp4", ate=com_calma)
            original = nitido or original
        inteira = fala_cortada.para_postar(original, os.path.splitext(destino)[0] + "_fala_inteira.mp4")
        original = inteira or original
        sem_musica = pack_de_videos.sem_a_musica_dele(video.get("id"), original,
                                                      os.path.splitext(destino)[0] + "_sem_a_musica.mp4")
        original = sem_musica or original
        caminho = os.path.splitext(destino)[0] + "_narrado.mp4"
        vez = narracao.narrar_para_postar(original, produto.get("nome", ""), caminho,
                                          **({"sorteada": True} if do_amigo else {}))
        if anotar is not None:
            anotar["narracao"] = vez
        narrado = vez == narracao.COM_A_VOZ
        if narrado:
            som_refeito, tem_musica = caminho, bool(estilo) and narracao.com_a_nossa_musica(original)
        elif not vez:
            caminho = os.path.splitext(destino)[0] + "_separado.mp4"
            if separacao.separar_para_postar(original, caminho) == separacao.SEPARADO:
                som_refeito, tem_musica = caminho, True

    # Os passos pedem o Rótulo de IA no vídeo narrado e no feito por IA: com ele, o cartão do app sobe e tapava a legenda da fala. Ela e
    # a seta sobem junto, como nos rascunhos do robô (pedido do Rafael de 03/11/2026: DECISOES.md, Shopee Vídeo).
    com_o_rotulo = bool(narrado or video.get("feito_por_ia") or sinal_de_ia(video["arquivo"]))

    def editar(estilo):
        # Metade dos vídeos do Rafael abre com a frase na fórmula ("Achei na Shopee" ou "POV: você"), e a outra metade
        # com a de hoje, um e outro (P390 1); nos do grupo dos amigos, por sorteio, fora da medição.
        return caderno_da_edicao.editar("amigo" if do_amigo else "assistente", som_refeito or original, foto, destino,
                                        produto.get("nome", ""),
                                        avisos=avisos, **({"cupom": cupom} if cupom else {}),
                                        **({"medir_a_abertura": True} if narrar and not avisos else {}),
                                        **({"sortear_a_abertura": True} if do_amigo and not avisos else {}),
                                        **({"da_foto": True} if videos_dos_campeoes.eh_comercial(video.get("id")) else {}),
                                        **({"rotulo_de_ia": True} if com_o_rotulo else {}),
                                        **({"anotar": anotar} if anotar is not None else {}),
                                        **({"frase": video["frase"]} if video.get("frase") else {}),
                                        **({"estilo": estilo, "tem_musica": tem_musica}
                                           if estilo and not avisos else {}))
    try:
        motivo, como, detalhe = editar(estilo)
        if not motivo:
            motivo, como, detalhe = _conferir_o_pronto(destino, original, (motivo, como, detalhe), estilo, editar, anotar)
    finally:
        for refeito in filter(None, (som_refeito, sem_musica, inteira, nitido, curto)):
            try:
                os.remove(refeito)
            except OSError:
                pass
    # Com o Editor 1 o vídeo vai, mas conta como falha: o checkup mostra por que o Editor 2 não saiu.
    so_com_o_editor_1 = como.startswith(edicao_video.SO_COM_O_EDITOR_1)
    registro_processos.registrar("shopee_video", "edição do vídeo: assistente", "vídeo de lado" if motivo else como,
                                 motivo or detalhe, ok=not motivo and not so_com_o_editor_1)
    return motivo


def _cabe_no_tempo(arquivo):
    """Se o vídeo, com os segundos da capa da edição, fica no tempo que a Shopee Vídeo aceita."""
    import edicao_video
    return videos.cabe_na_shopee_video(arquivo, edicao_video.SEGUNDOS_DA_FOTO)


def _edicao_ligada(fonte):
    import edicao_video
    return edicao_video.vale_para(fonte)


async def _preparar_e_enviar(bot, admin_id, video, agora, fonte=FONTE_PADRAO, pasta=None, cobrindo=False, amigo=None,
                             no_grupo=None, na_hora=False, medida=None, horario=None):
    """_preparar_o_video, que larga no fim o que ficou correndo junto com a edição de um vídeo que não foi."""
    correndo = []
    try:
        return await _preparar_o_video(bot, admin_id, video, agora, fonte, pasta, cobrindo, amigo, no_grupo, na_hora,
                                       medida, correndo, horario)
    finally:
        for tarefa in correndo:
            tarefa.cancel()


def _nome_do_produto(video, produtos):
    """O nome do produto do vídeo: o do anúncio, ou, sem a oferta, o do post."""
    return (produtos[0].get("nome") if produtos else "") or video.get("nome") or ""


# A IA viu outro produto no vídeo, e o Claude disse ser o mesmo: os quadros comparados com a foto do anúncio, detalhe por detalhe
# (apelacoes.comparar), decidem. O tênis de 26/12/2026 foi ao ar só pela palavra do Claude, com a língua e a etiqueta diferentes das do
# anúncio, e virou Produto Irrelevante em 1 minuto. DECISOES.md, Shopee Vídeo.
PROCESSO_DO_DESEMPATE = "conferência da IA: o que o Claude disse ser o mesmo"
SEM_O_DESEMPATE = "os quadros não foram comparados com a foto do anúncio"


async def _quadros_e_foto_comparados(video, foto_do_produto):
    """
    O que é igual e o que não bate entre os quadros do vídeo e a foto do anúncio (apelacoes.comparar); {} quando não dá para comparar. A que
    a conferência do mesmo link já fez (postador_shopee_video._de_outro_pelos_quadros) vale aqui.
    """
    pronta = video.get("comparacao") or {}
    if pronta and pronta.get("link") == video.get("link"):
        return pronta
    try:
        quadros = await asyncio.to_thread(apelacoes.quadros_do_video, video["arquivo"], editado=False)
        foto = await asyncio.to_thread(foto_do_produto, video) if quadros else None
        with api_gemini.com_os_melhores():
            return await apelacoes.comparar(quadros, foto, video.get("nome") or "produto do link") if foto else {}
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] Os quadros não foram comparados com a foto do anúncio: {type(e).__name__}")
        return {}


# O vídeo que o criador fez por IA parece filmado e costuma trocar um detalhe do produto, e a página da Shopee sobre vídeos de IA diz que a
# troca pequena já faz dele um Produto Irrelevante ("Cuidados na geração de vídeos com Inteligência Artificial", lida de novo em
# 26/12/2026). Nele, os quadros são comparados com a foto do anúncio, e o que tem algo diferente fica de lado, no robô e no assistente.
# DECISOES.md, Shopee Vídeo.
PROCESSO_DO_DE_IA = "vídeo da fonte: o feito por IA comparado com o anúncio"


async def detalhe_trocado_pela_ia(video, textos):
    """O que o vídeo da fonte feito por IA mostra de diferente da foto do anúncio; "" sem nada, sem a comparação ou no filmado."""
    if not textos.get("feito_por_ia") or video.get("feito_por_ia") or not video.get("link"):
        return ""
    import postador_shopee_video as ps          # o postador importa este módulo
    comparacao = await _quadros_e_foto_comparados(video, ps.foto_do_produto)
    diferentes = comparacao.get("diferentes") or []
    registro_processos.registrar("shopee_video", PROCESSO_DO_DE_IA, "algo não bate" if diferentes else "tudo igual" if comparacao
                                 else "sem a comparação", ok=None)
    return "; ".join(diferentes)


async def _desempate(video, foto_do_produto):
    """
    True quando nada nos quadros do vídeo difere da foto do anúncio; False com algo que não bate ou sem a comparação, com o porquê em
    "vistos".
    """
    comparacao = await _quadros_e_foto_comparados(video, foto_do_produto)
    diferentes = comparacao.get("diferentes") or []
    if (diferentes or not comparacao) and video.get("vistos") is not None:
        video["vistos"].append("; ".join(diferentes) or SEM_O_DESEMPATE)
    registro_processos.registrar("shopee_video", PROCESSO_DO_DESEMPATE, "algo não bate" if diferentes else "tudo igual" if comparacao
                                 else SEM_O_DESEMPATE, ok=None)
    return bool(comparacao) and not diferentes


async def _o_produto_confere(video):
    """
    O produto do link é o do vídeo? True quando a IA confirma, com a foto do anúncio e as mesmas vezes dos rascunhos do
    robô (postador_shopee_video.ia_confere_produto); False quando ela vê outro; None sem a resposta dela. No vídeo que volta
    (refazer_este), o que a IA viu fica em "vistos", para o Claude conferir, e o que ele diz ser o mesmo ("confere") passa pela
    comparação dos quadros (_desempate).
    """
    # O postador importa este módulo: o import fica aqui dentro.
    import postador_shopee_video as ps
    if video.get("confere"):
        return await _desempate(video, ps.foto_do_produto)
    try:
        confere, motivo = await asyncio.to_thread(ps.ia_confere_produto, video, video.get("vistos"), False)
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] A conferência do produto deu erro: {type(e).__name__}")
        confere, motivo = False, ""
    if confere:
        return True
    replica, outro = motivo.startswith(ps.MOTIVO_DE_REPLICA), motivo.startswith(ps.MOTIVO_OUTRO_PRODUTO)
    registro_processos.registrar("shopee_video", PROCESSO_DA_CONFERENCIA, "parece réplica" if replica else
                                 "outro produto no vídeo" if outro else "sem resposta da IA", "modo assistente", ok=None)
    return False if outro or replica else None


async def _titulo_e_comentario(video, produtos, cupom, agora, com_o_cupom):
    """
    No vídeo pedido na hora, o título e, com ele pronto, o comentário para colar (em "curto"), enquanto o servidor edita
    (P447 1). O vídeo que não vai servir (sem título ou com violação) fica sem o comentário.
    """
    textos = await textos_do_video(video["arquivo"], video["nome"], **com_o_cupom)
    if textos and textos["titulo"] and not textos["violacao"] and not bebida_em_espera(textos):
        try:
            com_minimo = cupom_para_o_preco(produtos[0].get("preco") if produtos else 0, agora)
            textos["curto"] = await comentario_curto(_nome_do_produto(video, produtos), textos["titulo"], cupom,
                                                     com_minimo, textos.get("mostra", ""))
        except Exception as e:
            # O título está pronto: o comentário é pedido de novo no fim, sem perder o que já veio.
            logger.warning(f"⚠️ [Shopee Vídeo] O comentário pedido junto com a edição não veio: {type(e).__name__}")
    return textos


async def _preparar_o_video(bot, admin_id, video, agora, fonte, pasta, cobrindo, amigo, no_grupo, na_hora, medida,
                            correndo, horario=None):
    """
    Prepara o vídeo e manda no privado do Rafael (admin_id) ou, com amigo (preparar_para_o_amigo), no grupo dos
    amigos. Com no_grupo (o pedido do Rafael no grupo), vai ao privado e o mesmo vídeo ao grupo. O servidor edita num
    estilo sorteado; o do amigo e o pedido na hora (na_hora) vão com essa edição, sem esperar o Claude (P447 1), e, no do
    horário, ela é a reserva, e ele chega no horario (a hora marcada). medida recebe em "edicao" os segundos dela, e
    correndo, as tarefas que vão junto com ela.
    Devolve a frase fixa do que aconteceu.
    """
    from aiogram.types import FSInputFile

    # O amigo de cada vídeo anotado no registro dos mandados (o "" é o Rafael).
    dono = str(amigo["id"]) if amigo else ""
    # Enquanto o cupom do vídeo vale, a chamada do vídeo e o comentário para colar falam dele (P314 1).
    cupom = cupom_do_video(agora)
    # Com a edição ligada, o vídeo que não sai editado fica de lado antes de gastar a IA.
    produtos, link = await produtos_do_link(video["link"])
    item = str(produtos[0].get("item") or "") if produtos else ""
    if amigo:
        # O produto que o amigo já recebeu fica para os outros: o vídeo não é anotado e continua na fonte (P271 2). Na gaveta, o que
        # já está nela e o de tempo que não serve também.
        if item and item in (gaveta.itens() if amigo.get("gaveta") else itens_do_amigo(dono)):
            return JA_RECEBIDO
        if amigo.get("gaveta") and not gaveta.no_tempo(await asyncio.to_thread(videos.duracao, video["arquivo"])):
            return FORA_DO_TEMPO_DA_GAVETA
    elif item and not video.get("pedido") and not _o_produto_volta(item, agora):
        # O produto postado nos últimos 7 dias fica de lado antes da edição e da IA, menos o campeão que volta antes
        # (P167 1, P307 e P323 1) e o que o Rafael pediu pelo link (enviar_este); o registro diz onde ele estava, como no robô.
        registrar(video["id"], "ja_postado", JA_POSTADO, agora, item=item)
        return JA_POSTADO
    # O vídeo que o robô ou o assistente já usou não volta, nem noutro arquivo, para ninguém (P307).
    assinatura = await asyncio.to_thread(_assinatura_do, video)
    if _video_ja_usado(assinatura) and not video.get("de_volta"):
        registrar(video["id"], "mesmo_video", MESMO_VIDEO, agora, amigo=dono)
        return MESMO_VIDEO
    if not await asyncio.to_thread(_cabe_no_tempo, video["arquivo"]):
        registrar(video["id"], "fora_do_tempo", FORA_DO_TEMPO, agora, amigo=dono)
        return FORA_DO_TEMPO
    # O que não é para já tem tempo para a nitidez do vídeo fraco: o da gaveta, o do horário e o que volta de outro dia.
    com_calma = CALMA_DA_GAVETA if (amigo or {}).get("gaveta") or video.get("de_volta") else (
        CALMA_DO_HORARIO if horario and not amigo and not na_hora else 0)
    # O cheio de defeitos é pulado antes de gastar a IA e a edição, menos o que o Rafael escolheu e o comercial que o servidor desenhou.
    if not video.get("pedido") and not videos_dos_campeoes.eh_comercial(video["id"]):
        achados = await asyncio.to_thread(defeitos_da_origem.porque_pular, video["arquivo"], bool(com_calma))
        if achados == defeitos_da_origem.IMAGEM:
            return SEM_TEMPO_PARA_A_IMAGEM
        if achados:
            registrar(video["id"], "com_defeitos", achados, agora, amigo=dono)
            return COM_DEFEITOS
    arquivo = video["arquivo"]
    # O vídeo do Rafael sem fala, na vez da voz, vai com a narração por voz de IA (P355 1); o do amigo, por sorteio
    # (P447 1).
    # O título bate com o anúncio que vai ligado ao vídeo (ANUNCIO_NO_TITULO).
    do_anuncio = {"anuncio": produtos[0]["nome"]} if produtos and produtos[0].get("nome") else {}
    vez_da_narracao, com_o_cupom = {}, {**({"cupom": cupom} if cupom else {}), **do_anuncio}
    escrevendo = procurando = conferindo = None
    com_a_edicao = bool(pasta and _edicao_ligada(fonte))
    # Antes da edição, menos no pedido na hora, que confere enquanto o servidor edita. Na gaveta, sem pressa, antes: o de outro produto
    # gastava uma das edições do dia.
    junto = com_a_edicao and bool(na_hora or amigo and not amigo.get("gaveta"))
    confere = await _o_produto_confere(video) if produtos and not junto else None
    if confere is False:
        registrar(video["id"], STATUS_OUTRO_PRODUTO, OUTRO_PRODUTO, agora, amigo=dono, item=item)
        return OUTRO_PRODUTO
    if com_a_edicao:
        if not produtos:
            registrar(video["id"], "sem_edicao", SEM_PRODUTO_NO_LINK, agora, amigo=dono)
            return SEM_PRODUTO_NO_LINK
        arquivo = os.path.join(pasta, os.path.basename(video["arquivo"]))
        estilo = _estilo_da_vez((amigo or no_grupo or {}).get("tom") or "")
        if amigo or na_hora:
            # A IA escreve o título e o comentário, e o servidor acha os outros anúncios do produto e os nomes deles,
            # enquanto ele edita: de 1 a 2 min a menos em cada pedido na hora (P447 1). No envio do horário, a IA só é
            # gasta com o vídeo editado.
            escrevendo = asyncio.create_task(_titulo_e_comentario(video, produtos, cupom, agora, com_o_cupom))
            procurando = asyncio.create_task(_links_e_nomes(video, produtos, do_rafael=not amigo, escrevendo=escrevendo))
            conferindo = asyncio.create_task(_o_produto_confere(video)) if junto else None
            correndo += [escrevendo, procurando, *([conferindo] if conferindo else [])]
        comeco = time.monotonic()
        motivo = await asyncio.to_thread(_editar, video, produtos, arquivo, False, cupom, not amigo, vez_da_narracao,
                                         **({"estilo": estilo} if estilo else {}),
                                         **({"do_amigo": True} if amigo else {}),
                                         **({"com_calma": com_calma} if com_calma else {}))
        if medida is not None:
            medida["edicao"] = time.monotonic() - comeco
        if motivo:
            registrar(video["id"], "sem_edicao", motivo, agora, amigo=dono)
            return SEM_EDICAO
        if conferindo:
            confere = await conferindo
            if confere is False:
                registrar(video["id"], STATUS_OUTRO_PRODUTO, OUTRO_PRODUTO, agora, amigo=dono, item=item)
                return OUTRO_PRODUTO
    # Sem a resposta de quem escreveu junto com a edição, a IA é pedida de novo, sozinha: a recusa pelo conteúdo só é
    # reconhecida sem outra pergunta à IA ao mesmo tempo (api_gemini.ULTIMO_ERRO_IA é um só).
    textos = await _o_que_a_ia_escreveu(escrevendo)
    if not textos:
        # Sem o título o vídeo não vai: este pedido sai mesmo com o prazo da pressa no fim (P447 1).
        api_gemini.mais_tempo()
        textos = await textos_do_video(video["arquivo"], video["nome"], **com_o_cupom)
    # A gaveta do grupo enche de manhã cedo: os avisos dela chegam sem som.
    sem_som = {"disable_notification": True} if (amigo or {}).get("gaveta") else {}
    if ULTIMA_RECUSA and not video.get("de_volta"):
        # Escolha do Rafael (P29): cada vídeo recusado pelo Google chega no privado na hora.
        await bot.send_video(admin_id, video=FSInputFile(video["arquivo"]), supports_streaming=True,
                             caption=texto_da_recusa(ULTIMA_RECUSA, video["nome"])[:1000], **sem_som,
                             **await videos.para_o_telegram(video["arquivo"]))
    if not textos or not textos["titulo"]:
        registrar(video["id"], "erro", "a IA não respondeu", agora, amigo=dono)
        return SEM_TEXTO_DA_IA
    if video.get("feito_por_ia"):
        textos = dict(textos, feito_por_ia=True)
    if textos["violacao"]:
        registrar(video["id"], "violacao", textos["motivo"], agora, amigo=dono)
        if not video.get("de_volta"):
            await bot.send_message(admin_id, "⚠️ <b>Shopee Vídeo:</b> pulei um vídeo. A IA viu "
                                   f"possível violação das diretrizes: {html.escape(textos['motivo'] or 'sem motivo')}",
                                   parse_mode="HTML", **sem_som)
        return VIOLACAO
    logo = logo_que_tira(textos, fonte)
    if logo:
        registrar(video["id"], "logo_por_cima", logo, agora, amigo=dono)
        return COM_LOGO
    festa = "" if video.get("pedido") else epocas.festa_fora_da_hora(f"{textos.get('mostra') or ''} {textos['titulo']}", agora)
    if festa:
        registrar(video["id"], "de_outra_festa", festa, agora, amigo=dono)
        return DE_OUTRA_FESTA
    # Bebida alcoólica em espera (P111): fica de lado, e vai o próximo vídeo.
    if bebida_em_espera(textos):
        registrar(video["id"], "bebida_em_espera", MOTIVO_BEBIDA_EM_ESPERA, agora, amigo=dono)
        return SEM_BEBIDA
    trocado = await detalhe_trocado_pela_ia(video, textos)
    if trocado:
        if video.get("vistos") is not None:
            video["vistos"].append(trocado)
        registrar(video["id"], STATUS_OUTRO_PRODUTO, DETALHE_TROCADO, agora, amigo=dono, item=item)
        return DETALHE_TROCADO
    # Bebida alcoólica vai com os avisos da Shopee na capa: o vídeo editado é refeito com
    # eles; sem a edição, fica de lado. Escolha do Rafael (P43): DECISOES.md, Shopee Vídeo.
    if textos.get("bebida_alcoolica"):
        motivo = SEM_AVISOS
        if pasta and _edicao_ligada(fonte):
            # Refeito com os avisos, o vídeo vai sem a narração.
            vez_da_narracao.clear()
            motivo = await asyncio.to_thread(_editar, video, produtos, arquivo, True, cupom)
        if motivo:
            registrar(video["id"], "sem_edicao", motivo, agora, amigo=dono)
            return SEM_AVISOS
    narrado = vez_da_narracao.get("narracao") == narracao.COM_A_VOZ
    conferencia = "" if not produtos else CONFERIDO if confere else SEM_CONFERIR
    # O vídeo que vai sem som ganha uma música da Shopee na hora de postar (escolha do Rafael,
    # P48). O editado já leva a música de fundo (P55); só o que vai sem a edição chega mudo.
    mudo = await asyncio.to_thread(videos.mudo, arquivo)
    # O mesmo produto em outras lojas, até LINKS_DO_VIDEO links com o do vídeo (P283 1), e o nome de cada um no vídeo,
    # para o Rafael colar no Adicionar (P265 1).
    mais, nomes = await (procurando or _links_e_nomes(video, produtos, do_rafael=not amigo, titulo=textos.get("titulo", "")))
    # O comentário para colar no padrão do comentário do robô depois do post; sem a resposta da IA, o do Gem (pedido do
    # Rafael, 26/11).
    nome_do_produto = _nome_do_produto(video, produtos)
    # Com o cupom do vídeo com valor e mínimo valendo para o preço do produto, o comentário diz o preço com ele (P338
    # 1); o cupom é o do momento em que o vídeo é preparado, como o de frete grátis (P314 1).
    com_minimo = cupom_para_o_preco(produtos[0].get("preco") if produtos else 0, agora)
    curto = textos.pop("curto", "") or await comentario_curto(nome_do_produto, textos["titulo"], cupom, com_minimo,
                                                              textos.get("mostra", ""))
    if curto:
        textos = dict(textos, comentario=curto)
    anotar_o_comentario(curto, amigo=bool(amigo))
    if cupom:
        anotar_o_cupom_no_comentario(textos, amigo=bool(amigo))
    if curto and com_minimo:
        anotar_o_preco_no_comentario(curto, com_minimo, amigo=bool(amigo))
    if amigo:
        do_grupo = await link_para_o_grupo(link)
        mais_do_grupo = await com_os_links(mais, DO_GRUPO_DOS_AMIGOS)
        if _ja_mandado(video["id"]):
            # O robô roda em outro processo e pode pegar o vídeo no meio do preparo: ele não vai a duas pessoas.
            return JA_COM_OUTRO
        passos = montar_mensagem(textos, produtos, do_grupo, mudo, nomes=nomes, amigo=amigo["mencao"],
                                 mais=mais_do_grupo, narrado=narrado, conferencia=conferencia)
        botoes = o_que_os_botoes_levam(textos, produtos, do_grupo, nomes)
        if amigo.get("gaveta"):
            porque = gaveta.por_que_nao_serve(vez_da_narracao, bool(confere), await asyncio.to_thread(videos.duracao, video["arquivo"]))
            if porque:
                gaveta.deixar_de_fora(video["id"], porque)
                return NAO_SERVE_PARA_A_GAVETA
            await asyncio.to_thread(gaveta.guardar, {
                "video_id": video["id"], "passos": passos, "botoes": botoes, "estilo": vez_da_narracao.get("estilo") or "",
                "item": item, "assinatura": assinatura, "epoca": (video.get("escolha") or {}).get("epoca") or ""}, arquivo, agora)
            registrar(video["id"], STATUS_NA_GAVETA, "", agora, item=item, amigo=dono, assinatura=assinatura)
            return NA_GAVETA
        # O vídeo do amigo vai só com a edição do servidor: a do Claude é dos vídeos automáticos do Rafael ("apenas para
        # mim", 24/12/2026, no lugar da 2ª versão da P438 1). DECISOES.md, Trabalho com o Claude.
        await _mandar_ao_amigo(bot, amigo, arquivo, passos, estilo=vez_da_narracao.get("estilo") or "", botoes=botoes)
        registrar(video["id"], "enviado", "", agora, item=item, amigo=dono, assinatura=assinatura)
        return MANDADO_AO_AMIGO
    voltam = para_voltar(textos, produtos, link, nomes, narrado, mudo)
    if video.get("de_volta"):
        # Só o preparo: a mensagem é montada na hora em que ele volta ao privado (refazer_este).
        await asyncio.to_thread(video["de_volta"], arquivo, dict(voltam, estilo=vez_da_narracao.get("estilo") or "",
                                                                 narracao=vez_da_narracao.get("narracao") or "",
                                                                 cena=_a_abertura(vez_da_narracao)))
        return DE_VOLTA
    passos = montar_mensagem(textos, produtos, link, mudo, cobrindo, nomes,
                             mais=await com_os_links(mais, api_shopee.ETIQUETA_SHOPEE_VIDEO), narrado=narrado,
                             escolha=dict(video.get("escolha") or {}, encurtado=vez_da_narracao.get("encurtado")),
                             conferencia=conferencia, id_unico=video["id"])
    passos_do_grupo, botoes_do_grupo = "", {}
    if no_grupo:
        # O pedido do Rafael no grupo dos amigos: o mesmo vídeo vai ao grupo, em resposta ao pedido, com os passos sem
        # o Postei ✅, que fica no privado (P281 1).
        try:
            do_grupo = await link_para_o_grupo(link)
            passos_do_grupo = montar_mensagem(textos, produtos, do_grupo, mudo, nomes=nomes, amigo=no_grupo["mencao"],
                                              mais=await com_os_links(mais, DO_GRUPO_DOS_AMIGOS),
                                              narrado=narrado, conferencia=conferencia)
            botoes_do_grupo = o_que_os_botoes_levam(textos, produtos, do_grupo, nomes)
        except Exception as e:
            logger.warning(f"⚠️ [Grupo dos Amigos] Os passos do vídeo do Rafael no grupo não saíram: {type(e).__name__}")
    envio = {"tipo": espera.DO_RAFAEL, "video_id": video["id"], "passos": passos,
             "no_grupo": dict(no_grupo) if no_grupo and passos_do_grupo else None, "passos_do_grupo": passos_do_grupo,
             "botoes": o_que_os_botoes_levam(textos, produtos, link, nomes), "botoes_do_grupo": botoes_do_grupo,
             "estilo": vez_da_narracao.get("estilo") or "", "para_voltar": voltam,
             "registro": {"cobrindo": bool(cobrindo), "item": item, "assinatura": assinatura,
                          "em_uso": marca_do_em_uso(textos), "narracao": vez_da_narracao.get("narracao") or "",
                          "rosto": marca_do_rosto(textos), "contagem": (video.get("escolha") or {}).get("destaques"),
                          "cena": _a_abertura(vez_da_narracao)}}
    if na_hora:
        # O vídeo pedido na hora vai já, com a edição do servidor, e a do Claude fica esperando para vir depois, como a
        # 2ª versão, no privado (P447 1). O pedido dele no grupo vai só com a do servidor: lá o Claude só vê o vídeo, para
        # ensinar o robô (27/12/2026, 20h04: "não mudar oq já foi feito e reenviar"). DECISOES.md, Trabalho com o Claude.
        segunda = not no_grupo and await _esperar_o_claude(dict(envio, **{espera.SEGUNDA_VERSAO: True}), video, arquivo, textos,
                                                           vez_da_narracao, fonte, pasta, narrar=True)
        try:
            await entregar_o_envio(bot, admin_id, envio, arquivo, agora=agora, aviso=AVISO_NA_HORA if segunda else "")
        except Exception:
            if segunda:
                # Sem a 1ª versão, a 2ª não vai sozinha.
                await asyncio.to_thread(espera.desistir, video["id"])
            raise
        return MANDADO_NO_PRIVADO
    if horario:
        envio["entregar_em"] = horario.isoformat()
    if await _esperar_o_claude(envio, video, arquivo, textos, vez_da_narracao, fonte, pasta, narrar=True):
        registrar(video["id"], STATUS_ESPERANDO, "", agora, cobrindo=cobrindo, item=item, assinatura=assinatura,
                  em_uso=marca_do_em_uso(textos), narracao=vez_da_narracao.get("narracao") or "",
                  rosto=marca_do_rosto(textos))
        return ESPERANDO_O_CLAUDE
    await entregar_o_envio(bot, admin_id, envio, arquivo, agora=agora)
    return MANDADO_NO_PRIVADO


def _no_estilo(estilo):
    """O estilo da edição do servidor na legenda do vídeo (P447 1); "" no que não tem um."""
    nome = edicao_claude.nome_do_tom(estilo)
    return f", no estilo {nome}" if nome else ""


def _a_abertura(anotado):
    """A abertura da frase que o servidor pôs no vídeo (edicao_video, "cena" do que ele anota); SEM_A_CENA sem ela e "" sem a edição."""
    refazer = (anotado or {}).get("refazer")
    return (refazer.get("cena") or cena_da_frase.SEM_A_CENA) if refazer else ""


def _estilo_do_envio(envio):
    """O estilo com que o vídeo foi ao Rafael, para a comparação das vendas: o do servidor ou a edição do Claude, com e sem memes."""
    if envio.get("do_claude"):
        return EDICAO_DO_CLAUDE_COM_MEMES if envio.get("com_memes") else EDICAO_DO_CLAUDE
    return envio.get("estilo") or edicao_claude.TOM_NORMAL


async def entregar_o_envio(bot, admin_id, envio, arquivo, agora=None, aviso=""):
    """
    Manda o envio preparado com o vídeo (arquivo): no privado do Rafael, com os passos e o Postei ✅, e o mesmo vídeo no
    grupo, no pedido dele lá; ou no grupo, ao amigo. O registro dos mandados fica com o vídeo como enviado. Também a
    tarefa do espera_do_claude chama, com a edição do Claude ou a normal (P434 1); aviso vai no fim dos passos (a 1ª
    versão do vídeo do Rafael, P445 1).
    """
    from aiogram.types import FSInputFile
    registro = envio.get("registro") or {}
    if envio.get("tipo") == espera.DO_AMIGO:
        await _mandar_ao_amigo(bot, envio["amigo"], arquivo, envio["passos"] + aviso, estilo=envio.get("estilo") or "",
                               botoes=envio.get("botoes"))
        registrar(envio["video_id"], "enviado", "", agora, item=registro.get("item", ""),
                  amigo=registro.get("amigo", ""), assinatura=registro.get("assinatura", ""))
        return MANDADO_AO_AMIGO
    enviado = await bot.send_video(admin_id, video=FSInputFile(arquivo), supports_streaming=True,
                                   caption=f"🎬 Vídeo para a Shopee Vídeo{_no_estilo(envio.get('estilo'))}: siga os passos da "
                                           "mensagem abaixo.",
                                   **await videos.para_o_telegram(arquivo))
    await bot.send_message(admin_id, envio["passos"] + aviso, parse_mode="HTML", disable_web_page_preview=True,
                           reply_markup=botoes_da_postagem(envio.get("botoes"), envio["video_id"]))
    registrar(envio["video_id"], "enviado", "", agora, cobrindo=registro.get("cobrindo", False),
              item=registro.get("item", ""), assinatura=registro.get("assinatura", ""),
              em_uso=registro.get("em_uso", ""), narracao=registro.get("narracao", ""), rosto=registro.get("rosto", ""),
              contagem=registro.get("contagem"), estilo=_estilo_do_envio(envio),
              cena=envio.get("abertura") if envio.get("do_claude") else registro.get("cena", ""),
              capa=await asyncio.to_thread(visualizacoes.marca_do_video, arquivo))
    guardar_o_mandado(envio["video_id"], enviado, envio.get("para_voltar"))
    if envio.get("no_grupo") and envio.get("passos_do_grupo"):
        try:
            await _mandar_ao_amigo(bot, envio["no_grupo"], arquivo, envio["passos_do_grupo"] + aviso,
                                   estilo=envio.get("estilo") or "", botoes=envio.get("botoes_do_grupo"))
        except Exception as e:
            logger.warning(f"⚠️ [Grupo dos Amigos] O vídeo do Rafael não saiu no grupo: {type(e).__name__}")
    return MANDADO_NO_PRIVADO


def nota_do_claude(nota):
    """A nota do Claude sobre o vídeo, em HTML, para o fim dos passos ou da legenda; "" sem ela."""
    return NOTA_DO_CLAUDE.format(nota=html.escape(nota)) if nota else ""


async def mandar_a_nota(bot, envio, nota, admin_id=None):
    """
    A nota do Claude sobre um vídeo que já foi com a edição do robô e que ele não editou: no privado do Rafael ou no
    grupo, em resposta ao pedido do amigo.
    """
    texto = NOTA_SEM_O_EDITADO.format(nota=html.escape(nota))
    if envio.get("tipo") == espera.DO_RAFAEL:
        return await bot.send_message(admin_id, texto, parse_mode="HTML")
    amigo = envio["amigo"]
    return await bot.send_message(amigo["grupo"], texto, parse_mode="HTML",
                                  reply_parameters=_em_resposta_a(amigo.get("responder_a")))


async def entregar_a_segunda_versao(bot, envio, arquivo, admin_id=None, nota=""):
    """
    A 2ª versão do pedido do amigo, com a edição do Claude, no grupo, em resposta ao mesmo pedido (P438 1): só o vídeo,
    porque os passos são os da 1ª. A do vídeo do Rafael (P445 1) vai ao privado dele e, no pedido dele no grupo, ao
    grupo, em resposta ao pedido, com a nota do Claude na legenda, quando há. O registro dos mandados não muda (o vídeo
    já foi como enviado). A tarefa do espera_do_claude chama.
    """
    from aiogram.types import FSInputFile
    nota = nota_do_claude(nota)
    if envio.get("tipo") == espera.DO_RAFAEL:
        enviado = await bot.send_video(admin_id, video=FSInputFile(arquivo), supports_streaming=True, parse_mode="HTML",
                                       caption=LEGENDA_DA_SEGUNDA_VERSAO_DO_RAFAEL + nota, **await videos.para_o_telegram(arquivo))
        anotar_as_duas_versoes(envio.get("video_id") or "")
        guardar_o_mandado(envio.get("video_id") or "", enviado)
        no_grupo = envio.get("no_grupo")
        if no_grupo:
            try:
                await bot.send_video(no_grupo["grupo"], video=FSInputFile(arquivo), supports_streaming=True,
                                     caption=LEGENDA_DA_SEGUNDA_VERSAO.format(mencao=no_grupo["mencao"]) + nota,
                                     parse_mode="HTML", reply_parameters=_em_resposta_a(no_grupo.get("responder_a")),
                                     **await videos.para_o_telegram(arquivo))
            except Exception as e:
                logger.warning(f"⚠️ [Grupo dos Amigos] A 2ª versão do Rafael não saiu no grupo: {type(e).__name__}")
        return MANDADO_NO_PRIVADO
    amigo = envio["amigo"]
    await bot.send_video(amigo["grupo"], video=FSInputFile(arquivo), supports_streaming=True,
                         caption=LEGENDA_DA_SEGUNDA_VERSAO.format(mencao=amigo["mencao"]) + nota, parse_mode="HTML",
                         reply_parameters=_em_resposta_a(amigo.get("responder_a")),
                         **await videos.para_o_telegram(arquivo))
    return MANDADO_AO_AMIGO


async def _esperar_o_claude(envio, video, arquivo, textos, anotado, fonte, pasta, narrar):
    """
    O vídeo preparado espera a edição do Claude (P434 1: espera_do_claude.esperar)? Só com a edição ligada (a normal
    feita, arquivo, fica de reserva), fora da bebida alcoólica (a capa dos avisos, P43) e com o que a edição normal
    guardou para a capa, a seta e a chamada irem por cima do editado. Os dados do Claude levam o nome do produto, a vez
    da narração (P355 1), a frase do começo da edição normal (P390 1), o estilo da edição do servidor e, no vídeo que já
    foi com ela, a marca da 2ª versão (P447 1). True quando ficou esperando.
    """
    if (not pasta or not _edicao_ligada(fonte) or textos.get("bebida_alcoolica") or not anotado.get("refazer")
            or not espera.pode_esperar()):
        return False
    guardados = (anotado["refazer"] or {}).get("textos") or {}
    dados = {"nome": video.get("nome") or "", "narracao": (anotado.get("narracao") or "") if narrar else "nenhuma",
             "frase_do_comeco": guardados.get("gancho") or "", "abertura": anotado.get("abertura") or ""}
    if envio.get(espera.SEGUNDA_VERSAO):
        # Quem pediu já tem o vídeo com a edição do servidor: a do Claude vai como a 2ª versão (P438 1 e P447 1).
        dados[espera.SEGUNDA_VERSAO] = True
    if envio.get("entregar_em"):
        # A hora em que o vídeo automático chega ao Rafael: até ela, o Claude ainda pode abrir o pacote.
        dados["entregar_em"] = envio["entregar_em"]
    if envio.get("estilo"):
        # A do Claude vai de preferência noutro estilo; a do horário também pode virar a 2ª versão (P445 1).
        dados["estilo_da_primeira"] = envio["estilo"]
    envio = dict(envio, refazer=anotado["refazer"])
    return await asyncio.to_thread(espera.esperar, envio, video["arquivo"], arquivo, anotado.get("foto"), dados)


async def link_para_o_grupo(link):
    """
    O link do vídeo nos passos que vão ao grupo dos amigos, convertido no link de afiliado do Rafael, com a etiqueta
    do grupo: quem o abre para favoritar o produto fica com ele, e a compra dessa pessoa nos 7 dias da Shopee dá a
    comissão a ele. O link da fonte pode ser de outro afiliado (o Espião guarda o do canal de origem). Sem a
    conversão, vai o da fonte, como nos outros robôs (o api_shopee anota o link sem conversão, que o diagnóstico
    conta). No privado do Rafael, o link continua o da fonte.
    Pedido do Rafael (22/11): DECISOES.md, Shopee Vídeo.
    """
    return await api_shopee.converter_link_shopee(link, DO_GRUPO_DOS_AMIGOS)


def _assinatura_do(video):
    """A assinatura da imagem do vídeo, como no robô (robo_shopee_video.assinatura_do; P307)."""
    import robo_shopee_video
    return robo_shopee_video.assinatura_do(video)


def _video_ja_usado(assinatura):
    """Se o vídeo é o de um que o robô ou o assistente já usou (robo_shopee_video.video_ja_usado; P307)."""
    import robo_shopee_video
    return robo_shopee_video.video_ja_usado(assinatura)


def _ja_mandado(id_unico):
    """Se o vídeo já está no registro dos mandados (de outra pessoa ou do robô)."""
    with db.conexao() as con:
        _criar_tabela(con)
        return con.execute("SELECT 1 FROM shopee_video_enviados WHERE id_unico = ?", (id_unico,)).fetchone() is not None


def _em_resposta_a(mensagem_id):
    """A resposta a uma mensagem do grupo que vai mesmo se a mensagem tiver sido apagada."""
    from aiogram.types import ReplyParameters
    return ReplyParameters(message_id=mensagem_id, allow_sending_without_reply=True) if mensagem_id else None


async def _mandar_ao_amigo(bot, amigo, arquivo, passos, estilo="", botoes=None):
    """
    O vídeo no grupo dos amigos, em resposta à mensagem do pedido (P272 2), e os passos em resposta ao vídeo: com
    outros pedidos na fila, cada um fica junto do seu. estilo: o da edição do servidor, na legenda (P447 1). botoes: os
    dos passos, sem o Postei ✅ (botoes_da_postagem).
    """
    from aiogram.types import FSInputFile
    legenda = (f"🎬 {amigo['mencao']}, o seu vídeo para a Shopee Vídeo{_no_estilo(estilo)}. Os passos vêm em resposta a "
               "ele, logo abaixo.")
    enviado = await bot.send_video(amigo["grupo"], video=FSInputFile(arquivo), supports_streaming=True,
                                   caption=legenda, parse_mode="HTML",
                                   reply_parameters=_em_resposta_a(amigo.get("responder_a")),
                                   **await videos.para_o_telegram(arquivo))
    await bot.send_message(amigo["grupo"], passos, parse_mode="HTML", disable_web_page_preview=True,
                           reply_parameters=_em_resposta_a(getattr(enviado, "message_id", None)),
                           reply_markup=botoes_da_postagem(botoes))
