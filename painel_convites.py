"""
Convites nos Grupos: roteador do bot_mestre (Outros Canais 🗂️ → Convites nos Grupos 📣).

O Rafael escolhe em quais grupos dos outros a conta dele convida para os canais e o grupo dele (P452 3, 22/12/2026): a tela
mostra os grupos em que a conta já está e dá para divulgar, os que deixam primeiro, com um botão para marcar cada um, o
Marcar os que Deixam ✅, o Ligar e o Parar e o Ler os Grupos de Novo 🔎. Quem lê e quem manda os convites é a conta
principal, no divulgacao_canal; aqui só se lê e se muda o estado no banco (convites_nos_grupos). Os nomes aparecem só no
privado dele.
Decisão do Rafael: DECISOES.md, Divulgação.
"""
import asyncio
import logging
from datetime import datetime

from aiogram import Bot, F, Router, types
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import convites_nos_grupos as convites
import links_grupos

logger = logging.getLogger("Painel_Convites")

router = Router()
bot_instance = None
ADMIN_ID = None

BOTAO = "Convites nos Grupos 📣"
MARCAR, TODOS, LIGAR, PARAR, LER = "convite:marcar:", "convite:todos", "convite:ligar", "convite:parar", "convite:ler"
BOTOES_POR_LINHA = 4
LETRAS_DO_NOME = 45
# A leitura dos grupos leva de 1 a 3 minutos; a tela aberta se atualiza sozinha quando ela acaba.
ESPERA_DA_LEITURA, OLHADA = 300, 5


def configurar_dependencias(bot: Bot, admin_id):
    global bot_instance, ADMIN_ID
    bot_instance, ADMIN_ID = bot, admin_id


def _na_ordem(estado):
    """[(id, grupo)] dos que o Rafael pode marcar: os que deixam divulgar primeiro e, entre eles, os maiores."""
    grupos = [(ident, grupo) for ident, grupo in estado["grupos"].items() if convites.pode_escolher(grupo) or grupo.get("escolhido")]
    return sorted(grupos, key=lambda par: (par[1].get("situacao") != convites.DEIXA, -(par[1].get("membros") or 0), par[0]))


def _data(texto):
    return datetime.strptime(texto, convites.FORMATO).strftime("%d/%m às %H:%M") if texto else ""


def _situacao(estado, agora):
    marcados = sum(bool(grupo.get("escolhido")) and not grupo.get("fora") for grupo in estado["grupos"].values())
    if not estado["ligado"]:
        return f"⏸️ <b>Parado.</b> {marcados} grupo(s) marcado(s)."
    if estado["parado_ate"] and agora < datetime.strptime(estado["parado_ate"], convites.FORMATO):
        return f"⚠️ <b>Parado até {_data(estado['parado_ate'])}</b>, porque o Telegram pediu calma à sua conta."
    hoje = estado["enviados"] if estado["dia"] == agora.strftime("%Y-%m-%d") else 0
    return f"▶️ <b>Ligado.</b> {marcados} grupo(s) marcado(s), {hoje} convite(s) hoje."


def texto_da_tela(estado, agora=None):
    agora = agora or datetime.now()
    linhas = [
        "📣 <b>Convites nos Grupos</b>",
        "A sua conta convida para o Baixador, o Buscador e o Canal Afiliados nos grupos dos outros que você marcar aqui.",
        "", _situacao(estado, agora), "",
        f"<b>Como funciona:</b> 1 convite por dia em cada grupo marcado, das {convites.JANELA[0]}h às {convites.JANELA[1]}h, "
        f"no máximo {convites.POR_DIA} por dia no total ({convites.POR_DIA_NO_COMECO} na primeira semana). O grupo que apagar "
        f"{convites.APAGADOS_PARA_SAIR} convites sai sozinho, e, no primeiro sinal do Telegram, tudo para por "
        f"{convites.PARADA_DO_SPAM.days} dias."]
    ordem = _na_ordem(estado)
    if not ordem:
        return "\n".join(linhas + ["", "Ainda não li os grupos em que a sua conta está. Toque em <b>Ler os Grupos 🔎</b>."])
    atual = None
    for numero, (ident, grupo) in enumerate(ordem, 1):
        deixa = grupo.get("situacao") == convites.DEIXA
        if deixa != atual:
            linhas += ["", "<b>As pessoas divulgam lá:</b>" if deixa else "<b>Quase ninguém divulga lá (mais risco):</b>"]
            atual = deixa
        nome = links_grupos.nome_clicavel((grupo.get("nome") or "Grupo")[:LETRAS_DO_NOME], ident)
        marca = "🚫" if grupo.get("fora") else "✅" if grupo.get("escolhido") else "⬜"
        linhas.append(f"{numero}. {marca} {nome}" + (f" ({grupo['membros']} membros)" if grupo.get("membros") else "")
                      + (f": {grupo['fora']}" if grupo.get("fora") else ""))
    ficam = {}
    for grupo in estado["grupos"].values():
        if not convites.pode_escolher(grupo) and not grupo.get("escolhido"):
            ficam[grupo.get("situacao")] = ficam.get(grupo.get("situacao"), 0) + 1
    if ficam:
        linhas += ["", "Ficam de fora: " + "; ".join(f"{quantos} em que {motivo}" for motivo, quantos in ficam.items()) + "."]
    return "\n".join(linhas + ["", f"<i>Grupos lidos em {_data(estado['lido_em'])}.</i>"])


