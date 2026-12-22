"""
O grupo dos amigos da Shopee Vídeo: um grupo do Telegram em que os amigos do Rafael pedem um vídeo pronto para postar
na Shopee Vídeo deles, como os do modo assistente (um vídeo da Fonte dos Vídeos do painel, editado como os do
assistente, com o título, os produtos e o comentário). O Rafael manda /amigos no grupo, e o bot fixa a mensagem com o
botão Quero um vídeo 🎬. Cada toque é um pedido, numa fila, atendido um de cada vez, na ordem; o vídeo vai no grupo, em
resposta à mensagem do pedido. Só pede quem o Rafael liberou: quem toca sem estar liberado recebe o aviso no grupo, e
o Rafael recebe o nome no privado, com o Liberar ✅. O Rafael sempre pode pedir: o vídeo dele é preparado como o
Enviar 1 Agora 📤 e vai ao privado, com o Postei ✅, e ao grupo (P281 1). A mensagem do pedido diz em quanto tempo o
vídeo fica pronto (minutos_estimados, com os pedidos do Rafael e os dos amigos estimados à parte), e ela muda quando
o pedido passa do previsto e quando o robô reinicia no meio dele; o erro sempre avisa no grupo (P368 1,
avisar_os_atrasados). Nenhum vídeo vai a duas pessoas, e o produto que o amigo já
recebeu não volta para ele (assistente_shopee_video.preparar_para_o_amigo). O link dos passos no grupo é o do
Rafael, com a etiqueta do grupo (assistente_shopee_video.link_para_o_grupo, pedido de 22/11). O robô e o
assistente do Rafael não mudam.

O bot_mestre inclui o router, chama configurar_dependencias e passa o /amigos (comando_amigos) antes do tratamento
das mensagens soltas nos grupos, que fica com todas elas. O painel_shopee_video mostra o botão Grupo dos Amigos 👥;
nele, o Liberar Amigos ✅ mostra o nome de cada um que tocou e ainda não foi liberado. Depois do 1º /amigos, o comando
fica no menu do grupo, visível só para o Rafael.
Escolhas do Rafael (21 e 22/11/2026, P271 2 a P282 1 e o pedido do link): DECISOES.md, Shopee Vídeo.
"""
import asyncio
import html
import logging
import math
import time
import uuid
from datetime import datetime, timedelta

from aiogram import F, Router, types
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (BotCommand, BotCommandScopeChatMember, InlineKeyboardButton, InlineKeyboardMarkup,
                           KeyboardButton)

import assistente_shopee_video as assistente
import db
import edicao_claude
import escolhas_da_edicao as escolhas
import links_grupos
import painel_shopee_video as painel
import registro_processos
from fuso import fuso_horario
from teclados import montar_teclado
from utils import mencao_do_usuario

logger = logging.getLogger("ShopeeVideo")

router = Router()
bot_instance = None
ADMIN_ID = None

CHAVE = "grupo_dos_amigos"
CALLBACK_QUERO = "amigos:quero"
CALLBACK_TOM = "amigos:tom:"
# O toque num botão do painel de escolhas da edição (P440 1): "amigos:op:<ação>:<código da pergunta>".
CALLBACK_OPCAO = "amigos:op:"
CALLBACK_LIBERAR = "amigos:liberar:"
BOTAO_QUERO = "Quero um vídeo 🎬"
BOTAO_LIGAR = "Ligar o Grupo ▶️"
BOTAO_DESLIGAR = "Desligar o Grupo ⏸️"
BOTAO_TIRAR = "Tirar Amigo ➖"
BOTAO_LIBERAR = "Liberar ✅"
# O botão do painel leva, entre parênteses, quantos esperam a liberação (P279 1).
BOTAO_LIBERAR_AMIGOS = "Liberar Amigos ✅"
BOTAO_VOLTAR_AMIGOS = "Voltar ao Grupo dos Amigos 🔙"
DESCRICAO_DO_COMANDO = "Pôr o botão Quero um vídeo 🎬 no grupo"
PROCESSO_DO_PEDIDO = "grupo dos amigos: pedido"
PROCESSO_DO_PAINEL = "grupo dos amigos: painel"
# Quem toca sem estar liberado: o aviso no privado do Rafael sai no máximo uma vez neste tempo, por pessoa (os toques
# seguintes só respondem no próprio botão).
ESPERA_DO_AVISO = 6 * 3600
# A estimativa da mensagem do pedido (pedido do Rafael, 22/11): o preparo mais demorado dos últimos
# PREPAROS_GUARDADOS pedidos feitos, nunca menos que PREPARO_PADRAO segundos, vezes a posição na fila.
PREPARO_PADRAO = 180
PREPAROS_GUARDADOS = 10
# A mensagem de espera de cada pedido acompanha o preparo, para ninguém achar que o robô travou (P368 1, pedido do Rafael
# de 10/12/2026: "Sim é importante avisar até para o usuario nao achar que crashou, e se crashar ele deve avisar tbm"):
# passado o tempo prometido, ela diz que está demorando mais que o previsto e onde o pedido está, de novo a cada
# ATUALIZACAO_DO_ATRASO; o pedido que o reinício do robô cortou no meio avisa que voltou a ser preparado; e, pronto
# depois de um desses avisos, ela diz que o vídeo chegou. Os pedidos do Rafael (com a narração e os links a mais, mais
# demorados) e os dos amigos têm os preparos guardados à parte (preparos_do_rafael e preparos).
ATUALIZACAO_DO_ATRASO = 300
ESPERA = ("⏳ {mencao}, estou preparando o seu vídeo ({posicao}º da fila). Fica pronto em cerca de {minutos} min. Ele "
          "chega aqui, em resposta a esta mensagem.")
ATRASADO = ("⏳ {mencao}, o seu vídeo está demorando mais que o previsto (era cerca de {minutos} min, e o pedido foi "
            "feito há {passados} min). {onde}, e chega aqui, em resposta a esta mensagem.")
EM_PREPARO = "Ele está sendo preparado agora"
NA_FILA = "Ele está na fila ({posicao}º)"
REINICIADO = ("⚠️ {mencao}, o robô reiniciou no meio do seu pedido. Ele já voltou a ser preparado e chega aqui, em "
              "resposta a esta mensagem.")
PRONTO = "✅ {mencao}, o seu vídeo ficou pronto: ele está aqui embaixo, em resposta a esta mensagem."

TEXTO_DO_BOTAO = (
    "🎬 <b>Vídeos para a Shopee Vídeo</b>\n"
    f"Toque em <b>{BOTAO_QUERO}</b> e eu preparo um vídeo pronto para você postar na sua Shopee Vídeo: o vídeo, o "
    "título, o produto e o comentário. Ele chega aqui no grupo, em resposta ao seu pedido, com os passos. Cada toque é "
    "um vídeo, e os pedidos são feitos um de cada vez, na ordem.")
