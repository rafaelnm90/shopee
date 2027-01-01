"""
Vídeos novos dos produtos que já venderam pelos vídeos do Rafael (os campeões), para ele postar.

Poucos produtos rendem quase toda a comissão, e a venda de cada um cai quando o vídeo dele envelhece. Uma vez por dia, a conta
do motor_userbot procura os campeões, pela busca do Telegram, nos grupos de onde os robôs já tiram vídeos (os Grupos Vigiados e
o do pack), sem escrever nada neles. O vídeo achado só fica guardado quando a IA vê nele o produto do anúncio do campeão, e vai
com o link desse anúncio, que é o que já vendeu.

Um vídeo de cada campeão vai na frente da fila em que o robô e o modo assistente escolhem o próximo
(assistente_shopee_video._candidatos), e um por dia, o do que mais rendeu, ganha a escolha (com_o_do_dia). A dos outros continua a
mesma: o que paga e vende mais, sem repetir o produto antes da hora (P307 e P323 1) nem o mesmo vídeo. Eles são só do Rafael: o
grupo dos amigos não os recebe.

Do mesmo jeito, e com limites próprios, entram os vídeos dos irmãos dos campeões, outros produtos do mesmo tipo (irmaos_dos_campeoes),
os dos produtos das lojas que convidaram a conta dele com uma comissão maior (ofertas_exclusivas) e os das lojas que mais pagam entre
todas (lojas_pela_comissao): vão perto do começo da fila, e a escolha decide se algum ganha dos outros. E os dos produtos da próxima data do comércio (videos_da_epoca). O do produto que ele escolhe pelo link
(procurar_um) vai só ao pedido dele (video_do_produto).

No banco (chave videos_dos_campeoes), as buscas de cada campeão, os posts já olhados e os vídeos guardados. No registro, só
contagens: os nomes dos produtos ficam no banco e no pacote cifrado do Claude (para_o_claude).

Usado por: motor_userbot (a busca), videos_da_epoca, video_do_produto, assistente_shopee_video, painel_shopee_video e olhar_canais.
Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
"""
import asyncio
import io
import json
import logging
import os
import random
import re
import tempfile
import time
import unicodedata
from collections import Counter
from datetime import datetime, timedelta

import apelacoes_shopee_video as apelacoes
import api_shopee
import convites_nos_grupos
import db
import defeitos_da_origem
import irmaos_dos_campeoes
import lojas_pela_comissao
import ofertas_exclusivas
import pack_de_videos
import registro_processos
import replicas
import vendas
from fuso import fuso_horario
from links_shopee import extrair_link_shopee
from registro_admins import conversas_do_rafael
from videos import calcular_hash_video, mesmo_video, quadros, verificar_e_otimizar_video

logger = logging.getLogger("Videos_dos_Campeoes")

CHAVE = "videos_dos_campeoes"
LIGADO = True
PASTA = os.path.expanduser("~/shopee_video/campeoes")
PROCESSO_DA_BUSCA = "campeões: busca de vídeos"
PROCESSO_DO_VIDEO = "campeões: vídeo"
PROCESSO_DOS_IRMAOS = "campeões: busca dos irmãos"
PROCESSO_DAS_LOJAS = "campeões: busca das ofertas exclusivas"
PROCESSO_DA_COMISSAO = "campeões: busca das lojas que mais pagam"

COMECO, OLHADA_A_CADA = 8 * 60, 30 * 60       # s
# A cota grátis da IA vira às 4h ou às 5h de Brasília: a busca usa o que sobrou dela, antes do 1º vídeo do dia. No dia em que não
# sobrou nada, ela volta uma vez, DEPOIS_DA_VIRADA minutos depois da virada.
HORA_DA_BUSCA, DEPOIS_DA_VIRADA = 3, 10
DIAS_DAS_VENDAS, MINIMO_DE_UNIDADES, CAMPEOES = 90, 2, 10
BUSCAS_POR_CAMPEAO, RESULTADOS = 3, 60
# Até quantas mensagens de uma busca são lidas para juntar os RESULTADOS que servem (posts_da_busca), e os segundos entre uma página e
# outra. Com os RESULTADOS mais novos de limite, os já olhados e os dos canais do Rafael ocupavam a lista toda, e a busca parava de achar: em
# 31/12/2026 e 01/01/2027, 0 posts dos campeões, e, na noite de 01/01, 0 da Volta às Aulas.
LIDOS_POR_BUSCA, RESPIRO_DAS_PAGINAS = 300, 1.0
# Dos primeiros posts de cada campeão, para ver a que anúncio cada um leva: a IA olha antes o do mesmo anúncio e o de nome
# parecido, e não olha o que é claramente de outro produto. Só pela ordem da busca, em 23 e 24/12/2026, ela olhou 32 vídeos,
# e um só era do campeão.
LINKS_ABERTOS, LINKS_JUNTOS = 30, 3
PARECIDO = 0.35                   # quanto das palavras do nome do campeão o outro anúncio também tem (_parecido)
RESPIRO = 2.0                     # s entre uma busca no Telegram e outra
# Quase todo vídeo olhado para nos quadros dele, um pedido pequeno à IA (_pode_ser). Até 25/12/2026, com o vídeo inteiro em cada um,
# eram 16 por dia: 48 olhados em três dias, um só do campeão, e a busca acabava antes dos últimos produtos.
OLHADOS_POR_CAMPEAO, OLHADOS_POR_DIA = 8, 48
POR_CAMPEAO_NO_DIA, POR_DIA = 2, 6
GUARDADOS_POR_CAMPEAO = 3
SEM_RESPOSTA_SEGUIDAS = 2         # a IA sem cota: a busca segue amanhã
VEZES_DA_IA = 2                   # só fica o vídeo confirmado em todas
# O jeito de procurar e de conferir o produto: com outro, os vídeos guardados pelo de antes saem, e a busca do dia roda de novo.
CONFERENCIA = 2
VISTOS_GUARDADOS = 6000           # uns 10 dias de buscas: o que sai daqui voltaria a ser olhado
DIAS_GUARDADOS, DIAS_DO_USADO = 30, 2
# A escolha olha os 10 primeiros da fila com oferta: sobram lugares para os vídeos novos dos grupos.
NA_FRENTE = 4
ESPERA_DO_PRODUTO = timedelta(days=2)         # entre um vídeo e outro do mesmo campeão mandados ao Rafael
FORMATO = "%Y-%m-%d %H:%M:%S"
ID_DE_CAMPEAO = re.compile(r"(?:^|[^a-z])campeao_")
# Os irmãos dos campeões: outros produtos do mesmo tipo dos que já venderam pelos vídeos dele, com os limites à parte.
OLHADOS_DOS_IRMAOS, GUARDADOS_DOS_IRMAOS, IRMAOS_NA_FRENTE = 24, 3, 2
ID_DE_IRMAO = re.compile(r"(?:^|[^a-z])irmao_")
# Os produtos das lojas que convidaram a conta dele e os das que mais pagam: poucos, e vídeo do mesmo produto é mais raro. Os limites
# são à parte, e de cada lista, para eles terem a vez, porque os campeões gastam sempre os do dia. LOJAS_NA_FRENTE conta as duas juntas.
OLHADOS_DAS_LOJAS, GUARDADOS_DAS_LOJAS, LOJAS_NA_FRENTE = 18, 2, 2
ID_DE_EXCLUSIVA, ID_DA_COMISSAO = re.compile(r"(?:^|[^a-z])exclusiva_"), re.compile(r"(?:^|[^a-z])comissao_")
# Os dos produtos da próxima data do comércio (videos_da_epoca). NO_COMECO: quantos daqui vão na frente da fila, ao todo.
DA_EPOCA_NA_FRENTE, NO_COMECO = 2, 8
DO_CLIMA_NA_FRENTE = 1      # o do clima da estação (pedido do Rafael de 30/12/2026), depois dos campeões
ID_DA_EPOCA = re.compile(r"(?:^|[^a-z])epoca_")
# O comercial que o servidor faz com a foto do anúncio (comercial_da_foto): o das Ofertas Exclusivas entra na vez delas, e o dos
# produtos em alta, um por vez, depois dos outros.
ID_DE_COMERCIAL = re.compile(r"(?:^|[^a-z])comercial_")
# O vídeo do produto que o Rafael pediu pelo link: fica fora da fila, porque vai direto ao pedido dele.
ID_DE_PEDIDO = re.compile(r"(?:^|[^a-z])pedido_")
PROCESSO_DO_PEDIDO = "campeões: busca do produto pedido"
OLHADOS_DO_PEDIDO, DE_CADA_VEZ = 6, 3       # quantos a IA olha, e quantos ao mesmo tempo: ele está esperando

GUARDADO, OUTRO_PRODUTO, SEM_OS_PRODUTOS = "guardado", "outro produto no vídeo", "sem os produtos"
SEM_COTA = "sem a cota da IA: volta depois da virada"
REPETIDO, JA_USADO, FORA_DO_TEMPO = "repetido", "já usado", "fora do tempo da Shopee Vídeo"
COM_DEFEITOS = "cheio de defeitos"          # já na origem (defeitos_da_origem): nem é guardado
NAO_BAIXOU, SEM_RESPOSTA = "não baixou", "sem resposta da IA"
# Os que ficam para olhar de novo no dia seguinte.
DE_NOVO = (NAO_BAIXOU, SEM_RESPOSTA)

