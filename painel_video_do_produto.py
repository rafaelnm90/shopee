"""
Vídeo de um Produto 🎬 (Shopee Vídeo 🎬 → Modo Assistente 📲): o Rafael manda o link de um produto, e o vídeo dele chega no privado.

O pedido vai à fila do video_do_produto, que o motor_userbot atende (um vídeo pronto nos grupos ou, sem nenhum, o comercial com a
foto do anúncio). Junto com o link, ele pode mandar uma foto ou o print do produto, e o comercial sai com ela. A tarefa daqui manda
o que ficou pronto, pelo caminho do Enviar 1 Agora 📤, ou diz por que não deu, com o botão de mandar outra foto.

O Claude também pede um, com o porquê da escolha (avisar.yml, acao=video-do-produto: painel_video_do_produto.py pedir, com o link ou
o começo do nome cifrado por rotinas.py cifrar): o que não der sai da fila sem mensagem, porque o Rafael não pediu.

Usado por: bot_mestre (router incluído depois do painel_shopee_video) e avisar.yml. Pedido do Rafael (25/12/2026): DECISOES.md,
Shopee Vídeo.
"""
import asyncio
import html
import json
import logging
import os
import sys
import time

from aiogram import F, Router, types
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import api_shopee
import assistente_shopee_video as assistente
import links_shopee
import ofertas_exclusivas
import painel_shopee_video as painel
import video_do_produto
import videos_dos_campeoes
from painel_shopee_video import BOTAO_VIDEO_DE_UM_PRODUTO, ShopeeVideoFluxo
from teclados import teclado_cancelar

logger = logging.getLogger("Video_do_Produto")

router = Router()
bot_instance = None

CALLBACK_DA_FOTO = "video_do_produto:foto:"
SEGUNDOS_DA_TAREFA = 20
# O anúncio fraco vende menos: o aviso sai com o pedido, que é feito do mesmo jeito.
NOTA_BOA, VENDIDOS_BONS, VALOR_BOM = 4.5, 100, 2.0

COMO_PEDIR = (
    "🎬 <b>Vídeo de um Produto</b>\n\n"
    "Mande o <b>link do produto</b> (na Shopee: Compartilhar → Copiar link).\n\n"
    "1️⃣ Eu procuro um vídeo pronto dele nos grupos.\n"
    "2️⃣ Sem nenhum, faço um comercial com a foto do anúncio.\n\n"
    "📷 Se preferir outra foto, mande a foto ou o print do produto com o link na legenda, e eu faço o comercial com ela. "
    "Serve a que mostra só o produto, inteiro e de frente, sem nada escrito por cima.\n\n"
    "O vídeo chega aqui no privado, pronto para postar, como no Enviar 1 Agora 📤.")
COMO_E_A_FOTO = (
    "📷 Mande a <b>foto ou o print</b> do produto.\n\n"
    "Serve a que mostra só o produto, inteiro e de frente, sem nada escrito por cima. O print da página do anúncio também serve: eu "
    "tiro a tela do celular em volta.")
SEM_O_LINK = "🔗 Falta o link do produto. Na Shopee, abra o produto, toque em Compartilhar e em Copiar link, e cole aqui."
LINK_DE_VIDEO = "🔗 Este link é de um vídeo, e não de um produto. Abra o produto, toque em Compartilhar e em Copiar link, e cole aqui."
SEM_OS_DADOS = ("⚠️ A Shopee não me deu os dados deste produto (o anúncio pode ter saído do ar ou não dar comissão). Confira o link e "
                "mande de novo.")


def configurar_dependencias(bot, scheduler):
    global bot_instance
    bot_instance = bot
    scheduler.add_job(tarefa, "interval", seconds=SEGUNDOS_DA_TAREFA, id="video_do_produto", replace_existing=True, max_instances=1,
                      coalesce=True)


# --- O pedido ---

