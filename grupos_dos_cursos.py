"""
Os grupos do Telegram dos cursos do Rafael, em que a conta dele entra só para o Claude ler (P486 2, 01/01/2027).

A aula de alguns cursos convida para a comunidade e para o grupo de avisos, e o que é novo sai lá, não na aula. Entrar com a conta do
Rafael põe o nome dele na lista de membros: por isso o convite só é usado com o ok dele, um a um, e vem num pedido cifrado do Claude
(olhar_canais.yml, acao=cursos). A conta entra, tira o som, manda a capa do grupo ao privado dele, para ele o pôr na pasta que quiser, e
lê tudo desde a data pedida. Nada é escrito nos grupos, e o convite que cobra para entrar nunca é aceito. Nas vezes seguintes, o pedido
vai vazio, e ela lê o que chegou depois da última leitura em cada um.

O pacote diz quem falou como "quem ensina" (os administradores e o próprio canal) ou "aluna N", nunca pelo nome. O grupo que o dono
protege (o Telegram não deixa salvar nem repassar) traz só o texto. O nome, o id e o convite ficam só no banco (chave CHAVE) e no pacote
cifrado; no registro e no log, só contagens.

Usado por: olhar_canais (o pedido, o laço da conta principal no divulgacao_canal e o pacote cifrado). Decisão do Rafael: DECISOES.md,
Trabalho com o Claude.
"""
import asyncio
import json
import logging
import os
import re
from datetime import datetime, timezone

import avisar_rafael
import conta_reserva
import convites_nos_grupos
import db

logger = logging.getLogger(__name__)

CHAVE = "grupos_dos_cursos"     # {id da conversa: {"nome", "entrou_em", "lido_ate", "capa_em"}}
CONVITE = re.compile(r"https://t\.me/(?:\+|joinchat/)[A-Za-z0-9_-]{10,}")
CONVITES_POR_PEDIDO = 5
ENTROU, JA_ESTAVA, ESPERA_O_OK, VENCIDO, PAGO = "entrou", "já estava", "espera a aprovação", "convite vencido", "cobra para entrar"
NAO_ENTROU = "pede mais um passo no aplicativo"
SEM_SOM_PARA_SEMPRE = datetime.fromtimestamp(2 ** 31 - 1, tz=timezone.utc)     # o "para sempre" do próprio Telegram
ESPERA_ENTRE_GRUPOS = 2         # s

MENSAGENS_POR_GRUPO, PAGINAS_DE_TOPICOS = 4000, 10
FOTOS_POR_GRUPO, FOTOS_POR_FOLHA, FOTOS_POR_LINHA, LARGURA_DA_FOTO = 120, 6, 3, 460
TAMANHO_DO_ARQUIVO, TAMANHO_DO_AUDIO = 12 * 1024 * 1024, 8 * 1024 * 1024
TAMANHO_DO_PACOTE = 60 * 1024 * 1024    # cifrado, cresce um terço, e o GitHub recusa arquivo de mais de 100 MB
PROTEGIDO = "grupo protegido pelo dono: só o texto"


class PedidoRecusado(Exception):
    """O pedido não serve; a mensagem é um texto fixo, sem o dado."""


def abrir_o_pedido(texto_cifrado, valor_chave):
    """
    {"convites", "desde", "trazer"} do pedido cifrado, só com o que veio e serve: os convites de grupo do Telegram, a data
    (AAAA-MM-DD) desde a qual ler e, por grupo (o número dele no pacote), as mensagens de que o arquivo inteiro tem de vir.
    """
    from cryptography.fernet import Fernet, InvalidToken
    try:
        dados = json.loads(Fernet(valor_chave).decrypt(texto_cifrado.strip().encode()).decode())
    except (InvalidToken, ValueError):
        raise PedidoRecusado("o texto não abre com a chave do servidor") from None
    if not isinstance(dados, dict):
        raise PedidoRecusado("o pedido não é um JSON com convites, desde ou trazer")
    pedido, convites = {}, dados.get("convites") or []
    if not isinstance(convites, list) or len(convites) > CONVITES_POR_PEDIDO \
            or not all(CONVITE.fullmatch(str(convite)) for convite in convites):
        raise PedidoRecusado("convite que não é de um grupo do Telegram")
    if convites:
        pedido["convites"] = [str(convite) for convite in convites]
    if dados.get("desde"):
        try:
            pedido["desde"] = datetime.strptime(str(dados["desde"]), "%Y-%m-%d").strftime("%Y-%m-%d")
        except ValueError:
            raise PedidoRecusado("a data não é AAAA-MM-DD") from None
    trazer = dados.get("trazer") or {}
    try:
        trazer = {str(int(grupo)): [int(ident) for ident in idents] for grupo, idents in trazer.items()}
    except (AttributeError, TypeError, ValueError):
        raise PedidoRecusado("as mensagens a trazer não são números") from None
    if trazer:
        pedido["trazer"] = trazer
    if not pedido:
        raise PedidoRecusado("sem convite, data nem mensagem")
    return pedido


