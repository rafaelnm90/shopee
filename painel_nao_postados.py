"""
Não Postados 📼 (Shopee Vídeo 🎬 → Modo Assistente 📲): os vídeos que o bot já mandou ao Rafael e ele ainda não postou voltam ao
privado, com os passos de hoje, do que paga e vende mais para o que menos.

O nao_postados acha cada um na conversa e baixa o vídeo; o que a conversa já apagou ele traz cru do grupo de onde veio, e aqui ele é
editado de novo (assistente.refazer_este). Aqui ficam a tela, a conferência (o anúncio de agora, a festa que passou, o produto postado há
pouco, dois vídeos do mesmo produto, o que já está no Perfil) e o envio, um por vez, na tarefa.

O Claude também abre um pedido (avisar.yml, acao=nao-postados: painel_nao_postados.py claude levantar) que fica seguro até ele olhar cada
vídeo: as folhas e os textos vão num caso (casos_robo), e ele devolve o que vai, o que fica de lado, o texto que mudou e o vídeo que ele
refez (o mudanca_*.mp4 do pacote dos editados), cifrado (rotinas.py cifrar): {"mandar": [chaves] ou "todos", "de_lado": {chave: porquê},
"textos": {chave: {"titulo", "comentario", "nome", "narrado", "feito_por_ia", "nota", "frase"}}, "refeitos": {chave: arquivo},
"de_novo": [chaves], "e_o_mesmo": [chaves]}. A "frase" é a do começo de quem passa de novo pela edição, no lugar da que a IA escreveria. O
"de_novo" vale também para o que já foi e ele ainda não postou, quando o Claude vê depois um defeito nele: a
versão certa vai com uma nota. Com "mais:N", os N seguintes do mesmo pedido são trazidos e editados, para ele olhar num caso novo. O que a IA
disse ser de outro produto vai ao caso com os quadros, a foto do anúncio e o que ela viu: quando ela errou, o "e_o_mesmo" o traz de volta
se os quadros não mostram nada diferente da foto (assistente._desempate), menos com os pontos da suspensão, em que a dúvida dela decide.

Usado por: bot_mestre (router e tarefa) e avisar.yml. Pedido do Rafael (25/12/2026): DECISOES.md, Shopee Vídeo.
"""
import asyncio
import json
import logging
import os
import re
import shutil
import sys
from collections import Counter
from datetime import datetime, timedelta

from aiogram import F, Router, types
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import FSInputFile, InlineKeyboardButton, KeyboardButton

import api_shopee
import apelacoes_shopee_video as apelacoes
import assistente_shopee_video as assistente
import casos_robo
import edicao_video
import mudancas_rafael
import nao_postados
import painel_shopee_video as painel
import registro_processos
import reposicao_shopee_video as reposicao
import robo_shopee_video as robo
import videos
import videos_dos_campeoes
import visualizacoes_shopee_video as visualizacoes
from nao_postados import ACHADO, BAIXADO, BAIXAR, CRU, DE_LADO, FORA, LIBERADO, MANDADO, NA_FILA, NOS_GRUPOS, PROCURAR
from painel_shopee_video import BOTAO_NAO_POSTADOS
from teclados import montar_teclado

logger = logging.getLogger("Painel_Nao_Postados")

router = Router()
bot_instance = None

PROCESSO = "vídeos não postados: envio"
SEGUNDOS_DA_TAREFA = 20
# Os vídeos de antes disto são de quando o Postei ✅ ainda não existia (P156 1): não há como saber quais ele postou.
DESDE_O_POSTEI = "2026-11-05"
DIAS = 60                                   # o mais velho que isto tem a edição e o preço de outra época
QUANTOS = {"Mandar 5 📼": 5, "Mandar 10 📼": 10, "Mandar Todos 📼": 0}
CALLBACK_DE_LADO, BOTAO_DE_LADO = "nao_postados:lado:", "Não quero este ❌"
# Por que um vídeo fica de fora, nas palavras do resumo ("3 já estão no seu Perfil").
NO_PERFIL, SEM_ANUNCIO = "já no Perfil", "sem o anúncio"
DA_FESTA, POSTADO_HA_POUCO, MESMO_PRODUTO = "da festa que passou", "produto postado há pouco", "mesmo produto de outro"
DITO = {NO_PERFIL: ("já está no seu Perfil", "já estão no seu Perfil"),
        SEM_ANUNCIO: ("é de um anúncio que saiu da Shopee", "são de anúncios que saíram da Shopee"),
        DA_FESTA: ("só servia para a festa que passou", "só serviam para a festa que passou"),
        POSTADO_HA_POUCO: ("é de um produto que você postou há menos de 7 dias", "são de produtos que você postou há menos de 7 dias"),
        MESMO_PRODUTO: ("é do mesmo produto de outro que foi agora: volta no próximo pedido",
                        "são do mesmo produto de outro que foi agora: voltam no próximo pedido"),
        nao_postados.SEM_NA_CONVERSA: ("não está mais na nossa conversa", "não estão mais na nossa conversa"),
        nao_postados.SEM_O_ARQUIVO: ("não baixou da nossa conversa", "não baixaram da nossa conversa"),
        nao_postados.SEM_NOS_GRUPOS: ("já saiu da nossa conversa e do grupo de onde veio",
                                      "já saíram da nossa conversa e do grupo de onde vieram"),
        assistente.VIOLACAO: ("pode ir contra as regras da Shopee", "podem ir contra as regras da Shopee"),
        assistente.COM_LOGO: ("traz o logo de uma loja ou o @ de outra pessoa", "trazem o logo de uma loja ou o @ de outra pessoa"),
        assistente.OUTRO_PRODUTO: ("mostra outro produto, e não o do link", "mostram outro produto, e não o do link"),
        assistente.SEM_BEBIDA: ("mostra bebida alcoólica", "mostram bebida alcoólica")}