# O tom do vídeo (pedido do Rafael de 20/12/2026, 22:3x): o toque no Quero um vídeo 🎬 ganha a pergunta do tom, com os
# botões de edicao_claude.tons_que_aparecem (o Pack de memes só com os memes liberados, P436 3); só quem pediu
# escolhe, e a escolha põe o pedido na fila, com o tom, que vai ao Claude.
# A pergunta sem resposta sai em PRAZO_DA_PERGUNTA_DO_TOM.
PERGUNTA_DO_TOM = "🎬 {mencao}, <b>qual o tom do seu vídeo?</b>\n{explicacao}"
# O painel de escolhas da edição (P440 1, 21/12/2026): no lugar da pergunta do tom, o toque no Quero um vídeo 🎬 traz
# o painel (escolhas_da_edicao), e só o Editar assim ✂️ de quem pediu põe o pedido na fila, com o tom e as escolhas,
# que vão ao Claude. Os botões de tom das perguntas de antes seguem valendo até o prazo delas (escolher_o_tom).
PERGUNTA_DO_PAINEL = "🎬 {mencao}, <b>como você quer a edição?</b>\n{como}\n{explicacao}"
# O botão do Pack de uma pergunta de quando os memes estavam liberados, tocado depois que eles pararam (P436 3).
PACK_FORA = "O pack de memes não está liberado agora. Escolha outro tom."
PRAZO_DA_PERGUNTA_DO_TOM = 24 * 3600
TOM_ESCOLHIDO = "\nTom escolhido: {tom}."
ESCOLHAS_FEITAS = "\n{resumo}."
SEM_VIDEO = "😕 {mencao}, agora não tenho vídeo novo para você. Toque de novo mais tarde."
NAO_SAIU = "😕 {mencao}, deu um erro e não consegui preparar o seu vídeo agora. Toque de novo mais tarde."


class AmigosFluxo(StatesGroup):
    menu = State()
    tirando = State()
    liberando = State()


def configurar_dependencias(bot, scheduler, admin_id):
    global bot_instance, ADMIN_ID
    bot_instance, ADMIN_ID = bot, admin_id
    # A fila fica no banco: depois de um reinício (deploy), o pedido que esperava é atendido na volta seguinte.
    scheduler.add_job(atender_a_fila, "interval", minutes=1, id="shopee_video_amigos",
                      replace_existing=True, max_instances=1, coalesce=True)
    # O /amigos no menu do grupo que já existia antes dele ir para o menu, sem esperar outro /amigos.
    scheduler.add_job(conferir_o_comando_no_menu, "date", id="shopee_video_amigos_menu", replace_existing=True,
                      run_date=datetime.now(fuso_horario) + timedelta(seconds=30), misfire_grace_time=None)


# --- A trava do bot_mestre ---
# A trava do bot_mestre (BloqueioAdminMiddleware) só deixa o Rafael usar o bot no privado: num grupo, ela barra até as
# mensagens dele e os toques de quem não é ele. Por ela passam só o /amigos do Rafael e o toque de qualquer pessoa no
# Quero um vídeo 🎬; o grupo certo e quem foi liberado, o comando_amigos e o quero_um_video conferem.
COMANDO = "/amigos"


def via_verde(texto, clique, do_admin):
    """
    O que a trava do bot_mestre deixa passar num grupo: o /amigos do Rafael, o toque no Quero um vídeo 🎬, o toque
    num tom da pergunta do tom e o toque num botão do painel de escolhas.
    """
    texto = (texto or "").strip()
    if clique:
        return texto == CALLBACK_QUERO or texto.startswith(CALLBACK_TOM) or texto.startswith(CALLBACK_OPCAO)
    comando = texto.split(maxsplit=1)[0].split("@", 1)[0].casefold() if texto else ""
    return bool(do_admin) and comando == COMANDO


# --- Dados (chave grupo_dos_amigos) ---
# grupo e titulo: o grupo do /amigos; ligado: o grupo atende os pedidos; botao: a mensagem fixada com o botão;
# liberados: {id do Telegram: {"nome"}} de quem pode pedir; fila: os pedidos, o mais velho primeiro; avisados:
# {id: {"quando", "nome"}} do último aviso no privado do Rafael de quem tocou sem estar liberado (o Liberar ✅ pega o
# nome dali; quem está ali espera no Liberar Amigos ✅ do painel até ser liberado); preparos: os segundos de preparo
# dos últimos pedidos feitos dos amigos, para a estimativa (minutos_estimados), e preparos_do_rafael, os dos pedidos dele;
# em cada pedido da fila, prometido (os minutos da mensagem de espera), atraso_avisado e comecou_em (o tempo do aviso
# do atraso e do começo do preparo, P368 1). Em avisados, mensagens: os ⛔ no grupo, que saem
# quando a pessoa é liberada (P282 1).

def _padrao():
    return {"grupo": None, "titulo": "", "ligado": False, "botao": None, "liberados": {}, "fila": [], "avisados": {},
            "preparos": [], "preparos_do_rafael": [], "perguntas_do_tom": {}}


def ler():
    return {**_padrao(), **(db.ler_config(CHAVE, {}) or {})}


def _alterar(alterar):
    """Lê, muda e grava a chave numa transação só (db.atualizar_config); devolve o retorno de alterar."""
    def com_padrao(dados):
        for chave, valor in _padrao().items():
            dados.setdefault(chave, valor)
        return alterar(dados)
    return db.atualizar_config(CHAVE, com_padrao, {})


def nome_do_usuario(usuario):
    """O nome de quem tocou, para o painel e o privado do Rafael: o nome e o @, quando tem."""
    nome = " ".join(p for p in (getattr(usuario, "first_name", None), getattr(usuario, "last_name", None)) if p)
    arroba = getattr(usuario, "username", None)
    return (nome or "Sem nome") + (f" (@{arroba})" if arroba else "")


def liberar(ident):
    """Libera quem pode pedir, com o nome do aviso dele; devolve (se é novo, o nome)."""
    def alterar(dados):
        chave = str(ident)
        novo = chave not in dados["liberados"]
        if novo:
            aviso = dados["avisados"].pop(chave, None) or {}
            dados["liberados"][chave] = {"nome": aviso.get("nome") or chave}
        return novo, dados["liberados"][chave]["nome"]
    return _alterar(alterar) or (False, str(ident))


def pendentes(config):
    """Quem tocou em Quero um vídeo 🎬 e ainda não foi liberado: {id: nome}, na ordem do 1º toque."""
    return {ident: dados.get("nome") or ident for ident, dados in config["avisados"].items()
            if ident not in config["liberados"]}


def anotar_o_aviso(ident, mensagem):
    """O ⛔ de quem tocou sem estar liberado, para sair do grupo quando ele for liberado (P282 1)."""
    def alterar(dados):
        aviso = dados["avisados"].setdefault(str(ident), {})
        aviso["mensagens"] = (list(aviso.get("mensagens") or []) + [mensagem])[-10:]
    _alterar(alterar)


def avisos_no_grupo(ident):
    """Os ⛔ no grupo de quem espera a liberação (as mensagens anotadas em anotar_o_aviso)."""
    return list((ler()["avisados"].get(str(ident)) or {}).get("mensagens") or [])