def conhecidos():
    """Os grupos em que a conta entrou por aqui, na ordem em que entrou: {id: {"nome", "entrou_em", ...}}."""
    return db.ler_config(CHAVE, {}) or {}


def _anotar(chat_id, **novo):
    def por(grupos):
        grupos.setdefault(str(chat_id), {}).update(novo)
    db.atualizar_config(CHAVE, por, {})


# --- A entrada ---

async def entrar(client, convite):
    """Entra pelo convite, se a conta ainda não está lá. Devolve (a conversa, o estado); a conversa é None quando não deu."""
    from telethon import errors, functions, types
    marca = conta_reserva._hash_do_convite(convite)
    try:
        situacao = await client(functions.messages.CheckChatInviteRequest(marca))
        if isinstance(situacao, types.ChatInviteAlready):
            return situacao.chat, JA_ESTAVA
        if getattr(situacao, "subscription_pricing", None):
            return None, PAGO
        await client(functions.messages.ImportChatInviteRequest(marca))
        # O Telegram pode responder com uma página a conferir no lugar da entrada: só vale o que ele diz depois, pelo mesmo convite.
        situacao = await client(functions.messages.CheckChatInviteRequest(marca))
        if isinstance(situacao, types.ChatInviteAlready):
            return situacao.chat, ENTROU
        return None, NAO_ENTROU
    except errors.InviteRequestSentError:
        return None, ESPERA_O_OK
    except (errors.InviteHashExpiredError, errors.InviteHashInvalidError):
        return None, VENCIDO
    except errors.RPCError as erro:
        return None, f"recusado ({type(erro).__name__})"


async def tirar_o_som(client, conversa):
    """A conversa silenciada para sempre, como o Silenciar do app."""
    from telethon import functions, types
    await client(functions.account.UpdateNotifySettingsRequest(
        peer=types.InputNotifyPeer(await client.get_input_entity(conversa)),
        settings=types.InputPeerNotifySettings(mute_until=SEM_SOM_PARA_SEMPRE)))


async def mandar_a_capa(client, conversa, pasta, numero, estado=ENTROU):
    """
    A capa e o nome do grupo no privado do Rafael, com o link que o abre, para ele o achar na lista e o pôr na pasta que quiser; no
    pacote, a capa vai também. True quando a mensagem saiu; a que falha vai de novo no pedido seguinte.
    """
    try:
        ultima = await client.get_messages(conversa, limit=1)
        como = "Entrei com a sua conta, como você pediu, e deixei" if estado == ENTROU else "A sua conta já estava nele, e eu o deixei"
        legenda = (f"📚 Grupo do curso: {conversa.title}\n\n{como} sem som. Esta é a capa dele, para você o achar na lista e pôr na "
                   "pasta Vendas." + (f"\n\nAbrir o grupo: https://t.me/c/{conversa.id}/{ultima[0].id}" if ultima else ""))
        capa = await client.download_profile_photo(conversa, file=os.path.join(pasta, f"grupo_{numero}_capa.jpg"))
        if capa:
            return await asyncio.to_thread(avisar_rafael.mandar_foto, capa, legenda)
        return await asyncio.to_thread(avisar_rafael.mandar_texto, legenda)
    except Exception as erro:
        logger.warning(f"⚠️ [Cursos] A capa de um grupo não foi ao privado: {type(erro).__name__}")
        return False