PROMPT_DAS_BUSCAS = (
    'Este é o nome de um anúncio da Shopee: "{nome}". A imagem é a foto dele.\n'
    "Vou procurar, na busca do Telegram, posts de canais de achadinhos com um vídeo deste mesmo produto. Escreva de 1 a 3 buscas "
    "curtas, de 1 a 3 palavras cada, da mais certa para a mais geral: primeiro, o nome comum do produto com a marca ou o modelo que "
    "se lê no nome ou na foto, quando há (ex.: \"capacete fw3\"); depois, só o nome que as pessoas dão a ele no dia a dia. Sem cor, "
    "medida nem quantidade.\n" + replicas.NO_PEDIDO.replace("no vídeo ou na foto do anúncio", "na foto dele") + "\n"
    'Responda só com um JSON: {{"buscas": ["..."], ' + replicas.NO_JSON + "}}")
# A busca acha pelo tipo de produto, e a maioria dos vídeos é de outra marca ou de outro modelo: a IA compara com a foto do
# anúncio e descreve os dois antes de decidir. Só com o nome, ela aceitou, em 23/12/2026, sandálias de duas outras marcas e um
# capacete aberto no lugar do fechado. As partes que se repetem são as da conferência do robô (postador_shopee_video).
PROMPT_DO_PRODUTO = (
    "Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo. A imagem que vai junto com o vídeo é a foto do "
    'anúncio que vai ser anexado a ele: "{nome}".\n'
    "A Shopee pune quando o produto anexado não é o produto mostrado no vídeo. Este vídeo foi achado só pelo tipo do produto: quase "
    "sempre, ele mostra outra marca ou outro modelo.\n"
    "Assista ao vídeo inteiro, compare com a foto e diga se ele mostra esse mesmo produto: o mesmo item, da mesma marca e do mesmo "
    "modelo, numa cor que a foto mostra. Outro produto do mesmo tipo, de outra marca, com outro formato ou modelo, {outra_medida}, "
    "{outra_versao}, em outra cor ou estampa, só um acessório dele, ou um vídeo em que ele não aparece, não confere. Na dúvida, "
    "não confere. {detalhes} {varias_cores} {so_o_que_se_ve}\n"
    'Responda só com um JSON, nesta ordem: {{"produto_do_video": "a marca, o formato e o desenho do produto do vídeo", '
    '"produto_do_anuncio": "o mesmo, do produto da foto", "diferencas": "o que um tem de diferente do outro", '
    '"confere": true ou false}}')


# Antes do vídeo inteiro, que demora a subir e a ser visto, a IA olha só alguns quadros dele: o que mostra claramente outro produto,
# que é a maioria, para aqui.
QUADROS_DA_OLHADA, LARGURA_DO_QUADRO = 6, 400
# Na busca do dia, até JUNTOS_NA_OLHADA vídeos vão num pedido só, cada um numa folha com os quadros dele: um pedido para cada vídeo
# gastou, em 27/12/2026, 65 da cota grátis do dia, e a busca guardou um.
JUNTOS_NA_OLHADA, COLUNAS_DA_FOLHA = 4, 3
# Um em cada sete dos que param ali vai também ao vídeo inteiro, para o registro contar se os quadros acertam (na busca do dia:
# quem pediu um vídeo não espera por isso). Um pedido por vídeo acertou 25 de 25 em duas noites.
PROCESSO_DOS_QUADROS = "campeões: olhada nos quadros"
QUADROS_CERTOS, QUADROS_ERRADOS, CONFERE_OS_QUADROS = "acertou", "errou", 0.15
PROMPT_DA_OLHADA = (
    'A 1ª imagem é a foto do anúncio de "{nome}", na Shopee. As outras são quadros de um vídeo, do começo ao fim. O vídeo pode ser '
    "desse mesmo produto? true quando algum quadro mostra um do mesmo tipo com o formato, o desenho e a cor de um da foto, também de "
    "longe ou por um pedaço. false só quando dá para ver que o do vídeo é outro, ou quando nenhum quadro mostra um desse tipo. Na "
    'dúvida, true. Responda só com um JSON: {{"produto_do_video": "o que os quadros mostram, em poucas palavras", "pode_ser": true ou '
    "false}}")
PROMPT_DA_OLHADA_EM_VARIOS = (
    'A 1ª imagem é a foto do anúncio de "{nome}", na Shopee. Cada uma das outras {quantos} imagens é um vídeo diferente: os quadros '
    "dele, do começo ao fim, da esquerda para a direita e de cima para baixo. Para cada vídeo, na ordem das imagens, ele pode ser desse "
    "mesmo produto? true quando algum quadro dele mostra um do mesmo tipo com o formato, o desenho e a cor de um da foto, também de "
    "longe ou por um pedaço. false só quando dá para ver que o do vídeo é outro, ou quando nenhum quadro mostra um desse tipo. Na "
    "dúvida, true. A resposta de um vídeo não muda a dos outros: podem ser todos, alguns ou nenhum.\n"
    'Responda só com um JSON, com os {quantos} vídeos: {{"videos": [{{"video": 1, "produto_do_video": "o que os quadros dele mostram, '
    'em poucas palavras", "pode_ser": true ou false}}, {{"video": 2, ...}}]}}')


def _agora():
    return datetime.now(fuso_horario)


def ler():
    return db.ler_config(CHAVE, {}) or {}


def _guardar(**campos):
    db.atualizar_config(CHAVE, lambda dados: dados.update(campos))


def _apagar(caminho):
    try:
        os.remove(caminho)
    except OSError:
        pass


# --- Os campeões ---

def campeoes(agora=None):
    """
    Os produtos que mais renderam pelos vídeos do Rafael nos últimos DIAS_DAS_VENDAS dias, com MINIMO_DE_UNIDADES vendidas ou
    mais, do que mais rendeu para o que menos: [{"id", "nome", "unidades", "comissao"}], sem os que estão fora de vez dos
    vídeos (replicas.fora).
    """
    agora, fora = agora or _agora(), replicas.fora()
    pedidos = db.ler_config("banco_pedidos", {}) or {}
    vendidos = vendas.vendidos_pelos_videos(pedidos, (agora - timedelta(days=DIAS_DAS_VENDAS)).strftime("%Y-%m-%d"))
    return [{"id": c["id"], "nome": c["nome"], "unidades": vendidos[c["id"]], "comissao": round(c["comissao"], 2)}
            for c in vendas.campeoes(pedidos, agora, quantos=None)
            if vendidos.get(c["id"], 0) >= MINIMO_DE_UNIDADES and c["id"] not in fora][:CAMPEOES]


def _anuncio_serve(oferta):
    """O anúncio do campeão ainda está à venda, com a nota boa e pagando o mínimo por venda da escolha do robô?"""
    import robo_shopee_video as robo    # ele importa o assistente, que importa este módulo
    if not oferta or not oferta.get("productLink"):
        return False
    try:
        preco, nota = float(oferta.get("priceMin") or 0), float(oferta.get("ratingStar") or 0)
    except (TypeError, ValueError):
        return False
    return (nota >= robo.NOTA_DA_ESCOLHA
            and robo.valor_por_venda(preco, api_shopee.porcento_no_video(oferta)) >= robo.MINIMO_POR_VENDA)


async def anuncio_ainda_serve(item):
    """O anúncio do produto, agora, ainda serve para um vídeo (_anuncio_serve)?"""
    return _anuncio_serve(await api_shopee.oferta_do_item(item))


async def para_o_comercial(agora, fora):
    """
    Os campeões que podem ganhar um comercial feito com a foto do anúncio (comercial_da_foto), do que mais rendeu para o que menos, sem
    os itens de fora: o produto com o anúncio de agora ainda bom, na forma dos candidatos de lá.
    """
    import robo_shopee_video as robo
    for campeao in campeoes(agora):
        oferta = await api_shopee.oferta_do_item(campeao["id"]) if campeao["id"] not in fora else None
        if _anuncio_serve(oferta) and oferta.get("imageUrl"):
            yield {"item": campeao["id"], "nome": campeao["nome"], "link": oferta["productLink"], "imagem": oferta["imageUrl"],
                   "valor": robo.valor_por_venda(float(oferta["priceMin"]), api_shopee.porcento_no_video(oferta)),
                   "vendas": int(float(oferta.get("sales") or 0)), "nota": float(oferta["ratingStar"]), "campeao": True,
                   "unidades": campeao["unidades"], "comissao": campeao["comissao"]}


# --- Os vídeos guardados ---

def guardados():
    """Os vídeos dos campeões que ainda têm o arquivo, conferidos do jeito de agora, sem os de produto fora de vez (replicas.fora)."""
    fora = replicas.fora()
    return [video for video in ler().get("videos") or []
            if LIGADO and video.get("conferencia") == CONFERENCIA and str(video.get("item") or "") not in fora
            and os.path.exists(video.get("caminho_video") or "")]


