"""
Os convites nos grupos dos outros (P452 3, 22/12/2026): em quais grupos a conta principal do Rafael já está, quais deixam
as pessoas divulgar e, nos que ele escolher, 1 convite leve por dia.

Em outubro, os convites ficaram sem grupo para mandar: iam muitas mensagens por hora no mesmo grupo, com um muro de
emojis, e a conta perdia o acesso. O Rafael escolheu voltar com eles nos grupos que ele escolher, sabendo do risco para a
conta principal, a dona dos canais. Para o risco ser o menor possível:

- a leitura (ler_os_grupos) diz, de cada grupo com conversa na última semana, se a conta pode escrever, o que a descrição
  e a mensagem fixada proíbem, quantas pessoas puseram o convite de um grupo lá (e ele continua no ar) e se os robôs
  capturam vídeos dele, que ficam de fora para a fonte não se perder. Só lê;
- o convite só vai aos grupos marcados na tela Convites nos Grupos 📣 (painel_convites), no máximo 1 por dia em cada um,
  das 9h às 21h, com bastante tempo entre um grupo e outro, e com três assuntos que se revezam: o Baixador, o Buscador e
  os vídeos do Canal Afiliados (ASSUNTOS), escritos pela IA dentro das regras do textos_dos_canais;
- o grupo que apaga 2 convites seguidos, que proíbe ou em que a conta não escreve mais sai da lista, com um aviso;
- no 1º sinal de spam do Telegram (PeerFlood), tudo para por 7 dias; no 2º, desliga até o Rafael ligar de novo.

Quem lê e manda é a conta principal, dentro do divulgacao_canal (loop_dos_convites). Os nomes dos grupos ficam só no banco
(chave CHAVE) e no privado; no registro, o grupo vai só como apelido. O Claude lê o resultado cifrado (olhar_canais.py
grupos) e, com a resposta do Rafael, marca e liga pela linha de comando:

    python3 convites_nos_grupos.py ligar    # marca os grupos que deixam e liga (no servidor, pelo avisar.yml)
    python3 convites_nos_grupos.py parar    # para de convidar, sem desmarcar ninguém

DECISOES.md, Divulgação.
"""
import asyncio
import html
import logging
import random
import re
import sys
from datetime import datetime, timedelta, timezone

import db
import registro_processos
import servico_apify
import textos_dos_canais

logger = logging.getLogger("Convites")

# --- A leitura ---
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
    """Os grupos de que os robôs capturam vídeos: os do Espião, o do pack, as origens do Espelhador, dos Autorais e dos parceiros."""
    import rotas_espelhador
    alvos = list((db.ler_config("alvos_espiao", {}) or {}).get("alvos", []))
    alvos.append((db.ler_config("autorais_config", {}) or {}).get("origem"))
    alvos.append((db.ler_config("pack_de_videos", {}) or {}).get("grupo"))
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


# --- Os envios ---
CHAVE = "convites_nos_grupos"
ROBO = "divulgacao"
PROCESSO = "convite nos grupos"
FORMATO = "%Y-%m-%d %H:%M:%S"

JANELA = (9, 21)                              # a hora em que um convite pode sair
ESPERA_NO_GRUPO = timedelta(hours=23)         # 1 por dia em cada grupo, sem cair sempre na mesma hora
ENTRE_UM_E_OUTRO = (50, 110)                  # minutos entre dois convites, em grupos diferentes
COMECO_DO_DIA = 45                            # até quantos minutos depois da abertura da janela sai o 1º do dia
POR_DIA, POR_DIA_NO_COMECO, COMECO = 8, 4, timedelta(days=7)
APAGADOS_PARA_SAIR, FALHAS_PARA_SAIR = 2, 3
PARADA_DO_SPAM, PARADAS_PARA_DESLIGAR = timedelta(days=7), 2
LEITURA_VALE = timedelta(days=7)
ESPERA_DO_LACO = 30

GRUPO_PUBLICO = "https://t.me/GrupoPublicoAfiliados"
CANAL_AFILIADOS = "https://t.me/shopee_video_afiliado"
BUSCADOR = "https://t.me/centraldeachadinhosvip"
LETRAS_DO_CONVITE = 320
PEDIDO_DO_CONVITE = (
    "Escreva um convite curto (até 220 letras), em português do Brasil, para um grupo do Telegram de afiliados da Shopee. "
    "Quem fala é a pessoa que cuida do que está sendo indicado, como quem conta a um colega de uma ferramenta útil. "
    "O que é: {o_que_e} É de graça. Use só esses fatos, no máximo 2 emojis e nenhuma palavra inteira em maiúsculas; "
    "varie o começo e não use urgência. Entregue só o convite, sem aspas e sem link.")