async def apagar_os_avisos(mensagens):
    """
    Os ⛔ de quem acabou de ser liberado saem do grupo (P282 1). O Telegram só deixa o bot apagar mensagem de até 48 h:
    a mais velha fica, e o Rafael apaga à mão.
    """
    if not mensagens:
        return
    grupo, apagadas = ler()["grupo"], 0
    for mensagem in mensagens:
        try:
            await bot_instance.delete_message(grupo, mensagem)
            apagadas += 1
        except Exception as e:
            logger.warning(f"⚠️ [Grupo dos Amigos] O aviso de não liberado não saiu do grupo: {type(e).__name__}")
    registro_processos.registrar("shopee_video", PROCESSO_DO_PAINEL, "aviso de não liberado apagado",
                                 f"{apagadas} de {len(mensagens)}", ok=apagadas == len(mensagens))


def tirar(ident):
    """Tira quem podia pedir, com os pedidos dele que esperavam na fila; devolve o nome, ou "" se não estava."""
    def alterar(dados):
        quem = dados["liberados"].pop(str(ident), None)
        dados["fila"] = [p for p in dados["fila"] if str(p["id"]) != str(ident)]
        return (quem or {}).get("nome", "")
    return _alterar(alterar) or ""


def entrar_na_fila(usuario, mensagem=None, tom="", escolhas_feitas=None):
    """
    O pedido novo no fim da fila, com o tom e as escolhas do painel (P440 1; sem o painel, nenhuma); devolve (chave do
    pedido, posição na fila, contando o que está sendo feito).
    """
    pedido = {"chave": uuid.uuid4().hex[:12], "id": usuario.id, "mencao": mencao_do_usuario(usuario),
              "mensagem": mensagem, "pedido_em": datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S"),
              "pedido_ts": time.time(), "tom": tom or ""}
    if escolhas_feitas:
        pedido["escolhas"] = escolhas.normalizar(escolhas_feitas)

    def alterar(dados):
        dados["fila"].append(pedido)
        return len(dados["fila"])
    return pedido["chave"], _alterar(alterar) or 1


def anotar_mensagem_do_pedido(chave, mensagem, minutos=None):
    """A mensagem "estou preparando" do pedido, a que o vídeo responde, e os minutos que ela prometeu."""
    anotar_no_pedido(chave, mensagem=mensagem, **({"prometido": minutos} if minutos else {}))


def anotar_no_pedido(chave, **campos):
    """Campos no pedido da fila (o aviso do atraso, o começo do preparo); o pedido que já saiu fica como está."""
    def alterar(dados):
        for pedido in dados["fila"]:
            if pedido["chave"] == chave:
                pedido.update(campos)
    _alterar(alterar)


def sair_da_fila(chave):
    def alterar(dados):
        dados["fila"] = [p for p in dados["fila"] if p["chave"] != chave]
    _alterar(alterar)


def avisar_agora(ident, nome, agora=None):
    """
    Se o aviso de quem tocou sem estar liberado vai agora ao privado do Rafael (uma vez a cada ESPERA_DO_AVISO); o
    nome fica guardado para o Liberar ✅.
    """
    momento = agora if agora is not None else time.time()

    def alterar(dados):
        if momento - float((dados["avisados"].get(str(ident)) or {}).get("quando", 0)) < ESPERA_DO_AVISO:
            return False
        dados["avisados"][str(ident)] = {**(dados["avisados"].get(str(ident)) or {}), "quando": momento, "nome": nome}
        return True
    return bool(_alterar(alterar))


def do_rafael(ident):
    """O pedido é do Rafael: ele sempre pode pedir, sem se liberar (P281 1)."""
    return ADMIN_ID is not None and str(ident) == str(ADMIN_ID)


def anotar_preparo(segundos, do_rafael_=False):
    """
    Os segundos de preparo de um pedido feito, para a estimativa dos próximos (os últimos PREPAROS_GUARDADOS): os dos
    pedidos do Rafael em preparos_do_rafael, os dos amigos em preparos (P368 1).
    """
    chave = "preparos_do_rafael" if do_rafael_ else "preparos"

    def alterar(dados):
        dados[chave] = (list(dados.get(chave) or []) + [round(segundos)])[-PREPAROS_GUARDADOS:]
    _alterar(alterar)


def preparo_estimado(config, do_rafael_=False):
    """
    Os segundos de um pedido: o preparo mais demorado dos últimos do mesmo tipo (os do Rafael ou os dos amigos, P368 1),
    nunca menos que PREPARO_PADRAO; sem nenhum do Rafael ainda, os de antes da separação (preparos).
    """
    lista = [float(p) for p in (config.get("preparos_do_rafael") if do_rafael_ else config.get("preparos")) or []]
    if do_rafael_ and not lista:
        lista = [float(p) for p in config.get("preparos") or []]
    return max([PREPARO_PADRAO] + lista)


def minutos_estimados(config, posicao):
    """
    Em quantos minutos fica pronto o pedido nesta posição da fila (1: o primeiro): a soma do preparo estimado de cada
    pedido até ele (preparo_estimado, pelo tipo de cada um: o do Rafael ou o de um amigo, P368 1), arredondada para
    cima. A mediana prometia pouco: em 24/11/2026, o pedido de um amigo ouviu "cerca de 1 min", e o vídeo chegou 13 min
    depois (DECISOES.md, Shopee Vídeo).
    """
    pedidos = list(config.get("fila") or [])[:max(1, posicao)]
    tipos = [do_rafael(pedido.get("id")) for pedido in pedidos]
    tipos += [False] * (max(1, posicao) - len(tipos))
    return max(1, math.ceil(sum(preparo_estimado(config, tipo) for tipo in tipos) / 60))


# --- O botão no grupo ---

def teclado_do_grupo():
    botao = InlineKeyboardButton(text=BOTAO_QUERO, callback_data=CALLBACK_QUERO)
    return InlineKeyboardMarkup(inline_keyboard=[[botao]])


def botao_liberar(ident):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=BOTAO_LIBERAR,
                                                                       callback_data=f"{CALLBACK_LIBERAR}{ident}")]])


def _menu_do_rafael(grupo):
    """O menu de comandos do bot (o / do campo de escrever) só do Rafael, só nesse grupo: os outros não veem."""
    return BotCommandScopeChatMember(chat_id=grupo, user_id=ADMIN_ID)


async def por_o_comando_no_menu(grupo, grupo_de_antes=None):
    """
    O /amigos no menu do grupo, visível só para o Rafael (P279 1); o do grupo de antes, quando o /amigos foi mandado
    em outro grupo, sai. O bot só sabe qual é o grupo depois do 1º /amigos. Devolve se o menu ficou certo.
    """
    try:
        if grupo_de_antes and grupo_de_antes != grupo:
            await bot_instance.delete_my_commands(scope=_menu_do_rafael(grupo_de_antes))
        await bot_instance.set_my_commands([BotCommand(command=COMANDO.lstrip("/"), description=DESCRICAO_DO_COMANDO)],
                                           scope=_menu_do_rafael(grupo))
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] O /amigos não foi para o menu do grupo: {type(e).__name__}")
        registro_processos.registrar("shopee_video", PROCESSO_DO_PAINEL, "comando no menu", "não foi", ok=False)
        return False
    registro_processos.registrar("shopee_video", PROCESSO_DO_PAINEL, "comando no menu", "posto", ok=True)
    return True