def eh_de_campeao(id_video):
    """O id é de um vídeo daqui, sozinho ou com a fonte na frente ("viral:campeao_...")?"""
    return bool(ID_DE_CAMPEAO.search(str(id_video or "")))


def irmao_de(id_video):
    """Quantas unidades já vendeu o campeão de que o produto do vídeo é irmão (irmaos_dos_campeoes); 0 no que não é de um irmão."""
    if not ID_DE_IRMAO.search(str(id_video or "")):
        return 0
    return next((video.get("irmao") or 0 for video in ler().get("videos") or [] if str(id_video).endswith(video["id"])), 0)


def das_exclusivas(id_video):
    """O id é de um vídeo achado para o produto de uma loja das Ofertas Exclusivas, sozinho ou com a fonte na frente?"""
    return bool(ID_DE_EXCLUSIVA.search(str(id_video or "")))


def das_que_mais_pagam(id_video):
    """O id é de um vídeo achado para o produto de uma das lojas que mais pagam (lojas_pela_comissao), sozinho ou com a fonte na frente?"""
    return bool(ID_DA_COMISSAO.search(str(id_video or "")))


def eh_comercial(id_video):
    """O id é de um comercial feito com a foto do anúncio, sozinho ou com a fonte na frente?"""
    return bool(ID_DE_COMERCIAL.search(str(id_video or "")))


def so_do_rafael(id_video):
    """O vídeo foi achado, ou feito, aqui para o Rafael postar, e não vai a outra pessoa?"""
    return (eh_de_campeao(id_video) or das_exclusivas(id_video) or das_que_mais_pagam(id_video) or eh_comercial(id_video)
            or any(marca.search(str(id_video or "")) for marca in (ID_DA_EPOCA, ID_DE_PEDIDO, ID_DE_IRMAO)))


def _do_campeao(video):
    """
    O vídeo guardado é de um produto que já vendeu, achado nos grupos ou feito com a foto do anúncio dele ("campeao"), e não de um
    irmão dele, de uma loja (_de_loja), da época, de um pedido nem o comercial de outro produto?
    """
    return bool(video.get("campeao")) or not (
        _de_loja(video) or any(video.get(campo) for campo in ("irmao", "epoca", "comercial", "pedido")))


def _de_loja(video):
    """O vídeo guardado é de um produto das lojas que convidaram a conta ou das que mais pagam?"""
    return bool(video.get("loja") or video.get("pela_comissao"))


def guardar(video, agora=None):
    """Um vídeo feito aqui mesmo (comercial_da_foto) na fila, com a conferência e a hora de agora."""
    completo = dict(video, conferencia=CONFERENCIA, data_captura=(agora or _agora()).strftime(FORMATO))
    db.atualizar_config(CHAVE, lambda dados: dados.setdefault("videos", []).append(completo))


def ja_vendeu(id_video):
    """Quantas unidades do produto do vídeo os vídeos do Rafael já venderam (os últimos DIAS_DAS_VENDAS dias); 0 fora daqui."""
    if not eh_de_campeao(id_video):
        return 0
    return next((video.get("unidades") or 0 for video in ler().get("videos") or [] if str(id_video).endswith(video["id"])), 0)


def _usados():
    """Os ids que o assistente mandou ou o robô automático usou, sem a fonte na frente."""
    usados = set()
    with db.conexao() as conexao:
        for consulta in ("SELECT id_unico FROM shopee_video_enviados", "SELECT id_video FROM shopee_video_rascunhos"):
            try:
                usados |= {str(ident or "").split(":", 1)[-1] for (ident,) in conexao.execute(consulta)}
            except Exception:
                pass    # o robô ou o assistente ainda não criou a tabela dele
    return usados


def por_usar():
    """Os vídeos guardados que ninguém usou, o mais novo primeiro."""
    usados = _usados()
    return sorted((video for video in guardados() if video["id"] not in usados),
                  key=lambda video: video.get("data_captura") or "", reverse=True)


# Desde as punições de 03/11/2026, o vídeo novo do Rafael aparece para menos da metade das pessoas de antes, e os que vendem são
# os postados antes delas: com a conta nos pontos da suspensão e poucos dias para eles zerarem, os campeões guardados esperam o
# dia 1º, porque o mesmo vídeo nunca volta. Os outros vídeos seguem. Decisão do Claude pela P449 1 (24/12/2026): DECISOES.md,
# Shopee Vídeo.
def na_frente(agora=None):
    """
    Os vídeos que vão na frente da fila da escolha, até NO_COMECO: os DA_EPOCA_NA_FRENTE da próxima data do comércio que mais
    valem, um de cada campeão, o mais novo, dos NA_FRENTE que mais renderam, os DO_CLIMA_NA_FRENTE do clima da estação, um de cada um
    dos IRMAOS_NA_FRENTE irmãos deles que mais pagam, e depois um de cada produto das ofertas exclusivas e das lojas que mais pagam, dos LOJAS_NA_FRENTE de maior valor por venda, e
    um comercial de um produto em alta; o achado nos grupos, com o
    produto em uso,
    antes do comercial feito com a foto do mesmo produto; sem o produto que ainda não volta (P307 e
    P323 1) nem o de que o Rafael recebeu um vídeo há menos de ESPERA_DO_PRODUTO: o vídeo escolhido antes da hora seria descartado
    de vez. Um erro aqui nunca segura a fila: ela segue sem eles.
    """
    try:
        return _na_frente(agora)
    except Exception as erro:
        logger.warning(f"⚠️ [Campeões] A fila segue sem eles: {type(erro).__name__}")
        return []


def _na_frente(agora):
    import assistente_shopee_video as assistente    # ele importa este módulo
    import videos_da_epoca                          # idem
    disponiveis = [video for video in por_usar() if not video.get("pedido")]
    if not disponiveis:
        return []
    esperam = (assistente.itens_mandados(((agora or _agora()) - ESPERA_DO_PRODUTO).strftime(FORMATO))
               | set(assistente.produtos_ja_postados(agora)))
    de_cada = {}
    for video in sorted(disponiveis, key=lambda video: bool(video.get("comercial"))):
        if video["item"] not in esperam:
            de_cada.setdefault(video["item"], video)
    em_ordem = sorted(de_cada.values(), key=lambda video: -(video.get("comissao") or 0))
    quantos = 0 if apelacoes.falta_pouco_para_zerar(agora or _agora()) else NA_FRENTE
    return (videos_da_epoca.da_vez(em_ordem, agora)[:DA_EPOCA_NA_FRENTE] + [video for video in em_ordem if _do_campeao(video)][:quantos]
            + videos_da_epoca.do_clima(em_ordem, agora)[:DO_CLIMA_NA_FRENTE]
            + [video for video in em_ordem if video.get("irmao")][:IRMAOS_NA_FRENTE]
            + [video for video in em_ordem if _de_loja(video)][:LOJAS_NA_FRENTE]
            + [video for video in em_ordem if video.get("comercial") and not (
                _de_loja(video) or any(video.get(campo) for campo in ("campeao", "irmao", "epoca")))][:1])[:NO_COMECO]


# Pelo que o anúncio paga e vende no geral, o produto caro que nunca vendeu pelos vídeos do Rafael passava na frente do que já
# vendeu: em 23/12/2026, uma air fryer de R$ 26 por venda foi no lugar do chinelo com 304 unidades vendidas pelos vídeos dele.
# Um por dia: os outros vídeos do dia seguem a escolha de sempre (P194 1 e P308 1), e o produto novo continua tendo a vez.
# Decisão do Claude pela P449 1 (24/12/2026): DECISOES.md, Shopee Vídeo.
def _um_ja_foi_hoje(agora):
    """O Rafael já recebeu, ou o robô já usou, um vídeo de campeão hoje (também o que ele trocou por outro)?"""
    hoje = (agora or _agora()).strftime("%Y-%m-%d")
    with db.conexao() as conexao:
        for consulta in ("SELECT id_unico FROM shopee_video_enviados WHERE enviado_em >= ?",
                         "SELECT id_video FROM shopee_video_rascunhos WHERE criado_em >= ?"):
            try:
                if any(eh_de_campeao(ident) for (ident,) in conexao.execute(consulta, (hoje,))):
                    return True
            except Exception:
                pass    # o robô ou o assistente ainda não criou a tabela dele
    return False


def com_o_do_dia(ordem, agora=None):
    """
    As opções da escolha (robo_shopee_video.na_ordem_da_escolha, da que ganha à última) com o vídeo do campeão que mais rendeu
    na frente, e "do_dia" nele, quando nenhum foi hoje. Um erro aqui nunca segura a escolha: ela segue como veio.
    """
    try:
        render = {video["id"]: video.get("comissao") or 0 for video in guardados() if _do_campeao(video)}
        deles = [(rendeu, opcao) for opcao in ordem for ident, rendeu in render.items()
                 if str(opcao["video"]["id"]).endswith(ident)]
        if not deles or _um_ja_foi_hoje(agora):
            return ordem
    except Exception as erro:
        logger.warning(f"⚠️ [Campeões] A escolha segue sem o do dia: {type(erro).__name__}")
        return ordem
    primeiro = max(deles, key=lambda par: par[0])[1]
    return [dict(primeiro, do_dia=True)] + [opcao for opcao in ordem if opcao is not primeiro]