# A conta principal lê a conversa em 1 ou 2 min; o divulgacao_canal parado não segura o pedido para sempre.
ESPERA_DA_CONTA = timedelta(minutes=20)
VALIDADE = timedelta(days=4)
QUEDAS, VEZES_SEM_A_IA = 5, 3
_sem_a_ia = Counter()                       # {chave: quantas vezes a IA não respondeu para o vídeo editado de novo}
# O que só valia no dia em que o vídeo foi mandado: o cupom do vídeo e as festas do fim do ano.
JA_PASSOU = re.compile(r"\bcupo[mn]s?\b|frete gr[áa]tis|\bnatal|natalin|papai noel|amigo secreto|black ?friday", re.IGNORECASE)
_HASHTAG_QUE_PASSOU = re.compile(r"cupo[mn]|natal(?!ia)|papainoel|amigosecreto|blackfriday", re.IGNORECASE)
_ENTRE_FRASES = re.compile(r"(?<=[.!?])\s+|(?<=[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F])\s+(?=[^\W\d_])")
# O que o banco guarda do vídeo que volta, para a próxima vez (assistente.para_voltar).
OS_TEXTOS = ("titulo", "comentario", "link", "nomes", "produtos", "narrado", "feito_por_ia", "mudo")
_vez = asyncio.Lock()


def configurar_dependencias(bot, scheduler):
    global bot_instance
    bot_instance = bot
    scheduler.add_job(tarefa, "interval", seconds=SEGUNDOS_DA_TAREFA, id="nao_postados", replace_existing=True, max_instances=1,
                      coalesce=True)


def _agora(agora=None):
    return agora or datetime.now(nao_postados.fuso_horario)


def os_mandados(agora=None):
    """Os vídeos mandados sem o Postei ✅ (assistente.sem_postei), do Postei ✅ para cá e nos últimos DIAS."""
    desde = max(DESDE_O_POSTEI, (_agora(agora) - timedelta(days=DIAS)).strftime("%Y-%m-%d"))
    return assistente.sem_postei(desde)


def _pedir(quantos=0, segurar=False):
    """Abre o pedido com os mandados e o que o banco guarda de cada um (nao_postados.pedir)."""
    mandados = os_mandados()
    return nao_postados.pedir(mandados, quantos, segurar=segurar,
                              guardados=assistente.guardados_dos_mandados(mandado[0] for mandado in mandados))


# --- A tela ---

def linha_dos_pontos(agora=None):
    """O cuidado com os pontos da Saúde: quantos por dia até eles zerarem; "" de 0 a 3 pontos."""
    pontos, config = apelacoes.pontos_de_agora(agora=agora), painel.ler_config()
    if not apelacoes.degrau_dos_pontos(pontos):
        return ""
    _de, ate, _teto = apelacoes.faixa_pelos_pontos(config["limite_min"], config["limite_max"], pontos)
    faltam = next((f", e com {limite} a Shopee para a conta por {dias} dias" for limite, dias in sorted(
        (limite, dias) for limite, dias in apelacoes.BANIMENTOS if limite > pontos and dias)), "")
    por_dia = f"poste até <b>{ate} por dia</b>, contando os do horário, com umas horas entre um e outro" if ate else "não poste nenhum"
    return (f"\n\n⚠️ Você está com <b>{pontos} pontos</b>{faltam}. Eles zeram em <b>{apelacoes.quando_zeram(agora)}</b>: até lá, "
            f"{por_dia}. Depois, pode aumentar.")


def _videos(quantos):
    return f"{quantos} vídeo{'' if quantos == 1 else 's'}"


def texto_da_tela(quantos, agora=None):
    return ("📼 <b>Não Postados</b>\n\n"
            + (f"Já te mandei <b>{_videos(quantos)}</b> que você ainda não postou. Eu mando de novo aqui, com o preço, o título e os "
               "passos de hoje, do que paga e vende mais para o que menos.\n\n"
               "Ficam de fora os que já estão no seu Perfil e os de anúncio que saiu da Shopee. O que você não quiser, toque em "
               f"<b>{BOTAO_DE_LADO}</b>, e ele não volta mais." if quantos else
               "Não há nenhum vídeo mandado esperando você postar.")
            + (linha_dos_pontos(agora) if quantos else ""))