async def conferir_o_comando_no_menu():
    """Na subida do bot: o grupo guardado tem o /amigos no menu do Rafael."""
    grupo = ler()["grupo"]
    if grupo:
        await por_o_comando_no_menu(grupo)


async def comando_amigos(message: types.Message):
    """
    O /amigos do Rafael num grupo: guarda o grupo, liga o grupo dos amigos e fixa a mensagem com o botão (mandado de
    novo, troca o botão: o de antes sai). O bot precisa ser administrador do grupo, com a permissão de fixar mensagens.
    """
    if message.from_user is None or message.from_user.id != ADMIN_ID:
        return
    grupo, antes = message.chat.id, ler()
    try:
        enviada = await bot_instance.send_message(grupo, TEXTO_DO_BOTAO, parse_mode="HTML",
                                                  reply_markup=teclado_do_grupo())
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] O botão não saiu no grupo: {type(e).__name__}")
        registro_processos.registrar("shopee_video", PROCESSO_DO_PAINEL, "botão no grupo", "não saiu", ok=False)
        await bot_instance.send_message(ADMIN_ID, "⚠️ <b>Não consegui mandar o botão no grupo.</b> Confira se o bot "
                                                  "é administrador dele, com a permissão de mandar mensagens, e mande "
                                                  "/amigos lá de novo.", parse_mode="HTML")
        return

    def alterar(dados):
        dados.update(grupo=grupo, titulo=message.chat.title or "", ligado=True, botao=enviada.message_id)
    _alterar(alterar)
    if antes["botao"] and antes["grupo"]:
        try:
            await bot_instance.delete_message(antes["grupo"], antes["botao"])
        except Exception:
            pass    # o botão de antes já tinha saído, ou o bot não pode apagar: fica sem efeito (callback_do_grupo)
    try:
        await bot_instance.pin_chat_message(grupo, enviada.message_id, disable_notification=True)
        fixado = True
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] O botão não foi fixado: {type(e).__name__}")
        fixado = False
    registro_processos.registrar("shopee_video", PROCESSO_DO_PAINEL, "botão no grupo",
                                 "fixado" if fixado else "sem fixar", ok=fixado)
    no_menu = await por_o_comando_no_menu(grupo, antes["grupo"])
    aviso = ("✅ <b>Grupo dos Amigos ligado neste grupo.</b> O botão está fixado; quando um amigo tocar nele, chega "
             f"aqui o nome dele com o {BOTAO_LIBERAR}, e ele espera em {BOTAO_LIBERAR_AMIGOS}, no painel." if fixado
             else "⚠️ <b>Grupo dos Amigos ligado neste grupo, mas o botão não foi fixado.</b> Nas configurações do "
                  "grupo, dê ao bot a permissão de fixar mensagens e mande /amigos lá de novo.")
    if no_menu:
        aviso += "\n📋 O /amigos ficou no menu do grupo (o / ao lado de onde se escreve), visível só para você."
    try:
        await bot_instance.send_message(ADMIN_ID, aviso, parse_mode="HTML")
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] O aviso do /amigos não chegou ao privado: {type(e).__name__}")


@router.callback_query(F.data == CALLBACK_QUERO)
async def quero_um_video(callback: types.CallbackQuery):
    """Toque em Quero um vídeo 🎬: o liberado entra na fila; quem não foi liberado é avisado, e o Rafael também."""
    config, usuario = ler(), callback.from_user
    if callback.message is None or callback.message.chat.id != config["grupo"]:
        await callback.answer("Este botão não vale mais.", show_alert=True)
        return
    if not config["ligado"]:
        await callback.answer("Os pedidos estão pausados agora. Tente mais tarde.", show_alert=True)
        return
    grupo, mencao, nome = config["grupo"], mencao_do_usuario(usuario), nome_do_usuario(usuario)
    if not do_rafael(usuario.id) and str(usuario.id) not in config["liberados"]:
        if not avisar_agora(usuario.id, nome):
            await callback.answer("Você ainda não foi liberado para pedir vídeos. O administrador já foi avisado.",
                                  show_alert=True)
            return
        await callback.answer()
        registro_processos.registrar("shopee_video", PROCESSO_DO_PEDIDO, "não liberado", "avisado no privado",
                                     ok=None)
        try:
            aviso = await bot_instance.send_message(
                grupo, f"⛔ {mencao}, você ainda não foi liberado para pedir vídeos. Já avisei o administrador.",
                parse_mode="HTML")
            anotar_o_aviso(usuario.id, aviso.message_id)
            await bot_instance.send_message(
                ADMIN_ID, f"👥 <b>Grupo dos Amigos:</b> {mencao} ({html.escape(nome)}) tocou em {BOTAO_QUERO}, mas "
                          f"ainda não foi liberado. Toque em {BOTAO_LIBERAR} para ele poder pedir vídeos.",
                parse_mode="HTML", reply_markup=botao_liberar(usuario.id))
        except Exception as e:
            logger.warning(f"⚠️ [Grupo dos Amigos] O aviso de quem não foi liberado não saiu: {type(e).__name__}")
        return
    # O painel de escolhas (P440 1): o pedido só entra na fila com o Editar assim ✂️ de quem pediu.
    token = anotar_a_pergunta_do_tom(usuario)
    await callback.answer()
    registro_processos.registrar("shopee_video", PROCESSO_DO_PEDIDO, "painel mostrado", ok=None)
    try:
        tons = edicao_claude.tons_que_aparecem()
        await bot_instance.send_message(grupo, texto_das_escolhas(mencao, tons), parse_mode="HTML",
                                        reply_markup=teclado_das_escolhas(token, escolhas.novas(), tons))
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] O painel de escolhas não saiu: {type(e).__name__}")


def texto_das_escolhas(mencao, tons):
    """
    O painel de escolhas da edição, com a explicação de cada item e só dos estilos que aparecem nele. O vídeo vem da
    fonte, e quem pediu não o viu: sem a voz do vídeo e o áudio novo (completo=False, pedido do Rafael de 21/12/2026,
    15:35).
    """
    return PERGUNTA_DO_PAINEL.format(mencao=mencao, como=escolhas.COMO_MUDAR,
                                     explicacao=escolhas.explicacao(completo=False) + "\n"
                                     + edicao_claude.explicacao_dos_tons(tons))


def teclado_das_escolhas(token, feitas, tons=None):
    """
    Os botões do painel de escolhas de um pedido, com as escolhas feitas até agora (escolhas_da_edicao.teclado), sem
    a voz do vídeo e o áudio novo (completo=False).
    """
    return escolhas.teclado(lambda acao: f"{CALLBACK_OPCAO}{acao}:{token}", feitas, tons, completo=False)


def texto_da_pergunta_do_tom(mencao, tons):
    """A pergunta do tom, com a explicação só dos botões que aparecem nela."""
    return PERGUNTA_DO_TOM.format(mencao=mencao, explicacao=edicao_claude.explicacao_dos_tons(tons))