# --- A leitura ---

def _quem(mensagem, eu, de_quem_ensina, alunas, palavras=("quem ensina", "aluna")):
    """
    Quem falou, sem o nome: "quem ensina" (o canal e os administradores), "Rafael" ou "aluna N", o mesmo número no grupo inteiro. palavras:
    as duas, em outro lugar que não o de um curso (aba_vendas).
    """
    quem = getattr(mensagem, "sender_id", None)
    if quem == eu:
        return "Rafael"
    if quem is None or quem < 0 or quem in de_quem_ensina:
        return palavras[0]
    return f"{palavras[1]} {alunas.setdefault(quem, len(alunas) + 1)}"


def responde(mensagem):
    """O número da mensagem a que esta responde, também dentro de um tópico; None na que não responde a nenhuma."""
    resposta = getattr(mensagem, "reply_to", None)
    if getattr(resposta, "forum_topic", False) and not getattr(resposta, "reply_to_top_id", None):
        return None         # a marca só diz em que tópico ela está
    return getattr(resposta, "reply_to_msg_id", None)


def _links(mensagem):
    """Os endereços por trás das palavras e dos botões, que não aparecem no texto."""
    por_tras = [getattr(parte, "url", None) for parte in getattr(mensagem, "entities", None) or []]
    for linha in getattr(getattr(mensagem, "reply_markup", None), "rows", None) or []:
        por_tras += [getattr(botao, "url", None) for botao in linha.buttons]
    return [endereco for endereco in dict.fromkeys(por_tras) if endereco]


def _enquete(mensagem):
    """A enquete em palavras ("" sem ela)."""
    enquete = getattr(getattr(mensagem, "poll", None), "poll", None)
    if not enquete:
        return ""
    return "enquete: " + " / ".join(str(getattr(texto, "text", texto)) for texto in
                                     [enquete.question] + [opcao.text for opcao in enquete.answers])


async def os_topicos(client, conversa):
    """
    Os tópicos do grupo de fórum, como o Telegram os dá: uma página por vez, às vezes com menos do que se pede, e o total à parte. [] no que
    não é um fórum ou não deixa ver.
    """
    if not getattr(conversa, "forum", False):
        return []
    from telethon.tl.functions.messages import GetForumTopicsRequest
    achados, depois_de = {}, {"offset_date": None, "offset_id": 0, "offset_topic": 0}
    try:
        for _pagina in range(PAGINAS_DE_TOPICOS):
            resposta = await client(GetForumTopicsRequest(peer=conversa, limit=100, **depois_de))
            novos = [topico for topico in resposta.topics if topico.id not in achados]
            achados.update({topico.id: topico for topico in novos})
            ultimo = next((topico for topico in reversed(novos) if getattr(topico, "top_message", None)), None)     # o apagado só tem o número
            if ultimo is None or len(achados) >= resposta.count:
                break
            datas = {m.id: getattr(m, "date", None) for m in resposta.messages}
            depois_de = {"offset_date": ultimo.date if resposta.order_by_create_date else datas.get(ultimo.top_message),
                         "offset_id": ultimo.top_message, "offset_topic": ultimo.id}
    except Exception:       # com os que já vieram; sem nenhum, a leitura mostra o número do tópico
        logger.info("Os tópicos de um grupo não vieram todos.")
    return list(achados.values())


async def _topicos(client, conversa):
    """{id do tópico: nome} do grupo de fórum."""
    return {topico.id: getattr(topico, "title", "") for topico in await os_topicos(client, conversa)}


async def _fotos(client, mensagens, pasta, apelido):
    """As fotos das mensagens em folhas que dão para ler, com o número de cada uma embaixo."""
    import olhar_canais
    baixadas, folhas = [], []
    for m in [m for m in mensagens if getattr(m, "photo", None)][:FOTOS_POR_GRUPO]:
        try:
            dados = await client.download_media(m, file=bytes)
        except Exception:
            dados = None
        baixadas += [(f"#{m.id}", dados)] if dados else []
    for inicio in range(0, len(baixadas), FOTOS_POR_FOLHA):
        nome = f"{apelido}_fotos_{inicio // FOTOS_POR_FOLHA + 1:02d}.jpg"
        if await asyncio.to_thread(olhar_canais._juntar, baixadas[inicio:inicio + FOTOS_POR_FOLHA], os.path.join(pasta, nome),
                                   LARGURA_DA_FOTO, FOTOS_POR_LINHA):
            folhas.append(nome)
    return folhas


