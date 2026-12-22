"""
A propaganda dos outros sai do Grupo Público na hora (P450 1, 22/12/2026: DECISOES.md, Grupo Público e Achadinhos).

Quem usa: o bot_mestre. O PropagandaMiddleware olha cada mensagem do Grupo Público antes de qualquer fluxo, também a
editada depois, e tirar() decide pela regra dos links do moderacao_publico, a mesma da verificação semanal:
- o convite de outro grupo ou canal (o link do Telegram ou do WhatsApp, ou o @ de um canal que não é do Rafael) e o link
  que não é da Shopee, de um membro, saem na hora, e o Rafael recebe no privado quem foi, onde, o que dizia (a foto ou
  o vídeo vai junto) e o porquê, com o botão Devolver ↩️;
- o Devolver ↩️ põe a mensagem de volta no mesmo tópico, com o nome de quem escreveu, e o link dela não sai mais;
- a mensagem com link da Shopee nunca sai sozinha: se ela traz um convite junto, o aviso chega com Apagar 🗑️ e Deixar ✅;
- ficam de fora os administradores, os parceiros (pelo @ cadastrado), os bots, as contas do Rafael que os robôs usam, o
  que sai em nome do grupo ou do canal ligado, e os convites dos canais do Rafael. No tópico do Baixador e no de envio
  dos vídeos, o link de outro site é o uso normal (o TikTok, o Instagram, o Pinterest), e só o convite conta.

A mesma mensagem da mesma pessoa, de novo em 24 h, sai do mesmo jeito, e o aviso dela só ganha a conta. No banco, a
tabela propaganda_publico (30 dias) tem os nomes e os textos; no log e no registro dos processos, só o motivo fixo.
"""
import html
import json
import logging
import re
import time
from collections import defaultdict
from datetime import datetime, timedelta

from aiogram import BaseMiddleware, F, Router, types
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import db
import moderacao_publico as regras
import registro_processos
from fuso import fuso_horario
from utils import mencao_do_usuario

logger = logging.getLogger(__name__)
router = Router()

bot_instance = None
ADMIN_ID = None

PROCESSO = "propaganda no Grupo Público"
CALLBACK = "propaganda:"
DIAS_NO_BANCO, HORAS_DA_REPETIDA = 30, 24
# Os administradores do grupo mudam pouco: a lista vale por 10 min, e a de antes serve se o Telegram não responder.
VALIDADE_DOS_ADMINS_S = 600
# O que o @ é (canal ou pessoa) vale por um dia; as mensagens de um álbum chegam juntas, em segundos.
VALIDADE_DO_ARROBA_S, ALBUM_S = 86_400, 60
MAXIMO_DO_TEXTO = 1500
CITA_OUTRO_CANAL = "cita outro grupo ou canal"

_admins = {}
_arrobas = {}
_albuns = defaultdict(lambda: {"ids": [], "tirado": False, "desde": time.monotonic()})


def configurar_dependencias(bot, admin_id):
    global bot_instance, ADMIN_ID
    bot_instance, ADMIN_ID = bot, admin_id


# --- O banco ---

_CAMPOS = ("id", "quando", "chat_id", "topico", "mensagem", "autor_id", "autor", "texto", "motivo", "links", "copia",
           "aviso", "estado", "vezes")


def _criar_tabela(con):
    con.execute("CREATE TABLE IF NOT EXISTS propaganda_publico (id INTEGER PRIMARY KEY AUTOINCREMENT, quando TEXT, "
                "chat_id INTEGER, topico INTEGER, mensagem INTEGER, autor_id INTEGER, autor TEXT, texto TEXT, "
                "motivo TEXT, links TEXT, copia INTEGER, aviso INTEGER, estado TEXT, vezes INTEGER DEFAULT 1)")