def faxina(agora=None):
    """
    Sai com o arquivo o vídeo com mais de DIAS_GUARDADOS dias, o conferido do jeito de antes, o da época que passou ("ate") e o
    usado há mais de DIAS_DO_USADO dias (antes, a edição ainda pode precisar dele); e o arquivo da pasta que não é de ninguém,
    depois de uma hora.
    """
    agora, usados = agora or _agora(), _usados()
    corte = (agora - timedelta(days=DIAS_GUARDADOS)).strftime(FORMATO)
    do_usado, hoje = (agora - timedelta(days=DIAS_DO_USADO)).strftime(FORMATO), agora.strftime("%Y-%m-%d")

    def velhos(dados):
        videos = dados.get("videos") or []
        for video in videos:
            if video["id"] in usados:
                video.setdefault("usado_em", agora.strftime(FORMATO))
        ficam = [v for v in videos if (v.get("data_captura") or "") >= corte and v.get("usado_em", "9") >= do_usado
                 and ((v.get("conferencia") == CONFERENCIA and (v.get("ate") or hoje) >= hoje) or v["id"] in usados)]
        dados["videos"] = ficam
        return [v for v in videos if v not in ficam]

    for video in db.atualizar_config(CHAVE, velhos) or []:
        _apagar(video.get("caminho_video") or "")
    if not os.path.isdir(PASTA):
        return
    nomes = {os.path.basename(video.get("caminho_video") or "") for video in ler().get("videos") or []}
    for nome in os.listdir(PASTA):
        caminho = os.path.join(PASTA, nome)
        if nome not in nomes and os.path.isfile(caminho) and os.path.getmtime(caminho) < time.time() - 3600:
            _apagar(caminho)


# --- A busca ---

async def _buscas(campeao, foto):
    """
    O que procurar no Telegram para o produto, da busca mais certa para a mais geral: a IA escreve uma vez, vendo a foto do
    anúncio (bytes); sem ela, a 1ª palavra do nome. Nenhuma para o produto que parece réplica (replicas.suspeita): o campeão, que
    já vende, só fica no registro, para o Claude perguntar ao Rafael, e os outros saem de vez dos vídeos; o que ele pediu pelo link
    segue.
    """
    prontas = (ler().get("buscas") or {}).get(campeao["id"])
    if prontas:
        return prontas
    from api_gemini import gerar_texto_gemini    # aqui dentro: o Claude abre o pacote do olhar sem a chave da IA

    from postador_shopee_video import tipo_da_foto
    resposta = await gerar_texto_gemini(PROMPT_DAS_BUSCAS.format(nome=campeao["nome"]), [(foto, tipo_da_foto(foto))])
    achado = re.search(r"\{.*\}", resposta or "", re.S)
    try:
        dados = json.loads(achado.group(0)) if achado else {}
    except ValueError:
        dados = {}
    if not campeao.get("pedido"):
        do_campeao = not any(campeao.get(campo) for campo in ("irmao", "loja", "pela_comissao", "epoca"))
        if await replicas.suspeita(dados, campeao["nome"], campeao["id"], "campeão" if do_campeao else "busca de vídeos"):
            if not do_campeao:
                replicas.tirar([campeao["id"]])
            return []
    lista = dados.get("buscas")
    escritas = [" ".join(str(busca).split())[:40] for busca in (lista if isinstance(lista, list) else [])]
    escritas = [busca for busca in dict.fromkeys(escritas) if busca][:BUSCAS_POR_CAMPEAO]
    if escritas:
        db.atualizar_config(CHAVE, lambda dados: dados.setdefault("buscas", {}).update({campeao["id"]: escritas}))
        return escritas
    return re.findall(r"[^\W\d_]{4,}", campeao["nome"])[:1]


def _liberados():
    """As formas ("-100..." e "@nome") dos grupos que valem: os Grupos Vigiados e o do pack, sem a lista negra nem os do Rafael."""
    alvos = db.ler_config("alvos_espiao", {}) or {}
    formas = {convites_nos_grupos._alvo(alvo) for alvo in alvos.get("alvos") or [] if alvo}
    formas -= {convites_nos_grupos._alvo(alvo) for alvo in alvos.get("blacklist") or [] if alvo}
    formas -= {str(chat_id) for chat_id, _nome in conversas_do_rafael()}
    return formas | {pack_de_videos.grupo_liberado()} - {""}


def _vale(mensagem, liberados):
    """O post é um vídeo com link da Shopee, de um tamanho que o bot manda, num grupo que vale e que deixa salvar?"""
    grupo = getattr(mensagem, "chat", None)
    nome = getattr(grupo, "username", None)
    formas = {str(mensagem.chat_id)} | ({f"@{nome.lower()}"} if nome else set())
    return bool(formas & liberados and not getattr(grupo, "noforwards", False) and not getattr(mensagem, "noforwards", False)
                and getattr(mensagem, "video", None) and extrair_link_shopee(mensagem)
                and (getattr(getattr(mensagem, "file", None), "size", None) or 0) <= pack_de_videos.MAIOR_VIDEO)


async def _item_do_post(mensagem):
    """O número do produto a que o link do post leva; "" quando ele não leva a um."""
    try:
        produto = api_shopee.produto_do_link(await api_shopee.link_para_converter(extrair_link_shopee(mensagem)))
    except Exception as erro:
        logger.debug(f"🏆 [Campeões] Um link não abriu: {type(erro).__name__}")
        produto = None
    return produto.rsplit("/", 1)[-1] if produto else ""


def _marca_do_post(mensagem, item):
    return f"{mensagem.chat_id}:{mensagem.id}:{item}"


# As palavras que quase todo anúncio tem e não dizem qual é o produto.
_VAZIAS = {"com", "sem", "para", "kit", "novo", "nova", "original", "oferta", "envio", "frete", "gratis", "unidade", "unidades",
           "peca", "pecas", "cor", "cores", "pronta", "entrega", "promocao"}


def _palavras(nome):
    sem_acento = unicodedata.normalize("NFKD", str(nome or "").lower()).encode("ascii", "ignore").decode()
    return {palavra for palavra in re.findall(r"[a-z0-9]{3,}", sem_acento) if palavra not in _VAZIAS}


def _parecido(nome, outro, de_quase_todos=frozenset()):
    """
    Quanto das palavras que dizem qual é o produto o outro anúncio também tem, de 0 a 1: as do nome do campeão, sem as que quase
    todo anúncio achado tem ("capacete"), porque o tipo do produto a busca já garantiu.
    """
    dele = (_palavras(nome) - de_quase_todos) or _palavras(nome)
    return len(dele & _palavras(outro)) / len(dele) if dele else 0.0


async def _anuncios(posts):
    """[(o número, o nome)] do anúncio a que o link de cada post leva; vazios quando ele não leva a um ou a API não o acha."""
    vez, nomes = asyncio.Semaphore(LINKS_JUNTOS), {}

    async def um(post):
        async with vez:
            item = await _item_do_post(post)
            if item and item not in nomes:
                nomes[item] = ((await api_shopee.anuncio_do_item(item)) or {}).get("nome") or ""
        return item, nomes.get(item, "")

    return await asyncio.gather(*(um(post) for post in posts))


async def _pelo_anuncio(posts, campeao):
    """
    (os que vale olhar, os de outro produto) entre os posts, pelo anúncio a que os LINKS_ABERTOS primeiros levam: o do mesmo
    anúncio, depois os de nome parecido, o mais parecido antes, e, por último, os que não dizem o anúncio (o link de um vídeo).
    """
    abertos = list(zip(posts, await _anuncios(posts[:LINKS_ABERTOS])))
    nomes = [nome for _post, (item, nome) in abertos if nome and item != campeao["id"]]
    vezes = Counter(palavra for nome in nomes for palavra in _palavras(nome))
    de_quase_todos = {palavra for palavra, quantas in vezes.items() if len(nomes) >= 4 and quantas > len(nomes) / 2}
    mesmos, parecidos, sem_anuncio, outros = [], [], [], []
    for post, (item, nome) in abertos:
        quanto = _parecido(campeao["nome"], nome, de_quase_todos)
        if item == campeao["id"]:
            mesmos.append(post)
        elif not nome:
            sem_anuncio.append(post)
        elif quanto >= PARECIDO:
            parecidos.append((quanto, post))
        else:
            outros.append(post)
    parecidos = [post for _quanto, post in sorted(parecidos, key=lambda par: -par[0])]
    return mesmos + parecidos + sem_anuncio + posts[LINKS_ABERTOS:], outros


