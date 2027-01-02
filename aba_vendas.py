"""
A aba Vendas do Telegram do Rafael, lida todo dia pela conta dele (pedido de 02/01/2027, 0h10: "vc vai começar a acompanhar os perfis que
estão dentro dessa aba [...] aprendendo e em certas situações as vezes até responder e passar um relatório para mim no privado").

A aba é uma pasta do próprio Telegram: o grupo ou o canal que ele põe nela entra na leitura seguinte, e o que ele tira sai, sem lista
nenhuma no código. A conta principal lê, só lendo e sem marcar nada como lido, o que chegou em cada um desde a última leitura; na primeira,
desde a marca de "Mensagens não lidas" do aplicativo (pedido dele, 0h15). Fica de fora o que enche e não ensina: os bots, a mesma propaganda
repetida, o convite de outro grupo e o post de oferta, que só é contado, com os mais vistos. O que fica é a conversa de gente, com a
resposta ao lado da pergunta, e os avisos de quem manda no lugar. As conversas com pessoas que estiverem na aba não são lidas. Os canais e
grupos do próprio Rafael já vêm no olhar, e os dos cursos, no grupos_dos_cursos.

O pacote, cifrado, diz quem falou como "administrador" ou "membro N", nunca pelo nome; o nome e o id de cada lugar ficam só nele e no banco
(chave CHAVE). O Claude o lê e escreve o relatório do dia, que vai ao privado do Rafael pelo bot (avisar.yml, acao=relatorio-da-aba).

A resposta (P488 2: "eu respondo sozinho e te conto depois"): a pergunta que ninguém respondeu e que o Claude sabe responder ganha a resposta
dele pela conta do Rafael, no máximo RESPOSTAS_POR_DIA por dia, só nas de hoje ou de ontem, sem link e sem propaganda, e a pergunta e a
resposta vão na hora ao privado do Rafael (responder). O código confere cada uma dessas regras antes de mandar.

Usado por: olhar_canais (o pedido, o laço da conta principal no divulgacao_canal e o pacote) e avisar.yml (o relatório):

    python3 aba_vendas.py relatorio TEXTO_CIFRADO      (no servidor; o texto sai do rotinas.py cifrar, o JSON com "relatorio")

Decisão do Rafael: DECISOES.md, Trabalho com o Claude.
"""
import asyncio
import collections
import html
import json
import logging
import math
import os
import re
import statistics
import sys
from datetime import datetime, timedelta, timezone

import avisar_rafael
import convites_nos_grupos
import db
import fuso
import grupos_dos_cursos
import links_shopee
from registro_admins import conversas_do_rafael

logger = logging.getLogger(__name__)

NOME = "vendas"                 # o nome da aba, sem contar maiúscula nem emoji
# {"lida_ate": {id da conversa: o número da última mensagem lida}, "topicos_inteiros": se o começo dos grupos de tópicos já foi lido com
# todos eles, "respostas": [{"em", "conversa", "mensagem", "nossa"}], "parado_ate"}
CHAVE = "aba_vendas"
MENSAGENS_POR_CONVERSA, ESPERA_ENTRE_CONVERSAS = 1500, 0.5      # s, para o Telegram não mandar esperar
LETRAS_DA_MENSAGEM, LETRAS_POR_CONVERSA, LETRAS_DO_PACOTE = 900, 20000, 160000
FOTOS_POR_CONVERSA, FOTOS_DO_PACOTE, MAIS_VISTAS = 12, 48, 3
AUDIOS_DO_PACOTE = 20 * 1024 * 1024
LETRAS_DE_UM_AVISO = 200        # o vídeo de um canal com menos do que isso escrito é mais um post de oferta
LETRAS_DE_UMA_REPETIDA = 25     # o "bom dia" e o "obrigada" aparecem em todo grupo e não são propaganda
VEZES_DE_UMA_PERGUNTA = 3       # quem não é respondido pergunta de novo, às vezes em outro grupo; mais do que isso é anúncio
GERAL = 1                       # o número do tópico geral, que as mensagens dele não trazem
QUEM = ("administrador", "membro")