@router.message(F.text == BOTAO_VIDEO_DE_UM_PRODUTO, StateFilter("*"))
async def pedir_o_link(message: types.Message, state: FSMContext):
    if not painel._admin(message): return
    await state.update_data(foto_do_pedido="", pedido_da_foto="")
    await message.answer(COMO_PEDIR, parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(ShopeeVideoFluxo.aguardando_produto_do_video)


def link_da_mensagem(message):
    """O link da Shopee no texto, na legenda ou num texto com link da mensagem; "" sem nenhum."""
    texto = message.text or message.caption or ""
    link = links_shopee.primeiro_link(texto, links_shopee.PADRAO_LINK_SHOPEE)
    if link:
        return link
    enderecos = [parte.url or "" for parte in (message.entities or message.caption_entities or []) if parte.type == "text_link"]
    return next((achado for achado in (links_shopee.primeiro_link(endereco, links_shopee.PADRAO_LINK_SHOPEE)
                                       for endereco in enderecos) if achado), "")


async def _baixar_a_foto(message):
    """A foto (ou a imagem mandada como arquivo) da mensagem, guardada no servidor; "" quando ela não tem uma."""
    documento = message.document if (getattr(message.document, "mime_type", None) or "").startswith("image/") else None
    imagem = message.photo[-1] if message.photo else documento
    if not imagem:
        return ""
    os.makedirs(video_do_produto.PASTA, exist_ok=True)
    caminho = os.path.join(video_do_produto.PASTA, f"{int(time.time())}_{message.message_id}.jpg")
    await bot_instance.download(imagem, destination=caminho)
    return caminho


async def _o_produto(link):
    """(o produto do link, com o endereço limpo dele e quanto paga por venda, ou None; o aviso quando não deu)."""
    destino = await api_shopee.link_para_converter(link)
    if api_shopee.eh_video(destino):
        return None, LINK_DE_VIDEO
    limpo = api_shopee.produto_do_link(destino)
    produtos, _link = await assistente.produtos_do_link(limpo or link)
    if not produtos:
        return None, SEM_OS_DADOS
    produto = produtos[0]
    valor = painel.robo.valor_por_venda(assistente._numero(produto.get("preco")), assistente._numero(produto.get("comissao")))
    return dict(produto, link=limpo or link, valor=valor), ""


def _aviso_do_anuncio(produto):
    """O que pesa contra o anúncio, para o Rafael mandar outro do mesmo produto se quiser; "" no bom."""
    fraco = [f"nota {produto['nota']:.1f}".replace(".", ",")] if (produto.get("nota") or 0) < NOTA_BOA else []
    fraco += [f"{int(produto.get('vendas') or 0)} vendidos"] if (produto.get("vendas") or 0) < VENDIDOS_BONS else []
    fraco += [f"só {assistente._reais(produto['valor'])} por venda"] if produto["valor"] < VALOR_BOM else []
    return (f"\n\n⚠️ O anúncio é fraco ({', '.join(fraco)}). Se achar outro do mesmo produto, mande o link dele, que ele fica no lugar "
            "deste.") if fraco else ""


@router.message(ShopeeVideoFluxo.aguardando_produto_do_video)
async def receber_o_produto(message: types.Message, state: FSMContext):
    if not painel._admin(message): return
    dados, link = await state.get_data(), link_da_mensagem(message)
    foto = await _baixar_a_foto(message) or dados.get("foto_do_pedido") or ""
    if not link:
        await state.update_data(foto_do_pedido=foto)
        await message.answer(("📷 Guardei a foto. " if foto else "") + SEM_O_LINK, reply_markup=teclado_cancelar)
        return
    produto, aviso = await _o_produto(link)
    if not produto:
        await state.update_data(foto_do_pedido=foto)
        await message.answer(aviso, reply_markup=teclado_cancelar)
        return
    na_frente = len(video_do_produto.pedidos(video_do_produto.NA_FILA, video_do_produto.FAZENDO))
    video_do_produto.pedir(produto, foto)
    logger.info("🎬 Shopee Vídeo: vídeo de um produto pedido pelo link.")
    achando, com_o_comercial = video_do_produto.minutos_estimados(bool(foto), na_frente)
    vendas = f"{int(produto.get('vendas') or 0):,} vendidos".replace(",", ".")
    nota = f"nota {produto.get('nota') or 0:.1f}".replace(".", ",")
    prazo = (f"Faço o comercial com a foto que você mandou, e ele chega em uns {com_o_comercial} min." if foto else
             f"Primeiro procuro um vídeo pronto dele nos grupos: achando, ele chega em uns {achando} min. Sem nenhum, faço um "
             f"comercial com a foto do anúncio, e leva uns {com_o_comercial} min.")
    await message.answer(f"🎬 <b>Pedido anotado:</b> {html.escape(produto['nome'])}\n"
                         f"💰 Uns {assistente._reais(produto['valor'])} por venda, {vendas}, {nota}.{_aviso_do_anuncio(produto)}\n\n"
                         f"{prazo}", parse_mode="HTML")
    await painel.mostrar_assistente(message, state)


# --- A outra foto do pedido que não deu ---

@router.callback_query(F.data.startswith(CALLBACK_DA_FOTO))
async def pedir_outra_foto(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != painel.ADMIN_ID:
        await callback.answer()
        return
    await callback.answer()
    await state.update_data(pedido_da_foto=callback.data[len(CALLBACK_DA_FOTO):])
    await callback.message.answer(COMO_E_A_FOTO, parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(ShopeeVideoFluxo.aguardando_foto_do_video)


@router.message(ShopeeVideoFluxo.aguardando_foto_do_video)
async def receber_a_foto(message: types.Message, state: FSMContext):
    if not painel._admin(message): return
    foto = await _baixar_a_foto(message)
    if not foto:
        await message.answer("📷 Preciso da foto ou do print do produto.", reply_markup=teclado_cancelar)
        return
    pedido = video_do_produto.com_outra_foto((await state.get_data()).get("pedido_da_foto"), foto)
    if not pedido:
        await state.update_data(foto_do_pedido=foto)
        await message.answer("📷 Guardei a foto, mas esse pedido já saiu da lista. " + SEM_O_LINK, reply_markup=teclado_cancelar)
        await state.set_state(ShopeeVideoFluxo.aguardando_produto_do_video)
        return
    _achando, com_o_comercial = video_do_produto.minutos_estimados(
        True, len(video_do_produto.pedidos(video_do_produto.NA_FILA, video_do_produto.FAZENDO)) - 1)
    await message.answer(f"🎬 Faço o comercial com esta foto, e ele chega em uns {com_o_comercial} min.")
    await painel.mostrar_assistente(message, state)


# --- O que ficou pronto ---

async def tarefa():
    """O pedido que ficou pronto vai ao Rafael, e o que não deu ganha a explicação. Um vídeo por vez, com o assistente."""
    for pedido in video_do_produto.pedidos(video_do_produto.PRONTO, video_do_produto.NAO_DEU):
        if pedido["estado"] == video_do_produto.NAO_DEU:
            await _dizer_que_nao_deu(pedido)
        elif painel._envio.locked():
            return                              # outro vídeo está sendo preparado: este vai na volta seguinte
        else:
            await _mandar(pedido)


async def _mandar(pedido):
    guardado = next((video for video in videos_dos_campeoes.guardados() if video["id"] == pedido["video"]), None)
    resultado = "o arquivo do vídeo não está mais no servidor"
    if guardado:
        async with painel._envio:
            try:
                resultado = await assistente.enviar_este(bot_instance, painel.ADMIN_ID, guardado, pedido,
                                                         fonte=painel.ler_config()["fonte"])
            except Exception as erro:
                logger.error(f"❌ [Vídeo do produto] Erro ao preparar: {type(erro).__name__}: {erro}")
                resultado = f"deu erro ao preparar ({type(erro).__name__})"
    video_do_produto.tirar(pedido["id"])
    if resultado != assistente.MANDADO_NO_PRIVADO and not pedido.get("do_claude"):
        await bot_instance.send_message(painel.ADMIN_ID, f"⚠️ O vídeo de <b>{html.escape(pedido['nome'])}</b> ficou pronto, mas não "
                                        f"foi: {html.escape(resultado)}. Peça de novo em Vídeo de um Produto 🎬.", parse_mode="HTML")


async def _dizer_que_nao_deu(pedido):
    if pedido.get("do_claude"):
        video_do_produto.tirar(pedido["id"])    # o porquê já está no registro
        return
    procurei = "" if pedido.get("foto") else "Não achei um vídeo dele nos grupos, e o comercial não saiu com a foto do anúncio. "
    botao = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Mandar outra foto 📷",
                                                                        callback_data=CALLBACK_DA_FOTO + pedido["id"])]])
    await bot_instance.send_message(
        painel.ADMIN_ID, f"😕 Não deu para fazer o vídeo de <b>{html.escape(pedido['nome'])}</b>.\n\n{procurei}"
        f"O porquê: {html.escape(pedido.get('porque') or 'sem resposta')}.\n\nCom uma foto só do produto, inteiro e de frente, sem nada "
        "escrito por cima, eu tento de novo.", parse_mode="HTML", reply_markup=botao)
    video_do_produto.mudar(pedido["id"], estado=video_do_produto.AVISADO)