def teclado_da_tela(quantos):
    botoes = [KeyboardButton(text=texto) for texto in QUANTOS]
    return montar_teclado(([botoes[:2], botoes[2:]] if quantos else []) + [[KeyboardButton(text="Cancelar ❌")]])


@router.message(F.text == BOTAO_NAO_POSTADOS, StateFilter("*"))
async def mostrar(message: types.Message, state: FSMContext):
    if not painel._admin(message): return
    if nao_postados.pedido():
        await message.answer(_andamento())
        return
    quantos = len(os_mandados())
    await message.answer(texto_da_tela(quantos), parse_mode="HTML", reply_markup=teclado_da_tela(quantos))
    await state.set_state(painel.ShopeeVideoFluxo.escolhendo_os_nao_postados)


def _andamento():
    esperam = len(nao_postados.na_lista(PROCURAR, ACHADO, BAIXAR, NOS_GRUPOS, CRU, BAIXADO, LIBERADO))
    return f"📼 Os vídeos que você ainda não postou já estão vindo: {esperam} na fila. Chegam um por vez, aqui mesmo."


@router.message(F.text.in_(list(QUANTOS)), StateFilter("*"))
async def mandar_de_novo(message: types.Message, state: FSMContext):
    if not painel._admin(message): return
    entraram = _pedir(QUANTOS[message.text])
    if entraram is None:
        await message.answer(_andamento())
    elif entraram:
        logger.info("📼 Shopee Vídeo: vídeos não postados pedidos de novo.")
        await message.answer("📼 Pedido anotado. Procuro cada um na nossa conversa, confiro o anúncio de hoje, e o primeiro chega "
                             "em uns 3 min. O que a conversa já apagou eu busco de novo no grupo de onde veio e refaço com a edição "
                             "de hoje: uns 4 min cada um.")
    else:
        await message.answer("📼 Os que faltam eu já te mandei de novo nesta semana. Eles voltam a aparecer aqui depois de "
                             f"{nao_postados.DIAS_ATE_VOLTAR} dias.")
    await painel.mostrar_assistente(message, state)


@router.callback_query(F.data.startswith(CALLBACK_DE_LADO))
async def deixar_de_lado(callback: types.CallbackQuery):
    if callback.from_user is None or callback.from_user.id != painel.ADMIN_ID:
        return
    chave = callback.data[len(CALLBACK_DE_LADO):]
    ficou = assistente.trocar(chave)
    for video in nao_postados.na_lista():
        if video["chave"] == chave:
            nao_postados.mudar(video["id_unico"], estado=DE_LADO)
    await callback.answer("Ficou de lado: este não volta mais." if ficou else "Este vídeo já estava de lado ou marcado como postado.")
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass


# --- A conferência e a ordem ---

async def _o_anuncio_de_hoje(video):
    """(o produto do link com o preço e a comissão de agora, ou None; se o anúncio saiu da Shopee)."""
    if not video["passos"].get("link"):
        # O que saiu da conversa: o anúncio, pelo número do produto. Sem ele, não há com que editar o vídeo de novo.
        anuncio = await api_shopee.anuncio_do_item(video["item"])
        video["passos"]["link"] = (anuncio or {}).get("link") or ""
    link = video["passos"].get("link") or ""
    produtos, _destino = await assistente.produtos_do_link(link) if link else ([], "")
    if produtos:
        return produtos[0], False
    # O link de vídeo (Ver Produtos) não diz o produto, e a API pode só não ter respondido: só o sumido de verdade fica de fora.
    return None, bool(video["item"] and await asyncio.to_thread(reposicao.anuncio_sumiu, video["item"]))


