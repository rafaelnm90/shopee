"""
Vendas por Grupo: roteador do bot_mestre (Relatório Geral 📊 → Vendas por Grupo 🧭).

De onde veio cada venda: os pedidos e a comissão de cada grupo e canal do Rafael, e da Shopee Vídeo, nos últimos 7 ou 30 dias ou no mês, com
o que era o post (vídeo, foto, cupons). Os grupos vêm da etiqueta de cada link (etiquetas_dos_links), a mesma que a Shopee mostra no
Relatório de Vendas do Portal do Afiliado; os pedidos são os do banco, que o bot atualiza de hora em hora (vendas.por_grupo).
Pedido do Rafael (30/12/2026): DECISOES.md, Financeiro.
"""
import asyncio
import html
import logging
from datetime import datetime, timedelta

from aiogram import F, Router, types
from aiogram.filters import StateFilter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import db
import etiquetas_dos_links
import vendas
from fuso import fuso_horario
from vendas import _reais

logger = logging.getLogger("Painel_Vendas")

router = Router()
ADMIN_ID = None

BOTAO = "Vendas por Grupo 🧭"
TOQUE = "vendas_grupo:"
# Os períodos dos botões embaixo da tela: a chave no toque e o nome.
PERIODOS = {"7": "7 dias", "30": "30 dias", "mes": "Este mês"}
# Os grupos que só aparecem quando venderam: o WhatsApp é um texto por data dupla, e o Instagram e o TikTok ainda não postam.
SO_COM_VENDA = ("whatsapp", "instagram", "tiktok")


def configurar_dependencias(admin_id):
    global ADMIN_ID
    ADMIN_ID = admin_id


def desde_quando(periodo, agora):
    """O 1º dia do período ("AAAA-MM-DD"): os 7 ou os 30 dias contam o de hoje."""
    comeco = agora.replace(day=1) if periodo == "mes" else agora - timedelta(days=int(periodo) - 1)
    return comeco.strftime("%Y-%m-%d")


def _linha(nome, conta):
    """Uma linha da tela: o grupo, quantos pedidos, a comissão e o que eram os posts."""
    if not conta:
        return f"• <b>{html.escape(nome)}</b>: nenhuma"
    pedidos, dos_tipos = conta["pedidos"], sorted(conta["tipos"].items(), key=lambda par: -par[1])
    oque = ", ".join(f"{etiquetas_dos_links.TIPOS.get(tipo, tipo)}" + (f" {quantos}" if len(dos_tipos) > 1 else "")
                     for tipo, quantos in dos_tipos if tipo)
    return (f"• <b>{html.escape(nome)}</b>: {pedidos} pedido{'s' if pedidos > 1 else ''}, {_reais(conta['comissao'])}"
            + (f" ({oque})" if oque else ""))


def texto_da_tela(pedidos, periodo="7", agora=None):
    """A tela inteira, em HTML."""
    agora = agora or datetime.now(fuso_horario)
    desde = desde_quando(periodo, agora)
    contas = vendas.por_grupo(pedidos, desde)
    linhas = ["🧭 <b>Vendas por Grupo</b>",
              f"De onde veio cada venda, de {desde[8:]}/{desde[5:7]} até agora:", "",
              _linha("Shopee Vídeo", contas.get(vendas.PELO_VIDEO))]
    linhas += [_linha(nome, contas.get(grupo)) for grupo, nome in etiquetas_dos_links.GRUPOS.items()
               if grupo in contas or grupo not in SO_COM_VENDA]
    outros = {grupo: conta for grupo, conta in contas.items()
              if grupo not in etiquetas_dos_links.GRUPOS and grupo != vendas.PELO_VIDEO}
    if outros:
        linhas.append(_linha("Links sem etiqueta", {
            "pedidos": sum(conta["pedidos"] for conta in outros.values()),
            "comissao": sum(conta["comissao"] for conta in outros.values()), "tipos": {}}))
    total = sum(conta["comissao"] for conta in contas.values())
    linhas += ["", f"Total: <b>{sum(conta['pedidos'] for conta in contas.values())} pedido(s), {_reais(total)}</b>, sem os cancelados "
                   "e os não pagos.", "",
               "🔎 <b>Na Shopee</b>, pelo computador: Portal do Afiliado → Relatório → Relatório de Vendas. O <b>Sub_id1</b> é o grupo "
               "(viral, canalafiliados, achadinhos, grupopublico) e o <b>Sub_id2</b>, o que era o post (video, foto, cupons). A venda da "
               "Shopee Vídeo vem sem Sub_id, porque o produto é posto dentro do app."]
    return "\n".join(linhas)


def teclado(periodo):
    """Os períodos embaixo da tela, com um ponto no que está aberto."""
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=("● " if chave == periodo else "") + nome, callback_data=TOQUE + chave)
        for chave, nome in PERIODOS.items()]])


def _pedidos():
    return db.ler_config("banco_pedidos", {}) or {}


@router.message(F.text == BOTAO, StateFilter("*"))
async def abrir(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    texto = texto_da_tela(await asyncio.to_thread(_pedidos))
    await message.answer(texto, reply_markup=teclado("7"), parse_mode="HTML")


@router.callback_query(F.data.startswith(TOQUE))
async def trocar_o_periodo(callback: types.CallbackQuery):
    periodo = callback.data[len(TOQUE):]
    if callback.from_user.id != ADMIN_ID or periodo not in PERIODOS:
        return await callback.answer()
    texto = texto_da_tela(await asyncio.to_thread(_pedidos), periodo)
    try:
        await callback.message.edit_text(texto, reply_markup=teclado(periodo), parse_mode="HTML")
    except Exception as erro:
        # O mesmo período tocado de novo sem venda nova: o Telegram recusa a edição que não muda nada.
        logger.debug(f"A tela das vendas ficou como estava: {type(erro).__name__}")
    await callback.answer()