def _do_baixador():
    from faxina_baixador import TOPICO_DOWNLOADER
    sites = "do TikTok, do Pinterest e do Instagram"
    if servico_apify.shopee_video_entrega():
        sites = "da Shopee Vídeo, " + sites
    return (f"um robô que baixa vídeos {sites} sem marca d'água: a pessoa cola o link no tópico e recebe o arquivo pronto "
            "para postar.",
            f"Tem um robô no nosso grupo que baixa vídeos {sites} sem marca d'água: é só colar o link. De graça.",
            f"{GRUPO_PUBLICO}/{TOPICO_DOWNLOADER}")


def _do_buscador():
    return ("um robô que acha produtos da Shopee: a pessoa escreve o nome do produto ou cola o link dele e recebe as "
            "ofertas bem avaliadas, com o preço.",
            "Temos um robô que procura produtos na Shopee: você escreve o nome e ele devolve as ofertas bem avaliadas, com "
            "o preço. De graça.", BUSCADOR)


def _dos_videos():
    return ("um canal com vídeos de produtos da Shopee, cada um com o link do produto, para o afiliado baixar e postar.",
            "Nosso canal tem vídeos de produtos da Shopee, cada um com o link do produto, para quem divulga. De graça.",
            CANAL_AFILIADOS)


# Os assuntos, na ordem em que se revezam em cada grupo: (o que é, para a IA; o convite sem a IA; o link).
ASSUNTOS = {"baixador": _do_baixador, "vídeos": _dos_videos, "buscador": _do_buscador}


def _vazio():
    return {"ligado": False, "ligado_em": "", "grupos": {}, "lido_em": "", "pedir_leitura": False, "proximo_em": "",
            "dia": "", "enviados": 0, "dia_sorteado": "", "parado_ate": "", "paradas": 0}


def ler():
    """O estado dos convites, com o que falta no lugar."""
    return {**_vazio(), **(db.ler_config(CHAVE, {}) or {})}


def _quando(texto):
    return datetime.strptime(texto, FORMATO) if texto else None


def _mudar(alterar):
    """Muda o estado sem apagar o que o outro processo (o painel ou a conta) gravou no meio."""
    def completo(dados):
        for chave, valor in _vazio().items():
            dados.setdefault(chave, valor)
        return alterar(dados)
    return db.atualizar_config(CHAVE, completo)


def _mudar_o_grupo(ident, alterar):
    """Muda um grupo da lista; devolve o que alterar(grupo) devolver, ou None se ele não está lá."""
    def no_estado(estado):
        grupo = estado["grupos"].get(str(ident))
        return None if grupo is None else alterar(grupo)
    return _mudar(no_estado)


def marcar(ident, escolhido):
    """O Rafael marcou ou desmarcou o grupo; marcado de novo, a contagem dos apagados recomeça."""
    _mudar_o_grupo(ident, lambda grupo: grupo.update(escolhido=escolhido, fora="", apagados=0, falhas=0))


def pode_escolher(grupo):
    """O grupo aparece para o Rafael marcar: a conta escreve lá, a regra não proíbe e não é fonte dos vídeos."""
    return grupo.get("situacao") in (DEIXA, NINGUEM_DIVULGA)


def marcar_os_que_deixam():
    """Marca todos os grupos em que as pessoas divulgam. Devolve quantos ficaram marcados."""
    def alterar(estado):
        for grupo in estado["grupos"].values():
            if grupo.get("situacao") == DEIXA and not grupo.get("fora"):
                grupo["escolhido"] = True
        return sum(bool(grupo.get("escolhido")) for grupo in estado["grupos"].values())
    return _mudar(alterar) or 0


def ligar(agora=None):
    """Liga os convites e zera a parada de antes: quem liga de novo é o Rafael."""
    momento = (agora or datetime.now()).strftime(FORMATO)

    def alterar(estado):
        if not estado["ligado"]:
            estado["ligado_em"] = momento
        estado.update(ligado=True, parado_ate="", paradas=0)
    _mudar(alterar)


def parar():
    _mudar(lambda estado: estado.update(ligado=False))


def pedir_leitura():
    _mudar(lambda estado: estado.update(pedir_leitura=True))