def teclado_da_tela(estado):
    ordem = _na_ordem(estado)
    botoes = [InlineKeyboardButton(text=f"{'✅' if grupo.get('escolhido') and not grupo.get('fora') else '⬜'} {numero}",
                                   callback_data=f"{MARCAR}{ident}") for numero, (ident, grupo) in enumerate(ordem, 1)]
    linhas = [botoes[i:i + BOTOES_POR_LINHA] for i in range(0, len(botoes), BOTOES_POR_LINHA)]
    if ordem:
        linhas.append([InlineKeyboardButton(text="Marcar os que Deixam ✅", callback_data=TODOS)])
        linhas.append([InlineKeyboardButton(text="Parar ⏸️", callback_data=PARAR) if estado["ligado"]
                       else InlineKeyboardButton(text="Ligar ▶️", callback_data=LIGAR)])
    linhas.append([InlineKeyboardButton(text="Ler os Grupos de Novo 🔎" if ordem else "Ler os Grupos 🔎", callback_data=LER)])
    return InlineKeyboardMarkup(inline_keyboard=linhas)


async def _mostrar(message, editar=True):
    """A tela com o estado de agora, no lugar da de antes; a que não mudou o Telegram recusa, e fica como está."""
    estado = convites.ler()
    campos = {"parse_mode": "HTML", "reply_markup": teclado_da_tela(estado), "disable_web_page_preview": True}
    if not editar:
        await message.answer(texto_da_tela(estado), **campos)
        return
    try:
        await message.edit_text(texto_da_tela(estado), **campos)
    except Exception as e:
        logger.info(f"📣 [Convites] A tela ficou como estava: {type(e).__name__}")


@router.message(F.text == BOTAO, StateFilter("*"))
async def abrir_a_tela(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await state.clear()
    logger.info("📣 Abrindo os convites nos grupos.")
    await _mostrar(message, editar=False)


@router.callback_query(F.data.startswith(MARCAR), StateFilter("*"))
async def marcar_o_grupo(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    ident = callback.data[len(MARCAR):]
    grupo = convites.ler()["grupos"].get(ident) or {}
    marcado = not grupo.get("escolhido") or bool(grupo.get("fora"))
    convites.marcar(ident, marcado)
    await callback.answer("Marcado ✅" if marcado else "Desmarcado")
    await _mostrar(callback.message)


@router.callback_query(F.data.in_([TODOS, LIGAR, PARAR]), StateFilter("*"))
async def mudar_os_convites(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    if callback.data == TODOS:
        aviso = f"{convites.marcar_os_que_deixam()} grupo(s) marcado(s) ✅"
    elif callback.data == LIGAR:
        if any(grupo.get("escolhido") and not grupo.get("fora") for grupo in convites.ler()["grupos"].values()):
            convites.ligar()
            aviso = "Convites ligados ▶️"
        else:
            aviso = "Marque pelo menos um grupo antes de ligar."
    else:
        convites.parar()
        aviso = "Convites parados ⏸️"
    logger.info(f"📣 [Convites] {aviso}")
    await callback.answer(aviso)
    await _mostrar(callback.message)


async def _mostrar_quando_ler(message, lido_antes):
    for _ in range(ESPERA_DA_LEITURA // OLHADA):
        await asyncio.sleep(OLHADA)
        if convites.ler()["lido_em"] != lido_antes:
            await _mostrar(message)
            return


@router.callback_query(F.data == LER, StateFilter("*"))
async def ler_os_grupos(callback: types.CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        return
    lido_antes = convites.ler()["lido_em"]
    convites.pedir_leitura()
    await callback.answer("Lendo os grupos. Leva até uns 3 minutos, e esta tela muda sozinha.", show_alert=True)
    asyncio.create_task(_mostrar_quando_ler(callback.message, lido_antes))