async def conferir(lista, agora=None):
    """
    Confere os vídeos achados: cada um fica na fila, com os passos de hoje e o lugar dele (o que paga e vende mais antes, como na
    escolha de todo dia: robo.na_ordem_da_escolha), ou de fora, com o porquê.
    """
    opcoes, sem_oferta = [], []
    for posicao, video in enumerate(sorted(lista, key=lambda video: video["enviado_em"], reverse=True), 1):
        produto, sumiu = await _o_anuncio_de_hoje(video)
        if sumiu or not produto and not video["passos"].get("titulo"):
            nao_postados.mudar(video["id_unico"], estado=FORA, porque=SEM_ANUNCIO)
        elif produto:
            video["passos"]["hoje"] = produto
            opcoes.append(robo.para_a_escolha(video, produto, posicao))
        else:
            sem_oferta.append(video)
    if opcoes:
        opcoes, _epoca = await asyncio.to_thread(robo.com_os_bonus, opcoes, agora)
    presos, vistos, ordem = await asyncio.to_thread(assistente.produtos_ja_postados, agora), set(), []
    for opcao in sorted(opcoes, key=lambda opcao: opcao["posicao"]):
        porque = (DA_FESTA if opcao.get("passou") else POSTADO_HA_POUCO if opcao["item"] in presos
                  else MESMO_PRODUTO if opcao["item"] and opcao["item"] in vistos else "")
        if porque:
            nao_postados.mudar(opcao["video"]["id_unico"], estado=FORA, porque=porque)
            continue
        vistos.add(opcao["item"])
        ordem.append(opcao)
    ordem = robo.na_ordem_da_escolha(ordem)
    fila = [dict(opcao["video"], passos=dict(opcao["video"]["passos"], hoje=dict(
        opcao["video"]["passos"]["hoje"], valor=opcao["valor"], destaques=opcao.get("destaques")))) for opcao in ordem] + sem_oferta
    for lugar, video in enumerate(fila):
        nao_postados.mudar(video["id_unico"], estado=NA_FILA, pontos=len(fila) - lugar, passos=video["passos"])
    return len(fila)


def _versao_que_vai(video, atual):
    """(o arquivo, a marca da capa): o que o Claude refez; a 2ª versão, com a mesma capa, quando ela veio; ou a 1ª."""
    primeira = nao_postados.arquivo(video["chave"])
    marca, perto = visualizacoes.marca_do_video(primeira), []
    for segunda in () if video["passos"].get("refeito") else nao_postados.segundas_de(video, atual):
        outra = visualizacoes.marca_do_video(segunda) if marca and os.path.exists(segunda) else ""
        if outra and visualizacoes.diferenca(marca, outra) <= visualizacoes.MARCA_PARECIDA:
            perto.append((visualizacoes.diferenca(marca, outra), segunda, outra))
    return min(perto)[1:] if perto else (primeira, marca)


def _ja_no_perfil(video, marca):
    """Se o vídeo já está no Perfil dele, pela capa (visualizacoes.achar_o_postado): conta como postado dali em diante."""
    achado = visualizacoes.achar_o_postado(video["id_unico"], marca, video["enviado_em"], robo.marcas_dos_posts())
    if achado:
        assistente.anotar_na_grade({video["id_unico"]: (achado["vistas"], achado["no_ar"])}, achado["em"])
    return bool(achado)


# --- Os passos de hoje ---

def sem_o_que_passou(texto):
    """O texto sem as frases e as hashtags do cupom daquele dia e das festas que passaram; o mesmo texto, se não sobra nada."""
    palavras = [palavra for palavra in (texto or "").split() if not (palavra.startswith("#") and _HASHTAG_QUE_PASSOU.search(palavra))]
    frases = [frase for frase in _ENTRE_FRASES.split(" ".join(palavras)) if not JA_PASSOU.search(re.sub(r"#\S+", "", frase))]
    limpo = " ".join(frases).strip()
    return limpo if re.search(r"[^\W\d_]{3}", re.sub(r"#\S+", "", limpo)) else texto or ""


def os_passos(video, agora=None):
    """(a mensagem, os botões) do vídeo que volta: os textos de antes, sem o que já passou, com o anúncio de hoje."""
    passos = video["passos"]
    hoje = passos.get("hoje") or {}
    produtos = [hoje] if hoje else passos.get("produtos") or []
    textos = {"titulo": sem_o_que_passou(passos["titulo"]), "comentario": sem_o_que_passou(passos["comentario"]),
              "feito_por_ia": passos.get("feito_por_ia")}
    nomes = {produtos[0]["nome"]: passos["nomes"][0]} if produtos and passos.get("nomes") else {}
    mandado = datetime.strptime(video["enviado_em"], nao_postados.FORMATO)
    escolha = {"de_volta": mandado.strftime("%d/%m"), "valor": hoje.get("valor") or 0, "vendas": hoje.get("vendas"),
               "nota": hoje.get("nota"), "destaques": hoje.get("destaques"),
               "ja_vendeu": videos_dos_campeoes.ja_vendeu(video["id_unico"])}
    texto = assistente.montar_mensagem(textos, produtos, passos["link"], passos.get("mudo"), nomes=nomes,
                                       narrado=passos.get("narrado"), escolha=escolha, id_unico=video["id_unico"])
    de_lado = InlineKeyboardButton(text=BOTAO_DE_LADO, callback_data=f"{CALLBACK_DE_LADO}{video['chave']}")
    botoes = assistente.botoes_da_postagem(assistente.o_que_os_botoes_levam(textos, produtos, passos["link"], nomes),
                                           video["id_unico"], no_lugar_do_outro=de_lado)
    return texto.replace(assistente.BOTAO_OUTRO, BOTAO_DE_LADO) + assistente.nota_do_claude(passos.get("nota")), botoes


# --- O envio ---

