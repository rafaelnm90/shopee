"""
Vídeos dos produtos da próxima data do comércio (a mochila na Volta às Aulas, o ovo na Páscoa) e do clima da estação (o ventilador no
verão, o cobertor no outono), para o Rafael postar.

A escolha do vídeo já prefere o produto da época (robo_shopee_video, P310 1), mas só entre os próximos da fila: sem nenhum vídeo da
data nela, a preferência não muda nada. Uma vez por dia, a conta do motor_userbot procura as palavras de cada data que está perto
(epocas) e as da estação de agora, pela busca do Telegram, nos mesmos grupos em que procura os campeões, sem escrever nada neles. Os
posts desta semana ficam de fora, porque o Espião já os trouxe: o que falta são os mais velhos, também os da mesma época do ano passado.

O vídeo entra quando o link do post leva a um anúncio bom, que paga o mínimo por venda da escolha, e a IA diz, pelo nome, que o produto
é da data. Que o vídeo mostra o produto do link, a conferência de sempre vê antes de ele ir, como nos outros vídeos da fonte.

Os guardados ficam com os dos campeões (videos_dos_campeoes: a mesma pasta e a mesma chave, com a data em "epoca") e saem quando a
preferência dela acaba. No registro, só contagens.

Nos grupos, quase não aparece vídeo desses produtos: por isso, uma madrugada sim e outra não, o comercial feito com a foto do anúncio
(comercial_da_foto) também é de um produto da data ou da estação, uma de cada vez (para_o_comercial).

Usado por: videos_dos_campeoes, na olhada do motor_userbot, e comercial_da_foto. Decisões do Claude pela P449 1 (25 e 27/12/2026) e
pedido do Rafael (o clima, 30/12/2026): DECISOES.md, Shopee Vídeo.
"""
import asyncio
import collections
import itertools
import logging
import re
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
# O comercial com a foto do anúncio: a data a menos dias do que isso não dá mais tempo de vender; acima desse preço, 6 de cada 10 pedidos
# dos vídeos caem (P473 1). De cada palavra, quantas ofertas a API dá e quantos nomes a IA lê; e quantas fotos são olhadas, por palavra e
# ao todo, numa noite: em 27/12/2026, só duas das oito primeiras tinham o fundo liso, e as outras caem no recorte sem gastar a IA.
DIAS_PARA_VENDER, PRECO_DO_COMERCIAL = 10, 200
OFERTAS_DA_PALAVRA, NOMES_DA_PALAVRA, FOTOS_DA_PALAVRA, FOTOS_DA_NOITE = 50, 20, 10, 40
# O personagem no nome do anúncio: a IA recusaria a foto, e cada foto olhada gasta um pedido dela.
COM_PERSONAGEM = re.compile(
    r"disney|marvel|minnie|mickey|homem[ -]aranha|spider|spidey|stitch|frozen|barbie|hot ?wheels|patrulha canina|paw patrol|\bskye\b|gabby|"
    r"vingadores|avengers|princesas?\b|sonic|pok[eé]mon|minecraft|roblox|harry potter|hello kitty|carros\b|batman|\bhulk\b", re.I)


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
    """Quanto o anúncio vale na escolha do vídeo (robo_shopee_video.valor_na_escolha), ou 0 quando ele não serve."""
    import robo_shopee_video as robo    # ele importa o assistente, que importa o videos_dos_campeoes
    nota, vendas = robo.nota_e_vendas(oferta) if oferta else (0, 0)
    if not campeoes._anuncio_serve(oferta) or not robo.anuncio_bom(nota, vendas) or precos_vistos.preco_de_acessorio(oferta):
        return 0
    preco = float(oferta["priceMin"])
    return robo.valor_na_escolha(robo.valor_por_venda(preco, api_shopee.porcento_no_video(oferta)), preco, vendas)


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
    """
    Os bons cujo produto combina com a data, ou que o clima da estação faz vender mais, pela IA, a mesma pergunta da escolha do vídeo;
    None sem a resposta dela.
    """
    import robo_shopee_video as robo
    if not bons:
        return []
    produtos = [{"item": str(oferta["itemId"]), "nome": oferta.get("productName") or ""} for _valor_dele, _post, oferta in bons]
    if nome in epocas.NO_CLIMA:
        clima = await asyncio.to_thread(robo.clima_dos_produtos, produtos, agora)
        combinam = {item: lido == robo.A_FAVOR for item, lido in clima.items()}
    else:
        combinam = await asyncio.to_thread(robo.combinam_com_a_data, produtos, data, nome, CHAVE_DAS_RESPOSTAS, agora)
    return [bom for bom in bons if combinam.get(str(bom[2]["itemId"]))] if combinam else None


