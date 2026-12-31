"""
Teclados fixos embaixo da conversa, no padrão de todos os painéis do bot principal:
o bot_mestre e os painéis em arquivo próprio (Espelhador, Notas, Shopee Vídeo e
Acessos do Servidor). Um ajuste aqui vale para todos. O tests/test_teclados.py
barra teclado montado à mão.

- montar_teclado(linhas): o teclado fixo e ajustado ao tamanho dos botões.
- teclado_com_cancelar(texto): um botão de confirmar ao lado do Cancelar ❌.
- teclado_cancelar, teclado_aprovar_cancelar, teclado_janela_dia_todo e teclado_relatorios: os que
  vários painéis usam iguais, para o texto de um botão mudar em todos.
- botoes_para_um_amigo(texto, link): os botões embaixo de um post dos canais, para quem lê
  mandar o link a um amigo com o texto pronto.
- com_o_botao_de_abrir(rotulo, link, teclado): o botão que abre o link do post, em cima deles.
"""
from urllib.parse import quote

from aiogram.enums import ButtonStyle
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup


def montar_teclado(linhas):
    """Teclado fixo embaixo da conversa, no padrão de todos os painéis do bot."""
    return ReplyKeyboardMarkup(keyboard=linhas, resize_keyboard=True, is_persistent=True)


def teclado_com_cancelar(texto_botao):
    """Um botão de confirmar (texto_botao) ao lado do Cancelar ❌."""
    return montar_teclado([[KeyboardButton(text=texto_botao), KeyboardButton(text="Cancelar ❌")]])


teclado_cancelar = montar_teclado([[KeyboardButton(text="Cancelar ❌")]])
teclado_aprovar_cancelar = teclado_com_cancelar("Aprovar ✅")
teclado_janela_dia_todo = montar_teclado([[KeyboardButton(text="Dia Todo (24h) 🕛")], [KeyboardButton(text="Cancelar ❌")]])
# O menu do Relatório Geral 📊 (bot_mestre), que o Disparador de Notas devolve no fim (painel_notas).
teclado_relatorios = montar_teclado([
    [KeyboardButton(text="Relatório Financeiro 💰"), KeyboardButton(text="Vendas por Grupo 🧭")],
    [KeyboardButton(text="Relatórios de Filas 📋"), KeyboardButton(text="Logs de Erros ⚠️")],
    [KeyboardButton(text="Disparador de Notas 🧾"), KeyboardButton(text="Saúde da Shopee Vídeo 🩺")],
    [KeyboardButton(text="Diagnóstico de IA 🧠"), KeyboardButton(text="Voltar ao Início 🔙")]])


# O começo do texto pronto: a mensagem abre como a de um amigo, e não como um anúncio (aula 62 do curso 26). Quem manda ainda pode
# mudar tudo antes de enviar. Decisão do Claude pela P449 1 (26/12/2026): DECISOES.md, Canal principal.
LEMBREI = "Lembrei de você 😄"


def botoes_para_um_amigo(texto, link, telegram=False, depois=""):
    """
    O botão que abre o WhatsApp de quem lê com o LEMBREI, o texto e o link prontos, para ela escolher o amigo; com telegram=True,
    também o que abre a escolha da conversa no Telegram. Nada é mandado sem a pessoa escolher para quem. depois: o que vai
    no WhatsApp embaixo do link, separado por uma linha em branco (o convite da Central de Achadinhos).
    Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Canal principal.
    """
    texto = f"{LEMBREI} {texto}"
    pronto = quote(f"{texto}\n{link}" + (f"\n\n{depois}" if depois else ""), safe="")
    linhas = [[InlineKeyboardButton(text="Mandar no WhatsApp 💬", url=f"https://wa.me/?text={pronto}")]]
    if telegram:
        linhas.append([InlineKeyboardButton(
            text="Mandar no Telegram ✈️",
            url=f"https://t.me/share/url?url={quote(link, safe='')}&text={quote(texto, safe='')}")])
    return InlineKeyboardMarkup(inline_keyboard=linhas)


def com_o_botao_de_abrir(rotulo, link, teclado=None):
    """
    O teclado de um post dos canais com o botão que abre o link dele na 1ª linha, em vermelho, em cima dos outros (ou
    sozinho): quem lê toca no botão, sem procurar o link no texto. Sem o link, o teclado fica como veio.
    Pedido do Rafael (25/12/2026): DECISOES.md, Canal principal.
    """
    if not link:
        return teclado
    abrir = InlineKeyboardButton(text=rotulo, url=link, style=ButtonStyle.DANGER)
    return InlineKeyboardMarkup(inline_keyboard=[[abrir], *(teclado.inline_keyboard if teclado else [])])