def guardar_a_leitura(lidos, agora=None):
    """
    A leitura no banco: o grupo novo entra desmarcado, o conhecido ganha os números de agora, e o que sumiu da semana sai,
    se não estava marcado. Devolve [(nome, por quê)] dos marcados que não servem mais e saíram dos convites.
    """
    momento = (agora or datetime.now()).strftime(FORMATO)

    def alterar(estado):
        antes, novos, sairam = estado["grupos"], {}, []
        for lido in lidos:
            grupo = {**antes.get(lido["id"], {"escolhido": False}), "nome": lido["nome"], "membros": lido["membros"],
                     "situacao": situacao(lido), "divulgam": lido["divulgam"], "mensagens": lido["mensagens"]}
            if grupo.get("escolhido") and not grupo.get("fora") and not pode_escolher(grupo):
                grupo["fora"] = grupo["situacao"]
                sairam.append((grupo["nome"], grupo["situacao"]))
            novos[lido["id"]] = grupo
        for ident, grupo in antes.items():
            if ident not in novos and grupo.get("escolhido"):
                novos[ident] = grupo
        estado.update(grupos=novos, lido_em=momento, pedir_leitura=False)
        return sairam
    return _mudar(alterar) or []


def limite_do_dia(estado, agora):
    """Quantos convites cabem hoje: menos na 1ª semana, para a conta não sair do zero de uma vez."""
    comeco = _quando(estado["ligado_em"])
    return POR_DIA_NO_COMECO if comeco and agora - comeco < COMECO else POR_DIA


def da_vez(estado, agora):
    """O id do grupo que recebe um convite agora, o que espera há mais tempo; None fora da hora ou sem ninguém na vez."""
    if not estado["ligado"] or not JANELA[0] <= agora.hour < JANELA[1]:
        return None
    if any(estado[espera] and agora < _quando(estado[espera]) for espera in ("parado_ate", "proximo_em")):
        return None
    if estado["dia"] == agora.strftime("%Y-%m-%d") and estado["enviados"] >= limite_do_dia(estado, agora):
        return None
    prontos = [(grupo.get("ultimo_em") or "", ident) for ident, grupo in estado["grupos"].items()
               if grupo.get("escolhido") and not grupo.get("fora")
               and (not grupo.get("ultimo_em") or agora - _quando(grupo["ultimo_em"]) >= ESPERA_NO_GRUPO)]
    return min(prontos)[1] if prontos else None


def sortear_o_comeco(agora, sorte=random):
    """O 1º convite do dia sai numa hora sorteada, uma vez por dia: às 9h em ponto, todo dia, só um robô manda."""
    hoje = agora.strftime("%Y-%m-%d")
    comeco = (agora + timedelta(minutes=sorte.randint(0, COMECO_DO_DIA))).strftime(FORMATO)
    _mudar(lambda estado: estado.update(dia_sorteado=hoje, proximo_em=max(estado["proximo_em"], comeco)))


def assunto_seguinte(de_antes):
    """O assunto do próximo convite do grupo, no rodízio: nunca o mesmo duas vezes seguidas."""
    nomes = list(ASSUNTOS)
    return nomes[(nomes.index(de_antes) + 1) % len(nomes)] if de_antes in nomes else nomes[0]


def _erra(texto):
    """O texto do convite não serve: promete, manda procurar o link, traz um link ou passa do tamanho."""
    return textos_dos_canais.erra(texto) or CONVITE.search(texto) or "http" in texto or len(texto) > LETRAS_DO_CONVITE


async def texto_do_convite(assunto, gerar=None):
    """O convite inteiro: a frase da IA (ou a de reserva) e o link."""
    if gerar is None:
        from api_gemini import gerar_texto_gemini as gerar
    o_que_e, reserva, link = ASSUNTOS[assunto]()
    pedido = PEDIDO_DO_CONVITE.format(o_que_e=o_que_e) + textos_dos_canais.REGRA_DO_CONVITE
    frase = await textos_dos_canais.conferido(gerar, pedido, _erra, reserva)
    return f"{frase.strip()}\n\n👉 {link}"


async def _avisar(texto):
    """O aviso no privado do Rafael; sem ele, o registro já diz o que houve."""
    import avisar_rafael
    try:
        await asyncio.to_thread(avisar_rafael.mandar_texto, texto, True)
    except Exception as e:
        logger.warning(f"⚠️ [Convites] O aviso não saiu: {type(e).__name__}")


