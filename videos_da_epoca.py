"""
Vídeos dos produtos da próxima data do comércio (a mochila na Volta às Aulas, o ovo na Páscoa), para o Rafael postar.

A escolha do vídeo já prefere o produto da época (robo_shopee_video, P310 1), mas só entre os próximos da fila: sem nenhum vídeo da
data nela, a preferência não muda nada. Uma vez por dia, a conta do motor_userbot procura as palavras de cada data que está perto
(epocas), pela busca do Telegram, nos mesmos grupos em que procura os campeões, sem escrever nada neles. Os posts desta semana ficam de
fora, porque o Espião já os trouxe: o que falta são os mais velhos, também os da mesma época do ano passado.

O vídeo entra quando o link do post leva a um anúncio bom, que paga o mínimo por venda da escolha, e a IA diz, pelo nome, que o produto
é da data. Que o vídeo mostra o produto do link, a conferência de sempre vê antes de ele ir, como nos outros vídeos da fonte.

Os guardados ficam com os dos campeões (videos_dos_campeoes: a mesma pasta e a mesma chave, com a data em "epoca") e saem quando a
preferência dela acaba. No registro, só contagens.

Usado por: videos_dos_campeoes, na olhada do motor_userbot. Decisão do Claude pela P449 1 (25/12/2026): DECISOES.md, Shopee Vídeo.
"""
import asyncio
import itertools
import logging
from datetime import timedelta

import api_shopee
import epocas
import pack_de_videos
import precos_vistos
import registro_processos
import videos_dos_campeoes as campeoes

logger = logging.getLogger("Videos_da_Epoca")

PROCESSO = "campeões: busca dos vídeos da época"
PROCESSO_DO_VIDEO = "campeões: vídeo da época"
CHAVE_DAS_RESPOSTAS = "videos_da_epoca_combinam"
# Os vídeos ficam na fila da fonte por uns 8 dias.
DIAS_DA_FILA = 8
# Por data, num dia: os links abertos, para ver a que anúncio cada post leva, e os vídeos novos; e quantos ficam por usar.
LINKS_POR_DIA, POR_DIA, GUARDADOS = 40, 3, 6
# A marca dos posts já olhados, no lugar do número do produto nos dos campeões.
MARCA = {"id": "epoca"}


async def _posts(client, nome, liberados, agora):
    """
    Os posts com vídeo que a busca do Telegram acha para a data (nome), de antes desta semana e ainda não olhados: um de cada
    palavra por vez, o mais novo primeiro.
    """
    from telethon.tl.types import InputMessagesFilterVideo
    vistos, corte, de_cada = set(campeoes.ler().get("vistos") or []), agora - timedelta(days=DIAS_DA_FILA), []
    for busca in epocas.nas_legendas(nome):
        posts = []
        async for post in client.iter_messages(None, search=busca, filter=InputMessagesFilterVideo(), limit=campeoes.RESULTADOS,
                                               offset_date=corte):
            if (post.date < corte and campeoes._marca_do_post(post, MARCA["id"]) not in vistos and campeoes._vale(post, liberados)):
                posts.append(post)
        de_cada.append(sorted(posts, key=lambda post: post.date, reverse=True))
        await asyncio.sleep(campeoes.RESPIRO)
    intercalados = (post for vez in itertools.zip_longest(*de_cada) for post in vez if post is not None)
    return list({(post.chat_id, post.id): post for post in intercalados}.values())


def _valor(oferta):
    """Quanto o anúncio vale na escolha do vídeo (o valor por venda vezes o peso dos vendidos), ou 0 quando ele não serve."""
    import robo_shopee_video as robo    # ele importa o assistente, que importa o videos_dos_campeoes
    nota, vendas = robo.nota_e_vendas(oferta) if oferta else (0, 0)
    if not campeoes._anuncio_serve(oferta) or not robo.anuncio_bom(nota, vendas) or precos_vistos.preco_de_acessorio(oferta):
        return 0
    return robo.valor_por_venda(float(oferta["priceMin"]), api_shopee.porcento_no_video(oferta)) * robo.peso_dos_vendidos(vendas)


async def _bons(posts, fora):
    """[(valor, post, oferta)] de um post por produto com o anúncio bom, sem os produtos de fora, o que mais vale antes."""
    vez = asyncio.Semaphore(campeoes.LINKS_JUNTOS)

    async def um_por_vez(tarefa):
        async with vez:
            return await tarefa

    itens = await asyncio.gather(*(um_por_vez(campeoes._item_do_post(post)) for post in posts))
    de_cada = {}
    for post, item in zip(posts, itens):
        if item and item not in fora:
            de_cada.setdefault(item, post)
    ofertas = await asyncio.gather(*(um_por_vez(api_shopee.oferta_do_item(item)) for item in de_cada))
    bons = [(_valor(oferta), post, oferta) for post, oferta in zip(de_cada.values(), ofertas)]
    return sorted((bom for bom in bons if bom[0]), key=lambda bom: -bom[0])


async def _da_data(bons, data, nome, agora):
    """Os bons cujo produto combina com a data, pela IA, a mesma pergunta da escolha do vídeo; None sem a resposta dela."""
    import robo_shopee_video as robo
    if not bons:
        return []
    produtos = [{"item": str(oferta["itemId"]), "nome": oferta.get("productName") or ""} for _valor_dele, _post, oferta in bons]
    combinam = await asyncio.to_thread(robo.combinam_com_a_data, produtos, data, nome, CHAVE_DAS_RESPOSTAS, agora)
    return [bom for bom in bons if combinam.get(str(bom[2]["itemId"]))] if combinam else None