PERGUNTA = re.compile(r"\?|^(?:como|qual|quais|quanto|quando|onde|por ?que|pq|algu[ée]m|alg[uo]m|tem como|ser[áa] que|me ajud|d[úu]vida)\b",
                      re.IGNORECASE)
CONVITE = re.compile(r"(?:t|telegram)\.me/|chat\.whatsapp\.com|wa\.me/", re.IGNORECASE)
LINK = re.compile(r"https?://\S+|\bwww\.\S+|\b(?:t|telegram|wa)\.me/\S+", re.IGNORECASE)
PRECO = re.compile(r"R\$\s*\d|\b\d{1,3}(?:\.\d{3})*,\d{2}\b|\bde \d[\d.,]* por \d|\b\d+\s*%|\bcupo(?:m|ns)\b|\bfrete\b|\bpor apenas\b",
                   re.IGNORECASE)
PALAVRA = re.compile(r"[^\W\d_]{2,}")
TAMANHO_DA_MENSAGEM = 4000      # letras de cada mensagem do relatório; o Telegram aceita 4096

RESPOSTAS_POR_DIA, LETRAS_DA_RESPOSTA, PARADA_DO_SPAM = 2, 600, timedelta(days=7)
# O que uma resposta nunca leva, além do link: um @, o convite e a palavra de quem está vendendo.
PROPAGANDA = re.compile(r"@\w{3,}|\b(?:meu|nosso|minha|nossa) (?:canal|grupo|curso|loja|perfil|link)\b|\bme chama\b|\bno (?:meu )?privado\b|"
                        r"\binscrev", re.IGNORECASE)
RESPONDIDAS, JA_RESPONDERAM, VELHAS, SUMIDAS, DO_DIA, FORA_DA_ABA, NAO_SERVEM, PARADAS, RECUSADAS = (
    "respondidas", "ja_responderam", "velhas", "sumidas", "do_dia", "fora_da_aba", "nao_servem", "paradas", "recusadas")


class SemAAba(Exception):
    """O Telegram dele não tem uma aba com esse nome."""


class PedidoRecusado(Exception):
    """O pedido não serve; a mensagem é um texto fixo, sem o dado."""


# --- A aba ---

def _so_as_letras(titulo):
    return re.sub(r"[^\w ]", "", str(getattr(titulo, "text", titulo) or "")).strip().casefold()


async def _a_aba(client):
    """A pasta do Telegram com o nome da aba. SemAAba quando ela não existe."""
    from telethon.tl.functions.messages import GetDialogFiltersRequest
    for filtro in (await client(GetDialogFiltersRequest())).filters:
        if _so_as_letras(getattr(filtro, "title", "")) == NOME:
            return filtro
    raise SemAAba()


def _ids(pessoas):
    """Os ids das conversas de uma lista da pasta (as postas, as fixadas ou as tiradas)."""
    from telethon import utils as telethon_utils
    achados = set()
    for uma in pessoas or []:
        try:
            achados.add(telethon_utils.get_peer_id(uma))
        except TypeError:       # as Mensagens Salvas não têm id aqui
            continue
    return achados


async def conversas_da_aba(client):
    """
    (as conversas da aba, quantas com pessoas ficam de fora): os grupos e os canais que ele pôs nela e, quando a pasta pede todos de um
    tipo, os desse tipo, menos os que ele tirou.
    """
    filtro = await _a_aba(client)
    postas = _ids(getattr(filtro, "pinned_peers", None)) | _ids(getattr(filtro, "include_peers", None))
    tiradas = _ids(getattr(filtro, "exclude_peers", None))
    conversas, pessoas = [], 0
    async for dialogo in client.iter_dialogs(ignore_migrated=True):
        do_tipo = bool(getattr(filtro, "groups", False)) if dialogo.is_group else \
            bool(getattr(filtro, "broadcasts", False)) if dialogo.is_channel else False
        if dialogo.id not in postas and (not do_tipo or dialogo.id in tiradas):
            continue
        if dialogo.is_group or dialogo.is_channel:
            conversas.append(dialogo)
        elif not getattr(dialogo.entity, "bot", False):
            pessoas += 1
    return conversas, pessoas