def da_vez(videos, agora=None):
    """Os vídeos da data que a escolha prefere agora (epocas.proxima_epoca), o que mais vale antes."""
    epoca = epocas.proxima_epoca(agora)
    return sorted((video for video in videos if epoca and video.get("epoca") == epoca[1]),
                  key=lambda video: -(video.get("comissao") or 0))


def do_clima(videos, agora=None):
    """Os vídeos da estação de agora (epocas.estacao), o que mais vale antes."""
    nome = epocas.estacao(agora)[1]
    return sorted((video for video in videos if video.get("epoca") == nome), key=lambda video: -(video.get("comissao") or 0))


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
    ate = epocas.ate_quando(data, nome).isoformat()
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
    """A busca de cada data que está perto e, por fim, a da estação de agora, uma vez por dia. True quando rodou."""
    dia = agora.strftime("%Y-%m-%d")
    datas = epocas.epocas_da_busca(agora) + [epocas.estacao(agora)]
    comeco = campeoes.vez_do_dia(campeoes.ler(), dia, "_da_epoca")
    if not comeco:
        return False
    campeoes._guardar(**comeco)
    liberados, de_cada = campeoes._liberados(), {}
    for data, nome in datas:
        try:
            de_cada[nome] = await _de_uma_data(client, data, nome, liberados, agora)
            registro_processos.registrar("espiao", PROCESSO, "feita", f"{nome}: {campeoes._em_palavras(de_cada[nome])}", ok=True)
        except Exception as erro:
            registro_processos.registrar("espiao", PROCESSO, "não terminou", f"{nome}: {type(erro).__name__}", ok=False)
            logger.warning(f"⚠️ [Época] A busca de {nome} não terminou: {type(erro).__name__}")
    campeoes._guardar(contas_da_epoca=de_cada, acabada_da_epoca=dia)
    return True


# --- O comercial com a foto do anúncio (comercial_da_foto) ---

def datas_do_comercial(agora=None):
    """
    [(data, nome)] do que ainda dá tempo de vender (DIAS_PARA_VENDER): a data mais perto, das que já têm a busca dos vídeos, e a estação
    de agora.
    """
    hoje = (agora or campeoes._agora()).date()
    com_tempo = [epoca for epoca in epocas.epocas_da_busca(agora) if (epoca[0] - hoje).days >= DIAS_PARA_VENDER][:1]
    fim, nome = epocas.estacao(agora)
    return com_tempo + ([(fim, nome)] if (fim - hoje).days >= DIAS_PARA_VENDER else [])


def _serve_para_o_comercial(oferta):
    """O preço cabe, tem a foto e não é de um personagem?"""
    try:
        cabe = float(oferta.get("priceMin") or 0) <= PRECO_DO_COMERCIAL
    except (TypeError, ValueError):
        return False
    return cabe and bool(oferta.get("imageUrl")) and not COM_PERSONAGEM.search(oferta.get("productName") or "")


