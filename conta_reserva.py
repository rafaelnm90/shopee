"""
A conta nova do Rafael se a conta principal dele for banida pelo Telegram (P412 e P413, 18/12/2026).

Hoje só a conta principal, a dona dos canais e grupos dele, pode pôr administradores neles, e
depois de um banimento ninguém mais consegue dar esse poder. Por isso, antes:

- O preparo (preparar, no divulgacao_canal, com a conta principal): em cada canal e grupo de que
  ela é dona, o bot (o do bot_mestre) e a conta do Espião (a do motor_userbot, de outro número)
  ficam administradores com todos os poderes de administrador, inclusive o de pôr
  administradores, porque só se passa à conta nova o poder que se tem. O preparo só acrescenta:
  nenhum poder é tirado, o título fica, e o anônimo nunca é ligado (o bot anônimo num grupo
  falaria como o grupo). A conta do Espião que não pode ser posta direto recebe um convite de uso
  único, guardado só no banco (CHAVE_CONVITES), entra pelo motor_userbot (entrar_pelos_convites),
  e o preparo seguinte a promove. O que já está certo não é mexido: depois da 1ª vez, só lê.
- A marca do banimento (CHAVE_BANIDA): a sessão da conta principal recusada pelo Telegram como
  conta desativada (conferir_a_sessao, no divulgacao_canal) ou o privado dele recusado como conta
  desativada (o bot_mestre, em cada envio a ele). Com ela, o alertas.py tem um grave, o
  diagnóstico fica vermelho (o e-mail do GitHub), e o Claude vê na retomada. O aviso não vai ao
  privado da conta banida, que fecha com o banimento.

Quem usa: divulgacao_canal (preparo e sessão), motor_userbot (a conta do Espião e os convites),
bot_mestre (a marca pelo privado), alertas e checkup (o estado). Nada de nome, @, link ou id vai
para o log: só números e estados fixos.
"""
import asyncio
import inspect
import logging
import os
from datetime import datetime, timedelta

import db
import registro_processos

logger = logging.getLogger("Conta_Reserva")

CHAVE_BANIDA = "conta_principal_banida"     # {por: momento}: "sessão" (divulgacao_canal), "bot" (bot_mestre)
CHAVE_PREPARO = "conta_reserva_preparo"     # o último preparo: momento, estados por quem e se espera algo
CHAVE_ESPIAO = "conta_do_espiao"            # {"user_id": ...}: a conta do motor_userbot, anotada por ela
CHAVE_CONVITES = "conta_reserva_convites"   # {chat_id: {"link", "ate"}}: só no banco, nunca no log
CHAVE_ENTRADAS = "conta_reserva_entradas"   # as entradas da conta do Espião pelos convites, só estados

# Quem fica com os poderes: o bot (pelo número antes do ":" do TELEGRAM_TOKEN) e a conta do Espião.
QUEM = ("bot", "espiao")

# Os poderes que o preparo dá, por tipo de conversa (os nomes do ChatAdminRights do Telethon), além
# dos que a conta já tem. O anônimo fica de fora.
PODERES_NO_CANAL = ("change_info", "post_messages", "edit_messages", "delete_messages", "invite_users",
                    "manage_call", "post_stories", "edit_stories", "delete_stories", "add_admins")
PODERES_NO_GRUPO = ("change_info", "delete_messages", "ban_users", "invite_users", "pin_messages",
                    "manage_call", "add_admins")
PODER_DOS_TOPICOS = "manage_topics"
PODER_DE_POR = "add_admins"

# Os estados de cada conta em cada conversa (palavras fixas, para o checkup e o log).
JA_TINHA = "já tinha"
GANHOU = "ganhou os poderes"
GANHOU_SO_O_DE_POR = "ganhou só o de pôr administradores"
VIROU = "virou administradora"
DONA = "é a dona"
CONVIDADA = "convidada"
SEM_A_CONTA = "sem a conta"
MESMA_CONTA = "a mesma conta da principal"
GRUPO_BASICO = "grupo básico"
CERTOS = (JA_TINHA, GANHOU, GANHOU_SO_O_DE_POR, VIROU, DONA)
# A conta do Espião que é a própria conta principal fica sem a reserva dela, como o Rafael decidiu (P416: fica
# como está). Não há o que esperar dela: o preparo não fica pendente por ela (senão rodava de 30 em 30 min o
# dia todo) e o checkup não a conta como problema.
ACEITOS = CERTOS + (MESMA_CONTA,)