def de_outra_leitura():
    """Os ids que o Claude já lê por outro caminho: os canais e grupos do Rafael e os dos cursos."""
    return {str(chat_id) for chat_id, _nome in conversas_do_rafael()} | set(grupos_dos_cursos.conhecidos())


# --- O que serve ---

def _marca(texto):
    """O texto sem os links, os números e os enfeites, para reconhecer a mesma propaganda em vários grupos."""
    return " ".join(PALAVRA.findall(LINK.sub(" ", texto or ""))).casefold()[:90]


def contar_as_repetidas(conversas):
    """Quantas vezes cada texto comprido aparece nas conversas da leitura: mais de uma, é propaganda."""
    marcas = (_marca(_escrito(m)) for mensagens in conversas for m in mensagens)
    return collections.Counter(marca for marca in marcas if len(marca) >= LETRAS_DE_UMA_REPETIDA)


def _escrito(mensagem):
    return (getattr(mensagem, "message", None) or "").strip()


def e_pergunta(mensagem):
    return bool(PERGUNTA.search(LINK.sub(" ", _escrito(mensagem)).strip()))


def e_oferta(mensagem, canal):
    """Se é mais um post de oferta: o link da Shopee, o de outra loja com o preço ou, num canal, o vídeo com pouca coisa escrita."""
    texto = _escrito(mensagem)
    com_link = bool(LINK.search(texto) or grupos_dos_cursos._links(mensagem))
    return bool(links_shopee.primeiro_link(texto) or (com_link and PRECO.search(texto))
                or (getattr(mensagem, "video", None) and (com_link or canal and len(texto) < LETRAS_DE_UM_AVISO)))


def _manda(mensagem, administradores):
    """Se quem escreveu manda no lugar: o próprio canal ou um administrador."""
    quem = getattr(mensagem, "sender_id", None)
    return quem is None or quem < 0 or quem in administradores


def separar(mensagens, administradores, repetidas, canal):
    """
    As mensagens de uma conversa em (as que servem, na ordem do tempo; as ofertas; quantas de propaganda). Propaganda é o que vem de bot, o
    que se repete, o convite de quem não manda no lugar e a foto que quem manda põe sem escrever nada, como as artes de um pacote. A
    pergunta de um membro fica, também com um link dentro, e a resposta a alguém, também quando é o endereço do lugar certo.
    """
    servem, ofertas, propaganda = [], [], 0
    respondidas = {grupos_dos_cursos.responde(m) for m in mensagens}
    for m in reversed(mensagens):
        marca, responde = _marca(_escrito(m)), grupos_dos_cursos.responde(m)
        repetida = repetidas[marca] > (VEZES_DE_UMA_PERGUNTA if e_pergunta(m) else 1)
        convite = CONVITE.search(_escrito(m)) and not (canal or _manda(m, administradores))
        if getattr(getattr(m, "sender", None), "bot", False) or ((repetida or convite) and not responde):
            propaganda += 1
        elif e_oferta(m, canal) and (canal or not (responde or e_pergunta(m) and not _manda(m, administradores))):
            ofertas.append(m)
        elif marca or getattr(m, "voice", None) or (getattr(m, "photo", None) and (m.id in respondidas or not _manda(m, administradores))):
            servem.append(m)
        elif getattr(m, "photo", None):
            propaganda += 1
    return servem, ofertas, propaganda