def em_linhas(mensagem, quem, topicos, trazidos, letras=None, antes=""):
    """
    A mensagem nas linhas do pacote: o número, a hora, quem falou, o tópico, a mídia e a quem responde; o texto, até `letras`; e os
    endereços por trás das palavras e dos botões. topicos: {id: nome}; trazidos: {id da mensagem: o arquivo dela no pacote}.
    """
    import olhar_canais
    topico, a_quem = olhar_canais._topico(mensagem), responde(mensagem)
    arquivo = getattr(getattr(mensagem, "file", None), "name", None)
    cabeca = [f"{antes}#{mensagem.id} {olhar_canais._hora(mensagem.date)}", quem, topicos.get(topico, f"tópico {topico}") if topico else "",
              olhar_canais._da_midia(mensagem) + (f" ({arquivo})" if arquivo else ""), _enquete(mensagem),
              f"veio em {trazidos[mensagem.id]}" if mensagem.id in trazidos else "", f"responde a #{a_quem}" if a_quem else ""]
    texto, links = (getattr(mensagem, "message", None) or "").strip(), _links(mensagem)
    return ["\n" + " | ".join(parte for parte in cabeca if parte), *([texto[:letras]] if texto else []),
            *(["links: " + " ".join(links)] if links else [])]


def _vem_inteiro(mensagem, pedidos):
    """Se o arquivo da mensagem vai no pacote: o PDF e o áudio que cabem, e o que o pedido nomeia, também o vídeo."""
    arquivo = getattr(mensagem, "file", None)
    tamanho = getattr(arquivo, "size", None) or 0
    if not tamanho or getattr(mensagem, "photo", None):
        return False
    if mensagem.id in pedidos:
        return tamanho <= TAMANHO_DO_PACOTE
    if getattr(mensagem, "voice", None) or getattr(mensagem, "audio", None):
        return tamanho <= TAMANHO_DO_AUDIO
    return (getattr(arquivo, "mime_type", None) or "") == "application/pdf" and tamanho <= TAMANHO_DO_ARQUIVO


async def _arquivos(client, mensagens, pasta, apelido, pedidos, sobra):
    """{id da mensagem: nome do arquivo no pacote}, só até os bytes que ainda cabem nele; e quantos foram gastos."""
    trazidos, gastos = {}, 0
    for m in sorted(mensagens, key=lambda m: m.id not in pedidos):      # os que o pedido nomeia primeiro
        if not _vem_inteiro(m, pedidos) or gastos + m.file.size > sobra:
            continue
        nome = f"{apelido}_{m.id}{getattr(m.file, 'ext', None) or ''}"
        try:
            if await client.download_media(m, file=os.path.join(pasta, nome)):
                trazidos[m.id], gastos = nome, gastos + m.file.size
        except Exception as erro:
            logger.warning(f"⚠️ [Cursos] Um arquivo do grupo não veio: {type(erro).__name__}")
    return trazidos, gastos