# O preparo roda ao subir (ESPERA_AO_SUBIR) e de PREPARO_EM_PREPARO; com convite ou recusa de
# leitura esperando, de novo em PREPARO_PENDENTE (a conta do Espião entra pelo convite nesse meio).
ESPERA_AO_SUBIR = 180
PREPARO_EM_PREPARO = timedelta(hours=6)
PREPARO_PENDENTE = timedelta(minutes=30)
VALIDADE_DO_CONVITE = timedelta(days=2)
TITULO_DO_CONVITE = "Reserva"
# A sessão da conta principal é conferida de CONFERENCIA_DA_SESSAO (só lendo a própria conta).
CONFERENCIA_DA_SESSAO = timedelta(minutes=15)
# A conta do Espião confere os convites de ENTRADAS_A_CADA.
ENTRADAS_A_CADA = timedelta(minutes=10)


def _agora(agora=None):
    return agora or datetime.now()


def _momento(agora=None):
    return _agora(agora).strftime("%Y-%m-%d %H:%M:%S")


# --- A marca do banimento ---

def marcar_banida(por, agora=None):
    """A conta principal recusada como desativada por quem a viu ("sessão" ou "bot"). True se a marca é nova."""
    def mudar(marcas):
        nova = not marcas
        marcas.setdefault(por, _momento(agora))
        return nova

    nova = bool(db.atualizar_config(CHAVE_BANIDA, mudar))
    if nova:
        logger.error(f"🚨 [Conta nova] A conta principal foi recusada como desativada (por: {por}).")
        registro_processos.registrar("conta_nova", "conta nova: banimento visto", "marcada", por, ok=False)
    return nova


def desmarcar(por):
    """Quem tinha marcado viu a conta principal de pé de novo: a marca dele sai."""
    marcas = db.ler_config(CHAVE_BANIDA, {}) or {}
    if por not in marcas:
        return False

    db.atualizar_config(CHAVE_BANIDA, lambda marcas: marcas.pop(por, None))
    logger.info(f"✅ [Conta nova] A conta principal respondeu de novo (por: {por}).")
    return True


def banida():
    """{por: momento} das marcas de agora; vazio com a conta principal de pé."""
    return dict(db.ler_config(CHAVE_BANIDA, {}) or {})


def erro_de_conta_desativada(erro):
    """O envio do bot recusado porque a conta de destino está desativada (banida ou apagada)."""
    return "user is deactivated" in str(erro).lower()


async def conferir_a_sessao(client):
    """
    A conta principal lida por ela mesma (divulgacao_canal). Recusada como desativada (UserDeactivatedBan ou
    UserDeactivated), marca o banimento; lida, tira a marca da sessão. A sessão que só caiu (AuthKeyUnregistered,
    SessionRevoked) não é banimento e não muda a marca. True de pé, False banida, None sem saber.
    """
    from telethon import errors, functions, types
    try:
        await client(functions.users.GetUsersRequest([types.InputUserSelf()]))
    except (errors.UserDeactivatedBanError, errors.UserDeactivatedError):
        marcar_banida("sessão")
        return False
    except Exception as erro:
        logger.warning(f"⚠️ [Conta nova] Não consegui ler a conta principal: {type(erro).__name__}.")
        return None
    desmarcar("sessão")
    return True


async def loop_da_sessao(client):
    while True:
        try:
            await conferir_a_sessao(client)
        except Exception as erro:
            logger.warning(f"⚠️ [Conta nova] A conferência da sessão falhou: {type(erro).__name__}.")
        await asyncio.sleep(CONFERENCIA_DA_SESSAO.total_seconds())


# --- Quem recebe os poderes ---

def id_do_bot():
    """O número do bot do bot_mestre: o que vem antes do ":" no TELEGRAM_TOKEN."""
    token = os.getenv("TELEGRAM_TOKEN", "")
    numero = token.split(":", 1)[0]
    return int(numero) if numero.isdigit() else None