def _sem_resposta(mensagens, administradores):
    """
    Os números das perguntas dos membros que ninguém respondeu, nem embaixo delas nem logo depois, no mesmo tópico. A de quem manda no
    lugar ("Já garantiu o seu?") é jeito de anunciar.
    """
    import olhar_canais
    respondidas = {grupos_dos_cursos.responde(m) for m in mensagens}
    abertas = set()
    for n, m in enumerate(mensagens):
        if not e_pergunta(m) or m.id in respondidas or _manda(m, administradores):
            continue
        if not any(olhar_canais._topico(outra) == olhar_canais._topico(m) and outra.date - m.date < timedelta(minutes=30)
                   and getattr(outra, "sender_id", None) != getattr(m, "sender_id", None) and not e_pergunta(outra)
                   for outra in mensagens[n + 1:n + 6]):
            abertas.add(m.id)
    return abertas


# --- A leitura ---

async def _marca_das_nao_lidas(client, dialogo):
    """
    Até onde o Rafael leu a conversa, pela marca de "Mensagens não lidas" do aplicativo: (o número da última lida, {}) ou, no grupo de
    tópicos, que tem uma marca em cada um, (a mais antiga delas, {tópico com algo por ler: o número da última lida}).
    """
    topicos = await grupos_dos_cursos.os_topicos(client, dialogo.entity)
    por_ler = {t.id: t.read_inbox_max_id for t in topicos if getattr(t, "unread_count", 0)}
    if topicos and not por_ler:
        return dialogo.dialog.top_message, {}
    return min(por_ler.values()) if por_ler else dialogo.dialog.read_inbox_max_id, por_ler


async def _por_ler(client, dialogo, lida_ate, horas, agora):
    """
    (as mensagens por ler da conversa, da mais nova para a mais velha; quantos avisos do próprio Telegram, como quem entrou e quem saiu):
    desde a última leitura, a marca do aplicativo ou as horas pedidas.
    """
    import olhar_canais
    ate, por_topico = (0, {}) if horas else (lida_ate, {}) if lida_ate else await _marca_das_nao_lidas(client, dialogo)
    mensagens, avisos = [], 0
    async for m in client.iter_messages(dialogo.entity, limit=MENSAGENS_POR_CONVERSA, min_id=ate):
        if horas and m.date < agora - timedelta(hours=horas):
            break
        if getattr(m, "action", None) is not None:
            avisos += 1
        elif not por_topico or m.id > por_topico.get(olhar_canais._topico(m) or GERAL, math.inf):
            mensagens.append(m)
    return mensagens, avisos


def _anotar_a_leitura(ate, desde_onde_parou):
    """Guarda até onde cada conversa foi lida; a leitura de uma janela antiga nunca volta a marca."""
    def por(guardado):
        lida_ate = guardado.setdefault("lida_ate", {})
        lida_ate.update({chat_id: max(numero, lida_ate.get(chat_id, 0)) for chat_id, numero in ate.items()})
        if desde_onde_parou:
            guardado["topicos_inteiros"] = True
    db.atualizar_config(CHAVE, por, {})


def _endereco(entidade):
    """O começo do endereço de uma mensagem do lugar, ou "" no grupo pequeno, que não tem um."""
    if getattr(entidade, "username", None):
        return f"https://t.me/{entidade.username}/"
    return f"https://t.me/c/{entidade.id}/" if hasattr(entidade, "megagroup") else ""


def _o_lugar(dialogo, membros):
    """O que se sabe do lugar: o que ele é, quantas pessoas tem, se dá para escrever nele, o id e como abrir uma mensagem."""
    entidade = dialogo.entity
    canal = bool(getattr(entidade, "broadcast", False))
    fechado = canal or bool(getattr(getattr(entidade, "default_banned_rights", None), "send_messages", False))
    return (f"{'canal' if canal else 'grupo'}, {membros or '?'} membros" + (", só quem manda escreve" if fechado else "")
            + f", id {dialogo.id}" + (f", abrir: {_endereco(entidade)}NÚMERO" if _endereco(entidade) else ""))


