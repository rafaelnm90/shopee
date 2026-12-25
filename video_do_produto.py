"""
O vídeo de um produto que o Rafael escolhe, pelo link: "às vezes podemos fazer um vídeo para poder postar um produto específico no
qual não temos vídeos prontos" (25/12/2026, 3h40).

Ele manda o link no painel (painel_video_do_produto) e, se quiser, uma foto ou o print do produto. A conta do motor_userbot procura
um vídeo pronto dele nos grupos de onde os robôs já tiram vídeos (videos_dos_campeoes.procurar_um) e, sem nenhum, o servidor faz o
comercial com a foto do anúncio (comercial_da_foto.fazer_o_pedido). Com a foto dele, vai direto ao comercial, que é o que ele quer
ver. O bot_mestre manda o que ficou pronto pelo caminho do Enviar 1 Agora 📤, ou diz por que não deu.

No banco (chave video_do_produto), só os pedidos que ainda esperam. No registro, só rótulos e números.

O Claude também põe um produto na fila (painel_video_do_produto.py pedir, pelo avisar.yml), com o porquê que os passos mostram: o
que a análise das vendas aponta e o teste do caminho inteiro.

Usado por: motor_userbot (loop) e painel_video_do_produto. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
"""
import asyncio
import logging
import os
import random
import time
from datetime import datetime, timedelta

import comercial_da_foto
import db
import registro_processos
import videos_dos_campeoes
from fuso import fuso_horario

logger = logging.getLogger("Video_do_Produto")

CHAVE = "video_do_produto"
PASTA = os.path.expanduser("~/shopee_video/pedidos_de_video")      # as fotos que ele manda com o link
PROCESSO = "vídeo do produto pedido"
FORMATO = "%Y-%m-%d %H:%M:%S"
NA_FILA, FAZENDO, PRONTO, NAO_DEU, AVISADO = "na fila", "fazendo", "pronto", "não deu", "avisado"
# O que o painel guarda do produto (assistente_shopee_video.produtos_do_link).
DO_PRODUTO = ("item", "nome", "link", "imagem", "valor", "vendas", "nota")
OLHADA_A_CADA = 10                          # s
LIMITE_DA_BUSCA = 5 * 60                    # s: a IA olha poucos vídeos, e, passou disso, vai o comercial
VEZES = 2                                   # quantas vezes o pedido cortado por um reinício do robô recomeça
VALIDADE = timedelta(days=2)                # o que sobrou de um pedido (o botão de mandar outra foto) sai depois disto
MINUTOS_DA_BUSCA, MINUTOS_DA_EDICAO = 3, 4
NOS_GRUPOS, COM_A_FOTO_DELE, COM_A_DO_ANUNCIO = "achado nos grupos", "comercial com a foto dele", "comercial com a foto do anúncio"
DEMOROU, REINICIOU = "a busca demorou", "o robô reiniciou no meio"


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def pedidos(*estados):
    """Os pedidos nesses estados (todos, sem nenhum), o mais velho primeiro."""
    return [pedido for pedido in (db.ler_config(CHAVE, {}) or {}).get("pedidos") or [] if not estados or pedido["estado"] in estados]


def pedir(produto, foto="", agora=None, do_claude=""):
    """
    Põe na fila o vídeo de um produto (DO_PRODUTO), com a foto que o Rafael mandou (o arquivo) ou sem ela, e devolve o pedido. O do
    mesmo produto que já esperava dá lugar a este. do_claude: o porquê do produto que o Claude escolheu; "" no pedido do Rafael.
    """
    pedido = {**{campo: produto.get(campo) for campo in DO_PRODUTO}, "id": f"{int(time.time())}_{random.randint(1000, 9999)}",
              "foto": foto, "em": _agora(agora).strftime(FORMATO), "estado": NA_FILA, "vezes": 0, "video": "", "porque": "",
              "do_claude": do_claude}

    def por(dados):
        velhos = [outro for outro in dados.get("pedidos") or [] if outro["item"] == pedido["item"] and outro["estado"] != FAZENDO]
        dados["pedidos"] = [outro for outro in dados.get("pedidos") or [] if outro not in velhos] + [pedido]
        return velhos

    for velho in db.atualizar_config(CHAVE, por, {}) or []:
        _apagar_a_foto(velho)
    return pedido


def mudar(ident, **campos):
    """Muda o pedido e o devolve; None quando ele já saiu."""
    def alterar(dados):
        achado = next((pedido for pedido in dados.get("pedidos") or [] if pedido["id"] == ident), None)
        if achado:
            achado.update(campos)
        return dict(achado) if achado else None
    return db.atualizar_config(CHAVE, alterar, {})


