"""
IA: roteador do bot_mestre (Opções do Servidor → IA 🤖).

Junta num lugar os atalhos para as IAs que cuidam dos robôs:
- Claude IA 🧠: manda no privado do Rafael o link da conversa com o Claude em que os robôs são
  feitos e mantidos; tocando no link, ele abre a conversa. A conversa é sempre a mesma (as rotinas
  de retomada e de checkup chamam esta); se um dia mudar, trocar o LINK_CLAUDE. O link não é
  segredo: só abre na conta do Rafael, e já aparece em cada commit do repositório. Pedido do
  Rafael (vídeo de 25/10/2026): DECISOES.md, Trabalho com o Claude.
- Chave Grátis da IA 🔑 (P415 2, 18/12/2026): a chave do Gemini de um projeto sem faturamento,
  que os robôs usam primeiro, a principal; a do .env, a reserva, só entra quando nenhum modelo dela
  responde (api_gemini). Desde 20/12/2026, as duas são do plano grátis. A chave é conferida com uma
  chamada curta antes de ser guardada no banco, a mensagem dela sai da conversa e nada dela vai ao
  log. A tela mostra quantos pedidos cada chave respondeu hoje. DECISOES.md, Código e manutenção.
"""
import asyncio
import logging
import re

from aiogram import Router, Bot, types, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import KeyboardButton

import api_gemini
from teclados import montar_teclado

logger = logging.getLogger("Painel_IA")

router = Router()
bot_instance = None
ADMIN_ID = None

BOTAO = "IA 🤖"
BOTAO_CLAUDE = "Claude IA 🧠"
BOTAO_CHAVE = "Chave Grátis da IA 🔑"
TIRAR_A_CHAVE = "Tirar a Chave Grátis 🗑️"
CANCELAR = "Cancelar ❌"
# A chave de API do Google: um texto só, sem espaço, de letras, números, "-", "_" e "." (a do formato
# novo do AI Studio começa com "AQ." e tem um ponto; a do antigo começa com "AIza").
PARECE_CHAVE = re.compile(r"[A-Za-z0-9_.-]{30,200}")
# Tratado no bot_mestre, junto do botão Opções do Servidor ⚙️, dono daquele teclado.
VOLTAR = "Voltar às Opções do Servidor 🔙"
LINK_CLAUDE = "https://claude.ai/code/session_017ZsGvBU2Gu3wGbbbAJpT8c"


class ChaveFluxo(StatesGroup):
    aguardando_chave = State()


def configurar_dependencias(bot: Bot, admin_id):
    global bot_instance, ADMIN_ID
    bot_instance, ADMIN_ID = bot, admin_id


def teclado_painel():
    return montar_teclado([[KeyboardButton(text=BOTAO_CLAUDE)], [KeyboardButton(text=BOTAO_CHAVE)],
                           [KeyboardButton(text=VOLTAR)]])


def teclado_da_chave(tem_chave):
    linhas = [[KeyboardButton(text=TIRAR_A_CHAVE)]] if tem_chave else []
    return montar_teclado(linhas + [[KeyboardButton(text=CANCELAR)]])


def _data(guardada_em):
    """"AAAA-MM-DD HH:MM" em "DD/MM às HH:MM"."""
    try:
        dia, hora = guardada_em.split(" ")
        ano, mes, data = dia.split("-")
        return f"{data}/{mes} às {hora}"
    except (AttributeError, ValueError):
        return str(guardada_em)


def situacao_das_chaves():
    """As linhas da tela: a chave grátis (guardada ou não) e quantos pedidos cada chave respondeu hoje."""
    guardada = api_gemini.quando_a_gratis_foi_guardada()
    uso = api_gemini.uso_do_dia()
    if guardada:
        linhas = [f"🔑 Chave principal guardada em {_data(guardada)}. Os robôs usam ela primeiro, e a reserva quando o "
                  "limite do dia dela acaba. As duas são do plano grátis do Google: nada é cobrado."]
    else:
        linhas = ["🔑 Nenhuma chave principal guardada: os robôs usam só a reserva."]
    linhas.append(f"📊 Hoje: {uso[api_gemini.GRATIS]} pedido(s) pela principal e {uso[api_gemini.PAGA]} pela reserva.")
    return "\n".join(linhas)