def _as_mais_vistas(ofertas):
    """As ofertas mais vistas do lugar, com as visualizações e o começo do texto."""
    vistas = sorted((m for m in ofertas if getattr(m, "views", None)), key=lambda m: -m.views)[:MAIS_VISTAS]
    return [f"- oferta vista por {m.views}: {' '.join(_escrito(m).split())[:110]}" for m in vistas]


async def _em_texto(client, dialogo, numero, lida, pasta, sobras):
    """Uma conversa no texto do pacote, com as fotos e os áudios dela na pasta: (o texto, contagens)."""
    import olhar_canais
    mensagens, avisos, servem, ofertas, propaganda, administradores = lida
    entidade, apelido = dialogo.entity, f"aba_{numero}"
    membros = await olhar_canais._membros(client, entidade)
    topicos, membros_vistos, folhas, trazidos = await grupos_dos_cursos._topicos(client, entidade), {}, [], {}
    if not getattr(entidade, "noforwards", False):
        quantas = min(FOTOS_POR_CONVERSA, sobras["fotos"])
        com_foto = [m for m in servem if getattr(m, "photo", None)][-quantas:] if quantas else []
        folhas = await grupos_dos_cursos._fotos(client, com_foto, pasta, apelido)
        sobras["fotos"] -= len(com_foto)
        trazidos, gastos = await grupos_dos_cursos._arquivos(client, [m for m in servem if getattr(m, "voice", None)], pasta, apelido, set(),
                                                             sobras["audios"])
        sobras["audios"] -= gastos
    eu = getattr(await client.get_me(), "id", None)
    abertas = _sem_resposta(servem, administradores) if not getattr(entidade, "broadcast", False) else set()
    partes = []
    for m in servem:
        quem = grupos_dos_cursos._quem(m, eu, administradores, membros_vistos, QUEM)
        partes.append("\n".join(grupos_dos_cursos.em_linhas(m, quem, topicos, trazidos, LETRAS_DA_MENSAGEM))
                      + ("\n(pergunta sem resposta)" if m.id in abertas else ""))
    fora = 0
    while partes and sum(map(len, partes)) > min(LETRAS_POR_CONVERSA, sobras["letras"]):      # a mais velha sai primeiro
        partes.pop(0)
        fora += 1
    sobras["letras"] -= sum(map(len, partes))
    vistas = [m.views for m in ofertas if getattr(m, "views", None)]
    cabeca = [f"## {numero}. {dialogo.name} ({_o_lugar(dialogo, membros)})",
              f"{len(mensagens)} mensagem(ns)" + (f", de {dialogo.unread_count} não lidas" if dialogo.unread_count > len(mensagens) else "")
              + f": {len(servem)} de gente ou aviso, {len(ofertas)} de oferta"
              + (f" (cada uma vista por {statistics.median(vistas):g}, na mediana)" if vistas else "")
              + f", {propaganda} de propaganda" + (f", {avisos} aviso(s) do Telegram" if avisos else "")
              + (f", em {len(topicos)} tópico(s)" if topicos else "") + (f"; as {fora} mais velhas não couberam" if fora else ""),
              *_as_mais_vistas(ofertas), *([f"Imagens: {', '.join(folhas)}"] if folhas else [])]
    return "\n".join(cabeca + partes) + "\n", {"imagens": len(folhas), "arquivos": len(trazidos), "perguntas": len(abertas)}