def teclado_do_tom(token, tons=None):
    """
    Os tons que aparecem (edicao_claude.tons_que_aparecem: o Pack de memes 🎭 só com os memes liberados, P436 3), dois
    por linha, na pergunta de um pedido.
    """
    tons = edicao_claude.tons_que_aparecem() if tons is None else tons
    botoes = [InlineKeyboardButton(text=nome, callback_data=f"{CALLBACK_TOM}{tom}:{token}")
              for tom, nome in tons.items()]
    return InlineKeyboardMarkup(inline_keyboard=[botoes[i:i + 2] for i in range(0, len(botoes), 2)])


def anotar_a_pergunta_do_tom(usuario, agora=None):
    """A pergunta do tom de um toque no Quero um vídeo 🎬 (as que passaram do prazo saem); devolve o código dela."""
    token = uuid.uuid4().hex[:10]
    momento = time.time() if agora is None else agora

    def alterar(dados):
        perguntas = {codigo: pergunta for codigo, pergunta in (dados.get("perguntas_do_tom") or {}).items()
                     if momento - float(pergunta.get("ts") or 0) <= PRAZO_DA_PERGUNTA_DO_TOM}
        perguntas[token] = {"id": usuario.id, "ts": momento, "escolhas": escolhas.novas()}
        dados["perguntas_do_tom"] = perguntas
    _alterar(alterar)
    return token


def tirar_a_pergunta_do_tom(token):
    """A pergunta respondida sai; devolve o que ela guardava (None se já saiu)."""
    def alterar(dados):
        return (dados.get("perguntas_do_tom") or {}).pop(token, None)
    return _alterar(alterar)


@router.callback_query(F.data.startswith(CALLBACK_TOM))
async def escolher_o_tom(callback: types.CallbackQuery):
    """
    O toque num tom da pergunta: só quem pediu escolhe. O pedido entra na fila com o tom, e a pergunta vira a mensagem
    de espera, a que o vídeo responde.
    """
    tom, _, token = (callback.data or "")[len(CALLBACK_TOM):].partition(":")
    config, usuario = ler(), callback.from_user
    pergunta = (config.get("perguntas_do_tom") or {}).get(token)
    if tom not in edicao_claude.TONS or not pergunta or callback.message is None:
        await callback.answer(f"Esta pergunta já foi respondida ou passou do prazo. Toque de novo em {BOTAO_QUERO}.",
                              show_alert=True)
        return
    if usuario is None or usuario.id != pergunta.get("id"):
        await callback.answer("Só quem pediu o vídeo escolhe o tom.", show_alert=True)
        return
    if not config["ligado"] or callback.message.chat.id != config["grupo"]:
        await callback.answer("Os pedidos estão pausados agora. Tente mais tarde.", show_alert=True)
        return
    tons = edicao_claude.tons_que_aparecem()
    if tom not in tons:
        # O Pack de uma pergunta de quando os memes estavam liberados (P436 3): nada entra na fila, e a pergunta fica
        # com os botões de agora, para quem pediu escolher outro.
        await callback.answer(PACK_FORA, show_alert=True)
        try:
            await callback.message.edit_text(texto_da_pergunta_do_tom(mencao_do_usuario(usuario), tons),
                                              parse_mode="HTML", reply_markup=teclado_do_tom(token, tons))
        except Exception as e:
            logger.warning(f"⚠️ [Grupo dos Amigos] A pergunta do tom não foi refeita: {type(e).__name__}")
        return
    if tirar_a_pergunta_do_tom(token) is None:
        await callback.answer("O tom deste pedido já foi escolhido.")
        return
    chave, posicao = entrar_na_fila(usuario, mensagem=callback.message.message_id, tom=tom)
    await callback.answer(f"Tom: {edicao_claude.nome_do_tom(tom)}")
    registro_processos.registrar("shopee_video", PROCESSO_DO_PEDIDO, "na fila", ok=True)
    try:
        minutos = minutos_estimados(ler(), posicao)
        texto = (ESPERA.format(mencao=mencao_do_usuario(usuario), posicao=posicao, minutos=minutos)
                 + TOM_ESCOLHIDO.format(tom=edicao_claude.nome_do_tom(tom)))
        await callback.message.edit_text(texto, parse_mode="HTML")
        anotar_mensagem_do_pedido(chave, callback.message.message_id, minutos)
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] O aviso do pedido não saiu: {type(e).__name__}")
    _atender_logo()


def guardar_as_escolhas(token, feitas):
    """As escolhas do painel ficam na pergunta dele; False quando ela já saiu (respondida ou vencida)."""
    def alterar(dados):
        pergunta = (dados.get("perguntas_do_tom") or {}).get(token)
        if not pergunta:
            return False
        pergunta["escolhas"] = escolhas.normalizar(feitas)
        return True
    return bool(_alterar(alterar))


async def _refazer_o_painel(callback, token, feitas, tons):
    """Os botões do painel com as escolhas de agora (o texto fica)."""
    try:
        await callback.message.edit_reply_markup(reply_markup=teclado_das_escolhas(token, feitas, tons))
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] O painel de escolhas não foi refeito: {type(e).__name__}")


@router.callback_query(F.data.startswith(CALLBACK_OPCAO))
async def mudar_a_escolha(callback: types.CallbackQuery):
    """
    O toque num botão do painel de escolhas (P440 1): só quem pediu mexe. Cada escolha muda os botões na hora; o
    Editar assim ✂️ põe o pedido na fila, com o tom e as escolhas, e o painel vira a mensagem de espera.
    """
    acao, _, token = (callback.data or "")[len(CALLBACK_OPCAO):].partition(":")
    config, usuario = ler(), callback.from_user
    pergunta = (config.get("perguntas_do_tom") or {}).get(token)
    if acao not in escolhas.acoes_validas() or not pergunta or callback.message is None:
        await callback.answer(f"Este pedido já foi feito ou passou do prazo. Toque de novo em {BOTAO_QUERO}.",
                              show_alert=True)
        return
    if usuario is None or usuario.id != pergunta.get("id"):
        await callback.answer("Só quem pediu o vídeo escolhe como fica a edição.", show_alert=True)
        return
    if not config["ligado"] or callback.message.chat.id != config["grupo"]:
        await callback.answer("Os pedidos estão pausados agora. Tente mais tarde.", show_alert=True)
        return
    tons = edicao_claude.tons_que_aparecem()
    feitas = escolhas.normalizar(pergunta.get("escolhas"))
    estilo = acao[len(escolhas.PREFIXO_DO_TOM):] if acao.startswith(escolhas.PREFIXO_DO_TOM) else ""
    if (estilo and estilo not in tons) or (acao == escolhas.EDITAR and feitas[escolhas.TOM] not in tons):
        # O Pack de um painel de quando os memes estavam liberados (P436 3): nada entra na fila, e o painel fica com
        # os estilos de agora (o Pack escolhido volta ao Aleatório), para quem pediu escolher outro.
        if feitas[escolhas.TOM] not in tons:
            feitas[escolhas.TOM] = edicao_claude.TOM_ALEATORIO
            guardar_as_escolhas(token, feitas)
        await callback.answer(PACK_FORA, show_alert=True)
        await _refazer_o_painel(callback, token, feitas, tons)
        return
    if acao != escolhas.EDITAR:
        feitas = escolhas.aplicar(feitas, acao, tons)
        if not guardar_as_escolhas(token, feitas):
            await callback.answer("Este pedido já foi feito.")
            return
        await callback.answer()
        await _refazer_o_painel(callback, token, feitas, tons)
        return
    if tirar_a_pergunta_do_tom(token) is None:
        await callback.answer("Este pedido já foi feito.")
        return
    tom = feitas[escolhas.TOM]
    chave, posicao = entrar_na_fila(usuario, mensagem=callback.message.message_id, tom=tom, escolhas_feitas=feitas)
    await callback.answer(f"Tom: {edicao_claude.nome_do_tom(tom)}")
    registro_processos.registrar("shopee_video", PROCESSO_DO_PEDIDO, "na fila", ok=True)
    try:
        minutos = minutos_estimados(ler(), posicao)
        texto = (ESPERA.format(mencao=mencao_do_usuario(usuario), posicao=posicao, minutos=minutos)
                 + TOM_ESCOLHIDO.format(tom=edicao_claude.nome_do_tom(tom))
                 + ESCOLHAS_FEITAS.format(resumo=escolhas.resumo(feitas, completo=False)))
        await callback.message.edit_text(texto, parse_mode="HTML")
        anotar_mensagem_do_pedido(chave, callback.message.message_id, minutos)
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] O aviso do pedido não saiu: {type(e).__name__}")
    _atender_logo()