async def _tirar(ident, motivo):
    """O grupo sai dos convites, com o aviso ao Rafael; só volta se ele o marcar de novo."""
    def alterar(grupo):
        grupo["fora"] = motivo
        return grupo.get("nome")
    nome = _mudar_o_grupo(ident, alterar) or "um grupo"
    registro_processos.registrar(ROBO, PROCESSO, "grupo saiu da lista", motivo, origem=ident)
    await _avisar(f"📣 <b>Convites nos Grupos:</b> parei de convidar em <b>{html.escape(nome)}</b>, porque {motivo}.")


def _contar_o_apagado(ident, sumiu):
    """Quantos convites seguidos o grupo apagou, contando o último (sumiu ou continua lá)."""
    def alterar(grupo):
        grupo.update(apagados=(grupo.get("apagados") or 0) + 1 if sumiu else 0, ultima_mensagem=None)
        return grupo["apagados"]
    return _mudar_o_grupo(ident, alterar) or 0


def _contar_a_falha(ident, agora):
    """Quantas vezes seguidas o envio falhou no grupo; o próximo convite, em qualquer um, espera a folga de sempre."""
    def alterar(grupo):
        grupo["falhas"] = (grupo.get("falhas") or 0) + 1
        return grupo["falhas"]
    _esperar(agora, timedelta(minutes=ENTRE_UM_E_OUTRO[0]))
    return _mudar_o_grupo(ident, alterar) or 0


def _esperar(agora, quanto):
    """Nenhum convite, em grupo nenhum, antes de passar esse tempo."""
    _mudar(lambda estado: estado.update(proximo_em=(agora + quanto).strftime(FORMATO)))


async def _parar_pelo_spam(ident, agora):
    """O Telegram marcou a conta (PeerFlood): tudo para por PARADA_DO_SPAM; na 2ª vez, desliga até o Rafael ligar."""
    ate = agora + PARADA_DO_SPAM

    def alterar(estado):
        estado["paradas"] = estado["paradas"] + 1
        desligou = estado["paradas"] >= PARADAS_PARA_DESLIGAR
        estado.update(parado_ate=ate.strftime(FORMATO), ligado=not desligou)
        return desligou
    desligou = _mudar(alterar)
    registro_processos.registrar(ROBO, PROCESSO, "parado pelo Telegram", "PeerFlood", ok=False, origem=ident)
    await _avisar("⚠️ <b>Convites nos Grupos:</b> o Telegram avisou que a sua conta está mandando convites demais. "
                  + ("Foi a 2ª vez, e desliguei os convites. Eles só voltam se você ligar de novo na tela deles."
                     if desligou else f"Parei todos até {ate:%d/%m}, para proteger a conta, e volto com eles sozinho depois disso."))


def _anotar_o_envio(ident, assunto, mensagem, agora, sorte):
    def alterar(estado):
        hoje = agora.strftime("%Y-%m-%d")
        estado["enviados"] = estado["enviados"] + 1 if estado["dia"] == hoje else 1
        estado.update(dia=hoje, proximo_em=(agora + timedelta(minutes=sorte.randint(*ENTRE_UM_E_OUTRO))).strftime(FORMATO))
        grupo = estado["grupos"].setdefault(ident, {"escolhido": True})
        grupo.update(ultimo_em=agora.strftime(FORMATO), ultima_mensagem=mensagem, assunto=assunto, falhas=0)
    _mudar(alterar)