async def ler(client, horas, pasta):
    """
    Lê as conversas da aba e deixa o texto em pasta/aba.md, as de mais conversa primeiro. horas: no lugar do que há de novo, a mesma janela
    outra vez (o pacote que se perdeu). Devolve as contagens do pacote.
    """
    import olhar_canais
    agora = datetime.now(timezone.utc)
    contas = {"conversas": 0, "mensagens": 0, "de_gente": 0, "perguntas": 0, "propaganda": 0, "imagens": 0, "arquivos": 0,
              "sem_abrir": 0, "de_outro": 0, "pessoas": 0}
    conversas, contas["pessoas"] = await conversas_da_aba(client)
    guardado, de_outro = db.ler_config(CHAVE, {}) or {}, de_outra_leitura()
    lida_ate = guardado.get("lida_ate") or {}
    brutas, sem_abrir, ate = [], [], {}
    for dialogo in conversas:
        if str(dialogo.id) in de_outro:
            contas["de_outro"] += 1
            continue
        # A 1ª leitura, de 02/01, só viu a 1ª página dos tópicos de cada grupo: a seguinte recomeça neles pela marca do aplicativo.
        do_comeco = getattr(dialogo.entity, "forum", False) and not guardado.get("topicos_inteiros")
        try:
            mensagens, avisos = await _por_ler(client, dialogo, None if do_comeco else lida_ate.get(str(dialogo.id)), horas, agora)
        except Exception as erro:       # a conversa que não abre não derruba as outras
            logger.info(f"Aba Vendas: uma conversa não abriu ({type(erro).__name__}).")
            sem_abrir.append(dialogo.name)
            continue
        brutas.append((dialogo, mensagens, avisos))
        ate[str(dialogo.id)] = max([dialogo.dialog.top_message, *(m.id for m in mensagens)])
        await asyncio.sleep(ESPERA_ENTRE_CONVERSAS)
    repetidas = contar_as_repetidas(mensagens for _dialogo, mensagens, _avisos in brutas)
    lidas = []
    for dialogo, mensagens, avisos in brutas:
        canal = bool(getattr(dialogo.entity, "broadcast", False))
        administradores = set() if canal or not mensagens else await convites_nos_grupos._administradores(client, dialogo.entity)
        lidas.append((dialogo, (mensagens, avisos, *separar(mensagens, administradores, repetidas, canal), administradores)))
    lidas.sort(key=lambda lida: -len(lida[1][2]))
    partes, sobras = [], {"letras": LETRAS_DO_PACOTE, "fotos": FOTOS_DO_PACOTE, "audios": AUDIOS_DO_PACOTE}
    for numero, (dialogo, lida) in enumerate(lidas, 1):
        try:
            texto, da_conversa = await _em_texto(client, dialogo, numero, lida, pasta, sobras)
        except Exception as erro:       # nem a que para no meio, como numa foto que não baixa; a marca dela fica onde estava
            logger.info(f"Aba Vendas: uma conversa parou no meio ({type(erro).__name__}).")
            sem_abrir.append(dialogo.name)
            ate.pop(str(dialogo.id), None)
            continue
        partes.append(texto)
        contas["conversas"] += 1
        contas["mensagens"] += len(lida[0])
        contas["de_gente"] += len(lida[2])
        contas["propaganda"] += lida[4]
        contas.update({chave: contas[chave] + quantos for chave, quantos in da_conversa.items()})
        await asyncio.sleep(ESPERA_ENTRE_CONVERSAS)
    contas["sem_abrir"] = len(sem_abrir)
    fim = [f"Não abriram: {', '.join(map(str, sem_abrir))}"] if sem_abrir else []
    with open(os.path.join(pasta, "aba.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write(f"# A aba Vendas, até {olhar_canais._hora(agora)}\n\n" + "\n".join(partes + fim) + "\n")
    _anotar_a_leitura(ate, not horas)
    return contas


# --- A resposta, pela conta do Rafael (P488 2) ---

def nao_serve(texto):
    """Se a resposta não pode sair: vazia, comprida, com link ou com jeito de propaganda."""
    texto = (texto or "").strip()
    return not texto or len(texto) > LETRAS_DA_RESPOSTA or bool(LINK.search(texto) or links_shopee.primeiro_link(texto)
                                                                or PROPAGANDA.search(texto))


def abrir_as_respostas(texto_cifrado, valor_chave):
    """[{"conversa", "mensagem", "texto"}] do pedido cifrado do Claude. PedidoRecusado quando ele não serve."""
    from cryptography.fernet import Fernet, InvalidToken
    try:
        dados = json.loads(Fernet(valor_chave).decrypt(texto_cifrado.strip().encode()).decode())
        respostas = [{"conversa": int(uma["conversa"]), "mensagem": int(uma["mensagem"]), "texto": str(uma["texto"]).strip()}
                     for uma in dados["respostas"]]
    except InvalidToken:
        raise PedidoRecusado("o texto não abre com a chave do servidor") from None
    except (KeyError, TypeError, ValueError):
        raise PedidoRecusado("o pedido não é um JSON com respostas") from None
    if not respostas or len(respostas) > RESPOSTAS_POR_DIA:
        raise PedidoRecusado(f"de 1 a {RESPOSTAS_POR_DIA} respostas por pedido")
    return respostas


def _as_de_hoje(guardado, hoje):
    return [uma for uma in guardado.get("respostas") or [] if datetime.fromisoformat(uma["em"]).astimezone(fuso.fuso_horario).date() == hoje]


async def _o_que_impede(client, dialogo, pedida, agora):
    """(por que a resposta não sai, a pergunta): None no lugar do porquê quando ela pode ir."""
    if dialogo is None or not dialogo.is_group or str(dialogo.id) in de_outra_leitura():
        return FORA_DA_ABA, None
    if nao_serve(pedida["texto"]):
        return NAO_SERVEM, None
    pergunta = await client.get_messages(dialogo.entity, ids=pedida["mensagem"])
    if pergunta is None:
        return SUMIDAS, None
    hoje = agora.astimezone(fuso.fuso_horario).date()
    if pergunta.date.astimezone(fuso.fuso_horario).date() < hoje - timedelta(days=1):
        return VELHAS, pergunta
    async for m in client.iter_messages(dialogo.entity, limit=MENSAGENS_POR_CONVERSA, min_id=pergunta.id):
        if grupos_dos_cursos.responde(m) == pergunta.id and getattr(m, "sender_id", None) != getattr(pergunta, "sender_id", None):
            return JA_RESPONDERAM, pergunta
    return None, pergunta


def _contar_ao_rafael(dialogo, pergunta, texto, nossa):
    """A pergunta e a resposta no privado dele, com o endereço dela no grupo."""
    endereco = _endereco(dialogo.entity)
    linhas = ["💬 <b>Respondi uma pergunta pela sua conta</b>", f"Grupo: {html.escape(str(dialogo.name))}",
              f"Perguntaram: “{html.escape(_escrito(pergunta)[:400])}”", f"Respondi: “{html.escape(texto)}”",
              (f'<a href="{endereco}{nossa.id}">Ver no grupo</a>. ' if endereco else "")
              + "Não gostou? Apague lá mesmo, que a mensagem é sua, e me diga aqui ou na conversa o que eu deveria ter feito."]
    try:
        return avisar_rafael.mandar_texto("\n\n".join(linhas), html=True)
    except Exception as erro:       # a resposta já saiu: sem o aviso, ela aparece no relatório do dia seguinte
        logger.warning(f"⚠️ [Aba] O aviso da resposta não foi ao privado: {type(erro).__name__}")
        return False


async def responder(client, respostas):
    """
    Manda, pela conta do Rafael, a resposta de cada pergunta que o Claude escolheu, e a conta a ele na hora. Cada regra da P488 é
    conferida antes: a do dia, a da aba, a do texto, a da data e se alguém já respondeu. Devolve {o que aconteceu: quantas}.
    """
    from telethon import errors
    agora = datetime.now(timezone.utc)
    hoje, contas = agora.astimezone(fuso.fuso_horario).date(), collections.Counter()
    conversas = {dialogo.id: dialogo for dialogo in (await conversas_da_aba(client))[0]}
    for pedida in respostas:
        guardado = db.ler_config(CHAVE, {}) or {}
        if guardado.get("parado_ate", "") > agora.isoformat():
            contas[PARADAS] += 1
            continue
        if len(_as_de_hoje(guardado, hoje)) >= RESPOSTAS_POR_DIA:
            contas[DO_DIA] += 1
            continue
        dialogo = conversas.get(pedida["conversa"])
        try:
            impede, pergunta = await _o_que_impede(client, dialogo, pedida, agora)
            if impede:
                contas[impede] += 1
                continue
            nossa = await client.send_message(dialogo.entity, pedida["texto"], reply_to=pergunta.id, parse_mode=None, link_preview=False)
        except errors.PeerFloodError:       # o Telegram achou que é spam: nada sai por uma semana
            db.atualizar_config(CHAVE, lambda guardado: guardado.update(parado_ate=(agora + PARADA_DO_SPAM).isoformat()), {})
            contas[PARADAS] += 1
            continue
        except errors.RPCError as erro:
            logger.info(f"Aba Vendas: uma resposta foi recusada ({type(erro).__name__}).")
            contas[RECUSADAS] += 1
            continue
        nova = {"em": agora.isoformat(timespec="seconds"), "conversa": dialogo.id, "mensagem": pergunta.id, "nossa": nossa.id}
        db.atualizar_config(CHAVE, lambda guardado: guardado.update(respostas=[*(guardado.get("respostas") or []), nova][-60:]), {})
        contas[RESPONDIDAS] += 1
        await asyncio.to_thread(_contar_ao_rafael, dialogo, pergunta, pedida["texto"], nossa)
    return dict(contas)


# --- O relatório do dia, no privado dele ---

def _em_html(texto):
    """O texto do Claude no HTML do Telegram: **negrito** e [palavra](endereço); o resto vai como está."""
    texto = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(texto, quote=False))
    return re.sub(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)", r'<a href="\2">\1</a>', texto)


def em_partes(texto, tamanho=TAMANHO_DA_MENSAGEM):
    """O relatório em mensagens que cabem no Telegram, cortado entre um parágrafo e outro."""
    partes = [""]
    for paragrafo in texto.strip().split("\n\n"):
        if partes[-1] and len(partes[-1]) + len(paragrafo) + 2 > tamanho:
            partes.append("")
        partes[-1] = f"{partes[-1]}\n\n{paragrafo}".strip()
    return [parte[:tamanho] for parte in partes if parte]


def mandar_o_relatorio(texto_cifrado, valor_chave):
    """Manda o relatório do Claude ao privado do Rafael. Devolve quantas mensagens saíram; 0 quando o texto não abre ou está vazio."""
    from cryptography.fernet import Fernet, InvalidToken
    try:
        dados = json.loads(Fernet(valor_chave).decrypt(texto_cifrado.strip().encode()).decode())
    except (InvalidToken, ValueError):
        return 0
    texto = str(dados.get("relatorio") or "") if isinstance(dados, dict) else ""
    return sum(1 for parte in em_partes(texto) if avisar_rafael.mandar_texto(_em_html(parte), html=True))


def main(argumentos):
    if len(argumentos) != 2 or argumentos[0] != "relatorio":
        print("uso: aba_vendas.py relatorio TEXTO_CIFRADO   (o de rotinas.py cifrar, com \"relatorio\")")
        return 2
    import registro_privado
    quantas = mandar_o_relatorio(argumentos[1], registro_privado.chave())
    print(f"✅ Relatório da aba no privado do Rafael: {quantas} mensagem(ns)." if quantas
          else "❌ O relatório não saiu: o texto não abre ou está vazio.")
    return 0 if quantas else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