async def tarefa(agora=None):
    """Um passo do pedido da vez. O que cai é tentado de novo na volta seguinte, até QUEDAS seguidas."""
    atual = nao_postados.pedido()
    if not atual or _vez.locked():
        return
    async with _vez:
        try:
            await _um_passo(atual, _agora(agora))
        except Exception as erro:
            quedas = (atual.get("quedas") or 0) + 1
            logger.warning(f"⚠️ [Não postados] O pedido parou no meio ({quedas}ª vez): {type(erro).__name__}")
            nao_postados.mudar_o_pedido(quedas=quedas)
            if quedas >= QUEDAS:
                await _desistir(f"parou no meio ({type(erro).__name__})")


async def _um_passo(atual, agora):
    """Conferir o que a conta achou, pôr os da vez para baixar, mandar o próximo ou fechar."""
    idade = agora.replace(tzinfo=None) - datetime.strptime(atual["em"], nao_postados.FORMATO)
    if idade > VALIDADE:
        return await _acabar(atual)
    if nao_postados.na_lista(PROCURAR):
        if idade > ESPERA_DA_CONTA:
            await _desistir("a conta não leu a conversa")
        return
    achados = nao_postados.na_lista(ACHADO)
    if achados:
        na_fila = await conferir(achados, agora)
        _os_da_vez(atual["quantos"] or na_fila)
        return
    a_caminho = nao_postados.na_lista(BAIXAR, NOS_GRUPOS, CRU)
    if atual["segurar"] and not atual.get("caso") and not a_caminho:
        await _baixar_os_do_telegram()
        await asyncio.to_thread(_guardar_o_caso, atual)
        return
    prontos = nao_postados.na_lista(LIBERADO, *(() if atual["segurar"] else (BAIXADO,)))
    crus = nao_postados.na_lista(CRU)
    if (prontos or crus) and not painel._envio.locked():
        async with painel._envio:
            await (_mandar(prontos[0], atual, agora) if prontos else _editar_de_novo(crus[0], agora))
    elif not a_caminho and not nao_postados.na_lista(BAIXADO, LIBERADO, *((NA_FILA,) if atual["segurar"] else ())):
        await _acabar(atual)


def _os_da_vez(quantos):
    """Os primeiros da fila vão adiante: o que tem o arquivo do Telegram já está pronto; o da conversa baixa; o resto vem do grupo."""
    for video in nao_postados.na_lista(NA_FILA)[:quantos]:
        nao_postados.mudar(video["id_unico"], estado=BAIXADO if video["passos"].get("arquivo_tg") else BAIXAR if video["msg"]
                           else NOS_GRUPOS)


async def _editar_de_novo(video, agora):
    """O vídeo cru que veio do grupo ganha a edição e os textos de hoje (assistente.refazer_este); o que não sai fica de fora."""
    cru = nao_postados.arquivo_cru(video["chave"])
    resultado, textos = await assistente.refazer_este(bot_instance, painel.ADMIN_ID, video, cru, nao_postados.arquivo(video["chave"]),
                                                      agora)
    if resultado == assistente.SEM_TEXTO_DA_IA and _sem_a_ia[video["chave"]] < VEZES_SEM_A_IA:
        # A IA que não respondeu agora responde daqui a pouco: o vídeo cru espera.
        _sem_a_ia[video["chave"]] += 1
        return
    if resultado == assistente.DE_VOLTA:
        nao_postados.mudar(video["id_unico"], estado=BAIXADO, passos=dict(video["passos"], **textos, refeito=True))
    else:
        if resultado == assistente.OUTRO_PRODUTO:
            await asyncio.to_thread(videos.folha_de_quadros, cru, nao_postados.folha_da_recusa(video["chave"]))
        nao_postados.mudar(video["id_unico"], estado=FORA, porque=resultado, passos=dict(video["passos"], **textos))
    if os.path.exists(cru):
        os.remove(cru)
    registro_processos.registrar("shopee_video", PROCESSO, "editado de novo" if resultado == assistente.DE_VOLTA else "não editado",
                                 "" if resultado == assistente.DE_VOLTA else resultado, ok=resultado == assistente.DE_VOLTA or None)


async def _desistir(porque):
    registro_processos.registrar("shopee_video", PROCESSO, "não deu", porque, ok=False)
    nao_postados.fechar()
    await _dizer("😕 Não consegui buscar agora os vídeos que você não postou. Tente de novo mais tarde em "
                 f"<b>{BOTAO_NAO_POSTADOS}</b>.")


async def _dizer(texto, **mais):
    return await bot_instance.send_message(painel.ADMIN_ID, texto, parse_mode="HTML", **mais)