def anotar_a_conta_do_espiao(user_id, usuario=None):
    """
    A conta do motor_userbot se anota ao subir (o id e o @, só no banco), para o preparo saber a quem dar os
    poderes e achá-la mesmo sem ter falado com ela.
    """
    if not user_id:
        return
    nova = {"user_id": int(user_id), "usuario": usuario or ""}
    if (db.ler_config(CHAVE_ESPIAO, {}) or {}) != nova:
        db.salvar_config(CHAVE_ESPIAO, nova)


def contas_da_reserva(id_da_principal):
    """{quem: user_id ou None} das contas que ficam com os poderes; a igual à principal não conta."""
    contas = {"bot": id_do_bot(), "espiao": (db.ler_config(CHAVE_ESPIAO, {}) or {}).get("user_id")}
    return {quem: (user_id if user_id and user_id != id_da_principal else None) for quem, user_id in contas.items()}


# --- Os poderes ---

def campos_dos_poderes():
    """Os nomes dos poderes do ChatAdminRights do Telethon instalado."""
    from telethon.tl import types
    return [nome for nome in inspect.signature(types.ChatAdminRights.__init__).parameters if nome != "self"]


def poderes_queridos(atuais, conversa):
    """
    {poder: bool} com os poderes de agora (atuais: o ChatAdminRights da conta, ou None) e os do tipo da
    conversa (canal ou grupo, com os tópicos no grupo que os tem). Nada que a conta tem sai, e o anônimo fica
    como está.
    """
    canal = bool(getattr(conversa, "broadcast", False))
    queridos = set(PODERES_NO_CANAL if canal else PODERES_NO_GRUPO)
    if not canal and getattr(conversa, "forum", False):
        queridos.add(PODER_DOS_TOPICOS)
    return {campo: bool(getattr(atuais, campo, False)) or campo in queridos for campo in campos_dos_poderes()}


def so_o_de_por(atuais):
    """Os poderes de agora com o de pôr administradores: a 2ª tentativa, quando o conjunto inteiro é recusado."""
    poderes = {campo: bool(getattr(atuais, campo, False)) for campo in campos_dos_poderes()}
    poderes[PODER_DE_POR] = True
    return poderes


async def _convidar(client, conversa, agora=None):
    """Um convite de uso único para a conta do Espião, guardado só no banco. O estado."""
    from telethon import functions
    convite = await client(functions.messages.ExportChatInviteRequest(
        peer=conversa, expire_date=_agora(agora) + VALIDADE_DO_CONVITE, usage_limit=1, title=TITULO_DO_CONVITE))
    link = getattr(convite, "link", "") or ""
    if not link:
        return "convite sem link"

    def guardar(convites):
        convites[str(conversa.id)] = {"link": link, "ate": _momento(_agora(agora) + VALIDADE_DO_CONVITE)}

    db.atualizar_config(CHAVE_CONVITES, guardar)
    return CONVIDADA


async def dar_os_poderes(client, conversa, usuario, convidar=False, agora=None):
    """
    O estado de usuario (um InputUser) na conversa (um Channel, canal ou supergrupo) depois de dar a ele os
    poderes de administrador (poderes_queridos). Fora da conversa, com convidar, recebe o convite.
    """
    from telethon import errors, functions, types
    try:
        participante = (await client(functions.channels.GetParticipantRequest(conversa, usuario))).participant
    except errors.UserNotParticipantError:
        participante = None
    except errors.RPCError as erro:
        return f"leitura recusada ({type(erro).__name__})"
    tipo = type(participante).__name__ if participante is not None else ""
    if tipo == "ChannelParticipantCreator":
        return DONA
    atuais = getattr(participante, "admin_rights", None) if tipo == "ChannelParticipantAdmin" else None
    # Quem já pode pôr administradores fica como está: o Telegram pode deixar de fora um poder que não vale na
    # conversa, e o preparo seguinte não mexe de novo por ele.
    if atuais is not None and getattr(atuais, PODER_DE_POR, False):
        return JA_TINHA
    queridos = poderes_queridos(atuais, conversa)
    titulo = getattr(participante, "rank", None) or ""
    recusa = ""
    for poderes in (queridos, so_o_de_por(atuais)):
        try:
            await client(functions.channels.EditAdminRequest(
                channel=conversa, user_id=usuario, admin_rights=types.ChatAdminRights(**poderes), rank=titulo))
        except errors.RightForbiddenError as erro:
            recusa = type(erro).__name__
            continue
        except (errors.UserNotMutualContactError, errors.UserPrivacyRestrictedError,
                errors.UserNotParticipantError) as erro:
            if convidar and atuais is None:
                return await _convidar(client, conversa, agora)
            return f"recusado ({type(erro).__name__})"
        except errors.RPCError as erro:
            return f"recusado ({type(erro).__name__})"
        if atuais is None:
            return VIROU
        return GANHOU if poderes is queridos else GANHOU_SO_O_DE_POR
    return f"recusado ({recusa})"