def _do_admin(message):
    return message.from_user is not None and message.from_user.id == ADMIN_ID


@router.message(F.text == BOTAO, StateFilter("*"))
async def painel_handler(message: types.Message, state: FSMContext):
    if not _do_admin(message):
        return
    await state.clear()
    logger.info("🤖 Abrindo o painel de IA.")
    await message.answer(
        "🤖 <b>IA</b>\n"
        "Atalhos para as IAs que cuidam dos robôs.\n\n"
        f"{situacao_das_chaves()}\n\n"
        "<b>O que cada botão faz</b>\n"
        f"🧠 <b>{BOTAO_CLAUDE}</b>: manda o link da nossa conversa com o Claude, onde os robôs são feitos e "
        "consertados; toque no link e a conversa abre.\n"
        f"🔑 <b>{BOTAO_CHAVE}</b>: guarda a chave do Gemini de um projeto sem faturamento (o plano grátis), que os "
        "robôs usam primeiro. Quando o limite do dia dela acaba, entra a reserva, e, com as duas no limite, os robôs "
        "esperam ele voltar, de madrugada.\n"
        f"🔙 <b>{VOLTAR}</b>: volta ao menu anterior.",
        parse_mode="HTML", reply_markup=teclado_painel())


@router.message(F.text == BOTAO_CLAUDE, StateFilter("*"))
async def claude_handler(message: types.Message, state: FSMContext):
    if not _do_admin(message):
        return
    await state.clear()
    logger.info("🧠 Mandando o link da conversa com o Claude.")
    await message.answer(
        "🧠 <b>Claude IA</b>\n"
        "Toque no link para abrir a nossa conversa:\n"
        f"{LINK_CLAUDE}",
        parse_mode="HTML", reply_markup=teclado_painel(), disable_web_page_preview=True)


@router.message(F.text == BOTAO_CHAVE, StateFilter("*"))
async def chave_handler(message: types.Message, state: FSMContext):
    if not _do_admin(message):
        return
    await state.clear()
    tem_chave = bool(api_gemini.quando_a_gratis_foi_guardada())
    logger.info("🔑 Abrindo a chave grátis da IA.")
    tirar = (f"🗑️ <b>{TIRAR_A_CHAVE}</b>: tira a chave principal, e os robôs usam só a reserva.\n"
             if tem_chave else "")
    await message.answer(
        "🔑 <b>Chave Grátis da IA</b>\n"
        f"{situacao_das_chaves()}\n\n"
        "Mande aqui a chave de API do Gemini de um projeto <b>sem faturamento</b>. Eu confiro a chave com uma "
        "chamada curta, guardo e apago a sua mensagem.\n\n"
        "<b>Como criar a chave</b>\n"
        "1. Abra aistudio.google.com/api-keys com a sua conta do Google.\n"
        "2. Toque em Criar chave de API e escolha criar num projeto novo.\n"
        "3. Não configure o faturamento nesse projeto.\n"
        "4. Copie a chave e mande aqui.\n\n"
        "<b>O que cada botão faz</b>\n"
        f"{tirar}"
        f"❌ <b>{CANCELAR}</b>: volta sem mudar nada.",
        parse_mode="HTML", reply_markup=teclado_da_chave(tem_chave), disable_web_page_preview=True)
    await state.set_state(ChaveFluxo.aguardando_chave)