async def _mandar(video, atual, agora):
    # O que tem o arquivo do Telegram vai por ele, sem baixar nem subir; o que o Claude refez vai pelo arquivo novo.
    do_telegram = "" if video["passos"].get("refeito") else video["passos"].get("arquivo_tg") or ""
    arquivo, marca = (("", video["passos"].get("capa") or "") if do_telegram
                      else await asyncio.to_thread(_versao_que_vai, video, atual))
    if await asyncio.to_thread(_ja_no_perfil, video, marca):
        nao_postados.mudar(video["id_unico"], estado=FORA, porque=NO_PERFIL)
        return
    if not atual["mandados"]:
        vao = len(nao_postados.na_lista(BAIXAR, NOS_GRUPOS, CRU, BAIXADO, LIBERADO))
        await _dizer(f"📼 <b>Os vídeos que você ainda não postou</b>\n\nVão uns <b>{vao}</b>, um por vez, do que paga e vende mais "
                     "para o que menos, cada um com os passos de hoje. Postou, toque em <b>Postei ✅</b>; não quer, toque em "
                     f"<b>{BOTAO_DE_LADO}</b>.{linha_dos_pontos(agora)}")
    numero = atual["mandados"] + 1
    texto, botoes = os_passos(video, agora)
    # Só o começo toca o celular dele: os vídeos chegam em silêncio, um atrás do outro.
    enviado = await bot_instance.send_video(
        painel.ADMIN_ID, video=do_telegram or FSInputFile(arquivo), supports_streaming=True, disable_notification=True,
        caption=f"📼 {numero}º: siga os passos da mensagem abaixo.", **({} if do_telegram else await videos.para_o_telegram(arquivo)))
    await _dizer(texto, disable_web_page_preview=True, disable_notification=True, reply_markup=botoes)
    assistente.anotar_o_reenvio(video["id_unico"], marca, agora, edicao={campo: video["passos"].get(campo) for campo in
                                                                         ("estilo", "narracao", "cena")} if "estilo" in video["passos"] else None)
    assistente.guardar_o_mandado(video["id_unico"], enviado, {campo: video["passos"].get(campo) for campo in OS_TEXTOS})
    nao_postados.mudar(video["id_unico"], estado=MANDADO, mandado_em=agora.strftime(nao_postados.FORMATO))
    nao_postados.mudar_o_pedido(mandados=numero, quedas=0)
    for sobra in {arquivo, nao_postados.arquivo(video["chave"])}:
        if os.path.exists(sobra):
            os.remove(sobra)


def resumo(mandados, fora):
    """O fim do pedido: quantos foram e quantos ficaram de fora, com o porquê."""
    partes = [f"• {quantos} {DITO[porque][quantos > 1] if porque in DITO else porque}" for porque, quantos in fora.most_common()]
    total = sum(fora.values())
    return ((f"✅ <b>{'Foi' if mandados == 1 else 'Foram'} {_videos(mandados)}.</b>" if mandados else "📼 Nenhum vídeo para mandar agora.")
            + (f"\n\n{'Ficou' if total == 1 else 'Ficaram'} de fora {total}:\n" + "\n".join(partes) if partes else ""))


async def _acabar(atual):
    fora = Counter(video["porque"] for video in nao_postados.na_lista(FORA))
    await _dizer(resumo(atual["mandados"], fora))
    registro_processos.registrar("shopee_video", PROCESSO, "mandados de novo",
                                 f"{atual['mandados']} mandado(s); de fora: "
                                 + (", ".join(f"{quantos} {porque}" for porque, quantos in fora.most_common()) or "nenhum"), ok=True)
    nao_postados.fechar()


# --- O olhar do Claude ---

async def _baixar_os_do_telegram():
    """O vídeo que volta pelo arquivo do Telegram vem ao disco só para o Claude o ver; o grande demais para o bot vai sem as folhas."""
    os.makedirs(nao_postados.PASTA, exist_ok=True)
    for video in nao_postados.na_lista(BAIXADO):
        destino = nao_postados.arquivo(video["chave"])
        if video["passos"].get("arquivo_tg") and not os.path.exists(destino):
            try:
                await bot_instance.download(video["passos"]["arquivo_tg"], destination=destino)
            except Exception as erro:
                logger.warning(f"⚠️ [Não postados] Um vídeo não veio do Telegram para o Claude ver: {type(erro).__name__}")


def _o_recusado(video, pasta):
    """No que a IA disse ser de outro produto, o que o Claude precisa para conferir: os quadros, a foto do anúncio e o que ela viu."""
    folha = nao_postados.folha_da_recusa(video["chave"])
    if not os.path.exists(folha):
        return {}
    shutil.move(folha, os.path.join(pasta, os.path.basename(folha)))
    foto = robo.ps.foto_do_produto({"link": video["passos"].get("link")})
    if foto:
        with open(os.path.join(pasta, f"{video['chave']}_anuncio.jpg"), "wb") as saida:
            saida.write(foto)
    return {"nome": (video["passos"].get("hoje") or {}).get("nome"), "a_ia_viu": video["passos"].get("a_ia_viu")}