@router.callback_query(F.data.startswith(CALLBACK_LIBERAR))
async def liberar_amigo(callback: types.CallbackQuery):
    """
    O Liberar ✅ do aviso no privado do Rafael: quem tocou no botão do grupo passa a poder pedir, e o ⛔ dele sai do
    grupo (P282 1).
    """
    if callback.from_user is None or callback.from_user.id != ADMIN_ID:
        return
    ident = callback.data[len(CALLBACK_LIBERAR):]
    if not ident.lstrip("-").isdigit():
        await callback.answer()
        return
    avisos = avisos_no_grupo(ident)
    novo, nome = liberar(int(ident))
    registro_processos.registrar("shopee_video", PROCESSO_DO_PAINEL, "liberado" if novo else "já liberado", ok=True)
    await apagar_os_avisos(avisos)
    await callback.answer("Liberado: já pode pedir vídeos no grupo." if novo else "Já estava liberado.")
    try:
        await callback.message.edit_text(f"✅ <b>Liberado:</b> {html.escape(nome)} já pode pedir vídeos no grupo dos "
                                         f"amigos. Para tirar, use {painel.BOTAO_GRUPO_DOS_AMIGOS} no painel da "
                                         "Shopee Vídeo.", parse_mode="HTML")
    except Exception:
        pass


# --- A fila ---

_atendendo = asyncio.Lock()
_tarefas = set()


def _atender_logo():
    """O pedido novo começa a ser feito na hora, sem esperar a volta do agendador."""
    tarefa = asyncio.create_task(atender_a_fila())
    _tarefas.add(tarefa)
    tarefa.add_done_callback(_tarefas.discard)


async def atender_a_fila():
    """
    Volta do agendador e de cada pedido novo: atende os pedidos da fila, um de cada vez, na ordem. O pedido sai da
    fila depois de feito (o que um reinício corta no meio é feito de novo na volta). Com o grupo desligado, a fila
    espera.
    """
    try:
        await avisar_os_atrasados()
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] O aviso dos pedidos atrasados falhou: {type(e).__name__}")
    if _atendendo.locked():
        return
    async with _atendendo:
        while True:
            config = ler()
            if not config["ligado"] or not config["grupo"] or not config["fila"]:
                return
            pedido = config["fila"][0]
            try:
                if str(pedido["id"]) in config["liberados"] or do_rafael(pedido["id"]):
                    await _atender(config, pedido)
            except Exception as e:
                # O erro que escapa do preparo também avisa no grupo (P368 1: "se crashar ele deve avisar tbm").
                logger.error(f"❌ [Grupo dos Amigos] Erro ao atender o pedido: {type(e).__name__}")
                await _responder(config, pedido, NAO_SAIU)
            sair_da_fila(pedido["chave"])


async def _atender(config, pedido):
    """
    Prepara e manda o vídeo do pedido. Um envio de cada vez com o assistente do Rafael (o mesmo cadeado do painel):
    os dois pegariam o mesmo vídeo da fonte. O pedido do Rafael é como o Enviar 1 Agora 📤 (as regras do assistente
    dele): o vídeo vai ao privado, com o Postei ✅, e o mesmo vídeo ao grupo, em resposta ao pedido (P281 1).
    """
    amigo = {"id": pedido["id"], "mencao": pedido["mencao"], "grupo": config["grupo"],
             "responder_a": pedido.get("mensagem"), "tom": pedido.get("tom") or "",
             "escolhas": dict(pedido.get("escolhas") or {})}
    reiniciado = bool(pedido.get("comecou_em"))
    if reiniciado:
        # O reinício do robô (um deploy, uma queda) cortou este pedido no meio: ele avisa que voltou a ser preparado.
        await _editar_a_espera(config, pedido, REINICIADO.format(mencao=pedido["mencao"]))
        registro_processos.registrar("shopee_video", PROCESSO_DO_PEDIDO, "retomado depois do reinício", ok=None)
    anotar_no_pedido(pedido["chave"], comecou_em=time.time())
    comeco = time.monotonic()
    async with painel._envio:
        try:
            config_do_painel = painel.ler_config()
            if do_rafael(pedido["id"]):
                resultado = await assistente.preparar_e_enviar(bot_instance, ADMIN_ID, fonte=config_do_painel["fonte"],
                                                               cobrindo=painel.cobrindo_o_robo(config_do_painel),
                                                               no_grupo=amigo)
            else:
                resultado = await assistente.preparar_para_o_amigo(bot_instance, ADMIN_ID, amigo,
                                                                   fonte=config_do_painel["fonte"])
        except Exception as e:
            logger.error(f"❌ [Grupo dos Amigos] Erro ao preparar o vídeo: {type(e).__name__}")
            resultado = ""
    if resultado in (assistente.MANDADO_AO_AMIGO, assistente.MANDADO_NO_PRIVADO, assistente.ESPERANDO_O_CLAUDE):
        # O vídeo do pedido do Rafael que espera a edição do Claude (P434 1) sai da fila: ele chega pelo
        # espera_do_claude, em resposta ao pedido, e o aviso da espera já foi ao grupo. O do amigo vai na hora, com a
        # edição do robô, e a do Claude vem depois, como a 2ª versão (P438 1).
        try:
            anotar_preparo(time.monotonic() - comeco, do_rafael(pedido["id"]))
            atual = next((p for p in ler()["fila"] if p["chave"] == pedido["chave"]), pedido)
            if (reiniciado or atual.get("atraso_avisado")) and resultado != assistente.ESPERANDO_O_CLAUDE:
                # A mensagem de espera que avisou do atraso ou do reinício diz que o vídeo chegou.
                await _editar_a_espera(config, pedido, PRONTO.format(mencao=pedido["mencao"]))
        except Exception as e:
            logger.warning(f"⚠️ [Grupo dos Amigos] O fim do pedido não foi anotado: {type(e).__name__}")
        logger.info("👥 [Grupo dos Amigos] Vídeo mandado no grupo.")
        return
    sem_video = resultado == assistente.SEM_VIDEO_PARA_O_AMIGO or resultado.startswith(assistente.SEM_VIDEO_NO_ENVIO)
    await _responder(config, pedido, SEM_VIDEO if sem_video else NAO_SAIU)