async def _apagar_a_mensagem(message):
    """Apaga a mensagem com a chave; o texto da resposta diz se apagou."""
    try:
        await message.delete()
        return "Apaguei a sua mensagem com a chave."
    except Exception as e:
        logger.warning(f"⚠️ IA: não consegui apagar a mensagem da chave ({type(e).__name__}).")
        return "⚠️ Não consegui apagar a sua mensagem com a chave: apague-a você, por favor."


def conferir_a_chave(texto):
    """
    A chamada curta com a chave nova, do modelo mais barato da cascata ao mais caro: o modelo que o projeto
    não enxerga ("modelo não encontrado") passa a vez ao seguinte, e a 1ª outra resposta vale. O Google tira
    os modelos antigos de quem chega: o projeto criado agora não enxerga o mais barato da cascata, e a chave
    boa era recusada por isso (a do Rafael de 20/12, 18:24). A chave errada dá outro erro, e ele vale na hora.
    """
    cliente = api_gemini._novo_cliente(texto)
    resposta = "modelo não encontrado"
    for modelo in reversed(api_gemini.MODELOS_CASCATA_GEMINI):
        resposta = api_gemini.testar_modelo(modelo, True, cliente=cliente)
        if resposta != "modelo não encontrado":
            break
    return resposta


def resposta_da_conferencia(resposta):
    """
    (guarda, texto) pela resposta do Google à chamada curta com a chave nova: a que responde ou só está no
    limite do dia ou do minuto vale; a que pede o crédito pré-pago é de um projeto com faturamento.
    """
    if resposta == "responde":
        return True, "✅ Chave grátis guardada. Os robôs passam a usar a grátis primeiro."
    if resposta.startswith(("cota do dia", "cota do minuto")):
        return True, ("✅ Chave grátis guardada. Ela está no limite agora e volta sozinha (o do dia, de "
                      "madrugada); até lá, os robôs seguem pela reserva.")
    if "sem crédito" in resposta or "faturamento" in resposta:
        return False, ("⚠️ Essa chave é de um projeto com faturamento: o Google pediu o crédito pré-pago. A grátis "
                       "precisa ser de um projeto novo, sem faturamento. Crie outra e mande aqui.")
    return False, (f"⚠️ O Google recusou essa chave ({resposta}). Confira se copiou a chave inteira e mande de "
                   "novo, ou toque em Cancelar.")


@router.message(ChaveFluxo.aguardando_chave)
async def receber_chave(message: types.Message, state: FSMContext):
    if not _do_admin(message):
        return
    texto = (message.text or "").strip()
    if texto == CANCELAR:
        await state.clear()
        await painel_handler(message, state)
        return
    if texto == TIRAR_A_CHAVE:
        api_gemini.tirar_chave_gratis()
        await state.clear()
        logger.info("🗑️ IA: chave grátis tirada.")
        await message.answer("🗑️ Chave principal tirada. Os robôs usam só a reserva.")
        await painel_handler(message, state)
        return
    if not PARECE_CHAVE.fullmatch(texto):
        await message.answer("⚠️ Isso não parece uma chave de API (ela é um texto só, sem espaços). Mande a "
                             "chave de novo ou toque em Cancelar.")
        return
    apagada = await _apagar_a_mensagem(message)
    if texto == api_gemini.GEMINI_API_KEY:
        await message.answer(f"⚠️ Essa é a chave que os robôs já usam, a reserva. A principal precisa ser de um "
                             f"projeto novo, sem faturamento. {apagada}")
        return
    resposta = await asyncio.to_thread(conferir_a_chave, texto)
    guarda, aviso = resposta_da_conferencia(resposta)
    if guarda and not api_gemini.guardar_chave_gratis(texto):
        guarda, aviso = False, "⚠️ Não consegui guardar a chave no banco. Tente de novo em alguns minutos."
    logger.info(f"🔑 IA: chave grátis {'guardada' if guarda else 'recusada'} ({resposta.split(' (')[0]}).")
    await message.answer(f"{aviso} {apagada}")
    if guarda:
        await state.clear()
        await painel_handler(message, state)