def _guardar_o_caso(atual):
    """As folhas de cada vídeo e a lista com os textos, para o Claude ver antes de liberar (o casos_robo.yml leva cifrado)."""
    pasta = casos_robo.guardar(None, "nao-postados", "para olhar", "os vídeos que o Rafael não postou, para o Claude ver antes")
    if not pasta:
        return
    lista = []
    for video in nao_postados.na_lista(BAIXADO):
        if not os.path.exists(nao_postados.arquivo(video["chave"])):
            lista.append({"chave": video["chave"], "enviado_em": video["enviado_em"], "id": video["id_unico"], "passos": video["passos"],
                          "folhas": [], "mensagem": os_passos(video)[0]})
            continue
        arquivo, marca = _versao_que_vai(video, atual)
        if _ja_no_perfil(video, marca):
            nao_postados.mudar(video["id_unico"], estado=FORA, porque=NO_PERFIL)
            continue
        segundos = videos.duracao(arquivo) or 1
        # Com o que o app da Shopee tapa por cima, para o Claude o ver como o Rafael vai ver.
        com_o_rotulo = bool(video["passos"].get("narrado") or video["passos"].get("feito_por_ia"))
        folhas = videos.folhas_do_video_inteiro(arquivo, os.path.join(pasta, video["chave"]), por_segundo=min(2, 40 / segundos),
                                                largura=200, por_cima=edicao_video.o_que_o_app_tapa(200, com_o_rotulo))
        texto, _botoes = os_passos(video)
        lista.append({"chave": video["chave"], "enviado_em": video["enviado_em"], "id": video["id_unico"], "passos": video["passos"],
                      "segundos": round(segundos, 1), "segunda_versao": arquivo != nao_postados.arquivo(video["chave"]),
                      "folhas": [os.path.basename(folha) for folha in folhas], "mensagem": texto, "com_a_marca": bool(marca)})
    lista += [dict({"chave": video["chave"], "enviado_em": video["enviado_em"], "id": video["id_unico"], "fora": video["porque"]},
                   **_o_recusado(video, pasta)) for video in nao_postados.na_lista(FORA)]
    with open(os.path.join(pasta, "lista.json"), "w", encoding="utf-8") as escrito:
        json.dump(lista, escrito, ensure_ascii=False, indent=1)
    nao_postados.mudar_o_pedido(caso=True)


def mais(quantos, agora=None):
    """
    Os seguintes do pedido que o Claude segura, para um caso novo: os que ficaram de fora só por não estarem mais na conversa voltam à
    conferência, e vêm quantos por vez, do que paga e vende mais. Devolve quantos esperam, ou None sem um pedido aberto.
    """
    if not nao_postados.pedido():
        return None
    for video in nao_postados.na_lista(FORA):
        if video["porque"] == nao_postados.SEM_NA_CONVERSA:
            nao_postados.fora_da_conversa(video)
    nao_postados.mudar_o_pedido(em=_agora(agora).strftime(nao_postados.FORMATO), quantos=quantos, caso=False)
    esperam = nao_postados.na_lista(ACHADO, NA_FILA)
    if not nao_postados.na_lista(ACHADO):
        _os_da_vez(quantos)
    return len(esperam)


