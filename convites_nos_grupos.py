"""
Os convites nos grupos dos outros (P452 3, 22/12/2026): em quais grupos a conta principal do Rafael já está e quais deles
deixam as pessoas divulgar.

Em outubro, os convites ficaram sem grupo para mandar: iam muitas mensagens por hora no mesmo grupo, e a conta perdia o
acesso. O Rafael escolheu voltar com eles nos grupos que ele escolher, sabendo do risco para a conta principal, a dona dos
canais. Para ele escolher só entre os que deixam, a leitura daqui diz, de cada grupo com conversa na última semana, se a
conta pode escrever, o que a descrição e a mensagem fixada proíbem, quantas pessoas puseram o convite de um grupo lá (e
ele continua no ar) e se os robôs capturam vídeos dele, que ficam de fora para a fonte não se perder.

Só lê: nada é postado nem respondido. Quem lê é a conta principal, dentro do divulgacao_canal, a pedido do Claude
(olhar_canais.py grupos, pelo olhar_canais.yml), e o resultado, com nomes, só sai cifrado.
DECISOES.md, Divulgação.
"""
import asyncio
import re
from datetime import datetime, timedelta, timezone

DIAS = 7
MENSAGENS_POR_GRUPO = 300
GRUPOS_POR_LEITURA = 40
RESPIRO_S = 0.7                    # entre um grupo e outro, para o Telegram não mandar esperar
LETRAS_DAS_REGRAS = 280
# De quantas pessoas são os convites que ficaram no ar para dizer que o grupo deixa.
MINIMO_DE_PESSOAS = 3

CONVITE = re.compile(r"\b(?:t\.me|telegram\.me|wa\.me|chat\.whatsapp\.com)/", re.IGNORECASE)
_DIVULGAR = r"(?:divulg|propagand|spam|links?\b|convites?\b|autopromo)"
PROIBE = re.compile(
    rf"(?:proibid[oa]s?|vetad[oa]s?|n[ãa]o (?:[ée] |s[ãa]o )?(?:permitid|aceit|pode|divulg|envi|mand|post)|sem |evite )[^.\n]{{0,40}}{_DIVULGAR}"
    rf"|{_DIVULGAR}[^.\n]{{0,60}}(?:proibid|banid|banimento|ban\b|remov|exclu|n[ãa]o (?:[ée] |s[ãa]o )?permitid)"
    rf"|(?:banid|banimento|ban\b|remov|exclu)[^.\n]{{0,60}}{_DIVULGAR}", re.IGNORECASE)

DEIXA, NAO_ESCREVE, E_FONTE, PROIBIDO, NINGUEM_DIVULGA = (
    "as pessoas divulgam e fica no ar", "a conta não pode escrever", "os robôs capturam vídeos dele",
    "a regra do grupo proíbe", "quase ninguém divulga lá")


def _alvo(texto):
    """O grupo como os painéis guardam (id, @, link do Telegram, com ou sem o tópico) no "-100..." ou no "@nome"."""
    texto = str(texto or "")
    ident = re.search(r"-100\d+", texto)
    if ident:
        return ident.group(0)
    nome = re.search(r"(?:t\.me/|@)([A-Za-z]\w{3,})", texto)
    return "@" + nome.group(1).lower() if nome else texto.strip()


def fontes():
    """Os grupos de que os robôs capturam vídeos: os do Espião, as origens do Espelhador, dos Autorais e dos parceiros."""
    import db
    import rotas_espelhador
    alvos = list((db.ler_config("alvos_espiao", {}) or {}).get("alvos", []))
    alvos.append((db.ler_config("autorais_config", {}) or {}).get("origem"))
    for rota in rotas_espelhador.ler().get("rotas", []):
        alvos += rota.get("origens") or []
    try:
        with db.conexao() as conexao:
            alvos += [linha[0] for linha in conexao.execute("SELECT canal_origem FROM parceiros")]
    except Exception:       # sem a tabela dos parceiros, ficam as outras
        pass
    return {_alvo(alvo) for alvo in alvos if alvo}


def _pode_escrever(entidade):
    """Um membro comum pode mandar mensagem no grupo, e a conta não está de fora nem calada lá?"""
    if getattr(entidade, "left", False) or getattr(entidade, "restricted", False):
        return False
    return not any(getattr(direitos, "send_messages", False) for direitos in
                   (getattr(entidade, "default_banned_rights", None), getattr(entidade, "banned_rights", None)) if direitos)


async def _regras(client, entidade):
    """(quantos membros, o intervalo entre mensagens em s, a descrição e a mensagem fixada juntas)."""
    from telethon.tl.functions.channels import GetFullChannelRequest
    from telethon.tl.types import InputMessagePinned
    membros, intervalo, textos = getattr(entidade, "participants_count", None), 0, []
    try:
        cheio = (await client(GetFullChannelRequest(entidade))).full_chat
        membros = getattr(cheio, "participants_count", None) or membros
        intervalo = getattr(cheio, "slowmode_seconds", None) or 0
        textos.append(getattr(cheio, "about", None) or "")
    except Exception:       # o grupo comum não é canal: fica o que a conversa diz
        pass
    try:
        fixada = await client.get_messages(entidade, ids=InputMessagePinned())
        textos.append(getattr(fixada, "message", None) or "")
    except Exception:
        pass
    return membros, intervalo, " | ".join(" ".join(texto.split()) for texto in textos if texto.strip())