async def posts_da_busca(client, onde, busca, serve, **opcoes):
    """
    Os posts com vídeo que a busca do Telegram acha e que servem (serve(post)), do mais novo ao mais velho: até RESULTADOS, lendo até
    LIDOS_POR_BUSCA. Sem o grupo (onde None), a busca é em todas as conversas da conta. Também para a época (videos_da_epoca).
    """
    from telethon.tl.types import InputMessagesFilterVideo
    achados = []
    async for post in client.iter_messages(onde, search=busca, filter=InputMessagesFilterVideo(), limit=LIDOS_POR_BUSCA,
                                           wait_time=RESPIRO_DAS_PAGINAS, **opcoes):
        if serve(post):
            achados.append(post)
            if len(achados) >= RESULTADOS:
                break
    return achados


async def _posts(client, campeao, foto, liberados):
    """
    (os que vale olhar, os de outro produto) entre os posts com vídeo que a busca do Telegram acha para o produto e que ainda
    não foram olhados: os da busca mais certa antes, com os do pack na frente, porque vêm sem a marca de ninguém por cima, e, em
    cada parte, o mais novo primeiro; e, por cima dessa ordem, a do anúncio de cada um (_pelo_anuncio).
    """
    vistos, do_pack, achados = set(ler().get("vistos") or []), pack_de_videos.grupo_liberado(), {}

    def serve(post):
        return _marca_do_post(post, campeao["id"]) not in vistos and _vale(post, liberados)
    lugares = [int(do_pack), None] if do_pack else [None]
    for ordem, busca in enumerate(await _buscas(campeao, foto)):
        for onde in lugares:
            for post in await posts_da_busca(client, onde, busca, serve):
                achados.setdefault(_marca_do_post(post, campeao["id"]), (-ordem, post))
            await asyncio.sleep(RESPIRO)
    em_ordem = [post for _ordem, post in sorted(achados.values(), key=lambda a: (a[0], str(a[1].chat_id) == do_pack, a[1].date),
                                                reverse=True)]
    return await _pelo_anuncio(em_ordem, campeao)


def _alguns_quadros(arquivo):
    """Os QUADROS_DA_OLHADA do vídeo (bytes), do começo ao fim; [] quando ele não abre."""
    with tempfile.TemporaryDirectory() as pasta:
        quantos, feitos = quadros(arquivo, pasta, QUADROS_DA_OLHADA, LARGURA_DO_QUADRO), []
        for n in range(1, QUADROS_DA_OLHADA + 1 if quantos else 1):
            caminho = os.path.join(pasta, f"quadro_{n}.jpg")
            if os.path.exists(caminho):
                with open(caminho, "rb") as quadro:
                    feitos.append(quadro.read())
    return feitos


async def _pode_ser(arquivo, campeao, foto):
    """O vídeo pode ser do produto da foto, só pelos quadros dele? False só com a certeza da IA de que é outro."""
    from api_gemini import gerar_texto_gemini

    import postador_shopee_video as ps
    do_video = await asyncio.to_thread(_alguns_quadros, arquivo)
    if not do_video:
        return True
    dados = ps._json_da_ia(await gerar_texto_gemini(PROMPT_DA_OLHADA.format(nome=campeao["nome"]),
                                                    [(foto, ps.tipo_da_foto(foto))] + [(quadro, "image/jpeg") for quadro in do_video]))
    return not (isinstance(dados, dict) and dados.get("pode_ser") is False)