def do_claude(dados):
    """
    O que o Claude decidiu depois de olhar: o que fica de lado, o que passa de novo pela edição do servidor, que ele acabou de
    consertar ("de_novo", também o que já foi e o Rafael não postou), o que a IA disse ser de outro produto e é o mesmo ("e_o_mesmo"), os textos que mudam e o que vai agora.
    Devolve as contagens.
    """
    seguros = {video["chave"]: video for video in nao_postados.na_lista(BAIXADO, NA_FILA, BAIXAR)}
    recusados = {video["chave"]: video for video in nao_postados.na_lista(FORA) if video["porque"] == assistente.OUTRO_PRODUTO}
    # Com os pontos da suspensão, vale a dúvida da IA: o tênis que o Claude trouxe de volta em 26/12/2026, com a língua diferente da do
    # anúncio, virou Produto Irrelevante em 1 minuto, e a conta ficou 7 dias sem postar. DECISOES.md, Shopee Vídeo.
    no_limite = apelacoes.pontos_de_agora() >= apelacoes.PONTOS_DA_SUSPENSAO
    e_o_mesmo = set() if no_limite else set(dados.get("e_o_mesmo") or ())
    for chave, video in list(seguros.items()) if no_limite else ():
        if video["passos"].get("confere") and video["passos"].get("a_ia_viu"):
            nao_postados.mudar(seguros.pop(chave)["id_unico"], estado=FORA, porque=assistente.OUTRO_PRODUTO)

    def para_a_edicao(chave):
        # O que a edição precisa saber antes: se ele é feito por IA (com o Rótulo de IA, a legenda e a seta sobem) e a frase do começo.
        textos = (dados.get("textos") or {}).get(chave) or {}
        return {**({"feito_por_ia": bool(textos["feito_por_ia"])} if textos.get("feito_por_ia") is not None else {}),
                **({"frase": str(textos["frase"])} if textos.get("frase") else {})}
    for chave in recusados.keys() & (e_o_mesmo | set(dados.get("de_novo") or ())):
        # Vem de novo do grupo; o que o Claude já comparou com o anúncio não passa pela IA, e o do "de_novo", sim.
        nao_postados.mudar(recusados[chave]["id_unico"], estado=NOS_GRUPOS, porque="",
                           passos=dict(recusados[chave]["passos"], confere=chave in e_o_mesmo, **para_a_edicao(chave)))
        nao_postados.mudar_o_pedido(caso=False)
    sem_postar = {chave for _id_unico, chave, *_resto in os_mandados()}
    ja_foram = {video["chave"]: video for video in nao_postados.na_lista(MANDADO) if video["chave"] in sem_postar}
    for chave in dados.get("de_novo") or ():
        if chave in seguros and seguros[chave]["passos"].get("refeito") or chave in ja_foram:
            # O vídeo cru saiu do disco com a edição pronta: vem de novo do grupo de onde veio, para um caso novo.
            video = seguros.pop(chave, None) or ja_foram[chave]
            nao_postados.mudar(video["id_unico"], estado=NOS_GRUPOS, passos=dict(video["passos"], **para_a_edicao(chave)))
            nao_postados.mudar_o_pedido(caso=False)
    for chave in dados.get("de_lado") or {}:
        if chave in seguros:
            nao_postados.mudar(seguros.pop(chave)["id_unico"], estado=DE_LADO, porque=str(dados["de_lado"][chave]))
    for chave, textos in (dados.get("textos") or {}).items():
        if chave in seguros:
            passos = seguros[chave]["passos"]
            passos.update({campo: textos[campo] for campo in ("titulo", "comentario", "nota") if textos.get(campo)})
            passos.update({campo: bool(textos[campo]) for campo in ("narrado", "feito_por_ia") if campo in textos})
            if textos.get("nome"):
                passos["nomes"] = [textos["nome"]]
            nao_postados.mudar(seguros[chave]["id_unico"], passos=passos)
    trocados = 0
    for chave, nome in (dados.get("refeitos") or {}).items():
        refeito = os.path.join(mudancas_rafael.PASTA_DOS_VIDEOS, os.path.basename(nome))
        if chave in seguros and seguros[chave]["estado"] == BAIXADO and os.path.exists(refeito):
            shutil.copy(refeito, nao_postados.arquivo(chave))
            seguros[chave]["passos"]["refeito"] = True
            nao_postados.mudar(seguros[chave]["id_unico"], passos=seguros[chave]["passos"])
            trocados += 1
    mandar = dados.get("mandar") or []
    vao = [chave for chave, video in seguros.items() if video["estado"] == BAIXADO and (mandar == "todos" or chave in mandar)]
    for chave in vao:
        nao_postados.mudar(seguros[chave]["id_unico"], estado=LIBERADO)
    if mandar == "todos":
        nao_postados.mudar_o_pedido(segurar=False)
    return len(vao), len(dados.get("de_lado") or {}), len(dados.get("textos") or {}), trocados


def main(argumentos):
    if len(argumentos) != 2 or argumentos[0] != "claude":
        print("uso: painel_nao_postados.py claude levantar|estado|mais:N|TEXTO_CIFRADO (rotinas.py cifrar)")
        return 2
    if argumentos[1] == "estado":
        contagem = Counter(video["estado"] for video in nao_postados.na_lista())
        atual = nao_postados.pedido()
        print(("Pedido aberto" + (", com o caso pronto" if atual.get("caso") else "") if atual else "Nenhum pedido aberto") + ": "
              + (", ".join(f"{quantos} {estado}" for estado, quantos in contagem.most_common()) or "lista vazia"))
        return 0
    if argumentos[1] == "levantar":
        entraram = _pedir(segurar=True)
        print("❌ Já há um pedido andando" if entraram is None else f"✅ {entraram} vídeo(s) na lista, seguros até o Claude olhar")
        return 0 if entraram else 1
    if re.fullmatch(r"mais:\d{1,2}", argumentos[1]):
        esperam = mais(int(argumentos[1].split(":")[1]))
        print("❌ Nenhum pedido aberto" if esperam is None else f"✅ {esperam} vídeo(s) de volta à fila; vêm {argumentos[1][5:]} por vez")
        return 0 if esperam else 1
    from cryptography.fernet import Fernet, InvalidToken

    import registro_privado
    try:
        vao, de_lado, textos, trocados = do_claude(json.loads(Fernet(registro_privado.chave()).decrypt(argumentos[1].strip().encode())))
    except (InvalidToken, ValueError) as erro:
        print(f"❌ Falhou: o texto cifrado não abriu ({type(erro).__name__})")
        return 1
    print(f"✅ {vao} liberado(s), {de_lado} de lado, {textos} com outro texto, {trocados} com o arquivo trocado")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