# --- O produto que o Claude escolhe (avisar.yml) ---

async def _link_do_nome(nome):
    """
    O link do produto das Ofertas Exclusivas ou dos que mais venderam pelos vídeos cujo nome começa assim: são os que o olhar do Claude
    mostra, sem o link. "" sem nenhum.
    """
    comeco = " ".join(nome.split()).casefold()
    if not comeco:
        return ""
    conhecidos = (ofertas_exclusivas.ler().get("produtos") or []) + videos_dos_campeoes.campeoes()
    achado = next((produto for produto in conhecidos if " ".join(produto["nome"].split()).casefold().startswith(comeco)), None)
    return (achado.get("link") or await api_shopee.link_do_item(achado["id"]) or "") if achado else ""


async def o_que_o_claude_pediu(dados):
    """O produto do link ("link") ou o do começo do nome ("nome") e o aviso, como _o_produto. O video_para_postar também usa."""
    link = dados.get("link") or await _link_do_nome(dados["nome"])
    return await _o_produto(link) if link else (None, SEM_O_LINK)


def main(argumentos):
    if len(argumentos) != 2 or argumentos[0] != "pedir":
        print("uso: painel_video_do_produto.py pedir TEXTO_CIFRADO (rotinas.py cifrar, o JSON com link ou nome e porque)")
        return 2
    from cryptography.fernet import Fernet, InvalidToken

    import registro_privado
    try:
        dados = json.loads(Fernet(registro_privado.chave()).decrypt(argumentos[1].strip().encode()))
        produto, aviso = asyncio.run(o_que_o_claude_pediu(dados))
    except (InvalidToken, ValueError, KeyError) as erro:
        print(f"❌ Falhou: o texto cifrado não abriu ou veio sem o link e sem o nome ({type(erro).__name__})")
        return 1
    if not produto:
        print("❌ Falhou: " + {LINK_DE_VIDEO: "o link é de um vídeo", SEM_O_LINK: "nenhum produto guardado com esse nome"}.get(
            aviso, "a API não deu os dados do produto"))
        return 1
    video_do_produto.pedir(produto, do_claude=(dados.get("porque") or "ele paga bem").strip().rstrip("."))
    print(f"✅ Pedido na fila; antes dele, {len(video_do_produto.pedidos(video_do_produto.NA_FILA, video_do_produto.FAZENDO)) - 1}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