async def para_o_comercial(epoca, fora, ja_foram=(), agora=None):
    """
    Os produtos da data ou da estação (epoca, de datas_do_comercial) que podem ganhar um comercial, sem os itens de fora, na forma dos candidatos do
    comercial_da_foto e com a palavra que os achou em "busca": os anúncios bons das palavras da data, os que mais valem na escolha do
    vídeo antes, e só os que a IA diz, pelo nome, que são dela (a busca por caderno traz também o livro de receitas; sem a resposta, vão
    todos). Vem antes a palavra que mais vale, e cada comercial que ela já ganhou (ja_foram) divide o valor dela: sem isso, a mochila
    ganharia todos, e, num rodízio, o caderno, que paga um terço, teria a mesma vez.
    """
    import robo_shopee_video as robo
    data, nome = epoca
    ate = epocas.ate_quando(data, nome).isoformat()
    fora, sobram, de_cada, vezes = set(fora), FOTOS_DA_NOITE, {}, collections.Counter(ja_foram)
    for palavra in epocas.na_shopee(nome):
        bons = [(_valor(oferta), None, oferta) for oferta in await api_shopee.buscar_ofertas_shopee(palavra, limite=OFERTAS_DA_PALAVRA)
                if str(oferta.get("itemId")) not in fora and _serve_para_o_comercial(oferta)]
        if any(valor for valor, _post, _oferta in bons):
            de_cada[palavra] = sorted((bom for bom in bons if bom[0]), key=lambda bom: -bom[0])[:NOMES_DA_PALAVRA]
    for palavra in sorted(de_cada, key=lambda palavra: -de_cada[palavra][0][0] / (1 + vezes[palavra])):
        bons = [bom for bom in de_cada[palavra] if str(bom[2]["itemId"]) not in fora]
        da_data = await _da_data(bons, data, nome, agora or campeoes._agora())
        for valor, _post, oferta in (bons if da_data is None else da_data)[:min(FOTOS_DA_PALAVRA, sobram)]:
            nota, vendas = robo.nota_e_vendas(oferta)
            fora.add(str(oferta["itemId"]))
            sobram -= 1
            yield {"item": str(oferta["itemId"]), "nome": oferta.get("productName") or "", "link": oferta["productLink"],
                   "imagem": oferta["imageUrl"], "nota": nota, "vendas": vendas, "comissao": round(valor, 2),
                   "valor": robo.valor_por_venda(float(oferta["priceMin"]), api_shopee.porcento_no_video(oferta)),
                   "epoca": nome, "ate": ate, "busca": palavra}
        if not sobram:
            return


def linha_do_painel(livres, agora=None):
    """O que a Fonte dos Vídeos diz dos vídeos da época e do clima entre os por usar (livres); vazio antes da 1ª busca."""
    if not campeoes.ler().get("dia_da_epoca"):
        return ""
    datas, linhas = epocas.epocas_da_busca(agora), []
    for data, nome in datas:
        comeca, acaba = data - timedelta(days=epocas.DIAS_DA_EPOCA), data - timedelta(days=epocas.PARA_ANTES_DA_EPOCA)
        linhas.append(f"{nome} ({data:%d/%m}), {sum(video.get('epoca') == nome for video in livres)} na fila, para postar de "
                      f"{comeca:%d/%m} a {acaba:%d/%m}")
    do_comercial, clima = " ou ".join(nome for _data, nome in datas_do_comercial(agora)), epocas.estacao(agora)[1]
    return ((f"📅 <b>Datas que vêm aí:</b> procuro vídeos dos produtos delas todo dia: {'; '.join(linhas)}.\n" if linhas else "")
            + f"🌤️ <b>O clima de agora ({clima.lower()}):</b> procuro também o que ele faz vender mais, "
              f"{sum(video.get('epoca') == clima for video in livres)} na fila."
            + (f" Uma madrugada sim e outra não, faço também um vídeo com a foto do anúncio ({do_comercial})." if do_comercial else ""))


def para_o_claude(livres):
    """As datas da busca e o que ficou guardado de cada uma, para o pacote cifrado do Claude."""
    contas = campeoes.ler().get("contas_da_epoca") or {}
    linhas = [f"\n## A época: {nome}: {campeoes._em_palavras(dela)}" for nome, dela in contas.items()]
    return linhas + [f"- {video['nome'][:70]} | {video['epoca']} | vale {video['comissao']:.2f} na escolha"
                     + (" | do pack" if pack_de_videos.eh_do_pack(video["id"]) else "") for video in livres if video.get("epoca")]