def _momento(agora=None):
    return (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")


def _guardar(caso, agora=None):
    limite = _momento((agora or datetime.now(fuso_horario)) - timedelta(days=DIAS_NO_BANCO))
    with db.conexao() as con:
        _criar_tabela(con)
        con.execute("DELETE FROM propaganda_publico WHERE quando < ?", (limite,))
        campos = [campo for campo in _CAMPOS if campo in caso]
        return con.execute(f"INSERT INTO propaganda_publico ({', '.join(campos)}) "
                           f"VALUES ({', '.join('?' * len(campos))})", [caso[campo] for campo in campos]).lastrowid


def _mudar(ident, **campos):
    with db.conexao() as con:
        _criar_tabela(con)
        con.execute(f"UPDATE propaganda_publico SET {', '.join(f'{campo} = ?' for campo in campos)} WHERE id = ?",
                    (*campos.values(), ident))


def caso(ident):
    with db.conexao() as con:
        _criar_tabela(con)
        linha = con.execute(f"SELECT {', '.join(_CAMPOS)} FROM propaganda_publico WHERE id = ?", (ident,)).fetchone()
    return dict(zip(_CAMPOS, linha)) if linha else None


def _a_mesma_de_antes(autor_id, texto, agora=None):
    """O caso da mesma mensagem da mesma pessoa nas últimas HORAS_DA_REPETIDA horas, ainda apagado; ou None."""
    desde = _momento((agora or datetime.now(fuso_horario)) - timedelta(hours=HORAS_DA_REPETIDA))
    with db.conexao() as con:
        _criar_tabela(con)
        linha = con.execute("SELECT id FROM propaganda_publico WHERE autor_id = ? AND texto = ? AND quando >= ? "
                            "AND estado = 'apagada' ORDER BY id DESC LIMIT 1", (autor_id, texto, desde)).fetchone()
    return caso(linha[0]) if linha else None


def liberar(links):
    """Os links da mensagem devolvida, ou da que o Rafael deixou, não quebram mais a regra."""
    def juntar(guardados):
        guardados += [limpo for limpo in (regras.sem_enfeite(link) for link in links) if limpo not in guardados]
    db.atualizar_config(regras.CHAVE_DOS_LIBERADOS, juntar, [])


# --- A leitura da mensagem ---

def grupo_publico():
    """O id do Grupo Público do painel, ou None."""
    grupo = str((db.ler_config("submissao_config", {}) or {}).get("grupo_id") or "")
    return int(grupo) if re.fullmatch(r"-?\d+", grupo) else None


def _pedaco(texto, entidade):
    """O trecho da entidade: o Telegram conta as posições em UTF-16 (um emoji são duas)."""
    bruto = texto.encode("utf-16-le")
    return bruto[entidade.offset * 2:(entidade.offset + entidade.length) * 2].decode("utf-16-le", "ignore")


def links_da_mensagem(message):
    """
    Os links da mensagem ou da legenda (os escritos, os escondidos num texto e os dos botões de uma encaminhada) e os @
    citados. O endereço que o Telegram inventa quando falta o espaço depois do ponto ("gostei.se") não conta: sem o
    protocolo, só com o www ou com um caminho depois da barra.
    """
    texto = message.text or message.caption or ""
    entidades = message.entities or message.caption_entities or []
    links, arrobas = list(regras.LINK.findall(texto)), []
    for entidade in entidades:
        if entidade.type == "text_link" and entidade.url:
            links.append(entidade.url)
        elif entidade.type == "url":
            pedaco = _pedaco(texto, entidade)
            if "://" in pedaco or pedaco.lower().startswith("www.") or "/" in pedaco.rstrip("/"):
                links.append(pedaco)
        elif entidade.type == "mention":
            arrobas.append(_pedaco(texto, entidade).lstrip("@"))
    for linha in getattr(message.reply_markup, "inline_keyboard", None) or []:
        links += [botao.url for botao in linha if getattr(botao, "url", None)]
    # O mesmo link vem do texto e da entidade: um de cada, na ordem.
    return list({regras.sem_enfeite(link): link for link in links}.values()), arrobas


async def _e_de_canal(arroba):
    """O @ é de um canal ou grupo (e não de uma pessoa)? Sem a resposta do Telegram, não."""
    guardado = _arrobas.get(arroba.lower())
    if guardado and time.monotonic() - guardado[1] < VALIDADE_DO_ARROBA_S:
        return guardado[0]
    try:
        chat = await bot_instance.get_chat(f"@{arroba}")
        resposta = chat.type in ("channel", "supergroup", "group")
    except Exception:
        # O bot não acha uma pessoa pelo @: o erro é a resposta dela.
        resposta = False
    _arrobas[arroba.lower()] = (resposta, time.monotonic())
    return resposta


async def _administradores(chat_id):
    """Os ids dos administradores do grupo; None quando o Telegram nunca respondeu (sem saber, nada sai)."""
    guardado = _admins.get(chat_id)
    if guardado and time.monotonic() - guardado[1] < VALIDADE_DOS_ADMINS_S:
        return guardado[0]
    try:
        ids = {membro.user.id for membro in await bot_instance.get_chat_administrators(chat_id)}
    except Exception as e:
        logger.warning(f"⚠️ [Propaganda] Não li os administradores do grupo: {type(e).__name__}")
        return guardado[0] if guardado else None
    _admins[chat_id] = (ids, time.monotonic())
    return ids


def _arrobas_dos_parceiros():
    try:
        with db.conexao() as con:
            return {str(linha[0] or "").lstrip("@").lower() for linha in con.execute("SELECT arroba FROM parceiros")}
    except Exception:
        return set()


def _contas_dos_robos():
    """Os ids das contas do Rafael que os robôs usam (o pool das repostagens): o que elas postam é dele."""
    try:
        with db.conexao() as con:
            return {linha[0] for linha in con.execute("SELECT user_id FROM contas_telegram WHERE user_id IS NOT NULL")}
    except Exception:
        return set()


async def _de_fora_da_regra(message):
    """Quem escreveu pode divulgar: o Rafael e as contas dele, um administrador, um parceiro, um bot ou o canal ligado?"""
    if message.sender_chat is not None:
        # O administrador anônimo escreve como o grupo; o canal ligado, como ele mesmo. Outro canal é um membro.
        return (message.sender_chat.id == message.chat.id or bool(message.is_automatic_forward)
                or (message.sender_chat.username or "").lower() in regras.meus_enderecos())
    autor = message.from_user
    if autor is None or autor.is_bot or autor.id == ADMIN_ID or autor.id in _contas_dos_robos():
        return True
    if (autor.username or "").lower() in _arrobas_dos_parceiros() - {""}:
        return True
    admins = await _administradores(message.chat.id)
    return admins is None or autor.id in admins


async def propaganda(message):
    """(o motivo, os links que o causaram, tem link da Shopee) da propaganda de fora na mensagem, ou None."""
    links, arrobas = links_da_mensagem(message)
    if not links and not arrobas:
        return None
    topico = str(message.message_thread_id) if message.is_topic_message else ""
    meus, livres = regras.meus_enderecos(), regras.liberados()
    so_convites = topico in regras.topicos_de_links()
    achados = [(link, regras.regra_do_link(link, meus, livres, so_convites)) for link in links]
    ruins = [(link, quebra[1]) for link, quebra in achados if quebra]
    for arroba in arrobas:
        nome = arroba.lower()
        if nome not in meus and f"@{nome}" not in livres and nome not in _arrobas_dos_parceiros():
            if await _e_de_canal(arroba):
                ruins.append((f"@{nome}", CITA_OUTRO_CANAL))
    if not ruins or await _de_fora_da_regra(message):
        return None
    # O convite pesa mais que o link: é o motivo que ele lê.
    motivo = min((motivo for _link, motivo in ruins),
                 key=[regras.CONVITE_DE_FORA, CITA_OUTRO_CANAL, regras.LINK_DE_FORA].index)
    return motivo, [link for link, _motivo in ruins], any(regras.e_da_shopee(link) for link in links)


# --- O aviso no privado ---

def _botoes(ident, estado):
    pares = {"apagada": [("Devolver ↩️", "devolver")], "esperando": [("Apagar 🗑️", "apagar"), ("Deixar ✅", "deixar")]}
    linha = [InlineKeyboardButton(text=texto, callback_data=f"{CALLBACK}{acao}:{ident}")
             for texto, acao in pares.get(estado, [])]
    return InlineKeyboardMarkup(inline_keyboard=[linha]) if linha else None


TOPOS = {
    "apagada": "🧹 <b>Propaganda apagada no Grupo Público</b>",
    "esperando": "🧹 <b>Propaganda com link da Shopee no Grupo Público</b>\nNão apaguei, porque a mensagem tem link da "
                 "Shopee. Apago ou deixo?",
    "não apagada": "⚠️ <b>Propaganda no Grupo Público que não consegui apagar</b>\nO Telegram recusou: apague no grupo.",
    "devolvida": "↩️ <b>Mensagem devolvida ao Grupo Público</b>\nO link dela não sai mais.",
    "deixada": "✅ <b>Mensagem deixada no Grupo Público</b>\nO link dela não sai mais.",
    "apagada por você": "🗑️ <b>Propaganda apagada do Grupo Público</b>",
}


def montar_aviso(c, topico=""):
    """O aviso de um caso em HTML: quem foi, onde, o porquê e o que dizia."""
    linhas = [TOPOS[c["estado"]], "", f"👤 <b>Quem:</b> {c['autor']}"]
    if topico:
        linhas.append(f"📍 <b>Onde:</b> {html.escape(topico)}")
    linhas.append(f"🚫 <b>Por quê:</b> {html.escape(c['motivo'])}")
    if (c.get("vezes") or 1) > 1:
        linhas.append(f"🔁 <b>A mesma mensagem, apagada {c['vezes']} vezes</b>")
    if c["texto"]:
        linhas += ["💬 <b>O que dizia:</b>", f"<blockquote>{html.escape(c['texto'])}</blockquote>"]
    if c["estado"] == "apagada":
        linhas += ["", "Não era propaganda? O Devolver ↩️ põe a mensagem de volta, com o nome de quem escreveu."]
    return "\n".join(linhas)


def _nome_do_topico(message):
    """O nome do tópico: a mensagem que o abriu vem como a respondida."""
    criado = getattr(getattr(message, "reply_to_message", None), "forum_topic_created", None)
    return getattr(criado, "name", "") or ("" if message.is_topic_message else "Geral")


def _quem(message):
    if message.sender_chat is not None:
        nome = html.escape(message.sender_chat.title or "um canal")
        return nome + (f" (@{message.sender_chat.username})" if message.sender_chat.username else "")
    autor = message.from_user
    nome = html.escape(" ".join(p for p in (autor.first_name, autor.last_name) if p) or "sem nome")
    return f"{nome} ({mencao_do_usuario(autor)})" if autor.username else mencao_do_usuario(autor)


async def _apagar(chat_id, mensagem):
    try:
        return bool(await bot_instance.delete_message(chat_id, mensagem))
    except Exception as e:
        logger.warning(f"⚠️ [Propaganda] A mensagem não saiu do grupo: {type(e).__name__}")
        return False


def _album(message):
    """As mensagens do álbum desta, que chegam uma a uma em segundos; None quando ela é sozinha."""
    for velho in [nome for nome, a in _albuns.items() if time.monotonic() - a["desde"] > ALBUM_S]:
        del _albuns[velho]
    if not message.media_group_id:
        return None
    album = _albuns[message.media_group_id]
    album["ids"].append(message.message_id)
    return album


async def tirar(message, agora=None):
    """
    Tira a mensagem do Grupo Público quando ela é propaganda de fora, e avisa o Rafael. True: ela saiu, e nenhum outro
    fluxo a vê. A que tem link da Shopee fica, com a pergunta no privado; no tópico de envio, o painel cuida dela.
    """
    if message.chat.type == "private" or message.chat.id != grupo_publico():
        return False
    album = _album(message)
    if album and album["tirado"]:
        return await _apagar(message.chat.id, message.message_id)
    achado = await propaganda(message)
    if not achado:
        return False
    motivo, links, tem_shopee = achado
    texto = (message.text or message.caption or "").strip()[:MAXIMO_DO_TEXTO]
    topico = message.message_thread_id if message.is_topic_message else None
    if tem_shopee and str(topico) in regras.topicos_de_links():
        return False
    autor_id = message.sender_chat.id if message.sender_chat is not None else message.from_user.id
    repetida = None if tem_shopee else _a_mesma_de_antes(autor_id, texto, agora)
    copia = None
    if not repetida and not message.text:
        try:
            # A foto ou o vídeo vai ao privado antes de sair do grupo: depois, não há de onde copiar.
            copia = (await bot_instance.copy_message(ADMIN_ID, message.chat.id, message.message_id)).message_id
        except Exception as e:
            logger.warning(f"⚠️ [Propaganda] A cópia da mídia não saiu: {type(e).__name__}")
    saiu = False
    if not tem_shopee:
        saiu = await _apagar(message.chat.id, message.message_id)
        if album:
            album["tirado"] = saiu
            for outra in album["ids"][:-1]:
                await _apagar(message.chat.id, outra)
    if repetida and saiu:
        _mudar(repetida["id"], vezes=(repetida["vezes"] or 1) + 1)
        await _atualizar_o_aviso(caso(repetida["id"]))
        registro_processos.registrar("bot_mestre", PROCESSO, "apagada", motivo, ok=True)
        return True
    estado = "esperando" if tem_shopee else ("apagada" if saiu else "não apagada")
    c = {"quando": _momento(agora), "chat_id": message.chat.id, "topico": topico, "mensagem": message.message_id,
         "autor_id": autor_id, "autor": _quem(message), "texto": texto, "motivo": motivo,
         "links": json.dumps(links, ensure_ascii=False), "copia": copia, "estado": estado, "vezes": 1}
    c["id"] = _guardar(c, agora)
    aviso = await bot_instance.send_message(ADMIN_ID, montar_aviso(c, _nome_do_topico(message)), parse_mode="HTML",
                                            disable_web_page_preview=True, reply_markup=_botoes(c["id"], estado))
    _mudar(c["id"], aviso=aviso.message_id)
    registro_processos.registrar("bot_mestre", PROCESSO, estado, motivo, ok=estado != "não apagada")
    logger.info(f"🧹 [Propaganda] Mensagem de membro no Grupo Público: {estado} ({motivo}).")
    return saiu


class PropagandaMiddleware(BaseMiddleware):
    """Antes de qualquer fluxo do bot: a propaganda de fora no Grupo Público sai, e nenhum outro handler a vê."""

    async def __call__(self, handler, event, data):
        try:
            if isinstance(event, types.Message) and await tirar(event):
                return None
        except Exception as e:
            # Uma falha aqui nunca segura as mensagens do grupo: elas seguem como antes.
            logger.error(f"❌ [Propaganda] Falha ao conferir uma mensagem: {type(e).__name__}")
            registro_processos.registrar("bot_mestre", PROCESSO, "falhou", type(e).__name__, ok=False)
        return await handler(event, data)


@router.edited_message()
async def mensagem_editada(message: types.Message):
    """Só para o Telegram mandar as editadas: quem confere é o PropagandaMiddleware."""


# --- Os botões do aviso ---

async def _atualizar_o_aviso(c):
    if not c["aviso"]:
        return
    try:
        await bot_instance.edit_message_text(montar_aviso(c), chat_id=ADMIN_ID, message_id=c["aviso"],
                                             parse_mode="HTML", disable_web_page_preview=True,
                                             reply_markup=_botoes(c["id"], c["estado"]))
    except Exception as e:
        logger.warning(f"⚠️ [Propaganda] O aviso do privado não mudou: {type(e).__name__}")


async def devolver(c):
    """A mensagem de volta no mesmo tópico, com o nome de quem escreveu."""
    topo = f"💬 <b>{c['autor']}</b> escreveu:"
    texto = topo + (f"\n\n{html.escape(c['texto'])}" if c["texto"] else "")
    if c["copia"]:
        await bot_instance.copy_message(c["chat_id"], ADMIN_ID, c["copia"], message_thread_id=c["topico"],
                                        caption=texto[:1000], parse_mode="HTML")
    else:
        await bot_instance.send_message(c["chat_id"], texto, message_thread_id=c["topico"], parse_mode="HTML")


@router.callback_query(F.data.startswith(CALLBACK))
async def botao_da_propaganda(callback: types.CallbackQuery):
    """O Devolver ↩️, o Apagar 🗑️ e o Deixar ✅ do aviso, só do Rafael."""
    if callback.from_user is None or callback.from_user.id != ADMIN_ID:
        return
    _prefixo, acao, ident = callback.data.split(":", 2)
    c = caso(int(ident)) if ident.isdigit() else None
    esperado = {"devolver": "apagada", "apagar": "esperando", "deixar": "esperando"}.get(acao)
    if not c or c["estado"] != esperado:
        await callback.answer("Este aviso já foi resolvido.")
        return
    try:
        if acao == "devolver":
            await devolver(c)
        elif acao == "apagar" and not await _apagar(c["chat_id"], c["mensagem"]):
            raise RuntimeError("não apagada")
    except Exception as e:
        logger.warning(f"⚠️ [Propaganda] O {acao} não deu certo: {type(e).__name__}")
        await callback.answer("Não consegui: o Telegram recusou. Faça direto no grupo.", show_alert=True)
        return
    if acao in ("devolver", "deixar"):
        liberar(json.loads(c["links"] or "[]"))
    novo = {"devolver": "devolvida", "apagar": "apagada por você", "deixar": "deixada"}[acao]
    _mudar(c["id"], estado=novo)
    await callback.answer({"devolver": "Devolvida ao grupo ↩️", "apagar": "Apagada 🗑️", "deixar": "Ficou no grupo ✅"}[acao])
    await _atualizar_o_aviso(caso(c["id"]))
    registro_processos.registrar("bot_mestre", PROCESSO, novo, c["motivo"], ok=True)