def da_vez(videos, agora=None):
    """Os vídeos da data que a escolha prefere agora (epocas.proxima_epoca), o que mais vale antes."""
    epoca = epocas.proxima_epoca(agora)
    return sorted((video for video in videos if epoca and video.get("epoca") == epoca[1]),
                  key=lambda video: -(video.get("comissao") or 0))


async def _de_uma_data(client, data, nome, liberados, agora):
    """A busca de uma data. Devolve as contagens dela."""
    import assistente_shopee_video as assistente    # ele importa o videos_dos_campeoes
    guardados = [video for video in campeoes.por_usar() if video.get("epoca") == nome]
    contas = {"posts": 0, "links": 0, "anúncio bom": 0, "da data": 0, "guardados": 0, "por usar": len(guardados)}
    lugares = min(POR_DIA, GUARDADOS - len(guardados))
    if lugares <= 0:
        return contas
    posts = await _posts(client, nome, liberados, agora)
    abertos = posts[:LINKS_POR_DIA]
    fora = {video["item"] for video in guardados} | set(assistente.produtos_ja_postados(agora))
    bons = await _bons(abertos, fora)
    servem = await _da_data(bons, data, nome, agora)
    contas.update({"posts": len(posts), "links": len(abertos), "anúncio bom": len(bons), "da data": len(servem or [])})
    # Sem a resposta da IA, os bons voltam amanhã.
    voltam = bons if servem is None else servem
    olhados = [post for post in abertos if not any(post is bom[1] for bom in voltam)]
    ate = (data - timedelta(days=epocas.PARA_ANTES_DA_EPOCA)).isoformat()
    for valor, post, oferta in servem or []:
        if contas["guardados"] >= lugares:
            break
        produto = {"id": str(oferta["itemId"]), "nome": oferta.get("productName") or "", "unidades": 0, "comissao": round(valor, 2),
                   "epoca": nome, "ate": ate}
        resultado = await campeoes._olhar(post, produto, oferta, None, agora)
        registro_processos.registrar("espiao", PROCESSO_DO_VIDEO, resultado, nome,
                                     ok=True if resultado == campeoes.GUARDADO else None)
        contas["guardados"] += resultado == campeoes.GUARDADO
        if resultado not in campeoes.DE_NOVO:
            olhados.append(post)
    campeoes._ja_vistos(olhados, MARCA)
    return dict(contas, **{"por usar": contas["por usar"] + contas["guardados"]})


async def do_dia(client, agora):
    """A busca de cada data que está perto, uma vez por dia. True quando rodou."""
    dia = agora.strftime("%Y-%m-%d")
    datas = epocas.epocas_da_busca(agora)
    if not datas or campeoes.ler().get("dia_da_epoca") == dia:
        return False
    # Anotado antes: a busca que cai no meio não recomeça a cada olhada.
    campeoes._guardar(dia_da_epoca=dia)
    liberados, de_cada = campeoes._liberados(), {}
    for data, nome in datas:
        try:
            de_cada[nome] = await _de_uma_data(client, data, nome, liberados, agora)
            registro_processos.registrar("espiao", PROCESSO, "feita", f"{nome}: {campeoes._em_palavras(de_cada[nome])}", ok=True)
        except Exception as erro:
            registro_processos.registrar("espiao", PROCESSO, "não terminou", f"{nome}: {type(erro).__name__}", ok=False)
            logger.warning(f"⚠️ [Época] A busca de {nome} não terminou: {type(erro).__name__}")
    campeoes._guardar(contas_da_epoca=de_cada)
    return True


def linha_do_painel(livres, agora=None):
    """O que a Fonte dos Vídeos diz dos vídeos da época entre os por usar (livres); vazio sem data perto."""
    datas = epocas.epocas_da_busca(agora)
    if not datas or not campeoes.ler().get("dia_da_epoca"):
        return ""
    linhas = []
    for data, nome in datas:
        comeca, acaba = data - timedelta(days=epocas.DIAS_DA_EPOCA), data - timedelta(days=epocas.PARA_ANTES_DA_EPOCA)
        linhas.append(f"{nome} ({data:%d/%m}), {sum(video.get('epoca') == nome for video in livres)} na fila, para postar de "
                      f"{comeca:%d/%m} a {acaba:%d/%m}")
    return (f"📅 <b>Datas que vêm aí:</b> procuro vídeos dos produtos delas todo dia: {'; '.join(linhas)}.")


def para_o_claude(livres):
    """As datas da busca e o que ficou guardado de cada uma, para o pacote cifrado do Claude."""
    contas = campeoes.ler().get("contas_da_epoca") or {}
    linhas = [f"\n## A época: {nome}: {campeoes._em_palavras(dela)}" for nome, dela in contas.items()]
    return linhas + [f"- {video['nome'][:70]} | {video['epoca']} | vale {video['comissao']:.2f} na escolha"
                     + (" | do pack" if pack_de_videos.eh_do_pack(video["id"]) else "") for video in livres if video.get("epoca")]