async def convidar(client, trava, ident, agora=None, sorte=random, gerar=None):
    """
    Manda o convite da vez no grupo, depois de ver se o de antes continua lá. Devolve "enviado" ou por que não foi. O que
    o Telegram recusa muda a lista (o grupo sai) ou para tudo (o sinal de spam).
    """
    from telethon import errors
    agora = agora or datetime.now()
    grupo = ler()["grupos"].get(ident) or {}
    try:
        entidade = await client.get_entity(int(ident))
        if grupo.get("ultima_mensagem"):
            sumiu = await client.get_messages(entidade, ids=grupo["ultima_mensagem"]) is None
            if _contar_o_apagado(ident, sumiu) >= APAGADOS_PARA_SAIR:
                await _tirar(ident, f"o grupo apagou os últimos {APAGADOS_PARA_SAIR} convites")
                return "o grupo apaga"
        assunto = assunto_seguinte(grupo.get("assunto"))
        texto = await texto_do_convite(assunto, gerar)
        async with trava:
            mensagem = await client.send_message(entidade, texto)
    except errors.PeerFloodError:
        await _parar_pelo_spam(ident, agora)
        return "sinal de spam"
    except (errors.FloodWaitError, errors.SlowModeWaitError) as e:
        # O Telegram pediu para esperar: o próximo convite, em qualquer grupo, só depois disso e de uma folga.
        _esperar(agora, timedelta(seconds=int(getattr(e, "seconds", 60) or 60)) + timedelta(minutes=ENTRE_UM_E_OUTRO[0]))
        registro_processos.registrar(ROBO, PROCESSO, "o Telegram pediu para esperar", type(e).__name__, origem=ident)
        return "esperar"
    except (errors.ChatWriteForbiddenError, errors.UserBannedInChannelError, errors.ChannelPrivateError,
            errors.ChatAdminRequiredError, errors.ChatRestrictedError, errors.ChatGuestSendForbiddenError):
        await _tirar(ident, "a sua conta não pode mais escrever lá")
        return "sem permissão"
    except Exception as e:
        falhas = _contar_a_falha(ident, agora)
        registro_processos.registrar(ROBO, PROCESSO, "falhou", type(e).__name__, ok=False, origem=ident)
        if falhas >= FALHAS_PARA_SAIR:
            await _tirar(ident, f"o envio falhou {FALHAS_PARA_SAIR} vezes seguidas")
        return "falhou"
    _anotar_o_envio(ident, assunto, getattr(mensagem, "id", None), agora, sorte)
    registro_processos.registrar(ROBO, PROCESSO, "enviado", assunto, ok=True, origem=ident)
    logger.info(f"📣 [Convites] Convite enviado ({assunto}).")
    return "enviado"


def hora_de_ler(estado, agora):
    """A leitura dos grupos é a hora dela: pedida pela tela ou, com os convites ligados, uma vez por semana, de dia."""
    if estado["pedir_leitura"]:
        return True
    lido = _quando(estado["lido_em"])
    return bool(estado["ligado"] and JANELA[0] <= agora.hour < JANELA[1] and (not lido or agora - lido >= LEITURA_VALE))


async def ler_e_guardar(client):
    """Lê os grupos e guarda o resultado para a tela; o marcado que deixou de servir sai, com o aviso."""
    from registro_admins import conversas_do_rafael
    lidos, sem_abrir = await ler_os_grupos(client, {chat_id for chat_id, _nome in conversas_do_rafael()})
    for nome, motivo in guardar_a_leitura(lidos):
        await _avisar(f"📣 <b>Convites nos Grupos:</b> parei de convidar em <b>{html.escape(nome or 'um grupo')}</b>: {motivo}.")
    registro_processos.registrar(ROBO, "convites nos grupos: leitura", "lida", f"{len(lidos)} grupo(s), {sem_abrir} sem abrir",
                                 ok=True)
    return lidos, sem_abrir


async def loop_dos_convites(client, trava):
    """No divulgacao_canal: a cada ESPERA_DO_LACO s, a leitura pedida ou o convite da vez."""
    while True:
        await asyncio.sleep(ESPERA_DO_LACO)
        try:
            agora = datetime.now()
            if hora_de_ler(ler(), agora):
                await ler_e_guardar(client)
            estado = ler()
            if estado["ligado"] and agora.hour >= JANELA[0] and estado["dia_sorteado"] != agora.strftime("%Y-%m-%d"):
                sortear_o_comeco(agora)
                estado = ler()
            ident = da_vez(estado, agora)
            if ident:
                await convidar(client, trava, ident)
        except Exception as e:
            logger.warning(f"⚠️ [Convites] A vez falhou: {type(e).__name__}")


def resumo():
    """Os convites em números, para o log público e o checkup: nunca o nome de um grupo."""
    estado = ler()
    grupos = estado["grupos"].values()
    marcados = [grupo for grupo in grupos if grupo.get("escolhido")]
    hoje = estado["enviados"] if estado["dia"] == datetime.now().strftime("%Y-%m-%d") else 0
    return {"ligado": estado["ligado"], "lidos": len(estado["grupos"]),
            "deixam": sum(grupo.get("situacao") == DEIXA for grupo in grupos), "marcados": len(marcados),
            "fora": sum(bool(grupo.get("fora")) for grupo in marcados), "hoje": hoje, "parado_ate": estado["parado_ate"][:10]}


def main(argumentos):
    if argumentos == ["ligar"]:
        marcados = marcar_os_que_deixam()
        if not marcados:
            print("❌ Nenhum grupo que deixa divulgar foi lido ainda: os convites seguem parados.")
            return 1
        ligar()
        print(f"✅ Convites ligados: {marcados} grupo(s) marcado(s).")
        return 0
    if argumentos == ["parar"]:
        parar()
        print("✅ Convites parados.")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