def com_outra_foto(ident, foto, agora=None):
    """O pedido que não deu volta à fila com a foto (o arquivo) que o Rafael mandou agora; None quando ele já saiu."""
    antes = next((pedido for pedido in pedidos() if pedido["id"] == ident), None)
    if antes:
        _apagar_a_foto(antes)
    return mudar(ident, foto=foto, estado=NA_FILA, vezes=0, porque="", em=_agora(agora).strftime(FORMATO))


def tirar(ident):
    """O pedido atendido sai da lista, com a foto que veio com ele."""
    def fora(dados):
        saiu = [pedido for pedido in dados.get("pedidos") or [] if pedido["id"] == ident]
        dados["pedidos"] = [pedido for pedido in dados.get("pedidos") or [] if pedido["id"] != ident]
        return saiu
    for pedido in db.atualizar_config(CHAVE, fora, {}) or []:
        _apagar_a_foto(pedido)


def _apagar_a_foto(pedido):
    try:
        os.remove(pedido.get("foto") or "")
    except OSError:
        pass


def minutos_estimados(com_foto=False, na_frente=0):
    """(com um vídeo pronto nos grupos ou None, com o comercial): em quantos minutos o vídeo pedido agora chega, com os da frente."""
    comercial = comercial_da_foto.minutos_do_ultimo() + MINUTOS_DA_EDICAO
    esperam = na_frente * (MINUTOS_DA_BUSCA + comercial)
    return (None if com_foto else esperam + MINUTOS_DA_BUSCA + MINUTOS_DA_EDICAO,
            esperam + comercial + (0 if com_foto else MINUTOS_DA_BUSCA))


# --- O trabalho, na conta do motor_userbot ---

async def _achar_nos_grupos(client, pedido, agora):
    """O vídeo pronto do produto nos grupos, já guardado; None sem nenhum, e o registro diz o porquê (videos_dos_campeoes)."""
    import api_gemini
    try:
        # Com a IA no modo do vídeo pedido na hora: o modelo lento vai para o fim da fila (P447 1).
        with api_gemini.com_pressa(LIMITE_DA_BUSCA):
            return await asyncio.wait_for(videos_dos_campeoes.procurar_um(client, pedido, agora), LIMITE_DA_BUSCA)
    except Exception as erro:
        porque = DEMOROU if isinstance(erro, asyncio.TimeoutError) else type(erro).__name__
        registro_processos.registrar("espiao", PROCESSO, "a busca não terminou", porque, ok=False)
        logger.warning(f"⚠️ [Vídeo do produto] A busca não terminou: {porque}")
        return None


async def atender(client, agora=None):
    """O 1º pedido da fila, até o vídeo ficar guardado ou o porquê anotado. True quando havia um."""
    fila = pedidos(NA_FILA)
    if not fila:
        return False
    pedido, agora, comeco = fila[0], _agora(agora), time.monotonic()
    mudar(pedido["id"], estado=FAZENDO, vezes=(pedido.get("vezes") or 0) + 1)
    video, porque, jeito = None, "", COM_A_FOTO_DELE if pedido.get("foto") else COM_A_DO_ANUNCIO
    try:
        if not pedido.get("foto"):
            video = await _achar_nos_grupos(client, pedido, agora)
            jeito = NOS_GRUPOS if video and not video.get("comercial") else jeito
        if not video:
            video, porque = await comercial_da_foto.fazer_o_pedido(pedido, agora)
    except Exception as erro:
        porque = f"erro ({type(erro).__name__})"
        logger.warning(f"⚠️ [Vídeo do produto] O pedido não terminou: {porque}")
    mudar(pedido["id"], estado=PRONTO if video else NAO_DEU, video=video["id"] if video else "", porque="" if video else porque,
          jeito=jeito)
    registro_processos.registrar("espiao", PROCESSO, jeito if video else NAO_DEU,
                                 f"{'' if video else porque + '; '}em {(time.monotonic() - comeco) / 60:.0f} min",
                                 ok=True if video else None)
    return True


def retomar(agora=None):
    """
    Quando o robô liga: o pedido cortado no meio volta à fila, até VEZES vezes; o que não deu e ninguém refez sai depois da VALIDADE.
    """
    corte = (_agora(agora) - VALIDADE).strftime(FORMATO)
    for pedido in pedidos():
        if pedido["estado"] == FAZENDO:
            mudar(pedido["id"], **({"estado": NA_FILA} if (pedido.get("vezes") or 0) < VEZES
                                   else {"estado": NAO_DEU, "porque": REINICIOU}))
        elif pedido["estado"] == AVISADO and pedido["em"] < corte:
            tirar(pedido["id"])


async def loop(client):
    """Os pedidos, um de cada vez, com a conta do motor_userbot."""
    retomar()
    while True:
        try:
            if await atender(client):
                continue
        except Exception as erro:
            logger.warning(f"⚠️ [Vídeo do produto] A fila não foi olhada: {type(erro).__name__}")
        await asyncio.sleep(OLHADA_A_CADA)