async def conversas_da_dona(client):
    """As conversas (canais e grupos) de que a conta é dona, como entidades do Telethon."""
    conversas = []
    async for dialogo in client.iter_dialogs():
        entidade = dialogo.entity
        if not (dialogo.is_group or dialogo.is_channel):
            continue
        if getattr(entidade, "left", False) or getattr(entidade, "deactivated", False):
            continue
        if getattr(entidade, "creator", False):
            conversas.append(entidade)
    return conversas


async def _achar_as_contas(client, conversas, contas, usuario_do_espiao):
    """
    {quem: InputUser ou None}. A conta principal conhece o bot pelo privado com ele; a do Espião, pelos
    administradores das conversas (lidos aqui, como o registro dos administradores) ou, sem eles, pelo @ dela.
    """
    from telethon.tl.types import ChannelParticipantsAdmins
    for conversa in conversas:
        try:
            async for _ in client.iter_participants(conversa, filter=ChannelParticipantsAdmins):
                pass
        except Exception:
            continue
    usuarios = {}
    for quem, user_id in contas.items():
        if not user_id:
            continue
        for alvo in (user_id, f"@{usuario_do_espiao}" if quem == "espiao" and usuario_do_espiao else None):
            if alvo is None:
                continue
            try:
                usuarios[quem] = await client.get_input_entity(alvo)
                break
            except (ValueError, TypeError):
                usuarios[quem] = None
    return usuarios


@registro_processos.anotar("divulgacao", "conta nova: preparo")
async def preparar(client, agora=None):
    """
    O preparo (o docstring do módulo), com a conta principal. Grava em CHAVE_PREPARO o momento, quantas
    conversas, os estados de cada conta ({quem: {estado: quantas}}) e se algo espera (convite ou recusa).
    """
    from telethon.tl import types
    from telethon.tl.functions.users import GetUsersRequest
    eu = (await client(GetUsersRequest([types.InputUserSelf()])))[0]
    contas = contas_da_reserva(eu.id)
    espiao = db.ler_config(CHAVE_ESPIAO, {}) or {}
    espiao_eh_a_principal = espiao.get("user_id") == eu.id
    if espiao_eh_a_principal:
        logger.info("🛡️ [Conta nova] A conta do Espião é a mesma da conta principal: fica sem a reserva dela (P416).")
    conversas = await conversas_da_dona(client)
    usuarios = await _achar_as_contas(client, conversas, contas, espiao.get("usuario"))
    estados = {quem: {} for quem in QUEM}
    for conversa in conversas:
        for quem in QUEM:
            if contas.get(quem) is None:
                estado = MESMA_CONTA if quem == "espiao" and espiao_eh_a_principal else SEM_A_CONTA
            elif isinstance(conversa, types.Chat):
                estado = GRUPO_BASICO
            elif usuarios.get(quem) is None:
                estado = "conta desconhecida"
            else:
                try:
                    estado = await dar_os_poderes(client, conversa, usuarios[quem], convidar=(quem == "espiao"),
                                                  agora=agora)
                except Exception as erro:
                    estado = f"falhou ({type(erro).__name__})"
            estados[quem][estado] = estados[quem].get(estado, 0) + 1
    pendente = any(estado not in ACEITOS for por_quem in estados.values() for estado in por_quem)
    db.salvar_config(CHAVE_PREPARO, {"momento": _momento(agora), "conversas": len(conversas),
                                     "estados": estados, "pendente": pendente})
    resumo = "; ".join(f"{quem}: " + ", ".join(f"{estado} {n}" for estado, n in sorted(por.items()))
                       for quem, por in estados.items())
    logger.info(f"🛡️ [Conta nova] Preparo em {len(conversas)} conversa(s) da conta principal. {resumo}.")
    return estados