async def _responder(config, pedido, texto):
    """A resposta ao pedido no grupo (o sem vídeo ou o erro), em resposta à mensagem de espera."""
    try:
        await bot_instance.send_message(config["grupo"], texto.format(mencao=pedido["mencao"]), parse_mode="HTML",
                                        reply_parameters=assistente._em_resposta_a(pedido.get("mensagem")))
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] A resposta do pedido não saiu: {type(e).__name__}")


async def _editar_a_espera(config, pedido, texto):
    """A mensagem de espera do pedido com outro texto; sem ela (o aviso do pedido não saiu), nada."""
    if not pedido.get("mensagem"):
        return False
    try:
        await bot_instance.edit_message_text(texto, chat_id=config["grupo"], message_id=pedido["mensagem"],
                                             parse_mode="HTML")
        return True
    except Exception as e:
        logger.warning(f"⚠️ [Grupo dos Amigos] A mensagem de espera não mudou: {type(e).__name__}")
        return False


def _segundos_do_pedido(pedido, agora):
    """Há quantos segundos o pedido foi feito (pela hora guardada); None sem ela."""
    if pedido.get("pedido_ts"):
        return agora - float(pedido["pedido_ts"])
    try:
        feito = datetime.strptime(pedido.get("pedido_em") or "", "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
    except ValueError:
        return None
    return agora - feito.timestamp()


async def avisar_os_atrasados(agora=None):
    """
    A volta de cada minuto da fila: o pedido que passou do tempo prometido na mensagem de espera ganha nela o aviso do
    atraso, com há quanto tempo foi feito e onde está (sendo preparado ou o lugar na fila), e o aviso se renova a cada
    ATUALIZACAO_DO_ATRASO (P368 1). Devolve quantos avisou.
    """
    momento = time.time() if agora is None else agora
    config = ler()
    if not config["grupo"]:
        return 0
    avisados = 0
    for posicao, pedido in enumerate(config["fila"], 1):
        passados = _segundos_do_pedido(pedido, momento)
        if not pedido.get("mensagem") or not pedido.get("prometido") or passados is None:
            continue
        if passados < float(pedido["prometido"]) * 60:
            continue
        ultimo = float(pedido.get("atraso_avisado") or 0)
        if ultimo and momento - ultimo < ATUALIZACAO_DO_ATRASO:
            continue
        onde = EM_PREPARO if posicao == 1 else NA_FILA.format(posicao=posicao)
        texto = ATRASADO.format(mencao=pedido["mencao"], minutos=pedido["prometido"], passados=int(passados // 60),
                                onde=onde)
        mudou = await _editar_a_espera(config, pedido, texto)
        anotar_no_pedido(pedido["chave"], atraso_avisado=momento)
        if not ultimo:
            registro_processos.registrar("shopee_video", PROCESSO_DO_PEDIDO, "atrasado: aviso na mensagem de espera",
                                         "" if mudou else "a mensagem não mudou", ok=None)
        avisados += 1
    return avisados


# --- O painel (Shopee Vídeo 🎬 → Grupo dos Amigos 👥) ---

def _admin(message):
    return message.from_user is not None and message.from_user.id == ADMIN_ID


def texto_do_painel(config, agora=None):
    if not config["grupo"]:
        status = "⚠️ <b>Sem grupo</b> (mande /amigos no grupo dos amigos)"
    elif config["ligado"]:
        status = "▶️ <b>Ligado</b>"
    else:
        status = "⏸️ <b>Desligado</b> (o botão do grupo avisa que os pedidos estão pausados, e a fila espera)"
    grupo = (links_grupos.nome_clicavel(config["titulo"] or "o grupo", config["grupo"]) if config["grupo"]
             else "nenhum")
    hoje, total = assistente.enviados_aos_amigos(agora)
    nomes = [html.escape(dados.get("nome") or ident) for ident, dados in config["liberados"].items()]
    liberados = "\n".join(f"{n}. {nome}" for n, nome in enumerate(nomes, 1)) or "ninguém ainda"
    return (
        f"👥 <b>{painel.BOTAO_GRUPO_DOS_AMIGOS}</b>\n"
        f"Os amigos que você libera pedem, no grupo, um vídeo pronto para postar na Shopee Vídeo deles: cada toque em "
        f"{BOTAO_QUERO} é um pedido, e eu faço um de cada vez, na ordem, com um vídeo da sua Fonte dos Vídeos, editado "
        "como os do assistente. Nenhum vídeo vai a duas pessoas (nem a você), e o produto que um amigo já recebeu não "
        "volta para ele. O seu robô e o assistente continuam como estão. Você também pode pedir pelo botão, sem se "
        "liberar: o seu vídeo é preparado como o Enviar 1 Agora 📤 e vai ao seu privado, com o Postei ✅, e ao "
        "grupo. A mensagem de cada pedido diz em quanto tempo o vídeo fica pronto. O link do produto nos passos do "
        "grupo é o seu link de afiliado: a compra de quem o abre, nos 7 dias da Shopee, dá a comissão a você.\n\n"
        f"Status: {status}\n"
        f"💬 Grupo: {grupo}\n"
        f"⏳ Pedidos na fila: <b>{len(config['fila'])}</b>\n"
        f"📤 Vídeos mandados no grupo: hoje <b>{hoje}</b>, no total <b>{total}</b>\n"
        f"🙋 Esperando a liberação: <b>{len(pendentes(config))}</b>\n"
        f"✅ Liberados ({len(nomes)}):\n{liberados}\n\n"
        "<b>O que cada botão faz</b>\n"
        f"▶️ <b>{BOTAO_LIGAR}</b> / ⏸️ <b>{BOTAO_DESLIGAR}</b>: volta a atender ou pausa os pedidos do grupo.\n"
        f"✅ <b>{BOTAO_LIBERAR_AMIGOS}</b>: um botão com o nome de cada um que tocou em {BOTAO_QUERO} e ainda não "
        "foi liberado; o toque no nome libera, ele sai da lista, e o ⛔ dele sai do grupo. O aviso de cada um no "
        f"privado, com o {BOTAO_LIBERAR}, continua.\n"
        f"➖ <b>{BOTAO_TIRAR}</b>: escolha quem não pode mais pedir (os pedidos dele na fila saem).\n"
        f"🔙 <b>{painel.BOTAO_VOLTAR}</b>: volta à tela da Shopee Vídeo.\n\n"
        "Para pôr o botão no grupo: mande /amigos lá (o bot precisa ser administrador, com a permissão de fixar "
        "mensagens). Depois do 1º, o /amigos fica no menu do grupo (o / ao lado de onde se escreve), visível só para "
        "você."
    )


def rotulo_liberar(config):
    """O botão do painel, com quantos esperam a liberação."""
    esperando = len(pendentes(config))
    return f"{BOTAO_LIBERAR_AMIGOS} ({esperando})" if esperando else BOTAO_LIBERAR_AMIGOS


def teclado_do_painel(config):
    liga = BOTAO_DESLIGAR if config["ligado"] else BOTAO_LIGAR
    return montar_teclado([
        [KeyboardButton(text=liga), KeyboardButton(text=rotulo_liberar(config))],
        [KeyboardButton(text=BOTAO_TIRAR), KeyboardButton(text=painel.BOTAO_VOLTAR)],
    ])


async def mostrar_painel(message: types.Message, state: FSMContext):
    await state.set_state(AmigosFluxo.menu)
    config = ler()
    await message.answer(texto_do_painel(config), parse_mode="HTML", reply_markup=teclado_do_painel(config),
                         disable_web_page_preview=True)


@router.message(F.text == painel.BOTAO_GRUPO_DOS_AMIGOS, StateFilter("*"))
async def grupo_dos_amigos_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_painel(message, state)


@router.message(F.text.in_([BOTAO_LIGAR, BOTAO_DESLIGAR]), StateFilter("*"))
async def ligar_ou_desligar(message: types.Message, state: FSMContext):
    if not _admin(message): return
    ligado = message.text == BOTAO_LIGAR
    if ligado and not ler()["grupo"]:
        await message.answer("⚠️ Ainda não há grupo: mande /amigos no grupo dos amigos (o bot precisa ser "
                             "administrador dele).")
        await mostrar_painel(message, state)
        return

    def alterar(dados):
        dados["ligado"] = ligado
    _alterar(alterar)
    registro_processos.registrar("shopee_video", PROCESSO_DO_PAINEL, "ligado" if ligado else "desligado", ok=True)
    await message.answer("▶️ Grupo dos Amigos <b>ligado</b>: os pedidos voltam a ser atendidos." if ligado else
                         "⏸️ Grupo dos Amigos <b>desligado</b>: o botão do grupo avisa que os pedidos estão pausados, "
                         "e a fila espera você ligar de novo.", parse_mode="HTML")
    if ligado:
        _atender_logo()
    await mostrar_painel(message, state)


def teclado_tirar(config):
    nomes = [dados.get("nome") or ident for ident, dados in config["liberados"].items()]
    linhas = [[KeyboardButton(text=f"{n}. {nome}"[:60])] for n, nome in enumerate(nomes, 1)]
    return montar_teclado(linhas + [[KeyboardButton(text="Cancelar ❌")]])


@router.message(F.text == BOTAO_TIRAR, StateFilter("*"))
async def pedir_quem_tirar(message: types.Message, state: FSMContext):
    if not _admin(message): return
    config = ler()
    if not config["liberados"]:
        await message.answer("Ninguém está liberado ainda.")
        await mostrar_painel(message, state)
        return
    await state.set_state(AmigosFluxo.tirando)
    await message.answer("➖ Quem não pode mais pedir vídeos? Toque no nome.", reply_markup=teclado_tirar(config))


@router.message(AmigosFluxo.tirando)
async def tirar_amigo(message: types.Message, state: FSMContext):
    if not _admin(message): return
    config = ler()
    numero = (message.text or "").split(".", 1)[0].strip()
    idents = list(config["liberados"])
    if not numero.isdigit() or not 1 <= int(numero) <= len(idents):
        await message.answer("Toque num dos nomes ou em Cancelar ❌.", reply_markup=teclado_tirar(config))
        return
    nome = tirar(idents[int(numero) - 1])
    registro_processos.registrar("shopee_video", PROCESSO_DO_PAINEL, "tirado", ok=True)
    await message.answer(f"➖ {html.escape(nome)} não pode mais pedir vídeos (os pedidos dele na fila saíram).",
                         parse_mode="HTML")
    await mostrar_painel(message, state)


# --- Liberar Amigos ✅ (P279 1) ---

def _botoes_dos_pendentes(config):
    """{texto do botão: id} de quem espera a liberação, numerados (dois nomes iguais ficam em botões diferentes)."""
    return {f"{n}. {nome}"[:60]: ident for n, (ident, nome) in enumerate(pendentes(config).items(), 1)}


def teclado_liberar(config):
    linhas = [[KeyboardButton(text=texto)] for texto in _botoes_dos_pendentes(config)]
    return montar_teclado(linhas + [[KeyboardButton(text=BOTAO_VOLTAR_AMIGOS)]])


@router.message(F.text.startswith(BOTAO_LIBERAR_AMIGOS), StateFilter("*"))
async def pedir_quem_liberar(message: types.Message, state: FSMContext):
    if not _admin(message): return
    config = ler()
    if not pendentes(config):
        await message.answer(f"Ninguém esperando a liberação agora. Quando alguém tocar em {BOTAO_QUERO} sem estar "
                             "liberado, o nome aparece aqui.")
        await mostrar_painel(message, state)
        return
    await state.set_state(AmigosFluxo.liberando)
    await message.answer("✅ Quem pode pedir vídeos? Toque no nome: ele é liberado e sai da lista.",
                         reply_markup=teclado_liberar(config))


@router.message(F.text == BOTAO_VOLTAR_AMIGOS, StateFilter("*"))
async def voltar_ao_grupo_dos_amigos(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await mostrar_painel(message, state)


@router.message(AmigosFluxo.liberando)
async def liberar_da_lista(message: types.Message, state: FSMContext):
    """
    O toque num nome do Liberar Amigos ✅: libera (o ⛔ dele sai do grupo, P282 1), e a lista volta sem ele (vazia,
    volta ao painel).
    """
    if not _admin(message): return
    config = ler()
    ident = _botoes_dos_pendentes(config).get(message.text or "")
    if ident is None:
        await message.answer(f"Toque num dos nomes ou em {BOTAO_VOLTAR_AMIGOS}.", reply_markup=teclado_liberar(config))
        return
    avisos = avisos_no_grupo(ident)
    novo, nome = liberar(ident)
    registro_processos.registrar("shopee_video", PROCESSO_DO_PAINEL, "liberado" if novo else "já liberado",
                                 "pelo painel", ok=True)
    await apagar_os_avisos(avisos)
    await message.answer(f"✅ <b>Liberado:</b> {html.escape(nome)} já pode pedir vídeos no grupo.", parse_mode="HTML")
    config = ler()
    if pendentes(config):
        await message.answer("Quem mais? Toque no nome.", reply_markup=teclado_liberar(config))
        return
    await message.answer("Ninguém mais esperando a liberação.")
    await mostrar_painel(message, state)