async def ler_um(client, conversa, numero, desde, pasta, pedidos=(), sobra=TAMANHO_DO_PACOTE):
    """O grupo no grupos.md e as imagens e os arquivos dele na pasta: (o texto, contagens, os bytes gastos)."""
    import olhar_canais
    apelido, eu = f"grupo_{numero}", getattr(await client.get_me(), "id", None)
    mensagens = await olhar_canais._mensagens(client, conversa, desde, MENSAGENS_POR_GRUPO)
    nomes, alunas = await _topicos(client, conversa), {}
    de_quem_ensina = await convites_nos_grupos._administradores(client, conversa)
    protegido, folhas, capas, trazidos, gastos = bool(getattr(conversa, "noforwards", False)), [], [], {}, 0
    pedidas = sorted(set(pedidos) - {m.id for m in mensagens})          # as de antes da leitura, que o pedido nomeia
    pedidas = [m for m in await client.get_messages(conversa, ids=pedidas) if m] if pedidas else []
    if not protegido:
        folhas = await _fotos(client, mensagens, pasta, apelido)
        capas = await olhar_canais._capas(client, [m for m in mensagens if getattr(m, "video", None)], pasta, apelido)
        trazidos, gastos = await _arquivos(client, [*pedidas, *mensagens], pasta, apelido, set(pedidos), sobra)
    linhas = [f"## {numero}. {conversa.title} ({await olhar_canais._membros(client, conversa) or '?'} membros): "
              f"{len(mensagens)} mensagem(ns) desde {olhar_canais._hora(desde)}"]
    linhas += [PROTEGIDO] if protegido else []
    linhas += ["Imagens: " + ", ".join(folhas + capas)] if folhas or capas else []
    fixadas = await olhar_canais._fixadas(client, conversa, {m.id for m in mensagens})
    das_fixadas = {m.id for m in fixadas}
    for m in [*reversed(fixadas), *pedidas, *reversed(mensagens)]:
        linhas += em_linhas(m, _quem(m, eu, de_quem_ensina, alunas), nomes, trazidos, antes="Fixada: " if m.id in das_fixadas else "")
    return "\n".join(linhas) + "\n", {"mensagens": len(mensagens), "imagens": len(folhas) + len(capas), "arquivos": len(trazidos)}, gastos


async def ler(client, pedido, pasta):
    """
    Atende o pedido: entra pelos convites que vieram, tira o som e manda a capa de cada grupo novo ao Rafael, e lê os grupos conhecidos
    desde a data do pedido ou, sem ela, desde a última leitura de cada um. Devolve as contagens do pacote.
    """
    from telethon import utils as telethon_utils
    agora = datetime.now(timezone.utc)
    contas = {"conversas": 0, "mensagens": 0, "imagens": 0, "arquivos": 0, "entrou": 0, "capas": 0, "sem_entrar": 0, "sem_abrir": 0}
    partes, abertas, sobra = [], {}, TAMANHO_DO_PACOTE
    for convite in pedido.get("convites") or []:
        conversa, estado = await entrar(client, convite)
        if conversa is None:
            contas["sem_entrar"] += 1
            partes.append(f"Um convite não abriu o grupo: {estado}\n")
            continue
        chat_id = str(telethon_utils.get_peer_id(conversa))
        abertas[chat_id] = conversa
        contas["entrou"] += estado == ENTROU
        if chat_id not in conhecidos():
            _anotar(chat_id, nome=conversa.title, entrou_em=agora.isoformat(timespec="seconds"), estado=estado)
        await tirar_o_som(client, conversa)
        await asyncio.sleep(ESPERA_ENTRE_GRUPOS)
    for numero, (chat_id, guardado) in enumerate(conhecidos().items(), 1):
        try:
            conversa = abertas.get(chat_id) or await client.get_entity(int(chat_id))
            if not guardado.get("capa_em") and await mandar_a_capa(client, conversa, pasta, numero, guardado.get("estado")):
                _anotar(chat_id, capa_em=agora.isoformat(timespec="seconds"))
                contas["capas"] += 1
            desde = pedido.get("desde") or guardado.get("lido_ate") or guardado["entrou_em"]
            desde = datetime.fromisoformat(desde)
            desde = desde if desde.tzinfo else desde.replace(tzinfo=timezone.utc)
            texto, do_grupo, gastos = await ler_um(client, conversa, numero, desde, pasta,
                                                   (pedido.get("trazer") or {}).get(str(numero), ()), sobra)
        except Exception as erro:       # a conversa que não abre não derruba as outras
            contas["sem_abrir"] += 1
            partes.append(f"## {numero}. {guardado.get('nome')}: não abriu ({type(erro).__name__})\n")
            continue
        sobra -= gastos
        partes.append(texto)
        contas["conversas"] += 1
        contas.update({chave: contas[chave] + quantos for chave, quantos in do_grupo.items()})
        _anotar(chat_id, nome=conversa.title, lido_ate=agora.isoformat(timespec="seconds"))
    with open(os.path.join(pasta, "grupos.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write("# Os grupos dos cursos\n\n" + "\n".join(partes))
    return contas