async def _administradores(client, entidade):
    """Os ids dos administradores do grupo; vazio quando ele não deixa ver."""
    from telethon.tl.types import ChannelParticipantsAdmins
    try:
        return {pessoa.id for pessoa in await client.get_participants(entidade, filter=ChannelParticipantsAdmins())}
    except Exception:
        return set()


async def ler_um_grupo(client, dialogo, desde, eu, capturados):
    """O que a escolha precisa saber de um grupo, em palavras e números."""
    entidade = dialogo.entity
    membros, intervalo, regras = await _regras(client, entidade)
    administradores = await _administradores(client, entidade)
    mensagens, pessoas, divulgam, convites, minhas = 0, set(), set(), 0, 0
    async for m in client.iter_messages(entidade, limit=MENSAGENS_POR_GRUPO):
        if m.date and m.date < desde:
            break
        if getattr(m, "action", None) is not None:
            continue
        mensagens += 1
        quem = getattr(m, "sender", None)
        ident = getattr(quem, "id", None)
        if ident == eu:
            minhas += 1
        # O administrador, o robô e quem fala em nome do grupo podem o que o membro não pode.
        if quem is None or ident in administradores or getattr(quem, "bot", False) or getattr(quem, "title", None):
            continue
        pessoas.add(ident)
        if ident != eu and CONVITE.search(getattr(m, "message", None) or ""):
            convites += 1
            divulgam.add(ident)
    return {"id": str(dialogo.id), "nome": dialogo.name, "membros": membros, "escreve": _pode_escrever(entidade),
            "intervalo": intervalo, "regras": regras[:LETRAS_DAS_REGRAS], "proibe": bool(PROIBE.search(regras)),
            "fonte": bool({str(dialogo.id), f"@{(getattr(entidade, 'username', None) or '').lower()}"} & capturados),
            "topicos": bool(getattr(entidade, "forum", False)),
            "mensagens": mensagens, "pessoas": len(pessoas), "convites": convites, "divulgam": len(divulgam),
            "minhas": minhas}


def situacao(grupo):
    """Por que o robô pode convidar no grupo (DEIXA) ou não: a 1ª razão que vale."""
    if not grupo["escreve"]:
        return NAO_ESCREVE
    if grupo["fonte"]:
        return E_FONTE
    if grupo["proibe"]:
        return PROIBIDO
    return DEIXA if grupo["divulgam"] >= MINIMO_DE_PESSOAS else NINGUEM_DIVULGA


async def ler_os_grupos(client, dele):
    """
    ([grupo], quantos não abriram) dos grupos dos outros com conversa nos últimos DIAS, sem os do Rafael (dele), os que
    deixam divulgar primeiro e, entre eles, os maiores.
    """
    desde = datetime.now(timezone.utc) - timedelta(days=DIAS)
    eu = getattr(await client.get_me(), "id", None)
    capturados, lidos, sem_abrir = fontes(), [], 0
    async for dialogo in client.iter_dialogs():
        if len(lidos) >= GRUPOS_POR_LEITURA or (dialogo.date and dialogo.date < desde and not dialogo.pinned):
            break
        if not dialogo.is_group or str(dialogo.id) in dele:
            continue
        try:
            grupo = await ler_um_grupo(client, dialogo, desde, eu, capturados)
        except Exception:
            sem_abrir += 1
            continue
        if grupo["mensagens"]:
            lidos.append(grupo)
        await asyncio.sleep(RESPIRO_S)
    ordem = [DEIXA, NINGUEM_DIVULGA, PROIBIDO, E_FONTE, NAO_ESCREVE]
    return sorted(lidos, key=lambda g: (ordem.index(situacao(g)), -(g["membros"] or 0))), sem_abrir


def em_texto(grupos):
    """Os grupos lidos, um por linha, separados pela situação, para o Claude."""
    partes, atual = [], None
    for grupo in grupos:
        agora = situacao(grupo)
        if agora != atual:
            partes += ["", f"## {agora}", ""]
            atual = agora
        extras = ([f"intervalo de {grupo['intervalo']} s"] if grupo["intervalo"] else []) \
            + (["com tópicos"] if grupo["topicos"] else []) \
            + ([f"{grupo['minhas']} mensagem(ns) da conta"] if grupo["minhas"] else [])
        partes.append(f"- {grupo['nome']} ({grupo['id']}), {grupo['membros'] or '?'} membros: {grupo['mensagens']} mensagem(ns) de "
                      f"{grupo['pessoas']} pessoa(s), {grupo['convites']} convite(s) de {grupo['divulgam']} pessoa(s)"
                      + (f"; {', '.join(extras)}" if extras else "")
                      + (f"\n  regras: {grupo['regras']}" if grupo["regras"] else ""))
    return "\n".join(partes).strip()