async def loop_do_preparo(client):
    """O preparo ao subir e depois de tempo em tempo; com algo esperando, de novo mais cedo."""
    await asyncio.sleep(ESPERA_AO_SUBIR)
    while True:
        espera = PREPARO_EM_PREPARO
        try:
            await preparar(client)
            if (db.ler_config(CHAVE_PREPARO, {}) or {}).get("pendente"):
                espera = PREPARO_PENDENTE
        except Exception as erro:
            logger.warning(f"⚠️ [Conta nova] O preparo falhou: {type(erro).__name__}.")
            espera = PREPARO_PENDENTE
        await asyncio.sleep(espera.total_seconds())


# --- A conta do Espião entra pelos convites (motor_userbot) ---

def _hash_do_convite(link):
    final = (link or "").rstrip("/").rsplit("/", 1)[-1]
    return final[1:] if final.startswith("+") else final.removeprefix("joinchat/")


async def entrar_pelos_convites(client, agora=None):
    """
    A conta do Espião entra nas conversas pelos convites do preparo, um a um. Cada convite sai do banco depois
    da tentativa (o preparo seguinte faz outro, se precisar). {estado: quantos} desta vez.
    """
    from telethon import errors, functions
    convites = db.ler_config(CHAVE_CONVITES, {}) or {}
    estados = {}
    for chat_id, item in list(convites.items()):
        try:
            await client(functions.messages.ImportChatInviteRequest(_hash_do_convite(item.get("link"))))
            estado = "entrou"
        except errors.UserAlreadyParticipantError:
            estado = "já estava"
        except errors.FloodWaitError:
            break
        except (errors.InviteHashExpiredError, errors.InviteHashInvalidError):
            estado = "convite vencido"
        except errors.RPCError as erro:
            estado = f"recusado ({type(erro).__name__})"

        db.atualizar_config(CHAVE_CONVITES, lambda atuais, chave=chat_id: atuais.pop(chave, None))
        estados[estado] = estados.get(estado, 0) + 1
    if estados:
        db.salvar_config(CHAVE_ENTRADAS, {"momento": _momento(agora), "estados": estados})
        logger.info("🛡️ [Conta nova] Convites da reserva: "
                    + ", ".join(f"{estado} {n}" for estado, n in sorted(estados.items())) + ".")
        registro_processos.registrar("espiao", "conta nova: entrada pelo convite", "concluído",
                                     ", ".join(sorted(estados)), ok=True)
    return estados


async def loop_das_entradas(client):
    while True:
        try:
            await entrar_pelos_convites(client)
        except Exception as erro:
            logger.warning(f"⚠️ [Conta nova] A entrada pelos convites falhou: {type(erro).__name__}.")
        await asyncio.sleep(ENTRADAS_A_CADA.total_seconds())


# --- O estado, para o checkup e o alertas ---

def resumo_do_preparo():
    """
    O último preparo em palavras e números (sem nomes): (linha, problema). problema: o que não ficou certo, ou
    "" quando o bot e a conta do Espião têm os poderes em todas as conversas.
    """
    preparo = db.ler_config(CHAVE_PREPARO, {}) or {}
    if not preparo:
        return "o preparo ainda não rodou", "o preparo ainda não rodou"
    conversas = preparo.get("conversas", 0)
    partes, faltas = [], []
    for quem, nome in (("bot", "bot"), ("espiao", "conta do Espião")):
        por = (preparo.get("estados") or {}).get(quem, {})
        if por and set(por) == {MESMA_CONTA}:
            partes.append(f"{nome}: a mesma da conta principal, sem a reserva dela (P416)")
            continue
        certas = sum(n for estado, n in por.items() if estado in CERTOS)
        partes.append(f"{nome} com o poder em {certas} de {conversas}")
        outras = {estado: n for estado, n in por.items() if estado not in ACEITOS}
        if outras:
            faltas.append(f"{nome}: " + ", ".join(f"{estado} {n}" for estado, n in sorted(outras.items())))
    linha = f"{'; '.join(partes)} (preparo de {preparo.get('momento', '?')})"
    return linha, "; ".join(faltas)