def _folha(arquivo):
    """Os quadros da olhada do vídeo numa imagem só (JPEG), do começo ao fim; None quando ele não abre."""
    from PIL import Image
    feitos = [Image.open(io.BytesIO(quadro)).convert("RGB") for quadro in _alguns_quadros(arquivo)]
    if not feitos:
        return None
    largura, altura = feitos[0].size
    folha = Image.new("RGB", (largura * COLUNAS_DA_FOLHA, altura * -(-len(feitos) // COLUNAS_DA_FOLHA)), "white")
    for n, quadro in enumerate(feitos):
        folha.paste(quadro, (n % COLUNAS_DA_FOLHA * largura, n // COLUNAS_DA_FOLHA * altura))
    guardada = io.BytesIO()
    folha.save(guardada, "JPEG", quality=88)
    return guardada.getvalue()


async def _podem_ser(arquivos, campeao, foto):
    """O mesmo do _pode_ser para vários vídeos, num pedido só: [True ou False], na ordem deles. O que não abre ou fica sem resposta, True."""
    from api_gemini import gerar_texto_gemini

    import postador_shopee_video as ps
    if len(arquivos) == 1:
        return [await _pode_ser(arquivos[0], campeao, foto)]
    folhas = [await asyncio.to_thread(_folha, arquivo) for arquivo in arquivos]
    com_folha = [n for n, folha in enumerate(folhas) if folha]
    if not com_folha:
        return [True] * len(arquivos)
    dados = ps._json_da_ia(await gerar_texto_gemini(
        PROMPT_DA_OLHADA_EM_VARIOS.format(nome=campeao["nome"], quantos=len(com_folha)),
        [(foto, ps.tipo_da_foto(foto))] + [(folhas[n], "image/jpeg") for n in com_folha]))
    respostas = dados.get("videos") if isinstance(dados, dict) else None
    fora = {resposta.get("video") for resposta in (respostas if isinstance(respostas, list) else [])
            if isinstance(resposta, dict) and resposta.get("pode_ser") is False}
    return [not (n in com_folha and com_folha.index(n) + 1 in fora) for n in range(len(arquivos))]


async def _e_o_produto(arquivo, campeao, foto, pelos_quadros=None):
    """
    A IA vê no vídeo o produto da foto do anúncio (bytes), nas VEZES_DA_IA vezes? True, False (é outro, já pelos quadros dele ou pelo
    vídeo inteiro) ou None: sem a foto ou sem a resposta dela, nada é guardado. pelos_quadros: a resposta da olhada nos quadros,
    quando ele já foi olhado junto com outros (_podem_ser).
    """
    from api_gemini import analisar_video_gemini

    import postador_shopee_video as ps
    if not foto:
        return None
    if pelos_quadros is None:
        pelos_quadros = await _pode_ser(arquivo, campeao, foto)
    if not pelos_quadros and (campeao.get("pedido") or random.random() >= CONFERE_OS_QUADROS):
        return False
    prompt = PROMPT_DO_PRODUTO.format(nome=campeao["nome"], outra_medida=ps.OUTRA_MEDIDA, outra_versao=ps.OUTRA_VERSAO,
                                      detalhes=ps.DETALHES_QUE_SE_VEEM, varias_cores=ps.VARIAS_CORES_NA_FOTO,
                                      so_o_que_se_ve=ps.SO_O_QUE_SE_VE)
    imagens = [(foto, ps.tipo_da_foto(foto), "A foto do anúncio")]
    confere = True
    for _vez in range(VEZES_DA_IA):
        dados = ps._json_da_ia(await analisar_video_gemini(arquivo, prompt, imagens=imagens))
        confere = dados.get("confere") if isinstance(dados, dict) and isinstance(dados.get("confere"), bool) else None
        if not confere:
            break
    if not pelos_quadros and confere is not None:
        registro_processos.registrar("espiao", PROCESSO_DOS_QUADROS, QUADROS_ERRADOS if confere else QUADROS_CERTOS, "",
                                     ok=not confere)
    return confere


async def _foto_do_anuncio(oferta):
    """A foto do anúncio (bytes), ou None quando ela não baixa."""
    import postador_shopee_video as ps
    try:
        return await asyncio.to_thread(ps.baixar_foto, oferta.get("imageUrl"))
    except Exception as erro:
        logger.warning(f"⚠️ [Campeões] A foto de um anúncio não veio: {type(erro).__name__}")
        return None


def _ja_guardado(marca, assinatura):
    """O mesmo vídeo, no mesmo arquivo ou noutro, já está guardado aqui?"""
    return any(marca == v.get("marca") or mesmo_video(assinatura, v.get("assinatura")) for v in ler().get("videos") or [])


def _ident_livre(comeco):
    """
    Um id novo, com o começo dado, que nenhum arquivo da pasta usa: o sorteio que caísse no nome de um vídeo já guardado, no mesmo
    segundo, o apagaria junto com o repetido (a falha do teste de 27/12, 19h55).
    """
    usados = {os.path.splitext(nome)[0] for nome in os.listdir(PASTA)}
    return next(ident for ident in iter(lambda: f"{comeco}{random.randint(1000, 9999)}", None) if ident not in usados)


async def _baixar(post, campeao):
    """
    O vídeo do post baixado, se ainda serve antes de a IA olhar: {"ident", "caminho", "assinatura", "marca"}; o que não serve sai do
    disco, e volta o porquê (NAO_BAIXOU, FORA_DO_TEMPO, JA_USADO, REPETIDO ou COM_DEFEITOS).
    """
    import assistente_shopee_video as assistente
    do_pack = str(post.chat_id) == pack_de_videos.grupo_liberado()
    # O "pack_" no id mantém as regras do pack: a música trocada e nunca a outra pessoa.
    tipo = next((nome for nome, campo in (("pedido", "pedido"), ("irmao", "irmao"), ("exclusiva", "loja"), ("comissao", "pela_comissao"),
                                          ("epoca", "epoca")) if campeao.get(campo)), "campeao")
    os.makedirs(PASTA, exist_ok=True)
    ident = _ident_livre(f"{tipo}_{'pack_' if do_pack else ''}{int(time.time())}_")
    try:
        caminho = await post.download_media(file=os.path.join(PASTA, ident))
    except Exception as erro:
        logger.debug(f"🏆 [Campeões] Um vídeo não baixou: {type(erro).__name__}")
        caminho = None
    if not caminho:
        return NAO_BAIXOU
    serve = False
    try:
        if not await asyncio.to_thread(assistente._cabe_no_tempo, caminho):
            return FORA_DO_TEMPO
        assinatura = await asyncio.to_thread(assistente._assinatura_do, {"arquivo": caminho})
        if assistente._video_ja_usado(assinatura):
            return JA_USADO
        marca = calcular_hash_video(caminho)
        if _ja_guardado(marca, assinatura):
            return REPETIDO
        # O do produto que o Rafael pediu pelo link vai mesmo com defeitos: ele está esperando, e a edição conserta o que dá.
        if not campeao.get("pedido") and await asyncio.to_thread(defeitos_da_origem.porque_pular, caminho):
            return COM_DEFEITOS
        serve = True
        return {"ident": ident, "caminho": caminho, "assinatura": assinatura, "marca": marca}
    finally:
        if not serve:
            _apagar(caminho)


async def _olhar(post, campeao, oferta, foto, agora):
    """Baixa o vídeo do post e o guarda, se é o produto da foto (_conferir_e_guardar). Devolve o que aconteceu."""
    baixado = await _baixar(post, campeao)
    return baixado if isinstance(baixado, str) else await _conferir_e_guardar(post, baixado, campeao, oferta, foto, agora)


async def _olhar_juntos(posts, campeao, oferta, foto, agora, lugares):
    """
    O _olhar de vários posts, com a olhada nos quadros de todos num pedido só (_podem_ser): [o que aconteceu com cada um], na ordem.
    Guardados os que cabem (lugares), ou com a IA sem responder a dois seguidos, os outros ficam para outra vez (None).
    """
    baixados = [await _baixar(post, campeao) for post in posts]
    com_arquivo = [n for n, baixado in enumerate(baixados) if isinstance(baixado, dict)]
    feitos = [baixado if isinstance(baixado, str) else None for baixado in baixados]
    podem = await _podem_ser([baixados[n]["caminho"] for n in com_arquivo], campeao, foto) if com_arquivo else []
    sem_resposta = 0
    for n, pode_ser in zip(com_arquivo, podem):
        if lugares <= 0 or sem_resposta >= SEM_RESPOSTA_SEGUIDAS:
            _apagar(baixados[n]["caminho"])
            continue
        feitos[n] = await _conferir_e_guardar(posts[n], baixados[n], campeao, oferta, foto, agora, pode_ser)
        lugares -= feitos[n] == GUARDADO
        sem_resposta = _seguidas(sem_resposta, feitos[n])
    return feitos


def _seguidas(sem_resposta, resultado):
    """Quantos vídeos seguidos a IA deixou sem resposta, com o de agora; o que nem chegou a ela (já usado, não baixou) não muda a conta."""
    if resultado == SEM_RESPOSTA:
        return sem_resposta + 1
    return 0 if resultado in (GUARDADO, OUTRO_PRODUTO) else sem_resposta


async def _conferir_e_guardar(post, baixado, campeao, oferta, foto, agora, pelos_quadros=None):
    """
    Guarda o vídeo baixado (_baixar), com o link do anúncio (oferta), se a IA vê nele o produto da foto; se não, o arquivo sai do disco.
    O da época (campeao["epoca"]) vem do link do próprio post, e a conferência com a foto fica para antes de ele ir, como nos vídeos da
    fonte. Devolve o que aconteceu.
    """
    link, caminho, ficou = oferta["productLink"], baixado["caminho"], False
    try:
        if _ja_guardado(baixado["marca"], baixado["assinatura"]):       # outro post da mesma olhada (_olhar_juntos)
            return REPETIDO
        confere = True if campeao.get("epoca") else await _e_o_produto(caminho, campeao, foto, pelos_quadros)
        if not confere:
            return OUTRO_PRODUTO if confere is False else SEM_RESPOSTA
        caminho = await verificar_e_otimizar_video(caminho)
        video = {"id": baixado["ident"], "item": campeao["id"], "nome": campeao["nome"], "unidades": campeao["unidades"],
                 "comissao": campeao["comissao"], "conferencia": CONFERENCIA, "caminho_video": caminho, "link_original": link,
                 "marca": baixado["marca"], "assinatura": baixado["assinatura"], "imagem": oferta.get("imageUrl") or "",
                 "chat_origem": str(post.chat_id),
                 "nome_origem": getattr(getattr(post, "chat", None), "title", None) or "", "msg_id": post.id,
                 "data_captura": agora.strftime(FORMATO),
                 **{campo: campeao[campo] for campo in ("irmao", "loja", "pela_comissao", "epoca", "ate", "pedido") if campeao.get(campo)}}
        db.atualizar_config(CHAVE, lambda dados: dados.setdefault("videos", []).append(video))
        ficou = True
        return GUARDADO
    finally:
        if not ficou:
            _apagar(caminho)


def _na_ordem_da_busca(lista, procurados):
    """
    Os campeões (campeoes) na ordem da busca: antes, o que está há mais tempo sem ser procurado (procurados: {id: quando}),
    e, no empate, o que mais rendeu. Os vídeos que a IA olha no dia (OLHADOS_POR_DIA) podem acabar antes dos últimos, e, sempre
    do que mais rendeu para baixo, eles nunca teriam a vez (a busca de 23/12, 16h31).
    """
    return sorted(lista, key=lambda campeao: procurados.get(campeao["id"], ""))


def _ja_vistos(posts, campeao):
    """Os posts que não voltam a ser olhados para este campeão."""
    marcas = [_marca_do_post(post, campeao["id"]) for post in posts]
    if marcas:
        db.atualizar_config(CHAVE, lambda dados: dados.update(vistos=[*(dados.get("vistos") or []), *marcas][-VISTOS_GUARDADOS:]))


def _procurado(campeao, ficam, agora):
    """Anota quando este produto foi procurado; os que não estão mais entre os da busca (ficam, os ids) saem daqui."""
    db.atualizar_config(CHAVE, lambda dados: dados.update(procurados={
        **{item: quando for item, quando in (dados.get("procurados") or {}).items() if item in ficam},
        campeao["id"]: agora.strftime(FORMATO)}))


async def _procurar(client, lista, ficam, agora, olhados, guardados):
    """
    Os posts que o Telegram acha para cada produto da lista com o anúncio bom e menos de GUARDADOS_POR_CAMPEAO vídeos por usar,
    até tantos olhados pela IA e tantos guardados, revezando entre os produtos (_na_ordem_da_busca). ficam: os ids de todos os
    da busca do dia. Devolve (as contagens, a IA segue respondendo?).
    """
    contas = {"produtos": 0, "sem anúncio bom": 0, "sem a foto": 0, "já com vídeos": 0, "posts": 0, "de outro anúncio": 0,
              "olhados": 0, "guardados": 0}
    liberados, sem_resposta = _liberados(), 0
    for campeao in _na_ordem_da_busca(lista, ler().get("procurados") or {}):
        if contas["guardados"] >= guardados or contas["olhados"] >= olhados or sem_resposta >= SEM_RESPOSTA_SEGUIDAS:
            break
        lugares = min(POR_CAMPEAO_NO_DIA, GUARDADOS_POR_CAMPEAO - sum(v["item"] == campeao["id"] for v in por_usar()))
        if lugares <= 0:
            contas["já com vídeos"] += 1
            continue
        _procurado(campeao, ficam, agora)
        oferta = await api_shopee.oferta_do_item(campeao["id"])
        if not _anuncio_serve(oferta):
            contas["sem anúncio bom"] += 1
            continue
        foto = await _foto_do_anuncio(oferta)
        if not foto:
            contas["sem a foto"] += 1
            continue
        contas["produtos"] += 1
        posts, de_outro = await _posts(client, campeao, foto, liberados)
        contas["posts"] += len(posts) + len(de_outro)
        contas["de outro anúncio"] += len(de_outro)
        # O link de outro produto não é aberto de novo: a próxima vez deste campeão chega aos posts mais velhos.
        _ja_vistos(de_outro, campeao)
        para_olhar = posts[:OLHADOS_POR_CAMPEAO]
        while para_olhar and sem_resposta < SEM_RESPOSTA_SEGUIDAS:
            cabem = min(lugares, guardados - contas["guardados"])
            da_vez, para_olhar = para_olhar[:JUNTOS_NA_OLHADA], para_olhar[JUNTOS_NA_OLHADA:]
            da_vez = da_vez[:olhados - contas["olhados"]]
            if cabem <= 0 or not da_vez:
                break
            for post, resultado in zip(da_vez, await _olhar_juntos(da_vez, campeao, oferta, foto, agora, cabem)):
                if resultado is None:       # ficou para outra vez
                    continue
                registro_processos.registrar("espiao", PROCESSO_DO_VIDEO, resultado, "dos irmãos" if campeao.get("irmao")
                                             else "das ofertas exclusivas" if campeao.get("loja")
                                             else "das lojas que mais pagam" if campeao.get("pela_comissao") else "",
                                             ok=True if resultado == GUARDADO else None)
                contas["olhados"] += 1
                sem_resposta = _seguidas(sem_resposta, resultado)
                if resultado not in DE_NOVO:
                    _ja_vistos([post], campeao)
                if resultado == GUARDADO:
                    contas["guardados"] += 1
                    lugares -= 1
    return contas, sem_resposta < SEM_RESPOSTA_SEGUIDAS


def _em_palavras(contas):
    return ", ".join(f"{quantos} {nome}" for nome, quantos in contas.items())


async def procurar(client, agora=None):
    """
    A busca do dia: os campeões e, com a IA ainda respondendo, os irmãos deles, os produtos das lojas que convidaram a conta dele e os
    das lojas que mais pagam. Devolve as contagens dos campeões; as de cada lista vão ao registro.
    """
    agora = agora or _agora()
    os_campeoes, irmaos, das_lojas = campeoes(agora), [], []
    ids = {campeao["id"] for campeao in os_campeoes}
    try:
        irmaos = _para_procurar(await irmaos_dos_campeoes.produtos_para_a_busca(agora), ids)
    except Exception as erro:
        registro_processos.registrar("espiao", PROCESSO_DOS_IRMAOS, SEM_OS_PRODUTOS, type(erro).__name__, ok=False)
        logger.warning(f"⚠️ [Campeões] Sem os irmãos dos campeões: {type(erro).__name__}")
    ids |= {produto["id"] for produto in irmaos}
    try:
        das_lojas = _para_procurar(await ofertas_exclusivas.produtos_para_a_busca(agora), ids)
    except Exception as erro:
        registro_processos.registrar("espiao", PROCESSO_DAS_LOJAS, SEM_OS_PRODUTOS, type(erro).__name__, ok=False)
        logger.warning(f"⚠️ [Campeões] Sem os produtos das ofertas exclusivas: {type(erro).__name__}")
    ficam = ids | {produto["id"] for produto in das_lojas + lojas_pela_comissao.guardados()}
    contas, a_ia_responde = await _procurar(client, os_campeoes, ficam, agora, OLHADOS_POR_DIA, POR_DIA)
    _guardar(contas=contas, feita_em=agora.strftime(FORMATO))
    registro_processos.registrar("espiao", PROCESSO_DA_BUSCA, "feita", _em_palavras(contas), ok=True)
    if irmaos and a_ia_responde:
        dos_irmaos, a_ia_responde = await _procurar(client, irmaos, ficam, agora, OLHADOS_DOS_IRMAOS, GUARDADOS_DOS_IRMAOS)
        _guardar(contas_dos_irmaos=dos_irmaos)
        registro_processos.registrar("espiao", PROCESSO_DOS_IRMAOS, "feita", _em_palavras(dos_irmaos), ok=True)
    if das_lojas and a_ia_responde:
        das_exclusivas_de_hoje, a_ia_responde = await _procurar(client, das_lojas, ficam, agora, OLHADOS_DAS_LOJAS, GUARDADOS_DAS_LOJAS)
        _guardar(contas_das_lojas=das_exclusivas_de_hoje)
        registro_processos.registrar("espiao", PROCESSO_DAS_LOJAS, "feita", _em_palavras(das_exclusivas_de_hoje), ok=True)
    if a_ia_responde:
        await _procurar_os_da_comissao(client, ids | {produto["id"] for produto in das_lojas}, ficam, agora)
    return contas


def _para_procurar(produtos, fora):
    """Os produtos de lojas na forma da busca, sem os que já estão noutra lista (fora)."""
    return [dict(produto, unidades=0, comissao=produto["valor"]) for produto in produtos if produto["id"] not in fora]


async def _procurar_os_da_comissao(client, fora, ficam, agora):
    """Os produtos das lojas que mais pagam, por último: ler a lista delas leva uns 10 min, e as outras buscas não esperam por ela."""
    try:
        produtos = _para_procurar(await lojas_pela_comissao.produtos_para_a_busca(agora), fora)
    except Exception as erro:
        registro_processos.registrar("espiao", PROCESSO_DA_COMISSAO, SEM_OS_PRODUTOS, type(erro).__name__, ok=False)
        logger.warning(f"⚠️ [Campeões] Sem os produtos das lojas que mais pagam: {type(erro).__name__}")
        return
    if produtos:
        contas, _ = await _procurar(client, produtos, ficam | {produto["id"] for produto in produtos}, agora, OLHADOS_DAS_LOJAS,
                                    GUARDADOS_DAS_LOJAS)
        _guardar(contas_da_comissao=contas)
        registro_processos.registrar("espiao", PROCESSO_DA_COMISSAO, "feita", _em_palavras(contas), ok=True)


async def procurar_um(client, produto, agora=None):
    """
    Um vídeo do produto que o Rafael pediu ({"item", "nome", "valor"}: video_do_produto): o que já está guardado aqui ou o 1º que a
    busca acha nos grupos e a IA confirma com a foto do anúncio, com até OLHADOS_DO_PEDIDO olhados. Devolve o vídeo guardado, ou None.
    A busca que quem pediu interrompe, por demorar, também diz no registro até onde foi.
    """
    agora, item, olhados = agora or _agora(), str(produto["item"]), []
    comeco, no_telegram = time.monotonic(), None

    def ate_onde():
        contados = ", ".join(f"{quantos} {nome}" for nome, quantos in Counter(olhados).items())
        return (f"{no_telegram}" if no_telegram else "procurando no Telegram") + (f"; {contados}" if contados else "")

    def guardado(post=None):
        """O vídeo do produto por usar; com o post, o que saiu dele."""
        return next((video for video in por_usar() if str(video["item"]) == item and (post is None or (
            video["chat_origem"], video["msg_id"]) == (str(post.chat_id), post.id))), None)

    ja, porque = guardado(), ""
    if ja:
        registro_processos.registrar("espiao", PROCESSO_DO_PEDIDO, "já estava guardado", ok=True)
        return ja
    achado = None                       # o post do vídeo: entre os que a IA confirma ao mesmo tempo, o 1º na ordem
    oferta = await api_shopee.oferta_do_item(item)
    foto = await _foto_do_anuncio(oferta) if (oferta or {}).get("productLink") else None
    if foto:
        campeao = {"id": item, "nome": produto["nome"], "unidades": 0, "comissao": round(produto.get("valor") or 0, 2), "pedido": True}
        try:
            posts, de_outro = await _posts(client, campeao, foto, _liberados())
            no_telegram = (f"{len(posts) + len(de_outro)} post(s), {len(de_outro)} de outro anúncio, em "
                           f"{time.monotonic() - comeco:.0f} s")
            _ja_vistos(de_outro, campeao)
            for i in range(0, min(OLHADOS_DO_PEDIDO, len(posts)), DE_CADA_VEZ):
                da_vez = posts[i:i + DE_CADA_VEZ]
                feitos = await asyncio.gather(*(_olhar(post, campeao, oferta, foto, agora) for post in da_vez))
                olhados += feitos
                _ja_vistos([post for post, feito in zip(da_vez, feitos) if feito not in DE_NOVO], campeao)
                achado = next((post for post, feito in zip(da_vez, feitos) if feito == GUARDADO), None)
                if achado or feitos == [SEM_RESPOSTA] * len(feitos):
                    break
        except asyncio.CancelledError:
            registro_processos.registrar("espiao", PROCESSO_DO_PEDIDO, "interrompida", ate_onde(), ok=False)
            raise
        porque = ate_onde()
    registro_processos.registrar("espiao", PROCESSO_DO_PEDIDO, GUARDADO if achado else "nenhum", porque or "sem a foto do anúncio",
                                 ok=True if achado else None)
    return guardado(achado) if achado else None


async def olhada(client, agora=None):
    """
    A faxina e, uma vez por dia, da HORA_DA_BUSCA em diante, a busca (a dos campeões e a da época) e, depois dela, o comercial de um
    produto que não tem vídeo. True quando algum rodou.
    """
    import comercial_da_foto  # os dois importam este módulo
    import videos_da_epoca
    agora = agora or _agora()
    faxina(agora)
    if not LIGADO or agora.hour < HORA_DA_BUSCA or pack_de_videos._disco_em_uso() >= pack_de_videos.DISCO_CHEIO:
        return False
    dos_campeoes = await _a_busca_do_dia(client, agora)
    da_epoca = await videos_da_epoca.do_dia(client, agora)
    return await comercial_da_foto.do_dia(agora) or da_epoca or dos_campeoes


# O deploy reinicia o motor_userbot no meio de uma tarefa do dia: em 26/12/2026, às 3h08, a busca dos campeões parou na metade e só
# voltaria no dia seguinte. A que começou e não acabou volta na olhada seguinte, até VEZES_NO_DIA vezes; a que cai com um erro, não.
VEZES_NO_DIA = 3


def vez_do_dia(estado, dia, qual=""):
    """
    O que anotar antes de uma tarefa do dia começar ({"dia", "vezes" e "acabada"}, com o final do nome dela, qual), ou None quando ela já
    acabou hoje ou um reinício já a cortou VEZES_NO_DIA vezes. Quem chama anota acabada=dia no fim; sem essa anotação no estado, acabou.
    """
    vezes = 0
    if estado.get("dia" + qual) == dia:
        vezes = estado.get("vezes" + qual) or 1
        if estado.get("acabada" + qual, dia) == dia or vezes >= VEZES_NO_DIA:
            return None
    return {"dia" + qual: dia, "vezes" + qual: vezes + 1, "acabada" + qual: ""}


async def _a_busca_do_dia(client, agora):
    """
    A busca dos campeões (procurar), se a de hoje ainda não rodou do jeito de agora. True quando rodou. A que ficou sem a cota grátis da
    IA espera a virada dela (volta_em) e roda mais uma vez, de onde parou: os posts sem resposta não contam como vistos.
    """
    import api_gemini    # aqui dentro: o Claude abre o pacote do olhar sem a chave da IA
    dia, estado = agora.strftime("%Y-%m-%d"), ler()
    if estado.get("dia") == dia and (estado.get("volta_em") or "") > agora.strftime(FORMATO):
        return False
    ja_esperou = estado.get("dia") == dia and bool(estado.get("volta_em"))
    do_jeito_de_agora = estado.get("conferencia") == CONFERENCIA
    estado.setdefault("acabada", (estado.get("feita_em") or "")[:10])       # o dado guardado antes de o fim da busca ser anotado
    comeco = vez_do_dia(estado if do_jeito_de_agora else {}, dia)
    if not comeco:
        return False
    # Com a conferência nova, os olhados de antes voltam.
    _guardar(**comeco, conferencia=CONFERENCIA, volta_em="", **({} if do_jeito_de_agora else {"vistos": [], "buscas": {}}))
    with api_gemini.de_fundo() as na_ia:
        try:
            await procurar(client, agora)
        except Exception as erro:
            registro_processos.registrar("espiao", PROCESSO_DA_BUSCA, "não terminou", type(erro).__name__, ok=False)
            logger.warning(f"⚠️ [Campeões] A busca não terminou: {type(erro).__name__}")
    volta = agora + timedelta(seconds=api_gemini.segundos_ate_virada_da_cota(), minutes=DEPOIS_DA_VIRADA)
    if na_ia.sem_resposta and not ja_esperou and volta.date() == agora.date():
        _guardar(volta_em=volta.strftime(FORMATO))
        registro_processos.registrar("espiao", PROCESSO_DA_BUSCA, SEM_COTA, f"{na_ia.sem_resposta} pedido(s) sem resposta")
        return True
    _guardar(acabada=dia)
    return True


async def loop(client):
    """A olhada de tempos em tempos, com a conta do motor_userbot."""
    await asyncio.sleep(COMECO)
    while True:
        try:
            await olhada(client)
        except Exception as erro:
            logger.warning(f"⚠️ [Campeões] A olhada não terminou: {type(erro).__name__}")
        await asyncio.sleep(OLHADA_A_CADA)


# --- O que aparece ---

def linha_do_painel():
    """O que a Fonte dos Vídeos diz dos campeões e das ofertas exclusivas; vazio enquanto não há o que dizer."""
    if not LIGADO:
        return ""
    import assistente_shopee_video as assistente    # os dois importam este módulo
    import videos_da_epoca
    livres, lojas, linhas = por_usar(), ofertas_exclusivas.lojas(), []
    das_lojas = sum(1 for video in livres if video.get("loja"))
    comerciais = sum(1 for video in livres if video.get("comercial") and not video.get("campeao"))
    if ler().get("feita_em"):
        vez = (f"Eles esperam o dia {apelacoes.quando_zeram()}, quando os pontos da sua conta zeram e os vídeos novos voltam a "
               "aparecer para mais gente." if apelacoes.falta_pouco_para_zerar() else "Eles vão na frente da fila.")
        da_foto = sum(1 for video in livres if video.get("campeao"))
        linhas.append(f"🏆 <b>Campeões:</b> {sum(map(_do_campeao, livres))} vídeo(s) novo(s) dos produtos que já venderam pelos "
                      "seus vídeos, achados nos grupos em que você está"
                      + (f" ou feitos com a foto do anúncio ({da_foto})" if da_foto else "") + f". {vez}")
    if lojas:
        convite = "1 loja convidou você" if len(lojas) == 1 else f"{len(lojas)} lojas convidaram você"
        maior = f"{lojas[0]['comissao']:.1f}".replace(".", ",")
        linhas.append(f"🤝 <b>Ofertas Exclusivas:</b> {convite}, com até {maior}% de comissão. Procuro vídeos dos produtos delas "
                      f"todo dia: {das_lojas} na fila.")
    dos_irmaos = [produto["valor"] for produto in irmaos_dos_campeoes.guardados()]
    if dos_irmaos:
        linhas.append(f"🧬 <b>Irmãos dos campeões:</b> procuro também vídeos de {len(dos_irmaos)} produtos do mesmo tipo dos que já "
                      f"venderam pelos seus vídeos, que pagam de {assistente._reais(min(dos_irmaos))} a "
                      f"{assistente._reais(max(dos_irmaos))} por venda: {sum(1 for video in livres if video.get('irmao'))} na fila.")
    pagam = [produto["valor"] for produto in lojas_pela_comissao.guardados()]
    if pagam:
        linhas.append(f"💸 <b>Lojas que mais pagam:</b> procuro também vídeos de {len(pagam)} produtos das lojas de maior comissão da "
                      f"Shopee, que pagam de {assistente._reais(min(pagam))} a {assistente._reais(max(pagam))} por venda: "
                      f"{sum(1 for video in livres if video.get('pela_comissao'))} na fila.")
    if comerciais:
        linhas.append(f"🎬 <b>Comerciais:</b> {comerciais} na fila, " + (
            "feito com a foto do anúncio de um produto que não tem vídeo nos grupos." if comerciais == 1 else
            "feitos com as fotos dos anúncios de produtos que não têm vídeo nos grupos."))
    linhas.append(videos_da_epoca.linha_do_painel(livres))
    return "".join(f"\n\n{linha}" for linha in linhas if linha)


def para_o_claude():
    """
    Os campeões e os produtos das ofertas exclusivas, o que foi procurado e o que ficou guardado, para o olho do Claude (o
    pacote só sai cifrado).
    """
    import videos_da_epoca    # ele importa este módulo
    estado = ler()
    if not estado.get("feita_em"):
        return ""
    livres, na_vez = por_usar(), {video["id"] for video in na_frente()}

    def linha(produto, sobre):
        dele = [video for video in livres if video["item"] == produto["id"]]
        return (f"- {produto['nome'][:70]} | {sobre} | buscas: "
                f"{', '.join((estado.get('buscas') or {}).get(produto['id']) or []) or 'nenhuma'} | por usar: {len(dele)}"
                + (" (um na frente da fila)" if any(video["id"] in na_vez for video in dele) else ""))

    linhas = [f"## Os campeões, a busca de {estado['feita_em']}: {_em_palavras(estado.get('contas') or {})}"]
    linhas += [linha(campeao, f"{campeao['unidades']} vendidas") for campeao in campeoes()]
    irmaos = irmaos_dos_campeoes.ler()
    if irmaos.get("produtos"):
        linhas.append(f"\n## Os irmãos dos campeões, lidos em {irmaos.get('lido_em')} (de {irmaos.get('campeoes') or 0} campeões); "
                      f"{_em_palavras(estado.get('contas_dos_irmaos') or {})}")
        linhas += [linha(produto, f"{produto['porcento']}%, R$ {produto['valor']:.2f} por venda, R$ {produto['preco']:.2f}, "
                                  f"{produto['vendas']} vendidos, irmão do {produto['do_campeao']}") for produto in irmaos["produtos"]]
    exclusivas = ofertas_exclusivas.ler()
    if exclusivas.get("lojas"):
        linhas.append(f"\n## As ofertas exclusivas: {len(ofertas_exclusivas.lojas())} loja(s), a tela lida em "
                      f"{exclusivas.get('lido_em') or 'nenhum dia'}; {_em_palavras(estado.get('contas_das_lojas') or {})}")
        linhas += [linha(produto, f"{produto['loja']}, {produto['porcento']}%, R$ {produto['valor']:.2f} por venda")
                   for produto in exclusivas.get("produtos") or []]
    que_mais_pagam = lojas_pela_comissao.ler()
    if que_mais_pagam.get("produtos"):
        linhas.append(f"\n## As lojas que mais pagam: {que_mais_pagam.get('lojas') or 0} olhada(s) em {que_mais_pagam.get('lido_em')}; "
                      f"{_em_palavras(estado.get('contas_da_comissao') or {})}")
        linhas += [linha(produto, f"{produto['porcento']}%, R$ {produto['valor']:.2f} por venda, {produto['vendas']} vendidos")
                   for produto in que_mais_pagam["produtos"]]
    return "\n".join(linhas + videos_da_epoca.para_o_claude(livres)) + "\n"
